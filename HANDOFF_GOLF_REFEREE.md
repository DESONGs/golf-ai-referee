# Codex Handoff · 高尔夫执裁原型线（`design/hole-05`）

- **目标仓库**：`https://github.com/DESONGs/golf-ai-referee`
- **对应分支**：`design/hole-05`（与数据处理线 `data/pipeline` 严格隔离）
- **关联 Codex 会话**：`01a2a905-2e17-7213-998e-3d91e29f00ea` / `01a28d08-fea4-7020-a21d-2b5f062a4c5a` / `01a2933f-5242-7e52-9413-f7ef3656ae8b`

## 本轮深度 UI/UX 重构与实测缺陷闭环

针对 Codex 在 `01a2a905` 审阅中发现的 4 项交互缺陷与中/小屏可用性痛点，完成第 5 洞执裁原型（`src/` → `prototype/GolfRef-05.html`）的系统性体验升级，并保持 `prototype/ar.html` 与 Turnsu Design System v3.3 无框平铺画布一致：

1. **右侧「AI 初判与决策舱」改为固定底部决策栏（Pinned Decision Dock）**
   - 右栏拆分为可滚动研判区（`.ai-scroll`）与底部固定决策栏（`.ai-dock`），确保在 `1280×720` 笔记本与 `390×844` 手机端下，「核实后采纳 AI 建议并签发 / 暂缓复核 / 否决 AI 覆判」三态按钮始终常驻可点，不再被长文案挤出屏外。
   - Toast 提示锚点移至顶栏下方，不再遮挡底部固定决策按钮。
2. **彻底修复核查清单串案与勾选重置视频（Per-Case Isolation + In-Place DOM Update）**
   - 核查状态由全局对象改为按案件挂载（`c.checks`），新上报第 5 洞案件（如 `CASE-98`）与已有案件（`CASE-97`）完全隔离，互不串案。
   - 点击勾选「场地 / 妨碍 / 距离」改为原地更新复选框与 `已核 X/3` 计数，不再触发整页 `render()`，视频播放进度与状态完全保留不被重置。
3. **彻底修复大图核查弹窗在 `1280×720` 裁切、桌面跳帧报错与手机跳帧不切屏**
   - `#plateModal` 采用弹性纵列布局并用 `min(100%, calc((88dvh - 156px) * 720 / 510))` 显式约束画幅，在 `1280×720`、`1440×900` 与 `390×844` 下大图与底部操作按钮均完整显示零裁切。
   - 弹窗内新增顶部关键帧直切标签（`05.62 s 原球位置` ↔ `12.03 s A / B 核查方向`），支持按 `Space` 快捷开关 AI 标注层；同时在 `AI 读片依据` 下方提供直接「定位 ▷」跳帧入口。
   - 清理弹窗跳帧按钮的事件冒泡冲突并在 `replay.js` 中增加 `.gridCase` 保护，消除桌面端 `TypeError`；窄屏（`< 1024px`）点「跳至视频」时自动切换至「会话与视频」面板、定位至目标秒数、高亮对应时间锚点并滚入视口。
4. **顶部导览收紧、视频锚点橙色高亮与真机全宽适配**
   - `#walk` 顶部步骤条进一步收紧至 `38px`，减少与主导航栏的视觉竞争；修复 `.cuts button.is-cue` 特异性，使当前视频片段左侧呈现清晰的 `2px` `#FD7106` 橙色激活标尺。
   - 在 `< 640px` 手机视口下去除「手机里套手机框」的冗余外边框，全幅贴边展示。

## 保留的不可破坏边界

- 保持 `frontend/index.html` 原始文件及其 SHA-256 校验不变，`python3 src/build.py` 可完整复现构建 `prototype/GolfRef-05.html`。
- 完整保留第 5 洞实拍视频、原声、两张关键帧、规则依据链接及离线零外部请求约束。

## 复现与验证命令

```bash
# 重新构建第 5 洞单文件原型
python3 src/build.py

# 执裁全流程 + 多视口回归（已覆盖 1400×1030、1280×720 弹窗与固定底栏、CASE-97/98 核查隔离、无视频重置、390×844 手机跳帧切屏与橙色锚点高亮）
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/flow.cjs

# AR 空间计算与专题报告多视口回归
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/ar.cjs
NODE_PATH=/Users/chenge/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules \
  node tests/report.cjs
```

## 给 Codex 后续接手建议

1. 本轮已闭环 `01a2a905` 审阅指出的全部三类阻断问题（核查串案与视频重置、大图跳帧报错与窄屏不可见、`1280×720` 弹窗裁切），可直接审阅 `main...design/hole-05` 差异并按需创建 PR。
2. 保持 `design/hole-05` 与 `data/pipeline` 两条开发线职责隔离；后续接入真实推理接口时，可直接将 `src/opinion.js` 中的 `plateMeta` 与 `c.checks` 映射到后端帧证据与规则核查结构。
