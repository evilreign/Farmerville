"""The fur and hair the animals of zones 4 to 9 give, and a new Rabbit Fur, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_fur.py              # bake, export, check, preview
    python assets/blender/animal_items_fur.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsFur.glb and assets/textures/animal_items_fur.png. A pack like animal_items.py,
whose export it uses. All of it is shed or brushed-out hair, and each item has a shape of its own, because the
inventory shows them side by side at about 110 pixels. Good_RabbitHair takes the place of the one in
FarmPack_Goods, which looked too much like the Buffalo Hair.
"""
import math
import os
import random
import sys

import bpy  # noqa: I001  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU = math.tau
GOLDEN = math.pi * (3 - math.sqrt(5))
sol, curve, ball = A.sol, A.curve, A.ball
UP = Vector((0, 0, 1))


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def hair(N, c0, c1):
    """Fine streaks along each lock, dark at the root and light at the tip. The locks carry the "hair" attribute."""
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "hair"
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(at.outputs["Vector"], sp.inputs[0])
    across, along, lock = sp.outputs
    n = N.vnoise(N.combine(N.math("MULTIPLY", across, 2.1), N.math("MULTIPLY", along, 0.5), N.math("MULTIPLY", lock, 37.0)), 1.6, 2.0, 0.6)
    tone = N.math("ADD", N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 2.6), N.math("MULTIPLY", along, 0.7)),
                  N.math("MULTIPLY", N.math("SUBTRACT", lock, 0.5), 0.35))
    return N.mix(N.math("ADD", tone, 0.15, clamp=True), SA.srgb(c0), SA.srgb(c1))


def skin_at(N):
    """Where each lock lies on the smooth shape under it, so that a pattern runs unbroken over loose locks."""
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "skin"
    return at.outputs["Vector"]


def k_hair(N, c0, c1):
    return hair(N, c0, c1)


def k_spotted(N, c0, c1, spots=()):
    """Round spots of c1 on c0, each (x, y, z, radius)."""
    skin = skin_at(N)
    wob = N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(skin, 5.0, 1.0), 0.5), 0.12)
    far = 1.0
    for x, y, z, r in spots:
        n = N.new("ShaderNodeVectorMath", operation="DISTANCE")
        N.link(skin, n.inputs[0])
        n.inputs[1].default_value = (x, y, z)
        far = N.math("MINIMUM", far, N.math("SUBTRACT", n.outputs["Value"], r))
    return N.mix(N.maprange(N.math("ADD", far, wob), -0.012, 0.012), hair(N, *c1), hair(N, *c0))


def k_striped(N, c0, c1, gap=0.42):
    """A tiger's stripes: wavy bands across the X axis that swell, thin out and break."""
    skin = skin_at(N)
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(skin, sp.inputs[0])
    x = N.math("ADD", sp.outputs[0], N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(skin, 1.3, 1.0), 0.5), 0.6))
    wave = N.math("SINE", N.math("MULTIPLY", x, TAU / gap))
    fat = N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(skin, 1.9, 0.5), 0.5), 1.3)
    return N.mix(N.maprange(N.math("ADD", wave, fat), 0.2, 0.3), hair(N, *c0), hair(N, *c1))


B.KINDS.update(hair=k_hair, spotted=k_spotted, striped=k_striped)
PAINTS = {
    "koala": ("hair", dict(c0=(112, 118, 136), c1=(184, 190, 206))),
    "koala_l": ("hair", dict(c0=(146, 152, 170), c1=(212, 218, 232))),
    "koala_w": ("hair", dict(c0=(226, 222, 226), c1=(255, 254, 252))),
    "gum": sol((84, 150, 116), (134, 194, 148)),
    "gum_l": sol((136, 190, 136), (184, 222, 162)),
    "stem": sol((150, 96, 70), (188, 128, 92)),
    "lemur_k": ("hair", dict(c0=(14, 13, 18), c1=(48, 45, 56))),
    "lemur_w": ("hair", dict(c0=(222, 220, 226), c1=(255, 255, 252))),
    "amber": sol((232, 132, 30), (255, 178, 64)),
    "macaque": ("hair", dict(c0=(140, 92, 52), c1=(214, 164, 106))),
    "macaque_l": ("hair", dict(c0=(198, 150, 96), c1=(252, 222, 172))),
    "tub": sol((206, 146, 86), (238, 188, 126), 3),
    "tub_d": sol((178, 118, 66), (212, 154, 96), 3),
    "copper": sol((166, 84, 50), (214, 124, 76)),
    "towel": sol((240, 244, 248), (255, 255, 255)),
    "towel_b": sol((78, 140, 190), (112, 176, 220)),
    "gorilla": ("hair", dict(c0=(16, 16, 21), c1=(66, 64, 76))),
    "gorilla_d": ("hair", dict(c0=(10, 10, 14), c1=(40, 38, 47))),
    "silver": ("hair", dict(c0=(140, 146, 162), c1=(238, 241, 248))),
    "vine": sol((80, 128, 48), (122, 172, 70)),
    "leafy": sol((92, 164, 58), (150, 212, 88)),
    "tiger_in": ("hair", dict(c0=(240, 212, 170), c1=(255, 248, 230))),
    "seam": sol((176, 104, 54), (206, 134, 78), 3),
    "cord": sol((122, 34, 40), (164, 54, 54)),
    "bristle": ("hair", dict(c0=(98, 46, 28), c1=(190, 106, 66))),
    "bristle_d": ("hair", dict(c0=(48, 26, 20), c1=(108, 60, 42))),
    "bristle_l": ("hair", dict(c0=(176, 104, 62), c1=(242, 184, 130))),
    "handle": sol((150, 50, 38), (196, 78, 56), 2),
    "handle_l": sol((232, 186, 122), (250, 216, 160), 2),
    "baboon": ("hair", dict(c0=(92, 84, 42), c1=(164, 150, 86))),
    "baboon_d": ("hair", dict(c0=(52, 50, 26), c1=(112, 106, 62))),
    "baboon_l": ("hair", dict(c0=(196, 146, 52), c1=(255, 222, 126))),
    "stick": sol((124, 80, 50), (166, 114, 74), 3),
    "zebra_w": ("hair", dict(c0=(230, 226, 220), c1=(255, 254, 250))),
    "zebra_k": ("hair", dict(c0=(10, 9, 13), c1=(42, 38, 48))),
    "teal": sol((24, 128, 134), (54, 172, 170)),
    "hyena_m": ("hair", dict(c0=(36, 24, 20), c1=(88, 62, 48))),
    "rope": sol((196, 156, 98), (232, 198, 140), 4),
    "giraffe": ("hair", dict(c0=(34, 20, 16), c1=(92, 58, 42))),
    "giraffe_l": ("hair", dict(c0=(78, 46, 30), c1=(156, 106, 70))),
    "cream": sol((244, 222, 176), (255, 240, 206)),
    "patch_g": sol((168, 96, 44), (200, 126, 64)),
    "thong": sol((44, 34, 34), (72, 56, 52)),
    "lion": ("hair", dict(c0=(182, 86, 24), c1=(248, 158, 66))),
    "lion_l": ("hair", dict(c0=(236, 154, 54), c1=(255, 222, 132))),
    "lion_d": ("hair", dict(c0=(64, 28, 16), c1=(140, 72, 40))),
    "puff": ("hair", dict(c0=(232, 222, 218), c1=(255, 254, 251))),
    "puff_d": ("hair", dict(c0=(208, 190, 186), c1=(244, 234, 228))),
}
# Painted by where they are on the model; pattern() fills in the rest.
PATTERNS = {
    "cheetah": ("spotted", dict(c0=((226, 152, 52), (255, 214, 122)), c1=((20, 13, 13), (52, 38, 36)))),
    "hyena": ("spotted", dict(c0=((170, 128, 82), (234, 200, 152)), c1=((34, 22, 19), (74, 52, 44)))),
    "tiger": ("striped", dict(c0=((222, 98, 16), (255, 160, 62)), c1=((14, 10, 13), (46, 36, 40)))),
}
B.PAINTS.update(PAINTS)
B.PAINTS.update(PATTERNS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in [*PAINTS, *PATTERNS]})
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06, edge_r=0.03) for key in [*PATTERNS, *[key for key, paint in PAINTS.items() if paint[0] == "hair"]]})


