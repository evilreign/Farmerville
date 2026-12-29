"""Tier 26: Snapcluck and the Hungry Garden, where the flowers come when you call them. Jaws, pitchers, brambles, nectar."""
import math

import numpy as np
from mathutils import Matrix, Vector

from race_chickens import (Part, RaceChicken, SIDES, bc, chain_w, cone as ccone, const_w, dress, mix, path, rgb, sd_ellipsoid, sd_sphere, smin, smoothstep)
from race_courses import TAU, V, along, cone, puddle, sign, smooth, sol, torus, vine
from race_courses2 import X90, Y90, ball
from race_w2.moth import curve, leafy, local, plate

PAINTS = {
    "flytrap_green": sol((74, 146, 54), (150, 212, 84), 0.7), "flytrap_deep": sol((34, 96, 56), (84, 160, 80), 0.8), "flytrap_lime": sol((150, 200, 62), (218, 244, 120), 0.7),
    "flytrap_red": sol((196, 34, 66), (250, 92, 104), 0.6), "flytrap_pink": sol((236, 106, 128), (255, 176, 176), 0.6), "flytrap_lash": sol((222, 220, 128), (255, 252, 200), 0.6),
    "flytrap_vine": sol((58, 112, 52), (118, 172, 74), 0.9), "flytrap_plum": sol((116, 38, 92), (182, 84, 142), 0.7), "flytrap_nectar": sol((236, 150, 30), (255, 218, 96), 0.6),
    "flytrap_soil": sol((92, 58, 56), (140, 96, 82), 1.0), "flytrap_fly": sol((40, 66, 92), (84, 128, 150), 0.6), "flytrap_wing": sol((206, 232, 240), (250, 255, 255), 0.5),
    "flytrap_thorn": sol((150, 60, 74), (228, 128, 112), 0.6),
}
THEME = dict(rooster="Snapcluck", chicken="Snapcluck", size=2.15, boost="NECTAR RUSH!", hits=dict(bale="CHOMP!", hurdle="SNAP!", mud="SLURP!", roller="PRICKLE!"),
             sign="HUNGRY GARDEN", signColor=(255, 248, 206), track=("Ground", ((126, 88, 80), (117, 81, 74))), infield=("Grass", (84, 150, 66)), glow=(255, 210, 70), tint=(214, 60, 80))
FACE = (1.12, 0.14, -0.02)

HOOD = curve([(0.0, -0.17), (0.13, -0.27), (0.29, -0.23), (0.4, -0.05), (0.42, 0.16), (0.34, 0.35), (0.19, 0.43), (0.05, 0.37), (-0.02, 0.22), (-0.03, 0.0)])
JAW = curve([(0.0, -0.1), (0.07, -0.18), (0.17, -0.17), (0.25, -0.09), (0.27, 0.0), (0.25, 0.09), (0.17, 0.17), (0.07, 0.18), (0.0, 0.1)])
LEAF = curve([(0, 0.02), (0.12, 0.09), (0.26, 0.1), (0.4, 0.05), (0.5, 0.0), (0.4, -0.05), (0.26, -0.1), (0.12, -0.09), (0, -0.02)])


