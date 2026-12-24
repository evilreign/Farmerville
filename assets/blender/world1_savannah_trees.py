"""The savannah's trees, low plants and flowers (the meshes in W1Pack_SavannahTrees), for Zones 7 to 9.

Built with the same tools as the meadow's and the jungle's (world1_trees.Plant), painted from world1_savannah_textures:
flat roofs of leaves on splayed limbs, swollen baobab trunks, candelabras of bare green arms, and seeding grasses.
"""
import math

from mathutils import Matrix, Vector

import trees as T
import world1_savannah_textures as ST
import world1_trees as WT
from world1_jungle_trees import crown, polar

UP, TAU = WT.UP, math.tau
V = WT.V
GREEN = ("puff_l", "puff_m", "puff_d")
GOLD = ("gold_l", "gold_l", "gold_d")
RUST = ("rust", "rust", "gold_d")


def plant(seed):
    return WT.Plant(seed, ST)


def roof(p, c, r, thick, size, cells, n=6, k=0.62, lift=0.0):
    """A flat cushion of leaves: one wide puff in the middle and smaller ones round its rim."""
    c = Vector(c)
    a0 = p.rng.uniform(0, 6)
    for i in range(n):
        q = r * p.rng.uniform(0.42, 0.52)
        p.puff(c + polar(a0 + i * TAU / n, r * k, lift * (i % 2) - 0.2), (q, q, thick * 0.9), size, 1.0, cells)
    p.puff(c + UP * thick * 0.35, (r * 0.66, r * 0.66, thick), size, 1.0, cells)


# ---------------------------------------------------------------------------
# Zone 7, Golden Plains (and the way in from the jungle)
# ---------------------------------------------------------------------------

def acacia_a():
    """The umbrella thorn: a wide flat roof on limbs that fan out from low down."""
    p = plant(1)
    p.limb([(0, 0, -0.3), (0.5, 0, 3.6), (-0.3, 0.2, 7.5)], [1.3, 1.05, 0.9], "acacia", 9, flare=0.6)
    p.roots(1.2, 5, 2.2, "acacia", 1.1)
    for i in range(6):
        a = i * TAU / 6 + 0.25
        L, z = 9.4 + (i % 2) * 1.4, 18.6 + (i % 3) * 0.5
        p.limb([(-0.2, 0.1, 6.4), polar(a, L * 0.32, 11.4), polar(a, L * 0.68, 15.6), polar(a, L, z)], [0.72, 0.56, 0.4, 0.2], "acacia", 6, smooth=2)
        p.puff(polar(a, L, z + 1.3), (5.0, 5.0, 2.1), 4.6, 1.0, GREEN)
    p.puff((0, 0, 21.2), (7.8, 7.8, 2.4), 4.8, 1.0, GREEN)
    p.bake_puffs()
    return p.out()


def acacia_b():
    """Three roofs at different heights on a trunk that leans with the wind."""
    p = plant(2)
    p.limb([(-3.0, 0, -0.3), (-2.0, 0, 5), (0.6, 0.2, 10.5), (2.2, 0, 17), (3.4, 0, 23)], [1.25, 1.0, 0.85, 0.65, 0.35], "acacia", 9, flare=0.6)
    for a, b, c in (((-1.4, 0, 7), (-5.0, 1.0, 10.8), (-8.6, 1.6, 13.4)), ((1.2, 0.1, 12), (5.6, -2.0, 14.4), (9.6, -2.8, 16.8)), ((2.4, 0, 18), (0.4, 2.6, 20), (-1.8, 4.2, 21.6))):
        p.limb([a, b, c], [0.62, 0.46, 0.22], "acacia", 6)
    roof(p, (-8.8, 1.6, 14.4), 5.6, 1.8, 4.2, GREEN, 5)
    roof(p, (10.0, -2.8, 17.8), 5.8, 1.8, 4.2, GREEN, 5)
    roof(p, (2.6, 1.0, 24.2), 9.4, 2.2, 4.8, GREEN, 7)
    p.bake_puffs()
    return p.out()


