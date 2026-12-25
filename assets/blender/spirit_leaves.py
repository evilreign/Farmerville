"""Paints the leaf and blossom pictures of the spirit tree: colour with cut-out edges, and how much each petal glows.

2048 x 1024. On the left four clumps of 512 (light, middle, deep, a loose spray), on the right four hanging strands of
256 x 1024. In the glow picture white shines most; the game multiplies it by the colour.
"""
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SS = 2          # drawn this much larger, then scaled down


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def tone(stops, t):
    t = min(max(t, 0), 1) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    return mix(stops[i], stops[i + 1], t - i)


def ink(c):
    return tuple(int(min(max(v, 0), 255)) for v in c)


class Sheet:
    def __init__(self, w, h):
        self.size = (w * SS, h * SS)
        self.colour = Image.new("RGBA", self.size, (0, 0, 0, 0))
        self.glow = Image.new("L", self.size, 0)
        self.c, self.g = ImageDraw.Draw(self.colour), ImageDraw.Draw(self.glow)

    def poly(self, pts, c, g):
        pts = [(x * SS, y * SS) for x, y in pts]
        self.c.polygon(pts, fill=(*ink(c), 255))
        self.g.polygon(pts, fill=int(min(max(g, 0), 1) * 255))

    def line(self, pts, c, g, w):
        pts = [(x * SS, y * SS) for x, y in pts]
        self.c.line(pts, fill=(*ink(c), 255), width=max(1, int(w * SS)))
        self.g.line(pts, fill=int(min(max(g, 0), 1) * 255), width=max(1, int(w * SS)))

    def petal(self, x, y, ang, L, W, c, g, tip=1.35, point=0.0, vein=True):
        """A petal or leaf, lit on one half, with a dark rim, a pale vein and a tip that glows more than its foot."""
        ca, sa = math.cos(ang), math.sin(ang)
        at = lambda u, v: (x + u * ca - v * sa, y + u * sa + v * ca)
        n = 8
        prof = [math.sin(math.pi * (i / n) ** (0.75 if point else 0.62)) ** (0.9 if point else 0.62) * W / 2 for i in range(n + 1)]
        up = [at(L * i / n, -prof[i]) for i in range(n + 1)]
        lo = [at(L * i / n, prof[i]) for i in range(n + 1)]
        grow = 1.0 + 1.6 / max(W, 4)
        rim = [at(L * i / n * (1 + 0.5 / L) - 0.4, -prof[i] * grow - 0.5) for i in range(n + 1)] + [at(L * i / n * (1 + 0.5 / L), prof[i] * grow + 0.5) for i in range(n, -1, -1)]
        self.poly(rim, mix(c, (18, 10, 40), 0.5), g * 0.35)
        mid = [at(L * i / n, 0) for i in range(n + 1)]
        lit, dim = (up, lo) if up[4][1] < lo[4][1] else (lo, up)
        self.poly(lit + mid[::-1], mix(c, (255, 255, 255), 0.14), g)
        self.poly(dim + mid[::-1], mix(c, (18, 10, 60), 0.12), g * 0.8)
        # lighter towards the tip
        k = 5
        self.poly([up[i] for i in range(k, n + 1)] + [lo[i] for i in range(n, k - 1, -1)], mix(c, (255, 255, 255), 0.26), g * tip)
        if vein and W > 5:
            self.line(mid[1:n], mix(c, (255, 255, 255), 0.42), g * 1.2, 0.7)

    def flower(self, x, y, r, c, heart, g, rng, petals=5):
        a0 = rng.uniform(0, 6.28)
        sq = rng.uniform(0.62, 1.0)
        for i in range(petals):
            a = a0 + math.tau * i / petals
            self.petal(x, y, math.atan2(math.sin(a) * sq, math.cos(a)), r * (sq + (1 - sq) * abs(math.cos(a))), r * 0.95, mix(c, (255, 255, 255), rng.uniform(0, 0.12)), g, vein=False)
        q = r * 0.2
        self.poly([(x + q * math.cos(k), y + q * math.sin(k)) for k in (0, 0.8, 1.6, 2.4, 3.1, 3.9, 4.7, 5.5)], heart, 1)

    def done(self):
        w, h = self.size[0] // SS, self.size[1] // SS
        a = self.colour.getchannel("A")
        # colour carried out past the edges, so no dark line shows round the cut-outs
        rgb = self.colour.convert("RGB")
        small = rgb.resize((w, h), Image.LANCZOS)
        alpha = a.resize((w, h), Image.LANCZOS)
        fill = np.asarray(rgb.resize((w, h), Image.BOX), np.float32)
        weight = np.asarray(a.resize((w, h), Image.BOX), np.float32) / 255
        out = np.where(weight[..., None] > 0.03, fill / np.maximum(weight[..., None], 0.03), 0)
        have = weight > 0.03
        for radius in (2, 6, 16, 50):
            m = Image.fromarray((have * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(radius))
            k = np.asarray(m, np.float32) / 255
            soft = np.stack([np.asarray(Image.fromarray(np.clip(out[..., i] * have, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(radius)), np.float32) for i in range(3)], -1) / np.maximum(k, 1e-3)[..., None]
            new = ~have & (k > 0.004)
            out[new] = soft[new]
            have |= new
        img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
        img.putalpha(alpha)
        return img, self.glow.resize((w, h), Image.LANCZOS)


def clump(kind, pal, heart, seed, depth, spread=1.0):
    """A handful of twigs seen from outside. depth 0 is the lit outer layer, 1 the deep one."""
    rng = random.Random(seed)
    s = Sheet(512, 512)
    R = 236 * spread
    twigs = []
    for i in range(11):
        a = math.tau * i / 11 + rng.uniform(-0.2, 0.2)
        L = R * rng.uniform(0.75, 0.95)
        pts = [(256 + L * f * math.cos(a + 0.35 * f * f), 256 + L * f * math.sin(a + 0.35 * f * f)) for f in (0, 0.25, 0.5, 0.75, 1)]
        s.line(pts, (44, 30, 52), 0, 3)
        twigs.append(a)
    layers = 3
    count = {"blossom": 95, "leaf": 85, "cherry": 60}[kind]
    for layer in range(layers):
        t0 = layer / (layers - 1)
        for i in range(int(count * (1 if spread == 1 else 0.6))):
            r = R * math.sqrt(rng.uniform(0, 1)) * (1 - 0.1 * layer) * 0.92
            a = rng.uniform(0, math.tau)
            r *= 0.86 + 0.14 * math.sin(a * 5 + seed)
            x, y = 256 + r * math.cos(a), 256 + r * math.sin(a)
            lightness = 0.1 + 0.62 * t0 + 0.2 * (256 - y) / 256 + rng.uniform(-0.1, 0.16) - 0.55 * depth
            c = tone(pal, lightness)
            g = max(0.04, (0.1 + 0.5 * t0 + rng.uniform(-0.1, 0.15)) * (1 - 0.6 * depth))
            if rng.random() < 0.05 * (1 - depth):
                g, c = 1, mix(c, (255, 255, 255), 0.3)
            if kind == "leaf":
                s.petal(x, y, a + rng.uniform(-0.9, 0.9) + 0.3, rng.uniform(46, 70), rng.uniform(22, 31), c, g, point=1)
            elif kind == "cherry":
                if layer == 0 or rng.random() < 0.12:
                    s.petal(x, y, a + rng.uniform(-0.9, 0.9), rng.uniform(34, 50), rng.uniform(15, 21), tone(pal, lightness * 0.6), g * 0.5, point=1)
                else:
                    s.flower(x, y, rng.uniform(20, 29), c, heart, g, rng)
            else:
                if layer == 0 or rng.random() < 0.15:
                    s.petal(x, y, a + rng.uniform(-0.8, 0.8), rng.uniform(44, 62), rng.uniform(13, 19), tone(pal, lightness * 0.7), g * 0.5, point=1)
                else:
                    s.flower(x, y, rng.uniform(17, 26), c, heart, g, rng, 4)
    return s.done()


def strand(kind, pal, heart, seed):
    """What hangs: thick at the top, a point at the bottom, brightest at its end."""
    rng = random.Random(seed)
    s = Sheet(256, 1024)
    bend = [rng.uniform(-14, 14) for _ in range(6)]
    mid = lambda f: 128 + sum(b * math.sin(math.pi * (k + 1) * f) / (k + 1) for k, b in enumerate(bend))
    s.line([(mid(f / 20), 1010 * f / 20) for f in range(21)], (52, 38, 66), 0.1, 3)
    n = {"blossom": 330, "leaf": 64, "cherry": 150}[kind]
    for i in range(n):
        f = (i + rng.random()) / n
        t = i / n
        wide = {"blossom": 96 * (1 - t) ** 0.62 + 7, "leaf": 40, "cherry": 60 * (1 - t) ** 0.5 + 6}[kind]
        side = rng.uniform(-1, 1)
        x, y = mid(f) + side * wide, 14 + 975 * f
        depth = rng.random()
        c = tone(pal, 0.12 + 0.55 * t + 0.35 * depth)
        g = 0.12 + 0.5 * t * t + 0.3 * depth * t + (0.5 if rng.random() < 0.05 else 0)
        if kind == "blossom":
            a = math.pi / 2 + side * 0.9 + rng.uniform(-0.3, 0.3)
            q = rng.uniform(19, 27) * (1 - 0.45 * t)
            s.petal(x, y, a - 0.5, q, q * 0.8, c, g, vein=False)
            s.petal(x, y, a + 0.5, q, q * 0.8, c, g, vein=False)
            s.petal(x, y, a, q * 0.8, q * 0.6, mix(c, (255, 255, 255), 0.35), g * 1.3, vein=False)
        elif kind == "leaf":
            a = math.pi / 2 + (1 if side > 0 else -1) * rng.uniform(0.45, 0.95)
            s.petal(mid(f), y, a, rng.uniform(52, 74) * (1 - 0.35 * t), rng.uniform(19, 26), c, g, point=1)
        else:
            if rng.random() < 0.25:
                s.petal(x, y, math.pi / 2 + side, 36, 14, tone(pal, 0.2), g * 0.4, point=1)
            s.flower(x, y, rng.uniform(17, 25) * (1 - 0.35 * t), c, heart, g, rng)
    return s.done()


def sheet(look, path):
    """Paints both pictures. Returns their paths."""
    kind, heart = look["kind"], look["heart"]
    colour, glow = Image.new("RGBA", (2048, 1024)), Image.new("L", (2048, 1024))
    parts = [((0, 0), clump(kind, look["clump"], heart, 1, 0)), ((512, 0), clump(kind, look["clump"], heart, 2, 0.45)),
             ((0, 512), clump(kind, look["clump"], heart, 3, 1)), ((512, 512), clump(kind, look["clump"], heart, 4, 0.1, 0.9))]
    parts += [((1024 + 256 * i, 0), strand(kind, look["strand"], heart, 10 + i)) for i in range(4)]
    for at, (c, g) in parts:
        colour.paste(c, at)
        glow.paste(g, at)
    colour.save(path + "_leaves.png")
    glow.save(path + "_leaves_glow.png")
    return path + "_leaves.png", path + "_leaves_glow.png"


# where the pictures are, as (u0, v0, u1, v1) with v up
CLUMPS = [(0, 0.5, 0.25, 1), (0.25, 0.5, 0.5, 1), (0, 0, 0.25, 0.5), (0.25, 0, 0.5, 0.5)]
STRANDS = [(0.5 + 0.125 * i, 0, 0.625 + 0.125 * i, 1) for i in range(4)]
