"""What the farm animals give: one item for each species, all in ONE file.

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
PACK, ROWS = "FarmPack_Goods", 3  # zone7_items.py makes a second pack with its own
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
    "oakleaf": sol((206, 118, 40), (240, 164, 68)),
    "slime": sol((92, 186, 40), (162, 232, 72)),
    "slime_l": sol((196, 246, 118), (228, 255, 168)),
    "slime_d": sol((52, 136, 40), (84, 172, 48)),
    "cork": sol((176, 126, 80), (216, 168, 116), 5),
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


# ---------------------------------------------------------------------------
# Milk
# ---------------------------------------------------------------------------

def cow_milk(k, rng):
    """The classic glass bottle, with a cowhide label and a bell."""
    k.lathe([(0, 0), (0.56, 0), (0.64, 0.08), (0.64, 1.5), (0.6, 1.7), (0.36, 2.12), (0.3, 2.35), (0.3, 2.5)], 24, "milk", caps=False)
    k.lathe([(0.3, 2.44), (0.38, 2.46), (0.38, 2.64), (0.3, 2.66)], 24, "glass", closed=True)
    k.lathe([(0.57, 0.0), (0.665, 0.05), (0.665, 0.16), (0.6, 0.2)], 24, "glass", closed=True)
    k.lathe([(0.6, 0.42), (0.675, 0.44), (0.675, 1.34), (0.6, 1.36)], 24, "label", closed=True)
    for a, z, w, h in ((-108, 1.04, 0.24, 0.2), (-72, 0.72, 0.2, 0.24), (-36, 1.1, 0.2, 0.17), (-140, 0.66, 0.15, 0.16), (-5, 0.68, 0.2, 0.15), (30, 1.0, 0.22, 0.2), (75, 0.8, 0.24, 0.22), (120, 1.0, 0.2, 0.22), (170, 0.95, 0.24, 0.24)):
        wob = [rng.uniform(0.78, 1.2) for _ in range(5)]  # a cow's patch, curved round the glass
        rim = []
        for i in range(20):
            t = TAU * i / 20
            q = 1 + 0.2 * (wob[0] - 0.4) * math.sin(2 * t + wob[1] * 9) + 0.14 * math.sin(3 * t + wob[2] * 9)
            b = math.radians(a) + math.cos(t) * w * q / 0.675
            rim.append((b, min(1.33, max(0.45, z + math.sin(t) * h * q))))
        mid = math.radians(a)
        rows = [[(mid + (b - mid) * f, z + (y - z) * f) for b, y in rim] for f in (0.35, 0.7, 1.0)]
        k.loft([[(math.cos(b) * 0.684, math.sin(b) * 0.684, y) for b, y in row] for row in rows]
               + [[(math.cos(b) * 0.66, math.sin(b) * 0.66, y) for b, y in rows[2]]], "patch")
    k.lathe([(0.41, 2.58), (0.43, 2.66), (0.4, 2.84), (0.33, 2.89), (0, 2.9)], 20, "redfoil")
    k.tube(ring(0.36, (0, 0, 2.16), 18), 0.045, "twine", 6, closed=True)
    k.tube([(0, -0.38, 2.14), (0, -0.52, 1.95)], 0.035, "twine", 5)
    M = Matrix.Translation((0, -0.63, 1.62)) @ Matrix.Rotation(math.radians(-14), 4, "X")
    k.lathe([(0.0, 0.02), (0.2, 0.02), (0.235, 0.0), (0.225, 0.05), (0.17, 0.2), (0.13, 0.31), (0, 0.35)], 14, "goldy", M=M)
    ball(k, 0.06, (0, -0.64, 1.61), "steel_d", 8, 5)


def goat_milk(k, rng):
    """A squat jar under a green cloth tied down with twine."""
    k.lathe([(0, 0), (0.78, 0), (0.88, 0.1), (0.9, 0.9), (0.84, 1.2), (0.62, 1.44), (0.6, 1.6)], 24, "milk", caps=False)
    k.lathe([(0.78, 0.0), (0.905, 0.07), (0.92, 0.18), (0.84, 0.22)], 24, "glass", closed=True)
    n = 32
    rows = [(0.0, 1.98, 0), (0.42, 1.94, 0), (0.62, 1.82, 0), (0.67, 1.56, 0.01), (0.8, 1.36, 0.07), (1.0, 1.16, 0.12)]
    pts = [[Vector((math.cos(TAU * i / n) * (r + w * math.cos(8 * TAU * i / n)), math.sin(TAU * i / n) * (r + w * math.cos(8 * TAU * i / n)), z + w * 0.4 * math.sin(8 * TAU * i / n)))
            for i in range(n)] for r, z, w in rows]
    for j in range(1, len(pts)):  # checks: each patch of cloth is a thin tile
        for i in range(n):
            a, b, c, d = pts[j - 1][i], pts[j - 1][(i + 1) % n], pts[j][(i + 1) % n], pts[j][i]
            key = "gingham" if (i // 2 + j) % 2 else "gingham_w"
            low = [p * 0.95 for p in (a, b, c, d)]
            k.loft([[a, b, c, d], low], key) if j > 1 else k.loft([[a, c, d], [a * 0.95, c * 0.95, d * 0.95]], key)
    k.tube(ring(0.7, (0, 0, 1.55), 22), 0.06, "twine", 6, closed=True)
    bow(k, (0, -0.76, 1.55), 0.3, "twine")
    # a pair of curled horns on the front of the jar
    for s in (-1, 1):
        k.tube(curve([(s * 0.1, -0.9, 0.5), (s * 0.2, -0.93, 0.92), (s * 0.48, -0.83, 1.0), (s * 0.56, -0.77, 0.7), (s * 0.4, -0.87, 0.58)], 4),
               [0.1 - 0.0045 * i for i in range(17)], "needle", 7)


def donkey_milk(k, rng):
    """A blue enamel churn, full to the brim, with its lid leaning on it."""
    prof = [(0, 0), (0.74, 0), (0.8, 0.07), (0.8, 1.35), (0.74, 1.55), (0.48, 1.86), (0.46, 2.1), (0.6, 2.28), (0.6, 2.36), (0.52, 2.36), (0.42, 2.22), (0, 2.22)]
    k.lathe(prof, 26, "enamel", caps=False)
    k.lathe([(0, 2.21), (0.46, 2.21), (0.45, 2.29), (0.2, 2.33), (0, 2.34)], 20, "milk")
    for z in (0.02, 1.3):
        k.lathe([(0.76, z), (0.85, z + 0.02), (0.85, z + 0.14), (0.76, z + 0.16)], 26, "enamel_d", closed=True)
    k.lathe([(0.55, 2.3), (0.64, 2.28), (0.64, 2.38), (0.55, 2.4)], 22, "enamel_d", closed=True)
    for s in (-1, 1):
        k.tube(curve([(s * 0.46, 0, 2.0), (s * 0.92, 0, 2.0), (s * 1.0, 0, 1.7), (s * 0.76, 0, 1.48)], 4), 0.07, "enamel_d", 7)
    # milk run over the lip
    k.tube(curve([(0.1, -0.5, 2.33), (0.13, -0.65, 2.28), (0.14, -0.55, 2.02), (0.15, -0.62, 1.78)], 4), [0.13, 0.14, 0.13, 0.12, 0.11, 0.1, 0.1, 0.1, 0.1, 0.11, 0.12, 0.12, 0.12], "milk", 8)
    ball(k, 0.15, (0.15, -0.64, 1.78), "milk", 10, 7)
    # a drop on the front
    M = Matrix.Translation((0, -0.8, 0.72)) @ Matrix.Diagonal((1, 0.3, 1, 1))
    k.lathe([(0, -0.3), (0.2, -0.22), (0.27, -0.05), (0.2, 0.14), (0.08, 0.34), (0, 0.46)], 16, "milk", M=M)
    M = Matrix.Translation((1.0, -0.62, 0.52)) @ Matrix.Rotation(math.radians(28), 4, "Z") @ Matrix.Rotation(math.radians(74), 4, "X")
    k.lathe([(0, 0), (0.46, 0), (0.52, 0.05), (0.5, 0.13), (0.3, 0.2), (0.12, 0.22), (0.1, 0.3), (0.16, 0.36), (0.1, 0.43), (0, 0.44)], 20, "enamel_d", M=M)


# ---------------------------------------------------------------------------
# Wool and hair
# ---------------------------------------------------------------------------

def sheep_wool(k, rng):
    """A plump, curly fleece rolled up and tied round the middle."""
    g = math.pi * (3 - math.sqrt(5))
    count = 58
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        q = math.sqrt(1 - z * z)
        x, y = math.cos(i * g) * q, math.sin(i * g) * q
        waist = 0.86 if abs(x) < 0.16 else 1.0
        c = (x * 1.1, y * 0.74 * waist, 0.92 + z * 0.66 * waist)
        r = rng.uniform(0.25, 0.33) * (0.72 if abs(x) < 0.16 else 1)
        ball(k, r, c, "fleece" if i % 4 else "fleece_d", 9, 6)
        if y < 0.35 and i % 2 == 0:  # a curl on top of the puff
            out = Vector((x, y * 1.3, z)).normalized()
            t = out.to_track_quat("Z", "Y")
            spiral = [Vector(c) + out * r * 0.93 + t @ Vector((math.cos(a) * r * 0.62 * (1 - j / 13), math.sin(a) * r * 0.62 * (1 - j / 13), 0.05 * j / 13)) for j, a in enumerate([j * 0.85 for j in range(12)])]
            k.tube(spiral, 0.042, "fleece", 5)
    ball(k, 0.8, (0, 0, 0.92), "fleece_d", 14, 8, 0.8)
    turn = Matrix.Rotation(math.pi / 2, 3, "Y")
    for dx in (-0.055, 0.055):
        k.tube([Vector((dx, p.y * 0.92, 0.92 + p.z * 0.86)) for p in ring(0.98, n=24, tilt=turn)], 0.065, "twine", 6, closed=True)
    bow(k, (0, -0.95, 1.15), 0.34, "twine")


def llama_wool(k, rng):
    """Spun into a warm ball of yarn, with two needles through it."""
    R, c = 0.92, Vector((0, 0, 0.92))
    ball(k, R * 0.95, c, "yarn_d", 20, 12)
    axes = [(0.2, -0.5, 1), (1, -0.5, 0.35), (-0.9, -0.6, 0.5), (0.35, -1, -0.2), (-0.3, 0.9, 0.6)]
    for j, a in enumerate(axes):
        tilt = Vector(a).normalized().to_track_quat("Z", "Y").to_matrix()
        lift = 0.97 + 0.022 * ((j * 2) % 5)
        for i in range(-3, 4):
            h = i * 0.115
            k.tube(ring(math.sqrt(1 - h * h) * R * lift, c + tilt @ Vector((0, 0, h * R * lift)), 22, tilt), 0.062, ("yarn", "yarn_l")[(i + j) % 2] if i % 3 else "yarn", 5, closed=True)
    k.tube(curve([(0.55, -0.72, 0.3), (0.9, -0.95, 0.07), (1.25, -0.6, 0.07), (1.5, -0.95, 0.07), (1.15, -1.25, 0.07)], 6), 0.062, "yarn_l", 6)
    for s in (-1, 1):
        a, b = Vector((s * -0.75, 0.35, 0.5)), Vector((s * 0.98, 0.3, 2.35))
        k.tube([a, b], [0.055, 0.06], "needle", 7)
        ball(k, 0.13, b, "redfoil", 10, 7)


def buffalo_hair(k, rng):
    """Dark, shaggy and wavy, bound with a leather strap."""
    for i in range(84):
        a, q = i * 2.39996, math.sqrt((i + 0.5) / 84)
        d = Vector((math.cos(a) * q, math.sin(a) * q * 0.75, 0))
        side = Vector((-math.sin(a), math.cos(a), 0)) * rng.choice((-1, 1))
        h = (1.75 - 0.75 * q * q) * rng.uniform(0.8, 1.1)
        w = rng.uniform(0.08, 0.17)
        pts = curve([d * 0.2 + Vector((0, 0, 0.5)), d * 0.55 + side * w + Vector((0, 0, 0.55 + h * 0.35)), d * 0.85 - side * w + Vector((0, 0, 0.58 + h * 0.68)),
                     d * 1.12 + side * w + Vector((0, 0, 0.6 + h * 0.9)), d * 1.4 - side * w * 0.5 + Vector((0, 0, 0.6 + h * (1 - 0.18 * q)))], 2)
        n = len(pts) - 1
        k.tube(pts, [max(0.008, 0.088 * (0.75 + 0.5 * math.sin(math.pi * min(1, 1.4 * j / n))) * min(1, 2.4 * (1 - j / n))) for j in range(n + 1)],
               ["bison", "bison_l", "bison"][i % 3], 5)
    for i in range(12):  # the cut ends under the tie
        a = TAU * i / 12
        lock(k, (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.62), (math.cos(a) * 0.36, math.sin(a) * 0.36, rng.uniform(0.0, 0.1)), "bison", 0.11, (0, 0, 0), 4)
    k.lathe([(0.2, 0.42), (0.31, 0.44), (0.33, 0.56), (0.31, 0.7), (0.2, 0.72)], 16, "leather", closed=True)
    for s in (-1, 1):
        k.tube(curve([(0, -0.32, 0.57), (s * 0.2, -0.46, 0.38), (s * 0.3, -0.42, 0.08)], 4), 0.05, "leather", 6)
    ball(k, 0.1, (0, -0.36, 0.57), "leather", 8, 6)


def horse_hair(k, rng):
    """Long, smooth and swept to one side like a tail in the wind, with a red ribbon."""
    for i in range(46):
        a, q = i * 2.39996, math.sqrt((i + 0.5) / 46)
        x, y = math.cos(a) * q, math.sin(a) * q
        long = 1 - 0.3 * q * rng.uniform(0.5, 1.3)
        pts = curve([(x * 0.17, y * 0.17, 0.5), (x * 0.42 - 0.22, y * 0.36, 1.25), (x * 0.5 - 0.02, y * 0.4, 1.25 + 0.95 * long),
                     (0.62 * long + x * 0.42, y * 0.34, 1.35 + 1.35 * long), (1.45 * long + x * 0.2, y * 0.26, 1.3 + 1.12 * long)], 3)
        n = len(pts) - 1
        k.tube(pts, [max(0.006, 0.1 * (0.7 + 0.5 * math.sin(math.pi * min(1, 1.3 * j / n))) * min(1, 2.6 * (1 - j / n))) for j in range(n + 1)],
               ["mane", "mane", "mane_l"][i % 3], 5)
    for i in range(10):
        a = TAU * i / 10
        lock(k, (math.cos(a) * 0.14, math.sin(a) * 0.14, 0.62), (math.cos(a) * 0.27, math.sin(a) * 0.27, rng.uniform(0, 0.08)), "mane", 0.1, (0, 0, 0), 4)
    k.lathe([(0.2, 0.4), (0.29, 0.42), (0.3, 0.55), (0.29, 0.68), (0.2, 0.7)], 16, "redfoil", closed=True)
    bow(k, (0, -0.33, 0.55), 0.36, "redfoil")


def rabbit_hair(k, rng):
    """Short, pale and soft: a round, downy brush, with a pink ribbon."""
    for i in range(110):
        a, q = i * 2.39996, math.sqrt((i + 0.5) / 110)

        def at(r, z, turn):
            return Vector((math.cos(a + turn) * r * q, math.sin(a + turn) * r * q * 0.9, z))
        top = (2.2 - 0.95 * q ** 2.6) * rng.uniform(0.93, 1.04)
        j1, j2 = rng.uniform(-0.12, 0.12), rng.uniform(-0.16, 0.16)
        pts = curve([at(0.2, 0.4, 0), at(0.62, 0.6 + (top - 0.6) * 0.3, j1), at(0.98, 0.6 + (top - 0.6) * 0.68, 0.12 + j1), at(1.12 + j2, top, 0.3 + j2)], 3)
        n = len(pts) - 1
        k.tube(pts, [max(0.008, 0.115 * (0.6 + 0.6 * math.sin(math.pi * j / n)) * min(1, 2.6 * (1 - j / n)) ** 0.6) for j in range(n + 1)], "bunny" if i % 4 else "bunny_d", 6)
    for i in range(12):
        a = TAU * i / 12
        lock(k, (0, 0, 0.5), (math.cos(a) * 0.34, math.sin(a) * 0.34, 0.02), "bunny_d", 0.13, (0, 0, 0), 4)
    k.tube(ring(0.27, (0, 0, 0.4), 16), 0.075, "ribbon", 7, closed=True)
    bow(k, (0, -0.38, 0.42), 0.36, "ribbon")


# ---------------------------------------------------------------------------
# Feathers
# ---------------------------------------------------------------------------

def bulge(t, peak, power=0.8):
    """0 at both ends of a vane, 1 at `peak`."""
    t = min(max((t - 0.12) / 0.88, 0.001), 0.999)
    e = math.log(0.5) / math.log(peak)
    return math.sin(math.pi * t ** e) ** power


def emu_feather(k, rng):
    """An emu's feather has two shafts from one quill, loose and hairy."""
    k.tube([(0, 0, 0), (0, 0, 0.42)], [0.05, 0.085], "quill", 7)
    for s, y in ((-1, 0.06), (1, -0.06)):
        feather(k, rng, [(0, y, 0.32), (s * 0.16, y, 1.0), (s * 0.5, y, 1.9), (s * 1.02, y, 2.55)], lambda t: 0.12 + 0.44 * bulge(t, 0.5, 0.6),
                lambda t, out: "emu_l" if out else "emu", 40, thick=0.02, sweep=0.95, shaggy=0.55, lay=0.8, vane=False)


