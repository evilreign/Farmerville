"""The rooster race's eight bought courses, as three packs to import: W1Pack_RaceA (wild wood, glacier),
W1Pack_RaceB (volcano, dragon castle, galaxy) and W1Pack_RaceC (cattle trail, main street, gold mine).

    python assets/blender/race_courses.py              # all packs, textures, previews
    python assets/blender/race_courses.py --draft      # quick low-quality run into /tmp/w1draft
Options: --only Wood,Ice (previews of those), --no-preview, --no-build (previews of finished packs)

Every look has the same pieces, so the game (Shared/Training/Models.luau, Models.race) can swap one for another:
    Hurdle   5 wide, about 2 high: you jump it          Roller  a 1.9 radius thing that rolls across, axle along Y
    Bale     4.3 wide, about 4 high: you go round it    Rail    8 studs of fence along X, its post at -4
    Mud      a flat pool, 4.8 x 6                       Arch    21 wide, with a Sign part to write on
    Boost    1.4 wide, 2.8 high, spinning in the air    DecorA  big scenery, DecorB small scenery
Parts called Glow turn into neon in the theme's colour (Shared/Training/RaceThemes.luau).
The pack rules are those of world1_packs.py. The first look, the farm's, is in training.py.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as WP  # noqa: E402
import world1_props as P  # noqa: E402

V, TAU, sol = B.V, math.tau, P.sol
PACKS = {"RaceA": ("Ice", "Wood"), "RaceB": ("Castle", "Lava", "Space"), "RaceC": ("Mine", "Town", "Trail")}
GLOW = {"Trail": (255, 196, 90), "Town": (255, 206, 110), "Mine": (255, 204, 70), "Wood": (170, 255, 130), "Ice": (130, 224, 255), "Lava": (255, 122, 40), "Castle": (140, 255, 120), "Space": (110, 246, 255)}

B.PAINTS.update({
    "r_gold": sol((226, 168, 58), (255, 222, 120), 0.8), "r_white": sol((226, 232, 236), (255, 255, 255), 0.6),
    "r_red": sol((186, 48, 44), (228, 84, 66), 0.8), "r_glow": sol((235, 240, 240), (255, 255, 255)),
    # the west
    "r_plank": ("planks", dict(c0=(150, 110, 78), c1=(196, 152, 108), w=0.6, mode="v", gap=(98, 68, 50))),
    "r_plankh": ("planks", dict(c0=(150, 110, 78), c1=(196, 152, 108), w=0.6, mode="h", gap=(98, 68, 50))),
    "r_front": ("planks", dict(c0=(176, 92, 66), c1=(206, 122, 88), w=0.6, mode="h", gap=(120, 60, 46))),
    "r_front2": ("planks", dict(c0=(108, 142, 140), c1=(142, 176, 168), w=0.6, mode="h", gap=(74, 100, 100))),
    "r_grey": sol((142, 118, 98), (188, 164, 138), 1.4), "r_cactus": sol((66, 128, 74), (122, 178, 96), 1.2),
    "r_flower": sol((226, 82, 130), (255, 142, 176)), "r_mesa": sol((186, 92, 60), (224, 136, 86), 0.8),
    "r_mesa2": sol((214, 146, 96), (244, 190, 134), 0.8), "r_sand": sol((206, 164, 108), (238, 202, 146), 0.8),
    "r_pond": sol((62, 138, 160), (122, 194, 204), 0.6), "r_chili": sol((196, 34, 34), (246, 84, 54), 0.8),
    "r_tumble": sol((158, 122, 72), (208, 172, 110), 1.4), "r_bone": sol((222, 206, 178), (252, 244, 222), 0.8),
    "r_leather": sol((120, 66, 40), (172, 104, 62), 1.0), "r_rockw": sol((116, 98, 88), (170, 148, 130), 0.8),
    # wild wood
    "r_twist": sol((92, 66, 58), (150, 112, 86), 1.4), "r_moss": sol((74, 124, 52), (142, 188, 78), 1.6),
    "r_stem": sol((226, 208, 178), (252, 242, 220), 1.0), "r_cap": sol((184, 44, 60), (232, 84, 82), 0.7),
    "r_violet": sol((112, 66, 156), (168, 112, 208), 0.7), "r_swamp": sol((52, 92, 74), (92, 142, 92), 0.7),
    "r_leaf": sol((52, 116, 66), (110, 180, 84), 1.3), "r_nut": sol((206, 142, 48), (250, 204, 96), 0.8),
    # glacier
    "r_ice": sol((112, 184, 226), (206, 240, 252), 0.6), "r_deepice": sol((64, 132, 196), (134, 196, 234), 0.6),
    "r_snow": sol((222, 236, 248), (255, 255, 255), 0.5), "r_coal": sol((44, 46, 58), (74, 78, 92)),
    "r_carrot": sol((232, 118, 38), (255, 162, 76)), "r_scarf": sol((196, 52, 70), (232, 92, 98), 1.5),
    "r_pine": sol((40, 96, 92), (78, 146, 124), 1.2),
    # volcano
    "r_obsidian": sol((44, 34, 44), (92, 74, 86), 0.7), "r_basalt": sol((66, 54, 60), (122, 102, 104), 0.8),
    "r_ember": sol((190, 60, 28), (250, 140, 50), 0.9), "r_horn": sol((200, 178, 146), (244, 230, 200), 0.7),
    # dragon castle
    "r_stone": ("stone", dict(c0=(128, 122, 140), c1=(186, 180, 192), mortar=(92, 86, 104), scale=0.9)),
    "r_block": sol((132, 126, 146), (188, 182, 196), 0.8), "r_purple": sol((92, 48, 132), (144, 86, 186), 0.7),
    "r_roof": ("tiles", dict(c0=(96, 52, 140), c1=(142, 88, 190), w=0.6, hz=0.5, coord="polar", scallop=True)),
    "r_iron": sol((62, 64, 78), (112, 116, 134), 0.7), "r_slime": sol((66, 150, 52), (140, 214, 80), 0.7),
    "r_barrel": ("planks", dict(c0=(140, 92, 56), c1=(188, 134, 84), w=0.5, mode="y", gap=(84, 54, 38))),
    "r_gem": sol((46, 120, 210), (120, 200, 255)),
    # galaxy
    "r_hull": sol((186, 192, 214), (240, 244, 255), 0.5), "r_dark": sol((34, 28, 66), (68, 56, 118), 0.6),
    "r_moon": sol((132, 124, 164), (196, 188, 222), 0.9), "r_pink": sol((206, 78, 168), (252, 142, 212), 0.6),
    "r_teal": sol((44, 150, 170), (104, 214, 214), 0.6), "r_star": sol((244, 190, 60), (255, 236, 140), 0.8),
    "r_band": sol((236, 150, 92), (255, 206, 142), 0.8),
})


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def ring(n, r, z, wob=0.0, seed=0, c=(0, 0), sy=1.0):
    q = [1 + wob * math.sin(TAU * i / n * 3 + seed) + wob * 0.6 * math.sin(TAU * i / n * 5 + seed * 2) for i in range(n)]
    return [V(c[0] + math.cos(TAU * i / n) * r * q[i], c[1] + math.sin(TAU * i / n) * r * q[i] * sy, z) for i in range(n)]


def along(at, d):
    """A frame at `at` whose Z points along d."""
    return Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()


def smooth(pts, rads, per=4):
    pts, out, r = [Vector(p) for p in pts], [], []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(per):
            t = j / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
            r.append(rads[i] + (rads[i + 1] - rads[i]) * t)
    return out + [pts[-1]], r + [rads[-1]]


def vine(k, pts, rads, key, sides=7, per=4):
    k.tube(*smooth(pts, rads, per), key, sides)


def spike(k, at, d, h, r, key, sides=6, waist=1.12):
    """A crystal, thorn or tooth: widest a little way up, then a point."""
    k.lathe([(r * 0.8, 0), (r * waist, h * 0.28), (r * 0.72, h * 0.72), (0, h)], sides, key, M=along(at, d), rot=0.3)


def cone(k, at, d, h, r, key, sides=8):
    k.lathe([(r, 0), (r * 0.45, h * 0.6), (0, h)], sides, key, M=along(at, d))


def ball(k, at, r, key, sides=12, rows=7, sz=1.0, M=None):
    prof = [(math.sin(math.pi * i / rows) * r, -math.cos(math.pi * i / rows) * r * sz) for i in range(rows + 1)]
    prof[0], prof[-1] = (0, -r * sz), (0, r * sz)
    k.lathe(prof, sides, key, at=at if M is None else (0, 0, 0), M=M)


def puff(k, at, r, key, seed=0, sz=0.85, sides=9, rows=6):
    """A lumpy ball: a clump of leaves or packed snow."""
    rng, rings = random.Random(seed), []
    for i in range(1, rows):
        t = math.pi * i / rows
        rings.append([V(*at) + V(math.sin(t) * math.cos(TAU * (j + i * 0.5) / sides), math.sin(t) * math.sin(TAU * (j + i * 0.5) / sides), -math.cos(t) * sz) * r * rng.uniform(0.9, 1.1) for j in range(sides)])
    k.loft([[p * 0.35 + V(at[0], at[1], at[2] - r * sz) * 0.65 for p in rings[0]]] + rings + [[p * 0.35 + V(at[0], at[1], at[2] + r * sz) * 0.65 for p in rings[-1]]], key)


def torus(k, M, r, t, key, n=20, sides=6, sz=1.0):
    k.tube([M @ V(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r * sz, 0) for i in range(n)], t, key, sides, closed=True)


def shroom(s, at, h, r, cap="r_cap", spots="r_white", lean=0.0, glow=False):
    """A toadstool with a dimpled cap. Its underside, or its spots, can glow."""
    k, (x, y, z) = s.k, at
    top = V(x + lean, y, z + h)
    vine(k, [(x, y, z), (x + lean * 0.2, y, z + h * 0.45), top], [r * 0.36, r * 0.24, r * 0.22], "r_stem", 9)
    k.lathe([(r * 0.24, -r * 0.02), (r * 0.42, 0.0), (r * 0.36, -r * 0.14)], 10, "r_stem", at=top - V(0, 0, r * 0.2), caps=False)
    k.lathe([(0, r * 0.08), (r * 0.94, -r * 0.08), (r * 1.02, r * 0.02), (r * 0.94, r * 0.26), (r * 0.66, r * 0.52), (r * 0.3, r * 0.66), (0, r * 0.7)], 16, cap, at=top)
    d = s.part("Glow") if glow else k
    for i in range(9):
        a, q = i * 2.4, (0.2, 0.5, 0.78)[i % 3]
        zz = 0.7 - 0.62 * q * q
        n = V(math.cos(a) * q * 1.1, math.sin(a) * q * 1.1, 1.0 - q * 0.45)
        ball(d, (0, 0, 0), r * (0.15 if i % 2 else 0.1), "r_glow" if glow else spots, 7, 4, 0.5,
             M=along(top + V(math.cos(a) * q * r, math.sin(a) * q * r, zz * r), n))
    if glow:
        k2 = s.part("Glow")
        k2.lathe([(r * 0.44, 0.0), (r * 0.86, -r * 0.09), (r * 0.8, -r * 0.13), (r * 0.42, -r * 0.05)], 14, "r_glow", at=top, closed=True)


def crystals(s, at, h, r, n, key="r_ice", glow_every=0, spread=0.55, seed=1):
    rng = random.Random(seed)
    spike(s.k, at, (0.05, 0.02, 1), h, r, key)
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.3, 0.3)
        q = rng.uniform(0.35, 0.75)
        k, key2 = (s.part("Glow"), "r_glow") if glow_every and i % glow_every == 0 else (s.k, key if i % 2 else "r_deepice" if key == "r_ice" else key)
        spike(k, V(*at) + V(math.cos(a) * r * 0.9, math.sin(a) * r * 0.9, 0), (math.cos(a) * spread, math.sin(a) * spread, 1), h * q, r * (0.4 + q * 0.4), key2)


def puddle(s, liquid, rim, glow=False, seed=1, wob=0.08):
    k = s.k
    k.loft([ring(26, r, z, wob, seed, sy=1.28) for r, z in ((2.3, 0.0), (2.18, 0.2), (1.95, 0.2), (1.85, 0.06))], rim)
    (s.part("Glow") if glow else k).loft([ring(26, r, z, wob, seed, sy=1.28) for r, z in ((1.96, 0.05), (1.94, 0.12))], "r_glow" if glow else liquid)


def sign(s, z, w=11.0, h=2.4, key="planks_red", frame="timber", y=-0.75):
    s.part("Sign").box((w, 0.3, h), (0, y, z), key, 0.03)
    for zz in (z - h / 2 - 0.16, z + h / 2 + 0.16):
        s.k.box((w + 0.9, 0.5, 0.4), (0, y, zz), frame, 0.08)
    for x in (-w / 2 - 0.2, w / 2 + 0.2):
        s.k.box((0.42, 0.52, h + 0.5), (x, y, z), frame, 0.08)


def rocks(s, key, spots, k=None):
    for x, y, w in spots:
        s.rock((w, w * 0.85, w * 0.62), (x, y, 0), key, kit=k)


# ---------------------------------------------------------------------------------------------------------------------
# Cattle trail
# ---------------------------------------------------------------------------------------------------------------------
def skull(k, at, q=1.0):
    """A longhorn's skull, looking at -Y."""
    x, y, z = at
    k.lathe([(0, -0.95 * q), (0.26 * q, -0.85 * q), (0.3 * q, -0.35 * q), (0.52 * q, 0.2 * q), (0.42 * q, 0.6 * q), (0, 0.7 * q)], 10, "r_bone", M=Matrix.Translation(at) @ Matrix.Diagonal((1, 0.62, 1, 1)))
    for e in (-1, 1):
        ball(k, (x + e * 0.27 * q, y - 0.24 * q, z + 0.12 * q), 0.13 * q, "r_coal", 7, 4)
        vine(k, [(x + e * 0.35 * q, y, z + 0.45 * q), (x + e * 1.1 * q, y, z + 0.5 * q), (x + e * 1.8 * q, y, z + 0.85 * q), (x + e * 2.0 * q, y, z + 1.4 * q)], [0.17 * q, 0.15 * q, 0.1 * q, 0.02 * q], "r_bone", 7)


