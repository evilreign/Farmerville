"""Tier 21, Geodine's Geode Grotto: a plain brown stone of a hen, until you see the side where she has been cut open.
Giant halved geodes with a few great crystals in them, broad smooth bands of agate, and a pool that has never moved."""
import math

import numpy as np

from race_chickens import Part, RaceChicken, SIDES, bc, const_w, mix, rgb, smoothstep
from race_courses import Matrix, TAU, V, along, puddle, ring, rocks, sign, sol, torus
from race_courses2 import X90, Y90
from race_w2.drill import plate_wings

T = Matrix.Translation

PAINTS = {
    "geode_stone": sol((112, 92, 82), (164, 142, 126), 0.8), "geode_stone2": sol((88, 72, 70), (134, 114, 106), 0.8),
    "geode_cream": sol((232, 214, 190), (255, 246, 230), 0.5), "geode_blue": sol((58, 136, 158), (112, 190, 202), 0.5),
    "geode_deep": sol((34, 74, 122), (66, 116, 166), 0.5), "geode_dark": sol((58, 26, 98), (94, 50, 146), 0.6),
    "geode_violet": sol((110, 48, 178), (158, 90, 226), 0.6), "geode_tip": sol((180, 124, 240), (232, 200, 255), 0.6),
    "geode_pool": sol((78, 40, 142), (126, 78, 196), 0.4),
}

THEME = dict(rooster="Geodine", chicken="Geodine", size=2.0, boost="CRYSTAL CLEAR!",
             hits=dict(bale="ROCK BOTTOM!", hurdle="CRACKED IT!", mud="POOL PARTY!", roller="ROCKED!"),
             sign="GEODE GROTTO", signColor=(255, 240, 222), track=("Slate", ((142, 124, 120), (132, 115, 112))),
             infield=("Rock", (98, 82, 88)), glow=(196, 104, 255), tint=(222, 190, 255))
FACE = (0.98, 0.16, -0.02)

STONE = (rgb(98, 74, 62), rgb(192, 164, 140))
CREAM, BLUE, DEEP = (rgb(226, 204, 178), rgb(255, 246, 228)), (rgb(52, 128, 152), rgb(116, 198, 208)), (rgb(34, 72, 122), rgb(70, 124, 176))
DARK, VIOLET, PALE = rgb(76, 22, 112), rgb(152, 56, 206), rgb(238, 212, 255)


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Crystal:
    """A six-sided crystal from a to b, r wide across wide_, flat times that the other way, with a six-sided point. It
    knows which of its faces a point lies on, so the paint is as sharp as the cut."""

    def __init__(self, a, b, r, wide_=(1.0, 0, 0), flat=1.0, point=0.4):
        self.a, d = np.array(a, float), np.array(b, float) - np.array(a, float)
        self.L = np.linalg.norm(d)
        self.d = d / self.L
        u = np.array(wide_, float)
        u = u - self.d * (u @ self.d)
        self.u = u / np.linalg.norm(u)
        self.v = np.cross(self.d, self.u)
        self.r, self.flat, self.point = r, flat, point * self.L
        ang = np.pi / 6 + np.arange(6) * np.pi / 3
        self.n = np.stack([np.cos(ang), np.sin(ang)])
        self.off = np.hypot(r * self.n[0], r * flat * self.n[1]) * 0.93

    def planes(self, P):
        q = P - self.a
        h = q @ self.d
        s = np.stack([q @ self.u, q @ self.v], 1) @ self.n
        body = s - self.off * (0.82 + 0.18 * np.clip(h / (self.L - self.point), 0, 1))[:, None]
        k = self.off / self.point
        tip = (s - (self.L - h)[:, None] * k) / np.sqrt(1 + k * k)
        return h, np.concatenate([body, tip], 1)

    def __call__(self, P):
        h, d = self.planes(P)
        return np.maximum(d.max(1) * 0.95, -h)

    def paint(self, P, root=PALE, body=VIOLET, end=DARK):
        """Milky at the root and deepest at the tip, as amethyst grows; every face its own shade, the edges light."""
        h, d = self.planes(P)
        i, two = np.argmax(d, 1), np.sort(d, 1)[:, -2:]
        shade = np.array([0.1, 0.5, 0.0, 0.36, 0.62, 0.2, 0.42, 0.72, 0.24, 0.6, 0.86, 0.36])[i]
        t = np.clip(h / self.L, 0, 1)
        c = mix(mix(root, body, smoothstep(0.02, 0.4, t)), mix(body, end, 0.45), smoothstep(0.55, 0.95, t))
        c = mix(c, rgb(244, 220, 255), 0.62 * shade)
        return mix(c, rgb(255, 246, 255), 0.3 * smoothstep(0.008, 0.002, two[:, 1] - two[:, 0]))


