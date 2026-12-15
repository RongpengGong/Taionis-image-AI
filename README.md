<p align="center">
  <img src="docs/assets/taionis-logo.png" alt="Taionis 太元" width="120" />
</p>

<h1 align="center">Taionis image-AI · 太元 图片转 Illustrator</h1>

<h3 align="center">把一张科研示意图，变成 Illustrator 里每一笔都能改的矢量图</h3>

<p align="center">
  AI 智能体看懂图片，在你的 Illustrator 里一个对象一个对象地实时画出来：路径、复合路径、渐变、可编辑文字，全部是原生对象。不需要额外的识图 API，也不会自动保存你的文件。
</p>

<p align="center">
  <b>中文</b> | <a href="README.en.md">English</a>
</p>

<p align="center">
  <img alt="macOS" src="https://img.shields.io/badge/macOS-已测试-1B54E8?style=for-the-badge&logo=apple&labelColor=20242D">
  <img alt="Illustrator" src="https://img.shields.io/badge/Illustrator-2026-FF9A00?style=for-the-badge&logo=adobeillustrator&logoColor=white&labelColor=20242D">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9%2B-34D399?style=for-the-badge&logo=python&logoColor=white&labelColor=20242D">
  <img alt="no API key" src="https://img.shields.io/badge/识图-无需API-E3B341?style=for-the-badge&labelColor=20242D">
  <br/>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude%20Code-支持-D97757?style=flat-square&labelColor=20242D">
  <img alt="Codex" src="https://img.shields.io/badge/Codex-支持-10A37F?style=flat-square&labelColor=20242D">
  <img alt="DeepSeek Harness" src="https://img.shields.io/badge/DeepSeek%20Harness-支持-4D6BFE?style=flat-square&labelColor=20242D">
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/github/license/RongpengGong/Taionis-image-AI?style=for-the-badge&color=5319E7&labelColor=20242D"></a>
</p>

<p align="center">
  <img src="docs/assets/cursors.gif" alt="12 个彩色光标从两侧进入 Illustrator，分区绘制细胞，再由两个光标局部改色" width="100%" />
  <br/><sub>Illustrator 窗口实录节选，加速预览。12 个虚拟光标画出 600 条路径和 16 个文本框，随后只改细胞核的两条路径。<a href="references/cursors.md">运行约一分钟的原速演示</a></sub>
</p>

<p align="center">
  <img src="docs/assets/cellchat-compare.png" alt="左：原图；右：在 Illustrator 中重绘的可编辑矢量图" width="100%" />
  <br/><sub>左边是原图，右边是智能体在 Illustrator 里实时重绘后导出的结果：1,073 个原生对象，文字、曲线、配色都可以直接编辑。原图为 CellChat 工作流程图（Jin et al., <i>Nature Protocols</i>），仅作效果演示。</sub>
</p>

如果太元 image-AI 对你有帮助，欢迎点右上角的 **⭐ Star**。

---

## 为什么做太元 image-AI

做科研图的人常常遇到这些问题：

* **只有一张位图。** 论文里、组会 PPT 里、导师发来的截图里的示意图，想改一个标签、换一种配色，只能从头画。
* **自动描摹不能用。** 图像描摹得到的是成百上千个碎片色块，文字变成轮廓，线条粗细不能改，比重画还难收拾。
* **重画太花时间。** 一张多面板的工作流程图，手工在 Illustrator 里还原要几个小时。
* **投稿要矢量。** 期刊要求可编辑、可缩放的图，PNG 截图过不了。

太元 image-AI 让 AI 智能体先读懂图片，再像设计师一样**逐个对象**地在你的 Illustrator 里画出来：标题是真文字，箭头是真路径，环形有真的孔，热图每一格都能单独改色。

---

## 功能一览

