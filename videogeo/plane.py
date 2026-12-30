"""Measure two seam families, transfer the horizon through adjacent ground patches.

The working image has long side 1280. The principal point is assumed centered.
Horizon coordinates live in a frame centered there with 900 px as the unit.
"""

import cv2 as cv
import numpy as np

UNIT = 900.0


class Unobservable(ValueError):
    """Measurements are insufficient. Never substitute default world coordinates."""


def project(H, xy):
    pts = np.asarray(xy, float).reshape(-1, 2)
    m = np.c_[pts, np.ones(len(pts))] @ H.T
    if not np.isfinite(m).all() or np.any(abs(m[:, 2]) < 1e-9):
        raise Unobservable("projection_singular")
    return m[:, :2] / m[:, 2:]


def pavement(frame):
    # Warm paving only. Remove vegetation, shoes, most clothes and sky.
    b, g, r = cv.split(frame.astype(np.int16))
    mask = ((r > g + 5) & (g > b + 5) & (g > 60) & (r > 80)).astype(np.uint8)
    mask[: round(0.469 * len(mask))] = 0
    mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((13, 13), np.uint8))
    return cv.erode(mask, np.ones((29, 29), np.uint8))


def segments(gray, mask):
    ls = cv.createLineSegmentDetector().detect(gray)[0]
    if ls is None:
        raise Unobservable("no_lines")
    seams = ls.reshape(-1, 2, 2)
    p = seams.mean(axis=1)
    d = seams[:, 1] - seams[:, 0]
    w = np.linalg.norm(d, axis=1)
    x, y = p.astype(int).T
    ok = (mask[y, x] > 0) & (w >= 20) & (y >= len(gray) * 0.53)
    if ok.sum() < 45:
        raise Unobservable("too_few_paver_lines")
    return np.c_[p[ok], d[ok] / w[ok, None], w[ok]].astype(float)


def vanishing(lines, center, budget=600):
    # Intersections propose directions. Vote by angular residual, not by
    # distance to a vanishing point (one point may be near infinity).
    p = lines[:, :2] - center
    d = lines[:, 2:4]
    w = lines[:, 4]
    n = d[:, ::-1] * [-1, 1]
    a = np.c_[n, -np.sum(n * p, axis=1) / UNIT]
    rng = np.random.default_rng(555)
    ix = rng.choice(len(w), size=(budget, 2), p=w**1.5 / sum(w**1.5))
    v = np.cross(a[ix[:, 0]], a[ix[:, 1]])
    v = v[np.linalg.norm(v, axis=1) > 0.04]
    v = v[np.abs(v[:, 1] + 0.31 * v[:, 2]) < 0.15 * np.abs(v[:, 2]) + 0.23 * np.abs(v[:, 0])]
    if len(v) < 2:
        raise Unobservable("no_vanishing_pair")

    def error(v):
        norm = np.linalg.norm(v[:, :2], axis=1)
        d2 = (
            norm**2
            - 2 * (p / UNIT @ v[:, :2].T) * v[:, 2]
            + np.sum((p / UNIT) ** 2, axis=1)[:, None] * v[:, 2] ** 2
        )
        return (a @ v.T) / np.sqrt(np.maximum(0.0004, d2))

    e = error(v)
    sig = 0.012 + 0.42 / w
    scores = w[:, None] ** 1.25 / (1 + (e / sig[:, None]) ** 2)
    j = np.argmax(scores.sum(axis=0))
    first = v[j]
    perp = np.abs(v @ first) / (np.linalg.norm(v, axis=1) * np.linalg.norm(first))
    j2 = np.argmax((scores * (np.abs(e[:, j]) > sig * 3)[:, None]).sum(axis=0) * (perp < 0.40))
    vs = v[[j, j2]]
    for _ in range(6):
        er = error(vs)
        for k in range(2):
            v0 = vs[k]
            den = np.linalg.norm(v0[:2] - p / UNIT * v0[2], axis=1)
            wt = (w**0.75 / np.maximum(0.02, den)) / (1 + (er[:, k] / sig) ** 2)
            vs[k] = np.linalg.svd(a * wt[:, None], full_matrices=False)[-1][-1]
    hor = np.cross(*vs)
    if abs(hor[1]) < 0.2 or np.min((np.abs(error(vs)) < 0.026).sum(axis=0)) < 9:
        if budget < 1400:
            return vanishing(lines, center, 1400)
        if budget < 5600:
            return vanishing(lines, center, 5600)
        raise Unobservable("no_two_seam_families")
    hor /= hor[1]
    # For square pixels and orthogonal ground axes, f² = -v1·v2.
    f = None
    if min(abs(vs[:, 2])) > 0.15:
        vp = UNIT * vs[:, :2] / vs[:, 2:]
        f2 = -np.dot(vp[0], vp[1])
        if 400**2 < f2 < 1800**2:
            f = float(np.sqrt(f2))
    return hor, f


