"""World 1's scenery, zone by zone: the shapes behind W1Pack_Zone1..4 and W1Pack_Rocks.

Each builder gets a Site: `s.k` is a kit of painted solids (buildings.Kit), `s.part(name)` opens another kit
for a piece the game needs to find ("Water", "Glow", "Fan"), and `s.g` is a world1_trees.Plant for leaves.
Front faces -Y. world1_packs.py assembles, bakes and exports them.
"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import buildings as B
import small_assets as SA
import trees as T
import world1 as W1
import world1_textures as TX
import world1_trees as WT

srgb, V, UP, TAU = SA.srgb, B.V, Vector((0, 0, 1)), math.tau


def k_ruin(N, c0=(150, 144, 158), c1=(214, 206, 202), moss=0.80):
    """Pale worked stone, weathered, with moss where the sky can reach it."""
    b, n = N.brush(0.45), N.vnoise(N.obj, 0.5, 3.0)
    v = N.math("ADD", N.centred(b, 0.9), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.7, 3.0), 0.5), 1.5))
    m = N.maprange(mv, moss, moss + 0.07)
    low = N.math("MULTIPLY", N.maprange(N.z, 1.6, 0.0), N.maprange(n, 0.42, 0.6))      # green creeping up from the grass
    m = N.math("MAXIMUM", m, N.math("MULTIPLY", low, 0.75))
    return N.mix(m, col, N.mix(b, srgb((96, 156, 62)), srgb((150, 200, 84))))


def k_root(N, c0=(96, 68, 50), c1=(166, 124, 88)):
    """Old, ridged bark with moss on its upper side."""
    n = N.vnoise(N.obj, 0.9, 5.0, 0.7)
    col = N.mix(N.centred(N.math("ADD", N.math("MULTIPLY", n, 0.7), N.math("MULTIPLY", N.brush(0.5), 0.3)), 2.6), srgb(c0), srgb(c1))
    v = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.3, 3.0), 0.5), 2.0))
    return N.mix(N.maprange(v, 0.55, 0.68), col, N.mix(N.brush(0.6), srgb((88, 146, 58)), srgb((144, 194, 80))))


def k_still(N, c0=(64, 150, 172), c1=(122, 204, 206)):
    """Calm water: soft patches of light, no stripes."""
    a, b = N.vnoise(N.obj, 0.22, 2.0), N.vnoise(N.obj, 0.9, 3.0)
    col = N.mix(N.centred(a, 2.4), srgb(c0), srgb(c1))
    e = N.voronoi(N.obj, 0.42, "DISTANCE_TO_EDGE", 1.0)
    return N.mix(N.math("MULTIPLY", N.maprange(e.outputs["Distance"], 0.05, 0.0), N.maprange(b, 0.45, 0.65, 0.0, 0.55)), col, srgb((226, 248, 246)))


B.KINDS.update(ruin=k_ruin, rootbark=k_root, still=k_still)
sol = lambda c0, c1, scale=0.7: ("solid", dict(c0=c0, c1=c1, scale=scale))
B.PAINTS.update({
    "ruin": ("ruin", dict()), "ruin_warm": ("ruin", dict(c0=(176, 160, 142), c1=(226, 212, 184))),
    "drystone": ("ruin", dict(c0=(140, 134, 146), c1=(200, 192, 192), moss=0.86)),
    "highrock": ("mossrock", dict(moss=0.86)),
    "straw_rope": ("planks", dict(c0=(214, 170, 92), c1=(240, 204, 128), w=0.32, mode="h", gap=(150, 106, 52), grain=0.7)),
    "bale_end": ("hay", dict(c0=(206, 160, 76), c1=(244, 212, 130))),
    "pumpkin": sol((226, 112, 34), (252, 160, 62), 1.0), "gourd": sol((128, 160, 74), (190, 206, 112), 1.0),
    "stalk": sol((96, 126, 60), (140, 160, 84)),
    "shirt": ("planks", dict(c0=(176, 74, 62), c1=(200, 96, 78), w=0.55, mode="h", gap=(232, 206, 170), grain=0.3)),
    "denim": sol((74, 104, 150), (106, 138, 180)), "felt": sol((120, 88, 58), (160, 120, 80)),
    "steel": sol((156, 168, 176), (212, 222, 226), 0.5), "vane_red": sol((190, 72, 58), (222, 102, 78)),
    "boat_teal": ("planks", dict(c0=(74, 142, 146), c1=(104, 172, 172), w=0.42, mode="h", gap=(44, 92, 98), grain=0.4)),
    "boat_in": ("planks", dict(c0=(184, 138, 90), c1=(216, 172, 120), w=0.5, mode="h", gap=(126, 88, 58), grain=0.6)),
    "pond": ("still", dict()),
    "falls": ("planks", dict(c0=(150, 214, 232), c1=(226, 248, 252), w=0.8, mode="v", gap=(98, 178, 210), grain=0.8)),
    "foam": sol((222, 244, 250), (255, 255, 255), 1.2),
    "lily": sol((78, 152, 74), (128, 196, 92), 1.0), "lotus": sol((244, 168, 196), (255, 220, 232), 1.4),
    "wicker": ("log", dict(c0=(130, 100, 66), c1=(182, 146, 98))),
    "bank": ("ruin", dict(c0=(150, 122, 86), c1=(186, 156, 112), moss=0.55)),
    "snag": ("log", dict(c0=(146, 134, 124), c1=(206, 196, 182))),
    "root": ("rootbark", dict()),
    "clay": sol((184, 108, 78), (222, 148, 108)),
    "pod": sol((255, 196, 96), (255, 236, 168)),
    "flag_a": sol((214, 84, 68), (236, 118, 92)), "flag_b": sol((236, 184, 76), (250, 214, 122)),
    "flag_c": sol((82, 142, 190), (122, 178, 214)), "flag_d": sol((240, 232, 214), (255, 250, 238)),
})
for _k in ("falls", "pond", "foam"):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.0)
B.FINISH["pod"] = dict(ao_amt=0.0, edge_amt=0.0)


class Site:
    def __init__(self, seed, art=TX):
        self.kits, self.seed = {}, seed
        self.rng = random.Random(seed)
        self.g = WT.Plant(seed + 500, art)
        self.extras = []          # functions returning ready-made objects
        self.weight = 1.0         # texture detail, relative to the other models in the pack
        self.pivot = {}

    def part(self, name):
        return self.kits.setdefault(name, B.Kit(name))

    @property
    def k(self):
        return self.part("Body")

    def rock(self, size, at, key="mossrock", yaw=None, tilt=0.0, bevel=0.09, kit=None):
        W1.blob(kit or self.k, self.rng, size, at, key, yaw, tilt, bevel)

    def ivy(self, c, r, n, size=2.4, cell="ivy", out=None):
        """n leaf clusters over a rough half-ball at c."""
        can = T.Canopy(Vector(c), Vector(r))
        for i in range(n):
            z = self.rng.uniform(-0.2, 1)
            a = self.rng.uniform(0, TAU)
            h = math.sqrt(max(0, 1 - z * z))
            d = V(h * math.cos(a), h * math.sin(a), z)
            if out is not None and d.dot(Vector(out)) < 0:
                d = -d
                d.z = abs(d.z)
            p = Vector(c) + V(d.x * r[0], d.y * r[1], d.z * r[2])
            if p.z > 0.15:
                self.g.card(p, can.normal(p), size * self.rng.uniform(0.8, 1.15), cell, can, double=True, cup=0.15)

    def hang(self, x, y, z, L, w, cell="willow_d"):
        """A curtain of trailing stems, growing out of a leafy tuft."""
        can = T.Canopy(V(x, y + 1, z - 1), V(w, 1.5, 2))
        for i in (-1, 1):
            c = V(x + i * w * 0.24, y - 0.12, z + self.rng.uniform(-0.1, 0.3))
            self.g.card(c, V(i * 0.3, -1, 0.5).normalized(), w * 0.62, "ivy" if cell == "willow_d" else "puff_m", can, double=True, cup=0.15)
        self.g.ribbon([V(x, y, z), V(x + 0.1, y - 0.15, z - L / 2), V(x, y - 0.1, z - L)], w, cell, V(1, 0, 0),
                      lambda q: V(0, -0.5, 0.85).normalized())


def ribbed(k, c, r, h, ribs, key, tilt=0.0):
    """A pumpkin."""
    n, M = ribs * 2, Matrix.Translation(c) @ Matrix.Rotation(tilt, 4, "X")
    rings = []
    for t, q in ((0.0, 0.35), (0.12, 0.8), (0.42, 1.0), (0.75, 0.84), (0.95, 0.42), (0.9, 0.12)):
        rings.append([M @ V(math.cos(TAU * i / n) * r * q * (1.0 if i % 2 else 0.87), math.sin(TAU * i / n) * r * q * (1.0 if i % 2 else 0.87), h * t)
                      for i in range(n)])
    k.loft(rings, key)
    k.tube([M @ V(0, 0, h * 0.86), M @ V(0.05 * r, 0, h * 1.15), M @ V(0.3 * r, 0, h * 1.3)], [r * 0.13, r * 0.09, r * 0.1], "stalk", 5)


# ===========================================================================
# Zone 1: Clover Meadow
# ===========================================================================

def beehives(s):
    k = s.k
    k.box((8.4, 3.0, 0.35), (0, 0, 1.45), "deck", 0.06)
    for x in (-3.5, 3.5):
        for y in (-1, 1):
            k.box((0.45, 0.45, 1.4), (x, y, 0.7), "oak_v", 0.05)
    for x, r, h in ((-2.7, 1.15, 2.5), (0.05, 1.3, 2.9), (2.75, 1.1, 2.3)):
        prof = []
        for i in range(8):                                  # coiled straw
            t = i / 8
            q = math.cos(t * 1.45) ** 0.6
            prof += [(r * q * 0.95, h * t), (r * q * 1.04, h * (t + 0.06))]
        k.lathe(prof + [(0, h)], 14, "straw_rope", at=(x, 0, 1.62))
        k.cyl(0.3, 0.12, (x, -r * 0.98, 2.05), "dark", 10, "Y")
        k.lathe([(0.16, 0), (0.2, 0.2), (0, 0.35)], 8, "oak", at=(x, 0, 1.6 + h))


def hayrick(s):
    k = s.k
    k.lathe([(3.0, 0), (3.6, 1.2), (4.1, 3.6), (4.2, 4.6), (3.6, 5.2)], 16, "hay")
    k.lathe([(4.75, 4.5), (4.6, 5.0), (3.3, 6.8), (1.7, 8.5), (0.5, 9.6), (0, 9.8)], 16, "thatch")
    for z, r in ((5.6, 4.32), (7.4, 2.88)):
        k.tube([(math.cos(TAU * i / 14) * r, math.sin(TAU * i / 14) * r, z) for i in range(14)], 0.1, "rope", 5, closed=True)
    k.tube([(0, 0, 9), (0, 0, 10.9)], [0.2, 0.14], "bark", 6)
    for x in (-0.75, 0.75):
        k.beam((x + 1.4, -5.3, 0), (x + 1.4, -3.6, 7.4), 0.26, 0.26, (0, -1, 0), "oak_v", 0.04)
    for i in range(6):
        t = (i + 0.6) / 6.4
        k.beam((0.65, -5.3 + 1.7 * t, 7.4 * t), (2.15, -5.3 + 1.7 * t, 7.4 * t), 0.2, 0.2, (0, 0, 1), "oak", 0.03)
    for i in range(7):
        a = s.rng.uniform(0, 6.28)
        s.rock((1.8, 1.5, 0.5), (math.cos(a) * 3.8, math.sin(a) * 3.8, 0), "hay")


def roundbales(s):
    def bale(c, r, w, yaw):
        M = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        s.k.lathe([(r * 0.93, -w / 2), (r, -w / 2 + 0.25), (r * 1.02, 0), (r, w / 2 - 0.25), (r * 0.93, w / 2)], 18, "hay", M=M)
        for e in (-1, 1):                                    # the rolled-up ends
            for q in (0.78, 0.5, 0.24):
                s.k.lathe([(r * q, 0), (r * q - 0.12, 0.12), (r * q - 0.26, 0)], 16, "bale_end", M=M @ Matrix.Translation((0, 0, e * w / 2)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "X"), caps=False)
        for z in (-0.9, 0.9):
            s.k.lathe([(r * 1.015, z - 0.07), (r * 1.045, z), (r * 1.015, z + 0.07)], 18, "rope", M=M, caps=False)
    bale((-2.5, 0, 2.3), 2.3, 3.7, 0.08)
    bale((2.4, 0.2, 2.3), 2.3, 3.7, -0.1)
    bale((0.0, 0.1, 6.0), 2.2, 3.6, 0.05)
    for x, y in ((-4.6, -1.4), (4.4, -1.8), (0.2, -2.2)):
        s.rock((2.0, 1.6, 0.4), (x, y, 0), "hay")


def stonewall(s):
    rng = s.rng
    for row, (z, h, d) in enumerate(((0, 1.1, 2.4), (0.95, 0.75, 2.05), (1.6, 0.95, 1.8))):
        x = -6.0 - (0.5 if row % 2 else 0)
        while x < 5.7:
            w = rng.uniform(1.0, 2.7)
            w = min(w, 6.1 - x)
            q = h * rng.uniform(0.82, 1.14)
            s.k.box((w - 0.08, d * rng.uniform(0.86, 1.08), q), (0, 0, 0), "drystone" if rng.random() < 0.7 else "ruin_warm", 0.2,
                    M=Matrix.Translation((x + w / 2, rng.uniform(-0.12, 0.12), z + q / 2)) @ Matrix.Rotation(rng.uniform(-0.07, 0.07), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Y"))
            x += w
    x = -5.8
    while x < 5.8:                                          # upright cap stones
        w = rng.uniform(0.6, 0.95)
        s.k.box((w, 1.5, rng.uniform(0.9, 1.25)), (0, 0, 0), "drystone", 0.18, M=Matrix.Translation((x + w / 2, rng.uniform(-0.08, 0.08), 2.9)) @ Matrix.Rotation(rng.uniform(-0.16, 0.16), 4, "Y"))
        x += w + 0.06


def stile(s):
    k = s.k
    for x in (-3.6, 3.6):
        k.tube([(x, 0, 0), (x, 0, 5.2)], [0.42, 0.36], "bark", 8)
        k.lathe([(0.42, 0), (0.5, 0.2), (0, 0.5)], 8, "oak", at=(x, 0, 5.1))
    for z in (1.5, 2.9, 4.2):
        k.tube([(-4.1, 0.1, z), (0, 0, z - 0.06), (4.1, 0.1, z)], [0.23, 0.27, 0.23], "logwall", 7)
    for i, (z, y) in enumerate(((1.0, 1.9), (2.2, 0.95))):
        for e in (-1, 1):
            k.box((3.2, 0.95, 0.28), (0, e * y, z), "deck", 0.06)
            for x in (-1.2, 1.2):
                k.box((0.4, 0.5, z), (x, e * y, z / 2 - 0.05), "oak_v", 0.05)


def scarecrow(s):
    k, rng = s.k, s.rng
    k.tube([(0, 0.1, 0), (0.1, 0.1, 4), (0, 0.1, 7.4)], [0.24, 0.2, 0.17], "bark", 7)
    k.tube([(-3.1, 0.1, 5.35), (0, 0.1, 5.5), (3.1, 0.1, 5.3)], [0.14, 0.17, 0.14], "bark", 6)
    k.lathe([(0.75, 0), (0.95, 0.6), (0.85, 1.8), (0.7, 2.5), (0.3, 2.75)], 10, "shirt", at=(0, 0, 3.0))
    k.lathe([(0.35, -1.5), (0.62, -0.7), (0.85, 0.2), (0.78, 0.5)], 10, "denim", at=(0, 0, 2.9))
    for e in (-1, 1):
        k.tube([(e * 0.5, 0, 5.35), (e * 1.7, 0.05, 5.4), (e * 2.6, 0.05, 5.3)], [0.42, 0.36, 0.42], "shirt", 8)
        for i in range(7):                                  # straw hands
            a = rng.uniform(-0.7, 0.7)
            k.tube([(e * 2.5, 0.05, 5.3), (e * (3.2 + rng.uniform(0, 0.3)), 0.05 + a * 0.5, 5.2 + rng.uniform(-0.5, 0.3))], [0.07, 0.03], "hay", 4)
        k.box((0.22, 0.12, 1.5), (e * 0.42, -0.82, 4.1), "denim", 0.03)
        k.cyl(0.1, 0.12, (e * 0.26, -0.88, 6.72), "dark", 8, "Y")
    k.lathe([(0.3, -0.75), (0.66, -0.45), (0.78, 0.1), (0.6, 0.6), (0, 0.8)], 12, "burlap", at=(0, 0, 6.5))
    k.tube([(-0.3, -0.76, 6.35), (0, -0.82, 6.24), (0.3, -0.76, 6.35)], 0.05, "dark", 4)
    k.lathe([(1.45, 0), (1.4, 0.12), (0.74, 0.22), (0.62, 1.0), (0.3, 1.25), (0, 1.2)], 14, "felt", at=(0, 0.05, 6.95))
    k.lathe([(0.76, 0.22), (0.78, 0.4), (0.72, 0.45)], 14, "flag_a", at=(0, 0.05, 6.95), caps=False)
    s.ivy((0, 0, 0), (1.2, 1.2, 0.7), 5, 1.5, "clover")


def signpost(s):
    k = s.k
    for a in range(5):
        s.rock((1.3, 1.1, 0.75), (math.cos(a * 1.26) * 0.9, math.sin(a * 1.26) * 0.9, 0))
    k.tube([(0, 0, 0), (0.08, 0, 4.5), (0, 0, 9.2)], [0.4, 0.34, 0.3], "bark", 8)
    k.lathe([(0.42, 0), (0.42, 0.2), (0, 0.65)], 8, "vane_red", at=(0, 0, 9.1))
    for z, e, yaw in ((7.9, 1, 0.14), (6.5, -1, -0.12), (5.1, 1, -0.2)):
        prof = [(-0.9, -0.55), (2.9, -0.55), (3.7, 0), (2.9, 0.55), (-0.9, 0.55)]
        M = Matrix.Translation((0, -0.42, z)) @ Matrix.Rotation(yaw * e, 4, "Z")
        k.prism([(e * x, zz) for x, zz in prof], -0.16, 0.16, "oak", axis="Y", bevel=0.06, M=M)


def pumpkins(s):
    k = s.k
    for x, y, r, h, key, t in ((0.3, 0.6, 2.1, 2.7, "pumpkin", 0.0), (-3.0, -0.4, 1.5, 1.8, "pumpkin", 0.1), (3.1, -0.7, 1.3, 2.2, "gourd", 0.0),
                               (-0.9, -2.2, 0.95, 1.2, "pumpkin", 0), (1.3, -2.4, 0.75, 0.8, "gourd", 0.2), (-3.4, 2.2, 1.0, 1.2, "gourd", 0), (3.6, 2.1, 1.2, 1.4, "pumpkin", 0)):
        ribbed(k, (x, y, 0.02), r, h, 8, key, t)
    pts = [(-4.6, 1.0), (-2.2, 1.6), (-1.6, -1.2), (0.6, -1.5), (2.2, 1.4), (4.6, 0.6)]
    k.tube([(x, y, 0.16) for x, y in pts], 0.12, "stalk", 5)
    dome = T.Canopy(V(0, 0, -4), V(8, 8, 5))
    for i in range(20):
        x, y = s.rng.uniform(-4.6, 4.6), s.rng.uniform(-3.2, 3.2)
        s.g.card(V(x, y, s.rng.uniform(0.35, 0.8)), V(s.rng.uniform(-0.4, 0.4), s.rng.uniform(-0.5, 0.2), 1).normalized(), 1.6, "ivy", dome, spin=s.rng.uniform(0, 6), double=True)


def windpump(s):
    """The meadow's landmark: a lattice wind pump. "Fan" turns on the game's Z axis."""
    k = s.k
    H, b0, b1 = 25.0, 4.6, 1.0
    at = lambda t: b0 + (b1 - b0) * t
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for cx, cy in corners:
        k.beam((cx * b0, cy * b0, 0.4), (cx * b1, cy * b1, H), 0.5, 0.5, (0, cy, 0), "timber_v", 0.06)
        k.box((1.7, 1.7, 1.0), (cx * b0, cy * b0, 0.5), "stone", 0.15)
    lv = (0.03, 0.3, 0.54, 0.75, 0.93)
    for i in range(4):
        for j in range(4):
            a, c = corners[j], corners[(j + 1) % 4]
            n = V(a[0] + c[0], a[1] + c[1], 0)
            q0, q1 = at(lv[i]), at(lv[i + 1])
            k.beam((a[0] * q0, a[1] * q0, H * lv[i]), (c[0] * q1, c[1] * q1, H * lv[i + 1]), 0.24, 0.2, n, "oak", 0)
            k.beam((c[0] * q0, c[1] * q0, H * lv[i]), (a[0] * q1, a[1] * q1, H * lv[i + 1]), 0.24, 0.2, n, "oak", 0)
            k.beam((a[0] * q1, a[1] * q1, H * lv[i + 1]), (c[0] * q1, c[1] * q1, H * lv[i + 1]), 0.32, 0.32, n, "timber", 0.04)
    k.box((4.6, 4.6, 0.3), (0, 0, H * 0.86), "deck", 0.05)
    k.box((1.5, 2.8, 1.5), (0, 0, H + 0.6), "vane_red", 0.15)
    k.beam((0, 1, H + 0.7), (0, 7.4, H + 1.0), 0.3, 0.3, (0, 0, 1), "timber", 0.04)
    k.prism([(5.0, H - 0.3), (8.2, H - 1.1), (8.2, H + 3.2), (5.0, H + 2.2)], -0.1, 0.1, "vane_red", axis="X", bevel=0.04)
    k.tube([(0, 0, 0.5), (0, 0, H)], 0.13, "metal", 6)
    # stone tank with water at the foot
    k.lathe([(2.6, 0), (2.7, 1.9), (2.2, 1.9), (2.15, 1.2), (0, 1.2)], 14, "stone", at=(0, 0, 0))
    k.lathe([(2.2, 1.55), (0, 1.56)], 14, "pond", caps=False)
    f = s.part("Fan")
    hub = V(0, -2.2, H + 0.7)
    M = Matrix.Translation(hub) @ Matrix.Rotation(math.pi / 2, 4, "X")
    f.lathe([(0, -1), (0.4, -1), (0.55, 0.1), (0.3, 0.5), (0, 0.6)], 10, "metal", M=M)
    for q in (2.6, 5.4):
        f.lathe([(q, -0.07), (q + 0.16, -0.07), (q + 0.16, 0.07), (q, 0.07)], 26, "metal", closed=True, M=M)
    n = 16
    for i in range(n):
        a = TAU * i / n
        R = M @ Matrix.Rotation(a, 4, "Z")
        p = lambda r, w, z: R @ V(r, w, z)
        q = [p(1.7, -0.25, 0.12), p(5.9, -0.85, 0.32), p(5.9, 0.75, -0.24), p(1.7, 0.25, -0.12)]
        nrm = (q[1] - q[0]).cross(q[3] - q[0]).normalized() * 0.05
        f.loft([[t + nrm for t in q], [t - nrm for t in q]], "vane_red" if i % 4 == 0 else "steel")
    s.pivot["Fan"] = hub


# ===========================================================================
# Zone 2: Willow Brook
# ===========================================================================

def pond(s):
    rng, k = s.rng, s.k
    n = 40
    R = lambda a: 1 + 0.10 * math.sin(2 * a + 0.6) + 0.07 * math.sin(3 * a + 2)
    ring = lambda q, z: [V(math.cos(TAU * i / n) * 14.6 * R(TAU * i / n) * q, math.sin(TAU * i / n) * 10.8 * R(TAU * i / n) * q, z) for i in range(n)]
    k.loft([ring(1.10, 0), ring(1.05, 0.45), ring(0.98, 0.75), ring(0.91, 0.3), ring(0.9, 0.05)], "bank", caps=False)
    w = s.part("Water")
    w.loft([ring(0.945, 0.42), ring(0.6, 0.44), ring(0.05, 0.45)], "pond")
    for i in range(24):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / 24
        if 1.0 < a < 1.6 or 3.7 < a < 4.2:                    # gaps to drink from
            continue
        r = rng.uniform(1.2, 2.9)
        s.rock((r * 1.3, r, r * 0.62), (math.cos(a) * 14.6 * R(a) * 1.02, math.sin(a) * 10.8 * R(a) * 1.02, 0.1), yaw=a)
    for x, y, r, y0 in ((-6, 2.4, 1.5, 0.3), (-3.9, 0.7, 1.1, 2), (-7.4, -0.8, 1.2, 4), (5.4, -3.2, 1.5, 1), (7.4, -1.4, 1.1, 5), (3.4, 4.6, 1.3, 2.4), (-1.0, -5.0, 1.2, 3)):
        m = 12                                              # lily pads with a notch
        pts = [V(x, y, 0.56)] + [V(x + math.cos(y0 + 0.28 + 5.72 * i / m) * r, y + math.sin(y0 + 0.28 + 5.72 * i / m) * r, 0.52 + 0.05 * (i % 2)) for i in range(m + 1)]
        k.loft([pts, [p + UP * 0.09 for p in pts]], "lily")
    for x, y in ((-5.7, 2.6), (5.7, -3.0), (3.2, 4.8)):
        for ring_i, (cnt, q, t) in enumerate(((7, 0.85, 0.45), (5, 0.6, 1.1))):
            for i in range(cnt):
                a = TAU * i / cnt + ring_i * 0.4
                d = V(math.cos(a), math.sin(a), 0)
                c = V(x, y, 0.66)
                sd = V(-d.y, d.x, 0) * q * 0.26
                tip = c + (d + UP * t).normalized() * q
                mid = c + (d + UP * t * 0.6).normalized() * q * 0.55
                k.loft([[c, c + UP * 0.03, c + UP * 0.02], [mid - sd, mid + UP * 0.07, mid + sd], [tip, tip + UP * 0.02, tip + V(0.01, 0, 0)]], "lotus")
        k.lathe([(0.2, 0), (0.16, 0.35), (0, 0.4)], 6, "flag_b", at=(x, y, 0.6))
    WT.upright(s.g, "reeds", ((-12.6, 4.6, 5.8, 3.6, 3), (-11, 6.4, 4.8, 3.2, 3), (11.8, 5.2, 5.4, 3.4, 3), (13.6, 2.8, 4.4, 3.0, 3), (-9.6, -7.0, 4.4, 3.0, 3), (9.4, 7.6, 4.2, 2.8, 2)))
    s.weight = 0.8


def footbridge(s):
    k = s.k
    z = lambda x: 0.35 + 2.7 * math.cos(x / 8.4 * math.pi / 2) ** 0.9 if abs(x) < 8.4 else 0.35
    n = 17
    for i in range(n):
        x = -7.7 + 15.4 * i / (n - 1)
        a = math.atan2(z(x + 0.1) - z(x - 0.1), 0.2)
        k.box((0.84, 5.6, 0.3), (0, 0, 0), "deck", 0.05, M=Matrix.Translation((x, s.rng.uniform(-0.08, 0.08), z(x))) @ Matrix.Rotation(-a, 4, "Y"))
    for e in (-1, 1):
        pts = [(x, e * 2.45, z(x) - 0.4) for x in [-7.8 + 15.6 * i / 10 for i in range(11)]]
        k.tube(pts, 0.36, "bark", 7)
        rail = [(x, e * 2.6, z(x) + 2.7) for x in [-7.2 + 14.4 * i / 8 for i in range(9)]]
        k.tube(rail, 0.22, "logwall", 7)
        k.tube([(p[0], p[1], p[2] - 1.2) for p in rail], 0.14, "logwall", 6)
        for i in range(5):
            x = -7.0 + 3.5 * i
            k.tube([(x, e * 2.6, z(x) - 0.3), (x, e * 2.6, z(x) + 3.1)], [0.28, 0.24], "bark", 7)
        for x in (-7.9, 7.9):
            s.rock((2.6, 2.4, 1.3), (x, e * 3.0, 0))


def rowboat(s):
    k = s.k
    xs = [(-5.4, 0.12, 0.9), (-4.4, 0.62, 0.35), (-2.4, 0.95, 0.1), (0, 1.05, 0.05), (2.6, 0.95, 0.1), (4.6, 0.72, 0.28)]
    def sec(x, w, z0, q=1.0, lift=0.0):
        top = 2.05 + 0.022 * x * x
        W = 2.3 * w * q
        return [V(x, -W, top), V(x, -W * 0.9, top * 0.55 + z0 * 0.45 + lift * 0.5), V(x, -W * 0.45, z0 + lift), V(x, W * 0.45, z0 + lift), V(x, W * 0.9, top * 0.55 + z0 * 0.45 + lift * 0.5), V(x, W, top)]
    out = [sec(*q) for q in xs]
    inn = [sec(x * 0.965, w, z, 0.86, 0.22) for x, w, z in xs]
    k.loft([o for o in out], "boat_teal", caps=True, closed=False) if False else None
    for A, key, rev in ((out, "boat_teal", False), (inn, "boat_in", True)):
        vr = [[k.bm.verts.new(p) for p in r] for r in A]
        for i in range(len(vr) - 1):
            for j in range(5):
                f = k.bm.faces.new((vr[i][j], vr[i][j + 1], vr[i + 1][j + 1], vr[i + 1][j]))
                f.material_index = k.mi(key)
        f = k.bm.faces.new(vr[-1])
        f.material_index = k.mi(key)
        if A is out:
            ov = vr
        else:
            for j in (0, 5):                                # close the top edge between skin and lining
                for i in range(len(vr) - 1):
                    f = k.bm.faces.new((ov[i][j], ov[i + 1][j], vr[i + 1][j], vr[i][j]))
                    f.material_index = k.mi("trim_cream")
            f = k.bm.faces.new(ov[-1][:1] + vr[-1][:] + ov[-1][5:]) if False else None
    for e in (-1, 1):
        k.tube([(x * 1.0, e * 2.3 * w, 2.1 + 0.022 * x * x) for x, w, _ in xs], 0.15, "trim_cream", 6)
    k.tube([(4.62, -1.66, 2.55), (4.62, 1.66, 2.55)], 0.17, "trim_cream", 6)
    for x, w in ((-2.7, 3.6), (0.3, 4.2), (3.2, 3.7)):
        k.box((0.95, w, 0.18), (x, 0, 1.45), "oak", 0.04)
    for e in (-1, 1):
        k.tube([(-3.4, e * 0.7, 1.75), (3.4, e * 1.2, 2.0)], 0.1, "oak", 6)
        k.box((1.6, 0.55, 0.1), (4.0, e * 1.25, 2.04), "oak", 0.03)
    k.tube([(-5.3, 0, 1.9), (-5.9, -0.6, 0.6), (-6.4, -1.6, 0.12), (-5.2, -2.4, 0.1)], 0.09, "rope", 5)
    for x in (-3.0, 3.0):
        k.box((0.5, 3.4, 0.5), (x, 0, 0.22), "timber", 0.06)
    s.weight = 1.1


def jetty(s):
    k = s.k
    for i in range(12):
        k.box((6.2 + s.rng.uniform(-0.2, 0.2), 0.92, 0.28), (0, -5.5 + i, 2.0), "deck", 0.05, rz=s.rng.uniform(-0.015, 0.015))
    for x in (-2.8, 2.8):
        k.box((0.4, 11.8, 0.45), (x, 0, 1.66), "timber", 0.05)
        for y in (-5.2, 0, 5.2):
            k.tube([(x * 1.08, y, 0), (x * 1.08, y, 3.5 if y else 2.9)], [0.42, 0.36], "bark", 8)
            k.lathe([(0.4, 0), (0.4, 0.12), (0, 0.22)], 8, "endgrain", at=(x * 1.08, y, 3.45 if y else 2.85))
        k.tube([(x * 1.08, -5.2, 3.2), (x * 1.08, -2.6, 2.6), (x * 1.08, 0, 2.7), (x * 1.08, 2.6, 2.6), (x * 1.08, 5.2, 3.2)], 0.1, "rope", 5)
    k.tube([(3.0, -5.2, 3.4), (3.0, -5.2, 7.2), (2.4, -5.6, 7.9), (1.6, -6.0, 7.7)], [0.22, 0.2, 0.16, 0.12], "bark", 6)
    k.lathe([(0, 1.0), (0.55, 0.7), (0.45, 0.62)], 8, "metal", at=(1.6, -6.0, 6.3))
    k.lathe([(0.45, -0.1), (0.5, 0.05), (0, 0.05)], 8, "metal", at=(1.6, -6.0, 6.3))
    k.tube([(1.6, -6.0, 7.75), (1.6, -6.0, 7.2)], 0.05, "metal", 5)
    s.part("Glow").lathe([(0, 0.02), (0.36, 0.02), (0.36, 0.66), (0, 0.66)], 8, "pod", at=(1.6, -6.0, 6.3))
    k.lathe([(0.8, 0), (0.9, 0.7), (0.72, 1.1), (0.62, 1.1), (0.6, 0.3), (0, 0.3)], 10, "wicker", at=(-1.7, 3.6, 2.12))


def mossylog(s):
    k, rng = s.k, s.rng
    k.tube([(-6.6, 0.3, 1.5), (-3, 0, 1.6), (1, 0.1, 1.7), (4.8, -0.2, 1.9)], [1.35, 1.5, 1.6, 1.85], "bark", 12)
    k.lathe([(1.34, 0), (1.36, 0.1), (0, 0.12)], 12, "endgrain", M=Matrix.Translation((-6.6, 0.3, 1.5)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"))
    for i in range(9):                                      # the torn-up root plate
        a = TAU * i / 9
        L = rng.uniform(2.0, 3.6)
        d = V(0, math.cos(a), math.sin(a))
        e = V(5.8, 0, 2.2) + d * L
        e.z = max(e.z, 0.1)
        k.tube([V(4.3, -0.1, 1.9), V(5.4, 0, 2.0) + d * L * 0.45, e + V(rng.uniform(-0.2, 0.9), 0, 0)], [1.0, 0.55, 0.14], "bark", 6)
    k.tube([(-1.6, -0.6, 2.6), (-1.9, -1.4, 4.2), (-1.3, -1.8, 5.4)], [0.55, 0.36, 0.2], "bark", 7)
    for x, w, l in ((-4.4, 2.1, 3.2), (-0.2, 2.5, 4.0), (3.0, 2.4, 2.4)):
        s.rock((l, w, 0.8), (x, 0.1, 2.75), "leafy", bevel=0.2)
    for p in ((-2.6, 0.5, 3.1), (1.6, -0.2, 3.3)):
        WT.fronds(s.g, p, 7, 2.6, 1.1, 1.2)
    WT.fronds(s.g, (-4.6, -2.2, 0), 8, 2.8, 1.2, 1.3)
    s.ivy((1.6, -1.3, 0.6), (2.4, 0.9, 1.6), 9, 1.6, out=(0, -1, 0))


def steppingstones(s):
    for i, (x, y, r) in enumerate(((-5.4, -0.9, 1.7), (-3.0, 0.8, 1.9), (-0.4, -0.5, 2.1), (2.2, 0.9, 1.8), (4.8, -0.4, 1.9))):
        n = 9
        j = [s.rng.uniform(0.86, 1.1) for _ in range(n)]
        ring = lambda q, z: [V(x + math.cos(TAU * a / n) * r * j[a] * q, y + math.sin(TAU * a / n) * r * 0.86 * j[a] * q, z) for a in range(n)]
        s.k.loft([ring(1.05, 0), ring(1.0, 0.55), ring(0.88, 0.75)], "ruin")
    for x, y in ((-4.4, 1.8), (1.0, -2.2), (5.8, 1.6)):
        s.rock((1.4, 1.1, 0.7), (x, y, 0))
    WT.upright(s.g, "grass", ((-6.4, 1.4, 1.8, 1.6, 2), (0.8, 2.4, 1.8, 1.7, 2), (3.8, -2.2, 1.7, 1.6, 2)))


def willowarch(s):
    """A living arch of woven branches, 11 studs clear."""
    k, rng = s.k, s.rng
    def P(t, y, q):
        a = math.pi * (1 - t)
        return V(math.cos(a) * (6.4 + q), y, 3.8 + math.sin(a) * (6.2 + q)) if 0 < t < 1 else V(math.cos(a) * (6.4 + q), y, 0)
    for j in range(6):
        ph, sg = j * TAU / 6, 1 if j % 2 else -1
        pts = []
        for i in range(17):
            t = i / 16
            tt = min(max(t, 0.0001), 0.9999)
            a = ph + sg * t * 8
            pts.append(P(tt, math.cos(a) * 1.0, math.sin(a) * 0.5))
        k.tube([V(pts[0].x, pts[0].y * 1.2, 0)] + pts + [V(pts[-1].x, pts[-1].y * 1.2, 0)], [0.42] + [0.32 - 0.1 * math.sin(math.pi * i / 16) for i in range(17)] + [0.42], "wicker", 6)
    can = T.Canopy(V(0, 0, 4), V(7.8, 3, 7))
    for i in range(54):
        t = 0.1 + 0.8 * (i + 0.5) / 54
        a = rng.uniform(0, math.pi)
        c = P(t, math.cos(a) * 1.5, 0.75 * math.sin(a) + 0.25)
        s.g.card(c, (can.normal(c) + V(0, math.cos(a) * 0.8, 0)).normalized(), 2.3 * rng.uniform(0.8, 1.15), "puff_l" if t > 0.3 and t < 0.7 else "puff_m", can, double=True)
    for x, L in ((-4.4, 2.6), (-2.6, 2.0), (0.3, 1.7), (2.4, 2.1), (4.5, 2.8)):
        s.hang(x, -0.9, 3.7 + 6.2 * math.sqrt(max(0, 1 - (x / 6.4) ** 2)), L, 1.8, "willow_l")
    for e in (-1, 1):
        s.ivy((e * 7.0, 0, 0), (1.3, 1.7, 1.3), 9, 1.7, "clover")
        s.rock((1.7, 1.4, 0.9), (e * 8.0, -1.3, 0))


# ===========================================================================
# Zone 3: Mossy Ruins
# ===========================================================================

def drum(k, M, r, h, key="ruin", n=20, tip=None):
    """A fluted column drum; tip(i) gives a broken top edge."""
    q = lambda i: r * (1.0 if i % 2 else 0.86)
    a = [M @ V(math.cos(TAU * i / n) * q(i), math.sin(TAU * i / n) * q(i), 0) for i in range(n)]
    b = [M @ V(math.cos(TAU * i / n) * q(i), math.sin(TAU * i / n) * q(i), h + (tip(i) if tip else 0)) for i in range(n)]
    k.loft([a, b], key)


def column(s):
    k = s.k
    k.box((5.0, 5.0, 0.8), (0, 0, 0.4), "ruin", 0.14)
    k.box((4.1, 4.1, 0.7), (0, 0, 1.1), "ruin", 0.12)
    k.lathe([(1.95, 0), (2.0, 0.35), (1.65, 0.6)], 16, "ruin", at=(0, 0, 1.4))
    z = 2.0
    for i, h in enumerate((3.6, 3.4, 3.2)):
        M = Matrix.Translation((0.05 * i, 0, z)) @ Matrix.Rotation(i * 0.13, 4, "Z")
        drum(k, M, 1.55 - 0.05 * i, h - 0.06, tip=(lambda j: 0.9 * math.sin(j * TAU / 20 + 1) + 0.18 * math.sin(j * 1.9)) if i == 2 else None)
        z += h
    for x, y, r in ((2.6, -2.2, 1.6), (-2.9, -1.5, 1.2), (1.2, -3.0, 0.9)):
        s.rock((r * 1.2, r, r * 0.8), (x, y, 0), "ruin")
    s.ivy((-0.6, -0.9, 1.6), (1.6, 1.4, 5.2), 26, 1.7, out=(-0.6, -1, 0))


def columnfallen(s):
    k = s.k
    x = -7.0
    for i, (h, gap, yaw) in enumerate(((3.6, 0.35, 0.05), (3.4, 0.9, -0.12), (3.2, 0.3, 0.16))):
        M = Matrix.Translation((x, 0.4 * math.sin(i * 2), 1.5)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
        drum(k, M, 1.55, h, tip=(lambda j: 0.5 * math.sin(j * TAU / 20)) if i == 0 else None)
        x += h + gap
    k.box((3.4, 3.4, 0.9), (0, 0, 0), "ruin", 0.14, M=Matrix.Translation((6.0, -0.4, 1.7)) @ Matrix.Rotation(1.2, 4, "Y") @ Matrix.Rotation(0.2, 4, "Z"))
    for a, b, r in ((-5, -2.4, 1.3), (-0.4, 2.3, 1.6), (3.4, -2.3, 1.1), (7.2, 1.7, 1.2)):
        s.rock((r * 1.3, r, r * 0.7), (a, b, 0), "ruin")
    s.ivy((-1.4, 0, 1.4), (2.6, 1.7, 1.9), 16, 1.7)
    WT.fronds(s.g, (2.4, 1.6, 0), 8, 2.8, 1.2, 1.2)


def standingstones(s):
    for x, y, w, d, h, yaw, t in ((-4.6, 0.6, 4.2, 2.6, 10.0, 0.25, 0.05), (0.3, 1.4, 4.8, 2.8, 13.4, -0.05, -0.03), (5.0, 0.2, 4.0, 2.5, 8.6, -0.3, -0.07)):
        s.rock((w, d, h), (x, y, 0), "ruin", yaw=yaw, tilt=t, bevel=0.12)
    for x, y, r in ((-2.2, -2.2, 1.7), (2.8, -2.4, 1.3), (-6.6, -1.6, 1.2), (7.0, -1.4, 1.5)):
        s.rock((r * 1.3, r, r * 0.6), (x, y, 0), "ruin")
    s.ivy((-4.8, -0.2, 0.4), (2.2, 1.6, 3.2), 14, 1.9, out=(0, -1, 0))
    WT.upright(s.g, "grass", ((-0.6, -1.4, 2.2, 1.9, 3), (3.6, -1.6, 1.9, 1.7, 2)))


def stonewell(s):
    k = s.k
    for row in range(4):
        n = 11
        for i in range(n):
            a = TAU * (i + 0.5 * (row % 2)) / n
            k.box((1.75, 0.95, 0.82), (0, 0, 0), "ruin", 0.12, M=Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -2.8, 0.42 + row * 0.8)) @ Matrix.Rotation(s.rng.uniform(-0.05, 0.05), 4, "Z"))
    k.lathe([(3.6, 3.2), (3.7, 3.35), (3.6, 3.75), (2.3, 3.75), (2.3, 3.2)], 16, "ruin_warm", closed=True)
    k.lathe([(2.42, 0.1), (2.42, 3.4)], 16, "dark", caps=False)
    s.part("Water").lathe([(2.45, 2.2), (0, 2.22)], 16, "pond", caps=False)
    for e in (-1, 1):
        k.box((1.0, 1.1, 5.0), (e * 2.95, 0, 6.0), "ruin", 0.14)
        k.box((1.4, 1.5, 0.5), (e * 2.95, 0, 8.6), "ruin_warm", 0.1)
    k.box((7.6, 1.2, 1.0), (0, 0, 9.3), "ruin", 0.16, M=Matrix.Rotation(0.02, 4, "Y"))
    k.tube([(-2.6, 0, 7.1), (2.6, 0, 7.1)], 0.25, "bark", 7)
    k.lathe([(0.42, -0.7), (0.42, 0.7)], 9, "rope", M=Matrix.Translation((0, 0, 7.1)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.tube([(0.3, -0.4, 7.1), (0.3, -0.42, 5.2)], 0.07, "rope", 5)
    k.lathe([(0.5, 0), (0.66, 1.0), (0.56, 1.0), (0.45, 0.2), (0, 0.2)], 10, "oak_v", at=(0.3, -0.42, 4.0))
    s.ivy((2.7, -0.3, 4.6), (1.1, 1.2, 4.2), 16, 1.6, out=(0.6, -1, 0))
    s.rock((2.0, 1.6, 1.0), (-3.7, -2.4, 0), "ruin")
    s.rock((1.5, 1.3, 0.8), (3.6, -2.7, 0), "ruin")


def ruinsteps(s):
    k = s.k
    for i in range(6):
        h = 0.95 * (i + 1)
        w = 9.4 if i < 4 else (8.0 if i == 4 else 6.4)
        x = 0 if i < 4 else (-0.7 if i == 4 else -1.5)
        k.box((w, 1.9, h), (x, -4.4 + 1.62 * i, h / 2), "ruin", 0.13)
    for e in (-1, 1):
        for i, (y, h) in enumerate(((-4.0, 2.2), (-1.2, 4.2), (1.6, 6.4), (4.4, 7.4 if e < 0 else 4.0))):
            k.box((1.5, 2.72, h), (e * 5.3, y, h / 2), "ruin_warm" if i % 2 else "ruin", 0.16)
    k.lathe([(0.95, 0), (1.1, 0.3), (0.55, 0.6), (0.6, 0.9), (1.05, 1.5), (0.9, 2.1), (0, 2.2)], 12, "ruin_warm", at=(-5.3, -4.0, 2.15))
    for a, b, r in ((4.4, 5.4, 2.6), (2.0, 5.0, 2.0), (6.6, -5.0, 1.5), (3.0, -5.9, 1.1)):
        s.rock((r * 1.2, r, r * 0.8), (a, b, 0), "ruin")
    s.ivy((5.6, 0.4, 1.4), (1.2, 4.0, 4.4), 24, 2.0, out=(0.6, -0.4, 0))
    s.ivy((-5.6, 3.6, 4.4), (1.2, 2.0, 3.2), 12, 1.9, out=(-0.5, -0.5, 0.5))
    WT.fronds(s.g, (-1.0, 6.0, 0), 8, 3.4, 1.4, 1.5)


def urn(s):
    k = s.k
    k.box((3.4, 3.4, 0.7), (0, 0, 0.35), "ruin", 0.13)
    k.box((2.5, 2.5, 1.1), (0, 0, 1.2), "ruin", 0.12)
    k.lathe([(0.75, 0), (0.6, 0.35), (1.35, 1.2), (1.6, 2.0), (1.35, 2.7), (1.2, 2.9), (1.5, 3.15), (1.2, 3.15), (1.05, 2.8), (0, 2.75)], 14, "clay", at=(0, 0, 1.72))
    for e in (-1, 1):
        k.tube([(e * 1.4, 0, 3.0), (e * 2.0, 0, 3.6), (e * 1.7, 0, 4.4), (e * 1.25, 0, 4.5)], 0.17, "clay", 6)
    WT.fronds(s.g, (0, 0, 4.6), 9, 2.7, 1.2, 1.5)
    for x, L in ((-0.8, 2.2), (0.7, 3.0)):
        s.hang(x, -1.3, 4.9, L, 1.1)
    s.rock((1.3, 1.1, 0.7), (1.9, -1.7, 0), "ruin")


def ruinarch(s):
    """The ruins' landmark: one great pointed arch to walk under (15 studs clear), between two broken walls."""
    k, rng = s.k, s.rng
    D = 3.4

    def pier(x, h, w=3.2):
        k.box((w + 1.4, 5.2, 1.2), (x, 0, 0.6), "ruin", 0.18)
        k.box((w + 0.7, 4.4, 0.9), (x, 0, 1.6), "ruin_warm", 0.14)
        z = 2.0
        while z < h - 0.4:
            q = rng.uniform(1.7, 2.3)
            k.box((w + rng.uniform(-0.1, 0.15), D + rng.uniform(-0.1, 0.15), q - 0.06), (x + rng.uniform(-0.05, 0.05), 0, z + q / 2), "ruin", 0.16)
            z += q

    def course(x0, x1, z0, z1):
        x = x0
        while x < x1 - 0.5:
            w = min(rng.uniform(2.0, 3.2), x1 - x)
            k.box((w - 0.05, D, z1 - z0), (x + w / 2, rng.uniform(-0.06, 0.06), (z0 + z1) / 2), "ruin", 0.16)
            x += w

    def ribs(cx, half, spring, e, n, m):
        """n of the m stones of one side (e) of a pointed arch."""
        f = lambda t: V(cx + e * (half - 2 * half * (1 - math.cos(t))), 0, spring + 2 * half * math.sin(t))
        for i in range(n):
            a, c = f(i / m * math.pi / 3), f((i + 1) / m * math.pi / 3)
            d = (c - a).normalized()
            nrm = V(-d.z, 0, d.x) * (1 if e < 0 else -1)
            k.beam(a + nrm * 0.8, c + nrm * 0.8, D + 0.5, 1.7, nrm, "ruin_warm" if i % 2 else "ruin", 0.13, ext=0.07)

    pier(-9.9, 19.4)
    pier(9.9, 17.4)
    pier(-17.2, 14.6, 2.8)
    pier(17.2, 6.4, 2.8)
    for e in (-1, 1):
        ribs(0, 8.1, 8.2, e, 9, 9)
    ribs(-13.6, 2.2, 10.4, -1, 4, 4)
    ribs(-13.6, 2.2, 10.4, 1, 4, 4)
    # masonry over the arch, stepping down towards the right
    course(-18.6, -9.0, 15.6, 17.6)
    course(-11.4, -6.4, 17.6, 19.7)
    course(-11.4, -4.6, 19.7, 21.7)
    course(-10.6, 4.8, 23.8, 25.6)
    course(-8.8, -2.6, 25.6, 27.2)
    course(-9.8, -2.8, 21.7, 23.8)
    course(2.8, 10.2, 21.7, 23.8)
    course(4.6, 11.4, 19.7, 21.7)
    course(6.4, 11.4, 17.6, 19.7)
    for x, y, sz, yaw in ((13.2, -1.6, 2.8, 0.5), (14.4, 2.4, 2.2, 1.0), (19.2, -3.0, 1.9, 0.7), (12.6, -4.4, 1.6, 0.1), (-13.6, 1.8, 2.0, 0.3)):
        k.box((sz * 1.3, sz, sz * 0.8), (x, y, sz * 0.38), "ruin", 0.16, rz=yaw)
    for x, y, r in ((-19.6, -2.8, 2.0), (-12.6, -3.6, 1.6), (15.8, -4.2, 2.0)):
        s.rock((r * 1.3, r, r * 0.7), (x, y, 0), "ruin")
    s.ivy((-10.8, -0.9, 8), (1.9, 1.6, 13), 40, 2.5, out=(-0.4, -1, 0))
    s.ivy((10.4, -0.9, 8), (1.9, 1.6, 9.5), 28, 2.4, out=(0.3, -1, 0))
    s.ivy((-17.6, -0.4, 6), (1.8, 1.8, 8.4), 20, 2.4, out=(-0.6, -1, 0))
    s.ivy((-5.0, 0, 26), (5.0, 1.9, 2.0), 16, 2.7)
    for x, z, L in ((-6.6, 21.6, 5.4), (-3.8, 24.4, 4.8), (-0.6, 24.6, 3.6), (3.2, 24.0, 4.6), (6.4, 21.4, 6.0), (-14.6, 15.8, 3.4)):
        s.hang(x, -1.95, z, L, 2.7)
    WT.fronds(s.g, (14.8, -3.0, 0), 9, 3.4, 1.5, 1.2)
    WT.fronds(s.g, (-14.4, -2.6, 0), 9, 3.2, 1.4, 1.2)
    s.weight = 0.6


