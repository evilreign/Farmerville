"""Tier 33: Forgewing, a rooster of dark steel with a mane of fire, and the Titan Forge where it was made: anvils as big
as houses, two hammers for a gate, crucibles that pour, and swords for a fence.

crisp() and calm() at the top are also used by chime.py, tomb.py and bones.py.
"""
import math

import numpy as np
from mathutils import Matrix

import bird_common as bc
from bird_common import Part, SIDES, const_w, mix, rgb, sd_ellipsoid, sd_roundbox, sd_roundcone, smax, smin, smoothstep
from race_chickens import RaceChicken, collar, path
from race_courses import TAU, V, sign, sol, torus
from race_courses2 import X90, Y90, ball
from race_w2.phoenix import Blade, ramp, tongue

Tr, Rot = Matrix.Translation, Matrix.Rotation

PAINTS = {
    "forge_steel": sol((82, 92, 122), (134, 148, 180), 0.6), "forge_dark": sol((40, 44, 64), (72, 80, 108), 0.6), "forge_bright": sol((174, 186, 208), (238, 244, 252), 0.5),
    "forge_bronze": sol((184, 108, 52), (244, 178, 98), 0.7), "forge_red": sol((150, 30, 34), (206, 58, 50), 0.6), "forge_hot": sol((214, 66, 24), (255, 134, 44), 0.6),
    "forge_water": sol((34, 104, 134), (92, 180, 200), 0.5), "forge_stone": sol((122, 118, 136), (176, 172, 186), 0.7), "forge_brick": ("brick", dict(c0=(146, 66, 56), c1=(188, 96, 74), mortar=(94, 62, 66))),
}
THEME = dict(rooster="Forgewing", chicken="Forgewing", size=2.35, boost="RED HOT!",
             hits=dict(bale="CLANG!", hurdle="HAMMERED!", mud="QUENCHED!", roller="SHIELD BASH!"),
             sign="TITAN FORGE", signColor=(255, 214, 140), track=("Slate", ((104, 112, 138), (96, 104, 129))),
             infield=("Cobblestone", (116, 98, 104)), glow=(255, 122, 26), tint=(206, 146, 122))
FACE = (1.12, 0.22, -0.06)
MATERIALS = dict(a=sol((110, 122, 152), (160, 174, 202), 0.6), b=sol((92, 104, 134), (142, 156, 186), 0.6), c=sol((150, 98, 66), (206, 146, 100), 0.7), beam=sol((40, 44, 64), (72, 80, 108), 0.6),
                 trim=sol((184, 108, 52), (244, 178, 98), 0.7), stone=("brick", dict(c0=(92, 96, 122), c1=(132, 138, 164), mortar=(196, 142, 96))), block=sol((122, 118, 136), (176, 172, 186), 0.7),
                 rock=sol((74, 80, 104), (122, 130, 156), 0.8))
LINE_ROPE, SWING = "forge_dark", ("chain", "forge_dark")


_seen = {}


def crisp(parts, P, region, grow=0.007, edge=0.004):
    """How much each point belongs to a region, 0 to 1. Beyond the part itself it reaches `grow` onto what the part sits on,
    so that the colours part along a smooth line and not along the triangles of the crease."""
    if _seen.get("P") is not P:
        _seen.update(P=P, D=np.stack([p.sdf(P) for p in parts], 1))
    mine = np.isin([p.region for p in parts], region)
    D = _seen["D"]
    d = D[:, mine].min(1)
    return np.where(d <= D.min(1), 1.0, smoothstep(grow + edge, grow - edge, d))


def calm(weights, q):
    """The same bones, but only q of their swing: the rest stays with the chest, so that long feathers do not flare out."""
    def f(P):
        W = {b: q * w for b, w in weights(P).items()}
        W["Chest"] = W.get("Chest", 0) + (1 - q)
        return W
    return f


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
STEEL, BLACK, BRONZE, POLISH = (rgb(40, 44, 58), rgb(112, 118, 138)), (rgb(24, 25, 34), rgb(62, 64, 80)), (rgb(168, 88, 40), rgb(250, 178, 92)), (rgb(118, 124, 144), rgb(226, 230, 240))
HOT = [(0.0, rgb(255, 246, 180)), (0.3, rgb(255, 196, 60)), (0.62, rgb(255, 110, 24)), (1.0, rgb(216, 38, 24))]


