"""Farmerville trading post: Hank's stall, Hank, the order board and the stand that
shows off an item, in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/trading_post.py                 # atlas, export, check, previews
    python assets/blender/trading_post.py --previews post --scale 50 --no-export
Options: --no-export  --no-preview  --previews post,trader,props  --scale 50

Writes assets/Shops/FarmPack_Trading.glb: one import and one texture for 4 models, with
the pack rules, helpers and stall frame of upgrade_shops.py. The game
(src/server/World/TradingPost.luau) relies on these parts:
  Stall_Trading     Frame, Awning, Sign, Goods, Wares, Glass. Frame has to stay centred.
  NPC_Trading       Body, Head, Held (Held is on the front)
  Prop_OrderBoard   Body, Sign, Notes (Notes are on the front)
  Prop_ShowStand    Body, Plaque (on the front). The cushion's top is at 2.9.
"""
import math
import os
import random

import upgrade_shops as U  # noqa: I001  (first: loads bpy and sets up the path)
import market as K
from mathutils import Vector
import market_textures as MT
from market import M, Acc, box, cage, cyl, lathe, limb, sphere, tube

U.ATLAS = os.path.join(K.TEX, "trading_post_atlas.png")
U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_Trading.glb")


def cell_note(S, params, rng):
    """A handwritten note: a heading, a few lines of ink and a coin."""
    seed = params
    r = random.Random(seed)
    u, v = MT.coords(S)
    col = MT.light_grad((250, 238, 208), v, 0.9, 1.04)
    ink = (96, 66, 44)
    col = MT.paint(col, U.line(u, v, (0.2, 0.84), (0.2 + r.uniform(0.35, 0.6), 0.84), 0.028), ink, 0.95)
    for k in range(3):
        y = 0.68 - 0.13 * k
        x = 0.16
        while x < 0.7:
            w = r.uniform(0.06, 0.16)
            col = MT.paint(col, U.line(u, v, (x, y), (min(x + w, 0.82), y + r.uniform(-0.01, 0.01)), 0.014), ink, 0.75)
            x += w + 0.05
    coin = ((u - 0.5) ** 2 + (v - 0.18) ** 2 < 0.085 ** 2)
    col = MT.paint(col, coin.astype("float32"), (238, 184, 60), 1.0)
    return col


NEW_CELLS = {  # market cell to replace -> (name, painter, params)
    "face_rosie": ("face_hank", U.cell_keeper, ("skin_d", "barley")),
    "face_fenwick": ("note_a", cell_note, 3),
    "face_marina": ("note_b", cell_note, 8),
    "face_barley": ("leather", U.cell_leather, (158, 98, 58)),
    "face_mason": ("rope", U.cell_rope, (222, 186, 124)),
    "cork": ("leather_dark", U.cell_leather, (104, 62, 42)),
    "stripe_pink": ("stripe_teal", MT.cell_stripes, ((64, 146, 146), MT.P["cream"])),
}
U.NEW_CELLS = NEW_CELLS


# ---------------------------------------------------------------------------
# What the animals give, as things on the shelves
# ---------------------------------------------------------------------------

def churn(a, T, s=1.0, cell="silver"):
    T = T @ M(s=s)
    a.add(lathe([(0.44, 0), (0.5, 0.06), (0.5, 0.85), (0.3, 1.15), (0.28, 1.35), (0.4, 1.42)], 16), T, cell, "cyl")
    a.add(lathe([(0.4, 0), (0.42, 0.08), (0.2, 0.18), (0.08, 0.26)], 14), T @ M(0, 0, 1.4), cell, "cyl")
    for z in (0.12, 0.8):
        a.add(cyl(0.53, 0.53, 0.07, 16, 0.02), T @ M(0, 0, z), "stone_dark", "cyl")
    for sx in (-1, 1):
        a.add(tube([(sx * 0.42, 0, 0.98), (sx * 0.64, 0, 1.06), (sx * 0.6, 0, 1.28), (sx * 0.34, 0, 1.3)], 0.045, 6, hint=Vector((0, 1, 0))), T, "stone_dark", "cyl")


def milk_bottle(a, T, s=1.0):
    T = T @ M(s=s)
    a.add(lathe([(0.24, 0), (0.27, 0.05), (0.27, 0.55), (0.13, 0.8), (0.13, 0.98)], 12), T, "white", "cyl")
    a.add(cyl(0.16, 0.16, 0.1, 12, 0.02), T @ M(0, 0, 0.96), "red", "cyl")


