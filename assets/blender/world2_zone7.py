"""World 2, zone 7: Bone Canyon. A grand canyon deep underground where giants of the past lie.

Warm ivory bones against dark warm basalt, pale dust, soft amber lantern light: awe, not horror.
Bones are smooth, with simple rounded ends. No holes, pores or rows of small round things (Alex has trypophobia).
The rules of world1_props.py hold: a builder gets a Site, the front faces -Y, 1 unit is 1 stud, the base is at z = 0.
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import buildings as B
import world1_savannah_props as SP
import world2_core_kit as CK

V, UP, TAU, FRONT = CK.V, CK.UP, CK.TAU, CK.FRONT
sm, sol, polar = CK.sm, CK.sol, CK.polar
T, R = Matrix.Translation, Matrix.Rotation

BONE, SHADE, ROCK, BARE, WARM, DUST = "core_bone", "core_bone_dark", "core_rock", "core_rock_bare", "core_rock_warm", "core_dust"
B.PAINTS.update({
    "bone_lid": sol((132, 100, 80), (164, 128, 100), 0.4),                        # the soft shade of a closed eye
    "bone_tip": sol((150, 112, 82), (200, 160, 118), 0.5),                        # horn and claw ends
    "bone_slab": ("sunrock", dict(c0=(150, 116, 96), c1=(214, 176, 142), band=(136, 102, 86), g0=(206, 172, 132), g1=(232, 202, 160), moss=1.9)),
    "bone_drip": ("sunrock", dict(c0=(84, 68, 72), c1=(150, 124, 118), band=(70, 56, 62), g0=(164, 134, 112), g1=(196, 164, 134), moss=1.9)),
    "bone_drip_warm": ("sunrock", dict(c0=(122, 92, 80), c1=(196, 156, 126), band=(108, 80, 74), g0=(206, 172, 132), g1=(232, 202, 160), moss=1.9)),
    "bone_canvas": ("planks", dict(c0=(222, 196, 148), c1=(246, 228, 188), w=2.6, mode="v", gap=(196, 164, 116), grain=0.4)),
    "bone_stripe": sol((186, 92, 62), (214, 122, 84), 0.4),
    "bone_wood": ("planks", dict(c0=(150, 104, 68), c1=(196, 146, 98), w=6.0, mode="v", gap=(110, 74, 50), grain=1.0)),
    "bone_wood_h": ("planks", dict(c0=(150, 104, 68), c1=(196, 146, 98), w=6.0, mode="h", gap=(110, 74, 50), grain=1.0)),
    "bone_glow": sol((255, 206, 134), (255, 222, 160), 0.3),
})
for _n in ("bone_drip", "bone_drip_warm"):
    B.FINISH[_n] = dict(edge_amt=0.0)                          # round shapes: no edge lines


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def curve(pts, n):
    """n + 1 evenly spaced points on a smooth curve through pts."""
    P = [V(p) for p in pts]
    if len(P) == 2:
        return [P[0].lerp(P[1], i / n) for i in range(n + 1)]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    d = []
    for i in range(1, len(P) - 2):
        a, b, c, e = P[i - 1:i + 3]
        for j in range(16):
            t = j / 16
            d.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3))
    d.append(P[-2])
    L = [0.0]
    for a, b in zip(d, d[1:]):
        L.append(L[-1] + (b - a).length)
    out, j = [], 0
    for i in range(n + 1):
        w = L[-1] * i / n
        while j < len(L) - 2 and L[j + 1] < w:
            j += 1
        out.append(d[j].lerp(d[j + 1], min(1, (w - L[j]) / max(1e-9, L[j + 1] - L[j]))))
    return out


def val(rs, t):
    """A value from a short list of radii, at t = 0..1."""
    if not isinstance(rs, (list, tuple)):
        return rs
    x = t * (len(rs) - 1)
    i = min(int(x), len(rs) - 2)
    q = x - i
    a, b, c, d = rs[max(i - 1, 0)], rs[i], rs[i + 1], rs[min(i + 2, len(rs) - 1)]
    return max(0.05, 0.5 * (2 * b + (c - a) * q + (2 * a - 5 * b + 4 * c - d) * q * q + (3 * b - a - 3 * c + d) * q ** 3))


def frames(P, side=None):
    """(position, direction, side, up) along P, turning as little as possible."""
    out, a = [], None
    n = len(P)
    for i, p in enumerate(P):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        if a is None:
            a = V(side) if side is not None else (d.cross(UP) if abs(d.z) < 0.95 else V(1, 0, 0))
        a = (a - d * a.dot(d)).normalized()
        out.append((p, d, a, a.cross(d)))
    return out


def limb(k, pts, rs, key=BONE, sides=10, n=8, flat=1.0, side=None, ends=(1, 1), M=None):
    """A smooth bone or tusk along a curve, with rounded ends. flat squeezes it across `side`."""
    P = curve(pts, n)
    F = frames(P, side)
    rings = []

    def ring(p, a, u, r):
        rings.append([p + (a * math.cos(TAU * i / sides) * flat + u * math.sin(TAU * i / sides)) * r for i in range(sides)])
    r0, r1 = val(rs, 0), val(rs, 1)
    if ends[0]:
        for q, h in ((0.30, 0.90), (0.66, 0.70), (0.91, 0.38)) if sides >= 12 else ((0.42, 0.82), (0.80, 0.52)):
            ring(F[0][0] - F[0][1] * h * r0 * ends[0], F[0][2], F[0][3], r0 * q)
    for i, (p, d, a, u) in enumerate(F):
        ring(p, a, u, val(rs, i / n))
    if ends[1]:
        for q, h in ((0.91, 0.38), (0.66, 0.70), (0.30, 0.90)) if sides >= 12 else ((0.80, 0.52), (0.42, 0.82)):
            ring(F[-1][0] + F[-1][1] * h * r1 * ends[1], F[-1][2], F[-1][3], r1 * q)
    if M is not None:
        rings = [[M @ p for p in r] for r in rings]
    k.loft(rings, key)
    return F


def egg(k, c, r, key=BONE, sides=12, rows=6, M=None):
    """A smooth ellipsoid."""
    prof = [(math.sin(math.pi * i / rows), -math.cos(math.pi * i / rows)) for i in range(rows + 1)]
    prof[0], prof[-1] = (0, -1), (0, 1)
    k.lathe(prof, sides, key, M=(M or Matrix.Identity(4)) @ T(c) @ Matrix.Diagonal((r[0], r[1], r[2], 1)))


def longbone(k, a, b, r, key=BONE, bend=(0, 0, 0), knob=1.55, sides=10, n=8, flat=1.0):
    """A plain long bone: slim in the middle, swelling smoothly to a rounded end."""
    a, b = V(a), V(b)
    limb(k, [a, (a + b) / 2 + V(bend), b], [r * knob, r * 1.2, r * 0.95, r, r * 1.25, r * knob], key, sides, n, flat)


def fused(build, voxel, tris, smooth=6, dents=()):
    """Overlapping shapes melted into one smooth mesh, like clay. dents: (centre, radius, depth vector), soft hollows."""
    t = B.Kit("tmp")
    build(t)
    bmesh.ops.recalc_face_normals(t.bm, faces=t.bm.faces[:])
    bmesh.ops.triangulate(t.bm, faces=t.bm.faces[:])

    def mods(me, *ms):
        o = bpy.data.objects.new("tmp", me)
        bpy.context.scene.collection.objects.link(o)
        for kind, kw in ms:
            m = o.modifiers.new(kind, kind)
            for a, v in kw.items():
                setattr(m, a, v)
        bpy.context.view_layer.update()
        out = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(o)
        return out
    me = bpy.data.meshes.new("tmp")
    t.bm.to_mesh(me)
    t.bm.free()
    me = mods(me, ("REMESH", dict(mode="VOXEL", voxel_size=voxel)), ("SMOOTH", dict(factor=0.5, iterations=smooth)))
    for v in me.vertices:
        for c, r, d in dents:
            q = (v.co - V(c)).length / r
            if q < 1:
                v.co += V(d) * (1 - q * q) ** 2
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    me = mods(me, ("DECIMATE", dict(ratio=min(1.0, tris / n))))
    return me


def put(k, me, M, key=BONE):
    old = {f: f.material_index for f in k.bm.faces}
    me = me.copy()
    me.transform(M)
    k.bm.from_mesh(me)
    i = k.mi(key)
    for f in k.bm.faces:
        f.material_index = old.get(f, i)
    bpy.data.meshes.remove(me)


def rock(s, size, at, key=ROCK, **kw):
    """s.rock, with its paint kept to its own faces (Blender reuses freed face slots after a bevel, so counting from the end can hit others)."""
    k = s.k
    old = {f: f.material_index for f in k.bm.faces}
    s.rock(size, at, key, **kw)
    i = k.mi(key)
    for f in k.bm.faces:
        f.material_index = old.get(f, i)


def block(s, x, y, w, d, z, h, yaw=0.0, key=ROCK, slope=0.04, flip=False):
    """One heavy slab: a box with its corners broken off unevenly, worn edges and a flat top."""
    rng, M = s.rng, T((x, y, z)) @ R(yaw, 4, "Z")
    u, pts = min(w, d), []
    side = {i: (w if abs(i) == 1 else d) / 2 * rng.uniform(0.94, 1.06) for i in (-1, 1, -2, 2)}
    for sx, sy, first in ((1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1)):
        c = u * rng.uniform(0.10, 0.42)
        X, Y = side[sx], side[2 * sy]                         # 45 degrees everywhere, and edges set in evenly, so that every face shades flat
        q = [(V(sx * X, sy * (Y - c), 0), V(sx, sy * 0.414, 0)), (V(sx * (X - c), sy * Y, 0), V(sx * 0.414, sy, 0))]
        pts += reversed(q) if first else q
    c = 0.06 if flip else min(0.28 * h, 0.06 * u)
    ring = lambda g, zz: [M @ (p - e * g + UP * (h - zz if flip else zz)) for p, e in pts]
    s.k.loft([ring(-slope * h, 0), ring(0, h - c), ring(c, h)], key)


def layers(s, x, y, w, d, h, n, yaw=0.0, taper=0.2, cap=0.0):
    """Canyon rock: n heavy layers of dark basalt with a thin warm seam under each, set a little further in. Flat on top.
    cap > 0 lays a loose boulder of that size on it."""
    rng, z = s.rng, 0.0
    seam = min(1.3, 0.2 * h / n)
    hs = [rng.uniform(0.72, 1.28) for _ in range(n)]
    f = (h - seam * (n - 1)) / sum(hs)
    for i in range(n):
        t, q = hs[i] * f, 1 - taper * i / max(1, n - 1)
        q *= rng.uniform(0.92, 1.08)
        ox, oy, a = rng.uniform(-0.07, 0.07) * w, rng.uniform(-0.07, 0.07) * d, yaw + rng.uniform(-0.2, 0.2)
        block(s, x + ox, y + oy, w * q, d * q, z, t, a)
        z += t
        if i < n - 1:
            block(s, x + ox * 0.6, y + oy * 0.6, w * q * 0.91, d * q * 0.91, z - 0.3, seam + 0.6, a, WARM, 0)
            z += seam
    if cap:
        rock(s, (cap * 1.3, cap, cap * 0.62), (x + 0.12 * w, y + 0.06 * d, h - 0.25))


def dust(s, x, y, rx, ry, h, key=DUST):
    """A low drift of pale dust. No underside, so that its rim melts into the floor."""
    a0 = s.rng.uniform(0, 6)
    m = 13
    ring = lambda q, z: [V(x + math.cos(TAU * i / m) * rx * q * (1 + 0.09 * math.sin(2 * TAU * i / m + a0)), y + math.sin(TAU * i / m) * ry * q * (1 + 0.09 * math.sin(3 * TAU * i / m + a0)), z) for i in range(m)]
    k = s.k
    last = k.loft([ring(1, 0), ring(0.72, h * 0.5), ring(0.4, h * 0.88)], key, caps=False)[-m:]
    tip = k.bm.verts.new((x, y, h))
    for i in range(m):
        k.bm.faces.new((last[i], last[(i + 1) % m], tip)).material_index = k.mi(key)


def band(k, pts, r, key, sides=12):
    """A snug band round a tusk between two places on its curve."""
    F = frames([pts[0].lerp(pts[1], q) for q in (0, 0.18, 0.5, 0.82, 1)], (0, 1, 0))
    rings = []
    for (p, d, a, u), q, i in zip(F, (0.92, 1.17, 1.22, 1.17, 0.92), range(5)):
        rr = (r[0] + (r[1] - r[0]) * i / 4) * q
        rings.append([p + (a * math.cos(TAU * j / sides) + u * math.sin(TAU * j / sides)) * rr for j in range(sides)])
    k.loft(rings, key)


def vertebra(k, F, r, L, fin, key=BONE, wing=0.0, lean=0.25, sides=10, fine=False):
    """One big back bone: a smooth drum, a rounded fin on top, and two short stubby arms if wing > 0."""
    p, d, a, u = F
    M = B.frame_matrix(p, a, u, d)                            # local z runs along the back, y is up
    k.lathe([(r * 0.66, -L * 0.5), (r * 0.97, -L * 0.38), (r * 0.84, 0), (r * 0.97, L * 0.38), (r * 0.66, L * 0.5)], sides, key, M=M)
    if fin > 0:
        m = 10 if fine else 8
        q = lambda y, z, w, ln: [M @ V(math.cos(TAU * i / m + math.pi / m) * w, y, z + math.sin(TAU * i / m + math.pi / m) * ln) for i in range(m)]
        z1 = -lean * fin
        rows = ((0, 0.42, 0.42), (0.30, 0.29, 0.33), (0.70, 0.25, 0.29), (0.90, 0.21, 0.24), (1.0, 0.11, 0.12)) if fine else ((0, 0.42, 0.42), (0.80, 0.27, 0.27), (1.0, 0.12, 0.13))
        k.loft([q(r * 0.55 + (fin + r * 0.45) * t, z1 * t * t, r * w, L * ln) for t, w, ln in rows], key)
    if wing > 0:
        for e in (-1, 1):
            limb(k, [M @ V(e * r * 0.6, r * 0.35, 0), M @ V(e * (r + wing), r * 0.55, -0.1 * L)], [r * 0.42, r * 0.34], key, 8, 1, ends=(0, 1))


def eyelid(k, me, M, c, w, turn, r=0.2):
    """A closed, sleeping eye on a skull: one soft line that smiles. turn: the side it faces, from the front."""
    out = V(math.sin(turn), -math.cos(turn), 0.12)
    a = V(math.cos(turn), math.sin(turn), 0)
    pts = [V(c) + a * w * x + UP * w * z for x, z in ((-1, 0.14), (-0.55, -0.16), (0.0, -0.28), (0.55, -0.16), (1, 0.14))]
    limb(k, [M @ p for p in cling(me, pts, out, r * 0.25)], [r * 0.6, r, r, r, r * 0.6], "bone_lid", 6, 8)


def lantern(k, g, x, y, z, u=1.0):
    """A brass lantern hanging from (x, y, z). About 2.4u high, the light alone goes in g."""
    at = lambda dz: (x, y, z + dz * u)
    k.tube([at(0.05), at(-0.5)], 0.07 * u, "metal", 6)
    k.lathe([(0.12 * u, 0.0), (0.24 * u, -0.12 * u), (0.80 * u, -0.52 * u), (0.80 * u, -0.66 * u), (0.3 * u, -0.66 * u)], 10, "brass", at=at(-0.4))
    k.lathe([(0.3 * u, 0.3 * u), (0.72 * u, 0.3 * u), (0.78 * u, 0.12 * u), (0.55 * u, 0.0), (0, 0)], 10, "brass", at=at(-2.7))
    for i in range(4):
        d = polar(TAU * (i + 0.5) / 4, 0.62 * u)
        k.tube([V(at(-2.45)) + d, V(at(-1.0)) + d], 0.065 * u, "brass", 6)
    g.lathe([(0.3 * u, 0), (0.50 * u, 0.12 * u), (0.54 * u, 0.7 * u), (0.42 * u, 1.3 * u), (0.3 * u, 1.36 * u)], 10, "bone_glow", at=at(-2.42))


def cling(me, pts, out, lift=0.0):
    """Points moved onto the surface of a mesh, coming from the side `out`."""
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    out, res = V(out).normalized(), []
    for p in pts:
        hit = tree.ray_cast(V(p) + out * 9, -out)[0]
        res.append((hit if hit else V(p)) + out * lift)
    return res


# ---------------------------------------------------------------------------
# The landmark
# ---------------------------------------------------------------------------

def longneck_skull(tris=1700):
    """A gentle long-necked dinosaur's skull, about 13 long. Snout towards -Y, neck joins at (0, 4.4, 0.6)."""
    def b(t):
        egg(t, (0, 2.0, 1.4), (3.3, 3.7, 3.1), sides=20, rows=12)          # brain case
        egg(t, (0, -1.4, 1.5), (2.5, 3.6, 2.5), sides=20, rows=12)         # high soft nose bridge
        egg(t, (0, -5.2, -0.1), (2.9, 3.5, 1.9), sides=20, rows=12)        # snout
        for e in (-1, 1):
            egg(t, (e * 1.9, -0.2, -0.3), (1.7, 3.6, 1.5), sides=16, rows=10)    # cheek
            limb(t, [(e * 1.2, -2.7, 2.6), (e * 2.55, -0.6, 2.9), (e * 2.9, 2.2, 2.5)], [0.4, 0.7, 0.5], sides=12)   # brow
            limb(t, [(e * 2.0, -5.0, -0.7), (e * 3.2, -1.0, -0.9), (e * 2.9, 2.6, 0.2)], [0.6, 0.75, 0.7], sides=12)   # cheek bone
    return fused(b, 0.22, tris, 10, [((e * 3.6, -0.7, 1.1), 2.2, (-e * 1.0, 0.15, 0)) for e in (-1, 1)])


