"""The cloth of the nine feed bags, painted flat: weave, stripes, stitched label, picture and names.

Used by feed_bags.py. To look at the pictures on their own (needs numpy and Pillow):
    python assets/blender/feed_bag_art.py /some/folder

cloth(rarity) covers one side of a bag, CLOTH studs wide and high; the back wears the same picture.
top(rarity) covers one side of the sewn strip, TOP studs. Both come back as arrays 0..1 at PX pixels
per stud. Everything raised or sunk (threads, stitches, the label's edge, creases) is drawn as a
height and lit from the upper left, so it still reads on the phone's cheapest lighting.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CLOTH = (2.26, 2.26)
TOP = (2.26, 0.62)
SIZE = 1024                             # the saved texture's width, which one side of a bag fills
SS = 2                                  # painted this much larger, then shrunk
PX = SIZE * SS / CLOTH[0]
FONTS = ["/usr/share/fonts/truetype/noto/NotoSerif-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]
CREAM, WHITE = (253, 243, 216), (255, 255, 250)
TAPE = 0.2                              # the sewn tape along the strip's top edge

# cloth, band, ink (ribbon), dark (outlines), thread (stitches), tape; threads = how coarse the weave is.
STYLES = {
    "Common": dict(cloth=(216, 172, 112), band=(244, 236, 214), ink=(122, 98, 72), dark=(74, 52, 36), thread=(250, 240, 214),
                   tape=(236, 224, 196), weave=0.034, rough=0.22, name=("MEADOW'S", "GRAIN MIX")),
    "Uncommon": dict(cloth=(96, 168, 78), band=(246, 240, 190), ink=(44, 122, 54), dark=(24, 72, 36), thread=(252, 246, 206),
                     tape=(240, 226, 160), weave=0.032, rough=0.16, name=("MOSSY", "PALM HAY")),
    "Rare": dict(cloth=(44, 124, 208), band=(228, 242, 252), ink=(26, 88, 172), dark=(14, 44, 98), thread=(236, 246, 255),
                 tape=(214, 230, 244), weave=0.03, rough=0.12, name=("LAGOON'S", "LILY PELLETS")),
    "Epic": dict(cloth=(122, 62, 190), band=(250, 198, 92), ink=(104, 42, 170), dark=(56, 18, 100), thread=(255, 220, 140),
                 tape=(250, 204, 104), weave=0.028, rough=0.09, name=("BAOBAB'S", "HARVEST MEDLEY")),
    "Legendary": dict(cloth=(250, 180, 40), band=(168, 44, 34), ink=(168, 44, 34), dark=(98, 34, 20), thread=(255, 240, 190),
                      tape=(168, 44, 34), weave=0.026, rough=0.08, name=("RED ROCK'S", "HARVEST FEAST")),
    "Mythic": dict(cloth=(236, 58, 128), band=(255, 226, 120), ink=(126, 44, 176), dark=(92, 14, 78), thread=(255, 240, 180),
                   tape=(126, 44, 176), weave=0.026, rough=0.07, name=("GEM TUNNEL'S", "AMBROSIA")),
    "Exotic": dict(cloth=(30, 172, 160), band=(212, 255, 226), ink=(16, 112, 116), dark=(10, 62, 74), thread=(226, 255, 236),
                   tape=(86, 62, 104), weave=0.026, rough=0.08, name=("GLOWCAP'S", "FOREST MIX")),
    "Ancient": dict(cloth=(238, 118, 36), band=(255, 240, 206), ink=(140, 66, 24), dark=(80, 40, 22), thread=(255, 240, 206),
                    tape=(104, 62, 40), weave=0.03, rough=0.12, name=("AMBER'S", "FERN CRUNCH")),
    "Divine": dict(cloth=(206, 34, 38), band=(255, 208, 84), ink=(160, 22, 34), dark=(84, 12, 26), thread=(255, 226, 130),
                   tape=(250, 194, 66), weave=0.026, rough=0.07, name=("SUNFIRE'S", "ETERNAL FEAST")),
}


def mixc(a, b, t):
    return tuple(int(round(p + (q - p) * t)) for p, q in zip(a, b))


class Pen:
    """Draws in studs, x from the middle, z up from the bottom."""

    def __init__(self, size, mode="RGB", fill=0):
        self.w, self.h = size
        self.img = Image.new(mode, (round(self.w * PX), round(self.h * PX)), fill)
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, z):
        return ((x + self.w / 2) * PX, (self.h - z) * PX)

    def rect(self, x0, z0, x1, z1, fill, r=0.0):
        self.d.rounded_rectangle((*self.p(x0, z1), *self.p(x1, z0)), r * PX, fill=fill)

    def poly(self, pts, fill, line=None, w=0.014):
        q = [self.p(*v) for v in pts]
        if line is not None:
            self.d.line(q + q[:2], fill=line, width=round(2 * w * PX), joint="curve")
        self.d.polygon(q, fill=fill)

    def disc(self, x, z, r, fill, line=None, w=0.014, rz=None):
        rz = rz or r
        if line is not None:
            self.d.ellipse((*self.p(x - r - w, z + rz + w), *self.p(x + r + w, z - rz - w)), fill=line)
        self.d.ellipse((*self.p(x - r, z + rz), *self.p(x + r, z - rz)), fill=fill)

    def line(self, pts, w, fill):
        self.d.line([self.p(*q) for q in pts], fill=fill, width=max(1, round(w * PX)), joint="curve")
        for x, z in (pts[0], pts[-1]):
            self.disc(x, z, w / 2, fill)

    def text(self, x, z, s, height, fill, width=None, line=None, lw=0.0):
        path = next(f for f in FONTS if os.path.exists(f))
        f = ImageFont.truetype(path, round(height * PX))
        if width and f.getlength(s) > width * PX:
            f = ImageFont.truetype(path, round(height * PX * width * PX / f.getlength(s)))
        a, b, c, d = self.d.textbbox((0, 0), s, font=f)
        px, pz = self.p(x, z)
        self.d.text((px - (a + c) / 2, pz - (b + d) / 2), s, font=f, fill=fill, stroke_width=round(lw * PX), stroke_fill=line)


# ---------------------------------------------------------------------------
# Pictures on the labels
# ---------------------------------------------------------------------------

def spin(pts, x, z, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(x + a * c + b * s, z - a * s + b * c) for a, b in pts]


def grain(L, w, n=20):
    """Pointed oval standing on the origin."""
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        out.append((math.sin(t) * w / 2 * (1 - 0.3 * math.cos(t)), (1 - math.cos(t)) / 2 * L))
    return out


def oval(rx, rz, n=36):
    return [(rx * math.cos(2 * math.pi * i / n), rz * math.sin(2 * math.pi * i / n)) for i in range(n)]


def wheat(p, x, z, deg, h, light, mid, dark):
    p.line(spin([(0, 0), (0, h * 0.62)], x, z, deg), 0.02, dark)
    L, w = h * 0.25, h * 0.125
    for i in range(4):
        for s in (-1, 1):
            at = spin([(s * h * 0.022, h * (0.36 + 0.115 * i))], x, z, deg)[0]
            p.poly(spin(grain(L, w), *at, deg + s * 34), light if s < 0 else mid, dark, 0.009)
    at = spin([(0, h * 0.79)], x, z, deg)[0]
    p.poly(spin(grain(L, w), *at, deg), light, dark, 0.009)


def leaf(p, x, z, deg, L, w, fill, dark):
    p.poly(spin(grain(L, w), x, z, deg), fill, dark, 0.009)
    p.line(spin([(0, L * 0.12), (0, L * 0.72)], x, z, deg), 0.009, dark)


def star(r, k=0.5):
    return [((r if i % 2 == 0 else r * k) * math.sin(math.pi * i / 5), (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / 5)) for i in range(10)]


def sparkle(p, x, z, r, fill):
    p.poly([(x + (r if i % 2 == 0 else r * 0.26) * math.sin(math.pi * i / 4), z + (r if i % 2 == 0 else r * 0.26) * math.cos(math.pi * i / 4))
            for i in range(8)], fill)


def apple(p, x, z, r, red, hi, dark):
    body = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        q = r * (1 - 0.2 * math.exp(-((t - math.pi / 2) / 0.42) ** 2) - 0.1 * math.exp(-((t - 3 * math.pi / 2) / 0.32) ** 2))
        body.append((x + q * 1.06 * math.cos(t), z + q * math.sin(t)))
    p.poly(body, red, dark, 0.012)
    p.line([(x, z + r * 0.72), (x + r * 0.12, z + r * 1.32)], 0.026, dark)
    leaf(p, x + r * 0.1, z + r * 0.98, 62, r * 0.85, r * 0.46, (104, 184, 74), dark)
    p.poly(spin(oval(r * 0.13, r * 0.3), x - r * 0.52, z + r * 0.18, 18), hi)


def corn(p, x, z, deg, h, dark):
    p.poly(spin(grain(h, h * 0.42), x, z, deg), (250, 200, 62), dark, 0.011)
    for row in range(-2, 3):
        for i in range(7):
            v = 0.24 + i * 0.1 + (0.05 if row % 2 else 0)
            half = 0.21 * math.sin(math.pi * v) ** 0.7
            if abs(row) * 0.075 < half - 0.03 and v < 0.93:
                q = spin([(row * 0.075 * h, v * h)], x, z, deg)[0]
                p.disc(*q, 0.033 * h, (255, 226, 118))
    for s in (-1, 1):
        p.poly(spin([(0, -0.03 * h), (s * 0.2 * h, 0.1 * h), (s * 0.3 * h, 0.48 * h), (s * 0.12 * h, 0.3 * h), (0, 0.12 * h)], x, z, deg),
               (122, 182, 74) if s < 0 else (92, 152, 60), dark, 0.009)


def clover(p, cx, cz, r, d):
    for a in (90, 210, 330):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.disc(cx + ca * r * 0.8, cz + sa * r * 0.8, r * 0.72, (84, 172, 72), d, 0.009)
    for a in (90, 210, 330):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.disc(cx + ca * r * 0.8, cz + sa * r * 0.8, r * 0.72, (84, 172, 72))
        p.disc(cx + ca * r * 0.9, cz + sa * r * 0.9, r * 0.3, (150, 212, 116))


def art_common(p, x, z, s):
    d = s["dark"]
    for a, h in ((-34, 0.52), (34, 0.52), (-15, 0.58)):
        wheat(p, x, z - 0.27, a, h, (244, 196, 92), (214, 152, 52), d)
    corn(p, x + 0.05, z - 0.24, 10, 0.5, d)
    for q in (-1, 1):                                            # clover from the meadow
        clover(p, x + q * 0.27, z - 0.17, 0.085, d)


def frond(p, x, z, deg, L, light_, mid, dark):
    """A palm leaf that bends over to its side."""
    q = 1 if deg > 0 else -1
    mids = [(x, z)]
    for i in range(12):
        a = math.radians(deg + q * 5.5 * i)
        mids.append((mids[-1][0] + L / 12 * math.sin(a), mids[-1][1] + L / 12 * math.cos(a)))
    for i in range(2, 13):
        a, w = deg + q * 5.5 * i, L * 0.36 * math.sin(math.pi * (0.16 + 0.76 * i / 13))
        for k in (-1, 1):
            p.poly(spin(grain(w, w * 0.3), *mids[i], a + k * 50), light_ if k == -q else mid, dark, 0.007)
    p.line(mids, 0.018, dark)


def art_uncommon(p, x, z, s):
    d = s["dark"]
    for a, L in ((-52, 0.4), (52, 0.4), (-14, 0.32), (14, 0.32)):          # palm leaves behind the bale
        frond(p, x + a * 0.002, z + 0.02, a, L, (138, 200, 84), (84, 160, 72), d)
    p.poly([(x - 0.36, z - 0.25), (x + 0.36, z - 0.25), (x + 0.36, z + 0.06), (x - 0.36, z + 0.06)], (238, 196, 88), d, 0.013)
    rng = np.random.default_rng(3)
    for _ in range(64):
        a, b, L = rng.uniform(-0.33, 0.27), rng.uniform(-0.225, 0.04), rng.uniform(0.05, 0.12)
        p.line([(x + a, z + b), (x + min(a + L, 0.345), z + b + rng.uniform(-0.02, 0.02))], 0.01, (206, 156, 54) if rng.random() < 0.6 else (252, 224, 138))
    for q in (-0.19, 0.19):
        p.rect(x + q - 0.02, z - 0.255, x + q + 0.02, z + 0.065, (176, 70, 48))
    low = [(-0.385 + 0.77 * i / 60, 0.0 - 0.055 * math.sin(math.pi * 3.5 * i / 60) ** 2 - 0.03 * math.sin(math.pi * i / 60 * 2) ** 2) for i in range(61)]
    top_ = [(0.385 - 0.77 * i / 30, 0.075 + 0.025 * math.sin(math.pi * i / 30)) for i in range(31)]
    p.poly([(x + a, z + b) for a, b in low + top_], (96, 164, 62), d, 0.012)       # moss hanging over its edge
    p.line([(x + a * 0.9, z + b * 0.4 + 0.045) for a, b in top_], 0.02, (158, 208, 100))


def art_rare(p, x, z, s):
    d = s["dark"]
    rng = np.random.default_rng(5)
    spots = [(-0.2, 0.06), (-0.07, 0.1), (0.07, 0.1), (0.2, 0.06), (-0.13, 0.17), (0.0, 0.2), (0.13, 0.17), (-0.05, 0.27), (0.08, 0.27)]
    for i, (a, b) in enumerate(spots[::-1]):
        blue = i in (2, 4, 8)
        c = (84, 168, 240) if blue else [(190, 134, 86), (164, 110, 68), (208, 156, 104)][i % 3]
        g = rng.uniform(-50, 50)
        p.poly(spin([(q[0] * 0.052 + (0.05 if i2 < 9 or i2 > 27 else -0.05), q[1] * 0.056) for i2, q in enumerate(oval(1, 1))], x + a, z + b, g), c, d, 0.01)
        p.poly(spin(oval(0.045, 0.014, 16), x + a - 0.01, z + b + 0.022, g), mixc(c, WHITE, 0.5))
    p.poly([(x - 0.38, z + 0.05), (x + 0.38, z + 0.05), (x + 0.27, z - 0.25), (x - 0.27, z - 0.25)], (214, 226, 238), d, 0.013)   # tin bowl
    p.poly([(x - 0.33, z + 0.02), (x - 0.2, z + 0.02), (x - 0.17, z - 0.23), (x - 0.25, z - 0.23)], WHITE)
    p.poly([(x + 0.38, z + 0.05), (x + 0.24, z + 0.05), (x + 0.17, z - 0.25), (x + 0.27, z - 0.25)], (168, 188, 208))
    p.rect(x - 0.42, z + 0.03, x + 0.42, z + 0.09, d, 0.03)
    p.rect(x - 0.405, z + 0.043, x + 0.405, z + 0.077, (236, 244, 250), 0.02)
    p.poly([(x + a, z - 0.215 + b) for a, b in oval(0.41, 0.06)], (62, 168, 222), d, 0.012)      # it stands in the lagoon
    for a, b in ((-0.12, -0.25), (0.14, -0.235)):
        p.line([(x + a - 0.05, z + b), (x + a + 0.05, z + b)], 0.01, (176, 228, 248))
    for q in (-1, 1):                                            # among lily pads
        pad = [(0.13 * math.cos(math.radians(t)), 0.042 * math.sin(math.radians(t))) for t in range(-60, 271, 10)] + [(0, 0)]
        p.poly([(x + q * (0.29 + a), z - 0.19 + b) for a, b in pad], (96, 184, 84), d, 0.01)
    for g, L, c in ((-72, 0.17, (244, 128, 176)), (72, 0.17, (244, 128, 176)), (-46, 0.2, (250, 158, 196)), (46, 0.2, (250, 158, 196)),
                    (-22, 0.215, (255, 188, 214)), (22, 0.215, (255, 188, 214)), (0, 0.2, (255, 222, 234))):
        p.poly(spin(grain(L, 0.085), x, z - 0.215, g), c, d, 0.009)                    # and a water lily


def art_epic(p, x, z, s):
    d = s["dark"]
    bark, shade_ = (190, 128, 92), (150, 92, 70)
    crowns = ((-0.25, 0.14, 0.135, 0.075), (0.25, 0.14, 0.135, 0.075), (-0.1, 0.215, 0.16, 0.08), (0.12, 0.215, 0.15, 0.076))
    for a, b, r, q in crowns:
        p.poly([(x + a + u, z + b + v) for u, v in oval(r, q)], (92, 168, 70), d, 0.013)
    trunk = [(-0.17, -0.25), (-0.13, -0.12), (-0.125, 0.0), (-0.24, 0.12), (-0.205, 0.145), (-0.085, 0.07), (-0.06, 0.19), (-0.02, 0.19), (0.0, 0.08),
             (0.03, 0.19), (0.07, 0.19), (0.085, 0.07), (0.205, 0.145), (0.24, 0.12), (0.125, 0.0), (0.13, -0.12), (0.17, -0.25)]
    p.poly([(x + a, z + b) for a, b in trunk], bark, d, 0.013)                      # the baobab's thick trunk
    p.poly([(x + 0.045, z - 0.24), (x + 0.16, z - 0.24), (x + 0.12, z - 0.12), (x + 0.11, z - 0.01), (x + 0.06, z + 0.02)], shade_)
    for a in (-0.07, 0.0):
        p.line([(x + a * 1.2, z - 0.2), (x + a, z - 0.04)], 0.012, shade_)
    for a, b, r, q in crowns:
        p.poly([(x + a - r * 0.15 + u, z + b + q * 0.38 + v) for u, v in oval(r * 0.62, q * 0.36)], (150, 210, 96))
    body = spin([(-0.06, 0.0), (-0.05, 0.035), (0.05, 0.035), (0.06, 0.0), (0.008, -0.27), (-0.008, -0.27)], x + 0.33, z - 0.03, 22)
    for a in (40, 62, 84):
        leaf(p, x + 0.33, z - 0.01, a - 40, 0.15, 0.055, (128, 200, 88), d)
    p.poly(body, (246, 138, 44), d, 0.011)
    apple(p, x - 0.275, z - 0.135, 0.115, (222, 48, 60), (255, 176, 166), d)


def art_legendary(p, x, z, s):
    d = s["dark"]
    for q in (-1, 1):                                            # wreath of wheat
        for i in range(7):
            t = math.radians(-66 + i * 21)
            cx, cz = x + q * 0.31 * math.cos(t), z + 0.0 + 0.235 * math.sin(t)
            base = math.degrees(-t) if q > 0 else math.degrees(t)
            for k in (-26, 26):
                p.poly(spin(grain(0.135, 0.062), cx, cz, base + k), (250, 196, 58) if k < 0 else (226, 150, 30), d, 0.009)
    p.disc(x + 0.02, z + 0.1, 0.13, (255, 214, 84), d, 0.011)                       # the sun behind the red rocks
    for pts, c, e in (([(-0.235, -0.2), (-0.17, 0.06), (-0.155, 0.12), (-0.03, 0.12), (-0.015, 0.05), (0.04, -0.2)], (206, 74, 48), (240, 118, 74)),
                      ([(-0.03, -0.2), (0.025, -0.04), (0.035, 0.02), (0.145, 0.02), (0.16, -0.05), (0.235, -0.2)], (184, 58, 42), (226, 98, 62))):
        p.poly([(x + a, z + b) for a, b in pts], c, d, 0.012)
        (ax, az), (bx, bz) = pts[2], pts[3]
        p.poly([(x + ax, z + az), (x + bx, z + bz), (x + bx + 0.008, z + bz - 0.04), (x + ax - 0.008, z + az - 0.04)], e)
        p.line([(x + ax - 0.03, z + az - 0.13), (x + bx + 0.025, z + bz - 0.13)], 0.016, e)
    p.poly([(x + a, z - 0.215 + b) for a, b in oval(0.27, 0.042)], (238, 178, 62), d, 0.011)


def art_mythic(p, x, z, s):
    d = s["dark"]
    glow = Pen((p.w, p.h), "L")
    glow.disc(x, z, 0.33, 150)
    m = glow.img.filter(ImageFilter.GaussianBlur(0.07 * PX))
    p.img.paste(Image.new("RGB", p.img.size, (255, 206, 110)), (0, 0), m)

    for a, b, g, h, c, e in ((-0.2, -0.2, -26, 0.4, (150, 84, 226), (206, 164, 255)), (0.2, -0.2, 26, 0.4, (240, 72, 150), (255, 168, 208)),
                             (0.0, -0.2, 0, 0.53, (90, 176, 240), (188, 230, 255))):      # cut gems from the tunnels
        w = 0.1
        p.poly(spin([(-w * 0.8, 0), (w * 0.8, 0), (w, h * 0.7), (0, h), (-w, h * 0.7)], x + a, z + b, g), c, d, 0.013)
        p.poly(spin([(-w * 0.8, 0), (-w * 0.2, 0), (-w * 0.25, h * 0.64), (-w, h * 0.7)], x + a, z + b, g), e)
        p.poly(spin([(-w, h * 0.7), (-w * 0.25, h * 0.64), (0, h)], x + a, z + b, g), mixc(e, WHITE, 0.45))
    z -= 0.1

    def soft(r, k):                                              # rounded five-pointed slice
        out = []
        for i in range(100):
            t = 2 * math.pi * i / 100
            q = r * (k + (1 - k) * (0.5 + 0.5 * math.cos(5 * t)) ** 0.8)
            out.append((x + q * math.sin(t), z + q * math.cos(t)))
        return out
    p.poly(soft(0.2, 0.5), (240, 150, 28), d, 0.014)
    p.poly(soft(0.174, 0.5), (255, 206, 58))
    p.poly(soft(0.135, 0.46), (255, 238, 150))
    for i in range(5):
        p.poly(spin(grain(0.05, 0.024), *spin([(0, 0.03)], x, z, 72 * i + 36)[0], 72 * i + 36), (150, 78, 40))
    for a, b, r, c in ((-0.36, 0.32, 0.07, (240, 72, 150)), (0.37, 0.3, 0.06, (140, 70, 206))):
        sparkle(p, x + a, z + b, r, c)


def glow(p, x, z, r, color, k=150):
    g = Pen((p.w, p.h), "L")
    g.disc(x, z, r, k)
    p.img.paste(Image.new("RGB", p.img.size, color), (0, 0), g.img.filter(ImageFilter.GaussianBlur(0.07 * PX)))


def cap_shape(r, n=30):
    """A mushroom's cap: a dome with a soft brim."""
    return [(r * math.cos(math.pi * i / n), r * 0.82 * math.sin(math.pi * i / n) ** 0.8) for i in range(n + 1)] + [(-r * 0.86, -r * 0.13), (0, -r * 0.2), (r * 0.86, -r * 0.13)]


