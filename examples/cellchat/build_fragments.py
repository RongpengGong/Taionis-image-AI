#!/usr/bin/env python3
"""Taionis image-AI example: agent-authored geometry for the CellChat workflow figure (798 x 760 canvas).

Writes one SVG fragment per panel into ./fragments, in paint order, for
`ai_session.py append-svg`. Coordinates were read from the reference image.
"""
import math
import random
from pathlib import Path

W, H = 798, 760
OUT = Path(__file__).resolve().parent / 'fragments'
F = 'Arial'

# palette
RED, BLUE, GREEN, PURPLE, ORANGE, PINK = '#e5383b', '#3a7dc2', '#4caf50', '#9b59b6', '#f39c12', '#f28cc4'
CELL = [RED, BLUE, GREEN, PURPLE, ORANGE, PINK]
SALMON, TEAL = '#f07c7c', '#22b5b0'


import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import figkit  # noqa: E402
from figkit import header, gray_title, tube  # noqa: E402,F401


class Frag(figkit.Fragment):
    def __init__(self, name, layer):
        super().__init__(name, layer, size=(W, H), font=F)

    def write(self, index):
        return super().write(index, OUT)


def cell_icon(f, x, y, color, kind=0, s=1.0):
    """Tiny cell glyphs used along heatmap axes."""
    if kind == 0:
        f.ellipse(x, y, 4 * s, 2.3 * s, color)
        f.circle(x, y, 1.1 * s, fill='#fff')
    elif kind == 1:
        f.circle(x, y, 2.6 * s, fill=color)
        f.circle(x, y, 1.0 * s, fill='#1a1a1a')
    elif kind == 2:
        pts = []
        for i in range(10):
            r = (3.2 if i % 2 == 0 else 1.4) * s
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(f'{x + r * math.cos(a):.2f},{y + r * math.sin(a):.2f}')
        f.add(f'<polygon id="{f.uid("g")}" points="{" ".join(pts)}" fill="{color}"/>')
    else:
        f.ellipse(x, y, 4.5 * s, 1.5 * s, color)


rng = random.Random(7)

# ===================================================================== 01 frame
def frame():
    f = Frag('frame', 'Frame')
    f.text(28, 57, 'Figures', size=17, weight='bold', fill='#000')
    f.rect(28, 74, 144, 613, stroke='#6cc3ec', sw=1.2)
    f.rect(193, 74, 197, 613, stroke='#f6b98c', sw=1.2)
    f.rect(400, 74, 322, 613, stroke='#8fd49b', sw=1.2)
    f.text(100, 97, 'Input', size=18, anchor='middle', fill='#2b9fdc')
    f.text(561, 97, 'Output', size=19, anchor='middle', fill='#55b85f', weight='bold')
    for x in (177, 392):
        f.path(f'M{x},{363} h6 v-3 l5,5 l-5,5 v-3 h-6 Z', fill='#8c8c8c')
    return f


# ===================================================================== 02 input: single cell
def input_cells():
    f = Frag('input-cells', 'Input')
    header(f, 30, 140, 104, 29, '#a9dbf3', ['Single-cell data', '(Steps 1-2; 30-31)'])
    f.text(100, 143, 'Expression profile', size=7, anchor='middle', fill='#111', weight='bold')
    pal = ['#2a7fc1', '#d7263d', '#5fbfa0', '#f5d76e', '#f39c5a', '#a8d5a2', '#e06c75', '#7fb3d5']
    weights = [5, 3, 3, 2, 2, 2, 1, 2]
    grid = [[rng.choices(pal, weights)[0] for _ in range(12)] for _ in range(10)]
    f.heat(46, 147, 12, 10, 10, 8.4, grid)
    f.text(41, 190, 'Genes', size=7, anchor='middle', fill='#777', rot=-90)
    kinds = [0, 2, 3, 1, 1, 0, 2, 1, 1, 0, 1, 3]
    cols = [RED, '#c08a3e', PURPLE, GREEN, PURPLE, '#e88fb0', '#c08a3e', GREEN, GREEN, RED, GREEN, BLUE]
    for i in range(12):
        cell_icon(f, 51 + i * 10, 238, cols[i], kinds[i], 0.8)
    f.text(104, 251, 'Cells', size=7, anchor='middle', fill='#777')
    f.rect(29, 259, 142, 54, fill='#ececec')
    f.rect(45, 267, 118, 11, fill='#fff', stroke='#555', sw=0.6)
    f.rect(45, 282, 118, 11, fill='#fff', stroke='#555', sw=0.6)
    f.text(104, 275.5, 'x coordinates', size=7, anchor='middle')
    f.text(104, 290.5, 'y coordinates', size=7, anchor='middle')
    f.text(100, 306, 'Spatial location (optional)', size=7, anchor='middle')
    return f


