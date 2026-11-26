#!/usr/bin/env python3
"""Taionis (太元) image-AI — compare the reference image with an Illustrator export.

Scores each region (one per SVG fragment, or a grid) by colour and edge
differences and writes:
  compare.json       regions ranked worst-first, with boxes in viewBox units
  side_by_side.png   reference | render
  diff_overlay.png   reference in grey with differences painted red
  regions/NN_<name>.png  reference | render crops of the worst regions

Usage:
  compare.py --reference ref.png --render export.png --out-dir cmp [--svg frag1.svg frag2.svg ...] [--grid 4x4] [--top 6]
Requires Pillow and numpy. Does not talk to Illustrator.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svg_to_atoms import SvgError, convert  # noqa: E402


def load(path: Path, size=None) -> Image.Image:
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, 'white')
        bg.alpha_composite(im)
        im = bg
    im = im.convert('RGB')
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return im


def edges(gray: np.ndarray) -> np.ndarray:
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    if gray.shape[1] >= 3:
        gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    if gray.shape[0] >= 3:
        gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    return np.hypot(gx, gy)


def atom_bbox(atoms):
    xs, ys = [], []
    for a in atoms:
        if a['kind'] == 'path':
            for sp in a['subpaths']:
                for pt in sp['points']:
                    for p in pt:
                        xs.append(p[0])
                        ys.append(p[1])
        elif a['kind'] == 'text':
            size = max((r['size'] for r in a['runs']), default=12.0)
            width = sum(len(r['text']) * r['size'] * 0.55 for r in a['runs'])
            x, y = a['anchor']
            x0 = x - width / 2 if a['align'] == 'middle' else (x - width if a['align'] == 'end' else x)
            if abs(a.get('rotation', 0)) > 45:
                xs += [x - size, x + size * 0.3]
                ys += [y - width, y + width]
            else:
                xs += [x0, x0 + width]
                ys += [y - size, y + size * 0.3]
        elif a['kind'] == 'image':
            x, y, w, h = a['box']
            xs += [x, x + w]
            ys += [y, y + h]
    if not xs:
        return None
    return [min(xs), min(ys), max(xs), max(ys)]


def regions_from_svgs(svgs, W: int, H: int):
    out = []
    view_box = None
    for p in svgs:
        conv = convert(Path(p), 1.0)
        view_box = view_box or conv['view_box']
        box = atom_bbox(conv['atoms'])
        if box:
            vb = conv['view_box']
            sx, sy = W / vb[2], H / vb[3]
            out.append({
                'name': Path(p).stem,
                'box_vb': [round(v, 1) for v in box],
                'box_px': [int(round(box[0] * sx)), int(round(box[1] * sy)),
                           int(round(box[2] * sx)), int(round(box[3] * sy))],
            })
    return out, view_box


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--reference', type=Path, required=True)
    ap.add_argument('--render', type=Path, required=True)
    ap.add_argument('--out-dir', type=Path, required=True)
    ap.add_argument('--svg', nargs='*', default=[], help='fragments: one region per fragment')
    ap.add_argument('--grid', default='4x4', help='rows x cols when no --svg is given')
    ap.add_argument('--top', type=int, default=6)
    a = ap.parse_args()

    try:
        ref = load(a.reference)
        W, H = ref.size
        ren = load(a.render, ref.size)
        out = a.out_dir
        (out / 'regions').mkdir(parents=True, exist_ok=True)

        r = np.asarray(ref.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255
        s = np.asarray(ren.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255
        colour = np.abs(r - s).mean(axis=2)
        er, es = edges(r.mean(axis=2)), edges(s.mean(axis=2))
        edge = np.abs(np.clip(er, 0, 0.5) - np.clip(es, 0, 0.5)) * 2
        diff = 0.6 * colour + 0.4 * edge

        if a.svg:
            regions, vb = regions_from_svgs(a.svg, W, H)
        else:
            parts = a.grid.lower().split('x')
            if len(parts) != 2:
                raise ValueError(f'Invalid --grid {a.grid!r}; expected ROWSxCOLS like 4x4')
            rows, cols = int(parts[0]), int(parts[1])
            if rows < 1 or cols < 1:
                raise ValueError('--grid dimensions must be >= 1')
            regions, vb = [], [0, 0, W, H]
            for i in range(rows):
                for j in range(cols):
                    box = [j * W // cols, i * H // rows, (j + 1) * W // cols, (i + 1) * H // rows]
                    regions.append({'name': f'r{i + 1}c{j + 1}', 'box_vb': box, 'box_px': box})

        for reg in regions:
            x0, y0, x1, y1 = reg['box_px']
            x0 = max(0, min(W - 1, x0))
            y0 = max(0, min(H - 1, y0))
            x1 = max(x0 + 1, min(W, x1))
            y1 = max(y0 + 1, min(H, y1))
            reg['box_px'] = [x0, y0, x1, y1]
            cell = diff[y0:y1, x0:x1]
            reg['score'] = round(float(cell.mean()), 4)
            reg['colour_diff'] = round(float(colour[y0:y1, x0:x1].mean()), 4)
            reg['edge_diff'] = round(float(edge[y0:y1, x0:x1].mean()), 4)
            reg['hot_fraction'] = round(float((cell > 0.15).mean()), 4)
            ys, xs = np.nonzero(cell > 0.25)
            if len(xs) > 20:
                reg['hot_box_px'] = [int(xs.min() + x0), int(ys.min() + y0), int(xs.max() + x0), int(ys.max() + y0)]
        regions.sort(key=lambda g: -g['score'])

        side = Image.new('RGB', (W * 2 + 10, H), 'white')
        side.paste(ref, (0, 0))
        side.paste(ren, (W + 10, 0))
        side.save(out / 'side_by_side.png')
        grey = np.asarray(ref.convert('L').convert('RGB'), dtype=np.float32) * 0.45 + 140
        heat = np.clip(diff * 3, 0, 1)[..., None]
        overlay = grey * (1 - heat) + np.array([230, 30, 40], dtype=np.float32) * heat
        Image.fromarray(np.clip(overlay, 0, 255).astype(np.uint8)).save(out / 'diff_overlay.png')

        top_n = max(0, a.top)
        for k, reg in enumerate(regions[:top_n], 1):
            x0, y0, x1, y1 = reg['box_px']
            cr, cs = ref.crop((x0, y0, x1, y1)), ren.crop((x0, y0, x1, y1))
            f = max(1, min(3, 600 // max(1, x1 - x0)))
            cr = cr.resize((cr.width * f, cr.height * f), Image.LANCZOS)
            cs = cs.resize((cs.width * f, cs.height * f), Image.LANCZOS)
            pair = Image.new('RGB', (cr.width * 2 + 8, cr.height), 'white')
            pair.paste(cr, (0, 0))
            pair.paste(cs, (cr.width + 8, 0))
            reg['crop'] = str(out / 'regions' / f'{k:02d}_{reg["name"]}.png')
            pair.save(reg['crop'])

        overall = round(float(diff.mean()), 4)
        report = {'ok': True, 'overall_score': overall, 'reference_px': [W, H], 'view_box': vb,
                  'note': 'score: 0 = identical; >0.08 usually means misplaced or missing objects. '
                          'Open the crops of the worst regions and fix those fragments with `ai_session.py update`.',
                  'regions': regions, 'side_by_side': str(out / 'side_by_side.png'),
                  'diff_overlay': str(out / 'diff_overlay.png')}
        (out / 'compare.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('ok', 'overall_score', 'side_by_side', 'diff_overlay')} |
                         {'worst': [{k: g.get(k) for k in ('name', 'score', 'box_vb', 'crop')} for g in regions[:top_n]]},
                         ensure_ascii=False, indent=2))
        return 0
    except (SvgError, ValueError, OSError) as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == '__main__':
    sys.exit(main())
