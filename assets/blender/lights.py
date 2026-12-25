"""Diana's Lights Crate: the lanterns, lamps and fires that come out of it, as one pack to import.

    python assets/blender/lights.py                         # bake, export, check, previews
    python assets/blender/lights.py --draft [--only a,b]    # small quick bakes into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_Lights.glb and assets/textures/lights.png. How packs work is in decor_pack.py; the storm cage,
crystal lamp, aurora beacon and the crate are in lights_rare.py. Clips: assets/animation/decor_lights.py; lights and
sparks: src/shared/Models/DecorFx/Lights.luau.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import TAU, blades, butterfly, pebble, slab, sol

T = Matrix.Translation
WARM, FLAME, HEART = (255, 214, 130), (255, 138, 44), (255, 222, 120)
PLAIN = {
    "GlassPost": (255, 232, 190), "GlowPost": WARM,
    "FlameTorchA": FLAME, "FlameTorchB": (255, 112, 40), "GlowTorch": HEART,
    "GlowBulbs": WARM, "GlassLamp": (255, 236, 200), "GlowLamp": WARM,
    "FlameFireA": FLAME, "FlameFireB": (255, 112, 40), "GlowFire": HEART, "GlowEmbers": (255, 104, 40),
    "GlowPaperA": (236, 84, 66), "GlowPaperB": (255, 224, 170), "GlowPaperC": (250, 160, 74), "GlowPaperD": (166, 108, 214),
}
# Where the moving parts turn (Blender's x, y, z).
LINE, FLAGS = 9.24, 8.82                                           # heights of the bulbs' wire and the flags' cord at the posts
JOINTS = {
    "PostLantern": (0, -0.83, 6.24), "PostMoth": (0, -0.83, 4.98),
    "FlameTorchA": (0, 0, 4.1), "FlameTorchB": (0, 0, 4.1), "GlowTorch": (0, 0, 4.1),
    "StringBulbs": (0, 0, LINE), "StringFlags": (0, 0, FLAGS),
    "LampBasketL": (-1.02, 0, 8.66), "LampBasketR": (1.02, 0, 8.66), "LampMothA": (0, 0, 10.9), "LampMothB": (0, 0, 10.4),
    "FireKettle": (0, 0, 2.7), "FlameFireA": (0, 0, 0.3), "FlameFireB": (0, 0, 0.3), "GlowFire": (0, 0, 0.3),
    "PaperA": (0, 0, 8.5), "PaperB": (0, 0, 8.5), "PaperC": (0, 0, 8.5), "PaperD": (0, 0, 8.5),
}
MOTHS = {"PostMoth": (0.77, -0.83, 4.98), "LampMothA": (1.18, 0, 10.9), "LampMothB": (-1.18, 0, 10.4)}
for _n, _at in MOTHS.items():
    JOINTS[_n + "L"] = JOINTS[_n + "R"] = _at


def RX(a):
    return Matrix.Rotation(a, 4, "X")


def RY(a):
    return Matrix.Rotation(a, 4, "Y")


def RZ(a):
    return Matrix.Rotation(a, 4, "Z")


def v_planks(c0, c1, gap, w=7.0, mode="v", grain=1.1):
    return ("planks", dict(c0=c0, c1=c1, w=w, mode=mode, gap=gap, grain=grain))


D.B.PAINTS.update({
    "wood_v": v_planks((134, 94, 62), (172, 126, 84), (90, 62, 44)),
    "bamboo": sol((206, 178, 104), (236, 212, 142), 0.9), "bamboo_d": sol((150, 116, 64), (182, 146, 86), 0.9),
    "tie": v_planks((196, 164, 112), (226, 200, 150), (150, 120, 80), 0.07, "h", 0.4), "cord": sol((66, 58, 66), (96, 86, 92), 1.0),
    "char": sol((52, 42, 46), (84, 68, 68), 1.0), "ash": sol((92, 80, 80), (134, 118, 112), 1.4), "burnt": sol((56, 44, 44), (90, 70, 64), 1.4),
    "wax": sol((240, 228, 200), (255, 248, 230), 0.8),
    "ivy": sol((70, 132, 62), (112, 176, 80), 1.4), "ivy_l": sol((112, 174, 74), (160, 210, 98), 1.4),
    "pet_w": sol((250, 240, 232), (255, 252, 248), 1.4), "pet_p": sol((238, 126, 160), (252, 172, 194), 1.4), "pet_y": sol((250, 200, 72), (255, 226, 124), 1.4),
    "pet_v": sol((150, 116, 210), (188, 158, 236), 1.4),
    "paint_g": v_planks((74, 124, 96), (102, 156, 122), (50, 90, 70), grain=0.7), "barrel": v_planks((156, 108, 68), (194, 146, 98), (98, 66, 46), 0.24, grain=1.0),
    "flag_r": sol((222, 92, 80), (240, 126, 106)), "flag_y": sol((248, 204, 92), (255, 226, 140)), "flag_b": sol((96, 160, 204), (138, 192, 226)), "flag_c": sol((244, 232, 206), (255, 248, 232)),
    "mallow": sol((248, 236, 222), (255, 250, 244)), "mallow_t": sol((206, 152, 96), (234, 192, 138), 1.6),
    "arch_red": v_planks((176, 66, 52), (208, 94, 72), (120, 44, 40), grain=0.8), "arch_red_h": v_planks((176, 66, 52), (208, 94, 72), (120, 44, 40), mode="h", grain=0.8),
    "arch_dark": v_planks((74, 54, 62), (106, 80, 84), (54, 40, 48), mode="h", grain=0.8), "tassel": sol((206, 64, 60), (232, 98, 82), 1.2), "rib": sol((92, 62, 50), (124, 88, 66)),
    "moth": sol((226, 204, 172), (252, 238, 212), 1.4), "moth_l": sol((250, 226, 170), (255, 242, 206), 1.4),
})
for _k in ("ash", "char"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.6, edge_amt=0.0, top=0.0)
for _k in ("ivy", "ivy_l", "pet_w", "pet_p", "pet_y", "pet_v", "moth", "moth_l", "flag_r", "flag_y", "flag_b", "flag_c"):
    D.B.FINISH[_k] = dict(ao_dist=0.35, ao_amt=0.35, edge_amt=0.0, top=0.05)
STONES = ("cob_a", "cob_b", "slab_b")


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def pol(r, a, z=0.0):
    return (r * math.cos(a), r * math.sin(a), z)


def curve(pts, n=5):
    """A smooth line through the points, n steps between two of them."""
    return D.curve(pts, (len(pts) - 1) * n + 1)


def ball(k, at, r, key, fine=2):
    D.ball(k, at, r, key, (0, 6, 9)[fine], (0, 4, 6)[fine])


def moth(s, name, turn):
    """A soft little moth on its way round a lamp; turn: which way it looks."""
    butterfly(s, name, T(MOTHS[name]) @ RZ(turn) @ Matrix.Scale(0.42 if name == "PostMoth" else 0.5, 4), "moth", "moth_l")


def taper(r0, r1, n):
    return [r0 + (r1 - r0) * i / (n - 1) for i in range(n)]


def leaf(k, at, out, length, width, key, up=(0, 0, 1), fold=0.12):
    """A closed little leaf growing from `at` towards `out`: round at its foot, folded along the middle, pointed."""
    at, d, u = Vector(at), Vector(out).normalized(), Vector(up)
    side = d.cross(u)
    side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
    n = side.cross(d)
    rim = [at] + [at + d * length * t + side * width * w for t, w in ((0.26, 0.46), (0.62, 0.36), (1.0, 0.0), (0.62, -0.36), (0.26, -0.46))]
    v = [k.bm.verts.new(p) for p in rim]
    m = at + d * length * 0.42
    top, low = k.bm.verts.new(m - n * length * fold), k.bm.verts.new(m - n * (length * fold + 0.015))
    for i in range(6):
        a, b = v[i], v[(i + 1) % 6]
        k.bm.faces.new((a, b, top)).material_index = k.mi(key)
        k.bm.faces.new((b, a, low)).material_index = k.mi(key)


def flower(k, at, r, key, up=(0, 0, 1), turn=0.0):
    D.bloom(k, at, up, r, key, "lily_heart", 5, 0.3, turn)


def tongue(k, at, r, h, key, lean=(0.0, 0.0), sides=8, curl=0.0):
    """A flame: a drop drawn up to a point, leaning, with a curl."""
    at = Vector(at)
    rings = []
    prof = ((0.0, 0.5), (0.1, 0.86), (0.24, 1.0), (0.42, 0.86), (0.6, 0.6), (0.78, 0.32), (0.92, 0.12), (1.0, 0.02))
    for z, w in prof:
        off = Vector((lean[0] * z * z + curl * math.sin(z * 5.0) * z, lean[1] * z * z + curl * math.cos(z * 4.0 + 1) * z, z * h))
        rings.append([at + off + Vector((r * w * math.cos(TAU * i / sides + z * 1.2), r * w * math.sin(TAU * i / sides + z * 1.2), 0)) for i in range(sides)])
    k.loft(rings, key)


def ring(k, c, r, t, key, n=24, M=None, sides=6):
    pts = [Vector(pol(r, TAU * i / n)) for i in range(n)]
    X = T(c) @ (M or Matrix.Identity(4))
    k.tube([X @ p for p in pts], t, key, sides=sides, closed=True)


def boulder(k, rng, at, size, key, turn=0.0, moss=0.0, sides=11):
    """A rounded stone lying on its flat side; size: half its length, depth and height."""
    f = [rng.uniform(0, TAU) for _ in range(4)]
    lump = lambda d: 1 + 0.07 * math.sin(3 * d.x + f[0]) + 0.07 * math.sin(3.4 * d.y + f[1]) + 0.05 * math.sin(4 * d.z + f[2] + 2 * d.x)
    vs = D.ball(k, (0, 0, 0), 1.0, key, sides, 7 if sides > 8 else 5, 1.0, wob=lump)
    M = T(at) @ RZ(turn) @ Matrix.Diagonal((*size, 1))
    faces = {q for v in vs for q in v.link_faces}
    for v in vs:                                                   # squarer than an egg, with a flat bottom
        c = Vector([math.copysign(abs(q) ** 0.72, q) for q in v.co])
        c.z = max(c.z, -0.62)
        v.co = M @ c
    if moss:
        for q in faces:
            q.normal_update()
            if q.calc_center_median().z > at[2] + size[2] * moss:
                q.material_index = k.mi("moss")


def stones(k, rng, r, n, size, h, keys, at=(0, 0), z=0.0, wide=0.96, moss=0.0, sides=11):
    """A ring of rounded stones, each up to h high."""
    for i in range(n):
        a = TAU * (i + rng.uniform(-0.1, 0.1)) / n
        q = h * rng.uniform(0.86, 1.0) / 1.68
        boulder(k, rng, (at[0] + r * math.cos(a), at[1] + r * math.sin(a), z + 0.62 * q), (math.pi * r / n * wide * rng.uniform(0.92, 1.04), size / 2 * rng.uniform(0.88, 1.02), q),
                rng.choice(keys), a + math.pi / 2, moss if rng.random() < 0.4 else 0.0, sides)


def tufts(k, rng, r0, r1, n, z=0.0, h=0.32, at=(0, 0), top=9.0):
    for i in range(n):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / n
        r = rng.uniform(r0, r1)
        blades(k, rng, at[0] + r * math.cos(a), at[1] + r * math.sin(a), z, rng.choice(("turf_l", "turf", "moss")), 6, h, top)


def lantern(k, glass, glow, c, s, frame="crate_iron", trim="brass_l", sides=6):
    """A caged lantern hanging from its ring. c is the middle of the glass; it reaches 0.95 s up and 0.62 s down."""
    x, y, z = c
    L = lambda prof, key, **kw: k.lathe([(r * s, q * s) for r, q in prof], sides, key, at=c, **kw)
    L([(0.0, -0.56), (0.16, -0.54), (0.44, -0.46), (0.47, -0.4), (0.47, -0.34), (0.36, -0.32)], frame)
    L([(0.36, 0.34), (0.5, 0.36), (0.52, 0.42), (0.4, 0.52), (0.2, 0.68), (0.13, 0.72), (0.13, 0.78), (0.0, 0.8)], frame)
    k.lathe([(0.09 * s, -0.62 * s), (0.09 * s, -0.55 * s)], 8, trim, at=c)
    k.lathe([(0.17 * s, 0.7 * s), (0.17 * s, 0.75 * s)], 8, trim, at=c)
    for i in range(sides):
        a = TAU * i / sides
        p = pol(0.41 * s, a)
        k.tube([(x + p[0], y + p[1], z - 0.36 * s), (x + p[0], y + p[1], z + 0.38 * s)], 0.035 * s, frame, sides=5)
    ring(k, (x, y, z), 0.42 * s, 0.022 * s, trim, sides, None, 4)
    ring(k, (x, y, z + 0.88 * s), 0.1 * s, 0.028 * s, trim, 10, RX(math.pi / 2), 4)
    k.lathe([(0.12 * s, -0.34 * s), (0.12 * s, -0.1 * s), (0.09 * s, -0.08 * s)], 8, "wax", at=c)
    glass.lathe([(0.36 * s, -0.33 * s), (0.36 * s, 0.35 * s)], sides, glass.name, at=c)
    tongue(glow, (x, y, z - 0.1 * s), 0.15 * s, 0.46 * s, glow.name, sides=6)


def ivy(k, rng, r, z0, z1, turns, at=(0, 0), step=0.2, flowers=("pet_w",), rot=0.0, size=0.26):
    """A vine up a round post."""
    n = max(8, int((z1 - z0) / 0.3))
    pts = []
    for i in range(n + 1):
        t = i / n
        a = rot + turns * TAU * t
        rr = r(z0 + (z1 - z0) * t) + 0.03
        pts.append((at[0] + rr * math.cos(a), at[1] + rr * math.sin(a), z0 + (z1 - z0) * t))
    k.tube(pts, taper(0.045, 0.02, n + 1), "ivy", sides=5)
    for i, p in enumerate(pts[1:], 1):
        a = rot + turns * TAU * i / n
        for q in (-1, 0, 1)[i % 2:]:
            out = Vector((math.cos(a + q * 1.1) * 0.7, math.sin(a + q * 1.1) * 0.7, 0.75 if q == 0 else rng.uniform(-0.7, 0.2)))
            L = size * rng.uniform(0.8, 1.2)
            leaf(k, p, out, L, L * 0.85, rng.choice(("ivy", "ivy", "ivy_l")), pol(1, a, 0.3))
        if flowers and i % 4 == 2:
            o = Vector((math.cos(a), math.sin(a), 0.2))
            flower(k, Vector(p) + o * 0.12, size * 0.62, rng.choice(flowers), o, i)


def posy(k, rng, c, r, n, colours, h=0.3, flat=1.0):
    """A mound of leaves, h high, thick with flowers. flat: its depth compared to its width."""
    c = Vector(c)
    def out(a, e):
        return Vector((math.cos(a) * math.cos(e) * r, math.sin(a) * math.cos(e) * r * flat, math.sin(e) * h))
    for ring_, (m, e) in enumerate(((n + 3, 0.05), (n + 1, 0.55), (max(n - 2, 3), 1.05))):
        for i in range(m):
            a = TAU * (i + 0.5 * ring_) / m + rng.uniform(-0.2, 0.2)
            d = out(a, e)
            leaf(k, c + d * 0.45, d + Vector((0, 0, h * 0.35)), r * 0.72, r * 0.46, rng.choice(("ivy", "ivy_l", "ivy")), (0, 0, 1))
    for i in range(n):
        a, e = TAU * i / n + rng.uniform(-0.2, 0.2), (0.45, 0.95)[i % 2]
        d = out(a, e)
        flower(k, c + d * 0.92, r * rng.uniform(0.32, 0.4), colours[i % len(colours)], (d.x / r, d.y / r, 0.7), i)
    flower(k, c + Vector((0, 0, h * 1.02)), r * 0.38, colours[0], (0, -0.2, 1))


# ---------------------------------------------------------------------------
# The pieces. All were sold before, so ids and sizes stay.
# ---------------------------------------------------------------------------

def deco_lantern_post(s, rng):
    """A shepherd's crook grown over with ivy, its lantern swinging."""
    k = s("Body")
    y0 = 0.72
    stones(k, rng, 0.53, 7, 0.46, 0.42, STONES, (0, y0), moss=0.55, sides=8)
    k.lathe([(0.42, 0.0), (0.42, 0.24), (0.0, 0.26)], 10, "dirt", at=(0, y0, 0))
    r = lambda z: 0.25 - 0.018 * z
    k.lathe([(0.3, 0.1), (0.26, 0.5), (0.2, 3.0), (0.165, 5.5), (0.15, 5.75)], 10, "wood_v", at=(0, y0, 0))
    for z in (0.62, 5.35):
        k.lathe([(r(z) - 0.02, z - 0.1), (r(z) + 0.05, z - 0.08), (r(z) + 0.05, z + 0.08), (r(z) - 0.02, z + 0.1)], 10, "crate_iron", at=(0, y0, 0))
    line = curve([(0, y0, 5.7), (0, y0 - 0.02, 6.2), (0, y0 - 0.34, 6.68), (0, y0 - 0.88, 6.86), (0, y0 - 1.36, 6.66), (0, y0 - 1.56, 6.3), (0, y0 - 1.42, 6.06), (0, y0 - 1.24, 6.14)], 4)
    k.tube(line, taper(0.15, 0.055, len(line)), "wood_v", sides=8)
    k.tube(curve([(0, y0 - 0.12, 4.75), (0, y0 - 0.44, 5.05), (0, y0 - 0.62, 5.7), (0, y0 - 0.6, 6.7)], 4), 0.045, "crate_iron", sides=5)
    ring(k, (0, y0 - 0.36, 5.5), 0.19, 0.035, "brass_m", 12, RY(math.pi / 2), 4)
    ivy(k, rng, r, 0.4, 5.0, 2.4, (0, y0), flowers=("pet_w", "pet_y"), size=0.3)
    tufts(k, rng, 0.72, 0.8, 7, h=0.34, at=(0, y0))
    hook = (0, y0 - 1.55, 6.24)
    m = s("PostLantern")
    ring(m, (hook[0], hook[1], hook[2] - 0.05), 0.085, 0.026, "crate_iron", 8, RX(math.pi / 2), 4)
    ring(m, (hook[0], hook[1], hook[2] - 0.2), 0.085, 0.026, "crate_iron", 8, RY(math.pi / 2), 4)
    lantern(m, s("GlassPost"), s("GlowPost"), (hook[0], hook[1], hook[2] - 1.26), 1.12)
    moth(s, "PostMoth", math.pi)