def turkey_feather(k, rng):
    """Broad and barred, with a pale tip."""
    def colour(t, out):
        if t + out * 0.05 > 0.76:
            return "turkey_l"
        if t > 0.64:
            return "turkey_d"
        return "turkey_d" if int(t * 15 + out * 0.8) % 2 else "turkey"
    feather(k, rng, [(-0.35, 0, 0), (-0.2, 0, 0.9), (0.02, 0, 1.9), (0.3, 0, 2.8)], lambda t: 0.08 + 0.72 * bulge(t, 0.66, 0.6), colour, 34, sweep=0.55, lay=1.6)


def duck_feather(k, rng):
    """Small, white and curled at the end, with the blue band of a mallard's wing."""
    def colour(t, out):
        if 0.44 < t < 0.66 and out:
            return "duck_b"
        return "duck_g" if t < 0.32 and not out else "duck"
    feather(k, rng, [(0.5, 0, 0), (0.2, 0, 0.55), (-0.06, 0, 1.25), (0.05, 0, 1.95), (0.5, 0, 2.3)], lambda t: 0.08 + 0.6 * bulge(t, 0.5, 0.65), colour, 28, sweep=0.6, lay=1.6)


# ---------------------------------------------------------------------------
# Eggs
# ---------------------------------------------------------------------------