def pattern(k, key, skin, **params):
    """Fit a pattern to the finished model. `skin(p)` is the point of the smooth shape that p lies over."""
    layer = k.bm.verts.layers.float_vector.new("skin")
    slot = k.mi(key)
    for f in k.bm.faces:
        if f.material_index == slot:
            for v in f.verts:
                v[layer] = skin(v.co)
    B.PAINTS[key] = (PATTERNS[key][0], dict(PATTERNS[key][1], **params))


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

BACK = 1000.0
LOCKS = []  # the front's width, the back's width and the length of every lock, by the number its faces carry
SHAPE = ((0, 0.55), (0.3, 1.0), (0.62, 0.8), (1, 0.05))


def blade(k, pts, w, nrm, key, thick=0.24, shape=SHAPE, sides=3):
    """A lock of hair along `pts` (evenly spread over shape's 0..1), its flat side facing `nrm`. With 3 sides its back is flat."""
    pts, nrm = [Vector(p) for p in pts], Vector(nrm)
    n, rings, marks = len(pts) - 1, [], []
    k.locks = getattr(k, "locks", 0) + 1
    lock = (k.locks * 0.618034) % 1
    for i, p in enumerate(pts):
        t = i / n
        for (t0, f0), (t1, f1) in zip(shape, shape[1:]):
            if t <= t1 + 1e-6:
                f = f0 + (f1 - f0) * (t - t0) / (t1 - t0)
                break
        d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(nrm)
        side = (side if side.length > 1e-3 else d.orthogonal()).normalized() * w * f
        out = side.cross(d).normalized() * w * f * thick
        turns = [TAU * j / sides for j in range(sides)] if sides > 3 else [0, math.pi / 2, math.pi]
        rings.append([p + side * math.cos(a) + out * math.sin(a) for a in turns])
        marks += [(math.cos(a), t, lock) for a in turns]
    layer = k.bm.verts.layers.float_vector.get("hair") or k.bm.verts.layers.float_vector.new("hair")
    ids = k.bm.faces.layers.int.get("lock") or k.bm.faces.layers.int.new("lock")
    uvs = k.bm.loops.layers.uv.get("UVMap") or k.bm.loops.layers.uv.new("UVMap")
    vs = k.loft(rings, key)
    for v, mark in zip(vs, marks):
        v[layer] = mark
    # Its place in the texture, in studs for now: a strip as long as the lock, a flat back beside it (at BACK).
    long = [0.0]
    for a, b in zip(pts, pts[1:]):
        long.append(long[-1] + (b - a).length)
    wide = 2 * w if sides == 3 else TAU * w * 0.7
    LOCKS.append((wide, 0.5 * w if sides == 3 else 0.0, long[-1]))
    for i in range(n):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            u0, u1 = (BACK, BACK + 0.5 * w) if sides == 3 and j == 2 else (wide * j / min(sides, 2 if sides == 3 else sides), wide * (j + 1) / min(sides, 2 if sides == 3 else sides))
            at = {vs[a]: (u0, long[i]), vs[b]: (u1, long[i]), vs[b + sides]: (u1, long[i + 1]), vs[a + sides]: (u0, long[i + 1])}
            f = k.bm.faces.get(list(at))
            f[ids] = len(LOCKS)
            for loop in f.loops:
                loop[uvs].uv = at[loop.vert]
    for end, v in ((vs[:sides], 0.0), (vs[-sides:], long[-1])):  # both ends take the colour next to them
        f = k.bm.faces.get(end)
        f[ids] = len(LOCKS)
        for loop in f.loops:
            loop[uvs].uv = (wide / 2, v)


def tuft(k, at, nrm, flow, length, w, lift, key, thick=0.24, curl=0.0, shape=SHAPE):
    """A lock rooted at `at` on a surface facing `nrm`, combed along `flow`, its tip standing `lift` off it."""
    at, nrm = Vector(at), Vector(nrm).normalized()
    flow = Vector(flow)
    flow = (flow - nrm * flow.dot(nrm)).normalized()
    side = nrm.cross(flow)
    pts = [at - nrm * w * 0.5 - flow * length * 0.12, at + flow * length * 0.24 + nrm * lift * 0.55,
           at + flow * length * 0.62 + nrm * lift * 0.9 + side * curl * 0.4, at + flow * length + nrm * lift + side * curl]
    blade(k, pts, w, nrm, key, thick, shape)


def fluff(k, rng, at, r, keys, count, length, w, lift, flow=None, squash=(1, 1, 1), keep=None, curl=0.09, shape=SHAPE):
    """A ball covered in locks. `flow(d)` combs the one that points in direction d; `keys` is a list or a function of d."""
    at, sq = Vector(at), Vector(squash)
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        if keep and not keep(d):
            continue
        comb = flow(d) if flow else Vector((-d.y, d.x, 0)) * 0.6 - UP
        comb = comb + Vector([rng.uniform(-0.3, 0.3) for _ in range(3)])
        key = keys(d) if callable(keys) else keys[i % len(keys)]
        tuft(k, at + Vector([a * b * r for a, b in zip(d, sq)]), d, comb, length * rng.uniform(0.8, 1.2), w * rng.uniform(0.85, 1.15), lift * rng.uniform(0.7, 1.3), key,
             curl=rng.uniform(-curl, curl), shape=shape)