def deco_torch(s, rng):
    """Three canes tied round a bronze bowl of fire."""
    k = s("Body")
    for i in range(3):
        a = TAU * i / 3 + math.pi / 2
        foot, tie, tip = Vector(pol(0.4, a, 0.0)), Vector(pol(0.075, a + 0.5, 2.5)), Vector(pol(0.3, a + 1.0, 4.12))
        cane, thick = [], []
        for p, q, n in ((foot, tie, 4), (tie, tip, 3)):
            for j in range(n):
                u, v = p.lerp(q, j / n), p.lerp(q, (j + 1) / n)
                cane += [u, u.lerp(v, 0.08), u.lerp(v, 0.92)]
                thick += [0.088, 0.072, 0.072]
                d = (v - u).normalized() * 0.025
                k.tube([v - d, v, v + d], [0.088, 0.097, 0.088], "bamboo_d", sides=6, caps=False)
        k.tube(cane + [tip], thick + [0.088], "bamboo", sides=6)
    for z in (2.36, 2.46, 2.56):
        ring(k, (0, 0, z), 0.155 + abs(z - 2.46) * 0.15, 0.055, "tie", 10, RX(0.12), 4)
    k.lathe([(0.05, 3.68), (0.2, 3.72), (0.36, 3.9), (0.43, 4.12), (0.46, 4.14), (0.46, 4.2), (0.4, 4.2), (0.34, 4.08), (0.0, 4.04)], 16, "bronze", caps=False)
    k.lathe([(0.0, 3.6), (0.08, 3.63), (0.06, 3.7)], 8, "brass_m", caps=False)
    for i in range(8):
        a = TAU * i / 8
        ball(k, pol(0.425, a, 4.03), 0.035, "brass_l", 1)
    for i in range(7):
        a = TAU * i / 7
        pebble(k, rng, 0.2 * math.cos(a), 0.2 * math.sin(a), 4.04, 0.11, "char")
    for i in range(3):
        a = TAU * i / 3 + math.pi / 2
        pebble(k, rng, 0.36 * math.cos(a), 0.36 * math.sin(a), 0, 0.12, "cob_a")
    tufts(k, rng, 0.2, 0.36, 5, h=0.3)
    A, C, g = s("FlameTorchA"), s("FlameTorchB"), s("GlowTorch")
    for i in range(3):
        a = TAU * i / 3 + 0.4
        tongue(C, pol(0.17, a, 4.08), 0.13, rng.uniform(0.46, 0.6), "FlameTorchB", pol(0.02, a + 1)[:2], 6, 0.03)
    tongue(A, (0, 0, 4.08), 0.21, 0.88, "FlameTorchA", (0.02, 0.03), curl=0.035)
    for i in range(4):
        a = TAU * i / 4
        tongue(g, pol(0.2, a, 4.09), 0.09, 0.3, "GlowTorch", pol(-0.05, a)[:2], 6)