class Bird(RaceChicken):
    """Forgewing: hammered out in one night, and still too hot to touch."""
    VARIANTS = ["Forgewing"]
    SYMMETRIC = False
    TARGET_TRIS, TRIS = 6300, (2000, 8000)
    LO, HI = (-0.8, -1.55, -0.03), (0.8, 0.85, 2.5)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(255, 170, 40)
    PAL = dict(base=rgb(58, 66, 92), light=rgb(116, 128, 160), deep=rgb(30, 32, 48), neck=rgb(66, 74, 102), edge=rgb(40, 44, 64),
               tail=rgb(58, 66, 92), leg=rgb(178, 112, 62), beak=rgb(255, 182, 76), comb=rgb(255, 150, 40))
    seam = staticmethod(lambda P: P[:, 1] - 0.02 - 0.42 * (P[:, 2] - 0.95))         # 0 where breastplate and backplate part

    def paint(self, parts, P, N, variant, fp):
        self.parts = parts
        return super().paint(parts, P, N, variant, fp)

    def blade(self, out, name, pts, widths, normal, bones, thick, k=0.006):
        self.blades[name] = b = Blade(pts, widths, thick, normal)
        out.append(Part(name, b, k, bones, name, tau=0.008))

    def extras(self):
        out, w, self.blades = [], const_w(Head=1), {}
        # The helm: a dome, a guard down the nape and cheeks behind the eyes, a bronze brow and nose.
        dome = lambda P: smax(sd_ellipsoid(P, (0, 0.385, 1.645), (0.158, 0.19, 0.175)), np.maximum(np.minimum(1.672 - P[:, 2], P[:, 1] - 0.365 - 0.25 * (1.6 - P[:, 2])), 1.45 - P[:, 2]), 0.014)
        out.append(Part("dome", dome, 0.0, w, "helm", tau=0.008))
        brow = lambda P: smax(sd_ellipsoid(P, (0, 0.395, 1.66), (0.178, 0.212, 0.2)), np.abs(P[:, 2] - 1.698 + 0.16 * (P[:, 1] - 0.4)) - 0.027, 0.012)
        out.append(Part("brow", brow, 0.0, w, "bronze", tau=0.008))
        out.append(Part("nasal", lambda P: sd_roundcone(P, (0, 0.53, 1.815), (0, 0.61, 1.695), 0.05, 0.034), 0.01, w, "bronze", tau=0.008))
        # Its mane: tongues of fire over the top and down the neck, one mass at the root.
        for i, (y, z, back, up, q, bone) in enumerate(((0.5, 1.79, 0.1, 0.32, 0.066, w), (0.41, 1.81, 0.26, 0.46, 0.085, w), (0.3, 1.79, 0.42, 0.44, 0.09, w), (0.21, 1.69, 0.5, 0.34, 0.085, w),
                                                     (0.17, 1.55, 0.44, 0.22, 0.075, const_w(Head=0.5, Neck2=0.5)), (0.12, 1.38, 0.34, 0.12, 0.066, const_w(Neck2=0.6, Neck=0.4)))):
            x = 0.035 * (-1) ** i * (i > 0)
            pts = [(0, y, z), (x, y - back * 0.42, z + up * 0.3), (x * 1.5, y - back * 0.82, z + up * 0.66), (x, y - back, z + up)]
            self.blade(out, "mane%d" % i, pts, [q * 0.9, q, q * 0.62, 0.012], (1, 0.12 * (-1) ** i, 0), bone, 0.05, 0.03)

        # Plate: a breast, a back and what is hot between them.
        def armour(P, sx):
            d = np.abs(self.torso_sdf(P) - 0.014) - 0.028
            d = d - (0.018 * smoothstep(0.06, 0.0, np.abs(P[:, 0])) if sx > 0 else 0)
            return smax(d, np.maximum(0.042 - sx * self.seam(P), 0.735 - 0.1 * P[:, 1] - P[:, 2]), 0.022)
        out.append(Part("breast", lambda P: armour(P, 1), 0.0, const_w(Chest=0.75, Spine=0.25), "plate", tau=0.008))
        out.append(Part("back", lambda P: armour(P, -1), 0.0, lambda P: {"Hips": np.clip(0.4 - P[:, 1] / 0.4, 0, 1), "Spine": np.clip(0.6 + P[:, 1] / 0.4, 0, 1)}, "plate", tau=0.008))
        out.append(collar("bronze", 1.225, 0.045, 0.006))

        for s, sx in SIDES.items():                         # pauldrons: two broad plates, bronze at the lip
            sh = const_w(**{f"Wing{s}_Upper": 0.45, "Chest": 0.55})
            for i, (c, r, cut) in enumerate((((sx * 0.325, 0.1, 0.99), (0.15, 0.2, 0.165), 0.945), ((sx * 0.315, 0.1, 1.1), (0.165, 0.2, 0.165), 1.09))):
                R = bc.rot_x(-8)
                low = lambda P, cut=cut: cut - 0.3 * (np.abs(P[:, 0]) - 0.35) - P[:, 2]
                out.append(Part("pauldron", (lambda c, r, R, low: lambda P: smax(sd_ellipsoid(P, c, r, R), low(P), 0.016))(c, r, R, low), 0.0, sh, "helm", tau=0.008))
                out.append(Part("lip", (lambda c, r, R, low: lambda P: smax(sd_ellipsoid(P, c, tuple(q + 0.018 for q in r), R), np.abs(low(P) + 0.02) - 0.026, 0.012))(c, r, R, low), 0.0, sh, "lip", tau=0.006))
            for i, (up, L, q, swing) in enumerate(((-9, 0.58, 0.08, 0.6), (9, 0.72, 0.09, 0.5), (27, 0.84, 0.095, 0.4), (46, 0.86, 0.09, 0.3))):     # swords for feathers
                a = math.radians(up)
                o = np.array((sx * 0.25, -0.968, 0.0))
                d = o * math.cos(a) + np.array((0, 0, 1.0)) * math.sin(a)
                p0 = np.array((sx * (0.37 - 0.018 * i), 0.0 - 0.03 * i, 0.93 + 0.055 * i))
                pts = [p0, p0 + d * L * 0.4, p0 + d * L * 0.8, p0 + d * L]
                bone = f"Wing{s}_" + ("Lower" if i < 2 else "Upper")
                self.blade(out, f"sword{s}{i}", pts, [q * 0.72, q, q * 0.86, 0.01], (sx * 0.968, 0.25, 0.12), const_w(**{bone: swing, "Chest": 1 - swing}), 0.026)

        tail = const_w(Tail1=0.5, Tail2=0.5)
        out.append(Part("hilt", lambda P: sd_ellipsoid(P, (0, -0.47, 1.15), (0.17, 0.09, 0.12), bc.rot_x(35)), 0.012, const_w(Hips=0.35, Tail1=0.65), "bronze", tau=0.01))
        for i, sx in enumerate((-2, 2, -1, 1, 0)):          # and five great ones behind, still hot from the fire
            a = math.radians(sx * 23)
            L = 1.06 - 0.1 * abs(sx)
            d = np.array((math.sin(a), -0.62 * math.cos(a), 0.78 * math.cos(a)))
            p0 = np.array((sx * 0.045, -0.47 - 0.02 * (abs(sx) == 1), 1.17))
            pts = [p0, p0 + d * L * 0.4 + (0, 0, -0.03), p0 + d * L * 0.8, p0 + d * L + (0, 0, 0.05)]
            self.blade(out, "tail%d" % i, pts, [0.06, 0.1, 0.112, 0.01], (sx * 0.12, 0.78, 0.62), tail, 0.03)

        b = const_w(Chest=0.5, Spine=0.5)                   # the hammer that made it
        A, B = np.array((-0.25, -0.14, 1.2)), np.array((0.27, -0.09, 1.72))
        d = (B - A) / np.linalg.norm(B - A)
        n = np.array((0, 1.0, 0)) - d * d[1]
        n /= np.linalg.norm(n)
        self.R = np.stack([np.cross(n, d), n, d], 1)
        self.head = B + d * 0.03
        out.append(Part("shaft", path([tuple(A - d * 0.06), tuple(B)], [0.036, 0.036]), 0.0, b, "shaft", tau=0.006))
        out.append(Part("pommel", lambda P: np.linalg.norm(P - (A - d * 0.08), axis=1) - 0.055, 0.0, b, "bronze", tau=0.006))
        out.append(Part("hammer", lambda P: sd_roundbox(P, self.head, (0.215, 0.105, 0.115), 0.022, self.R), 0.0, b, "hammer", tau=0.006))
        for e in (-1, 1):
            out.append(Part("face", (lambda c: lambda P: sd_roundbox(P, c, (0.032, 0.125, 0.135), 0.018, self.R))(self.head + self.R @ np.array((e * 0.175, 0, 0))), 0.0, b, "bronze", tau=0.006))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        sheen = smoothstep(-0.55, 0.85, N[:, 2] + 0.25 * N[:, 1])
        lit = lambda c: mix(c[0], c[1], sheen)
        on = lambda name, c, col, grow=0.006: mix(col, c, crisp(self.parts, P, name, grow))
        ember, glow = rgb(255, 118, 22), rgb(255, 232, 130)
        body = np.isin(region, ["body", "drum", "neck", "head"])
        col = np.where(body[:, None], lit(BLACK), col)
        s = np.abs(self.seam(P))                            # the seam round its middle, and the fire showing under the plates
        hot = body * smoothstep(0.62, 0.72, z) * (region == "body")
        col = mix(col, ember, hot * smoothstep(0.085, 0.05, s))
        col = mix(col, glow, hot * smoothstep(0.045, 0.012, s))
        col = mix(col, ember, 0.55 * (region == "body") * smoothstep(0.62, 0.74, z) * smoothstep(0.82, 0.74, z))
        plate = lit(STEEL)
        fuller = np.where(y > 0, smoothstep(0.8, 0.84, z) * smoothstep(1.16, 1.12, z), smoothstep(0.77, 0.81, z) * smoothstep(1.05, 1.01, z)) * (np.abs(y) > 0.2)       # a line of light down breast and rump
        plate = mix(plate, ember, fuller * smoothstep(0.034, 0.028, np.abs(x)))
        col = on("plate", mix(plate, glow, fuller * smoothstep(0.018, 0.004, np.abs(x))), col, 0.002)
        col = on("helm", lit((STEEL[0] * 0.8, STEEL[1])), col, 0.002)
        manes = [n for n in self.blades if n.startswith("mane")]
        col = mix(col, HOT[0][1], crisp(self.parts, P, manes, 0.012, 0.008) * (z > 1.6))
        for name, b in self.blades.items():
            m = region == name
            if not m.any():
                continue
            t, u, _, _, W = b.where(P[m])
            if name.startswith("mane"):
                col[m] = ramp(np.clip(t * 1.05, 0, 1), HOT)
                continue
            half = smoothstep(-0.006, 0.006, u)             # ground to an edge on both sides: one half in the light
            c = mix(mix(STEEL[0] * 1.25, STEEL[1] * 1.05, sheen[m]), mix(POLISH[0], POLISH[1], sheen[m]), 0.12 + 0.7 * half)
            if name.startswith("tail"):                     # the heat runs up from the point
                heat = np.clip((t - 0.5) / 0.5, 0, 1)
                c = mix(c, ramp(heat, [(0, rgb(150, 34, 40)), (0.35, rgb(232, 58, 24)), (0.7, rgb(255, 140, 32)), (1, rgb(255, 236, 140))]), smoothstep(0.0, 0.25, heat))
            elif name.startswith("sword"):
                c = mix(c, rgb(255, 120, 28), smoothstep(0.86, 0.97, t))
            col[m] = c
        col = on("shaft", lit((rgb(120, 30, 34), rgb(214, 70, 58))), col, 0.002)
        q = (P - self.head) @ self.R
        rune = smoothstep(0.05, 0.042, np.abs(q[:, 0]))    # one band of light round the hammer's middle
        col = on("hammer", mix(lit((STEEL[0], POLISH[0])), mix(ember, glow, smoothstep(0.03, 0.0, np.abs(q[:, 0]))), rune), col, 0.0)
        col = on(("bronze", "lip"), lit(BRONZE), col, 0.003)
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def slab(k, M, rows, key, bevel=0.0):
    """Four-sided: rows of (z, x0, x1, half depth)."""
    k.loft([[M @ V(x0, -d, z), M @ V(x1, -d, z), M @ V(x1, d, z), M @ V(x0, d, z)] for z, x0, x1, d in rows], key, bevel=bevel)


