"""The rooster race's second course for each zone, as three packs to import: W1Pack_RaceD (apple orchard, railroad,
bandit canyon), W1Pack_RaceE (lost temple, haunted hollow, pirate cove) and W1Pack_RaceF (clockwork city, cloud kingdom,
diamond palace). The pieces, their sizes and the rules are those of race_courses.py, which also has the shared shapes.

    python assets/blender/race_courses2.py              # all packs, textures, previews
    python assets/blender/race_courses2.py --draft      # quick low-quality run into /tmp/w1draft
Options: --pack RaceD, --only Orchard,Bandit (previews of those), --no-preview, --no-build
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import race_courses as RC  # noqa: E402
from race_courses import (B, TAU, V, WP, along, barrel, cone, crystals_gold, flame, lantern, mesa, pickaxe, planet, puddle, puff, ring, rocks,  # noqa: E402,F401
                          saguaro, sign, skull, smooth, sol, spike, star, torus, vine)
from mathutils import Matrix, Vector  # noqa: E402

PACKS = {"RaceD": ("Bandit", "Orchard", "Railway"), "RaceE": ("Haunted", "Pirate", "Temple"), "RaceF": ("Clock", "Cloud", "Diamond")}
GLOW = {"Orchard": (255, 222, 110), "Railway": (255, 190, 96), "Bandit": (255, 140, 60), "Temple": (70, 240, 200), "Haunted": (255, 170, 50),
        "Pirate": (255, 212, 96), "Clock": (96, 240, 214), "Cloud": (255, 214, 60), "Diamond": (255, 110, 214)}
# track, and the ground beside it: the same as in Shared/Training/RaceThemes.luau
GROUND = {"Orchard": ((150, 112, 76), (112, 160, 74)), "Railway": ((128, 116, 106), (170, 146, 110)), "Bandit": ((186, 104, 70), (206, 126, 84)),
          "Temple": ((146, 140, 116), (88, 126, 70)), "Haunted": ((82, 70, 92), (62, 72, 60)), "Pirate": ((214, 184, 130), (236, 210, 156)),
          "Clock": ((122, 92, 72), (96, 82, 80)), "Cloud": ((168, 196, 236), (208, 222, 246)), "Diamond": ((206, 170, 226), (226, 208, 242))}


def ball(k, at, r, key, sides=12, rows=7, sz=1.0, M=None):
    """race_courses' ball, but `at` still counts when there is a matrix."""
    RC.ball(k, at, r, key, sides, rows, sz, None if M is None else M @ Matrix.Translation(at))


X90, Y90 = Matrix.Rotation(math.pi / 2, 4, "X"), Matrix.Rotation(math.pi / 2, 4, "Y")

B.PAINTS.update({
    # orchard
    "o_apple": sol((190, 34, 38), (236, 78, 62), 0.7), "o_leaf": sol((66, 132, 56), (124, 184, 82), 1.3), "o_leaf2": sol((92, 152, 62), (154, 204, 96), 1.3),
    "o_wicker": ("planks", dict(c0=(176, 126, 74), c1=(214, 166, 108), w=0.3, mode="h", gap=(124, 82, 50))),
    # railroad
    "t_green": sol((34, 92, 78), (62, 132, 108), 0.6), "t_red": sol((176, 44, 42), (218, 78, 66), 0.6), "t_black": sol((44, 46, 56), (78, 82, 96), 0.6),
    "t_brass": sol((200, 144, 56), (250, 206, 110), 0.7), "t_steel": sol((132, 140, 152), (186, 194, 206), 0.7),
    # bandit canyon
    "b_tnt": ("planks", dict(c0=(176, 58, 46), c1=(208, 86, 66), w=0.55, mode="h", gap=(112, 34, 32))), "b_tar": sol((34, 28, 34), (62, 52, 60), 0.6),
    "b_sack": sol((192, 156, 104), (228, 196, 144), 0.9), "b_paper": sol((226, 204, 158), (250, 236, 200), 0.6),
    # lost temple
    "e_stone": sol((150, 142, 112), (198, 190, 154), 0.9), "e_dark": sol((104, 104, 86), (146, 144, 116), 0.9), "e_moss": sol((86, 128, 60), (138, 174, 84), 1.2),
    "e_jade": sol((32, 140, 116), (84, 200, 164), 0.6), "e_pool": sol((30, 126, 132), (84, 190, 186), 0.6),
    # haunted hollow
    "h_pump": sol((208, 98, 28), (250, 150, 56), 0.7), "h_pump2": sol((178, 78, 24), (222, 120, 44), 0.7), "h_wood": sol((66, 54, 72), (108, 92, 112), 1.3),
    "h_wall": ("planks", dict(c0=(92, 80, 108), c1=(124, 110, 140), w=0.55, mode="h", gap=(58, 48, 72))), "h_roof": sol((52, 40, 72), (86, 68, 112), 0.8),
    "h_stone": sol((116, 114, 130), (164, 162, 178), 0.9), "h_brew": sol((78, 170, 58), (156, 230, 92), 0.6), "h_ghost": sol((222, 228, 244), (255, 255, 255), 0.5),
    # pirate cove
    "p_hull": ("planks", dict(c0=(122, 78, 50), c1=(164, 112, 74), w=0.5, mode="h", gap=(74, 46, 32))), "p_sail": sol((232, 220, 192), (254, 248, 230), 0.6),
    "p_sea": sol((26, 124, 168), (88, 190, 214), 0.6), "p_shark": sol((90, 112, 134), (136, 158, 178), 0.6), "p_palm": sol((54, 136, 70), (118, 190, 88), 1.0),
    # clockwork city
    "c_copper": sol((172, 92, 58), (226, 142, 98), 0.7), "c_bronze": sol((124, 84, 54), (170, 122, 80), 0.7), "c_face": sol((238, 228, 200), (255, 250, 232), 0.4),
    "c_oil": sol((40, 36, 48), (78, 70, 92), 0.6),
    # cloud kingdom
    "k_cloud": sol((222, 230, 248), (255, 255, 255), 0.5), "k_storm": sol((98, 106, 142), (150, 158, 194), 0.6), "k_marble": sol((226, 224, 236), (255, 254, 255), 0.5),
    "k_sky": sol((86, 164, 236), (158, 214, 255), 0.6), "k_blue": sol((66, 110, 206), (112, 158, 240), 0.6),
    # diamond palace
    "d_dia": sol((172, 226, 250), (242, 253, 255), 0.5), "d_dia2": sol((112, 190, 240), (190, 234, 255), 0.5), "d_rose": sol((240, 130, 190), (255, 200, 230), 0.5),
    "d_lilac": sol((164, 122, 230), (214, 184, 255), 0.5), "d_mint": sol((104, 220, 180), (184, 250, 222), 0.5), "d_sun": sol((250, 196, 80), (255, 236, 150), 0.5),
    "d_white": sol((238, 230, 244), (255, 252, 255), 0.5),
})


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def gear(k, M, r, t, teeth, key, hub, spokes=0):
    """A cog lying in M's XY plane."""
    if spokes:
        k.lathe([(r * 0.62, -t / 2), (r * 0.86, -t / 2), (r * 0.86, t / 2), (r * 0.62, t / 2)], max(16, teeth), key, M=M, closed=True)
        for i in range(spokes):
            k.box((r * 0.6, r * 0.16, t * 0.7), (r * 0.38, 0, 0), key, 0.0, M=M @ Matrix.Rotation(TAU * i / spokes, 4, "Z"))
    else:
        k.lathe([(r * 0.86, -t / 2), (r * 0.86, t / 2)], max(16, teeth), key, M=M)
    for i in range(teeth):
        k.box((r * 0.24, r * 1.9 / teeth * 1.4, t * 0.9), (r * 0.94, 0, 0), key, 0.0, M=M @ Matrix.Rotation(TAU * i / teeth, 4, "Z"))
    k.lathe([(r * 0.26, -t * 0.8), (r * 0.26, t * 0.8)], 10, hub, M=M)


def apple(k, at, r, key="o_apple", tilt=0.0, leaf=True):
    M = Matrix.Translation(at) @ Matrix.Rotation(tilt, 4, "Y")
    k.lathe([(0, -0.78 * r), (0.5 * r, -0.92 * r), (0.9 * r, -0.4 * r), (1.0 * r, 0.12 * r), (0.8 * r, 0.7 * r), (0.4 * r, 0.86 * r), (0, 0.62 * r)], 12, key, M=M)
    k.tube([M @ V(0, 0, 0.6 * r), M @ V(0.08 * r, 0, 1.25 * r)], [0.07 * r, 0.09 * r], "bark", 5)
    if leaf:
        k.lathe([(0, -0.5), (0.24, -0.1), (0.18, 0.25), (0, 0.5)], 6, "o_leaf", M=M @ Matrix.Translation((0.46 * r, 0, 1.12 * r)) @ Matrix.Rotation(1.2, 4, "Y") @ Matrix.Diagonal((r, r * 0.35, r, 1)))


def basket(k, at, r, h, fill=None):
    k.lathe([(r * 0.78, 0), (r, h), (r * 0.9, h), (r * 0.86, h * 0.8), (0, h * 0.8)], 12, "o_wicker", at=at)
    torus(k, Matrix.Translation((at[0], at[1], at[2] + h)), r * 0.97, r * 0.09, "rope", 14, 5)
    if fill:
        for x, y, z in ((-0.36, -0.2, 0.0), (0.36, -0.22, 0.02), (0.0, 0.36, 0.0), (0.0, -0.02, 0.42)):
            apple(k, (at[0] + x * r, at[1] + y * r, at[2] + h + z * r), r * 0.4, fill, x * 0.6)


def crate(k, at, w, d, h, key="r_plankh", trim="r_plank", rz=0.0):
    M = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z")
    k.box((w * 0.95, d * 0.95, h), (0, 0, h / 2), key, 0.03, M=M)
    for e in (-1, 1):
        for f in (-1, 1):
            k.box((w * 0.14, d * 0.14, h * 1.03), (e * w * 0.46, f * d * 0.46, h / 2), trim, 0.02, M=M)
        for z in (0.08, 0.92):
            k.box((w, d * 0.08, h * 0.14), (0, e * d * 0.48, h * z), trim, 0.02, M=M)
            k.box((w * 0.08, d, h * 0.14), (e * w * 0.48, 0, h * z), trim, 0.02, M=M)


def letter_bars(k, M, segs, w, d, key):
    """Strokes ((x0, z0), (x1, z1)) standing in M's XZ plane."""
    for (x0, z0), (x1, z1) in segs:
        k.beam(M @ V(x0, 0, z0), M @ V(x1, 0, z1), w, d, M.to_3x3() @ V(0, -1, 0), key, 0.0, ext=w * 0.3)


def tree(s, at, h, r, seed, fruit=None, leaves=("o_leaf", "o_leaf2")):
    k, (x, y, z) = s.k, at
    rng = random.Random(seed)
    vine(k, [(x, y, z), (x + 0.15 * r, y, z + h * 0.3), (x, y, z + h * 0.62)], [r * 0.24, r * 0.15, r * 0.13], "bark", 9)
    for i in range(3):
        a = i * 2.1 + seed
        vine(k, [(x, y, z + h * 0.42), (x + math.cos(a) * r * 0.45, y + math.sin(a) * r * 0.45, z + h * 0.66)], [r * 0.1, r * 0.06], "bark", 6)
    lumps = [(0, 0, h * 0.86, r * 0.8)] + [(math.cos(i * TAU / 5 + seed) * r * 0.6, math.sin(i * TAU / 5 + seed) * r * 0.6, h * (0.68 + 0.05 * (i % 2)), r * 0.58) for i in range(5)]
    for i, (dx, dy, dz, q) in enumerate(lumps):
        puff(k, (x + dx, y + dy, z + dz), q, leaves[i % 2], seed + i, 0.85, 9, 6)
    if fruit:
        for i in range(7):
            a = i * 2.4 + seed * 0.7
            apple(k, (x + math.cos(a) * r * 1.05, y + math.sin(a) * r * 1.05, z + h * (0.62 + 0.1 * (i % 3))), r * 0.14, fruit, 0, False)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 1: apple orchard
# ---------------------------------------------------------------------------------------------------------------------
def orchard_hurdle(s):                                      # a picking ladder across two baskets
    k = s.k
    for x in (-2.15, 2.15):
        basket(k, (x, 0, 0), 0.62, 1.15, "o_apple")
    for y in (-0.34, 0.34):
        k.tube([(-2.55, y, 1.42), (2.55, y, 1.42)], 0.11, "r_plank", 6)
    for i in range(8):
        k.tube([(-2.1 + i * 0.6, -0.34, 1.42), (-2.1 + i * 0.6, 0.34, 1.42)], 0.075, "r_grey", 5)


def orchard_bale(s):                                        # apple crates
    k = s.k
    crate(k, (-1.08, 0, 0), 2.05, 1.9, 1.35)
    crate(k, (1.08, 0.05, 0), 2.05, 1.9, 1.35, rz=0.06)
    crate(k, (0.05, 0, 1.38), 2.1, 1.8, 1.3, rz=-0.08)
    for x, y, z in ((-0.45, -0.3, 2.95), (0.4, -0.32, 2.98), (0.0, 0.4, 2.95), (0.02, 0.0, 3.6)):
        apple(k, (x, y, z), 0.5, "o_apple", x * 0.5)
    apple(k, (-1.6, -0.2, 1.75), 0.42, "o_leaf2", -0.3)
    apple(k, (1.65, -0.2, 1.75), 0.42, "o_leaf2", 0.3)


def orchard_mud(s):
    puddle(s, "r_pond", "r_leather", seed=2)
    k = s.k
    for x, y, r, key in ((-0.7, 0.8, 0.42, "o_apple"), (0.7, -0.7, 0.46, "o_apple"), (0.55, 1.4, 0.36, "o_leaf2")):    # apple bobbing
        apple(k, (x, y, 0.28), r, key, 0.2)
    for i in range(5):
        a = i * 1.3 + 0.4
        s.rock((0.6, 0.5, 0.3), (math.cos(a) * 2.1, math.sin(a) * 2.7, 0), "o_leaf")


def orchard_boost(s):
    apple(s.k, (0, 0, 1.15), 0.95, "r_gold")
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.2)) @ Matrix.Rotation(0.3, 4, "Y"), 1.25, 0.07, "r_glow", 22, 5)


def orchard_rail(s):                                        # a white picket fence
    k = s.k
    k.box((0.5, 0.5, 2.6), (-4.0, 0, 1.3), "r_white", 0.06)
    apple(k, (-4.0, 0, 2.9), 0.34)
    for z in (0.8, 1.9):
        k.box((7.5, 0.16, 0.26), (0, 0.08, z), "r_white", 0.03)
    for i in range(8):
        x = -3.2 + i * 0.92
        k.prism([(x - 0.25, 0.2), (x + 0.25, 0.2), (x + 0.25, 2.15), (x, 2.5), (x - 0.25, 2.15)], -0.14, 0.0, "r_white", axis="Y", bevel=0.02)


def orchard_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        tree(s, (e * 11.4, 0.4, 0), 15.0, 3.3, 3 + e, "o_apple")
        k.box((0.9, 0.9, 13.2), (e * 9.2, -0.2, 6.6), "r_plank", 0.1)
        k.beam((e * 9.2, -0.2, 9.6), (e * 6.9, -0.2, 12.6), 0.5, 0.5, (0, 1, 0), "r_plank", 0.06)
        basket(k, (e * 9.6, -2.1, 0), 1.0, 1.5, "o_apple")
        k.tube([(e * 7.7, -0.3, 12.7), (e * 7.7, -0.3, 11.6)], 0.05, "r_iron", 4)
        lantern(s, (e * 7.7, -0.3, 10.7), 1.1)
    k.box((20.6, 0.9, 0.9), (0, -0.2, 13.2), "r_plank", 0.1)
    for y in (-0.35, 0.35):                                 # a ladder against the left tree
        k.tube([(-13.2, -3.4 + y * 0.4, 0), (-12.4 + y, -2.2, 8.0)], 0.11, "r_grey", 5)
    for i in range(7):
        t = (i + 0.7) / 7.6
        a, b = V(-13.2, -3.54, 0).lerp(V(-12.75, -2.2, 8.0), t), V(-13.2, -3.26, 0).lerp(V(-12.05, -2.2, 8.0), t)
        k.tube([a, b], 0.07, "r_grey", 5)
    apple(k, (0, -0.3, 15.0), 1.3)
    for i in range(9):                                      # a garland of leaves
        x = -8.0 + i * 2.0
        puff(k, (x, -0.55, 13.75 - 0.25 * (i % 2)), 0.62, "o_leaf" if i % 2 else "o_leaf2", i, 0.8, 7, 5)
        if i % 2 == 0 and abs(x) > 1:
            ball(g, (x + 1.0, -0.8, 13.5), 0.2, "r_glow", 7, 4)
    sign(s, 11.0, key="r_plankh", frame="r_white", y=-0.95)


def orchard_decora(s):
    k = s.k
    tree(s, (0, 0, 0), 10.0, 3.3, 6, "o_apple")
    basket(k, (2.1, -1.9, 0), 0.8, 1.2, "o_apple")
    for y in (-0.32, 0.32):
        k.tube([(-3.1, -0.9 + y, 0), (-1.7, -0.5 + y, 6.2)], 0.1, "r_plank", 5)
    for i in range(7):
        t = (i + 0.7) / 7.8
        p = V(-3.1, -0.9, 0).lerp(V(-1.7, -0.5, 6.2), t)
        k.tube([p - V(0, 0.32, 0), p + V(0, 0.32, 0)], 0.06, "r_plank", 5)


