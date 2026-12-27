"""World 2, zone 8: Lava Fields. Broad calm basalt with smooth ribbons of glowing lava, slow as honey.

A builder gets a Site (world1_props.py): front faces -Y, 1 unit is 1 stud, the base is at z = 0. Paints and helpers of The Core: world2_core_kit.py.
Alex has trypophobia: lava is smooth streams with long streaks, never bubbles, cracks or cells; stone is broad slabs, never packed columns or pits.
"""
import math

from mathutils import Matrix, Vector

import buildings as B
import world2_core_kit as CK

V, UP, TAU, FRONT = CK.V, CK.UP, CK.TAU, CK.FRONT
sm, sol, polar, srgb = CK.sm, CK.sol, CK.polar, CK.srgb
T_, R_ = Matrix.Translation, Matrix.Rotation
LAVA, GOLD = "core_lava", "lava_streak"


def k_sheen(N, c0, c1, sheen):
    """Dark volcanic glass: every face its own calm tone, with a soft violet sheen towards the light."""
    f = N.math("ADD", N.math("MULTIPLY", N.nz, 0.55), N.math("MULTIPLY", N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, 0.42), N.math("MULTIPLY", N.u, 0.5))), 0.30))
    col = N.mix(N.maprange(f, -0.4, 0.7), srgb(c0), srgb(c1))
    return N.mix(N.maprange(f, 0.05, 0.75, 0.0, 0.85), col, srgb(sheen))


B.KINDS.update(lava_sheen=k_sheen)
BAS = dict(c0=(76, 63, 72), c1=(144, 121, 122), band=(66, 54, 63))
B.PAINTS.update({
    "lava_streak": sol((255, 196, 70), (255, 222, 120), 0.4),
    "lava_basalt": ("sunrock", dict(**BAS, g0=(150, 124, 110), g1=(178, 148, 128), moss=1.9)),
    "lava_top": ("sunrock", dict(**BAS, g0=(150, 126, 114), g1=(184, 154, 134), moss=0.60)),
    "lava_ember": ("sunrock", dict(c0=(112, 56, 52), c1=(184, 96, 70), band=(98, 48, 50), g0=(200, 122, 82), g1=(220, 146, 98), moss=1.9)),
    "lava_lip": sol((140, 48, 36), (196, 78, 44), 0.3),                 # the hot edge where lava meets stone
    "lava_warm": sol((150, 116, 100), (194, 156, 130), 0.3),
    "lava_slab": sol((104, 88, 94), (146, 124, 122), 0.25),              # smooth worn tops and dressed stone
    "lava_dark": sol((60, 50, 60), (90, 76, 84), 0.3),
    "lava_glass": ("lava_sheen", dict(c0=(52, 40, 76), c1=(100, 78, 142), sheen=(176, 142, 226))),
    "lava_petal": sol((134, 26, 36), (190, 48, 42), 0.3), "lava_petal_mid": sol((206, 66, 38), (240, 112, 48), 0.3),
    "lava_petal_in": sol((240, 132, 48), (255, 184, 84), 0.3), "lava_leaf": sol((92, 42, 60), (140, 66, 74), 0.3),
    "lava_iron": sol((72, 72, 86), (118, 118, 132), 0.4), "lava_bronze": sol((176, 112, 54), (226, 164, 88), 0.4),
    "lava_wood": ("log", dict(c0=(98, 62, 48), c1=(154, 104, 76))),
})
B.FINISH["lava_lip"] = B.FINISH["lava_streak"] = dict(ao_amt=0.0, edge_amt=0.0)
B.FINISH["lava_glass"] = dict(ao_amt=0.3, edge_amt=0.0)
for _k in ("lava_basalt", "lava_top", "lava_ember", "lava_warm", "lava_slab", "lava_dark", "lava_petal", "lava_petal_mid", "lava_leaf", "lava_iron", "lava_bronze", "lava_wood"):
    B.FINISH[_k] = dict(edge_amt=0.0 if _k in ("lava_basalt", "lava_top") else 0.07, ao_amt=0.6)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def slab(s, at, size, key="lava_basalt", n=20, bev=0.9, taper=0.05, wob=0.05, yaw=0.0, tilt=(0.0, 0.0), p=3.4, kit=None, low=True, soft=False):
    """A broad smooth slab: soft irregular outline, rounded shoulders. `at` is the middle of its underside, tilt leans its top."""
    rng, (w, d, h) = s.rng, size
    f0, f1 = rng.uniform(0, TAU), rng.uniform(0, TAU)
    bev = min(bev, h * 0.45, w * 0.3, d * 0.3)
    C, S = math.cos(yaw), math.sin(yaw)

    def ring(ins, z, q):
        out = []
        for i in range(n):
            a = TAU * (i + 0.5) / n
            c, si = math.cos(a), math.sin(a)
            r = (abs(c) ** p + abs(si) ** p) ** (-1 / p) * (1 + wob * math.sin(2 * a + f0) + wob * 0.8 * math.sin(3 * a + f1))
            x, y = c * r * w / 2 * q, si * r * d / 2 * q
            L = math.hypot(x, y)
            x, y = x * (1 - ins / L), y * (1 - ins / L)
            zz = z + (tilt[0] * x + tilt[1] * y) * (z / h)
            out.append(V(at[0] + x * C - y * S, at[1] + x * S + y * C, at[2] + zz))
        return out
    q = 1 - taper
    rs = [ring(bev * 0.5, 0, 1.0), ring(0.0, bev * 0.6, 1.0)] if low else [ring(0.0, 0, 1.0)]
    rs += [ring(0.0, h - bev, q), ring(bev * 0.30, h - bev * 0.32, q), ring(bev * 1.05, h, q)]
    if soft:                                                 # rounder shoulders
        rs[-2:-1] = [ring(bev * 0.12, h - bev * 0.55, q), ring(bev * 0.48, h - bev * 0.16, q)]
    (kit or s.k).loft(rs, key)


def stack(s, x, y, w, d, h, n, key="lava_basalt", top="lava_top", shift=1.0, sides=18):
    """n broad slabs on one another, thick and thin, the upper ones smaller: how basalt weathers into terraces."""
    ts = [s.rng.uniform(0.9, 1.2) * (1.0 if i % 2 == 0 else 0.62) for i in range(n)]
    z = 0.0
    for i, t in enumerate(ts):
        t = t / sum(ts) * h
        q = 1.0 - 0.28 * i / max(1, n - 1) + (0.07 if i % 2 else 0)
        slab(s, (x + s.rng.uniform(-shift, shift) * (i > 0), y + 0.35 * i, max(0, z - 0.9 * (i > 0))), (w * q * s.rng.uniform(0.94, 1.08), d * q, t + 0.9 * (i > 0)),
             top if i == n - 1 or i % 2 else key, bev=2.2, yaw=s.rng.uniform(-0.2, 0.2), n=sides, wob=0.075, p=2.6, taper=0.12, soft=True,
             tilt=(s.rng.uniform(-0.10, 0.10), s.rng.uniform(-0.03, 0.05)), low=i > 0)
        z += t


def boulder(s, at, r, key="lava_basalt", n=16, m=8, yaw=0.0, kit=None, flat=0.35, wob=0.06, lean=(0.16, 0.0)):
    """One big, water-smooth stone, its lower part sunk below `at`."""
    k, f = kit or s.k, [s.rng.uniform(0, TAU) for _ in range(3)]
    rows = []
    for j in range(m + 1):
        e = -flat * math.pi / 2 + (1 + flat) * math.pi / 2 * j / m
        c, z = max(0.02, math.cos(e)) ** 0.62, math.copysign(abs(math.sin(e)) ** 0.8, e)
        row = []
        for i in range(n):
            a = TAU * i / n
            q = c * (1 + wob * math.sin(2 * a + f[0]) + wob * math.sin(3 * a + f[1] + z))
            row.append(V(at[0], at[1], at[2] + r[2] * z * (1 + 0.06 * math.sin(a + f[2]))) + Matrix.Rotation(yaw, 3, "Z") @ V(r[0] * (q * math.cos(a) + lean[0] * z), r[1] * (q * math.sin(a) + lean[1] * z), 0))
        rows.append(row)
    k.loft(rows, key)


