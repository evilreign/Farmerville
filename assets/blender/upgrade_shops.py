"""Farmerville upgrade shop and training shop: two stalls, their shopkeepers, and
what they sell (six lassos, six pairs of boots), in ONE file. The buckets are in buckets.py.

Run (Blender 5.x as a Python module):
    python assets/blender/upgrade_shops.py                      # atlas, export, check, previews
    python assets/blender/upgrade_shops.py --previews upgrades --scale 50 --no-export
Options: --no-export  --no-preview  --previews upgrades,training,keepers,gear,backs  --scale 50

Writes assets/Shops/FarmPack_Shops.glb: one import and one texture for 16 models. Same pack
rules as world1_packs.py (Assets.splitPacks takes it apart in Studio): every mesh is called
<Model>__<Part>, and the models stand in one row along +X in alphabetical order.

Conventions as in market.py, whose helpers and stall frame this uses: 1 m = 1 stud, fronts
face Blender -Y. The game (src/server/World/UpgradeShops.luau) relies on these parts:
  Stall_Upgrades / Stall_Training   Frame, Awning, Sign, Goods, Glass (Emblem on Upgrades, Gear and
                                    Dummy on Training). Frame has to stay centred: the game stands it on the spot.
  NPC_Upgrades / NPC_Training       Body, Head, Held (Held is on the front)
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import market as K  # noqa: E402
import market_textures as MT  # noqa: E402
from market import M, Acc, box, cage, cyl, lathe, limb, prism, sphere, tube  # noqa: E402
from small_assets import clear_scene, srgb, tex_material, tri_count  # noqa: E402

ATLAS = os.path.join(K.TEX, "upgrade_shops_atlas.png")
OUT = os.path.join(K.ROOT, "Shops", "FarmPack_Shops.glb")
PREVIEW_PREFIX = "shops"
GAP = 6.0

# ---------------------------------------------------------------------------
# Atlas: the market atlas with cells this set doesn't use painted over
# ---------------------------------------------------------------------------


def line(u, v, a, b, w=0.008):
    """Mask of a straight line from a to b."""
    ax, ay, bx, by = *a, *b
    t = np.clip(((u - ax) * (bx - ax) + (v - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
    return (np.hypot(u - ax - t * (bx - ax), v - ay - t * (by - ay)) < w).astype(np.float32)


def cell_blueprint(S, _p, rng):
    """A drawing of a barn in white on blue."""
    u, v = MT.coords(S)
    col = MT.light_grad((58, 112, 178), v, 0.92, 1.08)
    for k in range(1, 10):
        for g in (u, v):
            col = MT.paint(col, (np.abs(g - k / 10) < 0.004).astype(np.float32), (120, 168, 220), 0.45)
    pts = [(0.22, 0.2), (0.22, 0.52), (0.32, 0.7), (0.5, 0.82), (0.68, 0.7), (0.78, 0.52), (0.78, 0.2), (0.22, 0.2)]
    door = [(0.4, 0.2), (0.4, 0.46), (0.6, 0.46), (0.6, 0.2)]
    loft = [(0.44, 0.58), (0.56, 0.58), (0.56, 0.68), (0.44, 0.68), (0.44, 0.58)]
    segs = [(p, q) for path in (pts, door, loft) for p, q in zip(path, path[1:])]
    segs += [((0.4, 0.2), (0.6, 0.46)), ((0.4, 0.46), (0.6, 0.2)), ((0.22, 0.52), (0.78, 0.52)), ((0.22, 0.12), (0.78, 0.12))]
    for a, b in segs:
        col = MT.paint(col, line(u, v, a, b), (240, 248, 255), 0.95)
    return col


def cell_leather(S, base, rng):
    """Tooled leather: soft mottling, a stitched border and a scrolled curl."""
    u, v = MT.coords(S)
    col = MT.light_grad(base, v, 0.78, 1.14) * MT.brush_field(S, rng, n=90, amp=0.1)[..., None]
    for y in (0.12, 0.88):
        dash = ((np.abs(v - y) < 0.012) & ((u * 16) % 1 < 0.6)).astype(np.float32)
        col = MT.paint(col, dash, (244, 220, 170), 0.9)
    return col


def cell_rope(S, base, rng):
    u, v = MT.coords(S)
    twist = np.sin((u * 3 + v * 6) * 2 * math.pi)
    return MT.light_grad(base, v, 0.88, 1.08) * (1 + 0.1 * twist)[..., None]


def cell_keeper(S, params, rng):
    """One of the market faces with another skin and brow colour."""
    skin, who = params
    return MT.cell_face(S, (skin, who), rng)


NEW_CELLS = {  # market cell to replace -> (name, painter, params)
    "face_rosie": ("face_juniper", cell_keeper, ("skin_c", "marina")),
    "face_fenwick": ("face_dusty", cell_keeper, ("skin_b", "fenwick")),
    "face_marina": ("blueprint", cell_blueprint, None),
    "face_barley": ("leather", cell_leather, (158, 98, 58)),
    "face_mason": ("rope", cell_rope, (222, 186, 124)),
    "cork": ("leather_dark", cell_leather, (104, 62, 42)),
    "stripe_pink": ("stripe_purple", MT.cell_stripes, ((142, 98, 184), MT.P["cream"])),
    "stripe_green": ("stripe_red", MT.cell_stripes, ((190, 66, 58), MT.P["cream"])),
    "stone_blocks": ("rope_red", cell_rope, (206, 82, 70)),
}


def setup_cells():
    for old, (new, painter, params) in NEW_CELLS.items():
        i = MT.INDEX.pop(old)
        MT.PAINTERS[new] = painter
        MT.CELLS[i] = (new, new, params)
        MT.INDEX[new] = i


def make_atlas():
    S = MT.CS * MT.GRID
    img = np.zeros((S, S, 3), np.uint8)
    for i, (_, kind, params) in enumerate(MT.CELLS):
        cell = MT.PAINTERS[kind](MT.CS, params, random.Random(1000 + i))
        c, r = i % MT.GRID, i // MT.GRID
        img[r * MT.CS:(r + 1) * MT.CS, c * MT.CS:(c + 1) * MT.CS] = np.clip(cell, 0, 255).astype(np.uint8)
    Image.fromarray(img).filter(ImageFilter.GaussianBlur(0.6)).save(ATLAS)


def atlas_mat():
    return bpy.data.materials.get("shops_atlas") or tex_material("shops_atlas", ATLAS, rough=0.85)


# ---------------------------------------------------------------------------
# What the shops sell
# ---------------------------------------------------------------------------

LITE = False  # simpler rope and boots for the ones on display in the stall


def coil(a, T, cells, r=0.62, loops=3, thick=0.075, sides=5):
    """Loops of two-strand rope lying in the XZ plane, each a little off the last."""
    if LITE:
        for k in range(loops):
            ring = [(math.sin(t) * (r + 0.03 * k), (k + 0.5 - loops / 2) * thick * 1.9, -math.cos(t) * (r + 0.03 * k)) for t in [2 * math.pi * i / 16 for i in range(17)]]
            a.add(tube(ring, thick, 5, hint=Vector((0, 1, 0))), T, cells[k % 2], "cyl")
        return
    n = 40
    for s, cell in enumerate(cells):
        pts, turns = [], 11
        for i in range(n * loops + 1):
            t = i / n
            ang = 2 * math.pi * t
            tw = 2 * math.pi * turns * t + math.pi * s
            rr = r + 0.05 * math.sin(2.4 * t * math.pi) + 0.55 * thick * math.cos(tw)
            pts.append((math.sin(ang) * rr, (t - loops / 2) * thick * 1.7 + 0.55 * thick * math.sin(tw), -math.cos(ang) * rr))
        a.add(tube(pts, thick * 0.72, sides), T, cell, "cyl")


# strands, wrap, honda (the small eye the rope runs through), charm
LASSOS = [
    (("burlap", "burlap"), "burlap", "burlap", None),
    (("rope", "rope"), "leather", "rope", None),
    (("rope", "rope_red"), "red", "leather", None),
    (("leather", "leather_dark"), "leather_dark", "leather", "iron"),
    (("silver", "blue"), "navy", "silver", "silver"),
    (("gold", "yellow"), "red", "gold", "gold"),
]


def lasso(a, T, tier):
    cells, wrap, eye, charm = LASSOS[tier - 1]
    T = T @ M(0, 0, 0.78)
    coil(a, T, cells, loops=2 if tier == 1 else 3)
    for k in (-1, 0, 1):  # binding that holds the coil together at the top
        a.add(cyl(0.17, 0.17, 0.085, 10, 0.02), T @ M(k * 0.095, 0, 0.64 - abs(k) * 0.012, ry=90 + k * 9) @ M(0, 0, -0.042), wrap, "cyl")
    # the free end, with its eye, hanging down the front
    tail = [(0.1, -0.2, 0.62), (0.34, -0.3, 0.36), (0.3, -0.33, 0.0), (0.12, -0.32, -0.3)]
    a.add(tube(tail, 0.06, 6), T, cells[0], "cyl")
    ring = [(0.12 + 0.15 * math.sin(t), -0.32, -0.46 - 0.17 * math.cos(t)) for t in [2 * math.pi * k / 12 for k in range(13)]]
    a.add(tube(ring, 0.05, 6), T, eye, "cyl")
    if tier == 1:  # frayed ends
        for k in range(5):
            a.add(tube([(0.1, -0.2, 0.62), (0.02 - 0.08 * k, -0.3 - 0.02 * k, 0.78 + 0.05 * (k % 3))], [0.03, 0.012], 4), T, "burlap", "cyl")
    if charm:
        star(a, T @ M(0, -0.24, 0.64), 0.17 if tier < 6 else 0.22, charm)


def star(a, T, r, cell):
    pts = []
    for k in range(10):
        ang = math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.46
        pts.append((math.cos(ang) * rr, math.sin(ang) * rr))
    a.add(prism(pts, 0.07, 0.015), T, cell, "xz", back_ny=2)


# shaft height, shaft, foot, trim, sole
BOOTS = [
    (0.42, "denim", "cream", "white", "white"),
    (0.95, "green_paint", "green_paint", "yellow", "charcoal"),
    (0.8, "leather", "leather", "yellow", "wood_dark"),
    (1.2, "leather_dark", "leather", "cream", "wood_dark"),
    (1.2, "navy", "navy", "silver", "charcoal"),
    (1.2, "white", "white", "gold", "gold"),
]


def boot(a, T, tier, side):
    sides, smooth = (9, 0) if LITE else (8, 1)
    h, shaft, foot, trim, sole = BOOTS[tier - 1]
    cowboy = tier >= 4
    toe = -0.98 if cowboy else -0.86
    heel = 0.24 if cowboy else 0.1
    # sole and heel
    a.add(limb([(0, 0.24, 0.07 + heel * 0.6), (0, -0.2, 0.06 + heel * 0.25), (0, toe * 0.72, 0.06), (0, toe, 0.08)],
               [(0.25, 0.06), (0.24, 0.06), (0.28, 0.06), (0.14, 0.05)], sides, smooth), T, sole, "cyl")
    a.add(box(0.4, 0.34, heel + 0.06, 0.04), T @ M(0, 0.18, (heel + 0.06) / 2), sole)
    # foot, then the shaft rising out of it
    z = heel * 0.55
    a.add(limb([(0, 0.3, 0.3 + z), (0, 0.0, 0.32 + z), (0, -0.42, 0.25 + z * 0.4), (0, toe * 0.86, 0.17), (0, toe, 0.14)],
               [(0.2, 0.2), (0.27, 0.26), (0.28, 0.19), (0.22, 0.13), (0.1, 0.07)], sides, smooth), T, foot, "cyl")
    top = 0.34 + z + h
    a.add(cage([(0, 0.06, 0.25 + z, 0.27, 0.3), (0, 0.06, 0.45 + z, 0.25, 0.28), (0, 0.06, top - 0.12, 0.31, 0.35), (0, 0.06, top, 0.31, 0.35)], sides, smooth),
          T, shaft, "cyl")
    a.add(lathe([(0.3, 0), (0.345, 0.03), (0.345, 0.11), (0.3, 0.14)], 14, True, True, 1.0, 1.12), T @ M(0, 0.06, top - 0.12), trim, "cyl")
    if tier in (1, 3):  # laces up the front
        for k in range(3 if tier == 1 else 5):
            zz = 0.44 + z + k * 0.14
            a.add(cyl(0.032, 0.032, 0.3, 6, 0), T @ M(-0.15, -0.25 - 0.012 * k + (0.02 if tier == 3 else 0), zz, ry=90), trim, "cyl")
    if tier == 1:  # a hole worn in the toe
        a.add(cyl(0.09, 0.09, 0.03, 8, 0), T @ M(0.05, toe * 0.74, 0.3, rx=28), "brown_cloth", "cyl")
    if tier == 2:
        a.add(lathe([(0.29, 0), (0.33, 0.02), (0.33, 0.08), (0.29, 0.1)], 14, True, True, 1.0, 1.12), T @ M(0, 0.06, 0.62), trim, "cyl")
    if cowboy:  # pull straps, stitching and a star
        for sx in (-1, 1):
            a.add(box(0.06, 0.2, 0.34, 0.02), T @ M(sx * 0.33, 0.06, top - 0.06), trim)
        if tier <= 6:  # the higher ones have a charm of their own (high_gear.py)
            star(a, T @ M(0, -0.3, top - 0.4, rx=-3), 0.15, trim)
    if tier == 5:  # spurs
        for sx in (-1, 1):
            a.add(tube([(sx * 0.24, -0.12, 0.5), (sx * 0.27, 0.2, 0.47), (sx * 0.1, 0.42, 0.46)], 0.035, 5), T, "silver", "cyl")
        a.add(tube([(0, 0.4, 0.46), (0, 0.56, 0.5)], 0.04, 5), T, "silver", "cyl")
        star(a, T @ M(0, 0.64, 0.52, rz=90), 0.16, "silver")
    if tier == 6:  # a little wing on the outside of each ankle
        for k in range(4):
            L, up = 0.62 - 0.11 * k, 40 - 20 * k
            pts = [(0, -0.07), (L * 0.6, -0.1), (L, 0.03), (L * 0.55, 0.1), (0, 0.07)]
            a.add(prism(pts, 0.06, 0.02), T @ M(side * 0.33, 0.06, 0.72 - 0.075 * k, rz=90 + side * -14, ry=-up), ["gold", "yellow"][k % 2], "xz", back_ny=2)


def boots(a, T, tier):
    boot(a, T @ M(-0.42, 0, 0, rz=-7), tier, -1)
    boot(a, T @ M(0.42, 0.06, 0, rz=7), tier, 1)


# body, bands; the plastic bucket is already in the game (water.py)
BUCKETS = {"Wooden": ("planks", "iron"), "Tin": ("silver", "charcoal"), "Copper": ("terracotta", "gold"), "Golden": ("gold", "purple")}


def bucket(a, T, kind):
    """Same inside and grip height as the plastic bucket, which the water level relies on."""
    body, band = BUCKETS[kind]
    a.add(lathe([(0.5, 0), (0.53, 0.05), (0.7, 1.2), (0.7, 1.24), (0.62, 1.24), (0.6, 1.14), (0.47, 0.1), (0, 0.1)], 20, True, False), T, body, "cyl", u_repeat=2)
    for z in (0.22, 0.86):
        r = 0.53 + 0.148 * (z - 0.05)
        # no caps: they would close the bucket like a lid, over the water
        a.add(lathe([(r - 0.02, 0), (r + 0.04, 0.015), (r + 0.055, 0.115), (r - 0.01, 0.13)], 20, False, False), T @ M(0, 0, z), band, "cyl")
    for sx in (-1, 1):
        a.add(box(0.12, 0.24, 0.26, 0.03), T @ M(sx * 0.73, 0, 1.03), band)
    a.add(tube([(0.77 * math.cos(math.pi * i / 12), 0, 1.05 + 0.95 * math.sin(math.pi * i / 12)) for i in range(13)], 0.035, 6), T, "iron", "cyl")
    a.add(cyl(0.085, 0.085, 0.5, 8, 0.02), T @ M(-0.25, 0, 2.0, ry=90), "wood_light", "cyl")
    if kind == "Golden":
        for k in range(5):
            ang = 2 * math.pi * k / 5 - math.pi / 2
            a.add(sphere(0.085, 8, 5), T @ M(math.cos(ang) * 0.65, math.sin(ang) * 0.65, 0.64), "purple", "cyl")


# ---------------------------------------------------------------------------
# Upgrade shop: a planner's workshop
# ---------------------------------------------------------------------------

def scroll(a, T, L=1.6, r=0.13, cell="blue"):
    a.add(cyl(r, r, L, 10, 0.01), T @ M(0, 0, -L / 2), cell, "cyl", top="white")
    a.add(cyl(r * 1.12, r * 1.12, 0.12, 10, 0.02), T @ M(0, 0, -0.06), "red", "cyl")


def mini_barn(a, T):
    a.add(box(1.5, 1.2, 0.8, 0.03), T @ M(0, 0, 0.4), "red")
    gable = [(-0.75, 0.8), (0.75, 0.8), (0.56, 1.18), (0, 1.42), (-0.56, 1.18)]
    a.add(prism(gable, 1.2, 0.02), T, "red", "xz")
    for sx in (-1, 1):
        a.add(tube([(sx * 0.84, 0, 0.76), (sx * 0.6, 0, 1.24)], (0.05, 0.7), 4, hint=Vector((1, 0, 0)), twist=math.pi / 4), T, "charcoal", "cyl")
        a.add(tube([(sx * 0.62, 0, 1.2), (0, 0, 1.5)], (0.05, 0.7), 4, hint=Vector((1, 0, 0)), twist=math.pi / 4), T, "charcoal", "cyl")
        a.add(box(0.07, 0.05, 0.62, 0.01), T @ M(sx * 0.27, -0.62, 0.32), "white")
        a.add(box(0.06, 0.05, 0.74, 0.01), T @ M(0, -0.63, 0.32, ry=sx * 40), "white")
    a.add(box(0.6, 0.05, 0.07, 0.01), T @ M(0, -0.62, 0.64), "white")
    a.add(box(0.3, 0.05, 0.26, 0.01), T @ M(0, -0.62, 1.02), "white")


def mini_plot(a, T, s=1.0):
    """A model of a farm growing outwards: three squares, one inside the other."""
    for k, (w, cell) in enumerate(((2.3, "leaf_dark"), (1.6, "leaf"), (0.95, "apple_green"))):
        a.add(box(w * s, w * s * 0.62, 0.12, 0.03), T @ M(0, 0, 0.06 + 0.11 * k), cell)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.add(cyl(0.045, 0.04, 0.32, 6, 0), T @ M(sx * 1.05 * s, sy * 0.62 * s, 0.1), "white", "cyl")
    for sy in (-1, 1):
        a.add(box(2.1 * s, 0.03, 0.06, 0), T @ M(0, sy * 0.62 * s, 0.32), "white")
    for sx in (-1, 1):
        a.add(box(0.03, 1.24 * s, 0.06, 0), T @ M(sx * 1.05 * s, 0, 0.32), "white")


def sun_emblem(a, T, r):
    """The rebirth sign: a rising sun with rays."""
    a.add(cyl(r, r, 0.26, 28, 0.06, 2), T @ M(0, 0.13, 0, rx=90), "gold", "cyl")
    a.add(sphere(r * 0.7, 18, 9, 1, 0.42, 1), T @ M(0, -0.08, 0), "yellow", "cyl")
    for k in range(12):
        ang = 2 * math.pi * k / 12
        L = r * (0.62 if k % 2 else 0.9)
        ray = [(-0.17 * r, 0), (0.17 * r, 0), (0, L)]
        a.add(prism(ray, 0.18, 0.03), T @ M(math.sin(ang) * r * 1.05, 0, math.cos(ang) * r * 1.05, ry=math.degrees(ang)), ["gold", "orange"][k % 2], "xz", back_ny=2)


def make_upgrades():
    fr, aw, sg, g, gl, em = Acc(), Acc(), Acc(), Acc(), Acc(), Acc()
    th = dict(stripe="stripe_purple", paint="lilac", trim="gold")
    K.stall_frame(fr, th)
    ze, _ = K.awning_gable(aw, fr, th)
    K.stall_sign(sg, fr, ze + 0.25, K.AW_FRONT - 0.3, w=9.4)
    zt, cy = K.COUNTER_TOP, K.COUNTER_Y
    mini_barn(g, M(-4.4, cy, zt, rz=12))
    mini_plot(g, M(4.0, cy, zt, rz=-5))
    # an unrolled plan with a ruler and pencil, and a jar of rolled ones
    g.add(box(1.7, 1.15, 0.05, 0.01), M(-2.0, cy - 0.1, zt + 0.03, rz=-7), "white", "box", top="blueprint", top_full=True)
    g.add(box(1.1, 0.12, 0.04, 0.01), M(-1.95, cy - 0.42, zt + 0.08, rz=9), "yellow", "along")
    g.add(cyl(0.035, 0.035, 0.7, 6, 0), M(-1.6, cy + 0.15, zt + 0.1, rz=30, ry=90), "orange", "cyl")
    g.add(cyl(0.3, 0.26, 0.5, 12, 0.03), M(2.1, cy + 0.2, zt), "terracotta", "cyl")
    for k in range(4):
        scroll(g, M(2.1 + 0.09 * math.cos(k * 1.7), cy + 0.2 + 0.09 * math.sin(k * 1.7), zt + 0.78, rx=6 * math.sin(k * 2), ry=9 * math.cos(k * 1.7)), 1.0, 0.1, ["blue", "white", "blue", "cream"][k])
    # shelves: the four buckets, more plans, model barns; one big plan on the wall
    sz = [K.DECK + z + 0.09 for z in K.SHELVES]
    for x, kind in zip((-5.1, -3.4, 3.4, 5.1), BUCKETS):
        bucket(g, M(x, K.SHELF_Y - 0.05, sz[0], s=0.72), kind)
    for i, x in enumerate((-4.9, -3.2, 3.2, 4.9)):
        for k, (dx, dz) in enumerate(((-0.2, 0.15), (0.2, 0.15), (0, 0.44))):
            scroll(g, M(x + dx, K.SHELF_Y, sz[1] + dz, rx=90), 0.95, 0.14, ["blue", "cream", "white"][(k + i) % 3])
    for i, x in enumerate((-4.2, 4.2)):
        mini_barn(g, M(x, K.SHELF_Y, sz[2], rz=8 - 16 * i, s=0.72))
    g.add(box(4.0, 0.12, 3.0, 0.04), M(0, K.BY - 1.05, 6.1), "wood_dark", "box")
    g.add(box(3.7, 0.08, 2.7, 0.01), M(0, K.BY - 1.13, 6.1), "white", "box", front="blueprint")
    for x in (-4.6, 4.6):
        g.add(cyl(0.03, 0.03, 0.6, 4, 0), M(x, K.FY, 8.55), "iron", "cyl")
        K.lantern(g, gl, M(x, K.FY, 8.6), 0.9, "iron")
    # the rebirth sun on its own stone stand beside the stall
    T = M(9.9, -3.3, 0, rz=-12)
    em.add(cyl(1.35, 1.25, 0.4, 14, 0.08), T, "stone", "cyl")
    em.add(cyl(1.0, 0.8, 0.9, 14, 0.08), T @ M(0, 0, 0.4), "stone_dark", "cyl")
    em.add(cyl(0.95, 1.05, 0.25, 14, 0.06), T @ M(0, 0, 1.3), "gold", "cyl")
    for sx in (-1, 1):
        em.add(tube([(sx * 0.45, 0.05, 1.5), (sx * 1.3, 0.1, 2.0), (sx * 1.62, 0.1, 2.9), (sx * 1.4, 0.08, 3.6)], [0.16, 0.15, 0.12, 0.06], 8), T, "purple", "cyl")
    sun_emblem(em, T @ M(0, 0, 3.35), 0.95)
    for k in range(7):  # flowers round the foot of it
        ang = math.radians(-150 + 50 * k)
        K.flower_head(em, T @ M(math.cos(ang) * 1.55, math.sin(ang) * 1.55, 0.42, rx=-20), 0.2, 5, ["purple", "yellow", "white"][k % 3], "gold")
        em.add(cyl(0.035, 0.03, 0.42, 5, 0), T @ M(math.cos(ang) * 1.55, math.sin(ang) * 1.55, 0), "leaf_dark", "cyl")
    # the back: another big plan between two planters
    g.add(box(5.4, 0.16, 3.8, 0.05), M(0, K.BY + 0.42, 5.3), "wood_dark")
    g.add(box(5.0, 0.12, 3.4, 0.02), M(0, K.BY + 0.48, 5.3, rz=180), "white", "box", front="blueprint")
    planters(g, ("purple", "yellow"))
    return dict(Frame=fr, Awning=aw, Sign=sg, Goods=g, Glass=gl, Emblem=em)


def planters(g, colours):
    for i, x in enumerate((-4.6, 0.0, 4.6)):
        g.add(box(3.2, 1.1, 1.1, 0.07), M(x, K.BY + 1.1, 0.55), "planks_dark", "along")
        g.add(box(2.9, 0.8, 0.1, 0), M(x, K.BY + 1.1, 1.08), "soil")
        for k in range(4):
            K.pot_plant(g, M(x - 1.1 + 0.73 * k, K.BY + 1.1, 0.62), 0.24, 0.4, "wood_dark", "leaf", colours[(i + k) % 2], 7 * i + k)


# ---------------------------------------------------------------------------
# Training shop: a wrangler's outfitters
# ---------------------------------------------------------------------------

def horseshoe(a, T, r=0.42, cell="silver"):
    pts = [(math.cos(t) * r, 0, math.sin(t) * r * 1.1) for t in [math.radians(-60 + 300 * k / 14) for k in range(15)]]
    a.add(tube(pts, (0.06, 0.11), 6, hint=Vector((0, 1, 0))), T, cell, "cyl")


def wheel(a, T, r=1.5):
    ring = [(math.cos(t) * r, 0, math.sin(t) * r) for t in [2 * math.pi * k / 24 for k in range(25)]]
    a.add(tube(ring, 0.14, 6, hint=Vector((0, 1, 0))), T, "wood", "cyl")
    a.add(cyl(0.28, 0.28, 0.4, 10, 0.04), T @ M(0, 0.2, 0, rx=90), "wood_dark", "cyl")
    for k in range(8):
        ang = 45 * k
        a.add(box(0.13, 0.13, r - 0.2, 0.02), T @ M(ry=ang) @ M(0, 0, r / 2 + 0.05), "wood_light")


def make_training():
    global LITE
    LITE = True
    fr, aw, sg, g, gl, ge, du = Acc(), Acc(), Acc(), Acc(), Acc(), Acc(), Acc()
    th = dict(stripe="stripe_red", paint="leather", trim="cream")
    K.stall_frame(fr, th)
    zfront, _ = K.awning_shed(aw, fr, th)
    K.stall_sign(sg, fr, zfront + 0.35, K.AW_FRONT + 0.15)
    zt, cy = K.COUNTER_TOP, K.COUNTER_Y
    boots(ge, M(-4.5, cy, zt, rz=8, s=0.85), 4)
    boots(ge, M(4.4, cy, zt, rz=-10, s=0.85), 2)
    g.add(lathe([(0.5, 0), (0.62, 0.1), (0.62, 0.34), (0.5, 0.44)], 16), M(-2.2, cy, zt), "rope", "cyl", u_repeat=3)  # a coil lying flat
    g.add(lathe([(0.44, 0), (0.54, 0.08), (0.52, 0.26), (0.36, 0.32)], 16), M(-2.2, cy, zt + 0.42), "rope", "cyl", u_repeat=3)
    for k in range(3):
        horseshoe(g, M(2.1 + 0.12 * k, cy - 0.05 * k, zt + 0.07 + 0.11 * k, rx=90, rz=20 * k), 0.36, ["silver", "gold", "silver"][k])
    # shelves of boots, and lassos on pegs under the roof
    sz = [K.DECK + z + 0.09 for z in K.SHELVES]
    for x, t in zip((-5.2, -3.3, 3.3, 5.2), (1, 2, 3, 4)):
        boots(ge, M(x, K.SHELF_Y + 0.12, sz[0], s=0.72), t)
    for x, t in zip((-4.9, -2.9, 2.9, 4.9), (3, 5, 6, 4)):
        boots(ge, M(x, K.SHELF_Y + 0.12, sz[1], s=0.72), t)
    for x, t in zip((-5.2, -3.1, -1.05, 1.05, 3.1, 5.2), range(1, 7)):
        g.add(cyl(0.06, 0.06, 0.5, 6, 0), M(x, K.BY - 0.4, 8.25, rx=-90), "wood_dark", "cyl")
        lasso(ge, M(x, K.BY - 0.72, 7.0, s=0.9), t)
    for x in (-4.6, 4.6):
        g.add(cyl(0.03, 0.03, 0.5, 4, 0), M(x, K.FY, 8.6), "iron", "cyl")
        K.lantern(g, gl, M(x, K.FY, 8.7), 0.9, "iron")
    # a hay bale and a barrel at the left front corner
    K.hay_bale(g, M(-7.1, -5.4, 0, rz=12), 2.2, 1.2, 1.1)
    lasso(ge, M(-6.9, -5.4, 1.08, rz=10, s=0.9), 2)
    K.barrel(g, M(-8.9, -4.2, 0), 0.75, 1.9, "wood", "iron")
    # a practice steer: a sawhorse with a wooden head and horns
    T = M(9.4, -3.8, 0, rz=22)
    du.add(box(0.8, 3.0, 0.6, 0.12, 2), T @ M(0, 0.2, 2.3), "wood")
    for sy in (-1, 1):
        for sx in (-1, 1):
            du.add(tube([(sx * 0.2, 0.2 + sy * 1.1, 2.2), (sx * 0.75, 0.2 + sy * 1.35, 0)], 0.13, 6), T, "wood_dark", "cyl")
    du.add(box(0.75, 0.7, 1.15, 0.14, 2), T @ M(0, -1.5, 2.75, rx=-16), "wood_light")
    du.add(box(0.6, 0.5, 0.4, 0.1, 2), T @ M(0, -1.76, 2.2, rx=-16), "cream")
    for sx in (-1, 1):
        du.add(tube([(sx * 0.3, -1.35, 3.2), (sx * 0.95, -1.4, 3.35), (sx * 1.25, -1.5, 3.85)], [0.13, 0.11, 0.03], 7), T, "cream", "cyl")
        du.add(sphere(0.075, 8, 5), T @ M(sx * 0.24, -1.87, 2.86), "charcoal", "cyl")
        du.add(sphere(0.05, 6, 4), T @ M(sx * 0.13, -2.02, 2.2), "charcoal", "cyl")
    du.add(tube([(0, 1.7, 2.4), (0.05, 1.95, 2.0), (0, 2.0, 1.4)], [0.05, 0.05, 0.13], 6), T, "rope", "cyl")
    ring = [(0.62 * math.cos(t), -1.05 + 0.1 * math.sin(t), 2.72 + 0.62 * math.sin(t)) for t in [2 * math.pi * k / 18 for k in range(19)]]
    du.add(tube(ring, 0.07, 6), T, "rope", "cyl")
    # the back: a cart wheel and horseshoes above the planters
    wheel(g, M(0, K.BY + 0.5, 4.6), 1.9)
    for x in (-4.6, 4.6):
        horseshoe(g, M(x, K.BY + 0.42, 5.2), 0.75, "gold")
    planters(g, ("red", "yellow"))
    LITE = False
    return dict(Frame=fr, Awning=aw, Sign=sg, Goods=g, Gear=ge, Dummy=du, Glass=gl)


# ---------------------------------------------------------------------------
# The shopkeepers
# ---------------------------------------------------------------------------

def waistcoat(b, cell, gap, rows=((2.02, 0.93, 0.73), (2.5, 0.97, 0.745), (2.95, 1.01, 0.775), (3.3, 0.96, 0.71), (3.5, 0.62, 0.5))):
    """Cloth round the back and sides, open `gap` degrees either side of the middle at the front."""
    n, pts = 22, []
    for z, rx, ry in rows:
        angs = [math.radians(-90 + gap + (360 - 2 * gap) * i / n) for i in range(n + 1)]
        pts.append([(math.cos(t) * rx, math.sin(t) * ry, z) for t in angs])
    b.add(K.sheet(pts, True), M(), cell, "xz")
    for i in (0, n):  # rolled front edges
        b.add(tube([row[i] for row in pts], 0.045, 6), M(), cell, "cyl")
    hem = [Vector(p) for p in pts[0]]
    b.add(tube(hem, 0.045, 6, hint=Vector((0, 0, 1))), M(), cell, "cyl")


def boot_tops(b, cell):
    """A turned-down cuff that hides where trouser meets boot."""
    for sx in (-1, 1):
        b.add(lathe([(0.32, 0), (0.4, 0.03), (0.4, 0.2), (0.32, 0.24)], 12), M(sx * 0.4, 0, 0.44), cell, "cyl")


def make_juniper():
    """The planner: headscarf, waistcoat, pencil behind the ear, a plan in her hand."""
    b, h, t = Acc(), Acc(), Acc()
    K.body_base(b, dict(shoes="shoe", boots="leather", legs="denim", shirt="cream", collar="white", belt="leather_dark"))
    waistcoat(b, "purple", 24)
    boot_tops(b, "leather_dark")
    for z in (2.45, 2.72, 2.99):
        b.add(sphere(0.055, 8, 5), M(0.42, -0.71 - 0.03 * (z - 2.45), z), "gold", "cyl")
    b.add(cyl(0.14, 0.14, 0.05, 12, 0.02), M(0, -0.64, 2.25, rx=90), "gold", "cyl")
    # tape measure on the belt
    b.add(cyl(0.22, 0.22, 0.16, 14, 0.04), M(-0.62, -0.5, 2.08, rx=90, rz=-35), "yellow", "cyl")
    K.arm(b, -1, "hip", "cream", "skin_c")
    K.arm(b, 1, "hold", "cream", "skin_c")
    K.head(h, "face_juniper", "skin_c")
    K.hair_cap(h, "hair_dark", 3.85)
    # headscarf with a knot on top, and a bun behind it
    h.add(cage([(0, 0.0, 4.74, 1.09, 1.06), (0, 0.02, 4.88, 1.1, 1.08), (0, 0.04, 5.12, 0.92, 0.92), (0, 0.06, 5.26, 0.5, 0.5)], 14, 1), M(), "purple", "cyl")
    h.add(sphere(0.46, 12, 8), M(0, 0.32, 5.45), "hair_dark", "cyl")
    for sx in (-1, 1):
        h.add(cage([(0, 0, 0, 0.09, 0.08), (0, 0, 0.2, 0.2, 0.1), (0, 0, 0.44, 0.13, 0.07)], 8, 1), M(sx * 0.06, -0.96, 5.0, ry=sx * 52), "purple", "cyl")
    h.add(sphere(0.12, 8, 6), M(0, -1.02, 5.0), "gold", "cyl")
    h.add(cyl(0.05, 0.05, 0.9, 6, 0), M(0.93, 0.32, 4.36, rx=75), "yellow", "cyl")
    scroll(t, M(0.86, -1.05, 2.72, rx=14, ry=24), 1.9, 0.17, "blue")
    return dict(Body=b, Head=h, Held=t)


def make_dusty():
    """The wrangler: tall hat, big moustache, red neckerchief, chaps and a lasso."""
    b, h, t = Acc(), Acc(), Acc()
    K.body_base(b, dict(shoes="leather_dark", boots="leather_dark", legs="denim", shirt="red", collar="cream", belt="leather_dark"))
    b.add(cyl(0.2, 0.2, 0.07, 14, 0.02), M(0, -0.66, 2.25, rx=90), "gold", "cyl")
    star(b, M(0, -0.73, 2.25), 0.13, "silver")
    for sx in (-1, 1):  # chaps
        K.strap(b, [(sx * 0.5, -0.34, 1.95), (sx * 0.52, -0.38, 1.2), (sx * 0.58, -0.36, 0.55)], "leather", 0.36, 0.07)
    waistcoat(b, "leather", 40)
    boot_tops(b, "leather")
    b.add(prism([(-0.5, 0), (0.5, 0), (0, -0.55)], 0.07, 0.02), M(0, -0.68, 3.42, rx=-20), "yellow", "xz")
    b.add(lathe([(0.5, 0), (0.56, 0.08), (0.5, 0.18)], 14, True, True), M(0, 0, 3.36), "yellow", "cyl")
    K.arm(b, -1, "hip", "red", "skin_b")
    K.arm(b, 1, "hold", "red", "skin_b")
    K.head(h, "face_dusty", "skin_b")
    K.hair_cap(h, "hair_grey", 3.9, fringe=False)
    for sx in (-1, 1):  # moustache that droops at the ends
        h.add(limb([(0, -0.88, 3.9), (sx * 0.3, -0.92, 3.86), (sx * 0.5, -0.82, 3.66), (sx * 0.54, -0.76, 3.5)], [0.12, 0.13, 0.09, 0.04], 7, 1), M(), "hair_grey", "cyl")
    # cowboy hat: brim curled up at the sides, creased crown
    T = M(0, 0.04, 4.78, rx=-6)
    import bmesh
    brim = lathe([(0.94, 0), (1.35, 0.0), (1.72, 0.04), (1.74, 0.1), (1.35, 0.1), (0.94, 0.12)], 28, False, False)
    for v in brim.verts:
        r = math.hypot(v.co.x, v.co.y)
        k = max(0.0, r - 1.0) / 0.74
        v.co.z += 0.5 * k ** 1.6 * (abs(v.co.x) / max(r, 1e-6)) ** 3 - 0.14 * k * (abs(v.co.y) / max(r, 1e-6)) ** 3
        v.co.x *= 1 - 0.1 * k
    bmesh.ops.recalc_face_normals(brim, faces=brim.faces[:])
    h.add(brim, T, "leather", "cyl")
    crown = cage([(0, 0, 0.02, 1.02, 0.97), (0, 0, 0.35, 0.99, 0.93), (0, 0, 0.8, 0.82, 0.86), (0, 0, 1.0, 0.6, 0.72)], 12, 2)
    for v in crown.verts:
        if v.co.z > 0.6:
            v.co.z -= 0.28 * math.exp(-(v.co.x / 0.24) ** 2) * (v.co.z - 0.6) / 0.35
    h.add(crown, T, "leather", "cyl")
    h.add(lathe([(1.03, 0), (1.06, 0.03), (1.05, 0.2), (1.02, 0.23)], 20, False, False, 1.0, 0.96), T @ M(0, 0, 0.1), "leather_dark", "cyl")
    star(h, T @ M(0, -1.06, 0.24), 0.17, "gold")
    lasso(t, M(0.88, -1.05, 1.15, rz=-14, s=0.95), 2)
    return dict(Body=b, Head=h, Held=t)


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------

def single(fn, *args):
    def make():
        a = Acc()
        fn(a, M(), *args)
        return dict(Body=a)
    return make


MODELS = {"Stall_Upgrades": make_upgrades, "Stall_Training": make_training, "NPC_Upgrades": make_juniper, "NPC_Training": make_dusty}
MODELS.update({"Gear_Lasso_%d" % t: single(lasso, t) for t in range(1, 7)})
MODELS.update({"Gear_Boots_%d" % t: single(boots, t) for t in range(1, 7)})


def fresh():
    clear_scene()
    K.reset_mats()


def export():
    fresh()
    everything, x = [], 0.0
    for name in sorted(MODELS):
        objs = []
        for part, acc in MODELS[name]().items():
            o = acc.build("%s__%s" % (name, part), atlas_mat())
            o.data.name = o.name
            for v in o.data.vertices:
                v.co.z = max(v.co.z, 0.0)
            objs.append(o)
        xs = [v.co.x for o in objs for v in o.data.vertices]
        x -= min(xs)
        for o in objs:
            o.location.x = x
        x += max(xs) + GAP
        everything += objs
        print("%-16s %s" % (name, {o.name.split("__")[1]: tri_count(o) for o in objs}))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.context.scene.name = os.path.splitext(os.path.basename(OUT))[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported %s: %d meshes, %.1f MB" % (OUT, len(everything), os.path.getsize(OUT) / 1e6))


def check():
    """Reads the file back the way the game does."""
    d = open(OUT, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    at = {}
    for n in js["nodes"]:
        mesh = js["meshes"][n["mesh"]]
        assert mesh["name"] == n["name"] and "__" in n["name"], n
        assert len(mesh["primitives"]) == 1, n["name"]
        tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
        assert tris < 20000, (n["name"], tris)  # Roblox's limit for one mesh is about 21,000
        at[n["name"].split("__")[0]] = n.get("translation", [0])[0]
    assert sorted(at, key=at.get) == sorted(MODELS), at
    assert len(js["images"]) == 1
    print("CHECK ok: %d models, 1 texture" % len(at))


def check_inside():
    """For the packs of buckets: looks down into each one, and has to see its floor."""
    fresh()
    bpy.ops.import_scene.gltf(filepath=OUT)
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        inv = o.matrix_world.inverted()
        for x, y in ((0.1, 0.12), (-0.2, 0.15), (0.3, -0.2), (-0.1, -0.4)):
            start = inv @ (o.matrix_world.translation + Vector((x, y, 1.5)))
            hit, at, _, _ = o.ray_cast(start, inv.to_3x3() @ Vector((0, 0, -1)))
            z = (o.matrix_world @ at).z
            assert hit and abs(z - 0.1) < 0.02, "%s: something is in the way at %.2f" % (o.name, z)
    print("CHECK ok: every bucket is open down to its floor")


# ---------------------------------------------------------------------------
# Previews (from the exported file, so they show what Studio gets)
# ---------------------------------------------------------------------------
SHOTS = {
    "upgrades": ((1400, 1000), ((-7, -31, 8.5), (1.6, 0, 5.4), 40)),
    "training": ((1400, 1000), ((-7, -31, 8.5), (0.4, 0, 5.4), 40)),
    "keepers": ((1200, 900), ((-1.5, -15, 4.4), (0, 0, 2.9), 48)),
    "gear": ((1700, 900), ((0, -17, 6.2), (0, 0, 1.9), 42)),
    "backs": ((1700, 800), ((4, 42, 10), (0, 0, 5), 38)),
}


def preview(kind, scale):
    fresh()
    res, shot = SHOTS[kind]
    K.setup_preview_scene([v * scale // 100 for v in res], 32)
    grass = bpy.data.materials.new("grass")
    grass.use_nodes = True
    grass.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb((122, 176, 74))
    ground = bpy.data.objects["Ground"]
    ground.data.materials.clear()
    ground.data.materials.append(grass)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=OUT)
    parts = {}
    for o in set(bpy.data.objects) - before:
        parts.setdefault(o.name.split("__")[0], []).append(o)

    def place(name, x=0.0, y=0.0, z=0.0, yaw=0.0):
        for o in parts.pop(name):
            o.matrix_world = M(x, y, z, rz=yaw) @ Matrix.Translation((-o.location.x, 0, 0)) @ o.matrix_world

    layout(kind, place)
    for objs in parts.values():
        for o in objs:
            o.hide_render = True
    K.render(os.path.join(K.PREV, "%s_%s.png" % (PREVIEW_PREFIX, kind)), *shot)


def layout(kind, place):
    """What stands where in a preview. trading_post.py has its own."""
    if kind == "upgrades":
        place("Stall_Upgrades")
        place("NPC_Upgrades", 0, -0.9, K.DECK)
    elif kind == "training":
        place("Stall_Training")
        place("NPC_Training", 0, -0.9, K.DECK)
    elif kind == "keepers":
        place("NPC_Upgrades", -2.1)
        place("NPC_Training", 2.1)
    elif kind == "gear":
        for t in range(1, 7):
            place("Gear_Lasso_%d" % t, -6.25 + 2.5 * (t - 1), 2.6, 1.6)
            place("Gear_Boots_%d" % t, -6.25 + 2.5 * (t - 1), 0)
    else:
        place("Stall_Upgrades", 11)
        place("Stall_Training", -11)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", default=",".join(SHOTS))
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--scale", type=int, default=100, help="preview size in percent")
    o = ap.parse_args()
    setup_cells()
    if not o.no_export:
        make_atlas()
        export()
        check()
    if not o.no_preview:
        for kind in o.previews.split(","):
            preview(kind, o.scale)


if __name__ == "__main__":
    main()
