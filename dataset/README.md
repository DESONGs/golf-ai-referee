# 手机视频到分割训练样本

球童用普通手机拍下球位，镜头可能只在球、路沿和旗杆上停留几秒。这个工具在电脑上把视频变成少量可检查的原尺寸图片和轮廓。球童不需要点选目标、安装采集应用或提供深度。目标是给一个六类端侧分割模型准备数据。

```text
手机原片 → 逐帧看清晰度和运动量 → 抽样或逐帧做视觉预标 → 挑选差异画面
                  ↑ 口述时间提示                             ↓
      本地转写，可关闭                              离线复核 → 导出 YOLO / COCO
```

预标使用一个 [YOLOE-26s-seg](https://docs.ultralytics.com/models/yoloe/) 视觉模型。MobileCLIP 在启动时编码英文类别词。口述用 [SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html) 提示选帧，听错也不能直接生成标签。推理和页面都在本地进行，没有接入在线 LLM。运行时不需要手机端打包这些辅助组件。

## 运行

在仓库根目录使用 Python 3.12、ffmpeg 和 ffprobe。ffmpeg 需要支持源视频解码、libx264 与 AAC。以下安装只需做一次。模型下载后和每次加载前都会校验摘要。可用 `--no-asr` 同时跳过下载和使用语音权重。

```sh
python3.12 -m venv work/data-env
source work/data-env/bin/activate
python -m pip install -r dataset/requirements.txt
python -m pip install --no-build-isolation 'https://codeload.github.com/openai/CLIP/zip/a1d071733d7111c9c014f024669f959182114e33'
python -m dataset.fetch
```

第一条命令处理整个目录，第二条用于逐帧核对短片。选其一即可。输出目录必须是新路径，放在输入目录外，避免改写已有复核或重复导入预览片。

```sh
python -m dataset prepare /path/to/videos --out work/batch01 --title "首批球位"
python -m dataset prepare /path/to/case.mov --out work/single --scan-fps 0 --count 9 --portable
```

- 默认每秒约 5 个时间窗，各取清晰且运动量较小的画面。口述中出现球、位置、路、桩等提示时，附近加密到每秒约 12 个窗。`--scan-fps 0` 逐帧推理。默认每段最多 9 张，短片或近重复片可能更少。
- 程序优先保留小球候选和疑似难例，再补地物、不同视角与时段。每帧保存源帧号（从 0 开始）、解码时间戳、原尺寸 JPEG 和预标多边形。时间戳失效时用帧率估算。`clip-*/scan.jsonl` 包含所有帧的质量记录，只有送进模型的帧才含 `auto`。模型分数只用于筛选，不能当正确率。
- `source-index.json` 按原片序号记录去重后文件的相对路径，仅供本机定位。`project.json` 存图像摘要、角色分组、原始预标、转写、失败和重复记录。批次内完全相同的文件按内容去重，损坏片会跳过并报告非零退出码。无声片可继续。
- 默认全部放入训练候选，不从同一片切出验证数据。多球位时传 `--groups groups.csv`，每个文件列一行。同一摆位的不同角度、转码和近重复视频放同组。评估跨球场泛化时还需按球场隔离。程序能拦截同组跨集合、相同原件和相同导出图片跨集合，无法自动推断两部手机拍的是同一事件。

```csv
file,group,split
A/angle1.mov,incident-A,train
A/angle2.mp4,incident-A,train
B/case.mov,incident-B,val
C/case.mp4,incident-C,test
```

## 复核与导出

用 Chrome 打开输出目录中的 `review.html`，旁边的 `clip-*` 目录须保留。`--portable` 额外生成内嵌图片和带声音预览的 `portable.html`，适合单片。带声音的预览经过压缩，训练图从原片独立解码。原视频、复核页、截图和转写都应留在授权环境内。

1. 看候选帧并点「对照查看」。左右键换帧，选择轮廓后点「定位」放大，用滚轮缩放、拖动画面。回看可以听上下文，口述校正单独保存。
2. 先补漏球，再检查地表和细杆。点「补画」后圆形依次点球心和边缘，遮挡或不规则物体用多边形。点「调点」拖白点，双击边线加点、双击顶点删点。可改类别、删错标、撤销。示例需独立的 `guide.json`，示例与说明由人或助手补充，通用推理不会自动生成。复制示例后仍须核对整帧。
3. 只有六个类别全部核对才确认。无标签帧须显式确认六类均无，草地或铺面仍可见时不能当作负样本。看不清先跳过。改动已确认轮廓会撤销确认。
4. 「保存复核」下载 JSON。浏览器本机暂存取决于浏览器和文件路径，换设备、版本或目录前请下载备份。可重新导入。将复核文件路径传给导出命令。

```sh
python -m dataset export work/batch01 /path/to/review.json --out work/labels01
python -m dataset.smoke work/labels01 --imgsz 960
```

导出器核验项目与原图、类别、坐标、面积和自交。仅输出确认通过的样本。`images/`、`labels/` 使用 YOLO 实例分割格式，坐标按原图宽高归一化。COCO 文件 `instances_*.json` 使用像素坐标和从 1 开始的类别编号。`manifest.json` 可追溯至源片与时间。只有同时存在独立训练和验证组时生成 `data.yaml`，单组为 `samples.yaml`，不得用它宣称模型效果。示例文件仅可用 `--example` 导出。

| YOLO 编号 | 类别 | 复核重点 |
|---|---|---|
| 0 | ball | 所有可见球分别描边，排除鞋、阴影、反光 |
| 1 | grass | 按可见草地分区，排除树干、泥土 |
| 2 | paving | 补齐远端人工铺面，检查人物遮挡 |
| 3 | curb | 沿实体路沿宽度描窄带，草地与铺面直接接触时不编造 |
| 4 | flagstick | 可见旗杆及旗面，排除手持球杆 |
| 5 | stake | 逐根判断，排除树干和指示牌 |

首版以简单外轮廓存储，断开的区域分开描，掩膜内部孔洞不会自动保留。不能凭此判断是否为本洞旗杆、标桩规则属性、三维距离或补救点。复核数据与主裁结论、尺量真值分开保存。

## 验证

```sh
python -m unittest discover -s tests -p 'test_dataset.py'
node tests/dataset.cjs work/single/review.html
python -m dataset.smoke work/labels01 --weights /path/to/yolo26s-seg.pt --imgsz 960
```

浏览器测试复用仓库的 Playwright 与 Chrome。传入带修正示例的第 5 洞单文件时另外测试补球、导入、示例与人工复核隔离。`smoke` 只读前两张图，关闭随机增强和重叠掩膜合并，统计分割监督像素。指定已核验的 YOLO26s-seg 权重后，还会在内存中把类别改成六类，计算损失和梯度，不更新权重。若前两张均为负样本，请先选有正例的批次做此检查。

本工具遵循[项目许可](../LICENSE)。权重、依赖及现场素材单独适用各自的使用条件。运行前确认素材和模型可用于预定用途。`work/` 已由 Git 忽略，不要把现场数据或模型加入版本库。
