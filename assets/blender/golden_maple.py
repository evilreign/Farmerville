"""The Garden Crate's Golden Maple, in a pack of its own: a sculpted trunk with a swing, and a crown that is nothing but leaves.

    python assets/blender/golden_maple.py            # bake, export, check, preview
    python assets/blender/golden_maple.py --draft    # a small quick bake into /tmp/decor_draft

Writes assets/Decor/FarmPack_GoldenMaple.glb. The crown is leaf cards: sprays of painted maple leaves on their twigs, laid over
each other like shingles over one wide, uneven crown. There is no ball or core behind them, only darker sprays further in, and the boughs.
The crown reaches a little over the 18 x 18 that the tree takes up on a farm (Catalog.size): it is high up and nothing bumps into it.
"""
import math
import os
import random

import bpy
import numpy as np
from PIL import Image

import decor_pack as D
import garden  # noqa: F401  (its paints)
import sculpt as S
import spirit_leaves as SL
import spirit_tree as W
import woods

TAU = math.tau
ITEM = "deco_golden_maple"
WIDE, TALL, HALF_WIDE = 20.8, 26.8, 10.0
D.SIZE = 256 if D.DRAFT else 512                                   # only the swing is on this one

# the swing: where its ropes hang from the long bough, and its board
SWING_AT, BOARD, ROPES = (6.0, -1.2, 12.5), 2.5, 1.75
# where leaves come loose, inside the crown; decor_garden.py lets them fall from these heights
LEAVES = {"MapleLeafA": (3.4, -5.2, 15.0), "MapleLeafB": (-5.2, -4.0, 15.4), "MapleLeafC": (-1.4, -6.2, 15.2), "MapleLeafD": (5.8, 2.6, 15.6),
          "MapleLeafE": (-5.6, 3.0, 15.0), "MapleLeafF": (1.6, 5.6, 15.2)}
JOINTS = dict({"MapleSwing": SWING_AT}, **LEAVES)

GOLD = [(176, 88, 14), (224, 134, 18), (248, 176, 32), (255, 206, 58), (255, 230, 112)]
FLAME = [(166, 66, 16), (214, 98, 22), (242, 134, 32), (252, 164, 54), (255, 194, 92)]


# ---------------------------------------------------------------------------
# The picture of the leaves
# ---------------------------------------------------------------------------
# half a maple leaf, from its foot to its tip: (across, along)
HALF = [(0.0, 0.0), (0.16, -0.03), (0.40, -0.10), (0.36, 0.05), (0.56, 0.10), (0.42, 0.20), (0.62, 0.36), (0.72, 0.56), (0.50, 0.52), (0.44, 0.60), (0.24, 0.48), (0.26, 0.66), (0.17, 0.74), (0.13, 0.86), (0.0, 1.08)]
VEINS = [(0.0, 1.0), (0.64, 0.50), (0.46, 0.09), (0.30, -0.05)]


def maple_leaf(s, x, y, ang, size, pal, light, squash=1.0):
    """One leaf with its foot at (x, y), pointing along ang."""
    ca, sa = math.cos(ang), math.sin(ang)
    def at(u, v, k=1.0):                                           # u across, v along
        u, v = u * squash * k * size, (0.4 + (v - 0.4) * k) * size
        return (x + v * ca - u * sa, y + v * sa + u * ca)
    c = SL.tone(pal, light)
    s.poly([at(u, v, 1.07) for u, v in HALF] + [at(-u, v, 1.07) for u, v in HALF[::-1]], SL.mix(c, (96, 34, 6), 0.55), 0)
    up = 1 if at(0.5, 0.4)[1] < at(-0.5, 0.4)[1] else -1            # the half towards the light
    for q in (-1, 1):
        half = [at(q * u, v) for u, v in HALF]
        s.poly(half, SL.mix(c, (255, 246, 190), 0.16) if q == up else SL.mix(c, (150, 60, 8), 0.14), 0)
        inner = [at(q * u * 0.62, 0.42 + (v - 0.42) * 0.62) for u, v in HALF]
        s.poly(inner, SL.mix(c, (255, 246, 190), 0.26) if q == up else SL.mix(c, (150, 60, 8), 0.04), 0)
    for u, v in VEINS:
        for q in (-1, 1) if u else (1,):
            s.line([at(0, 0.02), at(q * u * 0.9, v * 0.92)], SL.mix(c, (255, 250, 214), 0.5), 0, max(1.0, size * 0.018))