class Bird(RaceChicken):
    """Geodine: grey and patient outside. Inside, everything."""
    VARIANTS = ["Geodine"]
    TARGET_TRIS = 6200
    TRIS = (2000, 8000)
    LO, HI = (-0.78, -1.25, -0.03), (0.78, 0.9, 2.35)
    DROP = ("comb", "wattle", "tail")
    IRIS = rgb(196, 110, 255)
    EYE = (0.032, 0.032, 0.035)
    PAL = dict(base=rgb(140, 120, 108), light=rgb(186, 166, 150), deep=rgb(94, 78, 74), neck=rgb(150, 130, 116), edge=rgb(94, 78, 74),
               tail=rgb(140, 120, 108), leg=rgb(116, 98, 104), beak=rgb(255, 150, 84), comb=rgb(150, 80, 220))
    C = np.array((0, 0.0, 0.93))

    def opening(self, P):
        """Below 0 in the cut on her breast, 0 on its rim, growing outward; 1 is about 0.3."""
        q = P - self.C
        az, el = np.arctan2(q[:, 0], q[:, 1]), np.arctan2(q[:, 2], np.hypot(q[:, 0], q[:, 1]))
        a, b = az / 0.92, (el + 0.1) / 0.58
        t = np.arctan2(b, np.abs(a))
        return np.hypot(a, b) - 1 - 0.05 * np.sin(4 * t + 0.6)

    def body_sdf(self, P):
        e = self.opening(P)
        return self.torso_sdf(P) + 0.075 * smoothstep(0.06, -0.36, e) - 0.028 * np.exp(-((e - 0.12) / 0.13) ** 2) * (P[:, 1] > 0)

    def build_parts(self):
        parts = plate_wings(self, super().build_parts())
        next(p for p in parts if p.name == "torso").sdf = self.body_sdf
        return parts

    def extras(self):
        out, self.gems = [], []

        def gem(c, bones, k=0.0):
            out.append(Part("gem", c, k, bones, "gem", tau=0.006))
            self.gems.append(c)
        for az, el, r, proud in ((0, 5, 0.135, 0.2), (-27, -17, 0.105, 0.13), (27, -17, 0.105, 0.13)):
            a, b = np.radians(az), np.radians(el)
            d = np.array((np.sin(a) * np.cos(b), np.cos(a) * np.cos(b), np.sin(b)))
            t = np.linspace(0.2, 0.7, 200)
            R = t[np.argmax(self.torso_sdf(self.C + d * t[:, None]) > 0)]
            gem(Crystal(self.C + d * (R - 0.16), self.C + d * (R + proud), r, np.cross(d, (0, 0, 1)), 1.0, 0.62), const_w(Chest=0.8, Spine=0.2))
        for y, lean, L, r in ((0.5, 0.1, 0.32, 0.066), (0.4, -0.12, 0.52, 0.086), (0.285, -0.4, 0.36, 0.068)):
            gem(Crystal((0, y, 1.62), (0, y + lean * L, 1.62 + L), r, (1, 0, 0), 0.9, 0.42), const_w(Head=1))
        up, back = np.array((0, -0.52, 0.854)), np.array((0, -0.854, -0.52))
        for i, (a, L, r) in enumerate(((0, 0.98, 0.15), (-29, 0.86, 0.128), (29, 0.86, 0.128), (-58, 0.7, 0.108), (58, 0.7, 0.108))):
            a = np.radians(a)
            d, w = up * np.cos(a) + np.array((1.0, 0, 0)) * np.sin(a), np.array((1.0, 0, 0)) * np.cos(a) - up * np.sin(a)
            p = np.array((0, -0.36, 1.07)) + back * (0.0 if i == 0 else 0.05 if i > 2 else -0.045)
            gem(Crystal(p, p + d * L, r, w, 0.5, 0.42), const_w(Tail1=0.5, Tail2=0.5))
        return out

    def shade(self, col, region, P, N, fp):
        lit = smoothstep(-0.6, 0.8, N[:, 2])
        rng = np.random.default_rng(11)                     # rough stone: large flat faces
        dirs = rng.normal(size=(26, 3))
        dirs[:, 0] = np.abs(dirs[:, 0])
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        tone = rng.uniform(0.1, 0.8, 26)[np.argmax(np.stack([np.abs(N[:, 0]), N[:, 1], N[:, 2]], 1) @ dirs.T, 1)]
        tone = np.where(np.isin(region, ["head", "neck"]), 0.45 + 0.35 * (tone - 0.45), tone)
        rock = mix(STONE[0], STONE[1], 0.6 * tone + 0.4 * lit)
        col = np.where(np.isin(region, ["body", "drum", "neck", "head"])[:, None], rock, col)

        def agate(d, bands, inside):
            """bands: (where it ends, colours) from the outside in; d falls."""
            c = inside
            for end, pair in reversed(bands):
                c = mix(c, mix(pair[0], pair[1], lit), smoothstep(end - 0.004, end + 0.004, d))
            return c
        e = self.opening(P) * 0.3
        cut = agate(e, ((0.016, CREAM), (-0.036, BLUE), (-0.076, CREAM)), mix(DARK, VIOLET, 0.55 * lit))
        col = np.where(((region == "body") & (e < 0.062) & (P[:, 1] > 0))[:, None], cut, col)
        w = -np.hypot(P[:, 1] - 0.26, 0.35 * (P[:, 2] - 1.02))    # her wings are slices of the same stone
        slab = agate(w, ((-0.21, STONE), (-0.3, CREAM), (-0.44, BLUE), (-0.52, CREAM)), mix(VIOLET, PALE, 0.3 * lit))
        slab = np.where((P[:, 2] - 0.06 * (P[:, 1] + 0.1) > 1.05)[:, None], rock, slab)      # where it opens it is all crust
        col = np.where((region == "wing")[:, None], slab, col)
        gems = region == "gem"
        if gems.any():
            which = np.argmin(np.stack([g(P[gems]) for g in self.gems], 1), 1)
            c = np.zeros((gems.sum(), 3))
            for i, g in enumerate(self.gems):
                m = which == i
                if m.any():
                    c[m] = g.paint(P[gems][m])
            col[gems] = c
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def crystal(k, at, d, h, r, key="geode_violet", tip="geode_tip", both=False, M=None, turn=0.0):
    """One big crystal of six sides, its point lighter than its shaft. both: a point at either end."""
    M = (M or Matrix.Identity(4)) @ along(at, d) @ Matrix.Rotation(turn, 4, "Z")
    if both:
        k.lathe([(r, h * 0.26), (0, 0)], 6, tip, M=M, caps=False)
        k.lathe([(r, h * 0.26), (r, h * 0.74)], 6, key, M=M, caps=False)
        k.lathe([(r, h * 0.74), (0, h)], 6, tip, M=M, caps=False)
    else:
        k.lathe([(r * 0.84, 0), (r, h * 0.62)], 6, key, M=M, caps=False)
        k.lathe([(r, h * 0.62), (0, h)], 6, tip, M=M, caps=False)