def leaf(k, base, tip, w, nrm, key):
    base, tip, nrm = Vector(base), Vector(tip), Vector(nrm).normalized()
    pts = [base.lerp(tip, t) + nrm * 0.12 * math.sin(math.pi * t) for t in (0, 0.2, 0.45, 0.72, 1)]
    blade(k, pts, w, nrm, key, 0.22, ((0, 0.12), (0.2, 0.75), (0.45, 1.0), (0.72, 0.72), (1, 0.05)))


def wrap(k, at, r, h, key, sides=18, turns=1, ry=1.0):
    """Bands round a vertical bundle."""
    x, y, z = at
    for i in range(turns):
        a = h / turns
        M = Matrix.Translation((x, y, z + a * i)) @ Matrix.Diagonal((1, ry, 1, 1))
        k.lathe([(r * 0.7, 0), (r * 0.95, 0.01), (r * 1.06, a * 0.5), (r * 0.95, a - 0.01), (r * 0.7, a)], sides, key, closed=True, M=M)


# ---------------------------------------------------------------------------
# Zone 1: rabbit, zone 4: koala and lemur
# ---------------------------------------------------------------------------

def rabbit_hair(k, rng):
    """Two soft white pompoms on a pink ribbon, whose loops stand up like a rabbit's ears."""
    knot = Vector((0, -0.05, 1.62))
    for at, r in (((-0.54, 0.05, 0.72), 0.56), ((0.58, -0.14, 0.56), 0.44)):
        ball(k, r * 1.02, at, "puff_d", 16, 10)
        n = 290 if r > 0.5 else 190
        fluff(k, rng, at, r, ["puff", "puff", "puff", "puff_d"], n, 0.36, 0.088, 0.1, flow=lambda d: Vector((-d.z, 0.4, d.x)), shape=((0, 0.6), (0.4, 1.0), (0.72, 0.8), (1, 0.2)))
        top = Vector(at) + Vector((0, 0, r * 0.9))
        k.tube(curve([knot, knot.lerp(top, 0.5) + Vector((0.1 if at[0] < 0 else -0.1, 0, 0.12)), top], 5), 0.06, "ribbon", 7)
    for s in (-1, 1):  # the ears
        loop = curve([knot, knot + Vector((s * 0.12, -0.03, 0.55)), knot + Vector((s * 0.3, 0, 1.12)), knot + Vector((s * 0.58, 0.03, 1.22)),
                      knot + Vector((s * 0.6, 0.03, 0.75)), knot + Vector((s * 0.3, 0, 0.22)), knot], 4)
        k.tube(loop, 0.095, "ribbon", 8)
        k.tube(curve([knot, knot + Vector((s * 0.22, -0.16, -0.22)), knot + Vector((s * 0.26, -0.14, -0.62))], 4), [0.08] * 8 + [0.05], "ribbon", 7)
    ball(k, 0.17, knot + Vector((0, -0.05, 0)), "ribbon", 12, 8)


def koala_fur(k, rng):
    """A fat grey puff with two smaller ones on top, like a koala's ears, and a sprig of eucalyptus."""
    ball(k, 0.8, (0, 0, 0.92), "koala", 18, 12)
    fluff(k, rng, (0, 0, 0.92), 0.8, ["koala", "koala", "koala_l"], 320, 0.56, 0.1, 0.11)
    for s in (-1, 1):  # the ears: a grey fringe round a white middle
        at = Vector((s * 0.72, -0.05, 1.68))
        flat = (1, 0.42, 1)
        ball(k, 0.44, at, "koala_w", 16, 10, M=Matrix.Translation(at) @ Matrix.Diagonal((*flat, 1)))
        for row, (y, L, w) in enumerate(((0.1, 0.3, 0.15), (0.0, 0.26, 0.14), (-0.08, 0.2, 0.12))):
            for i in range(24):
                a = TAU * (i + 0.37 * row) / 24
                d = Vector((math.cos(a), 0, math.sin(a)))
                if d.dot(Vector((s * 0.6, 0, 0.8))) > -0.75:
                    tuft(k, at + d * 0.4 + Vector((0, y, 0)), (0, -1, 0), d, L * rng.uniform(0.85, 1.2), w, 0.03, "koala_l" if (i + row) % 3 == 0 else "koala", curl=rng.uniform(-0.07, 0.07))
        for i in range(34):
            q, a = 0.36 * math.sqrt((i + 0.5) / 34), i * GOLDEN
            d = Vector((math.cos(a), 0, math.sin(a)))
            bulge = Vector((0, -0.42 * math.sqrt(0.44 ** 2 - q * q), 0))
            tuft(k, at + d * q + bulge, d * q * 0.8 + bulge, d + Vector((s * 0.5, 0, 0.7)), 0.22, 0.07, 0.03, "koala_w")
    stem = curve([(-0.72, -0.84, 0.42), (-0.3, -1.03, 0.62), (0.3, -1.05, 0.95), (0.84, -0.84, 1.4)], 5)
    k.tube(stem, [0.065 - 0.002 * i for i in range(len(stem))], "stem", 6)
    for i, (t, s, L) in enumerate(((3, 1, 0.62), (5, -1, 0.66), (8, 1, 0.7), (10, -1, 0.66), (13, 1, 0.56), (15, 0, 0.6), (13, -1, 0.5))):
        p = stem[t]
        d = Vector((0.55 + abs(1 - abs(s)) * 0.5, -0.12, 0.35)) + Vector((-0.6, -0.1, 0.95)) * s * 0.85
        leaf(k, p, p + d.normalized() * L, 0.2, (0, -1, 0.15), "gum" if i % 3 else "gum_l")