def shroom(p, x, z, deg, r, d, cap=(34, 190, 172), hi=(150, 246, 220)):
    p.poly(spin([(-0.2 * r, -1.25 * r), (0.2 * r, -1.25 * r), (0.15 * r, 0), (-0.15 * r, 0)], x, z, deg), (252, 240, 210), d, 0.012)
    p.poly(spin(cap_shape(r), x, z, deg), cap, d, 0.013)
    p.poly(spin([(-0.8 * r, -0.09 * r), (0, -0.15 * r), (0.8 * r, -0.09 * r), (0, 0.0)], x, z, deg), (190, 255, 232))
    p.poly(spin(oval(r * 0.27, r * 0.1), *spin([(-0.36 * r, 0.52 * r)], x, z, deg)[0], deg - 34), hi)


def art_exotic(p, x, z, s):
    d = s["dark"]
    glow(p, x, z + 0.02, 0.33, (150, 246, 214))
    for a in (-1, 1):
        leaf(p, x + a * 0.05, z - 0.25, a * 62, 0.4, 0.15, (112, 184, 86) if a < 0 else (84, 158, 76), d)
    shroom(p, x + 0.21, z - 0.08, 14, 0.135, d, (150, 98, 206), (222, 184, 250))
    shroom(p, x - 0.05, z + 0.04, -4, 0.245, d)


