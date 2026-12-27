"""Zone 2 of World 2, Gem Tunnels: old mine tunnels with gold and gems in the walls.

Same rules as world1_props.py (a builder gets a Site; front faces -Y, 1 metre = 1 stud, base at z = 0).
Extra parts the game can find: "Gem" (the gems, so they can shine) and "Glow" (lantern flames).

Alex has trypophobia. Gems are therefore large and stand on their own or in twos and threes of clearly
different sizes, gold runs in broad bands, and nothing here has rows of small dots, rivets, holes or pits.
"""
import math

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import buildings as B
import small_assets as SA
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
from buildings import srgb

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar, lash = P.sm, P.sol, JP.polar, JP.lash
FRONT = Matrix.Rotation(math.pi / 2, 4, "X")                 # turns a lathe so that its axis points at the viewer


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def facet(N, seed=0.0):
    """One random number per flat face."""
    q = [N.math("ROUND", N.math("MULTIPLY", c, 9.0)) for c in (N.tnx, N.tny, N.tnz)]
    return N.white(N.combine(N.math("ADD", q[0], seed), q[1], q[2]))


def k_gem(N, c0, c1, c2):
    """Clear stone: every face its own shade, lighter towards the top, with soft light inside."""
    f = facet(N)
    n = N.vnoise(N.obj, 0.35, 2.0)
    v = N.math("ADD", N.math("MULTIPLY", f, 0.78), N.math("MULTIPLY", N.maprange(N.nz, -0.7, 0.9), 0.22))
    v = N.math("ADD", v, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.5), clamp=True)
    col = N.mix(N.maprange(v, 0.0, 0.55), srgb(c0), srgb(c1))
    return N.mix(N.maprange(v, 0.55, 1.0), col, srgb(c2))


def k_gold(N, c0=(196, 122, 34), c1=(250, 196, 72), c2=(255, 238, 160)):
    b, n = N.brush(0.4), N.vnoise(N.obj, 0.5, 2.0)
    v = N.math("ADD", N.math("MULTIPLY", N.maprange(N.nz, -0.8, 0.9), 0.55), N.math("MULTIPLY", facet(N, 4.0), 0.30))
    v = N.math("ADD", v, N.math("MULTIPLY", N.math("SUBTRACT", N.math("ADD", N.math("MULTIPLY", b, 0.5), N.math("MULTIPLY", n, 0.5)), 0.5), 0.7), clamp=True)
    return N.mix(N.maprange(v, 0.62, 0.95), N.mix(N.maprange(v, 0.05, 0.62), srgb(c0), srgb(c1)), srgb(c2))


def k_minerock(N, c0, c1, band):
    """Warm plum-brown mine rock with soft level layers."""
    b, top = N.brush(0.18), N.maprange(N.nz, -0.6, 0.95)
    v = N.math("ADD", N.math("MULTIPLY", top, 0.8), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    wob = N.vnoise(N.obj, 0.10, 2.0)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, 1.1), N.math("MULTIPLY", wob, 7.0)))
    return N.mix(N.maprange(s, 0.45, 1.0, 0.0, 0.30), col, srgb(band))


B.KINDS.update(gem_stone=k_gem, gem_gold=k_gold, gem_minerock=k_minerock)
GEMS = {
    "gem_ruby": ((190, 26, 66), (244, 66, 96), (255, 176, 176)),
    "gem_sapphire": ((34, 84, 206), (74, 152, 250), (184, 226, 255)),
    "gem_emerald": ((16, 144, 98), (58, 214, 136), (190, 255, 206)),
    "gem_amethyst": ((120, 58, 194), (184, 114, 246), (232, 200, 255)),
    "gem_topaz": ((226, 122, 30), (255, 184, 62), (255, 236, 164)),
    "gem_diamond": ((112, 176, 208), (186, 228, 244), (250, 255, 255)),
}
B.PAINTS.update({k: ("gem_stone", dict(c0=a, c1=b, c2=c)) for k, (a, b, c) in GEMS.items()})
B.PAINTS.update({
    "gem_gold": ("gem_gold", dict()),
    "gem_rock": ("gem_minerock", dict(c0=(98, 76, 78), c1=(182, 150, 132), band=(86, 66, 72))),
    "gem_rock_dark": ("gem_minerock", dict(c0=(74, 58, 64), c1=(132, 106, 100), band=(64, 50, 58))),
    "gem_pitwood": ("log", dict(c0=(116, 80, 54), c1=(178, 130, 86))),
    "gem_board": ("planks", dict(c0=(150, 106, 68), c1=(194, 146, 98), w=0.9, mode="h", gap=(92, 62, 44))),
    "gem_board_v": ("planks", dict(c0=(150, 106, 68), c1=(194, 146, 98), w=0.9, mode="v", gap=(92, 62, 44))),
    "gem_board_y": ("planks", dict(c0=(150, 106, 68), c1=(194, 146, 98), w=0.95, mode="y", gap=(92, 62, 44))),
    "gem_iron": sol((74, 78, 92), (116, 120, 136), 0.5), "gem_iron_light": sol((136, 142, 156), (196, 204, 212), 0.5),
    "gem_cart_red": ("planks", dict(c0=(166, 66, 52), c1=(200, 92, 70), w=0.95, mode="h", gap=(104, 42, 38), grain=0.6)),
    "gem_cart_blue": ("planks", dict(c0=(62, 104, 142), c1=(90, 138, 172), w=0.95, mode="h", gap=(38, 66, 98), grain=0.6)),
    "gem_ballast": ("gem_minerock", dict(c0=(88, 70, 72), c1=(154, 128, 114), band=(78, 62, 66))),
    "gem_lamp": sol((255, 196, 112), (255, 230, 176)),
})
for _k in GEMS:
    B.FINISH[_k] = dict(ao_amt=0.15, edge_amt=0.55, edge_r=0.07, top=0.05)
B.FINISH["gem_gold"] = dict(ao_amt=0.35, edge_amt=0.5, edge_r=0.10)
for _k in ("gem_pitwood", "gem_board", "gem_board_v", "gem_board_y"):
    B.FINISH[_k] = dict(edge_amt=0.10, edge_r=0.12)          # a bright edge on a thin post breaks up into dots
B.FINISH["gem_lamp"] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Gems, gold and other pieces used in many places
# ---------------------------------------------------------------------------

def along(d, c, spin=0.0):
    """A matrix standing at c whose Z runs along d."""
    d = Vector(d).normalized()
    return Matrix.Translation(c) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")


