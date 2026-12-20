# 高尔夫 AI 辅助执裁 · 第 5 洞单案验证

2026-12-20。这个包保留一次真实视频的本地推理结果。数据直接可读，不需要运行脚本。原视频、权重、账户、模型服务均未打包。没有球场坐标真值，不能用作训练集或对外性能承诺。

## 先看 evidence

- frames.csv 有原片全部 350 帧。帧号从 0 开始，时间近似为帧号 ÷ 29。框坐标为原图像素的左上角、宽和高。空白分数表示低于保留阈值 0.01 或无框。人工可见性核对仅覆盖固定每秒 2 帧样本，未核对的单元格为空。现场人员方向来自上次对话。
- phase.csv 把命中的帧号投到不同抽帧位置。29 种起点属于同一条视频。只有 frames_per_second 与 phase_0_to_28 都相同时才是同一组。每组的 hits 是过线帧数。
- all.json 为 640 长边的全帧检测记录。ball-尺寸-切片边长.json 为单独的抽样对照，其中切片边长 0 表示不切。统计前取最初 25 个均匀样本，不包含附加观察帧 163 和 181。boxes 顺序为左、上、宽、高、分数，ms 为单张实耗。耗时仅供同机参考。
- tracks.json 为以第 174、179 帧检测结果分别启动的短时双向追踪。align.json 为平面对齐试验。roi 是裁去上方的比例，end 是投影到 stop 帧的像素位置，远距离外推明显不稳定。stats 依次是最少内点数、内点数中位数、最低内点比例。local 是与可见球位的局部误差，不能换算成厘米。
- seg640.json、seg1024.json 的每条框按左、上、右、下、分数、类别编号排列。mask-probes.csv 给出人工选点覆盖的各个候选，编号从 0 开始。polygons.json 仅包含报告使用的简化轮廓。没有地表语义真值。
- bench.json 为第一轮，replay-bench.json 为解压验证包后的第二轮。各自是每秒 10 帧的首次与三次热运行，再加 6 帧和 2 帧各一次。wall 以秒计，since_launch 为进程内累计耗时。parts 给出首帧、最高分帧、末帧、局部 JPEG 和数据字节数。掩膜只在本地运行，未装入上传包。时间不含在线规则调用和返回。全帧与分割测试有局部并发，不能用各批次的单帧耗时相加替代 bench.json。

## 复核条件

本次平台为 macOS、Apple M2、Python 3.12、四线程 CPU，版本见 requirements.txt。所有复测只针对这一条竖屏原片，人工坐标和视频参数不可套到其他视频。源文件的哈希在 case.py 中，执行前会校验。下载相关文件前请自行核对授权与来源。

1. 在本包根目录准备原片 case.mp4。原片校验值见报告，无需外发。
2. 检测权重 golfballyolov8n.pt 取自 https://github.com/RyanShihabi/Golf-Ball-Broadcast-Model/tree/0ddefc7ebdcf1da60063be49b89f8de405c21821/weights 。分割权重 FastSAM-s.pt 来自 https://github.com/ultralytics/assets/releases/download/v8.3.0/FastSAM-s.pt 。放到本包根目录。脚本以受限模式加载，禁用模型自动下载。
3. 如需重新推理，在本包目录用下列命令创建独立 Python 环境。安装依赖需要网络，模型推理在本机完成。更换系统、硬件或版本时会出现耗时和数值差异。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python bench.py
.venv/bin/python full.py
.venv/bin/python spatial.py
.venv/bin/python experiments.py
.venv/bin/python checkseg.py
```

结果写入解压后的根目录，保留在 evidence 中的本次数据不会被覆盖。先运行 full.py 再运行 spatial.py，先运行 experiments.py 再运行 checkseg.py。程序不训练模型，不部署服务，不向模型网站提交视频。单案实验的独立变量见报告。
