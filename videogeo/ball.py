"""Offline stationary white golf ball proposals. No model, labels, audio or network.
Frame indices are zero-based. Only real detections are reported, never predictions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2 as cv
import numpy as np


@dataclass
class Dot:
    i: int
    x: float
    y: float
    diameter: float  # highlight size, NOT the physical ball diameter
    strength: float  # contrast/shape ranking statistic, NOT probability
    bg: tuple


@dataclass
class Track:
    dots: list[Dot] = field(default_factory=list)
    x: float = 0.0
    y: float = 0.0
    lk: bool = False
    verified_links: int = 0

    def append(self, pt, verified=False):
        self.dots.append(pt)
        self.x, self.y = pt.x, pt.y
        self.verified_links += int(verified)

    def info(self):
        ds = self.dots
        span = ds[-1].i - ds[0].i + 1
        ratio = self.verified_links / max(1, len(ds) - 1)
        strength = float(np.median([p.strength for p in ds]))
        return dict(
            start=ds[0].i,
            end=ds[-1].i,
            observations=len(ds),
            occupancy=round(len(ds) / span, 3),
            flow_support=round(ratio, 3),
            rank=round(len(ds) * strength * (0.45 + 0.55 * ratio) * math.sqrt(len(ds) / span), 3),
        )


def proposals(frame, g, i, threshold=220, scale_aware=2):
    h, w = g.shape
    scale = max(h, w) / 1280
    _, bw = cv.threshold(g, threshold, 255, cv.THRESH_BINARY)
    _, _, s, centres = cv.connectedComponentsWithStats(bw, connectivity=8)
    ww, hh, a = s[:, 2:].T
    min_area = max(3 if scale_aware else 6, 6 * scale**2)
    min_width = max(2, round(3 * min(1, scale))) if scale_aware else 3
    aspect = 0.48 if scale_aware == 2 and scale < 0.8 else 0.60
    radius_scale = max(0.5, min(1, scale)) if scale_aware == 2 else 1
    valid = (
        (a >= min_area)
        & (ww >= min_width)
        & (hh >= min_width)
        & (np.maximum(ww, hh) <= max(24, 58 * scale))
        & (np.minimum(ww, hh) >= aspect * np.maximum(ww, hh))
        & (a >= 0.51 * ww * hh)
    )
    valid[0] = False
    out = []
    for k in np.flatnonzero(valid):
        x, y = centres[k].tolist()
        u, v = round(x), round(y)
        r = math.sqrt(int(a[k]) / math.pi)
        d = max(5, round(2.6 * r))
        if u < d or v < d or u >= w - d or v >= h - d:
            continue
        crop = g[v - d : v + d + 1, u - d : u + d + 1]
        # Reject bright patches embedded in a shirt, shoe or sky.
        if crop[d, d] < threshold - 4 or int(crop.max()) < threshold + 8:
            continue
        box = crop[::2, ::2]
        if cv.countNonZero((box > threshold).astype("uint8")) > box.size * 0.27:
            continue
        dy, dx = np.ogrid[-d : d + 1, -d : d + 1]
        dist2 = (dx + u - x) ** 2 + (dy + v - y) ** 2
        ring = (dist2 >= (r * 1.45) ** 2) & (dist2 <= (r * 2.45) ** 2)
        surround = crop[ring]
        bg = float(surround.mean())
        delta = float(crop[dist2 <= (r * 0.82) ** 2].mean()) - bg
        if delta < 27 or bg < 35 or (surround > threshold).mean() > 0.125:
            continue
        pix = frame[v, u].astype(int)
        if int(pix.max() - pix.min()) > 58:
            continue
        bgr = frame[v - d : v + d + 1, u - d : u + d + 1][ring].mean(axis=0)
        # A mostly uniform background on the scale of a single ball is preferred.
        roundness = min(ww[k], hh[k]) / max(ww[k], hh[k])
        strength = (
            min(delta / 64, 1.35)
            * float(roundness) ** 0.5
            * min(1, r / (3 * radius_scale))
            / (1 + float(surround.std()) / 32)
        )
        if strength >= 0.19:
            out.append(Dot(i, x, y, 2 * r, strength, tuple(bgr.tolist())))
    return sorted(out, key=lambda p: -p.strength)[:40]


def project(tracks, prev, current):
    """Use forward and backward patch flow to move a search window, never a result."""
    if not tracks:
        return
    a = np.array([[t.x, t.y] for t in tracks], np.float32).reshape(-1, 1, 2)
    kw = dict(
        winSize=(19, 19),
        maxLevel=3,
        criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 15, 0.03),
    )
    b, ok, err = cv.calcOpticalFlowPyrLK(prev, current, a, None, **kw)
    back, ok2, _ = cv.calcOpticalFlowPyrLK(current, prev, b, None, **kw)
    for j, t in enumerate(tracks):
        t.lk = bool(
            ok[j, 0] and ok2[j, 0] and err[j, 0] < 30 and np.linalg.norm(back[j] - a[j]) < 1.8
        )
        if t.lk:
            t.x, t.y = b[j, 0].tolist()
        elif len(t.dots) > 1:
            p, q = t.dots[-2:]
            t.x += (q.x - p.x) / (q.i - p.i)
            t.y += (q.y - p.y) / (q.i - p.i)


def associate(active, dots, i, scale):
    pairs = []
    for j, t in enumerate(active):
        p = t.dots[-1]
        for k, q in enumerate(dots):
            diff = abs(math.log(q.diameter / p.diameter))
            if diff > 0.70 or math.dist(p.bg, q.bg) > 95:
                continue
            d = math.hypot(q.x - t.x, q.y - t.y)
            radius = max(3, 5 * scale, 0.9 * p.diameter) if t.lk else max(9, 26 * scale)
            if d <= radius:
                cost = (
                    d / radius
                    + 0.36 * diff
                    + (0.0 if t.lk else 0.38)
                    - min(0.23, 0.02 * len(t.dots))
                )
                pairs.append((cost, j, k))
    used = set()
    for _, j, k in sorted(pairs):
        t = active[j]
        if t.dots[-1].i != i and k not in used:
            t.append(dots[k], t.lk)
            used.add(k)
    for k, p in enumerate(dots):
        if k not in used:
            t = Track()
            t.append(p)
            active.append(t)


def pick(tracks, fps, scale):
    """Demand duration, optical-flow consistency, useful detail and no close rival."""
    ranked = sorted(
        (t for t in tracks if len(t.dots) >= max(6, round(0.45 * fps))),
        key=lambda t: -t.info()["rank"],
    )
    summaries = [t.info() for t in ranked[:5]]
    why = "no_sustained_track"
    if ranked:
        best = ranked[0]
        s = summaries[0]
        visibility = np.percentile([p.diameter for p in best.dots], 85)
        if s["flow_support"] < 0.55 or s["occupancy"] < 0.6:
            why = "track_not_consistent"
        elif visibility < max(4.5, 6 * scale):
            why = "too_small_to_confirm"
        elif len(ranked) > 1 and summaries[1]["rank"] >= 0.52 * s["rank"]:
            why = "competing_tracks"
        else:
            return best, "review_candidate", summaries
    return None, why, summaries


def analyse(path, threshold=None, start=0, stop=None, gain=1.0, scale_aware=2):
    """Scan sequentially. start/stop and gain are for tests, not needed at runtime."""
    cap = cv.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("Cannot open video")
    fps = cap.get(cv.CAP_PROP_FPS)
    if not math.isfinite(fps) or fps <= 0:
        cap.release()
        raise ValueError("Unknown frame rate")
    i = 0
    active = []
    done = []
    prev = None
    try:
        while stop is None or i < stop:
            ok, frame = cap.read()
            if not ok:
                break
            if i < start:
                i += 1
                continue
            h, w = frame.shape[:2]
            scale = max(h, w) / 1280
            if prev is not None and prev.shape != (h, w):
                raise ValueError("Frame size changed")
            if gain != 1:
                frame = cv.convertScaleAbs(frame, alpha=gain)
            gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
            # Estimate the exposure from the bright end of a subsampled histogram.
            # Keep the reference intensity for clipped highlights. Lower the gate
            # only when the whole frame is dim. Neither reference marks nor time
            # ranges participate in this step.
            cut = threshold
            if cut is None:
                counts = np.bincount(gray[::3, ::3].ravel(), minlength=256)
                white = int(np.searchsorted(counts.cumsum(), counts.sum() * 0.9995))
                cut = int(np.clip(round(220 * white / 255), 128, 220))
            dots = proposals(frame, gray, i, cut, scale_aware)
            project(active, prev, gray)
            associate(active, dots, i, scale)
            keep = []
            for t in active:
                if i - t.dots[-1].i >= max(2, round(0.13 * fps)):
                    if len(t.dots) >= 6:
                        done.append(t)
                else:
                    keep.append(t)
            active = keep
            prev = gray
            i += 1
    finally:
        cap.release()
    if prev is None:
        raise ValueError("No decodable frames")
    track, reason, summaries = pick(done + active, fps, scale)
    points = []
    if track:
        for p in track.dots:
            points.append(
                dict(
                    i=p.i,
                    t_s=round(p.i / fps, 4),
                    x=round(p.x, 2),
                    y=round(p.y, 2),
                    highlight_px=round(p.diameter, 2),
                    rank_signal=round(p.strength, 3),
                )
            )
    return dict(
        width=w,
        height=h,
        fps=fps,
        first_frame=start,
        frames=i - start,
        status=reason,
        tracks=summaries,
        points=points,
    )