class Curve:
    """A smooth line through points of any dimension, by length: c(t), t from 0 to 1."""

    def __init__(self, pts, sub=8):
        P = [tuple(map(float, p)) for p in pts]
        n, D, out = len(P), len(P[0]), []
        for i in range(n - 1):
            a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n - 1)]
            for j in range(sub):
                t = j / sub
                out.append([0.5 * (2 * b[m] + (c[m] - a[m]) * t + (2 * a[m] - 5 * b[m] + 4 * c[m] - d[m]) * t * t + (3 * b[m] - a[m] - 3 * c[m] + d[m]) * t ** 3) for m in range(D)])
        self.p = out + [list(P[-1])]
        self.l = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.l.append(self.l[-1] + math.dist(a, b))
        self.length = self.l[-1]

    def __call__(self, t):
        x = min(max(t, 0.0), 1.0) * self.length
        i = 0
        while i < len(self.l) - 2 and self.l[i + 1] < x:
            i += 1
        q = (x - self.l[i]) / max(1e-9, self.l[i + 1] - self.l[i])
        return [a + (b - a) * q for a, b in zip(self.p[i], self.p[i + 1])]


def lerp(tab, t):
    """Smooth value from a table of (t, value)."""
    for (a, x), (b, y) in zip(tab, tab[1:]):
        if t <= b:
            q = min(1, max(0, (t - a) / (b - a)))
            return x + (y - x) * q * q * (3 - 2 * q)
    return tab[-1][1]


class Flow:
    """A stream lying on a surface S(a, b): its middle runs along `path` (a, b), its half width is `half` [(t, w)]. S may be any smooth shape."""

    def __init__(self, S, path, half, crown=0.6, ends=(True, True), out=None, eps=0.03):
        self.S, self.c, self.half, self.crown, self.ends = S, Curve(path), half, crown, ends
        self.f, self.eps = 1.0, eps
        if out is not None:                                  # which side of the surface is the outside
            a, b = self.c(0.6)
            self.f = math.copysign(1.0, (S(a + 0.03, b) - S(a - 0.03, b)).cross(S(a, b + 0.03) - S(a, b - 0.03)).dot(Vector(out)))
        n = 40
        P = [S(*self.c(i / n)) for i in range(n + 1)]
        self.len = sum((b - a).length for a, b in zip(P, P[1:]))

    def w(self, t):
        w = lerp(self.half, t)
        for on, d in ((self.ends[0], t * self.len), (self.ends[1], (1 - t) * self.len)):
            if on and d < w:
                w *= math.sqrt(max(0.004, 1 - (1 - d / w) ** 2))
        return w

    def at(self, u, t, lift=0.0, w=None):
        """The point u (-1 to 1) across the stream, on the surface, raised by lift. Returns (point, normal)."""
        a, b = self.c(t)
        a0, b0 = self.c(t - 0.01)
        a1, b1 = self.c(t + 0.01)
        S, e = self.S, self.eps
        Sa, Sb = (S(a + e, b) - S(a - e, b)) / (2 * e), (S(a, b + e) - S(a, b - e)) / (2 * e)
        n = Sa.cross(Sb).normalized() * self.f
        side = (Sa * (a1 - a0) + Sb * (b1 - b0)).cross(n).normalized() * (u * (self.w(t) if w is None else w))
        aa, ab, bb, x, y = Sa.dot(Sa), Sa.dot(Sb), Sb.dot(Sb), Sa.dot(side), Sb.dot(side)
        D = aa * bb - ab * ab
        a, b = a + (x * bb - y * ab) / D, b + (y * aa - x * ab) / D
        n = (S(a + e, b) - S(a - e, b)).cross(S(a, b + e) - S(a, b - e)).normalized() * self.f
        return S(a, b) + n * lift, n

    def top(self, u, t):
        return self.at(u, t, self.crown * (1 - 0.92 * u * u))

    def ts(self, n, t0=0.0, t1=1.0):
        out = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
        q = 1.0 / n
        if self.ends[0]:
            out[1:1] = [q * 0.08, q * 0.3, q * 0.6]
        if self.ends[1]:
            out[-1:-1] = [1 - q * 0.6, 1 - q * 0.3, 1 - q * 0.08]
        return out

    def build(self, k, key=LAVA, n=20, m=6, deep=0.5):
        rows, self.mesh = [], []
        for t in self.ts(n):
            self.mesh.append((t, [self.top(-1 + 2 * i / m, t)[0] for i in range(m + 1)]))
            rows.append([self.top(-1 + 2 * i / m, t)[0] for i in range(m + 1)] + [self.at(0.94, t, -deep)[0], self.at(-0.94, t, -deep)[0]])
        k.loft(rows, key)
        return self

    def edge(self, k, more=0.7, key="lava_lip", rise=0.22, n=20, deep=0.6):
        """The dark warm lip beside the lava, showing `more` studs on each side."""
        rows = []
        for t in self.ts(n):
            w = self.w(t) + more
            rows.append([self.at(u, t, z, w)[0] for u, z in ((-1.0, -0.1), (-0.95, rise * 0.8), (-0.8, rise), (0.8, rise), (0.95, rise * 0.8), (1.0, -0.1), (0.9, -deep), (-0.9, -deep))])
        k.loft(rows, key)

    def on(self, u, t):
        """The point (u, t) on the stream as built, flat between its rows and columns."""
        M = self.mesh
        i = next((i for i in range(len(M) - 1) if t <= M[i + 1][0]), len(M) - 2)
        q = (t - M[i][0]) / max(1e-9, M[i + 1][0] - M[i][0])
        m = len(M[0][1]) - 1
        x = min(max((u + 1) / 2, 0.0), 1.0) * m
        j = min(int(x), m - 1)
        A = lambda row: row[j].lerp(row[j + 1], x - j)
        return A(M[i][1]).lerp(A(M[i + 1][1]), q)

    def streak(self, k, us, t0, t1, hw=0.4, key=GOLD, n=12, lift=0.16):
        """A long bright streak on the lava, tapering to both ends. us = [(q, u)]: where across the stream it runs."""
        ts = sorted({t0, t1, t0 + (t1 - t0) * 0.03, t0 + (t1 - t0) * 0.97} | {t for t, _ in self.mesh if t0 < t < t1})
        rows = []
        for t in ts:
            q = (t - t0) / (t1 - t0)
            w = max(0.03, hw * math.sin(math.pi * min(1, max(0, q))) ** 0.6)
            u, W = lerp(us, q), max(0.2, self.w(t))
            nn = self.top(u, t)[1]
            rows.append([self.on(u + d * w / W, t) + nn * (z * lift + 0.03) for d, z in ((-1, 0.0), (-0.5, 0.8), (0.5, 0.8), (1, 0.0), (0, -1.5))])
        k.loft(rows, key)


FLAT = lambda a, b: V(a, b, 0)


def lantern(k, g, at, q=1.0, ribs=4):
    """Lava glass between bronze ribs, under a stone hat. About 4.4 q high."""
    x, y, z = at
    k.lathe([(0.9 * q, 0), (1.25 * q, 0.25 * q), (1.25 * q, 0.5 * q), (0.8 * q, 0.7 * q)], 12, "lava_bronze", at=at)
    g.lathe([(0.45 * q, 0.6 * q), (1.0 * q, 1.0 * q), (1.28 * q, 1.7 * q), (1.12 * q, 2.4 * q), (0.7 * q, 2.95 * q), (0.4 * q, 3.2 * q)], 12, LAVA, at=at)
    for i in range(ribs):
        a = TAU * (i + 0.5) / ribs
        k.tube([V(x, y, z) + polar(a, r * q, h * q) for r, h in ((1.12, 0.35), (1.42, 1.0), (1.56, 1.75), (1.36, 2.5), (0.86, 3.2))], 0.13 * q, "lava_bronze", 4)
    k.lathe([(0.9 * q, 3.0 * q), (1.45 * q, 3.05 * q), (1.45 * q, 3.3 * q), (0.95 * q, 3.75 * q), (0.45 * q, 4.05 * q), (0, 4.4 * q)], 12, "lava_dark", at=at)


