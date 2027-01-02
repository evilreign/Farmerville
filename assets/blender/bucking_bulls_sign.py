"""The signpost that points people to the bucking bulls: the same wooden arrow as the one to the chicken run (chicken_run_sign.py),
saying BUCKING BULLS, with a bull kicking up his heels on top and a rodeo flag behind him, his rider's hat on its pole.

    python assets/blender/bucking_bulls_sign.py                  # bake, export, check, previews
    python assets/blender/bucking_bulls_sign.py --draft          # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_BuckingBullsSign.glb and assets/textures/bucking_bulls_sign.png. One model, Prop_BuckingBullsSign:
  Post            you bump into this one only.
  Arrow, Letters  as on the portal's sign. The arrow points along +X.
  Bull, Flag      he faces the way the arrow points, so he reads right from both sides.
  Eyes, Pupils    without a texture, so they stay sharp.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import portal_sign as P
from decor_pack import TAU, sol

T, R = Matrix.Translation, Matrix.Rotation

FOOT = P.CAP_Z + 0.12                                              # top of the post
SCALE = 1.0                                                        # of the bull
POLE_X = -3.55
HEAD = T((1.22, 0, 2.3)) @ R(math.radians(24), 4, "Y")             # the head's own frame: +X is where he looks, nose down

D.B.PAINTS.update({
    "bb_hide": sol((132, 74, 44), (172, 104, 62), 0.9), "bb_dark": sol((82, 46, 32), (112, 66, 44), 0.9),
    "bb_cream": sol((244, 226, 198), (255, 244, 224), 0.9), "bb_nose": sol((226, 152, 138), (246, 182, 166), 0.9),
    "bb_nostril": sol((104, 52, 50), (124, 66, 62), 0.9), "bb_horn": sol((238, 222, 186), (255, 246, 220), 0.9),
    "bb_tip": sol((92, 74, 62), (120, 98, 82), 0.9), "bb_hoof": sol((60, 48, 48), (84, 70, 68), 0.9),
    "bb_red": sol((190, 42, 40), (222, 66, 56), 0.9), "bb_blue": sol((40, 82, 160), (64, 114, 200), 0.9),
    "bb_gold": sol((226, 166, 56), (255, 214, 104), 0.9), "bb_rope": sol((206, 168, 106), (236, 204, 146), 0.9),
    "bb_white": sol((248, 244, 234), (255, 253, 246), 0.9), "bb_hat": sol((158, 106, 62), (198, 142, 90), 0.9),
})
for _k in ("bb_red", "bb_blue", "bb_white"):
    D.B.FINISH[_k] = dict(ao_dist=0.2, ao_amt=0.12, edge_amt=0.0, top=0.0)


def along(spine, n, sides=20, grow=0.0, t0=0.0, t1=1.0, power=2.25):
    """Rings of a body along a line in x and z. spine: (x, z, half width, half height)."""
    at = D.curve([Vector((x, 0, z)) for x, z, _, _ in spine], n)
    size = D.curve([Vector((w, h, 0)) for _, _, w, h in spine], n)
    rows, last = [], len(at) - 1
    for i in range(math.floor(t0 * last), math.ceil(t1 * last) + 1):
        d = (at[min(i + 1, last)] - at[max(i - 1, 0)]).normalized()
        up = Vector((-d.z, 0, d.x))
        row = []
        for j in range(sides):
            a = TAU * (j + 0.5) / sides
            c, s = math.cos(a), math.sin(a)
            c, s = math.copysign(abs(c) ** (2 / power), c), math.copysign(abs(s) ** (2 / power), s)
            row.append(at[i] + Vector((0, c * (size[i].x + grow), 0)) + up * s * (size[i].y + grow))
        rows.append(row)
    return rows


# from the rump, high, to the neck, low
TRUNK = [(-1.66, 3.3, 0.3, 0.32), (-1.56, 3.22, 0.58, 0.6), (-1.18, 3.0, 0.72, 0.76), (-0.6, 2.72, 0.72, 0.78), (-0.02, 2.5, 0.78, 0.86),
         (0.42, 2.42, 0.84, 1.0), (0.82, 2.38, 0.7, 0.86), (1.2, 2.32, 0.5, 0.62)]
# in the head's frame
SKULL = [(-0.2, 0.0, 0.34, 0.36), (0.0, 0.03, 0.47, 0.47), (0.3, 0.05, 0.5, 0.47), (0.62, 0.0, 0.42, 0.39), (0.94, -0.07, 0.34, 0.31), (1.22, -0.1, 0.33, 0.29), (1.4, -0.11, 0.26, 0.22)]
MUZZLE = [(0.98, -0.1, 0.33, 0.29), (1.08, -0.11, 0.4, 0.34), (1.32, -0.13, 0.43, 0.35), (1.5, -0.13, 0.37, 0.29), (1.57, -0.13, 0.22, 0.17)]


def radii(r, n):
    return [v.x for v in D.curve([Vector((a, 0, 0)) for a in r], n)]


def leg(k, y, pts, r, hoof):
    """pts: hip, knee, fetlock in x and z. hoof: which way its sole looks."""
    line = [Vector((x, y * f, z)) for (x, z), f in zip(pts, (0.9, 1.0, 1.0, 1.0))]
    k.tube(D.curve(line, 10), radii(r, 10), "bb_hide", 12)
    end, d = line[-1], Vector((hoof[0], 0, hoof[1])).normalized()
    k.tube([end - d * 0.16, end + d * 0.06], [r[-1] * 1.14, r[-1] * 1.2], "bb_cream", 12)                # a white sock
    k.tube([end + d * 0.03, end + d * 0.16, end + d * 0.34], [r[-1] * 1.12, r[-1] * 1.3, r[-1] * 1.5], "bb_hoof", 12)


def bull(s):
    """Stands on his front legs at the origin's height, his hind legs in the air behind him."""
    M = T((-0.18, 0, FOOT)) @ Matrix.Scale(SCALE, 4)

    def body(k):
        k.loft(along(TRUNK, 41), "bb_hide")
        # blanket and saddle, and the bucking strap
        k.loft(along(TRUNK, 41, grow=0.06, t0=0.4, t1=0.66), "bb_red")
        for t in (0.4, 0.64):
            k.loft(along(TRUNK, 41, grow=0.1, t0=t, t1=t + 0.025), "bb_gold")
        k.loft(along(TRUNK, 41, grow=0.08, t0=0.2, t1=0.225), "bb_rope")
        seat = [(-0.78, 3.8), (-0.56, 3.62), (-0.24, 3.5), (0.08, 3.52), (0.2, 3.72)]
        rows = []
        for (x, z), w in zip(seat, (0.34, 0.5, 0.48, 0.42, 0.22)):
            rows.append([Vector((x, w * math.cos(a), z - 0.3 * abs(math.cos(a)) ** 2.2 + 0.11 * math.sin(a))) for a in (TAU * j / 14 for j in range(14))])
        k.loft(rows, "bb_dark")
        k.tube([(0.16, 0, 3.56), (0.2, 0, 3.86)], [0.09, 0.07], "bb_dark", 8)
        D.ball(k, (0.21, 0, 3.92), 0.13, "bb_gold", 10, 7)
        # neckerchief
        k.tube([(0.98, 0, 2.36), (1.12, 0, 2.34), (1.24, 0, 2.32)], [0.74, 0.76, 0.66], "bb_blue", 18)
        for q in (-1, 1):
            leg(k, q * 0.46, [(0.36, 2.2), (0.5, 1.35), (0.5, 0.86), (0.62, 0.34)], [0.42, 0.25, 0.2, 0.17], (0.1, -1))
            leg(k, q * 0.44, [(-1.3, 3.0), (-1.76, 3.24), (-1.88, 3.78), (-2.06, 4.3)], [0.5, 0.34, 0.21, 0.17], (-0.35, 1))
        # tail, cracked like a whip
        tail = D.curve([Vector(p) for p in ((-1.6, 0, 3.52), (-1.66, 0, 3.98), (-1.38, 0, 4.36), (-0.98, 0, 4.4))], 14)
        k.tube(tail, [0.11 - 0.05 * i / (len(tail) - 1) for i in range(len(tail))], "bb_hide", 9)
        k.tube(D.curve([Vector(p) for p in ((-1.06, 0, 4.4), (-0.84, 0, 4.42), (-0.62, 0, 4.56), (-0.46, 0, 4.82))], 10), radii([0.07, 0.19, 0.17, 0.02], 10), "bb_dark", 10)

    def head(k):
        k.loft(along(SKULL, 19, power=2.3), "bb_hide")
        k.loft(along(MUZZLE, 13, power=2.4), "bb_nose")
        # a white blaze down the nose
        rows = []
        for x, w, z in ((0.24, 0.07, 0.515), (0.42, 0.17, 0.475), (0.66, 0.16, 0.39), (0.92, 0.14, 0.27), (1.06, 0.1, 0.235)):
            rows.append([Vector((x, -w, z - 0.09)), Vector((x, -w * 0.6, z + 0.03)), Vector((x, w * 0.6, z + 0.03)), Vector((x, w, z - 0.09))])
        k.loft(rows, "bb_cream")
        # the poll between his horns, and a curl of hair over his brow
        k.tube([(0.02, -0.4, 0.42), (0.02, 0, 0.48), (0.02, 0.4, 0.42)], [0.17, 0.2, 0.17], "bb_dark", 12)
        for y, tip in ((0.0, 0.5), (-0.17, 0.38), (0.17, 0.38)):
            k.tube(D.curve([Vector(p) for p in ((0.02, y, 0.58), (0.22, y * 1.1, 0.64), (tip, y * 0.9, 0.5))], 8), radii([0.13, 0.13, 0.03], 8), "bb_dark", 8)
        for q in (-1, 1):
            horn = D.curve([Vector(p) for p in ((0.02, q * 0.36, 0.42), (0.04, q * 0.78, 0.5), (0.16, q * 1.06, 0.76), (0.4, q * 1.08, 1.12))], 14)
            n = len(horn) - 1
            rad = [0.17 * (1 - 0.86 * (i / n) ** 1.5) for i in range(n + 1)]
            m = int(n * 0.7)
            k.tube(horn[:m + 1], rad[:m + 1], "bb_horn", 12)
            k.tube(horn[m:], [r * 1.03 for r in rad[m:]], "bb_tip", 12)
            # ears, under the horns
            P.ear(k, q, (-0.02, q * 0.42, 0.16), (-0.16, q * 1.06, 0.06), 0.36, "bb_hide", "bb_nose")
            # upper lid: a heavy brow that leans in to the nose, so that he means it
            k.tube(D.curve([Vector(p) for p in ((0.2, q * 0.5, 0.4), (0.42, q * 0.5, 0.39), (0.64, q * 0.4, 0.27))], 8), radii([0.05, 0.11, 0.06], 8), "bb_hide", 9)
            # nostrils, and the line of the mouth
            D.ball(k, (1.52, q * 0.19, -0.05), 0.075, "bb_nostril", 10, 6, 1.25)
            k.tube([(1.5, q * 0.2, -0.3), (1.32, q * 0.415, -0.27), (1.1, q * 0.4, -0.22)], 0.028, "bb_nostril", 6)
        ring = [(1.58 + 0.05 * math.cos(a), 0.15 * math.sin(a), -0.27 + 0.16 * math.cos(a)) for a in (TAU * i / 16 for i in range(16))]
        k.tube(ring, 0.04, "bb_gold", 7, closed=True)

    D.moved(s("Bull"), M, body)
    D.moved(s("Bull"), M @ HEAD, head)
    for q in (-1, 1):
        for part, at, r in (("Eyes", (0.43, q * 0.43, 0.2), 0.17), ("Pupils", (0.485, q * 0.505, 0.195), 0.115), ("Eyes", (0.535, q * 0.59, 0.245), 0.036)):
            D.moved(s(part), M @ HEAD, lambda k: D.ball(k, at, r, part, 12, 8, 1.1 if r > 0.1 else 1.0))


