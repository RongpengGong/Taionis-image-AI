"""Taionis (太元) figkit — helpers for authoring SVG fragments of scientific figures.

Every helper appends plain, contract-compliant SVG (see references/svg-contract.md)
with a unique id, so the result stays fully editable in Illustrator.

    from figkit import Fragment, header, tube
    f = Fragment('panel-a', layer='Panel A', size=(798, 760))
    f.rect(10, 10, 100, 40, fill='#a9dbf3')
    f.text(60, 35, 'Input', size=12, anchor='middle')
    f.heat(20, 60, cols=8, rows=5, cw=10, ch=8, colors=lambda r, c: '#e5383b' if r == c else None)
    f.write(1, out_dir)                       # -> out_dir/01_panel-a.svg

Coordinates are in the reference image's pixels (the session viewBox).
"""
from __future__ import annotations

import math
from pathlib import Path

__all__ = ['Fragment', 'Frag', 'header', 'gray_title', 'tube', 'esc', 'esc_attr', 'PALETTE']

PALETTE = {
    'red': '#e5383b', 'blue': '#3a7dc2', 'green': '#4caf50', 'purple': '#9b59b6', 'orange': '#f39c12',
    'pink': '#f28cc4', 'teal': '#22b5b0', 'salmon': '#f07c7c', 'grey': '#8c8c8c',
}


def esc(s: str) -> str:
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def esc_attr(s: str) -> str:
    return esc(s).replace('"', '&quot;').replace("'", '&apos;')


def _n(v: float) -> str:
    return f'{v:.2f}'.rstrip('0').rstrip('.') if isinstance(v, float) else str(v)


