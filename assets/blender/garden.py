"""Diana's Garden Crate: hedges, beds, buildings and wonders for the garden, as one pack to import.

    python assets/blender/garden.py                         # bake, export, check, previews
    python assets/blender/garden.py --draft [--only a,b]    # small quick bakes into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_Garden.glb and three textures (assets/textures/garden_*.png). How packs work is in decor_pack.py.
The oak and the birch are not here: they are the farm's own trees (Models.ASSET_OVERRIDES).
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import woods
from decor_pack import (TAU, ball, bed, bird, blades, bloom, butterfly, cells, circle, coat, curve, faces_of, fin, inset, leaf, moved, pebble, rect,
                        rose, rounded, scatter, sheet, slab)

GREENS = ("lf_a", "lf_a", "lf_b")
GOLDS = ("gld_a", "gld_a", "gld_b", "gld_r")
T, R = Matrix.Translation, Matrix.Rotation

JOINTS = {
    "GnomeHead": (0, 0.02, 1.42), "GnomeArm": (-0.42, 0, 1.36), "BirdhouseBird": (0, -1.02, 5.72),
    "FlyA": (1.6, -1.55, 9.2), "FlyB": (-2.0, -1.5, 8.2), "FlyC": (2.0, -0.7, 2.0),
    "SundialRingA": (0, 0, 3.02), "SundialRingB": (0, 0, 3.02),
    "VentL": (-3.2, -0.12, 11.02), "VentR": (3.2, 0.12, 11.02), "GreenBasket": (0, 0, 10.6),
    "MapleSwing": (5.2, -1.2, 9.4), "ShedVane": (-2.6, 0, 9.5),
    "CrateBody": (0, 0, 0), "CrateLid": (0, 1.9, 3.3),
}
for _f in "ABC":
    JOINTS["Fly%sL" % _f] = JOINTS["Fly%sR" % _f] = JOINTS["Fly" + _f]
LEAVES = {"MapleLeafA": (4.2, -5.0, 11.5), "MapleLeafB": (-5.0, -3.6, 12.0), "MapleLeafC": (-1.2, -6.2, 11.0), "MapleLeafD": (6.0, 1.8, 12.4),
          "MapleLeafE": (-5.6, 2.6, 11.6), "MapleLeafF": (1.4, 5.6, 11.8)}
JOINTS.update(LEAVES)
# The spirit tree: its eyes, lids and the four little ones.
EYES = {"L": (-0.98, -1.86, 5.75), "R": (0.98, -1.86, 5.75)}
JOINTS.update({"SpiritLidL": EYES["L"], "SpiritLidR": EYES["R"], "SpiritEyes": (0, -1.86, 5.75), "SpiritMouth": (0, -1.2, 4.24), "SpiritCrown": (0, 0, 9.5)})
SPIRITS = {"SpiritA": (4.6, -3.4, 3.4), "SpiritB": (-4.8, -2.6, 5.2), "SpiritC": (3.2, 4.4, 6.4), "SpiritD": (-3.0, 4.4, 2.8)}
JOINTS.update(SPIRITS)

GLASS = (206, 236, 238)
PLAIN = {"CrateGlow": (150, 230, 110), "Glass": GLASS, "GlassL": GLASS, "GlassR": GLASS, "SpiritEyes": (150, 255, 236), "SpiritVein": (110, 240, 216),
         "SpiritBuds": (176, 255, 232)}


# ---------------------------------------------------------------------------
# Little things
# ---------------------------------------------------------------------------

def tufts(k, rng, spots, z=0.0, h=0.42, n=6):
    for x, y in spots:
        blades(k, rng, x, y, z, rng.choice(("turf", "turf_l", "moss")), n, h, z + h * 1.2)


def bush(k, rng, at, r, keys=GREENS, core="lf_core", squash=0.85, spacing=0.3, length=0.46, lit="lf_c", keep=None):
    start = len(k.bm.faces)
    ball(k, at, r, core, 12, 7, squash, wob=lambda d: 1 + 0.07 * math.sin(5 * d.x + 3 * d.z) + 0.05 * math.cos(6 * d.y))
    return coat(k, rng, start, keys, spacing, length, length * 0.62, lit=lit, soft=at, keep=keep)


def stalk(k, rng, x, y, z0, h, key, kind="daisy", r=0.2, lean=0.12):
    """A flower on its stem."""
    dx, dy = rng.uniform(-lean, lean), rng.uniform(-lean, lean)
    top = Vector((x + dx, y + dy, z0 + h))
    k.tube([(x, y, z0 - 0.05), (x + dx * 0.4, y + dy * 0.4, z0 + h * 0.5), top], 0.025, "stem", 4, caps=False)
    n = Vector((dx * 1.2, dy * 1.2 - 0.25, 1)).normalized()
    for i in (0.3, 0.5):
        a = rng.uniform(0, TAU)
        leaf(k, Vector((x + dx * i, y + dy * i, z0 + h * i)), Vector((0, 0, 1)), Vector((math.cos(a), math.sin(a), 0)), h * 0.42, h * 0.13, "lf_b", 0.5)
    if kind == "tulip":
        k.lathe([(0.0, 0.0), (r * 0.62, r * 0.35), (r * 0.72, r * 0.95), (r * 0.5, r * 1.55), (r * 0.3, r * 1.25), (0.0, r * 0.9)], 6, key, M=T(top), caps=False)
    else:
        bloom(k, top, n, r, key, "lily_heart", 7 if kind == "daisy" else 5)


def climb(k, rng, pts, r=0.07, leaves=26, size=0.36, spread=0.34):
    """A vine along pts with leaves all round it. Returns where flowers can go."""
    line = curve(pts, max(8, len(pts) * 5))
    k.tube(line, r, "trunk", 5)
    out = []
    for i in range(leaves):
        t = rng.random()
        p = line[int(t * (len(line) - 1))]
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.4, 1))).normalized()
        q = p + n * spread * rng.uniform(0.35, 1)
        leaf(k, q, n, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), -1)), size * rng.uniform(0.8, 1.25), size * 0.66, rng.choice(("lf_a", "lf_b", "lf_b", "lf_c")), 0.4)
        out.append((q, n))
    return out


# ---------------------------------------------------------------------------
# Common
# ---------------------------------------------------------------------------

def deco_flowerpot(s, rng):
    k = s("Body")
    k.lathe([(1.12, 0.0), (1.2, 0.06), (1.2, 0.16), (0.84, 0.16)], 18, "pot_d", caps=False)
    k.lathe([(0.0, 0.0), (1.12, 0.0)], 18, "pot_d", caps=False)
    k.lathe([(0.78, 0.12), (0.86, 0.16), (1.1, 1.3), (1.2, 1.32), (1.24, 1.38), (1.24, 1.68), (1.19, 1.74), (1.04, 1.74), (1.0, 1.55)], 18, "pot", caps=False)
    k.lathe([(0.985, 0.72), (1.01, 0.74), (1.055, 0.98), (1.035, 1.0)], 18, "glaze", caps=False)
    for i in range(9):
        a = TAU * i / 9
        ball(k, (1.03 * math.cos(a), 1.03 * math.sin(a), 0.86), 0.07, "tess_cream", 6, 4)
    k.lathe([(1.02, 1.62), (0.0, 1.68)], 14, "dirt", caps=False)
    bush(k, rng, (0, 0, 2.02), 0.86, squash=0.6, spacing=0.2, length=0.36)
    for i in range(7):                                             # umbels of geranium
        a = TAU * i / 6 + 0.2
        r = 0.62 if i < 6 else 0.0
        c = Vector((r * math.cos(a), r * math.sin(a), 2.5 + (0.18 if i == 6 else rng.uniform(-0.06, 0.08))))
        k.tube([(c.x * 0.5, c.y * 0.5, 2.1), c], 0.025, "stem", 4, caps=False)
        for q in range(8):
            n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.1, 1.0))).normalized()
            bloom(k, c + n * 0.14, n, 0.125, "gera" if i % 3 else "rose_p", None, 5, 0.3)
    for i in range(7):                                             # leaves over the rim
        a = TAU * i / 7
        n = Vector((math.cos(a), math.sin(a), 0.4)).normalized()
        leaf(k, Vector((1.02 * math.cos(a), 1.02 * math.sin(a), 1.82)), n, Vector((math.cos(a), math.sin(a), -0.9)), 0.42, 0.3, "lf_b", 0.3)


def deco_gnome(s, rng):
    k = s("Body")
    slab(k, rounded(circle(0, 0, 0.98, 12), 0.2), 0.0, 0.2, "grey_s", 0.06)
    tufts(k, rng, [(0.72, -0.4), (-0.74, 0.3), (0.6, 0.55), (-0.62, -0.5)], 0.16, 0.26)
    for q in (-1, 1):
        ball(k, (q * 0.24, -0.14, 0.32), 0.22, "trunk_d", 8, 5, 0.62)
        k.cyl(0.17, 0.3, (q * 0.22, 0, 0.34), "coat_d", 8)
    k.lathe([(0.3, 0.52), (0.56, 0.52), (0.58, 0.6), (0.5, 0.92), (0.42, 1.28), (0.3, 1.46), (0.0, 1.5)], 14, "coat", caps=False)
    k.lathe([(0.535, 0.8), (0.55, 0.82), (0.525, 0.96), (0.5, 0.96)], 14, "trunk_d", caps=False)
    k.box((0.22, 0.06, 0.18), (0, -0.54, 0.88), "brass_l", 0.02)
    for z in (1.08, 1.24):
        ball(k, (0, -0.47 + (z - 1.08) * 0.35, z), 0.04, "brass_l", 6, 4)
    k.tube([(0.4, 0, 1.36), (0.6, -0.12, 1.12), (0.5, -0.4, 1.02)], [0.13, 0.13, 0.12], "coat", 8)    # the arm that holds a daisy
    ball(k, (0.48, -0.48, 1.02), 0.12, "skin", 8, 5)
    k.tube([(0.48, -0.5, 0.78), (0.5, -0.52, 1.5)], 0.022, "stem", 4)
    bloom(k, (0.5, -0.53, 1.5), (0, -0.8, 0.6), 0.2, "daisy", "lily_heart", 8)
    a = s("GnomeArm")
    a.tube([(-0.42, 0, 1.36), (-0.62, -0.1, 1.14), (-0.62, -0.24, 0.92)], [0.13, 0.13, 0.12], "coat", 8)
    ball(a, (-0.62, -0.28, 0.82), 0.12, "skin", 8, 5)
    h = s("GnomeHead")
    ball(h, (0, 0, 1.68), 0.35, "skin", 12, 8)
    for q in (-1, 1):
        ball(h, (q * 0.34, 0.02, 1.68), 0.09, "skin", 6, 4)
        ball(h, (q * 0.12, -0.315, 1.77), 0.042, "bead", 6, 4)
        h.tube([(q * 0.05, -0.33, 1.86), (q * 0.13, -0.33, 1.9), (q * 0.21, -0.28, 1.86)], [0.02, 0.035, 0.015], "fluff", 5)
        ball(h, (q * 0.2, -0.27, 1.64), 0.07, "cheek", 6, 4)
    ball(h, (0, -0.37, 1.68), 0.1, "cheek", 8, 5)
    h.loft([[(x * w, y - d, z) for x, y in ((-1, 0.18), (-0.62, -0.1), (0, -0.2), (0.62, -0.1), (1, 0.18), (0, 0.12))] for z, w, d in
            ((1.66, 0.3, 0.16), (1.52, 0.36, 0.2), (1.32, 0.33, 0.27), (1.12, 0.2, 0.34), (0.96, 0.04, 0.38))], "fluff")
    for q in (-1, 1):
        h.tube([(0, -0.41, 1.6), (q * 0.14, -0.43, 1.57), (q * 0.27, -0.36, 1.62)], [0.05, 0.06, 0.02], "fluff", 6)
    h.lathe([(0.3, 1.88), (0.43, 1.86), (0.45, 1.92), (0.4, 1.99)], 14, "hat_d", caps=False)
    h.tube([(0, 0.0, 1.9), (0, -0.01, 2.14), (0, 0.03, 2.4), (0, 0.12, 2.64), (0, 0.26, 2.8), (0, 0.38, 2.83)], [0.4, 0.33, 0.235, 0.15, 0.08, 0.05], "hat", 12)
    ball(h, (0, 0.42, 2.82), 0.09, "fluff", 8, 5)


def hedge(k, rng, w, d, h, flowers=0):
    start = len(k.bm.faces)
    def ring(z, f):
        a, b = w / 2 - 0.12, d / 2 - 0.16
        return [((a - (0 if abs(t) == 1 else 0)) * t * (1 if abs(y) < 1 or f == 1 else 1), b * y * f, z) for t, y in
                ((-1, -1), (-0.5, -1.0), (0, -1.0), (0.5, -1.0), (1, -1), (1, 0), (1, 1), (0.5, 1.0), (0, 1.0), (-0.5, 1.0), (-1, 1), (-1, 0))]
    top = h - 0.18
    k.loft([ring(0.0, 0.92), ring(0.3, 0.96), ring(h * 0.5, 1.0), ring(top - 0.35, 0.94), ring(top - 0.05, 0.8), ring(top, 0.6)], "lf_core")
    spots = coat(k, rng, start, GREENS, 0.33, 0.44, 0.3, lift=0.22, lit="lf_c", keep=lambda p, n: abs(p.x) < w / 2 - 0.2 or abs(n.x) > 0.6)
    lo = [v for v in k.bm.verts if abs(v.co.x) > w / 2 - 0.005 or abs(v.co.y) > d / 2 - 0.005]
    for v in lo:                                                   # trimmed flat where hedges meet
        v.co.x = min(max(v.co.x, -w / 2), w / 2)
        v.co.y = min(max(v.co.y, -d / 2), d / 2)
    for v in k.bm.verts:
        v.co.z = min(max(v.co.z, 0.0), h)
    for p, n in rng.sample(spots, min(flowers, len(spots))):
        if p.z > 0.6 and abs(p.x) < w / 2 - 0.4 and abs(p.y) < d / 2 - 0.05:
            bloom(k, p + n * 0.13, n, 0.13, "daisy", "lily_heart", 5)
    for x in (-w * 0.3, 0.05, w * 0.33):
        for q in (-1, 1):
            blades(k, rng, x + rng.uniform(-0.5, 0.5), q * (d / 2 - 0.12), 0.0, "turf", 5, 0.3, 0.5)


def land_hedge(s, rng):
    hedge(s("Body"), rng, 8.0, 3.0, 4.0, 26)


def land_hedge_tall(s, rng):
    hedge(s("Body"), rng, 8.0, 3.5, 9.0)


def land_stone_wall(s, rng):
    """Stones laid dry, every one its own size, with a cope of upright ones."""
    k = s("Body")
    keys = ("grey_s", "grey_s", "grey_d", "sand_s", "cob_b", "cob_d")
    k.box((7.7, 1.5, 3.2), (0, 0, 1.6), "joint_dark", 0.0)
    z, rows = 0.0, (0.72, 0.64, 0.6, 0.54, 0.5)
    for r, h in enumerate(rows):
        x = -4.0
        depth = 2.44 - r * 0.14
        while x < 3.95:
            w = min(rng.uniform(0.75, 1.55), 4.0 - x)
            if 4.0 - x - w < 0.5:
                w = 4.0 - x
            for q in (-1, 1):
                d = depth / 2 + rng.uniform(-0.08, 0.02)
                k.box((w - 0.05, d, h - 0.04), (x + w / 2, q * d / 2, z + h / 2), rng.choice(keys), min(0.13, h * 0.24), 2 if w > 1 else 1,
                      M=None)
            x += w
        z += h
    x = -4.0
    while x < 3.9:                                                 # the cope
        w = min(rng.uniform(0.42, 0.7), 4.0 - x)
        if 4.0 - x - w < 0.3:
            w = 4.0 - x
        h = rng.uniform(0.74, 0.96)
        k.box((w - 0.05, 1.9, h), (x + w / 2, rng.uniform(-0.04, 0.04), z + h / 2), rng.choice(keys), 0.12)
        x += w
    for _ in range(16):                                            # moss and little ferns
        x, q = rng.uniform(-3.7, 3.7), rng.choice((-1, 1))
        t = rng.randrange(1, 5)
        zz = sum(rows[:t])
        for _ in range(5):
            leaf(k, Vector((x + rng.uniform(-0.18, 0.18), q * (1.12 - t * 0.07), zz)), Vector((0, q, 0.5)).normalized(), Vector((rng.uniform(-1, 1), 0, rng.uniform(-1, 0.2))), 0.3, 0.17, rng.choice(("moss", "lf_c", "lf_b")), 0.3)
    tufts(k, rng, [(rng.uniform(-3.7, 3.7), rng.choice((-1.18, 1.18))) for _ in range(9)], 0, 0.34)


def box_planter(k, w, d, h, wood="shutter_blue_p", trim="white_w"):
    for q in (-1, 1):
        for i in range(3):
            z = h * (i + 0.5) / 3
            k.box((w - 0.2, 0.14, h / 3 - 0.03), (0, q * (d / 2 - 0.12), z + 0.06), wood, 0.03)
            k.box((0.14, d - 0.2, h / 3 - 0.03), (q * (w / 2 - 0.12), 0, z + 0.06), wood, 0.03)
        for p in (-1, 1):
            k.box((0.3, 0.3, h + 0.16), (q * (w / 2 - 0.15), p * (d / 2 - 0.15), (h + 0.16) / 2), trim, 0.05)
            ball(k, (q * (w / 2 - 0.15), p * (d / 2 - 0.15), h + 0.26), 0.14, trim, 8, 5)
        k.box((w - 0.5, 0.2, 0.12), (0, q * (d / 2 - 0.13), h + 0.04), trim, 0.03)
        k.box((0.2, d - 0.5, 0.12), (q * (w / 2 - 0.13), 0, h + 0.04), trim, 0.03)
    k.box((w - 0.3, d - 0.3, h * 0.92), (0, 0, h * 0.46), "dirt", 0.0)


def land_planter(s, rng):
    k = s("Body")
    box_planter(k, 3.4, 3.4, 1.1)
    bush(k, rng, (0, 0, 1.92), 1.0, squash=0.85, spacing=0.26, length=0.42)
    for i in range(16):
        a = TAU * i / 16
        r = rng.uniform(1.15, 1.3)
        x, y = max(-1.3, min(1.3, 1.5 * r * math.cos(a))), max(-1.3, min(1.3, 1.5 * r * math.sin(a)))
        stalk(k, rng, x * 0.95, y * 0.95, 1.05, rng.uniform(0.35, 0.55), ("daisy", "violet", "rose_p", "tulip_y")[i % 4], "five" if i % 2 else "daisy", 0.19)


def land_grass_mound(s, rng):
    k = s("Body")
    n = 24
    def z(x, y):
        r = min(math.hypot(x, y) / (5.75 + 0.18 * math.sin(3 * math.atan2(y, x) + 1)), 1.0)
        return 2.62 * (1 - r * r) ** 1.35 * (1 + 0.04 * math.sin(1.4 * x) * math.cos(1.2 * y))
    rings = []
    for i in range(9):
        r = 5.95 * (1 - i / 8)
        rings.append([(r * math.cos(TAU * j / n), r * math.sin(TAU * j / n), z(r * math.cos(TAU * j / n), r * math.sin(TAU * j / n))) for j in range(n)] if r > 0 else [(0, 0, z(0, 0))])
    v = [[k.bm.verts.new(p) for p in ring] for ring in rings]
    idx = k.mi("turf")
    start = len(k.bm.faces)
    for a, b in zip(v, v[1:]):
        for j in range(n):
            q = (j + 1) % n
            f = (a[j], a[q], b[q], b[j]) if len(b) > 1 else (a[j], a[q], b[0])
            k.bm.faces.new(f).material_index = idx
    k.lathe([(5.95, 0.0), (0.0, 0.0)], n, "turf", caps=False)
    for p, nn in scatter(rng, faces_of(k, start)[:n * 8], 0.6):
        if math.hypot(p.x, p.y) < 5.5:
            blades(k, rng, p.x, p.y, p.z - 0.02, rng.choice(("turf", "turf_l", "moss")), 5, 0.3, p.z + 0.36)
    for _ in range(64):
        a, r = rng.uniform(0, TAU), 5.2 * math.sqrt(rng.random())
        x, y = r * math.cos(a), r * math.sin(a)
        stalk(k, rng, x, y, z(x, y), rng.uniform(0.28, 0.42), rng.choice(("daisy", "daisy", "tulip_y", "sky_f", "rose_p", "violet")), "daisy", 0.24, 0.06)
    for a, r, q in ((0.6, 4.6, 0.55), (0.95, 4.9, 0.32), (3.7, 4.4, 0.5), (4.1, 4.8, 0.3)):
        x, y = r * math.cos(a), r * math.sin(a)
        ball(k, (x, y, z(x, y) + q * 0.2), q, rng.choice(("grey_s", "cob_a")), 8, 5, 0.7, wob=lambda d: 1 + 0.14 * math.sin(4 * d.x + 2) * math.cos(3 * d.y))


# ---------------------------------------------------------------------------
# Uncommon
# ---------------------------------------------------------------------------

def deco_birdhouse(s, rng):
    k = s("Body")
    for i in range(7):
        a = TAU * i / 7
        ball(k, (0.72 * math.cos(a), 0.72 * math.sin(a), 0.12), 0.27, rng.choice(("cob_a", "cob_b", "grey_s")), 8, 5, 0.7)
    tufts(k, rng, [(1.05, 0.3), (-1.0, -0.5), (0.3, -1.1), (-0.5, 1.0)], 0, 0.42)
    k.box((0.42, 0.42, 4.7), (0, 0, 2.5), "edge_wood_v", 0.06)
    for q in (-1, 1):
        k.beam((q * 0.16, 0, 4.0), (q * 0.9, 0, 4.82), 0.2, 0.2, (0, 1, 0), "edge_wood_v", 0.03)
    k.box((2.5, 2.4, 0.2), (0, 0, 4.92), "board_a", 0.05)
    W, F0, F1 = 0.92, -0.78, 0.84                                   # walls, with a round hole in the front one
    face = [(-W, 5.02), (W, 5.02), (W, 6.4), (0, 7.24), (-W, 6.4)]
    k.box((0.14, F1 - F0, 1.4), (-W + 0.07, (F0 + F1) / 2, 5.72), "teal_p", 0.02)
    k.box((0.14, F1 - F0, 1.4), (W - 0.07, (F0 + F1) / 2, 5.72), "teal_p", 0.02)
    k.prism(face, F1 - 0.12, F1, "teal_p", "Y")
    n = 20
    hole = [(0.4 * math.cos(TAU * i / n), 5.98 + 0.4 * math.sin(TAU * i / n)) for i in range(n)]
    def edge(a):                                                   # where a ray from the hole meets the wall's outline
        d = (math.cos(a), math.sin(a))
        best = 9.0
        for i, p in enumerate(face):
            q = face[(i + 1) % len(face)]
            ex, ey = q[0] - p[0], q[1] - p[1]
            den = d[0] * ey - d[1] * ex
            if abs(den) > 1e-9:
                t = ((p[0]) * ey - (p[1] - 5.98) * ex) / den
                u = ((p[0]) * d[1] - (p[1] - 5.98) * d[0]) / den
                if t > 0 and -1e-6 <= u <= 1 + 1e-6:
                    best = min(best, t)
        return d[0] * best, 5.98 + d[1] * best
    out = [edge(TAU * i / n) for i in range(n)]
    out = [min(face, key=lambda f, p=p: math.dist(f, p)) if min(math.dist(f, p) for f in face) < 0.16 else p for p in out]
    k.loft([[(x, F0, z) for x, z in out], [(x, F0, z) for x, z in hole], [(x, F0 + 0.13, z) for x, z in hole], [(x, F0 + 0.13, z) for x, z in out]], "teal_p", caps=False)
    k.lathe([(0.4, 0.0), (0.52, 0.0), (0.52, 0.07), (0.4, 0.07)], n, "white_w", closed=True, M=T((0, F0, 5.98)) @ R(math.pi / 2, 4, "X"))
    k.box((1.5, 0.05, 1.7), (0, 0.6, 5.95), "bead", 0.0)
    k.box((1.6, 1.3, 0.05), (0, 0, 5.06), "bead", 0.0)
    for q in (-1, 1):
        for y in (F0 + 0.02, F1 - 0.02):
            k.box((0.16, 0.16, 1.42), (q * W, y, 5.72), "white_w", 0.03)
        for r in range(5):                                         # shingles
            t0, t1 = r / 5, (r + 1.18) / 5
            a, b = Vector((q * 0.02, 0, 7.42)), Vector((q * 1.36, 0, 6.18))
            p0, p1 = a.lerp(b, 1 - t0), a.lerp(b, max(1 - t1, 0))
            up = Vector((q * 0.68, 0, 0.73))
            for i in range(5):
                y = -1.16 + 2.42 * (i + 0.5) / 5
                k.beam(p0 + up * (0.07) + Vector((0, y, 0)), p1 + up * 0.02 + Vector((0, y, 0)), 2.42 / 5 - 0.03, 0.09, up, rng.choice(("roof_r", "roof_r", "roof_s")), 0.02)
    k.cyl(0.13, 2.6, (0, -1.26, 7.46), "white_w", 8, "Y")
    k.box((0.3, 0.3, 0.72), (0.62, 0.5, 7.28), "brick_a", 0.03)
    k.box((0.4, 0.4, 0.12), (0.62, 0.5, 7.66), "grey_s", 0.03)
    k.cyl(0.06, 0.62, (0, F0 - 0.6, 5.42), "board_b", 8, "Y")
    k.box((1.3, 0.34, 0.2), (0, F0 - 0.2, 5.12), "white_w", 0.03)    # a box of flowers under the door
    for i in range(6):
        x = -0.52 + 1.04 * i / 5
        if abs(x) > 0.15:
            bloom(k, (x, F0 - 0.24, 5.34), (0, -0.6, 1), 0.13, ("rose_p", "tulip_y", "daisy")[i % 3], "lily_heart")
        leaf(k, Vector((x, F0 - 0.2, 5.2)), Vector((0, -0.6, 0.6)).normalized(), Vector((0, -1, 0)), 0.22, 0.14, "lf_b")
    climb(k, rng, [(0.2, -0.2, 0.1), (-0.24, -0.26, 1.0), (-0.24, 0.24, 1.9), (0.26, 0.22, 2.8), (0.24, -0.24, 3.7)], 0.05, 34, 0.3, 0.16)
    bird(s, "BirdhouseBird", T((0, F0 - 0.42, 5.47)) @ Matrix.Scale(0.62, 4), "blue_a", "breast", "blue_b")


def deco_topiary(s, rng):
    k = s("Body")
    box_planter(k, 3.0, 3.0, 1.35, "green_p")
    k.tube([(0, 0, 1.2), (0.03, 0, 4), (0, 0, 8.4)], [0.17, 0.13, 0.08], "trunk", 7)
    start = len(k.bm.faces)
    n, turns = 74, 4.0
    pts, rad = [], []
    for i in range(n):
        t = i / (n - 1)
        a = TAU * turns * t
        r = 1.18 * (1 - t) ** 0.9 + 0.1
        pts.append((r * math.cos(a), r * math.sin(a), 2.0 + 6.0 * t ** 0.92))
        rad.append(0.52 * (1 - t) + 0.27)
    k.tube(pts, rad, "lf_core", 8)
    ball(k, (pts[-1][0], pts[-1][1], pts[-1][2] + 0.2), 0.42, "lf_core", 9, 6, 1.1)
    coat(k, rng, start, GREENS, 0.27, 0.36, 0.25, lift=0.25, lit="lf_c", keep=lambda p, n: True)
    for i in range(12):
        a = TAU * i / 12
        x, y = (max(-1, min(1, 1.35 * f(a))) for f in (math.cos, math.sin))
        stalk(k, rng, x * 1.05, y * 1.05, 1.28, 0.32, ("violet", "daisy")[i % 2], "five", 0.17)


def land_flower_bed(s, rng):
    k = s("Body")
    for q in (-1, 1):                                              # sleepers, two high
        for z in (0.24, 0.7):
            k.box((8.0 if z > 0.5 else 7.9, 0.42, 0.44), (0, q * 1.78, z), "edge_wood", 0.06)
            k.box((0.42, 3.1, 0.44), (q * 3.76, 0, z), "edge_wood_x", 0.06)
    k.box((7.3, 3.3, 0.8), (0, 0, 0.4), "dirt", 0.0)
    rows = ((1.25, "tulip", ("gera", "tulip_y", "rose_p"), 1.2, 0.26), (0.45, "daisy", ("daisy", "sky_f"), 0.95, 0.3), (-0.4, "five", ("violet", "rose_p"), 0.65, 0.24), (-1.15, "daisy", ("tulip_y", "daisy"), 0.4, 0.2))
    for y, kind, keys, h, r in rows:
        n = 11
        for i in range(n):
            x = -3.25 + 6.5 * (i + (0.5 if kind == "five" else 0.25)) / n + rng.uniform(-0.1, 0.1)
            stalk(k, rng, x, y + rng.uniform(-0.16, 0.16), 0.78, h * rng.uniform(0.85, 1.12), keys[i * len(keys) // n if kind == "tulip" else i % len(keys)], kind, r)
    for _ in range(90):
        a = rng.uniform(0, TAU)
        leaf(k, Vector((rng.uniform(-3.3, 3.3), rng.uniform(-1.4, 1.4), 0.8)), Vector((0, 0, 1)), Vector((math.cos(a), math.sin(a), 0)), rng.uniform(0.35, 0.6), 0.2, rng.choice(GREENS + ("lf_c",)), 0.9)
    k.box((1.1, 0.08, 0.56), (-2.7, -2.0 + 0.04, 0.62), "white_w", 0.03)                                 # a plate with a flower on it
    bloom(k, (-2.7, -2.0, 0.62), (0, -1, 0), 0.2, "gera", "lily_heart", 6)
    fly(s, "FlyC", "violet", "sky_f", 25)


def fly(s, name, key, light, yaw, size=1.0):
    butterfly(s, name, T(JOINTS[name]) @ R(math.radians(yaw), 4, "Z") @ Matrix.Scale(size, 4), key, light)


def land_tree_pine(s, rng):
    """A tall pine, seven skirts of needles one above the other."""
    c = s("Canopy")
    start = len(c.bm.faces)
    n = 18
    tiers = 7
    for i in range(tiers):
        t = i / (tiers - 1)
        z0 = 4.4 + 19.6 * t ** 0.94
        r = 3.05 * (1 - t) ** 0.85 + 0.85
        h = 6.2 - 2.0 * t
        wave = lambda q: 1 + 0.09 * math.cos(q * TAU / 2 + i) + 0.05 * math.sin(3 * TAU * q / n + i)
        ring = lambda f, z, w=1.0: [(r * f * (wave(q) if w else 1) * math.cos(TAU * (q + i * 0.5) / n), r * f * (wave(q) if w else 1) * math.sin(TAU * (q + i * 0.5) / n), z - 0.35 * r * 0.2 * (q % 2) * w) for q in range(n)]
        c.loft([ring(0.25, z0 + 0.9, 0), ring(0.98, z0), ring(0.94, z0 + 0.5), ring(0.62, z0 + h * 0.38), ring(0.3, z0 + h * 0.72), ring(0.04, z0 + h, 0)], "ndl_core", caps=False)
    coat(c, rng, start, ("ndl_a", "ndl_a", "ndl_b"), 0.6, 1.0, 0.4, lift=0.3, lit="ndl_c", keep=lambda p, n: n.z > 0.05)
    for v in c.bm.verts:
        v.co.x, v.co.y, v.co.z = min(max(v.co.x, -4.98), 4.98), min(max(v.co.y, -4.98), 4.98), min(max(v.co.z, 0), 29.98)
    for i in range(16):                                            # cones
        t = rng.random()
        a = rng.uniform(0, TAU)
        r = 2.95 * (1 - t) ** 0.85 + 0.8
        z = 4.4 + 19.6 * t ** 0.94 - 0.35
        c.lathe([(0.0, -0.5), (0.2, -0.3), (0.22, 0.0), (0.08, 0.2)], 6, "trunk_d", at=(r * 0.9 * math.cos(a), r * 0.9 * math.sin(a), z), caps=False)
    tufts(c, rng, [(1.7, 0.6), (-1.5, 0.9), (0.4, -1.7), (-1.0, -1.4)], 0, 0.5)


# ---------------------------------------------------------------------------
# Rare
# ---------------------------------------------------------------------------

def deco_rose_arch(s, rng):
    k = s("Body")
    X, H = 3.1, 7.0
    for poly in cells(rng, (-2.5, -1.8, 2.5, 1.8), 9, 4):          # flagstones through it
        slab(k, rounded(inset(poly, 0.09), 0.18), 0.0, 0.12, rng.choice(("slab_a", "slab_b", "cob_b")), 0.04)
    for q in (-1, 1):
        for y in (-1.2, 1.2):
            k.box((0.8, 0.8, 0.55), (q * X, y, 0.275), "grey_s", 0.08)
            k.box((0.36, 0.36, H - 0.5), (q * X, y, H / 2 + 0.25), "white_w", 0.05)
        for i in range(5):
            k.box((0.12, 2.1, 0.14), (q * X, 0, 1.3 + i * 1.3), "white_w", 0.03)
        for y in (-0.5, 0.5):
            k.box((0.1, 0.12, 5.9), (q * X, y, 3.9), "white_w", 0.03)
    n = 14
    arc = lambda r, y: [(r * math.cos(math.pi * i / n), y, H + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for y in (-1.2, 1.2):
        k.tube(arc(X, y), 0.22, "white_w", 4, square=True)
        k.tube(arc(X - 0.62, y), 0.12, "white_w", 4, square=True)
        for i in range(1, n, 2):
            a = math.pi * i / n
            k.tube([((X - 0.62) * math.cos(a), y, H + (X - 0.62) * math.sin(a)), (X * math.cos(a), y, H + X * math.sin(a))], 0.08, "white_w", 4)
    for i in range(1, n):
        a = math.pi * i / n
        k.beam((X * math.cos(a), -1.35, H + X * math.sin(a)), (X * math.cos(a), 1.35, H + X * math.sin(a)), 0.16, 0.16, (math.cos(a), 0, math.sin(a)), "white_w", 0.03)
    spots = []
    for q in (-1, 1):
        for y, w in ((-1.2, 1), (1.2, -1), (0.0, 1)):
            pts = [(q * (X + 0.3), y * 0.9 + 0.2 * w, 0.1), (q * (X - 0.05), y + 0.25 * w, 1.6), (q * (X + 0.25), y - 0.25 * w, 3.2), (q * (X - 0.02), y + 0.2 * w, 4.9), (q * (X + 0.22), y - 0.2 * w, 6.6)]
            pts += [(q * (X + 0.16) * math.cos(a), y * (0.9 - 0.3 * a), H + (X + 0.16) * math.sin(a)) for a in (0.4, 0.8, 1.2, 1.6)]
            spots += climb(k, rng, pts, 0.07, 120, 0.44, 0.42)
    good = [(p, nn) for p, nn in spots if p.z > 0.8 and nn.z > -0.2]
    done = []
    for p, nn in rng.sample(good, len(good)):
        if len(done) < 62 and all((p - q).length > 0.62 for q in done):
            done.append(p)
            out = Vector((p.x if abs(p.x) > 1.5 else p.x * 0.4, p.y * 1.4, max(p.z - H, 0) * 1.2 + 0.3)).normalized()
            rose(k, p + out * 0.1, out, rng.uniform(0.27, 0.4), *rng.choice((("rose_r", "rose_r"), ("rose_p", "rose_p"), ("rose_w", "rose_p"), ("rose_r", "rose_p"))))
    for v in k.bm.verts:                                           # nothing outside the item
        v.co.z = max(v.co.z, 0)
        v.co.x, v.co.y = min(max(v.co.x, -4), 4), min(max(v.co.y, -2), 2)
    fly(s, "FlyA", "tulip_y", "daisy", 200)
    fly(s, "FlyB", "sky_f", "daisy", 150)


def deco_sundial(s, rng):
    k = s("Body")
    for i in range(8):                                             # a ring of slabs in the grass
        a = TAU * i / 8
        slab(k, rounded(inset([(1.05 * math.cos(a), 1.05 * math.sin(a)), (1.98 * math.cos(a), 1.98 * math.sin(a)), (1.98 * math.cos(a + TAU / 8), 1.98 * math.sin(a + TAU / 8)), (1.05 * math.cos(a + TAU / 8), 1.05 * math.sin(a + TAU / 8))], 0.05), 0.14), 0, 0.12, rng.choice(("slab_a", "slab_b", "cob_b")), 0.04)
    k.lathe([(1.2, 0.0), (1.2, 0.3), (1.12, 0.36), (0.92, 0.36), (0.92, 0.58), (0.84, 0.64), (0.0, 0.64)], 8, "sand_s", caps=False, rot=TAU / 16)
    prof = [(0.62, 0.64), (0.62, 0.74), (0.46, 0.86), (0.4, 1.2), (0.42, 1.6), (0.6, 1.82), (0.6, 1.9)]
    n = 24
    k.loft([[(r * (1 - (0.07 if j % 3 == 0 and 0.8 < z < 1.7 else 0)) * math.cos(TAU * j / n), r * (1 - (0.07 if j % 3 == 0 and 0.8 < z < 1.7 else 0)) * math.sin(TAU * j / n), z) for j in range(n)] for r, z in prof], "sand_s", caps=False)
    k.lathe([(0.6, 1.9), (0.92, 1.92), (0.96, 1.98), (0.96, 2.06), (0.9, 2.1), (0.0, 2.1)], 24, "bronze", caps=False)
    k.lathe([(0.82, 2.1), (0.82, 2.115), (0.0, 2.12)], 24, "patina", caps=False)
    for i in range(12):
        a = TAU * i / 12
        k.beam((0.6 * math.cos(a), 0.6 * math.sin(a), 2.13), (0.76 * math.cos(a), 0.76 * math.sin(a), 2.13), 0.06 if i % 3 else 0.11, 0.03, (0, 0, 1), "gold_b", 0.0)
    c = 3.02                                                       # the rings: one stands still, two turn inside it
    k.lathe([(0.9, -0.05), (0.9, 0.05), (0.8, 0.05), (0.8, -0.05)], 32, "bronze", closed=True, M=T((0, 0, c)) @ R(math.pi / 2, 4, "X"))
    for q in (-1, 1):
        k.tube([(q * 0.5, 0, 2.1), (q * 0.46, 0, 2.3)], 0.07, "bronze", 6)
    k.tube([(0, 0, 2.1), (0, 0, 2.2)], 0.16, "bronze", 8)
    for z in (-1, 1):
        ball(k, (0, 0, c + z * 0.86), 0.085, "gold_b", 8, 5)
    a = s("SundialRingA")
    a.lathe([(0.76, -0.045), (0.76, 0.045), (0.68, 0.045), (0.68, -0.045)], 30, "gold_a", closed=True, M=T((0, 0, c)) @ R(math.pi / 2, 4, "X") @ R(math.radians(0), 4, "Y"))
    a.lathe([(0.77, -0.045), (0.77, 0.045), (0.69, 0.045), (0.69, -0.045)], 30, "gold_a", closed=True, M=T((0, 0, c)) @ R(math.radians(23), 4, "Y"))
    b = s("SundialRingB")
    b.lathe([(0.63, -0.04), (0.63, 0.04), (0.56, 0.04), (0.56, -0.04)], 28, "patina", closed=True, M=T((0, 0, c)) @ R(math.radians(62), 4, "X"))
    ball(b, (0, 0, c), 0.21, "gold_b", 12, 8)
    for i in range(8):
        t = TAU * i / 8
        b.lathe([(0.055, 0.0), (0.0, 0.16)], 5, "gold_a", M=T((0, 0, c)) @ R(t, 4, "Y") @ T((0, 0, 0.2)), caps=False)
    tufts(k, rng, [(1.35, 1.1), (-1.3, 1.05), (-1.2, -1.2), (1.25, -1.15)], 0, 0.36)
    for x, y in ((1.05, 0.9), (-0.95, -1.0)):
        for i in range(3):
            stalk(k, rng, x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), 0.1, 0.36, ("daisy", "violet")[i % 2], "daisy", 0.13)


def shingled(k, rng, x0, x1, eave, ridge, rows, cols, keys, thick=0.16):
    """Shingles up one side of a roof, from eave to ridge (both (y, z))."""
    a, b = Vector((0, *eave)), Vector((0, *ridge))
    d = (b - a).normalized()
    up = Vector((0, -d.z, d.y)) if d.y > 0 else Vector((0, d.z, -d.y))
    if up.z < 0:
        up = -up
    w = (x1 - x0) / cols
    L = (b - a).length / rows
    for r in range(rows):
        off = 0.5 if r % 2 else 0.0
        for c in range(cols + (1 if off else 0)):
            c0, c1 = max(x0 + (c - off) * w, x0), min(x0 + (c - off + 1) * w, x1)
            if c1 - c0 < 0.1:
                continue
            p0, p1 = a + d * L * (r - 0.12), a + d * min(L * (r + 1.05), (b - a).length)
            x = (c0 + c1) / 2
            j = rng.uniform(-0.05, 0.05) * L if r else 0
            k.beam(p0 + up * thick * 1.1 + d * j + Vector((x, 0, 0)), p1 + up * thick * 0.35 + Vector((x, 0, 0)), c1 - c0 - 0.04, thick, up, rng.choice(keys), 0.03)


def land_shed(s, rng):
    k = s("Body")
    W, Dp, H = 8.6, 6.4, 5.6
    k.box((W + 0.3, Dp + 0.3, 0.4), (0, 0, 0.2), "grey_d", 0.08)
    for q in (-1, 1):                                              # walls: boards
        for i in range(11):
            w = W / 11
            k.box((w - 0.05, 0.22, H - 0.3), (-W / 2 + w * (i + 0.5), q * (Dp / 2 - 0.1), 0.3 + (H - 0.3) / 2), rng.choice(("shed_a", "shed_b")), 0.03)
        for i in range(8):
            w = Dp / 8
            y = -Dp / 2 + w * (i + 0.5)
            top = H + (1 - abs(y) / (Dp / 2)) * 3.1
            k.box((0.22, w - 0.05, top - 0.3), (q * (W / 2 - 0.1), y, 0.3 + (top - 0.3) / 2 - 0.15), rng.choice(("shed_a", "shed_b")), 0.03)
        for p in (-1, 1):
            k.box((0.42, 0.42, H + 0.1), (q * (W / 2 - 0.05), p * (Dp / 2 - 0.05), H / 2 + 0.1), "white_w", 0.05)
    rise, run = 3.35, Dp / 2 + 0.55
    for q in (-1, 1):
        shingled(k, rng, -W / 2 - 0.55, W / 2 + 0.55, (q * run, H - 0.42), (0, H + rise - 0.1), 7, 12, ("roof_r", "roof_r", "roof_s", "roof_t"))
        for e in (-1, 1):                                          # barge boards
            k.beam((e * (W / 2 + 0.6), q * run, H - 0.32), (e * (W / 2 + 0.6), 0, H + rise + 0.05), 0.4, 0.14, (e, 0, 0), "white_w", 0.03)
    k.box((W + 1.3, 0.4, 0.24), (0, 0, H + rise + 0.14), "roof_t", 0.06)
    y = -Dp / 2                                                    # door, window, box of flowers
    k.box((2.5, 0.16, 4.4), (-1.9, y - 0.04, 2.6), "white_w", 0.04)
    for i in range(4):
        k.box((0.5, 0.12, 4.0), (-2.7 + 0.535 * i, y - 0.14, 2.45), "teal_v", 0.03)
    for z in (1.2, 3.7):
        k.box((2.0, 0.08, 0.3), (-1.9, y - 0.23, z), "teal_v", 0.02)
        k.box((1.0, 0.05, 0.12), (-2.4, y - 0.29, z), "crate_iron", 0.01)
    ball(k, (-1.15, y - 0.3, 2.4), 0.12, "brass_l", 8, 5)
    k.box((2.6, 0.9, 0.24), (-1.9, y - 0.42, 0.12), "grey_s", 0.06)
    k.box((2.1, 0.1, 1.9), (2.1, y - 0.03, 3.3), "pane", 0.0)
    for x in (1.0, 2.1, 3.2):
        k.box((0.2, 0.18, 2.1), (x, y - 0.08, 3.3), "white_w", 0.03)
    for z in (2.3, 3.3, 4.3):
        k.box((2.4, 0.18, 0.2), (2.1, y - 0.09, z), "white_w", 0.03)
    k.box((2.5, 0.5, 0.42), (2.1, y - 0.32, 1.94), "teal_p", 0.04)
    for i in range(9):
        stalk(k, rng, 1.05 + 0.26 * i, y - 0.34 + rng.uniform(-0.08, 0.08), 2.12, rng.uniform(0.25, 0.42), ("gera", "daisy", "rose_p")[i % 3], "five", 0.17)
        leaf(k, Vector((1.05 + 0.26 * i, y - 0.5, 2.14)), Vector((0, -0.8, 0.5)).normalized(), Vector((0, -1, -0.5)), 0.32, 0.2, "lf_b")
    k.tube([(3.95, y - 0.5, 0.05), (3.7, y - 0.12, 4.3)], 0.07, "board_c", 6)                              # rake and spade
    k.box((0.95, 0.12, 0.12), (3.7, y - 0.14, 4.3), "crate_iron", 0.02)
    for i in range(6):
        k.box((0.05, 0.3, 0.06), (3.32 + 0.15 * i, y - 0.25, 4.27), "crate_iron", 0.0)
    k.lathe([(0.42, 0.0), (0.5, 0.75), (0.44, 0.75), (0.38, 0.1)], 12, "pot", at=(0.55, y - 0.42, 0), caps=False)
    bush(k, rng, (0.55, y - 0.42, 0.95), 0.42, spacing=0.2, length=0.3)
    for q, z in ((1, 6.7), (-1, 6.7)):                             # a round window in each gable
        k.lathe([(0.5, 0.0), (0.68, 0.0), (0.68, 0.14), (0.5, 0.14)], 16, "white_w", closed=True, M=T((q * (W / 2 + 0.0), 0, z)) @ R(q * math.pi / 2, 4, "Y"))
        k.lathe([(0.52, 0.06), (0.0, 0.06)], 16, "pane", M=T((q * (W / 2 + 0.0), 0, z)) @ R(q * math.pi / 2, 4, "Y"), caps=False)
    k.tube([(-2.6, 0, H + rise + 0.1), (-2.6, 0, 9.62)], 0.07, "crate_iron", 6)
    v = s("ShedVane")
    def vane(m):
        m.tube([(-0.85, 0, 0), (0.85, 0, 0)], 0.045, "bronze", 6)
        fin(m, [(0.7, 0, -0.2), (1.15, 0, 0), (0.7, 0, 0.2)], "bronze", 0.05)
        fin(m, [(-0.8, 0, -0.2), (-0.6, 0, 0), (-0.8, 0, 0.2), (-1.15, 0, 0.2), (-1.0, 0, 0), (-1.15, 0, -0.2)], "bronze", 0.05)
        fin(m, [(-0.5, 0, 0.5), (-0.75, 0, 0.95), (-0.35, 0, 0.8), (0.05, 0, 0.62), (0.22, 0, 1.0), (0.4, 0, 1.02), (0.52, 0, 0.86), (0.4, 0, 0.74), (0.34, 0, 0.42), (0.1, 0, 0.16), (-0.2, 0, 0.16)], "gold_a", 0.06)   # a hen
        fin(m, [(0.2, 0, 1.0), (0.24, 0, 1.16), (0.32, 0, 1.06), (0.38, 0, 1.18), (0.44, 0, 1.0)], "gera", 0.05)
    moved(v, T((-2.6, 0, 9.62)), vane)
    tufts(k, rng, [(-4.4, -3.3), (4.45, 0.5), (4.4, 2.8), (-4.45, 1.2), (0.0, 3.45), (-2.5, 3.45), (2.6, 3.45)], 0, 0.45)


# ---------------------------------------------------------------------------
# Epic, Legendary, Mythic
# ---------------------------------------------------------------------------

def potted(k, rng, x, y, z, r, key):
    k.lathe([(r * 0.68, 0.0), (r * 0.95, r * 1.2), (r * 1.08, r * 1.2), (r * 1.08, r * 1.5), (r * 0.9, r * 1.5), (0.0, r * 1.4)], 10, rng.choice(("pot", "pot_d", "glaze")), at=(x, y, z), caps=False)
    spots = bush(k, rng, (x, y, z + r * 2.3), r * 1.15, spacing=r * 0.66, length=r * 1.0)
    for p, n in rng.sample(spots, min(len(spots), 9)):
        if n.z > 0:
            bloom(k, p + n * r * 0.35, n, r * 0.36, key)


def deco_greenhouse(s, rng):
    k, g = s("Body"), s("Glass")
    X, Y, P, E, RZ = 6.2, 4.2, 1.5, 7.0, 10.9                       # half width, half depth, plinth, eaves, ridge
    k.box((2 * X + 0.5, 2 * Y + 0.5, 0.2), (0, 0, 0.1), "slab_b", 0.05)
    for i in range(9):                                             # a brick walk inside
        for j in range(4):
            k.box((0.52, 0.9, 0.08), (-0.84 + 0.56 * j, -Y + 0.4 + 0.94 * i, 0.22), rng.choice(("brick_a", "brick_b", "brick_c")), 0.02)
    def plinth(x0, y0, x1, y1):
        L = math.dist((x0, y0), (x1, y1))
        n = max(2, round(L / 1.25))
        M = T((x0, y0, 0)) @ R(math.atan2(y1 - y0, x1 - x0), 4, "Z")
        for r in range(3):
            for i in range(n + (r % 2)):
                a, b = max((i - 0.5 * (r % 2)) * L / n, 0), min((i + 1 - 0.5 * (r % 2)) * L / n, L)
                k.box((b - a - 0.03, 0.5, 0.42), ((a + b) / 2, 0, 0.2 + 0.43 * (r + 0.5)), rng.choice(("brick_a", "brick_a", "brick_b", "brick_c")), 0.04, M=M)
        k.box((L + 0.1, 0.64, 0.16), (L / 2, 0, P + 0.06), "sand_s", 0.04, M=M)
    plinth(-X, Y, X, Y), plinth(-X, -Y, -X, Y), plinth(X, -Y, X, Y), plinth(-X, -Y, -1.45, -Y), plinth(1.45, -Y, X, -Y)
    bar = lambda a, b, w=0.2, key="white_w": k.beam(a, b, w, w, (0.3, 0.7, 0.2), key, 0.03)
    xs = [-X, -3.8, -1.45, 1.45, 3.8, X]
    for x in xs:
        for y in (-Y, Y):
            bar((x, y, P if not (abs(x) < 2 and y < 0) else 0.2), (x, y, E), 0.24)
        for q in (-1, 1):
            bar((x, q * Y, E), (x, 0, RZ), 0.2)
    for q in (-1, 1):
        for y in (-1.4, 1.4):
            bar((q * X, y, P), (q * X, y, E + (RZ - E) * (1 - abs(y) / Y)), 0.2)
        bar((q * X, 0, E), (q * X, 0, RZ), 0.2)
        bar((q * X, -Y, 4.3), (q * X, Y, 4.3), 0.14)
        k.box((0.36, 2 * Y + 0.4, 0.3), (q * X, 0, E), "white_w", 0.05)
        k.box((2 * X + 0.4, 0.36, 0.3), (0, q * Y, E), "white_w", 0.05)
        mid = Vector((0, q * Y / 2, (E + RZ) / 2))
        bar((-X, mid.y, mid.z), (X, mid.y, mid.z), 0.14)
        g.box((0.06, 2 * Y - 0.1, E - P - 0.1), (q * X, 0, (E + P) / 2), "Glass", 0.0)
        g.prism([(-Y, E), (Y, E), (0, RZ)], q * X - 0.03, q * X + 0.03, "Glass", "X")
    bar((-X, Y, 4.3), (X, Y, 4.3), 0.14)
    for q in (-1, 1):
        bar((q * 1.45, -Y, 4.3), (q * X, -Y, 4.3), 0.14)
        g.box((X - 1.5, 0.06, E - P - 0.1), (q * (X + 1.45) / 2, -Y, (E + P) / 2), "Glass", 0.0)
    g.box((2 * X - 0.1, 0.06, E - P - 0.1), (0, Y, (E + P) / 2), "Glass", 0.0)
    k.box((2 * X + 0.6, 0.36, 0.3), (0, 0, RZ), "white_w", 0.05)
    for i in range(13):                                            # cresting
        x = -X + 2 * X * i / 12
        k.lathe([(0.05, 0.0), (0.05, 0.3), (0.12, 0.4), (0.0, 0.62)] if i % 6 else [(0.09, 0.0), (0.09, 0.6), (0.24, 0.86), (0.26, 1.0), (0.1, 1.24), (0.0, 1.8)], 6, "white_w" if i % 6 else "gold_a", at=(x, 0, RZ + 0.1), caps=False)
    # roof panes: whole but for one vent on each side of the ridge
    def pane(kit, key, x0, x1, q, t0, t1, lift=0.0):
        a, b = Vector((0, q * Y, E)), Vector((0, 0, RZ))
        p0, p1 = a.lerp(b, t0), a.lerp(b, t1)
        n = Vector((0, q * (RZ - E), Y)).normalized()
        kit.beam(p0 + n * lift + Vector(((x0 + x1) / 2, 0, 0)), p1 + n * lift + Vector(((x0 + x1) / 2, 0, 0)), x1 - x0, 0.06, n, key, 0.0)
    for q, x in ((-1, -3.8 + 0.6), (1, 3.8 - 0.6)):
        lo, hi = (x - 1.2, x + 1.2)
        for a, b in ((-X, lo), (hi, X)):
            pane(g, "Glass", a, b, q, 0.0, 0.98)
        pane(g, "Glass", lo, hi, q, 0.0, 0.55)
        side = "L" if q < 0 else "R"
        vent, gl = s("Vent" + side), s("Glass" + side)
        pane(gl, "Glass" + side, lo + 0.1, hi - 0.1, q, 0.56, 0.95, 0.12)
        for a, b in ((lo, lo + 0.18), (hi - 0.18, hi)):
            pane(vent, "teal_p", a, b, q, 0.53, 0.97, 0.12)
        for t0, t1 in ((0.53, 0.57), (0.93, 0.97)):
            pane(vent, "teal_p", lo, hi, q, t0, t1, 0.13)
    # doors, standing open
    for q in (-1, 1):
        M = T((q * 1.36, -Y, 0.24)) @ R(q * math.radians(152), 4, "Z") @ T((-q * 0.66, 0, 0))
        k.box((1.3, 0.1, 1.0), (0, 0, 0.5), "teal_v", 0.03, M=M)
        for x in (-0.6, 0.6):
            k.box((0.13, 0.12, 4.4), (x, 0, 2.2), "teal_v", 0.03, M=M)
        for z in (2.6, 4.35):
            k.box((1.3, 0.12, 0.13), (0, 0, z), "teal_v", 0.03, M=M)
    bar((-1.45, -Y, 4.75), (1.45, -Y, 4.75), 0.2)
    g.box((2.7, 0.06, 2.1), (0, -Y, 5.9), "Glass", 0.0)
    k.box((3.4, 0.5, 0.3), (0, -Y - 0.45, 0.15), "sand_s", 0.05)
    k.lathe([(0.0, 0.0), (0.62, 0.0), (0.62, 0.12), (0.0, 0.16)], 14, "gold_a", M=T((0, -Y - 0.1, 5.9)) @ R(math.pi / 2, 4, "X"), caps=False)   # a sunburst over the door
    for i in range(12):
        a = TAU * i / 12
        k.beam((0.6 * math.cos(a), -Y - 0.12, 5.9 + 0.6 * math.sin(a)), (0.94 * math.cos(a), -Y - 0.12, 5.9 + 0.94 * math.sin(a)), 0.13, 0.06, (0, -1, 0), "gold_b", 0.0)
    # benches and plants
    for x, y, w, d in ((0, 3.2, 10.6, 1.4), (-5.1, -0.3, 1.4, 4.6), (5.1, -0.3, 1.4, 4.6)):
        k.box((w, d, 0.16), (x, y, 2.4), "board_a" if w < 3 else "edge_wood", 0.03)
        k.box((w - 0.4, d - 0.3, 0.1), (x, y, 1.0), "board_b" if w < 3 else "edge_wood", 0.03)
        for a in (-1, 1):
            for b in (-1, 1):
                k.box((0.18, 0.18, 2.2), (x + a * (w / 2 - 0.15), y + b * (d / 2 - 0.15), 1.3), "edge_wood_v", 0.03)
    blooms = ("gera", "rose_p", "tulip_y", "violet", "sky_f", "daisy")
    for i, (x, y) in enumerate([(-4.4, 3.2), (-2.6, 3.2), (-0.9, 3.2), (0.9, 3.2), (2.6, 3.2), (4.4, 3.2), (-5.1, 1.2), (-5.1, -0.4), (-5.1, -2.0), (5.1, 1.2), (5.1, -0.4), (5.1, -2.0)]):
        potted(k, rng, x, y, 2.48, rng.uniform(0.36, 0.46), blooms[i % 6])
    for q in (-1, 1):                                              # clipped balls by the door
        k.lathe([(0.5, 0.0), (0.68, 1.0), (0.76, 1.0), (0.76, 1.2), (0.6, 1.2), (0.0, 1.1)], 12, "pot", at=(q * 2.3, -Y - 0.02 - 0.0, 0) if False else (q * 3.0, -2.9, 0.2), caps=False)
        bush(k, rng, (q * 3.0, -2.9, 2.2), 0.85, spacing=0.3, length=0.42)
    b = s("GreenBasket")
    b.tube([(0, 0, 10.62), (0, 0, 8.3)], 0.04, "crate_iron", 5)
    for i in range(3):
        a = TAU * i / 3
        b.tube([(0, 0, 8.3), (0.62 * math.cos(a), 0.62 * math.sin(a), 7.5)], 0.03, "crate_iron", 4)
    b.lathe([(0.0, 6.9), (0.4, 7.0), (0.66, 7.5), (0.58, 7.5), (0.0, 7.4)], 12, "trunk", caps=False)
    bush(b, rng, (0, 0, 7.62), 0.6, spacing=0.24, length=0.4)
    for i in range(12):
        a = TAU * i / 12
        L = rng.uniform(0.7, 1.3)
        for q in range(4):
            leaf(b, Vector((0.66 * math.cos(a), 0.66 * math.sin(a), 7.55 - L * q / 4)), Vector((math.cos(a), math.sin(a), 0.1)).normalized(), Vector((0, 0, -1)), 0.34, 0.2, rng.choice(GREENS), 0.2)
        bloom(b, (0.72 * math.cos(a), 0.72 * math.sin(a), 7.62 - 0.4 * (i % 2)), (math.cos(a), math.sin(a), 0.4), 0.17, ("rose_p", "daisy")[i % 2])


def big_trunk(k, pts, rad, key="trunk", roots=7, reach=3.0, sides=14, twist=0.0):
    """A thick trunk with ridges that run down into roots."""
    line = curve(pts, 11)
    rings = []
    for i, p in enumerate(line):
        t = i / 10
        x = t * (len(rad) - 1)
        q = min(int(x), len(rad) - 2)
        r = rad[q] + (rad[q + 1] - rad[q]) * (x - q)
        rings.append([(p.x + r * (1 + 0.09 * math.cos(roots * (a + twist * t))) * math.cos(a), p.y + r * (1 + 0.09 * math.cos(roots * (a + twist * t))) * math.sin(a), p.z) for a in [TAU * j / (roots * 3) for j in range(roots * 3)]])
    k.loft(rings, key)
    r0 = rad[0]
    for i in range(roots):
        a = TAU * i / roots
        b = a + 0.16 * (-1) ** i
        L = reach * (1 + 0.14 * math.sin(3 * i + 1))
        k.tube(curve([(r0 * 0.6 * math.cos(a), r0 * 0.6 * math.sin(a), r0 * 1.3), (r0 * 1.1 * math.cos(a), r0 * 1.1 * math.sin(a), r0 * 0.44), ((r0 + L) * 0.68 * math.cos(b), (r0 + L) * 0.68 * math.sin(b), 0.2),
                      (L * 0.86 * math.cos(b + 0.1 * (-1) ** i), L * 0.86 * math.sin(b + 0.1 * (-1) ** i), 0.12), (L * math.cos(b), L * math.sin(b), 0.03)], 10),
               [r0 * f for f in (0.3, 0.33, 0.32, 0.28, 0.23, 0.18, 0.14, 0.1, 0.065, 0.02)], key, 8)
    for v in k.bm.verts:                                           # the roots run into the ground, not through it
        v.co.z = max(v.co.z, 0)


def squashed(d, by):
    """How far off a flattened ball something is, measured as if it were round."""
    return Vector((d.x, d.y, d.z / by))


def fallen(k, rng, n, r, keys, size=0.62):
    for _ in range(n):
        a, d = rng.uniform(0, TAU), r * math.sqrt(rng.random())
        t = rng.uniform(0, TAU)
        if d > 1.6:
            leaf(k, Vector((d * math.cos(a), d * math.sin(a), 0.05)), Vector((0, 0, 1)), Vector((math.cos(t), math.sin(t), 0)), size, size * 0.66, rng.choice(keys), 0.12)


def deco_golden_maple(s, rng):
    c = s("Canopy")                                                # the trunk is READY's
    blobs = [((0, 0, 17.6), 4.3), ((4.6, -0.8, 13.6), 3.7), ((-4.6, -0.8, 14.0), 3.8), ((0.8, 4.4, 14.0), 3.8), ((0.4, -4.4, 14.4), 3.8), ((2.8, -2.8, 17.0), 3.2), ((-2.8, 2.4, 17.4), 3.4), ((-3.4, -3.6, 12.6), 2.6), ((3.8, 3.4, 13.0), 2.8)]
    start = len(c.bm.faces)
    for at, r in blobs:
        ball(c, at, r * 0.95, "gld_core", 12, 8, 0.86, wob=lambda d: 1 + 0.06 * math.sin(4 * d.x + 5 * d.z) + 0.05 * math.cos(5 * d.y))
    inside = lambda p, n: all(squashed(p - Vector(at), 0.86).length > r * 0.86 for at, r in blobs) and n.z > -0.75
    coat(c, rng, start, GOLDS, 0.6, 1.0, 0.72, lift=0.42, lit="gld_c", soft=(0, 0, 12), keep=inside)
    for v in c.bm.verts:
        v.co.x, v.co.y, v.co.z = min(max(v.co.x, -8.98), 8.98), min(max(v.co.y, -8.98), 8.98), min(v.co.z, 21.98)
    for name, at in LEAVES.items():
        q = s(name)
        leaf(q, Vector(at) + Vector((0, 0.42, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)), 0.9, 0.66, GOLDS[ord(name[-1]) % 3], 0.05, 0.12)
        leaf(q, Vector(at) + Vector((0, 0.42, 0)), Vector((0, 0, -1)), Vector((0, -1, 0)), 0.9, 0.66, GOLDS[ord(name[-1]) % 3], -0.05, 0.12)
    sw = s("MapleSwing")                                           # a swing from the long branch
    for x in (4.5, 5.9):
        sw.tube([(x, -1.2, 10.3), (x, -1.2, 2.1)], 0.07, "rope", 6)
        sw.tube([(x, -1.55, 2.02), (x, -1.2, 2.2), (x, -0.85, 2.02)], 0.06, "rope", 5)
    sw.box((2.2, 0.95, 0.18), (5.2, -1.2, 1.94), "board_c", 0.05)
    fallen(c, rng, 110, 7.2, GOLDS + ("gld_c",))
    tufts(c, rng, [(2.4, 1.6), (-2.6, 1.0), (-1.6, -2.6), (1.4, -2.9), (0.3, 3.2)], 0, 0.5)


def spirit(k, at, yaw, h=1.0, tilt=0.0):
    """One of the forest's little ones: a round-headed, bean-bodied thing with holes for a face."""
    def body(m):
        m.lathe([(0.0, 0.0), (0.2, 0.02), (0.27, 0.14), (0.24, 0.4), (0.15, 0.58), (0.0, 0.62)], 12, "spirit_w", caps=False)
        for q in (-1, 1):
            m.tube([(q * 0.18, 0, 0.44), (q * 0.36, -0.06, 0.3), (q * 0.4, -0.1, 0.16)], [0.07, 0.06, 0.035], "spirit_w", 6)
            ball(m, (q * 0.12, -0.02, 0.0), 0.11, "spirit_w", 8, 5, 0.6)
        def head(n):
            ball(n, (0, 0, 0.3), 0.36, "spirit_w", 14, 9, 0.88, wob=lambda d: 1 + 0.08 * max(d.x, 0) - 0.05 * max(-d.x, 0))
            for x, z, r in ((-0.14, 0.36, 0.062), (0.15, 0.33, 0.075), (0.02, 0.17, 0.045)):
                ball(n, (x, -0.335, z), r, "bead", 8, 5)
            for q in (-1, 1):
                ball(n, (q * 0.24, -0.26, 0.2), 0.05, "cheek", 6, 4)
            fin(n, [(0, 0.02, 0.6), (0.06, 0.02, 0.72), (0.2, 0.02, 0.8), (0.12, 0.02, 0.66)], "sp_b", 0.03)      # a sprout
            fin(n, [(0, 0.02, 0.6), (-0.06, 0.02, 0.74), (-0.18, 0.02, 0.84), (-0.12, 0.02, 0.68)], "sp_c", 0.03)
        moved(m, T((0, 0, 0.56)) @ R(tilt, 4, "Y"), head)
    moved(k, T(at) @ R(yaw, 4, "Z") @ Matrix.Scale(h, 4) @ T((0, 0, -0.6)), body)


