"""The Water Crate's smaller pieces: bird bath, hand pump, wishing well, rain chain, and the crate itself.

Run water_crate.py, which bakes this file's models together with the others. Clips: assets/animation/decor_water_small.py, which also
knows where the birds stand and how their wings fold.
"""
import math
import os
import sys

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import TAU, ball, blades, bloom, circle, curve, fin, leaf, rect, sheet, slab

sys.path.insert(0, os.path.join(os.path.dirname(D.HERE), "animation"))
from decor_water_small import BIRD, BIRDS, WISH, fold  # noqa: E402

T, R = Matrix.Translation, Matrix.Rotation

D.B.PAINTS.update({
    "ws_lime": D.sol((204, 190, 166), (240, 230, 208), 1.1), "ws_lime_d": D.sol((176, 162, 142), (212, 200, 178), 1.1), "ws_bowl": D.sol((126, 186, 190), (176, 220, 214), 1.0),
    "ws_fieldA": D.sol((160, 152, 160), (202, 194, 194), 1.1), "ws_fieldB": D.sol((184, 166, 146), (222, 206, 182), 1.1), "ws_fieldC": D.sol((136, 134, 152), (174, 172, 186), 1.1),
    "ws_fieldD": D.sol((198, 184, 168), (232, 220, 202), 1.1), "ws_mortar": D.sol((106, 92, 88), (136, 120, 112), 1.2), "ws_shaft": D.sol((52, 58, 70), (78, 86, 96), 1.0),
    "ws_iron": D.sol((34, 92, 92), (66, 134, 128), 0.9), "ws_iron_d": D.sol((24, 66, 70), (44, 98, 98), 0.9), "ws_steel": D.sol((92, 98, 114), (146, 152, 166), 0.9),
    "ws_wood": ("planks", dict(c0=(138, 94, 60), c1=(182, 132, 86), w=7.0, mode="v", gap=(138, 94, 60), grain=1.1)), "ws_wood_l": ("planks", dict(c0=(172, 124, 78), c1=(208, 160, 108), w=7.0, mode="v", gap=(172, 124, 78), grain=1.0)),
    "ws_wood_x": ("planks", dict(c0=(138, 94, 60), c1=(182, 132, 86), w=7.0, mode="h", gap=(138, 94, 60), grain=1.1)),
    "ws_shA": D.sol((174, 84, 62), (208, 116, 84), 0.9), "ws_shB": D.sol((190, 100, 70), (224, 136, 98), 0.9), "ws_shC": D.sol((152, 70, 58), (184, 98, 76), 0.9),
    "ws_gable": ("planks", dict(c0=(232, 220, 192), c1=(252, 244, 224), w=0.55, mode="v", gap=(188, 170, 140), grain=0.5)), "ws_trim": D.sol((92, 150, 146), (126, 184, 174), 0.8),
    "ws_copper": D.sol((198, 104, 62), (240, 152, 104), 1.0), "ws_copper_l": D.sol((232, 146, 96), (255, 190, 142), 1.0), "ws_copper_d": D.sol((146, 74, 50), (182, 102, 70), 1.0), "ws_verdi": D.sol((94, 164, 146), (138, 200, 178), 1.2),
    "ws_bluea": D.sol((48, 112, 200), (86, 156, 232), 1.4), "ws_blueb": D.sol((28, 78, 158), (50, 108, 192), 1.4), "ws_bluec": D.sol((108, 172, 236), (152, 204, 250), 1.4),
    "ws_rust": D.sol((232, 112, 54), (252, 154, 88), 1.4), "ws_white": D.sol((244, 238, 226), (255, 253, 248), 1.4), "ws_robina": D.sol((122, 96, 82), (156, 126, 106), 1.4), "ws_robinb": D.sol((90, 70, 62), (118, 94, 82), 1.4),
    "ws_robinc": D.sol((158, 130, 108), (188, 160, 134), 1.4), "ws_red": D.sol((226, 76, 38), (250, 116, 62), 1.4), "ws_yela": D.sol((250, 200, 44), (255, 228, 100), 1.4), "ws_yelb": D.sol((92, 84, 72), (122, 112, 94), 1.4),
    "ws_yelc": D.sol((255, 234, 130), (255, 246, 184), 1.4), "ws_beak": D.sol((236, 150, 46), (255, 190, 84), 1.4), "ws_beak_d": D.sol((72, 66, 72), (104, 96, 100), 1.4), "ws_leg": D.sol((150, 96, 70), (186, 126, 92), 1.4),
    "ws_duck": D.sol((252, 204, 36), (255, 228, 92), 1.0), "ws_duck_b": D.sol((244, 118, 34), (255, 152, 62), 1.0), "ws_bucket": ("planks", dict(c0=(166, 116, 72), c1=(206, 156, 104), w=0.3, mode="v", gap=(108, 74, 48), grain=0.8)),
    "ws_seaA": D.sol((40, 118, 176), (68, 152, 204), 1.0), "ws_seaB": D.sol((72, 164, 206), (112, 196, 226), 1.0), "ws_foam": D.sol((226, 244, 248), (252, 255, 255), 1.0), "ws_koi": D.sol((244, 104, 34), (255, 142, 58), 1.2),
    "ws_iris": D.sol((112, 86, 196), (158, 128, 230), 1.4), "ws_soil": D.sol((104, 78, 58), (138, 106, 78), 1.6), "ws_pool": D.sol((38, 92, 104), (58, 122, 128), 1.0),
    "ws_eye": D.sol((18, 14, 22), (28, 22, 32), 1.0), "ws_moss": D.sol((84, 142, 48), (124, 178, 66), 1.8),
})
for _k in list(D.B.PAINTS):
    if _k.startswith("ws_"):
        D.B.FINISH[_k] = dict(ao_dist=0.35, ao_amt=0.55, edge_amt=0.2, top=0.04, edge_r=0.04)
for _k in ("eye", "bluea", "blueb", "bluec", "rust", "white", "robina", "robinb", "robinc", "red", "yela", "yelb", "yelc", "beak", "beak_d", "duck", "duck_b"):
    D.B.FINISH["ws_" + _k] = dict(ao_dist=0.12, ao_amt=0.35, edge_amt=0.0, top=0.05)
for _k in ("lf_a", "lf_b", "lf_c", "stem", "daisy", "ws_moss"):    # soft things have no worn edges
    D.B.FINISH[_k] = dict(ao_dist=0.6, ao_amt=0.5, edge_amt=0.0, top=0.04)

WATER = (112, 200, 218)
PLAIN = {"CrateGlow": (140, 236, 240), "WaterBath": WATER, "WaterTub": WATER, "WaterWell": (70, 150, 180), "WaterRain": WATER, "WaterCrateLid": (96, 196, 214)}
JOINTS = {"CrateBody": (0, 0, 0), "CrateLid": (0, 1.9, 3.3),
          "PumpHandle": (0.3, 1.1, 3.72), "PumpRod": (0, 1.1, 4.0), "PumpDuck": (-0.45, -0.95, 1.12),
          "WellCrank": (0, 0, 5.75), "WellBucket": (0, 0, 5.5), "WellCoin": WISH,
          "RainChain": (0, -0.35, 7.78), "RainChainLow": (0, -0.35, 4.42)}
HANG = {"CrateLid": "CrateBody", "CrateGlow": "CrateBody", "WaterCrateLid": "CrateLid", "RainChainLow": "RainChain"}
SHOULDER, NECK = (0.212, -0.13, 0.5), (0, -0.23, 0.53)               # of a bird 1 long
for _b, _p in BIRDS.items():
    _n = "BathBird" + _b
    JOINTS[_n] = _p
    JOINTS[_n + "Head"] = tuple(p + BIRD * q for p, q in zip(_p, NECK))
    for _s, _q in (("L", -1), ("R", 1)):
        JOINTS[_n + "Wing" + _s] = (_p[0] + BIRD * _q * SHOULDER[0], _p[1] + BIRD * SHOULDER[1], _p[2] + BIRD * SHOULDER[2])
        HANG[_n + "Wing" + _s] = _n
    HANG[_n + "Head"] = _n


# ---------------------------------------------------------------------------
# Little things
# ---------------------------------------------------------------------------

