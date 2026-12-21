# GolfRef AI · 第 5 洞

**仅限非商业学习、试用和本地修改。商用及对外分发均须事先取得书面授权。** [查看许可](LICENSE) · [申请授权](https://github.com/DESONGs/golf-ai-referee/issues/new?title=GolfRef%20AI%20授权申请)

一颗白球停在砖铺面上，球童问「往哪里抛？」在裁判长工作台上，先看原球位和旗杆方向，再核对 AI 建议，最后决定签发、暂缓或改判。

**[下载完整项目 ZIP](https://github.com/DESONGs/golf-ai-referee/archive/refs/heads/main.zip)** · [演示视频](prototype/GolfRef-05.mp4) · [产品设计与操作图解](design/README.md)

解压后用 Chrome 打开 **`prototype/GolfRef-05.html`**。若只想试用，点击 [单文件原型](prototype/GolfRef-05.html) 后选择 Download raw file，保存并双击打开。GitHub 文件页不会执行交互脚本。

![第 5 洞裁判长工作台](design/decision-desktop.png)

| 想看什么 | 打开的文件 | 可以试的操作 |
| --- | --- | --- |
| 球童和裁判如何协作 | [第 5 洞实拍模拟](prototype/GolfRef-05.html) | 上报后切到桌面复核，签发后回到球童端确认收到 |
| 哪些位置需要复核 | [AR 空间定位](prototype/ar.html) | 找到「横切 2 米」，切换偏后、正横切、偏前，观察误差区间 |
| 证据如何影响时延 | [端侧实测报告](research/report.html) | 调整抽帧频率、上行速度和模型耗时 |
| 多场景界面与视觉规范 | [原版前端](frontend/index.html) | 切换桌面、移动和球车视图。原版通过网络加载 Tailwind |
| 实验依据 | [证据样例](research/hole-05.json) · [单案数据说明](research/GolfRef-05/README.md) | 结合逐帧记录查看哪些字段仍未知 |

### 手机视频预标与微调数据

[数据处理工具](dataset/README.md)可以在本机处理单条手机视频或整个目录。人审分支 `data/human-review` 逐帧确认。本分支 `data/model-review` 还可显式调用百炼北京区的多模态模型复核。模型通过的训练帧独立导出，疑点、验证集和测试集交由人审。预标和纠错都在训练数据准备阶段完成。

### 本地开发

在仓库根目录运行 `python3 src/build.py`。脚本以 [原版 HTML](frontend/index.html) 为模板，将 [回放逻辑](src/replay.js)、[初判界面](src/opinion.js)、样式、视频与步骤记录打包到单文件原型。模板有校验，若修改原版，需要同步检查替换位置、更新校验值并重新验证。AR 和报告的 HTML 各自内含可直接编辑的样式和脚本。

安装 Node.js 和 Chrome 后，可在仓库根目录运行以下检查。测试截图保存在本地 work 目录。

```sh
npm install --no-save --package-lock=false playwright
node tests/flow.cjs
node tests/ar.cjs
node tests/report.cjs
```

### 使用边界

页面以本地状态模拟角色协作，刷新或切换章节会重载记录。没有在线 AI 推理、真实消息投递或手机 AR 测距。单案数据不能代表球场整体准确率。

### 授权范围

商业产品、客户交付和企业内部业务运营均须先取得书面授权。即使免费，也须另行获准后才能对外分发原版或修改版。现场影像、原声和品牌标志仅限随项目本地展示。GitHub 服务条款允许的查看和 Fork 权利保留。第三方内容遵循[各自许可](THIRD_PARTY_NOTICES.md)。