def deco_spirit_tree(s, rng):
    """A pale old tree that sleeps, wakes, looks about and nods off again."""
    k = s("Body")
    rad, line, twist = [2.6, 2.2, 2.1, 1.35], [(0, 0.2, 0), (0, 0.1, 3), (0, 0, 6), (0.1, 0.1, 9.4)], 0.7
    big_trunk(k, line, rad, "sp_bark", 9, 5.8, twist=twist)
    (ex, ey, ez) = EYES["R"]
    for q in (-1, 1):
        ring = lambda r, y, n=20: [(q * ex + r * math.cos(TAU * i / n), ey + y + 0.1 * (1 + math.cos(TAU * i / n) * q) * 0.9, ez + r * 0.98 * math.sin(TAU * i / n)) for i in range(n)]
        k.loft([ring(0.98, 0.5), ring(0.96, 0.06), ring(0.87, -0.1), ring(0.75, -0.08), ring(0.7, 0.14), ring(0.66, 0.4)], "sp_bark", caps=False)   # a knothole round each eye
        ball(k, (q * ex, ey + 0.42, ez), 0.72, "sp_dark", 16, 8, 1.0)
        ball(s("SpiritEyes"), (q * ex, ey + 0.1, ez), 0.58, "SpiritEyes", 18, 11, 1.02)
        ball(k, (q * (ex - 0.05), ey - 0.22, ez - 0.02), 0.34, "sp_pupil", 14, 8, 1.15, wob=lambda d: 0.92)
        ball(s("SpiritEyes"), (q * (ex - 0.05) + 0.13, ey - 0.5, ez + 0.17), 0.1, "SpiritEyes", 8, 5)
        lid = s("SpiritLid" + ("R" if q > 0 else "L"))             # half a ball in front of the eye, which turns up into the trunk
        rr = 0.76
        rows = [[(q * ex + rr * math.sin(t) * math.cos(u), ey + 0.06 - rr * math.cos(t), ez + rr * math.sin(t) * math.sin(u)) for u in [TAU * j / 18 for j in range(18)]] for t in [math.radians(d) for d in (88, 70, 50, 30, 10)]]
        lid.loft(rows, "sp_lid", caps=False)
        lid.bm.faces.new([lid.bm.verts.new(P) for P in rows[-1]]).material_index = lid.mi("sp_lid")
        lash = [math.radians(200 + 14 * j) for j in range(11)]     # the sleepy line it closes on
        lid.tube([(q * ex + 0.6 * math.cos(u), ey + 0.06 - math.sqrt(max(rr * rr - 0.36 * math.cos(u) ** 2 - (0.36 * math.sin(u)) ** 2, 0.02)) - 0.01, ez + 0.36 * math.sin(u)) for u in lash], [0.03] + [0.06] * 9 + [0.03], "sp_dark", 6)
        ball(k, (q * 1.6, -1.72, 4.68), 0.36, "sp_blush", 12, 6, 0.72, wob=lambda d: 1 - 0.25 * abs(d.y))
        for i in range(9):                                         # brows of moss
            x = q * (0.42 + 1.15 * i / 8)
            leaf(k, Vector((x, ey - 0.02 + 0.06 * i, ez + 1.06 + 0.16 * math.sin(math.pi * i / 8))), Vector((0, -1, 0.3)).normalized(), Vector((q * 0.9, 0, -0.35)), 0.62, 0.34, ("sp_a", "sp_b", "sp_c")[i % 3], 0.4)
    k.lathe([(0.3, 0.0), (0.27, 0.22), (0.2, 0.36), (0.0, 0.42)], 10, "sp_bark", M=T((0, -2.12, 5.05)) @ R(math.radians(80), 4, "X"), caps=False)   # the stub of a twig for a nose
    leaf(k, Vector((0.06, -2.48, 5.17)), Vector((0, -0.4, 1)).normalized(), Vector((1, -0.3, 0.3)), 0.5, 0.3, "sp_c", 0.5)
    smile = curve([(-0.92, -2.12, 4.5), (-0.55, -2.36, 4.14), (0, -2.46, 4.0), (0.55, -2.36, 4.14), (0.92, -2.12, 4.5)], 11)
    k.tube(smile, [0.03, 0.07, 0.085, 0.09, 0.09, 0.09, 0.09, 0.09, 0.085, 0.07, 0.03], "sp_dark", 7)
    for q in (-1, 1):
        ball(k, (q * 0.97, -2.08, 4.56), 0.13, "sp_bark", 8, 5)
    m = s("SpiritMouth")                                           # wide open, waiting inside the trunk
    ball(m, (0, -1.2, 4.24), 0.6, "sp_dark", 16, 8, 0.6, wob=lambda d: 1.0 if d.z < 0.1 else 0.72)
    ball(m, (0, -1.38, 4.1), 0.36, "sp_blush", 12, 6, 0.5)
    for i in range(16):                                            # a little beard of moss
        x = rng.uniform(-0.75, 0.75)
        leaf(k, Vector((x, -2.3 + 0.16 * x * x, 3.36 - rng.uniform(0, 0.45) + 0.25 * x * x)), Vector((0, -1, 0.2)).normalized(), Vector((-0.2 * x, 0, -1)), 0.72, 0.34, rng.choice(("sp_a", "sp_b", "sp_c")), 0.16)
    v = s("SpiritVein")                                            # light climbing the ridges of the bark
    along = curve(line, 11)
    def on_ridge(i, z):
        t = z / 9.4
        x = min(t * 3, 2.999)
        r = rad[int(x)] + (rad[int(x) + 1] - rad[int(x)]) * (x - int(x))
        a = TAU * i / 9 - twist * t
        c = along[min(round(t * 10), 10)]
        return Vector((c.x + r * 1.085 * math.cos(a), c.y + r * 1.085 * math.sin(a), z)), a
    for i in range(9):
        top = 8.6 - 1.4 * (i % 3)
        low = 1.9
        pts = [on_ridge(i, low + (top - low) * j / 11)[0] for j in range(12)]
        if any(abs(P.x) < 2.0 and P.y < -0.9 and 2.2 < P.z < 7.3 for P in pts):
            continue
        v.tube(pts, [0.03] + [0.1 - 0.004 * j for j in range(10)] + [0.02], "SpiritVein", 6)
        for j in (3, 6, 8):                                        # short side shoots
            P, a = on_ridge(i, low + (top - low) * j / 11)
            side = Vector((-math.sin(a), math.cos(a), 0)) * (-1) ** j
            v.tube([P, P + side * 0.3 + Vector((0, 0, 0.3)) - Vector((math.cos(a), math.sin(a), 0)) * 0.05, P + side * 0.42 + Vector((0, 0, 0.75)) - Vector((math.cos(a), math.sin(a), 0)) * 0.12], [0.07, 0.055, 0.015], "SpiritVein", 5)
    c, b = s("SpiritCrown"), s("SpiritBuds")
    for pts in (((0, 0, 8.4), (2.8, -0.6, 10.6), (5.2, -1.4, 12.2)), ((0, 0, 8.4), (-2.8, -0.8, 10.8), (-5.2, -1.4, 12.4)), ((0, 0, 8.6), (0.6, 2.8, 11), (0.8, 5, 12.6)), ((0, 0, 9), (0, 0, 12), (0, 0, 15))):
        c.tube(curve(pts, 7), [0.95, 0.8, 0.66, 0.54, 0.42, 0.3, 0.18], "sp_bark", 9)
    blobs = [((0, 0.2, 16.2), 3.7), ((4.4, -1.0, 13.8), 3.2), ((-4.4, -1.0, 14.0), 3.2), ((0.6, 4.2, 13.8), 3.4), ((0.2, -3.2, 14.8), 3.0), ((-3.4, 3.2, 14.6), 2.7), ((3.6, 3.2, 14.4), 2.7)]
    start = len(c.bm.faces)
    for at, r in blobs:
        ball(c, at, r * 0.95, "sp_core", 12, 8, 0.8, wob=lambda d: 1 + 0.06 * math.sin(4 * d.x + 5 * d.z))
    outside = lambda p, n: all(squashed(p - Vector(at), 0.8).length > r * 0.84 for at, r in blobs) and n.z > -0.8
    spots = coat(c, rng, start, ("sp_a", "sp_b", "sp_b", "sp_d"), 0.58, 0.98, 0.6, lift=0.42, lit="sp_c", soft=(0, 0, 12), keep=outside)
    for p, n in rng.sample(spots, 60):
        ball(b, p + n * 0.3, rng.uniform(0.13, 0.22), "SpiritBuds", 6, 4)
    for i in range(20):                                            # strings of light hanging from the crown
        a = TAU * i / 20
        r = 4.2 + 2.0 * math.sin(2.3 * i)
        x, y = r * math.cos(a), r * math.sin(a) * 0.95
        if y < -2.4 and abs(x) < 2.6:
            continue
        z = 12.0
        L = 1.6 + 1.6 * abs(math.sin(1.7 * i))
        c.tube([(x, y, z + 0.6), (x, y, z - L)], 0.02, "sp_c", 4)
        for q in range(4):
            ball(b, (x, y, z - L * (q + 1) / 4), 0.075 + 0.02 * q, "SpiritBuds", 6, 4)
            leaf(c, Vector((x, y, z - L * (q + 0.5) / 4)), Vector((math.cos(a), math.sin(a), 0)), Vector((0.3, 0.2, -1)), 0.4, 0.17, "sp_c", 0.3)
    for vv in list(c.bm.verts) + list(b.bm.verts):
        vv.co.x, vv.co.y, vv.co.z = min(max(vv.co.x, -7.98), 7.98), min(max(vv.co.y, -7.98), 7.98), min(vv.co.z, 19.98)
    for name, at in SPIRITS.items():
        yaw = math.atan2(-at[0], at[1]) * 0.6 if at[1] < 0 else math.atan2(at[1], at[0]) + math.pi / 2
        spirit(s(name), at, yaw, {"A": 1.6, "B": 1.35, "C": 1.4, "D": 1.75}[name[-1]], {"A": 0.18, "B": -0.22, "C": 0.1, "D": 0.0}[name[-1]])
    for i in range(16):                                            # glowing mushrooms and ferns among the roots
        a = TAU * i / 16 + rng.uniform(-0.1, 0.1)
        r = rng.uniform(3.4, 6.4)
        x, y, h = r * math.cos(a), r * math.sin(a), rng.uniform(0.3, 0.7)
        k.tube([(x, y, 0), (x, y, h)], 0.07, "spirit_w", 6)
        b.lathe([(0.0, h + 0.2), (0.16, h + 0.15), (0.26, h), (0.1, h + 0.02)], 9, "SpiritBuds", at=(x, y, 0), caps=False)
        for q in range(5):
            t = TAU * q / 5 + a
            leaf(k, Vector((x + 0.5, y + 0.3, 0.02)), Vector((0, 0, 1)), Vector((math.cos(t), math.sin(t), 0)), 0.75, 0.22, rng.choice(("sp_a", "lf_b", "moss")), 0.8)
    tufts(k, rng, [(rng.uniform(-6.5, 6.5), rng.uniform(-6.5, 6.5)) for _ in range(22)], 0, 0.5)


