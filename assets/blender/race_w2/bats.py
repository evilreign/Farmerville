"""Tier 20, Echo Cavern: Batwick sleeps upside down and wakes up when it gets dark."""
import math

import numpy as np
from mathutils import Matrix, Vector

from race_chickens import RaceChicken, cone, dress, noise, path
from race_chickens import bc, rot_x, sd_ellipsoid, sd_roundcone, sd_sphere, smin
from race_chickens import Part, SIDES, const_w, mix, rgb, smoothstep
from race_courses import TAU, V, along, cone as spire, puff, ring, sign, smooth, sol, torus, vine
from race_courses2 import X90, Y90, ball

PAINTS = {
    "bats_rock": sol((70, 84, 116), (122, 144, 178), 0.7), "bats_dark": sol((44, 50, 80), (78, 90, 128), 0.7),
    "bats_pale": sol((140, 164, 190), (204, 226, 238), 0.7), "bats_skin": sol((136, 48, 112), (204, 96, 152), 0.6),
    "bats_skin2": sol((104, 40, 104), (168, 76, 142), 0.6), "bats_fur": sol((72, 48, 118), (124, 92, 178), 1.1),
    "bats_fur2": sol((128, 98, 176), (186, 156, 224), 1.0), "bats_bone": sol((44, 28, 72), (80, 56, 116), 0.7),
    "bats_ear": sol((214, 116, 158), (250, 172, 196), 0.6), "bats_pool": sol((30, 58, 116), (62, 112, 176), 0.6),
    "bats_pool2": sol((62, 112, 178), (112, 170, 220), 0.6), "bats_beak": sol((236, 168, 72), (255, 214, 126), 0.6),
}
THEME = dict(rooster="Batwick", chicken="Batwick", size=2.0, boost="NIGHT FLIGHT!",
             hits=dict(bale="BAT-TERED!", hurdle="STALAG-OUCH!", mud="MOONBATHED!", roller="WING WRAPPED!"),
             sign="ECHO CAVERN", signColor=(255, 236, 160), track=("Slate", ((112, 106, 140), (102, 97, 130))), infield=("Rock", (74, 70, 96)),
             glow=(255, 214, 82), tint=(176, 160, 255))
FACE = (1.1, 0.19, -0.02)


# ---------------------------------------------------------------------------------------------------------------------
# A bat's wing, flat: its hand is at (0, 0), its fingers end at tips, and the skin between them hangs in bows
# ---------------------------------------------------------------------------------------------------------------------
def bows(tips, hand, sag=0.3, per=5):
    out = []
    for a, b in zip(tips, tips[1:]):
        c = [(a[i] + b[i]) / 2 * (1 - sag * 1.6) + hand[i] * sag * 1.6 for i in (0, 1)]
        for j in range(per):
            t = j / per
            out.append(tuple((1 - t) ** 2 * a[i] + 2 * t * (1 - t) * c[i] + t * t * b[i] for i in (0, 1)))
    return out + [tuple(tips[-1])]


