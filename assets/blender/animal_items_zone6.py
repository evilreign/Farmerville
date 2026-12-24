"""What the Zone 6 animals give: komodo dragon, anaconda, gorilla, jaguar and tiger.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_zone6.py              # bake, export, check, preview
    python assets/blender/animal_items_zone6.py --draft      # small quick bake into /tmp/goods_draft_zone6
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsZone6.glb and assets/textures/animal_items_zone6.png. A second pack next to
animal_items.py, whose tools and rules it uses; the model names are the `asset` of each item in Config/Goods.luau.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as I  # noqa: E402
import glb_names  # noqa: E402

B, SA, TAU, sol, curve, ball, ring, bow = I.B, I.SA, I.TAU, I.sol, I.curve, I.ball, I.ring, I.bow
NAME = "FarmPack_GoodsZone6"
if I.DRAFT:
    I.OUT_DIR = "/tmp/goods_draft_zone6"
I.OUT = os.path.join(I.OUT_DIR, NAME + ".glb")
I.TEXTURE = "animal_items_zone6_draft" if I.DRAFT else "animal_items_zone6"
I.PREVIEW = os.path.join(I.OUT_DIR if I.DRAFT else SA.PREV, "animal_items_zone6.png")

PAINTS = {
    "scale": sol((62, 104, 92), (116, 164, 132), 1.2),
    "scale_l": sol((96, 146, 120), (156, 198, 156), 1.2),
    "scale_d": sol((38, 66, 64), (64, 98, 88), 1.5),
    "gild": sol((214, 148, 40), (255, 216, 104)),
    "skin": sol((104, 142, 58), (158, 188, 84), 3),
    "skin_l": sol((222, 204, 120), (250, 236, 168), 3),
    "skin_d": sol((42, 50, 34), (66, 74, 44), 2),
    "banana": sol((246, 184, 36), (255, 226, 88), 1.4),
    "banana_e": sol((104, 72, 40), (142, 102, 56)),
    "banana_g": sol((150, 168, 52), (200, 204, 84)),
    "leaf": sol((34, 112, 70), (62, 150, 88), 1.6),
    "leaf_l": sol((150, 200, 104), (190, 226, 138)),
    "whisker": sol((244, 240, 230), (255, 254, 250)),
    "jag": sol((226, 154, 58), (252, 196, 98)),
    "jag_d": sol((52, 36, 34), (74, 52, 46)),
    "tig": sol((228, 112, 34), (255, 158, 66), 3),
    "tig_d": sol((38, 30, 34), (66, 52, 54), 3),
    "tig_w": sol((244, 232, 212), (255, 250, 238), 3),
    "teal": sol((32, 132, 140), (70, 182, 178)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def komodo_scale(k, rng):
    """A fan of five big keeled scales with gilded rims."""
    def scale(M, w, h, key):
        side = [(0.0, 0.0), (0.3, 0.04), (0.62, 0.2), (0.9, 0.45), (1.0, 0.62), (0.84, 0.8), (0.46, 0.93)]
        out = [(x * w, z * h) for x, z in side] + [(0, h)] + [(-x * w, z * h) for x, z in reversed(side[1:])]

        def rim(f, y):  # shrunk towards the middle, raised to the front
            return [M @ Vector((x * f, y, h * 0.52 + (z - h * 0.52) * f)) for x, z in out]
        k.loft([rim(0.92, 0.06), rim(1.0, 0.02), rim(1.0, -0.04), rim(0.88, -0.08)], "gild")
        k.loft([rim(0.88, -0.07), rim(0.8, -0.13), rim(0.52, -0.2), rim(0.2, -0.23)], key)
        keel = [M @ Vector((0, y, z * h)) for y, z in ((-0.13, 0.17), (-0.25, 0.4), (-0.26, 0.62), (-0.12, 0.86))]
        k.tube(curve(keel, 3), [0.02, 0.04, 0.055, 0.065, 0.07, 0.07, 0.06, 0.045, 0.03, 0.015], "gild", 6)
    for a, y, w, h, key in ((-62, 0.16, 0.4, 1.7, "scale_d"), (62, 0.16, 0.4, 1.7, "scale_d"), (-32, 0.02, 0.47, 2.05, "scale"), (32, 0.02, 0.47, 2.05, "scale"), (0, -0.14, 0.55, 2.35, "scale_l")):
        scale(Matrix.Translation((0, y, 0.3)) @ Matrix.Rotation(math.radians(a), 4, "Y"), w, h, key)
    k.lathe([(0.2, 0.12), (0.34, 0.16), (0.37, 0.34), (0.32, 0.52), (0.2, 0.55)], 18, "leather", closed=True)
    bow(k, (0, -0.42, 0.36), 0.32, "leather")


def snake_skin(k, rng):
    """A shed skin wound into a coil and tied, the empty tail curling out."""
    n, turns = 66, 3.3
    pts, rad = [], []
    for i in range(n + 1):
        t = i / n
        a = t * turns * TAU - 1.9
        r = 0.98 - 0.42 * t
        pts.append(Vector((math.cos(a) * r, math.sin(a) * r * 0.92, 0.33 + 1.15 * t)))
        rad.append(0.33 - 0.07 * t)
    d = (pts[-1] - pts[-2]).normalized()
    p = pts[-1]
    tail = curve([p, p + d * 0.4 + Vector((0, 0, 0.24)), p + d * 0.55 + Vector((0.1, -0.05, 0.75)), p + d * 0.2 + Vector((0.1, -0.1, 1.05)), p + d * -0.12 + Vector((0.1, -0.12, 0.92))], 5)[1:]
    line = pts + tail
    rad += [0.24 * (1 - (i + 1) / len(tail)) + 0.018 for i in range(len(tail))]
    k.tube(line, rad, "skin", 9)
    c = Vector((0, 0, 0.9))
    for i in range(2, len(line) - 2, 3):  # dark saddles along the outside, small pale-hearted spots under them
        d = (line[i + 1] - line[i - 1]).normalized()
        out = Vector((line[i].x, line[i].y, 0)).normalized() if i <= n else (line[i] - c).cross(d).cross(d).normalized() * -1
        for up, w, h, key in ((0.5, 0.23, 0.17, "skin_d"), (0.5, 0.1, 0.07, "skin_l")):
            f = rad[i] / 0.33
            o = (out + Vector((0, 0, up)))
            o = (o - d * o.dot(d)).normalized()
            s = d.cross(o)
            rows = [[line[i] + o * (rad[i] * ((1.03 if key == "skin_d" else 1.07) if q < 1 else 0.9) - 0.5 * (v * h * f) ** 2 / rad[i]) + d * u * w * f + s * v * h * f
                     for u, v in ((math.cos(TAU * j / 10) * q, math.sin(TAU * j / 10) * q) for j in range(10))] for q in (0.4, 0.97, 1.0)]
            k.loft(rows, key)
    for a in (-100, -62):  # twine round the whole coil
        q = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        k.tube(curve([q * 0.45 + Vector((0, 0, 0.03)), q * 1.28 + Vector((0, 0, 0.12)), q * 1.36 + Vector((0, 0, 0.5)), q * 1.14 + Vector((0, 0, 1.2)), q * 0.86 + Vector((0, 0, 1.62)), q * 0.42 + Vector((0, 0, 1.6))], 4), 0.055, "twine", 6)
    bow(k, (0.21, -1.36, 0.82), 0.33, "twine")


def gorilla_banana(k, rng):
    """A fat bunch of golden bananas on a big leaf."""
    side = [(1.05 - 1.35 * math.cos(math.pi * i / 12), 0.66 * math.sin(math.pi * i / 12) ** 1.25 * (1 - 0.25 * i / 12)) for i in range(13)]
    side[0], side[-1] = (-0.35, 0.0), (2.5, 0.0)
    M = Matrix.Translation((-1.25, -0.2, 0.06)) @ Matrix.Rotation(math.radians(-10), 4, "Z")
    edge = side + [(u, -v) for u, v in reversed(side[1:-1])]
    wave = lambda u, v, f: Vector((u * 1.18, v * 1.7 * f, 0.32 * abs(v * f) + 0.05 * math.sin(u * 9) * abs(v) * f + 0.12 * (u - 1) ** 2))
    k.loft([[M @ (wave(u, v, 1) + Vector((0, 0, z))) for u, v in edge] for z in (0, 0.05)], "leaf")
    k.tube([M @ Vector((u * 1.18, 0, 0.07 + 0.12 * (u - 1) ** 2)) for u in (-0.55, 0.3, 1.0, 1.6, 2.4)], [0.07, 0.06, 0.055, 0.045, 0.02], "leaf_l", 6)
    top = Vector((0.05, 0.28, 2.3))
    for a, out, low, r in ((-158, 0.95, 0.72, 0.2), (-125, 1.1, 0.42, 0.24), (-92, 1.14, 0.34, 0.25), (-58, 1.1, 0.42, 0.24), (-24, 0.95, 0.72, 0.2), (-108, 0.78, 0.98, 0.2), (-72, 0.78, 0.98, 0.2)):
        q = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)) * 0.8, 0))
        tip = q * (out * 0.72) + Vector((0, 0.1, low - 0.06))
        pts = curve([top, top + q * 0.2 + Vector((0, 0, -0.2)), top + q * out * 0.75 + Vector((0, 0, -0.62)), q * out + Vector((0.02, 0.12, (low + top.z) * 0.45)), tip], 4)
        n = len(pts) - 1
        width = [r * (0.42 if i < 3 else min(1.0, 0.5 + 0.16 * (i - 2))) * (1 if i < n - 3 else (0.92, 0.72, 0.42)[i - n + 3 - 1] if i > n - 3 else 1) for i in range(n + 1)]
        k.tube(pts[:4], width[:4], "banana_g", 7)
        k.tube(pts[3:n], width[3:n], "banana", 7)
        k.tube([pts[n - 1], pts[n], pts[n] + (pts[n] - pts[n - 1]).normalized() * 0.07], [width[n - 1], 0.085, 0.06], "banana_e", 7)
    k.tube([top + Vector((0, 0, -0.14)), top + Vector((0, 0.02, 0.12)), top + Vector((0.03, 0.08, 0.42))], [0.2, 0.17, 0.12], "banana_g", 8)
    k.tube([top + Vector((0.03, 0.08, 0.41)), top + Vector((0.035, 0.09, 0.48))], [0.13, 0.12], "banana_e", 8)


def jaguar_whisker(k, rng):
    """Long white whiskers fanned out of a spotted golden cuff, with a teal bow."""
    for i in range(13):
        s = (i - 6) / 6
        y = 0.12 * (-1) ** i
        L = 2.05 - 0.35 * s * s + 0.12 * (-1) ** i
        pts = curve([(s * 0.2, y * 0.6, 0.85), (s * 0.42, y, 1.2), (s * 0.95, y, 0.75 + L * 0.62), (s * 1.55, y - 0.05, 0.75 + L * 0.93 - 0.3 * abs(s))], 4)
        n = len(pts) - 1
        k.tube(pts, [0.1 * (1 - 0.84 * j / n) for j in range(n + 1)], "whisker", 6)
    k.lathe([(0.3, 0.0), (0.56, 0.03), (0.62, 0.2), (0.5, 0.5), (0.56, 0.82), (0.66, 1.08), (0.6, 1.18), (0.3, 1.1)], 22, "jag", closed=True)
    at = lambda z: 0.62 - 0.12 * smooth(z) if z < 0.5 else 0.5 + 0.16 * (z - 0.5) / 0.58
    smooth = lambda z: min(max((z - 0.2) / 0.3, 0), 1)
    for j, z in enumerate((0.2, 0.88)):
        for i in range(7):  # rosettes: broken rings of dark fur
            a = TAU * (i + 0.5 * j) / 7 - math.pi / 2
            for b in range(3):
                t = TAU * b / 3 + i
                q = [(a + (math.cos(u) * 0.065 + math.cos(t) * 0.1) / 0.6, z + math.sin(u) * 0.065 + math.sin(t) * 0.1) for u in [TAU * m / 8 for m in range(8)]]
                k.loft([[(math.cos(g) * (at(h) + r), math.sin(g) * (at(h) + r), h) for g, h in q] for r in (-0.05, 0.03)], "jag_d")
    k.lathe([(0.42, 0.44), (0.545, 0.46), (0.545, 0.6), (0.42, 0.62)], 20, "teal", closed=True)
    bow(k, (0, -0.6, 0.53), 0.36, "teal")


def tiger_fur(k, rng):
    """A plump pompom of tiger fur: orange with black stripes and a white patch."""
    c, R = Vector((0, 0, 1.12)), 0.72
    ball(k, R * 1.02, c, "tig_d", 14, 8)
    tilt = Matrix.Rotation(math.radians(-16), 3, "Y") @ Matrix.Rotation(math.radians(12), 3, "X")
    rows = ("tig", "tig", "tig_d", "tig", "tig", "tig_d", "tig", "tig_d", "tig_w", "tig_w")
    for j, key in enumerate(rows):  # rows of tufts lying over each other like shingles, so the stripes stay whole
        th = math.pi * (j + 0.35) / len(rows)
        n = max(4, round(17 * math.sin(th)))
        for i in range(n):
            a = TAU * (i + 0.5 * (j % 2)) / n + rng.uniform(-0.08, 0.08)
            d = tilt @ Vector((math.cos(a) * math.sin(th), math.sin(a) * math.sin(th), math.cos(th)))
            down = tilt @ Vector((math.cos(a) * math.cos(th), math.sin(a) * math.cos(th), -math.sin(th)))
            base, tip = c + d * R * 0.75, c + d * (R + 0.26) + down * rng.uniform(0.26, 0.34)
            tip.z = max(tip.z, 0.02)
            k.tube(curve([base, c + d * (R + 0.16) + down * 0.05, tip], 2), [0.15, 0.22, 0.22, 0.14, 0.015], key, 4)
    loop = [(-0.03, 0, 2.02), (-0.24, 0, 2.38), (0, 0, 2.66), (0.24, 0, 2.38), (0.03, 0, 2.02)]
    k.tube(curve(loop, 5), 0.055, "twine", 6)
    bow(k, (0, -0.2, 2.2), 0.36, "redfoil")


I.MODELS = {
    "Good_KomodoScale": komodo_scale, "Good_SnakeSkin": snake_skin, "Good_GorillaBanana": gorilla_banana,
    "Good_JaguarWhisker": jaguar_whisker, "Good_TigerFur": tiger_fur,
}


def crop_preview():
    """animal_items.preview draws three rows of five; ours fill the first."""
    im = bpy.data.images.load(I.PREVIEW)
    w, h = im.size
    row = h // 3
    px = [0.0] * (w * h * 4)
    im.pixels.foreach_get(px)
    out = bpy.data.images.new("row", w, row, alpha=False)
    out.pixels.foreach_set(px[(h - row) * w * 4:])
    out.filepath_raw, out.file_format = I.PREVIEW, "PNG"
    out.save()


def main():
    if "--no-export" not in sys.argv:
        I.export()
        glb_names.name_single_mesh(I.OUT)  # names the scene after this file
        I.check()
    if "--no-preview" not in sys.argv:
        I.preview()
        crop_preview()


if __name__ == "__main__":
    main()
