"""World 2, zone 9: the rocket to World 3, its launch court beside the Palace of the Sun, and the shaft in the roof it leaves by.

The Golden City built it, so it wears the city's cream, turquoise and gold (the building blocks come from world2_zone9.py), but it
has to read as a rocket and not as one more tower: a smooth round hull, coral fins and an engine bell.
Front faces -Y, base at z = 0, 1 unit = 1 stud. No holes, dots or rows of small round things (Alex has trypophobia).
"""
import math

import bpy
import bmesh  # after bpy, which brings it
from mathutils import Matrix, Vector

import buildings as B
import world2_rocketshaft
import world2_zone9 as C
from world2_zone9 import FACE, GOLD, HONEY, LIT, OUT, PALE, PI, RICH, Rot, STONE, TAU, TEAL, Tr, V, sol

B.PAINTS.update({
    "rocket_hull": sol((240, 224, 196), (255, 249, 234), 0.4),
    "rocket_fin": sol((204, 84, 62), (236, 124, 90), 0.35),
})
for _k in ("rocket_hull", "rocket_fin"):
    B.FINISH[_k] = dict(ao_amt=0.4, edge_amt=0.12)
HULL, FIN = "rocket_hull", "rocket_fin"

PAD_TOP = 2.0                                                  # the rocket stands this high on its court (ROCKET.stand in Rocket.luau)
DOOR = 8.5                                                     # the sill of its door, above its feet
SPINE = ((3.3, 6.5), (4.6, 9.0), (5.75, 15.0), (6.2, 22.0), (6.05, 29.0), (5.35, 36.0), (4.2, 42.0), (3.35, 46.0), (2.2, 49.6), (1.0, 52.4), (0.4, 53.6))
SIDES = 32
BELL = 3.7                                                     # the mouth of its engine, above its feet


def hull(z):
    """The hull's radius at height z: a smooth curve through SPINE."""
    n = len(SPINE)
    i = max(0, min(n - 2, next((j for j in range(n - 1) if z <= SPINE[j + 1][1]), n - 2)))
    slope = lambda j: (SPINE[min(j + 1, n - 1)][0] - SPINE[max(j - 1, 0)][0]) / (SPINE[min(j + 1, n - 1)][1] - SPINE[max(j - 1, 0)][1])
    (r0, z0), (r1, z1) = SPINE[i], SPINE[i + 1]
    h, t = z1 - z0, (z - z0) / (z1 - z0)
    return ((2 * t ** 3 - 3 * t * t + 1) * r0 + (t ** 3 - 2 * t * t + t) * h * slope(i)
            + (-2 * t ** 3 + 3 * t * t) * r1 + (t ** 3 - t * t) * h * slope(i + 1))


def skin(k, key, z0, z1, n, out=0.0, sides=SIDES, caps=False):
    k.lathe([(hull(z0 + (z1 - z0) * i / n) + out, z0 + (z1 - z0) * i / n) for i in range(n + 1)], sides, key, caps=caps)


def hoop(k, key, z, h, out):
    """A band round the hull, with soft edges."""
    a, b = hull(z), hull(z + h)
    k.lathe([(a - 0.1, z), (a + out * 0.8, z + 0.04), (hull(z + h * 0.3) + out, z + h * 0.25), (hull(z + h * 0.7) + out, z + h * 0.75), (b + out * 0.8, z + h - 0.04), (b - 0.1, z + h)],
            SIDES, key, caps=False)


def on(a, z, out=0.0):
    """A point on the hull; a: angle from the front."""
    r = hull(z) + out
    return V(math.sin(a) * r, -math.cos(a) * r, z)


def leaf(k, key, a, z0, z1, w, out=0.22, m=7):
    """A long pointed leaf that lies on the hull, from z0 (broad) to z1 (the tip)."""
    S = []
    for i in range(m):
        t = i / (m - 1)
        z = z0 + (z1 - z0) * t
        half = w / 2 * max(0.03, math.cos(t * PI / 2) ** 0.75) / hull(z)
        S.append([on(a - half, z, -0.12), on(a - half * 0.8, z, out * 0.8), on(a, z, out), on(a + half * 0.8, z, out * 0.8), on(a + half, z, -0.12)])
    k.loft(S, key)