# ---------------------------------------------------------------------------
# Flat lava on the floor
# ---------------------------------------------------------------------------

RIVER_W, BANK = 3.3, 1.5                                     # half the lava's width and the bank beside it, the same at every piece's ends


def river(s, path, half, streaks, stones, bank=BANK, n=26, H=0.44):
    """A walk-over stream: stone bank, lava a little lower, long gold streaks. Never above 0.5. The pieces are open at both ends, all
    RIVER_W wide there, so that Zone8.luau can lay them end to end (its RIVER table has their ends); the lava runs a little past the bank."""
    c = Curve(path)
    P = [Vector(c(i / n)) for i in range(n + 1)]
    D = [(P[min(i + 1, n)] - P[max(i - 1, 0)]).normalized() for i in range(n + 1)]
    W = [lerp(half, i / n) for i in range(n + 1)]
    f = s.rng.uniform(0, TAU)
    m = 7                                                    # points round each end

    def ring(off, z):
        L, R, E0, E1 = [], [], [], []
        for i in range(n + 1):
            nn = Vector((-D[i].y, D[i].x))
            L.append(P[i] + nn * (W[i] + off))
            R.append(P[i] - nn * (W[i] + off))
        for i in range(1, m):
            a = math.pi * i / m
            for E, j, e in ((E1, n, 1), (E0, 0, -1)):
                nn = Vector((-D[j].y, D[j].x))
                E.append(P[j] + (nn * math.cos(a) * e + D[j] * math.sin(a) * e) * (W[j] + off))
        return [V(p.x, p.y, z) for p in L + E1 + R[::-1] + E0]
    k, g = s.k, s.part("GlowLava")
    for e in (-1, 1):                                        # the two banks
        rows = []
        for i in range(n + 1):
            t = i / n
            nn, q = Vector((-D[i].y, D[i].x)) * e, min(1, 5 * t, 5 - 5 * t)
            p = P[i] + D[i] * (0.35 if i == n else -0.35 if i == 0 else 0)
            more = 0.35 * q * (0.6 * math.sin(t * 9 + f + e) + 0.4 * math.sin(t * 16 + 2 * f))
            rows.append([V(*(p + nn * (W[i] + off + r * more)), z) for off, z, r in
                         ((bank, 0, 1), (bank * 0.88, H * 0.66, 1), (bank * 0.62, H, 0.7), (bank * 0.2, H, 0.15), (-0.10, H * 0.62, 0), (-0.30, 0.0, 0))])
        k.loft(rows, "lava_slab")
    g.loft([ring(0.0, 0.05), ring(-0.05, 0.22), ring(-0.7, 0.30), ring(-1.5, 0.335)], LAVA)
    fl = Flow(FLAT, path, half, crown=0.0, ends=(False, False))
    fl.top = lambda u, t: (fl.at(u, t)[0] + V(0, 0, 0.33), V(0, 0, 1))
    fl.mesh = [(i / n, [fl.top(-1 + j, i / n)[0] for j in range(3)]) for i in range(n + 1)]
    y = s.part("GlowGold")
    for us, t0, t1, hw in streaks:
        fl.streak(y, us, t0, t1, hw, lift=0.15, n=16)
    for t, side, w, d, yaw in stones:                         # broad flat stones let into the bank
        p, _ = fl.at(side, t, 0, fl.w(t) + bank * 0.95)
        slab(s, (p.x, p.y, 0), (w, d, 0.49), "lava_basalt", bev=0.2, yaw=yaw, n=16, wob=0.08, low=False, p=2.6)


def river_a(s):
    """46 long, bowed 5 to one side; its ends run straight on."""
    river(s, [(-23 + 46 * i / 8, 2.5 * (1 - math.cos(TAU * i / 8)) - 2.5) for i in range(9)], [(0, RIVER_W), (0.28, 3.7), (0.5, 3.0), (0.75, 3.6), (1, RIVER_W)],
          [([(0, 0.25), (0.5, -0.35), (1, 0.1)], 0.03, 0.46, 0.34), ([(0, -0.4), (0.5, 0.35), (1, 0.35)], 0.36, 0.80, 0.40), ([(0, -0.3), (1, -0.1)], 0.66, 0.98, 0.32)],
          [(0.18, 1.0, 5.2, 3.0, 0.4), (0.80, -1.0, 5.4, 3.0, -0.4)])


BEND_R, BEND = 30.0, math.radians(48)


def river_b(s):
    """A bend: a piece of a circle, turning left by BEND."""
    arc = [(BEND_R * math.sin(BEND * q), BEND_R * (1 - math.cos(BEND * q))) for q in [i / 8 - 0.5 for i in range(9)]]
    river(s, arc, [(0, RIVER_W), (0.5, 3.8), (1, RIVER_W)],
          [([(0, -0.2), (0.6, 0.35), (1, 0.0)], 0.02, 0.56, 0.38), ([(0, -0.45), (0.5, -0.2), (1, 0.3)], 0.42, 0.97, 0.42)], [(0.5, -1.0, 5.6, 3.2, 0.0)], n=20)


def oval(cx, cy, rx, ry, wob=0.04, f=0.0, p=2.3, n=36):
    """A calm, not quite regular pool outline: ring(offset, z)."""
    def ring(off, z, more=0.0):
        out = []
        for i in range(n):
            a = TAU * i / n
            c, si = math.cos(a), math.sin(a)
            r = (abs(c) ** p + abs(si) ** p) ** (-1 / p) * (1 + wob * math.sin(2 * a + f) + wob * math.sin(3 * a + 2 * f))
            o = off + more * (math.sin(3 * a + f) + 0.6 * math.sin(5 * a))
            x, y = c * r * rx, si * r * ry
            L = math.hypot(x, y)
            out.append(V(cx + x * (1 + o / L), cy + y * (1 + o / L), z))
        return out
    return ring


def swirl(k, pts, z, hw, key=GOLD, n=16, lift=0.18):
    """A long flat streak on a pool, through (x, y) points."""
    fl = Flow(FLAT, pts, [(0, hw), (1, hw)], crown=0.0, ends=(False, False))
    rows = []
    for i in range(n + 1):
        q = i / n
        w = max(0.03, hw * math.sin(math.pi * q) ** 0.6)
        rows.append([fl.at(d, q, 0, w)[0] + V(0, 0, z + h * lift) for d, h in ((-1, 0), (-0.5, 0.8), (0.5, 0.8), (1, 0), (0, -1.5))])
    k.loft(rows, key)


def dip(ring, z, x, half):
    """The front of a rim brought down to height z round x, `half` to each side: the lava goes through there."""
    return [V(p.x, p.y, p.z + (min(p.z, z) - p.z) * math.exp(-((p.x - x) / (half * 1.12)) ** 8)) if p.y < 0 else p for p in ring]


def lavapool(s):
    """A pool level with the rivers, open at the front for one to run into."""
    k, g, y = s.k, s.part("GlowLava"), s.part("GlowGold")
    r = oval(0, 0, 8.9, 8.1, f=1.0)
    k.loft([dip(q, 0.10, 0, 3.3) for q in (r(2.1, 0, 0.16), r(1.95, 0.45, 0.16), r(1.4, 0.72, 0.12), r(0.5, 0.76, 0.05), r(0.0, 0.55), r(-0.2, 0.05))], "lava_slab", caps=False)
    g.loft([r(0.1, 0.05), r(0.05, 0.22), r(-1.0, 0.31), r(-2.6, 0.345)], LAVA)
    for a, w, d, h in ((0.5, 6.4, 3.0, 1.6), (2.5, 7.0, 3.2, 2.0), (3.9, 5.6, 2.8, 1.55), (5.6, 5.8, 2.8, 1.7)):   # four broad rim stones
        p = polar(a, 9.8)
        slab(s, (p.x, p.y * 0.92, 0), (w, d, h), "lava_top", bev=0.6, yaw=a + math.pi / 2, wob=0.06, p=2.8, low=False)
    boulder(s, (2.0, 2.2, 0.5), (3.5, 2.9, 3.3), yaw=0.4, flat=0.1)
    swirl(y, [(-6.6, 1.6), (-5.0, -3.0), (-0.4, -5.4), (4.6, -4.2)], 0.345, 0.42)
    swirl(y, [(-4.0, 3.6), (-2.6, 0.2), (0.6, -2.0), (4.2, -1.8), (6.6, 0.8)], 0.345, 0.36)
    swirl(y, [(-3.6, 5.4), (0.0, 6.4), (3.6, 5.9)], 0.33, 0.3)