# ===================================================================== 03 input: LR database
def input_db():
    f = Frag('input-db', 'Input')
    header(f, 30, 140, 325, 28, '#a9dbf3', ['Ligand-receptor database', '(Step 3; 32)'])
    # membrane
    f.rect(36, 437, 131, 12, fill='#f6e7a8')
    f.line(36, 437, 167, 437, '#222', 1.1)
    f.line(36, 449, 167, 449, '#222', 1.1)
    # receptors (outlined tubes)
    g1, g2 = '#2e8b57', '#8cc63f'
    tube(f, [((80, 410), (79, 432), (76, 470), (78, 505)),
             ((78, 505), (79, 524), (92, 524), (92, 505)),
             ((92, 505), (92, 470), (90, 440), (93, 412))], 3.0, g1)
    tube(f, [((121, 410), (122, 432), (125, 470), (123, 505)),
             ((123, 505), (122, 524), (109, 524), (109, 505)),
             ((109, 505), (109, 470), (111, 440), (108, 412))], 3.0, g2)
    # ligand binding cups and ligands
    f.path('M71,405 Q80,418 89,405', stroke=g1, sw=1.2)
    f.path('M113,405 Q122,418 131,405', stroke=g2, sw=1.2)
    f.ellipse(80, 401, 6, 7.5, '#1f6fb5', rot=15)
    f.ellipse(121, 401, 6, 7.5, '#3aa7e0', rot=-15)
    f.text(100, 388, 'Ligands', size=7.5, anchor='middle', fill='#1f6fb5', italic=True)
    # agonist / antagonist
    f.text(49, 379, 'Agonist', size=7.5, anchor='middle', fill='#f08a24', italic=True)
    f.path('M57,384 C60,392 70,394 72,386 C68,389 63,386 64,381 Z', fill='#f08a24')
    f.text(146, 379, 'Antagonist', size=7.5, anchor='middle', fill='#e32b2b', italic=True)
    f.path('M134,388 C136,396 146,397 148,388 C144,392 138,391 137,385 Z', fill='#e32b2b')
    # co-receptors
    f.rect(40, 403, 18, 72, stroke='#ef4b4b', sw=0.9)
    f.text(47, 439, 'Co-inhibitory', size=6.5, anchor='middle', fill='#ef4b4b', italic=True, rot=-90)
    f.text(55, 439, 'Receptor', size=6.5, anchor='middle', fill='#ef4b4b', italic=True, rot=-90)
    f.rect(145, 403, 18, 72, stroke='#f39c4a', sw=0.9)
    f.text(152, 439, 'Co-stimulatory', size=6.5, anchor='middle', fill='#f39c4a', italic=True, rot=-90)
    f.text(160, 439, 'Receptor', size=6.5, anchor='middle', fill='#f39c4a', italic=True, rot=-90)
    f.text(70, 472, 'Subunit 1', size=7, anchor='middle', fill=g1, rot=-90)
    f.text(134, 472, 'Subunit 2', size=7, anchor='middle', fill=g2, rot=-90)
    f.text(100, 540, 'Receptors', size=7.5, anchor='middle', fill='#3aa655', italic=True)
    # CellChatDB wordmark
    f.rich(100, 567, [('Cell', {'fill': '#f05a6e'}), ('Chat', {'fill': '#b07cc6'}), ('DB', {'fill': '#3aa7e0'})],
           size=16, anchor='middle')
    f.text(100, 580, '(~3,300 L-R pairs)', size=7.5, anchor='middle')
    # pie 1
    parts = [(0.38, '#ef6f6c'), (0.30, '#7aaa3a'), (0.20, '#2bb5b8'), (0.12, '#b07cc6')]
    a = -math.pi / 2 - 0.12 * 2 * math.pi
    order = [(0.12, '#b07cc6'), (0.20, '#2bb5b8'), (0.30, '#7aaa3a'), (0.38, '#ef6f6c')]
    a = -math.pi / 2 - 0.12 * math.pi
    for frac, col in order:
        f.wedge(56, 612, 17, a, a + frac * 2 * math.pi, col)
        a += frac * 2 * math.pi
    f.text(57, 601, '12%', size=5.5, anchor='middle')
    f.text(65, 613, '20%', size=5.5, anchor='middle')
    f.text(56, 624, '30%', size=5.5, anchor='middle')
    f.text(45, 614, '38%', size=5.5, anchor='middle')
    for i, (lab, col) in enumerate([('Secreted Signaling', '#ef6f6c'), ('ECM−Receptor', '#b07cc6'),
                                     ('Cell−Cell Contact', '#2bb5b8'), ('Non-protein Signaling', '#7aaa3a')]):
        f.rect(80, 594 + i * 10.5, 6, 6, fill=col)
        f.text(89, 600 + i * 10.5, lab, size=6.5)
    # pie 2
    f.wedge(56, 670, 17, -math.pi / 2, -math.pi / 2 + 0.41 * 2 * math.pi, '#22b5b0')
    f.wedge(56, 670, 17, -math.pi / 2 + 0.41 * 2 * math.pi, 1.5 * math.pi, '#c38fc9')
    f.text(65, 668, '41%', size=5.5, anchor='middle')
    f.text(47, 676, '59%', size=5.5, anchor='middle')
    f.rect(80, 661, 6, 6, fill='#c38fc9')
    f.text(89, 667, 'Heterodimers', size=6.5)
    f.rect(80, 672, 6, 6, fill='#22b5b0')
    f.text(89, 678, 'Others', size=6.5)
    return f


