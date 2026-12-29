"""Farmerville player fences: six types, each with its posts, panels and a matching gate, in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/fences.py                       # atlas, export, check, shapes, previews
    python assets/blender/fences.py --previews gates --scale 50 --no-export
Options: --no-export  --no-preview  --previews gates,pens,close_a,close_b  --scale 50

Writes assets/Shops/FarmPack_Fences.glb (one import, one texture), with the pack rules and
helpers of upgrade_shops.py, and src/shared/Models/FenceShapes.luau, which tells the game how
big every mesh is and where it goes. The game (src/shared/Models/FenceMesh.luau) builds a fence
section from these models:
  Fence_T<tier>_Post          one post, standing at each end of a section
  Fence_T<tier>_Panel<n>      what goes between two posts, for a section PANELS[n] studs long
  Fence_T<tier>_Gate<n>       LeafL and LeafR, closed, for a section GATES[n] studs long
and stretches the nearest length a little, so pickets and bars keep their shape.
Parts called Glow..., Crystal... become neon and glass in the game.
"""
import math
import os
import random

import upgrade_shops as U  # noqa: I001  (first: loads bpy and sets up the path)
import bmesh
import market as K
from mathutils import Matrix, Vector
import market_textures as MT
from market import M, Acc, box, cage, cyl, lathe, prism, sphere, tube

U.ATLAS = os.path.join(K.TEX, "fences_atlas.png")
U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_Fences.glb")
SHAPES = os.path.join(K.ROOT, "..", "src", "shared", "Models", "FenceShapes.luau")

U.NEW_CELLS = {  # market cell to replace -> (name, painter, params)
    "face_rosie": ("rock_a", MT.cell_grad, (178, 168, 158)),
    "face_fenwick": ("rock_b", MT.cell_grad, (152, 146, 148)),
    "face_marina": ("rock_c", MT.cell_grad, (200, 186, 166)),
    "face_barley": ("slate", MT.cell_grad, (112, 122, 138)),
    "face_mason": ("rope", U.cell_rope, (222, 186, 124)),
    "cork": ("marble", MT.cell_grad, (246, 240, 228)),
    "stripe_pink": ("iron_dark", MT.cell_grad, (66, 66, 78)),
    "stripe_green": ("night", MT.cell_grad, (88, 84, 128)),
    "stripe_blue": ("gold_deep", MT.cell_grad, (224, 172, 66)),
    "stripe_gold": ("moss", MT.cell_leafy, (120, 160, 70)),
    "stripe_rust": ("sage_deep", MT.cell_grad, (96, 136, 92)),
    "bricks": ("mortar", MT.cell_grad, (132, 124, 116)),
}

HEIGHT = [5, 5, 6, 7, 8, 9, 9, 10, 10]  # Catalog.luau; tiers 7 to 9 are in fences_w2.py
PANELS = [2.0, 2.8, 4.0, 5.66, 6.7, 8.0]
GATES = [4.0, 5.66, 8.0]
INSET = [0.2, 0.2, 0.45, 0.42, 0.36, 0.3, 0.3, 0.42, 0.45]  # panel ends, from the middle of the post
HINGE = [0.44, 0.38, 0.66, 0.64, 0.64, 0.64, 0.6, 0.66, 0.66]  # leaf's hinge, from the middle of the post
CLEAR = 0.25  # under a gate


def spread(w, step):
    n = max(1, round(w / step))
    return [w * (i + 0.5) / n for i in range(n)]


def bar(a, p, q, r, cell, sides=6):
    a.add(tube([p, q], r, sides, hint=Vector((0, 1, 0))), M(), cell, "cyl")


def beam(a, p, q, w, d, cell, bv=0.04):
    """A squared timber from p to q (both (x, z)), w high and d thick."""
    dx, dz = q[0] - p[0], q[1] - p[1]
    a.add(box(math.hypot(dx, dz), d, w, bv), M((p[0] + q[0]) / 2, 0, (p[1] + q[1]) / 2, ry=-math.degrees(math.atan2(dz, dx))), cell, "along")


