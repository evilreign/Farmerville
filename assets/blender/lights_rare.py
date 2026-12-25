"""The grand half of Diana's Lights Crate: the caged lightning storm (its 1% rare), the crystal lamp, the aurora beacon and
the crate itself.

    python assets/blender/lights_rare.py                                    # bake, export, check, previews
    python assets/blender/lights_rare.py --draft --only deco_storm_cage     # one model, quickly
More options, the shapes and the rules: decor_pack.py and docs/CRATES.md. Writes assets/Decor/FarmPack_LightsRare.glb and two
textures (lights_storm.png, lights_grand.png). The clips are in assets/animation/decor_lights_rare.py, the lights and
particles in src/shared/Models/DecorFx/LightsRare.luau.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decor_pack as D  # noqa: E402
from decor_pack import TAU, ball, blades, circle, curve, fin, leaf, moved, path_at, pebble, rect, rounded, sector, sheet, slab  # noqa: E402

R, T = Matrix.Rotation, Matrix.Translation
UP = Vector((0, 0, 1))
rad = math.radians


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def k_cloud(N, low, mid, high, z0, z1):
    """Thundercloud: dark and violet below, moonlit on top, with soft smears of both."""
    n = N.vnoise(N.obj, 0.9, 3.0, 0.55)
    z = N.math("ADD", N.z, N.scaled(N.centred(n, 1.0, 0.0), 1.3))
    col = N.mix(N.maprange(z, z0, (z0 + z1) / 2), D.srgb(low), D.srgb(mid))
    col = N.mix(N.maprange(z, (z0 + z1) / 2, z1), col, D.srgb(high))
    return N.mix(N.maprange(N.nz, 0.15, 0.95, 0.0, 0.35), col, D.srgb(high))


def k_fade(N, c0, c1, z0, z1):
    """One colour turning into another on the way up."""
    n = N.vnoise(N.obj, 1.4, 2.0)
    z = N.math("ADD", N.z, N.scaled(N.centred(n, 1.0, 0.0), 0.25 * abs(z1 - z0)))
    return N.mix(N.maprange(z, z0, z1), D.srgb(c0), D.srgb(c1))


D.B.KINDS.update(cloud=k_cloud, fade=k_fade)
sol = D.sol
D.B.PAINTS.update({
    # storm
    "cloud": ("cloud", dict(low=(40, 36, 84), mid=(98, 98, 162), high=(206, 212, 240), z0=-1.3, z1=1.2)),
    "cloud_d": ("cloud", dict(low=(44, 42, 84), mid=(78, 76, 132), high=(140, 142, 196), z0=-0.7, z1=0.6)),
    "navy": sol((36, 52, 96), (58, 80, 134), 0.7), "navy_l": sol((62, 88, 146), (92, 122, 180), 0.7),
    "iron_d": sol((50, 52, 68), (78, 82, 102), 0.8), "ceramic": sol((226, 232, 238), (250, 252, 252), 0.8), "ceramic_b": sol((120, 168, 210), (164, 204, 234), 0.8),
    "grass_t": sol((96, 158, 66), (146, 202, 86), 1.6), "barn_r": ("planks", dict(c0=(188, 62, 50), c1=(214, 84, 66), w=0.13, mode="v", gap=(120, 34, 34), grain=0.4)),
    "barn_w": sol((240, 234, 220), (255, 252, 244), 1.0), "barn_roof": sol((84, 92, 122), (118, 128, 160), 1.2),
    "dial": sol((246, 238, 216), (255, 251, 238), 0.8), "dial_b": sol((86, 164, 216), (128, 196, 236), 1.0), "dial_y": sol((250, 196, 60), (255, 220, 110), 1.0), "dial_r": sol((214, 56, 52), (240, 92, 74), 1.0),
    "ink": sol((44, 40, 58), (66, 60, 82), 1.0), "hay_t": sol((230, 186, 84), (250, 216, 126), 2.0), "cow_w": sol((244, 240, 234), (255, 254, 250), 2.0), "cow_p": sol((244, 168, 166), (255, 196, 190), 2.0),
    "rb_1": sol((232, 70, 78), (250, 104, 100), 1.0), "rb_2": sol((250, 150, 54), (255, 178, 86), 1.0), "rb_3": sol((252, 214, 74), (255, 232, 122), 1.0),
    "rb_4": sol((96, 196, 104), (134, 220, 132), 1.0), "rb_5": sol((74, 156, 232), (116, 190, 250), 1.0), "rb_6": sol((150, 104, 220), (184, 142, 242), 1.0),
    # crystal lamp
    "marble": sol((222, 214, 214), (252, 248, 242), 0.55), "marble_w": sol((236, 230, 226), (255, 253, 248), 0.55), "marble_d": sol((190, 182, 192), (216, 208, 212), 0.55),
    "amber_d": sol((214, 118, 30), (240, 154, 50), 1.0), "amber_m": sol((246, 170, 62), (255, 200, 98), 1.0), "amber_l": sol((255, 216, 132), (255, 238, 184), 1.0),
    # aurora beacon
    "night_a": sol((54, 50, 86), (80, 76, 120), 0.6), "night_b": sol((66, 62, 102), (96, 92, 140), 0.6), "night_c": sol((44, 42, 74), (66, 62, 102), 0.6),
    "spire": ("fade", dict(c0=(44, 42, 78), c1=(120, 112, 176), z0=1.5, z1=13.5)), "spire_e": ("fade", dict(c0=(76, 72, 124), c1=(176, 168, 222), z0=1.5, z1=13.5)),
    "ice_c": sol((90, 214, 226), (160, 244, 244), 0.8), "ice_g": sol((92, 222, 172), (168, 250, 212), 0.8), "ice_v": sol((160, 118, 236), (204, 172, 255), 0.8), "ice_w": sol((214, 240, 252), (246, 254, 255), 0.8),
    # crate
    "mid_w": ("planks", dict(c0=(44, 62, 112), c1=(66, 88, 146), w=9.0, mode="h", gap=(26, 34, 66), grain=0.9)),
    "sky_n": sol((34, 44, 98), (54, 68, 132), 0.9), "sky_h": sol((24, 32, 70), (38, 50, 96), 0.9), "sky_h2": sol((50, 74, 112), (70, 98, 138), 0.9), "moon": sol((250, 232, 176), (255, 246, 214), 0.9),
    "velvet": sol((120, 34, 62), (156, 54, 82), 1.2), "straw": sol((222, 184, 104), (246, 214, 140), 2.2), "wax": sol((250, 236, 208), (255, 250, 236), 1.0),
})
for _k in ("cloud", "cloud_d"):
    D.B.FINISH[_k] = dict(ao_dist=0.7, ao_amt=0.6, edge_amt=0.0, top=0.05)
for _k in ("amber_d", "amber_m", "amber_l", "ice_c", "ice_g", "ice_v", "ice_w"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.25, edge_amt=0.55, top=0.1, edge_r=0.05)
for _k in ("rb_1", "rb_2", "rb_3", "rb_4", "rb_5", "rb_6", "dial", "dial_b", "dial_y", "dial_r"):
    D.B.FINISH[_k] = dict(ao_dist=0.2, ao_amt=0.3, edge_amt=0.1, top=0.0)
for _k in ("grass_t", "velvet", "hay_t", "straw"):
    D.B.FINISH[_k] = dict(ao_dist=0.4, ao_amt=0.6, edge_amt=0.0, top=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def octagon(k, prof, key, closed=False, caps=True):
    """A lathe with eight flat sides, one of them at the front. Radii go to the middle of a side."""
    return k.lathe([(r / math.cos(TAU / 16), z) for r, z in prof], 8, key, rot=TAU / 16, closed=closed, caps=caps)


def ring(k, r, z, thick, key, sides=48, high=None, M=None):
    """A hoop with rounded edges."""
    h, t = (high or thick) / 2, thick / 2
    k.lathe([(r - t, z - h * 0.5), (r - t * 0.5, z - h), (r + t * 0.5, z - h), (r + t, z - h * 0.5), (r + t, z + h * 0.5), (r + t * 0.5, z + h), (r - t * 0.5, z + h), (r - t, z + h * 0.5)],
            sides, key, closed=True, M=M)


def rivet(k, M, r=0.055, key="brass_l", sides=6):
    """A round head on whatever M's z looks away from."""
    k.lathe([(r, -0.01), (r * 0.82, r * 0.45), (0.0, r * 0.7)], sides, key, M=M, caps=False)


FRONT = R(math.pi / 2, 4, "X")                                      # x right, y up, z towards the viewer


def ribbon(k, pts, r, key, turns=0.0, sides=4, squash=1.0):
    """A bar along pts whose edges wind round it `turns` times. r is a number or a function of 0..1."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    rings, prev = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized() if prev is None else (prev - d * prev.dot(d)).normalized()
        prev = a
        b = d.cross(a)
        t = i / (n - 1)
        q = r(t) if callable(r) else r
        w = turns(t) if callable(turns) else turns * t
        rings.append([p + a * math.cos(TAU * (j / sides + w)) * q + b * math.sin(TAU * (j / sides + w)) * q * squash for j in range(sides)])
    k.loft(rings, key)


def jag(rng, a, b, n, amp):
    """A lightning-like way from a to b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    out = [a]
    turn = rng.uniform(0, TAU)
    for i in range(1, n):
        turn += rng.uniform(1.9, 3.6)
        s = amp * rng.uniform(0.55, 1.0) * min(1.0, 3 * (1 - i / n) + 0.35)
        out.append(a + (b - a) * ((i + rng.uniform(-0.18, 0.18)) / n) + (u * math.cos(turn) + v * math.sin(turn)) * s)
    return out + [b]