# ===========================================================================
# Zone 4: Windy Highlands
# ===========================================================================

def cairn(s):
    z, r = 0.0, 3.0
    for i in range(7):
        h = 1.35 - 0.07 * i
        s.rock((r * 2, r * 1.8, h), (s.rng.uniform(-0.15, 0.15), s.rng.uniform(-0.15, 0.15), z), "highrock", yaw=i * 1.1, bevel=0.14)
        z += h * 0.86
        r *= 0.79
    for a in (0.4, 2.2, 3.7, 5.2):
        s.rock((1.4, 1.1, 0.8), (math.cos(a) * 3.2, math.sin(a) * 3.0, 0), "highrock")


def bigboulders(s):
    for x, y, a, b, c in ((-2.4, 1.6, 9.5, 8.4, 11), (4.6, 0.8, 7.4, 7.4, 7.4), (-6.6, -1.6, 5, 5, 4.4), (1.4, -3.6, 5, 4.4, 3.6), (7.4, -3.4, 3, 3, 2), (-3.4, -4.8, 2.4, 2.2, 1.5)):
        s.rock((a, b, c), (x, y, 0), "highrock")
    s.ivy((1.2, -1.6, 3.4), (2.2, 1.4, 2.2), 8, 2.0, "needles")
    WT.upright(s.g, "grass", ((4.8, -4.2, 2.6, 2.2, 3), (-5.4, -4.6, 2.2, 1.9, 3)))


