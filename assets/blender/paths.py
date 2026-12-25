"""Diana's Path Crate: the twelve paths that come out of it and the crate itself, as one pack to import.

    python assets/blender/paths.py                 # bake, export, check, previews
    python assets/blender/paths.py --draft         # small quick bakes into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_Paths.glb and two textures (assets/textures/paths_still.png, paths_moving.png). How packs work
is in decor_pack.py.
"""
import math
import random

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import B, TAU, area, bed, blades, bloom, cells, centre, circle, clip, clip_rect, inset, pebble, rect, rounded, sector, sheet, slab, tidy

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
ROWS, ROW = 8, 1.0                          # of dragon scales

JOINTS = {n: (c[0], c[1], 0.0) for n, (_, c, _) in COGS.items()}
JOINTS.update({n: (x, y, 0.27) for n, (x, y) in PADS.items()})
JOINTS.update({"PathFish": (0, 0, 0), "PathFishB": (0, 0, 0), "CrateBody": (0, 0, 0), "CrateLid": HINGE})
JOINTS.update({"PathScale%d%s" % (r, q): (0, 4.0 - r * ROW, 0.1) for r in range(ROWS) for q in "AB"})
PLAIN = {"Ember": (255, 112, 32), "CrateGlow": (255, 214, 130), "Water": (96, 190, 204)}


# ---------------------------------------------------------------------------
# The paths. Each fills its catalog size exactly: 8 x 8, flat on the ground.
# ---------------------------------------------------------------------------

def flower(k, rng, x, y, z):
    bloom(k, (x, y, z), (rng.uniform(-0.25, 0.25), -0.25, 1), rng.uniform(0.13, 0.17), rng.choice(("lily", "tess_cream", "tess_gold")), cup=0.12, turn=rng.uniform(0, 1))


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
        N = 44
        inner = [(s_ * (3.12 + 0.2 * math.sin(TAU * t / N * 2 + s_) + 0.09 * math.sin(TAU * t / N * 5) + 0.045 * math.sin(TAU * t / N * 11)), -4 + 8 * t / N) for t in range(N + 1)]
        for t in range(N):
            (x0, y0), (x1, y1) = inner[t], inner[t + 1]
            top, low = 0.3, 0.12
            lip = s_ * 0.12
            q = [(x0, y0, low), (x1, y1, low), (x1 + lip, y1, top), (x0 + lip, y0, top)]
            r = [(x0 + lip, y0, top), (x1 + lip, y1, top), (s_ * 4, y1, top - 0.02), (s_ * 4, y0, top - 0.02)]
            w = [(s_ * 4, y0, top - 0.02), (s_ * 4, y1, top - 0.02), (s_ * 4, y1, 0), (s_ * 4, y0, 0)]
            for f in (q, r, w):
                k.bm.faces.new([k.bm.verts.new(p) for p in f]).material_index = k.mi("turf")
        for (x, y) in (inner[0], inner[-1]):                       # close the ends
            q = [(x, y, 0.05), (s_ * 4, y, 0.05), (s_ * 4, y, 0.28), (x + s_ * 0.12, y, 0.3)]
            k.bm.faces.new([k.bm.verts.new(p) for p in (q if (y < 0) == (s_ > 0) else q[::-1])]).material_index = k.mi("turf")
        for t in range(34):
            y = -3.85 + 7.7 * t / 33
            blades(k, rng, s_ * rng.uniform(3.4, 3.88), y, 0.26, rng.choice(("turf_l", "turf_l", "turf", "moss")), 6, 0.2)
        for y in (-2.9, -0.4, 2.3):
            flower(k, rng, s_ * rng.uniform(3.6, 3.75), y + s_ * 0.5, 0.35)
    for _ in range(26):
        pebble(k, rng, rng.uniform(-2.7, 2.7), rng.uniform(-3.7, 3.7), 0.16, rng.uniform(0.07, 0.2), rng.choice(("peb_a", "peb_b", "cob_a")))


