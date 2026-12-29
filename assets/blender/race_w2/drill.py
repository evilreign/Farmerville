"""Tier 19, the Drillworks: Drillbeak digs first and asks questions later."""
import math

import numpy as np
from mathutils import Matrix, Vector

from race_chickens import RaceChicken, cone, dress, path
from race_chickens import bc, rot_x, sd_ellipsoid, sd_roundcone, sd_sphere
from race_chickens import Part, SIDES, const_w, mix, rgb, smoothstep
from race_courses import TAU, V, along, cone as spire, puddle, ring, rocks, sign, sol, torus, vine
from race_courses2 import X90, Y90, ball

PAINTS = {
    "drill_yellow": sol((232, 158, 24), (255, 206, 62), 0.6), "drill_dark": sol((44, 46, 54), (74, 78, 90), 0.6),
    "drill_steel": sol((128, 140, 156), (196, 208, 222), 0.6), "drill_bright": sol((186, 198, 212), (238, 244, 250), 0.6),
    "drill_gun": sol((78, 88, 104), (122, 134, 152), 0.7), "drill_rock": sol((104, 88, 82), (158, 136, 122), 0.8),
    "drill_rock2": sol((126, 104, 92), (182, 156, 136), 0.8), "drill_oil": sol((26, 24, 36), (56, 50, 74), 0.6),
    "drill_sheen": sol((74, 58, 132), (120, 92, 184), 0.6), "drill_sheen2": sol((34, 104, 128), (70, 160, 176), 0.6),
    "drill_orange": sol((214, 84, 24), (250, 134, 52), 0.6),
}
THEME = dict(rooster="Drillbeak", chicken="Drillbeak", size=1.95, boost="FULL TORQUE!",
             hits=dict(bale="DRILLED!", hurdle="CLANG!", mud="OIL SLICK!", roller="FLATTENED!"),
             sign="THE DRILLWORKS", signColor=(255, 214, 72), track=("Slate", ((112, 104, 102), (102, 95, 94))), infield=("Rock", (138, 114, 98)),
             glow=(112, 238, 255), tint=(255, 220, 170))
FACE = (1.16, 0.31, 0.04)

STEEL, YELLOW = (rgb(112, 124, 142), rgb(222, 230, 240)), (rgb(228, 150, 20), rgb(255, 212, 70))
DARK, HOT = (rgb(40, 42, 52), rgb(92, 98, 112)), (rgb(226, 74, 20), rgb(255, 164, 60))


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Screw:
    """A drill from a to b: a cone r wide with a thread wound round it."""

    def __init__(self, a, b, r, turns, depth=0.24, power=0.85, foot=0.0):
        self.a, d = np.array(a, float), np.array(b, float) - np.array(a, float)
        self.L, self.r, self.turns, self.depth, self.power = np.linalg.norm(d), r, turns, depth, power
        self.d, self.foot = d / self.L, foot            # foot: how far up the thread begins
        self.u = np.cross(self.d, (1.0, 0, 0))
        self.u /= np.linalg.norm(self.u)
        self.v = np.cross(self.d, self.u)

    def local(self, P):
        q = P - self.a
        return q @ self.d, np.hypot(q @ self.u, q @ self.v), np.arctan2(q @ self.v, q @ self.u)

    def crest(self, P):
        """1 on the thread, 0 in the groove."""
        h, _, a = self.local(P)
        c = 0.5 + 0.5 * np.cos(a - 2 * np.pi * self.turns * h / self.L)
        return c * smoothstep(self.foot, self.foot + 0.06, h) if self.foot else c

    def __call__(self, P):
        h, d, _ = self.local(P)
        t = np.clip(1 - h / self.L, 0, 1)
        r = self.r * t ** self.power * (1 - self.depth + 2 * self.depth * smoothstep(0.25, 0.75, self.crest(P))) + 0.006
        return bc.smax((d - r) * 0.62, np.maximum(-h, h - self.L), 0.008)


def wing_edge(P):
    """The outline of a wing, one smooth leaf: below 0 inside it, about -0.16 in the middle."""
    return sd_ellipsoid(np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1), (0.3, -0.12, 0.975), (0.24, 0.345, 0.168), rot_x(-10))


def plate_wings(bird, parts, gap=0.05, thick=0.058):
    """The chicken's folded wings, but thicker and standing well clear of the body, so that neither the mesh nor the paint
    of the one runs into the other. Also used by geode.py and magnet.py."""
    def sdf(sx):
        def f(P):
            d = bird.torso_sdf(P)
            off = gap * smoothstep(1.095, 1.02, P[:, 2] - 0.06 * (P[:, 1] + 0.1))
            return bc.smax(np.abs(d - off - thick / 2) - thick / 2, np.maximum(wing_edge(P), -P[:, 0] * sx), 0.03)
        return f
    for p in parts:
        if p.region == "wing":
            p.sdf = sdf(SIDES[p.name[-1]])
    return parts


