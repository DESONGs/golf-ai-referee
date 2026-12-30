"""The costly video pass is shared between all geometry sensitivity runs."""

import cv2 as cv
import numpy as np

from .margins import margins
from .plane import Unobservable, motion, pavement, segments, vanishing


def measure(path, info, first, last, window=25, suggestions=None):
    if last - first > 450:
        raise Unobservable("use_shorter_continuous_segment")
    pts = {p["i"]: p for p in info["points"]}
    w = info["width"]
    h = info["height"]
    factor = 1280.0 / max(w, h)
    shape = (round(w * factor), round(h * factor))
    center = np.array(shape) * 0.5
    lines = []
    raw = []
    links = []
    fs = []
    crops = {}
    old = prev_mask = None
    cap = cv.VideoCapture(str(path))
    try:
        for i in range(last + 1):
            if i < first:
                if not cap.grab():
                    raise Unobservable("truncated_clip")
                continue
            ok, frame = cap.read()
            if not ok:
                raise Unobservable("truncated_clip")
            if suggestions is not None:
                for line in margins(frame):
                    suggestions.append(dict(frame=i, **line))
            if factor != 1:
                frame = cv.resize(frame, shape, interpolation=cv.INTER_AREA)
            gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
            mask = pavement(frame)
            seams = segments(gray, mask)
            hor, f = vanishing(seams, center)
            if f:
                fs.append(f)
            lines.append(seams)
            raw.append(hor)
            if i != first:
                links.append(motion(old, gray, prev_mask, mask, window))
            if i in pts:
                p = pts[i]
                xy = (np.array([p["x"], p["y"]]) + 0.5) * factor - 0.5
                x, y = np.rint(xy).astype(int)
                d = int(np.ceil(p["highlight_px"] * factor * 1.7))
                if min(x, y, shape[0] - x - 1, shape[1] - y - 1) > d:
                    crops[i] = (
                        gray[y - d : y + d + 1, x - d : x + d + 1].copy(),
                        xy,
                        p["highlight_px"] * factor,
                    )
            prev_mask = mask
            old = gray
    except Unobservable as e:
        raise Unobservable(f"{e}@{i}") from e
    finally:
        cap.release()
    if len(fs) < 6:
        raise Unobservable("focal_length_undetermined")
    f = float(np.median(fs))
    if np.median(abs(np.array(fs) / f - 1)) > 0.13:
        raise Unobservable("inconsistent_focal_length")
    return (lines, raw, links, center), crops, f, np.array(fs), factor