def orchard_decorb(s):                                      # a wheelbarrow
    k = s.k
    k.loft([[V(sx * w, sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((0.85, 0.55, 0.85), (1.3, 0.85, 1.65))], "r_front", bevel=0.05)
    M = Matrix.Translation((-1.45, 0, 0.6)) @ X90
    k.lathe([(0.42, -0.12), (0.6, -0.12), (0.6, 0.12), (0.42, 0.12)], 16, "r_iron", M=M, closed=True)
    k.lathe([(0.14, -0.2), (0.14, 0.2)], 8, "r_gold", M=M)
    for i in range(6):
        a = TAU * i / 6
        k.tube([(-1.45, 0, 0.6), (-1.45 + math.cos(a) * 0.5, 0, 0.6 + math.sin(a) * 0.5)], 0.05, "r_plank", 4)
    for e in (-1, 1):
        k.tube([(-1.45, e * 0.3, 0.6), (0.4, e * 0.55, 0.9), (2.1, e * 0.6, 1.35)], 0.09, "r_plank", 6)
        k.tube([(0.8, e * 0.55, 1.0), (0.95, e * 0.6, 0)], 0.09, "r_plank", 6)
    for x, y in ((-0.6, -0.25), (0.15, -0.35), (0.75, 0.1), (-0.1, 0.35)):
        apple(k, (x, y, 1.85), 0.44, "o_apple", x * 0.4)
    apple(k, (0.1, 0.0, 2.4), 0.42)
    puff(k, (1.3, 1.3, 0.5), 0.8, "o_leaf2", 3, 0.8, 8, 5)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 2: railroad
# ---------------------------------------------------------------------------------------------------------------------
def track_piece(k, x0, x1, z=0.0, y=0.0, gauge=0.85):
    n = max(2, int((x1 - x0) / 0.95))
    for i in range(n):
        k.box((0.42, gauge * 3.0, 0.18), (x0 + (x1 - x0) * (i + 0.5) / n, y, z + 0.09), "timber", 0.03)
    for e in (-1, 1):
        k.box((x1 - x0, 0.14, 0.2), ((x0 + x1) / 2, y + e * gauge, z + 0.27), "t_steel", 0.02)


def railway_hurdle(s):                                      # a crossing gate, down
    k, g = s.k, s.part("Glow")
    for x in (-2.25, 2.25):
        k.lathe([(0.42, 0), (0.42, 0.2), (0.22, 0.35), (0.2, 1.75)], 8, "t_black", at=(x, 0, 0))
        k.lathe([(0.3, 0), (0.3, 0.16), (0.16, 0.26)], 8, "t_brass", at=(x, 0, 1.7))
        ball(g, (x, 0, 2.05), 0.2, "r_glow", 8, 5)
    for i in range(9):
        k.box((4.3 / 9, 0.2, 0.44), (-2.15 + 4.3 * (i + 0.5) / 9, -0.05, 1.38), "t_red" if i % 2 == 0 else "r_white", 0)
    for x in (-0.7, 0.7):
        k.tube([(x, -0.05, 1.2), (x, -0.05, 0.75)], 0.05, "t_black", 4)
    k.lathe([(0.34, -0.06), (0.34, 0.06)], 12, "t_red", M=Matrix.Translation((0, -0.2, 1.38)) @ X90)


def trunk(k, at, w, d, h, key, rz=0.0):
    M = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z")
    k.box((w, d, h), (0, 0, h / 2), key, 0.08, M=M)
    for x in (-w * 0.3, w * 0.3):
        k.box((0.16, d + 0.08, h + 0.08), (x, 0, h / 2), "r_leather", 0.02, M=M)
        k.box((0.24, 0.1, 0.24), (x, -d / 2 - 0.05, h * 0.62), "t_brass", 0.02, M=M)
    for e in (-1, 1):
        for f in (-1, 1):
            k.box((0.26, 0.26, 0.26), (e * (w / 2 - 0.08), f * (d / 2 - 0.08), h - 0.1), "t_brass", 0.04, M=M)
    k.tube([M @ V(-0.25, -d / 2 - 0.06, h * 0.8), M @ V(0, -d / 2 - 0.16, h * 0.74), M @ V(0.25, -d / 2 - 0.06, h * 0.8)], 0.05, "r_leather", 5)


def railway_bale(s):                                        # luggage nobody claimed
    k = s.k
    trunk(k, (0, 0, 0), 4.1, 1.8, 1.45, "t_green")
    trunk(k, (-0.25, 0, 1.47), 3.1, 1.6, 1.15, "t_red", 0.08)
    trunk(k, (0.2, 0, 2.66), 2.1, 1.3, 0.95, "r_front2", -0.12)
    k.lathe([(0.52, 0), (0.55, 0.62), (0.6, 0.62), (0.58, 0.8), (0, 0.86)], 14, "r_pink", at=(0.15, 0, 3.62))    # a hat box
    torus(k, Matrix.Translation((0.15, 0, 4.23)), 0.6, 0.05, "r_white", 14, 5)


def railway_mud(s):                                         # the tracks are under water here
    puddle(s, "r_pond", "r_rockw", seed=5)
    track_piece(s.k, -1.75, 1.75, 0.03, 0.0, 0.7)
    rocks(s, "t_black", ((-1.9, 1.7, 0.6), (1.9, -1.6, 0.7), (1.6, 2.0, 0.5)))


def railway_boost(s):                                       # the station bell
    k = s.k
    k.lathe([(0.0, 2.2), (0.34, 2.15), (0.5, 1.85), (0.58, 1.2), (0.95, 0.55), (0.98, 0.4), (0.8, 0.42), (0.5, 0.95), (0, 1.1)], 16, "r_gold", caps=False)
    torus(k, Matrix.Translation((0, 0, 2.42)) @ X90, 0.26, 0.09, "r_gold", 12, 6)
    k.lathe([(0.8, 0), (0.83, 0.12), (0.72, 0.2)], 16, "t_red", at=(0, 0, 0.72), caps=False)
    ball(s.part("Glow"), (0, 0, 0.36), 0.3, "r_glow", 9, 6)


def railway_roller(s):                                      # a pair of engine wheels that got away
    k = s.k
    for y in (-0.95, 0.95):
        e = math.copysign(1, y)
        M = Matrix.Translation((0, y, 1.9)) @ X90
        k.lathe([(1.5, -0.2), (1.76, -0.2), (1.76, 0.2), (1.5, 0.2)], 24, "t_red", M=M, closed=True)
        k.lathe([(1.74, -0.24), (1.9, -0.1), (1.9, 0.1), (1.74, 0.24)], 24, "t_steel", M=M, closed=True)
        for i in range(8):
            a = TAU * i / 8
            d = V(math.cos(a), 0, math.sin(a))
            k.beam(V(0, y, 1.9) + d * 0.3, V(0, y, 1.9) + d * 1.55, 0.22, 0.18, (0, 1, 0), "t_red", 0.02)
        k.lathe([(0.42, -0.3), (0.42, 0.3), (0.2, 0.36)], 12, "t_brass", M=M)
        w = [(math.cos(a) * 1.5, math.sin(a) * 1.5) for a in [0.5 + i * 0.3 for i in range(8)]]    # its counterweight
        k.prism([(x, 1.9 + z) for x, z in w], y - 0.17, y + 0.17, "t_black", axis="Y")
        k.lathe([(0.2, 0), (0.2, 0.5)], 8, "t_brass", M=Matrix.Translation((0, y, 0.9)) @ Matrix.Rotation(e * -math.pi / 2, 4, "X"))
    k.tube([(0, -1, 1.9), (0, 1, 1.9)], 0.24, "t_steel", 10)


def railway_rail(s):
    k = s.k
    k.box((0.5, 0.5, 2.6), (-4.0, 0, 1.3), "t_black", 0.06)
    k.box((0.7, 0.7, 0.16), (-4.0, 0, 2.62), "t_brass", 0.03)
    lantern(s, (-4.0, 0, 2.68), 0.75)
    for z in (0.85, 2.05):
        k.box((7.5, 0.22, 0.2), (0, 0, z), "t_steel", 0.03)
    for i in range(4):
        x = -2.85 + i * 1.9
        k.beam((x - 0.85, 0, 0.95), (x + 0.85, 0, 1.95), 0.17, 0.12, (0, 1, 0), "t_red", 0.02)
        k.beam((x - 0.85, 0.05, 1.95), (x + 0.85, 0.05, 0.95), 0.17, 0.1, (0, 1, 0), "t_red", 0.02)
        k.lathe([(0.17, -0.1), (0.17, 0.1)], 8, "t_brass", M=Matrix.Translation((x, -0.04, 1.45)) @ X90)


def clock_face(s, M, r, rim="t_brass", face="c_face", glow=True):
    """A clock looking along M's +Z."""
    k = s.k
    k.lathe([(r * 0.98, -r * 0.16), (r * 1.12, -r * 0.1), (r * 1.12, r * 0.1), (r * 0.96, r * 0.14)], 24, rim, M=M)
    k.lathe([(r * 0.97, r * 0.13), (0, r * 0.15)], 24, face, M=M, caps=False)
    for i in range(12):
        k.box((r * (0.2 if i % 3 == 0 else 0.12), r * 0.07, r * 0.06), (r * 0.8, 0, r * 0.17), "t_black", 0, M=M @ Matrix.Rotation(TAU * i / 12, 4, "Z"))
    g = s.part("Glow") if glow else k
    for a, L, w in ((2.2, 0.52, 0.1), (0.9, 0.72, 0.07)):
        g.box((r * L, r * w, r * 0.06), (r * L / 2, 0, r * 0.22), "r_glow" if glow else "t_black", 0, M=M @ Matrix.Rotation(a, 4, "Z"))
    k.lathe([(r * 0.09, 0), (0, r * 0.1)], 8, rim, M=M @ Matrix.Translation((0, 0, r * 0.24)))


def railway_arch(s):                                        # the signal bridge
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        for dx in (-0.8, 0.8):
            for dy in (-0.8, 0.8):
                k.box((0.32, 0.32, 14.0), (e * 10.4 + dx, dy, 7.0), "t_green", 0.03)
        for i in range(5):
            z = 0.6 + i * 2.6
            for dy in (-0.8, 0.8):
                k.beam((e * 10.4 - 0.8, dy, z), (e * 10.4 + 0.8, dy, z + 2.4), 0.2, 0.14, (0, 1, 0), "t_green", 0)
                k.beam((e * 10.4 + 0.8, dy, z), (e * 10.4 - 0.8, dy, z + 2.4), 0.2, 0.14, (0, 1, 0), "t_green", 0)
            k.box((1.95, 1.95, 0.2), (e * 10.4, 0, z), "t_green", 0.02)
        k.box((3.0, 3.0, 1.0), (e * 10.4, 0, 0.5), "brick", 0.1)
        # A signal arm on each tower
        k.tube([(e * 10.4, 0, 14.0), (e * 10.4, 0, 18.4)], 0.2, "r_white", 8)
        k.beam((e * 10.4, -0.3, 17.4), (e * 7.6, -0.3, 17.4 + e * 0.9), 0.62, 0.14, (0, 1, 0), "t_red", 0.02)
        k.beam((e * 8.4, -0.4, 17.4 + e * 0.64), (e * 8.05, -0.4, 17.4 + e * 0.75), 0.64, 0.1, (0, 1, 0), "r_white", 0)
        ball(g, (e * 10.4, -0.45, 16.4), 0.36, "r_glow", 9, 6)
        cone(k, (e * 10.4, 0, 18.4), (0, 0, 1), 0.9, 0.3, "t_brass", 8)
        k.tube([(e * 7.6, -0.5, 12.8), (e * 7.6, -0.5, 11.9)], 0.06, "t_black", 4)
        lantern(s, (e * 7.6, -0.5, 10.9), 1.2)
    for z in (12.7, 14.2):
        for y in (-0.8, 0.8):
            k.box((22.4, 0.3, 0.3), (0, y, z), "t_green", 0.03)
    for i in range(12):
        x = -9.0 + i * 1.64
        k.beam((x - 0.8, -0.8, 12.75 if i % 2 else 14.15), (x + 0.8, -0.8, 14.15 if i % 2 else 12.75), 0.2, 0.14, (0, 1, 0), "t_green", 0)
    k.box((22.0, 1.9, 0.16), (0, 0, 14.4), "deck", 0.02)
    clock_face(s, Matrix.Translation((0, -0.9, 15.9)) @ X90, 1.45)
    k.prism([(-1.7, 14.4), (1.7, 14.4), (0.9, 15.4), (-0.9, 15.4)], -0.6, 0.6, "t_red", axis="Y", bevel=0.05)
    sign(s, 11.1, key="r_front2", frame="t_brass", y=-1.0)


def railway_decora(s):                                      # the old engine
    k, g = s.k, s.part("Glow")
    track_piece(k, -5.0, 5.0, 0, 0, 1.2)
    z0 = 0.37
    k.box((7.6, 2.0, 0.5), (0.2, 0, z0 + 1.45), "t_black", 0.06)
    k.lathe([(1.25, -3.6), (1.32, -3.4), (1.32, 1.4)], 18, "t_green", M=Matrix.Translation((0, 0, z0 + 2.95)) @ Y90)
    for x in (-3.3, -2.0, -0.6, 0.8):
        k.lathe([(1.36, -0.09), (1.36, 0.09)], 18, "t_brass", M=Matrix.Translation((x, 0, z0 + 2.95)) @ Y90)
    k.lathe([(1.1, 0), (0.95, 0.18), (0, 0.26)], 16, "t_black", M=Matrix.Translation((-3.6, 0, z0 + 2.95)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"))
    k.lathe([(0.42, 0), (0.36, 0.3), (0.34, 1.3), (0.85, 2.0), (0.9, 2.25), (0.6, 2.35), (0.55, 2.1)], 14, "t_black", at=(-2.7, 0, z0 + 4.15))    # stack
    k.lathe([(0.87, 0), (0.92, 0.08), (0.87, 0.16)], 14, "t_brass", at=(-2.7, 0, z0 + 6.1), caps=False)
    k.lathe([(0.55, 0), (0.55, 0.5), (0.3, 0.95), (0, 1.05)], 12, "t_brass", at=(-0.7, 0, z0 + 4.15))                                              # steam dome
    k.box((2.5, 2.7, 3.0), (2.65, 0, z0 + 3.1), "t_red", 0.06)                                                                                    # cab
    k.box((1.3, 2.76, 1.0), (2.65, 0, z0 + 3.75), "t_black", 0.03)
    k.box((3.3, 3.2, 0.26), (2.7, 0, z0 + 4.75), "t_green", 0.08)
    k.box((2.8, 2.6, 0.2), (2.7, 0, z0 + 4.95), "t_green", 0.08)
    for y in (-1.25, 1.25):
        for x, r in ((-2.9, 0.62), (-1.5, 0.62), (0.4, 0.98), (2.5, 0.98)):
            M = Matrix.Translation((x, y, z0 + r)) @ X90
            k.lathe([(r * 0.78, -0.14), (r, -0.14), (r, 0.14), (r * 0.78, 0.14)], 18, "t_red", M=M, closed=True)
            k.lathe([(r * 0.24, -0.2), (r * 0.24, 0.2)], 8, "t_brass", M=M)
            for i in range(6):
                a = TAU * i / 6
                k.beam((x, y, z0 + r), (x + math.cos(a) * r * 0.85, y, z0 + r + math.sin(a) * r * 0.85), 0.12, 0.12, (0, 1, 0), "t_red", 0)
        k.beam((0.4, y * 1.18, z0 + 0.7), (2.5, y * 1.18, z0 + 0.7), 0.2, 0.12, (0, 1, 0), "t_steel", 0.02)
    for i in range(7):                                      # cowcatcher
        y = -1.05 + i * 0.35
        k.tube([(-4.0, y, z0 + 1.5), (-5.0 + abs(y) * 0.45, y * 1.1, z0 + 0.2)], 0.09, "t_red", 5)
    k.box((0.3, 2.5, 0.2), (-3.95, 0, z0 + 1.5), "t_red", 0.03)
    k.box((0.6, 0.66, 0.7), (-3.55, 0, z0 + 4.45), "t_black", 0.05)
    ball(g, (-3.9, 0, z0 + 4.45), 0.3, "r_glow", 9, 6)
    for i, (x, z, r) in enumerate(((-2.5, 7.4, 0.62), (-1.7, 8.3, 0.85), (-0.5, 9.1, 1.05))):    # steam
        puff(k, (x, 0, z), r, "r_white", i, 0.85, 8, 5)


def railway_decorb(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.5, 0), (0.5, 0.2), (0.17, 0.4), (0.15, 4.4)], 8, "r_white", at=(0.9, 0.5, 0))
    k.box((0.7, 0.36, 1.7), (0.9, 0.35, 3.8), "t_black", 0.06)
    for z in (3.35, 4.2):
        ball(g, (0.9, 0.12, z), 0.24, "r_glow", 8, 5)
        k.lathe([(0.32, 0), (0.32, 0.3)], 10, "t_black", M=Matrix.Translation((0.9, 0.2, z)) @ X90, caps=False)
    trunk(k, (-0.7, 0.2, 0), 1.9, 1.1, 1.0, "t_red", 0.2)
    trunk(k, (-0.65, 0.2, 1.02), 1.3, 0.9, 0.7, "t_green", -0.1)
    rocks(s, "t_black", ((1.6, -0.6, 0.9), (0.9, -0.95, 0.7), (1.9, 0.1, 0.6)))


# ---------------------------------------------------------------------------------------------------------------------
# Zone 3: bandit canyon
# ---------------------------------------------------------------------------------------------------------------------
def dynamite(s, at, r, h, n=3, fuse=0.7):
    """A bundle of sticks, its fuse burning."""
    k, (x, y, z) = s.k, at
    spots = [(0, 0)] if n == 1 else [(math.cos(TAU * i / n) * r * 1.1, math.sin(TAU * i / n) * r * 1.1) for i in range(n)]
    for dx, dy in spots:
        k.lathe([(r * 0.9, 0), (r, 0.06), (r, h - 0.06), (r * 0.9, h)], 9, "t_red", at=(x + dx, y + dy, z))
    if n > 1:
        for q in (0.25, 0.72):
            k.lathe([(r * 2.16, -0.09), (r * 2.16, 0.09)], 12, "r_coal", at=(x, y, z + h * q), caps=False)
    vine(k, [(x, y, z + h), (x + fuse * 0.2, y, z + h + fuse * 0.6), (x + fuse * 0.6, y, z + h + fuse * 0.8)], [0.06, 0.05, 0.05], "rope", 5)
    g, c = s.part("Glow"), V(x + fuse * 0.62, y, z + h + fuse * 0.82)
    ball(g, c, 0.13 + r * 0.2, "r_glow", 7, 4)
    for i in range(5):
        a = TAU * i / 5 + 0.3
        cone(g, c, (math.cos(a), 0, math.sin(a)), 0.3 + r * 0.4, 0.06, "r_glow", 4)


TNT = ((((-0.95, 0.3), (-0.45, 0.3)), ((-0.7, 0.3), (-0.7, -0.3))), (((-0.25, -0.3), (-0.25, 0.3)), ((-0.25, 0.3), (0.25, -0.3)), ((0.25, -0.3), (0.25, 0.3))), (((0.45, 0.3), (0.95, 0.3)), ((0.7, 0.3), (0.7, -0.3))))


def tnt_crate(k, at, w, h, rz=0.0):
    crate(k, at, w, w * 0.9, h, "b_tnt", "r_plank", rz)
    q = w * 0.38
    M = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Translation((0, -w * 0.45 - 0.03, h / 2)) @ Matrix.Diagonal((q, 1, q, 1))
    for word in TNT:
        letter_bars(k, M, word, 0.13 * w * 0.5, 0.06, "r_bone")


def poster(k, M, w=1.0, h=1.35):
    """A wanted poster in M's XZ plane, facing -Y: a chicken with a price on its head."""
    k.box((w, 0.06, h), (0, 0, 0), "b_paper", 0.0, M=M)
    k.box((w * 0.78, 0.03, h * 0.09), (0, -0.04, h * 0.37), "r_leather", 0, M=M)
    k.box((w * 0.5, 0.03, h * 0.07), (0, -0.04, -h * 0.38), "r_leather", 0, M=M)
    k.lathe([(w * 0.24, 0), (w * 0.24, 0.04)], 12, "r_leather", M=M @ Matrix.Translation((0, -0.02, h * 0.02)) @ X90)
    k.box((w * 0.46, 0.05, h * 0.08), (0, -0.06, h * 0.06), "r_coal", 0, M=M)


def bandit_hurdle(s):
    k = s.k
    for x in (-2.0, 2.0):
        tnt_crate(k, (x, 0, 0), 1.15, 1.1, 0.12 * x)
        dynamite(s, (x, 0, 1.1), 0.13, 0.72, 3, 0.4)
    k.tube([(-2.6, -0.2, 1.42), (2.6, -0.2, 1.42)], 0.17, "bark", 7)
    poster(k, Matrix.Translation((0, -0.42, 0.98)) @ Matrix.Rotation(0.06, 4, "Y"), 0.95, 1.15)


def bandit_bale(s):
    k = s.k
    tnt_crate(k, (-1.08, 0, 0), 2.0, 1.6, 0.05)
    tnt_crate(k, (1.08, 0.05, 0), 2.0, 1.6, -0.06)
    tnt_crate(k, (0, 0, 1.63), 1.9, 1.5, 0.1)
    dynamite(s, (0, 0, 3.13), 0.27, 1.25, 4, 0.8)


def bandit_mud(s):                                          # a tar pit
    puddle(s, "b_tar", "r_mesa", seed=9, wob=0.1)
    k = s.k
    for x, y, r in ((-0.7, 0.9, 0.42), (0.75, -0.8, 0.5)):
        ball(k, (x, y, 0.08), r, "b_tar", 12, 6, 0.8)
    skull(k, (0.4, 1.4, 0.3), 0.55)
    rocks(s, "r_mesa2", ((-2.0, -1.3, 0.8), (2.1, 0.9, 0.7), (-1.6, 2.1, 0.6)))


def bandit_boost(s):                                        # a sack from the bank
    k, g = s.k, s.part("Glow")
    k.lathe([(0, 0), (0.62, 0.05), (0.95, 0.55), (0.88, 1.15), (0.5, 1.75), (0.3, 1.98), (0.46, 2.35), (0.38, 2.42), (0, 2.2)], 14, "b_sack")
    torus(k, Matrix.Translation((0, 0, 1.97)), 0.33, 0.09, "r_leather", 12, 6)
    M = Matrix.Translation((0, -0.95, 0.85)) @ Matrix.Rotation(-0.06, 4, "X")
    s_ = [(0.26, 0.3), (0.0, 0.4), (-0.26, 0.26), (-0.2, 0.06), (0.2, -0.08), (0.26, -0.27), (0.0, -0.4), (-0.26, -0.3)]
    for y in (0, 1):
        R = M if y == 0 else Matrix.Rotation(math.pi, 4, "Z") @ M
        g.tube([R @ V(x, 0, z) for x, z in s_], 0.08, "r_glow", 6)
        g.tube([R @ V(0, 0.0, -0.58), R @ V(0, 0.0, 0.58)], 0.06, "r_glow", 6)


def bandit_roller(s):                                       # a powder keg with a lit fuse
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0, 1.6, 1.9)) @ X90
    k.lathe([(1.45, 0), (1.72, 0.7), (1.8, 1.6), (1.72, 2.5), (1.45, 3.2)], 18, "b_tnt", M=M)
    for z, r in ((0.3, 1.62), (1.0, 1.84), (2.2, 1.84), (2.9, 1.62)):
        k.lathe([(r - 0.12, z - 0.12), (r, z - 0.12), (r, z + 0.12), (r - 0.12, z + 0.12)], 18, "r_iron", M=M, closed=True)
    skull(k, (0, -1.72, 1.95), 0.75)
    for y in (1.62, -1.62):
        torus(g, Matrix.Translation((0, y, 1.9)) @ X90, 1.18, 0.07, "r_glow", 20, 5)