def marula():
    """A round golden crown: the Plains' shade tree."""
    p = plant(3)
    p.limb([(0, 0, -0.3), (0.4, 0, 4), (-0.2, 0.2, 8), (0, 0, 13)], [1.5, 1.2, 1.05, 0.7], "acacia", 9, flare=0.6)
    p.roots(1.4, 5, 2.4, "acacia", 1.2)
    for i in range(5):
        a = i * TAU / 5 + 0.3
        z = 14.4 + (i % 2) * 1.6
        p.limb([(0, 0, 8), polar(a, 3.4, 11.4), polar(a, 6.4, z)], [0.7, 0.5, 0.25], "acacia", 6)
        p.puff(polar(a, 6.4, z + 0.6), (4.9, 4.9, 4.0), 4.8, 0.95, GOLD)
    p.puff((0, 0, 18.6), (7.0, 7.0, 5.0), 5.2, 0.95, GOLD)
    p.bake_puffs()
    return p.out()


def sapling():
    p = plant(12)
    p.limb([(0, 0, -0.2), (0.4, 0, 2.6), (0.1, 0, 5.0)], [0.34, 0.27, 0.2], "acacia", 7, flare=0.5)
    for a, L, z in ((0.4, 2.0, 6.0), (2.5, 2.2, 6.6), (4.5, 1.9, 5.7)):
        p.limb([(0.2, 0, 3.4), polar(a, L * 0.6, z - 1.1), polar(a, L, z)], [0.2, 0.15, 0.08], "acacia", 5, smooth=2)
        p.puff(polar(a, L, z + 0.4), (2.2, 2.2, 1.0), 2.6, 1.0, GREEN)
    p.puff((0, 0, 7.4), (2.8, 2.8, 1.1), 2.8, 1.0, GREEN)
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Zone 8, Baobab Springs
# ---------------------------------------------------------------------------

def baobab_trunk(p, H, r, folds):
    """Bottle-shaped, with rounded folds running down into the roots."""
    p.limb([(0, 0, -0.3), (0.2, 0, H * 0.22), (0, 0.1, H * 0.52), (-0.1, 0, H * 0.82), (0, 0, H)], [r * 1.04, r * 1.10, r * 1.0, r * 0.78, r * 0.42], "baobab", 14, flare=0.12)
    for i in range(folds):
        a = i * TAU / folds + p.rng.uniform(-0.1, 0.1)
        q = p.rng.uniform(0.9, 1.1)
        p.limb([polar(a, r * 1.42 * q, -0.3), polar(a, r * 1.0, H * 0.09), polar(a, r * 0.93, H * 0.3), polar(a, r * 0.80, H * 0.58), polar(a, r * 0.42, H * 0.86)],
               [r * 0.30, r * 0.36, r * 0.32, r * 0.28, r * 0.16], "baobab", 7, smooth=2)


def baobab():
    """The giant of Zone 8: more trunk than tree, with small crowns on stubby arms."""
    p = plant(4)
    H = 25
    baobab_trunk(p, H, 4.7, 8)
    for i in range(8):
        a = i * TAU / 8 + 0.2
        L, z = (11.6, 31.0) if i % 2 else (9.0, 35.0)
        p.limb([(0, 0, H * 0.80), polar(a, L * 0.36, H * 0.98), polar(a, L * 0.70, z - 3.4), polar(a, L, z)], [1.7, 1.25, 0.8, 0.3], "baobab", 7)
        b = a + (0.42 if i % 4 < 2 else -0.42)
        q = polar(b, L * 1.05, z - 2.8)
        p.limb([polar(a, L * 0.62, z - 4.4), polar(b, L * 0.88, z - 3.6), q], [0.6, 0.42, 0.18], "baobab", 5, smooth=2)
        p.puff(polar(a, L, z + 0.8), (3.9, 3.9, 2.3), 4.4, 1.0, GREEN)
        p.puff(q + UP * 0.6, (2.6, 2.6, 1.7), 3.8, 1.0, GREEN)
    p.puff((0, 0, 36.4), (4.6, 4.6, 2.4), 4.4, 1.0, GREEN)
    p.limb([(0, 0, 22), (0.4, 0, 30), (0, 0, 36)], [1.3, 0.8, 0.3], "baobab", 6)
    p.bake_puffs()
    return p.out()


def baobab_young():
    p = plant(5)
    H = 11.5
    baobab_trunk(p, H, 2.1, 6)
    for i in range(5):
        a = i * TAU / 5 + 0.5
        L, z = 4.6 + (i % 2) * 0.9, 15.6 + (i % 2) * 1.8
        p.limb([(0, 0, H * 0.82), polar(a, L * 0.42, H * 1.06), polar(a, L, z)], [0.8, 0.55, 0.2], "baobab", 6)
        p.puff(polar(a, L, z + 0.6), (3.0, 3.0, 1.9), 3.6, 1.0, GREEN)
    p.puff((0, 0, 18.4), (3.6, 3.6, 2.0), 3.8, 1.0, GREEN)
    p.bake_puffs()
    return p.out()