def ring(r, z, n, f=None, at=(0, 0)):
    """A ring of n points; f(angle) scales the radius."""
    return [(at[0] + r * (f(TAU * i / n) if f else 1) * math.cos(TAU * i / n), at[1] + r * (f(TAU * i / n) if f else 1) * math.sin(TAU * i / n), z) for i in range(n)]


def tint(k, start, pick):
    """Paints the faces built since number `start` by where they are: pick(centre) gives a key or None."""
    for f in D.faces_of(k, start):
        key = pick(f.calc_center_median())
        if key:
            f.material_index = k.mi(key)


def tufts(k, rng, spots, z=0.0, h=0.34, n=6):
    for x, y in spots:
        blades(k, rng, x, y, z, rng.choice(("turf", "turf_l", "moss")), n, h, z + h * 1.25)


def flower(k, rng, x, y, z, h, key, r=0.13, petals=7):
    dx, dy = rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07)
    top = Vector((x + dx, y + dy, z + h))
    k.tube([(x, y, z - 0.03), (x + dx * 0.3, y + dy * 0.3, z + h * 0.55), top], 0.018, "stem", 4, caps=False)
    a = rng.uniform(0, TAU)
    leaf(k, Vector((x, y, z + 0.02)), Vector((0, 0, 1)), Vector((math.cos(a), math.sin(a), 0)), h * 0.6, h * 0.2, "lf_b", 0.7)
    bloom(k, top, (dx * 2, dy * 2 - 0.3, 1), r, key, "lily_heart", petals)


def moss(k, rng, x, y, z, r):
    """A soft cushion."""
    a = rng.uniform(0, TAU)
    ball(k, (x, y, z), r, "ws_moss", 10, 5, 0.42, wob=lambda d: 1 + 0.12 * math.sin(3 * math.atan2(d.y, d.x) + a))


def ivy(k, p, n, down, size, key):
    """An ivy leaf: three lobes, a little hollow along the middle."""
    lay = D.soft_layer(k)
    d = (down - n * down.dot(n)).normalized()
    d = (d + n * 0.22).normalized()
    w = d.cross(n).normalized()
    up = w.cross(d).normalized()
    up = up if up.dot(n) > 0 else -up
    rim = [(-0.08, 0.0, 0), (-0.16, 0.3, 0.05), (0.2, 0.52, 0.09), (0.34, 0.3, 0.05), (0.66, 0.27, 0.05), (1.0, 0.0, 0), (0.66, -0.27, 0.05), (0.34, -0.3, 0.05), (0.2, -0.52, 0.09), (-0.16, -0.3, 0.05)]
    v = [k.bm.verts.new(p + d * size * a + w * size * b + up * size * h) for a, b, h in rim]
    c = k.bm.verts.new(p + d * size * 0.28)
    for q in v + [c]:
        q[lay] = n
    for i in range(10):
        k.bm.faces.new((v[i], v[(i + 1) % 10], c)).material_index = k.mi(key)


def vine(k, rng, line, leaves, size, out, r=0.03):
    """Ivy along `line`; out(p) is the way its leaves look."""
    k.tube(line, [r] * (len(line) - 1) + [r * 0.4], "trunk", 5, caps=False)
    for i in range(leaves):
        p = line[min(int((i + 0.5) / leaves * len(line)), len(line) - 1)]
        n = Vector(out(p)).normalized()
        side = Vector((0, 0, 1)).cross(n) * (1 if i % 2 else -1)
        ivy(k, p + n * (r + 0.01) + side * size * 0.12, n, side * 0.8 + Vector((0, 0, -0.8)), size * rng.uniform(0.75, 1.2), rng.choice(("lf_a", "lf_a", "lf_b", "lf_c")))


def scroll(at, r, turns, start, way=1, n=16, plane=((1, 0, 0), (0, 0, 1))):
    """A spiral, from outside in."""
    a, b = Vector(plane[0]), Vector(plane[1])
    out = []
    for i in range(n):
        u = i / (n - 1)
        t = start + way * TAU * turns * u
        out.append(Vector(at) + (a * math.cos(t) + b * math.sin(t)) * r * (1 - 0.78 * u))
    return out


def waterline(s, part, r, z, at=(0, 0), n=36):
    sheet(s(part), circle(at[0], at[1], r, n), z, part)


# ---------------------------------------------------------------------------
# Birds
# ---------------------------------------------------------------------------

def feather(k, p, d, n, length, width, key, thick=0.016):
    """A rounded feather from p along d, lying in the plane that n looks out of."""
    d, n = Vector(d).normalized(), Vector(n).normalized()
    w = n.cross(d)
    p = Vector(p)
    pts = [p + d * length * a + w * width * b for a, b in ((0, -0.3), (0.55, -0.5), (0.86, -0.36), (1, 0), (0.86, 0.36), (0.55, 0.5), (0, 0.3))]
    fin(k, pts, key, thick)


def wing(k, q, c):
    """A spread wing from the shoulder outwards: long feathers, a row of shorter ones over them and a smooth shoulder, on both sides."""
    X = lambda x, y, z=0.0: (q * x, y, z)
    for i in range(9):
        u = i / 8
        at = X(0.03 + 0.40 * u, -0.03 - 0.02 * u)
        a = math.radians(86 - 70 * u ** 1.3)
        feather(k, at, X(math.cos(a), math.sin(a)), (0, 0, 1), 0.29 + 0.14 * u, 0.115, c["tip"] if i > 3 else c["wing"], 0.012 + 0.002 * (i % 2))
    for i in range(7):
        u = i / 6
        a = math.radians(84 - 62 * u ** 1.3)
        feather(k, X(0.02 + 0.40 * u, -0.05), X(math.cos(a), math.sin(a)), (0, 0, 1), 0.19 + 0.04 * u, 0.115, c["bar"], 0.034 + 0.002 * (i % 2))
    pts = [X(-0.04, -0.06), X(0.1, -0.115), X(0.28, -0.135), X(0.44, -0.11), X(0.5, -0.045), X(0.4, 0.03), X(0.22, 0.07), X(0.06, 0.09), X(-0.05, 0.05)]
    k.loft([[(x, y, z) for x, y, _ in pts] for z in (-0.028, 0.028)][::1], c["wing"], caps=False)
    m = (q * 0.2, -0.02)
    for sgn in (-1, 1):
        inner = [(m[0] + (x - m[0]) * 0.55, m[1] + (y - m[1]) * 0.55, sgn * 0.044) for x, y, _ in pts]
        k.loft([[(x, y, sgn * 0.028) for x, y, _ in pts], inner], c["wing"], caps=False)
        k.bm.faces.new([k.bm.verts.new(p) for p in inner]).material_index = k.mi(c["wing"])


