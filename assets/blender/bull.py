"""The mechanical bull: its eighteen looks, the yard's arch, the control box and the rider's hat, as three packs to import.

    python assets/blender/bull.py                  # assets/World1/W1Pack_Bull.glb, W1Pack_BullWest.glb, W1Pack_BullMore.glb + textures + preview
    python assets/blender/bull.py --draft          # quick low-quality run into /tmp/w1draft
Options: --pack Bull, BullWest or BullMore (just that one), --no-preview, --only-preview

BullWest holds the three plain western bulls, BullMore the second bull of each zone. ORDER below is which look belongs to which tier; the game has the same
list in src/shared/Training/BullModels.luau.

Pack rules are those of world1_packs.py (meshes named <Model>__<Part>, models in a row along +X in alphabetical order,
fronts facing -Y). Every bull is made of the same parts, and the game (src/client/Training/BullLook.luau) joins them with
Motor6Ds at JOINTS, so they all play the same clips (assets/animation/bull_rig.py):

    Pad     the mat it stands on; round, centred on the model's origin, so the game can find the origin
    Ring    the fence behind it
    Turn    turntable and sleeve         Piston  the shiny rod in it
    Body    trunk, saddle, handle        Tail
    Head    neck, skull, horns, sockets  Jaw     EyeL, EyeR  (glowing red, they roll about in the sockets)
    GlowPad, GlowBody, GlowHead          glowing trim that some looks have
    Glow2Pad, Glow2Body, ...             the same in the look's second colour
    WingL, WingR                         wings, which beat by themselves (clip Bull_Wings)
    Orbit                                what floats round the bull; turns about the upright line through its joint (clip Bull_Orbit)
    Halo                                 what stands behind the rider; turns like a wheel about the line through its joint from nose to tail
                                         (all four can have Glow and Glow2 parts too: GlowWingL, Glow2Halo)

The eighteen bulls of World 2 are in bull_w2/, made by the same rules.

Keep JOINTS the same as Shared/Training/BullRig.luau (there x = -x, y = z, z = y, because the game faces -Z).
"""
import math
import os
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

JOINTS = {
    "Turn": (0, 0, 0.5), "Piston": (0, 0, 0.5), "Body": (0, 0, 2.35), "Tail": (0, 2.72, 3.95),
    "Head": (0, -2.05, 3.95), "Jaw": (0, -3.35, 3.78), "EyeR": (-0.47, -3.8, 4.62), "EyeL": (0.47, -3.8, 4.62),
    "WingR": (-0.95, 1.45, 4.3), "WingL": (0.95, 1.45, 4.3), "Orbit": (0, 0, 3.6), "Halo": (0, 2.6, 6.6),
}
SEAT = (0, 0.35, 4.62)       # where the rider sits
GRIP = (0, -0.72, 5.0)       # the handle their left hand holds
NOSTRILS = ((-0.27, -4.98, 3.98), (0.27, -4.98, 3.98))

pl = lambda c0, c1, gap, w=0.5, mode="v", grain=0.3: ("planks", dict(c0=c0, c1=c1, w=w, mode=mode, gap=gap, grain=grain))
B.PAINTS.update({
    "rust": sol((150, 84, 52), (206, 128, 78), 1.3), "rust_dark": sol((104, 62, 46), (146, 90, 62), 1.2),
    "tin": sol((142, 150, 154), (190, 198, 198), 0.9), "tin_blue": sol((92, 134, 150), (134, 176, 186), 1.0),
    "steel_d": sol((84, 92, 106), (126, 136, 152), 0.6), "steel_l": sol((168, 178, 190), (226, 234, 240), 0.5),
    "socket": sol((26, 22, 28), (44, 38, 46)), "rubber": sol((48, 48, 56), (74, 74, 84)),
    "eye": sol((255, 40, 28), (255, 60, 40), 0.3), "tooth": sol((236, 228, 206), (255, 250, 236)),
    "horn": sol((214, 194, 160), (250, 240, 216), 0.6), "horn_tip": sol((92, 74, 62), (128, 104, 86)),
    "hide": sol((126, 74, 44), (170, 106, 64), 0.8), "hide_l": sol((206, 164, 116), (236, 204, 160), 0.8),
    "saddle": sol((160, 50, 42), (200, 78, 60), 0.6), "saddle_d": sol((92, 56, 38), (128, 82, 54), 0.6),
    "blanket": pl((62, 128, 134), (90, 160, 160), (240, 206, 120), 0.36, "h"),
    "vinyl_red": sol((176, 58, 50), (212, 88, 70), 0.6), "vinyl_cream": sol((230, 214, 180), (252, 242, 216), 0.6),
    "gold": sol((214, 158, 56), (255, 222, 122), 0.7), "brassy": sol((186, 132, 58), (238, 192, 104), 0.7),
    "hazard": pl((244, 190, 52), (255, 212, 84), (58, 56, 60), 0.9), "plate": sol((106, 114, 128), (150, 158, 172), 1.0),
    "ink": sol((38, 34, 48), (66, 60, 80), 0.7), "ink_l": sol((74, 66, 92), (106, 96, 128), 0.7),
    "bandana": sol((186, 36, 48), (226, 66, 70), 0.5), "bandana_dot": sol((250, 240, 226), (255, 250, 240)),
    "neon_pink": sol((255, 60, 170), (255, 90, 190), 0.3), "neon_teal": sol((40, 240, 230), (90, 255, 244), 0.3),
    "obsidian": sol((44, 32, 36), (84, 62, 64), 0.9), "obsidian_l": sol((92, 62, 58), (136, 92, 80), 0.9),
    "lava": sol((255, 110, 20), (255, 190, 60), 1.6), "ember": sol((206, 62, 26), (250, 120, 44), 1.0),
    "pearl": sol((212, 220, 238), (252, 252, 255), 0.5), "royal": sol((52, 78, 168), (92, 126, 220), 0.7),
    "bolt": sol((90, 220, 255), (190, 250, 255), 0.6), "cloud": sol((214, 226, 246), (255, 255, 255), 0.8),
    "felt_hat": sol((150, 102, 62), (196, 144, 94), 0.6), "hat_band": sol((160, 50, 42), (200, 78, 60)),
    "stave": pl((158, 106, 62), (204, 150, 96), (92, 60, 38), 0.5, "h", 0.8), "hoop": sol((70, 72, 82), (112, 116, 128), 0.8),
    "cow_red": sol((136, 66, 40), (176, 96, 60), 0.6), "cow_white": sol((238, 230, 214), (255, 252, 242), 0.5),
    "cow_black": sol((40, 36, 38), (70, 64, 66), 0.6), "leather": sol((150, 92, 48), (194, 132, 78), 0.6),
    "flag_red": sol((196, 44, 44), (228, 72, 64), 0.4), "flag_blue": sol((44, 76, 140), (74, 112, 184), 0.4),
    "serape": pl((176, 62, 48), (206, 88, 64), (244, 222, 178), 0.4, "h"), "quilt": pl((46, 78, 140), (70, 106, 174), (246, 240, 226), 0.5, "h"),
    "trac_green": sol((48, 118, 58), (84, 162, 78), 0.6), "trac_yellow": sol((230, 172, 40), (255, 214, 84), 0.6),
    "bison": sol((116, 76, 50), (156, 108, 72), 1.0), "bison_d": sol((80, 54, 40), (124, 86, 60), 1.2),
    "fair_pink": sol((226, 92, 138), (252, 142, 176), 0.5), "fair_purple": sol((92, 48, 140), (138, 84, 190), 0.6),
    "fair_stripe": pl((50, 84, 158), (74, 112, 190), (250, 236, 206), 0.5, "h"),
    "cact": sol((62, 122, 70), (106, 164, 92), 0.9), "cact_l": sol((112, 168, 92), (156, 204, 120), 0.8), "cact_d": sol((42, 92, 60), (72, 126, 78), 0.8),
    "adobe": sol((182, 104, 70), (218, 144, 100), 0.8), "r_sandy": sol((222, 182, 122), (244, 212, 156), 0.8),
    "ice": sol((130, 196, 232), (206, 238, 252), 0.6), "ice_deep": sol((66, 134, 198), (122, 186, 230), 0.6), "snow": sol((226, 238, 250), (255, 255, 255), 0.5),
    "nordic": pl((44, 92, 158), (62, 114, 182), (236, 246, 255), 0.45, "h"),
    "bone_w": sol((222, 210, 184), (252, 246, 228), 0.7), "bone_d": sol((168, 150, 120), (206, 190, 158), 0.7), "ghost": sol((180, 90, 255), (214, 150, 255), 0.4),
    "spook": sol((92, 50, 130), (134, 82, 176), 0.6), "grave": sol((70, 64, 80), (102, 96, 114), 0.9), "grave_l": sol((126, 122, 138), (172, 168, 184), 0.9),
    "drag": sol((38, 132, 84), (82, 184, 116), 0.6), "drag_d": sol((22, 88, 66), (48, 128, 86), 0.6), "drag_l": sol((150, 196, 96), (204, 232, 142), 0.6),
    "drag_glow": sol((150, 255, 90), (200, 255, 140), 0.4), "castle_st": sol((128, 122, 140), (178, 172, 186), 0.9), "castle_dk": sol((86, 80, 98), (124, 118, 138), 0.9),
    "ruby_g": sol((190, 30, 60), (250, 90, 110), 0.5),
    "cos": sol((34, 24, 84), (62, 42, 124), 0.7), "cos_l": sol((84, 60, 160), (126, 94, 206), 0.7), "cos_pink": sol((196, 70, 170), (246, 126, 208), 0.7),
    "cos_blue": sol((48, 106, 206), (98, 170, 246), 0.7), "starlight": sol((255, 214, 110), (255, 240, 180), 0.4), "moon_g": sol((186, 184, 204), (226, 224, 238), 0.7),
    "panel": pl((60, 128, 126), (86, 158, 152), (40, 92, 94), 0.8),
})
for _k in ("eye", "neon_pink", "neon_teal", "lava", "bolt", "ghost", "drag_glow", "starlight"):
    B.FINISH[_k] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def oval(y, cz, hw, hh, n=18, p=2.5, cx=0.0):
    """A soft-cornered ring across the body at y."""
    out = []
    for i in range(n):
        a = TAU * (i + 0.5) / n
        c, s = math.cos(a), math.sin(a)
        out.append(V(cx + math.copysign(abs(c) ** (2 / p), c) * hw, y, cz + math.copysign(abs(s) ** (2 / p), s) * hh))
    return out


# y, centre height, half width, half height: from the rump to the neck
TRUNK = [(2.86, 3.62, 0.45, 0.5), (2.62, 3.58, 0.88, 0.86), (1.9, 3.5, 1.2, 1.1), (1.0, 3.44, 1.14, 1.0), (0.2, 3.42, 1.1, 0.98),
         (-0.6, 3.46, 1.18, 1.06), (-1.35, 3.62, 1.36, 1.36), (-1.95, 3.78, 1.2, 1.26), (-2.35, 3.86, 0.92, 0.98)]
SKULL = [(-1.95, 3.9, 0.74, 0.84), (-2.6, 4.28, 0.76, 0.8), (-3.05, 4.44, 0.86, 0.8), (-3.5, 4.44, 0.84, 0.68), (-3.95, 4.24, 0.64, 0.5),
         (-4.4, 4.1, 0.58, 0.42), (-4.8, 4.02, 0.6, 0.4), (-4.95, 4.0, 0.46, 0.28)]