def balancedrock(s):
    s.rock((8.4, 7.4, 3.4), (0, 0, 0), "highrock")
    s.rock((4.2, 3.8, 3.6), (0.2, 0, 2.9), "highrock", bevel=0.13)
    s.rock((2.9, 2.7, 1.9), (0.0, 0, 6.0), "highrock", bevel=0.13)
    k = s.k
    n = 7                                                   # the big one: blocky, tapering to its foot
    f = s.rng.uniform
    ring = lambda q, z, dx: [V(dx + math.cos(TAU * i / n) * 5.0 * q * f(0.88, 1.12), math.sin(TAU * i / n) * 4.4 * q * f(0.88, 1.12), z + q * f(-0.5, 0.5)) for i in range(n)]
    k.loft([ring(0.36, 7.7, 0), ring(1.0, 10.2, 0.3), ring(0.92, 12.4, 0.2), ring(0.55, 14.0, -0.3)], "highrock", bevel=0.3)
    for x, y, r in ((-4.6, -2.8, 1.8), (4.4, -3.0, 2.2), (0.4, -4.2, 1.2)):
        s.rock((r * 1.3, r, r * 0.7), (x, y, 0), "highrock")
    WT.upright(s.g, "grass", ((-2.6, -4.2, 2.2, 1.9, 3), (5.6, -1.4, 2.4, 2.0, 3)))


