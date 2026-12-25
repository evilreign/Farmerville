"""The feathers, eggs, truffle and slime of zones 1 to 3, all in ONE file. Each shows the animal it is from.
The other animal_items_*.py scripts hold the rest, and use the shapes and the export here.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items.py              # bake, export, check, preview
    python assets/blender/animal_items.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_Goods.glb and its texture assets/textures/animal_items.png. Same pack rules as
upgrade_shops.py (Assets.splitPacks takes it apart in Studio): every mesh is called <Model>__<Part>, and the
models stand in one row along +X in alphabetical order, fronts facing -Y, 1 m = 1 stud.

The model names are the `asset` of each item in src/shared/Config/Goods.luau. The inventory shows the models
themselves as the items' pictures, so each has to read clearly at about 110 pixels.
"""
import json
import math
import os
import random
import sys

import bpy  # noqa: I001
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT_DIR = "/tmp/goods_draft" if DRAFT else os.path.join(SA.ROOT, "Goods")
PREVIEW = os.path.join(OUT_DIR if DRAFT else SA.PREV, "animal_items.png")
OUT = os.path.join(OUT_DIR, "FarmPack_Goods.glb")
TEXTURE = "animal_items_draft" if DRAFT else "animal_items"
SLOT = 8.0  # studs between models
TAU = math.tau
srgb = SA.srgb


def sol(c0, c1, scale=1.6):
    return ("solid", dict(c0=c0, c1=c1, scale=scale))


def k_blotch(N, c0, c1, scale=1.5, at=0.52, soft=0.015, detail=1.0):
    """Clear patches of c1 on c0: cowhide, eggshell speckles."""
    n = N.vnoise(N.obj, scale, detail)
    base = B.k_solid(N, tuple(v * 0.94 for v in c0), c0, 1.5)
    return N.mix(N.maprange(n, at, at + soft), base, srgb(c1))


def k_marbled(N, c0, c1, scale=4.2):
    """Pale veins winding through a truffle's dark flesh."""
    warp = N.vnoise(N.obj, scale, 3.0, 0.6)
    wave = N.math("ABSOLUTE", N.math("SINE", N.math("MULTIPLY", warp, 44.0)))
    return N.mix(N.maprange(wave, 0.0, 0.42, 0.9, 0.0), srgb(c0), srgb(c1))


B.KINDS.update(blotch=k_blotch, marbled=k_marbled)
B.PAINTS.update({
    "milk": sol((244, 238, 224), (255, 252, 243)),
    "glass": sol((176, 214, 224), (214, 238, 242)),
    "label": sol((255, 252, 244), (255, 255, 252)),
    "patch": sol((40, 35, 40), (62, 54, 58)),
    "redfoil": sol((198, 52, 46), (236, 92, 74)),
    "goldy": sol((226, 164, 46), (255, 220, 112)),
    "twine": sol((176, 134, 78), (218, 180, 118), 4),
    "gingham": sol((74, 146, 88), (108, 182, 110)),
    "gingham_w": sol((226, 240, 214), (246, 252, 236)),
    "enamel": sol((82, 134, 178), (122, 174, 210)),
    "enamel_d": sol((52, 90, 134), (74, 118, 162)),
    "tin": sol((150, 162, 178), (204, 214, 224)),
    "fleece": sol((236, 224, 196), (255, 249, 232), 2.5),
    "fleece_d": sol((214, 196, 162), (238, 224, 194), 2.5),
    "yarn": sol((188, 116, 62), (222, 154, 92), 3),
    "yarn_l": sol((222, 162, 104), (246, 198, 142), 3),
    "yarn_d": sol((146, 82, 46), (178, 108, 64), 3),
    "needle": sol((212, 170, 112), (244, 210, 152)),
    "quill": sol((226, 210, 176), (250, 240, 214)),
    "emu": sol((108, 84, 66), (156, 126, 98), 3),
    "emu_l": sol((140, 114, 90), (188, 160, 128), 3),
    "turkey": sol((122, 66, 36), (168, 98, 52), 3),
    "turkey_d": sol((48, 34, 34), (76, 54, 48), 3),
    "turkey_l": sol((240, 214, 168), (255, 238, 204), 3),
    "duck": sol((232, 236, 238), (255, 255, 252), 3),
    "duck_b": sol((30, 112, 150), (54, 168, 178), 3),
    "duck_g": sol((150, 164, 176), (188, 200, 208), 3),
    "straw": sol((206, 158, 66), (250, 214, 122), 4),
    "straw_d": sol((166, 116, 46), (210, 160, 78), 4),
    "egg_b": sol((206, 138, 90), (238, 182, 134)),
    "egg_w": sol((240, 226, 204), (255, 247, 232)),
    "egg_big": ("blotch", dict(c0=(250, 236, 204), c1=(206, 176, 128), scale=5.5, at=0.6, soft=0.03)),
    "bison": sol((88, 54, 36), (138, 90, 58), 3),
    "bison_l": sol((148, 98, 60), (196, 140, 88), 3),
    "leather": sol((158, 88, 44), (200, 124, 68)),
    "mane": sol((146, 66, 30), (204, 112, 56), 3),
    "mane_l": sol((206, 128, 66), (246, 182, 108), 3),
    "bunny": sol((236, 226, 216), (255, 250, 242), 3),
    "bunny_d": sol((206, 190, 178), (232, 218, 206), 3),
    "ribbon": sol((214, 86, 110), (246, 132, 146)),
    "steel_d": sol((62, 68, 84), (88, 96, 112)),
    "truffle": sol((50, 36, 34), (98, 72, 60), 5),
    "flesh": ("marbled", dict(c0=(108, 74, 56), c1=(242, 222, 190))),
    "slime": sol((92, 186, 40), (162, 232, 72)),
    "slime_l": sol((196, 246, 118), (228, 255, 168)),
    "slime_d": sol((52, 136, 40), (84, 172, 48)),
    "cork": sol((176, 126, 80), (216, 168, 116), 5),
})


