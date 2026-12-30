"""Build angular runs of repeatedly observed boundaries, without region labels."""

import numpy as np

from .evaluate import samples
from .scale import camera


def rotation(T, f, center):
    _, _, rays = camera(T, f, center)
    axis = rays @ np.r_[center, 1.0]
    axis /= np.linalg.norm(axis)
    return np.stack([axis[::-1] * [1, -1], axis]).T


def fuse(candidates, pitch, R, step_degrees=2.5):
    """Combine votes once per frame and direction. Reject broad or isolated
    modes. Runs stop at angular gaps and depth jumps, including road forks."""
    votes = {}
    for line in candidates:
        q = np.asarray(line["relative_grid_cells"]) @ R * pitch
        for x, y in samples(q, 0.06):
            angle = np.degrees(np.arctan2(x, y))
            idx = round(angle / step_degrees)
            votes.setdefault(idx, {}).setdefault(line["frame"], []).append(np.hypot(x, y))
    runs = []
    current = []
    for idx, frames in sorted(votes.items()):
        if len(frames) < 5:
            continue
        distances = np.array([np.median(v) for v in frames.values()])
        radius = np.median(distances)
        stable = abs(distances - radius) <= max(0.35, 0.06 * radius)
        if stable.sum() < max(5, 0.65 * len(frames)):
            continue
        radius = np.median(distances[stable])
        if current and (
            idx - current[-1][0] > 1 or abs(radius - current[-1][1]) > max(0.55, 0.11 * radius)
        ):
            runs.append(current)
            current = []
        theta = np.deg2rad(idx * step_degrees)
        current.append(
            (idx, radius, [radius * np.sin(theta), radius * np.cos(theta)], int(stable.sum()))
        )
    runs.append(current)
    out = []
    for run in runs:
        if len(run) < 4:
            continue
        out.append(
            dict(
                side="G" + str(len(out) + 1),
                xy_m=[np.round(p[2], 4).tolist() for p in run],
                support_frames=[p[3] for p in run],
            )
        )
    return out
