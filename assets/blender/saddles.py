"""A saddle for every animal that can be ridden.

    python assets/blender/saddles.py                 # texture, pack, SaddleShapes.luau
    python assets/blender/saddles.py --preview Horse Cow --out /tmp/x.png [--rider] [--view side]

(Blender 5.x as a Python module, `pip install bpy`.) The reins are made of a lasso's rope (client Tack.luau).

Each animal has its own: saddle_fit.py measures its back, moving, and everything here is laid on that. So a saddle
lies flat on its animal and grows with it. Its parts, bottom to top: a woven blanket, the leather with a pommel
and horn in front and a cantle behind, a flap down either side, and a girth round the belly.

Writes
  assets/Saddles/FarmPack_Saddles1.glb to 3   packs (rules as in upgrade_shops.py): one mesh each, Saddle_<Variant>__Body
  src/shared/Config/SaddleSeats.luau     where people sit on the few that aren't on top of a back
  src/shared/Config/SaddleShapes.luau    where each one goes (client Tack.luau) and how high it is under the rider
"""
import argparse
import copy
import math
import os
import sys

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import saddle_fit as F  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
TEXTURE = os.path.join(ROOT, "assets", "textures", "Saddles.png")
SHAPES = os.path.join(ROOT, "src", "shared", "Config", "SaddleShapes.luau")
SEATS = os.path.join(ROOT, "src", "shared", "Config", "SaddleSeats.luau")
SIZE = 1024
LEAST = 1.2  # studs: a saddle any shorter is too small for a player
UNDER = 0.03  # how deep the edges go into the skin, in k

# ---------------------------------------------------------------------------
# Texture: one for all. Cells are x0, y0, x1, y1 from the top left, 0 to 1.
# ---------------------------------------------------------------------------
CELLS = {
    "blanket": (0.0, 0.0, 0.5, 0.5),
    "seat": (0.5, 0.0, 1.0, 0.5),
    "flap": (0.0, 0.5, 0.375, 1.0),
    "strap": (0.375, 0.5, 0.5, 1.0),
    "suede": (0.5, 0.5, 0.75, 0.75),
    "edge": (0.75, 0.5, 1.0, 0.75),
    "metal": (0.5, 0.75, 0.625, 1.0),
    "wood": (0.625, 0.75, 0.75, 1.0),
    "dark": (0.75, 0.75, 1.0, 1.0),
}
LEATHER, DARK, CREAM = (150, 84, 44), (92, 50, 30), (240, 222, 184)
RED, TEAL, GOLD = (176, 44, 38), (38, 122, 126), (232, 172, 70)


PACKS, GAP = 3, 1.0