def crystal(s, key, c, d, L, r, sides=6, spin=None):
    """One big natural crystal standing at c, pointing along d."""
    rng = s.rng
    spin = rng.uniform(0, TAU) if spin is None else spin
    k = s.part("Gem")
    vs = k.lathe([(r * 0.86, -L * 0.18), (r, 0.08 * L), (r * 1.03, L * 0.64), (0, L)], sides, key, smooth_sides=False)
    a0 = rng.uniform(0, TAU)
    for v in vs:                                             # shoulders of unequal height, and a tip off the middle
        t = max(0.0, v.co.z / L - 0.3)
        a = math.atan2(v.co.y, v.co.x)
        if 0.5 < v.co.z / L < 0.8:
            v.co.z += L * 0.09 * math.cos(a - a0)
        v.co.x += r * 0.28 * t * math.cos(a0)
        v.co.y += r * 0.28 * t * math.sin(a0)
    M = along(d, c, spin)
    for v in vs:
        v.co = M @ v.co


GLOW = {"gem_ruby": "GlowPink", "gem_sapphire": "GlowCyan", "gem_emerald": "GlowGreen", "gem_amethyst": "GlowViolet", "gem_topaz": "GlowGold", "gem_diamond": "GlowIce"}


def heart(s, key, c):
    """A little block hidden inside a gem: the game puts a light of the gem's colour there."""
    s.part(GLOW[key]).box((0.4, 0.4, 0.4), c, "gem_lamp", 0)


def cutgem(s, key, c, r, d=UP, sides=8, spin=0.2):
    """A cut stone, table side along d; c is the middle of its girdle."""
    prof = [(0, -0.92 * r), (r * 0.55, -0.42 * r), (r, -0.04 * r), (r, 0.08 * r), (r * 0.80, 0.30 * r), (r * 0.56, 0.42 * r)]
    s.part("Gem").lathe(prof, sides, key, M=along(d, c, spin))


class Face:
    """The front of everything built so far: where is the surface at (x, z)?"""

    def __init__(self, s, y=-60.0):
        self.bvh, self.y = BVHTree.FromBMesh(s.k.bm), y

    def at(self, x, z):
        p, n, _, _ = self.bvh.ray_cast(V(x, self.y, z), V(0, 1, 0))
        return (p, n) if p is not None else (None, None)


def wallgem(s, face, x, z, key, L, r, lean=0.0, second=None, collar=True):
    """A crystal growing out of a wall, its foot held by rock. `second` is a smaller one leaning away from it."""
    p, n = face.at(x, z)
    if p is None:
        return
    d = (n * 0.35 + V(lean, -0.42, 0.95)).normalized()
    crystal(s, key, p, d, L, r)
    heart(s, key, p + d * L * 0.4)
    side = d.cross(UP).normalized()
    if second:
        e, q = second
        c, _ = face.at(x + e * r * 1.9, z - r * 0.7)
        if c is not None:
            crystal(s, key, c, (d + side * (-e if side.x < 0 else e) * 0.75 - UP * 0.15), L * q, r * q)
    if collar:
        for a, w in ((3.9, 1.5), (5.5, 1.2)):
            c = p + (side * math.cos(a) + d.cross(side) * abs(math.sin(a)) * (-1 if d.cross(side).z > 0 else 1)) * r * 1.15
            s.rock((r * w, r * 1.3, r * 1.0), (c.x, c.y + r * 0.2, max(0, c.z - r * 0.55)), "gem_rock")