def deco_string_lights(s, rng):
    """Festoon bulbs and bunting between two painted posts in flower barrels."""
    k = s("Body")
    X = 7.42
    for q in (-1, 1):
        x = q * X
        k.lathe([(0.36, 0.0), (0.45, 0.3), (0.46, 0.5), (0.41, 0.86), (0.35, 0.86), (0.35, 0.74), (0.0, 0.74)], 14, "barrel", at=(x, 0, 0), caps=False)
        for z in (0.16, 0.66):
            k.lathe([(0.42 + 0.03 * (z < 0.4), z - 0.05), (0.475, z - 0.04), (0.475, z + 0.04), (0.42, z + 0.05)], 14, "crate_iron", at=(x, 0, 0), caps=False)
        k.box((0.42, 0.42, 8.9), (x, 0, 5.1), "paint_g", 0.07)
        for z in (1.5, 8.2):
            k.box((0.54, 0.54, 0.14), (x, 0, z), "brass_m", 0.04)
        k.box((0.56, 0.56, 0.12), (x, 0, 9.4), "brass_m", 0.04)
        k.box((0.66, 0.66, 0.14), (x, 0, 9.53), "copper", 0.05)
        k.lathe([(0.12, 9.6), (0.08, 9.68), (0.17, 9.8), (0.17, 9.86), (0.08, 9.98), (0.0, 10.0)], 10, "copper", at=(x, 0, 0), caps=False)
        posy(k, rng, (x, 0, 0.82), 0.46, 8, ("pet_p", "pet_y", "pet_w"), 0.42)
        ivy(k, rng, lambda z: 0.27, 1.0, 5.4, 1.6 * q, (x, 0), flowers=("pet_p", "pet_w"), rot=0.5, size=0.3)
        k.tube(curve([(x - q * 0.18, 0, 8.7), (x - q * 0.42, 0, 8.86), (x - q * 0.5, 0, 9.22), (x - q * 0.3, 0, 9.3)], 4), 0.04, "crate_iron", sides=6)
    half = X - 0.42
    m, g = s("StringBulbs"), s("GlowBulbs")
    sag = lambda x, d: 9.24 - d * (1 - (x / half) ** 2)
    m.tube([(half * (i / 10 - 1), 0, sag(half * (i / 10 - 1), 1.7)) for i in range(21)], 0.04, "cord", sides=4)
    for i in range(11):
        x = -6.1 + 1.22 * i
        z = sag(x, 1.7)
        m.lathe([(0.03, 0.0), (0.09, -0.06), (0.1, -0.24), (0.06, -0.26)], 8, "brass_m", at=(x, 0, z))
        g.lathe([(0.06, -0.24), (0.1, -0.3), (0.19, -0.44), (0.2, -0.54), (0.13, -0.68), (0.0, -0.73)], 9, "GlowBulbs", at=(x, 0, z))
    b = s("StringFlags")
    low = lambda x: 8.82 - 2.75 * (1 - (x / half) ** 2)
    b.tube([(half * (i / 12 - 1), 0.0, low(half * (i / 12 - 1))) for i in range(25)], 0.03, "tie", sides=5)
    for i in range(15):
        x = -6.3 + 0.9 * i
        w = 0.33
        z0, z1 = low(x - w), low(x + w)
        a, c, tip = Vector((x - w, 0, z0)), Vector((x + w, 0, z1)), Vector((x, 0, (z0 + z1) / 2 - 0.85))
        mid = (a + c + tip) / 3
        key = ("flag_r", "flag_c", "flag_y", "flag_b")[i % 4]
        v = [b.bm.verts.new(p) for p in (a, c, tip)]
        for t in (-0.05, 0.05):
            e = b.bm.verts.new(mid + Vector((0, t, 0)))
            for j in range(3):
                b.bm.faces.new((v[j], v[(j + 1) % 3], e)).material_index = b.mi(key)


