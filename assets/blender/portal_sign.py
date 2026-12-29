"""The signpost that points people to the world portal: a wooden arrow that says NEW ANIMALS, with a little portal on top and a pig
and a cow stepping out of it.

    python assets/blender/portal_sign.py                       # bake, export, check, previews
    python assets/blender/portal_sign.py --draft               # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Props/FarmPack_PortalSign.glb and assets/textures/portal_sign.png. How packs work is in decor_pack.py. It goes with the farms'
gates and borrows their stones, iron, roses and letters (plot_gate.py). One model, Prop_PortalSign:
  Post        the stones, the post and the roses. You bump into this one only.
  Arrow       points along +X. The game turns the model by where Arrow's middle is from Post's, so it doesn't matter how it was imported.
  Letters     the words, on both sides, so that it reads right from either side while the arrow keeps pointing the same way.
  Ring        the little portal's stones, and Animals: the pig looks out at the front, the cow at the back.
  Eyes, Pupils                         the animals', without a texture, so they stay sharp.
  SwirlBack, SwirlArms1, SwirlArms2    without a texture. src/server/World/PortalSign.luau makes them glow and turns the arms.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import plot_gate as G
from decor_pack import TAU, sol
from village_props import wood

T, R = Matrix.Translation, Matrix.Rotation

ARROW_Z = 7.75                                                     # middle of the arrow
ARROW_Y = 0.86                                                     # middle of each of its two boards, either side of the post
HALF = 0.62                                                        # of the post
CAP_Z = 10.2
RING_Z = 12.55                                                     # middle of the little portal
R_IN, R_OUT = 1.72, 2.4
# the arrow's cream face in x and z, going round to the left
SHAPE = [(-4.05, -1.62), (4.75, -1.62), (4.75, -2.5), (7.95, 0.0), (4.75, 2.5), (4.75, 1.62), (-4.05, 1.62), (-3.4, 0.0)]

D.B.PAINTS.update({
    "ps_red": sol((170, 46, 32), (190, 60, 40), 0.8), "ps_ink": sol((92, 44, 24), (104, 52, 30), 0.8),
    "ps_face": wood((246, 208, 158), (255, 228, 186), "h", 1.62, (204, 180, 140), 0.55),
    "ps_ring_a": sol((150, 148, 178), (188, 186, 208), 0.8), "ps_ring_b": sol((168, 164, 188), (206, 202, 216), 0.8), "ps_ring_d": sol((104, 102, 134), (132, 130, 160), 0.8),
    "ps_gem": sol((86, 186, 250), (150, 226, 255), 0.8),
    "ps_pig": sol((246, 164, 172), (255, 192, 194), 0.9), "ps_pig_d": sol((230, 128, 144), (244, 152, 162), 0.9), "ps_nose": sol((156, 72, 90), (170, 84, 100), 0.9),
    "ps_cow": sol((246, 238, 226), (255, 250, 242), 0.9), "ps_cow_b": sol((132, 80, 52), (160, 102, 66), 0.9), "ps_muz": sol((244, 176, 170), (255, 200, 190), 0.9),
    "ps_horn": sol((222, 200, 160), (246, 230, 194), 0.9), "ps_hoof": sol((74, 58, 60), (98, 78, 76), 0.9),
})


for _k in ("ps_red", "ps_ink"):                                       # clean, without worn edges
    D.B.FINISH[_k] = dict(ao_dist=0.2, ao_amt=0.12, edge_amt=0.0, top=0.0)


def grown(poly, d):
    """The outline moved out by d, corners kept sharp."""
    out = []
    n = len(poly)
    for i, p in enumerate(poly):
        a, b = Vector(poly[i - 1]), Vector(poly[(i + 1) % n])
        p = Vector(p)
        u, v = (p - a).normalized(), (b - p).normalized()
        n1, n2 = Vector((u.y, -u.x)), Vector((v.y, -v.x))
        m = (n1 + n2) / (1 + n1.dot(n2))
        out.append(tuple(p + m * d))
    return out


def at_height(poly):
    return [(x, z + ARROW_Z) for x, z in poly]


def ring_of(k, poly, r0, r1, y0, y1, key, soft=0.05):
    """A frame that follows the outline from r0 to r1 outside it, standing out from y0 to y1, its front edges taken off."""
    rows = []
    for d, y in ((r1, y0), (r1, y1 + soft), (r1 - soft, y1), (r0 + soft, y1), (r0, y1 + soft), (r0, y0)):
        rows.append([(x, y, z) for x, z in at_height(grown(poly, d))])
    k.loft(rows, key, caps=False)


def arrow(s):
    k = s("Arrow")
    def board(turn):
        # the back one is the same board seen from the other side, so it is mirrored and not turned: both point along +X
        side = -1 if turn == 0 else 1
        y = lambda v: side * (ARROW_Y + v)
        k.prism(at_height(grown(SHAPE, 0.42)), y(-0.2), y(0.08), "gate_d", "Y", 0.04)
        k.prism(at_height(grown(SHAPE, 0.05)), y(0.06), y(0.2), "ps_face", "Y", 0.0)
        rows = []
        for d, v in ((0.3, 0.05), (0.3, 0.29), (0.25, 0.34), (0.05, 0.34), (0.0, 0.29), (0.0, 0.15)):
            rows.append([(x, y(v), z) for x, z in at_height(grown(SHAPE, d))])
        k.loft(rows, "sign_rim", caps=False)
        M = T((0, 0, 0)) if side < 0 else R(math.pi, 4, "Z")
        for x, z in ((-3.65, 1.78), (-3.65, -1.78), (4.4, 1.78), (4.4, -1.78)):
            G.bolt(k, M @ T((x if side < 0 else -x, -ARROW_Y - 0.33, ARROW_Z + z)) @ G.FRONT, 0.12, "gate_shoe")
    board(0)
    board(1)
    # blocks that hold the two boards apart, and straps over the top edge
    for x in (-2.6, 3.9):
        for z in (-1.35, 1.35):
            k.box((0.5, 2 * ARROW_Y - 0.36, 0.42), (x, 0, ARROW_Z + z), "gate_d", 0.05)
    for x in (-1.5, 2.9):
        for z in (-1, 1):
            k.box((0.42, 2 * ARROW_Y + 0.84, 0.08), (x, 0, ARROW_Z + z * 2.08), "gate_iron", 0.02)
            for q in (-1, 1):
                k.box((0.42, 0.08, 0.5), (x, q * (ARROW_Y + 0.38), ARROW_Z + z * 1.87), "gate_iron", 0.02)


def words(s, lines=(("NEW", 1.12, 0.3, "ps_ink", 1.42, True), ("ANIMALS", 1.4, -1.36, "ps_red", 1.42))):
    """lines: (text, height, where it stands from the middle of the board, paint, middle in x, with flourishes)."""
    k = s("Letters")
    def line(text, height, z, key, middle, flourish=False):
        wide = sum(G.SHAPES[c]["w"] for c in text) * height
        put = [(c, middle - wide / 2 + sum(G.SHAPES[q]["w"] for q in text[:i]) * height) for i, c in enumerate(text)]
        if flourish:
            own = G.SHAPES["~"]["w"] * height * 0.8
            put += [("~", middle - wide / 2 - own - 0.16), ("~", middle + wide / 2 + 0.16)]
        for side in (0, math.pi):
            for c, x in put:
                f = height * (0.8 if c == "~" else 1.0)
                x0 = x if side == 0 else x - 2 * middle            # from behind, the middle of the board is on the other side
                rise = z + (height * 0.1 if c == "~" else 0)
                shape = G.SHAPES[c]["rings"]
                M = R(side, 4, "Z") @ T((x0, -ARROW_Y - 0.195, ARROW_Z + rise)) @ Matrix.Diagonal((f, 1.15, f, 1))
                start = len(k.bm.faces)
                D.moved(k, M, lambda kit: G.letter(kit, shape, (0, 0, 0)))
                k.bm.faces.ensure_lookup_table()
                idx = k.mi(key)
                for face in list(k.bm.faces)[start:]:
                    face.material_index = idx
    for args in lines:
        line(*args)


def post(s, rng):
    k = s("Post")
    G.footing(k, rng, 0.0)
    rings = []
    for z, h in ((1.55, 0.72), (2.2, 0.68), (5.0, 0.64), (8.0, HALF), (CAP_Z, HALF)):
        c = h * 0.72
        w = lambda: rng.uniform(-0.01, 0.01)
        rings.append([(a + w(), b + w(), z) for a, b in ((-c, -h), (c, -h), (h, -c), (h, c), (c, h), (-c, h), (-h, c), (-h, -c))])
    k.loft(rings, "gate_v")
    G.band(k, 0, 0, 2.1, 0.69, 0.32)
    G.both(lambda M: G.bolt(k, M @ T((0, -0.78, 2.1)) @ G.FRONT))
    k.box((1.95, 1.75, 0.24), (0, 0, CAP_Z), "gate_d", 0.06)
    G.climb(k, rng, 0.0, 1.45, 1.6, 5.7, 0.68, -2.3, 48, ((0.05, "rose_r", "gera", 0.46), (0.22, "rose_p", "rose_w", 0.42), (0.4, "rose_r", "gera", 0.42), (0.57, "rose_p", "rose_w", 0.4), (0.74, "rose_r", "gera", 0.38), (0.93, "rose_p", "rose_w", 0.34)))


def polar(r, a, y=0.0):
    return Vector((math.cos(a) * r, y, RING_Z + math.sin(a) * r))


def portal(s, rng):
    k = s("Ring")
    n = 12
    for i in range(n):
        a0, a1 = TAU * (i + 0.5) / n + 0.02, TAU * (i + 1.5) / n - 0.02
        if i == 2:
            continue                                               # the keystone's place
        deep = 0.62 if i % 2 else 0.56
        r1 = R_OUT + (0.04 if i % 2 else -0.05)
        prof = [polar(R_IN, a0 + (a1 - a0) * j / 3) for j in range(4)] + [polar(r1, a1 - (a1 - a0) * j / 3) for j in range(4)]
        k.prism([(p.x, p.z) for p in prof], -deep, deep, ("ps_ring_a", "ps_ring_b")[i % 2], "Y", 0.07, 2)
    # a dark lip behind the joints, and what it stands on
    for r0, r1, d in ((R_IN - 0.1, R_IN + 0.3, 0.44),):
        rows = [[polar(r, TAU * j / 36, y) for j in range(36)] for r, y in ((r0, -d), (r1, -d), (r1, d), (r0, d), (r0, -d))]
        k.loft(rows, "ps_ring_d", caps=False)
    k.prism([(-0.42, RING_Z + R_IN - 0.1), (0.42, RING_Z + R_IN - 0.1), (0.62, RING_Z + R_OUT + 0.2), (0, RING_Z + R_OUT + 0.42), (-0.62, RING_Z + R_OUT + 0.2)], -0.76, 0.76, "ps_ring_b", "Y", 0.08, 2)
    G.both(lambda M: k.lathe([(0.24, 0.0), (0.15, 0.13), (0.0, 0.17)], 4, "ps_gem", M=M @ T((0, -0.74, RING_Z + R_OUT - 0.18)) @ G.FRONT @ Matrix.Diagonal((0.85, 1.3, 1, 1)), caps=False))
    for x, w, h in ((0, 2.7, 0.2),):
        k.box((w, 1.6, h), (x, 0, CAP_Z + 0.2), "ps_ring_a", 0.06, 2)
    for q in (-1, 1):
        k.prism([(q * 0.35, CAP_Z + 0.28), (q * 1.28, CAP_Z + 0.28), (q * 1.42, CAP_Z + 0.62), (q * 0.75, CAP_Z + 0.42)], -0.58, 0.58, "ps_ring_b", "Y", 0.05)


def swirl(s):
    k = s("SwirlBack")
    k.lathe([(0.0, -0.07), (R_IN, -0.07), (R_IN, 0.07), (0.0, 0.07)], 40, "SwirlBack", M=T((0, 0, RING_Z)) @ R(math.pi / 2, 4, "X"), caps=False)
    for part, arms, width, thick, phase in (("SwirlArms1", 6, 0.62, 0.24, 0.0), ("SwirlArms2", 6, 0.24, 0.32, 0.16)):
        k = s(part)
        for arm in range(arms):
            rows = []
            for i in range(19):
                t = i / 18
                r = 0.3 * ((R_IN - 0.1) / 0.3) ** t
                a = phase + TAU * arm / arms + 2.6 * t
                w = max(0.012, width * (0.25 + 0.75 * t) * math.sin(math.pi * min(1.0, t * 0.92 + 0.08)) ** 0.7)
                b = thick * (0.6 + 0.4 * math.sin(math.pi * t)) / 2
                rows.append([polar(min(r + w, R_IN - 0.08), a), polar(r, a, -b), polar(max(r - w, 0.05), a), polar(r, a, b)])
            k.loft(rows, part)


def eye(s, M, at, r, out):
    """White, a big pupil and a glint, on a head that looks along -Y."""
    n = Vector(out).normalized()
    p = Vector(at) + n * r * 0.42
    q = p + n * r * 0.56 + Vector((r * 0.2, 0, r * 0.3))
    for part, where, size, tall in (("Eyes", at, r, 1.18), ("Pupils", p, r * 0.68, 1.18), ("Eyes", q, r * 0.2, 1.0)):
        D.moved(s(part), M, lambda k: D.ball(k, tuple(where), size, part, 12, 8, tall))


def ear(k, q, root, tip, wide, key, inner):
    """A flat, soft ear from root to tip."""
    a, b = Vector(root), Vector(tip)
    d = (b - a).normalized()
    side = d.cross(Vector((0, -1, 0))).normalized()
    front = side.cross(d).normalized()
    if front.y > 0:
        front = -front
    for lift, f, kk in ((0.0, 1.0, key), (0.055, 0.6, inner)):
        rows = []
        for t, w in ((0.0, 0.5), (0.3, 1.0), (0.65, 0.8), (0.9, 0.35), (1.0, 0.08)):
            c = a + (b - a) * (0.08 + t * 0.84 if f < 1 else t) + front * (lift + 0.1 * math.sin(math.pi * t))
            h = wide * w * f / 2
            rows.append([c - side * h, c - front * -0.05, c + side * h, c - front * 0.05])
        k.loft(rows, kk)


def paws(k, key, z):
    """Two front legs hanging over the stones."""
    for q in (-1, 1):
        k.tube([(q * 0.62, -0.05, z + 0.12), (q * 0.64, -0.5, z + 0.16), (q * 0.66, -0.78, z), (q * 0.66, -0.84, z - 0.26)], [0.2, 0.21, 0.2, 0.18], key, 9)
        k.tube([(q * 0.66, -0.84, z - 0.24), (q * 0.66, -0.85, z - 0.46)], [0.2, 0.225], "ps_hoof", 9)


def pig(k, eyes):
    k.tube([(0, 0.0, -0.95), (0, -0.12, -0.72), (0, -0.28, -0.42), (0, -0.42, -0.1), (0, -0.5, 0.1)], [0.86, 0.9, 0.86, 0.78, 0.6], "ps_pig", 16)   # neck and chest
    D.ball(k, (0, -0.62, 0.02), 0.86, "ps_pig", 16, 11, 0.93)
    k.lathe([(0.0, 0.0), (0.44, 0.0), (0.42, 0.3), (0.37, 0.37), (0.0, 0.38)], 14, "ps_pig_d", M=T((0, -1.3, -0.14)) @ G.FRONT @ Matrix.Diagonal((1.12, 0.86, 1, 1)), caps=False)
    for q in (-1, 1):
        D.ball(k, (q * 0.17, -1.67, -0.13), 0.075, "ps_nose", 8, 5, 1.5)
        eyes((q * 0.35, -1.23, 0.3), 0.2, (q * 0.12, -1, 0.0))
        ear(k, q, (q * 0.42, -0.62, 0.66), (q * 0.92, -1.0, 1.06), 0.72, "ps_pig", "ps_pig_d")
    k.tube([(-0.26, -1.32, -0.5), (-0.1, -1.38, -0.58), (0.1, -1.38, -0.58), (0.26, -1.32, -0.5)], 0.035, "ps_nose", 5)
    paws(k, "ps_pig", -1.62)


def cow(k, eyes):
    k.tube([(0, 0.0, -0.95), (0, -0.12, -0.72), (0, -0.28, -0.42), (0, -0.42, -0.1), (0, -0.5, 0.1)], [0.84, 0.86, 0.8, 0.7, 0.55], "ps_cow", 16)   # neck and chest
    D.ball(k, (0, -0.58, 0.12), 0.78, "ps_cow", 16, 11, 1.0)
    D.ball(k, (0.3, -0.64, 0.24), 0.6, "ps_cow_b", 14, 9, 1.05)
    D.ball(k, (0, -1.12, -0.24), 0.56, "ps_muz", 14, 9, 0.74)
    for q in (-1, 1):
        D.ball(k, (q * 0.22, -1.62, -0.16), 0.07, "ps_nose", 8, 5, 1.2)
        eyes((q * 0.35, -1.13, 0.34), 0.2, (q * 0.12, -1, 0.0))
        ear(k, q, (q * 0.6, -0.6, 0.42), (q * 1.26, -0.86, 0.3), 0.56, "ps_cow_b", "ps_muz")
        k.tube([(q * 0.38, -0.55, 0.74), (q * 0.6, -0.6, 0.96), (q * 0.62, -0.66, 1.22)], [0.14, 0.11, 0.04], "ps_horn", 8)
    k.tube([(-0.2, -1.6, -0.42), (0.0, -1.62, -0.47), (0.2, -1.6, -0.42)], 0.03, "ps_nose", 5)
    paws(k, "ps_cow", -1.62)


def PortalSign(s, rng):
    post(s, rng)
    arrow(s)
    words(s)
    portal(s, rng)
    swirl(s)
    for animal, turn in ((pig, 0), (cow, math.pi)):
        M = R(turn, 4, "Z") @ T((0, -0.02, RING_Z - 0.1))
        D.moved(s("Animals"), M, lambda k: animal(k, lambda *at: eye(s, M, *at)))


PLAIN = {"SwirlBack": (14, 44, 140), "SwirlArms1": (28, 104, 226), "SwirlArms2": (150, 224, 255), "Eyes": (255, 253, 248), "Pupils": (38, 28, 34)}
PACK = D.Pack("PortalSign", {"portal_sign": {"PortalSign": PortalSign}}, {"PortalSign": (17.4, 4.6, 15.6)}, {}, PLAIN,
              {"Arrow": 1.0, "Letters": 0.5, "Animals": 3.0}, more=1.0, prefix="Prop_", folder="Props", gap=5.0)


def previews(pack):
    r = math.radians
    D.scene((1500, 1300))
    pack.load({"PortalSign": (0, 0, 0)})
    D.shot("portal_sign_front", (1.5, -33, 6.4), (1.7, 0, 7.4), 50)
    D.scene((1500, 1100))
    pack.load({"PortalSign": [(-9.2, 0, 0), (9.2, 0, r(180))]})
    D.shot("portal_sign_top", (0, -50, 12.2), (0, 0, 10.4), 62)


if __name__ == "__main__":
    PACK.main(previews)