def bandit_rail(s):                                         # sharpened stakes
    k = s.k
    k.tube([(-4.0, 0, 0), (-4.0, 0, 2.9)], [0.36, 0.3], "bark", 8)
    cone(k, (-4.0, 0, 2.88), (0, 0, 1), 0.6, 0.3, "r_grey", 8)
    k.lathe([(0.36, 0), (0.38, 0.14), (0.35, 0.34)], 8, "t_red", at=(-4.0, 0, 2.2), caps=False)    # a bandana round the post
    k.prism([(-4.28, 2.3), (-3.72, 2.3), (-4.0, 1.7)], -0.42, -0.34, "t_red", axis="Y")
    for i in range(5):
        x = -2.7 + i * 1.35
        h = 1.9 + 0.3 * ((i * 3) % 4) / 3
        e = 0.12 * (-1) ** i
        k.tube([(x - e, 0, 0), (x + e, 0, h)], [0.24, 0.2], "bark", 7)
        cone(k, (x + e, 0, h - 0.02), (e * 0.1, 0, 1), 0.5, 0.2, "r_grey", 7)
    for z in (0.7, 1.55):
        k.tube([(-4.0, -0.24, z), (0, -0.26, z + 0.06), (4.0, -0.24, z)], 0.1, "rope", 6)


def bandit_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        mesa(s, (e * 11.4, 0.5, 0), 2.5, 13.2, 4 + e, 8)
        mesa(s, (e * 13.6, -0.8, 0), 1.6, 6.0, 7 + e, 5)
        rocks(s, "r_mesa", ((e * 9.6, -1.4, 1.5), (e * 12.2, -2.4, 1.7)))
        tnt_crate(k, (e * 9.7, -2.7, 0), 1.5, 1.4, 0.2 * e)
        poster(k, Matrix.Translation((e * 10.9, -2.12, 4.6)) @ Matrix.Rotation(0.07 * e, 4, "Y"), 1.7, 2.2)
        k.tube([(e * 7.4, -0.5, 12.6), (e * 7.4, -0.5, 11.6)], 0.06, "r_iron", 4)
        lantern(s, (e * 7.4, -0.5, 10.6), 1.2)
    for z, r in ((13.0, 0.55), (9.4, 0.4)):
        k.tube([(-10.4, 0, z), (0, 0, z + 0.2), (10.4, 0, z)], [r, r * 0.9, r], "bark", 9)
    for x in (-6.2, 6.2):
        k.tube([(x, 0, 9.5), (x, 0, 13.1)], 0.26, "bark", 7)
    # Over the sign: the boss's hat, and the eyes under it
    k.lathe([(0, 0), (2.7, 0.35), (2.75, 0.5), (1.5, 0.35), (1.35, 0.8), (1.2, 2.0), (0.7, 2.3), (0, 2.1)], 20, "b_tar", at=(0, 0, 15.6))
    k.lathe([(1.42, 0), (1.34, 0.45)], 20, "t_red", at=(0, 0, 16.0), caps=False)
    k.lathe([(1.15, 0), (1.35, 0.8), (1.3, 1.8), (1.1, 2.2)], 16, "r_bone", at=(0, 0, 13.4))
    k.lathe([(1.4, 0), (1.45, 0.5), (1.38, 0.95)], 16, "t_red", at=(0, 0, 13.35), caps=False)
    for e in (-1, 1):
        ball(g, (e * 0.5, -1.2, 15.05), 0.25, "r_glow", 9, 5)
        k.beam((e * 0.15, -1.34, 15.25), (e * 0.95, -1.16, 15.52), 0.2, 0.16, (0, -1, 0), "b_tar", 0.02)
    sign(s, 11.25, key="b_tnt", frame="bark", y=-0.75)


def bandit_decora(s):                                       # the lookout
    k = s.k
    mesa(s, (0, 0, 0), 3.0, 6.0, 3, 5)
    rocks(s, "r_mesa", ((-3.0, -1.6, 1.8), (2.9, -1.8, 1.5), (2.6, 1.9, 1.6)))
    k.box((4.0, 3.4, 0.25), (0, 0, 6.1), "deck", 0.04)
    for x in (-1.7, 1.7):
        for y in (-1.4, 1.4):
            k.box((0.3, 0.3, 3.6), (x, y, 7.9), "timber_v", 0.04)
        k.beam((x, -1.5, 7.2), (x, 1.5, 7.2), 0.24, 0.16, (1, 0, 0), "timber", 0.03)
    k.beam((-1.8, -1.45, 7.2), (1.8, -1.45, 7.2), 0.24, 0.16, (0, 1, 0), "timber", 0.03)
    for e in (-1, 1):
        k.beam((0, e * 0.05, 10.9), (0, e * 2.4, 9.5), 4.7, 0.2, (0, e * 0.5, 1), "shingle", 0.03)
    lantern(s, (0, -1.5, 8.6), 1.2)
    poster(k, Matrix.Translation((0.3, -2.95, 3.0)), 1.4, 1.8)
    for y in (-0.35, 0.35):
        k.tube([(-3.5, y, 0), (-1.95, y, 6.5)], 0.1, "r_plank", 5)
    for i in range(7):
        t = (i + 0.7) / 7.6
        k.tube([(-3.5 + 1.55 * t, -0.35, 6.5 * t), (-3.5 + 1.55 * t, 0.35, 6.5 * t)], 0.07, "r_plank", 5)


def bandit_decorb(s):                                       # the safe, opened the loud way
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((-0.2, 0.2, 0)) @ Matrix.Rotation(0.12, 4, "Y")
    for x in (-0.95, 0.95):
        k.box((0.18, 1.6, 2.0), (x, 0, 1.05), "r_iron", 0.03, M=M)
    for z in (0.12, 2.0):
        k.box((2.05, 1.6, 0.2), (0, 0, z), "r_iron", 0.03, M=M)
    k.box((1.9, 0.18, 2.0), (0, 0.72, 1.05), "r_iron", 0.03, M=M)
    D = M @ Matrix.Translation((1.0, -0.8, 0)) @ Matrix.Rotation(0.95, 4, "Z")
    k.box((1.9, 0.24, 1.9), (0.9, -0.1, 1.05), "t_black", 0.05, M=D)
    k.lathe([(0.36, 0), (0.3, 0.16), (0, 0.2)], 12, "t_brass", M=D @ Matrix.Translation((0.9, -0.22, 1.1)) @ X90)
    for i, (x, z) in enumerate(((-0.5, 0.25), (0.0, 0.25), (0.5, 0.25), (-0.25, 0.5), (0.25, 0.5), (0.0, 0.75))):
        k.prism([(x - 0.24, z), (x + 0.24, z), (x + 0.17, z + 0.23), (x - 0.17, z + 0.23)], -0.6, 0.45, "r_gold", axis="Y", M=M)
    ball(g, M @ V(0.45, -0.3, 1.25), 0.17, "r_glow", 7, 4)
    ball(g, M @ V(-0.45, -0.3, 1.15), 0.13, "r_glow", 7, 4)
    tnt_crate(k, (-1.9, -0.5, 0), 1.0, 0.95, 0.3)
    dynamite(s, (-1.9, -0.5, 0.95), 0.13, 0.7, 3, 0.4)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 4: lost temple
# ---------------------------------------------------------------------------------------------------------------------
def slab(k, at, w, d, h, key="e_stone", bevel=0.08, rz=0.0):
    k.box((w, d, h), (at[0], at[1], at[2] + h / 2), key, bevel, rz=rz)


