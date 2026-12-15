<p align="center">
  <img src="docs/assets/taionis-logo.png" alt="Taionis" width="120" />
</p>

<h1 align="center">Taionis image-AI · Image to editable Illustrator vectors</h1>

<h3 align="center">Turn a scientific figure into an Illustrator drawing where every stroke is editable</h3>

<p align="center">
  An AI agent reads the image and draws it live in your Illustrator, one native object at a time: paths, compound paths, gradients and live text. No separate vision API is needed, and your files are never saved automatically.
</p>

<p align="center">
  <a href="README.md">中文</a> | <b>English</b>
</p>

<p align="center">
  <img alt="macOS" src="https://img.shields.io/badge/macOS-tested-1B54E8?style=for-the-badge&logo=apple&labelColor=20242D">
  <img alt="Illustrator" src="https://img.shields.io/badge/Illustrator-2026-FF9A00?style=for-the-badge&logo=adobeillustrator&logoColor=white&labelColor=20242D">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9%2B-34D399?style=for-the-badge&logo=python&logoColor=white&labelColor=20242D">
  <img alt="no API key" src="https://img.shields.io/badge/vision-no%20API%20key-E3B341?style=for-the-badge&labelColor=20242D">
  <br/>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude%20Code-supported-D97757?style=flat-square&labelColor=20242D">
  <img alt="Codex" src="https://img.shields.io/badge/Codex-supported-10A37F?style=flat-square&labelColor=20242D">
  <img alt="DeepSeek Harness" src="https://img.shields.io/badge/DeepSeek%20Harness-supported-4D6BFE?style=flat-square&labelColor=20242D">
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/github/license/RongpengGong/Taionis-image-AI?style=for-the-badge&color=5319E7&labelColor=20242D"></a>
</p>

<p align="center">
  <img src="docs/assets/cursors.gif" alt="Twelve pointers draw a cell in Illustrator. Two of them recolour the nucleus." width="100%" />
  <br/><sub>Accelerated excerpt from the Illustrator window. Twelve simulated pointers draw 600 paths and 16 text frames. Two return for a local colour change. <a href="references/cursors.md">Run the full demo</a></sub>
</p>

<p align="center">
  <img src="docs/assets/cellchat-compare.png" alt="Left: original image; right: editable vector redraw in Illustrator" width="100%" />
  <br/><sub>Left: the original image. Right: the agent's live redraw in Illustrator, exported: 1,073 native objects, with editable text, curves and colours. The original is the CellChat workflow figure (Jin et al., <i>Nature Protocols</i>), shown for demonstration only.</sub>
</p>

If Taionis image-AI helps you, a **⭐ Star** is appreciated.

---

## Why

People who make scientific figures keep running into the same problems:

* **All you have is a bitmap.** Changing one label or colour in a figure from a paper, a slide or a screenshot means redrawing it.
* **Auto-trace is unusable.** Image Trace produces hundreds of colour fragments, outlines the text and loses stroke widths.
* **Redrawing takes hours.** Rebuilding a multi-panel workflow figure by hand in Illustrator is slow.
* **Journals want vectors.** Editable, scalable artwork is required; a PNG will not do.

Taionis image-AI lets an AI agent understand the figure first and then draw it **object by object** in your Illustrator: titles are real text, arrows are real paths, rings have real holes, and every heatmap cell can be recoloured on its own.

---

## Features

