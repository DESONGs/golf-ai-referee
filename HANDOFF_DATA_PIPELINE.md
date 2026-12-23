# Codex Handoff · 数据处理线（`data/pipeline`）

- **目标仓库**：`https://github.com/DESONGs/golf-ai-referee`
- **对应分支**：`data/pipeline`（与高尔夫执裁原型分支 `design/hole-05` 严格隔离）
- **关联 Codex 会话**：`01a29224-be16-7891-a7e7-7d15c8fdd60e` / `01a2982b-d6cc-7931-bea2-2ee34e98ebc5`

## 本轮完成的 UI/UX 与工程改造

聚焦 **60 条视频 / 540+ 帧高频复核场景**，以 **Turnsu Design System v3.3**（深碳无框平铺画布 × Series 04 Agent 审批门禁 × 双主按钮无障碍规范 × 原版灵猫与 `t` 符号）重构标注复核工作台（`dataset/review.html`、`dataset/review.css`、`dataset/review.js`）：

1. **中性深碳画布与零偏色校正**
   - 画布由偏青灰统一为 Turnsu 中性深碳（舞台 `#121210`、功能面板 `#191816`、`1px` 极细分隔线），避免干扰绿草、白球、红砖与黄色/橙色掩膜辨识。
   - 顶栏接入原版 Turnsu `cat + t` 矢量符号（`#FD7106`），去掉浮空灰盒卡片。
2. **Agent 审批门禁与无障碍双主操作**
   - 「修改建议」改为 `2px` `#FD7106` 左翼标尺 + 暖杏浅底，并直接标出建议来源（`SAM 描边` / `模型建议`）。
   - `采纳` 采用碳墨反相白底黑字（`#F5F2ED` / `#121211`），`确认并下一帧` 采用 Turnsu 品牌原橙配深咖黑字（`#FD7106` / `#17100A`，禁止橙底白小字）。
3. **高频复核效率与视觉聚焦**
   - 新增单键快捷键：`A` 采纳、`X` 忽略、`[`/`]` 切换建议、`V`/`H`/`D` 切换工具、`F`/`0` 定位与整帧、`C` 并排对照、`S` 跳过、`Delete`/`Backspace` 删除选中、`1`–`6` 切换/定位六类标签；已在「复核详情 → 键盘快捷键」汇总。
   - 选中轮廓或建议时自动压低非选中多边形透明度，降低密集轮廓（如第 45 帧路沿与铺面）编辑干扰。
   - 左侧整帧定位图新增非交互式目标圆点与橙色建议定位环（`#mapMarks`）；底部帧带为存在未处理建议的帧增加 `6px` 橙色待审圆点。
   - Toast 提示下移至工具栏下方（`top: 114px` / 移动端 `102px`），不再遮挡顶部操作按钮与底部缩略图。

## 保留的不可破坏边界

- 保持严格离线 CSP（零外部网络请求），未修改抽帧、YOLO 预标、百炼调用、SAM 描边、坐标校验与 YOLO/COCO 导出逻辑。
- 新增快捷键不会在 `<dialog open>`、文本输入或拖拽过程中误触发，并保留原有全部 DOM 契约。

## 复现与验证命令

```bash
# 重新生成便携复核页（复用已有实测回执，新增 API 费用 ¥0）
work/data-env/bin/python -c '
import json; from pathlib import Path; from dataset.__main__ import page
vlm = Path("work/hole05-vlm")
page(vlm, portable=True, audit=json.loads((vlm / "sam.json").read_text()))
page(vlm, portable=True, audit=json.loads((vlm / "audit.json").read_text()))
'

# 单元测试（15/15）
work/data-env/bin/python -m unittest tests/test_dataset.py tests/test_model_review.py

# Playwright 端到端与快捷键回归验收（含 1440 / 1280 / 1024 / 768 / 390 / 360 视口检查）
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/model-review.cjs work/hole05-vlm/sam-portable.html work/hole05-vlm/audit-portable.html
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/dataset.cjs work/hole05/portable.html
```

## 给 Codex 后续接手建议

1. 使用新版复核工作台批量跑通下一批真实视频（如 60 条），统计每类目标的漏标率、误标率与真实人工单帧耗时。
2. 结合第 110 帧 7×7 px 小球在缩放后掩膜像素偏少的问题，在进入正式端侧微调（新开 `model/training` 分支）前，落实全图 + 小球局部裁剪混合样本策略。
