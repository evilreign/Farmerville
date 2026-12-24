"""What the Zone 4 (Palm Thicket) animals give: one item for each species, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/zone4_items.py              # bake, export, check, preview
    python assets/blender/zone4_items.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_Zone4Goods.glb and its texture assets/textures/zone4_items.png. Shapes, bake, pack
rules and preview are those of animal_items.py; the model names are the `asset` of each item in
src/shared/Config/Goods.luau.
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import animal_items as AI  # noqa: E402
from animal_items import B, TAU, ball, bow, bulge, curve, feather, lock, ring, sol  # noqa: E402

PAINTS = {
    "leaf": sol((58, 142, 62), (112, 194, 84), 2.5),
    "leaf_l": sol((150, 212, 96), (196, 236, 130), 2.5),
    "dew": sol((96, 190, 236), (170, 228, 252), 1.2),
    "dew_l": sol((226, 246, 255), (255, 255, 255)),
    "tou_k": sol((36, 34, 44), (66, 64, 84), 3),
    "tou_y": sol((250, 186, 40), (255, 224, 92), 3),
    "tou_r": sol((206, 44, 44), (242, 92, 66), 3),
    "oil": sol((86, 166, 104), (140, 208, 134), 1.5),
    "euc": sol((96, 146, 128), (150, 192, 168), 2.5),
    "euc_d": sol((66, 110, 98), (104, 150, 130), 2.5),
    "stem": sol((150, 92, 62), (190, 128, 86), 3),
    "moss": sol((84, 140, 48), (142, 192, 74), 4),
    "moss_l": sol((156, 204, 84), (204, 236, 122), 4),
    "moss_d": sol((58, 100, 44), (92, 142, 58), 4),
    "clay": sol((184, 96, 62), (222, 136, 92), 2),
    "clay_d": sol((150, 74, 50), (184, 100, 68), 2),
    "cap_r": sol((206, 58, 48), (240, 100, 76)),
    "stalk": sol((238, 224, 196), (255, 246, 226)),
    "ring_k": sol((36, 34, 40), (70, 66, 78), 3),
    "ring_w": sol((228, 226, 224), (255, 254, 250), 3),
    "orange": sol((230, 120, 36), (255, 168, 72)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def export():
    """Packs the items as animal_items.py does, and names the scene after this file: Studio may name the import by it."""
    AI_export()
    d = open(AI.OUT, "rb").read()
    size, kind = struct.unpack_from("<II", d, 12)
    js = json.loads(d[20:20 + size])
    js["scenes"][0]["name"] = os.path.splitext(os.path.basename(AI.OUT))[0]
    head = json.dumps(js, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    rest = d[20 + size:]
    with open(AI.OUT, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(head) + len(rest)) + struct.pack("<II", len(head), kind) + head + rest)


def preview():
    """The same sheet as animal_items.py makes, cut down to the one row that is used."""
    AI_preview()
    from PIL import Image
    sheet = Image.open(AI.PREVIEW)
    sheet.crop((0, 0, sheet.width, sheet.height // 3)).save(AI.PREVIEW)


def leaf(k, base, along, up, length, width, key, rib, cup=0.25, droop=0.3, thick=0.05):
    """A pointed leaf from `base`: `cup` lifts its edges, `droop` bends its tip down (parts of the length)."""
    along, up = Vector(along).normalized(), Vector(up).normalized()
    side = along.cross(up).normalized()
    n = 9
    rows, spine = [], []
    for i in range(n + 1):
        t = i / n
        w = max(0.012, width * math.sin(math.pi * min(1, t ** 0.75)) ** 0.8)
        c = Vector(base) + along * length * t - up * length * droop * t * t
        spine.append(c + up * thick * 0.6)
        rows.append([(c + side * w * f + up * (w * cup * abs(f) ** 1.6)) for f in (-1, -0.55, 0, 0.55, 1)])
    top = lambda r: [p + up * thick / 2 for p in r]
    low = lambda r: [p - up * thick / 2 for p in reversed(r)]
    k.loft([top(r) + low(r) for r in rows], key)
    k.tube(spine, [0.05 * (1 - 0.8 * i / n) for i in range(n + 1)], rib, 5)


def tree_frog(k, rng):
    """One perfect drop of dew, held up by a ring of leaves."""
    for i in range(6):
        a = TAU * i / 6 - math.pi / 2 + 0.26
        out = Vector((math.cos(a), math.sin(a), 0))
        leaf(k, out * 0.12 + Vector((0, 0, 0.12)), out + Vector((0, 0, 0.5)), Vector((0, 0, 1)) - out * 0.4, 1.5, 0.52,
             "leaf" if i % 2 else "leaf_l", "leaf_l" if i % 2 else "leaf", droop=0.3)
    k.lathe([(0, 0), (0.42, 0), (0.46, 0.1), (0.3, 0.3), (0, 0.34)], 16, "leaf")
    # The drop, with the light on it.
    prof = [(0, 0.24), (0.42, 0.32), (0.72, 0.6), (0.8, 0.95), (0.7, 1.32), (0.48, 1.68), (0.26, 2.05), (0.1, 2.38), (0, 2.55)]
    k.lathe(prof, 26, "dew")
    for x, z, r, s in ((-0.34, 1.18, 0.19, 1.5), (-0.4, 0.78, 0.09, 1.0)):
        at = -math.sqrt(max(0.0, (0.79 if z < 1 else 0.74) ** 2 - x * x))
        ball(k, r, None, "dew_l", 12, 8, M=Matrix.Translation((x, at + 0.03, z)) @ Matrix.Diagonal((0.8, 0.35, s, 1)))
    for a, h, r in ((-60, 0.68, 0.12), (-128, 0.66, 0.09), (20, 0.68, 0.1)):  # small ones on the leaves
        ball(k, r, (math.cos(math.radians(a)) * 1.02, math.sin(math.radians(a)) * 1.02, h), "dew", 10, 7)


def toucan(k, rng):
    """Glossy black, with the bill's yellow and red at the end."""
    def colour(t, out):
        if t + out * 0.04 > 0.8:
            return "tou_r"
        return "tou_y" if t + out * 0.04 > 0.56 else "tou_k"
    feather(k, rng, [(0.4, 0, 0), (0.24, 0, 0.8), (-0.02, 0, 1.8), (-0.42, 0, 2.7)], lambda t: 0.08 + 0.62 * bulge(t, 0.6, 0.6), colour, 32, sweep=0.62, lay=1.6)


