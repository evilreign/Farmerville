"""What makes the race's bridges match the course they are on, as three packs to import: W1Pack_RaceBridgeA, B and C.

    python assets/blender/race_bridges.py             # first: it makes the bridge's own texture for each look
    python assets/blender/race_bridge_looks.py        # packs, textures, pictures
    python assets/blender/race_bridge_looks.py --draft      # quick low-quality run into /tmp/w1draft
Options: --pack RaceBridgeA, --only Ice,Lava (pictures of those), --no-preview, --no-build

The bridge itself is one model for every look (race_bridges.py). Each look has
    BridgeSkin    a tile that carries the bridge's texture: the game puts it on the bridge
    BridgeTop     what stands on the four corner piers
    BridgeLine    18.7 long: a string of things between two of them, above the fence
and the obstacles that are only met on bridges
    BridgeBoards  5 wide, about 2 high, boards that have sprung up: you jump them, like a Hurdle
    BridgeGate    4.3 wide, 5.6 high, a toll gate: you go round it, like a Bale
    BridgeGantry  stands across the whole deck, its hook 13 above the boards
    BridgeSwing   the 9.4 of rope from the hook to the look's own Roller, which swings across. Only looks with a Roller.
Parts called Glow turn into neon in the look's colour. The pack rules are those of world1_packs.py.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import race_courses as RC  # noqa: E402
GLOW, GROUND = dict(RC.GLOW), dict(RC.GROUND)
import race_courses2 as R2  # noqa: E402
from race_courses import B, SA, T, TAU, V, WP, along, cone, crystals, crystals_gold, flame, lantern, pickaxe, planet, puff, saguaro, skull, smooth, sol, spike, star, torus, vine  # noqa: E402
from race_courses2 import X90, Y90, apple, ball, basket, bolt, brilliant, chest, clock_face, cloud, crown, dynamite, gear, gem, poster, pumpkin, roger, sun  # noqa: E402

GLOW.update(R2.GLOW, Farm=(255, 206, 120))
GROUND.update(R2.GROUND, Farm=((150, 112, 78), (128, 192, 72)))
PACKS = {"RaceBridgeA": ("Bandit", "Farm", "Orchard", "Railway", "Town", "Trail"),
         "RaceBridgeB": ("Haunted", "Ice", "Mine", "Pirate", "Temple", "Wood"),
         "RaceBridgeC": ("Castle", "Clock", "Cloud", "Diamond", "Lava", "Space")}
NO_ROLLER = ("Farm", "Orchard", "Trail")
SPAN = 18.7                                                     # between two corner piers of a bridge
HOOK, ROPE = 13.0, 9.4                                          # as in src/shared/Training/Bridges.luau

wood = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
wall = lambda c0, c1, mortar, scale=0.72: ("stone", dict(c0=c0, c1=c1, mortar=mortar, scale=scale))
brick = lambda c0, c1, mortar: ("brick", dict(c0=c0, c1=c1, mortar=mortar))

# The bridge's materials. a, b, c: the boards. beam: its timbers. trim: the kerb and the caps of the piers.
# stone: the walls of the ramps. block: the piers. rock: the stones at the foot of the walls.
MATERIALS = {
    "Farm": dict(a=wood((190, 138, 74), (224, 176, 102)), b=wood((204, 154, 88), (236, 192, 118)), c=wood((176, 124, 64), (210, 160, 92)), beam=wood((120, 74, 42), (158, 104, 62)),
                 trim=wood((132, 82, 46), (170, 114, 68)), stone=wall((164, 150, 138), (214, 200, 182), (228, 216, 198)), block=sol((186, 172, 156), (226, 214, 196), 0.8), rock=None),
    "Orchard": dict(a=wood((178, 118, 70), (214, 156, 100)), b=wood((192, 132, 80), (226, 170, 112)), c=wood((164, 104, 62), (200, 142, 90)), beam=wood((92, 58, 42), (130, 86, 60)),
                    trim=sol((170, 40, 40), (216, 78, 62), 0.7), stone=wall((122, 138, 96), (176, 186, 132), (206, 206, 168)), block=sol((196, 186, 154), (230, 222, 192), 0.8), rock=None),
    "Trail": dict(a=wood((206, 170, 122), (238, 208, 160)), b=wood((218, 184, 136), (246, 218, 172)), c=wood((192, 154, 108), (226, 192, 144)), beam=wood((122, 70, 44), (164, 102, 64)),
                  trim=sol((132, 72, 44), (178, 108, 66), 1.0), stone=wall((190, 104, 66), (226, 148, 96), (240, 196, 146), 0.6), block=sol((214, 146, 96), (244, 190, 134), 0.8), rock=sol((186, 92, 60), (224, 136, 86), 0.8)),
    "Railway": dict(a=wood((92, 80, 74), (126, 110, 100)), b=wood((104, 90, 82), (138, 122, 110)), c=wood((80, 70, 66), (114, 100, 92)), beam=sol((34, 92, 78), (62, 132, 108), 0.6),
                    trim=sol((200, 144, 56), (250, 206, 110), 0.7), stone=brick((160, 72, 54), (196, 104, 76), (222, 200, 176)), block=sol((176, 168, 160), (216, 208, 198), 0.8), rock=sol((96, 90, 92), (140, 132, 130), 0.8)),
    "Town": dict(a=wood((172, 112, 74), (208, 148, 102)), b=wood((186, 126, 84), (220, 162, 116)), c=wood((158, 98, 64), (194, 134, 92)), beam=sol((226, 208, 172), (250, 238, 212), 0.7),
                 trim=sol((176, 74, 58), (212, 108, 80), 0.7), stone=brick((186, 122, 88), (218, 158, 118), (240, 224, 198)), block=sol((230, 214, 182), (252, 242, 220), 0.7), rock=sol((166, 132, 104), (206, 172, 138), 0.8)),
    "Bandit": dict(a=wood((150, 92, 64), (190, 128, 92)), b=wood((132, 78, 56), (172, 112, 82)), c=wood((166, 106, 74), (204, 142, 102)), beam=wood((66, 44, 40), (100, 70, 60)),
                   trim=sol((44, 38, 44), (76, 66, 74), 0.7), stone=wall((176, 84, 54), (218, 124, 80), (118, 56, 42), 0.55), block=sol((196, 104, 66), (232, 146, 98), 0.8), rock=sol((176, 84, 54), (214, 120, 78), 0.8)),
    "Mine": dict(a=wood((126, 104, 84), (164, 140, 114)), b=wood((138, 116, 94), (176, 152, 126)), c=wood((112, 92, 74), (150, 126, 102)), beam=wood((78, 58, 46), (112, 86, 66)),
                 trim=sol((206, 148, 46), (250, 206, 104), 0.7), stone=wall((92, 84, 84), (142, 130, 126), (62, 54, 56), 0.65), block=sol((120, 108, 104), (162, 148, 142), 0.8), rock=sol((108, 92, 84), (152, 134, 120), 0.8)),
    "Temple": dict(a=sol((166, 158, 126), (204, 196, 160), 0.8), b=sol((150, 146, 116), (190, 184, 148), 0.8), c=sol((136, 142, 104), (176, 180, 136), 0.9), beam=sol((104, 104, 86), (146, 144, 116), 0.9),
                   trim=sol((32, 140, 116), (84, 200, 164), 0.6), stone=wall((140, 134, 106), (192, 184, 148), (88, 112, 62), 0.55), block=sol((158, 150, 118), (206, 198, 160), 0.9), rock=None),
    "Wood": dict(a=wood((122, 98, 62), (162, 136, 88)), b=wood((108, 104, 58), (148, 144, 82)), c=wood((132, 98, 70), (172, 134, 96)), beam=sol((92, 66, 58), (150, 112, 86), 1.4),
                 trim=sol((74, 124, 52), (142, 188, 78), 1.6), stone=wall((92, 104, 80), (138, 150, 110), (70, 112, 52), 0.7), block=sol((110, 82, 66), (158, 122, 94), 1.4), rock=None),
    "Haunted": dict(a=wood((104, 88, 122), (142, 124, 160)), b=wood((92, 78, 110), (130, 112, 148)), c=wood((118, 98, 130), (154, 132, 168)), beam=sol((52, 42, 60), (88, 72, 98), 1.2),
                    trim=sol((206, 100, 32), (246, 148, 58), 0.7), stone=wall((104, 98, 122), (154, 146, 172), (62, 54, 78), 0.7), block=sol((116, 114, 130), (164, 162, 178), 0.9), rock=sol((90, 84, 104), (134, 126, 150), 0.9)),
    "Ice": dict(a=sol((150, 206, 236), (206, 238, 250), 0.6), b=sol((168, 218, 242), (222, 244, 253), 0.6), c=sol((132, 194, 230), (192, 230, 248), 0.6), beam=sol((64, 132, 196), (134, 196, 234), 0.6),
                trim=sol((222, 236, 248), (255, 255, 255), 0.5), stone=wall((176, 210, 234), (226, 242, 252), (124, 178, 216), 0.5), block=sol((150, 200, 232), (212, 238, 250), 0.6), rock=sol((222, 236, 248), (255, 255, 255), 0.5)),
    "Pirate": dict(a=wood((142, 94, 60), (184, 132, 88)), b=wood((156, 106, 70), (196, 146, 100)), c=wood((126, 82, 54), (168, 118, 78)), beam=wood((74, 48, 38), (110, 76, 56)),
                   trim=sol((172, 44, 42), (214, 78, 64), 0.7), stone=wall((178, 158, 124), (224, 206, 168), (238, 224, 188), 0.62), block=wood((112, 76, 52), (152, 110, 76)), rock=sol((150, 142, 130), (196, 186, 170), 0.8)),
    "Lava": dict(a=sol((92, 78, 82), (134, 114, 114), 0.7), b=sol((80, 66, 72), (120, 100, 102), 0.7), c=sol((104, 86, 86), (146, 122, 118), 0.7), beam=sol((44, 34, 44), (86, 68, 80), 0.7),
                 trim=sol((190, 60, 28), (250, 140, 50), 0.9), stone=wall((62, 50, 56), (104, 84, 88), (244, 108, 34), 0.55), block=sol((56, 44, 52), (100, 80, 88), 0.7), rock=sol((56, 46, 52), (100, 82, 86), 0.7)),
    "Clock": dict(a=sol((196, 118, 76), (232, 156, 110), 0.7), b=sol((186, 132, 66), (226, 174, 100), 0.7), c=sol((172, 100, 66), (212, 140, 98), 0.7), beam=sol((96, 66, 50), (142, 102, 74), 0.7),
                  trim=sol((200, 144, 56), (250, 206, 110), 0.7), stone=brick((122, 72, 60), (158, 100, 80), (92, 70, 64)), block=sol((124, 84, 54), (170, 122, 80), 0.7), rock=sol((110, 92, 88), (152, 132, 124), 0.8)),
    "Castle": dict(a=sol((158, 150, 170), (200, 192, 210), 0.8), b=sol((146, 138, 160), (188, 180, 200), 0.8), c=sol((134, 126, 150), (176, 168, 190), 0.8), beam=sol((92, 48, 132), (144, 86, 186), 0.7),
                   trim=sol((226, 168, 58), (255, 222, 120), 0.8), stone=wall((128, 122, 140), (186, 180, 192), (92, 86, 104), 0.6), block=sol((150, 144, 164), (204, 198, 212), 0.8), rock=sol((120, 114, 134), (170, 164, 182), 0.8)),
    "Cloud": dict(a=sol((214, 224, 246), (250, 252, 255), 0.5), b=sol((190, 212, 246), (230, 242, 255), 0.5), c=sol((166, 198, 244), (212, 230, 254), 0.5), beam=sol((86, 134, 220), (140, 184, 248), 0.6),
                  trim=sol((226, 168, 58), (255, 222, 120), 0.8), stone=wall((208, 218, 242), (250, 252, 255), (160, 190, 238), 0.42), block=sol((226, 224, 236), (255, 254, 255), 0.5), rock=sol((222, 230, 248), (255, 255, 255), 0.5)),
    "Space": dict(a=sol((104, 88, 172), (146, 128, 212), 0.6), b=sol((88, 76, 156), (130, 114, 198), 0.6), c=sol((74, 64, 140), (114, 100, 182), 0.6), beam=sol((186, 192, 214), (240, 244, 255), 0.5),
                  trim=sol((206, 78, 168), (252, 142, 212), 0.6), stone=wall((120, 112, 154), (180, 172, 210), (72, 60, 118), 0.5), block=sol((176, 182, 208), (232, 236, 252), 0.5), rock=sol((132, 124, 164), (196, 188, 222), 0.9)),
    "Diamond": dict(a=sol((214, 184, 240), (246, 228, 255), 0.5), b=sol((240, 196, 226), (255, 230, 246), 0.5), c=sol((190, 206, 246), (228, 238, 255), 0.5), beam=sol((226, 168, 58), (255, 222, 120), 0.8),
                    trim=sol((164, 122, 230), (214, 184, 255), 0.5), stone=wall((226, 214, 240), (255, 250, 255), (206, 160, 226), 0.5), block=sol((238, 230, 244), (255, 252, 255), 0.5), rock=sol((150, 206, 244), (226, 246, 255), 0.5)),
}
for look, mats in MATERIALS.items():
    for slot, paint in mats.items():
        kind, how = B.PAINTS["bl_%s_%s" % (look, slot)] = paint or B.PAINTS["mossrock"]
        B.PAINTS["bl_%s_%s_h" % (look, slot)] = (kind, dict(how, mode="h")) if kind == "planks" else (kind, how)    # the grain lies down
B.PAINTS.update({"bl_corn": sol((240, 178, 52), (255, 222, 110), 0.8), "bl_husk": sol((92, 150, 62), (156, 202, 98), 1.2), "bl_petal": sol((244, 176, 40), (255, 216, 84), 0.9),
                 "bl_seed": sol((92, 58, 40), (132, 88, 60), 1.4), "bl_dark": sol((44, 38, 44), (72, 64, 72), 0.7), "bl_cream": sol((236, 226, 204), (255, 250, 236), 0.6)})


def key(look, slot, lying=False):
    return "bl_%s_%s" % (look, slot) + ("_h" if lying else "")


# ---------------------------------------------------------------------------------------------------------------------
# On the piers: at most 1.7 wide
# ---------------------------------------------------------------------------------------------------------------------
def lamp(s, key_, roof, q=1.0, z=0.0):
    """A square lantern with a pointed roof."""
    k, g = s.k, s.part("Glow")
    k.box((1.25 * q, 1.25 * q, 0.2 * q), (0, 0, z + 0.1 * q), key_, 0.05)
    g.box((0.8 * q, 0.8 * q, 1.05 * q), (0, 0, z + 0.7 * q), "r_glow", 0.06)
    for a in (-1, 1):
        for b in (-1, 1):
            k.box((0.14 * q, 0.14 * q, 1.15 * q), (a * 0.47 * q, b * 0.47 * q, z + 0.7 * q), key_, 0.02)
    k.lathe([(0.98 * q, 0), (0.62 * q, 0.34 * q), (0.14 * q, 0.66 * q), (0.1 * q, 0.9 * q), (0, 0.98 * q)], 4, roof, at=(0, 0, z + 1.26 * q), rot=math.pi / 4)


def toadstool(k, at, h, r, cap="r_cap"):
    x, y, z = at
    vine(k, [(x, y, z), (x, y, z + h * 0.5), (x, y, z + h)], [r * 0.34, r * 0.25, r * 0.24], "r_stem", 9)
    k.lathe([(0, r * 0.06), (r * 0.94, -r * 0.1), (r * 1.02, 0), (r * 0.92, r * 0.28), (r * 0.6, r * 0.58), (0, r * 0.72)], 16, cap, at=(x, y, z + h))


def top(s, look):
    k, g = s.k, s.part("Glow")
    if look == "Farm":
        lamp(s, key(look, "beam"), key(look, "beam"))
    elif look == "Orchard":
        basket(k, (0, 0, 0), 0.92, 1.0, "o_apple")
        ball(g, (0, 0, 2.35), 0.2, "r_glow", 9, 6)              # a golden one on top
    elif look == "Trail":
        k.lathe([(0.95, 0), (0.8, 0.24), (0, 0.32)], 12, "r_sand")
        saguaro(s, (0, 0, 0.1), 2.7, 0.36, ((1, 0.36, 0.8), (-1, 0.5, 0.6)))
        torus(g, Matrix.Translation((0, 0, 0.3)), 0.62, 0.06, "r_glow", 18, 4)
    elif look == "Railway":                                     # a signal lamp
        k.lathe([(0.62, 0), (0.62, 0.16), (0.24, 0.34), (0.2, 1.1)], 10, "t_black")
        k.box((1.15, 1.15, 1.2), (0, 0, 1.7), "t_red", 0.1)
        for M in (Matrix.Translation((0, 0, 1.7)) @ X90, Matrix.Translation((0, 0, 1.7)) @ Y90):
            k.lathe([(0.42, -0.72), (0.5, -0.72), (0.5, 0.72), (0.42, 0.72)], 14, "t_brass", M=M, closed=True)
            g.lathe([(0.4, -0.68), (0.4, 0.68)], 14, "r_glow", M=M)
        k.lathe([(0.86, 0), (0.6, 0.22), (0.24, 0.34), (0.2, 0.6), (0.34, 0.68), (0, 0.8)], 12, "t_brass", at=(0, 0, 2.3))
    elif look == "Town":                                        # a gas lamp
        k.lathe([(0.6, 0), (0.6, 0.18), (0.24, 0.4), (0.15, 0.6), (0.13, 1.6), (0.3, 1.7)], 10, "r_iron")
        g.lathe([(0.28, 0), (0.46, 0.75)], 6, "r_glow", at=(0, 0, 1.72))
        k.lathe([(0.62, 0), (0.42, 0.26), (0.12, 0.42), (0.16, 0.56), (0, 0.66)], 6, "r_red", at=(0, 0, 2.45))
        for i in range(6):
            a = TAU * i / 6
            k.tube([(math.cos(a) * 0.3, math.sin(a) * 0.3, 1.7), (math.cos(a) * 0.5, math.sin(a) * 0.5, 2.48)], 0.05, "r_iron", 4)
    elif look == "Bandit":
        dynamite(s, (0, 0, 0), 0.38, 1.9, 4, 0.7)
    elif look == "Mine":
        crystals_gold(s, (0, 0, 0), 2.5, 0.48, 6, 3)
    elif look == "Temple":                                      # a fire bowl
        k.box((1.3, 1.3, 0.4), (0, 0, 0.2), "e_dark", 0.08)
        k.lathe([(0.4, 0), (0.34, 0.3), (0.84, 0.8), (0.9, 1.05), (0.72, 1.05), (0.6, 0.85), (0, 0.8)], 14, "e_stone", at=(0, 0, 0.35))
        k.lathe([(0.86, 0), (0.94, 0.07), (0.86, 0.14)], 14, "r_gold", at=(0, 0, 1.14), caps=False)
        flame(g, (0, 0, 1.1), 1.7, 0.56, "r_glow")
    elif look == "Wood":
        toadstool(k, (0.05, 0.1, 0), 1.7, 0.86)
        toadstool(k, (-0.62, -0.4, 0), 0.7, 0.36, "r_violet")
        g.lathe([(0.3, 0.0), (0.76, -0.07), (0.7, -0.14), (0.28, -0.08)], 14, "r_glow", at=(0.05, 0.1, 1.66), closed=True)
        puff(k, (0.55, -0.4, 0.12), 0.3, "r_moss", 3)
    elif look == "Haunted":
        pumpkin(s, (0, 0, 0.72), 0.92)
        pumpkin(s, (0, 0, 0.72), 0.92, M=Matrix.Rotation(math.pi, 4, "Z"), stem=False)
    elif look == "Ice":
        crystals(s, (0, 0, 0), 2.9, 0.46, 6, glow_every=3, seed=4)
        k.lathe([(0.95, 0), (0.86, 0.2), (0, 0.34)], 12, "r_snow")
    elif look == "Pirate":
        chest(s, Matrix.Translation((0, 0.05, 0)), 1.7, 1.15, 0.8, 1.0)
    elif look == "Lava":
        k.lathe([(0.95, 0), (0.8, 0.3), (0.5, 0.5)], 7, "r_basalt")
        flame(g, (0, 0, 0.35), 2.0, 0.55, "r_glow")
        for i in range(5):
            a = TAU * i / 5 + 0.3
            vine(k, [(math.cos(a) * 0.75, math.sin(a) * 0.75, 0.1), (math.cos(a) * 0.95, math.sin(a) * 0.95, 0.9), (math.cos(a) * 0.62, math.sin(a) * 0.62, 1.75)], [0.26, 0.2, 0.03], "r_obsidian", 6)
    elif look == "Clock":
        k.lathe([(0.6, 0), (0.6, 0.2), (0.2, 0.4), (0.18, 1.5)], 10, "c_bronze")
        gear(k, Matrix.Translation((0, 0, 0.62)), 0.9, 0.24, 12, "t_brass", "c_copper", 5)
        gear(k, Matrix.Translation((0, 0, 1.1)), 0.64, 0.22, 10, "c_copper", "t_brass")
        ball(g, (0, 0, 1.85), 0.46, "r_glow", 12, 8)
        for i in range(4):
            M = Matrix.Translation((0, 0, 1.85)) @ Matrix.Rotation(math.pi / 4 * i, 4, "Z") @ X90
            torus(k, M, 0.52, 0.05, "t_brass", 16, 4)
        cone(k, (0, 0, 2.34), (0, 0, 1), 0.6, 0.16, "t_brass")
    elif look == "Castle":                                      # dragon fire in an iron basket
        k.lathe([(0.6, 0), (0.6, 0.18), (0.2, 0.4), (0.18, 0.9), (0.5, 1.1)], 10, "r_iron")
        flame(g, (0, 0, 1.1), 1.8, 0.5, "r_glow")
        for i in range(6):
            a = TAU * i / 6
            c, d = math.cos(a), math.sin(a)
            k.tube([(c * 0.4, d * 0.4, 1.05), (c * 0.68, d * 0.68, 1.4), (c * 0.62, d * 0.62, 1.95)], [0.09, 0.09, 0.03], "r_iron", 5)
        torus(k, Matrix.Translation((0, 0, 1.45)), 0.68, 0.07, "r_gold", 16, 5)
    elif look == "Cloud":
        cloud(k, (0, 0, 0), 1.7, seed=5, n=5)
        ball(k, (0, 0, 0.85), 0.5, "k_cloud", 12, 7)
        bolt(g, Matrix.Translation((0, -0.05, 2.0)), 0.95, t=0.16)
    elif look == "Space":
        k.lathe([(0.7, 0), (0.7, 0.2), (0.24, 0.45), (0.14, 0.9)], 10, "r_hull")
        R = Matrix.Rotation(0.4, 4, "Y")
        planet(k, (0, 0, 1.7), 0.72, ("r_pink", "r_band", "r_pink", "r_violet", "r_band"), R)
        torus(g, Matrix.Translation((0, 0, 1.7)) @ R, 1.0, 0.07, "r_glow", 24, 5)
    elif look == "Diamond":
        k.lathe([(0.8, 0), (0.86, 0.12), (0.7, 0.26)], 16, "d_rose")
        crown(s, (0, 0, 0.24), 0.66, 1.0, False)
        brilliant(k, Matrix.Translation((0, 0, 0.7)), 0.62)


# ---------------------------------------------------------------------------------------------------------------------
# Hanging from the line between the piers, down from (x, 0, z). Round things, because you see it from its end.
# ---------------------------------------------------------------------------------------------------------------------
def hanging(s, look, x, z, i):
    k, g = s.k, s.part("Glow")
    face = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 4 * (-1) ** i, 4, "Z")
    if look == "Farm":                                          # a cob of corn
        k.lathe([(0, -1.05), (0.17, -0.9), (0.24, -0.5), (0.2, -0.12), (0, -0.05)], 9, "bl_corn", at=(x, 0, z))
        for a in (0.4, 2.5, 4.6):
            c, d = math.cos(a), math.sin(a)
            vine(k, [(x, 0, z), (x + c * 0.24, d * 0.24, z - 0.2), (x + c * 0.3, d * 0.3, z - 0.55)], [0.06, 0.11, 0.02], "bl_husk", 5, 2)
    elif look == "Orchard":
        apple(k, (x, 0, z - 0.5), 0.38, "o_apple" if i % 2 else "bl_husk")
    elif look == "Trail":                                       # a chili
        vine(k, [(x, 0, z - 0.05), (x + 0.02, 0, z - 0.45), (x + 0.2, 0, z - 1.0)], [0.17, 0.2, 0.03], "r_chili", 7)
        k.lathe([(0.2, 0), (0.12, 0.12), (0.05, 0.2)], 7, "r_cactus", at=(x, 0, z - 0.14))
    elif look == "Railway":                                     # a brass bell
        k.lathe([(0, -0.1), (0.16, -0.14), (0.22, -0.4), (0.4, -0.72), (0.44, -0.84), (0.3, -0.84), (0, -0.5)], 12, "t_brass", at=(x, 0, z))
        ball(k, (x, 0, z - 0.86), 0.11, "t_black", 7, 5)
    elif look == "Town":
        torus(k, face @ Matrix.Translation((0, 0, -0.52)) @ X90 @ Matrix.Diagonal((0.8, 1, 1, 1)), 0.4, 0.09, "r_gold", 14, 5)
        k.box((0.36, 0.2, 0.2), (0, 0, -0.95), "r_iron", 0.03, M=face)
    elif look == "Bandit":
        dynamite(s, (x, 0, z - 0.95), 0.17, 0.75, 1, 0.24)
    elif look in ("Mine", "Pirate"):
        if look == "Pirate" and i % 2:                          # signal flags
            k.prism([(-0.5, 0), (0.5, 0), (0, -1.15)], -0.04, 0.04, "r_red" if i % 4 == 1 else "p_sail", axis="Y", M=face)
        else:
            lantern(s, (x, 0, z - 0.92), 0.98)
    elif look == "Temple":
        k.tube([(x, 0, z), (x, 0, z - 0.3)], 0.05, "e_moss", 4)
        k.lathe([(0.32, -0.08), (0.36, 0), (0.32, 0.08)], 12, "r_gold", at=(x, 0, z - 0.34))
        spike(k, (x, 0, z - 0.3), (0, 0, -1), 0.8, 0.22, "e_jade", 6)
    elif look == "Wood":                                        # an acorn, or a lit bud
        if i % 2:
            k.lathe([(0, -0.95), (0.16, -0.82), (0.26, -0.45), (0, -0.3)], 10, "r_nut", at=(x, 0, z))
            k.lathe([(0.32, -0.5), (0.28, -0.24), (0.1, -0.12), (0.04, 0)], 10, "r_twist", at=(x, 0, z))
        else:
            g.lathe([(0, -0.8), (0.24, -0.55), (0.16, -0.26), (0, -0.2)], 8, "r_glow", at=(x, 0, z))
            k.lathe([(0.26, -0.34), (0.14, -0.14), (0.04, 0)], 6, "r_leaf", at=(x, 0, z))
    elif look == "Haunted":
        pumpkin(s, (x, 0, z - 0.52), 0.38, face=False)
        g.lathe([(0.12, -0.05), (0.12, 0.05)], 8, "r_glow", at=(x, 0, z - 0.86))
    elif look == "Ice":
        for a, L in ((0.0, 1.15), (2.1, 0.75), (4.2, 0.85)):
            cone(k, (x + math.cos(a) * 0.17 * (L < 1), math.sin(a) * 0.17 * (L < 1), z), (0, 0, -1), L, 0.17, "r_ice", 6)
        ball(k, (x, 0, z), 0.3, "r_snow", 9, 5, 0.7)
    elif look == "Lava":
        spike(g if i % 2 else k, (x, 0, z - 0.1), (0, 0, -1), 1.05, 0.26, "r_glow" if i % 2 else "r_obsidian", 6)
        k.lathe([(0.24, -0.2), (0.24, 0.02), (0, 0.1)], 7, "r_iron", at=(x, 0, z - 0.05))
    elif look == "Clock":
        if i % 2:
            gear(k, face @ Matrix.Translation((0, 0, -0.55)) @ X90, 0.44, 0.16, 9, "t_brass" if i % 4 == 1 else "c_copper", "c_bronze")
        else:
            k.lathe([(0.16, -0.24), (0.2, -0.04), (0, 0.04)], 9, "t_brass", at=(x, 0, z))
            ball(g, (x, 0, z - 0.46), 0.27, "r_glow", 10, 7)
    elif look == "Castle":                                      # banners
        k.prism([(-0.42, 0), (0.42, 0), (0.42, -1.0), (0, -0.7), (-0.42, -1.0)], -0.04, 0.04, "r_purple" if i % 2 else "r_red", axis="Y", M=face)
        k.box((0.96, 0.1, 0.1), (0, 0, 0), "r_gold", 0.02, M=face)
        star(k, face @ Matrix.Translation((0, 0, -0.38)) @ X90, 0.24, 0.1, "r_gold")
    elif look == "Cloud":
        cloud(k, (x, 0, z - 0.62), 0.95, seed=i, n=4)
        if i % 2:
            bolt(g, face @ Matrix.Translation((0, 0, -0.98)), 0.36, t=0.07)
    elif look == "Space":
        if i % 2:
            planet(k, (x, 0, z - 0.45), 0.32, (("r_teal", "r_moon", "r_teal"), ("r_band", "r_pink", "r_band"))[i // 2 % 2], None, 12)
        else:
            star(g, face @ Matrix.Translation((0, 0, -0.45)) @ X90, 0.42, 0.14, "r_glow")
    elif look == "Diamond":
        gem(k, (x, 0, z - 0.45), 0.36, R2.GEMS[i % 5], "d_white")


ROPES = {"Lava": "r_iron", "Castle": "r_gold", "Clock": "t_brass", "Space": "r_hull", "Diamond": "r_gold", "Cloud": "r_gold", "Temple": "e_moss", "Wood": "r_leaf", "Railway": "t_black"}


def line(s, look):
    k = s.k
    rope = ROPES.get(look, "rope")
    for e in (-1, 1):
        k.lathe([(0.2, 0), (0.15, 0.2), (0.12, 3.5), (0.2, 3.6), (0.2, 3.75), (0, 3.9)], 8, key(look, "beam"), at=(e * SPAN / 2, 0, 0))
    high = lambda x: 2.35 + 1.2 * (2 * x / SPAN) ** 2
    k.tube([(x, 0, high(x)) for x in [-SPAN / 2 + SPAN * i / 20 for i in range(21)]], 0.07, rope, 5)
    for i in range(7):
        x = -SPAN / 2 + SPAN * (i + 1) / 8
        before = {n: set(kit.bm.verts) for n, kit in s.kits.items()}
        hanging(s, look, x, high(x), i)
        for n, kit in s.kits.items():                           # bigger, about the point it hangs from
            for v in set(kit.bm.verts) - before.get(n, set()):
                v.co = V(x, 0, high(x)) + (v.co - V(x, 0, high(x))) * 1.35


# ---------------------------------------------------------------------------------------------------------------------
# On the gate: about 1 in radius, in M's XZ plane and facing -Y
# ---------------------------------------------------------------------------------------------------------------------
def emblem(s, look, M):
    k, g = s.k, s.part("Glow")
    F = M @ X90                                                 # its Z looks out at you
    scaled = lambda x, y, z: M @ Matrix.Diagonal((x, y, z, 1))
    if look == "Farm":                                          # a sunflower
        for i in range(12):
            P = F @ Matrix.Rotation(TAU * i / 12, 4, "Z")
            k.prism([(0.42, -0.2), (0.8, -0.2), (1.12, 0), (0.8, 0.2), (0.42, 0.2)], 0.0, 0.1 + 0.05 * (i % 2), "bl_petal", axis="Y", M=P @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
        k.lathe([(0.56, 0), (0.54, 0.2), (0.3, 0.3), (0, 0.32)], 16, "bl_seed", M=F)
    elif look == "Orchard":
        ball(k, (0, 0, 0), 0.95, "o_apple", 16, 9, 0.9, scaled(1, 0.3, 1))
        k.tube([M @ V(0, -0.1, 0.7), M @ V(0.1, -0.1, 1.2)], 0.09, "bark", 6)
        ball(k, (0, 0, 0), 0.4, "o_leaf", 9, 6, 0.5, M @ Matrix.Translation((0.5, -0.12, 1.02)) @ Matrix.Rotation(-0.4, 4, "Y") @ Matrix.Diagonal((1, 0.3, 1, 1)))
    elif look == "Trail":
        skull(k, M @ V(0, -0.1, -0.1), 0.78)
    elif look == "Railway":                                     # crossing boards
        for e in (-1, 1):
            k.box((2.5, 0.12, 0.46), (0, -0.08 - 0.06 * e, 0), "bl_cream", 0.03, M=M @ Matrix.Rotation(e * 0.7, 4, "Y"))
        k.lathe([(0.34, 0), (0.34, 0.26), (0.2, 0.32)], 14, "t_red", M=F)
    elif look == "Town":
        star(k, F, 1.1, 0.24, "r_gold")
        k.lathe([(0.3, 0), (0.3, 0.3), (0, 0.34)], 14, "r_red", M=F)
    elif look == "Bandit":
        poster(k, M @ Matrix.Translation((0, -0.05, 0)), 1.7, 2.1)
    elif look == "Mine":
        for e in (-1, 1):
            P = M @ Matrix.Translation((0, -0.08 - 0.07 * (e + 1), 0))
            pickaxe(k, P.translation, e * 0.75, 2.3)
    elif look == "Temple":
        sun(s, F, 1.1)
    elif look == "Wood":
        for a, q in ((0, 1.15), (0.95, 0.95), (-0.95, 0.95)):
            L = M @ Matrix.Rotation(a, 4, "Y")
            k.loft([[L @ V(w * 0.36 * q, -0.06 - 0.1 * (1 - abs(w)), z * q) for w in (-1, 0, 1)] + [L @ V(w * 0.36 * q, 0.02, z * q) for w in (1, -1)] for z in (0.0, 0.45, 0.8)] + [[L @ V(0.02 * w, -0.04, q * 1.15) for w in (-1, 0, 1, 1, -1)]], "r_moss")
        k.lathe([(0, -0.85), (0.26, -0.62), (0.36, -0.15), (0, 0)], 12, "r_nut", M=M @ Matrix.Translation((0, -0.2, 0)))
        k.lathe([(0.44, -0.22), (0.38, 0.06), (0, 0.24)], 12, "r_twist", M=M @ Matrix.Translation((0, -0.2, 0)))
    elif look == "Haunted":
        pumpkin(s, (0, 0, 0), 1.0, M=scaled(1.05, 0.42, 1.05))
    elif look == "Ice":                                         # a snowflake
        for i in range(6):
            P = M @ Matrix.Rotation(TAU * i / 6, 4, "Y")
            k.box((0.17, 0.16, 1.1), (0, -0.05, 0.55), "r_snow", 0.03, M=P)
            for e in (-1, 1):
                k.beam(P @ V(0, -0.05, 0.6), P @ V(e * 0.32, -0.05, 0.92), 0.14, 0.14, M.to_3x3() @ V(0, -1, 0), "r_snow", 0.02)
        k.lathe([(0.24, 0), (0.24, 0.16), (0, 0.22)], 6, "r_deepice", M=F)
    elif look == "Pirate":
        roger(k, M, 1.5)
    elif look == "Lava":
        k.lathe([(1.05, 0), (1.05, 0.14), (0.86, 0.2)], 6, "r_obsidian", M=F)
        P = scaled(1, 0.34, 1) @ Matrix.Translation((0, -0.55, -0.72))
        rings = []
        for i in range(8):
            t = i / 7
            q = 0.56 * (math.sin(min(1, t * 1.25 + 0.16) * math.pi * 0.86) ** 0.9 * (1 - t) ** 0.35 if t < 1 else 0.02)
            rings.append([P @ V(math.sin(t * 4) * 0.18 * t + math.cos(TAU * j / 9) * q, math.sin(TAU * j / 9) * q, 1.7 * t) for j in range(9)])
        g.loft(rings, "r_glow")
    elif look == "Clock":
        clock_face(s, F, 0.95)
    elif look == "Castle":                                      # a shield
        prof = [(-0.85, 0.9), (0, 1.02), (0.85, 0.9), (0.82, 0.0), (0.5, -0.72), (0, -1.15), (-0.5, -0.72), (-0.82, 0.0)]
        k.prism([(x * 1.14, z * 1.12) for x, z in prof], -0.1, 0.1, "r_gold", axis="Y", M=M)
        k.prism(prof, -0.18, 0.0, "r_purple", axis="Y", bevel=0.04, M=M)
        spike(g, M @ V(0, -0.22, -0.5), M.to_3x3() @ V(0, 0, 1), 1.0, 0.3, "r_glow", 4)
    elif look == "Cloud":
        for x, z, r in ((-0.6, 0.25, 0.5), (0, 0.5, 0.66), (0.62, 0.25, 0.52), (0, 0.12, 0.6)):
            ball(k, (0, 0, 0), r, "k_cloud", 12, 7, 0.9, M @ Matrix.Translation((x, 0, z)) @ Matrix.Diagonal((1, 0.42, 1, 1)))
        bolt(g, M @ Matrix.Translation((0, -0.24, -0.5)), 0.72, t=0.1)
    elif look == "Space":
        planet(k, (0, 0, 0), 0.72, ("r_pink", "r_band", "r_pink", "r_violet", "r_band"), scaled(1, 0.5, 1) @ Matrix.Rotation(0.4, 4, "Y"))
        torus(g, M @ Matrix.Rotation(0.4, 4, "Y") @ Matrix.Rotation(0.35, 4, "X") @ Matrix.Diagonal((1, 0.45, 1, 1)), 1.12, 0.08, "r_glow", 26, 5)
    elif look == "Diamond":
        brilliant(k, scaled(1, 0.4, 1) @ Matrix.Translation((0, 0, -0.95)), 1.05)


# ---------------------------------------------------------------------------------------------------------------------
# The obstacles
# ---------------------------------------------------------------------------------------------------------------------
def boards(s, look):
    """Four boards of the deck that have sprung up over a log, their ends towards you."""
    k, g = s.k, s.part("Glow")
    k.lathe([(0.5, -2.45), (0.56, -2.3), (0.56, 2.3), (0.5, 2.45)], 14, key(look, "beam"), M=Matrix.Translation((0, 0.05, 0.54)) @ Y90)
    for e in (-1, 1):
        g.lathe([(0.34, -0.05), (0.34, 0.05)], 12, "r_glow", M=Matrix.Translation((e * 2.47, 0.05, 0.54)) @ Y90)
    for i, (up, turn, slot) in enumerate(((0.5, 0.05, "a"), (0.58, -0.03, "b"), (0.52, 0.02, "c"), (0.47, -0.06, "b"))):
        # It lies on the log and its far end is on the deck.
        M = Matrix.Translation((-1.83 + i * 1.22, 2.0, 0.1)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(-up, 4, "X")
        k.box((1.14, 3.7, 0.3), (0, -1.85, 0.1), key(look, slot), 0.05, M=M)
        k.box((1.18, 0.5, 0.38), (0, -3.5, 0.1), key(look, "trim") if i % 2 == 0 else "bl_cream", 0.05, M=M)
    k.box((4.9, 0.36, 0.2), (0, 1.75, 0.1), key(look, "trim"), 0.04)


def gate(s, look):
    """A toll gate, shut."""
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.box((0.95, 1.5, 0.4), (e * 1.7, 0, 0.2), key(look, "block"), 0.08)
        k.box((0.58, 0.66, 4.9), (e * 1.82, 0, 2.6), key(look, "beam"), 0.07)
        k.lathe([(0.48, 0), (0.48, 0.2), (0.2, 0.34)], 8, key(look, "trim"), at=(e * 1.82, 0, 5.02))
        ball(g, (e * 1.82, 0, 5.44), 0.25, "r_glow", 9, 6)
    for i in range(3):                                          # leaves nothing to jump over or crawl under
        k.box((1.06, 0.3, 4.2), (-1.06 + i * 1.06, 0.06, 2.4), key(look, "abc"[i]), 0.04)
    for z in (0.5, 4.3):
        k.box((3.2, 0.5, 0.34), (0, 0.02, z), key(look, "beam", True), 0.05)
    for i in range(6):                                          # the bar
        k.box((4.3 / 6 + 0.01, 0.34, 0.5), (-2.15 + 4.3 / 6 * (i + 0.5), -0.42, 1.15), key(look, "trim") if i % 2 == 0 else "bl_cream", 0.02)
    emblem(s, look, Matrix.Translation((0, -0.2, 2.95)))


def gantry(s, look):
    """Over the whole deck: its feet on the kerbs, outside the fence."""
    k, g = s.k, s.part("Glow")
    beam, level, trim = key(look, "beam"), key(look, "beam", True), key(look, "trim", True)
    for e in (-1, 1):
        x = e * 11.7
        k.box((0.95, 1.5, 0.6), (x, 0, 0.3), key(look, "block"), 0.08)
        k.box((0.7, 0.8, HOOK + 1.2), (x, 0, (HOOK + 1.2) / 2), beam, 0.08)
        k.box((0.9, 1.0, 0.34), (x, 0, 4.4), trim, 0.05)
        k.beam((x, 0, HOOK - 3.4), (e * 8.2, 0, HOOK + 0.5), 0.5, 0.5, (0, 1, 0), beam, 0.06, ext=0.2)
        k.box((1.1, 1.2, 0.36), (x, 0, HOOK + 1.3), trim, 0.06)
        ball(g, (x, 0, HOOK + 1.85), 0.42, "r_glow", 10, 7)
    k.box((24.4, 0.9, 0.9), (0, 0, HOOK + 0.72), level, 0.1)
    k.box((1.7, 1.15, 1.1), (0, 0, HOOK + 0.72), trim, 0.08)    # over the hook
    for e in (-1, 1):
        k.box((0.16, 0.7, 0.9), (e * 0.36, 0, HOOK + 0.02), "r_iron", 0.03)
    k.tube([(-0.5, 0, HOOK), (0.5, 0, HOOK)], 0.16, "r_iron", 8)


# What the weight hangs from: a chain of this, or a rope of that
CHAINS = {"Lava": "r_iron", "Castle": "r_gold", "Clock": "r_gold", "Space": "r_iron", "Railway": "r_iron", "Mine": "r_iron", "Pirate": "r_iron", "Haunted": "r_iron"}
SWING_ROPES = {"Cloud": "r_gold", "Diamond": "r_gold"}


def swing(s, look):
    """From the pin (z = ROPE) down to the claw that holds the weight."""
    k = s.k
    chain = CHAINS.get(look)
    if look == "Temple":
        vine(k, [(0, 0, 0.7), (0.1, 0, ROPE * 0.35), (-0.08, 0, ROPE * 0.7), (0, 0, ROPE - 0.1)], [0.2, 0.17, 0.2, 0.17], "e_moss", 8, 5)
    elif chain:
        n = 9
        for i in range(n):
            z = 1.05 + (ROPE - 1.35) * (i + 0.5) / n
            torus(k, Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.pi / 2 * (i % 2), 4, "Z") @ X90 @ Matrix.Diagonal((0.62, 1.5, 1, 1)), 0.36, 0.1, chain, 12, 5)
    else:
        k.tube([(0, 0, 0.7), (0, 0, ROPE - 0.1)], 0.17, SWING_ROPES.get(look, "rope"), 8)
    torus(k, Matrix.Translation((0, 0, ROPE - 0.18)) @ Y90, 0.28, 0.1, "r_iron", 12, 5)
    k.lathe([(0.7, 0.32), (0.62, 0.55), (0.3, 0.75), (0.22, 1.1), (0, 1.15)], 10, key(look, "trim"))
    for i in range(4):                                          # over the shoulders of a ball 1.9 in radius
        a = math.pi / 4 + i * math.pi / 2
        k.tube([(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((0.4, 0.5), (0.85, 0.32), (1.3, 0.02))], [0.16, 0.15, 0.09], "r_iron", 6)


def tile(s, look):
    """Only carries the bridge's texture: build() gives it its material."""
    s.k.box((4, 4, 0.2), (0, 0, 0.1), "r_white", 0)


