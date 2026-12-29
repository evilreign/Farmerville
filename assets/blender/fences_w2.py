"""Farmerville player fences for the rarities past Mythic: tiers 7 to 9, in a file of their own, so
that the first six (fences.py) don't have to be imported again.

  7  Glowcap Grove    twisted roots under one big glowing mushroom cap    (World 2 zones 4 and 5)
  8  Amber Tusk       ivory tusks round a block of amber                  (zones 6 and 7)
  9  Eternal Sun      obsidian and gold, a sun in every section           (zones 8 and 9)

Run (Blender 5.x as a Python module):
    python assets/blender/fences_w2.py
    python assets/blender/fences_w2.py --previews gates --scale 50 --no-export
Writes assets/Shops/FarmPack_FencesW2.glb, and FenceShapes.luau for both files together. Names, options
and rules are those of fences.py. Glow... parts become neon and Gem... parts glass in the game
(Models/FenceMesh.luau). Alex has trypophobia: big single shapes, no clusters, spots or rows of small holes.
"""
import math
import os

import fences as F  # noqa: I001  (first: loads bpy and sets up the path)
import market as K
import market_textures as MT
import upgrade_shops as U
from fences import CLEAR, bar, beam, ring, spread
from market import M, Acc, box, cage, cyl, lathe, prism, sphere, tube
from mathutils import Vector

U.ATLAS = os.path.join(K.TEX, "fences_w2_atlas.png")
U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_FencesW2.glb")
U.NEW_CELLS = {
    "face_rosie": ("bark", MT.cell_wood, (104, 80, 92)),
    "face_fenwick": ("bark_light", MT.cell_wood, (146, 112, 112)),
    "face_marina": ("cap", MT.cell_grad, (38, 186, 170)),
    "face_barley": ("cap_deep", MT.cell_grad, (22, 132, 134)),
    "face_mason": ("moss", MT.cell_leafy, (84, 150, 96)),
    "cork": ("bone", MT.cell_grad, (244, 230, 198)),
    "stripe_pink": ("bone_dark", MT.cell_grad, (206, 178, 132)),
    "stripe_green": ("basalt", MT.cell_grad, (96, 98, 116)),
    "stripe_blue": ("gold_deep", MT.cell_grad, (232, 176, 62)),
    "stripe_gold": ("obsidian", MT.cell_grad, (62, 52, 72)),
    "stripe_rust": ("obsidian_light", MT.cell_grad, (92, 76, 102)),
    "bricks": ("leather", U.cell_leather, (150, 92, 54)),
}
UP = Vector((0, 1, 0))