class Bird(RaceChicken):
    """Drillbeak: a tunnel machine that hatched. Goes round nothing."""
    VARIANTS = ["Drillbeak"]
    TARGET_TRIS = 5800
    TRIS = (2000, 8000)
    HI = (0.75, 0.95, 2.5)
    DROP = ("comb", "wattle", "tail")
    IRIS = rgb(255, 120, 40)
    PAL = dict(base=rgb(246, 176, 36), light=rgb(255, 214, 82), deep=rgb(190, 116, 22), neck=rgb(246, 176, 36), edge=rgb(222, 142, 20),
        tail=rgb(120, 130, 146), leg=rgb(104, 114, 132), beak=rgb(250, 134, 40), comb=rgb(150, 160, 176))
    HORN = Screw((0, 0.405, 1.8), (0, 0.63, 2.4), 0.15, 3.4, 0.22, 0.95, 0.05)
    BEAK = Screw((0, 0.6, 1.572), (0, 0.79, 1.53), 0.052, 1.8, 0.2, 0.9)

    def build_parts(self):
        return plate_wings(self, super().build_parts())

    def extras(self):
        w = const_w(Head=1)
        top = np.array((0, 0.4, 1.715))
        tilt = rot_x(-17)

        def disc(P, r, z0, z1, k=0.012):
            q = (P - top) @ tilt
            return bc.smax(np.hypot(q[:, 0], q[:, 1] * 0.94) - r, np.abs(q[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2, k)
        out = [Part("cap", lambda P: disc(P, 0.205, -0.045, 0.012), 0.0, w, "yellow", tau=0.006),
               Part("dome", lambda P: bc.smax(sd_ellipsoid((P - top) @ tilt, (0, 0, 0), (0.172, 0.178, 0.1)), -((P - top) @ tilt)[:, 2], 0.01), 0.0, w, "yellow", tau=0.006),
               Part("chuck", cone((0, 0.41, 1.8), (0, 0.432, 1.86), 0.125, 0.115), 0.0, w, "dark", tau=0.006),
               Part("horn", self.HORN, 0.0, w, "horn", tau=0.006),
               Part("sheath", self.BEAK, 0.0, w, "sheath", tau=0.006)]

        def breast(P):                                          # a thick steel plate on the front, with an edge to it
            d = np.abs(self.torso_sdf(P) - 0.012) - 0.026
            return bc.smax(d, 0.27 - P[:, 1] - 0.25 * np.maximum(0.9 - P[:, 2], 0), 0.012)
        out.append(Part("breast", breast, 0.0, const_w(Chest=0.7, Spine=0.3), "plate", tau=0.006))
        b = const_w(Hips=1)
        for y, r in ((-0.12, 0.028), ):                          # one broad girdle round the middle
            out.append(Part("girdle", (lambda y, r: lambda P: bc.smax(np.abs(self.torso_sdf(P) - 0.006) - r, np.abs(P[:, 1] - y + 0.18 * (P[:, 2] - 0.95)) - 0.042, 0.01))(y, r), 0.0, const_w(Spine=0.5, Hips=0.5), "steel", tau=0.006))
        out.append(Part("lampfoot", cone((0, -0.02, 1.24), (0, -0.03, 1.33), 0.09, 0.075), 0.0, const_w(Spine=0.6, Hips=0.4), "dark", tau=0.006))
        out.append(Part("lamp", lambda P: sd_ellipsoid(P, (0, -0.035, 1.375), (0.068, 0.068, 0.085)), 0.0, const_w(Spine=0.6, Hips=0.4), "lamp", tau=0.006))
        tail, hot = const_w(Tail1=0.5, Tail2=0.5), []
        out.append(Part("manifold", cone((0, -0.36, 1.1), (0, -0.52, 1.22), 0.17, 0.12), 0.03, const_w(Hips=0.5, Tail1=0.5), "dark", tau=0.01))
        for i, (sx, a, L, r) in enumerate(((0, 58, 0.86, 0.082), (-1, 42, 0.7, 0.07), (1, 42, 0.7, 0.07))):
            t = np.radians(a)
            p0 = np.array((sx * 0.09, -0.44, 1.15))
            d = np.array((sx * 0.42, -np.cos(t), np.sin(t)))
            d /= np.linalg.norm(d)
            n = np.array((0, 0.55, 0.83))                       # stacks bend up at the end, like a rooster's sickles do
            p1, p2 = p0 + d * L * 0.55, p0 + d * L * 0.8 + n * L * 0.2
            out.append(Part("pipe", path([tuple(p0), tuple(p1), tuple(p2)], [r * 0.82, r * 0.82, r * 0.82]), 0.0, tail, "pipe", tau=0.006))
            m0, m1 = p0 + d * L * 0.2, p0 + d * L * 0.47         # the silencer
            out.append(Part("muff", cone(tuple(m0), tuple(m1), r * 1.42, r * 1.42), 0.0, tail, "muff", tau=0.006))
            e = (p2 - p1) / np.linalg.norm(p2 - p1)
            tip, ax = p2 + e * 0.015, e                         # a flared mouth, cut off straight, and it is hot in there

            def mouth(P, r0, r1, z0, z1, tip=tip, ax=ax):
                q = P - tip
                h = q @ ax
                d = np.linalg.norm(q - h[:, None] * ax, axis=1)
                return bc.smax((d - r0 - (r1 - r0) * np.clip(h / 0.13, 0, 1)) * 0.9, np.maximum(z0 - h, h - z1), 0.006)
            out.append(Part("tip", (lambda m, r: lambda P: m(P, r * 0.98, r * 1.5, 0, 0.13))(mouth, r), 0.0, tail, "mouth", tau=0.006))
            hot.append((tip + ax * 0.13, ax, r * 1.12))
        self.hot = hot
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        wing = region == "wing"
        paint = mix(YELLOW[0], YELLOW[1], smoothstep(-0.5, 0.7, N[:, 2]))
        col = np.where(wing[:, None], paint, col)
        lane = ((y + 0.4 * (z - 0.97)) / 0.3 + 0.52) % 1    # two broad warning stripes over the end of the wing
        col = np.where((wing & (lane < 0.5) & (y < 0.02) & (z - 0.06 * (y + 0.1) < 1.05))[:, None], mix(DARK[0], DARK[1], 0.6 * smoothstep(-0.5, 0.7, N[:, 2])), col)
        neck = np.isin(region, ["neck"])
        rung = 0.5 + 0.5 * np.cos((z + 0.35 * (y - 0.3)) * 2 * np.pi / 0.085)
        col = np.where((neck & (z > 1.1) & (z < 1.49))[:, None], mix(DARK[0], DARK[1], 0.75 * rung), col)
        col = dress(col, region, N, {"steel": STEEL, "dark": DARK, "plate": STEEL, "pipe": STEEL, "muff": DARK, "yellow": YELLOW, "mouth": STEEL, "drum": STEEL, "lamp": (rgb(96, 214, 240), rgb(206, 252, 255))})
        for name, screw, lo, hi in (("horn", self.HORN, STEEL[0] * 0.55, STEEL), ("sheath", self.BEAK, STEEL[0] * 0.55, STEEL)):
            c = screw.crest(P)
            col = np.where((region == name)[:, None], mix(lo, mix(hi[0], hi[1], smoothstep(-0.5, 0.7, N[:, 2] + 0.3 * N[:, 1])), smoothstep(0.35, 0.55, c)), col)
        h, _, _ = self.HORN.local(P)
        col = mix(col, STEEL[1], (region == "horn") * smoothstep(0.52, 0.54, h))
        col = np.where(((region == "horn") & (h < 0.05))[:, None], mix(DARK[0], DARK[1], 0.4), col)      # the chuck that holds it
        for at, ax, r in self.hot:
            q = P - at
            h = q @ ax
            inside = (region == "mouth") * (np.linalg.norm(q - h[:, None] * ax, axis=1) < r) * (h < 0.03) * (h > -0.04) * (N @ ax > 0.3)
            col = mix(col, rgb(255, 128, 36), inside.astype(float))
        plate = region == "plate"
        chev = np.abs((((z + 0.75 * np.abs(x)) / 0.17) % 1) - 0.5) * 0.17    # warning chevrons down the front
        sign_ = plate * smoothstep(0.19, 0.18, np.abs(x)) * smoothstep(1.06, 1.05, z + 0.75 * np.abs(x)) * smoothstep(0.71, 0.72, z + 0.75 * np.abs(x))
        col = mix(col, mix(DARK[0], YELLOW[1], smoothstep(0.038, 0.046, chev)), sign_)
        face = (y < 0.53) & (z < 1.68) & (z > 1.5) & np.isin(region, ["sheath", "horn", "dark", "yellow", "steel"])
        col = np.where(face[:, None], paint, col)
        root = (region == "sheath") & (y < 0.612) & (z > 1.46) & (z < 1.64) & (y >= 0.53)
        return np.where((root | (region == "beak"))[:, None], mix(rgb(224, 98, 22), rgb(255, 172, 66), smoothstep(-0.5, 0.7, N[:, 2])), col)


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def screw(k, M, r, h, core, flight, turns=3.0, fin=0.3, waist=0.0, per=12, k2=None, sides=12, tip=True):
    """A drill along M's Z: a cone (waist: how much of its width is left at the end) and one broad thread round it."""
    end = r * waist
    prof = [(r * (1 - fin) * 0.98, 0), (r * (1 - fin), h * 0.02)] + [((r + (end - r) * t) * (1 - fin), h * t) for t in (0.35, 0.7)] + [(max(end * (1 - fin), r * 0.05), h)]
    k.lathe(prof + ([(0, h + r * 0.12)] if tip else []), sides, core, M=M)
    n, rings = max(6, int(turns * per)), []
    pitch = h / turns
    for i in range(n + 1):
        t = i / n
        a, z = TAU * turns * t, h * (0.02 + 0.93 * t)
        q = (r + (end - r) * t)
        out, inn = q * min(1.0, 0.35 + t * n / 3) if i < 2 else q, q * (1 - fin) * 0.9
        w = pitch * 0.24 * (0.55 + 0.45 * q / r)
        e = V(math.cos(a), math.sin(a), 0)
        rings.append([M @ (e * inn + V(0, 0, z - w)), M @ (e * out + V(0, 0, z - w * 0.3)), M @ (e * out + V(0, 0, z + w * 0.3)), M @ (e * inn + V(0, 0, z + w))])
    (k2 or k).loft(rings, flight)


def hazard(k, M, w, h, d, n=4, both=True, lean=0.6, base="drill_yellow", bar="drill_dark"):
    """A board in M's XZ plane, facing -Y, with n broad slanted stripes. They stand a hair proud of it."""
    k.box((w, d, h), (0, 0, 0), base, 0.03, M=M)
    pitch, half, sl = w / n, w / n * 0.25, h * lean
    H, W = h / 2 - 0.035, w / 2 - 0.035
    for i in range(n + 1):
        c = -w / 2 + pitch * i
        quad = [(c - half - sl / 2, -H), (c + half - sl / 2, -H), (c + half + sl / 2, H), (c - half + sl / 2, H)]
        for lim, sgn in ((-W, 1), (W, -1)):                     # cut off at the board's ends
            out = []
            for a, b in zip(quad, quad[1:] + quad[:1]):
                ina, inb = (a[0] - lim) * sgn >= 0, (b[0] - lim) * sgn >= 0
                if ina:
                    out.append(a)
                if ina != inb:
                    t = (lim - a[0]) / (b[0] - a[0])
                    out.append((lim, a[1] + (b[1] - a[1]) * t))
            quad = out
            if not quad:
                break
        if len(quad) >= 3:
            for y0, y1 in ((-d / 2 - 0.025, -d / 2 + 0.02),) + (((d / 2 - 0.02, d / 2 + 0.025),) if both else ()):
                k.prism(quad, y0, y1, bar, axis="Y", M=M)


def beacon(s, at, r=0.3, M=None):
    k, M = s.k, Matrix.Translation(at) @ (M or Matrix.Identity(4))
    k.lathe([(r * 1.25, 0), (r * 1.25, r * 0.4), (r, r * 0.5)], 12, "drill_dark", M=M)
    s.part("Glow").lathe([(r * 0.95, r * 0.4), (r * 0.95, r * 1.2), (r * 0.6, r * 1.75), (0, r * 1.95)], 12, "r_glow", M=M)


def flange(k, M, r, t=0.24, key="drill_dark"):
    k.lathe([(r, -t / 2), (r, t / 2)], 12, key, M=M)


def cutter(s, M, r, blades=5, t=0.5):
    """The face of a tunnel machine, looking along M's Z: a dished plate, broad blades and a drill in the middle."""
    k, g = s.k, s.part("Glow")
    k.lathe([(r * 0.93, -t), (r, -t * 0.8), (r, t * 0.1), (r * 0.9, t * 0.3), (r * 0.82, t * 0.3), (r * 0.76, 0), (0, t * 0.25)], 24, "drill_gun", M=M)
    k.lathe([(r * 1.0, -t * 0.7), (r * 1.05, -t * 0.6), (r * 1.05, -t * 0.1), (r, 0)], 24, "drill_yellow", M=M, caps=False)
    for i in range(blades):
        P = M @ Matrix.Rotation(TAU * i / blades, 4, "Z")
        lo = [P @ V(r * 0.16, -r * 0.14, 0), P @ V(r * 0.9, -r * 0.2, 0), P @ V(r * 0.93, r * 0.12, 0), P @ V(r * 0.16, r * 0.14, 0)]
        hi = [P @ V(r * 0.16, -r * 0.08, t * 1.05), P @ V(r * 0.88, -r * 0.05, t * 0.8), P @ V(r * 0.9, r * 0.06, t * 0.8), P @ V(r * 0.16, r * 0.1, t * 1.05)]
        k.loft([lo, hi], "drill_yellow")
    torus(g, M @ Matrix.Translation((0, 0, t * 0.75)), r * 0.45, r * 0.055, "r_glow", 20, 5)
    k.lathe([(r * 0.38, 0), (r * 0.38, t * 1.3)], 14, "drill_dark", M=M)
    screw(k, M @ Matrix.Translation((0, 0, t * 1.25)), r * 0.35, r * 1.05, "drill_gun", "drill_bright", 2.4, 0.36, 0.06)


def lamp(s, M, w=1.0):
    """A work light looking along M's Z."""
    k = s.k
    k.box((w * 1.15, w * 0.8, w * 0.42), (0, 0, 0), "drill_dark", 0, M=M)
    s.part("Glow").box((w * 0.92, w * 0.58, w * 0.12), (0, 0, w * 0.22), "r_glow", 0, M=M)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # tunnel closed, bird crossing
    k = s.k
    for x in (-2.2, 2.2):
        k.box((0.62, 1.7, 0.28), (x, 0, 0.14), "drill_dark", 0.06)
        k.box((0.32, 0.36, 1.75), (x, 0, 1.0), "drill_gun", 0.04)
        beacon(s, (x, 0, 1.84), 0.23)
    hazard(k, Matrix.Translation((0, -0.05, 1.44)), 4.72, 0.72, 0.2, 5)
    screw(k, Matrix.Translation((-1.98, 0, 0.62)) @ Y90, 0.36, 3.96, "drill_gun", "drill_bright", 5, 0.4, 1.0, 10, sides=8, tip=False)


def bale(s):                                                # a mole that wants you out of its way
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):                                       # its tracks
        prof = [(-1.35, 0.28), (-1.05, 0), (1.05, 0), (1.4, 0.3), (1.4, 0.85), (1.1, 1.18), (-1.1, 1.18), (-1.4, 0.88)]
        k.prism(prof, e * 1.62 - 0.46, e * 1.62 + 0.46, "drill_dark")
        for y, z in ((-0.72, 0.6), (0.72, 0.6)):
            k.lathe([(0.4, 0), (0.4, 0.09), (0.16, 0.13)], 14, "drill_yellow", M=Matrix.Translation((e * 2.07, y, z)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"))
        for y, z, a in ((-1.2, 1.0, 0.75), (-0.4, 1.24, 0), (0.4, 1.24, 0), (1.2, 1.02, -0.75), (-1.42, 0.55, 1.45)):
            k.box((1.0, 0.36, 0.14), (0, 0, 0), "drill_gun", 0, M=Matrix.Translation((e * 1.62, y, z)) @ Matrix.Rotation(a, 4, "X"))
    T = Matrix.Translation((0, 0.15, 2.35)) @ X90 @ Matrix.Rotation(0.06, 4, "X")
    k.lathe([(1.2, -1.35), (1.5, -1.0), (1.55, 0.5), (1.38, 0.72)], 18, "drill_yellow", M=T)      # the hull
    for z in (-0.65, 0.25):
        k.lathe([(1.5, -0.13), (1.62, -0.1), (1.62, 0.1), (1.5, 0.13)], 20, "drill_dark", M=T @ Matrix.Translation((0, 0, z)), caps=False)
    torus(g, T @ Matrix.Translation((0, 0, 0.76)), 1.27, 0.09, "r_glow", 20, 4)
    screw(k, T @ Matrix.Translation((0, 0, 0.72)), 1.2, 1.9, "drill_gun", "drill_bright", 2.6, 0.34, 0.06, 13)
    k.lathe([(0.17, 0), (0.17, 0.62), (0.26, 0.74), (0.26, 0.92), (0, 0.92)], 9, "drill_steel", at=(0.8, 0.6, 3.5))
    beacon(s, (-0.35, 0.35, 3.82), 0.32)
    hazard(k, Matrix.Translation((0, -1.28, 0.72)) @ Matrix.Rotation(-0.25, 4, "X"), 2.5, 0.8, 0.24, 3, False)   # its bumper
    k.box((2.4, 2.4, 0.9), (0, 0.1, 0.75), "drill_gun", 0.1)


def mud(s):                                                 # something has sprung a leak
    puddle(s, "drill_oil", "drill_rock", seed=8, wob=0.09)
    k = s.k
    for q, z, key in ((1.5, 0.135, "drill_sheen"), (1.18, 0.15, "drill_sheen2"), (0.86, 0.165, "drill_oil")):   # a slow rainbow on it
        k.loft([ring(20, r, z, 0.13, 4, (-0.1, 0.15), 1.28) for r in (q, 0.02)], key, caps=False)
    torus(s.part("Glow"), Matrix.Translation((0, 0, 0.13)) @ Matrix.Diagonal((1, 1.28, 1, 1)), 1.72, 0.045, "r_glow", 26, 4)
    k.tube([(2.35, 2.55, 0.3), (1.6, 1.95, 0.3), (1.25, 1.55, 0.24)], 0.25, "drill_yellow", 10)
    flange(k, along((1.5, 1.86, 0.3), (-0.75, -0.6, 0)), 0.32, 0.2)
    rocks(s, "drill_rock2", ((-2.0, -1.7, 0.75), (1.9, -1.9, 0.6), (-2.0, 1.9, 0.6)))


def boost(s):                                               # a fresh bit, still hot
    k, g = s.k, s.part("Glow")
    k.lathe([(0.2, 0), (0.24, 0.06), (0.24, 0.55)], 6, "drill_bright")
    k.lathe([(0.46, 0), (0.62, 0.12), (0.62, 0.34), (0.5, 0.44)], 14, "drill_dark", at=(0, 0, 0.46))
    screw(k, Matrix.Translation((0, 0, 0.88)), 0.68, 1.9, "drill_yellow", "r_glow", 2.6, 0.32, 0.05, 14, g)
    k.lathe([(0.52, 0), (0.57, 0.06), (0.52, 0.12)], 14, "drill_bright", at=(0, 0, 0.6 + 0.26), caps=False)


def roller(s):                                              # the head of the big one, off for a walk
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0, 0, 1.9)) @ X90
    k.lathe([(1.5, -1.25), (1.68, -1.05), (1.68, 1.05), (1.5, 1.25)], 24, "drill_gun", M=M)
    for z in (-1.0, 1.0):
        k.lathe([(1.62, -0.17), (1.8, -0.13), (1.8, 0.13), (1.62, 0.17)], 24, "drill_yellow", M=M @ Matrix.Translation((0, 0, z)), caps=False)
    for i in range(8):                                      # broad ribs that wind round it
        rows = []
        for j in range(4):
            a, z = TAU * i / 8 + j * 0.2, -0.86 + 1.72 * j / 3
            rows.append([M @ V(math.cos(a + d) * q, math.sin(a + d) * q, z) for d, q in ((-0.2, 1.6), (-0.1, 1.9), (0.1, 1.9), (0.2, 1.6))])
        k.loft(rows, "drill_bright" if i % 2 else "drill_yellow")
    for e in (-1, 1):                                       # both ends cut
        F = M if e > 0 else M @ Matrix.Rotation(math.pi, 4, "X")
        F = F @ Matrix.Translation((0, 0, 1.22))
        for i in range(4):
            P = F @ Matrix.Rotation(TAU * i / 4, 4, "Z")
            k.loft([[P @ V(x, y, z) for x, y in ((0.3, -0.28), (1.42, -0.42), (1.42, 0.24), (0.3, 0.26))] for z in (0,)] + [[P @ V(x, y, 0.26) for x, y in ((0.3, -0.14), (1.34, -0.14), (1.34, 0.12), (0.3, 0.16))]], "drill_yellow")
        k.lathe([(0.55, 0), (0.55, 0.34), (0.44, 0.42)], 14, "drill_dark", M=F)
        g.lathe([(0.36, 0.4), (0.3, 0.52), (0, 0.56)], 14, "r_glow", M=F)


def rail(s):                                                # the mains
    k = s.k
    k.box((0.95, 0.95, 0.3), (-4.0, 0, 0.15), "drill_dark", 0.06)
    k.lathe([(0.34, 0), (0.34, 2.55)], 12, "drill_yellow", at=(-4.0, 0, 0.2))
    for z in (0.62, 1.42):
        k.lathe([(0.37, 0), (0.37, 0.42)], 12, "drill_dark", at=(-4.0, 0, z))
    beacon(s, (-4.0, 0, 2.7), 0.26)
    k.tube([(-4.0, 0, 2.2), (4.0, 0, 2.2)], 0.3, "drill_steel", 10)
    k.tube([(-4.0, 0, 0.95), (4.0, 0, 0.95)], 0.19, "drill_orange", 9)
    for x in (-1.6, 1.6):                                   # couplings, and a bracket under each
        for d in (-0.15, 0.15):
            flange(k, Matrix.Translation((x + d, 0, 2.2)) @ Y90, 0.44, 0.2, "drill_dark" if d < 0 else "drill_yellow")
        k.box((0.3, 0.34, 1.9), (x, 0, 0.95), "drill_gun", 0.04)
    s.part("Glow").box((2.4, 0.07, 0.13), (0, -0.31, 2.2), "r_glow", 0)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):                                       # a derrick on each side, with its drill running down the middle
        c = e * 10.75
        k.box((3.7, 3.3, 0.9), (c, 0, 0.45), "drill_dark", 0.1)
        hazard(k, Matrix.Translation((c, -1.72, 0.98)), 3.3, 0.62, 0.3, 3, False)
        for a in (-1, 1):
            for b in (-1, 1):
                k.beam((c + a * 1.36, b * 1.22, 0.8), (c + a * 1.12, b * 1.0, 12.4), 0.36, 0.36, (0, 1, 0), "drill_yellow", 0)
        for z in (4.6, 8.4):
            q = 1.32 - 0.24 * z / 12
            for b in (-1, 1):
                k.box((q * 2 + 0.4, 0.3, 0.36), (c, b * q * 0.9, z), "drill_dark", 0)
                k.box((0.3, q * 1.8, 0.36), (c + b * q, 0, z), "drill_dark", 0)
        for z0, z1, f in ((1.0, 4.4, 1), (4.8, 8.2, -1), (8.6, 12.2, 1)):
            q0, q1 = 1.32 - 0.24 * z0 / 12, 1.32 - 0.24 * z1 / 12
            for b in (-1, 1):
                k.beam((c - f * q0, b * q0 * 0.9, z0), (c + f * q1, b * q1 * 0.9, z1), 0.2, 0.2, (0, 1, 0), "drill_yellow", 0)
        screw(k, Matrix.Translation((c, 0, 0.8)), 0.86, 11.4, "drill_gun", "drill_bright", 4.5, 0.42, 1.0, 8, sides=7, tip=False)
        k.box((3.3, 3.0, 0.7), (c, 0, 12.6), "drill_dark", 0.1)
        k.lathe([(1.25, 0), (1.35, 0.15), (1.35, 0.5), (1.1, 0.7)], 16, "drill_yellow", at=(c, 0, 12.95))
        torus(g, Matrix.Translation((c, 0, 13.72)), 1.12, 0.11, "r_glow", 16, 4)
        screw(k, Matrix.Translation((c, 0, 13.6)), 1.05, 4.0, "drill_gun", "drill_yellow", 2.8, 0.4, 0.05, 10, sides=10)
        k.beam((e * 9.4, 0, 9.9), (e * 6.6, 0, 12.5), 0.42, 0.5, (0, 1, 0), "drill_gun", 0.05)
        lamp(s, along((e * 4.6, -1.0, 13.6), (0, -1, -0.35)), 1.25)
        lamp(s, along((e * 7.2, -1.0, 13.6), (-e * 0.3, -1, -0.35)), 1.25)
    k.tube([(-9.6, 0.1, 12.9), (9.6, 0.1, 12.9)], 0.52, "drill_steel", 12)
    for x in (-8.3, -3.2, 3.2, 8.3):
        flange(k, Matrix.Translation((x, 0.1, 12.9)) @ Y90, 0.7, 0.4, "drill_yellow")
    cutter(s, Matrix.Translation((0, -0.55, 15.3)) @ X90, 2.35, 5, 0.55)
    k.lathe([(1.9, 0), (2.1, 0.2), (2.1, 1.0), (1.5, 1.4)], 20, "drill_dark", M=Matrix.Translation((0, 1.3, 15.3)) @ X90)
    sign(s, 11.0, key="drill_dark", frame="drill_yellow", y=-0.9)