B.PAINTS.update({
    "ink": sol((32, 27, 33), (50, 43, 50)),
    "amber": sol((232, 136, 40), (252, 178, 74)),
    "beak": sol((236, 146, 42), (255, 190, 80)),
    "beak_d": sol((196, 104, 34), (224, 136, 52)),
    "hen": sol((250, 240, 222), (255, 252, 242), 3),
    "hen_d": sol((222, 176, 120), (244, 206, 152), 3),
    "comb": sol((204, 40, 40), (240, 78, 64)),
    "emu_blue": sol((72, 126, 160), (112, 172, 200), 2),
    "emu_dark": sol((52, 44, 46), (80, 68, 66), 3),
    "ostrich": sol((228, 156, 144), (250, 192, 176), 2),
    "plume": sol((38, 34, 40), (62, 56, 64), 3),
    "turkey_red": sol((196, 40, 44), (232, 78, 68)),
    "turkey_blue": sol((96, 150, 190), (146, 196, 224)),
    "mallard": sol((20, 104, 72), (44, 152, 100), 2),
    "duck_breast": sol((122, 72, 48), (160, 100, 68), 3),
    "duck_wing": sol((130, 118, 106), (168, 154, 138), 3),
    "pink": sol((232, 138, 142), (252, 178, 176)),
    "slime_g": sol((122, 212, 48), (190, 250, 96)),
})


B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in B.PAINTS})


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def curve(pts, per=5):
    """A smooth line through the points (Catmull-Rom)."""
    pts, out = [Vector(p) for p in pts], []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(per):
            t = j / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [pts[-1]]


def ring(r, at=(0, 0, 0), n=20, tilt=None):
    pts = [Vector((math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, 0)) for i in range(n)]
    return [Vector(at) + (tilt @ p if tilt else p) for p in pts]


def ball(k, r, at, key, sides=14, rows=8, squash=1.0, M=None):
    prof = [(math.sin(math.pi * i / rows) * r, -math.cos(math.pi * i / rows) * r * squash) for i in range(rows + 1)]
    prof[0], prof[-1] = (0, prof[0][1]), (0, prof[-1][1])
    return k.lathe(prof, sides, key, at=(0, 0, 0) if M else at, M=M)


def egg(k, h, key, M, sides=20, rows=12):
    """An egg `h` tall, blunt end down, standing at M."""
    prof = []
    for i in range(rows + 1):
        t = math.pi * i / rows
        z = -math.cos(t)
        prof.append((math.sin(t) * h * 0.385 * (1 - 0.17 * z) if 0 < i < rows else 0, (z + 1) * h / 2))
    k.lathe(prof, sides, key, M=M)