def at_y(rings, y):
    rings = sorted(rings)
    for a, b in zip(rings, rings[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return [a[i] + (b[i] - a[i]) * t for i in range(1, 4)]
    return list(rings[0][1:] if y < rings[0][0] else rings[-1][1:])


def shell(k, rings, y0, y1, key, out=0.06, steps=4, p=2.5):
    """A jacket over part of a loft, `out` studs proud of it: hoops, plates, blankets."""
    rows = []
    for i in range(steps + 1):
        y = y0 + (y1 - y0) * i / steps
        cz, hw, hh = at_y(rings, y)
        rows.append(oval(y, cz, hw + out, hh + out, p=p))
    k.loft(rows, key)


def on_trunk(y, a, out=0.0, rings=TRUNK, p=2.5):
    """Point on the surface at y; a = 0 is the top, +90 the +x side."""
    cz, hw, hh = at_y(rings, y)
    s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
    return V(math.copysign(abs(s) ** (2 / p), s) * (hw + out), y, cz + math.copysign(abs(c) ** (2 / p), c) * (hh + out))


def dot(k, at, r, key, n=6):
    k.lathe([(0, -r * 0.7), (r * 0.8, -r * 0.45), (r, 0), (r * 0.8, r * 0.45), (0, r * 0.7)], n, key, at=at)


def rivets(k, y, angles, key, r=0.07, rings=TRUNK, out=0.06):
    for a in angles:
        for s in (1, -1):
            dot(k, on_trunk(y, a * s, out, rings), r, key)


def gear(k, at, r, t, teeth, key, hub, axis="X"):
    M = Matrix.Translation(at) @ (Matrix.Rotation(math.pi / 2, 4, "Y") if axis == "X" else Matrix.Rotation(math.pi / 2, 4, "X") if axis == "Y" else Matrix.Identity(4))
    k.lathe([(r * 0.86, -t / 2), (r * 0.86, t / 2)], max(12, teeth), key, M=M)
    for i in range(teeth):
        k.box((r * 0.26, r * 0.24, t * 0.9), (r * 0.92, 0, 0), key, 0.02, M=M @ Matrix.Rotation(TAU * i / teeth, 4, "Z"))
    k.lathe([(r * 0.34, -t * 0.8), (r * 0.34, t * 0.8), (0, t * 0.95)], 10, hub, M=M)


def curve(pts, per=4):
    out, pts = [], [Vector(p) for p in pts]
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(per):
            t = j / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [pts[-1]]


def horn(k, pts, r0, key, tip, tip_from=0.72, sides=10):
    """Both horns; pts for the +x one."""
    for s in (1, -1):
        c = curve([(x * s, y, z) for x, y, z in pts])
        n = len(c) - 1
        rad = [r0 * (1 - 0.88 * (i / n) ** 1.3) for i in range(n + 1)]
        m = int(n * tip_from)
        k.tube(c[:m + 1], rad[:m + 1], key, sides)
        k.tube(c[m:], [r * 1.04 for r in rad[m:]], tip, sides)


def arc(r, a0, a1, n):
    """Angles measured from the front (-Y), so 180 is straight behind."""
    return [(math.sin(math.radians(a0 + (a1 - a0) * i / n)) * r, -math.cos(math.radians(a0 + (a1 - a0) * i / n)) * r) for i in range(n + 1)]


RING_R, RING_FROM, RING_TO = 6.75, 62, 298


# ---------------------------------------------------------------------------
# What every bull has
# ---------------------------------------------------------------------------
def base_bull(s, t):
    turn, piston, body, head, jaw, tail = (s.part(n) for n in ("Turn", "Piston", "Body", "Head", "Jaw", "Tail"))
    m, m2, h, h2, stud = t["metal"], t["metal2"], t["hide"], t["hide2"], t["stud"]

    # Turntable, sleeve with a rubber bellows, rod, and the yoke under the belly
    turn.lathe([(1.9, 0.42), (1.9, 0.72), (1.5, 0.86), (1.05, 0.9), (0.92, 1.1)], 24, m)
    for i in range(10):
        a = TAU * i / 10
        turn.cyl(0.13, 0.14, (math.cos(a) * 1.66, math.sin(a) * 1.66, 0.72), stud, 6)
    turn.lathe([(0.78, 1.0), (0.84, 1.12), (0.64, 1.22), (0.8, 1.34), (0.62, 1.44), (0.74, 1.55), (0.56, 1.62)], 18, "rubber")
    for a in (0.7, 2.4, 3.9, 5.5):
        turn.beam((math.cos(a) * 1.5, math.sin(a) * 1.5, 0.8), (math.cos(a) * 0.7, math.sin(a) * 0.7, 1.45), 0.24, 0.16, (0, 0, 1), m2, 0.03)
    piston.lathe([(0.42, 0.55), (0.42, 2.1), (0.5, 2.12), (0.5, 2.3)], 16, "steel_l")
    dot(piston, (0, 0, 2.35), 0.52, m2, 12)

    # Trunk
    body.loft([oval(*r) for r in TRUNK], h)
    shell(body, TRUNK, 2.1, 2.3, m, 0.07, 1)
    shell(body, TRUNK, -0.98, -0.76, m, 0.07, 1)
    rivets(body, 2.2, (15, 45, 75, 105, 135), stud)
    rivets(body, -0.87, (15, 40, 65, 90, 115, 140), stud)
    body.box((1.5, 1.9, 0.34), (0, 0.1, 2.44), m, 0.06)                 # belly plate over the yoke
    body.lathe([(0.72, 2.18), (0.8, 2.3), (0.8, 2.45)], 14, m2)
    for sx in (1, -1):                                                 # hoses from belly to chest
        body.tube(curve([(sx * 0.66, 0.7, 2.5), (sx * 1.1, 0.0, 2.36), (sx * 1.12, -0.9, 2.44), (sx * 0.82, -1.5, 2.56)]), 0.11, "rubber", 7)
        for y in (1.62, -1.45):                                        # stub legs: a haunch, and a capped joint
            w = 0.6 if y > 0 else 0.56
            body.lathe([(0.0, 0.52), (w * 0.8, 0.44), (w, 0.1), (w * 0.94, -0.45), (w * 0.72, -0.9)], 12, h,
                       M=Matrix.Translation((sx * 0.86, y, 3.1)) @ Matrix.Rotation(sx * -0.16, 4, "Y"))
            c = V(sx * 1.01, y, 2.2)
            body.lathe([(w * 0.78, -0.14), (w * 0.86, 0.0), (w * 0.78, 0.14)], 12, m, at=c)
            body.lathe([(w * 0.4, -0.3), (w * 0.44, -0.12)], 10, "steel_l", at=c)
    if t.get("gears", True):
        gear(body, (1.28, 1.72, 3.56), 0.46, 0.2, 10, m2, stud)
        gear(body, (-1.28, 1.72, 3.56), 0.46, 0.2, 10, m2, stud)

    # Saddle, girth and the handle
    shell(body, TRUNK, -0.55, 1.25, t["blanket"], 0.05, 5)
    k = body
    rows = []
    for y, z, w, rise in ((-0.5, 4.62, 0.52, 0.16), (-0.35, 4.56, 0.86, 0.1), (0.1, 4.46, 1.0, 0.1), (0.7, 4.48, 1.0, 0.13), (1.05, 4.66, 0.9, 0.2), (1.22, 4.86, 0.6, 0.2)):
        row = []
        for i in range(9):
            u = -1 + i / 4
            drop = 0.62 * abs(u) ** 2.6
            row.append(V(u * w * 1.12, y, z - drop + rise))
        for i in range(9):
            u = 1 - i / 4
            row.append(V(u * w * 1.05, y, z - 0.62 * abs(u) ** 2.6 - 0.1))
        rows.append(row)
    k.loft(rows, t["saddle"])
    k.tube(curve([(-0.82, 1.18, 4.66), (-0.5, 1.28, 4.98), (0, 1.32, 5.08), (0.5, 1.28, 4.98), (0.82, 1.18, 4.66)]), 0.13, t["saddle2"], 7)
    for x in (-0.36, 0.36):
        k.tube([(x, -0.72, 4.45), (x, -0.72, 4.9)], 0.09, m, 7)
    k.tube([(-0.44, -0.72, 4.98), (0.44, -0.72, 4.98)], 0.125, t["grip"], 8)
    for sx in (1, -1):                                                 # stirrup straps
        k.beam((sx * 1.2, 0.0, 4.1), (sx * 1.24, -0.12, 3.0), 0.26, 0.09, (1, 0, 0), t["saddle2"], 0.02)
        k.tube([(sx * 1.28 + math.cos(TAU * i / 10) * 0.05, -0.12 + math.cos(TAU * i / 10) * 0.3, 2.74 + math.sin(TAU * i / 10) * 0.28) for i in range(10)], 0.055, stud, 6, closed=True)

    # Head
    head.loft([oval(y, z, w, hh, p=2.7) for y, z, w, hh in SKULL], h)
    shell(head, SKULL, -2.28, -2.08, m, 0.06, 1)
    rivets(head, -2.18, (20, 60, 100, 140), stud, 0.06, SKULL)
    shell(head, SKULL, -4.86, -4.3, h2, 0.05, 3, 2.7)                   # muzzle
    for sx in (1, -1):
        M = Matrix.Translation((sx * 0.27, -4.92, 3.98)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        head.lathe([(0.17, -0.1), (0.21, 0.05), (0.13, 0.08), (0.11, -0.02)], 10, m, M=M, closed=True)
        head.lathe([(0.13, 0.0), (0, 0.01)], 10, "socket", M=M)
        x, y, z = JOINTS["EyeL"]
        M = Matrix.Translation((sx * x, y - 0.12, z)) @ Matrix.Rotation(sx * 0.32, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        head.lathe([(0.44, -0.55), (0.48, 0.16), (0.42, 0.24), (0.36, 0.16), (0.36, 0.02)], 16, m, M=M, caps=False)
        head.lathe([(0.365, 0.05), (0, 0.04)], 16, "socket", M=M)
        head.beam((sx * 0.08, -4.14, 4.86), (sx * 1.0, -3.88, 5.24), 0.46, 0.22, (0, -0.35, 1), t["brow"], 0.05)    # scowl
        if not t.get("ears", True):
            continue
        ear = [(sx * a, b, c) for a, b, c in ((0.72, -2.95, 4.86), (1.1, -2.98, 4.98), (1.5, -3.02, 4.86), (1.72, -3.04, 4.62))]
        head.tube(curve(ear, 3), [0.13, 0.18, 0.22, 0.25, 0.27, 0.26, 0.23, 0.18, 0.11, 0.04], h, 7)
        head.cyl(0.16, 0.16, (sx * 0.84, -3.0, 4.62) if sx > 0 else (sx * 0.84 - 0.16, -3.0, 4.62), stud, 8, "X")
    head.prism([(-0.42, 5.05), (0.42, 5.05), (0.3, 4.5), (0, 4.36), (-0.3, 4.5)], -4.2, -3.3, m, axis="Y", bevel=0.05)
    if t.get("ring", True):
        head.tube([(math.sin(TAU * i / 14) * 0.24, -5.08 - 0.05 * math.cos(TAU * i / 14), 3.7 + math.cos(TAU * i / 14) * 0.24) for i in range(14)], 0.055, stud, 6, closed=True)

    # Jaw
    jaw.loft([oval(y, z, w, hh, p=2.7) for y, z, w, hh in ((-3.2, 3.72, 0.5, 0.2), (-3.8, 3.6, 0.5, 0.17), (-4.4, 3.52, 0.5, 0.15), (-4.78, 3.5, 0.44, 0.13), (-4.88, 3.5, 0.3, 0.07))], h2)
    for sx in (1, -1):
        jaw.cyl(0.17, 0.12, (sx * 0.5 if sx > 0 else sx * 0.5 - 0.12, -3.38, 3.76), stud, 10, "X")
        for i in range(3):
            jaw.box((0.17, 0.15, 0.17), (sx * (0.1 + i * 0.13), -4.72 + i * 0.05, 3.68), "tooth", 0.02)

    if not t.get("own_tail"):                                         # own_tail: the look makes one itself
        plain_tail(tail, t)

    # Eyes: a glowing red lens on the front of an unseen ball round the joint
    for name in ("EyeL", "EyeR"):
        x, y, z = JOINTS[name]
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.copysign(0.32, x), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        s.part(name).lathe([(0.21, 0.24), (0.2, 0.31), (0.13, 0.37), (0, 0.39)], 14, "eye", M=M)


def plain_tail(tail, t):
    pts = curve([(0, 2.7, 3.95), (0, 3.15, 4.12), (0, 3.45, 3.7), (0, 3.55, 3.05), (0, 3.7, 2.5)], 3)
    tail.tube(pts, [0.15 - 0.006 * i for i in range(len(pts))], t["tail"], 7)
    tail.lathe([(0.05, 0.4), (0.2, 0.15), (0.24, -0.15), (0.14, -0.5), (0, -0.75)], 8, t["tuft"], M=Matrix.Translation((0, 3.72, 2.42)) @ Matrix.Rotation(0.2, 4, "X"))



def mat(s, edge, top, seam=None, r=6.4, h=0.5, segs=12):
    """The round mat: a fat cushioned rim and a flat top. Exactly round, so its middle is the bull's origin."""
    k = s.part("Pad")
    k.lathe([(r, 0.0), (r + 0.12, 0.22), (r - 0.05, h + 0.12), (r - 0.4, h + 0.2), (r - 0.75, h + 0.06), (r - 0.85, h - 0.1)], 48, edge, caps=False)
    k.lathe([(r - 0.8, h - 0.06), (2.05, h - 0.02), (2.0, 0.4), (0, 0.4)], 48, top, caps=False)
    if seam:
        for i in range(segs):
            a = TAU * i / segs
            d = V(math.cos(a), math.sin(a), 0)
            k.beam(d * 2.1 + V(0, 0, h - 0.02), d * (r - 0.75) + V(0, 0, h), 0.12, 0.08, (0, 0, 1), seam, 0.02)
    return k


# ---------------------------------------------------------------------------
# The plain western looks
# ---------------------------------------------------------------------------
def patch(k, y, a, ry, ra, key, rings=TRUNK, p=2.5, wob=0.0):
    """A patch of another colour lying on the hide, ry studs along the body and ra degrees round it."""
    def loop(q, out):
        pts = []
        for i in range(18):
            t = TAU * i / 18
            w = q * (1 + wob * math.sin(3 * t + y * 2))
            pts.append(on_trunk(y + math.cos(t) * ry * w, a + math.sin(t) * ra * w, out, rings, p))
        return pts
    k.loft([loop(1.0, -0.06), loop(1.0, 0.03), loop(0.7, 0.045), loop(0.35, 0.05), loop(0.04, 0.05)], key)


def socks(b, key):
    """White feet: a band round each stub leg."""
    for sx in (1, -1):
        for y in (1.62, -1.45):
            w = 0.6 if y > 0 else 0.56
            b.lathe([(w * 0.92, -0.2), (w * 1.02, -0.22), (w * 0.98, -0.5), (w * 0.8, -0.86)], 12, key,
                    M=Matrix.Translation((sx * 0.86, y, 3.1)) @ Matrix.Rotation(sx * -0.16, 4, "Y"))


def rails(r, pts, post, rail, zs, h=2.5, cap=None):
    for x, y in pts:
        r.box((0.42, 0.42, h), (x, y, h / 2), post, 0.05, rz=math.atan2(y, x))
        if cap:
            r.lathe([(0.3, 0), (0.32, 0.08), (0, 0.24)], 8, cap, at=(x, y, h))
    for a, c in zip(pts, pts[1:]):
        for z in zs:
            r.beam((a[0], a[1], z), (c[0], c[1], z), 0.3, 0.16, (a[0] + c[0], a[1] + c[1], 0), rail, 0.04)


def keg(k, at, r, h, key, hoop):
    k.lathe([(r * 0.84, 0), (r, h * 0.3), (r, h * 0.7), (r * 0.84, h), (r * 0.74, h), (r * 0.74, h - 0.08), (0, h - 0.08)], 16, key, at=at)
    for z in (0.18, 0.82):
        k.lathe([(r * 0.95, h * z - 0.07), (r * 0.97, h * z + 0.07)], 16, hoop, at=at)


def barrel(s):
    """1. The practice bull every ranch has: an oak barrel with hoops, a rope and a plank head."""
    base_bull(s, dict(metal="hoop", metal2="hoop", hide="stave", hide2="leather", stud="tin", brow="timber", blanket="burlap",
                      saddle="leather", saddle2="saddle_d", grip="rope", tail="rope", tuft="rope", ring=False))
    b, h = s.part("Body"), s.part("Head")
    for y in (-1.75, -1.35, 1.55):
        shell(b, TRUNK, y - 0.09, y + 0.09, "hoop", 0.06, 1)
    for i in range(4):                                                # a rope wound behind the handle
        y = -0.68 + i * 0.13
        b.tube([on_trunk(y, TAU * j / 20 * 57.2958, 0.08) for j in range(20)], 0.075, "rope", 6, closed=True)
    horn(h, [(0.55, -2.95, 5.0), (1.05, -3.0, 5.1), (1.42, -3.12, 5.36), (1.5, -3.25, 5.75)], 0.25, "horn", "horn_tip", 0.75)
    mat(s, "oak", "deck", None)
    r = s.part("Ring")
    for i, (x, y) in enumerate(arc(RING_R + 0.15, 74, 286, 6)):         # hay bales
        rz = math.atan2(y, x) + s.rng.uniform(-0.07, 0.07)
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rz, 4, "Z")
        r.box((1.35, 2.7, 1.35), (0, 0, 0.675), "hay", 0.14, M=M)
        for u in (-0.7, 0.7):
            r.box((1.4, 0.1, 1.4), (0, u, 0.68), "rope", 0.02, M=M)
        if i == 3:
            r.box((1.3, 2.5, 1.25), (0, 0.15, 1.95), "hay", 0.14, M=M @ Matrix.Rotation(0.16, 4, "Z"))
    for a in (60, 300):
        x, y = arc(RING_R, a, a, 1)[0]
        keg(r, (x, y, 0), 0.72, 1.8, "stave", "hoop")


def ranch(s):
    """3. Painted like the cattle: a red-brown Hereford with a white face, behind a white rail fence."""
    base_bull(s, dict(metal="steel_d", metal2="hoop", hide="cow_red", hide2="hide_l", stud="brassy", brow="cow_red", blanket="serape",
                      saddle="leather", saddle2="saddle_d", grip="saddle_d", tail="cow_red", tuft="cow_white"))
    b, h = s.part("Body"), s.part("Head")
    shell(h, SKULL, -4.32, -3.05, "cow_white", 0.035, 5, 2.7)
    for y, a, ry, ra in ((2.05, 38, 0.42, 24), (1.6, -62, 0.34, 26), (-1.55, -48, 0.4, 20), (-1.5, 100, 0.42, 22)):
        patch(b, y, a, ry, ra, "cow_white", wob=0.14)
    patch(b, -2.0, 180, 0.3, 46, "cow_white")
    socks(b, "cow_white")
    horn(h, [(0.55, -2.95, 5.0), (1.15, -3.0, 5.08), (1.65, -3.3, 5.2), (1.75, -3.75, 5.5)], 0.25, "horn", "horn_tip", 0.75)
    b.lathe([(0.16, 0.42), (0.3, 0.3), (0.34, 0.0), (0.44, -0.28), (0.4, -0.32), (0, -0.2)], 12, "brassy", at=(0, -2.5, 2.62))     # cowbell
    b.tube([(math.sin(TAU * i / 20) * 1.02, -2.2 - 0.2 * (1 - math.cos(TAU * i / 20)) / 2, 3.86 + math.cos(TAU * i / 20) * 1.04) for i in range(20)], 0.09, "saddle_d", 6, closed=True)
    mat(s, "planks_red", "soil", None)
    r = s.part("Ring")
    rails(r, arc(RING_R, RING_FROM, RING_TO, 7), "trim_white", "trim_white", (0.85, 1.5, 2.15), 2.5)
    x, y = arc(RING_R + 0.55, 226, 226, 1)[0]                           # milk churns by the fence
    for dx, dy, q in ((0, 0, 1.0), (0.9, 0.5, 0.85)):
        r.lathe([(0.46 * q, 0), (0.5 * q, 0.1), (0.5 * q, 1.1 * q), (0.28 * q, 1.45 * q), (0.28 * q, 1.65 * q), (0.38 * q, 1.7 * q), (0.38 * q, 1.82 * q), (0, 1.86 * q)], 14, "tin", at=(x + dx, y + dy, 0))


def rodeo(s):
    """5. The big show: a black bull with a white blaze, bunting and striped barrels."""
    base_bull(s, dict(metal="steel_d", metal2="brassy", hide="cow_black", hide2="cow_white", stud="gold", brow="cow_black", blanket="quilt",
                      saddle="flag_red", saddle2="gold", grip="saddle_d", tail="cow_black", tuft="flag_red"))
    b, h = s.part("Body"), s.part("Head")
    patch(h, -3.75, 0, 0.62, 24, "cow_white", SKULL, 2.7)
    for y, a, ry, ra in ((2.0, 72, 0.44, 26), (-1.6, -72, 0.44, 24)):
        patch(b, y, a, ry, ra, "cow_white", wob=0.12)
    socks(b, "cow_white")
    star = [(math.sin(TAU * i / 10) * (0.46 if i % 2 == 0 else 0.2), math.cos(TAU * i / 10) * (0.46 if i % 2 == 0 else 0.2)) for i in range(10)]
    for sx in (1, -1):
        c = on_trunk(-1.5, sx * 88, 0.08) if sx > 0 else on_trunk(1.75, sx * 80, 0.08)
        b.prism([(c.y + u, c.z + w) for u, w in star], c.x - 0.06, c.x + 0.06, "gold", bevel=0.02)
        for i in range(8):                                            # fringe
            p = on_trunk(-0.42 + i * 0.22, sx * 104, 0.06)
            b.box((0.06, 0.12, 0.42), p - V(0, 0, 0.24), "gold", 0.01)
    horn(h, [(0.6, -2.95, 4.98), (1.4, -2.98, 5.0), (2.1, -3.15, 5.2), (2.5, -3.45, 5.75)], 0.28, "cow_white", "horn_tip", 0.72)
    mat(s, "flag_blue", "vinyl_cream", None)
    p = s.part("Pad")
    big = [(math.sin(TAU * i / 10) * (4.9 if i % 2 == 0 else 2.2), math.cos(TAU * i / 10) * (4.9 if i % 2 == 0 else 2.2)) for i in range(10)]
    p.prism(big, 0.42, 0.55, "flag_red", axis="Y", bevel=0.02, M=Matrix.Rotation(math.pi / 2, 4, "X"))
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 7)
    rails(r, pts, "oak_v", "oak", (0.8, 1.45), 3.0, "gold")
    for i, (a, c) in enumerate(zip(pts, pts[1:])):                      # bunting
        A, C = V(a[0], a[1], 2.85), V(c[0], c[1], 2.85)
        d = (C - A).normalized()
        n = V(-d.y, d.x, 0)
        at = lambda t: A.lerp(C, t) - V(0, 0, 0.36 * 4 * t * (1 - t))
        r.tube([at(j / 8) for j in range(9)], 0.045, "rope", 5)
        for j in range(4):
            q = at((j + 0.5) / 4)
            w = 0.3
            front = [q - d * w + n * 0.03, q + d * w + n * 0.03, q - V(0, 0, 0.72) + n * 0.03]
            back = [v - n * 0.06 for v in front]
            r.loft([front, back], ("flag_red", "trim_white", "flag_blue")[(i * 4 + j) % 3])
    for a in (54, 306):                                               # barrels from the barrel race
        x, y = arc(RING_R, a, a, 1)[0]
        for i, key in enumerate(("flag_red", "trim_white", "flag_red", "trim_white")):
            r.lathe([(0.74, i * 0.5), (0.74, i * 0.5 + 0.5)] + ([(0.66, 2.0), (0.66, 1.92), (0, 1.92)] if i == 3 else []), 18, key, at=(x, y, 0), caps=(i == 0))
        r.lathe([(0.78, 0.46), (0.8, 0.5), (0.78, 0.54)], 18, "steel_l", at=(x, y, 0))
        r.lathe([(0.78, 1.46), (0.8, 1.5), (0.78, 1.54)], 18, "steel_l", at=(x, y, 0))


# ---------------------------------------------------------------------------
# The bolder looks
# ---------------------------------------------------------------------------
def rusty(s):
    """2. Knocked together from an old drum, pipes and patches."""
    base_bull(s, dict(metal="rust_dark", metal2="tin", hide="rust", hide2="tin", stud="tin", brow="rust_dark", blanket="burlap",
                      saddle="burlap", saddle2="rope", grip="rope", tail="rope", tuft="hay"))
    b, h = s.part("Body"), s.part("Head")
    for y in (0.0, 1.55):
        shell(b, TRUNK, y - 1.75, y - 1.62, "tin", 0.05, 1)
    for y, a, w, key in ((-1.5, 62, 0.8, "tin_blue"), (1.45, -48, 0.7, "tin"), (-1.55, -70, 0.7, "tin")):    # patches
        p, q = on_trunk(y, a, 0.05), on_trunk(y, a, 1.0)
        n = (q - p).normalized()
        b.beam(p - V(0, w / 2, 0), p + V(0, w / 2, 0), w * 0.9, 0.1, n, key, 0.03)
    for sx in (1, -1):                                                # horns of plumber's pipe
        h.tube([(sx * 0.6, -2.95, 5.0), (sx * 1.3, -2.98, 5.12)], 0.17, "tin", 9)
        dot(h, (sx * 1.38, -2.98, 5.14), 0.26, "rust_dark", 9)
        h.tube([(sx * 1.4, -2.98, 5.14), (sx * 1.46, -3.05, 6.0)], 0.16, "tin", 9)
        h.lathe([(0.2, 0), (0.2, 0.18), (0, 0.24)], 9, "rust_dark", at=(sx * 1.46, -3.05, 5.96))
    mat(s, "burlap", "hay", "rope", segs=10)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 8)
    for i, (x, y) in enumerate(pts):
        r.tube([(x, y, 0), (x * 1.01, y * 1.01, 2.3 + 0.2 * (i % 2))], [0.27, 0.22], "bark", 8)
        r.lathe([(0.3, 0), (0.3, 0.25)], 8, "rope", at=(x, y, 1.65))
    for a, c in zip(pts, pts[1:]):
        r.tube(curve([(a[0], a[1], 1.78), ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 1.35), (c[0], c[1], 1.78)], 3), 0.09, "rope", 6)
    for (x, y), z in ((pts[2], 0.9), (pts[6], 0.9)):
        r.cyl(0.85, 1.1, (x * 1.02, y * 1.02, 0), "tin_blue", 14)
        r.lathe([(0.92, 0.25), (0.92, 0.36)], 14, "rust_dark", at=(x * 1.02, y * 1.02, 0))


