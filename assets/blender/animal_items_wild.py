"""What the animals of zones 4 to 9 give, apart from fur, hair and milk: feathers, eggs, slime, a tooth, a scale
and venom, all in ONE file. The fur and hair are in animal_items_fur.py, the milk in animal_items_milk.py.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_wild.py              # bake, export, check, preview
    python assets/blender/animal_items_wild.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsWild.glb and assets/textures/animal_items_wild.png. The shapes, the export and
the pack rules are those of animal_items.py.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (mathutils comes with it)
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU = math.tau
sol, curve, ball, ring, bulge = A.sol, A.curve, A.ball, A.ring, A.bulge

PAINTS = {
    "w_leaf": sol((138, 176, 44), (190, 216, 84), 2),
    "w_leaf_d": sol((92, 128, 36), (128, 164, 54), 2),
    "w_slime": sol((30, 196, 150), (112, 250, 200)),
    "w_slime_l": sol((184, 255, 206), (226, 255, 234)),
    "w_red": sol((206, 40, 34), (244, 82, 56)),
    "w_ink": sol((30, 26, 34), (48, 42, 54)),
    "tou": sol((34, 34, 48), (62, 62, 84), 3),
    "tou_l": sol((58, 60, 84), (92, 96, 128), 3),
    "tou_y": sol((250, 196, 40), (255, 226, 92), 3),
    "tou_o": sol((244, 122, 30), (255, 164, 62), 3),
    "tou_r": sol((206, 44, 40), (236, 82, 64), 3),
    "fla": sol((244, 92, 138), (255, 140, 176), 3),
    "fla_l": sol((255, 158, 188), (255, 204, 218), 3),
    "fla_d": sol((222, 58, 112), (246, 98, 144), 3),
    "vul": sol((54, 40, 38), (86, 64, 56), 3),
    "vul_l": sol((106, 82, 68), (146, 118, 98), 3),
    "vul_d": sol((32, 25, 28), (54, 42, 44), 3),
    "bone": sol((226, 212, 180), (252, 244, 222), 3),
    "bone_d": sol((178, 148, 104), (212, 184, 138), 3),
    "sand": sol((214, 176, 112), (244, 214, 154), 6),
    "sand_d": sol((178, 138, 84), (210, 170, 110), 6),
    "tort": sol((226, 214, 184), (250, 242, 220), 2),
    "tort_d": sol((150, 128, 88), (184, 160, 114), 2),
    "tort_g": sol((122, 146, 76), (164, 184, 104), 2),
    "ana": sol((222, 216, 158), (248, 244, 204), 2.5),
    "ana_skin": sol((92, 122, 50), (134, 164, 74), 2.5),
    "ana_spot": sol((38, 48, 30), (58, 70, 40), 2),
    "igu": ("blotch", dict(c0=(206, 230, 184), c1=(128, 176, 128), scale=6, at=0.62, soft=0.04)),
    "rock": sol((176, 108, 74), (214, 146, 104), 3),
    "rock_d": sol((136, 78, 56), (172, 106, 76), 3),
    "cactus": sol((74, 150, 86), (118, 192, 112), 2),
    "bloom": sol((236, 70, 134), (255, 128, 172)),
    "tooth": sol((240, 226, 188), (255, 250, 230), 1.5),
    "turq": sol((36, 160, 162), (84, 208, 200)),
    "kom": sol((104, 112, 118), (152, 160, 162), 3),
    "kom_d": sol((62, 68, 78), (92, 100, 110), 3),
    "kom_e": sol((186, 122, 56), (232, 172, 92), 3),
    "venom": sol((150, 222, 30), (212, 255, 84)),
    "cob": sol((196, 146, 40), (244, 204, 96), 2.5),
    "cob_d": sol((62, 46, 34), (92, 68, 44), 2.5),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def leaf(k, base, along, up, length, width, key, rib=None, cup=0.25, droop=0.3, n=10, thick=0.035, notch=0.0):
    """A pointed leaf from `base`, cupped along the middle and drooping at the tip."""
    d = Vector(along).normalized()
    u = (Vector(up) - d * Vector(up).dot(d)).normalized()
    side = d.cross(u)
    rows, spine = [], []
    for i in range(n + 1):
        t = i / n
        w = max(0.015, width * math.sin(math.pi * min(1, t * 0.96 + 0.04)) ** 0.75 * (1 - 0.25 * t)) * (1 - notch * (i % 2))
        c = Vector(base) + d * length * t - u * droop * length * t * t
        spine.append(c + u * 0.03)
        rows.append([c + side * s * w + u * cup * w * abs(s) ** 1.5 for s in (-1, -0.5, 0, 0.5, 1)])
    k.loft([row + [p - u * thick for p in reversed(row)] for row in rows], key)
    if rib:
        k.tube(spine, [0.045 * (1 - 0.8 * i / n) for i in range(n + 1)], rib, 5)


# ---------------------------------------------------------------------------
# Feathers
# ---------------------------------------------------------------------------

def toucan_feather(k, rng):
    """Glossy black and straight, its tip banded like the beak."""
    def colour(t, out):
        t += out * 0.03
        return "tou_y" if t > 0.9 else "tou_o" if t > 0.79 else "tou_r" if t > 0.7 else "tou_l" if not out and t > 0.25 else "tou"
    A.feather(k, rng, [(-0.12, 0, 0), (-0.06, 0, 0.9), (0.02, 0, 1.8), (0.06, 0, 2.55)], lambda t: 0.08 + 0.5 * bulge(t, 0.72, 0.5), colour, 40, sweep=0.7, lay=1.8)


def flamingo_feather(k, rng):
    """A soft plume with a big curl at the top."""
    line = [(-0.3, 0, 0), (-0.42, 0, 0.75), (-0.3, 0, 1.55), (0.1, 0, 2.12), (0.6, 0, 2.05), (0.72, 0, 1.62)]
    A.feather(k, rng, line, lambda t: 0.1 + 0.5 * bulge(t, 0.52, 0.55), lambda t, out: "fla_l" if out else ("fla_d" if t < 0.45 else "fla"), 58, thick=0.03, sweep=0.35, shaggy=0.2, lay=1.7)


def vulture_feather(k, rng):
    """A long, ragged flight feather, bound at the quill with leather and beads."""
    def width(t):
        gap = 0.42 if 0.5 < t < 0.55 or 0.76 < t < 0.8 else 1
        return (0.07 + 0.46 * bulge(t, 0.42, 0.45)) * gap
    A.feather(k, rng, [(0.42, 0, 0), (0.24, 0, 0.8), (-0.04, 0, 1.75), (-0.5, 0, 2.7)], width, lambda t, out: "vul_l" if t < 0.42 and not out else ("vul_d" if out or t > 0.7 else "vul"), 42,
              sweep=0.95, shaggy=0.12, lay=1.7)
    for i in range(6):
        z = 0.3 + i * 0.075
        k.tube(ring(0.115, (0.36 - 0.1 * z, -0.02, z), 12), 0.045, "leather", 6, closed=True)
    for x, drop, key in ((0.22, 0.44, "turq"), (0.42, 0.32, "w_red")):
        k.tube(curve([(0.33, -0.12, 0.42), (x, -0.22, 0.3), (x + 0.02, -0.2, 0.42 - drop)], 4), 0.025, "leather", 5)
        ball(k, 0.085, (x + 0.02, -0.2, 0.42 - drop), key, 10, 7)


# ---------------------------------------------------------------------------
# Eggs
# ---------------------------------------------------------------------------

def mound(k, rng, r, h, key, sides=22):
    vs = k.lathe([(0, 0), (r, 0), (r * 0.96, h * 0.3), (r * 0.78, h * 0.75), (r * 0.5, h), (0, h)], sides, key)
    for v in vs:
        if v.co.z > 0.01:
            v.co *= rng.uniform(0.94, 1.06)


def tortoise_egg(k, rng):
    """Round as a ball, with a patch of tortoise shell on it, in a scrape of sand."""
    mound(k, rng, 1.15, 0.42, "sand")
    c, r = Vector((0, 0, 1.18)), 0.95
    ball(k, r, c, "tort", 28, 18, 1.04)
    # a patch of seven flat plates, like the top of the shell it will grow
    face = Vector((0.12, -0.72, 0.62)).normalized()
    turn = face.to_track_quat("Z", "Y").to_matrix()
    for i in range(7):
        lean = 0 if i == 0 else 0.55
        a = TAU * i / 6
        d = turn @ Vector((math.sin(lean) * math.cos(a), math.sin(lean) * math.sin(a), math.cos(lean)))
        M = Matrix.Translation(c + d * r * 0.975) @ (turn @ Matrix.Rotation(a if i else 0, 3, "Z") @ Matrix.Rotation(lean, 3, "Y")).to_4x4()
        k.lathe([(0.285, -0.06), (0.285, 0.015), (0.24, 0.04)], 6, "tort_d", M=M, rot=math.pi / 6)
        k.lathe([(0.17, 0.03), (0.15, 0.055), (0, 0.065)], 6, "tort_g", M=M, rot=math.pi / 6)
    for i in range(26):  # freckles
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized()
        if d.angle(face) > 0.95:
            q = rng.uniform(0.035, 0.085)
            ball(k, 1.0, (0, 0, 0), "tort_d", 8, 5, M=Matrix.Translation(c + d * r * 0.99) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((q, q * 1.2, 0.025, 1)))
    for i in range(9):
        a = rng.uniform(0, TAU)
        ball(k, rng.uniform(0.07, 0.15), (math.cos(a) * 1.05, math.sin(a) * 1.05, 0.1), "sand_d", 8, 5, 0.7)


def anaconda_egg(k, rng):
    """Three long, soft eggs inside a loop of shed skin."""
    for x, y, tip, h in ((-0.42, 0.12, 13, 1.75), (0.42, 0.14, -13, 1.85), (0.0, -0.3, 2, 1.55)):
        M = Matrix.Translation((x, y, 0.08)) @ Matrix.Rotation(math.radians(-tip), 4, "Y") @ Matrix.Rotation(math.radians(6 if y < 0 else -6), 4, "X") @ Matrix.Diagonal((0.86, 0.86, 1, 1))
        A.egg(k, h, "ana", M, 20, 14)
    turns, seg, pts, rads = 1.75, 60, [], []
    for i in range(seg + 1):
        t = i / seg
        a = -math.pi / 2 - 0.7 + TAU * turns * t
        q = 1.08 - 0.1 * t
        pts.append(Vector((math.cos(a) * q, math.sin(a) * q * 0.92, 0.2 + 0.34 * t)))
        rads.append(0.2 * min(1, 0.25 + 2.6 * t, 0.35 + 3.4 * (1 - t)))
    k.tube(pts, rads, "ana_skin", 10)
    for i in range(3, seg - 2, 3):  # dark saddles over the back of the skin
        p, d = pts[i], (pts[i + 1] - pts[i - 1]).normalized()
        out = Vector((p.x, p.y, 0)).normalized()
        n = (out + Vector((0, 0, 0.55 if i % 2 else 0.1))).normalized()
        M = Matrix.Translation(p + n * rads[i] * 0.9) @ B.frame_matrix(Vector(), d, d.cross(n) * -1, n) @ Matrix.Diagonal((0.115, 0.08, 0.045, 1))
        ball(k, 1.0, (0, 0, 0), "ana_spot", 10, 6, M=M)


def iguana_egg(k, rng):
    """One speckled egg on a sun-warmed rock, beside a prickly pear in flower."""
    vs = k.lathe([(0, 0), (1.12, 0), (1.2, 0.2), (1.02, 0.42), (0.6, 0.5), (0, 0.48)], 11, "rock")
    for v in vs:
        v.co.x *= rng.uniform(0.92, 1.08)
        v.co.y *= rng.uniform(0.76, 0.9)
    A.ball(k, 0.32, (-0.95, -0.55, 0.16), "rock_d", 7, 5, 0.75)
    A.egg(k, 1.62, "igu", Matrix.Translation((-0.24, -0.12, 0.42)) @ Matrix.Rotation(math.radians(-10), 4, "Y"), 24, 16)

    def pad(at, h, lean, w=0.36):
        M = Matrix.Translation(at) @ Matrix.Rotation(math.radians(lean), 4, "Y") @ Matrix.Diagonal((w, 0.13, h / 2, 1)) @ Matrix.Translation((0, 0, 0.94))
        ball(k, 1.0, (0, 0, 0), "cactus", 16, 10, M=M)
        for x, z in ((-0.45, 0.9), (0.4, 1.25), (0, 0.55), (-0.1, 1.5), (0.45, 0.65)):
            p = M @ Vector((x, -0.86, z - 0.94))
            k.lathe([(0.03, 0), (0, 0.13)], 4, "bone", M=Matrix.Translation(p) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        return M @ Vector((0, 0, 0.98))
    top = pad((0.68, 0.26, 0.36), 1.05, 6, 0.4)
    a = pad(top + Vector((-0.05, 0, -0.12)), 0.78, -24, 0.3)
    b = pad(top + Vector((0.1, 0, -0.16)), 0.66, 40, 0.27)
    for p, r in ((a, 0.2), (b, 0.16)):
        for i in range(6):
            t = TAU * i / 6
            ball(k, r * 0.55, p + Vector((math.cos(t) * r * 0.75, math.sin(t) * r * 0.75, 0.05)), "bloom", 8, 5)
        ball(k, r * 0.5, p + Vector((0, 0, 0.1)), "tou_y", 8, 6)


# ---------------------------------------------------------------------------
# Slime, tooth, scale and venom
# ---------------------------------------------------------------------------

def tree_frog_slime(k, rng):
    """Glowing slime bubbling out of a cut length of bamboo."""
    k.lathe([(0, 0), (0.52, 0), (0.56, 0.06), (0.5, 0.14), (0.49, 0.68), (0.57, 0.76), (0.57, 0.84), (0.49, 0.92), (0.5, 1.5), (0.58, 1.6), (0.42, 1.62), (0.4, 1.3), (0, 1.3)], 20, "w_leaf", caps=False)
    for z in (0.76, 0.02):
        k.lathe([(0.5, z), (0.6, z + 0.01), (0.6, z + 0.08), (0.5, z + 0.09)], 20, "w_leaf_d", closed=True)
    k.lathe([(0, 1.4), (0.5, 1.5), (0.68, 1.66), (0.7, 1.82), (0.56, 2.04), (0.3, 2.16), (0, 2.19)], 22, "w_slime")
    for x, y, z, r in ((-0.4, -0.2, 2.02, 0.3), (0.36, -0.08, 2.1, 0.34), (0.02, 0.26, 2.16, 0.28)):  # it bubbles over
        ball(k, r, (x, y, z), "w_slime", 14, 9)
    for a, low, r in ((-112, 0.5, 0.16), (-62, 1.0, 0.13), (-15, 0.78, 0.14), (50, 1.05, 0.13), (120, 0.7, 0.14), (195, 0.92, 0.14)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = curve([(c * 0.5, s * 0.5, 1.84), (c * 0.68, s * 0.68, 1.66), (c * 0.62, s * 0.62, (1.5 + low) / 2), (c * 0.6, s * 0.6, low)], 4)
        k.tube(pts, [r] * 7 + [r * 0.8] * (len(pts) - 7), "w_slime", 8)
        ball(k, r * 1.3, pts[-1], "w_slime", 10, 7)
    for x, y, z, r in ((-0.52, -0.42, 2.12, 0.1), (0.42, -0.36, 2.26, 0.12), (0.0, -0.66, 1.78, 0.1), (0.3, -0.62, 1.72, 0.06), (0.1, -0.2, 2.5, 0.13)):
        ball(k, r, (x, y, z), "w_slime_l", 10, 7)
    for along, up, L in (((-1, -0.35, 0.75), (0.5, 0, 1), 0.95), ((-0.9, -0.5, 0.05), (0, 0, 1), 0.8)):  # a shoot from the joint
        leaf(k, (-0.5, -0.12, 0.82), along, up, L, 0.17, "w_leaf", "w_leaf_d", cup=0.3, droop=0.25)


def crocodile_tooth(k, rng):
    """One great curved tooth, its root wrapped in leather, beads and a green scale."""
    pts = curve([(-0.2, 0, 0), (-0.26, 0, 0.6), (-0.12, 0, 1.3), (0.22, 0, 1.95), (0.72, 0, 2.5)], 6)
    n = len(pts) - 1
    k.tube(pts, [0.5 * (1.0 - 0.05 * (i / n) - 0.93 * (i / n) ** 1.7) for i in range(n + 1)], "tooth", 18)
    for i in range(7):  # worn grooves at the root
        a = TAU * i / 7 + 0.3
        k.tube([(-0.22 + math.cos(a) * 0.5, math.sin(a) * 0.5, 0.02), (-0.25 + math.cos(a) * 0.49, math.sin(a) * 0.49, 0.32)], [0.05, 0.02], "bone_d", 5)
    for i in range(5):
        k.tube(ring(0.525, (-0.25, 0, 0.5 + i * 0.1), 22), 0.062, "leather" if i % 4 else "twine", 6, closed=True)
    for i in range(9):
        a = math.radians(-155 + 130 * i / 8)
        ball(k, 0.1, (-0.24 + math.cos(a) * 0.6, math.sin(a) * 0.6, 0.72 - 0.16 * math.sin(math.pi * i / 8)), ("turq", "goldy", "w_red")[i % 3], 10, 7)
    for x, y, tilt, key in ((-0.42, -0.62, 10, "kom_e"), (-0.1, -0.64, -10, "cactus")):  # two scales hang from the cord
        M = Matrix.Translation((x, y, 0.5)) @ Matrix.Rotation(math.radians(tilt), 4, "Y")
        k.prism([(M @ Vector((a, 0, b))).to_tuple()[::2] for a, b in ((0, 0), (0.13, -0.12), (0.12, -0.32), (0, -0.48), (-0.12, -0.32), (-0.13, -0.12))], y - 0.04, y + 0.03, key, axis="Y", bevel=0.015)


def komodo_scale(k, rng):
    """A slab of dragon armour: thick, stepped with age and keeled down the middle, over two smaller ones."""
    outline = [(-0.62, 1.0), (0, 1.08), (0.62, 1.0), (1.0, 0.62), (0.94, 0.2), (0.5, -0.45), (0, -0.92), (-0.5, -0.45), (-0.94, 0.2), (-1.0, 0.62)]

    def slab(M, w, h, body, step):
        def row(f, y):
            return [M @ Vector((x * w * f, y, h * (0.46 + 0.5 * (0.12 + (z - 0.12) * f)))) for x, z in outline]
        k.loft([row(0.96, 0.16), row(1.0, 0.1), row(1.0, -0.06), row(0.93, -0.12)], "kom_e")
        for f, y, key in ((0.88, -0.2, body), (0.66, -0.29, step), (0.45, -0.38, body)):
            k.loft([row(f, 0.0), row(f, y + 0.03), row(f - 0.05, y)], key)
        keel = [(0.0, 0.98), (0.17, 0.42), (0.0, -0.78), (-0.17, 0.42)]
        k.loft([[M @ Vector((x * w * q, y, h * (0.46 + 0.5 * z * (0.6 + 0.4 * q)))) for x, z in keel] for q, y in ((1, -0.1), (1, -0.3), (0.12, -0.56))], "kom_e")
    for s in (-1, 1):
        slab(Matrix.Translation((s * 0.5, 0.34, 0.34)) @ Matrix.Rotation(math.radians(s * 20), 4, "Y"), 0.6, 2.0, "kom_d", "kom")
    slab(Matrix.Rotation(math.radians(-4), 4, "X"), 0.9, 2.3, "kom", "kom_d")


def cobra_venom(k, rng):
    """A round flask of venom with a golden cobra wound round it."""
    k.lathe([(0, 0.06), (0.5, 0.12), (0.8, 0.42), (0.86, 0.72), (0.76, 1.02), (0.52, 1.24), (0.27, 1.38)], 26, "venom", caps=False)
    k.lathe([(0.22, 1.36), (0.31, 1.36), (0.31, 1.82), (0.38, 1.86), (0.38, 1.98), (0.22, 1.98)], 20, "glass", closed=True)
    k.lathe([(0.0, 1.9), (0.23, 1.9), (0.27, 2.24), (0, 2.26)], 14, "cork")
    k.lathe([(0.3, 0), (0.56, 0), (0.6, 0.09), (0.5, 0.16), (0.3, 0.16)], 24, "goldy", closed=True)
    for x, z, r in ((-0.3, 0.92, 0.1), (0.12, 0.98, 0.07), (-0.42, 0.68, 0.06)):
        ball(k, r, (x, -math.sqrt(max(0.02, (0.87 if z < 0.8 else 0.8) ** 2 - x * x)), z), "w_slime_l", 9, 6)
    # the snake: tail at the foot, once and a half round, then it rears up on the right
    pts, rads, steps = [], [], 44
    for i in range(steps + 1):
        t = i / steps
        a = math.radians(-60 - 500 * (1 - t) + 40)
        z = 0.2 + 0.78 * t
        q = math.sqrt(max(0.1, 0.86 ** 2 - (z - 0.72) ** 2 * 1.25)) + 0.12
        pts.append(Vector((math.cos(a) * q, math.sin(a) * q, z)))
        rads.append(0.03 + 0.12 * min(1, t * 2))
    neck = curve([pts[-1], (1.0, -0.5, 1.15), (1.08, -0.42, 1.5), (1.0, -0.42, 1.95), (0.94, -0.62, 2.2)], 5)[1:]
    k.tube(pts + neck, rads + [0.15] * (len(neck) - 3) + [0.14, 0.13, 0.12], "cob", 10)
    for i in range(5, steps, 4):
        p, r, d = pts[i], rads[i], (pts[i + 1] - pts[i - 1]).normalized()
        k.tube([p - d * 0.045, p + d * 0.045], r * 1.07, "cob_d", 10)
    hood = Matrix.Translation((1.03, -0.5, 1.78)) @ Matrix.Rotation(math.radians(6), 4, "Z") @ Matrix.Rotation(math.radians(14), 4, "X")
    ball(k, 1.0, (0, 0, 0), "cob", 18, 12, M=hood @ Matrix.Diagonal((0.5, 0.12, 0.58, 1)))
    for z, w in ((0.2, 0.26), (0.0, 0.32), (-0.2, 0.26)):
        k.tube([hood @ Vector((x * w, -0.125 + 0.03 * abs(x), z)) for x in (-1, -0.5, 0, 0.5, 1)], [0.02, 0.04, 0.045, 0.04, 0.02], "cob_d", 6)
    head = Matrix.Translation((0.98, -0.66, 2.28)) @ Matrix.Rotation(math.radians(4), 4, "Z") @ Matrix.Diagonal((1.2, 1.1, 1.2, 1))
    ball(k, 1.0, (0, 0, 0), "cob", 14, 9, M=head @ Matrix.Diagonal((0.2, 0.3, 0.155, 1)))
    for s in (-1, 1):
        ball(k, 0.055, head @ Vector((s * 0.15, -0.13, 0.07)), "w_red", 8, 6)
        k.tube([head @ Vector((0, -0.28, -0.03)), head @ Vector((0, -0.42, -0.05)), head @ Vector((s * 0.07, -0.54, -0.03))], 0.016, "w_red", 4)


MODELS = {
    "Good_TreeFrogSlime": tree_frog_slime, "Good_ToucanFeather": toucan_feather, "Good_FlamingoFeather": flamingo_feather, "Good_VultureFeather": vulture_feather,
    "Good_CrocodileTooth": crocodile_tooth,
    "Good_TortoiseEgg": tortoise_egg, "Good_AnacondaEgg": anaconda_egg, "Good_IguanaEgg": iguana_egg, "Good_KomodoScale": komodo_scale, "Good_CobraVenom": cobra_venom,
}


def main():
    A.MODELS = MODELS
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsWild.glb")
    A.TEXTURE = "animal_items_wild_draft" if A.DRAFT else "animal_items_wild"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_wild.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