def giant_skeleton(s):
    """A colossal long-necked dinosaur asleep along the canyon wall, its head laid on a rock."""
    k = s.k
    # ledges behind and under it
    layers(s, -27, 10.4, 22, 7.6, 11.0, 2, 0.05, 0.16)
    layers(s, -5, 11.0, 24, 6.4, 7.0, 2, -0.04, 0.1)
    layers(s, 20, 10.4, 23, 7.4, 14.0, 3, 0.03, 0.2)
    layers(s, 37.5, 9.4, 14, 8.0, 8.4, 2, -0.1, 0.1)
    layers(s, 34.6, -8.2, 15.5, 10.4, 12.4, 3, 0.12, 0.06)     # the pillow
    rock(s, (4.6, 4.2, 4.0), (42.4, -9.4, 0))
    for x, y, a, b, h in ((-7.4, -4.6, 9, 5.2, 1.7), (3, -5.0, 9, 5.4, 2.0), (12, 7, 9, 5, 1.6), (-6, 9, 10, 5, 1.8), (-33, -8.0, 9, 5.4, 1.3)):
        dust(s, x, y, a, b, h)
    # spine: from the tail's tip to the head
    tail = [(-22, -11.8, 0.9), (-30, -12.6, 1.0), (-37.6, -10.4, 1.7), (-40.6, -3.4, 3.4), (-37.0, 2.4, 7.6), (-28.0, 3.6, 13.8), (-17.0, 3.0, 20.6)]
    body = [(-17.0, 3.0, 20.6), (-8, 2.4, 24.4), (3, 2.0, 24.8), (13.0, 2.2, 22.4)]
    neck = [(13.0, 2.2, 22.4), (20.6, 3.0, 24.4), (27.0, 3.6, 31.4), (33.6, 3.4, 39.4), (41.0, 1.0, 40.6), (45.0, -3.4, 34.0), (43.8, -6.0, 25.0), (40.6, -6.8, 18.6)]
    for pts, n, r, L, fin, wing in ((tail, 11, (0.45, 0.8, 1.25, 1.8), 0.90, (0.0, 0.5, 1.3, 2.7), 0), (body, 6, (1.9, 2.1, 2.0), 0.90, (2.9, 3.6, 2.8), 0), (neck, 11, (1.9, 1.75, 1.55, 1.45), 0.88, (2.0, 1.5, 1.2, 0.8), 0)):
        P = curve(pts, n * 2)
        F = frames(P, side=(0, -1, 0) if pts is not tail else (0.3, 1, 0))
        step = (P[1] - P[0]).length * 2
        limb(k, pts, [val(r, i / 4) * 0.62 for i in range(5)], SHADE, 8, n + 4)
        for i in range(n):
            t = (i + 0.5) / n
            f = F[i * 2 + 1]
            if f[3].z < 0 and pts is tail:
                f = (f[0], f[1], -f[2], -f[3])
            vertebra(k, f, val(r, t), step * L, val(fin, t), lean=0.25 if pts is not neck else 0.1)
    # ribs: six pairs, thick and far apart
    for i in range(6):
        t = i / 5
        x = -10.8 + 4.8 * i
        c = min(curve(body, 40), key=lambda p: abs(p.x - x))
        w = (8.2, 10.4, 11.4, 11.2, 10.0, 8.0)[i]
        for e in (-1, 1):
            y = c.y
            limb(k, [(x, y + e * 1.0, c.z - 0.2), (x + 0.3, y + e * w * 0.62, c.z - 1.6), (x - 0.7, y + e * w, c.z * 0.58), (x - 2.6, y + e * w * 0.94, c.z * 0.26), (x - 5.0, y + e * w * 0.72, 0.2)],
                 [1.15, 1.2, 1.1, 0.95, 0.75], BONE, 10, 7, flat=0.8, side=(1, 0, 0), ends=(0, 0))
    # hips, shoulders and folded legs
    for e in (-1, 1):
        y = 2.6 + e * 3.2
        limb(k, [(-23.0, y, 18.6), (-17.6, y + e * 1.0, 20.4), (-12.4, y + e * 0.4, 20.0)], [1.3, 2.1, 1.3], BONE, 10, 6, flat=0.55, side=(0, 1, 0))
        hip, knee = V(-17.4, 2.6 + e * 5.4, 17.4), V(-7.6, 1.6 + e * 11.4, 9.2)
        ank = V(-20.6, 0.6 + e * 12.0, 2.4)
        if e < 0:
            longbone(k, hip, knee, 1.55, bend=(0, 0, 1.0))
            longbone(k, knee + V(-0.5, -0.4, -1.6), ank, 1.15, bend=(0, 0, -0.6))
            foot(k, ank + V(0.4, -0.2, -0.3), V(1, -0.32, 0), 1.0)
        else:
            longbone(k, hip, (-9.4, 11.0, 9.6), 1.5, n=5)
        sh, el, wr = V(15.6, 2.2 + e * 6.4, 18.4), V(9.6, 1.6 + e * 11.4, 5.4), V(20.4, 0.2 + e * 11.4, 1.9)
        limb(k, [(9.4, 2.2 + e * 4.4, 24.6), (13.0, 2.2 + e * 6.0, 21.6), (16.0, 2.2 + e * 6.4, 17.8)], [2.1, 1.35, 1.6], BONE, 10, 6, flat=0.5, side=(0, 1, 0.3))
        if e < 0:
            longbone(k, sh, el, 1.35, bend=(-0.8, 0, 0))
            longbone(k, el + V(0.6, -0.3, -1.2), wr, 1.05, bend=(0, 0, 0.6))
            foot(k, wr + V(0.2, 0, -0.2), V(1, -0.25, 0), 0.9)
        else:
            longbone(k, sh, (14.0, 11.0, 6.0), 1.3, n=5)
    # the head, asleep on its pillow and turned to the visitors
    M = T((36.4, -9.6, 15.8)) @ R(math.radians(-52), 4, "Z") @ R(math.radians(7), 4, "X") @ Matrix.Scale(1.08, 4)
    me = longneck_skull()
    put(k, me, M)
    limb(k, [M @ V(0, 4.6, 0.8), (39.8, -7.2, 17.8), (41.0, -6.6, 19.6)], [1.7, 1.4, 1.4], SHADE, 10, 3)
    egg(k, (0, -2.0, -1.5), (2.7, 5.2, 1.1), SHADE, 10, 4, M=M)      # closed: no gap behind the jaw
    for e in (-1, 1):
        limb(k, [M @ V(e * 2.7, 2.2, -1.4), M @ V(e * 2.7, -2.4, -2.0), M @ V(e * 1.9, -6.0, -1.95), M @ V(0, -7.3, -1.8)], [1.0, 0.95, 0.85, 0.8], BONE, 9, 8, ends=(1, 0))
        eyelid(k, me, M, (e * 3.0, -0.75, 1.05), 1.35, e * math.radians(76), 0.24)
    lantern(k, s.part("Glow"), 25.4, -11.6, 4.6, 1.7)          # someone left a light for it
    for kit in s.kits.values():                                # mirrored: it stands east of the trail, and its face is for those who come in
        for v in kit.bm.verts:
            v.co.x = -v.co.x
        bmesh.ops.reverse_faces(kit.bm, faces=kit.bm.faces[:])