def saloon(s):
    """4. The classic: stitched brown leather, red saddle, brass."""
    base_bull(s, dict(metal="brassy", metal2="steel_d", hide="hide", hide2="hide_l", stud="gold", brow="saddle_d", blanket="blanket",
                      saddle="saddle", saddle2="saddle_d", grip="saddle_d", tail="hide", tuft="saddle_d"))
    b, h = s.part("Body"), s.part("Head")
    for y in (-1.9, 1.5):                                             # stitched seams
        for a in range(-150, 151, 15):
            p = on_trunk(y, a, 0.03)
            b.box((0.1, 0.2, 0.1), p, "hide_l", 0.02)
    for sx in (1, -1):                                                # fringe along the blanket
        for i in range(9):
            y = -0.45 + i * 0.2
            p = on_trunk(y, sx * 104, 0.06)
            b.box((0.06, 0.11, 0.42), p - V(0, 0, 0.24), "gold", 0.01)
        c = on_trunk(-1.55, sx * 80, 0.1)                              # a star on each shoulder
        star = [(math.sin(TAU * i / 10) * (0.42 if i % 2 == 0 else 0.18), math.cos(TAU * i / 10) * (0.42 if i % 2 == 0 else 0.18)) for i in range(10)]
        b.prism([(c.y + u, c.z + w) for u, w in star], c.x - 0.07, c.x + 0.07, "gold", bevel=0.02)
    horn(h, [(0.55, -2.95, 5.0), (1.15, -3.0, 5.12), (1.6, -3.2, 5.45), (1.62, -3.45, 6.05)], 0.27, "horn", "horn_tip")
    mat(s, "vinyl_red", "vinyl_cream", "vinyl_red", segs=12)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 7)
    for x, y in pts:
        r.box((0.5, 0.5, 2.7), (x, y, 1.35), "oak_v", 0.06, rz=math.atan2(y, x))
        r.lathe([(0.32, 0), (0.36, 0.1), (0, 0.42)], 8, "gold", at=(x, y, 2.7))
    for a, c in zip(pts, pts[1:]):
        for z in (0.95, 1.65, 2.35):
            r.beam((a[0], a[1], z), (c[0], c[1], z), 0.3, 0.16, (a[0] + c[0], a[1] + c[1], 0), "oak", 0.04)
    wheel = Matrix.Translation((0, RING_R + 0.05, 1.7)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    r.lathe([(1.5, -0.12), (1.5, 0.12), (1.26, 0.12), (1.26, -0.12)], 22, "timber", M=wheel, closed=True)
    r.lathe([(0.3, -0.2), (0.3, 0.2), (0, 0.26)], 10, "brassy", M=wheel)
    for i in range(8):
        a = TAU * i / 8
        r.beam((math.cos(a) * 0.25, RING_R + 0.05, 1.7 + math.sin(a) * 0.25), (math.cos(a) * 1.32, RING_R + 0.05, 1.7 + math.sin(a) * 1.32), 0.16, 0.14, (0, 1, 0), "timber", 0.02)


def iron(s):
    """6. A steam engine with horns: riveted plate, gears, two smokestacks."""
    base_bull(s, dict(metal="steel_d", metal2="brassy", hide="plate", hide2="steel_l", stud="brassy", brow="steel_d", blanket="hazard",
                      saddle="saddle_d", saddle2="steel_d", grip="rubber", tail="steel_d", tuft="brassy"))
    b, h = s.part("Body"), s.part("Head")
    for y in (-1.45, -1.95, 1.45):
        shell(b, TRUNK, y - 0.07, y + 0.07, "steel_d", 0.05, 1)
        rivets(b, y, (12, 36, 60, 84, 108, 132), "brassy", 0.06, out=0.05)
    for sx in (1, -1):
        b.tube(curve([(sx * 0.62, -1.3, 4.6), (sx * 0.72, -1.2, 5.2), (sx * 0.86, -1.0, 5.9)]), 0.2, "steel_d", 10)     # stacks
        b.lathe([(0.2, 0), (0.34, 0.3), (0.34, 0.42), (0.24, 0.42), (0.2, 0.2)], 12, "brassy", M=Matrix.Translation((sx * 0.86, -1.0, 5.82)) @ Matrix.Rotation(sx * 0.12, 4, "Y"), closed=True)
        gear(b, (sx * 1.3, 0.98, 3.05), 0.34, 0.18, 8, "brassy", "steel_l")
        gear(b, (sx * 1.44, -1.5, 3.9), 0.5, 0.2, 10, "brassy", "steel_l")
        b.lathe([(0.24, 0), (0.24, 0.14), (0.18, 0.16), (0, 0.16)], 12, "trim_cream", M=Matrix.Translation((sx * 1.28, -2.0, 3.4)) @ Matrix.Rotation(sx * math.pi / 2, 4, "Y"))
    horn(h, [(0.6, -2.95, 4.95), (1.5, -2.95, 4.98), (2.5, -3.05, 5.2), (3.1, -3.3, 5.75), (3.3, -3.5, 6.1)], 0.3, "steel_l", "brassy", 0.66)
    mat(s, "hazard", "plate", "steel_d", segs=16)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 9)
    for x, y in pts:
        r.cyl(0.24, 2.3, (x, y, 0), "steel_d", 10)
        r.lathe([(0.42, 0), (0.42, 0.2)], 10, "brassy", at=(x, y, 0))
        dot(r, (x, y, 2.4), 0.34, "brassy", 10)
    for z in (1.1, 2.0):
        r.tube([(x, y, z) for x, y in arc(RING_R, RING_FROM, RING_TO, 27)], 0.13, "steel_l", 8)
    for a, rad in ((180, 1.35), (150, 0.8), (214, 0.95)):
        x, y = math.sin(math.radians(a)) * (RING_R + 0.1), -math.cos(math.radians(a)) * (RING_R + 0.1)
        M = Matrix.Translation((x, y, 1.5)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        r.lathe([(rad * 0.86, -0.14), (rad * 0.86, 0.14)], 20, "brassy", M=M)
        for i in range(12):
            r.box((rad * 0.26, rad * 0.24, 0.26), (rad * 0.94, 0, 0), "brassy", 0.03, M=M @ Matrix.Rotation(TAU * i / 12, 4, "Z"))
        r.lathe([(rad * 0.34, -0.26), (rad * 0.34, 0.26)], 10, "steel_d", M=M)


def spikes(k, ys, h, r, key, lean=0.25):
    """A crest down the back; leaves the saddle clear."""
    for i, y in enumerate(ys):
        p = on_trunk(y, 0, -0.08)
        q = h * (0.75 + 0.25 * math.sin(i * 1.7))
        k.lathe([(r, 0), (r * 0.62, q * 0.45), (0, q)], 6, key, M=Matrix.Translation(p) @ Matrix.Rotation(-lean, 4, "X"))


def outlaw(s):
    """7. Black hide, bandit's bandana, neon piping."""
    base_bull(s, dict(metal="ink_l", metal2="steel_d", hide="ink", hide2="ink_l", stud="steel_l", brow="ink_l", blanket="bandana",
                      saddle="ink_l", saddle2="steel_l", grip="bandana", tail="ink", tuft="bandana", ring=False))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    for sx in (1, -1):
        gb.tube(curve([on_trunk(y, sx * a, 0.05) for y, a in ((2.5, 60), (1.75, 40), (1.35, 78), (0.4, 116), (-0.7, 112), (-1.3, 64), (-2.1, 50))], 5), 0.065, "neon_pink", 6)
        gb.tube(curve([on_trunk(y, sx * a, 0.05) for y, a in ((2.45, 96), (1.5, 112), (0.4, 128), (-1.0, 124), (-2.0, 92))], 5), 0.05, "neon_pink", 6)
        gh.tube(curve([(sx * 0.62, -2.96, 5.16), (sx * 0.4, -3.4, 5.2), (sx * 0.2, -3.85, 4.96)], 4), 0.05, "neon_pink", 6)
    spikes(b, (-2.1, -1.75, -1.4, -1.05), 0.75, 0.2, "steel_l")
    spikes(b, (1.6, 2.0, 2.4), 0.6, 0.18, "steel_l")
    horn(h, [(0.55, -2.95, 5.0), (1.2, -3.0, 5.2), (1.55, -3.5, 5.55), (1.4, -4.2, 5.85)], 0.29, "steel_l", "bandana", 0.7)
    shell(h, SKULL, -4.72, -3.86, "bandana", 0.1, 4, 2.7)                # bandana over the snout
    h.loft([[V(x * w, y, z) for x in (-1, -0.33, 0.33, 1)] + [V(x * w, y + 0.12, z) for x in (1, 0.33, -0.33, -1)]
            for y, z, w in ((-4.7, 3.72, 0.62), (-4.76, 3.3, 0.36), (-4.78, 2.95, 0.05))], "bandana")
    for y, a in ((-4.45, 25), (-4.45, -25), (-4.1, 0), (-4.1, 55), (-4.1, -55), (-4.5, 80), (-4.5, -80)):
        dot(h, on_trunk(y, a, 0.1, SKULL, 2.7), 0.075, "bandana_dot", 8)
    mat(s, "ink", "ink_l", None)
    gp.tube([(math.cos(TAU * i / 48) * 5.55, math.sin(TAU * i / 48) * 5.55, 0.5) for i in range(48)], 0.09, "neon_pink", 6, closed=True)
    gp.tube([(math.cos(TAU * i / 40) * 3.6, math.sin(TAU * i / 40) * 3.6, 0.47) for i in range(40)], 0.07, "neon_pink", 6, closed=True)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 8)
    for i, (x, y) in enumerate(pts):
        r.lathe([(0.36, 0), (0.3, 0.3), (0.2, 0.5), (0.18, 2.5)], 8, "ink_l", at=(x, y, 0))
        r.lathe([(0.26, 0), (0.18, 0.4), (0, 1.0)], 6, "steel_l", at=(x, y, 2.45))
        gp.lathe([(0.24, 0), (0.24, 0.14)], 8, "neon_pink", at=(x, y, 2.0))
    for a, c in zip(pts, pts[1:]):
        n = 9                                                         # chain links
        for i in range(n):
            t = (i + 0.5) / n
            x, y = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
            z = 1.85 - 0.75 * 4 * t * (1 - t)
            d = V(c[0] - a[0], c[1] - a[1], 0).normalized()
            up = V(0, 0, 1) if i % 2 else V(-d.y, d.x, 0)
            r.tube([V(x, y, z) + d * math.cos(TAU * j / 8) * 0.3 + up * math.sin(TAU * j / 8) * 0.15 for j in range(8)], 0.055, "steel_l", 5, closed=True)


