# Multi-cursor drawing in Illustrator · 多光标绘图

## 直接运行

在项目目录运行下面的第一条命令。太元会新建 Illustrator 文档，使用 12 个虚拟光标在约 54 秒内描出细胞，再让其中两个光标把细胞核从紫色改成蓝色。第二条命令会另开一个文档，并将两段操作录制为同一段无声 MP4。

```sh
python3 examples/cursors/demo.py --output-root out --cursors 12
python3 examples/cursors/demo.py --output-root out --cursors 12 --record-window out/illustrator.mp4 --video-size 3840
```

可将 `12` 改成 1–24 之间的整数。小图或修改两个对象时，最多只会出现相应数量的光标。一次只开一个光标时，改色也按顺序进行。多个光标共用一次本地绘图执行，名字只用于区分轨迹。选择 24 个时，显示帧率可能降低，物件密集处会暂时隐藏部分名字。演示用到事先准备好的 SVG，整个流程不自动保存 .ai 文件。按 ⌘S 可手动保存。

明确指定窗口录制时，太元会切到 Illustrator 前台。请把 Illustrator 窗口置于屏幕内，显示要录进视频的工具栏和停靠面板。录制会保留窗口中可见的标签页名称，请先检查内容。系统录屏权限与控制 Illustrator 的自动化权限分开设置。想只看画板或中途停止，可以参考下面的示例。

## Quick start

Run either command above from the project directory on macOS with Illustrator. Both use a prepared SVG and leave the drawing open and unsaved. The second explicitly records the entire Illustrator application window. Elapsed recording time includes setup and the final hold.

For your own SVG, use `draw` to submit the full drawing in one step. The example below leaves the original purple nucleus in place.

```sh
python3 scripts/ai_session.py draw --output-root out --svg examples/cursors/cell.svg \
  --cursors 12 --duration 54 --cursor-scale 1.32 --fps 10
```

When you plan to edit later, start a session. Use the actual `session_dir` returned by `start` in place of `out/taionis_1`.

```sh
S=scripts/ai_session.py
python3 "$S" start --output-root out --view-box 0 0 1200 1100
D=out/taionis_1
python3 "$S" append-svg --session "$D" --svg examples/cursors/cell.svg \
  --cursors 12 --duration 54 --cursor-scale 1.32 --fps 10
python3 "$S" update --session "$D" --svg examples/cursors/blue-nucleus.svg \
  --cursors 2 --duration 4.8 --cursor-scale 1.32 --fps 15
python3 "$S" finish --session "$D" --export-png "$D/final.png"
```

The result contains 600 native paths and 16 live text frames in 7 layers. The update replaces only `nucleus-body` and `nuclear-membrane` by their original IDs. The other 614 objects stay in place. `draw` automatically finishes its session, so use `start` and `append-svg` when more edits are planned.

## Controls

These options apply to `draw`, `append-svg` and `update`. Ordinary drawing preserves its chunked behaviour. Cursor playback runs the whole SVG in a single Illustrator call, so `--chunk`, `--delay-ms` and `--redraw-every` apply only to ordinary drawing.

| Option | Effect |
|---|---|
| `--cursors [N]` | Enable 1–24 virtual pointers. Defaults to 12 when enabled, capped by the number of submitted objects. |
| `--duration SEC` | 1–600 seconds for one SVG. Without a value, timing follows geometry and text length. Enables cursors. |
| `--cursor-mode trace` | Follow paths and type live text. The original cubic curves and text styles are committed after each temporary preview. |
| `--cursor-mode drag` | Use a drag rectangle for each object's extent. This deliberately shows separate rectangles. |
| `--cursor-scale N` | Scale pointers and names from 0.4 to 3, with 1 as the default. |
| `--no-cursor-labels` | Hide names and retain the coloured arrows. |
| `--fps N` | Target 2–60 fps, default 30. A busy Illustrator can skip preview frames while still committing every object. |
| `--record-window NEW.mp4` | Include the visible Illustrator window, toolbar, tabs and docked panels. Default long edge is 2560 pixels. |
| `--video NEW.mp4` | Export the artboard only, one PNG per frame, then encode H.264. Default long edge is 1440 pixels. |
| `--video-size PX` | Choose a long edge from 320 to 3840 pixels. Use even dimensions where possible. |
| `--keep-frames` | Preserve the PNG sequence after a successful `--video` export. |

A large enough grey pasteboard lets the pointers fly in from opposite sides. In close views, artboard movies and local edits they start inside the artboard. During playback a temporary top layer holds the moving pointers, labels and in-progress strokes. Illustrator clears the temporary selection before each redraw to avoid a bounding box around all the pointers. On completion or a controlled stop, the player removes the layer and restores the previous selection where possible.

## Recording

Either movie flag enables cursors. Choose one movie flag per command and supply a new MP4 filename. Both exporters use Swift with the macOS SDK and produce silent H.264. For window recording use macOS 13 or later with Screen Recording access enabled for the terminal or agent under System Settings → Privacy & Security. Explicit window capture brings Illustrator to the front to refresh docked panels. Only the matching Illustrator window is captured, including any visible tab names. Keep the target tab active. Separate floating panels are outside this recording. If the matching window cannot be identified, capture stops.

For a short artboard-only test, try the following. The offline render can take considerably longer than its playback time. Leave enough disk space for the PNG sequence. If encoding fails, the error message lists the frame directory.

```sh
python3 scripts/ai_session.py draw --output-root out --svg examples/smoke.svg \
  --cursors 4 --duration 5 --fps 12 --video out/artboard.mp4
```

## Stop and recover

From a second terminal, set `D` to the active session directory. The demo prints its session path on standard error.

```sh
D=out/taionis_1
python3 scripts/ai_session.py status --session "$D"
python3 scripts/ai_session.py stop --session "$D"
```

Ctrl+C during cursor playback also requests a clean stop. Wait for the drawing process to report the number of confirmed objects. The document remains open. To complete an interrupted append, use `update` in the same active session with the identical SVG before making any other changes. Taionis checks the file digest to recover stacking order even when cursors finished out of order.

```sh
python3 scripts/ai_session.py update --session "$D" --svg examples/cursors/cell.svg --cursors 12
```

The completion report includes the peak pointer count, rendered frames and elapsed playback time. A nonempty `skippedTyping` lists labels whose temporary typing previews were skipped. Their final text still goes through the native text renderer. If recording fails after drawing, inspect `status` before retrying. Completed objects are already in the document.