def curve(pts, n=5):
    """A smooth line through the points (Catmull-Rom)."""
    p = [Vector(q) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


def horn(a, pts, r, cell, tip=0.04, sides=7, n=5, blunt=0.0):
    """A tusk or a root along the points: thick at the start, thin at the end."""
    line = curve(pts, n)
    last = len(line) - 1
    a.add(tube(line, [max(tip, r * (1 - (1 - blunt) * (k / last) ** 1.4)) for k in range(last + 1)], sides, hint=UP), M(), cell, "cyl")


# ---------------------------------------------------------------------------
# 7. Glowcap grove
# ---------------------------------------------------------------------------

def mushroom(b, g, T, r, squash=0.95):
    """One smooth cap: teal on top, light coming out from under it."""
    b.add(lathe([(r * 0.98, -0.02 * r), (r, 0.12 * r), (r * 0.93, squash * 0.45 * r), (r * 0.74, squash * 0.74 * r), (r * 0.42, squash * 0.95 * r), (0, squash * 1.03 * r)], 18, True, False), T, "cap", "cyl")
    b.add(tube([(r * math.cos(t), r * math.sin(t), 0.02 * r) for t in [2 * math.pi * k / 16 for k in range(17)]], 0.09 * r, 5, caps=False, hint=Vector((0, 0, 1))), T, "cap_deep", "cyl")
    g.add(lathe([(r * 0.3, -0.24 * r), (r * 0.9, -0.03 * r)], 16, True, True), T, "white", "cyl")


def post_7():
    b, g = Acc(), Acc()
    trunk = [(0, 0, 0), (0.06, 0.03, 2.2), (-0.06, -0.03, 4.6), (0, 0, 7.6)]
    horn(b, trunk, 0.46, "bark", 0.27, 9, 4, 0.58)
    for k in range(3):  # roots that climb the trunk
        t0 = 2 * math.pi * k / 3 + 0.5
        pts = []
        for i in range(7):
            f = i / 6
            r = 0.56 * (1 - f) ** 2 + 0.33
            pts.append((min(0.6, r) * math.cos(t0 + 3.6 * f), min(0.58, r) * math.sin(t0 + 3.6 * f), 0.06 + 6.6 * f))
        horn(b, pts, 0.17, "bark_light", 0.05, 5, 2)
    b.add(lathe([(0.27, 0), (0.42, 0.14), (0.27, 0.3)], 12, True, True), M(0, 0, 7.1), "cream", "cyl")
    mushroom(b, g, M(0, 0, 7.75), 0.92)
    return dict(Body=b, GlowTeal=g)


def leaf_shape(a, T, L, w, cell="moss"):
    a.add(prism([(0, 0), (w * 0.42, L * 0.3), (w * 0.5, L * 0.55), (w * 0.28, L * 0.82), (0, L), (-w * 0.28, L * 0.82), (-w * 0.5, L * 0.55), (-w * 0.42, L * 0.3)], 0.1, 0.03), T, cell, "xz", back_ny=2)


def wave(W, z, h, turns, phase, y=0.0, n=20):
    return [(-W / 2 + W * i / n, y * math.cos(math.pi * turns * i / n + phase), z + h * math.sin(math.pi * turns * i / n + phase)) for i in range(n + 1)]


def panel_7(L):
    b, g = Acc(), Acc()
    W = L - 2 * F.INSET[6]
    b.add(tube([(-W / 2, 0, 0.4), (-W / 6, 0, 0.47), (W / 6, 0, 0.41), (W / 2, 0, 0.45)], [0.42, 0.47, 0.44, 0.42], 9, hint=UP), M(), "bark", "along")
    b.add(tube([(-W / 2, 0, 0.73), (0, 0, 0.83), (W / 2, 0, 0.76)], [(0.34, 0.14), (0.38, 0.16), (0.34, 0.14)], 7, hint=UP), M(), "moss", "along")
    turns = max(1, round(L / 2.7))
    b.add(tube(wave(W, 3.35, 1.25, turns, 0, 0.17), 0.17, 6, hint=UP), M(), "bark", "cyl")
    b.add(tube(wave(W, 3.35, 1.25, turns, math.pi, 0.17), 0.17, 6, hint=UP), M(), "bark_light", "cyl")
    b.add(tube(wave(W, 6.05, 0.12, max(1, turns - 1), 0.6), 0.2, 7, hint=UP), M(), "bark", "cyl")
    g.add(tube([(p[0], p[1], p[2] + 0.24) for p in wave(W, 6.05, 0.12, max(1, turns - 1), 0.6)], 0.055, 5, hint=UP), M(), "white", "cyl")
    if L > 5:  # one lantern flower hangs in the middle, between two leaves
        b.add(tube([(0, 0, 6.0), (0, 0, 5.4)], 0.06, 5), M(), "bark_light", "cyl")
        mushroom(b, g, M(0, 0, 5.05), 0.5, 0.85)
        for sx in (-1, 1):
            leaf_shape(b, M(sx * 0.1, 0, 5.9, ry=sx * 112), 1.15, 0.55)
    return dict(Body=b, GlowTeal=g)


def leaf_7(W):
    b, g = Acc(), Acc()
    lo = CLEAR
    top = lambda x: 4.9 + 1.5 * math.sin(0.5 * math.pi * x / W)  # noqa: E731
    n = max(2, round((W - 0.1) / 0.72))
    w = (W - 0.08) / n
    for i in range(n):  # wide boards, rounded together at the top
        x = 0.04 + w * (i + 0.5)
        h0, h1 = top(x - w / 2) - lo, top(x + w / 2) - lo
        b.add(prism([(-w / 2 + 0.02, 0), (w / 2 - 0.02, 0), (w / 2 - 0.02, h1), (-w / 2 + 0.02, h0)], 0.24, 0.04), M(x, 0, lo), "bark_light" if i % 2 else "bark", "xz", back_ny=2, rot=False)
    arch = [(x, 0, top(x)) for x in [0.03 + (W - 0.06) * k / 10 for k in range(11)]]
    b.add(tube(arch, 0.2, 7, hint=UP), M(), "bark", "cyl")
    g.add(tube([(p[0], 0, p[2] + 0.22) for p in arch], 0.055, 5, hint=UP), M(), "white", "cyl")
    r = min(0.85, W * 0.33)
    for sy in (-1, 1):
        for z in (0.95, 4.35):
            b.add(box(W - 0.1, 0.14, 0.32, 0.05), M(W / 2, sy * 0.17, z), "cap_deep", "along")
        # a mushroom, big and flat, on each face
        T = M(W / 2, sy * 0.2, 2.75)
        b.add(prism([(-0.2 * r, -1.15 * r), (0.2 * r, -1.15 * r), (0.15 * r, 0), (-0.15 * r, 0)], 0.16, 0.04), T, "cream", "xz", back_ny=2)
        dome = [(r * math.cos(t), r * 0.85 * math.sin(t)) for t in [math.pi * k / 10 for k in range(11)]]
        b.add(prism(dome, 0.2, 0.05), T @ M(0, 0, 0.05), "cap", "xz", back_ny=2)
        g.add(box(2 * r * 0.92, 0.2, 0.13, 0.0), T, "white", "along")
    return dict(Leaf=b, LeafGlowTeal=g)


# ---------------------------------------------------------------------------
# 8. Amber tusk
# ---------------------------------------------------------------------------

def gem(a, T, r, h, sides=6):
    a.add(lathe([(0, 0), (r * 0.72, h * 0.16), (r, h * 0.42), (r * 0.8, h * 0.7), (0, h)], sides), T, "white", "cyl")


def post_8():
    b, a, g = Acc(), Acc(), Acc()
    b.add(box(1.2, 1.2, 0.9, 0.14), M(0, 0, 0.45), "basalt")
    b.add(lathe([(0.52, 0), (0.44, 0.5), (0.4, 4.0), (0.5, 4.5)], 8, True, True), M(0, 0, 0.85, rz=22.5), "basalt", "cyl")
    for z in (1.6, 4.35):
        b.add(cyl(0.53, 0.53, 0.34, 12, 0.07), M(0, 0, z), "leather", "cyl")
    for k in range(4):  # four tusks hold the amber like a claw
        T = M(rz=90 * k + 45)
        horn(b, [Vector(p) @ T.to_3x3().transposed() for p in ((0.44, 0, 3.9), (0.6, 0, 5.4), (0.62, 0, 6.8), (0.3, 0, 8.3))], 0.19, "bone", 0.045, 7, 4)
    gem(a, M(0, 0, 5.3), 0.46, 2.3)
    g.add(lathe([(0, 0), (0.2, 0.55), (0, 1.3)], 6), M(0, 0, 5.75), "white", "cyl")
    return dict(Body=b, GemAmber=a, GlowAmber=g)


def bone(a, p, q, r, cell="bone", knob=1.0):
    """A big long bone with two knuckles on each end."""
    p, q = Vector(p), Vector(q)
    pts = [p.lerp(q, f) for f in (0, 0.12, 0.5, 0.88, 1)]
    a.add(tube(pts, [r * 1.25, r, r * 0.86, r, r * 1.25], 8, hint=UP), M(), cell, "cyl")
    if knob:
        d = (q - p).normalized()
        side = Vector((-d.z, 0, d.x))
        for e in (p, q):
            for s in (-1, 1):
                a.add(sphere(r * 1.12, 9, 6), M(*(e + side * s * r * 0.85)), cell, "cyl")


def panel_8(L):
    b, a = Acc(), Acc()
    W = L - 2 * F.INSET[7]
    b.add(box(W, 0.95, 0.95, 0.14), M(0, 0, 0.47), "basalt", "along")
    b.add(box(W, 1.06, 0.22, 0.08), M(0, 0, 1.0), "bone_dark", "along")
    bone(b, (-W / 2 + 0.2, 0, 5.5), (W / 2 - 0.2, 0, 5.5), 0.24)
    if L > 3:
        # two mammoth tusks cross their tips over a piece of amber
        for sx in (-1, 1):
            s = min(1.0, W / 5.2)
            horn(b, [(sx * W * 0.47, 0, 1.05), (sx * W * 0.42, 0, 2.9), (sx * W * 0.22, 0, 4.35), (-sx * 0.25 * s, sx * 0.14, 4.75)], 0.33, "bone", 0.06, 8, 5)
            horn(b, [(sx * W * 0.24, 0, 1.05), (sx * W * 0.22, 0, 1.9), (sx * W * 0.12, 0, 2.6), (sx * 0.3 * s, 0, 2.75)], 0.22, "bone_dark", 0.05, 7, 4)
        gem(a, M(0, 0, 2.7), 0.44 * max(s, 0.7), 1.55)
    else:
        for sx in (-1, 1):
            horn(b, [(sx * W * 0.36, 0, 1.05), (sx * W * 0.4, 0, 3.0), (sx * W * 0.05, sx * 0.1, 4.9)], 0.24, "bone", 0.05, 7, 5)
        gem(a, M(0, 0, 2.2), 0.24, 1.0)
    return dict(Body=b, GemAmber=a)


def leaf_8(W):
    b, a = Acc(), Acc()
    lo = CLEAR
    b.add(box(0.34, 0.4, 4.9, 0.08), M(0.17, 0, lo + 2.45), "leather")
    b.add(box(0.26, 0.34, 6.1, 0.07), M(W - 0.14, 0, lo + 3.05), "leather")
    horn(b, [(0.17, 0, 4.7), (0.24, 0, 5.7), (W * 0.5, 0, 6.35), (W - 0.02, 0, 6.6)], 0.3, "bone", 0.14, 8, 5)  # with its mirror image: an arch of two tusks
    for z in (0.75, 4.75):
        b.add(tube([(0.2, 0, z), (W - 0.15, 0, z)], 0.21, 8, hint=UP), M(), "bone_dark", "along")
    r = min(0.46, W * 0.17)
    c = Vector((W / 2, 0, 2.75))
    for x, z in ((0.32, 0.95), (W - 0.28, 0.95), (0.32, 4.55), (W - 0.28, 4.55)):  # four bones meet at the amber
        q = Vector((x, 0, z))
        d = (q - c).normalized()
        b.add(tube([c + d * r * 0.7, c.lerp(q, 0.6), q], [0.13, 0.15, 0.2], 7, hint=UP), M(), "bone", "cyl")
    ring(b, c.x, c.z, r * 1.2, 0.12, "leather", 16)
    gem(a, M(c.x, 0, c.z - r * 1.35), r, r * 2.7)
    for z in (0.95, 4.4):
        for sy in (-1, 1):
            b.add(box(min(0.9, W * 0.4), 0.08, 0.26, 0.03), M(min(0.9, W * 0.4) / 2, sy * 0.23, z), "basalt", "along")
    return dict(Leaf=b, LeafGemAmber=a)


# ---------------------------------------------------------------------------
# 9. Eternal sun
# ---------------------------------------------------------------------------

def post_9():
    b, a, g = Acc(), Acc(), Acc()
    b.add(box(1.2, 1.2, 1.0, 0.08), M(0, 0, 0.5), "obsidian")
    b.add(box(1.24, 1.24, 0.2, 0.06), M(0, 0, 1.08), "gold_deep")
    b.add(cyl(0.7, 0.54, 5.5, 4, 0.05), M(0, 0, 1.15, rz=45), "obsidian_light", "cyl")
    b.add(box(1.0, 1.0, 0.22, 0.06), M(0, 0, 6.68), "gold_deep")
    b.add(cyl(0.44, 0.78, 0.42, 4, 0.04), M(0, 0, 6.78, rz=45), "obsidian", "cyl")
    b.add(box(1.18, 1.18, 0.2, 0.06), M(0, 0, 7.28), "gold_deep")
    for k in range(4):  # a line of fire up each side, and a gold claw at each corner
        g.add(box(0.17, 0.05, 4.4, 0.0), M(rz=90 * k) @ M(0, -0.435, 3.85, rx=-1.2), "white", "along")
        T = M(rz=90 * k + 45).to_3x3()
        horn(b, [T @ Vector(p) for p in ((0.62, 0, 7.3), (0.66, 0, 7.9), (0.42, 0, 8.5))], 0.13, "gold_deep", 0.03, 6, 4)
    gem(a, M(0, 0, 7.42), 0.42, 2.2, 4)
    return dict(Body=b, GemRuby=a, GlowFire=g)


def sun_rays(b, g, cx, cz, r, angles, reach, fire=True):
    """Gold blades from the sun out to the frame, and thin lines of fire between them."""
    for i, t in enumerate(angles):
        u = Vector((math.cos(t), 0, math.sin(t)))
        n = Vector((-u.z, 0, u.x))
        far = reach(u)
        if far <= r + 0.15:
            continue
        c = Vector((cx, 0, cz))
        if i % 2 == 0:
            p, q = c + u * r * 0.9, c + u * far
            w0, w1 = 0.2, 0.07
            poly = [p - n * w0, q - n * w1, q + n * w1, p + n * w0]
            b.add(prism([(v.x, v.z) for v in poly], 0.2, 0.04), M(), "gold_deep", "xz", back_ny=2)
        elif fire:
            bar(g, c + u * r * 0.95, c + u * far, 0.065, "white", 5)


def panel_9(L):
    b, g = Acc(), Acc()
    W = L - 2 * F.INSET[8]
    b.add(box(W, 0.92, 1.0, 0.07), M(0, 0, 0.5), "obsidian", "along")
    g.add(box(W, 0.97, 0.12, 0.0), M(0, 0, 0.55), "white", "along")
    b.add(box(W, 1.06, 0.2, 0.06), M(0, 0, 1.08), "gold_deep", "along")
    b.add(box(W, 0.34, 0.34, 0.07), M(0, 0, 5.75), "obsidian", "along")
    b.add(box(W, 0.42, 0.14, 0.04), M(0, 0, 5.99), "gold_deep", "along")
    r = min(1.15, W * 0.24)
    half = [(r * math.cos(t), r * math.sin(t)) for t in [math.pi * k / 14 for k in range(15)]]
    b.add(prism(half, 0.44, 0.06), M(0, 0, 1.15), "gold_deep", "xz", back_ny=2)  # a sun that rises from the wall
    inner = [(0.72 * x, 0.72 * z) for x, z in half]
    g.add(prism(inner, 0.52, 0.02), M(0, 0, 1.15), "white", "xz", back_ny=2)
    n = 8 if L > 5 else 6 if L > 3 else 4

    def reach(u):
        return min((W / 2) / max(abs(u.x), 1e-6), 4.5 / max(u.z, 1e-6))
    sun_rays(b, g, 0, 1.15, r, [math.pi * k / n for k in range(1, n)][0 if n % 4 else 0:], reach)
    for sx in (-1, 1):
        b.add(box(0.16, 0.3, 4.6, 0.04), M(sx * (W / 2 - 0.08), 0, 3.4), "gold_deep")
    if L > 5:  # and a low crown on the top rail
        b.add(prism([(-0.95, 0), (0.95, 0), (0.62, 0.34), (0.24, 0.42), (0, 1.0), (-0.24, 0.42), (-0.62, 0.34)], 0.24, 0.05), M(0, 0, 6.03), "gold_deep", "xz", back_ny=2)
    return dict(Body=b, GlowFire=g)


def leaf_9(W):
    b, g = Acc(), Acc()
    lo = CLEAR
    top = lambda x: 5.6 + 1.7 * math.sin(0.5 * math.pi * x / W)  # noqa: E731
    b.add(box(0.3, 0.32, top(0.15) - lo, 0.06), M(0.15, 0, (top(0.15) + lo) / 2), "obsidian")
    b.add(box(0.16, 0.28, top(W) - lo, 0.04), M(W - 0.09, 0, (top(W) + lo) / 2), "gold_deep")
    b.add(box(W - 0.1, 0.3, 0.8, 0.06), M(W / 2, 0, lo + 0.4), "obsidian", "along")
    g.add(box(W - 0.3, 0.35, 0.1, 0.0), M(W / 2, 0, lo + 0.42), "white", "along")
    b.add(box(W - 0.1, 0.36, 0.16, 0.04), M(W / 2, 0, lo + 0.86), "gold_deep", "along")
    arch = [(x, 0, top(x)) for x in [0.1 + (W - 0.14) * k / 12 for k in range(13)]]
    b.add(tube(arch, 0.19, 7, hint=UP), M(), "gold_deep", "cyl")
    # half a sun on each leaf: shut, they make a whole one
    cx, cz = W - 0.03, 3.95
    r = min(1.25, W * 0.46)
    half = [(-r * math.sin(t), r * math.cos(t)) for t in [math.pi * k / 14 for k in range(15)]]
    b.add(prism(half, 0.4, 0.06), M(cx, 0, cz), "gold_deep", "xz", back_ny=2)
    g.add(prism([(0.7 * x - 0.06, 0.7 * z) for x, z in half], 0.48, 0.02), M(cx, 0, cz), "white", "xz", back_ny=2)

    def reach(u):
        out = (cx - 0.3) / max(-u.x, 1e-6)
        for k in range(1, 80):  # up to the arch or down to the foot
            d = k * 0.08
            z = cz + u.z * d
            x = cx + u.x * d
            if z > top(max(0, x)) - 0.05 or z < lo + 0.9:
                return min(out, d)
        return out
    sun_rays(b, g, cx, cz, r, [math.pi / 2 + math.pi * k / 8 for k in range(1, 8)][::1], reach)
    return dict(Leaf=b, LeafGlowFire=g)


U.MODELS = {}
F.POSTS += [post_7, post_8, post_9]
F.PANEL += [panel_7, panel_8, panel_9]
F.LEAF += [leaf_7, leaf_8, leaf_9]
F.models_for(range(6, 9))

U.PREVIEW_PREFIX = "fences_w2"
U.SHOTS = {
    "gates": ((2000, 700), ((0, -56, 14), (0, 0, 3.7), 34)),
    "close": ((1900, 800), ((0, -30, 6.5), (0, 0, 4.1), 33)),
    "pens": ((1900, 900), ((-12, -62, 36), (-1, 3.5, 1), 36)),
}

if __name__ == "__main__":
    U.main()