def porthole(k, g, a, z, r):
    """A round window with the city's sun rays lying on the hull round it."""
    M = Tr(on(a, z)) @ Rot(a, 4, "Z") @ FACE
    k.lathe([(r * 0.72, 0.42), (r * 0.78, 0.62), (r * 0.98, 0.62), (r * 1.06, 0.42), (r * 1.06, -1.0)], 24, GOLD, M=M @ OUT, caps=False)
    g.lathe([(r * 0.76, 0.40), (r * 0.4, 0.50), (0, 0.53)], 24, LIT, M=M @ OUT, caps=False)
    for i in range(12):
        t = TAU * i / 12 + PI / 2
        r0, r1, w = r * 1.10, r * (1.86 if i % 2 == 0 else 1.58), r * (0.46 if i % 2 == 0 else 0.34)
        rings = []
        for out in (-0.25, 0.26):
            ring = []
            for d, o in ((r0, 0.3), (r0 + (r1 - r0) * 0.3, 0.5), (r1, 0.0), (r0 + (r1 - r0) * 0.3, -0.5), (r0, -0.3)):
                u, v = math.cos(t) * d - math.sin(t) * o * w, math.sin(t) * d + math.cos(t) * o * w
                ring.append(on(a + u / hull(z + v), z + v, out))
            rings.append(ring)
        k.loft(rings, GOLD if i % 2 else RICH)


# The way in. The doorway is a passage through the skin into the cabin; its frame is one long piece that starts in front of the hull and
# ends inside the cabin, so it also covers the cut edges of both. Depths are measured outwards from FRONT, as in C.door.
FRONT = -6.2
WIDE, HIGH = 2.85, 7.2                                         # half the doorway's width, and its height
WALL = -2.6                                                    # the cabin's flat front wall
LEAF_OUT, LEAF_IN = 0.50, 0.18                                 # the leaves' outer and inner faces
HINGE = WIDE - 0.04
# Where the leaves turn (Blender axes; the lowest point of the model is z = 0). The line lies in the OUTER face, so that an open leaf
# swings into the doorway's own width and never into the frame.
RIG = {"HatchL": (-HINGE, FRONT - LEAF_OUT, DOOR), "HatchR": (HINGE, FRONT - LEAF_OUT, DOOR)}


def archway(foot=0.0):
    """The doorway's outline: upright jambs (the leaves hang on them), then the city's round head with its soft point."""
    R = 1.14 * WIDE
    a0 = -math.acos(WIDE / R)
    zc = HIGH - R * math.sin(a0)
    half = [(WIDE, foot)] + [(R * math.cos(a), zc + R * math.sin(a)) for a in (a0 + (math.radians(64) - a0) * i / 7 for i in range(8))]
    return [(-x, z) for x, z in half] + [(0, zc + 1.36 * R)] + half[::-1]


def cut(bm, faces, half, z0, z1):
    """Takes the part of these faces that lies in front (y < 0), between x = -half and half and between z0 and z1, away."""
    faces = [f for f in faces if f.calc_center_median().y < 0]
    for co, no in ((V(-half, 0, 0), V(1, 0, 0)), (V(half, 0, 0), V(1, 0, 0)), (V(0, 0, z0), V(0, 0, 1)), (V(0, 0, z1), V(0, 0, 1))):
        geom = set(faces) | {e for f in faces for e in f.edges} | {v for f in faces for v in f.verts}
        res = bmesh.ops.bisect_plane(bm, geom=list(geom), plane_co=co, plane_no=no, dist=1e-5)
        faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
    gone = [f for f in faces for c in (f.calc_center_median(),) if abs(c.x) < half and z0 < c.z < z1]
    bmesh.ops.delete(bm, geom=gone, context="FACES")