def deco_lamp_post(s, rng):
    """Painted cast iron with two flower baskets; moths go round the light."""
    k = s("Body")
    k.lathe([(1.08, 0.0), (1.08, 0.2), (1.0, 0.28), (0.84, 0.28), (0.84, 0.46), (0.76, 0.54), (0.0, 0.54)], 8, "cob_a", rot=TAU / 16, caps=False)
    k.lathe([(0.66, 0.5), (0.68, 0.62), (0.56, 0.72), (0.5, 0.78), (0.52, 1.5), (0.58, 1.56), (0.58, 1.66), (0.44, 1.76), (0.32, 1.96), (0.28, 2.2)], 16, "crate_iron", caps=False)
    for i in range(8):                                             # panels on the foot
        a = TAU * i / 8 + TAU / 16
        k.box((0.05, 0.22, 0.5), (0, 0, 0), "crate_iron", 0.02, M=T(pol(0.51, a, 1.14)) @ RZ(a))
    n = 16                                                         # fluted shaft
    flute = lambda r, z: [pol(r * (1.0 if i % 2 else 0.86), TAU * i / n, z) for i in range(n)]
    k.loft([flute(0.25, 2.2), flute(0.22, 5.2), flute(0.19, 8.9)], "crate_iron", caps=False)
    for z, r in ((2.2, 0.36), (5.1, 0.31), (8.05, 0.29)):
        k.lathe([(r - 0.12, z - 0.16), (r, z - 0.08), (r, z + 0.02), (r - 0.05, z + 0.06), (r - 0.12, z + 0.16)], 16, "crate_iron" if z == 5.1 else "brass_m", caps=False)
    for i in range(8):                                             # acanthus collar
        a = TAU * i / 8
        leaf(k, pol(0.2, a, 2.3), (math.cos(a) * 0.35, math.sin(a) * 0.35, 1), 0.62, 0.22, "crate_iron", pol(1, a), 0.1)
        leaf(k, pol(0.17, a, 9.0), (math.cos(a) * 0.8, math.sin(a) * 0.8, 1), 0.55, 0.22, "crate_iron", pol(1, a), 0.1)
    k.lathe([(0.19, 8.8), (0.24, 9.2), (0.2, 9.36), (0.34, 9.56), (0.5, 9.66), (0.52, 9.78), (0.4, 9.84)], 16, "crate_iron", caps=False)
    for q in (-1, 1):                                              # scrolled arms
        k.tube(curve([(q * 0.18, 0, 7.75), (q * 0.6, 0, 7.9), (q * 0.96, 0, 8.3), (q * 1.12, 0, 8.72), (q * 0.94, 0, 8.86), (q * 0.86, 0, 8.68)], 4), 0.055, "crate_iron", sides=6)
        k.tube([(q * 0.18, 0, 8.72), (q * 1.1, 0, 8.72)], 0.05, "crate_iron", sides=6)
        ball(k, (q * 1.12, 0, 8.72), 0.09, "brass_l", 2)
        b = s("LampBasketL" if q < 0 else "LampBasketR")
        c = (q * 1.02, 0, 7.36)
        b.lathe([(0.0, -0.4), (0.18, -0.34), (0.32, -0.16), (0.37, 0.04), (0.34, 0.06), (0.0, 0.0)], 12, "barrel", at=c, caps=False)
        for i in range(3):
            a = TAU * i / 3 + 0.5
            b.tube([(c[0] + 0.35 * math.cos(a), 0.35 * math.sin(a), c[2] + 0.04), (q * 1.02, 0, 8.6)], 0.016, "crate_iron", sides=4)
        posy(b, rng, (c[0], 0, c[2] + 0.04), 0.46, 9, ("pet_p", "pet_w", "pet_v") if q < 0 else ("pet_w", "pet_p", "pet_y"), 0.42)
        for i in range(7):
            a = TAU * i / 7
            leaf(b, (c[0] + 0.32 * math.cos(a), 0.32 * math.sin(a), c[2]), (math.cos(a) * 0.35, math.sin(a) * 0.35, -1), 0.4, 0.13, "ivy_l", pol(1, a))
    # the lantern head: wider at the top
    H = lambda prof, key: k.lathe(prof, 6, key, caps=False)
    H([(0.4, 9.82), (0.56, 9.84), (0.58, 9.94), (0.46, 9.98), (0.0, 9.98)], "crate_iron")
    H([(0.6, 11.4), (0.86, 11.42), (0.9, 11.5), (0.86, 11.58), (0.62, 11.72), (0.42, 12.0), (0.36, 12.04), (0.36, 12.16), (0.46, 12.2), (0.3, 12.36), (0.1, 12.5)], "crate_iron")
    H([(0.52, 11.4), (0.0, 11.4)], "trim_cream")
    for i in range(6):
        a = TAU * i / 6
        k.tube([pol(0.51, a, 9.94), pol(0.76, a, 11.46)], 0.045, "crate_iron", sides=5)
        ball(k, pol(0.88, a, 11.62), 0.075, "brass_l", 1)
    k.lathe([(0.12, 12.46), (0.17, 12.56), (0.17, 12.62), (0.05, 12.74), (0.08, 12.8), (0.0, 13.0)], 10, "brass_l", caps=False)
    k.lathe([(0.16, 9.98), (0.16, 10.1), (0.07, 10.14), (0.07, 10.3)], 10, "brass_m")
    s("GlassLamp").lathe([(0.47, 9.99), (0.71, 11.39)], 6, "GlassLamp")
    g = s("GlowLamp")
    g.lathe([(0.07, 10.28), (0.2, 10.42), (0.27, 10.66), (0.22, 10.92), (0.1, 11.1), (0.0, 11.14)], 12, "GlowLamp")
    tufts(k, rng, 1.12, 1.2, 9, h=0.36)
    moth(s, "LampMothA", math.pi)                                  # both go round the same way
    moth(s, "LampMothB", 0)


