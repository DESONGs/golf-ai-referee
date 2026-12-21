"""Explicit DashScope Beijing requests with a local, resumable spend journal."""
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests

from .vision import MAX_OUTPUT, MODEL, request_for

# Integer millionths of CNY, standard non-thinking tier up to 32K input.
# https://help.aliyun.com/zh/model-studio/model-pricing
INPUT = 1
OUTPUT = 10
RESERVE = 32768 * INPUT + MAX_OUTPUT * OUTPUT
UNIT = 1_000_000
API = "/compatible-mode/v1/chat/completions"
ROOT = Path(__file__).resolve().parent.parent


def credentials(root=ROOT):
    keys = ("DASHSCOPE_API_KEY", "DASHSCOPE_WORKSPACE_ID")
    cfg = {key:os.getenv(key, "").strip() for key in keys}
    env = root / ".env.local"
    if env.is_file() and not env.is_symlink():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, val = line.strip().removeprefix("export ").partition("=")
            if name.strip() in keys and val.strip():
                cfg[name.strip()] = val.strip().split(" #",1)[0].strip().strip("'\"")
    key, space = [cfg[name] for name in keys]
    if not re.fullmatch(r"[A-Za-z0-9_.-]{16,256}", key):
        raise ValueError("请在仓库根目录 .env.local 配置有效的 DASHSCOPE_API_KEY，未发送请求")
    if space and not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", space):
        raise ValueError("DASHSCOPE_WORKSPACE_ID 格式不正确，未发送请求")
    host = space+".cn-beijing.maas.aliyuncs.com" if space else "dashscope.aliyuncs.com"
    return key, "https://"+host+API


def amount(text):
    try:
        value = Decimal(str(text))
        if value.is_finite() and 0 < value <= 100000:
            return int(value * UNIT)
    except InvalidOperation:
        pass
    raise ValueError("请明确指定本次预算 --budget-cny，单位元")


def plan(folder, data):
    results = {}
    for clip in data["clips"]:
        for frame in clip["frames"]:
            _, meta = request_for(folder, frame)
            results[frame["id"]] = dict(split=clip["split"], index=frame["index"], **meta)
    return dict(project=data["id"], model=MODEL, region="cn-beijing", frames=results,
                tierInputCap=32768, outputCap=MAX_OUTPUT, maxCostMicroCNY=RESERVE*len(results),
                inputPerMillionCNY=INPUT, outputPerMillionCNY=OUTPUT)


def write_once(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())


def usage_cost(usage):
    if not isinstance(usage, dict):
        return None
    a, b = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if type(a) is not int or type(b) is not int or a <= 0 or b < 0:
        return None
    return a*INPUT+b*OUTPUT


def post(wire, key, endpoint):
    # No redirects, SDK retries, cookies, credential discovery or remote media links.
    with requests.Session() as session:
        session.trust_env = False
        response = session.post(endpoint, data=wire, headers={
            "Authorization":"Bearer "+key, "Content-Type":"application/json"
        }, allow_redirects=False, timeout=(15, 110))
        if response.status_code != 200:
            return dict(error="HTTP "+str(response.status_code))
        body = response.json()
        usage = body.get("usage") or {}
        record = dict(model=body.get("model"), responseId=body.get("id"),
                      usage={k:usage.get(k) for k in ("prompt_tokens","completion_tokens","total_tokens")})
        if record["model"] not in (MODEL, None) and not str(record["model"]).startswith(MODEL+"-"):
            return dict(**record, error="返回模型不匹配")
        choices = body.get("choices") or []
        if not choices or choices[0].get("finish_reason") != "stop":
            return dict(**record, error="模型未正常完成")
        text = choices[0]["message"]["content"]
        if not isinstance(text, str) or key in text:
            return dict(**record, error="内容不合规")
        return dict(**record, content=text)


def run(folder, data, budget, send=False):
    dest = folder / "bailian"
    dest.mkdir(exist_ok=True)
    manifest = plan(folder, data)
    cfg = dest / "plan.json"
    if cfg.exists():
        if json.loads(cfg.read_text(encoding="utf8")) != manifest:
            raise ValueError("输入或调用配置已变化，保留已有请求记录，不自动重发")
    else:
        write_once(cfg, manifest)
    total = len(manifest["frames"])
    print(f"北京区 {MODEL} · {total} 帧 · 每帧至多一次 · 预留 ¥{total*RESERVE/UNIT:.6f}", flush=True)
    if not send:
        return
    limit = amount(budget)
    if limit < manifest["maxCostMicroCNY"]:
        raise ValueError("总预算未覆盖保守预留，未发送新请求。可缩小批次。")
    key, endpoint = credentials()
    spent = 0
    for clip in data["clips"]:
        for frame in clip["frames"]:
            sid = frame["id"]
            claim, answer = dest/(sid+".started"), dest/(sid+".json")
            req_hash = manifest["frames"][sid]["requestHash"]
            if claim.exists():
                if not answer.exists():
                    raise ValueError(f"第 {frame['index']} 帧上次发送状态未知，停止且不重试")
                rec = json.loads(answer.read_text(encoding="utf8"))
                if rec["requestHash"] != req_hash:
                    raise ValueError("请求摘要不一致")
                print(f"第 {frame['index']} 帧使用已有回执，未重复调用")
            else:
                if answer.exists() or spent+RESERVE > limit:
                    raise ValueError("回执冲突或剩余预算不足")
                wire, meta = request_for(folder, frame)
                if meta["requestHash"] != req_hash:
                    raise ValueError("图片或请求参数发生变化")
                write_once(claim, dict(requestHash=req_hash, reservedMicroCNY=RESERVE))
                t0 = time.monotonic()
                try:
                    rec = post(wire, key, endpoint)
                except (requests.RequestException, KeyError, ValueError, TypeError, AttributeError) as exc:
                    rec = dict(error=type(exc).__name__)
                rec.update(seconds=round(time.monotonic()-t0, 3), requestHash=req_hash)
                write_once(answer, rec)
            if "error" in rec:
                raise ValueError(f"第 {frame['index']} 帧 {rec['error']}，停止且不自动重试")
            cost = usage_cost(rec.get("usage"))
            if cost is None or rec["usage"]["prompt_tokens"]>32768 or rec["usage"]["completion_tokens"]>MAX_OUTPUT:
                raise ValueError("用量不明或超过首档，停止新调用")
            spent += cost
            print(f"第 {frame['index']} 帧 · {rec['seconds']}s · 累计标价 ¥{spent/UNIT:.6f}", flush=True)
    return spent
