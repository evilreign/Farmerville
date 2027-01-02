"""Baobab Springs' own water hole, W1_SpringPool: a spring runs down a stack of sandstone into a pool of cracked mud, under a
young baobab. It stands in for W1_WateringHole, which looked too much like Willow Brook's pond.

    python assets/blender/world1_packs.py --only SavannahPool --no-textures      # the pack assets/World1/W1Pack_SavannahPool.glb
    python assets/blender/world1_packs.py --previews savannah_pool

The rocks are at the -X end; World1.luau turns that end away from the trail. Both long sides are low enough to walk in from.
"""
import math

import buildings as B
import world1_props as P
import world1_savannah_props as SP
import world1_trees as WT
from buildings import srgb

V, UP, TAU = B.V, SP.UP, math.tau
CX, CY, RX, RY = 1.6, 0.0, 14.2, 9.6                            # the waterline, before the bends below
BENDS = ((0.07, 2, 0.5), (0.05, 3, 1.9))                          # (how much, waves, phase)
SPIT = (5.15, 0.42, 0.30)                                       # a tongue of mud into the water: direction, width, how far
SIDES = 64
# where the herds walked down: (x, y, heading in degrees)
PRINTS = ((3.6, -11.6, 80), (4.6, -10.2, 84), (3.7, -8.7, 92), (-3.6, -11.2, 70), (-2.3, -10.0, 66), (-2.3, -8.6, 74), (10.6, -9.4, 120), (9.2, -8.4, 128),
          (1.2, 11.3, 262), (2.2, 10.2, 268), (8.4, 9.8, 236), (7.4, 8.6, 232), (17.2, 2.4, 186), (16.4, 1.2, 180))


def bend(a):
    off = (a - SPIT[0] + math.pi) % TAU - math.pi
    return 1 + sum(h * math.sin(n * a + p) for h, n, p in BENDS) - SPIT[2] * math.exp(-(off / SPIT[1]) ** 2)


def shore(q, z):
    """A ring round the pool: q = 1 is the waterline. Outside it the mud's edge grows rounder again."""
    out = []
    for i in range(SIDES):
        a = TAU * i / SIDES
        r = bend(a) * q if q <= 1 else bend(a) + (q - 1) * (1 + 0.5 * (1 - bend(a)))
        out.append(V(CX + math.cos(a) * RX * r, CY + math.sin(a) * RY * r, z))
    return out


def reach(N):
    """How far out a point is, as in shore()."""
    x, y = N.math("DIVIDE", N.math("SUBTRACT", N.x, CX), RX), N.math("DIVIDE", N.math("SUBTRACT", N.y, CY), RY)
    a = N.math("ARCTAN2", y, x)
    r = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
    b = 1.0
    for h, n, p in BENDS:
        b = N.math("ADD", b, N.math("MULTIPLY", N.math("SINE", N.math("ADD", N.math("MULTIPLY", a, n), p)), h))
    off = N.math("DIVIDE", N.math("SUBTRACT", a, SPIT[0] - TAU), SPIT[1])
    b = N.math("SUBTRACT", b, N.math("MULTIPLY", N.math("EXPONENT", N.math("MULTIPLY", N.math("MULTIPLY", off, off), -1.0)), SPIT[2]))
    return N.math("SUBTRACT", r, b)                             # 0 at the waterline