# ---------------------------------------------------------------------------
# The crate
# ---------------------------------------------------------------------------

def sign(plate, disc, below):
    """A sunflower over a hedge."""
    plate(disc, 0.045, "sign_sky", 0.045)
    plate(below(lambda x: -0.46 + 0.05 * math.sin(9 * x)), 0.07, "sign_hill2")
    plate(rect(-0.05, -0.75, 0.05, 0.1), 0.085, "sign_hill")
    for q in (-1, 1):
        plate([(0, -0.5), (q * 0.42, -0.36), (q * 0.5, -0.14), (q * 0.16, -0.26)][::q], 0.095, "sign_hill")
    for i in range(12):
        a = TAU * i / 12
        w = TAU / 12 * 0.52
        plate([(0.2 * math.cos(a - w), 0.16 + 0.2 * math.sin(a - w)), (0.44 * math.cos(a - w * 0.8), 0.16 + 0.44 * math.sin(a - w * 0.8)), (0.64 * math.cos(a), 0.16 + 0.64 * math.sin(a)), (0.44 * math.cos(a + w * 0.8), 0.16 + 0.44 * math.sin(a + w * 0.8)), (0.2 * math.cos(a + w), 0.16 + 0.2 * math.sin(a + w))], 0.11 + 0.008 * (i % 2), ("gld_b", "sign_sun")[i % 2])
    plate(circle(0, 0.16, 0.25, 16), 0.135, "tess_seed")
    plate(circle(0, 0.16, 0.15, 12), 0.142, "tess_seed_l")


