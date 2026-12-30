"""Run from repository root with python -m videogeo VIDEO_OR_DIR --out NEW_DIR."""

import argparse
import base64
import csv
import hashlib
import json
import time
from pathlib import Path

import cv2 as cv
import numpy as np

from . import ball, grid, review, scale
from .fusion import fuse, rotation
from .measure import measure
from .plane import Unobservable

HERE = Path(__file__).parent
MEDIA = {".mp4", ".mov", ".m4v", ".avi", ".mkv"}
FAILURES = (OSError, ValueError, TypeError, IndexError, KeyError, cv.error, np.linalg.LinAlgError)


def save(file, obj):
    file.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


def table(file, rows):
    if not rows:
        return
    with file.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_case(path, digest, config):
    sidecar = config or path.with_suffix(".geo.json")
    if not sidecar.exists() and config is None:
        return {}
    case = json.loads(sidecar.read_text(encoding="utf8"))
    if case.get("sha256") != digest:
        raise ValueError("case_hash_mismatch")
    if case.get("frame_origin", 0) != 0:
        raise ValueError("only_zero_based_frames")
    if not 30 < case.get("ball_mm", 42.67) < 60:
        raise ValueError("invalid_ball_mm")
    if case.get("pitch_mm") is not None and not 10 < case["pitch_mm"] < 500:
        raise ValueError("invalid_pitch_mm")
    return case


def project_suggestions(suggestions, G, p, s, factor, center):
    """Tentative grass/paving transitions in the original, unrotated lattice.
    No interpolation between different frames and no automatic side assignment."""
    rows = []
    for e in suggestions:
        H = G[e["frame"]]
        xy = review.in_image(e["polyline_px"], center, factor)
        if (np.c_[xy, np.ones(len(xy))] @ H[2] <= 0).any():
            continue
        q = scale.project(H, xy) - p
        if np.max(np.linalg.norm(q, axis=1)) * s > 25:
            continue
        rows.append({**e, "relative_grid_cells": q.round(4).tolist()})
    return rows


def analyze(path, folder, args, report):
    digest = report["sha256"]
    case = load_case(path, digest, args.case)
    info = ball.analyse(path)
    report["clip"] = {k: v for k, v in info.items() if k != "points"}
    report["track_count"] = len(info["points"])
    if not info["points"]:
        raise Unobservable(info["status"])
    table(folder / "track.csv", info["points"])
    end = info["points"][-1]["i"]
    first, last = case.get(
        "segment",
        [max(0, end - round(info["fps"])), min(info["frames"] - 1, end + round(6 * info["fps"]))],
    )
    if not 0 <= first < last < info["frames"]:
        raise ValueError("invalid_segment")
    report.update(
        segment=[first, last],
        input_mode="manual_edges" if case.get("edges") else "unassisted",
        assumed_ball_mm=case.get("ball_mm", 42.67),
    )
    suggestions = []
    window = args.window or (31 if max(info["height"], info["width"]) < 960 else 25)
    report["window"] = window
    data, crops, f, fs, factor = measure(path, info, first, last, window, suggestions)
    center = data[-1]
    G, stats = grid.solve(*data, f, first)
    p, s, metrics, details = scale.recover(
        G, crops, center, f, report["assumed_ball_mm"], case.get("pitch_mm")
    )
    metrics["ball_diameter_px_median"] = round(metrics["ball_diameter_px_median"] / factor, 2)
    for obs in details:
        obs["diameter_px"] = round(obs["diameter_px"] / factor, 3)
    maps = review.world(G, p, s, center, f, factor, case)
    table(folder / "quality.csv", stats)
    table(folder / "scale.csv", details)
    candidates = project_suggestions(suggestions, G, p, s, factor, center)
    save(folder / "unverified_edges.json", candidates)
    # No annotated edge pixels or hole coordinates enter the boundary detector.
    view = maps["view_frame"]
    auto = fuse(candidates, s, rotation(G[view], f, center))
    paths = {a["side"]: [np.array(a["xy_m"])] for a in auto}
    maps["auto_edges"] = auto
    maps["auto_sides"] = review.screen(paths, np.array(maps["targets_xy_m"]))
    report["auto_runs"] = len(auto)
    # Transform original pixels to a metric coordinate system with the ball as
    # origin, axes parallel to the lattice (review.world rotates for display).
    A = np.array([[factor, 0, (factor - 1) / 2], [0, factor, (factor - 1) / 2], [0, 0, 1.0]])
    B = np.array([[s, 0, -s * p[0]], [0, s, -s * p[1]], [0, 0, 1.0]])
    mats = {i: (B @ g @ A).tolist() for i, g in G.items()}
    save(
        folder / "pixel_to_ground.json",
        dict(axes="lattice", origin="ball_contact", units="m", matrices=mats),
    )
    report.update(
        focal_px=round(f / factor, 2),
        focal_frames=len(fs),
        grid_frames=len(G),
        scale=metrics,
        max_step_median_cells=max(q["link_cells"] for q in stats),
        automatic_edge_proposals=len(candidates),
        map=maps,
        manual_edges=case.get("edges", []),
        target_sweep=case.get("target_sweep"),
    )
    if args.stress:
        report["stress"] = review.sensitivity(data, crops, f, fs, factor, case, G)
    report["status"] = "geometry_for_review"
    if (
        args.portable
        and path.suffix.lower() == ".mp4"
        and (maps["sides"] or auto)
        and maps["targets_xy_m"]
    ):
        raw = json.dumps({**report, "track": info["points"]}, ensure_ascii=False, allow_nan=False)
        raw = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        html = (HERE / "viewer.html").read_text(encoding="utf8")
        media = base64.b64encode(path.read_bytes()).decode("ascii")
        (folder / "map.html").write_text(
            html.replace("__VIDEO__", media).replace("__DATA__", raw), encoding="utf8"
        )