# ---------------------------------------------------------------------------
# Falls
# ---------------------------------------------------------------------------

def cascade(s, x, prof, half, back, sway=0.5, crown=0.7, lip=0.8, key="lava_basalt", n=26, streaks=(), wide=2.2, ends=(False, False)):
    """Lava down a stepped bed: rock from the profile [(y, z)] back to y = back, a warm lip, the stream, streaks."""
    c = Curve(prof)
    S = lambda a, t: V(a, *c(t / c.length))
    L = c.length
    k, g = s.k, s.part("GlowLava")
    W = max(w for _, w in half) + wide
    rows = []
    for i in range(n + 1):
        yy, z = c(i / n)
        w = lerp(half, i / n) + wide
        rows.append([V(x - w, back, z), V(x - w, yy + 0.7, z - 0.2), V(x - w + 0.8, yy, z), V(x + w - 0.8, yy, z), V(x + w, yy + 0.7, z - 0.2), V(x + w, back, z)])
    k.loft(rows, key)
    fl = Flow(S, [(x + sway * math.sin(i * 1.1), L * i / 6) for i in range(7)], half, crown, ends, (0, -1, 0.2))
    fl.edge(k, lip, n=n)
    fl.build(g, n=n)
    y = s.part("GlowGold") if streaks else None
    for us, t0, t1, hw in streaks:
        fl.streak(y, us, t0, t1, hw, n=18, lift=0.22)
    return fl


def lavafalls(s):
    """The landmark: three broad falls down a basalt stair into one glowing pool. Stands with its back to the wall."""
    k, g, y = s.k, s.part("GlowLava"), s.part("GlowGold")
    # the cliff: broad terraces, highest beside the middle fall
    for a in ((-13.6, 7.2, 19, 11.5, 59, 5), (13.8, 7.6, 18.5, 11, 53, 5), (-25.4, 6.8, 14, 11.5, 43, 4), (25.2, 7.0, 14, 11, 35, 3),
              (-10.2, 0.6, 8.4, 9, 36.5, 3), (10.2, 0.6, 8.6, 9, 31, 3), (-27.0, -0.8, 9, 9.5, 22, 3), (26.8, -0.8, 9, 9.5, 16, 2),
              (-11.0, -4.8, 7.0, 6.6, 15.6, 2), (11.2, -4.8, 7.0, 6.6, 12.4, 2)):
        stack(s, *a)
    cascade(s, 0, [(12, 51.0), (7, 51.0), (3.6, 50.0), (2.6, 46.5), (2.2, 41.5), (1.6, 37.2), (-0.2, 35.2), (-2.0, 34.0), (-2.8, 30.5), (-3.1, 25.0), (-3.7, 19.8), (-5.2, 17.8), (-6.8, 16.6), (-7.5, 13.2), (-7.8, 7.0), (-8.4, -1.2)],
            [(0, 4.6), (0.2, 4.3), (0.42, 5.4), (0.62, 5.2), (0.75, 6.6), (1, 7.4)], 12, crown=0.9, n=34,
            streaks=(([(0, -0.45), (0.5, -0.6), (1, -0.35)], 0.10, 0.62, 0.62), ([(0, 0.1), (0.3, -0.12), (0.62, 0.05), (1, 0.2)], 0.12, 0.95, 0.75), ([(0, 0.72), (0.5, 0.62), (1, 0.62)], 0.20, 0.90, 0.5), ([(0, -0.7), (1, -0.45)], 0.66, 0.98, 0.6)))
    cascade(s, -19.0, [(12, 34.5), (6, 34.5), (2.6, 33.6), (1.4, 30.0), (0.9, 24.0), (0.2, 18.6), (-1.6, 16.6), (-3.4, 15.4), (-4.2, 12.0), (-4.6, 6.0), (-5.2, -1.2)],
            [(0, 3.0), (0.35, 2.9), (0.6, 3.9), (1, 4.4)], 12, sway=0.4,
            streaks=(([(0, -0.35), (0.6, -0.1), (1, -0.4)], 0.14, 0.92, 0.5), ([(0, 0.5), (1, 0.45)], 0.42, 0.97, 0.42)))
    cascade(s, 19.0, [(12, 26.5), (6, 26.5), (2.6, 25.6), (1.4, 22.0), (0.9, 17.0), (0.0, 12.8), (-1.8, 11.0), (-3.6, 9.8), (-4.4, 7.0), (-5.2, -1.2)],
            [(0, 3.2), (0.35, 3.1), (0.6, 4.0), (1, 4.6)], 12, sway=0.4,
            streaks=(([(0, 0.35), (0.6, 0.05), (1, 0.4)], 0.16, 0.92, 0.5), ([(0, -0.5), (1, -0.5)], 0.48, 0.97, 0.4)))
    # the pool
    r = oval(0, -8.0, 25.4, 5.4, 0.02, 0.6, p=3.0, n=44)
    k.loft([dip(q, 1.02, 0.4, 4.6) for q in (r(2.3, 0, 0.16), r(2.15, 1.2, 0.16), r(1.5, 1.8, 0.12), r(0.6, 1.85, 0.05), r(0.0, 1.4), r(-0.3, 0.1))], "lava_slab", caps=False)
    c = Curve([(-11.6, 1.08), (-13.2, 1.16), (-14.8, 1.14), (-15.8, 0.80), (-16.7, 0.36), (-18.6, 0.22)])       # over the rim, into the first river
    fl = Flow(lambda a, t: V(a, *c(t / c.length)), [(0.4, c.length * i / 4) for i in range(5)], [(0, 3.2), (1, RIVER_W)], 0.22, (False, False), (0, -0.4, 1))
    fl.build(g, n=9, m=4, deep=1.0)
    g.loft([r(0.1, 0.1), r(0.05, 1.0), r(-0.9, 1.14), r(-2.0, 1.2)], LAVA)
    for x, yy, w, d, h, yaw in ((-22.5, -13.4, 9, 4.0, 2.6, -0.25), (-7.9, -14.8, 8.5, 3.4, 2.2, 0.05), (9.2, -14.6, 9.5, 3.6, 2.7, -0.04), (23.4, -13.0, 8, 4.0, 3.4, 0.35)):
        slab(s, (x, yy, 0), (w, d, h), "lava_top", bev=0.9, yaw=yaw, low=False, p=2.8)
    boulder(s, (13.4, -8.4, 0.8), (3.0, 2.2, 3.0), flat=0.1)
    for x, w, yy in ((0, 9.4, -9.6), (-19, 5.6, -6.7), (19, 5.8, -6.7)):                     # light spreading at the foot of each fall
        swirl(y, [(x - w, yy + 0.7), (x - w * 0.4, yy - 0.6), (x + w * 0.4, yy - 0.6), (x + w, yy + 0.7)], 1.17, 0.4)
    swirl(y, [(-22, -9.4), (-14, -11.5), (-6, -11.2), (3, -12.0)], 1.18, 0.36)
    swirl(y, [(7, -11.7), (12, -11.2), (17, -11.4), (22, -9.2)], 1.18, 0.34)
    s.weight = 0.42