# ===================================================================== 04 cellchat modeling
def mid_model():
    f = Frag('cc-model', 'CellChat')
    # logo cells + wordmark
    f.path('M232,94 C226,86 232,78 240,80 C246,74 256,80 252,88 C256,96 246,100 240,97 C236,100 230,99 232,94 Z', fill='#1f6fb5')
    f.circle(241, 88, 2.4, fill='#0d3b66')
    f.ellipse(258, 83, 7, 5, '#9fd3f0')
    f.ellipse(272, 92, 8, 5, '#3c9a5a', rot=-10)
    letters = [('C', '#f05a6e'), ('e', '#f2708a'), ('l', '#f285a6'), ('l', '#e98ac0'),
               ('C', '#c58ad8'), ('h', '#a993e0'), ('a', '#8ea0e6'), ('t', '#70b0e8')]
    f.rich(287, 96, [(c, {'fill': col}) for c, col in letters], size=16)
    header(f, 195, 193, 102, 30, '#f8cbad', ['Cellular communication modeling', '(Steps 4-8; 33-34)'])
    f.text(242, 145, 'Law of Mass Action', size=7, anchor='middle')
    f.text(346, 145, 'Statistical analysis', size=7, anchor='middle')
    # mass action schematic
    f.ellipse(205, 177, 6, 8, '#3aa7e0')
    f.text(209, 189, 'L', size=6, italic=True, weight='bold')
    f.text(216, 181, '+', size=12, weight='bold')
    for cx, lab in ((232, 'R'), (282, 'LR')):
        f.path(f'M{cx - 4},{168} q4,6 8,0', stroke='#3c9a5a', sw=1.2)
        f.path(f'M{cx - 2},{171} v22 M{cx + 2},{171} v22', stroke='#3c9a5a', sw=1.6)
        f.text(cx + 4, 192, lab, size=6, italic=True, weight='bold')
    f.ellipse(282, 162, 4.5, 5.5, '#3aa7e0')
    f.arrow(243, 178, 270, 178, '#111', 1)
    f.text(255, 186, 'K', size=5)
    f.text(260, 188, '1', size=3.5)
    f.text(233, 153, 'AG', size=6, italic=True, weight='bold')
    f.path('M244,150 c3,5 9,5 10,0 c-3,2 -7,1 -6,-3 Z', fill='#f08a24')
    f.arrow(248, 156, 255, 172, '#111', 0.8, 2.5)
    f.text(247, 166, 'K', size=5)
    f.text(251, 167.5, '2', size=3.5)
    f.text(282, 153, 'AN', size=6, italic=True, weight='bold')
    f.path('M270,150 c2,5 8,5 9,0 c-2,2 -6,2 -6,-2 Z', fill='#e32b2b')
    f.line(272, 157, 264, 172, '#111', 0.8)
    f.line(261.5, 170.5, 266.5, 173.5, '#111', 1)
    f.text(275, 166, 'K', size=5)
    f.text(279, 167.5, '3', size=3.5)
    f.rich(198, 207, [('K', {}), ('1', {'shift': 'sub', 'size': 3.5}), ('[L][R]', {'fill': '#3aa7e0'}), (';  ', {})], size=5)
    f.text(240, 203.5, '[AG]', size=5, anchor='middle', fill='#f08a24')
    f.line(228, 205, 252, 205, '#111', 0.4)
    f.rich(240, 210.5, [('K', {}), ('2', {'shift': 'sub', 'size': 3.5}), (' + ', {}), ('[AG]', {'fill': '#f08a24'})], size=5, anchor='middle')
    f.text(256, 207, ';', size=5)
    f.rich(272, 203.5, [('K', {}), ('3', {'shift': 'sub', 'size': 3.5})], size=5, anchor='middle')
    f.line(260, 205, 284, 205, '#111', 0.4)
    f.rich(272, 210.5, [('K', {}), ('3', {'shift': 'sub', 'size': 3.5}), (' + ', {}), ('[AN]', {'fill': '#e32b2b'})], size=5, anchor='middle')
    # statistical analysis
    f.line(306, 151, 306, 209, '#111', 0.8)
    f.line(306, 209, 386, 209, '#111', 0.8)
    f.path('M366,190 C370,200 376,205 384,207 L384,209 L366,209 Z', fill='#3aa655')
    f.path('M309,207 C318,200 320,160 330,154 C336,150 342,160 348,158 C356,156 360,182 366,190 C370,200 376,205 384,207',
           stroke='#111', sw=0.9)
    # 3D array
    f.text(290, 226, '3D communication probability array', size=7, anchor='middle')
    reds = ['#fde0dd', '#fcbba1', '#f4a582', '#e34a33', '#b30000', '#7f0000', None]
    back = [[rng.choice(reds[:5] + [None, None]) for _ in range(5)] for _ in range(6)]
    back[0][1] = '#7f0000'
    f.heat(281, 233, 5, 6, 10, 8.5, back)
    for (x1, y1), (x2, y2) in (((222, 268), (281, 233)), ((275, 268), (331, 233)),
                               ((275, 320), (331, 284)), ((222, 320), (281, 284))):
        f.line(x1, y1, x2, y2, '#9a9a9a', 0.5)
    front = [[rng.choice(reds[:6] + [None]) for _ in range(5)] for _ in range(6)]
    f.rect(222, 268, 53, 52, fill='#fff', stroke='#ddd', sw=0.4)
    f.heat(222, 268, 5, 6, 10.6, 8.7, front)
    for i, (col, k) in enumerate([(RED, 0), (BLUE, 3), (GREEN, 1), (PURPLE, 1), ('#c08a3e', 2), (PINK, 3)]):
        cell_icon(f, 215, 272 + i * 8.7, col, k, 0.7)
        cell_icon(f, 227 + i * 9, 325, col, k, 0.7)
    f.text(207, 294, 'Sources', size=7.5, anchor='middle', fill='#333', rot=-90)
    f.text(248, 336, 'Targets', size=7.5, anchor='middle', fill='#333')
    f.text(300, 316, '......', size=7, fill='#555')
    f.text(334, 318, 'LR pairs', size=7.5, anchor='middle', fill='#333', rot=-32)
    return f


