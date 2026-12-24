"""What the Zone 7 animals give: one item for each species, in a file of their own.

    python assets/blender/zone7_items.py            # bake, export, check, preview
    python assets/blender/zone7_items.py --draft    # small quick bake into /tmp/goods_draft

Writes assets/Goods/FarmPack_Goods7.glb, assets/textures/animal_items_7.png and assets/previews/animal_items_7.png.
The shapes, the pack rules and the options are those of animal_items.py.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_items as AI  # noqa: E402
import buildings as B  # noqa: E402
from animal_items import TAU, ball, bulge, curve, feather, sol  # noqa: E402

PAINTS = {
    "scale": sol((62, 146, 74), (132, 206, 92), 2.4),
    "scale_b": sol((38, 128, 138), (96, 202, 190), 2.4),
    "scale_y": sol((208, 158, 48), (250, 218, 112), 2.4),
    "scale_rim": sol((226, 236, 170), (250, 252, 216)),
    "plate": sol((168, 112, 74), (214, 160, 110), 3),
    "plate_l": sol((214, 166, 116), (244, 208, 160), 3),
    "plate_d": sol((104, 68, 50), (136, 92, 68), 3),
    "plate_in": sol((240, 214, 180), (254, 238, 212)),
    "vulture": sol((64, 48, 46), (104, 78, 68), 3),
    "vulture_d": sol((38, 31, 34), (62, 50, 52), 3),
    "vulture_l": sol((226, 196, 156), (252, 232, 198), 3),
    "ivory": sol((244, 224, 180), (255, 250, 228), 2),
    "ivory_d": sol((206, 170, 118), (232, 202, 152), 3),
    "cord": sol((142, 76, 42), (186, 112, 62), 4),
    "bead_r": sol((206, 70, 52), (240, 118, 84)),
    "bead_b": sol((48, 134, 160), (98, 190, 202)),
    "marula": sol((238, 186, 60), (255, 228, 112), 2),
    "marula_g": sol((168, 188, 70), (222, 222, 104), 2),
    "marula_in": sol((255, 246, 216), (255, 253, 238)),
    "stone": sol((156, 104, 64), (196, 142, 92), 4),
    "bowl": sol((146, 88, 52), (190, 126, 78), 3),
    "bowl_in": sol((196, 140, 88), (228, 180, 122), 3),
    "leaf": sol((78, 148, 62), (134, 196, 82), 2),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def scale_shape(k, M, h, w, key):
    """One domed scale, round at the top and pointed at the foot, with a pale rim."""
    def outline(f):
        pts = []
        for i in range(28):
            a = TAU * i / 28
            x, z = math.sin(a), -math.cos(a)
            pinch = 1 - 0.42 * max(0.0, -z) ** 1.6
            pts.append((x * w * pinch * f, (z + 1) * h / 2 * f + h * 0.55 * (1 - f)))
        return pts
    layers = [(1.0, 0.0, "scale_rim"), (1.0, -0.1, "scale_rim"), (0.9, -0.17, key), (0.62, -0.27, key), (0.3, -0.32, key), (0.04, -0.33, key)]
    rings = [[M @ Vector((x, y, z)) for x, z in outline(f)] for f, y, _ in layers]
    k.loft(rings[:3], "scale_rim")
    k.loft(rings[2:], key)
    k.tube([M @ Vector((0, -0.2 - 0.13 * math.sin(math.pi * t), h * (0.2 + 0.68 * t))) for t in [i / 8 for i in range(9)]], [0.02 + 0.05 * math.sin(math.pi * i / 8) for i in range(9)], key, 6)


def iguana_scales(k, rng):
    """A fan of three big shed scales."""
    for x, y, tilt, h, key in ((-0.52, 0.16, 27, 1.95, "scale_b"), (0.52, 0.12, -27, 1.95, "scale_y"), (0.0, -0.16, 0, 2.3, "scale")):
        M = Matrix.Translation((x * 0.6, y, 0.05)) @ Matrix.Rotation(math.radians(-tilt), 4, "Y")
        scale_shape(k, M, h, 0.72, key)


def armadillo_plate(k, rng):
    """A curved piece of shell: bands across it, small round plates at both ends."""
    def at(u, v, r):
        """u across (-1..1), v up (0..1), r out from the shell's curve."""
        a = u * 1.12
        R = 1.12 + r - 0.22 * (2 * v - 1) ** 2
        return Vector((math.sin(a) * R, -math.cos(a) * R + 0.7, 0.05 + v * 2.25))
    bands = 9
    for b in range(bands):
        v0, v1 = b / bands, (b + 1) / bands
        end = b in (0, 1, bands - 2, bands - 1)
        w = 1 - 0.32 * abs(2 * (b + 0.5) / bands - 1) ** 2.2
        n = 16
        prof = [(v0 + 0.004, 0.0), (v0 + 0.02, 0.1), ((v0 + v1) / 2, 0.15), (v1 - 0.012, 0.1), (v1, 0.0), (v1, -0.08), (v0, -0.08)]
        k.loft([[at(w * (2 * i / n - 1), v, r) for v, r in prof] for i in range(n + 1)], "plate" if b % 2 else "plate_l")
        m = 7 if end else 9
        for i in range(m):
            u = w * 0.9 * (2 * (i + 0.5) / m - 1)
            p, q = at(u, (v0 + v1) / 2, 0.13), at(u, (v0 + v1) / 2, 1.0)
            T = Matrix.Translation(p) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
            k.lathe([(0.1, -0.03), (0.095, 0.03), (0.055, 0.055), (0, 0.06)], 8, "plate_l" if b % 2 else "plate", M=T)
    n = 16
    k.loft([[at(0.7 * (2 * i / n - 1), v, r) for v, r in ((0.03, -0.075), (0.97, -0.075), (0.97, -0.11), (0.03, -0.11))] for i in range(n + 1)], "plate_in")