def sun(s, M, r, rays=12, key="r_gold"):
    """A sun disc looking along M's +Z."""
    k = s.k
    k.lathe([(r * 0.62, -r * 0.08), (r * 0.68, 0), (r * 0.6, r * 0.12), (r * 0.42, r * 0.12), (r * 0.38, r * 0.06), (0, r * 0.06)], 20, key, M=M)
    for i in range(rays):
        a = TAU * i / rays
        q = r if i % 2 == 0 else r * 0.86
        k.prism([(r * 0.62, -r * 0.13), (q, 0), (r * 0.62, r * 0.13)], -r * 0.05, r * 0.07, key, axis="X", M=M @ Matrix.Rotation(a, 4, "Z") @ Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    s.part("Glow").lathe([(r * 0.34, 0), (r * 0.26, r * 0.16), (0, r * 0.22)], 14, "r_glow", M=M)


def hang(k, x, y, z, L, seed=0, key="e_moss"):
    """A creeper hanging down, with a few leaves."""
    pts = [(x + 0.1 * math.sin(i * 1.3 + seed), y, z - L * i / 4) for i in range(5)]
    vine(k, pts, [0.1, 0.09, 0.08, 0.06, 0.03], key, 5, 2)
    for i in range(1, 5):
        e = (-1) ** i
        p = V(*pts[i])
        k.loft([[p + V(0, -0.05, 0.05), p + V(0, -0.05, -0.05)], [p + V(e * 0.28, -0.12, 0.14), p + V(e * 0.22, -0.12, -0.16)], [p + V(e * 0.56, -0.08, -0.14), p + V(e * 0.54, -0.08, -0.18)]], key, caps=False, closed=False)


def temple_hurdle(s):
    k, g = s.k, s.part("Glow")
    for x in (-2.15, 2.15):
        slab(k, (x, 0, 0), 1.1, 1.1, 0.4, "e_dark")
        slab(k, (x, 0, 0.4), 0.8, 0.8, 1.0)
        slab(k, (x, 0, 1.4), 1.0, 1.0, 0.4, "e_dark")
        k.lathe([(0.42, 0), (0.3, 0.3), (0, 0.4)], 4, "r_gold", at=(x, 0, 1.78), rot=math.pi / 4)
    slab(k, (0, 0, 1.15), 3.6, 0.55, 0.52)
    for i in range(3):
        g.box((0.26, 0.08, 0.26), (0, 0, 0), "r_glow", 0, M=Matrix.Translation((-1.1 + i * 1.1, -0.28, 1.41)) @ Matrix.Rotation(math.pi / 4, 4, "Y"))
    hang(k, 1.2, -0.32, 1.3, 0.8, 1)
    hang(k, -0.55, -0.32, 1.25, 0.6, 2)


def temple_bale(s):                                         # a face that has been waiting
    k, g = s.k, s.part("Glow")
    slab(k, (0, 0, 0), 4.0, 2.2, 0.5, "e_dark", 0.1)
    k.loft([[V(sx * w, sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((1.45, 0.8, 0.5), (1.65, 0.95, 1.4), (1.55, 0.95, 3.0), (1.3, 0.85, 3.5))], "e_stone", bevel=0.12)
    slab(k, (0, -0.1, 3.1), 3.5, 2.0, 0.42, "r_gold", 0.07)
    for i, h in enumerate((0.55, 0.85, 1.05, 0.85, 0.55)):
        k.prism([(-1.35 + i * 0.68 - 0.28, 3.5), (-1.35 + i * 0.68 + 0.28, 3.5), (-1.35 + i * 0.68, 3.5 + h)], -0.5, -0.2, "e_jade" if i % 2 else "r_gold", axis="Y", bevel=0.03)
    k.prism([(-0.3, 1.45), (0.3, 1.45), (0.2, 2.5), (-0.2, 2.5)], -1.35, -0.9, "e_stone", axis="Y", bevel=0.07)    # nose
    slab(k, (0, -1.0, 2.62), 2.6, 0.4, 0.3, "e_dark", 0.06)
    for e in (-1, 1):
        g.box((0.6, 0.12, 0.34), (e * 0.78, -0.98, 2.3), "r_glow", 0.0)
        k.lathe([(0.36, -0.1), (0.36, 0.1)], 12, "r_gold", M=Matrix.Translation((e * 1.78, -0.2, 1.75)) @ Y90)
    slab(k, (0, -0.95, 0.85), 1.7, 0.3, 0.42, "e_dark", 0.05)
    for i in range(4):
        slab(k, (-0.57 + i * 0.38, -1.06, 0.93), 0.3, 0.2, 0.28, "r_bone", 0.03)
    for x in (-1.5, 1.3):
        ball(k, (x, -0.7, 0.55), 0.42, "e_moss", 8, 4, 0.7)


def temple_mud(s):
    k = s.k
    for q, z, key in ((1.0, 0.0, "e_dark"), (0.88, 0.1, "e_stone")):    # a stepped basin
        o, i = [(sx * 2.35 * q, sy * 2.95 * q) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 0.32
        for (x0, y0), (x1, y1) in zip(o, o[1:] + o[:1]):
            c, d = V((x0 + x1) / 2, (y0 + y1) / 2, 0), V(x1 - x0, y1 - y0, 0)
            n = V(-d.y, d.x, 0).normalized()
            k.box((d.length - (i * 4 if d.x == 0 else 0), i * 2, 0.14), c + n * i + V(0, 0, z + 0.07), key, 0.03, rz=math.atan2(d.y, d.x))
    k.box((3.6, 4.7, 0.08), (0, 0, 0.06), "e_pool", 0)
    for x, y, r in ((-0.7, 0.9, 0.5), (0.75, -0.8, 0.58)):
        k.lathe([(0, 0.0), (r, 0.03), (r * 1.05, 0.1), (0, 0.06)], 12, "e_moss", at=(x, y, 0.1))
        for i in range(6):
            cone(k, (x, y, 0.16), (math.cos(i * 1.05) * 0.7, math.sin(i * 1.05) * 0.7, 1), 0.42, 0.11, "r_flower", 5)
    for x in (-1.98, 1.98):
        for y in (-2.55, 2.55):
            slab(k, (x, y, 0.2), 0.42, 0.42, 0.24, "r_gold", 0.04)


def temple_boost(s):
    for a in (0, math.pi):
        sun(s, Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.06, 1.4)) @ X90, 1.35)


def temple_roller(s):                                       # everybody knows this one
    k, g = s.k, s.part("Glow")
    ball(k, (0, 0, 1.9), 1.78, "e_stone", 18, 11)
    R = Matrix.Translation((0, 0, 1.9)) @ X90
    k.lathe([(1.7, -0.32), (1.88, -0.26), (1.88, 0.26), (1.7, 0.32)], 22, "e_dark", M=R, closed=True)
    for i in range(8):
        k.box((0.12, 0.42, 0.42), (1.87, 0, 0), "r_gold", 0.02, M=R @ Matrix.Rotation(TAU * i / 8, 4, "Z") @ Matrix.Rotation(math.pi / 4, 4, "X"))
    for e in (-1, 1):
        M = Matrix.Translation((0, e * 1.42, 1.9)) @ Matrix.Rotation(-e * math.pi / 2, 4, "X")
        k.lathe([(1.0, 0.0), (0.95, 0.24), (0.7, 0.3), (0.62, 0.22)], 18, "r_gold", M=M, caps=False)
        g.lathe([(0.6, 0.2), (0.4, 0.36), (0, 0.42)], 14, "r_glow", M=M)


def temple_rail(s):
    k, g = s.k, s.part("Glow")
    slab(k, (-4.0, 0, 0), 0.95, 0.95, 0.4, "e_dark")
    slab(k, (-4.0, 0, 0.4), 0.7, 0.7, 1.9)
    slab(k, (-4.0, 0, 2.3), 0.95, 0.95, 0.32, "e_dark")
    slab(k, (-4.0, 0, 2.62), 0.6, 0.6, 0.26, "r_gold", 0.05)
    g.box((0.24, 0.06, 0.24), (0, 0, 0), "r_glow", 0, M=Matrix.Translation((-4.0, -0.37, 1.5)) @ Matrix.Rotation(math.pi / 4, 4, "Y"))
    slab(k, (0.02, 0, 0), 7.1, 0.6, 0.55, "e_dark")
    slab(k, (0.02, 0, 1.65), 7.1, 0.62, 0.34, "e_dark")
    for i in range(4):                                      # stepped blocks between, light showing through
        x = -2.65 + i * 1.77
        slab(k, (x, 0, 0.55), 1.1, 0.46, 0.4)
        slab(k, (x, 0, 0.93), 0.6, 0.46, 0.75)
    hang(k, 1.6, -0.36, 1.85, 1.1, 3)
    hang(k, -2.0, -0.36, 1.85, 0.8, 5)


def temple_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        for w, d, z, h, key in ((4.4, 3.6, 0, 1.3, "e_dark"), (3.6, 3.0, 1.3, 1.2, "e_stone"), (2.8, 2.4, 2.5, 6.6, "e_stone"), (3.4, 2.8, 9.1, 0.8, "e_dark"), (2.8, 2.4, 9.9, 2.6, "e_stone")):
            slab(k, (e * 10.6, 0, z), w, d, h, key, 0.14)
        for z in (3.6, 5.6, 7.6):                           # carved bands
            slab(k, (e * 10.6, -1.16, z), 2.0, 0.3, 0.5, "e_dark", 0.05)
            g.box((0.42, 0.1, 0.42), (0, 0, 0), "r_glow", 0, M=Matrix.Translation((e * 10.6, -1.3, z + 1.0)) @ Matrix.Rotation(math.pi / 4, 4, "Y"))
        # A fire bowl on each foot
        k.lathe([(0.4, 0), (0.95, 0.6), (0.8, 0.6), (0, 0.35)], 12, "r_gold", at=(e * 9.1, -1.5, 1.3))
        flame(g, (e * 9.1, -1.5, 1.6), 1.7, 0.5, "r_glow", e)
        hang(k, e * 9.3, -1.45, 10.4, 3.4, e)
        hang(k, e * 7.4, -1.15, 12.8, 2.6, e + 4)
        ball(k, (e * 11.6, -1.2, 9.9), 0.8, "e_moss", 9, 5, 0.6)
    slab(k, (0, 0, 12.4), 25.0, 2.6, 1.3, "e_dark", 0.16)
    for i, w in enumerate((13.0, 9.4, 5.8)):
        slab(k, (0, 0, 13.7 + i * 1.0), w, 2.2 - 0.2 * i, 1.0, "e_stone" if i % 2 == 0 else "e_dark", 0.12)
    sun(s, Matrix.Translation((0, -1.4, 15.6)) @ X90, 2.7)
    sign(s, 10.9, key="e_jade", frame="r_gold", y=-1.0)


def temple_decora(s):
    k, g = s.k, s.part("Glow")
    for i in range(5):
        w = 7.4 - i * 1.25
        slab(k, (0, 0.3, i * 1.35), w, w * 0.86, 1.36, "e_stone" if i % 2 == 0 else "e_dark", 0.13)
    k.loft([[V(-1.0, y, z), V(1.0, y, z), V(1.0, y + 0.9, z), V(-1.0, y + 0.9, z)] for y, z in ((-3.75, 0), (-0.95, 6.75))], "e_dark")
    for i in range(12):
        t = (i + 0.5) / 12
        slab(k, (0, -3.72 + 2.8 * t, 6.75 * t - 0.2), 1.6, 0.5, 0.4, "e_stone", 0.03)
    slab(k, (0, 0.3, 6.75), 2.7, 2.3, 1.7, "e_stone", 0.1)
    slab(k, (0, 0.3, 8.45), 3.2, 2.8, 0.45, "r_gold", 0.08)
    slab(k, (0, 0.3, 8.9), 2.0, 1.7, 0.7, "e_dark", 0.1)
    g.box((0.95, 0.12, 1.25), (0, -0.87, 7.4), "r_glow", 0)
    for x, z in ((-2.6, 2.9), (2.9, 1.5), (-3.2, 1.5), (1.9, 4.2)):
        ball(k, (x, -1.9 + z * 0.3, z), 0.75, "e_moss", 9, 5, 0.6)
    hang(k, 2.2, -2.45, 2.8, 1.6, 2)
    hang(k, -1.8, -1.95, 4.1, 1.7, 6)


def temple_decorb(s):
    k, g = s.k, s.part("Glow")
    slab(k, (0.6, 0.4, 0), 1.7, 1.7, 0.4, "e_dark")
    k.lathe([(0.62, 0), (0.55, 0.2), (0.52, 2.4), (0.56, 2.55)], 12, "e_stone", at=(0.6, 0.4, 0.4))
    k.lathe([(0.6, 0), (0.6, 0.3)], 12, "r_gold", at=(0.6, 0.4, 1.4))
    k.lathe([(0.5, 0), (0.42, 0.5), (0, 0.65)], 7, "e_stone", M=Matrix.Translation((0.6, 0.4, 2.9)) @ Matrix.Rotation(0.3, 4, "X"))
    k.lathe([(0.55, 0), (0.55, 1.5)], 12, "e_stone", M=Matrix.Translation((-1.9, 0.6, 0.55)) @ Matrix.Rotation(0.3, 4, "Z") @ Y90)
    k.lathe([(0.5, 0), (0.3, 0.3), (0.28, 0.8), (0.8, 1.3), (0.68, 1.3), (0, 1.1)], 10, "r_gold", at=(-0.6, -0.8, 0))
    flame(g, (-0.6, -0.8, 1.1), 1.5, 0.45, "r_glow", 1)
    ball(k, (1.3, -0.4, 0.1), 0.6, "e_moss", 8, 4, 0.7)
    hang(k, 0.55, -0.2, 2.9, 1.5, 1)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 5: haunted hollow
# ---------------------------------------------------------------------------------------------------------------------
def pumpkin(s, at, r, face=True, M=None, key="h_pump", stem=True):
    """Ribbed, its face looking at -Y."""
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation(at) @ (M or Matrix.Identity(4))
    n, rows = 24, 8
    rings_ = []
    for i in range(rows + 1):
        t = math.pi * i / rows
        rr, z = max(0.12, math.sin(t) ** 0.8) * r, -math.cos(t) * r * 0.8
        rings_.append([M @ V(math.cos(TAU * j / n) * rr * (1.0 if j % 3 else 0.88), math.sin(TAU * j / n) * rr * (1.0 if j % 3 else 0.88), z - (0.0 if j % 3 else 0.02)) for j in range(n)])
    k.loft(rings_, key)
    if stem:
        vine(k, [M @ V(0, 0, 0.72 * r), M @ V(0.06 * r, 0, 1.0 * r), M @ V(0.26 * r, 0, 1.18 * r)], [0.16 * r, 0.1 * r, 0.09 * r], "r_twist", 7, 2)
    if face:
        def cut(pts):
            """A lit shape laid on the front of the pumpkin."""
            out = []
            for d in (0.03, -0.12):
                row = []
                for x, z in pts:
                    q = max(0.0, 1 - (z / 0.8) ** 2) ** 0.4
                    row.append(M @ V(x * r, -math.sqrt(max(0.02, q * q - x * x)) * r * (1 + d), z * r))
                out.append(row)
            g.loft(out, "r_glow")
        for e in (-1, 1):
            cut([(e * 0.18, 0.1), (e * 0.52, 0.16), (e * 0.42, 0.42)])
        cut([(-0.08, -0.06), (0.08, -0.06), (0, 0.1)])
        for x0, x1, z0, z1, z2, z3 in ((-0.56, -0.3, -0.12, -0.26, -0.44, -0.24), (-0.3, -0.06, -0.26, -0.2, -0.5, -0.44), (-0.06, 0.2, -0.2, -0.28, -0.46, -0.5), (0.2, 0.56, -0.28, -0.12, -0.24, -0.46)):
            cut([(x0, z0), (x1, z1), (x1, z2), (x0, z3)])


def bone(k, a, b, r, key="r_bone"):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    n = d.cross(V(0, 1, 0)).normalized()
    k.tube([a, a.lerp(b, 0.12), a.lerp(b, 0.5), a.lerp(b, 0.88), b], [r * 1.25, r, r * 0.85, r, r * 1.25], key, 8)
    for p, e in ((a, -1), (b, 1)):
        for f in (-1, 1):
            ball(k, p + d * e * r * 0.5 + n * f * r * 0.95, r * 1.25, key, 9, 6)


def tomb(k, at, w, h, rz=0.0, lean=0.0, key="h_stone"):
    M = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(lean, 4, "Y")
    k.prism([(-w, 0), (w, 0)] + [(math.cos(t) * w, h - w + math.sin(t) * w) for t in [math.pi * j / 8 for j in range(9)]], -0.2, 0.2, key, axis="Y", bevel=0.05, M=M)
    k.box((w * 1.3, 0.08, 0.1), (0, -0.2, h * 0.62), "h_wood", 0, M=M)
    k.box((w * 0.9, 0.08, 0.1), (0, -0.2, h * 0.46), "h_wood", 0, M=M)
    k.box((w * 2.5, 0.75, 0.22), (0, 0, 0.11), key, 0.05, M=Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z"))


def ghost(s, at, h, turn=0.0):
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z")
    n = 18
    rows = [(0.44, 0.0), (0.36, 0.2), (0.32, 0.45), (0.33, 0.66), (0.28, 0.84), (0.16, 0.96), (0.02, 1.0)]
    k.loft([[M @ V(math.cos(TAU * j / n) * r * h * (1 + (0.16 * math.cos(6 * TAU * j / n) if i < 2 else 0)), math.sin(TAU * j / n) * r * h * (1 + (0.16 * math.cos(6 * TAU * j / n) if i < 2 else 0)), z * h + (0.07 * h * math.cos(3 * TAU * j / n) if i == 0 else 0)) for j in range(n)] for i, (r, z) in enumerate(rows)], "h_ghost")
    for e in (-1, 1):
        ball(k, M @ V(e * 0.12 * h, -0.29 * h, 0.74 * h), 0.065 * h, "r_coal", 8, 5, 1.4)
        vine(k, [M @ V(e * 0.28 * h, -0.05 * h, 0.55 * h), M @ V(e * 0.45 * h, -0.14 * h, 0.6 * h), M @ V(e * 0.54 * h, -0.2 * h, 0.72 * h)], [0.1 * h, 0.08 * h, 0.04 * h], "h_ghost", 7, 3)
    ball(k, M @ V(0, -0.31 * h, 0.58 * h), 0.06 * h, "r_coal", 8, 5, 1.2)


def bat(k, at, w, a=0.0):
    M = Matrix.Translation(at) @ Matrix.Rotation(a, 4, "Y")
    k.prism([(0, -0.3), (0.12, -0.1), (0.3, -0.25), (0.5, -0.05), (0.72, -0.2), (1.0, 0.25), (0.6, 0.3), (0.22, 0.08), (0.1, 0.34), (0.05, 0.2),
             (-0.05, 0.2), (-0.1, 0.34), (-0.22, 0.08), (-0.6, 0.3), (-1.0, 0.25), (-0.72, -0.2), (-0.5, -0.05), (-0.3, -0.25), (-0.12, -0.1)], -0.06, 0.06, "h_roof", axis="Y", M=M @ Matrix.Diagonal((w, 1, w, 1)))


def deadtree(k, at, h, r, e, key="h_wood"):
    x, y, z = at
    vine(k, [(x, y, z), (x + e * 0.5 * r, y, z + h * 0.3), (x - e * 0.4 * r, y, z + h * 0.62), (x + e * 0.8 * r, y, z + h)], [r, r * 0.62, r * 0.48, r * 0.12], key, 9, 5)
    for i in range(5):
        a = i * 1.26
        vine(k, [(x, y, z + 0.9 * r), (x + math.cos(a) * r * 1.5, y + math.sin(a) * r * 1.3, z + 0.25 * r), (x + math.cos(a) * r * 2.2, y + math.sin(a) * r * 1.9, z)], [r * 0.5, r * 0.32, r * 0.08], key, 6, 3)
    for t, d, L in ((0.45, -1, 0.42), (0.6, 1, 0.5), (0.74, -1, 0.34), (0.84, 1, 0.24)):
        p = V(x + e * 0.1 * r, y, z + h * t)
        q = p + V(d * L * h * 0.55, -0.1, L * h * 0.25)
        tip = p + V(d * L * h * 0.8, -0.1, L * h * 0.62)
        vine(k, [p, q, tip], [r * 0.32, r * 0.2, r * 0.04], key, 6, 4)
        vine(k, [q, q + V(d * L * h * 0.32, 0, -L * h * 0.03), q + V(d * L * h * 0.45, 0, -L * h * 0.16)], [r * 0.15, r * 0.1, r * 0.03], key, 5, 3)


def haunted_hurdle(s):
    k = s.k
    for x in (-2.15, 2.15):
        tomb(k, (x, 0, 0), 0.55, 1.95, 0.0, 0.05 * x)
    bone(k, (-1.75, -0.32, 1.42), (1.75, -0.32, 1.42), 0.2)
    bone(k, (-1.4, -0.3, 0.75), (1.4, -0.3, 0.85), 0.13)


def haunted_bale(s):
    k = s.k
    pumpkin(s, (0, 0, 1.45), 1.85, stem=False)
    pumpkin(s, (0.08, -0.05, 3.35), 1.05, key="h_pump2", stem=False)
    k.lathe([(1.25, 0), (1.28, 0.08), (0.62, 0.2), (0.45, 0.85), (0.25, 1.5)], 14, "h_roof", M=Matrix.Translation((0.08, -0.05, 4.05)) @ Matrix.Rotation(0.1, 4, "Y"))    # witch's hat
    cone(k, (0.22, -0.05, 5.5), (0.7, 0, 0.6), 0.85, 0.27, "h_roof", 9)
    k.lathe([(0.6, 0), (0.55, 0.25)], 14, "r_violet", M=Matrix.Translation((0.08, -0.05, 4.05)) @ Matrix.Rotation(0.1, 4, "Y") @ Matrix.Translation((0, 0, 0.2)), caps=False)
    for x in (-1.85, 1.9):
        pumpkin(s, (x, -0.75, 0.45), 0.58, False, key="h_pump2")


def haunted_mud(s):                                         # somebody's brew went over
    puddle(s, "h_brew", "h_stone", seed=7, wob=0.1)
    k = s.k
    for x, y, r in ((-0.6, 0.9, 0.34), (0.7, -0.6, 0.42), (0.4, 1.5, 0.24)):
        ball(k, (x, y, 0.14), r, "h_brew", 10, 6, 0.9)
    bone(k, (-1.5, -1.9, 0.3), (-0.4, -1.4, 0.3), 0.1)
    k.lathe([(0.0, 0), (0.7, 0.15), (0.85, 0.6), (0.62, 1.0), (0.74, 1.12), (0.6, 1.12), (0.5, 0.95), (0, 0.4)], 14, "r_coal", M=Matrix.Translation((1.75, 1.9, 0.6)) @ Matrix.Rotation(1.15, 4, "Y") @ Matrix.Rotation(math.pi, 4, "Z"))


def haunted_boost(s):                                       # candy corn
    k = s.k
    for z0, z1, r0, r1, key in ((0.1, 0.85, 0.82, 0.68, "r_star"), (0.85, 1.75, 0.68, 0.42, "h_pump"), (1.75, 2.5, 0.42, 0.12, "r_white")):
        k.lathe([(r0 * (0.86 if z0 < 0.2 else 1), z0), (r0, z0 + 0.12), (r1, z1)], 16, key, M=Matrix.Diagonal((1.1, 0.62, 1, 1)))
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.3)) @ Matrix.Rotation(0.35, 4, "Y"), 1.2, 0.07, "r_glow", 22, 5)


def haunted_roller(s):
    pumpkin(s, (0, 0, 1.9), 1.86, True, Matrix.Diagonal((1, 0.92, 1.22, 1)))