# From the rim to the hollow: how far out, how deep (times r), and the paint from there on.
FACES = ((1.0, 0.0, "geode_stone"), (0.9, 0.05, "geode_cream"), (0.78, 0.0, "geode_blue"), (0.64, -0.06, "geode_cream"), (0.55, -0.12, "geode_dark"), (0.42, -0.3, "geode_dark"), (0.1, -0.38, None))


def half(s, M, r, gems=(), sy=1.0, seed=1, deep=0.85, n=16, wob=0.045):
    """Half a geode, its cut face looking along M's Z and sy times as tall as it is wide. gems: (x, y, length, radius,
    glows), in parts of r, rooted in the hollow and spreading like fingers."""
    k, rng = s.k, np.random.default_rng(seed)
    q = [1 + wob * math.sin(TAU * i / n * 2 + seed) + wob * 0.7 * math.sin(TAU * i / n * 3 + seed * 2) for i in range(n)]

    def row(f, z, rough=0.0):
        return [M @ V(math.cos(TAU * i / n) * r * f * q[i] * (1 + rough * rng.uniform(-1, 1)), math.sin(TAU * i / n) * r * f * q[i] * sy * (1 + rough * rng.uniform(-1, 1)), z * r) for i in range(n)]
    k.loft([row(0.02, -deep), row(0.3, -deep, 0.05), row(0.68, -deep * 0.82, 0.06), row(0.94, -deep * 0.46, 0.05), row(1.03, -deep * 0.12, 0.025), row(1.0, 0.0)], "geode_stone2", caps=False)
    for (f0, z0, key), (f1, z1, _) in zip(FACES, FACES[1:]):
        k.loft([row(f0, z0), row(f1, z1)], key, caps=False)
    k.loft([row(0.1, -0.38), row(0.02, -0.38)], "geode_dark", caps=False)
    for x, y, L, w, glows in gems:
        at, d = (x * r * 0.62, y * r * 0.62 * sy, -0.4 * r), (x * 0.9, y * 0.9, 1)
        kit, a, b = (s.part("Glow"), "r_glow", "r_glow") if glows else (k, "geode_violet", "geode_tip")
        crystal(kit, at, d, L * r, w * r, a, b, M=M, turn=x)


