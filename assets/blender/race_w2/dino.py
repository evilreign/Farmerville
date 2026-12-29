"""Tier 23, The Lost Valley: a chicken turned Triceratops, and the valley down there that never heard the dinosaurs
were gone. Everything in it is alive: longnecks, eggs, tree ferns, a small volcano."""
import math

import numpy as np

import race_chickens as C
from race_chickens import Part, RaceChicken, SIDES, bc, chain_w, const_w, dress, mix, path, rgb, rot_x, smoothstep
from race_courses import B, Matrix, TAU, V, along, ball, cone, puff, sign, smooth, sol, torus, vine  # noqa: F401
from race_courses2 import X90, Y90
from race_w2.kraken import wing_mask

PAINTS = {
    "dino_leaf": sol((30, 106, 50), (78, 162, 58), 1.0), "dino_leaf2": sol((66, 138, 38), (132, 196, 62), 1.0), "dino_leaf3": sol((18, 84, 66), (48, 136, 92), 1.0),
    "dino_trunk": sol((104, 70, 48), (158, 114, 78), 1.2), "dino_trunk2": sol((78, 52, 40), (122, 86, 62), 1.2),
    "dino_teal": sol((28, 122, 116), (84, 190, 164), 0.7), "dino_teal2": sol((18, 84, 92), (48, 134, 132), 0.7), "dino_belly": sol((226, 206, 150), (252, 240, 200), 0.6),
    "dino_rust": sol((206, 92, 44), (250, 152, 80), 0.7), "dino_rust2": sol((150, 56, 40), (202, 90, 60), 0.7),
    "dino_egg": sol((240, 226, 190), (255, 250, 230), 0.5), "dino_egg2": sol((60, 158, 148), (118, 212, 188), 0.6), "dino_egg3": sol((232, 122, 60), (255, 178, 104), 0.6),
    "dino_horn": sol((226, 206, 166), (255, 246, 220), 0.6), "dino_nest": sol((138, 98, 56), (204, 160, 98), 1.3), "dino_tar": sol((26, 22, 28), (60, 50, 60), 0.6),
    "dino_mud": sol((124, 88, 58), (174, 132, 92), 0.9), "dino_ash": sol((92, 74, 72), (142, 118, 108), 0.8), "dino_ash2": sol((62, 48, 52), (100, 80, 80), 0.8),
    "dino_smoke": sol((214, 206, 204), (250, 246, 242), 0.6), "dino_eye": sol((22, 20, 26), (40, 36, 46)), "dino_white": sol((244, 244, 240), (255, 255, 255)),
    "dino_flower": sol((232, 70, 110), (255, 138, 160), 0.6), "dino_boulder": sol((122, 116, 104), (176, 168, 150), 0.9), "dino_sign": sol((96, 62, 42), (142, 98, 66), 0.9),
}

THEME = dict(rooster="Triceracluck", chicken="Triceracluck", size=2.1, boost="DINO-MITE!",
             hits=dict(bale="IT HATCHED!", hurdle="CLONK!", mud="TAR-RIBLE!", roller="DINO-SORE!"),
             sign="THE LOST VALLEY", signColor=(255, 240, 204), track=("Ground", ((148, 114, 78), (140, 106, 72))),
             infield=("LeafyGrass", (86, 140, 66)), glow=(255, 134, 30), tint=(226, 255, 206))

FACE = (1.12, 0.12, -0.02)