def lavacascade(s):
    """A small fall for beside the walls: one stream over two ledges into a stone basin."""
    k, g, y = s.k, s.part("GlowLava"), s.part("GlowGold")
    for a in ((-6.4, 3.0, 7.6, 7.4, 17.4, 3), (6.2, 3.2, 7.4, 7.2, 14.2, 3), (-6.6, -1.8, 5.4, 5.4, 8.2, 2), (6.6, -1.6, 5.2, 5.4, 5.6, 2)):
        stack(s, *a, sides=16)
    slab(s, (0, 6.2, 0), (10.4, 4.6, 15.4), "lava_top", bev=1.4, wob=0.05, n=18, low=False, p=2.8, taper=0.1)       # the stone it springs from
    cascade(s, 0, [(6.4, 13.6), (3.4, 13.6), (1.6, 12.8), (1.0, 10.6), (0.4, 8.2), (-1.0, 7.0), (-2.2, 6.0), (-2.8, 3.8), (-3.2, -0.8)], [(0, 2.0), (0.45, 2.3), (0.7, 2.9), (1, 3.3)], 6.4, sway=0.35, crown=0.5, lip=0.55, n=18, wide=1.4,
            streaks=(([(0, -0.3), (0.5, 0.1), (1, -0.3)], 0.2, 0.96, 0.36),))
    r = oval(0, -5.0, 5.8, 3.1, 0.02, 0.6, p=2.5, n=28)
    k.loft([r(1.4, 0, 0.1), r(1.3, 0.8, 0.1), r(0.9, 1.2, 0.06), r(0.3, 1.2), r(0.0, 0.8), r(-0.2, 0.1)], "lava_slab", caps=False)
    g.loft([r(0.1, 0.1), r(0.05, 0.66), r(-0.8, 0.78)], LAVA)
    swirl(y, [(-4.4, -5.4), (-1.0, -6.9), (3.8, -6.0)], 0.78, 0.26, n=10)
    slab(s, (-6.0, -6.4, 0), (4.4, 2.6, 2.0), "lava_top", bev=0.7, yaw=-0.5, low=False, n=16)
    slab(s, (6.0, -7.0, 0), (3.8, 2.4, 1.6), "lava_top", bev=0.6, yaw=0.5, low=False, n=16)


# ---------------------------------------------------------------------------
# Big shapes
# ---------------------------------------------------------------------------

def stonebridge(s):
    """A low bridge, 26 long and 10 wide, for a river that runs under it from front to back."""
    k, g = s.k, s.part("GlowLava")
    top = lambda x: 0.35 + 3.3 * (0.5 + 0.5 * math.cos(math.pi * min(1, abs(x) / 13.0)))
    under = lambda x: max(0.0, 2.35 * math.sqrt(max(0.0, 1 - (x / 7.6) ** 2)))
    xs = [-13, -11, -9, -7.6, -7.3, -6.4, -4.8, -2.6, 0, 2.6, 4.8, 6.4, 7.3, 7.6, 9, 11, 13]
    k.loft([[V(x, -4.7, under(x)), V(x, -4.7, top(x)), V(x, 4.7, top(x)), V(x, 4.7, under(x))] for x in xs], "lava_basalt")
    n = 9                                                    # broad paving slabs, one row
    for i in range(n):
        x = -11.6 + 23.2 * i / (n - 1)
        a = math.atan((top(x + 0.5) - top(x - 0.5)))
        k.box((2.72, 7.9, 0.5), (0, 0, 0.12), "lava_slab" if i % 2 else "lava_warm", 0.16, M=T_((x, 0, top(x))) @ R_(-a, 4, "Y"))
    for e in (-1, 1):
        rows = []                                            # the side wall
        for x in [-12.4 + 24.8 * i / 10 for i in range(11)]:
            z = top(x)
            rows.append([V(x, e * 5.0 + yy, z + zz) for yy, zz in ((-0.6, -0.5), (-0.6, 1.5), (-0.42, 1.75), (0.42, 1.75), (0.6, 1.5), (0.6, -0.5))])
        k.loft(rows, "lava_basalt")
        rows = []                                            # one long rounded coping
        for x in [-11.4 + 22.8 * i / 10 for i in range(11)]:
            rows.append([V(x, e * 5.0 + yy, top(x) + zz) for yy, zz in ((-0.86, 1.62), (-0.86, 1.98), (-0.55, 2.24), (0.55, 2.24), (0.86, 1.98), (0.86, 1.62))])
        k.loft(rows, "lava_slab")
        for i in range(7):                                   # arch stones
            a = math.pi * (i + 0.5) / 7
            pr = []
            for da, q in ((-0.205, 1.0), (0.205, 1.0), (0.205, 1.0 + 1.15), (-0.205, 1.0 + 1.15)):
                b, o = a + da, q - 1
                pr.append((math.cos(b) * (7.5 + o * 0.95), max(0.02, math.sin(b) * (2.3 + o * 0.8))))
            k.prism(pr, e * 5.02, e * 5.72 if i != 3 else e * 5.95, "lava_warm", axis="Y", bevel=0.12)
        for x in (-12.4, 12.4):
            slab(s, (x, e * 5.0, 0), (2.5, 2.5, 3.6), "lava_basalt", bev=0.4, n=12, wob=0.0, p=5)
            slab(s, (x, e * 5.0, 3.35), (3.0, 3.0, 0.8), "lava_slab", bev=0.3, n=12, wob=0.0, p=5)
            if x * e > 0:
                lantern(k, g, (x, e * 5.0, 4.1), 0.85)
            else:
                slab(s, (x, e * 5.0, 4.0), (2.0, 2.0, 0.9), "lava_slab", bev=0.45, n=12, wob=0.0, p=4)


def basaltsteps(s):
    """Broad slab terraces to climb, one of them still warm."""
    for (x, y, z), (w, d, h), kk, yaw in (((0.4, 0.4, 0), (24, 16.5, 3.1), "lava_top", 0.05), ((-1.6, 1.6, 2.6), (17.6, 11.6, 1.5), "lava_ember", -0.05), ((-1.2, 1.6, 3.7), (19.2, 12.8, 3.3), "lava_top", -0.10),
                                        ((2.0, 2.4, 6.5), (13.4, 9.6, 3.6), "lava_top", 0.18), ((-0.4, 3.0, 9.6), (8.4, 6.8, 4.4), "lava_top", -0.15)):
        slab(s, (x, y, z), (w, d, h), kk, n=26, bev=1.0, yaw=yaw, wob=0.06, taper=0.05, p=2.9, low=z > 0)
    slab(s, (-8.0, -6.4, 0), (7.0, 4.6, 1.7), "lava_top", yaw=0.3, bev=0.7, low=False)
    slab(s, (8.0, -5.0, 2.6), (5.4, 4.2, 1.9), "lava_top", yaw=-0.4, bev=0.7)
    boulder(s, (10.6, -7.0, 0.3), (2.6, 2.2, 2.2), flat=0.1)


