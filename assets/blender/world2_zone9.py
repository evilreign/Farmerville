"""World 2, zone 9: the Golden City of Agartha, the lost city at the centre of the earth.

One imagined style for everything: cream stone walls that lean inwards, stepped plinths with round corners, keyhole doorways and
windows with golden rims, turquoise bands, and golden lotus-bud roofs that end in a spire. The sun is the city's sign.
Front faces -Y, base at z = 0, 1 unit = 1 stud. No holes, dots or rows of small round things anywhere (Alex has trypophobia):
trims are bands, windows are few and tall.
"""
import math

import bpy  # noqa: F401
import bmesh  # after bpy, which brings it
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import buildings as B
import world2_core_kit as CK

V, UP, TAU, PI = B.V, Vector((0, 0, 1)), math.tau, math.pi
sm, sol, srgb = CK.sm, CK.sol, CK.srgb
Tr, Rot = Matrix.Translation, Matrix.Rotation
OUT = Rot(-PI / 2, 4, "X")                                    # turns a lathe so that its axis points along +Y (out of a wall frame)
FACE = Rot(PI, 4, "Z")                                        # a frame whose "out" is the front, -Y


# ---------------------------------------------------------------------------
# Paint
# ---------------------------------------------------------------------------

def k_citystone(N, c0, c1, course=2.6, block=5.2, joint=0.22):
    """Big calm blocks: every block a slightly different cream, with a faint soft joint."""
    b, n = N.brush(0.35), N.vnoise(N.obj, 0.18, 2.0)
    tz = N.math("DIVIDE", N.z, course)
    row = N.math("FLOOR", tz)
    tu = N.math("ADD", N.math("DIVIDE", N.u, block), N.math("MULTIPLY", N.math("FLOORED_MODULO", row, 2.0), 0.5))
    r = N.white(N.combine(N.math("FLOOR", tu), row, 0.5))
    v = N.math("ADD", N.math("MULTIPLY", r, 0.35), N.math("ADD", N.centred(b, 0.5, 0.18), N.math("MULTIPLY", n, 0.35)), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    edge = lambda f, w: N.math("MULTIPLY", N.math("MINIMUM", f, N.math("SUBTRACT", 1.0, f)), w)
    d = N.math("MINIMUM", edge(N.math("FRACT", tz), course), edge(N.math("FRACT", tu), block))
    return N.mix(N.maprange(d, 0.12, 0.02, 0.0, joint), col, N.mul(srgb(c0), 0.80))


def k_goldleaf(N, deep, mid, light):
    """Polished gold: deep amber below, bright where it faces up, with soft broad strokes of sheen."""
    b, n = N.brush(0.30), N.vnoise(N.obj, 0.16, 2.0)
    v = N.math("ADD", N.maprange(N.nz, -0.6, 1.0), N.math("ADD", N.centred(b, 0.45, 0.0), N.centred(n, 0.5, 0.0)), clamp=True)
    col = N.mix(N.maprange(v, 0.0, 0.5), srgb(deep), srgb(mid))
    return N.mix(N.maprange(v, 0.5, 1.0), col, srgb(light))


B.KINDS.update(citystone=k_citystone, goldleaf=k_goldleaf)
B.PAINTS.update({
    "gold_stone": ("citystone", dict(c0=(222, 192, 146), c1=(253, 239, 210))),
    "gold_honey": ("citystone", dict(c0=(204, 158, 100), c1=(240, 204, 146), course=2.2, block=6.4)),
    "gold_rose": ("citystone", dict(c0=(222, 176, 138), c1=(250, 218, 186))),
    "gold_pale": sol((236, 216, 178), (255, 246, 224), 0.4),
    "gold_sand": sol((206, 164, 110), (238, 204, 150), 0.4),
    "gold_leaf": ("goldleaf", dict(deep=(218, 142, 44), mid=(248, 190, 66), light=(255, 230, 134))),
    "gold_rich": ("goldleaf", dict(deep=(196, 118, 40), mid=(234, 164, 54), light=(252, 208, 104))),
    "gold_teal": sol((28, 122, 134), (58, 164, 170), 0.4), "gold_teal_deep": sol((22, 88, 104), (38, 122, 134), 0.4),
    "gold_teal_pale": sol((96, 186, 186), (146, 216, 208), 0.4),
    "gold_wood": sol((116, 72, 48), (160, 108, 72), 0.5), "gold_coral": sol((196, 86, 62), (226, 120, 86), 0.4),
    "gold_cream": sol((242, 226, 192), (255, 248, 230), 0.4), "gold_shade": sol((96, 62, 48), (128, 86, 62), 0.4),
    "gold_water": sol((58, 166, 180), (128, 216, 216), 0.35), "gold_fall": sol((150, 220, 226), (222, 246, 244), 0.4),
    "gold_light": sol((255, 196, 96), (255, 236, 168)),
})
for _k in ("gold_water", "gold_fall"):
    B.FINISH[_k] = dict(ao_amt=0.2, edge_amt=0.0)
B.FINISH["gold_light"] = dict(ao_amt=0.0, edge_amt=0.0)
for _k in ("gold_leaf", "gold_rich"):                         # quiet edges: no white lines round every facet
    B.FINISH[_k] = dict(ao_amt=0.45, edge_amt=0.16)
for _k in ("gold_teal", "gold_teal_deep", "gold_wood", "gold_coral", "gold_shade", "gold_teal_pale"):
    B.FINISH[_k] = dict(edge_amt=0.12)
for _k in ("gold_pale", "gold_rose", "gold_sand", "gold_cream", "gold_stone", "gold_honey"):
    B.FINISH[_k] = dict(edge_amt=0.22)
STONE, HONEY, PALE, GOLD, RICH, TEAL = "gold_stone", "gold_honey", "gold_pale", "gold_leaf", "gold_rich", "gold_teal"
LIT = "gold_light"


# ---------------------------------------------------------------------------
# The city's building blocks
# ---------------------------------------------------------------------------

def rr(w, d, z, r=1.0, x=0.0, y=0.0, n=3):
    """A rectangle with round corners, as a ring of points."""
    r = min(r, w * 0.49, d * 0.49)
    P = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        for i in range(n + 1):
            a = (a0 + i / n) * PI / 2
            P.append(V(x + sx * (w / 2 - r) + r * math.cos(a), y + sy * (d / 2 - r) + r * math.sin(a), z))
    return P


def tier(k, key, levels, r=1.0, x=0.0, y=0.0, n=3):
    k.loft([rr(w, d, z, r, x, y, n) for w, d, z in levels], key)


def slab(k, key, w, d, z0, z1, b=0.25, r=1.0, x=0.0, y=0.0, foot=False, n=3):
    """A soft-edged slab or band. foot: stands on something, so it needs no lower bevel."""
    if not b:
        return tier(k, key, [(w, d, z0), (w, d, z1)], r, x, y, n)
    lv = [(w, d, z0)] if foot else [(w - 2 * b, d - 2 * b, z0), (w, d, z0 + b)]
    tier(k, key, lv + [(w, d, z1 - b), (w - 2 * b, d - 2 * b, z1)], r, x, y, n)


class Wall:
    """A block with four walls that lean inwards. at() gives a frame on a wall: x along it, y out of it, z up it."""
    YAW = dict(f=PI, b=0.0, l=PI / 2, r=-PI / 2)

    def __init__(self, k, key, w0, d0, w1, d1, z0, z1, r=1.4, x=0.0, y=0.0):
        self.k, self.a, self.b, self.z0, self.z1, self.r, self.x, self.y = k, (w0, d0), (w1, d1), z0, z1, r, x, y
        tier(k, key, [(w0, d0, z0), (w1, d1, z1)], r, x, y)

    def dim(self, z):
        t = (z - self.z0) / (self.z1 - self.z0)
        return [p + (q - p) * t for p, q in zip(self.a, self.b)]

    def at(self, side, u, z, out=0.0):
        w, d = self.dim(z)
        i = 1 if side in "fb" else 0
        lean = math.atan((self.a[i] - self.b[i]) / 2 / (self.z1 - self.z0))
        return Tr((self.x, self.y, z)) @ Rot(self.YAW[side], 4, "Z") @ Tr((u if side != "f" else -u, (d if i else w) / 2 + out, 0)) @ Rot(lean, 4, "X")

    def band(self, z, h, out, key, b=0.0):
        w, d = self.dim(z + h / 2)
        slab(self.k, key, w + 2 * out, d + 2 * out, z, z + h, b, self.r + out, self.x, self.y)

    def crown(self, out=0.9, h=1.1, teal=1.0):
        """The end of every wall in the city: a turquoise band, a gold lip, a pale coping."""
        z = self.z1
        self.band(z - h - teal - 0.1, teal + 0.3, 0.22, TEAL)
        w, d = self.b
        slab(self.k, GOLD, w + out * 1.3, d + out * 1.3, z - h, z - h * 0.45, 0.0, self.r + out * 0.65, self.x, self.y)
        slab(self.k, PALE, w + out * 2, d + out * 2, z - h * 0.5, z + 0.35, 0.22, self.r + out, self.x, self.y)


def lathe_at(k, key, prof, x=0.0, y=0.0, z=0.0, sides=16, M=None, rot=0.0):
    k.lathe(prof, sides, key, at=(x, y, z), M=M, rot=rot)


def ell(k, key, c, r, sides=12, rings=7, M=None):
    """An egg shape."""
    MM = (M if M is not None else Matrix.Identity(4)) @ Tr(c) @ Matrix.Diagonal((r[0], r[1], r[2], 1))
    k.lathe([(math.sin(PI * i / rings), -math.cos(PI * i / rings)) if 0 < i < rings else (0, -1 if i == 0 else 1) for i in range(rings + 1)], sides, key, M=MM)


def keyhole(w, h, n=7):
    """The city's doorway: leaning jambs, a round head, a soft point. From the left foot over the top to the right foot."""
    R = 0.57 * w
    zc = h - 1.36 * R
    half = [(w / 2, 0), (0.405 * w, zc - 0.80 * R)]
    for i in range(n):
        a = math.radians(-43 + 107 * i / (n - 1))
        half.append((R * math.cos(a), zc + R * math.sin(a)))
    return [(-x, z) for x, z in half] + [(0, h)] + half[::-1]


def rim(k, key, pts, t, d0, d1, M, slope=0.7, b=0.0):
    """A frame of width t that follows an outline on its outer side, from depth d0 to d1."""
    n, S = len(pts), []
    for i, p in enumerate(pts):
        a, c = Vector(pts[max(i - 1, 0)]), Vector(pts[min(i + 1, n - 1)])
        p = Vector(p)
        if i in (0, n - 1):
            q = Vector((-1 if i == 0 else 1, 0))
            f = 1.0
        else:
            u, v = (p - a).normalized(), (c - p).normalized()
            nu, nv = Vector((-u.y, u.x)), Vector((-v.y, v.x))
            q = (nu + nv).normalized()
            f = min(1.0 / max(q.dot(nu), 0.3), 1.35)
        o = p + q * t * f
        if b == "thin":
            sec = [(p, d1), (o, d0 + (d1 - d0) * slope), (o, d0)]
        elif b:
            g, e = p + q * b * f, p + q * (t - b) * f
            sec = [(p, d0), (p, d1 - b), (g, d1), (e, d1), (o, d1 - b), (o, d0)]
        else:
            sec = [(p, d0), (p, d1), (o, d0 + (d1 - d0) * slope), (o, d0)]
        S.append([M @ V(s.x, d, s.y) for s, d in sec])
    k.loft(S, key)


def fill(k, key, pts, d0, d1, M):
    k.prism(pts, d0, d1, key, axis="Y", M=M)


def window(k, g, M, w, h, sill=True):
    """A tall lit window with one crossbar."""
    p = keyhole(w, h, 4)
    fill(g, LIT, p, -0.4, 0.12, M)
    rim(k, TEAL, p, 0.13 * w + 0.14, -0.6, 0.6, M, slope=0.85, b="thin")
    zn = h - 1.36 * 0.57 * w - 0.80 * 0.57 * w
    k.box((w * 0.86, 0.36, 0.34), (0, 0.16, zn), GOLD, 0.0, M=M)
    if sill:
        k.box((w * 1.6, 1.5, 0.6), (0, 0.15, -0.3), PALE, 0.0, M=M)


def door(k, g, M, w, h, step=True, deep=0.4):
    """Two turquoise leaves under a round lit head, in a stone and a golden frame."""
    p = keyhole(w, h, 6)
    zn = p[1][1]
    leaf = [q for q in p if q[1] <= zn + 1e-6]
    fill(k, TEAL, leaf, -deep, 0.16, M)
    fill(g, LIT, [q for q in p if q[1] >= zn - 1e-6], -deep, 0.14, M)
    rim(k, GOLD, p, 0.09 * w, -deep, 0.7, M)
    off = 0.09 * w
    q = keyhole(w + 2 * off, h + off * 1.25, 5)
    rim(k, PALE, q, 0.13 * w, -deep, 1.05, M, b=0.12)
    k.box((w * 0.86, 0.5, 0.46), (0, 0.2, zn), GOLD, 0.08, M=M)
    k.box((0.3, 0.4, zn), (0, 0.14, zn / 2), GOLD, 0.0, M=M)
    for e in (-1, 1):                                         # long pull handles
        k.box((0.28, 0.5, zn * 0.34), (e * 0.55, 0.3, zn * 0.46), GOLD, 0.08, M=M)
    # half a sun, dark against the light in the head
    r = w * 0.17
    k.prism([(r * math.cos(PI * i / 8), r * math.sin(PI * i / 8)) for i in range(9)], 0, 0.42, GOLD, axis="Y", M=M @ Tr((0, 0, zn + 0.15)))
    for i in range(5):
        rays(k, GOLD, M @ Tr((0, 0, zn + 0.15)), PI * (0.14 + 0.18 * i), r * 1.15, r * 2.0, r * 0.36, 0.05, 0.32)
    if step:
        k.box((w * 1.7, 2.4, 0.6), (0, 0.9, 0.05), PALE, 0.14, M=M)


def rays(k, key, M, a, r0, r1, w, d0, d1):
    d, o = V(math.cos(a), 0, math.sin(a)), V(-math.sin(a), 0, math.cos(a))
    m = r0 + (r1 - r0) * 0.28
    q = [d * r0 + o * w * 0.30, d * m + o * w * 0.5, d * r1, d * m - o * w * 0.5, d * r0 - o * w * 0.30]
    k.prism([(p.x, p.z) for p in q], d0, d1, key, axis="Y", M=M)


def sun(k, M, r, n=12, disc=GOLD, ray=RICH, t=0.3, both=False, core=None):
    """The sign of the city: a smooth disc with a raised lip and rays, long and short by turns. r: reach of the long rays."""
    q = r * 0.52
    if r < 1.8 and not both:                                  # small ones are plain
        k.lathe([(0, t * 1.5), (q * 0.82, t * 1.5), (q * 1.04, 0.0)], 12, disc, M=M @ OUT, caps=False)
        for i in range(n):
            rays(k, ray, M, TAU * i / n + PI / 2, q * 0.98, r if i % 2 == 0 else r * 0.80, r * (0.27 if i % 2 == 0 else 0.20) * 12 / n, 0.0, t * 0.9)
        return
    prof = [(q * 0.72, t * 1.25), (q * 0.80, t * 1.7), (q, t * 1.5), (q * 1.04, 0.0)]
    if both:
        prof = prof + [(q, -t * 1.5), (q * 0.80, -t * 1.7), (q * 0.72, -t * 1.25), (0, -t * 1.6)]
    (core or k).lathe([(0, t * 1.6)] + prof[:1], 20, LIT if core else disc, M=M @ OUT, caps=False)
    k.lathe(prof, 20, disc, M=M @ OUT, caps=False)
    for i in range(n):
        rays(k, ray, M, TAU * i / n + PI / 2, q * 0.98, r if i % 2 == 0 else r * 0.80, r * (0.27 if i % 2 == 0 else 0.20) * 12 / n, -t * 0.7 if both else 0.0, t * 0.9)


DOME = ((0.74, 0.0), (0.93, 0.07), (1.02, 0.17), (1.02, 0.27), (0.94, 0.39), (0.78, 0.51), (0.57, 0.63), (0.36, 0.75), (0.19, 0.87), (0.10, 1.0))


def dome(k, x, y, z, r, h, key=GOLD, lobes=8, seg=3, spire=True, sh=None, low=0):
    """A lotus-bud roof with soft ribs. low: rings left out where leaves hide them. Returns its top."""
    n = lobes * seg
    R = []
    P = list(DOME[low:])
    if low:                                                   # starts a little lower, tucked in behind the leaves
        P[0] = (P[0][0] * 0.92, P[0][1] - 0.08)
    for q, t in P:
        cut = 0.13 * (1 - max(0, t - 0.55) / 0.45)
        R.append([V(x + math.cos(TAU * i / n) * r * q * (1 - cut * (1 - abs(math.sin(PI * i / seg)) ** 0.8)),
                    y + math.sin(TAU * i / n) * r * q * (1 - cut * (1 - abs(math.sin(PI * i / seg)) ** 0.8)), z + h * t) for i in range(n)])
    k.loft(R, key)
    if spire:
        finial(k, x, y, z + h * 0.97, sh or h * 0.5, r * 0.19)
    return z + h


def finial(k, x, y, z, h, r, key=GOLD):
    k.lathe([(r * 0.7, 0), (r * 1.25, h * 0.08), (r * 0.62, h * 0.18), (r * 0.55, h * 0.26), (r * 1.0, h * 0.38), (r * 0.62, h * 0.54), (r * 0.26, h * 0.68), (0, h)], 8, key, at=(x, y, z))


def petal(k, key, M, L, w, bend=0.6, t=0.25, n=5):
    """One broad leaf: starts at the frame's origin, goes up z and curls out along y."""
    S = []
    for i in range(n):
        u = i / (n - 1)
        ww = w / 2 * (0.62 + 1.25 * u - 1.0 * u * u) * (1 - u ** 4 * 0.96)
        c = V(0, bend * L * u * u * 0.9, L * (u - 0.18 * bend * u * u))
        d = V(0, 1.8 * bend * u, 1 - 0.36 * bend * u).normalized()
        o = V(0, d.z, -d.y)
        th = t * (1 - 0.75 * u)
        S.append([M @ p for p in (c + V(-ww, 0, 0) - o * 0.35 * ww * 0.4, c + o * th, c + V(ww, 0, 0) - o * 0.35 * ww * 0.4, c - o * th)])
    k.loft(S, key)


def lotus(k, key, x, y, z, r, n, L, w, bend=0.6, tilt=0.35, t=0.25, rot=0.0, m=5):
    """A ring of a few big petals that opens upwards."""
    for i in range(n):
        a = TAU * (i + rot) / n
        petal(k, key, Tr((x, y, z)) @ Rot(a - PI / 2, 4, "Z") @ Tr((0, r, 0)) @ Rot(-tilt, 4, "X"), L, w, bend, t, m)


def sepals(k, x, y, z, r, h, n=8, key=TEAL, top=0.35, m=5, t=0.05):
    """The turquoise leaves that hold a golden bud: they hug the dome made with the same x, y, z, r, h, and their tips curl out."""
    def prof(q):
        for (a, b), (c, d) in zip(DOME, DOME[1:]):
            if q <= d:
                return a + (c - a) * (q - b) / (d - b)
    for i in range(n):
        a, S = TAU * (i + 0.5) / n, []
        for j in range(m):
            u = j / (m - 1)
            R = r * (prof(u * top) + 0.045 + 0.10 * u ** 3)
            da = PI / n * (1.04 if u <= 0.5 else max(0.04, 1.04 * math.cos((u - 0.5) * PI) ** 0.8))
            P = lambda an, rad, dz=0.0: V(x + math.cos(an) * rad, y + math.sin(an) * rad, z + h * u * top + dz)
            S.append([P(a - da, R), P(a, R + r * t * 1.7), P(a + da, R), P(a, R - r * t)])
        k.loft(S, key)


def swept(k, key, w, d, z, h, r=1.6, x=0.0, y=0.0, tip=0.05):
    """A four-sided roof that sweeps up to a point, with a turned-out eave."""
    lv = ((0.90, 0.0), (1.0, 0.035), (1.0, 0.075), (0.86, 0.15), (0.67, 0.28), (0.50, 0.42), (0.35, 0.57), (0.21, 0.73), (0.11, 0.88), (tip, 1.0))
    k.loft([rr(w * q, d * q, z + h * t, r * (0.5 + q), x, y, 3) for q, t in lv], key)


def longroof(k, key, L, D, z, h, lift=1.6, x=0.0, y=0.0, n=7):
    """A long roof with a sagging ridge and up-swept ends, running along X."""
    half = ((0.44, 0.0), (0.5, 0.06), (0.5, 0.15), (0.38, 0.30), (0.24, 0.54), (0.12, 0.80), (0.035, 1.0))
    prof = [(a, b) for a, b in half] + [(-a, b) for a, b in half[::-1]]
    S = []
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        q = 0.94 + 0.06 * u * u
        S.append([V(x + u * L / 2 * (1 + 0.05 * b), y + a * D * q, z + b * h + lift * abs(u) ** 2.6 * (0.25 + 0.75 * b)) for a, b in prof])
    k.loft(S, key)


def archline(half, zs, rise, n=12):
    """The city's wide arch: round shoulders and a soft point. From left to right."""
    P = []
    for i in range(n + 1):
        a = PI * (1 - i / n)
        u = math.cos(a)
        P.append((half * u, zs + rise * (0.84 * math.sqrt(max(0, 1 - u * u)) + 0.16 * (1 - abs(u)) ** 1.6)))
    return P


def archbeam(k, key, cx, half, zs, rise, zt, d, y=0.0, n=12):
    k.loft([[V(cx + x, y - d / 2, z), V(cx + x, y - d / 2, zt), V(cx + x, y + d / 2, zt), V(cx + x, y + d / 2, z)] for x, z in archline(half, zs, rise, n)], key)


def column(k, x, y, z, h, r, key=STONE, sides=14, cap=True):
    """A round column that thins upwards, with a turquoise collar and an opening golden bud on top."""
    slab(k, HONEY, r * 3.1, r * 3.1, z, z + r * 0.7, 0.14, r * 0.7, x, y, foot=True, n=1)
    k.lathe([(r * 1.36, 0), (r * 1.42, r * 0.22), (r * 1.12, r * 0.5)], sides, GOLD, at=(x, y, z + r * 0.68), caps=False)
    zc = h - r * 2.0
    k.lathe([(r * 1.06, r * 1.0), (r * 1.0, h * 0.35), (r * 0.82, zc + 0.2)], sides, key, at=(x, y, z))
    k.lathe([(r * 0.90, 0), (r * 0.99, r * 0.02), (r * 0.99, r * 0.60), (r * 0.90, r * 0.62)], sides, TEAL, at=(x, y, z + zc - r * 0.55), caps=False)
    if cap:
        k.lathe([(r * 0.84, 0), (r * 0.96, r * 0.45), (r * 1.25, r * 1.0), (r * 1.62, r * 1.42), (r * 1.55, r * 1.62)], sides, GOLD, at=(x, y, z + zc))
        slab(k, PALE, r * 3.1, r * 3.1, z + h - r * 0.42, z + h, 0.12, r * 0.6, x, y, n=1)


class Round:
    """A round tower stage that thins upwards."""

    def __init__(self, k, key, r0, r1, z0, z1, x=0.0, y=0.0, sides=20):
        self.k, self.r0, self.r1, self.z0, self.z1, self.x, self.y, self.n = k, r0, r1, z0, z1, x, y, sides
        k.lathe([(r0, 0), (r1, z1 - z0)], sides, key, at=(x, y, z0))

    def r(self, z):
        return self.r0 + (self.r1 - self.r0) * (z - self.z0) / (self.z1 - self.z0)

    def at(self, a, z, out=0.0):
        """a: angle in turns from the front, clockwise seen from below."""
        lean = math.atan((self.r0 - self.r1) / (self.z1 - self.z0))
        return Tr((self.x, self.y, z)) @ Rot(PI + a * TAU, 4, "Z") @ Tr((0, self.r(z) * math.cos(PI / self.n) + out, 0)) @ Rot(lean, 4, "X")

    def band(self, z, h, out, key):
        r = self.r(z + h / 2) + out
        self.k.lathe([(r - out - 0.1, 0), (r, 0), (r, h), (r - out - 0.1, h)], self.n, key, at=(self.x, self.y, z), caps=False)

    def crown(self, out=1.0, h=1.4):
        """A turquoise band, then a golden and a pale ring that step out."""
        r, z = self.r1, self.z1
        self.band(z - h * 1.3, h * 0.9, 0.2, TEAL)
        self.k.lathe([(r - 0.1, -h * 0.40), (r + out * 0.55, 0), (r + out * 0.55, h * 0.22), (r, h * 0.3)], self.n, GOLD, at=(self.x, self.y, z), caps=False)
        self.k.lathe([(r, h * 0.2), (r + out, h * 0.34), (r + out, h * 0.74), (r + out - 0.25, h * 0.86), (r * 0.5, h * 0.86)], self.n, PALE, at=(self.x, self.y, z))
        return z + h * 0.86


def cloth(k, M, w, h, key=TEAL, trim=GOLD, mark=True, tail=0.16, sides=2):
    """A hanging banner with a pointed foot, golden edge and a sun; hangs down from the frame's origin, seen from both sides."""
    o = lambda q, e: [(-q, -e), (q, -e), (q, -h * (1 - tail) + e * 0.4), (0, -h + e * 1.3), (-q, -h * (1 - tail) + e * 0.4)]
    fill(k, trim, o(w / 2, 0.0), -0.10, 0.10, M)
    fill(k, key, o(w / 2 - w * 0.085, w * 0.085), -0.18, 0.18, M)
    if mark:
        for f in (Matrix.Identity(4), FACE)[:sides]:
            sun(k, M @ Tr((0, 0, -h * 0.40)) @ f @ Tr((0, 0.12, 0)), w * 0.34, 8, t=0.12)
        k.box((w * 0.5, 0.5, 0.28), (0, 0, -h * 0.40 - w * 0.52), trim, 0.0, M=M)


def lamp(k, g, x, y, z, r, cap=True):
    """A lotus lantern: a glowing bud held by five golden petals."""
    k.lathe([(r * 0.30, -r * 0.55), (r * 0.62, -r * 0.30), (r * 0.86, 0.0), (r * 0.5, r * 0.12)], 12, GOLD, at=(x, y, z))
    g.lathe([(r * 0.5, 0), (r * 0.80, r * 0.42), (r * 0.80, r * 0.9), (r * 0.56, r * 1.5), (r * 0.24, r * 1.95)], 12, LIT, at=(x, y, z + r * 0.05))
    lotus(k, GOLD, x, y, z - r * 0.05, r * 0.70, 5, r * 1.25, r * 0.80, 0.55, 0.28, r * 0.10, rot=0.25, m=4)
    if cap:
        k.lathe([(r * 0.42, 0), (r * 0.5, r * 0.10), (r * 0.16, r * 0.42), (0, r * 1.0)], 10, GOLD, at=(x, y, z + r * 1.72))


def stairs(k, x, y0, y1, z, w, n, key=PALE):
    """n broad steps from y0 (front, ground) up to height z at y1."""
    h, t = z / n, (y1 - y0) / n
    for i in range(n):
        k.box((w, (y1 - y0) - i * t + 0.3, h + 0.05), (x, (y0 + i * t + y1 + 0.3) / 2, h * (i + 0.5)), key, 0.12)


# ---------------------------------------------------------------------------
# The landmark
# ---------------------------------------------------------------------------

def tower_on(k, g, x, y, z, r, h, dr, dh, wins=(0,), win=(2.6, 9.0), wz=0.42, sides=14, seg=2):
    """A round palace tower: honey foot, shaft, crown and lotus roof."""
    k.lathe([(r * 1.22, 0), (r * 1.22, 1.6), (r * 1.1, 2.2)], sides, HONEY, at=(x, y, z))
    q = Round(k, STONE, r, r * 0.80, z, z + h, x, y, sides)
    q.band(z + 2.1, 0.7, 0.3, GOLD)
    for a in wins:
        window(k, g, q.at(a, z + h * wz), *win)
    zt = q.crown(1.3, 1.7)
    k.lathe([(r * 0.78, 0), (r * 0.74, 1.7)], sides, TEAL, at=(x, y, zt - 0.1))
    sepals(k, x, y, zt + 1.2, dr, dh, m=4)
    dome(k, x, y, zt + 1.2, dr, dh, seg=seg, low=2)


def sunpalace(s):
    """The Palace of the Sun: broad stairs, terraces, six golden roofs, and a small sun in a ring above it all."""
    k, g, gg = s.k, s.part("Glow"), s.part("GlowGold")
    y0 = 4.0
    # terraces
    slab(k, HONEY, 82, 36, 0, 2.0, 0.4, 6.0, 0, y0, foot=True)
    a = Wall(k, STONE, 79, 33, 76, 30, 2.0, 11.0, 5.0, 0, y0)
    a.band(2.0, 0.9, 0.35, GOLD)
    a.crown(1.0, 1.2, 1.2)
    b = Wall(k, STONE, 54, 25, 49, 21, 11.2, 33.0, 4.0, 0, y0 + 1)
    b.band(11.0, 1.8, 0.9, HONEY, 0.3)
    b.band(12.8, 0.6, 0.45, GOLD)
    b.crown(1.3, 1.6, 1.5)
    c = Wall(k, STONE, 33, 18, 29.5, 15.5, 33.2, 47.0, 4.0, 0, y0 + 1.6)
    c.band(33.0, 1.7, 0.9, HONEY, 0.3)
    c.band(34.7, 0.6, 0.45, GOLD)
    c.crown(1.2, 1.4, 1.3)
    # windows: few and tall
    for e in (-1, 1):
        window(k, g, b.at("f", e * 17.0, 16.2), 4.2, 12.0)
        window(k, g, c.at("f", e * 9.4, 36.8), 2.8, 7.0)
        window(k, g, b.at("b", e * 12.0, 16.2), 4.2, 12.0)
    # the gatehouse with the great doorway
    p = Wall(k, STONE, 20.5, 9, 18.4, 7.6, 11.1, 35.5, 2.4, 0, -8.6)
    p.band(11.0, 1.6, 0.6, HONEY, 0.3)
    p.crown(1.2, 1.5, 1.3)
    M = p.at("f", 0, 11.3)
    o = keyhole(8.6, 18.6, 7)
    zn = o[1][1]
    fill(g, LIT, o, -0.1, 0.15, M)
    rim(k, GOLD, o, 0.8, -0.3, 0.8, M, b=0.16)
    rim(k, TEAL, keyhole(10.2, 19.6, 7), 0.75, -0.3, 1.2, M, b=0.12)
    rim(k, PALE, keyhole(11.7, 20.6, 7), 1.25, -0.3, 1.9, M, b=0.25)
    k.box((7.4, 0.7, 0.7), (0, 0.3, zn), GOLD, 0.12, M=M)
    H = M @ Tr((0, 0, zn + 0.3))
    k.prism([(1.5 * math.cos(PI * i / 10), 1.5 * math.sin(PI * i / 10)) for i in range(11)], 0, 0.7, GOLD, axis="Y", M=H)
    for i in range(7):
        rays(k, GOLD, H, PI * (0.08 + 0.14 * i), 1.75, 3.7 if i % 2 else 3.1, 0.75, 0.05, 0.5)
    for e in (-1, 1):                                        # the leaves of the door stand open
        k.box((3.4, 0.55, zn - 0.2), (0, 0, 0), TEAL, 0.12, M=M @ Tr((e * 4.7, 1.7, zn / 2)) @ Rot(e * 1.25, 4, "Z"))
        k.box((3.0, 0.75, 0.6), (0, 0, 0), GOLD, 0.1, M=M @ Tr((e * 4.7, 1.7, zn * 0.3)) @ Rot(e * 1.25, 4, "Z"))
        k.box((3.0, 0.75, 0.6), (0, 0, 0), GOLD, 0.1, M=M @ Tr((e * 4.7, 1.7, zn * 0.76)) @ Rot(e * 1.25, 4, "Z"))
    swept(k, GOLD, 22.5, 11.8, 35.8, 9.0, 2.6, 0, -8.6)
    finial(k, 0, -8.6, 44.5, 4.0, 0.75)
    # stairs with lamps
    stairs(k, 0, -25.5, -12.0, 11.2, 18, 9)
    for e in (-1, 1):
        for i, (y, d, z) in enumerate(((-22.4, 7.4, 5.0), (-15.8, 7.4, 9.0))):
            tier(k, STONE, [(4.8, d, 0), (4.3, d - 0.5, z)], 0.7, e * 11.3, y, n=1)
            slab(k, PALE, 5.3, d + 0.4, z - 0.1, z + 0.8, 0.2, 0.9, e * 11.3, y, n=1)
            slab(k, TEAL, 5.0, d + 0.1, z - 1.0, z - 0.3, 0.0, 0.9, e * 11.3, y, n=1)
        k.lathe([(1.5, 0), (1.0, 0.7), (0.8, 1.6), (1.1, 2.2)], 12, HONEY, at=(e * 11.3, -23.2, 5.7))
        lamp(k, g, e * 11.3, -23.2, 9.0, 2.0)
    # towers: low ones at the corners, high ones behind the hall
    for e in (-1, 1):
        tower_on(k, g, e * 31.6, y0 - 4.0, 11.0, 5.6, 26.0, 6.2, 11.5, (0, -e * 0.25), (2.6, 9.0), 0.34)
        tower_on(k, g, e * 21.0, y0 + 6.0, 33.0, 4.7, 20.5, 5.3, 11.0, (0,), (2.4, 7.6), 0.40)
        cloth(k, a.at("f", e * 24.5, 9.0, 0.45), 4.6, 6.6, "gold_coral", GOLD, True, 0.2, 1)
    # the great dome
    x, y = 0, y0 + 1.6
    k.lathe([(10.4, 0), (10.4, 1.4), (9.7, 2.0)], 20, HONEY, at=(x, y, 47.2))
    q = Round(k, STONE, 9.2, 8.6, 47.4, 57.6, x, y, 20)
    q.band(49.1, 0.6, 0.35, GOLD)
    for a_ in (0, 0.5):
        window(k, g, q.at(a_, 50.0), 2.6, 5.4, sill=False)
    zt = q.crown(1.6, 1.8)
    sepals(k, x, y, zt - 0.2, 11.0, 17.5)
    zt = dome(k, x, y, zt - 0.2, 11.0, 17.5, seg=3, spire=False, low=2)
    # the sun in its ring
    k.lathe([(1.5, 0), (2.2, 0.7), (1.2, 1.7), (1.3, 2.6), (2.6, 3.7), (3.0, 4.5), (1.0, 4.8)], 12, GOLD, at=(x, y, zt - 0.6))
    zc = zt + 11.0
    R = 7.6
    k.lathe([(R - 0.75, 0.0), (R - 0.35, -0.95), (R + 0.55, -0.95), (R + 0.85, 0.0), (R + 0.55, 0.95), (R - 0.35, 0.95)], 28, GOLD, closed=True, M=Tr((x, y, zc)) @ OUT)
    for i in range(12):
        an = TAU * (i + 0.5) / 12
        rays(k, GOLD if i % 2 else RICH, Tr((x, y, zc)), an, R + 0.6, R + (4.0 if i % 2 else 2.8), 2.1, -0.45, 0.45)
    ell(gg, LIT, (x, y, zc), (4.8, 4.8, 4.8), 18, 9)
    k.lathe([(0.9, -7.2), (0.8, -6.0), (1.6, -5.2), (2.9, -4.3), (3.1, -3.7), (2.6, -3.6)], 14, RICH, at=(x, y, zc))      # it rests in a golden cup
    s.weight = 0.45


# ---------------------------------------------------------------------------
# Streets and houses
# ---------------------------------------------------------------------------

def citygate(s):
    """The city's gate over the trail."""
    k = s.k
    for e in (-1, 1):
        x = e * 20.0
        slab(k, HONEY, 11.6, 13.4, 0, 2.0, 0.3, 2.0, x, 0, foot=True)
        w = Wall(k, STONE, 10.4, 12.0, 8.8, 10.2, 1.8, 35.0, 1.8, x, 0)
        w.band(2.0, 0.7, 0.3, GOLD)
        w.crown(1.1, 1.4, 1.3)
        for f in "fb":
            cloth(k, w.at(f, 0, 29.4, 0.75), 5.2, 17.5, TEAL, sides=1)
            k.tube([w.at(f, -3.1, 29.4, 0.75) @ V(0, 0, 0), w.at(f, 3.1, 29.4, 0.75) @ V(0, 0, 0)], 0.32, GOLD, 8)
            for u in (-1.6, 1.6):
                k.tube([w.at(f, u, 29.4, 0.75) @ V(0, 0, 0), w.at(f, u, 29.4, -0.4) @ V(0, 0, 0)], 0.22, GOLD, 6)
        k.lathe([(3.7, 0), (3.6, 2.4)], 16, STONE, at=(x, 0, 35.2))
        k.lathe([(3.75, 0), (3.95, 0.15), (3.95, 0.65), (3.7, 0.8)], 16, TEAL, at=(x, 0, 36.6))
        sepals(k, x, 0, 37.2, 4.9, 8.8)
        dome(k, x, 0, 37.2, 4.9, 8.8, low=2)
    half, zs, rise = 14.6, 14.0, 13.6
    archbeam(k, STONE, 0, half + 1.6, zs - 0.8, rise + 1.4, 32.6, 7.4, n=14)
    ln = archline(half + 0.4, zs, rise + 0.6, 14)
    for M in (FACE, Matrix.Identity(4)):
        F = M @ Tr((0, 3.6, 0))
        rim(k, GOLD, ln, 0.9, -0.4, 0.8, F, b=0.15)
        rim(k, TEAL, [(x * 1.065, z + 0.95) for x, z in ln], 0.7, -0.4, 0.55, F)
    slab(k, TEAL, 31.4, 8.0, 30.2, 31.4, 0.15, 0.6)
    slab(k, GOLD, 31.4, 8.8, 31.3, 32.0, 0.15, 0.6)
    slab(k, PALE, 31.4, 9.8, 31.9, 33.2, 0.22, 0.8)
    longroof(k, GOLD, 31.0, 10.4, 33.1, 6.0, 0.8)
    # a lantern house with the sun in the middle
    w = Wall(k, STONE, 10.0, 7.6, 9.2, 6.8, 33.0, 41.5, 1.4)
    w.crown(0.9, 1.1, 0.9)
    for f in "fb":
        sun(k, w.at(f, 0, 38.9 - 2.0), 4.4, 12, core=s.part("GlowGold"))
    swept(k, GOLD, 12.6, 10.2, 41.8, 9.4, 1.6)
    finial(k, 0, 0, 50.9, 3.6, 0.6)
    s.weight = 0.7


def house_a(s):
    """A tall house of two stages under a great lotus roof."""
    k, g = s.k, s.part("Glow")
    slab(k, HONEY, 22, 19, 0, 1.4, 0.3, 2.4, foot=True)
    a = Wall(k, STONE, 20, 17, 18, 15, 1.3, 16.0, 2.2)
    a.band(1.4, 0.6, 0.3, GOLD)
    a.crown(0.9, 1.0, 0.9)
    door(k, g, a.at("f", 0, 1.5), 5.0, 11.0)
    for f in "lr":
        window(k, g, a.at(f, 0, 5.4), 2.8, 7.4)
    window(k, g, a.at("b", 0, 5.4), 2.8, 7.4)
    b = Wall(k, STONE, 14, 12, 12.8, 10.8, 16.2, 26.0, 2.0, 0, 0.6)
    b.band(16.2, 1.1, 0.5, HONEY)
    b.crown(0.9, 1.0, 0.9)
    window(k, g, b.at("f", 0, 18.0), 2.3, 5.2)
    window(k, g, b.at("b", 0, 18.0), 2.3, 5.2)
    k.lathe([(5.0, 0), (4.9, 1.2), (4.9, 2.0)], 20, TEAL, at=(0, 0.6, 26.2))
    sepals(k, 0, 0.6, 27.8, 6.6, 10.8)
    dome(k, 0, 0.6, 27.8, 6.6, 10.8, seg=3, sh=5.0, low=2)
    for e in (-1, 1):                                        # small roof-corner buds on the terrace
        k.lathe([(1.25, 0), (1.1, 1.4), (1.45, 1.7), (1.45, 2.0)], 12, PALE, at=(e * 7.3, -5.6, 16.2))
        dome(k, e * 7.3, -5.6, 18.1, 1.5, 2.8, lobes=6, seg=2, sh=1.5)
    s.weight = 0.7


def house_b(s):
    """A long, low house: a saddle roof with up-swept ends, a deep porch and a light turret."""
    k, g = s.k, s.part("Glow")
    slab(k, HONEY, 28, 17, 0, 1.4, 0.3, 2.2, foot=True)
    a = Wall(k, "gold_rose", 26, 13.6, 24, 11.8, 1.3, 14.6, 2.0, 0, 1.0)
    a.band(1.4, 0.6, 0.3, GOLD)
    a.crown(0.8, 1.0, 0.9)
    door(k, g, a.at("f", 0, 1.5), 4.8, 9.3, step=False)
    for e in (-1, 1):
        window(k, g, a.at("f", e * 8.4, 4.8), 2.8, 7.0)
    window(k, g, a.at("l", 0, 4.8), 2.6, 6.6)
    window(k, g, a.at("r", 0, 4.8), 2.6, 6.6)
    window(k, g, a.at("b", 0, 4.8), 2.8, 7.0)
    # striped awning over the door, on two posts
    for e in (-1, 1):
        k.tube([(e * 4.3, -7.6, 1.2), (e * 4.3, -7.6, 12.0)], [0.42, 0.34], GOLD, 8)
        k.lathe([(0.8, 0), (0.7, 0.5), (0.42, 0.8)], 10, PALE, at=(e * 4.3, -7.6, 1.3))
    awning(k, 0, -8.8, -4.6, 11.7, 13.7, 11.0, 5)
    longroof(k, GOLD, 29, 16.5, 14.8, 8.4, 2.2, 0, 1.0, n=9)
    b = Wall(k, "gold_rose", 7.6, 7.6, 6.8, 6.8, 15.0, 25.4, 1.4, 0, 1.0)
    b.crown(0.7, 0.9, 0.8)
    sun(k, b.at("f", 0, 23.4 - 1.6), 2.0, 8, t=0.2)
    sun(k, b.at("b", 0, 23.4 - 1.6), 2.0, 8, t=0.2)
    swept(k, GOLD, 9.4, 9.4, 25.7, 6.6, 1.4, 0, 1.0)
    finial(k, 0, 1.0, 32.0, 3.0, 0.45)
    s.weight = 0.7


def awning(k, x, y0, y1, z0, z1, w, n, keys=("gold_cream", TEAL)):
    """A cloth roof in broad stripes that sags a little and ends in a scalloped hem."""
    m = 4
    for i in range(n):
        xa, xb = x - w / 2 + w * i / n, x - w / 2 + w * (i + 1) / n
        S = []
        for j in range(m + 1):
            t = j / m
            y, z = y0 + (y1 - y0) * t, z0 + (z1 - z0) * (0.72 * t + 0.28 * t * t)
            S.append([V(xa, y, z), V(xb, y, z), V(xb, y, z - 0.28), V(xa, y, z - 0.28)])
        k.loft(S, keys[i % 2])
        c, r = (xa + xb) / 2, (xb - xa) / 2
        k.prism([(c - r, z0 - 0.02), (c + r, z0 - 0.02), (c + r, z0 - 0.7), (c + r * 0.6, z0 - 1.25), (c, z0 - 1.45), (c - r * 0.6, z0 - 1.25), (c - r, z0 - 0.7)],
                y0 - 0.02, y0 + 0.22, keys[i % 2], axis="Y")


def house_c(s):
    """A high corner house: a steep swept roof on one side, a roof terrace with an awning on the other."""
    k, g = s.k, s.part("Glow")
    slab(k, HONEY, 24, 18, 0, 1.4, 0.3, 2.2, foot=True)
    x = -4.6
    a = Wall(k, STONE, 13.4, 15, 11.0, 12.6, 1.3, 30.0, 2.0, x, 0)
    a.band(1.4, 0.6, 0.3, GOLD)
    a.band(14.6, 1.0, 0.25, TEAL)
    a.crown(1.0, 1.1, 1.0)
    door(k, g, a.at("f", 0, 1.5), 4.6, 10.2)
    window(k, g, a.at("f", 0, 18.0), 3.2, 8.2)
    window(k, g, a.at("l", 0, 18.0), 3.0, 7.8)
    window(k, g, a.at("b", 0, 18.0), 3.0, 7.8)
    swept(k, GOLD, 15.2, 16.8, 30.3, 13.0, 2.2, x, 0)
    finial(k, x, 0, 42.8, 4.0, 0.62)
    b = Wall(k, HONEY, 12.0, 13, 10.6, 11.6, 1.3, 14.2, 1.8, 6.0, 0.6)
    b.band(1.42, 0.55, 0.28, GOLD)
    b.crown(0.8, 1.0, 0.9)
    window(k, g, b.at("f", 0.6, 4.6), 2.8, 7.0)
    window(k, g, b.at("r", 0, 4.6), 2.8, 7.0)
    for ex in (3.0, 9.8):                                      # the terrace: posts, an awning, two big jars
        k.tube([(ex, -3.6, 14.2), (ex, -3.6, 21.4)], 0.32, GOLD, 8)
        k.lathe([(0.7, 0), (0.6, 0.5), (0.35, 0.8)], 10, PALE, at=(ex, -3.6, 14.5))
    k.tube([(9.8, 4.6, 14.2), (9.8, 4.6, 23.6)], 0.32, GOLD, 8)
    awning(k, 6.0, -4.8, 5.4, 21.2, 24.0, 10.0, 5, ("gold_cream", "gold_coral"))
    jar(k, 8.6, 2.0, 14.5, 1.3, 3.4, "gold_coral")
    s.weight = 0.7


def jar(k, x, y, z, r, h, key=TEAL, band=GOLD):
    """A big smooth jar with a lid."""
    k.lathe([(r * 0.55, 0), (r * 0.92, h * 0.22), (r, h * 0.42), (r * 0.86, h * 0.62), (r * 0.52, h * 0.78), (r * 0.50, h * 0.84)], 14, key, at=(x, y, z))
    k.lathe([(r * 0.99, h * 0.36), (r * 1.07, h * 0.39), (r * 1.07, h * 0.47), (r * 0.97, h * 0.50)], 14, band, at=(x, y, z), caps=False)
    k.lathe([(r * 0.66, h * 0.82), (r * 0.70, h * 0.87), (r * 0.40, h * 0.94), (r * 0.12, h * 1.0), (r * 0.2, h * 1.06), (0, h * 1.12)], 14, band, at=(x, y, z))


def tower(s):
    """A slender round tower."""
    k, g = s.k, s.part("Glow")
    k.lathe([(6.8, 0), (6.8, 1.3), (6.4, 1.7), (5.9, 1.7), (5.9, 2.9), (5.5, 3.3)], 20, HONEY)
    a = Round(k, STONE, 5.3, 3.9, 3.0, 34.0)
    a.band(3.2, 0.7, 0.3, GOLD)
    a.band(17.4, 1.0, 0.25, TEAL)
    door(k, g, a.at(0, 3.1), 3.9, 9.2, step=False, deep=1.5)
    k.box((6.0, 3.0, 1.0), (0, -7.0, 0.5), PALE, 0.15)
    k.box((5.4, 2.2, 1.0), (0, -6.0, 1.4), PALE, 0.15)
    k.box((5.0, 1.8, 0.9), (0, -5.6, 2.4), PALE, 0.15)
    window(k, g, a.at(0, 21.4), 2.5, 7.6)
    window(k, g, a.at(0.5, 21.4), 2.5, 7.6)
    # the balcony: a flaring golden bowl, a smooth parapet
    k.lathe([(3.9, 0), (4.4, 0.8), (5.8, 1.9), (6.3, 2.5)], 20, GOLD, at=(0, 0, 32.0))
    k.lathe([(6.35, 0), (6.5, 0.2), (6.5, 2.2), (6.75, 2.4), (6.75, 2.9), (6.0, 2.9), (6.0, 0.6)], 18, PALE, at=(0, 0, 34.3))
    k.lathe([(6.4, 0), (6.68, 0.1), (6.68, 0.75), (6.4, 0.85)], 20, TEAL, at=(0, 0, 35.1), caps=False)
    b = Round(k, STONE, 3.7, 3.4, 34.0, 42.6)
    for f in (0, 0.5):
        window(k, g, b.at(f, 35.8), 2.0, 4.5, sill=False)
    zt = b.crown(1.2, 1.4)
    sepals(k, 0, 0, zt - 0.1, 4.8, 8.6)
    dome(k, 0, 0, zt - 0.1, 4.8, 8.6, sh=4.2, low=2)
    s.weight = 0.7


def colonnade(s):
    """Four great columns with arches between them, under a long golden roof."""
    k = s.k
    slab(k, HONEY, 33, 8.6, 0, 0.7, 0.18, 1.6, foot=True)
    slab(k, PALE, 31, 7.0, 0.6, 1.2, 0.16, 1.2)
    X = (-12.6, -4.2, 4.2, 12.6)
    for x in X:
        column(k, x, 0, 1.1, 15.0, 1.45)
    for a, b in zip(X, X[1:]):
        archbeam(k, STONE, (a + b) / 2, 4.2, 16.0, 2.6, 20.4, 3.6, n=10)
        for M in (FACE, Matrix.Identity(4)):
            rim(k, GOLD, archline(3.9, 16.0, 2.4, 8), 0.45, -0.3, 0.3, M @ Tr(((a + b) / 2 * (-1 if M is FACE else 1), 1.8, 0)))
    for e in (-1, 1):
        k.box((1.8, 3.6, 4.4), (e * 13.4, 0, 18.2), STONE, 0.12)
    slab(k, TEAL, 29.2, 4.3, 19.9, 20.8, 0.12, 0.5)
    slab(k, PALE, 30.0, 5.4, 20.7, 21.6, 0.18, 0.7)
    longroof(k, GOLD, 32, 7.8, 21.5, 4.6, 1.3)
    k.lathe([(1.3, 0), (0.9, 0.8), (0.6, 1.4), (0.9, 1.9)], 12, RICH, at=(0, 0, 25.2))
    sun(k, Tr((0, 0, 28.9)) @ FACE, 2.7, 12, t=0.34, both=True)
    s.weight = 0.7


def pavilion(s):
    """An open garden house: four columns and a lotus roof over a round seat with a lamp."""
    k, g = s.k, s.part("Glow")
    slab(k, HONEY, 18, 18, 0, 0.8, 0.2, 4.0, foot=True)
    slab(k, PALE, 15.6, 15.6, 0.7, 1.5, 0.2, 3.4)
    for x in (-5.4, 5.4):
        for y in (-5.4, 5.4):
            column(k, x, y, 1.4, 11.6, 1.05, sides=10)
    for i in range(4):
        M = Rot(PI / 2 * i, 4, "Z")
        P = archline(5.4, 12.9, 1.9, 8)
        k.loft([[M @ V(x, -5.4 - d, z) for d, z in ((0.9, zz), (0.9, 16.2), (-0.9, 16.2), (-0.9, zz))] for x, zz in P], STONE)
        rim(k, GOLD, archline(4.6, 12.95, 1.75, 8), 0.4, -0.3, 0.28, M @ Tr((0, -6.3, 0)) @ FACE)
    slab(k, TEAL, 13.0, 13.0, 15.4, 16.4, 0.12, 1.4)
    slab(k, GOLD, 13.9, 13.9, 16.3, 16.9, 0.14, 1.7)
    slab(k, PALE, 15.0, 15.0, 16.8, 17.9, 0.2, 2.0)
    sepals(k, 0, 0, 17.7, 7.0, 9.4)
    dome(k, 0, 0, 17.7, 7.0, 9.4, seg=3, sh=4.4, low=2)
    k.lathe([(2.9, 0), (2.9, 1.2), (3.2, 1.4), (3.2, 1.9), (2.9, 2.1), (1.3, 2.1), (1.0, 3.4), (1.3, 3.8)], 16, PALE, at=(0, 0, 1.4))
    lamp(k, g, 0, 0, 6.0, 1.5)
    s.weight = 0.7


def terracewall(s):
    """A low street wall between two bud-topped posts."""
    k = s.k
    slab(k, HONEY, 19, 4.0, 0, 0.8, 0.2, 1.2, foot=True)
    w = Wall(k, STONE, 16, 2.6, 16, 2.1, 0.7, 4.6, 0.4)
    slab(k, TEAL, 15.6, 2.7, 3.6, 4.3, 0.1, 0.4)
    slab(k, PALE, 15.8, 3.1, 4.3, 5.2, 0.18, 0.6)
    for f in "fb":
        sun(k, w.at(f, 0, 2.1), 1.35, 8, t=0.16)
    for e in (-1, 1):
        p = Wall(k, STONE, 3.4, 3.4, 2.9, 2.9, 0.7, 6.4, 0.7, e * 8.0, 0)
        p.band(0.8, 0.45, 0.2, GOLD, 0.1)
        slab(k, PALE, 3.8, 3.8, 6.2, 7.0, 0.16, 0.9, e * 8.0, 0)
        dome(k, e * 8.0, 0, 6.95, 1.55, 3.0, lobes=6, seg=3, sh=1.6)


# ---------------------------------------------------------------------------
# Street furniture
# ---------------------------------------------------------------------------

def sunfountain(s):
    """A lotus basin, two bowls and a little golden sun; the water falls in four broad sheets."""
    k, w = s.k, s.part("Water")
    k.lathe([(9.2, 0), (9.2, 0.5), (8.8, 0.8)], 28, HONEY)
    k.lathe([(8.3, 0.6), (8.6, 1.4), (8.9, 2.3), (8.9, 2.8), (8.6, 3.0), (7.9, 3.0), (7.7, 2.8), (7.5, 1.0), (0.5, 0.9)], 28, PALE)
    k.lathe([(8.72, 1.45), (8.98, 1.55), (9.02, 2.1), (8.8, 2.2)], 28, TEAL, caps=False)
    w.lathe([(7.72, 0), (4.0, 0.06), (0, 0.06)], 28, "gold_water", at=(0, 0, 2.35))
    k.lathe([(2.6, 0.8), (2.4, 2.6), (1.5, 3.4), (1.3, 5.2), (1.6, 6.0), (3.6, 6.9), (4.6, 7.7), (4.7, 8.1), (4.4, 8.3), (4.0, 8.0), (0.8, 7.6)], 20, PALE)
    k.lathe([(1.40, 0), (1.72, 0.15), (1.72, 0.6), (1.40, 0.75)], 16, GOLD, at=(0, 0, 4.2), caps=False)
    w.lathe([(4.1, 0), (0, 0.05)], 20, "gold_water", at=(0, 0, 8.0))
    k.lathe([(1.3, 7.6), (1.0, 8.8), (0.8, 10.2), (1.6, 10.8), (2.4, 11.5), (2.45, 11.8), (2.2, 11.95), (1.9, 11.7), (0.5, 11.5)], 16, GOLD)
    w.lathe([(2.0, 0), (0, 0.04)], 16, "gold_water", at=(0, 0, 11.72))
    for i in range(4):                                         # sheets
        a0 = TAU * (i + 0.5) / 4
        for path, wd in (([(4.3, 8.22), (4.95, 8.25), (5.5, 7.3), (5.9, 5.2), (6.1, 2.3)], 0.30), ([(2.1, 11.9), (2.6, 11.9), (3.0, 11.0), (3.2, 9.6), (3.25, 8.0)], 0.32)):
            S = []
            for r, z in path:
                S.append([V(math.cos(a0 + wd * u) * r, math.sin(a0 + wd * u) * r, z) for u in (-1, -0.33, 0.33, 1)] +
                         [V(math.cos(a0 + wd * u) * (r - 0.22), math.sin(a0 + wd * u) * (r - 0.22), z - 0.12) for u in (1, 0.33, -0.33, -1)])
            w.loft(S, "gold_fall")
    k.lathe([(0.8, 11.4), (0.55, 12.4), (0.8, 13.0), (0.4, 13.3)], 12, GOLD)
    sun(k, Tr((0, 0, 15.2)) @ FACE, 2.6, 12, t=0.34, both=True)
    s.weight = 0.8


def goldstatue(s):
    """A seated guardian: a lion with a mane of sun rays and folded golden wings."""
    k = s.k
    slab(k, HONEY, 9.0, 10.0, 0, 1.0, 0.2, 1.4, foot=True, n=2)
    p = Wall(k, STONE, 7.8, 8.8, 7.2, 8.2, 0.9, 2.8, 1.1)
    p.band(1.6, 0.6, 0.15, TEAL, 0.1)
    slab(k, PALE, 8.0, 9.0, 2.7, 3.4, 0.18, 1.3, n=2)
    z = 3.4
    G = GOLD
    k.tube(sm([V(0, 2.0, z + 1.0), V(0, 1.4, z + 2.4), V(0, 0.4, z + 4.4), V(0, -0.5, z + 6.4)]), [1.9, 2.15, 2.25, 2.2, 2.1, 2.0, 1.85, 1.65, 1.4, 1.2], G, 11)
    ell(k, G, (0, -0.55, z + 4.1), (1.75, 1.5, 2.1), 10, 6)
    for e in (-1, 1):
        ell(k, G, (e * 1.75, 1.0, z + 1.65), (1.2, 2.2, 1.75), 10, 6)
        ell(k, G, (e * 2.0, -1.0, z + 0.5), (0.75, 1.5, 0.55), 10, 5)
        k.tube([V(e * 0.85, -0.5, z + 5.3), V(e * 0.98, -1.05, z + 4.6), V(e * 1.08, -1.45, z + 3.5), V(e * 1.12, -1.75, z + 2.1), V(e * 1.12, -2.0, z + 0.3)], [0.35, 0.88, 0.95, 0.76, 0.66], G, 10)
        ell(k, G, (e * 1.12, -2.55, z + 0.5), (0.82, 1.15, 0.56), 10, 5)
        k.lathe([(0.66, 0), (0.80, 0.04), (0.78, 0.46), (0.64, 0.5)], 10, TEAL, at=(e * 1.12, -1.98, z + 1.0), caps=False)
        # folded wings: three long feathers a side
        for i, (L, wd, a, up) in enumerate(((6.8, 2.2, 0.55, 4.4), (5.6, 2.0, 0.85, 4.0), (4.4, 1.8, 1.15, 3.7))):
            F = Tr((e * (1.85 + 0.12 * i), -0.7, z + up)) @ Rot(-e * 0.42, 4, "Z") @ Rot(-a, 4, "X") @ Rot(e * PI / 2 * -1, 4, "Z")
            petal(k, RICH if i % 2 else G, F, L, wd, 0.10, 0.28, 5)
    # collar and pendant
    k.lathe([(1.55, -0.45), (2.08, -0.25), (2.08, 0.15), (1.5, 0.4)], 14, TEAL, M=Tr((0, -0.55, z + 5.7)) @ Rot(0.30, 4, "X"), caps=False)
    sun(k, Tr((0, -2.08, z + 4.5)) @ FACE @ Rot(-0.15, 4, "X"), 0.95, 8, t=0.16)
    # mane: two rings of broad rays
    H = Tr((0, -0.9, z + 7.9)) @ FACE
    k.lathe([(2.0, -0.5), (2.2, 0.0), (1.9, 0.5), (0, 0.6)], 12, RICH, M=H @ OUT)
    for n, r0, r1, wd, y, key, off in ((11, 1.7, 3.7, 1.42, -0.45, RICH, 0.0), (11, 1.45, 2.95, 1.20, 0.10, G, 0.5)):
        for i in range(n):
            a = TAU * (i + off) / n + PI / 2
            M = H @ Rot(-(a - PI / 2), 4, "Y") @ Tr((0, y, r0))
            petal(k, key, M, r1 - r0, wd, -0.18, 0.26, 4)
    # head
    at = lambda x, y, zz: (x, -0.9 + y, z + 7.9 + zz)
    ell(k, G, at(0, -0.75, 0), (1.62, 1.25, 1.55), 14, 7)
    ell(k, G, at(0, -1.75, -0.50), (0.92, 0.75, 0.62), 12, 6)
    k.tube([at(0, -1.55, 0.75), at(0, -2.02, 0.2), at(0, -2.25, -0.25)], [0.42, 0.40, 0.36], G, 10)
    k.prism([(-0.42, 0.2), (0.42, 0.2), (0.16, -0.2), (-0.16, -0.2)], -0.2, 0.22, "gold_teal_deep", axis="Y", bevel=0.07, M=Tr(at(0, -2.56, -0.24)))
    ell(k, G, at(0, -1.55, -1.02), (0.62, 0.6, 0.38), 12, 6)
    k.tube([at(0, -2.60, -0.42), at(0, -2.52, -0.74)], 0.06, "gold_shade", 5)
    for e in (-1, 1):                                         # a quiet smile
        k.tube([at(0, -2.50, -0.74), at(e * 0.26, -2.46, -0.86), at(e * 0.56, -2.28, -0.78), at(e * 0.82, -1.98, -0.50)], [0.075, 0.075, 0.07, 0.04], "gold_shade", 6)
    for e in (-1, 1):
        E = Tr(at(e * 0.72, -1.72, 0.32)) @ Rot(e * 0.34, 4, "Z") @ Rot(e * 0.06, 4, "Y")
        ell(k, "gold_cream", (0, 0, 0), (0.42, 0.22, 0.27), 10, 4, E)
        ell(k, "gold_teal_deep", (-e * 0.03, -0.12, 0), (0.22, 0.15, 0.25), 10, 4, E)
        k.tube([E @ V(-0.50, 0.0, 0.02), E @ V(-0.22, -0.17, 0.27), E @ V(0.22, -0.17, 0.27), E @ V(0.50, 0.0, 0.02)], [0.08, 0.13, 0.13, 0.08], RICH, 6)
        petal(k, G, Tr(at(e * 1.12, -0.6, 1.0)) @ Rot(e * 0.45, 4, "Y") @ FACE, 1.25, 1.15, 0.15, 0.3, 4)
    # the brow band with a small sun
    k.tube(sm([V(*at(-1.45, -1.0, 0.82)), V(*at(-0.8, -1.72, 1.0)), V(*at(0, -1.95, 1.08)), V(*at(0.8, -1.72, 1.0)), V(*at(1.45, -1.0, 0.82))]), 0.2, TEAL, 8)
    # tail round the side
    k.tube(sm([V(0.6, 3.0, z + 0.6), V(2.4, 3.3, z + 0.5), V(3.4, 2.0, z + 0.5), V(3.3, 0.2, z + 0.5)]), [0.42] * 8 + [0.36, 0.3], G, 5, caps=False)
    ell(k, RICH, (3.25, -0.6, z + 0.55), (0.55, 1.05, 0.5), 8, 5)
    s.weight = 1.0


def streetlamp(s):
    k, g = s.k, s.part("Glow")
    slab(k, HONEY, 3.2, 3.2, 0, 0.6, 0.14, 0.8, foot=True)
    k.lathe([(1.2, 0), (1.25, 0.2), (0.8, 0.7), (0.55, 1.2)], 12, PALE, at=(0, 0, 0.55))
    k.lathe([(0.42, 0), (0.30, 5.4), (0.42, 5.9)], 10, GOLD, at=(0, 0, 1.6))
    k.lathe([(0.40, 0), (0.62, 0.15), (0.62, 0.75), (0.38, 0.9)], 12, TEAL, at=(0, 0, 3.6), caps=False)
    lamp(k, g, 0, 0, 8.0, 1.25)


def carpet(k, p0, p1, r, key, band=GOLD):
    p0, p1 = Vector(p0), Vector(p1)
    k.tube([p0, p1], r, key, 12)
    for a, b in ((0.06, 0.12), (0.88, 0.94)):
        k.tube([p0.lerp(p1, a), p0.lerp(p1, b)], r * 1.06, band, 12)
    k.tube([p0.lerp(p1, 0.46), p0.lerp(p1, 0.54)], r * 1.09, "gold_wood", 10)
    d = (p1 - p0).normalized()
    for p, e in ((p0, -1), (p1, 1)):                          # rolled end: a smaller, paler roll inside
        k.tube([p, p + d * e * 0.10], r * 0.62, "gold_cream", 12)


def marketstall(s):
    k = s.k
    slab(k, HONEY, 15.6, 10.6, 0, 0.5, 0.14, 1.4, foot=True)
    for x in (-6.4, 6.4):
        for y, h in ((-3.9, 9.4), (3.9, 11.8)):
            k.tube([(x, y, 0.4), (x, y, h)], [0.42, 0.34], GOLD, 8)
            k.lathe([(0.85, 0), (0.75, 0.5), (0.42, 0.8)], 10, PALE, at=(x, y, 0.45))
    k.tube([(-6.9, -3.9, 9.2), (6.9, -3.9, 9.2)], 0.24, GOLD, 8)
    k.tube([(-6.9, 3.9, 11.6), (6.9, 3.9, 11.6)], 0.24, GOLD, 8)
    awning(k, 0, -5.4, 4.6, 9.3, 12.2, 15.2, 5)
    # the back cloth with a sun
    k.box((12.4, 0.25, 8.4), (0, 3.9, 6.9), "gold_coral", 0.06)
    k.box((12.5, 0.4, 0.7), (0, 3.9, 3.0), GOLD, 0.08)
    sun(k, Tr((0, 3.8, 6.9)) @ FACE, 2.7, 12, t=0.2)
    sun(k, Tr((0, 4.0, 6.9)), 2.7, 8, t=0.2)
    # counter
    w = Wall(k, STONE, 9.0, 3.2, 8.6, 2.8, 0.4, 3.4, 0.6, -1.4, -1.2)
    w.band(2.5, 0.5, 0.12, TEAL, 0.08)
    slab(k, "gold_wood", 9.8, 3.9, 3.3, 3.9, 0.12, 0.7, -1.4, -1.2)
    jar(k, -4.4, -1.2, 3.85, 1.1, 2.7, TEAL)
    jar(k, 5.0, -2.6, 0.45, 1.45, 4.0, "gold_cream", TEAL)
    jar(k, 4.4, 1.0, 0.45, 1.3, 3.4, "gold_coral")
    carpet(k, (-2.4, -1.6, 4.45), (2.6, -1.6, 4.45), 0.62, "gold_coral")
    carpet(k, (-2.2, -0.35, 4.45), (2.4, -0.35, 4.45), 0.62, "gold_teal")
    carpet(k, (-5.7, 1.4, 0.5), (-5.9, 3.0, 7.4), 0.72, "gold_coral")
    carpet(k, (-4.0, 1.2, 0.5), (-4.1, 3.0, 6.4), 0.70, "gold_cream", TEAL)
    s.weight = 0.9


def banner(s):
    k = s.k
    slab(k, HONEY, 3.6, 3.6, 0, 0.7, 0.16, 0.9, foot=True)
    k.lathe([(1.35, 0), (1.35, 0.4), (0.8, 1.0), (0.5, 1.4)], 12, PALE, at=(0, 0, 0.6))
    k.tube([(0, 0, 1.4), (0, 0, 13.0)], [0.32, 0.24], GOLD, 10)
    k.tube(sm([V(-2.6, 0, 12.5), V(-1.6, 0, 12.0), V(0, 0, 11.9), V(1.6, 0, 12.0), V(2.6, 0, 12.5)]), 0.22, GOLD, 8)
    cloth(k, Tr((0, -0.42, 12.05)) @ FACE, 3.9, 9.0)
    finial(k, 0, 0, 12.8, 2.0, 0.42)


def planter(s):
    """A small tree of beaten gold, trained like a bonsai: three crowns of a few large leaves on a bending trunk."""
    k = s.k
    slab(k, HONEY, 5.8, 5.8, 0, 0.6, 0.15, 1.4, foot=True)
    tier(k, STONE, [(4.4, 4.4, 0.5), (5.4, 5.4, 2.9)], 1.3)
    slab(k, TEAL, 5.6, 5.6, 1.9, 2.6, 0.1, 1.4)
    slab(k, PALE, 6.1, 6.1, 2.8, 3.4, 0.15, 1.6)
    ell(k, "gold_sand", (0, 0, 3.3), (2.4, 2.4, 0.5), 16, 6)
    k.tube(sm([V(0.2, 0, 3.2), V(-0.7, 0, 5.0), V(0.3, 0.1, 7.0), V(0.0, 0, 9.4)]), [0.78, 0.66, 0.58, 0.54, 0.5, 0.46, 0.42, 0.36, 0.3, 0.24], "gold_wood", 10)
    k.tube(sm([V(-0.5, 0, 5.2), V(-1.7, -0.3, 6.2), V(-2.4, -0.3, 6.9)]), [0.4, 0.36, 0.32, 0.3, 0.28, 0.25, 0.2], "gold_wood", 8)
    k.tube(sm([V(0.1, 0, 6.5), V(1.4, 0.3, 7.1), V(2.4, 0.2, 8.0)]), [0.38, 0.34, 0.3, 0.28, 0.26, 0.24, 0.2], "gold_wood", 8)
    for x, y, z, q, tw in ((-2.5, -0.3, 6.7, 0.80, 0.1), (2.5, 0.2, 7.8, 0.80, 0.55), (0, 0, 9.2, 1.0, 0.3)):     # few, large leaves
        lotus(k, RICH, x, y, z, 0.12, 6, 3.3 * q, 1.9 * q, 0.40, 1.15, 0.22, rot=tw)
        lotus(k, GOLD, x, y, z + 0.1, 0.10, 5, 2.7 * q, 1.7 * q, 0.40, 0.50, 0.22, rot=tw + 0.5)
        petal(k, GOLD, Tr((x, y, z)), 2.7 * q, 1.4 * q, 0.10, 0.2)
    s.weight = 1.0


def treasure(s):
    """An open chest with bars of gold, a crown on a cushion and a goblet."""
    k = s.k
    x0 = -1.6
    tier(k, "gold_wood", [(6.0, 3.8, 0.0), (6.6, 4.3, 3.0)], 0.4, x0, 0.8)
    for x in (-2.3, 2.3):
        tier(k, GOLD, [(0.8, 4.1, 0.0), (0.8, 4.6, 3.05)], 0.12, x0 + x, 0.8)
    slab(k, GOLD, 6.9, 4.6, 2.7, 3.25, 0.1, 0.45, x0, 0.8)
    slab(k, "gold_shade", 6.0, 3.7, 3.2, 3.34, 0.04, 0.3, x0, 0.8)
    k.box((1.3, 0.4, 1.4), (x0, -1.45, 2.5), TEAL, 0.14)
    # the lid, thrown back
    L = Tr((x0, 3.0, 3.1)) @ Rot(-1.95, 4, "X") @ Tr((0, -2.2, 0))
    arc = lambda q: [(2.25 * q * math.cos(PI * i / 8), 1.7 * q * math.sin(PI * i / 8)) for i in range(9)]
    k.prism(arc(1.0), -3.35, 3.35, "gold_wood", axis="X", M=L)
    for x in (-2.9, 0, 2.9):
        k.prism(arc(1.06), x - 0.42, x + 0.42, GOLD, axis="X", M=L)

    def bar(x, y, z, yaw=0.0, key=GOLD, tilt=0.0):
        M = Tr((x, y, z)) @ Rot(yaw, 4, "Z") @ Rot(tilt, 4, "Y")
        k.loft([[M @ V(sx * w, sy * d, h) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, h in ((1.15, 0.55, 0), (0.98, 0.38, 0.72))], key, bevel=0.07)
    for x, y, z, a, key in ((-1.7, 0.2, 0, 0.0, GOLD), (0.75, 0.2, 0, 0.0, RICH), (-1.7, 1.5, 0, 0.0, RICH), (0.75, 1.5, 0, 0.0, GOLD), (-1.1, 0.8, 0.72, 0.35, GOLD), (1.3, 0.9, 0.72, -0.5, GOLD), (0.1, 0.9, 1.44, 0.15, GOLD)):
        bar(x0 + x + 0.4, y, 3.3 + z, a, key)
    for x, y, z, a, key in ((4.0, 1.6, 0, 0.1, GOLD), (4.2, 3.0, 0, -0.1, RICH), (4.1, 2.3, 0.72, 0.5, GOLD)):
        bar(x, y, z, a, key)
    # crown on a cushion
    cx, cy = 3.6, -2.0
    tier(k, "gold_coral", [(2.6, 2.6, 0.0), (3.5, 3.5, 0.45), (3.5, 3.5, 0.65), (2.4, 2.4, 1.1)], 0.7, cx, cy)
    k.lathe([(1.12, 0), (1.2, 0.12), (1.2, 0.42), (1.12, 0.55), (0.98, 0.55), (0.98, 0)], 20, GOLD, at=(cx, cy, 1.0), caps=False)
    for i in range(6):
        petal(k, GOLD, Tr((cx, cy, 1.45)) @ Rot(TAU * i / 6 + PI, 4, "Z") @ Tr((0, 1.06, 0)) @ Rot(-0.12, 4, "X"), 1.5 if i == 0 else 1.15, 1.05, 0.2, 0.12, 4)
    ell(k, TEAL, (cx, cy, 1.55), (0.95, 0.95, 0.7), 14, 6)
    # goblet
    k.lathe([(0.75, 0), (0.75, 0.15), (0.2, 0.4), (0.18, 1.2), (0.55, 1.5), (0.86, 2.1), (0.90, 2.9), (0.78, 2.9), (0.6, 2.5), (0, 2.4)], 14, GOLD, at=(-0.2, -3.0, 0))
    k.lathe([(0.86, 0), (0.95, 0.06), (0.97, 0.36), (0.9, 0.42)], 14, TEAL, at=(-0.2, -3.0, 2.15), caps=False)
    s.weight = 1.1


def streettile(s):
    """A sun laid into the street."""
    k = s.k
    F = Rot(PI / 2, 4, "X")                                    # lays a wall frame flat, face up
    k.lathe([(2.55, 0), (2.5, 0.06), (0, 0.06)], 24, "gold_sand")
    k.lathe([(1.12, 0.05), (1.06, 0.14), (0, 0.14)], 16, GOLD)
    for i in range(8):
        rays(k, TEAL if i % 2 else GOLD, F, TAU * i / 8, 1.25, 2.32, 0.86, 0.0, 0.11)


def sunplaza(s):
    """A great sun laid into a square: a disc, rays and a ring of pale stone, flat enough to run over."""
    k = s.k
    F = Rot(PI / 2, 4, "X")
    k.lathe([(17.0, 0), (16.9, 0.08), (15.2, 0.08)], 40, GOLD, caps=False)
    k.lathe([(15.25, 0), (15.2, 0.12), (0, 0.12)], 40, PALE)
    k.lathe([(13.6, 0.10), (13.55, 0.16), (12.9, 0.16), (12.85, 0.10)], 40, TEAL, caps=False)
    k.lathe([(4.6, 0.10), (4.5, 0.20), (0, 0.20)], 28, GOLD)
    for i in range(16):
        rays(k, GOLD if i % 2 == 0 else TEAL, F, TAU * i / 16, 5.1, 12.2 if i % 2 == 0 else 9.4, 2.6 if i % 2 == 0 else 1.6, 0.0, 0.17)
    s.weight = 0.55


def pavement(s):
    """A stretch of side street: pale slabs between golden kerbs. It runs along Y."""
    k = s.k
    for x in (-4.6, 4.6):
        k.box((0.8, 16.0, 0.16), (x, 0, 0.08), GOLD, 0.0)
    for i in range(4):
        for x in ((-2.1, 2.1) if i % 2 else (0,)):
            w = 4.1 if i % 2 else 8.3
            k.box((w, 3.85, 0.11), (x, -6 + 4 * i, 0.055), PALE if i % 2 else "gold_rose", 0.0)
    s.weight = 0.7


def hanginglight(s):
    """A big lotus lantern on a long golden rod-chain; the top is at the highest z."""
    k, g = s.k, s.part("Glow")
    top = 22.0
    k.lathe([(0.35, -0.9), (1.5, -0.35), (1.7, 0)], 12, RICH, at=(0, 0, top))
    z = top - 0.7
    for i in range(3):                                          # three long links with a collar between them
        z1 = z - 3.9
        k.tube([(0, 0, z), (0, 0, z1)], 0.2, GOLD, 8)
        k.lathe([(0.2, -0.45), (0.52, -0.1), (0.52, 0.25), (0.2, 0.6)], 10, TEAL if i % 2 else RICH, at=(0, 0, z1), caps=False)
        z = z1
    # lantern: roof, glowing body, petals, drop
    k.lathe([(0.25, 2.0), (0.6, 1.2), (1.3, 0.55), (2.5, 0.12), (2.75, -0.2), (2.4, -0.45), (1.5, -0.45)], 16, GOLD, at=(0, 0, z - 1.7))
    zb = z - 2.0
    g.lathe([(1.6, 0), (2.05, -1.3), (1.95, -2.9), (1.3, -4.4)], 16, LIT, at=(0, 0, zb - 0.1))
    for i in range(6):                                          # broad ribs, bent with the body
        a = TAU * i / 6
        d, o = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        k.loft([[d * r0 + o * 0.17 + UP * zz, d * (r0 + 0.24) + o * 0.12 + UP * zz, d * (r0 + 0.24) - o * 0.12 + UP * zz, d * r0 - o * 0.17 + UP * zz]
                for r0, zz in ((1.5, zb), (1.98, zb - 1.4), (1.88, zb - 3.0), (1.2, zb - 4.5))], GOLD)
    k.lathe([(1.75, 0.5), (1.6, 0), (1.0, -0.8), (0.4, -1.2), (0.55, -1.7), (0.0, -2.6)], 16, GOLD, at=(0, 0, zb - 4.4))
    lotus(k, TEAL, 0, 0, zb - 4.15, 1.62, 6, 2.5, 1.75, 0.45, 0.30, 0.14, rot=0.5, m=4)


MODELS = {
    "SunPalace": sunpalace, "CityGateArch": citygate, "House_A": house_a, "House_B": house_b, "House_C": house_c, "Tower": tower,
    "Colonnade": colonnade, "Pavilion": pavilion, "TerraceWall": terracewall, "SunFountain": sunfountain, "GoldStatue": goldstatue,
    "StreetLamp": streetlamp, "MarketStall": marketstall, "Banner": banner, "Planter": planter, "TreasureHeap": treasure,
    "StreetTile": streettile, "HangingLight": hanginglight,
    "SunPlaza": sunplaza, "Pavement": pavement,
}


# ---------------------------------------------------------------------------
# Only what a player can see: every wall, tower and roof is a solid that stands in another one, and the buried faces would take
# more than half of the texture sheets.
# ---------------------------------------------------------------------------

def sphere(n):
    """n directions, evenly spread."""
    return [Vector((math.cos(i * 2.39996) * math.sqrt(1 - z * z), math.sin(i * 2.39996) * math.sqrt(1 - z * z), z)) for i in range(n) for z in (1 - (2 * i + 1) / n,)]


def mesh(kit, name):
    """Kit.to_object, for a kit whose faces already look outwards: loose strips would be turned at random."""
    bmesh.ops.triangulate(kit.bm, faces=kit.bm.faces[:])
    me = bpy.data.meshes.new(name)
    kit.bm.to_mesh(me)
    kit.bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(name, me)
    B.link_obj(o)
    for k in kit.keys:
        me.materials.append(B.paint_material(k))
    return o


def seen(fn, front_only=False):
    """The builder, without the faces nobody can see. front_only: its back stands against the rock."""
    dirs = [d for d in sphere(170) if d.z > -0.92 and not (front_only and d.y > 0.12)]

    def solid(kits):
        verts, tris = [], []
        for n, bm in kits.items():
            if n != "Water":
                bm.verts.ensure_lookup_table()
                bm.verts.index_update()
                base = len(verts)
                verts += [v.co.copy() for v in bm.verts]
                tris += [[base + loop.vert.index for loop in t] for t in bm.calc_loop_triangles()]
        return BVHTree.FromPolygons(verts, tris)

    def visible(tree, points, nrm):
        for d in dirs:
            if d.dot(nrm) > 0.04:
                for q in points:
                    if q.z + d.z * 10 > 0.8 and tree.ray_cast(q, d)[0] is None:
                        return True
        return False

    def hollow(bm, tree):
        """Tops and undersides that only show a rim lose their middle."""
        for f in [f for f in bm.faces if abs(f.normal.z) > 0.95 and len(f.verts) > 3 and f.calc_area() > 8]:
            vs, nrm = [v.co.copy() for v in f.verts], f.normal.copy()
            lo, hi = Vector(map(min, zip(*vs))), Vector(map(max, zip(*vs)))
            c, half = (lo + hi) / 2, (hi - lo) / 2
            for t in (0.7, 1.3, 2.2, 3.5, 5.5, 8.0):
                if min(half.x, half.y) < t + 0.8:
                    break
                q = Vector(((half.x - t) / half.x, (half.y - t) / half.y, 1))
                inner = [Vector((c.x + (v.x - c.x) * q.x, c.y + (v.y - c.y) * q.y, v.z)) for v in vs]
                pts = [c.lerp(v, w) + nrm * 0.02 for v in inner for w in (0.25, 0.5, 0.75, 1.0)]
                pts += [c.lerp(v.lerp(u, 0.5), w) + nrm * 0.02 for v, u in zip(inner, inner[1:] + inner[:1]) for w in (0.3, 0.6, 0.85, 1.0)]
                if visible(tree, pts, nrm):
                    continue
                mat = f.material_index
                bm.faces.remove(f)
                sides = {}                                     # in four strips: a ring would waste its middle on the sheet
                for i, v in enumerate(vs):
                    j = (i + 1) % len(vs)
                    m = ((v + vs[j]) / 2 - c)
                    side = sides.setdefault((abs(m.x) / half.x > abs(m.y) / half.y, m.x > 0 if abs(m.x) / half.x > abs(m.y) / half.y else m.y > 0), {})
                    at = lambda k, r: side.setdefault((k, r), None) or side.__setitem__((k, r), bm.verts.new((vs, inner)[r][k])) or side[k, r]
                    strip = bm.faces.new((at(i, 0), at(j, 0), at(j, 1), at(i, 1)))
                    strip.material_index = mat
                    strip.normal_update()
                    if strip.normal.dot(nrm) < 0:
                        strip.normal_flip()
                break

    def build(s):
        fn(s)
        for kit in s.kits.values():
            bmesh.ops.recalc_face_normals(kit.bm, faces=kit.bm.faces[:])
        tree = solid({n: kit.bm for n, kit in s.kits.items()})
        for n, kit in s.kits.items():
            hollow(kit.bm, tree)
            kit.bm.normal_update()
        objs = {n: mesh(kit, n) for n, kit in s.kits.items() if len(kit.bm.faces)}
        for o in objs.values():
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.normal_update()
            gone = []
            for f in bm.faces:
                a, b, c = (v.co for v in f.verts)
                m = 2 + min(10, int(math.sqrt(f.calc_area()) * 1.2))    # points all over the face, more on a big one
                pts = [a * u + b * v + c * (1 - u - v) + f.normal * 0.02 for i in range(m) for j in range(m - i)
                       for u, v in (((i + 0.12) / (m - 1 + 0.36), (j + 0.12) / (m - 1 + 0.36)),)]
                if not visible(tree, pts, f.normal):
                    gone.append(f)
            bmesh.ops.delete(bm, geom=gone, context="FACES")
            bm.to_mesh(o.data)
            bm.free()
        s.kits.clear()
        s.extras.append(lambda: list(objs.values()))
    return build


# The game's rule for names (Assets.luau): with Arch, Gate or House in it you can walk under, into or up a model, so the stairs of the
# palace, the columns and the garden house have one.
NAMES = {"SunPalace": "SunPalaceGate", "Colonnade": "ColonnadeArch", "Pavilion": "PavilionArch", "GoldStatue": "Statue"}
MODELS = {"Gold" + NAMES.get(n, n): seen(fn, n == "SunPalace") for n, fn in MODELS.items()}     # W2_GoldHouse_A, W2_GoldStatue
PACKS = {                                                      # a texture sheet each
    "Zone9Palace": ["GoldSunPalaceGate"],
    "Zone9Houses": ["GoldHouse_A", "GoldHouse_B"],
    "Zone9Towers": ["GoldHouse_C", "GoldTower"],
    "Zone9Gate": ["GoldCityGateArch"],
    "Zone9Garden": ["GoldColonnadeArch", "GoldPavilionArch", "GoldSunPlaza", "GoldPavement"],
    "Zone9Street": ["GoldStatue", "GoldStreetLamp", "GoldMarketStall", "GoldBanner", "GoldPlanter", "GoldTreasureHeap", "GoldStreetTile", "GoldHangingLight",
                    "GoldSunFountain", "GoldTerraceWall"],
}