def anvil(s, M, h, key="forge_steel", hot=False):
    """h high, 2 h long: its horn to M's +X, its heel to -X. The face is polished, and may have a hot bar on it."""
    k = s.k
    M = M @ Matrix.Diagonal((h, h, h, 1))
    slab(k, M, ((0, -0.62, 0.62, 0.42), (0.14, -0.62, 0.62, 0.42), (0.24, -0.42, 0.42, 0.3), (0.42, -0.32, 0.32, 0.23), (0.56, -0.42, 0.42, 0.27), (0.66, -0.66, 0.62, 0.34)), key, 0.03)
    slab(k, M, ((0.64, -0.86, 0.56, 0.34), (0.74, -1.0, 0.56, 0.34), (0.9, -1.0, 0.56, 0.34)), key, 0.03)
    slab(k, M, ((0.89, -1.03, 0.58, 0.365), (1.0, -1.03, 0.58, 0.365)), "forge_bright", 0.025)
    n = 10
    k.loft([[M @ V(x, math.cos(TAU * i / n) * w, z + math.sin(TAU * i / n) * v) for i in range(n)] for x, w, z, v in ((0.5, 0.31, 0.79, 0.16), (0.7, 0.27, 0.82, 0.14), (0.9, 0.17, 0.87, 0.09), (1.05, 0.03, 0.92, 0.03))], key)
    slab(k, M, ((0.135, -0.65, 0.65, 0.45), (0.2, -0.56, 0.56, 0.38)), "forge_bronze")
    if hot:
        s.part("Glow").box((0.8, 0.26, 0.13), (-0.2, 0, 1.055), "r_glow", 0.03, M=M)