def sd_poly(u, v, pts):
    """Signed distance to a polygon in the plane."""
    pts = np.array(pts, float)
    d, inside = np.full(len(u), 9.0), np.zeros(len(u), bool)
    for (x0, y0), (x1, y1) in zip(pts, np.roll(pts, -1, 0)):
        ex, ey = x1 - x0, y1 - y0
        t = np.clip(((u - x0) * ex + (v - y0) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(u - x0 - t * ex, v - y0 - t * ey))
        cross = (y0 > v) != (y1 > v)
        inside ^= cross & (u < ex * (v - y0) / (ey if abs(ey) > 1e-9 else 1e-9) + x0)
    return np.where(inside, -d, d)


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Bird(RaceChicken):
    """Batwick: velvet all over, all ears, and only half awake before midnight."""
    VARIANTS = ["Batwick"]
    TARGET_TRIS = 6000
    TRIS = (2000, 8000)
    LO, HI = (-0.8, -1.25, -0.03), (0.8, 0.85, 2.45)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(255, 214, 74)
    EYE = (0.036, 0.036, 0.04)
    PAL = dict(base=rgb(98, 70, 156), light=rgb(150, 118, 208), deep=rgb(58, 38, 104), neck=rgb(104, 74, 162), edge=rgb(74, 48, 122),
        tail=rgb(98, 70, 156), leg=rgb(150, 84, 138), beak=rgb(255, 198, 96), comb=rgb(98, 70, 156))
    HAND = (0.0, 0.34)                                          # (back, up along the wing) from the shoulder
    TIPS = ((0.2, 0.66), (0.5, 0.5), (0.6, 0.2), (0.4, -0.1))
    FAN = ((-0.36, 0.24), (-0.17, 0.52), (0.17, 0.52), (0.36, 0.24))

    def is_face(self, c):
        """The wings too get their own place in the texture: in one piece with the body they lie over the ruff in it, and
        the paint of the one turns up on the other."""
        P = np.array([c[:]], float)
        return super().is_face(c) or bool(abs(c[0]) > 0.2 and c[2] > 0.95 and self.torso_sdf(P)[0] > 0.035)

    @staticmethod
    def ear_half(t):
        return 0.16 * np.sin(np.pi * np.clip(0.1 + 0.9 * t, 0, 1)) ** 0.75 * (1 - 0.25 * t) + 0.004

    @staticmethod
    def wing_frame(sx):
        lean = np.radians(42)
        return np.array((sx * 0.25, 0.14, 1.06)), np.array((0, -1.0, 0)), np.array((sx * np.sin(lean), 0, np.cos(lean))), np.array((sx * np.cos(lean), 0, -np.sin(lean)))

    @staticmethod
    def tail_frame():
        a = np.radians(50)
        return np.array((0, -0.44, 1.12)), np.array((1.0, 0, 0)), np.array((0, -np.cos(a), np.sin(a))), np.array((0, np.sin(a), np.cos(a)))

    def extras(self):
        out, w = [], const_w(Head=1)
        for s, sx in SIDES.items():                             # the ears: tall leaves, cupped to the front
            base, R = np.array((sx * 0.07, 0.345, 1.665)), rot_x(6) @ bc.rot_y(sx * 21)

            def ear(P, base=base, R=R):
                q = (P - base) @ R
                t = np.clip(q[:, 2] / 0.6, 0, 1)
                half = self.ear_half(t)
                bow = q[:, 1] - 2.6 * q[:, 0] ** 2 * (1 - 0.35 * t) + 0.05 * t ** 2
                return bc.smax(bc.smax(np.abs(bow) * 0.72 - 0.026, (np.abs(q[:, 0]) - half) * 0.8, 0.012), np.maximum(-q[:, 2] - 0.03, q[:, 2] - 0.6), 0.012)
            out.append(Part("ear" + s, ear, 0.02, w, "ear", tau=0.008))
            out.append(Part("fang", cone((sx * 0.04, 0.57, 1.525), (sx * 0.042, 0.58, 1.445), 0.021, 0.007), 0.0, w, "fang", tau=0.004))
        n = 9                                                   # a ruff of long tufts
        for i in range(n):
            a = 2 * np.pi * i / n
            c, d = np.sin(a), np.cos(a)
            out_ = 1 - 0.3 * c * c * (d < 0.6)                  # shorter at the sides, clear of the shoulders
            p0, p1 = (c * 0.09, 0.24 + d * 0.09, 1.27 - d * 0.05), (c * 0.215 * out_, 0.235 + d * 0.21, 1.14 - d * 0.1)
            p2 = (c * 0.285 * out_, 0.24 + d * 0.27, 1.03 - d * 0.1 + 0.07 * (out_ < 1))
            out.append(Part("ruff", path([p0, p1, p2], [0.085, 0.075, 0.012]), 0.02, const_w(Neck=0.5, Chest=0.5), "ruff", tau=0.01))

        def web(frame, outline, thick, bow, name, bones, k=0.0):
            o, u, v, m = frame

            def sdf(P):
                q = P - o
                a, b, h = q @ u, q @ v, q @ m
                return bc.smax(sd_poly(a, b, outline) * 0.85, np.abs(h - bow(a, b)) * 0.9 - thick, 0.01)
            return Part(name, sdf, k, bones, "skin", tau=0.006)
        for s, sx in SIDES.items():
            o, u, v, m = fr = self.wing_frame(sx)
            up, lo = f"Wing{s}_Upper", f"Wing{s}_Lower"

            def wingw(P, up=up, lo=lo):
                t = smoothstep(0.1, 0.42, 0.14 - P[:, 1])
                root = smoothstep(0.1, 0.0, np.abs(P[:, 0]) - 0.22) * 0.6
                return {up: (1 - t) * (1 - root), lo: t * (1 - root), "Chest": root}
            at = lambda p, lift=0.0: tuple(o + u * p[0] + v * p[1] + m * (0.08 * math.sin(math.pi * min(1, max(0, p[0] / 0.6))) + lift))
            outline = [(0, -0.02), self.HAND] + bows(self.TIPS, (0.08, 0.2), 0.3)
            out.append(web(fr, outline, 0.021, lambda a, b: 0.08 * np.sin(np.pi * np.clip(a / 0.6, 0, 1)), "web" + s, wingw))
            out.append(Part("arm", path([tuple(o - v * 0.02), at((-0.045, 0.16)), at(self.HAND)], [0.075, 0.05, 0.043]), 0.01, wingw, "arm", tau=0.008))
            for tip in self.TIPS[:3]:
                mid = tuple(self.HAND[i] * 0.45 + tip[i] * 0.55 + (0.03 if i else 0.02) for i in (0, 1))
                q1, q2 = (tuple((a[i] + b[i]) / 2 + 0.006 for i in (0, 1)) for a, b in ((self.HAND, mid), (mid, tip)))
                out.append(Part("finger", path([at(self.HAND), at(q1), at(mid), at(q2), at(tip)], [0.038, 0.034, 0.031, 0.026, 0.018]), 0.006, wingw, "arm", tau=0.006))
            out.append(Part("thumb", path([at(self.HAND), at((-0.05, 0.43)), at((-0.02, 0.5))], [0.034, 0.026, 0.006]), 0.006, wingw, "claw", tau=0.006))
        fr = o, u, v, m = self.tail_frame()
        tail = const_w(Tail1=0.5, Tail2=0.5)
        out.append(Part("rump", cone((0, -0.38, 1.08), (0, -0.52, 1.24), 0.15, 0.07), 0.06, const_w(Hips=0.4, Tail1=0.6), "body"))
        out.append(web(fr, [(0.07, -0.05), (-0.07, -0.05)] + bows(self.FAN, (0, 0.1), 0.26), 0.021, lambda a, b: 0.7 * a * a, "fan", tail))
        for tip in self.FAN:
            pt = lambda q: tuple(o + u * tip[0] * q + v * tip[1] * q + m * 0.7 * (tip[0] * q) ** 2)
            out.append(Part("spine", path([pt(0.0), pt(0.35), pt(0.7), pt(1.0)], [0.046, 0.044, 0.038, 0.024]), 0.006, tail, "arm", tau=0.006))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        fur = np.isin(region, ["body", "neck", "head", "drum"])
        nap = noise(P * np.array((1, 1, 0.45)), 34, 4)          # velvet: strokes that follow the body, light at a slant
        col = mix(col, self.PAL["light"], fur * 0.35 * smoothstep(0.1, 0.9, nap))
        col = mix(col, rgb(196, 160, 236), fur * 0.4 * smoothstep(0.45, 0.95, np.abs(N[:, 0])) * smoothstep(-0.2, 0.5, N[:, 2]))
        ruff = region == "ruff"
        r = np.hypot(x, y - 0.22)
        col = np.where(ruff[:, None], mix(mix(rgb(142, 106, 196), rgb(236, 214, 252), smoothstep(0.1, 0.29, r)), rgb(255, 244, 255), 0.35 * smoothstep(0, 0.8, N[:, 2])), col)
        skin = region == "skin"
        t = np.zeros(len(P))
        for sx in (-1, 1):
            o, u, v, m = self.wing_frame(sx)
            q = P - o
            t = np.where((x * sx > 0) & (y > -0.58) & (np.abs(q @ m) < 0.13), np.hypot(q @ u - self.HAND[0], q @ v - self.HAND[1]) / 0.6, t)
        o, u, v, m = self.tail_frame()
        fan = np.hypot((P - o) @ u, (P - o) @ v) / 0.56
        t = np.where((np.abs(x) < 0.45) & (y < -0.42) & (np.abs((P - o) @ m - 0.7 * x * x) < 0.05), fan, t)
        col = np.where(skin[:, None], mix(rgb(118, 38, 104), rgb(238, 116, 158), smoothstep(0.15, 1.0, t)), col)
        ear = region == "ear"
        inner = ear * smoothstep(0.1, 0.4, N[:, 1])
        col = np.where(ear[:, None], mix(self.PAL["base"], self.PAL["light"], smoothstep(1.8, 2.2, z)), col)
        side = np.abs(np.abs(x) - (0.07 + 0.38 * (z - 1.665)))
        col = mix(col, mix(rgb(178, 70, 132), rgb(255, 150, 186), smoothstep(1.7, 2.1, z)), inner * smoothstep(-0.026, -0.036, side - self.ear_half(np.clip((z - 1.665) / 0.56, 0, 1))))
        beak = (region == "beak") | (region == "fang") & (z > 1.505)
        col = np.where(beak[:, None], mix(rgb(226, 142, 48), rgb(255, 214, 112), smoothstep(-0.6, 0.6, N[:, 2])), col)
        region = np.where(beak, "beak", region)
        return dress(col, region, N, {"arm": (rgb(62, 34, 92), rgb(112, 72, 150)), "claw": (rgb(214, 184, 170), rgb(255, 246, 226)), "fang": (rgb(236, 228, 226), rgb(255, 255, 255))})


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def drip(k, at, h, r, up=1, key="bats_rock", tip="bats_pale", sides=10, lean=0.0, seed=0):
    """A stalagmite (up=1) or a stalactite (up=-1), in soft swellings, its last third pale."""
    x, y, z = at
    prof = [(1.28, 0), (1.0, 0.08), (0.8, 0.27), (0.86, 0.33), (0.58, 0.54), (0.63, 0.6), (0.4, 0.74), (0.15, 0.93), (0.0, 1.0)]

    def row(i):
        q, t = prof[i]
        c = V(x + lean * h * t * t, y, z + up * h * t)
        return [c + V(math.cos(a) * w, math.sin(a) * w, 0) for a in [TAU * j / sides for j in range(sides)] for w in [r * max(q, 0.012) * (1 + 0.09 * math.sin(3 * a + seed) + 0.05 * math.sin(2 * a + seed * 2 + t * 3))]]
    k.loft([row(i) for i in range(6)], key)
    k.loft([row(i) for i in range(5, 9)], tip)


def wing(k, M, q, skin="bats_skin", bone="bats_bone", t=0.06, tips=((0.75, 0.62), (1.5, 0.42), (1.7, -0.15), (1.0, -0.62)), hand=(0.62, 0.45), root=((0, 0.12), (0, -0.5)), r=0.055, bow=0.0):
    """A spread wing in M's XZ plane, its shoulder at the origin; about 1.7 q long."""
    P = lambda p, y=0.0: M @ V(p[0] * q, (y - bow * math.sin(min(1, p[0] / 1.7) * math.pi)) * q, p[1] * q)
    pts = [root[0], hand] + bows(tips, (hand[0] * 0.8, hand[1] * 0.1), 0.24, 4) + [((tips[-1][0] + root[1][0]) / 2, max(tips[-1][1], root[1][1]) + 0.16), root[1]]
    c = (hand[0] * 0.95, hand[1] * 0.35)                        # both sides of the skin, as fans about the palm
    f, b, cf, cb = [k.bm.verts.new(P(p, -t / 2)) for p in pts], [k.bm.verts.new(P(p, t / 2)) for p in pts], k.bm.verts.new(P(c, -t / 2)), k.bm.verts.new(P(c, t / 2))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        k.bm.faces.new((cf, f[i], f[j]))
        k.bm.faces.new((cb, b[j], b[i]))
        k.bm.faces.new((f[i], b[i], b[j], f[j]))
    k._fin(f + b + [cf, cb], skin)
    k.tube([P(root[0]), P((hand[0] * 0.55, hand[1] * 0.75)), P(hand)], [r * 1.7 * q, r * 1.35 * q, r * 1.3 * q], bone, 6)
    for tip in tips:
        mid = tuple(hand[i] * 0.45 + tip[i] * 0.55 + (0.05 if i else 0.03) for i in (0, 1))
        k.tube([P(hand), P(mid), P(tip)], [r * 1.2 * q, r * q, r * 0.45 * q], bone, 5)
    spire(k, P(hand), M.to_3x3() @ V(-0.1, 0, 1), 0.3 * q, 0.06 * q, "bats_beak", 5)


def ears(k, M, r, spread=0.5, h=1.5):
    """Two cupped ears on a head r wide; M's Z is up, its -Y the front."""
    for e in (-1, 1):
        E = M @ Matrix.Translation((e * r * 0.55, 0.05 * r, r * 0.55)) @ Matrix.Rotation(e * spread, 4, "Y")
        rows, inn = [], []
        for w, z in ((0.34, 0), (0.52, 0.45), (0.4, 0.95), (0.02, h)):
            rows.append([E @ V(a * w * r, y * w * r, z * r) for a, y in ((-1, -0.3), (0, 0.12), (1, -0.3), (0.55, 0.55), (-0.55, 0.55))])
            inn.append([E @ V(a * w * r * 0.72, (y * w - 0.05) * r, (0.1 + z * 0.84) * r) for a, y in ((-1, -0.3), (0, 0.1), (1, -0.3), (0, 0.24))])
        k.loft(rows, "bats_fur")
        k.loft(inn, "bats_ear")


def face(s, M, r, awake=False, n=(12, 8)):
    """A round furry face looking along M's -Y, r in radius; ears on top."""
    k = s.k
    ball(k, (0, 0, 0), r, "bats_fur", *n, 0.94, M)
    ears(k, M, r)
    spire(k, M @ V(0, -r * 0.88, -r * 0.06), M.to_3x3() @ V(0, -1, -0.35), r * 0.42, r * 0.2, "bats_beak", 6)
    for e in (-1, 1):
        if awake:
            E = M @ Matrix.Rotation(e * 0.42, 4, "Z") @ Matrix.Translation((0, -r * 0.9, r * 0.16)) @ X90
            s.part("Glow").lathe([(r * 0.27, 0), (r * 0.24, r * 0.12), (0, r * 0.17)], 12, "r_glow", M=E)
            k.lathe([(r * 0.11, 0), (r * 0.1, r * 0.2), (0, r * 0.21)], 8, "bats_bone", M=E)
            k.box((r * 0.62, r * 0.26, r * 0.15), (0, r * 0.27, r * 0.1), "bats_bone", 0, M=E @ Matrix.Rotation(-e * 0.28, 4, "Z"))     # a frown
        else:
            pts = [M @ (Matrix.Rotation(e * 0.42, 4, "Z") @ V(u * r, -r * (0.97 - 0.25 * u * u), r * (0.12 - 0.09 * math.cos(u * 6)))) for u in (-0.22, 0, 0.22)]
            k.tube(pts, r * 0.06, "bats_bone", 4)


def sleeper(s, at, q=1.0, yaw=0.0):
    """A bat asleep: hangs from `at`, wrapped in its wings; about 1.9 q long."""
    k = s.k
    M = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z")
    for e in (-1, 1):
        k.tube([M @ V(e * 0.13 * q, 0, 0.06 * q), M @ V(e * 0.12 * q, 0, -0.28 * q)], 0.055 * q, "bats_bone", 4)
    k.lathe([(0.12 * q, -0.16 * q), (0.36 * q, -0.42 * q), (0.43 * q, -0.8 * q), (0.32 * q, -1.12 * q), (0.1 * q, -1.2 * q)], 8, "bats_fur", M=M)
    for e in (-1, 1):                                       # one wing over the other
        rows = []
        for t, (w, z) in enumerate(((0.16, -0.12), (0.43, -0.42), (0.52, -0.82), (0.42, -1.1), (0.3, -1.22 - 0.1 * (e > 0)))):
            a0, a1 = math.radians(-22 + 6 * t), math.radians(172)
            arc = [a0 + (a1 - a0) * j / 4 for j in range(5)]
            g = w * (1.0 if e > 0 else 0.94)
            rows.append([M @ V(e * math.sin(a) * g * q, -math.cos(a) * g * q, z * q) for a in arc] + [M @ V(e * math.sin(a) * g * 0.8 * q, -math.cos(a) * g * 0.8 * q, z * q) for a in reversed(arc)])
        k.loft(rows, "bats_skin" if e > 0 else "bats_skin2")
        k.tube([M @ V(e * 0.2 * q, -0.1 * q, -0.1 * q), M @ V(e * 0.5 * q, -0.12 * q, -0.46 * q), M @ V(e * 0.5 * q, -0.2 * q, -0.85 * q), M @ V(e * 0.22 * q, -0.36 * q, -1.16 * q)], [0.05 * q, 0.06 * q, 0.05 * q, 0.03 * q], "bats_bone", 4)
    face(s, M @ Matrix.Translation((0, -0.03 * q, -1.4 * q)) @ Matrix.Rotation(math.pi, 4, "Y"), 0.36 * q, n=(9, 6))


def moon(s, M, r, t=0.3):
    """A full moon looking along M's Z, with a soft ring of stone round it."""
    s.part("Glow").lathe([(r * 0.96, -t / 2), (r, 0), (r * 0.94, t / 2), (0, t * 0.62)], 28, "r_glow", M=M)


def lantern(s, at, r=0.4):
    """A glowing orb under a little pair of ears, hanging from `at`."""
    k, (x, y, z) = s.k, at
    torus(k, Matrix.Translation((x, y, z - r * 0.18)) @ X90, r * 0.18, r * 0.07, "bats_bone", 8, 4)
    k.lathe([(r * 0.86, -r * 0.95), (r * 0.72, -r * 0.6), (r * 0.2, -r * 0.34), (0, -r * 0.3)], 10, "bats_bone", at=at)
    for e in (-1, 1):
        spire(k, (x + e * r * 0.5, y, z - r * 0.72), (e * 0.45, 0, 1), r * 0.8, r * 0.27, "bats_bone", 5)
    s.part("Glow").lathe([(r * 0.74, -r * 0.92), (r * 0.86, -r * 1.35), (r * 0.6, -r * 1.9), (0, -r * 2.1)], 10, "r_glow", at=at)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a stalactite that came down, already taken
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        drip(k, (e * 2.12, 0, 0), 2.35, 0.42, seed=e + 2)
    k.tube([(-2.3, 0, 1.52), (-1.0, 0, 1.6), (0.6, 0, 1.56), (2.35, 0, 1.44)], [0.26, 0.3, 0.27, 0.2], "bats_pale", 9)
    torus(k, Matrix.Translation((-0.1, 0, 1.58)) @ Y90, 0.31, 0.07, "bats_rock", 12, 5)
    for x, q in ((-0.95, 0.68), (0.95, 0.68)):
        sleeper(s, (x, -0.02, 1.36), q)
    g.lathe([(0.3, 0), (0.24, 0.3), (0, 0.42)], 9, "r_glow", at=(0, 0, 0))
    k.box((4.4, 0.9, 0.12), (0, 0, 0.06), "bats_dark", 0.04)


def bale(s):                                                # you woke him
    k = s.k
    drip(k, (-1.45, 0.7, 0), 3.3, 0.6, seed=1)
    drip(k, (1.5, 0.75, 0), 2.7, 0.56, seed=4)
    k.lathe([(1.0, 0), (1.35, 0.5), (1.38, 1.3), (1.0, 2.2), (0.5, 2.7)], 14, "bats_fur", at=(0, 0, 0.05))
    k.lathe([(0.75, -0.2), (0.62, 0.05), (0, 0.16)], 12, "bats_fur2", M=Matrix.Translation((0, -1.05, 1.15)) @ X90 @ Matrix.Diagonal((1, 1.3, 1, 1)))
    for i in range(7):                                      # a ruff
        a = -math.pi / 2 + (i - 3) * 0.5
        spire(k, (math.cos(a) * 0.72, math.sin(a) * 0.72, 2.32), (math.cos(a), math.sin(a), -0.75), 0.78, 0.36, "bats_fur2", 6)
    face(s, Matrix.Translation((0, -0.35, 2.85)) @ Matrix.Rotation(0.08, 4, "X"), 0.98, True)
    for e in (-1, 1):
        M = Matrix.Translation((e * 0.75, -0.25, 1.95)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1)))
        wing(k, M, 1.0, tips=((0.98, 1.3), (1.38, 0.5), (1.32, -0.75), (0.62, -1.75)), hand=(0.72, 0.72), root=((0, 0.3), (0, -1.4)), r=0.08)
        for i in (-1, 1):
            k.lathe([(0.2, 0), (0.14, 0.28), (0, 0.36)], 7, "bats_beak", M=along((e * 0.5 + i * 0.17, -1.1, 0.16), (0, -1, 0.05)))