def vein(s, face, pts, w, key="gem_gold", raise_=0.34):
    """A broad band of gold running over a wall through (x, z) points, w studs wide in the middle."""
    k, rng = s.k, s.rng
    P0 = sm([V(x, 0, z) for x, z in pts])
    P0 = [P0[i] for i in range(0, len(P0), 1)]
    rings, last = [], None
    n = len(P0)
    for i, p in enumerate(P0):
        t = (P0[min(i + 1, n - 1)] - P0[max(i - 1, 0)]).normalized()
        o = V(-t.z, 0, t.x)
        q = w * (0.16 + 0.84 * math.sin(math.pi * min(1, (i + 0.35) / (n - 0.3))) ** 0.55) * rng.uniform(0.8, 1.2) / 2
        hits = [face.at(*(lambda c: (c.x, c.z))(p + o * q * f)) for f in (-1, -0.45, 0.45, 1)]
        ys = [h[0].y for h in hits if h[0] is not None]
        if not ys:
            if len(rings) > 1:
                k.loft(rings, key)
            rings, last = [], None
            continue
        mid = sorted(ys)[len(ys) // 2]
        if last is not None and abs(mid - last) > 3.2:       # the wall steps back here: end the band and begin another
            if len(rings) > 1:
                k.loft(rings, key)
            rings = []
        last = mid
        ring = []
        for f, up, h in ((-1, -0.95, 0), (-0.45, raise_ * rng.uniform(0.8, 1.3), 1), (0.45, raise_ * rng.uniform(0.7, 1.2), 2), (1, -0.95, 3)):
            y = hits[h][0].y if hits[h][0] is not None else mid
            y = min(max(y, mid - 0.9), mid + 0.9)
            c = p + o * q * f
            ring.append(V(c.x, y - up, max(0.02, c.z)))
        ring.append(V(p.x, mid + 1.5, max(0.02, p.z)))
        rings.append(ring)
    if len(rings) > 1:
        k.loft(rings, key)


def nugget(s, c, r, key="gem_gold"):
    s.rock((r * 2.1, r * 1.8, r * 1.5), c, key, yaw=s.rng.uniform(0, 3), bevel=0.14)


def lantern(s, c, r=0.62, hang=0.0):
    """A miner's lantern; c is the middle of its foot. `hang` is the length of its chain."""
    k, c = s.k, Vector(c)
    k.lathe([(r * 1.15, 0), (r * 1.15, r * 0.3), (r * 0.8, r * 0.45)], 8, "gem_iron", at=c)
    s.part("Glow").lathe([(r * 0.6, r * 0.42), (r * 0.82, r * 0.9), (r * 0.8, r * 1.6), (r * 0.5, r * 2.1)], 8, "gem_lamp", at=c)
    k.lathe([(r * 1.2, r * 2.0), (r * 1.1, r * 2.2), (r * 0.5, r * 2.75), (r * 0.3, r * 2.9), (0, r * 2.95)], 8, "gem_iron", at=c)
    for i in range(4):
        d = polar(TAU * (i + 0.5) / 4, r * 0.98)
        k.beam(c + d + UP * r * 0.2, c + d + UP * r * 2.1, r * 0.16, r * 0.16, d, "gem_iron", 0.02)
    if hang:
        k.tube([c + UP * r * 2.9, c + UP * (r * 2.9 + hang)], 0.09, "gem_iron", 5)


def post(k, a, b, r, key="gem_pitwood", sides=9):
    """A round pit prop, a little thicker at its foot."""
    k.tube([a, Vector(a).lerp(Vector(b), 0.5), b], [r * 1.08, r, r * 0.94], key, sides)


def timberset(s, half, h, r=0.95, y=0.0, over=2.0, braces=True, lean=0.06):
    """Two props and a cap: the frame that holds up a mine tunnel."""
    k = s.k
    for e in (-1, 1):
        post(k, (e * (half + r + h * lean), y, 0), (e * (half + r), y, h + 0.2), r)
        if braces:
            a = h * 0.17
            k.beam((e * (half + r), y, h - a * 1.5), (e * (half + r - a * 1.6), y, h + 0.3), r * 1.0, r * 1.0, (0, -1, 0), "gem_pitwood", 0.10)
        lash(k, (e * (half + r), y, h + r * 0.1), (0, 0, 1), r * 1.12, 0.7)
    k.tube([(-half - r - over, y, h + r), (0, y, h + r * 1.06), (half + r + over, y, h + r)], [r * 1.0, r * 1.06, r * 1.0], "gem_pitwood", 10)


def ingot(k, c, rz=0.0, L=2.0, w=0.95, h=0.62):
    M = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Z")
    k.loft([[M @ V(x * L / 2 * q, y * w / 2 * q, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, z in ((1, 0), (0.80, h))], "gem_gold", bevel=0.05)


def track(k, y0, y1, gauge=4.4, z=0.0, step=2.6, x=0.0):
    """Rails on sleepers, running along Y."""
    n = max(2, round((y1 - y0) / step))
    for i in range(n):
        y = y0 + (i + 0.5) * (y1 - y0) / n
        k.box((gauge + 2.2, 1.05, 0.42), (x, y, z + 0.21), "gem_board", 0.07, rz=0.05 * math.sin(i * 2.1))
    for e in (-1, 1):
        k.box((0.44, y1 - y0, 0.2), (x + e * gauge / 2, (y0 + y1) / 2, z + 0.5), "gem_iron", 0.04)
        k.box((0.26, y1 - y0, 0.42), (x + e * gauge / 2, (y0 + y1) / 2, z + 0.74), "gem_iron_light", 0.05)


def cart(s, paint, z=0.95, tilt=0.0, at=(0, 0, 0), L=7.2, W=4.6, H=3.1):
    """A mine cart standing on rails that run along Y; its long side faces X. Returns its matrix and the height of its rim."""
    k = s.k
    M = Matrix.Translation(at) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Translation((0, 0, z))

    def ring(w, l, zz):
        return [M @ V(x * w / 2, y * l / 2, zz) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b = 1.15
    k.loft([ring(W * 0.72, L * 0.80, b), ring(W, L, b + H), ring(W - 0.5, L - 0.5, b + H), ring(W * 0.72 - 0.4, L * 0.80 - 0.4, b + 0.9)], paint, bevel=0.06)
    for q, h0, h1, d in ((1.0, H - 0.42, H + 0.16, 0.16), (0.80, 0.18, 0.62, 0.16)):          # iron bands round the rim and the foot
        f = lambda hh, dd: ring((W * (0.72 + 0.28 * hh / H)) + dd * 2, (L * (0.80 + 0.20 * hh / H)) + dd * 2, b + hh)
        k.loft([f(h0, 0.0), f(h0, d), f(h1, d), f(h1, -0.2)], "gem_iron", caps=False)
    for e in (-1, 1):
        for y in (-1, 1):                                    # corner straps
            p0, p1 = V(e * W * 0.36, y * L * 0.40, b + 0.1), V(e * W * 0.5, y * L * 0.5, b + H)
            k.beam(M @ p0, M @ p1, 0.62, 0.62, (e, y, 0), "gem_iron", 0.08)
        k.beam(M @ V(e * 1.35, -L * 0.42, 0.95), M @ V(e * 1.35, L * 0.42, 0.95), 0.5, 0.55, (0, 0, 1), "gem_pitwood", 0.06)
    for y in (-1, 1):
        k.tube([M @ V(-2.35, y * L * 0.27, 0.72), M @ V(2.35, y * L * 0.27, 0.72)], 0.2, "gem_iron", 8)
        for e in (-1, 1):
            R = M @ Matrix.Translation((e * 2.2, y * L * 0.27, 0.72)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y")
            k.lathe([(0.98, -0.42), (0.98, -0.28), (0.74, -0.24), (0.74, 0.18), (0.5, 0.24), (0.42, 0.12), (0.26, 0.12), (0.22, 0.34), (0, 0.36)], 14, "gem_iron_light", M=R)
    return M, b + H


def massif(s, stones, key="gem_rock"):
    for x, y, z, a, b, c, *t in stones:
        s.rock((a, b, c), (x, y, z), key, tilt=t[0] if t else 0.0, bevel=0.07)


# ===========================================================================
# The walls
# ===========================================================================

def gemwall_a(s):
    """Rock wall with one river of gold and a ruby."""
    massif(s, ((-13, 0, 0, 14, 12, 17), (0, 1.5, 0, 16, 13, 23), (13, 0.5, 0, 14, 12, 19), (-8, 2, 13, 14, 12, 11), (7.5, 2.5, 15, 15, 12, 11), (-16, -3.5, 0, 7, 6, 7), (4, -4.6, 0, 9, 6, 6), (17, -3, 0, 6, 6, 9)))
    f = Face(s)
    vein(s, f, ((-18, 8.5), (-13, 12.5), (-7, 11.0), (-1, 14.5), (5, 19.0), (9, 23.5)), 2.6)
    vein(s, f, ((-1, 14.5), (5, 12.0), (11, 13.5), (17, 11.0)), 1.7)
    wallgem(s, f, -4.0, 6.6, "gem_ruby", 9.4, 2.4, lean=0.15, second=(-1, 0.55))
    s.weight = 0.8


def gemwall_b(s):
    """A narrow wall held up by timbers, with a single great emerald between the props."""
    massif(s, ((-8.5, 1, 0, 13, 12, 20), (7.5, 1, 0, 14, 12, 18), (0, 2.5, 12, 17, 12, 13), (0, 1.6, 0, 10, 9, 14), (-12.5, -3.6, 0, 6, 6, 6), (12, -3.8, 0, 7, 6, 5)))
    f = Face(s)
    wallgem(s, f, 0.4, 6.4, "gem_emerald", 10.0, 2.8, lean=-0.1)
    vein(s, f, ((-12, 18.5), (-7, 16.5), (-1, 19.5), (5, 17.0), (11, 14.5)), 2.2)
    k = s.k
    for e in (-1, 1):
        post(k, (e * 8.3, -7.6, 0), (e * 7.6, -7.0, 14.6), 0.95)
        k.beam((e * 7.6, -7.1, 10.6), (e * 4.4, -7.1, 14.8), 0.9, 0.9, (0, -1, 0), "gem_pitwood", 0.1)
        lash(k, (e * 7.62, -7.0, 13.5), (0, 0, 1), 1.04, 0.7)
    k.tube([(-10.8, -7.0, 15.3), (0, -7.0, 15.5), (10.8, -7.0, 15.2)], [0.96, 1.04, 0.96], "gem_pitwood", 10)
    lantern(s, (-5.0, -7.2, 10.4), 0.62, hang=2.6)
    s.weight = 0.85


def gemwall_c(s):
    """A wide wall: gold running down from the roof, a sapphire on one side, an amethyst on the other."""
    massif(s, ((-18, 0, 0, 13, 12, 18), (-6, 1.6, 0, 15, 13, 24), (8, 0.8, 0, 16, 12, 18), (19.5, 0, 0, 12, 12, 21), (-13, 2.4, 14, 14, 12, 11), (3, 2.8, 15, 15, 12, 12), (15, 2.4, 14, 14, 11, 10),
               (-22, -3.6, 0, 6, 6, 6), (0.5, -4.6, 0, 8, 6, 5), (13, -4.2, 0, 7, 6, 7)))
    f = Face(s)
    vein(s, f, ((-9, 25), (-6, 20), (-7.5, 14.5), (-3, 9.5), (-4, 3.5)), 2.8)
    vein(s, f, ((3, 24), (8, 19.5), (13, 17.5), (20, 19)), 2.0)
    wallgem(s, f, -16.0, 9.2, "gem_sapphire", 10.0, 2.6, lean=-0.1, second=(1, 0.52))
    wallgem(s, f, 9.6, 9.8, "gem_amethyst", 9.0, 2.4, lean=0.2)
    s.weight = 0.75


def motherlode(s):
    """The zone's landmark: the great sapphire the miners never got out, with gold running to it from every side."""
    massif(s, ((-23, 0, 0, 15, 13, 22), (-10, 3.0, 0, 17, 13, 17), (10, 3.0, 0, 17, 13, 16), (23, 0, 0, 15, 13, 24), (0, 5.5, 0, 24, 11, 24), (0, 5.5, 20, 26, 11, 16), (-15, 5.0, 8, 15, 11, 14), (15, 5.0, 8, 15, 11, 14), (-17, 2, 17, 17, 13, 14), (17, 2, 18, 17, 13, 13),
               (-6, 3, 24, 17, 13, 11), (7, 3, 25, 16, 13, 11), (0, 3.6, 32, 15, 11, 6), (-29, -3, 0, 7, 7, 9), (29, -3.4, 0, 7, 7, 8), (-15.5, -5.5, 0, 9, 7, 5), (16, -5.6, 0, 9, 7, 6)))
    f = Face(s)
    for pts, w in ((((-29, 15), (-22, 18), (-14, 15.5), (-6, 17)), 3.0), (((29, 21), (22, 18.5), (15, 20.5), (6, 18)), 3.0), (((-14, 30), (-9, 27.5), (-6, 23.5), (-3, 21)), 2.6),
                   (((14, 32), (10, 28.5), (6, 26.0), (3.5, 22)), 2.6), (((-24, 7), (-17, 9.5), (-10, 8), (-4, 10.5)), 2.2), (((25, 8), (18, 10.5), (11, 8.5), (5, 10.5)), 2.2)):
        vein(s, f, pts, w)
    crystal(s, "gem_sapphire", V(0, 1.5, 5.2), V(0.06, -0.34, 1), 19.0, 5.0, sides=8, spin=0.2)
    heart(s, "gem_sapphire", V(0.4, -1.4, 13.0))
    crystal(s, "gem_sapphire", V(-7.4, -2.6, 3.0), V(-0.5, -0.36, 1), 9.6, 2.3)
    crystal(s, "gem_sapphire", V(8.0, -2.2, 3.0), V(0.62, -0.3, 1), 7.2, 1.8)
    for x, y, a, b, c in ((-4.4, -4.6, 7.6, 6.0, 5.6), (4.8, -4.8, 7.8, 6.2, 5.0), (0.2, -6.0, 5.6, 4.6, 3.6), (-9.8, -5.8, 5.6, 5.0, 3.8), (10.6, -5.6, 5.4, 5.0, 3.6)):
        s.rock((a, b, c), (x, y, 0), "gem_rock")
    k = s.k                                                  # the miners' scaffold beside it
    x0, x1, y0, y1 = 17.5, 27.5, -13.0, -8.0
    for x in (x0, x1):
        for y in (y0, y1):
            post(k, (x, y, 0), (x, y, 15.6 if y == y1 else 12.6), 0.5)
    for z in (6.4, 12.0):
        k.box((x1 - x0 + 2.2, y1 - y0 + 1.6, 0.42), ((x0 + x1) / 2, (y0 + y1) / 2, z), "gem_board_y", 0.08)
        for y in (y0, y1):
            k.beam((x0 - 0.9, y, z - 0.5), (x1 + 0.9, y, z - 0.5), 0.55, 0.55, (0, 0, 1), "gem_pitwood", 0.06)
    for a, b in (((x0, y0 - 0.45, 0.6), (x1, y0 - 0.45, 5.8)), ((x1, y0 - 0.45, 6.9), (x0, y0 - 0.45, 11.4))):
        k.beam(a, b, 0.5, 0.3, (0, -1, 0), "gem_pitwood", 0.05)
    k.beam((x0 - 0.8, y1 + 0.2, 15.0), (x1 + 0.8, y1 + 0.2, 15.0), 0.5, 0.4, (0, -1, 0), "gem_pitwood", 0.05)
    ladder(k, (x0 - 2.0, y0 - 2.4, 0), (x0 - 1.0, y0 + 0.2, 14.0))
    lantern(s, (x1 - 1.2, y0 + 1.0, 12.2), 0.7)
    lantern(s, (x0 + 1.0, y0 + 0.6, 6.6), 0.6)
    s.weight = 0.7


def ladder(k, a, b, w=1.9):
    a, b = Vector(a), Vector(b)
    for e in (-1, 1):
        k.beam(a + V(e * w / 2, 0, 0), b + V(e * w / 2, 0, 0), 0.34, 0.34, (0, -1, 0), "gem_pitwood", 0.05)
    n = round((b - a).length / 1.7)
    for i in range(n):
        p = a.lerp(b, (i + 0.7) / n)
        k.beam(p - V(w / 2, 0, 0), p + V(w / 2, 0, 0), 0.26, 0.26, (0, 0, 1), "gem_pitwood", 0.04)


def strongroom(s):
    """Where the miners kept their gold: iron-bound doors in the rock, one standing open."""
    k = s.k
    massif(s, ((-15, 0, 0, 13, 13, 19), (15, 0, 0, 13, 13, 18), (0, 2, 15.5, 25, 13, 10), (-10, 2, 14, 13, 12, 10), (11, 2, 13.5, 13, 12, 10), (-20, -4, 0, 6, 6, 6), (20, -4, 0, 6, 6, 8)))
    f = Face(s)
    vein(s, f, ((-18, 13), (-12, 17), (-5, 19.5), (3, 18.5), (10, 20.5), (17, 14)), 2.3)
    k.box((17, 0.8, 16.6), (0, 3.2, 8.2), "gem_rock_dark", 0.1)                            # the back of the room
    k.box((17, 9, 0.3), (0, -1.2, 0.15), "gem_board_y", 0.05)
    y = -6.6
    for e in (-1, 1):
        k.box((1.9, 2.4, 14.6), (e * 8.6, y, 7.3), "gem_board_v", 0.18)
        k.box((2.3, 2.8, 1.6), (e * 8.6, y, 0.8), "gem_iron", 0.14)
    k.box((21.4, 2.7, 2.1), (0, y, 15.4), "gem_board", 0.2)
    for e, a in ((-1, 0.0), (1, 1.95)):                      # the doors; the right one is open
        M = Matrix.Translation((e * 7.6, y - 0.5, 0)) @ Matrix.Rotation(e * a, 4, "Z")
        k.box((7.4, 0.85, 13.8), (-e * 3.75, 0, 7.2), "gem_board_v", 0.12, M=M)
        for z in (2.6, 7.2, 11.8):
            k.box((7.5, 1.15, 0.95), (-e * 3.75, 0, z), "gem_iron", 0.1, M=M)
    k.tube([V(math.cos(TAU * i / 12) * 0.95 - 1.7, y - 1.35, 7.2 - 1.0 + math.sin(TAU * i / 12) * 0.95) for i in range(12)], 0.19, "gem_iron_light", 6, closed=True)
    for n, (z, cols) in enumerate(((0.3, 3), (0.94, 2), (1.58, 1))):                   # one neat pyramid of bars
        for i in range(cols):
            ingot(k, V(3.4 + (i - (cols - 1) / 2) * 1.45, -1.4, z), math.pi / 2, L=3.0, w=1.3, h=0.64)
    k.box((3.2, 3.2, 1.6), (4.2, 1.3, 1.1), "gem_board", 0.1)
    cutgem(s, "gem_ruby", V(4.2, 1.3, 2.95), 1.25)
    lantern(s, (0.6, -2.2, 10.8), 0.62, hang=3.4)
    s.weight = 0.8


# ===========================================================================
# Over the trail
# ===========================================================================

def tunnelframe(s):
    """A run of three timber sets with boards over them: a piece of the old main tunnel, big enough to lead anything under."""
    k = s.k
    for y in (-7.0, 0, 7.0):
        timberset(s, 13.0, 24.0, 1.25, y, over=2.4)
    for x in (-13.0, -9.0, -3.6, 1.4, 6.6, 12.2):            # lagging boards, some gone
        L, y = (18.0, 0.0) if x not in (-3.6, 6.6) else (10.5, -3.4 if x < 0 else 3.6)
        k.box((3.0, L, 0.42), (x, y, 26.9), "gem_board_y", 0.08, rz=0.015 * math.sin(x))
    for e in (-1, 1):
        k.beam((e * 15.6, -9.0, 6.4), (e * 15.6, 9.0, 6.4), 0.8, 0.5, (e, 0, 0), "gem_pitwood", 0.07)
        for x, y, a, b, c in ((17.6, -5.6, 6, 5.6, 5), (18.6, 3.0, 6.4, 7, 7.4)):
            s.rock((a, b, c), (e * x, y, 0), "gem_rock")
        lantern(s, (e * 7.4, -7.0, 17.6), 0.85, hang=4.9)
    crystal(s, "gem_topaz", V(18.2, 2.4, 6.0), V(-0.12, -0.45, 1), 5.4, 1.4)
    s.weight = 1.0


def gemarch(s):
    """A natural arch of rock with gold through it and one ruby for a keystone."""
    k = s.k
    for e in (-1, 1):
        z = 0.0
        for i, (w, h) in enumerate(((10.5, 8.5), (8.8, 8.0), (8.6, 7.4))):
            s.rock((w, 10.0 - i * 0.7, h + 1.4), (e * (17.0 - 0.9 * i), 0, max(0, z - 0.7)), "gem_rock", bevel=0.08)
            z += h
        s.rock((7, 6, 5), (e * 22.0, -3.6, 0), "gem_rock")
        s.rock((5, 5, 3.4), (e * 20.4, 4.6, 0), "gem_rock")
    for x, z, a, b, c in ((-11.6, 21.6, 11, 9.6, 8.0), (11.6, 21.4, 11, 9.6, 8.2), (-4.6, 24.6, 10.5, 9.2, 7.2), (4.8, 24.6, 10.5, 9.4, 7.0)):
        s.rock((a, b, c), (x, 0, z), "gem_rock", bevel=0.09)
    f = Face(s)
    vein(s, f, ((-19, 3), (-17, 10), (-15, 17), (-11.5, 25), (-5, 28.4)), 2.3)
    vein(s, f, ((19, 4), (16.6, 11), (15.4, 18), (11, 25.5), (5, 28.6)), 2.3)
    y = min(p.y for p in (f.at(x, z)[0] for x in (-2.5, 0, 2.5) for z in (26.0, 27.6, 29.4)) if p is not None)
    cutgem(s, "gem_ruby", V(0, y - 0.3, 27.6), 3.3, V(0, -1, 0.05), sides=8, spin=TAU / 16)
    heart(s, "gem_ruby", V(0, y, 27.6))
    k.tube([V(math.cos(TAU * i / 16) * 3.35, y + 0.1, 27.6 + math.sin(TAU * i / 16) * 3.35) for i in range(16)], 0.52, "gem_gold", 7, closed=True)
    s.weight = 0.7


# ===========================================================================
# On the floor of the tunnel
# ===========================================================================

def gemcart(s):
    """A cart with three great gems in it."""
    k = s.k
    track(k, -6.5, 6.5)
    M, top = cart(s, "gem_cart_red")
    k.box((3.7, 6.2, 0.6), (0, 0, top - 1.1), "gem_ballast", 0.1, M=M)
    cutgem(s, "gem_sapphire", M @ V(0.1, -1.6, top + 0.15), 1.75, V(0.35, -0.55, 1))
    cutgem(s, "gem_ruby", M @ V(-0.2, 1.75, top + 0.05), 1.45, V(-0.55, 0.2, 1), spin=0.5)
    s.weight = 1.1


def goldcart(s):
    """A cart heaped with ore: a few big lumps of gold in rock."""
    k = s.k
    track(k, -6.5, 6.5)
    M, top = cart(s, "gem_cart_blue")
    for x, y, a, b, c, kk in ((0, -1.9, 3.6, 3.0, 2.2, "gem_rock"), (0.2, 1.9, 3.5, 3.1, 2.0, "gem_rock"), (-0.1, 0.1, 3.0, 3.0, 3.1, "gem_gold")):
        s.rock((a, b, c), M @ V(x, y, top - 1.0), kk, bevel=0.12)
    s.rock((1.9, 1.8, 1.4), (4.6, -3.2, 0), "gem_gold", bevel=0.14)
    s.weight = 1.1


def tippedcart(s):
    """A cart that left the rails, its emerald beside it."""
    M, top = cart(s, "gem_cart_red", z=0.0, tilt=1.42, at=(-1.2, 0, 2.45))
    crystal(s, "gem_emerald", V(5.4, -1.0, 1.0), V(0.8, -0.5, 0.42), 4.6, 1.25)
    s.rock((3.4, 3.0, 1.7), (4.2, 1.9, 0), "gem_rock")
    s.rock((2.2, 2.0, 1.2), (3.4, -2.9, 0), "gem_gold", bevel=0.14)
    s.weight = 1.1


def rails(s):
    """12 studs of track; pieces laid end to end make a line."""
    track(s.k, -6.0, 6.0, step=2.4)


def railsend(s):
    """Where a line stops: a buffer of heavy timber."""
    k = s.k
    track(k, -6.0, 3.0, step=2.4)
    for e in (-1, 1):
        k.box((1.0, 1.0, 4.2), (e * 2.2, 3.4, 2.1), "gem_board_v", 0.1)
        k.beam((e * 2.2, 6.6, 0.2), (e * 2.2, 3.6, 3.6), 0.8, 0.8, (0, 0, 1), "gem_pitwood", 0.08)
    k.box((7.0, 1.0, 1.5), (0, 2.5, 3.2), "gem_cart_red", 0.12)
    s.rock((3.2, 3.0, 2.0), (-4.6, 5.0, 0), "gem_rock")
    s.rock((2.4, 2.4, 1.5), (4.2, 5.4, 0), "gem_rock")


def gemlift(s):
    """A timber crane with a diamond as tall as a man in its sling."""
    k = s.k
    k.box((11, 9, 0.7), (2.0, 0, 0.35), "gem_board_y", 0.1)
    for y in (-3.4, 3.4):
        k.beam((-3.2, y, 0.95), (7.2, y, 0.95), 1.0, 0.7, (0, 0, 1), "gem_pitwood", 0.08)
    post(k, (4.4, 0, 0.6), (4.4, 0, 17.4), 0.95)
    for a, b in (((-1.6, 0, 1.0), (4.0, 0, 8.4)), ((4.4, -3.6, 1.0), (4.4, -0.3, 7.6)), ((4.4, 3.6, 1.0), (4.4, 0.3, 7.6))):
        k.beam(a, b, 0.75, 0.75, (0, 0, 1), "gem_pitwood", 0.08)
    a, b = V(6.6, 0, 13.0), V(-7.4, 0, 18.4)                 # the boom
    k.beam(a, b, 1.0, 1.1, (0, 0, 1), "gem_pitwood", 0.1)
    lash(k, V(4.4, 0, 13.9), (0, 0, 1), 1.12, 1.6)
    k.tube([(4.4, 0, 17.2), b + UP * 0.6], 0.13, "rope", 6)
    for c, r in ((b + V(0.4, 0, -0.7), 0.85),):              # pulley
        k.lathe([(r, -0.3), (r * 0.8, 0), (r, 0.3)], 14, "gem_iron_light", M=Matrix.Translation(c) @ FRONT)
    hook = V(b.x - 0.4, 0, 10.6)
    k.tube([b + V(-0.4, 0, -0.8), hook], 0.15, "rope", 6)
    g = V(hook.x, 0, 6.6)
    cutgem(s, "gem_diamond", g, 2.9, V(0.05, -0.12, 1))
    heart(s, "gem_diamond", g - UP * 0.3)
    for e in (-1, 1):                                        # the sling
        k.tube([hook, g + V(e * 2.55, 0, 1.4), g + V(e * 2.95, 0, 0.0), g + V(e * 1.7, 0, -1.6), g + V(0, 0, -2.8)], 0.17, "rope", 6)
        k.tube([hook, g + V(0, e * 2.55, 1.4), g + V(0, e * 2.95, 0.0), g + V(0, e * 1.7, -1.6), g + V(0, 0, -2.8)], 0.17, "rope", 6)
    k.lathe([(0.45, 0), (0.6, 0.5), (0.3, 0.9), (0, 1.0)], 8, "gem_iron", at=hook - UP * 0.2)
    M = Matrix.Translation((6.0, 0, 3.4)) @ FRONT             # winch
    k.lathe([(1.35, -2.0), (1.35, -1.7), (0.85, -1.6), (0.85, 1.6), (1.35, 1.7), (1.35, 2.0)], 14, "gem_board_v", M=M)
    k.lathe([(1.05, -1.2), (1.12, 0), (1.05, 1.2)], 14, "rope", M=M, caps=False)
    for y in (-2.4, 2.4):
        k.box((1.1, 0.55, 3.9), (6.0, y, 2.2), "gem_board_v", 0.08)
    k.beam((6.0, -3.1, 3.4), (7.0, -3.1, 4.9), 0.35, 0.35, (0, -1, 0), "gem_iron", 0.05)
    k.tube([(7.0, -3.0, 4.9), (7.0, -4.2, 4.9)], 0.2, "gem_pitwood", 7)
    lantern(s, (2.6, -3.6, 0.72), 0.7)
    s.weight = 1.0


def gemstand(key, L, r, lean, second=None, gold=False):
    """A great crystal standing up out of a foot of rock."""
    def fn(s):
        crystal(s, key, V(0, 0, 1.0), V(lean, -0.12, 1), L, r, sides=7 if r > 2 else 6)
        heart(s, key, V(lean, -0.12, 1).normalized() * L * 0.45 + UP)
        if second:
            e, q = second
            crystal(s, key, V(e * r * 1.75, -0.7, 0.7), V(e * 0.62, -0.25, 1), L * q, r * q)
        for x, y, a, b, c in ((-1.0, -1.05, 1.9, 1.5, 1.35), (1.05, -0.85, 1.7, 1.6, 1.05), (0.1, 1.15, 2.4, 1.5, 1.6)):
            s.rock((r * a, r * b, r * c), (x * r, y * r, 0), "gem_rock")
        if gold:
            nugget(s, V(-r * 1.9, -r * 1.3, 0), r * 0.42)
    return fn


def goldrock(s):
    """A boulder with a band of gold round it."""
    massif(s, ((0, 0, 0, 9.0, 7.6, 7.4), (5.0, -1.6, 0, 4.4, 4.0, 3.4), (-4.4, 1.6, 0, 5.0, 4.6, 4.4)))
    f = Face(s)
    vein(s, f, ((-5.6, 2.0), (-2.6, 4.0), (0.4, 3.4), (3.0, 5.2)), 1.7)


def rubble(s):
    """Fallen stones, one of them gold."""
    massif(s, ((-2.6, 0.4, 0, 3.8, 3.2, 2.2), (0.9, 0.9, 0, 4.2, 3.4, 2.9), (3.6, -0.7, 0, 2.8, 2.6, 1.5)))
    nugget(s, V(-0.4, -1.9, 0), 0.85)


def pebbles(s):
    """Flat stones for the floor: three, of three sizes."""
    massif(s, ((-1.3, 0.2, 0, 2.6, 2.1, 0.75), (1.1, 0.6, 0, 1.8, 1.5, 0.6), (0.6, -1.1, 0, 1.2, 1.0, 0.45)))


def pillar(s):
    """A column the miners left standing to hold the roof: 34 studs, so that it reaches into the ceiling."""
    z = 0.0
    for i, (w, h) in enumerate(((11.5, 9.0), (9.2, 9.0), (8.8, 8.6), (11.0, 9.4))):
        s.rock((w, w * 0.95, h + 1.6), (0.4 * math.sin(i * 2.0), 0, max(0, z - 0.8)), "gem_rock", bevel=0.07)
        z += h
    for x, y, a, c in ((-5.4, -2.6, 5, 4), (5.0, -3.4, 4.4, 3)):
        s.rock((a, a, c), (x, y, 0), "gem_rock")
    f = Face(s)
    vein(s, f, ((-3.6, 4), (0.5, 9), (-1.2, 15), (2.4, 21), (1.6, 25.5)), 2.1)
    k = s.k
    y = min(p.y for p in (f.at(-2.6, z)[0] for z in (11.5, 12.8)) if p is not None)
    lantern(s, (-2.6, y - 1.8, 8.6), 0.7, hang=2.2)
    k.beam((-2.6, y + 0.8, 12.8), (-2.6, y - 2.2, 12.8), 0.5, 0.5, (0, 0, 1), "gem_iron", 0.05)
    s.weight = 0.8


def spire(s, up=True):
    """A stalagmite, or one hanging from the roof (its tip is then at z = 0)."""
    n, Ht = 5, 15.0
    z = 0.0
    for i in range(n):
        h = Ht / n
        w = (6.4 * (1 - i / n) + 1.0) if up else (6.4 * (i / n) + 1.4)
        s.rock((w, w * 0.92, h + 1.1), (0.35 * math.sin(i * 1.7), 0.3 * math.cos(i * 2.1), max(0, z - 0.4)), "gem_rock", bevel=0.12)
        z += h


def hangingspire(s):
    spire(s, False)
    for x, z0, r in ((3.9, 6.4, 3.0),):
        z = z0
        for i in range(3):
            s.rock((r * (0.45 + 0.35 * i), r * (0.42 + 0.35 * i), 3.6), (x, 0.8, z), "gem_rock", bevel=0.12)
            z += 2.9


def sluice(s):
    """A washing trough: water runs down it over the gold."""
    k = s.k
    a, b = V(-6.8, 0, 5.4), V(6.4, 0, 2.6)
    d = (b - a).normalized()
    n = V(-d.z, 0, d.x)
    for e in (-1, 1):
        k.beam(a + V(0, e * 1.7, 0.7), b + V(0, e * 1.7, 0.7), 1.9, 0.35, (0, e, 0), "gem_pitwood", 0.06)
    k.beam(a, b, 3.3, 0.35, n, "gem_pitwood", 0.05)
    s.part("Water").beam(a + n * 0.5, b + n * 0.5, 3.0, 0.3, n, "pond", 0.02)
    for x in (-5.4, 0, 5.0):
        zz = a.z + (x - a.x) * d.z / d.x
        for e in (-1, 1):
            k.beam((x, e * 2.5, 0), (x, e * 1.8, zz + 0.9), 0.5, 0.5, (1, 0, 0), "gem_pitwood", 0.06)
        k.beam((x, -2.6, zz - 0.5), (x, 2.6, zz - 0.5), 0.45, 0.45, (0, 0, 1), "gem_pitwood", 0.05)
    k.lathe([(2.3, 0), (2.6, 2.1), (2.3, 2.1), (2.1, 1.3)], 14, "gem_board_v", at=(8.4, 0, 0))
    k.lathe([(2.42, 0.45), (2.52, 0.95)], 14, "gem_iron", at=(8.4, 0, 0), caps=False)
    s.part("Water").lathe([(2.15, 1.45), (0, 1.5)], 14, "pond", at=(8.4, 0, 0))
    nugget(s, V(8.0, -0.2, 0.9), 0.9)
    s.rock((1.7, 1.5, 1.0), a.lerp(b, 0.42) + V(0, 0.3, 0.15), "gem_gold", bevel=0.14)


def goldstack(s):
    """Bars of gold on a pallet."""
    k = s.k
    for y in (-1.7, 1.7):
        k.box((6.4, 0.7, 0.45), (0, y, 0.22), "gem_board", 0.05)
    k.box((6.6, 4.8, 0.35), (0, 0, 0.62), "gem_board_y", 0.06)
    z = 0.8
    for rows, turn in ((3, 0), (2, 1), (1, 0)):
        for i in range(rows):
            o = (i - (rows - 1) / 2) * 1.55
            ingot(k, V(0, o, z) if not turn else V(o, 0, z), 0 if not turn else math.pi / 2, L=4.4 if not turn else 3.8, w=1.42, h=0.95)
        z += 0.95


def gemscale(s):
    """The assayer's scale: one emerald weighs more than the gold."""
    k = s.k
    k.box((4.2, 3.2, 3.4), (0, 0.2, 1.7), "gem_board", 0.12)
    k.box((8.8, 4.0, 0.5), (0, 0.2, 3.6), "gem_board_y", 0.1)
    k.lathe([(1.0, 0), (0.9, 0.3), (0.3, 0.6), (0.24, 4.0), (0.42, 4.4), (0, 4.7)], 10, "brass", at=(0, 0.2, 3.85))
    a, b = V(-3.0, 0.2, 7.3), V(3.0, 0.2, 8.7)
    k.beam(a, b, 0.34, 0.34, (0, -1, 0), "brass", 0.06)
    for p, z in ((a, 4.35), (b, 5.75)):
        k.lathe([(0.4, -0.22), (1.35, 0.0), (1.45, 0.25), (1.2, 0.12), (0, 0.02)], 14, "brass", at=(p.x, p.y, z))
        for i in range(3):
            k.tube([p, V(p.x, p.y, z + 0.2) + polar(TAU * i / 3 + 0.5, 1.35)], 0.06, "brass", 4)
    cutgem(s, "gem_emerald", V(a.x, a.y, 5.35), 1.0, V(0.1, -0.35, 1))
    ingot(k, V(b.x, b.y, 5.85), 0.3, L=1.7, w=0.8, h=0.5)


def lanternpost(s):
    k = s.k
    post(k, (0, 0, 0), (0, 0, 10.4), 0.5)
    k.beam((-0.6, 0, 9.4), (3.2, 0, 9.4), 0.5, 0.5, (0, -1, 0), "gem_pitwood", 0.06)
    k.beam((0.2, 0, 7.4), (2.2, 0, 9.2), 0.4, 0.4, (0, -1, 0), "gem_pitwood", 0.05)
    lantern(s, (2.6, 0, 6.2), 0.78, hang=0.75)
    for x, y, a, c in ((-0.9, -0.5, 1.9, 1.2), (0.9, 0.3, 1.8, 0.9), (0.0, 1.0, 1.6, 1.0)):
        s.rock((a, a * 0.9, c), (x, y, 0), "gem_rock")


def pick(k, M, L=4.6):
    k.tube([M @ V(0, 0, 0), M @ V(0, 0, L)], 0.17, "gem_pitwood", 7)
    z = L - 0.35
    k.loft([[M @ V(x, y * w, z + h + dz * w) for y, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, w, h in ((-1.9, 0.05, -0.62), (-1.0, 0.18, -0.12), (0, 0.27, 0.06), (1.0, 0.18, -0.12), (1.9, 0.05, -0.62))], "gem_iron_light")


def toolrack(s):
    """Picks, a barrel and a crate with one topaz in it."""
    k = s.k
    for x in (-4.4, 1.2):
        post(k, (x, 0.6, 0), (x, 0.6, 5.0), 0.34)
    for z in (2.0, 4.3):
        k.beam((-4.9, 0.3, z), (1.7, 0.3, z), 0.55, 0.35, (0, -1, 0), "gem_pitwood", 0.05)
    for x, a in ((-3.1, 0.05), (-0.4, -0.06)):
        pick(k, Matrix.Translation((x, -0.75, 0.1)) @ Matrix.Rotation(-0.13, 4, "X") @ Matrix.Rotation(a, 4, "Y"), 5.4)
    k.lathe([(1.15, 0), (1.42, 1.5), (1.15, 3.0), (1.0, 3.0), (0.98, 2.75), (0, 2.75)], 14, "gem_board_v", at=(3.6, 1.2, 0))
    for z in (0.55, 2.25):
        k.lathe([(1.30, z - 0.16), (1.40, z), (1.30, z + 0.16)], 14, "gem_iron", at=(3.6, 1.2, 0), caps=False)
    k.box((3.2, 2.6, 2.0), (3.7, -2.0, 1.0), "gem_board", 0.1)
    k.box((2.6, 2.0, 0.2), (3.7, -2.0, 2.02), "gem_rock_dark", 0.02)
    cutgem(s, "gem_topaz", V(3.7, -2.0, 2.5), 1.0, V(-0.3, -0.5, 1))


MODELS = {"Gem" + _n: _fn for _n, _fn in dict(
    # over the trail
    FrameArch=tunnelframe, Arch=gemarch,
    # in the walls
    Wall_A=gemwall_a, Wall_B=gemwall_b, Wall_C=gemwall_c, Motherlode=motherlode, Strongroom=strongroom,
    # on the floor
    Cart=gemcart, GoldCart=goldcart, TippedCart=tippedcart, Rails=rails, RailsEnd=railsend, Lift=gemlift, Pillar=pillar, Stalagmite=spire, Sluice=sluice,
    Ruby=gemstand("gem_ruby", 7.2, 1.7, 0.12, (1, 0.52)), Sapphire=gemstand("gem_sapphire", 9.6, 2.2, -0.08), Emerald=gemstand("gem_emerald", 6.2, 1.6, -0.16, (-1, 0.5), True),
    Amethyst=gemstand("gem_amethyst", 11.0, 2.5, 0.08, (-1, 0.46)), Topaz=gemstand("gem_topaz", 5.2, 1.4, 0.18, None, True),
    GoldRock=goldrock, GoldRubble=rubble, Stones=pebbles, GoldStack=goldstack, Scale=gemscale, Lantern=lanternpost, ToolRack=toolrack,
    # from the roof
    Stalactite=hangingspire,
).items()}
