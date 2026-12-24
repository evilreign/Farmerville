"""What the Zone 5 (Lost Lagoon) animals give, in one pack of their own.

Run (Blender 5.x as a Python module):
    python assets/blender/lagoon_items.py              # bake, export, check, preview
    python assets/blender/lagoon_items.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_LagoonGoods.glb and its texture assets/textures/lagoon_items.png. The shapes,
the pack and the preview are those of animal_items.py; only the models are here.
"""
import math
import os

import animal_items as A  # loads bpy, which mathutils needs
from mathutils import Matrix, Vector
from animal_items import B, TAU, ball, bulge, curve, feather, ring, sol

NAME = "FarmPack_LagoonGoods"
A.OUT = os.path.join(A.OUT_DIR, NAME + ".glb")
A.TEXTURE = "lagoon_items_draft" if A.DRAFT else "lagoon_items"
A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else A.SA.PREV, "lagoon_items.png")

PAINTS = {
    "flam": sol((244, 128, 150), (255, 176, 186), 3),
    "flam_d": sol((222, 74, 110), (246, 112, 138), 3),
    "flam_l": sol((255, 206, 206), (255, 232, 226), 3),
    "husk": sol((104, 66, 40), (150, 100, 62), 6),
    "husk_d": sol((74, 46, 30), (104, 68, 44), 6),
    "coco": sol((244, 238, 224), (255, 253, 246)),
    "cocowater": sol((206, 230, 226), (232, 246, 240)),
    "leaf": sol((58, 138, 62), (104, 186, 84), 3),
    "leaf_d": sol((36, 98, 52), (62, 134, 66), 3),
    "scute": sol((132, 98, 52), (172, 132, 74), 3),
    "scute_l": sol((206, 164, 92), (240, 204, 128), 3),
    "scute_d": sol((70, 50, 34), (100, 74, 46), 3),
    "ivory": sol((232, 214, 176), (255, 248, 226), 2),
    "root": sol((150, 108, 66), (196, 152, 100), 4),
    "bead": sol((32, 150, 150), (72, 200, 188)),
    "clay": sol((188, 98, 58), (226, 136, 86), 3),
    "clay_d": sol((140, 66, 42), (174, 90, 58), 3),
    "mud": sol((92, 66, 58), (134, 100, 84), 2.5),
    "mud_l": sol((140, 106, 92), (176, 140, 120), 2.5),
    "petal": sol((250, 156, 190), (255, 214, 226), 2),
    "petal_l": sol((255, 226, 232), (255, 246, 246), 2),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def flamingo_feather(k, rng):
    """Slim, bright pink and swept like a flamingo's neck, with a pale downy foot."""
    def colour(t, out):
        if t < 0.3:
            return "flam_l"
        return "flam_d" if out or t > 0.86 else "flam"
    feather(k, rng, [(0.42, 0, 0), (0.0, 0, 0.55), (-0.26, 0, 1.3), (0.02, 0, 2.1), (0.62, 0, 2.55)],
            lambda t: 0.1 + 0.46 * bulge(t, 0.42, 0.7), colour, 32, sweep=0.8, lay=1.6)


def coconut(k, rng):
    """One whole and hairy, one cracked open, on a palm leaf."""
    at = Vector((-0.42, 0.28, 0.98))
    for v in ball(k, 0.92, (0, 0, 0), "husk", 22, 14, 1.06):
        v.co = at + v.co * (1 + 0.03 * math.sin(9 * math.atan2(v.co.y, v.co.x)))
    face = Vector((-0.12, -0.9, 0.42)).normalized()  # the three dark eyes
    turn = face.to_track_quat("Z", "Y")
    for i in range(3):
        a = TAU * i / 3 + math.pi / 2
        d = (face + turn @ Vector((math.cos(a), math.sin(a), 0)) * 0.27).normalized()
        ball(k, 0.125, at + d * 0.9, "husk_d", 10, 6)
    for i in range(60):  # hairs of the husk
        z = rng.uniform(-0.85, 0.95)
        a, q = rng.uniform(0, TAU), math.sqrt(1 - z * z)
        d = Vector((math.cos(a) * q, math.sin(a) * q, z * 1.06))
        if d.dot(face) > 0.8 or d.dot(Vector((0.68, -0.6, -0.2)).normalized()) > 0.55:  # not over the eyes or the open half
            continue
        s = (Vector((0, 0, 1)) - d * d.z).normalized()
        base = at + d * 0.9
        k.tube([base, base + s * 0.16 + d * 0.06, base + s * 0.34 + d * 0.07], [0.04, 0.03, 0.008], "husk_d" if i % 3 else "root", 4)
    look = Vector((0.2, -0.62, 0.76)).normalized()  # the open half
    M = Matrix.Translation((0.62, -0.6, 0.6)) @ look.to_track_quat("Z", "Y").to_matrix().to_4x4()
    r = 0.8
    outer = [(math.sin(t) * r, -math.cos(t) * r * 0.86) for t in [math.pi / 2 * i / 8 for i in range(9)]]
    outer[0] = (0, outer[0][1])
    k.lathe(outer + [(r * 0.93, 0.03)], 24, "husk", M=M, caps=False)
    k.lathe([(r * 0.95, 0.0), (r * 0.93, 0.05), (r * 0.74, 0.03), (r * 0.7, -0.1), (r * 0.6, -0.24)], 24, "coco", M=M, caps=False)
    k.lathe([(0, -0.17), (r * 0.72, -0.17)], 24, "cocowater", M=M, caps=False)
    # the leaf underneath: one rib with leaflets
    rib = curve([(-1.35, -0.62, 0.08), (-0.5, -0.86, 0.1), (0.4, -0.3, 0.07), (1.35, 0.5, 0.1)], 6)
    k.tube(rib, 0.045, "leaf_d", 5)
    for i, p in enumerate(rib[:-1]):
        d = (rib[i + 1] - p).normalized()
        out = Vector((-d.y, d.x, 0))
        long = 0.62 * math.sin(math.pi * (0.14 + 0.8 * i / len(rib)))
        for s in (-1, 1):
            tip = p + out * s * long + d * long * 0.7 + Vector((0, 0, -0.03))
            mid = p + out * s * long * 0.5 + d * long * 0.3 + Vector((0, 0, 0.05))
            k.loft([[p + d * 0.07 + Vector((0, 0, z)), mid + d * 0.1 + Vector((0, 0, z)), tip + Vector((0, 0, z)), mid - d * 0.1 + Vector((0, 0, z)), p - d * 0.07 + Vector((0, 0, z))]
                    for z in (-0.02, 0.02)], "leaf" if (i + (s > 0)) % 3 else "leaf_d")


def tortoise_scute(k, rng):
    """One shed plate of the shell, ringed for every year, propped on a pebble."""
    M = Matrix.Translation((0, 0.1, 1.12)) @ Matrix.Rotation(math.radians(76), 4, "X")

    def six(r, z):
        pts = []
        for i in range(6):  # six soft corners
            a, b = TAU * (i + 0.5) / 6, TAU * (i + 1.5) / 6
            p, q = Vector((math.cos(a) * 1.06, math.sin(a), 0)), Vector((math.cos(b) * 1.06, math.sin(b), 0))
            pts += [p.lerp(q, f) * (0.965 if f in (0.0,) else 1) for f in (0.0, 0.12, 0.5, 0.88)]
        return [M @ (p * r + Vector((0, 0, z))) for p in pts]

    k.loft([six(1.2, -0.08), six(1.26, 0.02), six(1.2, 0.1)], "scute_d")
    steps = [(1.2, 0.1, "scute"), (1.04, 0.2, "scute_l"), (0.88, 0.3, "scute"), (0.72, 0.385, "scute_l"), (0.55, 0.46, "scute"), (0.38, 0.52, "scute_l")]
    for i, (r, z, key) in enumerate(steps):
        k.loft([six(r, z - 0.08), six(r * 0.985, z + 0.035), six(r * 0.93, z + 0.07)], key)
        k.loft([six(r * 0.95, z - 0.02), six(r * 0.865, z + 0.078)], "scute_d")
    k.loft([six(0.25, 0.5), six(0.22, 0.63), six(0.12, 0.66)], "scute_d")
    for x, y, r in ((0.0, 0.55, 0.42), (0.78, -0.3, 0.2), (-0.86, -0.24, 0.15)):
        ball(k, r, (x, y, r * 0.7), "tin", 9, 6, 0.8)
    for x, s in ((-0.55, -1), (0.42, 1)):  # a little grass
        for j in range(4):
            b = Vector((x + j * 0.07, -0.42, 0))
            k.tube([b, b + Vector((s * 0.05 * j, -0.05, 0.25)), b + Vector((s * 0.13 * (j + 0.5), -0.12, 0.42 + 0.05 * (j % 2)))], [0.05, 0.04, 0.008], "leaf", 4)


def crocodile_tooth(k, rng):
    """A big curved tooth on a cord, with beads."""
    spine = curve([(0.12, 0, 1.72), (0.16, 0, 1.2), (0.06, 0, 0.62), (-0.34, 0, 0.0)], 5)
    n = len(spine) - 1
    k.tube(spine, [0.42 * (1 - (i / n) ** 1.7) + 0.012 for i in range(n + 1)], "ivory", 14)
    k.lathe([(0.0, 1.9), (0.3, 1.88), (0.47, 1.78), (0.5, 1.6), (0.46, 1.42), (0.4, 1.4)], 16, "root", at=(0.12, 0, 0))
    for z in (1.46, 1.57, 1.68):
        k.tube(ring(0.485, (0.12, 0, z), 18), 0.062, "leather", 6, closed=True)
    # the cord goes up and round; its two sides carry the beads
    cord = curve([(0.12, -0.02, 1.86), (-0.42, 0.0, 2.14), (-0.82, 0, 2.62), (-0.5, 0, 3.08), (0.12, 0, 3.2), (0.74, 0, 3.08), (1.06, 0, 2.62), (0.66, 0, 2.14), (0.12, -0.02, 1.86)], 5)
    k.tube(cord, 0.05, "leather", 6)
    for i, key, r in ((4, "bead", 0.17), (6, "redfoil", 0.13), (8, "bead", 0.12), (36, "bead", 0.17), (34, "redfoil", 0.13), (32, "bead", 0.12)):
        ball(k, r, cord[i], key, 12, 8, 0.9)
    ball(k, 0.13, (0.12, -0.03, 1.94), "goldy", 10, 7)


def hippo_mud(k, rng):
    """Lagoon mud in a clay pot, heaped over the rim, with a water lily on top."""
    k.lathe([(0, 0), (0.62, 0), (0.7, 0.08), (0.96, 0.62), (0.98, 0.95), (0.86, 1.24), (0.8, 1.3)], 26, "clay", caps=False)
    k.lathe([(0.78, 1.22), (0.98, 1.24), (1.0, 1.4), (0.94, 1.46), (0.78, 1.44)], 26, "clay_d", closed=True)
    for i in range(16):  # a painted band
        a, b = TAU * i / 16, TAU * (i + 0.5) / 16
        k.tube([(math.cos(a) * 0.985, math.sin(a) * 0.985, 0.72), (math.cos(b) * 0.99, math.sin(b) * 0.99, 0.9), (math.cos(a + TAU / 16) * 0.985, math.sin(a + TAU / 16) * 0.985, 0.72)], 0.04, "ivory", 5)
    k.lathe([(0, 1.35), (0.84, 1.4), (0.88, 1.5), (0.74, 1.68), (0.62, 1.7), (0.56, 1.84), (0.36, 1.9), (0, 1.93)], 22, "mud")
    k.tube([(math.cos(a) * (0.8 - 0.045 * i), math.sin(a) * (0.8 - 0.045 * i), 1.52 + 0.034 * i) for i, a in enumerate([j * 0.62 for j in range(14)])],
           [0.05 + 0.05 * math.sin(math.pi * i / 13) for i in range(14)], "mud_l", 6)
    for a, L, r in ((-118, 0.8, 0.15), (-58, 0.5, 0.13), (-22, 0.75, 0.14), (60, 0.6, 0.14), (150, 0.7, 0.15)):  # it runs over
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = curve([(c * 0.62, s * 0.62, 1.56), (c * 0.98, s * 0.98, 1.5), (c * 1.04, s * 1.04, 1.3), (c * 1.02, s * 1.02, 1.5 - L)], 4)
        n = len(pts) - 1
        k.tube(pts, [r * (0.95 - 0.25 * math.sin(math.pi * i / n)) for i in range(n + 1)], "mud", 8)
        ball(k, r * 1.15, pts[-1], "mud", 9, 7)
    at = Vector((0.0, -0.12, 1.92))
    for i in range(3):  # the leaf pad in three lobes
        a = TAU * i / 3 + 0.5
        ball(k, 0.36, at + Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, -0.03)), "leaf" if i else "leaf_d", 12, 6, 0.16)
    for row, (count, long, up, key) in enumerate(((9, 0.56, 0.34, "petal"), (7, 0.42, 0.5, "petal_l"), (5, 0.26, 0.5, "petal"))):
        for i in range(count):
            a = TAU * (i + row * 0.5) / count
            d, w = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)) * long * 0.27
            base, mid, tip = at + d * 0.05, at + d * long * 0.68 + Vector((0, 0, up * 0.42)), at + d * long + Vector((0, 0, up))
            up_v = Vector((0, 0, 0.022))
            k.loft([[c - w * f - up_v, c + w * f - up_v, c + w * f + up_v, c - w * f + up_v] for c, f in ((base, 0.4), (mid, 1.0), (tip, 0.08))], key)
    ball(k, 0.1, at + Vector((0, 0, 0.16)), "goldy", 10, 6)


A.MODELS = {
    "Good_FlamingoFeather": flamingo_feather, "Good_Coconut": coconut, "Good_TortoiseScute": tortoise_scute,
    "Good_CrocodileTooth": crocodile_tooth, "Good_LagoonMud": hippo_mud,
}

if __name__ == "__main__":
    A.main()
    if "--no-preview" not in A.sys.argv:  # the shared preview has room for three rows; these fill one
        from PIL import Image
        with Image.open(A.PREVIEW) as im:
            im.crop((0, 0, im.width, im.height // 3)).save(A.PREVIEW)
