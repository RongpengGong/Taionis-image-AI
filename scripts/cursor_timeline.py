"""Plan simultaneous Illustrator pen movements without changing the editable SVG atoms.

All distances are in artboard points, y down. Only the temporary pen strokes
are sampled. The Illustrator renderer still receives the original cubics.
"""
from __future__ import annotations

import math

# White-outlined pointers with compact, fictional name tags.
PENS = (
    ('Kai', '2463EB'), ('Mia', 'D53374'), ('Leo', '008574'), ('Noa', '7741D8'),
    ('Ivy', 'D35E0A'), ('Ren', '077EAA'), ('Ada', 'B239B6'), ('Sol', '4C8620'),
    ('Eli', 'DD3F38'), ('Jin', '4454CE'), ('May', '00899C'), ('Rio', 'AB6020'),
    ('Yun', '0758B6'), ('Lia', 'B12F63'), ('Finn', '087443'), ('Tao', '6D47A2'),
    ('Lou', 'A74B28'), ('Sky', '0077BF'), ('Emi', '983196'), ('Ray', '6F7915'),
    ('Zoe', 'B32D44'), ('Max', '5244B6'), ('Uma', '1D7786'), ('Jay', 'A64B07'),
)


def _mid(a, b):
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]


def _flatten(out, a, b, c, d, tolerance, depth=0):
    """Adaptive subdivision. Bound chord error and keep collinear reversals."""
    chord = math.dist(a, d)
    net = math.dist(a, b) + math.dist(b, c) + math.dist(c, d)
    dx, dy = d[0] - a[0], d[1] - a[1]
    error = max(abs(dx * (p[1] - a[1]) - dy * (p[0] - a[0])) for p in (b, c))
    if depth >= 10 or (net - chord <= tolerance and error <= tolerance * chord):
        if math.dist(out[-1], d) > 1e-7:
            out.append(d)
        return
    ab, bc, cd = _mid(a, b), _mid(b, c), _mid(c, d)
    m, n = _mid(ab, bc), _mid(bc, cd)
    pivot = _mid(m, n)
    _flatten(out, a, ab, m, pivot, tolerance, depth + 1)
    _flatten(out, pivot, n, cd, d, tolerance, depth + 1)


def contours(atom, tolerance):
    """Each point stores [x, y, accumulated distance]. Pen lifts add no ink."""
    result, total = [], 0.0
    for part in atom['subpaths']:
        nodes = part['points']
        if not nodes:
            continue
        coords = [nodes[0][0]]
        for i in range(len(nodes) - 1 + int(part['closed'])):
            first, last = nodes[i], nodes[(i + 1) % len(nodes)]
            _flatten(coords, first[0], first[2], last[1], last[0], tolerance)
        if len(coords) < 2:
            continue
        path = [[*coords[0], total]]
        for a, b in zip(coords, coords[1:]):
            total += math.dist(a, b)
            path.append([round(b[0], 4), round(b[1], 4), total])
        result.append(path)
    return result


def _job(index, atom, unit, mode):
    base = False
    curves = []
    if atom['kind'] == 'text':
        # The renderer measures the actual type width before animating the text.
        x, y = atom['anchor']
        width = sum(r['size'] * len(r['text']) * .55 for r in atom['runs'])
        theta = math.radians(-atom['rotation'])
        dx, dy = width * math.cos(theta), width * math.sin(theta)
        offset = {'start': 0, 'middle': .5, 'end': 1}.get(atom['align'], 0)
        start = [x - offset * dx, y - offset * dy]
        end = [start[0] + dx, start[1] + dy]
        cost = .2 + min(4, .061 * sum(len(r['text']) for r in atom['runs']))
        center = _mid(start, end)
    else:
        if atom['kind'] == 'path':
            curves = contours(atom, unit * .28)
            pts = [p for curve in curves for p in curve] or [atom['subpaths'][0]['points'][0][0]]
            left, top = min(p[0] for p in pts), min(p[1] for p in pts)
            right, bottom = max(p[0] for p in pts), max(p[1] for p in pts)
        else:
            left, top, w, h = atom['box']
            right, bottom = left + w, top + h
        center = [(left + right) / 2, (top + bottom) / 2]
        # Draw broad background fills before small marks in the same region.
        base = bool(atom.get('fill')) and (right - left) * (bottom - top) > (unit * 150) ** 2
        if mode == 'trace' and curves:
            start, end = curves[0][0][:2], curves[-1][-1][:2]
            cost = .115 + min(4.5, (curves[-1][-1][2] / (unit * 420)) ** .79)
        else:
            curves = []
            start, end = [left, top], [right, bottom]
            cost = .12 + min(.68, math.dist(start, end) / (unit * 650))
    return dict(i=index, start=start, end=end, center=center, cost=cost, curves=curves, base=base)