def fern(p, x, z, deg, h, light_, mid, dark):
    p.line(spin([(0, 0), (0, h * 0.86)], x, z, deg), 0.02, dark)
    for i in range(5):
        L = h * (0.36 - 0.05 * i)
        for q in (-1, 1):
            at = spin([(0, h * (0.2 + 0.15 * i))], x, z, deg)[0]
            p.poly(spin(grain(L, L * 0.36), *at, deg + q * 58), light_ if q < 0 else mid, dark, 0.009)
    p.poly(spin(grain(h * 0.22, h * 0.09), *spin([(0, h * 0.82)], x, z, deg)[0], deg), light_, dark, 0.009)


def art_ancient(p, x, z, s):
    d = s["dark"]
    glow(p, x, z + 0.02, 0.32, (255, 214, 130))
    for q in (-1, 1):
        fern(p, x + q * 0.06, z - 0.21, q * 40, 0.53, (150, 184, 78), (112, 152, 62), d)
    drop = [(0, 0.31), (0.075, 0.18), (0.15, 0.03), (0.165, -0.08), (0.12, -0.19), (0, -0.235), (-0.12, -0.19), (-0.165, -0.08), (-0.15, 0.03), (-0.075, 0.18)]
    p.poly([(x + a, z + b) for a, b in drop], (246, 146, 36), d, 0.014)              # one big drop of amber
    p.poly([(x + a * 0.72, z - 0.03 + b * 0.72) for a, b in drop], (255, 186, 70))
    leaf(p, x + 0.01, z - 0.15, 14, 0.24, 0.095, (170, 92, 28), (130, 66, 22))       # with a leaf caught in it
    p.poly(spin(oval(0.022, 0.07), x - 0.085, z + 0.045, 20), (255, 240, 196))


