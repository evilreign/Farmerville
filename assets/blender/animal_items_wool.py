"""The wool, fur and hair of the farm animals in zones 1 to 3, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_wool.py              # bake, export, check, preview
    python assets/blender/animal_items_wool.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsWool.glb and assets/textures/animal_items_wool.png. A pack like animal_items.py,
whose export it uses. Like the milks in animal_items_milk.py, each one is made to look like the animal it is from.
The locks of hair and their texture come from animal_items_fur.py, the eyes from animal_items_milk.py.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (first: it brings mathutils)
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_fur as F  # noqa: E402
import animal_items_milk as K  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU, GOLDEN, UP = math.tau, F.GOLDEN, F.UP
sol, curve, ball = A.sol, A.curve, A.ball
blob, eye = K.blob, K.eye
blade, fluff, tuft = F.blade, F.fluff, F.tuft


def hair(c0, c1):
    return ("hair", dict(c0=c0, c1=c1))


PAINTS = {
    "sheep_face": sol((236, 190, 170), (252, 220, 202), 1.8),
    "pink": sol((232, 130, 140), (250, 168, 172), 1.8),
    "nose_d": sol((92, 58, 54), (122, 80, 72)),
    "llama_face": sol((238, 206, 160), (255, 234, 198), 1.8),
    "pom_r": sol((206, 54, 60), (240, 96, 92), 3),
    "pom_y": sol((236, 172, 44), (255, 214, 96), 3),
    "pom_b": sol((40, 130, 160), (82, 180, 200), 3),
    "horse": sol((204, 136, 78), (236, 176, 116), 1.8),
    "horse_l": sol((240, 208, 166), (255, 232, 200), 1.8),
    "mane_h": hair((84, 36, 18), (182, 90, 42)),
    "mane_hl": hair((150, 74, 34), (232, 142, 78)),
    "shag": hair((44, 25, 17), (124, 78, 50)),
    "shag_l": hair((96, 58, 34), (186, 126, 78)),
    "bison_face": sol((104, 68, 50), (142, 98, 72), 2),
    "bison_nose": sol((48, 34, 36), (74, 56, 56)),
    "horn_b": sol((218, 202, 172), (248, 236, 210), 2),
    "horn_t": sol((66, 54, 50), (92, 78, 70)),
    "down": hair((230, 220, 216), (255, 254, 251)),
    "down_d": hair((212, 194, 190), (246, 236, 231)),
    "bunny_f": sol((244, 236, 230), (255, 253, 249), 1.8),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06 if paint[0] == "hair" else 0.2, edge_r=0.03) for key, paint in PAINTS.items()})
SOFT = ((0, 0.6), (0.4, 1.0), (0.72, 0.8), (1, 0.2))


def hooves(k, x, ys, r, key):
    for s in (-1, 1):
        for y in ys:
            k.lathe([(0, 0), (r * 1.1, 0), (r * 1.15, 0.08), (r, 0.45), (0, 0.5)], 12, key, at=(s * x, y, 0))


def rot(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 3, axis)


# ---------------------------------------------------------------------------
# Zone 1 and 2
# ---------------------------------------------------------------------------

def rabbit_hair(k, rng):
    """Two soft puffs of fur tied into a bunny, long ears and all."""
    body, head = Vector((0, 0.12, 0.72)), Vector((0, -0.12, 1.55))
    ball(k, 0.72, body, "down_d", 16, 10)
    fluff(k, rng, body, 0.7, ["down", "down", "down_d"], 230, 0.38, 0.1, 0.1, flow=lambda d: Vector((d.x * 0.3, d.y * 0.3, -1)), shape=SOFT)
    ball(k, 0.5, head, "bunny_f", 18, 12)
    fluff(k, rng, head, 0.48, ["down", "down", "down_d"], 170, 0.3, 0.085, 0.08, flow=lambda d: Vector((d.x, d.y + 0.9, 0.1)), shape=SOFT,
          keep=lambda d: not (d.y < -0.35 and d.z < 0.62 and abs(d.x) < 0.72))
    for s in (-1, 1):
        lean = rot("Y", s * 11)
        blob(k, (s * 0.27, -0.02, 2.42), (0.17, 0.1, 0.62), "bunny_f", 14, 12, lean)
        blob(k, (s * 0.27, -0.085, 2.42), (0.095, 0.06, 0.5), "pink", 12, 10, lean)
        eye(k, (s * 0.24, -0.545, 1.64), 0.092, (s * 0.35, -1, 0.1))
        blob(k, (s * 0.1, -0.61, 1.43), (0.14, 0.11, 0.105), "bunny_f", 12, 8)
        blob(k, (s * 0.3, -0.6, 0.12), (0.21, 0.3, 0.13), "bunny_f", 12, 8)  # feet
        for i in (-1, 1):
            k.tube([(s * 0.2, -0.68, 1.43 + 0.02 * i), (s * 0.52, -0.72, 1.45 + 0.08 * i)], [0.014, 0.008], "nose_d", 4)
    blob(k, (0, -0.71, 1.53), (0.075, 0.05, 0.055), "pink", 10, 7)
    k.tube([(p.x, p.y * 0.95 - 0.02, p.z) for p in A.ring(0.47, (0, -0.02, 1.13), 20)], 0.075, "ribbon", 7, closed=True)
    A.bow(k, (0, -0.7, 1.08), 0.36, "ribbon")
    k.tube([(0, -0.44, 1.12), (0, -0.7, 1.08)], 0.07, "ribbon", 7)


def sheep_wool(k, rng):
    """A plump, curly fleece tied up with twine, with the sheep's face looking out of it."""
    c = Vector((0, 0.06, 1.1))
    count = 62
    ball(k, 0.86, c, "fleece_d", 16, 10, 0.94)
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        if d.y < -0.72 and abs(d.x) < 0.42 and d.z < 0.3:
            continue  # the face
        tied = abs(abs(d.x) - 0.62) < 0.09
        p = c + Vector((d.x * 1.02, d.y * 0.8, d.z * 0.76)) * (0.9 if tied else 1)
        r = rng.uniform(0.26, 0.34) * (0.75 if tied else 1)
        ball(k, r, p, "fleece" if i % 4 else "fleece_d", 9, 6)
        if d.y < 0.35 and i % 2 == 0 and not tied:  # a curl on top of the puff
            out = Vector((d.x, d.y * 1.2, d.z)).normalized()
            t = out.to_track_quat("Z", "Y")
            k.tube([p + out * r * 0.93 + t @ Vector((math.cos(j * 0.85) * r * 0.62 * (1 - j / 13), math.sin(j * 0.85) * r * 0.62 * (1 - j / 13), 0.004 * j)) for j in range(12)], 0.04, "fleece", 5)
    for s in (-1, 1):
        k.tube([(s * 0.62, c.y + math.cos(a) * 0.86, c.z + math.sin(a) * 0.83) for a in [TAU * i / 26 for i in range(26)]], 0.06, "twine", 6, closed=True)
    M = Matrix.Translation((0, 0.03, 0.12))
    before = len(k.bm.verts)
    # the face
    blob(k, (0, -0.86, 1.02), (0.37, 0.34, 0.4), "sheep_face", 20, 14)
    blob(k, (0, -1.08, 0.84), (0.27, 0.25, 0.23), "sheep_face", 18, 12)
    for s in (-1, 1):
        blob(k, (s * 0.6, -0.86, 1.14), (0.32, 0.09, 0.14), "sheep_face", 14, 9, rot("Y", s * 20))
        blob(k, (s * 0.61, -0.925, 1.13), (0.21, 0.05, 0.08), "pink", 12, 8, rot("Y", s * 20))
        eye(k, (s * 0.215, -1.125, 1.13), 0.095, (s * 0.35, -1, 0.1))
        blob(k, (s * 0.085, -1.32, 0.88), (0.036, 0.03, 0.045), "nose_d", 8, 6)
    k.tube(curve([(-0.13, -1.285, 0.76), (0, -1.325, 0.72), (0.13, -1.285, 0.76)], 4), 0.018, "nose_d", 5)
    for x, y, z, r in ((0, -0.93, 1.47, 0.24), (-0.25, -0.84, 1.42, 0.21), (0.25, -0.84, 1.42, 0.21), (0.03, -0.74, 1.66, 0.24)):
        ball(k, r, (x, y, z), "fleece", 11, 8)
    A.bow(k, (0, -1.02, 0.5), 0.34, "twine")
    k.bm.verts.ensure_lookup_table()
    for v in k.bm.verts[before:]:
        v.co = M @ v.co
    hooves(k, 0.42, (-0.42, 0.45), 0.13, "nose_d")


