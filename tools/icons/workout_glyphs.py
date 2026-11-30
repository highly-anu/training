"""The session workout icons' glyphs (data/commons/workout_icons.json).

One family: the app's `kettlebell` (ios/tools/make_kettlebell_symbol.py),
reduced, plus one motion mark that names the lift — a pendulum for the swing,
an arc overhead for the snatch, a hooked arrow for the clean and press, a
stepped floor-to-standing line for the get-up, a down-and-up arrow for the
squat. Objects and marks only, never a human figure (ios/docs/custom-icons.md
§2). Drawn on the 100 grid, y down, every solid clockwise; nonzero fill makes
overlapping solids one shape.

tools/icons/gen_workout_icons.py writes them for every client.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'ios', 'tools'))
from symbol_template import Glyph  # noqa: E402
import make_kettlebell_symbol as _kb  # noqa: E402

BAND = 10.0      # a motion mark's width (custom-icons.md: strokes 9–10 units)


# ── geometry helpers ─────────────────────────────────────────────────────────

def _map(glyph: Glyph, f) -> Glyph:
    """`glyph` with every point passed through `f` (exact for an affine f)."""
    out = Glyph()
    for sp in glyph.subpaths:
        out.subpaths.append({'start': f(sp['start']),
                             'segs': [tuple(f(p) for p in s) for s in sp['segs']]})
    return out


def _signed_area(sp) -> float:
    pts = [sp['start']] + [s[-1] for s in sp['segs']]
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts))) / 2


def _reversed(sp) -> dict:
    """The same subpath walked the other way."""
    pts = [sp['start']] + [s[-1] for s in sp['segs']]
    segs = []
    for i in range(len(sp['segs']) - 1, -1, -1):
        s, end = sp['segs'][i], pts[i]
        segs.append((end,) if len(s) == 1 else (s[1], s[0], end))
    return {'start': pts[-1], 'segs': segs}


def _solid(glyph: Glyph) -> Glyph:
    """Every subpath clockwise on screen (positive area with y down), so a
    primitive is a solid whichever way it was drawn."""
    glyph.subpaths = [sp if _signed_area(sp) > 0 else _reversed(sp) for sp in glyph.subpaths]
    return glyph


def merge(*glyphs: Glyph) -> Glyph:
    out = Glyph()
    for g in glyphs:
        out.subpaths.extend(g.subpaths)
    return out


def bell(cx: float, cy: float, height: float, turn: float = 0.0) -> Glyph:
    """The `kettlebell` glyph, `height` tall, its ink centred on (cx, cy),
    turned `turn` degrees clockwise. Its window stays a hole."""
    base = _kb.kettlebell()
    left, top, right, bottom = base.bounds()
    s = height / (bottom - top)
    mx, my = (left + right) / 2, (top + bottom) / 2
    c, si = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def f(p):
        x, y = (p[0] - mx) * s, (p[1] - my) * s
        return (cx + x * c - y * si, cy + x * si + y * c)
    return _map(base, f)


def arc_band(cx: float, cy: float, r: float, a0: float, a1: float, w: float = BAND,
             round_start: bool = True, round_end: bool = True) -> Glyph:
    """A band of width `w` along the circle (cx, cy, r) from a0 to a1 degrees
    (y down: 0° east, 90° south), its ends rounded unless told otherwise."""
    ro, ri, h = r + w / 2, r - w / 2, w / 2
    sign = 1 if a1 > a0 else -1
    g = Glyph()
    g.move(cx + ro * math.cos(math.radians(a0)), cy + ro * math.sin(math.radians(a0)))
    g.arc(cx, cy, ro, a0, a1)
    ex, ey = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
    if round_end:
        g.arc(ex, ey, h, a1, a1 + 180 * sign)
    else:
        g.line(cx + ri * math.cos(math.radians(a1)), cy + ri * math.sin(math.radians(a1)))
    g.arc(cx, cy, ri, a1, a0)
    sx, sy = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
    if round_start:
        g.arc(sx, sy, h, a0 + 180 * sign, a0 + 360 * sign)
    return _solid(g)


def bar(x0: float, y0: float, x1: float, y1: float, w: float = BAND,
        round_start: bool = True, round_end: bool = True) -> Glyph:
    """A straight band from (x0, y0) to (x1, y1), its ends rounded unless told."""
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    px, py = -uy * w / 2, ux * w / 2
    ang = math.degrees(math.atan2(dy, dx))
    g = Glyph().move(x0 + px, y0 + py).line(x1 + px, y1 + py)
    if round_end:
        g.arc(x1, y1, w / 2, ang + 90, ang - 90)
    else:
        g.line(x1 - px, y1 - py)
    g.line(x0 - px, y0 - py)
    if round_start:
        g.arc(x0, y0, w / 2, ang - 90, ang - 270)
    return _solid(g)


def arrowhead(tx: float, ty: float, direction: float, length: float = 20.0,
              width: float = 24.0) -> Glyph:
    """A filled triangle whose tip is (tx, ty), pointing `direction` degrees."""
    a = math.radians(direction)
    ux, uy = math.cos(a), math.sin(a)
    bx, by = tx - ux * length, ty - uy * length
    px, py = -uy * width / 2, ux * width / 2
    return _solid(Glyph().move(tx, ty).line(bx + px, by + py).line(bx - px, by - py))


def steps(x0: float, y: float, run: float, rise: float, count: int, w: float = BAND) -> Glyph:
    """A staircase line rising left to right: `count` treads of `run`, each
    `rise` above the last, drawn as one band of width `w`."""
    pts = [(x0, y)]
    x, yy = x0, y
    for i in range(count):
        x += run
        pts.append((x, yy))
        if i < count - 1:
            yy -= rise
            pts.append((x, yy))
    # Offset the polyline by ±w/2 with square joins: the outline's upper edge
    # walks left to right, the lower edge back.
    h = w / 2
    upper, lower = [], []
    for i, (px, py) in enumerate(pts):
        if i == 0:
            upper.append((px, py - h)); lower.append((px, py + h))
        elif i == len(pts) - 1:
            upper.append((px, py - h)); lower.append((px, py + h))
        else:
            # A tread end then a riser up: the corner turns left (up).
            prev, nxt = pts[i - 1], pts[i + 1]
            if prev[1] == py and nxt[0] == px:      # tread → riser
                upper.append((px - h, py - h)); lower.append((px + h, py + h))
            else:                                   # riser → tread
                upper.append((px - h, py - h)); lower.append((px + h, py + h))
    g = Glyph().move(*upper[0])
    for p in upper[1:]:
        g.line(*p)
    for p in reversed(lower):
        g.line(*p)
    return _solid(g)


# ── the icons ────────────────────────────────────────────────────────────────

def kettlebell() -> Glyph:
    return _kb.kettlebell()


def swing() -> Glyph:
    """A pendulum: the bell at the top of its swing, out front at chest
    height, and the arc it came up through below it. No arrowhead — the
    swing goes back and forth."""
    return merge(
        bell(66, 26, 48),
        arc_band(40, 40, 28, 175, 60),
    )


def snatch() -> Glyph:
    """The bell overhead at the end of an arc that rises from low behind,
    with an arrowhead: up and over, finishing high."""
    return merge(
        bell(70, 22, 46),
        arc_band(66, 80, 46, 178, 228, round_end=False),
        arrowhead(*_on(66, 80, 46, 240), direction=240 + 90, length=18, width=24),
    )


def clean_press() -> Glyph:
    """A short hook up into the rack, then a straight shaft and an arrowhead
    beside the bell: clean, then press."""
    return merge(
        bell(64, 56, 46),
        arc_band(34, 78, 14, 90, 180, round_end=False, round_start=True),
        bar(20, 78, 20, 26, round_start=False, round_end=False),
        arrowhead(20, 6, -90, length=20, width=26),
    )


def getup() -> Glyph:
    """The bell held up over a stepped line that climbs from the floor to
    standing."""
    return merge(
        bell(64, 24, 44),
        bar(64, 50, 64, 64, round_start=False, round_end=True),
        steps(12, 90, 26, 18, 3),
    )


def squat() -> Glyph:
    """The bell at the chest beside a down-and-up arrow."""
    return merge(
        bell(62, 50, 54),
        bar(18, 30, 18, 70, round_start=False, round_end=False),
        arrowhead(18, 8, -90, length=20, width=26),
        arrowhead(18, 92, 90, length=20, width=26),
    )


# ── implements and places (no bell) ──────────────────────────────────────────

def rrect(x: float, y: float, w: float, h: float, r: float) -> Glyph:
    """A solid rounded rectangle, top-left (x, y)."""
    r = min(r, w / 2, h / 2)
    g = Glyph().move(x + r, y).line(x + w - r, y)
    g.arc(x + w - r, y + r, r, -90, 0).line(x + w, y + h - r)
    g.arc(x + w - r, y + h - r, r, 0, 90).line(x + r, y + h)
    g.arc(x + r, y + h - r, r, 90, 180).line(x, y + r)
    g.arc(x + r, y + r, r, 180, 270)
    return _solid(g)


def disc(cx: float, cy: float, r: float) -> Glyph:
    return _solid(Glyph().move(cx + r, cy).arc(cx, cy, r, 0, 360))


def hole(glyph: Glyph) -> Glyph:
    """`glyph` as a hole: every subpath walked counter-clockwise."""
    glyph = _solid(glyph)
    glyph.subpaths = [_reversed(sp) for sp in glyph.subpaths]
    return glyph


def ring(cx: float, cy: float, r: float, w: float = BAND) -> Glyph:
    """A circle of radius `r` drawn as a band `w` wide."""
    return merge(disc(cx, cy, r + w / 2), hole(disc(cx, cy, r - w / 2)))


def turned(glyph: Glyph, degrees: float, cx: float = 50.0, cy: float = 50.0) -> Glyph:
    c, si = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return _map(glyph, lambda p: (cx + (p[0] - cx) * c - (p[1] - cy) * si, cy + (p[0] - cx) * si + (p[1] - cy) * c))


def barbell() -> Glyph:
    """A bar with two plates a side, the inner the larger."""
    return merge(
        rrect(4, 45, 92, 10, 5),
        rrect(20, 20, 13, 60, 5), rrect(67, 20, 13, 60, 5),
        rrect(9, 31, 9, 38, 4), rrect(82, 31, 9, 38, 4),
    )


def dumbbell() -> Glyph:
    """A short handle between two heads, on the diagonal: at a list row's
    size the barbell's long bar is what tells the two apart."""
    return turned(merge(
        rrect(28, 44, 44, 12, 5),
        rrect(12, 24, 20, 52, 8), rrect(68, 24, 20, 52, 8),
    ), -45)