def egg_basket(a, T, s=1.0, n=7):
    T = T @ M(s=s)
    a.add(lathe([(0.42, 0), (0.6, 0.42), (0.64, 0.5), (0.56, 0.5), (0.5, 0.36)], 16), T, "burlap", "cyl", u_repeat=3)
    a.add(lathe([(0.6, 0.0), (0.66, 0.05), (0.6, 0.1)], 16, False, False), T @ M(0, 0, 0.42), "rope", "cyl", u_repeat=4)
    rng = random.Random(4)
    for k in range(n):
        ang = 2 * math.pi * k / max(n - 1, 1)
        r = 0 if k == n - 1 else 0.32
        a.add(sphere(0.18, 10, 7, 1, 1, 1.25), T @ M(math.cos(ang) * r, math.sin(ang) * r, 0.46 + (0.1 if r == 0 else 0), rx=rng.uniform(-30, 30), ry=rng.uniform(-30, 30)), ["cream", "wood_light", "white"][k % 3], "cyl")


def wool(a, T, s=1.0, cell="white", seed=1):
    """A curly fleece tied with string."""
    T = T @ M(s=s)
    rng = random.Random(seed)
    a.add(sphere(0.42, 12, 8, 1.15, 0.95, 0.9), T @ M(0, 0, 0.4), cell, "cyl")
    for k in range(16):
        z = 1 - 2 * (k + 0.5) / 16
        ang = k * 2.4
        q = math.sqrt(1 - z * z)
        p = (0.44 * q * math.cos(ang), 0.36 * q * math.sin(ang), 0.42 + 0.33 * z)
        a.add(sphere(rng.uniform(0.15, 0.2), 6, 4), T @ M(*p), cell, "cyl")
    ring = [(0.0, 0.52 * math.cos(t), 0.42 + 0.5 * math.sin(t)) for t in [2 * math.pi * k / 18 for k in range(19)]]
    a.add(tube(ring, 0.04, 5, hint=Vector((1, 0, 0))), T, "rope", "cyl")


def feather(a, T, L=1.0, cell="teal"):
    pts = [(0, 0, 0), (0.03, 0, L * 0.4), (0.12, 0, L * 0.8), (0.24, 0, L)]
    a.add(tube(pts, [0.025, 0.022, 0.016, 0.006], 5), T, "cream", "cyl")
    a.add(cage([(0.02, 0, L * 0.28, 0.03, 0.02), (0.05, 0, L * 0.42, 0.14, 0.03), (0.1, 0, L * 0.7, 0.16, 0.03), (0.18, 0, L * 0.92, 0.08, 0.02), (0.24, 0, L * 1.02, 0.02, 0.01)], 8, 1), T, cell, "cyl")


def feather_jar(a, T, s=1.0, cells=("teal", "white", "brown_cloth")):
    T = T @ M(s=s)
    a.add(lathe([(0.24, 0), (0.32, 0.12), (0.3, 0.42), (0.2, 0.54), (0.24, 0.62)], 14), T, "terracotta", "cyl")
    for k in range(5):
        feather(a, T @ M(0.05 * math.cos(k * 1.3), 0.05 * math.sin(k * 1.3), 0.4, rz=k * 75, ry=9 + 3 * k), 1.0, cells[k % len(cells)])


def scales(a, T):
    """Brass shop scales with two pans."""
    a.add(lathe([(0.55, 0), (0.55, 0.1), (0.2, 0.2), (0.1, 0.3)], 16), T, "wood_dark", "cyl")
    a.add(cyl(0.07, 0.05, 1.3, 10, 0.01), T @ M(0, 0, 0.2), "gold", "cyl")
    a.add(sphere(0.12, 10, 7), T @ M(0, 0, 1.55), "gold", "cyl")
    a.add(tube([(-0.95, 0, 1.34), (0, 0, 1.44), (0.95, 0, 1.5)], 0.05, 6, hint=Vector((0, 1, 0))), T, "gold", "cyl")
    for sx, z in ((-1, 1.34), (1, 1.5)):
        for k in range(3):
            ang = 2 * math.pi * k / 3
            a.add(tube([(sx * 0.95, 0, z), (sx * 0.95 + 0.32 * math.cos(ang), 0.32 * math.sin(ang), z - 0.75)], 0.015, 4), T, "gold", "cyl")
        a.add(lathe([(0.12, 0), (0.34, 0.08), (0.36, 0.14), (0.3, 0.1)], 14), T @ M(sx * 0.95, 0, z - 0.85), "gold", "cyl")


