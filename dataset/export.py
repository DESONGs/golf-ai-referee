"""Separate human-approved samples and machine-only training samples. No implicit negatives."""
import hashlib
import json
import math
import shutil
import tempfile
from collections import Counter
from pathlib import Path

import cv2

from .models import LABELS, digest
from .prepare import dump


def load_project(folder):
    data = json.loads((folder / "project.json").read_text(encoding="utf8"))
    expected = data.pop("id")
    if data["labels"] != LABELS or data["version"] != 1 or expected != hashlib.sha256(
            json.dumps(data, sort_keys=True).encode()).hexdigest():
        raise ValueError("项目已变化，请使用原始 project.json")
    data["id"] = expected
    return data


def inside(folder, relative):
    path = (folder / relative).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError("资源不在项目内")
    return path


def intersects(a, b, c, d):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
           for k in (0, 1)):
        return False
    return orient(a, b, c) * orient(a, b, d) <= 0 and orient(c, d, a) * orient(c, d, b) <= 0


def validate(shape, w, h):
    points = shape["points"]
    if shape["label"] not in LABELS or not 3 <= len(points) <= 2048:
        raise ValueError("类别或轮廓点数无效")
    for point in points:
        if len(point) != 2 or not all(type(x) in (int, float) and math.isfinite(x) and
                                     0 <= x <= bound for x, bound in zip(point, [w, h])):
            raise ValueError("轮廓坐标无效")
    area = 0
    for i, a in enumerate(points):
        b = points[i - 1]
        if a == b:
            raise ValueError("重复顶点")
        area += b[0] * a[1] - a[0] * b[1]
        for j in range(i + 2, len(points)):
            if i == 0 and j == len(points) - 1:
                continue
            if intersects(a, b, points[j], points[j - 1]):
                raise ValueError("轮廓自交，请调整或重画")
    if abs(area) < 4:
        raise ValueError("轮廓面积不足 2 像素")
    return abs(area) / 2


def collect(folder, data, review, example=False, *, machine=False):
    if review.get("project") != data["id"] or review.get("version") != 1:
        raise ValueError("复核文件与本项目不匹配")
    if review.get("purpose") != ("auto-train" if machine else "example" if example else "review"):
        raise ValueError("示例记录与人工复核不能混用")
    records = review["frames"]
    wanted, groups, hashes, approved = set(), {}, {}, []
    states = Counter()
    for clip in data["clips"]:
        split = clip["split"]
        if split not in ("train", "val", "test") or groups.setdefault(clip["group"], split) != split:
            raise ValueError("分组不一致")
        for frame in clip["frames"]:
            sid = frame["id"]
            if sid in wanted or sid != f"{clip['sha256'][:16]}_{frame['index']:07d}":
                raise ValueError("帧编号重复或无效")
            wanted.add(sid)
            rec = records.get(sid, {})
            status = rec.get("status", "pending")
            if status not in ("pending", "edited", "skip", "approved", "negative"):
                raise ValueError(f"{sid} 未知复核状态")
            states[status] += 1
            if status not in ("approved", "negative"):
                continue
            if machine and (split != "train" or status != "approved"):
                raise ValueError("模型审只能输出有轮廓的训练帧")
            shapes = rec["shapes"]
            if not isinstance(shapes, list) or bool(shapes) != (status == "approved"):
                raise ValueError(f"{sid} 空图必须明确确认为负样本，正样本必须有轮廓")
            path = inside(folder, frame["image"])
            if digest(path) != frame["sha256"]:
                raise ValueError(f"{sid} 原图已变化")
            if hashes.setdefault(frame["sha256"], split) != split:
                raise ValueError(f"{sid} 相同图片跨集合")
            im = cv2.imread(str(path))
            if im is None or im.shape[:2] != (frame["h"], frame["w"]):
                raise ValueError(f"{sid} 无法读取或原图尺寸不符")
            items = []
            for n, s in enumerate(shapes, 1):
                try:
                    area = validate(s, frame["w"], frame["h"])
                except ValueError as exc:
                    raise ValueError(f"{sid} 第 {n} 个轮廓 {exc}") from exc
                items.append((LABELS.index(s["label"]), s["points"], area))
            approved.append((clip, frame, path, items))
    if set(records) - wanted:
        raise ValueError("复核文件含未知帧")
    if not approved:
        raise ValueError("尚无已确认画面，不生成训练目录")
    return approved, dict(states)


