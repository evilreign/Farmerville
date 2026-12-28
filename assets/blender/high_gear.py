"""Dusty's boots and lassos above the golden ones (tiers 7 to 11), in ONE file:
frost, molten, thunder, diamond and cosmic.

Run (Blender 5.x as a Python module):
    python assets/blender/high_gear.py                      # textures, export, check, shapes, previews
    python assets/blender/high_gear.py --no-export --previews shop
Options: --no-export  --no-preview  --previews shop,boots,sides,lassos,player

Writes assets/Shops/FarmPack_HighGear.glb (pack rules as in upgrade_shops.py) and the lines of
these boots in src/shared/Models/WornShapes.luau. For each tier:
  Gear_Boots_7, Gear_Lasso_7                     what the shop shows, on the shapes of upgrade_shops.py
  Gear_Worn_7                                    the boots on a player, on the shapes of worn_gear.py
  Lasso_Rope_7, Lasso_Loop_7, Lasso_Coil_7       the lasso in use, also from worn_gear.py
What is new here is the materials (high_gear_atlas.png, Lasso_HighTiers.png) and the ornaments.

No clusters of small holes, dots or bumps on any of it (owner's request).
"""
import argparse
import math
import os
import random

import worn_gear as G  # noqa: I001  (first: loads bpy and sets up the path)
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

import lasso as L
import market as K
import market_textures as MT
import upgrade_shops as U
from market import M, box, lathe, prism, sphere, tube

U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_HighGear.glb")
ATLAS = os.path.join(K.TEX, "high_gear_atlas.png")
G.ROPES = os.path.join(K.TEX, "Lasso_HighTiers.png")
TIERS = range(7, 12)
TURN = 2 * math.pi

# ---------------------------------------------------------------------------
# Textures
# ---------------------------------------------------------------------------


def field(S, rng, waves=7, lo=1, hi=3):
    """Soft noise from -1 to 1."""
    u, v = MT.coords(S)
    f = np.zeros((S, S), np.float32)
    for _ in range(waves):
        a, b = rng.uniform(lo, hi) * rng.choice((-1, 1)), rng.uniform(lo, hi)
        f += np.sin(TURN * (a * u + b * v) + rng.uniform(0, TURN) + 1.3 * np.sin(TURN * (b * u - a * v) * 0.6 + rng.uniform(0, TURN)))
    return f / np.abs(f).max()


def mix(a, b, t):
    return np.asarray(a, np.float32) * (1 - t[..., None]) + np.asarray(b, np.float32) * t[..., None]


def cell_ramp(S, colours, rng):
    """Even steps between colours, bottom to top."""
    _, v = MT.coords(S)
    x = np.clip(v + 0.05 * field(S, rng), 0, 1) * (len(colours) - 1)
    out = np.zeros((S, S, 3), np.float32)
    for c in range(3):
        out[..., c] = np.interp(x, range(len(colours)), [k[c] for k in colours])
    return out


def cell_ice(S, colours, rng):
    """Ice: long slanted streaks of frost."""
    u, v = MT.coords(S)
    col = cell_ramp(S, colours, rng)
    for _ in range(9):
        c, slope, w = rng.uniform(-0.4, 1.2), rng.uniform(0.25, 0.5), rng.uniform(0.008, 0.035)
        d = np.abs(u - c - slope * v)
        col = MT.paint(col, np.clip(1 - d / w, 0, 1), (250, 254, 255), rng.uniform(0.25, 0.7))
    return col


def cell_magma(S, colours, rng):
    """Dark rock with a few veins of lava running through it."""
    rock, lava, hot = colours
    f = field(S, rng, 6, 0.6, 1.7)
    _, v = MT.coords(S)
    col = MT.light_grad(rock, v, 0.8, 1.25) * (1 + 0.12 * field(S, rng, 7, 2, 6))[..., None]
    d = np.abs(f)
    col = mix(col, lava, np.clip(1 - d / 0.2, 0, 1) ** 2 * 0.75)
    col = mix(col, lava, np.clip((0.085 - d) / 0.02, 0, 1))
    return mix(col, hot, np.clip((0.045 - d) / 0.03, 0, 1))