def bolt(k, rng, a, b, key, r=0.09, n=7, amp=0.3, forks=2, spread=1.2):
    """Lightning: a crooked stem that thins out, with forks."""
    pts = jag(rng, a, b, n, amp)
    k.tube(pts, [r * (1 - 0.6 * i / n) for i in range(n + 1)], key, 4)
    for f in range(forks):
        i = 1 + (f * (n - 2)) // max(forks, 1) + rng.randint(0, 1)
        p = pts[i]
        d = (pts[-1] - pts[0]).normalized()
        side = d.orthogonal().normalized()
        side = side @ R(rng.uniform(0, TAU), 3, d) if False else (R(rng.uniform(0, TAU), 3, d) @ side)
        q = p + d * spread * rng.uniform(0.6, 1.0) + side * spread * rng.uniform(0.5, 0.9)
        w = jag(rng, p, q, 4, amp * 0.5)
        k.tube(w, [r * 0.62 * (1 - 0.8 * j / 4) for j in range(5)], key, 4)


def flat_bolt(cx, cy, s):
    """The sign for lightning, as a polygon s high."""
    return [(cx + x * s, cy + y * s) for x, y in ((0.12, 0.5), (-0.3, -0.08), (-0.04, -0.06), (-0.16, -0.5), (0.3, 0.1), (0.05, 0.08), (0.26, 0.5))]


def plate(k, poly, M, key, thick, bevel=0.02):
    """A flat shape, any outline, standing on M's floor with its rim taken off."""
    a = D.area(poly)
    poly = poly if a > 0 else poly[::-1]
    n = len(poly)
    inner = []
    for i, p in enumerate(poly):
        p0, p1 = Vector(poly[i - 1]), Vector(poly[(i + 1) % n])
        p = Vector(p)
        d0, d1 = (p - p0).normalized(), (p1 - p).normalized()
        n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
        m = n0 + n1
        m = m / max(m.dot(n0), 0.35)
        inner.append(p + m * bevel)
    k.loft([[M @ Vector((x, y, z)) for x, y in q] for q, z in ((poly, 0.0), (poly, thick - bevel), (inner, thick))], key)


def puff(k, balls, key, voxel, tris, smooth=2, grow=0.0):
    """Balls melted into one cloud. A lot of smoothing gives the shape that shows in its creases."""
    src = D.B.Kit("puff")
    for (x, y, z), r, sq in balls:
        ball(src, (x, y, z), r, key, 20, 12, sq)
    me = bpy.data.meshes.new("puff")
    src.bm.to_mesh(me)
    src.bm.free()
    o = bpy.data.objects.new("puff", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("a", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    m = o.modifiers.new("b", "SMOOTH")
    m.factor, m.iterations = 0.5, smooth
    if grow:
        m = o.modifiers.new("d", "DISPLACE")
        m.mid_level, m.strength = 0.0, grow
    dg = bpy.context.evaluated_depsgraph_get()
    count = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).to_mesh().polygons)
    m = o.modifiers.new("c", "DECIMATE")
    m.ratio = min(1.0, tris / count)
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    done.materials.clear()
    idx = k.mi(key)
    for p in done.polygons:
        p.material_index = 0
    before = len(k.bm.faces)
    k.bm.from_mesh(done)
    for f in D.faces_of(k, before):
        f.material_index = idx
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(done)


def gem(k, at, r, h0, h1, keys, sides=6, turn=0.0, lean=None, waist=0.0, chip=0.0):
    """A pointed crystal: h0 below and h1 above `at`, its faces painted in turn."""
    M = T(at) @ (Vector((0, 0, 1)).rotation_difference(Vector(lean).normalized()).to_matrix().to_4x4() if lean else Matrix.Identity(4))
    ringp = lambda q, z: [M @ Vector((q * math.cos(turn + TAU * i / sides), q * math.sin(turn + TAU * i / sides), z)) for i in range(sides)]
    low = ringp(r * 0.8, -h0 * 0.5 + waist)
    top = ringp(r, h1 * 0.45)
    a, b = M @ Vector((0, 0, -h0)), M @ Vector((chip, 0, h1))
    vs = lambda ps: [k.bm.verts.new(p) for p in ps]
    for i in range(sides):
        j = (i + 1) % sides
        c = keys[i % len(keys)], keys[(i + 1) % len(keys)], keys[(i + 2) % len(keys)]
        for pts, key in (((a, low[j], low[i]), c[0]), ((low[i], low[j], top[j], top[i]), c[1]), ((top[i], top[j], b), c[2])):
            k.bm.faces.new(vs(pts)).material_index = k.mi(key)


# ---------------------------------------------------------------------------
# The caged lightning storm: 8 x 8 x 14
# ---------------------------------------------------------------------------
FLOOR = 2.62                                                       # the little farm's ground at the edge
CLOUD = (0.0, 0.0, 8.75)
DIAL = (0.0, -3.3, 1.32)
ROD = (0.1, 0.25, 5.06)                                            # the tip of the barn's lightning rod
CAGE = [(3.12, 2.8), (3.42, 4.0), (3.55, 5.6), (3.52, 7.4), (3.28, 9.0), (2.7, 10.4), (1.75, 11.35), (0.62, 11.75)]
RAINBOW = (0.0, 1.05, 2.75)
COILS = [(3.86 * math.cos(TAU * (i + 0.5) / 8), 3.86 * math.sin(TAU * (i + 0.5) / 8)) for i in range(8)]
LOCK = (0.92, -3.52, 5.52)
TREES = {"StormTreeA": (-1.75, -0.35, 2.72), "StormTreeB": (1.85, 0.3, 2.72)}


def ground(x, y):
    d = math.hypot(x, y)
    return FLOOR + 0.3 * max(0.0, 1 - (d / 2.9) ** 2) + 0.035 * math.sin(2.3 * x + 1) * math.cos(2.1 * y)


def cage_point(t, a):
    r, z = path_at([(p[0], 0, p[1]) for p in CAGE], t).xz
    return Vector((r * math.cos(a), r * math.sin(a), z))


def storm_base(k, rng):
    # a step of eight cut stones and their caps
    for i in range(8):
        M = R(i * TAU / 8, 4, "Z")
        w = 4.0 * math.tan(TAU / 16)
        x = -w + 0.02
        cut = [0.36, 0.33, 0.31]
        rng.shuffle(cut)
        for c in cut:
            x1 = x + (2 * w - 0.04) * c
            f = lambda x, y: x * (y / -4.0)
            poly = [(f(x, -4.0) + 0.02, -4.0), (f(x1, -4.0) - 0.02, -4.0), (f(x1, -2.9) - 0.02, -2.9), (f(x, -2.9) + 0.02, -2.9)]
            slab(k, [tuple((M @ Vector((p[0], p[1], 0)))[:2]) for p in poly], 0.0, rng.uniform(0.47, 0.5), rng.choice(("slab_a", "slab_b", "slab_c", "slab_c")), 0.07)
            x = x1
    octagon(k, [(3.2, 0.3), (3.42, 0.42), (3.42, 0.62), (3.3, 0.72), (3.12, 0.74)], "brass_m", caps=False)
    octagon(k, [(3.1, 0.4), (3.1, 2.3)], "iron_d", caps=False)
    octagon(k, [(3.12, 2.04), (3.3, 2.1), (3.4, 2.2), (3.4, 2.36), (3.32, 2.44), (3.05, 2.46)], "brass_l", caps=False)
    k.lathe([(3.3, 2.42), (3.36, 2.5), (3.36, 2.72), (3.28, 2.82), (3.0, 2.84), (2.9, 2.76), (2.9, 2.5)], 48, "crate_iron", caps=False)
    for i in range(24):
        a = TAU * (i + 0.5) / 24
        rivet(k, T((3.36 * math.cos(a), 3.36 * math.sin(a), 2.61)) @ R(a, 4, "Z") @ R(math.pi / 2, 4, "Y"), 0.06)
    for i in range(8):                                             # a panel on every side
        M = R(i * TAU / 8, 4, "Z")
        k.box((2.0, 0.1, 1.1), (0, -3.12, 1.38), "navy", 0.0, M=M)
        for s_ in (-1, 1):
            k.box((0.13, 0.18, 1.28), (s_ * 1.02, -3.14, 1.38), "crate_iron", 0.03, M=M)
            k.box((2.14, 0.18, 0.13), (0, -3.14, 1.38 + s_ * 0.6), "crate_iron", 0.03, M=M)
            for q in (-1, 1):
                rivet(k, M @ T((s_ * 1.02, -3.23, 1.38 + q * 0.6)) @ FRONT, 0.05)
        F = M @ T((0, -3.17, 1.38)) @ FRONT
        if i == 0:
            continue
        if i % 2:                                                  # vents
            for j in range(5):
                k.box((1.6, 0.16, 0.1), (0, 0, 0), "navy_l", 0.0, M=M @ T((0, -3.18, 1.0 + 0.19 * j)) @ R(rad(-32), 4, "X"))
        else:                                                      # the sign for high voltage
            k.lathe([(0.47, 0.0), (0.47, 0.06), (0.42, 0.1), (0.38, 0.1), (0.36, 0.05)], 20, "brass_l", M=F, caps=False)
            k.lathe([(0.355, 0.052), (0.0, 0.054)], 20, "ink", M=F, caps=False)
            plate(k, flat_bolt(0, 0, 0.62), F @ T((0, 0, 0.05)), "dial_y", 0.07, 0.014)