class Bird(RaceChicken):
    """Snapcluck: does not peck at flies. Waits."""
    VARIANTS = ["Snapcluck"]
    TARGET_TRIS = 6300
    TRIS = (2000, 8000)
    LO, HI = (-0.76, -1.25, -0.03), (0.76, 0.85, 2.4)
    DROP = ("comb", "tail", "wattle")
    IRIS = rgb(255, 220, 60)
    PAL = dict(base=rgb(122, 192, 74), light=rgb(186, 230, 110), deep=rgb(66, 134, 62), neck=rgb(200, 232, 120), edge=rgb(46, 118, 64),
        tail=rgb(94, 164, 66), leg=rgb(124, 86, 76), beak=rgb(255, 190, 74), comb=rgb(226, 52, 78))
    HAT = tuple(map(np.array, ((0.02, 0.225, 1.64), (0.92, -0.16, 0.1), (-0.05, -0.34, 1.0))))
    # Each tail trap: where its hinge is, where it opens to, and the line its hinge lies on
    TRAPS = [tuple(map(np.array, q)) for q in (((0.24, -0.86, 1.78), (0.3, -0.62, 0.75), (0.93, 0.25, -0.1)), ((-0.3, -0.95, 1.36), (-0.35, -0.9, 0.3), (0.9, -0.35, 0.0)))]
    SYMMETRIC = False

    def hood(self, sx):
        return tuple(q * np.array((sx, 1, 1)) for q in self.HAT)

    def jaws(self):
        """at, along, hinge and side of each of the four lobes on the tail."""
        for i, (at, d, h) in enumerate(self.TRAPS):
            d, h = d / np.linalg.norm(d), h / np.linalg.norm(h)
            up = np.cross(h, d)
            for e in (-1, 1):
                yield i, e, at, d * math.cos(0.56) + up * e * math.sin(0.56), h

    def mouth(self, i):
        d = self.TRAPS[i][1]
        return d / np.linalg.norm(d)

    def extras(self):
        out = []
        w = const_w(Head=0.75, Neck2=0.25)
        for s, sx in SIDES.items():                         # the hood: two lobes open behind the head
            at, u, v = self.hood(sx)
            out.append(Part("lobe" + s, plate(HOOD, at, u, v, 0.034, -0.45 * sx, 0.02), 0.02, w, "lobe", tau=0.008))
            uu, vv, n = (np.asarray(q) for q in bc_frame(u, v))
            for a in (-52, -18, 16, 50, 84):
                t = math.radians(a)
                q = np.array((0.17 + math.cos(t) * 0.235, 0.09 + math.sin(t) * 0.315))
                d = np.array((math.cos(t), math.sin(t)))
                def spot(p, lift):
                    return tuple(at + uu * p[0] + vv * p[1] + n * (-0.45 * sx * (p[0] ** 2 + 0.5 * p[1] ** 2) - sx * lift))
                out.append(Part("lash", path([spot(q, 0), spot(q + d * 0.09, 0.01), spot(q + d * 0.17, 0.06)], [0.04, 0.034, 0.014]), 0.008, w, "lash", tau=0.006))
        out.append(Part("spine", path([(0, 0.13, 1.36), (0, 0.18, 1.55), (0, 0.13, 1.8), (0, 0.07, 1.98)], [0.07, 0.075, 0.06, 0.03]), 0.03, w, "vine", tau=0.01))
        for a, L in ((-38, 0.24), (0, 0.3), (38, 0.24)):    # three leaves for a comb
            t = math.radians(a)
            out.append(Part("crest", plate(LEAF * (L / 0.5, L / 0.36), (0, 0.4, 1.665), (math.sin(t), 0.12, math.cos(t)), (math.cos(t), 0.0, -math.sin(t)), 0.02, 0.3), 0.012, const_w(Head=1), "leaf", tau=0.008))
        out.append(Part("crestfoot", lambda P: sd_ellipsoid(P, (0, 0.415, 1.69), (0.1, 0.05, 0.05)), 0.02, const_w(Head=1), "leaf", tau=0.008))    # no gaps under them
        tail = const_w(Tail1=0.45, Tail2=0.55)
        for (at, d, _), pts in zip(self.TRAPS, ([(0.05, -0.38, 1.12), (0.14, -0.62, 1.2), (0.1, -0.82, 1.36), (0.14, -0.82, 1.58)], [(-0.05, -0.38, 1.1), (-0.16, -0.6, 1.02), (-0.22, -0.8, 1.08), (-0.22, -0.86, 1.24)])):
            p = pts + [tuple(at)]
            out.append(Part("vine", path([tuple(q) for q in smooth(p, [0.1, 0.066, 0.056, 0.052, 0.062], 3)[0]], smooth(p, [0.1, 0.066, 0.056, 0.052, 0.062], 3)[1]), 0.04, chain_w([pts[0], pts[1], pts[2], p[-1]], ["Tail1", "Tail1", "Tail2"], blend=0.4, start="Hips"), "vine", tau=0.01))
        for i, e, at, u, h in self.jaws():
            uu, vv, n = bc_frame(u, h)
            n = -n * e if np.dot(n, np.cross(h, u)) < 0 else n * e
            R = np.stack([uu, vv, n], 1)
            c = at + uu * 0.125 + n * 0.012
            out.append(Part("jaw", (lambda c, R: lambda P: sd_ellipsoid(P, c, (0.155, 0.185, 0.062), R))(c, R), 0.015, const_w(Tail2=1), "jaw%d%d" % (i, e > 0), tau=0.006))
            m = self.mouth(i)
            for t in (-1.0, 0.0, 1.0):
                g = uu * math.cos(t) + vv * math.sin(t)
                q = c + uu * math.cos(t) * 0.14 + vv * math.sin(t) * 0.165
                k = n if np.dot(n, c - at - m * 0.1) < 0 else -n          # they curl over the mouth
                out.append(Part("lash2", path([tuple(q), tuple(q + g * 0.075 + k * 0.01), tuple(q + g * 0.125 + k * 0.06)], [0.032, 0.028, 0.014]), 0.006, const_w(Tail2=1), "lash", tau=0.006))
        for sx, a, L in ((-1, 22, 0.5), (1, 22, 0.5), (0, 48, 0.56), (-0.6, 62, 0.4), (0.6, 62, 0.4)):    # a rosette of leaves at the rump
            t = math.radians(a)
            u = np.array((sx * 0.75, -math.cos(t), math.sin(t)))
            v = np.array((1.0, sx * 0.6, -sx * 0.45))
            out.append(Part("tleaf", plate(LEAF * (L / 0.5, L / 0.3), (sx * 0.05, -0.4, 1.12), u, v, 0.022, 0.35 if np.cross(u, v)[2] < 0 else -0.35), 0.02, const_w(Tail1=0.8, Hips=0.2), "leaf", tau=0.008))
        for s, sx in SIDES.items():
            for y, z, L, b in ((0.02, 1.04, 0.52, "Lower"), (0.0, 0.92, 0.42, "Lower")):    # the wings are leaves
                out.append(Part("wleaf", plate(LEAF * (L / 0.5, L / 0.42), (sx * 0.36, y, z), (sx * 0.22, -0.95, -0.3 if z < 1 else 0.12), (sx * 0.1, 0.05, 1), 0.02, 0.0), 0.012, const_w(**{f"Wing{s}_{b}": 1}), "leaf", tau=0.008))
            for y, z, d in ((-0.12, 0.33, (0.13, -0.04, 0.06)), (-0.06, 0.22, (0.12, 0.02, 0.05)), (-0.15, 0.36, (0.01, -0.13, 0.06))):    # thorns
                a = np.array((sx * 0.175, y, z))
                out.append(Part("thorn", ccone(tuple(a), tuple(a + np.array(d) * (sx, 1, 1)), 0.036, 0.01), 0.01, const_w(**{f"Leg{s}_Foot": 1}), "thorn", tau=0.006))
            out.append(Part("cuff", (lambda sx: lambda P: sd_ellipsoid(P, (sx * 0.165, -0.03, 0.57), (0.1, 0.12, 0.075)))(sx), 0.025, const_w(**{f"Leg{s}_Lower": 0.85, "Hips": 0.15}), "cuff", tau=0.012))
        return out

    def shade(self, col, region, P, N, fp):
        red, rose, green, deep, lime = rgb(206, 30, 62), rgb(255, 112, 118), rgb(104, 180, 70), rgb(48, 122, 62), rgb(206, 238, 120)
        body = np.isin(region, ["body", "drum"])
        col = mix(col, rgb(226, 242, 150), body * smoothstep(0.15, 0.5, P[:, 1]) * smoothstep(1.2, 0.9, P[:, 2]) * 0.8)

        stripe = np.cos((P[:, 1] + 0.55 * (P[:, 2] - 0.95) ** 2 * 3 + 0.2) * 17)   # broad stripes over the back, like a melon's
        col = mix(col, deep, 0.45 * (region == "body") * smoothstep(0.1, 0.7, stripe) * smoothstep(0.88, 1.06, P[:, 2]) * smoothstep(0.3, 0.1, P[:, 1]))

        def lobe(col, at, u, v, side, mask, r):
            a, b, _ = local(P, at, u, v)
            n = bc_frame(u, v)[2]
            inside = (N @ n) * side < -0.05
            q = np.hypot(a - 0.42 * r, b)
            c = np.where(inside[:, None], mix(red, rose, smoothstep(0.5 * r, 1.0 * r, q)), mix(deep, green, smoothstep(0.1 * r, 0.9 * r, a)))
            c = np.where((~inside)[:, None], mix(c, lime, smoothstep(0.8 * r, 1.05 * r, q) * 0.8), c)
            return np.where(mask[:, None], c, col)
        for sx in (-1, 1):
            at, u, v = self.hood(sx)
            col = lobe(col, at + v * 0.08, u, v, sx, (region == "lobe") & (P[:, 0] * sx > 0), 0.4)
        for i, e, at, u, h in self.jaws():
            n = bc_frame(u, h)[2]
            m = self.mouth(i)
            n = n if n @ (m - u * (m @ u)) > 0 else -n
            c = np.where(((N @ n) > 0.3)[:, None], mix(red, rose, smoothstep(0.1, 0.24, (P - at) @ (u / np.linalg.norm(u)))), mix(deep, green, smoothstep(0.0, 0.2, (P - at) @ u)))
            col = np.where((region == "jaw%d%d" % (i, e > 0))[:, None], c, col)
        leaf = np.isin(region, ["leaf", "wing"])                 # its wings are leaves from the shoulder on
        col = np.where(leaf[:, None], mix(deep, rgb(142, 208, 84), smoothstep(-0.5, 0.8, N[:, 2] + 0.5 * np.abs(N[:, 0]))), col)
        return dress(col, region, N, {"lash": (rgb(238, 226, 130), rgb(255, 250, 196)), "vine": (deep, green), "thorn": (rgb(206, 52, 78), rgb(255, 140, 120)), "cuff": (deep, green)})


