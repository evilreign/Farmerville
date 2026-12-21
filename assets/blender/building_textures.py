"""Painted textures for the Farmerville village buildings.

Run with a Python that has Pillow + numpy (system python3 or /tmp/bvenv):
    python3 assets/blender/building_textures.py
Writes assets/textures/building_*.png:
  building_flowerbox.png  512x512, 4 horizontal strips (512x128) of leafy foliage with blooms,
                          alpha cut-out, horizontally tileable. Used by the "Petals" cards that
                          sit in window boxes and greenhouse pots.
  building_glass.png      256x256 greenhouse glass: pale aqua, soft highlight streaks, alpha ~0.5.
The rest of the building paint (plaster, planks, tiles, thatch, stone...) is a procedural
painterly shader that buildings.py bakes into one texture per mesh object.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from small_textures import OUT, SS, Painter, bleed, finish, jit, mix, radial_flower, stroke  # noqa: E402


def foliage_strip(d, y0, W, H, rng, flowers):
    """One tileable strip: a leafy mound filling the lower part, flowers on top.
    flowers: list of (petal colour triple, centre colour, size scale, petals)."""
    deep, mid, light = (62, 120, 52), (98, 164, 64), (156, 206, 92)

    def wrap(fn, x, *a):
        for ox in (-W, 0, W):
            if -W * 0.2 < x + ox < W * 1.2:
                fn(x + ox, *a)

    # mound silhouette: bumpy top line between 35% and 55% of the strip height
    for layer in range(3):
        n = 260
        for _ in range(n):
            x = rng.uniform(0, W)
            top = H * (0.42 + 0.1 * math.sin(x / W * 2 * math.pi * 3 + layer) + rng.uniform(-0.05, 0.05))
            y = y0 + rng.uniform(top, H * 0.98)
            t = (y - y0) / H
            c = mix(mix(light, mid, min(1, t * 1.4)), deep, max(0, t - 0.5) * 1.6)
            c = jit(mix(c, deep, 0.25 * (2 - layer) / 2), rng, 10)
            L = H * rng.uniform(0.16, 0.3)
            ang = -math.pi / 2 + rng.gauss(0, 0.7)
            wrap(lambda xx, yy, LL, aa, cc: stroke(d, xx, yy, LL, LL * 0.42, aa, cc, 255), x, y, L, ang, c)
    # flowers
    for k in range(int(W / (H * 0.22))):
        x = (k + rng.uniform(0.1, 0.9)) * H * 0.22
        y = y0 + H * rng.uniform(0.2, 0.55)
        cols, cc, sc, npet = rng.choice(flowers)
        R = H * 0.17 * sc * rng.uniform(0.85, 1.15)
        wrap(lambda xx: radial_flower(d, xx, y, R, npet, R * 0.85, R * 0.55, cols, cc, R * 0.25, rng), x)
    # a few light leaf highlights over everything
    for _ in range(60):
        x = rng.uniform(0, W)
        y = y0 + H * rng.uniform(0.45, 0.9)
        wrap(lambda xx: stroke(d, xx, y, H * 0.14, H * 0.05, -math.pi / 2 + rng.gauss(0, 0.6),
                               jit(light, rng, 10), 150), x)


def flowerbox_texture(size=512, seed=61):
    rng = random.Random(seed)
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = Painter(img)
    H = S // 4
    red = ((240, 80, 70), (214, 48, 56), (255, 170, 150))
    pink = ((250, 160, 190), (232, 110, 160), (255, 220, 235))
    white = ((255, 255, 250), (240, 240, 232), (255, 255, 255))
    yellow = ((255, 220, 90), (246, 184, 40), (255, 240, 170))
    blue = ((150, 170, 255), (104, 120, 230), (210, 220, 255))
    lav = ((200, 170, 240), (160, 120, 220), (230, 210, 255))
    strips = [
        [(red, (250, 210, 90), 1.0, 6), (red, (250, 210, 90), 0.8, 6), (white, (250, 200, 60), 0.7, 9)],
        [(pink, (250, 220, 120), 1.0, 6), (white, (250, 200, 60), 0.75, 9), (lav, (250, 230, 150), 0.7, 5)],
        [(yellow, (180, 100, 40), 1.0, 9), (white, (250, 200, 60), 0.8, 9), (blue, (250, 230, 150), 0.65, 5)],
        [(red, (250, 210, 90), 0.9, 6), (yellow, (180, 100, 40), 0.8, 9), (pink, (250, 220, 120), 0.8, 6),
         (blue, (250, 230, 150), 0.6, 5)],
    ]
    for i, fl in enumerate(strips):
        strip = Image.new("RGBA", (S, H), (0, 0, 0, 0))
        foliage_strip(Painter(strip), 0, S, H, rng, fl)
        img.paste(strip, (0, i * H), strip)
    img = finish(img, size, blur=0.5)
    img = bleed(img)
    img.save(os.path.join(OUT, "building_flowerbox.png"))


def glass_texture(size=256, seed=71):
    rng = random.Random(seed)
    S = size * SS
    yy, xx = np.mgrid[0:S, 0:S] / (S - 1)
    t = np.clip(yy, 0, 1)
    top = np.array([214, 240, 240], np.float32)
    bot = np.array([168, 212, 214], np.float32)
    rgb = top * (1 - t[..., None]) + bot * t[..., None]
    a = np.full((S, S, 1), 120, np.float32)
    img = Image.fromarray(np.concatenate([rgb, a], -1).astype(np.uint8), "RGBA")
    d = Painter(img)
    for _ in range(10):
        x = rng.uniform(0.0, 1.0) * S
        stroke(d, x, S * rng.uniform(0.3, 0.7), S * rng.uniform(0.4, 0.8), S * 0.06, math.pi / 2 + 0.6,
               (250, 255, 255), 70)
    img = finish(img, size, blur=1.2)
    img.save(os.path.join(OUT, "building_glass.png"))


if __name__ == "__main__":
    flowerbox_texture()
    glass_texture()
    print("building textures written to", OUT)