def pennants(s):
    k = s.k
    tops = []
    for x, h, lean in ((-6, 13.4, -0.5), (6, 11.4, 0.6)):
        k.tube([(x, 0, 0), (x + lean * 0.3, 0, h * 0.5), (x + lean, 0, h)], [0.4, 0.32, 0.22], "snag", 8)
        k.lathe([(0.3, 0), (0.36, 0.25), (0, 0.6)], 8, "flag_b", at=(x + lean, 0, h))
        tops.append(V(x + lean, 0, h - 0.4))
        for a in range(4):
            s.rock((1.5, 1.2, 0.9), (x + math.cos(a * 1.57 + 0.5) * 1.0, math.sin(a * 1.57 + 0.5) * 0.9, 0), "highrock")
    for row, (dz, sag, n) in enumerate(((0, 2.6, 9), (-2.8, 1.9, 8))):
        a, b = tops[0] + UP * dz, tops[1] + UP * dz
        P = lambda t: a.lerp(b, t) - UP * sag * 4 * t * (1 - t)
        k.tube([P(i / 12) for i in range(13)], 0.07, "rope", 5)
        for i in range(n):
            t = (i + 0.7) / (n + 0.4)
            c = P(t)
            blow = V(0, 0.45 + 0.35 * math.sin(i * 1.7), 0)
            q = [P(t - 0.034), P(t + 0.034), c - UP * 1.55 + blow + V(0.25, 0, 0)]
            o = V(0, 0.05, 0)
            k.loft([[p - o for p in q], [p + o for p in q]], ("flag_a", "flag_b", "flag_c", "flag_d")[(i + row) % 4])


