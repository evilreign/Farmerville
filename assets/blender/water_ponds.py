"""The ponds of the Water Feature Crate: rainbow koi pond (the 1% find), koi pond, frog pond and small pond.

Not run on its own: water_crate.py bakes, checks and pictures them (see there). Clips: assets/animation/decor_water.py, which also says where
every animal, lily pad and bamboo stands, so that the models and the clips agree.
"""
import math
import os
import sys

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import water_grand as G
import water_small as S
from decor_pack import TAU, ball, bloom, curve, pebble, sheet

sys.path.insert(0, os.path.join(os.path.dirname(D.HERE), "animation"))
import decor_water as A  # noqa: E402

T, R = Matrix.Translation, Matrix.Rotation
sol, srgb = D.sol, D.srgb
UP = Vector((0, 0, 1))


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def far(N, cx, cy, squash=1.0):
    dx, dy = N.math("SUBTRACT", N.x, cx), N.math("MULTIPLY", N.math("SUBTRACT", N.y, cy), squash)
    return N.math("SQRT", N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", dy, dy)))


def k_pool(N, deep, mid, edge, r0, r1, cx=0.0, cy=0.0, squash=1.0, shine=0.3):
    """The floor of a pond: dark in the middle, pale at the shore, with the net of light that ripples throw on it."""
    r = N.math("ADD", far(N, cx, cy, squash), N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.8, 3.0), 0.5), 1.6))
    col = N.mix(N.maprange(r, r0 * 0.3, r0), srgb(deep), srgb(mid))
    col = N.mix(N.maprange(r, r0, r1), col, srgb(edge))
    net = N.voronoi(N.obj, 1.15, "DISTANCE_TO_EDGE", 1.0)
    return N.mix(N.maprange(net.outputs["Distance"], 0.075, 0.0, 0.0, shine), col, N.lighten(col, 0.6))


def k_opal(N, colors, r0, r1, dark):
    """Mother-of-pearl: the rainbow turns round the middle and swirls outward, over deep blue."""
    r = far(N, 0.0, 0.0)
    a = N.math("ARCTAN2", N.y, N.x)
    u = N.math("ADD", N.math("ADD", N.math("DIVIDE", a, TAU), N.math("MULTIPLY", r, 0.09)), N.math("MULTIPLY", N.vnoise(N.obj, 0.5, 3.0), 0.5))
    u = N.math("FRACT", N.math("ADD", u, 1.0))
    n = len(colors)
    col = srgb(colors[0])
    for i in range(1, n + 1):
        col = N.mix(N.maprange(u, (i - 1) / n, i / n), col, srgb(colors[i % n]))
    v = N.voronoi(N.obj, 2.6, "F1", 1.0)
    e = N.voronoi(N.obj, 2.6, "DISTANCE_TO_EDGE", 1.0)
    col = N.mix(N.maprange(N.red(v.outputs["Color"]), 0.0, 1.0, 0.0, 0.4), col, N.lighten(col, 0.7))
    col = N.mix(N.maprange(r, r1, r0), col, srgb(dark))
    return N.mix(N.maprange(e.outputs["Distance"], 0.035, 0.0, 0.0, 0.6), col, (1.0, 0.98, 0.93, 1.0))


HUES = ((255, 72, 84), (255, 146, 44), (255, 212, 52), (74, 208, 104), (56, 176, 250), (112, 108, 250), (208, 96, 246))      # red to violet
PASTEL = tuple(tuple(round(c + (255 - c) * 0.62) for c in h) for h in HUES)
D.B.KINDS.update(wp_pool=k_pool, wp_opal=k_opal)
P = {
    "wp_opal": ("wp_opal", dict(colors=HUES, r0=2.6, r1=6.4, dark=(26, 40, 104))),
    "wp_koibed": ("wp_pool", dict(deep=(34, 92, 104), mid=(70, 138, 132), edge=(176, 184, 150), r0=3.0, r1=4.8, cx=1.5)),
    "wp_frogbed": ("wp_pool", dict(deep=(38, 88, 74), mid=(86, 140, 92), edge=(176, 176, 116), r0=3.4, r1=5.4, squash=1.2)),
    "wp_pondbed": ("wp_pool", dict(deep=(38, 100, 122), mid=(88, 158, 156), edge=(222, 202, 150), r0=4.2, r1=6.6, squash=1.4)),
    "wp_rock_a": sol((150, 146, 166), (182, 178, 194), 1.4), "wp_rock_b": sol((172, 162, 160), (206, 198, 190), 1.4), "wp_rock_c": sol((132, 130, 152), (164, 162, 182), 1.4), "wp_rock_d": sol((190, 176, 160), (220, 208, 190), 1.4), "wp_rock_e": sol((128, 140, 158), (162, 174, 188), 1.4),
    "wp_bank": sol((92, 142, 62), (138, 188, 84), 1.2), "wp_mud": sol((128, 98, 66), (166, 132, 92), 1.6), "wp_shore": sol((206, 180, 130), (238, 216, 168), 1.8),
    "wp_reed": sol((74, 134, 62), (124, 180, 82), 1.0), "wp_cattail": sol((112, 70, 42), (150, 100, 62), 2.0),
    "wp_bamboo": sol((150, 176, 78), (196, 212, 112), 1.4), "wp_bamboo_d": sol((116, 140, 60), (150, 172, 82), 1.4), "wp_bamboo_i": sol((226, 214, 160), (246, 238, 200), 1.4),
    "wp_pearl": sol((236, 230, 240), (255, 252, 250), 0.9), "wp_white": sol((250, 244, 236), (255, 254, 250), 1.6), "wp_ink": sol((38, 36, 48), (62, 58, 74), 1.4),
    "wp_orange": sol((236, 70, 14), (255, 112, 28), 1.6), "wp_gold": sol((246, 178, 40), (255, 214, 92), 1.6), "wp_eye": sol((16, 14, 20), (26, 22, 32), 1.0),
    "wp_frog": sol((74, 154, 52), (118, 194, 72), 1.6), "wp_frog_d": sol((44, 112, 46), (66, 140, 56), 1.6), "wp_frog_b": sol((232, 226, 160), (252, 246, 200), 1.4),
    "wp_lime": sol((142, 206, 44), (188, 236, 82), 1.6), "wp_lime_d": sol((58, 156, 148), (92, 186, 170), 1.6), "wp_toe": sol((244, 122, 40), (255, 158, 70), 1.6),
    "wp_king": sol((64, 128, 62), (104, 168, 80), 1.6), "wp_king_d": sol((44, 94, 52), (66, 122, 62), 1.6), "wp_iris": sol((250, 186, 40), (255, 216, 92), 1.0), "wp_mouth": sol((60, 72, 38), (84, 96, 50), 1.0),
    "wp_blue": sol((26, 126, 206), (72, 184, 240), 1.6), "wp_blue_d": sol((18, 70, 140), (36, 100, 176), 1.6),
    "wp_down": sol((252, 208, 60), (255, 232, 118), 1.4), "wp_down_d": sol((214, 156, 54), (238, 186, 84), 1.4), "wp_bill": sol((242, 138, 34), (255, 174, 66), 1.4), "wp_duck": sol((240, 236, 230), (255, 254, 250), 1.2), "wp_duck_d": sol((214, 210, 214), (238, 234, 234), 1.2),
    "wp_cap": sol((214, 48, 44), (244, 86, 70), 1.2),
}
for _i, (_h, _p) in enumerate(zip(HUES, PASTEL)):
    dark = tuple(round(c * 0.72) for c in _h)
    P["wp_hue%d" % _i] = sol(tuple(round(c * 0.88) for c in _h), tuple(round(c + (255 - c) * 0.16) for c in _h), 1.6)
    P["wp_hue%dd" % _i] = sol(dark, tuple(round(c * 0.9) for c in _h), 1.6)
    P["wp_hue%dl" % _i] = sol(tuple(round(c + (255 - c) * 0.35) for c in _h), tuple(round(c + (255 - c) * 0.6) for c in _h), 1.6)
    P["wp_rim%d" % _i] = sol(tuple(round(c + (255 - c) * 0.36) for c in _h), tuple(round(c + (255 - c) * 0.6) for c in _h), 0.9)
    P["wp_past%d" % _i] = sol(tuple(round(c * 0.95) for c in _p), tuple(round(c + (255 - c) * 0.5) for c in _p), 0.9)
D.B.PAINTS.update(P)
for _k in P:
    D.B.FINISH[_k] = dict(ao_dist=0.18, ao_amt=0.35, edge_amt=0.0, top=0.04)
for _k in ("wp_opal", "wp_koibed", "wp_frogbed", "wp_pondbed"):
    D.B.FINISH[_k] = dict(ao_dist=0.5, ao_amt=0.4, edge_amt=0.0, top=0.0)