def songbird(s, name, at, c, crest=False):
    """Standing at `at`, looking to the front, wings folded. Its head and wings are joints of their own."""
    M = T(at) @ Matrix.Scale(BIRD, 4)

    def body(k):
        line = [(-0.37, 0.42, 0.04), (-0.34, 0.41, 0.13), (-0.24, 0.385, 0.212), (-0.08, 0.352, 0.246), (0.1, 0.345, 0.224), (0.27, 0.365, 0.15), (0.42, 0.4, 0.078), (0.5, 0.42, 0.03)]
        rows = curve(line, 13)
        n = 16
        rings = [[(r * math.cos(TAU * (i + 0.5) / n), y, z + r * 1.02 * math.sin(TAU * (i + 0.5) / n)) for i in range(n)] for y, z, r in rows]
        v = k.loft(rings, c["back"])
        k.bm.verts.index_update()
        first = v[0].index
        for f in {f for q in v for f in q.link_faces}:             # painted along the mesh, so that the colours meet in clean lines
            row = min(q.index - first for q in f.verts) // n
            low = f.calc_center_median().z - sum(rings[row][i][2] for i in range(n)) / n < (0.14 if row < 5 else -0.05)
            if low and (len(f.verts) == 4 or row == 0):
                f.material_index = k.mi(c["breast"] if row < 5 else c["belly"])
        for i in range(5):                                         # tail
            a = (i - 2) * 0.16
            feather(k, (0.02 * (i - 2), 0.36, 0.43 - 0.008 * abs(i - 2)), (math.sin(a), math.cos(a), 0.05), (0, -0.05, 1), 0.5 - 0.03 * abs(i - 2), 0.12, c["tip"] if i % 2 == 0 else c["wing"], 0.02)
        for q in (-1, 1):
            ball(k, (q * 0.09, 0.0, 0.17), 0.066, c["belly"], 8, 5)
            k.tube([(q * 0.09, 0.0, 0.16), (q * 0.095, 0.025, 0.08), (q * 0.09, 0.0, 0.015)], 0.017, "ws_leg", 6)
            for t in (-0.055, 0.0, 0.055):
                k.tube([(q * 0.09, 0.0, 0.014), (q * 0.09 + t, -0.115, 0.012)], [0.016, 0.008], "ws_leg", 5)
            k.tube([(q * 0.09, 0.0, 0.014), (q * 0.09, 0.07, 0.012)], [0.016, 0.008], "ws_leg", 5)

    def head(k):
        face = T((0, -0.29, 0.665)) @ R(math.radians(128), 4, "X")  # rings round the face, for the same reason
        start = len(k.bm.faces)
        ball(k, (0, 0, 0), 0.2, c["cap"], 18, 12, 1.0, M=face)
        axis = face.to_3x3() @ Vector((0, 0, 1))
        tint(k, start, lambda p: c["breast"] if (p - Vector((0, -0.29, 0.665))).normalized().dot(axis) > 0.42 else None)
        for q in (-1, 1):
            d = Vector((q * 0.66, -0.68, 0.24)).normalized()
            eye = Vector((0, -0.29, 0.665)) + d * 0.188
            ball(k, eye, 0.041, "ws_eye", 8, 5)
            ball(k, eye + d * 0.03 + Vector((0, 0, 0.018)), 0.013, "ws_white", 6, 4)
        k.lathe([(0.052, 0.0), (0.044, 0.05), (0.022, 0.12), (0.0, 0.165)], 8, c["beak"], M=T((0, -0.478, 0.655)) @ R(math.radians(86), 4, "X") @ Matrix.Diagonal((1.0, 0.72, 1, 1)), caps=False)
        if crest:
            for i in range(4):
                feather(k, (0, -0.33 + 0.06 * i, 0.835 - 0.012 * i * i), (0, 1, 0.75 - 0.2 * i), (0.0, -0.6, 1), 0.17, 0.09, c["cap"], 0.03)

    D.moved(s(name), M, body)
    D.moved(s(name + "Head"), M, head)
    for q, side in ((-1, "L"), (1, "R")):
        F = Matrix(fold(q)).to_4x4()
        D.moved(s(name + "Wing" + side), M @ T((q * SHOULDER[0], SHOULDER[1], SHOULDER[2])) @ F, lambda k, q=q: wing(k, q, c))


BLUEBIRD = dict(back="ws_bluea", cap="ws_bluea", breast="ws_rust", belly="ws_white", wing="ws_bluea", bar="ws_bluec", tip="ws_blueb", beak="ws_beak_d")
ROBIN = dict(back="ws_robina", cap="ws_robina", breast="ws_red", belly="ws_white", wing="ws_robina", bar="ws_robinc", tip="ws_robinb", beak="ws_beak_d")
CANARY = dict(back="ws_yela", cap="ws_yela", breast="ws_yela", belly="ws_yelc", wing="ws_yela", bar="ws_yelc", tip="ws_yelb", beak="ws_beak")


def deco_birdbath(s, rng):
    """A scalloped limestone bowl on a fluted column with ivy, and three birds that come and go."""
    k = s("Body")
    slab(k, [(x * 1.49, y * 1.49) for x, y in ((-1, -0.52), (-0.52, -1), (0.52, -1), (1, -0.52), (1, 0.52), (0.52, 1), (-0.52, 1), (-1, 0.52))], 0.0, 0.26, "ws_lime_d", 0.06)
    slab(k, [(x * 1.16, y * 1.16) for x, y in ((-1, -0.48), (-0.48, -1), (0.48, -1), (1, -0.48), (1, 0.48), (0.48, 1), (-0.48, 1), (-1, 0.48))], 0.24, 0.48, "ws_lime", 0.06)
    for i in range(4):                                             # a carved flower on each long side
        M = R(i * math.pi / 2, 4, "Z") @ T((0, -1.485, 0.13)) @ R(math.pi / 2, 4, "X")
        bloom(k, M.translation, M.to_3x3() @ Vector((0, 0, 1)), 0.1, "ws_lime", "ws_lime", 6, 0.12)
    k.lathe([(0.86, 0.46), (0.9, 0.5), (0.91, 0.57), (0.86, 0.63), (0.74, 0.66), (0.66, 0.72), (0.63, 0.8), (0.66, 0.84), (0.66, 0.9), (0.6, 0.94)], 32, "ws_lime", caps=False)
    flute = lambda a: 1 - 0.11 * abs(math.cos(7 * a)) ** 3
    n = 56
    k.loft([ring(r, z, n, flute if f else None) for r, z, f in ((0.6, 0.93, 0), (0.52, 0.99, 0), (0.5, 1.03, 1), (0.42, 1.5, 1), (0.4, 1.95, 1), (0.42, 2.3, 1), (0.44, 2.36, 0))], "ws_lime", caps=False)
    k.lathe([(0.44, 2.35), (0.53, 2.38), (0.55, 2.43), (0.52, 2.48), (0.46, 2.5), (0.46, 2.54)], 28, "ws_lime_d", caps=False)
    lobes = 12
    shell = lambda d: (lambda a: 1 + d * (abs(math.cos(lobes / 2 * a)) ** 0.7 - 0.72))
    n = lobes * 6
    bowl = [(0.45, 2.52, 0.0), (0.58, 2.58, 0.1), (0.86, 2.71, 0.15), (1.14, 2.9, 0.15), (1.31, 3.1, 0.12), (1.38, 3.2, 0.1), (1.395, 3.28, 0.085), (1.35, 3.33, 0.075), (1.25, 3.325, 0.05), (1.18, 3.26, 0.0), (1.12, 3.14, 0.0)]
    k.loft([ring(r, z, n, shell(d)) for r, z, d in bowl], "ws_lime", caps=False)
    k.lathe([(1.12, 3.14), (0.95, 3.07), (0.5, 3.035), (0.0, 3.03)], n, "ws_bowl", caps=False)
    for i in range(lobes):                                         # a pearl in every fold of the lip
        a = TAU * (i + 0.5) / lobes
        ball(k, (1.275 * math.cos(a), 1.275 * math.sin(a), 3.16), 0.06, "ws_lime_d", 8, 5)
    waterline(s, "WaterBath", 1.155, 3.2, n=72)
    # ivy up the column
    line = []
    for i in range(26):
        u = i / 25
        a = -2.5 + 5.2 * u
        r = 0.56 + 0.36 * max(1 - u * 5, 0) - 0.03 * u
        line.append(Vector((r * math.cos(a), r * math.sin(a), 0.5 + 0.42 * min(u * 5, 1) + 1.42 * max(u - 0.16, 0) / 0.84)))
    vine(k, rng, line, 26, 0.23, lambda p: (p.x, p.y, 0.15))
    for x, y, z, r in ((0.95, -0.78, 0.26, 0.2), (0.76, -0.92, 0.27, 0.13), (-1.05, 0.5, 0.26, 0.21), (-0.72, -0.62, 0.48, 0.15), (0.6, 0.72, 0.48, 0.17)):
        moss(k, rng, x, y, z, r)
    for x, y, z, key in ((1.02, -0.86, 0.3, "daisy"), (0.86, -1.02, 0.28, "daisy"), (1.16, -0.7, 0.26, "sky_f"), (-1.12, 0.42, 0.3, "violet"), (-1.0, 0.66, 0.3, "daisy"), (-0.78, -0.72, 0.52, "sky_f")):
        flower(k, rng, x, y, z, rng.uniform(0.2, 0.32), key, 0.095)
    tufts(k, rng, [(-1.22, -0.78), (1.24, 0.72), (0.3, -1.34), (-0.5, 1.34), (-0.95, -1.05)], 0.0, 0.42, 5)
    songbird(s, "BathBirdA", BIRDS["A"], BLUEBIRD)
    songbird(s, "BathBirdB", BIRDS["B"], ROBIN)
    songbird(s, "BathBirdC", BIRDS["C"], CANARY, True)


# ---------------------------------------------------------------------------
# Hand pump
# ---------------------------------------------------------------------------