def snag(s):
    k = s.k
    k.tube([(-1.6, 0, 0), (-1.4, 0, 1.0), (-0.8, 0.1, 5), (0.6, 0, 9), (1.4, 0, 12.4), (2.8, 0.2, 15)], [1.7, 1.15, 0.9, 0.7, 0.42, 0.12], "snag", 10)
    for pts, r in ((((-0.6, 0, 6), (-3.0, -0.4, 8.2), (-4.0, -0.3, 11)), 0.5), (((0.4, 0, 8.4), (3.0, 0.6, 9.4), (5.6, 0.5, 11.2)), 0.45),
                   (((1.0, 0, 10.4), (-0.4, 0.8, 12.4), (-0.6, 1.0, 14.2)), 0.32), (((2.8, 0.5, 9.3), (4.2, -0.8, 9.6), (5.4, -1.8, 10.6)), 0.25), (((-3.0, -0.4, 8.2), (-4.6, 0.6, 8.8), (-5.4, 1.0, 9.8)), 0.25)):
        k.tube(pts, [r, r * 0.68, r * 0.18], "snag", 7)
    for i in range(6):
        a = i * TAU / 6 + 0.3
        d = V(math.cos(a), math.sin(a), 0)
        k.tube([V(-1.6, 0, 1.2) + d * 0.5, V(-1.6, 0, 0.55) + d * 1.7, V(-1.6, 0, 0.05) + d * s.rng.uniform(2.6, 3.6)], [0.6, 0.45, 0.12], "snag", 6)
    k.cyl(0.42, 0.2, (-0.85, -0.98, 4.8), "dark", 9, "Y")
    WT.upright(s.g, "grass", ((-3.4, -1.6, 2.4, 2.0, 3), (0.8, -1.4, 2.0, 1.8, 3)))


