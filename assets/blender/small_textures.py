"""Painted textures for the small Farmerville assets (flowers, grass tufts, rocks, lamps).

Run with a Python that has Pillow + numpy (system python3):
    python3 assets/blender/small_textures.py
Writes assets/textures/small_*.png. Everything is painted procedurally with soft,
semi-transparent brush strokes to match the painterly reference look.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "textures"))
os.makedirs(OUT, exist_ok=True)

SS = 2  # supersampling factor


def clamp(v):
    return max(0, min(255, int(round(v))))


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def jit(c, rng, amt=10):
    return tuple(clamp(v + rng.uniform(-amt, amt)) for v in c)


class Painter:
    """ImageDraw-like painter that composites shapes with correct "over" blending
    (PIL's RGBA draw lowers the destination alpha for translucent fills)."""

    def __init__(self, img):
        self.img = img

    def _apply(self, bbox, fill, drawfn):
        x0, y0, x1, y1 = [int(math.floor(bbox[0])) - 2, int(math.floor(bbox[1])) - 2,
                          int(math.ceil(bbox[2])) + 2, int(math.ceil(bbox[3])) + 2]
        W, H = self.img.size
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(W, x1), min(H, y1)
        if x1 <= x0 or y1 <= y0:
            return
        a = fill[3] if len(fill) > 3 else 255
        mask = Image.new("L", (x1 - x0, y1 - y0), 0)
        md = ImageDraw.Draw(mask)
        drawfn(md, x0, y0, 255 if a == 0 else a)
        if a == 0:
            self.img.paste((0, 0, 0, 0), (x0, y0, x1, y1), mask)
        else:
            self.img.paste(tuple(fill[:3]) + (255,), (x0, y0, x1, y1), mask)

    def polygon(self, pts, fill):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._apply((min(xs), min(ys), max(xs), max(ys)), fill,
                    lambda md, ox, oy, v: md.polygon([(x - ox, y - oy) for x, y in pts], fill=v))

    def ellipse(self, box, fill):
        self._apply(box, fill, lambda md, ox, oy, v: md.ellipse([box[0] - ox, box[1] - oy, box[2] - ox, box[3] - oy], fill=v))

    def rectangle(self, box, fill):
        self._apply(box, fill, lambda md, ox, oy, v: md.rectangle([box[0] - ox, box[1] - oy, box[2] - ox, box[3] - oy], fill=v))

    def line(self, pts, fill, width=1):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        w = width
        self._apply((min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w), fill,
                    lambda md, ox, oy, v: md.line([(x - ox, y - oy) for x, y in pts], fill=v, width=w))


def stroke(draw, cx, cy, length, width, ang, col, alpha):
    """A soft leaf-shaped brush dab (pointed ellipse) as a polygon."""
    pts = []
    n = 14
    ca, sa = math.cos(ang), math.sin(ang)
    for i in range(n + 1):
        t = i / n
        x = (t - 0.5) * length
        w = math.sin(t * math.pi) ** 0.8 * width * 0.5
        pts.append((x, w))
    for i in range(n, -1, -1):
        t = i / n
        x = (t - 0.5) * length
        w = math.sin(t * math.pi) ** 0.8 * width * 0.5
        pts.append((x, -w))
    poly = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    draw.polygon(poly, fill=col + (clamp(alpha),))


def _blur(a, r):
    """Cheap separable box blur on a float array (H, W, C), wrapping edges."""
    out = a.copy()
    for axis in (0, 1):
        acc = np.zeros_like(out)
        for k in range(-r, r + 1):
            acc += np.roll(out, k, axis=axis)
        out = acc / (2 * r + 1)
    return out


def bleed(img, passes=12):
    """Fill RGB of transparent pixels with nearby colours (no dark mip halos)."""
    arr = np.asarray(img).astype(np.float32)
    rgb = arr[..., :3]
    known = (arr[..., 3:4] > 4).astype(np.float32)
    fill_rgb = rgb * known
    w = known.copy()
    for i in range(passes):
        r = 2 ** min(i, 6)
        b_rgb = _blur(fill_rgb, r)
        b_w = _blur(w, r)
        cand = b_rgb / np.maximum(b_w, 1e-6)
        upd = (w[..., 0] < 0.999) & (b_w[..., 0] > 1e-4)
        fill_rgb[upd] = cand[upd]
        w[upd] = 1.0
    mean = (rgb * known).sum((0, 1)) / max(known.sum(), 1)
    fill_rgb[w[..., 0] < 0.5] = mean
    out = np.where(known > 0, rgb, fill_rgb)
    res = np.concatenate([out, arr[..., 3:4]], axis=-1).clip(0, 255).astype(np.uint8)
    return Image.fromarray(res, "RGBA")


def finish(layer, size, blur=0.8):
    """Downsample a supersampled layer with a slight blur for painterly softness."""
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur * SS))
    return layer.resize((size, size), Image.LANCZOS)