def llama_wool(k, rng):
    """A ball of yarn that has been wound into a llama, with its pompom collar and two knitting needles."""
    R, c = 0.8, Vector((0, 0.15, 0.8))
    ball(k, R * 0.95, c, "yarn_d", 20, 12)
    axes = [(0.2, -0.5, 1), (1, -0.5, 0.35), (-0.9, -0.6, 0.5), (0.35, -1, -0.2), (-0.3, 0.9, 0.6)]
    for j, a in enumerate(axes):
        tilt = Vector(a).normalized().to_track_quat("Z", "Y").to_matrix()
        lift = 0.97 + 0.022 * ((j * 2) % 5)
        for i in range(-3, 4):
            h = i * 0.115
            k.tube(A.ring(math.sqrt(1 - h * h) * R * lift, c + tilt @ Vector((0, 0, h * R * lift)), 16, tilt), 0.058, "yarn_l" if (i + j) % 2 and i % 3 else "yarn", 4, closed=True)
    # the neck: yarn wound round and round
    spine = curve([(0, -0.18, 1.3), (0, -0.3, 1.7), (0, -0.33, 2.15), (0, -0.34, 2.45)], 5)
    k.tube(spine, 0.27, "yarn_d", 12)
    for i, p in enumerate(spine):
        k.tube(A.ring(0.36 - 0.007 * i, p, 14, rot("X", 8 + 6 * math.sin(i * 2.1))), 0.066, "yarn_l" if i % 3 == 1 else "yarn", 5, closed=True)
    # the head
    blob(k, (0, -0.42, 2.58), (0.34, 0.38, 0.33), "yarn", 20, 14)
    blob(k, (0, -0.74, 2.5), (0.235, 0.28, 0.2), "llama_face", 18, 12)
    for s in (-1, 1):
        ear = curve([(s * 0.18, -0.3, 2.8), (s * 0.27, -0.3, 3.02), (s * 0.24, -0.32, 3.26)], 4)
        k.tube(ear, [0.1, 0.12, 0.13, 0.13, 0.12, 0.1, 0.075, 0.045, 0.012], "yarn", 9)
        k.tube([p + Vector((s * 0.01, -0.075, 0)) for p in ear[1:-1]], [0.03, 0.055, 0.065, 0.065, 0.055, 0.035, 0.012], "llama_face", 7)
        eye(k, (s * 0.255, -0.68, 2.66), 0.085, (s * 0.6, -1, 0.1))
        blob(k, (s * 0.075, -0.995, 2.55), (0.034, 0.03, 0.026), "nose_d", 8, 6)
    k.tube([(0, -1.01, 2.49), (0, -1.01, 2.43)], 0.015, "nose_d", 5)
    k.tube(curve([(-0.12, -0.96, 2.4), (0, -1.005, 2.42), (0.12, -0.96, 2.4)], 4), 0.017, "nose_d", 5)
    for i in range(9):  # the woolly fringe
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / 9)
        ball(k, 0.13, (math.cos(a) * q * 0.2, -0.46 + math.sin(a) * q * 0.2, 2.9 - 0.05 * q), "yarn_l" if i % 2 else "yarn", 9, 6)
    # a collar of pompoms
    for i in range(11):
        a = TAU * i / 11 - math.pi / 2
        ball(k, 0.125, (math.cos(a) * 0.47, -0.25 + math.sin(a) * 0.47, 1.6 + 0.12 * math.sin(a)), ("pom_r", "pom_y", "pom_b")[i % 3] if i < 9 else ("pom_y", "pom_b")[i - 9], 9, 6)
    # the loose end, and the needles
    k.tube(curve([(0.5, -0.5, 0.28), (0.8, -0.78, 0.06), (1.08, -0.5, 0.06), (1.3, -0.75, 0.06), (1.05, -1.0, 0.06)], 4), 0.056, "yarn_l", 5)
    for s in (-1, 1):
        a, b = Vector((s * -0.3, 0.45, 0.7)), Vector((s * 1.12, 0.62, 2.0))
        k.tube([a, b], [0.05, 0.055], "needle", 7)
        ball(k, 0.125, b, "redfoil", 10, 7)


