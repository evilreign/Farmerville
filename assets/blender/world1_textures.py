"""Painted textures shared by the World 1 scenery packs (PIL + numpy only, no Blender).

    python assets/blender/world1_textures.py      # writes assets/textures/w1_foliage.png, w1_flowers.png and w1_bark.png

w1_foliage.png (1024 x 1024, 4 x 4 cells, see-through) holds every leaf in World 1:
the trees, bushes, ferns, reeds, ivy and hanging moss of all six packs.
w1_flowers.png has the eight flowers: whole plants from the side, then single blooms from above.
w1_bark.png (1024 x 512) has four barks side by side; each one tiles up and down.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import tree_textures as TT

SIZE, GRID = 1024, 4
CELL = SIZE // GRID
SS = 3
CELLS = {
    "puff_l": (0, 0), "puff_m": (0, 1), "puff_d": (0, 2), "apple": (0, 3),
    "sage_l": (1, 0), "sage_d": (1, 1), "willow_l": (1, 2), "willow_d": (1, 3),
    "pine_l": (2, 0), "pine_d": (2, 1), "fern": (2, 2), "ivy": (2, 3),
    "reeds": (3, 0), "grass": (3, 1), "clover": (3, 2), "needles": (3, 3),
}
BARKS = {"brown": 0, "silver": 1, "red": 2, "mossy": 3}
S = CELL * SS


def rect(name, inset=0.012):
    """(u0, v0, u1, v1) of a cell, v = 0 at the bottom of the image."""
    r, c = CELLS[name]
    k = inset / GRID
    return (c / GRID + k, 1 - (r + 1) / GRID + k, (c + 1) / GRID - k, 1 - r / GRID - k)


def shade(c, f, warm=0.0):
    return tuple(int(max(0, min(255, v))) for v in (c[0] * f + 26 * warm, c[1] * f + 14 * warm, c[2] * f - 14 * warm)) + (255,)


def leaf(d, x, y, ang, L, W, col, f, tip=0.85, rib=True):
    """A rounded leaf: base at (x, y), pointing along ang, one half lit."""
    n = 8
    up = [(L * i / n, W * 0.5 * math.sin(math.pi * (i / n) ** tip) ** 0.7) for i in range(n + 1)]
    lo = [(a, -b) for a, b in up]
    c, s = math.cos(ang), math.sin(ang)
    xf = lambda pts: [(x + a * c - b * s, y + a * s + b * c) for a, b in pts]
    d.polygon(xf(up + lo[::-1]), fill=shade(col, f * 0.92))
    d.polygon(xf((lo if c > 0 else up) + [(L, 0), (0, 0)]), fill=shade(col, f * 1.06, 0.25))
    if rib:
        d.line(xf([(L * 0.08, 0), (L * 0.8, 0)]), fill=shade(col, f * 0.8), width=max(1, SS))


def new():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def cluster(rng, col, deep, n=230, L=(0.075, 0.11), w=(0.72, 0.92), R=0.40, apples=0, tri=False, tip=0.75):
    """A soft round clump of small leaves, opaque in the middle, lighter towards the top."""
    im, d = new()
    c = S / 2
    d.ellipse((c - S * R * 0.86, c - S * R * 0.86, c + S * R * 0.86, c + S * R * 0.86), fill=shade(deep, 0.86))
    pts = []
    for i in range(n):
        r = R * math.sqrt((i + 0.5) / n) * S
        a = i * 2.39996 + rng.uniform(-0.3, 0.3)
        pts.append((c + math.cos(a) * r, c + math.sin(a) * r, r / (R * S), a))
    pts.sort(key=lambda p: -p[1] + rng.uniform(-0.09, 0.09) * S)
    for x, y, rr, a in pts:
        f = 1.13 - 0.34 * (y / S) + rng.uniform(-0.07, 0.07)
        l = rng.uniform(*L) * S
        ang = a + rng.uniform(-0.7, 0.7) if rr > 0.45 else rng.uniform(0, 6.28)
        hue = rng.uniform(-1, 1)
        cc = (col[0] + 9 * hue, col[1] + 4 * hue, col[2] - 5 * hue)
        if tri:                                            # clover: three round leaflets
            for k in range(3):
                leaf(d, x, y, ang + k * 2.094, l * 0.8, l * 0.85, cc, f * (1.0 + 0.04 * k), 0.95, False)
        else:
            leaf(d, x - math.cos(ang) * l * 0.4, y - math.sin(ang) * l * 0.4, ang, l, l * rng.uniform(*w), cc, f, tip)
    for _ in range(apples):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.05, 0.33) * S
        x, y, q = c + math.cos(a) * r, c + math.sin(a) * r, S * 0.042
        d.ellipse((x - q, y - q, x + q, y + q), fill=(196, 44, 40, 255))
        d.ellipse((x - q * 0.9, y - q, x + q * 0.6, y + q * 0.55), fill=(226, 72, 54, 255))
        d.ellipse((x - q * 0.55, y - q * 0.65, x - q * 0.1, y - q * 0.2), fill=(255, 168, 136, 255))
    return im


def strands(rng, col):
    """Hanging willow twigs: top of the cell is where they grow from."""
    im, d = new()
    for i in range(9):
        x0 = S * (0.09 + 0.82 * i / 8) + rng.uniform(-0.02, 0.02) * S
        end = S * rng.uniform(0.80, 0.985)
        ph, am = rng.uniform(0, 6), rng.uniform(0.004, 0.016) * S
        fx = lambda y: x0 + math.sin(y / S * 5 + ph) * am
        d.line([(fx(y), y) for y in np.linspace(0, end - S * 0.03, 14)], fill=shade(col, 0.72), width=2 * SS)
        y, side = S * rng.uniform(0.0, 0.02), 1
        while y < end - 0.05 * S:
            l = S * rng.uniform(0.085, 0.115) * (1 - 0.35 * y / S)
            f = 1.1 - 0.26 * (y / S) + rng.uniform(-0.07, 0.07)
            leaf(d, fx(y), y, math.pi / 2 + side * rng.uniform(0.3, 0.55), l, l * 0.3, col, f, 0.8, False)
            side = -side
            y += S * 0.021
    return im


def bough(rng, col):
    """A pine bough: grows from the top of the cell down to a soft tip."""
    im, d = new()
    c = S / 2
    for y in np.linspace(S * 0.9, S * 0.0, 46):
        t = y / S
        w = (0.47 * (1 - t) ** 0.55 * min(1, 0.62 + t * 2)) * S
        for s in (-1, 1):
            for k in range(5):
                a = math.pi / 2 + s * rng.uniform(0.55, 1.0)
                l = w * rng.uniform(0.75, 1.05) / math.sin(abs(a - math.pi / 2)) * (0.45 + 0.14 * k)
                l = min(l, S * 0.55)
                f = 1.12 - 0.05 * k + rng.uniform(-0.09, 0.07) - 0.12 * (1 - t)
                x1, y1 = c + math.cos(a) * l, min(y + math.sin(a) * l * 0.62, S * 0.985)
                d.line([(c, y), (x1, y1)], fill=shade(col, f, 0.15 if k > 2 else 0), width=int(SS * 2.4))
    d.line([(c, 0), (c, S * 0.88)], fill=shade((122, 88, 62), 1.0), width=int(3.2 * SS))
    return im


def frond(rng, col):
    """A fern frond, stalk at the bottom of the cell."""
    im, d = new()
    c = S / 2
    n = 26
    for i in range(n):
        t = i / (n - 1)
        y = S * (0.95 - 0.88 * t)
        w = S * 0.46 * math.sin(math.pi * (0.16 + 0.82 * t) ** 0.8) ** 0.9
        for s in (-1, 1):
            leaf(d, c, y, -math.pi / 2 + s * (1.25 - 0.45 * t), max(w, S * 0.04), S * 0.05, col, 0.86 + 0.3 * t + rng.uniform(-0.05, 0.05), 0.6)
    d.line([(c, S), (c, S * 0.07)], fill=shade(col, 0.72), width=int(3 * SS))
    return im


def blades(rng, cols, n, cattails=0, width=0.022):
    im, d = new()
    for i in range(n):
        x0 = S * rng.uniform(0.2, 0.8)
        lean = (x0 / S - 0.5) * rng.uniform(0.5, 1.0) * S + rng.uniform(-0.06, 0.06) * S
        h = S * rng.uniform(0.55, 0.97)
        w = S * width * rng.uniform(0.8, 1.3)
        L, R = [], []
        for t in np.linspace(0, 1, 9):
            x = x0 + lean * t * t
            x = min(max(x, S * 0.02), S * 0.98)
            ww = w * (1 - t) ** 0.6
            L.append((x - ww, S - h * t))
            R.append((x + ww, S - h * t))
        col = rng.choice(cols)
        f = rng.uniform(0.85, 1.1)
        d.polygon(L + R[::-1], fill=shade(col, f))
        mid = [((a[0] + b[0]) / 2, a[1]) for a, b in zip(L, R)]
        d.polygon(L + mid[::-1], fill=shade(col, f * 1.1, 0.2))
    for i in range(cattails):
        x = S * (0.24 + 0.52 * i / max(1, cattails - 1)) + rng.uniform(-0.03, 0.03) * S
        h = S * rng.uniform(0.74, 0.93)
        d.line([(x, S), (x, S - h - S * 0.05)], fill=(126, 158, 74, 255), width=3 * SS)
        d.rounded_rectangle((x - S * 0.02, S - h, x + S * 0.02, S - h + S * 0.2), S * 0.02, fill=(122, 78, 46, 255))
        d.rounded_rectangle((x - S * 0.02, S - h, x + S * 0.002, S - h + S * 0.2), S * 0.012, fill=(158, 106, 66, 255))
    return im


def needles(rng, col, deep):
    """A round tuft of pine needles."""
    im, d = new()
    c = S / 2
    d.ellipse((c - S * 0.33, c - S * 0.33, c + S * 0.33, c + S * 0.33), fill=shade(deep, 0.85))
    seeds = [(c + math.cos(i * 2.4) * S * 0.30 * math.sqrt(i / 48), c + math.sin(i * 2.4) * S * 0.30 * math.sqrt(i / 48)) for i in range(48)]
    seeds.sort(key=lambda p: -p[1])
    for x, y in seeds:
        for k in range(22):
            a = rng.uniform(0, 6.28)
            l = S * rng.uniform(0.09, 0.15)
            f = 1.16 - 0.36 * y / S + rng.uniform(-0.1, 0.1)
            d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l - l * 0.25)], fill=shade(col, f, 0.2), width=2 * SS)
    return im


def foliage():
    rng = random.Random(4)
    art = {
        "puff_l": cluster(rng, (164, 220, 84), (112, 180, 66)),
        "puff_m": cluster(rng, (120, 196, 76), (82, 152, 60)),
        "puff_d": cluster(rng, (80, 158, 70), (56, 118, 58)),
        "apple": cluster(rng, (134, 202, 78), (84, 152, 60), apples=7),
        "sage_l": cluster(rng, (136, 196, 104), (92, 152, 84), n=300, L=(0.06, 0.09), w=(0.6, 0.8)),
        "sage_d": cluster(rng, (82, 148, 88), (54, 108, 72), n=300, L=(0.06, 0.09), w=(0.6, 0.8)),
        "willow_l": strands(rng, (172, 214, 92)),
        "willow_d": strands(rng, (118, 180, 80)),
        "pine_l": bough(rng, (104, 176, 100)),
        "pine_d": bough(rng, (62, 128, 86)),
        "fern": frond(rng, (116, 190, 70)),
        "ivy": cluster(rng, (84, 154, 66), (52, 106, 52), n=110, L=(0.12, 0.16), w=(0.9, 1.1), tip=0.6),
        "reeds": blades(rng, [(126, 176, 78), (152, 194, 92), (104, 156, 70)], 34, cattails=4, width=0.014),
        "grass": blades(rng, [(150, 204, 84), (190, 208, 110), (122, 184, 74)], 60, width=0.012),
        "clover": cluster(rng, (116, 192, 82), (78, 146, 60), n=70, L=(0.11, 0.14), tri=True, R=0.38),
        "needles": needles(rng, (122, 182, 96), (62, 122, 74)),
    }
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for name, im in art.items():
        r, c = CELLS[name]
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (c * CELL, r * CELL))
    sheet = TT.pad_transparent(sheet, 6)
    sheet.save(os.path.join(TT.TEX_DIR, "w1_foliage.png"))


def barks():
    rng = random.Random(8)
    W, H, k = 256, 512, 2
    out = Image.new("RGB", (W * 4, H))
    for name, base, li, dk in (("brown", (128, 94, 70), (170, 132, 100), (86, 60, 46)),
                               ("silver", (178, 172, 164), (214, 210, 202), (120, 114, 112)),
                               ("red", (174, 108, 72), (216, 152, 106), (118, 70, 50)),
                               ("mossy", (106, 88, 72), (146, 124, 100), (70, 56, 48))):
        im = Image.new("RGB", (W * k, H * k), base)
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)

        def blob(x, y, rx, ry, col):
            for ox in (-W * k, 0, W * k):
                for oy in (-H * k, 0, H * k):
                    d.ellipse((x + ox - rx, y + oy - ry, x + ox + rx, y + oy + ry), fill=col)
        for _ in range(230):
            blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(3, 9) * k, rng.uniform(22, 70) * k,
                 (li if rng.random() < 0.5 else dk) + (rng.randint(50, 105),))
        if name == "mossy":
            for _ in range(60):
                blob(rng.uniform(0, W * k), rng.uniform(0, H * k), rng.uniform(8, 26) * k, rng.uniform(10, 34) * k,
                     rng.choice([(112, 164, 66), (134, 184, 78), (92, 142, 60)]) + (150,))
        im.paste(lay.filter(ImageFilter.GaussianBlur(1.3 * k)), (0, 0), lay.filter(ImageFilter.GaussianBlur(1.3 * k)))
        out.paste(im.resize((W, H), Image.LANCZOS), (BARKS[name] * W, 0))
    out.save(os.path.join(TT.TEX_DIR, "w1_bark.png"))


FLOWERS = ["Sunflower", "CloverBloom", "Iris", "Marigold", "Foxglove", "Windflower", "Heather", "Thistle"]


def flower_rect(kind, top=False, inset=0.012):
    """UVs in w1_flowers.png: a whole plant from the side, or one bloom from above (top=True)."""
    i = FLOWERS.index(kind)
    r, c, k = i // 4 + (2 if top else 0), i % 4, inset / 4
    return (c / 4 + k, 1 - (r + 1) / 4 + k, (c + 1) / 4 - k, 1 - r / 4 - k)


def petals(d, x, y, n, L, W, col, f=1.0, a0=0.0, squash=1.0, tip=0.8):
    for i in range(n):
        a = a0 + 6.2832 * i / n
        dx, dy = math.cos(a), math.sin(a) * squash
        leaf(d, x, y, math.atan2(dy, dx), L * math.hypot(dx, dy), W, col, f * (1.05 - 0.12 * math.sin(a)), tip, False)


def dot(d, x, y, r, col, f=1.0):
    d.ellipse((x - r, y - r, x + r, y + r), fill=shade(col, f * 0.9))
    d.ellipse((x - r * 0.9, y - r * 0.95, x + r * 0.7, y + r * 0.6), fill=shade(col, f * 1.08))


def bloom(d, kind, x, y, r, rng, side=True):
    """One flower head of radius r; side=True squashes it as seen from the side."""
    q = 0.72 if side else 1.0
    if kind == "Sunflower":
        petals(d, x, y, 15, r, r * 0.34, (246, 180, 40), 0.94, 0.2, 1.0)
        petals(d, x, y, 15, r * 0.88, r * 0.32, (255, 208, 64), 1.0, 0.0, 1.0)
        dot(d, x, y, r * 0.42, (112, 70, 42))
        for i in range(26):
            a, k = i * 2.4, r * 0.36 * math.sqrt(i / 26)
            dot(d, x + math.cos(a) * k, y + math.sin(a) * k, r * 0.035, (176, 120, 66))
    elif kind == "CloverBloom":
        for i in range(44):
            a, k = i * 2.4, r * math.sqrt((44 - i) / 44)
            leaf(d, x + math.cos(a) * k * 0.55, y + math.sin(a) * k * 0.55, a, r * 0.5, r * 0.2,
                 (244, 150, 190) if k > r * 0.55 else (255, 206, 224), rng.uniform(0.94, 1.05), 0.7, False)
    elif kind == "Iris":
        petals(d, x, y, 3, r, r * 0.8, (112, 92, 214), 0.95, 0.52, q, 0.6)
        petals(d, x, y - r * 0.1, 3, r * 0.75, r * 0.5, (156, 140, 242), 1.0, -1.57, 1.0, 0.7)
        dot(d, x, y, r * 0.17, (255, 214, 84))
    elif kind == "Marigold":
        petals(d, x, y, 6, r, r * 0.75, (252, 196, 44), 1.0, 0.3, q, 0.6)
        dot(d, x, y, r * 0.26, (232, 146, 34))
    elif kind == "Windflower":
        petals(d, x, y, 7, r, r * 0.6, (250, 250, 255), 0.98, 0.1, q, 0.65)
        dot(d, x, y, r * 0.22, (240, 206, 92))
    elif kind == "Thistle":
        for i in range(90):
            a = i * 2.4
            l = r * rng.uniform(0.85, 1.05)
            d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=shade((104, 134, 220), rng.uniform(0.8, 1.2)), width=int(1.6 * SS))
        for i in range(40):
            k = r * 0.8 * math.sqrt(i / 40)
            dot(d, x + math.cos(i * 2.4) * k, y + math.sin(i * 2.4) * k, r * 0.09, (150, 178, 246), rng.uniform(0.9, 1.1))
    elif kind == "Foxglove":
        petals(d, x, y, 5, r, r * 0.8, (218, 104, 172), 1.0, 0.3, 1.0, 0.6)
        dot(d, x, y, r * 0.42, (250, 214, 232))
        for i in range(5):
            dot(d, x + rng.uniform(-0.2, 0.2) * r, y + rng.uniform(-0.2, 0.2) * r, r * 0.05, (150, 40, 100))
    else:                                                  # Heather
        for i in range(60):
            k = r * 0.9 * math.sqrt(i / 60)
            dot(d, x + math.cos(i * 2.4) * k, y + math.sin(i * 2.4) * k, r * 0.11, rng.choice([(186, 112, 206), (214, 146, 226), (158, 88, 184)]))


def plant_side(kind, rng):
    im, d = new()
    G, g = (98, 164, 66), (126, 190, 76)

    def stalk(x, h, w=2.6, bend=0.0):
        d.line([(x + bend * S * (1 - t) ** 2 * -1, S - h * t) for t in np.linspace(0, 1, 9)], fill=shade(G, 0.92), width=int(w * SS))

    def tuft(n, h, w):
        for _ in range(n):
            x = S * rng.uniform(0.22, 0.78)
            leaf(d, x, S, -math.pi / 2 + (x / S - 0.5) * 2.0 + rng.uniform(-0.3, 0.3), h * S * rng.uniform(0.7, 1.1), w * S, rng.choice([G, g]), rng.uniform(0.86, 1.08), 0.7)
    if kind == "Sunflower":
        for x, h in ((0.27, 0.62), (0.73, 0.70), (0.5, 0.84)):
            stalk(S * x, S * h, 4)
            for k in range(4):
                s = 1 if k % 2 else -1
                leaf(d, S * x, S * (1 - h * (0.18 + 0.17 * k)), (-0.35 if s > 0 else math.pi + 0.35), S * 0.17, S * 0.10, g, rng.uniform(0.9, 1.05), 0.6)
            bloom(d, kind, S * x, S * (1 - h), S * 0.145, rng)
        tuft(8, 0.2, 0.08)
    elif kind == "Foxglove":
        for x, h in ((0.26, 0.66), (0.72, 0.76), (0.5, 0.95)):
            stalk(S * x, S * h, 3)
            n = int(h * 13)
            for i in range(n):
                t = i / n
                y = S * (1 - h + t * h * 0.66)
                r = S * (0.018 + 0.036 * t)
                for s in (-1, 1):
                    xx = S * x + s * r * 1.0
                    leaf(d, xx - s * r, y - r, math.pi / 2 - s * 0.75, r * 2.7, r * 1.6, rng.choice([(214, 96, 168), (232, 126, 188)]), rng.uniform(0.92, 1.06), 0.9, False)
        tuft(16, 0.26, 0.1)
    elif kind == "Heather":
        for i in range(30):
            x = S * rng.uniform(0.16, 0.84)
            h = S * rng.uniform(0.6, 0.93) * (1 - abs(x / S - 0.5) * 0.8)
            tx = x + (x - S / 2) * 0.35
            d.line([(x, S), (tx, S - h)], fill=shade((92, 134, 74), 1), width=2 * SS)
            for k in range(20):
                t = 0.36 + 0.64 * k / 19
                for s in (-1, 1):
                    dot(d, x + (tx - x) * t + s * S * 0.013 * (1.2 - t), S - h * t, S * 0.014, rng.choice([(186, 112, 206), (214, 146, 226), (158, 88, 184)]))
        tuft(26, 0.2, 0.03)
    else:
        spec = {"CloverBloom": (9, 0.55, 0.9, 0.082, 26, 0.36, 0.1), "Iris": (5, 0.62, 0.86, 0.12, 0, 0, 0), "Marigold": (9, 0.5, 0.88, 0.09, 26, 0.4, 0.15),
                "Windflower": (9, 0.55, 0.9, 0.085, 24, 0.36, 0.06), "Thistle": (5, 0.55, 0.88, 0.09, 20, 0.36, 0.07)}[kind]
        n, h0, h1, r, tn, th, tw = spec
        if kind == "Iris":
            im = blades(rng, [G, (112, 172, 90)], 26, width=0.02)
            d = ImageDraw.Draw(im)
        xs = [0.14 + 0.72 * i / (n - 1) for i in range(n)]
        rng.shuffle(xs)
        heads = []
        for x in xs:
            h = S * rng.uniform(h0, h1)
            stalk(S * x, h, 2.4, (x - 0.5) * 0.25)
            heads.append((S * x, S - h))
        tuft(tn, th, tw)
        for x, y in heads:
            bloom(d, kind, x, y, S * r, rng)
    return im


def flowers():
    rng = random.Random(12)
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for i, kind in enumerate(FLOWERS):
        sheet.paste(plant_side(kind, rng).resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, i // 4 * CELL))
        im, d = new()
        bloom(d, kind, S / 2, S / 2, S * 0.47, rng, side=False)
        sheet.paste(im.resize((CELL, CELL), Image.LANCZOS), (i % 4 * CELL, (i // 4 + 2) * CELL))
    TT.pad_transparent(sheet, 6).save(os.path.join(TT.TEX_DIR, "w1_flowers.png"))


def make_all():
    foliage()
    flowers()
    barks()


if __name__ == "__main__":
    make_all()