def mud(s):                                                 # the moon has fallen in
    k, g = s.k, s.part("Glow")
    k.loft([ring(24, r, z, 0.07, 6, sy=1.28) for r, z in ((2.3, 0.0), (2.16, 0.24), (1.93, 0.22), (1.86, 0.06))], "bats_rock")
    k.loft([ring(24, r, z, 0.07, 6, sy=1.28) for r, z in ((1.95, 0.05), (1.93, 0.12))], "bats_pool")
    for q, z in ((1.35, 0.14), (0.86, 0.18)):               # broad ripples round it
        k.loft([ring(24, r, z, 0.02, 0, (0.1, 0.35), 1.1) for r in (q, q - 0.24)], "bats_pool2", caps=False)
    g.lathe([(0.52, 0), (0.5, 0.04), (0, 0.06)], 22, "r_glow", at=(0.1, 0.35, 0.13))
    for x, y, h, r in ((-1.95, -1.6, 0.58, 0.26), (2.0, 1.6, 0.58, 0.28), (-1.75, 2.15, 0.45, 0.24)):
        drip(k, (x, y, 0), h, r, sides=8)


def boost(s):                                               # a nap in the crook of the moon
    g, c, rows = s.part("Glow"), V(0, 0, 1.4), []
    for i in range(13):
        a = math.radians(62 + (298 - 62) * i / 12)
        w = math.sin(math.pi * i / 12) ** 0.8
        p = c + V(0.36 + math.cos(a) * 0.86, 0, math.sin(a) * 1.36)
        n = V(math.cos(a), 0, math.sin(a))
        t = 0.03 + 0.25 * w
        rows.append([p + n * t, p + V(0, -t * 0.8, 0), p - n * t, p + V(0, t * 0.8, 0)])
    g.loft(rows, "r_glow")
    sleeper(s, (0.26, 0, 2.3), 0.68, -0.15)