def art_divine(p, x, z, s):
    d = s["dark"]
    z += 0.035                                                   # its lowest ray stays off the name
    glow(p, x, z, 0.34, (255, 214, 110))
    for i in range(12):
        big = i % 2 == 0
        r1, w = (0.305, 0.062) if big else (0.255, 0.04)
        p.poly(spin([(-w, 0.15), (w, 0.15), (0, r1)], x, z, 30 * i), (250, 188, 48) if big else (240, 96, 40), d, 0.011)
    p.disc(x, z, 0.195, (252, 196, 58), d, 0.013)
    p.disc(x, z, 0.158, (255, 226, 122))
    f = [(0, 0.15), (0.05, 0.07), (0.1, 0.0), (0.095, -0.075), (0.045, -0.125), (0, -0.135), (-0.045, -0.125), (-0.095, -0.075), (-0.085, 0.02), (-0.05, 0.0), (-0.035, 0.07)]
    p.poly([(x + a, z + b) for a, b in f], (226, 52, 40), d, 0.011)                  # a flame in the sun
    p.poly([(x + a * 0.5, z - 0.05 + b * 0.55) for a, b in f], (255, 170, 60))


ART = dict(Common=art_common, Uncommon=art_uncommon, Rare=art_rare, Epic=art_epic, Legendary=art_legendary, Mythic=art_mythic,
           Exotic=art_exotic, Ancient=art_ancient, Divine=art_divine)


