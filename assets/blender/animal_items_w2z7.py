"""What the five animals of World 2's zone 7 (Bone Canyon) give, all in ONE file: two eggs, a shed skin, a tooth and a spike.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z7.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z7.py --draft      # small quick bake into /tmp/goods_w2z7
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z7.glb and assets/textures/animal_items_w2z7.png. A pack like animal_items.py, whose
export it uses. Heads and bodies are sculpted with the tools of animal_items_w2z2.py: one smooth skin over soft shapes.
The skulls are the lofts of assets/blender/<species>.py, a little wider, in each animal's first colour; eyes, claws and
small limbs come from animal_items_w2z3.py.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_fur as F  # noqa: E402
import animal_items_w2z2 as S  # noqa: E402
import animal_items_w2z3 as D  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import Trunk  # noqa: E402

TAU = math.tau
sol, curve, ball, blob = A.sol, A.curve, A.ball, A.blob
smin, step, mix, cone_, oval_ = Z.smin, Z.smoothstep, Z.mix, Z.sd_roundcone, Z.sd_ellipsoid
join, touch, flat, col = S.join, S.touch, S.flat, S.col

PAINTS = {
    "w7_orange": sol((206, 84, 30), (240, 124, 50)),
    "w7_yellow": sol((236, 180, 34), (255, 216, 74)),
    "w7_feather": S.hair((160, 100, 60), (204, 144, 96)),
    "w7_feather_d": S.hair((78, 50, 38), (118, 80, 58)),
    "w7_feather_l": S.hair((222, 210, 180), (250, 242, 220)),
    "w7_line": sol((58, 38, 30), (72, 48, 38)),
    "w7_raptoregg": ("blotch", dict(c0=(132, 200, 194), c1=(168, 222, 210), scale=1.3, at=0.5, soft=0.3)),
    "w7_domeegg": ("blotch", dict(c0=(255, 246, 226), c1=(250, 234, 206), scale=1.5, at=0.5, soft=0.3)),
    "w7_spike": sol((150, 132, 104), (214, 198, 166)),
    "w7_cushion": sol((176, 52, 44), (214, 84, 66), 2),
    "w7_ivory": sol((236, 220, 184), (255, 248, 226)),
    "w7_wood": sol((108, 68, 42), (150, 100, 62), 2),
    "w7_cord": sol((64, 44, 36), (96, 68, 52), 4),
    "w7_stick": sol((126, 78, 44), (172, 114, 68), 1.8),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.12, edge_r=0.03) for key in PAINTS})
B.FINISH["w7_line"] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def start(k):
    """Both colour layers have to be there before the first shape."""
    D.ready(k)
    if not k.bm.verts.layers.float_vector.get("tint"):
        k.bm.verts.layers.float_vector.new("tint")


class Path:
    """A round, bending body along (x, y, z, radius); `sdf` is its distance, `along` counts the stations 0, 1, 2 ..."""

    def __init__(self, stations, per=5):
        self.per = per
        self.pts = np.array([tuple(p) for p in curve([s[:3] for s in stations], per)])
        r = curve([(s[3], 0, 0) for s in stations], per)
        self.rad = np.array([max(p.x, 0.005) for p in r])

    def sdf(self, P):
        return Z.sd_polyline(P, self.pts, self.rad, 0.5)[0]

    def along(self, P):
        _, i, t = Z.sd_polyline(P, self.pts, self.rad, 0.5)
        return (i + t) / self.per

    def far(self, P):
        """How far along the line, in studs."""
        _, i, t = Z.sd_polyline(P, self.pts, self.rad, 0.5)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.pts, axis=0), axis=1))])
        return L[i] + t * (L[i + 1] - L[i])


class Head:
    """A head in its own space: (x to its side, a forward from the back of the skull, b up), as in the species' scripts.
    `yaw` -90 looks to the front."""

    def __init__(self, at, yaw, pitch, size, roll=0.0):
        self.M, self.size = D.pose(at, yaw, pitch, roll, size), size
        self.into = S.into(self.M)[0]

    def loc(self, P):
        return self.into(P)[:, [1, 0, 2]]

    def out(self, x, a, b):
        return self.M @ Vector((a, x, b))

    def way(self, x, a, b):
        return (self.M.to_3x3() @ Vector((a, x, b))).normalized()

    def side(self, face, s, a, b, lift=0.0):
        """The point on the side (s = -1 or 1) of the face at (a, b), in the world."""
        p = touch(face, (s * 0.9, a, b), (-s, 0, 0), lift)
        assert abs(p.x) < 0.9 and p.x * s > 0, ("the head is not there", a, b)
        return self.out(*p)

    def mouth(self, k, face, pts, r, key="w7_line", lift=0.008):
        """One line round the snout, from corner to corner of the mouth: `pts` (a, b) from one corner forward; the last is the tip."""
        left = [self.side(face, -1, a, b, lift) for a, b in pts[:-1]]
        right = [self.side(face, 1, a, b, lift) for a, b in pts[:-1]]
        tip = self.out(*touch(face, (0, pts[-1][0] + 0.3, pts[-1][1]), (0, -1, 0), lift))
        S.line(k, left + [tip] + right[::-1], r, key)

    def eyes(self, k, face, a, b, r, lid, out=(1, 0.4, 0.05), sink=0.3, iris="z3_amber"):
        for s in (-1, 1):
            d = self.way(s * out[0], *out[1:])
            D.eye(k, self.side(face, s, a, b) - d * r * sink, d, r, iris, up=self.way(0, 0, 1), lid=lid)

    def nostrils(self, k, face, a, b, r, long=1.5, key="z3_ink"):
        for s in (-1, 1):
            p = self.side(face, s, a, b)
            R = Matrix((self.way(0, 1, 0.3), self.way(0, -0.3, 1), self.way(s, 0, 0))).transposed().to_4x4()
            ball(k, 1.0, None, key, 10, 6, M=Matrix.Translation(p) @ R @ Matrix.Diagonal((r * long, r * 0.75, r * 0.4, 1)))


def loft(stations, wide=1.0, high=1.0):
    """A skull from a species' script, `wide` and `high` times as big across."""
    t = Trunk([(s[0], s[1], s[2] * wide, s[3] * high, s[4] * high, *s[5:]) for s in stations])
    return t


def tinted(k, pts, radii, rgb, sides=10, per=4):
    """A finger, toe or thin limb: a round tube in one colour (or rgb(point)), closed round at both ends."""
    pts = curve(pts, per)
    n = len(pts) - 1
    r = [p.x for p in curve([(q, 0, 0) for q in radii], per)]
    d0, d1 = (pts[0] - pts[1]).normalized(), (pts[-1] - pts[-2]).normalized()
    pts = [pts[0] + d0 * r[0] * 0.7] + pts + [pts[-1] + d1 * r[-1] * 0.4, pts[-1] + d1 * r[-1] * 0.75]
    r = [r[0] * 0.5] + r + [r[-1] * 0.85, r[-1] * 0.4]
    return D.tint(k, D.tube(k, pts, r, sides), rgb)