THREE = ((0.08, 0.12, 1.12, 0.23, True), (-0.42, -0.3, 0.98, 0.21, False), (0.45, -0.36, 0.78, 0.17, False))

SLICE = ((1.0, 1.0, "geode_stone"), (0.88, 0.8, "geode_cream"), (0.72, 0.68, "geode_blue"), (0.5, 0.56, "geode_cream"), (0.36, 0.44, "geode_violet"), (0.0, 0.44, None))


def slice_(k, M, rx, rz, t, n=12, turn=math.pi):
    """A slice of agate standing in M's XZ plane, t thick, thinner toward the middle; turn: how much of the circle."""
    for (f0, t0, key), (f1, _, _) in zip(SLICE, SLICE[1:]):
        rows = []
        for i in range(n + 1):
            a = turn * i / n
            c, d = math.cos(a), math.sin(a)
            f1_ = max(f1, 0.01)
            rows.append([M @ V(c * rx * f0, -t0 * t / 2, d * rz * f0), M @ V(c * rx * f0, t0 * t / 2, d * rz * f0), M @ V(c * rx * f1_, t0 * t / 2, d * rz * f1_), M @ V(c * rx * f1_, -t0 * t / 2, d * rz * f1_)])
        k.loft(rows, key)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # one long crystal laid from stone to stone
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        half(s, T((e * 1.8, -0.12, 0.82)) @ Matrix.Rotation(e * -0.22, 4, "Z") @ X90, 0.74, ((0.0, 0.0, 0.62, 0.24, True),), 1.12, 3 + e, 0.8, 12)
    k.tube([(-1.5, 0.12, 1.42), (1.5, 0.12, 1.42)], 0.32, "geode_violet", 6)
    for x, w, key in ((0.0, 0.3, "geode_cream"), (0.0, 0.14, "geode_blue")):
        k.tube([(x - w, 0.12, 1.42), (x + w, 0.12, 1.42)], 0.36 if w > 0.2 else 0.39, key, 6)
    g.tube([(-1.4, 0.12, 0.62), (1.4, 0.12, 0.62)], 0.1, "r_glow", 6)


def bale(s):                                                # the big one, cut yesterday
    half(s, T((0, -0.35, 2.12)) @ X90, 2.05, THREE, 1.04, 2, 0.78, 20)
    s.rock((1.5, 1.2, 0.9), (-1.35, 0.35, 0), "geode_stone")
    s.rock((1.4, 1.2, 0.8), (1.35, 0.4, 0), "geode_stone")