def fever():
    """The fever tree: yellow-green bark, airy crowns, always near water."""
    p = plant(6)
    for x, y, lx, ly, H, r in ((-0.6, 0, -4.4, 1.0, 22, 0.95), (0.8, 0.4, 4.2, -1.2, 25, 1.0)):
        p.limb([(x, y, -0.3), (x + lx * 0.12, y + ly * 0.1, 6), (lx * 0.6, ly * 0.6, 14), (lx, ly, H)], [r, r * 0.8, r * 0.6, r * 0.26], "fever", 8, flare=0.6)
        for i in range(4):
            a = i * TAU / 4 + x
            z = H - 5.5 + 1.5 * i
            c = V(lx, ly, 0) * (0.72 + 0.07 * i)
            q = c + polar(a, 4.8, z)
            p.limb([c * 0.9 + UP * (z - 5), c + polar(a, 2.4, z - 1.8), q], [0.42, 0.3, 0.12], "fever", 5, smooth=2)
            p.puff(q + UP * 0.5, (3.7, 3.7, 1.9), 4.0, 0.9, ("fever", "fever", "puff_l"))
        p.puff((lx, ly, H + 0.8), (4.5, 4.5, 2.3), 4.2, 0.9, ("fever", "fever", "puff_l"))
    p.bake_puffs()
    return p.out()


def doum():
    """The doum palm: a trunk that forks twice, with a fan crown on every arm."""
    p = plant(7)
    p.limb([(0, 0, -0.3), (0.3, 0, 4), (0, 0, 8.4)], [0.95, 0.78, 0.74], "quiver", 9, flare=0.6)
    for a, L, z, k in ((0.3, 5.2, 18.5, 1.0), (2.5, 4.8, 21.5, 1.05), (4.4, 5.0, 16.4, 0.95)):
        top = polar(a, L, z)
        p.limb([(0, 0, 7.6), polar(a, L * 0.55, 8 + (z - 8) * 0.42), polar(a, L * 0.95, 8 + (z - 8) * 0.78), top], [0.7, 0.55, 0.48, 0.5], "quiver", 7)
        crown(p, top, ((7, 5.4 * k, 4.6 * k, 0.05, 0.5, 0.12), (6, 5.4 * k, 4.6 * k, 0.6, 0.5, 0.12), (4, 4.6 * k, 4.0 * k, 1.8, 0.35, 0.1)), "palm", T.Canopy(top - UP * 1.5, V(5.5, 5.5, 5)), (0, 0.3, 0.6, 0.82, 1.0))
    return p.out()


# ---------------------------------------------------------------------------
# Zone 9, Red Rock Ridge
# ---------------------------------------------------------------------------

def candelabra():
    """A tree euphorbia: dozens of bare green arms, all pointing up."""
    p = plant(8)
    p.limb([(0, 0, -0.3), (0.2, 0, 4), (0, 0, 8.5)], [1.15, 0.95, 0.9], "acacia", 8, flare=0.5)
    for ring, n, L, z0, z1 in ((0, 9, 7.0, 7.0, 17.4), (1, 7, 4.4, 8.2, 20.4), (2, 4, 1.9, 8.8, 22.4)):
        for i in range(n):
            a = (i + 0.5 * (ring % 2)) * TAU / n + p.rng.uniform(-0.1, 0.1)
            z, l = z1 * p.rng.uniform(0.92, 1.05), L * p.rng.uniform(0.9, 1.08)
            pts = [polar(a, 0.3, z0), polar(a, l * 0.62, z0 + 1.6), polar(a, l * 0.96, z0 + 4.4), polar(a, l * 1.06, z)]
            p.limb(pts, [0.50, 0.56, 0.62, 0.34], "fever", 5, smooth=2)
            if ring < 2 and i % 2 == 0:
                b = a + 0.3
                p.limb([polar(a, l * 0.9, z0 + 3.4), polar(b, l * 1.12, z0 + 5.2), polar(b, l * 1.16, z * 0.88)], [0.42, 0.5, 0.3], "fever", 5, smooth=2)
    return p.out()