def deco_hand_pump(s, rng):
    """An ornate cast iron pump over a wooden tub, with a rubber duck in it."""
    k = s("Body")
    y0 = 1.1
    cobbles = D.cells(rng, (-1.5, -2.0, 1.5, 2.0), 11, 4)          # a little yard of flags
    k.box((2.98, 3.98, 0.1), (0, 0, 0.05), "ws_soil", 0.0)
    for p in cobbles:
        c = D.centre(p)
        if math.hypot(c[0], c[1] + 0.72) < 0.5:
            continue
        slab(k, D.rounded(D.inset(p, 0.035), 0.2), 0.05, rng.uniform(0.17, 0.21), rng.choice(("ws_fieldA", "ws_fieldB", "ws_fieldC", "ws_fieldD")), 0.05)
    # the tub, of staves
    cy, staves = -0.72, 16
    stave = lambda a: 1 - 0.035 * (abs(math.sin(staves / 2 * a)) < 0.12)
    n = staves * 3
    k.loft([ring(r, z, n, stave if g else None, (0, cy)) for r, z, g in ((1.05, 0.16, 1), (1.13, 0.7, 1), (1.17, 1.2, 1), (1.15, 1.25, 1), (1.05, 1.25, 1), (1.0, 0.95, 0))], "ws_wood_l", caps=False)
    k.lathe([(1.02, 0.96), (0.0, 0.96)], 32, "ws_pool", at=(0, cy, 0), caps=False)
    for z, r in ((0.36, 1.083), (0.98, 1.158)):
        k.lathe([(r - 0.03, z - 0.07), (r + 0.035, z - 0.06), (r + 0.045, z + 0.06), (r - 0.0, z + 0.07)], 32, "ws_steel", at=(0, cy, 0), caps=False)
        ball(k, (0.42, cy - math.sqrt((r + 0.04) ** 2 - 0.42 ** 2), z), 0.038, "ws_steel", 6, 4)
        ball(k, (0.3, cy - math.sqrt((r + 0.04) ** 2 - 0.3 ** 2), z), 0.038, "ws_steel", 6, 4)
    for q in (-1, 1):                                              # two staves stand up as handles
        for d in (-0.15, 0.15):
            k.beam((q * 1.1, cy + d, 1.1), (q * 1.13, cy + d, 1.5), 0.13, 0.12, (1, 0, 0), "ws_wood", 0.03)
        k.tube(curve([(q * 1.12, cy - 0.3, 1.5), (q * 1.13, cy, 1.56), (q * 1.12, cy + 0.3, 1.5)], 7), 0.062, "ws_wood", 8)
    waterline(s, "WaterTub", 1.03, 1.1, (0, cy))
    # the pump
    at = (0, y0, 0)
    slab(k, [(x * 0.62, y0 + y * 0.62) for x, y in circle(0, 0, 1.08, 8, TAU / 16)], 0.18, 0.4, "ws_lime", 0.05)
    k.lathe([(0.5, 0.38), (0.52, 0.42), (0.5, 0.48), (0.38, 0.52), (0.3, 0.6), (0.27, 0.72), (0.31, 0.76), (0.31, 0.82), (0.25, 0.86)], 24, "ws_iron", at=at, caps=False)
    for i in range(6):
        a = TAU * (i + 0.5) / 6
        k.lathe([(0.05, 0.0), (0.05, 0.03), (0.03, 0.055), (0.0, 0.06)], 6, "brass_l", at=(0.44 * math.cos(a), y0 + 0.44 * math.sin(a), 0.475), caps=False)
    ribs = lambda a: 1 + 0.07 * abs(math.cos(4 * a)) ** 6
    k.loft([ring(r, z, 32, ribs if f else None, (0, y0)) for r, z, f in ((0.24, 0.84, 0), (0.235, 0.9, 1), (0.215, 1.6, 1), (0.215, 2.02, 1), (0.23, 2.08, 0))], "ws_iron", caps=False)
    k.lathe([(0.225, 2.06), (0.3, 2.1), (0.31, 2.16), (0.27, 2.22), (0.28, 2.26), (0.35, 2.42), (0.37, 2.6), (0.35, 2.78), (0.29, 2.95), (0.28, 3.0), (0.34, 3.04), (0.35, 3.1), (0.31, 3.15)], 28, "ws_iron", at=at, caps=False)
    for z, r in ((2.13, 0.31), (3.07, 0.35)):
        k.lathe([(r - 0.02, z - 0.045), (r + 0.025, z - 0.02), (r + 0.025, z + 0.02), (r - 0.02, z + 0.045)], 28, "brass_l", at=at, caps=False)
    k.lathe([(0.32, 3.13), (0.29, 3.3), (0.2, 3.46), (0.12, 3.52), (0.12, 3.6), (0.0, 3.61)], 24, "ws_iron_d", at=at, caps=False)
    spout = curve([(0, y0 - 0.2, 2.5), (0, y0 - 0.62, 2.62), (0, y0 - 1.05, 2.62), (0, y0 - 1.36, 2.42), (0, y0 - 1.44, 2.12)], 10)
    k.tube(spout, [0.21, 0.175, 0.16, 0.15, 0.145, 0.14, 0.14, 0.145, 0.16, 0.18], "ws_iron", 12)
    k.lathe([(0.17, 2.1), (0.215, 2.08), (0.215, 2.14), (0.17, 2.18)], 18, "brass_l", at=(0, y0 - 1.445, 0), closed=True)
    k.lathe([(0.15, 2.105), (0.0, 2.105)], 14, "bead", at=(0, y0 - 1.445, 0), caps=False)
    ball(k, (0, y0 - 1.06, 2.83), 0.075, "brass_l", 10, 6)                                             # a knob, and a scroll under the spout
    k.tube([(0, y0 - 1.06, 2.7), (0, y0 - 1.06, 2.8)], 0.04, "brass_l", 8)
    k.tube(curve([(0, y0 - 0.23, 1.55), (0, y0 - 0.5, 1.75), (0, y0 - 0.66, 2.1), (0, y0 - 0.72, 2.48)], 9), 0.045, "ws_iron_d", 8)
    k.tube(scroll((0, y0 - 0.42, 1.52), 0.18, 1.1, 0.9, -1, 14, ((0, -1, 0), (0, 0, 1))), 0.036, "ws_iron_d", 7)
    for q in (-1, 1):                                              # the fork that holds the handle
        k.tube(curve([(0.16, y0 + q * 0.1, 3.3), (0.26, y0 + q * 0.13, 3.5), (0.3, y0 + q * 0.1, 3.72)], 6), [0.07, 0.06, 0.055, 0.055, 0.06, 0.07], "ws_iron_d", 8)
    k.cyl(0.055, 0.34, (0.3, y0 - 0.17, 3.72), "brass_l", 10, "Y")
    h = s("PumpHandle")
    grip = curve([(0.0, y0, 3.86), (0.3, y0, 3.72), (0.72, y0, 3.56), (1.06, y0, 3.12), (1.12, y0, 2.6), (1.2, y0, 2.2)], 13)
    h.tube(grip, [0.05, 0.065, 0.075] + [0.062] * 7 + [0.066, 0.07, 0.05], "ws_iron", 8)
    h.tube([grip[-1] + Vector((-0.01, 0, 0.1)), grip[-1] + Vector((0.02, 0, -0.08)), grip[-1] + Vector((0.06, 0, -0.3))], [0.085, 0.1, 0.085], "gem_red", 12)
    ball(h, grip[-1] + Vector((0.066, 0, -0.34)), 0.09, "brass_l", 10, 7)
    rod = s("PumpRod")
    rod.tube([(0, y0, 3.42), (0, y0, 4.12)], 0.05, "ws_steel", 10)
    rod.lathe([(0.0, 4.08), (0.1, 4.1), (0.12, 4.16), (0.08, 4.22), (0.13, 4.32), (0.1, 4.44), (0.04, 4.52), (0.0, 4.66)], 16, "brass_l", at=at, caps=False)
    # a rubber duck
    d = s("PumpDuck")
    def duck(q):
        rows = curve([(-0.27, 0.13, 0.03), (-0.2, 0.1, 0.15), (0, 0.07, 0.215), (0.16, 0.1, 0.17), (0.29, 0.22, 0.05), (0.33, 0.27, 0.01)], 10)
        q.loft([[(r * math.cos(TAU * i / 14), y, z + 0.62 * r * math.sin(TAU * i / 14)) for i in range(14)] for y, z, r in rows], "ws_duck")
        ball(q, (0, -0.13, 0.31), 0.145, "ws_duck", 14, 9)
        ball(q, (0, -0.29, 0.285), 0.07, "ws_duck_b", 10, 6, 0.42)
        for p in (-1, 1):
            ball(q, (p * 0.075, -0.235, 0.355), 0.024, "ws_eye", 8, 5)
            q.tube([(p * 0.19, -0.08, 0.13), (p * 0.215, 0.06, 0.15), (p * 0.17, 0.2, 0.21)], [0.035, 0.06, 0.02], "ws_duck", 8)
    D.moved(d, T((-0.45, -0.95, 1.08)) @ R(math.radians(-50), 4, "Z") @ Matrix.Scale(1.12, 4), duck)
    for x, y, r in ((-1.18, 1.5, 0.2), (-0.98, 1.68, 0.14), (1.2, 0.62, 0.16)):
        moss(k, rng, x, y, 0.17, r)
    for x, y, key in ((-1.22, 1.42, "daisy"), (-1.0, 1.72, "tulip_y"), (-1.3, 1.7, "daisy"), (1.24, 0.72, "sky_f")):
        flower(k, rng, x, y, 0.2, rng.uniform(0.22, 0.36), key, 0.1)
    tufts(k, rng, [(-1.36, 1.1), (1.38, 1.7), (1.3, 0.45), (-1.34, 0.4), (0.7, 1.84)], 0.08, 0.4, 5)