def vulture_feather(k, rng):
    """Long, broad and dark, with a pale foot and a pale tip."""
    def colour(t, out):
        if t < 0.3 or t + out * 0.04 > 0.93:
            return "vulture_l"
        return "vulture_d" if out or t > 0.7 else "vulture"
    feather(k, rng, [(0.42, 0, 0), (0.16, 0, 0.9), (-0.1, 0, 1.95), (-0.02, 0, 3.0)], lambda t: 0.1 + 0.58 * bulge(t, 0.56, 0.5), colour, 36, sweep=0.7, lay=1.6)


def warthog_tusk(k, rng):
    """A curled tusk on a cord with beads."""
    pts = curve([(-0.75, 0, 0.3), (0.1, 0, 0.22), (0.82, 0, 0.75), (0.92, 0, 1.55), (0.42, 0, 2.15)], 7)
    n = len(pts) - 1
    k.tube(pts, [0.34 * (1 - (i / n) ** 1.7) + 0.03 for i in range(n + 1)], "ivory", 14)
    d = (pts[0] - pts[1]).normalized()
    k.tube([pts[0] + d * 0.05, pts[1]], [0.33, 0.39], "ivory_d", 14)
    for i, r in ((2, 0.4), (3, 0.41), (4, 0.41)):  # the cord wound round its foot
        k.tube([pts[i] - (pts[i + 1] - pts[i]) * 0.32, pts[i] + (pts[i + 1] - pts[i]) * 0.32], r, "cord", 14)
    loop = curve([pts[3] + Vector((0, 0, 0.36)), (-1.0, 0.06, 1.15), (-1.02, 0.08, 1.95), (-0.45, 0.06, 2.4), (-0.08, 0.02, 1.75), (-0.24, -0.02, 1.0), pts[4] + Vector((0, 0, 0.36))], 5)
    k.tube(loop, 0.055, "cord", 6)
    for i, key in ((9, "bead_b"), (12, "bead_r"), (15, "bead_b"), (18, "bead_r")):
        ball(k, 0.17, loop[i], key, 12, 8)


def marula(k, rng):
    """A wooden bowl of golden marula fruit, one of them open."""
    k.lathe([(0, 0), (0.5, 0.0), (0.62, 0.1), (1.0, 0.42), (1.2, 0.86), (1.14, 0.92), (1.04, 0.86), (0.84, 0.5), (0, 0.36)], 28, "bowl")
    k.lathe([(1.06, 0.9), (0.86, 0.54), (0.0, 0.4)], 28, "bowl_in", caps=False)
    fruit = [(-0.5, 0.3, 0.86, 0.43, "marula"), (0.46, 0.34, 0.88, 0.44, "marula"), (0.0, 0.52, 0.94, 0.42, "marula_g"), (-0.62, -0.3, 0.88, 0.41, "marula_g"),
             (0.02, 0.06, 1.42, 0.47, "marula"), (0.62, -0.22, 0.9, 0.42, "marula")]
    for x, y, z, r, key in fruit:
        ball(k, r, (x, y, z), key, 18, 12, 0.94)
        M = Matrix.Translation((x, y, z + r * 0.92)) @ Matrix.Rotation(rng.uniform(-0.4, 0.4), 4, "X")
        k.lathe([(0.075, -0.03), (0.07, 0.03), (0, 0.04)], 8, "stone", M=M)
    # The open one leans on the front of the pile.
    face = Vector((0.05, -0.86, 0.5)).normalized()
    M = Matrix.Translation((-0.02, -0.5, 1.02)) @ face.to_track_quat("Z", "Y").to_matrix().to_4x4()
    r = 0.47
    k.lathe([(0, -r), (r * 0.5, -r * 0.87), (r * 0.87, -r * 0.5), (r, 0), (r * 0.98, 0.03), (r * 0.86, 0.045)], 22, "marula", M=M, caps=False)
    k.lathe([(r * 0.88, 0.04), (r * 0.6, 0.05), (0, 0.05)], 22, "marula_in", M=M)
    k.lathe([(0.23, 0.03), (0.21, 0.13), (0.12, 0.19), (0, 0.2)], 16, "stone", M=M)
    # Two leaves on the top one.
    for turn, L in ((25, 0.95), (155, 0.8)):
        M = Matrix.Translation((0.02, 0.06, 1.86)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Rotation(math.radians(-24), 4, "Y")
        side = [(0.0, 0.02), (0.18, 0.15), (0.42, 0.22), (0.68, 0.17), (0.88, 0.07), (1.0, 0.0)]
        outline = side + [(u, -v) for u, v in reversed(side[1:-1])]
        k.loft([[M @ Vector((u * L, v, abs(v) * 0.45 - 0.22 * u * u + z)) for u, v in outline] for z in (0, 0.05)], "leaf")
    k.tube([(0.02, 0.06, 1.8), (0.0, 0.08, 2.06)], [0.05, 0.04], "cord", 6)


AI.MODELS = {
    "Good_IguanaScales": iguana_scales, "Good_ArmadilloPlate": armadillo_plate, "Good_VultureFeather": vulture_feather,
    "Good_WarthogTusk": warthog_tusk, "Good_MarulaFruit": marula,
}
AI.TEXTURE = "animal_items_7_draft" if AI.DRAFT else "animal_items_7"
AI.OUT = os.path.join(AI.OUT_DIR, "FarmPack_Goods7.glb")
AI.PREVIEW = os.path.join(AI.OUT_DIR if AI.DRAFT else AI.SA.PREV, "animal_items_7.png")
AI.PACK = "FarmPack_Goods7"
AI.ROWS = 1

if __name__ == "__main__":
    AI.main()