def lemur_fur(k, rng):
    """Brushed into a fluffy ring, banded black and white like the tail, with a tassel."""
    c, R, r = Vector((0, 0, 1.72)), 0.74, 0.27
    bands, per, round_ = 10, 4, 9
    for b in range(bands):
        key = "lemur_w" if b % 2 else "lemur_k"
        arc = []
        for j in range(5):
            a = TAU * (b + j / 4) / bands
            arc.append(c + Vector((math.cos(a), 0, math.sin(a))) * R)
        k.tube(arc, r, key, 10)
        for j in range(per):
            a = TAU * (b + (j + 0.1) / per) / bands
            out = Vector((math.cos(a), 0, math.sin(a)))
            along = Vector((-out.z, 0, out.x))
            for i in range(round_):
                f = TAU * (i + 0.5 * (j % 2)) / round_
                nrm = out * math.cos(f) + Vector((0, 1, 0)) * math.sin(f)
                tuft(k, c + out * R + nrm * r, nrm, along + nrm * 0.1, 0.44 * rng.uniform(0.85, 1.15), 0.105, 0.07 * rng.uniform(0.7, 1.3), key)
    wrap(k, (0, 0, 0.66), 0.21, 0.24, "amber", turns=2)
    k.tube(A.ring(0.34, (0, 0, 1.0), 18, Matrix.Rotation(math.pi / 2, 3, "Y")), 0.075, "amber", 7, closed=True)
    A.bow(k, (0, -0.4, 1.0), 0.36, "amber")
    for i in range(26):
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / 26)
        d = Vector((math.cos(a), math.sin(a), 0))
        blade(k, [d * 0.13 * q + UP * 0.76, d * 0.24 * q + UP * 0.5, d * 0.36 * q + UP * 0.26, d * 0.42 * q + UP * rng.uniform(0, 0.1)], 0.1, d,
              "lemur_w" if i % 3 == 0 else "lemur_k", 0.6)


# ---------------------------------------------------------------------------
# Zones 5 and 6: macaque, gorilla, tiger
# ---------------------------------------------------------------------------

def macaque_fur(k, rng):
    """Heaped in a wooden hot-spring tub, with a folded towel on top."""
    n = 16
    for i in range(n):  # staves; two stand up as handles
        a0, a1 = TAU * (i + 0.04) / n, TAU * (i + 0.96) / n
        tall = 1.32 if i in (0, n // 2) else 0.86

        def quad(z, r):
            return [(math.cos(a) * q, math.sin(a) * q, z) for a, q in ((a0, r), (a1, r), (a1, r - 0.13), (a0, r - 0.13))]
        k.loft([quad(0, 0.8), quad(0.4, 0.89), quad(0.86, 0.98)] + ([quad(tall, 1.02)] if tall > 1 else []), "tub" if i % 2 else "tub_d")
    k.lathe([(0, 0.05), (0.78, 0.05), (0.88, 0.7), (0, 0.75)], 20, "tub_d")
    for z, r in ((0.12, 0.835), (0.6, 0.94)):
        k.lathe([(r - 0.04, z), (r + 0.035, z), (r + 0.055, z + 0.12), (r - 0.02, z + 0.12)], 26, "copper", closed=True)
    at = (0, 0, 1.02)
    ball(k, 0.8, at, "macaque", 18, 12)
    fluff(k, rng, at, 0.8, lambda d: "macaque_l" if d.z > 0.55 or rng.random() < 0.3 else "macaque", 560, 0.5, 0.09, 0.12,
          flow=lambda d: Vector((-d.y, d.x, 0)) * 0.5 - UP, keep=lambda d: d.z > 0.02)
    M = Matrix.Translation((0.02, -0.06, 1.8)) @ Matrix.Rotation(math.radians(18), 4, "Z") @ Matrix.Rotation(math.radians(7), 4, "X")
    for j, (w, d) in enumerate(((0.92, 0.66), (0.88, 0.62), (0.85, 0.59))):
        k.box((w, d, 0.13), (0, 0.01 * j, 0.03 + 0.125 * j), "towel", 0.055, 2, M=M)
    for x in (-0.27, 0.27):
        k.box((0.09, 0.685, 0.4), (x, 0.01, 0.155), "towel_b", 0.05, 2, M=M)


def gorilla_hair(k, rng):
    """A heavy sheaf, thick and coarse, flaring both ways from a jungle vine, with a silver streak."""
    n = 74
    for i in range(n):
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / n)
        d = Vector((math.cos(a), math.sin(a) * 0.8, 0))
        lean = (a + 0.35) % TAU
        front = d.y < -0.05 and abs(d.x) < 0.42
        key = "silver" if front and q > 0.45 else ("gorilla_d" if i % 3 == 0 else "gorilla")
        tw = Vector((-d.y, d.x, 0)) * 0.12 * math.sin(lean * 3)
        hi, lo = (2.62 - 0.42 * q * q) * rng.uniform(0.93, 1.03), rng.uniform(0.0, 0.09)
        pts = curve([d * 0.8 * q + UP * lo, d * 0.5 * q + tw + UP * 0.5, d * 0.27 * q + UP * 1.0, d * 0.56 * q - tw + UP * 1.55, d * 0.98 * q + UP * (hi - 0.35), d * 1.2 * q + UP * hi], 2)
        m = len(pts) - 1
        blade(k, pts, 0.112, d, key, 0.7, [(j / m, max(0.08, min(1, 0.35 + 3.2 * j / m) * min(1, 3.0 * (1 - j / m)))) for j in range(m + 1)], 5)
    for j in range(3):
        k.tube([p + UP * 0.05 * math.sin(3 * i + j) for i, p in enumerate(A.ring(0.36, (0, 0, 0.88 + 0.12 * j), 18))], 0.07, "vine", 6, closed=True)
    k.tube(curve([(0.2, -0.36, 1.02), (0.5, -0.62, 1.0), (0.66, -0.66, 0.72), (0.86, -0.6, 0.62)], 4), 0.05, "vine", 6)
    for b, t in (((-0.05, -0.4, 1.05), (-0.62, -0.72, 1.3)), ((0.02, -0.42, 0.98), (0.44, -0.8, 1.42)), ((-0.05, -0.42, 0.95), (-0.42, -0.78, 0.6))):
        leaf(k, b, t, 0.2, (0, -1, 0.3), "leafy")


