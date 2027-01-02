"""The savannah's scenery, zone by zone: the shapes behind W1Pack_Savannah7..9 and W1Pack_SavannahRocks.

Same rules as world1_props.py (a builder gets a Site; front faces -Y), painted with the savannah's own leaves.
Zone 7 is Golden Plains (a thatched village in tall gold grass), Zone 8 Baobab Springs (water holes and a safari camp)
and Zone 9 Red Rock Ridge (red stone, rock paintings and the lion who watches over it).
"""
import math

from mathutils import Matrix, Vector

import buildings as B
import trees as T
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
import world1_trees as WT
from buildings import srgb

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar, lash, leafrose = P.sm, P.sol, JP.polar, JP.lash, JP.leafrose
FRONT = Matrix.Rotation(math.pi / 2, 4, "X")                 # turns a lathe so that its axis points at the viewer


def k_sunrock(N, c0, c1, band, g0, g1, moss=0.80):
    """Warm layered rock with dry grass where the sky can reach it."""
    b, b2 = N.brush(0.18), N.brush(0.3)
    top = N.maprange(N.nz, -0.6, 0.95)
    v = N.math("ADD", N.math("MULTIPLY", top, 0.75), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    wob = N.vnoise(N.obj, 0.10, 2.0)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, 1.25), N.math("MULTIPLY", wob, 6.0)))
    col = N.mix(N.maprange(s, 0.35, 0.9, 0.0, 0.42), col, srgb(band))
    s2 = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, 3.4), N.math("MULTIPLY", wob, 11.0)))
    col = N.mix(N.maprange(s2, 0.7, 1.0, 0.0, 0.20), col, srgb(c1))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.35, 3.0), 0.5), 1.4))
    m = N.maprange(mv, moss, moss + 0.07)
    return N.mix(m, col, N.mix(b2, srgb(g0), srgb(g1)))