# ---------------------------------------------------------------------------
# Wishing well
# ---------------------------------------------------------------------------

def arc_stone(k, r0, r1, a0, a1, z0, z1, key, b=0.07, bulge=0.05):
    """One stone of a round wall: soft edges, its face a little domed."""
    da = b / r1
    m = (a0 + a1) / 2
    pts = [(a0 + da, z0), (m, z0), (a1 - da, z0), (a1, z0 + b), (a1, z1 - b), (a1 - da, z1), (m, z1), (a0 + da, z1), (a0, z1 - b), (a0, z0 + b)]
    zm = (z0 + z1) / 2
    P = lambda r, f: [(r * math.cos(m + (a - m) * f), r * math.sin(m + (a - m) * f), zm + (z - zm) * (f if f > 0.9 else f * 0.96)) for a, z in pts]
    f = 1 - 1.3 * b / max((z1 - z0) / 2, 1e-3) * 0.6
    k.loft([P(r0, 1.0), P(r1 - b, 1.0), P(r1, f)], key, caps=False)
    mid = k.bm.verts.new(((r1 + bulge) * math.cos(m), (r1 + bulge) * math.sin(m), zm))
    rim = [k.bm.verts.new(p) for p in P(r1, f)]
    for i in range(10):
        k.bm.faces.new((rim[i], rim[(i + 1) % 10], mid)).material_index = k.mi(key)