| | What it does |
|---|---|
| 🤝 **Any agent** | Works with Claude Code, Codex and DeepSeek Harness; one command installs it for all of them |
| 👁 **Vision** | Models that can see read the image directly. **Text-only models** work too: `describe` runs offline OCR with macOS Vision plus colour segmentation and writes a structured, coordinate-level image report |
| 📏 **Measure** | `probe` reads exact colours, heatmap cell colours, frame and axis lines, and dot/bar positions from the image |
| ✏️ **Live drawing** | Illustrator creates the native objects as each panel is submitted |
| 🖱 **Multi-cursor drawing** | Assign regions to 1–24 named virtual pointers, watch them trace paths and type live labels, and optionally record the Illustrator window |
| 🧬 **Native objects** | Exact cubic Béziers, real strokes, compound paths with true holes, linear/radial gradients, dashes, opacity, embedded images |
| 🔤 **Editable text** | Baseline-anchored point text with sub/superscripts (K₁, [AG]²), rotation and multi-colour runs; CJK text uses PingFang SC automatically |
| 🗂 **Layers** | One layer per panel and named groups, so the file is easy to edit |
| 🔍 **Compare** | `compare` scores the export against the reference per panel and crops the worst regions side by side |
| 🛠 **Fix in place** | `update` redraws only the wrong objects at their original stacking position instead of starting over |
| 🧰 **figkit** | Heatmaps, bars, scatter, pies, chord ribbons, alluvial bands, arrows, tube outlines, legends and more |
| 🔒 **Your files stay yours** | Draws only into a new document, never touches other open documents, and never saves automatically |

---

## How it works

```
image ──► agent reads (or describe report) + probe ──► figkit writes SVG fragments
                                              │
                         ai_session.py append-svg / update
                                              ▼
                 AppleScript do javascript ──► native Illustrator objects (live)
                                              │
                         export PNG ──► compare ──► fix the worst panels
```

Recognition and composition happen in the agent. The local scripts only measure, draw and compare; they never pretend to have recognised the image.

---

## Quick start

### 1. Requirements