def diablo(s):
    """8. Black rock plates over a molten middle."""
    base_bull(s, dict(metal="obsidian_l", metal2="ember", hide="obsidian", hide2="obsidian_l", stud="ember", brow="obsidian_l", blanket="obsidian_l",
                      saddle="ember", saddle2="obsidian", grip="gold", tail="obsidian", tuft="lava"))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    rng = s.rng
    for sx in (1, -1):                                                # cracks that run round the body
        for y0 in (2.45, 1.55, -1.15, -1.6, -2.05):
            pts, y = [], y0
            for a in range(8, 150, 14):
                y += rng.uniform(-0.17, 0.17)
                pts.append(on_trunk(max(-2.3, min(2.55, y)), sx * a, 0.0))
            gb.tube(pts, [0.03] + [rng.uniform(0.06, 0.11) for _ in pts[2:]] + [0.03], "lava", 5)
        for a0 in (70, 100):
            pts = [on_trunk(-2.2 + i * 0.47, sx * (a0 + rng.uniform(-9, 9)), 0.0) for i in range(11)]
            gb.tube(pts, [0.03] + [rng.uniform(0.05, 0.1) for _ in pts[2:]] + [0.03], "lava", 5)
        gh.tube([on_trunk(y, sx * a, 0.0, SKULL, 2.7) for y, a in ((-2.35, 60), (-2.7, 85), (-3.0, 70), (-3.2, 100), (-3.7, 92), (-4.1, 110))], 0.06, "lava", 5)
    spikes(b, (-2.15, -1.8, -1.4, -1.0), 1.05, 0.3, "obsidian_l")
    spikes(b, (1.55, 1.95, 2.35), 0.85, 0.26, "obsidian_l")
    pts = [(0.55, -2.95, 5.0), (1.25, -2.9, 5.1), (1.85, -3.1, 5.5), (1.9, -3.2, 6.2), (1.45, -3.1, 6.8)]
    horn(h, pts, 0.36, "obsidian_l", "obsidian_l", 0.7)
    for sx in (1, -1):
        c = curve([(x * sx, y, z) for x, y, z in pts])
        gh.tube(c[10:], [0.3, 0.24, 0.2, 0.15, 0.1, 0.06, 0.02][:len(c) - 10], "lava", 9)
        for i in (4, 7):
            d = (c[i + 1] - c[i]).normalized()
            gh.lathe([(0.33, -0.06), (0.36, 0), (0.33, 0.06)], 10, "lava", M=Matrix.Translation(c[i]) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    mat(s, "obsidian", "obsidian_l", None)
    for i in range(9):                                                # cracks in the mat
        a = TAU * i / 9 + rng.uniform(-0.15, 0.15)
        pts = [V(math.cos(a + rng.uniform(-0.09, 0.09)) * q, math.sin(a + rng.uniform(-0.09, 0.09)) * q, 0.46) for q in (2.1, 2.8, 3.5, 4.2, 4.9, 5.5)]
        gp.tube(pts, [0.06, 0.13, 0.1, 0.15, 0.11, 0.04], "lava", 5)
    r = s.part("Ring")
    for i, (x, y) in enumerate(arc(RING_R, RING_FROM, RING_TO, 12)):
        q = (1.9, 2.9, 2.3)[i % 3]
        lean = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.atan2(y, x), 4, "Z") @ Matrix.Rotation(0.14 * (-1) ** i, 4, "X")
        r.lathe([(0.72, 0), (0.56, q * 0.35), (0.4, q * 0.7), (0, q)], 6, "obsidian" if i % 2 else "obsidian_l", M=lean)
        s.rock((1.0, 0.8, 0.6), (x + rng.uniform(-0.7, 0.7), y + rng.uniform(-0.4, 0.2), 0), "obsidian_l", kit=r)
        gp.lathe([(0.52, q * 0.42), (0.55, q * 0.46), (0.5, q * 0.5)], 6, "lava", M=lean)


def titan(s):
    """9. A storm in gold and pearl."""
    base_bull(s, dict(metal="gold", metal2="royal", hide="pearl", hide2="gold", stud="gold", brow="gold", blanket="royal",
                      saddle="royal", saddle2="gold", grip="gold", tail="gold", tuft="bolt"))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    for y in (-2.0, -1.45, 1.5):
        shell(b, TRUNK, y - 0.08, y + 0.08, "gold", 0.06, 1)
    zig = [(0, 0), (0.42, 0.62), (0.16, 0.66), (0.5, 1.3), (-0.22, 0.52), (0.06, 0.48), (-0.26, 0)]    # a lightning flash
    for sx in (1, -1):
        for y, z, q in ((-1.75, 3.5, 1.0), (1.3, 3.4, 0.9)):
            x = sx * (at_y(TRUNK, y)[1] + 0.03)
            gb.prism([(y + (u - 0.1) * q, z + (w - 0.6) * q) for u, w in zig], x - 0.07, x + 0.07, "bolt", bevel=0.01)
        for i in range(4):                                            # swept wings of gold plate behind the saddle
            p = V(sx * (0.85 + 0.05 * i), 1.5 + i * 0.12, 4.2 + 0.04 * i)
            q = p + V(sx * (1.7 - i * 0.28), 1.0 + i * 0.18, 1.7 - i * 0.42)
            b.beam(p, q, 0.42 - i * 0.05, 0.1, (sx * -0.7, 0, 0.7), "gold" if i % 2 == 0 else "pearl", 0.04)
            gb.beam(p.lerp(q, 0.55) + V(0, 0, 0.09), q + V(0, 0, 0.09), 0.1, 0.05, (sx * -0.7, 0, 0.7), "bolt", 0.0)
        horn_pts = [(0.55, -2.95, 5.0), (1.3, -2.9, 5.25), (1.15, -3.0, 5.65), (2.0, -3.0, 6.1), (1.75, -3.1, 6.45), (2.35, -3.15, 7.15)]
        c = [V(x * sx, y, z) for x, y, z in horn_pts]
        gh.tube(c, [0.26, 0.25, 0.22, 0.19, 0.14, 0.02], "bolt", 6)
        h.lathe([(0.36, -0.1), (0.42, 0.1), (0.3, 0.35)], 10, "gold", M=Matrix.Translation(c[0]) @ (c[1] - c[0]).to_track_quat("Z", "Y").to_matrix().to_4x4())
    for i, x in enumerate((-0.44, -0.22, 0, 0.22, 0.44)):              # crown
        h.lathe([(0.13, 0), (0.09, 0.25), (0, (0.5, 0.68, 0.9, 0.68, 0.5)[i])], 6, "gold", at=(x, -3.0, 5.16 - abs(x) * 0.25))
    dot(gh, (0, -4.22, 4.78), 0.15, "bolt", 8)
    mat(s, "gold", "cloud", None)
    for i in range(6):                                                # flashes on the mat
        M = Matrix.Rotation(TAU * i / 6 + 0.2, 4, "Z") @ Matrix.Translation((0.1, 2.5, 0))
        gp.prism([(u * 1.7, w * 1.9) for u, w in zig], 0.4, 0.53, "bolt", M=M @ Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))
    r = s.part("Ring")
    pts = arc(RING_R, RING_FROM, RING_TO, 7)
    for i, (x, y) in enumerate(pts):
        r.lathe([(0.52, 0), (0.52, 0.3), (0.3, 0.5), (0.24, 2.2), (0.4, 2.4), (0.4, 2.55)], 10, "pearl", at=(x, y, 0))
        for z in (0.32, 2.42):
            r.lathe([(0.46, 0), (0.46, 0.14)], 10, "gold", at=(x, y, z))
        dot(gp, (x, y, 3.0), 0.42, "bolt", 12)
    for a, c in zip(pts, pts[1:]):                                     # lightning strung between them
        row = []
        for i in range(8):
            t = i / 7
            j = 0 if i in (0, 7) else (0.26 if i % 2 else -0.26)
            row.append((a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, 1.65 + j))
        gp.tube(row, 0.07, "bolt", 5)


# ---------------------------------------------------------------------------
# The second bull of each zone (W1Pack_BullMore)
# ---------------------------------------------------------------------------
def tuft(k, at, d, L, r, key, n=5, spread=0.5, seed=0):
    """A few blades, straws or locks of hair fanning out of one spot."""
    d = Vector(d).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    for i in range(n):
        t = TAU * i / n + seed
        q = (d + (a * math.cos(t) + b * math.sin(t)) * spread * (0.6 + 0.4 * (i % 2))).normalized()
        M = Matrix.Translation(at) @ q.to_track_quat("Z", "Y").to_matrix().to_4x4()
        k.lathe([(r, 0), (r * 0.8, L * 0.5), (0, L * (0.8 + 0.2 * ((i * 3) % 4) / 3))], 5, key, M=M)


def shard(k, at, d, h, r, key, sides=6):
    M = Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    k.lathe([(r * 0.8, 0), (r * 1.1, h * 0.28), (r * 0.7, h * 0.72), (0, h)], sides, key, M=M, rot=0.3)


def flower(k, at, d, r, petal, heart, n=5):
    M = Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    for i in range(n):
        k.lathe([(0, -0.3 * r), (0.42 * r, -0.12 * r), (0.46 * r, 0.05 * r), (0, 0.22 * r)], 6, petal, M=M @ Matrix.Rotation(TAU * i / n, 4, "Z") @ Matrix.Translation((r * 0.6, 0, 0.06 * r)))
    k.lathe([(0.34 * r, 0), (0.3 * r, 0.25 * r), (0, 0.38 * r)], 8, heart, M=M)


def star5(r, q=0.45):
    return [(math.sin(TAU * i / 10) * (r if i % 2 == 0 else r * q), math.cos(TAU * i / 10) * (r if i % 2 == 0 else r * q)) for i in range(10)]


def flat_star(k, at, r, t, key, a=0.0, q=0.45):
    """A star lying on the ground."""
    M = Matrix.Translation(at) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.prism(star5(r, q), 0, t, key, axis="Y", bevel=0.01, M=M)


def globe(k, at, r, keys, M=None, n=14, rows=8):
    M = Matrix.Translation(at) @ (M or Matrix.Identity(4))
    prof = [(math.sin(math.pi * i / rows) * r, -math.cos(math.pi * i / rows) * r) for i in range(rows + 1)]
    prof[0], prof[-1] = (0, -r), (0, r)
    for i in range(rows):
        k.lathe([prof[i], prof[i + 1]], n, keys[i % len(keys)], M=M, caps=False)