def flag(s):
    """A rodeo flag with a horseshoe and a swallow's tail, and the hat of who was on the bull."""
    k = s("Flag")
    k.tube([(POLE_X, 0, 8.4), (POLE_X, 0, 11.4), (POLE_X, 0, 13.45)], [0.13, 0.12, 0.11], "gate_v", 10)
    long, high, top, n = 2.7, 2.1, 13.05, 10
    def at(u, v, y=0.0):
        """u: 0 at the pole to 1, v: 0 at the top to 1."""
        return Vector((POLE_X - 0.08 - u * long, y + 0.3 * u * math.sin(u * 6.4), top - v * high + 0.16 * math.sin(u * 5.5)))
    for v0, v1, key in ((0.0, 0.14, "bb_gold"), (0.14, 0.86, "bb_red"), (0.86, 1.0, "bb_gold")):
        mid = [v0, v1] if key == "bb_gold" else [v0, 0.5, v1]
        for a, b in zip(mid, mid[1:]):
            end = lambda v: 1.0 - 0.3 * (1 - abs(v - 0.5) * 2)       # the notch
            rows = [[at(end(a) * i / n, a, -0.05), at(end(a) * i / n, a, 0.05), at(end(b) * i / n, b, 0.05), at(end(b) * i / n, b, -0.05)] for i in range(n + 1)]
            k.loft(rows, key)
    for side in (-1, 1):
        # a horseshoe, its ends up
        rows = []
        for i in range(17):
            a = -2.55 + 5.1 * i / 16
            u, v = 0.38 + math.sin(a) * 0.42 / long * (0.82 if abs(a) > 2.2 else 1.0), 0.5 + math.cos(a) * 0.5 / high
            du, dv, w = math.sin(a) / long, math.cos(a) / high, 0.11 + 0.03 * math.cos(a)
            p, q = (u - du * w, v - dv * w), (u + du * w, v + dv * w)
            rows.append([at(*p, side * 0.03), at(*p, side * 0.1), at(*q, side * 0.1), at(*q, side * 0.03)])
        k.loft(rows, "bb_white")
    # the hat
    M = T((POLE_X, 0, 13.35)) @ R(math.radians(-12), 4, "Y") @ Matrix.Scale(0.76, 4)
    N = 24
    def hat(kit):
        c, q = lambda i: math.cos(TAU * i / N), lambda i: math.sin(TAU * i / N)
        brim = lambda r, z, up: [Vector((c(i) * r * 1.12, q(i) * r * 0.98, z + up * abs(q(i)) ** 2.2)) for i in range(N)]
        crown = lambda rx, ry, z, dip=0.0: [Vector((c(i) * rx, q(i) * ry, z + dip * abs(q(i)) ** 1.5)) for i in range(N)]
        kit.loft([brim(0.5, 0.0, 0), brim(0.95, 0.02, 0.08), brim(1.24, 0.06, 0.34), brim(1.27, 0.13, 0.36), brim(0.95, 0.13, 0.1), brim(0.6, 0.13, 0)], "bb_hat")
        kit.loft([crown(0.72, 0.64, 0.08), crown(0.7, 0.62, 0.45), crown(0.64, 0.55, 0.8), crown(0.54, 0.45, 0.95, 0.14), crown(0.4, 0.25, 0.92, 0.1), crown(0.28, 0.06, 0.84)], "bb_hat")
        kit.loft([crown(0.75, 0.67, 0.13), crown(0.745, 0.665, 0.32)], "bb_red")
    D.moved(k, M, hat)


