"""Estimate the angular diameter of the ball, then measure one paving pitch."""

import cv2 as cv
import numpy as np

from .plane import Unobservable, project


def camera(T, f, center):
    """Return camera foot, plane distance (both in grid steps), camera→world rays."""
    K = np.array([[f, 0, center[0]], [0, f, center[1]], [0, 0, 1.0]])
    M = np.linalg.inv(K) @ np.linalg.inv(T)
    # Resolve sign by checking a visible patch below the principal point.
    sample = project(T, [center * [1, 1.5]])[0]
    M *= np.sign(M[2] @ np.r_[sample, 1]) / np.linalg.norm(M[:, :2], axis=0).mean()
    U, s, Vt = np.linalg.svd(M[:, :2], full_matrices=False)
    if min(s) < 0.88:
        raise Unobservable("nonmetric_grid")
    R = U @ Vt
    # Use the fitted columns for translation so changing the grid origin
    # does not move a camera when the estimated columns are slightly skew.
    foot = -np.linalg.lstsq(M[:, :2], M[:, 2], rcond=None)[0]
    h = np.linalg.norm(M[:, 2] + M[:, :2] @ foot)
    return foot, h, R.T @ np.linalg.inv(K)


def contour(crop, xy, center, f, highlight):
    """Search on a cone of rays around the centroid, even off-axis.

    Opposite edge pairs reduce bias from the bright centre and lower shadow.
    The highlight threshold only initializes the search radius.
    """
    ray = np.r_[xy - center, f]
    ray /= np.linalg.norm(ray)
    u = np.cross(ray, [0, 1, 0])
    u /= np.linalg.norm(u)
    v = np.cross(ray, u)
    theta = np.arange(64) * np.pi / 32
    dirs = np.cos(theta[:, None]) * u + np.sin(theta[:, None]) * v
    initial = highlight * 0.5 * ray[2] ** 1.5 / f
    r = np.linspace(0.45, 1.85, 57) * initial
    rays = ray + dirs[:, None, :] * r[None, :, None]
    uv = center + f * rays[:, :, :2] / rays[:, :, 2:]
    xy0 = np.rint(xy) - np.array(crop.shape[::-1]) // 2
    samples = cv.remap(crop.astype("float32"), (uv - xy0).astype("float32"), None, cv.INTER_LINEAR)
    grad = samples[:, :-6] - samples[:, 6:]
    peak = np.argmax(grad, axis=1)
    ok = (grad.max(axis=1) > 18) & (peak > 0) & (peak < grad.shape[1] - 1)
    ok = ok[:32] & ok[32:]
    if ok.sum() < 16:
        return None
    radius = r[peak + 3]
    spans = (radius[:32] + radius[32:])[ok]
    diameter = float(np.median(spans))
    if np.percentile(abs(spans - diameter), 75) > 0.18 * diameter:
        return None
    return diameter, diameter * f / ray[2] ** 1.5, int(ok.sum())


def recover(grid, crops, center, f, ball_mm=42.67, pitch_mm=None, bias_px=0.0):
    rad = ball_mm / 2000.0
    rows = []
    for i, (im, xy, highlight) in crops.items():
        if i not in grid or highlight < 7:
            continue
        arc = contour(im, xy, center, f, highlight)
        if arc is None:
            continue
        ang, px, n = arc
        ang *= 1 + bias_px / px
        C, h, _ = camera(grid[i], f, center)
        ground = project(grid[i], [xy])[0]
        distance = rad / np.sin(np.arctan(ang / 2))
        # Centre of a resting ball is one radius above its footprint.
        # range = (pitch - radius/height_cells) * norm(ground ray in cells)
        pitch = distance / np.hypot(h, np.linalg.norm(ground - C)) + rad / h
        rows.append((i, px, n, distance, pitch, C, h, ground))
    if len(rows) < 5:
        raise Unobservable("insufficient_ball_edges")
    pitches = np.array([row[4] for row in rows])
    raw = float(np.median(pitches))
    pitch = raw if pitch_mm is None else pitch_mm / 1000.0
    points = [C + (g - C) * (1 - rad / (h * pitch)) for _, _, _, _, _, C, h, g in rows]
    p = np.median(points, axis=0)
    stats = dict(
        ball_frames=len(rows),
        ball_diameter_px_median=round(float(np.median([r[1] for r in rows])), 2),
        inferred_pitch_mm=round(raw * 1000, 2),
        pitch_mm_used=round(pitch * 1000, 2),
        pitch_p10_p90_mm=np.round(np.percentile(pitches, [10, 90]) * 1000, 2).tolist(),
        contact_p90_cells=round(float(np.percentile(np.linalg.norm(points - p, axis=1), 90)), 3),
        scale_source="measured_pitch" if pitch_mm is not None else "assumed_ball",
    )
    if stats["contact_p90_cells"] > 0.5:
        raise Unobservable("ball_not_stationary_on_grid")
    if np.percentile(abs(pitches / raw - 1), 90) > 0.22:
        raise Unobservable("scale_inconsistent")
    if pitch_mm is not None and abs(pitch / raw - 1) > 0.25:
        raise Unobservable("measured_pitch_conflicts_with_sphere")
    details = [
        dict(
            frame=i,
            diameter_px=round(px, 3),
            opposite_pairs=n,
            range_m=round(float(r), 3),
            pitch_mm=round(float(t) * 1000, 2),
        )
        for i, px, n, r, t, *_ in rows
    ]
    return p, pitch, stats, details