def paint():
    rng = np.random.default_rng(7)

    def grain(w, h, amount, blur):
        n = Image.fromarray((rng.random((h, w)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
        n = np.asarray(n, np.float32)
        return 1 + amount * ((n - n.mean()) / (n.std() + 1e-6))[..., None]

    def cell(name, base, amount=0.035, blur=3):
        x0, y0, x1, y1 = (int(v * SIZE) for v in CELLS[name])
        w, h = x1 - x0, y1 - y0
        a = np.ones((h, w, 3), np.float32) * base * grain(w, h, amount, blur) * grain(w, h, amount, blur * 8)
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), (x0, y0), (w, h)
    im = Image.new("RGB", (SIZE, SIZE))

    def stitch(d, box, r, colour, w=3, dash=11, gap=7):
        """A dashed round-cornered rectangle."""
        x0, y0, x1, y1 = box
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            pts += [(cx + r * math.cos(math.radians(a0 + t)), cy + r * math.sin(math.radians(a0 + t))) for t in range(0, 91, 6)]
        pts.append(pts[0])
        far = 0.0
        for a, b in zip(pts, pts[1:]):
            long = math.dist(a, b)
            n = max(1, int(long))
            for i in range(n):
                if (far + i) % (dash + gap) < dash:
                    p = [a[c] + (b[c] - a[c]) * i / n for c in (0, 1)]
                    d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=colour)
            far += long

    # blanket: stripes across its two ends, plain in the middle. v runs from its front to its back
    t, at, (w, h) = cell("blanket", (196, 58, 46), 0.03, 2)
    d = ImageDraw.Draw(t)
    for flip in (False, True):
        for a, b, c in ((0, .03, CREAM), (.06, .1, GOLD), (.1, .145, TEAL), (.145, .185, CREAM), (.215, .235, CREAM), (.265, .275, GOLD)):
            y0, y1 = (h * (1 - b), h * (1 - a)) if flip else (h * a, h * b)
            d.rectangle((0, y0, w, y1), fill=c)
        for i in range(24):  # a row of diamonds on the teal
            x, y = (i + 0.5) * w / 24, h * (1 - .1225 if flip else .1225)
            d.polygon([(x - 7, y), (x, y - 9), (x + 7, y), (x, y + 9)], fill=CREAM)
    a = np.asarray(t, np.float32)
    weave = 1 + 0.05 * np.sin(np.arange(h) * math.pi / 2.5)[:, None, None] + 0.035 * np.sin(np.arange(w) * math.pi / 3)[None, :, None]
    im.paste(Image.fromarray(np.clip(a * weave, 0, 255).astype(np.uint8)), at)

    t, at, (w, h) = cell("seat", LEATHER)
    a = np.asarray(t, np.float32)
    v, u = np.mgrid[0:h, 0:w]
    u, v = u / w * 2 - 1, v / h * 2 - 1
    worn = np.exp(-(u / .5) ** 2 - ((v - .05) / .5) ** 2)[..., None]
    rim = np.clip((np.maximum(abs(u), abs(v)) - .84) / .16, 0, 1)[..., None]
    t = Image.fromarray(np.clip(a * (1 + .16 * worn) * (1 - .42 * rim), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(t)
    stitch(d, (34, 34, w - 34, h - 34), 60, CREAM)
    stitch(d, (128, 128, w - 128, h - 116), 90, (206, 150, 92), 2)
    im.paste(t, at)

    t, at, (w, h) = cell("flap", LEATHER)
    a = np.asarray(t, np.float32)
    v, u = np.mgrid[0:h, 0:w]
    rim = np.clip((np.maximum(abs(u / w * 2 - 1), abs(v / h * 2 - 1)) - .86) / .14, 0, 1)[..., None]
    t = Image.fromarray(np.clip(a * (1 - .4 * rim), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(t)
    stitch(d, (26, 26, w - 26, h - 26), 46, CREAM)
    cx, cy = w / 2, h * .6  # a tooled star
    for r, c in ((74, DARK), (64, (172, 100, 54))):
        d.polygon([(cx + (r if i % 2 == 0 else r * .42) * math.sin(i * math.pi / 5), cy - (r if i % 2 == 0 else r * .42) * math.cos(i * math.pi / 5)) for i in range(10)], fill=c)
    d.ellipse((cx - 104, cy - 104, cx + 104, cy + 104), outline=DARK, width=6)
    im.paste(t, at)

    t, at, (w, h) = cell("strap", (112, 62, 36))
    d = ImageDraw.Draw(t)
    for x in (13, w - 13):
        for y in range(0, h, 16):
            d.rectangle((x - 1.5, y, x + 1.5, y + 9), fill=CREAM)
    im.paste(t, at)
    for name, base in (("suede", (176, 108, 62)), ("edge", (104, 58, 34)), ("dark", DARK)):
        t, at, _ = cell(name, base)
        im.paste(t, at)
    t, at, (w, h) = cell("metal", (226, 182, 84), 0.02)
    a = np.asarray(t, np.float32) * (1.12 - .35 * np.linspace(0, 1, h))[:, None, None]
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), at)
    t, at, (w, h) = cell("wood", (166, 112, 66))
    a = np.asarray(t, np.float32)
    lines = np.sin(np.arange(w) * .55 + 2 * np.sin(np.arange(h) * .02)[:, None]) * .07 + np.sin(np.arange(w) * 1.7)[None] * .04
    im.paste(Image.fromarray(np.clip(a * (1 + lines[..., None]), 0, 255).astype(np.uint8)), at)
    os.makedirs(os.path.dirname(TEXTURE), exist_ok=True)
    im.save(TEXTURE, optimize=True)


# ---------------------------------------------------------------------------
# Shapes, in the game's axes at size 1
# ---------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def add(self, points, faces, uvs, cell):
        x0, y0, x1, y1 = CELLS[cell]
        n = len(self.v)
        self.v += [tuple(p) for p in points]
        self.uv += [(x0 + (x1 - x0) * (0.015 + 0.97 * u), 1 - (y0 + (y1 - y0) * (0.015 + 0.97 * v))) for u, v in uvs]
        self.f += [tuple(n + i for i in f) for f in faces]

    def grid(self, P, cell, U=None, V=None, flip=False):
        """P: rows x columns x 3."""
        r, c = P.shape[:2]
        U = np.repeat(np.linspace(0, 1, c)[None], r, 0) if U is None else U
        V = np.repeat(np.linspace(0, 1, r)[:, None], c, 1) if V is None else V
        q = [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(r - 1) for j in range(c - 1)]
        self.add(P.reshape(-1, 3), [f[::-1] for f in q] if flip else q, np.stack([U, V], 2).reshape(-1, 2), cell)

    def object(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-x, z, y) for x, y, z in self.v], [], self.f)  # its front at Blender -Y, as every pack
        layer = me.uv_layers.new(name="UVMap")
        for lp in me.loops:
            layer.data[lp.index].uv = self.uv[lp.vertex_index]
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(material())
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def material():
    m = bpy.data.materials.get("saddles")
    if not m:
        from small_assets import tex_material
        m = tex_material("saddles", TEXTURE, rough=0.7, backface_cull=False)
    return m


def bump(x, at, wide):
    return np.exp(-((x - at) / wide) ** 2)


# Over plates or a sail: a seat on stilts. The middle along the animal, how high its floor is, half its length and width.
TOWERS = {"Stegosaurus": (0.1, 10.1, 2.15, 1.55), "Spinosaurus": (-0.9, 11.25, 2.15, 1.6)}
HANG_FITS = [0.5, 0.8, 1.2, 1.6]  # the sizes up to which legs go round the shelf
HANG_SEAT = {"Yeti": (7.35, 2.15)}


class Saddle:
    def __init__(self, name):
        self.fit = f = F.Fit(name)
        self.name = name
        self.long = (f.back - f.front) / 2
        self.mid = (f.back + f.front) / 2
        self.half = f.half
        self.anchor = f.anchor
        self.k = 0.5 * (self.long + f.half)  # what its thickness goes by
        self.bench = (f.end - f.back) / 2  # half the length of the part for passengers
        self.mesh = Mesh()
        self.rider = None  # height and z where its rider sits, when that isn't on top of its back
        self.shelf = 0.9 if "hang" in f.more else 0  # out from a steep back, to sit on
        self.level()
        if name in TOWERS:
            self.tower(*TOWERS[name])
            return
        self.blanket()
        self.leather()
        for side in (1, -1):
            self.flap(side)
        if self.shelf:
            self.stand_up()  # no girth: it would go over its arms and chest
        else:
            self.girth()

    def stand_up(self):
        """From the leaning axes back to the animal's own."""
        back = np.linalg.inv(self.fit.lean)
        put = lambda p: tuple(back[:3, :3] @ np.array(p) + back[:3, 3])  # noqa: E731
        self.mesh.v = [put(p) for p in self.mesh.v]
        self.anchor = np.array(put(self.fit.anchor))
        self.rider = HANG_SEAT[self.name]
        self.horn = (0, 0, 0)  # the reins go over its shoulders, nowhere near one

    def level(self):
        """The back slopes under some of them. The seat makes up for part of it, thicker on the low side."""
        f = self.fit
        zs = np.linspace(f.z - 0.4 * self.long, f.z + 0.4 * self.long, 9)
        self.slope = float(np.polyfit(zs, f.skin(0.0, zs)[:, 1], 1)[0])  # y per z

    def sheet(self, cell, s0, s1, z0, z1, height, rows, cols, corner=0.25, edge="edge", sink=None):
        """A piece of cloth or leather on the back from s0 to s1 across and z0 to z1 along; height(a, b): how thick,
        a and b from -1 to 1 across and along."""
        a = np.linspace(-1, 1, cols)
        b = np.linspace(-1, 1, rows)
        A, B = np.meshgrid(a, b)
        R = lambda t: 1 - corner * (1 - np.sqrt(np.clip(1 - np.clip((abs(t) - 0.6) / 0.4, 0, 1) ** 2, 0, 1)))  # noqa: E731
        sa, sb = A * R(B), B * R(A)
        s, z = (s0 + s1) / 2 + sa * (s1 - s0) / 2, (z0 + z1) / 2 + sb * (z1 - z0) / 2
        skin, n = self.fit.skin(s, z), self.fit.normal(s, z)
        h = height(A, B)
        P = skin + n * h[..., None]
        self.mesh.grid(P, cell, flip=True)
        # its edge, down into the skin
        ring = [(0, j) for j in range(cols)] + [(i, cols - 1) for i in range(1, rows)] + [(rows - 1, j) for j in range(cols - 2, -1, -1)] + [(i, 0) for i in range(rows - 2, -1, -1)]
        top = np.array([P[i] for i in ring])
        low = np.array([skin[i] - n[i] * (UNDER * self.k + self.fit.deep if sink is None else sink) for i in ring])
        self.mesh.grid(np.stack([top, low]), edge, U=np.repeat(np.linspace(0, 1, len(ring))[None], 2, 0), V=np.array([[0.1] * len(ring), [0.9] * len(ring)]), flip=True)

    def blanket(self):
        k, w = self.k, 1.12 * self.fit.wide
        self.sheet("blanket", -w, w, self.fit.front, self.fit.end, lambda a, b: 0.05 * k * np.ones_like(a), self.rows(13), 17, 0.06, edge="suede")

    def rows(self, n):
        """As many as it takes for n over the part of the one who steers."""
        return math.ceil(n * (self.fit.end - self.fit.front) / (2 * self.long))

    def bench_height(self, a, b):
        """The padded part behind the cantle, for passengers: b from -1 (at the cantle) to 1. Even all along, so that
        any number of them can sit anywhere on it."""
        return self.k * (0.1 + 0.05 * np.exp(-(abs(a) / 0.72) ** 4) + 0.05 * bump(b, 0.93, 0.1 * self.long / self.bench) * np.exp(-(abs(a) / 0.7) ** 4))

    def seat_height(self, a, b):
        """Over the skin; b from -1 (front) to 1."""
        k = self.k
        side = np.exp(-(abs(a) / 0.72) ** 4)
        h = 0.095 + 0.055 * side * bump(b, 0.05, 0.6)
        h = h + 0.24 * bump(b, -0.8, 0.2) * np.exp(-(abs(a) / 0.42) ** 3)  # pommel
        h = h + (0.14 if self.bench else 0.30) * bump(b, 0.86, 0.23) * np.exp(-(abs(a) / 0.7) ** 4)  # cantle
        if self.shelf:  # the cantle is what they sit on
            h = 0.1 + 0.16 * bump(b, -0.8, 0.2) * np.exp(-(abs(a) / 0.42) ** 3) + self.shelf / k * (0.5 + 0.5 * np.tanh((b - 0.34) / 0.13)) * np.exp(-(abs(a) / 0.8) ** 6)
            return h * k
        lift = self.slope * b * 0.84 * self.long  # the skin's rise there
        level = np.clip(-0.55 * lift + 0.55 * abs(self.slope) * 0.84 * self.long * 0.6, 0, None) * side
        return h * k + level * np.exp(-(abs(b) / 0.95) ** 8)

    def leather(self):
        f, k = self.fit, self.k
        self.w = 0.74 * self.fit.wide
        self.z0, self.z1 = self.mid - 0.84 * self.long, self.mid + 0.84 * self.long
        self.sheet("seat", -self.w, self.w, self.z0, self.z1, self.seat_height, 21, 15, 0.32)
        if self.bench:
            self.b0, self.b1 = self.z1 - 0.06 * self.long, f.end - 0.16 * self.long
            w = 0.92 * self.w
            self.sheet("seat", -w, w, self.b0, self.b1, self.bench_height, max(9, math.ceil(21 * (self.b1 - self.b0) / (self.z1 - self.z0))), 15, 0.2)
            for side in (1, -1):
                s, z = side * 0.72 * w, self.b1 - 0.16 * self.long
                n = f.normal(s, z)
                self.lathe(f.skin(s, z) + n * (float(self.bench_height(np.array(0.72), np.array(0.8))) - 0.012 * k), n, [(0.075, 0), (0.07, 0.03), (0.03, 0.045), (0, 0.045)], "metal", 8)
        # the horn
        zp = self.mid + 0.84 * self.long * -0.8
        at = f.skin(0.0, zp) + f.normal(0.0, zp) * (float(self.seat_height(np.array(0.0), np.array(-0.8))) - 0.03 * k)
        up = f.normal(0.0, zp) + np.array([0, 0.6, -0.35])
        up /= np.linalg.norm(up)
        tip = at + up * 0.26 * k
        self.horn = (float((at + tip)[2] / 2), 0.13 * k + abs(float(tip[2] - at[2])) / 2, float(tip[1]))  # z, how far round it, its top
        self.lathe(at, up, [(0.105, 0), (0.07, 0.07), (0.058, 0.15), (0.075, 0.19), (0.125, 0.2), (0.13, 0.225), (0.1, 0.25), (0, 0.258)], "edge")

    def lathe(self, at, up, rows, cell, sides=10):
        up = up / np.linalg.norm(up)
        x = np.cross(up, (0, 0, 1.0)) if abs(up[2]) < 0.9 else np.cross(up, (1.0, 0, 0))
        x /= np.linalg.norm(x)
        y = np.cross(up, x)
        t = np.linspace(0, 2 * math.pi, sides + 1)
        P = np.array([[at + self.k * (r * (math.cos(q) * x + math.sin(q) * y) + h * up) for q in t] for r, h in rows])
        self.mesh.grid(P, cell)

    def flap(self, side):
        k, half = self.k, self.fit.wide
        zc, wide = self.mid - 0.06 * self.long, 0.44 * self.long
        s0, s1 = 0.5 * half, min(1.5 * half, 0.8 * self.fit.arc[self.fit.zs <= self.fit.back, -1].min())
        self.flap_end = s1
        self.zg = zc
        h = lambda a, b: (0.085 + 0.03 * np.clip(1 - abs(a), 0, 1)) * k * np.ones_like(b)  # noqa: E731
        lo, hi = (s0, s1) if side > 0 else (-s1, -s0)
        self.sheet("flap", lo, hi, zc - wide, zc + wide, h, 9, 9, 0.3)
        for z in (self.mid - 0.62 * self.long, self.mid + 0.6 * self.long):  # a concho where the strings would be
            s = side * 0.6 * self.w
            b = (z - self.mid) / (0.84 * self.long)
            n = self.fit.normal(s, z)
            p = self.fit.skin(s, z) + n * (float(self.seat_height(np.array(0.6), np.array(b))) - 0.012 * k)
            self.lathe(p, n, [(0.075, 0), (0.07, 0.03), (0.03, 0.045), (0, 0.045)], "metal", 8)

    def beam(self, a, b, wide, cell="wood", up=(0, 1.0, 0)):
        """A square post from a to b."""
        a, b = np.array(a, float), np.array(b, float)
        w = (b - a) / np.linalg.norm(b - a)
        u = np.cross(up if abs(np.dot(up, w)) < 0.9 else (0, 0, 1.0), w)
        u /= np.linalg.norm(u)
        v = np.cross(w, u)
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for i in range(4):
            (p, q), (r, s) = c[i], c[(i + 1) % 4]
            self.mesh.grid(np.array([[e + wide / 2 * (p * u + q * v), e + wide / 2 * (r * u + s * v)] for e in (a, b)]), cell, flip=True)
        for e, flip in ((a, True), (b, False)):
            P = [e + wide / 2 * (p * u + q * v) for p, q in c]
            self.mesh.grid(np.array([[P[0], P[1]], [P[3], P[2]]]), cell, flip=flip)

    def box(self, lo, hi, cell):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        c = lambda x, y, z: (x, y, z)  # noqa: E731
        for P in ([[c(x0, y1, z0), c(x1, y1, z0)], [c(x0, y1, z1), c(x1, y1, z1)]], [[c(x0, y0, z1), c(x1, y0, z1)], [c(x0, y0, z0), c(x1, y0, z0)]],
                  [[c(x0, y1, z1), c(x1, y1, z1)], [c(x0, y0, z1), c(x1, y0, z1)]], [[c(x1, y1, z0), c(x0, y1, z0)], [c(x1, y0, z0), c(x0, y0, z0)]],
                  [[c(x1, y1, z1), c(x1, y1, z0)], [c(x1, y0, z1), c(x1, y0, z0)]], [[c(x0, y1, z0), c(x0, y1, z1)], [c(x0, y0, z0), c(x0, y0, z1)]]):
            self.mesh.grid(np.array(P, float), cell, flip=True)

    def tower(self, mid, floor, long, wide):
        """Blankets on its flanks, stilts on them past the plates, and a railed seat on top."""
        f, half, k = self.fit, self.fit.half, self.k
        s0, s1 = 0.95 * half, 1.75 * half
        for side in (1, -1):
            lo, hi = (s0, s1) if side > 0 else (-s1, -s0)
            self.sheet("blanket", lo, hi, mid - long * 1.05, mid + long * 1.05, lambda a, b: 0.12 * np.ones_like(a), 13, 7, 0.08, edge="suede")
            feet = []
            for z in (mid - 0.8 * long, mid + 0.8 * long):
                foot = f.skin(side * 1.3 * half, z) + f.normal(side * 1.3 * half, z) * 0.2
                top = np.array([side * (wide - 0.12), floor, z])
                self.beam(foot, top, 0.24)
                n = f.normal(side * 1.3 * half, z)
                self.lathe(foot - n * 0.16, n, [(0.42 / k, 0), (0.42 / k, 0.1 / k), (0.2 / k, 0.22 / k), (0, 0.22 / k)], "edge")
                feet.append((foot, top))
            (fa, ta), (fb, tb) = feet  # a cross between them
            self.beam(fa + 0.12 * (ta - fa), fb + 0.72 * (tb - fb), 0.13)
            self.beam(fb + 0.12 * (tb - fb), fa + 0.72 * (ta - fa), 0.13)
            self.beam(fa + 0.75 * (ta - fa), fb + 0.75 * (tb - fb), 0.16)
        for z in (mid - 0.8 * long, mid + 0.8 * long):
            self.beam((-wide, floor - 0.1, z), (wide, floor - 0.1, z), 0.2)
        for i in range(6):  # planks
            a, b = (mid - long + 2 * long * (i + e) / 6 for e in (0.03, 0.97))
            self.box((-wide, floor, a), (wide, floor + 0.14, b), "wood")
        top = floor + 0.14
        self.box((-0.8 * wide, top, mid - 0.86 * long), (0.8 * wide, top + 0.16, mid + 0.86 * long), "suede")
        rail = top + 0.95
        for x in (-wide + 0.08, wide - 0.08):
            for z in (mid - long + 0.1, mid, mid + long - 0.1):
                self.beam((x, top, z), (x, rail, z), 0.16)
            self.beam((x, rail, mid - long), (x, rail, mid + long), 0.17, "strap")
            self.beam((x, top + 0.5, mid - long + 0.1), (x, top + 0.5, mid + long - 0.1), 0.09)
        self.box((-wide, top + 0.45, mid + long - 0.2), (wide, top + 1.25, mid + long - 0.02), "seat")  # to lean against
        self.flap_end = s1
        for z in (mid - 0.62 * long, mid + 0.62 * long):
            self.zg = z
            self.girth()
        self.horn = (mid - long, 0.3, top + 0.1)
        self.rider = (top + 0.16, mid - 1.3)
        self.last = mid + 1.35
        self.deck = (mid - 0.86 * long, mid + 0.86 * long)

    def girth(self):
        """Under the belly, from flap to flap."""
        f, k = self.fit, self.k
        P = f.points(f.r)
        cols = []
        for z in (self.zg - 0.1 * k, self.zg, self.zg + 0.1 * k):
            i = int(np.clip(np.searchsorted(f.zs, z) - 1, 0, len(f.zs) - 2))
            t = (z - f.zs[i]) / (f.zs[i + 1] - f.zs[i])
            cols.append(P[i] * (1 - t) + P[i + 1] * t)
        ring = np.array(cols)  # 3 x RAYS x 3
        arc = np.interp(self.zg, f.zs, np.arange(len(f.zs)))
        s = f.arc[int(round(arc))]
        first = int(np.searchsorted(s, self.flap_end * 0.9))
        c = F.RAYS // 2
        idx = [(c + j) % F.RAYS for j in range(first, c + 1)] + [j for j in range(1, c - first + 1)]
        ring = ring[:, idx]
        mid = np.array([0, f.cy, 0])
        out = ring - mid
        out[:, :, 2] = 0
        out /= np.linalg.norm(out, axis=2, keepdims=True)
        top = ring + out * 0.05 * k
        n = len(idx)
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(top[1], axis=0), axis=1))])
        V = np.repeat((far / far[-1])[None], 3, 0)
        self.mesh.grid(top, "strap", U=np.repeat(np.array([[0], [.5], [1]]), n, 1), V=V, flip=True)
        for row, flip in ((0, False), (2, True)):
            self.mesh.grid(np.stack([top[row], ring[row] - out[row] * (UNDER * k + f.deep)]), "dark", flip=flip)
        # a buckle on either side, just under the flap
        for j, side in ((3, 1), (n - 4, -1)):
            p, o = top[1, j], out[1, j]
            along = top[1, j + 1] - top[1, j - 1]
            along /= np.linalg.norm(along)
            self.buckle(p + o * 0.015 * k, along, np.array([0, 0, 1.0]), o)

    def buckle(self, at, u, v, n):
        """A square ring of brass."""
        k = self.k
        rows = []
        for r, h in ((0.15, -0.02), (0.15, 0.025), (0.1, 0.025), (0.1, -0.02)):
            c = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
            rows.append([at + k * (r * (a * u + b * v) + h * n) for a, b in c])
        self.mesh.grid(np.array(rows), "metal", flip=bool(np.dot(np.cross(u, v), n) > 0))

    def tops(self, zs, over=True):
        """How high the leather or blanket is along the spine, `over`: over the bare back."""
        out = []
        for z in zs:
            b = (z - self.mid) / (0.84 * self.long)
            if abs(b) <= 1:
                h = float(self.seat_height(np.array(0.0), np.array(b)))
            elif self.bench and self.z1 < z <= self.b1:
                h = float(self.bench_height(np.array(0.0), np.array(2 * (z - self.b0) / (self.b1 - self.b0) - 1)))
            else:
                h = 0.05 * self.k if self.fit.front <= z <= self.fit.end else 0.0
            p = self.fit.skin(0.0, z) + self.fit.normal(0.0, z) * h if h else None
            if not over:
                out.append(float((p if p is not None else self.fit.skin(0.0, z))[1]))
                continue
            rest = self.fit.a.height(self.fit.a.rest, z)
            out.append(float(p[1]) - rest if h and not math.isnan(rest) else 0.0)  # below 0: a spike comes through
        return out


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
def pack_path(i):
    return os.path.join(ROOT, "assets", "Saddles", "FarmPack_Saddles%d.glb" % (i + 1))