def haunted_rail(s):                                        # graveyard railings
    k = s.k
    k.box((0.75, 0.75, 2.5), (-4.0, 0, 1.25), "h_stone", 0.07)
    k.box((1.0, 1.0, 0.24), (-4.0, 0, 2.55), "h_stone", 0.06)
    pumpkin(s, (-4.0, 0, 3.0), 0.42)
    for z in (0.5, 1.9):
        k.box((7.2, 0.14, 0.14), (0, 0, z), "r_iron", 0.02)
    for i in range(9):
        x = -3.2 + i * 0.8
        h = 2.3 + 0.25 * abs(math.sin(i * math.pi / 2))
        k.tube([(x, 0, 0.1), (x, 0, h)], 0.07, "r_iron", 5)
        k.lathe([(0.0, 0), (0.15, 0.14), (0, 0.45)], 4, "r_iron", at=(x, 0, h - 0.02))


def haunted_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        deadtree(k, (e * 11.4, 0.6, 0), 15.0, 1.0, -e)
        k.box((1.7, 1.7, 11.4), (e * 9.7, 0, 5.7), "h_stone", 0.14)
        k.box((2.3, 2.3, 1.0), (e * 9.7, 0, 0.5), "h_stone", 0.12)
        k.box((2.2, 2.2, 0.6), (e * 9.7, 0, 11.5), "h_stone", 0.1)
        pumpkin(s, (e * 9.7, 0, 12.7), 1.2)
        pumpkin(s, (e * 8.6, -1.9, 0.7), 0.9)
        tomb(k, (e * 12.8, -2.2, 0), 0.7, 2.3, -0.2 * e, 0.12 * e)
        k.tube([(e * 7.4, -0.3, 12.8), (e * 7.4, -0.3, 11.4)], 0.05, "r_iron", 4)
        lantern(s, (e * 7.4, -0.3, 10.4), 1.2)
        bat(k, (e * 5.6, -0.4, 16.0), 1.5, 0.2 * e)
    bat(k, (2.7, -0.5, 18.6), 1.1, -0.25)
    for dz, r in ((0, 0.18), (0.8, 0.14)):                  # iron scrollwork
        k.tube([(x, 0, 12.6 + dz + 1.2 * math.cos(x / 9.7 * math.pi / 2)) for x in [-9.0 + i * 1.5 for i in range(13)]], r, "r_iron", 6)
    for i in range(11):
        x = -7.5 + i * 1.5
        z = 13.4 + 1.2 * math.cos(x / 9.7 * math.pi / 2)
        k.lathe([(0, 0), (0.16, 0.2), (0, 0.8)], 4, "r_iron", at=(x, 0, z))
    pts = []                                                # the moon
    for i in range(13):
        a = math.radians(-70 + 140 * i / 12)
        pts.append((-math.cos(a) * 2.0, math.sin(a) * 2.0))
    for i in range(13):
        a = math.radians(70 - 140 * i / 12)
        pts.append((-math.cos(a) * 1.25 + 0.05, math.sin(a) * 1.88))
    g.prism([(x + 0.9, z + 17.0) for x, z in pts], -0.25, 0.25, "r_glow", axis="Y")
    sign(s, 11.0, key="h_wall", frame="r_iron", y=-0.6)


def haunted_decora(s):                                      # nobody lives here
    k, g = s.k, s.part("Glow")

    def part(x, y, w, d, h, z=0.0, lean=0.0, roof=3.0):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(lean, 4, "Y")
        k.loft([[M @ V(sx * w / 2 * q, sy * d / 2 * q, zz) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, zz in ((0.92, 0), (1.0, h * 0.5), (1.04, h))], "h_wall", bevel=0.05)
        k.loft([[M @ V(sx * w / 2 * q + ox, sy * d / 2 * q, h + zz) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, zz, ox in ((1.36, 0, 0), (0.86, roof * 0.35, 0.02), (0.42, roof * 0.7, 0.12), (0.03, roof, 0.4))], "h_roof", bevel=0.04)
        return M
    M = part(-0.6, 0.3, 4.6, 3.6, 4.4, 0, 0.03, 2.6)
    T_ = part(1.9, -0.3, 2.3, 2.3, 7.2, 0, -0.05, 3.4)
    for R, x, z, y, w in ((M, -1.2, 2.9, -1.88, 0.42), (T_, 0, 5.6, -1.24, 0.42), (T_, 0, 3.0, -1.2, 0.36)):
        g.prism([(x - w, z - 0.55), (x + w, z - 0.55), (x + w, z + 0.35), (x, z + 0.85), (x - w, z + 0.35)], y - 0.08, y + 0.1, "r_glow", axis="Y", M=R)
        k.box((w * 2.4, 0.12, 0.14), (x, y - 0.1, z + 0.05), "h_wood", 0, M=R)
        k.box((0.12, 0.12, 1.3), (x, y - 0.1, z + 0.1), "h_wood", 0, M=R)
        k.box((w * 2.9, 0.4, 0.16), (x, y - 0.1, z - 0.63), "h_wood", 0.02, M=R)
    k.prism([(-0.4, 0), (0.7, 0), (0.7, 1.6), (0.15, 2.2), (-0.4, 1.6)], -1.95, -1.65, "h_wood", axis="Y", bevel=0.04, M=M)
    k.box((2.4, 1.1, 0.24), (0.1, -2.2, 0.12), "h_wood", 0.04, M=M)
    k.box((0.6, 0.6, 2.4), (-1.6, 0.6, 5.9), "h_stone", 0.05, M=M)
    pumpkin(s, (-2.4, -2.2, 0.5), 0.62)
    deadtree(k, (-3.7, -0.4, 0), 6.0, 0.45, -1)
    bat(k, (-1.2, -0.6, 9.2), 0.9, 0.2)
    ghost(s, (3.6, -1.6, 0.35), 2.2, 0.35)


def haunted_decorb(s):
    k = s.k
    tomb(k, (-0.8, 0.4, 0), 0.75, 2.5, 0.12, -0.08)
    ghost(s, (0.9, 0.35, 0.3), 2.5, 0.1)
    pumpkin(s, (-0.2, -0.95, 0.5), 0.62)
    for x, h in ((-1.7, 0.7), (-1.4, 1.0), (-1.95, 0.5)):    # candles
        k.lathe([(0.15, 0), (0.14, h)], 8, "r_bone", at=(x, -0.6 - x * 0.1, 0))
        s.part("Glow").lathe([(0.03, 0), (0.09, 0.12), (0, 0.36)], 6, "r_glow", at=(x, -0.6 - x * 0.1, h))


# ---------------------------------------------------------------------------------------------------------------------
# Zone 6: pirate cove
# ---------------------------------------------------------------------------------------------------------------------
def roger(k, M, q):
    """A rooster's skull and two bones, on M's XZ plane facing -Y."""
    ball(k, (0, 0, 0), 0.42, "r_white", 12, 7, 1.0, M @ Matrix.Diagonal((q, q * 0.3, q, 1)))
    k.prism([(-0.14, -0.3), (0.14, -0.3), (0, -0.72)], -0.12, 0.05, "h_pump", axis="Y", M=M @ Matrix.Diagonal((q, q, q, 1)))
    for i, x in enumerate((-0.2, 0, 0.2)):                  # and its comb
        ball(k, (x, 0, 0.46), 0.15, "r_red", 8, 5, 1.2, M @ Matrix.Diagonal((q, q * 0.3, q, 1)))
    for e in (-1, 1):
        ball(k, (e * 0.17, -0.12, 0.04), 0.1, "r_coal", 8, 5, 1.2, M @ Matrix.Diagonal((q, q, q, 1)))
        a, b = M @ V(-0.8 * q, 0.0, e * -0.5 * q - 0.12 * q), M @ V(0.8 * q, 0.0, e * 0.5 * q - 0.12 * q)
        bone(k, a, b, 0.07 * q, "r_white")


def flag(k, at, w, h, key="r_coal", wave=0.16):
    """Cloth in the XZ plane, from its top left corner."""
    x, y, z = at
    n = 8
    row = lambda zz, d: [V(x + w * i / n, y + wave * math.sin(i * 0.9) + d, zz) for i in range(n + 1)]
    k.loft([row(z, 0.04) + list(reversed(row(z, -0.04))), row(z - h, 0.04) + list(reversed(row(z - h, -0.04)))], key)


def anchor(k, M, q):
    k.tube([M @ V(0, 0, -0.9 * q), M @ V(0, 0, 0.8 * q)], 0.1 * q, "r_iron", 7)
    k.tube([M @ V(-0.45 * q, 0, 0.55 * q), M @ V(0.45 * q, 0, 0.55 * q)], 0.08 * q, "r_iron", 6)
    torus(k, M @ Matrix.Translation((0, 0, 1.0 * q)) @ X90, 0.2 * q, 0.07 * q, "r_iron", 10, 5)
    k.tube([M @ V(math.cos(a) * 0.72 * q, 0, math.sin(a) * 0.72 * q - 0.2 * q) for a in [math.radians(200 + i * 14) for i in range(11)]], [0.03 * q] + [0.1 * q] * 9 + [0.03 * q], "r_iron", 6)
    for e in (-1, 1):
        cone(k, M @ V(e * 0.66 * q, 0, -0.52 * q), M.to_3x3() @ V(e * 0.35, 0, 1), 0.42 * q, 0.17 * q, "r_iron", 4)


def pirate_hurdle(s):
    k = s.k
    for x in (-2.1, 2.1):
        barrel(k, Matrix.Translation((x, 0, 0)), 0.62, 1.55)
        for e in (-1, 1):
            k.tube([(x - 0.35 * e, 0, 1.5), (x + 0.35 * e, 0, 2.05)], 0.09, "timber", 6)
    k.tube([(-2.7, 0, 1.78), (1.7, 0, 1.78)], 0.13, "r_plank", 7)    # an oar
    k.box((1.3, 0.12, 0.62), (2.25, 0, 1.78), "r_red", 0.05)
    anchor(k, Matrix.Translation((0, -0.12, 0.98)), 0.72)


def chest(s, M, w, d, h, lid=0.9):
    k, g = s.k, s.part("Glow")
    k.box((w, d, h), (0, 0, h / 2), "p_hull", 0.05, M=M)
    L = M @ Matrix.Translation((0, d / 2, h)) @ Matrix.Rotation(lid, 4, "X")
    prof = [(-d, 0), (-d, 0.12)] + [(-d / 2 - math.cos(math.pi * i / 6) * d / 2, 0.12 + math.sin(math.pi * i / 6) * d * 0.42) for i in range(1, 6)] + [(0, 0.12), (0, 0)]
    k.prism(prof, -w / 2, w / 2, "p_hull", bevel=0.03, M=L)
    for x in (-w * 0.42, 0, w * 0.42):
        k.box((w * 0.09, d + 0.1, h + 0.04), (x, 0, h / 2), "r_gold", 0.02, M=M)
        k.prism([(a * 1.03 + d * 0.015, b * 1.06) for a, b in prof], x - w * 0.045, x + w * 0.045, "r_gold", M=L)
    k.box((w * 0.18, 0.12, h * 0.36), (0, -d / 2 - 0.06, h * 0.78), "r_gold", 0.03, M=M)
    puff(k, M @ V(0, 0, h - 0.05), w * 0.4, "r_gold", 4, 0.5, 11, 6)
    for x, y, key in ((-0.24, -0.16, "r_red"), (0.22, -0.2, "r_gem"), (0.0, -0.1, "r_slime")):
        spike(k, M @ V(x * w, y * d, h + 0.12), (x, -0.3, 1), w * 0.2, w * 0.07, key, 6)
    ball(g, M @ V(-0.05 * w, -0.3 * d, h + 0.16), w * 0.05, "r_glow", 7, 4)
    ball(g, M @ V(0.32 * w, 0.0, h + 0.2), w * 0.045, "r_glow", 7, 4)


def pirate_bale(s):
    k = s.k
    s.rock((4.4, 2.8, 0.5), (0, 0.1, 0), "r_sand")
    chest(s, Matrix.Translation((0, 0, 0.25)), 3.0, 1.8, 1.7)
    k.tube([(-1.75, 0.8, 0), (-1.8, 0.8, 5.4)], 0.11, "bark", 7)
    flag(k, (-1.75, 0.8, 5.3), 2.3, 1.6, wave=0.04)
    roger(k, Matrix.Translation((-0.6, 0.68, 4.55)), 0.85)
    barrel(k, Matrix.Translation((1.75, -0.5, 0.1)), 0.42, 1.0)


def pirate_mud(s):                                          # mind the fin
    puddle(s, "p_sea", "r_sand", seed=4, wob=0.1)
    k = s.k
    k.prism([(-0.75, 0.0), (0.7, 0.0), (0.62, 0.4), (0.7, 1.25), (0.1, 1.0), (-0.4, 0.5)], -0.1, 0.1, "p_shark", axis="Y", bevel=0.04, M=Matrix.Translation((0.1, 0.2, 0.08)) @ Matrix.Rotation(0.5, 4, "Z"))
    for q in (0.85, 1.25):
        k.tube([(0.1 + math.cos(a) * q, 0.2 + math.sin(a) * q * 0.8, 0.13) for a in [i * TAU / 20 for i in range(14)]], [0.02] + [0.05] * 12 + [0.02], "r_white", 4)
    rocks(s, "r_mesa2", ((-1.9, 1.7, 0.7), (1.9, -1.8, 0.7)))
    for i in range(5):                                      # a starfish
        a = TAU * i / 5
        cone(k, (-1.75, -1.75, 0.22), (math.cos(a), math.sin(a), 0.05), 0.5, 0.15, "r_carrot", 6)


def pirate_boost(s):                                        # a doubloon
    k = s.k
    M = Matrix.Translation((0, 0, 1.4)) @ X90
    k.lathe([(1.05, -0.16), (1.2, -0.12), (1.2, 0.12), (1.05, 0.16), (1.0, 0.09), (0, 0.09)], 26, "r_gold", M=M)
    k.lathe([(1.0, -0.09), (0, -0.09)], 26, "r_gold", M=M, caps=False)
    for a in (0, math.pi):
        star(k, Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.12, 1.4)) @ X90, 0.72, 0.13, "r_star")
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.4)) @ Matrix.Rotation(0.3, 4, "Y"), 1.42, 0.07, "r_glow", 24, 5)


