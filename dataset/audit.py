"""Rebuild review decisions from per-frame cloud receipts, never from editable UI state."""
import json
import math
from collections import Counter

from .bailian import MODEL, UNIT, plan, usage_cost
from .export import validate
from .models import LABELS
from .vision import corners


def normalized(v, size):
    if type(v) not in (int, float) or not 0 <= v <= 1000:
        raise ValueError("坐标超界")
    return round(v*size/1000., 2)


def proposed(item, w, h):
    if "polygon" in item and "box" in item:
        raise ValueError("轮廓有歧义")
    if "box" in item:
        x1,y1,x2,y2 = item["box"]
        if item["label"] != "ball" or not (x2>x1 and y2>y1):
            raise ValueError("只有球可用外接框")
        xy = [normalized(v,d) for v,d in zip((x1,y1,x2,y2),(w,h,w,h))]
        x1,y1,x2,y2 = xy
        if min(x2-x1,y2-y1) < .5*max(x2-x1,y2-y1):
            raise ValueError("球框过扁")
        points = [[round((x1+x2+(x2-x1)*math.cos(i*math.pi/10))/2,2),
                   round((y1+y2+(y2-y1)*math.sin(i*math.pi/10))/2,2)] for i in range(20)]
    else:
        poly = item["polygon"]
        if not isinstance(poly,list) or not 3 <= len(poly) <= 33:
            raise ValueError("多边形顶点数不符")
        points = [[normalized(x,w),normalized(y,h)] for x,y in poly]
        if points[0]==points[-1]:
            points.pop()
    shape = dict(label=item["label"], points=points)
    validate(shape, w, h)
    return shape


def direct(frame, split, result):
    """Keep useful drafts even when incomplete. Nothing uncertain can silently pass."""
    original = frame["auto"]
    issues = result["issues"]
    if not isinstance(issues,list) or not all(isinstance(x,str) for x in issues):
        raise ValueError("疑点格式错误")
    unresolved = [s[:200] for s in issues]
    ready = result["ready"]
    present = result["present"]
    if type(ready) is not bool or not isinstance(present,list) or not set(present) <= set(LABELS):
        raise ValueError("类别或通过状态无效")
    summary = result["summary"]
    if not isinstance(summary,str) or not isinstance(result["items"],list):
        raise ValueError("审查内容不完整")
    changed = list(original)
    details, seen = [], set()
    for item in result["items"]:
        idx, action, label = item["id"], item["action"], item["label"]
        certain, reason = item["certain"], item["reason"]
        if (type(idx) is not int or not 0<=idx<=len(original) or label not in LABELS
                or type(certain) is not bool or not isinstance(reason,str)
                or action not in ("keep","delete","relabel","replace","uncertain","add")
                or (action=="add") != (idx==0) or (idx and idx in seen)):
            raise ValueError("操作或实例编号无效")
        if idx:
            seen.add(idx)
        if not certain or action=="uncertain":
            unresolved.append(reason[:160] or "有待核实的目标")
        detail = dict(id=idx, label=label, action=action, certain=certain, reason=reason[:160])
        details.append(detail)
        if action in ("add","replace"):
            try:
                shape = proposed(item,frame["w"],frame["h"])
            except (KeyError, ValueError, TypeError, OverflowError):
                unresolved.append("新轮廓无效，保留原图供手工修正")
                detail["invalid"] = True
                continue
            if idx:
                changed[idx-1] = shape
            else:
                detail["bounds"] = corners(shape["points"])
                changed.append(shape)
        elif action=="delete":
            if certain:
                changed[idx-1] = None
        elif action=="relabel":
            changed[idx-1] = dict(label=label, points=original[idx-1]["points"])
        elif action=="keep" and label!=original[idx-1]["label"]:
            unresolved.append("保留意见与原类别不符")
    if len(seen)!=len(original):
        unresolved.append("未逐个检查全部预标实例")
    shapes = [s for s in changed if s is not None]
    if not shapes:
        unresolved.append("无目标帧必须人工确认")
    if set(present)!={s["label"] for s in shapes}:
        unresolved.append("独立识别的类别与轮廓不一致")
    for s in shapes:
        validate(s,frame["w"],frame["h"])
    if not ready and not unresolved:
        unresolved.append("模型未确认整帧可训练")
    if split != "train":
        unresolved.append("评测样本必须由人确认")
    return dict(route="human" if unresolved else "auto", shapes=shapes, items=details, present=present,
                summary=summary[:240], modelReady=ready, issues=list(dict.fromkeys(unresolved)))