def lock(k, base, tip, key, r, bend, seg=6, sides=5):
    """A curved lock of hair, thickest a third of the way up and pointed at the end."""
    base, tip = Vector(base), Vector(tip)
    pts = curve([base, base.lerp(tip, 0.45) + Vector(bend), tip], seg // 2)
    n = len(pts) - 1
    k.tube(pts, [max(r * 0.05, r * (0.55 + 1.3 * t if t < 0.35 else 1.0 * ((1 - t) / 0.65) ** 0.75)) for t in [i / n for i in range(n + 1)]], key, sides)


def bow(k, at, r, key):
    """A ribbon bow facing the front."""
    x, y, z = at
    for s in (-1, 1):
        loop = [(x, y, z), (x + s * r * 0.8, y - 0.06, z + r * 0.55), (x + s * r * 1.25, y - 0.02, z + r * 0.05), (x + s * r * 0.8, y - 0.06, z - r * 0.35), (x, y, z)]
        k.tube(curve(loop, 4), r * 0.17, key, 6)
        k.tube(curve([(x, y, z), (x + s * r * 0.4, y - 0.08, z - r * 0.7), (x + s * r * 0.75, y - 0.02, z - r * 1.3)], 4), [r * 0.17] * 8 + [r * 0.1], key, 6)
    ball(k, r * 0.27, (x, y - 0.05, z), key, 8, 6)


def feather(k, rng, shaft, width, colour, barbs, thick=0.02, sweep=0.85, shaggy=0.0, lay=1.0, vane=True):
    """A feather facing the front. `width(t)` is how far the barbs reach at t along the shaft and `colour(t, out)`
    their paint, near the shaft (out=0) and at the edge (out=1)."""
    line = curve(shaft, 8)
    n = len(line) - 1

    def at(t):
        f = min(max(t, 0), 1) * n
        i = min(int(f), n - 1)
        return line[i].lerp(line[i + 1], f - i), (line[i + 1] - line[i]).normalized()

    k.tube([p + Vector((0, -0.03, 0)) for p in line], [0.075 * (1 - 0.8 * i / n) for i in range(n + 1)], "quill", 6)
    def edge(t, side, f):
        p, d = at(t)
        reach = width(t) * f
        return p + Vector((d.z, 0, -d.x)) * side * reach + d * reach * sweep * f

    if vane:  # the smooth sheet the barbs lie on
        rows = 40
        for side in (-1, 1):
            for i in range(rows):
                t0, t1 = 0.14 + 0.86 * i / rows, 0.14 + 0.86 * (i + 1) / rows
                for f0, f1, out in ((0, 0.5, 0), (0.5, 0.9, 1)):
                    quad = [edge(t0, side, f0), edge(t0, side, f1), edge(t1, side, f1), edge(t1, side, f0)]
                    k.loft([[q + Vector((0, y, 0)) for q in quad] for y in (-0.008, 0.012)], colour(t0, out))
    for side in (-1, 1):
        for i in range(barbs):
            t = 0.16 + 0.84 * i / (barbs - 1)
            p, d = at(t)
            out = Vector((d.z, 0, -d.x)) * side
            reach = width(t) * (1 + shaggy * rng.uniform(-0.5, 0.35))
            up = sweep + shaggy * rng.uniform(-0.45, 0.2)
            step = n and 0.84 * (line[-1] - line[0]).length / barbs
            w = step * lay
            mid = p + out * reach * 0.55 + d * reach * up * 0.35
            tip = p + out * reach + d * reach * up - Vector((0, 0, shaggy * reach * 0.45))
            y = -0.02 * (i % 2)
            dirs = [(mid - p).normalized(), (tip - mid).normalized()]
            nrm = [Vector((-q.z, 0, q.x)) * (1 if side > 0 else -1) for q in dirs]
            secs = [(p, nrm[0], w * 0.62), (mid, (nrm[0] + nrm[1]).normalized(), w * 0.72), (tip, nrm[1], w * (0.32 if vane else 0.12))]
            rings = [[c + v * h + Vector((0, y, 0)), c + Vector((0, y - thick, 0)), c - v * h + Vector((0, y, 0)), c + Vector((0, y + thick, 0))] for c, v, h in secs]
            k.loft(rings[:2], colour(t, 0))
            k.loft(rings[1:], colour(t, 1))


def nest(k, rng, r, count, h=0.34):
    k.lathe([(0, 0.02), (r * 0.8, 0.0), (r, h * 0.45), (r * 0.86, h * 0.9), (r * 0.5, h * 0.4), (0, h * 0.3)], 16, "straw_d")
    for i in range(count):
        a, z = rng.uniform(0, TAU), rng.uniform(0.08, h)
        q, L = r * rng.uniform(0.84, 1.1), rng.uniform(0.35, 0.7)
        pts = [(math.cos(a + (j - 1) * L) * q, math.sin(a + (j - 1) * L) * q, max(0.04, z + (j - 1) * rng.uniform(-0.12, 0.12))) for j in range(3)]
        if i % 6 == 0:  # some ends stick out
            pts[2] = tuple(v * 1.16 for v in pts[2][:2]) + (pts[2][2] + 0.12,)
        k.tube(pts, 0.04, "straw" if i % 3 else "straw_d", 4)


def bulge(t, peak, power=0.8):
    """0 at both ends of a vane, 1 at `peak`."""
    t = min(max((t - 0.12) / 0.88, 0.001), 0.999)
    e = math.log(0.5) / math.log(peak)
    return math.sin(math.pi * t ** e) ** power


def blob(k, at, size, key, sides=14, rows=8, rot=None):
    """A ball stretched to `size` (half its width, depth and height)."""
    M = Matrix.Translation(at) @ (rot.to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1))
    return ball(k, 1.0, None, key, sides, rows, M=M)


def eye(k, at, r, out=(0, -1, 0), white=None):
    """A dark, shiny eye looking along `out`, set in a `white` if given."""
    at, out = Vector(at), Vector(out).normalized()
    if white:
        ball(k, r * 1.55, at - out * r * 0.75, white, 12, 8)
    ball(k, r, at, "ink", 12, 8)
    ball(k, r * 0.34, at + out * r * 0.82 + Vector((-r * 0.3, 0, r * 0.42)), "label", 7, 5)


def cone(k, a, b, r, key, flat=1.0, sides=10):
    """A beak: from a wide base at `a` to a blunt tip at `b`, squashed up and down by `flat`."""
    a, b = Vector(a), Vector(b)
    M = Matrix.Translation(a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1, flat, 1, 1))
    L = (b - a).length
    k.lathe([(0, -r * 0.3), (r, 0), (r * 0.72, L * 0.45), (r * 0.3, L * 0.88), (0, L)], sides, key, M=M)


# ---------------------------------------------------------------------------
# Feathers, each held by its bird
# ---------------------------------------------------------------------------