def cell_storm(S, colours, rng):
    """Bands of storm cloud and one bolt of lightning far away."""
    dark, light = colours
    _, v = MT.coords(S)
    f = 0.5 + 0.5 * np.sin(TURN * (1.6 * v + 0.35 * field(S, rng, 6, 0.6, 1.8)))
    return mix(dark, light, f * 0.8) * (0.86 + 0.24 * v)[..., None]


def cell_facets(S, colours, rng, n=3):
    """Cut stone: big triangles, each a shade of its own, with bright edges."""
    u, v = MT.coords(S)
    a, b = u * n + v * n * 0.5, v * n
    i, j = np.floor(a), np.floor(b)
    up = (a - i) + (b - j) > 1
    shade = np.zeros((S, S), np.float32)
    for x in range(0, int(n * 1.5) + 1):
        for y in range(n):
            for half in (False, True):
                shade[(i == x) & (j == y) & (up == half)] = rng.random()
    pale, mid, deep = colours
    col = np.where((shade < 0.5)[..., None], mix(deep, mid, shade * 2), mix(mid, pale, shade * 2 - 1))
    fa, fb = a - i, b - j
    edge = np.minimum(np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)), np.abs(fa + fb - 1) * 0.7)
    return MT.paint(col, np.clip(1 - edge / 0.05, 0, 1), (255, 255, 255), 0.65)


def cell_cosmic(S, colours, rng):
    """A nebula, with a handful of stars far apart."""
    u, v = MT.coords(S)
    night, violet, pink, blue = colours
    f, g = field(S, rng, 6, 0.5, 1.6), field(S, rng, 6, 0.5, 1.6)
    col = mix(np.broadcast_to(np.array(night, np.float32), (S, S, 3)), violet, np.clip(f * 1.4 + 0.35, 0, 1))
    col = mix(col, pink, np.clip(f * 1.8 - 0.75, 0, 1) * 0.85)
    col = mix(col, blue, np.clip(g * 1.7 - 0.7, 0, 1) * 0.75)
    for x, y, r in ((0.2, 0.78, 0.075), (0.72, 0.62, 0.055), (0.38, 0.36, 0.06), (0.84, 0.22, 0.075)):
        dx, dy = np.abs(u - x) / r, np.abs(v - y) / r
        col = MT.paint(col, np.clip(1.15 - (dx ** 0.5 + dy ** 0.5) ** 2, 0, 1) ** 0.5, (255, 252, 226), 1.0)
    return col


GOLD, SILVER = (250, 200, 76), (206, 214, 226)
CELLS = [
    # what the shapes in upgrade_shops.py and worn_gear.py ask for by name
    ("leather_dark", U.cell_leather, (104, 62, 42)), ("wood_dark", U.cell_leather, (84, 52, 38)),
    ("gold", MT.cell_grad, GOLD), ("silver", MT.cell_grad, SILVER), ("yellow", MT.cell_grad, (255, 222, 110)),
    # frost
    ("ice", cell_ice, ((66, 142, 214), (116, 192, 240), (186, 230, 252))), ("ice_deep", cell_ramp, ((30, 84, 168), (52, 124, 206))),
    ("frost", cell_ramp, ((196, 226, 246), (246, 252, 255))), ("crystal", cell_ramp, ((78, 170, 236), (164, 226, 252), (240, 253, 255))),
    # molten
    ("magma", cell_magma, ((62, 46, 50), (255, 106, 24), (255, 224, 110))), ("coal", MT.cell_grad, (66, 52, 56)),
    ("lava", cell_ramp, ((228, 58, 22), (255, 124, 28), (255, 196, 62))), ("flame", cell_ramp, ((255, 226, 104), (255, 150, 34), (226, 50, 26))),
    # thunder
    ("storm", cell_storm, ((52, 50, 98), (104, 108, 172))), ("storm_deep", MT.cell_grad, (46, 42, 82)),
    ("cloud", cell_ramp, ((158, 166, 206), (228, 232, 250))), ("bolt", cell_ramp, ((255, 188, 30), (255, 236, 92))),
    # diamond
    ("diamond", cell_facets, ((240, 252, 255), (150, 226, 246), (190, 150, 244))), ("gem", cell_facets, ((232, 252, 255), (104, 214, 246), (150, 120, 240))),
    ("platinum", cell_ramp, ((168, 178, 204), (242, 246, 255))),
    # cosmic
    ("cosmic", cell_cosmic, ((30, 22, 82), (104, 46, 176), (238, 92, 196), (54, 148, 236))), ("night", MT.cell_grad, (38, 28, 92)),
    ("nebula", cell_ramp, ((72, 60, 204), (172, 74, 226), (255, 122, 204))), ("comet", cell_ramp, ((84, 226, 250), (206, 250, 255))),
    ("planet", MT.cell_stripes, ((255, 158, 86), (255, 214, 142))),
]