def k_crackmud(N):
    """Wet and dark at the water, then tan mud, dried and split into plates further out."""
    q = reach(N)
    n, fine = N.vnoise(N.obj, 0.30, 3.0), N.vnoise(N.obj, 1.1, 3.0)
    w = N.math("ADD", q, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.10))
    flat = N.combine(N.math("ADD", N.x, N.math("MULTIPLY", fine, 0.5)), N.y, 0.0)
    plate = N.red(N.voronoi(flat, 0.74).outputs["Color"])
    dry = N.mix(N.centred(N.math("ADD", N.math("MULTIPLY", plate, 0.6), N.math("MULTIPLY", N.brush(0.4), 0.4)), 1.3), srgb((198, 154, 108)), srgb((236, 200, 150)))
    split = N.maprange(N.voronoi(flat, 0.74, "DISTANCE_TO_EDGE").outputs["Distance"], 0.075, 0.025)
    dry = N.mix(N.math("MULTIPLY", split, N.maprange(w, 0.10, 0.17, 0.0, 0.8)), dry, srgb((138, 94, 64)))
    wet = N.mix(N.brush(0.5), srgb((126, 88, 62)), srgb((160, 114, 78)))
    col = N.mix(N.maprange(w, 0.03, 0.13), wet, dry)
    near = None
    for x, y, deg in PRINTS:                                    # cloven hooves: two drops side by side
        d = V(math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0)
        for e in (-1, 1):
            px, py = N.math("SUBTRACT", N.x, x - d.y * e * 0.2), N.math("SUBTRACT", N.y, y + d.x * e * 0.2)
            along = N.math("ADD", N.math("MULTIPLY", px, d.x), N.math("MULTIPLY", py, d.y))
            side = N.math("SUBTRACT", N.math("MULTIPLY", py, d.x), N.math("MULTIPLY", px, d.y))
            u, v = N.math("DIVIDE", along, 0.46), N.math("DIVIDE", side, 0.17)
            dist = N.math("ADD", N.math("MULTIPLY", u, u), N.math("MULTIPLY", v, v))
            near = dist if near is None else N.math("MINIMUM", near, dist)
    return N.mix(N.maprange(near, 1.15, 0.8, 0.0, 0.75), col, srgb((112, 76, 54)))


def k_springpool(N):
    """Clear over the sand at the edge, deep teal in the middle."""
    q = N.math("ADD", reach(N), N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.28, 2.0), 0.5), 0.34))
    col = N.mix(N.maprange(q, -0.70, -0.22), srgb((34, 126, 146)), srgb((74, 184, 180)))
    col = N.mix(N.maprange(q, -0.24, -0.01), col, srgb((186, 212, 168)))
    col = N.mix(N.maprange(N.brush(0.35), 0.45, 0.8, 0.0, 0.25), col, srgb((150, 226, 216)))
    e = N.voronoi(N.obj, 0.34, "DISTANCE_TO_EDGE", 1.0)
    glint = N.math("MULTIPLY", N.maprange(e.outputs["Distance"], 0.045, 0.0), N.maprange(N.vnoise(N.obj, 0.5, 2.0), 0.48, 0.64, 0.0, 0.5))
    return N.mix(glint, col, srgb((228, 250, 240)))


B.KINDS.update(crackmud=k_crackmud, springpool=k_springpool)
B.PAINTS.update({"crackmud": ("crackmud", dict()), "springpool": ("springpool", dict())})
B.FINISH["springpool"] = dict(ao_amt=0.25, edge_amt=0.0)
B.FINISH["crackmud"] = dict(ao_amt=0.45, edge_amt=0.0)


def slab(s, x, y, rx, ry, z0, z1, n=13, key="srock"):
    """One flat layer of sandstone. Its edge towards +X is where it says it is, for the water to run over."""
    jit = [1 + s.rng.uniform(-0.09, 0.07) for _ in range(n)]
    for i in (0, 1, n - 1):
        jit[i] = 1.0
    ring = lambda q, z: [V(x + math.cos(TAU * i / n) * rx * jit[i] * q, y + math.sin(TAU * i / n) * ry * jit[i] * q, z) for i in range(n)]
    t = z1 - z0
    s.k.loft([ring(0.93, z0), ring(0.99, z0 + t * 0.3), ring(1.0, z1 - min(0.5, t * 0.3)), ring(0.95, z1)], key, caps=True)