def pirate_roller(s):                                       # a cannonball from a very big cannon
    k, g = s.k, s.part("Glow")
    ball(k, (0, 0, 1.9), 1.8, "t_black", 20, 12)
    for M in (Matrix.Translation((0, 0, 1.9)) @ X90, Matrix.Translation((0, 0, 1.9)) @ Y90):
        k.lathe([(1.74, -0.22), (1.88, -0.18), (1.88, 0.18), (1.74, 0.22)], 24, "r_iron", M=M, closed=True)
    for e in (-1, 1):
        roger(k, Matrix.Translation((0, 0, 1.9)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z") @ Matrix.Translation((0, -1.82, 0)), 1.15)
        torus(g, Matrix.Translation((0, e * 1.3, 1.9)) @ X90, 1.28, 0.06, "r_glow", 22, 5)


def pirate_rail(s):                                         # mooring posts
    k = s.k
    k.tube([(-4.0, 0, 0), (-4.0, 0, 2.5)], [0.4, 0.36], "bark", 9)
    k.lathe([(0.42, 0), (0.42, 0.26), (0.3, 0.4), (0, 0.44)], 9, "r_white", at=(-4.0, 0, 2.45))
    for z in (2.0, 1.72):
        torus(k, Matrix.Translation((-4.0, 0, z)), 0.4, 0.1, "rope", 12, 5)
    k.tube([(0, 0, 0), (0, 0, 1.95)], [0.3, 0.27], "bark", 8)
    k.lathe([(0.31, 0), (0.31, 0.2), (0, 0.3)], 8, "r_white", at=(0, 0, 1.9))
    for x0, z0, x1, z1 in ((-4.0, 1.85, 0, 1.6), (0, 1.6, 4.0, 1.85), (-4.0, 1.05, 0, 0.95), (0, 0.95, 4.0, 1.05)):
        m = (x0 + x1) / 2
        vine(k, [(x0, -0.1, z0), (m - 1.0, -0.12, (z0 + z1) / 2 - 0.36), (m + 1.0, -0.12, (z0 + z1) / 2 - 0.36), (x1, -0.1, z1)], [0.12, 0.12, 0.12, 0.12], "rope", 6)
    lantern(s, (-4.0, 0, 2.85), 0.7)
    torus(k, Matrix.Translation((0, -0.36, 1.05)) @ X90, 0.52, 0.16, "r_white", 16, 7)    # a lifebuoy
    for i in range(4):
        a = TAU * i / 4 + 0.78
        k.lathe([(0.19, -0.13), (0.19, 0.13)], 8, "r_red", M=along((math.cos(a) * 0.52, -0.36, 1.05 + math.sin(a) * 0.52), (-math.sin(a), 0, math.cos(a))))


def wheel(k, M, r):
    """A ship's wheel in M's XY plane."""
    k.lathe([(r * 0.72, -r * 0.07), (r * 0.88, -r * 0.07), (r * 0.88, r * 0.07), (r * 0.72, r * 0.07)], 24, "r_plank", M=M, closed=True)
    k.lathe([(r * 0.78, -r * 0.09), (r * 0.82, -r * 0.09), (r * 0.82, r * 0.09), (r * 0.78, r * 0.09)], 24, "r_gold", M=M, closed=True)
    k.lathe([(r * 0.2, -r * 0.12), (r * 0.2, r * 0.12), (0, r * 0.18)], 12, "r_gold", M=M)
    for i in range(8):
        a = TAU * i / 8
        d = V(math.cos(a), math.sin(a), 0)
        k.tube([M @ (d * r * 0.16), M @ (d * r * 0.8), M @ (d * r * 0.95), M @ (d * r * 1.08), M @ (d * r * 1.2)], [r * 0.045, r * 0.045, r * 0.05, r * 0.08, r * 0.045], "r_plank", 7)


def pirate_arch(s):
    k = s.k
    for e in (-1, 1):
        s.rock((6.6, 5.0, 1.0), (e * 11.0, 0, 0), "r_sand")
        k.lathe([(1.15, 0), (0.95, 0.9), (0.62, 1.2)], 12, "p_hull", at=(e * 10.6, 0, 0.5))
        k.tube([(e * 10.6, 0, 0.5), (e * 10.6, 0, 18.8)], [0.62, 0.32], "bark", 10)
        for z in (3.0, 6.5, 13.6):
            k.lathe([(0.66 - z * 0.012, 0), (0.66 - z * 0.012, 0.35)], 10, "r_iron", at=(e * 10.6, 0, z), caps=False)
        k.lathe([(0.7, 0), (1.35, 0.9), (1.45, 1.3), (1.3, 1.3), (1.2, 0.95), (0, 0.9)], 12, "p_hull", at=(e * 10.6, 0, 14.4))    # crow's nest
        for a in range(6):
            t = TAU * a / 6
            k.box((0.16, 0.16, 1.0), (e * 10.6 + math.cos(t) * 1.38, math.sin(t) * 1.38, 16.0), "r_plank", 0.02)
        torus(k, Matrix.Translation((e * 10.6, 0, 16.5)), 1.4, 0.1, "r_plank", 14, 5)
        flag(k, (e * 10.6 if e > 0 else e * 10.6 - 2.5, 0, 18.7), 2.5, 1.6, wave=0.04)
        roger(k, Matrix.Translation((e * 10.6 + e * 1.3, -0.12, 17.95)), 0.85)
        for x in (8.6, 9.4):                                # rigging down to the sand
            k.tube([(e * (x + 4.6), -1.6 + (x - 8.6), 0.4), (e * 10.8, 0, 14.0)], 0.06, "rope", 4)
        barrel(k, Matrix.Translation((e * 9.0, -1.9, 0.4)), 0.8, 1.9)
        lantern(s, (e * 7.4, -0.45, 10.8), 1.25)
        k.tube([(e * 7.4, -0.45, 11.8), (e * 7.4, -0.2, 12.8)], 0.05, "rope", 4)
    k.tube([(-13.2, 0, 13.0), (0, 0, 13.25), (13.2, 0, 13.0)], [0.26, 0.42, 0.26], "bark", 9)
    for i in range(7):                                      # a furled sail along the yard
        x = -7.8 + i * 2.6
        k.lathe([(0.3, -1.3), (0.62, -0.7), (0.66, 0.5), (0.3, 1.3)], 9, "p_sail", M=Matrix.Translation((x, -0.1, 13.75)) @ Y90)
        torus(k, Matrix.Translation((x + 1.3, -0.08, 13.6)) @ Y90, 0.5, 0.08, "rope", 10, 4)
    wheel(k, Matrix.Translation((0, -0.8, 15.6)) @ X90, 2.0)
    sign(s, 11.0, key="p_hull", frame="r_gold", y=-0.8)


def pirate_decora(s):                                       # she ran aground
    k = s.k
    s.rock((9.4, 6.4, 1.0), (0, 0, 0), "r_sand")
    R = Matrix.Translation((0, 0.2, 0.3)) @ Matrix.Rotation(-0.1, 4, "Y") @ Matrix.Rotation(0.12, 4, "X")
    rows = []
    for x, w, top, keel in ((-4.4, 0.12, 4.4, 2.6), (-3.4, 1.0, 3.9, 0.9), (-1.8, 1.65, 3.3, 0.2), (0.4, 1.8, 3.1, 0.0), (2.4, 1.7, 3.5, 0.2), (3.9, 1.4, 4.4, 0.9)):
        rows.append([R @ V(x, w * u, z) for u, z in ((-1, top), (-1.02, top * 0.6 + keel * 0.4), (-0.7, keel + (top - keel) * 0.2), (0, keel), (0.7, keel + (top - keel) * 0.2), (1.02, top * 0.6 + keel * 0.4), (1, top))])
    k.loft(rows, "p_hull")
    for e in (-1, 1):                                       # gunwale, a gold band and gun ports
        k.tube([R @ V(x, e * w, z) for x, w, z in ((-4.4, 0.12, 4.45), (-3.4, 1.0, 3.95), (-1.8, 1.67, 3.35), (0.4, 1.82, 3.15), (2.4, 1.72, 3.55), (3.9, 1.42, 4.45))], 0.16, "r_red", 6)
        k.tube([R @ V(x, e * w, z) for x, w, z in ((-4.2, 0.32, 3.7), (-3.4, 1.03, 3.1), (-1.8, 1.7, 2.5), (0.4, 1.86, 2.3), (2.4, 1.76, 2.6), (3.9, 1.46, 3.3))], 0.09, "r_gold", 5)
    for x in (-1.5, 0.3, 2.1):
        k.lathe([(0.3, 0), (0.24, 0.9), (0.3, 1.0), (0.15, 1.0)], 10, "t_black", M=R @ Matrix.Translation((x, -1.4, 1.75)) @ X90)
    k.box((2.2, 2.6, 1.2), (3.0, 0, 4.5), "p_hull", 0.06, M=R)
    k.box((2.5, 2.9, 0.2), (3.0, 0, 5.15), "r_red", 0.05, M=R)
    g = s.part("Glow")
    for y in (-0.7, 0.7):
        g.box((0.1, 0.6, 0.6), (4.12, y, 4.5), "r_glow", 0, M=R)
    g.box((0.9, 0.1, 0.55), (3.0, -1.33, 4.55), "r_glow", 0, M=R)
    k.tube([R @ V(-0.4, 0, 1.0), R @ V(-0.4, 0, 10.6)], [0.3, 0.16], "bark", 9)
    k.tube([R @ V(-4.2, 0, 4.2), R @ V(-6.0, 0, 5.4)], [0.2, 0.08], "bark", 7)
    k.tube([R @ V(-0.4, -2.6, 9.0), R @ V(-0.4, 2.6, 9.0)], 0.13, "bark", 6)
    sail = [[R @ V(-0.55 - 1.0 * math.sin(math.pi * t) * (1 - abs(u) * 0.35), u * (2.4 + 0.25 * t), 8.9 - 3.9 * t) for u in (-1, -0.5, 0, 0.5, 1)] for t in (0, 0.25, 0.5, 0.75, 1)]
    for row, nxt in zip(sail, sail[1:]):
        k.loft([row + [p + V(0.09, 0, 0) for p in reversed(row)], nxt + [p + V(0.09, 0, 0) for p in reversed(nxt)]], "p_sail")
    F = R @ Matrix.Translation((-0.4, 0, 10.6))
    flag(k, F.translation, 1.9, 1.2)
    k.tube([R @ V(-0.4, 0, 9.4), R @ V(-4.3, 0, 4.4)], 0.05, "rope", 4)
    k.tube([R @ V(-0.4, 0, 9.4), R @ V(3.9, 0, 5.2)], 0.05, "rope", 4)


def palm(k, at, h, lean):
    x, y, z = at
    vine(k, [(x, y, z), (x + lean * 0.25, y, z + h * 0.4), (x + lean, y, z + h)], [0.34, 0.24, 0.2], "r_grey", 8)
    top = V(x + lean, y, z + h)
    for i in range(7):
        a = TAU * i / 7 + 0.3
        d, n = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        rows = []
        for t, w, up in ((0, 0.12, 0), (0.3, 0.4, 0.42), (0.6, 0.42, 0.3), (0.85, 0.26, -0.25), (1.0, 0.03, -0.75)):
            c = top + d * 2.1 * t + V(0, 0, up)
            rows.append([c + n * w + V(0, 0, -0.18 * (w > 0.1)), c + V(0, 0, 0.05), c - n * w + V(0, 0, -0.18 * (w > 0.1)), c - V(0, 0, 0.06)])
        k.loft(rows, "p_palm")
    for i in range(3):
        a = i * 2.1
        ball(k, top + V(math.cos(a) * 0.26, math.sin(a) * 0.26, -0.22), 0.22, "r_leather", 8, 5)


def pirate_decorb(s):
    k = s.k
    s.rock((4.0, 3.0, 0.45), (0, 0, 0), "r_sand")
    palm(k, (-0.7, 0.5, 0.2), 4.4, 0.9)
    M = Matrix.Translation((0.9, -0.5, 1.0)) @ Matrix.Rotation(-0.5, 4, "Z")    # a cannon
    k.lathe([(0, -1.05), (0.42, -0.95), (0.44, -0.4), (0.32, 0.9), (0.42, 1.0), (0.42, 1.15), (0.22, 1.15), (0.2, 0.7)], 12, "t_black", M=M @ Matrix.Rotation(1.75, 4, "X"))
    k.box((0.75, 1.7, 0.3), (0, 0.2, -0.45), "p_hull", 0.05, M=M)
    for e in (-1, 1):
        k.box((0.16, 1.5, 0.5), (e * 0.42, 0.15, -0.18), "p_hull", 0.04, M=M)
        for y in (-0.35, 0.7):
            k.lathe([(0.3, -0.08), (0.3, 0.08)], 12, "r_plank", M=M @ Matrix.Translation((e * 0.55, y, -0.55)) @ Y90)
    for x, y, z in ((-1.5, -0.7, 0.5), (-1.05, -0.85, 0.5), (-1.28, -0.75, 0.88)):
        ball(k, (x, y, z), 0.24, "t_black", 9, 6)
    lantern(s, (-0.35, -1.1, 0.35), 0.9)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 7: clockwork city
# ---------------------------------------------------------------------------------------------------------------------
def gauge(s, M, r):
    k = s.k
    k.lathe([(r, -r * 0.3), (r * 1.1, 0), (r * 0.95, r * 0.2)], 16, "t_brass", M=M)
    k.lathe([(r * 0.95, r * 0.18), (0, r * 0.2)], 16, "c_face", M=M, caps=False)
    s.part("Glow").box((r * 0.75, r * 0.13, r * 0.1), (r * 0.28, 0, r * 0.27), "r_glow", 0, M=M @ Matrix.Rotation(0.9, 4, "Z"))


def pipe(k, pts, r, key="c_copper", rings_=True):
    k.tube(*smooth(pts, [r] * len(pts), 3), key, 9)
    if rings_:
        for i in (0, -1):
            a, b = Vector(pts[i]), Vector(pts[1 if i == 0 else -2])
            k.lathe([(r * 1.35, -0.12), (r * 1.35, 0.12)], 10, "t_brass", M=along(a, b - a))


def clock_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        k.lathe([(0.55, 0), (0.55, 0.22), (0.34, 0.36), (0.34, 1.7), (0.46, 1.8), (0.3, 2.05), (0, 2.1)], 12, "c_bronze", at=(x, 0, 0))
        gauge(s, Matrix.Translation((x, -0.36, 1.1)) @ X90, 0.3)
    pipe(k, [(-1.9, 0, 1.42), (0, 0, 1.42), (1.9, 0, 1.42)], 0.2)
    pipe(k, [(-1.9, 0, 0.8), (0, 0, 0.8), (1.9, 0, 0.8)], 0.12, "t_brass", False)
    gear(k, Matrix.Translation((0, -0.26, 1.2)) @ X90, 0.62, 0.16, 10, "t_brass", "c_copper", 5)


def clock_bale(s):                                          # an alarm clock, about to go off
    k = s.k
    M = Matrix.Translation((0, 0, 2.05)) @ X90
    k.lathe([(1.5, -0.7), (1.66, -0.5), (1.66, 0.5), (1.5, 0.6)], 26, "c_copper", M=M)
    clock_face(s, M @ Matrix.Translation((0, 0, 0.55)), 1.42)
    for e in (-1, 1):
        k.tube([(e * 0.8, 0, 0.75), (e * 1.35, 0, 0.0)], [0.2, 0.13], "t_brass", 8)
        B_ = along((e * 0.85, 0, 3.6), (e * 0.5, 0, 1))
        k.lathe([(0.0, 0.62), (0.4, 0.55), (0.68, 0.25), (0.74, 0.0), (0.6, 0.0), (0, 0.3)], 14, "t_brass", M=B_)
        ball(k, B_ @ V(0, 0, 0.68), 0.12, "c_copper", 8, 5)
        gear(k, Matrix.Translation((e * 1.85, 0.1, 0.62)) @ X90, 0.62, 0.2, 9, "c_bronze", "t_brass")
    k.tube([(0, 0, 3.7), (0, 0, 4.3)], 0.08, "r_iron", 6)
    k.lathe([(0.2, -0.24), (0.2, 0.24)], 9, "r_iron", M=Matrix.Translation((0, 0, 4.35)) @ Y90)
    vine(k, [(-0.4, 0.2, 4.4), (-0.3, 0.2, 5.0), (0.3, 0.2, 5.0), (0.4, 0.2, 4.4)], [0.09] * 4, "t_brass", 6)


def clock_mud(s):                                           # an oil leak
    puddle(s, "c_oil", "c_bronze", seed=11, wob=0.09)
    k = s.k
    gear(k, Matrix.Translation((-0.6, 0.9, 0.2)) @ Matrix.Rotation(0.25, 4, "X"), 0.8, 0.18, 10, "t_brass", "c_copper", 5)
    gear(k, Matrix.Translation((0.8, -0.8, 0.16)) @ Matrix.Rotation(-0.18, 4, "Y"), 0.62, 0.16, 9, "c_copper", "t_brass")
    k.lathe([(0.5, 0), (0.5, 0.62), (0.12, 0.85), (0.06, 1.3)], 12, "t_red", M=Matrix.Translation((1.55, 1.95, 0.48)) @ Matrix.Rotation(1.45, 4, "Y") @ Matrix.Rotation(0.5, 4, "X"))    # the oil can
    torus(s.part("Glow"), Matrix.Translation((0, 0, 0.13)) @ Matrix.Diagonal((1, 1.28, 1, 1)), 1.6, 0.045, "r_glow", 26, 4)


def clock_boost(s):                                         # the key that winds you up
    k = s.k
    k.tube([(0, 0, 0.1), (0, 0, 1.7)], 0.17, "r_gold", 9)
    for z in (0.28, 0.68):
        k.box((0.62, 0.16, 0.24), (0.4, 0, z), "r_gold", 0.03)
    k.lathe([(0.3, -0.1), (0.3, 0.1)], 12, "r_gold", at=(0, 0, 1.45))
    for e in (-1, 1):
        torus(k, Matrix.Translation((e * 0.48, 0, 2.08)) @ X90 @ Matrix.Diagonal((1.15, 1, 1, 1)), 0.42, 0.13, "r_gold", 16, 7)
    ball(s.part("Glow"), (0, 0, 2.08), 0.2, "r_glow", 9, 6)
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.0)) @ Matrix.Rotation(0.3, 4, "Y"), 0.85, 0.05, "r_glow", 20, 5)


def clock_roller(s):
    k, g = s.k, s.part("Glow")
    for y, r, key, teeth in ((-0.75, 1.9, "t_brass", 16), (0.75, 1.9, "c_copper", 16)):
        M = Matrix.Translation((0, y, 1.9)) @ X90
        gear(k, M, r, 0.5, teeth, key, "c_bronze", 6)
    k.tube([(0, -1.35, 1.9), (0, 1.35, 1.9)], 0.4, "r_iron", 12)
    for y in (-1.38, 1.38):
        k.lathe([(0.55, -0.1), (0.55, 0.1)], 12, "t_brass", M=Matrix.Translation((0, y, 1.9)) @ X90)
        ball(g, (0, y * 1.05, 1.9), 0.3, "r_glow", 9, 6)
    for i in range(6):
        a = TAU * i / 6 + 0.26
        k.tube([(math.cos(a) * 1.35, -0.75, 1.9 + math.sin(a) * 1.35), (math.cos(a) * 1.35, 0.75, 1.9 + math.sin(a) * 1.35)], 0.12, "r_iron", 6)


def clock_rail(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.5, 0), (0.5, 0.25), (0.3, 0.42), (0.28, 2.2), (0.42, 2.35), (0.42, 2.6), (0.2, 2.8)], 10, "c_bronze", at=(-4.0, 0, 0))
    ball(g, (-4.0, 0, 3.0), 0.27, "r_glow", 9, 6)
    pipe(k, [(-3.7, 0, 2.1), (0, 0, 2.1), (3.7, 0, 2.1)], 0.18)
    pipe(k, [(-3.7, 0, 0.75), (0, 0, 0.75), (3.7, 0, 0.75)], 0.18)
    for i, (x, r, t, key) in enumerate(((-2.2, 0.68, 11, "t_brass"), (-0.95, 0.54, 9, "c_copper"), (0.95, 0.54, 9, "c_copper"), (2.2, 0.68, 11, "t_brass"))):
        gear(k, Matrix.Translation((x, -0.05, 1.43)) @ X90 @ Matrix.Rotation(i * 0.2, 4, "Z"), r, 0.18, t, key, "c_bronze", 5)
    k.tube([(0, 0, 0.75), (0, 0, 2.1)], 0.11, "t_brass", 7)


def clock_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.box((3.6, 3.0, 1.4), (e * 10.7, 0, 0.7), "c_bronze", 0.14)
        k.box((2.6, 2.2, 10.6), (e * 10.7, 0, 6.6), "brick", 0.1)
        for z in (2.0, 5.2, 8.4, 11.4):
            k.box((2.95, 2.55, 0.36), (e * 10.7, 0, z), "t_brass", 0.05)
        k.lathe([(2.3, 0), (1.5, 1.2), (0.6, 2.2), (0.3, 3.6), (0, 3.7)], 4, "c_copper", at=(e * 10.7, 0, 11.6), rot=math.pi / 4)
        ball(g, (e * 10.7, 0, 15.5), 0.42, "r_glow", 10, 6)
        clock_face(s, Matrix.Translation((e * 10.7, -1.25, 9.9)) @ X90, 0.9)
        gear(k, Matrix.Translation((e * 10.7, -1.35, 6.8)) @ X90, 1.15, 0.3, 12, "t_brass", "c_copper", 6)
        gear(k, Matrix.Translation((e * 9.95, -1.45, 5.1)) @ X90, 0.8, 0.3, 9, "c_copper", "t_brass")
        g.box((1.0, 0.1, 1.5), (e * 10.7, -1.13, 3.6), "r_glow", 0)
        k.box((0.12, 0.14, 1.6), (e * 10.7, -1.17, 3.6), "t_brass", 0)
        pipe(k, [(e * 12.6, -0.5, 0), (e * 12.6, -0.5, 7.6), (e * 12.3, -0.5, 8.3), (e * 11.9, -0.5, 8.4)], 0.32)
        pipe(k, [(e * 9.2, 0, 13.6), (e * 5.2, 0, 14.0), (e * 2.0, 0, 13.6)], 0.34)
    k.box((19.2, 1.5, 0.7), (0, 0, 13.0), "c_bronze", 0.08)
    k.box((19.2, 1.7, 0.2), (0, 0, 13.4), "t_brass", 0.03)
    clock_face(s, Matrix.Translation((0, -0.7, 15.7)) @ X90, 1.95)
    for x, z, r, t, key in ((-3.6, 14.9, 1.35, 12, "t_brass"), (3.6, 14.9, 1.35, 12, "t_brass"), (-5.8, 14.3, 0.95, 10, "c_copper"), (5.8, 14.3, 0.95, 10, "c_copper")):
        gear(k, Matrix.Translation((x, -0.4, z)) @ X90, r, 0.4, t, key, "c_bronze", 6)
    sign(s, 11.1, key="c_bronze", frame="t_brass", y=-0.9)