def gravel(k, rng, half, h, count, sides=2):
    bed(k, "gravel", h * 0.74, half - 0.02)
    for s_ in (-1, 1):
        k.box((0.36, 2 * half, h), (s_ * (half - 0.18), 0, h / 2), "edge_wood_x", 0.05)
        if sides == 4:
            k.box((2 * half - 0.72, 0.36, h), (0, s_ * (half - 0.18), h / 2), "edge_wood", 0.05)
    for _ in range(count):
        e = half - 0.6
        pebble(k, rng, rng.uniform(-e, e), rng.uniform(-e, e) if sides == 4 else rng.uniform(-half + 0.25, half - 0.25), h * 0.7,
               rng.uniform(0.07, 0.17), rng.choice(("peb_a", "peb_b", "cob_b", "cob_a")))


def land_path_gravel(s, rng):
    gravel(s("Body"), rng, 4.0, 0.3, 80)


def land_gravel_yard(s, rng):
    gravel(s("Body"), rng, 8.0, 0.3, 150, 4)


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
                    for t in [TAU * (q + 0.5) / 12 for q in range(12)]]
            slab(k, poly, 0.12, rng.uniform(0.34, 0.4), rng.choice(("cob_a", "cob_a", "cob_b", "cob_c", "cob_d")), 0.1, 0.05)


def inside(p, x, y):
    odd = False
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            odd = not odd
    return odd


def land_path_flagstone(s, rng):
    """Big slates sunk in turf."""
    k = s("Body")
    bed(k, "turf", 0.22)
    stones = []
    for poly in cells(rng, (-3.95, -3.95, 3.95, 3.95), 9, 4):
        p = rounded(inset(poly, 0.24), 0.16)
        stones.append(p)
        slab(k, p, 0.1, rng.uniform(0.32, 0.36), rng.choice(("slab_a", "slab_b", "slab_c")), 0.06)
    def free(x, y, gap):
        return all(min(math.dist((x, y), (a[0] + (b[0] - a[0]) * q / 4, a[1] + (b[1] - a[1]) * q / 4)) for a, b in zip(p, p[1:] + p[:1]) for q in range(4)) > gap and not inside(p, x, y) for p in stones)
    grown = 0
    for _ in range(4000):                                          # grass and small flowers in the joints
        x, y = rng.uniform(-3.85, 3.85), rng.uniform(-3.85, 3.85)
        if grown < 90 and free(x, y, 0.08):
            grown += 1
            if grown % 9 == 0:
                flower(k, rng, x, y, 0.31)
            else:
                blades(k, rng, x, y, 0.21, rng.choice(("turf_l", "turf_l", "moss")), 5, 0.19)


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
        n = 24 if r > 0.6 else 16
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
    M = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r, 0, 0.235)) @ Matrix.Rotation(math.pi / 2 * flip, 4, "Z") @ Matrix.Scale(size, 4)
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


def path_dragon(s, rng):
    """Dragon scales like tiles over glowing embers. Every row lifts in two halves, PathScale<row>A and B, about its back edge."""
    k = s("Body")
    bed(k, "scale_bed", 0.06, 3.99)
    sheet(s("Ember"), rect(-3.95, -3.95, 3.95, 3.95), 0.075, "Ember")
    W = 8 / 7
    for r in range(ROWS):
        y0 = 4.0 - r * ROW
        length = 1.6 if r < ROWS - 1 else ROW - 0.02
        for c in range(8 if r % 2 else 7):
            x0 = -4 + W * (c + (0.0 if r % 2 else 0.5))
            w = W * 0.49
            shape = [(-w * 0.62, 0.0), (w * 0.62, 0.0), (w, -0.32), (w * 0.98, -0.8), (w * 0.62, -1.2), (0.0, -1.6), (-w * 0.62, -1.2), (-w * 0.98, -0.8), (-w, -0.32)]
            shape = clip_rect([(x0 + x, y0 + y) for x, y in shape[::-1]], -3.99, y0 - length, 3.99, y0)
            shape = tidy(shape)
            q = s("PathScale%d%s" % (r, "AB"[c % 2]))
            tone = rng.choice(("scale_a", "scale_a", "scale_b", "scale_c"))
            low = lambda y: 0.085 + 0.125 * min((y0 - y) / 1.3, 1.0) * (0.75 if r == ROWS - 1 else 1)
            cx, cy = min(max(x0, -3.9), 3.9), y0 - 0.72
            ring = lambda f, up, back=0.0: [(cx + (x - cx) * f, cy + (y - cy) * f + back, low(cy + (y - cy) * f) + up) for x, y in shape]
            q.loft([ring(1.0, 0.0), ring(0.99, 0.045), ring(0.9, 0.075)], "scale_rim", caps=False)
            keel = lambda fx, fy, up: [(cx + (x - cx) * fx, cy + (y - cy) * fy + 0.05, low(cy + (y - cy) * fy) + up) for x, y in shape]
            q.loft([ring(0.9, 0.075), keel(0.5, 0.82, 0.125)], tone, caps=False)
            v = q.loft([keel(0.5, 0.82, 0.125), keel(0.07, 0.7, 0.185)], "scale_b" if tone == "scale_a" else "scale_c" if tone == "scale_b" else "scale_l", caps=False)
            q.bm.faces.new(v[len(shape):]).material_index = q.mi("scale_l")
            low_ = [q.bm.verts.new(P) for P in ring(1.0, 0.0)]
            q.bm.faces.new(low_[::-1]).material_index = q.mi("scale_bed")