class Bird(RaceChicken):
    """Triceracluck: sixty-six million years old and has not once been on time for bed."""
    VARIANTS = ["Triceracluck"]
    TARGET_TRIS = 5600
    TRIS = (2000, 8000)
    LO, HI = (-0.75, -1.32, -0.03), (0.75, 1.0, 2.4)
    IRIS = rgb(255, 176, 48)
    EYE = (0.033, 0.033, 0.036)
    DROP = ("comb", "wattle", "tail")
    PAL = dict(base=rgb(44, 146, 126), light=rgb(116, 206, 156), deep=rgb(22, 92, 98), neck=rgb(58, 160, 136), edge=rgb(24, 100, 104),
               tail=rgb(44, 146, 126), leg=rgb(238, 176, 92), beak=rgb(255, 196, 92), comb=rgb(236, 120, 56))
    HORN = ((0.05, 0.42, 1.725), (0.07, 0.49, 1.86), (0.112, 0.655, 1.955), (0.145, 0.84, 2.02))    # clear of the lids
    AT, TILT = np.array((0, 0.24, 1.72)), rot_x(-28)

    def frill_q(self, P):
        q = (P - self.AT) @ self.TILT
        return q, np.hypot(q[:, 0] / 1.06, q[:, 2]), np.arctan2(q[:, 0], q[:, 2])

    def edge(self, a):
        """How far out the frill reaches: a smooth shield with seven blunt points round the top."""
        t = a / (math.pi * 0.72) * 3.5
        bump = np.exp(-((t - np.round(t)) / 0.27) ** 2) * (np.abs(np.round(t)) <= 3)
        return 0.385 + 0.062 * bump - 0.1 * smoothstep(2.1, 3.0, np.abs(a))

    def frill(self, P):
        q, r, a = self.frill_q(P)
        sheet = np.abs(q[:, 1] - 0.55 * r ** 2) * 0.85 - 0.034 + 0.014 * smoothstep(0.25, 0.4, r)
        return bc.smax(sheet, (r - self.edge(a)) * 0.8, 0.03)

    def extras(self):
        head = const_w(Head=1)
        out = [Part("frill", self.frill, 0.03, head, "frill", tau=0.01)]
        for sx in (-1, 1):
            pts = [(sx * hx, hy, hz) for hx, hy, hz in self.HORN]
            out.append(Part("horn", path(pts, [0.056, 0.05, 0.036, 0.012]), 0.012, head, "horn", tau=0.008))
        out.append(Part("nose", path([(0, 0.545, 1.615), (0, 0.59, 1.69), (0, 0.612, 1.77)], [0.036, 0.03, 0.012]), 0.012, head, "horn", tau=0.008))
        tail = [(0, -0.3, 1.0), (0, -0.56, 0.98), (0, -0.84, 0.98), (0, -1.06, 1.08), (0, -1.22, 1.28)]
        out.append(Part("dtail", path(tail, [0.26, 0.2, 0.135, 0.085, 0.03]), 0.1, chain_w(tail, ["Hips", "Tail1", "Tail1", "Tail2"], blend=0.4), "dtail"))
        for s, sx in SIDES.items():                         # thighs to go with it
            out.append(Part("ham" + s, (lambda sx: lambda P: bc.sd_ellipsoid(P, (sx * 0.17, -0.05, 0.69), (0.135, 0.17, 0.17)))(sx), 0.06, const_w(**{f"Leg{s}_Lower": 0.6, "Hips": 0.4}), "body"))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.5, 0.8, N[:, 2])
        teal, deep, light = self.PAL["base"], self.PAL["deep"], self.PAL["light"]
        rust = mix(rgb(222, 98, 42), rgb(255, 162, 74), lit)
        cream = mix(rgb(224, 200, 142), rgb(255, 244, 204), lit)
        wing = region == "wing"                             # broad plates, not feathers
        hide = np.isin(region, ["body", "neck", "dtail", "drum", "head"])
        col = np.where(hide[:, None], mix(mix(deep, teal, smoothstep(-0.7, 0.1, N[:, 2])), light, 0.45 * smoothstep(0.2, 1, N[:, 2])), col)
        # Saddles over the back and round the tail, each running out to a point down the side
        back = np.isin(region, ["body", "dtail"])
        u = (y + 1.12) / 0.27
        half = (1 - wing_mask(P)) * 0.3 * smoothstep(np.where(y < -0.45, 0.8 + 0.1 * smoothstep(-0.7, -1.2, y), 0.78), 1.22, z)
        col = mix(col, rgb(14, 74, 84), 0.9 * back * (y < 0.24) * smoothstep(0.03, 0.0, np.abs(u - np.round(u)) - half) * (half > 0.01))
        # Plates across the chest and under the tail
        front = np.isin(region, ["body", "neck"]) * smoothstep(0.25, 0.42, N[:, 1] - 0.9 * np.abs(x)) * smoothstep(1.42, 1.36, z)
        step = ((z - 0.62) / 0.135) % 1
        col = mix(col, mix(mix(rgb(222, 172, 98), rgb(255, 236, 182), smoothstep(0.0, 0.9, step)), rgb(255, 244, 206), 0.2 * lit), front)
        top = smoothstep(0.8, 1.12, z)                      # by height, not by which way it faces: the wing is thin
        col = np.where(wing[:, None], mix(mix(rgb(24, 104, 106), rgb(52, 156, 142), top), mix(rgb(222, 98, 42), rgb(255, 162, 74), top), smoothstep(-0.26, -0.28, y + 0.25 * (z - 0.95))), col)
        under = np.isin(region, ["body", "neck"]) * wing_mask(P)    # plain, or it smudges the wing
        col = mix(col, mix(rgb(24, 104, 106), rgb(52, 156, 142), top), under)
        q, r, a = self.frill_q(P)
        rim = self.edge(a) - r
        t = a / (math.pi * 0.72) * 3.5
        flame = 0.3 + 0.075 * np.cos(2 * np.pi * t)         # seven broad tongues, one to a point
        f = mix(mix(deep, teal, lit), rust, smoothstep(0.006, -0.006, np.maximum(np.where(np.abs(t) < 3.5, 0.155 + 0.03 * np.abs(t) / 3 - r, 1.0), r - flame)))
        f = mix(f, cream, smoothstep(0.05, 0.042, rim))
        col = np.where((region == "frill")[:, None], f, col)
        horn = mix(cream, rgb(150, 92, 62), smoothstep(0.68, 0.8, np.where(z > 1.85, y, 0.0)))
        head = mix(mix(deep, teal, smoothstep(-0.7, 0.1, N[:, 2])), light, 0.45 * smoothstep(0.2, 1, N[:, 2]))
        horn = mix(horn, head, (y > 0.5) * smoothstep(1.672, 1.655, z))     # the foot of the one on its nose stays skin
        col = np.where((region == "horn")[:, None], horn, col)
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def hide(k, pts, rads, keys, sides=12, per=4, flat=1.0, caps=True):
    """A tube through pts that changes its colour: keys has one paint for each stretch between two of its rings, over and over."""
    pts, rads = smooth(pts, rads, per)
    rings, prev = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = (prev - d * prev.dot(d)).normalized() if prev is not None else (V(0, 1, 0) - d * d.y).normalized()
        prev, b = a, d.cross(a)
        rings.append([p + a * math.cos(TAU * j / sides) * rads[i] * flat + b * math.sin(TAU * j / sides) * rads[i] for j in range(sides)])
    banded(k, rings, keys, caps)


def banded(k, rings, keys, caps=True):
    v = [[k.bm.verts.new(p) for p in ring] for ring in rings]
    n = len(v[0])
    for i in range(len(v) - 1):
        for j in range(n):
            k.bm.faces.new((v[i][j], v[i][(j + 1) % n], v[i + 1][(j + 1) % n], v[i + 1][j])).material_index = k.mi(keys[i % len(keys)])
    if caps:
        k.bm.faces.new(v[0]).material_index = k.mi(keys[0])
        k.bm.faces.new(v[-1]).material_index = k.mi(keys[(len(v) - 2) % len(keys)])