def setup():
    MT.GRID, MT.CS = 5, 204
    MT.CELLS[:] = [(name, name, params) for name, _, params in CELLS]
    MT.INDEX.clear()
    MT.INDEX.update({name: i for i, (name, _, _) in enumerate(CELLS)})
    MT.PAINTERS.update({name: painter for name, painter, _ in CELLS})
    U.ATLAS = ATLAS


G.COLOURS = {
    "ice": ((112, 188, 240), 0.55), "frost": ((240, 250, 255), 0.45), "deep": ((38, 98, 190), 0.6),
    "lava": ((255, 122, 26), 0.5), "hot": ((255, 212, 78), 0.45), "coal": ((62, 48, 52), 0.7),
    "storm": ((72, 70, 132), 0.65), "cloud": ((206, 212, 238), 0.5), "bolt": ((255, 220, 52), 0.5),
    "gem": ((144, 230, 248), 0.45), "white": ((252, 254, 255), 0.4), "platinum": ((190, 200, 222), 0.5), "lilac": ((192, 156, 250), 0.45),
    "night": ((58, 40, 138), 0.6), "nebula": ((214, 82, 214), 0.5), "comet": ((92, 226, 250), 0.45), "gold": ((250, 200, 76), 0.6),
}
G.COLUMN = 1024 // len(G.COLOURS)

# ---------------------------------------------------------------------------
# Ornaments: flat ones lie in the XZ plane and face -Y, like upgrade_shops.star
# ---------------------------------------------------------------------------


def crystal(a, T, r, h, cell="crystal"):
    a.add(lathe([(0, 0), (r * 0.72, 0.0), (r, h * 0.2), (r * 0.86, h * 0.68), (0, h)], 6, False, False), T, cell, "cyl")


def snowflake(a, T, r, cell="frost"):
    for k in range(3):
        a.add(box(0.17 * r, 0.05, 2 * r, 0.012), T @ M(ry=60 * k), cell)
    for k in range(6):
        for sx in (-1, 1):
            a.add(box(0.13 * r, 0.045, 0.5 * r, 0.01), T @ M(ry=60 * k) @ M(0, 0, 0.5 * r) @ M(ry=48 * sx) @ M(0, 0, 0.22 * r), cell)


FLAME = [(-0.02, -0.62), (0.34, -0.5), (0.52, -0.16), (0.44, 0.2), (0.3, 0.36), (0.28, 0.12), (0.14, 0.42), (-0.06, 1.0), (-0.12, 0.46),
         (-0.3, 0.12), (-0.36, 0.4), (-0.52, 0.02), (-0.46, -0.34), (-0.28, -0.56)]
BOLT = [(0.16, 1.0), (-0.44, -0.08), (-0.04, -0.02), (-0.26, -1.0), (0.46, 0.22), (0.06, 0.18), (0.46, 1.0)]


def flat(a, T, pts, r, thick, cell):
    a.add(prism([(x * r, z * r) for x, z in pts], thick, thick * 0.25), T, cell, "xz", back_ny=2)


def flame(a, T, r):
    flat(a, T, FLAME, r, 0.06, "lava")
    flat(a, T @ M(0.01 * r, -0.03, -0.18 * r), FLAME, r * 0.52, 0.06, "yellow")


def bolt(a, T, r):
    flat(a, T, BOLT, r, 0.07, "bolt")