def foot(k, p, d, u):
    """Three broad toes and rounded claws on the ground. d is the way it points."""
    d = V(d).normalized()
    a = math.atan2(d.y, d.x)
    for i in (-1, 0, 1):
        q = polar(a + i * 0.42, 1)
        b = V(p.x, p.y, max(0.9 * u, p.z))
        limb(k, [b, V(p.x, p.y, 0) + q * 2.6 * u + UP * 1.15 * u, V(p.x, p.y, 0) + q * 4.4 * u + UP * 0.7 * u], [1.1 * u, 0.85 * u, 0.7 * u], BONE, 8, 3)
        limb(k, [V(p.x, p.y, 0) + q * 4.4 * u + UP * 0.7 * u, V(p.x, p.y, 0) + q * 6.0 * u + UP * 0.35 * u], [0.62 * u, 0.3 * u], "bone_tip", 8, 1)


# ---------------------------------------------------------------------------
# Big bones
# ---------------------------------------------------------------------------

def ribarch(s):
    """Two pairs of enormous ribs meeting over the trail, still joined to a piece of the back."""
    k = s.k
    for y, h, lean in ((-4.2, 28.4, -0.5), (4.2, 29.6, 0.5)):
        for e in (-1, 1):
            limb(k, [(e * 0.8, y, h), (e * 8.0, y + lean * 0.4, h - 1.0), (e * 15.6, y + lean, h - 7.6), (e * 18.9, y + lean * 1.6, 12.6), (e * 17.6, y + lean * 2.4, 0.5)],
                 [1.9, 1.95, 1.8, 1.65, 1.5], BONE, 12, 14, flat=0.82, side=(0, 1, 0), ends=(0, 0))
    F = frames(curve([(0, -10.4, 27.4), (0, -4, 29.4), (0, 4, 30.6), (0, 11, 29.8)], 10), side=(1, 0, 0))
    limb(k, [f[0] for f in F[1:-1:2]], 1.5, SHADE, 10, 8)
    for i in range(5):
        vertebra(k, F[i * 2 + 1], (2.0, 2.5, 2.6, 2.4, 1.9)[i], 3.9, (2.2, 3.2, 3.6, 3.0, 2.0)[i], sides=12, fine=True)
    for e in (-1, 1):
        layers(s, e * 18.9, -4.6, 8.0, 7.2, 4.4 if e < 0 else 6.6, 2, e * 0.2, 0.12)
        layers(s, e * 19.4, 4.2, 8.6, 8.4, 7.6 if e < 0 else 4.6, 2, -e * 0.1, 0.16)
        rock(s, (3.8, 3.2, 2.0), (e * 23.4, -8.0, 0))