def coin_stack(a, T, n, seed=0):
    rng = random.Random(seed)
    for k in range(n):
        a.add(cyl(0.17, 0.17, 0.07, 14, 0.015), T @ M(rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), 0.07 * k), "gold", "cyl")


def pack_crate(a, T, s=1.0):
    K.crate(a, T @ M(s=s), 1.7, 1.4, 1.1, "wood_light", "wood")


# ---------------------------------------------------------------------------
# The stall
# ---------------------------------------------------------------------------

def make_stall():
    fr, aw, sg, g, gl = Acc(), Acc(), Acc(), Acc(), Acc()
    th = dict(stripe="stripe_teal", paint="teal", trim="cream")
    K.stall_frame(fr, th)
    zfront, _ = K.awning_shed(aw, fr, th)
    K.stall_sign(sg, fr, zfront + 0.35, K.AW_FRONT + 0.15)
    zt, cy = K.COUNTER_TOP, K.COUNTER_Y
    # counter: scales, a cash box with coins, eggs and milk
    scales(g, M(-2.7, cy, zt, rz=8))
    egg_basket(g, M(-4.9, cy, zt), 1.05)
    g.add(box(1.1, 0.75, 0.45, 0.05), M(2.6, cy, zt + 0.23, rz=-6), "wood_dark")
    g.add(box(0.95, 0.6, 0.06, 0.01), M(2.6, cy, zt + 0.45, rz=-6), "gold")
    g.add(box(1.1, 0.12, 0.6, 0.04), M(2.68, cy + 0.42, zt + 0.72, rz=-6, rx=-14), "wood_dark")
    for k, n in enumerate((5, 3, 7)):
        coin_stack(g, M(1.45 + 0.05 * k, cy - 0.35 + 0.37 * k, zt), n, k)
    milk_bottle(g, M(4.4, cy - 0.1, zt), 1.15)
    milk_bottle(g, M(5.1, cy + 0.15, zt), 1.15)
    # shelves (their own mesh, to stay under the triangle limit): wool, feathers, eggs, bottles
    w = Acc()
    sz = [K.DECK + z + 0.09 for z in K.SHELVES]
    for i, x in enumerate((-5.1, -3.5, 3.5, 5.1)):
        wool(w, M(x, K.SHELF_Y, sz[0], rz=20 * i), 0.92, ["white", "wood", "cream", "white"][i], i + 1)
    for i, x in enumerate((-5.2, -3.9, -2.6)):
        milk_bottle(w, M(x, K.SHELF_Y, sz[1]), 1.1)
        feather_jar(w, M(-x, K.SHELF_Y, sz[1], rz=40 * i), 0.8, [("teal", "white"), ("brown_cloth", "orange"), ("white", "stone_dark")][i])
    for x in (-4.6, 4.6):
        egg_basket(w, M(x, K.SHELF_Y, sz[2]), 0.85)
    for x in (-2.4, 2.4):
        wool(w, M(x, K.SHELF_Y, sz[2]), 0.75, "cream", 9)
    for x in (-4.6, 4.6):
        g.add(cyl(0.03, 0.03, 0.5, 4, 0), M(x, K.FY, 8.6), "iron", "cyl")
        K.lantern(g, gl, M(x, K.FY, 8.7), 0.9, "iron")
    # milk churns at the left front corner, crates ready to go at the right
    churn(g, M(-7.2, -5.2, 0), 1.35)
    churn(g, M(-8.5, -4.2, 0, rz=30), 1.2)
    pack_crate(g, M(7.6, -4.9, 0, rz=-10), 1.0)
    wool(g, M(7.6, -4.9, 0.85, rz=10), 0.95, "white", 5)
    # the back: crates on their way out between the planters
    U.planters(g, ("teal", "yellow"))
    for x in (-3.2, 3.2):
        U.wheel(g, M(x, K.BY + 0.5, 4.8), 1.6)
    return dict(Frame=fr, Awning=aw, Sign=sg, Goods=g, Wares=w, Glass=gl)


# ---------------------------------------------------------------------------
# Hank
# ---------------------------------------------------------------------------