def gem(a, T, r, setting="platinum"):
    """A cut stone looking out of its setting along -Y."""
    F = T @ M(rx=90)
    if setting:
        a.add(lathe([(r * 0.95, -0.05), (r * 1.13, -0.03), (r * 1.13, 0.02), (r * 1.02, 0.035)], 16, True, True), F, setting, "cyl")
    a.add(lathe([(r * 0.98, 0.0), (r, r * 0.2)], 8, False, False), F, "ice_deep", "cyl")
    stone = lathe([(r, r * 0.2), (r * 0.6, r * 0.55)], 8, False, False)
    for f, cell in ((stone, "gem"), (lathe([(r * 0.6, r * 0.55), (0, r * 0.56)], 8, False, False), "frost")):
        a.add(f, F, cell, "xy")


def loose_gem(a, T, r):
    """A whole diamond, its point down."""
    a.add(lathe([(0, -r * 1.05), (r, 0), (r, r * 0.12), (r * 0.6, r * 0.48)], 8, False, True), T, "gem", "xz")


def planet(a, T, r):
    a.add(sphere(r, 16, 10), T @ M(ry=18), "planet", "xz")
    ring = lathe([(r * 1.3, -0.012), (r * 1.85, -0.012), (r * 1.85, 0.012), (r * 1.3, 0.012), (r * 1.3, -0.012)], 28, False, False)
    a.add(ring, T @ M(ry=18) @ M(rx=24), "comet", "cyl")


def cloud(a, T, path, r, waves, closed=False):
    """One long soft cloud along a path: a single surface that swells and thins, not a row of balls."""
    path = [Vector(p) for p in path]
    at = [0.0]
    for p, q in zip(path, path[1:]):
        at.append(at[-1] + (q - p).length)
    n = waves * 7  # even steps along it
    pts = []
    for i in range(n + 1):
        d = at[-1] * i / n
        k = min(max(j for j in range(len(at)) if at[j] <= d + 1e-9), len(path) - 2)
        pts.append(path[k].lerp(path[k + 1], (d - at[k]) / (at[k + 1] - at[k])))
    radii = []
    for i in range(n + 1):
        t = i / n
        k = r * (0.68 + 0.42 * abs(math.sin(math.pi * waves * t)) ** 0.7)
        if not closed:
            k *= min(1.0, 0.25 + 3.2 * min(t, 1 - t))
        radii.append((k, k * 0.92))
    a.add(tube(pts, radii, 9, caps=not closed, hint=Vector((0, 0, 1))), T, "cloud", "cyl")


def feather(a, T, size, cell):
    pts = [(0, -0.075), (size * 0.6, -0.11), (size, 0.03), (size * 0.55, 0.11), (0, 0.075)]
    a.add(prism(pts, 0.05, 0.015), T, cell, "xz", back_ny=2)


# ---------------------------------------------------------------------------
# On the worn boots. `side` is the x of the outside of the leg; nothing goes on the inside,
# where the other boot is.
# ---------------------------------------------------------------------------

def outside(side, z, out=0.02, y=0.0, degrees=0.0):
    """A place on the outside of the shaft, facing away from the leg."""
    q = math.radians(degrees) if side > 0 else math.pi - math.radians(degrees)
    p = G.wall(q, z, out)
    return M(p.x, p.y + y, p.z, rz=90 * side - degrees * -side)


def collar_angles(side, degrees):
    return [math.radians(d) if side > 0 else math.pi - math.radians(d) for d in degrees]


def frost_shaft(a, side):
    for q, h in zip(collar_angles(side, (-78, -52, -27, 27, 52, 78)), (0.17, 0.25, 0.19, 0.2, 0.26, 0.17)):
        p = G.wall(q, G.rim(q) - 0.12, 0.012)  # icicles from the collar
        a.add(lathe([(0, 0), (0.026, h * 0.45), (0.05, h)], 7, False, True), M(p.x, p.y, p.z - h + 0.01), "frost", "cyl")
    for k, (y, tilt, h) in enumerate(((-0.1, 4, 0.34), (0.06, 26, 0.5), (0.22, 50, 0.38))):  # crystals out of the ankle
        crystal(a, M(side * 0.27, y, 0.44 + 0.02 * k, rx=-tilt, ry=side * 32), 0.085 - 0.008 * k, h)
    snowflake(a, outside(side, 0.98, 0.03), 0.15)