def doorway(k, g):
    M = Tr((0, FRONT, DOOR)) @ FACE
    back = WALL - FRONT                                       # how far in the cabin's wall is
    p = archway(-0.05)
    C.rim(k, GOLD, p, 0.34, -back - 0.22, 0.70, M)
    C.rim(k, PALE, [(x * (1 + 0.30 / WIDE), z if z < 1 else z + 0.12 * min(1, z / HIGH) + (0.3 if x == 0 else 0)) for x, z in p], 0.54, -back - 0.12, 1.05, M, b=0.12)
    for v in k.bm.verts:                                      # the hull is slim down here: the frame's feet end sooner, or their corners show at its sides
        if abs(v.co.z - DOOR + 0.05) < 1e-3 and abs(v.co.x) > WIDE + 0.25 and WALL < v.co.y < 0:
            v.co.y = -3.3
    # the lit head lets its light fall into the cabin as well; a lintel under it
    C.fill(g, LIT, [q for q in archway() if q[1] >= HIGH - 1e-6], -back - 0.1, 0.14, M @ Tr((0, 0, 0.1)))
    k.box((2 * WIDE + 0.2, back + 0.62 + 0.3, 0.46), (0, (0.62 - back - 0.3) / 2, HIGH + 0.23), GOLD, 0.08, M=M)
    for e in (-1, 1):                                         # what the leaves shut against: no slit of daylight round them
        k.box((0.16, 0.12, HIGH), (e * (WIDE - 0.05), 0.05, HIGH / 2), GOLD, 0.0, M=M)
    k.box((2 * WIDE, 0.12, 0.14), (0, 0.05, HIGH - 0.04), GOLD, 0.0, M=M)
    S, r = M @ Tr((0, 0, HIGH + 0.4)), 0.95
    k.prism([(r * math.cos(PI * i / 10), r * math.sin(PI * i / 10)) for i in range(11)], 0, 0.42, GOLD, axis="Y", M=S)
    for i in range(5):
        C.rays(k, GOLD, S, PI * (0.14 + 0.18 * i), r * 1.15, r * 2.0, r * 0.36, 0.05, 0.32)
    # the sill: level with the landing, a hair lower where the landing itself is the floor; a bracket holds it when the rocket flies
    w = 2 * WIDE + 1.75
    k.box((w, 2.9, 0.6), (0, -4.85, DOOR - 0.3), PALE, 0.0)
    k.box((2 * WIDE + 0.3, WALL + 3.4, 0.6), (0, (WALL - 3.4) / 2, DOOR - 0.3), PALE, 0.0)         # narrower where the hull is round it
    k.box((w, 1.1, 0.5), (0, -6.75, DOOR - 0.31), PALE, 0.0)
    k.prism([(-6.2, DOOR - 0.5), (-2.6, DOOR - 0.5), (-2.6, DOOR - 1.9), (-3.4, DOOR - 1.7), (-4.8, DOOR - 1.1)], -w / 2 + 0.5, w / 2 - 0.5, GOLD)


def hatch(k, e):
    """One leaf, shut. e: -1 left, 1 right (seen from the front). Half a sun on each make one."""
    y = lambda d: FRONT - d                                   # depth to y
    x0, x1, z0, z1 = 0.004, HINGE, DOOR + 0.02, DOOR + HIGH - 0.02

    def plate(a, b, c, d, d0, d1, key, bevel=0.0):
        k.box((b - a, abs(d1 - d0), d - c), (e * (a + b) / 2, y((d0 + d1) / 2), (c + d) / 2), key, bevel)

    plate(x0, x1, z0, z1, LEAF_IN, LEAF_OUT, TEAL, 0.03)
    for d0, d1, keys in ((LEAF_OUT - 0.05, LEAF_OUT + 0.09, (GOLD, GOLD)), (LEAF_IN + 0.05, LEAF_IN - 0.05, ("gold_cream", GOLD))):
        b = 0.24                                              # a rim round the leaf, on both sides; it stays off the hinge
        q = x1 - 0.24
        plate(x0, q, z0 + 0.12, z0 + 0.12 + b, d0, d1, keys[1])
        plate(x0, q, z1 - 0.12 - b, z1 - 0.12, d0, d1, keys[1])
        plate(q - b, q, z0 + 0.12 + b, z1 - 0.12 - b, d0, d1, keys[1])
    plate(x0 + 0.12, x1 - 0.55, z0 + 0.55, z1 - 0.55, LEAF_IN + 0.05, LEAF_IN - 0.03, "gold_cream")          # the inside: a cream panel, one bar
    plate(x0 + 0.12, x1 - 0.55, z0 + 3.3, z0 + 3.6, LEAF_IN, LEAF_IN - 0.05, GOLD)
    M = Tr((0, y(LEAF_OUT), DOOR + 4.45)) @ FACE              # x runs the other way in this frame
    r = 0.92
    arc = [(-e * r * math.sin(PI * i / 10), r * math.cos(PI * i / 10)) for i in range(11)]
    arc = [(-e * x0, z) if abs(x) < x0 else (x, z) for x, z in arc]
    k.prism(arc, -0.05, 0.20, GOLD, axis="Y", M=M)
    k.prism([(-e * x0 if abs(x) < 0.05 else x * 0.72, z * 0.72) for x, z in arc], 0.1, 0.28, RICH, axis="Y", M=M)
    for i in range(6):
        a = PI / 2 - e * -PI * (i + 0.5) / 6 if e < 0 else PI / 2 + PI * (i + 0.5) / 6
        C.rays(k, RICH if i % 2 else GOLD, M, a, r * 1.08, r * (2.05 if i % 2 else 1.75), 0.5, -0.05, 0.16)
    # the pull handle: a bar on two feet
    x = e * 0.55
    k.tube([(x, y(LEAF_OUT - 0.05), DOOR + 0.95), (x, y(LEAF_OUT + 0.24), DOOR + 1.12), (x, y(LEAF_OUT + 0.28), DOOR + 1.65), (x, y(LEAF_OUT + 0.24), DOOR + 2.18),
            (x, y(LEAF_OUT - 0.05), DOOR + 2.35)], 0.13, GOLD, 8)


