"""World 2, zone 9: the rocket to World 3, its launch court beside the Palace of the Sun, and the shaft in the roof it leaves by.

The Golden City built it, so it wears the city's cream, turquoise and gold (the building blocks come from world2_zone9.py), but it
has to read as a rocket and not as one more tower: a smooth round hull, coral fins and an engine bell.
Front faces -Y, base at z = 0, 1 unit = 1 stud. No holes, dots or rows of small round things (Alex has trypophobia).
"""
import math

import bpy  # noqa: F401  (before mathutils)
from mathutils import Matrix, Vector

import buildings as B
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


def rocket(s):
    k, g = s.k, s.part("Glow")
    # hull: coral skirt, cream middle, turquoise collar, golden nose
    skin(k, FIN, 6.5, 11.8, 4)
    skin(k, HULL, 11.8, 38.6, 13)
    skin(k, TEAL, 38.6, 42.0, 2)
    skin(k, GOLD, 42.0, 53.6, 9)
    hoop(k, GOLD, 11.4, 0.9, 0.3)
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
    # the door, a stair above the court
    C.door(k, g, Tr((0, -5.75, DOOR)) @ FACE, 4.4, 10.4, deep=2.6)
    # engine: a collar, then the bell, dark inside
    k.lathe([(3.35, 6.6), (3.5, 6.2), (3.2, 5.7), (1.9, 5.6)], 24, GOLD, caps=False)
    k.lathe([(1.7, 5.9), (1.75, 5.0), (2.15, 3.8), (2.75, 2.5), (3.3, 1.5), (3.45, 1.2), (3.3, 1.05), (3.05, 1.2)], 24, RICH, caps=False)
    k.lathe([(3.05, 1.2), (2.4, 2.8), (1.7, 4.4), (0.9, 5.4), (0, 5.5)], 24, "gold_shade", caps=False)
    k.lathe([(2.42, 0), (2.62, 0.12), (2.86, 0.62), (2.84, 0.8)], 24, TEAL, at=(0, 0, 2.3), caps=False)
    # four fins that are its legs
    edge = C.sm([V(5.4, 0, 21.5), V(7.0, 0, 17.6), V(8.9, 0, 12.0), V(10.1, 0, 6.0), V(10.4, 0, 0.9)])
    inner = C.sm([V(9.0, 0, 0.9), V(8.5, 0, 3.6), V(7.0, 0, 6.2), V(4.2, 0, 7.6)])
    prof = [(p.x, p.z) for p in edge] + [(p.x, p.z) for p in inner] + [(3.6, 10.0), (4.6, 15.0)]
    for i in range(4):
        M = Rot(PI / 4 + PI / 2 * i, 4, "Z")
        k.prism(prof, -0.5, 0.5, FIN, axis="Y", bevel=0.16, M=M)
        k.tube([M @ (p + V(0.12, 0, 0)) for p in edge], [0.2] + [0.62] * (len(edge) - 1), GOLD, 8)
        k.lathe([(1.75, 0), (1.75, 0.35), (1.35, 0.8), (0.9, 1.5)], 16, GOLD, at=tuple(M @ V(9.75, 0, 0)))
        for e in (-1, 1):                                     # a turquoise feather on each side of the fin
            k.prism([(6.2, 14.6), (7.3, 13.4), (8.9, 6.6), (9.1, 3.4), (8.2, 6.4), (6.6, 10.4)], e * 0.4, e * 0.62, TEAL, axis="Y", M=M)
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


def rocketshaft(s):
    """The way out: a round shaft that comes down through the roof of the cave, in a turquoise and golden lotus, shut by eight golden
    doors round a small sun. Its top is deep in the rock. It hangs, so its lowest point, the tips of the leaves, is the base."""
    k = s.k
    z, top, n = 5.0, 44.0, 40                                  # the doors' height, and the end in the rock
    k.lathe([(11.0, z + 2), (10.6, top)], n, STONE, caps=False)
    for h, w, out, key in ((z + 4.6, 1.4, 0.35, TEAL), (z + 6.0, 0.7, 0.55, GOLD), (z + 17.0, 1.6, 0.35, TEAL), (z + 18.6, 0.7, 0.55, GOLD), (z + 29.0, 1.6, 0.35, TEAL), (z + 30.6, 0.7, 0.55, GOLD)):
        k.lathe([(10.4, h), (11.0 + out, h), (11.0 + out, h + w), (10.4, h + w)], n, key, caps=False)
    k.lathe([(9.3, z + 1.2), (9.3, z + 0.1), (9.7, z - 0.4), (11.4, z - 0.4), (12.0, z + 0.2), (12.0, z + 1.9), (11.4, z + 2.4), (10.8, z + 2.4)], n, PALE, caps=False)
    k.lathe([(9.75, z - 0.35), (9.95, z - 0.75), (11.05, z - 0.75), (11.25, z - 0.35)], n, GOLD, caps=False)
    DOWN = Rot(PI, 4, "X")
    for i, (key, L, w, r, tilt) in enumerate(((GOLD, 6.6, 6.2, 11.6, 0.55), (TEAL, 7.6, 7.4, 11.4, 0.25))):
        for j in range(10):
            C.petal(k, key, Tr((0, 0, z + 2.6 + i * 0.4)) @ Rot(TAU * (j + i * 0.5) / 10, 4, "Z") @ DOWN @ Tr((0, r, 0)) @ Rot(-tilt, 4, "X"), L, w, 0.55, 0.3, 6)
    for j in range(8):                                          # the doors: wedges with a soft edge, a turquoise feather on each
        a = TAU * j / 8
        edge = [(9.5 * math.cos(a + TAU / 8 * i / 4), 9.5 * math.sin(a + TAU / 8 * i / 4)) for i in range(5)]
        m = a + TAU / 16
        ring = [(0.25 * math.cos(m), 0.25 * math.sin(m))] + edge
        k.loft([[V(x * q, y * q, h) for x, y in ring] for q, h in ((1, z + 1.0), (1, z + 0.55))] +
               [[V(math.cos(m) * 5.6 + (x - math.cos(m) * 5.6) * 0.93, math.sin(m) * 5.6 + (y - math.sin(m) * 5.6) * 0.93, z + 0.3) for x, y in ring]], GOLD if j % 2 else RICH)
        d, o = V(math.cos(m), math.sin(m), 0), V(-math.sin(m), math.cos(m), 0)
        k.loft([[V(*(d * p + o * q)[:2], h) for p, q in ((3.6, 0), (6.4, 1.2), (8.6, 0), (6.4, -1.2))] for h in (z + 0.4, z + 0.12)], TEAL)
    k.lathe([(2.9, z + 0.5), (2.9, z - 0.1), (2.5, z - 0.4), (2.0, z - 0.2)], 24, GOLD, caps=False)
    s.part("GlowGold").lathe([(0, z - 0.95), (1.1, z - 0.8), (1.9, z - 0.35), (2.1, z + 0.1)], 24, LIT, caps=False)
    s.weight = 0.4


MODELS = {"Rocket": rocket, "RocketPad": C.seen(rocketpad), "RocketShaft": rocketshaft}
PACKS = {"Rocket": ["Rocket"], "RocketPad": ["RocketPad", "RocketShaft"]}