def ring_(r, M, n=24):
    return [M @ Vector((math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, 0)) for i in range(n)]


def claw(k, pts, r, key="z3_claw", sides=8, per=3):
    """A curved claw from its root to a blunt point."""
    pts = curve(pts, per)
    n = len(pts) - 1
    k.tube(pts, [max(r * (1 - (i / n) ** 1.7), r * 0.14) for i in range(n + 1)], key, sides)


def rgb8(c):
    return tuple(255 * v for v in c)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

RAPTOR = dict(hide=col(190, 138, 102), back=col(150, 94, 70), belly=col(238, 218, 184), band=col(120, 68, 52), mask=col(98, 54, 44), lid=(142, 84, 66), limb=(166, 114, 86))


# Skulls, as in the species' scripts: (a, b of the middle line, half width, height over it, depth under it, squareness)
RAPTOR_SKULL = [(-0.06, 0.05, 0.085, 0.08, 0.1), (0.05, 0.05, 0.14, 0.115, 0.16, 2.3), (0.17, 0.045, 0.164, 0.13, 0.17, 2.5), (0.28, 0.035, 0.154, 0.13, 0.165, 2.5),
    (0.39, 0.02, 0.135, 0.14, 0.155, 2.4), (0.48, 0.01, 0.115, 0.134, 0.145, 2.4), (0.62, 0.0, 0.1, 0.122, 0.13, 2.5), (0.78, 0.0, 0.092, 0.112, 0.115, 2.5),
    (0.92, -0.002, 0.086, 0.106, 0.1, 2.3), (1.0, -0.01, 0.067, 0.082, 0.085), (1.045, -0.02, 0.035, 0.042, 0.05)]
RAPTOR_JAW = [(0.06, -0.11, 0.09, 0.05, 0.06), (0.25, -0.12, 0.118, 0.06, 0.095), (0.45, -0.12, 0.108, 0.05, 0.095), (0.7, -0.11, 0.09, 0.04, 0.09),
    (0.9, -0.1, 0.077, 0.04, 0.085), (0.98, -0.095, 0.058, 0.03, 0.07), (1.02, -0.095, 0.03, 0.02, 0.036)]