# ----------------------------------------------------------------------------
# Brush noise (tileable greyscale), used by the Blender bake shaders
# ----------------------------------------------------------------------------

def brush_noise(size=512, seed=3):
    rng = random.Random(seed)
    S = size * SS
    img = Image.new("RGBA", (S, S), (128, 128, 128, 255))
    d = Painter(img)
    for _ in range(2600):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        L = rng.uniform(0.04, 0.12) * S
        W = L * rng.uniform(0.25, 0.45)
        ang = rng.gauss(0.6, 0.5)
        v = clamp(128 + rng.gauss(0, 55))
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                if -L < x + ox < S + L and -L < y + oy < S + L:
                    stroke(d, x + ox, y + oy, L, W, ang, (v, v, v), rng.uniform(40, 90))
    img = img.convert("L").filter(ImageFilter.GaussianBlur(1.2 * SS))
    img = img.resize((size, size), Image.LANCZOS)
    img.save(os.path.join(OUT, "small_brush.png"))


# ----------------------------------------------------------------------------
# Grass tuft cards: 2 cells side by side (A: soft dense tuft, B: taller wispy)
# ----------------------------------------------------------------------------

def blade(d, x0, y0, height, width, lean, curl, cols, alpha=255):
    base, mid, tip = cols
    n = 18
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        x = x0 + lean * t * height + curl * height * t * t
        y = y0 - height * t
        w = width * (1 - t) ** 0.9 * 0.5 + 0.4
        # direction for normal offset
        dx = lean * height + 2 * curl * height * t
        dy = -height
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    # draw as segments to get a gradient
    for i in range(n):
        t = (i + 0.5) / n
        c = mix(base, mid, min(1, t * 1.8)) if t < 0.55 else mix(mid, tip, (t - 0.55) / 0.45)
        poly = [left[i], left[i + 1], right[i + 1], right[i]]
        d.polygon(poly, fill=c + (alpha,))
    # soft highlight stroke along one side
    for i in range(2, n - 1):
        t = i / n
        c = mix(mid, (205, 235, 140), t)
        d.line([left[i], left[i + 1]], fill=c + (120,), width=max(1, int(width * 0.18)))


