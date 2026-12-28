"""Tier 25: Luna Mothwing and the Moonmoth Grove. Smooth caps that glow from below, lantern flowers, cocoons and a moon
for an arch. `plate`, `flat_path`, `crescent` and `leafy` are used by flytrap.py and chime.py too."""
import math

import numpy as np
from mathutils import Matrix, Vector

from race_chickens import (Part, RaceChicken, SIDES, bc, chain_w, cone as ccone, const_w, dress, mix, path, rgb, sd_ellipsoid, sd_sphere, smin, smoothstep)
from race_courses import TAU, V, along, puddle, ring, sign, smooth, sol, spike, torus, vine
from race_courses2 import X90, Y90, ball

PAINTS = {
    "moth_night": sol((52, 58, 122), (98, 112, 190), 0.6), "moth_lilac": sol((138, 112, 208), (198, 176, 248), 0.6), "moth_teal": sol((38, 124, 142), (94, 194, 194), 0.6),
    "moth_rim": sol((196, 184, 240), (240, 234, 255), 0.5), "moth_stem": sol((176, 184, 222), (232, 236, 255), 0.6), "moth_wing": sol((142, 224, 190), (212, 255, 226), 0.5),
    "moth_silk": sol((206, 206, 232), (255, 253, 250), 0.7), "moth_silk2": sol((168, 170, 216), (214, 214, 244), 0.7), "moth_moon": sol((240, 216, 138), (255, 248, 206), 0.5),
    "moth_leaf": sol((34, 96, 104), (78, 166, 148), 1.0), "moth_leaf2": sol((52, 78, 128), (98, 134, 186), 1.0), "moth_bark": sol((66, 58, 104), (112, 102, 158), 1.2),
    "moth_pool": sol((30, 52, 118), (70, 108, 184), 0.5), "moth_plum": sol((96, 62, 140), (150, 108, 194), 0.6),
}
THEME = dict(rooster="Luna Mothwing", chicken="Luna", size=2.1, boost="MOONBEAM!", hits=dict(bale="FLUMP!", hurdle="TWANG!", mud="SPLISH!", roller="BOMF!"),
             sign="MOONMOTH GROVE", signColor=(226, 255, 240), track=("Ground", ((78, 76, 122), (71, 69, 113))), infield=("Grass", (46, 86, 100)), glow=(130, 255, 208), tint=(150, 130, 216))
FACE = (1.0, 0.16, -0.02)


# ---------------------------------------------------------------------------------------------------------------------
# Shapes for a bird
# ---------------------------------------------------------------------------------------------------------------------
def curve(pts, per=5):
    """A closed smooth outline through pts."""
    pts, out = [np.asarray(p, float) for p in pts], []
    n = len(pts)
    for i in range(n):
        a, b, c, d = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for j in range(per):
            t = j / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def frame(u, v):
    u = np.asarray(u, float) / np.linalg.norm(u)
    v = np.asarray(v, float) - u * (np.asarray(v, float) @ u)
    v /= np.linalg.norm(v)
    return u, v, np.cross(u, v)


def local(P, at, u, v, bend=0.0):
    """How far along u, along v, and off the (curling) sheet."""
    u, v, n = frame(u, v)
    q = P - np.asarray(at, float)
    a, b = q @ u, q @ v
    return a, b, q @ n - bend * (a * a + 0.5 * b * b)