def watchtower(s):
    """The highlands' landmark: a round tower with its crown broken open."""
    k, rng = s.k, s.rng
    n, z, row = 18, 0.0, 0
    top = lambda a: 27 + 6.5 * math.cos(a - 2.2) + 1.6 * math.sin(3 * a)      # tall at the back left, broken towards the front right
    while z < 34:
        h = 2.1
        R = 8.2 - 1.5 * min(1, z / 26) + (0.55 if z < 2 else 0)
        for i in range(n):
            a = TAU * (i + 0.5 * (row % 2)) / n
            if z + h * 0.4 > top(a):
                continue
            front = abs((a - 1.5 * math.pi + math.pi) % TAU - math.pi)
            if front < 0.46 and z < 8:                       # doorway
                continue
            if z > 13 and z < 16.5 and (front < 0.2 or abs((a - 0.35 + math.pi) % TAU - math.pi) < 0.2):
                continue
            w = TAU * R / n
            k.box((w * 1.03, 2.0, h - 0.05), (0, 0, 0), "drystone" if rng.random() < 0.72 else "ruin_warm", 0.15,
                  M=Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Translation((0, -R + rng.uniform(-0.1, 0.1), z + h / 2)))
        z += h
        row += 1
    k.lathe([(6.6, 0.1), (5.4, 19)], n, "dark", caps=False)
    k.lathe([(5.6, 18.7), (5.6, 19.3)], n, "deck")
    for x in (-3.1, 3.1):                                    # door frame
        k.box((1.6, 2.7, 7.6), (x, -8.2, 3.8), "ruin", 0.16)
    k.box((7.6, 2.8, 1.5), (0, -8.2, 8.2), "ruin", 0.2)
    k.box((4.8, 0.4, 7.4), (0, -7.3, 3.7), "door_oak", 0.05)
    for z0 in (2.0, 5.6):
        k.box((4.7, 0.2, 0.4), (0, -7.56, z0), "metal", 0.04)
    for a, L in ((0.6, 7.6), (1.5, 8.6)):                      # charred-looking old floor beams poking out
        d = V(math.cos(a), math.sin(a), 0)
        k.beam(d * -3 + UP * 20.4, d * L + UP * 21.2, 0.7, 0.7, (0, 0, 1), "timber", 0.08)
    k.tube([(-5.0, 4.0, 19), (-5.2, 4.2, 36.5)], [0.3, 0.2], "timber", 7)
    k.loft([[V(-5.2, 4.15, 35.8), V(-1.2, 4.4, 35.2), V(-2.4, 4.3, 34.4), V(-0.9, 4.6, 33.4), V(-5.2, 4.15, 33.2)],
            [V(-5.2, 4.3, 35.8), V(-1.2, 4.55, 35.2), V(-2.4, 4.45, 34.4), V(-0.9, 4.75, 33.4), V(-5.2, 4.3, 33.2)]], "flag_a")
    for i, (w, h) in enumerate(((7.0, 0.5), (5.6, 1.0))):
        k.box((w, 1.5, h), (0, -10.8 + 1.2 * i, h / 2), "ruin", 0.12)
    for x, y, q in ((7.6, -7.4, 3.0), (9.6, -4.6, 2.3), (5.2, -9.8, 2.0), (9.8, 0.4, 2.0), (-9.2, -4.6, 2.2)):
        k.box((q * 1.2, q, q * 0.85), (x, y, q * 0.4), "drystone", 0.18, rz=rng.uniform(0, 3))
    for x, y, r in ((-7.6, -7.6, 3.2), (8.6, 4.8, 3.6), (-9.6, 3.4, 3.4), (3.6, 9.4, 3.0)):
        s.rock((r * 1.3, r, r * 0.75), (x, y, 0), "highrock")
    s.ivy((-6.2, -5.2, 5), (2.6, 2.4, 11), 36, 2.6, out=(-0.7, -0.8, 0))
    s.weight = 0.58