def hammer(s, M, L, q, key="forge_steel", wrap="forge_red", lit=True, sides=8):
    """Its handle goes up M's Z from the origin for L, its head is 2.6 q long along M's X with its middle at L."""
    k = s.k
    r = 0.24 * q
    k.lathe([(0, -0.1 * q), (r * 1.7, 0.05 * q), (r * 1.7, 0.3 * q), (r, 0.5 * q)], sides, "forge_bronze", M=M)
    k.lathe([(r, 0.4 * q), (r * 0.92, L)], sides, "forge_dark", M=M, caps=False)
    a, b = 0.7 * q, min(L * 0.5, 4.4 * q)
    k.lathe([(r * 1.05, a), (r * 1.22, a + 0.06 * q), (r * 1.22, b), (r * 1.05, b + 0.06 * q)], sides, wrap, M=M, caps=False)
    H = M @ Tr((0, 0, L))
    k.box((1.7 * q, 1.0 * q, 1.12 * q), (0, 0, 0), key, 0.13 * q, M=H)
    for e in (-1, 1):
        k.box((0.36 * q, 1.2 * q, 1.32 * q), (e * 0.92 * q, 0, 0), "forge_bronze", 0.1 * q, M=H)
        k.box((0.34 * q, 1.02 * q, 1.14 * q), (e * 1.16 * q, 0, 0), "forge_bright", 0.12 * q, M=H)
    if sides > 6:
        k.box((0.62 * q, 0.62 * q, 0.3 * q), (0, 0, 0.66 * q), "forge_bronze", 0.08 * q, M=H)
    if lit:
        s.part("Glow").box((0.3 * q, 1.06 * q, 1.18 * q), (0, 0, 0), "r_glow", 0.1 * q, M=H)