B.KINDS.update(sunrock=k_sunrock)
RED = dict(c0=(150, 70, 52), c1=(230, 138, 90), band=(132, 56, 46), g0=(206, 140, 66), g1=(240, 188, 98))
B.PAINTS.update({
    "srock": ("sunrock", dict(c0=(170, 124, 84), c1=(240, 204, 148), band=(152, 106, 76), g0=(204, 176, 78), g1=(242, 216, 120), moss=0.76)),
    "rrock": ("sunrock", dict(**RED, moss=0.94)), "rrock_bare": ("sunrock", dict(**RED, moss=1.9)),
    "rslab": ("sunrock", dict(c0=(188, 104, 72), c1=(240, 168, 116), band=(176, 92, 66), g0=RED["g0"], g1=RED["g1"], moss=1.9)),
    "mudwall": ("plaster", dict(c0=(190, 132, 88), c1=(228, 178, 124))), "mudpale": ("plaster", dict(c0=(222, 188, 140), c1=(248, 224, 182))),
    "termite": sol((172, 104, 68), (216, 148, 100), 0.5), "clay_red": sol((168, 72, 50), (206, 104, 72)),
    "ivory": sol((226, 206, 170), (254, 244, 220), 0.6), "bone": sol((214, 196, 164), (248, 236, 210), 0.6), "horn": sol((92, 70, 58), (150, 118, 90), 0.8),
    "thorn": ("log", dict(c0=(122, 92, 70), c1=(186, 150, 114))), "acacia": ("log", dict(c0=(104, 74, 54), c1=(168, 126, 90))),
    "baobabwood": ("log", dict(c0=(166, 136, 118), c1=(220, 194, 170))),
    "savthatch": ("thatch", dict(c0=(178, 134, 66), c1=(238, 204, 124))),
    "calabash": sol((214, 150, 70), (248, 204, 122), 0.8), "calabash_dark": sol((150, 86, 52), (194, 124, 78), 0.8),
    "ochre": sol((226, 156, 52), (250, 194, 88)), "redpaint": sol((178, 56, 44), (212, 86, 62)), "whitepaint": sol((236, 224, 200), (255, 250, 236)), "blackpaint": sol((56, 42, 40), (84, 64, 58)),
    "bluebead": sol((56, 132, 172), (96, 178, 206)), "hide": ("solid", dict(c0=(196, 146, 96), c1=(232, 190, 136), scale=0.5)),
    "weave": ("planks", dict(c0=(208, 164, 92), c1=(240, 206, 136), w=0.34, mode="h", gap=(160, 78, 50), grain=0.6)),
    "truck": sol((206, 178, 116), (238, 214, 156), 0.3), "truck_dark": sol((96, 116, 74), (130, 150, 96), 0.3), "tyre": sol((52, 48, 50), (82, 76, 76), 0.6),
    "glass": sol((150, 200, 214), (206, 236, 240), 0.4), "leather": sol((140, 86, 52), (184, 124, 80), 0.7),
    "safari": ("planks", dict(c0=(214, 196, 148), c1=(242, 228, 190), w=2.4, mode="v", gap=(186, 162, 112), grain=0.5)), "safari_dark": sol((150, 124, 84), (186, 160, 114)),
    "spring": ("still", dict(c0=(48, 146, 168), c1=(108, 208, 206))), "mudbank": sol((150, 106, 72), (196, 150, 106), 0.6),
})
B.FINISH["spring"] = dict(ao_amt=0.25, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Pieces used in many places
# ---------------------------------------------------------------------------

def tufts(s, spots, cell="grass"):
    """Seeding grass at (x, y, height)."""
    WT.upright(s.g, cell, tuple((x, y, h, h * 0.95, 3) for x, y, h in spots))


def tuft_at(s, x, y, z, h, cell="grass"):
    """The same, standing on something."""
    can = T.Canopy(V(x, y, z - 2), V(4, 4, 4 + h))
    a0 = s.rng.uniform(0, 3)
    for i in range(3):
        d = polar(a0 + i * math.pi / 3)
        s.g.ribbon([V(x, y, z - 0.15), V(x, y, z + h)], h * 0.95, cell, d, lambda q: (UP * 0.9 + (can.normal(q) * 0.3)).normalized(), flip=True)


def aloe(s, x, y, z=0.05, k=1.0):
    leafrose(s, (x, y, z), "aloe", 8, 3.0 * k, 1.5 * k, 0.55, 0.08)


def strata(s, key, x, y, w, d, h, n, yaw=0.0, lip=0.10):
    """A stack of n layers; every other one juts out a little, the way soft and hard rock weather."""
    z, n = 0.0, max(1, round(n * 0.68))
    for i in range(n):
        t = h / n * s.rng.uniform(0.88, 1.12) if i < n - 1 else h - z
        q = 1.0 - 0.26 * i / max(1, n - 1) + (lip if i % 2 else 0) + (lip if i == n - 1 else 0)
        s.rock((w * q, d * q, t + 1.1), (x + s.rng.uniform(-0.3, 0.3), y + 0.25 * i, max(0, z - 0.6)), key, yaw=yaw + s.rng.uniform(-0.12, 0.12), bevel=0.08)
        z += t


def shield(k, c, h, key="hide", w=0.56, tilt=0.0, trim="redpaint"):
    """A long oval shield, facing -Y."""
    M = Matrix.Translation(c) @ Matrix.Rotation(tilt, 4, "Y") @ FRONT @ Matrix.Diagonal((w, 1, 1, 1))
    r = h / 2
    k.lathe([(r, 0), (r * 1.02, 0.14), (r * 0.9, 0.3), (r * 0.5, 0.48), (0, 0.56)], 18, key, M=M)
    for q, z, kk in ((0.92, 0.30, trim), (0.42, 0.54, "whitepaint")):
        k.lathe([(r * q, z - 0.12), (r * q, z + 0.06), (r * (q - 0.13), z + 0.1), (r * (q - 0.13), z - 0.06)], 18, kk, M=M, caps=False)
    k.box((h * w * 0.12, 0.5, h * 1.06), Vector(c) + V(0, -0.42, 0), "acacia", 0.08, M=None)


def horns(k, c, w, h, r, key="horn", y=0.0):
    """A pair of horns sweeping out and up from c."""
    c = Vector(c)
    for e in (-1, 1):
        pts = sm([c + V(e * r, 0, 0), c + V(e * w * 0.62, y * 0.3, h * 0.05), c + V(e * w, y * 0.7, h * 0.48), c + V(e * w * 0.74, y, h)])
        k.tube(pts, [r * (1 - 0.88 * (i / 9) ** 1.3) for i in range(10)], key, 7)


def zigzag(k, x0, x1, y, z, h, n, key, t=0.35, d=0.24):
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        k.beam((a, y, z + (h if i % 2 else 0)), (b, y, z + (0 if i % 2 else h)), t, d, (0, -1, 0), key, 0.03)


def ring_zigzag(k, r, z, h, n, key, t=0.32):
    """The same round a drum or a hut."""
    for i in range(n):
        a, b = polar(TAU * i / n, r), polar(TAU * (i + 1) / n, r)
        k.beam(a + UP * (z + (h if i % 2 else 0)), b + UP * (z + (0 if i % 2 else h)), t, 0.2, ((a + b) / 2).normalized(), key, 0.02)


def strokes(k, M, u, key):
    """Each piece of a painting stands a hair further out than the last, so that no two share a surface."""
    done = []

    def pr(pts):
        done.append(1)
        k.prism([(x * u, z * u) for x, z in pts], -0.10 - 0.012 * len(done), 0.1, key, axis="Y", M=M)
    return pr


def antelope(k, M, u, key):
    """A rock painting: flat shapes in the XZ plane, about 5u long and 5u tall, facing -Y."""
    pr = strokes(k, M, u, key)
    pr([(-1.9, 2.3), (-1.4, 1.8), (1.0, 1.9), (1.7, 2.5), (1.5, 3.1), (-1.4, 3.0)])
    pr([(1.1, 2.6), (1.7, 2.4), (2.5, 4.1), (2.0, 4.3)])
    pr([(1.95, 4.35), (2.35, 3.95), (3.3, 3.8), (3.3, 4.0), (2.5, 4.5)])
    pr([(2.1, 4.3), (2.35, 4.35), (1.7, 5.7), (1.55, 5.7)])
    pr([(2.4, 4.3), (2.6, 4.3), (2.35, 5.8), (2.2, 5.8)])
    for a, b in ((-1.7, -2.3), (-1.2, -0.9), (0.9, 0.5), (1.3, 2.1)):
        pr([(a - 0.17, 2.2), (b - 0.1, 0), (b + 0.12, 0), (a + 0.2, 2.2)])


def hunter(k, M, u, key):
    pr = strokes(k, M, u, key)
    pr([(-0.35, 1.6), (0.35, 1.6), (0.55, 3.3), (-0.55, 3.3)])
    k.lathe([(0.42 * u, -0.1), (0.42 * u, 0.14), (0, 0.14)], 10, key, M=M @ Matrix.Translation((0, 0, 3.85 * u)) @ FRONT)
    for pts in ([(-0.35, 1.7), (0.0, 1.7), (-0.9, 0), (-1.15, 0)], [(0.0, 1.7), (0.35, 1.7), (1.15, 0), (0.9, 0)], [(0.4, 3.3), (0.4, 2.95), (1.7, 3.5), (1.7, 3.7)], [(-0.4, 3.3), (-0.4, 2.95), (-1.5, 2.3), (-1.55, 2.5)],
                [(1.6, 1.2), (1.72, 1.2), (1.72, 5.0), (1.6, 5.0)]):
        pr(pts)


def suncircle(k, M, r, key="ochre", rays=12):
    k.lathe([(r * 0.55, -0.1), (r * 0.55, 0.15), (0, 0.15)], 14, key, M=M @ FRONT)
    for i in range(rays):
        a = TAU * i / rays
        d, o = V(math.cos(a), 0, math.sin(a)), V(-math.sin(a), 0, math.cos(a))
        q = [d * r * 0.66 + o * r * 0.09, d * r * 0.66 - o * r * 0.09, d * r]
        k.prism([(p.x, p.z) for p in q], -0.12, 0.1, key, axis="Y", M=M)


def fence(k, a, b, h, key="thorn", step=1.0, rng=None):
    a, b = Vector(a), Vector(b)
    n = max(2, round((b - a).length / step))
    for i in range(n + 1):
        p = a.lerp(b, i / n)
        k.tube([p, p + UP * h * (1 + 0.08 * math.sin(i * 2.3))], [0.2, 0.15], key, 6)


def void_textures():
    """The first tunnel's swirl in sunset orange (E) and ember red (F)."""
    import bpy
    import numpy as np
    import small_assets as SA
    for tag, order, gain in (("e", [2, 1, 0], (1.40, 0.95, 0.30)), ("f", [2, 1, 0], (1.35, 0.42, 0.34))):
        for src in ("w1_void", "w1_void_swirl"):
            im = bpy.data.images.load(SA.tex(src + ".png"))
            w, h = im.size
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[::-1]
            W1.save_png("%s_%s.png" % (src, tag), a[..., order] * 255 * np.array(gain), a[..., 3] * 255 if "swirl" in src else None)
            bpy.data.images.remove(im)


# ===========================================================================
# Portals, gate, cliffs and rocks
# ===========================================================================

def rock_ring(s, H, S, key, n=7, y=-7.8, size=(5.8, 6.6, 5.4)):
    """A rough arch of boulders round a tunnel's opening."""
    import small_assets as SA
    k = s.k
    for i in range(n):
        a = math.pi * (i + 0.5) / n
        d = V(math.cos(a), 0, math.sin(a))
        me = SA.rock_bm(None, s.rng, *size, npts=12, bevel=0.45)
        me.transform(B.frame_matrix(V(0, y, S) + d * (H - 0.2), V(0, 1, 0).cross(d), V(0, 1, 0), d))
        f0 = len(k.bm.faces)
        k.bm.from_mesh(me)
        k.bm.faces.ensure_lookup_table()
        for f in k.bm.faces[f0:]:
            f.material_index = k.mi(key)


def cavemouth_e(s):
    """A sun-baked den between two great tusks."""
    k, rng = s.k, s.rng
    H, S = JP.tunnel(s, "e")
    for e in (-1, 1):
        for x, y, a, b, c, t in ((H + 3.0, -6.4, 6.4, 7.0, 12.4, 0.0), (H + 7.8, -3.4, 9.6, 12.0, 16.5, 0.02), (H + 13.8, -2.0, 9.4, 11.4, 9.6, 0), (H + 9.6, -8.6, 4.8, 4.2, 4.0, 0)):
            s.rock((a, b, c * rng.uniform(0.92, 1.06)), (e * x, y + 1.0, 0), "srock", tilt=t)
    rock_ring(s, H, S, "srock")
    for x, y, z, a, b, c in ((-9, 2, 13.6, 14, 13, 8), (9, 2, 13.6, 14, 13, 8.8), (0, 1.2, 19.2, 22, 12, 5.6), (2.5, 3, 23.8, 15, 9, 4.0)):
        s.rock((a, b, c), (x, y, z), "srock", bevel=0.07)
    T0 = S + H
    for e in (-1, 1):                                        # tusks, banded with beads and cord
        pts = sm([V(e * (H + 5.4), -9.6, -0.3), V(e * (H + 7.4), -11.0, 6.0), V(e * (H + 5.8), -11.8, 13.0), V(e * (H + 0.6), -12.0, T0 + 2.6), V(e * 2.2, -11.6, T0 + 7.6)])
        rad = [1.75 * (1 - 0.86 * (i / 12) ** 1.6) for i in range(13)]
        k.tube(pts, rad, "ivory", 12)
        for i, kk in ((1, "acacia"), (3, "redpaint"), (4, "ochre"), (7, "bluebead"), (8, "redpaint")):
            d = (pts[i + 1] - pts[i - 1]).normalized() * 0.42
            k.tube([pts[i] - d, pts[i] + d], rad[i] * 1.10, kk, 12)
        s.rock((5.0, 4.6, 2.6), (e * (H + 5.4), -9.8, 0), "srock")
    shield(k, (0, -12.0, T0 + 5.4), 7.4)
    for e in (-1, 1):
        k.beam((e * 4.4, -11.5, T0 + 1.2), (-e * 4.6, -11.5, T0 + 10.0), 0.3, 0.3, (0, -1, 0), "acacia", 0.05)      # crossed spears
        k.prism([(-0.55, 0), (0, 1.9), (0.55, 0), (0, -0.5)], -0.12, 0.12, "steel", axis="Y", M=Matrix.Translation((-e * 4.8, -11.5, T0 + 10.3)) @ Matrix.Rotation(-e * 0.8, 4, "Y"))
    k.box((1.6, 3.6, 1.6), (0, -9.6, T0 + 5.4), "acacia", 0.2)
    for x, y, z, h in ((-7, -3.2, 24.0, 3.0), (3, -1.2, 27.4, 3.4), (8.4, -2.4, 24.0, 2.8), (-17.0, -4.4, 16.4, 3.0), (17.4, -4.6, 16.0, 3.2)):
        tuft_at(s, x, y, z, h)
    tufts(s, ((-H - 10.6, -11.0, 4.4), (H + 11.0, -11.2, 4.8), (-H - 15.6, -8.0, 3.8), (H + 16.4, -7.6, 4.2), (-H - 2.8, -12.4, 2.6), (H + 2.9, -12.6, 2.6)))
    aloe(s, H + 7.6, -12.6, k=1.1)
    aloe(s, -H - 7.4, -12.6, k=0.95)
    s.weight = 0.85


def cavemouth_f(s):
    """A red kopje: boulders heaped into a doorway, with paintings on the slabs beside it."""
    k, rng = s.k, s.rng
    H, S = JP.tunnel(s, "f")
    for e in (-1, 1):
        z = 0.0
        for i, (w, h) in enumerate(((7.6, 5.0), (6.8, 4.6), (7.4, 4.2))):      # stacked pillars
            s.rock((w, 8.0, h + 1.0), (e * (H + w / 2 - 0.4), -6.6, max(0, z - 0.5)), "rrock_bare", yaw=rng.uniform(-0.15, 0.15), bevel=0.1)
            z += h
        # a flat slab for the paintings
        M = Matrix.Translation((e * (H + 11.4), -6.6, 0)) @ Matrix.Rotation(-e * 0.16, 4, "Z") @ Matrix.Rotation(-0.10, 4, "X")
        k.box((9.6, 2.4, 13.0), (0, 0, 6.2), "rslab", 0.6, M=M)
        F = M @ Matrix.Translation((0, -1.24, 0))
        antelope(k, F @ Matrix.Translation((-1.0, 0, 6.6)) @ Matrix.Diagonal((-e, 1, 1, 1)), 0.88, "redpaint" if e < 0 else "whitepaint")
        antelope(k, F @ Matrix.Translation((1.6, 0, 3.2)) @ Matrix.Diagonal((-e, 1, 1, 1)), 0.62, "whitepaint" if e < 0 else "redpaint")
        hunter(k, F @ Matrix.Translation((-2.6, 0, 1.6)), 0.66, "blackpaint")
        suncircle(k, F @ Matrix.Translation((3.0, 0, 10.6)), 1.35)
        for x, y, a, b, c in ((H + 12.0, -0.8, 12.0, 9.0, 16.0), (H + 18.2, -2.2, 7.6, 8.6, 8.0), (H + 5.6, -10.4, 3.6, 3.2, 2.4), (H + 17.4, -7.6, 4.6, 3.8, 3.4)):
            s.rock((a, b, c), (e * x, y, 0), "rrock")
    rock_ring(s, H, S, "rrock_bare", 5, size=(8.2, 7.0, 5.6))
    s.rock((26, 11.0, 6.0), (0.8, -2.6, S + H + 1.6), "rrock", yaw=0.03, bevel=0.1)              # the lintel, and boulders on it
    for x, y, z, a, b, c in ((-10, 2, 13, 14, 12, 9), (10, 2, 13, 14, 12, 9), (-5.6, -0.6, S + H + 6.6, 9.4, 8.4, 6.6), (4.8, -0.2, S + H + 6.8, 8.4, 7.8, 5.0), (0.4, 1.2, S + H + 11.0, 7.4, 6.6, 4.6)):
        s.rock((a, b, c), (x, y, z), "rrock", bevel=0.12)
    M = Matrix.Translation((0, -9.0, S + H + 4.8))
    suncircle(k, M, 2.5, "ochre", 14)
    g = s.part("Glow")
    for e in (-1, 1):
        x = e * (H + 3.4)
        k.lathe([(0.9, 0), (0.6, 0.6), (0.7, 2.6), (1.7, 3.8), (1.4, 3.9), (0, 3.4)], 10, "clay_red", at=(x, -12.2, 0))
        k.lathe([(1.5, 3.4), (1.62, 3.55), (1.6, 3.75)], 10, "ochre", at=(x, -12.2, 0), caps=False)
        JP.torchfire(g, (x, -12.2, 3.5), 1.05)
    for x, y, z, h in ((-6, -3.4, S + H + 12.4, 2.8), (6.0, -3.0, S + H + 11.2, 2.6), (-15, -3.4, 15.4, 3.0), (15.6, -3.6, 15.4, 3.0)):
        tuft_at(s, x, y, z, h, "grass_r")
    tufts(s, ((-H - 7.0, -11.6, 3.4), (H + 7.4, -11.8, 3.6), (-H - 15.0, -10.4, 4.0), (H + 15.2, -10.4, 4.0)), "grass_r")
    aloe(s, -H - 11.0, -11.6)
    aloe(s, H + 11.6, -11.8, k=0.9)
    s.weight = 0.85


def savannahgate(s):
    """W1_ZoneGate for the savannah: same opening, board and lantern places."""
    k, rng = s.k, s.rng
    half = W1.GATE_OPENING / 2
    g = s.part("Glow")
    for e in (-1, 1):
        px = e * (half + 1.9)
        for dx, dy, top in ((-1.0, -0.8, 21.8), (1.0, -0.8, 21.8), (0.0, 1.0, 24.4)):       # three trunks lashed into one post
            k.tube([(px + dx * 1.1, dy * 1.1, 0), (px + dx, dy, 10), (px + dx * 0.9, dy * 0.9, top)], [0.98, 0.84, 0.74], "acacia", 9)
        for z in (3.6, 9.0, 18.4):
            k.tube([(px, 0, z - 0.5), (px, 0, z + 0.5)], 2.06, "rope", 14)
        for z, kk in ((4.5, "redpaint"), (17.3, "redpaint"), (16.7, "ochre")):
            k.tube([(px, 0, z - 0.2), (px, 0, z + 0.2)], 2.02, kk, 14)
        shield(k, (px, -2.0, 13.0), 6.4, trim="redpaint" if e < 0 else "bluebead")
        horns(k, (px, -1.2, 23.2), 4.2, 5.6, 0.62)
        k.lathe([(1.1, 0), (1.3, 0.8), (0.9, 1.7), (0, 1.9)], 10, "acacia", at=(px, -1.2, 22.3))
        for x, y, a, b, c in ((half + 2.0, 0.2, 7.6, 7.0, 2.4), (half + 7.4, 0.8, 6.4, 6.6, 6.4), (half + 12.0, 1.0, 6.8, 6.6, 4.2), (half + 6.6, -3.8, 3.4, 3.0, 2.0)):
            s.rock((a, b, c), (e * x, y, 0), "srock")
        lx = px - e * 3.9                                     # lantern: a pierced calabash on a bracket
        k.beam((px - e * 1.4, -0.9, 12.4), (lx, -0.9, 12.4), 0.36, 0.36, (0, -1, 0), "acacia", 0.05)
        k.tube([(lx, -0.9, 12.3), (lx, -0.9, 11.6)], 0.06, "rope", 5)
        k.lathe([(0.0, 1.95), (0.45, 1.62), (0.78, 1.36), (0.6, 1.3)], 10, "calabash", at=(lx, -0.9, 9.7))
        k.lathe([(0.62, 0.32), (0.5, -0.06), (0.0, -0.16)], 10, "calabash", at=(lx, -0.9, 9.7))
        g.lathe([(0.0, 0.2), (0.6, 0.3), (0.72, 0.85), (0.62, 1.36), (0.0, 1.4)], 10, "pod", at=(lx, -0.9, 9.7), caps=False)
        tufts(s, ((e * (half + 5.0), -5.4, 4.0), (e * (half + 10.4), -4.6, 4.8), (e * (half + 14.6), -3.2, 3.8)))
        aloe(s, e * (half + 8.2), -5.4, k=0.9)
    for y, z in ((-0.55, 20.1), (0.55, 20.1)):
        k.tube([(-half - 5.4, y, z), (0, y, z + 0.5), (half + 5.4, y, z)], [0.56, 0.62, 0.56], "acacia", 9)
    # a narrow ridge of thatch over the whole width
    for d, z0, z1, w0 in ((2.7, 21.4, 23.6, 2.7), (1.7, 23.0, 25.0, 1.7)):
        L = half + 0.4 if d > 2 else half - 0.4
        k.prism([(-w0, z0), (-w0 + 0.2, z0 - 0.5), (0, z1 - 0.7), (w0 - 0.2, z0 - 0.5), (w0, z0), (0, z1)], -L, L, "savthatch", axis="X", bevel=0.12)
    k.tube([(-half - 0.6, 0, 25.1), (0, 0, 25.3), (half + 0.6, 0, 25.1)], 0.46, "rope", 8)
    for i in range(11):
        x = -20 + 4 * i
        k.beam((x, -0.9, 24.5), (x + 0.9, 0.9, 24.5), 0.26, 0.26, (0, 0, 1), "acacia", 0.04)
    for x in (-6.6, 6.6):
        k.tube([(x, -0.6, 20.4), (x, -0.6, 18.9)], 0.13, "rope", 6)
    k.box((17.4, 0.55, 5.4), (0, -0.45, 16.3), "timber", 0.15)
    s.part("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "oak", 0.08)
    for x in (-8.7, 8.7):
        k.tube([(x, -0.6, 13.0), (x, -0.6, 19.6)], 0.36, "ivory", 8)
        for z, kk in ((13.5, "redpaint"), (19.0, "redpaint")):
            k.tube([(x, -0.6, z - 0.25), (x, -0.6, z + 0.25)], 0.46, kk, 8)
    for i in range(12):                                      # a string of beads and pennants either side of the board
        for e in (-1, 1):
            t = i / 11
            p = V(e * (9.6 + 10.0 * t), -1.0, 19.4 - 1.9 * math.sin(math.pi * t))
            if i % 2 == 0:
                k.lathe([(0, -0.3), (0.32, 0), (0, 0.3)], 7, ("redpaint", "ochre", "bluebead")[i // 2 % 3], at=tuple(p))
            else:
                k.prism([(p.x - 0.6, p.z + 0.1), (p.x + 0.6, p.z + 0.1), (p.x, p.z - 1.7)], p.y - 0.06, p.y + 0.06, ("flag_b", "flag_a", "flag_d")[i // 2 % 3], axis="Y")
    for e in (-1, 1):
        k.tube([V(e * (9.6 + 10.0 * i / 11), -1.0, 19.5 - 1.9 * math.sin(math.pi * i / 11)) for i in range(12)], 0.09, "rope", 5)
    s.weight = 0.8


def topping(s, spots, cell):
    for x, y, z, h in spots:
        tuft_at(s, x, y, z, h, cell)


def cliff_a(s):
    """Broad shelves of tan rock, stepping back."""
    for a in ((-12.6, 0.4, 15, 13, 20, 4), (0, 1.4, 16, 13, 26.5, 5), (12.6, 0.4, 15, 13, 22, 4), (-6.0, 4.2, 12, 9, 28, 5), (7.0, 4.2, 12, 9, 28.5, 5), (-4.8, -5.2, 10, 6, 8.6, 2), (13.6, -4.8, 9, 6, 6.8, 2), (-15.4, -4.8, 7, 5, 5.0, 1)):
        strata(s, "srock", *a)
    topping(s, ((-13.0, -1.6, 19.8, 3.4), (-9.4, -2.2, 19.6, 2.8), (0.6, -1.2, 26.2, 3.6), (4.0, -0.4, 26.0, 2.8), (12.0, -1.8, 21.8, 3.4), (15.4, -1.2, 21.6, 2.8), (-5.0, -5.0, 8.4, 2.8), (13.4, -4.8, 6.6, 2.6)), "grass")
    s.g.puff((-11.0, 1.8, 21.4), (3.4, 2.6, 1.7), 3.6, 1.0, ("puff_l", "puff_m", "puff_d"))
    s.g.puff((13.8, 2.0, 23.4), (3.6, 2.6, 1.8), 3.6, 1.0, ("gold_l", "gold_l", "gold_d"))
    s.g.bake_puffs()
    tufts(s, ((-10.2, -8.0, 4.2), (2.0, -8.0, 4.8), (7.0, -7.6, 3.8), (18.0, -7.0, 4.0)))
    aloe(s, -0.8, -8.6)
    s.weight = 0.6


def cliff_b(s):
    """A kopje: huge round boulders heaped on each other."""
    for x, y, z, a, b, c in ((-9.6, 0, 0, 13, 12, 12), (0.6, 1.0, 0, 13, 12, 14.5), (10.2, 0, 0, 12.4, 12, 11), (-4.8, -4.6, 0, 8, 6.6, 6.4), (5.8, -5.0, 0, 7, 6, 5.0),
                            (-7.4, 1.6, 11.0, 11.6, 10.4, 10.0), (3.2, 2.2, 13.0, 12.4, 10.6, 9.6), (10.8, 1.4, 10.0, 9.0, 9.0, 8.6), (-2.4, 2.8, 20.4, 11.0, 9.0, 8.0), (6.6, 3.0, 20.8, 7.6, 7.0, 6.0)):
        s.rock((a, b, c), (x, y, z), "srock", bevel=0.13)
    topping(s, ((-2.6, 0.4, 28.0, 3.4), (6.6, 1.0, 26.4, 3.0), (-9.8, -1.4, 20.6, 3.0), (11.4, -1.4, 18.2, 3.0), (-5.0, -4.6, 6.2, 2.4)), "grass")
    s.g.puff((-1.0, 3.4, 29.2), (3.8, 3.0, 1.9), 3.6, 1.0, ("puff_l", "puff_m", "puff_d"))
    s.g.bake_puffs()
    tufts(s, ((-13.0, -6.2, 4.4), (0.6, -7.4, 4.0), (11.4, -6.8, 4.6)))
    aloe(s, -9.4, -7.4, k=1.1)
    aloe(s, 6.2, -5.0, 4.9, 0.7)
    s.weight = 0.66


def cliff_c(s):
    """A long wall with a shady ledge, an old fig prising it apart and vines hanging from the lip."""
    k = s.k
    for a in ((-18, 0.6, 13, 13, 23.0, 4), (18.4, 0.6, 13, 13, 20.5, 4), (-7, 5.0, 17, 9, 27.0, 5), (8, 5.0, 17, 9, 28.0, 5), (-21.4, -4.4, 7, 6, 7.0, 2), (21.8, -4.6, 6, 6, 6.0, 1)):
        strata(s, "srock", *a)
    s.rock((27, 10, 8.0), (0.4, 1.0, 0), "srock", yaw=0.0)
    s.rock((29, 11.5, 5.4), (0.4, 0.4, 19.0), "srock", yaw=0.0)
    for x, w in ((-10.4, 4.2), (-1.0, 3.6), (9.6, 4.6)):         # pillars left standing in the ledge
        s.rock((w, 5.0, 13.0), (x, 0.2, 7.0), "srock")
    for pts, r in ((((3.0, 0.4, 25.6), (3.8, -4.8, 24.6), (4.6, -6.2, 19.0), (3.4, -5.6, 11.0), (5.0, -6.2, 5.6), (4.4, -7.4, -0.1)), 1.0),
                   (((2.0, 0.4, 25.6), (0.6, -5.0, 24.4), (0.0, -6.2, 17.6), (1.6, -5.6, 9.4), (-0.6, -7.2, -0.1)), 0.75),
                   (((4.4, 0.4, 25.6), (7.4, -5.0, 24.0), (8.4, -6.4, 17.0), (7.4, -6.4, 7.8), (9.4, -7.6, -0.1)), 0.7)):
        q = sm([V(*p) for p in pts])
        k.tube(q, [r * (1.15 - 0.5 * i / (len(q) - 1)) for i in range(len(q))], "baobabwood", 8)
    k.tube(sm([V(3.2, 0.4, 24.0), V(2.6, 0, 28.0), V(4.0, -0.6, 31.6)]), [1.5 - 0.13 * i for i in range(7)], "baobabwood", 9)
    for x, y, z, r in ((4.2, -0.8, 33.0, 4.4), (0.0, 0.0, 31.4, 3.0), (8.2, 0.4, 31.6, 3.2)):
        s.g.puff((x, y, z), (r * 1.25, r * 1.1, r * 0.6), 4.0, 1.0)
    s.g.bake_puffs()
    topping(s, ((-17.4, -1.4, 22.8, 3.4), (-13.8, -0.8, 24.0, 2.8), (17.8, -1.4, 20.2, 3.4), (-7.0, -2.8, 24.2, 3.0), (12.0, -2.8, 24.2, 3.0)), "grass")
    for x, z, L in ((-10.6, 24.0, 6.4), (-5.4, 24.0, 4.6), (11.6, 24.0, 5.6)):
        s.hang(x, -5.6, z, L, 3.0)
    tufts(s, ((-14.6, -7.4, 4.6), (-5.0, -7.0, 3.8), (14.0, -7.0, 4.6)))
    aloe(s, 17.0, -7.6, k=1.1)
    s.weight = 0.6


def redcliff_a(s):
    """Tall red buttes with flat tops."""
    for a in ((-12.4, 0.6, 13.4, 13, 22, 5), (1.0, 1.4, 15, 13, 30.5, 7), (13.4, 0.6, 12.4, 13, 24.5, 5), (-5.6, 4.6, 11, 9, 26, 5), (8.4, 4.8, 10, 9, 27.5, 5), (-6.4, -5.2, 8, 6, 10.4, 3), (7.6, -5.6, 7, 5.6, 6.4, 2), (-17.2, -4.6, 6, 5, 4.4, 1)):
        strata(s, "rrock", *a, lip=0.13)
    topping(s, ((-12.4, -1.2, 21.8, 3.0), (1.0, -0.8, 30.2, 3.4), (3.8, 0.2, 30.2, 2.6), (13.4, -1.2, 24.2, 3.0), (-6.4, -4.8, 10.2, 2.4)), "grass_r")
    s.g.puff((-1.4, 2.4, 31.6), (3.4, 2.6, 1.6), 3.4, 1.0, ("rust", "rust", "gold_d"))
    s.g.bake_puffs()
    tufts(s, ((-12.0, -7.8, 4.2), (1.4, -7.6, 4.2), (13.4, -7.4, 4.4)), "grass_r")
    aloe(s, -1.6, -8.2)
    s.weight = 0.6


def redcliff_b(s):
    """Hoodoos: columns of soft red rock, each under a hard cap."""
    for x, y, r, h in ((-10.6, 0.4, 5.6, 21), (-0.6, 1.6, 6.4, 28.5), (9.8, 0.2, 5.8, 23.5), (-5.4, -4.6, 3.8, 12), (5.0, -5.0, 3.4, 8.6), (14.4, -3.6, 3.2, 11)):
        z, n = 0.0, 4 if h > 15 else 2
        for i in range(n):
            t = (h - 3.0) / n
            w = r * 2 * (1.05, 0.84, 0.72, 0.62)[i] if n == 4 else r * 2 * (1.0, 0.68)[i]
            s.rock((w, w, t + 1.4), (x, y + 0.2 * i, max(0, z - 0.7)), "rrock_bare", bevel=0.13)
            z += t
        s.rock((r * 1.75, r * 1.75, 3.8), (x, y + 0.6, h - 3.6), "rrock", bevel=0.12)
    s.rock((26, 8, 17), (0.4, 5.6, 0), "rrock", yaw=0.0)
    topping(s, ((-10.6, -0.4, 21.0, 2.8), (-0.6, 0.6, 28.5, 3.2), (9.8, -0.6, 23.4, 2.8)), "grass_r")
    tufts(s, ((-14.0, -5.8, 4.2), (0.2, -7.0, 4.4), (10.0, -7.0, 4.0)), "grass_r")
    aloe(s, -9.4, -7.4, k=1.1)
    s.weight = 0.66


def redcliff_c(s):
    """A wide red wall with a gallery of old paintings under its brow."""
    k = s.k
    for a in ((-18.4, 0.6, 12, 13, 24.5, 5), (18.6, 0.6, 12, 13, 21.5, 5), (-7, 5.0, 17, 9, 27.5, 5), (8, 5.0, 17, 9, 26.5, 5), (-21.8, -4.4, 6.4, 6, 6.0, 2), (21.8, -4.4, 7, 6, 8.0, 2)):
        strata(s, "rrock", *a, lip=0.12)
    k.box((26, 6.0, 15.6), (0, 1.0, 7.8), "rslab", 0.7)
    s.rock((30, 13, 6.0), (0, 0.4, 14.8), "rrock", yaw=0.0)
    s.rock((29, 11, 3.0), (0, -1.0, 0), "rrock", yaw=0.0)
    F = Matrix.Translation((0, -2.06, 0))
    for x, z, u, kk, e in ((-9.0, 7.6, 1.15, "redpaint", 1), (-2.4, 8.4, 1.0, "whitepaint", 1), (3.6, 7.4, 1.15, "ochre", 1), (-6.0, 3.9, 0.72, "blackpaint", 1), (0.4, 3.9, 0.76, "redpaint", 1), (9.4, 4.4, 0.8, "whitepaint", -1)):
        antelope(k, F @ Matrix.Translation((x, 0, z)) @ Matrix.Diagonal((e, 1, 1, 1)), u, kk)
    for x, z in ((8.4, 8.8), (10.2, 9.0), (5.4, 3.8)):
        hunter(k, F @ Matrix.Translation((x, 0, z)), 0.9, "blackpaint")
    suncircle(k, F @ Matrix.Translation((-10.4, 0, 5.4)), 1.7)
    topping(s, ((-18.4, -1.2, 24.2, 3.2), (18.6, -1.2, 21.2, 3.2), (-6.0, -3.2, 20.4, 2.8), (7.4, -3.2, 20.4, 3.0)), "grass_r")
    s.g.puff((-1.0, 1.8, 28.2), (4.4, 3.0, 1.9), 3.6, 1.0, ("rust", "rust", "gold_d"))
    s.g.bake_puffs()
    tufts(s, ((-15.0, -7.4, 4.4), (-3.4, -7.4, 3.0), (14.6, -7.4, 4.4)), "grass_r")
    aloe(s, 6.6, -7.6)
    s.weight = 0.6


def rock_a(s):
    for x, y, a, b, c in ((-1.6, 0.8, 6.8, 5.8, 5.4), (3.4, 0.2, 5.4, 4.8, 3.2), (-5.0, -0.8, 3.6, 3.2, 2.0), (0.8, -3.0, 3.0, 2.4, 1.4)):
        s.rock((a, b, c), (x, y, 0), "srock")
    tuft_at(s, -1.4, 0.6, 5.1, 2.6)
    tufts(s, ((-3.0, -3.1, 3.0), (5.6, -2.4, 3.4)))


def rock_b(s):
    """Three flat stones, the sort lizards like."""
    s.rock((7.6, 5.8, 2.0), (0, 0.4, 0), "srock")
    s.rock((5.6, 4.6, 1.8), (-0.8, 0.8, 1.7), "srock")
    s.rock((3.2, 2.8, 1.4), (4.6, -1.4, 0), "srock")
    aloe(s, -3.6, -2.4, k=0.75)
    tufts(s, ((2.4, 3.2, 3.4),))


def rock_red(s):
    for x, y, a, b, c in ((-1.8, 0.8, 6.0, 5.4, 6.6), (3.0, 0.4, 5.2, 4.6, 4.0), (-4.8, -1.0, 3.2, 3.0, 2.0), (0.8, -3.0, 2.8, 2.4, 1.3)):
        s.rock((a, b, c), (x, y, 0), "rrock")
    tufts(s, ((-3.0, -3.2, 2.8), (5.4, -2.2, 3.0)), "grass_r")
    aloe(s, 3.0, -2.8, k=0.7)


# ===========================================================================
# Zone 7: Golden Plains
# ===========================================================================

def spire(k, x, y, r, h, lean=(0, 0), key="termite", sides=9):
    pts = sm([V(x, y, -0.2), V(x + lean[0] * 0.2, y + lean[1] * 0.2, h * 0.35), V(x + lean[0] * 0.6, y + lean[1] * 0.6, h * 0.72), V(x + lean[0], y + lean[1], h)])
    k.tube(pts, [r * (1.0 + 0.12 * math.sin(i * 2.2) * (0 < i < 8)) * (1 - 0.84 * (i / 9) ** 1.5) for i in range(10)], key, sides)


def termitemound(s):
    k = s.k
    spire(k, 0, 0, 2.2, 9.4, (0.6, 0.2))
    for x, y, r, h, l in ((-1.8, -0.4, 1.4, 6.0, (-0.6, 0)), (1.9, -0.2, 1.3, 5.2, (0.7, -0.2)), (0.5, -1.6, 1.1, 3.8, (0.1, -0.5)), (-0.5, 1.7, 1.2, 4.6, (0, 0.5)), (-2.8, -1.4, 0.8, 2.2, (-0.3, -0.2))):
        spire(k, x, y, r, h, l)
    tufts(s, ((-3.6, 1.0, 3.4), (3.3, -1.4, 3.0)))


def termitetowers(s):
    k = s.k
    for x, y, r, h, l in ((-2.6, 0.4, 2.0, 12.6, (0.4, 0)), (2.0, 0.9, 1.8, 10.0, (0.8, 0.2)), (-0.4, -1.4, 1.5, 6.6, (0.1, -0.4)), (4.6, -0.8, 1.3, 5.4, (0.6, -0.2)), (-5.0, -0.8, 1.3, 6.0, (-0.6, 0)), (0.0, 1.8, 1.6, 7.6, (0, 0.4))):
        spire(k, x, y, r, h, l)
    s.rock((11.4, 5.6, 1.6), (-0.2, 0, 0), "srock", yaw=0.0)
    tufts(s, ((-6.2, 1.4, 3.8), (6.0, 1.2, 4.2), (2.4, -3.0, 2.8)))


def kraalfence(s):
    """Twelve studs of thorn fence; lengths of it join end to end along X."""
    k, rng = s.k, s.rng
    for i in range(7):
        x = -6 + 2 * i
        h = 5.0 + 0.4 * math.sin(i * 2.4)
        k.tube([(x, 0, -0.1), (x + rng.uniform(-0.12, 0.12), 0, h)], [0.34, 0.26], "acacia", 7)
        k.lathe([(0.34, 0), (0.2, 0.3), (0, 0.42)], 7, "endgrain", at=(x, 0, h - 0.1))
    for j, z in enumerate((0.9, 1.9, 2.9, 3.9)):               # wands woven in and out
        for ph in (0, 1):
            k.tube([V(-6 + i, 0.42 * (-1) ** ((i // 2) + j + ph) * (i % 2 == 0), z + 0.34 * ph + 0.1 * math.sin(i * 1.7 + j)) for i in range(13)], 0.16, "thorn", 5)
    for i in range(12):                                      # thorns along the top
        x = rng.uniform(-5.7, 5.7)
        k.tube([(x, 0, 3.8), (x + rng.uniform(-0.9, 0.9), rng.uniform(-0.7, 0.4), 5.7 + rng.uniform(-0.3, 0.4))], [0.13, 0.03], "thorn", 4)
    tufts(s, ((-3.6, -0.9, 2.6), (2.8, -1.0, 3.0)))


def cone_thatch(k, x, y, z, r, h, key="savthatch", sides=20, tiers=3):
    """A cone of thatch in overlapping skirts."""
    for i in range(tiers):
        t0, t1 = i / tiers, min(1.0, (i + 1.28) / tiers)
        k.lathe([(r * (1 - t0) - 0.25, h * t0 - 0.55), (r * (1 - t0) + 0.1, h * t0 - 0.1), (max(0.0, r * (1 - t1)), h * t1)], sides, key, at=(x, y, z), rot=i * 0.1)
    k.lathe([(0.75, 0), (0.62, 0.7), (0.3, 1.3), (0, 1.5)], 9, "rope", at=(x, y, z + h - 0.7))


def roundhut(s):
    """A mud-walled hut with a painted band and a deep thatched roof."""
    k = s.k
    k.lathe([(5.9, 0), (5.9, 0.6), (5.5, 0.7)], 24, "srock", at=(0, 0, 0))
    k.lathe([(5.1, 0.4), (5.1, 6.6), (4.7, 6.8)], 24, "mudwall")
    for z, w, kk in ((1.0, 0.5, "clay_red"), (4.0, 0.3, "whitepaint"), (5.8, 0.3, "whitepaint")):
        k.lathe([(5.05, z), (5.2, z), (5.2, z + w), (5.05, z + w)], 24, kk, caps=False)
    ring_zigzag(k, 5.12, 4.5, 1.0, 24, "clay_red")
    k.box((3.4, 1.2, 5.0), (0, -4.7, 3.0), "mudpale", 0.3)
    k.lathe([(1.7, -0.6), (1.7, 0.6)], 16, "mudpale", M=Matrix.Translation((0, -4.7, 5.4)) @ FRONT)
    k.box((2.2, 0.5, 4.4), (0, -5.2, 2.8), "dark", 0.1)
    k.box((0.95, 0.24, 4.2), (-0.62, -5.45, 2.8), "weave", 0.05)
    for e in (-1, 1):
        k.lathe([(0.85, -0.1), (0.85, 0.2), (0.55, 0.2), (0.5, 0.05), (0, 0.05)], 12, "whitepaint", M=Matrix.Translation((e * 3.35, -3.86, 2.9)) @ Matrix.Rotation(e * 0.7, 4, "Z") @ FRONT)
    for i in range(12):
        p = polar(TAU * i / 12 + 0.26, 6.5)
        k.tube([p, p + UP * 6.7], 0.24, "acacia", 6)
    cone_thatch(k, 0, 0, 7.0, 7.9, 7.4)
    k.lathe([(0.95, 0), (1.15, 0.7), (0.8, 1.4), (0.5, 1.6), (0.6, 1.8), (0.4, 1.8), (0, 1.3)], 11, "clay_red", at=(4.6, -5.8, 0))
    k.lathe([(1.12, 0.6), (1.2, 0.75), (1.1, 0.9)], 11, "ochre", at=(4.6, -5.8, 0), caps=False)
    k.lathe([(0.8, 0), (1.1, 0.5), (1.2, 1.1), (1.0, 1.1), (0, 0.6)], 12, "weave", at=(-4.8, -5.7, 0))
    tufts(s, ((-6.6, -3.2, 3.2), (6.8, -2.6, 3.4)))
    s.weight = 0.9


def grainstore(s):
    """A woven store on legs, out of reach of goats."""
    k = s.k
    for i in range(6):
        p = polar(TAU * i / 6 + 0.26, 2.5)
        k.tube([p * 1.15, p + UP * 3.4], [0.34, 0.28], "acacia", 7)
        k.lathe([(0.3, 0), (0.75, 0.2), (0.7, 0.4), (0.3, 0.5)], 9, "srock", at=(p.x * 1.04, p.y * 1.04, 2.3), caps=False)
    k.lathe([(3.1, 3.2), (3.2, 3.6), (0, 3.6)], 16, "deck")
    k.lathe([(2.5, 3.5), (3.2, 5.0), (3.35, 6.6), (2.9, 8.4), (2.5, 8.8)], 16, "weave")
    for z, r in ((4.7, 3.15), (7.0, 3.36)):
        k.lathe([(r, 0), (r + 0.16, 0.18), (r, 0.36)], 16, "rope", at=(0, 0, z), caps=False)
    k.box((1.5, 0.5, 1.6), (0, -3.25, 6.0), "oak_v", 0.1)
    k.box((1.9, 0.3, 0.3), (0, -3.5, 6.0), "acacia", 0.05)
    cone_thatch(k, 0, 0, 9.0, 4.7, 4.6, tiers=2)
    for e in (-1, 1):
        k.beam((e * 0.55, -5.2, 0), (e * 0.55, -3.3, 5.2), 0.24, 0.24, (0, -1, 0), "thorn", 0.03)
    for i in range(4):
        t = (i + 0.7) / 4.6
        k.beam((-0.8, -5.2 + 1.9 * t, 5.2 * t), (0.8, -5.2 + 1.9 * t, 5.2 * t), 0.2, 0.2, (0, 0, 1), "thorn", 0.02)
    tufts(s, ((3.2, -1.8, 2.8), (-3.2, 1.0, 3.0)))


def drums(s):
    k = s.k
    for x, y, r, h, kk in ((-2.3, 0.3, 1.25, 4.6, "acacia"), (0.6, 0.7, 1.55, 5.6, "calabash_dark"), (2.9, -0.4, 1.05, 3.6, "acacia")):
        k.lathe([(r * 0.78, 0), (r * 0.62, h * 0.22), (r * 0.60, h * 0.42), (r * 0.98, h * 0.72), (r, h * 0.95)], 14, kk, at=(x, y, 0))
        k.lathe([(r * 1.02, h * 0.93), (r * 1.02, h), (r * 0.9, h + 0.1), (0, h + 0.12)], 14, "hide", at=(x, y, 0))
        for z in (0.44, 0.92):
            q = r * (0.68 if z < 0.5 else 1.04)
            k.lathe([(q, -0.12), (q + 0.1, 0), (q, 0.12)], 14, "rope", at=(x, y, h * z), caps=False)
        for i in range(12):
            a, b = polar(TAU * i / 12, r * 1.03), polar(TAU * (i + (0.5 if i % 2 else -0.5)) / 12, r * 0.70)
            k.tube([V(x, y, h * 0.92) + a, V(x, y, h * 0.62) + polar(TAU * i / 12, r * 0.92), V(x, y, h * 0.45) + b], 0.05, "whitepaint", 4)
        k.lathe([(r * 0.68, h * 0.1), (r * 0.76, h * 0.1), (r * 0.70, h * 0.17)], 14, "redpaint", at=(x, y, 0), caps=False)
    k.lathe([(1.0, 0), (1.15, 0.3), (1.0, 1.0), (0.85, 1.05), (0, 1.0)], 12, "hide", at=(-0.8, -2.2, 0))       # a stool
    for e in (-1, 1):
        k.tube([(-0.8 + e * 0.2, -2.9, 1.2), (-0.8 + e * 0.9, -1.4, 1.25)], 0.1, "acacia", 5)


def acacialog(s):
    k = s.k
    pts = sm([V(-7.2, 0.6, 1.5), V(-3, 0, 1.5), V(2, 0.2, 1.7), V(6.4, -0.4, 2.4)])
    k.tube(pts, [1.5 - 0.05 * i for i in range(10)], "acacia", 11)
    k.lathe([(1.45, -0.1), (1.5, 0.05), (1.2, 0.12), (0, 0.12)], 11, "endgrain", M=Matrix.Translation((-7.2, 0.6, 1.5)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"))
    for a, b, c, r in (((1.0, 0.2, 2.4), (1.6, -0.6, 4.6), (3.2, -1.0, 6.4), 0.6), ((4.8, -0.2, 2.8), (7.4, 0.6, 4.6), (9.2, 1.0, 7.0), 0.6), ((3.6, 0.6, 2.2), (4.6, 2.8, 2.4), (6.0, 4.2, 3.4), 0.5), ((6.2, -0.4, 2.4), (8.6, -1.6, 2.6), (10.4, -2.0, 4.0), 0.7)):
        k.tube(sm([V(*a), V(*b), V(*c)]), [r * (1 - 0.14 * i) for i in range(7)], "acacia", 6)
    for i in range(6):                                       # the root plate it tore up
        a = i * TAU / 6 + 0.3
        k.tube([(-6.8, 0.6, 1.6), (-7.8, 0.6 + math.cos(a) * 1.6, 1.8 + math.sin(a) * 1.5), (-8.4, 0.6 + math.cos(a) * 2.6, max(0.1, 1.9 + math.sin(a) * 2.5))], [0.6, 0.4, 0.1], "acacia", 6)
    for x, y, z, r in ((3.4, -1.1, 6.8, 1.7), (9.3, 1.0, 7.4, 1.5)):
        s.g.puff((x, y, z), (r * 1.3, r * 1.3, r * 0.5), 2.6, 1.0, ("gold_l", "gold_l", "gold_d"))
    s.g.bake_puffs()
    tufts(s, ((-4.0, -1.9, 3.0), (0.0, 1.9, 3.6), (4.4, -2.4, 2.8)))


def hornpost(s):
    """A carved way-post with a shield and long horns."""
    k = s.k
    s.rock((3.6, 3.4, 1.4), (0, 0, 0), "srock")
    k.tube([(0, 0, 0), (0, 0, 8.6)], [0.66, 0.54], "acacia", 9)
    for z, kk in ((2.0, "redpaint"), (2.5, "whitepaint"), (7.4, "redpaint"), (7.9, "ochre")):
        k.tube([(0, 0, z - 0.2), (0, 0, z + 0.2)], 0.74, kk, 9)
    shield(k, (0, -0.75, 5.0), 4.2)
    k.lathe([(0.6, 0), (0.95, 0.5), (0.8, 1.2), (0.3, 1.6), (0, 1.65)], 10, "calabash_dark", at=(0, 0, 8.4))
    horns(k, (0, 0, 9.3), 2.6, 3.8, 0.42)
    for e in (-1, 1):
        for i, kk in enumerate(("bluebead", "redpaint", "ochre")):
            k.lathe([(0, -0.22), (0.22, 0), (0, 0.22)], 6, kk, at=(e * 0.95, -0.2, 8.1 - 0.5 * i))
        k.tube([(e * 0.6, -0.1, 8.7), (e * 0.95, -0.2, 8.3), (e * 0.95, -0.2, 6.9)], 0.05, "rope", 4)
    tufts(s, ((1.7, -0.8, 2.2), (-1.7, 0.6, 2.6)))


def gourds(s):
    """Calabashes and baskets, set out to dry."""
    k = s.k
    k.lathe([(4.2, 0), (4.2, 0.16), (0, 0.2)], 22, "weave")
    k.lathe([(4.2, 0.02), (4.36, 0.12), (4.2, 0.24)], 22, "clay_red", caps=False)
    for x, y, r, h, kk in ((-1.9, 0.8, 1.3, 3.6, "calabash"), (0.7, 1.2, 1.55, 4.2, "calabash_dark"), (2.6, 0.2, 1.0, 2.8, "calabash"), (-0.4, -1.3, 0.95, 2.4, "calabash")):
        k.lathe([(r * 0.5, 0), (r * 0.95, h * 0.12), (r, h * 0.28), (r * 0.72, h * 0.48), (r * 0.36, h * 0.62), (r * 0.42, h * 0.78), (r * 0.3, h * 0.94), (0.12, h)], 13, kk, at=(x, y, 0.18))
        k.lathe([(r * 1.0, h * 0.24), (r * 1.05, h * 0.28), (r * 0.98, h * 0.33)], 13, "whitepaint" if kk != "calabash" else "clay_red", at=(x, y, 0.18), caps=False)
        k.lathe([(0.16, h * 0.96), (0.12, h * 1.1), (0, h * 1.12)], 6, "stalk", at=(x, y, 0.18))
    k.lathe([(0.9, 0), (1.35, 0.6), (1.55, 1.3), (1.35, 1.3), (0, 0.9)], 14, "weave", at=(-3.0, -1.4, 0.1))
    k.lathe([(1.35, 0), (0.7, 0.5), (0, 0.6)], 12, "ochre", at=(-3.0, -1.4, 1.1))
    k.lathe([(0.8, 0), (1.15, 0.5), (1.3, 1.0), (1.1, 1.0), (0, 0.7)], 13, "weave", at=(2.0, -2.0, 0.1))
    for i in range(6):
        a = i * TAU / 6
        s.rock((0.75, 0.75, 0.7), (2.0 + 0.5 * math.cos(a), -2.0 + 0.5 * math.sin(a), 0.85), "clay_red", bevel=0.2)


def ladder(k, x, y0, z0, y1, z1, w=1.3, n=9, key="acacia"):
    for e in (-1, 1):
        k.beam((x + e * w / 2, y0, z0), (x + e * w / 2, y1, z1), 0.3, 0.3, (0, -1, 0), key, 0.05)
    for i in range(n):
        t = (i + 0.6) / n
        k.beam((x - w / 2 - 0.2, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t), (x + w / 2 + 0.2, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t), 0.24, 0.24, (0, 0, 1), "thorn", 0.03)


def safaritower(s):
    """Golden Plains' landmark: a lookout on crossed legs, with a thatched roof and a telescope."""
    k, rng = s.k, s.rng
    F0 = 14.0
    foot, head = 6.4, 4.4
    for ex in (-1, 1):
        for ey in (-1, 1):
            k.tube([(ex * foot, ey * foot, 0), (ex * head, ey * head, F0 + 8.2)], [0.66, 0.44], "acacia", 8)
            s.rock((2.8, 2.8, 1.2), (ex * foot, ey * foot, 0), "srock")
    at = lambda ex, ey, z: V(ex * (foot + (head - foot) * z / (F0 + 8.2)), ey * (foot + (head - foot) * z / (F0 + 8.2)), z)
    for z0, z1 in ((0.8, 7.0), (7.0, 13.4)):
        for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            for p, q in ((a, b), (b, a)):
                k.tube([at(*p, z0), at(*q, z1)], 0.27, "thorn", 6)
            k.tube([at(*a, z1), at(*b, z1)], 0.3, "acacia", 6)
        for ex in (-1, 1):
            for ey in (-1, 1):
                p = at(ex, ey, z1)
                lash(k, p, (0, 0, 1), 0.72, 0.8)
    for i in range(13):
        k.box((0.98, 12.4 + rng.uniform(-0.4, 0.4), 0.4), (-6 + i, 0, F0), "deck", 0.05)
    for y in (-5.4, 0, 5.4):
        k.tube([(-6.8, y, F0 - 0.5), (6.8, y, F0 - 0.5)], 0.36, "acacia", 7)
    for a, b in (((-6, -6), (-6, 6)), ((6, 6), (6, -6)), ((-6, 6), (6, 6)), ((-6, -6), (-1.6, -6)), ((1.6, -6), (6, -6))):
        a, b = V(a[0], a[1], F0), V(b[0], b[1], F0)
        for z in (1.5, 3.0):
            k.tube([a + UP * z, b + UP * z], 0.2, "thorn", 6)
        fence(k, a, b, 3.2, "thorn", 1.5)
    for e in (-1, 1):
        shield(k, (e * 3.9, -6.35, F0 + 1.7), 3.4, trim="redpaint" if e < 0 else "bluebead")
    # four-sided roof in two skirts
    for r, z0, z1, q in ((7.8, 21.6, 25.6, 0.42), (4.4, 24.4, 29.0, 0.06)):
        a = [V(ex * r, ey * r, z0) for ex, ey in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        k.loft([[p - UP * 0.6 for p in a], a, [V(p.x * q, p.y * q, z1) for p in a]], "savthatch", bevel=0.14)
    horns(k, (0, 0, 28.4), 1.9, 2.8, 0.34)
    k.tube([(0, 0, 28.0), (0, 0, 33.0)], 0.16, "acacia", 6)
    k.prism([(0.1, 32.8), (3.8, 31.9), (0.1, 30.8)], -0.07, 0.07, "flag_a", axis="Y")
    ladder(k, 0, -8.6, 0, -6.2, F0 + 0.4, 1.6, 12)
    k.tube([(2.4, -4.2, F0), (2.4, -4.2, F0 + 3.4)], 0.16, "acacia", 6)
    k.tube([(2.3, -3.0, F0 + 3.4), (2.5, -5.6, F0 + 4.1)], [0.28, 0.42], "brass", 9)
    k.box((2.0, 1.6, 1.4), (-3.6, 3.6, F0 + 0.9), "oak", 0.08)
    g = s.part("Glow")
    for e in (-1, 1):
        k.tube([(e * 5.6, -6.6, 21.2), (e * 5.6, -6.6, 20.4)], 0.05, "rope", 4)
        k.lathe([(0, 1.5), (0.6, 1.1), (0.5, 1.05)], 9, "calabash", at=(e * 5.6, -6.6, 19.0))
        g.lathe([(0, 0), (0.5, 0.1), (0.58, 0.6), (0.5, 1.1), (0, 1.15)], 9, "pod", at=(e * 5.6, -6.6, 19.0), caps=False)
    tufts(s, ((-7.6, -5.2, 4.4), (7.8, -5.6, 4.0), (-7.4, 6.8, 4.6), (7.6, 6.6, 4.4), (3.2, -8.0, 3.0)))
    s.weight = 0.75


# ===========================================================================
# Zone 8: Baobab Springs
# ===========================================================================

def wateringhole(s):
    """Blue water in a trodden mud bowl, with papyrus on one side and a drinking beach on the other."""
    k, rng = s.k, s.rng
    n = 40
    R = lambda a: 1 + 0.08 * math.sin(2 * a + 0.7) + 0.07 * math.sin(3 * a + 2.1)
    ring = lambda q, z: [V(math.cos(TAU * i / n) * 16.0 * R(TAU * i / n) * q, math.sin(TAU * i / n) * 11.0 * R(TAU * i / n) * q, z) for i in range(n)]
    k.loft([ring(1.14, 0), ring(1.06, 0.36), ring(0.98, 0.62), ring(0.90, 0.3), ring(0.89, 0.05)], "mudbank", caps=False)
    s.part("Water").loft([ring(0.94, 0.42), ring(0.6, 0.44), ring(0.05, 0.45)], "spring")
    for i in range(16):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / 16
        if 4.0 < a < 5.5 or 2.7 < a < 3.3:                      # where the herds come down
            continue
        r = rng.uniform(1.5, 3.4)
        s.rock((r * 1.35, r, r * 0.6), (math.cos(a) * 16.0 * R(a) * 1.03, math.sin(a) * 11.0 * R(a) * 1.03, 0.1), "srock", yaw=a)
    s.rock((5.4, 4.2, 1.7), (5.4, 2.2, 0.1), "srock")            # a basking stone
    for x, y, r in ((-7.4, 3.4, 1.5), (-5.0, 5.2, 1.1), (-9.4, 0.8, 1.2), (8.6, -3.2, 1.3), (10.4, -1.2, 1.0)):
        m = 12
        rg = lambda q, z: [V(x + math.cos(TAU * i / m) * r * q, y + math.sin(TAU * i / m) * r * q, z) for i in range(m)]
        k.loft([rg(0.9, 0.44), rg(1.0, 0.60), rg(0.5, 0.60), rg(0.03, 0.58)], "bigpad", caps=False)
    for x, y in ((-7.4, 3.4), (8.6, -3.2)):
        for r_i, (cnt, L, t) in enumerate(((8, 1.0, 0.4), (6, 0.8, 1.0), (4, 0.5, 2.2))):
            for i in range(cnt):
                d = polar(TAU * i / cnt + r_i * 0.4)
                c, sd = V(x, y, 0.64), V(-d.y, d.x, 0) * L * 0.27
                tip, mid = c + (d + UP * t).normalized() * L, c + (d + UP * t * 0.6).normalized() * L * 0.55
                k.loft([[c, c + UP * 0.03, c + UP * 0.02], [mid - sd, mid + UP * 0.07, mid + sd], [tip, tip + UP * 0.02, tip + V(0.01, 0, 0)]], "bluebead")
    for a, h in ((0.45, 6.6), (0.9, 7.4), (1.35, 6.4), (1.85, 7.2), (2.35, 6.4), (6.0, 5.6)):
        x, y = math.cos(a) * 15.2 * R(a), math.sin(a) * 10.4 * R(a)
        WT.upright(s.g, "papyrus", ((x, y, h, h * 0.85, 3),))
    tufts(s, ((-17.0, -4.4, 4.0), (17.4, -5.0, 4.2), (-14.6, 8.6, 4.4)), "grass_o")
    s.weight = 0.8


def savannahfalls(s):
    """Baobab Springs' landmark: a wide fall over tan shelves, with a baobab growing on the lip."""
    k, rng = s.k, s.rng
    for a in ((-15.8, 2, 13, 13, 23, 5), (15.8, 2, 13, 13, 20.5, 4), (-7.6, 6, 10, 9, 29.0, 5), (8.4, 6, 10, 9, 26.0, 5), (-19.4, -3, 6, 7, 10, 2), (19.2, -3, 6.4, 7, 8.6, 2), (-10.4, -0.8, 8, 7, 13.6, 3), (10.8, -0.6, 8, 7, 11.8, 3)):
        strata(s, "srock", *a)
    s.rock((15, 8, 26), (0.4, 7.5, 0), "srock", yaw=0.0)
    s.rock((14, 6.4, 16.6), (0.2, 3.0, 0), "srock", yaw=0.0)
    s.rock((12.4, 4.6, 7.6), (0.6, -0.6, 0), "srock", yaw=0.0)
    w = s.part("Water")
    JP.fall(w, -5.0, 5.2, ((6.4, 26.4), (3.6, 26.4), (1.9, 25.4), (1.2, 21), (0.8, 16.8)), 8)
    JP.fall(w, -5.4, 5.8, ((3.2, 17.1), (0, 17.0), (-1.2, 15.6), (-1.7, 11.4), (-2.0, 7.9)), 8)
    JP.fall(w, -5.2, 6.2, ((-0.6, 8.1), (-3.0, 8.0), (-3.9, 6.8), (-4.2, 3.6), (-4.3, 0.8)), 8)
    m = 28
    ring = lambda q, z: [V(math.cos(TAU * i / m) * 14.0 * q, -6.4 + math.sin(TAU * i / m) * 5.2 * q, z) for i in range(m)]
    w.loft([ring(1.0, 0.5), ring(0.5, 0.55), ring(0.05, 0.56)], "spring")
    for i in range(9):
        x = -6.6 + i * 1.7
        w.lathe([(0.9 + 0.3 * (i % 3), 0), (0.6, 0.4 + 0.2 * (i % 2)), (0, 0.65 + 0.25 * (i % 2))], 8, "foam", at=(x, -5.0 - 0.4 * (i % 2), 0.45))
    for i in range(15):
        a = math.pi + math.pi * (i + 0.3) / 15
        r = rng.uniform(1.8, 3.2)
        s.rock((r * 1.3, r, r * 0.6), (math.cos(a) * 14.6, -6.4 + math.sin(a) * 5.4, 0), "srock", yaw=a)
    # the baobab
    bx, by, bz = -10.6, 1.6, 21.6
    k.tube(sm([V(bx, by, bz - 1), V(bx + 0.2, by, bz + 4), V(bx, by, bz + 8), V(bx + 0.2, by, bz + 11)]), [2.6, 2.7, 2.7, 2.6, 2.5, 2.3, 2.0, 1.6, 1.2, 0.8], "baobabwood", 11)
    for i in range(5):
        a = i * TAU / 5 + 0.4
        p = V(bx, by, 0) + polar(a, 5.2, bz + 13.4 + (i % 2) * 1.4)
        k.tube([V(bx, by, bz + 8.6), V(bx, by, 0) + polar(a, 2.6, bz + 11), p], [0.9, 0.6, 0.2], "baobabwood", 6)
        s.g.puff(p + UP * 0.6, (2.9, 2.9, 1.6), 3.6, 1.0)
    s.g.puff((bx, by, bz + 15.6), (3.2, 3.2, 1.7), 3.6, 1.0)
    s.g.puff((15.8, 0.6, 21.4), (3.8, 3.0, 1.7), 3.6, 1.0, ("gold_l", "gold_l", "gold_d"))
    s.g.bake_puffs()
    for x, y, z, L in ((-16.8, -4.4, 21.0, 7), (-6.6, 0.4, 25.0, 6), (7.4, 0.6, 24.0, 6), (17.4, -4.2, 18.6, 6)):
        s.hang(x, y, z, L, 3.0)
    topping(s, ((13.0, -1.8, 20.2, 3.0), (18.0, -1.4, 20.2, 2.8), (8.0, 3.0, 25.6, 3.0), (-10.6, -2.4, 13.2, 2.6), (11.0, -2.4, 11.4, 2.6)), "grass_o")
    for x, h in ((-14.6, 6.4), (-11.6, 5.6), (13.0, 6.2)):
        WT.upright(s.g, "papyrus", ((x, -8.6 if abs(x) < 12 else -6.4, h, h * 0.85, 3),))
    s.weight = 0.6


ARM_R = [4.1, 3.9, 3.7, 3.5, 3.3, 3.1, 2.8, 2.5, 2.2, 2.0, 1.7, 1.3, 0.8]


def lantern(s, n, c, top, r):
    """A big calabash lantern in a wooden cage, its middle at c, hung from height `top`. Its light is the part Lamp<n>."""
    k, (x, y, z) = s.k, c
    h = r * 1.12                                             # from the middle to the rims
    k.tube([(x, y, top), (x, y, z + h + 0.9)], 0.11, "rope", 6)
    k.lathe([(0, h + 1.0), (0.2, h + 0.95), (0.26, h + 0.7), (0.5 * r, h + 0.5), (1.02 * r, h + 0.12), (1.06 * r, h - 0.06), (0.6 * r, h - 0.1)], 14, "calabash_dark", at=c)
    k.lathe([(0.66 * r, -h + 0.08), (0.72 * r, -h - 0.06), (0.4 * r, -h - 0.32), (0, -h - 0.4)], 14, "calabash_dark", at=c)
    belly = [(0.62, -1.0), (0.93, -0.62), (1.09, 0.0), (1.0, 0.55), (0.76, 1.0)]
    for i in range(7):
        a = TAU * (i + 0.5) / 7
        k.tube([V(*c) + polar(a, r * q, h * t) for q, t in belly], 0.085, "acacia", 4)
    k.lathe([(1.07 * r, -0.13), (1.19 * r, -0.13), (1.19 * r, 0.13), (1.07 * r, 0.13)], 16, "brass", at=c, closed=True, caps=False)
    s.part("Lamp%d" % n).lathe([(0, -h + 0.02), (0.56 * r, -h + 0.02), (0.86 * r, -0.62 * h), (1.0 * r, 0), (0.92 * r, 0.55 * h), (0.68 * r, h - 0.08), (0, h - 0.08)], 16, "pod", at=c)
    z -= h + 0.36                                            # beads under it
    k.tube([(x, y, z + 0.1), (x, y, z - 1.15)], 0.05, "rope", 4)
    for dz, q, key in ((0.1, 0.2, "ivory"), (0.48, 0.24, "redpaint"), (0.88, 0.18, "bluebead")):
        k.lathe([(0, -q), (q * 0.8, -q * 0.6), (q, 0), (q * 0.8, q * 0.6), (0, q)], 8, key, at=(x, y, z - dz))


def arch_lights(s, arms):
    """Five lanterns under the baobab arch, and strings of little lights along both of its faces."""
    k = s.k

    def arm(x, face=0):
        """The middle and the thickness of the branch over x. Where the two lie side by side: the one in front on that face."""
        near = []
        for q in arms.values():
            n = len(q) - 1
            for i in range(n):
                if min(q[i].x, q[i + 1].x) <= x <= max(q[i].x, q[i + 1].x):
                    u = (x - q[i].x) / (q[i + 1].x - q[i].x)
                    j = (i + u) * (len(ARM_R) - 1) / n
                    t = ARM_R[int(j)] + (ARM_R[min(int(j) + 1, len(ARM_R) - 1)] - ARM_R[int(j)]) * (j - int(j))
                    c = q[i].lerp(q[i + 1], u)
                    near.append((-face * c.y - t, c, t))
        return min(near, key=lambda a: a[0])[1:]

    for n, (x, drop, r) in enumerate(((-8.2, 1.7, 1.0), (-4.3, 2.6, 1.15), (0.0, 2.5, 1.35), (4.3, 2.6, 1.15), (8.2, 1.7, 1.0))):
        c, t = arm(x)
        lantern(s, n + 1, (x, c.y, c.z - t - drop), c.z - t * 0.5, r)
    bulbs = s.part("Bulbs")
    for face in (-1, 1):
        hooks = []
        for x in (-14.6, -11.4, -7.0, -2.4, 2.4, 7.0, 11.4, 14.6):
            c, t = arm(x, face)
            hooks.append(c + V(0, face * (t + 0.12), 0.1))
        for p in hooks:
            k.lathe([(0, -0.16), (0.16, 0), (0, 0.16)], 6, "brass", at=tuple(p))
        for a, b in zip(hooks[:3] + hooks[4:7], hooks[1:4] + hooks[5:]):       # none over the middle, where the big lantern hangs
            m = (a + b) / 2 + V(0, face * 0.35, -1.5)
            line = [a * (1 - u) ** 2 + m * 2 * u * (1 - u) + b * u * u for u in (i / 8 for i in range(9))]
            k.tube(line, 0.06, "rope", 3)
            for i in (1, 3, 5, 7):
                p = line[i]
                bulbs.lathe([(0, -0.58), (0.2, -0.36), (0.09, 0.0)], 6, "pod", at=tuple(p))


def baobabarch(s):
    """Two old baobabs grown together over the trail."""
    k, rng, arms = s.k, s.rng, {}
    for e in (-1, 1):
        q = sm([V(e * 18.4, 0, -0.2), V(e * 17.8, 0.2, 6), V(e * 15.4, 0, 13), V(e * 9.6, e * 0.5, 19.4), V(-e * 3.6, e * 1.1, 22.0)])
        k.tube(q, ARM_R, "baobabwood", 14)
        arms[e] = q
        for i in range(8):                                   # folds down into the ground
            a = i * TAU / 8 + 0.2
            c = V(e * 18.2, 0, 0)
            k.tube(sm([c + polar(a, 5.6, -0.2), c + polar(a, 4.0, 1.8), c + polar(a, 3.3, 6.0), V(e * 16.4, 0, 0) + polar(a, 2.4, 11.0)]), [1.0, 1.15, 1.2, 1.15, 1.1, 1.0, 0.9, 0.8, 0.7, 0.5], "baobabwood", 7)
        for a, L, z, r in ((0.3, 6.0, 27.0, 3.4), (1.7, 5.6, 25.0, 3.0), (3.2, 5.0, 28.4, 3.4), (4.7, 5.6, 25.4, 3.0)):
            c = V(e * 13.4, 0, 0)
            p = c + polar(a, L, z)
            k.tube(sm([V(e * 14.6, 0, 14.6), c + polar(a, L * 0.4, 20.4), p]), [1.3 - 0.18 * i for i in range(7)], "baobabwood", 7)
            s.g.puff(p + UP * 0.8, (r * 1.15, r * 1.15, r * 0.62), 4.0, 1.0)
        s.rock((4.4, 3.6, 2.4), (e * 23.4, -3.4, 0), "srock")
        tufts(s, ((e * 23.0, 2.8, 4.2), (e * 14.0, -4.4, 3.0), (e * 20.4, -5.4, 4.0)), "grass_o")
    for x, z in ((-6.4, 26.8), (0.4, 27.4), (6.6, 26.6)):
        k.tube(sm([V(x * 0.7, 0, 21.0), V(x * 0.9, 0.3, 24), V(x, 0, z)]), [0.9 - 0.12 * i for i in range(7)], "baobabwood", 6)
        s.g.puff((x, 0, z + 0.6), (4.0, 3.6, 2.0), 4.0, 1.0)
    s.g.bake_puffs()
    arch_lights(s, arms)
    s.weight = 0.8


def safaritruck(s):
    """An open safari car, nose to the left."""
    k = s.k
    for x in (-4.4, 4.0):                                     # wheels
        for e in (-1, 1):
            M = Matrix.Translation((x, e * 2.75, 1.45)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            k.lathe([(0.8, -0.5), (1.3, -0.55), (1.45, -0.35), (1.45, 0.35), (1.3, 0.55), (0.8, 0.5)], 16, "tyre", M=M)
            for q in (-1, 1):                                # the hub stands well clear of the tyre's flat side, or the two flicker
                k.lathe([(0.8, q * 0.4), (0.74, q * 0.6), (0.5, q * 0.68), (0, q * 0.68)], 12, "truck", M=M)
    k.box((12.6, 4.4, 0.8), (-0.2, 0, 1.9), "metal", 0.1)
    k.box((3.8, 5.0, 2.0), (-4.7, 0, 3.2), "truck", 0.4)          # bonnet
    k.box((8.6, 5.6, 2.3), (1.5, 0, 3.2), "truck", 0.25)
    k.box((8.0, 4.8, 0.5), (1.6, 0, 4.2), "safari_dark", 0.06)
    for x in (-4.4, 4.0):                                     # wings
        for e in (-1, 1):
            k.lathe([(2.0, -0.55), (2.0, 0.55), (1.6, 0.55), (1.6, -0.55)], 16, "truck_dark", M=Matrix.Translation((x, e * 2.8, 1.6)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(0, 4, "Z"), caps=False)
    k.box((0.5, 3.4, 1.2), (-6.7, 0, 3.1), "truck_dark", 0.08)
    for y in (-1.0, -0.33, 0.33, 1.0):
        k.box((0.2, 0.3, 1.0), (-6.98, y, 3.1), "dark", 0.03)
    k.tube([(-7.3, -2.4, 2.0), (-7.3, 2.4, 2.0)], 0.26, "steel", 7)
    g = s.part("Glow")
    for e in (-1, 1):
        k.lathe([(0.5, 0), (0.56, 0.3), (0.45, 0.3)], 11, "steel", M=Matrix.Translation((-6.78, e * 2.05, 3.3)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"))
        g.lathe([(0.45, 0.2), (0.3, 0.42), (0, 0.46)], 11, "pod", M=Matrix.Translation((-6.78, e * 2.05, 3.3)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), caps=False)
        for x in (-2.7, 1.4, 5.6):                             # posts of the canopy
            k.tube([(x, e * 2.5, 4.2), (x, e * 2.5, 8.2)], 0.16, "steel", 6)
        k.tube([(-1.6, e * 2.7, 5.2), (5.6, e * 2.7, 5.2)], 0.14, "steel", 6)
        k.box((0.3, 0.14, 1.9), (-1.0, e * 2.86, 3.2), "truck_dark", 0.03)
        for i in range(4):                                   # zebra stripes on the doors
            x = 1.0 + i * 1.1
            k.prism([(x, 2.3), (x + 0.45, 2.3), (x + 0.95, 4.1), (x + 0.6, 4.1)], e * 2.86 - 0.06, e * 2.86 + 0.06, "truck_dark", axis="Y")
    k.box((0.16, 4.4, 1.9), (0, 0, 0), "glass", 0.03, M=Matrix.Translation((-2.7, 0, 5.2)) @ Matrix.Rotation(0.14, 4, "Y"))
    k.box((0.3, 4.9, 0.3), (-2.55, 0, 6.2), "steel", 0.04)
    k.box((9.2, 5.8, 0.34), (1.5, 0, 8.4), "safari", 0.14)
    for x in (-0.6, 2.2, 4.8):                                # benches
        k.box((1.3, 4.4, 0.6), (x, 0, 4.9), "leather", 0.18)
        k.box((0.5, 4.4, 1.6), (x + 0.8, 0, 5.8), "leather", 0.18)
    k.tube([(-1.8, -1.3, 4.6), (-1.5, -1.3, 5.6)], 0.09, "metal", 5)
    k.lathe([(0.62, 0), (0.72, 0.08), (0.62, 0.16)], 12, "metal", M=Matrix.Translation((-1.45, -1.3, 5.6)) @ Matrix.Rotation(1.1, 4, "Y"), caps=False)
    k.lathe([(0.7, -0.35), (1.15, -0.42), (1.25, 0), (1.15, 0.42), (0.7, 0.35)], 14, "tyre", M=Matrix.Translation((6.3, 0, 3.6)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.lathe([(0.7, 0.2), (0, 0.3)], 12, "truck", M=Matrix.Translation((6.3, 0, 3.6)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.box((3.0, 2.2, 1.0), (0.4, 0.6, 9.1), "leather", 0.18)      # luggage
    k.lathe([(0.6, -1.6), (0.68, 0), (0.6, 1.6)], 10, "blanket", M=Matrix.Translation((3.6, 0, 9.2)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    k.box((1.8, 1.6, 1.3), (-1.8, -0.9, 9.2), "oak", 0.08)
    tufts(s, ((-6.4, 3.6, 2.6), (6.8, -3.0, 2.8)))
    s.weight = 1.1


def safaritent(s):
    """A big square canvas tent with an awning and lanterns."""
    k = s.k
    W, D, H = 6.0, 5.0, 6.2
    k.box((14.4, 15.6, 0.7), (0, -1.6, 0.35), "deck", 0.1)
    z = 0.7
    k.box((W * 2, D * 2, H), (0, 0, z + H / 2), "safari", 0.12)
    k.loft([[V(-W - 0.7, -D - 0.6, z + H - 0.3), V(W + 0.7, -D - 0.6, z + H - 0.3), V(W + 0.7, D + 0.6, z + H - 0.3), V(-W - 0.7, D + 0.6, z + H - 0.3)],
            [V(-W - 0.7, -D - 0.6, z + H), V(W + 0.7, -D - 0.6, z + H), V(W + 0.7, D + 0.6, z + H), V(-W - 0.7, D + 0.6, z + H)],
            [V(-W * 0.62, -0.4, z + H + 2.6), V(W * 0.62, -0.4, z + H + 2.6), V(W * 0.62, 0.4, z + H + 2.6), V(-W * 0.62, 0.4, z + H + 2.6)],
            [V(-W * 0.55, -0.1, z + H + 3.4), V(W * 0.55, -0.1, z + H + 3.4), V(W * 0.55, 0.1, z + H + 3.4), V(-W * 0.55, 0.1, z + H + 3.4)]], "safari")
    for i in range(12):                                      # scalloped edge
        x = -W - 0.1 + (2 * W + 0.2) * (i + 0.5) / 12
        k.lathe([(0.55, -0.08), (0.55, 0.08), (0, 0.08)], 10, "blanket" if i % 2 else "flag_d", M=Matrix.Translation((x, -D - 0.72 - 0.07 * (i % 2), z + H - 0.35)) @ FRONT)   # every other one in front: they overlap
    k.box((4.0, 0.3, 5.0), (0, -D - 0.02, z + 2.5), "dark", 0.04)
    for e in (-1, 1):
        k.loft([[V(e * 2.1, -D - 0.15, z + 5.1), V(e * 2.1, -D - 0.35, z + 5.1), V(e * 0.3, -D - 0.35, z + 5.1), V(e * 0.3, -D - 0.15, z + 5.1)],
                [V(e * 2.3, -D - 0.15, z + 2.4), V(e * 2.3, -D - 0.6, z + 2.4), V(e * 1.7, -D - 0.6, z + 2.4), V(e * 1.7, -D - 0.15, z + 2.4)],
                [V(e * 2.6, -D - 0.15, z), V(e * 2.6, -D - 0.6, z), V(e * 1.4, -D - 0.6, z), V(e * 1.4, -D - 0.15, z)]], "safari_dark")
        k.box((0.9, 0.5, 0.3), (e * 2.0, -D - 0.5, z + 2.4), "rope", 0.08)
        k.box((1.9, 0.2, 1.7), (e * 4.4, -D - 0.05, z + 3.6), "safari_dark", 0.05)
        k.tube([(e * 6.4, -8.8, 0.6), (e * 6.4, -8.8, z + 5.2)], 0.22, "acacia", 7)
        k.tube([(e * 6.4, -8.8, z + 5.0), (e * 8.2, -10.4, 0.1)], 0.06, "rope", 4)
    k.loft([[V(-6.6, -D - 0.5, z + H - 0.5), V(6.6, -D - 0.5, z + H - 0.5), V(6.6, -D - 0.5, z + H - 0.3), V(-6.6, -D - 0.5, z + H - 0.3)],
            [V(-6.6, -9.0, z + 5.0), V(6.6, -9.0, z + 5.0), V(6.6, -9.0, z + 5.2), V(-6.6, -9.0, z + 5.2)]], "safari")
    g = s.part("Glow")
    for e in (-1, 1):
        k.lathe([(0, 1.5), (0.5, 1.1), (0.45, 1.05)], 8, "brass", at=(e * 5.6, -8.6, z + 3.4))
        k.lathe([(0.5, 0), (0.5, 0.15), (0, 0.15)], 8, "brass", at=(e * 5.6, -8.6, z + 3.4))
        g.lathe([(0, 0.15), (0.38, 0.15), (0.38, 1.05), (0, 1.05)], 8, "pod", at=(e * 5.6, -8.6, z + 3.4), caps=False)
    for x in (-4.4,):                                         # a folding chair
        k.box((1.9, 1.7, 0.2), (x, -7.6, z + 1.5), "blanket", 0.05)
        k.box((1.9, 0.2, 1.9), (x, -6.8, z + 2.6), "blanket", 0.05)
        for ex in (-0.9, 0.9):
            k.beam((x + ex, -8.4, z), (x + ex, -6.8, z + 1.8), 0.18, 0.18, (1, 0, 0), "oak", 0.02)
            k.beam((x + ex, -6.8, z), (x + ex, -8.4, z + 1.8), 0.18, 0.18, (1, 0, 0), "oak", 0.02)
    k.lathe([(0.8, 0), (0.9, 1.6), (0, 1.65)], 11, "oak_v", at=(4.4, -7.4, z))
    k.lathe([(0.32, 1.65), (0.36, 2.2), (0, 2.25)], 8, "clay_red", at=(4.4, -7.4, z))
    tufts(s, ((-7.8, -3.0, 3.4), (7.8, 1.0, 3.8), (-7.6, 4.0, 3.6)))
    s.weight = 0.95


def campfire(s):
    k, rng = s.k, s.rng
    for i in range(8):
        p = polar(TAU * i / 8, 2.2)
        s.rock((1.9, 1.2, 0.95), (p.x, p.y, 0), "srock", yaw=TAU * i / 8 + math.pi / 2)
    k.lathe([(1.7, 0), (1.5, 0.3), (0, 0.42)], 12, "coals")
    for i in range(6):
        a = TAU * i / 6 + 0.2
        k.tube([polar(a, 1.7, 0.3), polar(a + 0.2, 0.25, 2.1)], [0.32, 0.22], "acacia", 7)
    JP.torchfire(s.part("Glow"), (0, 0, 0.5), 1.6)
    for a, L in ((0.5, 4.4), (2.3, 4.4), (4.15, 4.0)):           # logs to sit on
        c = polar(a, 5.0, 0.62)
        d = polar(a + math.pi / 2, L / 2)
        k.tube([c - d, c + d], 0.66, "acacia", 10)
        for e in (-1, 1):
            q = c + d * e
            k.tube([q - d.normalized() * e * 0.05, q + d.normalized() * e * 0.12], 0.52, "endgrain", 10)
    k.box((2.2, 1.5, 0.3), polar(0.5, 5.0, 1.3), "blanket", 0.1, rz=0.5 + math.pi / 2)


def safaritrunks(s):
    k = s.k

    def trunk(x, y, z, w, d, h, rz, key):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z")
        k.box((w, d, h * 0.66), (0, 0, h * 0.33), key, 0.12, M=M)
        k.box((w + 0.12, d + 0.12, h * 0.32), (0, 0, h * 0.84), key, 0.18, M=M)
        for e in (-0.3, 0.3):
            k.box((0.42, d + 0.36, h + 0.1), (e * w, 0, (h + 0.1) * 0.5), "acacia", 0.05, M=M)
            k.box((0.5, 0.3, 0.5), (e * w, -d / 2 - 0.19, h * 0.66), "brass", 0.05, M=M)
        for ex in (-1, 1):                                   # the corners stand out of the lid on every side: level with it they flicker
            for z0, z1 in ((0, 0.5), (h - 0.42, h + 0.1)):
                k.box((0.58, 0.58, z1 - z0), (ex * (w / 2 - 0.11), -(d / 2 - 0.11), (z0 + z1) / 2), "brass", 0.08, M=M)
    trunk(-1.4, 0.6, 0, 4.4, 2.8, 2.4, 0.06, "leather")
    trunk(2.7, 0.8, 0, 2.9, 2.5, 2.0, -0.2, "truck_dark")
    trunk(-1.0, 0.7, 2.48, 3.4, 2.3, 1.7, -0.12, "calabash_dark")
    k.lathe([(1.35, 0), (1.3, 0.1), (0.74, 0.2), (0.62, 0.8), (0, 0.95)], 13, "safari_dark", at=(2.6, 0.7, 2.08))      # a sun hat
    k.lathe([(0.76, 0.2), (0.78, 0.36), (0.70, 0.4)], 13, "blanket", at=(2.6, 0.7, 2.08), caps=False)
    for e in (-1, 1):                                        # binoculars
        k.lathe([(0.22, -0.5), (0.2, 0.1), (0.3, 0.5)], 9, "metal", M=Matrix.Translation((-1.2 + e * 0.3, -0.1, 4.55)) @ FRONT)
    k.box((0.4, 0.5, 0.2), (-1.2, -0.1, 4.6), "metal", 0.03)
    k.lathe([(0.52, -1.3), (0.6, 0), (0.52, 1.3)], 10, "weave", M=Matrix.Translation((1.2, -1.9, 0.6)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.lathe([(0.45, 0), (0.62, 0.3), (0.62, 1.0), (0.3, 1.3), (0.2, 1.6), (0, 1.65)], 10, "steel", at=(-3.4, -1.4, 0))


def boardwalk(s):
    """A low deck with a rail, for watching the water from."""
    k, rng = s.k, s.rng
    for x in (-6.4, -2.1, 2.1, 6.4):
        for y in (-2.4, 2.4):
            k.tube([(x, y, 0), (x, y, 1.6 if y < 0 else 4.8)], [0.4, 0.34], "acacia", 7)
    for y in (-2.2, 2.2):
        k.tube([(-7.6, y, 1.2), (7.6, y, 1.2)], 0.28, "acacia", 7)
    for i in range(16):
        k.box((0.94, 6.0 + rng.uniform(-0.4, 0.4), 0.32), (-7.5 + i, rng.uniform(-0.1, 0.1), 1.62), "deck", 0.05)
    for z in (3.2, 4.5):
        k.tube([(-7.2, 2.4, z), (0, 2.45, z + 0.08), (7.2, 2.4, z)], 0.2, "thorn", 6)
    for x in (-6.4, -2.1, 2.1, 6.4):
        lash(k, (x, 2.4, 4.4), (0, 0, 1), 0.48, 0.6)
    for i, x in enumerate((-4.2, 0, 4.2)):
        k.beam((x - 1.8, 2.4, 1.9), (x + 1.8, 2.4, 4.3), 0.2, 0.2, (0, -1, 0), "thorn", 0.03)
    k.box((2.6, 1.6, 0.5), (0, -3.6, 0.6), "deck", 0.08)
    WT.upright(s.g, "papyrus", ((-6.6, 4.2, 6.0, 5.0, 3), (5.4, 4.4, 5.4, 4.6, 3)))
    tufts(s, ((-8.0, -2.4, 2.6), (8.0, -1.6, 2.8)), "grass_o")


def driftbranch(s):
    """A silver branch by the water, where birds like to sit."""
    k = s.k
    k.tube(sm([V(-5.0, 0.6, 0.4), V(-2.2, 0, 1.3), V(1.4, 0.2, 2.6), V(4.2, -0.4, 5.4)]), [0.95 - 0.08 * i for i in range(10)], "snag", 8)
    for pts, r in ((((-1.4, 0, 1.6), (-1.8, -1.0, 3.6), (-3.4, -1.4, 5.8)), 0.5), (((1.2, 0.2, 2.6), (1.4, 1.4, 4.6), (0.6, 2.0, 7.0)), 0.46), (((2.8, -0.1, 3.9), (4.8, -1.2, 4.2), (6.4, -1.4, 3.2)), 0.34), (((-3.8, 0.4, 0.8), (-4.8, 2.0, 1.4), (-6.0, 2.8, 2.6)), 0.4)):
        k.tube(sm([V(*p) for p in pts]), [r * (1 - 0.14 * i) for i in range(7)], "snag", 6)
    s.rock((3.0, 2.4, 1.2), (-3.0, -1.8, 0), "srock")
    tufts(s, ((2.6, -1.6, 2.6), (-0.6, 1.8, 3.0)), "grass_o")


# ===========================================================================
# Zone 9: Red Rock Ridge
# ===========================================================================

def lionhead(s, c, r, key="rrock_bare", mane="rrock"):
    """A lion's face looking along -Y; r is the radius of the face without the mane."""
    k, c = s.k, Vector(c)
    at = lambda x, y, z: c + V(x * r, y * r, z * r)
    k.lathe([(1.5 * r, -0.16 * r), (1.5 * r, 0.1 * r), (1.2 * r, 0.2 * r), (0, 0.24 * r)], 15, mane, M=Matrix.Translation(at(0, 0.62, 0)) @ FRONT)
    for ring, n, q, sz, dy in ((0, 15, 1.62, (0.52, 0.66, 1.15), 0.42), (1, 13, 1.12, (0.50, 0.66, 0.95), 0.02)):       # the mane: slabs fanning out
        for i in range(n):
            a = TAU * (i + 0.5 * ring) / n + math.pi / 2
            if ring == 0 and math.sin(a) < -0.90:
                continue
            d = V(math.cos(a), 0, math.sin(a))
            M = B.frame_matrix(at(0, dy + 0.045 * (i * 2 % 5), 0) + d * r * q * (1.0 + 0.06 * math.sin(i * 2.7)), V(0, 1, 0).cross(d), V(0, 1, 0), d)
            w, t, h = (v * r for v in sz)
            k.prism([(-w * 0.62, -h * 0.55), (w * 0.62, -h * 0.55), (w * 0.72, h * 0.12), (0, h * 0.72), (-w * 0.72, h * 0.12)], -t / 2, t / 2, "rslab" if (i + ring) % 3 == 0 else mane, axis="Y", bevel=r * 0.05, M=M)
    k.box((1.75 * r, 1.0 * r, 1.75 * r), at(0, 0.05, 0.0), key, 0.30 * r)            # face
    k.box((1.5 * r, 0.5 * r, 0.50 * r), at(0, -0.42, 0.48), key, 0.14 * r)           # forehead
    k.box((0.50 * r, 0.62 * r, 0.95 * r), at(0, -0.58, 0.12), "rslab", 0.13 * r)       # bridge of the nose
    for e in (-1, 1):
        k.box((0.56 * r, 0.62 * r, 0.50 * r), at(e * 0.28, -0.70, -0.42), "rslab", 0.16 * r)       # muzzle
        k.box((0.36 * r, 0.16 * r, 0.24 * r), at(e * 0.48, -0.52, 0.18), "dark", 0.04 * r)
        k.lathe([(0.115 * r, 0), (0.09 * r, 0.07 * r), (0, 0.09 * r)], 10, "ochre", M=Matrix.Translation(at(e * 0.47, -0.58, 0.18)) @ FRONT)
        k.box((0.62 * r, 0.30 * r, 0.13 * r), (0, 0, 0), key, 0.05 * r, M=Matrix.Translation(at(e * 0.50, -0.62, 0.40)) @ Matrix.Rotation(-e * 0.08, 4, "Y"))
        k.lathe([(0.30 * r, -0.16 * r), (0.36 * r, 0.10 * r), (0.24 * r, 0.16 * r), (0, 0.06 * r)], 10, key, M=Matrix.Translation(at(e * 0.92, -0.30, 0.92)) @ Matrix.Rotation(e * 0.35, 4, "Y") @ FRONT)      # ears
        for z in (-0.36, -0.50):
            k.lathe([(0.035 * r, 0), (0.035 * r, 0.06 * r), (0, 0.06 * r)], 6, "dark", M=Matrix.Translation(at(e * (0.30 - (z + 0.5) * 0.4), -1.0, z)) @ FRONT)
    k.prism([(-0.24 * r, 0.10 * r), (0.24 * r, 0.10 * r), (0.09 * r, -0.12 * r), (-0.09 * r, -0.12 * r)], -0.12 * r, 0.14 * r, "clay_red", axis="Y", bevel=0.04 * r, M=Matrix.Translation(at(0, -0.96, -0.16)))
    k.box((0.66 * r, 0.50 * r, 0.24 * r), at(0, -0.58, -0.80), key, 0.09 * r)          # chin
    k.box((0.52 * r, 0.44 * r, 0.10 * r), at(0, -0.66, -0.66), "dark", 0.02 * r)


def lionrock(s):
    """The end of the valley: a great lion looking out of the ridge, paws either side of a fire."""
    k, rng = s.k, s.rng
    for a in ((-22, 6.5, 17, 17, 25, 6), (22, 6.5, 17, 17, 28, 6), (-12, 10, 17, 13, 37, 7), (12.5, 10, 17, 13, 39.5, 7), (0, 12, 19, 10, 43, 7), (-27.4, -1.4, 9, 9, 11, 3), (27.4, -1.4, 9, 9, 13, 3), (-19.4, -4.6, 9, 8, 14.6, 3), (19.4, -4.6, 9, 8, 13, 3)):
        strata(s, "rrock", *a, lip=0.10)
    s.rock((27, 14, 14), (0, 1.0, 0), "rrock_bare", yaw=0.0, bevel=0.12)              # chest
    s.rock((21, 11, 11), (0, -2.4, 0), "rrock_bare", yaw=0.0, bevel=0.14)
    g = s.part("Glow")
    lionhead(s, (0, -2.4, 24.0), 9.6)
    for e in (-1, 1):                                        # the paws
        k.box((6.8, 13.0, 5.4), (e * 8.4, -11.0, 2.7), "rrock_bare", 1.4)
        k.box((7.6, 4.8, 4.6), (e * 8.4, -17.2, 2.3), "rslab", 1.3)
        for dx in (-2.4, 0, 2.4):
            k.box((2.5, 2.8, 3.4), (e * 8.4 + dx, -19.0, 1.7), "rslab", 0.8)
            k.lathe([(0.42, 0), (0.3, 0.8), (0, 1.5)], 7, "ivory", M=Matrix.Translation((e * 8.4 + dx, -20.1, 1.0)) @ FRONT)
        # fire bowls on the shoulders
        k.lathe([(1.5, 0), (1.0, 0.8), (1.1, 1.8), (2.4, 3.0), (2.0, 3.1), (0, 2.6)], 12, "clay_red", at=(e * 18.6, -9.4, 0))
        k.lathe([(2.2, 2.6), (2.36, 2.8), (2.34, 3.0)], 12, "ochre", at=(e * 18.6, -9.4, 0), caps=False)
        JP.torchfire(g, (e * 18.6, -9.4, 2.7), 1.5)
    for i, z in enumerate((0.5, 1.4, 2.3)):                    # steps up to a stone ring
        k.box((8.8 - i * 1.4, 7.4 - i * 1.6, 0.9), (0, -10.0 + i * 0.8, z - 0.05), "rslab", 0.16)
    suncircle(k, Matrix.Translation((0, -9.0, 7.6)), 3.0, "ochre", 16)
    topping(s, ((-22, 1.0, 24.6, 4.0), (22, 1.0, 27.6, 4.0), (-13, 4.8, 36.6, 4.0), (13.6, 4.8, 39.0, 4.0), (0, 8.4, 42.6, 4.4), (-19.4, -6.0, 14.2, 3.2), (19.4, -6.0, 12.6, 3.2), (27.4, -3.0, 12.6, 3.0)), "grass_r")
    for x, y, z, r in ((-25.0, 4.0, 25.6, 3.4), (25.4, 4.2, 28.6, 3.4), (4.6, 10.6, 44.2, 3.6), (-15.4, 8.4, 38.0, 3.2)):
        s.g.puff((x, y, z), (r * 1.35, r, r * 0.6), 4.0, 1.0, ("rust", "rust", "gold_d"))
    s.g.bake_puffs()
    tufts(s, ((-13.6, -13.6, 4.4), (13.8, -13.4, 4.2), (-24.0, -8.6, 5.0), (24.0, -8.8, 5.0), (-30.0, -6.6, 4.4), (30.0, -6.8, 4.4)), "grass_r")
    aloe(s, -21.6, -11.0, k=1.3)
    aloe(s, 22.0, -11.2, k=1.2)
    s.weight = 0.42


def rockarch(s):
    """A natural bridge of red rock over the trail."""
    rng = s.rng
    for e in (-1, 1):
        strata(s, "rrock_bare", e * 18.6, 0, 9.0, 11.0, 14.0, 4, lip=0.06)
        s.rock((10.6, 11.4, 9.0), (e * 15.6, 0, 12.6), "rrock_bare", yaw=0.0, bevel=0.13)
        s.rock((5.4, 5.0, 3.4), (e * 23.0, -4.0, 0), "rrock")
        tufts(s, ((e * 23.8, 2.8, 4.0), (e * 16.0, -6.6, 3.0)), "grass_r")
    n = 5
    for i in range(n):
        x = -10.4 + 20.8 * i / (n - 1)
        s.rock((8.4, 10.0 - 0.3 * abs(x) * 0.1, 6.8), (x, 0, 19.6 - 0.018 * x * x), "rrock", yaw=rng.uniform(-0.1, 0.1), bevel=0.12)
    s.rock((9.0, 7.6, 5.0), (5.6, 0.4, 24.6), "rrock", bevel=0.13)
    s.rock((5.0, 4.6, 3.6), (-4.6, 0.2, 25.2), "rrock", bevel=0.13)
    topping(s, ((-9.4, -1.6, 24.6, 3.0), (0.4, -1.4, 26.0, 2.8), (6.0, -0.6, 29.2, 3.2), (13.4, -1.4, 21.2, 2.8)), "grass_r")
    aloe(s, -20.8, -6.4)
    s.weight = 0.7


def balancedred(s):
    s.rock((6.6, 6.0, 3.4), (0, 0, 0), "rrock")
    s.rock((3.6, 3.4, 4.4), (0.2, 0, 2.8), "rrock_bare", bevel=0.12)
    s.rock((9.6, 7.4, 6.6), (0.6, 0, 6.6), "rrock", tilt=0.08, bevel=0.14)
    s.rock((2.6, 2.4, 1.6), (4.6, -1.8, 0), "rrock")
    tuft_at(s, 0.8, 0, 12.9, 2.4, "grass_r")
    tufts(s, ((-3.6, -1.8, 2.8),), "grass_r")


def rockpainting(s):
    """A leaning slab with a whole hunt painted on it."""
    k = s.k
    M = Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(-0.10, 4, "X")
    k.box((13.6, 2.6, 10.4), (0, 0, 4.9), "rslab", 0.8, M=M)
    F = M @ Matrix.Translation((0, -1.34, 0))
    antelope(k, F @ Matrix.Translation((-3.6, 0, 4.8)), 0.92, "redpaint")
    antelope(k, F @ Matrix.Translation((2.2, 0, 5.2)), 0.80, "whitepaint")
    antelope(k, F @ Matrix.Translation((-0.4, 0, 1.6)), 0.62, "blackpaint")
    hunter(k, F @ Matrix.Translation((-5.0, 0, 1.4)), 0.74, "whitepaint")
    hunter(k, F @ Matrix.Translation((4.4, 0, 1.4)), 0.74, "redpaint")
    suncircle(k, F @ Matrix.Translation((5.2, 0, 8.4)), 1.1)
    s.rock((9.0, 4.4, 7.6), (1.0, 2.6, 0), "rrock")
    for x, y, r in ((-7.0, -0.6, 3.2), (7.2, 0.2, 3.6), (5.4, -2.4, 1.8)):
        s.rock((r * 1.3, r, r * 0.8), (x, y, 0), "rrock")
    k.lathe([(0.7, 0), (0.95, 0.5), (0.6, 0.8), (0, 0.6)], 10, "clay_red", at=(-2.6, -2.8, 0))
    k.lathe([(0.5, 0), (0.7, 0.4), (0.45, 0.6), (0, 0.45)], 10, "ochre", at=(-1.0, -3.0, 0))
    tufts(s, ((-6.0, -2.4, 2.8), (3.0, -2.6, 2.4)), "grass_r")


def boneribs(s):
    """The ribs of something enormous and long gone."""
    k = s.k
    for i in range(7):
        y = -6.0 + 2.0 * i
        q = math.sin(math.pi * (i + 1.2) / 8.4)
        w, h = 3.0 + 2.0 * q, 4.0 + 5.4 * q
        for e in (-1, 1):
            pts = sm([V(e * 0.5, y, h), V(e * w * 0.80, y - 0.1, h * 0.92), V(e * w * 1.06, y - 0.3, h * 0.5), V(e * w * 0.72, y - 0.7, -0.1)])
            k.tube(pts, [0.42 - 0.022 * j for j in range(10)], "bone", 7)
        k.lathe([(0.8, -0.55), (0.95, 0), (0.8, 0.55)], 9, "bone", M=Matrix.Translation((0, y, h + 0.1)) @ FRONT)
        k.box((0.5, 0.7, 1.5), (0, y + 0.2, h + 1.1), "bone", 0.12)
    s.rock((3.2, 2.8, 1.6), (4.8, -5.8, 0), "rrock")
    tufts(s, ((-4.8, -4.6, 3.0), (4.8, 2.6, 3.0), (-3.8, 5.4, 2.8)), "grass_r")


def lionstatue(s):
    """A seated lion on a plinth."""
    k = s.k
    k.box((7.2, 7.6, 1.2), (0, 0, 0.6), "rrock_bare", 0.22)
    k.box((6.2, 6.6, 0.9), (0, 0, 1.6), "rslab", 0.18)
    zigzag(k, -3.2, 3.2, -3.82, 0.3, 0.6, 8, "ochre", 0.2, 0.2)
    k.box((4.0, 4.2, 5.0), (0, 0.7, 4.5), "rslab", 0.9)               # body
    k.box((3.4, 2.2, 4.6), (0, -0.8, 5.4), "rslab", 0.8)
    for e in (-1, 1):
        k.box((1.3, 1.5, 4.2), (e * 1.1, -1.9, 4.0), "rslab", 0.4)
        k.box((1.6, 2.0, 0.9), (e * 1.1, -2.3, 2.4), "rslab", 0.3)
        k.box((1.5, 3.4, 2.8), (e * 2.1, 1.0, 3.3), "rslab", 0.6)
        k.box((1.4, 2.2, 0.8), (e * 2.3, -0.7, 2.4), "rslab", 0.3)
    k.tube(sm([V(1.4, 2.8, 2.6), V(3.6, 2.8, 2.6), V(4.0, 1.4, 3.6), V(4.2, 0.8, 5.2)]), 0.3, "rslab", 7)
    k.lathe([(0, -0.7), (0.6, 0), (0.3, 0.8), (0, 1.1)], 8, "clay_red", at=(4.2, 0.8, 5.6))
    lionhead(s, (0, -1.4, 9.2), 1.95, "rslab", "clay_red")
    tufts(s, ((-3.9, -3.2, 2.0), (3.9, 3.4, 2.4)), "grass_r")


def suntotem(s):
    """A tall carved post: an elephant, a lion and a hornbill under a sun."""
    k = s.k
    s.rock((5.0, 4.6, 1.8), (0, 0, 0), "rrock")
    k.tube([(0, 0, 0), (0, 0, 14.0)], [1.3, 1.05], "acacia", 12)

    def eyes(y, z, dx, r=0.24):
        for e in (-1, 1):
            k.lathe([(r, 0), (r * 0.8, 0.14), (0, 0.18)], 9, "dark", M=Matrix.Translation((e * dx, y, z)) @ FRONT)
            k.lathe([(r * 0.3, 0.14), (0, 0.24)], 6, "whitepaint", M=Matrix.Translation((e * dx - 0.07, y, z + 0.08)) @ FRONT)
    z = 3.6                                                  # elephant
    k.box((2.8, 1.7, 2.7), (0, -0.8, z), "steel", 0.55)
    for e in (-1, 1):
        k.lathe([(1.35, -0.16), (1.35, 0.16), (0.9, 0.26), (0, 0.2)], 12, "steel", M=Matrix.Translation((e * 2.1, -0.5, z + 0.3)) @ Matrix.Rotation(e * 0.3, 4, "Z") @ FRONT)
        k.tube([(e * 0.62, -1.6, z - 0.5), (e * 0.72, -2.3, z - 0.95), (e * 0.62, -2.8, z - 0.7)], [0.2, 0.17, 0.05], "ivory", 7)
    k.tube(sm([V(0, -1.4, z + 0.1), V(0, -2.3, z - 0.7), V(0, -2.4, z - 1.8), V(0, -3.0, z - 2.1)]), [0.48 - 0.026 * i for i in range(10)], "steel", 9)
    eyes(-1.62, z + 0.45, 0.72)
    z = 7.3                                                  # lion
    k.lathe([(2.0, -0.35), (2.15, 0), (1.9, 0.35), (0, 0.4)], 11, "clay_red", M=Matrix.Translation((0, -0.6, z)) @ FRONT)
    k.box((2.5, 1.3, 2.4), (0, -1.2, z), "ochre", 0.5)
    k.box((1.2, 0.7, 0.8), (0, -1.9, z - 0.5), "ivory", 0.24)
    k.prism([(-0.32, 0.18), (0.32, 0.18), (0, -0.2)], -0.12, 0.1, "dark", axis="Y", M=Matrix.Translation((0, -2.26, z - 0.2)))
    for e in (-1, 1):
        k.lathe([(0.5, -0.2), (0.5, 0.2), (0.3, 0.1), (0, 0.1)], 9, "ochre", M=Matrix.Translation((e * 1.15, -1.0, z + 1.4)) @ FRONT)
    eyes(-1.84, z + 0.35, 0.62)
    z = 11.0                                                 # hornbill
    k.lathe([(0.9, -1.4), (1.5, -0.6), (1.5, 0.5), (0.9, 1.4), (0, 1.6)], 12, "bluebead", at=(0, -0.5, z))
    k.tube(sm([V(0, -1.6, z + 0.2), V(0, -2.6, z + 0.2), V(0, -3.5, z - 0.6)]), [0.55 - 0.075 * i for i in range(7)], "ochre", 8)
    k.tube([(0, -1.2, z + 1.0), (0, -2.2, z + 1.0)], [0.42, 0.24], "redpaint", 8)
    for e in (-1, 1):
        k.prism([(e * 1.3, z + 0.7), (e * 3.4, z + 1.7), (e * 3.0, z - 0.1), (e * 1.3, z - 1.0)], -0.6, -0.2, "bluebead", axis="Y", bevel=0.08)
    eyes(-1.86, z + 0.35, 0.72)
    for z, kk in ((1.9, "ochre"), (5.45, "redpaint"), (9.3, "ochre"), (13.0, "redpaint")):
        k.tube([(0, 0, z - 0.18), (0, 0, z + 0.18)], 1.42, kk, 12)
    M = Matrix.Translation((0, -0.2, 15.6))
    k.lathe([(1.5, -0.4), (1.7, 0), (1.5, 0.4), (1.2, 0.5), (0, 0.6)], 16, "ochre", M=M @ FRONT)
    for i in range(12):
        a = TAU * i / 12
        d, o = V(math.cos(a), 0, math.sin(a)), V(-math.sin(a), 0, math.cos(a))
        q = [d * 1.75 + o * 0.42, d * 1.75 - o * 0.42, d * (3.1 if i % 2 else 2.6)]
        k.prism([(p.x, p.z) for p in q], -0.24, 0.24, "redpaint" if i % 2 else "ochre", axis="Y", M=M)
    tufts(s, ((2.4, -1.4, 2.4), (-2.3, 1.2, 2.8)), "grass_r")


def firebowl(s):
    k = s.k
    s.rock((3.6, 3.4, 1.3), (0, 0, 0), "rrock")
    for i in range(3):
        a = i * TAU / 3 + 0.5
        k.tube([polar(a, 1.5, 0.6), polar(a + 0.5, 0.35, 3.0), polar(a + 1.0, 1.3, 5.0)], 0.2, "acacia", 6)
    lash(k, (0, 0, 3.0), (0, 0, 1), 0.62, 0.6)
    k.lathe([(0, 3.9), (1.0, 4.1), (1.7, 4.8), (1.85, 5.4), (1.6, 5.4), (0, 4.9)], 13, "clay_red")
    ring_zigzag(k, 1.84, 4.75, 0.4, 14, "ochre", 0.14)
    JP.torchfire(s.part("Glow"), (0, 0, 5.0), 1.35)


def redspire(s):
    """A needle of rock, taller than the trees."""
    z = 0.0
    for i, (w, h) in enumerate(((9.6, 5.0), (7.6, 5.0), (6.0, 5.0), (4.8, 5.0), (3.8, 4.4))):
        s.rock((w, w * 0.95, h + 1.2), (0.5 * math.sin(i * 1.7), 0, max(0, z - 0.6)), "rrock_bare" if i < 4 else "rrock", bevel=0.12)
        z += h
    s.rock((5.4, 5.0, 3.0), (0.2, 0, z - 0.6), "rrock", bevel=0.14)
    s.rock((4.0, 3.6, 6.0), (4.6, -1.0, 0), "rrock")
    s.rock((3.4, 3.0, 3.4), (-5.0, -1.4, 0), "rrock")
    tuft_at(s, 4.6, -1.0, 5.8, 2.4, "grass_r")
    tufts(s, ((-3.0, -4.6, 3.2), (3.6, -4.2, 2.8)), "grass_r")


def redrubble(s):
    for x, y, r in ((-3.0, 0.4, 3.0), (0.6, 0.9, 3.8), (3.8, -0.2, 2.6), (-0.9, -2.0, 1.8), (2.0, -2.2, 1.4), (-5.4, -0.8, 1.6)):
        s.rock((r * 1.3, r, r * 0.74), (x, y, 0), "rrock" if r > 2 else "rrock_bare")
    aloe(s, -2.6, -2.4, k=0.8)
    tufts(s, ((5.4, 1.4, 2.8), (-4.8, 1.8, 2.8)), "grass_r")


ZONES = {
    "SavannahRocks": dict(CaveMouth_E=cavemouth_e, CaveMouth_F=cavemouth_f, SavannahGate=savannahgate, SavannahCliff_A=cliff_a, SavannahCliff_B=cliff_b, SavannahCliff_C=cliff_c,
                          RedCliff_A=redcliff_a, RedCliff_B=redcliff_b, RedCliff_C=redcliff_c, SavannahRock_A=rock_a, SavannahRock_B=rock_b, RedRock=rock_red),
    "Savannah7": dict(TermiteMound=termitemound, TermiteTowers=termitetowers, KraalFence=kraalfence, RoundHut=roundhut, GrainStore=grainstore, Drums=drums, AcaciaLog=acacialog,
                      HornPost=hornpost, Gourds=gourds, SafariTower=safaritower),
    "Savannah8": dict(WateringHole=wateringhole, SavannahFalls=savannahfalls, BaobabArch=baobabarch, SafariTruck=safaritruck, SafariTent=safaritent, Campfire=campfire,
                      SafariTrunks=safaritrunks, Boardwalk=boardwalk, DriftBranch=driftbranch),
    "Savannah9": dict(LionRock=lionrock, RockArch=rockarch, BalancedRed=balancedred, RockPainting=rockpainting, BoneRibs=boneribs, LionStatue=lionstatue, SunTotem=suntotem,
                      FireBowl=firebowl, RedSpire=redspire, RedRubble=redrubble),
}
