"""Decorations for the market that Alex places himself with the map tool (src/shared/MapPieces.luau).

    python assets/blender/market_decor.py                         # bake, export, check, previews
    python assets/blender/market_decor.py --draft [--only a,b]    # small quick bakes into /tmp/decor_draft

Writes assets/Props/FarmPack_MarketDecor.glb and two textures (assets/textures/market_decor_*.png). Packs: see decor_pack.py; the models
are called Prop_Mkt_<name>, fronts to -Y. `Body` is what you bump into and stand things on, `Soft` is leaves, petals and straw, `Glow`
shines at night. Tables and shelves have a level, empty top, and the small things stand on them.
Alex has trypophobia: no seeds, holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401
from mathutils import Matrix, Vector

import decor_pack as D
import garden as G
import village_props as P
from decor_pack import TAU, ball, blades, bloom, fin, leaf, sol

T, R = Matrix.Translation, Matrix.Rotation
UP = Vector((0, 0, 1))
RAD = math.radians

D.B.PAINTS.update({
    "top_w": P.wood((196, 142, 88), (228, 178, 120), "y"), "top_x": P.wood((196, 142, 88), (228, 178, 120), "x"),
    "red_w": P.wood((188, 62, 50), (216, 90, 70), "h"), "red_v": P.wood((188, 62, 50), (216, 90, 70), "v"),
    "mint_w": P.wood((120, 184, 158), (162, 216, 190), "h"), "mint_v": P.wood((120, 184, 158), (162, 216, 190), "v"),
    "cream_w": P.wood((234, 220, 186), (252, 242, 216), "h", gap=(190, 172, 140), grain=0.5),
    "cream_v": P.wood((234, 220, 186), (252, 242, 216), "v", gap=(190, 172, 140), grain=0.5),
    "blue_v": P.wood((84, 138, 180), (122, 172, 206), "v"),
    "cl_red": sol((204, 62, 54), (230, 96, 80), 0.6), "cl_cream": sol((246, 236, 212), (255, 250, 236), 0.6), "cl_pink": sol((236, 158, 158), (248, 190, 186), 0.6),
    "cl_blue": sol((92, 144, 192), (134, 180, 216), 0.6), "cl_yel": sol((244, 190, 76), (255, 218, 122), 0.6), "cl_green": sol((98, 164, 112), (140, 198, 144), 0.6),
    "pil_y": sol((244, 196, 92), (255, 218, 126), 0.6), "pil_r": sol((206, 76, 66), (226, 102, 88), 0.6),
    "slate": sol((52, 64, 62), (74, 88, 84), 0.5), "chalk": sol((236, 238, 230), (252, 252, 246), 0.5), "chalk_o": sol((244, 150, 84), (252, 178, 116), 0.5), "chalk_g": sol((136, 200, 126), (166, 220, 152), 0.5),
    "face": sol((248, 244, 230), (255, 253, 244), 0.5), "ink": sol((48, 46, 58), (70, 68, 82), 0.5), "gr_iron": sol((44, 84, 74), (72, 122, 106), 0.7),
    "sackc": sol((214, 184, 132), (238, 214, 168), 0.9), "denim": sol((70, 104, 156), (104, 142, 190), 0.8), "plaid": sol((200, 72, 56), (226, 104, 80), 0.6),
    "blush": sol((240, 148, 120), (250, 176, 146), 0.6), "lemon": sol((250, 212, 50), (255, 236, 110), 0.8), "drink": sol((252, 226, 110), (255, 240, 160), 0.6),
    "glass": sol((196, 226, 234), (232, 246, 250), 0.6), "crust": sol((206, 138, 72), (236, 180, 108), 1.0), "crust_l": sol((232, 180, 112), (248, 210, 150), 1.0),
    "cherry": sol((172, 28, 44), (214, 56, 62), 0.7), "honey": sol((232, 148, 24), (255, 190, 64), 0.7), "cheese": sol((248, 196, 76), (255, 222, 126), 0.7),
    "rind": sol((206, 62, 46), (230, 92, 66), 0.7), "gold_r": sol((240, 184, 66), (255, 226, 130), 0.8), "pump_g": sol((230, 112, 28), (254, 156, 60), 0.7),
})


for _k in ("sackc", "blush", "hay_b", "pil_y", "pil_r"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.2, edge_amt=0.0, top=0.05)
D.B.FINISH["pump_g"] = dict(ao_dist=0.5, ao_amt=0.75, edge_amt=0.0, top=0.05)


def face_to(k, pts, M, key):
    """A flat drawing in the plane of M (its x to the right, its y up, looking along its z)."""
    fin(k, [M @ Vector((x, y, 0)) for x, y in pts], key, 0.02)


def disc(r, n=20, x=0.0, y=0.0, sx=1.0, sy=1.0):
    return [(x + r * sx * math.cos(TAU * i / n), y + r * sy * math.sin(TAU * i / n)) for i in range(n)]


def wheel(k, M, r, rim="crate_a", hub="iron", spokes=8):
    """A cart's wheel about the z of M."""
    k.lathe([(r * 0.84, -0.09), (r * 0.98, -0.1), (r * 0.98, 0.1), (r * 0.84, 0.09)], 22, rim, M=M, closed=True)
    k.lathe([(r * 0.97, -0.11), (r * 1.0, -0.11), (r * 1.0, 0.11), (r * 0.97, 0.11)], 22, "iron", M=M, closed=True)
    k.lathe([(0.0, -0.2), (r * 0.15, -0.18), (r * 0.18, 0.0), (r * 0.15, 0.18), (0.0, 0.2)], 12, hub, M=M, caps=False)
    for i in range(spokes):
        a = TAU * i / spokes
        d = Vector((math.cos(a), math.sin(a), 0))
        k.tube([M @ (d * r * 0.12), M @ (d * r * 0.88)], 0.055 + r * 0.01, "post_v", 6)


