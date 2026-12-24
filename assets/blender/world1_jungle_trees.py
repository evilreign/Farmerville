"""The jungle's trees, low plants and flowers (the meshes in W1Pack_JungleTrees), for Zones 4 to 6.

Built with the same tools as the meadow's (world1_trees.Plant) but painted from world1_jungle_textures: single big
leaves and feather fronds near the ground and on the palms, glossy dark clouds high up, buttress and stilt roots below.
"""
import math

import bmesh
from mathutils import Matrix, Vector

import trees as T
import world1_jungle_textures as JT
import world1_trees as WT

UP, TAU = WT.UP, math.tau
V = WT.V
GLOSSY = ("puff_l", "puff_m", "puff_d")
DEEP = ("puff_m", "puff_d", "puff_d")


def plant(seed):
    return WT.Plant(seed, JT)


def polar(a, r=1.0, z=0.0):
    return V(math.cos(a) * r, math.sin(a) * r, z)


def crown(p, at, rings, cell, whole, steps=(0, 0.2, 0.42, 0.63, 0.83, 1.0)):
    """Big leaves arching out of one point. rings: (count, length, width, up, droop, fold)."""
    at = Vector(at)
    for r, (n, L, w, up, droop, fold) in enumerate(rings):
        a0 = p.rng.uniform(0, 1)
        for i in range(n):
            a = a0 + (i + 0.5 * r) * TAU / n + p.rng.uniform(-0.12, 0.12)
            d = polar(a)
            v = (d + UP * up * p.rng.uniform(0.85, 1.15)).normalized()
            l = L * p.rng.uniform(0.9, 1.08)
            pts = [at + d * 0.25 + v * l * t - UP * droop * l * t * t for t in steps]
            for q in pts:
                q.z = max(q.z, 0.08)
            p.ribbon(pts, w, cell, V(-d.y, d.x, 0), whole.normal, fold=fold, flip=True)


def stalked(p, at, n, H, L, w, cell, lean=0.5, z0=0.0, tilt=0.75):
    """Single big leaves on their own stalks: each leaf starts upright and nods over at its tip."""
    at = Vector(at)
    whole = T.Canopy(at + UP * H * 0.3, V(H, H, H))
    a0 = p.rng.uniform(0, 6)
    for i in range(n):
        a = a0 + i * 2.39996 + p.rng.uniform(-0.2, 0.2)
        k = math.sqrt((i + 0.6) / n)                         # inner leaves stand taller
        h = H * (1.05 - 0.62 * k) * p.rng.uniform(0.92, 1.08)
        d = polar(a)
        foot, top = at + d * 0.15 + UP * z0, at + d * (lean * H * k) + UP * h
        p.limb([foot, foot.lerp(top, 0.55) + UP * h * 0.12, top], [0.10, 0.08, 0.06], "bamboo", 4, smooth=1)
        out = (d * (0.5 + k) + UP * (tilt - 0.7 * k)).normalized()
        l = L * p.rng.uniform(0.85, 1.1)
        pts = [top - out * l * 0.24, top + out * l * 0.12, top + out * l * 0.45 - UP * l * 0.07, top + out * l * 0.74 - UP * l * 0.24]
        p.ribbon(pts, w * l / L, cell, V(-d.y, d.x, 0), whole.normal, fold=0.13, flip=True)


def lianas(p, spots, width=2.6):
    whole = T.Canopy(V(0, 0, 16), V(20, 20, 18))
    for x, y, z, L in spots:
        a = p.rng.uniform(0, 3.14)
        p.ribbon([V(x, y, z), V(x + 0.25, y, z - L * 0.5), V(x, y + 0.1, z - L)], width, "willow_d", polar(a), whole.normal)