def decora(s):                                              # breakthrough
    k, g = s.k, s.part("Glow")
    for at, size, key, yaw, tilt in (((0, 2.2, 0), (6.0, 3.4, 7.2), "drill_rock", 0.12, 0.0), ((-2.3, 0.9, 0), (3.0, 3.4, 6.0), "drill_rock2", 0.5, 0.06), ((2.3, 0.8, 0), (3.0, 3.2, 5.0), "drill_rock2", -0.45, 0.04),
                                     ((-1.5, 1.9, 5.0), (3.4, 3.2, 3.6), "drill_rock2", 0.7, 0.1), ((1.3, 2.0, 5.6), (3.4, 3.0, 3.9), "drill_rock", -0.5, -0.1), ((0.0, 1.0, 5.6), (2.6, 2.0, 1.9), "drill_rock2", 0.2, 0.2)):
        s.rock(size, at, key, yaw, tilt, 0.06)
    M = Matrix.Translation((0, -1.0, 3.7)) @ X90
    k.lathe([(2.6, -2.0), (2.6, 1.2)], 26, "drill_yellow", M=M)
    for z in (0.35, 1.1):
        k.lathe([(2.55, -0.2), (2.76, -0.16), (2.76, 0.16), (2.55, 0.2)], 26, "drill_dark", M=M @ Matrix.Translation((0, 0, z)), caps=False)
    cutter(s, M @ Matrix.Translation((0, 0, 1.75)), 2.7, 6, 0.6)
    for e in (-1, 1):
        lamp(s, along((e * 2.5, -1.4, 6.5), (e * 0.2, -1, -0.2)), 1.15)
        k.tube([(e * 2.5, -1.2, 6.2), (e * 2.4, -0.4, 5.4)], 0.14, "drill_dark", 6)
    for x, y, w in ((-2.6, -2.9, 1.5), (2.7, -2.8, 1.3)):
        s.rock((w, w * 0.85, w * 0.7), (x, y, 0), "drill_rock")