def grass_texture(size=512, seed=11):
    rng = random.Random(seed)
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = Painter(img)
    half = S // 2
    base = (84, 148, 56)
    mid = (122, 190, 72)
    tip = (190, 228, 110)
    for cell in range(2):
        cx0 = cell * half
        nbl = 34 if cell == 0 else 26
        blades = []
        for _ in range(nbl):
            x = cx0 + half * 0.5 + rng.gauss(0, half * 0.13)
            x = min(max(x, cx0 + half * 0.14), cx0 + half * 0.86)
            off = (x - (cx0 + half * 0.5)) / (half * 0.5)
            if cell == 0:
                h = S * rng.uniform(0.42, 0.85) * (1 - 0.45 * abs(off))
                w = half * rng.uniform(0.075, 0.11)
            else:
                h = S * rng.uniform(0.6, 0.97) * (1 - 0.35 * abs(off))
                w = half * rng.uniform(0.05, 0.075)
            lean = off * rng.uniform(0.15, 0.45) + rng.gauss(0, 0.06)
            curl = off * rng.uniform(0.0, 0.25)
            blades.append((h, x, lean, curl, w))
        blades.sort(key=lambda b: -b[0])  # tall ones behind
        for h, x, lean, curl, w in blades:
            shade = rng.uniform(-1, 1)
            cols = (jit(base, rng, 8), jit(mix(mid, tip, 0.15 * shade + 0.1), rng, 10), jit(tip, rng, 12))
            blade(d, x, S - 1, h, w, lean, curl, cols)
    img = finish(img, size, blur=0.9)
    img = bleed(img)
    img.save(os.path.join(OUT, "small_grass.png"))


# ----------------------------------------------------------------------------
# Petal atlas (1024, 4x4 cells of 256)
# ----------------------------------------------------------------------------

CELL = 256


def radial_flower(d, cx, cy, R, npet, petal_len, petal_w, cols, center_col, center_r, rng,
                  layers=1, notch=False, center_dots=None):
    """Top-view flower: petals radiating around a centre."""
    inner, outer, edge = cols
    for layer in range(layers):
        off = rng.uniform(0, math.pi) + layer * math.pi / npet
        lr = 1.0 - layer * 0.22
        for i in range(npet):
            a = off + i * 2 * math.pi / npet + rng.gauss(0, 0.08)
            L = petal_len * lr * rng.uniform(0.88, 1.05)
            W = petal_w * lr * rng.uniform(0.9, 1.1)
            # petal built from several overlapping dabs: inner->outer gradient
            for k in range(6):
                t = k / 5
                c = mix(inner, outer, t)
                px = cx + math.cos(a) * (center_r * 0.6 + L * (0.3 + 0.4 * t))
                py = cy + math.sin(a) * (center_r * 0.6 + L * (0.3 + 0.4 * t))
                stroke(d, px, py, L * (0.9 - 0.45 * t), W * (1.0 - 0.15 * t), a, jit(c, rng, 6), 255)
            # light edge stroke
            px = cx + math.cos(a + 0.05) * (center_r + L * 0.62)
            py = cy + math.sin(a + 0.05) * (center_r + L * 0.62)
            stroke(d, px, py, L * 0.55, W * 0.35, a, edge, 110)
            if notch:
                tx = cx + math.cos(a) * (center_r * 0.6 + L * 1.02)
                ty = cy + math.sin(a) * (center_r * 0.6 + L * 1.02)
                d.ellipse([tx - W * 0.13, ty - W * 0.13, tx + W * 0.13, ty + W * 0.13], fill=(0, 0, 0, 0))
    if center_col:
        d.ellipse([cx - center_r, cy - center_r, cx + center_r, cy + center_r], fill=center_col + (255,))
        hl = mix(center_col, (255, 250, 200), 0.45)
        d.ellipse([cx - center_r * 0.6, cy - center_r * 0.75, cx + center_r * 0.25, cy + center_r * 0.1], fill=hl + (140,))
        if center_dots:
            for _ in range(int(center_r * 0.7)):
                rr = center_r * math.sqrt(rng.random()) * 0.85
                aa = rng.uniform(0, 2 * math.pi)
                x, y = cx + math.cos(aa) * rr, cy + math.sin(aa) * rr
                s = center_r * 0.09
                d.ellipse([x - s, y - s, x + s, y + s], fill=jit(center_dots, rng, 15) + (200,))