def waterfall(s):
    k, rng = s.k, s.rng
    for x, y, a, b, c in ((-13, 2, 14, 13, 24), (-6.4, 4.5, 9, 10, 32), (13, 2, 14, 13, 21), (6.8, 4.5, 9, 10, 30), (0, 6.5, 12, 8, 28.5), (-17, -2.5, 8, 8, 11),
                          (17, -2.5, 8, 8, 9), (-9.4, -3.4, 7, 6, 9), (10, -3.6, 7, 6, 8)):
        s.rock((a, b, c), (x, y, 0), "highrock")
    w = s.part("Water")
    def sheet(x0, x1, pts, key):
        n = 6
        rows = [[V(x0 + (x1 - x0) * i / n + 0.25 * math.sin(i * 2 + j), y - 0.55 * math.sin(math.pi * i / n) - 0.18 * (i % 2), z) for i in range(n + 1)] for j, (y, z) in enumerate(pts)]
        back = [[V(p.x, p.y + 0.5, p.z - 0.02) for p in r] for r in rows]
        w.loft([r + list(reversed(b)) for r, b in zip(rows, back)], key)
    sheet(-3.5, 3.5, ((6, 28.9), (2.6, 28.9), (0.6, 27.6), (0.0, 22), (-0.3, 15.2)), "falls")
    s.rock((9.4, 5.4, 14.8), (0, 1.6, 0), "highrock", yaw=0.0)
    for x, y, a, b, c in ((-4.7, 2.2, 3.6, 6, 29.8), (4.8, 2.0, 3.6, 6, 28.8), (-5.3, -1.4, 3.2, 4.4, 16.4), (5.4, -1.2, 3.4, 4.4, 15.2), (0, 9.5, 11, 5, 31)):
        s.rock((a, b, c), (x, y, 0), "highrock")
    sheet(-4.0, 4.0, ((1.2, 15.4), (-1.4, 15.3), (-2.4, 13.6), (-2.7, 7), (-2.9, 0.8)), "falls")
    n = 24
    ring = lambda q, z: [V(math.cos(TAU * i / n) * 8.4 * q, -6.0 + math.sin(TAU * i / n) * 5.0 * q, z) for i in range(n)]
    w.loft([ring(1.0, 0.5), ring(0.5, 0.55), ring(0.05, 0.56)], "pond")
    for i in range(9):
        x = -4 + i
        w.lathe([(0.9 + 0.3 * (i % 3), 0), (0.6, 0.4 + 0.2 * (i % 2)), (0, 0.65 + 0.25 * (i % 2))], 8, "foam", at=(x, -3.6 - 0.5 * (i % 2), 0.45))
    for i in range(13):
        a = math.pi + math.pi * (i + 0.3) / 13
        r = rng.uniform(1.7, 3.0)
        s.rock((r * 1.3, r, r * 0.62), (math.cos(a) * 9.0, -6.0 + math.sin(a) * 5.4, 0), "highrock", yaw=a)
    s.ivy((-8.0, 0, 19), (4, 2.6, 5), 16, 3.0, "needles", out=(0, -0.7, 0.5))
    s.ivy((9.0, 0, 16), (4, 2.6, 5), 14, 3.0, "ivy", out=(0, -0.7, 0.5))
    WT.fronds(s.g, (-6.6, -6.4, 1.2), 8, 3.4, 1.5, 1.2)
    WT.fronds(s.g, (8.0, -5.4, 1.2), 8, 3.4, 1.5, 1.2)
    s.weight = 0.55


# ===========================================================================
# All zones: walls, rocks and the second animal tunnel
# ===========================================================================

def cliff_d(s):
    """Wide terraces with planted ledges."""
    rng = s.rng
    for lvl, (z, h, y, half) in enumerate(((0, 9.5, -1.5, 18), (8.6, 8.6, 1.0, 16.5), (16.4, 8.0, 3.2, 14))):
        x = -half
        while x < half - 2:
            w = min(rng.uniform(9, 13), half - x + 1)
            s.rock((w * 1.22, 12 - lvl, h * rng.uniform(1.04, 1.2)), (x + w / 2, y, z), bevel=0.07)
            x += w
    for x, y, z, r in ((-11, -4.4, 9.6, 2.4), (3.5, -4.6, 9.4, 2.0), (13, -4.2, 9.2, 2.2), (-6, -1.8, 17.6, 2.2), (8, -1.6, 17.4, 2.4)):
        s.g.puff((x, y, z), (r * 1.4, r, r * 0.8), 2.8, 1.0)
    s.g.bake_puffs()
    for x, z, L in ((-12, 9.4, 4.4), (-9.6, 9.2, 3.2), (4.4, 9.2, 4.6), (12, 9.0, 3.6), (-5, 17.4, 4.4), (8.6, 17.2, 4.8)):
        s.hang(x, -7.6 + (2.4 if z > 12 else 0), z, L, 2.6)
    for x, r in ((-15, 2.8), (-4, 2.0), (9, 3.2)):
        s.rock((r * 1.3, r, r * 0.8), (x, -8.6, 0))
    s.weight = 0.6


def cliff_e(s):
    """Tall six-sided pillars, like organ pipes."""
    k, rng = s.k, s.rng
    r = 2.9
    for row, y in enumerate((-4.0, -0.4, 3.2)):
        for i in range(6 if row % 2 else 5):
            x = (i - (2.5 if row % 2 else 2.0)) * r * 1.9
            h = 11 + row * 7 + 6 * math.sin(i * 1.7 + row * 2.1) + rng.uniform(-1, 1)
            q = r * rng.uniform(1.0, 1.1)
            t = rng.uniform(-0.12, 0.12)
            ring = lambda s0, z: [V(x + math.cos(TAU * j / 6 + t) * q * s0, y + math.sin(TAU * j / 6 + t) * q * s0, z + (0.5 * math.cos(TAU * j / 6 + i) if z > 1 else 0)) for j in range(6)]
            k.loft([ring(1.02, 0), ring(1.0, h - 0.4), ring(0.86, h)], "mossrock")
    for x, y, a in ((-10.5, -6.0, 3.4), (-4, -7.8, 2.4), (5.4, -7.6, 3.0), (11.4, -5.4, 4.2), (13.4, 1, 6.5), (-13.2, 1.4, 6.5)):
        s.rock((a * 1.25, a, a * (0.9 if a < 5 else 1.5)), (x, y, 0))
    WT.fronds(s.g, (0.6, -8.0, 0), 9, 3.6, 1.6, 1.2)
    s.weight = 0.62