def deco_wishing_well(s, rng):
    """Fieldstone, a sagging shingle roof, a bucket on a rope and a coin on its way in."""
    k = s("Body")
    k.lathe([(3.49, 0.0), (3.49, 0.05), (3.3, 0.13), (2.6, 0.15)], 40, "turf", caps=False)
    fields = ("ws_fieldA", "ws_fieldA", "ws_fieldB", "ws_fieldC", "ws_fieldD")
    k.lathe([(2.62, 0.1), (2.55, 2.2)], 36, "ws_mortar", caps=False)
    z = 0.1
    for row, h in enumerate((0.78, 0.7, 0.62)):
        n = 12
        cuts = [TAU * (i + (row % 2) * 0.5 + rng.uniform(-0.16, 0.16)) / n for i in range(n)]
        for i in range(n):
            a0, a1 = cuts[i], cuts[(i + 1) % n] + (TAU if i == n - 1 else 0)
            gap = 0.018
            arc_stone(k, 2.56, 2.76 - row * 0.05 + rng.uniform(-0.03, 0.03), a0 + gap, a1 - gap, z + 0.025, z + h - 0.025, rng.choice(fields), 0.1, 0.06)
        z += h
    n = 12                                                         # coping
    for i in range(n):
        a0, a1 = TAU * (i + 0.2) / n + 0.014, TAU * (i + 1.2) / n - 0.014
        poly = [(3.0 * math.cos(a0 + (a1 - a0) * q / 4), 3.0 * math.sin(a0 + (a1 - a0) * q / 4)) for q in range(5)] + [(2.18 * math.cos(a1 - (a1 - a0) * q / 2), 2.18 * math.sin(a1 - (a1 - a0) * q / 2)) for q in range(3)]
        slab(k, poly, 2.2, 2.62 + rng.uniform(-0.015, 0.015), ("ws_lime", "ws_lime_d", "ws_fieldD")[i % 3], 0.07)
    k.lathe([(2.22, 2.5), (2.2, 1.0), (0.0, 0.98)], 32, "ws_shaft", caps=False)
    waterline(s, "WaterWell", 2.21, 1.4)
    # posts with braces, on iron shoes
    for q in (-1, 1):
        x = q * 2.58
        k.box((0.5, 0.5, 5.5), (x, 0, 5.3), "ws_wood", 0.08, 2)
        k.box((0.64, 0.64, 0.3), (x, 0, 2.76), "ws_steel", 0.05)
        for yy in (-1, 1):
            ball(k, (x, yy * 0.33, 2.76), 0.05, "ws_steel", 6, 4)
            k.tube(curve([(x, yy * 0.18, 6.35), (x, yy * 0.75, 6.75), (x, yy * 1.15, 7.4), (x, yy * 1.3, 8.05)], 7), 0.13, "ws_wood_x", 4, square=True)
        k.beam((x, -2.2, 8.0), (x, 2.2, 8.0), 0.3, 0.34, (0, 0, 1), "ws_wood_x", 0.06)
        k.tube(curve([(x, 0.0, 8.3), (x, 0.0, 9.0), (x, 0.0, 9.9)], 3), 0.16, "ws_wood", 4, square=True)
    # roof: a curve that flares at the eaves and sags along the ridge
    HALF, RUN = 3.42, 3.25
    sag = lambda x: -0.26 * (1 - (x / HALF) ** 2)
    slope = lambda u: 7.62 + 2.95 * max(u, 0) ** 1.28                     # u 0 at the eaves, 1 at the ridge
    P = lambda x, side, u, up=0.0: Vector((x, side * RUN * (1 - u), slope(u) + sag(x) * (0.35 + 0.65 * u) + up))
    rows, cols = 7, 8
    for side in (-1, 1):
        us = [i / 6 for i in range(7)]
        xs = [-HALF + 0.1 + (2 * HALF - 0.24) * i / 4 for i in range(5)]
        for up, flipped in ((-0.05, False), (0.08, True)):         # the boards under the shingles
            k.loft([[P(x, side, u, up) for x in xs] for u in us], "ws_wood_x", caps=False, closed=False)
        for r in range(rows):
            u1 = 1 - r / rows
            u0 = max(u1 - 1.32 / rows, -0.012)
            x = -HALF
            shift = 0.5 if r % 2 else 0.0
            edges = sorted({-HALF, HALF} | {-HALF + 2 * HALF * (c + shift + rng.uniform(-0.1, 0.1)) / cols for c in range(1, cols) if (c + shift) < cols - 0.2})
            for xa, xb in zip(edges, edges[1:]):
                w, d = xb - xa, rng.uniform(-0.015, 0.02)
                L = lambda f, u, up: P(xa + 0.02 + (w - 0.04) * f, side, u, up)
                top = [L(0, u1, 0.1), L(1, u1, 0.1), L(1, u0 + 0.045 + d, 0.23), L(0.8, u0 + 0.008 + d, 0.235), L(0.5, u0 + d - 0.003, 0.24), L(0.2, u0 + 0.008 + d, 0.235), L(0, u0 + 0.045 + d, 0.23)]
                key = k.mi(rng.choice(("ws_shA", "ws_shA", "ws_shB", "ws_shC")))
                v = [k.bm.verts.new(p) for p in top]
                k.bm.faces.new(v if side > 0 else v[::-1]).material_index = key
                low = [k.bm.verts.new(p - Vector((0, 0, 0.13))) for p in top]
                for i in range(1, 7):
                    j = (i + 1) % 7
                    k.bm.faces.new((v[i], v[j], low[j], low[i])).material_index = key
        for q in (-1, 1):                                          # barge boards
            line = [P(q * (HALF - 0.03), side, u, 0.02) for u in us]
            k.loft([[p + Vector((q * dx, 0, dz)) for dx, dz in ((-0.07, -0.2), (0.07, -0.2), (0.07, 0.16), (-0.07, 0.16))] for p in line], "ws_trim")
    ridge = [Vector((x, 0, slope(1) + sag(x) + 0.12)) for x in [-HALF - 0.04 + (2 * HALF + 0.08) * i / 8 for i in range(9)]]
    k.tube(ridge, 0.15, "ws_shC", 10)
    for q in (-1, 1):
        ball(k, (q * (HALF - 0.05), 0, slope(1) + 0.12), 0.21, "brass_l", 14, 9)
        x = q * 2.95                                               # the gable, with a heart
        us = [0.2 + 0.72 * i / 4 for i in range(5)]
        prof = [(-RUN * (1 - u), slope(u) - 0.03) for u in us] + [(RUN * (1 - u), slope(u) - 0.03) for u in us[::-1]]
        k.prism(prof, x - 0.07, x + 0.07, "ws_gable", "X")
        heart = [(16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) for t in [TAU * i / 22 for i in range(22)]]
        k.prism([(a * 0.021, 9.12 + b * 0.021) for a, b in heart], x + q * 0.06, x + q * 0.12, "gem_red", "X")
        k.beam((x, -2.12, 8.3), (x, 2.12, 8.3), 0.2, 0.24, (0, 0, 1), "ws_trim", 0.05)
    # windlass and crank
    c = s("WellCrank")
    zc = 5.75
    c.lathe([(0.17, -2.4), (0.17, 2.4)], 14, "ws_wood_x", M=T((0, 0, zc)) @ R(math.pi / 2, 4, "Y"))
    c.lathe([(0.3, -1.25), (0.33, -1.2), (0.33, 1.2), (0.3, 1.25)], 16, "ws_wood_l", M=T((0, 0, zc)) @ R(math.pi / 2, 4, "Y"))
    turns = [(0.41 if i % 2 else 0.355, -0.585 + 0.065 * i) for i in range(19)]                       # rope wound round it
    c.lathe([(0.32, -0.6)] + turns + [(0.32, 0.6)], 14, "rope", M=T((0, 0, zc)) @ R(math.pi / 2, 4, "Y"), caps=False)
    for q in (-1, 1):
        c.lathe([(0.2, q * 2.86), (0.2, q * 2.95), (0.0, q * 2.98)], 12, "ws_steel", M=T((0, 0, zc)) @ R(math.pi / 2, 4, "Y"), caps=False)
    c.tube(curve([(2.3, 0, zc), (3.02, 0, zc), (3.1, 0, zc - 0.2), (3.08, 0, zc - 0.8), (3.14, 0, zc - 0.92), (3.26, 0, zc - 0.94)], 14), 0.065, "ws_steel", 8)
    c.tube([(3.22, 0, zc - 0.94), (3.32, 0, zc - 0.94), (3.47, 0, zc - 0.94)], [0.09, 0.11, 0.09], "gem_red", 10)
    k.tube([(0, 0, zc - 0.35), (0, 0, 3.75)], 0.05, "rope", 8)      # the rope: this end stays, the bucket's end slides over it
    # bucket
    b = s("WellBucket")
    b.tube([(0, 0, 3.98), (0, 0, 5.52)], 0.056, "rope", 8)
    ball(b, (0, 0, 3.98), 0.11, "rope", 8, 6)
    b.tube(curve([(-0.5, 0, 3.32), (-0.44, 0, 3.66), (-0.2, 0, 3.88), (0, 0, 3.94), (0.2, 0, 3.88), (0.44, 0, 3.66), (0.5, 0, 3.32)], 11), 0.035, "ws_steel", 8)
    stave = lambda a: 1 - 0.04 * (abs(math.sin(6 * a)) < 0.2)
    b.loft([ring(r, z, 36, stave) for r, z in ((0.37, 2.72), (0.49, 3.43), (0.43, 3.43), (0.41, 3.3))], "ws_bucket")
    for z, r in ((2.88, 0.405), (3.26, 0.468)):
        b.lathe([(r, z - 0.045), (r + 0.03, z - 0.04), (r + 0.036, z + 0.04), (r, z + 0.045)], 24, "ws_steel", caps=False)
    for q in (-1, 1):
        ball(b, (q * 0.5, 0, 3.32), 0.06, "ws_steel", 8, 5)
    coin = s("WellCoin")
    coin.lathe([(0.0, -0.028), (0.19, -0.028), (0.21, -0.012), (0.21, 0.012), (0.19, 0.028), (0.16, 0.028), (0.155, 0.014), (0.0, 0.014)], 20, "gold_b", at=WISH, caps=False)
    k.lathe([(0.0, -0.028), (0.19, -0.028), (0.21, -0.012), (0.21, 0.012), (0.19, 0.028), (0.16, 0.028), (0.155, 0.014), (0.0, 0.014)], 20, "gold_b", at=(0.9, -2.55, 2.655), caps=False)      # one that somebody left on the edge
    # what grows on it
    for q, bend in ((-1, 0.5), (1, -0.35)):
        if q < 0:
            line = curve([(q * 3.15, -0.5, 0.1), (q * 2.95, -0.62, 1.2), (q * 3.02, -0.45, 2.3), (q * 2.72, -0.36, 2.7), (q * 2.86, -0.28, 3.6), (q * 2.86, 0.24, 4.3), (q * 2.6, 0.3, 4.9), (q * 2.3, 0.2, 5.3), (q * 2.32, -0.28, 6.2), (q * 2.8, -0.28, 6.9), (q * 2.86, 0.0, 7.4)], 34)
            vine(k, rng, line, 46, 0.42, lambda p: (p.x + 2.2, p.y * 1.5 - 0.1, 0.15) if p.z > 2.7 else (p.x, p.y, 0.2), 0.045)
            for i in (5, 9, 14, 18, 23, 28, 32):
                bloom(k, line[i] + Vector((-0.16, -0.12, 0.08)), (-1, -0.8, 0.3), 0.17, "rose_p" if i % 2 else "rose_w", "lily_heart", 6)
    for a, r in ((-1.25, 3.1), (-1.5, 3.18), (-2.0, 3.12), (-0.5, 3.15), (0.5, 3.1), (1.7, 3.12), (2.5, 3.1)):
        moss(k, rng, r * math.cos(a), r * math.sin(a), 0.12, rng.uniform(0.18, 0.28))
    for a, r, h, key in ((-1.2, 3.18, 0.5, "daisy"), (-1.36, 3.05, 0.62, "ws_iris"), (-1.52, 3.2, 0.42, "daisy"), (-1.9, 3.1, 0.55, "tulip_y"), (-2.08, 3.2, 0.4, "daisy"), (-0.45, 3.15, 0.5, "tulip_y"), (-0.6, 3.22, 0.4, "daisy"), (0.55, 3.15, 0.5, "ws_iris"), (1.75, 3.15, 0.5, "daisy")):
        flower(k, rng, r * math.cos(a), r * math.sin(a), 0.12, h, key, 0.16)
    tufts(k, rng, [(3.1 * math.cos(a), 3.1 * math.sin(a)) for a in (-2.7, -1.72, -0.85, -0.15, 0.9, 1.4, 2.1, 2.9)], 0.1, 0.5, 6)


# ---------------------------------------------------------------------------
# Rain chain
# ---------------------------------------------------------------------------

def rain_cup(k, z, r, key, lip):
    """A copper tulip on the chain, hanging at (0, -0.35)."""
    n = 20
    petal = lambda d: (lambda a: 1 + d * abs(math.cos(2.5 * a)) ** 0.8)
    prof = ((0.04, -0.36, 0), (0.16, -0.29, 0.05), (0.24, -0.12, 0.08), (0.27, 0.0, 0.14), (0.33, 0.08, 0.26))
    k.loft([ring(r / 0.36 * q, z + h * r / 0.36, n, petal(d), (0, -0.35)) for q, h, d in prof], key, caps=False)
    k.loft([ring(r / 0.36 * q, z + h * r / 0.36, n, petal(d), (0, -0.35)) for q, h, d in ((0.33, 0.08, 0.26), (0.24, 0.0, 0.14), (0.0001, -0.2, 0))], lip, caps=False)