# ===================================================================== 05 cellchat network
def mid_network():
    f = Frag('cc-network', 'CellChat')
    header(f, 195, 193, 347, 33, '#f8cbad', ['Communication network modeling', '(Steps 12-15)'], size=10.5)
    f.text(291, 393, 'Social network theory and metrics', size=7.5, anchor='middle')
    gray = '#7a7a7a'

    def star(cx, cy, col, inward):
        for dx, dy in ((-11, -10), (11, -10), (-11, 10), (11, 10)):
            if inward:
                f.arrow(cx + dx, cy + dy, cx + dx * 0.35, cy + dy * 0.35, '#111', 0.7, 2)
            else:
                f.arrow(cx + dx * 0.3, cy + dy * 0.3, cx + dx * 0.85, cy + dy * 0.85, '#111', 0.7, 2)
            f.circle(cx + dx, cy + dy, 3, fill=gray)
        f.circle(cx, cy, 3.2, fill=col)

    def chain(cx, cy, col):
        nodes = [(cx - 15, cy - 8), (cx - 6, cy - 13), (cx - 15, cy + 7), (cx + 15, cy - 13), (cx + 15, cy + 7)]
        f.line(cx - 15, cy - 8, cx - 15, cy + 7, '#111', 0.7)
        f.line(cx - 15, cy - 8, cx - 6, cy - 13, '#111', 0.7)
        f.arrow(cx - 6, cy - 13, cx - 3, cy - 3, '#111', 0.7, 2)
        f.arrow(cx - 15, cy + 7, cx - 3, cy + 1, '#111', 0.7, 2)
        f.arrow(cx + 3, cy, cx + 12, cy + 5, '#111', 0.7, 2)
        f.arrow(cx + 2, cy - 2, cx + 12, cy - 11, '#111', 0.7, 2)
        f.line(cx + 15, cy - 13, cx + 15, cy + 7, '#111', 0.7)
        for x, y in nodes:
            f.circle(x, y, 3, fill=gray)
        f.circle(cx, cy, 3.2, fill=col)

    f.text(212, 409, 'Sender', size=7.5, anchor='middle', fill='#b39ddb')
    star(212, 428, '#b39ddb', False)
    f.text(270, 409, 'Mediator', size=7.5, anchor='middle', fill='#e36ea6')
    chain(270, 430, '#e36ea6')
    f.text(212, 452, 'Receiver', size=7.5, anchor='middle', fill='#f39c12')
    star(214, 472, '#f39c12', True)
    f.text(272, 452, 'Influencer', size=7.5, anchor='middle', fill='#d4ac0d')
    chain(272, 474, '#d4ac0d')
    f.path('M298,446 h6 v-3 l5,5 l-5,5 v-3 h-6 Z', fill='#8c8c8c')
    # role matrix
    labs = [('Influencer', '#d4ac0d'), ('Mediator', '#e36ea6'), ('Receiver', '#f39c12'), ('Sender', '#b39ddb')]
    for i, (s, col) in enumerate(labs):
        f.text(329.5 + i * 10.5, 449, s, size=7, anchor='start', fill=col, rot=-90)
    stripe = [RED, BLUE, '#ffffff', GREEN, PURPLE, ORANGE]
    for i, col in enumerate(stripe):
        f.rect(318, 452 + i * 6, 3, 6, fill=col)
    mat = [['#ffffff', '#3cb371', '#ffffff', '#145a32'],
           ['#ffffff', '#ffffff', '#145a32', '#ffffff'],
           ['#ffffff', '#ffffff', '#d5efe3', '#d5efe3'],
           ['#ffffff', '#ffffff', '#3cb371', '#ffffff'],
           ['#ffffff', '#ffffff', '#ffffff', '#ffffff'],
           ['#145a32', '#ffffff', '#145a32', '#ffffff']]
    f.rect(322, 452, 42, 36, fill='#fff', stroke='#ccc', sw=0.4)
    f.heat(322, 452, 4, 6, 10.5, 6, mat)
    # pattern recognition
    f.text(291, 504, 'Pattern recognition', size=7.5, anchor='middle')
    hp = ['#2a7fc1', '#d7263d', '#5fbfa0', '#f5d76e', '#f39c5a']
    m1 = [[rng.choice(hp) for _ in range(4)] for _ in range(8)]
    for i, col in enumerate([RED, BLUE, GREEN, '#5fbfa0', PURPLE, ORANGE, '#c08a3e', PINK]):
        f.rect(209, 516 + i * 5.5, 3, 5.5, fill=col)
    f.heat(213, 516, 4, 8, 9, 5.5, m1)
    f.text(205, 538, 'Cell types', size=6.5, anchor='middle', fill='#555', rot=-90)
    f.text(231, 569, 'Patterns', size=6.5, anchor='middle', fill='#555')
    m2 = [[rng.choice(hp) for _ in range(10)] for _ in range(3)]
    for i, col in enumerate([RED, GREEN, BLUE]):
        f.rect(262, 530 + i * 7, 3, 7, fill=col)
    f.heat(266, 530, 10, 3, 8.4, 7, m2)
    f.text(259, 541, 'Patterns', size=6, anchor='middle', fill='#555', rot=-90)
    f.text(308, 560, 'Signaling', size=6.5, anchor='middle', fill='#555')
    # manifold
    f.text(291, 585, 'Manifold learning and classification', size=7.5, anchor='middle')
    f.arrow(232, 644, 232, 594, '#111', 0.9, 2.5)
    f.arrow(232, 644, 296, 657, '#111', 0.9, 2.5)
    f.arrow(232, 644, 199, 668, '#111', 0.9, 2.5)

    def glyph(cx, cy, s=1):
        cols = [RED, '#3aa7e0', '#f39c12', PINK, PURPLE]
        for k in range(6):
            a, b = rng.uniform(0, 6.3), rng.uniform(0, 6.3)
            f.line(cx + 7 * s * math.cos(a), cy + 7 * s * math.sin(a), cx + 7 * s * math.cos(b), cy + 7 * s * math.sin(b),
                   rng.choice(cols), 0.9)
        for k in range(5):
            a = k * 1.25
            f.circle(cx + 7 * s * math.cos(a), cy + 7 * s * math.sin(a), 1.1, fill=rng.choice(cols))

    for cx, cy, lab, lx, ly in ((207, 614, 'CCL', 206, 602), (238, 606, 'CXCL', 234, 594),
                                (286, 614, 'BMP', 291, 601), (226, 645, 'FGF', 208, 650), (282, 664, 'WNT', 291, 664)):
        glyph(cx, cy)
        f.text(lx, ly, lab, size=6.5, anchor='middle', fill='#333')
    f.circle(282, 629, 1.6, fill='#f39c12')
    f.path('M301,640 h6 v-3 l5,5 l-5,5 v-3 h-6 Z', fill='#8c8c8c')
    f.arrow(320, 668, 320, 598, '#111', 0.9, 2.5)
    f.arrow(320, 668, 384, 668, '#111', 0.9, 2.5)
    for cx, cy, col, lab, lx, ly, anc in ((329, 613, '#5bc0eb', 'CXCL', 330, 603, 'middle'),
                                          (332, 624, '#5bc0eb', 'CCL', 333, 637, 'middle'),
                                          (350, 613, '#f4a582', 'BMP', 356, 608, 'start'),
                                          (361, 641, '#52be80', 'FGF', 366, 641, 'start'),
                                          (357, 653, '#52be80', 'WNT', 361, 661, 'start')):
        f.circle(cx, cy, 4, fill=col)
        f.text(lx, ly, lab, size=6.5, anchor=anc, fill='#333')
    f.text(250, 678, 'High dimensional cell-cell', size=5.8, anchor='middle')
    f.text(250, 685, 'communication networks', size=5.8, anchor='middle')
    f.text(352, 678, 'Reduced dimensional', size=5.8, anchor='middle')
    f.text(352, 685, 'manifold', size=5.8, anchor='middle')
    return f