def petal_shape(d, x0, y0, w, h, bottom_col, top_col, edge_col, rng):
    """Single side-view petal (rounded tip, narrow base) filling a cell: for tulip petals.
    Painted on its own layer, clipped to the petal outline, then composited."""
    W, H = int(w), int(h)
    pts = []
    n = 24
    for i in range(n + 1):  # right edge bottom -> top
        t = i / n
        hw = 0.5 * (0.32 + 0.68 * math.sin(min(1.0, t * 1.25) * math.pi / 2) ** 0.8)
        if t > 0.8:  # round the tip
            k = (t - 0.8) / 0.2
            hw *= math.sqrt(max(0.0, 1 - k * k))
        pts.append((W / 2 + hw * W, H * (1 - t)))
    pts += [(W - x, y) for x, y in reversed(pts)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    yy = np.linspace(0, 1, H)[:, None, None]  # 0 = top
    t = np.clip((1 - yy) * 1.3, 0, 1)
    grad = np.array(bottom_col, np.float32) * (1 - t) + np.array(top_col, np.float32) * t
    grad = np.broadcast_to(grad, (H, W, 3)).astype(np.uint8)
    layer = Image.fromarray(np.concatenate([grad, np.full((H, W, 1), 255, np.uint8)], -1), "RGBA")
    lp = Painter(layer)
    for _ in range(30):
        stroke(lp, W * rng.uniform(0.15, 0.85), H * rng.uniform(0.1, 0.85), H * rng.uniform(0.2, 0.4), W * 0.07,
               math.pi / 2 + rng.gauss(0, 0.12), edge_col, 60)
    for _ in range(10):
        stroke(lp, W * rng.uniform(0.3, 0.7), H * rng.uniform(0.65, 0.95), H * 0.25, W * 0.08, math.pi / 2,
               mix(bottom_col, (70, 110, 50), 0.35), 70)
    layer.putalpha(mask)
    d.img.alpha_composite(layer, (int(x0), int(y0)))


def solid_cell(d, x0, y0, s, c1, c2, rng, strokes=(240, 240, 255)):
    """Fully opaque gradient cell (used by bell geometry)."""
    for k in range(32):
        t = k / 31
        d.rectangle([x0, y0 + s * t, x0 + s, y0 + s * (t + 1 / 31) + 1], fill=mix(c1, c2, t) + (255,))
    for _ in range(60):
        stroke(d, x0 + rng.uniform(0, s), y0 + rng.uniform(0, s), s * 0.3, s * 0.06, math.pi / 2 + rng.gauss(0, 0.2),
               jit(mix(c1, strokes, 0.35), rng, 10), 70)


def lavender_spike(d, x0, y0, s, rng):
    cx = x0 + s / 2
    stem = (96, 140, 70)
    d.line([(cx, y0 + s), (cx, y0 + s * 0.08)], fill=stem + (255,), width=int(s * 0.035))
    purples = [(146, 118, 206), (168, 140, 222), (192, 170, 236), (132, 106, 192)]
    for i in range(16):
        t = i / 15
        y = y0 + s * (0.1 + 0.6 * t)
        rad = s * (0.07 + 0.06 * math.sin(t * math.pi * 0.9))
        for k in range(5):
            side = rng.choice((-1, 1))
            x = cx + side * rng.uniform(0.0, rad)
            c = jit(rng.choice(purples), rng, 10)
            c = mix(c, (200, 185, 240), (1 - t) * 0.3)
            stroke(d, x, y + rng.uniform(-3, 3), s * 0.075, s * 0.05, math.pi / 2 + side * 0.5, c, 255)
    # top bud
    d.ellipse([cx - s * 0.03, y0 + s * 0.05, cx + s * 0.03, y0 + s * 0.12], fill=(170, 150, 220, 255))


def cluster_flower(d, cx, cy, R, rng):
    """Yarrow-like cluster of tiny white florets (top view)."""
    for _ in range(70):
        rr = R * math.sqrt(rng.random())
        a = rng.uniform(0, 2 * math.pi)
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        s = R * rng.uniform(0.09, 0.15)
        c = jit((246, 242, 228), rng, 8)
        d.ellipse([x - s, y - s, x + s, y + s], fill=c + (255,))
        d.ellipse([x - s * 0.3, y - s * 0.3, x + s * 0.3, y + s * 0.3], fill=(236, 214, 150, 255))


def petal_atlas(size=1024, seed=21):
    rng = random.Random(seed)
    S = size * SS
    C = S // 4
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = Painter(img)

    def cc(col, row):
        return col * C + C / 2, row * C + C / 2

    R = C * 0.46
    # (0,0) daisy
    x, y = cc(0, 0)
    radial_flower(d, x, y, R, 17, R * 0.62, R * 0.2, ((236, 232, 220), (255, 255, 252), (255, 255, 255)),
                  (246, 196, 60), R * 0.24, rng, center_dots=(214, 140, 40))
    # (1,0) poppy
    x, y = cc(1, 0)
    radial_flower(d, x, y, R, 5, R * 0.58, R * 0.78, ((200, 34, 34), (232, 58, 44), (255, 120, 90)),
                  (60, 50, 60), R * 0.16, rng, layers=2, center_dots=(30, 26, 40))
    # (2,0) pink cosmos
    x, y = cc(2, 0)
    radial_flower(d, x, y, R, 8, R * 0.6, R * 0.38, ((222, 120, 160), (246, 186, 206), (255, 225, 235)),
                  (248, 204, 70), R * 0.18, rng, notch=True, center_dots=(220, 150, 40))
    # (3,0) buttercup
    x, y = cc(3, 0)
    radial_flower(d, x, y, R * 0.8, 5, R * 0.46, R * 0.62, ((236, 186, 30), (255, 222, 70), (255, 245, 170)),
                  (200, 200, 70), R * 0.14, rng, center_dots=(150, 150, 40))
    # (0,1) lavender spike (card)
    lavender_spike(d, 0, C, C, rng)
    # (1,1) tulip petal red-pink
    petal_shape(d, C + C * 0.08, C + C * 0.04, C * 0.84, C * 0.92, (238, 200, 90), (226, 70, 96), (255, 150, 170), rng)
    # (2,1) tulip petal yellow-orange
    petal_shape(d, 2 * C + C * 0.08, C + C * 0.04, C * 0.84, C * 0.92, (230, 210, 90), (250, 160, 50), (255, 220, 140), rng)
    # (3,1) bluebell solid
    solid_cell(d, 3 * C, C, C, (176, 184, 248), (120, 132, 226), rng)
    # (0,2) cornflower
    x, y = cc(0, 2)
    radial_flower(d, x, y, R, 11, R * 0.55, R * 0.3, ((70, 100, 210), (100, 146, 236), (170, 200, 255)),
                  (60, 60, 140), R * 0.2, rng, notch=True, center_dots=(40, 40, 110))
    # (1,2) tulip petal purple
    petal_shape(d, C + C * 0.08, 2 * C + C * 0.04, C * 0.84, C * 0.92, (220, 200, 120), (156, 96, 196), (210, 170, 240), rng)
    # (2,2) yarrow cluster
    x, y = cc(2, 2)
    cluster_flower(d, x, y, R * 0.9, rng)
    # (3,2) marigold orange
    x, y = cc(3, 2)
    radial_flower(d, x, y, R, 14, R * 0.55, R * 0.32, ((226, 110, 30), (248, 160, 48), (255, 210, 120)),
                  (180, 80, 30), R * 0.22, rng, layers=2, center_dots=(120, 60, 20))
    # (0,3) tulip petal white-pink
    petal_shape(d, 0 + C * 0.08, 3 * C + C * 0.04, C * 0.84, C * 0.92, (220, 226, 150), (252, 236, 236), (246, 186, 206), rng)

    img = finish(img, size, blur=0.6)
    img = bleed(img)
    img.save(os.path.join(OUT, "small_petals.png"))


# ----------------------------------------------------------------------------
# Stem + leaf texture (opaque): left half stem gradient, right half leaf
# ----------------------------------------------------------------------------

def foliage_texture(size=256, seed=31):
    rng = random.Random(seed)
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 255))
    d = Painter(img)
    deep, mid, light = (76, 138, 56), (110, 176, 66), (160, 212, 90)
    # v = 0 at bottom of image (Blender UV), so paint bottom deep -> top light
    for k in range(64):
        t = k / 63  # 0 = top row of image
        c = mix(light, deep, t ** 0.9)
        d.rectangle([0, S * t, S, S * (t + 1 / 63) + 2], fill=c + (255,))
    # stem half: vertical strokes
    for _ in range(140):
        x = rng.uniform(0, S / 2)
        y = rng.uniform(0, S)
        t = y / S
        c = jit(mix(mix(light, deep, t), (190, 225, 120), 0.25), rng, 12)
        stroke(d, x, y, S * 0.18, S * 0.03, math.pi / 2, c, 70)
    # leaf half: diagonal vein strokes + midrib
    for _ in range(220):
        x = rng.uniform(S / 2, S)
        y = rng.uniform(0, S)
        t = y / S
        side = 1 if x > S * 0.75 else -1
        c = jit(mix(mix(light, deep, t), (180, 220, 110) if rng.random() < 0.5 else (60, 110, 50), 0.3), rng, 10)
        stroke(d, x, y, S * 0.12, S * 0.035, -math.pi / 2 + side * 0.9, c, 80)
    d.line([(S * 0.75, 0), (S * 0.75, S)], fill=(190, 228, 130, 150), width=int(S * 0.02))
    img = finish(img, size, blur=0.7).convert("RGB")
    img.save(os.path.join(OUT, "small_foliage.png"))


