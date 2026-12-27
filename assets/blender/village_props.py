"""The things that stand about in Farmerville: hay, fruit crates, barrels, pots, fences, signs, the vegetable garden.

    python assets/blender/village_props.py                         # bake, export, check, previews
    python assets/blender/village_props.py --draft [--only a,b]    # small quick bakes into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_Village.glb and two textures (assets/textures/village_*.png). How packs work is in decor_pack.py; the
models are called Prop_<name>. src/server/World/VillageProps.luau puts them in the place of the shapes built from parts, so a model
keeps the size and the middle of what it replaces.
Alex has trypophobia: no seeds, holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import garden as G
from decor_pack import TAU, ball, blades, bloom, circle, fin, leaf, moved, pebble, rounded, sheet, slab

T, R, sol = Matrix.Translation, Matrix.Rotation, D.sol
UP = Vector((0, 0, 1))


def wood(c0, c1, mode, w=9.0, gap=(100, 70, 48), grain=1.1):
    return ("planks", dict(c0=c0, c1=c1, w=w, mode=mode, gap=gap, grain=grain))


D.B.PAINTS.update({
    "hay_a": ("hay", dict(c0=(214, 164, 62), c1=(250, 214, 112))), "hay_b": ("hay", dict(c0=(202, 150, 54), c1=(238, 194, 92))),
    "hay_d": sol((176, 128, 56), (206, 160, 80), 1.2), "straw_l": sol((240, 204, 112), (255, 232, 156), 1.4), "twine": sol((196, 92, 58), (222, 122, 80), 1.2),
    "crate_a": wood((190, 134, 80), (222, 170, 112), "h"), "crate_b": wood((170, 116, 68), (204, 150, 96), "h"), "crate_y": wood((180, 126, 76), (212, 160, 104), "y"),
    "post_v": wood((138, 94, 60), (174, 126, 82), "v"), "rail_h": wood((156, 110, 70), (194, 146, 98), "h"), "cut": sol((214, 172, 114), (238, 202, 146), 1.2),
    "stave_a": wood((160, 104, 60), (194, 136, 86), "v"), "stave_b": wood((142, 90, 52), (176, 120, 74), "v"), "hoop": sol((78, 82, 98), (118, 124, 142), 0.8),
    "tin": sol((168, 184, 196), (222, 234, 240), 0.7), "tin_d": sol((128, 144, 160), (170, 186, 198), 0.7),
    "can_g": sol((70, 150, 132), (112, 188, 166), 0.8), "can_d": sol((52, 120, 108), (82, 154, 138), 0.8),
    "barrow": sol((206, 70, 52), (240, 108, 78), 0.8), "barrow_d": sol((160, 48, 42), (192, 70, 56), 0.8), "tyre": sol((60, 56, 66), (88, 84, 96), 1.0),
    "apple": sol((204, 34, 36), (244, 78, 58), 0.9), "apple_l": sol((226, 62, 44), (255, 122, 76), 0.9), "carrot": sol((238, 116, 28), (255, 158, 62), 1.2),
    "cab_a": sol((110, 178, 78), (152, 210, 104), 0.9), "cab_b": sol((150, 206, 96), (190, 230, 128), 0.9), "cab_c": sol((190, 226, 122), (222, 244, 160), 0.9),
    "pump": sol((226, 108, 26), (252, 150, 54), 0.9), "pump_l": sol((244, 146, 48), (255, 184, 88), 0.9), "vine": sol((92, 126, 58), (128, 160, 80), 1.2),
    "spud": sol((196, 156, 100), (226, 190, 134), 1.0), "spud_d": sol((176, 134, 84), (206, 166, 114), 1.0), "corn": sol((246, 194, 52), (255, 222, 102), 1.1),
    "husk": sol((142, 186, 84), (188, 218, 120), 1.0), "husk_d": sol((108, 156, 66), (148, 190, 90), 1.0),
    "let_a": sol((112, 190, 52), (152, 220, 76), 0.9), "let_b": sol((156, 222, 74), (200, 242, 112), 0.9), "loam": sol((112, 74, 48), (146, 102, 68), 1.4),
    "step": sol((178, 164, 142), (212, 198, 174), 0.8), "tw_a": wood((150, 106, 68), (188, 140, 94), "h"), "tw_b": wood((132, 90, 56), (168, 122, 80), "h"),
    "glaze_b": sol((62, 120, 176), (104, 164, 210), 0.9), "glaze_bd": sol((44, 92, 146), (74, 128, 182), 0.9), "glaze_c": sol((238, 222, 188), (255, 246, 222), 0.9),
    "marigold": sol((246, 150, 28), (255, 190, 66), 1.4), "pansy": sol((126, 82, 190), (168, 126, 224), 1.4),
    "stone_t": sol((158, 154, 170), (200, 196, 204), 0.6), "stone_d": sol((120, 118, 138), (154, 152, 170), 0.8),
    "sign_c": wood((232, 218, 184), (252, 242, 214), "h", gap=(190, 172, 140), grain=0.6), "sign_t": wood((132, 90, 58), (166, 120, 80), "h"),
    "iron": sol((66, 70, 86), (104, 110, 128), 0.8), "mail_flag": sol((214, 54, 48), (244, 92, 72), 1.0),
    "mail_blue": sol((88, 146, 168), (132, 186, 202), 0.7), "mail_green": sol((96, 152, 104), (140, 190, 138), 0.7), "mail_red": sol((196, 78, 66), (228, 116, 96), 0.7),
    "mail_yellow": sol((228, 180, 82), (250, 212, 124), 0.7), "mail_lilac": sol((142, 120, 184), (182, 160, 216), 0.7),
    "umb_pink": sol((240, 150, 178), (255, 190, 208), 0.7), "umb_green": sol((140, 198, 122), (182, 224, 158), 0.7), "umb_blue": sol((118, 178, 222), (164, 210, 240), 0.7),
    "umb_butter": sol((246, 204, 102), (255, 228, 150), 0.7), "umb_cream": sol((246, 236, 212), (255, 250, 236), 0.7),
})
for _k in ("cab_a", "cab_b", "cab_c", "let_a", "let_b", "husk", "husk_d", "corn"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.4, edge_amt=0.0, top=0.05)
for _k in ("pump", "pump_l", "spud", "spud_d", "apple", "apple_l", "carrot"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.5, edge_amt=0.0, top=0.05)
G_LEAVES = ("lf_a", "lf_b", "lf_b", "lf_c")


# ---------------------------------------------------------------------------
# Little things
# ---------------------------------------------------------------------------

def smooth(k, centre, build, squash=1.0):
    """What build() adds is lit as one round thing about `centre`, without facets."""
    D.soft_layer(k)
    before = len(k.bm.verts)
    build()
    lay, c = D.soft_layer(k), Vector(centre)
    k.bm.verts.ensure_lookup_table()
    for v in list(k.bm.verts)[before:]:
        d = v.co - c
        v[lay] = Vector((d.x, d.y, d.z / squash ** 2)).normalized() if d.length > 1e-4 else UP


def straws(k, rng, at, spread, n, length=0.5, lay=0.25):
    """Loose straw lying about."""
    for _ in range(n):
        a, r = rng.uniform(0, TAU), rng.uniform(0.2, 1)
        x, y = at[0] + math.cos(a) * r * spread[0], at[1] + math.sin(a) * r * spread[1]
        b = rng.uniform(0, TAU)
        L = length * rng.uniform(0.7, 1.3)
        dx, dy, w = math.cos(b) * L / 2, math.sin(b) * L / 2, 0.05
        z = at[2] + rng.uniform(0.015, 0.05)
        fin(k, [(x - dx - dy / L * w, y - dy + dx / L * w, z), (x - dx + dy / L * w, y - dy - dx / L * w, z), (x + dx, y + dy, z + lay * rng.random() * L)], rng.choice(("straw_l", "hay_a")), 0.02)


def apple(k, rng, at, r):
    key = rng.choice(("apple", "apple", "apple_l"))
    lean = R(rng.uniform(-0.35, 0.35), 4, "X") @ R(rng.uniform(-0.35, 0.35), 4, "Y")
    k.lathe([(0.0, -0.8 * r), (0.5 * r, -0.82 * r), (0.92 * r, -0.3 * r), (1.0 * r, 0.2 * r), (0.72 * r, 0.72 * r), (0.3 * r, 0.8 * r), (0.0, 0.62 * r)], 9, key, M=T(at) @ lean, caps=False)
    top = Vector(at) + lean.to_3x3() @ Vector((0, 0, 0.6 * r))
    k.tube([top, top + Vector((0.03, 0, 0.5 * r))], 0.035, "trunk_d", 4)
    if rng.random() < 0.6:
        a = rng.uniform(0, TAU)
        leaf(k, top + UP * 0.2 * r, UP, Vector((math.cos(a), math.sin(a), 0)), r * 0.9, r * 0.5, "lf_b", 0.35)


def carrot(k, rng, at, yaw, length=1.2, r=0.17, pitch=0.0):
    M = T(at) @ R(yaw, 4, "Z") @ R(math.pi / 2 + pitch, 4, "Y")
    k.lathe([(0.0, length), (0.35 * r, length * 0.86), (0.72 * r, length * 0.45), (1.0 * r, length * 0.1), (0.8 * r, 0.0), (0.0, -0.02)], 8, "carrot", M=M, caps=False)
    d = -(M.to_3x3() @ Vector((0, 0, 1)))
    for i in range(4):
        w = (d + Vector((rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), rng.uniform(0.1, 0.7)))).normalized()
        leaf(k, Vector(at), (UP - w * w.z).normalized(), w, length * 0.45, 0.17, rng.choice(("lf_b", "lf_c")), 0.12)


def cabbage(k, rng, at, r, outer=6):
    """A tight heart in a bowl of big leaves."""
    c = Vector(at)
    smooth(k, c + UP * r * 0.6, lambda: ball(k, c + UP * r * 0.68, r * 0.64, "cab_c", 12, 7, 0.95))
    turn = rng.uniform(0, TAU)
    for ring, (n, key, rad, h, w) in enumerate(((4, "cab_b", 0.62, 1.12, 1.25), (outer, "cab_a", 0.98, 0.86, 1.05))):
        for i in range(n):
            a = turn + TAU * i / n + ring * 0.5
            out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            rows = []
            for t, f in ((0.0, 0.35), (0.45, 1.0), (0.8, 0.9), (1.0, 0.45)):
                p = c + out * r * rad * (0.25 + 0.75 * math.sin(t * 1.75)) + UP * r * h * t
                rows.append([p + side * r * w * f * q * 0.5 + (UP * 0.06 - out * 0.2 * abs(q)) * r for q in (-1, -0.45, 0.45, 1)])
            for s_, off in ((1, 0.0), (-1, 0.03)):
                lay = D.soft_layer(k)                              # before the points: a new layer drops the ones in hand
                v = [[k.bm.verts.new(q + out * off) for q in row] for row in rows]
                for row in v:
                    for q in row:
                        q[lay] = (out * s_ + UP * 0.5).normalized()
                for x, y in zip(v, v[1:]):
                    for j in (0, 1, 2):
                        k.bm.faces.new((x[j], x[j + 1], y[j + 1], y[j])).material_index = k.mi(key)


def pumpkin(k, rng, at, r, squash=0.72):
    c = Vector(at) + UP * r * squash
    n, rings = 24, 8                                               # eight ribs
    rows = []
    for i in range(1, rings):
        t = math.pi * i / rings
        rr, z = math.sin(t) ** 0.8 * r, -math.cos(t) * r * squash
        rows.append([c + Vector((math.cos(TAU * j / n) * rr * (0.86 if j % 3 == 0 else 1), math.sin(TAU * j / n) * rr * (0.86 if j % 3 == 0 else 1), z)) for j in range(n)])
    key = rng.choice(("pump", "pump", "pump_l"))
    smooth(k, c, lambda: k.loft(rows, key), squash)
    k.tube([c + UP * r * squash * 0.8, c + UP * r * squash * 1.12, c + UP * r * squash * 1.35 + Vector((0.12 * r, 0.05 * r, 0))], [r * 0.16, r * 0.11, r * 0.13], "vine", 6)


def potato(k, rng, at, r):
    M = T(at) @ R(rng.uniform(0, TAU), 4, "Z") @ R(rng.uniform(-0.3, 0.3), 4, "Y")
    key, b = rng.choice(("spud", "spud", "spud_d")), rng.uniform(0, 6)
    wob = lambda d: 1 + 0.06 * math.sin(2 * d.x + b) + 0.05 * math.sin(3 * d.z + b)
    smooth(k, at, lambda: moved(k, M @ Matrix.Diagonal((1.35, 1.0, 0.9, 1)), lambda q: ball(q, (0, 0, 0), r, key, 10, 7, wob=wob)))


def maize(k, rng, at, yaw, length=1.25, r=0.2):
    """A cob in its husk: smooth, without grains."""
    M = T(at) @ R(yaw, 4, "Z") @ R(math.pi / 2, 4, "Y")
    k.lathe([(0.0, length), (0.5 * r, length * 0.93), (0.9 * r, length * 0.6), (1.0 * r, length * 0.25), (0.7 * r, 0.05), (0.0, 0.0)], 9, "corn", M=M, caps=False)
    for i in range(5):
        a = TAU * i / 5 + rng.uniform(-0.2, 0.2)
        rows = []
        for t, f, w in ((-0.06, 0.35, 0.3), (0.12, 1.1, 0.75), (0.28, 1.25, 0.6), (rng.uniform(0.4, 0.55), 1.75, 0.08)):
            rows.append([M @ Vector((math.cos(a + q * w) * r * f, math.sin(a + q * w) * r * f, t * length)) for q in (-1, 0, 1)])
        lay = D.soft_layer(k)
        mid = M @ Vector((0, 0, 0.3 * length))
        for s_, key in ((1, "husk"), (-1, "husk_d")):
            v = [[k.bm.verts.new(q + (q - mid).normalized() * 0.01 * s_) for q in row] for row in rows]
            for row in v:
                for q in row:
                    q[lay] = (q.co - mid).normalized() * s_
            for x, y in zip(v, v[1:]):
                for j in (0, 1):
                    k.bm.faces.new((x[j], x[j + 1], y[j + 1], y[j])).material_index = k.mi(key)


# ---------------------------------------------------------------------------
# The farm sheet
# ---------------------------------------------------------------------------

def HayBaleRound(s, rng):
    k = s("Body")
    M = T((0, 0, 1.5)) @ R(math.pi / 2, 4, "Y")
    k.lathe([(1.36, -1.42), (1.47, -1.36), (1.52, -1.2), (1.5, -0.62), (1.535, -0.3), (1.535, 0.3), (1.5, 0.62), (1.52, 1.2), (1.47, 1.36), (1.36, 1.42)], 24, "hay_a", M=M, caps=False)
    for q in (-1, 1):                                              # the rolled end, turn by turn
        k.lathe([(1.37, 1.41 * q), (1.16, 1.36 * q), (1.1, 1.42 * q), (0.86, 1.36 * q), (0.8, 1.42 * q), (0.54, 1.36 * q), (0.48, 1.42 * q), (0.22, 1.38 * q), (0.0, 1.44 * q)], 22, "hay_b", M=M, caps=False)
    for x in (-0.72, 0.0, 0.72):
        k.lathe([(1.5, x - 0.045), (1.565, x - 0.03), (1.565, x + 0.03), (1.5, x + 0.045)], 24, "twine", M=M, closed=True)
    straws(k, rng, (0, 0, 0), (1.42, 1.48), 14)


def HayBaleSquare(s, rng):
    k = s("Body")

    def bale(M):
        def build(q):
            q.box((2.86, 1.42, 1.22), (0, 0, 0.61), "hay_a", 0.1, 2)
            for x in (-0.72, 0.72):
                q.box((0.09, 1.47, 1.27), (x, 0, 0.61), "twine", 0.03)
            for z, y in ((0.32, 0.0), (0.62, 0.0), (0.92, 0.0)):   # pressed in slices
                for e in (-1, 1):
                    q.box((0.03, 1.2, 0.045), (e * 1.435, y, z), "hay_d", 0.0)
        moved(k, M, build)
    bale(T((0, -0.75, 0)) @ R(0.03, 4, "Z"))
    bale(T((0.02, 0.76, 0)) @ R(-0.04, 4, "Z"))
    bale(T((-0.04, 0.0, 1.21)) @ R(0.2, 4, "Z"))
    straws(k, rng, (0, 0, 0), (1.48, 1.5), 12)


def crate(k, w=2.6, d=2.0, h=1.36, fill=1.02, inside="crate_in"):
    """An open slatted crate; its load lies on `fill`."""
    for x in (-1, 1):
        for y in (-1, 1):
            k.box((0.2, 0.2, h), (x * (w / 2 - 0.16), y * (d / 2 - 0.16), h / 2), "post_v", 0.03)
    for i in range(3):
        z = 0.22 + i * (h - 0.4) / 2 + 0.02
        hh = (h - 0.4) / 2 - 0.09
        key = ("crate_a", "crate_b", "crate_a")[i]
        for q in (-1, 1):
            k.box((w, 0.1, hh), (0, q * (d / 2 - 0.05), z), key, 0.03)
            k.box((0.1, d - 0.2, hh), (q * (w / 2 - 0.05), 0, z), "crate_y", 0.03)
    k.box((w - 0.24, d - 0.24, fill - 0.1), (0, 0, fill / 2 + 0.02), inside, 0.0)


def Crate_Apples(s, rng):
    k = s("Body")
    crate(k, fill=1.05)
    for ix in range(4):
        for iy in range(3):
            apple(k, rng, (-0.87 + ix * 0.58 + rng.uniform(-0.04, 0.04), -0.58 + iy * 0.58 + rng.uniform(-0.04, 0.04), 1.26 + rng.uniform(-0.03, 0.04)), 0.31)
    for x, y in ((-0.5, -0.2), (0.12, 0.28), (0.62, -0.24)):
        apple(k, rng, (x, y, 1.68), 0.31)


def Crate_Carrots(s, rng):
    k = s("Body")
    crate(k, fill=1.1)
    for z, n in ((1.24, 5), (1.48, 4)):
        for i in range(n):
            y = (i - (n - 1) / 2) * 0.35
            carrot(k, rng, (-0.55 + rng.uniform(-0.08, 0.08), y, z), rng.uniform(-0.12, 0.12), 1.55, 0.18)


def Crate_Cabbages(s, rng):
    k = s("Body")
    crate(k, fill=1.0)
    for x, y, r in ((-0.6, -0.38, 0.5), (0.62, -0.34, 0.52), (0.02, 0.42, 0.52)):
        cabbage(k, rng, (x, y, 1.0), r)


def Crate_Pumpkins(s, rng):
    k = s("Body")
    crate(k, fill=0.95)
    straws(k, rng, (0, 0, 0.98), (1.0, 0.7), 10, 0.5, 0.5)
    pumpkin(k, rng, (-0.55, -0.12, 0.92), 0.64)
    pumpkin(k, rng, (0.6, 0.12, 0.94), 0.6, 0.8)


def Crate_Potatoes(s, rng):
    k = s("Body")
    crate(k, fill=1.08, inside="burlap")
    for q in (-1, 1):                                              # sackcloth hanging over the long sides
        rows = [[(x, q * y, z + (0.05 * math.sin(x * 5) if j == 3 else 0)) for x in (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)] for j, (y, z) in enumerate(((0.8, 1.14), (0.96, 1.39), (1.03, 1.36), (1.035, 0.98)))]
        k.loft(rows, "burlap", caps=False, closed=False)
    for ix in range(3):
        for iy in range(3):
            potato(k, rng, (-0.68 + ix * 0.68 + rng.uniform(-0.06, 0.06), -0.52 + iy * 0.52, 1.27), 0.29)
    for x, y in ((-0.36, -0.12), (0.4, 0.14)):
        potato(k, rng, (x, y, 1.66), 0.3)


def Crate_Corn(s, rng):
    k = s("Body")
    crate(k, fill=1.1)
    for z, n in ((1.26, 4), (1.56, 3)):
        for i in range(n):
            maize(k, rng, (-0.72 + rng.uniform(-0.06, 0.06), (i - (n - 1) / 2) * 0.38, z), rng.uniform(-0.06, 0.06), 1.5, 0.2)


def Barrel(s, rng):
    k = s("Body")
    n = 14
    prof = [(0.84, 0.04), (0.97, 0.5), (1.04, 1.1), (1.06, 1.45), (1.04, 1.8), (0.97, 2.4), (0.84, 2.86)]
    for i in range(n):                                             # staves
        a0, a1 = TAU * (i + 0.03) / n, TAU * (i + 0.97) / n
        am = (a0 + a1) / 2
        rows = []
        for r, z in prof:
            rows.append([(r * f * math.cos(a), r * f * math.sin(a), z) for a, f in ((a0, 0.975), (am, 1.0), (a1, 0.975), (a1, 0.9), (a0, 0.9))])
        k.loft(rows, ("stave_a", "stave_b", "stave_a", "stave_a", "stave_b")[i % 5])
    for z, r in ((0.32, 0.935), (0.82, 1.015), (2.08, 1.015), (2.58, 0.935)):
        b = 0.03 if z < 1.4 else -0.03
        k.lathe([(r - 0.04, z - 0.1), (r + 0.045 - b, z - 0.1), (r + 0.045 + b, z + 0.1), (r - 0.04, z + 0.1)], 20, "hoop", closed=True)
    k.lathe([(0.79, 2.7), (0.0, 2.7)], 16, "stave_b", caps=False)
    for i in range(4):                                             # the lid's boards
        x = -0.585 + i * 0.39
        w = math.sqrt(0.78 ** 2 - (abs(x) + 0.17) ** 2 if abs(x) + 0.17 < 0.76 else 0.04) * 2
        k.box((0.37, w, 0.08), (x, 0, 2.74), "crate_y", 0.02)
    k.box((1.3, 0.24, 0.08), (0, 0, 2.81), "stave_a", 0.02)


def MilkChurn(s, rng):
    k = s("Body")
    k.lathe([(0.56, 0.0), (0.62, 0.04), (0.62, 0.2), (0.585, 0.24), (0.585, 1.0), (0.62, 1.03), (0.62, 1.13), (0.585, 1.16), (0.585, 1.62), (0.56, 1.76), (0.42, 1.98), (0.33, 2.1), (0.32, 2.34),
             (0.41, 2.44), (0.42, 2.5), (0.36, 2.52)], 20, "tin", caps=False)
    k.lathe([(0.0, 0.0), (0.56, 0.0)], 20, "tin_d", caps=False)
    k.lathe([(0.36, 2.5), (0.45, 2.52), (0.46, 2.6), (0.4, 2.66), (0.16, 2.7), (0.0, 2.7)], 18, "tin_d", caps=False)
    k.lathe([(0.0, 2.68), (0.07, 2.7), (0.07, 2.78), (0.13, 2.81), (0.13, 2.87), (0.0, 2.9)], 10, "tin", caps=False)
    for q in (-1, 1):
        k.tube([(q * 0.3, 0, 2.3), (q * 0.56, 0, 2.26), (q * 0.62, 0, 2.05), (q * 0.55, 0, 1.76)], 0.05, "tin_d", 6)
    k.lathe([(0.588, 1.24), (0.594, 1.26), (0.594, 1.46), (0.588, 1.48)], 20, "mail_blue", caps=False)


def WaterTrough(s, rng):
    """Planks, corner posts and iron straps."""
    k = s("Body")
    for q in (-1, 1):
        for i, z in enumerate((0.42, 0.79, 1.16)):                 # sides that lean out
            y = 0.66 + i * 0.085
            k.beam((-2.1, q * y, z), (2.1, q * y, z), 0.35, 0.13, (0, q, -0.23), ("tw_b", "tw_a", "tw_b")[i], 0.035)
            k.box((0.14, 2 * y, 0.34), (q * (2.02 + i * 0.02), 0, z), "crate_y", 0.035)
        k.box((4.56, 0.24, 0.13), (0, q * 0.93, 1.41), "tw_a", 0.04)
        k.box((0.26, 1.7, 0.13), (q * 2.14, 0, 1.41), "crate_y", 0.04)
        k.box((0.34, 1.92, 0.26), (q * 1.45, 0, 0.13), "post_v", 0.05)
        for x in (-1.45, 1.45):
            k.beam((x, q * 0.69, 0.2), (x, q * 0.945, 1.36), 0.2, 0.06, (0, q, -0.2), "iron", 0.02)
    k.box((4.0, 1.4, 0.12), (0, 0, 0.3), "tw_b", 0.0)
    sheet(s("Water"), D.rect(-2.0, -0.8, 2.0, 0.8), 1.27, "Water")
    for x, q in ((-2.02, -1), (-0.4, 1), (2.05, 1), (0.5, -1), (1.9, -1)):
        blades(k, rng, x, q * 0.9, 0.0, rng.choice(("turf", "turf_l")), 6, 0.36, 0.5)


def Wheelbarrow(s, rng):
    """Wheel to the front (-Y), handles to the back. Its middle is 0.4 behind the middle of the tray."""
    k = s("Body")
    o = -0.4
    def tub(w0, l0, w1, l1, z0, z1, t):
        """A tray that is wider on top and leans to the front."""
        r0 = [(-w0 / 2, -l0 / 2, z0), (w0 / 2, -l0 / 2, z0), (w0 / 2, l0 / 2, z0 + 0.08), (-w0 / 2, l0 / 2, z0 + 0.08)]
        r1 = [(-w1 / 2, -l1 / 2 - 0.16, z1), (w1 / 2, -l1 / 2 - 0.16, z1), (w1 / 2, l1 / 2 - 0.12, z1 - 0.06), (-w1 / 2, l1 / 2 - 0.12, z1 - 0.06)]
        shrink = lambda ring, f, dz: [(x * (1 - f), y * (1 - f * 0.8), z + dz) for x, y, z in ring]
        k.loft([[(x, y + o, z) for x, y, z in r] for r in (r0, r1, shrink(r1, t, 0.0), shrink(r0, t, 0.12))], "barrow", bevel=0.04)
        for a, b in zip(r1, r1[1:] + r1[:1]):                      # rolled rim
            k.tube([(a[0], a[1] + o, a[2]), (b[0], b[1] + o, b[2])], 0.07, "barrow_d", 6)
    tub(1.3, 1.9, 2.1, 2.8, 0.95, 1.86, 0.08)
    for q in (-1, 1):                                              # handles, legs, struts
        k.tube([(q * 0.28, -2.12, 0.62), (q * 0.42, -1.3 + o, 0.86), (q * 0.6, 0.6, 1.0), (q * 0.78, 1.6, 1.36), (q * 0.8, 2.2, 1.5)], 0.085, "rail_h", 6)
        k.tube([(q * 0.8, 2.12, 1.48), (q * 0.8, 2.5, 1.56)], 0.12, "tyre", 7)
        k.tube([(q * 0.6, 0.55, 1.0), (q * 0.74, 0.78, 0.04)], 0.07, "iron", 6)
        k.tube([(q * 0.6, 0.55, 1.0), (q * 0.7, 0.2, 1.12)], 0.05, "iron", 5)
        k.box((0.24, 0.3, 0.06), (q * 0.74, 0.8, 0.03), "iron", 0.02)
        k.box((0.08, 0.5, 0.12), (q * 0.27, -2.14, 0.6), "iron", 0.02)
    k.tube([(-0.7, 0.68, 0.45), (0.7, 0.68, 0.45)], 0.045, "iron", 5)
    M = T((0, -2.0, 0.55)) @ R(math.pi / 2, 4, "Y")
    k.lathe([(0.4, -0.1), (0.5, -0.13), (0.55, 0.0), (0.5, 0.13), (0.4, 0.1)], 18, "tyre", M=M, closed=True)
    k.lathe([(0.0, -0.06), (0.42, -0.04), (0.42, 0.04), (0.0, 0.06)], 16, "barrow", M=M, caps=False)
    k.lathe([(0.1, -0.2), (0.1, 0.2)], 8, "iron", M=M)
    # the harvest
    k.box((1.6, 2.2, 0.5), (0, o - 0.06, 1.4), "loam", 0.05)
    cabbage(k, rng, (-0.42, o - 0.82, 1.6), 0.5)
    pumpkin(k, rng, (0.4, o - 0.62, 1.6), 0.5)
    for i in range(4):
        carrot(k, rng, (-0.55 + 0.32 * i, o + 0.72, 1.78 + 0.04 * (i % 2)), -math.pi / 2 + rng.uniform(-0.25, 0.25), 1.0, 0.16)


def WateringCan(s, rng):
    k = s("Body")
    o = -0.3
    k.lathe([(0.0, 0.0), (0.5, 0.0), (0.53, 0.06), (0.48, 0.1), (0.45, 0.95), (0.49, 1.0), (0.46, 1.05), (0.42, 1.0)], 18, "can_g", at=(o, 0, 0), caps=False)
    k.lathe([(0.45, 0.88), (0.0, 0.88)], 14, "can_d", at=(o, 0, 0), caps=False)
    k.tube([(o + 0.42, 0, 0.26), (o + 0.78, 0, 0.5), (o + 1.12, 0, 1.02)], [0.12, 0.09, 0.07], "can_g", 8)
    k.lathe([(0.07, 0.0), (0.2, 0.14), (0.2, 0.18), (0.0, 0.22)], 12, "brass_l", M=T((o + 1.1, 0, 1.0)) @ R(math.radians(38), 4, "Y"), caps=False)
    k.tube([(o - 0.44, 0, 0.3), (o - 0.72, 0, 0.42), (o - 0.72, 0, 0.8), (o - 0.44, 0, 0.92)], 0.055, "can_d", 6)
    k.tube([(o, -0.44, 1.0), (o, -0.36, 1.32), (o, 0, 1.44), (o, 0.36, 1.32), (o, 0.44, 1.0)], 0.05, "can_d", 6)
    k.lathe([(0.482, 0.42), (0.49, 0.44), (0.483, 0.54), (0.473, 0.56)], 18, "glaze_c", at=(o, 0, 0), caps=False)


def OrchardLadder(s, rng):
    """A picking ladder that stands by itself on a third leg."""
    k = s("Body")
    top = 6.4
    side = lambda q, t: Vector((q * (0.82 - 0.5 * t), -0.9 + 1.0 * t, top * t))
    for q in (-1, 1):
        k.beam(side(q, 0), side(q, 1), 0.2, 0.16, (0, -1, 0.15), "post_v", 0.03)
    for i in range(1, 8):
        t = i / 8
        a, b = side(-1, t), side(1, t)
        k.beam(a, b, 0.34, 0.1, (0, 0, 1), "crate_a", 0.02, ext=0.08)
    k.box((1.0, 0.44, 0.14), (0, 0.12, top + 0.03), "crate_b", 0.03)
    k.tube([(0, 0.16, top - 0.06), (0, 0.98, 0.0)], [0.1, 0.11], "post_v", 7)
    k.tube([(0, 0.52, 3.35), (0, 0.1, 3.36), (0, -0.36, 3.42)], 0.03, "rope", 5)


def _mailbox(key):
    def build(s, rng):
        k = s("Body")
        for i in range(6):
            a = TAU * i / 6
            pebble(k, rng, 0.42 * math.cos(a), 0.42 * math.sin(a), 0.0, 0.24, rng.choice(("stone_t", "cob_b")))
        k.box((0.36, 0.36, 3.5), (0, 0, 1.75), "post_v", 0.05)
        k.box((0.9, 1.5, 0.12), (0, 0, 3.5), "crate_y", 0.03)
        k.beam((0, 0.15, 2.7), (0, 0.72, 3.44), 0.16, 0.16, (1, 0, 0), "post_v", 0.03)
        k.beam((0, -0.15, 2.7), (0, -0.72, 3.44), 0.16, 0.16, (1, 0, 0), "post_v", 0.03)
        arch = [(-0.5, 3.56), (0.5, 3.56)] + [(0.5 * math.cos(math.pi * i / 10), 4.2 + 0.5 * math.sin(math.pi * i / 10)) for i in range(11)]
        k.prism(arch, -0.82, 0.86, key, "Y", 0.03)
        k.prism([(x * 1.08, 3.56 + (z - 3.56) * 1.06) for x, z in arch], -0.92, -0.8, key, "Y", 0.03)
        k.tube([(-0.14, -0.94, 4.42), (-0.14, -1.0, 4.42), (0.14, -1.0, 4.42), (0.14, -0.94, 4.42)], 0.035, "brass_l", 5)
        bloom(k, (0, -0.93, 4.02), (0, -1, 0), 0.24, "glaze_c", "lily_heart", 5, 0.12, 0.3)
        k.box((0.06, 0.12, 0.86), (-0.56, 0.3, 4.3), "iron", 0.02)
        k.box((0.05, 0.52, 0.34), (-0.57, 0.12, 4.62), "mail_flag", 0.02)
        for i in range(5):                                         # something in flower at its foot
            a = TAU * i / 5 + 0.3
            G.stalk(k, rng, 0.46 * math.cos(a), 0.46 * math.sin(a), 0.05, rng.uniform(0.5, 0.75), ("daisy", "tulip_y", "rose_p")[i % 3], "daisy", 0.17, 0.05)
        blades(k, rng, 0.0, -0.42, 0.0, "turf_l", 7, 0.42, 0.6)
        blades(k, rng, 0.1, 0.45, 0.0, "turf", 7, 0.42, 0.6)
    return build


def SignPost(s, rng):
    k = s("Body")
    for i in range(9):
        a = TAU * i / 9
        pebble(k, rng, 0.6 * math.cos(a), 0.6 * math.sin(a), 0.0, rng.uniform(0.24, 0.3), rng.choice(("stone_t", "cob_a", "cob_b")))
    k.lathe([(0.52, 0.0), (0.42, 0.2), (0.0, 0.24)], 10, "turf", caps=False)
    k.tube([(0, 0, 0), (0.02, 0, 2.4), (-0.02, 0.01, 5.0), (0, 0, 7.3)], [0.38, 0.34, 0.33, 0.32], "post_v", 9)
    k.lathe([(0.32, 7.26), (0.44, 7.3), (0.44, 7.42), (0.3, 7.6), (0.0, 7.72)], 10, "sign_t", caps=False)
    k.tube([(0.36 * math.cos(t * 0.62), 0.36 * math.sin(t * 0.62), 2.1 + 0.012 * t) for t in range(24)], 0.05, "rope", 5)
    for i in range(12):                                            # ivy up the foot
        a, z = i * 1.1, 0.3 + i * 0.14
        n = Vector((math.cos(a), math.sin(a), 0.1)).normalized()
        leaf(k, Vector((0.37 * n.x, 0.37 * n.y, z)), n, Vector((n.y * 0.5, -n.x * 0.5, -1)), 0.36, 0.28, rng.choice(G_LEAVES), 0.25)


def SignArrow(s, rng):
    """A board that points to +X, 5.4 long. The lettering is a Roblox label a hair in front of the board."""
    k = s("Body")
    shape = [(-2.7, -0.42), (1.75, -0.45), (2.7, 0.0), (1.75, 0.45), (-2.7, 0.42), (-2.52, 0.0)]
    move = lambda pts, f=0.0: [(x, z + 0.5) for x, z in pts]
    k.prism(move(shape), -0.07, 0.07, "sign_t", "Y", 0.02)
    inner = [(-2.55, -0.34), (1.7, -0.36), (2.45, 0.0), (1.7, 0.36), (-2.55, 0.34), (-2.4, 0.0)]
    k.prism(move(inner), -0.1, 0.1, "sign_c", "Y", 0.015)


def RailPost(s, rng):
    k = s("Body")
    n = 7
    k.lathe([(0.33, 0.0), (0.3, 0.3), (0.28, 2.9), (0.24, 3.06), (0.0, 3.1)], n, "post_v", rot=0.3, caps=False)
    k.lathe([(0.24, 3.062), (0.0, 3.108)], n, "cut", rot=0.3, caps=False)
    for z in (1.4, 2.6):
        k.lathe([(0.285, z - 0.09), (0.325, z - 0.07), (0.325, z + 0.07), (0.285, z + 0.09)], n, "rope", rot=0.3, closed=True)
    for a in (0.4, 2.3, 4.4):
        blades(k, rng, 0.34 * math.cos(a), 0.34 * math.sin(a), 0.0, "turf", 4, 0.34, 0.5)


def Rail(s, rng):
    """5.5 along X; the game stretches it from post to post."""
    k = s("Body")
    pts = [(-2.75, 0.0, 0.18), (-1.4, 0.03, 0.2), (0.1, -0.02, 0.17), (1.5, 0.02, 0.2), (2.75, 0.0, 0.18)]
    k.tube(pts, [0.13, 0.165, 0.155, 0.17, 0.14], "rail_h", 6)


# ---------------------------------------------------------------------------
# The green sheet
# ---------------------------------------------------------------------------

def potted(clay, dark, band, flower, heart="lily_heart", kind="round", petals=6):
    def build(s, rng):
        k = s("Body")
        k.lathe([(0.0, 0.0), (0.5, 0.0), (0.56, 0.05), (0.56, 0.13), (0.4, 0.13)], 14, dark, caps=False)
        k.lathe([(0.36, 0.1), (0.4, 0.13), (0.52, 0.8), (0.6, 0.83), (0.62, 0.88), (0.62, 1.06), (0.58, 1.1), (0.5, 1.08), (0.48, 0.98)], 16, clay, caps=False)
        k.lathe([(0.462, 0.42), (0.478, 0.44), (0.502, 0.6), (0.492, 0.62)], 16, band, caps=False)
        k.lathe([(0.5, 1.0), (0.0, 1.05)], 12, "loam", caps=False)
        G.bush(k, rng, (0, 0, 1.28), 0.44, squash=0.72, spacing=0.21, length=0.34)
        spots = [(0.0, 0.0)] + [(TAU * i / 5 + 0.3, 0.34) for i in range(5)]
        for i, (a, r) in enumerate(spots):
            h = (0.42 if r else 0.62) * (1.35 if kind == "tall" else 1.0)
            c = Vector((r * math.cos(a), r * math.sin(a), 1.46 + h * 0.75))
            k.tube([(c.x * 0.5, c.y * 0.5, 1.4), c], 0.022, "stem", 4, caps=False)
            n = Vector((math.cos(a) * r * 1.6, math.sin(a) * r * 1.6 - 0.25, 1)).normalized()
            if kind == "tulip":
                k.lathe([(0.0, 0.0), (0.12, 0.05), (0.15, 0.17), (0.12, 0.3), (0.06, 0.24), (0.0, 0.18)], 6, flower, M=T(c), caps=False)
            else:
                bloom(k, c, n, 0.23, flower, heart, petals, 0.32, i)
        for i in range(6):                                         # leaves over the rim
            a = TAU * i / 6
            n = Vector((math.cos(a), math.sin(a), 0.4)).normalized()
            leaf(k, Vector((0.5 * math.cos(a), 0.5 * math.sin(a), 1.16)), n, Vector((math.cos(a), math.sin(a), -0.9)), 0.3, 0.22, "lf_b", 0.25)
    return build


def FlowerBox(s, rng):
    k = s("Body")
    w, d, h = 5.1, 1.8, 1.16
    for q in (-1, 1):
        for i in range(2):
            z = 0.1 + (h - 0.12) * (i + 0.5) / 2
            k.box((w - 0.3, 0.14, (h - 0.12) / 2 - 0.03), (0, q * (d / 2 - 0.1), z), ("crate_a", "crate_b")[i], 0.04)
            k.box((0.14, d - 0.3, (h - 0.12) / 2 - 0.03), (q * (w / 2 - 0.1), 0, z), "crate_y", 0.04)
        for p in (-1, 1):
            k.box((0.3, 0.3, h + 0.1), (q * (w / 2 - 0.15), p * (d / 2 - 0.15), (h + 0.1) / 2), "post_v", 0.05)
    k.box((w - 0.3, d - 0.3, 0.9), (0, 0, 0.55), "loam", 0.0)
    keys = ("rose_p", "daisy", "marigold", "pansy", "daisy", "tulip_y")
    for i in range(5):
        G.bush(k, rng, (-1.9 + i * 0.95, rng.uniform(-0.1, 0.1), 1.22), 0.46, squash=0.72, spacing=0.26, length=0.4)
    for i in range(11):
        x = -2.05 + i * 0.41
        G.stalk(k, rng, x, 0.32 if i % 2 else -0.34, 1.2, rng.uniform(0.52, 0.72), keys[i % 6], "daisy", 0.24, 0.06)
    for i in range(12):                                            # hanging over the front and back
        x, q = -2.1 + (i // 2) * 0.84 + (0.3 if i % 2 else 0), -1 if i % 2 else 1
        leaf(k, Vector((x, q * 0.74, 1.2)), Vector((0, q * 0.8, 0.6)).normalized(), Vector((rng.uniform(-0.4, 0.4), q, -1)), 0.44, 0.3, rng.choice(G_LEAVES), 0.25)


def bed(k, rng):
    """A raised bed, 11 x 2.6. Its soil is at 0.86."""
    w, d = 11.0, 2.6
    for q in (-1, 1):
        for i, z in enumerate((0.24, 0.68)):
            k.box((w - 0.2, 0.18, 0.42), (0, q * (d / 2 - 0.1), z), ("crate_b", "crate_a")[i], 0.05)
            k.box((0.18, d - 0.2, 0.42), (q * (w / 2 - 0.1), 0, z), "crate_y", 0.05)
        for x in (-w / 2 + 0.14, 0, w / 2 - 0.14):
            k.box((0.26, 0.26, 1.02), (x, q * (d / 2 - 0.13), 0.51), "post_v", 0.05)
    n = 23
    rows = []
    for j in range(9):                                             # soil raked into a low ridge
        y = -1.12 + 2.24 * j / 8
        rows.append([(-5.32 + 10.64 * i / (n - 1), y, 0.76 + 0.12 * math.cos(y / 1.12 * math.pi / 2) + 0.025 * math.sin(i * 2.3 + j)) for i in range(n)])
    k.loft(rows, "loam", caps=False, closed=False)
    for x, q in ((-4.4, -1), (-2.1, 1), (1.2, -1), (3.8, 1), (5.2, -1), (-5.3, 1)):
        blades(k, rng, x, q * 1.3, 0.0, rng.choice(("turf", "turf_l")), 5, 0.34, 0.5)


def Bed_Cabbages(s, rng):
    k = s("Body")
    bed(k, rng)
    for i in range(6):
        cabbage(k, rng, (-4.3 + i * 1.72, rng.uniform(-0.08, 0.08), 0.8), rng.uniform(0.62, 0.7), 7)


def Bed_Carrots(s, rng):
    k = s("Body")
    bed(k, rng)
    for i in range(10):
        x, y = -4.6 + i * 1.02 + rng.uniform(-0.06, 0.06), 0.42 * (-1) ** i
        k.lathe([(0.0, 0.7), (0.17, 0.75), (0.2, 0.9), (0.13, 1.0), (0.0, 1.0)], 8, "carrot", at=(x, y, 0), caps=False)
        for q in range(7):                                         # feathery tops
            a = TAU * q / 7 + rng.uniform(-0.2, 0.2)
            out = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((x, y, 0.96)) + out * 0.05
            h, sp = rng.uniform(0.75, 1.0), rng.uniform(0.25, 0.42)
            stem = [p, p + UP * h * 0.55 + out * sp * 0.35, p + UP * h + out * sp]
            k.tube(stem, [0.028, 0.022, 0.012], "stem", 3, caps=False)
            for t in (0.5, 0.78, 1.0):
                c = p.lerp(stem[2], t) + UP * 0.05
                for e in (-1, 1):
                    side = Vector((-out.y, out.x, 0)) * e
                    leaf(k, c, (out * 0.4 + UP).normalized(), (side + out * 0.5 + UP * 0.3).normalized(), 0.24, 0.11, rng.choice(("lf_b", "lf_c")), 0.3)


def Bed_Lettuce(s, rng):
    k = s("Body")
    bed(k, rng)
    for i in range(6):
        c = Vector((-4.4 + i * 1.76, rng.uniform(-0.08, 0.08), 0.82))
        for ring, (n, rad, h, key) in enumerate(((6, 0.7, 0.46, "let_a"), (5, 0.48, 0.72, "let_a"), (4, 0.22, 0.8, "let_b"))):
            for j in range(n):
                a = TAU * j / n + ring * 0.45 + i
                out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
                rows = []
                for t, w in ((0.0, 0.1), (0.5, 0.34), (0.86, 0.44), (1.0, 0.32)):
                    p = c + out * rad * t + UP * h * (t ** 0.7)
                    ruffle = 0.055 * t * t
                    rows.append([p + side * w * q / 2 + UP * ruffle * (-1) ** q - out * 0.03 * abs(q) for q in (-2, -1, 0, 1, 2)])
                lay = D.soft_layer(k)
                for s_ in (1, -1):
                    v = [[k.bm.verts.new(q - out * 0.012 * s_) for q in row] for row in rows]
                    for row in v:
                        for q in row:
                            q[lay] = ((UP - out * 0.7) * s_ + UP * 0.6).normalized() if s_ > 0 else (out * 0.9 - UP * 0.1).normalized()
                    for x, y in zip(v, v[1:]):
                        for e in range(4):
                            k.bm.faces.new((x[e], x[e + 1], y[e + 1], y[e])).material_index = k.mi(key)


def Bed_Pumpkins(s, rng):
    k = s("Body")
    bed(k, rng)
    vine = [(-5.0 + i * 1.0, 0.5 * math.sin(i * 1.4), 0.93) for i in range(11)]
    k.tube(D.curve(vine, 40), 0.05, "vine", 5)
    for i, (x, r) in enumerate(((-4.1, 0.72), (-1.5, 0.86), (1.3, 0.7), (3.9, 0.82))):
        pumpkin(k, rng, (x, (-0.12, 0.12)[i % 2], 0.82), r)
    for i in range(17):
        x = -4.9 + i * 0.61
        q = -1 if i % 2 else 1
        a = rng.uniform(-0.7, 0.7)
        p = Vector((x, q * rng.uniform(0.35, 0.6), 0.9))
        top = p + Vector((0, q * 0.12, rng.uniform(0.3, 0.55)))
        k.tube([p, top], 0.03, "stem", 4, caps=False)
        leaf(k, top, Vector((0, -0.2, 1)).normalized(), Vector((math.sin(a), q * 0.8, -0.1)), 0.78, 0.74, rng.choice(("lf_a", "lf_b", "lf_b")), 0.05, 0.12)
    for x, y in ((-2.8, -0.6), (0.1, 0.55), (2.7, -0.55)):
        bloom(k, (x, y, 1.22), (0, -0.3, 1), 0.3, "marigold", "lily_heart", 5, 0.5)


def _stepping(seed):
    def build(s, rng):
        rng.seed(seed)
        k = s("Body")
        pts = [(math.cos(TAU * i / 9) * rng.uniform(0.86, 1.0), math.sin(TAU * i / 9) * rng.uniform(0.84, 1.0)) for i in range(9)]
        slab(k, rounded(pts, 0.25), 0.0, 0.22, "step", 0.06, 0.02)
        for a in (0.7, 2.9, 4.6):
            a += seed
            blades(k, rng, 0.92 * math.cos(a), 0.92 * math.sin(a), 0.0, rng.choice(("turf", "turf_l")), 5, 0.3, 0.4)
    return build


def Mulch(s, rng):
    """The dug-over ring round a young tree."""
    k = s("Body")
    n = 18
    rows = [[(r * math.cos(TAU * i / n) * (1 + 0.05 * math.sin(i * 2.6)), r * math.sin(TAU * i / n) * (1 + 0.05 * math.cos(i * 3.1)), z) for i in range(n)] for r, z in ((1.24, 0.0), (1.06, 0.16), (0.8, 0.2), (0.3, 0.14))]
    k.loft(rows, "loam")
    for i in range(13):
        a = TAU * i / 13 + rng.uniform(-0.1, 0.1)
        blades(k, rng, 1.14 * math.cos(a), 1.14 * math.sin(a), 0.02, rng.choice(("turf", "turf_l", "moss")), 5, 0.32, 0.5)
    for a in (0.5, 2.7, 4.9):
        G.stalk(k, rng, 0.98 * math.cos(a), 0.98 * math.sin(a), 0.1, 0.5, "daisy", "daisy", 0.18, 0.05)


def CafeTable(s, rng):
    k = s("Body")
    k.lathe([(0.0, 2.46), (1.44, 2.46), (1.52, 2.52), (1.52, 2.62), (1.46, 2.68), (0.0, 2.68)], 26, "board_a", caps=False)
    k.lathe([(1.5, 2.48), (1.56, 2.5), (1.56, 2.6), (1.5, 2.62)], 26, "iron", closed=True)
    k.lathe([(0.12, 0.3), (0.17, 0.5), (0.1, 0.8), (0.1, 2.0), (0.2, 2.3), (0.4, 2.46)], 10, "iron", caps=False)
    for i in range(3):
        a = TAU * i / 3 + 0.5
        c = Vector((math.cos(a), math.sin(a), 0))
        k.tube([UP * 0.5, c * 0.45 + UP * 0.42, c * 0.8 + UP * 0.08, c * 0.98 + UP * 0.07], 0.07, "iron", 6)
    for i in range(3):                                             # stools
        a = TAU * i / 3 - math.pi / 2
        x, y = 2.45 * math.cos(a), 2.45 * math.sin(a)
        k.lathe([(0.0, 1.66), (0.58, 1.66), (0.66, 1.72), (0.66, 1.8), (0.58, 1.86), (0.0, 1.86)], 16, "board_c", at=(x, y, 0), caps=False)
        for j in range(4):
            b = TAU * j / 4 + math.pi / 4 + a
            k.tube([(x + 0.36 * math.cos(b), y + 0.36 * math.sin(b), 1.68), (x + 0.58 * math.cos(b), y + 0.58 * math.sin(b), 0.0)], 0.055, "iron", 5)
        k.lathe([(0.47, 0.72), (0.51, 0.74), (0.51, 0.8), (0.47, 0.82)], 12, "iron", at=(x, y, 0), closed=True)
    v = Vector((0.62, -0.3, 2.68))                                 # a little vase, two cups
    k.lathe([(0.0, 0.0), (0.13, 0.0), (0.19, 0.14), (0.1, 0.32), (0.13, 0.38), (0.0, 0.34)], 10, "glaze_b", at=v, caps=False)
    for i, key in enumerate(("rose_p", "daisy", "tulip_y")):
        a = TAU * i / 3
        c = v + Vector((0.16 * math.cos(a), 0.16 * math.sin(a), 0.68 + 0.05 * i))
        k.tube([v + UP * 0.34, c], 0.02, "stem", 4, caps=False)
        bloom(k, c, (math.cos(a) * 0.5, math.sin(a) * 0.5 - 0.3, 1), 0.17, key, "lily_heart", 6)
    for x, y in ((-0.75, -0.42), (-0.1, 0.85)):
        k.lathe([(0.0, 0.0), (0.24, 0.02), (0.27, 0.05), (0.0, 0.05)], 12, "glaze_c", at=(x, y, 2.68), caps=False)
        k.lathe([(0.08, 0.05), (0.14, 0.14), (0.15, 0.25), (0.12, 0.25), (0.11, 0.2), (0.0, 0.19)], 10, "glaze_c", at=(x, y, 2.68), caps=False)
    k.tube([(0, 0, 2.6), (0, 0, 7.9)], 0.1, "board_c", 8)


def _umbrella(key):
    def build(s, rng):
        k = s("Umbrella")
        n, seg = 8, 3
        def rib(a, r, sag=0.0):
            return Vector((r * math.cos(a), r * math.sin(a), 1.62 - 0.36 * r + 0.028 * r * r - sag))
        for i in range(n):
            cloth = key if i % 2 else "umb_cream"
            lay = D.soft_layer(k)
            for s_, off in ((1, 0.0), (-1, 0.05)):
                rows = []
                for r in (0.12, 1.1, 2.2, 3.15):
                    rows.append([rib(TAU * (i + j / seg) / n, r * (1 - 0.035 * math.sin(math.pi * j / seg)), 0.05 * r * math.sin(math.pi * j / seg) + off) for j in range(seg + 1)])
                drop = [p - UP * (0.34 + 0.14 * math.sin(math.pi * j / seg)) for j, p in enumerate(rows[-1])]
                rows.append(drop)
                v = [[k.bm.verts.new(p) for p in row] for row in rows]
                for q, row in enumerate(v):
                    for x in row:
                        o = Vector((x.co.x, x.co.y, 0)).normalized()
                        x[lay] = ((UP + o * 0.45) if q < 4 else o).normalized() * s_
                for x, y in zip(v, v[1:]):
                    for j in range(seg):
                        k.bm.faces.new((x[j], x[j + 1], y[j + 1], y[j])).material_index = k.mi(cloth)
            a = TAU * i / n
            k.tube([rib(a, 0.1, 0.1), rib(a, 1.6, 0.1), rib(a, 3.1, 0.1)], 0.03, "board_c", 4, caps=False)
        k.lathe([(0.14, 1.52), (0.2, 1.6), (0.1, 1.74), (0.15, 1.86), (0.0, 2.02)], 10, "brass_l", caps=False)
    return build


FARM = {f.__name__: f for f in (HayBaleRound, HayBaleSquare, Crate_Apples, Crate_Carrots, Crate_Cabbages, Crate_Pumpkins, Crate_Potatoes, Crate_Corn, Barrel, MilkChurn, WaterTrough, Wheelbarrow,
                                WateringCan, OrchardLadder, SignPost, SignArrow, RailPost, Rail)}
FARM.update({"Mailbox_" + n: _mailbox("mail_" + n.lower()) for n in ("Blue", "Green", "Red", "Yellow", "Lilac")})
GREEN = {f.__name__: f for f in (FlowerBox, Bed_Cabbages, Bed_Carrots, Bed_Lettuce, Bed_Pumpkins, Mulch, CafeTable)}
GREEN.update({
    "Pot_Rose": potted("pot", "pot_d", "glaze", "rose_p"), "Pot_Marigold": potted("glaze_b", "glaze_bd", "glaze_c", "marigold", petals=8),
    "Pot_Tulip": potted("glaze_c", "pot_d", "mail_red", "rose_r", kind="tulip"), "Pot_Daisy": potted("pot", "pot_d", "glaze_c", "daisy", petals=8),
    "SteppingStone_A": _stepping(3), "SteppingStone_B": _stepping(11),
})
GREEN.update({"CafeUmbrella_" + n: _umbrella("umb_" + n.lower()) for n in ("Pink", "Green", "Blue", "Butter")})

SIZES = dict(HayBaleRound=(3.2, 3.3, 3.2), HayBaleSquare=(3.3, 3.3, 2.6), Barrel=(2.2, 2.2, 3), MilkChurn=(1.4, 1.4, 3), WaterTrough=(4.7, 2.3, 1.8), Wheelbarrow=(2.4, 5.2, 2.9), WateringCan=(2.1, 1.2, 1.6),
             OrchardLadder=(2, 2.3, 6.6), SignPost=(1.9, 1.9, 7.8), SignArrow=(5.5, 0.3, 1.0), RailPost=(1.2, 1.2, 3.2), Rail=(5.6, 0.5, 0.5), FlowerBox=(5.3, 2.4, 2.3), Mulch=(2.9, 2.9, 0.9),
             CafeTable=(6.4, 6.4, 8), SteppingStone_A=(2.3, 2.3, 0.6), SteppingStone_B=(2.3, 2.3, 0.6))
SIZES.update({n: (3, 2.4, 2.6) for n in FARM if n.startswith("Crate_")})
SIZES.update({n: (1.6, 2.2, 5) for n in FARM if n.startswith("Mailbox_")})
SIZES.update({n: (1.7, 1.7, 2.6) for n in GREEN if n.startswith("Pot_")})
SIZES.update({n: (11.4, 3, 2.6) for n in GREEN if n.startswith("Bed_")})
SIZES.update({n: (6.5, 6.5, 2.1) for n in GREEN if n.startswith("CafeUmbrella_")})
WEIGHT = dict(SignPost=0.8, Barrel=0.9, WaterTrough=0.8, Wheelbarrow=1.1, WateringCan=1.2, OrchardLadder=0.7, SignArrow=0.9, Rail=0.9, HayBaleSquare=0.8,
              Mulch=0.8, SteppingStone_A=1.1, SteppingStone_B=1.1, CafeTable=0.9)
WEIGHT.update({n: 0.8 for n in FARM if n.startswith("Mailbox_")})
WEIGHT.update({n: 1.3 for n in GREEN if n.startswith("Pot_")})
WEIGHT.update({n: 0.7 for n in GREEN if n.startswith(("Bed_", "CafeUmbrella_"))})

PACK = D.Pack("Village", {"village_farm": FARM, "village_green": GREEN}, SIZES, {}, {"Water": (150, 214, 220)}, WEIGHT, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def previews(pack):
    r = math.radians
    D.scene((1800, 1000))
    pack.load({"HayBaleRound": (-9.6, 1.6, r(-24)), "HayBaleSquare": (-5.6, 1.6, r(-15)), "Crate_Apples": (-9.4, -4.2, r(-10)), "Crate_Carrots": (-6.1, -4.4, r(6)), "Crate_Cabbages": (-2.9, -4.2, r(-6)),
               "Crate_Pumpkins": (0.3, -4.4, r(6)), "Crate_Potatoes": (3.5, -4.2, r(-8)), "Crate_Corn": (6.7, -4.4, r(7)), "Barrel": [(-2.0, 1.4, 0), (0.4, 2.2, 0.8)], "MilkChurn": [(2.4, 1.2, 0), (3.9, 1.9, 0.5)],
               "Wheelbarrow": (10.4, -3.2, r(-50)), "WaterTrough": (7.6, 1.6, r(-8)), "WateringCan": (9.2, -6.6, r(-15)), "OrchardLadder": (12.4, 3.0, r(-20))})
    D.shot("village_farm", (0.8, -31, 12.5), (0.8, -1.0, 1.9), 41)
    D.scene((1800, 1000))
    pack.load({"Pot_Rose": (-9.6, -5, 0), "Pot_Marigold": (-7.6, -5.3, 0.5), "Pot_Tulip": (-5.6, -5, 0), "Pot_Daisy": (-3.6, -5.3, 0.3), "FlowerBox": (0.6, -5, r(-6)), "SteppingStone_A": [(4.9, -5.4, 0), (7.4, -4.3, 1)],
               "SteppingStone_B": [(6.1, -4.7, 0.4), (8.7, -5.1, 2)], "CafeTable": [(-9.4, 2.4, 0.4), (-2.4, 3.6, 0.9)], "CafeUmbrella_Pink": (-9.4, 2.4, 0, 6.0), "CafeUmbrella_Blue": (-2.4, 3.6, 0.3, 6.0),
               "Mailbox_Blue": (2.4, 0.6, r(-25)), "Mailbox_Red": (4.4, 0.8, r(-25)), "Mailbox_Yellow": (6.4, 0.6, r(-25)), "SignPost": (11.6, 0.6, 0), "SignArrow": [(14.0, 0.2, 0, 6.1), (9.2, 0.2, math.pi, 4.95)],
               "RailPost": [(x, 7, 0) for x in (2.0, 7.5, 13.0, 18.5)], "Rail": [(x, 7, 0, z) for x in (4.75, 10.25, 15.75) for z in (1.2, 2.4)]})
    D.shot("village_green", (1, -31, 12.5), (1, -0.4, 3.0), 41)
    D.scene((1800, 1000))
    pack.load({"Bed_Cabbages": (-6.2, -3.4, 0), "Bed_Carrots": (6.2, -3.4, 0), "Bed_Lettuce": (-6.2, 1.8, 0), "Bed_Pumpkins": (6.2, 1.8, 0)})
    D.shot("village_beds", (0, -26, 13.5), (0, -1.2, 0.6), 38)


if __name__ == "__main__":
    PACK.main(previews)
