"""Compare projected edge proposals against reviewed polylines for the SAME clip.

One-way coverage only. The reference is sparse, so unmatched predictions are
not automatically false positives. Measurements share the monocular ground map.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .plane import project


def samples(points, step=0.20):
    out = []
    for a, b in zip(points, points[1:]):
        length = float(np.linalg.norm(b - a))
        if length < 1e-6:
            continue
        n = int(np.ceil(length / step))
        out.extend(a + (b - a) * (i + 0.5) / n for i in range(n))
    return out


def coverage(matrices, edges, predictions):
    def ground(i, p):
        H = np.array(matrices[str(i)])
        return project(H, p)

    proposals = []
    for item in predictions:
        i = item["frame"]
        if str(i) not in matrices:
            continue
        p = ground(i, item["polyline_px"])
        for a, b in zip(p, p[1:]):
            if np.linalg.norm(a - b) > 1e-6:
                proposals.append((i, a, b))
    groups = {}
    for edge in edges:
        xy = ground(edge["frame"], edge["px"])
        groups.setdefault(edge["side"], []).extend(samples(xy))
    by_side = {}
    for label, points in groups.items():
        if not points:
            continue
        q = np.asarray(points)
        best = {}
        for frame, a, b in proposals:
            d = b - a
            t = np.clip((q - a) @ d / (d @ d), 0, 1)
            distances = np.linalg.norm(q - a - t[:, None] * d, axis=1)
            best[frame] = np.minimum(best.get(frame, np.inf), distances)
        errors = np.array(list(best.values())) if best else np.full((1, len(q)), np.inf)
        by_side[label] = dict(
            samples=len(q),
            within_25cm=int((errors.min(axis=0) <= 0.25).sum()),
            within_50cm=int((errors.min(axis=0) <= 0.50).sum()),
            within_25cm_two_frames=int(((errors <= 0.25).sum(axis=0) >= 2).sum()),
        )
    return by_side


def alignment(source, target, tolerance=0.25):
    """Directed polyline agreement in the shared map, without ID matching."""
    pts = np.array([p for e in source for p in samples(np.asarray(e["xy_m"]))])
    if not len(pts):
        return dict(samples=0, matched=0)
    best = np.full(len(pts), np.inf)
    for edge in target:
        xy = np.asarray(edge["xy_m"])
        for a, b in zip(xy, xy[1:]):
            d = b - a
            if d @ d < 1e-12:
                continue
            t = np.clip((pts - a) @ d / (d @ d), 0, 1)
            best = np.minimum(best, np.linalg.norm(pts - a - t[:, None] * d, axis=1))
    return dict(samples=len(pts), matched=int((best <= tolerance).sum()))


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path, help="output clip folder with reviewed edges")
    parser.add_argument(
        "--predictions", type=Path, help="JSON object with sha256 and edges, in decoded pixels"
    )
    args = parser.parse_args()
    result = read(args.clip / "review.json")
    if not result.get("manual_edges"):
        parser.error("missing_reviewed_edges")
    if args.predictions:
        external = read(args.predictions)
        if external.get("sha256") != result["sha256"]:
            parser.error("clip_hash_mismatch")
        predictions = external["edges"]
    else:
        predictions = read(args.clip / "unverified_edges.json")
    matrices = read(args.clip / "pixel_to_ground.json")["matrices"]
    summary = {"all_frame_proposals": coverage(matrices, result["manual_edges"], predictions)}
    same = []
    for edge in result["manual_edges"]:
        matches = [p for p in predictions if p["frame"] == edge["frame"]]
        counts = coverage(matrices, [edge], matches).get(edge["side"])
        if counts:
            same.append(counts)
    summary["same_frame_proposals"] = {
        k: sum(r[k] for r in same) for k in ("samples", "within_25cm", "within_50cm")
    }
    if not args.predictions:
        manual = result["map"]["edges"]
        auto = result["map"]["auto_edges"]
        summary["manual_to_fused_25cm"] = alignment(manual, auto)
        summary["fused_to_manual_25cm"] = alignment(auto, manual)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