for _k in ("wp_pearl", "wp_bamboo", "wp_bamboo_d") + tuple("wp_%s%d" % (w, i) for i in range(7) for w in ("past", "rim")):
    D.B.FINISH[_k] = dict(ao_dist=0.6, ao_amt=0.6, edge_amt=0.25, top=0.05, edge_r=0.05)
for _k in ("wp_bank", "wp_mud", "wp_shore") + tuple("wp_rock_" + c for c in "abcde"):
    D.B.FINISH[_k] = dict(ao_dist=0.6, ao_amt=0.65, edge_amt=0.0, top=0.04)

WATER = (112, 200, 218)
PLAIN = {"WaterRainbow": (146, 204, 246), "WaterRainbowFall": (186, 226, 246), "WaterKoi": (150, 216, 214), "WaterFrog": (128, 196, 160), "WaterPond": WATER, "GlassFlyWings": (214, 240, 250), "KoiLamp": (255, 206, 120)}
PLAIN.update({"RainBow" + q: h for q, h in zip(A.RAIN, HUES)})
PLAIN.update({"RainGlow" + q: tuple(round(c + (255 - c) * 0.2) for c in HUES[(i + 1) % 7]) for i, q in enumerate(A.RAIN)})        # each lights up in its neighbour's colour

JOINTS = {"KoiSpout": A.SPOUT, "FrogKing": A.FROG_KING, "FrogKingThroat": A.FROG_KING, "FrogFly": (0.4, -0.3, 2.2), "RainPearl": (0, 5.75, 2.1)}
HANG = {"FrogKingThroat": "FrogKing", "GlassFlyWings": "FrogFly", "DuckMumHead": "DuckMum"}
TAIL = 0.12                                                        # where a koi 1 long bends, behind its middle
RAIN_KOI, POND_KOI = 1.75, {"A": 1.35, "B": 1.2, "C": 1.05, "D": 1.25, "E": 0.9}
for _q, _p in A.RAIN_REST.items():
    JOINTS["RainKoi" + _q], JOINTS["RainKoi%sTail" % _q], JOINTS["RainGlow" + _q] = _p, (_p[0] - TAIL * RAIN_KOI, _p[1], _p[2]), _p
    HANG["RainKoi%sTail" % _q] = HANG["RainGlow" + _q] = "RainKoi" + _q
for _q, _p in A.KOI_REST.items():
    JOINTS["PondKoi" + _q], JOINTS["PondKoi%sTail" % _q] = _p, (_p[0] - TAIL * POND_KOI[_q], _p[1], _p[2])
    HANG["PondKoi%sTail" % _q] = "PondKoi" + _q
LOTUS = {"RainLotusA": (-2.5, -5.2, 0.62), "RainLotusB": (3.4, -4.55, 0.55), "RainLotusC": (-5.65, 0.9, 0.55)}
KOI_PADS = {"KoiPadA": (3.6, -2.75, 0.62), "KoiPadB": (-0.7, 2.7, 0.55)}
POND_PADS = {"PondPadA": (-5.0, -1.5, 0.72), "PondPadB": (4.7, 2.0, 0.62)}
for _n, (_x, _y, _r) in LOTUS.items():
    JOINTS[_n] = (_x, _y, A.RAIN_WATER)
for _n, (_x, _y, _r) in KOI_PADS.items():
    JOINTS[_n] = (_x, _y, A.KOI_WATER)
for _n, (_x, _y, _r) in A.FROG_PADS.items():
    JOINTS[_n] = (_x, _y, A.FROG_WATER)
for _n, (_x, _y, _r) in POND_PADS.items():
    JOINTS[_n] = (_x, _y, A.DUCK_WATER)
for _n, _at in (("B", A.FROG_B), ("C", A.FROG_C)):
    JOINTS["Frog" + _n] = _at
    for _part, _j, _up in (("Thighs", A.HIP, ""), ("Shins", A.KNEE, "Thighs"), ("Feet", A.ANKLE, "Shins")):
        JOINTS["Frog%s%s" % (_n, _part)] = tuple(p + A.FROG_SIZE[_n] * q for p, q in zip(_at, _j))
        HANG["Frog%s%s" % (_n, _part)] = "Frog%s%s" % (_n, _up)
JOINTS.update(A.DUCK_REST)
MUM, CHICK = 1.5, 0.72
JOINTS["DuckMumHead"] = tuple(p + MUM * q for p, q in zip(A.DUCK_REST["DuckMum"], (0.24, 0, 0.2)))


# ---------------------------------------------------------------------------
# Little things
# ---------------------------------------------------------------------------

def moved(k, M, build):
    """D.moved, with the layer for soft normals made first: made halfway, it would make Blender forget which points are new."""
    D.soft_layer(k)
    D.moved(k, M, build)


def web(k, A_, B_, keys, rows=4, bulge=(0, 0, 0), thick=0.012):
    """A soft fin between two lines of as many points, seen from both sides; keys go round by column, like the rays of a fin."""
    lay = D.soft_layer(k)
    A_, B_, bulge = [Vector(p) for p in A_], [Vector(p) for p in B_], Vector(bulge)
    grid = [[a.lerp(b, r / rows) + bulge * math.sin(math.pi * r / rows * 0.8) for a, b in zip(A_, B_)] for r in range(rows + 1)]
    n = (grid[1][-1] - grid[0][0]).cross(grid[rows][0] - grid[0][-1])
    n = n.normalized() if n.length > 1e-6 else UP
    for s in (1, -1):
        v = [[k.bm.verts.new(p + n * s * thick / 2) for p in row] for row in grid]
        for row in v:
            for q in row:
                q[lay] = n * s
        for r in range(rows):
            for c in range(len(A_) - 1):
                k.bm.faces.new((v[r][c], v[r][c + 1], v[r + 1][c + 1], v[r + 1][c])).material_index = k.mi(keys[c % len(keys)])


SIDE = [(0.5, 0.012, 0.012, -0.012), (0.485, 0.045, 0.05, -0.012), (0.44, 0.082, 0.078, -0.006), (0.37, 0.112, 0.098, 0.0), (0.28, 0.135, 0.112, 0.004), (0.18, 0.148, 0.118, 0.006), (0.07, 0.15, 0.116, 0.004),
        (-0.04, 0.142, 0.106, 0.002), (-0.15, 0.124, 0.088, 0.0), (-0.26, 0.098, 0.064, 0.0), (-0.36, 0.07, 0.042, 0.0), (-0.44, 0.058, 0.028, 0.0)]      # where, half height, half width, middle


def skin(k, rows, sides, paint, close=True):
    """Rings of (x, half height, half width, middle), every other one turned half a step, so that the colours sit like scales."""
    v = []
    for i, (x, h, w, m) in enumerate(rows):
        v.append([k.bm.verts.new((x, w * math.cos(TAU * (j + 0.5 * (i % 2)) / sides), m + h * math.sin(TAU * (j + 0.5 * (i % 2)) / sides))) for j in range(sides)])
    for i in range(len(v) - 1):
        a, b = v[i], v[i + 1]
        o = i % 2                                                  # the second ring is ahead by half a step, or behind
        for j in range(sides):
            q = (j + 1) % sides
            two = ((a[j], a[q], b[j]), (a[q], b[q], b[j])) if not o else ((a[j], b[q], b[j]), (a[j], a[q], b[q]))
            c = sum((p.co for f in two for p in f), Vector()) / 6
            key = k.mi(paint(c.x, c.z, i, j))
            for f in two:
                k.bm.faces.new(f).material_index = key
    if close:
        for ring, key in ((v[0], paint(rows[0][0], 0, 0, 0)), (v[-1], paint(rows[-1][0], 0, len(v), 0))):
            k.bm.faces.new(ring).material_index = k.mi(key)