def mud(s):                                                 # nobody has ever seen it ripple
    k, g = s.k, s.part("Glow")
    puddle(s, "geode_pool", "geode_stone", seed=4, wob=0.05)
    for a, b, z, key in ((1.93, 1.62, 0.142, "geode_cream"), (1.62, 1.3, 0.142, "geode_blue")):     # its shore is agate
        k.loft([ring(26, r, z, 0.05, 4, sy=1.28) for r in (a, b)], key, caps=False)
    g.loft([ring(26, r, 0.15, 0.05, 4, sy=1.28) for r in (1.3, 1.22)], "r_glow", caps=False)
    for x, y, a, h in ((-2.0, 1.75, 2.4, 0.6), (2.0, -1.7, -0.6, 0.62)):
        s.rock((0.75, 0.7, 0.36), (x, y, 0), "geode_stone2")
        crystal(k, (x, y, 0.16), (math.cos(a) * 0.9, math.sin(a) * 0.9, 0.55), h, 0.17)


def boost(s):
    k, g = s.k, s.part("Glow")
    crystal(k, (0, 0, 0), (0, 0, 1), 2.75, 0.5, "geode_violet", "geode_tip", True)
    k.lathe([(0.5, 1.12), (0.58, 1.18), (0.58, 1.57), (0.5, 1.63)], 6, "geode_cream", caps=False)
    g.lathe([(0.57, 1.28), (0.63, 1.31), (0.63, 1.44), (0.57, 1.47)], 6, "r_glow", caps=False)
    torus(g, T((0, 0, 1.37)) @ Matrix.Rotation(0.4, 4, "X"), 0.68, 0.055, "r_glow", 20, 5)


def roller(s):                                              # a whole one: round, brown, and open at both ends
    k, rng = s.k, np.random.default_rng(5)
    c, n = T((0, 0, 1.9)), 18
    rough = lambda r, z, f: [c @ X90 @ V(math.cos(TAU * i / n) * r * q, math.sin(TAU * i / n) * r * q, z) for i in range(n) for q in [1 - f * rng.uniform(0, 1)]]
    k.loft([rough(r, z, f) for r, z, f in ((1.5, -1.12, 0), (1.72, -0.8, 0.05), (1.9, -0.3, 0.05), (1.9, 0.3, 0.05), (1.72, 0.8, 0.05), (1.5, 1.12, 0))], "geode_stone2")
    for e in (-1, 1):
        F = c @ (X90 if e < 0 else X90 @ Matrix.Rotation(math.pi, 4, "X")) @ T((0, 0, 1.1))
        rows = lambda f, z: [F @ V(math.cos(TAU * i / n) * f, math.sin(TAU * i / n) * f, z) for i in range(n)]
        for f0, z0, f1, z1, key in ((1.54, -0.06, 1.4, 0.1, "geode_stone"), (1.4, 0.1, 1.18, 0.12, "geode_cream"), (1.18, 0.12, 0.9, 0.12, "geode_blue"), (0.9, 0.12, 0.72, 0.1, "geode_cream"), (0.72, 0.1, 0.02, 0.05, "geode_dark")):
            k.loft([rows(f0, z0), rows(f1, z1)], key, caps=False)
        for i in range(3):                                  # three crystals, so you see it turn
            a = TAU * i / 3 + 0.5
            kit, p, q = (s.part("Glow"), "r_glow", "r_glow") if i == 0 else (k, "geode_violet", "geode_tip")
            crystal(kit, (math.cos(a) * 0.3, math.sin(a) * 0.3, -0.05), (math.cos(a) * 0.95, math.sin(a) * 0.95, 1), 0.72, 0.25, p, q, M=F)