def storm_coils(k, rng):
    """Eight copper coils on porcelain, one at every corner."""
    for x, y in COILS:
        k.lathe([(0.3, 0.46), (0.3, 0.6), (0.24, 0.66)], 8, "crate_iron", at=(x * 0.985, y * 0.985, 0), caps=False)
        prof = [(0.12, 0.64)]
        for j in range(3):
            z = 0.68 + 0.14 * j
            prof += [(0.13, z), (0.24, z + 0.045), (0.2, z + 0.1)]
        k.lathe(prof, 10, "ceramic", at=(x * 0.985, y * 0.985, 0), caps=False)
        c = (x * 0.985, y * 0.985)
        k.cyl(0.12, 1.4, (c[0], c[1], 1.08), "iron_d", 8)
        prof = [(0.12, 1.12)]
        for j in range(7):                                         # windings
            prof += [(0.175, 1.16 + 0.165 * j), (0.265, 1.24 + 0.165 * j)]
        k.lathe(prof + [(0.12, 2.34)], 9, "copper", at=(*c, 0), caps=False)
        k.lathe([(0.11, 2.34), (0.22, 2.38), (0.22, 2.46), (0.09, 2.5), (0.075, 2.6)], 8, "brass_l", at=(*c, 0), caps=False)
        ball(k, (*c, 2.74), 0.17, "copper", 8, 5)


def storm_dial(k):
    F = T((0, -3.17, DIAL[2])) @ FRONT
    k.lathe([(0.78, 0.0), (0.78, 0.12), (0.72, 0.2), (0.62, 0.2), (0.58, 0.13), (0.58, 0.05)], 36, "brass_l", M=F, caps=False)
    k.lathe([(0.6, 0.06), (0.0, 0.061)], 36, "dial", M=F, caps=False)
    for q, key in enumerate(("dial_b", "dial_y", "dial_r")):       # fair, unsettled, storm
        a0, a1 = rad(195 - 70 * (q + 1)), rad(195 - 70 * q)
        poly = sector(0.4, 0.53, a0 + 0.02, a1 - 0.02, 8)
        v = [k.bm.verts.new(F @ Vector((x, y, 0.072))) for x, y in poly]
        k.bm.faces.new(v).material_index = k.mi(key)
    for i in range(13):
        a = rad(195 - 210 * i / 12)
        big = i % 3 == 0
        k.box((0.09 if big else 0.05, 0.018, 0.012), (0.35, 0, 0.075), "ink", 0.0, M=F @ R(a, 4, "Z"))
    plate(k, flat_bolt(0.0, -0.3, 0.3), F @ T((0, 0, 0.06)), "dial_r", 0.03, 0.006)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        rivet(k, F @ T((0.75 * math.cos(a), 0.75 * math.sin(a), 0.15)), 0.035, "crate_iron")


def storm_needle(k):
    M = T(DIAL) @ FRONT @ R(rad(62), 4, "Z")                       # points to fair weather
    plate(k, [(-0.035, -0.16), (0.035, -0.16), (0.022, 0.3), (0.06, 0.3), (0.0, 0.47), (-0.06, 0.3), (-0.022, 0.3)], M, "ink", 0.03, 0.006)
    k.lathe([(0.075, -0.05), (0.075, 0.04), (0.05, 0.065), (0.0, 0.07)], 12, "brass_l", M=M, caps=False)


def storm_cage(k, rng):
    n = 12
    z_of = lambda z: min((abs(cage_point(t / 200, 0).z - z), t / 200) for t in range(201))[1]
    for i in range(n):                                             # twisted bars, meeting under the crown
        a = TAU * (i + 0.5) / n
        pts = [cage_point(t / 30, a) for t in range(31)]
        turn = lambda t: 1.75 * min(max((t - 0.14) / 0.3, 0), 1) + 1.0 * min(max((t - 0.52) / 0.2, 0), 1)
        ribbon(k, pts, lambda t: 0.1 - 0.025 * t, "crate_iron", turn)
        for z in (3.3, 5.6, 8.35):                                 # brass knots
            p = cage_point(z_of(z), a)
            ball(k, p, 0.165 if z != 3.3 else 0.14, "brass_l", 7, 4, 0.8)
    for z, thick in ((5.6, 0.13), (8.35, 0.12)):
        ring(k, cage_point(z_of(z), 0).x, z, thick, "crate_iron", 36)
    for i in range(n):                                             # scrolls between the bars, at the foot and under the dome
        a = TAU * i / n
        half = TAU / n / 2
        for q in (-1, 1):
            def curl(z0, dz, size):
                out = []
                for j in range(10):
                    t = j / 9
                    s = t * t * TAU * 1.15
                    rr = size * (1 - 0.72 * t)
                    x = half * 0.92 - (0.9 - 0.9 * t) * 0.0 - (size - rr * math.cos(s)) / 3.4 * 1.0
                    z = z0 + dz * (0.62 * t if t < 0.5 else 0.31 + 0.1 * (t - 0.5)) + rr * math.sin(s) * (1 if dz > 0 else -1)
                    p = cage_point(z_of(z), a + q * x)
                    out.append(p)
                return out
            k.tube(curl(3.05, 0.7, 0.3), [0.055 - 0.02 * j / 9 for j in range(10)], "brass_m", 4)
            k.tube(curl(8.2, -0.7, 0.3), [0.055 - 0.02 * j / 9 for j in range(10)], "brass_m", 4)
    # the crown: collar, porcelain, a copper globe
    k.lathe([(0.0, 11.5), (0.5, 11.54), (0.78, 11.66), (0.84, 11.78), (0.74, 11.9), (0.5, 11.96), (0.42, 12.0)], 24, "brass_l", caps=False)
    for i in range(n):
        a = TAU * (i + 0.5) / n
        rivet(k, T((0.8 * math.cos(a), 0.8 * math.sin(a), 11.72)) @ R(a, 4, "Z") @ R(math.pi / 2, 4, "Y"), 0.055, "crate_iron")
    prof = [(0.26, 11.94)]
    for j in range(3):
        z, r = 11.98 + 0.17 * j, 0.5 - 0.07 * j
        prof += [(r * 0.55, z), (r, z + 0.035), (r, z + 0.085), (r * 0.55, z + 0.14)]
    k.lathe(prof, 20, "ceramic", caps=False)
    k.lathe([(0.2, 12.46), (0.24, 12.52), (0.1, 12.56)], 16, "brass_l", caps=False)
    ball(k, (0, 0, 12.76), 0.24, "copper", 16, 10)
    k.cyl(0.045, 0.32, (0, 0, 12.95), "crate_iron", 8)


def storm_vane(k):
    """A golden bolt on a pointer that looks where the wind goes."""
    M = T((0, 0, 13.3)) @ FRONT
    k.lathe([(0.075, -0.14), (0.1, -0.08), (0.1, 0.02), (0.06, 0.06)], 10, "brass_m", at=(0, 0, 13.3), caps=True)
    k.tube([(-0.95, 0, 13.3), (0.95, 0, 13.3)], 0.035, "brass_m", 6)
    for z in (0, -0.05):
        plate(k, [(0.85, -0.13), (1.25, 0.0), (0.85, 0.13)], M @ T((0, 0, z + (0 if z == 0 else 0))) @ (Matrix.Identity(4) if z == 0 else R(math.pi, 4, "X")), "brass_l", 0.045, 0.012)
        plate(k, [(-1.25, -0.16), (-0.8, -0.05), (-0.8, 0.05), (-1.25, 0.16), (-1.12, 0.0)], M @ (Matrix.Identity(4) if z == 0 else R(math.pi, 4, "X")), "brass_l", 0.045, 0.012)
        plate(k, flat_bolt(0, 0.34 if z == 0 else -0.34, 0.72), M @ (Matrix.Identity(4) if z == 0 else R(math.pi, 4, "X") @ Matrix.Scale(1, 4)), "dial_y", 0.06, 0.02) if z == 0 else None
    back = [(x, y) for x, y in flat_bolt(0, 0.34, 0.72)]
    plate(k, [(-x, y) for x, y in back], M @ R(math.pi, 4, "Y"), "dial_y", 0.06, 0.02)


def storm_lock(k):
    x, y, z = LOCK
    M = T((x, y - 0.12, z)) @ FRONT
    k.tube([M @ Vector((0.17 * math.cos(math.pi * i / 10), 0.12 * math.sin(math.pi * i / 10) + 0.0, 0)) for i in range(11)], 0.045, "crate_iron", 6)
    for q in (-1, 1):
        k.tube([M @ Vector((q * 0.17, 0.0, 0)), M @ Vector((q * 0.17, -0.3, 0))], 0.045, "crate_iron", 6)
    body = rounded(rect(-0.3, -0.76, 0.3, -0.24), 0.12)
    plate(k, body, M @ T((0, 0, -0.1)), "brass_l", 0.2, 0.04)
    k.lathe([(0.07, 0.0), (0.07, 0.02), (0.0, 0.02)], 10, "ink", M=M @ T((0, -0.45, 0.09)), caps=False)
    plate(k, [(-0.022, -0.6), (0.022, -0.6), (0.022, -0.46), (-0.022, -0.46)], M @ T((0, 0, 0.09)), "ink", 0.02, 0.004)


