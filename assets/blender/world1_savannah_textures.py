"""Painted textures for the World 1 savannah packs (PIL + numpy only, no Blender).

    python assets/blender/world1_savannah_textures.py    # w1_savannah_foliage.png, w1_savannah_flowers.png, w1_savannah_bark.png

Laid out like the meadow's and the jungle's sheets, so world1_trees.Plant can draw from any of them: 4 x 4 cells of leaves,
eight flowers (whole plants from the side, then single blooms from above) and four barks. The greens start where the
jungle's stop and run through olive to gold and rust. "ivy" and "willow_d" are the names world1_props' helpers ask for.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import tree_textures as TT
from world1_jungle_textures import fan
from world1_textures import CELL, SIZE, SS, S, blades, cluster, dot, leaf, new, petals, shade, strands

CELLS = {
    "puff_l": (0, 0), "puff_m": (0, 1), "puff_d": (0, 2), "gold_l": (0, 3),
    "gold_d": (1, 0), "rust": (1, 1), "fever": (1, 2), "palm": (1, 3),
    "aloe": (2, 0), "spear": (2, 1), "grass": (2, 2), "grass_o": (2, 3),
    "grass_r": (3, 0), "papyrus": (3, 1), "ivy": (3, 2), "willow_d": (3, 3),
}
BARKS = {"acacia": 0, "baobab": 1, "fever": 2, "quiver": 3}
FLOWERS = ["LionsEar", "SunDaisy", "Everlasting", "Agapanthus", "Crinum", "FireLily", "DesertRose", "Protea"]


def rect(name, inset=0.012):
    r, c = CELLS[name]
    k = inset / 4
    return (c / 4 + k, 1 - (r + 1) / 4 + k, (c + 1) / 4 - k, 1 - r / 4 - k)


def flower_rect(kind, top=False, inset=0.012):
    i = FLOWERS.index(kind)
    r, c, k = i // 4 + (2 if top else 0), i % 4, inset / 4
    return (c / 4 + k, 1 - (r + 1) / 4 + k, (c + 1) / 4 - k, 1 - r / 4 - k)


# ---------------------------------------------------------------------------
# Leaves
# ---------------------------------------------------------------------------

def fleshy(col, rim, width, teeth=0, bands=0):
    """One thick upright leaf, from the bottom of the cell to the top: toothed for an aloe, banded for a spear plant."""
    im, d = new()
    c, n = S / 2, 60
    W = lambda t: S * width * (1 - t ** 2.4) ** 0.75 * (0.82 + 0.18 * math.sin(math.pi * t))
    y = lambda t: S * (1 - 0.97 * t)
    for i in range(teeth):
        t = (i + 0.5) / teeth * 0.9
        for s in (-1, 1):
            d.polygon([(c + s * W(t) * 0.9, y(t - 0.018)), (c + s * (W(t) + S * 0.035), y(t + 0.022)), (c + s * W(t) * 0.9, y(t + 0.03))], fill=shade(rim, 1.0))
    for k, cc in ((1.0, rim), (0.84, col)):
        for s, f in ((-1, 1.08), (1, 0.90)):
            d.polygon([(c, y(0))] + [(c + s * W(i / n) * k, y(i / n)) for i in range(n + 1)] + [(c, y(1))], fill=shade(cc, f, 0.1))
    for i in range(bands):
        t = 0.04 + 0.88 * i / bands
        pts = [(c + x * W(t) * 0.80, y(t + 0.02 * math.sin(x * 5 + i * 1.7))) for x in np.linspace(-1, 1, 13)]
        d.line(pts, fill=shade(col, 0.74), width=int(4.4 * SS), joint="curve")
    d.line([(c - W(0.3) * 0.35, y(0.06)), (c - S * 0.01, y(0.88))], fill=shade(col, 1.22, 0.2), width=int(3 * SS))
    return im


def papyrus(rng):
    """Tall stalks, each with a round mop of fine rays."""
    im, d = new()
    heads = [(0.18, 0.60), (0.82, 0.64), (0.36, 0.74), (0.66, 0.80), (0.50, 0.62), (0.50, 0.86)]
    for x, h in heads:
        d.line([(S * (0.5 + (x - 0.5) * 0.45), S), (S * x, S * (1 - h))], fill=shade((134, 166, 72), rng.uniform(0.86, 1.02)), width=int(3.2 * SS))
    for x, h in heads:
        X, Y, R = S * x, S * (1 - h), S * 0.135
        for i in range(90):
            a = rng.uniform(-math.pi, 0.0) if rng.random() < 0.72 else rng.uniform(0, math.pi)
            l = R * rng.uniform(0.75, 1.0)
            x1, y1 = X + math.cos(a) * l, Y + math.sin(a) * l * 0.92 + l * 0.12
            d.line([(X, Y), (x1, y1)], fill=shade(rng.choice([(164, 196, 84), (190, 208, 100), (138, 176, 76)]), rng.uniform(0.9, 1.1)), width=int(1.7 * SS))
            dot(d, x1, y1, S * 0.006, (222, 196, 112))
    for i in range(14):
        x = rng.uniform(0.3, 0.7)
        leaf(d, S * x, S, -math.pi / 2 + (x - 0.5) * 2.4 + rng.uniform(-0.2, 0.2), S * rng.uniform(0.25, 0.42), S * 0.04, (142, 176, 76), rng.uniform(0.85, 1.05), 0.7)
    return im


def ears(im, rng, col, n=7):
    """Seed heads nodding over the blades of a grass cell."""
    d = ImageDraw.Draw(im)
    for i in range(n):
        x0 = 0.24 + 0.52 * i / (n - 1) + rng.uniform(-0.03, 0.03)
        h, lean = rng.uniform(0.66, 0.9), (x0 - 0.5) * 0.55 + rng.uniform(-0.05, 0.05)
        P = lambda t: (S * (x0 + lean * t * t), S * (1 - h * t))
        d.line([P(t) for t in np.linspace(0, 1, 10)], fill=shade(col, 0.8), width=int(1.8 * SS))
        for j in range(9):
            t = 0.74 + 0.27 * j / 8
            x, y = P(t)
            for s in (-1, 1):
                leaf(d, x, y, -math.pi / 2 + s * 0.6 + lean, S * 0.042 * (1.15 - 0.06 * j), S * 0.017, col, rng.uniform(0.95, 1.14), 0.8, False)
    return im


def foliage():
    rng = random.Random(77)
    small = dict(n=300, L=(0.06, 0.09), w=(0.6, 0.8))
    art = {
        "puff_l": cluster(rng, (186, 206, 84), (138, 164, 66), **small),
        "puff_m": cluster(rng, (152, 184, 74), (108, 142, 60), **small),
        "puff_d": cluster(rng, (112, 150, 66), (78, 112, 56), **small),
        "gold_l": cluster(rng, (240, 206, 92), (200, 160, 66)),
        "gold_d": cluster(rng, (208, 166, 72), (164, 126, 58)),
        "rust": cluster(rng, (228, 136, 66), (178, 94, 52), **small),
        "fever": cluster(rng, (204, 220, 104), (156, 182, 76), **small),
        "palm": fan(rng, (164, 188, 86)),
        "aloe": fleshy((132, 176, 108), (206, 128, 84), 0.19, teeth=11),
        "spear": fleshy((140, 174, 92), (226, 210, 116), 0.15, bands=13),
        "grass": ears(blades(rng, [(232, 196, 96), (246, 216, 122), (212, 172, 80)], 56, width=0.013), rng, (240, 204, 120)),
        "grass_o": ears(blades(rng, [(176, 192, 82), (204, 206, 98), (148, 178, 74)], 56, width=0.013), rng, (226, 210, 118), 5),
        "grass_r": ears(blades(rng, [(218, 134, 72), (236, 168, 92), (194, 110, 64)], 54, width=0.013), rng, (240, 180, 116)),
        "papyrus": papyrus(rng),
        "ivy": cluster(rng, (164, 184, 80), (118, 138, 62), n=110, L=(0.11, 0.15), w=(0.7, 0.9), tip=0.65),
        "willow_d": strands(rng, (176, 184, 86)),
    }
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for name, im in art.items():
        r, c = CELLS[name]
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (c * CELL, r * CELL))
    TT.pad_transparent(sheet, 6).save(os.path.join(TT.TEX_DIR, "w1_savannah_foliage.png"))


# ---------------------------------------------------------------------------
# Flowers
# ---------------------------------------------------------------------------

def bloom(d, kind, x, y, r, rng, side=True):
    q = 0.74 if side else 1.0
    if kind == "LionsEar":
        for n, L, c in ((13, 1.0, (238, 118, 38)), (11, 0.74, (250, 150, 56)), (8, 0.46, (255, 184, 88))):
            petals(d, x, y, n, r * L, r * 0.24, c, 1.0, n * 0.3, q, 0.8)
    elif kind == "SunDaisy":
        petals(d, x, y, 14, r, r * 0.36, (250, 142, 40), 0.96, 0.1, q, 0.75)
        petals(d, x, y, 14, r * 0.58, r * 0.26, (214, 74, 46), 1.0, 0.1, q, 0.75)
        dot(d, x, y, r * 0.24, (255, 214, 92))
    elif kind == "Everlasting":
        petals(d, x, y, 16, r, r * 0.36, (255, 246, 214), 0.97, 0.0, q, 0.7)
        petals(d, x, y, 12, r * 0.72, r * 0.3, (255, 226, 140), 1.0, 0.2, q, 0.7)
        dot(d, x, y, r * 0.32, (232, 166, 54))
    elif kind == "Agapanthus":
        for i in range(22):
            a, k = i * 2.4, r * 0.74 * math.sqrt((22 - i) / 22)
            petals(d, x + math.cos(a) * k, y + math.sin(a) * k * (0.9 if side else 1), 5, r * 0.32, r * 0.2, rng.choice([(108, 128, 226), (142, 160, 246), (90, 106, 206)]), 1.0, a, 1.0, 0.7)
    elif kind == "Crinum":
        petals(d, x, y, 6, r, r * 0.52, (255, 226, 234), 0.98, 0.3, q, 0.7)
        for i in range(6):
            a = 0.3 + i * math.tau / 6
            d.line([(x, y), (x + math.cos(a) * r * 0.78, y + math.sin(a) * r * 0.78 * q)], fill=(232, 98, 150, 255), width=int(max(2, r * 0.11)))
        dot(d, x, y, r * 0.16, (255, 220, 120))
    elif kind == "FireLily":
        petals(d, x, y, 6, r, r * 0.42, (228, 54, 44), 0.98, 0.3, q, 0.85)
        petals(d, x, y, 6, r * 0.6, r * 0.24, (255, 186, 70), 1.0, 0.3, q, 0.85)
        for i in range(6):
            a = 0.8 + i * math.tau / 6
            dot(d, x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5 * q, r * 0.07, (120, 44, 34))
    elif kind == "DesertRose":
        petals(d, x, y, 5, r, r * 0.84, (240, 84, 138), 0.97, 0.3, q, 0.55)
        petals(d, x, y, 5, r * 0.62, r * 0.5, (255, 206, 222), 1.0, 0.3, q, 0.6)
        dot(d, x, y, r * 0.17, (255, 224, 130))
    else:                                                  # Protea
        petals(d, x, y, 14, r, r * 0.36, (226, 104, 120), 0.95, 0.0, q, 0.8)
        petals(d, x, y, 14, r * 0.8, r * 0.3, (250, 160, 158), 1.0, 0.2, q, 0.8)
        dot(d, x, y, r * 0.44, (252, 232, 206))
        for i in range(30):
            k = r * 0.36 * math.sqrt(i / 30)
            dot(d, x + math.cos(i * 2.4) * k, y + math.sin(i * 2.4) * k, r * 0.045, (214, 150, 126))


def plant_side(kind, rng):
    im, d = new()
    G, g = (138, 168, 78), (170, 192, 92)

    def stalk(x, h, w=3.0, x0=0.5):
        d.line([(S * (x0 + (x - x0) * t ** 0.8), S * (1 - h * t)) for t in np.linspace(0, 1, 10)], fill=shade(G, 0.92), width=int(w * SS))

    def tuft(n, h, w, spread=1.6):
        items = sorted(((rng.uniform(0.65, 1.1) * h, rng.uniform(0.24, 0.76)) for _ in range(n)), reverse=True)
        for L, x in items:
            leaf(d, S * x, S, -math.pi / 2 + (x - 0.5) * 2 * spread + rng.uniform(-0.2, 0.2), S * L, S * w, rng.choice([G, g]), rng.uniform(0.86, 1.1), 0.7)
    if kind == "LionsEar":                                     # whorls of orange claws up tall stems
        for x, h in ((0.2, 0.66), (0.8, 0.72), (0.38, 0.86), (0.62, 0.95)):
            stalk(x, h)
            for k in range(3):
                y = S * (1 - h + 0.03 + 0.17 * k)
                xx = S * (0.5 + (x - 0.5) * ((h - 0.03 - 0.17 * k) / h) ** 0.8)
                for i in range(13):
                    a = -math.pi * (i + 0.5) / 13
                    leaf(d, xx, y, a, S * (0.085 + 0.012 * k), S * 0.028, rng.choice([(238, 118, 38), (250, 146, 54)]), rng.uniform(0.92, 1.08), 0.8, False)
                dot(d, xx, y, S * 0.03, (170, 120, 60))
        tuft(20, 0.42, 0.07, 1.4)
    elif kind in ("SunDaisy", "Everlasting"):
        heads = []
        for i in range(9):
            x = 0.12 + 0.76 * i / 8
            h = rng.uniform(0.5, 0.88)
            stalk(x, h, 2.3)
            heads.append((x, h))
        tuft(26, 0.4, 0.05, 1.7)
        for x, h in heads:
            bloom(d, kind, S * x, S * (1 - h), S * (0.095 if kind == "SunDaisy" else 0.085), rng)
    elif kind == "Agapanthus":
        tuft(16, 0.55, 0.06, 1.5)
        for x, h in ((0.2, 0.66), (0.8, 0.7), (0.5, 0.85)):
            stalk(x, h, 3.6)
            bloom(d, kind, S * x, S * (1 - h), S * 0.145, rng)
        tuft(8, 0.3, 0.06, 1.8)
    elif kind == "Crinum":
        tuft(16, 0.6, 0.09, 1.5)
        for x, h in ((0.24, 0.62), (0.76, 0.68), (0.5, 0.82)):
            stalk(x, h, 4)
            for a in (-2.6, -0.5, -2.0, -1.1, -1.57):
                bloom(d, kind, S * x + math.cos(a) * S * 0.085, S * (1 - h) + math.sin(a) * S * 0.075, S * 0.09, rng)
        tuft(8, 0.3, 0.09, 1.8)
    elif kind == "FireLily":
        tuft(18, 0.5, 0.055, 1.3)
        for x, h in ((0.17, 0.6), (0.83, 0.64), (0.36, 0.8), (0.66, 0.86), (0.5, 0.62)):
            stalk(x, h, 2.8)
            for a in (-0.35, -2.8, -2.2, -0.95, -1.57):
                leaf(d, S * x, S * (1 - h), a, S * 0.13, S * 0.045, rng.choice([(228, 54, 44), (244, 84, 54)]), rng.uniform(0.95, 1.08), 0.85, False)
                leaf(d, S * x, S * (1 - h), a, S * 0.075, S * 0.022, (255, 186, 70), 1.0, 0.85, False)
        tuft(8, 0.28, 0.06, 1.7)
    elif kind == "DesertRose":                                 # a fat little trunk with bare arms
        for x0, w0, x1, y1, w1 in ((0.5, 0.12, 0.5, 0.34, 0.07), (0.46, 0.055, 0.22, 0.62, 0.025), (0.54, 0.055, 0.78, 0.60, 0.025), (0.5, 0.055, 0.42, 0.76, 0.022), (0.52, 0.05, 0.62, 0.78, 0.022)):
            yb = 0.0 if w0 > 0.1 else 0.28
            for s, f in ((-1, 1.08), (1, 0.9)):
                d.polygon([(S * x0, S * (1 - yb)), (S * (x0 + s * w0), S * (1 - yb)), (S * (x1 + s * w1), S * (1 - y1)), (S * x1, S * (1 - y1))], fill=shade((190, 158, 124), f))
        tips = ((0.22, 0.64), (0.78, 0.62), (0.42, 0.78), (0.62, 0.80), (0.33, 0.56), (0.68, 0.55), (0.52, 0.62))
        for x, h in tips:
            for i in range(9):
                leaf(d, S * x, S * (1 - h), i * 0.7 + rng.uniform(-0.2, 0.2), S * 0.1, S * 0.05, rng.choice([G, g]), rng.uniform(0.9, 1.08), 0.6)
        for x, h in tips:
            for dx, dy in ((-0.045, 0.01), (0.05, 0.0), (0.0, 0.055)):
                bloom(d, kind, S * (x + dx), S * (1 - h - dy), S * 0.068, rng)
    else:                                                  # Protea
        for i in range(90):
            a, k = i * 2.4, math.sqrt(i / 90)
            x, y = S * (0.5 + 0.37 * k * math.cos(a)), S * (0.64 + 0.28 * k * math.sin(a))
            leaf(d, x, y, -math.pi / 2 + (x / S - 0.5) * 2.2 + rng.uniform(-0.4, 0.4), S * 0.16, S * 0.06, rng.choice([G, g]), 1.12 - 0.3 * y / S, 0.7)
        tuft(12, 0.34, 0.07, 1.8)
        for x, h, r in ((0.24, 0.55, 0.11), (0.76, 0.6, 0.11), (0.5, 0.76, 0.135)):
            X, Y = S * x, S * (1 - h)
            for row, (n, L, c) in enumerate(((9, 1.5, (218, 92, 112)), (8, 1.3, (240, 134, 140)), (6, 1.05, (252, 214, 196)))):
                for i in range(n):
                    leaf(d, X, Y + S * r * 0.6, -math.pi / 2 + (i - (n - 1) / 2) * (0.24 - 0.03 * row), S * r * L, S * r * 0.38, c, rng.uniform(0.95, 1.08), 0.75, False)
    return im


def flowers():
    rng = random.Random(31)
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for i, kind in enumerate(FLOWERS):
        sheet.paste(plant_side(kind, rng).resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, i // 4 * CELL))
        im, d = new()
        bloom(d, kind, S / 2, S / 2, S * 0.47, rng, side=False)
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, (i // 4 + 2) * CELL))
    TT.pad_transparent(sheet, 6).save(os.path.join(TT.TEX_DIR, "w1_savannah_flowers.png"))


# ---------------------------------------------------------------------------
# Barks: furrowed acacia, smooth folded baobab, yellow fever tree, flaking quiver tree
# ---------------------------------------------------------------------------

def barks():
    rng = random.Random(19)
    W, H, k = 256, 512, 2
    out = Image.new("RGB", (W * 4, H))
    for name, base, li, dk, long in (("acacia", (142, 108, 80), (182, 146, 108), (98, 70, 54), 1), ("baobab", (190, 160, 140), (220, 194, 170), (148, 118, 108), 0),
                                     ("fever", (178, 184, 92), (208, 212, 122), (138, 148, 74), 0), ("quiver", (214, 178, 124), (242, 212, 158), (168, 126, 86), 1)):
        im = Image.new("RGB", (W * k, H * k), base)
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)

        def blob(x, y, rx, ry, col):
            for ox in (-W * k, 0, W * k):
                for oy in (-H * k, 0, H * k):
                    d.ellipse((x + ox - rx, y + oy - ry, x + ox + rx, y + oy + ry), fill=col)
        for _ in range(230 if long else 150):
            blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(3, 9 if long else 16) * k, (rng.uniform(24, 74) if long else rng.uniform(18, 60)) * k,
                 (li if rng.random() < 0.5 else dk) + (rng.randint(40, 95) if long else rng.randint(28, 60),))
        if name == "quiver":
            for _ in range(46):                                # golden plates peeling off
                blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(8, 22) * k, rng.uniform(10, 26) * k, rng.choice([(248, 220, 166), (190, 146, 98)]) + (140,))
        im.paste(lay.filter(ImageFilter.GaussianBlur(1.3 * k)), (0, 0), lay.filter(ImageFilter.GaussianBlur(1.3 * k)))
        out.paste(im.resize((W, H), Image.LANCZOS), (BARKS[name] * W, 0))
    out.save(os.path.join(TT.TEX_DIR, "w1_savannah_bark.png"))


def make_all():
    foliage()
    flowers()
    barks()


if __name__ == "__main__":
    make_all()