def tiger_fur(k, rng):
    """Brushed-out fur felted into a thick, striped roll, its cream side showing at the ends."""
    half, R, z0 = 1.12, 0.74, 0.8
    turns, thick = 2.6, 0.2

    def spiral(t):  # t = 0 in the middle, 1 at the loose end; returns the radius and the angle
        return 0.14 + (R - 0.14 - thick / 2) * t, TAU * turns * t - 2.2

    rows = 58
    inner, outer = [], []
    for i in range(rows + 1):
        r, a = spiral(i / rows)
        d = Vector((0, math.sin(a), -math.cos(a)))
        inner.append(d * (r - thick * 0.42))
        outer.append(d * (r + thick * 0.42))
    c = UP * z0
    rings = [[c + p + Vector((x, 0, 0)) for p, x in ((inner[i], -half), (inner[i], half), (outer[i], half), (outer[i], -half))] for i in range(rows + 1)]
    k.loft(rings, "tiger_in")
    for s in (-1, 1):  # the seam winding in to the middle
        seam = [c + outer[i] * 1.03 + Vector((s * (half - 0.01), 0, 0)) for i in range(2, rows - 20)]
        k.tube(seam, 0.045, "seam", 5)
    # the striped side: locks combed round the roll, over a smooth skin
    turn = [i for i in range(rows + 1) if i / rows > 1 - 1.02 / turns]
    for s in (-1, 1):  # nothing to see through
        k.lathe([(0, -0.02), (R - 0.12, -0.02), (R - 0.12, 0.02), (0, 0.02)], 20, "tiger_in", M=Matrix.Translation(c + Vector((s * (half - 0.05), 0, 0))) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.loft([[c + outer[i] * f + Vector((x, 0, 0)) for f, x in ((0.96, -half + 0.04), (0.96, half - 0.04), (1.06, half - 0.04), (1.06, -half + 0.04))] for i in turn], "tiger")
    around, across = 17, 20
    for i in range(around):
        for j in range(across):
            t = 1 - (1.0 / turns) * (i + 0.5 * (j % 2)) / around
            x = (2 * (j + 0.5) / across - 1) * (half - 0.03) + rng.uniform(-0.03, 0.03)
            turned, lift, lean = rng.uniform(0.6, 0.78), rng.uniform(0.05, 0.1), x * 0.12 + rng.uniform(-0.04, 0.04)
            pts = []
            for f, up in ((-0.12, -0.06), (0.3, 0.55), (0.65, 0.95), (1, 1)):  # bent round the roll
                r, a = spiral(t + f * turned / (TAU * turns))
                d = Vector((0, math.sin(a), -math.cos(a)))
                pts.append(c + d * (r + thick * 0.42 + up * lift) + Vector((x + lean * f, 0, 0)))
            blade(k, pts, 0.09, d, "tiger")
    for s in (-1, 1):  # fluffy ends
        for i in range(22):
            r, a = spiral(1 - (1.0 / turns) * i / 22)
            d = Vector((0, math.sin(a), -math.cos(a)))
            tuft(k, c + d * r + Vector((s * (half - 0.08), 0, 0)), d, (s, 0, 0), 0.24 * rng.uniform(0.8, 1.2), 0.1, 0.05, "tiger_in")
    for x in (-0.55, 0.55):
        cord = []
        for i in range(26):
            r, a = spiral(1 - (1.0 / turns) * i / 25)
            cord.append(c + Vector((x, math.sin(a) * (r + 0.2), -math.cos(a) * (r + 0.2))))
        k.tube(cord, 0.062, "cord", 6)
        A.bow(k, (x, -0.72, z0 + 0.36), 0.22, "cord")
    pattern(k, "tiger", lambda p: Vector((p.x, *(Vector((p.y, p.z - z0)).normalized() * R))), gap=0.44)


# ---------------------------------------------------------------------------
# Zone 7: warthog and baboon
# ---------------------------------------------------------------------------

def warthog_hair(k, rng):
    """Stiff bristles, already made up into a brush with a turned handle."""
    k.lathe([(0, 0), (0.3, 0), (0.4, 0.07), (0.4, 0.2), (0.27, 0.32), (0.2, 0.48), (0.24, 0.66), (0.35, 0.82), (0.37, 0.95), (0.3, 1.04), (0.3, 1.1)], 22, "handle")
    for z, r in ((0.1, 0.4), (0.84, 0.355)):
        k.lathe([(r - 0.04, z), (r + 0.03, z + 0.01), (r + 0.03, z + 0.07), (r - 0.04, z + 0.08)], 22, "handle_l", closed=True)
    k.lathe([(0.3, 1.06), (0.44, 1.08), (0.49, 1.2), (0.48, 1.38), (0.3, 1.39)], 22, "goldy")
    n = 120
    for i in range(n):
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / n)
        d = Vector((math.cos(a), math.sin(a), 0))
        top = (2.62 - 0.2 * q * q) * rng.uniform(0.95, 1.03)
        p0, p1 = d * 0.34 * q + UP * 1.25, d * 0.84 * q * rng.uniform(0.93, 1.07) + UP * top
        mid = p0.lerp(p1, 0.5) + UP * 0.06 - d * 0.03 * q
        base = "bristle_d" if i % 3 else "bristle"
        blade(k, [p0, mid], 0.062, d, base, 1, ((0, 0.9), (1, 1)), 5)
        blade(k, [mid - (p1 - p0) * 0.02, mid.lerp(p1, 0.6), p1], 0.066, d, "bristle_l" if i % 3 == 0 else "bristle", 1, ((0, 1), (0.5, 0.85), (1, 0.18)), 5)


def baboon_fur(k, rng):
    """Combed over a stick in three shaggy layers, like the cape on a baboon's shoulders."""
    z0 = 2.22
    k.tube(curve([(-1.2, 0, z0 - 0.03), (-0.5, 0, z0 + 0.04), (0.45, 0, z0 - 0.02), (1.2, 0, z0 + 0.05)], 4), [0.085, 0.1, 0.09, 0.085] * 3 + [0.08], "stick", 8)
    for s in (-1, 1):
        ball(k, 0.13, (s * 1.2, 0, z0 + s * 0.04), "stick", 8, 6)
        k.tube(curve([(s * 1.03, -0.02, z0 + 0.08), (s * 0.55, 0, z0 + 0.42), (0, 0, z0 + 0.64)], 4), 0.045, "twine", 6)
        k.tube(A.ring(0.12, (s * 1.03, 0, z0), 10, Matrix.Rotation(math.pi / 2, 3, "Y")), 0.05, "twine", 6, closed=True)
    ball(k, 0.09, (0, 0, z0 + 0.64), "twine", 8, 6)

    def low(x):  # the pointed lower edge
        return 0.06 + 0.8 * abs(x) ** 1.3
    # what the layers hang on
    xs = [-0.92 + 1.84 * i / 12 for i in range(13)]
    k.loft([[(x, -0.1, z0 + 0.06), (x, 0.1, z0 + 0.06), (x * 0.96, 0.13, low(x) + 0.42), (x * 0.96, -0.13, low(x) + 0.42)] for x in xs], "baboon_d")
    for side in (-1, 1):
        for key, tip, top, share, n, w, y in (("baboon_l", None, 0.62, 1.0, 16, 0.105, 0.11), ("baboon", None, 0.34, 0.74, 16, 0.11, 0.18), ("baboon_d", None, 0.0, 0.44, 15, 0.115, 0.25)):
            for row in range(2):
                for i in range(n):
                    x = (2 * (i + 0.5 * row + 0.25) / n - 1) * 0.98
                    if abs(x) > 1:
                        continue
                    span = z0 - low(x)
                    a = z0 + 0.1 - span * top * (0.86 if row else 1)
                    b = z0 - span * share * rng.uniform(0.84, 1.06) + 0.1 * row
                    yy = side * (y + 0.05 * row)
                    sway = rng.uniform(-0.07, 0.07)
                    start = Vector((x, side * 0.02 if top == 0 else yy * 0.6, a))
                    blade(k, [start, (x, yy + side * 0.03, a + (b - a) * 0.3), (x * 1.02 + sway, yy + side * 0.05, a + (b - a) * 0.66), (x * 1.04 - sway, yy + side * 0.02, b)],
                          w, (0, side, 0), key, 0.5, ((0, 0.6), (0.3, 1.0), (0.66, 0.95), (1, 0.06)))


