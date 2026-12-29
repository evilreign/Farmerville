"""The signpost that points people to the chicken run: the same wooden arrow as the one to the portal (portal_sign.py), saying
CHICKEN RUN, with a rooster sprinting along the top and a checkered flag behind it.

    python assets/blender/chicken_run_sign.py                  # bake, export, check, previews
    python assets/blender/chicken_run_sign.py --draft          # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_ChickenRunSign.glb and assets/textures/chicken_run_sign.png. One model, Prop_ChickenRunSign:
  Post            you bump into this one only.
  Arrow, Letters  as on the portal's sign. The arrow points along +X.
  Rooster, Flag   he runs the way the arrow points, so he reads right from both sides.
  Eyes, Pupils    without a texture, so they stay sharp.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import portal_sign as P
from decor_pack import sol

T, R = Matrix.Translation, Matrix.Rotation

FOOT = P.CAP_Z + 0.12                                              # top of the post
SCALE = 1.12                                                       # of the rooster
POLE_X = -2.95

D.B.PAINTS.update({
    "cr_body": sol((246, 236, 218), (255, 250, 238), 0.9), "cr_wing": sol((236, 206, 160), (250, 226, 186), 0.9),
    "cr_tail": sol((34, 104, 98), (52, 136, 122), 0.9), "cr_tail_b": sol((176, 62, 40), (204, 84, 50), 0.9),
    "cr_red": sol((206, 40, 38), (232, 62, 52), 0.9), "cr_beak": sol((244, 164, 40), (255, 190, 66), 0.9),
    "cr_leg": sol((236, 150, 40), (250, 176, 60), 0.9), "cr_scarf": sol((36, 104, 190), (58, 134, 218), 0.9),
    "cr_white": sol((248, 244, 234), (255, 253, 246), 0.9), "cr_black": sol((44, 38, 44), (60, 52, 58), 0.9),
})
for _k in ("cr_white", "cr_black"):
    D.B.FINISH[_k] = dict(ao_dist=0.2, ao_amt=0.12, edge_amt=0.0, top=0.0)


def feather(k, pts, wide, thick, key):
    """A flat, pointed feather along pts, broad in x and z, thin in y."""
    line = D.curve([Vector(p) for p in pts], 9)
    rows = []
    for i, c in enumerate(line):
        t = i / (len(line) - 1)
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        side = d.cross(Vector((0, 1, 0))).normalized()
        w = wide * (0.45 + 0.75 * math.sin(math.pi * min(1, t * 0.85 + 0.1))) * (1 - t ** 5) + 0.02
        y = Vector((0, thick * (1 - 0.7 * t), 0))
        rows.append([c + side * w, c + side * w * 0.5 + y, c - side * w * 0.5 + y, c - side * w, c - side * w * 0.5 - y, c + side * w * 0.5 - y])
    k.loft(rows, key)


def leg(k, y, hip, knee, ankle, toe):
    """toe: the way the foot points, in x and z."""
    hip, knee, ankle = Vector((hip[0], y, hip[1])), Vector((knee[0], y, knee[1])), Vector((ankle[0], y, ankle[1]))
    k.tube([hip, hip.lerp(knee, 0.6), knee], [0.42, 0.3, 0.15], "cr_body", 10)
    k.tube([hip.lerp(knee, 0.8), knee, knee.lerp(ankle, 0.5), ankle], [0.1, 0.12, 0.095, 0.11], "cr_leg", 8)
    f = Vector((toe[0], 0, toe[1])).normalized()
    for spread, long in ((-0.5, 0.52), (0.0, 0.62), (0.5, 0.52), (math.pi, 0.3)):
        d = (f * math.cos(spread) + Vector((0, math.sin(spread), 0))).normalized()
        k.tube([ankle, ankle + d * long * 0.6, ankle + d * long], [0.1, 0.085, 0.04], "cr_leg", 7)


def rooster(s):
    """Runs along +X. His back foot pushes off at the origin's height."""
    M = T((0.15, 0, FOOT)) @ Matrix.Scale(SCALE, 4)
    def bird(k):
        spine = [(-1.12, 2.02, 0.26), (-0.86, 1.86, 0.52), (-0.4, 1.66, 0.76), (0.15, 1.62, 0.83), (0.62, 1.8, 0.73), (0.93, 2.14, 0.52), (1.1, 2.5, 0.41), (1.22, 2.84, 0.38)]
        at = D.curve([Vector((x, 0, z)) for x, z, _ in spine], 18)
        girth = D.curve([Vector((r, 0, 0)) for _, _, r in spine], 18)
        k.tube(at, [g.x for g in girth], "cr_body", 20)
        D.ball(k, (1.3, 0, 2.98), 0.46, "cr_body", 16, 11)
        # beak, open: he is out of breath
        k.tube([(1.62, 0, 3.0), (1.86, 0, 2.98), (2.14, 0, 2.86)], [0.2, 0.15, 0.03], "cr_beak", 10)
        k.tube([(1.6, 0, 2.84), (1.78, 0, 2.74), (1.96, 0, 2.62)], [0.15, 0.1, 0.03], "cr_beak", 9)
        for q in (-1, 1):
            k.tube([(1.56, q * 0.11, 2.74), (1.52, q * 0.13, 2.55), (1.46, q * 0.12, 2.42)], [0.07, 0.13, 0.06], "cr_red", 9)
        # comb, blown back
        for a, b, r in (((1.5, 3.3), (1.52, 3.62), 0.15), ((1.26, 3.38), (1.18, 3.8), 0.18), ((1.02, 3.28), (0.82, 3.62), 0.16)):
            k.tube([(a[0], 0, a[1] - 0.12), ((a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2), (b[0], 0, b[1])], [r * 0.95, r, r * 0.45], "cr_red", 10)
        # neckerchief, its ends flying
        k.tube([(0.86, 0, 2.16), (0.98, 0, 2.3), (1.05, 0, 2.42)], [0.62, 0.6, 0.46], "cr_scarf", 16)
        for q, rise in ((-1, 0.16), (1, -0.12)):
            feather(k, [(0.62, q * 0.12, 2.5), (0.2, q * 0.2, 2.68 + rise), (-0.25, q * 0.26, 2.6 + rise)], 0.17, 0.05, "cr_scarf")
        # tail
        for y, tip, bend, key in ((0.0, (-2.05, 3.32), (-1.62, 3.0), "cr_tail"), (0.17, (-2.32, 2.86), (-1.8, 2.72), "cr_tail_b"), (-0.17, (-2.32, 2.86), (-1.8, 2.72), "cr_tail_b"),
                                  (0.09, (-2.38, 2.36), (-1.85, 2.4), "cr_tail"), (-0.09, (-2.38, 2.36), (-1.85, 2.4), "cr_tail")):
            feather(k, [(-0.86, y * 0.5, 2.0), (-1.3, y, 2.4 if tip[1] > 2.5 else 2.22), (bend[0], y, bend[1]), (tip[0], y, tip[1])], 0.24, 0.1, key)
        # wings, swept back
        for q in (-1, 1):
            feather(k, [(0.62, q * 0.7, 1.86), (0.1, q * 0.86, 1.88), (-0.6, q * 0.98, 1.98)], 0.36, 0.14, "cr_wing")
            for tip, w in (((-1.05, 2.42), 0.2), ((-1.12, 2.02), 0.2), ((-0.95, 1.66), 0.18)):
                feather(k, [(0.25, q * 0.82, 1.86), (-0.35, q * 1.0, (1.86 + tip[1]) / 2), (tip[0], q * 1.12, tip[1])], w, 0.09, "cr_wing")
        leg(k, -0.3, (0.3, 1.3), (1.02, 1.06), (1.42, 0.62), (1, 0.45))
        leg(k, 0.3, (-0.2, 1.25), (-0.42, 0.72), (-0.62, 0.12), (1, 0.0))
    D.moved(s("Rooster"), M, bird)
    for q in (-1, 1):
        for part, at, r in (("Eyes", (1.44, q * 0.37, 3.1), 0.17), ("Pupils", (1.49, q * 0.45, 3.1), 0.115), ("Eyes", (1.535, q * 0.535, 3.155), 0.036)):
            D.moved(s(part), M, lambda k: D.ball(k, at, r, part, 12, 8, 1.15 if r > 0.1 else 1.0))


def flag(s):
    """A checkered flag, its pole held between the arrow's two boards."""
    k = s("Flag")
    k.tube([(POLE_X, 0, 8.4), (POLE_X, 0, 11.4), (POLE_X, 0, 14.0)], [0.13, 0.12, 0.11], "gate_v", 10)
    D.ball(k, (POLE_X, 0, 14.05), 0.2, "gate_shoe", 12, 8)
    cols, rows, wide, high, top = 5, 4, 0.56, 0.56, 13.8
    def at(c, r, y):
        t = c / cols
        return Vector((POLE_X - 0.08 - c * wide, y + 0.3 * t * math.sin(t * 6.4), top - r * high + 0.16 * math.sin(t * 5.5)))
    for c in range(cols):
        for r in range(rows):
            strip = [[at(c + f, r, -0.05), at(c + f, r, 0.05), at(c + f, r + 1, 0.05), at(c + f, r + 1, -0.05)] for f in (0, 0.5, 1)]
            k.loft(strip, ("cr_black", "cr_white")[(c + r) % 2])


def ChickenRunSign(s, rng):
    P.post(s, rng)
    P.arrow(s)
    P.words(s, (("CHICKEN", 1.32, 0.12, "ps_red", 1.42), ("RUN", 1.22, -1.42, "ps_ink", 1.42, True)))
    rooster(s)
    flag(s)


PLAIN = {"Eyes": (255, 253, 248), "Pupils": (38, 28, 34)}
PACK = D.Pack("ChickenRunSign", {"chicken_run_sign": {"ChickenRunSign": ChickenRunSign}}, {"ChickenRunSign": (17.4, 4.6, 15.6)}, {}, PLAIN,
              {"Arrow": 1.0, "Letters": 0.5, "Rooster": 2.5}, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def previews(pack):
    r = math.radians
    D.scene((1500, 1300))
    pack.load({"ChickenRunSign": (0, 0, 0)})
    D.shot("chicken_run_sign_front", (1.5, -33, 6.4), (1.7, 0, 7.4), 50)
    D.scene((1500, 1100))
    pack.load({"ChickenRunSign": [(-9.2, 0, r(-14)), (9.2, 0, r(194))]})
    D.shot("chicken_run_sign_top", (0, -50, 12.2), (0, 0, 10.4), 62)


if __name__ == "__main__":
    PACK.main(previews)