def cascade(w, pts, y, half0, half1, n=6):
    """A sheet of water running towards +X through (x, z) points."""
    rows = []
    for j, (x, z) in enumerate(pts):
        h = half0 + (half1 - half0) * j / (len(pts) - 1)
        rows.append([V(x + 0.28 * math.sin(math.pi * i / n) + 0.1 * (i % 2), y + h * (2 * i / n - 1) + 0.12 * math.sin(i * 2 + j), z + 0.06 * (i % 2)) for i in range(n + 1)])
    w.loft([r + [V(p.x - 0.45, p.y, p.z - 0.3) for p in reversed(r)] for r in rows], "falls")


def springpool(s):
    k, rng = s.k, s.rng
    k.loft([shore(1.25, 0), shore(1.20, 0.34), shore(1.10, 0.56), shore(1.04, 0.60), shore(0.99, 0.42), shore(0.90, 0.06)], "crackmud", caps=False)
    w = s.part("Water")
    w.loft([shore(1.005, 0.44), shore(0.7, 0.46), shore(0.35, 0.47), shore(0.03, 0.48)], "springpool")

    # the spring: four layers of sandstone, each set back from the one below
    slab(s, -13.0, 0.4, 6.1, 9.4, 0.0, 2.3, 15)
    slab(s, -14.1, 1.3, 4.9, 7.3, 2.1, 4.4)
    slab(s, -14.9, 2.0, 3.9, 5.5, 4.2, 6.5)
    slab(s, -15.9, 4.6, 2.7, 2.9, 6.3, 8.2, 11)
    y = 0.3
    w.lathe([(2.2, 6.4), (2.1, 6.70), (0, 6.76)], 14, "spring", at=(-14.2, y, 0), caps=False)
    for a in (1.9, 2.6, 3.3, 4.0, 4.7):                         # stones round the basin it wells up in
        s.rock((1.5, 1.2, 0.9), (-14.2 + math.cos(a) * 2.3, y + math.sin(a) * 2.3, 6.35), "srock", yaw=a)
    cascade(w, ((-12.9, 6.2), (-11.3, 6.84), (-10.75, 6.3), (-10.65, 5.4), (-10.6, 4.1)), y, 1.3, 1.5)
    cascade(w, ((-10.9, 3.9), (-9.5, 4.64), (-8.95, 4.2), (-8.85, 3.3), (-8.8, 2.0)), y, 1.6, 1.9)
    cascade(w, ((-9.0, 1.8), (-7.2, 2.54), (-6.65, 2.1), (-6.5, 1.3), (-6.45, 0.35)), y, 2.0, 2.4)
    for x, z, half, n in ((-10.3, 4.2, 1.3, 3), (-8.4, 2.1, 1.7, 4), (-6.0, 0.25, 2.3, 6)):
        for i in range(n):
            r = 0.5 + 0.12 * (i % 3)
            w.lathe([(r, 0), (r, 0.16), (r * 0.7, 0.34 + 0.06 * (i % 2)), (0, 0.42 + 0.08 * (i % 2))], 8, "foam", at=(x + 0.3 * (i % 2), y - half + 2 * half * i / (n - 1), z))

    # boulders at the foot of it, and flat stones to bask on
    for x, yy, a, b, c, yaw in ((-10.9, -8.7, 3.6, 2.8, 1.9, 0.4), (-7.6, -9.6, 2.2, 1.8, 1.2, 1.0), (-10.0, 9.6, 3.8, 3.0, 2.2, -0.5), (-6.6, 9.9, 2.0, 1.7, 1.1, 0.2), (-17.4, -6.6, 3.0, 2.6, 1.9, 0.8)):
        s.rock((a, b, c), (x, yy, 0), "srock", yaw=yaw)
    slab(s, 10.4, 3.6, 2.9, 2.1, 0.1, 1.15, 10)
    slab(s, 7.0, 5.3, 1.6, 1.3, 0.1, 0.85, 9)

    # the young baobab, holding on to the rock with its roots
    bx, by, bz = -15.9, 4.5, 8.0
    wood = "baobabwood"
    k.tube(P.sm([V(bx, by, bz - 0.8), V(bx + 0.1, by, bz + 2.4), V(bx + 0.5, by - 0.2, bz + 5.2), V(bx + 0.7, by - 0.2, bz + 7.8)]), [1.75, 1.85, 1.9, 1.85, 1.75, 1.55, 1.3, 1.0, 0.8, 0.6], wood, 12)
    for r, pts in ((0.72, ((-15.4, 4.2, 10.0), (-14.3, 3.6, 8.9), (-13.3, 3.2, 8.0), (-12.8, 3.3, 7.0), (-11.9, 3.5, 6.5), (-10.9, 3.9, 5.5), (-10.1, 4.3, 4.3), (-9.3, 4.7, 3.3), (-8.5, 5.2, 2.0))),
                   (0.66, ((-15.7, 5.0, 10.0), (-15.2, 6.4, 8.9), (-14.9, 7.5, 7.7), (-14.5, 7.9, 6.2), (-14.1, 8.5, 4.5), (-13.6, 9.0, 3.2), (-13.0, 9.8, 2.0), (-12.5, 10.6, 0.7), (-12.2, 11.0, -0.2))),
                   (0.50, ((-15.9, 4.0, 10.0), (-15.8, 2.8, 8.9), (-15.8, 1.8, 7.9), (-15.9, 1.0, 6.9), (-16.1, -0.6, 6.5), (-16.4, -2.2, 6.3)))):
        q = P.sm([V(*p) for p in pts])
        k.tube(q, [r * (1.1 - 0.8 * i / (len(q) - 1)) for i in range(len(q))], wood, 7)
    top = V(bx + 0.7, by - 0.2, 0)
    for a, L, z, r in ((0.2, 3.7, 17.6, 2.4), (1.5, 3.0, 17.0, 2.1), (2.8, 3.1, 17.8, 2.2), (4.0, 3.4, 16.8, 2.2), (5.2, 3.5, 17.2, 2.3)):
        p = top + SP.polar(a, L, z)
        k.tube([top + UP * (bz + 6.0), top + SP.polar(a, L * 0.45, z - 1.9), p], [0.56, 0.42, 0.16], wood, 6)
        s.g.puff(p + UP * 0.5, (r * 1.15, r * 1.15, r * 0.6), 3.2, 1.0)
    s.g.puff(top + UP * 19.2, (2.5, 2.5, 1.4), 3.2, 1.0)
    s.g.bake_puffs()

    # what grows here: papyrus on the tongue of mud and at the far end, dry grass and aloes round the rocks
    at = lambda a, q: (CX + math.cos(a) * RX * (bend(a) + q - 1), CY + math.sin(a) * RY * (bend(a) + q - 1))
    for a, q, h in ((5.02, 0.99, 6.6), (5.22, 0.93, 7.6), (5.38, 1.04, 6.0), (0.42, 1.0, 6.8), (0.60, 1.03, 7.8), (0.78, 1.0, 6.2), (2.35, 1.02, 5.6)):
        x, yy = at(a, q)
        WT.upright(s.g, "papyrus", ((x, yy, h, h * 0.85, 3),))
    SP.tufts(s, ((-16.6, -9.0, 3.6), (-8.0, -11.0, 3.0), (-7.6, 11.4, 3.2), (17.6, -5.6, 3.6), (14.6, 9.0, 3.4)), "grass_o")
    for x, yy, z, h in ((-17.4, -1.4, 6.4, 2.6), (-12.6, 7.0, 4.3, 2.4), (-11.4, -6.4, 2.2, 2.8)):
        SP.tuft_at(s, x, yy, z, h, "grass_o")
    SP.aloe(s, -12.4, -4.2, 4.35, 0.62)
    SP.aloe(s, -15.2, -8.9, 0.05, 0.9)


ZONES = {"SavannahPool": dict(SpringPool=springpool)}
