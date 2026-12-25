"""Diana's Path Crate: the eleven paths that come out of it and the crate itself, as one pack to import.

    python assets/blender/paths.py                 # bake, export, check, previews
    python assets/blender/paths.py --draft         # small quick bakes into /tmp/paths_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_Paths.glb and two textures (assets/textures/paths_still.png, paths_moving.png). Pack rules
are those of world1_packs.py: meshes named <Model>__<Part>, models in a row along +X in alphabetical order, fronts
facing -Y, 1 m = 1 stud. A model is called Item_<catalog id>, and is exactly as big as `size` in Config/Catalog.luau.

Parts that move are called after their joint. JOINTS says where each one turns; src/shared/Config/DecorRigs.luau has the
same numbers (there z = -y) and assets/animation/paths_rig.py makes the clips. NEON parts and Water get no texture: the
game gives them their material and colour.
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT_DIR = "/tmp/paths_draft" if DRAFT else os.path.join(SA.ROOT, "Decor")
OUT = os.path.join(OUT_DIR, "FarmPack_Paths.glb")
PREV = OUT_DIR if DRAFT else SA.PREV
SIZE = 1024 if DRAFT else 2048
GAP = 4.0
TAU = math.tau
srgb = SA.srgb
HALF = 4.0

# Cogs of the clockwork path: teeth, centre, and the angle of one tooth. A drives B and C.
MODULE = 0.19
AB, AC = math.radians(-20), math.radians(-87.5)
COG_A = (-0.9, 0.5)
COGS = {"PathCogA": (16, COG_A, AB)}
for _n, _t, _a in (("PathCogB", 10, AB), ("PathCogC", 8, AC)):
    _d = MODULE * (16 + _t) / 2 + 0.03
    COGS[_n] = (_t, (COG_A[0] + _d * math.cos(_a), COG_A[1] + _d * math.sin(_a)), _a + math.pi + math.pi / _t)

PADS = {"PathPadA": (1.75, 1.7), "PathPadB": (-1.9, -1.55)}
HINGE = (0.0, 1.9, 3.3)

JOINTS = {n: (c[0], c[1], 0.0) for n, (_, c, _) in COGS.items()}
JOINTS.update({n: (x, y, 0.27) for n, (x, y) in PADS.items()})
JOINTS.update({"PathFish": (0, 0, 0), "PathFishB": (0, 0, 0), "CrateBody": (0, 0, 0), "CrateLid": HINGE})
NEON = {"CrateGlow": (255, 214, 130), "Water": (96, 190, 204)}


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def sol(c0, c1, scale=0.7):
    return ("solid", dict(c0=c0, c1=c1, scale=scale))


def k_bits(N, colors, piece, gap=0.5):
    """Loose pieces lying flat (gravel, bark): one colour each, dark in the gaps."""
    f1 = N.voronoi(N.obj, 1 / piece, "F1", 0.95)
    edge = N.voronoi(N.obj, 1 / piece, "DISTANCE_TO_EDGE", 0.95)
    r = N.red(f1.outputs["Color"])
    col = srgb(colors[0])
    for i, c in enumerate(colors[1:]):
        at = (i + 1) / len(colors)
        col = N.mix(N.maprange(r, at - 0.02, at + 0.02), col, srgb(c))
    col = N.mix(N.maprange(f1.outputs["Distance"], 0.45, 0.05, 0.0, 0.3), col, N.lighten(col, 0.5))
    big = N.vnoise(N.obj, 0.45, 2.0)
    col = N.mix(N.maprange(big, 0.42, 0.62, 0.0, 0.22), col, N.mul(col, 0.8))
    return N.mix(N.maprange(edge.outputs["Distance"], 0.1, 0.0, 0.0, gap), col, N.mul(srgb(colors[0]), 0.62))


def k_earth(N, c0, c1, dry):
    """Trodden soil: soft patches, paler where feet have dried it out in the middle."""
    n = N.vnoise(N.obj, 0.7, 4.0, 0.6)
    col = N.mix(N.centred(n, 2.0), srgb(c0), srgb(c1))
    mid = N.maprange(N.math("ABSOLUTE", N.x), 2.6, 0.4, 0.0, 0.6)
    col = N.mix(N.math("MULTIPLY", mid, N.maprange(N.vnoise(N.obj, 1.3, 3.0), 0.35, 0.65)), col, srgb(dry))
    f = N.voronoi(N.obj, 3.2, "F1", 1.0)
    return N.mix(N.maprange(f.outputs["Distance"], 0.16, 0.08, 0.0, 0.45), col, N.lighten(col, 0.4))


B.KINDS.update(bits=k_bits, earth=k_earth)
B.PAINTS.update({
    "earth": ("earth", dict(c0=(150, 104, 68), c1=(190, 142, 96), dry=(216, 178, 130))),
    "gravel": ("bits", dict(colors=((158, 148, 146), (186, 176, 168), (208, 198, 184), (226, 218, 206)), piece=0.24)),
    "bark": ("bits", dict(colors=((112, 74, 52), (138, 94, 64), (164, 116, 78), (124, 82, 56)), piece=0.3)),
    "sandbed": ("bits", dict(colors=((206, 182, 138), (222, 200, 156), (234, 214, 174)), piece=0.2, gap=0.25)),
    "joint_sand": sol((186, 160, 122), (214, 190, 150), 1.4), "joint_dark": sol((112, 84, 70), (142, 108, 88), 1.4),
    "turf": sol((92, 150, 62), (132, 188, 80), 1.0), "turf_l": sol((128, 186, 76), (170, 216, 98), 1.0),
    "moss": sol((98, 150, 62), (142, 190, 84), 1.4),
    "cob_a": sol((150, 146, 166), (182, 178, 194)), "cob_b": sol((168, 158, 160), (202, 194, 190)),
    "cob_c": sol((134, 132, 154), (166, 164, 184)), "cob_d": sol((186, 172, 158), (216, 204, 188)),
    "peb_a": sol((170, 162, 160), (208, 200, 194)), "peb_b": sol((200, 190, 176), (236, 228, 214)),
    "slab_a": sol((124, 136, 156), (160, 172, 188)), "slab_b": sol((140, 146, 160), (180, 184, 194)),
    "slab_c": sol((110, 124, 146), (146, 160, 178)),
    "brick_a": sol((184, 88, 64), (212, 118, 86)), "brick_b": sol((200, 106, 74), (228, 138, 100)),
    "brick_c": sol((166, 74, 58), (194, 100, 76)), "brick_d": sol((214, 130, 92), (236, 160, 118)),
    "edge_wood": ("planks", dict(c0=(134, 94, 62), c1=(172, 126, 84), w=7.0, mode="y", gap=(90, 62, 44), grain=1.1)),
    "edge_wood_x": ("planks", dict(c0=(134, 94, 62), c1=(172, 126, 84), w=7.0, mode="x", gap=(90, 62, 44), grain=1.1)),
    "board_a": ("planks", dict(c0=(176, 130, 86), c1=(206, 160, 110), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "board_b": ("planks", dict(c0=(156, 114, 78), c1=(186, 142, 100), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "board_c": ("planks", dict(c0=(192, 148, 102), c1=(222, 180, 130), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "log_bark": sol((100, 70, 50), (138, 98, 68), 1.6), "log_l": sol((222, 180, 122), (244, 210, 154), 1.2),
    "log_m": sol((198, 150, 96), (222, 176, 118), 1.2), "log_d": sol((168, 118, 74), (194, 144, 92), 1.2),
    "tess_gold": sol((248, 184, 44), (255, 214, 92), 1.6), "tess_amber": sol((234, 140, 40), (250, 172, 66), 1.6),
    "tess_seed": sol((96, 58, 42), (134, 84, 58), 1.6), "tess_seed_l": sol((150, 96, 58), (184, 124, 76), 1.6),
    "tess_blue": sol((70, 132, 178), (112, 172, 208), 1.6), "tess_sky": sol((140, 194, 216), (182, 222, 234), 1.6),
    "tess_cream": sol((236, 224, 196), (254, 248, 230), 1.6), "tess_leaf": sol((92, 150, 78), (130, 184, 100), 1.6),
    "grout": sol((206, 194, 172), (226, 216, 196), 1.0),
    "wet_a": sol((132, 136, 160), (170, 174, 192)), "wet_b": sol((152, 148, 164), (190, 186, 198)),
    "pad": sol((82, 156, 74), (128, 194, 92), 1.2), "pad_rim": sol((58, 122, 62), (86, 152, 74), 1.2),
    "lily": sol((250, 180, 206), (255, 226, 236), 1.6), "lily_heart": sol((250, 200, 70), (255, 224, 120)),
    "koi_o": sol((244, 110, 36), (255, 146, 60), 1.4), "koi_w": sol((250, 240, 226), (255, 252, 246), 1.4),
    "gold_a": sol((226, 162, 48), (252, 206, 96)), "gold_b": sol((240, 184, 66), (255, 226, 130)),
    "gold_c": sol((206, 138, 38), (236, 178, 72)), "brass_l": sol((238, 190, 92), (255, 228, 150), 0.9),
    "brass_m": sol((204, 146, 62), (238, 188, 100), 0.9), "copper": sol((206, 112, 70), (236, 152, 104), 0.9),
    "clock_bed": sol((66, 52, 62), (94, 74, 80), 1.0), "gem_red": sol((214, 48, 66), (246, 96, 100), 0.6),
    "crate_w": ("planks", dict(c0=(172, 122, 76), c1=(206, 154, 102), w=9.0, mode="h", gap=(100, 70, 48), grain=1.1)),
    "crate_v": ("planks", dict(c0=(132, 88, 56), c1=(166, 116, 74), w=9.0, mode="v", gap=(90, 62, 44), grain=1.0)),
    "crate_t": ("planks", dict(c0=(132, 88, 56), c1=(166, 116, 74), w=9.0, mode="y", gap=(90, 62, 44), grain=1.0)),
    "crate_in": sol((84, 58, 42), (112, 78, 56)), "crate_iron": sol((74, 76, 92), (112, 116, 134), 0.8),
    "sign_sky": sol((150, 204, 226), (198, 232, 242), 0.9), "sign_hill": sol((104, 168, 74), (148, 202, 92), 0.9),
    "sign_hill2": sol((82, 142, 66), (116, 176, 82), 0.9), "sign_path": sol((226, 194, 140), (246, 222, 174), 0.9),
    "sign_sun": sol((250, 196, 66), (255, 224, 116), 0.9),
})
FLAT = dict(ao_dist=0.35, ao_amt=0.55, edge_amt=0.28, top=0.06, edge_r=0.05)
for _k in list(B.PAINTS):
    if _k.split("_")[0] in ("cob", "slab", "brick", "tess", "wet", "gold", "log", "peb"):
        B.FINISH[_k] = FLAT
for _k in ("gravel", "bark", "sandbed", "earth", "joint_sand", "joint_dark", "turf", "grout", "clock_bed"):
    B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.6, edge_amt=0.0, top=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def clip(poly, a, b, c):
    """The part of a polygon where a x + b y <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def clip_rect(poly, x0, y0, x1, y1):
    for a, b, c in ((-1, 0, -x0), (1, 0, x1), (0, -1, -y0), (0, 1, y1)):
        poly = clip(poly, a, b, c)
        if len(poly) < 3:
            return []
    return poly


