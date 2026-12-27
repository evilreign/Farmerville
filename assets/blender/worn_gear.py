"""Dusty's gear as the player uses it: boots to wear and lassos to throw, in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/worn_gear.py                      # texture, export, check, shapes, previews
    python assets/blender/worn_gear.py --no-export --previews boots
Options: --no-export  --no-preview  --previews boots,player,lassos

Writes assets/Shops/FarmPack_Worn.glb (pack rules as in upgrade_shops.py: every mesh is
called <Model>__<Part>, the models stand in one row along +X in alphabetical order) and
src/shared/Models/WornShapes.luau, the size and place of every boot mesh.

Gear_Worn_2..6    a pair of boots. FootL/FootR go on the feet and ShaftL/ShaftR on the lower
                  legs, so the ankles bend. Modelled round a Roblox block leg: foot
                  1 x 0.3 x 1, lower leg 1 x 1.2 x 1 on top of it, both centred on the
                  origin, front at Blender -Y. The game stretches them to the player's legs.
                  (Tier 1, Worn Sneakers, is what the avatar already wears.)
Lasso_Rope_1..6   as Lasso_Rope and Lasso_Loop in lasso.py (same size, axes and honda), in
Lasso_Loop_1..6   each lasso's own colours. The strands make one whole turn per stud, so a
                  two-coloured rope still meets end to end.
Lasso_Coil_1..6   the spare rope in the fist: loops hanging in the YZ plane from the binding
                  at the top, where the hand grips.

Tiers 7 and up are in a pack of their own (high_gear.py), which uses the shapes in here.

The boots use the shop's atlas and the ropes assets/textures/Lasso_Tiers.png: one column per
colour, each tiling along the rope.
"""
import argparse
import math
import os
import sys

import bpy  # noqa: I001
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lasso as L  # noqa: E402
import market as K  # noqa: E402
import upgrade_shops as U  # noqa: E402
from market import M, Acc, cyl, prism, sphere, tube  # noqa: E402
from small_assets import srgb, tex_material, tri_count  # noqa: E402

U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_Worn.glb")
SHAPES = os.path.normpath(os.path.join(HERE, "..", "..", "src", "shared", "Models", "WornShapes.luau"))
ROPES = os.path.join(K.TEX, "Lasso_Tiers.png")

# ---------------------------------------------------------------------------
# Rope texture
# ---------------------------------------------------------------------------

# colour, how strongly the fibres show
COLOURS = {
    "old": ((150, 132, 104), 1.25),
    "manila": ((206, 164, 98), 1.0),
    "cream": ((238, 218, 172), 0.8),
    "red": ((186, 50, 42), 0.9),
    "leather": ((132, 78, 44), 0.75),
    "dark": ((70, 42, 30), 0.7),
    "silver": ((178, 188, 204), 0.8),
    "blue": ((44, 72, 140), 0.8),
    "gold": ((244, 190, 62), 0.75),
}
COLUMN = 1024 // len(COLOURS)


def paint_ropes():
    """The hemp of Lasso_Rope.png in every colour, side by side."""
    hemp = Image.open(L.TEX_PATH).convert("L").resize((COLUMN, L.TEX_H), Image.LANCZOS)
    grey = np.asarray(hemp, np.float32)
    grey = (grey / np.percentile(grey, 72))[..., None]
    columns = [np.clip(np.array(c, np.float32) * grey ** k, 0, 255) for c, k in COLOURS.values()]
    Image.fromarray(np.concatenate(columns, 1).astype(np.uint8)).save(ROPES)


def column(*names):
    """The texture columns of a rope's three strands (one name: all the same)."""
    at = [list(COLOURS).index(n) for n in names]
    return lambda strand, u: (at[strand % len(at)] + u) / len(COLOURS)


def rope_mat():
    return bpy.data.materials.get("lasso_tiers") or tex_material("lasso_tiers", ROPES, rough=0.9)


# strands, honda eye, bindings, star on the coil (or a function that adds something else)
LASSOS = [
    (("old",), "old", "old", None),
    (("manila",), "manila", "leather", None),
    (("red", "cream", "cream"), "leather", "red", None),
    (("leather", "dark", "leather"), "dark", "dark", None),
    (("silver", "silver", "blue"), "silver", "blue", "silver"),
    (("gold", "gold", "cream"), "gold", "red", "gold"),
]
TURN = 2 * math.pi