def straw(s):
    """Zone 1. Haystack Hank: burlap sewn round a hay bale, straw coming out of every seam."""
    base_bull(s, dict(metal="rope", metal2="hoop", hide="burlap", hide2="hay", stud="tin", brow="timber", blanket="quilt",
                      saddle="hay", saddle2="rope", grip="rope", tail="rope", tuft="hay", ring=False))
    b, h = s.part("Body"), s.part("Head")
    for y, a, w, key in ((-1.62, 58, 0.95, "flag_red"), (1.75, -52, 0.95, "tin_blue"), (-1.6, -70, 0.85, "blanket"), (1.8, 66, 0.8, "vane_red")):    # patches, with stitches
        p, q = on_trunk(y, a, 0.04), on_trunk(y, a, 1.0)
        n = (q - p).normalized()
        b.beam(p - V(0, w / 2, 0), p + V(0, w / 2, 0), w * 0.9, 0.08, n, key, 0.03)
        side = n.cross(V(0, 1, 0)).normalized()
        for e in (-1, 1):
            for i in (-1, 1):
                c = p + side * (e * w * 0.45) + V(0, i * w * 0.24, 0) + n * 0.05
                b.beam(c - side * 0.13, c + side * 0.13, 0.07, 0.05, n, "rope", 0.0)
    for sx in (1, -1):
        for y in (1.62, -1.45):                                       # straw out of the trouser legs
            for i in range(5):
                a = TAU * i / 5 + 0.3
                tuft(b, (sx * 0.98 + math.cos(a) * 0.4, y + math.sin(a) * 0.4, 2.5), (math.cos(a) * 0.9, math.sin(a) * 0.9, -1), 0.6, 0.075, "hay", 3, 0.3, i)
        tuft(h, (sx * 0.72, -2.5, 4.95), (sx * 0.9, 0.3, 0.8), 0.7, 0.08, "hay", 5, 0.5, sx)
        tuft(b, on_trunk(2.35, sx * 60, -0.1), (sx, 0.8, 0.5), 0.75, 0.08, "hay", 5, 0.6, sx)
    for i, y in enumerate((-2.1, -1.75, -1.35)):
        tuft(b, on_trunk(y, 0, -0.1), (0.15 * (-1) ** i, 0.25, 1), 0.85, 0.09, "hay", 5, 0.55, i)
    tuft(h, (0, -3.1, 5.05), (0, -0.55, 1), 0.7, 0.09, "hay", 6, 0.6, 1)
    horn(h, [(0.55, -2.95, 5.0), (1.1, -3.0, 5.05), (1.5, -3.15, 5.35), (1.6, -3.3, 5.8)], 0.23, "bark", "oak", 0.75)
    mat(s, "planks_red", "burlap", "rope", segs=8)
    r, pts = s.part("Ring"), arc(RING_R, 84, 276, 5)
    for i, (a, c) in enumerate(zip(pts, pts[1:])):                      # split rails, laid crosswise
        for j, z in enumerate((0.5, 1.2, 1.9)):
            r.tube([(a[0], a[1], z + 0.14 * (i % 2)), (c[0], c[1], z + 0.14 * ((i + 1) % 2))], [0.17, 0.14], "bark" if (i + j) % 2 else "timber", 6)
    for x, y in pts:
        r.tube([(x * 1.02, y * 1.02, 0), (x * 1.02, y * 1.02, 2.5)], [0.24, 0.2], "bark", 7)
    for a, q in ((60, 1.0), (300, 0.9)):                               # round bales by the gate
        x, y = arc(RING_R - 0.1, a, a, 1)[0]
        M = Matrix.Translation((x, y, 1.05 * q)) @ Matrix.Rotation(math.atan2(y, x), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y")
        r.lathe([(0.98 * q, -0.75), (1.05 * q, -0.6), (1.05 * q, 0.6), (0.98 * q, 0.75)], 18, "hay", M=M)
        for z in (-0.35, 0.35):
            r.lathe([(1.07 * q, z - 0.05), (1.07 * q, z + 0.05)], 18, "rope", M=M)
    x, y = arc(RING_R - 0.2, 128, 128, 1)[0]                           # a pitchfork
    r.tube([(x, y, 0), (x * 1.05, y * 1.05, 3.6)], 0.09, "oak", 6)
    for e in (-1, 0, 1):
        d = V(-y, x, 0).normalized() * 0.34 * e
        top = V(x * 1.05, y * 1.05, 3.6)
        r.tube([top, top + d + V(0, 0, 0.25), top + d + V(0, 0, 1.0)], [0.06, 0.06, 0.02], "tin", 5)


def tyre(k, M, r, w, hub, lugs=9):
    k.lathe([(r * 0.62, -w / 2), (r * 0.92, -w / 2), (r, -w * 0.3), (r, w * 0.3), (r * 0.92, w / 2), (r * 0.62, w / 2)], 20, "rubber", M=M, closed=True)
    k.lathe([(r * 0.64, -w * 0.3), (r * 0.5, -w * 0.12), (r * 0.5, w * 0.12), (r * 0.64, w * 0.3)], 16, hub, M=M)
    k.lathe([(r * 0.22, -w * 0.4), (r * 0.22, w * 0.4), (0, w * 0.5)], 8, "steel_d", M=M)
    for i in range(lugs):                                               # plain bars right across, not knobs
        k.box((r * 0.1, r * 0.15, w * 0.94), (r * 0.99, 0, 0), "rubber", 0.0, M=M @ Matrix.Rotation(TAU * i / lugs, 4, "Z") @ Matrix.Rotation(0.3, 4, "X"))


def tractor(s):
    """Zone 2. Tractor Toro: a farm tractor that was given horns."""
    base_bull(s, dict(metal="steel_d", metal2="trac_yellow", hide="trac_green", hide2="trac_yellow", stud="trac_yellow", brow="trac_green", blanket="steel_d",
                      saddle="trac_yellow", saddle2="rubber", grip="rubber", tail="rubber", tuft="vane_red", ring=False))
    b, h, gh = s.part("Body"), s.part("Head"), s.part("GlowHead")
    X = Matrix.Rotation(math.pi / 2, 4, "Y")
    for sx in (1, -1):
        tyre(b, Matrix.Translation((sx * 1.52, 1.72, 3.05)) @ X, 1.12, 0.52, "trac_yellow")
        tyre(b, Matrix.Translation((sx * 1.5, -1.5, 2.75)) @ X, 0.72, 0.42, "trac_yellow", 8)
        fender = [V(sx * 1.5, 1.72 + math.cos(t) * 1.3, 3.05 + math.sin(t) * 1.3) for t in [0.35 + i * 0.3 for i in range(9)]]
        for p, q in zip(fender, fender[1:]):
            m = (p + q) / 2
            b.beam(p, q, 0.62, 0.08, m - V(sx * 1.5, 1.72, 3.05), "trac_green", 0.02, ext=0.03)
        x, y, z = sx * 0.9, -2.75, 5.1                                 # headlamps
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        h.lathe([(0.12, -0.3), (0.27, -0.05), (0.3, 0.16), (0.24, 0.16)], 12, "steel_l", M=M)
        gh.lathe([(0.235, 0.12), (0.16, 0.2), (0, 0.23)], 12, "gold", M=M)
        b.box((0.1, 1.0, 0.16), on_trunk(-1.5, sx * 62, 0.05), "trac_yellow", 0.02)
        for i in range(3):                                            # louvres in the bonnet
            b.box((0.1, 0.12, 0.5), on_trunk(-2.0 + i * 0.3, sx * 84, 0.03), "steel_d", 0.02)
    b.tube([(0.55, -1.55, 4.7), (0.55, -1.55, 6.2)], 0.17, "steel_d", 10)    # exhaust with a rain cap
    b.lathe([(0.24, 0), (0.24, 0.55)], 10, "steel_l", at=(0.55, -1.55, 5.15))
    b.box((0.42, 0.42, 0.07), (0.55, -1.44, 6.3), "steel_l", 0.02, M=Matrix.Translation((0.55, -1.55, 6.25)) @ Matrix.Rotation(0.5, 4, "X") @ Matrix.Translation((-0.55, 1.55, -6.25)))
    b.lathe([(0.2, 0), (0.2, 0.2), (0.12, 0.3), (0, 0.34)], 10, "vane_red", at=(-0.4, -1.6, 4.9))
    for i in range(5):                                                # a radiator grille down the nose
        y = -3.45 - i * 0.18
        cz, hw, hh = at_y(SKULL, y)
        h.box((hw * 1.0, 0.07, 0.1), (0, y, cz + hh + 0.02), "trac_yellow", 0.02)
    horn(h, [(0.55, -2.95, 5.0), (1.2, -3.0, 5.02), (1.75, -3.35, 5.2), (1.85, -3.8, 5.6)], 0.25, "steel_l", "trac_yellow", 0.72)
    mat(s, "trac_green", "soil", None)
    p = s.part("Pad")                                                 # tyre tracks across the dirt
    for e in (-1, 1):
        for i in range(17):
            y = -5.2 + i * 0.65
            x = e * 2.9
            if x * x + y * y < 27:
                for f in (-1, 1):
                    p.beam((x - 0.05, y, 0.49), (x + f * 0.55, y + 0.22, 0.49), 0.16, 0.06, (0, 0, 1), "rust_dark", 0.0)
    r, pts = s.part("Ring"), arc(RING_R, 84, 276, 6)
    rails(r, pts, "trac_green", "trac_yellow", (0.8, 1.5, 2.15), 2.5)
    for a, n in ((62, 3), (298, 2)):                                   # tyres in a stack
        x, y = arc(RING_R, a, a, 1)[0]
        for i in range(n):
            tyre(r, Matrix.Translation((x + 0.06 * (-1) ** i, y, 0.3 + i * 0.58)), 0.95, 0.56, "trac_yellow")
    x, y = arc(RING_R + 0.2, 180, 180, 1)[0]                           # and one big one at the back
    tyre(r, Matrix.Translation((x, y, 1.6)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 1.6, 0.7, "trac_yellow", 11)


def bison(s):
    """Zone 3. Prairie Bison: a wool coat over the shoulders, a beard and short black horns."""
    base_bull(s, dict(metal="saddle_d", metal2="brassy", hide="bison", hide2="bison_d", stud="brassy", brow="bison_d", blanket="serape",
                      saddle="leather", saddle2="saddle_d", grip="saddle_d", tail="bison_d", tuft="bison_d"))
    b, h = s.part("Body"), s.part("Head")
    b.loft([oval(y, cz, hw, hh, p=2.2) for y, cz, hw, hh in ((-0.98, 3.75, 1.1, 1.05), (-1.12, 3.95, 1.38, 1.42), (-1.5, 4.08, 1.52, 1.62), (-1.95, 4.05, 1.4, 1.5), (-2.35, 3.95, 1.1, 1.2), (-2.5, 3.9, 0.8, 0.9))], "bison_d")
    rng = s.rng
    for row, (y, a0, L) in enumerate(((-1.05, 25, 0.95), (-1.6, 0, 1.05), (-2.15, 25, 0.95))):    # big locks of wool, lying backwards and down
        for i in range(-3, 4):
            a = a0 + i * 50
            if abs(a) > 130:
                continue
            q = math.radians(a)
            hw, hh = ((1.34, 1.36), (1.5, 1.6), (1.26, 1.36))[row]
            p = V(math.sin(q) * hw * 0.96, y, 4.03 + math.cos(q) * hh * 0.96)
            d = V(math.sin(q) * 0.75, 0.75, math.cos(q) * 0.45 - 0.65)
            M = Matrix.Translation(p) @ d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1.7, 0.7, 1, 1))
            b.lathe([(0.12, -0.2), (0.36, 0.12), (0.27, L * 0.55), (0, L * rng.uniform(0.95, 1.1))], 8, "bison" if (i + row) % 3 == 0 else "bison_d", M=M)
    for i, (x, L) in enumerate(((-0.42, 0.55), (-0.2, 0.8), (0, 0.95), (0.2, 0.8), (0.42, 0.55))):    # beard, on the neck side of the jaw
        h.lathe([(0.16, 0.25), (0.2, 0), (0.12, -L * 0.6), (0, -L)], 7, "bison_d", at=(x, -2.75, 3.66))
    for i in range(7):                                                # a mop between the horns
        a = -1.2 + i * 0.4
        M = Matrix.Translation((math.sin(a) * 0.5, -3.0, 5.0)) @ V(math.sin(a) * 0.9, -0.75, 0.45).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        h.lathe([(0.16, -0.1), (0.24, 0.12), (0.14, 0.4), (0, 0.62)], 7, "bison_d", M=M)
    horn(h, [(0.6, -2.9, 4.95), (1.15, -2.92, 4.98), (1.45, -3.0, 5.3), (1.3, -3.05, 5.75)], 0.27, "horn_tip", "socket", 0.72)
    mat(s, "drystone", "soil", None)
    p, r, pts = s.part("Pad"), s.part("Ring"), arc(RING_R, RING_FROM + 8, RING_TO - 8, 6)
    for i in range(9):                                                # dry grass pushing through the dirt
        a = 0.4 + i * TAU / 9
        q = 4.6 + 0.6 * (i % 2)
        tuft(p, (math.cos(a) * q, math.sin(a) * q, 0.42), (0, 0, 1), 0.7, 0.06, "hay", 5, 0.45, i)
    for i, (x, y) in enumerate(pts):
        r.tube([(x, y, 0), (x * 1.01, y * 1.01, 2.6)], [0.3, 0.24], "bark", 8)
        r.lathe([(0.32, 0), (0.33, 0.3)], 8, "rope", at=(x, y, 1.9))
    for a, c in zip(pts, pts[1:]):
        r.tube([(a[0], a[1], 2.05), (c[0], c[1], 2.05)], 0.17, "timber", 7)
        r.tube([(a[0], a[1], 0.55), (c[0], c[1], 1.75)], 0.13, "timber", 6)
        r.tube([(a[0], a[1], 1.75), (c[0], c[1], 0.55)], 0.13, "timber", 6)
    for a, q in ((58, 1.0), (302, 1.1), (180, 0.9)):
        x, y = arc(RING_R + 0.2, a, a, 1)[0]
        s.rock((2.0 * q, 1.6 * q, 1.5 * q), (x, y, 0), "drystone", kit=r)
        s.rock((1.0 * q, 0.9 * q, 0.7 * q), (x * 0.96 + 0.9, y * 0.96 - 0.5, 0), "drystone", kit=r)
        tuft(r, (x * 0.93 - 0.7, y * 0.93 - 0.4, 0), (0, 0, 1), 1.3, 0.08, "hay", 7, 0.45, a)