# ---------------------------------------------------------------------------
# Zone 8: zebra and hyena
# ---------------------------------------------------------------------------

def zebra_hair(k, rng):
    """A zebra's mane stands up straight, so this is a stiff fan, striped black and white."""
    c = Vector((0, 0, 0.98))
    wedges, per = 9, 6
    a0, a1 = math.radians(168), math.radians(12)
    for w in range(wedges):
        key = "zebra_w" if w % 2 else "zebra_k"
        for i in range(per):
            for row in range(2):
                f = (w + (i + 0.5 + 0.25 * (row * 2 - 1)) / per) / wedges
                a = a0 + (a1 - a0) * f
                d = Vector((math.cos(a), 0, math.sin(a)))
                bump = math.sin(math.pi * (i + 0.5) / per)
                L = 1.2 + 0.2 * bump + rng.uniform(-0.03, 0.03)
                y = (-0.075 if row == 0 else 0.075) * (1 + 0.5 * bump)
                pts = [c + d * 0.1 + Vector((0, y * 0.6, 0)), c + d * L * 0.4 + Vector((0, y, 0)), c + d * L * 0.8 + Vector((0, y * 1.2, 0)), c + d * L + Vector((0, y * 0.6, 0))]
                blade(k, pts, 0.088, (0, 1, 0), key, 0.95, ((0, 0.42), (0.4, 0.75), (0.8, 1.0), (1, 0.2)), 4)
    k.lathe([(0, 0), (0.15, 0.0), (0.21, 0.07), (0.15, 0.17), (0.12, 0.24), (0.14, 0.7), (0.17, 0.86), (0, 0.9)], 16, "handle_l")
    for j in range(5):
        k.tube(A.ring(0.145, (0, 0, 0.32 + 0.1 * j), 14), 0.058, "teal", 6, closed=True)
    M = Matrix.Translation(c + Vector((0, 0, -0.02))) @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.lathe([(0, -0.24), (0.3, -0.24), (0.36, -0.17), (0.36, 0.17), (0.3, 0.24), (0, 0.24)], 20, "teal", M=M)
    k.lathe([(0, 0.2), (0.17, 0.22), (0.17, 0.27), (0.1, 0.31), (0, 0.31)], 16, "goldy", M=M)


def hyena_fur(k, rng):
    """Three scruffy, spotted clumps on a rope, with dark bristles of mane sticking out."""
    spots = []
    k.tube(curve([(0.02, 0, 0.2), (-0.04, 0, 1.0), (0.03, 0, 1.9), (0, 0, 2.56)], 4), 0.085, "rope", 7)
    k.tube(A.ring(0.2, (0, 0, 2.76), 16, Matrix.Rotation(math.pi / 2, 3, "X")), 0.065, "rope", 7, closed=True)
    ball(k, 0.12, (0, 0, 2.54), "rope", 10, 7)
    clumps = (((0.08, 0, 0.5), 0.55, 190, 0.5), ((-0.14, -0.02, 1.4), 0.44, 130, -0.5), ((0.08, 0, 2.1), 0.32, 80, 0.4))
    for at, r, n, lean in clumps:
        ball(k, r * 1.03, at, "hyena", 16, 10, M=Matrix.Translation(at) @ Matrix.Diagonal((1.12, 0.95, 0.8, 1)))
        fluff(k, rng, at, r, ["hyena"], n, 0.6 * r + 0.1, 0.035 + 0.13 * r, 0.035, flow=lambda d: Vector((d.x * 0.8 + lean * 0.6, d.y * 0.8, -0.8)), squash=(1.12, 0.95, 0.8))
        m = 8
        for i in range(m):  # spots all round, in two staggered rows
            a = TAU * i / m + at[2]
            z = (0.42 if i % 2 else -0.25) + rng.uniform(-0.08, 0.08)
            q = math.sqrt(1 - z * z)
            p = Vector(at) + Vector((math.cos(a) * q * 1.12, math.sin(a) * q * 0.95, z * 0.8)) * r
            spots.append((*p, 0.075 + 0.14 * r))
        for i in range(7):  # the mane
            a = math.pi / 2 - lean * 1.3 + (i - 3) * 0.17
            d = Vector((math.cos(a), rng.uniform(-0.25, 0.25), math.sin(a) * 0.85)).normalized()
            p = Vector(at) + d * r * 0.8
            L = rng.uniform(0.4, 0.58) * (0.7 + 0.6 * r)
            blade(k, [p, p + d * L * 0.4, p + d * L * 0.75 + Vector((lean * 0.12, 0, 0)), p + d * L + Vector((lean * 0.3, 0, 0))], 0.085, (0, 1, 0), "hyena_m", 0.7)
    def skin(p):
        at, r = min(clumps, key=lambda c: (p - Vector(c[0])).length / c[1])[:2]
        d = p - Vector(at)
        return Vector(at) + d * (r / max(1e-6, Vector((d.x / 1.12, d.y / 0.95, d.z / 0.8)).length))
    pattern(k, "hyena", skin, spots=spots)


# ---------------------------------------------------------------------------
# Zone 9: giraffe, cheetah, lion
# ---------------------------------------------------------------------------

