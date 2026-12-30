"""Propose grass/road seams for review. No knowledge of labels or frame IDs."""

import cv2 as cv
import numpy as np


def margins(frame):
    h, w = frame.shape[:2]
    s = max(w, h) / 1280
    step = max(1, round(3 * s))
    k = max(3, round(8 * s)) | 1
    # Sample the whole column. The lower edge of grass can be well above
    # the brick contact point because a curb casts a dark strip underneath.
    b, g, r = cv.split(cv.blur(frame, (k, max(3, k // 2)))[:, ::step].astype(np.float32))
    u = g - b
    v = r - g
    vegetation = (u > 17) & (u > 1.7 * v) & (g > 35)
    paving = (v > 7) & (v > 0.65 * u) & (u > -2) & (r > 72)

    def profile(channel, left, right):
        # Vertical mean in a band around every trial boundary.
        a = round(left * s)
        length = max(1, round((right - left) * s))
        z = np.vstack(
            [
                np.zeros((1, channel.shape[1]), np.float32),
                np.cumsum(channel, axis=0, dtype=np.float32),
            ]
        )
        i = np.arange(h) + a
        return (z[np.clip(i + length, 0, h)] - z[np.clip(i, 0, h)]) / length

    grass = profile(vegetation, -55, -9)
    road = profile(paving, 3, 42)
    onward = profile(paving, 42, 120)
    green_edge = profile(u - v, -9, 0) - profile(u - v, 0, 9)
    brightness = profile(g, 0, 7) - profile(g, -7, 0)
    # A green-to-brick change helps in full sun. The positive luminance
    # step helps when a shadow separates the plants from the paving.
    score = (
        grass * 0.6
        + road
        + 0.4 * onward
        + np.clip(green_edge / 50, -0.3, 0.6)
        + np.clip(brightness / 55, -0.4, 0.9)
    )
    valid = (grass > 0.26) & (road > 0.60) & (onward > 0.46)
    valid[: round(h * 0.27)] = False
    score[~valid] = -1
    vs = np.argmax(score, axis=0)
    xs = np.arange(len(vs))
    keep = score[vs, xs] > 1.58
    pts = np.stack([xs[keep] * step, vs[keep]], axis=1).astype(np.float32)
    if len(pts) < 12:
        return []
    gaps = np.flatnonzero(np.linalg.norm(np.diff(pts, axis=0), axis=1) > max(9, 22 * s)) + 1
    lines = []
    for a in np.split(pts, gaps):
        if len(a) < 12 or a[-1, 0] - a[0, 0] < 0.10 * w:
            continue
        vx, vy, cx, cy = cv.fitLine(a, cv.DIST_HUBER, 0, 0.01, 0.01).ravel()
        if abs(vx) < 0.35:
            continue
        ok = np.abs((a[:, 0] - cx) * vy - (a[:, 1] - cy) * vx) < max(5, 14 * s)
        if ok.mean() < 0.62:
            continue
        q = a[ok]
        if q[-1, 0] - q[0, 0] < 0.10 * w:
            continue
        path = cv.approxPolyDP(q.reshape(-1, 1, 2), max(2, 4 * s), False).reshape(-1, 2)
        lines.append(dict(polyline_px=path.astype(int).tolist(), support=int(len(q))))
    return sorted(lines, key=lambda item: -item["support"])[:4]