def rail(s):                                                # half slices of agate, stood in a row
    k, g = s.k, s.part("Glow")
    k.loft([ring(8, r, z, 0.06, 2, (-4.0, 0)) for r, z in ((0.66, 0), (0.6, 0.7), (0.46, 1.9), (0.5, 2.3))], "geode_stone2")
    crystal(g, (-4.0, 0, 2.15), (0, 0, 1), 1.15, 0.3, "r_glow", "r_glow")
    for x in (-1.72, 1.95):
        slice_(k, T((x, 0, 0)), 1.78, 2.15, 0.46, 12)
    k.tube([(-4.0, 0, 2.28), (0.1, 0, 2.36), (4.0, 0, 2.28)], [0.2, 0.22, 0.2], "geode_stone", 6)


def arch(s):                                                # one geode, seventeen high, broken in two
    k, g, rng = s.k, s.part("Glow"), np.random.default_rng(8)
    a, b, z0 = 9.35, 4.7, 8.6
    for e in (-1, 1):
        path_ = [(V(a, 0, z), V(1, 0, 0)) for z in (0, 2.9, 5.8)]
        for i in range(10):
            t = math.radians(82) * i / 9
            path_.append((V(math.cos(t) * a, 0, z0 + math.sin(t) * b), V(math.cos(t) / a, 0, math.sin(t) / b).normalized()))
        flip = Matrix.Diagonal((e, 1, 1, 1))
        for o0, o1, y0, y1, key in ((0.0, 0.5, 0.62, 0.85, "geode_dark"), (0.5, 0.95, 0.95, 1.05, "geode_cream"), (0.95, 1.65, 1.15, 1.25, "geode_blue"), (1.65, 2.1, 1.35, 1.45, "geode_cream")):
            k.loft([[flip @ (p + m * o + V(0, y, 0)) for o, y in ((o0, -y0), (o1, -y1), (o1, y1), (o0, y0))] for p, m in path_], key)
        rows = []
        for p, m in path_:                                  # its crust
            j = lambda w: w * rng.uniform(-1, 1)
            rows.append([flip @ (p + m * o + V(0, y, 0)) for o, y in ((2.05, -1.55), (2.6 + j(0.12), -1.85 + j(0.12)), (3.25 + j(0.18), -0.9 + j(0.15)), (3.25 + j(0.18), 0.9 + j(0.15)), (2.6 + j(0.12), 1.85 + j(0.12)), (2.05, 1.55))])
        k.loft(rows, "geode_stone")
        for x, z, dx, dz, L, r, lit in ((9.0, 10.1, -1, -0.12, 2.7, 0.52, 0), (7.95, 11.75, -1, -0.25, 2.3, 0.5, 1)):     # what grew inside
            crystal(g if lit else k, (e * x, 0.25, z), (e * dx, 0, dz), L, r, *(("r_glow",) * 2 if lit else ("geode_violet", "geode_tip")))
        k.box((0.6, 0.5, 1.7), (e * 3.9, -0.55, 12.95), "geode_stone2", 0.08)
        for x, y, h, r, lx in ((13.0, -0.9, 4.6, 0.8, 0.22), (12.3, -2.1, 2.7, 0.55, 0.05)):
            crystal(k, (e * x, y, 0), (e * lx, -0.08, 1), h, r)
        s.rock((2.6, 2.2, 1.3), (e * 12.9, -1.2, 0), "geode_stone2")
        s.rock((1.9, 1.5, 1.0), (e * 11.0, -1.7, 0), "geode_stone2")
    crystal(g, (0, 0, 12.7), (0, 0, 1), 5.1, 0.85, "r_glow", "r_glow")           # and what broke it
    for e in (-1, 1):
        crystal(k, (e * 0.5, -0.45, 12.9), (e * 0.42, -0.12, 1), 3.9, 0.66)
    s.rock((3.4, 2.2, 1.3), (0, 0.1, 12.45), "geode_stone2")
    sign(s, 11.0, key="geode_dark", frame="geode_stone", y=-0.95)