def frond(k, M, L, w, up, droop, key, n=6):
    """A fern's leaf growing along M's X, its edge cut into broad teeth."""
    rows = []
    at = lambda t: V(L * t * (1 - 0.18 * t), 0, L * (up * t - droop * t * t))
    for i in range(n):
        for dt, q in ((0.0, 0.6), (0.62, 1.0)):
            t = (i + dt) / n
            f = q * (0.3 + 0.7 * math.sin(math.pi * min(1, t * 0.9 + 0.12)))
            p = at(t)
            rows.append([M @ (p + V(-0.12 * L / n * (q < 1), w * f, -0.3 * w * f)), M @ (p + V(0, 0, 0.05 * w)), M @ (p + V(-0.12 * L / n * (q < 1), -w * f, -0.3 * w * f)), M @ (p + V(0, 0, -0.07 * w))])
    p = at(1.0)
    rows.append([M @ (p + V(0, y * w, z * w)) for y, z in ((0.05, 0), (0, 0.03), (-0.05, 0), (0, -0.03))])
    k.loft(rows, key)


def crownleaves(k, at, L, w, n, up, droop, keys, turn=0.0, teeth=6):
    for i in range(n):
        frond(k, Matrix.Translation(at) @ Matrix.Rotation(TAU * i / n + turn, 4, "Z"), L * (1 - 0.12 * (i % 2)), w, up, droop, keys[i % len(keys)], teeth)


def treefern(s, at, h, r, L, n=8, lean=0.0, seed=0, buds=True):
    """A trunk of shaggy cuffs, and an umbrella of leaves."""
    k, (x, y, z) = s.k, at
    m = max(4, int(h / 1.1))
    P_ = [V(x + lean * (i / m) ** 2, y, z + h * i / m) for i in range(m + 1)]
    for i in range(m):
        q = r * (1.25 - 0.45 * i / m)
        k.lathe([(q * 0.8, -0.05 * h / m), (q * 1.1, h / m * 0.82), (q * 0.72, h / m * 1.06)], 9, "dino_trunk" if i % 2 else "dino_trunk2", M=along(P_[i], P_[i + 1] - P_[i]), rot=i * 0.35)
    k.lathe([(r * 1.6, 0), (r * 1.2, r * 0.8), (r, r * 1.2)], 9, "dino_trunk", at=(x, y, z))
    T_ = P_[-1]
    crownleaves(k, T_, L, L * 0.2, n, 0.62, 0.98, ("dino_leaf", "dino_leaf3"), seed, 5)
    crownleaves(k, T_ + V(0, 0, 0.08), L * 0.72, L * 0.18, max(3, n - 4), 1.15, 1.05, ("dino_leaf2",), seed + 0.4, 4)
    if buds:                                                # two that have yet to unroll
        for a in (0.9, 3.6):
            c, d = math.cos(a + seed), math.sin(a + seed)
            pts = [T_ + V(c * q * r * 1.5, d * q * r * 1.5, u * r * 3.4) for q, u in ((0, 0), (0.6, 0.7), (1.3, 1.1), (1.9, 0.92), (1.6, 0.62), (1.35, 0.8))]
            vine(k, pts, [r * 0.28, r * 0.24, r * 0.22, r * 0.2, r * 0.16, r * 0.08], "dino_leaf2", 6, 3)


def cycad(s, at, q, n=9, flower=True, seed=0.0, stem=0.0, teeth=4):
    k = s.k
    x, y, z = at
    k.lathe([(0.5 * q, 0), (0.62 * q, 0.35 * q), (0.3 * q, 1.0 * q)], 8, "dino_trunk", at=at)
    if stem:
        k.lathe([(0.42 * q, 0), (0.3 * q, stem * 0.45), (0.36 * q, stem * 0.5), (0.24 * q, stem + 0.1)], 8, "dino_trunk2", at=(x, y, z + 0.85 * q))
    c = V(x, y, z + 0.9 * q + stem)
    crownleaves(k, c, 1.9 * q, 0.38 * q, n, 1.05, 1.0, ("dino_leaf2", "dino_leaf"), seed, teeth)
    if flower:
        k.lathe([(0.3 * q, 0), (0.36 * q, 0.3 * q), (0.22 * q, 0.8 * q), (0, 1.0 * q)], 9, "dino_rust", at=c)


def egg(k, M, r, keys=("dino_egg", "dino_egg2", "dino_egg"), sides=16, z0=0.0, z1=1.0, wob=0.12, rows=11, caps=True):
    """An egg standing on M's origin, 2.5 r tall, in broad wavy bands from bottom to top."""
    rings, where = [], []
    H = 2.5 * r
    for i in range(rows + 1):
        t = z0 + (z1 - z0) * i / rows
        a = math.pi * t
        q = max(0.03, math.sin(a) ** 0.92 * (1.06 - 0.26 * t))
        rings.append([M @ V(math.cos(TAU * j / sides) * r * q, math.sin(TAU * j / sides) * r * q, H * (0.5 - 0.5 * math.cos(a)) + wob * r * math.sin(a) * math.sin(TAU * 3 * j / sides)) for j in range(sides)])
        where.append(t)
    keyed = [keys[min(len(keys) - 1, int((where[i] + where[i + 1]) / 2 * len(keys)))] for i in range(rows)]
    banded(k, rings, keyed, caps)