def _regions(jobs, n):
    """Split the longest axis near a weighted median and establish local backgrounds."""
    if n == 1:
        return [sorted(jobs, key=lambda a: (not a['base'], a['i']))]
    axis = max((0, 1), key=lambda k: max(a['center'][k] for a in jobs) - min(a['center'][k] for a in jobs))
    jobs.sort(key=lambda a: a['center'][axis])
    left = n // 2
    goal = sum(a['cost'] for a in jobs) * left / n
    weight, cut = 0, 0
    for a in jobs:
        if weight + a['cost'] / 2 > goal:
            break
        weight += a['cost']
        cut += 1
    cut = max(left, min(len(jobs) - (n - left), cut))
    return _regions(jobs[:cut], left) + _regions(jobs[cut:], n - left)


def plan(atoms, artboard, count=12, duration=None, mode='trace', labels=True, scale=1, fps=30):
    """Return one deterministic timeline for both live playback and MP4 export."""
    w, h = artboard
    if not atoms or not 1 <= count <= len(PENS) or mode not in ('trace', 'drag'):
        raise ValueError('Provide drawable objects, a valid cursor count and trace or drag mode')
    unit = min(w, h) / 820
    jobs = [_job(i, a, unit, mode) for i, a in enumerate(atoms)]
    lanes = []
    regions = _regions(jobs, min(count, len(jobs)))

    def direction(region):
        x, y = region[0]['start']
        cx = sum(j['center'][0] for j in region) / len(region)
        cy = sum(j['center'][1] for j in region) / len(region)
        return math.atan2((y + cy) / h - 1, (x + cx) / w - 1)

    # Evenly spaced entry points keep all names visible on the first frame.
    # Preserve the angular order of destinations to minimise crossed flights.
    regions.sort(key=direction)
    offsets = [direction(r) - i * math.tau / len(regions) for i, r in enumerate(regions)]
    phase = math.atan2(sum(map(math.sin, offsets)), sum(map(math.cos, offsets)))
    for k, region in enumerate(regions):
        name, color = PENS[k]
        theta = phase + math.tau * k / len(regions)
        r = (k * .61803398875) % 1
        entry = [dim * (.49 + .45 * math.copysign(abs(v) ** .74, v))
                 for dim, v in zip((w, h), (math.cos(theta), math.sin(theta)))]
        previous, t = entry, 0
        for j, job in enumerate(region):
            travel = math.sqrt(math.dist(previous, job['start']) / unit)
            t += .58 + .28 * r if j == 0 else .03 + min(.58, travel * .016)
            job['begin'] = t
            t += job.pop('cost')
            job.pop('center')
            job.pop('base')
            job['finish'] = t
            previous = job['end']
        lanes.append(dict(name=name, color=list(bytes.fromhex(color)), origin=entry, jobs=region))
    longest = max(l['jobs'][-1]['finish'] for l in lanes)
    duration = duration if duration is not None else max(3, min(120, longest + .9))
    frames = max(2, round(duration * fps))
    # Reserve the tail for an unobstructed view. Scale each schedule separately
    # so a lighter region does not leave the screen empty halfway through.
    active = duration - min(.9, duration * .12)
    for lane in lanes:
        span = lane['jobs'][-1]['finish']
        factor = active * (.85 + .15 * span / longest) / span
        for job in lane['jobs']:
            for key in ('begin', 'finish'):
                job[key] = round(job[key] * factor, 8)
    return dict(lanes=lanes, width=w, height=h, unit=unit * scale, labels=labels,
                fps=fps, frames=frames, duration=duration, mode=mode)