def storm_farm(s, rng):
    """What the storm rages over: a hill with a barn, a fence, two trees and a cow that doesn't mind."""
    k = s("Farm")
    n, m = 32, 7
    rows = [[k.bm.verts.new((2.96 * j / m * math.cos(TAU * i / n), 2.96 * j / m * math.sin(TAU * i / n), ground(2.96 * j / m * math.cos(TAU * i / n), 2.96 * j / m * math.sin(TAU * i / n)))) for i in range(n)] for j in range(1, m + 1)]
    mid = k.bm.verts.new((0, 0, ground(0, 0)))
    g = k.mi("grass_t")
    for i in range(n):
        j = (i + 1) % n
        k.bm.faces.new((mid, rows[0][i], rows[0][j])).material_index = g
        for a, b in zip(rows, rows[1:]):
            k.bm.faces.new((a[i], b[i], b[j], a[j])).material_index = g
    way = [(0.1, -0.75), (0.05, -1.3), (-0.3, -1.9), (-0.2, -2.7)]   # the path to the door
    left, right = [], []
    for i in range(13):
        p = path_at([(x, y, 0) for x, y in way], i / 12)
        w = 0.2 + 0.03 * math.sin(i * 1.7)
        for side, q in ((left, -1), (right, 1)):
            side.append(k.bm.verts.new((p.x + q * w, p.y, ground(p.x + q * w, p.y) + 0.018)))
    for i in range(12):
        k.bm.faces.new((left[i], left[i + 1], right[i + 1], right[i])).material_index = k.mi("sign_path")
    # the barn
    bx, by, bz = 0.1, 0.25, ground(0, 0) - 0.06
    B_ = T((bx, by, bz))
    w, d, h, r = 0.68, 0.8, 0.78, 0.62
    gambrel = [(-w, 0.0), (w, 0.0), (w, h), (w * 0.62, h + r * 0.66), (0, h + r), (-w * 0.62, h + r * 0.66), (-w, h)]
    k.loft([[B_ @ Vector((x, y, z)) for x, z in gambrel] for y in (-d, d)], "barn_r")
    out = [(-w - 0.1, h - 0.06), (-w * 0.66, h + r * 0.72), (0, h + r + 0.08), (w * 0.66, h + r * 0.72), (w + 0.1, h - 0.06)]
    for (x0, z0), (x1, z1) in zip(out, out[1:]):
        k.beam(B_ @ Vector((x0, 0, z0)), B_ @ Vector((x1, 0, z1)), 2 * d + 0.24, 0.07, (z0 - z1, 0, x1 - x0), "barn_roof", 0.015, ext=0.02)
    for y, q in ((-d, -1), (d, 1)):
        yy = y + q * 0.02
        for (x0, z0), (x1, z1) in zip(gambrel[1:], gambrel[2:] + gambrel[:1]):
            k.beam(B_ @ Vector((x0 * 0.96, yy, z0)), B_ @ Vector((x1 * 0.96, yy, z1)), 0.07, 0.05, (0, 1, 0), "barn_w", 0.01)
    for q in (-1, 1):                                              # double doors with crosses
        x = 0.17 * q
        k.box((0.33, 0.05, 0.56), (bx + x, by - d - 0.015, bz + 0.28), "barn_w", 0.01)
        k.box((0.25, 0.05, 0.48), (bx + x, by - d - 0.025, bz + 0.28), "barn_r", 0.0)
        for z0, z1 in ((0.06, 0.5), (0.5, 0.06)):
            k.beam((bx + x - 0.12, by - d - 0.05, bz + z0), (bx + x + 0.12, by - d - 0.05, bz + z1), 0.045, 0.03, (0, 1, 0), "barn_w", 0.0)
    for x, y, sx, sy in ((bx, by - d - 0.03, 0.3, 0.05),):
        k.box((sx, sy, 0.27), (x, y, bz + 0.92), "barn_w", 0.01)
    for q in (-1, 1):
        for y in (-0.35, 0.35):
            k.box((0.05, 0.3, 0.3), (bx + q * (w + 0.01), by + y, bz + 0.42), "barn_w", 0.01)
    w_ = s("StormWindows")
    w_.box((0.2, 0.03, 0.17), (bx, by - d - 0.055, bz + 0.92), "StormWindows", 0.0)
    for q in (-1, 1):
        for y in (-0.35, 0.35):
            w_.box((0.03, 0.2, 0.2), (bx + q * (w + 0.035), by + y, bz + 0.42), "StormWindows", 0.0)
    # the lightning rod
    top = bz + h + r + 0.06
    k.lathe([(0.12, top - 0.02), (0.1, top + 0.05), (0.04, top + 0.08)], 10, "ceramic", at=(bx, by, 0))
    k.tube([(bx, by, top), (bx, by, ROD[2] - 0.14)], 0.028, "copper", 6)
    ball(k, (bx, by, top + 0.34), 0.085, "dial_b", 10, 6)
    k.lathe([(0.03, ROD[2] - 0.14), (0.06, ROD[2] - 0.1), (0.0, ROD[2])], 8, "brass_l", at=(bx, by, 0), caps=False)
    # fence round the front
    posts = [(2.55 * math.cos(a), 2.55 * math.sin(a)) for a in [rad(200 + 140 * i / 13) for i in range(14)]]
    for i, (x, y) in enumerate(posts):
        if 5 <= i <= 6 and False:
            continue
        z = ground(x, y)
        k.box((0.09, 0.09, 0.42), (x, y, z + 0.18), "barn_w", 0.0, rz=math.atan2(y, x))
        if i + 1 < len(posts) and i != 5:
            x1, y1 = posts[i + 1]
            for u in (0.15, 0.3):
                k.beam((x, y, z + u), (x1, y1, ground(x1, y1) + u), 0.05, 0.035, (x, y, 0), "barn_w", 0.0)
    # hay, stones, grass
    for x, y, yaw in ((1.15, -0.75, 0.4), (1.45, -0.5, 1.2)):
        k.cyl(0.17, 0.32, (x, y, ground(x, y) + 0.16), "hay_t", 12, "X", bevel=0.02)
    for _ in range(10):
        a, q = rng.uniform(0, TAU), rng.uniform(1.5, 2.8)
        x, y = q * math.cos(a), q * math.sin(a)
        pebble(k, rng, x, y, ground(x, y) - 0.02, rng.uniform(0.07, 0.13), rng.choice(("cob_a", "peb_b")))
    for _ in range(34):
        a, q = rng.uniform(0, TAU), rng.uniform(1.25, 2.8)
        x, y = q * math.cos(a), q * math.sin(a)
        if abs(x + 0.15) > 0.4 or y > 0:
            blades(k, rng, x, y, ground(x, y), rng.choice(("turf_l", "moss")), 5, 0.17, 9)
    # the cow
    M = T((-1.0, -1.35, ground(-1.0, -1.35))) @ R(rad(-52), 4, "Z") @ Matrix.Scale(0.72, 4)
    def cow(q):
        q.loft([[(x * w_c, y, 0.42 + z * h_c) for x, z in [(math.cos(TAU * i / 10), math.sin(TAU * i / 10)) for i in range(10)]] for y, w_c, h_c in ((0.42, 0.1, 0.1), (0.38, 0.2, 0.19), (0.1, 0.24, 0.21), (-0.25, 0.22, 0.2), (-0.38, 0.13, 0.14))], "cow_w")
        for x in (-0.13, 0.13):
            for y in (-0.24, 0.28):
                q.tube([(x, y, 0.34), (x, y, 0.06)], [0.07, 0.055], "cow_w", 6)
                q.cyl(0.062, 0.07, (x, y, 0), "ink", 6)
            q.lathe([(0.055, 0), (0.0, 0.05)], 6, "ink", M=T((x * 0.75, -0.655, 0.66)) @ R(math.pi / 2, 4, "X"), caps=False) if False else None
        ball(q, (0, -0.5, 0.62), 0.17, "cow_w", 10, 6, 1.05)
        ball(q, (0, -0.64, 0.55), 0.115, "cow_p", 8, 5, 0.8)
        for x in (-1, 1):
            ball(q, (x * 0.1, -0.63, 0.68), 0.026, "ink", 6, 4)
            q.loft([[(x * 0.13, -0.46, 0.72), (x * 0.15, -0.5, 0.67), (x * 0.14, -0.44, 0.66)], [(x * 0.3, -0.46, 0.7), (x * 0.29, -0.48, 0.67), (x * 0.29, -0.44, 0.67)]], "ink")
            q.lathe([(0.026, 0), (0.0, 0.09)], 6, "hay_t", at=(x * 0.08, -0.46, 0.77), caps=False)
        for at, r_ in (((0.16, 0.1, 0.52), 0.12), ((-0.17, -0.1, 0.5), 0.13), ((-0.12, 0.3, 0.53), 0.1), ((0.02, -0.42, 0.72), 0.09)):
            ball(q, at, r_, "ink", 8, 5, 0.75)
        q.tube([(0, 0.41, 0.5), (0.03, 0.5, 0.38), (0.02, 0.51, 0.24)], [0.022, 0.018, 0.035], "ink", 5)
    moved(k, M, cow)
    # the trees
    for name, (x, y, z) in TREES.items():
        t = s(name)
        big = 1.0 if name.endswith("A") else 0.82
        t.tube([(x, y, z), (x + 0.03, y, z + 0.4 * big), (x, y, z + 0.8 * big)], [0.12 * big, 0.08 * big, 0.06 * big], "trunk", 7)
        lumps = [((0, 0, 1.0), 0.42), ((0.3, 0.1, 0.86), 0.28), ((-0.3, 0.05, 0.9), 0.3), ((0.05, -0.3, 0.88), 0.28), ((-0.05, 0.3, 0.92), 0.28), ((0.08, 0.02, 1.34), 0.27)]
        start = len(t.bm.faces)
        for (dx, dy, dz), q in lumps:
            ball(t, (x + dx * big, y + dy * big, z + dz * big), q * big * 0.92, "lf_a", 8, 5, 0.9)
        D.coat(t, rng, start, ("lf_b", "lf_c"), 0.27, 0.28, 0.22, 0.4, lit="lf_c", soft=(x, y, z + 0.8 * big))