def molten_shaft(a, side):
    for q, h in zip(collar_angles(side, (-84, -58, -30, 32, 60, 86)), (0.12, 0.27, 0.15, 0.17, 0.25, 0.12)):
        top = G.rim(q) - 0.1  # lava runs down from the collar
        path = [G.wall(q, max(top - h * t, 0.45), 0.012) for t in (0, 0.35, 0.7, 1.0)]
        a.add(tube(path, [0.055, 0.042, 0.042, 0.054], 7), M(), "lava", "cyl")
        a.add(sphere(0.056, 8, 6), M(*path[-1]), "lava", "cyl")
    flame(a, outside(side, 0.66, 0.07) @ M(rx=27), 0.27)  # leaning out with the shaft
    for k in range(1, 3):  # two more blowing back from the ankle
        size = 0.36 - 0.05 * k
        flat(a, M(side * (0.36 - 0.02 * k), 0.16 + 0.15 * k, 0.46 - 0.02 * k, rz=90) @ M(ry=8 + 24 * k) @ M(0, 0, size * 0.6), FLAME, size, 0.055, "flame" if k % 2 else "lava")


def thunder_shaft(a, side):
    qs = collar_angles(side, [-88 + 176 * i / 36 for i in range(37)])  # a bank of cloud along the top
    cloud(a, M(), [G.wall(q, G.rim(q) - 0.06, 0.03) for q in qs], 0.135, 6)
    bolt(a, outside(side, 0.8, 0.09), 0.36)
    for k in range(2):  # and two bolts blowing back from the ankle
        T = M(side * (0.34 + 0.016 * k), 0.2, 0.5 - 0.1 * k, rz=90) @ M(ry=62 + 30 * k)
        flat(a, T @ M(0, 0, 0.3 - 0.04 * k), BOLT, 0.36 - 0.06 * k, 0.05, "bolt")


def diamond_shaft(a, side):
    for d, h in ((-64, 0.2), (-32, 0.27), (32, 0.27), (64, 0.2)):  # a crown of stones on the rim
        q = collar_angles(side, (d,))[0]
        p = G.wall(q, G.rim(q) - 0.05, 0.012)
        crystal(a, M(p.x, p.y, p.z, ry=side * 14 * math.cos(math.radians(d))), 0.062, h, "gem")
    gem(a, outside(side, 0.86, 0.035), 0.17)
    for k in range(3):  # long cut stones, spread like a wing
        crystal(a, M(side * (0.33 + 0.015 * k), 0.14, 0.56 - 0.075 * k, rx=-(38 + 24 * k)), 0.075 - 0.008 * k, 0.56 - 0.08 * k, "diamond")


def cosmic_shaft(a, side):
    planet(a, outside(side, 0.88, 0.1), 0.135)
    for k in range(5):  # a comet's tail for wings
        size, up = 0.86 - 0.12 * k, 54 - 19 * k
        feather(a, M(side * (0.37 + 0.012 * (k % 2)), 0.02, 0.62 - 0.06 * k, rz=90 - side * 20, ry=-up), size, ("comet", "nebula")[k % 2])
        if k % 2 == 0:
            U.star(a, M(side * 0.4, 0.02, 0.62 - 0.06 * k, rz=90 - side * 20, ry=-up) @ M(size + 0.02, 0, 0.03), 0.09, "yellow")


def frost_foot(a, _side):
    p = G.upper(G.FOOT_ROWS, -0.36, math.pi / 2, 0.02)
    snowflake(a, M(p.x, p.y, p.z + 0.01, rx=-62), 0.13)


def molten_foot(a, _side):
    p = G.upper(G.FOOT_ROWS, -0.36, math.pi / 2, 0.02)
    flame(a, M(p.x, p.y, p.z + 0.01, rx=-62), 0.15)