def saguaro(s, at, h, r, arms=((1, 0.42, 0.9), (-1, 0.58, 0.6)), flowers=True):
    k, (x, y, z) = s.k, at

    def column(pts, r):
        pts, _ = smooth(pts, [r] * len(pts), 4)
        n = 14
        rings = []
        up = V(0, 1, 0)
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = d.cross(up).normalized()
            b = d.cross(a)
            rings.append([p + (a * math.cos(TAU * j / n) + b * math.sin(TAU * j / n)) * r * (1.06 if j % 2 else 0.88) for j in range(n)])
        end, d = pts[-1], (pts[-1] - pts[-2]).normalized()
        for t, q in ((0.35, 0.86), (0.65, 0.55), (0.78, 0.15)):
            rings.append([end + d * r * t + (p - end) * q for p in rings[len(pts) - 1]])
        k.loft(rings, "r_cactus")
        return end + d * r * 0.78
    tops = [column([(x, y, z), (x, y, z + h * 0.5), (x, y, z + h - r * 0.8)], r)]
    for e, at_, up_ in arms:
        L = r * 2.5
        z0 = z + h * at_
        tops.append(column([(x + e * r * 0.5, y, z0), (x + e * L * 0.8, y, z0 + 0.05 * h), (x + e * L, y, z0 + 0.14 * h), (x + e * L, y, z0 + h * 0.14 + up_ * h * 0.3)], r * 0.62))
    if flowers:
        for t in tops:
            for i in range(5):
                a = TAU * i / 5
                ball(k, (t.x + math.cos(a) * r * 0.22, t.y + math.sin(a) * r * 0.22, t.z), r * 0.17, "r_flower", 6, 4)
            ball(k, (t.x, t.y, t.z + r * 0.06), r * 0.12, "r_gold", 6, 4)


def lantern(s, at, q=1.0):
    k, (x, y, z) = s.k, at
    k.lathe([(0.3 * q, 0), (0.3 * q, 0.12 * q), (0.2 * q, 0.16 * q)], 8, "r_iron", at=at)
    s.part("Glow").lathe([(0.2 * q, 0), (0.25 * q, 0.2 * q), (0.17 * q, 0.42 * q)], 8, "r_glow", at=(x, y, z + 0.15 * q))
    k.lathe([(0.3 * q, 0), (0.2 * q, 0.14 * q), (0.08 * q, 0.26 * q), (0, 0.3 * q)], 8, "r_iron", at=(x, y, z + 0.56 * q))


def trail_hurdle(s):
    k = s.k
    for x in (-2.15, 2.15):
        for e in (-1, 1):
            k.tube([(x, e * 0.75, 0), (x, -e * 0.32, 2.05)], [0.17, 0.14], "bark", 7)
    k.tube([(-2.6, 0, 1.44), (2.6, 0, 1.44)], [0.22, 0.19], "bark", 8)
    k.tube([(-2.2, 0.4, 0.75), (2.2, -0.4, 0.8)], [0.13, 0.12], "bark", 7)
    skull(k, (0, -0.32, 1.25), 0.55)


def trail_bale(s):
    saguaro(s, (0, 0, 0), 4.1, 0.6)
    saguaro(s, (1.6, 0.7, 0), 1.5, 0.36, ())
    rocks(s, "r_mesa", ((-1.5, -0.7, 1.2), (1.4, -0.9, 0.9), (-1.2, 0.9, 0.8)))


def trail_mud(s):
    puddle(s, "r_pond", "r_sand", seed=3)
    rocks(s, "r_mesa2", ((-2.0, 1.0, 0.7), (1.9, -1.5, 0.8), (1.5, 2.1, 0.5)))
    for i in range(6):
        x = -1.5 + 0.12 * i
        s.k.tube([(x, -2.0 + 0.1 * (i % 3), 0.1), (x + 0.1 * (i - 3), -2.05, 1.0 + 0.16 * (i % 3))], [0.05, 0.015], "r_cactus", 4)


def trail_boost(s):
    k = s.k
    vine(k, [(0.35, 0, 0.1), (-0.12, 0, 0.7), (-0.22, 0, 1.4), (0.05, 0, 2.05)], [0.03, 0.34, 0.5, 0.4], "r_chili", 12)
    k.lathe([(0.46, -0.08), (0.42, 0.14), (0.14, 0.26), (0, 0.28)], 10, "r_cactus", M=along((0.05, 0, 2.05), (0.35, 0, 1)))
    vine(k, [(0.12, 0, 2.25), (0.22, 0, 2.5), (0.5, 0, 2.72)], [0.1, 0.09, 0.1], "r_cactus", 7)
    torus(s.part("Glow"), Matrix.Translation((-0.05, 0, 1.3)) @ Matrix.Rotation(0.3, 4, "Y"), 0.95, 0.06, "r_glow", 20, 5)


def trail_rail(s):
    k = s.k
    k.tube([(-4.0, 0, 0), (-3.97, 0, 1.6), (-4.03, 0, 2.9)], [0.3, 0.26, 0.24], "bark", 8)
    for z0, z1, r in ((2.3, 2.15, 0.17), (1.3, 1.42, 0.16), (0.55, 0.48, 0.14)):
        k.tube([(-4.1, -0.16, z0), (0, -0.1, (z0 + z1) / 2 + 0.06), (4.1, -0.16, z1)], [r, r * 0.85, r], "r_grey", 7)
    k.lathe([(0.31, 0), (0.33, 0.12), (0.31, 0.26)], 8, "rope", at=(-3.99, 0, 2.1), caps=False)


def trail_arch(s):
    k = s.k
    for e in (-1, 1):
        k.tube([(e * 10.6, 0, 0), (e * 10.5, 0, 6), (e * 10.55, 0, 13.6)], [0.75, 0.62, 0.55], "bark", 10)
        k.tube([(e * 9.0, 0.9, 0), (e * 10.4, 0.1, 6.4)], [0.36, 0.28], "bark", 8)
        for z in (12.3, 11.0):
            k.lathe([(0.66, 0), (0.7, 0.2), (0.66, 0.44)], 10, "rope", at=(e * 10.53, 0, z), caps=False)
        k.tube([(e * 7.0, 0, 12.7), (e * 10.4, 0, 9.4)], 0.28, "bark", 7)
        rocks(s, "r_mesa", ((e * 11.6, -0.9, 1.8), (e * 9.6, -1.1, 1.3), (e * 10.8, 1.3, 1.6)))
        saguaro(s, (e * 12.4, 0.6, 0), 4.4, 0.5, ((e, 0.45, 0.8),))
        k.tube([(e * 9.4, -0.3, 10.4), (e * 8.6, -0.5, 10.6), (e * 8.6, -0.5, 9.9)], 0.07, "r_iron", 5)
        lantern(s, (e * 8.6, -0.5, 8.9), 1.2)
        k.tube([(e * 4.6, -0.55, 12.7), (e * 4.6, -0.75, 11.7)], 0.09, "r_iron", 5)
    k.tube([(-12.2, 0, 12.6), (0, 0, 12.95), (12.2, 0, 12.6)], [0.5, 0.56, 0.5], "bark", 10)
    skull(k, (0, -0.35, 14.4), 1.7)
    sign(s, 10.6, key="r_plankh", frame="bark")


def mesa(s, at, r, h, seed, layers=6):
    k, (x, y, z) = s.k, at
    rng = random.Random(seed)
    z0, q = z, 1.0
    for i in range(layers):
        z1 = z0 + h / layers
        a = ring(16, r * q, z0, 0.09, seed + i * 0.3, (x, y))
        b = ring(16, r * q * rng.uniform(0.93, 1.02), z1, 0.09, seed + i * 0.3, (x, y))
        k.loft([a, b], "r_mesa" if i % 2 == 0 else "r_mesa2", bevel=0.12)
        z0, q = z1 - 0.02, q * rng.uniform(0.84, 0.95) if i < layers - 2 else q * 1.12


def trail_decora(s):
    mesa(s, (-0.4, 0.4, 0), 3.0, 9.6, 2, 7)
    mesa(s, (2.6, -0.9, 0), 1.7, 4.6, 5, 4)
    saguaro(s, (-2.8, -2.4, 0), 3.2, 0.42)
    rocks(s, "r_mesa", ((0.4, -3.0, 1.7), (-3.4, 0.6, 1.5), (2.6, -2.9, 1.0)))


def trail_decorb(s):
    k = s.k
    for x, y, z, r, a in ((0.5, 0, 0.55, 0.62, 0.2), (0.15, 0.1, 1.35, 0.5, -0.5), (1.0, 0.05, 1.4, 0.46, 0.5), (0.95, -0.25, 0.45, 0.45, 0.9), (0.55, 0.05, 2.05, 0.36, 0.0)):    # prickly pear
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Diagonal((0.85, 0.32, 1.1, 1))
        ball(k, (0, 0, 0), r, "r_cactus", 10, 6, 1.0, M)
    for x, z in ((0.0, 1.9), (0.3, 1.95), (1.2, 1.95), (0.55, 2.5), (0.75, 2.4)):
        ball(k, (x, 0, z), 0.12, "r_flower", 6, 4)
    rng = random.Random(4)                                   # and a tumbleweed
    c = V(-1.15, -0.4, 0.8)
    for i in range(16):
        R = Matrix.Translation(c) @ Matrix.Rotation(rng.uniform(0, 6), 4, "Z") @ Matrix.Rotation(rng.uniform(0, 3), 4, "X")
        torus(k, R, 0.78 * rng.uniform(0.7, 1.0), 0.035, "r_tumble", 11, 3, rng.uniform(0.75, 1))
    rocks(s, "r_mesa2", ((-0.2, 0.9, 0.9), (1.6, 0.7, 0.7)))


# ---------------------------------------------------------------------------------------------------------------------
# Main street
# ---------------------------------------------------------------------------------------------------------------------
def barrel(k, M, r=0.85, h=2.0):
    k.lathe([(r * 0.8, 0), (r * 0.96, h * 0.27), (r, h * 0.5), (r * 0.96, h * 0.73), (r * 0.8, h)], 14, "r_plank", M=M)
    for t, q in ((0.12, 0.89), (0.33, 0.99), (0.67, 0.99), (0.88, 0.89)):
        k.lathe([(r * q - 0.02, h * t - 0.07), (r * q + 0.05, h * t - 0.07), (r * q + 0.05, h * t + 0.07), (r * q - 0.02, h * t + 0.07)], 14, "r_iron", M=M, closed=True)


def town_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        k.box((0.42, 0.42, 2.0), (x, 0, 1.0), "r_plank", 0.06)
        k.lathe([(0.3, 0), (0.32, 0.12), (0, 0.32)], 8, "r_red", at=(x, 0, 1.98))
        k.beam((x - math.copysign(0.1, x), 0, 0.7), (x - math.copysign(0.8, x), 0, 1.4), 0.2, 0.2, (0, 1, 0), "r_plank", 0.04)
    k.tube([(-2.5, 0, 1.45), (2.5, 0, 1.45)], 0.19, "bark", 8)
    # A saddle thrown over the bar
    prof = [(-0.75, 0.62), (-0.66, 1.3), (-0.3, 1.66), (0, 1.72), (0.3, 1.66), (0.66, 1.3), (0.75, 0.62)]
    k.loft([[V(x, y * f, z + d) for y, z in prof] + [V(x, y * f * 0.86, z + d - 0.13) for y, z in reversed(prof)] for x, f, d in ((-0.62, 0.9, 0.1), (-0.3, 1.0, 0.02), (0.25, 1.0, 0.02), (0.62, 0.9, 0.16))], "r_leather")
    k.lathe([(0.09, 0), (0.08, 0.2), (0.17, 0.26), (0, 0.32)], 8, "r_leather", at=(-0.5, 0, 1.76))
    for x in (-1.5, 1.5):
        torus(k, Matrix.Translation((x, 0, 1.2)) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Diagonal((1.2, 0.7, 1, 1)), 0.4, 0.06, "rope", 12, 5)


def town_bale(s):
    k = s.k
    barrel(k, Matrix.Translation((-1.05, 0.1, 0)))
    barrel(k, Matrix.Translation((1.05, 0.1, 0)))
    barrel(k, Matrix.Translation((0, 0, 2.02)), 0.82, 1.9)
    k.box((1.1, 1.0, 1.0), (0.15, -1.15, 0.5), "r_plankh", 0.05, rz=0.25)
    k.prism([(-0.5, 3.35), (0.5, 3.35), (0.5, 2.6), (-0.5, 2.6)], -0.92, -0.84, "r_bone", axis="Y")
    for e in (-1, 1):                                        # XX
        for t in (-0.22, 0.22):
            k.beam((t - 0.15, -0.95, 2.97 - 0.2 * e), (t + 0.15, -0.95, 2.97 + 0.2 * e), 0.07, 0.04, (0, -1, 0), "r_coal", 0)


def town_mud(s):
    puddle(s, "r_pond", "r_leather", seed=8)
    k = s.k
    for i, y in enumerate((-0.9, 0.0, 0.9)):
        k.box((3.9, 0.6, 0.12), (0.1 * (i - 1), y * 1.4, 0.22), "r_plankh", 0.03, rz=0.09 * (i - 1))
    k.beam((-1.4, -1.6, 0.17), (-1.3, 1.6, 0.17), 0.3, 0.08, (0, 0, 1), "r_plank", 0.02)
    k.beam((1.4, -1.6, 0.17), (1.3, 1.6, 0.17), 0.3, 0.08, (0, 0, 1), "r_plank", 0.02)