# ===================================================================== 06 output: circle, hierarchy, chord
def out_vis1():
    f = Frag('out-vis1', 'Output')
    header(f, 402, 318, 102, 30, '#a9dfb0', ['Visualization', '(Steps 9-11; 35)'])
    gray_title(f, 443, 136, 'Circle plot', 52)
    gray_title(f, 550, 136, 'Hierarchy plot', 66)
    gray_title(f, 677, 136, 'Chord diagram', 66)
    pos = {'C1': (474, 196), 'C2': (457, 163), 'C3': (421, 163), 'C4': (405, 196), 'C5': (421, 230), 'C6': (457, 230)}
    edges = [('C1', 'C4', RED, 7, (440, 185)), ('C1', 'C5', RED, 5, (452, 205)), ('C1', 'C6', RED, 3, (462, 210)),
             ('C1', 'C3', RED, 2.5, (447, 178)), ('C2', 'C4', '#6f9fd8', 3, (430, 178)),
             ('C2', 'C5', '#6f9fd8', 2.5, (440, 195)), ('C2', 'C3', '#a8c8ec', 1.5, (440, 158)),
             ('C2', 'C6', '#6f9fd8', 2, (462, 195))]
    for a, b, col, w, c in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        f.path(f'M{x1},{y1} Q{c[0]},{c[1]} {x2},{y2}', stroke=col, sw=w, op=0.75, cap='round')
    for k, (x, y) in pos.items():
        col = CELL[int(k[1]) - 1]
        f.circle(x, y, 6 if k == 'C1' else 2.6, fill=col)
        dx = {'C1': 7, 'C4': -3, 'C3': -6, 'C2': -2, 'C5': -2, 'C6': 3}[k]
        dy = {'C1': -3, 'C4': -5, 'C3': -3, 'C2': -4, 'C5': 9, 'C6': 9}[k]
        f.text(x + dx, y + dy, k, size=7, anchor='middle')
    # hierarchy plot
    def half(x0, title, src_l, src_r, col_l, col_r, rows_l, rows_r, links):
        f.text(x0 + 21, 154, title, size=5.5, anchor='middle')
        f.path(f'M{x0 - 2},{160} v-3 h46 v3 M{x0 + 21},157 v-1.5', stroke='#111', sw=0.5)
        f.text(x0 + 0, 168, src_l[0], size=5.3, anchor='middle', fill=col_l)
        f.text(x0 + 0, 175, 'Source', size=5.3, anchor='middle', fill=col_l)
        f.text(x0 + 21, 175, 'Target', size=5.3, anchor='middle', fill='#111')
        f.text(x0 + 42, 168, src_r[0], size=5.3, anchor='middle', fill=col_r)
        f.text(x0 + 42, 175, 'Source', size=5.3, anchor='middle', fill=col_r)
        f.line(x0 - 6, 179, x0 + 19, 179, col_l, 0.8)
        f.line(x0 + 23, 179, x0 + 48, 179, col_r, 0.8)
        f.path(f'M{x0 + 19},176.5 l2.5,2.5 l-2.5,2.5 Z', fill=col_l)
        f.path(f'M{x0 + 23},176.5 l-2.5,2.5 l2.5,2.5 Z', fill=col_r)
        for (sx, sy, tx, ty, col, w) in links:
            f.line(sx, sy, tx, ty, col, w)
        for i, (lab, col, r) in enumerate(rows_l):
            y = 188 + i * 24
            f.circle(x0, y, r, fill=col)
            f.text(x0 - 9, y + 2.5, lab, size=6.5, anchor='end')
            f.circle(x0 + 21, y, r * 0.75, fill='#fff', stroke=col, sw=1.4)
        for i, (lab, col, r) in enumerate(rows_r):
            y = 188 + i * 24
            f.circle(x0 + 42, y, r, fill=col)
            f.text(x0 + 47, y + 2.5, lab, size=6.5)

    half(501, 'Signaling to C1/C2/C3', ('Autocrine',), ('Paracrine',), '#d6338c', '#16a085',
         [('C1', RED, 4.5), ('C2', BLUE, 2.2), ('C3', GREEN, 1.8)],
         [('C4', PURPLE, 1.8), ('C5', ORANGE, 1.8), ('C6', PINK, 3)],
         [(501, 188, 522, 236, RED, 1.2), (501, 212, 522, 236, '#6f9fd8', 0.8)])
    half(579, 'Signaling to C4/C5/C6', ('Paracrine',), ('Autocrine',), '#16a085', '#d6338c',
         [('C1', RED, 4.5), ('C2', BLUE, 2.2), ('C3', GREEN, 1.8)],
         [('C4', PURPLE, 1.8), ('C5', ORANGE, 1.8), ('C6', PINK, 3)],
         [(579, 188, 600, 188, RED, 5), (579, 188, 600, 236, RED, 4), (579, 188, 600, 212, '#f19c9c', 2),
          (579, 212, 600, 188, '#6f9fd8', 1.5), (579, 212, 600, 236, '#6f9fd8', 1), (579, 236, 600, 212, '#6f9fd8', 0.8)])
    # chord diagram
    cx, cy, R = 677, 194, 36
    arcs = [('C5', ORANGE, -125, -62), ('C6', PINK, -58, -30), ('C1', RED, -26, 40), ('C2', BLUE, 44, 135),
            ('C3', GREEN, 139, 205), ('C4', PURPLE, 209, 231)]

    def pt(deg, r=R):
        a = math.radians(deg)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    def ribbon(a0, a1, b0, b1, col):
        p0, p1, q0, q1 = pt(a0), pt(a1), pt(b0), pt(b1)
        f.path(f'M{p0[0]:.2f},{p0[1]:.2f} A{R},{R} 0 0 1 {p1[0]:.2f},{p1[1]:.2f} '
               f'Q{cx},{cy} {q0[0]:.2f},{q0[1]:.2f} A{R},{R} 0 0 1 {q1[0]:.2f},{q1[1]:.2f} '
               f'Q{cx},{cy} {p0[0]:.2f},{p0[1]:.2f} Z', fill=col, op=0.75)

    ribbon(-20, 30, 150, 200, '#ec6b6b')
    ribbon(-110, -70, 60, 100, '#ec6b6b')
    ribbon(160, 225, -120, -90, '#ec6b6b')
    ribbon(-55, -32, 100, 130, '#6fa3d8')
    ribbon(32, 40, 205, 228, '#6fa3d8')
    ribbon(45, 58, 135, 140, '#6fa3d8')
    for lab, col, a0, a1 in arcs:
        p0, p1 = pt(a0, R + 3), pt(a1, R + 3)
        large = 1 if a1 - a0 > 180 else 0
        f.path(f'M{p0[0]:.2f},{p0[1]:.2f} A{R + 3},{R + 3} 0 {large} 1 {p1[0]:.2f},{p1[1]:.2f}', stroke=col, sw=2.6)
        mid = (a0 + a1) / 2
        lx, ly = pt(mid, R + 8)
        rot = mid - 90 if 0 < mid < 180 else mid + 90
        a = math.radians(mid)
        f.text(lx + 2.4 * math.cos(a), ly + 2.4 * math.sin(a), lab, size=7, anchor='middle', rot=rot)
    return f