# ---------------------------------------------------------------------------
# Zone 3
# ---------------------------------------------------------------------------

def horse_hair(k, rng):
    """A hobby horse with a long, glossy mane of real horsehair. It looks along +X, so the picture shows its side."""
    k.lathe([(0, 0), (0.1, 0.0), (0.13, 0.06), (0.1, 0.13), (0.085, 0.2), (0.085, 1.2)], 12, "needle")
    neck = curve([(-0.02, 0, 0.82), (-0.08, 0, 1.2), (-0.1, 0, 1.65), (0.02, 0, 2.05), (0.16, 0, 2.28)], 4)
    n = len(neck) - 1
    k.tube(neck, [0.34 + 0.05 * math.sin(math.pi * i / n) - 0.05 * i / n for i in range(n + 1)], "horse", 18)
    blob(k, (0.17, 0, 2.3), (0.37, 0.31, 0.35), "horse", 20, 14)
    face = curve([(0.1, 0, 2.32), (0.42, 0, 2.14), (0.72, 0, 1.92), (0.92, 0, 1.77)], 4)
    k.tube(face, [0.33, 0.33, 0.325, 0.315, 0.3, 0.285, 0.27, 0.255, 0.245, 0.24, 0.235, 0.23, 0.22], "horse", 18)
    blob(k, (0.95, 0, 1.75), (0.27, 0.245, 0.24), "horse_l", 18, 12, rot("Y", 35))
    blaze = [Vector((p.x + 0.22, 0, p.z + 0.215)) for p in face[1:11]]
    k.tube(blaze, [0.02, 0.05, 0.075, 0.085, 0.085, 0.08, 0.075, 0.075, 0.08, 0.06], "horse_l", 8)
    for s in (-1, 1):
        k.lathe([(0.0, -0.05), (0.11, 0.0), (0.125, 0.12), (0.08, 0.28), (0, 0.42)], 10, "horse", M=Matrix.Translation((0.08, s * 0.17, 2.56)) @ Matrix.Rotation(s * -0.2, 4, "X"))
        eye(k, (0.4, s * 0.285, 2.29), 0.1, (0.25, s, 0.1))
        blob(k, (1.09, s * 0.14, 1.83), (0.045, 0.05, 0.055), "nose_d", 9, 6)
        k.tube(curve([(1.12, s * 0.12, 1.62), (0.98, s * 0.235, 1.65), (0.84, s * 0.245, 1.7)], 3), 0.018, "nose_d", 5)
        blob(k, (0.73, s * 0.275, 1.92), (0.085, 0.04, 0.085), "goldy", 12, 8)  # the bridle
        k.tube([(0.73, s * 0.29, 1.92), (0.45, s * 0.335, 2.06), (0.14, s * 0.335, 2.22)], 0.04, "redfoil", 6)
    along = (face[-1] - face[4]).normalized()
    k.tube(A.ring(0.285, face[8], 20, along.to_track_quat("Z", "Y").to_matrix()), 0.045, "redfoil", 6, closed=True)
    # the mane, streaming back from the crest and down both sides of the neck
    crest = curve([(0.3, 0, 2.6), (0.05, 0, 2.63), (-0.2, 0, 2.42), (-0.37, 0, 2.05), (-0.46, 0, 1.6), (-0.4, 0, 1.2)], 6)
    m = 108
    for i in range(m):
        t = (i + 0.5) / m
        p = crest[min(int(t * (len(crest) - 1)), len(crest) - 1)]
        side = (-1, 1, -0.35, 0.4, -0.75)[i % 5]
        L = (1.0 + 0.45 * math.sin(math.pi * min(1, t * 1.15))) * rng.uniform(0.85, 1.12)
        back = Vector((-1, 0, 0.25 - 0.55 * t))
        root = p + Vector((0.08, side * 0.05, -0.05))
        pts = curve([root, root + back * L * 0.24 + Vector((0, side * 0.24, 0.12 - 0.05 * t)), root + back * L * 0.5 + Vector((0, side * 0.36, -0.18 * L)),
                     root + back * L * 0.66 + Vector((0, side * 0.36, -0.5 * L)), root + back * L * (0.92 + rng.uniform(-0.1, 0.1)) + Vector((0, side * 0.3, -0.72 * L))], 2)
        blade(k, pts, 0.1, (0, side if abs(side) > 0.5 else math.copysign(1, side), 0.5), "mane_hl" if i % 4 == 0 else "mane_h", 0.35, ((0, 0.5), (0.25, 1.0), (0.65, 0.85), (1, 0.05)))
    for i in range(9):  # the forelock
        y = (i - 4) * 0.055
        p = Vector((0.18, y, 2.63))
        blade(k, [p, p + Vector((0.2, y * 0.6, 0.06)), p + Vector((0.36, y * 1.4, -0.08)), p + Vector((0.48, y * 1.8, -0.24 - 0.08 * (i % 2)))], 0.07, (0.5, 0, 1), "mane_hl" if i % 3 == 0 else "mane_h", 0.4)
    F.wrap(k, (-0.02, 0, 0.78), 0.37, 0.2, "redfoil", turns=2)
    A.bow(k, (0.02, -0.42, 0.9), 0.38, "redfoil")