def quiver():
    """The quiver tree: golden flaking bark, forking again and again, a rosette on each tip."""
    p = plant(9)
    p.limb([(0, 0, -0.3), (0.2, 0, 4), (0, 0, 8)], [1.45, 1.15, 0.95], "quiver", 9, flare=0.5)
    for i in range(4):
        a = i * TAU / 4 + 0.4
        m = polar(a, 2.9, 11.8 + (i % 2))
        p.limb([(0, 0, 7), polar(a, 1.5, 9.6), m], [0.72, 0.6, 0.48], "quiver", 7, smooth=2)
        for j in (-1, 0, 1):
            b = a + j * 0.52
            t = polar(b, 5.4 - abs(j) * 0.3 + (j == 0) * 0.5, 15.0 + (i % 2) + (j == 0) * 1.6)
            p.limb([m, m.lerp(t, 0.5) + UP * 0.2, t], [0.44, 0.34, 0.28], "quiver", 5, smooth=2)
            crown(p, t, ((7, 2.7, 1.3, 0.35, 0.10, 0.2), (5, 2.7, 1.2, 1.3, 0.05, 0.2), (3, 2.3, 1.0, 4.0, 0, 0.2)), "aloe", T.Canopy(t, V(3, 3, 3)), (0, 0.5, 1.0))
    return p.out()


def dead_thorn():
    """Bare and silvery, with a tuft of dry leaves left on two of its arms."""
    p = plant(10)
    p.limb([(0, 0, -0.3), (0.9, 0, 4.4), (-0.4, 0.2, 9.5), (0.6, 0, 15), (1.6, 0.4, 19)], [1.2, 0.95, 0.75, 0.45, 0.12], "baobab", 8, flare=0.7)
    p.roots(1.1, 5, 2.4, "baobab", 1.1)
    arms = (((0.6, 0, 6), (4.0, -0.8, 8.6), (7.4, -1.4, 12.4)), ((-0.3, 0.2, 8.6), (-4.0, 0.8, 11.0), (-7.0, 0.4, 15.4)), ((0, 0.1, 11), (1.8, 3.2, 13.6), (2.6, 5.4, 17.4)), ((0.4, 0, 13), (-1.4, -2.6, 15.4), (-1.6, -4.6, 18.6)))
    for a, b, c in arms:
        a, b, c = V(*a), V(*b), V(*c)
        p.limb([a, b, c], [0.5, 0.36, 0.09], "baobab", 6)
        s = (c - b).normalized()
        o = s.cross(UP).normalized()
        for e in (-1, 1):
            m = b.lerp(c, 0.35 if e > 0 else 0.6)
            p.limb([m, m + s * 1.6 + o * e * 1.5, m + s * 2.6 + o * e * 2.0 + UP * 1.6], [0.24, 0.17, 0.05], "baobab", 5, smooth=2)
    p.puff((7.4, -1.4, 12.8), (2.2, 2.2, 1.0), 2.8, 0.9, GOLD)
    p.puff((-1.6, -4.6, 18.8), (2.0, 2.0, 0.9), 2.8, 0.9, GOLD)
    p.bake_puffs()
    return p.out()


def acacia_red():
    """An acacia in rust: two decks of leaves, broad and low."""
    p = plant(11)
    p.limb([(0, 0, -0.3), (-0.7, 0, 4), (0.5, 0, 8.4), (0, 0, 13), (0.6, 0, 18)], [1.35, 1.1, 0.92, 0.7, 0.3], "acacia", 9, flare=0.6)
    p.roots(1.2, 5, 2.4, "acacia", 1.1)
    for i in range(5):
        a = i * TAU / 5 + 0.1
        L = 8.2 + (i % 2) * 1.2
        p.limb([(0.2, 0, 7.6), polar(a, L * 0.45, 11.2), polar(a, L, 13.6)], [0.62, 0.45, 0.2], "acacia", 6)
        p.puff(polar(a, L, 14.6), (4.5, 4.5, 1.9), 4.4, 1.0, RUST)
    roof(p, (0.4, 0, 19.4), 7.0, 2.1, 4.6, RUST, 6)
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Low plants
# ---------------------------------------------------------------------------

def mounds(seed, spots, cells, size=2.5):
    p = plant(seed)
    for x, y, r, h in spots:
        p.puff((x, y, h * 0.4), (r, r, h * 0.6), size, 1.2, cells, zmin=-0.2)
    p.bake_puffs()
    return p