def sword(s, M, L, w, key="forge_bright", grip="forge_red", hot=0.0, t=0.2, hilt=True, rune=True):
    """A broad one: from its guard at the origin the blade goes up M's Z for L, flat in the XZ plane, the grip below it.
    hot: how much of it, from the point, is glowing."""
    k, g = s.k, s.part("Glow")
    h, t = w / 2, t * w
    row = lambda z, q: [M @ V(-h * q, 0, z), M @ V(0, -t * min(1, q * 1.1), z), M @ V(h * q, 0, z), M @ V(0, t * min(1, q * 1.1), z)]
    z1, z2 = L - 0.95 * w, L * (1 - hot)
    if hot:
        k.loft([row(0, 0.9), row(z2, 1.0)], key, caps=False)
        g.loft([row(z2, 1.0), row(max(z1, z2 + 0.02), 1.0), row(L, 0.02)], "r_glow", caps=False)
    else:
        k.loft([row(0, 0.9), row(z1, 1.0), row(L, 0.02)], key)
    if rune:                                                # a line of light down the middle
        for e in (-1, 1):
            g.loft([[M @ V(-0.11 * w * q, e * (t + 0.012 * w), z), M @ V(0.11 * w * q, e * (t + 0.012 * w), z), M @ V(0.11 * w * q, e * t * 0.5, z), M @ V(-0.11 * w * q, e * t * 0.5, z)] for z, q in ((0.35 * w, 1.0), (z2 * 0.62, 1.0), (z2 * 0.74, 0.05))], "r_glow")
    if hilt:
        for e in (-1, 1):
            k.loft([[M @ V(e * x, -d, z - v), M @ V(e * x, d, z - v), M @ V(e * x, d, z + v), M @ V(e * x, -d, z + v)] for x, d, z, v in ((0, 0.3 * w, 0.0, 0.18 * w), (0.6 * w, 0.24 * w, 0.02 * w, 0.15 * w), (0.98 * w, 0.18 * w, 0.2 * w, 0.13 * w))], "forge_bronze")
        k.lathe([(0.15 * w, -0.1 * w), (0.17 * w, -0.5 * w), (0.14 * w, -0.95 * w)], 8, grip, M=M, caps=False)
        k.lathe([(0, -1.36 * w), (0.22 * w, -1.22 * w), (0.25 * w, -1.06 * w), (0.14 * w, -0.92 * w)], 8, "forge_bronze", M=M)


def fire(s, at, h, r):
    """One tall tongue of light and two of flame before it."""
    x, y, z = at
    tongue(s.part("Glow"), at, h, r, "r_glow")
    tongue(s.k, (x - 0.6 * r, y - 0.45 * r, z), h * 0.62, r * 0.58, "forge_hot", (-0.3 * r, 0), 1, 6)
    tongue(s.k, (x + 0.6 * r, y - 0.4 * r, z), h * 0.7, r * 0.58, "forge_red", (0.3 * r, 0), 0, 6)


def crucible(s, M, r, tilt):
    """A pot of molten steel, M's origin on its axle, tipped towards M's -Y... and pouring from its lip."""
    k, g = s.k, s.part("Glow")
    T = M @ Rot(tilt, 4, "X")
    k.lathe([(0, -1.15 * r), (0.62 * r, -1.1 * r), (0.8 * r, -0.85 * r), (0.98 * r, 0.6 * r), (1.0 * r, 0.8 * r), (0.8 * r, 0.8 * r), (0.76 * r, 0.5 * r)], 16, "forge_steel", M=T, caps=False)
    k.lathe([(1.0 * r, 0.52 * r), (1.12 * r, 0.56 * r), (1.12 * r, 0.8 * r), (0.8 * r, 0.84 * r)], 16, "forge_bronze", M=T, caps=False)
    k.lathe([(0.88 * r, -0.3 * r), (1.0 * r, -0.26 * r), (1.02 * r, 0.0), (0.94 * r, 0.04 * r)], 16, "forge_bronze", M=T, caps=False)
    g.lathe([(0.8 * r, 0.56 * r), (0, 0.6 * r)], 16, "r_glow", M=T, caps=False)
    k.loft([[T @ V(x * r, -y * r, z * r) for x, z in ((-w, h1), (w, h1), (w * 0.6, h0), (-w * 0.6, h0))] for y, w, h0, h1 in ((0.85, 0.3, 0.42, 0.62), (1.38, 0.2, 0.62, 0.74))], "forge_bronze")       # lip
    k.lathe([(0.2 * r, -1.5 * r), (0.2 * r, 1.5 * r)], 10, "forge_dark", M=M @ Y90)
    return T @ V(0, -1.36 * r, 0.76 * r)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a sword on two anvils, not done yet
    for e in (-1, 1):
        anvil(s, Tr((e * 1.92, 0, 0)) @ Matrix.Diagonal((e * 0.5, 0.8, 1, 1)), 1.5)
    M = Tr((-1.3, 0, 1.64)) @ Y90 @ Rot(math.pi / 2, 4, "Z")
    sword(s, M, 3.5, 0.62, hot=0.72, rune=False, t=0.24)


def bale(s):                                                # work in progress
    k = s.k
    k.box((3.6, 2.3, 0.4), (0, 0, 0.2), "forge_stone", 0.1)
    k.box((3.3, 2.0, 0.3), (0, 0, 0.5), "forge_dark", 0.07)
    anvil(s, Tr((-0.03, 0, 0.62)), 2.06, hot=True)
    hammer(s, Tr((0.42, -0.1, 5.3)) @ Rot(0.42, 4, "Y") @ Rot(math.pi, 4, "X") @ Tr((0, 0, 0.75)), 1.22, 0.72, "forge_dark")