def deco_fire_pit(s, rng):
    """A ring of stones, a fire that really licks, a kettle and marshmallows."""
    k = s("Body")
    k.lathe([(3.1, 0.0), (3.1, 0.05), (2.6, 0.1), (1.9, 0.1), (0.0, 0.14)], 28, "ash", caps=False)
    stones(k, rng, 2.5, 13, 0.98, 0.72, STONES, moss=0.6)
    for i in (0, 2, 5, 7, 9):                                      # a second course here and there
        a = TAU * (i + 0.5) / 13 + 0.05
        boulder(k, rng, pol(2.46, a, 0.8), (0.52, 0.4, 0.24), rng.choice(STONES), a + math.pi / 2)
    for i in range(10):
        a = rng.uniform(0, TAU)
        pebble(k, rng, 3.05 * math.cos(a), 3.05 * math.sin(a), 0.02, rng.uniform(0.1, 0.18), rng.choice(("cob_a", "cob_b")))
    tufts(k, rng, 3.0, 3.3, 14, h=0.34)
    logs = []
    for i in range(5):                                             # leaning logs, burnt at the top
        a = TAU * i / 5 + 0.2
        p, q = Vector(pol(1.5, a, 0.16)), Vector(pol(0.2, a + 0.5, 1.2))
        k.tube([p, p.lerp(q, 0.55)], [0.2, 0.19], "log_bark", sides=8)
        k.tube([p.lerp(q, 0.55), q], [0.19, 0.13], "burnt", sides=8)
        k.tube([p + (p - q).normalized() * 0.012, p], [0.15, 0.17], "log_l", sides=8)
        logs.append(a)
    for a, r in ((0.5, 0.2), (2.6, 0.19)):
        p, q = Vector(pol(1.55, a, 0.3)), Vector(pol(1.45, a + math.pi, 0.3))
        k.tube([p, q], r, "log_bark", sides=8)
        for e, f in ((p, q), (q, p)):
            k.tube([e + (e - f).normalized() * 0.012, e], [r * 0.8, r * 0.9], "log_l", sides=8)
    g = s("GlowEmbers")
    for i in range(16):
        a, r = rng.uniform(0, TAU), rng.uniform(0.2, 1.35)
        pebble(g, rng, r * math.cos(a), r * math.sin(a), 0.12, rng.uniform(0.09, 0.17), "GlowEmbers")
    # iron tripod and the kettle
    apex = Vector((0, 0, 2.78))
    for i in range(3):
        a = TAU * i / 3 + math.pi / 2
        d = Vector(pol(1, a))
        k.tube([d * 2.42 + Vector((0, 0, 0.66)), apex, apex - d * 0.16 + Vector((0, 0, 0.13))], [0.06, 0.055, 0.045], "crate_iron", sides=6)
    ring(k, apex - Vector((0, 0, 0.03)), 0.12, 0.04, "tie", 10)
    m = s("FireKettle")
    m.tube([(0, 0, 2.7), (0, 0, 2.52)], 0.025, "crate_iron", sides=5)
    c = (0, 0, 1.9)
    m.lathe([(0.0, -0.3), (0.26, -0.28), (0.36, -0.12), (0.34, 0.08), (0.2, 0.2), (0.2, 0.23), (0.1, 0.28), (0.0, 0.29)], 14, "copper", at=c, caps=False)
    ball(m, (0, 0, 2.23), 0.05, "brass_l", 2)
    m.tube([(0.28, 0, 1.86), (0.46, 0, 1.96), (0.54, 0, 2.12)], [0.09, 0.06, 0.045], "copper", sides=7)
    m.tube(curve([(-0.3, 0, 2.0), (-0.24, 0, 2.36), (0, 0, 2.5), (0.24, 0, 2.36), (0.3, 0, 2.0)], 3), 0.028, "crate_iron", sides=5)
    # marshmallows on sticks, leaning on the stones
    for a, tilt in ((-1.15, 0.0), (-0.85, 0.12)):
        p, q = Vector(pol(3.25, a, 0.05)), Vector(pol(1.35, a + tilt, 1.75))
        k.tube([p, p.lerp(q, 0.72), q], [0.04, 0.035, 0.025], "wood_v", sides=5)
        d = (q - p).normalized()
        for j, key in enumerate(("mallow_t", "mallow")):
            e = q - d * (0.06 + 0.27 * j)
            k.tube([e - d * 0.11, e - d * 0.08, e + d * 0.08, e + d * 0.11], [0.09, 0.12, 0.12, 0.09], key, sides=8)
    # the fire, in three parts that sway against each other
    A, C, G = s("FlameFireA"), s("FlameFireB"), s("GlowFire")
    for i in range(6):
        a = TAU * i / 6 + 0.3
        tongue((A, C)[i % 2], pol(0.8, a, 0.16), 0.36, rng.uniform(1.35, 1.75), ("FlameFireA", "FlameFireB")[i % 2], pol(-0.18, a + 0.5)[:2], curl=0.17)
    tongue(A, (0.1, 0.05, 0.2), 0.42, 1.4, "FlameFireA", (0.1, -0.05), curl=0.15)
    for i in range(5):
        a = TAU * i / 5
        tongue(G, pol(1.12, a, 0.14), 0.25, rng.uniform(0.8, 1.05), "GlowFire", pol(-0.25, a)[:2], curl=0.05)