def carousel(s):
    """Zone 4. Carousel King: off a fairground ride, with a plume, roses and light bulbs."""
    base_bull(s, dict(metal="gold", metal2="flag_red", hide="vinyl_cream", hide2="fair_pink", stud="gold", brow="gold", blanket="fair_stripe",
                      saddle="flag_red", saddle2="gold", grip="gold", tail="fair_pink", tuft="flag_red"))
    b, h, gb, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowPad")
    for y in (-1.95, 1.5):
        shell(b, TRUNK, y - 0.1, y + 0.1, "gold", 0.06, 1)
    for sx in (1, -1):
        for i in range(7):                                            # scallops under the blanket, a bulb on every other one
            y = -0.42 + i * 0.27
            p = on_trunk(y, sx * 104, 0.05)
            M = Matrix.Translation(p - V(0, 0, 0.1)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
            b.lathe([(0.2, -0.05), (0.2, 0.05)], 10, "gold" if i % 2 else "flag_red", M=M)
        for y, a in ((-1.5, 82), (1.9, 74)):                           # a rose on each quarter, two leaves under it
            p, q = on_trunk(y, sx * a, 0.03), on_trunk(y, sx * a, 1.0)
            n = (q - p).normalized()
            for e in (-1, 1):
                b.beam(p + V(0, e * 0.25, 0), p + V(0, e * 0.72, -0.12), 0.26, 0.07, n, "leafy", 0.03)
            M = Matrix.Translation(p) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
            for j, (r0, z) in enumerate(((0.42, 0.0), (0.31, 0.1), (0.19, 0.18))):
                b.lathe([(r0, -0.06), (r0 * 1.05, 0.06), (r0 * 0.7, 0.14)], 6, "fair_pink" if j % 2 == 0 else "flag_red", M=M, rot=j * 0.5)
        gb.tube([on_trunk(y, sx * 57, 0.07) for y in (-0.55, 0.0, 0.6, 1.25)], 0.05, "gold", 5)
        h.beam((sx * 0.78, -3.1, 4.9), (sx * 0.62, -4.25, 4.1), 0.12, 0.08, (sx, 0, 0), "flag_red", 0.02)    # bridle
        h.lathe([(0.2, -0.05), (0.2, 0.05), (0, 0.12)], 10, "gold", M=Matrix.Translation((sx * 0.84, -3.05, 4.95)) @ Matrix.Rotation(sx * math.pi / 2, 4, "Y"))
    for i, (a, L, key) in enumerate(((-0.42, 1.2, "flag_blue"), (0.42, 1.2, "flag_blue"), (-0.2, 1.5, "fair_pink"), (0.2, 1.5, "fair_pink"), (0, 1.8, "flag_red"))):    # plume
        pts = curve([(0, -2.95, 5.05), (math.sin(a) * L * 0.5, -2.9, 5.05 + L * 0.55), (math.sin(a) * L * 0.95, -2.6, 5.05 + L * 0.95), (math.sin(a) * L * 1.15, -2.2, 5.0 + L * 0.88)], 3)
        h.tube(pts, [0.06, 0.1, 0.15, 0.19, 0.22, 0.23, 0.21, 0.17, 0.11, 0.03], key, 7)
    h.lathe([(0.3, 0), (0.24, 0.2), (0.3, 0.32)], 10, "gold", at=(0, -2.95, 4.98))
    pts = curve([(0.6, -2.95, 4.98), (1.35, -3.0, 5.05), (1.85, -3.2, 5.45), (1.8, -3.35, 6.1)], 4)
    for sx in (1, -1):                                                # horns wound with a stripe
        c = [V(p.x * sx, p.y, p.z) for p in pts]
        n = len(c) - 1
        for i in range(n):
            h.tube([c[i], c[i + 1]], [0.27 * (1 - 0.9 * (i / n) ** 1.4), 0.27 * (1 - 0.9 * ((i + 1) / n) ** 1.4)], "gold" if i % 2 else "vinyl_cream", 9)
    k = mat(s, "gold", "vinyl_cream", None)
    for i in range(0, 12, 2):                                         # striped like a tent
        a, c = TAU * i / 12, TAU * (i + 1) / 12
        steps = [a + (c - a) * j / 4 for j in range(5)]
        k.loft([[V(math.cos(t) * q, math.sin(t) * q, z) for t in steps] + [V(math.cos(t) * q, math.sin(t) * q, z - 0.05) for t in reversed(steps)] for q, z in ((2.1, 0.5), (5.6, 0.52))], "flag_red")
    for i in range(12):
        a = TAU * (i + 0.5) / 12
        dot(gp, (math.cos(a) * 6.02, math.sin(a) * 6.02, 0.72), 0.17, "gold", 8)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 6)
    for i, (x, y) in enumerate(pts):                                    # barley-sugar poles
        r.lathe([(0.42, 0), (0.42, 0.25), (0.26, 0.4)], 10, "gold", at=(x, y, 0))
        for j in range(6):
            r.lathe([(0.2, 0), (0.2, 0.42)], 9, "flag_red" if j % 2 else "vinyl_cream", at=(x, y, 0.38 + j * 0.42))
        r.lathe([(0.2, 0), (0.34, 0.12), (0.2, 0.24)], 10, "gold", at=(x, y, 2.88))
        dot(gp, (x, y, 3.36), 0.27, "gold", 10)
    for a, c in zip(pts, pts[1:]):
        A, C = V(a[0], a[1], 2.72), V(c[0], c[1], 2.72)
        r.beam(A, C, 0.14, 0.14, (0, 0, 1), "gold", 0.02)
        d, n = (C - A), V(A.y - C.y, C.x - A.x, 0).normalized()
        for j in range(4):                                            # a valance between them
            p, q = A + d * (j / 4), A + d * ((j + 1) / 4)
            m = (p + q) / 2
            front = [p, q, q - V(0, 0, 0.4), m - V(0, 0, 0.72), p - V(0, 0, 0.4)]
            r.loft([[v + n * 0.04 for v in front], [v - n * 0.04 for v in front]], ("flag_red", "vinyl_cream", "flag_blue", "vinyl_cream")[j])
        r.beam(A - V(0, 0, 1.75), C - V(0, 0, 1.75), 0.2, 0.14, (0, 0, 1), "gold", 0.03)