def cliff_f(s):
    """A big overhang with tree roots spilling over the edge."""
    k, rng = s.k, s.rng
    for x, y, a, b, c in ((-17, 0, 14, 13, 24), (17, 0, 14, 13, 21), (-5.5, 3.5, 14, 10, 25), (6.5, 3.5, 14, 10, 25), (-20, -4.5, 8, 7, 9), (20.4, -4.5, 7, 7, 8)):
        s.rock((a, b, c), (x, y, 0), bevel=0.07)
    s.rock((24, 14, 8.0), (-1, -0.6, 18.4), bevel=0.08)
    s.rock((15, 11, 5.0), (3, 1.4, 25.2), bevel=0.09)
    for x, L, sw in ((-8.6, 9, -1.2), (-5.0, 12, 0.8), (-1.0, 8, -0.6), (3.6, 13, 1.2), (7.0, 9, -0.8), (9.6, 6.5, 0.7)):
        k.tube([(x, -3.0, 26.4), (x + 0.2, -6.6, 25.6), (x + sw * 0.4, -8.2, 22.6), (x + sw, -7.9, 24 - L * 0.7), (x + sw * 0.5, -7.4, 23.4 - L)], [0.75, 0.7, 0.55, 0.38, 0.1], "root", 7)
    for x, z, L in ((-7, 25.4, 5.6), (-3, 25.6, 7), (1.2, 25.5, 4.8), (5.4, 25.4, 6.6), (8.6, 25, 4.6)):
        s.hang(x, -7.9, z, L, 2.8)
    for x, r in ((-9, 2.8), (-1, 3.4), (8, 2.4), (13, 1.8)):
        s.rock((r * 1.4, r, r * 0.7), (x, -6.5, 0))
    WT.fronds(s.g, (-5, -6.4, 0), 9, 3.8, 1.7, 1.2)
    WT.fronds(s.g, (4.4, -7.2, 0), 9, 3.4, 1.5, 1.2)
    s.weight = 0.6


def cluster_a(s):
    for x, y, a, b, c in ((-1.6, 0.8, 6.4, 5.4, 5.6), (3.0, 0.2, 5.2, 4.6, 3.8), (-4.8, -0.8, 3.4, 3.2, 2.4), (0.8, -2.8, 3.0, 2.4, 1.6), (5.4, -2.0, 1.8, 1.6, 1.0)):
        s.rock((a, b, c), (x, y, 0))
    WT.fronds(s.g, (-2.6, -2.8, 0), 8, 2.6, 1.1, 1.2)


def cluster_b(s):
    """Flat slabs, tumbled on each other."""
    for x, y, z, a, b, c, t in ((0, 0.6, 0, 9.6, 6.4, 2.0, 0), (-1.4, 0.6, 1.7, 7.4, 5.2, 1.8, 0.05), (-2.2, 0.8, 3.3, 4.8, 4.0, 1.5, -0.05), (4.4, -1.8, 0, 4.4, 3.2, 1.4, 0.0), (-4.8, -2.2, 0, 3.0, 2.4, 1.2, 0)):
        s.rock((a, b, c), (x, y, z), tilt=t, bevel=0.13)
    WT.upright(s.g, "grass", ((3.4, 1.8, 2.0, 1.8, 3), (-2.4, -3.0, 1.7, 1.6, 2)))


def void_textures_b():
    """The second tunnel's void: the first one's swirl, in deep forest teal."""
    for src, dst in (("w1_void.png", "w1_void_b.png"), ("w1_void_swirl.png", "w1_void_swirl_b.png")):
        im = bpy.data.images.load(SA.tex(src))
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)[::-1]
        W1.save_png(dst, a[..., [0, 2, 1]] * 255 * np.array([0.75, 1.0, 1.25]), a[..., 3] * 255 if "swirl" in src else None)
        bpy.data.images.remove(im)


def cavemouth_b(s):
    """The animals' other way in: a hollow under a giant old stump. Same opening as W1_CaveMouth."""
    k, rng = s.k, s.rng
    H, S = W1.CAVE_HALF, W1.CAVE_SPRING
    t = s.kits["Throat"] = W1.InsideKit("Throat")
    t.loft([W1.arch(y, H * q, S * q) for y, q in ((-9.6, 1.06), (-7, 1.0), (-3, 0.98), (2, 0.97), (9, 0.95))], "throat", caps=False)
    t.loft([W1.arch(9.0, H * 0.95, S * 0.95), W1.arch(9.05, 0.2, 0.2)], "throat", caps=False)
    # two great roots that rise beside the opening and knot together over it
    for e in (-1, 1):
        for y, q, r0, r1 in ((-9.0, 1.5, 2.6, 1.7), (-6.8, 3.4, 3.2, 2.2), (-3.4, 4.4, 3.6, 2.6)):
            pts = [V(e * (H + q + 3.6), y - 1.5, -0.4), V(e * (H + q + 0.7), y - 0.2, 4)]
            for a in (0.2, 0.75, 1.25, 1.75 if y > -8 else 1.65):
                pts.append(V(e * math.cos(a) * (H + q), y + 0.3 * math.sin(a * 3), S + math.sin(a) * (H + q * 0.85)))
            n = len(pts)
            k.tube(sm(pts), [r0 * 1.15 + (r1 - r0 * 1.15) * i / (3 * (n - 1)) for i in range(3 * (n - 1) + 1)], "root", 9)
        for a0, L, r in ((0.0, 7, 1.5), (0.5, 9, 1.7), (-0.5, 6, 1.2)):          # roots running out over the grass
            d = V(e * math.cos(a0), -math.sin(a0) * 0.6 - 0.35, 0).normalized()
            c = V(e * (H + 5.0), -7.6, 0)
            k.tube(sm([c + UP * 4.6, c + d * L * 0.35 + UP * 2.0, c + d * L * 0.7 + UP * 0.7, c + d * L * 1.05 - UP * 0.1]), [r + (0.25 - r) * i / 9 for i in range(10)], "root", 7)
    # the stump itself: a ridged trunk, broken off, and leaning rocks at its sides
    n = 20
    rid = [1 + 0.09 * math.sin(i * 2.6) + rng.uniform(-0.03, 0.03) for i in range(n)]
    ring = lambda q, z, j=0.0: [V(math.cos(TAU * i / n) * 12.4 * q * rid[i], 2.6 + math.sin(TAU * i / n) * 8.4 * q * rid[i], z + j * (1.6 * math.sin(i * 1.7) + 1.1 * math.sin(i * 0.6))) for i in range(n)]
    k.loft([ring(1.0, 16.6), ring(0.86, 19.5), ring(0.74, 23), ring(0.72, 27.0, 1.0), ring(0.6, 26.6, 0.8), ring(0.55, 23.4)], "root")
    for x, y, a, b, c in ((-18.5, 1.5, 9, 14, 13), (18.8, 1.5, 9, 14, 15), (-14.5, 4, 9, 9, 20), (14.5, 4, 9, 9, 21), (-22.5, -2, 7, 9, 7), (23, -2, 7, 9, 6), (0, 8, 26, 6, 19)):
        s.rock((a, b, c), (x, y, 0))
    for x, y, r in ((-19, -8.6, 3.2), (19.6, -8.4, 3.6)):
        s.rock((r * 1.3, r, r * 0.75), (x, y, 0))
    # greenery: a leafy crown, moss curtains and ferns
    for x, y, z, r in ((-7, -2.5, 26.4, 4.2), (0.5, 1, 28.6, 5.0), (7.6, -1.6, 26.0, 4.4), (-13.5, 0, 20.6, 3.8), (14, 0, 21.4, 3.8)):
        s.g.puff((x, y, z), (r * 1.25, r, r * 0.8), 4.2, 0.9)
    s.g.bake_puffs()
    for x, L in ((-6.6, 5.0), (-4.6, 3.0), (-1.8, 2.0), (2.2, 2.2), (4.9, 3.4), (6.8, 5.6)):
        s.hang(x, -11.2, S + math.sqrt(H * H - x * x) + 1.3, L, 2.4)
    for x, y in ((-12.6, -11.6), (12.8, -11.8), (-21, -9.4), (16.4, -11.0)):
        WT.fronds(s.g, (x, y, 0), 9, 3.6, 1.6, 1.3)
    # glowing seed pods on curling shoots
    gl = s.part("Glow")
    for x, z, dx in ((-10.6, 8.4, 1.5), (-9.4, 14.2, 1.2), (10.4, 9.8, -1.6), (9.0, 15.0, -1.1)):
        p = V(x, -11.4, z)
        q = p + V(dx, -1.4, -0.2)
        k.tube([p + V(0, 1.4, 0), p + V(dx * 0.3, 0, 0.9), q + UP * 0.8, q], [0.26, 0.2, 0.14, 0.1], "vine", 6)
        gl.lathe([(0.0, 0.05), (0.42, -0.25), (0.62, -0.8), (0.4, -1.35), (0, -1.6)], 10, "pod", at=tuple(q))

    def voids():
        out = W1.void_discs()
        for o, tx in zip(out, ("w1_void_b", "w1_void_swirl_b")):
            o.data.materials.clear()
            o.data.materials.append(SA.tex_material(tx, SA.tex(tx + ".png"), alpha="swirl" in tx, rough=1.0))
        return out
    s.extras.append(voids)
    s.weight = 0.85


def sm(pts):
    """Three times the points, along a smooth curve."""
    n, P = len(pts), []
    for i in range(n - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
        for j in range(3):
            t = j / 3
            P.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return P + [pts[-1]]


ZONES = {
    "Zone1": dict(Beehives=beehives, HayRick=hayrick, RoundBales=roundbales, StoneWall=stonewall, Stile=stile, Scarecrow=scarecrow, Signpost=signpost,
                  PumpkinPatch=pumpkins, Windpump=windpump),
    "Zone2": dict(Pond=pond, Footbridge=footbridge, Rowboat=rowboat, Jetty=jetty, MossyLog=mossylog, SteppingStones=steppingstones, WillowArch=willowarch),
    "Zone3": dict(Column=column, ColumnFallen=columnfallen, StandingStones=standingstones, StoneWell=stonewell, RuinSteps=ruinsteps, Urn=urn, RuinArch=ruinarch),
    "Zone4": dict(Cairn=cairn, BigBoulders=bigboulders, BalancedRock=balancedrock, WindPennants=pennants, Snag=snag, Watchtower=watchtower, WaterfallCliff=waterfall),
    "Rocks": dict(Cliff_D=cliff_d, Cliff_E=cliff_e, Cliff_F=cliff_f, RockCluster_A=cluster_a, RockCluster_B=cluster_b, CaveMouth_B=cavemouth_b),
}