def area(poly):
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))


def centre(poly):
    return sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)


def tidy(poly, d=0.03):
    """No two corners on top of each other."""
    out = [p for i, p in enumerate(poly) if math.dist(p, poly[i - 1]) > d]
    return out if len(out) >= 3 else []


def inset(poly, d):
    """A convex polygon, every side moved in by d."""
    if area(poly) < 0:
        poly = poly[::-1]
    out = poly
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        if L < 1e-6:
            continue
        a, b = dy / L, -dx / L
        out = clip(out, a, b, a * p[0] + b * p[1] - d)
        if len(out) < 3:
            return []
    return out


def rounded(poly, r=0.25):
    """Corners cut off, twice, so they read as worn."""
    for amt in (r, 0.25):
        out = []
        for i, p in enumerate(poly):
            a, b = poly[i - 1], poly[(i + 1) % len(poly)]
            out += [(p[0] + (a[0] - p[0]) * amt, p[1] + (a[1] - p[1]) * amt), (p[0] + (b[0] - p[0]) * amt, p[1] + (b[1] - p[1]) * amt)]
        poly = tidy(out)
        if len(poly) < 3:
            return []
    return poly


def cells(rng, box, n, relax=3, seeds=None):
    """Voronoi cells of n points spread over a rectangle."""
    x0, y0, x1, y1 = box
    pts = seeds or [(rng.uniform(x0, x1), rng.uniform(y0, y1)) for _ in range(n)]
    for step in range(relax + 1):
        out = []
        for i, p in enumerate(pts):
            poly = rect(*box)
            for j, q in enumerate(pts):
                if i != j:
                    a, b = q[0] - p[0], q[1] - p[1]
                    poly = clip(poly, a, b, (q[0] ** 2 + q[1] ** 2 - p[0] ** 2 - p[1] ** 2) / 2)
                    if len(poly) < 3:
                        break
            if len(poly) >= 3:
                out.append(poly)
        if step < relax:
            pts = [centre(p) for p in out]
    return out