| | 能做什么 |
|---|---|
| 🤝 **多智能体** | Claude Code、Codex、DeepSeek Harness 都能用，一条命令同时装好 |
| 👁 **识图** | 能看图的模型直接读图；**看不了图的纯文本模型**也能用：`describe` 用 macOS 自带的 Vision 在本机做 OCR，再加上颜色分割，生成一份带坐标的结构化图片报告 |
| 📏 **测量** | `probe` 从原图直接量出配色、热图每格颜色、边框和坐标轴位置、圆点和柱子的坐标，不靠目测 |
| ✏️ **实时绘制** | 每个面板提交后，Illustrator 中会逐步创建原生对象 |
| 🖱 **多光标绘图** | 可选 1–24 个带名字的虚拟光标分区描线、写字和局部改图，支持录制 Illustrator 窗口 |
| 🧬 **原生对象** | 精确的三次贝塞尔曲线、真实描边、复合路径孔洞、线性/径向渐变、虚线、透明度、嵌入位图 |
| 🔤 **可编辑文字** | 点文字按基线定位，支持上下标（K₁、[AG]²）、旋转、多色文字；中文自动使用苹方 |
| 🗂 **图层结构** | 每个面板一个图层，每个元素组都有名字，打开就能按面板修改 |
| 🔍 **自动比对** | `compare` 按面板给原图和导出图打分，标出差得最多的区域并裁出对比图 |
| 🛠 **原地修正** | `update` 只重画画错的那几个对象并保持原来的图层顺序，不用整张重来 |
| 🧰 **figkit** | 热图、柱状图、散点、饼图、弦图条带、冲积图流带、箭头、管道轮廓、图例等科研图常用元素 |
| 🔒 **不动你的文件** | 只在新建的文档里画，不碰已打开的其他文档；全程不自动保存，由你决定存不存 |

---

## 工作原理

```
原图 ──► 智能体读图（或 describe 报告）+ probe 测量 ──► figkit 生成 SVG 片段（按面板）
                                          │
                     ai_session.py append-svg / update
                                          ▼
                 AppleScript do javascript ──► Illustrator 原生对象（实时出现）
                                          │
                     export PNG ──► compare 打分 ──► 修正最差的面板
```

识图和构图都发生在对话里的智能体身上；本地脚本只负责测量、绘制和比对，不会假装自己"识别"了图片。

---

## 快速开始

### 1. 准备