def storm_rainbow(k):
    """Waits upside down inside the base; half a turn brings it up over the barn."""
    cx, cy, cz = RAINBOW
    n = 28
    w = 0.115
    at = lambda i, r, y: k.bm.verts.new((cx + r * math.cos(math.pi + math.pi * i / n), cy + y, cz + r * math.sin(math.pi + math.pi * i / n)))
    for b in range(6):
        r1 = 2.14 - b * w
        r0 = r1 - w
        sides = [((r0, -0.07), (r1, -0.07)), ((r1, 0.07), (r0, 0.07))]
        if b == 0:
            sides.append(((r1, -0.07), (r1, 0.07)))
        if b == 5:
            sides.append(((r0, 0.07), (r0, -0.07)))
        for p, q in sides:
            for i in range(n):
                f = k.bm.faces.new((at(i, *p), at(i, *q), at(i + 1, *q), at(i + 1, *p)))
                f.material_index = k.mi("rb_%d" % (b + 1))


VEINS = 14
PUFFS = [((0.0, 0.0, 0.1), 1.35, 0.72), ((1.25, 0.25, 0.0), 0.98, 0.78), ((-1.3, 0.1, 0.05), 1.0, 0.78), ((0.25, 1.25, 0.0), 0.98, 0.78), ((-0.1, -1.3, 0.0), 0.95, 0.8),
         ((0.95, -0.95, 0.12), 0.8, 0.85), ((-0.95, -0.95, 0.08), 0.8, 0.85), ((-0.9, 1.0, 0.1), 0.82, 0.85), ((1.05, 1.0, 0.05), 0.78, 0.85),
         ((0.45, -0.25, 0.8), 0.86, 0.9), ((-0.55, 0.3, 0.85), 0.88, 0.9), ((0.1, 0.6, 0.95), 0.7, 0.9), ((-0.35, -0.65, 0.7), 0.66, 0.9), ((0.0, 0.05, 1.35), 0.62, 0.95), ((0.95, 0.35, 0.62), 0.55, 0.9),
         ((1.95, -0.35, -0.05), 0.55, 0.8), ((-2.0, -0.45, 0.0), 0.52, 0.8), ((-1.75, 0.95, -0.02), 0.5, 0.8), ((0.75, -1.85, -0.02), 0.5, 0.8), ((1.2, 1.7, 0.0), 0.5, 0.8), ((-0.75, 1.85, 0.02), 0.5, 0.8), ((-1.05, -1.75, 0.04), 0.46, 0.8)]


def skirt():
    """The dark ring under the storm, turning the other way."""
    out = []
    for i in range(9):
        a = TAU * i / 9
        r = 1.15 + 0.35 * (i % 3)
        out.append(((r * math.cos(a), r * math.sin(a), 0.06 * math.sin(2 * a)), (0.55, 0.44, 0.38)[i % 3], 0.72))
    return out + [((0, 0, 0.05), 0.95, 0.55)]


def deco_storm_cage(s, rng):
    k = s("Body")
    storm_base(k, rng)
    storm_coils(k, rng)
    storm_dial(k)
    storm_cage(s("Cage"), rng)
    storm_needle(s("StormNeedle"))
    storm_vane(s("StormVane"))
    storm_lock(s("StormLock"))
    storm_farm(s, rng)
    storm_rainbow(s("StormRainbow"))
    at = lambda balls, c: [((c[0] + x, c[1] + y, c[2] + z), r, q) for (x, y, z), r, q in balls]
    puff(s("StormCloud"), at(PUFFS, CLOUD), "cloud", 0.07, 3500, 3)
    puff(s("StormVeins"), at(PUFFS, CLOUD), "StormVeins", 0.09, 1400, VEINS, 0.0)
    puff(s("StormSkirt"), at(skirt(), JOINTS["StormSkirt"]), "cloud_d", 0.07, 1200, 3)
    r = random.Random(5)
    low = CLOUD[2] - 0.9
    bolt(s("StormBolt1"), r, (-1.3, -0.7, low), (-2.05, -1.75, 3.05), "StormBolt1", 0.075, 8, 0.24, 2, 0.9)
    bolt(s("StormBolt2"), r, (1.4, -0.5, low), (3.3, -1.0, 5.6), "StormBolt2", 0.07, 6, 0.2, 2, 0.7)
    bolt(s("StormBolt3"), r, (0.5, 1.1, low), (1.5, 1.6, 2.95), "StormBolt3", 0.075, 8, 0.24, 2, 0.9)
    big = s("StormBig")                                            # the one everything builds up to
    bolt(big, r, (0.0, 0.0, low - 0.1), ROD, "StormBig", 0.17, 6, 0.3, 3, 1.0)
    for a in (0.6, 2.7, 4.6):
        p = cage_point(0.36, a)
        bolt(big, r, (1.4 * math.cos(a), 1.4 * math.sin(a), low), (p.x * 0.97, p.y * 0.97, p.z), "StormBig", 0.09, 6, 0.22, 1, 0.7)
    bolt(big, r, (0.1, 0.0, CLOUD[2] + 1.7), (0, 0, 11.55), "StormBig", 0.1, 4, 0.16, 1, 0.5)
    orbs = s("StormOrbs")                                          # the coils' globes, charged
    for x, y in COILS:
        ball(orbs, (x * 0.985, y * 0.985, 2.74), 0.2, "StormOrbs", 7, 4)
    ball(orbs, (0, 0, 12.76), 0.275, "StormOrbs", 10, 6)


# ---------------------------------------------------------------------------
# The crystal lamp: 4 x 4 x 12
# ---------------------------------------------------------------------------
HEART = (0.0, 0.0, 9.45)


def petal(k, a, foot, out, high, width, curl, key, back, n=6, thick=0.05):
    """A curved petal standing at angle a: from radius foot[0] at height foot[1] out to `out`, `high` up, its tip rolling outward."""
    M = R(a, 4, "Z")
    fronts, backs = [], []
    for i in range(n + 1):
        t = i / n
        r = foot[0] + (out - foot[0]) * math.sin(t * math.pi / 2) ** 1.2 + curl * max(0, t - 0.72) ** 2 * 8
        z = foot[1] + high * t - curl * max(0, t - 0.75) ** 2 * 5
        w = width * (math.sin(math.pi * (0.18 + 0.82 * t)) ** 0.75 if t < 1 else 0.0) + 0.012
        fronts.append([M @ Vector((r - 0.16 * width * (1 - (q / 2) ** 2) * -1, w * q / 2, z)) for q in (-2, -1, 0, 1, 2)])
        backs.append([p - M.to_3x3() @ Vector((thick * (1 - 0.7 * t), 0, 0)) for p in fronts[-1]])
    k.loft(fronts, key, caps=False, closed=False)
    k.loft([b[::-1] for b in backs], back, caps=False, closed=False)
    for e in (0, -1):
        k.loft([[f[e], b[e]] for f, b in zip(fronts, backs)], key, caps=False, closed=False)