def slab(k, poly, z0, z1, key, bevel=0.06, dome=0.0):
    """A stone standing on z0: straight sides, a soft top edge and, with dome, a raised middle."""
    if len(poly) < 3:
        return
    if area(poly) < 0:
        poly = poly[::-1]
    c = centre(poly)
    size = min(math.dist(p, c) for p in poly)
    f = 1 - min(bevel / max(size, 1e-3), 0.45)
    top = [(c[0] + (x - c[0]) * f, c[1] + (y - c[1]) * f) for x, y in poly]
    rings = [[(x, y, z0) for x, y in poly], [(x, y, z1 - bevel - dome) for x, y in poly], [(x, y, z1 - dome) for x, y in top]]
    v = k.loft(rings, key, caps=False)
    n = len(poly)
    idx = k.mi(key)
    if dome:
        m = k.bm.verts.new((c[0], c[1], z1))
        for i in range(n):
            k.bm.faces.new((v[2 * n + i], v[2 * n + (i + 1) % n], m)).material_index = idx
    else:
        k.bm.faces.new(v[2 * n:]).material_index = idx


def sheet(k, poly, z, key):
    """One flat face looking up."""
    if area(poly) < 0:
        poly = poly[::-1]
    k.bm.faces.new([k.bm.verts.new((x, y, z)) for x, y in poly]).material_index = k.mi(key)


def bed(k, key, h, half=HALF, half_y=None):
    k.box((2 * half, 2 * (half_y or half), h), (0, 0, h / 2), key, 0.02)


def blades(k, rng, x, y, z, key="turf_l", n=5, h=0.2, top=0.4):
    """A tuft of short grass."""
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.4, 0.4)
        L = min(h * rng.uniform(0.7, 1.15), top - z)
        r = rng.uniform(0.03, 0.09)
        bx, by = x + r * math.cos(a), y + r * math.sin(a)
        w = 0.04
        tip = (bx + math.cos(a) * L * 0.5, by + math.sin(a) * L * 0.5, z + L)
        s, c = math.sin(a) * w, math.cos(a) * w
        v = [k.bm.verts.new(p) for p in ((bx - s, by + c, z), (bx + s, by - c, z), (bx + c * 0.9, by + s * 0.9, z), tip)]
        for f in ((0, 1, 3), (1, 2, 3), (2, 0, 3)):
            k.bm.faces.new([v[q] for q in f]).material_index = k.mi(key)


def pebble(k, rng, x, y, z, r, key):
    n = 6
    rot = rng.uniform(0, TAU)
    poly = [(x + r * rng.uniform(0.8, 1.1) * math.cos(rot + TAU * i / n), y + r * 0.8 * rng.uniform(0.8, 1.1) * math.sin(rot + TAU * i / n)) for i in range(n)]
    slab(k, poly, z, z + r * 0.62, key, r * 0.28, r * 0.12)