def koi(body, tail, M, paint, fins, eye="wp_eye", sides=16, whiskers=None):
    """A koi 1 long, its middle at the origin of M, looking to +x with its back up. body and tail are kits; the tail starts at -TAIL."""
    def front(k):
        skin(k, [r for r in SIDE if r[0] > -0.2], sides, paint)
        for q in (-1, 1):
            e = Vector((0.405, q * 0.079, 0.035))
            ball(k, e, 0.026, "wp_white", 8, 5)
            ball(k, e + Vector((0.006, q * 0.009, 0.003)), 0.02, eye, 8, 5)
            web(k, [(0.27 - 0.03 * c, q * 0.1, -0.05 - 0.008 * c) for c in range(5)], [(0.12 - 0.075 * c + 0.012 * c * c, q * (0.36 - 0.032 * c * c * 0.6), -0.1 - 0.01 * c) for c in range(5)], fins, 3, (0, 0, 0.03))
            web(k, [(0.0 - 0.025 * c, q * 0.06, -0.12) for c in range(4)], [(-0.12 - 0.05 * c, q * (0.2 - 0.03 * c), -0.17) for c in range(4)], fins, 2, (0, 0, 0.01))
            if whiskers:
                k.tube(curve([(0.478, q * 0.03, -0.035), (0.5, q * 0.06, -0.075), (0.475, q * 0.085, -0.11)], 5), [0.009, 0.008, 0.007, 0.005, 0.002], whiskers, 5)
        n = 8                                                      # the fin on its back
        web(k, [(0.2 - 0.052 * c, 0, 0.135) for c in range(n)], [(0.13 - 0.052 * c, 0, 0.15 + 0.13 * math.sin(math.pi * (0.16 + 0.74 * c / (n - 1))) ** 0.8) for c in range(n)], fins, 2, (0, 0.012, 0))

    def back(k):
        rows = [(x, h * (0.94 if x > -0.1 else 1), w * (0.94 if x > -0.1 else 1), m) for x, h, w, m in SIDE if x < 0]
        skin(k, rows, sides, paint)
        for q in (-1, 1):                                          # two long lobes that trail
            n = 7
            web(k, [(-0.42, 0, q * (0.004 + 0.008 * c)) for c in range(n)],
                [(-0.62 - 0.05 * c + 0.0 * q, 0.0, q * (0.03 + 0.056 * c)) if c < n - 1 else (-0.84, 0, q * 0.31) for c in range(n)], fins, 4, (0, 0.035 * q, 0))
        web(k, [(-0.24 - 0.02 * c, 0, -0.09 + 0.01 * c) for c in range(4)], [(-0.33 - 0.05 * c, 0, -0.18 + 0.01 * c) for c in range(4)], fins, 2)
    moved(body, M, front)
    moved(tail, M, back)


def shape(rx, ry, wild=0.04, turn=0.0, cx=0.0, cy=0.0, n=48):
    """The outline of a pond as a function: at(f, z) is its ring, f of the way out."""
    def at(f, z, extra=0.0):
        out = []
        for i in range(n):
            a = TAU * i / n
            w = 1 + wild * math.sin(3 * a + turn) + wild * 0.7 * math.sin(5 * a + 2 * turn)
            out.append((cx + (rx * w * f + extra) * math.cos(a), cy + (ry * w * f + extra) * math.sin(a), z(a) if callable(z) else z))
        return out
    return at


def floor(k, at, key, rows):
    """rows: [(f, z)] from the shore to the middle."""
    k.loft([at(f, z) for f, z in rows], key, caps=False)
    k.bm.faces.new([k.bm.verts.new(p) for p in at(*rows[-1])]).material_index = k.mi(key)


def boulder(k, rng, at, r, key, squash=0.7, sides=12, rings=7, mossy=0.0):
    a, b, c = (rng.uniform(0, TAU) for _ in range(3))
    sx, turn = rng.uniform(1.0, 1.3), rng.uniform(0, TAU)
    start = len(k.bm.faces)
    D.soft_layer(k)
    vs = ball(k, (0, 0, 0), r, key, sides, rings, 1.0, wob=lambda d: 1 + 0.09 * math.sin(2.6 * d.x + a) + 0.08 * math.sin(3.1 * d.y + b) + 0.06 * math.sin(3 * d.z + c))
    M = T(at) @ R(turn, 4, "Z") @ Matrix.Diagonal((sx, 1 / sx ** 0.5, squash, 1))
    inv = M.to_3x3().inverted().transposed()
    lay = D.soft_layer(k)
    for v in vs:
        v[lay] = (inv @ v.co).normalized()                         # round to the eye, whatever its corners
        v.co = M @ v.co
        v.co.z = max(v.co.z, 0.0)
    if mossy:
        S.tint(k, start, lambda p: "ws_moss" if p.z > at[2] + r * squash * (1 - mossy) else None)


def cattail(k, rng, x, y, z, h, blades_=4):
    lean = (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12))
    top = Vector((x + lean[0], y + lean[1], z + h))
    k.tube(curve([(x, y, z), (x + lean[0] * 0.3, y + lean[1] * 0.3, z + h * 0.5), top], 4), 0.028, "wp_reed", 5)
    if h > 0.7:
        a, b = Vector((x, y, z)).lerp(top, 0.68), Vector((x, y, z)).lerp(top, 0.92)
        k.tube([a, a.lerp(b, 0.12), a.lerp(b, 0.88), b], [0.03, 0.085, 0.085, 0.03], "wp_cattail", 8)
    for i in range(blades_):
        reed(k, rng, x + rng.uniform(-0.12, 0.12), y + rng.uniform(-0.12, 0.12), z, h * rng.uniform(0.65, 1.0))


def reed(k, rng, x, y, z, h, key="wp_reed", bend=0.35):
    """One long arching blade."""
    a = rng.uniform(0, TAU)
    d, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    lay = D.soft_layer(k)
    rows = []
    for u, w in ((0.0, 1.0), (0.4, 1.0), (0.75, 0.7), (1.0, 0.0)):
        p = Vector((x, y, z)) + d * bend * h * u * u + UP * h * (u - 0.12 * u ** 3)
        rows.append((p, w * 0.055))
    for q in (1, -1):
        v = [[k.bm.verts.new(p + s * w * e + d * 0.004 * q) for e in (-1, 1)] for p, w in rows[:3]] + [[k.bm.verts.new(rows[3][0])]]
        for row in v:
            for e in row:
                e[lay] = (d * -q + UP * 0.6).normalized()
        for i in range(2):
            k.bm.faces.new((v[i][0], v[i][1], v[i + 1][1], v[i + 1][0])).material_index = k.mi(key)
        k.bm.faces.new((v[2][0], v[2][1], v[3][0])).material_index = k.mi(key)


def lily(s, name, r, z, turn=0.0, flower=None, at=None):
    """A pad on a joint of its own, with a lotus on it or a bud beside it."""
    k = s(name)
    x, y = at or JOINTS[name][:2]
    G.pad(k, x, y, z + 0.02, r, turn, 22)
    if flower:
        G.lotus(k, (x + r * 0.12, y + r * 0.1, z + 0.05), r * 0.62, *flower, turn=turn)


# ---------------------------------------------------------------------------
# The rainbow koi pond, 16 x 16 x 6
# ---------------------------------------------------------------------------

def rain_paint(i):
    """Koi number i: its own colour on the back, a lighter belly, its neighbour's colour towards the tail, and scales that glint."""
    mine, next_ = "wp_hue%d" % i, "wp_hue%d" % ((i + 1) % 7)

    def paint(x, z, row, j):
        t = 0.4 - x + 0.12 * math.sin(j * 2.4)                     # how far towards the tail, uneven at the seam
        base = next_ if t > 0.58 else mine
        if z < -0.055:
            return base + "l"
        if x > 0.36:
            return "wp_pearl" if z > 0.02 and abs(j - 4) < 2 else mine
        g = (row * 5 + j * 3) % 7
        return "wp_pearl" if g == 0 and row % 2 and z > 0.0 else base + "l" if g == 2 else base + "d" if g == 3 and z > 0.06 else base
    return paint


def shell(k, base, R0, lean, ribs=13):
    """A scallop shell standing up behind the pond, hollow side to the front, every rib a colour of the rainbow."""
    n, m = ribs * 4, 11
    span = math.radians(166)
    def at(i, j, back):
        u, v = i / n, j / m
        a = -span / 2 + span * u
        rib = abs(math.sin(math.pi * u * ribs)) ** 0.7
        r = R0 * (0.13 + 0.87 * v) * (1 + (0.045 * rib if j == m else 0) - 0.12 * (abs(a) / (span / 2)) ** 4)
        dish = 1.15 * (1 - (1 - v) ** 2) - 1.5 * v ** 3 * 0.62        # deep in the middle, the rim curling forward
        y = dish * (1 - 0.35 * abs(math.sin(a)) ** 3) + (0.16 * rib * v) + (0.13 if back else 0)
        p = Vector((r * math.sin(a), y, r * math.cos(a)))
        return Vector(base) + R(lean, 3, "X") @ p
    front = [[k.bm.verts.new(at(i, j, False)) for i in range(n + 1)] for j in range(m + 1)]
    rear = [[k.bm.verts.new(at(i, j, True)) for i in range(n + 1)] for j in range(m + 1)]
    for i in range(n):
        rib = i // 4
        hue = min(int(rib / ribs * 7), 6)
        for j in range(m):
            deep = i % 4 in (0, 3)
            key = "wp_pearl" if j < 2 else "wp_past%d" % hue if deep or j in (3, 4) else "wp_hue%dl" % hue
            k.bm.faces.new((front[j][i], front[j][i + 1], front[j + 1][i + 1], front[j + 1][i])).material_index = k.mi(key)
            k.bm.faces.new((rear[j][i], rear[j + 1][i], rear[j + 1][i + 1], rear[j][i + 1])).material_index = k.mi("wp_past%d" % hue)
        k.bm.faces.new((front[m][i], front[m][i + 1], rear[m][i + 1], rear[m][i])).material_index = k.mi("wg_gold")
        k.bm.faces.new((front[0][i + 1], front[0][i], rear[0][i], rear[0][i + 1])).material_index = k.mi("wp_pearl")
    for i in (0, n):
        for j in range(m):
            f = (front[j][i], front[j + 1][i], rear[j + 1][i], rear[j][i])
            k.bm.faces.new(f if i == 0 else f[::-1]).material_index = k.mi("wg_gold")