def rings() -> Glyph:
    """Two rings on their straps, hanging from above the frame."""
    return merge(
        bar(30, 6, 30, 44, round_start=False, round_end=False),
        bar(70, 6, 70, 44, round_start=False, round_end=False),
        ring(30, 66, 17), ring(70, 66, 17),
    )


def jump_rope() -> Glyph:
    """Two handles and the rope's loop below them."""
    return merge(
        rrect(14, 6, 13, 36, 6), rrect(73, 6, 13, 36, 6),
        arc_band(50, 44, 32, 4, 176, w=8),
    )


def pack() -> Glyph:
    """A rucksack: its body, the haul loop on top, a pocket's flap."""
    return merge(
        rrect(20, 24, 60, 70, 16),
        hole(rrect(30, 58, 40, 9, 4)),
        arc_band(50, 26, 13, 180, 360, w=9),
    )


def stopwatch() -> Glyph:
    """A watch with its crown and one hand: work on a clock."""
    return merge(
        ring(50, 58, 31, w=10),
        rrect(42, 6, 16, 9, 3),
        bar(50, 14, 50, 22, w=8, round_start=False, round_end=False),
        bar(50, 58, 50, 40, w=8),
        bar(50, 58, 62, 64, w=8),
    )


def mountain() -> Glyph:
    """Two peaks, the nearer the higher: a long day out, a climb."""
    g = Glyph().move(4, 88).line(38, 22).line(52, 46).line(64, 34).line(96, 88)
    return _solid(g)