def bc_frame(u, v):
    from race_w2.moth import frame
    return frame(u, v)


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def trap(s, M, W, H, open_=0.6, lashes=6, n=8, m=4, t=0.07, lash=0.42, green="flytrap_green", red="flytrap_red", tooth="flytrap_lash", sides=5):
    """A flytrap: hinged along M's X, W to either side, opening towards +Z, its lobes H long."""
    k = s.k
    t *= H
    for e in (-1, 1):
        L = M @ Matrix.Rotation(-e * open_, 4, "X")
        def at(th, v, off):
            r = H * (0.16 + 0.84 * max(0, math.cos(th)) ** 0.75) * v
            return L @ V(W * math.sin(th) * (0.72 + 0.28 * v), e * (0.3 * H * math.sin(math.pi * min(1, v * 0.92)) * max(0.12, math.cos(th)) + off), r)
        ths = [-1.5 + 3.0 * i / n for i in range(n + 1)]
        for key, o0, o1, v1 in ((green, 0.0, t, 1.0), (red, -t, 0.012 * H, 0.985)):
            k.loft([[at(th, v1 * j / m, o1) for j in range(m + 1)] + [at(th, v1 * j / m, o0) for j in range(m, -1, -1)] for th in ths], key)
        if n > 5:
            k.tube([at(th, 1.0, 0) for th in ths], t * 1.25, "flytrap_lime", 4)
        for i in range(lashes):
            th = -1.2 + 2.4 * (i + (0.0 if e > 0 else 0.0)) / (lashes - 1)
            p = at(th, 1.0, 0)
            d = (L.to_3x3() @ V(math.sin(th) * 0.9, 0, 0.25 + math.cos(th))).normalized()
            c = (L.to_3x3() @ V(0, -e, 0)).normalized()
            q = lash * H
            vine(k, [p - d * q * 0.1, p + d * q * 0.45, p + d * q * 0.85 + c * q * 0.22, p + d * q + c * q * 0.55], [t * 1.35, t * 1.2, t * 0.8, t * 0.22], tooth, sides, 2)