def ribcage(s):
    """A rib tunnel to run through, along the wall."""
    k = s.k
    F = frames(curve([(-11.4, 0.4, 12.0), (-5, 0, 15.0), (4, 0, 15.6), (11.4, 0.4, 13.0)], 12), side=(0, -1, 0))
    limb(k, [f[0] for f in F[1::2]], 0.95, SHADE, 8, 8)
    for i in range(6):
        vertebra(k, F[i * 2 + 1], (1.35, 1.6, 1.75, 1.75, 1.6, 1.3)[i], 3.6, (1.5, 2.2, 2.7, 2.7, 2.1, 1.4)[i], fine=0 < i < 5)
    for i in range(5):
        x = -8.8 + 4.4 * i
        c = min((f[0] for f in F), key=lambda p: abs(p.x - x))
        w, h = (7.0, 8.2, 8.7, 8.3, 7.2)[i], c.z
        for e in (-1, 1):
            if i == 3 and e < 0:                               # this one broke off long ago
                limb(k, [(x, -0.6, h), (x, -w * 0.62, h - 1.3), (x + 0.2, -w * 0.94, h * 0.66)], [0.95, 0.95, 0.8], BONE, 10, 6, ends=(0, 0.7))
                continue
            limb(k, [(x, e * 0.6, h), (x, e * w * 0.62, h - 1.3), (x + 0.2, e * w, h * 0.55), (x + 0.6, e * w * 0.90, 0.1)], [0.95, 1.0, 0.9, 0.75], BONE, 10, 7, ends=(0, 0))
    limb(k, [(2.6, -10.2, 0.6), (6.4, -11.0, 0.7), (9.8, -9.4, 0.65)], [0.65, 0.85, 0.75], BONE, 10, 6)
    rock(s, (4.0, 3.2, 2.2), (-8.6, -7.2, 0))
    rock(s, (4.0, 3.6, 3.2), (12.4, 9.0, 0))
    block(s, 0.4, 8.8, 5.4, 3.6, 0, 2.4, 0.15)
    block(s, 4.8, -8.0, 3.0, 2.6, 0, 1.3, -0.3)
    for i in (1, 2, 4):
        dust(s, -8.2 + 4.4 * i, -7.8, 1.9, 1.6, 0.7)