def velociraptor_egg(k, rng):
    """The goalkeeper: crouched wide behind the egg, both hands on it, nothing gets past."""
    c = RAPTOR
    start(k)
    A.egg(k, 1.5, "w7_raptoregg", Matrix.Translation((0, -0.42, 0)), 32, 20)
    head = Head((0.13, 0.36, 1.88), -124, -10, 1.26)
    skull, jaw = loft(RAPTOR_SKULL, 1.3, 1.2), loft(RAPTOR_JAW, 1.3, 1.15)

    def face(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        d = smin(skull(H), jaw(H), 0.03)
        brow = cone_(m, (0.185, 0.17, 0.14), (0.1, 0.5, 0.085), 0.05, 0.03)
        return smin(d, brow, 0.045)
    spine = Path([(1.2, 1.62, 1.98, 0.052), (0.86, 1.4, 1.62, 0.095), (0.48, 1.16, 1.25, 0.19), (0.14, 0.92, 1.0, 0.36), (0.0, 0.62, 1.02, 0.38), (0.0, 0.42, 1.18, 0.31), (0.05, 0.42, 1.46, 0.2), (0.12, 0.44, 1.7, 0.16), (0.12, 0.34, 1.88, 0.15)])
    legs = [Path([(s * 0.2, 0.85, 0.95, 0.3), (s * 0.62, 0.42, 0.86, 0.23), (s * 0.94, 0.14, 0.74, 0.13), (s * 0.86, 0.42, 0.36, 0.085), (s * 0.92, 0.12, 0.1, 0.085)]) for s in (-1, 1)]
    arms = [Path([(s * 0.18, 0.4, 1.2, 0.17), (s * 0.62, 0.36, 1.2, 0.1), (s * 0.8, 0.0, 1.0, 0.075), (s * 0.63, -0.4, 0.94, 0.07)]) for s in (-1, 1)]

    def body(P):
        d = spine.sdf(P)
        for q in legs:
            d = smin(d, q.sdf(P), 0.12)
        for q in arms:
            d = smin(d, q.sdf(P), 0.07)
        return smin(d, face(head.loc(P)) * head.size, 0.07)

    def paint(P, N):
        H = head.loc(P)
        _, a, b = H.T
        s = spine.along(P)
        limb = step(0.0, 0.08, spine.sdf(P))
        up = N[:, 2]
        k_ = mix(flat(P, c["hide"]), c["back"], step(0.1, 0.95, up) * (1 - limb))
        k_ = mix(k_, c["belly"], step(-0.1, -0.7, up - 0.5 * N[:, 1] * 0 + 0.4 * N[:, 1] * (s > 3.6)) * (1 - limb))
        band = step(0.4, 0.62, 0.5 + 0.5 * np.cos(spine.far(P) * TAU / 0.3 + 2)) * step(-0.75, -0.2, up) * (s < 4.4) * (1 - limb)
        k_ = mix(k_, c["band"], 0.6 * band)
        k_ = mix(k_, c["back"], 0.7 * step(0.5, 0.15, P[:, 2]))
        h = (b + 0.04) / 0.16
        f = mix(flat(P, c["hide"]), c["back"], step(0.2, 1.1, h))
        f = mix(f, c["belly"], step(-0.1, -0.7, h))
        m = np.exp(-((b - 0.055 + 0.12 * np.maximum(a - 0.3, 0)) / 0.07) ** 4) * step(0.72, 0.5, a) * step(-0.12, 0.1, a)
        f = mix(f, c["mask"], 0.85 * m)
        return mix(k_, f, step(0.14, 0.02, face(H)) * step(-0.16, 0.0, a))
    S.sculpt(k, body, (-1.35, -0.75, -0.1), (1.45, 1.85, 2.4), 0.047, paint, 0.42, lambda P: np.maximum(0.55 * step(0.1, 0.0, face(head.loc(P))), 0.3 * (spine.along(P) < 2.2)))
    head.eyes(k, face, 0.27, 0.06, 0.112, c["lid"], (1, 0.5, 0.0), 0.2, "w7_orange")
    head.mouth(k, face, [(0.22, -0.155), (0.4, -0.15), (0.6, -0.12), (0.8, -0.092), (0.94, -0.082), (1.0, -0.08)], 0.014)
    head.nostrils(k, face, 0.94, 0.045, 0.024)
    for s in (-1, 1):
        w = Vector((s * 0.63, -0.4, 0.94))
        for dz, L in ((0.09, 0.22), (0.0, 0.28), (-0.09, 0.24)):  # three fingers round the egg
            a = w + Vector((0, -0.02, dz * 0.5))
            e = a + Vector((-s * 0.1, -L, dz * 1.1))
            tinted(k, [a, a.lerp(e, 0.5) + Vector((s * 0.035, 0, 0)), e], (0.045, 0.043, 0.036), c["limb"], 8, 3)
            claw(k, [e + Vector((s * 0.01, 0.02, 0)), e + Vector((-s * 0.06, -0.09, 0.0)), e + Vector((-s * 0.15, -0.13, -0.03))], 0.034)
        f = Vector((s * 0.92, 0.12, 0))
        for d in (4, 30):  # two toes on the ground
            q = math.radians(-90 + s * d)
            D.toe(k, f, -90 + s * d, 0.3, 0.06, c["limb"])
        a = f + Vector((-s * 0.06, 0, 0.1))  # and the third held up, with the sickle
        e = a + Vector((-s * 0.04, -0.17, 0.12))
        tinted(k, [a, e], (0.06, 0.06), c["limb"], 8, 2)
        claw(k, [e + Vector((0, 0.02, -0.02)), e + Vector((0, -0.05, 0.13)), e + Vector((0, -0.19, 0.17)), e + Vector((0, -0.31, 0.03))], 0.062, sides=10)


PTERO = dict(hide=col(164, 104, 64), back=col(98, 58, 40), belly=col(216, 170, 116), crest=col(200, 42, 40), wing=col(184, 104, 58), dark=col(48, 34, 38), lid=(150, 60, 48))
PTERO_UPPER = [(-0.12, -0.02, 0.1, 0.2, 0.2), (0.15, -0.03, 0.2, 0.34, 0.3), (0.42, -0.08, 0.215, 0.35, 0.32), (0.85, -0.17, 0.18, 0.28, 0.23), (1.3, -0.235, 0.145, 0.262, 0.16),
    (2.0, -0.27, 0.105, 0.2, 0.11), (2.7, -0.28, 0.068, 0.117, 0.06), (3.12, -0.278, 0.04, 0.05, 0.03), (3.32, -0.268, 0.014, 0.014, 0.014)]
PTERO_LOWER = [(0.12, -0.38, 0.13, 0.1, 0.2), (0.6, -0.41, 0.175, 0.1, 0.27), (1.0, -0.43, 0.15, 0.1, 0.28), (1.4, -0.43, 0.12, 0.1, 0.26),
    (2.0, -0.405, 0.085, 0.07, 0.17), (2.7, -0.35, 0.052, 0.04, 0.085), (3.02, -0.32, 0.034, 0.03, 0.045), (3.14, -0.308, 0.014, 0.014, 0.014)]
PTERO_CREST = [(-1.86, 1.04, 0.022, 0.03, 0.03), (-1.68, 0.96, 0.032, 0.09, 0.09), (-1.3, 0.8, 0.042, 0.15, 0.15), (-0.8, 0.62, 0.055, 0.185, 0.185),
    (-0.35, 0.44, 0.075, 0.2, 0.2), (0.02, 0.25, 0.11, 0.2, 0.2), (0.45, 0.02, 0.1, 0.18, 0.15)]


def pteranodon_skin(k, rng):
    """Its empty skin, put up as an umbrella: the wings are the roof, the neck is pulled over the stick, the head is the handle."""
    c = PTERO
    start(k)

    def short(rows):  # the same head with a shorter beak and crest
        return [(0.85 + (a - 0.85) * 0.62 if a > 0.85 else a * 0.8 if a < 0 else a, b, *q) for a, b, *q in rows]
    upper, lower, crest = loft(short(PTERO_UPPER), 1.35, 1.1), loft(short(PTERO_LOWER), 1.35, 0.92), loft(short(PTERO_CREST), 1.7, 1.15)
    head = Head((0.4, -0.42, 0.86), -152, 13, 0.64)

    def face(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        d = smin(upper(H), lower(H), 0.03)
        d = smin(d, cone_(m, (0.2, 0.05, 0.11), (0.16, 0.62, 0.03), 0.07, 0.04), 0.08)
        return smin(d, crest(H), 0.07)
    neck = Path([(-0.1, 0.14, 1.36, 0.108), (-0.11, 0.14, 1.26, 0.112), (-0.11, 0.14, 1.12, 0.118), (-0.1, 0.14, 0.9, 0.125), (-0.12, 0.13, 0.55, 0.13), (0.02, 0.1, 0.24, 0.14), (0.32, 0.04, 0.15, 0.15), (0.58, -0.12, 0.34, 0.15), (0.56, -0.3, 0.6, 0.165), (0.42, -0.4, 0.76, 0.15)])

    def wrinkled(P):  # an empty sleeve sags in broad folds
        f = neck.far(P)
        return neck.sdf(P) - 0.011 * np.sin(f * 26) * step(0.0, 0.2, f) * step(2.0, 1.6, f)

    def whole(P):
        return smin(wrinkled(P), face(head.loc(P)) * head.size, 0.06)

    def paint(P, N):
        x, a, b = head.loc(P).T
        H = np.stack([x, a, b], 1)
        n = mix(flat(P, c["hide"]), c["belly"], 0.75 * step(0.15, -0.8, N[:, 2] + 0.6 * N[:, 1]))
        n = mix(n, c["belly"], step(1.3, 1.42, P[:, 2]))
        f = mix(flat(P, c["hide"]), c["back"], 0.6 * step(0.0, 0.3, b))
        f = mix(f, c["belly"], step(-0.12, -0.36, b))
        f = mix(f, c["crest"], step(-0.24, -0.06, b + 0.12 * np.abs(a - 0.35)) * step(-0.25, 0.0, a))  # red round the eyes
        g = mix(flat(P, c["crest"]), c["dark"], 0.95 * step(1.5, 2.15, a))
        f = mix(f, g, step(0.8, 1.05, a + 0.35 * (b + 0.3)))
        s, v, _, R = crest.coords(H)
        u, v = s / crest.L[-1], v / np.maximum(R[:, 1], 0.02)
        r = mix(flat(P, c["crest"]), c["dark"], 0.95 * np.maximum(step(0.3, 0.08, u), step(0.35, 0.95, v) * step(1.0, 0.6, u)))
        f = mix(f, r, step(0.05, 0.0, crest(H)) * step(0.4, 0.15, a) * step(-0.06, 0.06, b + 0.3 * np.minimum(a, 0)))
        return mix(n, f, step(0.09, 0.02, face(H)) * np.maximum(step(-0.5, -0.3, b + np.maximum(0.2 - a, 0) * 0.5), step(0.55, 0.8, a)))
    S.sculpt(k, whole, (-1.35, -1.25, -0.1), (1.45, 0.9, 1.75), 0.041, paint, 0.6, lambda P: 0.6 * step(0.1, 0.0, face(head.loc(P))))
    head.eyes(k, face, 0.3, -0.1, 0.1, c["lid"], (1, 0.35, 0.05), 0.25, "w7_yellow")
    head.mouth(k, face, [(0.46, -0.4), (0.7, -0.365), (1.1, -0.365), (1.5, -0.36), (1.9, -0.33), (2.1, -0.305), (2.25, -0.29)], 0.015, lift=0.014)
    head.nostrils(k, face, 1.12, -0.17, 0.02, 2.4)
    # the sleeve's open end, turned over like a sock
    cuff = [(0.07, 0.0), (0.105, -0.02), (0.125, -0.12), (0.165, -0.15), (0.185, -0.11), (0.178, 0.0), (0.15, 0.055), (0.11, 0.06), (0.075, 0.035)]
    vs = k.lathe(cuff, 18, "z3_hide", M=Matrix.Translation((-0.095, 0.135, 1.42)) @ Matrix.Rotation(math.radians(6), 4, "Y"), closed=True)
    D.tint(k, vs, rgb8(c["belly"]))
    # the stick, and the roof with its eight finger bones
    top = 2.52
    tilt = Matrix.Translation((0, 0, 1.9)) @ Matrix.Rotation(math.radians(-13), 4, "X") @ Matrix.Translation((0.03, 0.05, -1.9))  # held a little back, off the face
    k.tube([(-0.1, 0.14, 1.2), (-0.03, 0.05, 1.9), tuple(tilt @ Vector((0, 0, top - 0.02)))], [0.062, 0.06, 0.055], "w7_stick", 10)
    ribs, per, rows = 8, 6, 9

    def roof(t, f, lift=0.0):
        """The point at angle t (in ribs) and f of the way out."""
        q = TAU * (t + 0.5) / ribs
        near = abs((t + 0.5) % 1.0 - 0.5) * 2  # 1 on a bone, 0 between two
        near = 1 - (1 - near) ** 1.0
        sag = 1 - (2 * abs((t % 1.0) - 0.5)) ** 2  # 0 on a bone, 1 between two
        reach = f * (1 - 0.17 * sag * f ** 3)
        x, y = 1.24 * math.cos(q) * reach, 1.1 * math.sin(q) * reach
        z = top - 0.78 * reach ** 2.1 - 0.05 * sag * f + lift
        return tilt @ Vector((x, y, z)), sag
    rings, tone = [], []
    fs = [i / rows for i in range(1, rows + 1)]
    for f, lift in [(0.02, 0.0)] + [(f, 0.0) for f in fs] + [(f * 0.985, -0.045) for f in reversed(fs)] + [(0.02, -0.045)]:
        ring = []
        for j in range(ribs * per):
            p, sag = roof(j / per, f, lift)
            ring.append(p)
            q = mix(c["back"], c["hide"], float(step(0.1, 0.45, f)))
            q = mix(q, c["wing"], 0.85 * sag * float(step(0.3, 0.85, f)))
            q = mix(q, c["back"], 0.5 * float(step(0.9, 1.0, f)))
            tone.append(rgb8(q if lift == 0 else mix(q, c["back"], 0.12)))
        rings.append(ring)
    for v, q in zip(k.loft(rings, "z3_hide"), tone):
        D.draw(k, v, q)
    for i in range(ribs):
        line = [roof(i, f, 0.012)[0] for f in (0.05, 0.2, 0.4, 0.6, 0.8, 0.97)]
        tinted(k, line, (0.03, 0.036, 0.036, 0.034, 0.03, 0.028), rgb8(c["back"]), 7, 2)
        d = (line[-1] - line[-2]).normalized()
        claw(k, [line[-1], line[-1] + d * 0.07, line[-1] + d * 0.12 - Vector((0, 0, 0.05))], 0.032, sides=7, per=2)
    claw(k, [tilt @ Vector((0, 0, top + z)) for z in (-0.06, 0.08, 0.2)], 0.07, "w7_stick", 9)


PACHY = dict(hide=col(190, 154, 98), back=col(138, 106, 66), belly=col(230, 208, 162), band=col(92, 66, 44), dome=col(208, 166, 122), beak=col(108, 80, 64), lid=(98, 70, 48), limb=(164, 130, 84), face=col(112, 80, 52))
PACHY_FACE = [(0.0, 0.02, 0.24, 0.16, 0.3), (0.25, 0.0, 0.37, 0.24, 0.36), (0.6, -0.02, 0.4, 0.26, 0.35), (0.85, -0.04, 0.345, 0.26, 0.3), (1.1, -0.07, 0.255, 0.23, 0.26),
    (1.35, -0.11, 0.185, 0.17, 0.21), (1.55, -0.15, 0.15, 0.12, 0.19, 2.2), (1.66, -0.18, 0.135, 0.115, 0.18, 2.3), (1.725, -0.21, 0.11, 0.09, 0.15, 2.1), (1.765, -0.24, 0.055, 0.045, 0.08)]
PACHY_DOME = [(0.08, 0.1, 0.2, 0.15, 0.1), (0.15, 0.1, 0.33, 0.35, 0.2), (0.3, 0.1, 0.42, 0.51, 0.2), (0.52, 0.1, 0.44, 0.57, 0.2), (0.76, 0.1, 0.395, 0.48, 0.2),
    (1.02, 0.07, 0.28, 0.33, 0.2), (1.25, 0.01, 0.17, 0.19, 0.15), (1.42, -0.03, 0.08, 0.07, 0.08)]
# The few blunt spikes of one side: root (x, a, b), direction, length, radius
PACHY_SPIKES = [((0.17, 0.06, 0.4), (0.35, -0.8, 0.75), 0.36, 0.1), ((0.34, 0.1, 0.24), (0.75, -0.7, 0.5), 0.42, 0.12), ((0.42, 0.22, 0.06), (0.95, -0.5, 0.2), 0.34, 0.11), ((0.44, 0.46, 0.08), (1.0, -0.2, 0.35), 0.19, 0.085)]


def pachycephalosaurus_egg(k, rng):
    """That big round dome has to be good for something: it sits very still and balances the egg on its head."""
    c = PACHY
    start(k)
    head = Head((0.2, 0.3, 1.12), -118, 4, 0.9)
    snub = [(0.9 + (a - 0.9) * 0.82 if a > 0.9 else a, b, *q) for a, b, *q in PACHY_FACE]
    skull, dome = loft(snub, 1.14, 1.0), loft(PACHY_DOME, 1.18, 1.3)

    def face(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        d = smin(skull(H), cone_(H * (0.9, 1, 1.05), (0, 0.4, -0.42), (0, 1.4, -0.42), 0.25, 0.1), 0.05)
        d = smin(d, oval_(m, (0.25, 0.62, -0.22), (0.18, 0.34, 0.13)), 0.08)
        d = smin(d, dome(H), 0.05)
        return smin(d, oval_(m, (0.34, 0.76, 0.2), (0.13, 0.27, 0.07)), 0.06)
    spine = Path([(1.12, 0.3, 0.1, 0.06), (1.02, 0.62, 0.15, 0.12), (0.62, 0.82, 0.26, 0.25), (0.12, 0.5, 0.5, 0.46), (0.0, 0.16, 0.66, 0.45), (0.05, 0.12, 0.9, 0.36), (0.14, 0.24, 1.1, 0.3)])
    legs = [Path([(s * 0.34, 0.2, 0.36, 0.27), (s * 0.62, -0.26, 0.38, 0.21), (s * 0.68, -0.36, 0.19, 0.135), (s * 0.7, -0.44, 0.1, 0.11)]) for s in (-1, 1)]
    arms = [Path([(s * 0.3, 0.02, 0.84, 0.13), (s * 0.66, -0.12, 0.76, 0.09), (s * 0.94, -0.34, 0.9, 0.072)]) for s in (-1, 1)]

    def whole(P):
        d = spine.sdf(P)
        for q in legs:
            d = smin(d, q.sdf(P), 0.1)
        for q in arms:
            d = smin(d, q.sdf(P), 0.07)
        return smin(d, face(head.loc(P)) * head.size, 0.09)

    def paint(P, N):
        x, a, b = head.loc(P).T
        limb = step(0.0, 0.08, spine.sdf(P))
        front = -N[:, 1] - 0.3 * np.abs(N[:, 0])
        n = mix(flat(P, c["hide"]), c["back"], step(0.2, -0.8, front) * (1 - limb))
        n = mix(n, c["belly"], step(0.35, 0.8, front) * (1 - limb) * step(0.34, 0.2, np.abs(P[:, 0] - 0.02)) * step(1.35, 1.1, P[:, 2]))
        band = step(0.4, 0.62, 0.5 + 0.5 * np.cos(spine.far(P) * TAU / 0.46)) * (spine.along(P) < 2.6) * step(-0.6, -0.1, N[:, 2])
        n = mix(n, c["band"], 0.8 * band * (1 - limb))
        n = mix(n, c["back"], 0.6 * step(0.3, 0.1, P[:, 2]) * limb)
        f = mix(flat(P, c["face"]), c["belly"], step(-0.18, -0.42, b))
        at = np.interp(a, [-0.3, 0.1, 0.5, 0.78, 1.1, 1.45], [-0.18, -0.09, 0.0, 0.02, -0.03, -0.08])
        f = mix(f, c["band"], 0.7 * step(0.13, 0.06, np.abs(b - at)) * step(-0.2, 0.2, a) * step(1.4, 1.0, a))
        edge = np.interp(a, [0.0, 0.2, 0.5, 0.75, 1.0, 1.25, 1.4], [0.24, 0.24, 0.27, 0.3, 0.27, 0.17, 0.1])
        bald = step(-0.03, 0.03, b - edge) * step(1.3, 1.2, a + 0.6 * np.abs(x))
        f = mix(f, c["band"], 0.45 * np.clip(4 * bald * (1 - bald), 0, 1))
        f = mix(f, mix(flat(P, c["dome"]), col(232, 204, 164), step(0.4, 0.62, b + 0.1 * np.sin(5 * a + 3 * x))), bald)
        f = mix(f, c["beak"], step(1.36, 1.42, a))
        return mix(n, f, step(0.14, 0.02, face(head.loc(P))) * step(-0.15, 0.1, a))
    S.sculpt(k, whole, (-1.25, -1.45, -0.1), (1.35, 1.3, 2.2), 0.049, paint, 0.475, lambda P: 0.42 * step(0.1, 0.0, face(head.loc(P))) + 0.3 * step(0.12, 0.05, np.abs(head.loc(P)[:, 2] - 0.27)) * step(0.1, 0.0, face(head.loc(P))))
    head.eyes(k, face, 0.8, 0.06, 0.125, c["lid"], (1, 0.55, 0.35), 0.25)
    head.mouth(k, face, [(0.92, -0.34), (1.1, -0.295), (1.3, -0.285), (1.46, -0.31), (1.58, -0.33)], 0.017, lift=0.012)
    head.nostrils(k, face, 1.46, -0.11, 0.026, 1.3)
    for s in (-1, 1):
        for (x, a, b), way, L, q in PACHY_SPIKES:
            d = Vector(way).normalized()
            pts = [head.out(s * (x + d.x * L * t), a + d.y * L * t, b + d.z * L * t + 0.1 * L * t * t) for t in (-0.3, 0.2, 0.6, 1.0)]
            k.tube(pts, [q * head.size * f for f in (1.0, 0.92, 0.55, 0.08)], "w7_spike", 11)
        for i in range(5):  # little five-fingered hands, held out like a tightrope walker's
            w = Vector((s * 0.97, -0.37, 0.92))
            t = math.radians(-64 + 32 * i)
            d = Vector((s * math.cos(t), -math.sin(t) * 0.9 - 0.25, 0.25)).normalized()
            tinted(k, [w, w + d * 0.08, w + d * (0.17 if i in (0, 4) else 0.2)], (0.045, 0.042, 0.034), c["limb"], 6, 2)
        for d in (-26, 0, 26):
            D.toe(k, (s * 0.7, -0.46), -90 + s * 8 + d, 0.27 if d else 0.32, 0.085, c["limb"])
    # the cushion, and the egg on it
    top = head.out(0, 0.52, 0.84)
    lean = Matrix.Rotation(math.radians(-5), 4, "Y")
    M = Matrix.Translation(top) @ lean
    k.tube(ring_(0.2, M @ Matrix.Translation((0, 0, 0.03)), 22), 0.08, "w7_cushion", 8, closed=True)
    A.egg(k, 1.0, "w7_domeegg", M @ Matrix.Translation((0, 0, 0.02)), 24, 14)


UTAH = dict(hide=col(180, 118, 76), back=col(116, 74, 52), belly=col(236, 226, 200), band=col(58, 42, 40), snout=col(104, 114, 136), chin=col(160, 164, 170), lid=(84, 84, 96), mouth=(120, 40, 40), tongue=(206, 104, 100))


def utahraptor_tooth(k, rng):
    """A bust of the biggest raptor of all, wearing its own milk tooth on a cord, as proud as a champion of his medal."""
    c = UTAH
    start(k)
    head = Head((0.2, 0.2, 2.02), -130, 2, 0.66)
    gape = math.radians(15)

    def lowered(H):  # the lower jaw's own space: swung down about its joint
        a, b = H[:, 1] - 0.18, H[:, 2] + 0.28
        return np.stack([H[:, 0], 0.18 + a * math.cos(gape) - b * math.sin(gape), -0.28 + a * math.sin(gape) + b * math.cos(gape)], 1)

    def upper(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        f = np.array((0.84, 1, 1))
        d = smin(oval_(m, (0, 0.4, 0.04), (0.38, 0.5, 0.34)), cone_(m / f, (0, 0.72, 0.05), (0, 1.5, 0.0), 0.33, 0.24) * 0.86, 0.14)
        d = smin(d, Z.sd_roundbox(m, (0, 1.56, -0.03), (0.205, 0.37, 0.225), 0.14), 0.1)
        d = smin(d, cone_(m, (0.24, 0.8, 0.29), (0.14, 1.25, 0.22), 0.07, 0.04), 0.05)
        d = smin(d, cone_(m, (0.34, 0.3, 0.29), (0.28, 0.88, 0.33), 0.095, 0.075), 0.05)
        d = smin(d, cone_(m, (0.29, 0.34, -0.14), (0.19, 1.0, -0.13), 0.14, 0.1), 0.1)
        return smin(d, cone_(m, (0.17, 0.9, -0.14), (0.12, 1.75, -0.15), 0.08, 0.08), 0.06)

    def lower(H):
        q = lowered(H)
        m = np.stack([np.abs(q[:, 0]), q[:, 1], q[:, 2]], 1)
        d = smin(cone_(m, (0.2, 0.34, -0.47), (0.11, 1.62, -0.4), 0.2, 0.13), oval_(m, (0, 1.68, -0.41), (0.2, 0.25, 0.145)), 0.08)
        return smin(d, oval_(m, (0, 1.0, -0.5), (0.17, 0.75, 0.13)), 0.05)

    def muscle(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        return oval_(m, (0.27, 0.22, -0.3), (0.19, 0.28, 0.36))

    def face(H):
        return smin(smin(upper(H), muscle(H), 0.12), smin(lower(H), muscle(H), 0.06), 0.015)
    neck = Path([(0.0, 0.2, 0.62, 0.6), (0.0, 0.34, 1.05, 0.5), (0.06, 0.4, 1.5, 0.4), (0.18, 0.32, 1.86, 0.33), (0.18, 0.18, 1.98, 0.3)])

    def trunk(P):
        m = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        d = smin(neck.sdf(P), oval_(P, (0, 0.14, 0.5), (0.72, 0.6, 0.62)), 0.2)
        d = smin(d, oval_(m, (0.62, 0.16, 0.56), (0.3, 0.36, 0.4)), 0.15)
        return np.maximum(d, 0.2 - P[:, 2])

    def whole(P):
        return smin(trunk(P), face(head.loc(P)) * head.size, 0.09)

    def paint(P, N):
        x, a, b = head.loc(P).T
        front = -N[:, 1] - 0.15 * np.abs(N[:, 0])
        n = mix(flat(P, c["hide"]), c["back"], step(0.1, -0.7, front))
        n = mix(n, c["belly"], step(0.25, 0.8, front + 0.15 * (P[:, 0] < 0)) * step(0.62, 0.35, np.abs(P[:, 0])))
        bar = step(0.42, 0.62, 0.5 + 0.5 * np.cos((P[:, 2] - 0.35 * P[:, 1]) * TAU / 0.42)) * step(0.45, 0.0, front) * step(0.35, 0.5, P[:, 2])
        n = mix(n, c["band"], 0.85 * bar)
        f = mix(flat(P, c["hide"]), c["back"], step(0.05, 0.32, b))
        f = mix(f, c["belly"], step(-0.22, -0.42, b))
        eye_ = np.exp(-(((a - 0.52) / 0.34) ** 2 + ((b - 0.14) / 0.12) ** 2) ** 2)
        g = mix(flat(P, c["snout"]), c["chin"], step(-0.2, -0.4, b))
        f = mix(f, g, step(0.62, 0.86, a + 0.12 * (b < -0.2)))  # the bare, scaly snout
        f = mix(f, c["band"], 0.75 * eye_)
        inside = (np.abs(x) < 0.17) * (a > 0.55) * np.maximum((N @ np.array(head.way(0, 0, 1)) > 0.55) * (lower(np.stack([x, a, b], 1)) < 0.03), (N @ np.array(head.way(0, 0, 1)) < -0.7) * (upper(np.stack([x, a, b], 1)) < 0.03))
        f = mix(f, np.array(c["mouth"]) / 255, inside * 1.0)
        return mix(n, f, step(0.2, 0.04, face(head.loc(P))) * step(-0.1, 0.15, a))
    S.sculpt(k, whole, (-1.35, -1.6, -0.1), (1.4, 1.35, 2.75), 0.05, paint, 0.33, lambda P: 0.5 * step(0.1, 0.0, face(head.loc(P))))
    head.eyes(k, lambda H: upper(H), 0.56, 0.115, 0.115, c["lid"], (1, 0.5, 0.0), 0.3, "w7_yellow")
    head.nostrils(k, upper, 1.74, 0.05, 0.036, 1.6)
    # long feathers that follow the body, brown with dark ones between, cream down the throat
    def slope(q):
        at = np.array(q) + np.concatenate([np.eye(3), -np.eye(3)]) * 0.03
        g = trunk(at)
        return Vector(g[:3] - g[3:]).normalized()
    for row, (z, n, L) in enumerate(((1.9, 13, 0.4), (1.68, 16, 0.44), (1.45, 18, 0.46), (1.22, 19, 0.46), (1.0, 22, 0.44), (0.77, 23, 0.38))):
        for i in range(n):
            q = TAU * (i + 0.5 * (row % 2)) / n
            d = Vector((math.cos(q), math.sin(q), 0))
            p = touch(trunk, Vector((0.05, 0.28, z)) + d * 1.6, -d)
            if float(face(head.loc(np.array(p)[None]))[0]) * head.size < 0.05 or (z < 1.5 and p.y < 0 and abs(p.x + 0.02) < 0.24):
                continue
            L_ = L * rng.uniform(0.92, 1.1)
            pts, nrm = [], slope(p)
            for t in range(5):  # down over the body, a little further off it at the tip
                pts.append(p + nrm * (-0.03 + 0.022 * t))
                p = p + (Vector((0, 0, -1)) + nrm * nrm.z).normalized() * L_ / 4
                nrm = slope(p)
                p = p - nrm * float(trunk(np.array(p)[None])[0])
            key = "w7_feather_l" if d.y < -0.62 else "w7_feather_d" if (i * 2 + row) % 5 == 0 else "w7_feather"
            F.blade(k, pts, 0.135, slope(pts[2]), key, 0.24, ((0, 0.6), (0.3, 1.0), (0.6, 0.95), (0.85, 0.6), (1, 0.08)))
    # the inside of the mouth, the tongue and a few strong teeth
    D.tint(k, D.tube(k, [head.out(0, a, b) for a, b in ((0.42, -0.34), (0.75, -0.42), (1.05, -0.5))], [0.13, 0.12, 0.06], 10), c["mouth"])
    D.tint(k, D.tube(k, [head.out(0, a, b) for a, b in ((0.7, -0.5), (1.0, -0.565), (1.3, -0.625), (1.5, -0.65))], [0.05, 0.062, 0.062, 0.035], 10), c["tongue"])
    for s in (-1, 1):
        for a, L in ((0.98, 0.15), (1.24, 0.19), (1.5, 0.19), (1.76, 0.15)):
            x = 0.205 if a < 1.7 else 0.15
            claw(k, [head.out(s * x, a, -0.17), head.out(s * x, a - 0.01, -0.2 - L * 0.55), head.out(s * x * 0.97, a - 0.06, -0.2 - L)], 0.034, "w7_ivory", 8, 2)
        for a, L in ((1.12, 0.12), (1.4, 0.12), (1.64, 0.12)):
            y = -0.3 - (a - 0.18) * math.sin(gape)
            claw(k, [head.out(s * 0.14, a, y - 0.03), head.out(s * 0.145, a - 0.01, y + L * 0.6), head.out(s * 0.145, a - 0.04, y + L * 1.2)], 0.028, "w7_ivory", 7, 2)
    # the plinth
    k.lathe([(0, 0), (0.86, 0), (0.88, 0.05), (0.84, 0.1), (0.78, 0.14), (0.78, 0.2), (0.72, 0.24), (0, 0.24)], 30, "w7_wood", at=(0, 0.14, 0))
    # the tooth, curved like a sabre, in a golden cap on a cord that lies round the neck
    root = touch(trunk, (0, -2, 1.16), (0, 1, 0), 0.06)
    root = Vector((0, root.y - 0.1, 1.16))
    line = curve([root, root + Vector((-0.03, -0.09, -0.32)), root + Vector((0.03, -0.1, -0.64)), root + Vector((0.24, -0.02, -0.97))], 5)
    n, sides, rings = len(line) - 1, 18, []
    for i, p in enumerate(line):
        t = i / n
        d = (line[min(i + 1, n)] - line[max(i - 1, 0)]).normalized()
        u = Vector((0, 1, 0)).cross(d).normalized()
        v = d.cross(u)
        r = 0.235 * max(1 - t ** 1.9, 0.0) + 0.012
        rings.append([p + (u * math.cos(TAU * j / sides) + v * math.sin(TAU * j / sides) * 0.68) * r for j in range(sides)])
    tone = [mix(mix(np.array((206, 160, 104.0)), np.array((250, 236, 204.0)), step(0.1, 0.42, i / n)), np.array((255, 252, 238.0)), step(0.5, 1.0, i / n)) for i in range(n + 1)]
    for i, v in enumerate(k.loft(rings, "z3_hide")):
        D.draw(k, v, tuple(tone[i // sides]))
    k.lathe([(0, 0.11), (0.12, 0.1), (0.21, 0.04), (0.262, -0.04), (0.268, -0.1), (0.25, -0.13), (0, -0.1)], 20, "goldy", M=Matrix.Translation(root) @ Matrix.Diagonal((1, 0.76, 1, 1)))
    k.tube([root + Vector((math.cos(TAU * i / 14) * 0.085, 0, 0.15 + math.sin(TAU * i / 14) * 0.085)) for i in range(14)], 0.03, "goldy", 7, closed=True)
    cord = []
    for i in range(25):
        q = TAU * i / 24
        z = 1.44 - 0.12 * math.cos(q) - 0.02
        way = Vector((math.sin(q), -math.cos(q), 0))
        cord.append(touch(trunk, Vector((0.04, 0.36, z)) + way * 1.4, -way, 0.07))
    cord[0] = cord[24] = root + Vector((0, 0.0, 0.2))
    k.tube(cord[:-1], 0.036, "w7_cord", 8, closed=True)


STEGO = dict(hide=col(130, 140, 106), back=col(82, 96, 80), belly=col(206, 200, 160), band=col(58, 64, 48), beak=col(62, 62, 62), limb=(132, 138, 98), lid=(118, 124, 90), horn=(236, 216, 176), root=(150, 118, 78))


def stegosaurus_spike(k, rng):
    """Its best spike, hugged like a teddy bear. The plates stand up behind like a proud tail of a peacock."""
    c = STEGO
    start(k)
    head = Head((0.36, 0.0, 1.66), -122, -6, 1.18)

    def face(H):
        """Tiny, long and low, with a beak."""
        d = join(0.06, oval_(H, (0, 0.04, 0.02), (0.165, 0.2, 0.165)), cone_(H, (0, 0.1, 0.0), (0, 0.5, -0.05), 0.145, 0.095))
        d = smin(d, cone_(H, (0, 0.52, -0.04), (0, 0.66, -0.09), 0.095, 0.05), 0.04)
        return smin(d, cone_(H, (0, 0.05, -0.1), (0, 0.6, -0.12), 0.105, 0.055), 0.04)
    spine = Path([(1.12, 0.5, 0.2, 0.06), (0.98, 0.7, 0.2, 0.14), (0.66, 0.72, 0.36, 0.28), (0.3, 0.5, 0.62, 0.52), (0.28, 0.4, 0.98, 0.46), (0.32, 0.28, 1.3, 0.27), (0.36, 0.12, 1.52, 0.19), (0.36, 0.02, 1.66, 0.16)])
    legs = [Path([(x, 0.3, 0.42, 0.3), (x + s * 0.12, -0.12, 0.42, 0.24), (x + s * 0.16, -0.34, 0.2, 0.17)]) for s, x in ((-1, 0.0), (1, 0.6))]
    arms = [Path([(0.02, 0.18, 1.12, 0.17), (-0.36, 0.02, 1.0, 0.13), (-0.62, -0.32, 0.98, 0.11), (-0.52, -0.62, 1.0, 0.1)]), Path([(0.56, 0.12, 1.1, 0.17), (0.6, -0.24, 0.92, 0.13), (0.34, -0.6, 0.86, 0.11), (0.06, -0.78, 0.86, 0.1)])]

    def body(P):
        d = spine.sdf(P)
        for q in legs:
            d = smin(d, q.sdf(P), 0.1)
        for q in arms:
            d = smin(d, q.sdf(P), 0.06)
        return np.maximum(smin(d, face(head.loc(P)) * head.size, 0.05), -P[:, 2])

    def paint(P, N):
        H = head.loc(P)
        _, a, b = H.T
        limb = step(0.0, 0.08, spine.sdf(P))
        w = N[:, 1] + 0.4 * N[:, 2]
        k_ = mix(flat(P, c["hide"]), c["back"], step(0.1, 0.9, w) * (1 - limb))
        k_ = mix(k_, c["belly"], step(-0.35, -0.8, N[:, 1]) * (1 - limb) * step(0.25, 0.5, P[:, 2]))
        k_ = mix(k_, c["band"], 0.8 * step(0.45, 0.7, 0.5 + 0.5 * np.cos(spine.far(P) * TAU / 0.36)) * step(-0.1, 0.35, w) * (1 - limb))
        f = mix(flat(P, c["hide"]), c["back"], step(0.05, 0.16, b))
        f = mix(f, c["belly"], step(-0.05, -0.13, b))
        f = mix(f, c["beak"], step(0.52, 0.57, a))
        return mix(k_, f, step(0.1, 0.02, face(H)))
    S.sculpt(k, body, (-0.95, -1.05, -0.06), (1.35, 1.15, 2.1), 0.044, paint, 0.38, lambda P: 0.45 * step(0.08, 0.0, face(head.loc(P))))
    head.eyes(k, face, 0.16, 0.055, 0.078, c["lid"], (1, 0.55, 0.05), 0.2)
    head.mouth(k, face, [(0.24, -0.085), (0.36, -0.095), (0.48, -0.105), (0.58, -0.115), (0.64, -0.115)], 0.012)
    head.nostrils(k, face, 0.5, 0.0, 0.018)
    # the spike, taller than its owner
    pts = curve([(-0.16, -0.5, 0.02), (-0.2, -0.52, 0.5), (-0.27, -0.52, 1.1), (-0.4, -0.48, 1.75), (-0.62, -0.42, 2.5)], 5)
    n = len(pts) - 1
    D.tint(k, D.tube(k, pts, [0.33 * (1 - (i / n) ** 1.7) + 0.02 for i in range(n + 1)], 20),
           lambda p: D.mix(D.mix((112, 88, 64), c["root"], D.step(0.0, 0.3, p.z)), D.mix(c["horn"], (255, 246, 222), D.step(1.2, 2.3, p.z)), D.step(0.35, 0.95, p.z)))
    # the kite plates in two alternating rows, biggest in the middle
    for i, (t, h, x) in enumerate(((2.1, 0.42, 0.16), (2.75, 0.62, -0.17), (3.5, 0.78, 0.17), (4.2, 0.8, -0.16), (4.9, 0.62, 0.13), (5.6, 0.42, -0.09), (6.3, 0.27, 0.06))):
        j = min(int(t * spine.per), len(spine.pts) - 2)
        p, q = Vector(spine.pts[j]), Vector(spine.pts[j + 1])
        d = (q - p).normalized()
        o = Vector((0, 1, 0.25)) - d * Vector((0, 1, 0.25)).dot(d)
        o = (o.normalized() + Vector((x * 2.4, 0, 0.35))).normalized()
        a = p + o * (spine.rad[j] - 0.07) + Vector((x, 0, 0))
        side = d.cross(o).normalized()
        d = o.cross(side).normalized()
        leaf = [(-0.18, 0), (-0.35, 0.36), (-0.27, 0.68), (0, 1.12), (0.27, 0.68), (0.35, 0.36), (0.18, 0)]
        leaf = [(p_.x, p_.y) for p_ in curve([(u, v, 0) for u, v in leaf], 3)]
        rings = [[a + d * (u * h * f) + o * (v * h * (f if v > 0 else 1)) + side * y for u, v in leaf] for f, y in ((0.4, -0.06), (0.8, -0.045), (1, 0), (0.8, 0.045), (0.4, 0.06))]

        def gilded(v, a=a, o=o, d=d, h=h):  # dark round the edge, old gold in the middle
            t, u = (v - a).dot(o) / h, abs((v - a).dot(d)) / h
            return D.mix((72, 62, 48), (204, 158, 82), D.step(0.34, 0.12, u) * D.step(-0.05, 0.2, t) * D.step(1.0, 0.72, t))
        D.tint(k, k.loft(rings, "z3_hide"), gilded)
    for s, q in ((-1, (-0.16, -0.4)), (1, (0.76, -0.4))):  # round feet with three broad nails
        for t in (-1, 0, 1):
            u = math.radians(-90 + 34 * t)
            blob(k, (q[0] + math.cos(u) * 0.14, q[1] + math.sin(u) * 0.14, 0.09), (0.055, 0.05, 0.07), "z3_claw", 10, 7)
    for e, d in ((Vector((-0.52, -0.62, 1.0)), Vector((0.75, -0.6, 0))), (Vector((0.06, -0.78, 0.86)), Vector((-1, -0.12, 0)))):
        d.normalize()
        for t in (-1, 0, 1):
            f = e + Vector((0, 0, 0.07 * t))
            tinted(k, [f, f + d * 0.13 + Vector((0, 0, 0.03 * t))], (0.05, 0.046), c["limb"], 8, 2)


MODELS = {
    "Good_StegosaurusSpike": stegosaurus_spike,
    "Good_UtahraptorTooth": utahraptor_tooth,
    "Good_PachycephalosaurusEgg": pachycephalosaurus_egg,
    "Good_PteranodonSkin": pteranodon_skin,
    "Good_VelociraptorEgg": velociraptor_egg,
}
MODELS = {name: F.fitted(make) for name, make in MODELS.items()}


PLAIN_BAKE = B.bake_object


def bake_object(o, name, size, others):
    (F.bake_object if "lock" in o.data.attributes else PLAIN_BAKE)(o, name, size, others)
    for extra in ("tint", D.LAYER):  # only the painting needed them
        if extra in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[extra])


B.bake_object = bake_object


def main():
    F.MODELS = A.MODELS = MODELS
    A.OUT_DIR = "/tmp/goods_w2z7" if A.DRAFT else A.OUT_DIR
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z7.glb")
    A.TEXTURE = "animal_items_w2z7_draft" if A.DRAFT else "animal_items_w2z7"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z7.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