def mat() -> Glyph:
    """A mat half unrolled: the roll end-on and the mat on the floor."""
    return merge(
        ring(28, 58, 18, w=13),
        rrect(28, 70, 68, 14, 7),
    )


def belt() -> Glyph:
    """A tied belt: the band, the knot, the two ends hanging."""
    return merge(
        rrect(4, 34, 92, 14, 6),
        rrect(40, 28, 20, 26, 6),
        turned(rrect(36, 50, 12, 40, 5), 18, 42, 50),
        turned(rrect(52, 50, 12, 40, 5), -18, 58, 50),
    )


def _on(cx, cy, r, a):
    return cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))


GLYPHS = {
    'kettlebell': kettlebell,
    'kettlebell.swing': swing,
    'kettlebell.snatch': snatch,
    'kettlebell.clean.press': clean_press,
    'kettlebell.getup': getup,
    'kettlebell.squat': squat,
    'barbell': barbell,
    'dumbbell': dumbbell,
    'rings': rings,
    'jump_rope': jump_rope,
    'pack': pack,
    'stopwatch': stopwatch,
    'mountain': mountain,
    'mat': mat,
    'belt': belt,
}


def normalized_d(glyph: Glyph, box: float = 100.0, height: float = 86.0) -> str:
    """The glyph as an SVG path on a `box` square, its ink `height` tall (or
    as wide, whichever is larger) and centred — the web's and Garmin's form."""
    left, top, right, bottom = glyph.bounds()
    s = height / max(bottom - top, right - left)
    x0 = box / 2 - (left + right) / 2 * s
    y0 = box / 2 - (top + bottom) / 2 * s

    def pt(p):
        return f'{x0 + p[0] * s:.2f} {y0 + p[1] * s:.2f}'
    out = []
    for sp in glyph.subpaths:
        out.append(f'M{pt(sp["start"])}')
        for seg in sp['segs']:
            out.append(f'L{pt(seg[0])}' if len(seg) == 1 else f'C{pt(seg[0])} {pt(seg[1])} {pt(seg[2])}')
        out.append('Z')
    return ''.join(out)