def buffalo_hair(k, rng):
    """A great shaggy bundle that looks back at you: horns, beard and all."""
    lift = 0.2
    c = Vector((0, 0.12, 1.12))
    size = (0.98, 0.78, 0.84)
    blob(k, c, tuple(v * 0.97 for v in size), "shag", 18, 12)

    def face(d):
        return d.y < -0.5 and abs(d.x) < 0.62 and d.z < 0.42
    fluff(k, rng, c, 1.0, ["shag", "shag", "shag_l"], 250, 0.6, 0.13, 0.09, flow=lambda d: Vector((d.x * 0.2, d.y * 0.1, -1)), squash=size, keep=lambda d: not face(d), curl=0.16)
    blob(k, (0, -0.72, 0.98), (0.47, 0.36, 0.5), "bison_face", 20, 14)
    blob(k, (0, -0.98, 0.72), (0.36, 0.28, 0.26), "bison_face", 18, 12)
    blob(k, (0, -1.13, 0.8), (0.27, 0.16, 0.17), "bison_nose", 16, 10)
    for s in (-1, 1):
        blob(k, (s * 0.13, -1.27, 0.83), (0.055, 0.035, 0.045), "pink", 9, 6)
        ball(k, 0.135, (s * 0.31, -1.0, 1.16), "label", 14, 9)
        eye(k, (s * 0.315, -1.065, 1.165), 0.098, (s * 0.3, -1, 0.05))
        blob(k, (s * 0.31, -1.02, 1.27), (0.2, 0.13, 0.07), "bison_face", 12, 8, rot("Y", s * -14))
        horn = curve([(s * 0.6, -0.4, 1.62), (s * 1.02, -0.5, 1.62), (s * 1.24, -0.52, 1.92), (s * 1.08, -0.52, 2.32)], 5)
        k.tube(horn, [0.18 - 0.0095 * i for i in range(11)] + [0.075, 0.062, 0.047, 0.03, 0.01], "horn_b", 12)
        k.tube(horn[11:], [0.082, 0.069, 0.052, 0.034, 0.012], "horn_t", 10)
        k.tube(A.ring(0.19, horn[1], 14, (horn[2] - horn[0]).normalized().to_track_quat("Z", "Y").to_matrix()), 0.05, "leather", 6, closed=True)
        blob(k, (s * 0.88, -0.52, 1.32), (0.24, 0.09, 0.13), "bison_face", 12, 8, rot("Y", s * 24))
    for i in range(44):  # the mop between its horns
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / 44)
        x, y = math.cos(a) * q * 0.5, math.sin(a) * q * 0.42
        p = Vector((x, -0.4 + y, 1.86 - 0.18 * q))
        out = Vector((x * 1.5, y * 1.1 - 0.24, 0))
        blade(k, [p, p + out * 0.4 + UP * 0.17, p + out * 0.9 + UP * 0.08, p + out * 1.15 - UP * rng.uniform(0.06, 0.2)], 0.105, out + UP, "shag_l" if i % 3 else "shag", 0.35)
    for i in range(24):  # the beard
        x = (i % 8 - 3.5) * 0.085
        y = -0.98 + 0.13 * (i // 8)
        p = Vector((x, y, 0.58))
        blade(k, [p, p + Vector((x * 0.3, -0.06, -0.2)), p + Vector((x * 0.1, -0.03, -0.4)), Vector((x * 0.55, y + 0.02, rng.uniform(0.0, 0.1) + abs(x) * 0.3))], 0.085, (0, -1, 0), "shag" if i % 3 else "shag_l", 0.4)
    k.tube([Vector((p.x, p.y, p.z)) for p in A.ring(0.13, (0, -1.29, 0.68), 16, rot("X", 78))], 0.032, "goldy", 7, closed=True)
    for v in k.bm.verts:
        v.co.z += lift
    hooves(k, 0.5, (-0.4, 0.55), 0.17, "bison_nose")


MODELS = {
    "Good_RabbitHair": rabbit_hair, "Good_SheepWool": sheep_wool, "Good_LlamaWool": llama_wool, "Good_HorseHair": horse_hair, "Good_BuffaloHair": buffalo_hair,
}


def main():
    F.MODELS = MODELS  # for its check of the sizes
    A.MODELS = {name: F.fitted(make) for name, make in MODELS.items()}
    B.bake_object = F.bake_object
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsWool.glb")
    A.TEXTURE = "animal_items_wool_draft" if A.DRAFT else "animal_items_wool"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_wool.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