def facing(at, d, roll=0.0):
    """A frame at `at` whose Z is d and whose X stays level."""
    d = Vector(d).normalized()
    x = V(0, 0, 1).cross(d)
    x = V(1, 0, 0) if x.length < 0.01 else x.normalized()
    if x.x < 0:
        x = -x
    y = d.cross(x)
    R = Matrix((x, y, d)).transposed().to_4x4()
    return Matrix.Translation(at) @ R @ Matrix.Rotation(roll, 4, "Z")


def pitcher(s, at, h, r, lean=(0.0, 0.0), key="flytrap_green", lip="flytrap_plum", sides=12, M=None):
    """A pitcher plant with a fat lip, a lid, and something sweet inside."""
    k = s.k
    M = (M or Matrix.Identity(4)) @ Matrix.Translation(at)
    prof = ((0.2, 0.0), (0.5, 0.12), (0.92, 0.32), (1.0, 0.5), (0.82, 0.72), (0.78, 0.86), (0.98, 0.98))
    rows = [[M @ V(lean[0] * z * z + math.cos(TAU * j / sides) * q * r, lean[1] * z * z + math.sin(TAU * j / sides) * q * r, z * h) for j in range(sides)] for q, z in prof]
    k.loft(rows[:5], key)
    k.loft(rows[4:] + [[M @ V(lean[0] + math.cos(TAU * j / sides) * 0.7 * r, lean[1] + math.sin(TAU * j / sides) * 0.7 * r, 0.9 * h) for j in range(sides)]], "flytrap_lime", caps=False)
    T_ = M @ Matrix.Translation((lean[0], lean[1], h * 0.98))
    torus(k, T_, r * 0.98, r * 0.2, lip, sides, 5)
    s.part("Glow").lathe([(r * 0.84, 0), (0, r * 0.1)], sides, "r_glow", M=T_ @ Matrix.Translation((0, 0, -0.03 * r)), caps=False)
    top_, back = T_ @ V(0, r * 0.95, 0.05 * r), T_.to_3x3()
    vine(k, [top_ - back @ V(0, 0, 0.2 * r), top_ + back @ V(0, r * 0.18, r * 0.5)], [r * 0.16, r * 0.12], key, 6, 2)
    n = 9                                                   # the lid: a domed leaf over the mouth
    C = T_ @ Matrix.Translation((0, r * 0.15, r * 0.98)) @ Matrix.Rotation(0.42, 4, "X")
    k.loft([[C @ V(math.cos(TAU * j / n) * q * r, math.sin(TAU * j / n) * q * r * 1.1, z * r) for j in range(n)] for q, z in ((0.9, -0.1), (1.1, 0.0), (0.85, 0.2), (0.35, 0.32))], lip)