def chicken_egg(k, rng):
    """Three eggs in a straw nest."""
    nest(k, rng, 1.05, 74, 0.5)
    for x, y, yaw, tilt, key in ((-0.4, 0.08, 10, 14, "egg_b"), (0.42, 0.1, -20, -14, "egg_w"), (0.02, -0.38, 0, -4, "egg_b")):
        M = Matrix.Translation((x, y, 0.2)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-tilt), 4, "Y") @ Matrix.Rotation(math.radians(12 if y < 0 else -8), 4, "X")
        egg(k, 1.12, key, M)


def ostrich_egg(k, rng):
    """One huge speckled egg, too big for its ring of straw."""
    nest(k, rng, 0.98, 56, 0.4)
    egg(k, 2.35, "egg_big", Matrix.Translation((0, 0, 0.12)), 28, 18)


# ---------------------------------------------------------------------------
# The odd ones
# ---------------------------------------------------------------------------

def lump(k, rng, at, r, key, flat=None):
    """A knobbly truffle, sliced off at the plane `flat` (a direction) if given."""
    vs = ball(k, r, (0, 0, 0), key, 22, 14, 0.86)
    bumps = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(), rng.uniform(0.06, 0.15)) for _ in range(38)]
    for v in vs:
        d = v.co.normalized()
        v.co *= 0.9 + sum(h * math.exp(-((d - b).length / 0.24) ** 2) for b, h in bumps)
        v.co += Vector(at)
    if flat:
        for v in vs:
            over = (v.co - Vector(at)).dot(flat) - r * 0.1
            if over > 0:
                v.co -= flat * over