def lid_top(lid, z, rng):
    """A bed of flowers, thick with leaves."""
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), z + 0.3, "dirt")
    keys = ("gera", "tulip_y", "rose_p", "daisy", "violet", "sky_f")
    for _ in range(120):
        a = rng.uniform(0, TAU)
        leaf(lid, Vector((rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), z + 0.3)), Vector((0, 0, 1)), Vector((math.cos(a), math.sin(a), 0)), rng.uniform(0.25, 0.42), 0.18, rng.choice(GREENS + ("lf_c",)), 0.5)
    for i in range(5):
        for j in range(5):
            x, y = -1.3 + 0.65 * i + rng.uniform(-0.1, 0.1), -1.3 + 0.65 * j + rng.uniform(-0.1, 0.1)
            bloom(lid, (x, y, z + rng.uniform(0.46, 0.55)), (rng.uniform(-0.2, 0.2), rng.uniform(-0.4, 0.0), 1), rng.uniform(0.19, 0.27), keys[(i * 2 + j * 3) % 6], "lily_heart", 6)


def crate_garden(s, rng):
    D.crate(s, rng, sign, lid_top)


D.B.PAINTS.update({
    "coat": D.sol((52, 110, 170), (86, 148, 206), 1.0), "coat_d": D.sol((96, 74, 58), (126, 100, 78), 1.0), "skin": D.sol((246, 194, 158), (255, 220, 190), 1.0), "cheek": D.sol((240, 140, 122), (252, 172, 150), 1.0),
    "hat": D.sol((204, 38, 40), (238, 72, 58), 1.0), "hat_d": D.sol((168, 26, 34), (200, 46, 46), 1.0),
    "teal_p": ("planks", dict(c0=(92, 170, 160), c1=(126, 200, 184), w=0.5, mode="h", gap=(58, 118, 114), grain=0.5)), "teal_v": ("planks", dict(c0=(70, 146, 140), c1=(100, 176, 164), w=7.0, mode="v", gap=(58, 118, 114), grain=0.6)),
    "green_p": ("planks", dict(c0=(86, 146, 104), c1=(118, 176, 126), w=7.0, mode="h", gap=(56, 100, 70), grain=0.7)), "shutter_blue_p": ("planks", dict(c0=(98, 150, 196), c1=(130, 180, 216), w=7.0, mode="h", gap=(62, 92, 128), grain=0.7)),
    "edge_wood_v": ("planks", dict(c0=(134, 94, 62), c1=(172, 126, 84), w=7.0, mode="v", gap=(90, 62, 44), grain=1.1)),
    "shed_a": ("planks", dict(c0=(196, 96, 70), c1=(224, 128, 94), w=7.0, mode="v", gap=(110, 50, 42), grain=0.9)), "shed_b": ("planks", dict(c0=(180, 84, 62), c1=(208, 112, 82), w=7.0, mode="v", gap=(110, 50, 42), grain=0.9)),
    "roof_r": D.sol((106, 84, 92), (140, 116, 122), 0.8), "roof_s": D.sol((124, 98, 100), (160, 132, 130), 0.8), "roof_t": D.sol((88, 70, 80), (118, 96, 104), 0.8),
    "sp_bark": D.sol((136, 112, 150), (182, 154, 186), 1.0), "sp_lid": D.sol((160, 130, 170), (200, 170, 202), 1.0), "sp_dark": D.sol((58, 42, 76), (80, 60, 98), 1.0), "sp_pupil": D.sol((22, 52, 78), (30, 72, 98), 1.0), "sp_blush": D.sol((240, 140, 170), (255, 172, 190), 1.0), "spirit_w": D.sol((236, 244, 240), (255, 255, 252), 0.9),
    "sp_core": D.sol((44, 130, 132), (68, 158, 152), 0.8), "sp_a": D.sol((70, 170, 164), (108, 202, 186), 0.8), "sp_b": D.sol((112, 204, 188), (156, 230, 208), 0.8), "sp_c": D.sol((178, 240, 220), (222, 255, 240), 0.8), "sp_d": D.sol((156, 168, 232), (196, 204, 250), 0.8),
})
for _k in list(D.B.PAINTS):
    if _k.startswith(("lf_", "ndl_", "gld_", "sp_")) and _k not in ("sp_bark", "sp_lid", "sp_dark", "sp_pupil", "sp_blush"):
        D.B.FINISH[_k] = dict(ao_dist=0.6, ao_amt=0.5, edge_amt=0.0, top=0.04)