def mud(s):                                                 # the quench
    k, g = s.k, s.part("Glow")
    oval = lambda r0, r1, z, c=0.62: [V(sx * x, sy * y, z) for sx, sy, x, y in [(a, b, u, v) for a, b, order in ((1, 1, 1), (-1, 1, -1), (-1, -1, 1), (1, -1, -1)) for u, v in ((r0, r1 - c), (r0 - c, r1))[::order]]]
    k.loft([oval(2.4, 3.0, 0), oval(2.36, 2.96, 0.3), oval(2.02, 2.62, 0.34), oval(1.96, 2.56, 0.05)], "forge_steel", caps=False)
    k.loft([oval(2.0, 2.6, 0.02), oval(2.0, 2.6, 0.14)], "forge_water")
    for sy in (-1, 1):
        for sx in (-1, 1):
            k.box((0.56, 0.62, 0.36), (sx * 2.16, sy * 1.35, 0.2), "forge_bronze", 0.05)
    M = Tr((-0.62, -1.7, 0.3)) @ Rot(-0.34, 4, "Z") @ Rot(-math.pi / 2, 4, "X")
    sword(s, M, 3.6, 0.72, hot=0.6, rune=False, t=0.13)
    for r, x, y in ((0.62, 0.95, -1.2), (0.5, -0.95, 1.35)):    # rings on the water
        torus(k, Tr((x, y, 0.15)), r, 0.045, "forge_bright", 16, 4)


def boost(s):                                               # a small one, for good luck
    k, g = s.k, s.part("Glow")
    k.lathe([(0, 0), (0.24, 0.08), (0.26, 0.26), (0.15, 0.4)], 10, "forge_bronze")
    k.lathe([(0.15, 0.36), (0.19, 0.44), (0.19, 1.3), (0.15, 1.38), (0.15, 1.8)], 10, "forge_red", caps=False)
    H = Tr((0, 0, 2.22))
    k.box((0.92, 0.8, 0.9), (0, 0, 0), "forge_bronze", 0.1, M=H)
    g.box((0.3, 0.88, 0.98), (0, 0, 0), "r_glow", 0.08, M=H)
    for e in (-1, 1):
        k.box((0.26, 0.98, 1.08), (e * 0.55, 0, 0), "forge_bright", 0.1, M=H)
    torus(g, Tr((0, 0, 0.88)) @ Rot(0.3, 4, "Y"), 0.56, 0.065, "r_glow", 20, 5)


def roller(s):                                              # a shield, thrown by somebody large
    k, g = s.k, s.part("Glow")
    C = Tr((0, 0, 1.9)) @ X90
    k.lathe([(1.3, -0.42), (1.6, -0.34), (1.68, -0.1), (1.68, 0.1), (1.6, 0.34), (1.3, 0.42)], 24, "forge_bronze", M=C, closed=True)
    for e in (-1, 1):
        k.lathe([(1.36, e * 0.3), (0.95, e * 0.52), (0.5, e * 0.64), (0, e * 0.66)], 24, "forge_red", M=C, caps=False)
        for i in range(3):                                  # three blades of steel over the red
            M = Tr((0, 0, 1.9)) @ Rot(TAU * i / 3, 4, "Y")
            k.loft([[M @ V(-w, e * y, z), M @ V(w, e * y, z), M @ V(w, e * (y - 0.16), z), M @ V(-w, e * (y - 0.16), z)] for z, w, y in ((0.3, 0.3, 0.74), (0.85, 0.36, 0.63), (1.44, 0.03, 0.4))], "forge_steel")
        k.lathe([(0.62, e * 0.56), (0.62, e * 0.78), (0.44, e * 0.86), (0.4, e * 0.7)], 18, "forge_bright", M=C, caps=False)
        g.lathe([(0.44, e * 0.72), (0.34, e * 0.96), (0, e * 1.04)], 14, "r_glow", M=C, caps=False)
    for i in range(8):                                      # burning at the rim
        M = Tr((0, 0, 1.9)) @ Rot(TAU * i / 8, 4, "Y")
        kit, key = (g, "r_glow") if i % 2 else (k, "forge_hot")
        kit.tube([M @ V(x, 0, z) for x, z in ((-0.1, 1.5), (0.2, 1.69), (0.62, 1.76), (1.12, 1.52))], [0.3, 0.27, 0.17, 0.02], key, 6)


def rail(s):                                                # few and broad
    k, g = s.k, s.part("Glow")
    k.box((1.2, 1.2, 0.5), (-4.0, 0, 0.25), "forge_stone", 0.08)
    slab(k, Tr((-4.0, 0, 0)), ((0.48, -0.42, 0.42, 0.42), (2.2, -0.3, 0.3, 0.3)), "forge_dark", 0.05)
    k.box((0.86, 0.86, 0.24), (-4.0, 0, 1.2), "forge_bronze", 0.05)
    k.lathe([(0.3, 0), (0.56, 0.32), (0.62, 0.56), (0.48, 0.56), (0, 0.42)], 8, "forge_bronze", at=(-4.0, 0, 2.16))
    tongue(g, (-4.0, 0, 2.55), 1.0, 0.32, "r_glow")
    for z, h in ((0.55, 0.3), (1.62, 0.36)):
        k.box((7.4, 0.3, h), (0.0, 0, z), "forge_steel", 0.05)
    for i, x in enumerate((-2.0, 0.0, 2.0)):                # planted point down
        sword(s, Tr((x, 0, 2.2)) @ Rot(math.pi, 4, "X"), 2.18, 0.95, t=0.24)