def sector(r0, r1, a0, a1, n=4):
    """Part of a ring, as a polygon. Slightly hollow inside, which slab copes with."""
    out = [(r1 * math.cos(a0 + (a1 - a0) * i / n), r1 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    m = n if r0 > 0.6 * r1 else max(n // 2, 1)
    return out + [(r0 * math.cos(a1 - (a1 - a0) * i / m), r0 * math.sin(a1 - (a1 - a0) * i / m)) for i in range(m + 1)]


def circle(x, y, r, n=20, rot=0.0):
    return [(x + r * math.cos(rot + TAU * i / n), y + r * math.sin(rot + TAU * i / n)) for i in range(n)]


# ---------------------------------------------------------------------------
# The paths. Each fills its catalog size exactly: 8 x 8, flat on the ground.
# ---------------------------------------------------------------------------

def path_dirt(s, rng):
    """Trodden earth between grassy edges."""
    k = s("Body")
    n, m = 16, 16
    def height(x, y):
        side = max(0.0, (abs(x) - 2.7) / 1.3)
        lump = 0.03 * math.sin(2.1 * x + 1.3) * math.cos(TAU * y / 8 * 2) + 0.02 * math.sin(TAU * y / 8 * 3 + x)
        return 0.17 + 0.07 * min(side, 1) + lump * (1 - min(side, 1))
    v = [[k.bm.verts.new((-4 + 8 * i / n, -4 + 8 * j / m, height(-4 + 8 * i / n, -4 + 8 * j / m))) for j in range(m + 1)] for i in range(n + 1)]
    idx = k.mi("earth")
    for i in range(n):
        for j in range(m):
            k.bm.faces.new((v[i][j], v[i + 1][j], v[i + 1][j + 1], v[i][j + 1])).material_index = idx
    k.box((8.0, 8.0, 0.1), (0, 0, 0.05), "earth", 0.0)
    for s_ in (-1, 1):                                             # a wavy strip of turf down each side
        inner = [(s_ * (3.12 + 0.22 * math.sin(TAU * t / 12 * 2 + s_) + 0.1 * math.sin(TAU * t / 12 * 3)), -4 + 8 * t / 12) for t in range(13)]
        for t in range(12):
            (x0, y0), (x1, y1) = inner[t], inner[t + 1]
            top, low = 0.3, 0.12
            lip = s_ * 0.12
            q = [(x0, y0, low), (x1, y1, low), (x1 + lip, y1, top), (x0 + lip, y0, top)]
            r = [(x0 + lip, y0, top), (x1 + lip, y1, top), (s_ * 4, y1, top - 0.02), (s_ * 4, y0, top - 0.02)]
            w = [(s_ * 4, y0, top - 0.02), (s_ * 4, y1, top - 0.02), (s_ * 4, y1, 0), (s_ * 4, y0, 0)]
            for f in (q, r, w):
                k.bm.faces.new([k.bm.verts.new(p) for p in f]).material_index = k.mi("turf")
        for t in range(15):
            y = -3.8 + 7.6 * t / 14
            blades(k, rng, s_ * rng.uniform(3.35, 3.85), y, 0.27, rng.choice(("turf_l", "turf", "moss")), 5, 0.13)
    for _ in range(12):
        pebble(k, rng, rng.uniform(-2.7, 2.7), rng.uniform(-3.7, 3.7), 0.16, rng.uniform(0.09, 0.17), rng.choice(("peb_a", "peb_b", "cob_a")))


def gravel(k, rng, half, h, count, sides=2):
    bed(k, "gravel", h * 0.74, half - 0.02)
    for s_ in (-1, 1):
        k.box((0.36, 2 * half, h), (s_ * (half - 0.18), 0, h / 2), "edge_wood_x", 0.05)
        if sides == 4:
            k.box((2 * half - 0.72, 0.36, h), (0, s_ * (half - 0.18), h / 2), "edge_wood", 0.05)
    for _ in range(count):
        e = half - 0.6
        pebble(k, rng, rng.uniform(-e, e), rng.uniform(-e, e) if sides == 4 else rng.uniform(-half + 0.25, half - 0.25), h * 0.7,
               rng.uniform(0.07, 0.13), rng.choice(("peb_a", "peb_b", "cob_b", "cob_a")))


def land_path_gravel(s, rng):
    gravel(s("Body"), rng, 4.0, 0.3, 46)


def land_gravel_yard(s, rng):
    gravel(s("Body"), rng, 8.0, 0.3, 90, 4)


def land_path_cobble(s, rng):
    """Rounded cobbles in worn rows, held in by a kerb."""
    k = s("Body")
    bed(k, "joint_sand", 0.2, 3.94)
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(5):
            w = 7.44 / 5
            k.box((w - 0.05, 0.5, 0.38), (-4.0 + 0.02 + w * (j + 0.5), -3.75, 0.19), rng.choice(("cob_b", "cob_d")), 0.07, M=M)
    rows = 8
    for r in range(rows):
        n = 8 if r % 2 else 7
        for c in range(n):
            w, h = 6.9 / n, 6.9 / rows
            x, y = -3.45 + w * (c + 0.5) + rng.uniform(-0.04, 0.04), -3.45 + h * (r + 0.5) + rng.uniform(-0.04, 0.04)
            a, b = w * rng.uniform(0.44, 0.48), h * rng.uniform(0.44, 0.48)
            poly = [(x + a * math.copysign(abs(math.cos(t)) ** 0.7, math.cos(t)), y + b * math.copysign(abs(math.sin(t)) ** 0.7, math.sin(t)))
                    for t in [TAU * (q + 0.5) / 8 for q in range(8)]]
            slab(k, poly, 0.12, rng.uniform(0.34, 0.4), rng.choice(("cob_a", "cob_a", "cob_b", "cob_c", "cob_d")), 0.1, 0.05)


def land_path_flagstone(s, rng):
    """Big slates sunk in turf."""
    k = s("Body")
    bed(k, "turf", 0.22)
    for poly in cells(rng, (-3.95, -3.95, 3.95, 3.95), 9, 4):
        p = rounded(inset(poly, 0.24), 0.16)
        slab(k, p, 0.1, rng.uniform(0.32, 0.36), rng.choice(("slab_a", "slab_b", "slab_c")), 0.06)


def land_path_boardwalk(s, rng):
    """Planks on joists, with a nail in each end."""
    k = s("Body")
    for x in (-3.1, 0.0, 3.1):
        k.box((0.5, 7.9, 0.5), (x, 0, 0.25), "edge_wood_x", 0.04)
    n = 9
    w = 8.0 / n
    for i in range(n):
        y = -4 + w * (i + 0.5)
        L = 8.0 - (0.0 if i in (0, n - 1) else rng.uniform(0.0, 0.22))
        k.box((L, w - 0.08, 0.28), (0, y, 0.645 + (0.0 if i in (0, 4, n - 1) else rng.uniform(-0.03, 0.0))), rng.choice(("board_a", "board_b", "board_c")), 0.05)
        for x in (-3.1, 3.1):
            for q in (-0.2, 0.2):
                k.cyl(0.055, 0.02, (x, y + q, 0.777), "crate_iron", sides=6)


def path_brick(s, rng):
    """Herringbone bricks inside a row laid the other way."""
    k = s("Body")
    bed(k, "joint_dark", 0.24, 3.94)
    keys = ("brick_a", "brick_a", "brick_b", "brick_c", "brick_d")
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(12):
            w = 7.2 / 12
            k.box((w - 0.06, 0.76, 0.36), (-4 + 0.01 + w * (j + 0.5), -3.61, 0.18), rng.choice(keys), 0.05, M=M)
    L, W, g = 1.44, 0.72, 0.035
    e = 3.18
    for i in range(-9, 10):                                        # an L of two bricks, repeated along the diagonal
        for j in range(-6, 7):
            ox, oy = i * W + j * 2 * W, i * W - j * 2 * W
            for box in ((ox, oy, ox + L, oy + W), (ox, oy + W, ox + W, oy + W + L)):
                p = clip_rect(rect(*box), -e, -e, e, e)
                if len(p) >= 3 and abs(area(p)) > 0.05:
                    slab(k, inset(p, g), 0.12, rng.uniform(0.325, 0.36), rng.choice(keys), 0.045)


def path_log(s, rng):
    """Slices of log set in bark, with moss between them."""
    k = s("Body")
    bed(k, "bark", 0.2)
    done = []
    for r in (1.22, 1.12, 1.05, 1.0, 0.95, 0.9, 0.82, 0.74, 0.66, 0.6, 0.58, 0.55, 0.52, 0.5, 0.48, 0.46, 0.44, 0.42, 0.4, 0.38, 0.36, 0.34, 0.32, 0.3, 0.3, 0.28, 0.28, 0.26, 0.26):
        for _ in range(4000):
            x, y = rng.uniform(-3.9 + r, 3.9 - r), rng.uniform(-3.9 + r, 3.9 - r)
            if all(math.dist((x, y), d[:2]) > r + d[2] + 0.07 for d in done):
                done.append((x, y, r))
                break
    for x, y, r in done:
        n = 14 if r > 0.6 else 10
        wob = [1 + 0.05 * math.sin(2 * TAU * i / n + x) + 0.03 * math.sin(3 * TAU * i / n + y) for i in range(n)]
        ring = lambda f, z: [(x + r * f * wob[i] * math.cos(TAU * i / n), y + r * f * wob[i] * math.sin(TAU * i / n), z) for i in range(n)]
        h = rng.uniform(0.33, 0.4)
        k.loft([ring(1.0, 0.1), ring(1.02, h - 0.05), ring(0.96, h), ring(0.88, h - 0.01)], "log_bark", caps=False)
        steps = [0.88, 0.7, 0.62, 0.42, 0.34, 0.14] if r > 0.6 else [0.88, 0.56, 0.42, 0.16]
        for i in range(len(steps) - 1):
            k.loft([ring(steps[i], h - 0.01), ring(steps[i + 1], h - 0.01)], ("log_l", "log_m")[i % 2], caps=False)
        k.bm.faces.new([k.bm.verts.new(p) for p in ring(steps[-1], h - 0.01)]).material_index = k.mi("log_d")
    for _ in range(26):
        x, y = rng.uniform(-3.8, 3.8), rng.uniform(-3.8, 3.8)
        if all(math.dist((x, y), d[:2]) > d[2] + 0.1 for d in done):
            blades(k, rng, x, y, 0.19, rng.choice(("moss", "turf_l")), 5, 0.17)


def path_mosaic(s, rng):
    """A sunflower laid in little tiles."""
    k = s("Body")
    bed(k, "grout", 0.27, 3.95)
    z = 0.14
    t = lambda poly, key, d=0.03: slab(k, inset(poly, d), z, rng.uniform(0.33, 0.36), key, 0.03)
    def ring(r0, r1, n, pick, rot=0.0):
        for i in range(n):
            a = rot + TAU * i / n
            t(sector(r0, r1, a, a + TAU / n, 2), pick(i))
    slab(k, circle(0, 0, 0.26, 8), z, 0.36, "tess_seed_l", 0.03)
    ring(0.28, 0.66, 8, lambda i: "tess_seed")
    ring(0.68, 1.06, 14, lambda i: ("tess_seed", "tess_seed_l")[i % 2], 0.2)
    petals = 12
    for i in range(petals):                                        # each petal is two halves, a gap of leaf and sky between
        a = TAU * i / petals
        w = TAU / petals * 0.5
        P = lambda r, q: (r * math.cos(a + q * w), r * math.sin(a + q * w))
        for q in (-1, 1):
            t([P(1.1, 0), P(1.1, 0.86 * q), P(1.75, 0.92 * q), P(1.75, 0)][::q], ("tess_amber", "tess_gold")[q > 0], 0.025)
            t([P(1.77, 0), P(1.77, 0.92 * q), P(2.3, 0.55 * q), P(2.72, 0)][::q], ("tess_gold", "tess_gold")[q > 0], 0.025)
        b = a + TAU / petals / 2
        Q = lambda r, q: (r * math.cos(b + q * w), r * math.sin(b + q * w))
        t([Q(1.98, 0), Q(2.42, 0.42), Q(2.84, 0.0), Q(2.42, -0.42)], "tess_leaf", 0.02)
    n = 24
    for i in range(n):                                             # sky up to a ring, blue corners, cream border
        t(sector(2.86, 3.12, TAU * i / n, TAU * (i + 1) / n, 2), ("tess_blue", "tess_sky")[i % 2])
    for i in range(24):
        a0, a1 = TAU * i / 24, TAU * (i + 1) / 24
        p = clip_rect([(3.15 * math.cos(a0), 3.15 * math.sin(a0)), (6 * math.cos(a0), 6 * math.sin(a0)), (6 * math.cos(a1), 6 * math.sin(a1)),
                       (3.15 * math.cos(a1), 3.15 * math.sin(a1))], -3.42, -3.42, 3.42, 3.42)
        p = tidy(p)
        if len(p) >= 3 and abs(area(p)) > 0.04:
            t(p, ("tess_sky", "tess_cream", "tess_sky")[i % 3])
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(12):
            w = 7.44 / 12
            k.box((w - 0.05, 0.5, 0.36), (-4 + 0.01 + w * (j + 0.5), -3.74, 0.18), "tess_blue" if j % 3 == 0 else "tess_cream", 0.04, M=M)


def fish(k, r, a, size, flip=1, spots=()):
    """A koi seen from above, swimming round the middle at distance r."""
    M = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r, 0, 0.14)) @ Matrix.Rotation(math.pi / 2 * flip, 4, "Z") @ Matrix.Scale(size, 4)
    prof = [(0.5, 0.0), (0.42, 0.1), (0.24, 0.155), (0.0, 0.15), (-0.24, 0.1), (-0.44, 0.045)]
    bend = lambda x: -0.18 * flip * x * x
    n = 8
    rings = [[M @ Vector((x, bend(x) + max(w, 0.004) * math.cos(TAU * i / n), 0.055 * (w / 0.155) ** 0.5 * math.sin(TAU * i / n))) for i in range(n)] for x, w in prof]
    for i in range(len(rings) - 1):
        k.loft(rings[i:i + 2], "koi_o" if i in spots else "koi_w", caps=False)
    def fin(pts, key):
        v = [k.bm.verts.new(M @ Vector((x, y + bend(x), z))) for x, y, z in pts]
        k.bm.faces.new(v).material_index = k.mi(key)
        w = [k.bm.verts.new(M @ Vector((x, y + bend(x), z - 0.01))) for x, y, z in pts]
        k.bm.faces.new(w[::-1]).material_index = k.mi(key)
    fin([(-0.42, 0.0, 0.03), (-0.72, 0.2, 0.03), (-0.62, 0.0, 0.03), (-0.72, -0.2, 0.03)], "koi_o")
    for q in (-1, 1):
        fin([(0.2, q * 0.14, 0.0), (0.02, q * 0.32, 0.0), (0.04, q * 0.13, 0.0)][::q], "koi_w")


def path_brook(s, rng):
    """Stepping stones across a brook, koi going round them and two lily pads."""
    k = s("Body")
    bed(k, "sandbed", 0.08)
    steps = [(0.45, -2.85, 1.05, 0.8), (-0.5, 0.0, 1.12, 0.92), (0.45, 2.85, 1.05, 0.8)]
    for i, (x, y, a, b) in enumerate(steps):
        n = 14
        poly = [(x + a * (1 + 0.06 * math.sin(3 * t + i)) * math.cos(t), y + b * (1 + 0.06 * math.cos(2 * t + i)) * math.sin(t)) for t in [TAU * q / n for q in range(n)]]
        slab(k, poly, 0.05, 0.4, ("wet_a", "wet_b", "wet_a")[i], 0.09)
    for s_ in (-1, 1):                                             # banks
        k.box((0.5, 8.0, 0.24), (s_ * 3.75, 0, 0.12), "turf", 0.03)
        y = -3.98
        while y < 3.5:
            L = min(rng.uniform(0.55, 1.0), 3.98 - y)
            w = rng.uniform(0.5, 0.72)
            poly = rounded(rect(s_ * 3.42 - w / 2, y, s_ * 3.42 + w / 2, y + L - 0.05), 0.24)
            slab(k, poly, 0.04, rng.uniform(0.32, 0.39), rng.choice(("cob_a", "cob_b", "cob_c", "moss")), 0.08, 0.03)
            y += L
        for t in range(9):
            blades(k, rng, s_ * 3.86, -3.7 + 7.4 * t / 8, 0.23, rng.choice(("turf_l", "moss")), 5, 0.16)
    for _ in range(14):
        pebble(k, rng, rng.uniform(-2.8, 2.8), rng.uniform(-3.7, 3.7), 0.07, rng.uniform(0.08, 0.15), rng.choice(("peb_a", "peb_b")))
    w = s("Water")
    sheet(w, rect(-3.3, -4, 3.3, 4), 0.25, "Water")
    fish(s("PathFish"), 1.9, 0.2, 1.0, 1, (0, 2, 4))
    fish(s("PathFish"), 1.95, 0.95, 0.72, 1, (1, 2))
    fish(s("PathFishB"), 2.35, 3.5, 0.85, -1, (1, 3))
    for i, (name, (x, y)) in enumerate(PADS.items()):
        p = s(name)
        n = 18
        r = 0.62 if i == 0 else 0.5
        gap = 0.32
        pts = [(x, y)] + [(x + r * math.cos(a), y + r * math.sin(a)) for a in [gap + (TAU - 2 * gap) * q / n + i * 2 for q in range(n + 1)]]
        big = [p.bm.verts.new((X, Y, 0.27 if j == 0 else 0.285)) for j, (X, Y) in enumerate(pts)]
        low = [p.bm.verts.new((X, Y, 0.255)) for X, Y in pts]
        for j in range(1, n + 1):
            p.bm.faces.new((big[0], big[j], big[j + 1])).material_index = p.mi("pad")
            p.bm.faces.new((low[j], low[j + 1], big[j + 1], big[j])).material_index = p.mi("pad_rim")
        if i == 0:
            for q in range(7):
                a = TAU * q / 7
                c = (x + 0.1 * math.cos(a), y + 0.1 * math.sin(a))
                tip = (x + 0.25 * math.cos(a), y + 0.25 * math.sin(a), 0.39)
                t = (-math.sin(a) * 0.07, math.cos(a) * 0.07)
                v = [p.bm.verts.new(P) for P in ((x, y, 0.29), (c[0] + t[0], c[1] + t[1], 0.33), tip, (c[0] - t[0], c[1] - t[1], 0.33))]
                p.bm.faces.new(v[::-1]).material_index = p.mi("lily")
                w2 = [p.bm.verts.new((P.co.x, P.co.y, P.co.z - 0.006)) for P in v]
                p.bm.faces.new(w2).material_index = p.mi("lily")
            p.lathe([(0.06, 0.29), (0.06, 0.35), (0.0, 0.37)], 6, "lily_heart", at=(x, y, 0), caps=False)


def cog(k, name, key, hub, z0, z1, spokes):
    teeth, (cx, cy), a0 = COGS[name]
    r = MODULE * teeth / 2
    out, root = r + 0.085, r - 0.1
    pts = []
    step = TAU / teeth
    for i in range(teeth):
        a = a0 + i * step
        for q, d in ((-0.31, root), (-0.17, out), (0.17, out), (0.31, root)):
            pts.append((cx + d * math.cos(a + q * step), cy + d * math.sin(a + q * step)))
    n = len(pts)
    rim = root - 0.16
    b = 0.03
    def shrink(f, z):
        return [(cx + (x - cx) * f, cy + (y - cy) * f, z) for x, y in pts]
    inner = lambda rr, z: [(cx + rr * math.cos(math.atan2(y - cy, x - cx)), cy + rr * math.sin(math.atan2(y - cy, x - cx)), z) for x, y in pts]
    k.loft([shrink(1, z0), shrink(1, z1 - b), shrink(1 - b / r, z1), inner(rim, z1), inner(rim - 0.03, z1 - b), inner(rim - 0.03, z0)], key, caps=False)
    for i in range(spokes):
        a = a0 + TAU * i / spokes
        k.beam((cx + 0.1 * math.cos(a), cy + 0.1 * math.sin(a), (z0 + z1) / 2 - 0.01), (cx + (rim + 0.02) * math.cos(a), cy + (rim + 0.02) * math.sin(a), (z0 + z1) / 2 - 0.01),
               0.17, z1 - z0 - 0.04, (0, 0, 1), key, 0.02)
    h = 0.3 * r
    k.lathe([(h, z0), (h, z1 + 0.0), (h * 0.8, z1 + 0.035), (h * 0.55, z1 + 0.035)], 16, "copper", at=(cx, cy, 0), caps=False)
    k.lathe([(h * 0.56, z1), (h * 0.5, z1 + 0.05), (0.0, z1 + 0.065)], 8, hub, at=(cx, cy, 0), caps=False)


def path_cogs(s, rng):
    """Golden bricks round a window onto turning cogs."""
    k = s("Body")
    bed(k, "clock_bed", 0.07, 3.94)
    R = 2.8
    n = 28
    keys = ("gold_a", "gold_a", "gold_b", "gold_c")
    k.lathe([(R, 0.05), (R, 0.34), (R + 0.06, 0.4), (R + 0.24, 0.4), (R + 0.3, 0.34), (R + 0.3, 0.05)], 40, "brass_l", caps=False)
    for i in range(8):                                             # studs on the ring
        a = TAU * (i + 0.5) / 8
        k.lathe([(0.075, 0.385), (0.0, 0.4)], 6, "gem_red", at=((R + 0.15) * math.cos(a), (R + 0.15) * math.sin(a), 0), caps=False)
    L, W = 1.0, 0.5                                                # running bond, cut round the window
    for r in range(16):
        for c in range(-1, 9):
            x0 = -4 + c * L + (0.5 if r % 2 else 0)
            y0 = -4 + r * W
            p = clip_rect(rect(x0, y0, x0 + L, y0 + W), -3.99, -3.99, 3.99, 3.99)
            if len(p) < 3:
                continue
            m = centre(p)
            d = math.hypot(*m)
            if min(math.hypot(*q) for q in p) < R + 0.32:
                if d < 1e-6 or max(math.hypot(*q) for q in p) < R + 0.42:
                    continue
                p = tidy(clip(p, -m[0] / d, -m[1] / d, -(R + 0.33)))
                if len(p) < 3 or abs(area(p)) < 0.03:
                    continue
            slab(k, inset(p, 0.025), 0.0, rng.uniform(0.34, 0.37), rng.choice(keys), 0.045)
    cog(s("PathCogA"), "PathCogA", "brass_l", "gem_red", 0.13, 0.27, 8)
    cog(s("PathCogB"), "PathCogB", "brass_m", "gem_red", 0.13, 0.27, 5)
    cog(s("PathCogC"), "PathCogC", "copper", "brass_l", 0.13, 0.27, 4)


def crate_path(s, rng):
    """The crate: planks and iron, a winding path on its sign and a cobbled lid."""
    k = s("CrateBody")
    H = 3.3
    k.box((3.5, 3.5, 0.2), (0, 0, 0.2), "crate_in", 0.0)
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(4):
            h = (H - 0.1) / 4
            k.box((3.5, 0.18, h - 0.04), (0, -1.76 + rng.uniform(-0.015, 0.015), 0.1 + h * (j + 0.5)), "crate_w", 0.04, M=M)
        k.box((3.4, 0.02, H - 0.3), (0, -1.64, H / 2), "crate_in", 0.0, M=M)
        k.box((0.46, 0.46, H), (-1.74, -1.74, H / 2), "crate_v", 0.07, M=M)
        for z in (0.24, H - 0.2):
            k.box((3.1, 0.2, 0.36), (0, -1.86, z), "crate_t" if i % 2 == 0 else "crate_v", 0.05, M=M)
        for z in (0.17, H - 0.34):                                # iron corners with rivets
            k.box((0.62, 0.62, 0.32), (-1.7, -1.7, z), "crate_iron", 0.05, M=M)
            for q in (0, 1):
                k.lathe([(0.06, 0.0), (0.04, 0.035), (0.0, 0.04)], 6, "brass_l", caps=False,
                        M=M @ (Matrix.Translation((-1.72, -2.005, z)) @ Matrix.Rotation(math.pi / 2, 4, "X") if q == 0
                               else Matrix.Translation((-2.005, -1.72, z)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")))
    for q in (-1, 1):                                             # rope handles
        k.tube([(q * 1.86, -0.62, 2.1), (q * 1.985, -0.5, 1.78), (q * 1.99, 0, 1.62), (q * 1.985, 0.5, 1.78), (q * 1.86, 0.62, 2.1)], 0.075, "rope", sides=7)
        for y in (-0.62, 0.62):
            k.box((0.12, 0.34, 0.34), (q * 1.89, y, 2.12), "crate_iron", 0.04)
    # the sign on the front: sky, sun, two hills and the path winding over them
    F = Matrix.Translation((0, -1.85, 1.66)) @ Matrix.Rotation(math.pi / 2, 4, "X")      # x right, y up, z out
    def plate(poly, z, key, d=0.03):
        slab(kf, poly, z - d, z, key, 0.012)
    kf = B.Kit("sign")
    R = 0.98
    disc = circle(0, 0, R, 32)
    kf.lathe([(R - 0.02, 0.0), (R + 0.16, 0.0), (R + 0.16, 0.08), (R + 0.1, 0.13), (R - 0.02, 0.13)], 32, "brass_l", closed=True)
    plate(disc, 0.045, "sign_sky", 0.045)
    plate(circle(0.42, 0.48, 0.24, 16), 0.06, "sign_sun")
    def below(f, inner=R - 0.015):
        xs = [-inner + 2 * inner * i / 24 for i in range(25)]
        top = [(x, min(f(x), math.sqrt(max(inner ** 2 - x * x, 0)))) for x in xs]
        low = [(x, -math.sqrt(max(inner ** 2 - x * x, 0))) for x in xs]
        return tidy(low + top[::-1], 1e-3)
    plate(below(lambda x: 0.12 + 0.16 * math.sin(2.2 * x + 2.4)), 0.075, "sign_hill2")
    plate(below(lambda x: -0.12 + 0.14 * math.sin(2.0 * x - 0.5)), 0.1, "sign_hill")
    way = [(-0.06, -0.96, 0.3), (0.2, -0.72, 0.25), (0.26, -0.5, 0.2), (0.02, -0.32, 0.155), (-0.2, -0.2, 0.12), (-0.14, -0.06, 0.085), (0.02, 0.06, 0.06), (0.05, 0.16, 0.035)]
    plate([(x + w, y) for x, y, w in way] + [(x - w, y) for x, y, w in way[::-1]], 0.125, "sign_path")
    me = bpy.data.meshes.new("tmp")
    kf.bm.to_mesh(me)
    me.transform(F)
    base = len(k.bm.faces)
    k.bm.from_mesh(me)
    k.bm.faces.ensure_lookup_table()
    for f in k.bm.faces[base:]:
        f.material_index = k.mi(kf.keys[f.material_index])
    bpy.data.meshes.remove(me)

    g = s("CrateGlow")
    sheet(g, rect(-1.62, -1.62, 1.62, 1.62), H - 0.35, "CrateGlow")

    lid = s("CrateLid")
    z = H + 0.01
    lid.box((3.96, 3.96, 0.26), (0, 0, z + 0.13), "crate_t", 0.06)
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        lid.box((3.6, 0.36, 0.2), (0.18, -1.8, z + 0.36), "crate_t" if i % 2 == 0 else "crate_v", 0.05, M=M)
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), z + 0.3, "turf")
    way = lambda y: 0.42 * math.sin(1.9 * y)
    stones = cells(random.Random(8), (-1.6, -1.6, 1.6, 1.6), 46, 3)
    for p in stones:
        cx, cy = centre(p)
        if abs(cx - way(cy)) < 0.62:
            slab(lid, rounded(inset(p, 0.03), 0.2), z + 0.28, z + rng.uniform(0.4, 0.44), rng.choice(("cob_a", "cob_b", "cob_c", "cob_d")), 0.05, 0.02)
        else:
            blades(lid, rng, cx, cy, z + 0.3, rng.choice(("turf_l", "moss")), 6, 0.24, z + 0.69)
    for x, y, c in ((-1.15, -0.9, "lily"), (1.2, 0.75, "tess_gold"), (-1.05, 1.1, "tess_cream"), (1.1, -1.2, "lily")):   # little flowers
        for q in range(5):
            a = TAU * q / 5
            lid.lathe([(0.075, 0.0), (0.06, 0.05), (0.0, 0.06)], 6, c, at=(x + 0.1 * math.cos(a), y + 0.1 * math.sin(a), z + 0.46), caps=False)
        lid.lathe([(0.06, 0.0), (0.0, 0.05)], 6, "lily_heart", at=(x, y, z + 0.5), caps=False)
        lid.cyl(0.03, 0.2, (x, y, z + 0.29), "turf", 5)
    for x in (-1.1, 1.1):                                         # hinges and a hasp
        lid.box((0.4, 0.5, 0.06), (x, 1.76, z + 0.485), "crate_iron", 0.02)
        lid.cyl(0.09, 0.4, (x - 0.2, 1.97 - 0.06, z), "crate_iron", 8, "X")
    lid.box((0.44, 0.1, 0.62), (0, -1.96 + 0.02, z + 0.0), "crate_iron", 0.03)
    lid.lathe([(0.1, 0.0), (0.1, 0.05), (0.0, 0.06)], 8, "brass_l", M=Matrix.Translation((0, -1.95, z - 0.14)) @ Matrix.Rotation(math.pi / 2, 4, "X"), caps=False)


STILL = {f.__name__: f for f in (path_dirt, land_path_gravel, land_gravel_yard, land_path_cobble, land_path_flagstone, land_path_boardwalk, path_brick, path_log, path_mosaic)}
MOVING = {f.__name__: f for f in (path_brook, path_cogs, crate_path)}
# Width, depth, height in the catalog; what is lower than this is fine, higher or wider is not.
SIZES = {n: (8, 8, 0.4) for n in list(STILL) + list(MOVING)}
SIZES.update(land_path_gravel=(8, 8, 0.3), land_gravel_yard=(16, 16, 0.3), land_path_boardwalk=(8, 8, 0.8), crate_path=(4.1, 4.1, 4))
# How much of the texture a model gets compared to its size.
WEIGHT = {"land_gravel_yard": 0.55, "crate_path": 1.5, "path_mosaic": 1.1}


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def model(name, fn):
    """{part: object} standing at the origin."""
    kits = {}
    def s(part):
        if part not in kits:
            kits[part] = B.Kit(part)
        return kits[part]
    plain = {n: ("solid", dict(c0=c, c1=c)) for n, c in NEON.items()}
    B.PAINTS.update(plain)
    fn(s, random.Random(name))
    out = {}
    for part, kit in kits.items():
        o = kit.to_object(part)
        flat = part in NEON
        if flat:                                                   # recalc may have turned a flat sheet over
            for p in o.data.polygons:
                if p.normal.z < 0:
                    p.flip()
        out[part] = o
    return out


def bake(objs, weights, name):
    import world1_packs as WP
    WP.SIZE, WP.DRAFT, WP.OUT = SIZE, DRAFT, OUT_DIR
    WP.bake(objs, weights, name)


def export():
    SA.clear_scene()
    os.makedirs(OUT_DIR, exist_ok=True)
    everything, x = [], 0.0
    sheets_ = {"paths_still": ([], []), "paths_moving": ([], [])}
    for name in sorted(list(STILL) + list(MOVING), key=lambda n: "Item_" + n):
        parts = model(name, STILL.get(name) or MOVING[name])
        w, d, h = SIZES[name]
        pts = [v.co for o in parts.values() for v in o.data.vertices]
        lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
        assert all(-e / 2 - 0.02 <= a and b <= e / 2 + 0.02 for a, b, e in zip(lo, hi, (w, d))) and lo[2] >= -1e-4 and hi[2] <= h + 0.02, (name, lo, hi)
        x += w / 2
        tris = {}
        for part, o in parts.items():
            tris[part] = SA.tri_count(o)
            j = Vector(JOINTS.get(part, (0, 0, 0)))
            o.data.transform(Matrix.Translation(-j))
            o.location = j + Vector((x, 0, 0))
            o.name = o.data.name = "Item_%s__%s" % (name, part)
            everything.append(o)
            if part in NEON:
                m = bpy.data.materials.new("plain_" + part)
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb(NEON[part])
                o.data.materials.clear()
                o.data.materials.append(m)
            else:
                objs, weights = sheets_["paths_moving" if name in MOVING else "paths_still"]
                objs.append(o)
                weights.append(WEIGHT.get(name, 1.0) * (1.5 if part.startswith(("PathFish", "PathPad")) else 1.0))
        x += w / 2 + GAP
        print("%-22s %6d triangles %s" % (name, sum(tris.values()), tris), flush=True)
    bpy.context.view_layer.update()
    for out, (objs, weights) in sheets_.items():
        bake(objs, weights, out + ("_draft" if DRAFT else ""))
    bpy.context.scene.name = "FarmPack_Paths"
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported %s: %.1f MB" % (OUT, os.path.getsize(OUT) / 1e6))


def check():
    """Reads the file back the way the game does."""
    d = open(OUT, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    at = {}
    for n in js["nodes"]:
        name, part = n["name"].split("__")
        mesh = js["meshes"][n["mesh"]]
        assert mesh["name"] == n["name"] and len(mesh["primitives"]) == 1, n["name"]
        tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
        assert tris < 20000, (n["name"], tris)
        textured = "baseColorTexture" in js["materials"][mesh["primitives"][0]["material"]].get("pbrMetallicRoughness", {})
        assert textured == (part not in NEON), n["name"]
        at.setdefault(name, n.get("translation", [0])[0])
    want = sorted("Item_" + n for n in SIZES)
    assert sorted(at, key=at.get) == want, at
    assert len(js["images"]) == 2
    print("CHECK ok: %d models, %d meshes, 2 textures" % (len(at), len(js["nodes"])))


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

def load(names, places, pose=None):
    """The models from the exported file at places, glowing and see-through like in the game."""
    bpy.ops.import_scene.gltf(filepath=OUT)
    keep = set()
    for o in list(bpy.context.scene.objects):
        if "__" not in o.name:
            continue
        name, part = o.name.split("__")
        name = name[5:]
        if name not in names:
            bpy.data.objects.remove(o)
            continue
        part = part.split(".")[0]
        j = Vector(JOINTS.get(part, (0, 0, 0)))
        X = Matrix.Identity(4)
        for q in (part, {"CrateGlow": "CrateBody"}.get(part)):
            if pose and q in pose:
                X = pose[q]
        bpy.context.view_layer.update()
        rot = o.matrix_world.to_3x3().to_4x4()
        copies = places[names.index(name)]
        for (x, y, yaw) in copies if isinstance(copies, list) else [copies]:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Translation(j) @ X @ rot
            keep.add(c)
        if part in NEON:
            m = o.data.materials[0]
            b = m.node_tree.nodes["Principled BSDF"]
            if part == "Water":
                b.inputs["Alpha"].default_value = 0.4
                b.inputs["Roughness"].default_value = 0.05
            else:
                b.inputs["Emission Color"].default_value = srgb(NEON[part])
                b.inputs["Emission Strength"].default_value = 1.6
        bpy.data.objects.remove(o)


def scene(res, samples=40):
    SA.clear_scene()
    SA.setup_preview_scene(res, 8 if DRAFT else samples)
    bpy.context.scene.render.threads = 4


def previews():
    order = ["path_dirt", "land_path_gravel", "land_path_cobble", "land_path_flagstone", "land_path_boardwalk", "path_brick", "path_log", "path_mosaic",
             "path_brook", "path_cogs"]
    scene((1800, 1240))
    spots = [((i % 4 - 1.5) * 9.4, -(i // 4) * 9.6, 0) for i in range(10)] + [(7, -19.6, math.radians(-24))]
    load(order + ["crate_path"], spots)
    SA.render(os.path.join(PREV, "paths_all.png"), (0, -52, 37), (0, -9.4, 0), 52)
    scene((1500, 700))
    load(["path_brook", "path_cogs", "crate_path"], [(-8.6, 0, 0), (0.2, 0, 0), (7.6, 0, math.radians(-24))])
    SA.render(os.path.join(PREV, "paths_moving.png"), (0, -21, 17), (-1, 0.2, 0.6), 38)


def main():
    if "--no-export" not in sys.argv:
        export()
        check()
    if "--no-preview" not in sys.argv:
        previews()


if __name__ == "__main__":
    main()