def paper(k, g, c, r, h):
    """A ribbed paper lantern with a tassel. k holds what is not paper."""
    n = 9
    prof = []
    for i in range(n):
        t = i / (n - 1)
        z = -h / 2 + h * t
        w = math.sqrt(max(0.0, 1 - (2 * t - 1) ** 2 * 0.86))
        prof.append((r * w * (1.0 if i % 2 else 0.965), z))
    g.lathe(prof, 16, g.name, at=c)
    for r_, z0, z1 in ((0.42 * r, h / 2 - 0.02, h / 2 + 0.1), (0.42 * r, -h / 2 - 0.1, -h / 2 + 0.02)):
        k.lathe([(r_ * 0.7, z0), (r_, z0 + 0.02), (r_, z1 - 0.02), (r_ * 0.7, z1)], 12, "rib", at=c)
    for i in (2, 4, 6):
        ring(k, (c[0], c[1], c[2] + prof[i][1]), prof[i][0] + 0.004, 0.016, "rib", 16, None, 4)
    k.lathe([(0.05, 0.0), (0.07, -0.08), (0.04, -0.12), (0.06, -0.17), (0.095, -0.5), (0.0, -0.5)], 8, "tassel", at=(c[0], c[1], c[2] - h / 2 - 0.1), caps=False)