def cabin_r(z):
    return hull(z) - 0.55


CABIN = [(cabin_r(z), z) for z in (8.5, 11.5)], [(cabin_r(z), z) for z in (12.0, 15.0, 18.0, 21.0)] + [(5.2, 22.3), (4.1, 23.3), (2.5, 23.95)]


def cabin(bm, k):
    """The cabin's shell: one closed skin whose faces look INTO it. A circle inside the hull, cut flat at the front, with a hole that the
    doorway's frame covers. Comes after the normals are settled, because an automatic pass would turn it inside out."""
    layer = bm.faces.layers.int.new("cabin")
    arc, flat = 28, 4
    n = arc + flat

    def ring(r, z):                                           # the fold between round and flat is the same point of every ring
        c = max(0.35, math.acos(min(1, -WALL / r)))
        P = [c + (TAU - 2 * c) * i / arc for i in range(arc + 1)] + [c * (2 * i / flat - 1) for i in range(1, flat)]
        x = math.sin(c) * r
        return [bm.verts.new((r * math.sin(a) if i <= arc or r < -WALL else x * a / c, max(-r * math.cos(a), WALL), z)) for i, a in enumerate(P)]

    def band(a, b, key):
        for i in range(n):
            q = (a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])
            if (q[0].co - q[2].co).length > 1e-4 and (q[1].co - q[3].co).length > 1e-4:
                f = bm.faces.new(q)
                f.material_index, f[layer] = k.mi(key), 1

    dado, wall = CABIN
    rings = [ring(r, z) for r, z in dado + wall]
    for i in range(len(rings) - 1):
        band(rings[i], rings[i + 1], TEAL if i < len(dado) - 1 else GOLD if i == len(dado) - 1 else "gold_cream")
    # the ceiling round the lamp, and the floor in rings: a gold line, a turquoise field, a honey middle
    r, z = wall[-1]
    band(rings[-1], ring(1.9, z), GOLD)
    a = rings[0]
    for r, key in ((3.55, PALE), (3.4, GOLD), (2.2, TEAL), (2.05, GOLD)):
        b = ring(r, DOOR)
        band(a, b, key)
        a = b
    f = bm.faces.new(a)
    f.material_index, f[layer] = k.mi(HONEY), 1
    cut(bm, [f for f in bm.faces if f[layer] and f.calc_center_median().z > DOOR + 0.01], WIDE + 0.12, DOOR - 1, DOOR + HIGH + 3.2)
    inside = V(0, 0.6, 15)
    for f in bm.faces:
        if f[layer]:
            f.normal_update()
            if f.normal.dot(inside - f.calc_center_median()) < 0:
                f.normal_flip()


