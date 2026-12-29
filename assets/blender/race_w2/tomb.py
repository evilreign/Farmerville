"""Tier 32: Pharaoh Cluckhamun and the First Kings, whose tomb is all polished sandstone, gold, lapis and turquoise light."""
import math

import numpy as np
from mathutils import Matrix

import bird_common as bc
from bird_common import Part, SIDES, chain_w, const_w, mix, rgb, sd_ellipsoid, sd_roundcone, smax, smin, smoothstep
from race_bridge_looks import wall
from race_chickens import GOLD, RaceChicken, path
from race_courses import TAU, V, along, ring, sign, sol, vine
from race_courses2 import X90, Y90, ball
from race_w2.forge import calm, crisp
from race_w2.moth import curve, plate

PAINTS = {
    "tomb_sand": sol((222, 190, 136), (250, 228, 180), 0.7), "tomb_tan": sol((186, 142, 92), (222, 180, 124), 0.7),
    "tomb_lapis": sol((24, 50, 142), (56, 96, 206), 0.6), "tomb_turq": sol((20, 150, 160), (84, 214, 210), 0.6),
    "tomb_gold": sol((222, 154, 40), (255, 216, 104), 0.7), "tomb_night": sol((22, 26, 58), (42, 50, 96), 0.6),
    "tomb_pool": sol((22, 146, 170), (74, 206, 214), 0.5), "tomb_petal": sol((120, 150, 240), (222, 234, 255), 0.6),
    "tomb_leaf": sol((30, 128, 96), (84, 184, 130), 0.8), "tomb_beak": sol((236, 128, 36), (255, 184, 80), 0.7),
}
THEME = dict(rooster="Pharaoh Cluckhamun", chicken="Pharaoh", size=2.35, boost="LONG LIVE THE KING!",
             hits=dict(bale="OH MUMMY!", hurdle="TOMB RAIDED!", mud="NILE DIVE!", roller="BEETLED!"),
             sign="FIRST KINGS", signColor=(255, 222, 120), track=("Marble", ((104, 112, 158), (96, 104, 150))),
             infield=("Sand", (212, 164, 98)), glow=(44, 240, 224), tint=(214, 184, 130))
FACE = (1.0, 0.06, -0.02)
MATERIALS = dict(a=sol((222, 190, 136), (250, 228, 180), 0.7), b=sol((206, 170, 114), (238, 208, 154), 0.7), c=sol((190, 150, 98), (226, 190, 134), 0.7), beam=sol((24, 50, 142), (56, 96, 206), 0.6),
                 trim=sol((222, 154, 40), (255, 216, 104), 0.7), stone=wall((206, 170, 114), (246, 220, 168), (158, 116, 74), 0.45), block=sol((222, 190, 136), (250, 228, 180), 0.7),
                 rock=sol((186, 142, 92), (222, 180, 124), 0.7))
LINE_ROPE, SWING = "tomb_gold", ("chain", "tomb_gold")