def export(folder, review_path, out, example=False, *, machine=False):
    data = load_project(folder)
    review = json.loads(review_path.read_text(encoding="utf8")) if review_path else None
    if machine:
        from .audit import auto_records
        if example:
            raise ValueError("示例不能进入模型审导出")
        review = auto_records(folder, data, review)
    if not review:
        raise ValueError("缺少复核文件")
    rows, states = collect(folder, data, review, example, machine=machine)
    if out.exists():
        raise ValueError("导出目录已存在，请改用新目录")
    out.parent.mkdir(exist_ok=True, parents=True)
    cats = [dict(id=i + 1, name=name) for i, name in enumerate(LABELS)]
    coco, lineage, counts = {}, [], Counter()
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        dst = Path(tmp) / "export"
        dst.mkdir()
        for n, (clip, frame, image, objects) in enumerate(rows, 1):
            split, sid, w, h = clip["split"], frame["id"], frame["w"], frame["h"]
            if split not in coco:
                (dst / "images" / split).mkdir(parents=True)
                (dst / "labels" / split).mkdir(parents=True)
                coco[split] = dict(images=[], annotations=[], categories=cats)
            result = coco[split]
            rel = f"images/{split}/{sid}.jpg"
            shutil.copyfile(image, dst / rel)
            result["images"].append(dict(id=n, file_name=rel, width=w, height=h))
            lines = []
            for cls, points, area in objects:
                counts[LABELS[cls]] += 1
                norm = [f"{v / d:.8f}" for p in points for v, d in zip(p, (w, h))]
                lines.append(" ".join([str(cls)] + norm) + "\n")
                xs, ys = zip(*points)
                result["annotations"].append(dict(id=len(result["annotations"]) + 1,
                    category_id=cls + 1, image_id=n, area=area, iscrowd=0,
                    bbox=[min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
                    segmentation=[[v for p in points for v in p]]))
            (dst / "labels" / split / (sid + ".txt")).write_text("".join(lines), encoding="utf8")
            lineage.append(dict(frame=sid, source=clip["sha256"], image=frame["sha256"],
                                seconds=frame["time"], group=clip["group"], split=split,
                                objects=len(objects)))
        for split, doc in coco.items():
            dump(dst / ("instances_" + split + ".json"), doc)
        # Empty validation must never alias the training set.
        has_val = "train" in coco and "val" in coco
        config = dict(train=None, val=None, names=LABELS)
        config.update({s: f"images/{s}" for s in coco})
        config_name = "data.yaml" if has_val and not example else "samples.yaml"
        text = "".join(f"{key}: {json.dumps(value)}\n" for key, value in config.items())
        (dst / config_name).write_text(text, encoding="utf8")
        summary = dict(project=data["id"], purpose=review["purpose"], statuses=states,
                       independentValidation=has_val, labels=dict(counts),
                       splits={s: len(d["images"]) for s, d in coco.items()}, files=lineage)
        if machine:
            from .vision import MODEL
            summary.update(model=MODEL, humanVerified=False)
            summary["statuses"]["machineAccepted"] = summary["statuses"].pop("approved")
            (dst / "AUTO_TRAIN.txt").write_text("模型审通过的训练样本，未经人工确认，不用于验证或测试。\n", encoding="utf8")
        dump(dst / "manifest.json", summary)
        if example:
            (dst / "EXAMPLE.txt").write_text("仅验证数据格式与训练读取，未经人工审核。请勿混入训练集。\n", encoding="utf8")
        dst.rename(out)
    return summary