def line(sd):
    """What the game knows of one."""
    fit = sd.fit
    P = np.array(sd.mesh.v)
    lo, hi = P.min(0), P.max(0)
    num = lambda v: ("%.3f" % (v + 0.0)).rstrip("0").rstrip(".").replace("-0", "0" if abs(v) < 5e-4 else "-0")  # noqa: E731
    vec = lambda p: "Vector3.new(%s)" % ", ".join(num(v) for v in p)  # noqa: E731
    first, n = fit.front, 24
    step = (fit.end - fit.front) / n
    seat, least = 0.0, LEAST / (fit.back - fit.front)
    if sd.name in TOWERS:
        first, step = sd.deck[0], (sd.deck[1] - sd.deck[0]) / n
        tops, least = [sd.rider[0]] * (n + 1), 0.7
    elif sd.shelf:
        tops, least = [], 0.7  # too steep to be a height for every z
    else:
        tops = sd.tops([min(max(first + i * step, fit.front + 1e-6), fit.end - 1e-6) for i in range(n + 1)], over=False)
        seat = sd.tops([fit.z])[0]
    return "\t%s = { size = %s, middle = %s, anchor = %s, seat = %s, least = %.2f, bones = { %s }, horn = { %s }, from = %s, step = %.4f, tops = { %s } }," % (
        sd.name, vec(hi - lo), vec((hi + lo) / 2), vec(sd.anchor), num(seat), least,
        ", ".join('{ "%s", %.3f }' % b for b in fit.bones), ", ".join(num(v) for v in sd.horn), num(first), step, ", ".join(num(t) for t in tops))