def rope(name, tier):
    return L.make_rope(name, rope_mat(), TURN, column(*LASSOS[tier - 1][0]))


def loop(name, tier):
    strands, eye, bind, _ = LASSOS[tier - 1]
    return L.make_loop(name, rope_mat(), TURN, column(*strands), column(eye), column(bind))[0]


def tint(bm_acc, bm, T, cell):
    """Adds a plain-coloured shape: a patch of one rope column round its brightest yarn."""
    bm.normal_update()
    bm.transform(T)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uvl].uv = (cell(0, 0.42 + 0.16 * (lp.vert.co.z % 1)), 0.5 + 0.1 * lp.vert.co.y)
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    bm_acc.bm.from_mesh(me)
    bpy.data.meshes.remove(me)


COIL_R = 0.4


def coil(name, tier):
    strands, _, bind, star = LASSOS[tier - 1]
    loops, thick, n = 3, 0.6, 30
    m = L.Mesh()
    pts = []
    for i in range(n * loops + 1):
        t = i / n
        ang = TURN * t
        r = COIL_R + 0.045 * math.sin(2.3 * t * math.pi) + 0.02 * t
        pts.append(Vector(((t - loops / 2) * 0.1, math.sin(ang) * r, math.cos(ang) * r - COIL_R)))
    frames, s = [], [0.0]
    for i, p in enumerate(pts):
        T = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        B = (Vector((1, 0, 0)) - T * T.x).normalized()
        frames.append((T, B.cross(T), B))
        if i:
            s.append(s[-1] + (p - pts[i - 1]).length)
    L.sweep(m, pts, frames, s, scale=thick, sides=5, twist=TURN * 1.6, cap_start=True, cap_end=True, cell=column(*strands))
    ropes = m.build("coil", rope_mat())
    a = Acc()
    a.bm.from_mesh(ropes.data)
    bpy.data.objects.remove(ropes)
    for k in (-1, 0, 1):  # the binding the fist closes on
        ang = k * 0.2
        T = M(0, math.sin(ang) * COIL_R, math.cos(ang) * COIL_R - COIL_R, rx=90 - math.degrees(ang))
        band = tube([(math.cos(q) * 0.21, math.sin(q) * 0.105, 0) for q in [TURN * i / 14 for i in range(15)]], 0.034, 5, hint=Vector((0, 0, 1)))
        tint(a, band, T, column(bind))
    if callable(star):
        star(a)
    elif star:
        for side in (-1, 1):
            pts2 = [(math.sin(math.pi * k / 5) * (0.13 if k % 2 == 0 else 0.06), math.cos(math.pi * k / 5) * (0.13 if k % 2 == 0 else 0.06)) for k in range(10)]
            tint(a, prism(pts2, 0.05, 0.012), M(side * 0.2, 0, -2 * COIL_R + 0.03, rz=90), column(star))
    return a.build(name, rope_mat())


# ---------------------------------------------------------------------------
# Boots
# ---------------------------------------------------------------------------

# A standing Roblox block leg: where its joints are, and where the thigh ends (it reaches
# down past the knee). The game hides the foot and lower leg, so a boot can be slimmer.
ANKLE, KNEE, THIGH = 0.252, 1.178, 0.97
FOOT = 0.3        # height of the foot
LEG = 1.193       # height of the lower leg
LEG_FROM = 0.2025  # its bottom, a little inside the foot

# shaft, foot, trim, sole, collar
BOOTS = {
    2: ("green_paint", "green_paint", "yellow", "charcoal", "yellow"),
    3: ("leather", "leather", "cream", "wood_dark", "leather_dark"),
    4: ("leather_dark", "leather", "cream", "wood_dark", "leather"),
    5: ("navy", "navy", "silver", "charcoal", "silver"),
    6: ("white", "white", "gold", "gold", "gold"),
}

# Tier -> what else to add to its foot and shaft: functions of (acc, side), side being the
# x of the outside of the leg (high_gear.py).
FOOT_EXTRAS, SHAFT_EXTRAS = {}, {}