def link(k, z, turn, r=0.085):
    a = (math.cos(turn), math.sin(turn))
    k.tube([(a[0] * r * 0.62 * math.cos(t), -0.35 + a[1] * r * 0.62 * math.cos(t), z + r * 1.25 * math.sin(t)) for t in [TAU * i / 8 for i in range(8)]], 0.02, "ws_copper_d", 4, closed=True)


def deco_rain_chain(s, rng):
    """Copper tulips on a chain, from a little gutter down into a beaten copper bowl."""
    k = s("Body")
    cx, cy = 0.0, -0.35
    k.lathe([(1.49, 0.0), (1.49, 0.05), (1.36, 0.12), (0.0, 0.13)], 36, "turf", caps=False)
    for i in range(13):                                            # a ring of river stones
        a = TAU * i / 13
        r = 0.98
        ball(k, (r * math.cos(a), cy * 0.9 + r * 0.95 * math.sin(a), 0.2), rng.uniform(0.17, 0.225), rng.choice(("ws_fieldA", "ws_fieldB", "ws_fieldC", "ws_fieldD")), 9, 5, 0.72, wob=lambda d, a=a: 1 + 0.07 * math.sin(4 * d.x + a))
    beaten = lambda d: (lambda a: 1 + d * math.sin(15 * a))
    n = 45
    k.loft([ring(r, z, n, beaten(d), (cx, cy)) for r, z, d in ((0.42, 0.2, 0), (0.52, 0.24, 0), (0.82, 0.5, 0.006), (0.98, 0.78, 0.01), (1.03, 0.98, 0.012), (1.09, 1.05, 0.012), (1.1, 1.1, 0.012), (1.04, 1.12, 0.008), (0.96, 1.02, 0), (0.9, 0.85, 0))], "ws_copper", caps=False)
    k.lathe([(0.92, 0.88), (0.6, 0.7), (0.0, 0.66)], 27, "ws_verdi", at=(cx, cy, 0), caps=False)
    k.lathe([(0.975, 0.74), (1.005, 0.77), (1.01, 0.83), (1.0, 0.86)], 36, "ws_verdi", at=(cx, cy, 0), caps=False)
    waterline(s, "WaterRain", 0.95, 0.98, (cx, cy))
    for i in range(6):
        a = i * 2.4
        D.pebble(k, rng, cx + 0.45 * math.cos(a) * (0.4 + i * 0.1), cy + 0.45 * math.sin(a) * (0.4 + i * 0.1), 0.68, 0.14, rng.choice(("peb_a", "peb_b")))
    # post, arm and gutter
    py = 1.1
    k.box((0.62, 0.62, 0.42), (0, py, 0.3), "ws_lime", 0.07, 2)
    k.box((0.36, 0.36, 7.9), (0, py, 4.4), "ws_wood", 0.055, 2)
    for z in (0.62, 5.9):
        k.box((0.44, 0.44, 0.14), (0, py, z), "ws_copper_d", 0.03)
    k.beam((0, py + 0.32, 8.16), (0, -0.9, 8.16), 0.28, 0.3, (0, 0, 1), "ws_wood_x", 0.05)
    k.lathe([(0.0, 8.34), (0.24, 8.34), (0.26, 8.4), (0.2, 8.47), (0.1, 8.54), (0.13, 8.62), (0.1, 8.72), (0.0, 8.8)], 18, "ws_copper", at=(0, py, 0), caps=False)
    arm = curve([(0, py - 0.17, 6.5), (0, py - 0.42, 6.95), (0, py - 0.7, 7.55), (0, py - 1.05, 7.98)], 9)
    k.tube(arm, 0.055, "ws_steel", 8)
    k.tube(scroll((0, py - 0.42, 7.5), 0.24, 1.25, -0.5, 1, 16, ((0, -1, 0), (0, 0, 1))), 0.036, "ws_steel", 7)
    trough = []                                                    # a half-round gutter under the arm's end, across
    for x in (-0.62, 0.62):
        trough.append([(x, cy + 0.24 * math.cos(t), 8.56 + 0.24 * math.sin(t)) for t in [math.pi + math.pi * i / 10 for i in range(11)]] + [(x, cy + 0.2 * math.cos(t), 8.56 + 0.2 * math.sin(t)) for t in [TAU - math.pi * i / 10 for i in range(11)]])
    k.loft(trough, "ws_copper")
    for q in (-1, 1):
        k.lathe([(0.0, 0.0), (0.25, 0.0), (0.25, 0.04), (0.0, 0.04)], 20, "ws_copper_d", M=T((q * 0.6 - 0.02, cy, 8.56)) @ R(math.pi / 2, 4, "Y"), caps=False)
    k.lathe([(0.075, 7.86), (0.1, 7.9), (0.15, 8.02), (0.16, 8.3)], 16, "ws_copper", at=(0, cy, 0), caps=False)
    # the chain, in two halves that swing
    links = lambda q, a, b: [link(q, a + (b - a) * (i + 0.5) / 3, (i % 2) * math.pi / 2, (a - b) / 5.2) for i in range(3)]
    up, low = s("RainChain"), s("RainChainLow")
    zs = [7.34 - 0.8 * i for i in range(8)]
    for i, z in enumerate(zs):
        q = up if i < 4 else low
        rain_cup(q, z, 0.35, ("ws_copper", "ws_copper", "ws_verdi", "ws_copper")[i % 4], "ws_copper_l" if i % 4 != 2 else "ws_copper")
        links(q, z + (0.52 if i == 0 else 0.45), z + 0.02)
    links(low, zs[-1] - 0.33, 1.02)
    # iris, grass and a snail
    for x, y, h, key in ((-1.0, 0.72, 1.5, "ws_iris"), (-0.78, 0.95, 1.85, "ws_iris"), (-1.12, 0.42, 1.1, "rose_w"), (1.02, 0.78, 1.25, "ws_iris")):
        for i in range(4):
            a = TAU * i / 4 + x
            leaf(k, Vector((x, y, 0.08)), Vector((0, 0, 1)), Vector((math.cos(a), math.sin(a), 0)), h * 0.82, 0.13, rng.choice(("lf_a", "lf_b", "lf_c")), 3.2, 0.1)
        k.tube([(x, y, 0.08), (x + 0.02, y, h)], 0.022, "stem", 5, caps=False)
        bloom(k, (x + 0.02, y, h), (-0.2, -0.7, 0.8), 0.24, key, "lily_heart", 6, 0.5)
        bloom(k, (x + 0.02, y, h + 0.05), (-0.1, -0.5, 1), 0.13, key, None, 3, 1.3)
    tufts(k, rng, [(1.2, 0.5), (0.55, 1.2), (-0.45, 1.28), (1.3, -0.25), (-1.3, -0.1)], 0.08, 0.42, 6)
    sx, sy, sz = 0.72, -1.0, 0.33
    k.tube(curve([(sx + 0.24, sy + 0.03, sz - 0.02), (sx + 0.05, sy, sz + 0.02), (sx - 0.17, sy - 0.03, sz + 0.03), (sx - 0.24, sy - 0.03, sz + 0.13)], 8), [0.015, 0.045, 0.06, 0.065, 0.062, 0.058, 0.055, 0.05], "tess_cream", 8)
    for q in (-1, 1):
        k.tube([(sx - 0.25, sy - 0.03 + q * 0.025, sz + 0.15), (sx - 0.3, sy - 0.03 + q * 0.05, sz + 0.27)], 0.011, "tess_cream", 5)
        ball(k, (sx - 0.3, sy - 0.03 + q * 0.05, sz + 0.28), 0.022, "ws_eye", 6, 4)
    k.tube(scroll((sx + 0.02, sy - 0.0, sz + 0.16), 0.13, 1.6, -0.6, 1, 13), [0.09 - 0.0043 * i for i in range(13)], "rose_p", 8)


# ---------------------------------------------------------------------------
# The crate
# ---------------------------------------------------------------------------