def fly(s, M, q):
    """An optimist."""
    k = s.k
    M = M @ Matrix.Diagonal((q, q, q, 1))
    ball(k, (0, 0.25, 0), 0.34, "flytrap_fly", 8, 5, 0.9, M @ Matrix.Diagonal((1, 1.35, 1, 1)))
    ball(k, (0, -0.28, 0.05), 0.24, "flytrap_fly", 7, 4, 1.0, M)
    for e in (-1, 1):
        ball(k, (e * 0.16, -0.38, 0.12), 0.15, "flytrap_red", 6, 4, 1.0, M)
        k.loft([[M @ (V(e * 0.08, 0.0, 0.26) + V(e * 0.55, 0.62, 0.22) * t + V(-e * 0.62, 0.55, 0) * w * x + V(0, 0, z)) for x, z in ((-1, 0), (0, 0.04), (1, 0), (0, -0.03))] for t, w in ((0, 0.06), (0.4, 0.24), (0.8, 0.3), (1.1, 0.12))], "flytrap_wing")


def drop(k, M, h, key, sides=14):
    k.lathe([(0, 0), (0.2 * h, 0.05 * h), (0.32 * h, 0.2 * h), (0.33 * h, 0.36 * h), (0.24 * h, 0.58 * h), (0.11 * h, 0.8 * h), (0.0, h)], sides, key, M=M)


def rosette(k, at, r, n, w=0.28, up=0.5, seed=0.0, keys=("flytrap_deep", "flytrap_green"), rib=None):
    for i in range(n):
        a = TAU * i / n + seed
        leafy(k, (at[0] + math.cos(a) * r * 0.15, at[1] + math.sin(a) * r * 0.15, at[2] + 0.02), (math.cos(a), math.sin(a), up * (1 + 0.5 * (i % 2))), r, r * w, keys[i % 2], 0.4, rib, 4)


def coil(k, at, d, r, turns, t, key="flytrap_vine", rise=0.0):
    """A tendril curled up like a snail, in the plane of d and up, starting at `at`."""
    d = Vector(d).normalized()
    pts, rads = [], []
    n = int(turns * 9)
    for i in range(n + 1):
        f = i / n
        a, q = f * turns * TAU, r * (1 - 0.8 * f)
        pts.append(V(*at) + d * (math.sin(a) * q) + V(0, 0, r - math.cos(a) * q) + d.cross(V(0, 0, 1)) * rise * f)
        rads.append(t * (1 - 0.55 * f))
    k.tube(pts, rads, key, 6)


def thorn(k, at, d, h, r, key="flytrap_thorn"):
    d = Vector(d).normalized()
    at = V(*at)
    b = V(0, 0, 1) if abs(d.z) < 0.8 else V(0, 1, 0)
    k.tube([at - d * h * 0.15, at + d * h * 0.45, at + d * h + b * h * 0.18], [r, r * 0.62, r * 0.08], key, 5)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a bramble between two small ones who hope you trip
    k = s.k
    for e in (-1, 1):
        rosette(k, (e * 2.0, 0, 0), 0.75, 3, 0.32, 0.35, e)
        vine(k, [(e * 2.1, 0, 0), (e * 1.98, 0.05, 0.7), (e * 2.05, 0, 1.4)], [0.24, 0.17, 0.2], "flytrap_vine", 7, 3)
        trap(s, Matrix.Translation((e * 2.05, 0, 1.42)) @ Matrix.Rotation(e * 0.25, 4, "Z"), 0.54, 0.54, 0.55, 3, 5, 2, 0.1, 0.42, sides=4)
    vine(k, [(-1.95, 0, 1.18), (-0.9, 0.06, 1.3), (0.2, -0.06, 1.22), (1.1, 0.05, 1.32), (1.95, 0, 1.18)], [0.2] * 5, "flytrap_vine", 7, 3)
    vine(k, [(-1.95, 0.08, 0.95), (-0.9, -0.14, 1.12), (0.2, 0.2, 1.3), (1.1, -0.18, 1.14), (1.95, 0.05, 1.3)], [0.1] * 5, "flytrap_lime", 5, 3)
    for x, d in ((-1.1, (-0.1, -0.7, -0.6)), (0.0, (0.1, -0.8, -0.4)), (1.1, (0.1, -0.7, -0.6))):
        thorn(k, (x, -0.12, 1.2), d, 0.42, 0.13)
    s.part("Glow").tube([(-1.9, 0, 0.62), (0, 0, 0.5), (1.9, 0, 0.62)], 0.065, "r_glow", 6)