def town_boost(s):
    k = s.k
    n = 18
    pts = [(math.sin(t) * 0.98, 0, 1.35 - math.cos(t) * 1.08) for t in [math.radians(-148 + 296 * i / (n - 1)) for i in range(n)]]
    k.loft([[V(p[0], 0, p[2]) + d * a + V(0, b, 0) for a, b in ((-0.24, -0.15), (0.24, -0.15), (0.24, 0.15), (-0.24, 0.15))]
            for p in pts for d in [(V(p[0], 0, p[2]) - V(0, 0, 1.35)).normalized()]], "r_gold")
    g = s.part("Glow")
    for t in (-105, -70, -35, 0, 35, 70, 105):
        a = math.radians(t)
        ball(g, (math.sin(a) * 0.98, 0, 1.35 - math.cos(a) * 1.08), 0.19, "r_glow", 7, 4)


def town_roller(s):
    k = s.k
    R = Matrix.Rotation(math.pi / 2, 4, "X")
    for y in (-0.95, 0.95):
        M = Matrix.Translation((0, y, 1.9)) @ R
        k.lathe([(1.58, -0.17), (1.82, -0.17), (1.82, 0.17), (1.58, 0.17)], 24, "r_plank", M=M, closed=True)
        k.lathe([(1.82, -0.19), (1.9, -0.19), (1.9, 0.19), (1.82, 0.19)], 24, "r_iron", M=M, closed=True)
        k.lathe([(0.34, -0.26), (0.42, 0), (0.34, 0.26)], 10, "r_red", M=M)
        for i in range(10):
            a = TAU * i / 10
            d = V(math.cos(a), 0, math.sin(a))
            c = V(0, y, 1.9)
            k.tube([c + d * 0.3, c + d * 1.6], [0.11, 0.09], "r_front", 6)
    k.tube([(0, -1.35, 1.9), (0, 1.35, 1.9)], 0.17, "bark", 8)


def town_rail(s):
    k = s.k
    k.lathe([(0.34, 0), (0.34, 0.3), (0.22, 0.42), (0.27, 1.0), (0.2, 1.8), (0.33, 2.1), (0.33, 2.5), (0, 2.56)], 8, "r_white", at=(-4.0, 0, 0))
    lantern(s, (-4.0, 0, 2.5), 0.75)
    k.box((7.6, 0.4, 0.16), (0, 0, 2.2), "r_front", 0.04)
    k.box((7.6, 0.2, 0.16), (0, 0, 0.55), "r_white", 0.03)
    for i in range(4):
        x = -2.85 + i * 1.9
        for e in (-1, 1):
            k.beam((x - 0.86, 0, 1.38 - 0.74 * e), (x + 0.86, 0, 1.38 + 0.74 * e), 0.13, 0.12, (0, 1, 0), "r_white", 0.02)
        if i:
            k.box((0.18, 0.2, 1.6), (x - 0.95, 0, 1.38), "r_white", 0.03)


def shopfront(s, x, w, h, key, y=0.0, depth=2.6, door=True):
    """A narrow building with a tall false front, facing -Y."""
    k, g = s.k, s.part("Glow")
    k.box((w * 0.92, depth, h * 0.72), (x, y + depth / 2, h * 0.36), key, 0.05)
    k.prism([(x - w / 2, 0), (x + w / 2, 0), (x + w / 2, h * 0.84), (x + w * 0.3, h * 0.84), (x + w * 0.3, h * 0.94), (x + w * 0.14, h), (x - w * 0.14, h), (x - w * 0.3, h * 0.94), (x - w * 0.3, h * 0.84), (x - w / 2, h * 0.84)],
            y - 0.3, y, key, axis="Y", bevel=0.04)
    k.box((w + 0.4, 0.7, 0.26), (x, y - 0.2, h * 0.845), "r_white", 0.05)
    k.box((w * 0.66, 0.5, 0.22), (x, y - 0.2, h * 0.945), "r_white", 0.05)
    k.beam((x, y - 0.25, h * 0.53), (x, y - 1.6, h * 0.46), w + 0.3, 0.16, (0, -0.2, 1), "shingle", 0.03)    # awning
    for e in (-1, 1):
        k.box((0.2, 0.2, h * 0.46), (x + e * w * 0.44, y - 1.45, h * 0.23), "r_white", 0.03)
        g.box((w * 0.24, 0.12, h * 0.13), (x + e * w * 0.24, y - 0.33, h * 0.68), "r_glow", 0)
        k.box((w * 0.3, 0.14, 0.14), (x + e * w * 0.24, y - 0.38, h * 0.605), "r_white", 0.02)
        k.box((w * 0.3, 0.14, 0.14), (x + e * w * 0.24, y - 0.38, h * 0.755), "r_white", 0.02)
        k.box((0.08, 0.14, h * 0.15), (x + e * w * 0.24, y - 0.4, h * 0.68), "r_white", 0)
        if door:                                             # swing doors
            k.box((w * 0.17, 0.1, h * 0.17), (x + e * w * 0.095, y - 0.4, h * 0.19), "r_plank", 0.03)
    k.box((w * 0.44, 0.1, h * 0.34), (x, y - 0.32, h * 0.17), "r_coal", 0)
    k.box((w + 0.3, 1.7, 0.24), (x, y - 0.85, 0.12), "deck", 0.04)