# ----------------------------------------------------------------------------
# Lantern glass: warm cream glow, alpha ~0.6 (=> Roblox Transparency ~0.4)
# ----------------------------------------------------------------------------

def glass_texture(size=128, seed=41):
    rng = random.Random(seed)
    S = size * SS
    yy, xx = np.mgrid[0:S, 0:S] / (S - 1)
    r = np.sqrt((xx - 0.5) ** 2 + ((yy - 0.55) * 1.1) ** 2)
    t = np.clip(r / 0.7, 0, 1)
    inner = np.array([255, 240, 196], np.float32)
    outer = np.array([244, 178, 96], np.float32)
    rgb = inner * (1 - t[..., None]) + outer * t[..., None]
    a = np.full((S, S, 1), 165, np.float32)
    img = Image.fromarray(np.concatenate([rgb, a], -1).astype(np.uint8), "RGBA")
    d = Painter(img)
    for _ in range(6):
        x = rng.uniform(0.15, 0.5) * S
        stroke(d, x, S * rng.uniform(0.3, 0.7), S * 0.6, S * 0.05, math.pi / 2 + 0.25, (255, 252, 236), 60)
    img = finish(img, size, blur=1.0)
    img.save(os.path.join(OUT, "small_glass.png"))


# ----------------------------------------------------------------------------
# Preview-only ground (not shipped in any .glb)
# ----------------------------------------------------------------------------

def preview_ground(size=1024, seed=51):
    rng = random.Random(seed)
    S = size
    img = Image.new("RGBA", (S, S), (112, 180, 70, 255))
    d = Painter(img)
    cols = [(96, 166, 60), (126, 192, 74), (140, 200, 82), (104, 172, 64), (150, 206, 90)]
    for _ in range(5000):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        stroke(d, x, y, S * rng.uniform(0.02, 0.06), S * 0.012, rng.gauss(0.4, 0.6), jit(rng.choice(cols), rng, 8), 60)
    img = img.filter(ImageFilter.GaussianBlur(1.5)).convert("RGB")
    img.save(os.path.join(OUT, "small_preview_ground.png"))


if __name__ == "__main__":
    brush_noise()
    grass_texture()
    petal_atlas()
    foliage_texture()
    glass_texture()
    preview_ground()
    print("textures written to", OUT)
