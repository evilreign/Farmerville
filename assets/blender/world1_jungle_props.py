"""The jungle's scenery, zone by zone: the shapes behind W1Pack_Jungle4..6 and W1Pack_JungleRocks.

Same rules as world1_props.py (a builder gets a Site; front faces -Y), painted with the jungle's own leaves.
Zone 4 is Palm Thicket (bamboo and an explorers' camp), Zone 5 Lost Lagoon (water, rafts and roots) and
Zone 6 Sunken Temple (overgrown temple stone with gold and jade).
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import buildings as B
import small_assets as SA
import trees as T
import world1 as W1
import world1_jungle_trees as JWT
import world1_props as P
import world1_trees as WT

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, fronds, polar = P.sm, P.sol, WT.fronds, JWT.polar

B.PAINTS.update({
    # the same stone as Mossy Ruins and the meadow's cliffs, a little damper and mossier
    "temple": ("ruin", dict(c0=(138, 134, 146), c1=(202, 196, 192), moss=0.72)),
    "temple_warm": ("ruin", dict(c0=(170, 154, 136), c1=(220, 206, 176), moss=0.78)),
    "temple_dark": ("ruin", dict(c0=(104, 102, 122), c1=(154, 150, 164), moss=0.80)),
    "jrock": ("mossrock", dict(moss=0.62)),
    "gold": sol((206, 152, 62), (248, 212, 118), 0.8), "jade": sol((74, 146, 136), (128, 196, 172), 0.8),
    "ruby": sol((176, 40, 56), (236, 88, 84), 1.0),
    "cane": ("log", dict(c0=(126, 162, 66), c1=(184, 206, 100))), "cane_dry": ("log", dict(c0=(188, 152, 82), c1=(232, 204, 130))),
    "joint": sol((104, 118, 58), (140, 150, 80)), "joint_dry": sol((136, 102, 54), (172, 134, 76)),
    "palmlog": ("log", dict(c0=(130, 102, 76), c1=(184, 150, 112))),
    "canvas": ("planks", dict(c0=(206, 184, 134), c1=(234, 216, 172), w=2.6, mode="v", gap=(176, 150, 102), grain=0.5)),
    "canvas_in": sol((140, 116, 80), (176, 150, 106)),
    "palmroof": ("thatch", dict(c0=(134, 116, 58), c1=(206, 180, 98))),
    "banana": sol((240, 192, 48), (255, 226, 104), 1.4), "banana_green": sol((132, 176, 62), (186, 212, 92), 1.4),
    "lagoon": ("still", dict(c0=(52, 156, 166), c1=(112, 212, 202))),
    "sand": sol((214, 190, 138), (244, 226, 180), 0.8),
    "bigpad": sol((66, 150, 78), (124, 196, 90), 0.8), "padrim": sol((150, 78, 84), (190, 116, 96), 1.0),
    "flame": sol((255, 138, 36), (255, 224, 112), 1.4), "coals": sol((120, 40, 28), (226, 96, 42), 1.6),
    "fungus": sol((84, 214, 206), (178, 250, 232), 1.2),
    "blanket": ("planks", dict(c0=(182, 66, 58), c1=(214, 98, 74), w=0.6, mode="h", gap=(244, 208, 122), grain=0.3)),
    "hammock": ("planks", dict(c0=(62, 142, 150), c1=(98, 180, 178), w=0.7, mode="y", gap=(240, 222, 170), grain=0.3)),
    "paint_white": sol((226, 218, 196), (250, 246, 230)),
})
for _k in ("lagoon",):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.0)
for _k in ("flame", "fungus"):
    B.FINISH[_k] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Pieces used in many places
# ---------------------------------------------------------------------------

def cane(k, a, b, r, key="cane", step=2.6, sides=8, joints=True):
    """A bamboo pole with its joints."""
    a, b = Vector(a), Vector(b)
    k.tube([a, b], r, key, sides)
    if joints:
        d = (b - a).normalized()
        L = (b - a).length
        z = step * 0.55
        while z < L - 0.25:
            c = a + d * z
            k.tube([c - d * 0.07, c + d * 0.07], r * 1.16, "joint_dry" if key == "cane_dry" else "joint", sides)
            z += step


def lash(k, c, d, r, w=0.34):
    """Rope wound round a pole at c along d."""
    c, d = Vector(c), Vector(d).normalized()
    k.tube([c - d * w / 2, c + d * w / 2], r, "rope", 8)


def leafrose(s, at, cell, n, L, w, up=0.8, droop=0.5, inner=True):
    """Big leaves out of one point, lying over whatever is under them."""
    can = T.Canopy(Vector(at) - UP, V(L, L, L))
    rings = [(n, L, w, up, droop, 0.14)] + ([(max(3, n // 2), L * 0.9, w * 0.9, up * 2.4, droop * 0.7, 0.14)] if inner else [])
    JWT.crown(s.g, at, rings, cell, can, (0, 0.35, 0.7, 1.0))


def blocks(s, x0, x1, y, z0, z1, d, key="temple", wide=(2.4, 4.2), bevel=0.2, alt="temple_warm", part=0.16):
    """One course of cut stone along X."""
    x = x0
    while x < x1 - 0.05:
        w = s.rng.uniform(*wide)
        if x1 - x - w < wide[0] * 0.6:
            w = x1 - x
        s.k.box((w - 0.05, d + s.rng.uniform(-0.12, 0.12), z1 - z0 - 0.04), (x + w / 2, y + s.rng.uniform(-0.06, 0.06), (z0 + z1) / 2),
                alt if s.rng.random() < part else key, bevel)
        x += w


def fret(k, x, y, z, u, key, M=None, flip=1):
    """A square spiral in relief, 4u wide and 4u tall, facing -Y. Its pieces meet and never overlap: their faces are level and would flicker."""
    for cx, cz, w, h in ((0, 0.2, 4, 0.7), (1.65, 1.8, 0.7, 2.5), (0.2, 3.4, 3.6, 0.7), (-1.25, 2.575, 0.7, 0.95), (-0.55, 1.75, 2.1, 0.7)):
        k.box((w * u, 0.5, h * u), (x + flip * cx * u, y, z + cz * u), key, 0.05, M=M)


def fungi(s, spots):
    """Shelf mushrooms that glow; they go in the Glow part."""
    g = s.part("Glow")
    for x, y, z, r in spots:
        g.lathe([(0, -0.18 * r), (0.9 * r, -0.1 * r), (r, 0.08 * r), (0.6 * r, 0.34 * r), (0, 0.42 * r)], 10, "fungus", at=(x, y, z))


def torchfire(kit, c, r):
    """A stylised flame of three tongues."""
    for dx, dy, h, q in ((0, 0, 2.3, 1.0), (0.42, -0.2, 1.5, 0.62), (-0.40, 0.15, 1.3, 0.58)):
        c0 = Vector(c) + V(dx * r, dy * r, 0)
        kit.lathe([(0.3 * q * r, 0), (0.72 * q * r, 0.34 * h * r), (0.46 * q * r, 0.66 * h * r), (0.0, h * r)], 8, "flame", at=tuple(c0))


def lining(s, paint):
    """The rock inside a World 2 tunnel, in the paint of the rocks round it (kind "throat"). Its front edge turns outwards behind those
    rocks, so no rim of it sticks out of them, and the cave's own floor runs in as far as the dark."""
    H, S = W1.CAVE_HALF, W1.CAVE_SPRING
    t = s.kits["Throat"] = W1.InsideKit("Throat")
    t.loft([W1.arch(-6.2, H * 1.42, S)] + [W1.arch(y, H * q, S * q) for y, q in ((-6.7, 1.03), (-6.2, 1.0), (-3, 0.98), (2, 0.97), (9, 0.95))], paint, caps=False)
    t.loft([W1.arch(9.0, H * 0.95, S * 0.95), W1.arch(9.05, 0.2, 0.2)], paint, caps=False)
    bmesh.ops.delete(t.bm, geom=[f for f in t.bm.faces if all(v.co.z < 0.1 for v in f.verts)], context="FACES")
    return H, S


def clear_opening(s, gap=0.3):
    """Push any rock that strayed into a tunnel's opening back to its edge. Call it before the things that do stand in the opening."""
    H, S = W1.CAVE_HALF + gap, W1.CAVE_SPRING
    for v in s.k.bm.verts:
        c = v.co
        r = math.hypot(c.x, max(c.z - S, 0.0))
        if r < H and c.y < 9:
            q = H / max(r, 1e-3)
            c.x *= q
            if c.z > S:
                c.z = S + (c.z - S) * q


def tunnel(s, tag, rock=None):
    """The inside of an animal tunnel, exactly as W1_CaveMouth's, with this tunnel's own colours in the dark. rock: see `lining`."""
    H, S = W1.CAVE_HALF, W1.CAVE_SPRING
    if rock:
        lining(s, rock)
    else:
        t = s.kits["Throat"] = W1.InsideKit("Throat")
        t.loft([W1.arch(y, H * q, S * q) for y, q in ((-9.6, 1.06), (-7, 1.0), (-3, 0.98), (2, 0.97), (9, 0.95))], "throat", caps=False)
        t.loft([W1.arch(9.0, H * 0.95, S * 0.95), W1.arch(9.05, 0.2, 0.2)], "throat", caps=False)

    def voids():
        out = W1.void_discs()
        for o, tx in zip(out, ("w1_void_" + tag, "w1_void_swirl_" + tag)):
            o.data.materials.clear()
            o.data.materials.append(SA.tex_material(tx, SA.tex(tx + ".png"), alpha="swirl" in tx, rough=1.0))
        return out
    s.extras.append(voids)
    return H, S


def void_textures():
    """The first tunnel's swirl in temple gold (C) and orchid pink (D)."""
    for tag, order, gain in (("c", [2, 1, 0], (1.35, 1.35, 0.45)), ("d", [2, 1, 2], (1.30, 0.55, 0.80))):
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