def decorb(s):                                              # night shift: a light mast, a spare bit and some pipe
    k = s.k
    for i in range(3):
        a = TAU * i / 3 + 0.5
        k.beam((0.75 + math.cos(a) * 0.95, 0.35 + math.sin(a) * 0.95, 0.08), (0.75, 0.35, 1.7), 0.16, 0.16, (0, 0, 1), "drill_dark", 0)
    k.tube([(0.75, 0.35, 1.2), (0.75, 0.35, 4.0)], 0.13, "drill_yellow", 8)
    k.box((2.0, 0.22, 0.22), (0.75, 0.35, 4.0), "drill_dark", 0.03)
    for e in (-1, 1):
        lamp(s, along((0.75 + e * 0.62, 0.12, 4.35), (e * 0.25, -1, -0.25)), 0.95)
    screw(k, along((-1.0, 0.95, 0.35), (-0.1, -0.25, 1)), 0.76, 2.7, "drill_gun", "drill_yellow", 2.6, 0.42, 0.05, 12)
    k.lathe([(0.75, -0.35), (0.85, -0.2), (0.85, 0.1), (0.7, 0.2)], 14, "drill_dark", at=(-1.0, 0.95, 0.35))
    for x, z in ((-1.35, 0.32), (-0.68, 0.32), (-1.02, 0.88)):   # their ends are capped
        M = Matrix.Translation((x + 0.25, -0.9, z)) @ X90 @ Matrix.Rotation(0.12, 4, "Y")
        k.lathe([(0.32, -0.95), (0.32, 0.95)], 10, "drill_steel", M=M)
        k.lathe([(0.34, 0), (0.34, 0.14), (0, 0.2)], 10, "drill_orange", M=M @ Matrix.Translation((0, 0, 0.88)))