def clock_decora(s):                                        # the works
    k, g = s.k, s.part("Glow")
    k.box((5.4, 4.4, 0.6), (0, 0, 0.3), "c_bronze", 0.1)
    k.box((3.0, 2.8, 7.0), (-0.7, 0.3, 4.0), "brick", 0.08)
    for z in (0.9, 4.2, 7.4):
        k.box((3.4, 3.2, 0.34), (-0.7, 0.3, z), "t_brass", 0.05)
    k.lathe([(2.6, 0), (1.7, 1.1), (0.55, 2.0), (0.25, 3.2), (0, 3.3)], 4, "c_copper", at=(-0.7, 0.3, 7.6), rot=math.pi / 4)
    ball(g, (-0.7, 0.3, 11.1), 0.34, "r_glow", 9, 6)
    clock_face(s, Matrix.Translation((-0.7, -1.2, 5.9)) @ X90, 1.15)
    k.box((1.5, 0.12, 2.3), (-0.7, -1.12, 2.6), "t_black", 0.03)      # the pendulum behind its window
    k.tube([(-0.7, -1.25, 3.7), (-0.35, -1.25, 2.3)], 0.06, "t_brass", 5)
    g.lathe([(0.36, -0.06), (0.36, 0.06)], 14, "r_glow", M=Matrix.Translation((-0.33, -1.27, 2.15)) @ X90)
    k.lathe([(1.15, 0), (1.25, 0.3), (1.25, 2.6), (0.9, 3.2), (0.34, 3.4), (0.34, 6.6), (0.6, 6.9), (0.6, 7.2), (0.3, 7.2)], 16, "c_copper", at=(2.2, 0.2, 0.5))    # boiler
    for z in (0.7, 1.9, 3.0):
        k.lathe([(1.3, -0.1), (1.32, 0.1)], 16, "t_brass", at=(2.2, 0.2, 0.5 + z), caps=False)
    gauge(s, Matrix.Translation((2.2, -1.06, 2.1)) @ X90, 0.42)
    puff(k, (2.3, 0.2, 8.5), 0.7, "r_white", 1, 0.85, 8, 5)
    puff(k, (2.8, 0.2, 9.6), 0.95, "r_white", 2, 0.85, 8, 5)
    pipe(k, [(0.9, -0.2, 5.0), (1.6, -0.2, 5.0), (2.0, -0.1, 4.2)], 0.22)
    for x, z, r, t, key in ((-2.75, 1.7, 1.35, 12, "t_brass"), (-2.9, 4.0, 0.95, 10, "c_copper"), (-2.65, 5.55, 0.7, 9, "t_brass")):
        gear(k, Matrix.Translation((x, -0.5, z)) @ X90, r, 0.32, t, key, "c_bronze", 6)


def clock_decorb(s):
    k, g = s.k, s.part("Glow")
    gear(k, Matrix.Translation((-0.6, 0.5, 1.25)) @ Matrix.Rotation(1.35, 4, "X"), 1.35, 0.3, 12, "t_brass", "c_copper", 6)
    gear(k, Matrix.Translation((0.2, -0.6, 0.2)) @ Matrix.Rotation(0.12, 4, "Y"), 1.0, 0.28, 10, "c_copper", "t_brass")
    k.lathe([(0.5, 0), (0.5, 0.2), (0.16, 0.42), (0.14, 3.2), (0.34, 3.35)], 9, "c_bronze", at=(1.3, 0.4, 0))    # a street lamp
    g.lathe([(0.25, 0), (0.36, 0.3), (0.3, 0.7), (0.1, 0.85)], 9, "r_glow", at=(1.3, 0.4, 3.35))
    k.lathe([(0.42, 0), (0.24, 0.25), (0, 0.45)], 9, "t_brass", at=(1.3, 0.4, 4.15))
    k.tube([(-1.55, -0.5, 0.3), (-0.55, -1.1, 0.35)], 0.13, "r_iron", 7)
    for i, e in enumerate((0, 1)):
        p = V(-1.55, -0.5, 0.3).lerp(V(-0.55, -1.1, 0.35), e)
        torus(k, Matrix.Translation(p), 0.22, 0.09, "r_iron", 9, 5)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 8: cloud kingdom
# ---------------------------------------------------------------------------------------------------------------------
def cloud(k, at, w, key="k_cloud", seed=0, n=5, flat=0.7):
    """A heap of round puffs, w studs across."""
    x, y, z = at
    rng = random.Random(seed)
    ball(k, (x, y, z + w * 0.17), w * 0.27, key, 12, 7, flat + 0.2)
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.25, 0.25)
        r = w * rng.uniform(0.15, 0.21)
        ball(k, (x + math.cos(a) * w * 0.29, y + math.sin(a) * w * 0.22, z + r * 0.6), r, key, 10, 6, flat + 0.15)


BOLT = [(0.05, 1.0), (0.42, 1.0), (0.2, 0.28), (0.46, 0.28), (-0.22, -1.0), (-0.02, -0.1), (-0.32, -0.1)]


def bolt(k, M, q, key="r_glow", t=0.1):
    """Lightning in M's XZ plane."""
    k.prism([(x * q, z * q) for x, z in BOLT], -t, t, key, axis="Y", bevel=0.0, M=M)


def pillar(k, at, r, h, key="k_marble", trim="r_gold", n=14):
    x, y, z = at
    k.box((r * 2.7, r * 2.7, r * 0.5), (x, y, z + r * 0.25), key, 0.05)
    k.lathe([(r * 1.25, 0), (r * 1.25, r * 0.3), (r, r * 0.6), (r * 0.86, h - r * 1.6), (r * 1.0, h - r * 1.2)], n, key, at=(x, y, z + r * 0.5))
    k.lathe([(r * 1.02, 0), (r * 1.2, r * 0.25), (r * 1.02, r * 0.5)], n, trim, at=(x, y, z + h - r * 1.0))
    k.box((r * 2.6, r * 2.6, r * 0.5), (x, y, z + h - r * 0.25), key, 0.05)
    for e in (-1, 1):
        k.lathe([(r * 0.42, -r * 1.3), (r * 0.42, r * 1.3)], 10, trim, M=Matrix.Translation((x + e * r * 1.2, y, z + h - r * 0.75)) @ X90)


def wing(k, M, q, key="k_cloud", key2="r_gold", feathers=5):
    """Reaching along M's +X, in its XZ plane."""
    k.tube([M @ V(0, 0, 0), M @ V(0.5 * q, 0, 0.42 * q), M @ V(1.05 * q, 0, 0.5 * q)], [0.12 * q, 0.13 * q, 0.06 * q], key2, 7)
    for i in range(feathers):
        t = i / (feathers - 1)
        p = V(0.2 * q + 0.8 * q * t, 0, 0.2 * q + 0.3 * q * math.sin(t * 1.9))
        a = -1.35 + 1.45 * t
        L = q * (0.62 + 0.55 * t)
        d = V(math.cos(a), 0, math.sin(a))
        n = V(-d.z, 0, d.x)
        rows = [[M @ (p + d * L * u + n * w * q + V(0, f * 0.05 * q, 0)) for w, f in ((h, 0), (0, 1), (-h, 0), (0, -1))] for u, h in ((0, 0.07), (0.45, 0.14), (0.85, 0.11), (1.0, 0.02))]
        k.loft(rows, key)


def rainbow(k, at, r, w, keys, y=0.0, a0=0.0, a1=math.pi, t=0.22, n=20):
    for j, key in enumerate(keys):
        q0, q1 = r - j * w, r - (j + 1) * w
        rows = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            c, s_ = math.cos(a), math.sin(a)
            rows.append([V(at[0] + c * q, at[1] + y + f, at[2] + s_ * q) for q, f in ((q0, -t), (q0, t), (q1, t), (q1, -t))])
        k.loft(rows, key)


RAIN = ("r_red", "r_carrot", "r_star", "r_slime", "r_gem", "r_violet")


def cloud_hurdle(s):
    k, g = s.k, s.part("Glow")
    for x in (-2.2, 2.2):
        cloud(k, (x, 0, 0), 1.7, seed=int(x * 3) + 9)
        pillar(k, (x, 0, 0.4), 0.26, 1.5)
        ball(k, (x, 0, 2.1), 0.24, "r_gold", 10, 6)
    pts = [(-2.0 + i * 0.5, 0, 1.42 + (0.17 if i % 2 else -0.17) * (0 < i < 8)) for i in range(9)]
    g.tube(pts, [0.08] + [0.12] * 7 + [0.08], "r_glow", 6)


def cloud_bale(s):                                          # a cloud in a temper
    k, g = s.k, s.part("Glow")
    cloud(k, (0, 0, 2.2), 5.0, "k_storm", 3, 7)
    for x, z, r in ((-0.9, 3.9, 0.85), (0.5, 4.2, 1.05), (1.4, 3.6, 0.7)):
        ball(k, (x, 0, z), r, "k_storm", 11, 7, 0.9)
    for x, q, a in ((-1.2, 1.15, 0.12), (0.15, 1.3, -0.05), (1.4, 1.05, -0.15)):
        bolt(g, Matrix.Translation((x, -0.35, 1.25)) @ Matrix.Rotation(a, 4, "Y"), q, t=0.13)
    for e in (-1, 1):                                       # it is looking at you
        k.beam((e * 0.25, -1.62, 3.05), (e * 1.05, -1.48, 3.42), 0.26, 0.2, (0, -1, 0), "k_blue", 0.04)
        ball(g, (e * 0.62, -1.42, 2.86), 0.24, "r_glow", 9, 6)
    cloud(k, (0, 0.2, 0), 3.4, seed=5, flat=0.5)


def cloud_mud(s):                                           # a gap in the clouds
    k = s.k
    k.loft([ring(26, r, z, 0.06, 4, sy=1.28) for r, z in ((1.95, 0.0), (1.95, 0.08))], "k_sky")
    for i in range(7):
        a = TAU * i / 7 + 0.2
        ball(k, (math.cos(a) * 1.55, math.sin(a) * 2.05, 0.06), 0.84, "k_cloud", 12, 6, 0.42)
    for x, y in ((-0.5, 0.7), (0.6, -0.8)):                 # birds, a long way down
        k.tube([(x - 0.4, y + 0.14, 0.12), (x - 0.18, y + 0.2, 0.12), (x, y, 0.12), (x + 0.18, y + 0.2, 0.12), (x + 0.4, y + 0.14, 0.12)], [0.02, 0.05, 0.05, 0.05, 0.02], "r_white", 4)


