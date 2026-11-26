#!/usr/bin/env python3
"""Taionis (太元) image-AI — turn an image into a structured report a text-only model can draw from.

For agents whose model cannot view images (or to double-check one that can):
  * text: every label found by local macOS Vision OCR (no network), with box, estimated
    font size, baseline, colour and orientation (horizontal / rotated -90 / rotated 90)
  * palette: dominant colours and their share
  * shapes: filled rectangles, discs, horizontal / vertical lines and other blobs, by colour,
    found by colour segmentation (glyph pixels inside text boxes are ignored)
  * dense regions: clusters of small rectangles (heatmaps, matrices) with an estimated cell
    size, ready for `probe.py --grid`

Writes <out>/report.json, <out>/report.md (compact, for the model) and <out>/overlay.png.

  describe.py IMAGE --out-dir DIR [--colors 20] [--no-ocr] [--max-items 120]

Requires Pillow, numpy, scipy. OCR needs macOS with Xcode Command Line Tools (swiftc);
without them the report is produced without text and says so.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
OCR_SRC = HERE / 'ocr.swift'
OCR_BIN = HERE / '.bin' / 'ocr'


def hexc(rgb) -> str:
    return '#%02x%02x%02x' % tuple(int(round(v)) for v in rgb[:3])


def load(path: Path) -> Image.Image:
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, 'white')
        bg.alpha_composite(im)
        im = bg
    return im.convert('RGB')


# ------------------------------------------------------------------ OCR
def ocr_command():
    if OCR_BIN.is_file() and OCR_BIN.stat().st_mtime >= OCR_SRC.stat().st_mtime:
        return [str(OCR_BIN)], None
    if sys.platform != 'darwin':
        return None, 'OCR uses macOS Vision and is only available on macOS'
    if shutil.which('swiftc'):
        OCR_BIN.parent.mkdir(exist_ok=True)
        r = subprocess.run(['swiftc', '-O', str(OCR_SRC), '-o', str(OCR_BIN)], capture_output=True, text=True)
        if r.returncode == 0:
            return [str(OCR_BIN)], None
        return None, 'Compiling the OCR helper failed: ' + r.stderr.strip()[:300]
    if shutil.which('swift'):
        return ['swift', str(OCR_SRC)], None
    return None, 'No Swift toolchain: run `xcode-select --install` to enable local OCR'


def run_ocr(img: Image.Image, work: Path):
    cmd, problem = ocr_command()
    if not cmd:
        return [], problem
    W, H = img.size
    up = max(1.0, 1800 / max(W, H))
    big = img.resize((round(W * up), round(H * up)), Image.LANCZOS) if up > 1 else img
    src = work / '.ocr_input.png'
    big.save(src)
    found = []
    for rot in (0, 90, 270):
        r = subprocess.run(cmd + [str(src), str(rot)], capture_output=True, text=True, timeout=300)
        if r.returncode:
            return found, 'OCR failed: ' + r.stderr.strip()[:300]
        for o in json.loads(r.stdout or '[]'):
            bx, by, bw, bh = (v / up for v in o['box'])
            if rot == 0:
                box, orient = [bx, by, bw, bh], 'horizontal'
            elif rot == 90:   # image turned counter-clockwise: text read bottom-to-top in the original
                box, orient = [W - by - bh, bx, bh, bw], 'rotate(-90)'
            else:             # turned clockwise: text read top-to-bottom in the original
                box, orient = [by, H - bx - bw, bh, bw], 'rotate(90)'
            found.append({'text': o['text'].strip(), 'confidence': round(o['confidence'], 2),
                          'box': [round(v, 1) for v in box], 'orientation': orient, 'pass': rot})
    src.unlink(missing_ok=True)
    return dedupe(found), None


def iou(a, b):
    ax0, ay0, aw, ah = a
    bx0, by0, bw, bh = b
    ix = max(0, min(ax0 + aw, bx0 + bw) - max(ax0, bx0))
    iy = max(0, min(ay0 + ah, by0 + bh) - max(ay0, by0))
    inter = ix * iy
    return inter / max(1e-6, aw * ah + bw * bh - inter)


def dedupe(items):
    out = []
    # horizontal pass first for wide boxes; rotated passes win for tall boxes
    def rank(t):
        tall = t['box'][3] > t['box'][2] * 1.3
        return (0 if (t['pass'] != 0) == tall else 1, -t['confidence'])
    for t in sorted(items, key=rank):
        if not t['text']:
            continue
        if t['pass'] != 0 and t['box'][3] <= t['box'][2] * 1.3:
            continue  # a rotated pass reading horizontal text sideways: noise
        if any(iou(t['box'], o['box']) > 0.3 for o in out):
            continue
        out.append(t)
    return out


def annotate_text(img_arr: np.ndarray, texts):
    H, W = img_arr.shape[:2]
    for t in texts:
        x, y, w, h = t['box']
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(W, int(np.ceil(x + w))), min(H, int(np.ceil(y + h)))
        patch = img_arr[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        if len(patch) == 0:
            continue
        bg = np.median(patch, axis=0)
        d = np.sqrt(((patch - bg) ** 2).sum(axis=1))
        ink = patch[(d >= np.percentile(d, 90)) & (d > 40)]  # core glyph pixels, not anti-aliased edges
        t['color'] = hexc(np.median(ink, axis=0)) if len(ink) else '#000000'
        t['background'] = hexc(bg)
        line_h = h if t['orientation'] == 'horizontal' else w
        t['font_size_est'] = round(line_h / 0.95, 1)  # Vision boxes hug the glyphs
        if t['orientation'] == 'horizontal':
            t['anchor_start'] = [round(x, 1), round(y + h * 0.8, 1)]   # x, baseline y
            t['center'] = [round(x + w / 2, 1), round(y + h * 0.8, 1)]
        elif t['orientation'] == 'rotate(-90)':
            t['center'] = [round(x + w * 0.8, 1), round(y + h / 2, 1)]  # baseline is the right side
        else:
            t['center'] = [round(x + w * 0.2, 1), round(y + h / 2, 1)]
        t.pop('pass', None)


# ------------------------------------------------------------------ shapes
def segment(img: Image.Image, k: int, text_boxes, max_items: int):
    W, H = img.size
    q = img.quantize(colors=k, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    idx = np.asarray(q)
    pal = np.array(q.getpalette()[:k * 3], dtype=np.float32).reshape(-1, 3)
    counts = np.bincount(idx.ravel(), minlength=k)
    bg = int(counts.argmax())
    palette = [{'color': hexc(pal[i]), 'share': round(counts[i] / idx.size, 4)}
               for i in np.argsort(-counts) if counts[i] / idx.size > 0.002]
    glyph = np.zeros((H, W), bool)
    for t in text_boxes:
        x, y, w, h = t['box']
        glyph[max(0, int(y - 1)):int(y + h + 1), max(0, int(x - 1)):int(x + w + 1)] = True
    shapes = []
    for c in range(k):
        if c == bg or counts[c] == 0:
            continue
        lightness = pal[c].mean()
        if lightness > 245 and np.ptp(pal[c]) < 10:
            continue  # near-white
        mask = (idx == c) & ~glyph
        lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
        if n == 0:
            continue
        for sl_i, sl in enumerate(ndimage.find_objects(lab), 1):
            if sl is None:
                continue
            ys, xs = sl
            h, w = ys.stop - ys.start, xs.stop - xs.start
            area = int((lab[sl] == sl_i).sum())
            if area < 8:
                continue
            fill = area / (w * h)
            if h <= 3 and w >= 12:
                kind = 'hline'
            elif w <= 3 and h >= 12:
                kind = 'vline'
            elif fill >= 0.88 and min(w, h) >= 3:
                kind = 'rect'
            elif 0.68 <= fill < 0.88 and 0.75 <= w / h <= 1.33:
                kind = 'disc'
            elif fill < 0.25 and max(w, h) >= 20:
                kind = 'outline'   # frame, ring, curve or stroke drawn in this colour
            else:
                kind = 'shape'
            shapes.append({'kind': kind, 'color': hexc(pal[c]), 'box': [int(xs.start), int(ys.start), w, h],
                           'area': area, 'fill': round(fill, 2)})
    shapes.sort(key=lambda s: -s['area'])
    return palette, shapes


def dense_regions(shapes, W, H):
    """Clusters of small rects (heatmap cells) — merged by bounding-box adjacency."""
    small = [s for s in shapes if s['kind'] == 'rect' and 4 <= s['box'][2] <= 40 and 4 <= s['box'][3] <= 40]
    if len(small) < 6:
        return []
    occ = np.zeros((H, W), bool)
    for s in small:
        x, y, w, h = s['box']
        occ[max(0, y - 1):y + h + 1, max(0, x - 1):x + w + 1] = True
    lab, n = ndimage.label(occ)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        members = [s for s in small if lab[s['box'][1] + s['box'][3] // 2, s['box'][0] + s['box'][2] // 2] == i]
        if len(members) < 6:
            continue
        cw = int(np.median([min(m['box'][2], 40) for m in members if m['box'][2] <= np.percentile([q['box'][2] for q in members], 40) + 1]))
        ch = int(np.median([min(m['box'][3], 40) for m in members if m['box'][3] <= np.percentile([q['box'][3] for q in members], 40) + 1]))
        bw, bh = xs.stop - xs.start - 2, ys.stop - ys.start - 2
        out.append({'box': [xs.start + 1, ys.start + 1, bw, bh], 'cells': len(members),
                    'cell_size_est': [cw, ch], 'grid_est': [max(1, round(bh / max(ch, 1))), max(1, round(bw / max(cw, 1)))],
                    'probe': f'probe.py IMAGE --box {xs.start + 1} {ys.start + 1} {bw} {bh} '
                             f'--grid {max(1, round(bh / max(ch, 1)))} {max(1, round(bw / max(cw, 1)))}'})
    out.sort(key=lambda r: -r['box'][2] * r['box'][3])
    return out


# ------------------------------------------------------------------ report
def markdown(rep, max_items):
    W, H = rep['image_px']
    L = [f'# Image report: {rep["image"]}', '',
         f'Canvas: {W} x {H} px → use `--view-box 0 0 {W} {H}`. Coordinates are pixels, origin top-left, y down.', '']
    if rep.get('ocr_note'):
        L += [f'> OCR: {rep["ocr_note"]}', '']
    L += ['## Palette (share of pixels)', ', '.join(f'{p["color"]} {p["share"]:.1%}' for p in rep['palette'][:16]), '',
          '## Text (top to bottom)',
          '| text | orientation | box x,y,w,h | baseline/centre | size≈ | colour | conf |', '|---|---|---|---|---|---|---|']
    for t in sorted(rep['text'], key=lambda t: (round(t['box'][1] / 6), t['box'][0])):
        anchor = t.get('anchor_start') or t['center']
        L.append(f'| {t["text"].replace("|", "/")} | {t["orientation"]} | {",".join(str(round(v)) for v in t["box"])} | '
                 f'{anchor[0]:.0f},{anchor[1]:.0f} | {t["font_size_est"]} | {t["color"]} | {t["confidence"]} |')
    if rep['dense_regions']:
        L += ['', '## Dense regions (heatmaps / matrices) — read exact cell colours with probe', '']
        for r in rep['dense_regions'][:12]:
            L.append(f'- box {r["box"]}, ~{r["cells"]} cells, cell≈{r["cell_size_est"]}, grid≈{r["grid_est"]}: `{r["probe"]}`')
    groups = [('Lines (frames, axes, rules)', ('hline', 'vline')), ('Filled rectangles', ('rect',)),
              ('Discs (dots, nodes, bubbles)', ('disc',)), ('Outlines / strokes', ('outline',)), ('Other shapes', ('shape',))]
    for title, kinds in groups:
        items = [s for s in rep['shapes'] if s['kind'] in kinds][:max_items]
        if not items:
            continue
        L += ['', f'## {title} ({len(items)} largest)', '| kind | colour | x,y,w,h | fill |', '|---|---|---|---|']
        for s in sorted(items, key=lambda s: (s['box'][1], s['box'][0])):
            L.append(f'| {s["kind"]} | {s["color"]} | {",".join(map(str, s["box"]))} | {s["fill"]} |')
    L += ['', 'Notes: shapes come from colour segmentation — anti-aliased curves split into several blobs, and '
              'same-coloured neighbours merge. Treat boxes as measurements to build on, not as finished geometry. '
              'Use `probe.py --box ... --crop` / `--lines` / `--find` to inspect any region more closely.']
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('image', type=Path)
    ap.add_argument('--out-dir', type=Path, required=True)
    ap.add_argument('--colors', type=int, default=20)
    ap.add_argument('--no-ocr', action='store_true')
    ap.add_argument('--max-items', type=int, default=120)
    a = ap.parse_args()
    out = a.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    img = load(a.image)
    W, H = img.size
    arr = np.asarray(img)
    texts, note = ([], 'skipped (--no-ocr)') if a.no_ocr else run_ocr(img, out)
    annotate_text(arr, texts)
    palette, shapes = segment(img, a.colors, texts, a.max_items)
    rep = {'ok': True, 'image': str(a.image.resolve()), 'image_px': [W, H], 'ocr_note': note,
           'text': texts, 'palette': palette, 'dense_regions': dense_regions(shapes, W, H), 'shapes': shapes}
    (out / 'report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'report.md').write_text(markdown(rep, a.max_items), encoding='utf-8')
    ov = img.copy()
    d = ImageDraw.Draw(ov)
    for s in shapes[:a.max_items * 3]:
        x, y, w, h = s['box']
        d.rectangle([x, y, x + w, y + h], outline=(0, 160, 255) if s['kind'] != 'rect' else (0, 200, 90))
    for t in texts:
        x, y, w, h = t['box']
        d.rectangle([x, y, x + w, y + h], outline=(230, 0, 60), width=2)
    ov.save(out / 'overlay.png')
    print(json.dumps({'ok': True, 'report_md': str(out / 'report.md'), 'report_json': str(out / 'report.json'),
                      'overlay': str(out / 'overlay.png'), 'texts': len(texts), 'shapes': len(shapes),
                      'dense_regions': len(rep['dense_regions']), 'ocr_note': note}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