def sign(plate, disc, below):
    """A koi leaping over the waves."""
    plate(disc, 0.045, "sign_sky", 0.045)
    plate(circle(-0.46, 0.5, 0.2, 18), 0.058, "sign_sun")
    def wave(z, key, at, high, beats, shift, inner=0.965):         # from one side of the disc to the other
        f = lambda x: at + high * math.sin(beats * x + shift)
        xs = [x for x in [-inner + 2 * inner * i / 28 for i in range(29)] if f(x) > -math.sqrt(max(inner ** 2 - x * x, 0)) + 0.01]
        low = [(x, -math.sqrt(max(inner ** 2 - x * x, 0))) for x in xs]
        plate(D.tidy(low + [(x, f(x)) for x in xs[::-1]], 1e-3), z, key)
    wave(0.065, "ws_foam", -0.17, 0.06, 7.5, 1)
    wave(0.075, "ws_seaB", -0.23, 0.06, 7.5, 1)
    mid = [(0.36 * math.cos(t) - 0.0, -0.2 + 0.56 * math.sin(t)) for t in [math.radians(20 + 118 * i / 14) for i in range(15)]]      # its back, bent over the waves
    fat = [0.02 + 0.15 * math.sin(math.pi * min((i + 0.7) / 14.7, 1) ** 0.75) for i in range(15)]
    P = [Vector((x, y)) for x, y in mid]
    def side(q, f=1.0, a=0, b=15):
        out = []
        for i in range(a, b):
            d = (P[min(i + 1, 14)] - P[max(i - 1, 0)]).normalized()
            out.append((P[i].x - q * d.y * fat[i] * f, P[i].y + q * d.x * fat[i] * f))
        return out
    head, tail = P[14], P[0]
    plate([(tail.x - 0.05, tail.y + 0.06), (tail.x + 0.02, tail.y - 0.02), (tail.x - 0.02, tail.y - 0.3), (tail.x + 0.13, tail.y - 0.14), (tail.x + 0.3, tail.y - 0.2), (tail.x + 0.1, tail.y + 0.06)][::-1], 0.098, "ws_koi")
    plate([(-0.02, 0.48), (0.05, 0.66), (0.24, 0.6), (0.3, 0.38)][::-1], 0.092, "ws_koi")
    for a0, a1, z in ((0, 4, 0.11), (3, 7, 0.114), (6, 9, 0.11), (8, 12, 0.114), (11, 15, 0.11)):        # white with orange patches
        plate(side(1, 1, a0, a1) + side(-1, 1, a0, a1)[::-1], z, "ws_koi" if z > 0.112 else "ws_white", 0.05)
    e = P[13]
    plate(circle(e.x - 0.02, e.y + 0.045, 0.034, 10), 0.13, "bead")
    plate([(0.02, 0.24), (0.1, 0.12), (-0.02, 0.02), (-0.08, 0.16)][::-1], 0.126, "ws_koi")
    wave(0.118, "ws_foam", -0.4, 0.055, 8.5, -0.6)
    wave(0.128, "ws_seaA", -0.455, 0.055, 8.5, -0.6)
    wave(0.138, "ws_seaB", -0.7, 0.045, 9.5, 1.4)
    for x, y, r in ((-0.6, 0.12, 0.05), (-0.72, -0.02, 0.035), (0.62, 0.3, 0.05), (0.72, 0.1, 0.035), (0.5, 0.52, 0.035)):
        plate(circle(x, y, r, 10), 0.062, "ws_foam")


def lid_top(lid, z, rng):
    """A tiny pond with lily pads, a koi and pebbles round it."""
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), z + 0.27, "ws_pool")
    for i in range(28):
        t = i / 28 * 4
        q, f = int(t), (t % 1) * 2 - 1
        x, y = ((f, -1), (1, f), (-f, 1), (-1, -f))[q]
        ball(lid, (x * 1.51 + rng.uniform(-0.03, 0.03), y * 1.5 + rng.uniform(-0.03, 0.03), z + 0.38), rng.uniform(0.15, 0.19), rng.choice(("ws_fieldA", "ws_fieldB", "ws_fieldC", "ws_fieldD", "peb_b")), 9, 6, 0.7)
    for x, y, r, a in ((-0.68, 0.55, 0.42, 0.3), (0.62, 0.72, 0.34, 2.2), (-0.15, -0.85, 0.3, 4.0), (0.95, -0.35, 0.26, 1.2)):
        pad(lid, x, y, z + 0.455, r, a)
    for x, y, r, key in ((-0.68, 0.55, 0.25, "lily"), (0.95, -0.35, 0.17, "ws_foam")):
        for ring_, n, cup in ((1.0, 9, 0.35), (0.72, 7, 0.75), (0.42, 5, 1.5)):
            bloom(lid, (x, y, z + 0.475 + 0.02 * (1 - ring_)), (0, 0, 1), r * ring_, key, "lily_heart" if ring_ < 0.5 else None, n, cup, ring_)
    fish(lid, T((0.12, -0.12, z + 0.41)) @ R(0.7, 4, "Z") @ Matrix.Scale(1.15, 4))
    for x, y in ((-1.3, 1.28), (1.32, 1.2), (1.3, -1.32)):
        blades(lid, rng, x, y, z + 0.4, "turf_l", 7, 0.24, z + 0.685)


def pad(k, x, y, z, r, turn):
    """A lily pad with a notch and a turned-up edge."""
    n, gap = 22, 0.26
    a = [turn + gap + (TAU - 2 * gap) * q / n for q in range(n + 1)]
    c = k.bm.verts.new((x, y, z))
    rows = [[k.bm.verts.new((x + r * f * math.cos(t), y + r * f * math.sin(t), z + h)) for t in a] for f, h in ((0.8, 0.0), (1.0, 0.03))]
    under = [k.bm.verts.new((x + r * 0.92 * math.cos(t), y + r * 0.92 * math.sin(t), z - 0.02)) for t in a]
    for i in range(n):
        for f, key in (((c, rows[0][i], rows[0][i + 1]), "pad"), ((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]), "pad"), ((rows[1][i], under[i], under[i + 1], rows[1][i + 1]), "pad_rim")):
            k.bm.faces.new(f).material_index = k.mi(key)


def fish(k, M):
    """A little koi seen from above, looking along +x."""
    def build(q):
        rows = [(0.42, 0.02), (0.36, 0.085), (0.22, 0.125), (0.02, 0.12), (-0.18, 0.085), (-0.34, 0.04)]
        rings = [[(x, 0.12 * math.sin(x * 3) + w * math.cos(TAU * i / 10), 0.55 * w * math.sin(TAU * i / 10)) for i in range(10)] for x, w in rows]
        for i in range(5):
            q.loft(rings[i:i + 2], "ws_white" if i in (1, 3) else "ws_koi", caps=False)
        for p in (-1, 1):
            fin(q, [(-0.3, -0.1, 0), (-0.5, -0.1 + p * 0.15, 0), (-0.62, -0.12 + p * 0.17, 0), (-0.48, -0.13, 0)], "ws_koi", 0.02)
            fin(q, [(0.2, 0.07 + p * 0.1, 0), (0.08, 0.05 + p * 0.27, -0.01), (0.02, 0.03 + p * 0.24, -0.01), (0.08, 0.03 + p * 0.1, 0)], "ws_white", 0.02)
            ball(q, (0.33, 0.1 + p * 0.065, 0.04), 0.02, "bead", 6, 4)
    D.moved(k, M, build)


def crate_water(s, rng):
    D.crate(s, rng, sign, lid_top)
    sheet(s("WaterCrateLid"), rect(-1.63, -1.63, 1.63, 1.63), 3.31 + 0.44, "WaterCrateLid")


MODELS = {f.__name__: f for f in (deco_birdbath, deco_hand_pump, deco_wishing_well, deco_rain_chain, crate_water)}
SIZES = dict(deco_birdbath=(3, 3, 4), deco_hand_pump=(3, 4, 5), deco_wishing_well=(7, 7, 11), deco_rain_chain=(3, 3, 9), crate_water=(4.1, 4.1, 4))
WEIGHT = dict(deco_birdbath=1.7, deco_hand_pump=1.5, deco_rain_chain=1.3, crate_water=1.3, WellBucket=1.3, PumpDuck=1.5)
LOOSE = []


def previews(pack):
    D.scene((1800, 900))
    yaw = math.radians(-18)
    pack.load({"deco_birdbath": (-9.2, -1.5, math.radians(12)), "deco_hand_pump": (-4.4, -2.0, math.radians(14)), "deco_wishing_well": (1.6, 1.5, yaw), "deco_rain_chain": (7.0, -0.8, yaw), "crate_water": (11.4, -1.6, yaw)})
    D.shot("water_crate_small", (1, -30, 12.5), (1.0, 0, 4.5), 37)