def plate(outline, at, u, v, half, bend=0.0, round_=0.012):
    """A sheet cut to a 2D outline, given in (along u, along v)."""
    pts = np.asarray(outline, float)
    mid = pts.mean(0)
    far = np.linalg.norm(pts - mid, axis=1).max() * 1.25 + half
    uu, vv, _ = frame(u, v)
    c3 = np.asarray(at, float) + uu * mid[0] + vv * mid[1]

    def f(P):
        d = np.linalg.norm(P - c3, axis=1) - far
        near = d < 0.12
        a, b, c = local(P[near], at, u, v, bend)
        best, inside = np.full(len(a), 9.0), np.zeros(len(a), bool)
        for (x0, y0), (x1, y1) in zip(pts, np.roll(pts, -1, 0)):
            ex, ey = x1 - x0, y1 - y0
            t = np.clip(((a - x0) * ex + (b - y0) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
            best = np.minimum(best, np.hypot(a - x0 - t * ex, b - y0 - t * ey))
            if y0 != y1:
                inside ^= ((y0 > b) != (y1 > b)) & (a < ex * (b - y0) / ey + x0)
        d[near] = bc.smax(np.where(inside, -best, best), np.abs(c) - half, round_)
        return d
    return f


def flat_path(pts, radii, wide, k=2.4):
    """A ribbon: a tube k times as broad along `wide` as it is thick."""
    w = np.asarray(wide, float) / np.linalg.norm(wide)
    squash = np.eye(3) - (1 - 1 / k) * np.outer(w, w)
    c = np.asarray(pts[0], float)
    g = path([tuple((np.asarray(p, float) - c) @ squash) for p in pts], radii)
    return lambda P: g((P - c) @ squash)


GROW = 1.14
FORE = GROW * curve([(0, -0.02), (0.22, -0.16), (0.5, -0.25), (0.78, -0.27), (0.98, -0.2), (0.96, -0.06), (0.8, 0.06), (0.62, 0.2), (0.34, 0.24), (0.08, 0.14)])
HIND = GROW * curve([(0, 0.06), (0.24, 0.12), (0.46, 0.22), (0.58, 0.36), (0.55, 0.52), (0.4, 0.64), (0.22, 0.6), (0.06, 0.36)])


def frond(at, u, v):
    """A feather of a few round-ended leaflets on one rib, as `local` sees it."""
    u, v, n = frame(u, v)
    at = np.asarray(at, float)
    leaflets = [(0.05, 0.13, 38), (0.16, 0.17, 42), (0.28, 0.145, 46), (0.38, 0.1, 48)]

    def f(P):
        d = bc.sd_roundcone(P, tuple(at), tuple(at + u * 0.46), 0.028, 0.03)
        for a, L, deg in leaflets:
            for e in (-1, 1):
                t = math.radians(deg)
                x, y = u * math.cos(t) + v * e * math.sin(t), v * math.cos(t) - u * e * math.sin(t)
                x = x + n * 0.18
                x, y, z = frame(x, y)
                d = smin(d, sd_ellipsoid(P, at + u * a + x * L * 0.5, (L * 0.62, 0.05, 0.023), np.stack([x, y, z], 1)), 0.012)
        return d
    return f


class Bird(RaceChicken):
    """Luna: she follows any light, and tonight the light is the finish line."""
    VARIANTS = ["Luna"]
    TARGET_TRIS = 6000
    TRIS = (2000, 8000)
    LO, HI = (-0.78, -1.3, -0.03), (0.78, 0.85, 2.5)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(255, 206, 92)
    EYE = (0.034, 0.034, 0.037)
    PAL = dict(base=rgb(172, 148, 226), light=rgb(216, 200, 252), deep=rgb(118, 96, 184), neck=rgb(226, 214, 255), edge=rgb(126, 100, 200),
        tail=rgb(170, 236, 206), leg=rgb(112, 84, 160), beak=rgb(255, 196, 120), comb=rgb(170, 236, 206))
    AT, U, W = (0.07, 0.02, 1.17), (0.52, -0.2, 0.83), (0.42, -0.84, -0.34)
    FEEL = tuple(map(np.array, ((0.095, 0.49, 1.84), (0.55, -0.3, 0.66), (0.72, 0.35, -0.5))))

    def sheet(self, sx):
        return tuple(np.array(q) * (sx, 1, 1) for q in (self.AT, self.U, self.W))

    def extras(self):
        out = []
        for s, sx in SIDES.items():
            at, u, v = self.sheet(sx)
            back = const_w(Spine=0.55, Chest=0.25, **{f"Wing{s}_Upper": 0.2})
            out.append(Part("hind" + s, plate(HIND, at - (sx * 0.0, 0.03, 0.02), u, v, 0.02, 0.25 * sx), 0.02, back, "hind", tau=0.008))
            out.append(Part("fore" + s, plate(FORE, at + (sx * 0.0, 0.035, 0.03), u, v, 0.022, 0.12 * sx), 0.02, back, "fore", tau=0.008))
            out.append(Part("shoulder" + s, ccone((sx * 0.09, 0.03, 1.13), (sx * 0.2, 0.0, 1.32), 0.09, 0.05), 0.05, const_w(Spine=0.7, Chest=0.3), "fluff", tau=0.012))
            w = const_w(Head=1)                             # an antenna: a stalk with one broad feather
            root = self.FEEL[0] * np.array((sx, 1, 1))
            out.append(Part("stalk", path([(sx * 0.05, 0.42, 1.67), (sx * 0.075, 0.46, 1.76), tuple(root)], [0.036, 0.03, 0.026]), 0.012, w, "stalk", tau=0.006))
            out.append(Part("feather", frond(root, self.FEEL[1] * np.array((sx, 1, 1)), self.FEEL[2] * np.array((sx, 1, 1))), 0.006, w, "feather", tau=0.006))
            tail = [(sx * 0.08, -0.44, 1.12), (sx * 0.15, -0.68, 1.36), (sx * 0.24, -0.95, 1.36), (sx * 0.32, -1.13, 1.1), (sx * 0.35, -1.12, 0.84), (sx * 0.43, -1.2, 0.6)]
            pts, rads = smooth(tail, [0.05, 0.034, 0.032, 0.04, 0.062, 0.016], 4)
            out.append(Part("streamer" + s, flat_path([tuple(q) for q in pts], rads, (sx * 0.75, 0.25, 0.6)), 0.03, chain_w(tail[:4] + [tail[-1]], ["Tail1", "Tail1", "Tail2", "Tail2"], blend=0.4, start="Hips"), "streamer", tau=0.01))

        def ruff(P):                                        # soft tufts, longest at the breast
            d = np.full(len(P), 9.0)
            for i in range(9):
                a = TAU * i / 9
                c, f = np.array((math.sin(a) * 0.12, 0.23 + math.cos(a) * 0.12, 1.24 - math.cos(a) * 0.05)), 0.5 + 0.5 * math.cos(a)
                tip = c + (math.sin(a) * 0.13, math.cos(a) * (0.12 + 0.03 * f), -0.12 - 0.1 * f)
                d = smin(d, bc.sd_roundcone(P, tuple(c), tuple(tip), 0.105, 0.03), 0.025)
            return d
        out.append(Part("ruff", ruff, 0.015, const_w(Neck=0.6, Chest=0.4), "fluff", tau=0.012))
        out.append(Part("rump", lambda P: smin(sd_ellipsoid(P, (0, -0.43, 1.12), (0.17, 0.19, 0.15)), smin(sd_sphere(P, (0.1, -0.53, 1.2), 0.1), sd_sphere(P, (-0.1, -0.53, 1.2), 0.1), 0.04), 0.05),
            0.04, const_w(Hips=0.5, Tail1=0.5), "fluff", tau=0.015))
        for s, sx in SIDES.items():
            out.append(Part("cuff" + s, (lambda sx: lambda P: sd_ellipsoid(P, (sx * 0.165, -0.04, 0.56), (0.095, 0.11, 0.09)))(sx), 0.03, const_w(**{f"Leg{s}_Lower": 0.85, "Hips": 0.15}), "fluff", tau=0.012))
        out.append(Part("tuft", lambda P: smin(ccone((0, 0.47, 1.69), (0, 0.43, 1.83), 0.06, 0.02)(P), smin(ccone((0.04, 0.42, 1.69), (0.075, 0.35, 1.79), 0.05, 0.018)(P), ccone((-0.04, 0.42, 1.69), (-0.075, 0.35, 1.79), 0.05, 0.018)(P), 0.02), 0.02),
            0.02, const_w(Head=1), "fluff", tau=0.012))
        return out

    def shade(self, col, region, P, N, fp):
        mint, pale, lilac, plum = rgb(134, 226, 190), rgb(214, 255, 226), rgb(176, 142, 240), rgb(118, 78, 178)
        for sx in (-1, 1):
            a, b, _ = local(P, *(q * np.array((sx, 1, 1)) for q in self.FEEL))
            c = mix(mix(mint, pale, smoothstep(0.1, 0.45, a)), plum, smoothstep(0.032, 0.022, np.abs(b)) * (a < 0.42))
            col = np.where(((region == "feather") & (P[:, 0] * sx > 0))[:, None], c, col)
            at, u, v = self.sheet(sx)
            a, b, _ = local(P, at + (0, 0.035, 0.03), u, v)
            a, b = a / GROW, b / GROW
            side = P[:, 0] * sx > 0
            fore = (region == "fore") & side
            c = mix(mix(lilac, mint, smoothstep(0.05, 0.36, a)), pale, smoothstep(0.45, 0.95, a))
            lead = np.interp(a, (0, 0.22, 0.5, 0.78, 0.98), (-0.02, -0.16, -0.25, -0.27, -0.2))
            c = mix(c, plum, smoothstep(0.055, 0.04, b - lead) * (a < 1.0))
            q, r = np.hypot(a - 0.56, b + 0.02), np.hypot(a - 0.6, b + 0.055)      # one crescent moon
            c = mix(c, rgb(255, 240, 176), smoothstep(0.118, 0.106, q) * smoothstep(0.086, 0.098, r))
            col = np.where(fore[:, None], c, col)
            hind = (region == "hind") & side
            col = np.where(hind[:, None], mix(mix(lilac, mint, smoothstep(0.1, 0.42, np.hypot(a, b))), lilac, 0.85 * smoothstep(0.52, 0.72, np.hypot(a, b))), col)
        z, y = P[:, 2], P[:, 1]
        col = np.where((region == "streamer")[:, None], mix(mix(mint, pale, smoothstep(-0.6, -0.95, y)), lilac, smoothstep(0.98, 0.72, z) * (y < -0.8)), col)
        return dress(col, region, N, {"fluff": (rgb(214, 208, 240), rgb(255, 255, 255)), "stalk": (plum, lilac)})


# ---------------------------------------------------------------------------------------------------------------------
# Shapes for a course
# ---------------------------------------------------------------------------------------------------------------------
def crescent(k, M, r, key, t=0.2, width=0.5, opening=0.0, n=16):
    """A crescent moon in M's XZ plane, its horns pointing along `opening` (0 is +X). width: of its fat middle, over r."""
    d = 0.62
    ri = 1 + d - width * 1.0
    th = math.acos(max(-1, min(1, (1 + d * d - ri * ri) / (2 * d))))
    ph = math.atan2(math.sin(th), math.cos(th) - d)
    R = M @ Matrix.Rotation(-opening, 4, "Y")
    rows = []
    for i in range(n + 1):
        f = i / n
        a, b = th + (TAU - 2 * th) * f, ph + (TAU - 2 * ph) * f
        o, q = V(math.cos(a), 0, math.sin(a)) * r, V(d + math.cos(b) * ri, 0, math.sin(b) * ri) * r
        if i in (0, n):
            q = o + (q - o) * 0.5 + V(0.01, 0, 0)
        w = max(0.06, math.sin(math.pi * f) ** 0.7) * t
        rows.append([R @ (o.lerp(q, g) + V(0, y * w, 0)) for g, y in ((0, 0), (0.22, -0.85), (0.75, -0.8), (1, 0), (0.75, 0.8), (0.22, 0.85))])
    k.loft(rows, key)


def leafy(k, at, d, L, w, key, curl=0.35, rib=None, n=5):
    """A broad thick leaf from `at`, leaving along d and bending down."""
    at, d = V(*at), Vector(d).normalized()
    side = d.cross(V(0, 0, 1))
    side = V(1, 0, 0) if side.length < 0.05 else side.normalized()
    up = side.cross(d).normalized()
    rows, mids = [], []
    for i in range(n + 1):
        t = i / n
        p = at + d * L * t - up * 0 + V(0, 0, -curl * L * t * t)
        h = w * max(0.05, math.sin(math.pi * min(1, 0.14 + 0.86 * t)) ** 0.8)
        th = 0.05 * w + 0.03
        rows.append([p + side * h + up * h * 0.22, p + up * (th if 0 < i < n else 0.02), p - side * h + up * h * 0.22, p - up * th])
        mids.append(p + up * th)
    k.loft(rows, key)
    if rib:
        k.tube(mids[:-1], [w * 0.09] * (n - 1) + [w * 0.03], rib, 5)


def cap(s, at, h, r, key="moth_night", rim="moth_rim", lean=(0, 0), bell=0.75, sides=20, stem="moth_stem"):
    """A toadstool with a plain smooth cap, a pale hem, and light under it."""
    k, (x, y, z) = s.k, at
    top = V(x + lean[0], y + lean[1], z + h)
    vine(k, [(x, y, z), (x + lean[0] * 0.15, y + lean[1] * 0.15, z + h * 0.45), top + V(0, 0, r * bell * 0.3)], [r * 0.32, r * 0.19, r * 0.17], stem, 9 if sides > 17 else 7, 3)
    if sides > 17:                                          # a skirt under the big ones
        k.lathe([(r * 0.17, r * 0.06), (r * 0.42, -r * 0.16), (r * 0.17, -r * 0.08)], 12, stem, at=top - V(0, 0, r * 0.16), caps=False)
    M = Matrix.Translation(top) @ Matrix.Rotation(lean[0] / h * 0.6, 4, "Y") @ Matrix.Rotation(-lean[1] / h * 0.6, 4, "X")
    b = r * bell
    k.lathe([(r * 0.98, b * 0.1), (r * 0.88, b * 0.42), (r * 0.64, b * 0.75), (r * 0.3, b * 0.97), (0, b * 1.04)], sides, key, M=M, caps=False)
    k.lathe([(r * 0.9, -b * 0.06), (r * 1.04, -b * 0.03), (r * 0.96, b * 0.14)], sides, rim, M=M, caps=False)
    s.part("Glow").lathe([(r * 0.93, -b * 0.03), (0, b * 0.2)], sides, "r_glow", M=M)
    return M


def lantern_flower(s, at, q, key="moth_lilac", M=None):
    """Hanging from `at`: a cap of leaves, a flared bell, and its lamp."""
    k = s.k
    M = Matrix.Translation(at) @ (M or Matrix.Identity(4)) @ Matrix.Diagonal((q, q, q, 1))
    k.lathe([(0.05, 0.02), (0.2, -0.1), (0.3, -0.3), (0.22, -0.3)], 8, "moth_leaf", M=M, caps=False)
    n, rows = 10, []
    for r, z, f in ((0.14, -0.14, 0), (0.33, -0.34, 0.02), (0.42, -0.72, 0.05), (0.7, -1.05, 0.3)):
        rows.append([M @ V(math.cos(TAU * i / n) * r * (1 + f * math.cos(TAU * i / 2)), math.sin(TAU * i / n) * r * (1 + f * math.cos(TAU * i / 2)), z) for i in range(n)])
    rows += [[M @ V(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, z) for i in range(n)] for r, z in ((0.36, -0.72),)]
    k.loft(rows, key)
    ball(s.part("Glow"), (0, 0, -0.94), 0.27, "r_glow", 8, 5, 1.2, M)


FW = [(0.1, 0.0), (0.2, 0.3), (0.62, 0.74), (1.1, 0.96), (1.5, 0.95), (1.52, 0.7), (1.28, 0.34), (0.95, 0.02), (0.5, -0.14), (0.1, -0.16)]
HW = [(0.08, 0.02), (0.55, -0.02), (0.92, -0.14), (1.04, -0.42), (0.9, -0.72), (0.78, -1.02), (0.86, -1.42), (0.7, -1.6), (0.56, -1.36), (0.52, -0.96), (0.3, -0.62), (0.08, -0.4)]


def moth(s, M, q, fold=0.35, wing="moth_wing", hind="moth_lilac", body="moth_silk", mark=True):
    """A moon moth, 3 q wide, in M's XZ plane with its back to -Y."""
    k = s.k
    for e in (-1, 1):
        W = M @ Matrix.Rotation(-e * fold, 4, "Z")
        t = 0.045 * q + 0.02
        k.prism([(e * x * q, z * q) for x, z in HW], t * 0.2, t * 1.8, hind, axis="Y", M=W)
        k.prism([(e * x * q, z * q) for x, z in FW], -t * 1.2, t * 0.6, wing, axis="Y", M=W)
        k.tube([W @ V(e * x * q, -t * 0.5, z * q) for x, z in FW[1:6]], [0.045 * q, 0.07 * q, 0.07 * q, 0.06 * q, 0.03 * q], "moth_plum", 5)
        if mark:
            crescent(k, W @ Matrix.Translation((e * 0.92 * q, -t * 1.3, 0.45 * q)), 0.22 * q, "moth_moon", 0.05 * q, 0.55, math.pi / 2 - e * 0.5, 7)
        k.loft([[M @ (V(e * x, -0.12 + y, z) * q) for x, y, z in row] for row in (((0.05, 0, 0.36), (0.1, -0.04, 0.34), (0.07, 0.04, 0.32)), ((0.2, 0, 0.72), (0.34, -0.04, 0.6), (0.26, 0.04, 0.64)), ((0.42, 0, 0.92), (0.44, -0.02, 0.9), (0.43, 0.02, 0.9)))], "moth_rim")
    ball(k, (0, -0.1, 0.0), 0.2, body, 10, 7, 1.35, M @ Matrix.Diagonal((q, q, q, 1)))
    ball(k, (0, -0.1, -0.42), 0.155, "moth_rim", 9, 7, 2.1, M @ Matrix.Diagonal((q, q, q, 1)))
    ball(k, (0, -0.12, 0.3), 0.15, body, 9, 6, 1.0, M @ Matrix.Diagonal((q, q, q, 1)))


def cocoon(s, at, h, r, M=None, slit=True, sides=12, turns=3):
    """A spindle of silk hanging from `at`, wound about with one broad band, the light of whoever is in there showing."""
    k = s.k
    M = Matrix.Translation(at) @ (M or Matrix.Identity(4))
    prof = [(0.07, 0), (0.24, -0.09), (0.66, -0.26), (0.97, -0.48), (0.93, -0.64), (0.6, -0.84), (0.22, -0.96), (0.0, -1.0)]
    k.lathe([(q * r, z * h) for q, z in prof], sides, "moth_silk2", M=M, caps=False)
    size = lambda z: np.interp(-z, [-p[1] for p in prof], [p[0] for p in prof]) * r
    n = int(turns * 9)
    rows = []
    for i in range(n + 1):
        t = i / n
        a, z = -2.3 + t * turns * TAU, -0.07 - 0.87 * t
        d, w = V(math.cos(a), math.sin(a), 0), 0.075 * math.sin(math.pi * min(1, 0.12 + 0.86 * t)) ** 0.5
        rows.append([M @ (d * (size(max(-1, z + u)) + f * r) + V(0, 0, (z + u) * h)) for u, f in ((w, 0.045), (w * 0.4, 0.12), (-w * 0.4, 0.12), (-w, 0.045), (0, -0.1))])
    k.loft(rows, "moth_silk")
    if slit:
        s.part("Glow").loft([[M @ V(x * r + 0.12 * r, -y * r, z * h) for x, y in ((-w, q), (0, q + 0.12), (w, q), (0, 0.5))] for z, w, q in ((-0.3, 0.03, 0.72), (-0.42, 0.2, 0.93), (-0.56, 0.2, 0.97), (-0.7, 0.03, 0.84))], "r_glow")


def tufts(k, at, r, n, seed=0, L=1.0):
    for i in range(n):
        a = TAU * i / n + seed
        leafy(k, (at[0] + math.cos(a) * r * 0.5, at[1] + math.sin(a) * r * 0.5, at[2] + 0.02), (math.cos(a), math.sin(a), 0.9 + 0.3 * (i % 2)), L * (1 + 0.25 * (i % 2)), L * 0.24, "moth_leaf" if i % 2 else "moth_leaf2", 0.5, n=4)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a rope of silk slung between two toadstools
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        cap(s, (e * 2.05, 0, 0), 1.55, 0.62, "moth_night" if e < 0 else "moth_lilac", bell=0.8, sides=14)
        tufts(k, (e * 2.05, 0, 0), 0.5, 3, 0.5, 0.55)
    vine(k, [(-1.95, 0, 1.3), (-0.9, 0, 1.17), (0.9, 0, 1.17), (1.95, 0, 1.3)], [0.2, 0.27, 0.27, 0.2], "moth_silk", 10)
    for x in (-1.0, 1.0):
        k.lathe([(0.24, -0.2), (0.33, -0.12), (0.33, 0.12), (0.24, 0.2)], 12, "moth_plum", M=Matrix.Translation((x, 0, 1.17)) @ Y90)
    vine(k, [(-1.95, 0, 0.72), (0, 0, 0.55), (1.95, 0, 0.72)], [0.12, 0.13, 0.12], "moth_silk2", 7)
    g.lathe([(0.29, -0.13), (0.34, 0), (0.29, 0.13)], 12, "r_glow", M=Matrix.Translation((0, 0, 1.16)) @ Y90)


def bale(s):                                                # someone very large is asleep in there
    k = s.k
    for i in range(5):
        a = TAU * i / 5 + 0.3
        leafy(k, (math.cos(a) * 0.5, math.sin(a) * 0.4, 0.1), (math.cos(a) * 1.0, math.sin(a) * 0.75, 1.0), 2.5, 0.72, "moth_leaf" if i % 2 else "moth_leaf2", 0.22, "moth_teal")
    cocoon(s, (0, 0, 4.5), 4.4, 1.32, sides=16)
    vine(k, [(0, 0, 4.35), (0.05, 0, 4.55), (0.35, 0, 4.58)], [0.2, 0.13, 0.05], "moth_silk2", 6, 3)
    cap(s, (-1.5, -0.55, 0), 1.35, 0.68, "moth_lilac", lean=(-0.1, 0), sides=14)
    cap(s, (1.55, -0.7, 0), 0.95, 0.6, "moth_night", lean=(0.08, 0), sides=14)


def mud(s):                                                 # the moon has fallen in
    puddle(s, "moth_pool", "moth_leaf", seed=4, wob=0.05)
    k = s.k
    crescent(s.part("Glow"), Matrix.Translation((0.05, 0.1, 0.13)) @ Matrix.Rotation(-math.pi / 2, 4, "X"), 0.95, "r_glow", 0.05, 0.52, 0.6, 16)
    for x, y, r, key in ((-1.1, -1.35, 0.55, "moth_teal"), (1.05, 1.5, 0.62, "moth_teal")):    # lily pads
        k.lathe([(r * 0.96, 0), (r * 1.06, 0.1), (r * 0.9, 0.07), (0, 0.04)], 14, key, at=(x, y, 0.12))
    ball(k, (1.05, 1.5, 0.28), 0.2, "moth_rim", 9, 6, 1.1)
    for i in range(5):
        a = TAU * i / 5
        leafy(k, (1.05 + math.cos(a) * 0.1, 1.5 + math.sin(a) * 0.1, 0.18), (math.cos(a), math.sin(a), 0.7), 0.42, 0.13, "moth_lilac", 0.1, n=3)
    for a, h in ((2.4, 0.42), (5.4, 0.36)):
        cap(s, (math.cos(a) * 2.02, math.sin(a) * 2.6, 0.1), h * 0.6, 0.3, "moth_lilac", sides=10)


def boost(s):                                               # a slice of moon with its light in its lap
    k = s.k
    crescent(k, Matrix.Translation((0.12, 0, 1.35)), 1.15, "moth_moon", 0.3, 0.66, 0.2, 20)
    ball(s.part("Glow"), (0.32, 0, 1.42), 0.28, "r_glow", 12, 8)
    torus(k, Matrix.Translation((0.32, 0, 1.42)) @ X90 @ Matrix.Rotation(0.5, 4, "Y"), 0.38, 0.05, "moth_lilac", 18, 6)


def roller(s):                                              # a ball of moon silk
    k, g = s.k, s.part("Glow")
    C = Matrix.Translation((0, 0, 1.9))
    ball(k, (0, 0, 1.9), 1.74, "moth_silk2", 20, 12)
    for i, (a, b) in enumerate(((0, 0.0), (1.05, 0.55), (2.1, 0.55), (0.5, 1.25), (1.7, 1.2))):    # wound in broad turns
        R = C @ Matrix.Rotation(a, 4, "Y") @ Matrix.Rotation(b, 4, "X") @ X90
        q = 1.0 + 0.004 * i
        k.lathe([(1.7 * q, -0.32), (1.85 * q, -0.24), (1.88 * q, 0), (1.85 * q, 0.24), (1.7 * q, 0.32)], 24, ("moth_plum", "moth_silk", "moth_lilac", "moth_silk", "moth_rim")[i], M=R, caps=False)
    torus(g, C @ X90, 1.86, 0.07, "r_glow", 26, 5)


def rail(s):                                                # the moon, night after night
    k, g = s.k, s.part("Glow")
    vine(k, [(-4.0, 0, 0), (-4.06, 0, 1.0), (-3.95, 0, 2.0), (-4.0, 0, 2.7)], [0.36, 0.22, 0.19, 0.17], "moth_bark", 8)
    k.lathe([(0.6, 0.02), (0.56, 0.2), (0.36, 0.44), (0, 0.55)], 12, "moth_night", at=(-4.0, 0, 2.6), caps=False)
    k.lathe([(0.54, -0.04), (0.64, -0.03), (0.6, 0.08)], 12, "moth_rim", at=(-4.0, 0, 2.6), caps=False)
    g.lathe([(0.1, 0.06), (0.57, -0.02)], 12, "r_glow", at=(-4.0, 0, 2.6), caps=False)
    for z, w, r in ((0.55, 0.12, 0.15), (2.2, 0.14, 0.17)):
        vine(k, [(-4.0, 0, z), (-2.0, 0, z + w), (0, 0, z - w * 0.5), (2.0, 0, z + w), (4.0, 0, z)], [r * 1.2, r, r, r, r * 1.2], "moth_bark", 7, 3)
    for x, o in ((-2.55, 0.0), (2.55, math.pi)):
        crescent(k, Matrix.Translation((x, -0.02, 1.4)), 0.66, "moth_moon", 0.13, 0.5, o, 10)
    g.lathe([(0.56, -0.05), (0.62, 0), (0.56, 0.05)], 18, "r_glow", M=Matrix.Translation((0, 0, 1.38)) @ X90)
    k.lathe([(0.6, -0.09), (0.74, -0.09), (0.74, 0.09), (0.6, 0.09)], 18, "moth_moon", M=Matrix.Translation((0, 0, 1.38)) @ X90, closed=True)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        cap(s, (e * 11.4, 0, 0), 11.6, 3.0, "moth_night", lean=(-e * 0.4, 0), bell=0.72, sides=22)
        cap(s, (e * 13.4, -1.0, 0), 5.4, 1.6, "moth_lilac", lean=(e * 0.3, 0), sides=16)
        cap(s, (e * 10.3, -1.7, 0), 2.3, 0.95, "moth_teal", lean=(-e * 0.05, -0.1), sides=14)
        tufts(k, (e * 11.6, -0.4, 0), 2.0, 4, 0.4 * e, 1.7)
        for x, L in ((8.6, 0.6),):              # lantern flowers from the hem
            vine(k, [(e * x, -0.6, 12.0), (e * (x + 0.1), -0.8, 11.9 - L * 0.6), (e * x, -0.8, 11.6 - L)], [0.1, 0.08, 0.07], "moth_leaf", 5, 3)
            lantern_flower(s, (e * x, -0.8, 11.65 - L), 1.05)
    rows = []                                               # the moon, lying on the two of them
    n = 22
    for i in range(n + 1):
        t = -1 + 2 * i / n
        x = t * 10.2
        lo, hi = 12.55 + 1.05 * (1 - t * t), 12.75 + 3.0 * (1 - t * t) ** 0.85
        w = 0.16 + 0.75 * (1 - t * t) ** 0.6
        rows.append([V(x, y * w, lo + (hi - lo) * f) for y, f in ((0, 0), (-0.8, 0.22), (-0.85, 0.72), (0, 1), (0.85, 0.72), (0.8, 0.22))])
    k.loft(rows, "moth_moon")
    g.tube([(t * 9.6, -0.2, 12.42 + 1.05 * (1 - t * t)) for t in [-1 + i / 10 for i in range(21)]], 0.12, "r_glow", 6)
    moth(s, Matrix.Translation((0, -1.0, 15.85)), 2.0, 0.2)
    for e in (-1, 1):
        k.tube([(e * 4.6, -0.5, 12.3), (e * 4.6, -0.3, 13.6)], 0.11, "moth_plum", 6)
    sign(s, 11.0, key="moth_night", frame="moth_plum", y=-0.8)


def decora(s):
    k = s.k
    cap(s, (0.4, 0.4, 0), 8.0, 3.4, "moth_lilac", lean=(0.35, 0), bell=0.72, sides=26)
    cap(s, (-2.3, -0.5, 0), 4.6, 1.35, "moth_teal", lean=(-0.35, 0), bell=0.95, sides=18)
    cap(s, (2.3, -1.2, 0), 2.6, 1.1, "moth_night", lean=(0.2, 0), sides=18)
    k.tube([(2.9, -0.9, 8.1), (2.9, -0.9, 7.0)], 0.07, "moth_silk", 5)
    cocoon(s, (2.9, -0.9, 7.1), 2.5, 0.62, turns=2)
    moth(s, Matrix.Translation((-0.2, -0.85, 5.6)) @ Matrix.Rotation(0.25, 4, "Y"), 1.15, 0.25)
    tufts(k, (0.2, -0.4, 0), 1.9, 7, 0.2, 1.5)


def decorb(s):                                              # lantern flowers
    k = s.k
    for i, (a, h, L, key) in enumerate(((2.7, 4.4, 1.25, "moth_lilac"), (0.25, 3.5, 1.2, "moth_moon"), (4.5, 2.7, 0.9, "moth_rim"))):
        c, d = math.cos(a), math.sin(a)
        vine(k, [(c * 0.12, d * 0.12, 0), (-c * 0.1, -d * 0.1, h * 0.5), (c * L * 0.35, d * L * 0.35, h * 0.95), (c * L * 0.85, d * L * 0.85, h), (c * L * 1.1, d * L * 1.1, h * 0.86)], [0.17, 0.13, 0.11, 0.09, 0.07], "moth_leaf", 6, 3)
        lantern_flower(s, (c * L * 1.1, d * L * 1.1, h * 0.87), 1.05, key)
        leafy(k, (0, 0, h * 0.3), (-c, -d, 0.9), 1.0, 0.26, "moth_leaf2", 0.4)
    tufts(k, (0, 0, 0), 0.5, 4, 0.9, 1.3)
    cap(s, (1.0, -0.95, 0), 0.75, 0.48, "moth_night", sides=14)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((112, 100, 168), (156, 144, 210), 1.0), b=sol((96, 92, 160), (140, 136, 202), 1.0), c=sol((126, 110, 178), (172, 156, 220), 1.0), beam=sol((56, 50, 96), (96, 88, 146), 1.2),
                 trim=sol((52, 142, 140), (114, 208, 190), 0.7), stone=("stone", dict(c0=(70, 78, 128), c1=(116, 128, 180), mortar=(42, 96, 104), scale=0.65)), block=sol((104, 108, 164), (156, 162, 212), 0.8),
                 rock=sol((44, 100, 108), (88, 164, 152), 1.0))
LINE_ROPE, SWING = "moth_silk", ("rope", "moth_silk")


def top(s):                                                 # a moon in a cup, and its lamp
    k = s.k
    k.lathe([(0.78, 0), (0.82, 0.16), (0.5, 0.34), (0.26, 0.6), (0.24, 0.8), (0.42, 0.98), (0.3, 1.1)], 12, "moth_plum")
    crescent(k, Matrix.Translation((0, 0, 1.78)), 0.86, "moth_moon", 0.27, 0.62, math.pi / 2, 16)
    ball(s.part("Glow"), (0, 0, 1.86), 0.42, "r_glow", 11, 7)


def hanging(s, x, z, i):
    if i % 2:
        cocoon(s, (x, 0, z), 1.0, 0.27, None, False, 9, 2)
    else:
        lantern_flower(s, (x, 0, z), 0.72, "moth_lilac")


def emblem(s, M):
    F = M @ Matrix.Translation((0, -0.12, 0.12))
    moth(s, F, 0.76, 0.12)