def nest(k, at, r, h, n=9, seed=0):
    """Woven of a few big branches."""
    x, y, z = at
    k.lathe([(r * 0.8, 0), (r * 1.0, h * 0.4), (r * 0.94, h * 0.85), (r * 0.7, h * 0.8), (r * 0.5, h * 0.35), (0, h * 0.3)], 14, "dino_trunk2", at=at)
    for i in range(n):
        a0 = TAU * i / n + seed
        lift = (0.25, 0.6, 0.95)[i % 3] * h
        pts = [V(x + math.cos(a0 + b) * r * q, y + math.sin(a0 + b) * r * q, z + lift + u * h) for b, q, u in ((-0.75, 1.12, -0.16), (0, 1.02, 0.02), (0.75, 1.1, 0.2))]
        vine(k, pts, [0.05 * r, 0.085 * r, 0.04 * r], ("dino_nest", "dino_trunk", "dino_nest")[i % 3], 5, 2)


def eye(k, M, r):
    """Looking along M's -Y."""
    ball(k, (0, 0, 0), r, "dino_white", 9, 5, 1.15, M @ Matrix.Diagonal((1, 0.5, 1, 1)))
    ball(k, (0, 0, 0), r * 0.62, "dino_eye", 8, 4, 1.2, M @ Matrix.Translation((0, -r * 0.33, 0)) @ Matrix.Diagonal((1, 0.5, 1, 1)))
    ball(k, (0, 0, 0), r * 0.2, "dino_white", 5, 3, 1.0, M @ Matrix.Translation((r * 0.2, -r * 0.62, r * 0.28)) @ Matrix.Diagonal((1, 0.5, 1, 1)))


def baby(k, M, q, key="dino_teal", frill="dino_rust", shut=False):
    """The head of a very young Triceratops, looking along M's -Y; q its radius."""
    ball(k, (0, 0, 0), q, key, 12 if q > 0.5 else 10, 7 if q > 0.5 else 5, 0.94, M)
    F_ = M @ Matrix.Translation((0, 0.28 * q, 0.28 * q)) @ Matrix.Rotation(-0.3, 4, "X") @ X90
    n = 21
    out = lambda r, z: [F_ @ V(math.sin(TAU * j / n) * r * q * (1 + 0.07 * math.cos(7 * TAU * j / n)), math.cos(TAU * j / n) * r * q * (1 + 0.07 * math.cos(7 * TAU * j / n)), z * q) for j in range(n)]
    banded(k, [out(1.05, 0.22), out(1.33, 0.12), out(1.53, -0.04), out(1.0, -0.1)], (frill, "dino_belly", frill))
    k.lathe([(0.46 * q, -0.3 * q), (0.5 * q, 0.2 * q), (0.36 * q, 0.5 * q), (0, 0.62 * q)], 9, "dino_belly", M=M @ Matrix.Translation((0, -0.66 * q, -0.26 * q)) @ X90)
    cone(k, M @ V(0, -1.05 * q, 0.05 * q), M.to_3x3() @ V(0, -0.35, 1), 0.36 * q, 0.13 * q, "dino_horn", 6)
    for e in (-1, 1):
        cone(k, M @ V(e * 0.42 * q, -0.45 * q, 0.7 * q), M.to_3x3() @ V(e * 0.25, -0.5, 1), 0.52 * q, 0.15 * q, "dino_horn", 6)
        E = M @ Matrix.Translation((e * 0.52 * q, -0.76 * q, 0.2 * q)) @ Matrix.Rotation(e * 0.5, 4, "Z")
        if shut:
            k.tube([E @ V(a * q * 0.24, -0.08 * q, -0.14 * q * (1 - a * a)) for a in (-1, -0.5, 0, 0.5, 1)], 0.045 * q, "dino_eye", 5)
        else:
            eye(k, E, 0.27 * q)


def blossom(s, at, d, r):
    """A lit flower."""
    M = along(at, d)
    for i in range(5):
        P_ = M @ Matrix.Rotation(TAU * i / 5, 4, "Z")
        s.k.loft([[P_ @ V(x * r, y * r, z * r) for y, z in ((w, u), (0, u - 0.08), (-w, u), (0, u + 0.05))] for x, w, u in ((0.1, 0.12, 0.05), (0.8, 0.38, 0.24), (1.2, 0.06, 0.1))], "dino_flower")
    ball(s.part("Glow"), (0, 0, 0), r * 0.36, "r_glow", 8, 4, 1.0, M @ Matrix.Translation((0, 0, r * 0.3)))


def footprint(r):
    """The outline of three toes and a heel, as radius for an angle."""
    def f(a):
        toe = sum(q * math.exp(-(math.atan2(math.sin(a - at), math.cos(a - at)) / 0.27) ** 4) for at, q in ((math.pi / 2, 0.62), (math.pi / 2 - 0.92, 0.52), (math.pi / 2 + 0.92, 0.52)))
        return r * (0.56 + toe + 0.06 * max(0, -math.sin(a)))
    return f


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a log somebody big stepped over
    k = s.k
    for e in (-1, 1):
        k.lathe([(0.62, 0), (0.56, 0.3), (0.4, 0.5)], 10, "dino_boulder", at=(e * 2.05, 0, 0))
        vine(k, [(e * 1.9, 0.62, 0.1), (e * 2.0, 0.55, 1.1), (e * 2.0, 0.1, 1.95)], [0.24, 0.19, 0.05], "dino_horn", 7, 3)     # horns hold it
        vine(k, [(e * 1.9, -0.62, 0.1), (e * 2.0, -0.66, 0.75), (e * 2.0, -0.42, 1.42)], [0.22, 0.16, 0.04], "dino_horn", 7, 3)
        crownleaves(k, V(e * 2.35, -0.25, 0.35), 0.95, 0.22, 4, 0.9, 0.9, ("dino_leaf2", "dino_leaf"), e, 3)
    hide(k, [(-2.5, 0, 1.18), (-0.8, 0, 1.24), (0.9, 0, 1.2), (2.5, 0, 1.24)], [0.36, 0.4, 0.38, 0.36], ("dino_trunk", "dino_trunk", "dino_trunk", "dino_trunk2"), 12, 5)
    for x in (-2.52, 2.52):
        k.lathe([(0.27, -0.03), (0.27, 0.03)], 12, "dino_belly", M=Matrix.Translation((x, 0, 1.2)) @ Y90)
    vine(k, [(-1.55, -0.1, 1.62), (-1.1, -0.44, 1.3), (-0.2, -0.46, 1.1), (0.7, -0.44, 1.35), (1.5, -0.1, 1.6)], [0.06, 0.08, 0.08, 0.08, 0.05], "dino_leaf", 6)
    blossom(s, (-0.2, -0.48, 1.2), (0, -1, 0.35), 0.42)