def pillow(k, r, a, thick, wide, z0, z1, key, sides=11, rings=5):
    """A plump stone of a round rim: thick = half its depth, wide = half its angle."""
    lay = D.soft_layer(k)
    soft = lambda c, e: math.copysign(abs(c) ** e, c)
    for v in ball(k, (0, 0, 0), 1.0, key, sides, rings):
        d = v.co.normalized()
        out, along, up = soft(d.x, 0.55), soft(d.y, 0.55), soft(d.z, 0.5)
        t = a + wide * along
        n = Vector((soft(d.x, 1.5), soft(d.y, 1.5), soft(d.z, 1.4))).normalized()
        R_ = r + thick * out
        v.co = (R_ * math.cos(t), R_ * math.sin(t), (z0 + z1) / 2 + (z1 - z0) / 2 * up)
        v[lay] = Vector((n.x * math.cos(t) - n.y * math.sin(t), n.x * math.sin(t) + n.y * math.cos(t), n.z)).normalized()


SPOUTS = {-1: (-5.55, 4.35), 1: (5.55, 4.35)}


def deco_rainbow_koi(s, rng):
    k = s("Body")
    W = A.RAIN_WATER
    k.lathe([(7.96, 0.0), (7.96, 0.2), (7.88, 0.28), (7.5, 0.3)], 64, "wp_pearl", caps=False)
    k.lathe([(7.66, 0.29), (7.72, 0.34), (7.66, 0.4), (7.55, 0.42)], 64, "wg_gold", caps=False)
    n = 28
    for i in range(n):                                             # the rim: soft pillows, once round the rainbow
        pillow(k, 7.12, TAU * (i + 0.5) / n, 0.53, math.pi / n * 1.01, 0.32, 1.33, "wp_rim%d" % (i * 7 // n))
    k.lathe([(7.48, 0.3), (7.44, 1.14), (6.7, 1.16)], 64, "wg_gold", caps=False)      # behind the joints
    k.lathe([(6.66, 1.02), (6.6, 1.12), (6.66, 1.22)], 64, "wg_gold", caps=False)
    floor(k, shape(6.7, 6.7, 0.0), "wp_opal", [(1.0, 1.1), (0.99, 0.5), (0.95, 0.26), (0.8, 0.16), (0.4, 0.12)])
    sheet(s("WaterRainbow"), D.circle(0, 0, 6.64, 56), W, "WaterRainbow")

    for i in range(14):                                            # crystals in the colours of the rainbow, outside the rim
        a = -math.pi / 2 + (i - 6.5) * 0.262
        x, y = 7.62 * math.cos(a), 7.62 * math.sin(a)
        h = i * 7 // 14
        big = i % 2 == 0
        for q, (dx, r, L) in enumerate(((0.0, 0.19, 1.25), (0.22, 0.13, 0.8), (-0.2, 0.12, 0.62)) if big else ((0.0, 0.14, 0.75), (0.16, 0.1, 0.45))):
            t = Vector((-math.sin(a), math.cos(a), 0))
            G.crystal(k, Vector((x, y, 0.28)) + t * dx, Vector((math.cos(a) * 0.1, math.sin(a) * 0.1, 1)) + t * dx * 1.6, r, L, ("wp_hue%d" % h, "wp_hue%dl" % h, "wp_hue%dl" % h)[q], 6, q)
    # the shell with its pearl, and the dish that spills into the pond
    shell(k, (0, 6.35, 1.35), 4.15, math.radians(-10))
    G.carved(k, [(0.0, 0.62), (0.5, 0.64), (1.15, 0.95), (1.62, 1.42), (1.7, 1.52), (1.6, 1.55), (1.15, 1.22), (0.5, 1.02), (0.0, 1.0)], 40, "wp_pearl", lambda a: abs(math.sin(a * 7)) ** 0.7 - 0.5, (0, 5.75, 0.02), rot=0)
    for v in range(12):                                            # foam-white scrolls where shell and dish meet
        a = math.radians(196 + 148 * v / 11)
        ball(k, (1.66 * math.cos(a), 5.75 + 1.66 * math.sin(a), 1.54), 0.07, "wg_gold", 8, 5)
    p = s("RainPearl")
    ball(p, (0, 5.75, 2.1), 0.62, "wp_pearl", 24, 14)
    for i in range(3):                                             # a sheen of colour round it
        p.lathe([(0.623 * math.cos(t), 0.623 * math.sin(t)) for t in (0.34 + 0.2 * i, 0.44 + 0.2 * i, 0.5 + 0.2 * i)], 24, "wp_past%d" % (0, 3, 5)[i], M=T((0, 5.75, 2.1)) @ R(0.5, 4, "Y") @ R(0.4, 4, "X"), caps=False)
    fall = s("WaterRainbowFall")
    sheet(fall, D.circle(0, 5.75, 1.4, 28), 1.44, "WaterRainbowFall")
    for a in (-2.05, -math.pi / 2, -1.09):
        pts = [(1.45 * math.cos(a) + d * math.cos(a), 5.75 + 1.45 * math.sin(a) + d * math.sin(a), z) for d, z in ((0, 1.46), (0.18, 1.5), (0.34, 1.38), (0.46, 1.18), (0.52, W - 0.03))]
        G.pour(fall, "WaterRainbowFall", pts, [0.4, 0.46, 0.44, 0.42, 0.46], 0.05)
    for q, (x, y) in SPOUTS.items():                               # golden koi that spout
        k.lathe([(0.0, 1.25), (0.62, 1.25), (0.66, 1.33), (0.5, 1.42), (0.42, 1.62), (0.52, 1.72), (0.0, 1.76)], 24, "wp_pearl", at=(x * 1.02, y * 1.02, 0), caps=False)
        for i in range(7):                                         # a wave it rides on
            a = TAU * i / 7
            S_ = S.scroll((x * 1.02 + 0.36 * math.cos(a), y * 1.02 + 0.36 * math.sin(a), 1.86), 0.17, 1.1, 2.6, -1, 8, ((math.cos(a), math.sin(a), 0), (0, 0, 1)))
            k.tube(S_, [0.07, 0.065, 0.06, 0.055, 0.05, 0.045, 0.04, 0.03], "wp_past4", 6)
        yaw = math.atan2(-y, -x)
        M = T((x * 1.02, y * 1.02, 2.72)) @ R(yaw, 4, "Z") @ R(math.radians(-66), 4, "Y") @ Matrix.Scale(1.9, 4)
        koi(k, k, M, lambda X, z, row, j: "wp_gold" if (row * 3 + j) % 5 == 0 else "wg_gold", ("wg_gold", "wp_gold"), "wg_gold_d", 14)
        mouth = M @ Vector((0.49, 0, -0.01))
        d = Vector((-x, -y, 0)).normalized()
        pts = [mouth + d * u * 2.0 + UP * (1.0 * u - (mouth.z + 1.0 - W + 0.03) * u * u) for u in [i / 9 for i in range(10)]]
        G.pour(fall, "WaterRainbowFall", pts, [0.11, 0.13, 0.14, 0.15, 0.16, 0.18, 0.19, 0.21, 0.23, 0.25], [0.1] * 10, 8)
    for i, (name, (x, y, r)) in enumerate(LOTUS.items()):
        hue = (0, 4, 6)[i]
        lily(s, name, r, W, 1.0 + 2 * i, ("wp_hue%dl" % hue, "wp_past%d" % hue))
        G.pad(s(name), x + 0.62 * r * (1 if i == 0 else -1.5), y - 0.2 + 1.1 * r * (1 if i == 2 else 0.6), W + 0.015, r * 0.5, 3.0 * i, 16)

    for i, q in enumerate(A.RAIN):
        M = T(A.RAIN_REST[q]) @ Matrix.Scale(RAIN_KOI, 4)
        fins = ("wp_hue%dl" % i, "wp_past%d" % ((i + 6) % 7), "wp_hue%dl" % i, "wp_hue%d" % i)
        koi(s("RainKoi" + q), s("RainKoi%sTail" % q), M, rain_paint(i), fins, whiskers="wp_hue%dl" % i)
        g = s("RainGlow" + q)                                      # a skin of light just over its own
        moved(g, M, lambda k_: skin(k_, [(x + (0.012 if x > 0.4 else 0), h + 0.009, w + 0.009, m) for x, h, w, m in SIDE if x > -0.2], 12, lambda *_: "RainGlow" + q))
        b, r = s("RainBow" + q), A.LANE[q]                         # its band of the rainbow, from water to water
        rows = []
        for t in range(25):
            a = math.radians(-4 + 188 * t / 24)
            c, u = Vector((r * math.cos(a), 0, A.RAIN_DEEP + r * math.sin(a))), Vector((math.cos(a), 0, math.sin(a)))
            rows.append([c + u * 0.17 * math.cos(TAU * e / 6) + Vector((0, 0.07 * math.sin(TAU * e / 6), 0)) for e in range(6)])
        b.loft(rows, "RainBow" + q)


# ---------------------------------------------------------------------------
# The koi pond, 14 x 10 x 2
# ---------------------------------------------------------------------------

def patches(seed, colours, base="wp_white"):
    """Big soft-edged spots, as koi have them."""
    spots = [(0.42 - 0.24 * i + 0.05 * math.sin(seed * 3 + i), 0.09 + 0.035 * math.sin(seed + 2 * i), colours[i % len(colours)], 0.09 * math.sin(seed * 5 + i * 2.2)) for i in range(4)]

    def paint(x, z, row, j):
        side = math.cos(TAU * j / 16) * 0.1
        for cx, r, key, off in spots:
            if key and z > -0.05 and math.hypot(x - cx, side - off) < r + 0.02:
                return key
        return base
    return paint


KOI_LOOKS = {"A": (patches(1, ("wp_orange",)), ("wp_white", "wp_white", "wp_orange")), "B": (patches(2, ("wp_orange", "wp_ink")), ("wp_white",)),
             "C": (patches(3, ("wp_gold", None), "wp_gold"), ("wp_gold", "wp_white")), "D": (patches(4, ("wp_ink", "wp_orange", "wp_ink")), ("wp_white", "wp_ink")), "E": (patches(5, ("wp_white",), "wp_orange"), ("wp_orange", "wp_white"))}


def bamboo(k, a, b, r, joints=4, key="wp_bamboo", hollow=True):
    a, b = Vector(a), Vector(b)
    pts, rad = [], []
    for i in range(joints):
        for u, f in ((0.0, 1.13), (0.06, 1.0), (0.94, 1.0)):
            pts.append(a.lerp(b, (i + u) / joints))
            rad.append(r * f)
    pts.append(b)
    rad.append(r * 1.08)
    k.tube(pts, rad, key, 12)
    if hollow:
        d = (b - a).normalized()
        k.tube([b, b + d * 0.006], r * 0.8, "wp_bamboo_i", 12)


def deco_koi_pond(s, rng):
    k = s("Body")
    cx, W = A.KOI_MID[0], A.KOI_WATER
    out = shape(4.3, 4.1, 0.02, 0.7, cx)
    floor(k, out, "wp_koibed", [(1.03, 0.78), (1.0, 0.55), (0.94, 0.24), (0.7, 0.12), (0.3, 0.1)])
    k.loft([out(1.0, 0.0, 1.0), out(1.0, 0.16, 0.94), out(1.0, 0.22, 0.7), out(1.02, 0.5, 0.16), out(1.03, 0.77, 0.02)], "wp_bank", caps=False)
    sheet(s("WaterKoi"), [p[:2] for p in out(1.03, 0)], W, "WaterKoi")
    keys = ("wp_rock_a", "wp_rock_c", "wp_rock_b", "wp_rock_e", "wp_rock_d", "wp_rock_a")
    n = 25
    ring_ = out(1.0, 0.0, 0.42)
    for i in range(n):
        p = ring_[int(i / n * 48)]
        big = i % 3 == 0
        boulder(k, rng, (p[0], p[1], 0.36 if big else 0.3), rng.uniform(0.68, 0.76) if big else rng.uniform(0.54, 0.62), keys[(i * 5) % 6], 0.92 if big else 0.86, 12, 6, 0.36 if i % 4 == 1 else 0)
    for i in range(16):                                            # pebbles on the floor
        a, d = rng.uniform(0, TAU), 3.9 * math.sqrt(rng.random())
        pebble(k, rng, cx + d * math.cos(a), d * math.sin(a), 0.12, rng.uniform(0.08, 0.17), rng.choice(("peb_a", "peb_b", "cob_a")))
    # the garden on the left: moss, a stone lantern, an azalea and irises
    left = shape(1.85, 3.1, 0.05, 0.4, -5.05, 0.25, 28)
    k.loft([left(1.0, 0.0), left(0.97, 0.14), left(0.85, 0.24), left(0.5, 0.32), left(0.12, 0.34)], "ws_moss")
    x, y = -5.15, 1.7
    G.carved(k, [(0.5, 0.2), (0.52, 0.4), (0.44, 0.47), (0.2, 0.52), (0.165, 0.82), (0.2, 0.95), (0.4, 1.0), (0.42, 1.08), (0.0, 1.08)], 16, "grey_s", at=(x, y, 0))
    lamp = s("KoiLamp")
    lamp.box((0.36, 0.36, 0.36), (x, y, 1.26), "KoiLamp", 0.0)
    for q in range(4):
        M = T((x, y, 0)) @ R(q * math.pi / 2, 4, "Z")
        k.box((0.1, 0.1, 0.4), (0.2, 0.2, 1.27), "grey_s", 0.02, M=M)
        k.box((0.03, 0.03, 0.38), (0.0, 0.19, 1.27), "grey_d", 0.0, M=M)
    roof = [[(x + r * math.cos(TAU * i / 24) * (1 + f * abs(math.cos(3 * TAU * i / 24)) ** 3), y + r * math.sin(TAU * i / 24) * (1 + f * abs(math.cos(3 * TAU * i / 24)) ** 3), z + f * 0.4 * abs(math.cos(3 * TAU * i / 24)) ** 3) for i in range(24)] for r, z in ((0.3, 1.45), (0.56, 1.46), (0.58, 1.53), (0.36, 1.66), (0.14, 1.78)) for f in [0.16 if r > 0.5 else 0.05]]
    k.loft(roof, "grey_s")
    k.lathe([(0.0, 1.76), (0.12, 1.78), (0.14, 1.85), (0.08, 1.93), (0.0, 1.99)], 12, "grey_s", at=(x, y, 0), caps=False)
    for bx, by, r, key in ((-6.05, 0.15, 0.62, "rose_p"), (-5.35, -0.55, 0.44, "rose_w")):
        start = len(k.bm.faces)
        ball(k, (bx, by, 0.55), r, "lf_core", 12, 7, 0.8)
        spots = D.coat(k, rng, start, ("lf_a", "lf_a", "lf_b"), 0.32, 0.34, 0.2, lit="lf_c", soft=(bx, by, 0.3))
        for p, nn in rng.sample(spots, min(14, len(spots))):
            if p.z > 0.55:
                bloom(k, p + nn * 0.08, nn, 0.12, key, "lily_heart", 5)
    for i in range(5):
        x_, y_ = -4.3 + 0.24 * i, 3.6 + 0.12 * math.sin(4 * i)
        for _ in range(3):
            reed(k, rng, x_, y_, 0.1, rng.uniform(0.8, 1.2), bend=0.3)
        S.flower(k, rng, x_, y_, 0.1, 1.0 + 0.12 * (i % 3), "ws_iris", 0.17, 6)
    # the bamboo that tips
    X, Y, Z = A.SPOUT
    for q in (-1, 1):
        bamboo(k, (X, Y + q * 0.24, 0.1), (X, Y + q * 0.24, Z + 0.22), 0.075, 3, "wp_bamboo_d", False)
    k.tube([(X, Y - 0.36, Z), (X, Y + 0.36, Z)], 0.04, "wp_bamboo_d", 8)
    sp = s("KoiSpout")
    tilt = 0.14
    bamboo(sp, (X - 0.9, Y, Z - 0.9 * tilt), (X + 1.25, Y, Z + 1.25 * tilt), 0.15, 4)
    boulder(k, rng, (X - 0.95, Y, 0.62), 0.5, "wp_rock_c", 0.95, 12, 7)
    bamboo(k, (X + 0.2, Y + 1.0, 0.1), (X + 0.2, Y + 1.0, 1.98), 0.1, 4, "wp_bamboo", False)
    k.tube(curve([(X + 0.2, Y + 1.0, 1.86), (X + 0.5, Y + 0.6, 1.92), (X + 0.92, Y + 0.1, 1.86)], 6), 0.065, "wp_bamboo", 10)
    for i, (name, (x, y, r)) in enumerate(KOI_PADS.items()):
        lily(s, name, r, W, 2.2 * i + 0.6, ("wg_lotus", "wg_lotus_l") if i == 0 else ("wp_white", "wp_pearl"))
        G.pad(s(name), x + (-1.05 if i == 0 else 0.95) * r * 1.35, y + 0.2, W + 0.015, r * 0.62, 1.5 + i, 16)
    for q, size in POND_KOI.items():
        paint, fins = KOI_LOOKS[q]
        koi(s("PondKoi" + q), s("PondKoi%sTail" % q), T(A.KOI_REST[q]) @ Matrix.Scale(size, 4), paint, fins, sides=12)
    S.tufts(k, rng, [(-6.5, 2.0), (-4.2, 2.7), (-6.3, -1.2), (-4.9, -2.4), (6.55, 1.6), (6.3, -2.2), (0.4, -4.85), (3.4, 4.75)], 0.08, 0.34)
    boulder(k, rng, (-5.5, -2.2, 0.3), 0.6, "wp_rock_e", 0.9, 12, 7, 0.3)
    fill(k, 7.0, 5.0)


def fill(k, w, d):
    """Stretches the shore a little, the more the further out, so that the model is exactly as wide as the item and stands in its middle."""
    vs = list(k.bm.verts)
    for i, want in ((0, w), (1, d)):
        for q in (-1, 1):
            most = max(v.co[i] * q for v in vs)
            for v in vs:
                if v.co[i] * q > 0:
                    v.co[i] += q * (want - most) * (v.co[i] * q / most) ** 4
    for v in vs:
        v.co.z = max(v.co.z, 0.0)


# ---------------------------------------------------------------------------
# The frog pond, 12 x 10 x 3
# ---------------------------------------------------------------------------

LOOKS = {"King": ("wp_king", "wp_king_d", "wp_frog_b", "wp_king"), "B": ("wp_frog", "wp_frog_d", "wp_frog_b", "wp_frog"), "C": ("wp_lime", "wp_lime_d", "wp_white", "wp_toe")}


def frog(s, name, at, size, look):
    """A frog 1 long that sits looking to the front. The legs behind are Thighs, Shins and Feet, unless it is the king, who stays put."""
    main, dark, pale, toe = look
    M = T(at) @ Matrix.Scale(size, 4)
    still = name == "FrogKing"

    def body(k):
        start = len(k.bm.faces)
        line = [(0.42, 0.15, 0.03, 0.03), (0.38, 0.17, 0.12, 0.1), (0.26, 0.21, 0.21, 0.17), (0.08, 0.28, 0.27, 0.225), (-0.1, 0.345, 0.285, 0.235), (-0.26, 0.39, 0.27, 0.21), (-0.4, 0.4, 0.21, 0.15), (-0.48, 0.39, 0.12, 0.08), (-0.505, 0.385, 0.03, 0.02)]
        rows = [Vector(p) for p in line]
        n = 16
        rings = []
        for i in range(14):
            x = i / 13 * (len(rows) - 1)
            a = min(int(x), len(rows) - 2)
            f = x - a
            q = [line[max(a - 1, 0)], line[a], line[a + 1], line[min(a + 2, len(line) - 1)]]
            y, z, w, h = (0.5 * (2 * b + (c - a_) * f + (2 * a_ - 5 * b + 4 * c - d) * f * f + (3 * b - 3 * c + d - a_) * f ** 3) for a_, b, c, d in zip(*q))
            rings.append([(max(w, 0.01) * math.cos(TAU * j / n), y, z + max(h, 0.01) * math.sin(TAU * j / n)) for j in range(n)])
        k.loft(rings, main)
        def coat_(p):
            r = (p.z - (0.26 - 0.33 * p.y)) / 0.2
            if p.z < 0.3 - 0.3 * p.y - 0.1:
                return pale
            for sx, sy, sr in ((0.1, 0.12, 0.07), (-0.12, 0.0, 0.06), (0.05, -0.14, 0.05), (-0.04, 0.26, 0.05), (0.17, -0.04, 0.045), (-0.16, 0.18, 0.05)):
                if r > 0 and math.hypot(p.x - sx, p.y - sy) < sr:
                    return dark
            return None
        S.tint(k, start, coat_)
        for q in (-1, 1):
            e = Vector((q * 0.165, -0.29, 0.6))
            ball(k, e, 0.115, main, 11, 7)
            d = Vector((q * 0.62, -0.72, 0.16)).normalized()
            ball(k, e + d * 0.034, 0.093, "wp_iris", 12, 7)
            moved(k, T(e + d * 0.078) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1.0, 0.72, 0.55, 1)), lambda k_: ball(k_, (0, 0, 0), 0.062, "wp_eye", 10, 5))
            ball(k, e + d * 0.116 + Vector((q * -0.012, -0.004, 0.03)), 0.017, "wp_white", 6, 4)
            ball(k, (q * 0.045, -0.497, 0.445), 0.012, dark, 6, 4)
            arm = curve([(q * 0.2, -0.2, 0.26), (q * 0.32, -0.22, 0.2), (q * 0.31, -0.34, 0.05)], 6)
            k.tube(arm, [0.075, 0.07, 0.062, 0.055, 0.048, 0.045], main, 9)
            for t in (-0.5, 0.0, 0.5):
                tip = Vector((q * 0.31 + 0.13 * math.sin(t + q * 0.25), -0.34 - 0.13 * math.cos(t), 0.028))
                k.tube([(q * 0.31, -0.33, 0.04), tip], [0.03, 0.02], main, 5)
                ball(k, tip, 0.032, toe, 6, 3, 0.75)
        smile = curve([(-0.215, -0.33, 0.405), (-0.15, -0.435, 0.365), (0, -0.497, 0.35), (0.15, -0.435, 0.365), (0.215, -0.33, 0.405)], 13)
        k.tube([p + Vector((0, -0.004, 0)) for p in smile], [0.004] + [0.013] * 11 + [0.004], "wp_mouth", 6)

    def thighs(k):
        for q in (-1, 1):
            k.tube(curve([(q * 0.17, 0.24, 0.24), (q * 0.27, 0.1, 0.3), (q * 0.33, -0.14, 0.34)], 6), [0.13, 0.135, 0.125, 0.11, 0.09, 0.07], main, 10)

    def shins(k):
        for q in (-1, 1):
            ball(k, (q * 0.33, -0.14, 0.34), 0.072, main, 9, 6)
            k.tube(curve([(q * 0.33, -0.14, 0.34), (q * 0.36, 0.1, 0.235), (q * 0.32, 0.32, 0.07)], 6), [0.07, 0.08, 0.08, 0.07, 0.055, 0.045], dark, 9)

    def feet(k):
        for q in (-1, 1):
            ball(k, (q * 0.32, 0.32, 0.055), 0.052, main, 8, 5)
            tips = [Vector((q * (0.4 + 0.1 * t), 0.02 + 0.07 * abs(t), 0.022)) for t in (-1, 0, 1)]
            k.tube([(q * 0.32, 0.31, 0.045), (q * 0.38, 0.12, 0.035)], [0.045, 0.036], main, 7)
            for p in tips:
                k.tube([(q * 0.375, 0.14, 0.035), p], [0.028, 0.016], main, 5)
                ball(k, p, 0.03, toe, 6, 3, 0.75)
            for a, b in zip(tips, tips[1:]):
                D.fin(k, [(q * 0.375, 0.15, 0.025), a.lerp(Vector((q * 0.375, 0.15, 0.025)), 0.1), (a + b) / 2 + Vector((0, 0.05, 0)), b.lerp(Vector((q * 0.375, 0.15, 0.025)), 0.1)], pale, 0.01)
    moved(s(name), M, body)
    for part, f in (("Thighs", thighs), ("Shins", shins), ("Feet", feet)):
        moved(s(name if still else name + part), M, f)