# The foot from heel to toe: y, half width, bottom, top. The front is at -Y.
FOOT_ROWS = [
    (0.45, 0.10, 0.31, 0.46), (0.42, 0.21, 0.25, 0.55), (0.32, 0.285, 0.215, 0.64), (0.10, 0.31, 0.2, 0.68),
    (-0.10, 0.31, 0.175, 0.65), (-0.27, 0.32, 0.12, 0.53), (-0.45, 0.345, 0.085, 0.42), (-0.62, 0.325, 0.075, 0.345),
    (-0.80, 0.24, 0.085, 0.275), (-0.96, 0.135, 0.105, 0.225), (-1.06, 0.05, 0.125, 0.185),
]
ROUND_TOE = [(-0.80, 0.29, 0.08, 0.3), (-0.93, 0.2, 0.095, 0.255), (-0.99, 0.09, 0.12, 0.2)]

# The shaft from the ankle up: z, half width, half depth, middle y, how square it is
# (1 round, 0 square: at the top it goes round a square thigh).
SHAFT_ROWS = [
    (0.28, 0.27, 0.30, 0.06, 1.0), (0.44, 0.295, 0.33, 0.06, 0.95), (0.58, 0.32, 0.355, 0.05, 0.9), (0.72, 0.375, 0.41, 0.035, 0.75),
    (0.84, 0.475, 0.50, 0.015, 0.45), (0.95, 0.54, 0.575, 0.0, 0.27), (1.32, 0.555, 0.61, 0.0, 0.25),
]


def smooth(rows, y):
    """Catmull-Rom through rows sorted by their first value."""
    rows = sorted(rows)
    y = min(max(y, rows[0][0]), rows[-1][0])
    k = max(i for i in range(len(rows) - 1) if rows[i][0] <= y or i == 0)
    p0, p1, p2, p3 = rows[max(k - 1, 0)], rows[k], rows[k + 1], rows[min(k + 2, len(rows) - 1)]
    h = p2[0] - p1[0]
    t = (y - p1[0]) / h
    out = []
    for c in range(1, len(p1)):
        m1 = (p2[c] - p0[c]) / max(p2[0] - p0[0], 1e-6) * h
        m2 = (p3[c] - p1[c]) / max(p3[0] - p1[0], 1e-6) * h
        out.append((2 * t ** 3 - 3 * t * t + 1) * p1[c] + (t ** 3 - 2 * t * t + t) * m1 + (3 * t * t - 2 * t ** 3) * p2[c] + (t ** 3 - t * t) * m2)
    return out


def power(v, e):
    return math.copysign(abs(v) ** e, v)


def skin(rings, close=True):
    """Walls through rings of points, all with the same number of points."""
    import bmesh
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if close:
        bm.faces.new(list(reversed(vs[0])))
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def foot_rows(tier):
    return FOOT_ROWS[:8] + ROUND_TOE if tier == 2 else FOOT_ROWS


def upper(rows, y, q, grow=0.0):
    """A point on the leather of the foot; q goes round it, 90 is on top."""
    w, z0, z1 = smooth(rows, y)
    s, c = math.sin(q), math.cos(q)
    split = z0 + (z1 - z0) * 0.32  # widest low down, round above and flat below
    z = split + s * (z1 - split + grow) if s > 0 else split + power(s, 0.4) * (split - z0)
    return Vector((power(c, 0.85 if s > 0 else 0.5) * (w + grow), y, z))


def ring_steps(rows, n):
    lo, hi = min(r[0] for r in rows), max(r[0] for r in rows)
    # closer together at the ends, where it curves most
    return [(lo + hi) / 2 + math.cos(math.pi * i / (n - 1)) * (hi - lo) / 2 for i in range(n)]


