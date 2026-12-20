# Turnsu × GolfRef AI — 高尔夫规则 AI 辅助执裁原型

[项目许可](../LICENSE) · 仅限非商业学习、试用和本地修改。商用及对外分发须事先取得书面授权。

基于 **Turnsu Design System v3.3**（全面「去卡片化」无框平铺画布 × TDesign Token 契约 × Series 04 `agent` 智能编排系 × 原版灵猫与 `t` 矢量标志）构建的双端交互前端原型。

## 目录结构

- `index.html` — 单页可交互原型（桌面端主控台 + 裁判长移动端/球车极简模式 + 球童视频上传端 + 赛后判例蒸馏库，全端实时共享状态）
- `styles/borderless-flat-canvas.css` — Turnsu Design System v3.3 无框平铺与 TDesign Token 契约参考表
- `assets/turnsu-lockup.svg` / `turnsu-lockup-light.svg` / `turnsu-symbol.svg` — Turnsu 原版「灵猫与 `t`」完整矢量标志

## 本地运行

直接用现代浏览器打开 `index.html`，或在目录内启动任意静态服务器（例如 `python3 -m http.server 8080`）访问即可。

> 说明：原型中预置的洞号、球员、规则判例与视频帧均为功能示意数据。