def deco_lantern_arch(s, rng):
    """A red arch with a swept roof beam and seven paper lanterns."""
    k = s("Body")
    X = 4.75
    for q in (-1, 1):
        x = q * X
        k.lathe([(0.98, 0.0), (0.98, 0.3), (0.88, 0.4), (0.74, 0.4), (0.7, 0.86), (0.6, 0.96), (0.0, 0.96)], 8, "cob_a", at=(x, 0, 0), rot=TAU / 16, caps=False)
        k.lathe([(0.46, 0.9), (0.46, 1.16), (0.4, 1.22)], 16, "brass_m", at=(x, 0, 0), caps=False)
        k.lathe([(0.38, 1.1), (0.33, 10.6)], 16, "arch_red", at=(x, 0, 0), caps=False)
        for z in (8.35, 9.75):
            k.lathe([(0.35, z - 0.12), (0.42, z - 0.08), (0.42, z + 0.08), (0.35, z + 0.12)], 16, "brass_m", at=(x, 0, 0), caps=False)
        for y in (-1, 1):                                          # struts front and back
            k.tube([(x, y * 1.5, 0.0), (x, y * 1.5, 1.75)], [0.2, 0.17], "arch_red", sides=10)
            k.lathe([(0.24, 0.0), (0.24, 0.16), (0.2, 0.2)], 10, "cob_b", at=(x, y * 1.5, 0))
            k.lathe([(0.17, 1.72), (0.24, 1.78), (0.2, 1.9), (0.0, 2.0)], 10, "arch_dark", at=(x, y * 1.5, 0), caps=False)
            for z in (1.4, 0.7):
                k.box((0.13, 1.3, 0.2), (x, y * 0.86, z), "arch_red_h", 0.03)
        posy(k, rng, (x - q * 1.2, -0.7, 0.02), 0.72, 9, ("pet_v", "pet_w", "pet_p"), 0.5)
        posy(k, rng, (x + q * 0.66, -0.95, 0.02), 0.5, 7, ("pet_y", "pet_w"), 0.4)
        posy(k, rng, (x - q * 1.1, 0.75, 0.02), 0.6, 8, ("pet_y", "pet_w", "pet_p"), 0.42)
        tufts(k, rng, 0.95, 1.12, 7, h=0.4, at=(x, 0))
        k.beam((x - q * 0.35, 0, 7.35), (x - q * 1.45, 0, 8.5), 0.2, 0.2, (0, 1, 0), "arch_red_h", 0.04)
    k.box((11.2, 0.36, 0.5), (0, 0, 8.75), "arch_red_h", 0.05)
    for q in (-1, 1):
        k.box((0.16, 0.46, 0.6), (q * 5.62, 0, 8.75), "brass_m", 0.04)
        k.box((0.26, 0.26, 1.5), (q * 1.9, 0, 9.65), "arch_red", 0.04)
    # the swept beams on top
    def swept(w, h, z, lift, reach, key, bevel):
        rings = []
        for i in range(17):
            x = -reach + 2 * reach * i / 16
            t = abs(x) / reach
            zz = z + lift * t ** 2.4
            a = 0.22 * t ** 2 * math.copysign(1, x)
            up = Vector((-math.sin(a), 0, math.cos(a)))
            c = Vector((x, 0, zz))
            b = bevel
            rings.append([c + Vector((0, y, 0)) + up * u for y, u in ((-w + b, -h), (w - b, -h), (w, -h + b), (w, h - b), (w - b, h), (-w + b, h), (-w, h - b), (-w, -h + b))])
        k.loft(rings, key)
    swept(0.34, 0.26, 10.55, 0.36, 5.4, "arch_red_h", 0.05)
    swept(0.52, 0.12, 10.92, 0.42, 5.78, "arch_dark", 0.04)
    swept(0.3, 0.09, 11.12, 0.44, 5.8, "brass_m", 0.04)
    k.box((1.5, 0.3, 1.36), (0, 0, 9.72), "arch_dark", 0.06)      # the sign with a sun on it
    for y, q in ((-0.16, 1), (0.16, -1)):
        M = T((0, y, 9.72)) @ RX(math.pi / 2 * q)
        k.lathe([(0.56, 0.0), (0.56, 0.05), (0.46, 0.07), (0.46, 0.03), (0.0, 0.03)], 24, "brass_l", M=M, caps=False)
        k.lathe([(0.2, 0.0), (0.2, 0.09), (0.0, 0.12)], 14, "pet_y", M=M, caps=False)
        for i in range(8):
            d = M.to_3x3() @ Vector(pol(1, TAU * i / 8))
            leaf(k, M @ Vector(pol(0.22, TAU * i / 8, 0.05)), d, 0.2, 0.11, "pet_y", M.to_3x3() @ Vector((0, 0, 1)))
    for x, y in ((-1.9, 0.1), (0.0, -0.15), (1.9, 0.12)):          # stepping stones
        n = 11
        slab(k, [(x + 0.78 * (1 + 0.07 * math.sin(3 * t + x)) * math.cos(t), y + 0.66 * (1 + 0.06 * math.cos(2 * t + x)) * math.sin(t)) for t in [TAU * i / n for i in range(n)]], 0, 0.14, rng.choice(("cob_a", "cob_b", "slab_b")), 0.05)
    # lanterns in four sets, so that neighbours swing apart
    for i in range(7):
        g = "DBCACBD"[i]
        part = "Paper" + g
        m = s(part)
        x = -3.45 + 1.15 * i
        big = i % 2 == 1
        drop = (1.5, 0.8, 1.15, 1.7, 1.15, 0.8, 1.5)[i]
        r, h = (0.5, 1.12) if big else (0.55, 0.98)
        c = (x, 0, 8.5 - drop - h / 2)
        m.tube([(x, 0, 8.55), (x, 0, c[2] + h / 2)], 0.022, "cord", sides=4)
        paper(m, s("GlowPaper" + g), c, r, h)