def emu_feather(k, rng):
    """An emu's feather has two shafts from one quill: here they rise from behind its head and blue neck."""
    neck = curve([(0, 0.05, 0), (0, 0.08, 0.45), (0, 0.02, 0.9), (0, -0.05, 1.2)], 4)
    k.tube(neck, [0.3, 0.27, 0.24, 0.22, 0.2, 0.19, 0.19, 0.19, 0.2, 0.2, 0.21, 0.21, 0.2], "emu_blue", 14)
    for i in range(26):  # a shaggy ruff at the foot
        a = i * 2.39996
        z = 0.42 - 0.3 * (i / 26)
        lock(k, (math.cos(a) * 0.2, 0.06 + math.sin(a) * 0.2, z + 0.08), (math.cos(a) * 0.5, 0.06 + math.sin(a) * 0.5, max(0.0, z - 0.28)), "emu" if i % 3 else "emu_l", 0.08, (0, 0, 0.06), 4)
    blob(k, (0, -0.1, 1.32), (0.27, 0.32, 0.25), "emu_dark", 16, 10)
    cone(k, (0, -0.34, 1.28), (0, -0.78, 1.2), 0.15, "ink", 0.62)
    for s in (-1, 1):
        eye(k, (s * 0.21, -0.25, 1.38), 0.075, (s * 0.8, -0.6, 0.1), "amber")
        feather(k, rng, [(s * 0.05, 0.2, 1.0), (s * 0.22, 0.24, 1.5), (s * 0.55, 0.26, 2.1), (s * 1.0, 0.26, 2.6)], lambda t: 0.12 + 0.4 * bulge(t, 0.5, 0.6),
                lambda t, out: "emu_l" if out else "emu", 36, thick=0.025, sweep=0.95, shaggy=0.45, lay=1.0, vane=False)


def turkey_feather(k, rng):
    """One grand barred feather with the turkey itself strutting in front of it."""
    def colour(t, out):
        if t + out * 0.05 > 0.82:
            return "turkey_l"
        return "turkey_d" if t > 0.72 or int(t * 15 + out * 0.8) % 2 else "turkey"
    feather(k, rng, [(0, 0.22, 0.2), (0, 0.24, 1.0), (0, 0.26, 2.0), (0, 0.28, 2.9)], lambda t: 0.1 + 0.92 * bulge(t, 0.62, 0.5), colour, 34, sweep=0.5, lay=1.7)
    for s in (-1, 1):
        k.tube([(s * 0.18, -0.12, 0.35), (s * 0.2, -0.16, 0.06)], 0.05, "beak", 6)
        for a in (-28, 0, 28):
            k.tube([(s * 0.2, -0.15, 0.05), (s * 0.2 + math.sin(math.radians(a)) * 0.24, -0.15 - math.cos(math.radians(a)) * 0.24, 0.035)], [0.045, 0.03], "beak", 5)
    blob(k, (0, -0.12, 0.66), (0.48, 0.42, 0.45), "turkey_d", 18, 11)
    for row, (z, q, n) in enumerate(((0.94, 0.33, 7), (0.76, 0.43, 8), (0.56, 0.44, 7))):  # breast feathers, like roof tiles
        for i in range(n):
            a = math.radians(-90 + (i - (n - 1) / 2) * 22)
            blob(k, (math.cos(a) * q, -0.12 + math.sin(a) * q * 0.92, z), (0.1, 0.06, 0.12), "turkey" if (i + row) % 2 else "turkey_l", 8, 5)
    for s in (-1, 1):
        blob(k, (s * 0.45, -0.06, 0.7), (0.1, 0.3, 0.28), "turkey", 10, 7)
    k.tube(curve([(0, -0.34, 0.95), (0, -0.46, 1.2), (0, -0.42, 1.45)], 4), [0.17, 0.16, 0.15, 0.14, 0.13, 0.13, 0.13, 0.13, 0.13], "turkey_red", 10)
    blob(k, (0, -0.46, 1.55), (0.2, 0.22, 0.19), "turkey_blue", 14, 9)
    cone(k, (0, -0.63, 1.54), (0, -0.88, 1.47), 0.09, "beak")
    k.tube(curve([(0.02, -0.66, 1.62), (0.1, -0.78, 1.55), (0.12, -0.78, 1.3)], 4), [0.045] * 8 + [0.06], "turkey_red", 7)
    ball(k, 0.09, (0, -0.63, 1.33), "turkey_red", 9, 6)
    for s in (-1, 1):
        eye(k, (s * 0.15, -0.58, 1.6), 0.055, (s * 0.7, -0.7, 0.1))