def arch(s):                                                # two hammers and what they were made for
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        x = e * 11.5
        k.box((4.5, 4.0, 0.9), (x, 0, 0.45), "forge_stone", 0.16)
        k.box((3.7, 3.2, 0.9), (x, 0, 1.3), "forge_dark", 0.14)
        k.box((3.9, 3.4, 0.3), (x, 0, 1.85), "forge_bronze", 0.08)
        k.lathe([(1.35, 0), (1.35, 0.5), (1.05, 0.9)], 12, "forge_steel", at=(x, 0, 1.95))
        g.lathe([(1.2, 0), (1.26, 0.2), (1.2, 0.4)], 12, "r_glow", at=(x, 0, 2.95), caps=False)
        k.lathe([(1.02, 2.7), (0.94, 11.8)], 12, "forge_dark", at=(x, 0, 0), caps=False)
        for z, h, key in ((3.6, 2.9, "forge_red"), (7.7, 2.2, "forge_red")):
            k.lathe([(1.04, 0), (1.18, 0.12), (1.14, h - 0.12), (1.0, h)], 12, key, at=(x, 0, z), caps=False)
        for z in (6.85, 10.2):
            k.lathe([(1.04, 0), (1.3, 0.14), (1.3, 0.46), (1.02, 0.6)], 12, "forge_bronze", at=(x, 0, z), caps=False)
        H = Tr((e * 11.2, 0, 13.3))                         # its head
        k.box((4.7, 3.0, 3.5), (0, 0, 0), "forge_steel", 0.4, M=H)
        for q in (-1, 1):
            k.box((1.0, 3.5, 4.0), (q * 2.55, 0, 0), "forge_bronze", 0.3, M=H)
            k.box((0.9, 3.0, 3.5), (q * 3.3, 0, 0), "forge_bright", 0.34, M=H)
        k.box((1.9, 1.9, 0.8), (0, 0, 2.0), "forge_bronze", 0.2, M=H)
        fire(s, (e * 11.2, 0, 15.6), 2.3, 0.6)
        for y in (-1, 1):                                   # one great blade of light on either cheek of it
            P = H @ Tr((0, y * 1.5, 0))
            k.prism([(0, -1.5), (0.72, 0), (0, 1.5), (-0.72, 0)], -0.07, 0.07, "forge_bronze", axis="Y", M=P)
            g.prism([(0, -1.18), (0.5, 0), (0, 1.18), (-0.5, 0)], -0.13, 0.13, "r_glow", axis="Y", M=P)
        for y in (-1.45, 1.45):                             # a sword on guard at either foot
            sword(s, Tr((e * 13.9, y, 5.6)) @ Rot(math.pi, 4, "X"), 5.5, 1.15)
    k.box((15.6, 1.1, 0.9), (0, 0.1, 13.3), "forge_dark", 0.14)
    for z in (12.95, 13.65):
        g.box((14.6, 1.16, 0.13), (0, 0.1, z), "r_glow", 0)
    F = Tr((0, 0.35, 14.1))
    for a, L in ((-1.12, 4.2), (1.12, 4.2), (-0.58, 3.9), (0.58, 3.9), (0, 3.75)):     # wings of swords over the anvil
        sword(s, F @ Rot(a, 4, "Y") @ Tr((0, 0.12 * (abs(a) > 1), 0.1)), L, 0.98, hilt=False, hot=0.36 if a else 0.5, rune=False)
    anvil(s, Tr((0.0, -0.35, 13.7)), 2.05, "forge_steel", True)
    sign(s, 11.0, key="forge_red", frame="forge_bronze", y=-0.85)