def buttress(p, r, n, length, height, bark, twist=0.0):
    """Tall fins that carry a giant's trunk."""
    a0 = p.rng.uniform(0, 6)
    for i in range(n):
        a = a0 + i * TAU / n + p.rng.uniform(-0.15, 0.15)
        L, H = length * p.rng.uniform(0.8, 1.15), height * p.rng.uniform(0.8, 1.15)
        pts = [polar(a, r * 0.55, H), polar(a + twist * 0.3, r + L * 0.10, H * 0.55), polar(a + twist * 0.7, r + L * 0.36, H * 0.2), polar(a + twist, r + L * 0.7, 0.5), polar(a + twist * 1.3, r + L, -0.35)]
        p.limb(pts, [r * 0.30, r * 0.36, r * 0.36, r * 0.30, r * 0.12], bark, 6, smooth=2)
        # the web between the fin and the trunk
        d, s = polar(a), polar(a + math.pi / 2)
        u0, u1 = (JT.BARKS[bark] + 0.1) / 4, (JT.BARKS[bark] + 0.9) / 4
        t = p.trunk
        for e in (-1, 1):
            q = [d * r * 0.5, d * (r + L * 0.62) + UP * 0.3, d * (r + L * 0.30) + UP * H * 0.26, d * (r * 0.7) + UP * H * 0.8]
            q = [c + s * e * r * 0.2 * (1 - 0.6 * (k in (1, 2))) for k, c in enumerate(q)]
            uv = [(u0, 0), (u1, 0.05), (u1, H * 0.03), (u0, H * 0.09)]
            if e > 0:
                q, uv = q[::-1], uv[::-1]
            t.face([t.v(c) for c in q], uv, [s * e] * 4)


# ---------------------------------------------------------------------------
# Zone 4, Palm Thicket
# ---------------------------------------------------------------------------

def coconuts(p, at, n=5, r=0.62):
    """Hung just under the crown, as faceted balls in the root bark's brown."""
    u = (JT.BARKS["root"] + 0.5) / 4
    for i in range(n):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        c = Vector(at) + polar(i * TAU / n + 0.3, 1.05, -0.5 - 0.25 * (i % 2))
        for f in bm.faces:
            p.trunk.face([p.trunk.v(v.co + c) for v in f.verts], [(u + v.co.x * 0.06, 0.24 + v.co.z * 0.1) for v in f.verts], [v.co.normalized() for v in f.verts])
        bm.free()


def palm_a():
    p = plant(1)
    top = V(0.6, 0, 25.5)
    p.limb([(0, 0, -0.3), (0.9, 0, 6), (1.3, 0, 14), (0.9, 0, 20.5), top], [1.05, 0.8, 0.68, 0.6, 0.74], "palm", 9, flare=0.55)
    whole = T.Canopy(top - UP * 3, V(10, 10, 8))
    crown(p, top, ((10, 10.8, 4.6, 0.30, 0.62, 0.16), (8, 10.2, 4.4, 0.85, 0.66, 0.16), (6, 8.0, 3.6, 2.0, 0.55, 0.14)), "palm", whole)
    coconuts(p, top)
    return p.out()


def palm_b():
    """Leans far out, with a crown of folded fans."""
    p = plant(2)
    top = V(6.4, 0.4, 19.4)
    p.limb([(-6.0, 0, -0.3), (-4.6, 0, 4.4), (-1.2, 0.2, 10), (3.4, 0.4, 15.6), top], [1.0, 0.78, 0.68, 0.6, 0.66], "palm", 9, flare=0.6)
    whole = T.Canopy(top - UP * 2, V(8, 8, 7))
    crown(p, top, ((9, 8.2, 6.4, 0.02, 0.50, 0.12), (8, 8.2, 6.4, 0.42, 0.50, 0.12), (6, 7.2, 5.8, 1.1, 0.50, 0.10), (4, 5.4, 4.6, 3.0, 0.25, 0.08)), "fan", whole)
    coconuts(p, top, 4, 0.5)
    return p.out()