def deco_frog_pond(s, rng):
    k = s("Body")
    W = A.FROG_WATER
    out = shape(4.75, 3.85, 0.035, 0.9)
    wide = shape(5.72, 4.72, 0.02, 0.3)
    floor(k, out, "wp_frogbed", [(1.0, 0.62), (0.97, 0.42), (0.88, 0.2), (0.6, 0.09), (0.3, 0.07)])
    k.loft([wide(1.0, 0.0), wide(0.99, 0.12), wide(0.95, 0.34), wide(0.9, 0.5), out(1.04, 0.62), out(1.0, 0.6)], "wp_bank", caps=False)
    k.loft([out(1.035, 0.63), out(0.99, 0.56), out(0.965, 0.44)], "wp_mud", caps=False)
    sheet(s("WaterFrog"), [p[:2] for p in out(1.0, 0)], W, "WaterFrog")
    # the king's log
    L = [(-4.55, 2.2, 0.72), (-3.5, 2.55, 0.76), (-2.3, 2.8, 0.76), (-0.9, 3.02, 0.72)]
    pts = curve(L, 14)
    n = 20
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, 13)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(UP).normalized()
        rings.append([p + (side * math.cos(TAU * j / n) + side.cross(d) * math.sin(TAU * j / n)) * (0.74 + 0.035 * math.sin(6 * TAU * j / n + i * 0.5) + 0.03 * math.sin(1.7 * i)) for j in range(n)])
    k.loft(rings, "log_bark", caps=False)
    for e, d in ((0, -1), (13, 1)):
        c = pts[e]
        ax = (pts[1] - pts[0] if e == 0 else pts[13] - pts[12]).normalized() * d
        last = rings[e]
        for f, key, push in ((0.9, "log_bark", 0.02), (0.62, "log_l", 0.03), (0.56, "log_d", 0.035), (0.34, "log_l", 0.04), (0.28, "log_d", 0.045), (0.02, "log_l", 0.05)):
            next_ = [c + (p - c).normalized() * 0.74 * f + ax * push for p in rings[e]]
            k.loft([last, next_], key, caps=False)
            last = next_
    start = len(k.bm.faces)
    for x, y, r in ((-4.0, 2.42, 0.5), (-1.5, 2.95, 0.42), (-3.3, 2.0, 0.3)):   # moss on it
        ball(k, (x, y, 1.33 if y > 2.2 else 1.05), r, "ws_moss", 12, 6, 0.4)
    k.tube(curve([(-1.6, 3.0, 1.2), (-1.35, 2.75, 1.75), (-1.3, 2.7, 2.05)], 5), [0.17, 0.15, 0.13, 0.12, 0.11], "log_bark", 10)
    k.tube([(-1.3, 2.7, 2.05), (-1.3, 2.7, 2.07)], 0.085, "log_l", 10)
    for x, y, z, h, r in ((-4.3, 1.62, 0.58, 0.42, 0.3), (-3.95, 1.5, 0.56, 0.28, 0.2), (-4.62, 1.45, 0.54, 0.24, 0.17), (4.35, 2.75, 0.4, 0.5, 0.34), (4.75, 2.5, 0.3, 0.32, 0.22)):   # toadstools
        k.tube([(x, y, z - 0.15), (x, y, z + h * 0.6), (x, y, z + h)], [r * 0.34, r * 0.26, r * 0.24], "wp_white", 9)
        k.lathe([(0.0, r * 0.72), (r * 0.5, r * 0.62), (r * 0.88, r * 0.32), (r, 0.0), (r * 0.8, -r * 0.05), (0.0, r * 0.08)], 18, "wp_cap", at=(x, y, z + h - 0.02), caps=False)
        for i in range(6):
            a, q = 2.4 * i, r * (0.25 + 0.1 * i)
            ball(k, (x + q * math.cos(a), y + q * math.sin(a), z + h + r * 0.72 * math.sqrt(max(1 - (q / r) ** 2, 0)) * 0.94), r * 0.1, "wp_white", 6, 4, 0.6)
    for x, y, h in ((3.2, 3.55, 2.35), (3.6, 3.7, 2.0), (2.75, 3.72, 1.75), (3.95, 3.35, 1.5), (4.75, -1.95, 1.7), (4.5, -2.35, 1.35), (-4.9, -1.35, 1.5), (-4.8, -1.75, 1.15)):
        cattail(k, rng, x, y, 0.5, h)
    for i in range(11):                                            # stones on the shore, away from the way out
        a = (0.35, 0.62, 1.25, 1.5, 3.55, 4.0, 4.3, 4.75, 5.15, 5.6, 6.05)[i]
        p = Vector((5.15 * math.cos(a), 4.2 * math.sin(a), 0.42))
        boulder(k, rng, p, rng.uniform(0.3, 0.52), rng.choice(("wp_rock_a", "wp_rock_b", "wp_rock_c", "wp_rock_d")), 0.85, 12, 7, 0.35 if i % 2 else 0)
    spots = []
    for i in range(26):
        a = TAU * i / 26 + rng.uniform(-0.08, 0.08)
        r = rng.uniform(0.93, 1.0)
        spots.append((5.42 * r * math.cos(a), 4.42 * r * math.sin(a)))
    S.tufts(k, rng, spots[::2], 0.2, 0.46, 6)
    for i, (x, y) in enumerate(spots[1::2]):
        S.flower(k, rng, x, y, 0.22, rng.uniform(0.3, 0.45), ("daisy", "tulip_y", "sky_f", "daisy")[i % 4], 0.13, 7)
    for i in range(12):
        a, d = rng.uniform(0, TAU), 3.4 * math.sqrt(rng.random())
        pebble(k, rng, 1.15 * d * math.cos(a), d * math.sin(a), 0.08, rng.uniform(0.07, 0.15), rng.choice(("peb_a", "peb_b", "cob_a")))
    for i, (name, (x, y, r)) in enumerate(A.FROG_PADS.items()):
        lily(s, name, r, W, 1.1 + 1.9 * i)
        if name in ("FrogPadB", "FrogPadD"):
            G.pad(s(name), x + r * 1.25, y + 0.35, W + 0.015, r * 0.5, 1.0 + i, 16)
            G.lotus(s(name), (x + r * 1.25, y + 0.38, W + 0.04), 0.36, *(("wg_lotus", "wg_lotus_l") if name == "FrogPadB" else ("wp_gold", "wp_frog_b")))
    frog(s, "FrogKing", A.FROG_KING, A.FROG_SIZE["King"], LOOKS["King"])
    frog(s, "FrogB", A.FROG_B, A.FROG_SIZE["B"], LOOKS["B"])
    frog(s, "FrogC", A.FROG_C, A.FROG_SIZE["C"], LOOKS["C"])
    z = A.FROG_SIZE["King"]
    ball(s("FrogKingThroat"), Vector(A.FROG_KING) + Vector((0, -0.34, 0.24)) * z, 0.17 * z, "wp_frog_b", 14, 9, 0.9)
    c = Vector(A.FROG_KING) + Vector((0, -0.17, 0.615)) * z            # his crown
    K = s("FrogKing")
    M = T(c) @ R(math.radians(8), 4, "X") @ R(math.radians(9), 4, "Y")
    n = 30
    up = lambda i: 0.13 + 0.15 * abs(math.cos(math.pi * i / 6)) ** 2.2
    K.loft([[M @ Vector((r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), h if h < 0.1 else up(i))) for i in range(n)] for r, h in ((0.2, 0.0), (0.2, 0.05), (0.185, 0.06), (0.215, 1), (0.19, 1), (0.16, 0.05))], "wg_gold", caps=False)
    for i in range(5):
        a = TAU * i * 6 / 30
        ball(K, M @ Vector((0.205 * math.cos(a), 0.205 * math.sin(a), 0.3)), 0.034, "wg_gold", 6, 4)
        ball(K, M @ Vector((0.195 * math.cos(a + 0.6), 0.195 * math.sin(a + 0.6), 0.09)), 0.028, "gem_red", 6, 4)
    fly = s("FrogFly")
    x, y, z = JOINTS["FrogFly"]
    fly.tube([(x, y - 0.12, z), (x, y, z + 0.02), (x, y + 0.12, z), (x, y + 0.2, z - 0.01), (x, y + 0.75, z + 0.02), (x, y + 0.82, z + 0.02)], [0.05, 0.085, 0.07, 0.035, 0.03, 0.012], "wp_blue", 10)
    for i in range(3):
        fly.lathe([(0.036, -0.02), (0.038, 0.0), (0.036, 0.02)], 10, "wp_blue_d", M=T((x, y + 0.36 + 0.14 * i, z + 0.007)) @ R(math.pi / 2, 4, "X"), caps=False)
    for q in (-1, 1):
        ball(fly, (x + q * 0.055, y - 0.17, z + 0.02), 0.06, "wp_blue_d", 10, 6)
        for j, (a, L) in enumerate(((0.12, 0.78), (-0.32, 0.7))):
            w = s("GlassFlyWings")
            pts = [(0.0, 0.0), (0.3, 0.05), (0.75, 0.1), (0.96, 0.06), (1.0, -0.02), (0.9, -0.1), (0.5, -0.12), (0.12, -0.06)]
            c_, s_ = math.cos(a), math.sin(a)
            D.fin(w, [(x + q * (0.05 + L * (u * c_ + v * s_)), y - 0.01 + 0.1 * j + L * (v * c_ - u * s_), z + 0.05 + 0.1 * u) for u, v in pts], "GlassFlyWings", 0.012)
    fill(k, 6.0, 5.0)