def cloud_boost(s):
    k, g = s.k, s.part("Glow")
    bolt(g, Matrix.Translation((-0.05, 0, 1.4)), 1.3, t=0.17)
    for e in (-1, 1):
        wing(k, Matrix.Translation((e * 0.22, 0.05, 1.3)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 1.0)


def cloud_roller(s):                                        # rolling thunder
    k, g = s.k, s.part("Glow")
    c = V(0, 0, 1.9)
    ball(k, c, 1.5, "k_storm", 16, 10)
    for i in range(5):                                      # five big puffs round it
        a = TAU * i / 5
        ball(k, c + V(math.cos(a) * 0.95, 0, math.sin(a) * 0.95), 0.92, "k_storm", 12, 8)
    for e in (-1, 1):
        for i in range(3):
            M = Matrix.Translation((0, e * 1.5, 1.9)) @ Matrix.Rotation(TAU * i / 3, 4, "Y") @ Matrix.Translation((0, 0, 0.95))
            bolt(g, M, 0.78, t=0.14)


def cloud_rail(s):
    k = s.k
    cloud(k, (-4.0, 0, 0), 1.7, seed=2)
    pillar(k, (-4.0, 0, 0.3), 0.3, 2.4)
    ball(s.part("Glow"), (-4.0, 0, 3.0), 0.28, "r_glow", 9, 6)
    k.box((7.3, 0.62, 0.24), (0, 0, 0.62), "k_marble", 0.05)
    k.box((7.3, 0.72, 0.24), (0, 0, 2.15), "k_marble", 0.05)
    k.box((7.3, 0.78, 0.08), (0, 0, 2.02), "r_gold", 0.0)
    for i in range(6):
        k.lathe([(0.15, 0), (0.26, 0.4), (0.13, 0.85), (0.2, 1.3)], 9, "k_marble", at=(-2.9 + i * 1.16, 0, 0.72))
    for i, x in enumerate((-2.0, 0.3, 2.5)):
        ball(k, (x, -0.1, 0.12), 0.52 + 0.1 * (i % 2), "k_cloud", 9, 5, 0.6)


def cloud_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        cloud(k, (e * 11.0, 0, 0), 7.0, seed=6 + e, n=7)
        for x in (9.8, 12.4):
            pillar(k, (e * x, 0, 1.0), 0.78, 11.4, n=16)
        cloud(k, (e * 8.8, -1.9, 0), 2.8, seed=9 + e)
        wing(k, Matrix.Translation((e * 2.2, -0.4, 15.4)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 3.6, feathers=6)
        k.lathe([(0.3, 0), (0.7, 0.5), (0.8, 1.1), (0.6, 1.1), (0, 0.7)], 12, "r_gold", at=(e * 11.1, 0, 14.0))
        flame(g, (e * 11.1, 0, 14.6), 1.9, 0.55, "r_glow", e)
    k.box((27.4, 2.3, 1.0), (0, 0, 12.9), "k_marble", 0.1)
    k.box((27.8, 2.6, 0.32), (0, 0, 13.55), "r_gold", 0.05)
    k.prism([(-5.4, 13.7), (5.4, 13.7), (0, 17.0)], -0.9, 0.9, "k_marble", axis="Y", bevel=0.1)
    for e in (-1, 1):
        k.beam((e * 5.9, 0, 13.75), (0, 0, 17.3), 2.2, 0.36, (e * 0.55, 0, 1), "r_gold", 0.05)
    k.lathe([(1.12, 0), (1.12, 0.2), (0.95, 0.28), (0.95, 0.12), (0, 0.12)], 20, "r_gold", M=Matrix.Translation((0, -0.9, 14.95)) @ X90)
    bolt(g, Matrix.Translation((-0.04, -1.1, 14.95)), 0.85)
    sign(s, 11.0, key="k_blue", frame="r_gold", y=-1.0)


def cloud_decora(s):                                        # a temple on an island in the air
    k, g = s.k, s.part("Glow")
    cloud(k, (0, 0, 0), 5.6, seed=3, n=6)
    k.lathe([(0.5, 0), (0.35, 1.4), (0.8, 2.4)], 9, "k_cloud", at=(0, 0, 1.2))
    k.loft([ring(14, r, z, 0.08, 2) for r, z in ((0.5, 2.9), (1.7, 3.8), (2.9, 4.9), (3.2, 5.4))], "r_rockw")
    k.loft([ring(14, r, z, 0.08, 2) for r, z in ((3.2, 5.38), (3.3, 5.6), (3.0, 5.85))], "o_leaf2")
    k.lathe([(2.3, 0), (2.3, 0.25), (2.0, 0.25), (2.0, 0.5)], 18, "k_marble", at=(0, 0, 5.8))
    for i in range(6):
        a = TAU * (i + 0.5) / 6 + math.pi / 2
        pillar(k, (math.cos(a) * 1.55, math.sin(a) * 1.55, 6.25), 0.2, 2.6, n=9)
    k.lathe([(2.05, 0), (2.05, 0.35)], 18, "k_marble", at=(0, 0, 8.85))
    k.lathe([(2.0, 0), (1.85, 0.6), (1.2, 1.25), (0.3, 1.55), (0, 1.6)], 18, "r_gold", at=(0, 0, 9.2))
    ball(g, (0, 0, 11.0), 0.3, "r_glow", 9, 6)
    ball(g, (0, 0, 7.4), 0.55, "r_glow", 11, 7)
    rainbow(k, (1.9, 0.0, 0.5), 4.9, 0.22, RAIN, 0.2, math.radians(4), math.radians(94), 0.1, 14)
    cloud(k, (6.1, 0.2, 0), 2.4, seed=12)
    for x, y, z, w in ((-2.9, -0.6, 4.2, 1.9), (2.7, -1.2, 6.6, 1.5)):
        cloud(k, (x, y, z), w, seed=int(w * 10))


def cloud_decorb(s):                                        # a hot-air balloon at anchor
    k, g = s.k, s.part("Glow")
    c = V(0, 0, 4.4)
    n, keys = 12, ("k_blue", "r_white")
    prof = [(0.34, -1.75), (0.95, -1.05), (1.42, -0.2), (1.45, 0.5), (1.1, 1.15), (0.55, 1.5), (0.04, 1.62)]
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            q = [c + V(math.cos(a0) * r0, math.sin(a0) * r0, z0), c + V(math.cos(a1) * r0, math.sin(a1) * r0, z0), c + V(math.cos(a1) * r1, math.sin(a1) * r1, z1), c + V(math.cos(a0) * r1, math.sin(a0) * r1, z1)]
            k.loft([[q[0], q[1]], [q[3], q[2]]], keys[i % 2], caps=False, closed=False)
    k.lathe([(1.5, -0.12), (1.54, 0), (1.5, 0.12)], 24, "r_gold", at=c + V(0, 0, 0.15), caps=False)
    ball(k, c + V(0, 0, 1.68), 0.17, "r_gold", 8, 5)
    k.lathe([(0.42, 0), (0.55, 0.62), (0.45, 0.62), (0, 0.4)], 10, "o_wicker", at=(0, 0, 1.45))
    torus(k, Matrix.Translation((0, 0, 2.07)), 0.52, 0.08, "r_gold", 12, 5)
    for i in range(4):
        a = TAU * i / 4 + 0.78
        k.tube([(math.cos(a) * 0.5, math.sin(a) * 0.5, 2.05), (math.cos(a) * 0.36, math.sin(a) * 0.36, 2.7)], 0.035, "rope", 4)
    ball(g, (0, 0, 2.62), 0.17, "r_glow", 7, 5)
    cloud(k, (0, 0, 0), 2.6, seed=8)
    k.tube([(0, 0, 1.5), (0.2, -0.1, 0.6)], 0.04, "rope", 4)


# ---------------------------------------------------------------------------------------------------------------------
# Zone 9: diamond palace
# ---------------------------------------------------------------------------------------------------------------------
def brilliant(k, M, r, key="d_dia", key2="d_dia2", n=8):
    """A cut diamond, point down at M's origin, r its girdle radius; about 1.7 r tall."""
    def row(q, z, half):
        return [M @ V(math.cos(TAU * (i + half) / n) * q * r, math.sin(TAU * (i + half) / n) * q * r, z * r) for i in range(n)]
    table, crown, girdle, low = row(0.56, 1.62, 0.5), row(0.8, 1.45, 0), row(1.0, 1.15, 0.5), row(0.98, 1.08, 0.5)
    tip = M @ V(0, 0, 0)
    _face(k, table, "d_white")
    for i in range(n):
        j = (i + 1) % n
        _face(k, [table[i], crown[j], table[j]], key)
        _face(k, [table[i], girdle[i], crown[j]], key2)
        _face(k, [table[i], crown[i], girdle[i]], key)
        _face(k, [crown[j], girdle[i], girdle[j]], "d_white")
        _face(k, [girdle[i], low[i], low[j], girdle[j]], "d_white")
        _face(k, [low[i], tip, low[j]], key if i % 2 else key2)


def _face(k, pts, key):
    v = [k.bm.verts.new(p) for p in pts]
    k.bm.faces.new(v)
    k._fin(v, key)


def gem(k, at, r, key="d_rose", key2="d_lilac", tilt=0.0, n=6):
    """A small one, middle at `at`."""
    M = Matrix.Translation(at) @ Matrix.Rotation(tilt, 4, "Y")
    top, mid = [M @ V(math.cos(TAU * i / n) * r * 0.5, math.sin(TAU * i / n) * r * 0.5, r * 0.62) for i in range(n)], [M @ V(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, r * 0.1) for i in range(n)]
    tip = M @ V(0, 0, -r)
    _face(k, top, "d_white")
    for i in range(n):
        j = (i + 1) % n
        _face(k, [top[i], mid[i], mid[j], top[j]], key if i % 2 else key2)
        _face(k, [mid[i], tip, mid[j]], key2 if i % 2 else key)


GEMS = ("d_rose", "d_sun", "d_mint", "d_dia2", "d_lilac")


def crown(s, at, r, h, jewels=True):
    k, g = s.k, s.part("Glow")
    x, y, z = at
    k.lathe([(r, 0), (r * 1.06, 0), (r * 1.12, h * 0.34), (r * 1.04, h * 0.34)], 20, "r_gold", at=at, closed=True)
    k.lathe([(r * 1.1, -0.06 * h), (r * 1.18, 0.02 * h), (r * 1.1, 0.1 * h)], 20, "r_gold", at=at, caps=False)
    for i in range(5):
        a = TAU * i / 5 - math.pi / 2
        c, s_ = math.cos(a), math.sin(a)
        cone(k, (x + c * r * 1.06, y + s_ * r * 1.06, z + h * 0.24), (c * 0.2, s_ * 0.2, 1), h * 0.72, r * 0.34, "r_gold", 4)
        ball(g, (x + c * r * 1.24, y + s_ * r * 1.24, z + h * 1.0), r * 0.15, "r_glow", 8, 5)
        if jewels:
            gem(k, (x + c * r * 1.14, y + s_ * r * 1.14, z + h * 0.2), r * 0.17, GEMS[i], "d_white")


def diamond_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        k.lathe([(0.5, 0), (0.5, 0.2), (0.24, 0.4), (0.2, 1.1), (0.42, 1.35)], 10, "r_gold", at=(x, 0, 0))
        brilliant(k, Matrix.Translation((x, 0, 1.2)), 0.6)
    for i in range(6):                                      # a rainbow for a bar
        x = -1.85 + i * 0.62
        k.lathe([(0.17, 0), (0.2, 0.05), (0.2, 0.57), (0.17, 0.62)], 8, ("d_rose", "d_sun", "d_mint", "d_dia2", "d_lilac", "d_rose")[i], M=Matrix.Translation((x, 0, 1.42)) @ Y90)
    s.part("Glow").tube([(-1.95, 0, 0.85), (1.95, 0, 0.85)], 0.07, "r_glow", 6)


def diamond_bale(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(1.5, 0), (1.5, 0.3), (1.2, 0.45), (1.1, 0.8), (0.75, 0.95)], 16, "r_gold")
    brilliant(k, Matrix.Translation((0, 0, 0.95)) @ Matrix.Rotation(0.2, 4, "Z"), 2.05, n=10)
    for i in range(5):                                      # the claws that hold it
        a = TAU * i / 5 + 0.3
        c, s_ = math.cos(a), math.sin(a)
        vine(k, [(c * 0.9, s_ * 0.9, 0.7), (c * 1.35, s_ * 1.35, 1.7), (c * 2.0, s_ * 2.0, 2.9), (c * 1.95, s_ * 1.95, 3.45)], [0.17, 0.15, 0.13, 0.08], "r_gold", 6)
    torus(g, Matrix.Translation((0, 0, 0.42)), 1.42, 0.08, "r_glow", 24, 5)
    for x, y, key in ((-1.75, -0.7, "d_rose"), (1.8, -0.6, "d_mint")):
        gem(k, (x, y, 0.42), 0.48, key, "d_white", 0.3)


def diamond_mud(s):                                         # somewhere under the rainbow
    k, g = s.k, s.part("Glow")
    k.loft([ring(28, r, z, 0.03, 3, sy=1.28) for r, z in ((2.36, 0.0), (2.28, 0.22), (2.08, 0.22), (2.0, 0.08))], "r_gold")
    for i, key in enumerate(("d_rose", "d_sun", "d_mint", "d_dia2", "d_lilac")):
        r0, r1 = 2.04 - i * 0.36, 2.04 - (i + 1) * 0.36
        k.loft([ring(28, r, 0.1 + 0.004 * i, 0.03, 3, sy=1.28) for r in (r0, r1)], key, caps=False)
    g.loft([ring(18, 0.26, 0.13, 0, 0, sy=1.28), ring(18, 0.02, 0.15, 0, 0, sy=1.28)], "r_glow")
    k.lathe([(0.3, 0), (0, 0.02)], 12, "d_white", at=(0, 0, 0.1))
    for a in (0.7, 2.6, 4.3):
        gem(k, (math.cos(a) * 2.2, math.sin(a) * 2.8, 0.42), 0.34, GEMS[int(a)], "d_white", 0.2)


def diamond_boost(s):
    crown(s, (0, 0, 0.55), 0.88, 1.7)
    brilliant(s.k, Matrix.Translation((0, 0, 0.7)), 0.55)


def diamond_roller(s):
    k, g = s.k, s.part("Glow")
    n, rows, c, r = 12, 7, V(0, 0, 1.9), 1.74               # one great faceted ball
    P_ = [[c + V(math.sin(math.pi * i / rows) * math.cos(TAU * (j + 0.5 * (i % 2)) / n) * r, -math.cos(math.pi * i / rows) * r, math.sin(math.pi * i / rows) * math.sin(TAU * (j + 0.5 * (i % 2)) / n) * r) for j in range(n)] for i in range(1, rows)]
    keys = ("d_dia", "d_rose", "d_dia2", "d_lilac", "d_white")
    for i in range(len(P_) - 1):
        for j in range(n):
            a, b = P_[i], P_[i + 1]
            j1 = (j + 1) % n
            if i % 2 == 0:
                f = ([a[j], a[j1], b[j1]], [a[j], b[j1], b[j]])
            else:
                f = ([a[j], a[j1], b[j]], [a[j1], b[j1], b[j]])
            for m, t in enumerate(f):
                _face(k, list(reversed(t)), keys[(i * 2 + j + m) % 5])
    for row, y in ((P_[0], -r), (P_[-1], r)):
        for j in range(n):
            t = [row[j], row[(j + 1) % n], c + V(0, y, 0)]
            _face(k, t if y < 0 else list(reversed(t)), keys[j % 5])
    for y in (-0.62, 0.62):
        q = math.sqrt(1.9 ** 2 - y * y) * 0.985
        k.lathe([(q - 0.16, -0.1), (q, -0.1), (q, 0.1), (q - 0.16, 0.1)], 28, "r_gold", M=Matrix.Translation((0, y, 1.9)) @ X90, closed=True)
    torus(g, Matrix.Translation((0, 0, 1.9)) @ X90, 1.8, 0.09, "r_glow", 28, 5)


def diamond_rail(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.52, 0), (0.52, 0.22), (0.3, 0.42), (0.26, 2.1), (0.46, 2.4), (0.3, 2.45)], 12, "d_white", at=(-4.0, 0, 0))
    k.lathe([(0.36, 0), (0.36, 0.2)], 12, "r_gold", at=(-4.0, 0, 1.2))
    brilliant(k, Matrix.Translation((-4.0, 0, 2.3)), 0.52)
    k.tube([(-3.75, 0, 2.05), (3.75, 0, 2.05)], 0.15, "r_gold", 8)
    k.tube([(-3.75, 0, 0.6), (3.75, 0, 0.6)], 0.13, "r_gold", 8)
    g.tube([(-3.7, 0, 1.78), (3.7, 0, 1.78)], 0.06, "r_glow", 5)
    for i in range(5):
        x = -2.8 + i * 1.4
        for e in (-1, 1):                                   # hearts of gold wire with a gem in each
            k.tube([(x, 0, 0.7), (x + e * 0.42, 0, 1.1), (x + e * 0.4, 0, 1.45), (x + e * 0.18, 0, 1.55), (x, 0, 1.36)], 0.06, "r_gold", 5)
        gem(k, (x, 0, 1.13), 0.22, GEMS[i], "d_white")


def diamond_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.lathe([(2.2, 0), (2.2, 0.5), (1.8, 0.7), (1.8, 1.2)], 8, "d_white", at=(e * 10.8, 0, 0))
        k.lathe([(1.35, 0), (1.05, 9.6)], 8, "d_dia", at=(e * 10.8, 0, 1.2), smooth_sides=False)
        for z in (1.2, 4.2, 7.2, 10.2):
            k.lathe([(1.5 - z * 0.028, 0), (1.62 - z * 0.028, 0.2), (1.5 - z * 0.028, 0.4)], 16, "r_gold", at=(e * 10.8, 0, z), caps=False)
            gem(k, (e * 10.8, -1.62 + z * 0.028, z + 0.2), 0.34, GEMS[int(z) % 5], "d_white")
        k.lathe([(1.1, 0), (1.7, 0.6), (1.7, 1.0)], 12, "r_gold", at=(e * 10.8, 0, 10.8))
        spike(k, (e * 10.8, 0, 11.6), (0, 0, 1), 5.2, 1.15, "d_lilac", 8)
        for a in range(4):
            spike(k, (e * 10.8 + math.cos(a * 1.57 + 0.78) * 1.0, math.sin(a * 1.57 + 0.78) * 1.0, 11.7), (math.cos(a * 1.57 + 0.78) * 0.3, math.sin(a * 1.57 + 0.78) * 0.3, 1), 2.6, 0.5, ("d_rose", "d_mint")[a % 2], 6)
        for i, (x, y, h, key) in enumerate(((13.0, 0.4, 5.6, "d_rose"), (12.4, -1.8, 3.4, "d_dia2"), (9.1, -1.7, 2.6, "d_mint"), (13.6, -1.0, 2.6, "d_sun"))):
            spike(k, (e * x, y, 0), (e * 0.12 * (1 if x > 10 else -1), -0.05, 1), h, 0.22 * h ** 0.8, key, 6)
        wing(k, Matrix.Translation((e * 1.9, -0.2, 17.0)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 2.5, "d_white", "r_gold", 6)
    rainbow(k, (0, 0, 9.0), 10.6, 0.34, ("d_rose", "d_sun", "d_mint", "d_dia2", "d_lilac"), 0, math.radians(20), math.radians(160), 0.34, 26)
    pts = [(math.cos(a) * 10.8, 0, 9.0 + math.sin(a) * 10.8) for a in [math.radians(20 + 5.4 * i) for i in range(27)]]
    g.tube([(x, y - 0.3, z) for x, y, z in pts], 0.1, "r_glow", 5)
    k.box((19.4, 0.8, 0.5), (0, 0, 12.75), "r_gold", 0.08)
    brilliant(k, Matrix.Translation((0, -0.3, 13.9)), 2.3, n=10)
    k.lathe([(0.5, 0), (0.9, 0.5), (0.7, 0.9)], 12, "r_gold", at=(0, -0.3, 13.0))
    sign(s, 11.0, key="d_lilac", frame="r_gold", y=-0.8)


def diamond_decora(s):                                      # the palace
    k, g = s.k, s.part("Glow")
    for i, (r, z) in enumerate(((3.6, 0), (3.1, 0.4), (2.7, 0.8))):
        k.lathe([(r, 0), (r, 0.4)], 12, "d_white" if i % 2 == 0 else "r_gold", at=(0, 0, z))

    def tower(x, y, r, h, key, roof):
        k.lathe([(r * 1.1, 0), (r, 0.3), (r * 0.9, h)], 8, key, at=(x, y, 1.2))
        k.lathe([(r * 0.95, 0), (r * 1.25, r * 0.4), (r * 1.25, r * 0.65)], 12, "r_gold", at=(x, y, 1.2 + h))
        spike(k, (x, y, 1.2 + h + r * 0.6), (0, 0, 1), r * 3.6, r * 0.95, roof, 8)
        g.prism([(x - r * 0.24, 1.2 + h * 0.6), (x + r * 0.24, 1.2 + h * 0.6), (x + r * 0.24, 1.2 + h * 0.76), (x, 1.2 + h * 0.84), (x - r * 0.24, 1.2 + h * 0.76)], y - r * 1.02, y - r * 0.8, "r_glow", axis="Y")
    tower(0, 0.4, 1.35, 5.2, "d_dia", "d_lilac")
    for x, y, r, h, key, roof in ((-2.0, -0.3, 0.72, 3.3, "d_white", "d_rose"), (2.0, -0.3, 0.72, 3.3, "d_white", "d_rose"), (-1.2, 1.7, 0.66, 4.5, "d_dia2", "d_mint"), (1.2, 1.7, 0.66, 4.5, "d_dia2", "d_mint")):
        tower(x, y, r, h, key, roof)
    k.box((3.0, 0.5, 1.7), (0, -1.0, 2.0), "d_white", 0.06)
    for i in range(4):
        k.box((0.5, 0.6, 0.4), (-1.2 + i * 0.8, -1.0, 3.0), "r_gold", 0.05)
    g.prism([(-0.45, 1.2), (0.45, 1.2), (0.45, 2.1), (0, 2.6), (-0.45, 2.1)], -1.32, -1.2, "r_glow", axis="Y")
    for a, key in ((3.7, "d_sun"), (4.3, "d_mint"), (5.1, "d_rose"), (5.7, "d_dia2")):
        gem(k, (math.cos(a) * 3.3, math.sin(a) * 3.3, 1.0), 0.45, key, "d_white", 0.1)


def diamond_decorb(s):                                      # it grows on trees here
    k, g = s.k, s.part("Glow")
    vine(k, [(0, 0, 0), (0.15, 0, 1.0), (-0.05, 0, 2.2)], [0.32, 0.2, 0.15], "r_gold", 9)
    for i in range(4):
        a = i * 1.57 + 0.4
        vine(k, [(0, 0, 0.35), (math.cos(a) * 0.5, math.sin(a) * 0.5, 0.12), (math.cos(a) * 0.85, math.sin(a) * 0.85, 0)], [0.17, 0.12, 0.04], "r_gold", 6)
    for i, (a, L, z, key) in enumerate(((0.2, 1.3, 2.7, "d_rose"), (1.5, 1.1, 3.1, "d_mint"), (2.8, 1.35, 2.6, "d_lilac"), (4.0, 1.15, 3.2, "d_sun"), (5.1, 1.2, 2.5, "d_dia2"))):
        p = V(math.cos(a) * L, math.sin(a) * L * 0.8, z)
        vine(k, [(0, 0, 1.6), (p.x * 0.5, p.y * 0.5, z - 0.45), p], [0.13, 0.1, 0.05], "r_gold", 6)
        gem(k, p + V(0, 0, 0.35), 0.55, key, "d_white", 0.15 * (-1) ** i)
    vine(k, [(-0.05, 0, 2.2), (0, 0, 2.8), (0, 0, 3.5)], [0.14, 0.1, 0.06], "r_gold", 6)
    brilliant(k, Matrix.Translation((0, 0, 3.4)), 0.72)
    spike(g, (1.2, -0.7, 0), (0.25, -0.2, 1), 1.3, 0.24, "r_glow", 6)
    spike(k, (1.6, -0.3, 0), (0.4, 0, 1), 0.95, 0.22, "d_rose", 6)
    spike(k, (-1.2, -0.6, 0), (-0.35, -0.2, 1), 1.15, 0.24, "d_dia2", 6)


# ---------------------------------------------------------------------------------------------------------------------
def pieces(pack):
    out = {}
    for look in PACKS[pack]:
        for piece in RC.PIECES:
            fn = globals().get("%s_%s" % (look.lower(), piece.lower()))
            if fn:                                          # nothing rolls in the orchard
                out["Race_%s_%s" % (look, piece)] = fn
    return out


for pack in PACKS:
    WP.PROPS[pack] = pieces(pack)
RC.PACKS, RC.GLOW, RC.GROUND = PACKS, GLOW, GROUND          # its main() builds and photographs these instead

if __name__ == "__main__":
    RC.main()
