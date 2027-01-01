"""What the packs of Diana's crates share: paths.py, garden.py, lights.py, water_crate.py (docs/CRATES.md).

A pack is one file to import, assets/Decor/FarmPack_<Name>.glb, with up to a few baked textures. Pack rules are those of
world1_packs.py: meshes named <Model>__<Part>, models in a row along +X in alphabetical order, fronts facing -Y,
1 m = 1 stud. A model is called Item_<catalog id> and fits in `size` in Config/Catalog.luau.

A part that moves is called after its joint and Pack.joints says where it turns; assets/animation/decor_rig.py reads that back
from the file and has the clips. Parts in Pack.plain get no texture: Models/DecorRig.luau gives them a material by name
(Water, Glass, Gem, else neon) and their colour.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

DRAFT = "--draft" in sys.argv
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if DRAFT and "--only" in sys.argv else None   # a few models, quickly
PREV = "/tmp/decor_draft" if DRAFT else SA.PREV
OUT_DIR = os.path.join(PREV, ONLY[0] if ONLY else "all") if DRAFT else os.path.join(SA.ROOT, "Decor")
SIZE = 1024 if DRAFT else 2048
GAP = 4.0
TAU = math.tau
srgb = SA.srgb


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
    "board_a": ("planks", dict(c0=(172, 112, 62), c1=(206, 148, 88), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "board_b": ("planks", dict(c0=(148, 94, 54), c1=(182, 124, 76), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "board_c": ("planks", dict(c0=(192, 134, 78), c1=(224, 170, 108), w=9.0, mode="y", gap=(100, 70, 48), grain=1.2)),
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
    "scale_a": sol((104, 6, 22), (164, 18, 34), 0.9), "scale_b": sol((128, 10, 26), (194, 34, 40), 0.9), "scale_c": sol((160, 22, 24), (222, 60, 34), 0.9),
    "scale_l": sol((226, 84, 30), (255, 150, 60), 1.2), "scale_rim": sol((226, 140, 24), (255, 202, 74), 1.0), "scale_bed": sol((40, 22, 30), (64, 38, 46), 1.0), "scale_under": sol((206, 60, 30), (222, 78, 38), 1.0),
    "beak": sol((240, 156, 40), (255, 190, 76), 1.4), "bead": sol((34, 28, 38), (54, 46, 58), 1.0),
    "blue_a": sol((44, 104, 186), (78, 146, 218), 1.2), "blue_b": sol((30, 78, 150), (56, 112, 186), 1.2), "breast": sol((238, 142, 82), (255, 184, 120), 1.2),
    "fluff": sol((244, 236, 222), (255, 252, 244), 1.2), "robin": sol((126, 96, 78), (160, 126, 102), 1.2), "robin_w": sol((98, 74, 62), (128, 100, 84), 1.2), "red_breast": sol((222, 74, 40), (248, 112, 62), 1.2),
    "canary": sol((250, 200, 50), (255, 226, 104), 1.2), "canary_w": sol((226, 164, 36), (246, 196, 68), 1.2),
    "lf_core": sol((44, 92, 40), (66, 118, 50), 0.8), "lf_a": sol((62, 126, 48), (92, 158, 62), 0.8), "lf_b": sol((82, 146, 56), (116, 178, 72), 0.8), "lf_c": sol((116, 178, 66), (156, 208, 88), 0.8),
    "ndl_core": sol((30, 76, 54), (46, 98, 64), 0.8), "ndl_a": sol((40, 104, 68), (64, 132, 82), 0.8), "ndl_b": sol((58, 124, 78), (88, 154, 92), 0.8), "ndl_c": sol((92, 154, 92), (128, 184, 108), 0.8),
    "gld_core": sol((214, 122, 26), (238, 152, 40), 0.8), "gld_a": sol((232, 142, 28), (250, 176, 46), 0.8), "gld_b": sol((246, 178, 44), (255, 210, 78), 0.8), "gld_c": sol((255, 214, 92), (255, 236, 150), 0.8), "gld_r": sol((212, 88, 30), (238, 122, 44), 0.8),
    "trunk": sol((108, 78, 58), (150, 112, 82), 1.1), "trunk_d": sol((82, 58, 46), (110, 80, 62), 1.1),
    "rose_r": sol((206, 30, 58), (238, 66, 84), 1.4), "rose_p": sol((240, 116, 152), (255, 166, 190), 1.4), "rose_w": sol((252, 226, 226), (255, 248, 244), 1.4),
    "gera": sol((222, 40, 44), (250, 84, 70), 1.4), "tulip_y": sol((250, 196, 46), (255, 224, 96), 1.4), "violet": sol((132, 84, 196), (170, 124, 226), 1.4), "sky_f": sol((96, 156, 230), (142, 194, 250), 1.4),
    "daisy": sol((250, 246, 236), (255, 255, 250), 1.4), "stem": sol((86, 146, 60), (116, 176, 76), 1.0),
    "pot": sol((196, 98, 58), (228, 136, 86), 1.2), "pot_d": sol((166, 78, 48), (194, 104, 66), 1.2), "glaze": sol((52, 128, 150), (92, 172, 186), 1.0), "dirt": sol((88, 60, 44), (120, 86, 60), 2.0),
    "white_w": sol((238, 234, 224), (255, 252, 246), 0.7), "bronze": sol((150, 98, 52), (200, 142, 82), 0.9), "patina": sol((92, 158, 136), (134, 194, 168), 1.2),
    "sand_s": sol((214, 200, 172), (240, 228, 204), 0.8), "grey_s": sol((158, 156, 168), (196, 194, 202), 0.8), "grey_d": sol((126, 126, 144), (160, 160, 176), 0.8),
    "sign_sky": sol((150, 204, 226), (198, 232, 242), 0.9), "sign_hill": sol((104, 168, 74), (148, 202, 92), 0.9),
    "sign_hill2": sol((82, 142, 66), (116, 176, 82), 0.9), "sign_path": sol((226, 194, 140), (246, 222, 174), 0.9),
    "sign_sun": sol((250, 196, 66), (255, 224, 116), 0.9),
})
FLAT = dict(ao_dist=0.35, ao_amt=0.55, edge_amt=0.28, top=0.06, edge_r=0.05)
for _k in list(B.PAINTS):
    if _k.split("_")[0] in ("cob", "slab", "brick", "tess", "wet", "gold", "log", "peb"):
        B.FINISH[_k] = FLAT
for _k in ("scale_a", "scale_b", "scale_c", "scale_l", "scale_rim"):
    B.FINISH[_k] = dict(ao_dist=0.25, ao_amt=0.5, edge_amt=0.15, top=0.0)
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


def bed(k, key, h, half=4.0, half_y=None):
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
    n = 8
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
# Leaves and flowers
# ---------------------------------------------------------------------------

def soft_layer(k):
    """Where a vertex says which way it should look, so that a coat of leaves is lit like the shape under it."""
    lay = k.bm.verts.layers.float_vector
    return lay.get("soft") or lay.new("soft")


def faces_of(k, start):
    k.bm.faces.ensure_lookup_table()
    return list(k.bm.faces)[start:]


def scatter(rng, faces, spacing, keep=None):
    """[(point, normal)] spread evenly over faces."""
    tris = []
    for f in faces:
        f.normal_update()
        v = [q.co.copy() for q in f.verts]
        c = sum(v, Vector()) / len(v)
        for i in range(1, len(v) - 1):
            a = (v[i] - v[0]).cross(v[i + 1] - v[0]).length / 2
            if a > 1e-5:
                tris.append((a, v[0], v[i], v[i + 1], f.normal.copy(), c))
    total = sum(t[0] for t in tris)
    out, grid, acc = [], {}, []
    s = 0.0
    for t in tris:
        s += t[0]
        acc.append(s)
    import bisect
    cell = lambda p: (math.floor(p.x / spacing), math.floor(p.y / spacing), math.floor(p.z / spacing))
    for _ in range(int(total / spacing ** 2 * 6)):
        t = tris[min(bisect.bisect(acc, rng.uniform(0, total)), len(tris) - 1)]
        a, b = rng.random(), rng.random()
        if a + b > 1:
            a, b = 1 - a, 1 - b
        p = t[1] + (t[2] - t[1]) * a + (t[3] - t[1]) * b
        if keep and not keep(p, t[4]):
            continue
        g = cell(p)
        if any((q - p).length < spacing for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for q in grid.get((g[0] + dx, g[1] + dy, g[2] + dz), ())):
            continue
        grid.setdefault(g, []).append(p)
        out.append((p, t[4]))
    return out


LIGHTER = {"lf_a": "lf_b", "lf_b": "lf_c", "ndl_a": "ndl_b", "ndl_b": "ndl_c", "gld_r": "gld_a", "gld_a": "gld_b", "gld_b": "gld_c"}      # the sunny half of a leaf


def leaf(k, p, n, down, length, width, key, lift=0.35, fold=0.18):
    """One folded leaf lying on a surface like a tile: rooted at p, pointing `down`, its tip off the surface."""
    lay = soft_layer(k)
    d = (down - n * down.dot(n))
    d = d.normalized() if d.length > 1e-3 else n.orthogonal().normalized()
    d = (d + n * lift).normalized()
    side = d.cross(n).normalized()
    up = side.cross(d).normalized()
    if up.dot(n) < 0:
        up = -up
    # a pointed oval in two halves, one a shade lighter, folded along a rib that bends down to the tip
    rib, left, right = [], [], []
    shape = ((0.0, 0.0), (0.22, 0.85), (0.6, 0.45), (1.0, 0.0)) if key.startswith("ndl") else ((0.0, 0.0), (0.3, 1.0), (0.7, 0.74), (1.0, 0.0))      # needles taper
    for t, w in shape:
        q = p + d * length * t - up * length * 0.16 * t * t
        rib.append(k.bm.verts.new(q + up * width * fold * (1 - t) * (1.0 if w else 0.0)))
        if w:
            left.append(k.bm.verts.new(q + side * width * w / 2))
            right.append(k.bm.verts.new(q - side * width * w / 2))
    for q in rib + left + right:
        q[lay] = n
    dark, light = k.mi(key), k.mi(LIGHTER.get(key, key))
    for edge, idx in ((left, dark), (right, light)):
        for f in ((rib[0], edge[0], rib[1]), (rib[1], edge[0], edge[1], rib[2]), (rib[2], edge[1], rib[3])):
            k.bm.faces.new(f).material_index = idx


def hem(k, start, spacing, keep=None):
    """[(point, normal)] along the sharp edges, where a coat would otherwise show what is under it."""
    out = []
    faces = set(faces_of(k, start))
    for e in {e for f in faces for e in f.edges}:
        if len(e.link_faces) == 2 and all(f in faces for f in e.link_faces) and e.calc_face_angle() > 0.6:
            n = (e.link_faces[0].normal + e.link_faces[1].normal).normalized()
            a, b = (v.co.copy() for v in e.verts)
            count = max(1, round((b - a).length / spacing / 0.8))
            for i in range(count):
                p = a + (b - a) * ((i + 0.5) / count)
                if n.z > -0.3 and (not keep or keep(p, n)):
                    out.append((p, n))
    return out


def coat(k, rng, start, keys, spacing=0.42, length=0.62, width=0.42, lift=0.35, keep=None, up=0.0, lit=None, soft=None):
    """Leaves all over what was built since face number `start`. lit: the key for leaves that face the sky.
    soft: a point that the light should round the whole shape about, instead of each face for itself."""
    spacing, length, width = spacing * 0.74, length * 1.15, width * 1.25
    bmesh.ops.recalc_face_normals(k.bm, faces=faces_of(k, start))
    spots = scatter(rng, faces_of(k, start), spacing, keep or (lambda p, n: n.z > -0.6))
    spots += hem(k, start, spacing, keep)
    lay = soft_layer(k)
    for p, n in spots:
        a = rng.uniform(-0.9, 0.9)
        down = Vector((math.sin(a) * 0.8 + rng.uniform(-0.2, 0.2), math.cos(a * 3) * 0.3 * rng.uniform(-1, 1), up - 1 if abs(n.z) < 0.85 else 0.0))
        if abs(n.z) >= 0.85:
            t = rng.uniform(0, TAU)
            down = Vector((math.cos(t), math.sin(t), 0))
        s = rng.uniform(0.82, 1.18)
        key = lit if lit and n.z > 0.45 and rng.random() < 0.6 else rng.choice(keys)
        m = len(k.bm.verts)
        leaf(k, p - n * 0.03, n, down, length * s, width * s, key, lift * rng.uniform(0.6, 1.3))
        if soft is not None:
            k.bm.verts.ensure_lookup_table()
            q = (p - Vector(soft)).normalized()
            for v in list(k.bm.verts)[m:]:
                v[lay] = q
    return spots


def bloom(k, p, n, r, key, heart="lily_heart", petals=5, cup=0.35, turn=0.0):
    """A flower looking along n."""
    lay = soft_layer(k)
    n = Vector(n).normalized()
    a = n.orthogonal().normalized()
    b = n.cross(a)
    p = Vector(p)
    c = k.bm.verts.new(p)
    c[lay] = n
    idx = k.mi(key)
    for i in range(petals):
        t = turn + TAU * i / petals
        w = TAU / petals * 0.46
        q = lambda ang, rad, h: p + (a * math.cos(ang) + b * math.sin(ang)) * rad + n * h
        v = [k.bm.verts.new(x) for x in (q(t - w, r * 0.62, r * cup * 0.7), q(t - w * 0.45, r, r * cup), q(t + w * 0.45, r, r * cup), q(t + w, r * 0.62, r * cup * 0.7))]
        for x in v:
            x[lay] = n
        for f in ((c, v[0], v[1]), (c, v[1], v[2]), (c, v[2], v[3])):
            k.bm.faces.new(f).material_index = idx
    if heart:
        h = k.mi(heart)
        top = k.bm.verts.new(p + n * r * 0.42)
        ring = [k.bm.verts.new(p + (a * math.cos(TAU * i / 5) + b * math.sin(TAU * i / 5)) * r * 0.3 + n * r * 0.16) for i in range(5)]
        for x in ring + [top]:
            x[lay] = n
        for i in range(5):
            k.bm.faces.new((ring[i], ring[(i + 1) % 5], top)).material_index = h


def rose(k, p, n, r, key, inner):
    """A full, round rose: two rings of petals round a bud."""
    bloom(k, p, n, r, key, None, 5, 0.45)
    bloom(k, Vector(p) + Vector(n).normalized() * r * 0.12, n, r * 0.68, inner, None, 5, 0.75, 0.6)
    bloom(k, Vector(p) + Vector(n).normalized() * r * 0.26, n, r * 0.4, key, None, 4, 1.1, 0.2)


def ball(k, at, r, key, sides=10, rings=6, squash=1.0, M=None, wob=None):
    """A round lump. wob(direction) scales it."""
    out = []
    for i in range(rings + 1):
        t = math.pi * i / rings
        out.append((max(math.sin(t), 0.0) * r, -math.cos(t) * r * squash))
    out[0], out[-1] = (0.0, -r * squash), (0.0, r * squash)
    vs = k.lathe(out, sides, key, at=at, M=M, caps=False)
    if wob:
        c = Vector(at)
        for v in vs:
            d = (v.co - c)
            v.co = c + d * wob(d.normalized())
    return vs


def fin(k, pts, key, thick=0.012):
    """A thin flat piece seen from both sides."""
    lay = soft_layer(k)
    P = [Vector(p) for p in pts]
    n = Vector()
    for i in range(1, len(P) - 1):
        n += (P[i] - P[0]).cross(P[i + 1] - P[0])
    n.normalize()
    for s, q in ((1, P), (-1, P[::-1])):
        v = [k.bm.verts.new(p + n * s * thick / 2) for p in q]
        for x in v:
            x[lay] = n * s
        k.bm.faces.new(v).material_index = k.mi(key)


def moved(k, M, build):
    """What build(k) adds to k, moved by M."""
    before = set(k.bm.verts)
    build(k)
    new = [v for v in k.bm.verts if v not in before]
    lay = k.bm.verts.layers.float_vector.get("soft")
    R = M.to_3x3()
    for v in new:
        v.co = M @ v.co
        if lay:
            v[lay] = (R @ v[lay]).normalized() if v[lay].length > 0.5 else v[lay]


def bird(s, name, M, back, belly, wing, beak="beak", spread=False, cap=None):
    """A small round bird looking along -Y, 1 long, standing at the origin of M. Wings go on the parts <name>L and <name>R when
    they are spread to flap; folded ones stay on the body."""
    def body(k):
        prof = [(-0.42, 0.40, 0.06), (-0.34, 0.42, 0.17), (-0.2, 0.40, 0.235), (0.0, 0.34, 0.25), (0.2, 0.31, 0.19), (0.38, 0.32, 0.09), (0.5, 0.34, 0.05)]
        n = 10
        def rings(shift, f):
            return [[(f * r * math.cos(TAU * i / n), y, z + f * r * math.sin(TAU * i / n)) for i in range(n)] for y, z, r in shift]
        k.loft(rings(prof, 1.0), back)
        ball(k, (0, -0.05, 0.27), 0.215, belly, 10, 6, 0.9)
        ball(k, (0, -0.30, 0.55), 0.2, cap or back, 10, 6)
        ball(k, (0, -0.36, 0.49), 0.155, belly, 8, 5)
        for q in (-1, 1):
            ball(k, (q * 0.13, -0.45, 0.59), 0.036, "bead", 6, 4)
        k.lathe([(0.055, 0.0), (0.035, 0.09), (0.0, 0.17)], 6, beak, M=Matrix.Translation((0, -0.47, 0.54)) @ Matrix.Rotation(math.pi / 2, 4, "X"), caps=False)
        for q in (-1, 0, 1):
            fin(k, [(q * 0.05 - 0.035, 0.42, 0.34), (q * 0.05 + 0.035, 0.42, 0.34), (q * 0.12 + 0.06, 0.86, 0.36), (q * 0.12 - 0.06, 0.86, 0.36)], wing, 0.02)
        for q in (-1, 1):
            k.tube([(q * 0.08, 0.0, 0.12), (q * 0.08, -0.02, 0.0)], 0.018, beak, 4)
            for t in (-0.05, 0.0, 0.05):
                k.tube([(q * 0.08, -0.02, 0.012), (q * 0.08 + t, -0.12, 0.012)], 0.014, beak, 4)
        if not spread:
            for q in (-1, 1):
                k.loft([[(q * x, y + 0.02, z) for y, z in ((-0.18, 0.42), (-0.08, 0.5), (0.18, 0.44), (0.44, 0.33), (0.1, 0.27), (-0.12, 0.3))] for x in (0.2, 0.262)], wing)
    moved(s(name), M, body)
    if spread:
        for q, side in ((-1, "L"), (1, "R")):
            def wings(k):
                for z, key, f in ((0.0, wing, 1.0), (0.012, back, 0.62)):
                    fin(k, [(q * 0.15, -0.16, 0.44 + z), (q * 0.45 * f + q * 0.1, -0.24 * f, 0.46 + z), (q * 0.98 * f, -0.02, 0.46 + z), (q * 0.8 * f, 0.16 * f, 0.45 + z), (q * 0.42 * f, 0.25 * f, 0.44 + z), (q * 0.15, 0.2, 0.43 + z)], key, 0.02)
            moved(s(name + side), M, wings)


def butterfly(s, name, M, key, light):
    """A butterfly looking along -Y, wings on <name>L and <name>R, about 1 across."""
    def body(k):
        k.tube([(0, 0.26, 0), (0, 0.0, 0.0), (0, -0.16, 0.01), (0, -0.25, 0.02)], [0.018, 0.04, 0.045, 0.02], "bead", 6)
        for q in (-1, 1):
            k.tube([(q * 0.015, -0.22, 0.03), (q * 0.08, -0.38, 0.09)], 0.008, "bead", 4)
    moved(s(name), M, body)
    for q, side in ((-1, "L"), (1, "R")):
        def wing(k):
            up = [(0.02, -0.1), (0.2, -0.36), (0.44, -0.42), (0.52, -0.26), (0.4, -0.02), (0.02, 0.02)]
            low = [(0.02, 0.0), (0.34, 0.02), (0.4, 0.18), (0.26, 0.38), (0.12, 0.3), (0.02, 0.1)]
            for pts in (up, low):
                cx, cy = sum(p[0] for p in pts) / 6, sum(p[1] for p in pts) / 6
                fin(k, [(q * x, y, 0.0) for x, y in pts], "bead", 0.01)
                fin(k, [(q * (cx + (x - cx) * 0.86), cy + (y - cy) * 0.86, 0.0) for x, y in pts], key, 0.022)
                fin(k, [(q * (cx + (x - cx) * 0.42), cy + (y - cy) * 0.42, 0.0) for x, y in pts], light, 0.034)
        moved(s(name + side), M, wing)


def path_at(pts, t):
    """A point on a smooth line through pts, t from 0 to 1."""
    n = len(pts) - 1
    x = min(max(t, 0), 1) * n
    i = min(int(x), n - 1)
    f = x - i
    P = [Vector(pts[max(i - 1, 0)]), Vector(pts[i]), Vector(pts[i + 1]), Vector(pts[min(i + 2, n)])]
    return 0.5 * ((2 * P[1]) + (P[2] - P[0]) * f + (2 * P[0] - 5 * P[1] + 4 * P[2] - P[3]) * f * f + (3 * P[1] - 3 * P[2] + P[3] - P[0]) * f ** 3)


def curve(pts, n):
    return [path_at(pts, i / (n - 1)) for i in range(n)]


# ---------------------------------------------------------------------------
# The crate every pack comes in
# ---------------------------------------------------------------------------

def crate(s, rng, sign, top, wood=("crate_w", "crate_v", "crate_t"), iron="crate_iron", trim="brass_l"):
    """A crate, 4 x 4 x 4. sign(plate, disc, below) paints the round sign on its front (x right, y up, radius 0.98) and
    top(lid, z, rng) fills the tray on its lid, 3.26 wide with its floor at z + 0.3 and room up to 4."""
    crate_w, crate_v, crate_t = wood
    k = s("CrateBody")
    H = 3.3
    k.box((3.5, 3.5, 0.2), (0, 0, 0.2), "crate_in", 0.0)
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(4):
            h = (H - 0.1) / 4
            k.box((3.5, 0.18, h - 0.04), (0, -1.76 + rng.uniform(-0.015, 0.015), 0.1 + h * (j + 0.5)), crate_w, 0.04, M=M)
        k.box((3.4, 0.02, H - 0.3), (0, -1.64, H / 2), "crate_in", 0.0, M=M)
        k.box((0.46, 0.46, H), (-1.74, -1.74, H / 2), crate_v, 0.07, M=M)
        for z in (0.24, H - 0.2):
            k.box((3.1, 0.2, 0.36), (0, -1.86, z), crate_t if i % 2 == 0 else crate_v, 0.05, M=M)
        for z in (0.17, H - 0.34):                                # iron corners with rivets
            k.box((0.62, 0.62, 0.32), (-1.7, -1.7, z), iron, 0.05, M=M)
            for q in (0, 1):
                k.lathe([(0.06, 0.0), (0.04, 0.035), (0.0, 0.04)], 6, trim, caps=False,
                        M=M @ (Matrix.Translation((-1.72, -2.005, z)) @ Matrix.Rotation(math.pi / 2, 4, "X") if q == 0
                               else Matrix.Translation((-2.005, -1.72, z)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")))
    for q in (-1, 1):                                             # rope handles
        k.tube([(q * 1.86, -0.62, 2.1), (q * 1.985, -0.5, 1.78), (q * 1.99, 0, 1.62), (q * 1.985, 0.5, 1.78), (q * 1.86, 0.62, 2.1)], 0.075, "rope", sides=7)
        for y in (-0.62, 0.62):
            k.box((0.12, 0.34, 0.34), (q * 1.89, y, 2.12), iron, 0.04)
    # the sign on the front
    F = Matrix.Translation((0, -1.85, 1.66)) @ Matrix.Rotation(math.pi / 2, 4, "X")      # x right, y up, z out
    def plate(poly, z, key, d=0.03):
        slab(kf, poly, z - d, z, key, 0.012)
    kf = B.Kit("sign")
    R = 0.98
    disc = circle(0, 0, R, 32)
    kf.lathe([(R - 0.02, 0.0), (R + 0.16, 0.0), (R + 0.16, 0.08), (R + 0.1, 0.13), (R - 0.02, 0.13)], 32, trim, closed=True)
    def below(f, inner=R - 0.015):
        xs = [-inner + 2 * inner * i / 24 for i in range(25)]
        top = [(x, min(f(x), math.sqrt(max(inner ** 2 - x * x, 0)))) for x in xs]
        low = [(x, -math.sqrt(max(inner ** 2 - x * x, 0))) for x in xs]
        return tidy(low + top[::-1], 1e-3)
    sign(plate, disc, below)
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
    lid.box((3.96, 3.96, 0.26), (0, 0, z + 0.13), crate_t, 0.06)
    for i in range(4):
        M = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        lid.box((3.6, 0.36, 0.2), (0.18, -1.8, z + 0.36), crate_t if i % 2 == 0 else crate_v, 0.05, M=M)
    top(lid, z, rng)
    for x in (-1.1, 1.1):                                         # hinges and a hasp
        lid.box((0.4, 0.5, 0.06), (x, 1.76, z + 0.485), iron, 0.02)
        lid.cyl(0.09, 0.4, (x - 0.2, 1.97 - 0.06, z), iron, 8, "X")
    lid.box((0.44, 0.1, 0.62), (0, -1.96 + 0.02, z + 0.0), iron, 0.03)
    lid.lathe([(0.1, 0.0), (0.1, 0.05), (0.0, 0.06)], 8, trim, M=Matrix.Translation((0, -1.95, z - 0.14)) @ Matrix.Rotation(math.pi / 2, 4, "X"), caps=False)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def face_up(me):
    """Turns every loose piece of a mesh so that it looks up."""
    bm = bmesh.new()
    bm.from_mesh(me)
    left = set(bm.faces)
    while left:
        piece, todo = [], [left.pop()]
        while todo:
            f = todo.pop()
            piece.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in left:
                        left.remove(g)
                        todo.append(g)
        if sum(f.normal.z * f.calc_area() for f in piece) < 0:
            bmesh.ops.reverse_faces(bm, faces=piece)
    bm.to_mesh(me)
    bm.free()


class RoundKit(B.Kit):
    """A Kit that gives whatever is meant to look round more sides than its model script asks for."""
    more = 1.0

    def _sides(self, n):
        return n if n < 5 else min(max(n, round(n * self.more)), 40)

    def tube(self, pts, radius, key, sides=6, caps=True, square=False, closed=False):
        super().tube(pts, radius, key, sides if square else self._sides(sides), caps, square, closed)

    def lathe(self, prof, sides, key, at=(0, 0, 0), closed=False, rot=0.0, **rest):
        return super().lathe(prof, sides if rot else self._sides(sides), key, at, closed, rot, **rest)      # turned to a side: meant to have corners


class Pack:
    """sheets: {texture name: {item id: function(s, rng)}}, where s(part) is the Kit of one part.
    sizes: {id: (width, depth, height)}, the most a model may take up. joints: {part: (x, y, z)}.
    plain: {part: colour}. weight: {id or part: share of the texture compared to its size}."""

    def __init__(self, name, sheets, sizes, joints, plain, weight=None, loose=(), hang=None, more=1.0, ready=None, pictures=None,
                 prefix="Item_", folder="Decor", gap=None, sink=None):
        self.name, self.sheets, self.sizes, self.joints, self.plain, self.weight = name, sheets, sizes, joints, plain, weight or {}
        self.sink = sink or {}                                     # {item: studs it reaches into the ground}. Its ground is z = 0 all the same, and joints are given from there
        self.repeats = []                                          # (object, copies, body): see s.repeat below
        self.ready = ready or {}                                   # {item: {part: function(where)}} of meshes that bring their own pictures (woods.py)
        self.pictures = pictures                                   # how many the file has, when it isn't one per sheet and two per ready part
        self.more = more                                           # sides of round things, compared to what the script asks
        self.hang = hang or {}                                     # {part: the joint it follows}, for the previews
        self.loose = set(loose)                                    # parts that may stand outside the item (a bird on its way)
        self.prefix = prefix                                       # five letters: what a model's name begins with, which says where the game puts it
        self.gap = gap                                             # texels between the pieces on the texture; more than 2 keeps slim pieces clear of their neighbours' colour
        self.dir = OUT_DIR if DRAFT else os.path.join(SA.ROOT, folder)
        self.out = os.path.join(self.dir, "FarmPack_%s.glb" % name)
        self.fns = {i: f for fns in sheets.values() for i, f in fns.items()}
        assert set(self.fns) == set(sizes), set(self.fns) ^ set(sizes)
        if ONLY:
            self.fns = {i: f for i, f in self.fns.items() if i in ONLY}
            self.sizes = {i: v for i, v in sizes.items() if i in ONLY}
            self.sheets = {n: fns for n, fns in sheets.items() if set(fns) & set(ONLY)}

    def at(self, part):
        return Vector(self.joints.get(part, (0, 0, 0)))

    def model(self, name):
        """{part: object} standing at the origin, its lowest point at z = 0.
        s.repeat(part, copies, tag) is a Kit whose shapes stand at each of the matrices in copies and share one place on the texture.
        The last copy is the one that gets painted, so put one from the middle there."""
        kits, copied = {}, {}                                      # copied: {(part, tag): (Kit, copies)}
        def s(part):
            if part not in kits:
                kits[part] = RoundKit(part)
                kits[part].more = self.more
            return kits[part]
        def repeat(part, copies, tag=""):
            s(part)
            if (part, tag) not in copied:
                copied[part, tag] = (RoundKit(part + "+" + tag), copies)
                copied[part, tag][0].more = self.more
            return copied[part, tag][0]
        s.repeat = repeat
        B.PAINTS.update({n: ("solid", dict(c0=c, c1=c)) for n, c in self.plain.items()})
        self.fns[name](s, random.Random(name))
        out = {}
        for part, kit in kits.items():
            soft = kit.bm.verts.layers.float_vector.get("soft")
            o = kit.to_object(part)
            me = o.data
            if part.startswith("Water") or part.startswith("CrateGlow"):
                for p in me.polygons:                              # recalc may have turned a flat sheet over
                    if abs(p.normal.z) > 0.9 and p.normal.z < 0:
                        p.flip()
            for p in me.polygons:                                  # the same: an underside has to look down, or nobody sees it
                if p.normal.z > 0.5 and me.materials and "scale_under" in me.materials[p.material_index].name:
                    p.flip()
            if soft is not None:
                want = [Vector(d.vector) for d in me.attributes["soft"].data]
                for p in me.polygons:
                    n = want[p.vertices[0]]
                    if n.length > 0.5 and p.normal.dot(n) < 0:
                        p.flip()
                me.update()
                normals = [Vector(c.vector) for c in me.corner_normals]
                for i, l in enumerate(me.loops):
                    if want[l.vertex_index].length > 0.5:
                        normals[i] = (want[l.vertex_index] * 0.8 + normals[i] * 0.35).normalized()
                me.normals_split_custom_set(normals)
                me.attributes.remove(me.attributes["soft"])
            out[part] = o
        for part, make in self.ready.get(name, {}).items():
            out[part] = make(os.path.join(OUT_DIR if DRAFT else SA.TEX if hasattr(SA, "TEX") else OUT_DIR, "%s_%s" % (name, part)))
        up = Matrix.Translation((0, 0, self.sink.get(name, 0.0)))
        for o in out.values():
            o.data.transform(up)
        self.copied = []                                           # (part, object, copies)
        for (part, tag), (kit, copies) in copied.items():
            o = kit.to_object(part + "+" + tag)
            o.data.transform(up)
            self.copied.append((part, o, [up @ M @ up.inverted() for M in copies]))
        if name in self.sink:                                      # what lies in the ground has no underside: everything looks up
            for o in [o for part, o in out.items() if part not in self.joints] + [c[1] for c in self.copied]:
                face_up(o.data)
        return out

    def join_copies(self, objs):
        """After unwrapping: puts every copy where it belongs and joins it to its part."""
        for o, copies, body in self.repeats:
            if o not in objs:
                continue
            uvs = o.data.uv_layers.active.data                     # a copy ends in the middle of another one: keep its rim off the neighbours on the texture
            mid = sum((Vector(d.uv) for d in uvs), Vector((0, 0))) / len(uvs)
            wide = max(max(abs(d.uv[i] - mid[i]) for d in uvs) for i in range(2))
            if len(o.data.polygons) <= 2:
                for d in uvs:
                    d.uv = mid + (Vector(d.uv) - mid) * (1 - 2 / SIZE / wide)
            bm = bmesh.new()
            for M in copies:
                me = o.data.copy()
                me.transform(M)
                bm.from_mesh(me)
                bpy.data.meshes.remove(me)
            bm.to_mesh(o.data)
            bm.free()
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            body.select_set(True)
            bpy.context.view_layer.objects.active = body
            objs = [q for q in objs if q is not o]
            bpy.ops.object.join()
        return objs

    def export(self):
        SA.clear_scene()
        os.makedirs(self.dir, exist_ok=True)
        everything, x = [], 0.0
        sheets_ = {n: ([], []) for n in self.sheets}
        for name in sorted(self.fns, key=lambda n: self.prefix + n):
            parts = self.model(name)
            w, d, h = self.sizes[name]
            verts = [v for q, o in parts.items() if q not in self.loose for v in o.data.vertices]
            pts = [v.co for v in verts]
            for _, o, copies in self.copied:
                pts += [M @ v.co for v in o.data.vertices for M in copies]
            lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
            box = ((-w / 2, w / 2), (-d / 2, d / 2), (0, h))
            if all(a > e[0] - 0.3 and b < e[1] + 0.3 for a, b, e in zip(lo, hi, box)):
                for v in verts:                                    # a leaf tip that sticks out is bent back in
                    v.co = [min(max(c, e[0]), e[1]) for c, e in zip(v.co, box)]
            lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
            assert all(-e / 2 - 0.02 <= a and b <= e / 2 + 0.02 for a, b, e in zip(lo, hi, (w, d))) and lo[2] >= -1e-4 and hi[2] <= h + 0.02, (name, lo, hi)
            x += w / 2
            tris = {}
            for part, o in parts.items():
                tris[part] = SA.tri_count(o)
                tris[part] += sum(SA.tri_count(c) * len(copies) for q, c, copies in self.copied if q == part)
                j = self.at(part)
                o.data.transform(Matrix.Translation(-j))
                o.location = j + Vector((x, 0, 0))
                o.name = o.data.name = "%s%s__%s" % (self.prefix, name, part)
                everything.append(o)
                if part in self.plain:
                    m = bpy.data.materials.new("plain_" + part)
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb(self.plain[part])
                    o.data.materials.clear()
                    o.data.materials.append(m)
                elif part not in self.ready.get(name, {}):
                    objs, weights = sheets_[next(n for n, fns in self.sheets.items() if name in fns)]
                    objs.append(o)
                    weights.append(self.weight.get(name, 1.0) * self.weight.get(part, 1.0))
                    for c, copies in [c[1:] for c in self.copied if c[0] == part]:
                        c.location = o.location
                        self.repeats.append((c, copies, o))
                        objs.append(c)
                        weights.append(weights[-1])
            x += w / 2 + GAP
            print("%-22s %6d triangles, %.1f x %.1f x %.1f %s" % (name, sum(tris.values()), hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], tris), flush=True)
        bpy.context.view_layer.update()
        import world1_packs as WP
        WP.SIZE, WP.DRAFT, WP.OUT = SIZE, DRAFT, self.dir
        if self.gap:
            WP.UV_GAP, WP.UV_BLEED = self.gap, int(self.gap / 2)
        for out, (objs, weights) in sheets_.items():
            if objs:                                               # none when every part brings its own pictures
                WP.bake(objs, weights, out + ("_draft" if DRAFT else ""), self.join_copies)
        bpy.context.scene.name = "FarmPack_" + self.name
        bpy.ops.object.select_all(action="DESELECT")
        for o in everything:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=self.out, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                                  export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
        print("exported %s: %.1f MB" % (self.out, os.path.getsize(self.out) / 1e6))

    def check(self):
        """Reads the file back the way the game does."""
        d = open(self.out, "rb").read()
        js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
        at = {}
        for n in js["nodes"]:
            name, part = n["name"].split("__")
            mesh = js["meshes"][n["mesh"]]
            assert mesh["name"] == n["name"] and len(mesh["primitives"]) == 1, n["name"]
            tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
            assert tris < 20000, (n["name"], tris)
            textured = "baseColorTexture" in js["materials"][mesh["primitives"][0]["material"]].get("pbrMetallicRoughness", {})
            assert textured == (part not in self.plain), n["name"]
            assert part not in self.joints or max(abs(a - b) for a, b in zip(n.get("translation", [0, 0, 0])[1:], (self.joints[part][2], -self.joints[part][1]))) < 1e-3, n["name"]
            at.setdefault(name, n.get("translation", [0])[0] - self.at(part)[0])
        want = sorted(self.prefix + n for n in self.sizes)
        assert sorted(at, key=at.get) == want, at
        want = self.pictures or len(self.sheets) + 2 * sum(len(q) for i, q in self.ready.items() if i in self.fns)
        assert len(js["images"]) == want, len(js["images"])
        print("CHECK ok: %d models, %d meshes, %d textures" % (len(at), len(js["nodes"]), len(js["images"])))

    def load(self, places, pose=None):
        """The models from the exported file at {id: (x, y, yaw) or (x, y, yaw, height) or a list of them}, see-through and glowing like in the game.
        pose: {joint: Matrix}."""
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=self.out)
        bpy.context.view_layer.update()
        for o in [o for o in bpy.data.objects if o not in before]:
            if "__" not in o.name:
                continue
            name, part = o.name.split("__")
            name, part = name[len(self.prefix):], part.split(".")[0]
            if name in places:
                X = Matrix.Identity(4)                             # each joint on the way up turns about its own place
                q = part
                while q:
                    if pose and q in pose:
                        X = Matrix.Translation(self.at(q)) @ pose[q] @ Matrix.Translation(-self.at(q)) @ X
                    q = self.hang.get(q)
                rot = o.matrix_world.to_3x3().to_4x4()
                copies = places[name]
                for (x, y, yaw, *up) in copies if isinstance(copies, list) else [copies]:
                    c = o.copy()
                    bpy.context.scene.collection.objects.link(c)
                    c.matrix_world = Matrix.Translation((x, y, *(up or [0.0]))) @ Matrix.Rotation(yaw, 4, "Z") @ X @ Matrix.Translation(self.at(part)) @ rot
                if part in self.plain:
                    b = o.data.materials[0].node_tree.nodes["Principled BSDF"]
                    if part.startswith(("Water", "Glass", "Gem", "Veil")):
                        b.inputs["Alpha"].default_value = 0.15 if part.startswith("WaterSkim") else 0.4 if part.startswith("Water") else 0.28 if part.startswith("Glass") else 0.4 if part.startswith("Veil") else 0.75
                        b.inputs["Roughness"].default_value = 0.05
                    if not part.startswith(("Water", "Glass", "Gem")):
                        b.inputs["Emission Color"].default_value = srgb(self.plain[part])
                        b.inputs["Emission Strength"].default_value = 1.6
            bpy.data.objects.remove(o)

    def main(self, previews, poses=None):
        if "--no-export" not in sys.argv:
            self.export()
            self.check()
        if "--no-preview" not in sys.argv:
            if ONLY:
                looks(self, poses)
            else:
                previews(self)


def scene(res, samples=40):
    SA.clear_scene()
    SA.setup_preview_scene(res, 8 if DRAFT else samples)
    bpy.context.scene.render.threads = 4


def looks(pack, poses=None):
    """The models of --only, each from the front and from the back, in /tmp/decor_draft/look_<id>.png."""
    for n, (w, d, h) in pack.sizes.items():
        scene((1100, 620))
        r = max(w, d, h * 0.9)
        pack.load({n: [(-r * 0.75, 0, math.radians(-25)), (r * 0.75, 0, math.radians(155))]}, (poses or {}).get(n))
        shot("look_" + n, (0, -r * 3.6, r * (1.9 if h < 1 else 0.95) + h * 0.5), (0, 0, h * 0.45), 50)


def shot(name, eye, target, lens):
    SA.render(os.path.join(PREV, name + ".png"), eye, target, lens)