def foot(a, tier, side):
    _, cell, trim, sole, _ = BOOTS[tier]
    rows = foot_rows(tier)
    ys = ring_steps(rows, 20)
    a.add(skin([[upper(rows, y, TURN * k / 18) for k in range(18)] for y in ys]), M(), cell, "cyl")

    # The sole follows the arch from the heel down to the ball; its edge shows as a welt.
    def slab(y, grow, z_lo, z_hi, wide):
        w, z0, _ = smooth(rows, y)
        out = []
        for k in range(12):
            q = TURN * (k + 0.5) / 12
            out.append((power(math.cos(q), 0.35) * (w * wide + grow), y, z0 + (z_lo + z_hi) / 2 + power(math.sin(q), 0.35) * (z_hi - z_lo) / 2))
        return out
    lo, hi = min(r[0] for r in rows), max(r[0] for r in rows)
    def sole_at(y, *rest):
        ring = slab(y, *rest)
        push = 0.035 * (1 if y < (lo + hi) / 2 else -1)
        return [(x, py - (push if y in (ys[0], ys[-1]) else 0), z) for x, py, z in ring]
    a.add(skin([sole_at(y, 0.035, -0.06, 0.012, 1.0) for y in ys]), M(), sole, "cyl")
    # stitches along the welt
    for sx in (-1, 1):
        line = []
        for i in range(14):
            y = 0.0 + (lo + 0.03) * i / 13
            w, z0, _ = smooth(rows, y)
            line.append((sx * (w + 0.018), y, z0 + 0.016))
        a.add(tube(line, 0.013, 5), M(), trim, "cyl")

    # A stacked heel that slants forward under the boot.
    heel = []
    for z, hx, y0, y1 in ((0.235, 0.265, 0.42, 0.02), (0.16, 0.25, 0.39, 0.035), (0.0, 0.22, 0.32, 0.05)):
        ring = []
        for k in range(16):
            q = TURN * (k + 0.5) / 16
            e = 0.8 if math.sin(q) > 0 else 0.3  # round at the back, straight at the front
            ring.append((power(math.cos(q), e) * hx, (y0 + y1) / 2 + power(math.sin(q), e) * (y0 - y1) / 2, z))
        heel.append(ring)
    a.add(skin(heel), M(), sole, "cyl")

    def cord(points, r=0.015, where=None):
        """Stitching over the foot: points are (y, degrees round it)."""
        a.add(tube([upper(rows, y, math.radians(d), 0.006) for y, d in points], r, 5), M(), where or trim, "cyl")

    if tier >= 4:
        # The stitched toe of a western boot: a pointed arch and a flower inside it.
        for k in range(2):
            d = 0.075 * k
            arch = [(-0.42 - d * 0.4 - 0.33 * math.sin(math.pi / 2 * (1 - abs(t))) ** 1.0 * (1 - d * 2), 90 - 62 * t) for t in [i / 8 - 1 for i in range(17)]]
            cord(arch)
        for turn in (-1, 1):
            cord([(-0.50 - 0.13 * math.sin(math.pi * i / 8), 90 + turn * 17 * math.sin(TURN * i / 16) * (1.4 - i / 8)) for i in range(9)], 0.013)
    if tier != 2:
        # the seam where the vamp meets the shaft: a tongue shape over the instep
        cord([(-0.05 - 0.27 * math.cos(math.radians(t * 80)) ** 2, 90 - 80 * t) for t in [i / 8 - 1 for i in range(17)]], 0.017)
        # and the counter round the heel
        for sx in (0, 1):
            cord([(0.1 + 0.27 * math.sin(math.pi / 2 * i / 8), (30 + 40 * i / 8) if sx == 0 else 150 - 40 * i / 8) for i in range(9)], 0.015)
    if tier == 2:  # rubber toe cap and a ridge over the instep
        cap = [r for r in rows]
        a.add(skin([[upper(cap, y, TURN * k / 18, 0.014) for k in range(18)] for y in (-0.70, -0.76, -0.84, -0.91, -0.96, -0.985)]), M(), trim, "cyl")
        cord([(-0.2 - 0.1 * math.cos(math.radians(t * 85)), 90 - 85 * t) for t in [i / 8 - 1 for i in range(17)]], 0.03)
    if tier == 5:  # spurs, with their straps and wheels
        band = [(sx * abs(math.cos(q)) * 0.36, 0.12 + math.sin(q) * 0.38, 0.43) for sx, q in
                [(-1, math.radians(v)) for v in (-35, -10, 20, 50, 75)] + [(1, math.radians(v)) for v in (75, 50, 20, -10, -35)]]
        a.add(tube(band, (0.045, 0.022), 6, hint=Vector((0, 0, 1))), M(), "silver", "cyl")
        cord([(-0.16 - 0.06 * math.cos(math.radians(t * 80)), 90 - 78 * t) for t in [i / 8 - 1 for i in range(17)]], 0.034, "leather_dark")
        for sx in (-1, 1):
            a.add(cyl(0.065, 0.055, 0.035, 12, 0.01), M(sx * 0.325, -0.11, 0.42, ry=90 * sx), "gold", "cyl")
        a.add(tube([(0, 0.48, 0.43), (0, 0.6, 0.44), (0, 0.7, 0.39)], 0.034, 6), M(), "silver", "cyl")
        U.star(a, M(0, 0.73, 0.375, rz=90), 0.15, "gold")
    if tier in FOOT_EXTRAS:
        FOOT_EXTRAS[tier](a, side)