def seat_line(sd):
    """Where people sit on a tower, hung behind it, or on a saddle with room for passengers. As measure/seat.py, but they
    go along with the saddle, not the skin."""
    a = F.S.Animal(sd.name)
    high, z = sd.rider or (sd.fit.top, sd.fit.z)
    last = getattr(sd, "last", z + 0.03) if sd.rider else sd.fit.end
    places = [z + (last - z) * i / 3 for i in range(4)]
    highs = [high if sd.rider else a.height(a.rest, q) for q in places]
    back = np.linalg.inv(a.to)
    own = [w for _, w in sd.fit.bones]
    gaits = [{} for _ in places]
    for c in F.S.GAITS:
        frames, _ = F.S.clip(a.species, c)
        moves = [F.blend([a.to @ f[b] @ back for b, _ in sd.fit.bones], own, sd.anchor) for f in frames[:-1]]
        for i, at in enumerate(places):
            p = np.array([0, highs[i], at])
            went = np.array([m[:3, :3] @ p + m[:3, 3] - p for m in moves])
            tilt = [(math.degrees(math.atan2(m[2, 1], m[2, 2])), math.degrees(math.atan2(m[1, 0], m[0, 0]))) for m in moves]
            beat = [w[0] for w in gaits[0][c][0]] if i else [None] * 6
            one = F.S.wave(went[:, 1], beat[0])
            two = F.S.wave(went[:, 1], beat[1], one[1])
            rest = [F.S.wave(np.array(v), b) for v, b in zip((went[:, 0], went[:, 2], [t[0] for t in tilt], [t[1] for t in tilt]), beat[2:])]
            gaits[i][c] = [(w[1], w[0], w[2]) for w in (one, two, *rest)], highs[i] + float(went[:, 1].mean()), 0
    fits = [HANG_FITS if sd.shelf else [0.1] * 4] * 4
    if not sd.rider:
        fits = [[max(f[:i + 1]) for i in range(4)] for f in ([a.fits(legs, q, h) for legs in F.S.mount.LEGS] for q, h in zip(places, highs))]
    rows = [F.S.row(at, min(w[1] for w in g.values()), g, fits[i], sd.fit.half if i == 0 else None) for i, (at, g) in enumerate(zip(places, gaits))]
    tops = [high] * 9
    first = z - 3
    if not sd.rider:
        first, step, tops = a.back(z, last, fits[0][2])
        last = first + step * (len(tops) - 1)
    elif sd.shelf:  # the back goes up in front of them: so do legs that go ahead
        P = np.array(sd.mesh.v)
        spine = P[(abs(P[:, 0]) < 0.12)]
        tops = [max(high, float(spine[abs(spine[:, 2] - q) < 0.25][:, 1].max()) if (abs(spine[:, 2] - q) < 0.25).any() else 9.0) for q in np.linspace(first, last, 9)]
    return "\t%s = { %s, behind = {\n%s\n\t}, back = { from = %.3f, step = %.4f, tops = { %s } } }," % (
        sd.name, rows[0], "\n".join("\t\t{ %s }," % r for r in rows[1:]), first, (last - first) / (len(tops) - 1), ", ".join("%.3f" % t for t in tops))


