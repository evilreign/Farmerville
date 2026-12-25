"""The milk of the farm animals in zones 1 to 3, each in a container shaped like its animal, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_milk_farm.py              # bake, export, check, preview
    python assets/blender/animal_items_milk_farm.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsMilkFarm.glb and its texture assets/textures/animal_items_milk_farm.png. The
pack rules and the bake are those of animal_items.py, and the shapes are shared with animal_items_milk.py, which
holds the milk of zones 4 to 9.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (mathutils comes with it)
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_milk as K  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU = math.tau
sol, curve, ring, ball = A.sol, A.curve, A.ring, A.ball
smooth, on, patch, oval, blob, eye, run = K.smooth, K.on, K.patch, K.oval, K.blob, K.eye, K.run

PAINTS = {
    "pink": sol((240, 156, 158), (255, 190, 188), 1.8),
    "pink_d": sol((186, 96, 104), (208, 118, 124)),
    "goat_horn": sol((128, 106, 88), (170, 146, 122), 3),
    "amber": sol((236, 168, 52), (252, 200, 88)),
    "tan": sol((180, 118, 70), (212, 152, 98), 2),
    "cream": sol((238, 226, 204), (255, 246, 230), 2),
    "forelock": sol((44, 46, 66), (70, 74, 98), 3),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


def smile(k, half, y, z, deep, lift, key, r=0.028):
    """A mouth across a muzzle, `half` wide, on an oval `deep` from front to back."""
    k.tube([Vector((x * half, y - deep * math.sqrt(max(0, 1 - (x * 0.86) ** 2)), z + lift * x * x)) for x in [i / 5 for i in range(-5, 6)]], r, key, 6)


def cow_milk(k, rng):
    """The classic glass bottle as a dairy cow, with a collar and a bell."""
    prof = smooth([(0, 0), (0.7, 0), (0.8, 0.14), (0.82, 0.9), (0.76, 1.35), (0.5, 1.78), (0.35, 2.02), (0.33, 2.3)])
    k.lathe(prof, 28, "milk")
    k.lathe([(0.3, 2.2), (0.42, 2.22), (0.42, 2.38), (0.3, 2.4)], 24, "glass", closed=True)
    k.lathe([(0.4, 2.33), (0.46, 2.4), (0.43, 2.6), (0.35, 2.66), (0, 2.67)], 20, "redfoil")
    k.lathe([(0.7, 0.0), (0.83, 0.03), (0.84, 0.13), (0.72, 0.16)], 26, "glass", closed=True)
    for a, z, w, h in ((-58, 1.27, 0.25, 0.27), (-152, 0.78, 0.25, 0.27), (-12, 0.84, 0.22, 0.19), (35, 1.3, 0.26, 0.24), (78, 0.72, 0.3, 0.24), (130, 1.2, 0.3, 0.27), (178, 0.62, 0.2, 0.16), (-125, 1.72, 0.15, 0.13)):
        patch(k, prof, a, z, oval(w, h, 20, 0.13, rng.uniform(0, TAU)), "patch", 0.018)
    # the face
    blob(k, (0, -0.8, 0.8), (0.5, 0.32, 0.29), "pink", 22, 13)
    for s in (-1, 1):
        blob(k, (s * 0.21, -1.08, 0.88), (0.075, 0.05, 0.09), "pink_d", 10, 7)
        eye(k, on(prof, -90 + s * 24, 1.3, 0.0), 0.125, (s * 0.25, -1, 0.1))
        droop = Matrix.Rotation(s * 1.75, 3, "Y")
        blob(k, (s * 0.92, -0.12, 1.42), (0.17, 0.09, 0.36), "patch", 14, 9, droop)
        blob(k, (s * 0.93, -0.19, 1.41), (0.1, 0.05, 0.25), "pink", 12, 8, droop)
        horn = curve([(s * 0.5, -0.05, 1.66), (s * 0.78, -0.07, 1.82), (s * 0.84, -0.09, 2.16)], 4)
        k.tube(horn, [0.13, 0.13, 0.125, 0.115, 0.1, 0.085, 0.065, 0.04, 0.012], "ivory", 10)
    smile(k, 0.32, -0.8, 0.68, 0.315, 0.07, "pink_d")
    # collar and bell
    k.lathe([(0.76, 0.3), (0.87, 0.31), (0.87, 0.44), (0.76, 0.45)], 28, "redfoil", closed=True)
    M = Matrix.Translation((0, -0.99, 0.02)) @ Matrix.Rotation(math.radians(-5), 4, "X")
    k.lathe([(0, 0.06), (0.2, 0.06), (0.235, 0.03), (0.225, 0.09), (0.18, 0.25), (0.12, 0.35), (0, 0.38)], 16, "goldy", M=M)
    ball(k, 0.065, (0, -0.99, 0.065), "steel_d", 8, 5)


def goat_milk(k, rng):
    """A squat jar as a billy goat: horns through its gingham cloth, a beard and a stare."""
    jar = smooth([(0, 0), (0.76, 0), (0.86, 0.12), (0.88, 0.8), (0.8, 1.18), (0.62, 1.4), (0.6, 1.55)])
    k.lathe(jar, 26, "milk")
    k.lathe([(0.76, 0.0), (0.885, 0.05), (0.9, 0.15), (0.8, 0.19)], 26, "glass", closed=True)
    n = 32
    rows = [(0.0, 1.9, 0), (0.42, 1.86, 0), (0.62, 1.74, 0), (0.67, 1.5, 0.01), (0.8, 1.33, 0.06), (0.95, 1.2, 0.09)]
    pts = [[Vector((math.cos(TAU * i / n) * (r + w * math.cos(8 * TAU * i / n)), math.sin(TAU * i / n) * (r + w * math.cos(8 * TAU * i / n)), z + w * 0.4 * math.sin(8 * TAU * i / n)))
            for i in range(n)] for r, z, w in rows]
    for j in range(1, len(pts)):  # checks: each patch of cloth is a thin tile
        for i in range(n):
            a, b, c, d = pts[j - 1][i], pts[j - 1][(i + 1) % n], pts[j][(i + 1) % n], pts[j][i]
            key = "gingham" if (i // 2 + j) % 2 else "gingham_w"
            if j > 1:
                k.loft([[a, b, c, d], [p * 0.95 for p in (a, b, c, d)]], key)
            else:
                k.loft([[a, c, d], [p * 0.95 for p in (a, c, d)]], key)
    k.tube(ring(0.7, (0, 0, 1.49), 22), 0.06, "twine", 6, closed=True)
    # the face
    blob(k, (0, -0.84, 0.72), (0.33, 0.33, 0.44), "cream", 20, 13)
    blob(k, (0, -1.1, 0.6), (0.23, 0.13, 0.17), "pink", 14, 9)
    smile(k, 0.2, -0.86, 0.42, 0.29, 0.06, "pink_d", 0.025)
    for s in (-1, 1):
        blob(k, (s * 0.095, -1.215, 0.63), (0.04, 0.03, 0.05), "pink_d", 8, 6)
        patch(k, jar, -90 + s * 29, 0.92, oval(0.27, 0.31, 18, 0.05, s), "tan", 0.02)
        at, out = on(jar, -90 + s * 27, 0.95, 0.02), Vector((s * 0.4, -1, 0.1)).normalized()
        ball(k, 0.135, at, "amber", 12, 8)
        blob(k, at + out * 0.1, (0.1, 0.05, 0.045), "ink", 10, 7, Matrix.Rotation(s * 0.38, 3, "Z"))  # a goat's flat pupil
        droop = Matrix.Rotation(s * 2.05, 3, "Y")
        blob(k, (s * 1.03, -0.1, 0.92), (0.14, 0.08, 0.36), "tan", 14, 9, droop)
        blob(k, (s * 1.03, -0.16, 0.91), (0.08, 0.05, 0.25), "pink", 12, 8, droop)
        horn = curve([(s * 0.28, -0.12, 1.72), (s * 0.44, -0.1, 2.14), (s * 0.76, 0.02, 2.44), (s * 1.12, 0.1, 2.38), (s * 1.22, 0.1, 2.08)], 6)
        m = len(horn) - 1
        k.tube(horn, [max(0.015, 0.2 * (1 - i / m) ** 0.6 * (1.1 if i % 2 else 0.9)) for i in range(m + 1)], "goat_horn", 10)
    for i in range(9):  # the beard
        x = (i - 4) * 0.05
        A.lock(k, (x, -0.95 - 0.05 * (i % 2), 0.4), (x * 0.5 + rng.uniform(-0.03, 0.03), -1.1 - 0.06 * (i % 2), 0.02 + abs(i - 4) * 0.04), "cream", 0.075, (0, -0.07, 0), 4, 5)


def donkey_milk(k, rng):
    """A blue enamel can with a donkey's long ears, pale muzzle and forelock."""
    can = [(0, 0), (0.7, 0), (0.76, 0.07), (0.77, 1.1), (0.72, 1.4), (0.56, 1.66), (0.55, 1.82)]
    k.lathe(can + [(0.64, 1.94), (0.63, 2.0), (0.55, 2.0), (0.48, 1.88), (0, 1.86)], 28, "enamel")
    k.lathe([(0, 1.86), (0.53, 1.87), (0.55, 1.93), (0.25, 1.965), (0, 1.97)], 22, "milk")
    for r, z in ((0.76, 0.0), (0.76, 1.22)):
        k.lathe([(r - 0.06, z), (r + 0.05, z + 0.01), (r + 0.05, z + 0.11), (r - 0.06, z + 0.12)], 28, "enamel_d", closed=True)
    k.lathe([(0.58, 1.93), (0.67, 1.92), (0.67, 2.01), (0.58, 2.03)], 24, "enamel_d", closed=True)
    # the face
    blob(k, (0, -0.84, 0.56), (0.47, 0.4, 0.37), "cream", 22, 13)
    smile(k, 0.33, -0.84, 0.42, 0.385, 0.08, "enamel_d")
    for s in (-1, 1):
        blob(k, (s * 0.18, -1.17, 0.7), (0.06, 0.05, 0.085), "enamel_d", 10, 7)
        k.box((0.12, 0.06, 0.15), (s * 0.066, -1.2, 0.34), "label", 0.025)
        patch(k, can, -90 + s * 27, 1.05, oval(0.19, 0.2, 16), "cream", 0.025)
        eye(k, on(can, -90 + s * 26, 1.05, 0.03), 0.12, (s * 0.3, -1, 0.1))
        lean = Matrix.Rotation(s * 0.24, 3, "Y")
        blob(k, (s * 0.66, -0.05, 2.28), (0.19, 0.12, 0.68), "enamel", 16, 13, lean)
        blob(k, (s * 0.665, -0.13, 2.28), (0.11, 0.07, 0.52), "pink", 14, 11, lean)
        blob(k, (s * 0.8, -0.05, 2.84), (0.09, 0.075, 0.13), "forelock", 10, 7, lean)
    for i in range(11):  # the forelock falls over the rim
        x = (i - 5) * 0.052
        A.lock(k, (x, -0.52, 1.98), (x * 0.75 + 0.05, -0.84 - 0.04 * (i % 2), 1.18 + abs(i - 5) * 0.085 + rng.uniform(-0.03, 0.03)), "forelock", 0.1, (0, -0.16, 0.18), 6, 5)
    bail = curve([(-0.6, 0.3, 1.72), (-0.62, 0.34, 2.1), (-0.34, 0.36, 2.5), (0, 0.36, 2.6), (0.34, 0.36, 2.5), (0.62, 0.34, 2.1), (0.6, 0.3, 1.72)], 4)
    k.tube(bail, 0.04, "steel_d", 7)
    k.tube([(-0.25, 0.36, 2.55), (0, 0.36, 2.6), (0.25, 0.36, 2.55)], [0.085, 0.1, 0.085], "needle", 10)
    run(k, [(0.4, -0.3, 1.94), (0.52, -0.4, 2.04), (0.57, -0.44, 1.86), (0.56, -0.43, 1.6)], 0.09)


# To the size of the other goods.
SIZE = {cow_milk: 0.96, goat_milk: 0.95, donkey_milk: 0.93}


def sized(make):
    def made(k, rng):
        make(k, rng)
        for v in k.bm.verts:
            v.co *= SIZE[make]
    return made


MODELS = {"Good_CowMilk": sized(cow_milk), "Good_GoatMilk": sized(goat_milk), "Good_DonkeyMilk": sized(donkey_milk)}


def main():
    A.MODELS = MODELS
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsMilkFarm.glb")
    A.TEXTURE = "animal_items_milk_farm_draft" if A.DRAFT else "animal_items_milk_farm"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_milk_farm.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
