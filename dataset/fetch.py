"""Explicit one-time downloads. Verify before extraction and before inference."""
import argparse
import shutil
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

from .models import HASHES, SAM_WEIGHT, checked, digest

VOICE = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
ASR_HASH = "7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e"


def download(url, dst, sha):
    print(f"下载 {dst.name}", flush=True)
    with urlopen(url, timeout=120) as source, dst.open("xb") as out:
        shutil.copyfileobj(source, out)
    if digest(dst) != sha:
        raise ValueError(f"校验失败 {dst.name}")


def fetch(folder, no_asr, sam=False):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp)
        if sam:
            if not (folder / SAM_WEIGHT).exists():
                download("https://huggingface.co/facebook/sam2.1-hiera-tiny/resolve/main/sam2.1_hiera_tiny.pt",
                         root / SAM_WEIGHT, HASHES[SAM_WEIGHT])
                (root / SAM_WEIGHT).rename(folder / SAM_WEIGHT)
            checked(folder, SAM_WEIGHT)
            return
        for name in ("yoloe-26s-seg.pt", "mobileclip2_b.ts"):
            if not (folder / name).exists():
                download("https://github.com/ultralytics/assets/releases/download/v8.4.0/" + name,
                         root / name, HASHES[name])
                (root / name).rename(folder / name)
            checked(folder, name)
        if no_asr:
            return
        names = ("model.int8.onnx", "tokens.txt")
        if not all((folder / name).exists() for name in names):
            archive = root / "voice.tar.bz2"
            download(f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{VOICE}.tar.bz2",
                     archive, ASR_HASH)
            with tarfile.open(archive, "r:bz2") as tar:
                for name in (*names, "LICENSE"):
                    if (folder / name).exists():
                        continue
                    with tar.extractfile(f"{VOICE}/{name}") as source, (root / name).open("xb") as out:
                        shutil.copyfileobj(source, out)
                    if name in names:
                        checked(root, name)
                    (root / name).rename(folder / name)
        for name in names:
            checked(folder, name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--models", type=Path, default=Path("work/prepare/models"))
    cli.add_argument("--no-asr", action="store_true")
    cli.add_argument("--sam", action="store_true", help="只下载并校验可选的 SAM 2.1 Tiny 权重")
    args = cli.parse_args()
    fetch(args.models, args.no_asr, args.sam)
    print("权重校验通过")