def bale(s):                                                # it has seen you
    k = s.k
    for a in (-0.35, 0.3, 1.0, 2.84, 3.5):
        leafy(k, (math.cos(a) * 0.5, 0.3 + math.sin(a) * 0.4, 0.05), (math.cos(a), math.sin(a) * 0.8, 0.5), 1.75, 0.5, "flytrap_deep" if abs(a - 1.6) > 1 else "flytrap_green", 0.35, n=4)
    k.lathe([(0.95, 0), (0.8, 0.5), (0.5, 1.0)], 10, "flytrap_vine", at=(0, 0.75, 0))
    trap(s, facing((0, 0.95, 1.55), (0, -0.86, 0.5)), 1.75, 2.35, 0.72, 5, 8, 3, 0.06, 0.38, sides=4)
    drop(s.part("Glow"), Matrix.Translation((0, 0.05, 1.35)), 1.0, "r_glow", 12)
    fly(s, Matrix.Translation((0.72, -1.0, 3.95)) @ Matrix.Rotation(0.5, 4, "Z") @ Matrix.Rotation(0.4, 4, "X"), 0.5)


def mud(s):                                                 # nectar. It is a trap too
    puddle(s, "flytrap_nectar", "flytrap_deep", seed=6, wob=0.06)
    k, g = s.k, s.part("Glow")
    from race_courses import ring
    g.loft([ring(18, r, z, 0.08, 2, (-0.25, 0.35), 1.3) for r, z in ((0.95, 0.125), (0.85, 0.15))], "r_glow")
    ball(k, (0.85, -1.1, 0.1), 0.36, "flytrap_nectar", 12, 6, 0.55)
    fly(s, Matrix.Translation((-0.35, -1.2, 0.2)) @ Matrix.Rotation(0.7, 4, "Z") @ Matrix.Rotation(-0.25, 4, "X"), 0.62)
    for a in (0.5, 1.5, 2.7, 3.8, 5.5):
        leafy(k, (math.cos(a) * 1.75, math.sin(a) * 2.3, 0.14), (math.cos(a), math.sin(a), 0.35), 0.75, 0.3, "flytrap_green", 0.55, n=3)


def boost(s):                                               # one golden drop
    k, g = s.k, s.part("Glow")
    drop(k, Matrix.Translation((0, 0, 0.1)), 2.35, "flytrap_nectar", 16)
    torus(g, Matrix.Translation((0, 0, 0.92)) @ Matrix.Rotation(0.25, 4, "Y"), 0.8, 0.065, "r_glow", 20, 5)
    for i in range(4):                                      # the calyx it falls from
        a = TAU * i / 4 + 0.4
        vine(k, [(0, 0, 2.5), (math.cos(a) * 0.3, math.sin(a) * 0.3, 2.42), (math.cos(a) * 0.52, math.sin(a) * 0.52, 2.0)], [0.12, 0.16, 0.03], "flytrap_green", 6, 3)
    vine(k, [(0, 0, 2.3), (0.02, 0, 2.6), (0.2, 0, 2.8)], [0.15, 0.1, 0.05], "flytrap_vine", 7, 3)
    k.loft([[V(-0.34 + 0.06 * z, -0.62 + 0.11 * abs(z - 0.75), 0.75 + z * 0.55) + V(x, y, 0) for x, y in ((-w, 0.03), (0, -0.03), (w, 0.03), (0, 0.12))] for z, w in ((0, 0.02), (0.4, 0.1), (1.0, 0.09), (1.4, 0.02))], "flytrap_lash")    # it shines


def roller(s):                                              # a bramble that has wound itself up
    k, C = s.k, Matrix.Translation((0, 0, 1.9))
    ball(k, (0, 0, 1.9), 1.36, "flytrap_deep", 14, 8)
    for i, (a, b) in enumerate(((0, 0.0), (0.3, 1.2), (1.35, 1.2), (2.4, 1.2), (0.8, 0.62), (2.1, 0.6))):
        R = C @ Matrix.Rotation(a, 4, "Y") @ Matrix.Rotation(b, 4, "X") @ X90
        torus(k if i else s.part("Glow"), R, 1.5 if i else 1.62, 0.23 if i else 0.09, ("r_glow", "flytrap_vine", "flytrap_green", "flytrap_vine", "flytrap_lime", "flytrap_green")[i], 16, 6)
    for i in range(6):
        a = TAU * i / 6 + 0.25
        for y in ((-0.7, 0.7) if i % 2 else (0.0,)):
            d = V(math.cos(a), y * 0.5, math.sin(a))
            thorn(k, V(0, y, 1.9) + V(math.cos(a), 0, math.sin(a)) * (1.5 - 0.25 * abs(y)), V(math.cos(a), y * 0.6, math.sin(a)), 0.42, 0.16)
    for e in (-1, 1):
        thorn(k, (0.1, e * 1.5, 1.9), (0.1, e, 0.2), 0.5, 0.2)