class Fragment:
    """One SVG fragment = one `append-svg` call; usually one panel of the figure."""

    def __init__(self, name: str, layer: str | None = None, size=(800, 600), font='Arial'):
        self.name, self.layer, self.items, self.n = name, layer, [], 0
        self.W, self.H = size
        self.font = font
        self.defs = []

    # ------------------------------------------------------------ basics
    def uid(self, kind: str) -> str:
        self.n += 1
        return f'{self.name}-{kind}{self.n}'

    def add(self, s: str):
        self.items.append(s)

    @staticmethod
    def _paint(fill, stroke, sw, op, extra=''):
        s = f' fill="{esc_attr(fill)}"'
        if stroke:
            s += f' stroke="{esc_attr(stroke)}" stroke-width="{_n(sw)}"'
        if op is not None:
            s += f' opacity="{op}"'
        return s + extra

    def rect(self, x, y, w, h, fill='none', stroke=None, sw=1, rx=0, op=None, id=None):
        r = f' rx="{_n(rx)}"' if rx else ''
        oid = esc_attr(id or self.uid("r"))
        self.add(f'<rect id="{oid}" x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}"{r}'
                 f'{self._paint(fill, stroke, sw, op)}/>')

    def circle(self, cx, cy, r, fill='none', stroke=None, sw=1, op=None, id=None):
        oid = esc_attr(id or self.uid("c"))
        self.add(f'<circle id="{oid}" cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}"'
                 f'{self._paint(fill, stroke, sw, op)}/>')

    def ellipse(self, cx, cy, rx, ry, fill='none', stroke=None, sw=1, rot=0, op=None, id=None):
        t = f' transform="rotate({rot} {cx} {cy})"' if rot else ''
        oid = esc_attr(id or self.uid("e"))
        self.add(f'<ellipse id="{oid}" cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}"'
                 f'{self._paint(fill, stroke, sw, op, t)}/>')

    def path(self, d, fill='none', stroke=None, sw=1, op=None, cap=None, join=None, dash=None,
             evenodd=False, id=None, extra=''):
        e = extra
        if cap:
            e += f' stroke-linecap="{esc_attr(cap)}"'
        if join:
            e += f' stroke-linejoin="{esc_attr(join)}"'
        if dash:
            e += f' stroke-dasharray="{esc_attr(dash)}"'
        if evenodd:
            e += ' fill-rule="evenodd"'
        oid = esc_attr(id or self.uid("p"))
        self.add(f'<path id="{oid}" d="{d}"{self._paint(fill, stroke, sw, op, e)}/>')

    def polygon(self, pts, fill='#000', stroke=None, sw=1, op=None, id=None):
        p = ' '.join(f'{x:.2f},{y:.2f}' for x, y in pts)
        oid = esc_attr(id or self.uid("g"))
        self.add(f'<polygon id="{oid}" points="{p}"{self._paint(fill, stroke, sw, op)}/>')

    def line(self, x1, y1, x2, y2, stroke='#000', sw=1, dash=None, cap=None, id=None):
        e = (f' stroke-dasharray="{esc_attr(dash)}"' if dash else '') + (f' stroke-linecap="{esc_attr(cap)}"' if cap else '')
        oid = esc_attr(id or self.uid("l"))
        self.add(f'<line id="{oid}" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                 f'stroke="{esc_attr(stroke)}" stroke-width="{_n(sw)}"{e}/>')

    def image(self, x, y, w, h, href, op=None, id=None):
        """Embed a local raster file (microscopy, SEM, measured heatmap)."""
        o = f' opacity="{op}"' if op is not None else ''
        oid = esc_attr(id or self.uid("img"))
        self.add(f'<image id="{oid}" x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                 f'href="{esc_attr(href)}"{o}/>')

    # ------------------------------------------------------------ text
    def text(self, x, y, s, size=7, fill='#222', anchor='start', weight='normal', italic=False, rot=0,
             family=None, id=None):
        """Baseline-anchored point text. rot in SVG degrees (clockwise), around (x, y)."""
        it = ' font-style="italic"' if italic else ''
        t = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ''
        oid = esc_attr(id or self.uid("t"))
        self.add(f'<text id="{oid}" x="{x:.2f}" y="{y:.2f}" font-family="{esc_attr(family or self.font)}" '
                 f'font-size="{_n(size)}" font-weight="{esc_attr(weight)}"{it} text-anchor="{esc_attr(anchor)}" '
                 f'fill="{esc_attr(fill)}"{t}>{esc(s)}</text>')

    def rich(self, x, y, runs, size=7, anchor='start', fill='#222', rot=0, family=None, id=None):
        """runs: [(text, {fill, shift: 'sub'|'super'|number, size, italic, bold}), ...] — one text object."""
        parts = []
        for txt, o in runs:
            a = ''
            if 'fill' in o:
                a += f' fill="{esc_attr(o["fill"])}"'
            if 'shift' in o:
                a += f' baseline-shift="{esc_attr(o["shift"])}"'
            if 'size' in o:
                a += f' font-size="{_n(o["size"])}"'
            if o.get('italic'):
                a += ' font-style="italic"'
            if o.get('bold'):
                a += ' font-weight="bold"'
            parts.append(f'<tspan{a}>{esc(txt)}</tspan>')
        t = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ''
        oid = esc_attr(id or self.uid("t"))
        self.add(f'<text id="{oid}" x="{x:.2f}" y="{y:.2f}" font-family="{esc_attr(family or self.font)}" '
                 f'font-size="{_n(size)}" text-anchor="{esc_attr(anchor)}" fill="{esc_attr(fill)}"{t}>'
                 f'{"".join(parts)}</text>')

    # ------------------------------------------------------------ arrows
    def arrow(self, x1, y1, x2, y2, color='#000', sw=1, head=4, curve=None, id=None):
        """Shaft (line or quadratic through `curve`=(cx, cy)) plus a separate filled head at (x2, y2)."""
        if curve:
            cx, cy = curve
            self.path(f'M{x1:.2f},{y1:.2f} Q{cx:.2f},{cy:.2f} {x2:.2f},{y2:.2f}', stroke=color, sw=sw,
                      id=id and f'{id}-shaft')
            dx, dy = x2 - cx, y2 - cy
        else:
            self.line(x1, y1, x2, y2, color, sw, id=id and f'{id}-shaft')
            dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        tx, ty = x2 + ux * head * 0.6, y2 + uy * head * 0.6
        bx, by = tx - ux * head * 1.4, ty - uy * head * 1.4
        self.polygon([(tx, ty), (bx - uy * head * .6, by + ux * head * .6), (bx + uy * head * .6, by - ux * head * .6)],
                     fill=color, id=id and f'{id}-head')

    def block_arrow(self, x, y, length=11, h=10, color='#8c8c8c', id=None):
        """Fat grey "next step" arrow pointing right, left edge at x, centred on y."""
        s = h / 2
        self.path(f'M{x},{y - s * .3:.2f} h{length * .55:.2f} v{-s * .4:.2f} l{length * .45:.2f},{s * .7:.2f} '
                  f'l{-length * .45:.2f},{s * .7:.2f} v{-s * .4:.2f} h{-length * .55:.2f} Z', fill=color, id=id)

    # ------------------------------------------------------------ charts
    def heat(self, x, y, cols, rows, cw, ch, colors, stroke=None, sw=0.3):
        """Heatmap cells; colors is a rows x cols list or a function (r, c) -> colour or None (skip)."""
        for r in range(rows):
            for c in range(cols):
                col = colors[r][c] if isinstance(colors, list) else colors(r, c)
                if col:
                    self.rect(x + c * cw, y + r * ch, cw, ch, fill=col, stroke=stroke, sw=sw)

    def bars(self, x0, base_y, values, width, gap, colors, scale=1.0, horizontal=False):
        """Bars from a baseline. Supports positive and negative values."""
        for i, v in enumerate(values):
            col = colors[i % len(colors)] if isinstance(colors, (list, tuple)) else colors
            dv = v * scale
            if dv == 0:
                continue
            if horizontal:
                bx, bw = (x0, dv) if dv > 0 else (x0 + dv, -dv)
                self.rect(bx, base_y + i * (width + gap), bw, width, fill=col)
            else:
                by, bh = (base_y - dv, dv) if dv > 0 else (base_y, -dv)
                self.rect(x0 + i * (width + gap), by, width, bh, fill=col)

    def stacked_hbars(self, x, y, width, bar_h, gap, fractions, colors):
        """100%-stacked horizontal bars; fractions: list of [f1, f2, ...] per row (sum <= 1)."""
        for i, row in enumerate(fractions):
            cx = x
            for frac, col in zip(row, colors):
                if frac > 0:
                    self.rect(cx, y + i * (bar_h + gap), width * frac, bar_h, fill=col)
                cx += width * frac

    def scatter(self, pts, r=2, fill='#3a7dc2', hollow=False, sw=0.6, op=None):
        """pts: [(x, y)] or [(x, y, r, colour)]."""
        for p in pts:
            x, y = p[0], p[1]
            rr = p[2] if len(p) > 2 else r
            col = p[3] if len(p) > 3 else fill
            if hollow:
                self.circle(x, y, rr, stroke=col, sw=sw, op=op)
            else:
                self.circle(x, y, rr, fill=col, op=op)

    def axes(self, x0, y0, x1, y1, color='#555', sw=0.7, arrows=False):
        """L-shaped axes: origin (x0, y1), y axis up to y0, x axis right to x1."""
        if arrows:
            self.arrow(x0, y1, x0, y0, color, sw, 2.5)
            self.arrow(x0, y1, x1, y1, color, sw, 2.5)
        else:
            self.line(x0, y0, x0, y1, color, sw)
            self.line(x0, y1, x1, y1, color, sw)

    def wedge(self, cx, cy, r, a0, a1, fill, stroke='#fff', sw=0.6):
        """Pie slice between angles a0..a1 (radians, clockwise from +x, SVG y-down)."""
        span = a1 - a0
        if abs(span) >= 2 * math.pi - 1e-4:
            self.circle(cx, cy, r, fill=fill, stroke=stroke, sw=sw)
            return
        if abs(span) <= 1e-6:
            return
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0))
        p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        sweep = 1 if span >= 0 else 0
        large = 1 if abs(span) > math.pi else 0
        self.path(f'M{cx:.2f},{cy:.2f} L{p0[0]:.2f},{p0[1]:.2f} A{r},{r} 0 {large} {sweep} {p1[0]:.2f},{p1[1]:.2f} Z',
                  fill=fill, stroke=stroke, sw=sw)

    def pie(self, cx, cy, r, parts, start_deg=-90, stroke='#fff', sw=0.6):
        """parts: [(fraction, colour)], drawn clockwise from start_deg."""
        a = math.radians(start_deg)
        for frac, col in parts:
            if frac <= 0:
                continue
            if frac >= 0.9999:
                self.circle(cx, cy, r, fill=col, stroke=stroke, sw=sw)
                return
            self.wedge(cx, cy, r, a, a + frac * 2 * math.pi, col, stroke, sw)
            a += frac * 2 * math.pi

    def arc(self, cx, cy, r, d0, d1, stroke, sw=2):
        """Circular arc stroke from d0 to d1 degrees (clockwise if d1 > d0, SVG y-down)."""
        span = d1 - d0
        if abs(span) >= 360 - 1e-4:
            self.circle(cx, cy, r, fill='none', stroke=stroke, sw=sw)
            return
        p0 = (cx + r * math.cos(math.radians(d0)), cy + r * math.sin(math.radians(d0)))
        p1 = (cx + r * math.cos(math.radians(d1)), cy + r * math.sin(math.radians(d1)))
        sweep = 1 if span >= 0 else 0
        large = 1 if abs(span) > 180 else 0
        self.path(f'M{p0[0]:.2f},{p0[1]:.2f} A{r},{r} 0 {large} {sweep} {p1[0]:.2f},{p1[1]:.2f}', stroke=stroke, sw=sw)

    def chord_ribbon(self, cx, cy, R, a0, a1, b0, b1, fill, op=0.75):
        """Chord-diagram ribbon joining arc a0..a1 to arc b0..b1 (degrees) through the centre."""
        pt = lambda d: (cx + R * math.cos(math.radians(d)), cy + R * math.sin(math.radians(d)))
        p0, p1, q0, q1 = pt(a0), pt(a1), pt(b0), pt(b1)
        la = 1 if (a1 - a0) % 360 > 180 else 0
        lb = 1 if (b1 - b0) % 360 > 180 else 0
        self.path(f'M{p0[0]:.2f},{p0[1]:.2f} A{R},{R} 0 {la} 1 {p1[0]:.2f},{p1[1]:.2f} '
                  f'Q{cx},{cy} {q0[0]:.2f},{q0[1]:.2f} A{R},{R} 0 {lb} 1 {q1[0]:.2f},{q1[1]:.2f} '
                  f'Q{cx},{cy} {p0[0]:.2f},{p0[1]:.2f} Z', fill=fill, op=op)

    def flow_band(self, x0, y0a, y0b, x1, y1a, y1b, fill, op=0.45):
        """Alluvial / Sankey band from [y0a, y0b] at x0 to [y1a, y1b] at x1 (S-curve)."""
        mx = (x0 + x1) / 2
        self.path(f'M{x0:.2f},{y0a:.2f} C{mx:.2f},{y0a:.2f} {mx:.2f},{y1a:.2f} {x1:.2f},{y1a:.2f} '
                  f'L{x1:.2f},{y1b:.2f} C{mx:.2f},{y1b:.2f} {mx:.2f},{y0b:.2f} {x0:.2f},{y0b:.2f} Z',
                  fill=fill, op=op)

    def legend(self, x, y, items, size=6.5, swatch=6, step=10.5, shape='square'):
        """items: [(label, colour)] stacked downward; (x, y) is the first swatch's top-left."""
        for i, (lab, col) in enumerate(items):
            yy = y + i * step
            if shape == 'circle':
                self.circle(x + swatch / 2, yy + swatch / 2, swatch / 2, fill=col)
            else:
                self.rect(x, yy, swatch, swatch, fill=col)
            self.text(x + swatch + 3, yy + swatch - 0.5, lab, size=size)

    def gradient(self, gid, stops, vertical=False):
        """Define a linear gradient usable as fill='url(#gid)'. stops: [(offset 0-1, colour)]."""
        xy = 'x1="0" y1="0" x2="0" y2="1"' if vertical else 'x1="0" y1="0" x2="1" y2="0"'
        s = ''.join(f'<stop offset="{o}" stop-color="{esc_attr(c)}"/>' for o, c in stops)
        self.defs.append(f'<linearGradient id="{esc_attr(gid)}" {xy}>{s}</linearGradient>')

    # ------------------------------------------------------------ output
    def svg(self) -> str:
        layer = f' data-ai-layer="{esc_attr(self.layer)}"' if self.layer else ''
        defs = f'<defs>{"".join(self.defs)}</defs>\n' if self.defs else ''
        body = '\n  '.join(self.items)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}">\n{defs}'
                f'<g id="{esc_attr(self.name)}"{layer}>\n  {body}\n</g>\n</svg>\n')

    def write(self, index: int, out_dir) -> Path:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        p = out / f'{index:02d}_{self.name}.svg'
        p.write_text(self.svg(), encoding='utf-8')
        return p