def make_hank():
    """The trader: bowler hat, big ginger beard, sleeve garters, apron and a ledger."""
    b, h, t = Acc(), Acc(), Acc()
    K.body_base(b, dict(shoes="shoe", legs="brown_cloth", shirt="cream", collar="white", belt="leather_dark"))
    U.waistcoat(b, "teal", 26)
    K.front_sheet(b, [(0.95, 0.98, 0.78, 0.0), (1.5, 0.95, 0.76, 0.0), (2.2, 0.9, 0.72, 0.0)], 50, "burlap", 8)
    for z in (2.5, 2.78, 3.06):
        b.add(sphere(0.055, 8, 5), M(0.45, -0.72, z), "gold", "cyl")
    # watch chain across the waistcoat
    b.add(tube([(-0.5, -0.74, 2.62), (-0.2, -0.86, 2.46), (0.2, -0.86, 2.46), (0.45, -0.76, 2.6)], 0.035, 5), M(), "gold", "cyl")
    K.arm(b, -1, "hip", "cream", "skin_d")
    K.arm(b, 1, "hold", "cream", "skin_d")
    for sx, x, y, z in ((-1, -1.2, 0.06, 2.92), (1, 0.95, -0.1, 2.9)):  # sleeve garters
        b.add(cyl(0.28, 0.28, 0.12, 12, 0.03), M(x, y, z, ry=sx * -30), "red", "cyl")
    K.head(h, "face_hank", "skin_d")
    K.hair_cap(h, "hair_ginger", 3.85, fringe=False)
    # beard: a full one from ear to ear, with a curled moustache on top
    h.add(cage([(0, -0.3, 3.05, 0.3, 0.26), (0, -0.4, 3.25, 0.6, 0.46), (0, -0.38, 3.55, 0.84, 0.56), (0, -0.25, 3.8, 0.94, 0.62)], 12, 2), M(), "hair_ginger", "cyl")
    for sx in (-1, 1):
        h.add(limb([(0, -0.93, 3.88), (sx * 0.28, -1.0, 3.84), (sx * 0.52, -0.92, 3.86), (sx * 0.66, -0.82, 4.02)], [0.11, 0.13, 0.08, 0.03], 7, 1), M(), "hair_ginger", "cyl")
        h.add(limb([(sx * 0.9, 0.0, 4.3), (sx * 0.92, -0.12, 3.9), (sx * 0.8, -0.25, 3.7)], [0.1, 0.14, 0.14], 6, 1), M(), "hair_ginger", "cyl")
    # bowler hat
    T = M(0, 0.04, 4.8, rx=-5)
    h.add(lathe([(0.96, 0.02), (1.34, -0.02), (1.46, 0.07), (1.38, 0.13), (0.96, 0.12)], 28, False, False), T, "charcoal", "cyl")
    h.add(lathe([(1.02, 0.06), (1.03, 0.42), (0.92, 0.74), (0.62, 0.94), (0.0, 1.0)], 24, True, False, 1.0, 0.95), T, "charcoal", "cyl")
    h.add(lathe([(1.045, 0.1), (1.055, 0.14), (1.05, 0.32), (1.03, 0.35)], 24, False, False, 1.0, 0.95), T, "teal", "cyl")
    feather(h, T @ M(0.98, -0.1, 0.18, ry=14, rz=70), 1.0, "orange")
    # an open ledger with a quill
    L = M(0.8, -1.12, 2.5, rx=28, rz=-10)
    t.add(box(1.25, 0.95, 0.07, 0.02), L, "leather_dark")
    for sx in (-1, 1):
        t.add(box(0.57, 0.84, 0.08, 0.02), L @ M(sx * 0.3, 0, 0.06, ry=sx * -4), "white", "box", top="note_a" if sx < 0 else "note_b", top_full=True)
    feather(t, L @ M(0.45, 0.1, 0.08, ry=30, rz=20), 0.8, "white")
    return dict(Body=b, Head=h, Held=t)


# ---------------------------------------------------------------------------
# The order board and the show stand
# ---------------------------------------------------------------------------