SMALL = {f.__name__: f for f in (deco_flowerpot, deco_gnome, deco_birdhouse, deco_topiary, deco_rose_arch, deco_sundial, land_planter, land_flower_bed, crate_garden)}
BIG = {f.__name__: f for f in (deco_greenhouse, land_shed, land_stone_wall, land_hedge, land_hedge_tall, land_grass_mound)}
TREES = {f.__name__: f for f in (deco_golden_maple, deco_spirit_tree, land_tree_pine)}
SIZES = dict(deco_flowerpot=(3, 3, 3), deco_gnome=(2, 2, 3), deco_birdhouse=(3, 3, 8), deco_topiary=(4, 4, 9), deco_rose_arch=(8, 4, 11), deco_sundial=(4, 4, 4), deco_greenhouse=(14, 10, 13),
             deco_golden_maple=(18, 18, 22), deco_spirit_tree=(16, 16, 20), land_planter=(4, 4, 3), land_flower_bed=(8, 4, 2.5), land_shed=(10, 8, 11), land_stone_wall=(8, 2.5, 4), land_hedge=(8, 3, 4),
             land_hedge_tall=(8, 3.5, 9), land_grass_mound=(12, 12, 3), land_tree_pine=(10, 10, 30), crate_garden=(4.1, 4.1, 4))
