"""Read an exported batch with the real segmentation loader and check gradients in RAM."""
import argparse
import json
from pathlib import Path

from .models import LABELS, configure, digest


def check(folder, weights, imgsz):
    configure()
    import torch
    from ultralytics import YOLO
    from ultralytics.cfg import get_cfg
    from ultralytics.data.dataset import YOLODataset
    from ultralytics.nn.tasks import SegmentationModel
    from ultralytics.utils import YAML

    torch.set_num_threads(4)
    schema = folder / "data.yaml"
    config = YAML.load(str(schema if schema.exists() else folder / "samples.yaml"))
    if config["names"] != LABELS or not config["train"]:
        raise ValueError("检查需要本工具导出的六类训练样本")
    # With augment=False this loader emits one binary mask per instance.
    # Use the same layout for the loss and count pixels before random augmentation.
    cfg = get_cfg(overrides=dict(task="segment", imgsz=imgsz, overlap_mask=False))
    samples = YOLODataset(img_path=str(folder / config["train"]), data=config, task="segment",
                          imgsz=imgsz, hyp=cfg, augment=False, cache=False, batch_size=2,
                          rect=False, stride=32)
    batch = samples.collate_fn([samples[i] for i in range(min(2, len(samples)))])
    batch["img"] = batch["img"].float() / 255.
    labels = batch["cls"].view(-1).long()
    if not labels.numel():
        raise ValueError("前两张没有可验证的正样本")
    if len(batch["masks"]) != len(labels):
        raise ValueError("实例和掩膜数量不符")
    mask_pixels = [[int(i), LABELS[label], int(mask.sum())] for i, label, mask in
                   zip(batch["batch_idx"], labels, batch["masks"])]
    result = dict(imgsz=imgsz, maskRatio=cfg.mask_ratio, labels=len(labels), maskPixels=mask_pixels)
    if weights:
        if digest(weights) != "3da1d83e31caec96f9300eb4064f4f62882c133c7c264d63dfe61a7c197837a4":
            raise ValueError("请使用已验证的官方 YOLO26s-seg 权重")
        torch.manual_seed(123)
        base = YOLO(str(weights)).model
        model = SegmentationModel(base.yaml.copy(), nc=len(LABELS), ch=3, verbose=False)
        model.load(base)
        model.args = cfg
        model.train()
        loss, _ = model(batch)
        loss = loss.sum()
        loss.backward()
        gradients = [p.grad for p in model.parameters() if p.grad is not None]
        if (not torch.isfinite(loss) or not gradients or
                not all(torch.isfinite(g).all() for g in gradients) or not any(g.abs().sum()>0 for g in gradients)):
            raise ValueError("损失或梯度异常")
        result.update(loss=float(loss.detach()), gradientsFinite=True, updates=0)
    print(json.dumps(result, ensure_ascii=False))
    if any(item[-1] == 0 for item in mask_pixels):
        raise ValueError("有轮廓在缩放后消失，请增大训练尺寸并检查重叠")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--imgsz", default=960, type=int)
    args = parser.parse_args()
    check(args.folder, args.weights, args.imgsz)
