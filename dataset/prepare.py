"""Select review frames from source PTS, speech, visual quality and teacher output."""
import csv
import hashlib
import json
import subprocess
import time
from collections import Counter

import cv2
import numpy as np

from .models import LABELS, PROMPTS, Speech, Teacher, digest


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def sources(path, groups=None):
    root = path if path.is_dir() else path.parent
    files = sorted(f for f in path.rglob("*") if f.suffix.lower() in {
        ".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".3gp"} and f.is_file()
        and not f.name.startswith("._")) if path.is_dir() else [path]
    if not files or not path.exists():
        raise ValueError("没有找到输入视频")
    mapping, split_by_group = {}, {}
    if groups:
        with groups.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                name, group, split = [row[k].strip() for k in ("file", "group", "split")]
                if not group or split not in ("train", "val", "test") or name in mapping:
                    raise ValueError(f"分组表无效或文件重复 {name}")
                if split_by_group.setdefault(group, split) != split:
                    raise ValueError(f"同组跨集合 {group}")
                mapping[name] = group, split
    seen, unique, duplicates = {}, [], []
    for i, video in enumerate(files, 1):
        rel = video.relative_to(root).as_posix()
        if groups and rel not in mapping:
            raise ValueError(f"分组表缺少 {rel}")
        key = digest(video)
        group, split = mapping.get(rel, (key[:16], "train"))
        if key in seen:
            original, g, s = seen[key]
            if (group, split) != (g, s):
                raise ValueError(f"同一文件分组不一致 {rel}")
            duplicates.append(dict(file=i, duplicateOf=original))
            continue
        seen[key] = i, group, split
        unique.append((video, dict(index=i, sha256=key, group=group, split=split)))
    return unique, duplicates


def frames(path):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        if not cap.isOpened():
            raise ValueError("视频无法打开")
        cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1)
        fps = cap.get(cv2.CAP_PROP_FPS)
        last, n = -1, 0
        while True:
            ok, im = cap.read()
            if not ok:
                break
            sec = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if not np.isfinite(sec) or sec <= last:
                if not 0 < fps <= 1000:
                    raise ValueError("缺少可用时间戳和帧率")
                sec = max(0., last + 1 / fps)
            yield n, round(sec, 5), im
            last, n = sec, n + 1
        if not n:
            raise ValueError("没有可解码的画面")
        expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if expected > n + max(3, n * .05):
            raise ValueError(f"视频可能损坏，仅读到 {n}/{expected} 帧")
    finally:
        cap.release()


def rank_frames(path):
    scores, prev = [], None
    for idx, sec, im in frames(path):
        gray = cv2.cvtColor(cv2.resize(im, (192, 144), interpolation=cv2.INTER_AREA),
                            cv2.COLOR_BGR2GRAY)
        motion = float(cv2.absdiff(prev, gray).mean()) if prev is not None else 0
        sharp = float(cv2.Laplacian(gray, cv2.CV_32F).var())
        scores.append(dict(index=idx, time=sec, sharp=round(sharp, 2),
                           motion=round(motion, 2), contrast=round(float(gray.std()), 2)))
        prev = gray
    sharp_ref = max(1, np.percentile([s["sharp"] for s in scores], 90))
    for s in scores:
        s["quality"] = round(float(.6 * min(1, s["sharp"] / sharp_ref) +
                             .25 / (1 + s["motion"] / 12) + .15 * min(1, s["contrast"] / 35)), 4)
    return scores


def sample(scores, cues, rate):
    windows = {}
    for s in scores:
        t = s["time"]
        s["speech"] = any(-.35 <= t - sec <= .95 for sec, _ in cues)
        if not rate:
            continue
        # A short pause after a spoken cue deserves a denser search for small targets.
        freq = max(rate, 12) if s["speech"] else rate
        k = freq, int(t * freq)
        if k not in windows or s["quality"] > windows[k]["quality"]:
            windows[k] = s
    return set(s["index"] for s in windows.values()) if rate else set(range(len(scores)))


def select(rows, count):
    """Greedy coverage with a reserved hard example and a second ball viewpoint."""
    kept = []

    def best(label=None, *, missing=False, reason):
        candidates = []
        for row in rows:
            if len(kept) >= count:
                break
            if label and label not in row["hits"] or missing and "ball" in row["hits"]:
                continue
            gap = min((abs(row["time"] - x["time"]) for x in kept), default=999)
            if gap < .32 or any(cv2.absdiff(row["thumb"], x["thumb"]).mean() < 3 for x in kept):
                continue
            relevance = row["hits"].get(label, 0)
            q = row["quality"]
            if label:
                score = relevance + .10 * q
            else:
                span = max(1., rows[-1]["time"] / count)
                score = .52 * min(1.5, gap / span) + .35 * q + .15 * row["speech"]
            candidates.append((score, row))
        if candidates:
            row = max(candidates, key=lambda item: item[0])[1]
            row["reason"] = reason
            kept.append(row)

    best("ball", reason="小球候选")
    best(missing=True, reason="检查漏球")
    for label in ("curb", "flagstick", "stake", "grass"):
        best(label, reason="地物核对")
    best("ball", reason="小球对照")
    best("paving", reason="铺面核对")
    while len(kept) < count:
        before = len(kept)
        best(reason="时段补充")
        if before == len(kept):
            break
    return sorted(kept, key=lambda s: s["time"])