def rim(q):
    """Height of the top: deep scallops at the front and back, high at the sides."""
    return 1.0 + 0.3 * abs(math.cos(q)) ** 1.4


def wall(q, z, grow=0.0):
    """A point on the shaft; q goes round it, -90 is the front."""
    hx, hy, cy, e = smooth(SHAFT_ROWS, z)
    return Vector((power(math.cos(q), e) * (hx + grow), cy + power(math.sin(q), e) * (hy + grow), z))


def shaft(a, tier, side):
    cell, _, trim, sole, collar = BOOTS[tier]
    n = 28
    qs = [TURN * k / n for k in range(n)]
    base = SHAFT_ROWS[0][0]
    # outside, over the rim, and a little way down the inside
    rings = [[wall(q, base + (rim(q) - base) * t) for q in qs] for t in [i / 11 for i in range(12)]]
    a.add(skin(rings, close=False), M(), cell, "cyl")
    inside = [[wall(q, rim(q), 0.0) for q in qs], [wall(q, rim(q) + 0.012, -0.03) for q in qs], [wall(q, rim(q) - 0.02, -0.055) for q in qs],
              [wall(q, 0.9, -0.04) for q in qs]]
    a.add(skin(inside), M(), "leather_dark" if cell != "leather_dark" else "wood_dark", "cyl")
    # A round knee inside the thigh, so nothing opens up when the leg bends.
    a.add(cyl(0.36, 0.36, 0.7, 16, 0.04), M(-0.35, 0, KNEE, ry=90), cell, "cyl")

    def cord(points, r=0.015, where=None):
        a.add(tube([wall(math.radians(d), z, 0.006) for d, z in points], r, 5), M(), where or trim, "cyl")

    # collar: a band of another leather along the scalloped top
    deep = 0.13
    a.add(skin([[wall(q, rim(q) - deep - 0.04 * abs(math.cos(3 * q)), 0.002) for q in qs]] + [[wall(q, rim(q) - deep * (1 - t), 0.016) for q in qs] for t in (0.15, 0.6, 1.0)]
               + [[wall(q, rim(q) + 0.02, -0.02) for q in qs]], close=False), M(), collar, "cyl")
    edge = [wall(q, rim(q), 0.012) for q in qs]
    a.add(tube(edge + edge[:1], 0.026, 6, hint=Vector((0, 0, 1)), caps=False), M(), trim, "cyl")
    # the piped side seams, and a pull strap over the top (outside only: the legs touch inside)
    for sx, q in ((1, 0.0), (-1, math.pi)):
        top = rim(q)
        a.add(tube([wall(q, z, 0.004) for z in [0.45 + (top - 0.22 - 0.45) * i / 8 for i in range(9)]], 0.02, 5), M(), trim, "cyl")
        if sx != side:
            continue
        path = [wall(q, z, 0.03) for z in (top - 0.24, top - 0.12, top)]
        path += [Vector((sx * 0.565, 0, top + 0.085)), Vector((sx * 0.52, 0, top + 0.06)), Vector((sx * 0.51, 0, top - 0.06))]
        a.add(tube(path, (0.075, 0.017), 6, hint=Vector((0, 1, 0))), M(), trim, "cyl")

    if tier >= 4:
        # Rows of flame stitching on the front and the back.
        for face in (-90, 90):
            for k in range(3):
                w, low, high = 33 - 10 * k, 0.5 + 0.055 * k, 0.86 - 0.06 * k
                flame = []
                for i in range(21):
                    t = i / 10 - 1
                    s = abs(t)
                    z = low + (high - low) * (1 - (1 - s) ** 1.0) if s < 1 else high
                    flame.append((face + math.copysign(1, t) * w * math.sin(math.pi / 2 * s) * (0.75 + 0.25 * math.cos(3 * math.pi * s)), z))
                cord(flame, 0.0135)
    if tier == 3:  # laced up the front over a tongue
        for k in range(5):
            z = 0.52 + 0.075 * k
            for sx in (-1, 1):
                cord([(-90 - 17 * sx, z), (-90, z + 0.035), (-90 + 17 * sx, z + 0.07)], 0.017)
                p = wall(math.radians(-90 + 18 * sx), z, 0.012)
                a.add(sphere(0.026, 8, 5), M(*p), "gold", "cyl")
        for sx in (-1, 1):
            cord([(-90 + 23 * sx, z) for z in [0.46 + 0.42 * i / 6 for i in range(7)]], 0.014)
    if tier == 2:  # a moulded ridge
        ring = [wall(q, 0.6, 0.004) for q in qs]
        a.add(tube(ring + ring[:1], 0.026, 6, hint=Vector((0, 0, 1)), caps=False), M(), trim, "cyl")
    if tier >= 5:  # a star on the outside
        p = wall(0 if side > 0 else math.pi, 0.84, 0.03)
        if tier == 5:
            U.star(a, M(p.x, 0, 0.84, rz=90, ry=0), 0.15, "gold")
    if tier == 6:  # wings on the outside of the ankle
        for k in range(5):
            size, up = 0.78 - 0.12 * k, 52 - 19 * k
            pts = [(0, -0.075), (size * 0.6, -0.11), (size, 0.03), (size * 0.55, 0.11), (0, 0.075)]
            a.add(prism(pts, 0.05, 0.015), M(side * (0.37 + 0.012 * (k % 2)), 0.02, 0.62 - 0.06 * k, rz=90 - side * 20, ry=-up), ["gold", "yellow"][k % 2], "xz", back_ny=2)
    if tier in SHAFT_EXTRAS:
        SHAFT_EXTRAS[tier](a, side)


