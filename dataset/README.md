# 手机视频到分割训练样本

球童用普通手机拍下球位，镜头可能只在球、路沿和旗杆上停留几秒。这个工具在电脑上把视频变成少量可检查的原尺寸图片和轮廓。球童不需要点选目标、安装采集应用或提供深度。目标是给一个六类端侧分割模型准备数据。

```text
手机原片 → 逐帧看清晰度和运动量 → 抽样或逐帧做视觉预标 → 挑选差异画面
                  ↑ 口述时间提示                             ↓
      本地转写，可关闭                              离线复核 → 导出 YOLO / COCO
```

预标使用一个 [YOLOE-26s-seg](https://docs.ultralytics.com/models/yoloe/) 视觉模型。MobileCLIP 在启动时编码英文类别词。口述用 [SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html) 提示选帧，听错也不能直接生成标签。抽帧、预标、转写和复核页面均在本地运行。只有显式选择 `audit --send` 才调用云端视觉模型。这些备数工具无需在手机上运行。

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

## 可选的模型复核

`data/pipeline` 统一维护数据处理。运行 `prepare` 后即可逐帧人审。需要模型建议时，对同一份预标结果执行 `audit`。以下命令都在仓库根目录执行。第一次可以只生成请求清单，不配密钥、不上传。

```sh
python -m dataset audit work/single --portable
```

检查 `bailian/plan.json` 的帧数、用途、图片数量和费用预留。每帧一次请求，包含重新编码的静帧、带编号的预标图和可选局部拼图。小白点由局部亮度和地表筛选，只用于放大。请求不含语音、整段视频、个人路径或以前的修正结果。仍可能含人像，发送前确认该批素材的授权。

实际调用从环境或仓库根目录 `.env.local` 读取 `DASHSCOPE_API_KEY`，可选填 `DASHSCOPE_WORKSPACE_ID`。只使用北京区密钥。不需要把密钥放进命令或页面。下面以项目总预算 1 元为例，预算只针对这一个项目目录。不同目录不共享账本。

```sh
python -m dataset audit work/single --send --budget-cny 1 --portable
```

按[百炼北京价格](https://help.aliyun.com/zh/model-studio/model-pricing)的 qwen3-vl-plus 首档，输入每百万 token 1 元，输出 10 元。假设每帧最多 32768 输入、2304 输出，按每帧 0.055808 元预留，9 帧共 0.502272 元。实际请求对文字和图片大小做了限制。程序按回执 usage 计算标价费用，优惠、额度和实际扣款看服务商账单。价格有变化时先更新 `dataset/bailian.py` 并重算预算。

每次发送前独占写入 `.started`，成功后保留响应标识、返回内容、耗时和用量。重复执行复用原回执。若状态未知、服务异常或账单不明则停止，请核对服务商记录，避免复制项目或删除账本后重复调用。运行目录只供本地使用。

打开 `audit-review.html` 或单文件 `audit-portable.html`。默认先看人工队列，按目标采纳或忽略建议。在「复核详情」里查看逐项意见、用量和费用。模型补球使用紧框拟合椭圆，地表按模型多边形绘制，属于近似轮廓。表述中的“确定”是模型自报，尚未经独立数据校准。

- 自动通过要求训练帧、有效回执、模型明确认可整帧、逐个预标都有确定意见、没有剩余疑点、识别类别与输出轮廓集合一致且轮廓合法。自动通过帧可从队列下拉框抽查。
- 评测集、全空帧、无法解析、模型不确定和未返回的画面都交给人。模型建议和旧讲解示例分离。只改审核页或 `audit.json` 不能取得自动通过资格。
- `export-auto` 从回执重建结果，只生成有标签的训练集和 `AUTO_TRAIN.txt`。已有人工复核文件时传入 `--exclude-review`，排除人工已编辑、确认或跳过的帧。没有通过样本就不创建目录。

```sh
python -m dataset export-auto work/single --out work/machine-only
python -m dataset export-auto work/single --exclude-review /path/to/review.json --out work/machine-remaining
```

### 可选的本地 SAM 描边

例如，百炼提示鞋旁可能漏了球，原预标只有砖路。若模型把球列入可见类别，工具会从地面白点中取排名最高的一个作提示框，让 [SAM 2.1 Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny) 在局部描边。白点也可能是反光，采纳前要看原图。

```sh
python -m dataset.fetch --sam
python -m dataset audit work/single --sam --portable
```

第一条只需执行一次，下载约 156 MB 权重。第二条读取已有百炼回执，本地运行，不再请求云端。新项目也可在已授权的 `audit --send` 命令上加 `--sam`。不加 `--sam` 时无需该权重。

打开 `sam-portable.html`。虚线表示当前建议。「对照」并排展示原图、原预标和当前候选。点「采纳」或直接拖动候选只改这一个目标，其他修改保留。点「忽略」保留已有草稿。采纳、忽略与整帧确认均可撤销。原 `audit.json` 与 `audit-portable.html` 可单独对照。两组页面在浏览器中分别暂存，已有人工进度可用「导入」载入。

SAM 使用要求重画的原目标框或新增目标的有效位置。对预标已有的球，匹配框内白点以减少阴影。没有定位依据的文字疑点留给人看。路沿框若含大块草地，SAM 也可能沿草地区域描边。候选数量不代表节省的工作量。`sam.json` 中的 `sam.seconds` 是本地耗时，`stats` 沿用云端用量和原人审分流。SAM 草稿不进入 `export-auto`。

## 复核与导出

用 Chrome 打开输出目录中的 `review.html`，旁边的 `clip-*` 目录须保留。`--portable` 额外生成内嵌图片和带声音预览的 `portable.html`，适合单片。带声音的预览经过压缩，训练图从原片独立解码。原视频、复核页、截图和转写都应留在授权环境内。

1. 用底部缩略图或左右键换帧。发现疑似漏球时优先放大到球的位置。点左侧整帧图移动视野，用滚轮缩放。按住空格或「原图」隐藏标注，松开恢复。「回看原片」可听口述，校正另存。
2. 点草稿中的目标或画面轮廓编辑。拖球心移动，拉黄点缩放。拖边线或白点调整路沿和草地，双击边线加点、双击白点删点。选中目标后点「重画」可替换整个轮廓。点「补画」增加新目标，圆形依次点球心与边缘，多边形沿边界点选后点「完成」。
3. 逐项检查建议和未标区域，确认前点「整帧」核对六类目标。只有草稿里的轮廓会保存为标注。点「确认并下一帧」直接前进，误点可撤销回到上一帧。没有轮廓时需再次确认六类均无。看不清就跳过。修改已确认轮廓会撤销确认。
4. 用「保存复核」下载 JSON，可以重新导入。浏览器暂存取决于浏览器和文件路径，换设备、版本或目录前请下载备份。将复核文件路径传给导出命令。

单独加载的 `guide.json` 用于示例讲解，与模型复核隔离。复制示例会替换本帧草稿，仍需核对整帧。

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
python -m unittest discover -s tests -p 'test_*.py'
node tests/dataset.cjs work/single/review.html
node tests/model-review.cjs work/single/audit-portable.html
python -m dataset.smoke work/labels01 --weights /path/to/yolo26s-seg.pt --imgsz 960
```

浏览器测试复用仓库的 Playwright 与 Chrome。传入带修正示例的第 5 洞单文件时另外测试补球、导入、示例与人工复核隔离。`smoke` 只读前两张图，关闭随机增强和重叠掩膜合并，统计分割监督像素。指定已核验的 YOLO26s-seg 权重后，还会在内存中把类别改成六类，计算损失和梯度，不更新权重。若前两张均为负样本，请先选有正例的批次做此检查。

本工具遵循[项目许可](../LICENSE)。权重、依赖及现场素材单独适用各自的使用条件。运行前确认素材和模型可用于预定用途。`work/` 已由 Git 忽略，不要把现场数据或模型加入版本库。