LAPIS, TURQ = (rgb(20, 40, 136), rgb(62, 104, 224)), (rgb(12, 146, 160), rgb(96, 236, 224))


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Bird(RaceChicken):
    """Pharaoh Cluckhamun: asleep for four thousand years, and still wants his breakfast at dawn."""
    VARIANTS = ["Pharaoh"]
    SYMMETRIC = False
    TARGET_TRIS, TRIS = 6400, (2000, 8000)
    LO, HI = (-0.8, -1.5, -0.03), (0.8, 0.9, 2.6)
    IRIS = rgb(70, 246, 230)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    PAL = dict(base=rgb(34, 62, 164), light=rgb(76, 116, 220), deep=rgb(20, 34, 104), neck=rgb(255, 206, 96), edge=rgb(24, 44, 124),
               tail=rgb(34, 62, 164), leg=rgb(246, 188, 72), beak=rgb(240, 116, 34), comb=rgb(246, 188, 72))

    TIPS = ((0.84, 0.16), (0.7, -0.015), (0.54, -0.15))     # a folded wing seen from its side: how far back, how high
    WING = curve([(0, 0.1), (0.3, 0.125), (0.6, 0.165), TIPS[0], (0.8, 0.09), (0.62, 0.045), TIPS[1], (0.66, -0.07), (0.48, -0.085), TIPS[2], (0.44, -0.18), (0.2, -0.165), (0, -0.12)], 3)

    def paint(self, parts, P, N, variant, fp):
        self.parts = parts
        return super().paint(parts, P, N, variant, fp)

    def extras(self):
        w, out = const_w(Head=1), []

        def cloth(P):                                       # the nemes: a dome, and two broad wings beside the neck
            q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
            dome = smax(sd_ellipsoid(q, (0, 0.375, 1.67), (0.172, 0.2, 0.185)), np.minimum(1.695 - q[:, 2], q[:, 1] - 0.375), 0.015)
            z = q[:, 2]
            wide = np.interp(z, [1.2, 1.24, 1.5, 1.72, 1.8], [0.3, 0.33, 0.3, 0.18, 0.05])
            flare = smax(smax((q[:, 0] - wide) * 0.85, np.abs(q[:, 1] - 0.3 + 0.06 * (z - 1.5)) - 0.045, 0.03), np.maximum(1.215 - z, z - 1.8), 0.03)
            return smin(dome, flare, 0.04)
        fall = chain_w([(0, 0.4, 1.8), (0, 0.33, 1.36), (0, 0.25, 1.1)], ["Head", "Neck2"], blend=0.3)
        out.append(Part("cloth", cloth, 0.012, fall, "cloth", tau=0.008))
        for sx in (-1, 1):                                  # and two strips down over the shoulders
            out.append(Part("lappet", (lambda sx: lambda P: smax(sd_roundcone(P * (1, 1, 1), (sx * 0.215, 0.33, 1.42), (sx * 0.2, 0.43, 1.1), 0.062, 0.07), np.abs((P[:, 1] - 0.375) + (P[:, 2] - 1.27) * 0.31) - 0.03, 0.02))(sx),
                            0.012, fall, "cloth", tau=0.008))
        out.append(Part("pigtail", path([(0, 0.2, 1.6), (0, 0.1, 1.42), (0, 0.04, 1.26)], [0.075, 0.06, 0.07]), 0.03, fall, "cloth", tau=0.008))
        out.append(Part("brow", lambda P: smax(sd_ellipsoid(P, (0, 0.39, 1.67), (0.182, 0.205, 0.2)), np.abs(P[:, 2] - 1.715 + 0.05 * (P[:, 1] - 0.4)) - 0.026, 0.01), 0.0, w, "gold", tau=0.008))
        out.append(Part("cobra", path([(0, 0.52, 1.74), (0, 0.6, 1.79), (0, 0.585, 1.9), (0, 0.6, 1.985), (0, 0.67, 1.985)], [0.034, 0.038, 0.04, 0.042, 0.026]), 0.01, w, "gold", tau=0.008))
        out.append(Part("hood", lambda P: sd_ellipsoid(P, (0, 0.59, 1.895), (0.115, 0.034, 0.1)), 0.02, w, "hood", tau=0.008))
        out.append(Part("beard", path([(0, 0.545, 1.5), (0, 0.575, 1.39), (0, 0.6, 1.25), (0, 0.64, 1.2)], [0.034, 0.042, 0.05, 0.03]), 0.012, const_w(Jaw=0.5, Head=0.5), "beard", tau=0.008))

        def broad(P):                                       # the great collar, lying on breast and shoulders
            d = smin(self.torso_sdf(P), sd_roundcone(P, (0, 0.17, 0.98), (0, 0.29, 1.3), 0.19, 0.12), 0.1)
            r = np.linalg.norm(P - np.array((0, 0.24, 1.25)), axis=1)
            return smax(np.abs(d - 0.012) - 0.032, r - 0.385, 0.02)
        out.append(Part("broad", broad, 0.0, lambda P: {"Chest": smoothstep(1.3, 1.1, P[:, 2]) + 0.001, "Neck": smoothstep(1.1, 1.3, P[:, 2])}, "broad", tau=0.008))
        out.append(Part("scarab", lambda P: sd_ellipsoid(P, (0, 0.475, 0.9), (0.085, 0.06, 0.1)), 0.0, const_w(Chest=1), "scarab", tau=0.006))
        out.append(Part("belt", lambda P: smax(np.abs(self.torso_sdf(P) - 0.01) - 0.03, np.abs(P[:, 2] - 0.7 + 0.12 * P[:, 1]) - 0.04, 0.02), 0.0, const_w(Hips=0.6, Spine=0.4), "gold", tau=0.008))

        for s, sx in SIDES.items():                         # falcon wings: three broad feathers and a shoulder of gold
            ww = calm(chain_w([(sx * 0.33, 0.16, 1.08), (sx * 0.34, -0.12, 1.02), (sx * 0.31, -0.55, 0.96)], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.3), 0.55)
            out.append(Part("wing" + s, plate(self.WING, (sx * 0.365, 0.1, 0.985), (-sx * 0.05, -1, 0), (sx * 0.12, 0, 1), 0.032), 0.004, ww, "wings", tau=0.006))
            out.append(Part("shoulder", (lambda sx: lambda P: sd_ellipsoid(P, (sx * 0.37, 0.09, 0.98), (0.075, 0.15, 0.175), bc.rot_x(-14)))(sx), 0.004, calm(const_w(**{f"Wing{s}_Upper": 1}), 0.55), "shoulder", tau=0.006))

        tail = const_w(Tail1=0.5, Tail2=0.5)
        out.append(Part("rump", lambda P: sd_ellipsoid(P, (0, -0.46, 1.16), (0.17, 0.11, 0.13), bc.rot_x(30)), 0.03, tail, "gold", tau=0.01))
        for i, sx in enumerate((-2, -1, 0, 1, 2)):          # a fan of five broad plumes
            a = math.radians(sx * 24)
            L = 1.04 - 0.08 * abs(sx)
            d = np.array((math.sin(a) * 0.92, -0.5 * math.cos(a) - 0.12, 0.9 * math.cos(a)))
            d /= np.linalg.norm(d)
            n = np.array((0.0, -0.9, -0.5))
            n = n - d * (n @ d)
            n /= np.linalg.norm(n)
            R = np.stack([np.cross(d, n), n, d], 1)
            p0 = np.array((sx * 0.045, -0.44 - 0.02 * (abs(sx) % 2), 1.14))

            def plume(P, p0=p0, R=R, L=L):
                q = (P - p0) @ R
                u = q[:, 2] / L
                half = np.interp(u, [0, 0.35, 0.72, 0.9, 1.0], [0.055, 0.095, 0.16, 0.135, 0.0])
                D = smax((np.abs(q[:, 0]) - half) * 0.8, np.abs(q[:, 1] - 0.12 * u * u) - 0.024 - 0.012 * smoothstep(0.03, 0.0, np.abs(q[:, 0])), 0.02)
                return smax(D, np.maximum(-q[:, 2], q[:, 2] - L), 0.02)
            out.append(Part(f"plume{i}", plume, 0.004, tail, f"plume{i % 2}", tau=0.006))

        b = const_w(Chest=0.5, Spine=0.5)                   # the crook of a king, slung on his back
        A, d = np.array((-0.16, -0.2, 1.1)), np.array((0.6, 0.02, 0.8))
        d /= np.linalg.norm(d)
        side = np.array((0.72, -0.5, -0.4))               # the hook opens out and back, so that it reads from every side
        side -= d * (side @ d)
        side /= np.linalg.norm(side)
        L, r = 0.84, 0.13
        c = A + d * L + side * r
        hook = [tuple(c + r * (-math.cos(a) * side + math.sin(a) * d)) for a in [math.radians(q) for q in (0, 30, 60, 90, 120, 150, 180, 212)]]
        self.staff = [tuple(A), tuple(A + d * L * 0.5)] + hook
        out.append(Part("crook", path(self.staff, [0.05] * (len(self.staff) - 1) + [0.044]), 0.0, b, "crook", tau=0.006))
        out.append(Part("knob", lambda P: np.linalg.norm(P - np.array(hook[-1]), axis=1) - 0.066, 0.0, b, "gold", tau=0.006))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = lambda c: mix(c[0], c[1], smoothstep(-0.5, 0.8, N[:, 2]))
        gold, lapis, turq = lit(GOLD), lit(LAPIS), lit(TURQ)
        soft = lambda q, w=0.005: smoothstep(-w, w, q)      # 0 to 1 where q passes 0, a texel or two wide: no steps in the edge
        on = lambda name, c, col, grow=0.004: mix(col, c, crisp(self.parts, P, name, grow))
        plume_ = np.isin(region, ["plume0", "plume1"])
        col = np.where(np.isin(region, ["neck", "head"])[:, None], gold, col)
        col = np.where((region == "body")[:, None], lapis, col)
        r = np.linalg.norm(P - np.array((0, 0.24, 1.25)), axis=1)               # the great collar: gold, turquoise, gold, lapis
        rings = mix(mix(mix(lapis, gold, soft(r - 0.215)), turq, soft(r - 0.285)), gold, soft(r - 0.35))
        col = np.where(plume_[:, None], col, on("broad", rings, col, 0.01))
        d = np.linalg.norm(P - np.array((0, 0.62, 1.78)), axis=1)               # broad stripes running back and down from the brow
        lap = (np.abs(x) > 0.135) * (y > 0.34) * (z < 1.45)
        stripes = np.where(lap, np.where((np.abs(z - 1.27) < 0.05) | (z < 1.13), -1.0, 1.0) * np.minimum(np.abs(np.abs(z - 1.27) - 0.05), np.abs(z - 1.13)), np.sin(d * TAU / 0.18) * 0.03)
        stripes = np.where((np.abs(x) < 0.135) * (y > 0.36) * (z < 1.5), 1.0, stripes)
        col = on("cloth", mix(lapis, gold, soft(stripes)), col, 0.002)
        col = on("beard", mix(gold, lapis, soft(z - 1.27)), col)
        along_ = np.full(len(P), 0.0)                       # how far up the crook, for its bands
        best, at = np.full(len(P), 9.0), 0.0
        for p, q in zip(self.staff, self.staff[1:]):
            p, q = np.array(p), np.array(q)
            n = np.linalg.norm(q - p)
            t = np.clip((P - p) @ (q - p) / n ** 2, 0, 1)
            away = np.linalg.norm(P - p - t[:, None] * (q - p), axis=1)
            along_, best = np.where(away < best, at + t * n, along_), np.minimum(best, away)
            at += n
        col = on("crook", mix(lapis, gold, soft(np.sin(along_ * TAU / 0.26 + 0.5) * 0.04)), col, 0.0)
        col = np.where((region == "hood")[:, None], mix(gold, turq, (N[:, 1] > 0.0) * soft((1 - np.hypot(x / 0.085, (z - 1.895) / 0.072)) * 0.08)), col)
        a, v = 0.1 - y, z - 0.985                           # three broad feathers a side, their points dipped in gold
        up, low = v - 0.03 - 0.02 * a, v + 0.055 + 0.055 * a
        c = mix(mix(lapis, turq, soft(low)), lapis, soft(up))
        which = np.where(up > 0, 0, np.where(low > 0, 1, 2))
        near = np.hypot(a - np.array(self.TIPS)[which, 0], v - np.array(self.TIPS)[which, 1])
        col = on("wings", mix(c, gold, soft(0.17 - near)), col, 0.0)
        q = np.hypot((y - 0.09) / 0.15, (z - 0.98) / 0.175)
        col = on("shoulder", mix(mix(turq, lapis, soft((q - 0.42) * 0.15)), gold, soft((q - 0.74) * 0.15)), col, 0.0)
        u = np.linalg.norm(P - np.array((0, -0.44, 1.14)), axis=1)
        for i, (c, tip) in enumerate(((lapis, gold), (gold, lapis))):
            col = np.where((region == f"plume{i}")[:, None], mix(mix(c, turq, soft(u - 0.66)), tip, soft(u - 0.8)), col)
        col = on("scarab", mix(turq, gold, soft(z - 0.945)), col, 0.0)
        col = on("gold", gold, col)
        a = np.stack([np.abs(x), y, z], 1)                  # the painted eye of a king
        c = fp["eyeR"] * (np.sign(fp["eyeR"][0]), 1, 1)
        line = smoothstep(0.02, 0.012, np.abs(a[:, 2] - c[2] - 0.12 * (a[:, 1] - c[1]))) * (a[:, 1] < c[1] - 0.03) * (a[:, 1] > c[1] - 0.12)
        ringd = np.linalg.norm(a - c, axis=1)
        return mix(col, rgb(26, 44, 140), (region == "head") * np.maximum(line, smoothstep(0.074, 0.066, ringd)))


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def frustum(k, at, w0, d0, w1, d1, h, key, bevel=0.0):
    x, y, z = at
    k.loft([[V(x + sx * w / 2, y + sy * d / 2, zz) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, zz in ((w0, d0, z), (w1, d1, z + h))], key, bevel=bevel)


def cornice(k, at, w, d, h, key="tomb_sand", trim="tomb_gold"):
    """The flared top of everything the first kings built."""
    x, y, z = at
    k.box((w + 0.12 * h, d + 0.12 * h, h * 0.22), (x, y, z + h * 0.11), trim, 0.0)
    k.loft([[V(x + sx * (w / 2 + o * h), y + sy * (d / 2 + o * h), z + u * h) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for o, u in ((0.0, 0.2), (0.06, 0.5), (0.2, 0.72), (0.34, 0.8), (0.34, 1.0))], key)


def ankh(k, M, q, key, t=0.12):
    """In M's XZ plane, its middle at the origin and 2 q high."""
    n = 14
    rows = []
    for i in range(n + 1):
        a = -math.pi / 2 + 0.22 + (TAU - 0.44) * i / n
        c, s_ = math.cos(a), math.sin(a)
        rows.append([M @ V(c * r * 0.72 * q, y * q, (0.52 + s_ * r) * q) for r, y in ((0.48, -t), (0.48, t), (0.26, t), (0.26, -t))])
    k.loft(rows, key)
    k.prism([(-0.17 * q, 0.25 * q), (0.17 * q, 0.25 * q), (0.12 * q, 0.0), (0.2 * q, -1.0 * q), (-0.2 * q, -1.0 * q), (-0.12 * q, 0.0)], -t * q * 1.05, t * q * 1.05, key, axis="Y", M=M)
    for e in (-1, 1):
        k.prism([(e * 0.08 * q, -0.05 * q), (e * 0.52 * q, -0.12 * q), (e * 0.52 * q, 0.26 * q), (e * 0.08 * q, 0.16 * q)], -t * q * 0.95, t * q * 0.95, key, axis="Y", M=M)


def glyph(k, M, q, which, key="r_glow", t=0.07):
    """Big plain signs, raised: an ankh, an eye, a sun on the horizon, a feather. About 2 q high."""
    if which == "ankh":
        ankh(k, M, q, key, t / q)
    elif which == "eye":
        for e in (-1, 1):
            k.prism([(-1.0 * q, 0), (-0.45 * q, e * 0.42 * q), (0.4 * q, e * 0.42 * q), (1.0 * q, 0), (0.4 * q, e * 0.24 * q), (-0.45 * q, e * 0.24 * q)], -t, t, key, axis="Y", M=M @ Matrix.Translation((0, 0, 0.1 * q)))
        k.lathe([(0.17 * q, -t), (0.17 * q, t)], 10, key, M=M @ Matrix.Translation((0, 0, 0.1 * q)) @ X90)
        k.prism([(-0.3 * q, -0.36 * q), (-0.08 * q, -0.36 * q), (-0.02 * q, -0.95 * q), (-0.22 * q, -0.95 * q)], -t, t, key, axis="Y", M=M)
    elif which == "sun":
        k.lathe([(0.52 * q, -t), (0.52 * q, t)], 14, key, M=M @ Matrix.Translation((0, 0, 0.3 * q)) @ X90)
        k.prism([(-0.95 * q, -0.75 * q), (0.95 * q, -0.75 * q), (0.95 * q, -0.45 * q), (-0.95 * q, -0.45 * q)], -t, t, key, axis="Y", M=M)
    else:
        k.prism([(-0.12 * q, -1.0 * q), (0.12 * q, -1.0 * q), (0.4 * q, 0.35 * q), (0.3 * q, 0.85 * q), (-0.1 * q, 1.0 * q), (-0.34 * q, 0.6 * q), (-0.3 * q, 0.1 * q)], -t, t, key, axis="Y", M=M)


def king(s, M, q=1.0, face="tomb_gold", body=True):
    """A rooster in a striped headdress, looking along M's -Y: 2.6 q wide and 2.7 q high, the middle of his face at the origin."""
    k, g = s.k, s.part("Glow")
    M = M @ Matrix.Diagonal((q, q, q, 1))
    prof = [(1.02, -1.35), (1.18, -1.0), (1.22, -0.62), (1.14, -0.24), (0.98, 0.14), (0.9, 0.5), (0.7, 0.86), (0.28, 1.08)]
    sq = lambda v: math.copysign(abs(v) ** 0.7, v)
    deep = lambda z: 0.42 + 0.34 * max(0.0, min(1.0, (z + 0.6) / 0.8)) - 0.28 * max(0.0, z - 0.5)
    for i, ((w0, z0), (w1, z1)) in enumerate(zip(prof, prof[1:])):
        k.loft([[M @ V(sq(math.cos(TAU * j / 12)) * w, 0.3 + sq(math.sin(TAU * j / 12)) * deep(z), z) for j in range(12)] for w, z in ((w0, z0), (w1, z1))], "tomb_lapis" if i % 2 else "tomb_gold", caps=i in (0, 6))
    ball(k, (0, 0, 0), 0.72, face, 14, 8, 1.0, M @ Matrix.Translation((0, -0.18, 0.02)))
    k.loft([[M @ V(sq(math.cos(TAU * j / 12)) * w, -0.02 + sq(math.sin(TAU * j / 12)) * 0.86, z) for j in range(12)] for w, z in ((0.93, 0.44), (0.88, 0.66))], "tomb_gold")
    k.lathe([(0.3, 0), (0.24, 0.32), (0, 0.72)], 7, "tomb_beak", M=along(M @ V(0, -0.78, -0.12), M.to_3x3() @ V(0, -1, -0.28)))
    for e in (-1, 1):
        g.lathe([(0.19, -0.1), (0.17, 0.06), (0, 0.1)], 10, "r_glow", M=M @ Matrix.Translation((e * 0.4, -0.74, 0.16)) @ Matrix.Rotation(e * 0.5, 4, "Z") @ X90)
        if body:                                            # the strips over his chest
            for i in range(3):
                k.box((0.44, 0.24, 0.36), (e * 0.78, -0.42, -0.74 - 0.355 * i), "tomb_gold" if i % 2 else "tomb_lapis", 0.0, M=M)
    k.tube([M @ V(0, -0.66, -0.55), M @ V(0, -0.72, -1.0), M @ V(0, -0.88, -1.4)], [0.13 * q, 0.16 * q, 0.2 * q], "tomb_lapis", 7)
    k.tube([M @ V(0, -0.78, 0.6), M @ V(0, -1.0, 0.85), M @ V(0, -0.92, 1.15), M @ V(0, -1.12, 1.32)], [0.13 * q, 0.14 * q, 0.13 * q, 0.08 * q], "tomb_gold", 6)
    k.lathe([(0, -0.3), (0.24, -0.08), (0.22, 0.14), (0, 0.3)], 8, "tomb_turq", M=M @ Matrix.Translation((0, -0.95, 1.0)) @ Matrix.Diagonal((1, 0.45, 1, 1)))


def cobra(s, M, q=1.0, sun=False):
    """Rearing up, 3 q high, looking along M's -Y."""
    k, g = s.k, s.part("Glow")
    P = lambda *p: M @ (V(*p) * q)
    vine(k, [P(0.0, 0.52, 0.16), P(-0.42, 0.3, 0.16), P(-0.3, -0.18, 0.18), P(0.1, -0.05, 0.5), P(0, 0.2, 1.1), P(0, 0.12, 1.9), P(0, -0.05, 2.5)], [0.09 * q, 0.2 * q, 0.24 * q, 0.26 * q, 0.24 * q, 0.2 * q, 0.2 * q], "tomb_gold", 8, 3)
    H = M @ Matrix.Translation((0, -0.02 * q, 1.75 * q)) @ Matrix.Diagonal((q, q * 0.28, q, 1))
    k.lathe([(0.14, -0.95), (0.48, -0.5), (0.66, 0.05), (0.56, 0.5), (0.2, 0.8)], 12, "tomb_gold", M=H)
    for z0, z1, w0, w1, key in ((-0.62, -0.2, 0.26, 0.42, "tomb_lapis"), (-0.12, 0.3, 0.45, 0.42, "tomb_turq")):
        k.prism([(-w0 * q, (1.75 + z0) * q), (w0 * q, (1.75 + z0) * q), (w1 * q, (1.75 + z1) * q), (-w1 * q, (1.75 + z1) * q)], -0.25 * q, -0.05 * q, key, axis="Y", bevel=0.03 * q, M=M)
    k.loft([[P(math.cos(TAU * i / 8) * w, -y, 2.6 + math.sin(TAU * i / 8) * h) for i in range(8)] for y, w, h in ((-0.18, 0.16, 0.14), (0.1, 0.3, 0.2), (0.42, 0.24, 0.15), (0.64, 0.12, 0.08))], "tomb_gold")
    for e in (-1, 1):
        ball(g, P(e * 0.22, -0.32, 2.7), 0.09 * q, "r_glow", 7, 4)
    if sun:
        g.lathe([(0.34 * q, -0.07 * q), (0.34 * q, 0.07 * q)], 14, "r_glow", M=M @ Matrix.Translation((0, 0.08 * q, 3.12 * q)) @ X90)
        k.lathe([(0.33 * q, -0.1 * q), (0.42 * q, -0.1 * q), (0.42 * q, 0.1 * q), (0.33 * q, 0.1 * q)], 14, "tomb_lapis", M=M @ Matrix.Translation((0, 0.08 * q, 3.12 * q)) @ X90, closed=True)


def scarab(k, M, q, body="tomb_turq", trim="tomb_gold"):
    """Seen from above, in M's XZ plane, its head at +Z, its back towards -Y. About 2 q high."""
    S = M @ Matrix.Diagonal((q, q * 0.4, q, 1))
    for e in (-1, 1):                                       # wing cases with a line of gold between
        k.loft([[S @ V(e * (0.04 + u * w * 1.0), -math.sin(math.acos(min(1, u * 0.96))) * d, z) for u in (0, 0.35, 0.7, 1.0)] + [S @ V(e * (0.04 + w), 0.1, z), S @ V(e * 0.04, 0.1, z)]
                for z, w, d in ((-0.95, 0.08, 0.2), (-0.75, 0.42, 0.55), (-0.25, 0.64, 0.8), (0.15, 0.62, 0.75))], body)
        for z, dz, L in ((0.5, 0.38, 0.62), (-0.05, 0.05, 0.6), (-0.5, -0.4, 0.55)):
            k.tube([S @ V(e * 0.5, 0, z), S @ V(e * (0.5 + L * 0.6), -0.05, z + dz * 0.5), S @ V(e * (0.5 + L * 0.8), 0, z + dz * 1.5)], [0.09 * q, 0.09 * q, 0.05 * q], trim, 5)
    k.loft([[S @ V(math.cos(TAU * i / 10) * w, -max(-0.1, math.sin(TAU * i / 10)) * d, z) for i in range(10)] for z, w, d in ((0.17, 0.66, 0.78), (0.4, 0.6, 0.72), (0.56, 0.4, 0.5))], trim)
    k.loft([[S @ V(math.cos(TAU * i / 10) * w, -max(-0.1, math.sin(TAU * i / 10)) * d, z) for i in range(10)] for z, w, d in ((0.52, 0.34, 0.45), (0.75, 0.3, 0.38), (0.92, 0.12, 0.2))], body)


def plumes(k, M, q, keys=("tomb_gold", "tomb_lapis", "tomb_turq")):
    """A long straight falcon's wing along M's +X in its XZ plane, 3 q long: a rank of broad feathers under an arm of gold."""
    n = 6
    for i in range(n):
        t = i / (n - 1)
        p, a = V(0.25 + 1.45 * t, 0, 0.08 + 0.1 * t), -1.45 + 1.4 * t
        L = 0.85 + 0.5 * t
        d = V(math.cos(a), 0, math.sin(a))
        m = V(-d.z, 0, d.x)
        for u0, u1, h0, h1, h2, key, f in ((0.0, 0.62, 0.13, 0.17, 0.185, keys[1 + i % 2], 0), (0.6, 1.0, 0.185, 0.15, 0.02, keys[0], 1)):
            k.loft([[M @ ((p + d * L * u + m * w) * q + V(0, y * q, 0)) for w, y in ((h, 0), (0, -0.09 - 0.02 * f), (-h, 0), (0, 0.09 + 0.02 * f))] for u, h in ((u0, h0), ((u0 + u1) / 2, h1), (u1, h2))], key)
    k.tube([M @ (V(*c) * q) for c in ((0, 0, -0.05), (0.7, 0, 0.17), (1.5, 0, 0.24), (2.05, 0, 0.2))], [0.2 * q, 0.2 * q, 0.16 * q, 0.06 * q], keys[0], 7)


def obelisk(s, at, w, h, glyphs=("ankh", "eye"), yaw=0.0):
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z")
    sq = lambda q, z: [M @ V(sx * q, sy * q, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    k.loft([sq(w * 0.72, 0), sq(w * 0.72, w * 0.4)], "tomb_tan", bevel=0.05)
    k.loft([sq(w * 0.5, w * 0.38), sq(w * 0.36, h - w * 0.75)], "tomb_sand", bevel=0.05)
    k.loft([sq(w * 0.4, h - w * 0.8), sq(w * 0.4, h - w * 0.68), sq(0.02, h)], "tomb_gold")
    k.loft([sq(w * 0.5, w * 0.62), sq(w * 0.495, w * 0.86)], "tomb_lapis")
    for i, name in enumerate(glyphs):
        t = (i + 0.75) / (len(glyphs) + 0.45)
        z = w * 0.4 + (h - w * 1.2) * t
        half = w * (0.5 - 0.14 * (z - w * 0.38) / (h - w * 1.13))
        glyph(g, M @ Matrix.Translation((0, -half - 0.01, z)) @ Matrix.Rotation(-0.14 * w / h, 4, "X"), half * 0.74, name)


def jar(s, at, q=1.0, lid="tomb_lapis"):
    """A canopic jar with somebody's likeness for a lid, 2.4 q high."""
    k, (x, y, z) = s.k, at
    k.lathe([(0.42 * q, 0), (0.5 * q, 0.1 * q), (0.66 * q, 0.95 * q), (0.62 * q, 1.25 * q), (0.46 * q, 1.42 * q)], 12, "tomb_sand", at=at)
    k.lathe([(0.63 * q, 0.62 * q), (0.7 * q, 0.95 * q), (0.67 * q, 1.12 * q)], 12, lid, at=at, caps=False)
    k.lathe([(0.52 * q, 1.4 * q), (0.52 * q, 1.52 * q), (0.4 * q, 1.62 * q), (0.4 * q, 1.95 * q), (0.24 * q, 2.18 * q), (0, 2.24 * q)], 10, "tomb_gold", at=at)
    k.lathe([(0.15 * q, 0), (0, 0.36 * q)], 6, "tomb_beak", M=along((x, y - 0.36 * q, z + 1.84 * q), (0, -1, -0.2)))
    k.prism([(y - 0.28 * q, z + 2.05 * q), (y - 0.3 * q, z + 2.42 * q), (y - 0.02 * q, z + 2.3 * q), (y + 0.12 * q, z + 2.5 * q), (y + 0.28 * q, z + 1.95 * q)], x - 0.07 * q, x + 0.07 * q, "r_red", axis="X")


def lotus(k, at, r, key="tomb_petal", heart="tomb_gold", n=7, up=0.55):
    x, y, z = at
    for j, (m, q, tilt) in enumerate(((n, 1.0, up), (n - 2, 0.72, up * 2.4))):
        for i in range(m):
            a = TAU * (i + 0.5 * j) / m
            d = V(math.cos(a), math.sin(a), tilt).normalized()
            side = V(-math.sin(a), math.cos(a), 0)
            nrm = d.cross(side)
            c = V(x, y, z)
            k.loft([[c + d * r * q * u + side * w * r + nrm * f * r * 0.07 for w, f in ((h, 0), (0, 1), (-h, 0), (0, -1))] for u, h in ((0.05, 0.07), (0.55, 0.22 * q ** 0.5), (1.0, 0.015))], key)
    ball(k, (x, y, z + r * 0.22), r * 0.22, heart, 8, 5)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a king's sceptre between two lotus columns
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.lathe([(0.55, 0), (0.55, 0.22), (0.3, 0.34), (0.26, 0.95), (0.3, 1.05)], 10, "tomb_sand", at=(e * 2.1, 0, 0))
        k.lathe([(0.3, 0), (0.42, 0.18), (0.6, 0.62), (0.5, 0.62), (0.4, 0.5), (0, 0.5)], 8, "tomb_turq", at=(e * 2.1, 0, 1.0))
        k.lathe([(0.31, 0), (0.36, 0.08), (0.31, 0.16)], 10, "tomb_gold", at=(e * 2.1, 0, 0.88), caps=False)
        ball(g, (e * 2.1, 0, 1.78), 0.32, "r_glow", 10, 6)
    M = Matrix.Translation((-1.75, 0, 1.36)) @ Y90
    for i in range(7):                                      # striped like his headdress
        k.lathe([(0.25, 0), (0.29, 0.05), (0.29, 0.45), (0.25, 0.5)], 10, "tomb_gold" if i % 2 == 0 else "tomb_lapis", M=M @ Matrix.Translation((0, 0, i * 0.5)))


def bale(s):                                                # do not wake
    k, g = s.k, s.part("Glow")
    k.box((4.3, 2.2, 0.34), (0, 0, 0.17), "tomb_tan", 0.07)
    k.box((3.7, 1.8, 0.24), (0, 0, 0.45), "tomb_sand", 0.05)
    B = Matrix.Translation((0, 0.15, 0.55))
    out = [(-0.62, 0), (0.62, 0), (0.98, 1.6), (1.18, 2.45), (0.9, 2.85), (-0.9, 2.85), (-1.18, 2.45), (-0.98, 1.6)]
    k.prism([(x * 1.09, z) for x, z in out], -0.05, 0.75, "tomb_lapis", axis="Y", bevel=0.05, M=B)
    k.prism(out, -0.62, -0.03, "tomb_gold", axis="Y", bevel=0.13, M=B)
    king(s, B @ Matrix.Translation((0, -0.35, 2.75)), 0.93)
    for z, w, key in ((0.34, 0.6, "tomb_lapis"), (0.82, 0.74, "tomb_turq"), (1.3, 0.86, "tomb_lapis")):     # bands round his feet
        k.box((w * 2 + 0.06, 0.12, 0.24), (0, -0.62, z), key, 0.0, M=B)
    for e in (-1, 1):
        jar(s, (e * 1.62, -0.35, 0.56), 0.72, "tomb_turq" if e > 0 else "tomb_lapis")


def mud(s):                                                 # the lotus pool
    k, g = s.k, s.part("Glow")
    for r0, z0, r1, z1, key in ((2.36, 0.0, 2.36, 0.12, "tomb_sand"), (2.2, 0.1, 2.16, 0.26, "tomb_lapis"), (2.02, 0.2, 1.98, 0.32, "tomb_gold")):
        k.loft([ring(8, r, z, c=(0, 0), sy=1.27) for r, z in ((r0, z0), (r1, z1), (1.8, z1), (1.8, 0.05))], key, caps=False)
    k.loft([ring(8, r, z, sy=1.27) for r, z in ((1.84, 0.02), (1.84, 0.13))], "tomb_pool")
    for x, y, r in ((-0.72, 0.95, 0.72), (0.78, -0.95, 0.66), (-0.75, -1.0, 0.42)):
        k.lathe([(r, 0.0), (r * 1.06, 0.07), (0, 0.04)], 12, "tomb_leaf", at=(x, y, 0.12))
    lotus(k, (-0.72, 0.95, 0.16), 0.52, up=0.42)
    lotus(k, (0.78, -0.95, 0.16), 0.48, up=0.42)
    g.lathe([(0.2, 0), (0.16, 0.12), (0, 0.18)], 9, "r_glow", at=(0.75, 0.75, 0.12))


def boost(s):                                               # the key of life
    ankh(s.k, Matrix.Translation((0, 0, 1.4)), 1.4, "tomb_gold", 0.13)
    g = s.part("Glow")
    for e in (-1, 1):
        M = Matrix.Translation((0, e * 0.2, 1.4))
        g.prism([(-0.09, -0.1), (0.09, -0.1), (0.14, -1.2), (-0.14, -1.2)], -0.03, 0.03, "r_glow", axis="Y", M=M)
    g.lathe([(0.3, -0.12), (0.3, 0.12)], 14, "r_glow", M=Matrix.Translation((0, 0, 1.4 + 0.52 * 1.4)) @ X90 @ Matrix.Diagonal((0.75, 1.05, 1, 1)))


def roller(s):                                              # the sun, and who rolls it
    k, g = s.k, s.part("Glow")
    c = Matrix.Translation((0, 0, 1.9)) @ X90
    k.lathe([(1.0, -1.42), (1.42, -1.1), (1.72, -0.6), (1.76, -0.5)], 22, "tomb_gold", M=c, caps=False)
    k.lathe([(1.76, 0.5), (1.72, 0.6), (1.42, 1.1), (1.0, 1.42)], 22, "tomb_gold", M=c, caps=False)
    k.lathe([(1.74, -0.52), (1.84, -0.46), (1.9, 0), (1.84, 0.46), (1.74, 0.52)], 22, "tomb_lapis", M=c, caps=False)
    for e in (-1, 1):
        M = Matrix.Translation((0, 0, 1.9)) @ Matrix.Rotation(0 if e < 0 else math.pi, 4, "Z") @ Matrix.Translation((0, -1.4, 0))
        k.lathe([(1.06, -0.1), (1.06, 0.1), (0.94, 0.14), (0.94, 0.02), (0, 0.02)], 20, "tomb_lapis", M=M @ X90, caps=False)
        g.lathe([(1.3, 0), (1.3, 0.05), (1.12, 0.12), (1.06, 0.06)], 22, "r_glow", M=M @ Matrix.Translation((0, 0.12, 0)) @ X90, caps=False)
        scarab(k, M, 0.82)


def rail(s):
    k, g = s.k, s.part("Glow")
    k.box((1.15, 1.15, 0.5), (-4.0, 0, 0.25), "tomb_tan", 0.07)
    frustum(k, (-4.0, 0, 0.48), 0.92, 0.92, 0.8, 0.8, 0.62, "tomb_sand", 0.04)
    k.box((0.96, 0.96, 0.16), (-4.0, 0, 1.16), "tomb_gold", 0.03)
    cobra(s, Matrix.Translation((-4.0, 0, 1.2)), 0.78)
    k.box((7.1, 0.62, 0.34), (0.0, 0, 0.17), "tomb_tan", 0.05)
    k.box((7.1, 0.44, 0.96), (0.0, 0, 0.78), "tomb_sand", 0.0)
    k.box((7.12, 0.52, 0.62), (0.0, 0, 0.8), "tomb_lapis", 0.0)      # one broad inlay from post to post
    g.box((7.13, 0.57, 0.16), (0.0, 0, 0.8), "r_glow", 0)
    k.loft([[V(x, sy * d, z) for sy, d, z in ((-1, 0.22, 1.24), (-1, 0.42, 1.52), (-1, 0.42, 1.68), (1, 0.42, 1.68), (1, 0.42, 1.52), (1, 0.22, 1.24))] for x in (-3.55, 3.55)], "tomb_gold")


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):                                       # two pylons
        x0 = e * 11.75
        frustum(k, (x0, 0, 0), 5.1, 3.9, 5.0, 3.8, 0.9, "tomb_tan", 0.1)
        frustum(k, (x0, 0, 0.88), 4.7, 3.4, 3.5, 2.4, 11.9, "tomb_sand", 0.1)
        frustum(k, (x0, 0, 1.2), 4.72, 3.44, 4.64, 3.38, 0.7, "tomb_lapis")
        frustum(k, (x0, 0, 1.9), 4.7, 3.42, 4.66, 3.38, 0.24, "tomb_gold")
        frustum(k, (x0, 0, 11.1), 3.72, 2.62, 3.64, 2.56, 0.6, "tomb_lapis")
        cornice(k, (x0, 0, 12.7), 3.5, 2.4, 1.5)
        for z, name in ((3.9, "ankh"), (6.6, "eye"), (9.2, "sun")):
            t = (z - 0.88) / 11.9
            glyph(g, Matrix.Translation((x0, -1.72 + 0.5 * t, z)) @ Matrix.Rotation(-0.042, 4, "X"), 1.12 - 0.2 * t, name, t=0.1)
        k.tube([(e * 14.0, -2.35, 0), (e * 13.6, -1.75, 16.6)], [0.22, 0.14], "tomb_gold", 7)          # a pole with a long pennant
        ball(k, (e * 13.6, -1.74, 16.75), 0.32, "tomb_gold", 8, 5)
        for z, key in ((15.5, "tomb_lapis"), (14.75, "tomb_turq")):
            k.loft([[V(e * (13.62 + 2.9 * u), -1.76 - 0.28 * math.sin(u * 5), z + h) for h in (0.36 * (1 - 0.9 * u), -0.36 * (1 - 0.9 * u))] + [V(e * (13.62 + 2.9 * u), -1.68 - 0.28 * math.sin(u * 5), z + h) for h in (-0.36 * (1 - 0.9 * u), 0.36 * (1 - 0.9 * u))] for u in (0, 0.33, 0.66, 1)], key)
        cobra(s, Matrix.Translation((e * 9.75, -2.6, 0)), 1.05)
        plumes(k, Matrix.Translation((e * 1.35, -0.5, 15.9)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 2.55)
    k.box((19.6, 1.8, 1.0), (0, 0, 13.05), "tomb_sand", 0.08)
    k.box((19.5, 1.9, 0.26), (0, 0, 12.75), "tomb_lapis", 0.0)
    cornice(k, (0, 0, 13.5), 6.2, 1.5, 0.9)
    D = Matrix.Translation((0, -0.55, 16.0)) @ X90         # the winged sun
    k.lathe([(1.35, -0.4), (1.72, -0.3), (1.72, 0.25), (1.5, 0.42), (1.35, 0.3)], 22, "tomb_gold", M=D, caps=False)
    g.lathe([(1.4, -0.3), (1.4, 0.3), (0.7, 0.5), (0, 0.55)], 20, "r_glow", M=D)
    sign(s, 11.0, key="tomb_lapis", frame="tomb_gold", y=-0.9)


def decora(s):                                              # who has the head of a rooster and the body of a lion?
    k, g = s.k, s.part("Glow")
    k.box((6.2, 8.6, 0.8), (0, 0.4, 0.4), "tomb_tan", 0.1)
    k.box((6.24, 8.64, 0.26), (0, 0.4, 0.42), "tomb_gold", 0.0)
    k.box((5.6, 8.0, 0.5), (0, 0.4, 1.02), "tomb_sand", 0.06)
    z = 1.25
    rows = [(-1.6, 0.95, 1.5, 3.1), (-1.2, 1.35, 0.4, 3.9), (0.0, 1.4, 0.2, 3.9), (1.6, 1.35, 0.1, 3.3), (3.0, 1.6, 0.0, 3.2), (3.9, 1.3, 0.1, 2.6), (4.2, 0.6, 0.6, 1.8)]
    sq = lambda v: math.copysign(abs(v) ** 0.75, v)
    k.loft([[V(sq(math.cos(TAU * i / 12)) * w, y, z + (a + b) / 2 + sq(math.sin(TAU * i / 12)) * (b - a) / 2) for i in range(12)] for y, w, a, b in rows], "tomb_sand")
    for e in (-1, 1):
        k.loft([[V(e * 1.35 + sq(math.cos(TAU * i / 10)) * w, y, z + h / 2 + sq(math.sin(TAU * i / 10)) * h / 2) for i in range(10)] for y, w, h in ((-3.45, 0.42, 0.55), (-3.2, 0.62, 0.95), (-2.4, 0.6, 0.95), (-1.0, 0.55, 1.1), (-0.2, 0.5, 1.6))], "tomb_sand")
        k.loft([[V(e * 1.62 + sq(math.cos(TAU * i / 10)) * w, y, z + h / 2 + sq(math.sin(TAU * i / 10)) * h / 2) for i in range(10)] for y, w, h in ((0.9, 0.3, 0.6), (1.6, 0.55, 1.5), (2.8, 0.7, 2.3), (3.8, 0.45, 1.5))], "tomb_sand")
        k.box((1.3, 0.34, 1.02), (e * 1.35, -2.75, z + 0.52), "tomb_gold", 0.03)
        obelisk(s, (e * 2.9, 3.4, 0), 1.45, 9.4, ("sun", "ankh"))
    k.lathe([(1.35, 0), (1.62, 0.5), (1.3, 1.5), (0.95, 2.2)], 12, "tomb_gold", at=(0, -0.95, z + 2.5), caps=False)       # broad collar
    k.lathe([(1.66, 0.3), (1.7, 0.55), (1.52, 0.95)], 12, "tomb_turq", at=(0, -0.95, z + 2.5), caps=False)
    king(s, Matrix.Translation((0, -1.1, z + 5.4)), 1.62)
    k.prism([(-0.75, 0), (0.75, 0), (0.6, 2.1), (-0.6, 2.1)], -1.75, -1.35, "tomb_lapis", axis="Y", bevel=0.05, M=Matrix.Translation((0, 0, z)))       # the stone between his paws
    glyph(g, Matrix.Translation((0, -1.78, z + 1.1)), 0.72, "ankh")


def decorb(s):                                              # somebody left the door open
    k, g = s.k, s.part("Glow")
    k.box((3.9, 2.6, 0.3), (0, 0.2, 0.15), "tomb_tan", 0.05)
    for e in (-1, 1):
        k.loft([[V(e * x0 + w * sx, 0.45 + sy * 0.75, zz) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x0, w, zz in ((1.3, 0.42, 0.3), (1.12, 0.4, 3.3))], "tomb_sand", bevel=0.06)
        k.box((0.72, 0.1, 0.3), (e * 1.24, -0.32, 0.72), "tomb_lapis", 0.02)
        k.box((0.72, 0.1, 0.3), (e * 1.18, -0.32, 2.75), "tomb_lapis", 0.02)
    k.box((3.05, 1.55, 0.55), (0, 0.45, 3.5), "tomb_sand", 0.05)
    cornice(k, (0, 0.45, 3.72), 2.95, 1.45, 0.8)
    k.box((1.9, 0.2, 3.0), (0, 1.0, 1.8), "tomb_night", 0.0)
    g.box((1.1, 0.12, 2.5), (0.1, 0.84, 1.6), "r_glow", 0)
    k.box((0.92, 0.24, 2.85), (-0.5, 0.1, 1.72), "tomb_gold", 0.05)
    k.box((0.92, 0.24, 2.85), (0, 0, 1.72), "tomb_gold", 0.05, M=Matrix.Translation((0.95, 0.1, 0)) @ Matrix.Rotation(-0.95, 4, "Z") @ Matrix.Translation((-0.46, 0, 0)))
    glyph(k, Matrix.Translation((-0.5, -0.04, 1.85)), 0.4, "eye", "tomb_lapis")
    k.lathe([(0.52, 0), (0.52, 0.12), (0, 0.2)], 14, "tomb_turq", M=Matrix.Translation((0, -0.42, 4.02)) @ X90)
    jar(s, (-1.35, -0.75, 0.3), 0.66)
    jar(s, (1.45, -0.7, 0.3), 0.58, "tomb_turq")


# ---------------------------------------------------------------------------------------------------------------------
# On the bridges
# ---------------------------------------------------------------------------------------------------------------------
def top(s):
    k = s.k
    k.box((1.35, 1.35, 0.3), (0, 0, 0.15), "tomb_lapis", 0.05)
    k.box((1.2, 1.2, 0.12), (0, 0, 0.34), "tomb_gold", 0.02)
    cobra(s, Matrix.Translation((0, 0, 0.3)), 0.76, True)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    if i % 2:
        k.lathe([(0.07, -0.16), (0.07, 0.02)], 6, "tomb_gold", at=(x, 0, z))
        ankh(k, Matrix.Translation((x, 0, z - 0.62)) @ Matrix.Rotation(math.pi / 4 * (1 if i % 4 == 1 else -1), 4, "Z"), 0.52, "tomb_gold", 0.13)
    else:                                                   # a lotus bud with a light in it
        k.lathe([(0.05, 0.02), (0.1, -0.12), (0.3, -0.34), (0.33, -0.52), (0.22, -0.5)], 8, "tomb_lapis", at=(x, 0, z), caps=False)
        g.lathe([(0.2, -0.38), (0.26, -0.62), (0.12, -0.9), (0, -1.0)], 8, "r_glow", at=(x, 0, z))


def emblem(s, M):
    scarab(s.k, M @ Matrix.Translation((0, -0.05, -0.12)), 0.86)
    s.part("Glow").lathe([(0.3, 0), (0.3, 0.16), (0, 0.22)], 14, "r_glow", M=M @ Matrix.Translation((0, 0, 0.92)) @ X90)
    s.k.lathe([(0.3, 0), (0.4, 0), (0.4, 0.14), (0.3, 0.14)], 14, "tomb_gold", M=M @ Matrix.Translation((0, 0, 0.92)) @ X90, closed=True)