def thunder_foot(a, _side):
    ring = [(sx * 0.33 * math.cos(q), 0.1 + 0.36 * math.sin(q), 0.5) for sx, q in [(1, math.pi * i / 24) for i in range(25)]]
    cloud(a, M(), ring, 0.09, 4)  # another cloud behind the ankle


def diamond_foot(a, _side):
    p = G.upper(G.FOOT_ROWS, -0.36, math.pi / 2, 0.02)
    gem(a, M(p.x, p.y, p.z, rx=-62), 0.11)
    # a stone in place of a spur
    a.add(tube([(0, 0.42, 0.44), (0, 0.6, 0.45)], 0.045, 8), M(), "platinum", "cyl")
    loose_gem(a, M(0, 0.68, 0.45, rx=-90), 0.12)


def cosmic_foot(a, _side):
    p = G.upper(G.FOOT_ROWS, -0.36, math.pi / 2, 0.02)
    U.star(a, M(p.x, p.y, p.z + 0.012, rx=-62), 0.13, "yellow")


# shaft, foot, trim, sole, collar
G.BOOTS = {
    7: ("ice", "ice", "frost", "ice_deep", "frost"),
    8: ("magma", "magma", "lava", "coal", "lava"),
    9: ("storm", "storm", "bolt", "storm_deep", "cloud"),
    10: ("diamond", "diamond", "platinum", "platinum", "platinum"),
    11: ("cosmic", "cosmic", "comet", "night", "nebula"),
}
G.SHAFT_EXTRAS.update({7: frost_shaft, 8: molten_shaft, 9: thunder_shaft, 10: diamond_shaft, 11: cosmic_shaft})
G.FOOT_EXTRAS.update({7: frost_foot, 8: molten_foot, 9: thunder_foot, 10: diamond_foot, 11: cosmic_foot})

# ---------------------------------------------------------------------------
# In the shop: the shapes of upgrade_shops.py with the same ornaments
# ---------------------------------------------------------------------------

# shaft height, shaft, foot, trim, sole
U.BOOTS += [(1.2, G.BOOTS[t][0], G.BOOTS[t][1], G.BOOTS[t][4], G.BOOTS[t][3]) for t in TIERS]


def shop_boot(a, T, tier, side):
    U.boot(a, T, tier, side)
    top = 1.672
    out = lambda z, x=0.31, y=0.06: T @ M(side * x, y, z, rz=90 * side)  # noqa: E731
    front = T @ M(0, -0.3, top - 0.42, rx=-3)
    if tier == 7:
        snowflake(a, front, 0.17)
        for k, d in enumerate((-90, -45, 0, 45, 90, 135, 180, 225)):
            q, h = math.radians(d), (0.2, 0.3)[k % 2]
            a.add(lathe([(0, 0), (0.028, h * 0.45), (0.05, h)], 7, False, True), T @ M(math.cos(q) * 0.33, 0.06 + math.sin(q) * 0.37, top - 0.1 - h), "frost", "cyl")
        for k, (tilt, h) in enumerate(((2, 0.4), (28, 0.56), (54, 0.42))):
            crystal(a, T @ M(side * 0.2, 0.02 + 0.1 * k, 0.5, rx=-tilt, ry=side * 30), 0.085, h)
    elif tier == 8:
        flame(a, front, 0.22)
        for k, d in enumerate((-40, 5, 50, 90, 135, 180, 220)):
            q, h = math.radians(d), (0.18, 0.36, 0.24)[k % 3]
            x, y = math.cos(q) * 0.31, 0.06 + math.sin(q) * 0.35
            a.add(tube([(x, y, top - 0.08), (x * 0.96, y, top - 0.08 - h)], [0.055, 0.045], 7), T, "lava", "cyl")
            a.add(sphere(0.056, 8, 6), T @ M(x * 0.96, y, top - 0.08 - h), "lava", "cyl")
        for k in range(3):
            size = 0.36 - 0.05 * k
            flat(a, T @ M(side * (0.33 - 0.02 * k), 0.12 + 0.16 * k, 0.6 - 0.02 * k, rz=90) @ M(ry=8 + 24 * k) @ M(0, 0, size * 0.6), FLAME, size, 0.055, "flame" if k % 2 else "lava")
    elif tier == 9:
        bolt(a, front @ M(0, 0, 0.0), 0.3)
        cloud(a, T, [(math.cos(TURN * k / 56) * 0.33, 0.06 + math.sin(TURN * k / 56) * 0.37, top - 0.04) for k in range(57)], 0.15, 7, True)
        for k in range(2):
            TT = T @ M(side * (0.3 + 0.014 * k), 0.2, 0.7 - 0.1 * k, rz=90) @ M(ry=62 + 30 * k)
            flat(a, TT @ M(0, 0, 0.3 - 0.04 * k), BOLT, 0.36 - 0.06 * k, 0.05, "bolt")
    elif tier == 10:
        gem(a, front, 0.15)
        gem(a, out(top - 0.42), 0.13)
        for d in range(-90, 270, 60):
            q = math.radians(d)
            crystal(a, T @ M(math.cos(q) * 0.31, 0.06 + math.sin(q) * 0.35, top - 0.03, ry=12 * math.cos(q), rx=-12 * math.sin(q)), 0.07, 0.26, "gem")
        for k in range(3):
            crystal(a, T @ M(side * (0.28 + 0.012 * k), 0.16, 0.74 - 0.085 * k, rx=-(38 + 24 * k)), 0.075, 0.52 - 0.08 * k, "diamond")
    else:
        U.star(a, front, 0.17, "yellow")
        planet(a, out(top - 0.42, 0.4), 0.14)
        for k in range(5):
            size, up = 0.72 - 0.1 * k, 50 - 18 * k
            feather(a, T @ M(side * (0.31 + 0.012 * (k % 2)), 0.06, 0.8 - 0.07 * k, rz=90 + side * -14, ry=-up), size, ("comet", "nebula")[k % 2])