# ---------------------------------------------------------------------------
# The small pond, 16 x 12 x 1.5
# ---------------------------------------------------------------------------

def duck(body, head, M, main, dark, wing, chick=False):
    """A duck 1 long, sitting in the water at the origin of M, looking to +x."""
    def hull(k):
        rows = [(-0.52, 0.02, 0.015, 0.2), (-0.46, 0.05, 0.05, 0.16), (-0.36, 0.11, 0.13, 0.09), (-0.2, 0.17, 0.21, 0.04), (0.0, 0.2, 0.245, 0.03), (0.16, 0.195, 0.23, 0.035), (0.3, 0.15, 0.17, 0.05), (0.38, 0.07, 0.08, 0.06), (0.4, 0.015, 0.015, 0.06)]
        n = 16
        k.loft([[(x, w * math.cos(TAU * j / n), m + h * math.sin(TAU * j / n)) for j in range(n)] for x, h, w, m in rows], main)
        if not chick:
            for i in range(3):                                     # tail feathers
                S.feather(k, (-0.4, (i - 1) * 0.05, 0.16), (-1, (i - 1) * 0.35, 0.55), (0.5, 0, 1), 0.24, 0.1, dark if i == 1 else main, 0.02)
        for q in (-1, 1):
            pts = [(0.16, 0.06), (0.1, 0.15), (-0.1, 0.17), (-0.3, 0.17), (-0.42, 0.16), (-0.28, 0.07), (-0.06, 0.0), (0.08, 0.0)]
            k.loft([[(x, q * (0.2 + d) * (1 - 0.9 * max(0, -x - 0.1) ** 1.3 - 0.3 * max(z - 0.05, 0)), z) for x, z in pts] for d in (0.0, 0.06)], wing)
            if not chick:
                for i in range(3):
                    S.feather(k, (-0.12 - 0.06 * i, q * (0.232 - 0.014 * i), 0.1 + 0.02 * i), (-1, -q * 0.32, 0.18), (0, q, 0.3), 0.24, 0.075, dark, 0.02)

    def top(k):
        k.tube(curve([(0.24, 0, 0.1), (0.3, 0, 0.26), (0.32, 0, 0.36), (0.34, 0, 0.44)] if not chick else [(0.2, 0, 0.12), (0.26, 0, 0.24), (0.28, 0, 0.32)], 7), [0.13, 0.11, 0.095, 0.085, 0.085, 0.09, 0.09], main, 12)
        c, r = (Vector((0.355, 0, 0.5)), 0.125) if not chick else (Vector((0.3, 0, 0.42)), 0.185)
        ball(k, c, r, main, 16, 10)
        f = r / 0.125
        k.loft([[(c.x + x * f, y * f, c.z + z * f) for y, z in ((-w, 0.0), (-w * 0.6, h), (w * 0.6, h), (w, 0.0), (w * 0.6, -h * 0.7), (-w * 0.6, -h * 0.7))] for x, w, h, z0 in ((0.09, 0.055, 0.04, 0), (0.15, 0.052, 0.026, 0), (0.2, 0.062, 0.018, 0), (0.235, 0.04, 0.012, 0))], "wp_bill")
        for q in (-1, 1):
            e = c + Vector((0.068, q * 0.092, 0.035)) * f
            ball(k, e, 0.024 * f ** 0.6, "wp_eye", 8, 5)
            ball(k, e + Vector((0.012, q * 0.01, 0.012)), 0.007 * f, "wp_white", 5, 4)
        if chick:
            S.feather(k, c + Vector((-0.02, 0, r * 0.93)), (-0.7, 0, 1), (1, 0, 0.5), 0.12, 0.06, main, 0.02)
    moved(body, M, hull)
    moved(head, M, top)