def duck_feather(k, rng):
    """A white quill standing in an inkpot shaped like a mallard."""
    def colour(t, out):
        if 0.5 < t < 0.7 and out:
            return "duck_b"
        return "duck_g" if t < 0.4 and not out else "duck"
    k.lathe([(0, 0), (0.5, 0), (0.56, 0.06), (0.5, 0.14), (0, 0.14)], 20, "goldy", M=Matrix.Diagonal((1.15, 1, 1, 1)))
    blob(k, (0.04, 0, 0.5), (0.72, 0.5, 0.42), "duck_g", 22, 13)
    blob(k, (-0.4, -0.02, 0.56), (0.4, 0.42, 0.38), "duck_breast", 16, 10)
    for s in (-1, 1):  # folded wings with the blue band
        blob(k, (0.2, s * 0.44, 0.58), (0.44, 0.11, 0.24), "duck_wing", 14, 8, Matrix.Rotation(math.radians(-10), 3, "Y"))
        blob(k, (0.36, s * 0.5, 0.56), (0.18, 0.08, 0.1), "duck_b", 10, 6, Matrix.Rotation(math.radians(-10), 3, "Y"))
    cone(k, (0.6, 0, 0.62), (1.08, 0, 0.86), 0.26, "duck_wing", 0.6)
    k.tube(curve([(0.78, 0, 0.8), (0.9, 0, 1.02), (0.74, 0, 1.08)], 4), [0.06] * 6 + [0.04, 0.03, 0.02], "ink", 6)
    k.tube(curve([(-0.5, 0, 0.75), (-0.6, 0, 1.0), (-0.58, 0, 1.2)], 3), [0.25, 0.23, 0.21, 0.2, 0.2, 0.2, 0.2], "mallard", 14)
    k.lathe([(0.2, 0.9), (0.265, 0.92), (0.255, 1.0), (0.2, 1.01)], 16, "label", at=(-0.575, 0, 0), closed=True)
    blob(k, (-0.62, 0, 1.32), (0.32, 0.27, 0.28), "mallard", 18, 11)
    blob(k, (-0.98, 0, 1.25), (0.25, 0.15, 0.065), "beak", 14, 8)
    blob(k, (-0.95, 0, 1.19), (0.19, 0.13, 0.04), "beak_d", 12, 6)
    for s in (-1, 1):
        eye(k, (-0.75, s * 0.22, 1.4), 0.06, (-0.35, s, 0.1))
    k.lathe([(0.12, 0.8), (0.2, 0.82), (0.2, 0.98), (0.14, 1.0)], 16, "goldy", at=(0.22, 0, 0), closed=True)
    ball(k, 0.14, (0.22, 0, 0.88), "ink", 10, 6)
    feather(k, rng, [(0.2, 0, 0.85), (0.24, 0, 1.4), (0.36, 0, 2.1), (0.78, 0, 2.8)], lambda t: 0.06 + 0.52 * bulge(t, 0.62, 0.55), colour, 32, sweep=0.6, lay=1.7)


# ---------------------------------------------------------------------------
# Eggs
# ---------------------------------------------------------------------------

def chicken_egg(k, rng):
    """Three eggs in a basket that is a hen, sitting on her straw."""
    nest(k, rng, 0.98, 60, 0.36)
    prof = [(0, 0.12), (0.5, 0.14), (0.86, 0.4), (0.96, 0.72), (0.9, 1.0), (0.8, 1.02), (0.78, 0.85), (0, 0.8)]
    k.lathe(prof, 26, "hen", M=Matrix.Diagonal((1.12, 0.82, 1, 1)))
    k.lathe([(0.76, 0.94), (0.92, 0.95), (0.93, 1.05), (0.76, 1.06)], 26, "hen_d", M=Matrix.Diagonal((1.12, 0.82, 1, 1)), closed=True)
    for x, y, tip, key in ((-0.2, 0.18, 8, "egg_w"), (0.42, 0.12, -16, "egg_b"), (0.12, -0.26, -4, "egg_b")):
        M = Matrix.Translation((x, y, 0.72)) @ Matrix.Rotation(math.radians(-tip), 4, "Y") @ Matrix.Rotation(math.radians(8 if y < 0 else -6), 4, "X")
        egg(k, 0.98, key, M)
    # head and breast on the left, looking round at you
    blob(k, (-0.86, -0.1, 0.98), (0.34, 0.36, 0.5), "hen", 18, 11, Matrix.Rotation(math.radians(-12), 3, "Y"))
    head = Vector((-1.0, -0.2, 1.5))
    blob(k, head, (0.31, 0.31, 0.3), "hen", 18, 11)
    look = Vector((-0.62, -0.78, 0))
    side = Vector((look.y, -look.x, 0))
    cone(k, head + look * 0.27, head + look * 0.56 - Vector((0, 0, 0.05)), 0.12, "beak", 0.75)
    for s in (-1, 1):
        eye(k, head + look * 0.21 + side * s * 0.21 + Vector((0, 0, 0.08)), 0.06, look + side * s * 0.8)
        ball(k, 0.085, head + look * 0.3 + side * s * 0.05 - Vector((0, 0, 0.2)), "comb", 9, 7)
    for i, r in enumerate((0.11, 0.14, 0.12)):  # the comb
        ball(k, r, head + look * (0.16 - i * 0.16) + Vector((0, 0, 0.3 + 0.03 * (i == 1))), "comb", 10, 7)
    for i in range(5):  # the tail, a fan of soft feathers
        a = math.radians(-34 + 17 * i)
        blob(k, (1.08 + 0.1 * math.cos(a), math.sin(a) * 0.34, 1.12 + 0.1 * math.cos(a * 2)), (0.13, 0.1, 0.42), "hen" if i % 2 else "hen_d", 10, 7, Matrix.Rotation(-a * 0.7, 3, "X") @ Matrix.Rotation(math.radians(30), 3, "Y"))
    for j, (x, z, L) in enumerate(((-0.02, 0.72, 0.42), (0.16, 0.6, 0.4), (0.34, 0.5, 0.36))):  # a wing on the front
        blob(k, (x, -0.76 + 0.02 * j, z), (L, 0.09, 0.15), "hen_d" if j % 2 == 0 else "hen", 12, 7, Matrix.Rotation(math.radians(10), 3, "Y"))