# ---------------------------------------------------------------------------
# Cloth
# ---------------------------------------------------------------------------

def noise(shape, cells, seed):
    """Smooth noise 0..1, wrapping left to right."""
    rng = np.random.default_rng(seed)
    out = np.zeros(shape, np.float32)
    amp, total = 1.0, 0.0
    for o in range(4):
        n = (max(2, int(cells[1] * 2 ** o)), max(2, int(cells[0] * 2 ** o)))
        g = rng.random(n).astype(np.float32)
        g = np.concatenate([g[:, -2:], g, g[:, :2]], 1)
        im = Image.fromarray(g).resize((round(shape[1] * (n[1] + 4) / n[1]), shape[0]), Image.BICUBIC)
        k = round(shape[1] * 2 / n[1])
        out += amp * np.asarray(im)[:, k:k + shape[1]]
        total += amp
        amp *= 0.5
    return np.clip(out / total, 0, 1)


def blur(a, studs):
    """Three box blurs, which is close to a Gaussian. Pillow only blurs bytes."""
    r = max(1, round(studs * PX))
    a = a.astype(np.float32)
    for axis in (0, 1, 0, 1, 0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, "edge"), axis, dtype=np.float64)
        n = a.shape[axis]
        hi, lo = [slice(None)] * 2, [slice(None)] * 2
        hi[axis], lo[axis] = slice(2 * r + 1, 2 * r + 1 + n), slice(0, n)
        a = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)).astype(np.float32)
    return a