def deco_crystal_lamp(s, rng):
    """A floating crystal over a golden lotus on a marble column."""
    k = s("Body")
    octagon(k, [(1.98, 0.0), (1.98, 0.24), (1.9, 0.32), (1.62, 0.33)], "marble", caps=False)
    octagon(k, [(1.7, 0.3), (1.76, 0.34), (1.76, 0.4), (1.7, 0.44), (1.5, 0.45)], "gold_b", caps=False)
    octagon(k, [(1.56, 0.42), (1.56, 0.66), (1.48, 0.74), (1.1, 0.75)], "marble_w", caps=False)
    for i in range(8):                                             # a gold rosette on every side of the step
        M = R(TAU * i / 8, 4, "Z") @ T((0, -1.98, 0.13)) @ FRONT
        for q in range(4):
            k.lathe([(0.055, 0), (0.0, 0.035)], 6, "gold_a", M=M @ R(TAU * q / 4, 4, "Z") @ T((0.06, 0, 0)), caps=False)
    k.lathe([(1.16, 0.74), (1.2, 0.8), (1.2, 0.9), (1.1, 0.98), (0.92, 1.02), (0.8, 1.12), (0.72, 1.34), (0.7, 1.5)], 32, "marble", caps=False)
    ring(k, 1.17, 0.85, 0.09, "gold_b", 32)
    ring(k, 0.74, 1.5, 0.12, "gold_b", 28)
    for i in range(8):                                             # leaves folding down over the foot
        petal(k, TAU * i / 8, (0.62, 1.62), 1.16, -0.72, 0.42, -0.06, "gold_b" if i % 2 else "gold_a", "gold_c", 5, 0.03)
    # the fluted column
    flutes, rings = 12, []
    for i in range(9):
        t = i / 8
        q = 0.56 - 0.15 * t + 0.03 * math.sin(math.pi * t)
        rings.append([(q * f * math.cos(TAU * (j + 0.0) / (flutes * 4)), q * f * math.sin(TAU * j / (flutes * 4)), 1.5 + 4.55 * t) for j, f in ((j, (1.0, 0.96, 0.87, 0.96)[j % 4]) for j in range(flutes * 4))])
    k.loft(rings, "marble_w", caps=False)
    # a golden vine climbing it, with glowing buds
    buds = s("LampBuds")
    r_at = lambda z: 0.56 - 0.15 * (z - 1.5) / 4.55 + 0.03 * math.sin(math.pi * (z - 1.5) / 4.55) + 0.045
    n, turns = 60, 2.6
    vine = [(r_at(z) * math.cos(a), r_at(z) * math.sin(a), z) for z, a in ((1.55 + 4.4 * i / n, TAU * turns * i / n - 1.9) for i in range(n + 1))]
    k.tube(vine, [0.05 - 0.018 * i / n for i in range(n + 1)], "gold_a", 5)
    for i in range(3, n - 1, 3):
        p = Vector(vine[i])
        out = Vector((p.x, p.y, 0)).normalized()
        side = 1 if (i // 3) % 2 else -1
        d = (Vector(vine[i + 1]) - p).normalized()
        w = d.cross(out) * side
        leaf(k, p + out * 0.02, out, w * 0.9 + d * 0.5, 0.34, 0.2, rng.choice(("gold_a", "gold_b")), 0.45, 0.25)
        fin(k, [p + out * 0.02, p + w * 0.14 + d * 0.16 + out * 0.09, p + w * 0.3 + d * 0.17 + out * 0.15, p + w * 0.18 + d * 0.0 + out * 0.09], "gold_c", 0.02)
        if i % 9 == 3:
            c = p + out * 0.1 - w * 0.12
            k.tube([p, c], 0.016, "gold_a", 4)
            ball(buds, c, 0.065, "LampBuds", 8, 5)
    # collar and lotus
    ring(k, 0.46, 6.06, 0.13, "gold_b", 28)
    k.lathe([(0.42, 6.05), (0.5, 6.18), (0.42, 6.3), (0.4, 6.4), (0.62, 6.55), (0.85, 6.72), (0.9, 6.85), (0.82, 6.9), (0.5, 6.84), (0.0, 6.82)], 28, "gold_a", caps=False)
    for i in range(8):
        petal(k, TAU * (i + 0.5) / 8, (0.5, 6.4), 1.5, 0.95, 0.78, 0.12, "marble_w", "gold_b", 7)
    for i in range(8):
        petal(k, TAU * i / 8, (0.5, 6.5), 1.06, 1.05, 0.62, 0.05, "gold_b", "gold_c", 7)
    g = s("LampGlow")
    g.lathe([(0.62, 6.93), (0.55, 7.02), (0.3, 7.1), (0.0, 7.13)], 20, "LampGlow", caps=False)
    # three arms holding nothing: the crystal floats between them
    for i in range(3):
        a = TAU * i / 3 + TAU / 12
        P = lambda r, z, da=0.0: (r * math.cos(a + da), r * math.sin(a + da), z)
        arm = curve([P(0.8, 6.7), P(1.35, 7.4), P(1.74, 8.5), P(1.76, 9.6), P(1.5, 10.5), P(1.16, 10.92), P(0.98, 10.72), P(1.08, 10.5)], 30)
        k.tube(arm, [0.115 - 0.055 * j / 29 for j in range(30)], "gold_b", 7)
        curl = curve([P(1.72, 8.9), P(1.86, 9.3, 0.05), P(1.92, 9.75, 0.1), P(1.8, 9.95, 0.14), P(1.72, 9.75, 0.12)], 12)
        k.tube(curl, [0.06 - 0.03 * j / 11 for j in range(12)], "gold_a", 5)
        for q in (7.75, 8.5, 10.2):
            p = min(arm, key=lambda v: abs(v.z - q) + (9 if v.z > 10.6 else 0))
            ball(k, p, 0.15, "gold_a", 9, 6)
        ball(buds, P(1.1, 10.44), 0.1, "LampBuds", 10, 6)
    # what floats
    hx, hy, hz = HEART
    gem(s("GlassLampCrystal"), HEART, 0.78, 1.62, 1.75, ("GlassLampCrystal",), 8, TAU / 16)
    e = s("LampEdges")                                             # its edges catch the light
    P = lambda q, z, i: (q * math.cos(TAU / 16 + TAU * i / 8), q * math.sin(TAU / 16 + TAU * i / 8), hz + z)
    for i in range(8):
        for a, b in (((0, 0, hz - 1.62), P(0.624, -0.81, i)), (P(0.624, -0.81, i), P(0.78, 0.7875, i)), (P(0.78, 0.7875, i), (0, 0, hz + 1.75)), (P(0.624, -0.81, i), P(0.624, -0.81, i + 1)), (P(0.78, 0.7875, i), P(0.78, 0.7875, i + 1))):
            e.tube([a, b], 0.02, "amber_l", 4, caps=False)
    gem(s("LampCore"), HEART, 0.36, 1.05, 1.15, ("LampCore",), 6)
    sh = s("LampShards")
    for i in range(6):
        a = TAU * i / 6
        up = i % 2 == 0
        gem(sh, (0.98 * math.cos(a), 0.98 * math.sin(a), hz + (0.95 if up else -0.85)), 0.13, 0.26, 0.34 if up else 0.3, ("amber_l", "amber_m", "amber_d"), 5, a, (0.35 * math.cos(a), 0.35 * math.sin(a), 1))
    h = s("LampHalo")
    ring(h, 1.26, hz, 0.06, "gold_b", 44, 0.09)
    for i in range(12):
        a = TAU * i / 12
        M = T((1.26 * math.cos(a), 1.26 * math.sin(a), hz)) @ R(a, 4, "Z")
        if i % 3 == 0:
            gem(h, M.translation, 0.085, 0.16, 0.16, ("amber_l", "amber_m"), 5)
        else:
            ball(h, M.translation, 0.065, "gold_a", 7, 5)


# ---------------------------------------------------------------------------
# The aurora beacon: 8 x 8 x 22
# ---------------------------------------------------------------------------
STAR = (0.0, 0.0, 17.3)
# Two ribbons of light winding up round the spire: radius, foot, how far they climb, width, where they start and how far round.
VEILS = {("VeilAuroraA", "VeilAuroraB"): (2.5, 7.3, 4.3, 1.8, 0.4, 1.2 * TAU), ("VeilAuroraC", "VeilAuroraD"): (3.2, 7.7, 4.6, 1.5, 0.4 + math.pi, 1.0 * TAU)}


def veil(s, names, rng):
    """A curtain of light in two colours, the upper one its long soft rays. Thin at both ends, with slow folds."""
    r, z, climb, wide, a0, span = VEILS[names]
    n = 96
    ph = rng.uniform(0, TAU)
    lines = []
    for i in range(n + 1):
        t = i / n
        a = a0 + span * t + 0.05 * math.sin(6 * TAU * t + ph)
        q = r + 0.24 * math.sin(4 * TAU * t + ph)
        q *= 1 - 0.32 * t                                          # closes in on the way up
        env = math.sin(math.pi * t) ** 0.6 if 0 < t < 1 else 0.0
        low = z + climb * t + 0.16 * math.sin(3 * TAU * t + ph) * env
        ray = 1.0 + 0.14 * math.sin(5 * TAU * t + ph) + 0.05 * math.sin(9 * TAU * t + 2 * ph)
        lines.append([Vector((q * (1 + 0.05 * u * env) * math.cos(a), q * (1 + 0.05 * u * env) * math.sin(a), low + h)) for u, h in ((0, 0.0), (1, 0.42 * wide * env), (1.02, 0.42 * wide * env), (2, wide * env * ray))])
    for name, (j0, j1) in zip(names, ((0, 1), (2, 3))):
        k = s(name)
        idx = k.mi(name)
        for i in range(n):
            a, b, c, d = lines[i][j0], lines[i + 1][j0], lines[i + 1][j1], lines[i][j1]
            nrm = Vector((a.x, a.y, 0)).normalized() * 0.012
            for pts in ([a + nrm, b + nrm, c + nrm, d + nrm], [d - nrm, c - nrm, b - nrm, a - nrm]):
                k.bm.faces.new([k.bm.verts.new(p) for p in pts]).material_index = idx


def rune(k, M, i, key, w=0.045):
    """One of five little signs, 0.5 high, lying on M's floor."""
    signs = ([((0, -0.25), (0, 0.25)), ((0, 0.25), (0.15, 0.1)), ((0, 0.05), (0.15, -0.1))], [((-0.12, -0.25), (0, 0.25)), ((0, 0.25), (0.12, -0.25)), ((-0.07, -0.05), (0.07, -0.05))],
             [((0, -0.25), (0, 0.25)), ((-0.14, 0.12), (0, -0.02)), ((0, -0.02), (0.14, 0.12))], [((-0.1, 0.25), (0.1, 0.05)), ((0.1, 0.05), (-0.1, -0.05)), ((-0.1, -0.05), (0.1, -0.25))],
             [((0, 0.25), (0.13, 0.02)), ((0.13, 0.02), (0, -0.2)), ((0, -0.2), (-0.13, 0.02)), ((-0.13, 0.02), (0, 0.25))])
    for (x0, y0), (x1, y1) in signs[i % 5]:
        k.beam(M @ Vector((x0, y0, 0)), M @ Vector((x1, y1, 0)), w, 0.03, M.to_3x3() @ Vector((0, 0, 1)), key, 0.0, ext=0.015)


def deco_aurora_beacon(s, rng):
    """A spire of night stone that holds a star in golden rings, with the northern lights drifting round it."""
    k = s("Body")
    runes = s("AuroraRunes")
    # three steps, the middle one with glowing signs
    for r, z0, z1, n, keys in ((4.0, 0.0, 0.5, 3, ("night_b", "night_a", "night_b")), (3.15, 0.42, 0.98, 2, ("night_a", "night_c"))):
        for i in range(8):
            M = R(TAU * i / 8, 4, "Z")
            w = r * math.tan(TAU / 16)
            for j in range(n):
                x0, x1 = -w + 2 * w * j / n, -w + 2 * w * (j + 1) / n
                f = (r - 1.2) / r
                poly = [(x0 + 0.02, -r), (x1 - 0.02, -r), (x1 * f - 0.02, -r * f), (x0 * f + 0.02, -r * f)]
                slab(k, [tuple((M @ Vector((x, y, 0)))[:2]) for x, y in poly], z0, z1 - rng.uniform(0, 0.02), rng.choice(keys), 0.07)
    octagon(k, [(2.2, 0.9), (2.24, 1.0), (2.24, 1.12), (2.12, 1.2), (1.6, 1.22)], "gold_b", caps=False)
    for i in range(16):
        a = TAU * (i + 0.5) / 16
        M = R(a, 4, "Z") @ T((2.62, 0, 0.985)) @ R(math.pi / 2, 4, "Z")
        rune(runes, M @ R(math.pi, 4, "Z"), i, "AuroraRunes", 0.06)
    # the spire: eight ribs winding upwards
    turn = lambda t: 0.62 * TAU * t
    r_at = lambda t: 1.62 * (1 - t) ** 1.15 + 0.4 + 0.12 * math.exp(-((t - 1) / 0.06) ** 2)
    z_at = lambda t: 1.1 + 12.9 * t
    m, ribs, rings = 30, 8, []
    for i in range(m + 1):
        t = i / m
        rings.append([(r_at(t) * f * math.cos(turn(t) + TAU * (j / 4) / ribs), r_at(t) * f * math.sin(turn(t) + TAU * (j / 4) / ribs), z_at(t)) for j, f in ((j, (1.0, 0.86, 0.76, 0.86)[j % 4]) for j in range(ribs * 4))])
    k.loft(rings, "spire", caps=False)
    for j in range(ribs):                                          # light running up the grooves, gold on every other rib
        g = [(0.795 * r_at(t) * math.cos(turn(t) + TAU * (j + 0.5) / ribs), 0.795 * r_at(t) * math.sin(turn(t) + TAU * (j + 0.5) / ribs), z_at(t)) for t in [0.02 + 0.9 * q / 24 for q in range(25)]]
        if j % 2 == 0:
            runes.tube(g, [0.055 * (1 - 0.6 * q / 24) for q in range(25)], "AuroraRunes", 4)
    for t, h in ((0.3, 0.16), (0.62, 0.13)):
        r = r_at(t) + 0.03
        k.lathe([(r - 0.12, z_at(t) - h * 1.4), (r, z_at(t) - h), (r + 0.05, z_at(t)), (r - 0.02, z_at(t) + h), (r - 0.16, z_at(t) + h * 1.4)], 28, "gold_b", caps=False)
        for i in range(8):
            a = TAU * i / 8
            gem(k, ((r + 0.05) * math.cos(a), (r + 0.05) * math.sin(a), z_at(t)), 0.1, 0.17, 0.17, ("ice_w", "ice_c"), 5)
    # four horns bowing to it
    for i in range(4):
        a = TAU * i / 4 + TAU / 8
        P = lambda r, z: Vector((r * math.cos(a), r * math.sin(a), z))
        way = curve([P(2.9, 0.9), P(3.12, 2.2), P(2.95, 3.6), P(2.35, 5.0), P(1.95, 6.2), P(2.15, 7.1)], 17)
        ribbon(k, way, lambda t: 0.44 * (1 - t) ** 0.8 + 0.03, "spire_e", 0.25, 6, 0.75)
        ribbon(k, way[-6:], lambda t: 0.2 * (1 - t) ** 0.8 + 0.04, "gold_b", 0.0, 6, 0.8)
        k.lathe([(0.5, 0.95), (0.56, 1.02), (0.56, 1.14), (0.44, 1.2)], 12, "gold_a", at=(2.92 * math.cos(a), 2.92 * math.sin(a), 0), caps=False)
    # crystals growing out of the steps
    for i in range(4):
        a = TAU * i / 4
        for dr, da, h, r, c in ((2.95, 0.0, 1.9, 0.3, "c"), (3.05, 0.2, 1.25, 0.22, "v"), (3.0, -0.2, 1.4, 0.24, "g"), (3.5, 0.08, 0.9, 0.19, "v"), (3.45, -0.12, 0.75, 0.17, "c"), (2.65, 0.1, 1.1, 0.18, "g")):
            x, y = dr * math.cos(a + da), dr * math.sin(a + da)
            lean = (0.28 * math.cos(a + da * 3), 0.28 * math.sin(a + da * 3), 1)
            gem(k, (x, y, 0.85 if dr < 3.2 else 0.5), r, 0.35, h, ("ice_w", "ice_" + c, "ice_" + c, "ice_w"), 6, a, lean, chip=0.05)
    # the crown the star floats over
    k.lathe([(0.42, 13.8), (0.62, 13.95), (0.62, 14.1), (0.5, 14.2), (0.46, 14.35), (0.66, 14.55), (0.6, 14.62), (0.0, 14.6)], 24, "gold_b", caps=False)
    for i in range(6):
        petal(k, TAU * i / 6, (0.4, 14.3), 1.08, 1.0, 0.5, 0.12, "gold_b", "gold_c", 6)
    # the star
    x, y, z = STAR
    heart = s("AuroraHeart")
    gem(heart, STAR, 0.74, 1.8, 1.8, ("ice_w", "ice_v", "ice_c"), 8)
    for i in range(4):
        a = TAU * i / 4
        gem(heart, (0.85 * math.cos(a), 0.85 * math.sin(a), z), 0.24, 0.35, 0.85, ("ice_w", "ice_c", "ice_v"), 5, a, (math.cos(a), math.sin(a), 0.0))
    g = s("AuroraGlow")
    for i in range(8):                                             # light between its points
        a = TAU * (i + 0.5) / 8
        gem(g, (0.5 * math.cos(a), 0.5 * math.sin(a), z), 0.15, 0.2, 0.8, ("AuroraGlow",), 4, a, (math.cos(a), math.sin(a), 0.55 if i % 2 else -0.55))
    # three rings, one inside the other, each with its own way to turn
    for name, r, w, tilt, c in (("AuroraRingA", 3.35, 0.3, 0.0, "ice_c"), ("AuroraRingB", 2.78, 0.26, 0.9, "ice_v"), ("AuroraRingC", 2.25, 0.22, -0.8, "ice_g")):
        q = s(name)
        M = T(STAR) @ R(tilt, 4, "X")
        ring(q, r, 0, 0.12, "gold_b", 48, w, M)
        for i in range(12):
            a = TAU * i / 12
            P = M @ T((r * math.cos(a), r * math.sin(a), 0)) @ R(a, 4, "Z")
            if i % 3 == 0:
                gem(q, P.translation, 0.16, 0.3, 0.3, ("ice_w", c, c), 6, 0, M.to_3x3() @ Vector((0, 0, 1)))
            else:
                ball(q, P.translation, 0.115, "gold_a", 8, 5)
    # stones with signs, going round the spire
    st, sr = s("AuroraStones"), s("AuroraSigns")
    for i in range(5):
        a = TAU * i / 5
        M = T((3.3 * math.cos(a), 3.3 * math.sin(a), 4.2 + 0.5 * (i % 2))) @ R(a + math.pi / 2, 4, "Z") @ R(0.12 * (-1) ** i, 4, "Y") @ FRONT
        poly = rounded([(-0.34, -0.5), (0.3, -0.56), (0.38, 0.3), (0.05, 0.58), (-0.36, 0.36)], 0.2)
        plate(st, poly, M @ T((0, 0, -0.13)), "night_b", 0.26, 0.05)
        for q in (M @ T((0, 0, 0.135)), M @ R(math.pi, 4, "Y") @ T((0, 0, 0.135))):
            rune(sr, q, i, "AuroraSigns", 0.07)
    for names in VEILS:
        veil(s, names, rng)


# ---------------------------------------------------------------------------
# The crate
# ---------------------------------------------------------------------------

def sign(plate_, disc, below_):
    """A lantern on a hill under the moon."""
    below = lambda f: below_(lambda x: max(f(x), 0.004 - math.sqrt(max(0.965 ** 2 - x * x, 0))))
    plate_(disc, 0.045, "sky_n", 0.045)
    plate_(circle(0.44, 0.5, 0.2, 18), 0.06, "moon")
    plate_(circle(0.36, 0.55, 0.165, 18), 0.066, "sky_n")
    for x, y, r in ((-0.55, 0.52, 0.045), (-0.2, 0.74, 0.035), (0.72, 0.12, 0.035), (-0.74, 0.16, 0.03), (0.08, 0.6, 0.028)):
        plate_([(x + (r if j % 2 == 0 else r * 0.45) * math.cos(TAU * j / 8), y + (r if j % 2 == 0 else r * 0.45) * math.sin(TAU * j / 8)) for j in range(8)], 0.062, "moon")
    plate_(below(lambda x: -0.2 + 0.14 * math.sin(2.2 * x + 2.4)), 0.075, "sky_h2")
    plate_(circle(-0.12, 0.12, 0.42, 24), 0.071, "sign_sun")
    plate_(below(lambda x: -0.46 + 0.12 * math.sin(2.0 * x + 0.6)), 0.09, "sky_h")
    plate_(rect(-0.16, -0.56, -0.08, -0.12), 0.12, "brass_m")
    plate_([(-0.3, -0.14), (0.06, -0.14), (0.02, -0.06), (-0.26, -0.06)], 0.13, "brass_l")
    plate_([(-0.27, -0.06), (0.03, -0.06), (0.09, 0.28), (-0.33, 0.28)], 0.12, "moon")
    for x0, x1 in ((-0.28, -0.35), (-0.12, -0.12), (0.04, 0.11)):
        plate_([(x0 - 0.018, -0.06), (x0 + 0.018, -0.06), (x1 + 0.018, 0.28), (x1 - 0.018, 0.28)], 0.135, "brass_m")
    plate_([(-0.4, 0.28), (0.16, 0.28), (-0.02, 0.46), (-0.22, 0.46)], 0.14, "brass_l")
    plate_(circle(-0.12, 0.51, 0.055, 10), 0.14, "brass_l")


LANTERNS = [T((x, y, 3.61 + 0.2)) @ R(yaw, 4, "Z") @ R(math.pi / 2, 4, "Y") @ Matrix.Scale(0.53, 4) @ T((0, 0, -0.7)) for x, y, yaw in ((-0.35, 0.42, 0.5), (0.3, -0.42, -2.3))]
CANDLES = [(1.0, -0.85, 0.17, 0.26), (0.98, 0.1, 0.13, 0.17), (1.02, 0.62, 0.16, 0.24), (-0.95, -0.95, 0.16, 0.25), (-0.55, -0.98, 0.12, 0.16), (-1.05, 0.98, 0.15, 0.24), (0.55, 0.98, 0.13, 0.18)]   # x, y, radius, height
BULBS = [(-1.42, -1.42), (-0.72, -1.5), (0.02, -1.4), (0.74, -1.5), (1.42, -1.42), (1.5, -0.7), (1.4, 0.04), (1.5, 0.74), (1.42, 1.42), (0.72, 1.5), (-0.02, 1.4), (-0.74, 1.5), (-1.42, 1.42), (-1.5, 0.7), (-1.4, -0.04), (-1.5, -0.74)]


def lid_top(lid, z, rng):
    """A lantern asleep in straw, candles round it and a string of bulbs along the rim."""
    f = z + 0.3
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), f, "velvet")
    for _ in range(150):                                           # straw
        x, y, a, L = rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(0, TAU), rng.uniform(0.3, 0.6)
        d = Vector((math.cos(a), math.sin(a), 0)) * L / 2
        q = Vector((x, y, f + rng.uniform(0.02, 0.13)))
        e = [Vector((min(max(p.x, -1.55), 1.55), min(max(p.y, -1.55), 1.55), p.z)) for p in (q - d, q + d + Vector((0, 0, rng.uniform(-0.02, 0.08))))]
        lid.tube([e[0], (e[0] + e[1]) / 2 + Vector((0, 0, 0.03)), e[1]], 0.02, rng.choice(("straw", "straw", "hay_t")), 3)
    wire = [Vector((x, y, f + 0.1 + 0.03 * (i % 2))) for i, (x, y) in enumerate(BULBS)]
    lid.tube([p for i in range(16) for p in (wire[i], (wire[i] + wire[(i + 1) % 16]) / 2 - Vector((0, 0, 0.05)))], 0.028, "ink", 5, closed=True)
    for x, y in BULBS:
        lid.lathe([(0.075, 0.08), (0.075, 0.17), (0.05, 0.19)], 8, "brass_m", at=(x, y, f), caps=False)
    for M in LANTERNS:
        lid.lathe([(0.0, 0.0), (0.33, 0.0), (0.36, 0.05), (0.33, 0.13), (0.24, 0.16)], 14, "brass_l", M=M, caps=False)
        lid.lathe([(0.24, 0.92), (0.34, 0.95), (0.35, 1.03), (0.2, 1.15), (0.1, 1.24), (0.1, 1.32), (0.0, 1.34)], 14, "brass_l", M=M, caps=False)
        for i in range(6):
            a = TAU * (i + 0.5) / 6
            lid.tube([M @ Vector((q * math.cos(a), q * math.sin(a), z_)) for q, z_ in ((0.27, 0.12), (0.335, 0.54), (0.27, 0.96))], 0.02, "brass_m", 5)
        lid.tube([M @ Vector((0.0, 0.17 * math.cos(math.pi * i / 10), 1.3 + 0.2 * math.sin(math.pi * i / 10))) for i in range(11)], 0.02, "crate_iron", 5)
    for x, y, r, h in CANDLES:   # candles
        lid.lathe([(r * 1.35, 0.02), (r * 1.4, 0.08), (r * 1.05, 0.09)], 12, "brass_m", at=(x, y, f), caps=False)
        lid.lathe([(r, 0.05), (r * 1.03, h * 0.7), (r * 0.95, h), (r * 0.6, h - 0.03), (0.0, h - 0.03)], 12, "wax", at=(x, y, f), caps=False)
        for q in range(3):
            a = rng.uniform(0, TAU)
            lid.tube([(x + r * math.cos(a), y + r * math.sin(a), f + h - 0.01), (x + r * 1.05 * math.cos(a), y + r * 1.05 * math.sin(a), f + h * rng.uniform(0.35, 0.7))], [0.03, 0.04], "wax", 5)
        lid.cyl(0.015, 0.07, (x, y, f + h - 0.03), "ink", 4)