def decora(s):                                              # the pour
    k, g = s.k, s.part("Glow")
    k.box((7.6, 4.6, 0.5), (0, 0.4, 0.25), "forge_stone", 0.12)
    for e in (-1, 1):
        x = e * 2.95
        k.box((1.7, 2.4, 0.7), (x, 0.8, 0.8), "forge_dark", 0.1)
        slab(k, Tr((x, 0.8, 0)), ((1.1, -0.55, 0.55, 0.75), (8.9, -0.4, 0.4, 0.5)), "forge_steel", 0.08)
        for z in (2.6, 5.0):
            k.box((1.3, 1.6, 0.4), (x, 0.8, z), "forge_bronze", 0.07)
        k.box((1.4, 1.7, 1.2), (x, 0.8, 6.9), "forge_dark", 0.14)
        k.lathe([(0.52, -0.95), (0.6, -0.8), (0.6, 0.8), (0.52, 0.95)], 12, "forge_bronze", M=Tr((x, 0.8, 6.9)) @ Y90)
        k.lathe([(0.35, 0), (0.75, 0.35), (0.8, 0.7), (0.62, 0.7), (0, 0.5)], 10, "forge_bronze", at=(x, 0.8, 9.2))
        tongue(g, (x, 0.8, 9.6), 1.4, 0.42, "r_glow", seed=e > 0)
    k.box((7.3, 0.9, 0.8), (0, 0.8, 9.0), "forge_dark", 0.12)
    lip = crucible(s, Tr((0, 0.8, 6.9)), 1.75, 0.62)
    x, y, z = lip
    g.tube([(0, y + 0.45, z + 0.16), (0, y, z + 0.1), (0, y - 0.28, z - 0.5), (0, y - 0.38, z - 1.6), (0, y - 0.4, 2.1)], [0.3, 0.32, 0.3, 0.26, 0.24], "r_glow", 8)
    B = Tr((0, y - 0.4, 0.48))                              # the mould
    k.loft([[B @ V(a * 2.35 * q, b * 1.0 * q, zz) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, zz in ((1.0, 0), (1.0, 1.3), (0.84, 1.3), (0.8, 0.9))], "forge_dark", bevel=0.0)
    k.box((0.5, 2.16, 1.0), (-1.45, 0, 0.55), "forge_bronze", 0.05, M=B)
    k.box((0.5, 2.16, 1.0), (1.45, 0, 0.55), "forge_bronze", 0.05, M=B)
    g.box((3.75, 1.55, 0.3), (0, 0, 1.0), "r_glow", 0, M=B)
    tongue(g, B @ V(0, 0, 1.1), 0.9, 0.5, "r_glow")


def decorb(s):                                              # a smithy: hearth, chimney and bellows
    k, g = s.k, s.part("Glow")
    k.box((3.0, 2.6, 0.35), (-0.35, 0.3, 0.175), "forge_stone", 0.07)
    k.loft([[V(-0.35 + math.copysign(abs(math.cos(a)) ** 0.75, math.cos(a)) * r, 0.35 + math.copysign(abs(math.sin(a)) ** 0.75, math.sin(a)) * r * 0.86, z) for a in [TAU * (i + 0.5) / 12 for i in range(12)]]
            for z, r in ((0.3, 1.3), (1.7, 1.3), (2.3, 1.0), (2.8, 0.56), (4.0, 0.5))], "forge_brick")
    for z, r in ((1.72, 1.34), (3.7, 0.6)):
        k.box((r * 1.96, r * 1.72, 0.28), (-0.35, 0.35, z), "forge_bronze", 0.07)
    fire(s, (-0.35, 0.35, 3.75), 1.25, 0.36)
    F = Tr((-0.35, -0.86, 0.35))
    door = [(-0.62, 0), (0.62, 0), (0.62, 0.62), (0.36, 0.98), (0, 1.1), (-0.36, 0.98), (-0.62, 0.62)]
    k.prism([(x * 1.32, z * 1.2) for x, z in door], -0.06, 0.4, "forge_dark", axis="Y", M=F, bevel=0.04)
    g.prism(door, -0.12, 0.2, "r_glow", axis="Y", M=F)
    P = Tr((1.42, -0.1, 0.0))                               # bellows
    k.box((0.24, 0.24, 0.9), (0, 0.2, 0.45), "forge_dark", 0.03, M=P)
    for i, (z, t, key) in enumerate(((0.86, 0.12, "forge_bronze"), (1.0, 0.32, "forge_red"), (1.34, 0.12, "forge_bronze"))):
        k.prism([(-0.42, 0.9), (0.42, 0.9), (0.5, 0.2), (0.12, -0.9), (-0.12, -0.9), (-0.5, 0.2)], z, z + t, key, axis="Y", M=P @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    hammer(s, Tr((-1.55, -1.0, 0.05)) @ Rot(0.12, 4, "Y") @ Rot(-0.2, 4, "X"), 2.3, 0.52)


# ---------------------------------------------------------------------------------------------------------------------
# On the bridges
# ---------------------------------------------------------------------------------------------------------------------
def top(s):
    k = s.k
    k.box((1.3, 1.1, 0.5), (0, 0, 0.25), "forge_dark", 0.08)
    k.box((1.4, 1.2, 0.14), (0, 0, 0.5), "forge_bronze", 0.03)
    anvil(s, Tr((0, 0, 0.55)) @ Matrix.Diagonal((0.9, 1.15, 1, 1)), 0.9)
    fire(s, (-0.15, 0, 1.42), 1.3, 0.33)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    if i % 2:                                               # a pot of light
        k.lathe([(0.05, 0.02), (0.07, -0.2), (0.36, -0.3), (0.38, -0.44)], 10, "forge_bronze", at=(x, 0, z), caps=False)
        g.lathe([(0.32, -0.4), (0.34, -0.62), (0.2, -0.86), (0, -0.92)], 10, "r_glow", at=(x, 0, z))
    else:                                                   # a hammer, head down
        hammer(s, Tr((x, 0, z)) @ Rot(math.pi / 4 * (1 if i % 4 else -1), 4, "Z") @ Rot(math.pi, 4, "X"), 0.86, 0.34, "forge_steel", lit=False, sides=6)


def emblem(s, M):                                           # two hammers over a shield
    k, g = s.k, s.part("Glow")
    prof = [(-0.8, 0.72), (0, 0.9), (0.8, 0.72), (0.76, -0.05), (0.46, -0.68), (0, -1.05), (-0.46, -0.68), (-0.76, -0.05)]
    k.prism([(x * 1.13, z * 1.11) for x, z in prof], -0.08, 0.1, "forge_bronze", axis="Y", M=M)
    k.prism(prof, -0.16, 0.0, "forge_red", axis="Y", bevel=0.04, M=M)
    for e in (-1, 1):
        hammer(s, M @ Tr((0, -0.3 - 0.08 * e, 0)) @ Rot(e * 0.72, 4, "Y") @ Tr((0, 0, -1.05)) @ Matrix.Diagonal((1, 0.6, 1, 1)), 1.75, 0.4)
    g.lathe([(0.22, 0), (0.18, 0.14), (0, 0.2)], 12, "r_glow", M=M @ Tr((0, -0.52, -0.05)) @ X90)