def BuckingBullsSign(s, rng):
    P.post(s, rng)
    P.arrow(s)
    P.words(s, (("BUCKING", 1.3, 0.14, "ps_red", 1.42), ("BULLS", 1.3, -1.46, "ps_ink", 1.42)))
    bull(s)
    flag(s)


PLAIN = {"Eyes": (255, 253, 248), "Pupils": (38, 28, 34)}
PACK = D.Pack("BuckingBullsSign", {"bucking_bulls_sign": {"BuckingBullsSign": BuckingBullsSign}}, {"BuckingBullsSign": (17.4, 4.6, 15.6)}, {}, PLAIN,
              {"Arrow": 1.0, "Letters": 0.5, "Bull": 2.5}, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def previews(pack):
    r = math.radians
    D.scene((1500, 1300))
    pack.load({"BuckingBullsSign": (0, 0, 0)})
    D.shot("bucking_bulls_sign_front", (1.5, -33, 6.4), (1.7, 0, 7.4), 50)
    D.shot("bucking_bulls_sign_face", (9.5, -9.5, 13.2), (0.3, 0, 12.3), 62)
    D.scene((1500, 1100))
    pack.load({"BuckingBullsSign": [(-9.2, 0, r(-14)), (9.2, 0, r(194))]})
    D.shot("bucking_bulls_sign_top", (0, -50, 12.2), (0, 0, 10.4), 62)


if __name__ == "__main__":
    PACK.main(previews)
