"""The three leaderboards beside the spawn: little barn fronts with a big cream board, one for the most money, one for the most
money earned and one for the highest level.

    python assets/blender/leaderboards.py                      # bake, export, check, previews
    python assets/blender/leaderboards.py --draft              # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_Leaderboards.glb and assets/textures/leaderboards.png. How packs work is in decor_pack.py. They go with the
farms' gates and borrow their stones, iron, lanterns and letters (plot_gate.py). Prop_BoardMoney, Prop_BoardEarned and Prop_BoardLevel:
  Frame      the stones, posts, wall, roof and what stands at the foot. You bump into this one only.
  Board      the cream board. src/server/World/Leaderboards.luau writes on it: BOARD, ROWS and row() here have to match it.
  Rosettes   the fair ribbons of the first three. The game writes 1, 2 and 3 on them.
  Letters    the title.
  Crest      what the board is about, on the roof.
  Glow       the lanterns' glass, without a texture: neon in the game.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here. So no heaps of coins.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import plot_gate as G
import portal_sign as P  # noqa: F401  (its paints)
import village_props as V
from decor_pack import TAU, sol
from village_props import wood

T, R = Matrix.Translation, Matrix.Rotation

SCALE = 0.86                                                       # of everything below, in the file
PX = 4.5                                                           # middle of a post
BOARD = (7.7, 7.9)                                                 # the cream board, x and z
BOARD_Z = 5.75                                                     # its middle
BOARD_Y = -0.3                                                     # its face
ROW, TOP = 0.66, 0.12                                              # height of a row, and what is left free above the first
SIGN_Z, SIGN = 11.15, (7.5, 2.2)
EAVES, KNEE, RIDGE = (5.35, 9.95), (4.05, 12.75), (0.0, 14.5)      # the roof, x and z

D.B.PAINTS.update({
    "lb_money": wood((178, 52, 40), (212, 78, 56), "v", 0.9, (120, 36, 30), 0.8), "lb_money_r": wood((116, 40, 40), (150, 58, 50), "y", 9.0, grain=0.9),
    "lb_earned": wood((74, 132, 70), (110, 168, 92), "v", 0.9, (48, 92, 50), 0.8), "lb_earned_r": wood((46, 94, 58), (72, 124, 74), "y", 9.0, grain=0.9),
    "lb_level": wood((56, 112, 168), (90, 148, 200), "v", 0.9, (38, 78, 122), 0.8), "lb_level_r": wood((40, 74, 122), (62, 102, 154), "y", 9.0, grain=0.9),
    "lb_face": wood((246, 212, 164), (255, 230, 190), "h", 99.0, (204, 180, 140), 0.55),
    "lb_cream": wood((236, 222, 192), (252, 242, 218), "h", 9.0, grain=0.5),
    "lb_gold": sol((240, 176, 40), (255, 212, 88), 0.8), "lb_gold_d": sol((206, 134, 28), (232, 164, 48), 0.8), "lb_gold_l": sol((255, 220, 112), (255, 238, 164), 0.8),
    "lb_silver": sol((168, 180, 200), (206, 216, 230), 0.8), "lb_silver_d": sol((128, 140, 164), (156, 168, 190), 0.8),
    "lb_bronze": sol((196, 116, 64), (226, 150, 92), 0.8), "lb_bronze_d": sol((154, 84, 46), (184, 108, 62), 0.8),
    "lb_heart": sol((255, 248, 230), (255, 253, 244), 0.8), "lb_sack": sol((204, 166, 112), (232, 200, 148), 1.2), "lb_sack_d": sol((160, 116, 70), (186, 142, 92), 1.2),
    "lb_wheat": sol((234, 180, 64), (252, 212, 104), 1.0), "lb_wheat_l": sol((250, 210, 100), (255, 232, 146), 1.0), "lb_stalk": sol((206, 166, 74), (232, 196, 104), 1.0),
    "lb_ribbon": sol((190, 44, 44), (222, 70, 60), 0.8), "lb_blue": sol((40, 104, 196), (70, 142, 228), 0.8),
})
for _k in ("lb_gold", "lb_gold_l", "lb_gold_d", "lb_silver", "lb_silver_d", "lb_bronze", "lb_bronze_d", "lb_heart"):
    D.B.FINISH[_k] = dict(ao_dist=0.2, ao_amt=0.25, edge_amt=0.1, top=0.0)
D.B.PAINTS["lb_title"] = sol((255, 244, 214), (255, 250, 232), 0.8)
D.B.FINISH["lb_title"] = dict(ao_dist=0.2, ao_amt=0.12, edge_amt=0.0, top=0.0)


def row(i):
    """The middle of row i, 1 at the top."""
    return BOARD_Z + BOARD[1] / 2 - TOP - ROW * (i - 0.5)


class Glowing:
    """A Kit that puts the lanterns' glass on a part of its own."""
    def __init__(self, k, glass):
        self.k, self.glass = k, glass

    def tube(self, *a, **b):
        self.k.tube(*a, **b)

    def lathe(self, prof, sides, key, **b):
        (self.glass if key == "lamp_glow" else self.k).lathe(prof, sides, "Glow" if key == "lamp_glow" else key, **b)