def land_pond(s, rng):
    k = s("Body")
    W = A.DUCK_WATER
    out = shape(6.45, 4.55, 0.04, 0.5)
    wide = shape(7.6, 5.7, 0.02, 0.2)
    floor(k, out, "wp_pondbed", [(1.03, 0.5), (0.97, 0.36), (0.85, 0.17), (0.5, 0.07), (0.25, 0.06)])
    k.loft([wide(1.0, 0.0), wide(0.985, 0.14), wide(0.94, 0.3), out(1.07, 0.44), out(1.05, 0.47)], "wp_bank", caps=False)
    k.loft([out(1.075, 0.45), out(1.045, 0.5), out(1.0, 0.45), out(0.97, 0.37)], "wp_shore", caps=False)
    sheet(s("WaterPond"), [p[:2] for p in out(1.02, 0)], W, "WaterPond")
    ring_ = out(1.07, 0.0)
    keys = ("wp_rock_a", "wp_rock_c", "wp_rock_b", "wp_rock_e", "wp_rock_d", "wp_rock_a")
    for i in range(17):                                            # stones, in groups with open shore between them
        j = (0, 2, 3, 7, 9, 10, 15, 17, 18, 24, 26, 27, 32, 33, 39, 41, 42)[i]
        p = ring_[j]
        r = rng.uniform(0.46, 0.7) if i % 3 else rng.uniform(0.75, 0.86)
        boulder(k, rng, (p[0], p[1], 0.36), r, keys[(i * 5) % 6], 0.8, 12, 6, 0.32 if i % 3 == 1 else 0)
    for x, y, m in ((-5.3, 2.95, 4), (5.75, -2.3, 3), (0.9, 4.75, 3)):
        for i in range(m):
            cattail(k, rng, x + 0.42 * i - 0.5, y + 0.28 * math.sin(3 * i), 0.4, rng.uniform(0.82, 1.02), 3)
    for i in range(12):
        a = TAU * i / 12 + 0.2
        S.tufts(k, rng, [(7.25 * math.cos(a), 5.25 * math.sin(a))], 0.16, 0.36, 5)
        S.flower(k, rng, 7.1 * math.cos(a + 0.22), 5.1 * math.sin(a + 0.22), 0.18, 0.34, ("daisy", "sky_f", "tulip_y")[i % 3], 0.13, 6)
    for i in range(10):
        a, d = rng.uniform(0, TAU), 4.2 * math.sqrt(rng.random())
        pebble(k, rng, 1.3 * d * math.cos(a), 0.9 * d * math.sin(a), 0.07, rng.uniform(0.09, 0.18), rng.choice(("peb_a", "peb_b", "cob_a")))
    for i, (name, (x, y, r)) in enumerate(POND_PADS.items()):
        lily(s, name, r, W, 0.8 + 2.4 * i, ("wg_lotus", "wg_lotus_l") if i == 0 else ("wp_white", "wp_pearl"))
        G.pad(s(name), x + r * 1.2, y - 0.75 + 0.2 * i, W + 0.015, r * 0.6, 2.0 + i, 16)
    M = lambda n, z: T(A.DUCK_REST[n]) @ Matrix.Scale(z, 4)
    duck(s("DuckMum"), s("DuckMumHead"), M("DuckMum", MUM), "wp_duck", "wp_duck_d", "wp_duck")
    for n in ("DuckOne", "DuckTwo", "DuckThree"):
        duck(s(n), s(n), M(n, CHICK), "wp_down", "wp_down_d", "wp_down_d", True)
    fill(k, 8.0, 6.0)