# ===================================================================== 07 output: spatial, heatmap, bubble
def out_vis2():
    f = Frag('out-vis2', 'Output')
    gray_title(f, 443, 251, 'Spatial plot', 52)
    gray_title(f, 546, 251, 'Heatmap', 44)
    gray_title(f, 677, 251, 'Bubble plot', 52)
    # spatial tissue map: base red tissue + regions
    f.path('M404,273 C430,268 470,270 488,274 L489,350 C470,356 430,354 403,352 Z', fill='#e8474c')
    f.path('M404,273 C420,268 440,270 446,272 C444,282 436,288 428,288 C418,292 410,290 404,294 Z', fill='#3cae55')
    f.path('M446,272 C466,270 480,271 488,274 L488,300 C478,302 470,298 462,300 C454,296 450,286 446,272 Z', fill='#d88a2c')
    f.path('M403,322 C418,318 432,320 440,330 C444,340 440,350 436,354 L403,352 Z', fill='#4a86c5')
    f.path('M440,334 C454,330 470,332 486,336 L488,350 C470,356 452,356 438,354 C440,346 440,340 440,334 Z', fill='#f29bd0')
    f.path('M470,300 C478,296 488,302 486,310 C484,318 472,320 466,312 C462,306 466,302 470,300 Z', fill='#8e5ea8')
    f.path('M408,284 C420,284 420,300 408,300 Z', fill='#ffffff', op=0.0)
    f.path('M410,301 C420,300 430,304 438,302 L438,306 C430,308 418,306 410,306 Z', fill='#f6f6f6')
    f.circle(412, 281, 5, fill='#1d6b33')
    f.circle(412, 281, 2.5, fill='#7ed191')
    f.ellipse(446, 315, 7, 3.5, '#f2b6b6')
    f.ellipse(475, 309, 4.5, 3.5, '#5b2c6f')
    f.ellipse(424, 339, 7, 2.5, '#1f4e79')
    f.arrow(441, 313, 413, 287, '#111', 1.4, 3, curve=(420, 300))
    f.arrow(450, 312, 466, 284, '#111', 1.4, 3, curve=(462, 300))
    f.arrow(453, 315, 468, 309, '#111', 1.6, 3.5)
    f.arrow(441, 318, 424, 336, '#111', 1.4, 3, curve=(428, 322))
    f.arrow(430, 343, 464, 344, '#111', 1.6, 3.5, curve=(448, 354))
    # heatmap
    top = [(PURPLE, 15), (ORANGE, 12), (GREEN, 5), (BLUE, 1), (RED, 0.8), (PINK, 8)]
    for i, (col, h) in enumerate(top):
        f.rect(526 + i * 9.6, 281 - h, 7, h, fill=col)
    for i, col in enumerate(CELL):
        f.rect(516, 283 + i * 11, 3, 11, fill=col)
        f.rect(521 + i * 11, 348, 11, 3, fill=col)
    grid = [[None] * 6 for _ in range(6)]
    grid[0][3:6] = ['#fbd3c9', '#fcbba1', '#fde0dd']
    grid[1] = [None, None, '#fde0dd', '#7f0000', '#cb181d', '#ef3b2c']
    grid[2] = [None, None, None, '#fc9272', '#fcae91', '#fde0dd']
    f.heat(521, 283, 6, 6, 11, 11, [[c for c in row] for row in grid])
    f.rect(521, 283, 66, 66, fill='none', stroke='#aaa', sw=0.3)
    for i, (col, w) in enumerate([(RED, 11), (BLUE, 7), ('#ffffff', 0)]):
        if w:
            f.rect(589, 284 + i * 11, w, 7, fill=col)
    f.text(510, 316, 'Sources (Senders)', size=6.5, anchor='middle', fill='#333', rot=-90)
    f.text(554, 361, 'Targets (Receivers)', size=6.5, anchor='middle', fill='#333')
    # bubble plot
    f.rect(638, 266, 82, 75, stroke='#111', sw=1.2)
    rows = ['L1 - R1', 'L1 - R2', 'L2 - R1', 'L2 - R3', 'L3 - R4', 'L5 - R6']
    xs = [651, 665, 680, 695, 710]
    ys = [274, 285, 296, 307, 318, 329]
    for y, lab in zip(ys, rows):
        f.text(632, y + 2.5, lab, size=6.5, anchor='end', italic=True)
    for x in xs:
        f.line(x, 267, x, 340, '#eeeeee', 0.4)
    bubbles = [(1, 0, '#1aa38a', 1.4), (2, 0, '#a3123a', 3.2), (3, 0, '#e8792a', 3.2),
               (1, 1, '#a3123a', 3.2), (2, 1, '#a3123a', 3.2), (3, 1, '#e8792a', 1.6),
               (0, 2, '#5a3d9a', 3.2),
               (1, 3, '#2a9fa0', 3.2), (2, 3, '#e8452a', 4), (3, 3, '#f4a24a', 3.2), (4, 3, '#b9dc7b', 3.4),
               (1, 4, '#2a7fb8', 3.2), (2, 4, '#2a9fa0', 3.2), (1, 5, '#2a7fb8', 3.2), (2, 5, '#2a7fb8', 3.2)]
    for c, r, col, rr in bubbles:
        f.circle(xs[c], ys[r], rr, fill=col)
    for x, lab in zip(xs, ['C1 -> C2', 'C1 -> C3', 'C1 -> C4', 'C1 -> C5', 'C1 -> C6']):
        f.text(x + 2, 346, lab, size=6.5, anchor='end', rot=-50)
    return f