def bale(s):                                                # it chose today
    k, g = s.k, s.part("Glow")
    nest(k, (0, 0, 0), 1.95, 1.0, 9)
    M = Matrix.Translation((0, 0, 0.3))
    r, sides = 1.42, 18
    at = lambda t, j, up=0.0: M @ V(math.cos(TAU * j / sides) * r * math.sin(math.pi * t) ** 0.92 * (1.06 - 0.26 * t), math.sin(TAU * j / sides) * r * math.sin(math.pi * t) ** 0.92 * (1.06 - 0.26 * t), 2.5 * r * (0.5 - 0.5 * math.cos(math.pi * t)) + up)
    zig = lambda j: 0.24 if j % 2 else -0.12
    T_ = (0.03, 0.14, 0.25, 0.34, 0.44, 0.53, 0.6)
    rings = [[at(t, j, 0.16 * math.sin(TAU * 3 * j / sides) if 0.2 < t < 0.5 else 0.0) for j in range(sides)] for t in T_] + [[at(0.68, j, zig(j)) for j in range(sides)]]
    inner = [[M @ V(p.x * 0.9, p.y * 0.9, p.z - 0.3) for p in rings[-1]], [M @ V(p.x * 0.88, p.y * 0.88, p.z - 0.32) for p in rings[-2]]]
    banded(k, rings + inner, ("dino_egg", "dino_egg", "dino_egg2", "dino_egg2", "dino_egg", "dino_egg", "dino_egg", "dino_egg", "dino_belly", "dino_belly"), False)
    k.lathe([(1.2, 0), (1.1, 0.1)], 16, "dino_teal2", at=(0, 0, 2.2))
    baby(k, Matrix.Translation((0, -0.12, 3.2)), 0.74)
    H = Matrix.Translation((0.06, 0.3, 3.42)) @ Matrix.Rotation(0.3, 4, "Y") @ Matrix.Rotation(-0.32, 4, "X")      # and the lid for a hat
    lid = [[H @ V(math.cos(TAU * j / 16) * q, math.sin(TAU * j / 16) * q, z + (0.13 if j % 2 else -0.05) * (z < 0.4)) for j in range(16)] for q, z in ((0.76, 0.34), (0.78, 0.42), (0.68, 0.72), (0.4, 0.96), (0.05, 1.04))]
    banded(k, lid, ("dino_egg", "dino_egg", "dino_egg2", "dino_egg"))
    for a in (2.45, 3.9, 5.5):                              # still warm in there
        ball(g, (math.cos(a) * 1.55, math.sin(a) * 1.55, 1.02), 0.24, "r_glow", 8, 4)


def mud(s):                                                 # somebody very big went this way, and it filled up with tar
    k, g = s.k, s.part("Glow")
    n, f = 54, footprint(1.0)

    def out(q, z, grow=0.0):
        pts = []
        for i in range(n):
            a = TAU * i / n
            r = f(a) * 2.35 * q + grow
            pts.append(V(math.cos(a) * r * 1.06, math.sin(a) * r * 1.08 - 0.55, z))
        return pts
    k.loft([out(1, 0.0, 0.34), out(1, 0.24, 0.2), out(1, 0.26, 0.04), out(1, 0.08, -0.08)], "dino_mud")
    k.loft([out(1, 0.05, -0.02), out(1, 0.13, -0.04)], "dino_tar")
    g.tube([p for p in out(0.8, 0.14)], 0.045, "r_glow", 4, closed=True)
    for x, y, r in ((0.1, -0.5, 0.5), (-0.55, -1.0, 0.28)):
        ball(k, (x, y, 0.1), r, "dino_tar", 14, 6, 0.55)
    frond(k, Matrix.Translation((0.55, 0.0, 0.2)) @ Matrix.Rotation(0.95, 4, "Z"), 1.5, 0.3, 0.12, 0.16, "dino_leaf2", 5)


def boost(s):                                               # the egg that can't wait
    k, g = s.k, s.part("Glow")
    egg(k, Matrix.Translation((0, 0, 0.62)), 0.64, ("dino_egg", "dino_egg3", "dino_egg", "dino_egg3", "dino_egg"), 16, rows=15, wob=0.13)
    for e in (-1, 1):
        hide(k, [(e * 0.24, 0.0, 0.82), (e * 0.3, -0.03, 0.5), (e * 0.27, 0.05, 0.2)], [0.16, 0.13, 0.12], ("dino_teal",), 8, 3)
        ball(k, (0, 0, 0), 0.2, "dino_teal", 9, 6, 0.55, Matrix.Translation((e * 0.27, -0.06, 0.11)) @ Matrix.Diagonal((1, 1.3, 1, 1)))
        vine(k, [(e * 0.3, -0.02, 1.98), (e * 0.48, -0.1, 2.3), (e * 0.5, -0.24, 2.68)], [0.13, 0.1, 0.02], "dino_horn", 8)
    hide(k, [(0, 0.42, 0.95), (0, 0.75, 0.85), (0, 0.98, 1.1)], [0.2, 0.12, 0.03], ("dino_teal",), 8, 3)
    torus(g, Matrix.Translation((0, 0, 1.36)) @ Matrix.Rotation(0.3, 4, "Y"), 0.86, 0.055, "r_glow", 22, 5)