MODELS = {f.__name__: f for f in (deco_koi_pond, deco_frog_pond, land_pond)}
RARE = {"deco_rainbow_koi": deco_rainbow_koi}                      # in a pack and a texture of its own
SIZES = dict(deco_rainbow_koi=(16, 16, 6), deco_koi_pond=(14, 10, 2), deco_frog_pond=(12, 10, 3), land_pond=(16, 12, 1.5))
WEIGHT = dict(deco_frog_pond=1.15, FrogKing=1.5, FrogB=1.7, FrogC=1.9, FrogFly=1.5, DuckMum=1.4, DuckMumHead=2, DuckOne=1.6, DuckTwo=1.6, DuckThree=1.6)
WEIGHT.update({"RainKoi" + q: 1.4 for q in A.RAIN})
WEIGHT.update({"PondKoi" + q: 1.6 for q in A.KOI})
LOOSE = ["RainBow" + q for q in A.RAIN]


def previews(pack):
    import water_crate as W
    rig = W.load_clips()
    pose = {}
    for item, t in (("deco_koi_pond", 7.2), ("deco_frog_pond", 3.2), ("land_pond", 0.0)):
        pose.update(W.pose_at(rig.CLIPS[A.RIGS[item]["idle"]], t))
    D.scene((1800, 900))
    pack.load({"deco_koi_pond": (-15.5, 0, 0), "deco_frog_pond": (0, 0, 0), "land_pond": (15.5, 0, 0)}, pose)
    D.shot("water_crate_ponds", (0, -32, 19), (0, 0.2, 0), 27)


def previews_rare(pack):
    import water_crate as W
    rig = W.load_clips()
    D.scene((1800, 1100))
    t = A.TOGETHER + 1.05
    pack.load({"deco_rainbow_koi": (0, 0, 0)}, W.pose_at(rig.CLIPS["Water_RainbowKoi_Idle"], t))
    for o in bpy.data.objects:
        if "RainGlow" in o.name:
            o.hide_render = True
    D.shot("water_crate_rainbow_koi", (6, -23, 11.5), (0, 0.2, 1.9), 40)