def cavemouth_c(s):
    """A temple wall carved as a great cat's face; the animals come out of its open mouth."""
    k, rng = s.k, s.rng
    H, S = tunnel(s, "c")
    for e in (-1, 1):                                        # jambs, then the wall stepping down to each side
        z = 0.0
        for i in range(4):
            h = (S + 0.8) / 4
            k.box((4.6 + rng.uniform(-0.2, 0.2), 5.6 + rng.uniform(-0.2, 0.2), h - 0.05), (e * (H + 2.1), -8.0, z + h / 2), "temple_warm" if i % 2 else "temple", 0.22)
            z += h
        for x0, x1, top, y in ((12.0, 17.6, 19.2, -4.6), (17.6, 22.4, 13.2, -3.8), (22.4, 26.6, 7.2, -3.0)):
            z, row = 0.0, 0
            while z < top - 0.1:
                a, b = sorted((e * x0, e * x1))
                blocks(s, a, b, y + 5, z, z + 2.4, 11, wide=(2.4, 3.6))
                z += 2.4
                row += 1
            k.box((x1 - x0 + 0.7, 12, 0.9), (e * (x0 + x1) / 2, y + 5, z + 0.42), "temple_warm", 0.16)
        k.box((6.6, 9.0, 16.0), (e * 12.6, 0.6, 13.6), "temple", 0.4)            # solid stone behind the lips
        fret(k, e * 14.8, -5.5 - 0.7, 8.4, 1.15, "temple_warm", flip=e)
        fret(k, e * 20.0, -4.7 - 0.7, 3.2, 0.95, "temple_warm", flip=e)
    n = 9
    for i in range(n):                                       # the lips
        a = math.pi * (i + 0.5) / n
        d = V(math.cos(a), 0, math.sin(a))
        k.box((3.5, 5.8, 4.1), (0, 0, 0), "temple_warm" if i % 2 else "temple", 0.26, M=B.frame_matrix(V(0, -8.1, S) + d * (H + 1.5), d.cross(V(0, 1, 0)), V(0, 1, 0), d))
    for x, L, r in ((-6.0, 3.5, 0.85), (6.0, 3.5, 0.85), (-3.7, 1.7, 0.6), (3.7, 1.7, 0.6), (-1.3, 1.3, 0.5), (1.3, 1.3, 0.5)):   # teeth, high out of the way
        z = S + math.sqrt(H * H - x * x) + 0.4
        k.lathe([(0, -L), (r * 0.6, -L * 0.45), (r, 0)], 7, "paint_white", at=(x, -9.4, z))
    T0 = S + H                                               # 16.5, the top of the opening
    k.box((25, 9, 8.8), (0, -2.6, T0 + 4.4), "temple", 0.5)            # skull
    k.box((20, 8.6, 4.4), (0, -2.0, T0 + 10.8), "temple", 0.5)
    k.box((12.6, 5.0, 3.6), (0, -8.8, T0 + 3.6), "temple_warm", 0.6)      # muzzle and nose
    k.prism([(-2.9, T0 + 7.0), (2.9, T0 + 7.0), (1.2, T0 + 4.0), (-1.2, T0 + 4.0)], -12.4, -9.0, "jade", axis="Y", bevel=0.3)
    k.beam((0, -8.2, T0 + 6.6), (0, -7.0, T0 + 12.2), 3.0, 1.6, (0, -1, 0), "temple_warm", 0.3)
    g = s.part("Glow")
    for e in (-1, 1):
        k.box((6.4, 1.6, 1.3), (0, 0, 0), "temple_warm", 0.25, M=Matrix.Translation((e * 6.2, -7.8, T0 + 9.7)) @ Matrix.Rotation(-e * 0.24, 4, "Y"))    # brow
        k.lathe([(2.3, 0), (2.3, 0.7), (1.75, 0.7), (1.75, 0.35), (0, 0.35)], 14, "gold", M=Matrix.Translation((e * 6.0, -7.0, T0 + 7.1)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        g.lathe([(1.5, 0.36), (1.15, 0.85), (0, 1.05)], 12, "pod", M=Matrix.Translation((e * 6.0, -7.0, T0 + 7.1)) @ Matrix.Rotation(math.pi / 2, 4, "X"), caps=False)
        k.box((0.5, 0.3, 1.9), (e * 6.0, -8.1, T0 + 7.1), "dark", 0.08)
        for z, L in ((T0 + 4.6, 4.6), (T0 + 3.2, 4.0)):       # whiskers in relief
            k.box((L, 0.7, 0.55), (e * (8.4 + L * 0.12), -7.3, z), "temple_warm", 0.1)
        k.prism([(e * 5.4, T0 + 12.4), (e * 12.2, T0 + 11.4), (e * 11.6, T0 + 18.0), (e * 9.4, T0 + 18.6)], -4.6, -1.0, "temple", axis="Y", bevel=0.4)     # ears
        k.prism([(e * 7.0, T0 + 13.0), (e * 10.8, T0 + 12.6), (e * 10.4, T0 + 16.4)], -5.0, -4.4, "jade", axis="Y", bevel=0.1)
    k.box((7.0, 2.4, 1.8), (0, -5.6, T0 + 13.4), "gold", 0.3)
    k.lathe([(1.0, 0), (0.8, 0.6), (0, 0.8)], 6, "jade", M=Matrix.Translation((0, -6.7, T0 + 13.4)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for x, y, r in ((-14.6, -8.6, 2.6), (15.2, -8.2, 3.0), (-23.6, -5.4, 2.4), (21.4, -7.2, 2.0)):
        k.box((r * 1.25, r, r * 0.8), (x, y, r * 0.38), "temple", 0.2, rz=rng.uniform(0, 3))
    s.ivy((-17.4, -4.4, 13), (4.2, 1.6, 6.5), 22, 2.8, out=(-0.2, -1, 0.3))
    s.ivy((20.6, -3.6, 8), (4.2, 1.8, 6.4), 20, 2.7, out=(0.2, -1, 0.3))
    s.ivy((3.0, -3, T0 + 13.2), (8.5, 3.6, 1.8), 15, 2.8)
    for x, z, L in ((-11.6, T0 + 8.6, 6.0), (11.6, T0 + 8.8, 5.0), (-8.0, T0 + 13.0, 3.4), (3.8, T0 + 13.0, 2.6)):
        s.hang(x, -7.4, z, L, 2.8)
    for x, y in ((-12.6, -11.2), (13.0, -11.0), (-19, -8), (24.6, -5)):
        fronds(s.g, (x, y, 0), 8, 3.8, 1.8, 1.3)
    leafrose(s, (-15.6, -10.2, 0.1), "bigleaf", 6, 4.2, 3.4, 1.0)
    leafrose(s, (17.2, -9.8, 0.1), "banana", 6, 5.4, 2.4, 1.3)
    s.weight = 0.85


def cavemouth_d(s):
    """A mossy rock hollow under hanging roots, with glowing shelf fungus."""
    k, rng = s.k, s.rng
    H, S = tunnel(s, "d")
    for e in (-1, 1):                                        # leaning slabs either side
        for x, y, a, b, c, t in ((H + 2.9, -7.2, 6.4, 7.4, 13.0, 0.0), (H + 7.6, -4.0, 9.6, 12.5, 17.5, 0.02), (H + 13.6, -2.4, 9.0, 12, 10.5, 0), (H + 9.0, -9.2, 4.6, 4.2, 4.4, 0)):
            s.rock((a, b, c * rng.uniform(0.92, 1.06)), (e * x, y + 1.0, 0), "jrock", tilt=t)
    n = 7
    for i in range(n):                                       # a rough arch of boulders
        a = math.pi * (i + 0.5) / n
        d = V(math.cos(a), 0, math.sin(a))
        me = SA.rock_bm(None, rng, 5.8, 6.6, 5.4, npts=12, bevel=0.45)
        me.transform(B.frame_matrix(V(0, -7.8, S) + d * (H - 0.2), d.cross(V(0, 1, 0)), V(0, 1, 0), d))
        f0 = len(k.bm.faces)
        k.bm.from_mesh(me)
        k.bm.faces.ensure_lookup_table()
        for f in k.bm.faces[f0:]:
            f.material_index = k.mi("jrock")
        bpy.data.meshes.remove(me)
    for x, y, z, a, b, c in ((-9, 2, 14, 14, 13, 9), (9, 2, 14, 14, 13, 8.4), (0, 1.2, 19.4, 21, 12, 6.4), (-3, 3, 24.6, 13, 9, 4.4)):
        s.rock((a, b, c), (x, y, z), "jrock", bevel=0.07)
    shelves = []
    for x, sw, L, r in ((-15.0, -2.0, 26, 1.05), (-11.8, -0.8, 26, 0.85), (-6.8, 0.9, 11.0, 0.6), (-3.0, -0.8, 8.2, 0.5), (3.6, 0.9, 8.8, 0.5), (7.0, -0.9, 11.4, 0.6), (11.6, 1.0, 26, 0.9), (15.4, 1.8, 26, 1.05)):
        out, e = (-10.6 if L > 20 else -11.4), (1 if x > 0 else -1)      # roots pour over the edge; the outer ones reach the ground
        pts = [V(x * 0.62, 1.0, 25.2), V(x * 0.8, -5.0, 24.8), V(x * 0.94 + sw * 0.4, out + 1.6, 21.0), V(x - sw * 0.5, out, 24.6 - L * 0.42), V(x + sw * 0.6, out + 0.5, 24.6 - L * 0.7), V(x + sw, out - (0.9 if L > 20 else 0), max(24.6 - L, -0.1))]
        rad = [r * (1.25 - 0.95 * i / 15) for i in range(16)] if L < 20 else [r * (1.15 - 0.35 * math.sin(math.pi * i / 15) + 0.25 * max(0, i - 11) / 4) for i in range(16)]
        k.tube(sm(pts), rad, "root", 8)
        if L > 20:                                           # toes, and shelf fungus on the outside
            f = pts[-1]
            for a in (-2.6, -1.57, -0.5):
                k.tube([f + UP * 2.2, f + polar(a, 1.3, 0.8), f + polar(a, 2.8, -0.05)], [r * 0.8, r * 0.55, 0.12], "root", 6)
            c = pts[4]
            shelves += [(c.x + e * 0.2, c.y - r * 0.7, c.z + 0.4, 1.3 * r), (c.x - e * 0.3, c.y - r * 0.75, c.z - 1.6, 0.95 * r), (pts[3].x, pts[3].y - r * 0.7, pts[3].z - 0.6, 1.0 * r)]
    for x, y, z, r in ((-6.5, 0.5, 27.2, 4.0), (4.0, 0.6, 27.6, 4.6), (12.8, 0.5, 22.6, 3.6), (-14.4, 0.4, 21.6, 3.6)):
        s.g.puff((x, y, z), (r * 1.25, r, r * 0.75), 4.4, 0.9)
    s.g.bake_puffs()
    for x, L in ((-5.2, 4.0), (-1.4, 2.4), (1.0, 2.0), (4.8, 3.8)):
        s.hang(x, -11.7, S + math.sqrt(H * H - x * x) + 2.4, L, 2.6)
    leafrose(s, (0.4, -7.0, 25.2), "monstera", 7, 5.0, 4.4, 0.7, 0.6)
    leafrose(s, (-15.8, -11.6, 0.1), "banana", 7, 7.0, 3.0, 1.5)
    leafrose(s, (16.0, -11.4, 0.1), "bigleaf", 7, 5.0, 4.0, 1.1)
    for x, y in ((-11.0, -12.8), (12.2, -13.0), (21.4, -8.0), (-22, -7.6)):
        fronds(s.g, (x, y, 0), 8, 3.8, 1.8, 1.3)
    fungi(s, shelves + [(-13.4, -13.2, 0.7, 0.9), (13.8, -13.4, 0.6, 0.8)])
    s.weight = 0.85


def junglegate(s):
    """W1_ZoneGate for the jungle: same opening, board and lantern places."""
    k, rng = s.k, s.rng
    half = W1.GATE_OPENING / 2
    g = s.part("Glow")
    for e in (-1, 1):
        px = e * (half + 1.9)
        z = 0.0
        for i, (w, h) in enumerate(((5.6, 1.6), (4.6, 3.4), (4.2, 3.2), (4.2, 3.2), (4.2, 3.2), (4.9, 1.4), (4.2, 2.8), (5.2, 1.6))):
            k.box((w - (1.6 if i == 0 else 0.6), w, h - 0.05), (px + e * (0.5 if i == 0 else 0), 0, z + h / 2), "temple_warm" if i in (0, 5, 7) else "temple", 0.24)
            z += h
        # a guardian face on each pillar
        for dx in (-0.85, 0.85):
            k.box((0.9, 0.5, 0.8), (px + dx, -2.2, 12.0), "dark", 0.1)
        k.box((3.2, 0.7, 0.55), (px, -2.3, 12.9), "gold", 0.12)
        k.box((0.9, 0.9, 1.7), (px, -2.3, 11.2), "temple_warm", 0.16)
        k.box((2.4, 0.6, 0.9), (px, -2.2, 9.6), "jade", 0.14)
        fret(k, px, -2.3, 3.6, 0.62, "temple_warm", flip=e)
        for x, y, r in ((half + 7.0, 0.6, 4.6), (half + 10.4, 1.4, 3.4), (half + 6.2, -3.4, 2.6)):
            k.box((r * 1.15, r * 1.3, r * (1.3 if r > 4 else 0.9)), (e * x, y, r * 0.5), "temple" if r > 3 else "temple_warm", 0.3, rz=rng.uniform(-0.25, 0.25))
        s.rock((7, 7.5, 4.6), (e * (half + 12.6), 0.8, 0), "jrock")
        lx = px - e * 3.9                                     # lantern on a bracket
        k.beam((px - e * 1.6, -0.9, 12.4), (lx, -0.9, 12.4), 0.36, 0.36, (0, -1, 0), "cane_dry", 0.05)
        k.tube([(lx, -0.9, 12.3), (lx, -0.9, 11.6)], 0.06, "rope", 5)
        k.lathe([(0.0, 1.95), (0.75, 1.5), (0.6, 1.42)], 8, "gold", at=(lx, -0.9, 9.7))
        k.lathe([(0.62, 0.0), (0.66, 0.18), (0.0, 0.18)], 8, "gold", at=(lx, -0.9, 9.7))
        g.lathe([(0.0, 0.18), (0.5, 0.18), (0.5, 1.42), (0.0, 1.42)], 8, "pod", at=(lx, -0.9, 9.7), caps=False)
        s.ivy((px + e * 1.0, -1.0, 6), (2.4, 2.0, 9), 20, 2.4, out=(e * 0.5, -1, 0))
        fronds(s.g, (e * (half + 5.6), -5.0, 0), 8, 3.6, 1.7, 1.3)
        leafrose(s, (e * (half + 9.6), -3.6, 0.1), "banana", 6, 5.6, 2.5, 1.4)
    # beams of lashed bamboo carry the board
    for y, z in ((-0.55, 20.2), (0.55, 20.2), (0, 21.15)):
        cane(k, (-half - 5.6, y, z), (half + 5.6, y, z), 0.56, "cane", 4.2, 8)
    cane(k, (-half - 3.6, 0.2, 24.0), (half + 3.6, 0.2, 24.0), 0.46, "cane", 4.0, 8)
    for x in (-17.6, -8.8, 0, 8.8, 17.6):
        cane(k, (x, 0.1, 20.4), (x, 0.1, 24.6), 0.36, "cane_dry", 2.2, 7)
        lash(k, (x, 0, 20.6), (1, 0, 0), 1.35, 0.7)
    for x in (-6.6, 6.6):
        k.tube([(x, -0.6, 20.4), (x, -0.6, 18.9)], 0.13, "rope", 6)
    k.box((17.4, 0.55, 5.4), (0, -0.45, 16.3), "timber", 0.15)
    s.part("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "oak", 0.08)
    for x in (-8.6, 8.6):
        cane(k, (x, -0.6, 13.2), (x, -0.6, 19.4), 0.34, "cane", 2.4, 7)
    for x, L in ((-20, 5.4), (-15.4, 3.6), (-11.6, 2.6), (11.8, 3.0), (15.8, 4.4), (20.2, 5.8)):
        s.hang(x, -1.2, 20.9, L, 2.6)
    s.ivy((0, 0, 23.6), (19, 1.0, 1.2), 22, 2.5)
    s.weight = 0.8


def cliff_a(s):
    """Big slabs with a hanging garden."""
    rng = s.rng
    for x, y, a, b, c in ((-12.5, 0, 15, 13, 21), (0, 1.0, 15, 13, 27), (12.5, 0, 15, 13, 23), (-6.4, 3.6, 12, 9, 28.5), (7.0, 3.6, 12, 9, 29), (-4.6, -5.4, 10, 6, 9.4), (13.2, -5.0, 9, 6, 7.4), (-15.2, -5.0, 7, 5, 5.4)):
        s.rock((a, b, c), (x, y, 0), "jrock", bevel=0.07)
    for x, y, z, r in ((-12, -2.6, 21, 3.2), (0.5, -2.0, 27, 3.6), (12.5, -2.4, 23.2, 3.2), (-4.6, -5.6, 9.6, 2.4)):
        s.g.puff((x, y, z), (r * 1.4, r, r * 0.7), 3.8, 1.0)
    s.g.bake_puffs()
    for x, y, z, L in ((-14.6, -6.8, 19.8, 9), (-10.6, -7.0, 20, 6), (-1.8, -6.0, 25.6, 9), (2.0, -6.2, 25.8, 12), (10.4, -6.6, 22, 8), (14.6, -6.8, 21.6, 10.5), (-5.6, -9.0, 9, 5)):
        s.hang(x, y, z, L, 3.2)
    leafrose(s, (5.6, -7.6, 0.1), "bigleaf", 7, 5.0, 4.2, 1.1)
    leafrose(s, (12.8, -5.4, 7.2), "monstera", 7, 4.4, 4.0, 0.8)
    fronds(s.g, (-10.4, -7.6, 0), 9, 4.2, 1.9, 1.3)
    fronds(s.g, (1.6, -8.0, 0), 9, 3.6, 1.7, 1.2)
    s.weight = 0.6


def cliff_b(s):
    """Steep towers of stacked blocks, each with its own cap of trees."""
    rng = s.rng
    for x, y, r, h in ((-9.4, 0.6, 5.4, 24), (0.4, 2.0, 6.2, 31), (9.6, 0.4, 5.6, 26.5), (-4.6, -4.2, 3.6, 13), (5.6, -4.8, 3.2, 9.5)):
        yaw = rng.uniform(-0.3, 0.3)                             # two or three great blocks, set back a little as they climb
        cuts = (0, 0.42, 0.76, 1.0) if h > 20 else (0, 0.6, 1.0)
        for i, (lo, hi) in enumerate(zip(cuts, cuts[1:])):
            w = r * (2.05 - 0.24 * i)
            s.rock((w, w * 0.95, (hi - lo) * h + 1.4), (x + rng.uniform(-0.4, 0.4) * (i > 0), y + 0.3 * i, max(0, lo * h - 1.0)), "jrock", yaw=yaw + rng.uniform(-0.25, 0.25) * (i > 0), bevel=0.08)
        q = r * 0.62
        s.g.puff((x, y - 0.6, h + q * 0.25), (q * 1.35, q * 1.2, q * 0.8), 3.8, 1.0)
        if r > 5:
            s.g.puff((x + q * 0.9, y - 1.8, h - q * 0.2), (q * 0.8, q * 0.8, q * 0.6), 3.4, 1.0)
    s.g.bake_puffs()
    for x, y, z, L in ((-11.6, -4.4, 22.6, 9), (-7.8, -4.6, 22.4, 6), (-1.8, -3.4, 29, 11), (2.6, -3.6, 29, 7.5), (8.0, -5.0, 25, 9), (11.6, -4.6, 24.6, 6.5), (-4.6, -7.4, 12.4, 5)):
        s.hang(x, y, z, L, 2.9)
    for x, y, a in ((-13.6, -4.2, 3.6), (0.6, -7.4, 2.8), (12.4, -4.8, 4.0)):
        s.rock((a * 1.3, a, a * 0.8), (x, y, 0), "jrock")
    leafrose(s, (-9.4, -6.6, 0.1), "banana", 7, 6.4, 2.8, 1.5)
    fronds(s.g, (9.4, -7.2, 0), 9, 4.0, 1.8, 1.3)
    s.weight = 0.66


def cliff_c(s):
    """A cliff the temple was cut into: carved wall, buried face, roots prising it apart."""
    k, rng = s.k, s.rng
    for x, y, a, b, c in ((-18, 0.6, 12, 13, 24), (18.4, 0.6, 12, 13, 21), (-7, 5.0, 16, 9, 27), (8, 5.0, 16, 9, 28), (-21, -4.2, 7, 6, 8), (21.6, -4.4, 6, 6, 7)):
        s.rock((a, b, c), (x, y, 0), "jrock", bevel=0.07)
    s.rock((25, 9, 6.5), (0.6, 1.2, 21.6), "jrock", bevel=0.08)
    for i in range(8):
        a, b = (-12.4, 12.4) if i < 6 else (-12.4 + (i - 5) * 2.6, 12.4)
        blocks(s, a, b, 0, i * 2.7, i * 2.7 + 2.7, 7.6)
    k.box((26, 9.2, 1.2), (0, 0, 0.6), "temple_warm", 0.2)
    # the face, twelve studs tall
    k.box((9.6, 2.2, 11.4), (0, -4.3, 9.4), "temple_warm", 0.7)
    k.box((11, 2.6, 2.4), (0, -4.6, 15.4), "temple", 0.4)
    k.box((2.0, 1.8, 4.0), (0, -5.9, 9.8), "temple_warm", 0.5)
    k.box((5.2, 1.2, 1.7), (0, -5.5, 5.8), "temple", 0.4)
    k.box((4.0, 0.6, 0.45), (0, -6.0, 5.8), "dark", 0.05)
    for e in (-1, 1):
        k.box((2.9, 0.7, 1.7), (e * 2.7, -5.4, 11.6), "dark", 0.3)
        k.box((1.5, 0.8, 1.0), (e * 2.7, -5.6, 11.5), "jade", 0.2)
        k.box((3.4, 1.0, 0.7), (e * 2.7, -5.7, 13.0), "temple", 0.2)
        k.box((1.6, 2.2, 5.0), (e * 5.6, -4.4, 9.2), "temple", 0.4)
        k.lathe([(1.2, -0.5), (1.2, 0.5)], 12, "gold", M=Matrix.Translation((e * 5.7, -5.4, 6.0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        fret(k, e * 9.4, -4.0, 5.8, 1.15, "temple_warm", flip=e)
        fret(k, e * 9.4, -4.0, 12.6, 1.15, "temple_warm", flip=-e)
    for x, L, sw in ((-12.8, 25, -0.8), (-10.0, 17, 0.9), (-6.6, 9, -0.6), (6.8, 12, 0.8), (11.0, 25, 1.2), (13.6, 18, -0.6)):
        k.tube(sm([V(x * 0.94, 0, 27.0), V(x, -4.6, 26.4), V(x + sw * 0.4, -6.0, 23), V(x + sw, -5.3, 26 - L * 0.62), V(x + sw * 1.5, -5.6, max(26 - L, -0.1))]),
               [(0.95 if L > 20 else 0.7) * (1.1 - 0.75 * i / 12 * (0.5 if L > 20 else 1)) for i in range(13)], "root", 7)
    for x, y, z, r in ((-16.5, -2.6, 24.0, 3.4), (-3, -1.8, 28.2, 3.8), (6.5, -1.6, 28.6, 3.8), (17.6, -2.4, 21.4, 3.4)):
        s.g.puff((x, y, z), (r * 1.5, r, r * 0.72), 4.0, 1.0)
    s.g.bake_puffs()
    for x, z, L in ((-18.6, 22.6, 8), (-4.4, 26.4, 5.6), (1.6, 26.4, 4.0), (8.6, 26.6, 7), (19, 20, 8.5)):
        s.hang(x, -5.7, z, L, 3.2)
    for x, y, r in ((-9.4, -7.4, 2.4), (6.4, -7.6, 2.0), (14.8, -6.6, 2.8)):
        k.box((r * 1.25, r, r * 0.8), (x, y, r * 0.38), "temple", 0.2, rz=rng.uniform(0, 3))
    leafrose(s, (-14.8, -7.0, 0.1), "monstera", 7, 4.6, 4.2, 1.1)
    fronds(s.g, (11.4, -7.4, 0), 9, 4.0, 1.8, 1.3)
    fronds(s.g, (-3.6, -7.4, 0), 9, 3.4, 1.6, 1.3)
    s.weight = 0.6


def rock_a(s):
    for x, y, a, b, c in ((-1.6, 0.8, 6.6, 5.6, 6.0), (3.2, 0.2, 5.2, 4.6, 3.6), (-4.8, -0.8, 3.4, 3.2, 2.2), (0.8, -2.8, 3.0, 2.4, 1.5)):
        s.rock((a, b, c), (x, y, 0), "jrock")
    s.hang(-1.8, -2.1, 5.2, 3.6, 2.2)
    leafrose(s, (3.2, -1.6, 2.6), "monstera", 6, 2.8, 2.6, 0.8)
    fronds(s.g, (-3.0, -2.9, 0), 8, 2.8, 1.3, 1.2)


def rock_b(s):
    """A carved block sunk among boulders."""
    k = s.k
    s.rock((6.2, 5.0, 3.4), (-3.0, 0.8, 0), "jrock")
    s.rock((3.4, 3.0, 2.2), (4.8, 1.4, 0), "jrock")
    s.rock((2.6, 2.2, 1.3), (-0.4, -2.6, 0), "jrock")
    M = Matrix.Translation((2.0, -0.4, 1.5)) @ Matrix.Rotation(0.24, 4, "Y") @ Matrix.Rotation(-0.2, 4, "Z")
    k.box((4.8, 3.0, 4.4), (0, 0, 0.2), "temple_warm", 0.3, M=M)
    fret(k, 0, -1.6, -1.6, 0.85, "temple", M=M)
    leafrose(s, (-3.0, -0.6, 3.0), "bigleaf", 6, 2.9, 2.4, 0.9)
    fronds(s.g, (4.6, -1.8, 0), 8, 2.6, 1.2, 1.2)


# ===========================================================================
# Zone 4: Palm Thicket
# ===========================================================================

def bamboofence(s):
    k, rng = s.k, s.rng
    for i in range(12):
        x = -5.5 + i
        h = 4.7 + 0.5 * math.sin(i * 2.1) + rng.uniform(-0.12, 0.12)
        cane(k, (x, 0.05 * math.sin(i * 1.7), 0), (x + rng.uniform(-0.06, 0.06), 0, h), 0.36, "cane" if i % 4 else "cane_dry", 1.7, 7)
    for z in (1.4, 3.5):
        for y in (-0.5, 0.5):
            cane(k, (-6.0, y, z), (6.0, y, z), 0.21, "cane_dry", 3.0, 6)
        for x in (-4.5, -1.5, 1.5, 4.5):
            k.tube([(x - 0.42, -0.72, z - 0.36), (x + 0.42, -0.72, z + 0.36)], 0.11, "rope", 5)
            k.tube([(x + 0.42, -0.74, z - 0.36), (x - 0.42, -0.74, z + 0.36)], 0.11, "rope", 5)


def tikitorch(s):
    k = s.k
    for i in range(3):
        a = i * TAU / 3 + 0.3
        cane(k, polar(a, 0.95), polar(a + 0.5, 0.16, 4.2), 0.16, "cane_dry", 1.6, 6)
    cane(k, (0, 0, 0), (0, 0, 6.2), 0.3, "cane", 1.5, 8)
    lash(k, (0, 0, 3.9), (0, 0, 1), 0.48, 0.6)
    k.lathe([(0.34, 0), (0.62, 0.5), (0.95, 1.4), (0.8, 1.4), (0.5, 0.9), (0, 0.9)], 10, "wicker", at=(0, 0, 5.8))
    for z, r in ((6.35, 0.68), (7.0, 0.92)):
        k.lathe([(r, 0), (r + 0.12, 0.1), (r, 0.2)], 10, "rope", at=(0, 0, z), caps=False)
    torchfire(s.part("Glow"), (0, 0, 6.8), 0.92)
    leafrose(s, (0, 0, 0.05), "grass", 5, 1.5, 1.3, 1.6, 0.3, False)


def explorertent(s):
    """A ridge tent, open at the front."""
    k = s.k
    W, L, H = 5.4, 9.2, 7.6
    for e in (-1, 1):                                        # each side a sagging sheet with real thickness
        top, low = [], []
        for i in range(7):
            y = -L / 2 + L * i / 6
            sag = 0.35 * math.sin(math.pi * i / 6)
            row = [V(0, y, H - sag), V(e * W * 0.33, y, H * 0.62 - sag * 0.8), V(e * W * 0.68, y, H * 0.29 - sag * 0.4), V(e * W, y, 0.35)]
            top.append(row)
        for r in top:
            low.append([p + V(-e * 0.12, 0, -0.16) for p in r])
        k.loft([t + list(reversed(b)) for t, b in zip(top, low)], "canvas")
        for i in (0, 3, 6):                                  # guy ropes and pegs
            y = -L / 2 + L * i / 6
            k.tube([(e * W, y, 0.4), (e * (W + 1.0), y, 0.05)], 0.06, "rope", 4)
            k.beam((e * (W + 1.0), y, 0), (e * (W + 1.15), y, 0.7), 0.18, 0.18, (0, 1, 0), "oak", 0.03)
    k.prism([(-W * 0.97, 0.1), (W * 0.97, 0.1), (0, H * 0.97)], L / 2 - 0.16, L / 2, "canvas_in", axis="Y")
    for e in (-1, 1):                                        # front flaps tied back
        k.loft([[V(e * 0.15, -L / 2 - 0.05, H * 0.96), V(e * 0.5, -L / 2 - 0.3, H * 0.93), V(e * 0.4, -L / 2 + 0.05, H * 0.93)],
                [V(e * 2.0, -L / 2 - 0.1, 3.8), V(e * 2.9, -L / 2 - 0.55, 3.6), V(e * 2.7, -L / 2 + 0.1, 3.6)],
                [V(e * 2.9, -L / 2 - 0.1, 0.2), V(e * 4.8, -L / 2 - 0.5, 0.15), V(e * 4.8, -L / 2 + 0.1, 0.15)]], "canvas")
        k.tube([(e * 1.9, -L / 2 - 0.45, 3.9), (e * 3.0, -L / 2 - 0.6, 3.7)], 0.13, "blanket", 5)
    for y in (-L / 2 - 0.35, L / 2 + 0.25):
        cane(k, (0, y, 0), (0, y, H + 0.9), 0.2, "cane_dry", 2.2, 7)
    cane(k, (0, -L / 2 - 1.0, H + 0.12), (0, L / 2 + 0.7, H + 0.12), 0.18, "cane_dry", 2.4, 7)
    k.box((8.8, L - 0.4, 0.14), (0, 0.1, 0.07), "canvas_in", 0.03)
    k.box((2.8, 5.6, 0.5), (-2.4, 0.9, 0.38), "blanket", 0.16)
    k.box((2.2, 1.2, 0.5), (-2.4, 3.1, 0.75), "cloth", 0.2)
    k.box((1.9, 1.5, 1.3), (2.8, 2.6, 0.75), "oak", 0.08)
    k.lathe([(0.42, 0), (0.46, 0.7), (0, 0.72)], 8, "gold", at=(2.8, 2.6, 1.4))
    s.weight = 1.0


def vinelog(s):
    k, rng = s.k, s.rng
    pts = [V(-6.6, 0.4, 1.7), V(-2.4, 0, 1.8), V(2.2, 0.1, 1.9), V(6.6, -0.3, 2.1)]
    k.tube(sm(pts), [1.6 + 0.045 * i for i in range(10)], "root", 12)
    for x, y, z, r, e in ((-6.62, 0.4, 1.7, 1.6, -1), (6.62, -0.3, 2.1, 2.0, 1)):       # hollow ends
        k.lathe([(r, 0), (r + 0.06, 0.12), (r * 0.74, 0.12), (r * 0.66, -0.5), (0, -0.55)], 12, "dark", M=Matrix.Translation((x, y, z)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"))
        k.lathe([(r, -0.05), (r + 0.1, 0.1), (r * 0.76, 0.16)], 12, "endgrain", M=Matrix.Translation((x, y, z)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"), caps=False)
    for t0, sg in ((0, 1), (2.2, -1)):                         # lianas wound round it
        k.tube([V(-5.6 + 11.2 * i / 30, 0.05 + math.cos(t0 + sg * i * 0.62) * 2.0, 1.95 + math.sin(t0 + sg * i * 0.62) * 2.0) for i in range(31)], 0.2, "vine", 5)
    k.tube([V(1.4, -0.6, 3.4), V(1.0, -1.5, 5.0), V(1.7, -2.0, 6.0)], [0.62, 0.42, 0.3], "root", 7)
    for x, y, z, r in ((-4.0, -1.8, 2.4, 0.7), (-3.2, -1.9, 1.7, 0.5), (3.9, -2.0, 2.6, 0.65)):
        k.lathe([(0, -0.1), (r, 0), (0.9 * r, 0.16), (0, 0.4 * r)], 9, "flag_b", at=(x, y, z))
    leafrose(s, (-2.6, 0.2, 3.5), "strap", 9, 2.4, 0.9, 0.8, 0.45)
    leafrose(s, (3.4, 0.3, 3.8), "monstera", 6, 2.9, 2.6, 0.9)
    s.hang(-0.6, -2.0, 3.5, 2.8, 2.2)
    fronds(s.g, (-5.0, -2.4, 0), 8, 3.0, 1.4, 1.3)
    s.ivy((5.0, -1.8, 0.6), (1.8, 0.9, 1.6), 8, 1.9, out=(0, -1, 0))


def bunch(k, c, n, r, L, key, yaw=0.0):
    """A hand of bananas, tips curling up."""
    for i in range(n):
        a = yaw + (i - (n - 1) / 2) * 0.34
        d = polar(a)
        c0 = Vector(c)
        k.tube([c0 + UP * 0.3, c0 + d * L * 0.4 + UP * 0.02, c0 + d * L * 0.8 + UP * 0.16, c0 + d * L * 1.05 + UP * 0.6], [r * 0.5, r, r * 0.95, r * 0.25], key, 6)
    k.lathe([(r * 0.9, 0), (r * 0.7, 0.45), (0, 0.5)], 6, "stalk", at=tuple(Vector(c) + UP * 0.1))


def bananapile(s):
    k, rng = s.k, s.rng
    for z, w in ((0, 9), (0.85, 9)):                            # an open crate
        for y in (-1.7, 1.7):
            k.box((4.6, 0.2, 0.72), (-0.2, y, z + 0.42), "oak", 0.04)
        for x in (-2.5, 2.1):
            k.box((0.2, 3.6, 0.72), (x, 0, z + 0.42), "oak", 0.04)
    for x in (-2.4, 2.0):
        for y in (-1.6, 1.6):
            k.box((0.36, 0.36, 1.9), (x, y, 0.95), "oak_v", 0.04)
    s.rock((4.4, 3.3, 2.3), (-0.2, 0, 0.1), "hay", yaw=0.0, bevel=0.2)
    for i, (x, y, z, yaw) in enumerate(((-1.5, -0.7, 1.55, 3.9), (0.9, -0.8, 1.55, 5.3), (-0.4, 0.7, 1.6, 1.6), (0.9, 0.5, 1.6, 0.4), (-0.3, -0.9, 1.7, 4.7), (-0.9, 0.0, 2.05, 3.4), (0.4, 0.0, 2.05, 5.8), (-0.2, 0.0, 2.45, 4.6))):
        bunch(k, (x, y, z), 5, 0.27, 1.45, "banana_green" if i == 5 else "banana", yaw)
    for x, y, yaw in ((-2.6, -2.5, 4.4), (2.4, -2.3, 5.4), (3.1, 0.6, 0.1)):
        bunch(k, (x, y, 0.1), 5, 0.27, 1.4, "banana", yaw)
    leafrose(s, (-0.4, 0.4, 0.12), "banana", 6, 4.4, 1.9, 0.12, 0.1, False)


def supplycrates(s):
    k = s.k

    def crate(x, y, z, w, d, h, rz):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z")
        k.box((w - 0.24, d - 0.24, h - 0.24), (0, 0, h / 2), "oak", 0.03, M=M)
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.box((0.36, 0.36, h), (sx * (w / 2 - 0.16), sy * (d / 2 - 0.16), h / 2), "timber_v", 0.05, M=M)
            for zz in (0.18, h - 0.18):
                k.box((0.32, d, 0.36), (sx * (w / 2 - 0.12), 0, zz), "timber", 0.05, M=M)
                k.box((w, 0.32, 0.36), (0, sx * (d / 2 - 0.12), zz), "timber", 0.05, M=M)
        k.beam(M @ V(-w / 2 + 0.3, -d / 2 + 0.02, 0.35), M @ V(w / 2 - 0.3, -d / 2 + 0.02, h - 0.35), 0.34, 0.16, M.to_3x3() @ V(0, -1, 0), "timber", 0.03)
    crate(-1.8, 0.6, 0, 3.4, 3.4, 3.0, 0.08)
    crate(1.9, 1.0, 0, 2.9, 2.9, 2.6, -0.16)
    crate(-1.4, 0.7, 3.0, 2.6, 2.6, 2.3, -0.22)
    k.lathe([(0.85, 0), (1.1, 0.8), (1.15, 1.4), (1.1, 2.0), (0.85, 2.8), (0.7, 2.8), (0.7, 2.6), (0, 2.6)], 12, "oak_v", at=(2.6, -1.7, 0))
    for z, r in ((0.55, 1.06), (2.2, 1.08)):
        k.lathe([(r, 0), (r + 0.09, 0.1), (r + 0.09, 0.24), (r, 0.34)], 12, "metal", at=(2.6, -1.7, z), caps=False)
    for i in range(3):                                       # coil of rope
        k.tube([polar(TAU * j / 12, 0.85 - 0.05 * i, 0.16 + 0.27 * i) + V(-0.6, -2.0, 0) for j in range(12)], 0.16, "rope", 5, closed=True)
    k.lathe([(0.55, -1.2), (0.62, 0), (0.55, 1.2)], 9, "blanket", M=Matrix.Translation((1.9, 0.9, 3.15)) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Rotation(0.2, 4, "X"))
    k.lathe([(0.1, -1.1), (0.24, -1.0), (0.24, 1.0), (0.1, 1.1)], 7, "paint_white", M=Matrix.Translation((-1.3, 0.2, 5.5)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.lathe([(1.35, 0), (1.3, 0.1), (0.72, 0.2), (0.6, 0.8), (0, 0.95)], 12, "burlap", at=(-1.6, 1.3, 5.3))      # sun hat
    leafrose(s, (-3.8, -0.8, 0.05), "monstera", 5, 2.0, 1.9, 0.9, 0.5, False)


def hammock(s):
    k = s.k
    for e in (-1, 1):
        k.tube(sm([V(e * 6.0, 0, 0), V(e * 6.2, 0, 3), V(e * 6.5, 0.1, 6), V(e * 6.3, 0, 8.2)]), [0.72 - 0.022 * i for i in range(10)], "palmlog", 9)
        for i in range(6):
            z = 0.9 + 1.25 * i
            k.lathe([(0.70 - 0.03 * i, 0), (0.80 - 0.03 * i, 0.14), (0.68 - 0.03 * i, 0.24)], 9, "wicker", at=(e * (6.05 + 0.4 * math.sin(z / 8 * 2.2)), 0, z), caps=False)
        lash(k, (e * 6.42, 0, 5.2), (0, 0, 1), 0.72, 0.7)
        leafrose(s, (e * 6.3, 0, 8.1), "palm", 6, 4.0, 1.9, 0.5, 0.6)
    n, rows, low = 12, [], []
    for i in range(n + 1):
        t = i / n
        x = -4.3 + 8.6 * t
        w = 1.75 * math.sin(math.pi * (0.10 + 0.80 * t)) ** 0.7
        z = 2.35 + 2.0 * (2 * t - 1) ** 2
        row = [V(x, w * q, z + 0.55 * w * q * q) for q in (-1, -0.5, 0, 0.5, 1)]
        rows.append(row)
        low.append([p - UP * 0.13 for p in row])
    k.loft([t + list(reversed(b)) for t, b in zip(rows, low)], "hammock")
    for e in (-1, 1):
        for q in (-1, -0.4, 0.4, 1):
            end = rows[-1 if e > 0 else 0]
            k.tube([V(e * 4.25, end[4].y * q, end[2].z + 0.3 * abs(q)), V(e * 6.0, 0, 5.2)], 0.06, "rope", 4)
    k.box((1.5, 1.7, 0.5), (0, 0, 0), "blanket", 0.2, M=Matrix.Translation((-2.4, 0, 3.05)) @ Matrix.Rotation(0.4, 4, "Y"))


def stilthut(s):
    """Palm Thicket's landmark: a thatched hut on stilts."""
    k, rng = s.k, s.rng
    F0 = 8.0
    for x in (-6.4, 0, 6.4):
        for y in (-5.6, 1.2, 6.4):
            if x == 0 and y < 6:
                continue
            k.tube([(x * 1.12, y * 1.1, 0), (x, y, F0)], [0.6, 0.5], "palmlog", 8)
            lash(k, (x * 1.01, y * 1.01, F0 - 0.8), (0, 0, 1), 0.68, 0.6)
    for a, b in (((-7.1, -6.1), (-6.4, 6.4)), ((7.1, -6.1), (6.4, 6.4))):
        cane(k, (a[0], a[1], 1.2), (b[0], b[1], F0 - 0.6), 0.24, "cane_dry", 2.4, 6)
    for y in (-6.2, 0, 6.6):
        k.beam((-8.4, y, F0 - 0.25), (8.4, y, F0 - 0.25), 0.6, 0.5, (0, 0, 1), "timber", 0.06)
    for i in range(17):
        k.box((0.96, 15.0 + rng.uniform(-0.4, 0.4), 0.36), (-8 + i, 0, F0 + 0.15), "deck", 0.05)
    # the room: bamboo walls round the back two thirds of the deck
    R0 = F0 + 0.3
    x0, x1, y0, y1, h = -5.8, 5.8, -2.2, 6.0, 6.4
    def wall(a, b, skip=None):
        a, b = Vector(a), Vector(b)
        n = max(2, round((b - a).length / 0.78))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            lo, hi = 0.0, h
            if skip and skip[0] < i / n < skip[1]:
                if skip[2] == 0:
                    lo = skip[3]
                else:                                        # window
                    cane(k, p + UP * R0, p + UP * (R0 + skip[2]), 0.38, "cane", 2.2, 6, joints=False)
                    lo = skip[3]
            cane(k, p + UP * (R0 + lo), p + UP * (R0 + hi), 0.38, "cane" if i % 3 else "cane_dry", 2.2, 6, joints=i % 2 == 0)
        d = (b - a).normalized()
        nrm = V(d.y, -d.x, 0)
        for z in (1.0, 5.9):
            cane(k, a + nrm * 0.5 + UP * (R0 + z), b + nrm * 0.5 + UP * (R0 + z), 0.2, "cane_dry", 3, 6) if not skip or z > 5 else None
    wall((x0, y0, 0), (x1, y0, 0), (0.36, 0.64, 0, 5.2))
    wall((x0, y1, 0), (x0, y0, 0), (0.36, 0.66, 2.2, 4.6))
    wall((x1, y0, 0), (x1, y1, 0), (0.36, 0.66, 2.2, 4.6))
    wall((x1, y1, 0), (x0, y1, 0))
    k.box((11.0, 7.6, 6.2), (0, 2.0, R0 + 3.1), "dark", 0.02)
    k.box((3.0, 0.3, 5.1), (0, -2.0, R0 + 2.5), "blanket", 0.05)
    # roof: two layers of palm thatch, hipped, with a tuft on top
    def hip(cx, cy, w, d, z0, z1, top, key="palmroof", th=0.5):
        a = [V(cx - w, cy - d, z0), V(cx + w, cy - d, z0), V(cx + w, cy + d, z0), V(cx - w, cy + d, z0)]
        q = [V(cx - w * top, cy - d * top, z1), V(cx + w * top, cy - d * top, z1), V(cx + w * top, cy + d * top, z1), V(cx - w * top, cy + d * top, z1)]
        k.loft([[p - UP * th for p in a], a, q], key, bevel=0.12)
    hip(0, 0.4, 9.9, 9.0, R0 + 6.0, R0 + 10.6, 0.52)
    hip(0, 0.4, 6.6, 6.0, R0 + 9.3, R0 + 14.2, 0.10)
    for i in range(44):                                      # ragged palm eaves
        t = i / 44 * 4
        e, f = int(t), t % 1 * 2 - 1
        x, y = ((f * 9.7, -8.7), (9.8, f * 8.7 + 0.4), (-f * 9.7, 9.3), (-9.8, -f * 8.7 + 0.4))[e]
        out = ((0, -1), (1, 0), (0, 1), (-1, 0))[e]
        d = V(out[0], out[1], 0)
        p = V(x, y, R0 + 6.0)
        s.g.ribbon([p - d * 1.2 + UP * 0.8, p + d * 0.4, p + d * 0.9 - UP * 1.6], 2.4, "palm", V(-d.y, d.x, 0), lambda q, d=d: (UP * 0.7 + d * 0.6).normalized(), flip=True)
    leafrose(s, (0, 0.4, R0 + 13.8), "palm", 8, 4.0, 2.0, 0.6, 0.7)
    # railing and posts of the porch
    for x in (-8.0, 8.0):
        cane(k, (x, -7.0, F0), (x, -7.0, R0 + 6.2), 0.32, "cane", 2, 7)
        cane(k, (x, -7.0, R0 + 2.7), (x, -2.4, R0 + 2.7), 0.2, "cane_dry", 2, 6)
    for a, b in ((-8.0, -2.0), (2.0, 8.0)):
        for z in (1.4, 2.7):
            cane(k, (a, -7.0, R0 + z), (b, -7.0, R0 + z), 0.2, "cane_dry", 2, 6)
        c = a if a > 0 else b
        cane(k, (c, -7.0, F0), (c, -7.0, R0 + 3.1), 0.26, "cane", 1.6, 6)
    for x in (-1.3, 1.3):                                      # ladder
        cane(k, (x, -10.4, 0), (x, -7.4, R0 + 1.8), 0.22, "cane", 2, 6)
    for i in range(7):
        t = (i + 0.7) / 8.6
        cane(k, (-1.6, -10.4 + 3.0 * t, (R0 + 1.8) * t), (1.6, -10.4 + 3.0 * t, (R0 + 1.8) * t), 0.17, "cane_dry", 9, 6, joints=False)
    leafrose(s, (-6.8, -8.6, 0.05), "banana", 7, 6.2, 2.7, 1.4)
    leafrose(s, (6.4, -8.6, 0.05), "bigleaf", 6, 3.8, 3.2, 1.0)
    s.weight = 0.8


# ===========================================================================
# Zone 5: Lost Lagoon
# ===========================================================================

def ropebridge(s):
    """Hangs between two stone landings; walk along X."""
    k, rng = s.k, s.rng
    z = lambda x: 1.9 + 0.75 * (x / 6.2) ** 2
    for e in (-1, 1):
        k.box((3.0, 6.0, 1.3), (e * 8.6, 0, 0.65), "temple", 0.2)
        k.box((2.2, 5.4, 1.2), (e * 7.6, 0, 1.95), "temple_warm", 0.2)
        for y in (-2.5, 2.5):
            k.tube([(e * 6.9, y, 0), (e * 7.1, y * 1.04, 5.9)], [0.42, 0.34], "palmlog", 8)
            lash(k, (e * 7.05, y * 1.03, 4.9), (0, 0, 1), 0.52, 0.6)
    n = 15
    for i in range(n):
        x = -6.3 + 12.6 * i / (n - 1)
        a = math.atan(2 * 0.75 * x / 6.2 ** 2)
        k.box((0.72, 4.5 + rng.uniform(-0.2, 0.2), 0.22), (0, 0, 0), "deck", 0.04, M=Matrix.Translation((x, rng.uniform(-0.06, 0.06), z(x))) @ Matrix.Rotation(-a, 4, "Y") @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Z"))
    for y in (-2.3, 2.3):
        k.tube([(x, y * 0.86, z(x) - 0.16) for x in [-6.9 + 13.8 * i / 12 for i in range(13)]], 0.13, "rope", 6)
        hand = lambda x: 4.1 + 0.95 * (x / 6.9) ** 2
        k.tube([(x, y * 1.06, hand(x)) for x in [-6.9 + 13.8 * i / 12 for i in range(13)]], 0.17, "rope", 6)
        for i in range(8):
            x = -5.6 + 1.6 * i
            k.tube([(x - 0.35, y * 0.9, z(x)), (x, y * 1.05, hand(x)), (x + 0.35, y * 0.9, z(x))], 0.07, "rope", 4)
    for x, y in ((-3.4, -2.5), (2.0, -2.5), (4.4, 2.5)):
        s.hang(x, y, 4.3, 1.7, 1.5)
    fronds(s.g, (-9.4, -3.6, 0), 8, 2.8, 1.3, 1.3)
    fronds(s.g, (9.2, 3.6, 0), 8, 2.8, 1.3, 1.3)


def bambooraft(s):
    k = s.k
    for i in range(9):
        y = -3.0 + 0.75 * i
        o = 0.35 * math.sin(i * 2.3)
        cane(k, (-4.8 + o, y, 0.42), (4.8 + o, y, 0.42), 0.38, "cane" if i % 3 else "cane_dry", 2.3, 8)
    for x in (-3.4, 0, 3.4):
        cane(k, (x, -3.5, 0.95), (x, 3.5, 0.95), 0.24, "cane_dry", 2.2, 6)
        for i in range(5):
            y = -3.0 + 1.5 * i
            k.tube([(x - 0.34, y - 0.2, 0.98), (x, y, 1.24), (x + 0.34, y + 0.2, 0.98)], 0.1, "rope", 5)
    cane(k, (-1.0, -3.2, 1.3), (6.0, 2.2, 1.6), 0.15, "cane", 2.2, 6)
    k.lathe([(0.95, 0), (1.1, 0.8), (0.9, 1.3), (0.75, 1.3), (0.75, 0.4), (0, 0.4)], 11, "wicker", at=(-2.0, 1.4, 1.0))
    for i, d in enumerate((polar(0.4, 0.3), polar(2.6, 0.32), polar(4.6, 0.28))):
        k.lathe([(0, -0.42), (0.4, 0), (0, 0.42)], 7, "ruby" if i else "flag_b", at=(-2.0 + d.x, 1.4 + d.y, 2.2))


def mangroveroots(s):
    k, rng = s.k, s.rng
    for x0, y0, h, n in ((-1.8, 0.4, 5.2, 7), (3.0, -0.2, 4.0, 6)):
        c = V(x0, y0, h)
        k.tube([c - UP * 0.6, c + V(0.2, 0, 0.9)], [0.95, 0.7], "root", 8)
        for i in range(n):
            a = i * TAU / n + rng.uniform(-0.2, 0.2)
            r = rng.uniform(2.6, 3.9)
            k.tube(sm([c, c + polar(a, r * 0.42, -h * 0.05), c + polar(a + 0.1, r * 0.82, -h * 0.45), V(c.x, c.y, -0.1) + polar(a + 0.12, r)]), [0.62 - 0.035 * i2 for i2 in range(10)], "root", 6)
        s.g.puff((x0 + 0.2, y0, h + 1.2), (2.3, 2.1, 1.4), 2.6, 1.0)
    s.g.bake_puffs()
    for x, y, h in ((-5.2, -1.6, 1.5), (-4.2, -2.8, 1.0), (0.6, -2.8, 1.7), (1.4, -3.4, 1.0), (5.8, 2.0, 1.4), (-0.6, 3.0, 1.2)):
        k.tube([(x, y, 0), (x + 0.1, y, h)], [0.24, 0.08], "root", 6)       # breathing roots
    s.hang(-1.4, -1.6, 5.8, 3.0, 2.0)
    s.hang(3.2, -2.0, 4.8, 2.4, 1.9)


def vinearch(s):
    """Two leaning trunks bound together with lianas: 11 studs clear, 10 high."""
    k, rng = s.k, s.rng
    def Pt(t, y=0.0, q=0.0):
        a = math.pi * (1 - t)
        return V(math.cos(a) * (6.6 + q), y, 4.4 + math.sin(a) * (6.6 + q)) if 0 < t < 1 else V(math.cos(a) * (6.6 + q), y, 0)
    for e in (0, 1):
        pts = [V((1 if e else -1) * 7.3, 0, -0.1), V((1 if e else -1) * 6.8, 0, 2.4)] + [Pt((1 - t) if e else t, 0.35 * (1 if e else -1), 0) for t in (0.06, 0.2, 0.34, 0.48, 0.60)]
        P3 = sm(pts)
        k.tube(P3, [1.05 - 0.75 * i / (len(P3) - 1) for i in range(len(P3))], "root", 9)
        for i in range(5):
            a = i * TAU / 5
            c = V((1 if e else -1) * 7.2, 0, 0.9)
            k.tube([c, c + polar(a, 1.1, -0.45), c + polar(a, 2.0, -0.95)], [0.55, 0.36, 0.12], "root", 6)
    for ph, sg in ((0, 1), (2.1, 1), (4.0, -1)):
        k.tube([Pt(0.02 + 0.96 * i / 32, math.cos(ph + sg * i * 0.55) * 1.15, math.sin(ph + sg * i * 0.55) * 0.9 + 0.2) for i in range(33)], 0.19, "vine", 5)
    can = T.Canopy(V(0, 0, 4), V(8, 3, 8))
    for i in range(34):
        t = 0.14 + 0.72 * (i + 0.5) / 34
        a = rng.uniform(0, math.pi)
        c = Pt(t, math.cos(a) * 1.5, 0.9 * math.sin(a) + 0.5)
        s.g.card(c, (can.normal(c) + V(0, math.cos(a), 0)).normalized(), 2.6 * rng.uniform(0.8, 1.1), "ivy" if i % 3 else "puff_l", can, double=True)
    for x, L in ((-4.8, 3.2), (-2.4, 1.8), (0.4, 1.4), (2.8, 2.0), (4.9, 3.4)):
        s.hang(x, -1.0, 4.4 + math.sqrt(max(0, 6.3 ** 2 - x * x)), L, 1.9)
    for i, t in enumerate((0.2, 0.33, 0.46, 0.6, 0.74, 0.84)):    # blossoms
        c = Pt(t, -1.6, 0.9)
        for j in range(5):
            d = V(math.cos(j * TAU / 5), 0, math.sin(j * TAU / 5))
            sd = V(-d.z, 0, d.x) * 0.3
            k.loft([[c, c + V(0, -0.1, 0), c + V(0, 0.08, 0)], [c + d * 0.55 - sd + V(0, -0.2, 0), c + d * 0.5 + V(0, -0.34, 0), c + d * 0.55 + sd + V(0, -0.2, 0)], [c + d * 0.95 + V(0, -0.1, 0), c + d * 0.95 + V(0, -0.14, 0), c + d * 0.96 + V(0.01, -0.1, 0)]],
                   "lotus" if i % 2 else "flag_b")
        k.lathe([(0.2, 0), (0, 0.3)], 6, "flag_b" if i % 2 else "ruby", M=Matrix.Translation(c + V(0, -0.1, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for e in (-1, 1):
        fronds(s.g, (e * 8.2, -1.6, 0), 7, 2.7, 1.3, 1.3)


def dugoutcanoe(s):
    k = s.k
    xs = [(-6.4, 0.10, 1.2), (-5.2, 0.55, 0.55), (-2.8, 0.95, 0.25), (0, 1.0, 0.2), (2.8, 0.95, 0.25), (5.2, 0.55, 0.55), (6.4, 0.10, 1.2)]

    def sec(x, w, z0, q=1.0, lift=0.0):
        top, Wd = 1.75 + 0.024 * x * x, 1.35 * w * q
        return [V(x, -Wd, top), V(x, -Wd * 0.94, (top + z0 + lift) / 2), V(x, -Wd * 0.45, z0 + lift), V(x, Wd * 0.45, z0 + lift), V(x, Wd * 0.94, (top + z0 + lift) / 2), V(x, Wd, top)]
    out, inn = [sec(*q) for q in xs], [sec(x * 0.93, w, z, 0.80, 0.28) for x, w, z in xs]
    k.loft([o + list(reversed(i)) for o, i in zip(out, inn)], "palmlog")
    for e in (-1, 1):
        k.tube([(x, e * 1.35 * w, 1.78 + 0.024 * x * x) for x, w, _ in xs], 0.12, "blanket", 6)
        k.lathe([(0.34, 0), (0.44, 0.5), (0.2, 0.9), (0, 0.95)], 8, "jade", at=(e * 6.35, 0, 2.7))
    for x in (-2.6, 2.4):
        k.box((0.9, 2.3, 0.16), (x, 0, 1.35), "oak", 0.04)
        cane(k, (x, -0.8, 1.95), (x, 3.4, 1.35), 0.14, "cane_dry", 2, 6)
    cane(k, (-4.4, 3.4, 0.6), (4.4, 3.4, 0.6), 0.34, "cane", 2.4, 8)              # outrigger
    for x in (-2.6, 2.4):
        k.tube([(x, 3.4, 1.4), (x, 3.4, 0.6)], 0.12, "rope", 5)
    k.tube([(-3.4, 0.2, 1.7), (1.8, -0.5, 2.0)], 0.1, "oak", 6)
    k.box((1.7, 0.62, 0.12), (0, 0, 0), "oak", 0.05, M=Matrix.Translation((2.6, -0.6, 2.05)) @ Matrix.Rotation(-0.13, 4, "Z"))
    for x in (-3.4, 3.4):
        k.box((0.5, 2.2, 0.42), (x, 0, 0.2), "timber", 0.06)


def bamboopipe(s):
    """Spring water runs down split bamboo into a stone bowl."""
    k, rng = s.k, s.rng
    w = s.part("Water")
    for x, h in ((-3.6, 6.6), (0.2, 4.9)):
        for e in (-1, 1):
            cane(k, (x, e * 1.0, 0), (x, -e * 0.45, h + 0.5), 0.2, "cane_dry", 1.8, 6)
        lash(k, (x, 0, h - 0.55), (0, 0, 1), 0.36, 0.5)

    def trough(a, b, r):
        a, b = Vector(a), Vector(b)
        n = 7
        rows = []
        for c in (a, b):
            o = [c + V(0, -math.cos(math.pi * i / n) * r, -math.sin(math.pi * i / n) * r) for i in range(n + 1)]
            q = [c + V(0, math.cos(math.pi * i / n) * r * 0.78, -math.sin(math.pi * i / n) * r * 0.78) for i in range(n + 1)]
            rows.append(o + q)
        k.loft(rows, "cane")
        d = UP * r * 0.32
        s0 = V(0, r * 0.7, 0)
        w.loft([[a - s0 - d, a + s0 - d, a + s0 - d - UP * 0.05, a - s0 - d - UP * 0.05], [b - s0 - d, b + s0 - d, b + s0 - d - UP * 0.05, b - s0 - d - UP * 0.05]], "lagoon")
    trough((-4.6, 0, 7.0), (0.6, 0, 5.3), 0.52)
    trough((-0.2, 0, 4.55), (2.0, 0, 3.7), 0.48)
    for x, z0, z1, r in ((0.75, 5.1, 4.4, 0.26), (2.15, 3.5, 1.2, 0.26)):
        w.tube([(x - 0.1, 0, z0), (x + 0.12, 0, (z0 + z1) / 2), (x + 0.15, 0, z1)], [r * 0.8, r, r * 1.15], "falls", 7)
    k.lathe([(1.7, 0), (2.0, 0.6), (2.1, 1.5), (1.65, 1.5), (1.6, 0.9), (0, 0.9)], 12, "temple", at=(2.4, 0, 0))
    w.lathe([(1.66, 1.2), (0, 1.22)], 12, "lagoon", at=(2.4, 0, 0), caps=False)
    w.lathe([(0.6, 0), (0.4, 0.22), (0, 0.3)], 8, "foam", at=(2.3, 0, 1.15))
    for x, y, r in ((4.2, -1.4, 1.2), (0.6, -1.8, 1.0), (3.6, 1.9, 1.3), (-3.6, -1.4, 0.9)):
        s.rock((r * 1.3, r, r * 0.8), (x, y, 0), "jrock")
    fronds(s.g, (-1.6, 1.2, 0), 8, 2.9, 1.4, 1.4)
    fronds(s.g, (4.4, 0.8, 0), 7, 2.2, 1.0, 1.3)
    leafrose(s, (-3.6, 0.9, 0.05), "bigleaf", 5, 2.6, 2.2, 1.1)


def lagoon(s):
    """Turquoise water in a sandy bowl, with lily pads big enough to sit on."""
    k, rng = s.k, s.rng
    n = 40
    R = lambda a: 1 + 0.09 * math.sin(2 * a + 2.2) + 0.08 * math.sin(3 * a + 0.4)
    ring = lambda q, z: [V(math.cos(TAU * i / n) * 15.6 * R(TAU * i / n) * q, math.sin(TAU * i / n) * 11.2 * R(TAU * i / n) * q, z) for i in range(n)]
    k.loft([ring(1.10, 0), ring(1.04, 0.42), ring(0.97, 0.66), ring(0.90, 0.3), ring(0.89, 0.05)], "sand", caps=False)
    s.part("Water").loft([ring(0.94, 0.42), ring(0.6, 0.44), ring(0.05, 0.45)], "lagoon")
    for i in range(17):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / 17
        if 4.2 < a < 5.3 or 0.7 < a < 1.2:                     # the beach
            continue
        r = rng.uniform(1.4, 3.2)
        s.rock((r * 1.3, r, r * 0.66), (math.cos(a) * 15.6 * R(a) * 1.02, math.sin(a) * 11.2 * R(a) * 1.02, 0.1), "jrock", yaw=a)
    for x, y, r in ((-6.6, 2.4, 2.7), (-3.0, 4.8, 1.9), (-8.6, -1.6, 1.8), (6.2, 3.2, 2.6), (8.8, -0.8, 1.9), (2.8, -3.0, 2.2)):
        m = 16                                              # giant pads with upturned rims
        rg = lambda q, z: [V(x + math.cos(TAU * i / m) * r * q, y + math.sin(TAU * i / m) * r * q, z) for i in range(m)]
        k.loft([rg(0.9, 0.44), rg(1.0, 0.56), rg(1.04, 0.95)], "padrim", caps=False)
        k.loft([rg(1.04, 0.95), rg(0.97, 0.95), rg(0.94, 0.60), rg(0.4, 0.57), rg(0.03, 0.57)], "bigpad", caps=False)
    for x, y, q in ((-4.6, 1.0, 1.3), (4.2, 5.0, 1.1), (5.6, -2.4, 1.2)):
        for r_i, (cnt, L, t) in enumerate(((8, 1.0, 0.4), (6, 0.8, 0.9), (4, 0.55, 2.0))):
            for i in range(cnt):
                d = polar(TAU * i / cnt + r_i * 0.4)
                c, sd = V(x, y, 0.62), V(-d.y, d.x, 0) * q * L * 0.27
                tip, mid = c + (d + UP * t).normalized() * q * L, c + (d + UP * t * 0.6).normalized() * q * L * 0.55
                k.loft([[c, c + UP * 0.03, c + UP * 0.02], [mid - sd, mid + UP * 0.07, mid + sd], [tip, tip + UP * 0.02, tip + V(0.01, 0, 0)]], "lotus")
        k.lathe([(0.24, 0), (0.18, 0.4), (0, 0.46)], 6, "flag_b", at=(x, y, 0.6))
    WT.upright(s.g, "grass", ((-13.2, 5.2, 4.8, 3.8, 3), (12.8, 6.0, 5.0, 3.8, 3), (14.6, -3.8, 4.0, 3.2, 3), (-14.0, -4.6, 3.8, 3.0, 3)))
    leafrose(s, (-11.6, 8.0, 0.3), "bigleaf", 7, 4.6, 3.8, 1.2)
    leafrose(s, (13.6, 2.6, 0.4), "monstera", 7, 4.0, 3.6, 1.1)
    fronds(s.g, (4.4, 11.4, 0.4), 9, 3.8, 1.8, 1.3)
    fronds(s.g, (-15.4, 0.4, 0.4), 8, 3.2, 1.5, 1.3)
    s.weight = 0.8


def fall(w, x0, x1, pts, n=6):
    """A sheet of falling water through (y, z) points."""
    rows = [[V(x0 + (x1 - x0) * i / n + 0.25 * math.sin(i * 2 + j), y - 0.5 * math.sin(math.pi * i / n) - 0.16 * (i % 2), z) for i in range(n + 1)] for j, (y, z) in enumerate(pts)]
    w.loft([r + [V(p.x, p.y + 0.5, p.z - 0.02) for p in reversed(r)] for r in rows], "falls")


def junglefalls(s):
    """Lost Lagoon's landmark: three falls off a green cliff into one pool."""
    k, rng = s.k, s.rng
    for x, y, a, b, c in ((-15.5, 2, 12, 13, 25), (15.5, 2, 12, 13, 22), (-6.8, 5.5, 9, 9, 32.5), (7.4, 5.5, 9, 9, 29), (0.4, 7.5, 13, 8, 30), (-18.6, -3, 6, 7, 11), (18.4, -3, 6.4, 7, 9.5),
                          (-9.8, -0.8, 8, 7, 15), (10.2, -0.6, 8.4, 7, 13.4)):
        s.rock((a, b, c), (x, y, 0), "jrock", bevel=0.07)
    s.rock((11, 6.4, 18.6), (0.2, 3.0, 0), "jrock", yaw=0.0)
    s.rock((8.4, 4.6, 8.6), (0.8, -0.6, 0), "jrock", yaw=0.0)
    w = s.part("Water")
    fall(w, -3.4, 3.6, ((6.4, 30.4), (3.6, 30.4), (1.9, 29.2), (1.2, 24), (0.8, 18.8)))
    fall(w, -3.8, 4.2, ((3.2, 19.1), (0, 19.0), (-1.2, 17.6), (-1.7, 13), (-2.0, 8.9)))
    fall(w, -3.6, 4.6, ((-0.6, 9.1), (-3.0, 9.0), (-3.9, 7.8), (-4.2, 4), (-4.3, 0.8)))
    for e, x, z0, z1 in ((-1, -10.8, 15.6, 0.7), (1, 11.0, 13.8, 0.7)):      # two thin side falls
        fall(w, x - 1.1, x + 1.1, ((0, z0), (-3.4, z0 - 0.1), (-4.4, z0 - 1.4), (-4.7, z0 * 0.5), (-4.8, z1)), 3)
    m = 28
    ring = lambda q, z: [V(math.cos(TAU * i / m) * 14.0 * q, -6.4 + math.sin(TAU * i / m) * 5.2 * q, z) for i in range(m)]
    w.loft([ring(1.0, 0.5), ring(0.5, 0.55), ring(0.05, 0.56)], "lagoon")
    for i in range(13):
        x = -11.6 + i * 1.93
        if abs(abs(x) - 7) < 1.4:
            continue
        w.lathe([(0.9 + 0.3 * (i % 3), 0), (0.6, 0.4 + 0.2 * (i % 2)), (0, 0.65 + 0.25 * (i % 2))], 8, "foam", at=(x, -5.0 - 0.4 * (i % 2), 0.45))
    for i in range(15):
        a = math.pi + math.pi * (i + 0.3) / 15
        r = rng.uniform(1.8, 3.2)
        s.rock((r * 1.3, r, r * 0.62), (math.cos(a) * 14.6, -6.4 + math.sin(a) * 5.4, 0), "jrock", yaw=a)
    for x, y, z, r in ((-15, -0.6, 24.2, 4.4), (15.4, -0.6, 21.4, 4.4), (-7.4, 2.2, 31.6, 4.2), (8.0, 2.4, 28.4, 4.2)):
        s.g.puff((x, y, z), (r * 1.5, r, r * 0.6), 4.2, 0.95)
    s.g.bake_puffs()
    for x, y, z, L in ((-17, -4.6, 23.4, 9), (-13.4, -4.8, 23.6, 6.5), (-6.8, 0.4, 31.4, 9), (6.4, 0.6, 28, 7), (9.4, 0.4, 28.2, 9.5), (13.8, -4.8, 20.8, 6), (17.4, -4.6, 20.4, 9)):
        s.hang(x, y, z, L, 3.2)
    leafrose(s, (-15.4, -5.4, 1.4), "banana", 7, 6.4, 2.8, 1.5)
    leafrose(s, (15.6, -5.6, 1.4), "bigleaf", 7, 5.0, 4.2, 1.1)
    leafrose(s, (6.4, -2.6, 13.0), "monstera", 7, 4.4, 4.0, 0.8)
    fronds(s.g, (-6.4, -3.6, 14.6), 8, 4.0, 1.9, 1.1)
    fronds(s.g, (7.6, -5.0, 0.6), 8, 3.4, 1.6, 1.3)
    s.weight = 0.6


# ===========================================================================
# Zone 6: Sunken Temple
# ===========================================================================

def rubble(s, spots, key="temple"):
    for x, y, r in spots:
        s.k.box((r * s.rng.uniform(1.1, 1.5), r, r * 0.8), (x, y, r * 0.36), key, min(0.22, r * 0.13), rz=s.rng.uniform(0, 3))


def stoneidol(s):
    """A squat guardian on a plinth, holding a jade disc."""
    k = s.k
    k.box((6.4, 5.4, 1.0), (0, 0, 0.5), "temple", 0.2)
    k.box((5.4, 4.6, 0.9), (0, 0, 1.4), "temple_warm", 0.16)
    for e in (-1, 1):
        k.box((1.9, 3.2, 1.6), (e * 1.25, -0.3, 2.6), "temple", 0.3)                  # feet
        k.box((1.2, 2.2, 3.4), (e * 2.35, -0.2, 5.0), "temple", 0.35)                   # arms
        k.box((1.4, 2.0, 1.1), (e * 1.3, -1.7, 4.4), "temple_warm", 0.3)
        k.box((0.9, 0.9, 1.5), (e * 2.35, -0.5, 9.0), "gold", 0.2)                      # ear plugs
        k.box((1.15, 0.5, 0.75), (e * 0.95, -1.95, 9.3), "dark", 0.12)
        k.box((0.55, 0.5, 0.5), (e * 0.95, -2.05, 9.25), "jade", 0.1)
    k.box((3.8, 3.0, 3.8), (0, 0, 5.1), "temple", 0.45)
    k.lathe([(1.15, 0), (1.15, 0.4), (0.8, 0.5), (0, 0.5)], 12, "jade", M=Matrix.Translation((0, -1.9, 5.2)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    k.box((4.4, 3.8, 3.8), (0, 0, 8.7), "temple_warm", 0.5)
    k.box((4.2, 0.8, 0.6), (0, -2.0, 10.1), "temple", 0.16)
    k.box((1.0, 0.9, 1.3), (0, -2.2, 8.7), "temple", 0.22)
    k.box((2.6, 0.6, 0.9), (0, -2.0, 7.5), "dark", 0.15)
    for x in (-0.8, 0, 0.8):
        k.box((0.5, 0.3, 0.42), (x, -2.28, 7.7), "paint_white", 0.06)
    for i, x in enumerate((-1.8, -0.9, 0, 0.9, 1.8)):              # crown of stone feathers
        h = 2.3 - 0.45 * abs(i - 2)
        k.box((0.8, 1.0, h), (x, 0.2, 10.6 + h / 2 - 0.2), "gold" if i % 2 == 0 else "temple", 0.18)
    rubble(s, ((-3.6, -2.4, 1.2), (3.8, -1.8, 0.9)))
    s.ivy((-2.2, 0.2, 3.6), (1.4, 1.8, 3.6), 13, 1.8, out=(-0.7, -0.6, 0))
    fronds(s.g, (3.2, -2.4, 0), 7, 2.2, 1.1, 1.3)


def snakestatue(s):
    k = s.k
    k.box((9.4, 7.6, 1.0), (0, 0, 0.5), "temple", 0.2)
    pts, rad = [], []
    for i in range(46):                                      # two and a half coils, then the neck
        t = i / 45
        a = 0.6 + t * 5.2 * math.pi
        r = 3.1 - 1.5 * t
        pts.append(V(math.cos(a) * r * 1.18, math.sin(a) * r * 0.92, 1.9 + 3.5 * t ** 1.15))
        rad.append(0.35 + 0.75 * min(1, t * 4))
    e = pts[-1]
    pts += [V(e.x * 0.6 + 0.2, e.y + 0.3, 6.3), V(0.2, 0.7, 7.5), V(0.1, 0.1, 8.8), V(0, -1.0, 9.5), V(0, -2.2, 9.3)]
    rad += [1.05, 0.98, 0.95, 1.0, 0.9]
    k.tube(pts, rad, "temple_dark", 9)
    k.box((2.7, 3.2, 1.3), (0, 0, 0), "temple_dark", 0.4, M=Matrix.Translation((0, -2.7, 9.3)) @ Matrix.Rotation(0.12, 4, "X"))
    k.box((2.2, 2.5, 0.6), (0, 0, 0), "temple_dark", 0.2, M=Matrix.Translation((0, -2.5, 8.3)) @ Matrix.Rotation(0.42, 4, "X"))
    for x in (-0.95, 0.95):
        k.box((0.55, 0.8, 0.6), (x, -3.0, 9.95), "gold", 0.16)
        k.lathe([(0, -0.95), (0.17, 0)], 6, "paint_white", at=(x * 0.8, -3.9, 8.85))
    k.tube([(0, -3.6, 8.5), (0, -4.6, 8.3), (0.4, -5.2, 8.1)], [0.14, 0.12, 0.05], "ruby", 5)
    k.tube([(0, -4.6, 8.3), (-0.4, -5.2, 8.1)], [0.12, 0.05], "ruby", 5)
    for i, a in enumerate((-0.9, -0.45, 0, 0.45, 0.9)):            # feathered hood
        d = V(math.sin(a), 0, math.cos(a))
        k.beam(V(0, -0.6, 9.4) + d * 0.7, V(0, 0.2, 9.4) + d * 2.5, 0.8, 0.35, (0, -1, 0), "jade" if i % 2 else "gold", 0.12)
    rubble(s, ((-4.4, -4.0, 1.3), (4.6, -3.6, 1.0)))
    s.ivy((3.2, -1.6, 1.4), (1.9, 1.7, 2.6), 10, 1.8, out=(0.5, -1, 0))
    fronds(s.g, (-4.6, 2.6, 0.2), 8, 2.8, 1.3, 1.3)


def templecolumn(s):
    k = s.k
    k.box((5.4, 5.4, 1.0), (0, 0, 0.5), "temple", 0.2)
    k.box((4.4, 4.4, 0.8), (0, 0, 1.4), "temple_warm", 0.16)
    z = 1.8
    for i, (w, h, key) in enumerate(((3.3, 2.6, "temple"), (3.7, 0.7, "gold"), (3.3, 3.2, "temple"), (3.6, 0.6, "jade"), (3.3, 2.6, "temple"))):
        k.box((w, w, h - 0.04), (0, 0, z + h / 2), key, 0.18, rz=0.03 * (i - 2))
        z += h
    for a in range(4):                                       # a mask on every side
        M = Matrix.Rotation(a * math.pi / 2, 4, "Z")
        for x in (-0.75, 0.75):
            k.box((0.7, 0.3, 0.6), (x, -1.72, 7.4), "dark", 0.08, M=M)
        k.box((2.5, 0.5, 0.4), (0, -1.78, 8.0), "temple_warm", 0.1, M=M)
        k.box((0.6, 0.6, 1.0), (0, -1.8, 6.8), "temple_warm", 0.12, M=M)
        k.box((1.6, 0.4, 0.4), (0, -1.75, 5.9), "temple_warm", 0.08, M=M)
        fret(k, 0, -1.75, 2.3, 0.42, "temple_warm", M=M)
    k.box((4.2, 4.2, 0.9), (0, 0, 0), "temple_warm", 0.18, M=Matrix.Translation((0.2, 0, z + 0.4)) @ Matrix.Rotation(0.05, 4, "Y"))
    s.rock((3.4, 3.0, 2.0), (-0.3, 0.2, z + 0.7), "temple", bevel=0.12)
    rubble(s, ((2.9, -2.6, 1.4), (-3.0, -2.2, 1.0)))
    s.ivy((0.9, -0.9, 6), (1.5, 1.5, 6.4), 22, 1.9, out=(0.6, -1, 0))
    s.hang(-1.0, -2.2, z + 0.4, 3.6, 1.7)


def templerubble(s):
    k = s.k
    rubble(s, ((-4.4, 0.8, 3.4), (0.4, 1.4, 3.0), (4.8, 0.4, 3.2), (-1.6, -2.0, 2.2), (2.8, -2.4, 1.6), (6.4, -2.0, 1.3), (-6.2, -2.0, 1.5)))
    k.box((3.2, 2.6, 2.4), (0, 0, 0), "temple_warm", 0.26, M=Matrix.Translation((-2.2, 0.8, 3.3)) @ Matrix.Rotation(0.3, 4, "Y") @ Matrix.Rotation(0.4, 4, "Z"))
    M = Matrix.Translation((2.8, -0.4, 2.7)) @ Matrix.Rotation(-0.42, 4, "X") @ Matrix.Rotation(0.3, 4, "Y")
    k.box((3.4, 1.2, 3.4), (0, 0, 0), "temple", 0.22, M=M)          # a fallen mask
    for x in (-0.8, 0.8):
        k.box((0.8, 0.4, 0.6), (x, -0.6, 0.5), "dark", 0.1, M=M)
    k.box((2.6, 0.4, 0.4), (0, -0.7, 1.1), "gold", 0.1, M=M)
    k.box((0.7, 0.6, 1.1), (0, -0.7, -0.1), "temple_warm", 0.12, M=M)
    k.box((1.7, 0.4, 0.5), (0, -0.65, -1.0), "jade", 0.1, M=M)
    s.ivy((-4.4, -0.2, 1.4), (2.2, 1.6, 2.4), 12, 1.9, out=(0, -1, 0))
    leafrose(s, (0.6, 0.6, 2.6), "monstera", 6, 2.7, 2.5, 1.0)
    fronds(s.g, (5.0, -1.6, 0.2), 8, 2.8, 1.3, 1.3)


def brazier(s):
    k = s.k
    k.box((3.4, 3.4, 0.6), (0, 0, 0.3), "temple", 0.14)
    k.box((2.4, 2.4, 1.7), (0, 0, 1.4), "temple_warm", 0.2)
    k.box((2.8, 2.8, 0.4), (0, 0, 2.4), "gold", 0.1)
    for a in range(4):
        fret(k, 0, -1.25, 0.85, 0.3, "jade", M=Matrix.Rotation(a * math.pi / 2, 4, "Z"))
    k.lathe([(0.8, 0), (1.5, 0.5), (1.95, 1.3), (1.65, 1.3), (1.2, 0.8), (0, 0.8)], 12, "temple_dark", at=(0, 0, 2.6))
    for i in range(7):
        s.rock((0.9, 0.8, 0.6), tuple(polar(i * TAU / 7, 0.8, 3.45)), "coals")
    torchfire(s.part("Glow"), (0, 0, 3.7), 1.15)
    s.ivy((-1.2, -0.8, 0.7), (0.9, 0.9, 1.4), 5, 1.2, out=(-0.6, -1, 0))


def stonehead(s):
    """A colossal head, sunk to its chin and tilted."""
    k = s.k
    M = Matrix.Translation((0, 0.6, -0.4)) @ Matrix.Rotation(-0.10, 4, "X") @ Matrix.Rotation(0.07, 4, "Y")
    k.box((9.6, 8.6, 11.0), (0, 0, 5.4), "temple", 1.5, seg=2, M=M)
    k.box((10.4, 9.4, 2.6), (0, 0, 10.4), "temple_warm", 0.9, seg=2, M=M)           # helmet
    k.box((7.0, 7.4, 1.6), (0, 0.2, 12.0), "temple", 0.6, M=M)
    k.lathe([(1.2, 0), (1.0, 0.5), (0, 0.6)], 10, "jade", M=M @ Matrix.Translation((0, -4.6, 10.5)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    k.box((2.8, 2.0, 3.0), (0, -4.5, 5.8), "temple", 0.7, seg=2, M=M)                 # nose
    k.box((5.4, 1.6, 1.0), (0, -4.3, 3.6), "temple_warm", 0.4, M=M)                    # lips
    k.box((4.8, 1.6, 1.0), (0, -4.2, 2.6), "temple_warm", 0.4, M=M)
    for e in (-1, 1):
        k.box((3.4, 1.2, 0.9), (e * 2.4, -4.3, 8.5), "temple_warm", 0.3, M=M @ Matrix.Translation((e * 2.4, 0, 8.5)) @ Matrix.Rotation(e * 0.1, 4, "Y") @ Matrix.Translation((-e * 2.4, 0, -8.5)))
        k.box((2.5, 0.7, 1.3), (e * 2.4, -4.15, 7.3), "dark", 0.3, M=M)
        k.box((1.9, 0.8, 0.75), (e * 2.4, -4.3, 7.15), "temple_warm", 0.25, M=M)
        k.box((1.3, 2.6, 4.2), (e * 5.0, -0.8, 6.2), "temple", 0.5, M=M)
        k.lathe([(0.9, -0.4), (0.9, 0.4)], 10, "gold", M=M @ Matrix.Translation((e * 5.5, -0.8, 3.7)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    rubble(s, ((-5.4, -4.2, 1.8), (5.2, -4.6, 1.4), (-4.0, -5.2, 0.9)))
    s.ivy((-3.4, -0.6, 10.6), (3.0, 3.6, 2.8), 15, 2.2, out=(-0.4, -0.6, 0.5))
    s.hang(-3.8, -4.9, 10.8, 5.6, 2.4)
    s.hang(3.7, -4.9, 11.0, 3.0, 2.2)
    leafrose(s, (1.0, 0.4, 12.4), "strap", 9, 2.8, 1.0, 0.9, 0.45)
    fronds(s.g, (5.0, -3.4, 0), 8, 3.0, 1.4, 1.3)
    s.weight = 0.9


def templewall(s):
    """14 long, repeats along X."""
    k = s.k
    blocks(s, -7, 7, 0, 0, 1.3, 3.6, "temple_warm", part=0)
    for i in range(3):
        a, b = -7 , 7
        blocks(s, a, b, 0, 1.3 + 1.7 * i, 3.0 + 1.7 * i, 2.6, bevel=0.16)
    blocks(s, -7, 7, 0, 6.4, 7.2, 3.3, "temple_warm", part=0, bevel=0.14)
    for x in (-4.67, 0, 4.67):
        fret(k, x, -1.45, 2.2, 0.85, "temple_warm")
    for i, x in enumerate((-5.9, -3.5, -1.2, 3.5, 5.9)):
        k.box((1.4, 2.2, 1.0), (x, 0, 7.65), "temple", 0.16, rz=0.04 * (i - 2))
    s.ivy((2.2, -0.6, 6.4), (2.4, 1.5, 2.0), 12, 1.9, out=(0, -1, 0.4))
    for x, L in ((1.2, 3.4), (3.4, 4.6), (-5.2, 2.4)):
        s.hang(x, -1.75, 7.2, L, 1.9)
    fronds(s.g, (-3.0, -2.0, 0), 7, 2.3, 1.1, 1.3)


def templearch(s):
    """A stepped gateway over the trail, 15 studs clear."""
    k, rng = s.k, s.rng
    D = 6.4
    for e in (-1, 1):
        k.box((7.6, D + 2.0, 1.6), (e * 12.0, 0, 0.8), "temple_warm", 0.25)
        for i in range(6):
            a, b = sorted((e * 8.6, e * 15.0))
            blocks(s, a, b, 0, 1.6 + 2.2 * i, 3.8 + 2.2 * i, D, wide=(2.6, 3.8))
        # serpent heads at the feet, looking out
        k.box((2.6, 3.4, 2.2), (e * 12.0, -5.0, 2.2), "temple", 0.45)
        k.box((2.2, 2.6, 0.7), (e * 12.0, -5.2, 0.7), "temple", 0.2)
        for x in (-0.8, 0.8):
            k.box((0.5, 0.7, 0.6), (e * 12.0 + x, -5.6, 3.3), "gold", 0.12)
            k.lathe([(0, -0.8), (0.18, 0)], 6, "paint_white", at=(e * 12.0 + x * 0.9, -6.4, 1.6))
        fret(k, e * 11.8, -3.5, 7.0, 1.05, "gold", flip=e)
        for i in range(3):                                   # corbels closing over the trail
            a, b = sorted((e * (8.2 - 1.9 * i), e * 15.0))
            blocks(s, a, b, 0, 14.8 + 1.7 * i, 16.5 + 1.7 * i, D, "temple_warm" if i % 2 else "temple", wide=(2.8, 4.2))
        for i, (x, z) in enumerate(((16.4, 0), (17.2, 0))):
            k.box((3.6, 5 - i * 1.4, 8.6 - 4.4 * i), (e * (x + i * 2.0), 0.3, (8.6 - 4.4 * i) / 2), "temple" if i else "temple_warm", 0.3)
    blocks(s, -14.6, 14.6, 0, 19.9, 22.0, D + 0.6, wide=(3.4, 5.0))
    k.box((30.4, D + 1.8, 0.9), (0, 0, 22.4), "gold", 0.2)
    blocks(s, -10.6, 10.6, 0, 22.8, 24.8, D - 1.4, wide=(3.0, 4.6))
    blocks(s, -6.0, 6.0, 0, 24.8, 26.6, D - 2.4, "temple_warm", wide=(2.8, 4.0))
    # a mask over the way through
    k.box((6.4, 1.6, 5.0), (0, -3.6, 20.6), "temple_warm", 0.5)
    for x in (-1.5, 1.5):
        k.box((1.6, 0.6, 1.0), (x, -4.4, 21.6), "dark", 0.18)
        k.box((0.8, 0.7, 0.7), (x, -4.5, 21.55), "jade", 0.14)
    k.box((1.3, 1.2, 2.0), (0, -4.6, 20.6), "temple", 0.3)
    k.box((3.8, 0.8, 0.8), (0, -4.4, 19.0), "ruby", 0.2)
    rubble(s, ((-17.0, -3.4, 2.0), (18.2, -3.0, 2.4), (14.8, -5.4, 1.3), (-15.6, 4.4, 1.8)))
    s.ivy((-13.4, -1.4, 9), (2.2, 3.0, 9.5), 26, 2.6, out=(-0.6, -1, 0))
    s.ivy((13.8, -1.4, 13), (2.4, 3.0, 7.5), 20, 2.6, out=(0.6, -1, 0.2))
    s.ivy((3.0, 0, 26.4), (5.4, 2.4, 1.6), 12, 2.8)
    for x, z, L in ((-7.0, 19.8, 5.0), (-4.2, 19.6, 2.8), (4.6, 19.6, 3.4), (7.2, 19.8, 5.8), (-11.6, 22, 5.6), (11.2, 22, 4.4)):
        s.hang(x, -4.2, z, L, 2.7)
    fronds(s.g, (-8.8 - 1.6, -5.4, 0), 8, 3.0, 1.5, 1.4)
    leafrose(s, (16.6, -3.6, 0.1), "bigleaf", 6, 3.8, 3.2, 1.1)
    s.weight = 0.66


def jungletemple(s):
    """The end of the valley: a stepped pyramid with a shrine on top, half taken back by the trees."""
    k, rng = s.k, s.rng
    cy = 3.0
    tiers = ((30.0, 14.0, 7.6), (24.4, 11.6, 7.2), (18.8, 9.2, 6.8), (13.2, 6.8, 6.4))
    z = 0.0
    fronts = []
    for t, (hw, hd, h) in enumerate(tiers):
        k.box((hw * 2 - 1.0, hd * 2 - 1.0, h * 0.9), (0, cy, z + h * 0.45), "temple", 0.3)   # ends inside the ledge: level with its top, the floor flickers
        for i in range(3):                                   # face it with blocks, front and sides
            q = h * 0.82 / 3
            blocks(s, -hw, hw, cy - hd + 0.6, z + q * i, z + q * (i + 1), 1.8, wide=(3.6, 6.2), bevel=0.24)
            for e in (-1, 1):
                y = cy - hd + 1.4
                while y < cy + hd - 0.6:
                    d = min(rng.uniform(3.6, 5.6), cy + hd - y)
                    k.box((1.8, d - 0.05, q - 0.04), (e * (hw - 0.6), y + d / 2, z + q * (i + 0.5)), "temple_warm" if rng.random() < 0.16 else "temple", 0.24)
                    y += d
        k.box((hw * 2 + 1.3, hd * 2 + 1.3, h * 0.18), (0, cy, z + h * 0.91), "temple_warm", 0.24)
        for e in (-1, 1):
            for x in ([10.2, 16.4, 22.6] if t == 0 else [9.8, 16.0] if t == 1 else [10.0] if t == 2 else []):
                fret(k, e * x, cy - hd - 0.35, z + 1.1, 1.05, "jade" if (int(x) + t) % 2 else "gold", flip=e)
        fronts.append((z, cy - hd))
        z += h
    top = z                                                  # 28
    # the stair, with side walls ending in serpent heads
    n = 23
    y0, y1 = cy - 17.0 - 5.2, cy - 6.4
    for i in range(n - 1):                                   # the top floor itself is the last step
        h = top * (i + 1) / n
        a = y0 + (y1 - y0) * i / n
        k.box((9.6, (y1 - a), top / n - 0.02), (0, (a + y1) / 2, h - top / n / 2), "temple_warm" if i % 5 == 4 else "temple", 0.1)
    for e in (-1, 1):
        k.prism([(y0 - 0.6, 0), (y0 - 0.6, 2.2), (y1, top + 0.9), (y1 + 0.5, top + 0.9), (y1 + 0.5, 0)], e * 6.1 - 1.1, e * 6.1 + 1.1, "temple_warm", axis="X", bevel=0.25)
        k.box((3.2, 4.2, 2.8), (e * 6.1, y0 - 2.2, 2.7), "temple", 0.55)
        k.box((2.7, 3.4, 0.9), (e * 6.1, y0 - 2.4, 0.8), "temple", 0.25)
        k.box((2.4, 3.0, 0.7), (e * 6.1, y0 - 2.4, 1.35), "ruby", 0.1)
        for x in (-1.0, 1.0):
            k.box((0.6, 0.9, 0.8), (e * 6.1 + x, y0 - 2.9, 4.2), "gold", 0.14)
            k.lathe([(0, -1.0), (0.22, 0)], 6, "paint_white", at=(e * 6.1 + x * 0.95, y0 - 4.0, 2.0))
    # the shrine
    for e in (-1, 1):
        for x, w in ((8.0, 4.4), (3.6, 2.2)):
            k.box((w, 7.6, 6.6), (e * x, cy + 1.0, top + 3.3), "temple" if w > 3 else "temple_warm", 0.28)
        k.box((1.5, 0.5, 5.4), (e * 8.0, cy - 3.0, top + 3.1), "jade", 0.14)
    k.box((12, 4, 6.6), (0, cy + 3.0, top + 3.3), "dark", 0.05)
    k.box((22.4, 9.4, 2.2), (0, cy + 0.9, top + 7.6), "temple", 0.35)
    k.box((23.4, 10.2, 0.8), (0, cy + 0.9, top + 9.0), "gold", 0.2)
    k.box((16.0, 6.4, 1.8), (0, cy + 1.2, top + 10.2), "temple", 0.3)
    for i, (x, h) in enumerate(((-5.6, 3.0), (-2.8, 4.2), (0, 5.2), (2.8, 4.2), (5.6, 2.4))):       # roof comb
        k.box((2.5, 2.0, h), (x, cy + 1.4, top + 11.0 + h / 2), "temple_warm" if i % 2 else "temple", 0.3)
    k.box((5.0, 1.0, 3.2), (0, cy - 4.1, top + 7.7), "temple_warm", 0.4)          # mask over the door
    for x in (-1.2, 1.2):
        k.box((1.2, 0.5, 0.8), (x, cy - 4.7, top + 8.3), "ruby", 0.14)
    k.box((2.6, 0.5, 0.5), (0, cy - 4.7, top + 6.9), "gold", 0.1)
    g = s.part("Glow")
    for e in (-1, 1):                                        # fire bowls either side of the shrine
        k.lathe([(0.9, 0), (0.7, 1.2), (1.5, 2.2), (1.2, 2.2), (0, 1.8)], 10, "gold", at=(e * 10.4, cy - 5.4, top))
        torchfire(g, (e * 10.4, cy - 5.4, top + 1.9), 1.0)
    # the jungle taking it back
    for pts, r in ((((13, 4, 21.4), (15.5, -4.6, 21.6), (17, -6.8, 16), (20.0, -8.6, 14.4), (21.4, -10.0, 8), (24.6, -11.4, 7.0), (26.4, -13.0, -0.1)), 1.5),
                   (((16, 5, 21.4), (19.6, -5.4, 17), (23.0, -7.0, 14.4), (25.4, -9.4, 9), (28.6, -10.8, 7.2), (31.0, -11.2, -0.1)), 1.2),
                   (((13, 4, 21.4), (13.6, -5.0, 21.4), (13.0, -7.2, 15), (12.4, -9.8, 14.2), (12.8, -11.4, 8), (13.6, -12.4, -0.1)), 1.0)):
        P3 = sm([V(*p) for p in pts])
        k.tube(P3, [r * (1.15 - 0.7 * i / (len(P3) - 1)) for i in range(len(P3))], "root", 8)
    k.tube(sm([V(15.5, 3.4, 20), V(16.4, 3.4, 26), V(15.4, 3.0, 32), V(17.2, 3.4, 37)]), [2.2 - 0.14 * i for i in range(10)], "root", 10)
    for p, q in (((21.6, 1.8, 38.2), 0.9), ((12.4, 5.6, 39.2), 0.8)):
        k.tube(sm([V(15.6, 3.0, 31), V((15.6 + p[0]) / 2, p[1], 35), V(*p)]), [q * (1 - 0.1 * i) for i in range(7)], "root", 7)
    for x, y, zz, r in ((17.2, 3.0, 40.6, 5.6), (23.0, 1.6, 38.6, 4.2), (12.0, 5.4, 40.4, 4.2), (-22.6, -4.0, 15.8, 3.0), (-28, -8, 8.4, 2.6)):
        s.g.puff((x, y, zz), (r * 1.25, r * 1.1, r * 0.72), 5.0, 0.9)
    s.g.bake_puffs()
    for x, y, zz, L in ((22.4, -1.6, 37, 9), (18.6, -2.6, 38.2, 12), (13.4, -0.2, 38, 7)):
        s.hang(x, y, zz, L, 3.2)
    for t, xs in ((0, ((-26, 5.0), (-19.6, 4.0), (-12.4, 5.4), (9.6, 4.2), (24, 5))), (1, ((-21.4, 5.2), (-14, 3.6), (18.8, 5))), (2, ((-16, 5), (-9.4, 3.6))), (3, ((-10.4, 4.2), (9.2, 3.6)))):
        z0, yf = fronts[t]
        for x, L in xs:
            s.hang(x, yf - 0.9, z0 + tiers[t][2] + 0.1, L, 3.4)
    s.ivy((-26.5, -10.6, 4), (3.4, 1.4, 4.6), 16, 3.2, out=(0, -1, 0))
    s.ivy((-18.6, -5.4, 14.8), (4.6, 2.0, 1.4), 12, 3.0)
    s.ivy((-7, cy, top + 11.4), (5, 3.4, 1.4), 10, 3.0)
    leafrose(s, (-13.4, -13.4, 0.1), "banana", 7, 7.4, 3.2, 1.5)
    leafrose(s, (18.2, -13.6, 0.1), "bigleaf", 7, 5.6, 4.6, 1.1)
    leafrose(s, (-11.4, -9.6, 14.9), "monstera", 7, 4.4, 4.0, 0.8)
    for x, y in ((-9.4, -14.0), (9.6, -14.2), (-24.6, -13.2), (23.0, -14.2)):
        fronds(s.g, (x, y, 0), 8, 4.0, 1.9, 1.3)
    rubble(s, ((-17.6, -13.6, 2.8), (-21.0, -14.6, 1.8), (10.8, -17.0, 2.0), (28.6, -13.0, 2.6)))
    s.weight = 0.42


ZONES = {
    "JungleRocks": dict(CaveMouth_C=cavemouth_c, CaveMouth_D=cavemouth_d, JungleGate=junglegate, JungleCliff_A=cliff_a, JungleCliff_B=cliff_b, JungleCliff_C=cliff_c,
                        JungleRock_A=rock_a, JungleRock_B=rock_b),
    "Jungle4": dict(BambooFence=bamboofence, TikiTorch=tikitorch, ExplorerTent=explorertent, VineLog=vinelog, BananaPile=bananapile, SupplyCrates=supplycrates,
                    Hammock=hammock, StiltHut=stilthut),
    "Jungle5": dict(RopeBridge=ropebridge, BambooRaft=bambooraft, MangroveRoots=mangroveroots, VineArch=vinearch, DugoutCanoe=dugoutcanoe, BambooPipe=bamboopipe,
                    Lagoon=lagoon, JungleFalls=junglefalls),
    "Jungle6": dict(StoneIdol=stoneidol, SnakeStatue=snakestatue, TempleColumn=templecolumn, TempleRubble=templerubble, Brazier=brazier, StoneHead=stonehead,
                    TempleWall=templewall, TempleArch=templearch, JungleTemple=jungletemple),
}
