"""Painted texture atlas for the Farmerville market (stalls, props, shopkeepers).

Run with any Python that has numpy + Pillow (the Blender venv works):
    python3 assets/blender/market_textures.py
Writes assets/textures/market_atlas.png (1024, stalls + NPCs), market_atlas_512.png
(props) and market_preview_plaza.png (preview ground only).

The atlas is an 8 x 8 grid of 128 px cells. Every cell is a little hand-painted
swatch: a warm vertical light gradient (darker, cooler at the bottom; lighter,
warmer at the top), soft brush dabs, and a pale highlight on the top edge. market.py
maps every primitive onto a whole cell (v = height within the part), so each piece
gets the painterly "lit from above" gradient of the tree assets without baking.
Special cells: wood grain, planks, awning stripes, bricks, stone blocks, hay,
burlap, water, a cork notice board, the blank sign board and painted faces.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "textures"))
GRID = 8
CS = 128  # cell size at 1024

# --- palette ---------------------------------------------------------------
P = {
    "wood": (164, 112, 70), "wood_light": (212, 166, 112), "wood_dark": (118, 78, 50),
    "cream": (246, 232, 204), "white": (240, 238, 228), "stone": (194, 184, 178),
    "stone_dark": (164, 152, 158), "iron": (52, 70, 62), "gold": (232, 190, 98),
    "terracotta": (212, 122, 82), "leaf": (118, 178, 70), "leaf_dark": (70, 132, 62),
    "apple": (214, 62, 52), "apple_green": (156, 200, 70), "carrot": (240, 136, 44), "pumpkin": (236, 150, 50),
    "hay": (232, 196, 106), "burlap": (204, 172, 122), "pink": (232, 136, 168), "rose": (196, 88, 120),
    "blue": (96, 156, 208), "navy": (60, 74, 110), "teal": (80, 160, 160), "yellow": (246, 206, 84),
    "purple": (156, 116, 182), "red": (204, 74, 66), "orange": (232, 128, 56), "green_paint": (110, 150, 96),
    "sage": (150, 176, 120), "denim": (86, 112, 150), "brown_cloth": (130, 96, 70), "charcoal": (74, 74, 84),
    "shoe": (96, 64, 46), "hair_brown": (110, 70, 44), "hair_ginger": (192, 100, 50), "hair_dark": (54, 44, 40),
    "hair_blond": (226, 184, 104), "hair_grey": (186, 182, 176), "skin_a": (234, 192, 160),
    "skin_b": (196, 144, 108), "skin_c": (148, 102, 74), "skin_d": (240, 204, 172), "skin_e": (180, 132, 100),
    "straw": (236, 204, 124), "glow": (255, 226, 150), "lilac": (190, 170, 214), "mint": (170, 214, 186),
    "brick_red": (184, 92, 70), "silver": (180, 186, 196), "soil": (110, 78, 56),
}

# (name, kind, params). Index in this list = cell position (row-major from top-left).
CELLS = [
    ("wood", "wood", P["wood"]), ("wood_light", "wood", P["wood_light"]), ("wood_dark", "wood", P["wood_dark"]),
    ("planks", "planks", P["wood_light"]), ("planks_dark", "planks", P["wood"]),
    ("cream", "grad", P["cream"]), ("white", "grad", P["white"]), ("stone", "grad", P["stone"]),
    ("stone_dark", "grad", P["stone_dark"]), ("iron", "grad", P["iron"]), ("gold", "grad", P["gold"]),
    ("terracotta", "grad", P["terracotta"]), ("leaf", "leafy", P["leaf"]), ("leaf_dark", "leafy", P["leaf_dark"]),
    ("apple", "grad", P["apple"]), ("apple_green", "grad", P["apple_green"]),
    ("carrot", "grad", P["carrot"]), ("hay", "hay", P["hay"]),
    ("burlap", "burlap", P["burlap"]), ("pink", "grad", P["pink"]), ("rose", "grad", P["rose"]),
    ("blue", "grad", P["blue"]), ("navy", "grad", P["navy"]), ("teal", "grad", P["teal"]),
    ("yellow", "grad", P["yellow"]), ("purple", "grad", P["purple"]), ("red", "grad", P["red"]),
    ("orange", "grad", P["orange"]), ("green_paint", "grad", P["green_paint"]), ("sage", "grad", P["sage"]),
    ("denim", "grad", P["denim"]), ("brown_cloth", "grad", P["brown_cloth"]), ("charcoal", "grad", P["charcoal"]),
    ("shoe", "grad", P["shoe"]), ("hair_brown", "hair", P["hair_brown"]), ("hair_ginger", "hair", P["hair_ginger"]),
    ("hair_dark", "hair", P["hair_dark"]), ("hair_grey", "hair", P["hair_grey"]),
    ("straw", "straw", P["straw"]), ("glow", "glow", P["glow"]), ("lilac", "grad", P["lilac"]),
    ("mint", "grad", P["mint"]), ("silver", "grad", P["silver"]), ("soil", "grad", P["soil"]),
    ("stripe_pink", "stripes", (P["rose"], P["cream"])), ("stripe_green", "stripes", ((96, 150, 92), P["cream"])),
    ("stripe_blue", "stripes", ((76, 140, 198), P["white"])), ("stripe_gold", "stripes", ((230, 170, 62), P["cream"])),
    ("stripe_rust", "stripes", ((200, 104, 64), P["cream"])),
    ("bricks", "bricks", P["brick_red"]), ("stone_blocks", "blocks", P["stone"]), ("water", "water", P["teal"]),
    ("cork", "cork", None), ("sign", "sign", P["cream"]),
    ("face_rosie", "face", ("skin_a", "rosie")), ("face_fenwick", "face", ("skin_b", "fenwick")),
    ("face_marina", "face", ("skin_c", "marina")), ("face_barley", "face", ("skin_d", "barley")),
    ("face_mason", "face", ("skin_e", "mason")),
    ("skin_a", "skin", P["skin_a"]), ("skin_b", "skin", P["skin_b"]), ("skin_c", "skin", P["skin_c"]),
    ("skin_d", "skin", P["skin_d"]), ("skin_e", "skin", P["skin_e"]),
]
ALIAS = {"pumpkin": "orange"}
assert len(CELLS) <= GRID * GRID, len(CELLS)
INDEX = {n: i for i, (n, _, _) in enumerate(CELLS)}
STRIPES = 8  # stripes per stripes cell (market.py lines scallops up with them)


def cell_uv(name, u, v, margin=0.07):
    """u, v in 0..1 inside a cell -> atlas UV (v = 0 at the cell bottom)."""
    i = INDEX[ALIAS.get(name, name)]
    c, r = i % GRID, i // GRID
    u = min(max(u, 0.0), 1.0)
    v = min(max(v, 0.0), 1.0)
    return ((c + margin + (1 - 2 * margin) * u) / GRID, 1 - (r + 1) / GRID + (margin + (1 - 2 * margin) * v) / GRID)


# --- painting helpers (float arrays 0..255, shape (S, S, 3), row 0 = top) ----

def coords(S):
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    u = (x + 0.5) / S
    v = 1.0 - (y + 0.5) / S  # v = 0 bottom
    return u, v


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def light_grad(base, v, lo=0.76, hi=1.12):
    """Warm top / cool bottom gradient."""
    base = np.array(base, np.float32)
    v = np.clip(v, 0, 1)
    f = lo + (hi - lo) * (v ** 0.85)
    col = base[None, None, :] * f[..., None]
    warm = np.array([12, 7, -6], np.float32)
    cool = np.array([-8, -4, 10], np.float32)
    col += warm[None, None] * v[..., None] + cool[None, None] * (1 - v)[..., None]
    return col


def brush_field(S, rng, n=60, ang=0.25, ln=(0.15, 0.4), wd=(0.04, 0.1), amp=0.07):
    """Multiplicative soft brush dabs: returns factor field around 1.0."""
    u, v = coords(S)
    f = np.zeros((S, S), np.float32)
    for _ in range(n):
        cx, cy = rng.uniform(-0.1, 1.1), rng.uniform(-0.1, 1.1)
        a = rng.gauss(ang, 0.25)
        L, W = rng.uniform(*ln), rng.uniform(*wd)
        du, dv = u - cx, v - cy
        p = du * math.cos(a) + dv * math.sin(a)
        q = -du * math.sin(a) + dv * math.cos(a)
        g = np.exp(-(p / L) ** 2 * 2 - (q / W) ** 2 * 2)
        f += g * rng.uniform(-1, 1)
    f = f / max(1e-6, np.abs(f).max())
    return 1.0 + f * amp


def top_edge(col, v, amt=0.1, width=0.06):
    h = 1 - smooth(0, width, 1 - v)
    return col * (1 + amt * h)[..., None] + 12 * h[..., None]


def bottom_shade(col, v, amt=0.12, width=0.1):
    s = 1 - smooth(0, width, v)
    return col * (1 - amt * s)[..., None]


def blob(u, v, cx, cy, rx, ry):
    return np.exp(-(((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2) * 2.2)


def ell(u, v, cx, cy, rx, ry, soft=0.004):
    d = ((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2
    return 1 - smooth(1 - soft / min(rx, ry), 1 + soft / min(rx, ry), d)


def paint(col, mask, c, a=1.0):
    c = np.array(c, np.float32)
    m = (mask * a)[..., None]
    return col * (1 - m) + c[None, None] * m


# --- cell painters -----------------------------------------------------------

def cell_grad(S, base, rng, amp=0.07):
    u, v = coords(S)
    col = light_grad(base, v) * brush_field(S, rng, amp=amp)[..., None]
    col = top_edge(col, v)
    return bottom_shade(col, v)


def cell_skin(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.9, 1.06) * brush_field(S, rng, amp=0.03)[..., None]
    return col


def cell_wood(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.8, 1.1)
    grain = np.zeros((S, S), np.float32)
    for _ in range(26):  # vertical grain streaks
        cx = rng.uniform(0, 1)
        w = rng.uniform(0.004, 0.02)
        wav = 0.01 * np.sin(v * rng.uniform(4, 12) + rng.uniform(0, 6))
        grain += np.exp(-((u - cx - wav) / w) ** 2) * rng.uniform(-1, 1)
    col *= (1 + 0.09 * np.clip(grain, -1.5, 1.5))[..., None]
    col *= brush_field(S, rng, n=30, ang=1.5, amp=0.05)[..., None]
    # a knot or two
    for _ in range(2):
        kx, ky = rng.uniform(0.2, 0.8), rng.uniform(0.2, 0.8)
        col = paint(col, ell(u, v, kx, ky, 0.03, 0.05, 0.02), np.array(base) * 0.7, 0.6)
    return bottom_shade(top_edge(col, v, 0.08), v)


def cell_planks(S, base, rng, n=4):
    u, v = coords(S)
    col = np.zeros((S, S, 3), np.float32)
    for k in range(n):  # horizontal planks, grain along u
        b = np.array(base, np.float32) * rng.uniform(0.9, 1.08)
        m = ((v >= k / n) & (v < (k + 1) / n)).astype(np.float32)
        lv = (v - k / n) * n
        pc = light_grad(b, lv, 0.84, 1.1)
        grain = np.zeros((S, S), np.float32)
        for _ in range(10):
            cy = rng.uniform(0, 1)
            wav = 0.04 * np.sin(u * rng.uniform(3, 9) + rng.uniform(0, 6))
            grain += np.exp(-((lv - cy - wav) / rng.uniform(0.03, 0.09)) ** 2) * rng.uniform(-1, 1)
        pc *= (1 + 0.08 * np.clip(grain, -1.5, 1.5))[..., None]
        seam = 1 - smooth(0.0, 0.09, np.minimum(lv, 1 - lv))
        pc *= (1 - 0.35 * seam)[..., None]
        hi = 1 - smooth(0.06, 0.16, 1 - lv)
        pc += 14 * hi[..., None]
        col += pc * m[..., None]
    # nail heads near both ends
    for k in range(n):
        for x in (0.06, 0.94):
            col = paint(col, ell(u, v, x, (k + 0.5) / n, 0.012, 0.03), (70, 56, 48), 0.8)
    return col * brush_field(S, rng, n=30, amp=0.04)[..., None]


def cell_stripes(S, cols, rng):
    u, v = coords(S)
    n = STRIPES
    k = np.floor(u * n).astype(int)
    lu = u * n - k
    c1 = np.array(cols[0], np.float32)
    c2 = np.array(cols[1], np.float32)
    base = np.where((k % 2 == 0)[..., None], c1[None, None], c2[None, None])
    col = base * (0.86 + 0.24 * v ** 0.8)[..., None]
    fold = 1 - 0.07 * np.cos(lu * 2 * math.pi)  # soft fabric fold per stripe
    col *= fold[..., None]
    col *= brush_field(S, rng, n=50, ang=1.5, amp=0.04)[..., None]
    # thin painted seam between stripes
    seam = 1 - smooth(0.0, 0.035, np.minimum(lu, 1 - lu))
    col *= (1 - 0.12 * seam)[..., None]
    return col


def cell_bricks(S, base, rng):
    u, v = coords(S)
    col = np.zeros((S, S, 3), np.float32) + np.array((206, 192, 172), np.float32)
    rows = 6
    for r in range(rows):
        off = 0.25 if r % 2 else 0.0
        for c in range(-1, 3):
            x0 = c * 0.5 + off
            b = np.array(base, np.float32) * rng.uniform(0.85, 1.12) + rng.uniform(-8, 8)
            cx, cy = x0 + 0.25, (r + 0.5) / rows
            d = np.maximum(np.abs(u - cx) / 0.225, np.abs(v - cy) / (0.5 / rows - 0.022))
            m = 1 - smooth(0.92, 1.0, d)
            shade = light_grad(b, np.clip((v - cy) * rows + 0.5, 0, 1), 0.85, 1.1)
            col = col * (1 - m[..., None]) + shade * m[..., None]
    col *= brush_field(S, rng, n=40, amp=0.05)[..., None]
    return light_grad((255, 255, 255), v, 0.88, 1.04) / 255.0 * col


def cell_blocks(S, base, rng):
    """Two courses of big rounded stone blocks (fountain basin)."""
    u, v = coords(S)
    col = np.zeros((S, S, 3), np.float32) + np.array(base, np.float32) * 0.62
    for r in range(2):
        off = 0.2 if r % 2 else 0.0
        for c in range(-1, 4):
            cx, cy = c * 0.36 + off + 0.18, (r + 0.5) / 2
            b = np.array(base, np.float32) * rng.uniform(0.92, 1.06)
            d = (np.abs(u - cx) / 0.165) ** 4 + (np.abs(v - cy) / 0.225) ** 4
            m = 1 - smooth(0.75, 1.0, d)
            shade = light_grad(b, np.clip((v - cy) / 0.45 + 0.5, 0, 1), 0.82, 1.12)
            col = col * (1 - m[..., None]) + shade * m[..., None]
    col *= brush_field(S, rng, n=50, amp=0.06)[..., None]
    return top_edge(col, v, 0.1)


def cell_hay(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.82, 1.1)
    f = np.zeros((S, S), np.float32)
    for _ in range(140):
        cy, cx = rng.uniform(0, 1), rng.uniform(-0.2, 1.2)
        a = rng.gauss(0.0, 0.25)
        L = rng.uniform(0.15, 0.4)
        du, dv = u - cx, v - cy
        p = du * math.cos(a) + dv * math.sin(a)
        q = -du * math.sin(a) + dv * math.cos(a)
        f += np.exp(-(p / L) ** 2 - (q / 0.006) ** 2) * rng.uniform(-1, 1)
    col *= (1 + 0.14 * np.clip(f, -1.2, 1.2))[..., None]
    return bottom_shade(col, v)


def cell_burlap(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.8, 1.1)
    weave = 0.035 * (np.sin(u * S * 0.9) * np.sin(v * S * 0.9))
    col *= (1 + weave)[..., None]
    col *= brush_field(S, rng, n=40, amp=0.06)[..., None]
    return bottom_shade(col, v, 0.2, 0.15)


def cell_leafy(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.75, 1.15)
    for _ in range(50):  # leaf-shaped dabs, lighter/darker
        cx, cy = rng.uniform(0, 1), rng.uniform(0, 1)
        m = ell(u, v, cx, cy, rng.uniform(0.04, 0.08), rng.uniform(0.02, 0.04), 0.02)
        col = paint(col, m, np.array(base) * rng.choice([0.85, 1.15, 1.25]) + (8, 8, -4), 0.35)
    return col


def cell_hair(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.78, 1.15)
    f = np.zeros((S, S), np.float32)
    for _ in range(60):  # flowing strands (mostly vertical)
        cx = rng.uniform(0, 1)
        w = rng.uniform(0.01, 0.03)
        wav = 0.03 * np.sin(v * 6 + rng.uniform(0, 6))
        f += np.exp(-((u - cx - wav) / w) ** 2) * rng.uniform(-1, 1)
    col *= (1 + 0.1 * np.clip(f, -1.5, 1.5))[..., None]
    return col


def cell_straw(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.85, 1.08)
    weave = np.sin(u * 40) * np.sin(v * 40)
    col *= (1 + 0.06 * weave)[..., None]
    col *= brush_field(S, rng, n=30, amp=0.04)[..., None]
    return col


def cell_glow(S, base, rng):
    u, v = coords(S)
    g = blob(u, v, 0.5, 0.45, 0.6, 0.7)
    col = np.array(base, np.float32)[None, None] * (0.85 + 0.2 * g)[..., None]
    return np.minimum(col + 30 * g[..., None], 255)


def cell_water(S, base, rng):
    u, v = coords(S)
    col = np.zeros((S, S, 3), np.float32) + np.array((70, 150, 170), np.float32)
    col *= (0.9 + 0.15 * blob(u, v, 0.4, 0.6, 0.6, 0.6))[..., None]
    for _ in range(26):  # ripple rings / glints
        cx, cy = rng.uniform(0, 1), rng.uniform(0, 1)
        r = rng.uniform(0.04, 0.14)
        d = np.sqrt(((u - cx) / 1.6) ** 2 + (v - cy) ** 2)
        ring = np.exp(-((d - r) / 0.008) ** 2)
        col = paint(col, ring, (170, 226, 230), 0.45)
    for _ in range(18):
        m = ell(u, v, rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0.02, 0.05), 0.008, 0.01)
        col = paint(col, m, (236, 250, 250), 0.8)
    return col * brush_field(S, rng, n=40, amp=0.05)[..., None]


def cell_cork(S, base, rng):
    u, v = coords(S)
    col = light_grad((196, 150, 104), v, 0.85, 1.08)
    nz = rng and np.random.default_rng(5).random((S, S)).astype(np.float32)
    col *= (0.93 + 0.12 * nz)[..., None]
    notes = [((0.25, 0.68), (246, 236, 200), -0.08), ((0.7, 0.7), (250, 214, 216), 0.06),
             ((0.32, 0.27), (214, 236, 246), 0.05), ((0.74, 0.3), (240, 240, 190), -0.05)]
    for (cx, cy), c, rot in notes:
        du, dv = u - cx, v - cy
        p = du * math.cos(rot) + dv * math.sin(rot)
        q = -du * math.sin(rot) + dv * math.cos(rot)
        m = ((np.abs(p) < 0.17) & (np.abs(q) < 0.15)).astype(np.float32)
        col = paint(col, np.clip(m * 1.0, 0, 1), np.array(c) * 0.75, 0.35)  # shadow-ish
        sh = ((np.abs(p - 0.01) < 0.17) & (np.abs(q + 0.01) < 0.15))
        col = paint(col, m, c)
        for k in range(4):  # scribbled "writing" lines (no real text)
            ly = 0.08 - k * 0.05
            lm = (np.abs(q - ly) < 0.007) & (np.abs(p) < 0.13 - 0.03 * (k % 2))
            col = paint(col, lm.astype(np.float32), (110, 100, 120), 0.6)
        col = paint(col, ell(u, v, cx + 0.12 * math.sin(-rot), cy + 0.13, 0.02, 0.02), (210, 70, 70))
    return col


def cell_sign(S, base, rng):
    u, v = coords(S)
    col = light_grad(base, v, 0.94, 1.04) * brush_field(S, rng, n=40, amp=0.03)[..., None]
    e = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    border = (e < 0.05).astype(np.float32) * (e > 0.025)
    col = paint(col, border, (150, 112, 76), 0.7)
    return col


def cell_face(S, params, rng):
    skin_name, who = params
    base = P[skin_name]
    u, v = coords(S)
    col = light_grad(base, v, 0.9, 1.06) * brush_field(S, rng, amp=0.03)[..., None]
    dark = (58, 40, 36)
    ey = 0.47
    ex = 0.2
    # cheeks
    for sx in (-1, 1):
        col = paint(col, blob(u, v, 0.5 + sx * 0.29, 0.36, 0.07, 0.05), (236, 120, 110), 0.38)
    # eyes: tall ovals with a white glint
    for sx in (-1, 1):
        cx = 0.5 + sx * ex
        col = paint(col, ell(u, v, cx, ey, 0.04, 0.06), dark)
        col = paint(col, ell(u, v, cx + 0.012, ey + 0.024, 0.013, 0.016), (255, 255, 255))
        # brows
        bm = ell(u, v, cx, ey + 0.115, 0.06, 0.016)
        bc = {"rosie": (150, 70, 40), "fenwick": (90, 66, 50), "marina": (40, 30, 30),
              "barley": (190, 150, 80), "mason": (50, 40, 36)}[who]
        col = paint(col, bm, bc, 0.9)
        if who in ("rosie", "marina"):  # lashes
            for k in (-1, 1):
                lm = ell(u, v, cx + sx * 0.045, ey + 0.05, 0.016, 0.008)
                col = paint(col, lm, dark)
    # smile: arc
    d = np.sqrt(((u - 0.5) / 1.0) ** 2 + ((v - 0.33) / 0.8) ** 2)
    arc = (np.abs(d - 0.085) < 0.012) & (v < 0.31) & (np.abs(u - 0.5) < 0.08)
    col = paint(col, arc.astype(np.float32), (140, 60, 60))
    if who == "barley":  # freckles
        r2 = random.Random(9)
        for sx in (-1, 1):
            for _ in range(6):
                col = paint(col, ell(u, v, 0.5 + sx * r2.uniform(0.2, 0.34), r2.uniform(0.34, 0.42), 0.01, 0.01), (176, 110, 70), 0.7)
    return col


PAINTERS = {"grad": cell_grad, "wood": cell_wood, "planks": cell_planks, "stripes": cell_stripes,
            "bricks": cell_bricks, "blocks": cell_blocks, "hay": cell_hay, "burlap": cell_burlap,
            "leafy": cell_leafy, "hair": cell_hair, "straw": cell_straw, "glow": cell_glow,
            "water": cell_water, "cork": cell_cork, "sign": cell_sign, "face": cell_face, "skin": cell_skin}


def make_atlas():
    os.makedirs(OUT, exist_ok=True)
    S = CS * GRID
    img = np.zeros((S, S, 3), np.float32) + 128
    for i, (name, kind, params) in enumerate(CELLS):
        rng = random.Random(1000 + i)
        cell = PAINTERS[kind](CS, params, rng)
        c, r = i % GRID, i // GRID
        img[r * CS:(r + 1) * CS, c * CS:(c + 1) * CS] = cell
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    p1 = os.path.join(OUT, "market_atlas.png")
    im.save(p1)
    im.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, "market_atlas_512.png"))
    return p1


def make_plaza(size=1024, seed=77):
    """Preview-only ground: warm herringbone-ish brick paving."""
    rng = random.Random(seed)
    u, v = coords(size)
    col = np.zeros((size, size, 3), np.float32) + np.array((176, 160, 146), np.float32)
    n = 16
    for r in range(n):
        off = 0.5 / n * (r % 2)
        for c in range(-1, n // 2 + 1):
            cx = (c + 0.5) * 2 / n + off
            cy = (r + 0.5) / n
            b = np.array(rng.choice([(206, 138, 106), (196, 124, 96), (214, 156, 118), (190, 132, 110)]), np.float32)
            b = b * rng.uniform(0.94, 1.05)
            x0, x1 = int((cx - 1.0 / n) * size), int((cx + 1.0 / n) * size)
            y0, y1 = int((1 - cy - 0.5 / n) * size), int((1 - cy + 0.5 / n) * size)
            x0, x1 = max(x0, 0), min(x1, size)
            y0, y1 = max(y0, 0), min(y1, size)
            if x1 <= x0 or y1 <= y0:
                continue
            uu, vv = u[y0:y1, x0:x1], v[y0:y1, x0:x1]
            d = np.maximum(np.abs(uu - cx) / (1.0 / n), np.abs(vv - cy) / (0.5 / n))
            m = 1 - smooth(0.86, 0.97, d)
            sh = light_grad(b, np.clip((vv - cy) * n + 0.5, 0, 1), 0.9, 1.06)
            col[y0:y1, x0:x1] = col[y0:y1, x0:x1] * (1 - m[..., None]) + sh * m[..., None]
    col *= brush_field(size, rng, n=200, amp=0.05)[..., None]
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8))
    im.save(os.path.join(OUT, "market_preview_plaza.png"))


if __name__ == "__main__":
    make_atlas()
    make_plaza()
    print("ok")