PIECES = {"BridgeBoards": boards, "BridgeGantry": gantry, "BridgeGate": gate, "BridgeLine": line, "BridgeSkin": tile, "BridgeSwing": swing, "BridgeTop": top}
for pack, looks in PACKS.items():
    WP.PROPS[pack] = {"Race_%s_%s" % (look, piece): (lambda s, f=f, look=look: f(s, look))
                      for look in looks for piece, f in PIECES.items() if not (look in NO_ROLLER and piece in ("BridgeGantry", "BridgeSwing"))}
RC.WEIGHT.update({"BridgeGantry": 0.6, "BridgeBoards": 1.15, "BridgeGate": 1.15, "BridgeLine": 1.0, "BridgeSkin": 0.0, "BridgeSwing": 1.0, "BridgeTop": 1.0})    # texture detail


def skin_path(look):
    return os.path.join(WP.OUT if WP.DRAFT else SA.TEX, "w1_racebridge_%s.png" % look.lower())


def build(pack):
    T.clear_scene()
    x, solids, tiles, weights = 0.0, [], [], []
    for name in WP.names_in(pack):
        parts, weight = WP.build_model(pack, name)
        pts = [v.co for o in parts.values() for v in o.data.vertices]
        x -= min(p.x for p in pts)
        for o in parts.values():
            o.location.x = x
            (tiles if "BridgeSkin" in name else solids).append(o)
            if "BridgeSkin" not in name:
                weights.append(weight)
        x += max(p.x for p in pts) + WP.GAP
        size = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        print("%-30s %5.1f x %5.1f x %5.1f  %6d tris" % (name, *size, sum(SA.tri_count(o) for o in parts.values())))
    WP.bake(solids, weights, "w1_%s" % pack.lower())
    for o in tiles:
        look = o.name.split("_")[2]
        o.data.materials.clear()
        o.data.materials.append(SA.tex_material("w1_racebridge_%s" % look.lower(), skin_path(look)))
        layer = o.data.uv_layers.new(name="UVMap")
        for loop in o.data.loops:
            co = o.data.vertices[loop.vertex_index].co
            layer.data[loop.index].uv = (co.x / 4 + 0.5, co.y / 4 + 0.5)
    bpy.context.scene.name = "W1Pack_" + pack
    bpy.ops.object.select_all(action="DESELECT")
    for o in solids + tiles:
        o.select_set(True)
    path = os.path.join(WP.OUT, "W1Pack_%s.glb" % pack)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("PACK %s: %.1f MB" % (pack, os.path.getsize(path) / 1e6), flush=True)
    WP.check(pack)