def volcanocone(s):
    """A friendly small volcano: broad folds, a filled bowl of light, one ribbon down the front into a puddle."""
    k, g, y = s.k, s.part("GlowLava"), s.part("GlowGold")
    H = 25.0
    prof = [(0, 14.4), (3.4, 12.9), (5.0, 11.0), (8, 10.0), (11.6, 9.1), (13.2, 7.6), (17, 6.9), (20.6, 6.3), (22.0, 5.5), (H, 5.1)]

    def R(a, z):
        q = z / H
        r = next(r0 + (r1 - r0) * (z - z0) / (z1 - z0) for (z0, r0), (z1, r1) in zip(prof, prof[1:]) if z <= z1 or z1 == H)
        fold = 0.115 * math.cos(5 * a + 0.55 * math.sin(q * 5) + math.pi / 2) + 0.035 * math.sin(3 * a + 1)
        return r * (1 + fold * (1 - 0.65 * q))

    def notch(a):                                            # the rim dips where the lava leaves
        d = (a + math.pi / 2 + math.pi) % TAU - math.pi
        return -1.5 * math.exp(-(d / 0.42) ** 2)

    def S(a, z):                                             # the slope, a in studs round the cone; above 23 it bends in over the lip
        a, th = a / 9, max(0, min(3.4, z - 23)) / 3 * math.pi / 2
        z = max(0, min(23, z))
        return polar(a, R(a, z) - 2.4 * (1 - math.cos(th)), z + 1.3 * math.sin(th))
    n = 40
    rows = [[polar(TAU * i / n, R(TAU * i / n, z), z) for i in range(n)] for z in (0, 1.7, 3.0, 4.2, 5.4, 8, 10.8, 12.2, 13.6, 17, 20.0, 21.2, 22.6)]
    for q, dz in ((1.0, -0.9), (0.95, -0.2), (0.84, 0.0), (0.72, -0.4), (0.66, -1.6)):
        rows.append([polar(TAU * i / n, R(TAU * i / n, H) * q, H + dz + notch(TAU * i / n)) for i in range(n)])
    k.loft(rows, "lava_basalt")
    g.loft([[polar(TAU * i / 24, 5.1 * q, z + dip * notch(TAU * i / 24)) for i in range(24)] for q, z, dip in ((0.86, 22.8, 0.4), (0.85, 24.72, 0.8), (0.5, 24.95, 0.25), (0.1, 25.05, 0))], LAVA)
    a0 = -math.pi / 2 * 9
    fl = Flow(S, [(a0, 26), (a0, 23.2), (a0 + 0.2, 20.4), (a0 + 1.3, 16), (a0 - 0.4, 10.5), (a0 - 1.0, 6), (a0 + 0.2, 2.4), (a0 + 0.3, 0.1)], [(0, 1.7), (0.12, 1.45), (0.35, 1.35), (0.7, 1.9), (1, 2.5)], 0.6, (False, False), eps=0.9)
    fl.edge(k, 0.6, n=30, rise=0.36)
    fl.build(g, n=30)
    fl.streak(y, [(0, 0.0), (0.4, 0.3), (0.8, -0.3), (1, 0.0)], 0.04, 0.95, 0.42, n=22, lift=0.2)
    r = oval(0.6, -13.6, 4.9, 3.2, 0.03, 1.2, n=26)
    k.loft([r(1.2, 0, 0.1), r(1.1, 0.5, 0.1), r(0.7, 0.8, 0.06), r(0.2, 0.8), r(-0.1, 0.1)], "lava_slab", caps=False)
    g.loft([r(0.0, 0.05), r(-0.02, 0.5), r(-0.8, 0.6)], LAVA)
    for x, yy, w, d, h, yaw in ((-9.6, -10.6, 7, 5, 3.4, 0.6), (10.6, -9.6, 6, 4.6, 2.6, -0.6), (13.2, 5.0, 5.6, 6.4, 4.0, 0.2), (-12.8, 6.4, 5.6, 6.0, 3.2, -0.3)):
        slab(s, (x, yy, 0), (w, d, h), "lava_top", yaw=yaw, bev=0.9, low=False)


def emberarch(s):
    """A natural arch over the trail, with one thin ribbon of lava down its right leg. Opening 27 wide, 24.6 high."""
    k, g = s.k, s.part("GlowLava")

    def C(t):                                                # t 0 (left foot) to 1 (right foot): a broad-shouldered curve
        a = math.pi * (1 - t)
        c, si = math.cos(a), max(0.0, math.sin(a))
        return V(18.9 * math.copysign(abs(c) ** 0.72, c), 0, 28.6 * si ** 0.72)
    cv = Curve([tuple(C(i / 40)) for i in range(41)], 1)
    wob = lambda t, f: 0.10 * math.sin(t * 17 + f) + 0.06 * math.sin(t * 31 + 2 * f)

    def S(t, p):
        t = min(max(t, 0.0), 1.0)
        c = V(*cv(t))
        d = (V(*cv(t + 0.02)) - V(*cv(t - 0.02))).normalized()
        nn = V(-d.z, 0, d.x)
        q = abs(2 * t - 1)
        h, dd = 3.7 + 1.6 * q ** 2.4, 4.4 + 1.5 * q ** 2
        co, si = math.cos(p), math.sin(p)
        pw = lambda v: math.copysign(abs(v) ** 0.72, v)
        out = 1 + wob(t, 0.6) if co > 0 else 1.0
        return c + nn * (h * pw(co) * out) + V(0, 1, 0) * (dd * (1 + wob(t, 2.0)) * pw(si))
    n = 27
    k.loft([[S(i / n, TAU * j / 16) for j in range(16)] for i in range(n + 1)], "lava_basalt")
    for e in (-1, 1):                                          # terraces at the feet, clear of the opening
        slab(s, (e * 22.0, 0.2 + (e > 0) * 2.0, 0), (9.6, 13.6 - (e > 0) * 3.6, 5.0), "lava_top", bev=1.2, yaw=0.0, wob=0.03, low=False, n=24)
        slab(s, (e * 22.2, 0.6 + (e > 0) * 1.8, 4.4), (8.6, 12.2 - (e > 0) * 3.4, 6.0 if e < 0 else 4.2), "lava_top", bev=1.2, yaw=e * 0.06, wob=0.03, n=22)
        slab(s, (e * 26.2, -4.6, 0), (6.4, 5.0, 2.6), "lava_top", yaw=e * 0.5, bev=0.9, low=False)
    slab(s, (-4.6, 0.2, 30.6), (17, 9.6, 3.4), "lava_top", bev=1.2, yaw=0.04, wob=0.05, n=22, tilt=(0.02, 0))   # capstones
    slab(s, (-7.4, 0.5, 33.4), (9.0, 7.0, 2.7), "lava_top", bev=1.0, yaw=-0.08, n=20)
    slab(s, (9.6, 0.3, 29.6), (9.0, 8.6, 2.8), "lava_top", bev=1.0, yaw=0.06, n=20, tilt=(-0.22, 0))
    def front(t, v):                                         # the front face: t along the arch, v across it (-1 inside, 1 outside)
        v = max(-0.98, min(0.98, v / 5))
        return S(t / 60, -math.pi / 2 + math.copysign(math.asin(abs(v) ** (1 / 0.72)), v))
    fl = Flow(front, [(60 * 0.63, 4.2), (60 * 0.68, 2.6), (60 * 0.745, 0.4), (60 * 0.80, -0.7), (60 * 0.86, 0.9), (60 * 0.925, 0.6), (60 * 0.99, 0.2)],
              [(0, 0.9), (0.4, 1.0), (0.75, 1.3), (1, 1.6)], 0.5, (True, False), (0, -1, 0))
    fl.edge(k, 0.5, n=24, rise=0.3)
    fl.build(g, n=24)
    r = oval(19.6, -8.0, 3.7, 2.1, 0.03, 0.7, n=24)          # a small puddle at the foot
    k.loft([r(1.1, 0, 0.1), r(1.0, 0.45, 0.1), r(0.6, 0.72, 0.05), r(0.15, 0.72), r(-0.1, 0.1)], "lava_slab", caps=False)
    g.loft([r(0.0, 0.05), r(-0.02, 0.45), r(-0.7, 0.55)], LAVA)
    s.weight = 0.95


def obsidianshards(s):
    """Four separate shards of dark volcanic glass."""
    k = s.k
    slab(s, (0.2, 0.2, 0), (11.4, 8.2, 1.2), "lava_top", bev=0.5, low=False, p=2.6)

    def shard(x, y, r, h, lean, yaw, sides=6):
        M = T_((x, y, 0.5)) @ R_(lean[0], 4, "Y") @ R_(lean[1], 4, "X") @ R_(yaw, 4, "Z")
        rad = [1.0, 0.86, 1.06, 0.92, 1.0, 0.84]
        ring = lambda q, z, tz=0.0: [M @ V(math.cos(TAU * i / sides) * r * q * rad[i], math.sin(TAU * i / sides) * r * q * rad[i] * 0.8, z + tz * math.cos(TAU * i / sides)) for i in range(sides)]
        k.loft([ring(0.78, -1.2), ring(1.0, h * 0.30), ring(0.80, h * 0.74, h * 0.05), ring(0.10, h)], "lava_glass", bevel=0.10)
    shard(-0.7, 0.9, 2.25, 15.4, (0.05, 0.02), 0.3)
    shard(3.3, -0.4, 1.65, 10.2, (0.26, 0.05), 1.0)
    shard(-3.9, -0.6, 1.45, 7.6, (-0.30, 0.06), 0.1)
    shard(0.9, -2.7, 1.15, 5.0, (0.10, 0.34), 0.7)