def roller(s):                                              # rolled up, fast asleep and coming your way
    k, g = s.k, s.part("Glow")
    c = Matrix.Translation((0, 0, 1.9)) @ X90               # its z looks at -Y
    n, ys = 9, (-1.0, -0.9, -0.62, 0.0, 0.62, 0.9, 1.0)
    for i in range(n):                                      # broad plates, each lying over the next
        a0, w = TAU * i / n, TAU / n * 1.1
        rows = []
        for v, r in ((0.0, 1.9), (0.5, 1.84), (1.0, 1.7), (1.0, 1.45), (0.0, 1.45)):
            a = a0 + w * v
            rows.append([c @ V(math.cos(a) * r * q, math.sin(a) * r * q, y * 1.42) for y, q in ((yy, max(0.42, (1 - abs(yy) ** 2.6) ** 0.42)) for yy in ys)])
        k.loft(rows, "dino_teal" if i % 3 else "dino_teal2", caps=True)
    k.lathe([(1.42, -1.1), (1.42, 1.1)], 18, "dino_teal2", M=c)
    for e in (-1, 1):
        k.lathe([(1.12, 1.0 * e), (1.0, 1.24 * e), (0.4, 1.34 * e), (0, 1.36 * e)], 16, "dino_belly", M=c, caps=False)
        torus(g, c @ Matrix.Translation((0, 0, e * 1.3)), 0.44, 0.07, "r_glow", 14, 4)
        pts = [c @ V(math.cos(a) * r, math.sin(a) * r, e * 1.36) for a, r in ((-2.2, 1.12), (-1.1, 1.1), (0.0, 1.08), (1.1, 1.06), (2.2, 1.02), (3.1, 0.92))]
        hide(k, pts, [0.34, 0.33, 0.3, 0.26, 0.19, 0.05], ("dino_rust", "dino_rust", "dino_rust2", "dino_rust2"), 8, 2)
    baby(k, Matrix.Translation((-0.62, -1.52, 1.28)) @ Matrix.Rotation(-0.5, 4, "Y"), 0.42, shut=True)


def reed(k, a, b, r, key="dino_leaf3", rim="dino_leaf2", n=4):
    """A stem of giant horsetail with a few joints in it."""
    a, b = V(*a), V(*b)
    M, L = along(a, b - a), (b - a).length
    k.lathe([(r, 0), (r * 0.94, L)], 9, key, M=M)
    for i in range(n):
        k.lathe([(r * 1.0, -0.12), (r * 1.24, 0.02), (r * 1.0, 0.1)], 9, rim, M=M @ Matrix.Translation((0, 0, L * (i + 0.5) / n)), caps=False)


def rail(s):
    k = s.k
    reed(k, (-4.0, 0, 0), (-4.0, 0, 2.55), 0.34, "dino_leaf3", "dino_leaf2", 3)
    crownleaves(k, V(-4.0, 0, 2.45), 1.15, 0.26, 5, 1.0, 1.25, ("dino_leaf2", "dino_leaf"), 0.5, 3)
    for z0, z1, r in ((1.95, 1.8, 0.19), (0.75, 0.85, 0.19)):
        reed(k, (-4.05, -0.05, z0), (4.05, -0.05, z1), r, "dino_trunk" if r < 0.185 else "dino_leaf", "dino_leaf2", 4)
    for z in (0.75, 1.92):
        k.lathe([(0.42, -0.14), (0.44, 0.0), (0.42, 0.14)], 10, "dino_nest", at=(-4.0, 0, z), caps=False)
    vine(k, [(-3.6, -0.2, 1.95), (-2.0, -0.26, 1.1), (0, -0.26, 1.95), (2.0, -0.26, 1.05), (3.7, -0.2, 1.8)], [0.08] * 5, "dino_leaf2", 5, 3)
    blossom(s, (-1.95, -0.34, 1.12), (0, -1, 0.3), 0.4)
    blossom(s, (2.05, -0.34, 1.07), (0, -1, 0.3), 0.4)
    blossom(s, (-1.95, 0.3, 1.12), (0, 1, 0.3), 0.4)
    blossom(s, (2.05, 0.3, 1.07), (0, 1, 0.3), 0.4)