* macOS + Adobe Illustrator (developed on Illustrator 2026 / 30.1.0)
* Python 3.9+; `pip install -r requirements.txt` (Pillow, numpy) for measuring and comparing
* An agent that can run local commands: [Claude Code](https://claude.com/claude-code), [Codex](https://developers.openai.com/codex), DeepSeek Harness, … Image input helps but is not required
* Local OCR needs the Xcode Command Line Tools (`xcode-select --install`); it runs fully offline

### 2. Install

```bash
git clone https://github.com/RongpengGong/Taionis-image-AI ~/Taionis-image-AI
~/Taionis-image-AI/install.sh
```

`install.sh` puts the skill in the shared skills folder `~/.agents/skills/taionis-image-ai` and links it into each agent's own folder, so one `git pull` updates them all:

| Agent | Reads from | Invoke with |
|---|---|---|
| Claude Code | `~/.claude/skills/taionis-image-ai` (link) | `/taionis-image-ai` |
| Codex | `~/.codex/skills/taionis-image-ai` (link); newer versions also read `~/.agents/skills` | `$taionis-image-ai` |
| DeepSeek Harness | `~/.agents/skills/taionis-image-ai` | mention "taionis-image-ai", or just ask to redraw a figure in Illustrator |

Only some agents: `./install.sh claude codex`. Uninstall: `./install.sh --uninstall` (removes the links, keeps the repository). Existing folders with the same name are never overwritten.

### 3. Self-check

```bash
python3 ~/.agents/skills/taionis-image-ai/scripts/ai_session.py doctor
```

On first use macOS asks whether your terminal may control Illustrator; click Allow. Error -1743 means it is blocked: enable it under System Settings › Privacy & Security › Automation.

### 4. Use

Send the image to your agent (or give it the file path):

```text
/taionis-image-ai Redraw this figure in Illustrator as editable vectors; keep text editable; don't save.   # Claude Code
$taionis-image-ai Redraw ~/Desktop/fig1.png in Illustrator as editable vectors.                          # Codex
Use the taionis-image-ai skill to redraw ~/Desktop/fig1.png in Illustrator, editable, unsaved.           # DeepSeek Harness
```

The agent opens a blank document, draws panel by panel, exports a preview, compares it with the original and fixes the differences. The document stays open when it finishes: **save it yourself with ⌘S**.

> **What if the model cannot see images?** The skill first runs `describe.py`: offline OCR with macOS Vision (including vertical axis titles) plus colour segmentation for blocks, dots, lines and heatmap regions, written to a coordinate-level `report.md`. A text-only model draws from that report and `probe` measurements, and tells you its redraw is based on measurements rather than on seeing the image. Results are usually weaker than with a vision model; use one for complex illustrations.

### 5. Multi-cursor drawing and recording

Ask your agent to “use Taionis to redraw this figure in Illustrator with 12 cursors and editable labels.” Ordinary drawing keeps the pointers off. Enable them with `--cursors` for 12, or choose 1–24. The local script simulates one pointer per region, capped by the number of objects in the submitted fragment.

From the project directory, run the one-minute example to draw the cell and change its nucleus from purple to blue. The temporary pointer layer disappears when the drawing ends. The document remains open for editing and manual saving.

```bash
python3 examples/cursors/demo.py --output-root out --cursors 12
```

To include the toolbar, artboard and docked panels, add `--record-window out/illustrator.mp4 --video-size 3840`. Keep the target document visible. Window capture needs macOS 13+, Swift and Screen Recording permission. For an artboard-only movie, use the separate `--video` option of `ai_session.py draw`. See the [examples, recording options and recovery instructions](references/cursors.md).

### Commands

```bash
S=scripts/ai_session.py
python3 $S start      --output-root out --view-box 0 0 798 760     # new blank document
python3 $S append-svg --session out/taionis_1 --svg panel.svg      # add a panel
python3 $S update     --session out/taionis_1 --svg fix.svg        # redraw objects by id, in place
python3 $S remove     --session out/taionis_1 --ids label-3        # delete objects this session drew
python3 $S export     --session out/taionis_1 --png out/render.png # preview PNG (does not save the .ai)
python3 $S finish     --session out/taionis_1                      # done; left open, unsaved
python3 scripts/describe.py img.png --out-dir out/describe          # structured report for text-only models
python3 scripts/probe.py   img.png --box 46 147 120 84 --grid 10 12  # read heatmap cell colours
python3 scripts/compare.py --reference img.png --render out/render.png --out-dir out/cmp --svg panels/*.svg
```

See [references/svg-contract.md](references/svg-contract.md) for the SVG contract and [SKILL.md](SKILL.md) for the agent workflow.

---

## Scope

* **Good fit**: workflow figures, mechanism schematics, flowcharts, method overviews, multi-panel figures with illustrative heatmaps, scatter and bar charts.
* **Kept as pixels**: micrographs, SEM images and measured heatmaps are embedded as images rather than redrawn, so no data is invented; their annotations are still editable vectors.
* **Approximations**: fonts depend on what is installed; complex illustrations are simplified; gradients span the object's bounds. Check the result against the original before use.
* **Platform**: macOS + Illustrator only for now; any agent that can run local commands.

---

## Roadmap

* **Taionis image-PPT**: the same approach for editable native PowerPoint / WPS slides, coming soon.
* More figkit components: network graphs, Venn diagrams, timelines, cell and organ icon sets.

---

## About Taionis

* **Origin:** explore the fundamental laws by which intelligence arises.
* **Evolution:** enable intelligence to keep learning, collaborating and evolving.
* **Civilization:** advance human knowledge and civilization through intelligent technology.

> *To build intelligence that expands the frontiers of human knowledge.*

Also from Taionis: [PaperMap · local literature knowledge map](https://github.com/RongpengGong/PaperMap).

---

## Acknowledgements

* The multi-cursor effect was inspired by [cell_su7](https://github.com/yrui-cmd/cell_su7). Taionis implements its own region scheduling, previews and recording on top of its existing SVG and Illustrator session model.
* The example image is the CellChat workflow figure (Jin, Plikus & Nie, *Nature Protocols*); copyright remains with its authors and publisher. It is used here only to demonstrate the redraw.
* Thanks to [Claude](https://claude.ai) (Anthropic) for help during development.

## License

[GNU AGPL-3.0](LICENSE).