def roller(s):                                              # somebody curled up round a rock
    k = s.k
    c = V(0, 0, 1.9)
    puff(k, c, 1.66, "bats_rock", 5, 1.0, 12, 8)
    on = lambda a, lat, r: c + V(math.cos(a) * math.cos(lat) * r, math.sin(lat) * r, math.sin(a) * math.cos(lat) * r)
    n = 12
    for w in (0, 1):                                        # two wings, each nearly half the way round
        rows, off = [], math.pi * w
        for i in range(n + 1):
            t = i / n
            a = off + t * math.radians(166)
            hi = 0.98 - 0.35 * t ** 2
            lo = -0.98 + 0.42 * abs(math.sin(t * math.pi * 3)) + 0.25 * t
            rows.append([on(a, lo, 1.55), on(a, lo, 1.8)] + [on(a, lo + (hi - lo) * j / 4, 1.84) for j in (1, 2, 3)] + [on(a, hi, 1.8), on(a, hi, 1.55)])
        k.loft(rows, "bats_skin" if w else "bats_skin2")
        k.tube([on(off + t * math.radians(166), 0.98 - 0.35 * t ** 2, 1.82) for t in [j / 8 for j in range(9)]], [0.12] * 7 + [0.1, 0.05], "bats_bone", 6)
        for t1 in (1 / 3, 2 / 3, 1.0):                      # its fingers go to the points of the bows
            pts = []
            for j in range(5):
                u = j / 4
                t = 0.05 + (t1 - 0.05) * u
                hi, lo = 0.98 - 0.35 * t ** 2, -0.98 + 0.25 * t1
                pts.append(on(off + t * math.radians(166), 0.95 + (lo - 0.95) * u, 1.83))
            k.tube(pts, [0.1, 0.085, 0.075, 0.065, 0.05], "bats_bone", 5)
    for e in (-1, 1):
        M = Matrix.Translation(c + V(0, e * 1.3, 0)) @ Matrix.Rotation(0 if e < 0 else math.pi, 4, "Z")
        face(s, M, 0.66, True, (10, 6))


