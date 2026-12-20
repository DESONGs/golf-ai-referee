# GolfRef AI · 第 5 洞

一颗白球停在砖铺面上，球童问「往哪里抛？」在裁判长工作台上，先看原球位和旗杆方向，再核对 AI 建议，最后决定签发、暂缓或改判。

**[下载完整项目 ZIP](https://github.com/DESONGs/golf-ai-referee/archive/refs/heads/design/hole-05.zip)** · [演示视频](prototype/GolfRef-05.mp4) · [产品设计与操作图解](design/README.md)

解压后用 Chrome 打开 **`prototype/GolfRef-05.html`**。若只想试用，点击 [单文件原型](prototype/GolfRef-05.html) 后选择 Download raw file，保存并双击打开。GitHub 文件页不会执行交互脚本。

![第 5 洞裁判长工作台](design/decision-desktop.png)

| 想看什么 | 打开的文件 | 可以试的操作 |
| --- | --- | --- |
| 球童和裁判如何协作 | [第 5 洞实拍模拟](prototype/GolfRef-05.html) | 上报后切到桌面复核，签发后回到球童端确认收到 |
| 哪些位置需要复核 | [AR 空间定位](prototype/ar.html) | 找到「横切 2 米」，切换偏后、正横切、偏前，观察误差区间 |
| 证据如何影响时延 | [端侧实测报告](research/report.html) | 调整抽帧频率、上行速度和模型耗时 |
| 多场景界面与视觉规范 | [原版前端](frontend/index.html) | 切换桌面、移动和球车视图。原版通过网络加载 Tailwind |
| 实验依据 | [证据样例](research/hole-05.json) · [单案数据说明](research/GolfRef-05/README.md) | 结合逐帧记录查看哪些字段仍未知 |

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

页面以本地状态模拟角色协作，刷新或切换章节会重载记录。没有在线 AI 推理、真实消息投递或手机 AR 测距。现场影像仅供授权范围内复核。单案数据不能代表球场整体准确率。