def ostrich_egg(k, rng):
    """One huge speckled egg wearing the ostrich's black and white feathers, long neck and all."""
    egg(k, 1.95, "egg_big", Matrix.Translation((0.12, 0.05, 0.34)), 28, 18)
    for s in (-1, 1):  # two big toes each
        for dx, L in ((-0.08, 0.3), (0.1, 0.44)):
            blob(k, (0.12 + s * 0.34 + dx, -0.36, 0.07), (0.085, L * 0.62, 0.075), "ostrich", 10, 6)
        k.tube([(0.12 + s * 0.34, -0.14, 0.05), (0.12 + s * 0.3, -0.04, 0.5)], [0.1, 0.13], "ostrich", 8)
    for ring_, (z, q, n, L) in enumerate(((0.62, 0.66, 17, 0.4), (0.84, 0.72, 17, 0.44))):  # a skirt of plumes
        for i in range(n):
            a = TAU * (i + 0.5 * ring_) / n
            c, s = math.cos(a), math.sin(a)
            tip = i % 6 == 0
            rot = Vector((c * 0.55, s * 0.55, -0.8)).to_track_quat("Z", "Y").to_matrix()
            blob(k, (0.12 + c * (q + 0.1), 0.05 + s * (q + 0.1), z - 0.14), (0.17, 0.09, L * 0.62), "label" if tip else "plume", 9, 6, rot)
    for s in (-1, 1):  # white-tipped wings
        for j in range(3):
            rot = Vector((s * 0.75, 0.25, 0.75 - 0.42 * j)).to_track_quat("Z", "Y").to_matrix()
            blob(k, (0.12 + s * 0.98, 0.12, 1.2 - j * 0.15), (0.13, 0.09, 0.32), "label" if j == 0 else "plume", 9, 6, rot)
    neck = curve([(-0.42, -0.5, 0.75), (-0.78, -0.66, 1.25), (-0.72, -0.62, 1.9), (-0.52, -0.6, 2.4)], 5)
    n = len(neck) - 1
    k.tube(neck, [0.2 - 0.08 * i / n for i in range(n + 1)], "ostrich", 12)
    k.lathe([(0.13, -0.05), (0.21, -0.03), (0.21, 0.05), (0.13, 0.07)], 14, "label", at=(-0.76, -0.65, 1.42), closed=True)
    head = Vector((-0.5, -0.66, 2.52))
    blob(k, head, (0.24, 0.27, 0.2), "ostrich", 16, 10)
    blob(k, head + Vector((0, -0.32, -0.06)), (0.17, 0.22, 0.075), "beak", 14, 7)
    for s in (-1, 1):
        eye(k, head + Vector((s * 0.17, -0.12, 0.1)), 0.09, (s * 0.7, -0.7, 0.15))
        for j in (-1, 0, 1):
            k.tube([head + Vector((s * 0.19, -0.14 + 0.05 * j, 0.18)), head + Vector((s * 0.29, -0.2 + 0.09 * j, 0.24))], [0.014, 0.006], "ink", 4)
    for i in range(7):  # fluff on top
        a = i * 2.39996
        lock(k, head + Vector((0, 0, 0.15)), head + Vector((math.cos(a) * 0.13, 0.05 + math.sin(a) * 0.13, 0.38)), "plume", 0.03, (0, 0, 0), 4)


# ---------------------------------------------------------------------------
# The odd ones
# ---------------------------------------------------------------------------

def lump(k, rng, at, r, key, size=(1, 1, 1)):
    """A knobbly truffle."""
    vs = ball(k, r, (0, 0, 0), key, 24, 15, 0.9)
    bumps = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(), rng.uniform(0.06, 0.15)) for _ in range(44)]
    for v in vs:
        d = v.co.normalized()
        v.co *= 0.9 + sum(h * math.exp(-((d - b).length / 0.22) ** 2) for b, h in bumps)
        v.co = Vector([a + c * q for a, c, q in zip(at, v.co, size)])