def furniture(k, g):
    """What stands in the cabin: a throne that faces the door, a flight lever beside it, ribs up the wall, a lamp and a sun."""
    z = DOOR
    g.lathe([(0, 23.55), (1.5, 23.62), (2.05, 23.8), (2.05, 24.1)], 20, LIT, caps=False)
    k.lathe([(2.0, 24.0), (2.0, 23.7), (2.25, 23.55), (2.6, 23.65), (2.65, 24.0)], 20, GOLD, closed=True)
    prof = CABIN[1]
    for a in (72, 108, 144, 216, 252, 288):                   # ribs, on both sides of the door and of the throne
        a = math.radians(a)
        o, w = V(math.cos(a), math.sin(a), 0), 0.24
        S = []
        for r, h in [(cabin_r(11.8), 11.8)] + prof:
            c = V(math.sin(a) * r, -math.cos(a) * r, h)
            d = (V(0, 0, 16) - c).normalized()
            S.append([c - o * w - d * 0.2, c - o * w * 0.8 + d * 0.16, c + o * w * 0.8 + d * 0.16, c + o * w - d * 0.2])
        k.loft(S, GOLD)
    C.sun(k, Tr((0, cabin_r(18.2) - 0.12, 18.2)) @ FACE, 1.75)
    # the throne
    y = 2.0
    k.lathe([(1.25, 0), (1.25, 0.18), (0.8, 0.4), (0.62, 1.0), (1.0, 1.35)], 16, GOLD, at=(0, y, z))
    C.slab(k, GOLD, 2.8, 2.3, z + 1.25, z + 1.75, 0.1, 0.5, 0, y)
    C.slab(k, "gold_coral", 2.2, 1.9, z + 1.65, z + 2.1, 0.16, 0.5, 0, y - 0.1)
    B_ = Tr((0, y + 1.0, z + 1.5)) @ FACE @ Rot(0.10, 4, "X")
    shell = [(-1.15, 0), (1.15, 0), (1.45, 2.6), (1.25, 3.5), (0.65, 4.0), (0, 4.45), (-0.65, 4.0), (-1.25, 3.5), (-1.45, 2.6)]
    k.prism(shell, -0.2, 0.2, GOLD, axis="Y", bevel=0.07, M=B_)
    k.prism([(q * 0.76, 0.3 + h * 0.78) for q, h in shell], 0.1, 0.38, "gold_coral", axis="Y", bevel=0.1, M=B_)
    for e in (-1, 1):                                         # arms
        k.tube([(e * 1.3, y - 0.95, z + 1.6), (e * 1.42, y - 1.0, z + 2.6), (e * 1.42, y - 0.5, z + 2.85), (e * 1.4, y + 0.95, z + 2.85)], 0.17, GOLD, 6)
    # the flight lever, at the pilot's left hand (the right side as you come in), out of the way of the door
    M = Tr((2.75, 0.55, z)) @ Rot(math.radians(-75), 4, "Z") @ FACE     # out of the console: towards the middle of the cabin
    k.box((1.5, 0.9, 2.3), (0, 0, 1.15), TEAL, 0.08, M=M)
    k.box((1.7, 1.1, 0.3), (0, 0, 2.4), GOLD, 0.08, M=M)
    k.box((1.75, 1.15, 0.25), (0, 0, 0.12), GOLD, 0.0, M=M)
    C.sun(k, M @ Tr((0, 0.45, 1.3)), 0.6, 8)
    k.tube([M @ V(0, 0, 2.5), M @ V(0, 0.05, 3.0), M @ V(0, 0.28, 3.6)], 0.1, PALE, 8)
    C.ell(k, "gold_coral", M @ V(0, 0.32, 3.75), (0.26, 0.26, 0.26), 10, 6)


# Lit, a flame begins inside the bell, at FLAME_TOP, and fits it: every one is as wide as the bell lets it be, times its part of it. It can
# only go down from there, because the bell gets wider that way. Until it is lit it waits up in the hull, so the clip slides it down by
# length + FLAME_TIP - FLAME_TOP (rocket_rig.py). name: length, part of the bell's width, lobes, sides, turns of a lobe on the way down
FLAMES = {"FlameA": (18.0, 1.0, 6, 30, 0.42), "FlameB": (12.0, 0.72, 5, 25, 0.40), "FlameC": (8.0, 0.44, 5, 20, 0.34)}
FLAME_TIP, FLAME_TOP = 1.4, 5.0
BELL_INSIDE = [(r, BELL + (h - 1.05) * 0.5) for r, h in ((3.05, 1.2), (2.4, 2.8), (1.7, 4.4), (0.9, 5.4), (0, 5.5))]
FIRE = ((1.4, 0.0), (1.95, 0.5), (2.6, 1.25), (2.85, 2.2), (3.0, 3.4))      # radius of the widest flame, and how far below its top


def inside(z):
    """The bell's inner radius at a height above its mouth."""
    return next(r1 + (r0 - r1) * (z1 - z) / (z1 - z0) for (r0, z0), (r1, z1) in zip(BELL_INSIDE, BELL_INSIDE[1:]) if z <= z1 + 1e-6)