def truffle(k, rng):
    """A whole one, a cut one that shows its marbling, and an oak leaf."""
    lump(k, rng, (-0.36, 0.3, 0.9), 0.95, "truffle")
    face = Vector((0.22, -0.9, 0.38)).normalized()
    at = Vector((0.62, -0.62, 0.58))
    lump(k, rng, at, 0.68, "truffle", face)
    M = Matrix.Translation(at + face * 0.05) @ face.to_track_quat("Z", "Y").to_matrix().to_4x4()
    k.lathe([(0.63, 0.0), (0.6, 0.05), (0.5, 0.07), (0, 0.075)], 22, "flesh", M=M)
    side = [(0.0, 0.05), (0.16, 0.16), (0.3, 0.1), (0.46, 0.27), (0.62, 0.15), (0.78, 0.25), (0.92, 0.11), (1.08, 0.0)]
    outline = side + [(u, -v) for u, v in reversed(side[1:-1])]
    M = Matrix.Translation((-0.42, -0.86, 0.1)) @ Matrix.Rotation(math.radians(196), 4, "Z") @ Matrix.Rotation(math.radians(-24), 4, "Y") @ Matrix.Rotation(math.radians(-30), 4, "X")
    k.loft([[M @ Vector((u, v, abs(v) * 0.4 + z)) for u, v in outline] for z in (0, 0.05)], "oakleaf")
    k.tube([M @ Vector((-0.3, 0, 0.03)), M @ Vector((1.0, 0, 0.07))], [0.04, 0.02], "leather", 5)