def horned_skull(tris=1050):
    def b(t):
        egg(t, (0, 0.2, 5.2), (3.7, 4.0, 3.4), sides=20, rows=12)           # head
        egg(t, (0, -3.4, 4.1), (2.5, 3.6, 2.6), sides=20, rows=12)          # nose
        limb(t, [(0, -4.6, 4.6), (0, -6.7, 3.6), (0, -7.2, 1.7)], [1.9, 1.5, 0.7], sides=16)      # beak
        for e in (-1, 1):
            egg(t, (e * 2.7, -0.2, 3.6), (1.7, 3.0, 1.7), sides=16, rows=10)     # cheek
            limb(t, [(e * 1.2, -2.2, 7.4), (e * 2.7, -1.6, 7.4), (e * 3.5, 0.6, 6.7)], [0.7, 1.0, 0.8], sides=12)     # brow
            limb(t, [(e * 3.4, 0.8, 3.0), (e * 4.6, 1.8, 2.4)], [1.1, 0.7], sides=12)
        limb(t, [(0, 1.0, 2.8), (0, -4.6, 1.5)], [2.5, 1.5], sides=16)      # jaw
    return fused(b, 0.24, tris, 9, [((e * 3.2, -2.6, 5.7), 1.9, (-e * 0.3, 0.28, 0)) for e in (-1, 1)])


def dragonskull(s):
    """A big friendly horned head, asleep and half sunk in the rock."""
    k = s.k
    M = R(0.06, 4, "Y") @ T((0, 0, 0.3)) @ R(-0.06, 4, "X")
    # the collar: a broad smooth shield with a softly waved edge
    n = 24
    def rim(q, y, wave=1.0):
        out = []
        for i in range(n):
            a = TAU * i / n
            r = q * (1 + 0.06 * wave * math.cos(6 * a + math.pi))
            out.append(M @ V(math.cos(a) * 7.0 * r, y + 1.6 + 0.6 * abs(math.cos(a)), 6.6 + math.sin(a) * 6.3 * r))
        return out
    k.loft([rim(0.5, 1.4, 0), rim(0.86, 1.5), rim(0.98, 1.1), rim(1.0, 0.6), rim(0.95, 0.2), rim(0.84, 0.25, 0.7), rim(0.5, -0.5, 0), rim(0.2, -0.9, 0)], BONE)
    me = horned_skull()
    put(k, me, M)
    limb(k, [M @ V(0, -5.7, 3.9), M @ V(0, -7.0, 3.1), M @ V(0, -7.4, 1.3)], [1.35, 1.45, 1.15, 0.55], SHADE, 14, 5)      # beak
    for e in (-1, 1):
        q = [M @ V(e * 2.3, -1.0, 7.6), M @ V(e * 3.6, -2.8, 9.8), M @ V(e * 4.6, -4.4, 11.8), M @ V(e * 4.9, -5.2, 14.2)]
        limb(k, q, [1.15, 0.95, 0.7, 0.34], BONE, 11, 8, ends=(0, 1))
        limb(k, [q[2].lerp(q[3], 0.58), q[3] + (q[3] - q[2]) * 0.06], [0.54, 0.37], "bone_tip", 11, 1, ends=(0.12, 1))
        limb(k, [q[0], q[0].lerp(q[1], 0.12)], [1.35, 1.35], BONE, 11, 1)
        eyelid(k, me, M, (e * 2.9, -2.4, 5.6), 1.15, e * math.radians(44), 0.24)
        limb(k, [M @ p for p in cling(me, [(e * 1.7, -5.4, 2.7), (e * 2.4, -3.6, 2.35), (e * 3.4, -1.8, 2.7), (e * 3.9, -0.6, 3.3)], (e, -0.5, 0), 0.03)], [0.13, 0.17, 0.17, 0.1], "bone_lid", 6, 6)      # smile
    limb(k, [M @ V(0, -5.2, 5.6), M @ V(0, -6.2, 7.0), M @ V(0, -6.5, 8.6)], [1.05, 0.75, 0.32], BONE, 10, 5, ends=(0, 1))
    layers(s, -6.6, 2.6, 8.0, 8.0, 5.0, 2, 0.2, 0.12)
    layers(s, 7.0, 3.0, 7.4, 8.6, 7.2, 2, -0.15, 0.16)
    block(s, 0.4, 5.4, 11, 5.4, 0, 9.0, 0.05)
    rock(s, (4.2, 3.6, 2.4), (-5.4, -4.2, 0))
    block(s, 5.8, -4.2, 3.8, 3.0, 0, 1.6, 0.3)
    dust(s, 0, -4.4, 7.4, 4.2, 1.0)


def tuskpair(s):
    """Two great tusks sweeping up out of the rock."""
    k = s.k
    for e, h, w in ((-1, 17.0, 7.6), (1, 14.6, 7.0)):
        P = [(e * 4.6, 1.4, 0.6), (e * w * 0.92, 0.4, 4.4), (e * w, -1.4, 9.6), (e * w * 0.72, -2.8, h * 0.86), (e * w * 0.36, -3.4, h)]
        rs = [1.9, 1.8, 1.5, 1.05, 0.38]
        limb(k, P, rs, BONE, 12, 14, ends=(0, 1))
        C = curve(P, 14)
        band(k, [C[5], C[6]], (val(rs, 5 / 14), val(rs, 6 / 14)), SHADE)
    layers(s, -5.0, 2.0, 7.4, 6.6, 4.0, 2, 0.2, 0.12)
    rock(s, (6.8, 6.4, 3.4), (5.0, 2.0, 0))
    rock(s, (4.6, 4.0, 2.2), (0.2, 0.8, 0))
    rock(s, (2.6, 2.2, 1.3), (-7.4, -1.8, 0))
    dust(s, 0.4, -2.8, 5.8, 2.6, 0.7)