LIGHTS = {f.__name__: f for f in (deco_lantern_post, deco_torch, deco_string_lights, deco_lamp_post, deco_fire_pit, deco_lantern_arch)}
SIZES = dict(deco_lantern_post=(2, 3, 7), deco_torch=(1, 1, 5), deco_string_lights=(16, 1, 10), deco_lamp_post=(3, 3, 13), deco_fire_pit=(7, 7, 3), deco_lantern_arch=(12, 4, 12))
WEIGHT = dict(deco_torch=1.5, deco_lantern_post=1.35, deco_lantern_arch=0.9, PostMoth=1.5, LampMothA=1.5, LampMothB=1.5)
HANG = {"GlassPost": "PostLantern", "GlowPost": "PostLantern", "GlowBulbs": "StringBulbs"}
HANG.update({"GlowPaper" + q: "Paper" + q for q in "ABCD"})
HANG.update({n + q: n for n in MOTHS for q in "LR"})
PACK = D.Pack("Lights", {"lights": LIGHTS}, SIZES, JOINTS, PLAIN, WEIGHT, (), HANG)


def previews(pack):
    spots = {"deco_string_lights": (1.5, 5, 0), "deco_lantern_arch": (-13, 2, -12), "deco_lamp_post": (13, 1, 10), "deco_fire_pit": (2, -4, 0), "deco_lantern_post": (-4.8, -4, 50), "deco_torch": (8.2, -4.5, 0)}
    spots = {n: (x, y, math.radians(a)) for n, (x, y, a) in spots.items()}
    view = ((0, -42, 12), (-2, 0, 5), 38)
    D.scene((1800, 900))
    pack.load(spots)
    D.shot("lights", *view)
    # the same at dusk, lit by their own lights (Models/DecorFx/Lights.luau)
    D.scene((1800, 900))
    sc = bpy.context.scene
    tree = sc.world.node_tree
    sky, sun = tree.nodes["Background"], bpy.data.objects["Sun"].data
    for l in list(sky.inputs["Color"].links):
        tree.links.remove(l)
    sky.inputs["Color"].default_value, sky.inputs["Strength"].default_value = (0.10, 0.13, 0.32, 1), 0.55
    sun.energy, sun.color = 0.35, (0.6, 0.7, 1)
    pack.load(spots)
    lamp, fire = (1, 0.62, 0.3), (1, 0.45, 0.15)
    for n, at, power, colour in (("deco_string_lights", (-3.7, -0.6, 7.2), 260, lamp), ("deco_string_lights", (3.7, -0.6, 7.2), 260, lamp), ("deco_lantern_arch", (-2.3, -0.9, 6.5), 300, lamp),
                                 ("deco_lantern_arch", (2.3, -0.9, 6.5), 300, lamp), ("deco_lamp_post", (0, -1, 10.7), 500, lamp), ("deco_fire_pit", (0, 0, 2), 600, fire),
                                 ("deco_lantern_post", (0, -1.6, 5), 220, lamp), ("deco_torch", (0, -0.7, 4.7), 180, fire)):
        d = bpy.data.lights.new("glow", "POINT")
        d.energy, d.color, d.shadow_soft_size, d.use_shadow = power, colour, 0.5, False
        o = bpy.data.objects.new("glow", d)
        o.location = T(spots[n][0:2] + (0,)) @ RZ(spots[n][2]) @ Vector(at)
        sc.collection.objects.link(o)
    D.shot("lights_dusk", *view)


if __name__ == "__main__":
    PACK.main(previews)