def rail(s):                                                # a wing stretched from post to post
    k = s.k
    drip(k, (-4.0, 0, 0), 3.2, 0.42, seed=3, sides=9)
    k.lathe([(0.52, 0), (0.6, 0.14), (0.5, 0.34)], 10, "bats_dark", at=(-4.0, 0, 1.55), caps=False)
    s.part("Glow").lathe([(0.35, -0.1), (0.42, 0), (0.35, 0.1)], 10, "r_glow", at=(-4.0, 0, 2.14), caps=False)
    k.tube([(-4.0, 0, 2.05), (-2.0, 0, 2.42), (0.6, 0, 2.5), (4.0, 0, 2.05)], [0.15, 0.17, 0.16, 0.13], "bats_bone", 7)
    tips = ((3.98, 0.95), (2.2, 0.42), (-0.1, 0.32), (-2.4, 0.42), (-3.98, 0.95))
    edge = bows(tips, (0, 2.6), 0.2, 5)
    top_ = lambda x: 2.05 + 0.45 * math.cos(x / 4.0 * math.pi / 2) ** 0.8
    rows = [[V(x, -0.05, z), V(x, 0.05, z), V(x, 0.05, top_(x)), V(x, -0.05, top_(x))] for x, z in edge]
    k.loft(rows, "bats_skin")
    for x, z in tips[1:-1]:
        k.tube([(x * 0.55 + 0.3, 0, 2.45), (x * 0.86 + 0.12, 0, 1.4), (x, 0, z)], [0.11, 0.095, 0.05], "bats_bone", 6)
    k.box((7.4, 0.5, 0.22), (0, 0, 0.11), "bats_dark", 0.06)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):                                       # where the roof has grown down to the floor
        prof = [(2.1, 0), (1.75, 0.7), (1.3, 2.6), (1.38, 3.2), (0.98, 5.6), (0.94, 7.0), (1.12, 8.6), (1.06, 9.2), (1.5, 11.4), (2.0, 13.0), (1.5, 14.3), (0.5, 14.9)]
        n = 10
        rows = [[V(e * 11.3 + math.cos(a) * w, math.sin(a) * w * 0.95, z) for a in [TAU * j / n for j in range(n)] for w in [r * (1 + 0.08 * math.sin(3 * a + e) + 0.05 * math.sin(5 * a + z * 0.4))]] for r, z in prof]
        k.loft(rows[:5], "bats_rock")
        k.loft(rows[4:8], "bats_pale")
        k.loft(rows[7:], "bats_rock")
        drip(k, (e * 13.4, -0.9, 0), 4.6, 0.85, seed=2, sides=8)
        for x, h, r in ((8.75, 2.4, 0.55),):
            drip(k, (e * x, -0.1, 12.6), h, r, -1, seed=x, sides=7)
        sleeper(s, (e * 7.15, -0.55, 12.6), 1.5, e * 0.12)
        k.tube([(e * 11.3, -1.2, 9.6), (e * 11.3, -2.2, 9.9), (e * 11.3, -2.3, 9.5)], [0.16, 0.12, 0.09], "bats_bone", 6)
        lantern(s, (e * 11.3, -2.3, 9.55), 0.75)
        drip(k, (e * 11.4, 0, 14.4), 2.7, 0.75, seed=7, sides=8)
        M = Matrix.Translation((e * 0.5, -0.95, 14.55)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1)))
        wing(k, M, 2.75, tips=((1.0, 0.7), (1.72, 0.42), (1.8, -0.2), (1.05, -0.5)), hand=(0.72, 0.5), root=((0, 0.1), (0, -0.42)), r=0.06, bow=0.12)
    top_, rad = smooth([(-11.6, 0, 12.9), (-8.0, 0, 13.2), (-4.0, 0, 13.6), (0, 0, 13.5), (4.0, 0, 13.6), (8.0, 0, 13.2), (11.6, 0, 12.9)], [1.2, 0.95, 1.05, 0.95, 1.05, 0.95, 1.2], 1)
    k.tube(top_, rad, "bats_rock", 8)
    moon(s, Matrix.Translation((0, 0.1, 15.55)) @ X90, 2.35, 0.4)
    ball(k, (0, -0.95, 14.35), 0.66, "bats_fur", 10, 6, 1.25)
    face(s, Matrix.Translation((0, -1.3, 15.05)), 0.7, True, (10, 7))
    sign(s, 11.0, key="bats_dark", frame="bats_fur", y=-0.95)