def koala(k, rng):
    """Eucalyptus oil in a round flask, with a sprig tied to its neck."""
    k.lathe([(0, 0), (0.5, 0), (0.78, 0.18), (0.92, 0.55), (0.92, 0.8), (0.76, 1.18), (0.42, 1.46), (0.3, 1.66), (0.3, 2.0)], 24, "oil", caps=False)
    k.lathe([(0.45, 0.0), (0.62, 0.03), (0.66, 0.13), (0.5, 0.14)], 24, "glass", closed=True)
    k.lathe([(0.28, 1.9), (0.4, 1.92), (0.42, 2.02), (0.4, 2.12), (0.28, 2.14)], 20, "glass", closed=True)
    k.lathe([(0.2, 2.0), (0.27, 2.06), (0.31, 2.42), (0.27, 2.48), (0, 2.5)], 14, "cork")
    k.tube(ring(0.36, (0, 0, 1.6), 18), 0.05, "twine", 6, closed=True)
    # A pale label with one leaf on it.
    k.lathe([(0.88, 0.36), (0.945, 0.38), (0.96, 0.67), (0.945, 0.94), (0.86, 0.98)], 26, "label", closed=True)
    leaf(k, (-0.22, -0.96, 0.47), (0.62, 0, 0.6), (0, -1, 0), 0.58, 0.15, "euc", "euc_d", cup=0.0, droop=-0.0, thick=0.05)
    # The sprig.
    stem = curve([(0.1, -0.42, 1.62), (0.42, -0.62, 1.5), (0.8, -0.7, 1.2), (1.08, -0.66, 0.74)], 4)
    k.tube(stem, 0.045, "stem", 6)
    for i, (j, s) in enumerate(((2, 1), (4, -1), (6, 1), (8, -1), (10, 1), (12, 0))):
        p = stem[j]
        d = (stem[min(j + 1, 12)] - stem[j - 1]).normalized()
        out = Vector((d.z, 0, -d.x)) * -s
        leaf(k, p, d * 0.7 + out * 0.9 + Vector((0, -0.25, 0)), Vector((0, -1, 0.25)), 0.72, 0.15, "euc" if i % 2 else "euc_d", "leaf_l", cup=0.1, droop=0.2)