def cactus(s):
    """Zone 5. Cactus Jack: the one nobody wants to fall off."""
    base_bull(s, dict(metal="saddle_d", metal2="brassy", hide="cact", hide2="cact_l", stud="brassy", brow="cact_d", blanket="serape",
                      saddle="leather", saddle2="saddle_d", grip="saddle_d", tail="cact_d", tuft="fair_pink"))
    b, h = s.part("Body"), s.part("Head")
    for a in range(-150, 151, 30):                                    # ribs along the body, clear of the saddle
        for y0, y1 in ((-2.25, -1.02), (1.3, 2.6)):
            pts = [on_trunk(y0 + (y1 - y0) * i / 6, a, 0.0) for i in range(7)]
            b.tube(pts, [0.05, 0.13, 0.16, 0.17, 0.16, 0.13, 0.05], "cact_l" if (a // 30) % 2 else "cact_d", 6)
            if abs(a) < 130 and (a // 30) % 2 == 0:
                for y in ((-1.95, -1.3) if y1 < 0 else (1.6, 2.25)):       # a few long thorns, well apart
                    p, q = on_trunk(y, a, 0.1), on_trunk(y, a, 1.0)
                    d = (q - p).normalized() + V(0, 0.3 if y > 0 else -0.2, 0)
                    b.lathe([(0.06, 0), (0, 0.5)], 5, "tooth", M=Matrix.Translation(p) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    for sx in (1, -1):                                                # arms for horns
        pts = curve([(sx * 0.5, -2.95, 4.95), (sx * 1.25, -2.98, 4.98), (sx * 1.65, -3.0, 5.35), (sx * 1.68, -3.0, 6.0)], 4)
        h.tube(pts + [pts[-1] + V(0, 0, 0.16), pts[-1] + V(0, 0, 0.26)], [0.3] * len(pts) + [0.23, 0.08], "cact", 9)
        for e in (-1, 1):
            h.tube([p + V(0, e * 0.24, 0.05) for p in pts[2:]], 0.08, "cact_l", 5)
        flower(h, pts[-1] + V(0, 0, 0.24), (0, 0, 1), 0.38, "fair_pink", "gold")
        flower(b, on_trunk(2.2, sx * 42, 0.12), on_trunk(2.2, sx * 42, 1) - on_trunk(2.2, sx * 42, 0), 0.4, "fair_pink", "gold")
        for y in (-2.45, -2.95):
            p = on_trunk(y, sx * 58, 0.02, SKULL, 2.7)
            h.lathe([(0.06, 0), (0, 0.45)], 5, "tooth", M=Matrix.Translation(p) @ V(sx, 0.4, 0.8).to_track_quat("Z", "Y").to_matrix().to_4x4())
    flower(h, (0.0, -3.1, 5.18), (0, -0.4, 1), 0.52, "fair_pink", "gold", 6)
    mat(s, "adobe", "r_sandy", None)
    p = s.part("Pad")
    for q in (3.0, 4.0, 5.0):                                         # raked sand
        for j in range(3):
            a0 = j * TAU / 3 + q
            p.tube([(math.cos(a0 + i * 0.13) * (q + 0.12 * math.sin(i)), math.sin(a0 + i * 0.13) * (q + 0.12 * math.sin(i)), 0.44) for i in range(12)], 0.07, "adobe", 5)
    r = s.part("Ring")

    def saguaro(x, y, H, w, arms):
        def col(pts, w):
            pts = curve(pts, 2)
            r.tube(pts + [pts[-1] + V(0, 0, w * 0.5), pts[-1] + V(0, 0, w * 0.8)], [w] * len(pts) + [w * 0.75, w * 0.2], "cact", 8)
            for i in range(5):
                a = TAU * i / 5
                r.tube([p_ + V(math.cos(a) * w * 0.94, math.sin(a) * w * 0.94, 0) for p_ in pts[1:]], w * 0.16, "cact_l", 4)
            return pts[-1] + V(0, 0, w * 0.8)
        top = col([(x, y, 0), (x, y, H * 0.5), (x, y, H - w)], w)
        flower(r, top, (0, 0, 1), w * 0.9, "fair_pink", "gold")
        t = V(-y, x, 0).normalized()
        for e, z, up in arms:
            c = V(x, y, H * z)
            col([c + t * e * w * 0.6, c + t * e * w * 2.0, c + t * e * w * 2.4 + V(0, 0, 0.35), c + t * e * w * 2.4 + V(0, 0, 0.35 + up)], w * 0.6)
    for i, (x, y) in enumerate(arc(RING_R, 66, 294, 6)):
        H = (2.6, 3.6, 2.4, 3.9, 2.8, 3.3, 2.6)[i]
        saguaro(x, y, H, 0.36 if H < 3 else 0.44, ((1, 0.42, 0.7), (-1, 0.55, 0.5)) if H > 3 else ((1 if i % 2 else -1, 0.45, 0.45),))
        s.rock((1.1, 0.9, 0.6), (x * 1.03 + 0.8, y * 1.03 - 0.4, 0), "adobe", kit=r)
    pts = arc(RING_R, 66, 294, 6)
    for a, c in zip(pts, pts[1:]):                                     # rope from one to the next
        r.tube(curve([(a[0], a[1], 1.5), ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 1.0), (c[0], c[1], 1.5)], 4), 0.08, "rope", 6)


def frost(s):
    """Zone 6. Frozen Fury: carved from a glacier, snow still on its back."""
    base_bull(s, dict(metal="ice_deep", metal2="steel_l", hide="ice", hide2="snow", stud="steel_l", brow="ice_deep", blanket="nordic",
                      saddle="ice_deep", saddle2="snow", grip="steel_l", tail="ice_deep", tuft="snow"))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    for y0, y1 in ((-2.2, -1.02), (1.32, 2.6)):                         # snow lying along the top
        rows = []
        for i in range(6):
            y = y0 + (y1 - y0) * i / 5
            w = 52 + 9 * math.sin(i * 2.1)
            e = 0.02 if i in (0, 5) else 0.15
            rows.append([on_trunk(y, a / 4 * w, e if abs(a) < 4 else 0.0) for a in range(-4, 5)] + [on_trunk(y, a / 4 * w, -0.08) for a in range(4, -5, -1)])
        b.loft(rows, "snow")
    for i, y in enumerate((-2.05, -1.65, -1.25)):                       # crest
        shard(b, on_trunk(y, 0, 0.0), (0, 0.35, 1), 1.0 - 0.1 * i, 0.24, "ice")
        for sx in (1, -1):
            shard(b, on_trunk(y + 0.1, sx * 24, 0.0), (sx * 0.55, 0.3, 1), 0.62, 0.17, "ice_deep")
    for sx in (1, -1):
        for y, L in ((-1.95, 0.5), (-0.35, 0.55), (0.25, 0.75), (0.85, 0.5), (2.2, 0.55)):    # icicles
            p = on_trunk(y, sx * 122, 0.0)
            b.lathe([(0.13, 0.1), (0.1, -L * 0.35), (0, -L)], 6, "ice", at=p)
        for y0, a0 in ((-1.9, 70), (1.95, 68)):                         # light inside the ice
            gb.tube([on_trunk(y0 + 0.16 * math.sin(i * 2.4), sx * (a0 + i * 13 - 20), 0.0) for i in range(5)], [0.03, 0.08, 0.1, 0.08, 0.03], "bolt", 5)
        gh.tube([on_trunk(y, sx * a, 0.0, SKULL, 2.7) for y, a in ((-2.5, 70), (-2.85, 92), (-3.2, 104), (-3.6, 98))], [0.03, 0.07, 0.07, 0.03], "bolt", 5)
        for i in range(2):
            h.lathe([(0.1, 0.12), (0.08, -0.16), (0, -0.5 + 0.12 * i)], 6, "ice", at=(sx * (0.62 - 0.14 * i), -4.0 - i * 0.42, 3.72))
    pts = [(0.55, -2.95, 5.0), (1.3, -2.95, 5.0), (1.95, -3.15, 5.4), (2.15, -3.4, 6.2)]
    horn(h, pts, 0.32, "ice_deep", "snow", 0.66, 6)
    for sx in (1, -1):
        shard(h, (sx * 1.35, -2.95, 5.1), (sx * 0.3, 0.2, 1), 0.6, 0.14, "ice")
    mat(s, "snow", "ice", None)
    for i in range(7):
        a = TAU * i / 7 + 0.25
        gp.tube([V(math.cos(a + 0.1 * math.sin(j * 2.2 + i)) * q, math.sin(a + 0.1 * math.sin(j * 2.2 + i)) * q, 0.46) for j, q in enumerate((2.2, 2.9, 3.6, 4.3, 5.0, 5.5))], [0.03, 0.08, 0.06, 0.09, 0.06, 0.02], "bolt", 5)
    r = s.part("Ring")
    for i, (x, y) in enumerate(arc(RING_R, RING_FROM, RING_TO, 10)):
        H = (3.3, 1.9, 2.6)[i % 3]
        d = V(x, y, 0).normalized()
        shard(r, (x, y, 0), d * 0.12 + V(0, 0, 1), H, 0.5, "ice" if i % 2 else "ice_deep")
        t = V(-d.y, d.x, 0)
        shard(r, V(x, y, 0) + t * 0.6, t * 0.35 + V(0, 0, 1), H * 0.5, 0.3, "ice")
        shard(gp if i % 3 == 1 else r, V(x, y, 0) - t * 0.6, t * -0.35 + V(0, 0, 1), H * 0.55, 0.28, "bolt" if i % 3 == 1 else "ice_deep")
        s.rock((1.9, 1.3, 0.55), (x, y, 0), "snow", kit=r)


def bones(s):
    """Zone 7. Bone Rattler: a skeleton with something alight inside it."""
    base_bull(s, dict(metal="ink_l", metal2="bone_d", hide="ink", hide2="bone_w", stud="bone_d", brow="bone_w", blanket="spook",
                      saddle="ink_l", saddle2="bone_w", grip="bone_w", tail="bone_w", tuft="spook", ring=False))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    for y in (-2.12, -1.66, -1.2, 1.5, 1.95, 2.4):                       # ribs
        for sx in (1, -1):
            b.tube([on_trunk(y + 0.1 * math.sin(i * 0.5), sx * a, 0.05) for i, a in enumerate(range(6, 140, 19))], [0.13, 0.14, 0.14, 0.13, 0.12, 0.1, 0.07, 0.04][:len(range(6, 140, 19))], "bone_w", 7)
    for y in (-1.89, -1.43, 1.72, 2.17):                                 # and the light between them
        for sx in (1, -1):
            gb.tube([on_trunk(y, sx * a, 0.0) for a in range(20, 122, 17)], [0.02, 0.06, 0.08, 0.08, 0.06, 0.02], "ghost", 5)
    for i, y in enumerate((-2.2, -1.88, -1.56, -1.24, 1.45, 1.77, 2.09, 2.41)):    # backbone
        p = on_trunk(y, 0, 0.06)
        b.lathe([(0.2, -0.1), (0.23, 0.02), (0.13, 0.14), (0.05, 0.42), (0, 0.46)], 7, "bone_w", at=p)
    shell(h, SKULL, -4.3, -3.0, "bone_w", 0.05, 5, 2.7)                    # a skull for a face
    for sx in (1, -1):
        h.tube(curve([(sx * 0.93, -3.0, 4.3), (sx * 0.98, -3.5, 4.12), (sx * 0.78, -4.1, 3.98)]), 0.11, "bone_w", 7)    # cheekbone
        gh.tube([on_trunk(y, sx * 58, 0.0, SKULL, 2.7) for y in (-2.05, -2.3, -2.6, -2.9)], [0.03, 0.08, 0.08, 0.03], "ghost", 5)
        for i in range(3):                                            # teeth
            h.box((0.13, 0.13, 0.3), (sx * (0.56 - 0.02 * i), -4.3 - i * 0.2, 3.72), "bone_w", 0.03)
        for y in (1.62, -1.45):                                        # shin bones over the stub legs
            b.tube([(sx * 1.36, y - 0.02, 3.35), (sx * 1.44, y, 2.75), (sx * 1.38, y, 2.3)], [0.17, 0.11, 0.17], "bone_w", 7)
    horn(h, [(0.6, -2.95, 4.98), (1.5, -2.9, 5.0), (2.25, -3.2, 5.4), (2.35, -3.7, 6.2)], 0.33, "bone_w", "ink", 0.8)
    mat(s, "ink", "grave", None)
    for q, w in ((5.3, 0.08), (3.4, 0.06)):
        gp.tube([(math.cos(TAU * i / 44) * q, math.sin(TAU * i / 44) * q, 0.47) for i in range(44)], w, "ghost", 5, closed=True)
    p = s.part("Pad")
    for i in range(6):                                                # bones lie about between the rings
        a = TAU * i / 6 + 0.3
        c, d = V(math.cos(a) * 4.35, math.sin(a) * 4.35, 0.5), V(math.cos(a + 0.9), math.sin(a + 0.9), 0) * 0.55
        p.tube([c - d, c + d], 0.09, "bone_w", 6)
        for e in (-1, 1):
            for f in (-1, 1):
                dot(p, c + d * e * 1.08 + V(-d.y, d.x, 0) * 0.2 * f, 0.15, "bone_w", 7)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 8)
    for i, (x, y) in enumerate(pts):
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.atan2(y, x) + math.pi / 2, 4, "Z") @ Matrix.Rotation(0.09 * (-1) ** i, 4, "Y")
        if i % 2 == 0:                                                # headstones and iron railings by turns
            w, H = 0.72, 2.1 if i % 4 else 2.6
            r.prism([(-w, 0), (w, 0)] + [(math.cos(t) * w, H - w + math.sin(t) * w) for t in [math.pi * j / 8 for j in range(9)]], -0.2, 0.2, "grave_l", axis="Y", bevel=0.05, M=M)
            for e in (-1, 1):                                         # a carved pair of horns and two lines of writing
                r.tube([M @ V(x_, e * 0.21, H * 0.62 + z_) for x_, z_ in ((-0.36, 0.3), (-0.3, 0.08), (0, 0), (0.3, 0.08), (0.36, 0.3))], 0.07, "ink", 5)
                for z_ in (0.42, 0.28):
                    r.box((0.7, 0.08, 0.09), (0, e * 0.2, H * z_), "ink", 0.0, M=M)
            s.rock((2.0, 1.3, 0.4), (x, y, 0), "grave", kit=r)
        else:
            r.lathe([(0.28, 0), (0.24, 0.2), (0.15, 0.4), (0.15, 2.5)], 7, "ink_l", at=(x, y, 0))
            r.lathe([(0.3, 0), (0.34, 0.1), (0.2, 0.3)], 7, "ink_l", at=(x, y, 2.45))
            gp.lathe([(0.14, 0), (0.24, 0.22), (0.13, 0.55), (0, 0.85)], 8, "ghost", at=(x, y, 2.72))
    for a, c in zip(pts, pts[1:]):
        for z in (0.6, 1.6):
            r.beam((a[0], a[1], z), (c[0], c[1], z), 0.1, 0.1, (0, 0, 1), "ink_l", 0.0)
        for j in (1, 2, 3):
            x, y = a[0] + (c[0] - a[0]) * j / 4, a[1] + (c[1] - a[1]) * j / 4
            r.tube([(x, y, 0.1), (x, y, 1.8)], 0.06, "ink_l", 5)
            r.lathe([(0.13, 0), (0, 0.36)], 5, "ink_l", at=(x, y, 1.78))


def dragon(s):
    """Zone 8. Emerald Dragon: folded wings, a gold belly and a hoard to guard."""
    base_bull(s, dict(metal="gold", metal2="drag_d", hide="drag", hide2="drag_l", stud="gold", brow="drag_d", blanket="fair_purple",
                      saddle="fair_purple", saddle2="gold", grip="gold", tail="drag", tuft="fair_purple"))
    b, h, tl, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("Tail"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    for ys in ((-1.05, -1.4, -1.75, -2.1), (2.5, 2.2, 1.9, 1.6)):         # overlapping bands of scale, like armour
        for i, y in enumerate(ys):
            cz, hw, hh = at_y(TRUNK, y)
            q = at_y(TRUNK, y + 0.34)
            b.loft([oval(y, cz, hw + 0.03, hh + 0.03), oval(y + 0.3, q[0], q[1] + 0.13, q[2] + 0.13), oval(y + 0.34, q[0], q[1] + 0.02, q[2] + 0.02)], "drag" if i % 2 else "drag_d")
    for i in range(6):                                                # gold plates down the chest
        y = -2.32 + i * 0.25
        cz, hw, hh = at_y(TRUNK, y)
        b.box((1.15 - 0.05 * i, 0.3, 0.2), (0, y, cz - hh - 0.1), "gold", 0.06)
    spikes(b, (-2.1, -1.7, -1.3), 0.95, 0.24, "fair_purple")
    spikes(b, (1.5, 1.9, 2.3), 0.8, 0.22, "fair_purple")
    for sx in (1, -1):                                                # wings, half folded behind the saddle
        root = V(sx * 0.95, 1.45, 4.25)
        elbow = V(sx * 1.75, 1.75, 5.85)
        tips = [V(sx * 2.95, 2.5, 5.75), V(sx * 2.65, 3.15, 4.95), V(sx * 2.05, 3.35, 4.1), V(sx * 1.25, 2.75, 3.7)]
        b.tube([root, elbow], [0.2, 0.14], "drag_d", 7)
        b.lathe([(0.12, 0), (0, 0.5)], 6, "horn", M=Matrix.Translation(elbow))
        for t in tips:
            b.tube([elbow, (elbow + t) / 2 + V(sx * 0.12, 0, 0.12), t], [0.11, 0.08, 0.03], "drag_d", 6)
        edge = [root] + list(reversed(tips))
        for p, q in zip(edge, edge[1:]):                               # the skin between two fingers, sagging in at the edge
            m = (p + q) / 2 + (elbow - (p + q) / 2) * 0.2
            n = (p - elbow).cross(q - elbow).normalized() * 0.035
            for tri in ((elbow, p, m), (elbow, m, q)):
                b.loft([[v + n for v in tri], [v - n for v in tri]], "fair_purple")
        gb.tube([on_trunk(y, sx * 66, 0.1) for y in (-2.25, -1.9, -1.55, -1.15)], [0.03, 0.07, 0.07, 0.03], "drag_glow", 5)
        gb.tube([on_trunk(y, sx * 66, 0.1) for y in (1.6, 1.95, 2.3, 2.6)], [0.03, 0.07, 0.07, 0.03], "drag_glow", 5)
        for i in range(3):                                            # frill behind the cheeks
            d = V(sx * 1.0, 0.75, 0.5 - i * 0.55)
            M = Matrix.Translation((sx * 0.72, -2.75, 4.65 - i * 0.3)) @ d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            h.lathe([(0.17, 0), (0.13, 0.4), (0, 0.95)], 6, "fair_purple", M=M)
        gh.tube([(sx * 0.3, -4.55, 4.5), (sx * 0.42, -4.1, 4.66), (sx * 0.46, -3.72, 4.98)], [0.03, 0.06, 0.03], "drag_glow", 5)
    horn(h, [(0.5, -3.0, 5.0), (0.95, -2.7, 5.45), (1.25, -2.1, 5.8), (1.35, -1.5, 6.3)], 0.28, "horn", "gold", 0.72)
    h.lathe([(0.17, 0), (0.1, 0.3), (0, 0.6)], 6, "horn", M=Matrix.Translation((0, -4.6, 4.42)) @ Matrix.Rotation(0.35, 4, "X"))
    tl.prism([(0, 0.55), (0.42, 0.1), (0.2, -0.15), (0, -0.75), (-0.2, -0.15), (-0.42, 0.1)], -0.07, 0.07, "fair_purple", axis="Y", bevel=0.03, M=Matrix.Translation((0, 3.78, 2.1)))
    mat(s, "castle_st", "castle_dk", None)
    for i in range(3):                                                # claw marks that glow
        for f in range(3):
            a = TAU * i / 3 + 0.6
            M = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((3.9, (f - 1) * 0.6, 0.45))
            gp.tube([M @ V(-1.2, 0.1, 0), M @ V(0, -0.1, 0), M @ V(1.3 - 0.25 * abs(f - 1), 0.12, 0)], [0.03, 0.12, 0.03], "drag_glow", 5)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 6)
    for i, (x, y) in enumerate(pts):                                    # broken castle wall between fire bowls
        r.lathe([(0.55, 0), (0.55, 0.3), (0.42, 0.45), (0.4, 2.0), (0.6, 2.2), (0.6, 2.45)], 8, "castle_st", at=(x, y, 0))
        r.lathe([(0.3, 0), (0.55, 0.3), (0.45, 0.3), (0, 0.15)], 9, "gold", at=(x, y, 2.45))
        gp.lathe([(0.26, 0), (0.36, 0.3), (0.2, 0.75), (0, 1.15)], 8, "drag_glow", at=(x, y, 2.62))
    for i, (a, c) in enumerate(zip(pts, pts[1:])):
        for j in range(4):
            t0, t1 = 0.1 + j * 0.2, 0.1 + (j + 1) * 0.2
            A, C = V(a[0] + (c[0] - a[0]) * t0, a[1] + (c[1] - a[1]) * t0, 0), V(a[0] + (c[0] - a[0]) * t1, a[1] + (c[1] - a[1]) * t1, 0)
            H = (1.5, 1.05, 1.5, 0.9)[(i + j) % 4]
            r.beam(A + V(0, 0, H / 2), C + V(0, 0, H / 2), H, 0.5, V(a[1] - c[1], c[0] - a[0], 0), "castle_st" if (i + j) % 2 else "castle_dk", 0.05)
    for a in (74, 286):                                               # the hoard
        x, y = arc(RING_R - 0.75, a, a, 1)[0]
        r.lathe([(0.95, 0), (0.7, 0.32), (0.3, 0.62), (0, 0.7)], 11, "gold", at=(x, y, 0.4))
        shard(r, (x + 0.3, y - 0.2, 0.75), (0.4, -0.3, 1), 0.7, 0.2, "ruby_g")
        r.lathe([(0.12, 0), (0.12, 0.1), (0.05, 0.16), (0.05, 0.4), (0.24, 0.62), (0.26, 0.85), (0.18, 0.85)], 9, "gold", M=Matrix.Translation((x - 0.3, y - 0.1, 0.85)) @ Matrix.Rotation(-0.3, 4, "Y"))


def cosmic(s):
    """Zone 9. Cosmic Taurus: the one from the night sky, stars and all."""
    base_bull(s, dict(metal="gold", metal2="cos_pink", hide="cos", hide2="cos_l", stud="gold", brow="gold", blanket="cos_pink",
                      saddle="cos_l", saddle2="gold", grip="gold", tail="cos_pink", tuft="gold"))
    b, h, gb, gh, gp = s.part("Body"), s.part("Head"), s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")

    def lit(k, p, n, r):
        k.prism(star5(r, 0.4), -0.05, 0.05, "starlight", axis="Y", bevel=0.01, M=Matrix.Translation(p) @ Vector(n).normalized().to_track_quat("-Y", "Z").to_matrix().to_4x4())
    for y0, y1, key, w in ((-2.2, -1.02, "cos_pink", 9), (1.32, 2.55, "cos_blue", 9)):    # bands of nebula
        for a0 in (-104, 30):
            rows = []
            for i in range(7):
                y = y0 + (y1 - y0) * i / 6
                c, e = a0 + i * 12, w * math.sin(math.pi * (i + 0.6) / 7.2) + 3
                rows.append([on_trunk(y, c + e * u / 3, 0.035) for u in range(-3, 4)] + [on_trunk(y, c + e * u / 3, -0.04) for u in range(3, -4, -1)])
            b.loft(rows, key)
    for sx in (1, -1):                                                # the constellation, on both flanks
        for net in (((-2.15, 48), (-1.75, 70), (-1.3, 52), (-1.2, 92)), ((1.5, 44), (1.85, 70), (2.3, 52), (2.2, 94))):
            pts = [on_trunk(y, sx * a, 0.06) for y, a in net]
            for p, q in ((0, 1), (1, 2), (1, 3)):
                gb.tube([pts[p], (pts[p] + pts[q]) / 2 + (pts[p] + pts[q] - V(0, 2 * pts[p].y, 7.2)).normalized() * 0.03, pts[q]], 0.03, "starlight", 4)
            for (y, a), p, q in zip(net, pts, (0.2, 0.27, 0.17, 0.2)):
                lit(gb, p, on_trunk(y, sx * a, 1.0) - p, q)
        n = on_trunk(-2.7, sx * 70, 1.0, SKULL, 2.7) - on_trunk(-2.7, sx * 70, 0.0, SKULL, 2.7)
        lit(gh, on_trunk(-2.7, sx * 70, 0.05, SKULL, 2.7), n, 0.24)
    pts = [(0.55, -2.95, 5.0), (1.4, -2.9, 5.0), (2.2, -3.1, 5.5), (2.35, -3.3, 6.4), (1.75, -3.35, 7.1)]    # horns like a new moon
    horn(h, pts, 0.36, "gold", "gold", 0.7)
    for sx in (1, -1):
        c = curve([(x * sx, y - 0.2, z + 0.12) for x, y, z in pts])
        gh.tube(c[4:15], [0.02] + [0.07] * 9 + [0.02], "starlight", 5)
    lit(gh, (0, -3.5, 5.42), (0, -1, 0.35), 0.4)
    h.lathe([(0.12, 0), (0.12, 0.3)], 7, "gold", at=(0, -3.35, 5.0))
    M = Matrix.Translation((0, 2.05, 4.0)) @ Matrix.Rotation(0.5, 4, "X")    # a ring round the hips, as a planet has
    b.lathe([(1.55, -0.05), (2.15, -0.03), (2.15, 0.03), (1.55, 0.05)], 30, "gold", M=M, closed=True)
    gb.tube([M @ V(math.cos(TAU * i / 32) * 2.25, math.sin(TAU * i / 32) * 2.25, 0) for i in range(32)], 0.06, "starlight", 5, closed=True)
    mat(s, "gold", "cos", None)
    p = s.part("Pad")
    for arm in range(3):                                              # a galaxy on the mat
        for k, key, off, w in ((p, "cos_pink", 0.0, 0.42), (p, "cos_blue", 0.45, 0.3), (gp, "starlight", 0.2, 0.12)):
            pts, rad = [], []
            for i in range(14):
                t = i / 13
                a, q = arm * TAU / 3 + t * 3.0 + off, 2.2 + 3.1 * t
                pts.append((math.cos(a) * q, math.sin(a) * q, 0.34 if k is p else 0.45))
                rad.append(w * (1 - 0.75 * t))
            k.tube(pts, rad, key, 6)
    r, pts = s.part("Ring"), arc(RING_R, RING_FROM, RING_TO, 7)
    looks = [(("cos_pink", "gold"), True), (("cos_blue", "cos_l"), False), (("moon_g",), False), (("cos_l", "cos_pink", "gold"), True)]
    for i, (x, y) in enumerate(pts):                                    # a planet on every post
        r.lathe([(0.5, 0), (0.5, 0.25), (0.22, 0.5), (0.16, 1.6), (0.34, 1.85)], 9, "gold", at=(x, y, 0))
        keys, ringed = looks[i % 4]
        q = (0.62, 0.5, 0.42, 0.58)[i % 4]
        T_ = Matrix.Rotation(0.4 * (-1) ** i, 4, "Y")
        globe(r, (x, y, 2.55), q, keys, T_)
        if ringed:
            r.lathe([(q * 1.25, -0.03), (q * 1.7, -0.02), (q * 1.7, 0.02), (q * 1.25, 0.03)], 20, "gold", M=Matrix.Translation((x, y, 2.55)) @ T_, closed=True)
    for a, c in zip(pts, pts[1:]):
        A, C = V(a[0], a[1], 1.3), V(c[0], c[1], 1.3)
        m = (A + C) / 2 - V(0, 0, 0.42)
        gp.tube(curve([A, m, C], 4), 0.06, "starlight", 5)
        lit(gp, m, V(a[0] + c[0], a[1] + c[1], 0), 0.34)


# ---------------------------------------------------------------------------
# Yard pieces
# ---------------------------------------------------------------------------
def yard_arch(s):
    """The way in: timber posts, a sign the game writes on, and a longhorn skull of steel."""
    k, w, h = s.k, 15.0, 12.0
    for sx in (1, -1):
        x = sx * w / 2
        k.box((1.3, 1.3, h + 0.8), (x, 0, h / 2 + 0.4), "timber_v", 0.1)
        k.box((1.9, 1.9, 1.2), (x, 0, 0.6), "stone_warm", 0.12)
        k.lathe([(1.0, 0), (1.0, 0.25), (0, 0.85)], 4, "brassy", at=(x, 0, h + 0.8), rot=math.pi / 4)
        k.beam((x - sx * 0.4, 0, h - 3.2), (x - sx * 3.0, 0, h - 0.4), 0.5, 0.5, (0, 1, 0), "timber", 0.06)
        gear(k, (x, -0.75, h - 0.1), 1.05, 0.3, 12, "brassy", "steel_d", "Y")
        gear(k, (x - sx * 1.35, -0.72, h - 1.15), 0.6, 0.26, 9, "steel_d", "brassy", "Y")
        for z in (3.0, 6.0):
            k.box((1.46, 1.46, 0.3), (x, 0, z), "steel_d", 0.04)
        k.tube([(x + math.sin(TAU * i / 14) * 0.7, -0.78, 4.3 + math.cos(TAU * i / 14) * 0.85) for i in range(14)], 0.1, "rope", 6, closed=True)
        k.tube([(x + math.sin(TAU * i / 14) * 0.62, -0.92, 4.2 + math.cos(TAU * i / 14) * 0.8) for i in range(14)], 0.1, "rope", 6, closed=True)
    k.box((w + 3.4, 1.0, 1.0), (0, 0, h), "timber", 0.1)
    for z in (h - 0.72, h - 3.5):
        k.box((11.2, 0.5, 0.4), (0, -0.55, z), "timber", 0.06)
    for x in (-5.45, 5.45):
        k.box((0.4, 0.52, 3.0), (x, -0.55, h - 2.1), "timber_v", 0.06)
        for z in (h - 0.9, h - 3.3):
            dot(k, (x, -0.86, z), 0.13, "brassy", 8)
    s.part("Sign").box((10.4, 0.3, 2.4), (0, -0.55, h - 2.1), "oak", 0.03)
    k.loft([[V(x, y, h + z) for x, y in ((-a, 0.1), (-a * 0.7, -0.75), (a * 0.7, -0.75), (a, 0.1))]
            for z, a in ((0.4, 0.45), (0.9, 0.55), (1.6, 0.7), (2.3, 1.05), (3.0, 1.0), (3.3, 0.6))], "steel_l", bevel=0.06)
    horn(k, [(0.8, -0.3, h + 2.7), (2.2, -0.3, h + 2.75), (3.7, -0.35, h + 3.2), (4.5, -0.45, h + 4.3)], 0.4, "horn", "brassy", 0.7)
    for sx in (1, -1):
        s.part("GlowEyes").lathe([(0.24, 0), (0.18, 0.12), (0, 0.16)], 10, "eye", M=Matrix.Translation((sx * 0.5, -0.66, h + 2.35)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        dot(k, (sx * 0.2, -0.72, h + 0.75), 0.12, "socket", 8)


def console(s):
    """The control box beside each bull: a big lever, dials and a lamp. Front faces the player."""
    k = s.k
    k.box((2.3, 1.5, 0.35), (0, 0, 0.17), "timber", 0.06)
    k.prism([(-0.6, 0.35), (0.6, 0.35), (0.6, 3.2), (0.25, 3.3), (-0.6, 2.7)], -0.95, 0.95, "panel", bevel=0.06)
    for x in (-0.98, 0.98):
        k.prism([(-0.66, 0.3), (0.66, 0.3), (0.66, 3.28), (0.26, 3.4), (-0.66, 2.76)], x - 0.08, x + 0.08, "brassy", bevel=0.03)
    for x, z in ((-0.42, 2.1), (0.42, 2.1)):
        M = Matrix.Translation((x, -0.6, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        k.lathe([(0.33, -0.05), (0.33, 0.1), (0.26, 0.12)], 14, "brassy", M=M)
        k.lathe([(0.26, 0.11), (0, 0.12)], 14, "trim_cream", M=M)
        k.beam((x, -0.75, z), (x + 0.12, -0.75, z + 0.18), 0.05, 0.03, (0, -1, 0), "saddle", 0.0)
    for i, x in enumerate((-0.5, 0, 0.5)):
        k.cyl(0.13, 0.1, (x, -0.72, 1.35), ("vane_red", "gold", "leafy")[i], 10, "Y")
    k.box((0.24, 0.9, 0.12), (1.2, 0.05, 2.5), "steel_d", 0.03)
    k.tube([(1.24, 0.1, 2.5), (1.26, -0.35, 3.75)], [0.09, 0.07], "steel_l", 8)
    dot(k, (1.26, -0.38, 3.86), 0.22, "vane_red", 10)
    k.tube(curve([(0.5, 0.6, 1.0), (0.6, 1.3, 0.4), (0.4, 2.2, 0.12)]), 0.12, "rubber", 7)
    k.cyl(0.24, 0.14, (0, 0.3, 3.32), "brassy", 10)
    s.part("GlowLamp").lathe([(0.2, 0), (0.2, 0.2), (0, 0.38)], 10, "eye", at=(0, 0.3, 3.44))


def hat(s):
    """The rider's cowboy hat; the base is the brim, 1.25 studs across the head."""
    k, n = s.k, 24
    def brim(r, z, up):
        return [V(math.cos(TAU * i / n) * r * 0.98, math.sin(TAU * i / n) * r * 1.12, z + up * abs(math.cos(TAU * i / n)) ** 2.2 - 0.1 * abs(math.sin(TAU * i / n)) * (up > 0)) for i in range(n)]
    k.loft([brim(0.62, 0.12, 0), brim(0.95, 0.13, 0.08), brim(1.28, 0.17, 0.36), brim(1.31, 0.23, 0.38), brim(0.95, 0.24, 0.1), brim(0.66, 0.24, 0)], "felt_hat", caps=False)
    def crown(rx, ry, z, dip=0.0):
        return [V(math.cos(TAU * i / n) * rx * (1 - 0.14 * max(0, -math.sin(TAU * i / n)) * (dip > 0)), math.sin(TAU * i / n) * ry, z + dip * (abs(math.cos(TAU * i / n)) ** 1.5)) for i in range(n)]
    k.loft([crown(0.67, 0.75, 0.2), crown(0.66, 0.74, 0.5), crown(0.6, 0.68, 0.85), crown(0.5, 0.6, 1.02, 0.14), crown(0.28, 0.46, 0.98, 0.12), crown(0.06, 0.3, 0.9, 0.0)], "felt_hat")
    k.loft([crown(0.7, 0.78, 0.24), crown(0.695, 0.775, 0.42)], "hat_band")
    dot(k, (0.7, 0, 0.34), 0.1, "gold", 8)


MODELS = {"Bull_1": rusty, "Bull_2": saloon, "Bull_3": iron, "Bull_4": outlaw, "Bull_5": diablo, "Bull_6": titan,
          "Bull_Arch": yard_arch, "Bull_Console": console, "Bull_Hat": hat}
WEST = {"Bull_Barrel": barrel, "Bull_Ranch": ranch, "Bull_Rodeo": rodeo}
MORE = {"Bull_Bones": bones, "Bull_Cactus": cactus, "Bull_Carousel": carousel, "Bull_Cosmic": cosmic, "Bull_Dragon": dragon, "Bull_Frost": frost,
        "Bull_Bison": bison, "Bull_Straw": straw, "Bull_Tractor": tractor}
PACKS = {"Bull": MODELS, "BullWest": WEST, "BullMore": MORE}
P.ZONES.update(PACKS)
WP.PROPS.update(PACKS)
ALL = {**MODELS, **WEST, **MORE}
# The look of each tier. The numbered names are from when there were six.
ORDER = ("Barrel", "Straw", "1", "Tractor", "Ranch", "Bison", "2", "Carousel", "Rodeo", "Cactus", "3", "Frost", "4", "Bones", "5", "Dragon", "6", "Cosmic")


def build_model(_pack, name):
    """Like world1_packs.build_model, but bulls and the hat keep their own origin."""
    site = P.Site(900 + list(ALL).index(name[3:]) * 7)
    ALL[name[3:]](site)
    parts = {n: kit.to_object(n) for n, kit in site.kits.items()}
    for part, o in parts.items():
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
        o.name = o.data.name = "%s__%s" % (name, part)
    return parts, {"W1_Bull_Arch": 0.7, "W1_Bull_Hat": 2.0, "W1_Bull_Console": 1.1}.get(name, 1.0)


WP.build_model = build_model


def recolor_glow(o):
    m = o.data.materials[0].copy()
    bsdf = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.new(m.node_tree.nodes["Image Texture"].outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.6
    o.data.materials[0] = m


def load():
    """The finished packs, each model back on its own origin: {model: {part: object}}."""
    for pack in PACKS:
        path = os.path.join(WP.OUT, "W1Pack_%s.glb" % pack)
        bpy.ops.import_scene.gltf(filepath=path if os.path.exists(path) else os.path.join(HERE, "..", "World1", os.path.basename(path)))
    out = {}
    for o in [o for o in bpy.context.scene.objects if "__" in o.name]:
        model, part = o.name.split("__")
        out.setdefault(model, {})[part] = o
        if part.startswith(("Glow", "Eye")):
            recolor_glow(o)
    for parts in out.values():
        ref = parts.get("Pad") or parts.get("Body")
        xs = [(ref.matrix_world @ v.co).x for v in ref.data.vertices]
        x = (min(xs) + max(xs)) / 2
        for o in parts.values():
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Translation((-x, 0, 0))
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
    return out


def preview():
    out = "/tmp/w1draft" if WP.DRAFT else SA.PREV
    T.clear_scene()
    SA.setup_preview_scene((2400, 1300), 12 if WP.DRAFT else 24)
    models = load()
    for i, look in enumerate(ORDER):                                    # tier 1 front left, tier 18 back right
        for o in models["W1_Bull_" + look].values():
            o.matrix_world = Matrix.Translation(((i % 6 - 2.5) * 16.5, -14 + (i // 6) * 19, 0)) @ Matrix.Rotation(math.radians(-32), 4, "Z")
    for n, at in (("W1_Bull_Arch", (0, 45, 0)), ("W1_Bull_Console", (-8.2, -22, 0)), ("W1_Bull_Hat", (8.2, -22, 0))):
        for o in models[n].values():
            o.matrix_world = Matrix.Translation(at)
    SA.render(os.path.join(out, "bull_lineup.png"), (0, -112, 66), (0, 4, 0), 42)


def main():
    if "--only-preview" not in sys.argv:
        for pack in [sys.argv[sys.argv.index("--pack") + 1]] if "--pack" in sys.argv else PACKS:
            WP.build_pack(pack)
            WP.check(pack)
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