def bush_thorn():
    p = mounds(20, ((0, 0, 2.2, 3.6), (2.0, 0.6, 1.6, 2.6), (-1.8, -0.5, 1.7, 2.9), (0.3, -1.9, 1.4, 2.0)), GREEN)
    for i in range(7):                                       # twigs sticking out of the top
        a = i * 2.4
        p.limb([polar(a, 0.6, 1.6), polar(a, 1.6, 3.2), polar(a + 0.2, 2.5, 4.3)], [0.12, 0.09, 0.03], "acacia", 4, smooth=1)
    return p.out()


def bush_golden():
    return mounds(21, ((0, 0, 2.0, 3.9), (1.7, 0.6, 1.5, 2.9), (-1.6, 0.4, 1.6, 3.2), (-0.2, -1.7, 1.4, 2.2)), GOLD).out()


def bush_aloe():
    """Three toothed rosettes, the largest with a candle of flowers."""
    p = plant(22)
    for x, y, k in ((0, 0, 1.0), (2.5, 1.0, 0.7), (-1.9, 1.5, 0.78)):
        at = V(x, y, 0.05)
        crown(p, at, ((9, 3.5 * k, 1.7 * k, 0.45, 0.10, 0.2), (7, 3.5 * k, 1.6 * k, 1.1, 0.05, 0.2), (4, 2.9 * k, 1.3 * k, 3.0, 0.0, 0.2)), "aloe", T.Canopy(at, V(3, 3, 3)), (0, 0.35, 0.7, 1.0))
    for dx, dy, h in ((0.3, 0.1, 5.4), (-0.5, 0.2, 4.6)):
        p.limb([(dx * 0.3, dy, 0.6), (dx * 0.7, dy, h * 0.6), (dx, dy, h)], [0.11, 0.09, 0.07], "fever", 5, smooth=1)
        p.puff((dx, dy, h - 0.2), (0.42, 0.42, 1.15), 1.0, 1.0, ("rust", "rust", "gold_l"), sub=1)
    p.bake_puffs()
    return p.out()


def bush_spear():
    """A stand of banded spear leaves, straight up."""
    p = plant(23)
    whole = T.Canopy(V(0, 0, 1.4), V(3, 3, 4))
    for i in range(22):
        a, r = i * 2.4, 1.9 * math.sqrt((i + 0.3) / 22)
        H = (5.0 - 1.2 * r) * p.rng.uniform(0.8, 1.1)
        f = polar(a, r)
        out = polar(a, 0.10 + 0.16 * r)
        pts = [f, f + out * H * 0.4 + UP * H * 0.5, f + out * H + UP * H]
        s = polar(a + math.pi / 2 + p.rng.uniform(-0.6, 0.6))
        p.ribbon(pts, 1.9, "spear", s, whole.normal, fold=0.12, flip=True)
    return p.out()


def grass(seed, cell, spots):
    p = plant(seed)
    WT.upright(p, cell, spots)
    return p.out()


def golden_grass():
    return grass(24, "grass", ((0, 0, 4.8, 4.2, 4), (2.0, 0.6, 3.6, 3.2, 3), (-1.9, 0.5, 4.0, 3.4, 3), (0.2, -2.0, 3.0, 2.8, 3)))


def olive_grass():
    return grass(25, "grass_o", ((0, 0, 4.4, 4.0, 4), (1.9, 0.7, 3.3, 3.0, 3), (-1.9, 0.4, 3.6, 3.2, 3), (0.1, -1.9, 2.8, 2.6, 3)))


def red_grass():
    return grass(26, "grass_r", ((0, 0, 4.2, 3.8, 4), (1.9, 0.5, 3.2, 3.0, 3), (-1.7, 0.6, 3.5, 3.0, 3), (0.3, -1.9, 2.6, 2.6, 3)))


def dry_patch():
    """Ground cover: low tufts and a few creeping leaves."""
    p = plant(27)
    WT.upright(p, "grass", tuple((polar(i * 2.4, 2.6 * math.sqrt(i / 7)).x, polar(i * 2.4, 2.6 * math.sqrt(i / 7)).y, p.rng.uniform(1.2, 2.0), p.rng.uniform(1.6, 2.2), 2) for i in range(8)))
    dome = T.Canopy(V(0, 0, -3), V(6, 6, 4))
    for i in range(7):
        a, r = i * 2.4 + 1, 2.6 * math.sqrt((i + 0.5) / 7)
        p.card(polar(a, r, 0.40 - 0.08 * r), (UP + polar(a, 0.12 * r)).normalized(), 1.7, "gold_l" if i % 2 else "ivy", dome, spin=p.rng.uniform(0, 6), double=True, cup=0.1)
    return p.out()