def spineridge(s):
    """Five great back bones rising out of the ground and going under again."""
    k = s.k
    F = frames(curve([(-14.4, 0.8, 0.9), (-7.4, -0.4, 2.7), (0, -0.6, 3.8), (7.4, 0.2, 2.7), (14.4, 1.4, 0.9)], 10), side=(0, -1, 0))
    limb(k, [f[0] for f in F[::2]], 1.35, SHADE, 10, 8)
    for i in range(5):
        vertebra(k, F[i * 2 + 1], (1.9, 2.5, 2.8, 2.5, 1.8)[i], 5.5, (2.8, 4.6, 5.8, 4.8, 2.7)[i], lean=0.35, sides=12, fine=True)
    for x in (-8.6, 0.4, 9.0):
        dust(s, x, 0, 7.6, 4.8, 1.7)
    for x, y, a, b, c in ((-15.6, 1.2, 4.4, 4.6, 2.8), (15.8, 1.6, 4.8, 5.0, 3.2), (-4.4, -4.4, 3.4, 2.6, 1.6), (6.0, 4.6, 4.0, 3.0, 2.0)):
        rock(s, (a, b, c), (x, y, 0))


def giantleg(s):
    """One leg of a giant, still standing between the rocks."""
    k = s.k
    limb(k, [(0.4, 0.8, 10.4), (0.7, 1.0, 13.6), (0.4, 0.8, 16.2), (0.0, 0.8, 18.4)], [1.9, 1.4, 1.45, 1.5], BONE, 12, 9)
    limb(k, [(-5.2, 1.6, 17.0), (-2.4, 1.0, 18.9), (1.6, 0.9, 18.9), (5.0, 1.5, 20.2)], [1.5, 2.0, 2.1, 1.7], BONE, 12, 9, flat=0.5, side=(0, 1, 0))       # a piece of the hip on top
    egg(k, (0.4, -0.75, 9.9), (1.3, 0.55, 1.6), BONE, 12, 6)               # knee cap
    longbone(k, (0.3, 0.6, 9.0), (0.0, 0.8, 2.8), 1.2, bend=(-0.3, -0.3, 0), knob=1.45, sides=12)
    foot(k, V(0, 0.6, 2.2), V(0, -1, 0), 1.0)
    layers(s, -4.6, 2.2, 6.0, 5.6, 8.6, 2, 0.2, 0.2)
    rock(s, (6.4, 5.2, 5.0), (5.0, 2.6, 0))
    rock(s, (2.8, 2.4, 1.5), (4.6, -2.0, 0))
    dust(s, 0, -0.4, 4.0, 3.2, 0.8)


def bonehalf(s):
    """Two ribs and a small one, curving up out of a drift of dust."""
    k = s.k
    limb(k, [(-3.4, 0.6, 0.0), (-3.9, 0.5, 3.2), (-2.2, 0.2, 6.2), (1.0, -0.2, 7.0)], [0.95, 0.9, 0.66, 0.2], BONE, 11, 9, flat=0.8, side=(0, 1, 0), ends=(0, 1))
    limb(k, [(0.2, -0.9, 0.0), (-0.1, -1.0, 2.2), (1.2, -1.3, 4.3), (3.6, -1.6, 4.8)], [0.85, 0.8, 0.58, 0.18], BONE, 11, 8, flat=0.8, side=(0, 1, 0), ends=(0, 1))
    limb(k, [(3.6, 0.6, 0.0), (3.6, 0.5, 1.3), (4.5, 0.3, 2.7), (6.2, 0.1, 3.1)], [0.74, 0.7, 0.5, 0.16], BONE, 11, 7, flat=0.8, side=(0, 1, 0), ends=(0, 1))
    dust(s, 0, 0, 5.8, 3.2, 1.0)
    rock(s, (2.6, 2.2, 1.4), (-5.0, -1.3, 0))
    rock(s, (1.9, 1.7, 1.0), (2.2, 1.8, 0))


# ---------------------------------------------------------------------------
# Stones
# ---------------------------------------------------------------------------

def slab(s, W, H):
    """A tall smooth stone leaning back a little. Returns the matrix of its face (x right, z up, y = 0 on the face)."""
    k = s.k
    M = R(-0.10, 4, "X")
    prof = [(-W / 2, 0), (W / 2, 0), (W / 2 * 0.98, H * 0.62), (W / 2 * 0.80, H * 0.93), (W * 0.08, H), (-W / 2 * 0.72, H * 0.95), (-W / 2 * 0.97, H * 0.70)]
    k.prism(prof, -1.3, 1.3, "bone_slab", axis="Y", bevel=0.55, seg=2, M=M)
    rock(s, (W * 0.86, 4.0, H * 0.72), (0.4, 2.6, 0), ROCK, yaw=0.0)
    for x, y, a, b, c in ((-W / 2, -1.2, 4.0, 3.2, 2.4), (W / 2 + 0.2, -0.8, 4.4, 3.4, 3.0), (W * 0.14, -2.6, 2.8, 1.9, 1.0)):
        rock(s, (a, b, c), (x, y, 0))
    return M @ T((0, -1.3, 0))


def fossilslab(s):
    """A small long-necked dinosaur, pressed in stone long ago."""
    k = s.k
    F = slab(s, 13.0, 13.4)
    q = lambda *p: [F @ V(x, -0.06, z) for x, z in p]
    L = lambda pts, r, n=6, sides=8: limb(k, q(*pts), r, BONE, sides, n)
    L([(5.3, 4.0), (4.0, 5.3), (2.2, 6.3), (0.2, 6.7), (-1.6, 6.2), (-2.7, 7.4), (-3.0, 9.2), (-3.5, 10.6)], [0.18, 0.3, 0.42, 0.46, 0.4, 0.34], 16)
    L([(-3.3, 10.9), (-4.9, 10.3)], [0.66, 0.38], 3, 10)                    # head
    for x, z, w in ((-1.0, 6.2, 2.1), (0.1, 6.4, 2.5), (1.2, 6.3, 2.0)):
        L([(x, z), (x - 0.42, z - w * 0.5), (x + 0.1, z - w)], [0.24, 0.24, 0.17], 4)
    for a, b, c, e in (((-1.9, 6.1), (-2.5, 4.4), (-1.9, 2.9), (-2.8, 2.6)), ((2.3, 6.1), (1.9, 4.3), (2.7, 2.9), (1.8, 2.6))):
        L([a, b], [0.40, 0.32], 2)
        L([b, c], [0.34, 0.28], 2)
        L([c, e], [0.30, 0.26], 2)


def fossilleaf(s):
    """The same stone with one great leaf."""
    k = s.k
    F = slab(s, 12.0, 14.0)
    ctr = lambda t: V(-1.7 + 3.4 * t + 0.7 * math.sin(math.pi * t), 0, 2.6 + 9.0 * t)
    w = lambda t: 3.1 * math.sin(math.pi * min(1, t * 0.94 + 0.06)) ** 0.8
    n = 14
    d = (ctr(1) - ctr(0)).normalized()
    c = V(d.z, 0, -d.x)
    rows = [ctr(0.14 + 0.86 * i / n) for i in range(n + 1)]
    ring = [p + c * max(0.03, w(i / n)) for i, p in enumerate(rows)] + [p - c * max(0.03, w(i / n)) for i, p in reversed(list(enumerate(rows)))]
    k.loft([[F @ (p + V(0, 0.2, 0)) for p in ring], [F @ (p + V(0, -0.16, 0)) for p in ring], [F @ (ctr(0.5).lerp(p, 0.93) + V(0, -0.27, 0)) for p in ring]], SHADE)
    limb(k, [F @ (ctr(t) + V(0, -0.3, 0)) for t in (0.0, 0.3, 0.65, 0.97)], [0.36, 0.32, 0.24, 0.12], BONE, 8, 8)
    for i in range(4):
        t = 0.24 + 0.17 * i
        for e in (-1, 1):
            a, b = ctr(t), ctr(min(0.97, t + 0.17)) + c * e * w(min(0.97, t + 0.06)) * 0.80
            limb(k, [F @ (a + V(0, -0.27, 0)), F @ (a.lerp(b, 0.55) + c * e * 0.2 + V(0, -0.27, 0)), F @ (b + V(0, -0.25, 0))], [0.22, 0.19, 0.12], BONE, 8, 3)