def crate_lighting(s, rng):
    D.crate(s, rng, sign, lid_top, ("mid_w", "crate_v", "crate_t"))
    g = s("CrateBulbs")
    f = 3.61
    cols = 0
    for x, y in BULBS:
        ball(g, (x, y, f + 0.245), 0.115, "CrateBulbs", 9, 6, 1.15)
    for M in LANTERNS:
        g.lathe([(0.2, 0.15), (0.27, 0.35), (0.3, 0.54), (0.27, 0.75), (0.2, 0.94)], 12, "CrateBulbs", M=M)
    for x, y, r, h in CANDLES:
        g.lathe([(0.0, h - 0.005), (0.035, h + 0.03), (0.0, h + 0.12)], 6, "CrateBulbs", at=(x, y, f), caps=False)


# ---------------------------------------------------------------------------
JOINTS = {
    "StormNeedle": DIAL, "StormVane": (0, 0, 13.3), "StormLock": (LOCK[0], LOCK[1], LOCK[2] + 0.1), "StormRainbow": RAINBOW, "StormCloud": CLOUD, "StormSkirt": (0.0, 0.0, 7.72), **TREES,
    "GlassLampCrystal": HEART, "LampEdges": HEART, "LampShards": HEART, "LampHalo": HEART,
    "AuroraHeart": STAR, "AuroraRingA": STAR, "AuroraRingB": STAR, "AuroraRingC": STAR, "AuroraStones": (0, 0, 4.2), "VeilAuroraA": (0, 0, 7), "VeilAuroraC": (0, 0, 7),
    "CrateBody": (0, 0, 0), "CrateLid": (0.0, 1.9, 3.3),
}
PLAIN = {"StormVeins": (186, 176, 255), "StormBolt1": (206, 226, 255), "StormBolt2": (206, 226, 255), "StormBolt3": (206, 226, 255), "StormBig": (232, 238, 255), "StormOrbs": (170, 206, 255), "StormWindows": (255, 214, 130),
         "LampBuds": (255, 214, 130), "LampGlow": (255, 214, 130), "LampCore": (255, 226, 160), "GlassLampCrystal": (255, 196, 110),
         "AuroraRunes": (110, 240, 220), "AuroraSigns": (190, 150, 255), "AuroraGlow": (214, 200, 255), "VeilAuroraA": (96, 240, 160), "VeilAuroraB": (80, 200, 240), "VeilAuroraC": (90, 226, 226), "VeilAuroraD": (182, 120, 255),
         "CrateGlow": (255, 214, 130), "CrateBulbs": (255, 214, 130)}