def banana():
    p = plant(3)
    for x, y, h, n, L, lean in ((0, 0, 8.4, 9, 8.6, 0.5), (2.5, 1.4, 4.8, 6, 6.6, 0.9), (-2.3, -1.1, 3.4, 5, 5.6, -0.7)):
        top = V(x + lean, y, h)
        p.limb([(x, y, -0.3), (x + lean * 0.4, y, h * 0.5), top], [0.72 * h / 7.4 + 0.12, 0.55 * h / 7.4 + 0.1, 0.34 * h / 7.4 + 0.08], "bamboo", 8, flare=0.35)
        crown(p, top - UP * 0.5, ((n, L, L * 0.46, 0.95, 0.60, 0.14), (max(3, n // 2), L * 0.95, L * 0.42, 2.6, 0.36, 0.14)), "banana", T.Canopy(top, V(7, 7, 6)))
    # a hanging bunch
    c0 = V(1.5, -0.9, 7.3)
    p.limb([(0.5, -0.1, 8.3), (1.3, -0.7, 8.4), c0, c0 - UP * 2.6], [0.16, 0.14, 0.12, 0.08], "bamboo", 5, smooth=2)
    for row in range(4):
        for i in range(7):
            d = polar(i * TAU / 7 + row * 0.4)
            b = c0 + UP * (0.1 - 0.52 * row)
            p.limb([b, b + d * 0.5 + UP * 0.05, b + d * (0.72 - 0.06 * row) + UP * 0.5], [0.08, 0.17, 0.05], "bamboo", 5, smooth=1)
    return p.out()


# ---------------------------------------------------------------------------
# Zone 5, Lost Lagoon
# ---------------------------------------------------------------------------

def mangrove():
    """Stands on its stilts, clear of the water."""
    p = plant(4)
    rng = p.rng
    p.limb([(0, 0, 4.6), (0.3, 0.2, 8.4), (-0.3, 0, 12.4), (0.2, 0, 16.5)], [1.5, 1.25, 1.0, 0.5], "root", 9)
    for i in range(11):
        a = i * TAU / 11 + rng.uniform(-0.15, 0.15)
        r, z = rng.uniform(5.2, 8.4), rng.uniform(4.8, 8.2)
        p.limb([polar(a, 0.5, z), polar(a + 0.1, r * 0.42, z * 0.98), polar(a + 0.15, r * 0.80, z * 0.55), polar(a + 0.12, r, -0.3)], [0.62, 0.5, 0.42, 0.28], "root", 6)
        if i % 2:                                            # roots of roots
            p.limb([polar(a + 0.14, r * 0.7, z * 0.7), polar(a + 0.42, r * 0.92, z * 0.4), polar(a + 0.5, r * 1.0, -0.3)], [0.32, 0.27, 0.2], "root", 5, smooth=2)
    for i in range(5):
        a = i * TAU / 5 + 0.4
        L, z = 7.6 + (i % 2) * 1.4, 15.6 + (i % 3) * 1.6
        p.limb([(0, 0, 10), polar(a, L * 0.5, z - 2.6), polar(a, L, z)], [0.75, 0.55, 0.25], "root", 6)
        p.puff(polar(a, L, z + 1.0), (5.0, 5.0, 3.3), 4.8, 0.95, GLOSSY)
    p.puff((0, 0, 20.2), (6.6, 6.4, 4.0), 5.0, 0.95, GLOSSY)
    p.bake_puffs()
    lianas(p, [(polar(a, r).x, polar(a, r).y, z, L) for a, r, z, L in ((0.2, 9.4, 14.6, 5.5), (1.4, 8.4, 16, 6), (2.4, 9.6, 14.6, 5), (3.6, 8.2, 16, 6.4), (4.5, 9.8, 15, 5), (5.6, 8.0, 16, 5.8))])
    return p.out()


def canes(seed, H, spots, size):
    p = plant(seed)
    rng = p.rng
    for i, (x, y, k) in enumerate(spots):
        h = H * k
        d = V(x, y, 0)
        d = d.normalized() if d.length > 0.1 else V(0.4, 0.2, 0)
        P = lambda t: V(x, y, 0) + d * (h * 0.13 * t ** 2.4) + UP * h * t
        p.limb([P(0) - UP * 0.2, P(0.35), P(0.7), P(1.0)], [0.36, 0.34, 0.27, 0.07], "bamboo", 7, smooth=2)
        whole = T.Canopy(P(0.7), V(4, 4, h * 0.5))
        n = 9 if H > 24 else 7
        for j in range(n):
            t = 0.36 + 0.64 * j / (n - 1)
            for e in range(2):
                a = i * 1.3 + j * 2.4 + e * math.pi
                c = P(t) + polar(a, size * 0.34) + UP * rng.uniform(-0.3, 0.3)
                p.card(c, (polar(a) + UP * 0.35 + polar(rng.uniform(0, 6), 0.3)).normalized(), size * (1.1 - 0.35 * t) * rng.uniform(0.9, 1.1), "bamboo", whole, spin=rng.uniform(-0.3, 0.3), double=True)
        c = P(1.0)
        p.card(c, polar(i * 1.7), size * 0.7, "bamboo", whole, double=True)
        p.card(c, polar(i * 1.7 + 1.57), size * 0.7, "bamboo", whole, double=True)
    return p.out()


def bamboo():
    return canes(5, 33, ((0, 0, 1.0), (1.4, 0.5, 0.9), (-1.2, 0.9, 0.94), (0.4, -1.5, 0.84), (-1.5, -0.9, 0.76), (1.7, -1.2, 0.68), (0.2, 1.8, 0.8)), 4.2)


def bamboo_short():
    return canes(6, 17.5, ((0, 0, 1.0), (1.1, 0.6, 0.86), (-1.0, 0.7, 0.92), (0.3, -1.2, 0.74), (-1.2, -0.8, 0.62)), 3.4)


def rubber():
    """Broad and glossy, propped on roots that hang from its limbs."""
    p = plant(7)
    p.limb([(0, 0, -0.3), (0.5, 0, 6), (-0.3, 0.2, 13), (0.2, 0, 21)], [2.0, 1.6, 1.35, 0.8], "kapok", 10, flare=0.5)
    p.roots(1.9, 7, 3.8, "kapok", 2.0)
    for i in range(5):
        a = i * TAU / 5 + 0.2
        L, z = 8.0, 19.0 + (i % 2) * 3.0
        p.limb([(0, 0, 12), polar(a, L * 0.5, z - 2.8), polar(a, L, z)], [0.95, 0.7, 0.35], "kapok", 7)
        p.puff(polar(a, L, z + 1.4), (5.6, 5.6, 4.6), 5.6, 0.95, GLOSSY)
        if i in (0, 2, 3):
            q = polar(a + 0.05, L * 0.72, z - 1.6)
            p.limb([q, q + V(0.3, 0, -q.z * 0.5), V(q.x + 0.1, q.y, -0.3)], [0.24, 0.2, 0.32], "kapok", 5, smooth=2)
    p.puff((0, 0, 26.4), (7.4, 7.2, 5.6), 5.8, 0.95, GLOSSY)
    p.puff((-2.6, -3.4, 22.8), (4.6, 4.6, 3.8), 5.4, 0.95, GLOSSY)
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Zone 6, Sunken Temple
# ---------------------------------------------------------------------------

def kapok():
    """The giant: a grey column on fins as tall as a house, with its crown spread flat over the jungle."""
    p = plant(8)
    p.limb([(0, 0, -0.3), (0.3, 0, 12), (-0.3, 0.2, 24), (0.2, 0, 36)], [2.7, 2.1, 1.8, 1.1], "kapok", 11, flare=0.35)
    buttress(p, 2.4, 6, 6.2, 11.5, "kapok")
    limbs = ((0.1, 14.5, 36.0, 6.2), (1.2, 11.5, 39.5, 5.8), (2.3, 14.0, 35.0, 6.0), (3.4, 12.5, 39.0, 6.0), (4.4, 13.0, 35.5, 5.8), (5.4, 12.0, 38.5, 5.8))
    for a, L, z, r in limbs:
        p.limb([(0, 0, 25), polar(a, L * 0.35, 30.5), polar(a, L * 0.72, z - 3), polar(a, L, z)], [1.25, 0.95, 0.65, 0.3], "kapok", 7)
        p.puff(polar(a, L, z + 1.4), (r, r, r * 0.56), 6.4, 0.85, GLOSSY)
    p.puff((0.3, 0, 42.4), (9.0, 8.6, 4.6), 6.6, 0.85, GLOSSY)
    p.puff((4.6, -4.8, 40.0), (5.0, 5.0, 3.2), 6.0, 0.85, GLOSSY)
    p.bake_puffs()
    sp = []
    for a, L, z, r in limbs:
        for j in range(3):
            q = polar(a, L) + polar(p.rng.uniform(0, 6.28), r * 0.55)
            sp.append((q.x, q.y, z + 0.2, p.rng.uniform(6, 12)))
    lianas(p, sp, 3.0)
    return p.out()


def strangler():
    """A cage of fig roots round a trunk that isn't there any more."""
    p = plant(9)
    rng = p.rng
    n = 9
    for i in range(n):
        for sg in (1, -1):
            a0 = i * TAU / n + rng.uniform(-0.12, 0.12)
            tw = sg * rng.uniform(0.9, 1.5)
            pts = []
            for t in (0, 0.12, 0.34, 0.58, 0.8, 1.0):
                r = 2.3 + 3.6 * (1 - t) ** 5 + 0.35 * math.sin(t * 9 + i) + (0.5 if t > 0.9 else 0)
                pts.append(polar(a0 + tw * t, r, 24.5 * t - 0.3))
            q = rng.uniform(0.42, 0.72)
            p.limb(pts, [q * 0.9, q * 1.1, q, q * 0.9, q * 0.95, q * 0.7], "root", 6, smooth=2)
    for i in range(5):
        a = i * TAU / 5 + 0.7
        L, z = 7.6, 26.5 + (i % 2) * 2.4
        p.limb([polar(a, 1.6, 21), polar(a, L * 0.55, z - 2.4), polar(a, L, z)], [0.95, 0.7, 0.3], "root", 6)
        p.puff(polar(a, L, z + 1.0), (5.4, 5.4, 3.9), 5.4, 0.9, DEEP)
    p.puff((0, 0, 31.4), (7.2, 7.0, 4.6), 5.6, 0.9, GLOSSY)
    p.bake_puffs()
    lianas(p, [(polar(a, r).x, polar(a, r).y, z, L) for a, r, z, L in ((0.2, 8, 26, 9), (1.1, 7, 26, 12), (2.2, 9, 27, 8), (3.4, 8, 26, 11), (4.2, 7.4, 26, 9), (5.3, 8.8, 27, 10))], 2.8)
    return p.out()


def umbrella():
    """One wide, flat roof of leaves on splayed ribs."""
    p = plant(10)
    p.limb([(0, 0, -0.3), (-0.8, 0, 8), (0.4, 0, 17), (0, 0, 23)], [1.4, 1.1, 0.95, 0.7], "kapok", 9, flare=0.6)
    p.roots(1.3, 6, 2.8, "kapok", 1.4)
    for i in range(8):
        a = i * TAU / 8
        L = 10.4 if i % 2 else 8.2
        z = 25.4 + (0.9 if i % 2 else 0)
        p.limb([(0, 0, 19.5), polar(a, L * 0.45, 23.4), polar(a, L, z)], [0.6, 0.45, 0.2], "kapok", 6, smooth=2)
        p.puff(polar(a, L, z + 0.9), (4.9, 4.9, 2.1), 4.8, 1.0, GLOSSY)
    p.puff((0, 0, 28.0), (7.0, 7.0, 2.4), 5.0, 1.0, GLOSSY)
    p.bake_puffs()
    return p.out()


def flame():
    """Red blossom over fresh green."""
    p = plant(11)
    p.limb([(0, 0, -0.3), (0.8, 0.2, 4), (-0.5, 0, 9), (0.2, 0, 13)], [1.35, 1.05, 0.9, 0.6], "root", 9, flare=0.6)
    p.roots(1.25, 5, 2.4, "root", 1.2)
    for i in range(6):
        a = i * TAU / 6 + 0.3
        L, z = 7.2 + (i % 2) * 1.0, 14.2 + (i % 2) * 1.6
        p.limb([(0, 0, 8), polar(a, L * 0.5, 12.2), polar(a, L, z)], [0.65, 0.48, 0.22], "root", 6)
        p.puff(polar(a, L, z + 0.8), (4.5, 4.5, 2.9), 4.2, 1.0, ("flame", "flame" if i % 2 else "puff_l", "puff_m"))
    p.puff((0, 0, 18.4), (6.0, 6.0, 3.4), 4.4, 1.0, ("flame", "flame", "puff_l"))
    p.bake_puffs()
    return p.out()


def sapling():
    p = plant(12)
    p.limb([(0, 0, -0.2), (0.3, 0, 2.6), (0.1, 0, 5.4)], [0.36, 0.28, 0.24], "palm", 7, flare=0.5)
    top = V(0.1, 0, 5.4)
    crown(p, top, ((7, 4.6, 2.3, 0.45, 0.6, 0.14), (5, 4.4, 2.1, 1.5, 0.45, 0.14)), "palm", T.Canopy(top - UP, V(4.5, 4.5, 4)))
    return p.out()


# ---------------------------------------------------------------------------
# Low plants
# ---------------------------------------------------------------------------

def bush_bigleaf():
    p = plant(20)
    stalked(p, (0, 0, 0), 11, 4.6, 3.6, 3.3, "bigleaf", 0.42)
    return p.out()


def bush_monstera():
    p = plant(21)
    stalked(p, (0, 0, 0), 14, 3.7, 3.0, 2.9, "monstera", 0.55)
    return p.out()


def bush_croton():
    p = plant(22)
    for x, y, r, h in ((0, 0, 1.9, 4.0), (1.6, 0.5, 1.4, 2.8), (-1.5, -0.4, 1.5, 3.1), (0.2, -1.6, 1.2, 2.0)):
        p.puff((x, y, h * 0.4), (r, r, h * 0.6), 2.5, 1.2, ("croton", "puff_m", "puff_d"), zmin=-0.2)
    p.bake_puffs()
    return p.out()


def bush_bromeliad():
    p = plant(23)
    for x, y, k in ((0, 0, 1.0), (2.2, 0.9, 0.72), (-1.6, 1.4, 0.8)):
        at = V(x, y, 0.05)
        crown(p, at, ((8, 3.1 * k, 1.15 * k, 0.6, 0.45, 0.2), (6, 3.2 * k, 1.05 * k, 1.5, 0.42, 0.2), (4, 2.6 * k, 0.8 * k, 3.4, 0.2, 0.2)), "strap", T.Canopy(at, V(3, 3, 3)), (0, 0.35, 0.7, 1.0))
    return p.out()


def bush_junglefern():
    p = plant(24)
    WT.fronds(p, (0, 0, 0), 10, 5.4, 2.3, 1.2)
    WT.fronds(p, (0, 0, 0.1), 7, 5.2, 2.1, 2.8, 0.55)
    return p.out()


def fern_patch():
    """Ground cover: many small ferns and creeper leaves."""
    p = plant(25)
    for i in range(5):
        a, r = i * 2.4, 2.3 * math.sqrt(i / 4)
        WT.fronds(p, polar(a, r), 6, 1.9, 0.9, 1.0)
    dome = T.Canopy(V(0, 0, -3), V(6, 6, 4))
    for i in range(9):
        a, r = i * 2.4 + 1, 2.6 * math.sqrt((i + 0.5) / 9)
        p.card(polar(a, r, 0.42 - 0.08 * r), (UP + polar(a, 0.12 * r)).normalized(), 1.8, "ivy", dome, spin=p.rng.uniform(0, 6), double=True, cup=0.1)
    return p.out()


def jungle_grass():
    p = plant(26)
    WT.upright(p, "grass", ((0, 0, 4.4, 3.8, 4), (1.9, 0.6, 3.2, 2.8, 3), (-1.8, 0.5, 3.5, 3.0, 3), (0.2, -1.9, 2.7, 2.5, 3)))
    return p.out()


# ---------------------------------------------------------------------------
# Flowers
# ---------------------------------------------------------------------------
FLOWER = {  # height, width, clumps [(x, y, scale)], blooms seen from above, bloom size
    "Hibiscus": (3.6, 3.8, ((0, 0, 1), (1.3, 0.6, 0.75)), 8, 1.0), "BirdOfParadise": (5.0, 4.8, ((0, 0, 1), (1.2, -0.8, 0.72)), 0, 0),
    "Heliconia": (6.2, 4.6, ((0, 0, 1), (-1.2, 0.8, 0.78)), 0, 0), "Ginger": (3.8, 3.8, ((0, 0, 1), (1.3, 0.5, 0.8)), 4, 0.7),
    "PitcherPlant": (3.6, 3.4, ((0, 0, 1), (1.1, 0.8, 0.7)), 0, 0), "Orchid": (3.4, 3.4, ((0, 0, 1), (-1.1, 0.7, 0.8)), 4, 0.6),
    "Torch": (5.0, 4.2, ((0, 0, 1), (1.2, 0.7, 0.78)), 3, 1.0), "GiantBloom": (2.0, 3.4, ((-1.3, 1.2, 1), (1.6, 0.9, 0.9)), 0, 0),
}


def flower(kind):
    H, W, clumps, blooms, size = FLOWER[kind]
    p = plant(40 + JT.FLOWERS.index(kind))
    rng = p.rng
    nr = lambda q: (UP * 0.85 + V(q.x, q.y, 0) * 0.12).normalized()
    u0, v0, u1, v1 = JT.flower_rect(kind)
    for x, y, k in clumps:
        a0 = rng.uniform(0, 3)
        for i in range(3):
            s, c = polar(a0 + i * math.pi / 3, W * k / 2), V(x, y, 0)
            q = [c - s, c + s, c + s + UP * H * k, c - s + UP * H * k]
            p.quad(q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [nr(t) for t in q])
    u0, v0, u1, v1 = JT.flower_rect(kind, top=True)

    def face_up(c, m, size, cup=0.0):
        t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m) @ m.orthogonal().normalized() * size / 2
        b = m.cross(t)
        q = [c - t - b, c + t - b, c + t + b, c - t + b]
        uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        if not cup:
            return p.quad(q, uv, nr(c))
        mid, um = c - m * cup, ((u0 + u1) / 2, (v0 + v1) / 2)       # a shallow bowl of four quads
        e = [(q[i] + q[(i + 1) % 4]) / 2 - m * cup * 0.35 for i in range(4)]
        ue = [((uv[i][0] + uv[(i + 1) % 4][0]) / 2, (uv[i][1] + uv[(i + 1) % 4][1]) / 2) for i in range(4)]
        for i in range(4):
            p.quad([mid, e[i - 1], q[i], e[i]], [um, ue[i - 1], uv[i], ue[i]], UP)
    for i in range(blooms):
        x, y, k = clumps[i % len(clumps)]
        a, r = rng.uniform(0, 6.28), rng.uniform(0.1, 0.36) * W * k
        c = V(x, y, H * k * rng.uniform(0.72, 0.9)) + polar(a, r)
        face_up(c, (UP + polar(a, rng.uniform(0.2, 0.6))).normalized(), size)
    if kind == "GiantBloom":                                 # the bloom itself, wide open on the ground
        face_up(V(0, -0.9, 0.95), (UP + V(0, -0.38, 0)).normalized(), 4.4, 0.6)
    return {"Petals": p.leaves}


PLANTS = {
    "W1_Tree_Palm_A": palm_a, "W1_Tree_Palm_B": palm_b, "W1_Tree_Banana": banana,
    "W1_Tree_Mangrove": mangrove, "W1_Tree_Bamboo": bamboo, "W1_Tree_BambooShort": bamboo_short, "W1_Tree_Rubber": rubber,
    "W1_Tree_Kapok": kapok, "W1_Tree_Strangler": strangler, "W1_Tree_Umbrella": umbrella, "W1_Tree_Flame": flame, "W1_Tree_JungleSapling": sapling,
    "W1_Bush_BigLeaf": bush_bigleaf, "W1_Bush_Monstera": bush_monstera, "W1_Bush_Croton": bush_croton, "W1_Bush_Bromeliad": bush_bromeliad,
    "W1_Bush_JungleFern": bush_junglefern, "W1_FernPatch": fern_patch, "W1_JungleGrass": jungle_grass,
}
for _k in JT.FLOWERS:
    PLANTS["W1_Flowers_" + _k] = (lambda k: lambda: flower(k))(_k)