def built(name):
    sd = Saddle(name)
    return sd.mesh, line(sd), seat_line(sd) if sd.rider or sd.bench else None


def export():
    import multiprocessing
    import small_assets as SA
    lines, seats = [], []
    with multiprocessing.get_context("fork").Pool(min(4, os.cpu_count())) as pool:
        made = dict(zip(F.NAMES, pool.map(built, F.NAMES, 4)))
    per = math.ceil(len(F.NAMES) / PACKS)
    os.makedirs(os.path.dirname(pack_path(0)), exist_ok=True)
    for i in range(PACKS):
        SA.clear_scene()
        x, objs = 0.0, []
        for name in F.NAMES[i * per:(i + 1) * per]:
            mesh, words, places = made[name]
            lines.append(words)
            if places:
                seats.append(places)
            o = mesh.object("Saddle_%s__Body" % name)
            xs, zs = [v.co.x for v in o.data.vertices], [v.co.z for v in o.data.vertices]
            for v in o.data.vertices:
                v.co.z -= min(zs)
            x -= min(xs)
            o.location.x = x
            x += max(xs) + GAP
            objs.append(o)
        bpy.context.scene.name = os.path.splitext(os.path.basename(pack_path(i)))[0]
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=pack_path(i), export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                                  export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
        print("%s: %d saddles, %.1f MB" % (os.path.basename(pack_path(i)), len(objs), os.path.getsize(pack_path(i)) / 1e6))
    with open(SHAPES, "w", encoding="utf-8") as fh:
        fh.write("""--!strict
-- Written by assets/blender/saddles.py. Don't edit by hand.
-- The saddle of every animal that can be ridden, one mesh each (FarmPack_Saddles1 to 3). In studs at size 1, in the
-- animal's own axes: from the middle of its footprint on the ground, -Z ahead.
--   size, middle   the mesh
--   bones          what it moves with, and how much of each
--   anchor         the point of its back that goes where those bones take it
--   seat           how much higher its rider sits than on the bare back
--   least          the smallest size its saddle fits a player at
--   horn           where along the animal, how far round it, and the height of its top
--   from, step, tops   none on a steep back. How high it is along the spine, at every `step` from `from` (its front) on
export type Shape = {
	size: Vector3,
	middle: Vector3,
	anchor: Vector3,
	seat: number,
	least: number,
	bones: { { any } },
	horn: { number },
	from: number,
	step: number,
	tops: { number },
}

local shapes: { [string]: Shape } = {
""" + "\n".join(lines) + """
}

return shapes
""")


    with open(SEATS, "w", encoding="utf-8") as fh:
        fh.write("""--!strict
-- Written by assets/blender/saddles.py. Don't edit by hand.
-- Where people sit on a saddle with room for passengers, on stilts over plates, or hung on a steep back: they go along
-- with the saddle, not with the skin under it. In place of AnimalSeats, and in the same form, once that saddle is imported.
local AnimalSeats = require(script.Parent.AnimalSeats)

local seats: { [string]: AnimalSeats.Seat } = {
""" + "\n".join(seats) + """
}

return seats
""")