def frog_slime(k, rng):
    """A jar so full that the slime climbs out."""
    k.lathe([(0, 0), (0.72, 0), (0.82, 0.1), (0.84, 1.15), (0.74, 1.42), (0.6, 1.52), (0.6, 1.66)], 24, "slime", caps=False)
    k.lathe([(0.7, 0.0), (0.85, 0.05), (0.87, 0.17), (0.78, 0.2)], 24, "glass", closed=True)
    k.lathe([(0.6, 1.5), (0.7, 1.52), (0.72, 1.62), (0.7, 1.72), (0.6, 1.74)], 24, "glass", closed=True)
    k.lathe([(0.0, 1.6), (0.7, 1.7), (0.74, 1.8), (0.6, 1.96), (0.3, 2.08), (0, 2.1)], 22, "slime")
    for a, L, r in ((-100, 1.0, 0.17), (-62, 0.55, 0.13), (-140, 0.45, 0.13), (-20, 0.8, 0.15), (170, 0.7, 0.15), (60, 0.8, 0.15), (110, 0.5, 0.14)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = 0.88 if L > 0.5 else 0.8
        pts = curve([(c * 0.45, s * 0.45, 1.86), (c * 0.76, s * 0.76, 1.76), (c * 0.8, s * 0.8, 1.45), (c * q, s * q, 1.62 - L)], 4)
        n = len(pts) - 1
        k.tube(pts, [r * (0.95 - 0.3 * math.sin(math.pi * i / n) + (0.3 if i >= n - 1 else 0)) for i in range(n + 1)], "slime", 8)
        ball(k, r * 1.2, pts[-1], "slime", 9, 7)
    for x, z, r in ((-0.38, 0.72, 0.13), (0.28, 0.42, 0.17), (0.5, 0.95, 0.1), (-0.52, 0.36, 0.09), (-0.05, 0.28, 0.07)):  # bubbles against the glass
        ball(k, r, (x, -math.sqrt(0.82 ** 2 - x * x), z), "slime_l", 10, 7, 1)
    for s in (-1, 1):  # two bubbles on top that look like a frog's eyes
        ball(k, 0.25, (s * 0.31, -0.2, 2.1), "slime_l", 14, 9)
        ball(k, 0.115, (s * 0.33, -0.41, 2.14), "slime_d", 10, 7)


MODELS = {
    "Good_CowMilk": cow_milk, "Good_GoatMilk": goat_milk, "Good_DonkeyMilk": donkey_milk,
    "Good_SheepWool": sheep_wool, "Good_LlamaWool": llama_wool, "Good_HorseHair": horse_hair, "Good_BuffaloHair": buffalo_hair, "Good_RabbitHair": rabbit_hair,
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
    bpy.context.scene.name = PACK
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
    cols, rows = 5, ROWS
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