def rail(s):
    k = s.k
    pitcher(s, (-4.0, 0, 0), 2.5, 0.5, sides=10)
    for z, q, r in ((0.62, 1, 0.15), (1.95, -1, 0.17)):
        vine(k, [(-4.0, 0, z), (-2, 0.12 * q, z + 0.22 * q), (0, -0.08 * q, z - 0.16 * q), (2, 0.12 * q, z + 0.22 * q), (4.0, 0, z)], [r * 1.2, r, r, r, r * 1.2], "flytrap_vine", 7, 3)
    for x, e, t in ((-1.9, 1, 1.5), (1.9, -1, 1.5)):
        coil(k, (x, -0.04, 0.78), (e, 0, 0), 0.52, t, 0.11, "flytrap_lime")
    for x, z, e in ((-3.0, 1.75, 1), (0.0, 2.0, -1), (0.05, 1.8, 1), (3.0, 1.75, -1)):
        leafy(k, (x, -0.05, z), (e * 0.8, -0.35, 0.75), 0.85, 0.24, "flytrap_deep" if e > 0 else "flytrap_green", 0.3, n=4)
    thorn(k, (-0.8, -0.1, 0.55), (0, -0.6, 0.7), 0.38, 0.12)


JAMB = [(10.0, 0.0, 1.0), (10.05, 3.6, 1.8), (10.2, 7.0, 2.4), (9.6, 10.2, 2.6), (7.9, 12.4, 2.5), (5.2, 13.7, 2.3), (2.4, 14.15, 2.0), (0.0, 14.1, 1.7)]


def arch(s):                                                # please walk in
    k, g = s.k, s.part("Glow")
    line, wide = smooth([(x, 0, z) for x, z, _ in JAMB], [w for _, _, w in JAMB], 2)
    n = len(line)
    for e in (-1, 1):
        def at(i, v, off):
            """v runs across the lobe, front to back; off is towards the outside."""
            d = (line[min(i + 1, n - 1)] - line[max(i - 1, 0)]).normalized()
            o = V(d.z, 0, -d.x)
            p = line[i] + o * (0.95 * wide[i] / 2.6 * (1 - v * v) + 0.85 * wide[i] * ((1 - v) / 2) ** 1.4 + off) + V(0, v * wide[i] - 0.2, 0)
            return V(p.x * e, p.y, p.z)
        vs = (-1, -0.6, -0.15, 0.4, 1)
        for key, o0, o1, q in (("flytrap_green", 0.16, 0.42, 1.0), ("flytrap_red", -0.12, 0.18, 0.985)):
            k.loft([[at(i, v * q, o1) for v in vs] + [at(i, v * q, o0) for v in reversed(vs)] for i in range(n)], key)
        for v in (-1, 1):
            k.tube([at(i, v, 0.12) for i in range(n)], [0.32] * n, "flytrap_lime", 4)
        for j, i in enumerate((3, 5, 7, 9, 11)):
            p = at(i, -1, 0.15)
            o = (at(i, -1, 1.15) - p).normalized()
            L = (2.2, 2.3, 2.1, 1.7, 1.45)[j]
            vine(k, [p - o * 0.1 + V(0, 0.1, 0), p + o * L * 0.45 + V(0, -0.5, 0), p + o * L * 0.85 + V(0, -1.3, 0), p + o * L * 0.95 + V(0, -2.2, 0)], [0.4, 0.36, 0.25, 0.05], "flytrap_lash", 6, 2)
        vine(k, [(e * 13.4, 0.7, 0), (e * 11.9, 0.9, 2.6), (e * 12.6, 0.2, 5.6), (e * 11.9, 0.7, 8.6), (e * 11.6, 1.2, 11.2)], [0.85, 0.6, 0.5, 0.42, 0.2], "flytrap_vine", 8, 3)
        rosette(k, (e * 11.8, -0.3, 0), 2.7, 5, 0.26, 0.55, 0.3 * e)
        pitcher(s, (e * 13.2, -1.7, 0), 3.7, 0.85, (e * 0.3, 0), sides=11)
        k.tube([(e * 4.6, -0.4, 12.3), (e * 4.4, -0.2, 13.9)], 0.13, "flytrap_vine", 6)
        drop(g, Matrix.Translation((e * 7.4, -0.6, 10.3)), 1.35, "r_glow", 10)
        k.tube([(e * 7.4, -0.6, 11.5), (e * 7.2, -0.4, 13.0)], 0.07, "flytrap_vine", 5)
    vine(k, [(0, -2.15, 15.95), (0, -1.0, 15.75), (0, 0.4, 15.3), (0, 1.6, 14.5)], [0.45, 0.6, 0.6, 0.4], "flytrap_vine", 9, 3)    # the hinge
    fly(s, Matrix.Translation((0.15, -1.3, 16.6)) @ Matrix.Rotation(0.5, 4, "Z"), 1.0)
    sign(s, 11.0, key="flytrap_plum", frame="flytrap_vine", y=-0.8)