def decora(s):                                              # the dormitory
    k = s.k
    n = 12
    col_ = [((0.6, 0.6, 0), 2.9), ((0.9, 0.7, 1.2), 2.2), ((1.35, 0.7, 3.6), 1.6), ((1.45, 0.6, 5.8), 1.35), ((0.9, 0.4, 7.7), 1.4), ((-0.5, 0.1, 8.7), 1.3), ((-2.0, -0.1, 8.6), 0.95), ((-3.2, -0.2, 8.0), 0.5)]
    pts, rad = smooth([p for p, _ in col_], [r for _, r in col_], 2)
    k.tube(pts, rad, "bats_rock", n)
    for p, r, t in ((pts[4], rad[4], 0.12), (pts[7], rad[7], 0.12)):    # pale bands of flowstone
        torus(k, Matrix.Translation(p) @ Matrix.Rotation(0.1, 4, "Y"), r * 0.96, 0.3, "bats_pale", 14, 6, 1.0)
    drip(k, (1.2, 0.5, 8.4), 2.4, 0.85, seed=2)
    drip(k, (-3.0, -0.2, 8.2), 2.6, 0.46, -1, seed=1, sides=9)
    for x, y, z, q, a in ((-1.75, -0.55, 8.0, 1.75, 0.1), (-0.1, -0.75, 7.75, 1.45, -0.15)):
        sleeper(s, (x, y, z), q, a)
    lantern(s, (1.55, -1.75, 5.7), 0.7)
    k.tube([(1.5, -0.8, 5.9), (1.55, -1.7, 6.0), (1.55, -1.75, 5.7)], [0.16, 0.12, 0.08], "bats_bone", 6)
    drip(k, (-2.3, 0.2, 0), 3.7, 0.95, seed=3)
    drip(k, (-1.1, -1.5, 0), 2.1, 0.62, seed=6)
    drip(k, (3.0, -0.8, 0), 2.7, 0.7, seed=9)