# ===================================================================== 08 quantitative: roles & patterns
def out_quant1():
    f = Frag('out-quant1', 'Output')
    header(f, 402, 318, 373, 31, '#a9dfb0', ['Quantitative analysis', '(Steps 12-29)'])
    f.rect(404, 409, 170, 29, fill='#ebebeb')
    f.text(489, 421, 'Identification of signaling roles for cells', size=8, anchor='middle')
    f.text(489, 433, 'using network centrality analysis', size=8, anchor='middle')
    f.rect(580, 409, 140, 29, fill='#ebebeb')
    f.text(650, 421, 'Discovery of cell group and', size=8, anchor='middle')
    f.text(650, 433, "signaling’s coordinated behavior", size=8, anchor='middle')
    # centrality scatter
    f.line(411, 445, 411, 532, '#555', 0.7)
    f.line(411, 532, 488, 532, '#555', 0.7)
    for x, y, r, col, lab, lx in ((457, 448, 5.5, PURPLE, 'C4', 465), (429, 464, 2.8, ORANGE, 'C5', 434),
                                  (459, 493, 4, PINK, 'C6', 466), (414, 512, 2.4, GREEN, 'C3', 419),
                                  (439, 527, 4.5, BLUE, 'C2', 446), (477, 527, 4.5, RED, 'C1', 474)):
        f.circle(x, y, r, fill=col)
        f.text(lx, y + 2.5 if lab not in ('C1',) else y - 6, lab, size=7, fill=col)
    f.text(447, 540, 'Outgoing centrality score', size=6.5, anchor='middle', fill='#333')
    f.text(406, 488, 'Incoming centrality score', size=6.5, anchor='middle', fill='#333', rot=-90)
    # signaling heatmap
    tops = [(RED, 9), (BLUE, 4), (GREEN, 8), (PURPLE, 7), (ORANGE, 1), (PINK, 8)]
    for i, (col, h) in enumerate(tops):
        f.rect(500 + i * 9.5, 458 - h, 6.5, h, fill=col)
    gm = [[None, None, '#145a32', None, None, None],
          ['#145a32', None, '#1e8449', None, None, None],
          ['#e8f6f0', '#d1f0e4', '#5fbfa0', '#d1f0e4', '#e8f6f0', '#e8f6f0'],
          [None, None, None, None, '#1e8449', None],
          ['#1e8449', '#3cb371', None, None, None, None],
          [None, None, None, None, None, '#145a32'],
          ['#5fbfa0', None, None, None, None, None]]
    f.heat(498, 461, 6, 7, 9.5, 9.5, gm)
    for i in range(6):
        f.rect(498 + i * 9.5, 528, 9.5, 3, fill=CELL[i])
    for i, w in enumerate([3, 8, 10, 4, 7, 5, 3]):
        f.rect(560, 463 + i * 9.5, w, 5, fill='#7a7a7a')
    f.text(494, 494, 'Signaling', size=6.5, anchor='middle', fill='#333', rot=-90)
    f.text(528, 541, 'Cell groups', size=6.5, anchor='middle', fill='#333')
    # alluvial / river plot
    ys = [444 + i * 14.5 for i in range(7)]
    gx, p1x, p2x, sx = 595, 637, 663, 703
    p1 = [('P1', '#f4a3a3', RED, 444, 486), ('P2', '#8fd49b', GREEN, 486, 516), ('P3', '#a9c4ea', BLUE, 516, 531)]
    p2 = [('P1', '#f4a3a3', RED, 444, 478), ('P2', '#8fd49b', GREEN, 478, 516), ('P3', '#a9c4ea', BLUE, 516, 531)]
    flows = [(0, 0, '#f4a3a3'), (1, 0, '#f4a3a3'), (2, 1, '#8fd49b'), (3, 1, '#8fd49b'), (4, 1, '#8fd49b'), (5, 2, '#a9c4ea'),
             (2, 0, '#f4a3a3')]
    slots = {}
    for g, p, col in flows:
        slots.setdefault(p, []).append(g)
    for g, p, col in flows:
        y0, y1 = ys[g] + 1, ys[g + 1] - 1
        members = sorted(slots[p])
        a, b = p1[p][3], p1[p][4]
        h = (b - a) / len(members)
        q0 = a + members.index(g) * h + 0.5
        q1 = q0 + h - 1
        f.path(f'M{gx + 15},{y0:.2f} C{625},{y0:.2f} {625},{q0:.2f} {p1x},{q0:.2f} L{p1x},{q1:.2f} '
               f'C{625},{q1:.2f} {625},{y1:.2f} {gx + 15},{y1:.2f} Z', fill=col, op=0.45)
    sig = ['FGF', 'VEGF', 'CCL', 'CXCL', 'CSF', 'TNF', 'CD40', 'WNT', 'GAS', 'TGFb']
    sy = [444 + i * 8.7 for i in range(11)]
    sflows = [(0, 0), (1, 0), (2, 1), (3, 0), (4, 1), (5, 1), (6, 0), (7, 1), (8, 2), (9, 2)]
    for s, p in sflows:
        name, light, _, a, b = p2[p]
        q0 = a + (b - a) * (0.15 + 0.2 * (s % 3))
        q1 = q0 + 6
        y0, y1 = sy[s] + 1, sy[s + 1] - 1
        f.path(f'M{p2x + 17},{q0:.2f} C{690},{q0:.2f} {690},{y0:.2f} {sx},{y0:.2f} L{sx},{y1:.2f} '
               f'C{690},{y1:.2f} {690},{q1:.2f} {p2x + 17},{q1:.2f} Z', fill=light, op=0.45)
    for i, col in enumerate(CELL):
        f.rect(gx, ys[i], 15, 14.5, fill=col, stroke='#555', sw=0.4)
        f.text(gx + 7.5, ys[i] + 9.7, f'C{i + 1}', size=6.5, anchor='middle')
    for x, col in ((p1x, p1), (p2x, p2)):
        for name, light, dark, a, b in col:
            f.rect(x, a, 17, b - a, fill=light, stroke='#555', sw=0.4)
            f.text(x + 8.5, (a + b) / 2 + 2.3, name, size=6.5, anchor='middle')
    for i, s in enumerate(sig):
        f.rect(sx, sy[i], 15, 8.7, fill='#8c8c8c', stroke='#555', sw=0.4)
        f.text(sx + 7.5, sy[i] + 6.3, s, size=5, anchor='middle', fill='#111')
    f.text(602, 541, 'Cell groups', size=6.5, anchor='middle', fill='#333')
    f.text(645, 541, 'Patterns', size=6.5, anchor='middle', fill='#333')
    f.text(711, 541, 'Signaling', size=6.5, anchor='middle', fill='#333')
    return f


