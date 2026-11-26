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
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(float(v))))) for v in rgb[:3])


def parse_hex(h: str):
    s = h.strip().lstrip('#')
    if len(s) == 3:
        s = ''.join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f'Invalid hex colour: {h}')
    try:
        return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)
    except ValueError as e:
        raise ValueError(f'Invalid hex colour: {h}') from e


def load(path: Path) -> np.ndarray:
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, 'white')
        bg.alpha_composite(im)
        im = bg
    return np.asarray(im.convert('RGB'), dtype=np.float32)


def dominant(px: np.ndarray, k: int):
    k = max(1, min(256, int(k)))
    im = Image.fromarray(px.astype(np.uint8))
    q = im.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette() or [0, 0, 0]
    counts = sorted(q.getcolors(maxcolors=max(256, k)) or [], reverse=True)
    total = sum(c for c, _ in counts)
    if not total:
        return []
    return [{'color': hexc(pal[i * 3:i * 3 + 3]), 'share': round(c / total, 3)} for c, i in counts]


def lines(px: np.ndarray, x0: int, y0: int, min_frac=0.5):
    g = px.mean(axis=2)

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

    hy = peaks((np.abs(np.diff(g, axis=0)) > 40).mean(axis=1), y0) if px.shape[0] >= 2 else []
    vx = peaks((np.abs(np.diff(g, axis=1)) > 40).mean(axis=0), x0) if px.shape[1] >= 2 else []
    return {'horizontal_y': hy, 'vertical_x': vx}


def blobs(px: np.ndarray, x0: int, y0: int, color, tol: float, min_area=4):
    mask = np.sqrt(((px - color) ** 2).sum(axis=2)) <= tol
    h, w = mask.shape
    seen = np.zeros_like(mask)
    found = []
    for sy, sx in zip(*np.nonzero(mask)):
        sy, sx = int(sy), int(sx)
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
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            found.append({
                'bbox': [int(x0 + min_x), int(y0 + min_y), int(max_x - min_x + 1), int(max_y - min_y + 1)],
                'center': [round(x0 + sum(xs) / len(xs), 1), round(y0 + sum(ys) / len(ys), 1)],
                'area': int(len(pts)),
            })
    found.sort(key=lambda b: -b['area'])
    return found[:200]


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

    try:
        img = load(a.image)
        H, W = img.shape[:2]
        res = {'ok': True, 'image_px': [W, H]}
        if a.at:
            x = max(0, min(W - 1, int(round(a.at[0]))))
            y = max(0, min(H - 1, int(round(a.at[1]))))
            patch = img[max(0, y - 1):min(H, y + 2), max(0, x - 1):min(W, x + 2)].reshape(-1, 3)
            res['at'] = {'xy': [x, y], 'color': hexc(np.median(patch, axis=0))}
        if a.box:
            x, y, w, h = (int(round(v)) for v in a.box)
            x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
            if x1 <= x0 or y1 <= y0:
                raise ValueError(f'Box {[x, y, w, h]} does not overlap image {W}x{H}')
            px = img[y0:y1, x0:x1]
            bh, bw = px.shape[:2]
            res['box'] = [x0, y0, bw, bh]
            if a.colors:
                res['dominant'] = dominant(px, a.colors)
            if a.grid:
                R, C = a.grid
                if R <= 0 or C <= 0:
                    raise ValueError('--grid ROWS COLS must be positive integers')
                ch, cw = bh / R, bw / C
                cells = []
                for i in range(R):
                    row = []
                    cy0 = min(bh - 1, max(0, int(i * ch + ch * 0.25)))
                    cy1 = min(bh, max(cy0 + 1, int((i + 1) * ch - ch * 0.25)))
                    for j in range(C):
                        cx0 = min(bw - 1, max(0, int(j * cw + cw * 0.25)))
                        cx1 = min(bw, max(cx0 + 1, int((j + 1) * cw - cw * 0.25)))
                        cell = px[cy0:cy1, cx0:cx1].reshape(-1, 3)
                        row.append(hexc(np.median(cell, axis=0)))
                    cells.append(row)
                res['grid'] = {'rows': R, 'cols': C, 'cell_px': [round(cw, 2), round(ch, 2)], 'colors': cells}
            if a.lines:
                res['lines'] = lines(px, x0, y0)
            if a.find:
                res['blobs'] = blobs(px, x0, y0, parse_hex(a.find), a.tol)
            if a.crop:
                zoom = max(1, int(a.zoom))
                a.crop.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(px.astype(np.uint8)).resize((bw * zoom, bh * zoom), Image.LANCZOS).save(a.crop)
                res['crop'] = str(a.crop)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == '__main__':
    sys.exit(main())
