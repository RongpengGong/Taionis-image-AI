#!/usr/bin/env python3
"""Parse an agent-authored SVG (or fragment) into Illustrator drawing atoms.

Output coordinates are in points, relative to the artboard's top-left corner,
with y pointing down. The JSX runtime flips y. Paths keep exact cubic Bezier
geometry (lines, quadratics and arcs are converted to cubics exactly or with
standard arc approximation). No stroke expansion, no polyline flattening.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SVG_NS = 'http://www.w3.org/2000/svg'
XLINK_NS = 'http://www.w3.org/1999/xlink'
INKSCAPE_NS = 'http://www.inkscape.org/namespaces/inkscape'
KAPPA = 0.5522847498307936
CJK = re.compile(r'[　-ヿ㐀-䶿一-鿿가-힯＀-￯]')
LATIN_ONLY = {'Arial', 'Helvetica', 'Helvetica Neue', 'Times New Roman', 'Times', 'Courier New',
              'sans-serif', 'serif', 'monospace', 'Calibri', 'Verdana', 'Georgia'}
EPS = 1e-6

NAMED_COLORS = {
    'black': (0, 0, 0), 'white': (255, 255, 255), 'red': (255, 0, 0), 'lime': (0, 255, 0),
    'green': (0, 128, 0), 'blue': (0, 0, 255), 'yellow': (255, 255, 0), 'cyan': (0, 255, 255),
    'aqua': (0, 255, 255), 'magenta': (255, 0, 255), 'fuchsia': (255, 0, 255), 'gray': (128, 128, 128),
    'grey': (128, 128, 128), 'silver': (192, 192, 192), 'maroon': (128, 0, 0), 'olive': (128, 128, 0),
    'purple': (128, 0, 128), 'teal': (0, 128, 128), 'navy': (0, 0, 128), 'orange': (255, 165, 0),
    'pink': (255, 192, 203), 'brown': (165, 42, 42), 'gold': (255, 215, 0), 'darkgray': (169, 169, 169),
    'darkgrey': (169, 169, 169), 'lightgray': (211, 211, 211), 'lightgrey': (211, 211, 211),
    'dimgray': (105, 105, 105), 'steelblue': (70, 130, 180), 'skyblue': (135, 206, 235),
    'lightblue': (173, 216, 230), 'tomato': (255, 99, 71), 'salmon': (250, 128, 114), 'coral': (255, 127, 80),
    'crimson': (220, 20, 60), 'darkred': (139, 0, 0), 'darkgreen': (0, 100, 0), 'darkblue': (0, 0, 139),
    'violet': (238, 130, 238), 'indigo': (75, 0, 130), 'khaki': (240, 230, 140), 'beige': (245, 245, 220),
    'whitesmoke': (245, 245, 245), 'gainsboro': (220, 220, 220), 'seagreen': (46, 139, 87),
    'orchid': (218, 112, 214), 'plum': (221, 160, 221), 'turquoise': (64, 224, 208), 'tan': (210, 180, 140),
}

INHERITED = {
    'fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-miterlimit',
    'stroke-dasharray', 'fill-rule', 'fill-opacity', 'stroke-opacity', 'font-family', 'font-size',
    'font-weight', 'font-style', 'text-anchor', 'letter-spacing',
}
UNSUPPORTED = {'mask', 'filter', 'foreignObject', 'textPath', 'pattern', 'symbol', 'switch', 'marker'}
IGNORED = {'title', 'desc', 'metadata', 'style', 'defs', 'linearGradient', 'radialGradient', 'stop', 'clipPath'}


class SvgError(ValueError):
    pass


def local(tag: str) -> str:
    return tag.split('}', 1)[1] if '}' in tag else tag


# ---------------------------------------------------------------- matrices
def mat_mul(m, n):
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = n
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2,
            a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def apply(m, p):
    return (m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5])


IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'


def numbers(text: str) -> list[float]:
    return [float(v) for v in re.findall(NUM, text or '')]


def parse_transform(text: str | None):
    m = IDENTITY
    if not text:
        return m
    for name, args in re.findall(r'(\w+)\s*\(([^)]*)\)', text):
        v = numbers(args)
        if name == 'matrix' and len(v) == 6:
            t = tuple(v)
        elif name == 'translate':
            t = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == 'scale':
            t = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == 'rotate':
            r = math.radians(v[0])
            t = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(v) == 3:
                t = mat_mul(mat_mul((1, 0, 0, 1, v[1], v[2]), t), (1, 0, 0, 1, -v[1], -v[2]))
        elif name == 'skewX':
            t = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == 'skewY':
            t = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        else:
            raise SvgError(f'Unsupported transform: {name}')
        m = mat_mul(m, t)
    return m


# ---------------------------------------------------------------- styles / colours
def parse_style_attr(el) -> dict:
    style = {}
    for key, value in el.attrib.items():
        k = local(key)
        style[k] = value.strip()
    for part in (el.get('style') or '').split(';'):
        if ':' in part:
            k, v = part.split(':', 1)
            style[k.strip()] = v.strip()
    return style


def parse_color(value: str | None):
    """Returns None (no paint), ('rgb', (r,g,b)), ('url', id)."""
    if value is None:
        return None
    v = value.strip()
    if v in ('none', 'transparent', ''):
        return None
    if v.startswith('url('):
        return ('url', re.search(r'#([^)\s]+)', v).group(1))
    if v.startswith('#'):
        h = v[1:]
        if len(h) == 3:
            h = ''.join(ch * 2 for ch in h)
        if len(h) == 8:
            h = h[:6]
        if len(h) != 6:
            raise SvgError(f'Bad colour {value}')
        return ('rgb', tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))
    if v.startswith('rgb'):
        parts = re.findall(r'[\d.]+%?', v)[:3]
        rgb = tuple(round(float(p[:-1]) * 2.55) if p.endswith('%') else round(float(p)) for p in parts)
        return ('rgb', rgb)
    if v.lower() in NAMED_COLORS:
        return ('rgb', NAMED_COLORS[v.lower()])
    if v == 'currentColor':
        return ('rgb', (0, 0, 0))
    raise SvgError(f'Unsupported colour {value}')


def length(value, default=0.0, font_size=12.0):
    if value is None or value == '':
        return default
    v = str(value).strip()
    m = re.match(NUM, v)
    if not m:
        return default
    n = float(m.group(0))
    unit = v[m.end():].strip()
    return n * {'': 1, 'px': 1, 'pt': 1.333333, 'pc': 16, 'mm': 3.779528, 'cm': 37.79528,
                'in': 96, 'em': font_size}.get(unit, 1)


# ---------------------------------------------------------------- path geometry
class PathBuilder:
    """Collects subpaths as Illustrator-style nodes: anchor, left (in), right (out)."""

    def __init__(self):
        self.subpaths = []
        self.cur = None

    def move(self, p):
        self._finish_open()
        self.cur = {'nodes': [{'a': p, 'l': p, 'r': p}], 'closed': False}

    def line(self, p):
        self.cubic(self.last(), p, p)

    def cubic(self, c1, c2, p):
        if self.cur is None:
            raise SvgError('Path segment before moveto')
        self.cur['nodes'][-1]['r'] = c1
        self.cur['nodes'].append({'a': p, 'l': c2, 'r': p})

    def last(self):
        return self.cur['nodes'][-1]['a']

    def start(self):
        return self.cur['nodes'][0]['a']

    def close(self):
        if self.cur is None:
            return
        nodes = self.cur['nodes']
        if len(nodes) > 1 and dist(nodes[-1]['a'], nodes[0]['a']) < 1e-4:
            nodes[0]['l'] = nodes[-1]['l']
            nodes.pop()
        self.cur['closed'] = True
        start = nodes[0]['a']
        self.subpaths.append(self.cur)
        self.cur = None
        self._restart = start

    def _finish_open(self):
        if self.cur is not None:
            self.subpaths.append(self.cur)
            self.cur = None

    def done(self):
        self._finish_open()
        return [s for s in self.subpaths if len(s['nodes']) >= 2 or s['closed']]


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def arc_to_cubics(p0, rx, ry, phi_deg, large, sweep, p1):
    if dist(p0, p1) < EPS:
        return []
    if rx == 0 or ry == 0:
        return [(p0, p1, p1)]
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    coef = math.sqrt(max(0, num / den)) if den else 0
    if large == sweep:
        coef = -coef
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (p0[0] + p1[0]) / 2
    cy = sp * cxp + cp * cyp + (p0[1] + p1[1]) / 2

    def ang(u, v):
        a = math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
        return a

    t1 = ang((1, 0), ((x1p - cxp) / rx, (y1p - cyp) / ry))
    dt = ang(((x1p - cxp) / rx, (y1p - cyp) / ry), ((-x1p - cxp) / rx, (-y1p - cyp) / ry))
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(1, math.ceil(abs(dt) / (math.pi / 2) - 1e-9))
    d = dt / n
    k = 4 / 3 * math.tan(d / 4)
    out = []

    def pt(t):
        x, y = rx * math.cos(t), ry * math.sin(t)
        return (cp * x - sp * y + cx, sp * x + cp * y + cy)

    def deriv(t):
        x, y = -rx * math.sin(t), ry * math.cos(t)
        return (cp * x - sp * y, sp * x + cp * y)

    for i in range(n):
        a, b = t1 + i * d, t1 + (i + 1) * d
        pa, pb, da, db = pt(a), pt(b), deriv(a), deriv(b)
        out.append(((pa[0] + k * da[0], pa[1] + k * da[1]), (pb[0] - k * db[0], pb[1] - k * db[1]),
                    pb if i < n - 1 else p1))
    return out


def parse_path_data(d: str) -> PathBuilder:
    tokens = re.findall(r'[MmLlHhVvCcSsQqTtAaZz]|' + NUM, d or '')
    pb = PathBuilder()
    i, cmd = 0, None
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    last_c = None  # last cubic control for S
    last_q = None  # last quad control for T

    def take(n):
        nonlocal i
        vals = tokens[i:i + n]
        if len(vals) < n or any(re.match(r'[A-Za-z]', v) for v in vals):
            raise SvgError(f'Malformed path data near token {i}: {d[:60]}')
        i += n
        return [float(v) for v in vals]

    def take_flag():
        # arc flags may be packed ("0 01 1")
        nonlocal i
        t = tokens[i]
        if t in ('0', '1'):
            i += 1
            return int(t)
        if t[0] in '01':
            tokens[i] = t[1:]
            return int(t[0])
        raise SvgError('Bad arc flag')

    while i < len(tokens):
        if re.match(r'[A-Za-z]', tokens[i]):
            cmd = tokens[i]
            i += 1
        elif cmd is None:
            raise SvgError('Path data must start with a command')
        rel = cmd.islower()
        c = cmd.upper()
        base = cur if rel else (0.0, 0.0)

        def P(x, y):
            return (base[0] + x, base[1] + y)

        if c == 'Z':
            pb.close()
            cur = start
            last_c = last_q = None
            continue
        if c == 'M':
            x, y = take(2)
            cur = P(x, y)
            start = cur
            pb.move(cur)
            cmd = 'l' if rel else 'L'
            last_c = last_q = None
            continue
        if pb.cur is None:  # drawing after Z starts at subpath start
            pb.move(cur)
        if c == 'L':
            x, y = take(2)
            cur = P(x, y)
            pb.line(cur)
            last_c = last_q = None
        elif c == 'H':
            (x,) = take(1)
            cur = (cur[0] + x if rel else x, cur[1])
            pb.line(cur)
            last_c = last_q = None
        elif c == 'V':
            (y,) = take(1)
            cur = (cur[0], cur[1] + y if rel else y)
            pb.line(cur)
            last_c = last_q = None
        elif c == 'C':
            v = take(6)
            c1, c2, p = P(v[0], v[1]), P(v[2], v[3]), P(v[4], v[5])
            pb.cubic(c1, c2, p)
            cur, last_c, last_q = p, c2, None
        elif c == 'S':
            v = take(4)
            c1 = (2 * cur[0] - last_c[0], 2 * cur[1] - last_c[1]) if last_c else cur
            c2, p = P(v[0], v[1]), P(v[2], v[3])
            pb.cubic(c1, c2, p)
            cur, last_c, last_q = p, c2, None
        elif c in ('Q', 'T'):
            if c == 'Q':
                v = take(4)
                q, p = P(v[0], v[1]), P(v[2], v[3])
            else:
                v = take(2)
                q = (2 * cur[0] - last_q[0], 2 * cur[1] - last_q[1]) if last_q else cur
                p = P(v[0], v[1])
            c1 = (cur[0] + 2 / 3 * (q[0] - cur[0]), cur[1] + 2 / 3 * (q[1] - cur[1]))
            c2 = (p[0] + 2 / 3 * (q[0] - p[0]), p[1] + 2 / 3 * (q[1] - p[1]))
            pb.cubic(c1, c2, p)
            cur, last_q, last_c = p, q, None
        elif c == 'A':
            rx, ry, phi = take(3)
            large, sweep = take_flag(), take_flag()
            x, y = take(2)
            p = P(x, y)
            for c1, c2, q in arc_to_cubics(cur, rx, ry, phi, large, sweep, p):
                pb.cubic(c1, c2, q)
            cur, last_c, last_q = p, None, None
        else:
            raise SvgError(f'Unsupported path command {cmd}')
    return pb


def ellipse_path(cx, cy, rx, ry) -> str:
    kx, ky = rx * KAPPA, ry * KAPPA
    return (f'M{cx + rx},{cy} C{cx + rx},{cy + ky} {cx + kx},{cy + ry} {cx},{cy + ry} '
            f'C{cx - kx},{cy + ry} {cx - rx},{cy + ky} {cx - rx},{cy} '
            f'C{cx - rx},{cy - ky} {cx - kx},{cy - ry} {cx},{cy - ry} '
            f'C{cx + kx},{cy - ry} {cx + rx},{cy - ky} {cx + rx},{cy} Z')


def rect_path(x, y, w, h, rx, ry) -> str:
    if rx <= 0 and ry <= 0:
        return f'M{x},{y} H{x + w} V{y + h} H{x} Z'
    rx = min(rx or ry, w / 2)
    ry = min(ry or rx, h / 2)
    return (f'M{x + rx},{y} H{x + w - rx} A{rx},{ry} 0 0 1 {x + w},{y + ry} V{y + h - ry} '
            f'A{rx},{ry} 0 0 1 {x + w - rx},{y + h} H{x + rx} A{rx},{ry} 0 0 1 {x},{y + h - ry} '
            f'V{y + ry} A{rx},{ry} 0 0 1 {x + rx},{y} Z')


# ---------------------------------------------------------------- converter
class Converter:
    def __init__(self, root, scale_override=None):
        self.root = root
        vb = numbers(root.get('viewBox') or '')
        if len(vb) != 4 or vb[2] <= 0 or vb[3] <= 0:
            raise SvgError('Root <svg> needs a finite positive viewBox')
        self.view_box = vb
        self.scale = scale_override or 1.0
        self.base = mat_mul((self.scale, 0, 0, self.scale, 0, 0), (1, 0, 0, 1, -vb[0], -vb[1]))
        self.atoms = []
        self.warnings = []
        self.errors = []
        self.ids = set()
        self.gradients = {}
        self.auto = 0
        self._collect_gradients()

    # gradients ---------------------------------------------------------
    def _collect_gradients(self):
        raw = {}
        for el in self.root.iter():
            t = local(el.tag)
            if t in ('linearGradient', 'radialGradient') and el.get('id'):
                raw[el.get('id')] = el
        for gid, el in raw.items():
            stops_el, cur, seen = [], el, set()
            while cur is not None and not stops_el and gid not in seen:
                stops_el = [s for s in cur if local(s.tag) == 'stop']
                href = cur.get('href') or cur.get(f'{{{XLINK_NS}}}href')
                seen.add(cur.get('id'))
                cur = raw.get(href[1:]) if href and not stops_el else None
            stops = []
            for s in stops_el:
                st = parse_style_attr(s)
                off = st.get('offset', '0')
                off = float(off[:-1]) / 100 if off.endswith('%') else float(off)
                col = parse_color(st.get('stop-color', 'black'))
                if not col or col[0] != 'rgb':
                    col = ('rgb', (0, 0, 0))
                stops.append({'offset': max(0, min(1, off)), 'rgb': col[1],
                              'opacity': float(st.get('stop-opacity', 1))})
            if len(stops) < 2:
                self.errors.append(f'Gradient #{gid} needs at least two stops')
                continue
            a = parse_style_attr(el)

            def coord(name, default):
                v = a.get(name, default)
                return float(v[:-1]) / 100 if str(v).endswith('%') else float(v)

            g = {'kind': 'linear' if local(el.tag) == 'linearGradient' else 'radial', 'stops': stops,
                 'units': a.get('gradientUnits', 'objectBoundingBox'),
                 'matrix': parse_transform(a.get('gradientTransform'))}
            if g['kind'] == 'linear':
                g.update(x1=coord('x1', '0'), y1=coord('y1', '0'), x2=coord('x2', '1'), y2=coord('y2', '0'))
            else:
                g.update(cx=coord('cx', '0.5'), cy=coord('cy', '0.5'), r=coord('r', '0.5'))
            self.gradients[gid] = g

    def gradient_paint(self, gid, bbox, m):
        g = self.gradients.get(gid)
        if g is None:
            raise SvgError(f'Unknown paint server #{gid}')
        if g['units'] == 'objectBoundingBox':
            x0, y0, x1, y1 = bbox
            unit = (x1 - x0, 0, 0, y1 - y0, x0, y0)
        else:
            unit = IDENTITY
        gm = mat_mul(mat_mul(m, unit), g['matrix'])
        out = {'type': 'gradient', 'kind': g['kind'],
               'stops': [[round(s['offset'] * 100, 3), list(s['rgb']), round(s['opacity'] * 100, 2)] for s in g['stops']]}
        if g['kind'] == 'linear':
            p1, p2 = apply(gm, (g['x1'], g['y1'])), apply(gm, (g['x2'], g['y2']))
            out['origin'] = rnd(p1)
            out['angle'] = round(-math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0])), 4)
            out['length'] = round(dist(p1, p2), 4)
        else:
            c = apply(gm, (g['cx'], g['cy']))
            edge = apply(gm, (g['cx'] + g['r'], g['cy']))
            out['origin'] = rnd(c)
            out['angle'] = 0
            out['length'] = round(dist(c, edge), 4)
        return out

    # traversal ---------------------------------------------------------
    def run(self):
        self.walk(self.root, self.base, {}, 1.0, [], None)
        return {'view_box': self.view_box, 'scale': self.scale,
                'artboard': [self.view_box[2] * self.scale, self.view_box[3] * self.scale],
                'atoms': self.atoms, 'warnings': self.warnings, 'errors': self.errors}

    def new_id(self, el, kind):
        eid = el.get('id')
        if eid:
            if eid in self.ids:
                self.errors.append(f'Duplicate id {eid}')
            self.ids.add(eid)
            return eid
        self.auto += 1
        return f'{kind}-{self.auto}'

    def walk(self, el, m, inherited, opacity, groups, layer):
        tag = local(el.tag)
        if tag in IGNORED:
            return
        if tag in UNSUPPORTED:
            self.errors.append(f'<{tag}> is not supported; expand it into plain geometry')
            return
        st = parse_style_attr(el)
        if st.get('display') == 'none' or st.get('visibility') == 'hidden':
            return
        for bad in ('mask', 'filter', 'clip-path', 'marker-start', 'marker-mid', 'marker-end'):
            if st.get(bad) and st.get(bad) != 'none':
                self.errors.append(f'{bad} on #{el.get("id") or tag} is not supported; expand into geometry')
        style = dict(inherited)
        for k in INHERITED:
            if k in st:
                style[k] = st[k]
        if tag != 'svg':
            m = mat_mul(m, parse_transform(st.get('transform')))
        op = opacity * float(st.get('opacity', 1))
        if tag in ('svg', 'g', 'a'):
            new_groups, new_layer = groups, layer
            if tag == 'g':
                lname = st.get('data-ai-layer') or (st.get('label') if st.get('groupmode') == 'layer' else None)
                if lname and not groups:
                    new_layer = lname
                    if el.get('id'):
                        self.ids.add(el.get('id'))
                elif el.get('id'):
                    new_groups = groups + [self.new_id(el, 'g')]
            for child in el:
                self.walk(child, m, style, op, new_groups, new_layer)
            return
        if tag == 'text':
            self.text(el, m, style, op, groups, layer)
            return
        if tag == 'image':
            self.image(el, m, st, op, groups, layer)
            return
        d = self.shape_to_d(tag, st, el)
        if d is None:
            self.warnings.append(f'Skipped unknown element <{tag}>')
            return
        self.path(el, tag, d, m, style, op, groups, layer)

    def shape_to_d(self, tag, st, el):
        g = lambda k, dflt=0.0: length(st.get(k), dflt)
        if tag == 'path':
            return st.get('d', '')
        if tag == 'rect':
            w, h = g('width'), g('height')
            if w <= 0 or h <= 0:
                return ''
            rx = g('rx', -1)
            ry = g('ry', -1)
            rx, ry = (ry if rx < 0 else rx), (rx if ry < 0 else ry)
            return rect_path(g('x'), g('y'), w, h, max(rx, 0), max(ry, 0))
        if tag == 'circle':
            r = g('r')
            return ellipse_path(g('cx'), g('cy'), r, r) if r > 0 else ''
        if tag == 'ellipse':
            rx, ry = g('rx'), g('ry')
            return ellipse_path(g('cx'), g('cy'), rx, ry) if rx > 0 and ry > 0 else ''
        if tag == 'line':
            return f"M{g('x1')},{g('y1')} L{g('x2')},{g('y2')}"
        if tag in ('polyline', 'polygon'):
            v = numbers(st.get('points', ''))
            if len(v) < 4:
                return ''
            pts = ' '.join(f'{v[i]},{v[i + 1]}' for i in range(0, len(v) - 1, 2))
            return 'M' + pts + (' Z' if tag == 'polygon' else '')
        if tag == 'use':
            self.errors.append('<use> is not supported; expand references into ordinary geometry')
            return ''
        return None

    def scale_of(self, m):
        return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))

    def path(self, el, tag, d, m, style, op, groups, layer):
        if not d:
            return
        try:
            subpaths = parse_path_data(d).done()
        except SvgError as e:
            self.errors.append(f'#{el.get("id") or tag}: {e}')
            return
        if not subpaths:
            return
        pts = []
        for sp in subpaths:
            for n in sp['nodes']:
                for k in ('a', 'l', 'r'):
                    pts.append(n[k])
        bbox_local = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        out_sub = []
        for sp in subpaths:
            out_sub.append({'closed': sp['closed'],
                            'points': [[rnd(apply(m, n['a'])), rnd(apply(m, n['l'])), rnd(apply(m, n['r']))]
                                       for n in sp['nodes']]})
        atom = {'kind': 'path', 'id': self.new_id(el, tag), 'groups': groups, 'layer': layer,
                'subpaths': out_sub, 'evenodd': style.get('fill-rule') == 'evenodd'}
        fill = parse_color(style.get('fill', 'black'))
        stroke = parse_color(style.get('stroke'))
        fo = float(style.get('fill-opacity', 1))
        so = float(style.get('stroke-opacity', 1))
        if tag in ('line', 'polyline'):
            fill = fill if tag == 'polyline' else None
        if fill:
            atom['fill'] = self.paint(fill, bbox_local, m)
        if stroke:
            atom['stroke'] = self.paint(stroke, bbox_local, m)
            s = self.scale_of(m)
            atom['strokeWidth'] = round(length(style.get('stroke-width'), 1) * s, 4)
            atom['cap'] = style.get('stroke-linecap', 'butt')
            atom['join'] = style.get('stroke-linejoin', 'miter')
            atom['miter'] = float(style.get('stroke-miterlimit', 4))
            dash = style.get('stroke-dasharray')
            if dash and dash != 'none':
                atom['dash'] = [round(v * s, 3) for v in numbers(dash)]
        if not fill and not stroke:
            self.warnings.append(f'#{atom["id"]} has neither fill nor stroke; drawn as invisible path')
        partial = fo if fill else 1
        if fill and stroke and abs(fo - so) > 1e-3:
            self.warnings.append(f'#{atom["id"]}: different fill/stroke opacity merged into object opacity')
            partial = max(fo, so)
        elif stroke and not fill:
            partial = so
        atom['opacity'] = round(op * partial * 100, 2)
        self.atoms.append(atom)

    def paint(self, color, bbox, m):
        if color[0] == 'rgb':
            return {'type': 'rgb', 'rgb': list(color[1])}
        return self.gradient_paint(color[1], bbox, m)

    def text(self, el, m, style, op, groups, layer):
        base_id = self.new_id(el, 'text')
        x0, y0 = length(el.get('x')), length(el.get('y'))
        lines = []  # each: {'x','y','runs':[]}
        cur = {'x': x0, 'y': y0, 'anchor': style.get('text-anchor', 'start'), 'runs': []}
        lines.append(cur)

        def run(text, st, shift):
            text = re.sub(r'\s+', ' ', text or '')
            if not text:
                return
            fill = parse_color(st.get('fill', 'black'))
            fs = length(st.get('font-size'), 16)
            w = st.get('font-weight', 'normal')
            bold = w == 'bold' or w == 'bolder' or (w.isdigit() and int(w) >= 600)
            fam = (st.get('font-family') or 'Arial').split(',')[0].strip().strip('"\'')
            if CJK.search(text) and fam in LATIN_ONLY:
                fam = 'PingFang SC'  # Latin fonts have no CJK glyphs; keep Chinese/Japanese labels readable
            cur['runs'].append({'text': text, 'size': fs, 'family': fam, 'bold': bold,
                                'italic': st.get('font-style', 'normal') in ('italic', 'oblique'),
                                'fill': list(fill[1]) if fill and fill[0] == 'rgb' else None,
                                'shift': shift, 'tracking': length(st.get('letter-spacing'), 0)})

        tstyle = dict(style)
        run(el.text, tstyle, 0)
        for child in el:
            if local(child.tag) != 'tspan':
                self.errors.append(f'#{base_id}: only <tspan> is supported inside <text>')
                continue
            cs = parse_style_attr(child)
            cst = dict(tstyle)
            for k in INHERITED:
                if k in cs:
                    cst[k] = cs[k]
            if 'x' in cs or 'y' in cs:
                cur = {'x': length(cs.get('x'), cur['x']), 'y': length(cs.get('y'), cur['y']) + length(cs.get('dy'), 0),
                       'anchor': cst.get('text-anchor', cur['anchor']), 'runs': []}
                lines.append(cur)
                run(child.text, cst, 0)
            else:
                fs = length(cst.get('font-size'), 16)
                bs = cs.get('baseline-shift', '')
                shift = 0.0
                if bs == 'super':
                    shift = 0.33 * fs
                elif bs == 'sub':
                    shift = -0.2 * fs
                elif bs:
                    shift = length(bs, 0, fs)
                if 'dy' in cs:
                    shift = -length(cs['dy'], 0, fs)
                run(child.text, cst, shift)
            if child.tail and child.tail.strip():
                run(child.tail, tstyle, 0)
        s = self.scale_of(m)
        rot = math.degrees(math.atan2(m[1], m[0]))
        for i, ln in enumerate(l for l in lines if l['runs']):
            p = apply(m, (ln['x'], ln['y']))
            for r in ln['runs']:
                r['size'] = round(r['size'] * s, 3)
                r['shift'] = round(r['shift'] * s, 3)
                r['tracking'] = round(r['tracking'] * 1000 / max(r['size'], 1e-6) * s, 1) if r['tracking'] else 0
            self.atoms.append({'kind': 'text', 'id': base_id if i == 0 else f'{base_id}-{i + 1}', 'groups': groups,
                               'layer': layer, 'anchor': rnd(p), 'align': ln['anchor'],
                               'rotation': round(-rot, 4), 'runs': ln['runs'], 'opacity': round(op * 100, 2)})

    def image(self, el, m, st, op, groups, layer):
        href = st.get('href', '')
        x, y, w, h = (length(st.get(k)) for k in ('x', 'y', 'width', 'height'))
        if href.startswith('data:'):
            self.errors.append('Embedded data: images are not supported; reference a local file path instead')
            return
        path = href[7:] if href.startswith('file://') else href
        if abs(m[1]) > 1e-6 or abs(m[2]) > 1e-6:
            self.errors.append('Rotated/skewed <image> is not supported')
            return
        p0, p1 = apply(m, (x, y)), apply(m, (x + w, y + h))
        self.atoms.append({'kind': 'image', 'id': self.new_id(el, 'image'), 'groups': groups, 'layer': layer,
                           'file': path, 'box': rnd((min(p0[0], p1[0]), min(p0[1], p1[1]))) +
                           rnd((abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))), 'opacity': round(op * 100, 2)})


def rnd(p):
    return [round(p[0], 4), round(p[1], 4)]


def convert(svg_path: Path, scale=None, base_dir: Path | None = None) -> dict:
    try:
        root = ET.parse(svg_path).getroot()
    except ET.ParseError as e:
        raise SvgError(f'XML parse error: {e}')
    if local(root.tag) != 'svg':
        raise SvgError('Root element must be <svg>')
    result = Converter(root, scale).run()
    base = base_dir or svg_path.parent
    for a in result['atoms']:
        if a['kind'] == 'image':
            p = Path(a['file'])
            if not p.is_absolute():
                p = (base / p).resolve()
            if not p.is_file():
                result['errors'].append(f'Image file not found: {p}')
            a['file'] = str(p)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('svg', type=Path)
    ap.add_argument('--scale', type=float)
    ap.add_argument('--summary', action='store_true')
    args = ap.parse_args()
    try:
        res = convert(args.svg, args.scale)
    except SvgError as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False))
        return 2
    if args.summary:
        kinds = {}
        for a in res['atoms']:
            kinds[a['kind']] = kinds.get(a['kind'], 0) + 1
        print(json.dumps({'ok': not res['errors'], 'atoms': kinds, 'warnings': res['warnings'],
                          'errors': res['errors']}, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(res, ensure_ascii=False))
    return 0 if not res['errors'] else 1


if __name__ == '__main__':
    sys.exit(main())