def canyonpillar(s):
    """A tall column of canyon rock in layers, flat on top."""
    layers(s, 0, 0, 13.5, 12.5, 38.0, 6, 0.1, 0.24)
    layers(s, -5.6, -3.0, 8.0, 7.0, 14.0, 2, -0.2, 0.2)
    layers(s, 5.8, -2.4, 7.0, 6.6, 7.6, 2, 0.3, 0.16)
    layers(s, 3.6, 5.0, 7.0, 6.0, 19.0, 3, 0.1, 0.2)
    rock(s, (4.4, 3.6, 2.4), (0.8, -7.2, 0))


def canyoncap(s):
    """The head of a column: rock that widens in steps up to the ceiling. Hangs; closed underneath."""
    block(s, 0, 0, 12.6, 12.0, 0, 3.2, 0.1, flip=True)
    block(s, 0.2, 0.1, 13.2, 12.4, 3.0, 1.0, 0.0, WARM, 0, flip=True)
    block(s, 0.3, 0.2, 16.0, 15.0, 3.8, 3.2, -0.15, flip=True)
    block(s, 0, 0, 16.4, 15.4, 6.8, 1.0, 0.0, WARM, 0, flip=True)
    block(s, 0, 0, 20.0, 18.4, 7.6, 3.6, 0.12, flip=True)


def canyonrock(s):
    """A low group of layered rock, for the foot of the walls."""
    layers(s, -1.8, 0.8, 9.0, 7.0, 6.4, 2, 0.15, 0.2)
    rock(s, (6.6, 6.0, 4.0), (4.6, 0.0, 0))
    rock(s, (3.4, 2.8, 1.9), (-5.8, -2.6, 0))
    rock(s, (2.6, 2.2, 1.2), (1.4, -4.0, 0))
    dust(s, 0.6, -2.4, 6.4, 3.0, 0.7)


def stonedrip(s):
    """Four long smooth stalactites from one cap of rock. The flat top goes to the ceiling."""
    k, H = s.k, 18.0
    for x, y, r, L, bx in ((-0.6, 0.0, 2.5, 18.0, 0.5), (-4.4, 0.8, 1.7, 11.0, -0.3), (3.4, 0.9, 1.9, 13.6, 0.4), (1.2, -2.3, 1.3, 8.2, 0.2)):
        limb(k, [(x, y, H - 0.5), (x + bx * 0.6, y, H - L * 0.45), (x + bx, y, H - L + 0.25)], [r * 1.3, r * 0.86, r * 0.74, r * 0.52, r * 0.24], "bone_drip_warm" if r in (1.7, 1.3) else "bone_drip", 14, 9, ends=(0, 1))
    block(s, -0.6, 0.1, 14.0, 7.6, H - 2.2, 2.2, 0.06, flip=True)
    block(s, 0.4, -0.3, 9.4, 9.0, H - 3.4, 3.3, -0.12, flip=True)


def bonepebble(s):
    k = s.k
    m = 8
    for x, y, a, b, h, yaw, key in ((-0.9, 0.3, 1.5, 1.1, 0.42, 0.3, ROCK), (1.3, 0.8, 1.0, 0.8, 0.32, -0.4, WARM), (0.9, -1.0, 0.7, 0.55, 0.26, 0.9, ROCK)):
        M = T((x, y, 0)) @ R(yaw, 4, "Z")
        j = [s.rng.uniform(0.88, 1.12) for _ in range(m)]
        ring = lambda q, z: [M @ V(math.cos(TAU * i / m) * a * q * j[i], math.sin(TAU * i / m) * b * q * j[i], z) for i in range(m)]
        k.loft([ring(0.96, 0), ring(1.0, h * 0.5), ring(0.78, h)], key)
    limb(k, [(-1.0, -1.1, 0.18), (0.0, -0.45, 0.66), (0.9, 0.3, 0.6)], [0.27, 0.19, 0.27], BONE, 8, 3)


# ---------------------------------------------------------------------------
# People were here
# ---------------------------------------------------------------------------

def bonelantern(s):
    """A tusk bent over like a lamp post, with one warm lantern."""
    k, g = s.k, s.part("Glow")
    P = [(-1.6, 0, 0.2), (-2.3, 0, 4.0), (-1.7, 0, 8.0), (0.4, 0, 10.6), (2.9, 0, 10.4), (3.9, 0, 9.3)]
    limb(k, P, [1.0, 0.92, 0.8, 0.62, 0.42, 0.26], BONE, 12, 14)
    C = curve(P, 28)
    for i in (9, 21):
        r = val([1.0, 0.92, 0.8, 0.62, 0.42, 0.26], i / 28)
        band(k, [C[i], C[i + 1]], (r, r), "rope")
    k.tube([C[22] + UP * 0.1, C[22] - UP * 1.6], 0.09, "rope", 6)
    p = C[22] - UP * 1.4
    lantern(k, g, p.x, p.y, p.z, 1.25)
    for x, y, a, b, c in ((-2.5, 0.9, 3.0, 2.6, 1.7), (-0.6, -0.9, 2.6, 2.2, 1.3), (-3.1, -1.3, 1.9, 1.6, 0.9)):
        rock(s, (a, b, c), (x, y, 0))