def giraffe_hair(k, rng):
    """A long, strong braid with the tail's big dark tassel at its end."""
    line = curve([(-0.5, 0, 2.6), (-0.4, 0, 2.25), (0.12, 0, 1.85), (0.42, 0, 1.45), (0.3, 0, 1.1), (0.0, 0, 0.8)], 12)
    n = len(line) - 1

    def at(t):
        f = min(max(t, 0), 1) * n
        i = min(int(f), n - 1)
        d = (line[min(i + 2, n)] - line[max(i - 1, 0)]).normalized()
        return line[i].lerp(line[i + 1], f - i), Vector((d.z, 0, -d.x))
    steps = 54
    for s in range(3):
        for j in range(3):  # each strand is three thinner ones
            pts = []
            for i in range(steps + 1):
                t = 0.05 + 0.93 * i / steps
                p, side = at(t)
                f = TAU * (t * 3.6 + s / 3)
                spread = (j - 1) * 0.085
                slope = math.cos(f)
                pts.append(p + side * (math.sin(f) * 0.2 + spread * (1 - 0.55 * abs(slope))) + Vector((0, math.sin(2 * f) * 0.12 - 0.03 * (j == 1), 0)) + UP * spread * slope * 0.9)
            blade(k, pts, 0.088, (0, 1, 0), "giraffe_l" if j == 1 else "giraffe", 1, ((0, 1), (1, 1)), 5)
    # the cream band with a giraffe's patches, and the loop it hangs by
    p, side = at(0.03)
    k.tube(A.ring(0.2, p + UP * 0.2, 16, Matrix.Rotation(math.pi / 2, 3, "X")), 0.06, "leather", 7, closed=True)
    d = (at(0.12)[0] - p).normalized()
    M = Matrix.Translation(p - d * 0.02) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    k.lathe([(0, 0), (0.24, 0.0), (0.29, 0.05), (0.3, 0.34), (0.25, 0.39), (0, 0.39)], 18, "cream", M=M)
    for i in range(7):
        a, z = TAU * i / 7, 0.13 if i % 2 else 0.26
        q = M @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.285, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        k.lathe([(0, 0), (0.095, 0), (0.08, 0.03), (0, 0.035)], 6, "patch_g", M=q, rot=rng.uniform(0, 1))
    wrap(k, (0.02, 0, 0.72), 0.25, 0.28, "goldy", turns=2)
    for i in range(54):  # the tassel
        a, q = i * GOLDEN, math.sqrt((i + 0.5) / 54)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((0.02, 0, 0))
        w = Vector((-d.y, d.x, 0)) * rng.uniform(-0.1, 0.1)
        blade(k, [c + d * 0.17 * q + UP * 0.82, c + d * 0.42 * q + UP * 0.55, c + d * 0.56 * q + w + UP * 0.28, c + d * (0.62 * q) + w * 2 + UP * rng.uniform(0, 0.14) * (1 + q)],
              0.1, d, "giraffe_l" if i % 4 == 0 else "giraffe", 0.6)


def cheetah_fur(k, rng):
    """A sleek golden flame, swept to one side as if it were still running, covered in black spots."""
    line = curve([(0.12, 0, 0.42), (-0.2, 0, 0.95), (-0.2, 0, 1.5), (0.22, 0, 2.1), (1.1, 0, 2.62)], 8)
    n = len(line) - 1

    def radius(t):
        return 0.2 + 0.5 * math.sin(math.pi / 2 * min(1, t / 0.36)) if t < 0.36 else 0.7 * max(0.02, (1 - t) / 0.64) ** 0.95

    def at(t):
        f = min(max(t, 0), 1) * n
        i = min(int(f), n - 1)
        return line[i].lerp(line[i + 1], f - i), (line[i + 1] - line[i]).normalized()

    def skin(t, a):
        p, d = at(t)
        side = Vector((d.z, 0, -d.x))
        out = side * math.cos(a) + Vector((0, 0.82, 0)) * math.sin(a)
        return p + out * radius(t), out.normalized(), d
    k.loft([[skin(i / 18, TAU * j / 16)[0] for j in range(16)] for i in range(19)], "cheetah")
    rows, per = 17, 24
    for i in range(rows):
        t = 0.05 + 0.86 * i / rows
        m = max(6, round(per * min(1, radius(t) / 0.75)))
        for j in range(m):
            p, out, d = skin(t, TAU * (j + 0.5 * (i % 2)) / m)
            tuft(k, p, out, d, (0.2 + 0.36 * radius(t)) * rng.uniform(0.9, 1.15), 0.03 + 0.1 * radius(t), 0.05 * rng.uniform(0.6, 1.3), "cheetah", curl=rng.uniform(-0.05, 0.05))
    spots = []
    for i, t in enumerate((0.15, 0.27, 0.39, 0.51, 0.62, 0.73, 0.83, 0.92)):
        r = radius(t)
        m = max(3, round(TAU * r / 0.42))
        for j in range(m):
            p, _, _ = skin(t + rng.uniform(-0.012, 0.012), TAU * (j + 0.5 * (i % 2)) / m - 0.4)
            spots.append((*p, 0.07 + 0.09 * r))
    for i in range(16):
        a = TAU * i / 16
        d = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((0.12, 0, 0))
        blade(k, [c + d * 0.12 + UP * 0.5, c + d * 0.2 + UP * 0.34, c + d * 0.32 + UP * 0.17, c + d * 0.42 + UP * rng.uniform(0, 0.06)], 0.1, d, "cheetah", 0.6)
    wrap(k, (0.12, 0, 0.32), 0.24, 0.24, "thong", turns=2)
    for s in (-1, 1):
        end = Vector((0.12 + s * 0.24, -0.46, 0.1))
        k.tube(curve([(0.12, -0.25, 0.44), (0.12 + s * 0.16, -0.42, 0.34), end], 4), 0.04, "thong", 6)
        ball(k, 0.09, end, "amber", 10, 7)
    ball(k, 0.1, (0.12, -0.27, 0.44), "thong", 8, 6)
    def under(p):
        i = min(range(n + 1), key=lambda i: (line[i] - p).length)
        c, d = at(i / n)
        c = c + d * (p - c).dot(d)
        out = p - c
        return c + out * (radius(i / n) / max(1e-6, Vector((out.x, out.y / 0.82, out.z)).length))
    pattern(k, "cheetah", under, spots=spots)