def check():
    """Reads the packs back the way the game does."""
    seen = []
    for i in range(PACKS):
        g = F.S.GLB(pack_path(i))
        nodes = [n for n in g.j["nodes"] if "mesh" in n]
        nodes.sort(key=lambda n: n.get("translation", [0])[0])
        for n in nodes:
            mesh = g.j["meshes"][n["mesh"]]
            assert mesh["name"] == n["name"] and n["name"].endswith("__Body") and len(mesh["primitives"]) == 1, n
            assert g.j["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3 < 5000, n["name"]
            seen.append(n["name"][7:-6])
        assert len(g.j["images"]) == 1
    assert seen == F.NAMES, seen
    print("CHECK ok: %d saddles" % len(seen))


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------
def animal_object(a, P, colour=None):
    m = a.m
    me = bpy.data.meshes.new("animal")
    me.from_pydata([(-x, z, y) for x, y, z in P], [], [tuple(f) for f in m["I"]])
    layer = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        u, v = m["UV"][lp.vertex_index]
        layer.data[lp.index].uv = (u, 1 - v)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    import glob
    from small_assets import tex_material
    look = os.path.join(F.S.ROOT, "assets", "Animals", (colour or a.name) + ".glb")
    if not os.path.exists(look):
        own = [p for p in sorted(glob.glob(os.path.join(F.S.ROOT, "assets", "Animals", a.name + "_*.glb"))) if "Diamond" not in p and "Gold" not in p]
        look = own[0] if own else os.path.join(F.S.FILES, a.name + ".glb")
    path = "/tmp/look_%s_%d.png" % (a.name, os.getpid())
    Image.fromarray((F.S.GLB(look).image() * 255).astype(np.uint8)).save(path)
    me.materials.append(tex_material("look_" + a.name, path, rough=0.85, backface_cull=False))
    o = bpy.data.objects.new("animal", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def rider_objects(seat_y, seat_z, scale, legs):
    import chase_r15 as rig
    import mount_r15 as mount
    pose = mount.front() if legs == "Front" else mount.seat(legs)
    objs = []
    world = rig.fk(pose)
    hands = [(np.array(world[h][1]) - (0, 2, 0)) / scale + (0, seat_y, seat_z) for h in ("LeftHand", "RightHand")]
    for part, cf in world.items():
        if part == "HumanoidRootPart":
            continue
        c = np.array(rig.part_corners(cf, rig.vis_size(part)))
        c = (c - (0, 2, 0)) / scale + (0, seat_y, seat_z)
        me = bpy.data.meshes.new(part)
        q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me.from_pydata([(-x, z, y) for x, y, z in c], [], q)
        name = "skin" if "Hand" in part or part == "Head" else "shirt" if "Arm" in part or "Torso" in part else "jeans"
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = {"skin": (.8, .5, .3, 1), "shirt": (.75, .75, .7, 1), "jeans": (.06, .12, .32, 1)}[name]
        me.materials.append(m)
        o = bpy.data.objects.new(part, me)
        bpy.context.scene.collection.objects.link(o)
        mod = o.modifiers.new("b", "BEVEL")
        mod.width = 0.08 / scale
        objs.append(o)
    return hands


def neck_of(a, bones):
    """Lasso.neckOf at size 1: centre, axis, up, radius, the other radius. bones: what each did to the skin."""
    import re
    text = open(os.path.join(ROOT, "src", "shared", "Animals.luau"), encoding="utf-8").read()
    row = re.search(r"\n\t%s = (\{ centre.*)" % a.name, text) or re.search(r"\n\t%s = \{\n(?:\t\t.*\n)*?\t\tneck = (.*)" % a.species, text)
    row = row.group(1)
    base = re.search(r"base = \{(.*?)\}", row)
    own = re.sub(r"base = \{.*?\}", "", row)
    use, bone = (base.group(1), re.search(r'bone = "(\w+)"', base.group(1)).group(1)) if base else (own, "Head")
    vec = lambda k: np.array([float(v) for v in re.search(k + r" = Vector3.new\((.*?)\)", use).group(1).split(",")])  # noqa: E731
    num = lambda k, d=None: float(m.group(1)) if (m := re.search(r"\b" + k + r" = ([-\d.]+)", use)) else d  # noqa: E731
    centre, axis = a.at(bone) + vec("restCentre"), vec("restAxis")
    axis /= np.linalg.norm(axis)
    up = np.array([0, 1.0, 0]) - axis * axis[1]
    up /= np.linalg.norm(up)
    if "across = true" in use:
        up = np.cross(axis, up)
    m = bones[bone]
    wide = num("wide", 1)
    r = num("noose") or num("radius") * 1.1
    return m[:3, :3] @ centre + m[:3, 3], m[:3, :3] @ axis, m[:3, :3] @ up, r, r * (1 if wide >= 0.85 else max(wide, 0.3))


def reins(sd, move, bones, hands, scale):
    """As client Tack.luau: the loop round the neck and the two lines, as points at size 1."""
    centre, n, up, ra, rb = neck_of(F.S.Animal(sd.name), bones)
    ra, rb = ra + 0.04 / scale, rb + 0.04 / scale
    v = np.cross(n, up)
    loop = [centre + up * math.cos(t) * ra + v * math.sin(t) * rb for t in np.linspace(0, 2 * math.pi, 33)]
    toward = (hands[0] + hands[1]) / 2 - centre
    fwd = toward - n * np.dot(n, toward)
    fwd /= np.linalg.norm(fwd)
    side = np.cross(n, fwd)
    side *= np.sign(side[0])
    zs = np.linspace(sd.fit.front, sd.fit.end, 25)
    tops = sd.tops(np.clip(zs, sd.fit.front + 1e-6, sd.fit.end - 1e-6), over=False)
    P = np.array(sd.mesh.v)
    half = (P[:, 0].max() - P[:, 0].min()) / 2
    lines = []
    for s, hand in zip((-1, 1), hands):
        way = fwd * math.cos(math.radians(55)) + side * math.sin(math.radians(55)) * s
        at = centre + way / math.hypot(np.dot(way, up) / ra, np.dot(way, v) / rb)
        long = np.linalg.norm(hand - at)
        pts = []
        for t in np.linspace(0, 1, 15):
            p = at + (hand - at) * t - np.array([0, long * 0.05 * 4 * t * (1 - t), 0])
            q = move[:3, :3].T @ (p - move[:3, 3])
            if 0 < t < 1 and not sd.rider and zs[0] <= q[2] <= zs[-1]:
                top = np.interp(q[2], zs, tops) - 0.5 * q[0] ** 2 / half + 0.08 / scale
                if abs(q[2] - sd.horn[0]) < sd.horn[1] and q[1] < sd.horn[2]:
                    q[0] = s * max(s * q[0], sd.horn[1])
                q[1] = max(q[1], top)
                p = move[:3, :3] @ q + move[:3, 3]
            pts.append(p)
        lines.append(pts)
    return loop, lines


def rope_object(points, thick):
    cu = bpy.data.curves.new("rein", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thick / 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, (x, y, z) in enumerate(points):
        sp.points[i].co = (-x, z, y, 1)
    m = bpy.data.materials.get("rein") or bpy.data.materials.new("rein")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.12, .045, .018, 1)
    cu.materials.append(m)
    o = bpy.data.objects.new("rein", cu)
    bpy.context.scene.collection.objects.link(o)


def preview(names, out, rider, view, gait=None, res=(760, 620), samples=20, scale=1.0, strip=False):
    import small_assets as SA
    SA.clear_scene()
    SA.setup_preview_scene(res, samples)
    bpy.context.scene.render.threads = int(os.environ.get("THREADS", os.cpu_count()))
    tiles = []
    for name in names:
        keep = set(bpy.data.objects)
        sd = Saddle(name)
        a, fit = F.S.Animal(name), sd.fit
        P, move, bones = a.rest, np.eye(4), {n: np.eye(4) for n in a.joint}
        if gait:
            frames, _ = F.S.clip(a.species, gait[0])
            f = frames[int(gait[1] * (len(frames) - 1))]
            P = a.posed(f)
            back = np.linalg.inv(a.to)
            bones = {b: a.to @ m @ back for b, m in f.items()}
            move = F.blend([bones[b] for b, _ in fit.bones], [w for _, w in fit.bones], sd.anchor)
        if not strip:
            animal_object(a, P)
        rest_of = copy.copy(sd)
        rest_of.mesh = copy.copy(sd.mesh)
        sd.mesh.v = [tuple(move[:3, :3] @ np.array(p) + move[:3, 3]) for p in sd.mesh.v]
        o = sd.mesh.object("Saddle_%s__Body" % name)
        size = max(scale, 2 / sd.fit.top, LEAST / (fit.back - fit.front) if not sd.rider else 0)
        if rider:
            thick = sd.tops([fit.z])[0]
            fits = [a.fits(legs, fit.z, fit.top) for legs in F.S.mount.LEGS]
            legs = next((l for l, x in zip(F.S.mount.LEGS, fits) if x >= size * 0.95), "Wide" if size <= max(fits) * 1.1 else "Front")
            spot = [0, fit.top + thick, fit.z]
            if sd.rider:
                spot = [0, *sd.rider]
                legs = "Front" if name in TOWERS else "Round"
            seat = move[:3, :3] @ np.array(spot) + move[:3, 3]
            hands = rider_objects(seat[1] + (0.3 / size if legs == "Front" else 0), seat[2], size, legs)
            loop, lines = reins(rest_of, move, bones, hands, size)
            gap = 2.6 if legs == "Front" else 1.6  # as in src/shared/Riding.luau
            z0, stop = sd.rider[1] if sd.rider else fit.z, sd.last if name in TOWERS else 0 if sd.rider else min(a.rear(fit.z) + 0.3, fit.end - 0.4 / size)
            for i in range(1, 8):
                z = z0 + i * gap / size
                if z > stop:
                    break
                y = sd.rider[0] if sd.rider else a.height(a.rest, z) + max(t for t in sd.tops([z + d * 0.2 / size for d in range(-2, 3)]))
                seat = move[:3, :3] @ np.array([0, y, z]) + move[:3, 3]
                rider_objects(seat[1] + (0.3 / size if legs == "Front" else 0), seat[2], size, legs)
            for points in (loop, *lines):
                rope_object(points, 0.1 / size)
        k = max(sd.long, sd.half)
        at = np.array([0, fit.top - 0.35 * sd.half + (0.5 if rider else 0) + (2 if name in TOWERS else 0), sd.mid])
        way = {"side": (1, .25, 0.05), "three": (.8, .55, -.6), "back": (.6, .55, .8), "front": (0.05, .3, -1), "top": (.02, 1, .02)}[view]
        way = np.array(way) / np.linalg.norm(way)
        far = (7.4 if not rider else 9.5) * k * (1.7 if name in TOWERS else 1) + (3 if rider else 0)
        c = at + way * far
        path = "/tmp/tile_%s_%s%s.png" % (name, "%.3f_" % gait[1] if gait else "", view + ("_rider" if rider else ""))
        SA.render(path, (-c[0], c[2], c[1]), (-at[0], at[2], at[1]), 50)
        tiles.append(path)
        print(name, "tris", sum(len(p.vertices) - 2 for p in o.data.polygons), flush=True)
        for x in set(bpy.data.objects) - keep:
            bpy.data.objects.remove(x)
    n = len(tiles)
    cols = min(n, 4 if n > 4 else n)
    sheet = Image.new("RGB", (res[0] * cols, res[1] * math.ceil(n / cols)))
    for i, p in enumerate(tiles):
        im = Image.open(p).convert("RGB")
        ImageDraw.Draw(im).text((10, 8), names[i], fill=(20, 20, 20), font_size=26)
        sheet.paste(im, (i % cols * res[0], i // cols * res[1]))
    sheet.save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", nargs="*")
    ap.add_argument("--out", default="/tmp/saddles.png")
    ap.add_argument("--rider", action="store_true")
    ap.add_argument("--view", default="three")
    ap.add_argument("--gait", nargs=2)
    ap.add_argument("--size", type=float, default=1.0)
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--res", nargs=2, type=int, default=(760, 620))
    ap.add_argument("--no-paint", action="store_true")
    args = ap.parse_args()
    if not args.no_paint:
        paint()
    if args.preview:
        preview(args.preview, args.out, args.rider, args.view, (args.gait[0], float(args.gait[1])) if args.gait else None, res=tuple(args.res), samples=args.samples, scale=args.size)
    else:
        export()
        check()