def sloth(k, rng):
    """The moss that grows in its fur, potted, with two toadstools."""
    k.lathe([(0, 0), (0.62, 0), (0.86, 0.95), (0.98, 0.95), (1.02, 1.02), (1.02, 1.26), (0.98, 1.32), (0.84, 1.32), (0.8, 1.1), (0, 1.1)], 24, "clay")
    k.lathe([(0.7, 0.46), (0.765, 0.48), (0.81, 0.64), (0.75, 0.66)], 24, "clay_d", closed=True)
    g = math.pi * (3 - math.sqrt(5))
    count = 46
    for i in range(count):  # a cushion of round tufts
        q = math.sqrt((i + 0.5) / count)
        a = i * g
        at = (math.cos(a) * q * 0.9, math.sin(a) * q * 0.9, 1.3 + 0.62 * (1 - q * q) + rng.uniform(-0.04, 0.05))
        ball(k, rng.uniform(0.2, 0.28), at, ["moss", "moss_l", "moss", "moss_d"][i % 4], 9, 6)
    ball(k, 0.85, (0, 0, 1.18), "moss_d", 16, 8, 0.75)
    for a, L in ((-112, 0.75), (-84, 0.42), (-58, 0.95), (-20, 0.55), (-150, 0.5), (100, 0.6), (170, 0.8)):  # and it hangs over the rim
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for i in range(int(L / 0.17) + 1):
            z = 1.34 - i * 0.17
            ball(k, 0.17 - 0.012 * i, (c * (1.03 - 0.05 * i) + rng.uniform(-0.03, 0.03), s * (1.03 - 0.05 * i), z), "moss_l" if i % 2 else "moss", 8, 6)
    for x, y, h, r, tilt in ((-0.28, -0.28, 0.75, 0.36, -10), (0.34, -0.42, 0.45, 0.25, 14)):
        M = Matrix.Translation((x, y, 1.72 if h > 0.5 else 1.6)) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Rotation(math.radians(6), 4, "X")
        k.lathe([(0, 0), (r * 0.36, 0), (r * 0.27, h * 0.5), (r * 0.3, h), (0, h)], 10, "stalk", M=M)
        k.lathe([(0, h * 0.92), (r * 0.9, h * 0.9), (r, h), (r * 0.86, h + r * 0.42), (r * 0.5, h + r * 0.72), (0, h + r * 0.82)], 18, "cap_r", M=M)
        for a, f in ((-90, 0.62), (-30, 0.7), (-150, 0.72), (90, 0.6), (0, 0.0)):
            p = Vector((math.cos(math.radians(a)) * r * f, math.sin(math.radians(a)) * r * f, h + r * (0.8 - 0.62 * f * f)))
            ball(k, r * 0.17, None, "stalk", 8, 6, M=M @ Matrix.Translation(p) @ Matrix.Diagonal((1, 1, 0.6, 1)))


def lemur(k, rng):
    """Hair from the tail, ringed black and white, with an orange ribbon."""
    spine = curve([(0, 0, 0.5), (-0.16, 0, 1.0), (-0.08, 0, 1.6), (0.3, 0, 2.15), (0.86, 0, 2.3), (1.2, 0, 2.02)], 5)
    n = len(spine) - 1

    def width(t):
        return 0.24 + 0.26 * math.sin(math.pi * min(1, t * 1.08)) ** 0.7 if t < 0.92 else 0.24
    rings = 9
    for i in range(rings):  # each ring is a skirt of locks over the next
        key = "ring_w" if i % 2 else "ring_k"
        t0, t1 = i / rings, min(1.0, (i + 1.45) / rings)
        a, b = spine[round(t0 * n)], spine[round(t1 * n)]
        d = (b - a).normalized()
        u = Vector((0, 1, 0))
        w = d.cross(u).normalized()
        m = 15
        for j in range(m):
            q = TAU * (j + 0.5 * (i % 2)) / m
            o = u * math.cos(q) + w * math.sin(q)
            tip = b + o * width(t1) * (0.35 if i == rings - 1 else 1.08) * rng.uniform(0.9, 1.1)
            lock(k, a + o * width(t0) * 0.6, tip, key, 0.13, o * 0.09, 6, 5)
    k.tube(spine, [width(i / n) * 0.7 for i in range(n)] + [0.05], "ring_k", 10)
    for i in range(12):  # the cut ends under the tie
        a = TAU * i / 12
        lock(k, (math.cos(a) * 0.13, math.sin(a) * 0.13, 0.62), (math.cos(a) * 0.32, math.sin(a) * 0.32, rng.uniform(0, 0.08)), "ring_k", 0.11, (0, 0, 0), 4)
    k.lathe([(0.2, 0.38), (0.31, 0.4), (0.33, 0.53), (0.31, 0.66), (0.2, 0.68)], 16, "orange", closed=True)
    bow(k, (0, -0.36, 0.53), 0.36, "orange")


AI_export, AI.export = AI.export, export
AI_preview, AI.preview = AI.preview, preview
AI.MODELS = {"Good_JungleDew": tree_frog, "Good_ToucanFeather": toucan, "Good_EucalyptusOil": koala, "Good_SlothMoss": sloth, "Good_LemurHair": lemur}
AI.OUT = os.path.join(AI.OUT_DIR, "FarmPack_Zone4Goods.glb")
AI.TEXTURE = "zone4_items_draft" if AI.DRAFT else "zone4_items"
AI.PREVIEW = os.path.join(AI.OUT_DIR if AI.DRAFT else AI.SA.PREV, "zone4_items.png")


if __name__ == "__main__":
    AI.main()