def petal(k, at, a, prof, half, key, thick=0.16, cup=0.25, n=10):
    """A thick smooth petal, out along angle a: prof [(r, z)], half widths [(t, w)], edges lifted by cup."""
    c, d, sd, o = Curve(prof), polar(a), polar(a + math.pi / 2), Vector(at)
    rows = []
    for i in range(n + 1):
        t = i / n
        r, z = c(t)
        r0, z0 = c(t - 0.02)
        r1, z1 = c(t + 0.02)
        nn = (d * -(z1 - z0) + UP * (r1 - r0)).normalized()
        w = max(0.04, lerp(half, t))
        p = o + d * r + UP * z
        th = thick * min(1, 0.35 + w)
        rows.append([p + sd * (w * u) + nn * (cup * w * u * u + th * q) for u, q in ((-1, 0), (-0.55, 0.8), (0, 1), (0.55, 0.8), (1, 0), (0.55, -0.9), (0, -1.2), (-0.55, -0.9))])
    k.loft(rows, key)


def firelily(s):
    """A plant that lives on warmth: broad leaves, two whorls of curved petals and a drop of light."""
    k, g = s.k, s.part("GlowLava")
    slab(s, (0, 0, 0), (4.2, 3.6, 0.7), "lava_top", bev=0.3, n=16, low=False, p=2.4)
    for i in range(4):
        petal(k, (0, 0, 0.45), i * TAU / 4 + 0.5, [(0.2, 0), (1.4, 1.3), (2.9, 1.5), (4.1, 0.5)], [(0, 0.3), (0.5, 0.95), (0.85, 0.5), (1, 0.03)], "lava_leaf", 0.18, 0.18, 8)
    k.lathe([(0.55, 0.4), (0.42, 1.4), (0.5, 2.1), (0.95, 2.7), (0.9, 3.0), (0, 3.1)], 12, "lava_leaf")
    for i in range(5):
        petal(k, (0, 0, 2.6), i * TAU / 5 - math.pi / 2, [(0.35, 0), (1.5, 0.7), (2.6, 1.9), (3.5, 2.1), (4.0, 1.5)], [(0, 0.45), (0.5, 1.2), (0.8, 0.85), (1, 0.03)], "lava_petal", 0.2, 0.28)
    for i in range(5):
        petal(k, (0, 0, 2.7), (i + 0.5) * TAU / 5 - math.pi / 2, [(0.3, 0), (1.15, 1.0), (1.55, 2.3), (2.1, 3.4)], [(0, 0.4), (0.5, 0.9), (0.8, 0.6), (1, 0.03)], "lava_petal_mid", 0.18, 0.3)
    g.lathe([(0.3, 2.9), (0.68, 3.4), (0.78, 4.0), (0.55, 4.8), (0.22, 5.7), (0, 6.2)], 12, LAVA)


# ---------------------------------------------------------------------------
# Made by the Agarthans
# ---------------------------------------------------------------------------

