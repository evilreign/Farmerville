"""Zone 1 of World 2, the Mine Entrance (W2Pack_Zone1): rails, carts, lanterns and the timber that holds the roof up.

Paints and helpers come from world2_mine.py. Front faces -Y; tracks run along Y.
"""
import math

from mathutils import Matrix

import world2_mine as M2
from world2_mine import FRONT, RAIL, TAU, V, barrel, baulk, chunk, crate, hang_lantern, lantern, pickaxe, post, shovel, sm, track


def rails(s):
    """Ten studs of track, laid end to end by the zone."""
    track(s.k, -5.0, 5.0)
    s.weight = 0.8


def buffer(s):
    """Where a track ends."""
    k = s.k
    track(k, -5.0, 3.0)
    for x in (-RAIL, RAIL):
        post(k, x, 2.6, 0, 3.6, 0.9)
        baulk(k, (x, 5.6, 0.3), (x, 3.0, 3.0), 0.7, 0.7, (1, 0, 0), "mine_dark", False)
    baulk(k, (-3.4, 2.0, 3.0), (3.4, 2.0, 3.0), 1.3, 0.9)
    k.box((2.4, 0.3, 1.0), (0, 1.45, 3.0), "mine_red", 0.08)


def wagon(s, M, load=None):
    """A mine cart on M: a flared tub on four spoked wheels."""
    k = s.k
    ring = lambda w, d, z: [M @ V(x * w, y * d, z) for x, y in ((-1, -0.82), (-0.8, -1), (0.8, -1), (1, -0.82), (1, 0.82), (0.8, 1), (-0.8, 1), (-1, 0.82))]
    k.loft([ring(1.5, 2.5, 1.75), ring(1.95, 2.9, 2.5), ring(2.4, 3.4, 5.0), ring(2.15, 3.15, 5.0), ring(1.75, 2.7, 3.6)], "mine_iron")
    k.loft([ring(2.36, 3.36, 4.7), ring(2.58, 3.58, 4.8), ring(2.58, 3.58, 5.2), ring(2.2, 3.2, 5.2), ring(2.2, 3.2, 5.0)], "mine_rust", caps=False)
    k.loft([ring(1.98, 2.93, 2.5), ring(2.12, 3.07, 2.55), ring(2.2, 3.16, 2.95), ring(2.08, 3.03, 3.0)], "mine_rust", caps=False)
    for y in (-3.5, 3.5):
        k.box((0.5, 0.3, 3.1), (0, y * 0.93, 3.5), "mine_rust", 0.06, M=M @ Matrix.Translation((0, 0, 0)))
    k.box((2.5, 6.4, 0.6), (0, 0, 1.6), "mine_dark", 0.1, M=M)
    for y in (-3.6, 3.6):
        k.box((1.3, 0.8, 0.7), (0, y, 1.6), "mine_iron", 0.12, M=M)
    for y in (-1.75, 1.75):
        k.tube([M @ V(-RAIL - 0.2, y, 1.0), M @ V(RAIL + 0.2, y, 1.0)], 0.2, "mine_steel", 6)
        for e in (-1, 1):
            W = M @ Matrix.Translation((e * RAIL, y, 1.0)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y")
            k.lathe([(0, 0.26), (0.3, 0.3), (0.42, 0.12), (0.72, 0.12), (0.78, 0.2), (1.0, 0.2), (1.0, -0.16), (1.18, -0.2), (1.18, -0.36), (0, -0.36)], 16, "mine_rust", M=W)
    if load:
        load()


def heap(s, M, key, bright=None):
    """A few big lumps, filling the tub."""
    k = s.k
    k.box((4.0, 6.0, 0.7), (0, 0, 4.5), "mine_dirt", 0.2, M=M)
    for i, (x, y, z, q) in enumerate(((-0.8, -1.6, 4.3, 2.7), (0.8, 0.2, 4.4, 3.0), (-0.7, 1.7, 4.3, 2.6))):
        chunk(s, q, tuple(M @ V(x, y, z)), bright if bright and i == 1 else key)


def cart(s):
    I = Matrix.Translation((0, 0, 0.72))
    wagon(s, I, lambda: heap(s, I, "mine_ore"))


def cartgold(s):
    I = Matrix.Translation((0, 0, 0.72))
    wagon(s, I, lambda: heap(s, I, "mine_ore", "mine_gold"))
    lantern(s, 0, -3.0, 5.85, 0.7)


def carttipped(s):
    """One that came off the rails and lost its load."""
    M = Matrix.Translation((0.4, 0, 1.9)) @ Matrix.Rotation(1.32, 4, "Y") @ Matrix.Translation((0, 0, -1.2))
    wagon(s, M)
    for x, y, q, key in ((5.4, -1.2, 2.8, "mine_ore"), (6.6, 1.7, 2.2, "mine_gold"), (4.4, 2.6, 1.9, "mine_ore")):
        chunk(s, q, (x, y, 0), key)


def handcar(s):
    """A pump trolley."""
    k = s.k
    k.box((5.0, 8.0, 0.6), (0, 0, 2.6), "mine_deck", 0.1)
    for y in (-2.4, 2.4):
        k.tube([(-RAIL - 0.3, y, 1.72), (RAIL + 0.3, y, 1.72)], 0.22, "mine_steel", 6)
        for e in (-1, 1):
            k.lathe([(0, 0.26), (0.34, 0.3), (0.42, 0.12), (0.8, 0.12), (0.86, 0.2), (1.02, 0.2), (1.02, -0.36), (0, -0.36)], 16, "mine_red", M=Matrix.Translation((e * RAIL, y, 1.74)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"))
    for e in (-1, 1):
        baulk(k, (e * 0.9, -1.2, 2.9), (e * 0.5, 0, 6.2), 0.45, 0.45, (1, 0, 0), "mine_dark", False)
        baulk(k, (e * 0.9, 1.2, 2.9), (e * 0.5, 0, 6.2), 0.45, 0.45, (1, 0, 0), "mine_dark", False)
    k.beam((0, -3.5, 5.2), (0, 3.5, 7.2), 0.5, 0.45, (0, 0, 1), "mine_iron", 0.06)
    for y, z in ((-3.4, 5.25), (3.4, 7.15)):
        k.tube([(-1.7, y, z), (1.7, y, z)], 0.22, "mine_board", 8)
    lantern(s, 1.6, -3.0, 2.9, 0.85)
    crate(k, -1.2, 2.6, 2.9, 1.8, 1.7, 1.5, 0.2)


def timberarch(s):
    """A set of heavy timbers across the trail: 30 studs clear between the posts."""
    k = s.k
    for e in (-1, 1):
        x = e * 16.2
        for y in (-1.5, 1.5):
            post(k, x, y, 0, 26.4, 2.0, bands=(2.4, 23.6))
        post(k, x + e * 4.4, 0, 0, 26.4, 1.7, "mine_dark_v")
        for z in (9.0, 18.0):
            k.box((4.0, 1.1, 1.2), (x + e * 2.4, 0, z), "mine_dark", 0.1)
        for y in (-1.5, 1.5):
            baulk(k, (x - e * 0.5, y, 18.8), (x - e * 7.4, y, 26.2), 1.4, 1.4, ends=False)
        s.rock((7.4, 7.0, 2.6), (x + e * 1.8, 0, 0), "mine_rock")
        s.rock((4.4, 4.0, 1.8), (x + e * 5.6, -2.6, 0), "mine_rock")
        hang_lantern(s, e * 9.4, -1.5, 25.6, 3.4, 1.5)
    for y in (-1.5, 1.5):
        baulk(k, (-22.4, y, 27.6), (22.4, y, 27.6), 2.3, 2.1)
    for i in range(9):                                       # lagging on top
        k.box((4.3, 6.6, 0.8), (-18.4 + 4.6 * i, 0.1 * (-1) ** i, 29.1), "mine_deck", 0.12)
    for x in (-11.0, 0, 11.0):
        k.box((1.4, 5.3, 1.6), (x, 0, 27.6), "mine_iron", 0.12)
    s.weight = 0.8


def pillar(s):
    """A column of rock left standing to hold the roof up, with a timber prop on each corner. No gaps in it."""
    k = s.k
    rings, n = [], 10
    for z, r in ((0, 4.3), (2.4, 3.7), (9.0, 3.1), (17.0, 2.8), (25.0, 2.9), (33.0, 3.4), (40.0, 4.4)):
        turn = s.rng.uniform(-0.08, 0.08)
        rings.append([V(math.cos(TAU * i / n + turn) * r * s.rng.uniform(0.92, 1.08), math.sin(TAU * i / n + turn) * r * s.rng.uniform(0.92, 1.08), z) for i in range(n)])
    k.loft(rings, "mine_rock", bevel=0.2)
    for x in (-1, 1):
        for y in (-1, 1):
            post(k, x * 3.3, y * 3.3, 0, 38.0, 1.4, bands=(2.4, 35.6))
    for z in (12.6, 25.4, 37.2):
        for e in (-1, 1):
            baulk(k, (-4.7, e * 3.5, z), (4.7, e * 3.5, z), 1.2, 1.5, ends=False)
            k.box((1.2, 6.4, 1.3), (e * 3.5, 0, z), "mine_dark", 0.12)
    baulk(k, (0, -3.6, 12.4), (0, -6.2, 12.4), 0.6, 0.6, (0, 0, 1), "mine_dark", False)
    hang_lantern(s, 0, -5.8, 12.2, 0.4, 1.4)
    s.weight = 0.7


def tipplehouse(s):
    """The landmark: a timber ore house over the end of a track. Its chute fills the cart below."""
    k = s.k
    X, Y, F = 8.0, 6.2, 12.0
    for e in (-1, 1):
        for y in (-Y, 0, Y):
            post(k, e * X, y, 0, F, 1.7, bands=(1.6,))
        baulk(k, (e * X, -Y + 0.6, 1.8), (e * X, -0.5, F - 1.2), 0.9, 0.8, (1, 0, 0), "mine_dark", False)
        baulk(k, (e * X, Y - 0.6, 1.8), (e * X, 0.5, F - 1.2), 0.9, 0.8, (1, 0, 0), "mine_dark", False)
    for y in (-Y, 0, Y):
        baulk(k, (-X - 1.6, y, F + 0.6), (X + 1.6, y, F + 0.6), 1.5, 1.4, (0, 0, 1))
    k.box((2 * X + 3.6, 2 * Y + 5.0, 0.7), (0, -0.8, F + 1.6), "mine_deck", 0.1)
    z0, H, D = F + 1.9, 8.4, 2 * Y
    k.box((2 * X, D, H), (0, 0.6, z0 + H / 2), "mine_board_v", 0.12)
    for x in (-X, X):
        for y in (-Y + 0.6, Y + 0.6):
            post(k, x, y, z0 - 0.4, z0 + H, 1.1)
    k.prism([(-Y + 0.6, z0 + H), (Y + 0.6, z0 + H), (0.6, z0 + H + 5.0)], -X + 0.05, X - 0.05, "mine_board_v", axis="X")
    for e in (-1, 1):
        for i in range(3):
            a, b = V(0, 0.6 + e * (Y + 1.5), z0 + H - 0.8), V(0, 0.6, z0 + H + 5.5)
            k.beam(a.lerp(b, i / 3), a.lerp(b, min(1, (i + 1) / 3 + 0.05)), 2 * X + 2.8, 0.5, (0, e * 0.7, 1), "mine_roof", 0.08)
    baulk(k, (-X - 1.7, 0.6, z0 + H + 5.8), (X + 1.7, 0.6, z0 + H + 5.8), 1.0, 1.0, (0, 0, 1), "mine_dark")
    yf = -Y + 0.6
    g = s.part("Glow")
    for x in (-4.6, 4.6):                                    # lit windows
        k.box((3.6, 0.4, 3.8), (x, yf - 0.1, z0 + 4.6), "mine_dark", 0.08)
        g.box((2.8, 0.3, 3.0), (x, yf - 0.24, z0 + 4.6), "mine_glow", 0.02)
        k.box((0.26, 0.3, 3.0), (x, yf - 0.42, z0 + 4.6), "mine_dark_v", 0.03)
        k.box((2.8, 0.3, 0.26), (x, yf - 0.42, z0 + 4.6), "mine_dark", 0.03)
    k.box((3.4, 0.5, 5.6), (0, yf - 0.1, z0 + 2.9), "mine_red", 0.12)
    for e in (-1, 1):
        k.box((0.5, 0.4, 6.2), (e * 1.9, yf - 0.2, z0 + 3.1), "mine_dark_v", 0.08)
    for x in (-X - 1.2, -X / 2, X / 2, X + 1.2):              # the balcony's rail
        post(k, x, -Y - 2.8, F + 1.6, F + 4.8, 0.6)
    baulk(k, (-X - 1.6, -Y - 2.8, F + 4.9), (X + 1.6, -Y - 2.8, F + 4.9), 0.6, 0.5, (0, 0, 1))
    # the chute, over the track in the middle
    ring = lambda y, z, w, h: [V(-w, y, z), V(w, y, z), V(w, y - 0.3, z + h), V(-w, y - 0.3, z + h)]
    k.loft([ring(3.4, F + 1.2, 2.4, 1.9), ring(-1.0, 8.6, 1.9, 1.7)], "mine_rust")
    k.box((4.6, 0.6, 2.4), (0, -1.0, 9.6), "mine_iron", 0.1)
    track(k, -14.0, 5.0)
    I = Matrix.Translation((0, -1.6, 0.72))
    wagon(s, I, lambda: heap(s, I, "mine_ore", "mine_gold"))
    for e in (-1, 1):
        hang_lantern(s, e * (X - 2.6), -Y - 0.2, F - 0.1, 0.8, 1.35)
        s.rock((5.0, 4.4, 2.6), (e * (X + 3.4), 2.0, 0), "mine_rock")
    n = 11                                                   # stairs up the side
    for i in range(n):
        k.box((3.0, 1.15, 0.4), (X + 3.4, Y + 4.0 - 1.05 * i - 1.0, (i + 0.8) * (F + 1.6) / n), "mine_deck", 0.06)
    for x in (X + 1.9, X + 4.9):
        baulk(k, (x, Y + 4.0, 0.2), (x, Y + 4.0 - 1.05 * n - 0.6, F + 1.8), 0.5, 1.1, (1, 0, 0), "mine_dark", False)
    k.box((4.8, 3.4, 0.6), (X + 3.0, -Y - 1.4, F + 1.6), "mine_deck", 0.08)
    post(k, X + 4.6, -Y - 2.6, 0, F + 1.4, 1.0)
    s.weight = 1.1


def winch(s):
    """A hand hoist over a boarded floor."""
    k = s.k
    k.box((7.4, 6.4, 0.5), (0, 0, 0.25), "mine_deck", 0.1)
    for e in (-1, 1):
        baulk(k, (e * 3.0, -2.4, 0.4), (e * 3.0, 0, 6.6), 0.8, 0.7, (1, 0, 0), "mine_timber_v", False)
        baulk(k, (e * 3.0, 2.4, 0.4), (e * 3.0, 0, 6.6), 0.8, 0.7, (1, 0, 0), "mine_timber_v", False)
        k.box((0.9, 1.5, 1.4), (e * 3.0, 0, 6.6), "mine_iron", 0.12)
    X = Matrix.Translation((0, 0, 6.6)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    k.lathe([(0.75, -2.4), (0.75, 2.4)], 14, "mine_board", M=X)
    k.lathe([(1.02, -1.3), (1.08, 0), (1.02, 1.3)], 14, "rope", M=X)
    for e in (-1, 1):
        k.lathe([(1.4, -0.16), (1.4, 0.16)], 18, "mine_dark", M=X @ Matrix.Translation((0, 0, e * 2.2)))
    k.tube([(3.4, 0, 6.6), (4.2, 0, 6.6), (4.2, 0, 5.0), (5.3, 0, 5.0)], 0.18, "mine_iron", 7)
    k.tube([(0, -1.02, 6.6), (0, -1.02, 3.4)], 0.13, "rope", 6)
    k.lathe([(0.95, 0), (1.25, 1.7), (1.35, 1.7), (1.35, 1.95), (1.1, 1.95), (1.05, 1.6), (0, 1.6)], 14, "mine_board_v", at=(0, -1.02, 0.6))
    k.tube([(math.cos(a) * 1.2, -1.02, 2.4 + math.sin(a) * 1.0) for a in [math.pi * i / 8 for i in range(9)]], 0.08, "mine_iron", 5)
    lantern(s, -2.4, -2.2, 0.5, 0.95)


def workbench(s):
    """A miners' table: map, mugs' tray, helmet and a lamp."""
    k = s.k
    k.box((7.6, 3.6, 0.5), (0, 0, 3.4), "mine_board", 0.1)
    for x in (-3.0, 3.0):
        for y in (-1.2, 1.2):
            post(k, x, y, 0, 3.2, 0.55, "mine_dark_v")
        k.box((0.4, 2.6, 0.4), (x, 0, 1.0), "mine_dark", 0.05)
    k.box((3.0, 2.1, 0.08), (-0.7, -0.2, 3.7), "mine_cream", 0.0, rz=0.12)
    k.beam((-1.6, -0.6, 3.77), (0.2, 0.3, 3.77), 0.14, 0.05, (0, 0, 1), "mine_red", 0.0)
    k.lathe([(1.0, 0), (1.05, 0.12), (0.74, 0.2), (0.68, 0.62), (0.36, 0.9), (0, 0.96)], 16, "mine_brass", at=(1.9, -0.4, 3.65))
    lantern(s, -3.0, 0.7, 3.65, 0.85)
    for y in (-3.4,):
        k.box((6.6, 1.4, 0.4), (0, y, 2.0), "mine_board", 0.1)
        for x in (-2.6, 2.6):
            k.box((0.5, 1.1, 1.9), (x, y, 0.95), "mine_dark_v", 0.06)
    pickaxe(k, Matrix.Translation((4.5, 0.6, 0)) @ Matrix.Rotation(-0.16, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z"), 5.0)


def signpost(s):
    """Two arrows: deeper in, and back out."""
    k = s.k
    post(k, 0, 0, 0, 8.4, 0.9)
    s.rock((2.8, 2.6, 1.2), (0, 0.2, 0), "mine_rock")
    for z, e, key, yaw in ((6.9, 1, "mine_board", 0.12), (5.0, -1, "mine_board", -0.1)):
        M = Matrix.Translation((0, -0.62, z)) @ Matrix.Rotation(yaw, 4, "Z")
        k.prism([(e * x, zz) for x, zz in ((-1.6, -0.75), (2.9, -0.75), (4.0, 0), (2.9, 0.75), (-1.6, 0.75))], -0.18, 0.18, key, axis="Y", bevel=0.06, M=M)
        k.prism([(e * x, zz) for x, zz in ((-1.0, -0.16), (1.7, -0.16), (1.7, -0.42), (2.5, 0), (1.7, 0.42), (1.7, 0.16), (-1.0, 0.16))], -0.27, -0.17, "mine_red", axis="Y", M=M)
    lantern(s, 0, 0, 8.4, 0.95)


def spoil(s):
    """Broken rock from the digging, with a shovel left in it."""
    for x, y, a, b, c in ((-1.8, 0.4, 6.4, 5.6, 4.0), (2.6, 0.6, 5.4, 5.0, 2.8), (0.6, -2.4, 4.4, 3.4, 1.9)):
        s.rock((a, b, c), (x, y, 0), "mine_rock")
    shovel(s.k, Matrix.Translation((3.0, -2.2, 0.6)) @ Matrix.Rotation(0.3, 4, "Y"), 5.0)
    s.weight = 0.8


def boulders(s):
    for x, y, a, b, c in ((-3.0, 0.8, 8.0, 7.0, 7.4), (3.6, 1.0, 6.6, 6.4, 4.8), (0.4, -3.4, 4.4, 3.6, 2.4)):
        s.rock((a, b, c), (x, y, 0), "mine_rock_moss")
    M2.moss(s, ((-5.6, -3.4, 0.2, 1.5), (4.4, -3.2, 0.2, 1.3)))
    s.weight = 0.7


def powderstore(s):
    """Kegs behind a low plank wall."""
    k = s.k
    for x in (-4.0, 0, 4.0):
        post(k, x, 1.8, 0, 5.0, 0.7)
    for z in (1.2, 2.7, 4.2):
        k.box((9.4, 0.4, 1.2), (0, 1.3, z), "mine_board", 0.08)
    for x, y, z in ((-2.4, -0.4, 0), (0.2, -0.3, 0), (2.8, -0.4, 0)):
        barrel(k, x, y, z, 1.2, 3.0, "mine_red")
    barrel(k, -1.1, -0.2, 3.0, 1.1, 2.6, "mine_red")
    lantern(s, 4.0, 1.8, 5.0, 0.95)


def hanglantern(s):
    """A cartwheel lamp for high places: three lanterns under a wheel on a chain."""
    k = s.k
    top = 15.0
    k.tube([(0, 0, 5.4), (0, 0, top)], 0.14, "mine_iron", 6)
    k.lathe([(2.7, 5.0), (3.05, 5.0), (3.05, 5.5), (2.7, 5.5)], 24, "mine_timber", closed=True)
    k.lathe([(0, 4.9), (0.5, 4.9), (0.5, 5.7), (0, 5.7)], 10, "mine_iron")
    for i in range(3):
        d = M2.polar(TAU * i / 3 + 0.5, 1)
        k.beam(d * 0.3 + V(0, 0, 5.25), d * 2.8 + V(0, 0, 5.25), 0.36, 0.36, (0, 0, 1), "mine_dark", 0.05)
        k.tube([d * 2.8 + V(0, 0, 5.4), V(0, 0, 9.0)], 0.07, "mine_iron", 5)
        p = d * 2.85
        hang_lantern(s, p.x, p.y, 5.0, 0.5, 1.1)


def hangrock(s):
    """Three rough stone fangs of different length."""
    k = s.k
    for x, y, r, L in ((0, 0, 2.6, 13.0), (3.6, 1.2, 1.7, 7.4), (-2.8, 1.8, 1.4, 5.2)):
        n, H = 9, 13.0
        rings = []
        for t, q in ((0, 1.35), (0.25, 0.86), (0.6, 0.5), (1.0, 0.08)):
            a0 = s.rng.uniform(0, 0.5)
            rings.append([V(x + math.cos(TAU * i / n + a0) * r * q * s.rng.uniform(0.88, 1.1) + 0.3 * t, y + math.sin(TAU * i / n + a0) * r * q * s.rng.uniform(0.88, 1.1), H - L * t) for i in range(n)])
        k.loft(rings, "mine_rock", bevel=0.12)
    s.weight = 0.6


def stones(s):
    for x, y, a in ((-0.8, 0.2, 1.7), (0.9, -0.3, 1.1)):
        s.rock((a, a * 0.85, a * 0.5), (x, y, 0), "mine_rock")
    s.weight = 0.5


def planks(s):
    for x, y, yaw, L in ((0, 0.4, 0.3, 4.6), (0.4, -0.5, -0.5, 3.6)):
        s.k.box((L, 0.8, 0.24), (x, y, 0.13 + (0.22 if yaw < 0 else 0)), "mine_board", 0.05, rz=yaw)
    s.weight = 0.6


def fern(s):
    """The green that still gets this far in."""
    M2.moss(s, ((0, 0, 0.1, 1.5), (1.7, 0.7, 0.1, 0.9)))
    s.rock((1.5, 1.3, 0.7), (-1.5, 0.6, 0), "mine_rock_moss")
    s.weight = 0.5


MODELS = {
    "MineRails": rails, "MineBuffer": buffer, "MineCart": cart, "MineCartGold": cartgold, "MineCartTipped": carttipped, "MineHandcar": handcar,
    "MineTimberArch": timberarch, "MinePillar": pillar, "MineTippleHouse": tipplehouse, "MineWinch": winch, "MineWorkbench": workbench,
    "MineSignpost": signpost, "MineSpoil": spoil, "MineBoulders": boulders, "MinePowderStore": powderstore,
    "MineHangLantern": hanglantern, "MineHangRock": hangrock, "MineStones": stones, "MinePlanks": planks, "MineFern": fern,
}
PACKS = {"Zone1": [n for n in MODELS if n != "MineTippleHouse"], "Zone1House": ["MineTippleHouse"]}
