# Codex Handoff · 高尔夫执裁原型线（`design/hole-05`）

- **目标仓库**：`https://github.com/DESONGs/golf-ai-referee`
- **对应分支**：`design/hole-05`（与数据处理线 `data/pipeline` 严格隔离）
- **关联 Codex 会话**：`01a28d08-fea4-7020-a21d-2b5f062a4c5a` / `01a2933f-5242-7e52-9413-f7ef3656ae8b`

## 本轮完成的 UI/UX 与工程改造

聚焦 **裁判长远程执裁、第 5 洞实拍证据核查与 AR 空间补救验证**，以 **Turnsu Design System v3.3**（全面去卡片化无框平铺画布 × 原版灵猫与 `t` 矢量标志 × 2px 原橙激活标尺 × 双主按钮无障碍规范）统一优化 `prototype/GolfRef-05.html`（由 `src/` 重新构建）与 `prototype/ar.html`：

1. **顶部演示导览条收紧与视觉统一（`src/presentation.css`）**
   - `#walk` 由厚重灰胶囊栏收紧为 `44px` Turnsu 深碳细线导览条，激活步骤采用 `2px` `#FD7106` 底边线与等宽序号，与下方 Turnsu 主导览条形成一致的层级节奏。
2. **实拍视频关键帧联动与「AI 读片依据」放大核查弹窗（`src/opinion.js` / `src/opinion.css` / `src/replay.js`）**
   - 播放或拖拽 5 号洞实拍视频时，右侧 3 个时间锚点（`00:02.4` / `00:05.6` / `00:12.0`）自动同步高亮当前片段（`2px` `#FD7106` 左翼标尺）。
   - `AI 读片依据` 中的两张实拍局部关键帧（`05.62 s 球位受妨碍`、`12.03 s 核查方向`）支持点击打开无框大图核查弹窗（`#plateModal`），内置「隐藏/显示 AI 标注」开关（核查无遮挡原图）与「跳至视频该秒」直达按钮。
3. **裁判长签发前 3 项 R&A 16.1b 交互核查清单（`src/opinion.js` / `src/opinion.css`）**
   - 将右侧「场地 / 妨碍 / 距离」静态条款升级为可点击勾选的核查清单（实时显示 `已核 X/3`），同时保持非阻塞设计，不阻碍裁判长紧急情况下一键签发。
4. **AR 空间专题原型视觉统一（`prototype/ar.html`）**
   - 从旧版深绿专题样式统一升级为 Turnsu v3.3 纯白无框平铺画布（`#FFFFFF` + `1px` 极细分隔线 + 原版 Turnsu `cat + t` 标志 + 单一焦点交互几何实验台 + 无框台账表格），完整保留全部 ARKit/ARCore 几何曲线计算、误差推算器与实测数据。

## 保留的不可破坏边界

- 保持 `frontend/index.html` 原始文件及其 SHA-256 校验不变，`python3 src/build.py` 可完整复现构建 `prototype/GolfRef-05.html`。
- 完整保留第 5 洞实拍视频、原声、规则依据链接、模拟边界提示与离线零外部请求约束。

## 复现与验证命令

```bash
# 重新构建第 5 洞完整单文件原型
python3 src/build.py

# 执裁主流程端到端测试（含大图核查弹窗、核查清单、签发、球童回执、覆判与入库）
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/flow.cjs

# AR 空间计算与 1360 / 390 / 320 多视口零溢出测试
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/ar.cjs
```

## 给 Codex 后续接手建议

1. 如需将新版交互合并进 `main`，请先在 GitHub 审阅 `design/hole-05` 的 PR 差异，保持 `design/hole-05` 与 `data/pipeline` 两条开发线职责分离。
2. 下一阶段若接入真实后端推理接口（替换单案回放），可将 `src/opinion.js` 的 `plateMeta` 与 `hole5Checks` 直接绑定到后端返回的帧级证据与规则核查 Schema。
