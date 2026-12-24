"""Painted textures for the World 1 jungle packs (PIL + numpy only, no Blender).

    python assets/blender/world1_jungle_textures.py    # writes w1_jungle_foliage.png, w1_jungle_flowers.png and w1_jungle_bark.png

Laid out like the meadow's sheets (world1_textures.py), so world1_trees.Plant can draw from either: 4 x 4 cells of leaves,
eight flowers (whole plants from the side, then single blooms from above) and four barks. The cells named "ivy", "fern",
"willow_d" and "puff_m" are what world1_props' helpers ask for: here they are creeper, jungle fern, lianas and glossy leaves.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import tree_textures as TT
import world1_textures as WT
from world1_textures import CELL, SIZE, SS, S, blades, cluster, dot, leaf, new, petals, shade

CELLS = {
    "puff_l": (0, 0), "puff_m": (0, 1), "puff_d": (0, 2), "flame": (0, 3),
    "palm": (1, 0), "fan": (1, 1), "banana": (1, 2), "monstera": (1, 3),
    "bigleaf": (2, 0), "fern": (2, 1), "willow_d": (2, 2), "bamboo": (2, 3),
    "croton": (3, 0), "grass": (3, 1), "ivy": (3, 2), "strap": (3, 3),
}
BARKS = {"palm": 0, "bamboo": 1, "kapok": 2, "root": 3}
FLOWERS = ["Hibiscus", "BirdOfParadise", "Heliconia", "Ginger", "PitcherPlant", "Orchid", "Torch", "GiantBloom"]


def rect(name, inset=0.012):
    r, c = CELLS[name]
    k = inset / 4
    return (c / 4 + k, 1 - (r + 1) / 4 + k, (c + 1) / 4 - k, 1 - r / 4 - k)


def flower_rect(kind, top=False, inset=0.012):
    i = FLOWERS.index(kind)
    r, c, k = i // 4 + (2 if top else 0), i % 4, inset / 4
    return (c / 4 + k, 1 - (r + 1) / 4 + k, (c + 1) / 4 - k, 1 - r / 4 - k)


# ---------------------------------------------------------------------------
# Leaves. Single big leaves grow from the bottom of their cell to the top.
# ---------------------------------------------------------------------------

def blade_leaf(col, width, rng, tears=0, veins=16, point=0.8, rib=(214, 230, 140)):
    """One big paddle leaf: two tones, side veins and, for a banana leaf, tears in from the edge."""
    im, d = new()
    c, n = S / 2, 40
    W = lambda t: S * width * math.sin(math.pi * min(1, max(0, 0.04 + 0.96 * t)) ** point) ** 0.62
    y = lambda t: S * (0.985 - 0.96 * t)
    for s, f in ((-1, 1.07), (1, 0.9)):
        d.polygon([(c, y(0))] + [(c + s * W(i / n), y(i / n)) for i in range(n + 1)] + [(c, y(1))], fill=shade(col, f, 0.1 if s < 0 else 0))
        for i in range(veins):
            t = 0.06 + 0.86 * i / veins
            x1 = c + s * W(t + 0.10) * 0.96
            d.line([(c, y(t)), (x1, y(t + 0.10))], fill=shade(col, f * (0.86 if i % 2 else 1.12)), width=int(1.7 * SS))
        for i in range(tears):
            t = 0.12 + 0.74 * (i + rng.uniform(0.1, 0.9)) / tears
            w, k = W(t + 0.08) * 1.05, rng.uniform(0.25, 0.6)
            d.polygon([(c + s * w * k, y(t + 0.045)), (c + s * w * 1.05, y(t + 0.07)), (c + s * w * 1.05, y(t + 0.115))], fill=(0, 0, 0, 0))
    d.line([(c, S), (c, y(0.95))], fill=rib + (255,), width=int(4.5 * SS))
    return im


def palm(rng, col):
    """A feather palm frond."""
    im, d = new()
    c, n = S / 2, 34
    for i in range(n):
        t = i / (n - 1)
        y = S * (0.96 - 0.86 * t)
        L = S * 0.50 * (math.sin(math.pi * (0.14 + 0.80 * t)) ** 0.6)
        for s in (-1, 1):
            a = -math.pi / 2 + s * (1.22 - 0.62 * t + rng.uniform(-0.05, 0.05))
            leaf(d, c, y, a, L, S * 0.042, col, 0.82 + 0.34 * t + rng.uniform(-0.07, 0.07), 0.5, False)
    d.line([(c, S), (c, S * 0.08)], fill=(170, 176, 92, 255), width=int(4 * SS))
    return im


def fan(rng, col):
    """A fan palm leaf: folded fingers spreading from the stalk."""
    im, d = new()
    c, y0, n = S / 2, S * 0.62, 25
    d.line([(c, S), (c, y0)], fill=(158, 176, 88, 255), width=5 * SS)
    order = sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2))
    for i in order:
        a = -math.pi / 2 + (i - (n - 1) / 2) / ((n - 1) / 2) * 2.25
        L = S * (0.57 - 0.11 * abs(math.sin(a + math.pi / 2)) - (0.13 if math.sin(a) > 0 else 0))
        leaf(d, c, y0, a, L, S * 0.085, col, 0.9 + 0.14 * (i % 2) + rng.uniform(-0.04, 0.04) - 0.1 * math.sin(a), 1.25, False)
    dot(d, c, y0, S * 0.03, (170, 186, 96))
    return im


def clipped(im, outline):
    """Cuts a drawing back to a list of polygons."""
    mask = Image.new("L", (S, S), 0)
    m = ImageDraw.Draw(mask)
    for poly in outline:
        m.polygon(poly, fill=255)
    im.putalpha(Image.fromarray(np.minimum(np.asarray(mask), np.asarray(im)[..., 3])))
    return im


def monstera(col):
    """A split heart-shaped leaf."""
    im, d = new()
    c, cy = S / 2, S * 0.60
    halves = []
    for s, f in ((-1, 1.08), (1, 0.92)):
        pts = [(c, cy + S * 0.10)]
        for i in range(51):
            t = i / 50
            a = -1.15 + t * (math.pi / 2 + 1.15)
            r = S * (0.33 + 0.13 * max(0, math.cos(a - 0.25)) ** 2 + 0.24 * max(0, math.sin(a)) ** 7)
            pts.append((c + s * math.cos(a) * r, cy - math.sin(a) * r))
        halves.append(pts)
        d.polygon(pts, fill=shade(col, f, 0.1))
        for i in range(6):
            a = -0.62 + i * 0.36
            y0 = cy - S * (0.07 * i - 0.05)
            d.line([(c, y0), (c + s * math.cos(a) * S * 0.6, y0 - math.sin(a) * S * 0.6)], fill=shade(col, 1.25, 0.3), width=int(2.2 * SS))
        for i in range(5):                                   # the splits, between the veins
            a = -0.44 + i * 0.36
            y0 = cy - S * (0.07 * i + 0.035 - 0.05)
            p = lambda r, o: (c + s * math.cos(a + o) * S * r, y0 - math.sin(a + o) * S * r)
            d.polygon([p(0.20, 0), p(0.6, -0.075), p(0.6, 0.075)], fill=(0, 0, 0, 0))
    im = clipped(im, halves)
    ImageDraw.Draw(im).line([(c, S), (c, cy - S * 0.52)], fill=(190, 216, 120, 255), width=int(4 * SS))
    return im


def heart(col):
    """An elephant-ear leaf, pale veins."""
    im, d = new()
    c, cy = S / 2, S * 0.70
    out = []
    for i in range(41):
        t = i / 40                                           # lobe under the stalk, shoulder, long tip
        a = -1.05 + t * (math.pi / 2 + 1.05)
        r = 0.30 + 0.15 * max(0, math.cos(a)) + 0.37 * max(0, math.sin(a)) ** 9
        out.append((math.cos(a) * r * 1.03, math.sin(a) * r))
    for s, f in ((-1, 1.08), (1, 0.92)):
        d.polygon([(c, cy + S * 0.05)] + [(c + s * x * S, cy - y * S) for x, y in out] + [(c, cy - S * 0.66)], fill=shade(col, f, 0.1))
        for i in range(7):
            y0 = cy - S * 0.07 * i + S * 0.02
            x1, dy = S * (0.40 - 0.045 * i), S * (0.02 + 0.03 * i)
            d.line([(c, y0), (c + s * x1 * 0.5, y0 - dy * 0.7), (c + s * x1, y0 - dy * 1.9)], fill=shade((176, 218, 124), 1.0), width=int(2.4 * SS), joint="curve")
    im = clipped(im, [[(c, cy + S * 0.05)] + [(c + k * x * S, cy - y * S) for x, y in out] + [(c, cy - S * 0.66)] for k in (-1, 1)])
    ImageDraw.Draw(im).line([(c, S), (c, cy - S * 0.6)], fill=(200, 226, 140, 255), width=int(4.5 * SS))
    return im


def lianas(rng, col):
    """Hanging creepers: woody strings with pairs of heart-shaped leaves."""
    im, d = new()
    for i in range(6):
        x0 = S * (0.11 + 0.78 * i / 5) + rng.uniform(-0.02, 0.02) * S
        end, ph, am = S * rng.uniform(0.72, 0.97), rng.uniform(0, 6), S * rng.uniform(0.008, 0.02)
        fx = lambda y: x0 + math.sin(y / S * 7 + ph) * am
        d.line([(fx(y), y) for y in np.linspace(0, end, 20)], fill=(112, 100, 62, 255), width=int(2.6 * SS))
        y, side = S * 0.02, 1
        while y < end:
            l = S * rng.uniform(0.085, 0.12) * (1.1 - 0.4 * y / S)
            leaf(d, fx(y), y, math.pi / 2 + side * rng.uniform(0.6, 1.1), l, l * 0.72, col, 1.12 - 0.26 * y / S + rng.uniform(-0.09, 0.09), 0.62)
            side = -side
            y += S * rng.uniform(0.035, 0.05)
    return im


def bamboo_spray(rng, cols):
    """A drooping spray of long thin leaves."""
    im, d = new()
    c = S / 2
    tw = [(c, c, rng.uniform(0, 6.28)) for _ in range(3)]
    for i in range(130):
        a = i * 2.39996
        r = S * 0.30 * math.sqrt(i / 130)
        x, y = c + math.cos(a) * r, c + math.sin(a) * r - S * 0.05
        ang = math.atan2(math.sin(a) + 0.7, math.cos(a)) + rng.uniform(-0.4, 0.4)
        tw.append((x, y, ang))
    tw.sort(key=lambda p: -p[1] + rng.uniform(-0.1, 0.1) * S)
    for x, y, ang in tw:
        l = S * rng.uniform(0.17, 0.24)
        leaf(d, x, y, ang, min(l, (S * 0.97 - y) / max(0.2, math.sin(ang)) if math.sin(ang) > 0 else l), S * 0.036, rng.choice(cols), 1.14 - 0.34 * y / S + rng.uniform(-0.08, 0.08), 0.6, False)
    return im


def croton(rng):
    """Leathery leaves in green, gold and red."""
    im, d = new()
    c = S / 2
    d.ellipse((c - S * 0.32, c - S * 0.32, c + S * 0.32, c + S * 0.32), fill=(64, 92, 54, 255))
    pts = [(c + math.cos(i * 2.4) * S * 0.30 * math.sqrt(i / 54), c + math.sin(i * 2.4) * S * 0.30 * math.sqrt(i / 54), i * 2.4) for i in range(54)]
    pts.sort(key=lambda p: -p[1])
    for x, y, a in pts:
        t = y / S
        col = rng.choice([(214, 66, 58), (226, 104, 54), (98, 158, 70)] if t < 0.45 else [(214, 66, 58), (228, 176, 66), (98, 158, 70)] if t < 0.62 else [(98, 158, 70), (72, 130, 62)])
        l = S * rng.uniform(0.17, 0.22)
        ang = a + rng.uniform(-0.5, 0.5)
        leaf(d, x - math.cos(ang) * l * 0.35, y - math.sin(ang) * l * 0.35, ang, l, l * 0.4, col, 1.12 - 0.26 * t + rng.uniform(-0.06, 0.06), 0.7)
        d.line([(x - math.cos(ang) * l * 0.3, y - math.sin(ang) * l * 0.3), (x + math.cos(ang) * l * 0.45, y + math.sin(ang) * l * 0.45)], fill=shade((250, 214, 110), 1.0), width=int(1.5 * SS))
    return im


def strap(col, heart_col):
    """One bromeliad leaf: green, flushed with colour at its base."""
    im, d = new()
    c, n = S / 2, 60
    W = lambda t: S * 0.30 * (1 - t ** 2.2) ** 0.7 * (0.75 + 0.25 * math.sin(math.pi * t))
    for i in range(n):
        t0, t1 = i / n, (i + 1.3) / n
        k = max(0, min(1, (0.52 - t0) / 0.3))
        cc = tuple(col[j] + (heart_col[j] - col[j]) * k for j in range(3))
        for s, f in ((-1, 1.08), (1, 0.92)):
            d.polygon([(c, S * (1 - 0.97 * t0)), (c + s * W(t0), S * (1 - 0.97 * t0)), (c + s * W(min(1, t1)), S * (1 - 0.97 * min(1, t1))), (c, S * (1 - 0.97 * min(1, t1)))], fill=shade(cc, f + 0.1 * t0, 0.1))
    d.line([(c, S), (c, S * 0.08)], fill=shade(heart_col, 1.12), width=2 * SS)
    return im


def foliage():
    rng = random.Random(41)
    G = [(116, 182, 76), (144, 200, 88), (94, 160, 68)]
    art = {
        "puff_l": cluster(rng, (136, 206, 80), (88, 160, 64), n=130, L=(0.10, 0.14), w=(0.55, 0.7), tip=0.8),
        "puff_m": cluster(rng, (98, 180, 74), (66, 134, 60), n=130, L=(0.10, 0.14), w=(0.55, 0.7), tip=0.8),
        "puff_d": cluster(rng, (66, 144, 70), (46, 106, 58), n=130, L=(0.10, 0.14), w=(0.55, 0.7), tip=0.8),
        "flame": cluster(rng, (226, 96, 62), (104, 150, 62), n=170, L=(0.07, 0.10), w=(0.8, 1.0)),
        "palm": palm(rng, (120, 192, 78)),
        "fan": fan(rng, (108, 180, 78)),
        "banana": blade_leaf((116, 200, 78), 0.30, rng, tears=7, veins=24),
        "monstera": monstera((82, 160, 74)),
        "bigleaf": heart((100, 174, 80)),
        "fern": WT.frond(rng, (100, 180, 70)),
        "willow_d": lianas(rng, (88, 172, 70)),
        "bamboo": bamboo_spray(rng, [(150, 208, 84), (118, 186, 74), (176, 220, 100)]),
        "croton": croton(rng),
        "grass": blades(rng, G, 40, width=0.024),
        "ivy": cluster(rng, (84, 156, 68), (52, 108, 54), n=80, L=(0.14, 0.19), w=(0.85, 1.0), tip=0.6),
        "strap": strap((104, 186, 84), (232, 66, 82)),
    }
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for name, im in art.items():
        r, c = CELLS[name]
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (c * CELL, r * CELL))
    TT.pad_transparent(sheet, 6).save(os.path.join(TT.TEX_DIR, "w1_jungle_foliage.png"))


# ---------------------------------------------------------------------------
# Flowers
# ---------------------------------------------------------------------------

def bird(d, x, y, r, s, rng):
    """A bird-of-paradise head pointing to side s."""
    leaf(d, x, y, 0.12 if s > 0 else math.pi - 0.12, r * 1.5, r * 0.36, (96, 140, 92), 0.95, 0.7)
    d.line([(x, y), (x + s * r * 1.2, y + r * 0.1)], fill=(214, 84, 96, 255), width=int(1.6 * SS))
    for a, L in ((-0.5, 1.15), (-0.95, 1.3), (-1.4, 1.2), (-1.85, 0.85)):
        leaf(d, x + s * r * 0.2, y, a if s > 0 else math.pi - a, r * L, r * 0.32, (252, 156, 40), rng.uniform(0.95, 1.08), 0.75)
    leaf(d, x + s * r * 0.25, y - r * 0.05, -0.28 if s > 0 else math.pi + 0.28, r * 1.25, r * 0.2, (74, 98, 214), 1.0, 0.7)


def bloom(d, kind, x, y, r, rng, side=True):
    q = 0.78 if side else 1.0
    if kind == "Hibiscus":
        petals(d, x, y, 5, r, r * 0.98, (240, 76, 104), 0.96, 0.3, q, 0.5)
        petals(d, x, y, 5, r * 0.5, r * 0.36, (178, 34, 74), 1.0, 0.3, q, 0.7)
        d.line([(x, y), (x + r * 0.34, y - r * 0.6)], fill=(255, 226, 130, 255), width=int(max(2, r * 0.09)))
        for i in range(6):
            dot(d, x + r * (0.2 + 0.03 * i), y - r * (0.34 + 0.055 * i), r * 0.055, (255, 206, 72))
    elif kind == "Orchid":
        petals(d, x, y, 3, r, r * 0.5, (236, 196, 250), 0.96, -1.57, q, 0.7)
        petals(d, x, y, 2, r * 0.96, r * 0.9, (206, 128, 236), 1.0, 0.0, q, 0.55)
        petals(d, x, y + r * 0.12, 1, r * 0.62, r * 0.55, (222, 62, 146), 1.0, 1.57, 1.0, 0.6)
        dot(d, x, y + r * 0.04, r * 0.14, (255, 224, 104))
    elif kind == "Torch":
        for n, L, c in ((10, 1.0, (222, 48, 62)), (9, 0.74, (240, 78, 76)), (7, 0.5, (250, 118, 100))):
            petals(d, x, y, n, r * L, r * 0.42, c, 1.0, n * 0.2, q, 0.7)
        dot(d, x, y, r * 0.2, (255, 188, 120))
    elif kind == "GiantBloom":
        petals(d, x, y, 5, r, r * 0.98, (206, 70, 58), 0.95, 0.2, 1.0, 0.45)
        for i in range(60):
            a, k = rng.uniform(0, 6.28), r * rng.uniform(0.46, 0.8)
            dot(d, x + math.cos(a) * k, y + math.sin(a) * k, r * rng.uniform(0.025, 0.05), (250, 206, 168))
        dot(d, x, y, r * 0.42, (232, 128, 92))
        dot(d, x, y, r * 0.30, (108, 30, 42), 0.95)
        for i in range(9):
            dot(d, x + math.cos(i * 0.7) * r * 0.16, y + math.sin(i * 0.7) * r * 0.16, r * 0.035, (244, 180, 96))
    elif kind == "Heliconia":
        for i in range(6):
            leaf(d, x, y, i * 1.047, r, r * 0.4, (232, 62, 52), 1.0 + 0.06 * (i % 2), 0.8)
            leaf(d, x, y, i * 1.047 + 0.5, r * 0.6, r * 0.24, (255, 204, 70), 1.0, 0.8, False)
    elif kind == "Ginger":
        petals(d, x, y, 9, r, r * 0.4, (250, 246, 236), 0.98, 0.2, q, 0.7)
        petals(d, x, y, 6, r * 0.62, r * 0.32, (255, 214, 140), 1.0, 0.5, q, 0.7)
        dot(d, x, y, r * 0.16, (244, 144, 74))
    elif kind == "BirdOfParadise":
        for i in range(7):
            leaf(d, x, y, i * 0.9 + 0.2, r, r * 0.26, (252, 156, 40) if i % 3 else (74, 98, 214), 1.0, 0.75)
    else:                                                  # PitcherPlant, looking down into the cup
        dot(d, x, y, r * 0.9, (128, 186, 84))
        dot(d, x, y, r * 0.86, (206, 66, 82))
        dot(d, x, y, r * 0.58, (78, 36, 48), 0.95)


def plant_side(kind, rng):
    im, d = new()
    G, g = (88, 162, 68), (118, 188, 78)

    def stalk(x, h, w=3.0, x0=None):
        x0 = x if x0 is None else x0
        d.line([(S * (x0 + (x - x0) * t ** 0.7), S * (1 - h * t)) for t in np.linspace(0, 1, 10)], fill=shade(G, 0.92), width=int(w * SS))

    def tuft(n, h, w, spread=1.6, cols=(G, g)):
        items = []
        for _ in range(n):
            x = rng.uniform(0.28, 0.72)
            items.append((rng.uniform(0.65, 1.1) * h, x))
        for L, x in sorted(items, reverse=True):
            leaf(d, S * x, S, -math.pi / 2 + (x - 0.5) * 2 * spread + rng.uniform(-0.2, 0.2), S * L, S * w, rng.choice(cols), rng.uniform(0.84, 1.1), 0.7)
    if kind == "Hibiscus":
        for i in range(120):
            a, k = i * 2.4, math.sqrt(i / 120)
            x, y = S * (0.5 + 0.36 * k * math.cos(a)), S * (0.56 + 0.34 * k * math.sin(a))
            leaf(d, x, y, a + rng.uniform(-0.6, 0.6), S * 0.13, S * 0.085, rng.choice([G, g]), 1.12 - 0.35 * y / S + rng.uniform(-0.06, 0.06), 0.7)
        tuft(12, 0.34, 0.1, 1.8)
        for x, y in ((0.28, 0.42), (0.66, 0.30), (0.5, 0.58), (0.77, 0.6), (0.24, 0.7), (0.45, 0.24)):
            bloom(d, kind, S * x, S * y, S * 0.115, rng)
    elif kind == "BirdOfParadise":
        tuft(9, 0.74, 0.15, 1.1)
        for x, h, s in ((0.3, 0.66, -1), (0.66, 0.74, 1), (0.48, 0.83, 1)):
            stalk(x, h, 3.6, 0.5)
            bird(d, S * x, S * (1 - h), S * 0.15, s, rng)
        tuft(5, 0.36, 0.13, 1.6)
    elif kind == "Heliconia":
        tuft(8, 0.86, 0.17, 0.95)
        for x, h in ((0.33, 0.70), (0.67, 0.78), (0.5, 0.95)):
            stalk(x, h, 3.6, 0.5)
            for i in range(7):                             # lobster claws, left and right
                t, s = i / 7, 1 if i % 2 else -1
                y = S * (1 - h + 0.02 + 0.40 * t)
                leaf(d, S * x, y, -0.55 if s > 0 else math.pi + 0.55, S * (0.07 + 0.08 * t), S * 0.06, (232, 62, 52), rng.uniform(0.95, 1.06), 0.8, False)
                leaf(d, S * x + s * S * 0.05, y - S * 0.032, -0.55 if s > 0 else math.pi + 0.55, S * (0.03 + 0.06 * t), S * 0.024, (255, 208, 72), 1.0, 0.8, False)
        tuft(5, 0.4, 0.14, 1.5)
    elif kind == "Ginger":
        tuft(20, 0.62, 0.085, 1.4)
        for x, h in ((0.24, 0.62), (0.76, 0.66), (0.42, 0.84), (0.62, 0.78)):
            stalk(x, h, 3.2, 0.5)
            for i in range(5):
                bloom(d, kind, S * (x + rng.uniform(-0.035, 0.035)), S * (1 - h + 0.035 * i), S * 0.07, rng)
        tuft(8, 0.34, 0.08, 1.7)
    elif kind == "PitcherPlant":
        tuft(12, 0.44, 0.1, 1.7)
        for x, h, r in ((0.22, 0.52, 0.07), (0.78, 0.56, 0.07), (0.36, 0.74, 0.08), (0.65, 0.84, 0.085), (0.5, 0.56, 0.075)):
            X, y0, y1, R = S * x, S * (1 - h), S * 0.97, S * r
            n = 14                                           # a tall cup, wide at its lip, with a lid
            prof = [(R * (0.92 + 0.12 * math.sin(math.pi * i / n) - 0.72 * (i / n) ** 1.8), y0 + (y1 - y0) * i / n) for i in range(n + 1)]
            d.polygon([(X - w, y) for w, y in prof] + [(X + w, y) for w, y in reversed(prof)], fill=shade((130, 188, 84), 0.9))
            d.polygon([(X - w, y) for w, y in prof] + [(X, y) for w, y in reversed(prof)], fill=shade((156, 208, 96), 1.05))
            for i in range(9):
                yy = y0 + (y1 - y0) * (0.05 + 0.055 * i)
                d.line([(X - R * 0.8 + R * 0.17 * i, yy), (X - R * 0.8 + R * 0.17 * i, yy + S * 0.10)], fill=(200, 72, 84, 255), width=int(1.8 * SS))
            d.ellipse((X - R * 1.15, y0 - R * 0.42, X + R * 1.15, y0 + R * 0.42), fill=(214, 72, 86, 255))
            d.ellipse((X - R * 0.85, y0 - R * 0.25, X + R * 0.85, y0 + R * 0.25), fill=(84, 38, 50, 255))
            leaf(d, X + R * 0.8, y0 - R * 0.1, -2.35, R * 2.1, R * 1.4, (168, 206, 96), 1.05, 0.6)
        tuft(6, 0.22, 0.09, 1.9)
    elif kind == "Orchid":
        tuft(12, 0.36, 0.1, 1.8)
        for x0, x, h in ((0.42, 0.13, 0.66), (0.58, 0.87, 0.72), (0.5, 0.36, 0.9), (0.52, 0.66, 0.84)):
            P = lambda t: (S * (x0 + (x - x0) * t ** 1.7), S * (1 - h * math.sin(t * 1.75) / math.sin(1.571)))
            d.line([P(t) for t in np.linspace(0, 1, 16)], fill=shade(G, 0.9), width=int(2.4 * SS))
            for t in (0.52, 0.66, 0.79, 0.9, 1.0):
                bloom(d, kind, *P(t), S * (0.078 - 0.022 * (t - 0.5)), rng)
        tuft(6, 0.24, 0.1, 1.9)
    elif kind == "Torch":
        tuft(14, 0.78, 0.1, 1.15)
        for x, h in ((0.26, 0.6), (0.74, 0.66), (0.5, 0.85)):
            stalk(x, h, 4, 0.5)
            X, Y = S * x, S * (1 - h)
            for row, (n, L, c) in enumerate(((7, 0.13, (206, 42, 58)), (7, 0.12, (230, 62, 68)), (5, 0.11, (246, 98, 88)))):
                for i in range(n):
                    a = -math.pi / 2 + (i - (n - 1) / 2) * (0.42 - 0.09 * row)
                    leaf(d, X, Y + S * (0.055 - 0.035 * row), a, S * L, S * 0.055, c, rng.uniform(0.95, 1.08), 0.75, False)
        tuft(6, 0.3, 0.1, 1.7)
    else:                                                  # GiantBloom: a fat bud between leaves (the bloom lies on top)
        tuft(16, 0.6, 0.17, 1.9)
        for x, h, r in ((0.3, 0.42, 0.1), (0.7, 0.46, 0.11)):
            for i in range(5):
                leaf(d, S * x, S * 0.98, -math.pi / 2 + (i - 2) * 0.2, S * h, S * r, (196, 64, 58), 0.9 + 0.06 * i, 0.7)
    return im


def flowers():
    rng = random.Random(23)
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for i, kind in enumerate(FLOWERS):
        sheet.paste(plant_side(kind, rng).resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, i // 4 * CELL))
        im, d = new()
        bloom(d, kind, S / 2, S / 2, S * 0.47, rng, side=False)
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, (i // 4 + 2) * CELL))
    TT.pad_transparent(sheet, 6).save(os.path.join(TT.TEX_DIR, "w1_jungle_flowers.png"))


# ---------------------------------------------------------------------------
# Barks: ringed palm, jointed bamboo, smooth grey kapok and mossy roots
# ---------------------------------------------------------------------------

def barks():
    rng = random.Random(9)
    W, H, k = 256, 512, 2
    out = Image.new("RGB", (W * 4, H))
    for name, base, li, dk in (("palm", (166, 134, 98), (206, 174, 132), (112, 84, 62)), ("bamboo", (140, 178, 74), (182, 208, 100), (92, 134, 58)),
                               ("kapok", (150, 146, 128), (190, 186, 164), (104, 100, 90)), ("root", (112, 84, 62), (156, 122, 88), (70, 50, 40))):
        im = Image.new("RGB", (W * k, H * k), base)
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)

        def blob(x, y, rx, ry, col):
            for ox in (-W * k, 0, W * k):
                for oy in (-H * k, 0, H * k):
                    d.ellipse((x + ox - rx, y + oy - ry, x + ox + rx, y + oy + ry), fill=col)
        long = name in ("bamboo", "root")
        for _ in range(200):
            blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(3, 9 if long else 22) * k, (rng.uniform(26, 80) if long else rng.uniform(4, 14)) * k,
                 (li if rng.random() < 0.5 else dk) + (rng.randint(35, 85),))
        if name in ("kapok", "root"):
            for _ in range(26 if name == "kapok" else 60):
                blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(8, 26) * k, rng.uniform(10, 34) * k, rng.choice([(98, 160, 66), (124, 182, 76), (78, 138, 62)]) + (125,))
        if name == "palm":
            for i in range(12):                              # leaf scars, evenly spaced so the bark still tiles
                y = (i + 0.5) * H * k / 12
                pts = [(x, y + 5 * k * math.sin(x / (W * k) * math.tau * 2 + i)) for x in range(0, W * k + 9, 8)]
                d.line(pts, fill=dk + (230,), width=5 * k)
                d.line([(x, yy + 5 * k) for x, yy in pts], fill=li + (220,), width=4 * k)
        im.paste(lay.filter(ImageFilter.GaussianBlur(1.3 * k)), (0, 0), lay.filter(ImageFilter.GaussianBlur(1.3 * k)))
        if name == "bamboo":
            d = ImageDraw.Draw(im)
            for i in range(3):
                y = (i + 0.5) * H * k / 3
                d.rectangle((0, y - 6 * k, W * k, y + 7 * k), fill=(196, 214, 124))
                d.rectangle((0, y - 1.5 * k, W * k, y + 2 * k), fill=(96, 116, 58))
                d.rectangle((0, y + 7 * k, W * k, y + 12 * k), fill=(108, 146, 62))
        out.paste(im.resize((W, H), Image.LANCZOS), (BARKS[name] * W, 0))
    out.save(os.path.join(TT.TEX_DIR, "w1_jungle_bark.png"))


def make_all():
    foliage()
    flowers()
    barks()


if __name__ == "__main__":
    make_all()