def longneck(s, e, keys, key2):
    """One of the pair that make the arch, on the side e, looking at the other."""
    k = s.k
    P_ = lambda x, y, z: V(e * x, y, z)
    a, b = keys
    hide(k, [P_(15.0, 0.6, 4.4), P_(14.0, 0.7, 5.0), P_(12.4, 0.5, 5.4), P_(11.2, 0.1, 6.4), P_(10.6, -0.2, 8.3), P_(10.1, -0.3, 10.6), P_(8.7, -0.4, 13.2), P_(6.3, -0.45, 14.9), P_(4.0, -0.5, 15.2)],
         [1.5, 2.2, 2.35, 1.95, 1.4, 1.12, 0.92, 0.8, 0.72], (a, a, b), 10, 3)
    hide(k, [P_(14.2, 1.2, 4.4), P_(15.2, 1.5, 3.3), P_(15.5, 0.6, 2.0), P_(15.1, -1.2, 1.1), P_(13.4, -2.3, 0.7)], [1.5, 0.95, 0.62, 0.42, 0.12], (a, a, b), 8, 2)
    for x, y in ((11.6, -1.0), (11.7, 1.75), (14.2, -0.75), (14.2, 1.95)):
        k.lathe([(0.98, 0), (0.86, 0.7), (0.76, 1.8), (0.86, 3.6), (0.4, 5.2)], 10 if y < 0 else 7, a, at=P_(x, y, 0))
        for t in (-0.62, 0.0, 0.62) if y < 0 else ():                        # three big toes
            ball(k, (0, 0, 0), 0.32, "dino_belly", 6, 4, 0.9, Matrix.Translation(P_(x + math.sin(t) * 0.82, y - math.cos(t) * 0.82, 0.24)))
    # the head
    H = Matrix.Translation(P_(3.5, -0.5, 15.1)) @ Matrix.Rotation(-e * 0.16, 4, "Y") @ Matrix.Diagonal((e, 1, 1, 1))
    rows = []
    for x, z, w, h in ((0.75, 0.0, 0.55, 0.6), (0.3, 0.1, 0.86, 0.9), (-0.4, 0.05, 0.86, 0.84), (-1.0, -0.14, 0.72, 0.62), (-1.6, -0.2, 0.72, 0.58), (-2.0, -0.22, 0.5, 0.42), (-2.12, -0.22, 0.16, 0.14)):
        rows.append([H @ V(x, math.cos(TAU * j / 12) * w, z + math.sin(TAU * j / 12) * h) for j in range(12)])
    banded(k, rows, (a, a, a, a, key2, key2))
    for f in (-1, 1):
        eye(k, H @ Matrix.Translation((-0.42, f * 0.8, 0.36)) @ Matrix.Rotation(0.0 if f < 0 else math.pi, 4, "Z"), 0.3)
        k.tube([H @ V(x, f * w, z) for x, w, z in ((-0.62, 0.84, -0.3), (-1.1, 0.74, -0.42), (-1.65, 0.72, -0.36), (-1.95, 0.55, -0.22))], 0.05, key2 if key2 != "dino_belly" else "dino_rust2", 5)
    hide(k, [H @ V(0.35, 0, 0.8), H @ V(-0.2, 0, 1.12), H @ V(-0.75, 0, 0.62)], [0.16, 0.26, 0.1], (key2,), 7, 2)       # its crest


def arch(s):                                                # good friends
    k, g = s.k, s.part("Glow")
    longneck(s, -1, ("dino_teal", "dino_teal2"), "dino_belly")
    longneck(s, 1, ("dino_rust", "dino_rust2"), "dino_belly")
    hide(k, [(-1.75, -0.5, 14.72), (0, -0.5, 14.5), (1.75, -0.5, 14.72)], [0.17, 0.2, 0.17], ("dino_leaf",), 8, 3)     # they share a branch
    for x, d in ((-0.8, 2.0), (0.8, 1.1), (0.0, 1.57)):
        frond(k, Matrix.Translation((x, -0.5, 14.55)) @ Matrix.Rotation(-d, 4, "Y"), 2.0, 0.46, 0.1, 0.35, "dino_leaf2" if x else "dino_leaf", 4)
    blossom(s, (0, -0.75, 14.5), (0, -1, 0.25), 0.72)
    for e in (-1, 1):
        vine(k, [(e * 4.6, -0.5, 14.8), (e * 4.7, -0.75, 13.4), (e * 4.5, -0.8, 12.3)], [0.13, 0.12, 0.12], "dino_leaf", 6, 2)
        crownleaves(k, V(e * 9.9, -1.9, 0.05), 1.5, 0.34, 4, 1.1, 1.1, ("dino_leaf2", "dino_leaf"), 0.3, 3)
    sign(s, 11.0, key="dino_sign", frame="dino_trunk", y=-0.9)


def decora(s):                                              # it has been about to go off for a million years
    k, g = s.k, s.part("Glow")
    n = 16

    def out(r, z, w=0.09):
        return [V(-0.9 + math.cos(TAU * i / n) * r * (1 + w * math.sin(3 * TAU * i / n + z)), 0.9 + math.sin(TAU * i / n) * r * 0.8 * (1 + w * math.sin(3 * TAU * i / n + z)), z) for i in range(n)]
    banded(k, [out(2.95, 0), out(2.5, 1.1), out(1.95, 2.6), out(1.5, 4.1), out(1.15, 5.4), out(0.86, 5.35), out(0.6, 4.7)], ("dino_leaf3", "dino_ash", "dino_ash", "dino_ash2", "dino_ash2", "dino_ash2"))
    g.lathe([(0.9, 0), (0.8, 0.14), (0, 0.24)], 12, "r_glow", at=(-0.9, 0.9, 4.95))
    for a, L, w in ((-1.9, 3.5, 0.44), (-0.85, 2.3, 0.36), (-2.75, 2.5, 0.36)):    # running down it
        c, d = math.cos(a), math.sin(a) * 0.8
        rows = []
        for i in range(7):
            t = i / 6
            z = 5.5 - L * t
            r = np.interp(z, (0, 1.1, 2.6, 4.1, 5.4), (2.95, 2.5, 1.95, 1.5, 1.15)) * (1 + 0.09 * math.sin(3 * a + z))
            p, q = V(-0.9 + c * (r + 0.03), 0.9 + d * (r + 0.03), z), w * (1.05, 0.72, 0.62, 0.7, 0.9, 1.0, 0.55)[i]
            u, o = V(-d, c, 0).normalized(), V(c, d, 0.35).normalized()
            rows.append([p + u * q - o * 0.12, p + u * q * 0.6 + o * 0.12, p - u * q * 0.6 + o * 0.12, p - u * q - o * 0.12])
        g.loft(rows, "r_glow")
    for x, z, r in ((-0.8, 6.2, 0.6), (-0.35, 7.2, 0.85), (0.35, 8.4, 1.1)):
        puff(k, (x, 1.0, z), r, "dino_smoke", int(z), 0.85, 9, 6)
    treefern(s, (1.75, -1.0, 0), 6.9, 0.38, 2.6, 8, 0.1, 0.2)
    treefern(s, (-2.55, -1.6, 0), 3.3, 0.28, 1.6, 6, 0.1, 0.5, False)
    cycad(s, (0.15, -2.4, 0), 0.8, 7, True, 0.2)


