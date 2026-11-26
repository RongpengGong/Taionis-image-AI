#!/usr/bin/env python3
"""Taionis (太元) image-AI — measure the reference image instead of guessing.

All coordinates are image pixels (the session viewBox normally equals them).

  probe.py IMG --at X Y                       colour at a point (3x3 median)
  probe.py IMG --box X Y W H --colors 6       dominant colours in a region, with share
  probe.py IMG --box X Y W H --grid R C       median colour of each cell (read heatmaps exactly)
  probe.py IMG --box X Y W H --lines          strong horizontal / vertical lines (frames, axes, grid lines)
  probe.py IMG --box X Y W H --find "#e5383b" [--tol 40]
                                              blobs of that colour: bbox, centre, area (dots, bars, boxes)
  probe.py IMG --box X Y W H --crop out.png [--zoom 3]
                                              upscaled crop for reading small text
Requires Pillow and numpy.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def hexc(rgb) -> str:
    return '#%02x%02x%02x' % tuple(int(round(v)) for v in rgb[:3])


def parse_hex(h: str):
    h = h.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def load(path: Path) -> np.ndarray:
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, 'white')
        bg.alpha_composite(im)
        im = bg
    return np.asarray(im.convert('RGB'), dtype=np.float32)


def dominant(px: np.ndarray, k: int):
    im = Image.fromarray(px.astype(np.uint8))
    q = im.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:k * 3]
    counts = sorted(q.getcolors(), reverse=True)
    total = sum(c for c, _ in counts)
    return [{'color': hexc(pal[i * 3:i * 3 + 3]), 'share': round(c / total, 3)} for c, i in counts]


def lines(px: np.ndarray, x0: int, y0: int, min_frac=0.5):
    g = px.mean(axis=2)
    gy = np.abs(np.diff(g, axis=0)) > 40
    gx = np.abs(np.diff(g, axis=1)) > 40
    rows = gy.mean(axis=1)
    cols = gx.mean(axis=0)

    def peaks(v, off):
        out, i = [], 0
        while i < len(v):
            if v[i] >= min_frac:
                j = i
                while j + 1 < len(v) and v[j + 1] >= min_frac:
                    j += 1
                out.append({'pos': round(off + (i + j) / 2 + 0.5, 1), 'coverage': round(float(v[i:j + 1].max()), 2)})
                i = j + 1
            else:
                i += 1
        return out

    return {'horizontal_y': peaks(rows, y0), 'vertical_x': peaks(cols, x0)}


def blobs(px: np.ndarray, x0: int, y0: int, color, tol: float, min_area=4):
    mask = np.sqrt(((px - color) ** 2).sum(axis=2)) <= tol
    h, w = mask.shape
    seen = np.zeros_like(mask)
    found = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        stack = [(sy, sx)]
        seen[sy, sx] = True
        pts = []
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pts) >= min_area:
            ys = [p[0] for p in pts]
            xs = [p[1] for p in pts]
            found.append({'bbox': [x0 + min(xs), y0 + min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1],
                          'center': [round(x0 + sum(xs) / len(xs), 1), round(y0 + sum(ys) / len(ys), 1)],
                          'area': len(pts)})
        if len(found) > 200:
            break
    found.sort(key=lambda b: -b['area'])
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('image', type=Path)
    ap.add_argument('--at', type=float, nargs=2)
    ap.add_argument('--box', type=float, nargs=4, metavar=('X', 'Y', 'W', 'H'))
    ap.add_argument('--colors', type=int)
    ap.add_argument('--grid', type=int, nargs=2, metavar=('ROWS', 'COLS'))
    ap.add_argument('--lines', action='store_true')
    ap.add_argument('--find')
    ap.add_argument('--tol', type=float, default=40)
    ap.add_argument('--crop', type=Path)
    ap.add_argument('--zoom', type=int, default=3)
    a = ap.parse_args()

    img = load(a.image)
    H, W = img.shape[:2]
    res = {'ok': True, 'image_px': [W, H]}
    if a.at:
        x, y = int(a.at[0]), int(a.at[1])
        patch = img[max(0, y - 1):y + 2, max(0, x - 1):x + 2].reshape(-1, 3)
        res['at'] = {'xy': [x, y], 'color': hexc(np.median(patch, axis=0))}
    if a.box:
        x, y, w, h = (int(round(v)) for v in a.box)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        px = img[y0:y1, x0:x1]
        res['box'] = [x0, y0, x1 - x0, y1 - y0]
        if a.colors:
            res['dominant'] = dominant(px, a.colors)
        if a.grid:
            R, C = a.grid
            ch, cw = (y1 - y0) / R, (x1 - x0) / C
            cells = []
            for i in range(R):
                row = []
                for j in range(C):
                    cy0, cy1 = int(i * ch + ch * 0.25), int((i + 1) * ch - ch * 0.25)
                    cx0, cx1 = int(j * cw + cw * 0.25), int((j + 1) * cw - cw * 0.25)
                    cell = px[cy0:max(cy1, cy0 + 1), cx0:max(cx1, cx0 + 1)].reshape(-1, 3)
                    row.append(hexc(np.median(cell, axis=0)))
                cells.append(row)
            res['grid'] = {'rows': R, 'cols': C, 'cell_px': [round(cw, 2), round(ch, 2)], 'colors': cells}
        if a.lines:
            res['lines'] = lines(px, x0, y0)
        if a.find:
            res['blobs'] = blobs(px, x0, y0, parse_hex(a.find), a.tol)
        if a.crop:
            a.crop.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(px.astype(np.uint8)).resize(((x1 - x0) * a.zoom, (y1 - y0) * a.zoom),
                                                        Image.LANCZOS).save(a.crop)
            res['crop'] = str(a.crop)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