def preview(look):
    """The pieces of one look, side by side."""
    pack = next(p for p, looks in PACKS.items() if look in looks)
    T.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(WP.OUT, "W1Pack_%s.glb" % pack))
    neon = RC.flat("neon", GLOW[look], 2.2)
    spots = {"BridgeBoards": (-7.6, -3.2, 0.35), "BridgeGate": (-1.0, -2.4, 0.3), "BridgeTop": (4.4, -3.0, 0.3), "BridgeLine": (0, 6.5, 0), "BridgeSwing": (10.0, 1.5, 3.3)}
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        name, part = o.name.split("__")
        piece = name.split("_")[3]
        if name.split("_")[2] != look or piece not in spots:
            bpy.data.objects.remove(o)
            continue
        x, y, z = spots[piece]
        if part.startswith("Glow"):
            o.data.materials.clear()
            o.data.materials.append(neon)
        o.location = (x, y, z)
        o.rotation_mode = "XYZ"
        o.rotation_euler = (0, 0, -0.25 if piece in ("BridgeBoards", "BridgeGate") else 0)
    SA.setup_preview_scene((1280, 720), 8 if WP.DRAFT else 24)
    if look in RC.BRIGHT:
        bpy.context.scene.view_settings.exposure -= 0.8
    SA.render(os.path.join("/tmp/w1draft" if WP.DRAFT else SA.PREV, "race_bridge_%s.png" % look.lower()), (0, -27, 8.5), (0.6, 0, 3.0), 38)


if __name__ == "__main__":
    arg = lambda name: sys.argv[sys.argv.index(name) + 1].split(",") if name in sys.argv else None
    for pack in arg("--pack") or PACKS:
        if "--no-build" not in sys.argv:
            build(pack)
        if "--no-preview" not in sys.argv:
            for look in PACKS[pack]:
                if look in (arg("--only") or PACKS[pack]):
                    preview(look)