# ---------------------------------------------------------------------------------------------------------------------
# Its bridges
# ---------------------------------------------------------------------------------------------------------------------
wall = lambda c0, c1, mortar, scale=0.6: ("stone", dict(c0=c0, c1=c1, mortar=mortar, scale=scale))
MATERIALS = dict(a=sol((132, 142, 156), (186, 196, 208), 0.7), b=sol((116, 126, 142), (168, 178, 192), 0.7), c=sol((146, 154, 166), (202, 210, 220), 0.7), beam=sol((50, 52, 62), (86, 90, 104), 0.7),
                 trim=sol((232, 158, 24), (255, 206, 62), 0.6), stone=wall((112, 98, 92), (164, 146, 132), (74, 64, 62)), block=sol((140, 128, 120), (188, 174, 162), 0.8), rock=sol((104, 88, 82), (158, 136, 122), 0.8))
LINE_ROPE, SWING = "drill_dark", ("chain", "drill_yellow")


def top(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.8, 0), (0.84, 0.1), (0.84, 0.3), (0.68, 0.42)], 14, "drill_dark")
    torus(g, Matrix.Translation((0, 0, 0.5)), 0.66, 0.08, "r_glow", 20, 5)
    screw(k, Matrix.Translation((0, 0, 0.42)), 0.62, 2.1, "drill_gun", "drill_yellow", 2.5, 0.42, 0.05, 13)


def hanging(s, x, z, i):
    k = s.k
    if i % 2:                                               # a site lamp in its cage
        k.lathe([(0.34, -0.36), (0.3, -0.16), (0.1, -0.04), (0, 0)], 10, "drill_yellow", at=(x, 0, z))
        s.part("Glow").lathe([(0, -0.92), (0.2, -0.82), (0.27, -0.6), (0.24, -0.34)], 10, "r_glow", at=(x, 0, z))
    else:
        k.lathe([(0.16, -0.3), (0.16, -0.02), (0, 0.03)], 8, "drill_dark", at=(x, 0, z))
        screw(k, Matrix.Translation((x, 0, z - 0.24)) @ Matrix.Rotation(math.pi, 4, "X"), 0.3, 0.86, "drill_gun", "drill_bright", 2.2, 0.34, 0.06, 9, sides=8)


def emblem(s, M):
    cutter(s, M @ X90, 0.95, 5, 0.22)