def starry(r, inner=0.5, n=5, turn=math.pi / 2):
    return [((r if i % 2 == 0 else r * inner) * math.cos(turn + math.pi * i / n), (r if i % 2 == 0 else r * inner) * math.sin(turn + math.pi * i / n)) for i in range(2 * n)]


def frame(s, rng, paint):
    k = s("Frame")
    for x in (-PX, PX):
        D.moved(k, T((x, 0.1, 0)) @ Matrix.Scale(0.62, 4), lambda q: G.footing(q, rng, 0.0))
        k.box((0.8, 0.8, EAVES[1] - 0.8), (x, 0.1, 0.95 + (EAVES[1] - 0.8) / 2), "gate_v", 0.1)
        G.band(k, x, 0.1, 1.45, 0.4, 0.26)
        G.band(k, x, 0.1, 9.45, 0.4, 0.2)
    # behind the board, and the board's rim
    w, h = BOARD
    k.box((w + 0.9, 0.3, h + 0.7), (0, 0.12, BOARD_Z), "gate_d", 0.04)
    for z in (-1, 1):
        k.box((w + 0.6, 0.5, 0.32), (0, -0.2, BOARD_Z + z * (h / 2 + 0.14)), "sign_rim", 0.08, 2)
    for x in (-1, 1):
        k.box((0.32, 0.5, h + 0.1), (x * (w / 2 + 0.14), -0.2, BOARD_Z), "sign_rimv", 0.08, 2)
        for z in (-1, 1):
            k.box((0.52, 0.58, 0.52), (x * (w / 2 + 0.14), -0.2, BOARD_Z + z * (h / 2 + 0.14)), "gate_d", 0.07, 2)
            G.bolt(k, T((x * (w / 2 + 0.14), -0.48, BOARD_Z + z * (h / 2 + 0.14))) @ G.FRONT, 0.12, "gate_shoe")
    # the barn's gable and its roof
    wall = [(-5.2, 9.85), (5.2, 9.85), (5.2, 10.1), (KNEE[0] - 0.05, KNEE[1] - 0.08), (0, RIDGE[1] - 0.08), (-KNEE[0] + 0.05, KNEE[1] - 0.08), (-5.2, 10.1)]
    G.face(k, wall, -0.25, 0.55, paint, 0.04)
    k.box((10.2, 1.05, 0.36), (0, 0.12, 9.92), "lb_cream", 0.06)
    line = [(-EAVES[0], EAVES[1]), (-KNEE[0], KNEE[1]), RIDGE, KNEE, EAVES]
    for a, b in zip(line, line[1:]):
        a, b = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
        d = (b - a).normalized()
        n = Vector((-d.z, 0, d.x))
        long = (b - a).length
        for i in range(3):                                         # planks that overlap like shingles, downhill
            f0, f1 = i / 3, (i + 1) / 3
            if a.z < b.z:
                p, q = a + d * long * f0, a + d * long * f1
                low, high = p, q
            else:
                p, q = a + d * long * f0, a + d * long * f1
                low, high = q, p
            y = 0.12
            r = lambda c, e: c + n * e
            k.loft([[(v.x, y + side, v.z) for v in (r(low, 0.0), r(low, 0.3), r(high, 0.18), r(high, 0.0))] for side in (-1.0, 1.0)], paint + "_r", bevel=0.03)
        for side in (-0.98,):                                      # the cream edge you see from the front
            k.loft([[(v.x, 0.12 + e, v.z) for v in (a - n * 0.24 - d * 0.03, a + n * 0.02 - d * 0.05, b + n * 0.02 + d * 0.05, b - n * 0.24 + d * 0.03)] for e in (side - 0.06, side + 0.12)], "lb_cream", bevel=0.02)
    for x, z in ((-KNEE[0], KNEE[1]), RIDGE, KNEE):                # over the joints of the cream edge
        k.box((0.52, 0.16, 0.52), (x * 0.985, -0.95, z - 0.12), "lb_cream", 0.05, M=None)
    k.box((0.75, 2.2, 0.32), (0, 0.12, RIDGE[1] + 0.2), "gate_d", 0.08)
    # brackets and lanterns under the eaves
    for x in (-1, 1):
        G.lantern(Glowing(k, s("Glow")), x * 5.1, 9.72)
    # the plate the title is on
    w, h = SIGN
    move = lambda pts: [(x, z + SIGN_Z) for x, z in pts]
    G.face(k, move(G.plaque(w / 2, h / 2, 0.42)), -0.62, -0.2, "sign_rim", 0.06)
    G.face(k, move(G.plaque(w / 2 - 0.2, h / 2 - 0.2, 0.36)), -0.7, -0.5, "gate_d", 0.03)