# ===================================================================== 09 quantitative: conditions
def out_quant2():
    f = Frag('out-quant2', 'Output')
    f.rect(404, 547, 316, 36, fill='#ebebeb')
    f.text(562, 557, 'Identification of signaling changes across distinct conditions', size=8, anchor='middle')
    f.text(562, 568, 'using quantitative contrasts and manifold learning', size=8, anchor='middle')
    f.text(562, 580, '(Steps 16-29)', size=8, anchor='middle')
    # bar chart
    f.line(411, 593, 411, 678, '#555', 0.7)
    f.line(411, 678, 440, 678, '#555', 0.7)
    for y in (603, 643):
        f.line(409, y, 411, y, '#555', 0.6)
    f.rect(414, 642, 8, 36, fill=SALMON)
    f.rect(426, 597, 8, 81, fill=TEAL)
    f.text(405, 636, 'Number of interactions', size=6.5, anchor='middle', fill='#333', rot=-90)
    # differential heatmap
    for i, (col, h) in enumerate([(RED, 5), (BLUE, 9), (GREEN, 5), (PURPLE, 7), (ORANGE, 9), (PINK, 5)]):
        f.rect(462 + i * 10.5, 606 - h, 7.5, h, fill=col)
    diff = [[None, None, None, None, None, '#f3c3c3'],
            [None, None, None, None, None, '#e8a3a3'],
            ['#f9e0e0'] * 6,
            ['#2166ac', '#2166ac', '#4393c3', '#92c5de', '#f9e0e0', '#f9e0e0'],
            ['#f9e0e0', '#e8a3a3', '#f9e0e0', '#f3c3c3', '#e8a3a3', '#f3c3c3'],
            ['#f9e0e0', '#f9e0e0', '#f9e0e0', '#e8a3a3', '#d6604d', '#d6604d']]
    f.heat(460, 609, 6, 6, 10.5, 10, diff)
    for i, col in enumerate(CELL):
        f.rect(456, 609 + i * 10, 3, 10, fill=col)
        f.rect(460 + i * 10.5, 670, 10.5, 3, fill=col)
    for i, (col, w) in enumerate([(RED, 6), (BLUE, 8), (GREEN, 5), (PURPLE, 9), (ORANGE, 8), (PINK, 10)]):
        f.rect(526, 610 + i * 10, w, 7, fill=col)
    f.add('<defs><linearGradient id="updown" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b2182b"/>'
          '<stop offset="0.5" stop-color="#ffffff"/><stop offset="1" stop-color="#2166ac"/></linearGradient></defs>')
    f.rect(543, 615, 4, 33, fill='url(#updown)', stroke='#999', sw=0.2)
    f.text(549, 619, 'Up', size=6.5)
    f.text(549, 633, '0', size=6.5)
    f.text(549, 648, 'Down', size=6.5)
    f.text(450, 640, 'Sources (Sender)', size=6.5, anchor='middle', fill='#333', rot=-90)
    f.text(491, 684, 'Targets (Receivers)', size=6.5, anchor='middle', fill='#333')
    # manifold contrast scatter
    f.line(578, 590, 578, 676, '#555', 0.7)
    f.line(578, 676, 663, 676, '#555', 0.7)
    blue, olive, green, salmon = '#4aa8e0', '#a8a23a', '#3fbf8f', '#f07c7c'
    for x, y in ((617, 594), (621, 598), (619, 601), (623, 596)):
        f.circle(x, y, 1.6, stroke=blue, sw=0.6)
    f.path('M624,598 L636,594', stroke=blue, sw=0.5)
    f.text(637, 595, 'CXCL', size=6, fill=blue)
    f.text(624, 613, 'Specific signaling', size=6.5, anchor='middle', fill=blue)
    for x, y in ((651, 620), (654, 624), (650, 627), (656, 628), (653, 631)):
        f.circle(x, y, 1.7, fill=olive)
    f.circle(648, 618, 1.7, stroke=olive, sw=0.6)
    f.text(652, 641, 'Shared', size=6.5, anchor='middle', fill=olive)
    for x, y in ((590, 641), (594, 638), (596, 644), (592, 646), (598, 640)):
        f.circle(x, y, 1.7, fill=green)
    f.path('M598,639 L604,633', stroke=green, sw=0.5)
    f.text(602, 632, 'WNT', size=6, fill=green)
    f.text(594, 660, 'Specific', size=6.5, anchor='middle', fill=green)
    for x, y in ((622, 668), (628, 664), (634, 668), (626, 671), (631, 672), (638, 666)):
        f.circle(x, y, 1.9, fill=salmon, op=0.7)
    for x, y in ((617, 667), (640, 671), (624, 674)):
        f.rect(x - 2, y - 2, 4, 4, stroke=salmon, sw=0.6)
    f.text(637, 659, 'Shared', size=6.5, anchor='middle', fill=salmon)
    f.text(620, 685, 'Dim 1', size=6.5, anchor='middle', fill='#333')
    f.text(574, 633, 'Dim 2', size=6.5, anchor='middle', fill='#333', rot=-90)
    # information flow
    f.rect(679, 588, 6, 5, fill=SALMON)
    f.text(687, 593, 'Normal', size=6.5, fill='#d9534f')
    f.rect(679, 597, 6, 5, fill=TEAL)
    f.text(687, 602, 'Diseased', size=6.5, fill='#17a2a0')
    split = [1.0, 1.0, 0.95, 0.9, 0.75, 0.62, 0.55, 0.45, 0.3, 0.25, 0.2, 0.1, 0.05, 0.0]
    for i, s in enumerate(split):
        y = 607 + i * 5.1
        if s > 0:
            f.rect(677, y, 43 * s, 4.3, fill=SALMON)
        if s < 1:
            f.rect(677 + 43 * s, y, 43 * (1 - s), 4.3, fill=TEAL)
    f.line(677, 605, 677, 679, '#555', 0.6)
    f.text(672, 640, 'Signaling', size=6.5, anchor='middle', fill='#333', rot=-90)
    f.text(698, 687, 'Information flow', size=6.5, anchor='middle', fill='#333')
    return f


if __name__ == '__main__':
    for i, fn in enumerate([frame, input_cells, input_db, mid_model, mid_network, out_vis1, out_vis2, out_quant1, out_quant2], 1):
        print(fn().write(i))