WEIGHT = dict(deco_gnome=1.8, deco_flowerpot=1.4, deco_birdhouse=1.3, crate_garden=1.3, deco_sundial=1.3, BirdhouseBird=1.5, SpiritLidL=2, SpiritLidR=2, SpiritA=1.6, SpiritB=1.6, SpiritC=1.6, SpiritD=1.6)
HANG = {"CrateLid": "CrateBody", "CrateGlow": "CrateBody", "GlassL": "VentL", "GlassR": "VentR", "SpiritBuds": "SpiritCrown"}
HANG.update({"Fly%s%s" % (f, q): "Fly" + f for f in "ABC" for q in "LR"})
LOOSE = [n for n in JOINTS if n.startswith("Fly")]
# sculpted trunks with pictures of their own
READY = {
    "deco_golden_maple": {"Body": woods.trunk([
        ([(0, 0, 0), (0.25, 0.05, 2.6), (-0.15, 0.1, 5.4), (0.1, 0, 7.6), (0, 0, 9.6), (0.1, 0.1, 13), (0, 0, 17)], [1.25, 0.95, 0.86, 0.8, 0.6, 0.4, 0.16]),
        ([(0, 0, 6.8), (1.0, -0.2, 8.4), (2.8, -0.6, 9.7), (5.3, -1.2, 10.3)], [0.55, 0.5, 0.4, 0.2]), ([(0, 0, 7.2), (-1.2, -0.3, 8.9), (-2.8, -0.8, 10.3), (-5.0, -1.6, 12.4)], [0.55, 0.48, 0.36, 0.16]),
        ([(0, 0, 7.6), (0.2, 1.2, 9.4), (0.4, 2.8, 10.8), (1.0, 5.0, 12.6)], [0.5, 0.44, 0.34, 0.16]), ([(0, 0, 7.8), (0.1, -1.2, 9.8), (0.2, -2.6, 11.5), (0.6, -4.2, 13.4)], [0.5, 0.44, 0.34, 0.16])],
        "maple", roots=7, reach=3.9, foot=1.25, step=0.075, tris=6500, seed=4)},
    "land_tree_pine": {"Body": woods.trunk([([(0, 0, 0), (0.06, 0, 3), (-0.05, 0.05, 9), (0, 0, 14)], [0.85, 0.64, 0.54, 0.34])], "pine", roots=6, reach=2.2, foot=0.85, step=0.055, tris=3000, seed=2)},
}