def truffle(k, rng):
    """A truffle that grew into a little pig. Its snout is the cut end, pale and marbled."""
    lump(k, rng, (0.08, 0.1, 1.02), 1.0, "truffle", (1.08, 1.0, 0.9))
    for x, y in ((-0.5, -0.42), (0.56, -0.42), (-0.46, 0.56), (0.58, 0.56)):
        lump(k, rng, (x, y, 0.24), 0.27, "truffle", (1, 1, 1.0))
    M = Matrix.Translation((-0.04, -0.82, 1.02)) @ Matrix.Rotation(math.radians(82), 4, "X")
    k.lathe([(0.5, -0.1), (0.5, 0.18), (0.46, 0.26)], 24, "truffle", M=M, caps=False)
    k.lathe([(0.47, 0.18), (0.46, 0.27), (0.38, 0.3), (0, 0.31)], 24, "flesh", M=M)
    for s in (-1, 1):
        blob(k, M @ Vector((s * 0.16, 0.0, 0.31)), (0.075, 0.03, 0.12), "ink", 10, 6)
        eye(k, (s * 0.42 - 0.02, -0.74, 1.46), 0.1, (s * 0.35, -0.9, 0.2), "label")
        ear = [(0, 0), (0.3, 0.06), (0.36, 0.34), (0.12, 0.62), (-0.1, 0.32)]  # folded over at the tip
        T = Matrix.Translation((s * 0.42, -0.3, 1.7)) @ Matrix.Rotation(math.radians(s * 24), 4, "Y") @ Matrix.Rotation(math.radians(24), 4, "X")
        for key, f, y in (("truffle", 1.0, 0.0), ("pink", 0.68, -0.045)):
            pts = [(u * f + 0.04 * (1 - f), v * f + 0.1 * (1 - f)) for u, v in ear]
            k.loft([[T @ Vector((s * u, y + h - 0.5 * max(0, v - 0.3), v)) for u, v in pts] for h in (-0.035, 0.045)], key)
    k.tube(curve([(0.62, 0.95, 1.1), (0.95, 1.05, 1.25), (0.98, 1.05, 1.5), (0.74, 1.05, 1.48), (0.8, 1.08, 1.24), (1.12, 1.12, 1.3)], 5), [0.09 - 0.0022 * i for i in range(26)], "pink", 7)


def frog_slime(k, rng):
    """A glass jar that is a frog, filled to the brim and grinning about it."""
    prof = [(0, 0.06), (0.62, 0.08), (0.9, 0.34), (0.98, 0.7), (0.9, 1.05), (0.68, 1.3), (0.6, 1.42), (0.6, 1.55)]
    k.lathe(prof, 28, "slime", caps=False)
    k.lathe([(0.6, 1.42), (0.7, 1.44), (0.72, 1.54), (0.7, 1.64), (0.6, 1.66)], 26, "glass", closed=True)
    k.lathe([(0.55, 0.0), (0.72, 0.03), (0.75, 0.12), (0.62, 0.16)], 26, "glass", closed=True)
    k.lathe([(0, 1.5), (0.62, 1.58), (0.66, 1.7), (0.5, 1.84), (0.24, 1.92), (0, 1.94)], 22, "slime_g")
    blob(k, (0, -0.42, 0.5), (0.62, 0.56, 0.4), "slime_l", 20, 11)  # the pale belly
    for s in (-1, 1):
        ball(k, 0.33, (s * 0.52, -0.42, 1.5), "slime", 16, 10)
        blob(k, (s * 0.54, -0.62, 1.54), (0.21, 0.15, 0.22), "goldy", 14, 9)
        blob(k, (s * 0.55, -0.75, 1.54), (0.13, 0.06, 0.075), "ink", 12, 7)
        ball(k, 0.035, (s * 0.55 - 0.05, -0.81, 1.59), "label", 6, 4)
        # haunches and long-toed feet
        blob(k, (s * 0.9, 0.1, 0.42), (0.34, 0.52, 0.38), "slime", 14, 9, Matrix.Rotation(math.radians(s * -14), 3, "Y"))
        for a in (-34, 0, 34):
            c, q = math.sin(math.radians(a + s * 16)), -math.cos(math.radians(a + s * 16))
            k.tube([(s * 0.82, -0.36, 0.08), (s * 0.82 + c * 0.42, -0.36 + q * 0.42, 0.07)], [0.09, 0.055], "slime_d", 7)
            ball(k, 0.095, (s * 0.82 + c * 0.45, -0.36 + q * 0.45, 0.085), "slime_d", 9, 6)
        k.tube(curve([(s * 0.62, -0.66, 0.78), (s * 0.7, -0.96, 0.52), (s * 0.42, -1.04, 0.3)], 4), [0.12, 0.12, 0.11, 0.1, 0.1, 0.09, 0.09, 0.09, 0.1], "slime", 8)
    smile = []
    for i in range(13):
        u = i / 6 - 1
        a = math.radians(-90 + u * 44)
        z = 0.98 + 0.16 * u * u
        q = 0.925 - 0.1 * u * u
        smile.append((math.cos(a) * q, math.sin(a) * q, z))
    k.tube(smile, [0.025] + [0.045] * 11 + [0.025], "slime_d", 7)
    for a, low, r in ((-52, 1.16, 0.13), (12, 0.72, 0.15), (168, 0.95, 0.13), (70, 0.8, 0.14), (125, 1.05, 0.12)):  # over the brim
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = 0.8 if low > 1.1 else 0.98
        pts = curve([(c * 0.45, s * 0.45, 1.74), (c * 0.72, s * 0.72, 1.62), (c * 0.76, s * 0.76, 1.42), (c * q, s * q, low)], 4)
        k.tube(pts, [r] * 8 + [r * 0.8] * (len(pts) - 8), "slime_g", 8)
        ball(k, r * 1.25, pts[-1], "slime_g", 10, 7)
    for x, y, z, r in ((0.1, -0.1, 1.98, 0.17), (-0.2, 0.12, 1.92, 0.13), (0.28, 0.2, 1.88, 0.09)):
        ball(k, r, (x, y, z), "slime_l", 11, 7)