def ring(a, x, z, r, t, cell, n=14, y=0.0):
    pts = [(x + r * math.cos(2 * math.pi * k / n), y, z + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    a.add(tube(pts, t, 5, caps=False, hint=Vector((0, 1, 0))), M(), cell, "cyl")


def scroll(a, x, z, r, t, cell, sx=1, sz=1, turns=1.4, n=16):
    """A forged curl that starts at (x, z) and winds in."""
    pts = []
    for k in range(n + 1):
        f = k / n
        ang = f * turns * 2 * math.pi
        rr = r * (1 - 0.72 * f)
        pts.append((x + sx * (r - rr * math.cos(ang)), 0, z + sz * rr * math.sin(ang)))
    a.add(tube(pts, t, 5, hint=Vector((0, 1, 0))), M(), cell, "cyl")


def spear(a, x, z, cell, s=1.0):
    a.add(lathe([(0.05 * s, 0), (0.13 * s, 0.12 * s), (0, 0.42 * s)], 4), M(x, 0, z), cell, "cyl")


def strap_hinge(a, x, z, L, cell, depth):
    """An iron strap on both faces, with a round end and rivets."""
    for sy in (-1, 1):
        y = sy * (depth / 2 + 0.03)
        a.add(box(L, 0.07, 0.17, 0.02), M(x + L / 2, y, z), cell, "along")
        a.add(cyl(0.14, 0.14, 0.07, 10, 0.02), M(x + L, y + 0.035, z, rx=90), cell, "cyl")
        for f in (0.25, 0.65):
            a.add(sphere(0.05, 6, 4), M(x + L * f, y + sy * 0.04, z), cell, "cyl")


# ---------------------------------------------------------------------------
# 1. Split rail
# ---------------------------------------------------------------------------

def post_1():
    a = Acc()
    a.add(lathe([(0.37, 0), (0.36, 2.0), (0.34, 4.6), (0.26, 4.8)], 9, True, False), M(), "wood_dark", "cyl", u_repeat=2)
    a.add(lathe([(0.265, 4.79), (0.2, 4.84), (0.0, 4.86)], 9, False, False), M(), "wood_light", "xy")
    for z in (4.12, 4.22):
        a.add(cyl(0.385, 0.385, 0.11, 10, 0.03), M(0, 0, z), "rope", "cyl", u_repeat=3)
    a.add(lathe([(0.56, 0), (0.5, 0.1), (0.36, 0.16)], 9, True, False), M(rz=20), "soil", "cyl")
    return dict(Body=a)


def rough_rail(a, L, z, cell, rng, r=0.2, y=0.0):
    n = max(3, round(L / 1.3) + 1)
    pts, rad = [], []
    for i in range(n):
        end = i in (0, n - 1)
        pts.append((-L / 2 + L * i / (n - 1), y, z + (0 if end else rng.uniform(-0.05, 0.05))))
        k = rng.uniform(0.92, 1.1)
        rad.append((r * 0.82 * k, r * 1.05 * k))
    a.add(tube(pts, rad, 6, hint=Vector((0, 1, 0)), twist=0.4), M(), cell, "along")


def panel_1(L):
    a, rng = Acc(), random.Random(int(L * 100))
    W = L - 2 * INSET[0]
    for z, cell, y in ((1.25, "wood", 0.05), (2.6, "wood", -0.05), (3.85, "wood_light", 0.05)):
        rough_rail(a, W, z, cell, rng, 0.21, y)
    if L > 5:
        a.add(lathe([(0.22, 0), (0.2, 4.1), (0.08, 4.3)], 7), M(rng.uniform(-0.3, 0.3), 0.32, 0), "wood_dark", "cyl")
    return dict(Body=a)


def leaf_1(W):
    a = Acc()
    top, lo = 4.35, CLEAR
    for x, z1 in ((0.15, top + 0.25), (W - 0.13, top)):
        a.add(box(0.28, 0.3, z1 - lo, 0.05), M(x, 0, (z1 + lo) / 2), "wood_dark")
    for k in range(4):
        z = lo + 0.3 + k * (top - lo - 0.55) / 3
        beam(a, (0.2, z), (W - 0.18, z), 0.34, 0.16, "wood_light" if k == 3 else "wood")
    beam(a, (0.3, lo + 0.35), (W - 0.28, top - 0.35), 0.28, 0.26, "wood_dark")
    for z in (lo + 0.3, top - 0.25):
        strap_hinge(a, 0.0, z, min(1.1, W * 0.4), "iron", 0.3)
    pts = [(math.cos(t) * 0.33, math.sin(t) * 0.38) for t in [math.radians(-55 + 290 * k / 12) for k in range(13)]]
    for sy in (-1, 1):  # a horseshoe, open end up, on each face
        a.add(tube([(W / 2 + x, sy * 0.19, 2.35 - z) for x, z in pts], (0.05, 0.1), 5, hint=Vector((0, 1, 0))), M(), "silver", "cyl")
    return dict(Leaf=a)


# ---------------------------------------------------------------------------
# 2. Painted picket
# ---------------------------------------------------------------------------

def post_2():
    a = Acc()
    a.add(box(0.72, 0.72, 0.5, 0.05), M(0, 0, 0.25), "sage_deep")
    a.add(box(0.58, 0.58, 4.1, 0.06), M(0, 0, 2.05), "white")
    a.add(box(0.78, 0.78, 0.16, 0.05), M(0, 0, 4.16), "sage_deep")
    a.add(lathe([(0.3, 0), (0.16, 0.1), (0.13, 0.16)], 10, True, False), M(0, 0, 4.22), "white", "cyl")
    a.add(sphere(0.24, 10, 7), M(0, 0, 4.58), "white", "cyl")
    return dict(Body=a)


def picket(a, x, z0, z1, w=0.38, y=0.0):
    h = z1 - z0
    poly = [(-w / 2, 0), (w / 2, 0), (w / 2, h - 0.28), (w * 0.28, h - 0.1), (0, h), (-w * 0.28, h - 0.1), (-w / 2, h - 0.28)]
    a.add(prism(poly, 0.12, 0.025), M(x, y, z0), "white", "xz", back_ny=2)


def panel_2(L):
    a = Acc()
    W = L - 2 * INSET[1]
    for z in (1.15, 3.05):
        a.add(box(W, 0.18, 0.3, 0.04), M(0, 0, z), "cream", "along")
    a.add(box(W, 0.2, 0.34, 0.04), M(0, 0, 0.19), "sage_deep", "along")
    inner = L - 0.62
    for i, x in enumerate(spread(inner, 0.62)):
        t = 2 * x / inner - 1
        picket(a, x - inner / 2, 0.42, 4.15 - 0.55 * (1 - t * t), y=-0.12 if i % 2 else 0.12)
    return dict(Body=a)


def leaf_2(W):
    a = Acc()
    lo = CLEAR
    top = lambda x: 3.55 + 0.95 * math.sin(0.5 * math.pi * x / W)  # noqa: E731  rises to the middle
    for x in (0.14, W - 0.12):
        a.add(box(0.24, 0.26, top(x) - lo, 0.04), M(x, 0, (top(x) + lo) / 2), "white")
    for z in (0.75, 2.95):
        beam(a, (0.2, z), (W - 0.18, z), 0.3, 0.2, "sage_deep")
    beam(a, (0.25, 0.85), (W - 0.24, 2.85), 0.26, 0.16, "sage_deep")
    inner = W - 0.5
    for x in spread(inner, 0.56):
        picket(a, 0.25 + x, lo, top(0.25 + x) + 0.12, 0.34, -0.13)
        picket(a, 0.25 + x, lo, top(0.25 + x) + 0.12, 0.34, 0.13)
    cap = [(x, 0, top(x) - 0.02) for x in [0.05 + (W - 0.1) * k / 8 for k in range(9)]]
    a.add(tube(cap, (0.2, 0.08), 6, hint=Vector((0, 1, 0))), M(), "sage_deep", "cyl")
    for sy in (-1, 1):  # a painted daisy on each face
        T = M(W / 2, sy * 0.24, 2.0, rz=0 if sy < 0 else 180)
        for k in range(8):
            ang = math.pi * k / 4
            a.add(sphere(0.16, 7, 5, 1, 0.35, 1), T @ M(math.cos(ang) * 0.27, 0, math.sin(ang) * 0.27), "yellow", "cyl")
        a.add(sphere(0.18, 8, 5, 1, 0.6, 1), T @ M(0, -0.03, 0), "orange", "cyl")
    for z in (0.75, 2.95):
        strap_hinge(a, 0.0, z, min(0.7, W * 0.35), "iron", 0.4)
    return dict(Leaf=a)


# ---------------------------------------------------------------------------
# 3. Fieldstone and timber
# ---------------------------------------------------------------------------
ROCKS = ("rock_a", "rock_b", "rock_c", "rock_a", "stone")


def post_3():
    a, rng = Acc(), random.Random(3)
    a.add(box(0.94, 0.94, 5.4, 0.05), M(0, 0, 2.7), "mortar")
    for row in range(6):
        z = 0.45 + row * 0.9
        for side in range(4):
            T = M(rz=90 * side)
            k = 0.3 if (row + side) % 2 else -0.3
            for x, w in ((k, 0.46), (-k * 0.8, 0.6)):
                a.add(box(w * 0.98, 0.22, 0.82, 0.08), T @ M(x * 0.9, -0.44, z + rng.uniform(-0.02, 0.02)), rng.choice(ROCKS))
    a.add(box(1.24, 1.24, 0.24, 0.07), M(0, 0, 5.5), "slate")
    a.add(cyl(0.62, 0.12, 0.36, 4, 0.03), M(0, 0, 5.6, rz=45), "slate", "cyl")
    return dict(Body=a)


def panel_3(L):
    a, rng = Acc(), random.Random(int(L * 37))
    W = L - 2 * INSET[2]
    a.add(box(W, 0.74, 2.1, 0.04), M(0, 0, 1.05), "mortar", "along")
    for sy in (-1, 1):
        z = 0.0
        for row, h in enumerate((0.78, 0.68, 0.6)):
            x, end = -W / 2, W / 2
            while x < end - 0.05:
                w = min(rng.uniform(0.75, 1.35), end - x)
                if end - x - w < 0.5:
                    w = end - x
                a.add(box(w - 0.07, 0.24, h - 0.07, 0.09), M(x + w / 2, sy * 0.4, z + h / 2, ry=rng.uniform(-1.5, 1.5)), rng.choice(ROCKS))
                x += w
            z += h
        if L > 3:
            a.add(cage([(0, 0, 0, 0.6, 0.12), (0, 0, 0.18, 0.5, 0.1), (0, 0, 0.32, 0.2, 0.05)], 8, 0), M(rng.uniform(-W / 4, W / 4), sy * 0.52, 0), "moss", "cyl")
    a.add(box(W, 1.14, 0.22, 0.06), M(0, 0, 2.16), "slate", "along")
    for z, cell in ((3.35, "wood_dark"), (4.65, "wood")):
        a.add(box(W, 0.36, 0.48, 0.07), M(0, 0, z), cell, "along")
        for sx in (-1, 1):
            a.add(box(0.14, 0.44, 0.58, 0.03), M(sx * (W / 2 - 0.34), 0, z), "iron")
    if L > 5:
        a.add(box(0.36, 0.34, 2.6, 0.06), M(0, 0, 3.45), "wood_dark")
    return dict(Body=a)


def leaf_3(W):
    a = Acc()
    lo = CLEAR
    top = lambda x: 4.4 + 0.9 * (x / W) ** 1.5  # noqa: E731
    n = max(3, round((W - 0.1) / 0.62))
    w = (W - 0.06) / n
    for i in range(n):
        x = 0.03 + w * (i + 0.5)
        h0, h1 = top(x - w / 2) - lo, top(x + w / 2) - lo
        a.add(prism([(-w / 2 + 0.02, 0), (w / 2 - 0.02, 0), (w / 2 - 0.02, h1), (-w / 2 + 0.02, h0)], 0.26, 0.04), M(x, 0, lo), "wood_light" if i % 2 else "wood", "xz", back_ny=2, rot=False)
    for sy in (-1, 1):
        for z in (1.0, 3.9):
            a.add(box(W - 0.1, 0.16, 0.42, 0.04), M(W / 2, sy * 0.2, z), "wood_dark", "along")
        d = math.hypot(W - 0.5, 2.5)
        a.add(box(d, 0.13, 0.36, 0.03), M(W / 2, sy * 0.19, 2.45, ry=-math.degrees(math.atan2(2.5, W - 0.5))), "wood_dark", "along")
    for z in (1.0, 3.9):
        strap_hinge(a, 0.0, z, min(1.5, W * 0.5), "iron", 0.56)
    for sy in (-1, 1):  # ring pull
        ring(a, W - 0.42, 2.5, 0.2, 0.045, "iron", 10, sy * 0.24)
        a.add(cyl(0.1, 0.1, 0.1, 8, 0.02), M(W - 0.42, sy * 0.2 + 0.05, 2.72, rx=90), "iron", "cyl")
    return dict(Leaf=a)


# ---------------------------------------------------------------------------
# 4. Wrought iron
# ---------------------------------------------------------------------------

def post_4():
    a = Acc()
    a.add(box(1.2, 1.2, 1.2, 0.08), M(0, 0, 0.6), "rock_b")
    a.add(box(0.96, 0.96, 4.6, 0.08), M(0, 0, 3.4), "stone_dark")
    for z in (1.28, 5.45):
        a.add(box(1.06, 1.06, 0.16, 0.04), M(0, 0, z), "purple")
    a.add(box(1.22, 1.22, 0.26, 0.08), M(0, 0, 5.8), "stone")
    a.add(lathe([(0.42, 0), (0.2, 0.12), (0.18, 0.26)], 10, True, False), M(0, 0, 5.9), "stone", "cyl")
    a.add(sphere(0.37, 12, 8), M(0, 0, 6.5), "stone_dark", "cyl")
    return dict(Body=a)


def panel_4(L):
    a = Acc()
    W = L - 2 * INSET[3]
    a.add(box(W, 0.86, 1.0, 0.06), M(0, 0, 0.5), "stone", "along")
    a.add(box(W, 1.04, 0.2, 0.06), M(0, 0, 1.08), "rock_c", "along")
    for z in (1.55, 4.9):
        a.add(box(W, 0.18, 0.16, 0.03), M(0, 0, z), "iron_dark", "along")
    a.add(box(W, 0.1, 0.1, 0.0), M(0, 0, 4.4), "iron_dark", "along")
    inner = L - 1.0
    xs = [x - inner / 2 for x in spread(inner, 0.72)]
    for x in xs:
        bar(a, (x, 0, 1.15), (x, 0, 5.4), 0.065, "iron_dark", 5)
        spear(a, x, 5.36, "iron_dark")
    for p, q in zip(xs, xs[1:]):
        ring(a, (p + q) / 2, 4.65, 0.17, 0.035, "purple", 8)
    return dict(Body=a)


def leaf_4(W):
    a = Acc()
    lo = CLEAR
    top = lambda x: 4.9 + 1.0 * math.sin(0.5 * math.pi * x / W)  # noqa: E731
    for x in (0.1, W - 0.1):
        a.add(box(0.18, 0.18, top(x) - lo, 0.03), M(x, 0, (top(x) + lo) / 2), "iron_dark")
    for z, r in ((lo + 0.12, 0.2), (1.75, 0.14), (4.3, 0.14)):
        a.add(box(W - 0.2, r, r, 0.02), M(W / 2, 0, z), "iron_dark", "along")
    arch = [(x, 0, top(x)) for x in [0.1 + (W - 0.2) * k / 10 for k in range(11)]]
    a.add(tube(arch, 0.1, 6, hint=Vector((0, 1, 0))), M(), "iron_dark", "cyl")
    inner = W - 0.4
    for x in spread(inner, 0.6):
        x += 0.2
        bar(a, (x, 0, lo + 0.1), (x, 0, top(x) + 0.3), 0.06, "iron_dark", 5)
        spear(a, x, top(x) + 0.26, "iron_dark")
    for sx, x in ((1, 0.22), (-1, W - 0.22)):
        r = min(0.42, W * 0.16)
        scroll(a, x, 1.1, r, 0.045, "purple", sx, 1)
    ring(a, W / 2, 3.0, min(0.62, W * 0.27), 0.07, "iron_dark", 18)
    for sy in (-1, 1):  # a purple star in the ring
        U.star(a, M(W / 2, sy * 0.07, 3.0), min(0.46, W * 0.2), "purple")
    for z in (1.0, 4.0):
        a.add(cyl(0.15, 0.15, 0.36, 8, 0.03), M(0.1, 0, z), "iron_dark", "cyl")
    a.add(box(0.26, 0.34, 0.5, 0.04), M(W - 0.14, 0, 2.3), "gold")
    return dict(Leaf=a)


# ---------------------------------------------------------------------------
# 5. Gilded royal
# ---------------------------------------------------------------------------

def post_5():
    a = Acc()
    a.add(box(1.2, 1.2, 1.3, 0.07), M(0, 0, 0.65), "marble")
    a.add(lathe([(0.56, 0), (0.56, 0.12), (0.47, 0.2)], 16, True, False), M(0, 0, 1.3), "gold_deep", "cyl")
    a.add(lathe([(0.46, 0), (0.48, 1.6), (0.42, 4.7)], 16, True, False), M(0, 0, 1.45), "marble", "cyl", u_repeat=2)
    a.add(lathe([(0.42, 0), (0.54, 0.12), (0.5, 0.24)], 16, True, True), M(0, 0, 6.05), "gold_deep", "cyl")
    a.add(box(1.2, 1.2, 0.34, 0.08), M(0, 0, 6.45), "marble")
    a.add(lathe([(0.34, 0), (0.16, 0.14), (0.4, 0.46), (0.42, 0.62), (0.22, 0.8), (0.1, 0.92), (0.14, 1.02), (0, 1.36)], 12), M(0, 0, 6.6), "gold_deep", "cyl")
    return dict(Body=a)


def rosette(a, x, z, r):
    for sy in (-1, 1):
        T = M(x, sy * 0.1, z, rz=0 if sy < 0 else 180)
        a.add(cyl(r, r, 0.14, 18, 0.04), T @ M(0, 0.07, 0, rx=90), "gold_deep", "cyl")
        a.add(cyl(r * 0.76, r * 0.76, 0.08, 16, 0.02), T @ M(0, 0, 0, rx=90), "marble", "cyl")
        U.star(a, T @ M(0, -0.1, 0), r * 0.62, "gold_deep")


def panel_5(L):
    a = Acc()
    W = L - 2 * INSET[4]
    a.add(box(W, 0.9, 1.0, 0.05), M(0, 0, 0.5), "marble", "along")
    a.add(box(W, 0.98, 0.14, 0.03), M(0, 0, 0.72), "gold_deep", "along")
    a.add(box(W, 1.08, 0.2, 0.06), M(0, 0, 1.12), "marble", "along")
    a.add(box(W, 0.2, 0.18, 0.03), M(0, 0, 1.6), "iron_dark", "along")
    a.add(box(W, 0.24, 0.22, 0.05), M(0, 0, 5.6), "gold_deep", "along")
    inner = L - 1.0
    for x in spread(inner, 0.72):
        t = 2 * x / inner - 1
        z = 5.85 + 0.6 * t * t
        bar(a, (x - inner / 2, 0, 1.2), (x - inner / 2, 0, z), 0.065, "iron_dark", 5)
        spear(a, x - inner / 2, z - 0.04, "gold_deep", 1.1)
    if L > 2.5:
        rosette(a, 0, 3.6, 0.62)
        for sx in (-1, 1):
            scroll(a, sx * 0.62, 3.6, min(0.4, L * 0.09), 0.05, "gold_deep", sx, 1)
            scroll(a, sx * 0.62, 3.6, min(0.4, L * 0.09), 0.05, "gold_deep", sx, -1)
    return dict(Body=a)


def leaf_5(W):
    a = Acc()
    lo = CLEAR
    top = lambda x: 5.4 + 1.3 * math.sin(0.5 * math.pi * x / W)  # noqa: E731
    for x in (0.12, W - 0.12):
        a.add(box(0.22, 0.24, top(x) - lo, 0.04), M(x, 0, (top(x) + lo) / 2), "gold_deep")
    a.add(box(W - 0.2, 0.2, 1.2, 0.04), M(W / 2, 0, lo + 0.62), "marble")
    for z in (lo + 0.1, lo + 1.25, 4.9):
        a.add(box(W - 0.2, 0.26, 0.2, 0.04), M(W / 2, 0, z), "gold_deep", "along")
    arch = [(x, 0, top(x)) for x in [0.12 + (W - 0.24) * k / 12 for k in range(13)]]
    a.add(tube(arch, 0.13, 6, hint=Vector((0, 1, 0))), M(), "gold_deep", "cyl")
    for x in spread(W - 0.46, 0.58):
        x += 0.23
        bar(a, (x, 0, 1.5), (x, 0, top(x) + 0.3), 0.06, "iron_dark", 5)
        spear(a, x, top(x) + 0.24, "gold_deep", 1.15)
    r = min(0.8, W * 0.3)
    rosette(a, W / 2, 3.25, r)
    for sx, x in ((1, 0.24), (-1, W - 0.24)):
        for sz, z in ((-1, 4.6), (1, 1.95)):
            scroll(a, x, z, min(0.36, W * 0.13), 0.05, "gold_deep", sx, sz)
    for sy in (-1, 1):
        U.star(a, M(W / 2, sy * 0.13, lo + 0.68), 0.34, "gold_deep")
    a.add(lathe([(0.1, 0), (0.24, 0.18), (0.12, 0.36), (0, 0.62)], 10), M(W - 0.2, 0, top(W) + 0.02), "gold_deep", "cyl")
    return dict(Leaf=a)


# ---------------------------------------------------------------------------
# 6. Starlight crystal
# ---------------------------------------------------------------------------

def crystal(a, T, r, h, cell="lilac", sides=6, tip=0.3):
    a.add(lathe([(r * 0.8, 0), (r, h * 0.25), (r * 0.9, h * (1 - tip)), (0, h)], sides), T, cell, "cyl")


def post_6():
    b, c, g = Acc(), Acc(), Acc()
    b.add(lathe([(0.6, 0), (0.6, 0.35), (0.5, 0.5)], 8, True, True), M(rz=22.5), "night", "cyl")
    b.add(lathe([(0.5, 0), (0.55, 0.08), (0.5, 0.18)], 16, True, True), M(0, 0, 0.5), "silver", "cyl")
    crystal(c, M(0, 0, 0.55), 0.44, 7.9)
    for k in range(4):  # shards leaning out round the foot
        ang = 90 * k + 45
        T = M(0.34 * math.cos(math.radians(ang)), 0.34 * math.sin(math.radians(ang)), 0.4, rz=ang, ry=16)
        crystal(c, T, 0.15, 1.35 if k % 2 else 0.95, tip=0.4)
    b.add(lathe([(0.42, 0), (0.5, 0.08), (0.42, 0.2)], 12, True, True), M(0, 0, 5.7), "silver", "cyl")
    g.add(cyl(0.17, 0.12, 5.6, 6, 0), M(0, 0, 0.7), "white", "cyl")
    return dict(Body=b, Crystal=c, Glow=g)


def panel_6(L):
    b, c, g, p = Acc(), Acc(), Acc(), Acc()
    rng = random.Random(int(L * 11))
    W = L - 2 * INSET[5]
    b.add(box(W, 0.8, 0.44, 0.09), M(0, 0, 0.22), "night", "along")
    g.add(box(W, 0.3, 0.1, 0), M(0, 0, 0.44), "white", "along")
    for x in spread(L - 1.3, 0.95):
        x -= (L - 1.3) / 2
        s = rng.uniform(0.8, 1.2)
        crystal(c, M(x, rng.choice((-0.24, 0.24)), 0.34, ry=rng.uniform(-14, 14), rx=rng.uniform(-10, 10)), 0.13 * s, 1.0 * s, tip=0.4)
    # two ribbons of light that cross between the posts, hung with little stars
    n = 12
    for sgn, acc in ((1, g), (-1, p)):
        pts = [(-W / 2 + W * i / n, 0, 3.9 + sgn * 0.8 * math.cos(2 * math.pi * i / n)) for i in range(n + 1)]
        acc.add(tube(pts, 0.07, 5, hint=Vector((0, 1, 0))), M(), "white", "cyl")
    p.add(tube([(-W / 2, 0, 6.2), (W / 2, 0, 6.2)], 0.07, 5, hint=Vector((0, 1, 0))), M(), "white", "cyl")
    if L > 3:
        U.star(b, M(0, 0, 3.9), 0.42, "silver")
    return dict(Body=b, Crystal=c, GlowCyan=g, GlowPink=p)


def leaf_6(W):
    b, c, g, p = Acc(), Acc(), Acc(), Acc()
    lo = CLEAR
    top = lambda x: 5.6 + 1.3 * math.sin(0.5 * math.pi * x / W)  # noqa: E731
    for x in (0.12, W - 0.12):
        b.add(box(0.2, 0.22, top(x) - lo, 0.05), M(x, 0, (top(x) + lo) / 2), "silver")
    b.add(box(W - 0.2, 0.26, 0.5, 0.06), M(W / 2, 0, lo + 0.25), "night", "along")
    arch = [(x, 0, top(x)) for x in [0.12 + (W - 0.24) * k / 12 for k in range(13)]]
    b.add(tube(arch, 0.12, 6, hint=Vector((0, 1, 0))), M(), "silver", "cyl")
    xs = [0.3 + x for x in spread(W - 0.6, 0.75)]
    for i, x in enumerate(xs):
        crystal(c, M(x, 0, top(x) + 0.02), 0.14, 0.75 + 0.35 * x / W, tip=0.45)
    r = min(0.95, W * 0.36)
    cx, cz = W / 2, 3.5
    ring(b, cx, cz, r, 0.08, "silver", 20)
    for sy in (-1, 1):
        U.star(p, M(cx, sy * 0.05, cz), r * 0.72, "white")
    for k in range(8):  # light running out from the star to the frame
        ang = math.pi * k / 4
        ux, uz = math.cos(ang), math.sin(ang)
        reach = min((W / 2 - 0.2) / max(abs(ux), 1e-6), ((top(cx) - cz) if uz > 0 else (cz - lo - 0.5)) / max(abs(uz), 1e-6))
        reach = min(reach, 9)
        if reach > r + 0.1:
            bar(g, (cx + ux * r, 0, cz + uz * r), (cx + ux * reach, 0, cz + uz * reach), 0.055, "white", 5)
    g.add(box(W - 0.3, 0.3, 0.08, 0), M(W / 2, 0, lo + 0.3), "white", "along")
    return dict(Leaf=b, LeafCrystal=c, LeafGlowCyan=g, LeafGlowPink=p)


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------
POSTS = [post_1, post_2, post_3, post_4, post_5, post_6]
PANEL = [panel_1, panel_2, panel_3, panel_4, panel_5, panel_6]
LEAF = [leaf_1, leaf_2, leaf_3, leaf_4, leaf_5, leaf_6]


def gate(tier, L):
    """Both leaves, closed: the left one from its hinge to the middle, and its mirror image."""
    def make():
        hinge = -L / 2 + HINGE[tier]
        out = {}
        for part, acc in LEAF[tier](-hinge - 0.03).items():
            acc.bm.transform(Matrix.Translation((hinge, 0, 0)))
            other = Acc()
            other.bm.free()
            other.bm = acc.bm.copy()
            other.bm.transform(Matrix.Diagonal((-1, 1, 1, 1)))
            bmesh.ops.reverse_faces(other.bm, faces=other.bm.faces[:])
            out[part.replace("Leaf", "LeafL", 1)] = acc
            out[part.replace("Leaf", "LeafR", 1)] = other
        return out
    return make


def models_for(tiers):
    for i in tiers:
        U.MODELS["Fence_T%d_Post" % (i + 1)] = POSTS[i]
        for k, L in enumerate(PANELS):
            U.MODELS["Fence_T%d_Panel%d" % (i + 1, k + 1)] = lambda i=i, L=L: PANEL[i](L)
        for k, L in enumerate(GATES):
            U.MODELS["Fence_T%d_Gate%d" % (i + 1, k + 1)] = gate(i, L)


U.MODELS = {}
models_for(range(6))
PACKS = [os.path.join(K.ROOT, "Shops", name) for name in ("FarmPack_Fences.glb", "FarmPack_FencesW2.glb")]


def write_shapes():
    """The size and middle of every mesh, in the game's axes (X along the fence, Y up)."""
    import json
    models = {}
    for pack in PACKS:
        d = open(pack, "rb").read()
        js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
        for n in js["nodes"]:
            name, part = n["name"].split("__")
            acc = js["accessors"][js["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
            lo, hi = acc["min"], acc["max"]  # the row offset is on the node, so these are the model's own
            models.setdefault(name, {})[part] = [(a + b) / 2 for a, b in zip(lo, hi)] + [b - a for a, b in zip(lo, hi)]

    def num(v):
        return ("%.3f" % v).rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < 5e-4 else ("%.3f" % v).rstrip("0").rstrip(".")

    out = ["--!strict", "-- Written by assets/blender/fences.py and fences_w2.py. Don't edit by hand.",
           "-- Every mesh in FarmPack_Fences and FarmPack_FencesW2: { middle x, y, z, size x, y, z } in studs, with X", "-- along the section, the ground at Y = 0 and the section's middle at X = 0.", "return {",
           "\tPANELS = { %s }," % ", ".join("%g" % v for v in PANELS), "\tGATES = { %s }," % ", ".join("%g" % v for v in GATES),
           "\tINSET = { %s }, -- a panel's ends, from the middle of the post" % ", ".join("%g" % v for v in INSET),
           "\tHINGE = { %s }, -- a leaf's hinge, from the middle of the post" % ", ".join("%g" % v for v in HINGE),
           "\tMODELS = {"]
    for name in sorted(models):
        out.append("\t\t%s = {" % name)
        for part in sorted(models[name]):
            out.append("\t\t\t%s = { %s }," % (part, ", ".join(num(v) for v in models[name][part])))
        out.append("\t\t},")
    out += ["\t} :: { [string]: { [string]: { number } } },", "}", ""]
    open(SHAPES, "w").write("\n".join(out))


U.PREVIEW_PREFIX = "fences"
U.SHOTS = {
    "gates": ((1800, 1150), ((-9, -42, 17), (0, 0, 2.6), 36)),
    "close_a": ((1500, 800), ((-3, -25, 5.5), (-0.4, 0, 2.6), 31)),
    "close_b": ((1500, 800), ((-3, -25, 6.5), (-0.4, 0, 3.7), 31)),
    "pens": ((1700, 1050), ((-20, -50, 34), (-1, 4, 0), 36)),
}

def duplicate(objs):
    import bpy
    out = []
    for o in objs:
        c = o.copy()
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return out


def layout(kind, place):
    _looks.clear()  # the last picture's materials are gone
    parts = place.__closure__[[c for c in place.__code__.co_freevars].index("parts")].cell_contents

    def put(name, T, only=None):
        for o in duplicate(parts[name]):
            if only and not o.name.split("__")[1].startswith(only):
                o.hide_render = True
                continue
            look(o)
            o.matrix_world = T @ Matrix.Translation((-o.location.x, 0, 0)) @ o.matrix_world

    def run(t, x, y, rz=0, n=1, gate_at=None, opened=0.0, first=True):
        """n 8-stud sections from (x, y) along rz."""
        R = M(x, y, 0, rz=rz)
        for i in range(n):
            if first or i:
                put("Fence_T%d_Post" % t, R @ M(8 * i))
            if i == gate_at:
                for side, sx in (("LeafL", -1), ("LeafR", 1)):
                    h = sx * (4 - HINGE[t - 1])
                    put("Fence_T%d_Gate3" % t, R @ M(8 * i + 4 + h, 0, 0, rz=-sx * -opened) @ M(-h), side)
            else:
                put("Fence_T%d_Panel6" % t, R @ M(8 * i + 4))
        put("Fence_T%d_Post" % t, R @ M(8 * n, s=0.97))  # slimmer, as in the game

    new = [t for t in range(7, 10) if "Fence_T%d_Post" % t in parts]
    if new and kind == "gates":
        for k, t in enumerate(new):
            run(t, -27.5 + 19.5 * k, 0, 0, 2, 0, 0)
    elif new and kind == "close":
        for k, t in enumerate(new):
            run(t, -14.6 + 10.6 * k, 0, 0, 1, None)
    elif new:
        for k, t in enumerate(new):
            x, y = -29 + 21 * k, -4
            run(t, x, y, 0, 2, 0, 75)
            run(t, x + 16, y, 90, 2, None, 0, False)
            run(t, x, y + 16, 0, 2, None)
            run(t, x, y, 90, 2, None, 0, False)
    elif kind == "gates":
        for t in range(1, 7):
            run(t, -25 + 26 * ((t - 1) % 2), 12 - 12 * ((t - 1) // 2), 0, 3, 1)
    elif kind in ("close_a", "close_b"):
        for k in range(3):
            run((1 if kind == "close_a" else 4) + k, -13.2 + 9.2 * k, 0, 0, 1, 0)
    else:
        for t, x, y in ((1, -27, -8), (2, -8, -8), (3, 11, -8), (4, -27, 14), (5, -8, 14), (6, 11, 14)):
            run(t, x, y, 0, 2, 0, 75)
            run(t, x + 16, y, 90, 2, None, 0, False)
            run(t, x, y + 16, 0, 2, None)
            run(t, x, y, 90, 2, None, 0, False)


_looks = {}


def look(o):
    """Neon and glass, roughly as the game shows them."""
    import bpy
    part = o.name.split("__")[1]
    for kind, rgb in {"GlowTeal": (70, 255, 214), "GlowAmber": (255, 150, 40), "GlowFire": (255, 92, 30), "GemAmber": (255, 140, 30), "GemRuby": (255, 50, 40)}.items():
        if kind in part:
            m = _looks.get(kind)
            if not m:
                m = _looks[kind] = bpy.data.materials.new(kind)
                m.use_nodes = True
                b = m.node_tree.nodes["Principled BSDF"]
                b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = U.srgb(rgb)
                b.inputs["Emission Strength"].default_value = 1.6 if "Glow" in kind else 0.35
                b.inputs["Roughness"].default_value = 0.1
                if "Gem" in kind:
                    b.inputs["Alpha"].default_value = 0.8
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(m)
            return
    colour = (150, 110, 255) if "Glow" in part else None
    if "GlowCyan" in part:
        colour = (90, 225, 255)
    elif "GlowPink" in part:
        colour = (255, 130, 220)
    crystal_part = "Crystal" in part
    if not colour and not crystal_part:
        return
    key = "crystal" if crystal_part else str(colour)
    if key not in _looks:
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        rgba = U.srgb(colour or (206, 190, 255))
        b.inputs["Base Color"].default_value = rgba
        if colour:
            b.inputs["Emission Color"].default_value = rgba
            b.inputs["Emission Strength"].default_value = 1.6
        else:
            b.inputs["Alpha"].default_value = 0.6
            b.inputs["Roughness"].default_value = 0.1
        _looks[key] = m
    o.data = o.data.copy()
    o.data.materials.clear()
    o.data.materials.append(_looks[key])


U.layout = layout
_export = U.export


def export():
    _export()
    write_shapes()


U.export = export

if __name__ == "__main__":
    U.main()