def papyrus():
    return grass(28, "papyrus", ((0, 0, 7.4, 6.0, 4), (2.2, 0.8, 5.6, 4.8, 3), (-2.1, 0.6, 6.2, 5.2, 3)))


# ---------------------------------------------------------------------------
# Flowers
# ---------------------------------------------------------------------------
FLOWER = {  # height, width, clumps [(x, y, scale)], blooms seen from above, bloom size
    "LionsEar": (5.2, 4.2, ((0, 0, 1), (1.3, 0.7, 0.78)), 5, 0.8), "SunDaisy": (3.0, 3.6, ((0, 0, 1), (1.3, 0.6, 0.8)), 10, 0.85),
    "Everlasting": (2.8, 3.6, ((0, 0, 1), (-1.2, 0.7, 0.8)), 10, 0.75), "Agapanthus": (4.6, 4.2, ((0, 0, 1), (1.3, -0.6, 0.76)), 3, 1.2),
    "Crinum": (4.0, 4.0, ((0, 0, 1), (-1.3, 0.6, 0.78)), 6, 0.9), "FireLily": (4.4, 4.0, ((0, 0, 1), (1.2, 0.7, 0.78)), 6, 0.9),
    "DesertRose": (3.8, 3.8, ((0, 0, 1), (1.5, 0.8, 0.66)), 8, 0.75), "Protea": (4.2, 4.4, ((0, 0, 1), (-1.4, 0.7, 0.74)), 4, 1.2),
}


def flower(kind):
    H, W, clumps, blooms, size = FLOWER[kind]
    p = plant(40 + ST.FLOWERS.index(kind))
    rng = p.rng
    nr = lambda q: (UP * 0.85 + V(q.x, q.y, 0) * 0.12).normalized()
    u0, v0, u1, v1 = ST.flower_rect(kind)
    for x, y, k in clumps:
        a0 = rng.uniform(0, 3)
        for i in range(3):
            s, c = polar(a0 + i * math.pi / 3, W * k / 2), V(x, y, 0)
            q = [c - s, c + s, c + s + UP * H * k, c - s + UP * H * k]
            p.quad(q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [nr(t) for t in q])
    u0, v0, u1, v1 = ST.flower_rect(kind, top=True)
    for i in range(blooms):
        x, y, k = clumps[i % len(clumps)]
        a, r = rng.uniform(0, 6.28), rng.uniform(0.1, 0.36) * W * k
        c = V(x, y, H * k * rng.uniform(0.72, 0.9)) + polar(a, r)
        m = (UP + polar(a, rng.uniform(0.2, 0.6))).normalized()
        t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m) @ m.orthogonal().normalized() * size / 2
        b = m.cross(t)
        p.quad([c - t - b, c + t - b, c + t + b, c - t + b], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], nr(c))
    return {"Petals": p.leaves}


PLANTS = {
    "W1_Tree_Acacia_A": acacia_a, "W1_Tree_Acacia_B": acacia_b, "W1_Tree_Marula": marula, "W1_Tree_SavannahSapling": sapling,
    "W1_Tree_Baobab": baobab, "W1_Tree_BaobabYoung": baobab_young, "W1_Tree_Fever": fever, "W1_Tree_DoumPalm": doum,
    "W1_Tree_Candelabra": candelabra, "W1_Tree_Quiver": quiver, "W1_Tree_DeadThorn": dead_thorn, "W1_Tree_Acacia_Red": acacia_red,
    "W1_Bush_Thorn": bush_thorn, "W1_Bush_Golden": bush_golden, "W1_Bush_Aloe": bush_aloe, "W1_Bush_Spear": bush_spear,
    "W1_GoldenGrass": golden_grass, "W1_OliveGrass": olive_grass, "W1_RedGrass": red_grass, "W1_DryPatch": dry_patch, "W1_Papyrus": papyrus,
}
for _k in ST.FLOWERS:
    PLANTS["W1_Flowers_" + _k] = (lambda k: lambda: flower(k))(_k)