def spray(seed, light):
    """A twig from the middle of the lower edge, covered in leaves; the outer ones lie on top."""
    rng = random.Random(seed)
    s = SL.Sheet(512, 512)
    twig = [(256 + 16 * math.sin(3 * t + seed), 506 - 400 * t) for t in np.linspace(0, 1, 9)]
    s.line(twig, (92, 58, 36), 0, 7)
    leaves = []
    for i in range(21):
        t = (i + 0.5) / 21
        q = -1 if i % 2 else 1
        p = twig[min(int(t * 8), 8)]
        out = (0.5 + 0.5 * math.sin(math.pi * min(t * 1.15, 1))) * (rng.uniform(4, 40) if i % 3 == 0 else rng.uniform(62, 118)) * (1.0 - 0.45 * t)
        a = -math.pi / 2 + q * (1.25 - 0.8 * t + rng.uniform(-0.25, 0.25))
        foot = (p[0] + out * math.cos(a), p[1] + out * math.sin(a))
        s.line([p, foot], (120, 70, 34), 0, 4)
        leaves.append((t + rng.uniform(-0.2, 0.2), foot, a + rng.uniform(-0.3, 0.3), rng.uniform(112, 142) * (1.05 - 0.2 * t)))
    leaves.append((2, (twig[-1][0], twig[-1][1] + 14), -math.pi / 2 + rng.uniform(-0.2, 0.2), 116))
    for t, (x, y), a, size in sorted(leaves):
        x, y = min(max(x, 100), 412), max(y, 118)
        pal = FLAME if rng.random() < 0.16 else GOLD
        maple_leaf(s, x, y, a, size, pal, light + 0.16 * min(t, 1) + rng.uniform(-0.12, 0.12), rng.uniform(0.82, 1.0))
    return s.done()[0]