def digcamp(s):
    """Old explorers' scaffold against a rock with a giant bone half dug out of it."""
    k, g = s.k, s.part("Glow")
    layers(s, 1.0, 6.4, 21, 8.0, 17.5, 3, 0.0, 0.14)
    limb(k, [(-6.6, 2.4, 11.6), (-2.2, 1.4, 12.6), (3.0, 1.4, 11.8), (6.4, 2.6, 9.8)], [1.35, 1.0, 1.0, 1.4], BONE, 12, 10)       # the find
    X, Y0, Y1, D = 7.4, -4.6, 1.4, 7.6
    for x in (-X, X):
        for y, h in ((Y0, 15.1), (Y1, 17.2)):
            k.beam((x, y, 0), (x, y, h), 0.7, 0.7, (0, 1, 0), "bone_wood", 0.08)
            k.box((1.5, 1.5, 0.6), (x, y, 0.3), "core_rock_warm", 0.12)
        k.beam((x, Y0 - 0.5, D - 0.45), (x, Y1 + 0.5, D - 0.45), 0.5, 0.6, (0, 0, 1), "bone_wood_h", 0.06)
        k.beam((x + 0.36 * (1 if x > 0 else -1), Y0, 0.9), (x + 0.36 * (1 if x > 0 else -1), Y1, D - 0.8), 0.45, 0.28, (1, 0, 0), "bone_wood", 0.05)
        k.beam((x, Y0, 15.1), (x, Y1 + 0.2, 17.3), 0.45, 0.45, (0, 0, 1), "bone_wood_h", 0.05)
    k.beam((-X, Y0 + 0.1, D - 0.95), (X, Y0 + 0.1, D - 0.95), 0.5, 0.5, (0, 0, 1), "bone_wood_h", 0.06)
    k.beam((-X + 0.3, Y0 - 0.42, 0.9), (-0.9, Y0 - 0.42, D - 1.1), 0.5, 0.26, (0, 1, 0), "bone_wood", 0.05)
    for i in range(5):                                        # floor boards
        k.box((X * 2 + 1.6 + (0.3 if i % 2 else 0), 1.28, 0.36), (0.1 * (i % 2), Y0 + 0.4 + i * 1.34, D + 0.03 * (i % 2)), "bone_wood_h", 0.07)
    for x0, x1 in ((-X, 1.9), (5.3, X)):                       # railing, open at the ladder
        k.beam((x0, Y0, D + 3.0), (x1, Y0, D + 3.0), 0.36, 0.36, (0, 0, 1), "bone_wood_h", 0.05)
    for x in (1.9, 5.3):
        k.beam((x, Y0, D), (x, Y0, D + 3.3), 0.42, 0.42, (0, 1, 0), "bone_wood", 0.05)
    for e in (-1, 1):                                         # ladder
        k.beam((3.6 + e * 1.1, -7.6, 0), (3.6 + e * 1.1, -4.9, D + 2.6), 0.36, 0.36, (0, -1, 0), "bone_wood", 0.05)
    for i in range(6):
        t = (i + 0.8) / 8.4
        k.beam((2.2, -7.6 + 2.7 * t, (D + 2.6) * t), (5.0, -7.6 + 2.7 * t, (D + 2.6) * t), 0.32, 0.3, (0, 0, 1), "bone_wood_h", 0.05)
    # awning: canvas that sags a little between the posts, with a striped hem
    n = 8
    def cloth(y, z, sag, dz=0.0, w=X + 1.2):
        return [V(-w + 2 * w * i / n, y, z + dz - sag * (1 - (abs(2 * i / n - 1)) ** 2)) for i in range(n + 1)]
    rows = [(Y1 + 1.0, 18.0, 0.25), (-0.6, 17.05, 0.75), (-3.0, 16.15, 0.85), (Y0 - 1.6, 15.2, 0.35)]
    k.loft([cloth(y, z, q) + list(reversed(cloth(y, z, q, -0.24))) for y, z, q in rows], "bone_canvas")
    e = rows[-1]
    k.loft([cloth(e[0] - 0.1, e[1], e[2], 0.06) + list(reversed(cloth(e[0] + 0.14, e[1], e[2], 0.06))), cloth(e[0] - 0.22, e[1], e[2], -1.15) + list(reversed(cloth(e[0] + 0.02, e[1], e[2], -1.15)))], "bone_stripe")
    # lantern on an arm
    k.beam((-X, Y0, 13.2), (-X, Y0 - 2.5, 13.2), 0.36, 0.36, (0, 0, 1), "bone_wood_h", 0.05)
    k.beam((-X, Y0, 11.6), (-X, Y0 - 1.7, 13.1), 0.28, 0.28, (1, 0, 0), "bone_wood", 0.04)
    lantern(k, g, -X, Y0 - 2.1, 13.1, 1.2)
    # crate with a packed bone, brushes in a pot, a spade
    M = T((-4.6, -7.4, 0)) @ R(0.22, 4, "Z")
    k.box((4.0, 2.9, 2.2), (0, 0, 1.1), "bone_wood_h", 0.1, M=M)
    for x in (-1.7, 1.7):
        for y in (-1.5, 1.5):
            k.box((0.5, 0.26, 2.5), (x, y, 1.25), "bone_wood", 0.05, M=M)
    k.box((3.5, 2.4, 0.4), (0, 0, 2.2), "hay", 0.12, M=M)
    limb(k, [M @ V(-1.3, 0.2, 2.6), M @ V(1.2, -0.2, 2.75)], [0.62, 0.36, 0.38, 0.62], BONE, 10, 6)
    k.lathe([(0.55, 0), (0.72, 0.9), (0.62, 1.2), (0.5, 1.0), (0, 0.95)], 11, "terracotta", at=(-1.0, -7.6, 0))
    for a, L in ((0.5, 1.9), (2.6, 2.2), (4.4, 1.7)):
        b, t = V(-1.0, -7.6, 0.9) + polar(a, 0.15), V(-1.0, -7.6, 0.9) + polar(a, 0.6, L)
        k.tube([b, t], 0.11, "bone_wood", 6)
        d = (t - b).normalized()
        k.beam(t - d * 0.1, t + d * 0.75, 0.5, 0.26, V(0, -1, 0.1), "bone_stripe", 0.07)
    k.beam((8.3, -6.4, 0.7), (8.3, -4.9, 5.6), 0.26, 0.26, (0, 1, 0), "bone_wood", 0.05)      # spade leaning on the post
    k.beam((7.7, -4.85, 5.65), (8.9, -4.85, 5.65), 0.28, 0.28, (0, 1, 0), "bone_wood_h", 0.05)
    k.prism([(-0.75, 1.5), (0.75, 1.5), (0.75, 0.3), (0, -0.2), (-0.75, 0.3)], -0.1, 0.1, "metal", axis="Y", bevel=0.05, M=T((8.3, -6.5, 0.2)) @ R(-0.3, 4, "X"))
    rock(s, (3.0, 2.6, 1.7), (9.4, -1.6, 0))


def sharp(px, seed, fn):
    """The builder, with a share of its texture sheet: about px pixels a stud, next to the others of its pack.
    seed: its own random numbers, so that its rocks stay as they are when models are added or renamed."""
    def build(s):
        s.rng.seed(seed)
        fn(s)
        s.weight = px / 18
    return build


MODELS = {
    "BoneGiantSkeletonFrame": sharp(18, 837, giant_skeleton), "BoneRibArch": sharp(16, 844, ribarch), "BoneRibCageArch": sharp(19, 851, ribcage), "BoneDragonSkull": sharp(22, 809, dragonskull),
    "BoneTuskPair": sharp(19, 872, tuskpair), "BoneSpineRidge": sharp(19, 858, spineridge), "BoneGiantLeg": sharp(19, 830, giantleg), "BoneHalf": sharp(23, 767, bonehalf),
    "BoneFossilSlab": sharp(22, 816, fossilslab), "BoneFossilSlabLeaf": sharp(22, 823, fossilleaf), "BoneDigCamp": sharp(19, 802, digcamp), "BoneLantern": sharp(25, 774, bonelantern),
    "BoneCanyonPillar": sharp(11, 788, canyonpillar), "BoneCanyonCap": sharp(11, 879, canyoncap), "BoneCanyonRock": sharp(16, 795, canyonrock), "BoneStoneDrip": sharp(13, 865, stonedrip), "BonePebble": sharp(23, 781, bonepebble),
}
# Each has a texture sheet of its own (world2_packs.py).
PACKS = {
    "Zone7": ["BoneRibArch", "BoneSpineRidge", "BoneTuskPair", "BoneGiantLeg", "BoneHalf", "BonePebble"],
    "Zone7Camp": ["BoneDigCamp", "BoneFossilSlab", "BoneFossilSlabLeaf", "BoneLantern"],
    "Zone7Skull": ["BoneDragonSkull", "BoneRibCageArch", "BoneCanyonPillar", "BoneCanyonCap", "BoneCanyonRock", "BoneStoneDrip"],
    "Zone7Giant": ["BoneGiantSkeletonFrame"],
}
