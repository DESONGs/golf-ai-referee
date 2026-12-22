"""Local teacher and optional speech cues. No online inference or auto-installs."""
import hashlib
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np

LABELS = ["ball", "grass", "paving", "curb", "flagstick", "stake"]
SAM_WEIGHT = "sam2.1_t.pt"
PROMPTS = {
    "golf ball": "ball", "grass patch": "grass", "brick pavement": "paving",
    "concrete curb": "curb", "flagstick": "flagstick", "marker post": "stake",
    "paved road": "paving", "grass field": "grass", "asphalt road": "paving",
    "golf flag": "flagstick", "stake": "stake",
}
HASHES = {
    SAM_WEIGHT: "7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69",
    "yoloe-26s-seg.pt": "48f24206bc8680d60cbbfa296b0140da849669b9515058b72f5a945142df0654",
    "mobileclip2_b.ts": "35d7f213e4d75f38514e4656ad3cb91158bd33e3805d8ac349f23b186f66982f",
    "model.int8.onnx": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
    "tokens.txt": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked(folder, name):
    path = folder / name
    if not path.is_file() or digest(path) != HASHES[name]:
        option = " --sam" if name == SAM_WEIGHT else ""
        raise ValueError(f"缺少权重或校验失败 {path}，请先运行 python -m dataset.fetch{option}")
    return str(path)


def configure():
    os.environ.update(YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false",
                      ULTRALYTICS_SAFE_LOAD="1", TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("work/prepare/config").resolve()))
    os.environ.setdefault("MPLCONFIGDIR", str(Path("work/prepare/mpl").resolve()))


class Teacher:
    def __init__(self, folder):
        configure()
        import torch
        from ultralytics import YOLOE

        torch.set_num_threads(4)
        folder = folder.resolve()
        self.net = YOLOE(checked(folder, "yoloe-26s-seg.pt"))
        checked(folder, "mobileclip2_b.ts")
        # YOLOE resolves the text encoder relative to cwd. Do this once per batch.
        previous = Path.cwd()
        try:
            os.chdir(folder)
            words = list(PROMPTS)
            self.net.set_classes(words, self.net.get_text_pe(words))
        finally:
            os.chdir(previous)

    def predict(self, image):
        result = self.net.predict(image, device="cpu", imgsz=960, conf=.05,
                                  iou=.60, agnostic_nms=True, retina_masks=True,
                                  max_det=40, verbose=False)[0]
        shapes = []
        if result.masks is None:
            return shapes
        for box, mask in zip(result.boxes, result.masks.data):
            word = list(PROMPTS)[int(box.cls.item())]
            label, score = PROMPTS[word], box.conf.item()
            if label in {"paving", "grass", "curb"} and score < .10:
                continue
            contours, _ = cv2.findContours(mask.numpy().astype("uint8"),
                                           cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                continue
            area = max(map(cv2.contourArea, contours))
            for contour in contours:
                if cv2.contourArea(contour) < max(2, .04 * area):
                    continue
                # Preserve small targets. Do not convert a box into a mask.
                epsilon = .6 if label == "ball" else max(1, cv2.arcLength(contour, True) * .0018)
                poly = cv2.approxPolyDP(contour, epsilon, True)
                if len(poly) >= 3 and cv2.contourArea(poly) >= 2:
                    shapes.append(dict(label=label, score=round(score, 4), prompt=word,
                                       points=poly.reshape(-1, 2).tolist()))
        return sorted(shapes, key=lambda s: (s["label"] != "ball", -s["score"]))


class Speech:
    def __init__(self, folder):
        import sherpa_onnx
        self.net = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=checked(folder, "model.int8.onnx"), tokens=checked(folder, "tokens.txt"),
            language="zh", use_itn=True, num_threads=4)

    def transcribe(self, path):
        raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
                                       "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
        pcm = np.frombuffer(raw, dtype="<f4")
        parts, cues = [], []
        size = 25 * 16000
        for start in range(0, len(pcm), size):
            chunk = pcm[start:start + size]
            if len(chunk) < 1600 or np.max(np.abs(chunk)) < .001:
                continue
            stream = self.net.create_stream()
            stream.accept_waveform(16000, chunk)
            self.net.decode_stream(stream)
            res = stream.result
            parts.append(res.text)
            for token, sec in zip(res.tokens, res.timestamps):
                if any(word in token for word in "球位置这边旗杆桩路草救"):
                    cues.append([round(start / 16000 + sec, 3), token])
        return dict(text="".join(parts), cues=cues, state="ok" if parts else "无语音")