def lion_hair(k, rng):
    """Locks of mane set all round like the lion wears them, with a king's crown in the middle."""
    c = Vector((0, 0, 1.58))
    for key, m, r0, L, w, y, turn in (("lion_d", 30, 0.3, 0.95, 0.16, 0.16, 0.0), ("lion_d", 26, 0.3, 0.9, 0.16, 0.06, 0.5), ("lion", 26, 0.28, 0.74, 0.15, -0.06, 0.2), ("lion_l", 20, 0.2, 0.52, 0.125, -0.2, 0.1)):
        for i in range(m):
            a = TAU * (i + turn) / m
            d = Vector((math.cos(a), 0, math.sin(a)))
            s = Vector((-d.z, 0, d.x))
            q = L * rng.uniform(0.9, 1.1)
            p = c + d * r0 + Vector((0, y, 0))
            blade(k, [p - d * 0.12, p + d * q * 0.3 - s * 0.07 - Vector((0, 0.09, 0)), p + d * q * 0.68 + s * 0.05 - Vector((0, 0.07, 0)), p + d * q + s * 0.25 + Vector((0, 0.05, 0))],
                  w, (0, 1, 0), key, 0.55, ((0, 0.7), (0.3, 1.0), (0.68, 0.72), (1, 0.05)))
    k.lathe([(0, -0.2), (0.55, -0.2), (0.6, 0.0), (0.4, 0.16), (0, 0.2)], 20, "lion_d", M=Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    M = Matrix.Translation(c + Vector((0, -0.24, 0))) @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.lathe([(0, 0), (0.4, 0), (0.45, 0.05), (0.42, 0.13), (0.36, 0.13), (0.34, 0.09), (0, 0.09)], 24, "goldy", M=M)
    k.lathe([(0, 0.05), (0.35, 0.05), (0.35, 0.11), (0, 0.12)], 24, "redfoil", M=M)
    crown = [(-0.22, -0.15), (0.22, -0.15), (0.27, 0.14), (0.12, 0.02), (0, 0.21), (-0.12, 0.02), (-0.27, 0.14)]
    at = c + Vector((0, -0.4, 0))
    k.loft([[at + Vector((x, y, z)) for x, z in crown] for y in (0.08, -0.02)], "goldy")
    for x, z in ((-0.27, 0.15), (0, 0.22), (0.27, 0.15)):
        ball(k, 0.05, at + Vector((x, 0.02, z)), "goldy", 8, 6)
    for s in (-1, 1):  # ribbon tails, notched at the ends
        side = Vector((1, 0, s * 0.28)).normalized()
        a, b = c + Vector((s * 0.12, 0.0, -0.4)), Vector((s * 0.42, 0.02, 0.0))
        front = [a - side * 0.17, a + side * 0.17, b + side * 0.19 + UP * (0.05 if s > 0 else 0.0), b + UP * 0.2, b - side * 0.19 + UP * (0.0 if s > 0 else 0.05)]
        k.loft([[p + Vector((0, y + 0.03 * s, 0)) for p in front] for y in (-0.03, 0.03)], "redfoil")


# ---------------------------------------------------------------------------
# The texture
# ---------------------------------------------------------------------------

def lay_out(o, size, gap=3):
    """Gives every lock a strip of the texture wide enough for its streaks, and the rest what is left above them."""
    me = o.data
    ids = np.zeros(len(me.polygons), int)
    me.attributes["lock"].data.foreach_get("value", ids)
    bpy.ops.object.mode_set(mode="OBJECT")
    kept = np.zeros(len(me.loops) * 2)
    me.uv_layers["UVMap"].uv.foreach_get("vector", kept)
    order = sorted(range(len(LOCKS)), key=lambda i: -LOCKS[i][2])

    def shelves(s):
        spots, x, y, row = {}, gap, gap, 0
        for i in order:
            front, back, long = LOCKS[i]
            w, h = (front + back) * s + gap * (2 if back else 1), long * s + gap
            if x + w > size:
                x, y, row = gap, y + row, 0
            spots[i + 1] = (x, y)
            x, row = x + w, max(row, h)
        return spots, y + row
    lo, hi = 1.0, 800.0
    for _ in range(24):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if shelves(s)[1] < size * 0.68 else (lo, s)
    spots, top = shelves(lo)
    # everything that is not hair
    me.polygons.foreach_set("select", ids == 0)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=4 / size, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.zeros(len(me.loops) * 2)
    me.uv_layers["UVMap"].uv.foreach_get("vector", uv)
    uv, kept = uv.reshape(-1, 2), kept.reshape(-1, 2)
    lock = np.repeat(ids, 3)  # the mesh is all triangles
    hairy = lock > 0
    uv[~hairy, 1] = (top + 2 * gap + uv[~hairy, 1] * (size - top - 3 * gap)) / size
    place = np.array([(0, 0)] + [spots[i + 1] for i in range(len(LOCKS))], float)
    front = np.array([0] + [f for f, _, _ in LOCKS])
    back = kept[:, 0] >= BACK / 2
    px = kept.copy()
    px[back, 0] -= BACK
    px *= lo
    px[back, 0] += front[lock[back]] * lo + gap
    uv[hairy] = (px + place[lock])[hairy] / size
    me.uv_layers["UVMap"].uv.foreach_set("vector", uv.ravel())
    print("%d locks at %.0f pixels a stud" % (len(LOCKS), lo))


def bake_object(o, name, size, others):
    """buildings.bake_object, but with the layout above."""
    B.select_only(o)
    lay_out(o, size)
    img = bpy.data.images.new(name, size, size, alpha=False)
    img.colorspace_settings.name = "sRGB"
    for m in o.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples = "CYCLES", "CPU", 4 if A.DRAFT else 10
    sc.render.threads_mode, sc.render.threads = "FIXED", 4
    sc.render.bake.margin, sc.render.bake.margin_type, sc.render.bake.use_clear = 6, "EXTEND", True
    bpy.ops.object.bake(type="EMIT")
    path = B.tex(name + ".png")
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)
    o.data.materials.clear()
    o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    o.data.materials.append(B.tex_material(name, path, alpha=False, rough=0.85))
    for extra in ("hair", "skin", "lock"):  # only the painting needed them
        o.data.attributes.remove(o.data.attributes[extra])


MODELS = {
    "Good_KoalaFur": koala_fur, "Good_LemurFur": lemur_fur, "Good_MacaqueFur": macaque_fur, "Good_GorillaHair": gorilla_hair, "Good_TigerFur": tiger_fur,
    "Good_WarthogHair": warthog_hair, "Good_BaboonFur": baboon_fur, "Good_ZebraHair": zebra_hair, "Good_HyenaFur": hyena_fur, "Good_GiraffeHair": giraffe_hair,
    "Good_CheetahFur": cheetah_fur, "Good_LionHair": lion_hair, "Good_RabbitHair": rabbit_hair,
}


def fitted(make):
    """No wider than 2.6 studs and no taller than 3."""
    def build(k, rng):
        make(k, rng)
        size = [max(v.co[i] for v in k.bm.verts) - min(v.co[i] for v in k.bm.verts) for i in (0, 2)]
        bmesh.ops.scale(k.bm, vec=[min(1, 2.6 / size[0], 3.0 / size[1])] * 3, verts=k.bm.verts[:])
    return build


def check_sizes():
    """All of them about 2.5 studs, so they sit in the hand alike."""
    SA.clear_scene()
    bpy.ops.import_scene.gltf(filepath=A.OUT)
    bad = []
    for name in MODELS:
        o = bpy.data.objects[name + "__Body"]
        tris = len(o.data.polygons)
        w, d, h = o.dimensions
        print("%-18s %.2f wide  %.2f deep  %.2f tall  %5d triangles" % (name, w, d, h, tris))
        if not (w <= 2.61 and d <= 2.4 and 1.5 <= h <= 3.01 and tris < 12000):
            bad.append(name)
    assert not bad, bad


def main():
    A.MODELS = {name: fitted(make) for name, make in MODELS.items()}
    B.bake_object = bake_object
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsFur.glb")
    A.TEXTURE = "animal_items_fur_draft" if A.DRAFT else "animal_items_fur"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_fur.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