def band(p, name, z, s):
    """Printed border running all the way round at height z."""
    e, b = p.w / 2 + 0.01, s["band"]
    for q in (-0.085, 0.075):
        p.rect(-e, z + q, e, z + q + 0.018, b)
    if name == "Common":
        p.rect(-e, z - 0.045, e, z + 0.053, b)
        return
    n = 14 if name not in ("Exotic", "Ancient", "Divine") else 10
    for i in range(n):
        x = -p.w / 2 + p.w * (i + 0.5) / n
        if name == "Uncommon":
            for q in (-1, 1):
                p.poly(spin(grain(0.1, 0.05), x, z, 90 + q * 28), b)
        elif name == "Rare":
            p.poly([(x - 0.055, z), (x, z + 0.05), (x + 0.055, z), (x, z - 0.05)], b)
            p.disc(x + p.w / n / 2, z, 0.013, b)
        elif name == "Epic":
            p.disc(x, z, 0.047, b)
            p.poly(spin(grain(0.06, 0.036), x, z + 0.028, 45), b)
            p.poly(spin(grain(0.075, 0.034), x + p.w / n / 2, z - 0.035, 0), b)
        elif name == "Legendary":
            for q in (-1, 0, 1):
                p.poly(spin(grain(0.085, 0.036), x, z - 0.042, q * 42), b)
        elif name == "Exotic":
            p.poly([(x + a, z + c - 0.005) for a, c in cap_shape(0.062)], b)
            p.rect(x - 0.012, z - 0.05, x + 0.012, z, b)
        elif name == "Ancient":                                  # a zigzag of tusks
            q = 1 if i % 2 else -1
            p.poly([(x - 0.1, z - q * 0.045), (x - 0.06, z - q * 0.05), (x + 0.1, z + q * 0.05)], b)
        elif name == "Divine":                                   # rising suns
            p.poly([(x + 0.05 * math.cos(math.pi * k / 12), z - 0.045 + 0.05 * math.sin(math.pi * k / 12)) for k in range(13)], b)
            for t in (-60, 0, 60):
                p.poly(spin([(-0.013, 0.062), (0.013, 0.062), (0, 0.1)], x, z - 0.045, t), b)
        else:
            p.poly([(x + a, z + c) for a, c in star(0.056)], b)
            p.disc(x + p.w / n / 2, z, 0.014, b)


def stitches(ink, height, pts, s, step=0.085, dash=0.055, w=0.02):
    """Thread along a path, drawn in the ink and raised in the height."""
    d = 0.0
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, z1 - z0)
        n = max(1, round(L / step))
        for i in range(n):
            a, b = (i + 0.5 - dash / step / 2) / n, (i + 0.5 + dash / step / 2) / n
            seg = [(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t) for t in (a, b)]
            ink.line(seg, w, s["thread"])
            height.line(seg, w, 255)
        d += L


def light(color, h, k=1.0):
    """Color lit from the upper left over the height h (studs)."""
    gy, gx = np.gradient(h * PX)
    lit = np.clip((gx + gy) * 0.55 * k, -0.4, 0.4)           # rows run down, so the upper left is minus both
    dark = np.array([0.62, 0.52, 0.66], np.float32)
    out = color
    up, down = np.clip(lit, 0, 1)[..., None], np.clip(-lit, 0, 1)[..., None]
    out = out + (1 - out) * up * 0.9
    return out * (1 - down * (1 - dark) * 2.2)