def leaf_picture(path):
    out = Image.new("RGBA", (1024, 1024))
    for at, seed, light in (((0, 0), 3, 0.68), ((512, 0), 8, 0.5), ((0, 512), 14, 0.24)):
        out.paste(spray(seed, light), at)
    for i in range(4):                                             # and leaves by themselves, to fall and to lie about
        s = SL.Sheet(256, 256)
        maple_leaf(s, 128, 214, -math.pi / 2, 178, FLAME if i == 3 else GOLD, (0.72, 0.56, 0.84, 0.6)[i], 0.98)
        out.paste(s.done()[0], (512 + 256 * (i % 2), 512 + 256 * (i // 2)))
    out.save(path)
    return path


def uv(x, y, w):
    e = 3 / 1024
    return (x / 1024 + e, 1 - (y + w) / 1024 + e, (x + w) / 1024 - e, 1 - y / 1024 - e)


LIT, MID, DEEP = uv(0, 0, 512), uv(512, 0, 512), uv(0, 512, 512)
SINGLE = [uv(512 + 256 * (i % 2), 512 + 256 * (i // 2), 256) for i in range(4)]
MATERIAL = []


def leaf_material():
    if not MATERIAL or MATERIAL[0] not in list(bpy.data.materials):
        path = os.path.join(D.OUT_DIR if D.DRAFT else os.path.join(D.SA.ROOT, "textures"), "golden_maple_leaves.png")
        MATERIAL[:] = [S.textured("MapleLeaves", leaf_picture(path), None, True)]
    return MATERIAL[0]


def both_sides(cards, sheet):
    """The game draws one side of a face only, so a card is two, back to back and a hair apart."""
    grid, cell, normals = sheet
    n = W.unit(np.cross(grid[1][0] - grid[0][0], grid[0][1] - grid[0][0])) * 0.012
    def turned(way):                                               # the side that looks inwards takes less light, but isn't black
        m = W.unit(way)
        return [[W.unit(v - min(1.7 * np.dot(v, m), 0) * m) for v in row] for row in normals]
    cards.sheet([[p + n for p in row] for row in grid], cell, turned(n))
    u0, v0, u1, v1 = cell
    cards.sheet([[p - n for p in row[::-1]] for row in grid], (u1, v0, u0, v1), [row[::-1] for row in turned(-n)])


# ---------------------------------------------------------------------------
# The crown
# ---------------------------------------------------------------------------
MIDDLE = np.array((0.0, 0.0, 17.6))


def reach(d):
    """How far the crown goes from its middle in direction d: wide, higher than it is deep, with boughs that stand out here and there."""
    a, up = math.atan2(d[1], d[0]), d[2]
    r = 1 / math.sqrt((d[0] ** 2 + d[1] ** 2) / 8.7 ** 2 + up ** 2 / (7.9 if up > 0 else 4.4) ** 2)
    k = math.sqrt(max(1 - up * up, 0))                             # quiet at the very top
    return r * (1 + k * (0.09 * math.sin(3 * a + 1.1 + 2.6 * up) + 0.06 * math.sin(5 * a - 0.7 - 4.0 * up)) + 0.03 * math.sin(6 * up + 2 * a))


def crown(where):
    rng = random.Random(12)
    G = lambda s: rng.gauss(0, s)
    out = W.Cards()

    def lay(at, d, s, cell, turn):
        """A spray over `at`, facing d. turn: how far its tip points away from straight down."""
        face = W.unit(np.array(d) + (G(0.26), G(0.26), G(0.2) + 0.1))
        down = np.array((0.0, 0.0, -1.0)) + 0.35 * W.unit((d[0], d[1], 1e-3))
        down = W.unit(down - face * np.dot(down, face))
        across = np.cross(face, down)
        along = W.unit(down * math.cos(turn) + across * math.sin(turn) + face * 0.2)
        side = W.unit(np.cross(along, face))
        face = np.cross(side, along)
        q = rng.choice((-1, 1))
        grid, normals = [], []
        for v in (1.0, 0.5, 0.0):                                  # row 0 is the tip
            row, ns = [], []
            for u in (-0.5, 0.0, 0.5):
                p = at + along * s * (v - 0.55) + side * s * u * q - face * s * (0.24 * (v - 0.45) ** 2 + 0.38 * u * u) * (1 if np.dot(face, d) > 0 else -1)
                row.append(p)
                ns.append(W.unit(W.unit((p - MIDDLE) * (1, 1, 1.2)) + (0, 0, 0.45)))
            grid.append(row)
            normals.append(ns)
        both_sides(out, (grid, cell, normals))

    for share, n, cell, size, low in ((0.55, 130, DEEP, 4.4, -0.9), (0.78, 250, MID, 3.8, -0.95), (0.95, 430, LIT, 3.2, -0.9)):
        for i in range(n):
            z = 1 - (1 - low) * (i + 0.5) / n
            a = i * 2.39996 + 7 * share + G(0.12)
            d = np.array((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z))
            at = MIDDLE + d * reach(d) * share * rng.uniform(0.93, 1.04)
            lay(at, W.unit(d * (1, 1, 1.25)), size * rng.uniform(0.82, 1.12), cell if share < 0.9 or rng.random() < 0.75 else MID, G(0.5 + 0.9 * max(z, 0)))
    for points, _ in LIMBS[1:]:                                    # the ends of the boughs carry their own
        end = np.array(points[-1], float)
        if end[2] < 14:
            continue                                               # that is the swing's, below
        for i in range(4):
            d = W.unit((G(1) + end[0] * 0.12, G(1) + end[1] * 0.12, abs(G(0.8)) + 0.2))
            lay(end + d * rng.uniform(0.4, 1.3), d, rng.uniform(2.2, 2.8), rng.choice((LIT, LIT, MID)), G(0.7))
    for i in range(84):                                            # and the long one with the swing carries leaves all along
        d = W.unit((G(0.5) + 0.5, G(1) - 0.3, abs(G(0.6)) + 0.1))
        q = (i + 0.5) / 84
        c = np.array((3.4 + 4.7 * q, SWING_AT[1], 15.2 - 0.7 * q))
        lay(c + d * (1.4, 2.3, 1.2) * (0.7 if i % 3 == 0 else 1), d, rng.uniform(2.5, 3.1), MID if i % 3 == 0 else LIT, G(0.6))
    for i in range(90):                                            # and those that have come down already
        a, r = rng.uniform(0, TAU), 8.3 * math.sqrt(rng.uniform(0.06, 1))
        t, s = rng.uniform(0, TAU), rng.uniform(0.4, 0.55)
        at, x, y = np.array((r * math.cos(a), r * math.sin(a), 0.06 + 0.0006 * i)), np.array((math.cos(t), math.sin(t), G(0.06))), np.array((-math.sin(t), math.cos(t), G(0.06)))
        cards_single(out, at, x, y, s, i % 4, below=False)
    # The game puts the middle of the whole model on the spot: every side reaches equally far, so that this is the trunk.
    far = [[max(q * v[i] for v in out.v) for q in (-1, 1)] for i in (0, 1)]
    out.v = [tuple(v[i] * HALF_WIDE / far[i][int(v[i] > 0)] for i in (0, 1)) + (min(max(v[2], 0.02), TALL),) for v in out.v]
    return out.build("Leaves", leaf_material())


def cards_single(out, at, x, y, s, which, below=True):
    grid = [[at + x * s * u + y * s * v + np.array((0, 0, 0.14 * s * abs(u))) for u in (-1, 0, 1)] for v in (1, -1)]
    up = [[(0, 0, 1)] * 3] * 2
    if below:
        both_sides(out, (grid, SINGLE[which], up))
    else:
        out.sheet(grid, SINGLE[which], up)


def falling(name):
    def make(where):
        out = W.Cards()
        cards_single(out, np.array(LEAVES[name], float), np.array((1.0, 0, 0)), np.array((0, 1.0, 0)), 0.55, (ord(name[-1]) - 65) % 4)
        return out.build(name, leaf_material())
    return make


# ---------------------------------------------------------------------------
# The wood
# ---------------------------------------------------------------------------
def deco_golden_maple(s, rng):
    sw = s("MapleSwing")
    X, Y, Z = SWING_AT
    for q in (-1, 1):
        x = X + q * ROPES
        for r in (0, 1, 2):                                        # wound round the bough
            sw.lathe([(0.46, -0.07), (0.56, -0.07), (0.56, 0.07), (0.46, 0.07)], 12, "rope", M=garden.T((x + 0.15 * (r - 1), Y, Z)) @ garden.R(math.pi / 2, 4, "Y"), closed=True)
        sw.tube([(x, Y, Z - 0.45), (x, Y, BOARD + 0.62)], 0.085, "rope", 7)
        for e in (-1, 1):                                          # it splits over the board and goes round both its edges
            sw.tube([(x, Y, BOARD + 0.7), (x, Y + e * 0.42, BOARD + 0.24), (x, Y + e * 0.68, BOARD - 0.05), (x, Y + e * 0.55, BOARD - 0.34), (x, Y, BOARD - 0.36)], 0.07, "rope", 6)
        ball_at = (x, Y, BOARD + 0.72)
        D.ball(sw, ball_at, 0.17, "rope", 8, 5, 1.1)
    sw.box((2 * ROPES + 0.7, 1.3, 0.24), (X, Y, BOARD - 0.13), "board_c", 0.07)


X, Y, Z = SWING_AT
LIMBS = [
    ([(0, 0, 0), (0.3, 0.05, 3.0), (-0.2, 0.1, 6.2), (0.1, 0, 8.9), (0, 0, 11.4), (0.2, 0.1, 15.5), (0, 0, 21.5)], [1.5, 1.12, 1.0, 0.95, 0.7, 0.45, 0.14]),
    ([(0, 0, 8.4), (1.0, -0.3, 10.2), (2.5, -0.9, 12.0), (X - ROPES, Y, Z), (X, Y, Z), (X + ROPES, Y, Z), (8.6, -1.2, 12.9)], [0.68, 0.6, 0.52, 0.44, 0.42, 0.36, 0.2]),
    ([(0, 0, 8.8), (-1.4, -0.4, 10.8), (-3.3, -1.0, 12.5), (-6.4, -2.0, 15.4)], [0.66, 0.56, 0.42, 0.14]),
    ([(0, 0, 9.2), (0.2, 1.4, 11.2), (0.5, 3.3, 12.9), (1.2, 6.2, 15.6)], [0.6, 0.52, 0.4, 0.14]),
    ([(0, 0, 9.4), (0.0, -1.4, 11.8), (-0.4, -3.2, 13.8), (0.2, -5.6, 16.4)], [0.58, 0.5, 0.38, 0.14]),
    ([(0, 0, 11.4), (-1.6, 1.4, 14.0), (-3.6, 3.4, 16.8), (-4.8, 4.6, 19.0)], [0.46, 0.38, 0.26, 0.1]),
    ([(0, 0, 11.8), (1.8, 1.2, 14.4), (3.8, 2.4, 17.2), (5.0, 3.2, 19.2)], [0.46, 0.38, 0.26, 0.1]),
]
READY = {ITEM: dict({"Leaves": crown, "Body": woods.trunk(LIMBS, "maple", roots=7, reach=4.4, foot=1.5, step=0.11 if D.DRAFT else 0.085, tris=6500, seed=4)}, **{n: falling(n) for n in LEAVES})}
PACK = D.Pack("GoldenMaple", {"golden_maple": {ITEM: deco_golden_maple}}, {ITEM: (WIDE, WIDE, TALL)}, JOINTS, {}, more=1.7, ready=READY, pictures=4)


def previews(pack):
    D.scene((1500, 1500))
    pack.load({ITEM: (0, 0, math.radians(-14))})
    bpy.context.scene.cycles.diffuse_bounces = 1                   # the lawn would tint the leaves green
    D.shot("golden_maple", (0, -52, 12), (0, 0, 12.6), 58)


if __name__ == "__main__":
    PACK.main(previews)