MODELS = {
    "Good_EmuFeather": emu_feather, "Good_TurkeyFeather": turkey_feather, "Good_DuckFeather": duck_feather,
    "Good_ChickenEgg": chicken_egg, "Good_OstrichEgg": ostrich_egg,
    "Good_Truffle": truffle, "Good_FrogSlime": frog_slime,
}


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------

def export():
    SA.clear_scene()
    objs = []
    for i, name in enumerate(sorted(MODELS)):
        k = B.Kit(name)
        MODELS[name](k, random.Random(name))
        o = k.to_object("%s__Body" % name)
        xs, zs = [v.co.x for v in o.data.vertices], [v.co.z for v in o.data.vertices]
        o.data.transform(Matrix.Translation((i * SLOT - (min(xs) + max(xs)) / 2, 0, -min(zs))))
        print("%-20s %5d triangles" % (name, SA.tri_count(o)))
        objs.append(o)
    # One texture for them all: join, paint, then take them apart again by slot.
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    names = [o.name for o in objs]
    bpy.ops.object.join()
    whole = objs[0]
    whole.name = whole.data.name = "Whole"
    for me in [m for m in bpy.data.meshes if m.users == 0]:  # they still hold the names
        bpy.data.meshes.remove(me)
    B.bake_object(whole, TEXTURE, 1024 if DRAFT else 2048, [whole])
    parts = []
    for i, name in enumerate(names):
        o = whole.copy()
        o.data = whole.data.copy()
        SA.link_obj(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if round(v.co.x / SLOT) != i], context="VERTS")
        bmesh.ops.translate(bm, vec=(-i * SLOT, 0, 0), verts=bm.verts[:])
        bm.to_mesh(o.data)
        bm.free()
        o.location.x = i * SLOT
        parts.append((o, name))
    bpy.data.objects.remove(whole)
    for o, name in parts:
        o.name = o.data.name = name
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.context.scene.name = os.path.basename(OUT)[:-4]
    bpy.ops.object.select_all(action="DESELECT")
    for o, _ in parts:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported %s: %.1f MB" % (OUT, os.path.getsize(OUT) / 1e6))


def check():
    """Reads the file back the way the game does."""
    d = open(OUT, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    at = {}
    for n in js["nodes"]:
        mesh = js["meshes"][n["mesh"]]
        assert mesh["name"] == n["name"] and n["name"].endswith("__Body"), n
        assert len(mesh["primitives"]) == 1, n["name"]
        tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
        assert tris < 20000, (n["name"], tris)  # Roblox's limit for one mesh is about 21,000
        at[n["name"].split("__")[0]] = n.get("translation", [0])[0]
    assert sorted(at, key=at.get) == sorted(MODELS), at
    assert len(js["images"]) == 1
    print("CHECK ok: %d models, 1 texture" % len(at))


def preview():
    """Every item from the exported file, seen the way the inventory shows them."""
    SA.clear_scene()
    cols, rows = 5, math.ceil(len(MODELS) / 5)
    cell = 3.7
    SA.setup_preview_scene((1500, 300 * rows), 8 if DRAFT else 48)
    sc = bpy.context.scene
    sc.render.threads = 4
    sun = bpy.data.objects["Sun"]
    sun.rotation_euler, sun.data.energy = (math.radians(50), 0, math.radians(-22)), 3.6
    bpy.data.objects.remove(bpy.data.objects["Ground"])
    sc.world.node_tree.links.clear()
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb((226, 232, 238))
    bg.inputs["Strength"].default_value = 1.3
    bpy.ops.import_scene.gltf(filepath=OUT)
    turn = Matrix.Rotation(math.radians(20), 4, "X") @ Matrix.Rotation(math.radians(-24), 4, "Z")
    for i, name in enumerate(MODELS):
        o = bpy.data.objects[name + "__Body"]
        pts = [Vector(c) for c in o.bound_box]
        lo = Vector([min(p[j] for p in pts) for j in range(3)])
        hi = Vector([max(p[j] for p in pts) for j in range(3)])
        s = 3.0 / max((hi - lo).length * 0.82, 0.1)
        x, z = (i % cols - (cols - 1) / 2) * cell, ((rows - 1) / 2 - i // cols) * cell
        o.matrix_world = Matrix.Translation((x, 0, z)) @ turn @ Matrix.Scale(s, 4) @ Matrix.Translation(-(lo + hi) / 2)
    card = bpy.data.materials.new("card")
    card.use_nodes = True
    card.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb((132, 176, 98))
    me = bpy.data.meshes.new("Wall")
    me.from_pydata([(-90, 60, -90), (90, 60, -90), (90, 60, 90), (-90, 60, 90)], [], [(0, 1, 2, 3)])
    me.materials.append(card)
    SA.link_obj(bpy.data.objects.new("Wall", me))
    cam = bpy.data.cameras.new("Cam")
    cam.type, cam.ortho_scale = "ORTHO", cols * cell
    co = bpy.data.objects.new("Cam", cam)
    co.location, co.rotation_euler = (0, -30, 0), (math.pi / 2, 0, 0)
    SA.link_obj(co)
    sc.camera = co
    sc.render.film_transparent = False
    sc.render.filepath = PREVIEW
    bpy.ops.render.render(write_still=True)
    print("preview", PREVIEW)


def main():
    if "--no-export" not in sys.argv:
        export()
        check()
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