def awning(k, x0, x1, y0, z0, y1, z1, n, a, b, drop=0.5):
    """A striped cloth from the back edge (y0, z0) down to the front (y1, z1) with a scalloped hem, seen from both sides."""
    w = (x1 - x0) / n
    for i in range(n):
        key = a if i % 2 else b
        xs = [x0 + w * (i + j / 4) for j in range(5)]
        rows = [[(x, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t - 0.16 * math.sin(math.pi * t)) for x in xs] for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        rows.append([(x, y1 - 0.02, z1 - drop * (0.55 + 0.45 * math.sin(math.pi * j / 4))) for j, x in enumerate(xs)])
        k.loft([[(x, y, z + 0.06) for x, y, z in r] + [(x, y, z) for x, y, z in reversed(r)] for r in rows], key)


def cloth(k, w, d, z, keys, n, hang=0.55):
    """A striped cloth over a table, hanging down in front and behind. Its top is level."""
    sw = w / n
    for i in range(n):
        x = -w / 2 + sw * (i + 0.5)
        key = keys[i % len(keys)]
        k.box((sw, d + 0.1, 0.05), (x, 0, z + 0.025), key, 0.0)
        for q in (-1, 1):
            low = hang * (1.0 if i % 2 else 0.84)
            k.box((sw, 0.05, low), (x, q * (d / 2 + 0.03), z + 0.05 - low / 2), key, 0.0)


# ---------------------------------------------------------------------------
# To stand things on
# ---------------------------------------------------------------------------

def Table(s, rng):
    """A trestle table with a red and cream cloth."""
    k = s("Body")
    w, d, h = 6.0, 2.8, 2.9
    for i in range(4):
        k.box((w, d / 4 - 0.02, 0.18), (0, -d / 2 + d / 4 * (i + 0.5), h - 0.09), ("top_x", "crate_b")[i % 2], 0.03)
    for q in (-1, 1):
        x = q * (w / 2 - 0.75)
        k.box((0.24, d - 0.3, 0.2), (x, 0, h - 0.28), "post_v", 0.04)
        for p in (-1, 1):
            k.beam((x, p * 0.28, h - 0.3), (x, p * (d / 2 - 0.12), 0.02), 0.24, 0.2, (1, 0, 0), "post_v", 0.04)
        k.box((0.16, d - 1.05, 0.16), (x, 0, 1.25), "crate_b", 0.03)
    k.beam((-w / 2 + 0.8, 0, 1.25), (w / 2 - 0.8, 0, 1.25), 0.16, 0.2, (0, 1, 0), "crate_b", 0.03)
    cloth(k, 3.6, d, h, ("cl_cream", "cl_red"), 7)


def Counter(s, rng):
    """A painted counter with a garland of little flags along its front."""
    k = s("Body")
    w, d, h = 7.0, 2.2, 3.3
    for q in (-1, 1):
        for p in (-1, 1):
            k.box((0.34, 0.34, h - 0.2), (q * (w / 2 - 0.3), p * (d / 2 - 0.25), (h - 0.2) / 2), "post_v", 0.05)
        k.box((0.14, d - 0.7, h - 0.7), (q * (w / 2 - 0.3), 0, h / 2 - 0.05), "mint_w", 0.03)
    n = 9
    bw = (w - 0.94) / n
    for i in range(n):
        k.box((bw - 0.03, 0.14, h - 0.62), (-(w - 0.94) / 2 + bw * (i + 0.5), -d / 2 + 0.26, h / 2 - 0.06), "mint_v", 0.03)
    k.box((w - 0.9, 0.18, 0.24), (0, -d / 2 + 0.2, 0.42), "cream_w", 0.04)
    k.box((w - 0.7, d - 0.6, 0.12), (0, 0.1, 1.3), "crate_b", 0.02)
    for i in range(3):
        k.box((w, d / 3 - 0.02, 0.2), (0, -d / 2 + d / 3 * (i + 0.5), h - 0.1), ("top_x", "crate_a", "top_x")[i], 0.04)
    y = -d / 2 + 0.13
    line = [Vector((-w / 2 + 0.4 + (w - 0.8) * t, y, h - 0.36 - 0.34 * math.sin(math.pi * (t * 2 % 1.0 if t < 1 else 1)))) for t in [i / 16 for i in range(17)]]
    k.tube(line, 0.03, "twine", 5)
    for i in range(8):
        c = (line[i * 2] + line[i * 2 + 1]) / 2 + Vector((0.2, -0.035, 0))
        fin(k, [c + Vector((-0.27, 0, 0)), c + Vector((0.0, 0, -0.62)), c + Vector((0.27, 0, 0))], ("cl_red", "cl_yel", "cl_cream", "cl_blue")[i % 4], 0.03)


def Steps(s, rng):
    """Three broad steps, for showing things off."""
    k = s("Body")
    w, t = 6.0, 1.4
    for i in range(3):
        h, y = 1.1 * (i + 1), -t + t * i
        for j in range(2):
            k.box((w, t / 2 - 0.02, 0.16), (0, y - t / 4 + t / 2 * j, h - 0.08), ("top_x", "crate_a")[j], 0.03)
        k.box((w - 0.24, 0.16, 0.96), (0, y - t / 2 + 0.05, h - 0.62), ("cream_w", "red_w", "cream_w")[i], 0.03)
        for q in (-1, 1):
            k.box((0.2, t - 0.06, h - 0.16), (q * (w / 2 - 0.16), y, (h - 0.16) / 2), "red_v", 0.03)
            k.box((0.26, 0.26, h - 0.16), (q * (w / 2 - 0.15), y - t / 2 + 0.15, (h - 0.16) / 2), "post_v", 0.03)
    k.box((w - 0.24, 0.12, 3.1), (0, t * 1.5 - 0.1, 1.55), "red_v", 0.03)


def Shelf(s, rng):
    """A tall open shelf: three boards and a top."""
    k = s("Body")
    w, d, h = 5.0, 1.9, 6.0
    for q in (-1, 1):
        for p in (-1, 1):
            k.box((0.26, 0.26, h), (q * (w / 2 - 0.15), p * (d / 2 - 0.15), h / 2), "post_v", 0.04)
        for z in (0.95, 2.75, 4.5):
            k.box((0.12, d - 0.4, 0.14), (q * (w / 2 - 0.15), 0, z - 0.34), "crate_b", 0.02)
    for z in (0.7, 2.45, 4.2, h + 0.08):
        for j in range(2):
            k.box((w + (0.24 if z > h else -0.02), d / 2 + (0.08 if z > h else -0.02), 0.16), (0, (j - 0.5) * (d / 2 + (0.1 if z > h else 0)), z), ("top_x", "crate_a")[j], 0.03)
    for i in range(9):
        k.box((w / 9 - 0.015, 0.08, h - 0.5), (-w / 2 + w / 9 * (i + 0.5), d / 2 - 0.06, h / 2 + 0.2), "blue_v", 0.02)
    k.prism([(-w / 2 - 0.1, h - 0.02), (w / 2 + 0.1, h - 0.02), (w / 2 + 0.1, h - 0.3), (1.2, h - 0.34), (0.0, h - 0.62), (-1.2, h - 0.34), (-w / 2 - 0.1, h - 0.3)], -d / 2 - 0.07, -d / 2 + 0.03, "cream_w", axis="Y", bevel=0.02)


def BarrelTable(s, rng):
    """A round board on a barrel."""
    k = s("Body")
    P.Barrel(lambda part: k, rng)
    k.lathe([(0.0, 2.9), (1.75, 2.9), (1.84, 2.96), (1.84, 3.08), (1.76, 3.14), (0.0, 3.14)], 28, "top_x", caps=False)
    k.lathe([(1.83, 2.95), (1.89, 2.97), (1.89, 3.07), (1.83, 3.09)], 28, "iron", closed=True)


def Pallets(s, rng):
    """Two pallets on top of each other: a low platform."""
    k = s("Body")
    w = 4.4
    for lev in range(2):
        z, turn = lev * 0.78, R(RAD(3 if lev else 0), 4, "Z")
        for y in (-w / 2 + 0.2, 0, w / 2 - 0.2):
            k.box((w - 0.1, 0.34, 0.14), (0, y, z + 0.08), "crate_b", 0.02, M=turn)
            for x in (-w / 2 + 0.3, 0, w / 2 - 0.3):
                k.box((0.44, 0.34, 0.38), (x, y, z + 0.34), "post_v", 0.03, M=turn)
        for i in range(6):
            k.box((w / 6 - 0.06, w, 0.18), (-w / 2 + w / 6 * (i + 0.5), 0, z + 0.63), ("top_w", "crate_y")[i % 2], 0.03, M=turn)


def Picnic(s, rng):
    """A picnic table with a checked cloth. The top is free."""
    k = s("Body")
    w, h = 7.0, 3.0
    for i in range(4):
        k.box((w, 0.72, 0.18), (0, -1.125 + i * 0.75, h - 0.09), ("top_x", "crate_a")[i % 2], 0.03)
    for q in (-1, 1):
        for i in range(2):
            k.box((w, 0.5, 0.18), (0, q * (2.2 + i * 0.53), 1.72), ("top_x", "crate_a")[i], 0.03)
        x = q * (w / 2 - 1.1)
        k.box((0.2, 5.5, 0.26), (x, 0, 1.5), "post_v", 0.03)
        k.box((0.2, 2.8, 0.24), (x, 0, h - 0.3), "post_v", 0.03)
        for p in (-1, 1):
            k.beam((x + 0.19, p * 0.7, h - 0.2), (x + 0.19, p * 1.95, 0.04), 0.3, 0.2, (1, 0, 0), "post_v", 0.04)
    n, c = 6, 0.52                                                # the check: squares of three colours, one level sheet
    for i in range(n):
        for j in range(7):
            a, b = i % 2, j % 2
            k.box((c, c, 0.05), (-c * n / 2 + c * (i + 0.5), -c * 3.5 + c * (j + 0.5), h + 0.03), ("cl_cream", "cl_pink", "cl_red")[a + b], 0.0)
        for q in (-1, 1):
            k.box((c, 0.05, 0.42), (-c * n / 2 + c * (i + 0.5), q * (c * 3.5 + 0.02), h - 0.155), ("cl_pink", "cl_red")[i % 2], 0.0)


# ---------------------------------------------------------------------------
# To look at
# ---------------------------------------------------------------------------

def FlowerCart(s, rng):
    """A cart of flowers under a striped roof."""
    k, g = s("Body"), s("Soft")
    w, d, z = 5.6, 2.7, 2.1
    k.box((w, d, 0.2), (0, 0, z), "crate_b", 0.03)
    for q in (-1, 1):
        k.box((w, 0.14, 0.8), (0, q * (d / 2 - 0.05), z + 0.42), "mint_w", 0.03)
        k.box((w + 0.16, 0.26, 0.14), (0, q * (d / 2 - 0.05), z + 0.86), "cream_w", 0.03)
        k.box((0.14, d - 0.2, 0.8), (q * (w / 2 - 0.05), 0, z + 0.42), "mint_w", 0.03)
        k.box((0.26, d, 0.14), (q * (w / 2 - 0.05), 0, z + 0.86), "cream_w", 0.03)
        for p in (-1, 1):
            k.box((0.2, 0.2, 4.2 if p > 0 else 3.6), (q * (w / 2 - 0.08), p * (d / 2 - 0.08), z + (2.1 if p > 0 else 1.8)), "cream_v", 0.04)
        wheel(k, T((1.0, q * (d / 2 + 0.3), 1.42)) @ R(math.pi / 2, 4, "X"), 1.42)
        k.box((0.22, 0.22, z), (-w / 2 + 0.4, q * (d / 2 - 0.3), z / 2), "post_v", 0.04)
        k.tube([(-w / 2 + 0.4, q * 0.95, z - 0.05), (-w / 2 - 0.9, q * 0.95, z + 0.18), (-w / 2 - 1.5, q * 0.9, z + 0.34)], 0.1, "rail_h", 7)
    k.tube([(-w / 2 - 1.45, -0.98, z + 0.32), (-w / 2 - 1.45, 0.98, z + 0.32)], 0.1, "rail_h", 7)
    k.tube([(1.0, -d / 2 - 0.4, 1.42), (1.0, d / 2 + 0.4, 1.42)], 0.1, "iron", 8)
    awning(k, -w / 2 - 0.2, w / 2 + 0.2, d / 2 + 0.25, z + 4.55, -d / 2 - 0.65, z + 3.75, 8, "umb_pink", "umb_cream")
    k.box((w - 0.4, d - 0.4, 0.5), (0, 0, z + 0.45), "loam", 0.0)
    kinds = (("rose_p", "five"), ("tulip_y", "tulip"), ("violet", "daisy"), ("daisy", "daisy"), ("rose_r", "tulip"))
    for i in range(5):                                             # each kind in a bunch of its own
        x = -w / 2 + 0.7 + i * (w - 1.4) / 4
        for y in (-0.62, 0.62):
            G.bush(g, rng, (x, y, z + 0.9), 0.52, squash=0.7, spacing=0.3, length=0.42)
            key, kind = kinds[(i + (2 if y > 0 else 0)) % 5]
            for j in range(4):
                a = TAU * j / 4 + 0.5
                G.stalk(g, rng, x + 0.3 * math.cos(a), y + 0.3 * math.sin(a), z + 1.1, (0.7 if y < 0 else 1.1) + 0.12 * (j % 2), key, kind, 0.27, 0.1)


def Clock(s, rng):
    """The market's clock on an iron post, with a face on both sides."""
    k = s("Body")
    k.lathe([(1.05, 0.0), (1.05, 0.28), (0.85, 0.36), (0.8, 0.9), (0.55, 1.1), (0.42, 1.5), (0.3, 1.7), (0.22, 2.2), (0.2, 6.6), (0.3, 6.75), (0.3, 6.95), (0.2, 7.05)], 16, "gr_iron", caps=False)
    for z, r in ((0.95, 0.8), (1.66, 0.38), (6.85, 0.33)):
        k.lathe([(r - 0.04, z - 0.06), (r + 0.05, z - 0.04), (r + 0.05, z + 0.04), (r - 0.04, z + 0.06)], 16, "brass_l", closed=True)
    c = Vector((0, 0, 8.5))
    M = T(c) @ R(math.pi / 2, 4, "X")
    k.lathe([(1.2, -0.42), (1.5, -0.46), (1.62, -0.3), (1.62, 0.3), (1.5, 0.46), (1.2, 0.42)], 30, "gr_iron", M=M, closed=True)
    for q in (-1, 1):
        k.lathe([(1.2, q * 0.43), (1.32, q * 0.5), (1.4, q * 0.46)], 30, "brass_l", M=M, caps=False)
        F = T(c + Vector((0, -q * 0.385, 0))) @ (Matrix.Identity(4) if q > 0 else R(math.pi, 4, "Z")) @ R(math.pi / 2, 4, "X")
        k.lathe([(0.0, 0.0), (1.28, 0.0)] if q > 0 else [(0.0, 0.0), (1.28, 0.0)], 30, "face", M=F, caps=False)
        for i in range(12):
            H = F @ T((0, 0, 0.025)) @ R(-TAU * i / 12, 4, "Z")
            ln, wd = (0.3, 0.06) if i % 3 == 0 else (0.16, 0.035)
            face_to(k, [(-wd, 1.14 - ln), (wd, 1.14 - ln), (wd, 1.14), (-wd, 1.14)], H, "ink")
        for a, ln, wd in ((-TAU * 10.16 / 12, 0.62, 0.075), (-TAU * 10 / 60, 0.92, 0.05)):
            face_to(k, [(-wd, -0.16), (wd, -0.16), (wd * 0.5, ln), (-wd * 0.5, ln)], F @ T((0, 0, 0.05)) @ R(a, 4, "Z"), "ink")
        k.lathe([(0.0, 0.0), (0.1, 0.0), (0.08, 0.08), (0.0, 0.1)], 12, "brass_l", M=F, caps=False)
    k.lathe([(0.5, 10.05), (0.34, 10.2), (0.2, 10.24), (0.12, 10.4), (0.0, 10.4)], 14, "gr_iron", caps=False)
    k.tube([(0, 0, 10.3), (0, 0, 11.0)], 0.05, "brass_l", 8)       # a rooster turns with the wind on top
    hen = [(-0.95, 0.62), (-0.62, 0.95), (-0.36, 0.62), (0.1, 0.5), (0.34, 0.72), (0.4, 1.06), (0.56, 1.2), (0.7, 1.02), (0.92, 0.9), (0.68, 0.8), (0.6, 0.42), (0.3, 0.1), (-0.1, 0.0), (-0.46, 0.14)]
    k.prism([(x, z + 10.95) for x, z in hen], -0.05, 0.05, "brass_l", axis="Y", bevel=0.015)
    for q in (-1, 1):                                              # arms with a bow
        k.tube([(q * 0.25, 0, 5.3), (q * 0.9, 0, 5.45), (q * 1.2, 0, 6.2), (q * 1.05, 0, 7.4)], 0.07, "gr_iron", 7)


def Scarecrow(s, rng):
    """A friendly one, in overalls and a straw hat."""
    k, g = s("Body"), s("Soft")
    k.box((0.26, 0.26, 5.2), (0, 0.1, 2.6), "post_v", 0.04)
    k.tube([(-2.35, 0.05, 4.35), (2.35, 0.05, 4.35)], 0.11, "rail_h", 7)
    rows = lambda prof, n=14: [[(x0 + rx * math.cos(TAU * i / n), y0 + ry * math.sin(TAU * i / n), z) for i in range(n)] for x0, y0, z, rx, ry in prof]
    for q in (-1, 1):                                              # trousers, rolled up over straw
        k.loft(rows([(q * 0.42, 0, 1.15, 0.4, 0.38), (q * 0.4, 0, 1.3, 0.42, 0.4), (q * 0.36, 0, 2.2, 0.42, 0.42), (q * 0.3, 0, 2.75, 0.46, 0.46)]), "denim")
        k.lathe([(0.4, 1.1), (0.47, 1.12), (0.47, 1.34), (0.4, 1.36)], 14, "glaze_b", at=(q * 0.42, 0, 0), closed=True)
        k.tube([(q * 0.7, 0, 4.15), (q * 1.3, 0, 4.3), (q * 1.95, 0, 4.28)], [0.42, 0.37, 0.4], "plaid", 12)
        k.lathe([(0.34, 0.0), (0.42, 0.02), (0.42, 0.16), (0.34, 0.18)], 12, "cl_cream", M=T((q * 1.86, 0, 4.28)) @ R(q * math.pi / 2, 4, "Y"), closed=True)
        for i in range(9):                                         # straw hands and feet
            a = TAU * i / 9
            o = Vector((0, math.cos(a), math.sin(a))) * 0.2
            b = Vector((q * 2.0, 0, 4.28)) + o
            fin(g, [b + Vector((0, 0.05, 0.05)), b - Vector((0, 0.05, 0.05)), b + o * 1.3 + Vector((q * rng.uniform(0.35, 0.5), 0, 0))], ("straw_l", "hay_a")[i % 2], 0.03)
            o = Vector((math.cos(a), math.sin(a), 0)) * 0.24
            b = Vector((q * 0.42, 0, 1.18)) + o
            fin(g, [b + Vector((-o.y, o.x, 0)) * 0.3, b - Vector((-o.y, o.x, 0)) * 0.3, b + o * 0.5 - UP * rng.uniform(0.35, 0.5)], ("straw_l", "hay_a")[i % 2], 0.03)
    k.loft(rows([(0, 0, 2.6, 0.72, 0.5), (0, 0, 3.0, 0.8, 0.56), (0, 0, 3.7, 0.84, 0.56), (0, 0, 4.35, 0.78, 0.48), (0, 0, 4.66, 0.42, 0.34)], 18), "plaid")
    k.loft(rows([(0, 0, 2.5, 0.76, 0.54), (0, 0, 2.9, 0.84, 0.6), (0, 0, 3.24, 0.855, 0.605)], 18), "denim")
    k.loft([[(-0.5, -0.6, 3.1), (0.5, -0.6, 3.1), (0.5, -0.5, 3.1), (-0.5, -0.5, 3.1)], [(-0.44, -0.6, 3.95), (0.44, -0.6, 3.95), (0.44, -0.48, 3.95), (-0.44, -0.48, 3.95)]], "denim", bevel=0.03)
    for q in (-1, 1):
        k.tube([(q * 0.36, -0.6, 3.9), (q * 0.4, -0.5, 4.3), (q * 0.36, -0.1, 4.66), (q * 0.36, 0.4, 4.4)], 0.08, "glaze_b", 6)
        k.lathe([(0.0, 0.0), (0.1, 0.0), (0.08, 0.05), (0.0, 0.06)], 12, "brass_l", M=T((q * 0.35, -0.64, 3.84)) @ R(math.pi / 2, 4, "X"), caps=False)
    k.box((0.44, 0.06, 0.36), (0, -0.62, 3.5), "cl_yel", 0.02)
    P.smooth(k, (0, 0, 5.35), lambda: ball(k, (0, 0, 5.35), 0.74, "sackc", 20, 12, 0.95))
    k.lathe([(0.36, 4.58), (0.46, 4.62), (0.46, 4.76), (0.36, 4.8)], 16, "twine", closed=True)
    def on(x, z, out=0.0):                                         # a point on the front of the head
        y = math.sqrt(max(0.74 ** 2 - x * x - (z / 0.95) ** 2, 0.01))
        return Vector((x, -y - out, 5.35 + z))
    for q in (-1, 1):
        p = on(q * 0.27, 0.1, 0.0)
        n = (p - Vector((0, 0, 5.35))).normalized()
        M = T(p) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
        k.lathe([(0.0, 0.05), (0.09, 0.045), (0.125, 0.0)], 16, "ink", M=M, caps=False)
        k.lathe([(0.0, 0.07), (0.035, 0.055)], 10, "face", M=M @ T((-0.03, 0.045, 0)), caps=False)
        p = on(q * 0.44, -0.14, 0.0)
        M = T(p) @ (p - Vector((0, 0, 5.35))).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        k.lathe([(0.0, 0.03), (0.11, 0.02), (0.13, -0.01)], 14, "blush", M=M, caps=False)
    k.tube([on(x, -0.28 + 0.34 * (x / 0.34) ** 2 * 0.45, 0.005) for x in (-0.34, -0.22, -0.1, 0.0, 0.1, 0.22, 0.34)], 0.028, "ink", 6)
    p = on(0, -0.06)
    k.loft([[p + Vector((x, 0.03, z)) for x, z in ((-0.1, -0.06), (0.1, -0.06), (0.0, 0.11))], [p + Vector((x, -0.09, z)) for x, z in ((-0.05, -0.03), (0.05, -0.03), (0.0, 0.05))]], "pump")
    H = T((0, 0.03, 5.78)) @ R(RAD(-5), 4, "X") @ R(RAD(4), 4, "Y")
    k.lathe([(0.55, -0.02), (1.3, -0.12), (1.36, -0.07), (1.32, -0.03), (0.74, 0.08), (0.64, 0.5), (0.5, 0.64), (0.0, 0.68)], 24, "hay_b", M=H, caps=False)
    k.lathe([(0.0, -0.04), (0.6, -0.06), (1.32, -0.13)], 24, "hay_d", M=H, caps=False)
    k.lathe([(0.72, 0.09), (0.76, 0.1), (0.715, 0.3), (0.68, 0.3)], 24, "cl_red", M=H, closed=True)
    for i in range(10):                                            # straw hair
        a = math.pi * (0.06 + 0.88 * i / 9)
        b = Vector((0.68 * math.cos(a), 0.66 * math.sin(a), 5.68))
        t = Vector((-math.sin(a), math.cos(a), 0)) * 0.1
        fin(g, [b + t, b - t, b + Vector((b.x * 0.3, b.y * 0.3, -0.55 - 0.1 * (i % 2)))], ("straw_l", "hay_a")[i % 2], 0.03)
    c = H @ Vector((0.56, -0.5, 0.22))
    bloom(g, c, (0.6, -0.8, 0.35), 0.28, "daisy", "lily_heart", 8)
    for i in range(7):
        a = TAU * i / 7
        blades(g, rng, 0.25 * math.cos(a), 0.1 + 0.25 * math.sin(a), 0.0, ("turf", "turf_l")[i % 2], 5, 0.4, 0.5)


def Lemonade(s, rng):
    """A lemonade stand."""
    k = s("Body")
    w, d, h = 5.2, 2.4, 3.1
    for i in range(7):
        k.box((w / 7 - 0.03, 0.14, h - 0.35), (-w / 2 + w / 7 * (i + 0.5), -d / 2 + 0.12, h / 2 - 0.05), ("cl_yel", "cream_v")[i % 2], 0.03)
    for q in (-1, 1):
        k.box((0.14, d - 0.3, h - 0.35), (q * (w / 2 - 0.1), 0, h / 2 - 0.05), "cream_w", 0.03)
        for p in (-1, 1):
            k.box((0.24, 0.24, 6.9 if p > 0 else 6.3), (q * (w / 2 - 0.05), p * (d / 2 - 0.05), 3.45 if p > 0 else 3.15), "post_v", 0.04)
    k.box((w + 0.5, d + 0.45, 0.2), (0, 0, h - 0.1), "top_x", 0.05)
    awning(k, -w / 2 - 0.25, w / 2 + 0.25, d / 2 + 0.2, 7.2, -d / 2 - 0.55, 6.55, 7, "umb_cream", "umb_butter", 0.45)
    k.box((3.3, 0.16, 0.95), (0, -d / 2 - 0.02, 1.75), "cream_w", 0.05)   # its sign: a lemon and a glass
    F = T((0, -d / 2 - 0.115, 1.75)) @ R(math.pi / 2, 4, "X")
    for x in (-0.95, 0.95):
        face_to(k, disc(0.3, 18, x, 0, 1.25, 0.95), F, "lemon")
        face_to(k, [(x + 0.3, 0.1), (x + 0.48, 0.05), (x + 0.48, -0.05), (x + 0.3, -0.1)], F, "lemon")
        face_to(k, [(x - 0.3, 0.16), (x - 0.42, 0.42), (x - 0.1, 0.34)], F, "chalk_g")
    face_to(k, [(-0.25, 0.32), (-0.18, -0.34), (0.18, -0.34), (0.25, 0.32)], F, "glass")
    face_to(k, [(-0.225, 0.14), (-0.165, -0.3), (0.165, -0.3), (0.225, 0.14)], F @ T((0, 0, 0.015)), "cl_yel")
    c = (-1.35, -0.2, h)                                           # a jug, two glasses, three lemons
    k.lathe([(0.0, 0.0), (0.42, 0.0), (0.5, 0.1), (0.5, 0.75), (0.36, 1.0), (0.4, 1.2), (0.34, 1.2), (0.3, 1.0), (0.0, 0.98)], 20, "drink", at=c, caps=False)
    k.lathe([(0.5, 0.74), (0.37, 1.0), (0.42, 1.24), (0.34, 1.22)], 20, "glass", at=c, caps=False)
    k.tube([(c[0] - 0.38, c[1], h + 1.06), (c[0] - 0.85, c[1], h + 0.95), (c[0] - 0.85, c[1], h + 0.5), (c[0] - 0.48, c[1], h + 0.34)], 0.06, "glass", 7)
    for x, y in ((-0.3, -0.5), (0.25, -0.2)):
        k.lathe([(0.0, 0.0), (0.16, 0.0), (0.21, 0.42), (0.0, 0.42)], 14, "drink", at=(x, y, h), caps=False)
        k.lathe([(0.212, 0.4), (0.225, 0.56), (0.195, 0.56), (0.19, 0.42)], 14, "glass", at=(x, y, h), caps=False)
        k.tube([(x + 0.02, y, h + 0.3), (x + 0.14, y, h + 0.86)], 0.025, "cl_red", 6)
    for x, y, a in ((1.1, -0.45, 0.3), (1.65, -0.2, 1.4), (1.3, 0.25, 2.3)):
        M = T((x, y, h + 0.23)) @ R(a, 4, "Z") @ R(math.pi / 2, 4, "Y")
        k.lathe([(0.0, -0.4), (0.06, -0.36), (0.16, -0.24), (0.23, 0.0), (0.16, 0.24), (0.06, 0.36), (0.0, 0.4)], 14, "lemon", M=M, caps=False)


def ChalkSign(s, rng):
    """A folding board with a carrot drawn on both sides."""
    k = s("Body")
    for q in (-1, 1):
        M = (Matrix.Identity(4) if q > 0 else R(math.pi, 4, "Z")) @ T((0, -0.95, 0)) @ R(RAD(-14), 4, "X")
        k.box((2.3, 0.1, 3.3), (0, 0.02, 1.95), "slate", 0.0, M=M)
        for p in (-1, 1):
            k.box((0.24, 0.24, 4.0), (p * 1.2, 0, 2.0), "post_v", 0.04, M=M)
        for z in (0.45, 3.6):
            k.box((2.4, 0.2, 0.26), (0, 0, z), "crate_a", 0.04, M=M)
        F = M @ T((0, -0.045, 2.0)) @ R(math.pi / 2, 4, "X")
        C = F @ T((0.05, -0.1, 0)) @ R(RAD(-32), 4, "Z")
        face_to(k, [(-0.34, 0.42), (-0.22, 0.56), (0.22, 0.56), (0.34, 0.42), (0.3, 0.1), (0.1, -0.68), (0.0, -0.95), (-0.1, -0.68), (-0.3, 0.1)], C, "chalk_o")
        for x, a in ((-0.14, 0.45), (0.0, 0.0), (0.14, -0.45)):
            L = C @ T((x, 0.56, 0.01)) @ R(a, 4, "Z")
            face_to(k, [(-0.05, 0.0), (-0.14, 0.34), (0.0, 0.68), (0.14, 0.34), (0.05, 0.0)], L, "chalk_g")
        for y in (0.25, -0.1, -0.4):
            face_to(k, [(-0.16, y - 0.02), (0.1, y - 0.02), (0.1, y + 0.02), (-0.16, y + 0.02)], C @ T((0, 0, 0.015)), "chalk")
        for y, a, b in ((1.28, -0.75, 0.75), (-1.2, -0.75, 0.75)):
            n = 10                                                 # a wavy line in chalk
            pts = [(a + (b - a) * i / n, y + 0.06 * math.sin(i * 1.6)) for i in range(n + 1)]
            k.tube([F @ Vector((x, yy, 0.01)) for x, yy in pts], 0.03, "chalk", 5)
    for p in (-1, 1):
        k.tube([(p * 1.2, -0.72, 1.3), (p * 1.2, 0, 1.12), (p * 1.2, 0.72, 1.3)], 0.03, "iron", 5)
    k.box((2.7, 0.34, 0.16), (0, 0, 3.94), "crate_b", 0.04)


def FlowerArch(s, rng):
    """A timber gate with flags and climbing roses, wide enough to walk through."""
    k, g = s("Body"), s("Soft")
    X, H = 4.6, 9.0
    for q in (-1, 1):
        k.box((0.9, 0.9, 0.6), (q * X, 0, 0.3), "stone_t", 0.1)
        k.box((0.52, 0.52, H), (q * X, 0, H / 2), "cream_v", 0.06)
        k.beam((q * X, 0, H - 2.4), (q * (X - 1.7), 0, H - 0.5), 0.3, 0.3, (0, 1, 0), "cream_w", 0.05)
        k.lathe([(0.34, H + 0.5), (0.36, H + 0.62), (0.2, H + 0.72), (0.3, H + 0.95), (0.22, H + 1.16), (0.0, H + 1.24)], 12, "cl_red", at=(q * X, 0, 0), caps=False)
    k.box((X * 2 + 1.6, 0.42, 0.5), (0, 0, H - 0.25), "cream_w", 0.07)
    k.box((X * 2 + 0.9, 0.3, 0.3), (0, 0, H - 1.05), "cream_w", 0.05)
    k.box((X * 2 + 1.2, 0.7, 0.16), (0, 0, H + 0.42), "red_w", 0.04)
    k.box((X * 2 + 0.7, 0.34, 0.36), (0, 0, H + 0.18), "cream_w", 0.04)
    n = 9                                                          # a string of flags below
    line = [Vector((-X + 0.35 + (2 * X - 0.7) * i / n, -0.24, H - 1.3 - 0.95 * math.sin(math.pi * i / n))) for i in range(n + 1)]
    k.tube(line, 0.035, "twine", 5)
    for i in range(n):
        a, b = line[i].lerp(line[i + 1], 0.12), line[i].lerp(line[i + 1], 0.88)
        fin(k, [a, (a + b) / 2 - UP * 0.95, b], ("cl_red", "cl_yel", "cl_cream", "cl_blue", "cl_green")[i % 5], 0.04)
    spots = []
    for q in (-1, 1):
        for w in (-1, 1):
            pts = [(q * (X + 0.3 * w), -0.35, 0.3), (q * (X - 0.36 * w), -0.36, 2.2), (q * (X + 0.36 * w), -0.34, 4.2), (q * (X - 0.34 * w), -0.34, 6.3), (q * (X + 0.1 * w), -0.34, 8.2), (q * (X - 1.0 - 0.5 * w), -0.3, 9.0), (q * (X - 2.3 - 0.6 * w), -0.3, 9.1)]
            spots += G.climb(g, rng, pts, 0.07, 75, 0.46, 0.36)
    done = []
    for p, n_ in rng.sample(spots, len(spots)):
        if len(done) < 26 and p.z > 1 and p.y < -0.2 and all((p - q).length > 1.0 for q in done):
            done.append(p)
            D.rose(g, p + Vector((0, -0.15, 0)), (n_.x * 0.4, -1, 0.35), rng.uniform(0.34, 0.44), *rng.choice((("rose_p", "rose_p"), ("rose_w", "rose_p"))))


def Pump(s, rng):
    """An old hand pump over a wooden tub."""
    k = s("Body")
    for i in range(5):
        k.box((0.84, 3.2, 0.24), (-1.72 + i * 0.86, 0, 0.12), ("crate_y", "top_w")[i % 2], 0.04)
    k.lathe([(0.5, 0.24), (0.5, 0.36), (0.3, 0.44), (0.27, 2.4), (0.36, 2.5), (0.36, 2.62), (0.42, 2.7), (0.42, 3.55), (0.5, 3.6), (0.5, 3.72), (0.3, 3.9), (0.12, 4.0), (0.1, 4.25), (0.0, 4.25)], 18, "cl_red", at=(0.9, 0.3, 0), caps=False)
    for z in (0.3, 2.56, 3.66):
        k.lathe([(0.34, z - 0.05), (0.53, z - 0.04), (0.53, z + 0.04), (0.34, z + 0.05)], 18, "iron", at=(0.9, 0.3, 0), closed=True)
    k.tube([(0.6, 0.3, 3.0), (-0.2, 0.3, 3.05), (-0.55, 0.3, 2.9), (-0.62, 0.3, 2.5)], [0.2, 0.18, 0.17, 0.2], "cl_red", 12)
    k.tube([(0.9, 0.3, 4.1), (1.25, 0.3, 4.55), (1.7, 0.3, 4.3), (2.2, 0.3, 3.2), (2.3, 0.3, 2.3)], [0.07, 0.09, 0.09, 0.08, 0.1], "iron", 8)
    k.box((0.16, 0.2, 0.9), (1.28, 0.3, 4.08), "iron", 0.03)
    c, n = (-0.72, 0.15), 12                                       # the tub
    for i in range(n):
        a0, a1 = TAU * (i + 0.03) / n, TAU * (i + 0.97) / n
        k.loft([[(c[0] + r * f * math.cos(a), c[1] + r * f * math.sin(a), z) for a, f in ((a0, 1), (a1, 1), (a1, 0.88), (a0, 0.88))] for r, z in ((0.86, 0.24), (1.02, 1.5))], ("stave_a", "stave_b")[i % 2])
    for z, r in ((0.55, 0.91), (1.2, 0.99)):
        k.lathe([(r - 0.03, z - 0.08), (r + 0.03, z - 0.08), (r + 0.05, z + 0.08), (r - 0.03, z + 0.08)], 24, "hoop", at=(*c, 0), closed=True)
    k.lathe([(0.86, 1.28), (0.0, 1.28)], 24, "glaze_b", at=(*c, 0), caps=False)
    g = s("Soft")
    for x, y in ((-2.1, -1.6), (-0.6, -1.68), (1.5, -1.66), (2.14, 0.9), (-2.15, 0.9)):
        blades(g, rng, x, y, 0.0, rng.choice(("turf", "turf_l")), 7, 0.45, 0.55)
    for x in (-1.9, 1.85):
        G.stalk(g, rng, x, -1.68, 0.0, 0.7, "daisy", "daisy", 0.22, 0.05)


def WheelBed(s, rng):
    """An old wagon wheel leaning on a stone trough of flowers."""
    k, g = s("Body"), s("Soft")
    k.box((5.4, 1.7, 0.9), (0, -0.2, 0.45), "stone_t", 0.14, 2)
    k.box((5.6, 1.9, 0.22), (0, -0.2, 0.92), "stone_d", 0.08)
    k.box((4.9, 1.2, 0.1), (0, -0.2, 1.02), "loam", 0.0)
    wheel(k, T((0.1, 0.94, 2.3)) @ R(RAD(83), 4, "X"), 2.3, spokes=10)
    keys = ("rose_p", "daisy", "violet", "tulip_y", "daisy", "rose_p", "violet")
    for i in range(5):
        G.bush(g, rng, (-2.0 + i * 1.0, -0.25, 1.15), 0.52, squash=0.72, spacing=0.28, length=0.42)
    for i in range(12):
        x = -2.2 + i * 0.4
        G.stalk(g, rng, x, -0.5 if i % 2 else 0.05, 1.15, (0.55 if i % 2 else 0.85) + 0.1 * math.sin(i), keys[i % 7], "tulip" if keys[i % 7] == "tulip_y" else "daisy", 0.27, 0.07)
    for i in range(8):
        x = -2.2 + i * 0.63
        leaf(g, Vector((x, -1.0, 1.1)), Vector((0, -0.8, 0.6)).normalized(), Vector((rng.uniform(-0.4, 0.4), -1, -1)), 0.5, 0.32, ("lf_a", "lf_b", "lf_c")[i % 3], 0.25)


def HaySofa(s, rng):
    """Bales put together into a sofa, with a quilt and two cushions."""
    k, g = s("Body"), s("Soft")
    def bale(x, y, z, w, d, h):
        k.box((w, d, h), (x, y, z + h / 2), "hay_a", 0.12, 2)
        for q in (-1, 1):
            k.box((0.08, d + 0.03, h + 0.03), (x + q * w * 0.27, y, z + h / 2), "twine", 0.02)
    for q in (-1, 1):
        bale(q * 1.52, -0.35, 0.0, 3.0, 2.2, 1.5)
        bale(q * 1.52, 1.25, 0.0, 3.0, 1.1, 1.5)
        bale(q * 1.52, 1.2, 1.5, 3.0, 1.0, 1.55)
    keys, c = ("cl_blue", "cl_cream", "cl_red", "cl_yel", "cl_cream", "cl_green"), 0.56     # a quilt of patches over the seat
    for i in range(4):
        x = -2.55 + c * (i + 0.5)
        for j in range(4):
            k.box((c, c, 0.07), (x, -1.5 + c * (j + 0.5) + 0.0, 1.545), keys[(i * 2 + j * 5) % 6], 0.015)
        for j in range(2):
            k.box((c, 0.07, c), (x, -1.5, 1.545 - c * (j + 0.5) + 0.03), keys[(i * 2 + j * 3 + 1) % 6], 0.015)
    for x, key, a in ((-0.2, "pil_y", -8), (1.9, "pil_r", 9)):
        M = T((x, 0.42, 2.12)) @ R(RAD(-16), 4, "X") @ R(RAD(a), 4, "Y")
        n = 20
        sq = lambda f, y: [(f * 0.68 * math.copysign(abs(math.cos(TAU * i / n)) ** 0.55, math.cos(TAU * i / n)), y, f * 0.6 * math.copysign(abs(math.sin(TAU * i / n)) ** 0.55, math.sin(TAU * i / n))) for i in range(n)]
        def pillow():
            k.loft([[M @ Vector(p) for p in sq(f, y)] for f, y in ((0.3, -0.27), (0.7, -0.21), (0.95, -0.07), (1.0, 0.0), (0.95, 0.07), (0.7, 0.21), (0.3, 0.27))], key)
        P.smooth(k, M @ Vector((0, 0, 0)), pillow)
    P.straws(g, rng, (0, -0.1, 0), (2.9, 1.5), 16, 0.6)


def Lantern(s, rng):
    """A crook with a lantern on one side and a basket of flowers on the other."""
    k, g = s("Body"), s("Soft")
    k.lathe([(0.75, 0.0), (0.75, 0.3), (0.6, 0.42), (0.3, 0.5), (0.24, 0.8)], 14, "stone_t", caps=False)
    k.tube([(0, 0, 0.4), (0, 0, 8.3)], 0.15, "gr_iron", 9)
    k.lathe([(0.0, 8.3), (0.2, 8.34), (0.24, 8.5), (0.14, 8.66), (0.0, 8.84)], 12, "brass_l", caps=False)
    for q in (-1, 1):
        pts = D.curve([(0, 0, 7.2), (q * 0.5, 0, 7.9), (q * 1.2, 0, 8.1), (q * 1.75, 0, 7.75), (q * 1.8, 0, 7.3)], 12)
        k.tube(pts, 0.09, "gr_iron", 7)
        k.tube([(0, 0, 6.5), (q * 0.55, 0, 7.05), (q * 0.9, 0, 7.95)], 0.055, "gr_iron", 6)
    x = -1.8
    k.tube([(x, 0, 7.35), (x, 0, 7.0)], 0.035, "iron", 6)
    k.lathe([(0.0, 7.06), (0.14, 7.0), (0.62, 6.66), (0.62, 6.58), (0.0, 6.58)], 6, "gr_iron", at=(x, 0, 0), rot=0.52, caps=False)
    k.lathe([(0.0, 5.36), (0.5, 5.36), (0.54, 5.42), (0.5, 5.54), (0.0, 5.54)], 6, "gr_iron", at=(x, 0, 0), rot=0.52, caps=False)
    for i in range(6):
        a = TAU * i / 6 + 0.52
        k.tube([(x + 0.46 * math.cos(a), 0.46 * math.sin(a), 5.5), (x + 0.5 * math.cos(a), 0.5 * math.sin(a), 6.6)], 0.035, "gr_iron", 5)
    s("Glow").lathe([(0.0, 5.55), (0.38, 5.55), (0.42, 6.57), (0.0, 6.57)], 6, "Glow", at=(x, 0, 0), rot=0.52, caps=False)
    x = 1.8
    for i in range(3):
        a = TAU * i / 3 + 0.5
        k.tube([(x, 0, 7.35), (x + 0.68 * math.cos(a), 0.68 * math.sin(a), 6.05)], 0.025, "iron", 5)
    k.lathe([(0.0, 5.35), (0.34, 5.4), (0.62, 5.72), (0.74, 6.05), (0.68, 6.08), (0.0, 6.0)], 18, "rope", at=(x, 0, 0), caps=False)
    G.bush(g, rng, (x, 0, 6.15), 0.66, squash=0.62, spacing=0.26, length=0.4)
    for i in range(7):
        a = TAU * i / 6
        r = 0.5 if i < 6 else 0.0
        n = Vector((math.cos(a) * r * 1.6, math.sin(a) * r * 1.6, 0.8)).normalized()
        bloom(g, Vector((x + r * 1.15 * math.cos(a), r * 1.15 * math.sin(a), 6.52 + (0.18 if r == 0 else 0))), n, 0.3, ("rose_p", "violet", "daisy")[i % 3], "lily_heart", 6)
    for i in range(7):
        a = TAU * i / 7 + 0.2
        o = Vector((math.cos(a), math.sin(a), 0))
        for j in range(3):
            leaf(g, Vector((x, 0, 6.05 - j * 0.24)) + o * (0.72 + 0.03 * j), (o + UP * 0.3).normalized(), o * 0.3 - UP, 0.36, 0.25, ("lf_a", "lf_b", "lf_c")[j], 0.2)


def PrizePumpkin(s, rng):
    """The winner of the market's contest on a low stand."""
    k, g = s("Body"), s("Soft")
    k.lathe([(0.0, 0.0), (2.3, 0.0), (2.3, 0.5), (2.2, 0.56), (0.0, 0.56)], 26, "cream_w", caps=False)
    k.lathe([(2.28, 0.14), (2.34, 0.16), (2.34, 0.38), (2.28, 0.4)], 26, "cl_red", closed=True)
    P.straws(g, rng, (0, 0, 0.56), (1.9, 1.9), 22, 0.7, 0.4)
    c, n, rings, r, sq = Vector((0, 0, 2.1)), 60, 14, 2.0, 0.8
    rows = []
    for i in range(1, rings):
        t = math.pi * i / rings
        rr, z = math.sin(t) ** 0.75 * r, -math.cos(t) * r * sq
        rows.append([c + Vector((rr * f * math.cos(a), rr * f * math.sin(a), z - 0.16 * max(0, math.cos(t - math.pi)) ** 6)) for a in [TAU * j / n for j in range(n)] for f in [0.9 + 0.1 * abs(math.sin(a * 5)) ** 0.6]])
    P.smooth(k, c, lambda: k.loft(rows, "pump_g"), 0.85)
    k.tube([(0, 0, 3.45), (0.06, 0, 3.85), (0.3, 0.05, 4.2), (0.62, 0.05, 4.3)], [0.36, 0.22, 0.17, 0.21], "vine", 8)
    for a, L in ((0.6, 1.3), (2.7, 1.1)):
        d = Vector((math.cos(a), math.sin(a), 0))
        leaf(g, Vector((0, 0, 3.75)) + d * 0.25, (UP + d * 0.25).normalized(), d - UP * 0.1, L, L * 0.85, "lf_b", 0.3)
    p = Vector((0.0, -1.98, 2.35))                                 # the rosette
    M = T(p) @ R(RAD(80), 4, "X")
    for x, a in ((-0.2, -0.16), (0.2, 0.16)):
        face_to(k, [(x - 0.17, 0.0), (x + 0.17, 0.0), (x + 0.17 + a, -1.25), (x + a, -1.08), (x - 0.17 + a, -1.25)], M @ T((0, 0, 0.02)), "cl_blue")
    nn = 32
    star = [(0.56 + 0.06 * (i % 2)) for i in range(nn)]
    k.loft([[M @ Vector((star[i] * f * math.cos(TAU * i / nn), star[i] * f * math.sin(TAU * i / nn), z)) for i in range(nn)] for f, z in ((1.0, 0.03), (1.0, 0.1), (0.6, 0.16))], "cl_blue")
    k.lathe([(0.0, 0.22), (0.3, 0.21), (0.36, 0.14)], 20, "gold_r", M=M, caps=False)
    five = [((0.2 if i % 2 == 0 else 0.085) * math.sin(TAU * i / 10), (0.2 if i % 2 == 0 else 0.085) * math.cos(TAU * i / 10)) for i in range(10)]
    V = [M @ Vector((x, y, 0.235)) for x, y in five]
    mid = M @ Vector((0, 0, 0.25))
    for i in range(10):
        fin(k, [mid, V[(i + 1) % 10], V[i]], "cl_cream", 0.01)


# ---------------------------------------------------------------------------
# Small, for on a table
# ---------------------------------------------------------------------------

def Scale(s, rng):
    """A shopkeeper's scale with a dial and a pan."""
    k = s("Body")
    k.box((1.3, 1.0, 0.16), (0, 0, 0.08), "gr_iron", 0.05)
    k.loft([[(-0.48, -0.34, 0.14), (0.48, -0.34, 0.14), (0.48, 0.34, 0.14), (-0.48, 0.34, 0.14)], [(-0.36, -0.26, 1.0), (0.36, -0.26, 1.0), (0.36, 0.26, 1.0), (-0.36, 0.26, 1.0)]], "cl_red", bevel=0.05)
    M = T((0, -0.28, 0.66)) @ R(math.pi / 2 - 0.1, 4, "X")
    k.lathe([(0.36, -0.1), (0.46, -0.06), (0.46, 0.08), (0.38, 0.1)], 24, "brass_l", M=M, closed=True)
    k.lathe([(0.0, 0.06), (0.38, 0.06)], 24, "face", M=M, caps=False)
    for i in range(8):
        H = M @ T((0, 0, 0.075)) @ R(TAU * i / 8, 4, "Z")
        face_to(k, [(-0.02, 0.24), (0.02, 0.24), (0.02, 0.33), (-0.02, 0.33)], H, "ink")
    face_to(k, [(-0.035, -0.05), (0.035, -0.05), (0.0, 0.28)], M @ T((0, 0, 0.09)) @ R(-0.7, 4, "Z"), "cl_red")
    k.tube([(0, 0, 0.98), (0, 0, 1.2)], 0.1, "iron", 10)
    k.lathe([(0.0, 1.18), (0.5, 1.2), (0.82, 1.42), (0.86, 1.42), (0.82, 1.36), (0.5, 1.14), (0.0, 1.12)], 26, "brass_l", caps=False)


def Pie(s, rng):
    """A cherry pie with a heart in its lid, on a cake stand."""
    k = s("Body")
    k.lathe([(0.0, 0.0), (0.5, 0.0), (0.46, 0.08), (0.14, 0.18), (0.12, 0.5), (0.3, 0.6), (0.98, 0.64), (1.02, 0.7), (0.98, 0.72), (0.0, 0.7)], 26, "glaze_c", caps=False)
    k.lathe([(0.0, 0.71), (0.62, 0.71), (0.8, 1.02), (0.74, 1.04), (0.0, 1.04)], 26, "crust", caps=False)
    k.lathe([(0.7, 1.045), (0.0, 1.06)], 26, "cherry", caps=False)
    k.lathe([(0.74, 1.06), (0.5, 1.15), (0.0, 1.2)], 26, "crust_l", caps=False)
    heart = []                                                     # one heart of cherries in the lid
    for i in range(24):
        a = TAU * i / 24
        heart.append((0.021 * 16 * math.sin(a) ** 3, 0.021 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) + 0.04))
    k.loft([[(x * f, y * f, z) for x, y in heart] for f, z in ((1.12, 1.1), (1.12, 1.19), (1.0, 1.215))], "crust")
    k.loft([[(x * f, y * f, z) for x, y in heart] for f, z in ((0.9, 1.15), (0.88, 1.225), (0.7, 1.24))], "cherry")
    n = 48
    k.loft([[((r + 0.035 * math.sin(TAU * i * 12 / n)) * math.cos(TAU * i / n), (r + 0.035 * math.sin(TAU * i * 12 / n)) * math.sin(TAU * i / n), z) for i in range(n)] for r, z in ((0.7, 1.06), (0.74, 1.16), (0.84, 1.15), (0.87, 1.05), (0.8, 1.0))], "crust_l", caps=False)