def make_board():
    b, s, n = Acc(), Acc(), Acc()
    for sx in (-1, 1):
        b.add(box(0.5, 0.5, 7.4, 0.08), M(sx * 2.95, 0, 3.7), "wood_dark")
        b.add(sphere(0.32, 10, 7), M(sx * 2.95, 0, 7.55), "gold", "cyl")
        b.add(box(1.0, 1.0, 0.5, 0.1), M(sx * 2.95, 0, 0.25), "stone")
        b.add(tube([(sx * 2.95, 0.2, 2.4), (sx * 2.95, 1.3, 0.1)], 0.14, 6), M(), "wood", "cyl")
    b.add(box(5.5, 0.25, 4.4, 0.04), M(0, 0.05, 3.8), "planks", "box")
    for z in (1.55, 6.05):
        b.add(box(6.2, 0.42, 0.34, 0.06), M(0, 0, z), "wood", "along")
    # a little shingled roof that keeps the notes dry
    for sy in (-1, 1):
        b.add(box(7.2, 1.25, 0.16, 0.04), M(0, sy * 0.5, 7.75, rx=-sy * 32), "teal", "box")
    b.add(cyl(0.12, 0.12, 7.4, 8, 0.02), M(-3.7, 0, 8.08, ry=90), "wood_dark", "cyl")
    s.add(box(5.7, 0.3, 0.95, 0.06), M(0, -0.12, 6.72), "wood_dark", "box", front="sign")
    rng = random.Random(12)
    for row in range(2):
        for col in range(5):
            x = (col - 2) * 1.04 + rng.uniform(-0.05, 0.05)
            z = 4.95 - row * 2.0 + rng.uniform(-0.1, 0.1)
            T = M(x, -0.12, z, ry=rng.uniform(-6, 6))
            n.add(box(0.92, 0.05, 1.45, 0.01), T, "cream", "box", front="note_a" if (row + col) % 2 else "note_b")
            n.add(sphere(0.07, 8, 5), T @ M(0, -0.07, 0.6), ["red", "gold", "blue"][(row * 2 + col) % 3], "cyl")
    return dict(Body=b, Sign=s, Notes=n)


def make_stand():
    b, p = Acc(), Acc()
    # a barrel with a cushion on top and a rope round it
    b.add(lathe([(0.86, 0), (1.0, 0.5), (1.05, 1.15), (1.0, 1.8), (0.86, 2.3)], 20), M(), "planks_dark", "cyl", u_repeat=3)
    for z, r in ((0.35, 0.99), (0.75, 1.06), (1.55, 1.06), (1.95, 0.99)):
        b.add(cyl(r, r, 0.14, 20, 0.02), M(0, 0, z), "iron", "cyl")
    b.add(cyl(1.15, 1.15, 0.16, 22, 0.04), M(0, 0, 2.28), "wood_light", "cyl")
    b.add(cage([(0, 0, 2.42, 0.95, 0.95), (0, 0, 2.55, 1.12, 1.12), (0, 0, 2.75, 1.12, 1.12), (0, 0, 2.9, 0.86, 0.86)], 16, 1), M(), "red", "cyl")
    ring = [(1.13 * math.cos(q), 1.13 * math.sin(q), 2.65) for q in [2 * math.pi * k / 28 for k in range(29)]]
    b.add(tube(ring, 0.06, 6, hint=Vector((0, 0, 1))), M(), "gold", "cyl")
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        b.add(sphere(0.13, 8, 6), M(1.15 * math.cos(ang), 1.15 * math.sin(ang), 2.56), "gold", "cyl")
        b.add(cyl(0.05, 0.12, 0.3, 8, 0), M(1.17 * math.cos(ang), 1.17 * math.sin(ang), 2.2), "gold", "cyl")
    p.add(box(1.1, 0.12, 0.62, 0.05), M(0, -1.1, 1.15), "wood_dark", "box", front="sign")
    U.star(p, M(0, -1.2, 1.15), 0.2, "gold")
    return dict(Body=b, Plaque=p)


U.MODELS = {"Stall_Trading": make_stall, "NPC_Trading": make_hank, "Prop_OrderBoard": make_board, "Prop_ShowStand": make_stand}
U.PREVIEW_PREFIX = "trading"
U.SHOTS = {
    "post": ((1500, 1000), ((-8, -36, 9.5), (0.2, 0, 4.9), 38)),
    "trader": ((900, 900), ((-2.2, -12, 4.6), (0, 0, 3.0), 48)),
    "props": ((1300, 900), ((-1.5, -21, 6), (0.4, 0, 3.9), 44)),
}


def layout(kind, place):
    if kind == "trader":
        place("NPC_Trading")
        return
    if kind == "props":
        place("Prop_OrderBoard", 2.4)
        place("Prop_ShowStand", -4)
        return
    place("Stall_Trading")
    place("NPC_Trading", 0, -0.9, K.DECK)
    # where the game puts them (TradingPost.luau): its +X is Blender's -X seen from the front
    place("Prop_OrderBoard", -11, -2.5, 0, 14)
    place("Prop_ShowStand", 10.6, -3)


U.layout = layout

if __name__ == "__main__":
    U.main()