PACK = D.Pack("Garden", {"garden_small": SMALL, "garden_big": BIG, "garden_trees": TREES}, SIZES, JOINTS, PLAIN, WEIGHT, LOOSE, HANG, more=1.7, ready=READY)


WAKE = {"SpiritLid" + q: R(math.radians(-140), 4, "X") for q in "LR"}
WAKE["SpiritMouth"] = T((0, -0.8, 0))


def previews(pack):
    D.scene((1800, 1000))
    yaw = math.radians(-18)
    pack.load({"deco_flowerpot": (-13.5, -9, 0), "deco_gnome": (-10.5, -9.4, yaw), "deco_birdhouse": (-7.2, -8.4, yaw), "deco_topiary": (-2.8, -8, yaw), "deco_sundial": (1.6, -9, 0), "land_planter": (6.2, -9, yaw),
               "land_flower_bed": (12.6, -9, 0), "deco_rose_arch": (-12.5, 0, 0), "land_shed": (-2.4, 1, 0), "deco_greenhouse": (11.4, 1, 0)})
    D.shot("garden_small", (1, -50, 18), (1, -2, 3.8), 40)
    D.scene((1800, 1100))
    pack.load({"deco_golden_maple": (-13, 4, 0), "deco_spirit_tree": (7.5, 0, 0), "land_tree_pine": (24, 8, 0), "land_hedge": (-21, -9, 0), "land_hedge_tall": (-26, 2, 0), "land_stone_wall": (-11, -10, 0), "land_grass_mound": (21, -8, 0),
               "crate_garden": (-2.8, -11, yaw)}, WAKE)
    D.shot("garden_big", (0, -66, 21), (0, 0, 10.5), 34)


if __name__ == "__main__":
    PACK.main(previews, {"deco_spirit_tree": WAKE})