def patches(old, new, m1, m2, seed=None, window=25):
    # The second pass uses the coarse warp to avoid jumping to a neighbouring
    # brick when the camera pans faster than one seam per frame.
    coarse = seed is None
    a = cv.goodFeaturesToTrack(
        old, 850 if coarse else 600, 0.001, 12 if coarse else 14, mask=m1, blockSize=7
    )
    if a is None or len(a) < 32:
        raise Unobservable("insufficient_ground_texture")
    a = a.reshape(-1, 2)
    b = None if coarse else project(seed, a).astype("float32")
    kw = dict(
        winSize=(window, window),
        maxLevel=4 if coarse else 1,
        flags=0 if coarse else cv.OPTFLOW_USE_INITIAL_FLOW,
        criteria=(3, 30, 0.03),
    )
    b, ok, e = cv.calcOpticalFlowPyrLK(old, new, a, b, **kw)
    c, ok2, _ = cv.calcOpticalFlowPyrLK(new, old, b, None if coarse else a.copy(), **kw)
    x, y = b.astype(int).T
    k = (ok[:, 0] > 0) & (ok2[:, 0] > 0) & (np.linalg.norm(a - c, axis=1) < 1.5) & (e[:, 0] < 28)
    k &= m2[np.clip(y, 0, len(m2) - 1), np.clip(x, 0, m2.shape[1] - 1)] > 0
    if k.sum() < 25:
        raise Unobservable("ground_flow_lost")
    return a[k], b[k]


def motion(old, new, m1, m2, window=25):
    a, b = patches(old, new, m1, m2, window=window)
    H, inlier = cv.findHomography(a, b, cv.RANSAC, 2.0)
    if H is None or inlier.sum() < 25:
        raise Unobservable("weak_ground_homography")
    coverage = np.ptp(a[inlier.ravel() > 0], axis=0)
    weight = min(inlier.sum() / 450.0, 1) * min(min(coverage) / 500.0, 1) ** 2
    a, b = patches(old, new, m1, m2, H, 21)
    keep = np.linalg.norm(project(H, a) - b, axis=1) < 12
    if keep.sum() < 25:
        raise Unobservable("refinement_lost")
    return H, weight, a[keep], b[keep]


def smooth_horizons(raw, links, center, strength=6400):
    # l' ∝ H^{-T} l. Solve for all horizontal lines jointly. Strong evidence
    # for *changes* comes from flow, absolute orientation from the two VPs.
    n = len(raw)
    K = np.array([[UNIT, 0, center[0]], [0, UNIT, center[1]], [0, 0, 1.0]])
    A = np.eye(n * 2)
    rhs = np.array(raw)[:, [0, 2]].flatten()
    for i, (H, confidence, *_) in enumerate(links):
        T = np.linalg.inv(np.linalg.inv(K) @ H @ K).T
        scale = (T @ raw[i])[1]
        B = np.c_[T[[0, 2]][:, [0, 2]], -np.eye(2) * scale]
        u = T[[0, 2], 1]
        wt = strength * confidence
        sl = slice(2 * i, 2 * i + 4)
        A[sl, sl] += wt * B.T @ B
        rhs[sl] -= wt * B.T @ u
    fit = np.linalg.solve(A, rhs).reshape(-1, 2)
    return np.c_[fit[:, 0], np.ones(n), fit[:, 1]]


def ground(f, hor, center):
    n = hor * np.array([1.0, 1.0, UNIT / f])
    n /= np.linalg.norm(n)
    right = np.cross(n, [0, 0, 1])
    right /= np.linalg.norm(right)
    forward = np.cross(right, n)
    return np.stack([right, forward, n]) @ np.array(
        [[1.0, 0.0, -center[0]], [0.0, 1.0, -center[1]], [0.0, 0.0, f]]
    )