def decorb(s):                                              # on watch
    k = s.k
    drip(k, (0.25, 0.35, 0), 3.0, 0.85, seed=4)
    drip(k, (-1.15, -0.1, 0), 1.7, 0.5, seed=8, sides=9)
    drip(k, (1.35, -0.45, 0), 1.25, 0.44, seed=2, sides=9)
    ball(k, (0.25, 0.1, 3.0), 0.42, "bats_fur", 10, 6, 1.15)
    face(s, Matrix.Translation((0.25, -0.1, 3.6)), 0.46, True)
    for e in (-1, 1):
        M = Matrix.Translation((0.25 + e * 0.3, 0.1, 3.05)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1)))
        wing(k, M, 0.95, r=0.07)


# ---------------------------------------------------------------------------------------------------------------------
# Its bridges
# ---------------------------------------------------------------------------------------------------------------------
wall = lambda c0, c1, mortar, scale=0.6: ("stone", dict(c0=c0, c1=c1, mortar=mortar, scale=scale))
MATERIALS = dict(a=sol((112, 106, 160), (164, 158, 208), 0.8), b=sol((98, 92, 146), (148, 142, 194), 0.8), c=sol((126, 116, 172), (178, 168, 218), 0.8), beam=sol((58, 40, 92), (100, 74, 142), 0.8),
                 trim=sol((136, 48, 112), (204, 96, 152), 0.6), stone=wall((74, 88, 122), (124, 144, 180), (44, 50, 80)), block=sol((112, 130, 162), (168, 190, 214), 0.7), rock=sol((70, 84, 116), (122, 144, 178), 0.7))