def group_index(file):
    if file is None:
        return {}
    with file.open(encoding="utf-8-sig", newline="") as f:
        mapping = {}
        splits = {}
        for row in csv.DictReader(f):
            name = row["file"]
            group = row["group"]
            split = row["split"]
            if (
                not group
                or not split
                or name in mapping
                or splits.setdefault(group, split) != split
            ):
                raise ValueError("duplicate_file_or_group_leakage")
            mapping[name] = (group, split)
        return mapping


def run(args):
    root = args.input.resolve()
    if root.is_file():
        paths = [root]
        base = root.parent
    elif root.is_dir():
        if args.case is not None:
            raise ValueError("use_per_video_sidecars_in_batch")
        if args.out.resolve().is_relative_to(root):
            raise ValueError("place_output_outside_input_directory")
        paths = sorted(
            p
            for p in root.rglob("*")
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in MEDIA
        )
        base = root
    else:
        raise ValueError("invalid_input")
    if not paths:
        raise ValueError("no_videos")
    groups = group_index(args.groups)
    seen = {}
    queue = []
    for path in paths:
        name = path.relative_to(base).as_posix()
        digest = sha(path)
        if args.groups and name not in groups:
            raise ValueError("file_missing_from_groups")
        group, split = groups.get(name, (digest[:12], "unassigned"))
        if digest in seen and seen[digest] != (group, split):
            raise ValueError("duplicate_video_group_conflict")
        seen[digest] = (group, split)
        queue.append((path, name, digest, group, split))
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for i, (path, name, digest, group, split) in enumerate(queue, 1):
        start = time.monotonic()
        folder = args.out / f"clip-{i:03d}"
        folder.mkdir()
        report = dict(
            sha256=digest,
            window=args.window,
            opencv=cv.__version__,
            numpy=np.__version__,
            status="unresolved",
            allow_auto_issue=False,
            nearest_complete_relief_point=None,
            drop_area=None,
            decision="manual_review_required",
        )
        try:
            analyze(path, folder, args, report)
        except FAILURES as e:
            report.update(
                status="unresolved" if isinstance(e, Unobservable) else "error", reason=str(e)
            )
        save(folder / "review.json", report)
        rows.append(
            dict(
                file=name,
                group=group,
                split=split,
                sha256=digest,
                output=folder.name,
                status=report["status"],
                reason=report.get("reason", ""),
                ball_observations=report.get("track_count", 0),
                grid_frames=report.get("grid_frames", 0),
                pitch_mm=report.get("scale", {}).get("pitch_mm_used", ""),
                auto_issue=False,
                seconds=round(time.monotonic() - start, 2),
            )
        )
        table(args.out / "index.csv", rows)
        print(folder.name, report["status"], report.get("reason", ""), flush=True)
    return int(any(r["status"] == "error" for r in rows))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--case", type=Path, help="SHA-bound manual sidecar for a single video")
    cli.add_argument("--groups", type=Path, help="file,group,split manifest as in data/pipeline")
    cli.add_argument(
        "--stress", action="store_true", help="Run camera, contour and grid perturbations"
    )
    cli.add_argument(
        "--portable",
        action="store_true",
        help="Embed MP4 in a local review with supplied edges and proxy directions",
    )
    cli.add_argument(
        "--window",
        type=int,
        choices=[21, 25, 31],
        default=None,
        help="First-pass optical flow window",
    )
    args = cli.parse_args()
    cv.setNumThreads(4)
    try:
        return run(args)
    except FAILURES as e:
        cli.error(str(e))


if __name__ == "__main__":
    raise SystemExit(main())