def finish(ink, raised, s, seed, cloth_mask, creases):
    a = np.asarray(ink.img, np.float32) / 255
    H, W = a.shape[:2]
    X = (np.arange(W, dtype=np.float32) + 0.5) / PX
    Z = (np.arange(H, dtype=np.float32) + 0.5) / PX
    n = round(ink.w / s["weave"] / 2) * 2                        # whole threads, so the picture meets itself at the sides
    fx, fz = X / ink.w * n, Z / s["weave"]
    over = (np.floor(fx)[None, :] + np.floor(fz)[:, None]) % 2
    rx, rz = np.abs(np.sin(math.pi * fx))[None, :], np.abs(np.sin(math.pi * fz))[:, None]
    threads = np.where(over > 0, rx * (0.45 + 0.55 * rz), rz * (0.45 + 0.55 * rx)).astype(np.float32)
    slub = noise((H, W), (26, 5), seed) * 0.5 + noise((H, W), (5, 26), seed + 1) * 0.5
    tone = noise((H, W), (4, 4), seed + 2)
    rough = s["rough"] * cloth_mask
    a = a * (1 - rough[..., None] * (1 - threads[..., None]) * 1.25)
    a = a * (1 + (slub[..., None] - 0.5) * 2.2 * rough[..., None]) * (0.93 + 0.14 * tone[..., None])
    h = raised + threads * s["weave"] * 0.10 * cloth_mask + creases
    return np.clip(light(np.clip(a, 0, 1), h), 0, 1), h


def down(a):
    h, w = a.shape[0] // SS, a.shape[1] // SS
    return a[:h * SS, :w * SS].reshape(h, SS, w, SS, 3).mean((1, 3))


def creases(shape, w, h, seed, top):
    """Soft wrinkles: gathers falling from the neck, slumped folds near the bottom."""
    H, W = shape
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    z = np.linspace(h, 0, H, dtype=np.float32)[:, None]
    wob = noise(shape, (5, 3), seed + 9) - 0.5
    g = np.sin(2 * math.pi * (13 * x + 1.4 * wob)) * 0.5 + np.sin(2 * math.pi * (21 * x + 2.0 * wob)) * 0.3
    if top:
        return (g * 0.010 * np.clip((h - TAPE - z) / 0.35, 0.25, 1) * (z < h - TAPE)).astype(np.float32)
    out = g * 0.012 * np.clip((z - 1.6) / 0.5, 0, 1) ** 1.3
    n = noise(shape, (3, 7), seed + 5)
    ridge = 1 - np.abs(2 * n - 1)
    side = np.clip((np.abs(x - 0.5) - 0.26) / 0.14, 0, 1)
    low = np.clip((0.42 - z) / 0.3, 0, 1)
    out += np.clip(ridge - 0.72, 0, 1) * 0.10 * np.maximum(side * 0.75, low)
    return out.astype(np.float32)