def town_arch(s):
    k = s.k
    shopfront(s, -11.4, 4.0, 14.2, "r_front")
    shopfront(s, 11.4, 4.0, 14.2, "r_front2")
    k.box((19.4, 0.6, 0.6), (0, 0.1, 13.0), "timber", 0.08)
    k.box((19.4, 0.5, 0.4), (0, 0.1, 9.3), "timber", 0.06)
    for i in range(12):                                      # bunting
        x = -8.8 + i * 1.6
        k.prism([(x - 0.7, 9.15), (x + 0.7, 9.15), (x, 8.2)], -0.05, 0.05, ("r_red", "r_white", "r_gem")[i % 3], axis="Y")
    for x in (-7.2, 7.2):
        k.beam((x - 1.8, 0.1, 9.5), (x + 1.8, 0.1, 12.8), 0.35, 0.35, (0, 1, 0), "timber", 0.05)
        k.beam((x + 1.8, 0.12, 9.5), (x - 1.8, 0.12, 12.8), 0.35, 0.3, (0, 1, 0), "timber", 0.05)
    star(k, Matrix.Translation((0, -0.1, 14.7)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 1.7, 0.4, "r_gold")
    for i in range(5):
        a = TAU * i / 5
        ball(k, (math.sin(a) * 1.75, -0.1, 14.7 + math.cos(a) * 1.75), 0.24, "r_gold", 8, 5)
    for i in range(8):
        ball(s.part("Glow"), (-7.7 + i * 2.2, -0.35, 13.45), 0.26, "r_glow", 7, 5)
    sign(s, 11.15, key="r_front", frame="r_white", y=-0.5)


def town_decora(s):
    """The town's water tower."""
    k = s.k
    for a in range(4):
        x, y = (1 if a % 2 else -1), (1 if a // 2 else -1)
        k.beam((x * 2.5, y * 2.5, 0), (x * 1.8, y * 1.8, 6.4), 0.5, 0.5, (0, 1, 0), "timber_v", 0.06)
    for z0, z1, q0, q1 in ((0.7, 3.0, 2.42, 2.17), (3.3, 5.8, 2.14, 1.87)):
        for e in (-1, 1):
            for f in (-1, 1):
                k.beam((-q0 * f, e * q0, z0), (q1 * f, e * q1, z1), 0.24, 0.16, (0, 1, 0), "timber", 0.03)
                k.beam((e * q0, -q0 * f, z0), (e * q1, q1 * f, z1), 0.24, 0.16, (1, 0, 0), "timber", 0.03)
    k.lathe([(3.1, 0), (3.1, 0.3)], 16, "deck", at=(0, 0, 6.3))
    k.lathe([(2.5, 0), (2.62, 1.9), (2.5, 3.9)], 18, "r_plank", at=(0, 0, 6.6))
    for z in (0.35, 1.4, 2.5, 3.5):
        k.lathe([(2.55, -0.09), (2.72, -0.09), (2.72, 0.09), (2.55, 0.09)], 18, "r_iron", at=(0, 0, 6.6 + z), closed=True)
    k.lathe([(0, 0.0), (3.1, 0), (1.5, 1.1), (0, 1.9)], 16, "shingle", at=(0, 0, 10.5))
    ball(k, (0, 0, 12.5), 0.24, "r_red", 8, 5)
    vine(k, [(0, -2.5, 7.2), (0, -3.3, 7.1), (0, -3.5, 6.2)], [0.26, 0.24, 0.24], "r_iron", 8)
    for i in range(12):
        k.box((0.9, 0.1, 0.1), (2.75 - i * 0.03, 0, 0.6 + i * 0.52), "r_grey", 0.02)
    for y in (-0.45, 0.45):
        k.tube([(2.85, y, 0), (2.4, y, 6.9)], 0.07, "r_grey", 5)
    barrel(k, Matrix.Translation((-0.6, -1.0, 0)))
    k.box((1.5, 1.3, 1.2), (1.0, -0.8, 0.6), "r_plankh", 0.05, rz=0.3)


def town_decorb(s):
    k = s.k
    k.box((0.36, 0.36, 4.0), (0.6, 0.4, 2.0), "timber_v", 0.05)
    k.beam((0.6, 0.4, 3.7), (-0.5, 0.0, 3.7), 0.2, 0.2, (0, 0, 1), "timber", 0.03)
    k.tube([(-0.45, 0.0, 3.7), (-0.45, 0.0, 3.4)], 0.04, "r_iron", 4)
    lantern(s, (-0.45, 0.0, 2.65), 0.95)
    barrel(k, Matrix.Translation((-0.6, 0.5, 0)), 0.72, 1.7)
    k.box((1.3, 1.1, 1.0), (0.8, -0.6, 0.5), "r_plankh", 0.05, rz=-0.2)
    k.box((0.8, 0.8, 0.7), (0.75, -0.55, 1.35), "r_plankh", 0.05, rz=0.35)
    s.rock((1.2, 0.7, 0.6), (-0.6, -0.8, 0), "burlap")


# ---------------------------------------------------------------------------------------------------------------------
# Gold mine
# ---------------------------------------------------------------------------------------------------------------------
def pickaxe(k, at, a, L=2.6):
    M = Matrix.Translation(at) @ Matrix.Rotation(a, 4, "Y")
    k.tube([M @ V(0, 0, -L / 2), M @ V(0, 0, L / 2)], L * 0.045, "oak", 7)
    k.tube(*smooth([M @ V(-L * 0.42, 0, L * 0.26), M @ V(-L * 0.2, 0, L * 0.42), M @ V(0, 0, L * 0.46), M @ V(L * 0.2, 0, L * 0.42), M @ V(L * 0.42, 0, L * 0.26)], [L * 0.01, L * 0.05, L * 0.07, L * 0.05, L * 0.01]), "r_iron", 6)


def nuggets(k, at, r, n, seed):
    rng = random.Random(seed)
    for i in range(n):
        a, q = rng.uniform(0, TAU), math.sqrt(rng.random())
        w = rng.uniform(0.22, 0.42) * r
        puff(k, (at[0] + math.cos(a) * q * r, at[1] + math.sin(a) * q * r, at[2] + (1 - q * q) * r * 0.5), w, "r_gold", i, 0.8, 6, 4)


def mine_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        k.box((0.5, 0.5, 1.85), (x, 0, 0.92), "timber_v", 0.07)
        rocks(s, "r_rockw", ((x * 1.1, -0.5, 0.8), (x * 0.95, 0.55, 0.7)))
        lantern(s, (x, 0, 1.83), 0.75)
    n = 10
    for i in range(n):                                       # a striped barrier
        x = -2.0 + 4.0 * (i + 0.5) / n
        k.box((4.0 / n + 0.005, 0.24, 0.5), (x, -0.06, 1.35), "r_gold" if i % 2 else "r_coal", 0)
    k.tube([(-2, 0, 0.7), (2, 0, 0.7)], 0.1, "r_iron", 6)


def mine_bale(s):                                           # a cart that jumped the rails
    k = s.k
    k.loft([[V(sx * w, sy * d, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((1.35, 0.8, 0.85), (1.9, 1.15, 2.5))], "r_iron", bevel=0.05)
    for z, w, d in ((2.5, 2.0, 1.25), (1.0, 1.5, 0.95)):
        for e in (-1, 1):
            k.box((w * 2, 0.16, 0.24), (0, e * d, z), "r_grey", 0.03)
            k.box((0.16, d * 2, 0.24), (e * w, 0, z), "r_grey", 0.03)
    for x in (-0.95, 0.95):
        for y in (-0.95, 0.95):
            k.cyl(0.48, 0.16, (x, y - 0.08, 0.48), "r_coal", 12, "Y")
            k.cyl(0.16, 0.26, (x, y - 0.13, 0.48), "r_gold", 8, "Y")
        k.tube([(x, -1, 0.48), (x, 1, 0.48)], 0.1, "r_iron", 6)
    nuggets(k, (0, 0, 2.5), 1.35, 26, 3)
    puff(k, (0.1, 0, 3.2), 0.75, "r_gold", 7, 0.9, 7, 5)
    ball(s.part("Glow"), (-0.55, -0.6, 3.25), 0.16, "r_glow", 6, 4)
    ball(s.part("Glow"), (0.7, -0.5, 3.35), 0.13, "r_glow", 6, 4)


def mine_mud(s):
    puddle(s, "r_pond", "r_rockw", seed=5, wob=0.1)
    g = s.part("Glow")
    for x, y, r in ((-0.8, 0.8, 0.14), (0.5, -0.6, 0.18), (0.9, 1.2, 0.12), (-0.4, -1.4, 0.15), (0.1, 0.3, 0.11), (-1.1, -0.3, 0.1)):
        ball(g, (x, y, 0.13), r, "r_glow", 6, 4, 0.6)
    k = s.k                                                  # someone left their pan
    k.lathe([(0.34, 0.0), (0.62, 0.2), (0.66, 0.2), (0.36, -0.04), (0, -0.04)], 14, "r_iron", M=Matrix.Translation((1.5, -1.7, 0.2)) @ Matrix.Rotation(0.25, 4, "X"))
    rocks(s, "r_rockw", ((-2.0, 1.3, 0.8), (2.0, 0.8, 0.6), (-1.5, -2.1, 0.7)))


def mine_boost(s):
    k, g = s.k, s.part("Glow")
    puff(k, (0, 0, 1.25), 0.72, "r_gold", 3, 1.15, 8, 6)
    puff(k, (0.42, 0.05, 1.75), 0.42, "r_gold", 5, 1.0, 7, 5)
    puff(k, (-0.4, 0, 0.8), 0.4, "r_gold", 9, 1.0, 7, 5)
    for x, z, r in ((0.75, 2.35, 0.3), (-0.8, 1.9, 0.24), (0.75, 0.75, 0.2)):    # twinkles
        for a in range(4):
            d = V(math.cos(a * math.pi / 2), 0, math.sin(a * math.pi / 2))
            cone(g, V(x, -0.1, z), d, r, r * 0.26, "r_glow", 4)


def mine_roller(s):
    k, c = s.k, V(0, 0, 1.9)
    puff(k, c, 1.78, "r_rockw", 12, 1.0, 11, 8)
    for i in range(16):
        z = 1 - 2 * (i + 0.5) / 16
        a, q = i * 2.39996, math.sqrt(1 - z * z)
        d = V(q * math.cos(a), q * math.sin(a), z)
        spike(k, c + d * 1.45, d, 0.42, 0.24, "r_gold" if i % 3 else "r_rockw", 5)


def mine_rail(s):
    k = s.k
    k.box((0.55, 0.55, 2.7), (-4.0, 0, 1.35), "timber_v", 0.08)
    k.lathe([(0.42, 0), (0.42, 0.1), (0.36, 0.2)], 8, "r_iron", at=(-4.0, 0, 1.9), caps=False)
    lantern(s, (-4.0, 0, 2.68), 0.7)
    for z in (0.9, 2.05):                                    # old track for rails, sleepers for pickets
        k.box((7.5, 0.16, 0.14), (0, -0.12, z), "r_iron", 0.02)
        k.box((7.5, 0.3, 0.07), (0, -0.12, z + 0.09), "r_grey", 0.02)
    for i in range(6):
        k.box((0.42, 0.2, 2.0 + 0.16 * ((i * 5) % 3)), (-3.05 + i * 1.22, 0.08, 1.25), "timber_v", 0.05, rz=0.03 * (i % 3 - 1))
    rocks(s, "r_rockw", ((-3.7, -0.5, 0.8), (1.0, 0.4, 0.6)))


def mine_arch(s):
    k = s.k
    for e in (-1, 1):
        k.beam((e * 10.4, 0, 0), (e * 9.9, 0, 13.0), 1.2, 1.2, (0, 1, 0), "timber_v", 0.14)
        k.beam((e * 9.9, -0.1, 9.2), (e * 7.0, -0.1, 12.5), 0.7, 0.7, (0, 1, 0), "timber", 0.1)
        for i, (x, y, w, h) in enumerate(((12.2, 0.4, 4.0, 6.4), (11.7, -1.0, 2.8, 3.0), (13.0, -0.8, 2.6, 4.0), (9.5, 1.2, 2.2, 2.0), (12.4, 0.9, 3.0, 9.0))):
            s.rock((w, w * 0.8, h), (e * x, y, 0), "r_rockw")
        for x, y, z in ((11.4, -1.6, 2.4), (12.5, -1.5, 3.7), (12.0, -1.2, 5.4)):
            puff(k, (e * x, y, z), 0.45, "r_gold", x, 0.8, 7, 5)
        lantern(s, (e * 8.3, -0.6, 9.4), 1.3)
        k.tube([(e * 8.3, -0.6, 10.5), (e * 8.3, -0.3, 11.2)], 0.06, "r_iron", 4)
        crystals_gold(s, (e * 9.3, -1.5, 0), 2.0, 0.34, 4, 5 + e)
        for z in (3.4, 7.0):
            k.box((1.5, 1.5, 0.4), (e * (10.4 - z * 0.038), 0, z), "r_iron", 0.05)
    k.beam((-12.0, 0, 13.3), (12.0, 0, 13.3), 1.3, 1.3, (0, 1, 0), "timber", 0.14)
    k.beam((-11.2, 0.1, 14.3), (11.2, 0.1, 14.3), 1.0, 0.7, (0, 1, 0), "timber", 0.1)
    pickaxe(k, (0, -0.5, 16.0), 0.75, 4.6)
    pickaxe(k, (0, -0.75, 16.0), -0.75, 4.6)
    ball(s.part("Glow"), (0, -1.0, 16.0), 0.5, "r_glow", 10, 6)
    sign(s, 11.3, key="r_plankh", frame="r_iron", y=-0.95)


def crystals_gold(s, at, h, r, n, seed=1):
    rng = random.Random(seed)
    spike(s.part("Glow"), at, (0.05, -0.05, 1), h, r, "r_glow", 6)
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.3, 0.3)
        spike(s.k, V(*at) + V(math.cos(a) * r * 0.9, math.sin(a) * r * 0.9, 0), (math.cos(a) * 0.55, math.sin(a) * 0.55, 1), h * rng.uniform(0.45, 0.75), r * 0.75, "r_gold", 6)


def mine_decora(s):
    """The headframe over the shaft, with its winding wheel."""
    k = s.k
    for e in (-1, 1):
        for y in (-1.3, 1.3):
            k.beam((e * 2.3, y * 1.25, 0), (e * 1.0, y, 9.0), 0.5, 0.5, (0, 1, 0), "timber_v", 0.07)
        for z0, z1 in ((0.8, 3.8), (4.2, 7.0)):
            q0, q1 = 2.3 - 1.3 * z0 / 9, 2.3 - 1.3 * z1 / 9
            k.beam((-e * q0, -1.55, z0), (e * q1, -1.45, z1), 0.26, 0.2, (0, 1, 0), "timber", 0.03)
        k.beam((e * 1.0, -1.7, 9.0), (e * 1.0, 1.7, 9.0), 0.5, 0.45, (0, 0, 1), "timber", 0.06)
    for z in (0.4, 4.0, 7.2):
        q = 2.3 - 1.3 * z / 9 + 0.35
        for y in (-1.5, 1.5):
            k.beam((-q, y, z), (q, y, z), 0.36, 0.3, (0, 1, 0), "timber", 0.05)
    M = Matrix.Translation((0, 0, 9.9)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.lathe([(1.3, -0.14), (1.55, -0.2), (1.55, 0.2), (1.3, 0.14)], 20, "r_iron", M=M, closed=True)
    k.cyl(0.28, 2.6, (0, -1.3, 9.9), "r_iron", 8, "Y")
    for i in range(6):
        a = TAU * i / 6
        k.tube([(0, 0, 9.9), (math.cos(a) * 1.4, 0, 9.9 + math.sin(a) * 1.4)], 0.09, "r_iron", 5)
    k.tube([(1.5, 0, 9.9), (1.5, 0, 6), (1.0, 0, 1.4)], 0.06, "rope", 5)
    k.beam((-2.3, 0, 11.4), (0, 0, 12.4), 3.8, 0.2, (-0.4, 0, 1), "shingle", 0.04)
    k.beam((2.3, 0, 11.4), (0, 0, 12.4), 3.8, 0.2, (0.4, 0, 1), "shingle", 0.04)
    for e in (-1, 1):
        for y in (-1.3, 1.3):
            k.box((0.3, 0.3, 2.7), (e * 1.6, y, 10.3), "timber_v", 0.04)
    k.lathe([(1.7, 0), (1.7, 0.7), (1.3, 0.7), (1.3, 0.1), (0, 0.1)], 10, "drystone", at=(0, 0, 0))
    nuggets(k, (3.0, -1.8, 0.2), 1.1, 14, 5)
    rocks(s, "r_rockw", ((-3.0, -1.7, 2.0), (3.2, 1.2, 2.2), (-2.8, 1.8, 1.6)))
    lantern(s, (0, -1.7, 4.3), 1.2)


def mine_decorb(s):
    k = s.k
    s.rock((2.6, 2.2, 1.9), (-0.4, 0.4, 0), "r_rockw")
    crystals_gold(s, (-0.8, -0.8, 0), 1.7, 0.28, 5, 3)
    for x, y, z in ((-0.2, -0.75, 1.0), (-1.4, -0.1, 0.9), (0.4, -0.3, 1.5)):
        puff(k, (x, y, z), 0.3, "r_gold", x, 0.8, 6, 4)
    k.box((1.2, 0.9, 0.8), (1.2, -0.7, 0.4), "r_plankh", 0.04, rz=-0.2)    # a crate of dynamite
    for i in range(6):
        x, y = 0.95 + (i % 3) * 0.27, -0.85 + (i // 3) * 0.3
        k.lathe([(0.12, 0), (0.12, 0.62)], 7, "r_red", at=(x, y, 0.7))
        k.tube([(x, y, 1.3), (x + 0.05, y, 1.5)], 0.025, "rope", 4)
    pickaxe(k, (1.7, 0.4, 1.0), -0.35, 2.3)


# ---------------------------------------------------------------------------------------------------------------------
# Wild wood
# ---------------------------------------------------------------------------------------------------------------------
def wood_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        e = math.copysign(1, x)
        vine(k, [(x, 0.7, 0), (x, 0.3, 0.8), (x + e * 0.1, 0.45, 1.9)], [0.3, 0.2, 0.09], "r_twist")
        vine(k, [(x, -0.7, 0), (x, -0.3, 0.8), (x + e * 0.1, -0.45, 1.9)], [0.3, 0.2, 0.09], "r_twist")
    vine(k, [(-2.6, 0, 1.4), (-1, 0.05, 1.3), (0.8, -0.05, 1.42), (2.6, 0, 1.36)], [0.36, 0.32, 0.33, 0.3], "r_twist", 9)
    for x, w in ((-1.6, 0.9), (0.1, 1.2), (1.6, 0.8)):
        ball(k, (x, 0, 1.5), w * 0.42, "r_moss", 9, 5, 0.75)
    shroom(s, (-0.7, 0, 1.55), 0.45, 0.32, glow=True)
    shroom(s, (0.95, -0.05, 1.6), 0.35, 0.26, "r_violet", glow=True)


def wood_bale(s):
    shroom(s, (0, 0, 0), 2.7, 2.1)
    shroom(s, (-1.55, -0.75, 0), 1.0, 0.72, "r_violet")
    shroom(s, (1.6, -0.6, 0), 0.75, 0.6, glow=True)
    for i in range(7):
        a = i * 0.9
        ball(s.k, (math.cos(a) * 1.0, math.sin(a) * 0.9, 0.05), 0.42, "r_moss", 8, 4, 0.7)


def wood_mud(s):
    puddle(s, "r_swamp", "r_moss", seed=2)
    k = s.k
    for x, y, r in ((-0.8, 0.9, 0.62), (0.75, -0.9, 0.72), (0.6, 1.3, 0.42)):    # lily pads with a bite out
        k.prism([(x, y)] + [(x + math.cos(a) * r, y + math.sin(a) * r) for a in [0.5 + i * 0.45 for i in range(13)]], 0.13, 0.19, "r_leaf", axis="X",
                M=Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    g = s.part("Glow")
    for x, y, r in ((-0.5, -0.5, 0.26), (0.1, 0.2, 0.17), (-1.0, -1.3, 0.2), (1.1, 0.3, 0.15)):
        ball(g, (x, y, 0.16), r, "r_glow", 9, 5)


def wood_boost(s):
    k = s.k
    k.lathe([(0, 0), (0.12, 0.12), (0.46, 0.5), (0.64, 1.05), (0.64, 1.6)], 14, "r_nut")
    k.lathe([(0.6, 1.5), (0.78, 1.55), (0.8, 1.78), (0.62, 2.08), (0.3, 2.26), (0, 2.3)], 14, "r_twist")
    vine(k, [(0, 0, 2.2), (0.04, 0, 2.5), (0.2, 0, 2.75)], [0.13, 0.1, 0.12], "r_twist")
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.52)), 0.72, 0.07, "r_glow", 16, 5)


def wood_roller(s):                                         # a slice of a fallen giant
    k, M = s.k, Matrix.Translation((0, 0, 1.9)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.lathe([(1.7, -1.5), (1.84, -1.1), (1.76, 0), (1.86, 1.1), (1.7, 1.5)], 16, "r_twist", M=M)
    for y in (-1.5, 1.5):
        e = math.copysign(1, y)
        k.lathe([(1.62, 0), (1.62, 0.05), (0, 0.08)], 16, "endgrain", M=Matrix.Translation((0, y, 1.9)) @ Matrix.Rotation(-e * math.pi / 2, 4, "X"))
        for q in (0.5, 1.0, 1.4):
            torus(k, Matrix.Translation((0, y + e * 0.07, 1.9)) @ Matrix.Rotation(math.pi / 2, 4, "X"), q, 0.035, "r_twist", 16, 3)
    for i in range(7):
        a = i * 0.9
        ball(k, (math.cos(a) * 1.62, -1.0 + (i * 0.7) % 2.0, 1.9 + math.sin(a) * 1.62), 0.32, "r_moss", 8, 5)
    for a, y in ((0.7, -0.5), (2.6, 0.4), (4.6, -0.2)):
        ball(s.part("Glow"), (math.cos(a) * 1.72, y, 1.9 + math.sin(a) * 1.72), 0.17, "r_glow", 7, 4)


def wood_rail(s):
    k = s.k
    vine(k, [(-4.0, 0, 0), (-4.12, 0.05, 1.0), (-3.92, -0.05, 2.0), (-4.05, 0, 3.0)], [0.42, 0.28, 0.24, 0.1], "r_twist", 8)
    for z, q, r in ((1.1, 1, 0.17), (2.15, -1, 0.14)):
        vine(k, [(-4.05, -0.05, z), (-2, -0.12 * q, z + 0.28 * q), (0, 0.1 * q, z - 0.2 * q), (2, -0.12, z + 0.24 * q), (4.0, -0.05, z)], [r * 1.25, r, r, r, r * 1.2], "r_twist", 6)
    for i, x in enumerate((-2.9, -1.0, 0.8, 2.6)):
        z = 2.2 if i % 2 else 1.15
        d = V(0.3, -0.7 if i % 2 else 0.7, 0.6)
        k.loft([[V(x, 0, z) + d * t + V(w, 0, 0), V(x, 0, z + 0.07 * (1 - t)) + d * t, V(x, 0, z) + d * t - V(w, 0, 0), V(x, 0, z - 0.04) + d * t] for t, w in ((0, 0.05), (0.45, 0.24), (0.95, 0.03))], "r_leaf")
    g = s.part("Glow")
    for x, z in ((-4.05, 3.08), (-1.4, 1.98), (1.7, 0.92)):
        ball(g, (x, -0.05, z), 0.2 if x < -3 else 0.14, "r_glow", 8, 5)


def wood_arch(s):
    k = s.k
    for e in (-1, 1):                                       # two old trees leaning together
        for j, (ox, oy, tw) in enumerate(((0, 0, 0.0), (0.5, 0.4, 0.6), (-0.4, 0.35, -0.5))):
            vine(k, [(e * 10.6 + ox * 1.6, oy * 1.8, 0), (e * 10.2 + ox * 0.6, oy + 0.2 * tw, 3.5), (e * 10.4 - ox * 0.6, -oy * 0.7, 7.4), (e * 9.0 + ox * 0.4, oy, 11.0), (e * 5.0, -oy * 0.5, 13.3 + tw * 0.5), (0, oy * 0.6, 13.9 + tw * 0.4)],
                 [0.85, 0.6, 0.52, 0.48, 0.36, 0.26], "r_twist", 8, 5)
        for a in range(5):
            vine(k, [(e * 10.5 + math.cos(a * 1.26) * 0.5, math.sin(a * 1.26) * 0.5, 1.2), (e * 10.5 + math.cos(a * 1.26) * 1.4, math.sin(a * 1.26) * 1.4, 0.3), (e * 10.5 + math.cos(a * 1.26) * 2.0, math.sin(a * 1.26) * 1.9, 0)], [0.42, 0.28, 0.08], "r_twist", 6)
        for x, z, r in ((10.4, 12.0, 1.9), (8.4, 13.6, 2.2), (6.0, 14.8, 1.9), (3.4, 15.0, 1.6), (11.6, 10.6, 1.3)):
            puff(k, (e * x, 0.2, z), r, "r_leaf" if int(x) % 2 else "r_moss", x)
            puff(k, (e * (x + 0.7), -0.9, z - r * 0.35), r * 0.6, "r_moss" if int(x) % 2 else "r_leaf", x + 1, sides=8, rows=5)
        shroom(s, (e * 11.4, -1.2, 0), 1.3, 0.8, "r_violet", glow=True)
        shroom(s, (e * 9.4, -1.0, 0), 0.7, 0.5, glow=True)
        g = s.part("Glow")
        for x, L in ((9.0, 1.7), (7.2, 1.2)):               # lantern fruit on threads
            k.tube([(e * x, -0.3, 13.0), (e * x, -0.3, 13.0 - L - 1.3)], 0.05, "r_moss", 4)
            ball(g, (e * x, -0.3, 11.4 - L), 0.42, "r_glow", 9, 6, 1.2)
    for x, r in ((-1.3, 1.25), (0.2, 1.6), (1.6, 1.2)):
        puff(k, (x, 0.2, 14.9), r, "r_leaf" if x > 0 and r > 1.3 else "r_moss", x)
    for x in (-4.6, 4.6):
        k.tube([(x, -0.6, 12.4), (x, -0.3, 13.6)], 0.12, "r_moss", 5)
    sign(s, 11.0, key="oak", frame="r_twist")


def wood_decora(s):
    k = s.k
    shroom(s, (0, 0, 0), 7.2, 3.9, "r_violet", glow=True)
    shroom(s, (-2.3, -1.0, 0), 3.4, 1.6, glow=True)
    shroom(s, (2.2, -1.2, 0), 2.1, 1.2, "r_cap")
    for i in range(8):
        a = i * 0.8
        s.rock((1.4, 1.2, 0.7), (math.cos(a) * 1.7, math.sin(a) * 1.5, 0), "r_moss" if i % 2 else "r_leaf")


def wood_decorb(s):
    k = s.k
    for i in range(6):                                      # curled fiddleheads
        a, L = i * 1.05, 2.0 + 0.5 * (i % 3)
        d = V(math.cos(a), math.sin(a), 0)
        pts = [d * 0.2, d * 0.6 + V(0, 0, L * 0.55), d * 1.0 + V(0, 0, L)]
        for j in range(8):
            t, r = j * 0.75, 0.42 * (1 - j / 9)
            pts.append(d * (1.38 - math.cos(t) * r) + V(0, 0, L + math.sin(t) * r))
        vine(k, pts, [0.2, 0.16, 0.13] + [0.12 - j * 0.008 for j in range(8)], "r_leaf" if i % 2 else "r_moss", 6, 2)
    shroom(s, (0.1, -0.3, 0), 1.0, 0.6, glow=True)
    s.rock((1.8, 1.5, 0.6), (0, 0, 0), "r_moss")


# ---------------------------------------------------------------------------------------------------------------------
# Glacier
# ---------------------------------------------------------------------------------------------------------------------
def ice_hurdle(s):
    k = s.k
    for x in (-2.15, 2.15):
        crystals(s, (x, 0, 0), 2.3, 0.36, 5, glow_every=5, seed=int(x * 10) + 40)
    k.box((4.2, 0.5, 0.5), (0, 0, 1.4), "r_ice", 0.1)
    k.box((4.1, 0.56, 0.16), (0, 0, 1.69), "r_snow", 0.07)
    for i in range(8):
        cone(k, (-1.6 + i * 0.46, 0, 1.2), (0, 0, -1), 0.3 + 0.25 * ((i * 7) % 3), 0.11, "r_ice", 6)


def ice_bale(s):                                            # a snowman who isn't moving
    k = s.k
    ball(k, (0, 0, 1.0), 1.5, "r_snow", 16, 8, 0.85)
    ball(k, (0, 0, 2.55), 1.0, "r_snow", 14, 7, 0.9)
    ball(k, (0, 0, 3.7), 0.72, "r_snow", 14, 7)
    cone(k, (0, -0.62, 3.7), (0.08, -1, -0.05), 0.8, 0.15, "r_carrot")
    for x, z in ((-0.26, 3.92), (0.26, 3.92)):
        ball(k, (x, -0.63, z), 0.11, "r_coal", 7, 4)
    for i in range(5):
        t = (i - 2) * 0.3
        ball(k, (math.sin(t) * 0.46, -0.6, 3.47 + 0.24 * t * t), 0.06, "r_coal", 6, 3)
    for z in (2.2, 2.7):
        ball(k, (0, -0.95, z), 0.12, "r_coal", 7, 4)
    torus(k, Matrix.Translation((0, 0, 3.2)), 0.66, 0.2, "r_scarf", 16, 7)
    k.beam((0.4, -0.7, 3.15), (0.62, -1.02, 2.2), 0.38, 0.14, (0, -1, 0), "r_scarf", 0.04)
    k.lathe([(0.86, 0), (0.86, 0.1), (0.52, 0.1), (0.56, 0.75), (0, 0.76)], 14, "r_coal", M=Matrix.Translation((0, 0.05, 4.25)) @ Matrix.Rotation(-0.12, 4, "Y"))
    for e in (-1, 1):
        vine(k, [(e * 0.8, 0, 2.7), (e * 1.4, -0.1, 3.0), (e * 2.05, -0.15, 3.4)], [0.1, 0.08, 0.05], "bark", 5)
        k.tube([(e * 1.6, -0.12, 3.1), (e * 1.95, -0.3, 3.0)], [0.05, 0.03], "bark", 4)
    crystals(s, (-1.7, -0.3, 0), 1.3, 0.26, 4, seed=3)
    crystals(s, (1.75, 0.2, 0), 1.0, 0.24, 4, glow_every=4, seed=5)


def ice_mud(s):
    puddle(s, "r_deepice", "r_snow", seed=4, wob=0.1)
    k = s.k
    for x, y, r, a in ((-0.7, 0.8, 0.7, 0.2), (0.8, -0.7, 0.8, 1.0), (0.5, 1.4, 0.45, 2.0), (-0.8, -1.3, 0.5, 0.6)):   # floes
        k.lathe([(r, 0.0), (r * 0.94, 0.13), (0, 0.14)], 5, "r_snow", at=(x, y, 0.1), rot=a)


def flake(k, z, r, t, key):
    for i in range(6):
        a = TAU * i / 6 + math.pi / 6
        d = V(math.cos(a), 0, math.sin(a))
        n = V(-math.sin(a), 0, math.cos(a))
        c = V(0, 0, z)
        k.beam(c, c + d * r, 0.2, t, (0, 1, 0), key, 0.03)
        for q, L in ((0.5, 0.42), (0.78, 0.26)):
            for e in (-1, 1):
                k.beam(c + d * r * q, c + d * (r * q + L * 0.7) + n * L * e, 0.14, t * 0.9, (0, 1, 0), key, 0.02)


def ice_boost(s):
    flake(s.part("Glow"), 1.4, 1.4, 0.2, "r_glow")
    s.k.lathe([(0.0, -0.24), (0.36, -0.12), (0.36, 0.12), (0, 0.24)], 6, "r_gold", M=Matrix.Translation((0, 0, 1.4)) @ Matrix.Rotation(math.pi / 2, 4, "X"))


def ice_roller(s):
    k, c = s.k, V(0, 0, 1.9)
    puff(k, (0, 0, 1.9), 1.8, "r_snow", 4, 1.0, 14, 9)
    for a, y, key in ((0.6, -0.9, "bark"), (2.4, -0.7, "bark"), (4.3, -0.8, "bark")):    # picked things up on its way
        d = V(math.cos(a), y, math.sin(a)).normalized()
        k.tube([c + d * 1.5, c + d * 2.05 + V(0, -0.1, 0.05)], [0.1, 0.05], key, 5)
    cone(k, c + V(-0.5, -1.55, 0.6), (-0.3, -1, 0.35), 0.8, 0.17, "r_carrot")
    d = V(0.5, -1, -0.2).normalized()
    k.lathe([(0.62, 0), (0.62, 0.08), (0.36, 0.08), (0.4, 0.5), (0, 0.5)], 12, "r_coal", M=along(c + d * 1.66, d))


def ice_rail(s):
    k = s.k
    k.box((0.6, 0.6, 2.4), (-4.0, 0, 1.2), "r_ice", 0.1)
    k.lathe([(0.5, 0), (0.54, 0.16), (0.3, 0.42), (0, 0.5)], 10, "r_snow", at=(-4.0, 0, 2.36))
    for z in (1.0, 2.0):
        k.box((7.5, 0.26, 0.3), (0, 0, z), "r_deepice", 0.06)
        k.box((7.5, 0.36, 0.12), (0, 0, z + 0.2), "r_snow", 0.05)
    for i in range(9):
        cone(k, (-3.3 + i * 0.82, 0, 1.88), (0, 0, -1), 0.3 + 0.2 * ((i * 5) % 3), 0.1, "r_ice", 5)
    spike(s.part("Glow"), (-4.0, -0.3, 0.7), (0, -0.2, 1), 1.1, 0.13, "r_glow", 5)


def ice_arch(s):
    k = s.k
    for e in (-1, 1):
        for i, (dx, dy, h, r, lean) in enumerate(((0, 0, 13.6, 1.05, -0.03), (1.2, 0.5, 9.5, 0.75, 0.08), (-1.0, 0.7, 7.6, 0.6, -0.06), (0.5, -1.0, 5.4, 0.55, 0.05), (1.9, -0.2, 5.0, 0.5, 0.18))):
            spike(k, (e * (10.6 + dx * 0.8), dy, 0), (e * lean, 0, 1), h, r, "r_ice" if i % 2 == 0 else "r_deepice", 7)
        spike(s.part("Glow"), (e * 9.8, -0.9, 0), (e * -0.1, -0.1, 1), 4.2, 0.36, "r_glow", 6)
        s.rock((4.6, 3.6, 0.9), (e * 10.8, 0, 0), "r_snow")
    pts = [(x, 0, 12.6 + 1.3 * math.cos(x / 10.6 * math.pi / 2)) for x in [-10.6 + i * 2.12 for i in range(11)]]
    k.tube(pts, 0.75, "r_ice", 6)
    k.tube([(x, y, z + 0.62) for x, y, z in pts], 0.5, "r_snow", 7)
    for i in range(20):
        x = -9.3 + i * 0.98
        z = 12.6 + 1.3 * math.cos(x / 10.6 * math.pi / 2) - 0.55
        if abs(x) > 6.4:
            cone(k, (x, 0, z), (0, 0, -1), 1.0 + 0.7 * ((i * 7) % 3), 0.24, "r_ice", 6)
    flake(s.part("Glow"), 16.6, 1.9, 0.26, "r_glow")
    spike(k, (0, 0, 13.6), (0, 0, 1), 2.4, 0.55, "r_ice", 6)
    k.lathe([(0, -0.34), (0.5, -0.18), (0.5, 0.18), (0, 0.34)], 6, "r_gold", M=Matrix.Translation((0, 0, 16.6)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    sign(s, 11.2, key="r_deepice", frame="r_snow")


def ice_decora(s):
    crystals(s, (0, 0, 0), 11.5, 1.35, 8, glow_every=4, spread=0.42, seed=8)
    crystals(s, (-1.8, -1.6, 0), 4.0, 0.6, 5, glow_every=5, seed=9)
    s.rock((7.4, 6.2, 1.1), (0, 0, 0), "r_snow")
    s.rock((2.4, 2.0, 1.3), (2.4, -1.9, 0), "r_snow")


def ice_decorb(s):
    k = s.k
    k.cyl(0.32, 0.9, (0, 0, 0), "bark", 8)
    for i, (z, r, h) in enumerate(((0.7, 1.7, 1.7), (1.8, 1.35, 1.5), (2.8, 0.95, 1.5))):
        k.lathe([(0, 0.25), (r, 0), (r * 0.5, h * 0.55), (0, h)], 9, "r_pine", at=(0, 0, z), rot=i * 0.4)
        k.lathe([(r * 0.86, 0.17), (r * 0.8, 0.34), (r * 0.42, h * 0.66), (0, h * 1.04)], 9, "r_snow", at=(0, 0, z + 0.05), rot=i * 0.4, caps=False)
    s.rock((2.6, 2.3, 0.5), (0, 0, 0), "r_snow")


# ---------------------------------------------------------------------------------------------------------------------
# Volcano
# ---------------------------------------------------------------------------------------------------------------------
def lava_hurdle(s):
    k = s.k
    for x in (-2.2, 2.2):
        spike(k, (x, 0, 0), (x * 0.06, 0, 1), 2.6, 0.42, "r_obsidian", 5)
        spike(k, (x * 1.08, 0.5, 0), (x * 0.1, 0.4, 1), 1.4, 0.3, "r_basalt", 5)
        spike(k, (x * 1.02, -0.5, 0), (x * 0.08, -0.4, 1), 1.2, 0.3, "r_basalt", 5)
    vine(s.part("Glow"), [(-2.1, 0, 1.5), (-0.7, 0, 1.36), (0.8, 0, 1.36), (2.1, 0, 1.5)], [0.2, 0.17, 0.17, 0.2], "r_glow", 7)
    for i in range(6):                                      # cooled links round the molten bar
        x = -1.7 + i * 0.68
        torus(k, Matrix.Translation((x, 0, 1.36 + 0.022 * x * x)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 0.26, 0.09, "r_obsidian", 8, 5)


def volcano(s, h, r, seed, drips=6):
    k, g, n = s.k, s.part("Glow"), 22
    prof = [(1.0, 0.0), (0.78, 0.22), (0.56, 0.5), (0.4, 0.78), (0.33, 1.0), (0.24, 0.98), (0.2, 0.86)]
    k.loft([ring(n, r * q, h * z, 0.07 if z < 0.95 else 0.05, seed) for q, z in prof], "r_basalt")
    g.lathe([(r * 0.26, 0), (r * 0.24, h * 0.05), (0, h * 0.07)], 12, "r_glow", at=(0, 0, h * 0.87))
    for i in range(drips):
        a = TAU * i / drips + 0.25
        L = (0.35, 0.75, 0.55)[i % 3]
        pts, rad = [], []
        for j in range(7):
            t = j / 6
            z = 0.99 - t * L
            q = next(q0 + (q1 - q0) * (z0 - z) / (z0 - z1) for (q0, z0), (q1, z1) in zip(prof[4::-1], prof[3::-1]) if z1 <= z <= z0) if z < 1 else 0.33
            w = 1 + 0.07 * math.sin(a * 3 + seed) + 0.042 * math.sin(a * 5 + seed * 2)
            b = a + 0.1 * math.sin(t * 5 + i)
            pts.append((math.cos(b) * r * q * w, math.sin(b) * r * q * w, h * z))
            rad.append(r * (0.055 + 0.025 * t))
        g.tube(pts, rad, "r_glow", 6)
        ball(g, pts[-1], r * 0.1, "r_glow", 7, 4)


def lava_bale(s):
    volcano(s, 3.5, 2.1, 1.0, 6)
    g = s.part("Glow")
    for x, y, z, r in ((0.0, 0, 3.9, 0.34), (-0.5, 0.1, 4.3, 0.2), (0.45, -0.1, 4.5, 0.24), (0.1, 0, 4.9, 0.13)):
        ball(g, (x, y, z), r, "r_glow", 7, 5)
    rocks(s, "r_obsidian", ((-1.8, -1.2, 0.8), (1.8, -1.1, 0.7), (1.4, 1.4, 0.9)))


def lava_mud(s):
    puddle(s, None, "r_basalt", True, seed=6, wob=0.1)
    k = s.k
    for x, y, r, a in ((-0.7, 0.9, 0.6, 0.3), (0.8, -0.8, 0.7, 1.2), (0.3, 1.5, 0.36, 2.0), (-0.9, -1.2, 0.42, 0.7), (0.0, 0.1, 0.36, 1.7)):
        k.lathe([(r, 0.0), (r * 0.88, 0.12), (0, 0.13)], 6, "r_obsidian", at=(x, y, 0.08), rot=a)
    for i in range(8):
        a = i * 0.785 + 0.2
        s.rock((0.7, 0.55, 0.45), (math.cos(a) * 2.15, math.sin(a) * 2.75, 0), "r_obsidian")


def flame(k, at, h, r, key, seed=0):
    x, y, z = at
    rings = []
    for i in range(8):
        t = i / 7
        q = math.sin(min(1, t * 1.25 + 0.16) * math.pi * 0.86) ** 0.9 * (1 - t) ** 0.35 if t < 1 else 0.02
        off = math.sin(t * 4 + seed) * r * 0.32 * t
        rings.append([V(x + off + math.cos(TAU * j / 9) * r * q, y + math.sin(TAU * j / 9) * r * q, z + h * t) for j in range(9)])
    k.loft(rings, key)


def lava_boost(s):
    g = s.part("Glow")
    flame(g, (0, 0, 0.1), 2.7, 0.82, "r_glow", 0.4)
    flame(g, (-0.5, 0, 0.3), 1.6, 0.42, "r_glow", 2.6)
    flame(g, (0.5, 0.05, 0.3), 1.8, 0.42, "r_glow", 0.2)
    k = s.k
    k.lathe([(0, 0), (0.7, 0.16), (0.86, 0.5), (0.74, 0.56), (0.6, 0.3), (0, 0.24)], 12, "r_gold")
    for i in range(6):
        a = TAU * i / 6
        spike(k, (math.cos(a) * 0.78, math.sin(a) * 0.78, 0.4), (math.cos(a) * 0.5, math.sin(a) * 0.5, 1), 0.6, 0.12, "r_gold", 5)


def lava_roller(s):
    k, g, c, rng = s.k, s.part("Glow"), V(0, 0, 1.9), random.Random(5)
    ball(g, (0, 0, 1.9), 1.66, "r_glow", 14, 8)
    pts = []                                                # plates of crust over a molten heart
    for i in range(30):
        z = 1 - 2 * (i + 0.5) / 30
        a = i * 2.39996
        q = math.sqrt(1 - z * z)
        pts.append(V(q * math.cos(a), q * math.sin(a), z))
    for i, d in enumerate(pts):
        r = 0.6 + 0.1 * rng.random()
        k.lathe([(r, -0.12), (r * 0.94, 0.12), (r * 0.6, 0.25), (0, 0.3)], 5, "r_obsidian" if i % 3 else "r_basalt", M=along(c + d * 1.56, d), rot=rng.uniform(0, 6))


def lava_rail(s):
    k = s.k
    spike(k, (-4.0, 0, 0), (0.05, 0, 1), 3.1, 0.42, "r_obsidian", 5)
    spike(k, (-3.75, -0.35, 0), (0.25, -0.35, 1), 1.3, 0.26, "r_basalt", 5)
    spike(k, (-4.3, 0.3, 0), (-0.25, 0.3, 1), 1.5, 0.26, "r_basalt", 5)
    for z0, sag in ((2.2, 0.55), (1.3, 0.4)):               # chain
        n = 11
        for i in range(n):
            t = i / (n - 1) * 2 - 1
            p = V(t * 3.85, 0, z0 - sag * (1 - t * t))
            d = V(1, 0, sag * 2 * t / 3.85)
            M = along(p, d) @ Matrix.Rotation(math.pi / 2 * (i % 2), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
            torus(k, M, 0.42, 0.095, "r_iron", 7, 4, 0.55)
    g = s.part("Glow")
    ball(g, (-3.86, 0, 3.1), 0.26, "r_glow", 7, 5)
    vine(g, [(-4.05, -0.42, 0.3), (-3.98, -0.44, 1.0), (-4.02, -0.34, 1.9)], [0.09, 0.07, 0.03], "r_glow", 5)


def horn(k, pts, r, key="r_horn"):
    n = len(pts)
    vine(k, pts, [r * (1 - 0.94 * i / (n - 1)) for i in range(n)], key, 9, 5)


def lava_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        for i, (dx, dy, h, r) in enumerate(((0, 0, 12.6, 1.35), (1.4, 0.4, 8.0, 0.95), (-1.0, 0.8, 6.0, 0.8), (0.4, -1.1, 4.4, 0.75), (2.3, -0.4, 4.0, 0.6))):
            spike(k, (e * (10.7 + dx * 0.7), dy, 0), (e * (0.02 + dx * 0.04), 0, 1), h, r, "r_obsidian" if i % 2 == 0 else "r_basalt", 6)
        vine(g, [(e * 10.2, -1.28, 7.5), (e * 10.5, -1.45, 5.0), (e * 10.1, -1.6, 2.6), (e * 10.4, -2.0, 0.1)], [0.1, 0.2, 0.24, 0.42], "r_glow", 6)
        horn(k, [(e * 1.2, 0, 15.2), (e * 4.0, 0, 14.6), (e * 6.8, 0, 15.2), (e * 8.4, 0, 17.2), (e * 7.9, 0, 19.6)], 0.95)    # great horns
        rocks(s, "r_basalt", ((e * 12.6, -1.0, 1.9), (e * 9.2, 1.2, 1.5)))
    k.tube([(x, 0, 12.7 + 0.9 * math.cos(x / 10.8 * math.pi / 2)) for x in [-10.8 + i * 1.8 for i in range(13)]], [0.85 + 0.16 * math.sin(i * 2.1) for i in range(13)], "r_obsidian", 7)
    for x, L in ((-8.6, 2.0), (-7.4, 1.0), (7.3, 1.6), (8.7, 0.9)):    # lava dripping off the beam
        z = 12.7 + 0.9 * math.cos(x / 10.8 * math.pi / 2) - 0.7
        g.tube([(x, -0.2, z + 0.3), (x, -0.2, z - L * 0.6), (x, -0.2, z - L)], [0.26, 0.14, 0.2], "r_glow", 7)
    # A dragon's skull in the middle
    k.lathe([(0.0, -1.5), (0.9, -1.3), (1.2, -0.2), (1.75, 0.9), (1.5, 1.9), (0.6, 2.4), (0, 2.45)], 12, "r_horn", M=Matrix.Translation((0, -0.4, 14.6)) @ Matrix.Diagonal((1.25, 0.8, 1, 1)))
    for e in (-1, 1):
        ball(g, (e * 0.82, -1.36, 15.4), 0.42, "r_glow", 9, 5)
        ball(k, (e * 0.3, -1.24, 13.6), 0.15, "r_coal", 7, 4)
        horn(k, [(e * 1.2, -0.2, 16.4), (e * 2.0, 0, 17.4), (e * 1.9, 0, 18.6)], 0.36, "r_obsidian")
    sign(s, 11.1, key="r_ember", frame="r_obsidian", y=-1.0)


def lava_decora(s):
    volcano(s, 9.5, 4.4, 2.2, 8)
    g = s.part("Glow")
    flame(g, (0, 0, 8.6), 3.0, 1.1, "r_glow", 1.0)
    rocks(s, "r_obsidian", ((-3.8, -1.8, 1.7), (3.6, -2.2, 1.9), (2.4, 3.2, 1.6)))


def lava_decorb(s):
    k = s.k
    for i, (x, y, h) in enumerate(((0, 0, 3.4), (0.85, 0.1, 2.5), (-0.8, 0.2, 2.8), (0.4, -0.75, 1.7), (-0.45, -0.75, 1.3), (0.45, 0.85, 2.1), (-0.4, 0.95, 1.6), (1.3, -0.65, 0.9), (-1.25, -0.6, 0.7))):
        k.lathe([(0.47, 0), (0.47, h), (0, h + 0.06)], 6, "r_basalt" if i % 2 else "r_obsidian", at=(x, y, 0), bevel=0.05)
    g = s.part("Glow")
    for x, y, h in ((0.42, -0.34, 1.9), (-0.42, -0.34, 1.6), (0.9, -0.3, 1.1)):
        g.lathe([(0.12, 0), (0.12, h)], 6, "r_glow", at=(x, y, 0))
    g.loft([ring(14, 1.75, 0.0, 0.12, 3), ring(14, 1.6, 0.07, 0.12, 3)], "r_glow")


# ---------------------------------------------------------------------------------------------------------------------
# Dragon castle
# ---------------------------------------------------------------------------------------------------------------------
def turret(k, at, r, h, key="r_stone", merlons=8, n=16):
    x, y, z = at
    k.lathe([(r * 1.12, 0), (r * 1.1, 0.25), (r, 0.45), (r * 0.97, h - 0.7), (r * 1.18, h - 0.35), (r * 1.18, h)], n, key, at=at)
    for i in range(merlons):
        a = TAU * i / merlons
        k.box((r * 0.32, r * 0.46, r * 0.42), (r * 1.0, 0, 0), "r_block", 0.06, M=Matrix.Translation((x, y, z + h + r * 0.18)) @ Matrix.Rotation(a, 4, "Z"))


def spire(k, at, r, h, flag=True):
    x, y, z = at
    k.lathe([(0, 0.0), (r * 1.3, 0), (r * 0.72, h * 0.42), (r * 0.3, h * 0.78), (0, h)], 14, "r_roof", at=at)
    k.tube([(x, y, z + h * 0.94), (x, y, z + h + r * 0.9)], 0.07, "r_gold", 5)
    ball(k, (x, y, z + h), r * 0.13, "r_gold", 8, 5)
    if flag:
        k.prism([(x + a * r * 1.2, z + h + r * (0.85 - b)) for a, b in ((0, 0), (1, 0.12), (0.72, 0.3), (1, 0.5), (0, 0.52))], y - 0.03, y + 0.03, "r_red", axis="Y")


def castle_hurdle(s):
    k = s.k
    for x in (-2.3, 2.3):
        k.box((0.85, 1.1, 1.7), (x, 0, 0.85), "r_block", 0.09)
        k.lathe([(0.62, 0), (0.5, 0.35), (0, 0.8)], 4, "r_roof", at=(x, 0, 1.68), rot=math.pi / 4)
    k.tube([(-2.2, 0, 1.4), (2.2, 0, 1.4)], 0.2, "r_red", 8)    # a jousting lance for a bar
    for i in range(5):
        M = Matrix.Translation((-1.6 + i * 0.8, 0, 1.4)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        k.lathe([(0.22, -0.18), (0.22, 0.18)], 8, "r_white", M=M)
    k.prism([(-0.8, 1.24), (0.8, 1.24), (0.8, 0.55), (0, 0.2), (-0.8, 0.55)], -0.26, -0.18, "r_purple", axis="Y")
    k.prism([(-0.3, 0.9), (0, 1.1), (0.3, 0.9), (0.2, 0.55), (-0.2, 0.55)], -0.32, -0.26, "r_gold", axis="Y")


def castle_bale(s):
    k = s.k
    turret(k, (0, 0, 0), 1.65, 3.2, merlons=7)
    k.prism([(-0.6, 0), (0.6, 0), (0.6, 1.3), (0.35, 1.75), (0, 1.9), (-0.35, 1.75), (-0.6, 1.3)], -1.78, -1.55, "door_oak", axis="Y", bevel=0.03)
    for z in (0.4, 1.2):
        k.box((1.2, 0.1, 0.13), (0, -1.8, z), "r_iron", 0.02)
    k.prism([(-0.42, 2.95), (0.42, 2.95), (0.42, 2.25), (0, 2.02), (-0.42, 2.25)], -1.86, -1.78, "r_red", axis="Y")
    for i, (x, y) in enumerate(((-1.9, -0.9), (1.9, -0.8), (1.5, 1.4))):
        k.box((0.8, 0.7, 0.55), (x, y, 0.27), "r_block", 0.07, rz=i * 0.7)
    g = s.part("Glow")
    for e in (-1, 1):
        k.tube([(e * 0.95, -1.35, 1.5), (e * 1.02, -1.75, 1.75)], [0.07, 0.12], "r_iron", 6)
        flame(g, (e * 1.02, -1.75, 1.78), 0.55, 0.17, "r_glow", e)


def castle_mud(s):
    puddle(s, None, "r_slime", True, seed=9, wob=0.12)
    k = s.k
    for x, y, r in ((-0.6, 0.7, 0.42), (0.8, -0.8, 0.52), (0.4, 1.5, 0.26), (-0.9, -1.2, 0.3), (0.1, -0.1, 0.2)):
        ball(k, (x, y, 0.1), r, "r_slime", 10, 5, 0.7)
    ball(k, (-1.0, -0.2, 0.2), 0.3, "r_horn", 9, 5, 0.9)      # someone didn't make it
    for e in (-1, 1):
        ball(k, (-1.0 + e * 0.11, -0.46, 0.24), 0.075, "r_coal", 6, 3)


def castle_boost(s):
    k = s.k
    n = 10
    k.lathe([(0.66, 0.5), (0.74, 0.5), (0.76, 1.0), (0.68, 1.0)], n * 2, "r_gold", closed=True)
    for i in range(5):
        a = TAU * i / 5 + math.pi / 2
        d, q = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        k.loft([[d * (0.72 + o) * f + q * w * e + V(0, 0, z) for o, e in ((-0.05, -1), (0.05, -1), (0.05, 1), (-0.05, 1))] for z, w, f in ((0.95, 0.42, 1), (1.5, 0.22, 1.04), (2.05, 0.04, 1.12))], "r_gold")
        ball(k, d * 0.82 + V(0, 0, 2.15), 0.15, "r_red" if i % 2 else "r_gem", 8, 5)
        ball(s.part("Glow"), d * 0.76 + V(0, 0, 0.75), 0.15, "r_glow", 7, 5)
    k.lathe([(0.66, 0.9), (0.66, 1.2), (0.4, 1.62), (0, 1.75)], 12, "r_purple")


def castle_roller(s):
    k, M = s.k, Matrix.Translation((0, 0, 1.9)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    prof = [(1.45, -1.7), (1.68, -1.0), (1.8, 0), (1.68, 1.0), (1.45, 1.7)]
    k.lathe(prof, 18, "r_barrel", M=M)
    for z, r in ((-1.45, 1.6), (-0.75, 1.77), (0.75, 1.77), (1.45, 1.6)):
        k.lathe([(r - 0.12, -0.14), (r + 0.06, -0.14), (r + 0.06, 0.14), (r - 0.12, 0.14)], 18, "r_iron", M=M, closed=True)
    for y in (-1.72, 1.72):
        k.cyl(0.32, 0.12, (0, y - 0.06, 1.9), "r_gold", 10, "Y")
        k.box((2.7, 0.1, 0.32), (0, y, 1.9), "door_oak", 0.03)


def castle_rail(s):
    k = s.k
    k.box((7.2, 0.7, 1.7), (0.05, 0, 0.85), "r_stone", 0.05)
    k.box((7.2, 0.9, 0.22), (0.05, 0, 1.75), "r_block", 0.05)
    for i in range(5):
        k.box((0.85, 0.7, 0.62), (-2.75 + i * 1.4, 0, 2.15), "r_block", 0.07)
    k.box((0.95, 1.0, 2.7), (-4.0, 0, 1.35), "r_stone", 0.06)
    k.lathe([(0.78, 0), (0.42, 0.45), (0, 1.0)], 4, "r_roof", at=(-4.0, 0, 2.7), rot=math.pi / 4)
    for e in (-1, 1):
        k.prism([(-0.9, 1.6), (0.9, 1.6), (0.9, 0.75), (0, 0.35), (-0.9, 0.75)], e * 0.42 - 0.04, e * 0.42 + 0.04, "r_purple", axis="Y")
        k.prism([(-0.3, 1.1), (0, 1.35), (0.3, 1.1), (0, 0.75)], e * 0.48 - 0.03, e * 0.48 + 0.03, "r_gold", axis="Y")


def castle_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        turret(k, (e * 11.2, 0, 0), 1.75, 12.4)
        k.lathe([(1.3, 0), (1.3, 1.8)], 14, "r_stone", at=(e * 11.2, 0, 12.4))
        spire(k, (e * 11.2, 0, 14.2), 1.5, 4.6)
        for z in (4.0, 8.2):
            k.prism([(e * 11.2 - 0.3, z), (e * 11.2 + 0.3, z), (e * 11.2 + 0.3, z + 1.0), (e * 11.2, z + 1.4), (e * 11.2 - 0.3, z + 1.0)], -1.8, -1.6, "r_coal", axis="Y")
        k.box((0.12, 0.9, 0.1), (e * 9.8, -1.5, 5.2), "r_iron", 0.02)
        k.tube([(e * 10.0, -1.5, 4.9), (e * 9.9, -2.0, 5.5)], [0.1, 0.2], "r_iron", 7)
        flame(g, (e * 9.9, -2.0, 5.5), 1.1, 0.34, "r_glow", e)
    # The bridge between them, with a round underside
    n, w = 14, 9.6
    top = 13.9
    low = [(w * math.cos(math.pi * (1 - i / n)), 9.4 + 2.9 * math.sin(math.pi * i / n) ** 0.6) for i in range(n + 1)]
    for (x0, z0), (x1, z1) in zip(low, low[1:]):
        k.prism([(x0, z0), (x1, z1), (x1, top), (x0, top)], -0.9, 0.9, "r_stone", axis="Y")
    k.box((19.2, 2.3, 0.4), (0, 0, top + 0.1), "r_block", 0.08)
    for i in range(10):
        for y in (-0.95, 0.95):
            k.box((1.1, 0.4, 0.85), (-8.3 + i * 1.844, y, top + 0.7), "r_block", 0.07)
    # A little dragon asleep on the bridge would be missed from below, so: a gold crown over the sign
    k.lathe([(1.0, 0), (1.1, 0), (1.15, 0.6), (1.05, 0.6)], 16, "r_gold", at=(0, -0.2, top + 0.4), closed=True)
    for i in range(8):
        a = TAU * i / 8
        cone(k, (math.cos(a) * 1.1, -0.2 + math.sin(a) * 1.1, top + 0.9), (math.cos(a) * 0.2, math.sin(a) * 0.2, 1), 1.1, 0.3, "r_gold", 4)
        ball(g, (math.cos(a) * 1.35, -0.2 + math.sin(a) * 1.35, top + 2.1), 0.17, "r_glow", 6, 4)
    sign(s, 12.1, 10.4, 2.2, "r_purple", "r_gold", -1.25)


def castle_decora(s):
    k, g = s.k, s.part("Glow")
    turret(k, (0, 0, 0), 2.0, 8.4)
    k.lathe([(1.5, 0), (1.5, 1.7)], 14, "r_stone", at=(0, 0, 8.4))
    spire(k, (0, 0, 10.1), 1.75, 4.4)
    turret(k, (2.5, -0.7, 0), 1.15, 4.8, merlons=6)
    spire(k, (2.5, -0.7, 5.0), 0.95, 2.6, False)
    for x, z in ((0, 5.8), (-0.75, 3.4)):
        g.prism([(x - 0.28, z), (x + 0.28, z), (x + 0.28, z + 0.8), (x, z + 1.15), (x - 0.28, z + 0.8)], -2.0, -1.8, "r_glow", axis="Y")
    k.prism([(-0.65, 0), (0.65, 0), (0.65, 1.5), (0, 2.2), (-0.65, 1.5)], -2.2, -1.95, "door_oak", axis="Y", bevel=0.04)
    # A dragon's tail wound round the tower
    pts = [(math.cos(-2.2 + t * 7.4) * (2.42 + 0.1 * math.sin(t * 9)), math.sin(-2.2 + t * 7.4) * 2.42, 7.0 - t * 5.6) for t in [i / 20 for i in range(21)]]
    k.tube(pts, [0.5 - 0.42 * i / 20 for i in range(21)], "r_slime", 8)
    for i in range(1, 19, 2):
        p = V(*pts[i])
        cone(k, p + V(0, 0, 0.3 - i * 0.012), (p.x * 0.15, p.y * 0.15, 1), 0.5 - i * 0.015, 0.2, "r_horn", 4)
    hx, hy, hz = pts[0]
    head = V(hx, hy - 0.5, hz + 0.3)
    k.lathe([(0, -0.9), (0.42, -0.75), (0.56, 0), (0.75, 0.5), (0.4, 1.0), (0, 1.1)], 10, "r_slime", M=along(head, (0.25, 1, 0.1)) @ Matrix.Diagonal((1.45, 1.15, 1.5, 1)))
    for e in (-1, 1):
        ball(g, head + V(e * 0.62, -0.18, 0.55), 0.22, "r_glow", 7, 4)
        cone(k, head + V(e * 0.55, 0.5, 0.62), (e * 0.4, 1, 0.8), 1.3, 0.22, "r_horn", 5)


def castle_decorb(s):
    k = s.k
    k.lathe([(0.95, 0), (0.95, 0.35), (0.45, 0.6), (0.36, 1.7), (0.5, 1.95)], 8, "r_block", bevel=0.04)
    k.lathe([(0.35, 1.9), (0.95, 2.3), (1.1, 2.75), (0.95, 2.75), (0.8, 2.45), (0, 2.4)], 12, "r_iron")
    for i in range(6):
        a = TAU * i / 6
        cone(k, (math.cos(a) * 1.0, math.sin(a) * 1.0, 2.7), (math.cos(a) * 0.3, math.sin(a) * 0.3, 1), 0.5, 0.12, "r_gold", 4)
    g = s.part("Glow")
    flame(g, (0, 0, 2.4), 2.2, 0.62, "r_glow", 0.5)
    flame(g, (-0.35, 0.1, 2.4), 1.3, 0.36, "r_glow", 2.4)
    flame(g, (0.38, -0.1, 2.4), 1.5, 0.36, "r_glow", 0.0)


# ---------------------------------------------------------------------------------------------------------------------
# Galaxy
# ---------------------------------------------------------------------------------------------------------------------
def space_hurdle(s):
    k, g = s.k, s.part("Glow")
    for x in (-2.3, 2.3):
        k.lathe([(0.75, 0), (0.75, 0.2), (0.42, 0.45), (0.3, 1.5), (0.44, 1.75), (0.44, 2.0), (0, 2.3)], 10, "r_hull", at=(x, 0, 0))
        g.lathe([(0.47, 0), (0.47, 0.14)], 10, "r_glow", at=(x, 0, 1.8))
        k.lathe([(0.5, 0), (0.5, 0.16)], 10, "r_pink", at=(x, 0, 0.55))
    for z, r in ((1.45, 0.11), (0.95, 0.07)):
        g.tube([(-2.2, 0, z), (2.2, 0, z)], r, "r_glow", 6)


def space_bale(s):                                          # a rocket that landed nose up, more or less
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0.05, 0, 0.5)) @ Matrix.Rotation(0.13, 4, "Y")
    k.lathe([(0.6, 0), (0.95, 0.5), (1.15, 1.3), (1.05, 2.2)], 16, "r_hull", M=M)
    k.lathe([(1.07, 2.15), (0.8, 2.95), (0.35, 3.6), (0, 3.85)], 16, "r_pink", M=M)
    k.lathe([(0.45, -0.3), (0.68, 0.12), (0.5, 0.2)], 12, "r_iron", M=M)
    k.lathe([(1.1, 2.1), (1.17, 2.1), (1.15, 2.3), (1.05, 2.3)], 16, "r_star", M=M, closed=True)
    torus(k, M @ Matrix.Translation((0, -1.06, 1.45)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 0.42, 0.11, "r_star", 14, 6)
    g.lathe([(0.4, 0), (0.3, 0.1), (0, 0.13)], 12, "r_glow", M=M @ Matrix.Translation((0, -1.04, 1.45)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for i in range(3):
        R = M @ Matrix.Rotation(TAU * i / 3 + math.pi / 6, 4, "Z")
        k.prism([(0.8, 1.2), (1.75, 0.35), (1.95, -0.5), (1.5, -0.35), (0.75, 0.25)], -0.12, 0.12, "r_pink", axis="Y", bevel=0.03, M=R)
    for i in range(7):
        a = i * 0.9
        s.rock((1.0, 0.8, 0.5), (math.cos(a) * 1.55, math.sin(a) * 1.3, 0), "r_moon")


def space_mud(s):                                           # a black hole
    k, g = s.k, s.part("Glow")
    k.loft([ring(28, r, z, 0.02, 1, sy=1.28) for r, z in ((2.35, 0.0), (2.3, 0.1), (0.9, 0.16), (0.8, 0.05))], "r_dark")
    k.loft([ring(20, 0.86, z, 0, 0, sy=1.28) for z in (0.03, 0.1)], "r_coal")
    for arm in range(3):
        pts, rad = [], []
        for i in range(15):
            t = i / 14
            a = arm * TAU / 3 + t * 3.6
            r = 0.9 + 1.35 * t
            pts.append((math.cos(a) * r, math.sin(a) * r * 1.28, 0.17 - 0.06 * t))
            rad.append(0.13 * (1 - t) + 0.02)
        g.tube(pts, rad, "r_glow", 5)
    torus(g, Matrix.Translation((0, 0, 0.17)) @ Matrix.Diagonal((1, 1.28, 1, 1)), 0.88, 0.08, "r_glow", 24, 5)


def star(k, M, r, t, key, inner=0.52):
    c0, c1 = M @ V(0, 0, t), M @ V(0, 0, -t)
    pts = [M @ V(math.sin(TAU * i / 10) * (r if i % 2 == 0 else r * inner), math.cos(TAU * i / 10) * (r if i % 2 == 0 else r * inner), 0) for i in range(10)]
    v = [k.bm.verts.new(p) for p in pts]
    a, b = k.bm.verts.new(c0), k.bm.verts.new(c1)
    for i in range(10):
        j = (i + 1) % 10
        k.bm.faces.new((v[i], v[j], a))
        k.bm.faces.new((v[j], v[i], b))
    k._fin(v + [a, b], key, 0.05)


def space_boost(s):
    up = Matrix.Translation((0, 0, 1.4)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    star(s.k, up, 1.4, 0.5, "r_star")
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.35)) @ Matrix.Rotation(0.35, 4, "Y"), 1.25, 0.07, "r_glow", 22, 5)


def planet(k, c, r, keys, M=None, sides=18):
    M = Matrix.Translation(c) @ (M or Matrix.Identity(4))
    rows, n = 10, len(keys)
    prof = [(math.sin(math.pi * i / rows) * r, -math.cos(math.pi * i / rows) * r) for i in range(rows + 1)]
    prof[0], prof[-1] = (0, -r), (0, r)
    for i in range(rows):
        k.lathe([prof[i], prof[i + 1]], sides, keys[i % n], M=M, caps=False)


def space_roller(s):
    k, R = s.k, Matrix.Rotation(math.pi / 2, 4, "X")
    planet(k, (0, 0, 1.9), 1.32, ("r_pink", "r_band", "r_pink", "r_violet", "r_band"), R)
    k.lathe([(1.46, -0.07), (1.68, -0.09), (1.68, 0.09), (1.46, 0.07)], 26, "r_star", M=Matrix.Translation((0, 0, 1.9)) @ R, closed=True)
    torus(s.part("Glow"), Matrix.Translation((0, 0, 1.9)) @ R, 1.8, 0.09, "r_glow", 26, 5)


def space_rail(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.5, 0), (0.5, 0.18), (0.24, 0.4), (0.2, 2.5), (0.34, 2.7), (0.34, 2.95), (0, 3.15)], 8, "r_hull", at=(-4.0, 0, 0))
    k.lathe([(0.3, 0), (0.3, 0.2)], 8, "r_pink", at=(-4.0, 0, 0.5))
    for z in (1.15, 2.15):
        g.tube([(-3.85, 0, z), (3.85, 0, z)], 0.09, "r_glow", 6)
        for x in (-3.65, 3.65):
            k.lathe([(0.2, -0.2), (0.2, 0.2)], 8, "r_dark", M=Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    star(k, Matrix.Translation((0, 0, 1.65)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 0.72, 0.2, "r_star")


def space_arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.lathe([(1.9, 0), (1.9, 0.5), (1.2, 1.1), (0.85, 3.0), (0.75, 9.5), (1.15, 11.6), (1.15, 12.6), (0, 13.4)], 12, "r_hull", at=(e * 10.7, 0, 0))
        for z in (2.6, 5.0, 7.4, 9.8):
            g.lathe([(0.98, 0), (0.98, 0.3)], 12, "r_glow", at=(e * 10.7, 0, z))
        k.lathe([(1.25, 0), (1.25, 0.5)], 12, "r_pink", at=(e * 10.7, 0, 11.9))
        for y in (-1, 1):
            k.prism([(e * 10.7 + q * e, z) for q, z in ((0.8, 4.5), (2.9, 1.4), (3.1, 0), (2.3, 0), (0.9, 1.6))], y * 0.5 - 0.12, y * 0.5 + 0.12, "r_pink", axis="Y")
        spike(k, (e * 10.7, 0, 13.2), (0, 0, 1), 2.6, 0.2, "r_star", 5)
        ball(g, (e * 10.7, 0, 15.9), 0.32, "r_glow", 8, 5)
    pts = [(x, 0, 12.3 + 1.6 * math.cos(x / 10.6 * math.pi / 2)) for x in [-10.6 + i * 1.767 for i in range(13)]]
    k.tube(pts, 0.6, "r_dark", 9)
    for y in (-0.62, 0.62):
        g.tube([(x, y, z + 0.1) for x, _, z in pts], 0.12, "r_glow", 5)
    planet(k, (0, 0, 17.2), 2.2, ("r_teal", "r_violet", "r_teal", "r_gem", "r_teal"), Matrix.Rotation(0.4, 4, "Y"), 20)
    R = Matrix.Translation((0, 0, 17.2)) @ Matrix.Rotation(0.4, 4, "Y") @ Matrix.Rotation(0.25, 4, "X")
    k.lathe([(2.8, -0.06), (3.9, -0.04), (3.9, 0.04), (2.8, 0.06)], 30, "r_star", M=R, closed=True)
    torus(g, R, 4.15, 0.1, "r_glow", 30, 5)
    for x, z, r in ((-6.6, 15.8, 0.9), (6.4, 16.4, 1.0), (-4.7, 18.6, 0.55), (5.0, 19.2, 0.6)):
        star(k, Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(x * 0.2, 4, "Z"), r, 0.3 * r, "r_star")
    sign(s, 11.3, key="r_dark", frame="r_hull", y=-0.9)


def space_decora(s):
    k, g = s.k, s.part("Glow")
    s.rock((6.4, 5.4, 1.6), (0, 0, 0), "r_moon")
    for i in range(6):
        a = i * 1.05
        spike(k if i % 2 else g, (math.cos(a) * 1.5, math.sin(a) * 1.3, 0.7), (math.cos(a) * 0.45, math.sin(a) * 0.45, 1), 2.4 + (i % 3), 0.42, "r_violet" if i % 2 else "r_glow", 6)
    g.lathe([(0.3, 1.0), (0.14, 3.0), (0.14, 4.0), (0.4, 5.4)], 8, "r_glow")    # the beam that holds it up
    planet(k, (0, 0, 8.0), 2.6, ("r_pink", "r_band", "r_star", "r_band", "r_pink", "r_violet"), Matrix.Rotation(-0.35, 4, "Y"), 22)
    R = Matrix.Translation((0, 0, 8.0)) @ Matrix.Rotation(-0.35, 4, "Y") @ Matrix.Rotation(0.2, 4, "X")
    k.lathe([(3.1, -0.06), (4.1, -0.04), (4.1, 0.04), (3.1, 0.06)], 30, "r_teal", M=R, closed=True)
    torus(g, R, 4.3, 0.09, "r_glow", 30, 5)
    planet(k, (3.4, -0.6, 10.9), 0.6, ("r_moon",), None, 10)


def space_decorb(s):
    k, g = s.k, s.part("Glow")
    s.rock((2.9, 2.5, 1.5), (0, 0, 0), "r_moon")
    for x, y, z, r, n in ((-0.5, -1.0, 0.85, 0.4, (-0.2, -1, 0.6)), (0.75, -0.75, 0.9, 0.28, (0.6, -1, 0.7))):
        torus(k, along((x, y, z), n), r, 0.11, "r_moon", 12, 5)
        k.lathe([(r, 0), (0, 0.02)], 10, "r_dark", M=along((x, y, z), n))
    for x, y, h, e in ((-0.6, 0.4, 2.0, -1), (0.35, 0.3, 2.7, 1), (0.95, 0.5, 1.5, 1)):    # glowing sprouts
        vine(k, [(x, y, 1.0), (x + 0.1 * e, y, 1.0 + h * 0.5), (x + 0.45 * e, y - 0.1, 1.0 + h)], [0.13, 0.09, 0.07], "r_teal", 6)
        ball(g, (x + 0.5 * e, y - 0.1, 1.15 + h), 0.34 if h > 1.8 else 0.24, "r_glow", 9, 6)


PIECES = ("Arch", "Bale", "Boost", "DecorA", "DecorB", "Hurdle", "Mud", "Rail", "Roller")
WEIGHT = {"Arch": 0.75, "DecorA": 0.8, "Rail": 1.0, "Boost": 1.6, "Hurdle": 1.3, "Mud": 1.2, "Bale": 1.2, "Roller": 1.3, "DecorB": 1.0}


def pieces(pack):
    out = {}
    for look in PACKS[pack]:
        for piece in PIECES:
            fn = globals().get("%s_%s" % (look.lower(), piece.lower()))
            if fn:                                          # nothing rolls on the cattle trail
                out["Race_%s_%s" % (look, piece)] = fn
    return out


def build_model(pack, name):
    fns = WP.PROPS[pack]
    site = P.Site(900 + list(fns).index(name[3:]) * 7)
    fns[name[3:]](site)
    out = {n: kit.to_object(n) for n, kit in site.kits.items() if len(kit.bm.faces)}
    for part, o in out.items():
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
    lo = min(v.co.z for o in out.values() for v in o.data.vertices)
    for part, o in out.items():
        o.data.transform(Matrix.Translation((0, 0, -lo)))
        o.name = o.data.name = "%s__%s" % (name, part)
    return out, WEIGHT[name.split("_")[-1]]


for pack in PACKS:
    WP.PROPS[pack] = pieces(pack)
WP.build_model = build_model


# ---------------------------------------------------------------------------------------------------------------------
# Pictures: each look laid out like a corner of its course
# ---------------------------------------------------------------------------------------------------------------------
GROUND = {"Trail": ((196, 150, 98), (222, 186, 128)), "Town": ((146, 109, 76), (176, 138, 98)), "Mine": ((118, 102, 93), (136, 112, 94)),
          "Wood": ((104, 84, 58), (74, 124, 62)), "Ice": ((112, 170, 200), (150, 168, 188)), "Lava": ((82, 70, 74), (70, 46, 44)),
          "Castle": ((150, 144, 156), (112, 104, 122)), "Space": ((74, 58, 128), (36, 28, 74))}


BRIGHT = {"Ice", "Cloud", "Diamond"}


def flat(name, rgb, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = [(v / 255) ** 2.2 for v in rgb] + [1]
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = 0.85
    if glow:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = glow
    return m


def preview(look):
    pack = next(p for p, looks in PACKS.items() if look in looks)
    T.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(WP.OUT, "W1Pack_%s.glb" % pack))
    neon = flat("neon", GLOW[look], 2.2)
    groups = {}
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        name, part = o.name.split("__")
        if part.startswith("Glow"):
            o.data.materials.clear()
            o.data.materials.append(neon)
        m = o.matrix_world.copy()
        groups.setdefault(name, []).append((o, m))
    for name, objs in groups.items():                       # each on its own origin
        x = objs[0][1].translation.x
        for o, m in objs:
            m.translation.x -= x
            o.data.transform(m)
            o.matrix_world = Matrix.Identity(4)
            o.hide_render = True

    def put(piece, x, y, z=0.0, yaw=0.0):
        for o, _ in groups.get("W1_Race_%s_%s" % (look, piece), []):
            c = bpy.data.objects.new(o.name + "_c", o.data)
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")

    SA.setup_preview_scene((1600, 900), 10 if WP.DRAFT else 28)
    if look in BRIGHT:                                      # snow in full sun is only white
        bpy.context.scene.view_settings.exposure -= 0.8
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and max(o.dimensions) > 60 and not o.hide_render:
            o.data.materials.clear()
            o.data.materials.append(flat("grass", GROUND[look][1]))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 10, 0.02))
    t = bpy.context.object
    t.scale = (19, 90, 0.06)
    t.data.materials.append(flat("track", GROUND[look][0]))
    put("Arch", 0, 6)
    for i in range(6):
        for x in (-10.5, 10.5):
            put("Rail", x, -16 + i * 8, 0, math.pi / 2)
    put("Hurdle", -5, -9)
    put("Bale", 0, -4)
    put("Mud", 5, -12)
    put("Boost", 0, -14, 1.2)
    put("Roller", 5, -4)
    put("DecorA", -18, 4)
    put("DecorA", 18, 14)
    for x, y in ((-14, -8), (14.5, -6), (15, 3), (-14, 14)):
        put("DecorB", x, y)
    out = "/tmp/w1draft" if WP.DRAFT else SA.PREV
    SA.render(os.path.join(out, "race_course_%s.png" % look.lower()), (0, -40, 14), (0, 0, 5.4), 30)


def main():
    if "--no-build" not in sys.argv:
        for p in PACKS:
            if "--pack" in sys.argv and sys.argv[sys.argv.index("--pack") + 1] != p:
                continue
            WP.build_pack(p)
            WP.check(p)
    if "--no-preview" not in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(GLOW)
        for look in only:
            preview(look)


if __name__ == "__main__":
    main()