LINE_ROPE, SWING = "bats_bone", ("rope", "bats_bone")


def top(s):                                                 # a moon with somebody's wings round it
    k = s.k
    k.lathe([(0.82, 0), (0.7, 0.24), (0.36, 0.42), (0.26, 0.72)], 10, "bats_rock")
    ball(s.part("Glow"), (0, 0, 1.42), 0.6, "r_glow", 16, 10)
    for e in (-1, 1):
        M = Matrix.Translation((e * 0.08, 0, 0.85)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1)))
        for y in (-0.63, 0.63):
            pts = [(0.0, 0.0), (0.2, 0.02), (0.5, 0.35), (0.62, 0.95)]
            k.tube([M @ V(x, y * math.cos(min(1, x / 0.72) * 1.35), z) for x, z in pts], [0.1, 0.1, 0.08, 0.03], "bats_bone", 6)
        rows = []
        for i in range(7):                                  # the skin goes round the side of it
            a = math.radians(-78 + 26 * i)
            r = 0.68
            hi = 0.95 + (0.42 if i in (0, 6) else 0.12 if i in (1, 5) else 0.55 if i in (2, 4) else 1.02) * 0.9
            rows.append([V(e * math.cos(a) * r * 0.55, math.sin(a) * r * 0.55, 0.8), V(e * math.cos(a) * (r + 0.05), math.sin(a) * (r + 0.05), 1.15), V(e * math.cos(a) * (r + 0.06), math.sin(a) * (r + 0.06), max(hi, 1.2)), V(e * math.cos(a) * (r - 0.03), math.sin(a) * (r - 0.03), max(hi, 1.2)), V(e * math.cos(a) * (r - 0.03), math.sin(a) * (r - 0.03), 1.15)])
        k.loft(rows, "bats_skin")
        spire(k, (e * 0.3, 0, 1.9), (e * 0.35, 0, 1), 0.6, 0.2, "bats_bone", 6)


def hanging(s, x, z, i):
    if i % 2:
        lantern(s, (x, 0, z), 0.42)
    else:
        sleeper(s, (x, 0, z), 0.62, math.pi / 2 * (1 if i % 4 else -1))


def emblem(s, M):
    k = s.k
    moon(s, M @ Matrix.Translation((0, 0.02, 0)) @ X90, 1.0, 0.16)
    ball(k, (0, 0, 0), 0.2, "bats_fur", 9, 6, 1.4, M @ Matrix.Translation((0, -0.16, -0.12)) @ Matrix.Diagonal((1, 0.6, 1, 1)))
    ball(k, (0, 0, 0), 0.2, "bats_fur", 9, 6, 1.0, M @ Matrix.Translation((0, -0.2, 0.18)) @ Matrix.Diagonal((1, 0.6, 1, 1)))
    ears(k, M @ Matrix.Translation((0, -0.2, 0.18)), 0.2)
    for e in (-1, 1):
        wing(k, M @ Matrix.Translation((e * 0.1, -0.18, -0.02)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1))), 0.52, r=0.06, t=0.1)