def board(s):
    w, h = BOARD
    k = s("Board")
    k.box((w, 0.2, h), (0, BOARD_Y + 0.1, BOARD_Z), "lb_face", 0.0)
    f = s("Frame")
    f.box((w - 0.02, 0.16, 0.12), (0, BOARD_Y - 0.05, row(10) - ROW / 2 - 0.02), "sign_rim", 0.03)     # your own row is under it


def rosettes(s):
    k = s("Rosettes")
    for i, metal in enumerate(("lb_gold", "lb_silver", "lb_bronze")):
        M = T((-BOARD[0] / 2 + 0.5, BOARD_Y, row(i + 1) + 0.04)) @ G.FRONT
        for q in (-1, 1):                                          # the two tails
            tail = [(q * 0.02, -0.1), (q * 0.2, -0.1), (q * 0.27, -0.36), (q * 0.17, -0.31), (q * 0.09, -0.38)]
            k.prism(tail if q > 0 else tail[::-1], 0.0, 0.04, metal + "_d", "X", 0.0, M=M @ Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
        n = 28
        rim = [[((0.31 if j % 2 else 0.275) * f * math.cos(TAU * j / n), (0.31 if j % 2 else 0.275) * f * math.sin(TAU * j / n), z) for j in range(n)] for f, z in ((1, 0.03), (1, 0.06), (0.7, 0.09))]
        k.loft([[M @ Vector(p) for p in r] for r in rim], metal)
        k.lathe([(0.225, 0.085), (0.225, 0.11), (0.2, 0.125), (0.0, 0.125)], 24, "lb_heart", M=M, caps=False)


def title(s, small, big, size):
    k = s("Letters")
    def line(text, height, z):
        spaces = lambda t: sum(0.32 if c == " " else G.SHAPES[c]["w"] for c in t) * height
        x = -spaces(text) / 2
        for c in text:
            if c != " ":
                start = len(k.bm.faces)
                D.moved(k, T((x, -0.69, SIGN_Z + z)) @ Matrix.Diagonal((height, 1.1, height, 1)), lambda q: G.letter(q, G.SHAPES[c]["rings"], (0, 0, 0)))
                k.bm.faces.ensure_lookup_table()
                for f in list(k.bm.faces)[start:]:
                    f.material_index = k.mi("lb_title")
            x += (0.32 if c == " " else G.SHAPES[c]["w"]) * height
    line(small, 0.5, 0.34)
    line(big, size, -0.84)


def coin(k, M, r, thick=0.16):
    """Upright, a star on both faces."""
    k.lathe([(0.0, -thick), (r * 0.8, -thick), (r * 0.84, -thick * 1.35), (r * 0.96, -thick * 1.35), (r, -thick), (r, thick), (r * 0.96, thick * 1.35), (r * 0.84, thick * 1.35), (r * 0.8, thick), (0.0, thick)],
            32, "lb_gold", M=M @ G.FRONT, caps=False)
    for side in (0, math.pi):
        F = M @ R(side, 4, "Z") @ G.FRONT
        k.loft([[F @ Vector((x * f, y * f, z)) for x, y in starry(r * 0.6)] for f, z in ((1, thick - 0.01), (1, thick + 0.05), (0.86, thick + 0.09))], "lb_gold_l")


def crest_money(s, rng):
    """A full money sack with a coin on it."""
    k = s("Crest")
    z = RIDGE[1] + 0.34
    k.lathe([(0.0, 0.0), (0.85, 0.02), (1.12, 0.3), (1.18, 0.75), (1.02, 1.25), (0.66, 1.66), (0.4, 1.84), (0.38, 1.94)], 22, "lb_sack", at=(0, 0.1, z), caps=False)
    n = 18
    top = [[((r + (0.06 if j % 2 else -0.06) * f) * math.cos(TAU * j / n), 0.1 + (r + (0.06 if j % 2 else -0.06) * f) * math.sin(TAU * j / n), z + h) for j in range(n)] for r, h, f in ((0.38, 1.92, 0.3), (0.52, 2.16, 0.8), (0.68, 2.36, 1.0), (0.5, 2.3, 1.0), (0.2, 2.1, 0.5))]
    k.loft(top, "lb_sack")
    k.lathe([(0.4, 1.8), (0.49, 1.84), (0.49, 1.97), (0.4, 2.01)], 18, "lb_ribbon", at=(0, 0.1, z), closed=True)
    coin(k, T((0, -1.0, z + 0.76)) @ R(math.radians(-8), 4, "X"), 0.62, 0.1)
    for x, lean, r in ((-1.62, 14, 0.66), (1.62, -14, 0.66)):      # one coin leaning on each side
        coin(k, T((x, 0.1, z + r * 0.98)) @ R(math.radians(lean), 4, "Y"), r, 0.13)


def crest_earned(s, rng):
    """A sheaf of wheat tied with a ribbon: what a farm earns its money with."""
    k = s("Crest")
    z = RIDGE[1] + 0.3
    stalks = []
    for j in range(17):
        a = (j - 8) / 8
        y = 0.1 + (0.28 if j % 2 else -0.24) * (1 - abs(a) * 0.4)
        tip = Vector((a * 1.45, y * 1.7, z + 2.75 - 0.75 * a * a + (0.12 if j % 3 == 0 else 0)))
        stalks.append((Vector((-a * 0.62, 0.1 + (y - 0.1) * 0.7, z)), Vector((a * 0.2, 0.1 + (y - 0.1) * 0.5, z + 1.0)), tip))
    for foot, waist, tip in stalks:
        k.tube(D.curve([foot, waist, waist.lerp(tip, 0.5) + Vector((tip.x * 0.06, 0, 0.05)), tip], 7), 0.055, "lb_stalk", 6)
        d = (tip - waist).normalized()
        side = d.cross(Vector((0, 1, 0))).normalized()
        for g in range(4):                                         # an ear: pointed grains, two by two
            at = tip - d * (0.62 - g * 0.23)
            for q in (-1, 1):
                end = at + d * 0.36 + side * q * 0.17
                k.tube([at, at.lerp(end, 0.45) + side * q * 0.045, end], [0.035, 0.1, 0.012], "lb_wheat" if (g + (q > 0)) % 2 else "lb_wheat_l", 7)
        k.tube([tip + d * 0.02, tip + d * 0.26, tip + d * 0.5], [0.05, 0.09, 0.01], "lb_wheat_l", 7)
    k.lathe([(0.3, 0.84), (0.44, 0.86), (0.46, 1.0), (0.44, 1.14), (0.3, 1.16)], 18, "lb_ribbon", at=(0, 0.1, z), closed=True)
    coin(k, T((0, -0.5, z + 1.0)), 0.52, 0.09)
    for q in (-1, 1):                                              # the ribbon's ends
        k.loft([[(q * x - 0.13, y, h), (q * x + 0.13, y, h), (q * x + 0.13, y + 0.05, h), (q * x - 0.13, y + 0.05, h)] for x, y, h in ((0.28, -0.42, z + 0.95), (0.42, -0.5, z + 0.6), (0.6, -0.52, z + 0.22))], "lb_ribbon")


def crest_level(s, rng):
    """A winner's cup with a star, and a blue ribbon round its foot."""
    k = s("Crest")
    z = RIDGE[1] + 0.34
    k.box((1.5, 1.15, 0.42), (0, 0.1, z + 0.21), "gate_d", 0.08, 2)
    k.lathe([(0.0, 0.42), (0.58, 0.42), (0.6, 0.52), (0.3, 0.66), (0.17, 0.86), (0.2, 1.0), (0.44, 1.12), (0.82, 1.42), (0.98, 1.86), (1.02, 2.4), (1.12, 2.46), (1.12, 2.58), (1.0, 2.6), (0.9, 2.5), (0.78, 1.9), (0.0, 1.5)],
            28, "lb_gold", at=(0, 0.1, z), caps=False)
    for q in (-1, 1):
        k.tube(D.curve([(q * 0.94, 0.1, z + 2.24), (q * 1.4, 0.1, z + 2.34), (q * 1.58, 0.1, z + 1.96), (q * 1.32, 0.1, z + 1.54), (q * 0.78, 0.1, z + 1.42)], 12), 0.1, "lb_gold_d", 8)
    F = T((0, -0.88, z + 1.98)) @ R(math.radians(5), 4, "X") @ G.FRONT
    k.loft([[F @ Vector((x * f, y * f, h)) for x, y in starry(0.52)] for f, h in ((1, -0.12), (1, 0.05), (0.84, 0.12))], "lb_heart")
    # a big star standing in the cup
    F = T((0, 0.1, z + 3.02)) @ G.FRONT
    k.loft([[F @ Vector((x * f, y * f, h)) for x, y in starry(0.78, 0.52)] for f, h in ((0.8, -0.24), (1, -0.13), (1, 0.13), (0.8, 0.24))], "lb_gold_l")
    k.lathe([(0.2, 0.92), (0.3, 0.86), (0.3, 1.0), (0.2, 1.0)], 14, "lb_blue", at=(0, 0.1, z), closed=True)


def bale(k, M):
    k.box((2.3, 1.25, 1.15), (0, 0, 0.575), "hay_a", 0.12, 2, M=M)
    for x in (-0.6, 0.6):
        k.box((0.09, 1.29, 1.19), (x, 0, 0.58), "twine", 0.02, M=M)


def foot_money(s, rng):
    k = s("Frame")
    bale(k, T((-3.35, -1.25, 0)) @ R(0.14, 4, "Z"))
    # a money box with its lid open on the other side
    M = T((3.3, -1.2, 0)) @ R(-0.16, 4, "Z")
    k.box((1.9, 1.15, 0.85), (0, 0, 0.425), "crate_a", 0.07, M=M)
    for x in (-0.62, 0.62):
        k.box((0.2, 1.21, 0.89), (x, 0, 0.43), "gate_iron", 0.03, M=M)
    k.box((0.34, 0.1, 0.36), (0, -0.6, 0.66), "gate_shoe", 0.03, M=M)
    lid = M @ T((0, 0.5, 0.85)) @ R(math.radians(-68), 4, "X")
    k.box((1.9, 1.15, 0.24), (0, -0.55, 0.12), "crate_a", 0.07, M=lid)
    for x in (-0.62, 0.62):
        k.box((0.2, 1.19, 0.29), (x, -0.55, 0.12), "gate_iron", 0.03, M=lid)
    for x, a in ((-0.42, 16), (0.36, -10)):
        coin(k, M @ T((x, 0.02, 0.95)) @ R(math.radians(a), 4, "Y"), 0.42, 0.08)


def foot_earned(s, rng):
    k = s("Frame")
    bale(k, T((3.35, -1.25, 0)) @ R(-0.12, 4, "Z"))
    for at, r in (((-3.75, -1.15, 0), 0.72), ((-2.35, -1.35, 0), 0.52)):
        V.pumpkin(k, rng, at, r)


def foot_level(s, rng):
    k = s("Frame")
    bale(k, T((-3.35, -1.25, 0)) @ R(0.1, 4, "Z"))
    # a dumbbell for strength
    M = T((3.2, -1.3, 0.52)) @ R(-0.2, 4, "Z")
    k.cyl(0.1, 1.9, M @ Vector((-0.95, 0, 0)), "gate_iron", 10, "X")
    for x in (-0.72, 0.72):
        for off, r in ((0, 0.52), (0.2 if x > 0 else -0.2, 0.38)):
            k.lathe([(0.0, -0.09), (r, -0.09), (r, 0.09), (0.0, 0.09)], 8, "gate_iron" if off == 0 else "lb_blue", M=M @ T((x + off, 0, 0)) @ R(math.pi / 2, 4, "Y") @ R(math.pi / 8, 4, "Z"), caps=False)


def stand(paint, small, big, size, crest, foot):
    def build(kits, rng):
        used = {}
        def s(part):
            used[part] = kits(part)
            return used[part]
        frame(s, rng, paint)
        board(s)
        rosettes(s)
        title(s, small, big, size)
        crest(s, rng)
        foot(s, rng)
        for k in used.values():
            for v in k.bm.verts:
                v.co *= SCALE
    return build


MODELS = {
    "BoardMoney": stand("lb_money", "MOST", "MONEY", 0.98, crest_money, foot_money),
    "BoardEarned": stand("lb_earned", "MOST MONEY", "EARNED", 0.98, crest_earned, foot_earned),
    "BoardLevel": stand("lb_level", "HIGHEST", "LEVEL", 0.98, crest_level, foot_level),
}
PLAIN = {"Glow": (255, 222, 140)}
PACK = D.Pack("Leaderboards", {"leaderboards": MODELS}, {n: (10.3, 3.9, 16.6) for n in MODELS}, {}, PLAIN,
              {"Letters": 1.3, "Rosettes": 2.5, "Crest": 1.6}, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def words(at):
    """Example words on the boards of the preview: a picture of each, drawn by leaderboards_words.py."""
    import leaderboards_words as W
    for (x, y, yaw), png in zip(at, W.draw()):
        w, h = BOARD[0] * SCALE, BOARD[1] * SCALE
        me = bpy.data.meshes.new("words")
        me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for d, q in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            d.uv = q
        o = bpy.data.objects.new("words", me)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = T((x, y, 0)) @ R(yaw, 4, "Z") @ T((0, BOARD_Y * SCALE - 0.13, BOARD_Z * SCALE))
        o.visible_shadow = False
        m = bpy.data.materials.new("words")
        tree = m.node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(png)
        b = tree.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 1.0
        tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
        tree.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        me.materials.append(m)


def previews(pack):
    r = math.radians
    at = [(-10.6, -1.5, r(12)), (0, 0, 0), (10.6, -1.5, r(-12))]
    for name, res, eye, to, lens in (("leaderboards_lineup", (1800, 1100), (0, -41, 7.5), (0, 0, 7.4), 44), ("leaderboards_closeup", (1300, 1400), (-1.5, -21, 6.2), (0, 0, 7.6), 40)):
        D.scene(res)
        pack.load(dict(zip(("BoardMoney", "BoardEarned", "BoardLevel"), at)))
        words(at)
        D.shot(name, eye, to, lens)


if __name__ == "__main__":
    PACK.main(previews)
