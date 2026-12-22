"""Optional, local SAM suggestions for unresolved objects. Never approve a label here."""
import time

import cv2
import numpy as np

from .export import validate
from .models import SAM_WEIGHT, checked, configure
from .vision import corners, image_for, spots


def prompts(image, frame, review):
    """Yield (original 1-based ID or 0 for a new object, category, pixel box)."""
    original = frame["auto"]
    highlights = []
    if "ball" in review["present"]:
        ground = np.zeros(image.shape[:2], np.uint8)
        for obj in original:
            if obj["label"] in ("grass", "paving"):
                cv2.fillPoly(ground, [np.rint(obj["points"]).astype("int32")], 1)
        highlights = [list(b) for b in spots(image, ground)
                      if ground[(b[1]+b[3])//2, (b[0]+b[2])//2]]
    for item in review["items"]:
        idx, label, action = item["id"], item["label"], item["action"]
        if action == "add":
            if "bounds" in item:
                yield 0, label, item["bounds"]
            continue
        # A request to redraw often has no usable polygon. The original object still locates it.
        if action != "replace" and not (action == "keep" and label == "ball"):
            continue
        box = corners(original[idx-1]["points"])
        if label == "ball":
            # A prelabel may include the shadow. Tighten the prompt around the white core.
            x, y, right, bottom = box
            highlight = next((b for b in highlights if x <= (b[0]+b[2])/2 <= right
                              and y <= (b[1]+b[3])/2 <= bottom), None)
            if action == "keep" and highlight is None:
                continue
            box = highlight or box
        yield idx, label, box

    # A white spot alone is not evidence of a ball. Require the reviewer's independent sighting.
    if highlights and not any(s["label"] == "ball" for s in original + review["shapes"]):
        yield 0, "ball", highlights[0]


def outline(net, image, label, box):
    h, w = image.shape[:2]
    x, y, right, bottom = box
    left, top = 0, 0
    if label == "ball":
        # Keep a few ball diameters of context. At full-frame scale a ball may be only 7 px.
        pad = max(32, int(3 * max(right-x, bottom-y)))
        left, top = max(0, int(x)-pad), max(0, int(y)-pad)
        image = image[top:int(bottom)+pad, left:int(right)+pad]
    prompt = [x-left, y-top, right-left, bottom-top]
    result = net.predict(image, bboxes=[prompt], device="cpu", verbose=False)[0]
    if not result.masks:
        return None
    mask = result.masks.data[0].cpu().numpy().astype("uint8")
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    epsilon = .6 if label == "ball" else max(1, cv2.arcLength(contour, True) * .0018)
    points = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2) + [left, top]
    shape = dict(label=label, points=points.tolist())
    try:
        validate(shape, w, h)
    except ValueError:
        return None
    return shape


def refine(folder, data, review, models):
    start = time.perf_counter()
    configure()
    weights = checked(models.resolve(), SAM_WEIGHT)
    import torch
    from ultralytics import SAM

    torch.set_num_threads(4)
    net = SAM(weights)
    total = proposed = 0
    for clip in data["clips"]:
        for frame in clip["frames"]:
            row = review["frames"][frame["id"]]
            if row["status"] != "ok" or row["route"] != "human":
                continue
            image = image_for(folder, frame)
            for idx, label, box in prompts(image, frame, row):
                total += 1
                shape = outline(net, image, label, box)
                if shape:
                    row.setdefault("sam", []).append(dict(**shape, sourceId=idx, box=box))
                    proposed += 1
                else:
                    row.setdefault("samFailed", []).append(label)
    review["sam"] = dict(model=SAM_WEIGHT, attempts=total, proposals=proposed,
                         seconds=round(time.perf_counter()-start, 3))