def shop_boots(a, T, tier):
    shop_boot(a, T @ M(-0.42, 0, 0, rz=-7), tier, -1)
    shop_boot(a, T @ M(0.42, 0.06, 0, rz=7), tier, 1)


CHARMS = {
    7: lambda a, T: snowflake(a, T, 0.27), 8: lambda a, T: flame(a, T, 0.3), 9: lambda a, T: bolt(a, T, 0.36),
    10: lambda a, T: gem(a, T, 0.2), 11: lambda a, T: planet(a, T @ M(0, -0.12, 0), 0.17),
}
U.LASSOS += [
    (("crystal", "frost"), "ice_deep", "frost", None),
    (("lava", "coal"), "coal", "lava", None),
    (("storm", "bolt"), "storm_deep", "bolt", None),
    (("gem", "platinum"), "platinum", "gem", None),
    (("night", "nebula"), "comet", "comet", None),
]


def shop_lasso(a, T, tier):
    U.lasso(a, T, tier)
    CHARMS[tier](a, T @ M(0, -0.24, 0.78 + 0.64))


# ---------------------------------------------------------------------------
# The lassos in use
# ---------------------------------------------------------------------------

class RopePaint:
    """Lets the ornaments above be added to a coil, which has the ropes' texture."""

    CELLS = {"frost": "frost", "lava": "lava", "yellow": "hot", "bolt": "bolt", "platinum": "platinum", "gem": "gem", "ice_deep": "gem", "planet": "hot", "comet": "comet"}

    def __init__(self, acc):
        self.acc = acc

    def add(self, bm, T, cell, *_args, **_opt):
        G.tint(self.acc, bm, T, G.column(self.CELLS[cell]))


def coil_charm(tier):
    def add(a):
        for side in (-1, 1):
            T = M(side * 0.2, 0, -2 * G.COIL_R + 0.03, rz=90 * side)
            CHARMS[tier](RopePaint(a), T @ Matrix.Diagonal((0.55, 0.55, 0.55, 1)))
    return add


# strands, honda eye, bindings, what hangs on the coil
G.LASSOS += [
    (("ice", "frost", "deep"), "frost", "deep", coil_charm(7)),
    (("lava", "coal", "hot"), "coal", "lava", coil_charm(8)),
    (("storm", "storm", "bolt"), "cloud", "bolt", coil_charm(9)),
    (("gem", "white", "lilac"), "platinum", "lilac", coil_charm(10)),
    (("night", "nebula", "comet"), "nebula", "comet", coil_charm(11)),
]

# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------


def shop(make, tier):
    def build(name):
        a = K.Acc()
        make(a, M(), tier)
        return [a.build(name + "__Body", U.atlas_mat())]
    return build


G.MODELS = {}
for t in TIERS:
    G.MODELS["Gear_Boots_%d" % t] = shop(shop_boots, t)
    G.MODELS["Gear_Lasso_%d" % t] = shop(shop_lasso, t)
    G.MODELS["Gear_Worn_%d" % t] = lambda name, t=t: G.boots(name, t)
    G.MODELS["Lasso_Rope_%d" % t] = G.one(G.rope, t)
    G.MODELS["Lasso_Loop_%d" % t] = G.one(G.loop, t)
    G.MODELS["Lasso_Coil_%d" % t] = G.one(G.coil, t)


# ---------------------------------------------------------------------------
# Previews (from the exported file, so they show what Studio gets)
# ---------------------------------------------------------------------------
SHOTS = {
    "shop": ((1800, 1000), ((0, -15.5, 4.4), (0, 0, 1.95), 44)),
    "boots": ((1800, 1100), ((0, -17, 9), (0, 1.4, 0.75), 43)),
    "lassos": ((1700, 900), ((0, -13, 8.5), (0, -0.6, 0.7), 34)),
    "sides": ((1800, 760), ((0, -16, 3.2), (0, 0, 0.72), 45)),
    "player": ((1800, 900), ((0, -21, 4.0), (0, 0, 2.6), 36)),
}


def preview(kind):
    U.fresh()
    res, cam = SHOTS[kind]
    K.setup_preview_scene(res, 32)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=U.OUT)
    parts, shown = {}, set()
    for o in set(bpy.data.objects) - before:
        parts.setdefault(o.name.split("__")[0], {})[o.name.split("__")[1]] = o

    def put(o, T):
        o.matrix_world = T
        shown.add(o)

    for i, t in enumerate(TIERS):
        x = i - 2
        worn = lambda: {p: G.copy(o) for p, o in parts["Gear_Worn_%d" % t].items()}  # noqa: E731, B023
        if kind == "shop":
            put(parts["Gear_Boots_%d" % t]["Body"], M(x * 2.55, 0, 0, rz=18))
            put(parts["Gear_Lasso_%d" % t]["Body"], M(x * 2.55, 1.6, 2.15))
        elif kind == "boots":  # the legs up close, from the front and from behind
            for row, yaw in ((0, 48), (1, 220)):
                G.player(M(x * 3.0 + row * 1.5 - 0.6, row * 3.6, 0, rz=yaw), "stand", worn(), put, whole=False)
        elif kind == "sides":  # one boot of each, from the outside
            w = worn()
            put(w["ShaftR"], M(x * 2.6, 0, 0, rz=70))
            put(w["FootR"], M(x * 2.6, 0, 0, rz=70))
        elif kind == "player":
            G.player(M(x * 3.9, 0, 0, rz=(25, 62, 20, 55, 48)[i]), ("stand", "walk")[i % 2], worn(), put)
        else:
            put(parts["Lasso_Coil_%d" % t]["Body"], M(x * 2.7, 1.6, 2.3, rz=60))
            put(parts["Lasso_Loop_%d" % t]["Body"], M(x * 2.7, 0, 0.12))
            for k in range(3):
                put(G.copy(parts["Lasso_Rope_%d" % t]["Body"]), M(x * 2.7 - 0.6, -1.9 - k, 0.12))
    for d in parts.values():
        for o in d.values():
            if o not in shown:
                o.hide_render = True
    K.render(os.path.join(K.PREV, "high_gear_%s.png" % kind), *cam)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", default=",".join(SHOTS))
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    o = ap.parse_args()
    setup()
    if not o.no_export:
        U.make_atlas()
        G.paint_ropes()
        G.export()
        G.check()
    if not o.no_preview:
        for kind in o.previews.split(","):
            preview(kind)


if __name__ == "__main__":
    main()