def magmaforge(s):
    """An old forge: lava runs out of the chimney's foot, over the hearth and down a stone channel to a little trough."""
    k, g = s.k, s.part("GlowLava")
    slab(s, (0, 0.4, 0), (16.4, 11.8, 0.8), "lava_slab", bev=0.35, n=28, wob=0.02, p=5, low=False)
    # hearth and chimney
    k.box((9.6, 5.2, 3.0), (-2.2, 2.4, 2.1), "lava_basalt", 0.4, seg=2)
    k.box((10.4, 5.9, 0.7), (-2.2, 2.4, 3.75), "lava_slab", 0.24, seg=2)
    rings = lambda y, dy, spec: [[V(-2.2 + sx * w, y + sy * d + dy * i, z) for sx, sy in ((-1, -0.7), (-0.8, -1), (0.8, -1), (1, -0.7), (1, 1), (-1, 1))] for i, (w, d, z) in enumerate(spec)]
    for e in (-1, 1):
        k.box((1.5, 4.4, 3.6), (-2.2 + e * 3.9, 2.9, 5.7), "lava_basalt", 0.3, seg=2)
    k.box((7.6, 1.2, 3.6), (-2.2, 4.6, 5.7), "lava_dark", 0.2)
    k.loft(rings(2.7, 0.0, ((4.9, 2.8, 7.3), (4.9, 2.8, 8.5), (4.6, 2.6, 8.8))), "lava_slab", bevel=0.14)
    k.loft(rings(3.0, 0.0, ((4.3, 2.3, 8.6), (3.2, 2.0, 10.6), (2.3, 1.75, 12.8), (2.0, 1.65, 16.4))), "lava_basalt")
    k.loft(rings(3.0, 0.0, ((2.5, 2.1, 16.0), (2.5, 2.1, 17.0), (2.2, 1.85, 17.3))), "lava_slab", bevel=0.12)
    k.loft(rings(3.0, 0.0, ((2.42, 1.98, 13.0), (2.38, 1.96, 13.8))), "lava_bronze", bevel=0.08)
    # the sign of the forge: a bronze diamond with a drop
    F = T_((-2.2, 0.82, 10.4)) @ R_(-0.20, 4, "X")
    k.prism([(0, -1.35), (1.0, 0), (0, 1.35), (-1.0, 0)], -0.32, 0.5, "lava_bronze", axis="Y", bevel=0.12, M=F)
    k.prism([(0, -0.8), (0.55, -0.1), (0, 0.85), (-0.55, -0.1)], -0.5, 0.3, "lava_petal_mid", axis="Y", bevel=0.08, M=F)
    # the lava: a bed on the hearth, over the front, along the channel
    prof = [(3.9, 4.42), (1.8, 4.42), (0.2, 4.32), (-0.75, 3.7), (-0.95, 2.6), (-1.3, 1.75), (-2.4, 1.5), (-4.6, 1.36)]
    c = Curve(prof)
    fl = Flow(lambda a, t: V(a, *c(t / c.length)), [(-2.2, 0), (-2.2, c.length * 0.5), (-2.2, c.length)], [(0, 2.4), (0.22, 2.2), (0.42, 1.05), (1, 0.95)], 0.22, (False, True), (0, -0.5, 1))
    fl.edge(k, 0.35, n=20, rise=0.12)
    fl.build(g, n=22, deep=0.3)
    for e in (-1, 1):
        k.box((0.8, 4.6, 1.5), (-2.2 + e * 1.65, -2.75, 1.4), "lava_basalt", 0.24, seg=2)
    k.box((4.1, 0.9, 1.5), (-2.2, -5.1, 1.4), "lava_basalt", 0.24, seg=2)
    k.box((2.9, 4.2, 0.62), (-2.2, -2.8, 0.95), "lava_dark", 0.05)
    # anvil on its block, hammer lying on it
    ax, ay = 5.0, -2.0
    slab(s, (ax, ay, 0.6), (3.2, 2.8, 1.7), "lava_warm", bev=0.4, n=18, wob=0.02)
    k.loft([[V(ax + sx * w, ay + sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((1.35, 0.95, 2.2), (1.25, 0.85, 2.6), (0.72, 0.55, 3.0), (0.72, 0.55, 3.5), (1.5, 0.85, 3.95), (1.6, 0.9, 4.7))], "lava_iron", bevel=0.08)
    k.lathe([(0.62, 0), (0.55, 0.7), (0.34, 1.5), (0.1, 2.0), (0, 2.02)], 12, "lava_iron", M=T_((ax + 1.45, ay, 4.28)) @ R_(math.pi / 2, 4, "Y") @ Matrix.Diagonal((0.62, 1.2, 1, 1)))
    H = T_((ax - 0.3, ay - 0.1, 5.18)) @ R_(0.55, 4, "Z")
    k.box((1.0, 1.9, 0.98), (0, 0, 0), "lava_bronze", 0.18, seg=2, M=H)
    k.tube([H @ V(0.4, 0, 0), H @ V(1.8, 0, -0.02), H @ V(3.4, 0, 0.0)], [0.2, 0.23, 0.27], "lava_wood", 8)
    # tool rail on the right cheek with tongs, and a quenching barrel of stone
    rx, ry = 5.5, 3.6
    for d in (-1.8, 1.8):
        k.box((0.6, 0.6, 6.6), (rx + d, ry, 3.9), "lava_wood", 0.12)
    k.box((4.9, 0.7, 0.6), (rx, ry, 7.0), "lava_wood", 0.14)
    x, yy = rx - 0.7, ry - 0.5
    for e in (-1, 1):                                         # tongs: two arms crossing at a pin
        k.tube(sm([V(x + e * 0.5, yy, 7.2), V(x + e * 0.42, yy - 0.1 * e, 5.0), V(x - e * 0.05, yy - 0.12 * e, 3.9), V(x - e * 0.6, yy - 0.12 * e, 3.1), V(x - e * 0.12, yy - 0.1 * e, 2.1)]), 0.16, "lava_iron", 6)
        k.tube([V(x + e * 0.5, yy + 0.4, 7.0), V(x + e * 0.5, yy - 0.3, 7.0)], 0.12, "lava_bronze", 6)
    k.cyl(0.26, 0.8, (x, yy - 0.4, 3.9), "lava_bronze", 10, "Y")
    k.tube([V(rx + 0.9, yy, 7.3), V(rx + 0.9, yy, 3.4)], 0.17, "lava_wood", 6)      # a long shovel
    k.box((1.3, 0.3, 1.7), (rx + 0.9, yy, 2.6), "lava_iron", 0.12)
    k.tube([V(rx + 0.9, yy + 0.5, 6.95), V(rx + 0.9, yy - 0.35, 6.95)], 0.12, "lava_bronze", 6)
    s.weight = 1.1


def lavalamp(s):
    """A carved post with a lantern of lava glass."""
    k, g = s.k, s.part("GlowLava")
    slab(s, (0, 0, 0), (4.2, 4.2, 0.9), "lava_basalt", bev=0.3, n=20, wob=0.02, p=3.4, low=False)
    sq = lambda w, z, c=0.72: [V(sx * w, sy * w, z) for sx, sy in ((-1, -c), (-c, -1), (c, -1), (1, -c), (1, c), (c, 1), (-c, 1), (-1, c))]
    k.loft([sq(1.35, 0.7), sq(1.3, 1.5), sq(1.0, 1.9)], "lava_slab")
    k.loft([sq(0.98, 1.7), sq(0.80, 3.4), sq(0.86, 4.9)], "lava_basalt")
    k.loft([sq(1.0, 4.5), sq(1.04, 4.75), sq(1.0, 5.0)], "lava_bronze")
    k.loft([sq(0.86, 4.9), sq(1.2, 5.4), sq(1.45, 5.7), sq(1.4, 6.0)], "lava_slab")
    for i in range(4):                                       # one carved flame on each side
        M = R_(i * math.pi / 2, 4, "Z") @ T_((0, -0.80, 3.1))
        k.prism([(0, -0.95), (0.42, -0.35), (0.34, 0.15), (0, 1.15), (-0.34, 0.15), (-0.42, -0.35)], -0.2, 0.2, "lava_bronze", axis="Y", bevel=0.07, M=M)
    lantern(k, g, (0, 0, 5.9), 1.0)


# ---------------------------------------------------------------------------
# Ceiling and floor
# ---------------------------------------------------------------------------

def hangingbasalt(s):
    """Four long smooth stones from the ceiling. The flat top (z = 22) goes into the rock."""
    k, g = s.k, s.part("GlowLava")
    slab(s, (-0.4, -0.2, 20.7), (12.6, 7.4, 1.3), "lava_basalt", bev=0.5, n=22, p=2.3, wob=0.08, taper=-0.05)

    def shape(x, y, r, L, lean, f):
        def S(a, z):
            q = min(1, max(0, (22 - z) / L))                  # 0 at the root, 1 at the blunt tip
            rr = r * (0.75 * math.exp(-q * 8) + (1 - 0.62 * q) * (1 + 0.05 * math.sin(q * 9 + f)) * max(0.0, 1 - q ** 7) ** 0.5 + 0.02)
            rr *= 1 + 0.05 * math.sin(2 * a + f) + 0.04 * math.sin(3 * a + q * 2)
            return V(x + lean[0] * q * q, y + lean[1] * q * q, z) + polar(a, rr)
        return S
    for i, (x, y, r, L, lean) in enumerate(((-1.4, 0.4, 2.3, 21.9, (0.9, -0.3)), (4.6, 0.8, 1.8, 15.6, (-0.5, 0.2)), (-6.2, 0.6, 1.6, 11.6, (0.7, 0)), (1.9, -3.0, 1.3, 8.0, (0.3, 0.3)))):
        S = shape(x, y, r, L, lean, i * 1.7)
        n = 14
        zs = [22 - L * q for q in (0.03, 0.08, 0.16, 0.28, 0.42, 0.56, 0.70, 0.82, 0.90, 0.955, 0.985, 1.0)]
        k.loft([[S(TAU * j / n, z) for j in range(n)] for z in zs], "lava_basalt" if i % 2 == 0 else "lava_basalt")
        if i == 0:
            fl = Flow(lambda a, z: S(a / 3, z), [(3 * (-math.pi / 2 + 0.1), 21.2), (3 * (-math.pi / 2 + 0.45), 16), (3 * (-math.pi / 2 + 0.15), 11), (3 * (-math.pi / 2 - 0.15), 7), (3 * (-math.pi / 2 + 0.05), 3.6), (3 * (-math.pi / 2), 1.6)], [(0, 0.75), (0.3, 0.5), (0.7, 0.65), (1, 0.5)], 0.28, (False, True))
            fl.edge(k, 0.28, n=20, rise=0.1)
            fl.build(g, n=20, m=4, deep=0.3)


def emberstone(s):
    """A few flat dark stones for all over the floor."""
    for x, y, w, d, h, kk, yaw in ((-0.7, 0.2, 3.4, 2.6, 0.6, "lava_basalt", 0.2), (1.7, -0.6, 2.0, 1.6, 0.42, "lava_ember", -0.4), (0.9, 1.5, 1.7, 1.2, 0.34, "lava_basalt", 0.7)):
        slab(s, (x, y, 0), (w, d, h), kk, n=12, bev=0.16, yaw=yaw, wob=0.08, p=2.6, low=False)


def basaltboulders(s):
    """Three big smooth boulders leaning on one another."""
    boulder(s, (-1.8, 0.8, 1.2), (4.6, 3.9, 5.2), "lava_top", yaw=0.3, flat=0.3, n=20)
    boulder(s, (4.0, 0.2, 0.8), (3.4, 3.0, 3.0), "lava_ember", yaw=-0.4, flat=0.3, n=18)
    boulder(s, (0.8, -3.6, 0.4), (2.4, 1.9, 1.5), "lava_top", yaw=0.2, flat=0.3)


MODELS = {
    "LavaFalls": lavafalls, "LavaRiver_A": river_a, "LavaRiver_B": river_b, "LavaPool": lavapool, "LavaStoneBridge": stonebridge, "LavaBasaltSteps": basaltsteps,
    "LavaVolcanoCone": volcanocone, "LavaEmberArch": emberarch, "LavaObsidianShards": obsidianshards, "LavaFireLily": firelily, "LavaMagmaForge": magmaforge, "LavaLamp": lavalamp,
    "LavaHangingBasalt": hangingbasalt, "LavaEmberStone": emberstone, "LavaBasaltBoulders": basaltboulders, "LavaCascade": lavacascade,
}
PACKS = {
    "Zone8": ["LavaRiver_A", "LavaRiver_B", "LavaPool", "LavaBasaltSteps", "LavaObsidianShards", "LavaFireLily", "LavaLamp", "LavaEmberStone"],
    "Zone8Forge": ["LavaMagmaForge", "LavaStoneBridge", "LavaHangingBasalt", "LavaBasaltBoulders"],
    "Zone8Cone": ["LavaVolcanoCone", "LavaEmberArch", "LavaCascade"],
    "Zone8Falls": ["LavaFalls"],
}