def decora(s):                                              # both halves of the biggest one they ever found
    k = s.k
    s.rock((6.6, 4.6, 1.7), (0, 0.3, 0), "geode_stone2")
    gems = ((-0.08, 0.1, 1.12, 0.24, True), (0.46, 0.3, 0.95, 0.19, False), (-0.36, -0.5, 1.02, 0.21, False), (0.34, -0.45, 0.78, 0.17, False))
    half(s, T((0.3, 0.35, 5.2)) @ Matrix.Rotation(-0.1, 4, "Z") @ X90 @ Matrix.Rotation(-0.08, 4, "X"), 3.25, gems, 1.24, 6, 0.8, 22)
    half(s, T((-2.35, -2.2, 1.5)) @ Matrix.Rotation(-0.25, 4, "Z") @ X90 @ Matrix.Rotation(-0.35, 4, "X"), 1.5, THREE[:3], 1.05, 9, 0.7, 16)
    crystal(k, (3.0, -1.2, 0.3), (0.25, -0.15, 1), 3.4, 0.6)
    s.rock((1.5, 1.3, 0.9), (2.4, -2.2, 0), "geode_stone")


def decorb(s):                                              # a bowl of them
    k, g = s.k, s.part("Glow")
    M = T((0, 0, 1.15)) @ Matrix.Rotation(0.42, 4, "X")
    half(s, M, 1.65, (), 0.95, 5, 0.75, 16)
    for x, y, d, h, r, lit in ((0.05, 0.25, (0.02, 0.1, 1), 3.5, 0.5, 0), (-0.5, -0.15, (-0.42, -0.1, 1), 2.4, 0.4, 0), (0.55, -0.2, (0.45, -0.18, 1), 2.1, 0.38, 1)):
        crystal(g if lit else k, (x, y, 0.8), d, h, r, *(("r_glow",) * 2 if lit else ("geode_violet", "geode_tip")))
    rocks(s, "geode_stone", ((-1.35, -0.8, 0.9), (1.3, 0.7, 1.0)))


# ---------------------------------------------------------------------------------------------------------------------
# The bridges
# ---------------------------------------------------------------------------------------------------------------------
_wall = ("stone", dict(c0=(118, 98, 90), c1=(172, 150, 136), mortar=(82, 60, 92), scale=0.6))
MATERIALS = dict(a=sol((224, 206, 184), (250, 240, 222), 0.6), b=sol((88, 158, 174), (138, 204, 212), 0.6), c=sol((208, 186, 166), (240, 224, 206), 0.6),
                 beam=sol((72, 38, 112), (112, 68, 162), 0.7), trim=sol((110, 48, 178), (158, 90, 226), 0.6), stone=_wall,
                 block=sol((150, 128, 116), (200, 178, 162), 0.8), rock=sol((104, 86, 80), (156, 134, 122), 0.8))
LINE_ROPE = "geode_stone2"
SWING = ("chain", "geode_dark")


def top(s):
    k, g = s.k, s.part("Glow")
    half(s, T((0, 0, 0.62)), 0.8, (), 1.0, 3, 0.76, 14, 0.03)
    crystal(g, (0, 0, 0.35), (0, 0, 1), 2.1, 0.27, "r_glow", "r_glow")
    for a in (0.5, 0.5 + TAU / 3, 0.5 + TAU * 2 / 3):
        crystal(k, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.35), (math.cos(a) * 0.45, math.sin(a) * 0.45, 1), 1.25, 0.2)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.13, -0.18), (0.13, -0.03), (0, 0.03)], 6, "geode_stone2", at=(x, 0, z))
    if i % 2:                                               # a slice of agate
        slice_(k, T((x, 0, z - 0.6)) @ Matrix.Rotation(math.pi / 4 * (1 if i % 4 == 1 else -1), 4, "Z"), 0.42, 0.45, 0.16, 16, TAU)
    else:
        crystal(g, (x, 0, z - 0.12), (0, 0, -1), 0.95, 0.2, "r_glow", "r_glow", True)


def emblem(s, M):
    flat = M @ T((0, -0.24, 0)) @ X90 @ Matrix.Diagonal((1, 1, 0.42, 1))     # shallow, or the board behind it would show in the hollow
    half(s, flat, 1.05, ((0.0, 0.22, 1.1, 0.24, True), (-0.45, -0.35, 1.0, 0.2, False), (0.45, -0.35, 1.0, 0.2, False)), 1.0, 4, 0.45, 18, 0.03)