def decora(s):
    k = s.k
    rosette(k, (0, 0.2, 0), 3.4, 8, 0.24, 0.5, 0.2)
    neck = [(0.2, 0.6, 0), (-0.5, 0.9, 2.4), (0.6, 1.1, 5.0), (0.3, 0.9, 6.5)]
    vine(k, neck, [0.75, 0.52, 0.42, 0.5], "flytrap_vine", 9)
    for i in (1, 2):
        x, y, z = neck[i]
        thorn(k, (x + (0.35 if i == 1 else -0.3), y - 0.2, z), (1 if i == 1 else -1, -0.4, 0.3), 0.7, 0.24)
    trap(s, facing((0.3, 0.9, 6.7), (0, -0.7, 0.72)), 1.9, 2.4, 0.72, 5, 9, 4, 0.06, 0.38, sides=5)
    drop(s.part("Glow"), Matrix.Translation((0.3, -0.05, 6.75)), 1.05, "r_glow", 10)
    vine(k, [(-0.4, 0.2, 0), (-1.6, 0.0, 1.6), (-2.5, -0.2, 3.0), (-2.2, -0.2, 4.0)], [0.4, 0.3, 0.26, 0.28], "flytrap_vine", 7, 3)
    trap(s, facing((-2.2, -0.2, 4.05), (-0.25, -0.55, 0.8)), 0.85, 1.1, 0.6, 5, 6, 3, 0.075, 0.4, sides=4)
    pitcher(s, (2.35, -0.6, 0), 3.5, 0.85, (0.3, 0), sides=14)
    pitcher(s, (1.0, -1.9, 0), 1.8, 0.5, (0, 0), "flytrap_lime", "flytrap_red", 10)


def decorb(s):
    k = s.k
    pitcher(s, (-0.55, 0.2, 0), 3.1, 0.75, (-0.2, 0))
    pitcher(s, (0.75, -0.35, 0), 1.9, 0.55, (0.15, 0), "flytrap_lime", "flytrap_red", 10)
    rosette(k, (0, 0, 0), 1.7, 6, 0.26, 0.5, 0.35)
    vine(k, [(0.4, 0.4, 0), (0.85, 0.5, 1.4), (0.75, 0.4, 2.5)], [0.17, 0.13, 0.12], "flytrap_vine", 6, 3)
    coil(k, (0.75, 0.4, 2.45), (1, 0, 0), 0.5, 1.6, 0.13, "flytrap_vine")
    fly(s, Matrix.Translation((-0.75, -0.35, 4.3)) @ Matrix.Rotation(-0.6, 4, "Z"), 0.45)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
wood = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
MATERIALS = dict(a=wood((158, 116, 74), (202, 160, 108)), b=wood((142, 124, 66), (188, 172, 98)), c=wood((170, 120, 84), (212, 164, 120)), beam=sol((52, 104, 50), (108, 162, 72), 0.9),
                 trim=sol((186, 34, 64), (244, 88, 100), 0.7), stone=("stone", dict(c0=(104, 128, 84), c1=(158, 180, 116), mortar=(48, 100, 52), scale=0.68)), block=sol((112, 140, 84), (168, 192, 120), 0.9), rock=None)
LINE_ROPE, SWING = "flytrap_vine", ("rope", "flytrap_vine")


def top(s):
    k = s.k
    k.lathe([(0.55, 0), (0.78, 0.62), (0.84, 0.62), (0.84, 0.82), (0.7, 0.82), (0, 0.76)], 12, "flytrap_thorn")
    vine(k, [(0, 0.1, 0.7), (0.05, 0.16, 1.1), (0, 0.12, 1.45)], [0.17, 0.13, 0.17], "flytrap_vine", 7, 3)
    rosette(k, (0, 0, 0.78), 0.72, 5, 0.3, 0.5, 0.3)
    trap(s, facing((0, 0.12, 1.45), (0, -0.35, 1.0)), 0.62, 0.78, 0.62, 4, 6, 2, 0.08, 0.4, sides=4)
    ball(s.part("Glow"), (0, 0.0, 1.86), 0.2, "r_glow", 9, 6)


def hanging(s, x, z, i):
    k = s.k
    if i % 2:
        drop(s.part("Glow"), Matrix.Translation((x, 0, z - 0.98)), 0.85, "r_glow", 10)
        k.lathe([(0.17, -0.3), (0.1, -0.1), (0.04, 0)], 6, "flytrap_deep", at=(x, 0, z))
    else:
        pitcher(s, (0, 0, 0), 0.72, 0.24, sides=9, M=Matrix.Translation((x, 0, z - 1.05)) @ Matrix.Rotation(math.pi / 4, 4, "Z"))
        k.tube([(x, 0, z), (x, 0, z - 0.12)], 0.05, "flytrap_vine", 5)


def emblem(s, M):
    trap(s, M @ Matrix.Translation((0, 0.12, -0.05)) @ X90 , 0.82, 0.92, 1.02, 5, 7, 3, 0.08, 0.3, sides=4)
    ball(s.part("Glow"), (0, -0.2, -0.05), 0.2, "r_glow", 10, 6, 1.0, M)