* macOS + Adobe Illustrator（在 Illustrator 2026 / 30.1.0 上开发）
* Python 3.9+；测量和比对需要 `pip install -r requirements.txt`（Pillow、numpy）
* 一个能执行本地命令的智能体：[Claude Code](https://claude.com/claude-code)、[Codex](https://developers.openai.com/codex)、DeepSeek Harness 等。模型能看图更好，不能看图也可以
* 本机 OCR 需要 Xcode 命令行工具（`xcode-select --install`），完全离线

### 2. 安装

```bash
git clone https://github.com/RongpengGong/Taionis-image-AI ~/Taionis-image-AI
~/Taionis-image-AI/install.sh
```

`install.sh` 把技能放进通用技能目录 `~/.agents/skills/taionis-image-ai`，再链接到各智能体自己的目录，以后 `git pull` 一次，所有智能体一起更新：

| 智能体 | 读取位置 | 调用方式 |
|---|---|---|
| Claude Code | `~/.claude/skills/taionis-image-ai`（链接） | `/taionis-image-ai` |
| Codex | `~/.codex/skills/taionis-image-ai`（链接），新版也读 `~/.agents/skills` | `$taionis-image-ai` |
| DeepSeek Harness | `~/.agents/skills/taionis-image-ai` | 提到「taionis-image-ai」或直接说「把这张图在 Illustrator 里重画」 |

只装其中几个：`./install.sh claude codex`；卸载：`./install.sh --uninstall`（只删链接，不删仓库）。脚本不会覆盖已有的同名文件夹。

### 3. 自检

```bash
python3 ~/.agents/skills/taionis-image-ai/scripts/ai_session.py doctor
```

第一次运行时 macOS 会询问是否允许终端控制 Illustrator，请点「允许」。如果提示 -1743，到「系统设置 → 隐私与安全性 → 自动化」里打开。

### 4. 使用

把图片发给智能体（或告诉它图片路径）：

```text
/taionis-image-ai 把这张图在 Illustrator 里重画成可编辑矢量图，文字保持可编辑，不要自动保存。   # Claude Code
$taionis-image-ai 把 ~/Desktop/fig1.png 在 Illustrator 里重画成可编辑矢量图。                   # Codex
用 taionis-image-ai 技能，把 ~/Desktop/fig1.png 重画到 Illustrator，可编辑，不要保存。          # DeepSeek Harness
```

智能体会新建一个空白文档，按面板逐个画出来，导出预览和原图比对，再修正差异。画完后文档保持打开，**请自己按 ⌘S 保存**。

> **模型看不了图怎么办？** 技能会先运行 `describe.py`：在本机用 macOS Vision 识别所有文字（含竖排的坐标轴标题），用颜色分割找出色块、圆点、线条和热图区域，写成一份带坐标的 `report.md`。纯文本模型照着这份报告和 `probe` 的测量结果作图，并会如实告诉你它是"根据测量"而不是"看着图"画的。效果通常不如能看图的模型，复杂插画建议用能看图的模型。

### 5. 多光标绘图与录屏

在 Codex 或 Claude Code 里可以直接说「用太元开 12 个光标，在 Illustrator 里一起画这张图，文字保持可编辑」。普通绘图默认关闭光标。打开后默认 12 个，也可以指定 1–24 个。每个光标负责一片区域，实际数量最多等于本次提交的对象数。它们由本机脚本模拟，共用一个文档。

在仓库目录下运行约一分钟的演示，先绘制细胞，再把细胞核从紫色改成蓝色。绘图结束后临时光标图层自动移除，文档留在 Illustrator 中供你编辑和保存。

```bash
python3 examples/cursors/demo.py --output-root out --cursors 12
```

想把工具栏、画板和停靠的图层面板一同录下来，可以在上面命令末尾加上 `--record-window out/illustrator.mp4 --video-size 3840`。录制前请把目标窗口放在前台。窗口录制需要 macOS 13+、Swift 和系统录屏权限。若只要画板内容，`ai_session.py draw` 另有 `--video` 选项。[参数、局部更新和中途停止](references/cursors.md)

### 命令行一览

```bash
S=scripts/ai_session.py
python3 $S start      --output-root out --view-box 0 0 798 760     # 新建空白文档
python3 $S append-svg --session out/taionis_1 --svg panel.svg      # 追加一个面板
python3 $S update     --session out/taionis_1 --svg fix.svg        # 按 id 原地重画
python3 $S remove     --session out/taionis_1 --ids label-3        # 删除本会话画的对象
python3 $S export     --session out/taionis_1 --png out/render.png # 导出预览（不保存 .ai）
python3 $S finish     --session out/taionis_1                      # 结束，保持打开、不保存
python3 scripts/describe.py img.png --out-dir out/describe          # 给纯文本模型的结构化图片报告
python3 scripts/probe.py   img.png --box 46 147 120 84 --grid 10 12  # 读热图每格颜色
python3 scripts/compare.py --reference img.png --render out/render.png --out-dir out/cmp --svg panels/*.svg
```

完整的 SVG 约定见 [references/svg-contract.md](references/svg-contract.md)，智能体的工作流程见 [SKILL.md](SKILL.md)。

---

## 适用范围

* **适合**：工作流程图、机制示意图、流程图、方法总览图、带热图/散点/柱状图示意的多面板图。
* **保留原图**：显微照片、SEM、实测热图等真实数据不会被"画"出来，避免虚构数据；它们作为嵌入位图放进去，标注照样是可编辑矢量。
* **会近似的地方**：字体以你电脑上已安装的为准；复杂插画会被简化；渐变始终铺满对象范围。重绘结果使用前请对照原图检查。
* **平台**：目前只支持 macOS + Illustrator；智能体不限，能执行本地命令即可。

---

## 路线图

* **太元 image-PPT**：同样的方式，把图片重绘为 PowerPoint / WPS 里的可编辑原生对象，即将推出。
* 更多 figkit 组件：网络图、韦恩图、时间轴、细胞与器官图标库。

---

## 关于太元 Taionis

* **本源（Origin）：** 探索智能产生的根本规律。
* **演化（Evolution）：** 让智能不断学习、协作与进化。
* **文明（Civilization）：** 以智能技术推动人类知识与文明的发展。

> *To build intelligence that expands the frontiers of human knowledge.*

同系列产品：[PaperMap · 本地文献知识地图](https://github.com/RongpengGong/PaperMap)。

---

## 致谢

* 多光标的视觉灵感来自 [cell_su7](https://github.com/yrui-cmd/cell_su7)。太元在自己的 SVG 对象和 Illustrator 会话上实现了分区调度、临时光标和窗口录制。
* 示例原图来自 CellChat 工作流程图（Jin, Plikus & Nie, *Nature Protocols*），版权归原作者和出版方所有，这里仅用于演示重绘效果。
* 感谢 [Claude](https://claude.ai)（Anthropic）在开发中的协助。

## 开源许可证

[GNU AGPL-3.0](LICENSE)。