def flame(name):
    """A tongue of fire that hangs down. Its soft lobes twist, so that turning it makes them lick downwards."""
    L, part, lobes, sides, turns = FLAMES[name]
    widest = FIRE[-1][1]
    prof = [(r * part, d) for r, d in FIRE] + [(FIRE[-1][0] * part * math.cos(PI / 2 * u) ** 0.8, widest + (L - widest) * u) for u in (0.16, 0.32, 0.48, 0.64, 0.8, 0.92)]
    for r, d in prof:                                         # with a little room for its tilt and the shudder
        assert FLAME_TOP - d < BELL_INSIDE[0][1] or r + 0.12 < inside(FLAME_TOP - d) * math.cos(PI / 24), "%s comes through the bell" % name
    bm = bmesh.new()
    rings = []
    for r, d in prof:
        t = d / L
        amp = 0.26 * min(1, t / 0.25)
        rings.append([bm.verts.new((math.cos(a) * q, math.sin(a) * q, FLAME_TIP + L - d)) for j in range(sides)
                      for a in (TAU * j / sides,) for q in (r * (1 - amp * (0.5 - 0.5 * math.cos(lobes * (a - TAU * turns * t)))),)])
    a, b = bm.verts.new((0, 0, FLAME_TIP + L)), bm.verts.new((0, 0, FLAME_TIP))
    for j in range(sides):
        j2 = (j + 1) % sides
        bm.faces.new((a, rings[0][j], rings[0][j2]))
        bm.faces.new((b, rings[-1][j2], rings[-1][j]))
        for p, q in zip(rings, rings[1:]):
            bm.faces.new((p[j], q[j], q[j2], p[j2]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(bpy.data.materials.get("flame") or bpy.data.materials.new("flame"))      # plain: the game colours it
    o = bpy.data.objects.new(name, me)
    B.link_obj(o)
    return o


def rocket(s):
    """Parts: Body, Glow, the two leaves of the hatch and three flames. The game moves them (RIG, FLAMES)."""
    k, g = s.k, s.part("Glow")
    # hull: coral skirt, cream middle, turquoise collar, golden nose
    skin(k, FIN, 6.5, 11.8, 4)
    skin(k, HULL, 11.8, 38.6, 12)
    hoop(k, GOLD, 11.4, 0.9, 0.3)
    cut(k.bm, k.bm.faces[:], WIDE + 0.3, DOOR - 0.3, DOOR + HIGH + 3.4)
    skin(k, TEAL, 38.6, 42.0, 2)
    skin(k, GOLD, 42.0, 53.6, 8)
    hoop(k, GOLD, 25.2, 0.7, 0.22)
    hoop(k, GOLD, 38.2, 0.8, 0.26)
    hoop(k, PALE, 41.6, 0.9, 0.34)
    C.finial(k, 0, 0, 52.9, 4.8, 0.72)
    for i in range(8):
        leaf(k, TEAL, TAU * (i + 0.5) / 8, 38.4, 32.4, 3.1)
    for i in range(1, 7):                                      # the front is the door's
        leaf(k, FIN, TAU * (i + 0.5) / 8, 11.9, 19.4 if i % 2 else 17.6, 3.5)
    porthole(k, g, 0.0, 30.6, 2.05)
    porthole(k, g, PI, 30.6, 2.05)
    doorway(k, g)
    furniture(k, g)
    for e in (-1, 1):
        hatch(s.part("HatchL" if e < 0 else "HatchR"), e)
    # engine: a collar, then the bell, dark inside, high enough over the court that its fire shows while it warms up
    up = lambda prof: [(r, BELL + (h - 1.05) * 0.5) for r, h in prof]
    k.lathe([(3.35, 6.6), (3.5, 6.2), (3.2, 5.7), (1.6, 5.6)], 24, GOLD, caps=False)
    k.lathe(up([(1.7, 5.9), (1.75, 5.0), (2.15, 3.8), (2.75, 2.5), (3.3, 1.5), (3.45, 1.2), (3.3, 1.05), (3.05, 1.2)]), 24, RICH, caps=False)
    k.lathe(BELL_INSIDE, 24, "gold_shade", caps=False)
    k.lathe([(2.78, 0), (2.98, 0.05), (2.84, 0.31), (2.46, 0.4)], 24, TEAL, at=(0, 0, BELL + 0.625), caps=False)
    # four fins that are its legs; their roots end between the hull and the cabin's wall
    edge = C.sm([V(5.85, 0, 21.5), V(7.0, 0, 17.6), V(8.9, 0, 12.0), V(10.1, 0, 6.0), V(10.4, 0, 0.9)])
    inner = C.sm([V(9.0, 0, 0.9), V(8.5, 0, 3.6), V(7.0, 0, 6.2), V(4.2, 0, 7.6)])
    inner = inner[::2] + inner[-1:]
    prof = [(p.x, p.z) for p in edge] + [(p.x, p.z) for p in inner]
    for i in range(4):
        M = Rot(PI / 4 + PI / 2 * i, 4, "Z")
        front = i > 1                                         # beside the doorway a full root would show in the passage, so half of it stops short
        k.prism(prof + ([(4.95, 8.2), (4.95, 10.4)] if front else [(4.7, 10.0)]) + [(5.5, 15.0)], -0.5, 0.5, FIN, axis="Y", bevel=0.16, M=M)
        if front:
            k.prism([(4.2, 7.6), (5.2, 7.3), (5.2, 10.6), (4.75, 10.2)], *((0.04, 0.44) if i == 3 else (-0.44, -0.04)), FIN, axis="Y", M=M)
        k.tube([M @ (p + V(0.12, 0, 0)) for p in edge], [0.2] + [0.62] * (len(edge) - 1), GOLD, 8)
        k.lathe([(1.75, 0), (1.75, 0.35), (1.35, 0.8), (0.9, 1.5)], 16, GOLD, at=tuple(M @ V(9.75, 0, 0)))
        for e in (-1, 1):                                     # a turquoise feather on each side of the fin
            k.prism([(6.2, 14.6), (7.3, 13.4), (8.9, 6.6), (9.1, 3.4), (8.2, 6.4), (6.6, 10.4)], e * 0.4, e * 0.62, TEAL, axis="Y", M=M)
    bmesh.ops.recalc_face_normals(k.bm, faces=k.bm.faces[:])
    for f in k.bm.faces:                                      # the dark inside of the bell is seen from below
        if f.material_index == k.mi("gold_shade") and f.normal.dot(V(0, 0, -3) - f.calc_center_median()) < 0:
            f.normal_flip()
    cabin(k.bm, k)
    body = C.mesh(s.kits.pop("Body"), "Body")                  # not Kit.to_object: it would turn the cabin inside out
    for e in body.data.edges:                                 # a crisp fold where the cabin's round wall meets its flat front
        if all(abs(body.data.vertices[i].co.y - WALL) < 1e-4 for i in e.vertices):
            e.use_edge_sharp = True
    s.extras.append(lambda: [body] + [flame(n) for n in FLAMES])
    s.weight = 1.0


def rocketpad(s):
    """The court: a round dais with a sun, a stair to the door, two golden arms that hold the rocket, and the sign."""
    k, g = s.k, s.part("Glow")
    n = 44
    k.lathe([(14.5, 0), (14.5, 0.7), (14.2, 1.0), (13.6, 1.0)], n, HONEY, caps=False)
    k.lathe([(13.62, 0.9), (13.62, 1.5)], n, TEAL, caps=False)
    k.lathe([(13.5, 1.45), (13.9, 1.55), (13.9, 1.85), (13.75, PAD_TOP), (0, PAD_TOP)], n, PALE, caps=False)
    k.lathe([(12.9, 1.9), (12.85, 2.07), (12.2, 2.07), (12.15, 1.9)], n, GOLD, caps=False)
    k.lathe([(5.0, 1.9), (4.9, 2.16), (4.3, 2.16), (3.9, 2.04), (0, 2.03)], 32, RICH, caps=False)      # a shallow golden dish under the engine
    F = Tr((0, 0, PAD_TOP - 0.05)) @ Rot(PI / 2, 4, "X")
    for i in range(16):
        C.rays(k, GOLD if i % 2 else TEAL, F, TAU * i / 16, 5.4, 11.6 if i % 2 else 9.0, 2.3 if i % 2 else 1.5, 0.0, 0.13)
    # the stair: a flight, then a bridge on two columns, so that the engine stays in sight
    z, w = PAD_TOP + DOOR, 6.4
    C.stairs(k, 0, -28.0, -15.6, z, w, 9)
    k.box((w + 2.6, 9.6, 0.9), (0, -11.1, z - 0.45), PALE, 0.14)
    k.box((w + 2.0, 9.2, 0.7), (0, -11.1, z - 1.2), TEAL, 0.0)
    for e in (-1, 1):
        x = e * (w / 2 + 0.75)
        for y, d, h in ((-25.6, 5.4, 4.4), (-20.6, 5.2, 7.8), (-16.6, 3.4, z + 1.2)):
            C.tier(k, STONE, [(1.9, d, 0), (1.6, d - 0.2, h)], 0.4, x, y, n=1)
            C.slab(k, TEAL, 1.8, d, h - 1.1, h - 0.4, 0.0, 0.4, x, y, n=1)
            C.slab(k, PALE, 2.3, d + 0.3, h - 0.1, h + 0.5, 0.15, 0.5, x, y, n=1)
        k.box((0.5, 7.2, 0.45), (x, -11.4, z + 2.4), GOLD, 0.1)
        for y in (-14.0, -11.0, -8.0):
            k.tube([(x, y, z - 0.1), (x, y, z + 2.3)], 0.2, GOLD, 8)
        C.column(k, x - e * 0.5, -9.6, PAD_TOP - 0.05, z - 1.4 - PAD_TOP, 0.95, sides=12)
        C.lamp(k, g, x, -26.6, 5.7, 1.15)
        # an arm
        C.slab(k, HONEY, 5.0, 5.0, PAD_TOP - 0.1, PAD_TOP + 1.2, 0.2, 1.2, e * 11.3, 1.5, foot=True)
        C.tier(k, STONE, [(4.0, 4.0, PAD_TOP + 1.1), (3.2, 3.2, PAD_TOP + 5.6)], 0.9, e * 11.3, 1.5)
        C.slab(k, TEAL, 3.6, 3.6, PAD_TOP + 4.0, PAD_TOP + 4.8, 0.1, 0.9, e * 11.3, 1.5)
        C.slab(k, PALE, 4.0, 4.0, PAD_TOP + 5.4, PAD_TOP + 6.1, 0.16, 1.0, e * 11.3, 1.5)
        arm = C.sm([V(e * 11.3, 1.5, 7.8), V(e * 12.4, 1.4, 14.0), V(e * 12.0, 1.0, 20.0), V(e * 10.0, 0.4, 24.4), V(e * 7.1, 0, 26.0)])
        k.tube(arm, [1.15 - 0.45 * i / (len(arm) - 1) for i in range(len(arm))], GOLD, 12)
        for q, r in ((0.12, 1.32), (0.55, 1.14)):
            i = int(q * (len(arm) - 1))
            k.tube([arm[i], arm[i + 1].lerp(arm[i], 0.3)], r, TEAL, 12)
        cup = [V(e * math.cos(a) * 6.95, math.sin(a) * 6.95, 0) for a in (PI / 180 * d for d in range(-38, 39, 19))]
        k.loft([[p * 0.985 + V(0, 0, 25.2), p * 1.07 + V(0, 0, 25.0), p * 1.07 + V(0, 0, 27.0), p * 0.985 + V(0, 0, 26.8)] for p in cup], RICH)
    # the sign beside the stair: a stone with a turquoise face, on which the game writes
    M = Tr((-10.4, -20.0, 0))
    k.box((12.4, 3.4, 0.9), (0, 0, 0.45), HONEY, 0.2, M=M)
    top = [(-5.4, 0.8), (5.4, 0.8), (5.4, 6.8)] + [(5.4 * math.cos(PI * i / 12), 6.8 + 2.3 * math.sin(PI * i / 12)) for i in range(1, 12)] + [(-5.4, 6.8)]
    k.prism(top, -0.8, 0.8, STONE, axis="Y", bevel=0.18, M=M)
    rim = [(-4.95, 1.7), (-4.95, 6.7)] + [(4.95 * math.cos(PI * (1 - i / 12)), 6.7 + 1.95 * math.sin(PI * i / 12)) for i in range(1, 12)] + [(4.95, 6.7), (4.95, 1.7)]
    C.rim(k, GOLD, [(x * 0.94, 1.7 + (h - 1.7) * 0.94) for x, h in rim], 0.4, 0.6, 1.15, M @ FACE)
    k.box((10.1, 0.5, 0.4), (0, -0.95, 1.7), GOLD, 0.08, M=M)
    s.part("Sign").prism([(x * 0.94, 1.7 + (h - 1.7) * 0.94) for x, h in rim], -0.98, -0.6, "gold_teal_deep", axis="Y", M=M)
    C.dome(k, -10.4, -20.0, 8.9, 1.0, 1.9, lobes=6, seg=2, sh=1.2)
    s.weight = 1.0


MODELS = {"Rocket": rocket, "RocketPad": C.seen(rocketpad), "RocketShaft": world2_rocketshaft.rocketshaft}
PACKS = {"Rocket": ["Rocket"], "RocketPad": ["RocketPad", "RocketShaft"]}