def decorb(s):                                              # the nursery
    k, g = s.k, s.part("Glow")
    nest(k, (0, -0.45, 0), 1.5, 0.75, 7, 0.3)
    egg(k, Matrix.Translation((0.55, -0.6, 0.3)) @ Matrix.Rotation(0.22, 4, "Y"), 0.62, ("dino_egg", "dino_egg3", "dino_egg"), 12, rows=8)
    banded(k, [[V(-0.68 + math.cos(TAU * j / 12) * q, -0.45 + math.sin(TAU * j / 12) * q, z + (0.16 if j % 2 else 0) * (z > 1.0)) for j in range(12)] for q, z in ((0.3, 0.3), (0.56, 0.6), (0.6, 1.05), (0.52, 1.02), (0.45, 0.8))],
           ("dino_egg", "dino_egg2", "dino_belly", "dino_belly"))
    baby(k, Matrix.Translation((-0.68, -0.6, 1.5)) @ Matrix.Rotation(-0.25, 4, "Z"), 0.42, "dino_rust", "dino_teal")
    cycad(s, (0.2, 0.75, 0), 1.1, 6, True, 0.5, 1.15, 3)
    blossom(s, (1.35, -1.25, 0.5), (0.5, -1, 0.7), 0.4)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
_wood = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
MATERIALS = dict(a=_wood((150, 108, 68), (194, 150, 100)), b=_wood((164, 122, 78), (206, 164, 112)), c=_wood((136, 96, 62), (180, 136, 90)), beam=_wood((84, 56, 42), (124, 86, 62)),
                 trim=sol((24, 116, 104), (78, 184, 150), 0.7), stone=("stone", dict(c0=(158, 138, 98), c1=(208, 190, 144), mortar=(86, 116, 60), scale=0.62)),
                 block=sol((170, 150, 108), (216, 198, 152), 0.8), rock=None)
LINE_ROPE = "dino_leaf"
SWING = ("rope", "dino_leaf")


def top(s):                                                 # nobody told the bridge it was a nest
    k, g = s.k, s.part("Glow")
    nest(k, (0, 0, 0), 0.74, 0.55, 7)
    egg(k, Matrix.Translation((0, 0, 0.18)), 0.58, ("dino_egg", "dino_egg3", "dino_egg", "dino_egg3", "dino_egg"), 14, rows=15)
    for a in (0.6, 2.2, 4.2):
        frond(k, Matrix.Translation((math.cos(a) * 0.5, math.sin(a) * 0.5, 0.4)) @ Matrix.Rotation(a, 4, "Z"), 0.62, 0.16, 1.2, 1.2, "dino_leaf2", 4)
    torus(g, Matrix.Translation((0, 0, 0.62)), 0.6, 0.06, "r_glow", 18, 5)
    for e in (-1, 1):
        vine(k, [(e * 0.24, 0, 1.45), (e * 0.4, -0.06, 1.72), (e * 0.42, -0.2, 2.1)], [0.11, 0.09, 0.02], "dino_horn", 7)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    if i % 2:                                               # an egg in a leaf
        egg(k, Matrix.Translation((x, 0, z - 1.0)), 0.32, ("dino_egg", "dino_egg2" if i % 4 == 1 else "dino_egg3", "dino_egg"), 12, rows=9)
        crownleaves(k, V(x, 0, z - 0.08), 0.5, 0.17, 5, -0.1, 0.9, ("dino_leaf2", "dino_leaf"), 0.2, 4)
    else:                                                   # a lit bud
        g.lathe([(0, -0.86), (0.2, -0.68), (0.27, -0.4), (0.15, -0.14)], 10, "r_glow", at=(x, 0, z))
        for j in range(5):
            P_ = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(TAU * j / 5, 4, "Z")
            k.loft([[P_ @ V(r + o, y * w, h) for y, o in ((1, 0), (0, 0.04), (-1, 0), (0, -0.03))] for r, h, w in ((0.05, 0.02, 0.05), (0.24, -0.14, 0.15), (0.34, -0.42, 0.14), (0.4, -0.66, 0.02))], "dino_flower")


def emblem(s, M):
    k, g = s.k, s.part("Glow")
    k.lathe([(1.16, 0), (1.16, 0.12), (1.04, 0.2)], 22, "dino_belly", M=M @ X90)
    n, f = 48, footprint(1.0)
    pts = [(math.cos(TAU * i / n) * f(TAU * i / n) * 0.76, math.sin(TAU * i / n) * f(TAU * i / n) * 0.76 - 0.16) for i in range(n)]
    k.prism([(x * 1.0, z) for x, z in pts], -0.32, -0.12, "dino_teal2", axis="Y", M=M)
    g.prism([(x * 0.62, z * 0.62 - 0.1) for x, z in pts], -0.36, -0.2, "r_glow", axis="Y", M=M)