Frag = Fragment  # short alias


def header(f: Fragment, x, w, y, h, fill, lines, size=10.5, color='#111'):
    """Filled title band with 1-3 centred lines."""
    f.rect(x, y, w, h, fill=fill)
    cy = y + h / 2 - (len(lines) - 1) * size * 0.55 + size * 0.36
    for i, s in enumerate(lines):
        f.text(x + w / 2, cy + i * size * 1.15, s, size=size, anchor='middle', fill=color)


def gray_title(f: Fragment, cx, y, s, w=None, size=8, fill='#e8e8e8'):
    """Small grey label box centred on cx (sub-panel titles)."""
    w = w or len(s) * size * 0.52 + 8
    f.rect(cx - w / 2, y, w, size + 4, fill=fill)
    f.text(cx, y + size + 0.6, s, size=size, anchor='middle', fill='#111')


def tube(f: Fragment, segments, r, stroke, sw=0.9, fill='#fff'):
    """Closed outline of a tube (receptor, vessel, pipe) along a cubic centreline.

    segments: [(p0, c1, c2, p3), ...] consecutive cubic segments; r: half width.
    """
    def norm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        return (-dy / L, dx / L)

    def off(seg, d):
        p0, c1, c2, p3 = seg
        n0 = norm(p0, c1 if c1 != p0 else c2)
        n1 = norm(c2 if c2 != p3 else c1, p3)
        mv = lambda p, n: (p[0] + n[0] * d, p[1] + n[1] * d)
        return mv(p0, n0), mv(c1, n0), mv(c2, n1), mv(p3, n1)

    left = [off(s, r) for s in segments]
    right = [off(s, -r) for s in reversed(segments)]
    right = [(s[3], s[2], s[1], s[0]) for s in right]
    fmt = lambda p: f'{p[0]:.2f},{p[1]:.2f}'
    d = f'M{fmt(left[0][0])} ' + ' '.join(f'C{fmt(s[1])} {fmt(s[2])} {fmt(s[3])}' for s in left)
    d += f' A{r},{r} 0 0 0 {fmt(right[0][0])} '
    d += ' '.join(f'C{fmt(s[1])} {fmt(s[2])} {fmt(s[3])}' for s in right)
    d += f' A{r},{r} 0 0 0 {fmt(left[0][0])} Z'
    f.path(d, fill=fill, stroke=stroke, sw=sw)