def sign(plate, disc, below):
    """Sky, sun, two hills and the path winding over them."""
    plate(disc, 0.045, "sign_sky", 0.045)
    plate(circle(0.42, 0.48, 0.24, 16), 0.06, "sign_sun")
    plate(below(lambda x: 0.12 + 0.16 * math.sin(2.2 * x + 2.4)), 0.075, "sign_hill2")
    plate(below(lambda x: -0.12 + 0.14 * math.sin(2.0 * x - 0.5)), 0.1, "sign_hill")
    way = [(-0.06, -0.96, 0.3), (0.2, -0.72, 0.25), (0.26, -0.5, 0.2), (0.02, -0.32, 0.155), (-0.2, -0.2, 0.12), (-0.14, -0.06, 0.085), (0.02, 0.06, 0.06), (0.05, 0.16, 0.035)]
    plate([(x + w, y) for x, y, w in way] + [(x - w, y) for x, y, w in way[::-1]], 0.125, "sign_path")


def lid_top(lid, z, rng):
    """Cobbles winding through grass."""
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


def crate_path(s, rng):
    D.crate(s, rng, sign, lid_top)


STILL = {f.__name__: f for f in (path_dirt, land_path_gravel, land_gravel_yard, land_path_cobble, land_path_flagstone, land_path_boardwalk, path_brick, path_log, path_mosaic)}
MOVING = {f.__name__: f for f in (path_brook, path_cogs, path_dragon, crate_path)}
SIZES = {n: (8, 8, 0.4) for n in list(STILL) + list(MOVING)}
SIZES.update(land_path_gravel=(8, 8, 0.3), land_gravel_yard=(16, 16, 0.3), land_path_boardwalk=(8, 8, 0.8), crate_path=(4.1, 4.1, 4))
WEIGHT = dict(land_gravel_yard=0.55, crate_path=1.5, path_mosaic=1.1, PathFish=1.5, PathFishB=1.5, PathPadA=1.5, PathPadB=1.5)
PACK = D.Pack("Paths", {"paths_still": STILL, "paths_moving": MOVING}, SIZES, JOINTS, PLAIN, WEIGHT, hang={"CrateLid": "CrateBody", "CrateGlow": "CrateBody"}, more=1.6)


LIFT = {"PathScale%d%s" % (r, q): Matrix.Rotation(-math.radians(26 * max(0.0, math.sin(r * 0.8 + (q == "B") * 0.5))), 4, "X") for r in range(ROWS) for q in "AB"}


def previews(pack):
    order = ["path_dirt", "land_path_gravel", "land_path_cobble", "land_path_flagstone", "land_path_boardwalk", "path_brick", "path_log", "path_mosaic",
             "path_brook", "path_cogs", "path_dragon"]
    D.scene((1800, 1240))
    places = {n: ((i % 4 - 1.5) * 9.4 + 0, -(i // 4) * 9.6, 0) for i, n in enumerate(order)}
    places["crate_path"] = (14.4, -19.6, math.radians(-24))
    pack.load(places)
    D.shot("paths_all", (0, -54, 38), (0, -11, 0), 46)
    D.scene((1500, 700))
    pack.load({"path_brook": (-13.2, 0, 0), "path_cogs": (-4.4, 0, 0), "path_dragon": (4.4, 0, 0), "crate_path": (11.8, 0, math.radians(-24))}, LIFT)
    D.shot("paths_moving", (0, -31, 24), (-0.6, 0.2, 0.6), 38)


if __name__ == "__main__":
    PACK.main(previews, {"path_dragon": LIFT})