STORM = {f.__name__: f for f in (deco_storm_cage,)}
GRAND = {f.__name__: f for f in (deco_crystal_lamp, deco_aurora_beacon, crate_lighting)}
SIZES = dict(deco_storm_cage=(8, 8, 14), deco_crystal_lamp=(4, 4, 12), deco_aurora_beacon=(8, 8, 22), crate_lighting=(4.1, 4.1, 4))
WEIGHT = dict(Farm=1.5, StormNeedle=1.6, StormTreeA=1.2, StormTreeB=1.2)
HANG = {"StormVeins": "StormCloud", "CrateLid": "CrateBody", "CrateGlow": "CrateBody", "CrateBulbs": "CrateLid", "LampCore": "GlassLampCrystal", "LampEdges": "GlassLampCrystal", "AuroraGlow": "AuroraHeart", "AuroraSigns": "AuroraStones", "VeilAuroraB": "VeilAuroraA", "VeilAuroraD": "VeilAuroraC"}
PACK = D.Pack("LightsRare", {"lights_storm": STORM, "lights_grand": GRAND}, SIZES, JOINTS, PLAIN, WEIGHT, hang=HANG)
RISEN = {"StormRainbow": R(math.pi, 4, "Y"), "StormNeedle": R(rad(120), 4, "Y")}
POSES = {"deco_storm_cage": RISEN}

BOLTS = ("StormBolt1", "StormBolt2", "StormBolt3", "StormBig", "StormVeins", "StormOrbs")
MOMENTS = [((), 20, 40, False), (("StormBolt1",), 34, 90, False), (("StormBig", "StormVeins", "StormOrbs"), 134, 200, False), ((), 0, 260, True)]   # what shines, the gauge, how far the cloud has turned, the rainbow


def moment(pack, x, y, yaw, shine, gauge, turned, rainbow):
    """The storm cage as it is at one moment of its clip."""
    had = set(bpy.data.objects)
    pack.load({"deco_storm_cage": (x, y, yaw)}, {"StormNeedle": R(rad(gauge), 4, "Y"), "StormCloud": R(rad(turned), 4, "Z"), "StormVane": R(rad(turned), 4, "Z"), **({"StormRainbow": RISEN["StormRainbow"]} if rainbow else {})})
    for o in [o for o in bpy.data.objects if o not in had]:
        if o.name.split("__")[-1].split(".")[0] in set(BOLTS) - set(shine):
            bpy.data.objects.remove(o)


def previews(pack):
    yaw = rad(-16)
    D.scene((1800, 1150))
    moment(pack, -8.6, 0, yaw, *MOMENTS[2])
    pack.load({"deco_crystal_lamp": (-0.4, -1.5, yaw), "deco_aurora_beacon": (8.2, 2, yaw), "crate_lighting": (3.0, -7.5, rad(-24))})
    D.shot("lights_rare", (0, -52, 16), (0, 0, 9.4), 44)
    D.scene((2000, 860))
    for i, m in enumerate(MOMENTS):
        moment(pack, (i - 1.5) * 10.2, 0, rad(-10), *m)
    D.shot("lights_storm", (0, -46, 14), (0, 0, 6.6), 40)


if __name__ == "__main__":
    PACK.main(previews, POSES)