def process(video, info, folder, teacher, asr, rate, count):
    start = time.perf_counter()
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,start_time", "-of", "json", str(video)]))
    streams = {s["codec_type"]: s for s in reversed(probe["streams"])}
    info["duration"] = float(probe.get("format", {}).get("duration", 0))
    folder.mkdir()
    if "audio" not in streams or asr is None:
        speech = dict(state="无音轨" if "audio" not in streams else "已关闭", text="", cues=[])
    else:
        try:
            speech = asr.transcribe(video)
            def offset(kind):
                return float(streams[kind].get("start_time", 0))
            for cue in speech["cues"]:
                cue[0] = round(cue[0] + offset("audio") - offset("video"), 3)
        except (ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
            speech = dict(state=f"转写失败 ({type(exc).__name__})", text="", cues=[])
    info["asr"] = speech
    scores = rank_frames(video)
    info["decoded"] = len(scores)
    info["duration"] = info["duration"] or scores[-1]["time"]
    wanted = sample(scores, speech["cues"], rate)
    rows = []
    for i, _, im in frames(video):
        if i not in wanted:
            continue
        row = scores[i]
        row["thumb"] = cv2.resize(im, (24, 24), interpolation=cv2.INTER_AREA)
        row["auto"] = teacher.predict(im)
        row["hits"] = {label: max(s["score"] for s in row["auto"] if s["label"] == label)
                       for label in {s["label"] for s in row["auto"]}}
        rows.append(row)
        if len(rows) % 50 == 0:
            print(f"  {len(rows)}/{len(wanted)}", flush=True)
    info["scanned"] = len(rows)
    info["hits"] = dict(Counter(label for row in rows for label in row["hits"]))
    chosen = {s["index"]: s for s in select(rows, count)}
    with (folder / "scan.jsonl").open("w", encoding="utf8") as f:
        for s in scores:
            s.pop("thumb", None)
            print(json.dumps(s, ensure_ascii=False), file=f)
    result = []
    for i, _, im in frames(video):
        if i in chosen:
            sid = f"{info['sha256'][:16]}_{i:07d}"
            jpg = folder / (sid + ".jpg")
            if not cv2.imwrite(str(jpg), im, [cv2.IMWRITE_JPEG_QUALITY, 97]):
                raise OSError("无法写入原图")
            result.append(dict(**chosen[i], id=sid, w=im.shape[1], h=im.shape[0],
                               image=folder.name + "/" + jpg.name, sha256=digest(jpg)))
    if len(chosen) != len(result) or not result:
        raise ValueError("候选画面解码不一致")
    info["frames"] = result
    video_preview = folder / "preview.mp4"
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
                        "-map", "0:v:0", "-map", "0:a:0?", "-vf",
                        "scale=720:720:force_original_aspect_ratio=decrease:force_divisible_by=2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
                        "-preset", "fast", "-c:a", "aac", "-b:a", "80k",
                        "-movflags", "+faststart", str(video_preview)], check=True)
        info["preview"] = folder.name + "/" + video_preview.name
    except subprocess.CalledProcessError:
        info["previewError"] = "预览转码失败，请对照源片"
    info["seconds"] = round(time.perf_counter() - start, 2)


def prepare(args):
    source, out = args.source.resolve(), args.out.resolve()
    if source.is_dir() and out.is_relative_to(source):
        raise ValueError("请将输出放在原始视频目录外")
    unique, duplicates = sources(source, args.groups)
    if out.exists():
        raise ValueError("输出目录已存在，请指定新目录以保留已有复核")
    if not 1 <= args.count <= 40 or not 0 <= args.scan_fps <= 120:
        raise ValueError("每片选帧数须为 1–40，扫描帧率为 0–120，0 表示逐帧")
    start = time.perf_counter()
    teacher = Teacher(args.models)
    asr = None if args.no_asr else Speech(args.models)
    out.mkdir(parents=True)
    # Kept out of the review page. Operators can trace a failed, skipped or duplicated
    # input without putting personal filenames in the annotation project.
    index = {info["index"]: str(video.relative_to(source if source.is_dir() else source.parent))
             for video, info in unique}
    dump(out / "source-index.json", index)
    data = dict(version=1, title=args.title, labels=LABELS, teacher="YOLOE-26s-seg",
                prompts=PROMPTS, asr="SenseVoice" if asr else None,
                scanFps=args.scan_fps, limit=args.count, duplicates=duplicates,
                grouped=bool(args.groups), clips=[], failed=[])
    for video, info in unique:
        print(f"处理视频 {info['index']} · {info['sha256'][:10]}", flush=True)
        try:
            process(video, info, out / f"clip-{info['index']:03d}", teacher, asr,
                    args.scan_fps, args.count)
        except (ValueError, cv2.error, subprocess.CalledProcessError) as exc:
            print(f"视频 {info['index']} 失败，{type(exc).__name__}。请检查原件。")
            data["failed"].append(dict(index=info["index"], sha256=info["sha256"],
                                       error=str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
            continue
        print(f"  扫描 {info['scanned']}/{info['decoded']}，选中 {len(info['frames'])}，"
              f"候选帧 {info['hits']}，{info['seconds']} 秒", flush=True)
        data["clips"].append(info)
    data["seconds"] = round(time.perf_counter() - start, 2)
    data["id"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    dump(out / "project.json", data)
    if not data["clips"]:
        raise ValueError("没有可处理的视频，详见 project.json")
    return data