def Flowers(s, rng):
    """A blue jug with tulips and daisies."""
    k, g = s("Body"), s("Soft")
    k.lathe([(0.0, 0.0), (0.34, 0.0), (0.38, 0.05), (0.5, 0.42), (0.44, 0.78), (0.3, 1.0), (0.32, 1.16), (0.38, 1.26), (0.32, 1.26), (0.26, 1.1), (0.0, 1.08)], 20, "glaze_b", caps=False)
    k.lathe([(0.492, 0.36), (0.512, 0.4), (0.51, 0.5), (0.486, 0.54)], 20, "glaze_c", caps=False)
    k.tube([(0.3, 0, 1.12), (0.68, 0, 1.04), (0.72, 0, 0.66), (0.46, 0, 0.46)], 0.055, "glaze_b", 8)
    for i in range(9):
        a = TAU * i / 6 + 0.3
        r = 0.46 if i < 6 else 0.16
        h = 0.78 if i < 6 else 1.12
        p = Vector((r * math.cos(a), r * math.sin(a), 1.2 + h))
        g.tube([(p.x * 0.25, p.y * 0.25, 1.1), (p.x * 0.6, p.y * 0.6, 1.2 + h * 0.5), p], 0.025, "stem", 5, caps=False)
        if i % 2:
            bloom(g, p, (p.x * 1.4, p.y * 1.4 - 0.2, 0.8), 0.27, "daisy", "lily_heart", 8)
        else:
            q = 0.26
            g.lathe([(0.0, -0.04), (q * 0.62, q * 0.35), (q * 0.72, q * 0.95), (q * 0.5, q * 1.55), (q * 0.3, q * 1.25), (0.0, q * 0.9)], 8, ("rose_r", "tulip_y", "rose_p")[i // 2 % 3], M=T(p), caps=False)
    for i in range(7):
        a = TAU * i / 7
        o = Vector((math.cos(a), math.sin(a), 0))
        leaf(g, UP * 1.22 + o * 0.2, (UP - o * 0.3).normalized(), o * 0.8 + UP * 0.5, 0.6, 0.2, ("lf_b", "lf_c")[i % 2], 0.25)


def Cheese(s, rng):
    """A wheel of cheese with a wedge cut out, on a board."""
    k = s("Body")
    k.box((2.3, 1.7, 0.13), (0, 0, 0.065), "top_x", 0.05)
    a0, a1, n = RAD(-62), RAD(238), 26
    c = Vector((0.18, 0.1, 0.13))
    arc = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    ring = lambda r, z: [c + UP * z] + [c + Vector((r * math.cos(a), r * math.sin(a), z)) for a in arc]
    k.loft([ring(0.7, 0.0), ring(0.7, 0.56)], "cheese")
    k.loft([[c + Vector((r * math.cos(a), r * math.sin(a), z)) for r, z in ((0.69, 0.0), (0.75, 0.04), (0.75, 0.52), (0.69, 0.57), (0.6, 0.575), (0.6, 0.55), (0.68, 0.5), (0.68, 0.06))] for a in arc], "rind")
    w = [(0.0, 0.0), (0.66, -0.19), (0.7, 0.0), (0.66, 0.19)]
    M = T((-0.85, -0.5, 0.13)) @ R(RAD(28), 4, "Z")
    k.loft([[M @ Vector((x, y, z)) for x, y in w] for z in (0.0, 0.5)], "cheese", bevel=0.02)
    k.tube([(0.5, -0.66, 0.17), (0.95, -0.56, 0.17)], 0.055, "red_w", 7)
    k.loft([[(0.5, -0.69, 0.14), (0.5, -0.69, 0.17), (0.48, -0.6, 0.17), (0.48, -0.6, 0.14)], [(-0.05, -0.8, 0.14), (-0.05, -0.8, 0.16), (-0.1, -0.74, 0.16), (-0.1, -0.74, 0.14)]], "tin")


def Honey(s, rng):
    """Two jars of honey with cloth lids."""
    k = s("Body")
    for x, y, f, lid in ((-0.42, 0.1, 1.0, "cl_red"), (0.46, -0.12, 0.8, "cl_blue")):
        q = lambda prof: [(r * f, z * f) for r, z in prof]
        k.lathe(q([(0.0, 0.0), (0.4, 0.0), (0.46, 0.06), (0.46, 0.72), (0.36, 0.86), (0.0, 0.86)]), 20, "honey", at=(x, y, 0), caps=False)
        k.lathe(q([(0.465, 0.24), (0.475, 0.25), (0.475, 0.58), (0.465, 0.59)]), 20, "cl_cream", at=(x, y, 0), caps=False)
        n = 32
        k.loft([[(x + (r + w * math.sin(TAU * i * 8 / n)) * f * math.cos(TAU * i / n), y + (r + w * math.sin(TAU * i * 8 / n)) * f * math.sin(TAU * i / n), z * f) for i in range(n)] for r, w, z in ((0.52, 0.04, 0.74), (0.4, 0.01, 0.9), (0.38, 0.0, 1.04), (0.28, 0.0, 1.08))], lid)
        k.lathe(q([(0.38, 0.88), (0.43, 0.9), (0.43, 0.95), (0.38, 0.97)]), 16, "twine", at=(x, y, 0), closed=True)
        F = T((x, y - 0.478 * f, 0.415 * f)) @ R(math.pi / 2, 4, "X")
        face_to(k, [(0.0, -0.1 * f), (0.13 * f, 0.03 * f), (0.09 * f, 0.12 * f), (0.0, 0.07 * f), (-0.09 * f, 0.12 * f), (-0.13 * f, 0.03 * f)], F, "honey")


WOOD = {f.__name__: f for f in (Table, Counter, Steps, Shelf, BarrelTable, Pallets, Picnic, ChalkSign, HaySofa, Scale, Pie, Cheese, Honey)}
GREEN = {f.__name__: f for f in (FlowerCart, Clock, Scarecrow, Lemonade, FlowerArch, Pump, WheelBed, Lantern, PrizePumpkin, Flowers)}
SIZES = dict(Table=(6.2, 3.2, 3.1), Counter=(7.2, 2.5, 3.5), Steps=(6.2, 4.4, 3.5), Shelf=(5.4, 2.3, 6.4), BarrelTable=(3.9, 3.9, 3.3), Pallets=(4.8, 4.8, 1.7), Picnic=(7.2, 6.2, 3.3),
             ChalkSign=(3.0, 2.8, 4.3), HaySofa=(6.3, 3.9, 3.3), Scale=(1.9, 1.9, 1.6), Pie=(2.2, 2.2, 1.3), Cheese=(2.5, 2, 1), Honey=(2.0, 1.5, 1.3),
             FlowerCart=(9.4, 4.6, 7), Clock=(3.6, 2.3, 12.4), Scarecrow=(6, 3, 6.9), Lemonade=(6.0, 3.9, 7.5), FlowerArch=(12.2, 2.2, 10.5), Pump=(5, 3.8, 4.8), WheelBed=(6, 3, 4.9),
             Lantern=(5.6, 2.4, 9), PrizePumpkin=(5, 5, 4.7), Flowers=(1.9, 1.9, 2.9))
SINK = {}
WEIGHT = dict(Scale=1.8, Pie=1.8, Cheese=1.8, Honey=1.8, Flowers=1.7, Clock=1.0, ChalkSign=1.1, FlowerArch=0.75, Shelf=0.8, Pallets=0.75, Soft=0.8, Scarecrow=1.2, Counter=0.9, Picnic=0.85)
PACK = D.Pack("MarketDecor", {"market_decor_wood": WOOD, "market_decor_green": GREEN}, SIZES, {}, {"Glow": (255, 214, 140)}, WEIGHT, prefix="Prop_Mkt_", folder="Props", gap=5.0)


def previews(pack):
    r = RAD
    D.scene((1800, 1000))
    pack.load({"FlowerCart": (-13, 3.5, r(-14)), "Clock": (-5.2, 4.5, r(-5)), "FlowerArch": (4.5, 7.5, 0), "Lemonade": (14.5, 3.4, r(12)), "Scarecrow": (-7.8, -3.5, r(-8)), "ChalkSign": (-13.2, -4.2, r(-18)),
               "WheelBed": (-1.4, -3.4, r(-6)), "PrizePumpkin": (4.9, -3.2, 0), "Pump": (10.3, -3.6, r(8)), "Lantern": (1.0, 1.6, r(-6)), "HaySofa": (16.0, -3.6, r(10))})
    D.shot("market_decor", (0.8, -41, 16), (0.8, 0.2, 3.7), 38)
    D.scene((1800, 1000))
    top = {"Table": (-9.6, -2.4, r(-8), 2.95), "Counter": (-1.4, -2.8, 0, 3.3)}
    pack.load({"Table": (-9.6, -2.4, r(-8)), "Counter": (-1.4, -2.8, 0), "Steps": (7.2, -2.6, r(8)), "Shelf": (-7.0, 3.6, r(-5)), "BarrelTable": (-0.6, 2.9, 0), "Pallets": (13.6, -2.4, r(12)), "Picnic": (7.4, 4.0, r(6)),
               "Pie": [(-10.9, -2.3, 0, top["Table"][3]), (6.6, 4.1, 0, 3.06), (7.0, -1.25, r(8), 3.3)], "Flowers": [(-8.5, -2.5, 0.4, top["Table"][3]), (-0.9, 3.0, 0, 3.14), (-7.9, 3.5, 0, 6.16)], "Scale": [(-3.3, -2.8, 0, 3.3)],
               "Cheese": [(-1.1, -2.9, r(8), 3.3), (-6.5, 3.5, r(-5), 4.28)], "Honey": [(1.1, -2.8, r(-5), 3.3), (-8.0, 3.5, 0, 2.53), (5.8, -4.0, r(8), 1.1), (8.9, -2.2, r(8), 2.2)]})
    D.shot("market_tables", (1.8, -34, 15), (1.8, -0.2, 2.4), 38)


if __name__ == "__main__":
    PACK.main(previews)