def parse_receipt(frame, split, rec, expected):
    if rec["requestHash"] != expected:
        raise ValueError("请求与原图或配置不匹配")
    if rec.get("error"):
        raise ValueError("服务未返回可用的完整答复")
    if usage_cost(rec.get("usage")) is None or not rec.get("responseId"):
        raise ValueError("缺少用量或调用编号")
    if not (rec.get("model")==MODEL or str(rec.get("model")).startswith(MODEL+"-")):
        raise ValueError("模型标识不匹配")
    return direct(frame,split,json.loads(rec["content"]))


def report(folder, data):
    dest = folder / "bailian"
    manifest = json.loads((dest/"plan.json").read_text(encoding="utf8"))
    if plan(folder,data) != manifest:
        raise ValueError("复核请求与项目不匹配")
    records = {}
    stats = Counter({"requests":0,"completed":0,"metered":0,"auto":0,"human":0,
                     "inputTokens":0,"outputTokens":0,"microCNY":0,"modelReady":0})
    edits = Counter()
    for clip in data["clips"]:
        for frame in clip["frames"]:
            sid = frame["id"]
            req = manifest["frames"][sid]
            path = dest/(sid+".json")
            started = (dest/(sid+".started")).exists()
            status = "unknown" if started else "unsent"
            if started:
                stats["requests"] += 1
            rec = {}
            try:
                if not path.exists() or not started:
                    raise ValueError()
                rec = json.loads(path.read_text(encoding="utf8"))
                cost = usage_cost(rec.get("usage"))
                if cost is not None:
                    stats["metered"] += 1
                    stats["microCNY"] += cost
                    stats["inputTokens"] += rec["usage"]["prompt_tokens"]
                    stats["outputTokens"] += rec["usage"]["completion_tokens"]
                result = parse_receipt(frame,clip["split"],rec,req["requestHash"])
                status = "ok"
                stats["completed"] += 1
                stats["modelReady"] += int(result["modelReady"])
                edits.update(item["action"] for item in result["items"] if not item.get("invalid"))
            except (TypeError,ValueError,KeyError,AttributeError,OverflowError):
                if path.exists():
                    status="invalid"
                message = {"invalid":"云端回执不完整或结构错误","unknown":"请求状态待核实",
                           "unsent":"尚未请求模型"}[status]
                result = dict(route="human",shapes=frame["auto"],items=[],issues=[message],
                              modelReady=False, summary=message)
            elapsed = rec.get("seconds",0) if isinstance(rec,dict) else 0
            stats["seconds"] += elapsed
            stats[result["route"]] += 1
            metered = usage_cost(rec.get("usage")) if isinstance(rec,dict) else None
            result.update(status=status, seconds=elapsed, split=clip["split"], index=frame["index"],
                          usage=rec.get("usage") if metered is not None else None,
                          costMicroCNY=metered)
            records[sid] = result
    stats["seconds"] = round(stats["seconds"],3)
    stats["cnyAtListPrice"] = stats["microCNY"]/UNIT
    return dict(project=data["id"], model=MODEL, stats=dict(stats), operations=dict(edits), frames=records,
                reserveCNY=manifest["maxCostMicroCNY"]/UNIT)


def auto_records(folder, data, human=None):
    """A machine export is always separate and cannot contain val/test or negative frames."""
    results = report(folder,data)
    if human and (human.get("project")!=data["id"] or human.get("purpose")!="review"
                  or human.get("version")!=1):
        raise ValueError("人工复核记录不匹配")
    manual = human["frames"] if human else {}
    records = {}
    for clip in data["clips"]:
        if clip["split"]!="train":
            continue
        for frame in clip["frames"]:
            sid=frame["id"]
            answer=results["frames"][sid]
            if manual.get(sid,{}).get("status","pending")!="pending":
                continue
            if answer["route"]=="auto" and answer["status"]=="ok" and answer["shapes"]:
                records[sid] = dict(status="approved",shapes=answer["shapes"])
    if not records:
        raise ValueError("没有通过模型复核的独立训练帧，未生成训练目录")
    return dict(project=data["id"],version=1,purpose="auto-train",frames=records)
