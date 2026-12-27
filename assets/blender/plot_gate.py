"""The gate at the front of every farm, its sign, and the carved letters the game writes names with.

    python assets/blender/plot_gate.py                         # bake, export, check, letter sizes for the game, previews
    python assets/blender/plot_gate.py --draft                 # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_PlotGate.glb, assets/textures/plot_gate.png and src/shared/Config/SignLetters.luau. How packs work is in
decor_pack.py. Two models:
  Prop_PlotGate      35 wide and 15 tall, 20 studs between the posts. "Sign" is only the cream board, which the letters stand on.
  Prop_SignLetters   one mesh per letter, a stud tall, without a texture. src/server/World/PlotSign.luau sets them on the board.
It looks the same from both sides. Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import json
import math
import os
import sys

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt, intersect_line_line_2d

import decor_pack as D
import garden as G
from decor_pack import TAU, blades, leaf, pebble, rounded, slab
from village_props import wood

T, R, sol = Matrix.Translation, Matrix.Rotation, D.sol
UP = Vector((0, 0, 1))
FRONT = R(math.pi / 2, 4, "X")                                     # a shape drawn in x and y, stood up to face -Y

PX = 11.35                                                         # middle of a post
BOARD = (13.0, 0.36, 3.7)                                          # the cream board
BOARD_Z = 9.55                                                     # its middle
BEAM_Z = 13.0

D.B.PAINTS.update({
    "gate_v": wood((146, 92, 54), (188, 130, 80), "v", 0.62, (104, 68, 44), 1.2), "gate_h": wood((158, 102, 60), (202, 144, 92), "h", 0.62, (112, 74, 48), 1.2),
    "gate_d": wood((112, 70, 44), (148, 98, 62), "h", 9.0, grain=1.0), "gate_dv": wood((112, 70, 44), (148, 98, 62), "v", 9.0, grain=1.0),
    "gate_cut": sol((216, 170, 112), (240, 202, 146), 1.4), "gate_rail": wood((158, 108, 68), (200, 148, 98), "h", 9.0, grain=1.1),
    "sign_rim": wood((188, 122, 62), (224, 160, 92), "h", 9.0, grain=0.9), "sign_rimv": wood((188, 122, 62), (224, 160, 92), "v", 9.0, grain=0.9),
    "sign_face": wood((246, 208, 158), (255, 228, 186), "h", 1.235, (204, 180, 140), 0.55),
    "gate_iron": sol((58, 60, 74), (98, 102, 120), 0.8), "gate_shoe": sol((196, 146, 66), (246, 206, 118), 0.8),
    "lamp_glow": sol((255, 206, 104), (255, 240, 176), 1.2),
    "foot_a": sol((158, 152, 168), (200, 194, 202), 0.7), "foot_b": sol((142, 138, 158), (182, 178, 192), 0.7), "foot_c": sol((178, 166, 160), (214, 204, 194), 0.7),
    "foot_cap": sol((182, 176, 184), (222, 216, 218), 0.7), "gate_mortar": sol((120, 112, 120), (148, 140, 144), 1.0),
})
IVY = ("lf_a", "lf_b", "lf_b", "lf_c")


def face(k, poly, y0, y1, key, bevel=0.05):
    """A flat shape in x and z, from y0 to y1."""
    k.prism(poly, y0, y1, key, "Y", bevel)


def both(build):
    """The same on the front and on the back."""
    for turn in (Matrix.Identity(4), R(math.pi, 4, "Z")):
        build(turn)


def band(k, x, y, z, half, h, key="gate_iron"):
    """An iron band round a square post."""
    for i in range(4):
        k.box((2 * half + 0.12, 0.09, h), (0, -half - 0.02, 0), key, 0.025, M=T((x, y, z)) @ R(i * math.pi / 2, 4, "Z"))


def bolt(k, M, r=0.13, key="gate_iron"):
    k.lathe([(r, 0.0), (r * 0.92, 0.05), (r * 0.5, 0.1), (0.0, 0.115)], 8, key, M=M, caps=False)


def footing(k, rng, x):
    """Laid field stones under a capstone."""
    k.box((2.3, 2.3, 1.3), (x, 0, 0.65), "gate_mortar", 0.05)
    for row, (z0, z1, half) in enumerate(((0.0, 0.66, 1.36), (0.68, 1.3, 1.26))):
        for side in range(4):
            M = T((x, 0, 0)) @ R(side * math.pi / 2, 4, "Z")
            cut = rng.uniform(-0.25, 0.25) + (0.35 if (row + side) % 2 else -0.35)
            for a, b in ((-half, cut), (cut + 0.05, half - 0.52)):
                k.box((b - a - 0.03, 0.5, z1 - z0 - 0.04), ((a + b) / 2, -half + 0.25 + rng.uniform(0, 0.05), (z0 + z1) / 2), rng.choice(("foot_a", "foot_b", "foot_c")), 0.1, 2, M=M)
    slab(k, rounded(D.rect(x - 1.43, -1.43, x + 1.43, 1.43), 0.08), 1.3, 1.62, "foot_cap", 0.09)
    for i in range(6):
        a = TAU * i / 6 + rng.uniform(-0.2, 0.2)
        c = max(abs(math.cos(a)), abs(math.sin(a)))
        blades(k, rng, x + 1.3 / c * math.cos(a), 1.33 / c * math.sin(a), 0.0, rng.choice(("turf", "turf_l")), 5, 0.5, 0.8)


def horseshoe(k, M, r=0.52):
    """Open side up, so the luck stays in."""
    pts = [(math.cos(t) * r * (1.0 if abs(t + math.pi / 2) < 1.6 else 0.94), math.sin(t) * r * 1.12) for t in (math.radians(-90 + 146 * i / 9) for i in range(-9, 10))]
    out, inn = [], []
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        L = math.dist(a, b)
        n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
        w = 0.15 if 0 < i < len(pts) - 1 else 0.17
        out.append((p[0] + n[0] * w, p[1] + n[1] * w))
        inn.append((p[0] - n[0] * w, p[1] - n[1] * w))
    rows = []
    for o, i in zip(out, inn):
        q = lambda f, z: (o[0] + (i[0] - o[0]) * f, o[1] + (i[1] - o[1]) * f, z)
        rows.append([q(0, 0), q(0, 0.09), q(0.18, 0.14), q(0.82, 0.14), q(1, 0.09), q(1, 0)])
    vs = k.loft(rows, "gate_shoe")
    for v in vs:
        v.co = M @ v.co


def lantern(k, x, z):
    """Hangs from (x, 0, z), 1.75 tall."""
    k.tube([(x, 0, z + 0.05), (x, 0, z - 0.22)], 0.05, "gate_iron", 6)
    k.lathe([(0.0, -0.2), (0.1, -0.24), (0.16, -0.36), (0.5, -0.56), (0.5, -0.64), (0.0, -0.64)], 6, "gate_iron", at=(x, 0, z), rot=math.pi / 6, caps=False)
    k.lathe([(0.3, -0.64), (0.33, -1.0), (0.28, -1.44)], 6, "lamp_glow", at=(x, 0, z), rot=math.pi / 6, caps=False)
    for i in range(6):
        a = TAU * i / 6 + math.pi / 6
        k.tube([(x + 0.37 * math.cos(a), 0.37 * math.sin(a), z - 0.62), (x + 0.33 * math.cos(a), 0.33 * math.sin(a), z - 1.46)], 0.035, "gate_iron", 4)
    k.lathe([(0.0, -1.42), (0.42, -1.42), (0.44, -1.52), (0.3, -1.62), (0.1, -1.68), (0.0, -1.76)], 6, "gate_iron", at=(x, 0, z), rot=math.pi / 6, caps=False)


def climb(k, rng, x, turns, z0, z1, half, start, n, roses):
    """Climbing roses round a square post."""
    def at(t):
        a = start + turns * TAU * t
        c = max(abs(math.cos(a)), abs(math.sin(a)))
        c = 1 / (1 / c * 0.55 + 0.45 * 1.12)                       # rounder than the post, but never in it
        h = half + 0.05
        reach = max(h / max(abs(math.cos(a)), abs(math.sin(a))), 0)
        out = Vector((math.cos(a), math.sin(a), 0))
        return Vector((x, 0, z0 + (z1 - z0) * t)) + out * min(reach, h * 1.28), out
    k.tube([at(i / 34)[0] for i in range(35)], [0.085 - 0.045 * i / 34 for i in range(35)], "trunk_d", 5)
    for i in range(n):
        t = (i + 0.5) / n
        p, out = at(t)
        side = Vector((-out.y, out.x, 0))
        for q in (-1, 1):
            s = rng.uniform(0.85, 1.2) * (1.1 - 0.35 * t)
            w = (side * q * rng.uniform(0.4, 1.0) + UP * rng.uniform(-0.8, 0.3)).normalized()
            leaf(k, p + out * 0.05 + side * q * 0.05, (out + UP * 0.25).normalized(), w, 0.66 * s, 0.46 * s, rng.choice(IVY), 0.3)
    for t, key, inner, r in roses:
        p, out = at(t)
        D.rose(k, p + out * 0.2, (out + UP * 0.35).normalized(), r, key, inner)


def post(s, rng, part, sx):
    k = s(part)
    x = sx * PX
    footing(k, rng, x)
    # a squared trunk with its corners taken off, a little slimmer at the top
    rings = []
    for z, h in ((1.55, 0.86), (2.2, 0.82), (6.0, 0.78), (10.5, 0.75), (13.9, 0.74)):
        c = h * 0.72
        wob = lambda: rng.uniform(-0.012, 0.012)
        rings.append([(x + a + wob(), b + wob(), z) for a, b in ((-c, -h), (c, -h), (h, -c), (h, c), (c, h), (-c, h), (-h, c), (-h, -c))])
    k.loft(rings, "gate_v")
    band(k, x, 0, 2.15, 0.83, 0.34)
    band(k, x, 0, 11.55, 0.76, 0.3)
    both(lambda M: bolt(k, M @ T((sx * PX if M[0][0] > 0 else -sx * PX, -0.93, 2.15)) @ FRONT))
    # cap
    k.box((1.95, 1.95, 0.24), (x, 0, 13.98), "gate_d", 0.06)
    k.loft([[(x + a * h, b * h, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for h, z in ((0.86, 14.1), (0.82, 14.28), (0.12, 14.72))], "gate_h", bevel=0.03)
    both(lambda M: horseshoe(k, M @ T((x if M[0][0] > 0 else -x, -0.79, 9.6)) @ FRONT, 0.46))
    if sx > 0:
        climb(k, rng, x, 1.35, 1.6, 8.3, 0.82, -2.5, 44, ((0.08, "rose_r", "gera", 0.46), (0.27, "rose_p", "rose_w", 0.42), (0.47, "rose_r", "gera", 0.42), (0.68, "rose_p", "rose_w", 0.38), (0.9, "rose_r", "gera", 0.34)))
    else:
        climb(k, rng, x, -1.05, 1.6, 6.0, 0.82, 4.9, 32, ((0.12, "rose_p", "rose_w", 0.44), (0.4, "rose_r", "gera", 0.42), (0.68, "rose_p", "rose_w", 0.38), (0.92, "rose_r", "gera", 0.33)))


def wing(s, rng, part, sx):
    """A short split-rail fence beside the post."""
    k = s(part)
    x1 = sx * 16.95
    k.lathe([(0.42, 0.0), (0.38, 0.4), (0.35, 4.3), (0.3, 4.46), (0.0, 4.52)], 8, "gate_v", at=(x1, 0, 0), rot=0.3, caps=False)
    k.lathe([(0.3, 4.462), (0.0, 4.53)], 8, "gate_cut", at=(x1, 0, 0), rot=0.3, caps=False)
    for z, lean in ((1.85, 0.12), (3.45, -0.1)):
        a, b = sx * (PX + 0.7), sx * 17.35
        pts = [(a + (b - a) * t, 0.05 * math.sin(t * 5 + z), z + lean * (1 - 2 * t) + 0.05 * math.sin(t * 7)) for t in (0, 0.25, 0.5, 0.75, 1)]
        k.tube(pts, [0.2, 0.23, 0.21, 0.23, 0.19], "gate_rail", 7)
        k.lathe([(0.36, z - 0.13 - lean), (0.44, z - 0.1 - lean), (0.44, z + 0.1 - lean), (0.36, z + 0.13 - lean)], 8, "rope", at=(x1, 0, 0), rot=0.3, closed=True)
    # what grows at its foot
    for i in range(5):
        x = sx * (13.3 + 0.85 * i)
        y = 0.32 * (1 if i % 2 else -1) + rng.uniform(-0.1, 0.1)
        blades(k, rng, x, y, 0.0, rng.choice(("turf", "turf_l")), 7, 0.75, 1.0)
        key = ("daisy", "tulip_y", "sky_f", "daisy", "rose_p")[i]
        G.stalk(k, rng, x + 0.12, y, 0.0, rng.uniform(0.9, 1.35), key, "daisy", 0.27, 0.08)
    for x, r in ((x1 - 0.5, 0.34), (x1 + 0.42, 0.28), (x1 + 0.1 * sx, 0.3)):
        pebble(k, rng, x if abs(x) < 17.3 else sx * 17.25, -0.55 if r > 0.29 else 0.5, 0.0, r, rng.choice(("foot_a", "foot_c")))


def plaque(w, h, cut):
    """A board with a scoop out of every corner."""
    out = []
    for cx, cy, a0 in ((w, h, 270), (-w, h, 0), (-w, -h, 90), (w, -h, 180)):
        arc = [(cx + cut * math.cos(math.radians(a0 - 90 * i / 5)), cy + cut * math.sin(math.radians(a0 - 90 * i / 5))) for i in range(6)]
        out += arc
    return out


def beam(s, rng):
    k = s("Beam")
    # the tie beam, a shade higher in the middle, with carved ends
    n = 12
    L = 14.3
    rings = []
    for i in range(n + 1):
        x = -L + 2 * L * i / n
        up = 0.5 * (1 - (x / L) ** 2)
        c = 0.42
        rings.append([(x, a, BEAM_Z + up + b) for a, b in ((-0.6, -c), (-c, -0.58), (c, -0.58), (0.6, -c), (0.6, c), (c, 0.58), (-c, 0.58), (-0.6, c))])
    for end, ref in ((0, rings[0]), (-1, rings[-1])):              # cut back underneath
        for j in (0, 1, 2, 3):
            x, y, z = ref[j]
            ref[j] = (x * 0.955, y, z)
    k.loft(rings, "gate_h")
    for q in (-1, 1):
        k.loft([[(q * (L * (0.957 if b < 0 else 1.0) + d), a * 0.86, BEAM_Z + b * 0.86) for a, b in ((-0.6, -0.42), (-0.42, -0.58), (0.42, -0.58), (0.6, -0.42), (0.6, 0.42), (0.42, 0.58), (-0.42, 0.58), (-0.6, 0.42))] for d in (-0.05, 0.03)], "gate_cut")
    # curved braces up to the beam
    for q in (-1, 1):
        lower = [(q * (PX - 0.6 - 3.0 * (1 - math.cos(math.pi * i / 16))), 9.15 + 3.55 * math.sin(math.pi * i / 16)) for i in range(9)]
        rows = []
        for i in range(9):
            a, b = lower[max(i - 1, 0)], lower[min(i + 1, 8)]
            d = math.dist(a, b)
            nx, nz = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
            x, z = lower[i]
            rows.append([(x - nx * 0.26, y, z - nz * 0.26) for y in (-0.3, 0.3)] + [(x + nx * 0.26, y, z + nz * 0.26) for y in (0.3, -0.3)])
        k.loft(rows, "gate_dv", bevel=0.05)
    for q in (-1, 1):
        lantern(k, q * 13.35, BEAM_Z - 0.5)
        for M in (Matrix.Identity(4), R(math.pi, 4, "Z")):         # a peg where the beam sits on the post
            bolt(k, M @ T((q * PX, -0.6 - 0.18, BEAM_Z + 0.05)) @ FRONT, 0.2, "gate_iron")
    # iron straps down to the sign
    top = BOARD_Z + BOARD[2] / 2 + 0.42
    for x in (-4.6, 4.6):
        up = BEAM_Z + 0.5 * (1 - (x / L) ** 2)
        for y in (-0.63, 0.63):
            k.box((0.4, 0.07, 1.24), (x, y, up), "gate_iron", 0.02)
        k.box((0.4, 1.33, 0.07), (x, 0, up + 0.61), "gate_iron", 0.02)
        k.box((0.4, 1.33, 0.07), (x, 0, up - 0.61), "gate_iron", 0.02)
        k.tube([(x, 0, up - 0.6), (x, 0, top - 0.1)], 0.085, "gate_iron", 6)
        k.box((0.5, 0.86, 0.09), (x, 0, top + 0.01), "gate_iron", 0.02)
        for y in (-0.4, 0.4):
            k.box((0.5, 0.07, 0.42), (x, y, top - 0.17), "gate_iron", 0.02)


def sign(s, rng):
    w, d, h = BOARD
    k = s("Frame")
    move = lambda pts: [(x, z + BOARD_Z) for x, z in pts]
    face(k, move(plaque(w / 2 + 0.72, h / 2 + 0.42, 0.62)), -0.13, 0.13, "gate_d", 0.04)       # the dark back board
    # a raised rim round the cream
    for z in (-1, 1):
        k.box((w + 0.12, 0.62, 0.3), (0, 0, BOARD_Z + z * (h / 2 + 0.06)), "sign_rim", 0.08, 2)
    for x in (-1, 1):
        k.box((0.3, 0.62, h + 0.12), (x * (w / 2 + 0.06), 0, BOARD_Z), "sign_rimv", 0.08, 2)
        for z in (-1, 1):
            k.box((0.52, 0.7, 0.52), (x * (w / 2 + 0.06), 0, BOARD_Z + z * (h / 2 + 0.06)), "gate_d", 0.07, 2)
            both(lambda M: bolt(k, M @ T((x * (w / 2 + 0.06), -0.35, BOARD_Z + z * (h / 2 + 0.06))) @ FRONT, 0.13, "gate_shoe"))
    k = s("Sign")
    k.box((w, d, h), (0, 0, BOARD_Z), "sign_face", 0.0)


def PlotGate(s, rng):
    for part, sx in (("PostL", -1), ("PostR", 1)):
        post(s, rng, part, sx)
    for part, sx in (("WingL", -1), ("WingR", 1)):
        wing(s, rng, part, sx)
    beam(s, rng)
    sign(s, rng)


# ---------------------------------------------------------------------------
# Letters
# ---------------------------------------------------------------------------
SHAPES = json.load(open(os.path.join(D.HERE, "plot_gate_letters.json")))
WORDS = {"'": "Apostrophe", "_": "Underscore", "~": "Flourish"}
PART = {ch: WORDS.get(ch, "Letter" + ch) for ch in SHAPES}
INK = (112, 44, 26)
DEEP = 0.12                                                        # how far a letter a stud tall stands off the board, and its worn edge
EDGE = 0.032


def inside(p, ring):
    """Even and odd crossings to the right of p."""
    odd = False
    for a, b in zip(ring, ring[1:] + ring[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
            odd = not odd
    return odd


def drawn_in(ring, d):
    """Every corner moved d to the left of the way the ring runs, which is into the letter: outlines run round it, holes the other way.
    Where the ring would cross itself, in a tight corner, it moves less."""
    n = len(ring)
    way = []
    for i, p in enumerate(ring):
        a, b = Vector(ring[i - 1]), Vector(ring[(i + 1) % n])
        u, v = (Vector(p) - a).normalized(), (b - Vector(p)).normalized()
        m = Vector((-u.y - v.y, u.x + v.x))
        m = m.normalized() if m.length > 1e-3 else Vector((-u.y, u.x))
        way.append(m / max(m.dot(Vector((-u.y, u.x))), 0.6))
    far = [d] * n
    for _ in range(12):
        out = [Vector(p) + m * f for p, m, f in zip(ring, way, far)]
        tight = set()
        for i in range(n):
            if (out[(i + 1) % n] - out[i]).dot(Vector(ring[(i + 1) % n]) - Vector(ring[i])) <= 0:
                tight |= {i, (i + 1) % n}                          # an edge that turned round
            for j in range(i + 2, n):
                if (j + 1) % n != i and intersect_line_line_2d(out[i], out[i + 1], out[j], out[(j + 1) % n]):
                    tight |= {i, i + 1, j, (j + 1) % n}
        if not tight:
            break
        far = [f * 0.5 if i in tight else f for i, f in enumerate(far)]
    return [tuple(p) for p in out]


def letter(k, parts, at):
    """The outline pulled out of the board, with its front edge taken off. It has no back."""
    M, idx = T(at) @ FRONT, k.mi("ink")
    for part in parts:
        flat, edges, rows, tops = [], [], [], []
        for ring in part:
            ring = [tuple(p) for p in ring]
            top = drawn_in(ring, EDGE)
            levels = [[k.bm.verts.new(M @ Vector((x, y, z))) for x, y in r] for r, z in ((ring, 0.0), (ring, DEEP - EDGE), (top, DEEP))]
            n = len(ring)
            for a, b in zip(levels, levels[1:]):
                for i in range(n):
                    k.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = idx
            edges += [(len(flat) + i, len(flat) + (i + 1) % n) for i in range(n)]
            flat += [Vector(p) for p in top]
            tops.append(top)
            rows += levels[2]
        co, _, faces, came_from, _, _ = delaunay_2d_cdt(flat, edges, [], 0, 1e-6)
        for f in faces:
            mid = sum((co[i] for i in f), Vector((0, 0))) / 3
            if inside(mid, tops[0]) and not any(inside(mid, hole) for hole in tops[1:]):
                v = [rows[came_from[i][0]] if came_from[i] else k.bm.verts.new(M @ Vector((*co[i], DEEP))) for i in f]
                if len(set(v)) == 3 and not k.bm.faces.get(v):
                    k.bm.faces.new(v).material_index = idx


def SignLetters(s, rng):
    x, row = -9.0, 0
    for ch, shape in SHAPES.items():
        if x + shape["w"] > 9:
            x, row = -9.0, row + 1
        letter(s(PART[ch]), shape["rings"], (x, 0, 0.45 + 1.7 * row))
        x += shape["w"] + 0.2


D.B.PAINTS["ink"] = sol(INK, INK)
PACK = D.Pack("PlotGate", {"plot_gate": {"PlotGate": PlotGate, "SignLetters": SignLetters}}, {"PlotGate": (35.2, 2.92, 15.2), "SignLetters": (18.4, 0.4, 7.4)}, {},
              {p: INK for p in PART.values()}, {"Sign": 1.0, "Frame": 0.9, "Beam": 0.8}, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def metrics():
    """Where every letter's middle is and how large it is, in cap heights, for the game."""
    lines = ["--!strict", "-- The carved letters of the plot signs. Written by assets/blender/plot_gate.py: don't edit by hand.",
             "-- For a letter one stud tall: w is how far on the next one starts, x and y the middle", "-- of the mesh from where the letter starts on its line, sx and sy its size.",
             "local SignLetters = {", "\tDEPTH = %g," % DEEP, "\tLETTERS = {"]
    for ch, shape in SHAPES.items():
        pts = [p for part in shape["rings"] for ring in part for p in ring]
        lo, hi = [min(p[i] for p in pts) for i in (0, 1)], [max(p[i] for p in pts) for i in (0, 1)]
        lines.append('\t\t["%s"] = { part = "%s", w = %.4f, x = %.4f, y = %.4f, sx = %.4f, sy = %.4f },' % (ch, PART[ch], shape["w"], (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[0] - lo[0], hi[1] - lo[1]))
    lines += ["\t} :: { [string]: { part: string, w: number, x: number, y: number, sx: number, sy: number } },", "}", "", "return SignLetters", ""]
    path = os.path.join(D.SA.ROOT, "..", "src", "shared", "Config", "SignLetters.luau")
    open(path, "w", newline="\n").write("\n".join(lines))


# ---------------------------------------------------------------------------
# Previews: the letters stand where the game puts them (tests/plot_sign/check.luau writes signs.json)
# ---------------------------------------------------------------------------

def dressed(pack, places):
    """[(x, y, yaw, text)] gates, with the letters of tests/plot_sign/signs.json on them."""
    signs = json.load(open(os.path.join(D.SA.ROOT, "..", "tests", "plot_sign", "signs.json")))
    before = set(bpy.data.objects)
    pack.load({"PlotGate": [p[:3] for p in places]})
    gates = set(bpy.data.objects) - before
    bpy.ops.import_scene.gltf(filepath=pack.out)
    bpy.context.view_layer.update()
    mesh = {o.name.split("__")[1].split(".")[0]: o for o in bpy.data.objects if o not in before and o.name.startswith("Prop_SignLetters__") and o.type == "MESH"}
    inks = {}
    for x, y, yaw, text in places:
        for part, colour, px, py, sx, sy, sz in signs[text]:
            src = mesh[part]
            me = src.data.copy()
            me.transform(src.matrix_world.to_3x3().to_4x4())
            lo, hi = [min(v.co[i] for v in me.vertices) for i in range(3)], [max(v.co[i] for v in me.vertices) for i in range(3)]
            me.transform(Matrix.Diagonal((sx / (hi[0] - lo[0]), sz / (hi[1] - lo[1]), sy / (hi[2] - lo[2]), 1)) @ T([-(a + b) / 2 for a, b in zip(lo, hi)]))
            key = tuple(colour)
            if key not in inks:
                m = bpy.data.materials.new("ink")
                m.use_nodes = True
                b = m.node_tree.nodes["Principled BSDF"]
                b.inputs["Base Color"].default_value = D.srgb(key)
                b.inputs["Roughness"].default_value = 0.6
                inks[key] = m
            me.materials.clear()
            me.materials.append(inks[key])
            for back in (0, math.pi):
                o = bpy.data.objects.new("letter", me)
                bpy.context.scene.collection.objects.link(o)
                o.matrix_world = T((x, y, BOARD_Z)) @ R(yaw + back, 4, "Z") @ T((px, -BOARD[1] / 2 - sz / 2, py))
    for o in [o for o in bpy.data.objects if o not in before and o.name.startswith("Prop_") and o.parent is None and o not in gates]:
        bpy.data.objects.remove(o)


def previews(pack):
    r = math.radians
    D.scene((1800, 1000))
    dressed(pack, [(0, 0, 0, "PLOT 5")])
    D.shot("plot_gate_front", (0, -44, 6.2), (0, 0, 7.4), 42)
    D.scene((1800, 1000))
    dressed(pack, [(0, 0, 0, "ALEX'S FARM")])
    D.shot("plot_gate_side", (-17, -27, 6.0), (0.6, 0, 7.4), 34)
    D.scene((1800, 900))
    pack.load({"SignLetters": (0, 0, 0, 0.2)})
    D.shot("plot_gate_letters", (0, -24, 3.6), (0, 0, 2.6), 46)


if __name__ == "__main__":
    metrics()
    PACK.main(previews)