def cloth(name):
    s = STYLES[name]
    seed = 100 * list(STYLES).index(name)
    ink, hi, paper = Pen(CLOTH, fill=s["cloth"]), Pen(CLOTH, "L"), Pen(CLOTH, "L")
    if name == "Mythic":                                         # stars and sparkles all over
        rng = np.random.default_rng(8)
        for i in range(26):
            x, z = ((i * 0.618) % 1 - 0.5) * CLOTH[0], 0.42 + (i / 26) * 1.35
            r = rng.uniform(0.03, 0.055)
            ink.poly([(x + a, z + b) for a, b in star(r)], mixc(s["cloth"], s["band"], 0.75))
    elif name == "Legendary":
        for i in range(-12, 13):                                 # woven diamond pattern
            for q in (-1, 1):
                ink.line([(i * CLOTH[0] / 10 - q * 0.8, 0.3), (i * CLOTH[0] / 10 + q * 0.8, 1.9)], 0.012, (236, 158, 24))
    elif name == "Epic":
        for i in range(21):
            x = -CLOTH[0] / 2 + CLOTH[0] * i / 20
            ink.line([(x, 0.3), (x, 1.9)], 0.02, (134, 76, 202))
    elif name == "Exotic":                                       # slow waves
        for i in range(9):
            z = 0.45 + i * 0.165
            ink.line([(-CLOTH[0] / 2 + CLOTH[0] * k / 80, z + 0.035 * math.sin(2 * math.pi * 6 * k / 80 + math.pi * i)) for k in range(81)], 0.02, (44, 196, 178))
    elif name == "Ancient":                                      # broad stripes with a tooth edge
        for i in range(10):
            x = -CLOTH[0] / 2 + CLOTH[0] * (i + 0.5) / 10
            ink.poly([(x - 0.04, 0.36), (x + 0.04, 0.36), (x + 0.04, 1.79), (x - 0.04, 1.79)], (222, 98, 26))
    elif name == "Divine":                                       # rays from behind the label
        for i in range(24):
            a = 2 * math.pi * (i + 0.5) / 24
            ink.poly([(0, 1.1), (1.7 * math.cos(a - 0.05), 1.1 + 1.7 * math.sin(a - 0.05)), (1.7 * math.cos(a + 0.05), 1.1 + 1.7 * math.sin(a + 0.05))], (222, 58, 44))
        for z0_, z1_ in ((-0.1, 0.2), (1.95, CLOTH[1] + 0.1)):
            ink.rect(-CLOTH[0], z0_, CLOTH[0], z1_, s["cloth"])
    elif name == "Common":
        for x in (-0.9, 0.9):
            for q in (-0.06, 0, 0.06):
                ink.line([(x + q, 0), (x + q, CLOTH[1])], 0.022 if q else 0.032, (178, 78, 56))
    band(ink, name, 0.29, s)
    band(ink, name, 1.86, s)

    # label: a sewn-on patch with a printed frame
    x0, x1, z0, z1 = -0.69, 0.69, 0.47, 1.765
    paper.rect(x0, z0, x1, z1, 255, 0.09)
    ink.rect(x0, z0, x1, z1, CREAM, 0.09)
    g = 0.082
    ink.rect(x0 + g, z0 + g, x1 - g, z1 - g, s["ink"], 0.05)
    ink.rect(x0 + g + 0.018, z0 + g + 0.018, x1 - g - 0.018, z1 - g - 0.018, CREAM, 0.036)
    m = 0.04
    for a, b in (((x0 + 0.09, z0 + m), (x1 - 0.09, z0 + m)), ((x0 + 0.09, z1 - m), (x1 - 0.09, z1 - m)),
                 ((x0 + m, z0 + 0.09), (x0 + m, z1 - 0.09)), ((x1 - m, z0 + 0.09), (x1 - m, z1 - 0.09))):
        t = dict(s, thread=s["ink"])
        stitches(ink, hi, [a, b], t, w=0.017)
    # The name reads down the label with the rarity in it: RED ROCK'S / LEGENDARY / HARVEST FEAST.
    ART[name](ink, 0.0, 1.362, s)
    big, small = s["name"]
    ink.text(0, 0.997, big, 0.17, s["dark"], 1.08)
    ink.text(0, 0.645, small, 0.15, s["dark"], 1.08)
    up = 0.168
    for q in (-1, 1):                                            # ribbon with the rarity, wider than the label
        tail = [(q * 0.6, 0.545 + up), (q * 0.86, 0.545 + up), (q * 0.795, 0.625 + up), (q * 0.86, 0.705 + up), (q * 0.6, 0.705 + up)]
        ink.poly(tail, mixc(s["ink"], s["dark"], 0.55))
        paper.poly(tail, 190)
        ink.poly([(q * 0.735, 0.57 + up), (q * 0.69, 0.545 + up), (q * 0.69, 0.6 + up)], s["dark"])
    ink.rect(-0.735, 0.57 + up, 0.735, 0.735 + up, s["ink"], 0.012)
    hi.rect(-0.735, 0.53 + up, 0.735, 0.745 + up, 0)
    for z in (0.583, 0.716):
        ink.rect(-0.735, z + up, 0.735, z + up + 0.007, mixc(s["ink"], WHITE, 0.55))
    ink.text(0, 0.6525 + up, name.upper(), 0.135, WHITE, 1.2)

    pm = np.asarray(paper.img, np.float32) / 255
    raised = blur(pm, 0.006) * 0.012 + blur(np.asarray(hi.img, np.float32) / 255, 0.004) * 0.011
    a, _ = finish(ink, raised, s, seed, 1 - 0.72 * (pm > 0.5), creases(pm.shape, *CLOTH, seed, False))
    shade = np.clip(blur(pm, 0.03) - pm, 0, 1) * (pm < 0.3)      # the patch's shadow on the cloth
    return down(a * (1 - 0.35 * shade[..., None]))


def top(name):
    """The strip: cloth below, folded tape with two rows of thread above."""
    s = STYLES[name]
    seed = 100 * list(STYLES).index(name) + 50
    ink, hi, tape = Pen(TOP, fill=s["cloth"]), Pen(TOP, "L"), Pen(TOP, "L")
    w, h = TOP
    if name == "Common":
        for x in (-0.9, 0.9):
            for q in (-0.06, 0, 0.06):
                ink.line([(x + q, 0), (x + q, h)], 0.022 if q else 0.032, (178, 78, 56))
    ink.rect(-w / 2 - 0.01, h - TAPE, w / 2 + 0.01, h + 0.1, s["tape"])
    tape.rect(-w / 2 - 0.01, h - TAPE, w / 2 + 0.01, h + 0.1, 255)
    t = dict(s, thread=s["dark"] if sum(s["tape"]) > 480 else s["thread"])
    for z in (h - TAPE * 0.72, h - TAPE * 0.34):
        stitches(ink, hi, [(-w / 2, z), (w / 2, z)], t, step=0.095, dash=0.062, w=0.022)
    tm = np.asarray(tape.img, np.float32) / 255
    raised = blur(tm, 0.006) * 0.014 + blur(np.asarray(hi.img, np.float32) / 255, 0.004) * 0.012
    a, _ = finish(ink, raised, s, seed, 1 - 0.55 * tm, creases(tm.shape, *TOP, seed, True))
    shade = np.clip(blur(tm, 0.03) - tm, 0, 1) * (tm < 0.3)
    return down(a * (1 - 0.4 * shade[..., None]))


if __name__ == "__main__":
    for n in STYLES:
        Image.fromarray((cloth(n) * 255).astype(np.uint8)).save(os.path.join(sys.argv[1], n + ".png"))
        Image.fromarray((top(n) * 255).astype(np.uint8)).save(os.path.join(sys.argv[1], n + "_top.png"))