def boots(name, tier):
    out = []
    for letter, side in (("L", -1), ("R", 1)):  # the player's own left is at -X seen from behind (front is -Y)
        # Seen from the front the wearer's left leg is on the +X side.
        for part, make in (("Foot", foot), ("Shaft", shaft)):
            a = Acc()
            make(a, tier, -side)
            ob = a.build("%s__%s%s" % (name, part, letter), U.atlas_mat())
            ob.location.x = -side * 0.46
            out.append(ob)
    return out


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------

def one(make, tier):
    return lambda name: [make(name + "__Body", tier)]


MODELS = {"Gear_Worn_%d" % t: (lambda name, t=t: boots(name, t)) for t in BOOTS}
for t in range(1, 7):
    MODELS["Lasso_Rope_%d" % t] = one(rope, t)
    MODELS["Lasso_Loop_%d" % t] = one(loop, t)
    MODELS["Lasso_Coil_%d" % t] = one(coil, t)


def bounds(ob):
    co = np.array([tuple(v.co) for v in ob.data.vertices])
    return co.min(0), co.max(0)


def export():
    U.fresh()
    everything, x, shapes = [], 0.0, {}
    for name in sorted(MODELS):
        objs = MODELS[name](name)
        for o in objs:
            o.data.name = o.name
            lo, hi = bounds(o)
            c, d = (lo + hi) / 2, hi - lo
            # Blender (x, y, z) is Roblox (x, z, -y)
            shapes.setdefault(name, {})[o.name.split("__")[1]] = (c[0], c[2], -c[1], d[0], d[2], d[1])
        lows = [bounds(o)[0][0] + o.location.x for o in objs]
        highs = [bounds(o)[1][0] + o.location.x for o in objs]
        for o in objs:
            o.location.x += x - min(lows)
            o.location.z = -min(bounds(p)[0][2] for p in objs)
        x += max(highs) - min(lows) + 2.0
        everything += objs
        print("%-14s %s" % (name, {o.name.split("__")[1]: tri_count(o) for o in objs}))
    bpy.context.scene.name = os.path.splitext(os.path.basename(U.OUT))[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=U.OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported %s: %d meshes, %.1f MB" % (U.OUT, len(everything), os.path.getsize(U.OUT) / 1e6))
    write_shapes(shapes)


def other_shapes(mine):
    """The lines of the boots that are in another pack, as they are in the file now."""
    import re
    if not os.path.exists(SHAPES):
        return {}
    with open(SHAPES) as f:
        found = re.findall(r"^\t\t\[(\d+)\] = \{\n(.*?)^\t\t\},\n", f.read(), re.M | re.S)
    return {int(t): lines.splitlines() for t, lines in found if int(t) not in mine}


def write_shapes(shapes):
    row = lambda v: "{ " + ", ".join("%g" % round(n, 3) for n in v) + " }"  # noqa: E731
    out = ["--!strict", "-- Written by assets/blender/worn_gear.py and high_gear.py. Don't edit by hand.",
           "-- Every boot mesh in FarmPack_Worn and FarmPack_HighGear: { middle x, y, z, size x, y, z } in studs. The sole",
           "-- is at Y = 0 and the toe points to +Z. They fit a foot of FOOT with a lower leg of LEG on it.",
           "return {", "\tFOOT = Vector3.new(1, %g, 1)," % FOOT, "\tLEG = Vector3.new(1, %g, 1)," % LEG,
           "\tLEG_FROM = %g, -- the bottom of the lower leg" % LEG_FROM, "\tBOOTS = {"]
    tiers = {int(name.rsplit("_", 1)[1]): ["\t\t\t%s = %s," % (part, row(v)) for part, v in sorted(shapes[name].items())]
             for name in shapes if name.startswith("Gear_Worn_")}
    tiers.update(other_shapes(tiers))
    for t in sorted(tiers):
        out += ["\t\t[%d] = {" % t] + tiers[t] + ["\t\t},"]
    out += ["\t} :: { [number]: { [string]: { number } } },", "}", ""]
    with open(SHAPES, "w") as f:
        f.write("\n".join(out))


def check():
    import json
    d = open(U.OUT, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    at = {}
    for n in js["nodes"]:
        mesh = js["meshes"][n["mesh"]]
        assert mesh["name"] == n["name"] and "__" in n["name"], n
        assert len(mesh["primitives"]) == 1, n["name"]
        tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
        assert tris < 10000, (n["name"], tris)
        at.setdefault(n["name"].split("__")[0], n.get("translation", [0])[0])
    assert sorted(at, key=at.get) == sorted(MODELS), at
    assert len(js["images"]) == 2, js["images"]
    print("CHECK ok: %d models, 2 textures" % len(at))


# ---------------------------------------------------------------------------
# Previews (from the exported file, so they show what Studio gets)
# ---------------------------------------------------------------------------

HIP = 1.998
PAINT = {"skin": (236, 190, 150), "jeans": (62, 88, 146), "shirt": (196, 62, 52), "hair": (92, 58, 36), "hat": (150, 104, 62), "dark": (30, 26, 26)}
# Degrees forward: thighs, bend of the knees, tilt of the ankles (left, right), and how far
# the arms swing.
POSES = {"stand": ((0, 0), (0, 0), (0, 0), 0), "walk": ((34, -20), (8, 38), (-6, -10), 32)}


def player(at, pose, boots, put, whole=True):
    """A Roblox block avatar in `boots` ({part: object}), its own feet and shins hidden."""
    mats = {}

    def block(size, T, paint, bevel=0.03):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.data.transform(Matrix.Diagonal((*size, 1)))
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
        if paint not in mats:
            m = mats[paint] = bpy.data.materials.new(paint)
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb(PAINT[paint])
            m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
        o.data.materials.append(mats[paint])
        put(o, at @ T)

    thighs, knees, ankles, swing = POSES[pose]
    legs = []
    for k, (x, letter) in enumerate(((0.5, "L"), (-0.5, "R"))):  # from the front the left leg is at +X
        thigh = M(x, 0, HIP, rx=-thighs[k]) @ M(0, 0, -HIP)
        shin = thigh @ M(0, 0, KNEE, rx=knees[k]) @ M(0, 0, -KNEE)
        legs.append((thigh, shin, shin @ M(0, 0, ANKLE, rx=-ankles[k]) @ M(0, 0, -ANKLE), letter))
    # stand on the lowest sole
    low = min((foot @ v.co).z for _, _, foot, letter in legs for v in boots["Foot" + letter].data.vertices)
    at = at @ M(0, 0, -low)
    for thigh, shin, foot, letter in legs:
        block((0.99, 0.99, 1.217), thigh @ M(0, 0, THIGH + 0.608), "jeans")
        put(boots["Shaft" + letter], at @ shin)
        put(boots["Foot" + letter], at @ foot)
    if not whole:
        return
    block((2, 1, 0.4), M(0, 0, 2.2), "jeans")
    block((2, 1, 1.6), M(0, 0, 3.2), "shirt")
    for x, sign in ((1.5, -1), (-1.5, 1)):
        arm = M(x, 0, 3.75, rx=-swing * sign)
        block((0.98, 0.98, 1.55), arm @ M(0, 0, -0.55), "shirt")
        block((0.96, 0.96, 0.5), arm @ M(0, 0, -1.5), "skin")
    block((1.2, 1.2, 1.2), M(0, 0, 4.6), "skin", 0.3)
    for x in (-0.2, 0.2):
        block((0.1, 0.04, 0.22), M(x, -0.6, 4.7), "dark", 0.015)
    block((2.1, 2.3, 0.1), M(0, 0, 5.12), "hat", 0.05)
    block((1.15, 1.2, 0.6), M(0, 0, 5.4), "hat", 0.2)


def preview(kind):
    U.fresh()
    K.setup_preview_scene({"boots": (1800, 1000), "player": (1800, 1000), "lassos": (1700, 900)}[kind], 32)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=U.OUT)
    parts = {}
    for o in set(bpy.data.objects) - before:
        parts.setdefault(o.name.split("__")[0], {})[o.name.split("__")[1]] = o
    shown = set()

    def put(o, T):
        # the importer already turned the mesh back to Blender's axes
        o.matrix_world = T
        shown.add(o)

    def pair(t):
        return {part: copy(o) for part, o in parts["Gear_Worn_%d" % t].items()}

    if kind == "boots":  # the legs up close, from the front and from behind
        for row, yaw in ((0, 48), (1, 220)):
            for t in BOOTS:
                player(M((t - 4) * 3.0 + row * 1.5 - 0.6, row * 3.6, 0, rz=yaw), "stand", pair(t), put, whole=False)
        cam = ((0, -17, 9), (0, 1.4, 0.7), 43)
    elif kind == "player":  # whole players in the cowboy boots, standing and walking
        for k, (t, pose, yaw) in enumerate(((4, "stand", 25), (4, "walk", 62), (5, "stand", 20), (5, "walk", 55), (6, "walk", 48))):
            player(M((k - 2) * 3.9, 0, 0, rz=yaw), pose, pair(t), put)
        cam = ((0, -21, 4.0), (0, 0, 2.6), 36)
    else:
        for t in range(1, 7):
            x = (t - 3.5) * 2.7
            put(parts["Lasso_Coil_%d" % t]["Body"], M(x, 1.6, 2.3, rz=60))
            put(parts["Lasso_Loop_%d" % t]["Body"], M(x, 0, 0.12))
            tip = L.loop_tip()[2]
            for k in range(3):
                o = parts["Lasso_Rope_%d" % t]["Body"]
                # the main line, coming towards the camera from a second noose turned round
                put(o if k == 0 else copy(o), M(x - 0.6, -1.9 - k, 0.12))
        cam = ((0, -13, 8.5), (0, -0.6, 0.7), 31)
    for d in parts.values():
        for o in d.values():
            if o not in shown:
                o.hide_render = True
    K.render(os.path.join(K.PREV, "worn_%s.png" % kind), *cam)


def copy(o):
    c = o.copy()
    bpy.context.scene.collection.objects.link(c)
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", default="boots,player,lassos")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    o = ap.parse_args()
    U.setup_cells()
    if not o.no_export:
        paint_ropes()
        export()
        check()
    if not o.no_preview:
        for kind in o.previews.split(","):
            preview(kind)


if __name__ == "__main__":
    main()
