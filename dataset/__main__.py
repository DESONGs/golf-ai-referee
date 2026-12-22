"""python -m dataset prepare, page or export"""
import argparse
import base64
import json
import sys
from pathlib import Path

from .export import export, inside, load_project, validate
from .prepare import dump, prepare


def page(folder, portable=False, guide=None, audit=None):
    data = load_project(folder)
    frames = {f["id"]: f for c in data["clips"] for f in c["frames"]}
    if audit:
        if guide or audit["project"]!=data["id"]:
            raise ValueError("模型复核必须与讲解示例隔离")
        data["audit"] = audit
    if guide:
        notes = json.loads(guide.read_text(encoding="utf8"))
        if data["id"] != notes["project"] or not set(notes["frames"]) <= set(frames):
            raise ValueError("示例不属于此项目")
        for sid, item in notes["frames"].items():
            for shape in item.get("example", []):
                validate(shape, frames[sid]["w"], frames[sid]["h"])
        data["guide"] = notes

    def asset(path, mime):
        raw = inside(folder, path).read_bytes()
        return f"data:{mime};base64," + base64.b64encode(raw).decode()

    if portable:
        for clip in data["clips"]:
            if "preview" in clip:
                clip["preview"] = asset(clip["preview"], "video/mp4")
            for frame in clip["frames"]:
                frame["image"] = asset(frame["image"], "image/jpeg")
    here = Path(__file__).parent
    html = (here / "review.html").read_text(encoding="utf8")
    for name in ("review.css", "review.js"):
        html = html.replace("{{" + name + "}}", (here / name).read_text(encoding="utf8"))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace("{{payload}}", payload)
    prefix = ("sam-" if "sam" in audit else "audit-") if audit else ""
    dst = folder / (prefix + ("portable.html" if portable else "review.html"))
    dst.write_text(html, encoding="utf8")
    print("复核页", dst)


def save_audit(folder, review, portable):
    name = "sam.json" if "sam" in review else "audit.json"
    dump(folder / name, review)
    page(folder, False, audit=review)
    if portable:
        page(folder, True, audit=review)
    print("复核统计", review["stats"])


def main():
    parser = argparse.ArgumentParser(description="GolfRef · 手机原片 → 可编辑的分割标注 → 已复核训练数据")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="批处理一个文件或整个原片目录")
    p.add_argument("source", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--models", type=Path, default=Path("work/prepare/models"))
    p.add_argument("--groups", type=Path, help="CSV 文件，列为 file,group,split")
    p.add_argument("--count", type=int, default=9, help="每条视频最多保留多少帧，默认 9")
    p.add_argument("--scan-fps", type=float, default=5, help="常规视频每秒初筛数，0 扫描每一帧")
    p.add_argument("--no-asr", action="store_true")
    p.add_argument("--title", default="手机视频复核")
    p.add_argument("--portable", action="store_true", help="额外生成嵌入媒体的单文件，适合单片")
    p = sub.add_parser("page", help="用已有标注重新构建页面，无需重新推理")
    p.add_argument("folder", type=Path)
    p.add_argument("--guide", type=Path, help="可选的独立讲解与修正示例")
    p.add_argument("--portable", action="store_true")
    p = sub.add_parser("audit", help="生成北京区百炼请求清单，显式发送后生成疑点复核页")
    p.add_argument("folder", type=Path)
    p.add_argument("--budget-cny", help="同一项目总预算，单位元")
    p.add_argument("--send", action="store_true", help="明确授权发送入选静帧、标注轮廓与局部图")
    p.add_argument("--sam", action="store_true", help="根据模型审回执在本地生成可单独采纳的轮廓")
    p.add_argument("--models", type=Path, default=Path("work/prepare/models"))
    p.add_argument("--portable", action="store_true")
    p = sub.add_parser("export-auto", help="单独导出模型通过的训练帧，排除评测样本")
    p.add_argument("folder", type=Path)
    p.add_argument("--exclude-review", type=Path, help="跳过人工已编辑、已确认或已跳过的帧")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("export", help="核验复核文件并导出 YOLO 分割与 COCO")
    p.add_argument("folder", type=Path)
    p.add_argument("review", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--example", action="store_true", help="仅测试格式，拒绝混用正式复核")
    args = parser.parse_args()
    try:
        if args.cmd == "prepare":
            data = prepare(args)
            page(args.out)
            if args.portable:
                page(args.out, True)
            if data["failed"]:
                sys.exit(f"部分失败，共 {len(data['failed'])} 个视频，详见 project.json")
        elif args.cmd == "page":
            page(args.folder, args.portable, args.guide)
        elif args.cmd == "audit":
            from .bailian import run
            from .audit import report
            data = load_project(args.folder)
            if args.sam and not args.send:
                review = report(args.folder, data)
            else:
                try:
                    run(args.folder, data, args.budget_cny, args.send)
                finally:
                    if (args.folder/"bailian"/"plan.json").is_file():
                        review = report(args.folder, data)
                        save_audit(args.folder, review, args.portable)
            if args.sam:
                from .refine import refine
                if not review["stats"]["completed"]:
                    raise ValueError("没有可用的百炼回执，请先完成模型复核")
                refine(args.folder, data, review, args.models)
                print("本地 SAM", review["sam"])
                save_audit(args.folder, review, args.portable)
            if args.send and review["stats"].get("completed",0)!=len(review["frames"]):
                sys.exit("部分答复异常，已转交人工。详见 audit.json")
        elif args.cmd == "export-auto":
            result = export(args.folder, args.exclude_review, args.out, machine=True)
            print(args.out, "仅模型审训练集", result["splits"], result["labels"])
        else:
            result = export(args.folder, args.review, args.out, args.example)
            print(args.out, result["splits"], result["labels"])
            if not result["independentValidation"]:
                print("没有独立训练与验证两组，仅可校验数据读取，不能报告泛化效果。")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"处理未完成 · {exc}")


if __name__ == "__main__":
    main()
