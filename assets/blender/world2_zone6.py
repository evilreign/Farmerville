"""World 2, zone 6: the Frozen Vault. A bright ice cavern where the old people of Agartha sealed their treasure.

A builder gets a Site (world1_props.py); front faces -Y, base at z = 0. Ice comes in two kinds: `frost_ice*` is smooth and streaked,
for everything round, and `frost_blade*` is faceted, for blades only. Round ice is made with `melt` (tubes and lumps melted into one
skin), and snow with `snow`, which drops a soft pad on whatever is already there. Nothing dotted, pitted or crusted (Alex).
"""
import functools
import math

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import buildings as B
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
from buildings import srgb
from world2_deep_common import *

R = Matrix.Rotation
T = Matrix.Translation


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def _occ(N, dist):
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 10
    ao.inputs["Distance"].default_value = dist
    return N.math("SUBTRACT", 1.0, ao.outputs["AO"])


def k_frostice(N, c0=(84, 152, 212), c1=(158, 212, 242), c2=(238, 250, 255), z0=0.0, z1=12.0, snow=0.80, streak=0.42, fold=2.6):
    """Smooth ice: soft streaks running down it, deep blue low down and in the folds, near white where it faces up."""
    s = N.vnoise(N.combine(N.x, N.y, N.scaled(N.z, 0.07)), streak, 2.0)
    s2 = N.vnoise(N.combine(N.x, N.y, N.scaled(N.z, 0.10)), streak * 2.6, 1.0)
    up = N.maprange(N.z, z0, z1)
    top = N.maprange(N.nz, -0.5, 0.9)
    v = N.math("ADD", N.math("MULTIPLY", up, 0.30), N.math("MULTIPLY", top, 0.42))
    v = N.math("ADD", v, N.math("MULTIPLY", N.math("SUBTRACT", s, 0.38), 1.25))
    v = N.math("ADD", v, N.math("MULTIPLY", N.math("SUBTRACT", s2, 0.5), 0.30), clamp=True)
    col = N.mix(N.maprange(v, 0.05, 0.55), srgb(c0), srgb(c1))
    col = N.mix(N.maprange(v, 0.5, 1.0), col, srgb(c2))
    if not B.FAST:
        col = N.mix(N.maprange(_occ(N, fold), 0.15, 0.85, 0.0, 0.62), col, srgb(c0))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.3, 2.0), 0.5), 0.5))
    return N.mix(N.maprange(mv, snow, snow + 0.12), col, srgb((248, 252, 255)))


def k_froststone(N, c0=(112, 126, 160), c1=(176, 190, 214), snow=0.86, rime=0.5):
    """Worked stone of old Agartha gone cold: rime in soft clouds and snow where it faces up."""
    b, n = N.brush(0.35), N.vnoise(N.obj, 0.28, 2.0)
    v = N.math("ADD", N.centred(b, 0.8), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.9), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    col = N.mix(N.maprange(n, 0.5, 0.75, 0.0, rime), col, srgb((214, 232, 246)))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.3, 2.0), 0.5), 1.0))
    return N.mix(N.maprange(mv, snow, snow + 0.1), col, srgb((246, 251, 255)))


def k_frostrock(N, c0=(112, 138, 182), c1=(192, 214, 236), snow=0.56):
    """Cave rock rubbed pale by frost: broad soft beds, and snow wherever it can lie."""
    b = N.brush(0.16)
    v = N.math("ADD", N.math("MULTIPLY", N.maprange(N.nz, -0.6, 0.95), 0.62), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.42), 0.7), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    s = N.math("SINE", N.math("ADD", N.scaled(N.z, 0.95), N.math("MULTIPLY", N.vnoise(N.obj, 0.08, 2.0), 7.0)))
    col = N.mix(N.maprange(s, 0.3, 1.0, 0.0, 0.30), col, srgb((214, 230, 246)))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.22, 2.0), 0.5), 0.8))
    return N.mix(N.maprange(mv, snow, snow + 0.1), col, srgb((248, 252, 255)))


def k_frostbark(N, c0=(96, 96, 138), c1=(158, 174, 212), ice=(206, 234, 250), snow=0.62):
    """Cold bark under a clear skin of ice: soft ridges along the wood, snow along the top of every limb."""
    n = N.vnoise(N.combine(N.x, N.y, N.scaled(N.z, 0.22)), 0.8, 3.0)
    col = N.mix(N.centred(n, 2.4), srgb(c0), srgb(c1))
    col = N.mix(N.maprange(N.math("ADD", N.math("MULTIPLY", N.maprange(N.nz, -0.7, 0.8), 0.5), N.math("MULTIPLY", n, 0.7)), 0.45, 0.85, 0.0, 0.75), col, srgb(ice))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.4, 2.0), 0.5), 0.5))
    return N.mix(N.maprange(mv, snow, snow + 0.12), col, srgb((248, 252, 255)))


def k_frostlake(N, a=12.0, b=8.0, c0=(92, 162, 218), c1=(158, 212, 240), c2=(228, 245, 253)):
    """A frozen pond from above: deep and clear in the middle, white at the edge."""
    q = lambda v, r: N.math("MULTIPLY", N.scaled(v, 1 / r), N.scaled(v, 1 / r))
    d = N.math("SQRT", N.math("ADD", q(N.x, a), q(N.y, b)))
    d = N.math("ADD", d, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.13, 2.0), 0.5), 0.9))
    col = N.mix(N.maprange(d, 0.1, 0.75), srgb(c0), srgb(c1))
    col = N.mix(N.maprange(d, 0.7, 1.08), col, srgb(c2))
    sheen = N.vnoise(N.combine(N.math("ADD", N.x, N.scaled(N.y, 0.7)), N.scaled(N.y, 0.12), 0.0), 0.22, 1.0)
    return N.mix(N.maprange(sheen, 0.55, 0.72, 0.0, 0.42), col, srgb(c2))


def k_frostlit(N, c0=(222, 140, 48), c1=(255, 226, 140)):
    """Stone and gold lit warmly from within the vault."""
    v = N.math("ADD", N.math("MULTIPLY", N.brush(0.25), 0.5), N.math("MULTIPLY", N.vnoise(N.obj, 0.12, 1.0), 0.6), clamp=True)
    return N.mix(v, srgb(c0), srgb(c1))


B.KINDS.update(frostice=k_frostice, froststone=k_froststone, frostrock=k_frostrock, frostbark=k_frostbark, frostlake=k_frostlake, frostlit=k_frostlit)
B.PAINTS.update({
    "frost_ice": ("frostice", dict()),
    "frost_ice_tall": ("frostice", dict(z0=0.0, z1=34.0, streak=0.26, fold=4.0)),
    "frost_ice_falls": ("frostice", dict(z0=-4.0, z1=30.0, streak=0.30, fold=4.5, snow=0.90)),
    "frost_ice_hang": ("frostice", dict(z0=30.0, z1=0.0, streak=0.42, snow=1.3)),       # hanging ice is palest at its tip
    "frost_ice_clear": ("frostice", dict(c0=(94, 168, 222), c1=(170, 220, 246), c2=(240, 251, 255), z0=-2.0, z1=10.0, streak=0.2, snow=1.3)),
    "frost_blade": ("facet", dict(c0=(84, 150, 212), c1=(152, 208, 242), c2=(240, 252, 255), z0=-2.0, z1=20.0, tone=0.42)),
    "frost_blade_low": ("facet", dict(c0=(104, 168, 220), c1=(166, 216, 244), c2=(242, 252, 255), z0=-0.5, z1=4.0, tone=0.36)),
    "frost_blade_top": ("facet", dict(c0=(84, 150, 212), c1=(152, 208, 242), c2=(240, 252, 255), z0=34.0, z1=58.0, tone=0.42)),
    "frost_snow": ("solid", dict(c0=(222, 236, 250), c1=(255, 255, 255), scale=0.25)),
    "frost_stone": ("froststone", dict()),
    "frost_stone_bare": ("froststone", dict(snow=1.9, rime=0.3)),
    "frost_stone_pale": ("froststone", dict(c0=(146, 160, 190), c1=(206, 216, 232), snow=1.0)),
    "frost_stone_dark": ("froststone", dict(c0=(78, 92, 134), c1=(126, 142, 182), snow=1.9, rime=0.12)),
    "frost_rock": ("frostrock", dict()),
    "frost_bark": ("frostbark", dict()),
    "frost_lake": ("frostlake", dict()),
    "frost_lit": ("frostlit", dict()),
    "frost_gold": sol((244, 168, 46), (255, 218, 108), 0.4), "frost_goldworn": sol((194, 132, 58), (242, 188, 92), 0.4),
    "frost_iron": sol((62, 70, 96), (104, 116, 146), 0.6),
    "frost_wood": ("planks", dict(c0=(132, 90, 66), c1=(172, 124, 88), w=1.1, mode="h", gap=(84, 58, 50), grain=0.7)),
    "frost_wood_dark": sol((92, 66, 58), (132, 96, 78), 0.5),
    "frost_wool": ("planks", dict(c0=(188, 74, 66), c1=(204, 88, 74), w=0.9, mode="x", gap=(240, 214, 170), grain=0.3)),
    "frost_canvas": sol((206, 190, 158), (240, 228, 202), 0.5),
})
for _k in [q for q in B.PAINTS if q.startswith(("frost_ice", "frost_snow", "frost_bark", "frost_lake", "frost_lit"))]:
    B.FINISH[_k] = dict(ao_amt=0.18, edge_amt=0.0, ao_dist=1.6)           # round things: no pale lines along every edge
B.FINISH["frost_snow"] = dict(ao_amt=0.34, edge_amt=0.0, ao_dist=2.4)
B.PAINTS["frost_ice_block"] = B.PAINTS["frost_ice_clear"]
B.FINISH["frost_ice_block"] = dict(ao_amt=0.15, edge_amt=0.6, edge_r=0.16)
for _k in ("frost_blade", "frost_blade_low", "frost_blade_top"):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.5, edge_r=0.12)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def _eval(me, mods):
    o = bpy.data.objects.new("melt", me)
    bpy.context.scene.collection.objects.link(o)
    for t, kw in mods:
        m = o.modifiers.new(t, t)
        for a, v in kw.items():
            setattr(m, a, v)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    return out


def absorb(kit, me, key):
    """Add a mesh to a kit in one paint. (New faces can take the place of deleted ones, so they are told apart by tag, not by order.)"""
    for f in kit.bm.faces:
        f.tag = True
    kit.bm.from_mesh(me)
    i = kit.mi(key)
    for f in kit.bm.faces:
        if not f.tag:
            f.material_index = i
        f.tag = False
    bpy.data.meshes.remove(me)


def melt(s, build, key, vox=0.6, tris=900, smooth=6, part="Body", ground=True, bias=None):
    """Everything build(kit) makes, melted into one smooth skin of about `tris` triangles."""
    k = B.Kit("melt")
    build(k)
    bmesh.ops.recalc_face_normals(k.bm, faces=k.bm.faces[:])
    bmesh.ops.triangulate(k.bm, faces=k.bm.faces[:])
    me = bpy.data.meshes.new("melt")
    k.bm.to_mesh(me)
    k.bm.free()
    me = _eval(me, [("REMESH", dict(mode="VOXEL", voxel_size=vox, adaptivity=0.0)), ("SMOOTH", dict(factor=0.5, iterations=smooth))])
    if ground:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
        bm.to_mesh(me)
        bm.free()
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    me = _eval(me, [("DECIMATE", dict(ratio=min(1.0, tris / max(1, n))))])
    kit = s.part(part)
    absorb(kit, me, key)


def lump(k, at, r, sides=12, M=None, low=1.0):
    """A ball squashed to radii r, for melt; low < 1 flattens its underside."""
    m = T(at) @ (M or Matrix.Identity(4)) @ Matrix.Diagonal((r[0], r[1], r[2], 1))
    k.lathe([(0, -low), (0.5, -0.87 * low), (0.87, -0.5 * low), (1, 0), (0.87, 0.5), (0.5, 0.87), (0, 1)], sides, "frost_snow", M=m)


def rope(k, pts, rads, key="frost_snow", sides=9):
    """A smooth limb through pts, its thickness going through rads the same way."""
    q = sm([Vector(p) for p in pts])
    r = [max(0.05, v.x) for v in sm([V(a, 0, 0) for a in rads])]
    k.tube(q, r, key, sides)


def snow(s, c, rx, ry, th, yaw=0.0, drop=1.3, sec=16, over=0.25, key="frost_snow", seed=0.0):
    """A thick soft pad of snow on what is already modelled. The search starts at c (look down from there);
    the pad stops where the ground falls away faster than `drop` studs per stud, and hangs `over` past that edge."""
    tree = BVHTree.FromBMesh(s.k.bm)
    c = Vector(c)

    def hit(x, y):
        h = tree.ray_cast(V(x, y, c.z), V(0, 0, -1))
        return h[0].z if h[0] is not None else None
    z0 = hit(c.x, c.y)
    if z0 is None:
        z0 = 0.0
    dirs, reach = [], []
    for i in range(sec):
        a = TAU * i / sec
        w = 1 + 0.10 * math.sin(2 * a + seed * 1.7 + 0.4) + 0.08 * math.sin(3 * a + seed * 2.3)
        d = V(math.cos(a) * rx * w, math.sin(a) * ry * w, 0)
        d.rotate(R(yaw, 3, "Z"))
        n, L, z, t = 14, d.length, z0, 0.0
        for j in range(1, n + 1):
            p = c + d * (j / n)
            h = hit(p.x, p.y)
            if h is None or z - h > drop * L / n + 0.12 or h - z > 1.1 * L / n + 0.10:
                break
            z, t = h, j / n
        dirs.append(d)
        reach.append(max(0.16, t))
    for _ in range(2):
        reach = [min(1.0, 0.25 * reach[i - 1] + 0.5 * reach[i] + 0.25 * reach[(i + 1) % sec]) for i in range(sec)]
    qs = (0.0, 0.36, 0.64, 0.84, 0.96, 1.0)
    base = [[None] * sec for _ in qs]
    for i in range(sec):
        last = z0
        for j, q in enumerate(qs):
            p = c + dirs[i] * (reach[i] * q)
            h = hit(p.x, p.y)
            step = dirs[i].length * reach[i] * 0.36
            if h is not None:
                last = min(max(h, last - drop * step - 0.3), last + 0.9 * step)
            base[j][i] = last
    soft = [r[:] for r in base]
    for _ in range(2):
        soft = [[(soft[j][i] * 2 + soft[j][i - 1] + soft[j][(i + 1) % sec] + soft[max(0, j - 1)][i] + soft[min(5, j + 1)][i]) / 6 for i in range(sec)] for j in range(6)]
    prof = (1.0, 0.98, 0.89, 0.68, 0.36, 0.0)
    k = s.k
    rings = []
    for j in range(1, 6):
        ring = []
        for i in range(sec):
            d = dirs[i] * (reach[i] * qs[j])
            d += d.normalized() * over * qs[j]
            a = TAU * i / sec
            puff = 1 + 0.14 * math.sin(2 * a + qs[j] * 3 + seed) * qs[j]
            z = max(soft[j][i] + th * prof[j] * puff, base[j][i] + (0.12 if j < 5 else -0.12))
            ring.append(k.bm.verts.new((c.x + d.x, c.y + d.y, z)))
        rings.append(ring)
    low = [k.bm.verts.new((c.x + dirs[i].x * reach[i] * 0.9, c.y + dirs[i].y * reach[i] * 0.9, min(soft[5][i], base[4][i]) - 0.35 - th * 0.12)) for i in range(sec)]
    rings.append(low)
    top = k.bm.verts.new((c.x, c.y, max(soft[0][0], z0) + th))
    bot = k.bm.verts.new((c.x, c.y, min(v.co.z for v in low)))
    for i in range(sec):
        i2 = (i + 1) % sec
        k.bm.faces.new((top, rings[0][i], rings[0][i2]))
        k.bm.faces.new((bot, low[i2], low[i]))
        for a, b in zip(rings, rings[1:]):
            k.bm.faces.new((a[i], b[i], b[i2], a[i2]))
    k._fin([top, bot] + [v for r in rings for v in r], key)


def icicle(k, top, L, r, key="frost_ice", bend=(0.0, 0.0), sides=8, n=5):
    """One icicle: a fat root, slight swells, a soft point."""
    top = Vector(top)
    pts, rad = [top + UP * r * 0.8], [r * 0.9]
    for i in range(n + 1):
        t = i / n
        pts.append(top + V(bend[0] * t * t, bend[1] * t * t, -L * t))
        rad.append(max(0.05, r * ((1 - t) ** 0.85 + 0.07 * math.sin(i * 2.2 + L) * (1 - t))))
    k.tube(pts, rad, key, sides)


def blade(k, foot, tip, w, d, key="frost_blade", turn=0.0, point=0.42, side=0.35):
    """A leaning blade of ice: five flat faces, broad one way and thin the other, one shoulder lower than the other."""
    foot, tip = Vector(foot), Vector(tip)
    D = (tip - foot).normalized()
    L = (tip - foot).length
    a = V(math.cos(turn), math.sin(turn), 0)
    a = (a - D * a.dot(D)).normalized()
    b = D.cross(a)
    sec = ((1.0, 0.05), (0.28, 0.95), (-0.72, 0.62), (-0.96, -0.22), (0.12, -0.98))
    ring = lambda t, q, sl=0.0: [foot + D * (L * (t + sl * x)) + a * x * w * q + b * y * d * q for x, y in sec]
    k.loft([ring(0, 0.86), ring(0.22, 1.0), ring(1 - point, 0.86, side * w / L), ring(1 - point * 0.42, 0.42, side * 0.6 * w / L), ring(1.0, 0.03)], key)


def stone(s, size, at, key="frost_rock", rot=(0.0, 0.0, 0.0), bevel=0.10, flip=False):
    """A chunky boulder, its flat foot at `at`: like Site.rock, with half the triangles and free to turn any way."""
    f, (sx, sy, sz) = s.rng.uniform, size
    bm = bmesh.new()
    for cx in (-1, 1):
        for cy in (-1, 1):
            for cz in (0, 1):
                g = f(0.66, 0.92) if cz else 1.0             # drawn in towards the top, every corner by its own amount
                for a, b in ((f(0.45, 0.75) * g, f(0.85, 1.0) * g), (f(0.85, 1.0) * g, f(0.45, 0.75) * g)):
                    z = sz * (f(0.74, 1.0) - f(0.02, 0.22) * a * (1 if cx > 0 else 0.5)) if cz else 0.0
                    bm.verts.new((cx * sx * 0.5 * a, cy * sy * 0.5 * b, z))
    for i in range(6):
        t, p, r = TAU * (i + f(0, 0.8)) / 6, f(0.75, 1.4), f(0.96, 1.12)
        bm.verts.new((math.sin(p) * math.cos(t) * sx * 0.54 * r, math.sin(p) * math.sin(t) * sy * 0.54 * r, min(sz, sz * (0.45 + 0.55 * math.cos(p)))))
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(13), verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(size) * bevel, offset_type="OFFSET", segments=1, affect="EDGES", clamp_overlap=True)
    M = T(at) @ R(rot[2], 4, "Z") @ R(rot[1], 4, "Y") @ R(rot[0], 4, "X") @ (R(math.pi, 4, "X") if flip else Matrix.Identity(4))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts[:])
    me = bpy.data.meshes.new("stone")
    bm.to_mesh(me)
    bm.free()
    absorb(s.k, me, key)


def rocks(s, spots, key="frost_rock", bevel=0.09):
    for x, y, a, b, c in spots:
        stone(s, (a, b, c), (x, y, 0), key, (0, 0, s.rng.uniform(-0.3, 0.3)), bevel)


def band(k, x, y, z, r, h, key="frost_gold", sides=20):
    """A plain rounded band round a shaft."""
    k.lathe([(r * 0.9, 0), (r, h * 0.12), (r * 1.03, h * 0.5), (r, h * 0.88), (r * 0.9, h)], sides, key, at=(x, y, z), caps=False)


def crag(s, x, y, w, d, h, n=3, yaw=0.0, th=1.5, seed=0):
    """A cliff weathered into n beds, each stepping back or jutting out a little, with snow on its head."""
    z = 0.0
    for i in range(n):
        t = h / n * (1.10 - 0.10 * i + 0.12 * math.sin(i * 2.4 + seed))
        t = h - z if i == n - 1 else t
        q = 1.0 - (0.15, 0.13, 0.11, 0.11)[n - 1] * i
        px, py = x + 0.045 * w * i * math.sin(seed + i * 1.7), y + 0.09 * d * i
        stone(s, (w * q, d * q, t + (0.0 if i == 0 else 0.35 * h / n)), (px, py, max(0, z - 0.35 * h / n)), rot=(0, 0.05 * math.sin(seed * 2.1 + i), yaw + 0.24 * math.sin(seed * 1.3 + i * 1.9)), bevel=0.08)
        z += t
    if th:
        snow(s, (px, py, h + 8), w * q * 0.50, d * q * 0.50, th, seed=seed, sec=12, over=0.1)


def kite(k, M, r0, r1, w, t, key, a=0.0, waist=0.4):
    """A long kite pointing outwards at angle a, raised t, on a round face (M: its axis is +z)."""
    m = M @ R(a, 4, "Z")
    rm = r0 + (r1 - r0) * waist
    q = [(r0, 0), (rm, -w), (r1, 0), (rm, w)]
    rm2 = lambda p, f: ((p[0] - (r0 + r1) / 2) * f + (r0 + r1) / 2, p[1] * f)
    k.loft([[m @ V(x, y, -0.3) for x, y in q], [m @ V(x, y, t * 0.7) for x, y in q], [m @ V(*rm2(p, 0.72), t) for p in q]], key)


def sector(k, M, r0, r1, a0, a1, z0, z1, key, n=3, bevel=0.2):
    """A cut stone that is part of a ring (axis +z of M)."""
    out = [(r1 * math.cos(a0 + (a1 - a0) * i / n), r1 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    inn = [(r0 * math.cos(a1 + (a0 - a1) * i / n), r0 * math.sin(a1 + (a0 - a1) * i / n)) for i in range(n + 1)]
    q = out + inn
    k.loft([[M @ V(x, y, z0) for x, y in q], [M @ V(x, y, z1) for x, y in q]], key, bevel=bevel)


def lantern(s, at, r, glow="Glow"):
    """A lantern hanging from `at`: a cap, a warm heart, four bars and a foot. About 3.4 r tall."""
    k, (x, y, z) = s.k, at
    k.lathe([(0, 0), (r * 0.3, -r * 0.1), (r * 0.5, -r * 0.55), (r * 1.25, -r * 1.0), (r * 1.2, -r * 1.2), (0, -r * 1.2)], 6, "frost_iron", at=at)
    s.part(glow).lathe([(0, -r * 1.2), (r * 0.72, -r * 1.2), (r * 0.82, -r * 1.9), (r * 0.62, -r * 2.75), (0, -r * 2.75)], 6, "deep_glow", at=at)
    k.lathe([(0, -r * 2.7), (r * 0.95, -r * 2.7), (r * 1.0, -r * 2.95), (r * 0.5, -r * 3.2), (0, -r * 3.4)], 6, "frost_iron", at=at)
    for i in range(3):
        a = TAU * i / 3 + math.pi / 6
        k.beam((x + math.cos(a) * r * 0.98, y + math.sin(a) * r * 0.98, z - r * 1.1), (x + math.cos(a) * r * 0.86, y + math.sin(a) * r * 0.86, z - r * 2.8), r * 0.17, r * 0.17, (math.cos(a), math.sin(a), 0), "frost_iron", 0.02)


# ===========================================================================
# The landmark
# ===========================================================================

def guardian(s, x, y, h, e):
    """A tall column watching the door, sheathed in ice on its cold side."""
    k = s.k
    k.box((9.4, 9.4, 2.6), (x, y, 1.3), "frost_stone", 0.4)
    k.box((7.8, 7.8, 1.8), (x, y, 3.5), "frost_stone_pale", 0.35)
    k.lathe([(3.7, 0), (3.9, 0.7), (3.2, 1.5)], 18, "frost_goldworn", at=(x, y, 4.4))
    z, r = 5.6, 3.05
    top = h - 8.0
    n = 3
    for i in range(n):
        t = (top - z) / (n - i)
        P.drum(k, T((x, y, z)) @ R(i * 0.16, 4, "Z"), r, t, "frost_stone_bare", 16)
        z += t
        r *= 0.94
        if i < n - 1:
            band(k, x, y, z - 0.7, r * 1.10, 1.4, sides=18)
    k.lathe([(r * 0.95, 0), (r * 1.15, 0.6), (r * 1.15, 1.2), (r * 1.7, 3.0), (r * 1.72, 3.5)], 8, "frost_goldworn", at=(x, y, top - 0.1), rot=math.pi / 8)
    k.box((9.0, 9.0, 1.8), (x, y, top + 4.2), "frost_stone_pale", 0.35)
    k.box((7.0, 7.0, 1.5), (x, y, top + 5.7), "frost_stone", 0.3)
    for i in range(4):                                       # a plain gold lozenge on each side of the capital's block
        a = i * math.pi / 2
        M = T((x, y, top + 4.2)) @ R(a, 4, "Z") @ FRONT @ T((0, 0, 4.42))
        kite(k, M, -1.5, 1.5, 0.62, 0.3, "frost_gold", 0.0, 0.5)

    def ice(q):
        for a, r0, z1, rr in ((e * 0.3 - 0.5, 2.0, 22, 2.1), (e * 0.3 + 0.7, 2.1, 15, 2.2), (e * 0.3 - 1.6, 2.2, 12, 2.0), (math.pi / 2, 1.8, 26, 2.2)):
            d = polar(a, 1.0) if e > 0 else V(-math.cos(a), math.sin(a), 0)
            c = V(x, y, 0)
            rope(q, [c + d * r0 * 2.6 - UP, c + d * r0 * 2.1 + UP * 3, c + d * r0 * 1.15 + UP * 7, c + d * r0 * 0.9 + UP * (z1 * 0.75), c + d * r0 * 0.6 + UP * z1], [rr * 1.7, rr * 1.3, rr * 1.0, rr * 0.8, 0.5])
        lump(q, (x + e * 1.4, y - 2.6, 0.4), (6.4, 5.0, 2.6))
    melt(s, ice, "frost_ice", 0.55, 430, 5)
    for dx, dy, L, w in ((-e * 3.2, -3.3, 5.6, 0.85), (e * 1.6, -3.6, 3.2, 0.6), (e * 3.3, 2.0, 7.0, 0.95)):
        icicle(k, (x + dx, y + dy, top + 3.5), L, w, "frost_ice_hang", n=4, sides=7)
    snow(s, (x, y, h + 9), 3.9, 3.9, 1.7, over=0.35, seed=x, sec=12)


def vaultdoor(s):
    """The sealed vault: a round door of stone and gold standing ajar, and warm light behind it."""
    k, rng = s.k, s.rng
    C = V(0, 0, 25.0)
    F0 = T(C) @ FRONT                                        # the ring's own frame: +z looks at the viewer
    # the hill behind and beside it
    for a in ((-24.5, 6, 19, 13, 43, 2, 0, 0, 1), (24.5, 6.5, 19, 13, 37, 2, 0, 0, 2), (-9.6, 8.5, 22, 11, 53.5, 2, 0, 0, 3), (10.6, 9, 21, 11, 49.5, 2, 0, 0, 5), (-34, 1, 9, 11, 21, 2, 0, 1.3, 4), (34, 1, 9, 10, 15, 2, 0, 1.3, 6)):
        crag(s, *a)
    # masonry round the opening
    z = 0.0
    rows = [(4.4, 25.5), (4.2, 25.5), (4.4, 25.0), (4.4, 24.6), (4.4, 24.6), (4.4, 24.0), (4.4, 23.0), (4.4, 21.5), (4.2, 19.0), (3.6, 15.0), (3.4, 10.0)]
    for i, (h, half) in enumerate(rows):
        zm = z + h / 2
        inner = math.sqrt(max(0.0, 18.6 ** 2 - (abs(zm - C.z)) ** 2)) if abs(zm - C.z) < 18.6 else 0.0
        for e in (-1, 1):
            cut = half - (2.6 if e > 0 and i in (6, 8) else 0) - (1.6 if e < 0 and i == 9 else 0)
            x = inner
            while x < cut - 0.4:
                w = rng.uniform(5.4, 8.4)
                if cut - x - w < 3.2:
                    w = cut - x
                hid = z > 10 and x + w / 2 > (19.5 if e < 0 else 22.0)          # under the ice
                if not (z < 8 and x + w < 16) and not hid:
                    k.box((w - 0.08, 8.0 + rng.uniform(-0.5, 0.5), h - 0.08), (e * (x + w / 2), 1.5 + 0.06 * i, zm), "frost_stone" if rng.random() < 0.72 else "frost_stone_pale", 0.3)
                x += w
        z += h
    top = z
    k.box((22.5, 9.6, 1.6), (0, 1.8, top - 6.3), "frost_goldworn", 0.3)
    # throat, lit from inside
    k.lathe([(15.4, -7.0), (15.4, 5.0), (18.4, 5.0), (18.4, -7.0)], 28, "frost_lit", M=F0, closed=True)
    k.lathe([(17.0, -7.4), (17.0, -6.4), (0, -6.4)], 28, "frost_lit", M=F0)
    # ring of great wedge stones, with a gold ring let into it
    n = 14
    for i in range(n):
        a0, a1 = TAU * i / n + 0.012 + math.pi / 2 - math.pi / n, TAU * (i + 1) / n - 0.012 + math.pi / 2 - math.pi / n
        key = i == 0
        sector(k, F0, 15.5, 22.6 if key else (20.9 if i % 2 else 21.5), a0, a1, 1.0, 7.6 if key else (6.1 if i % 2 else 6.7), "frost_stone_pale" if i % 2 == 0 else "frost_stone", bevel=0.28)
    k.lathe([(17.1, 6.0), (17.1, 7.1), (17.4, 7.35), (18.3, 7.35), (18.6, 7.1), (18.6, 6.0)], 34, "frost_gold", M=F0, caps=False)
    kite(k, T((0, -7.4, 45.0)) @ FRONT, -2.4, 2.4, 1.25, 0.7, "frost_gold", math.pi / 2, 0.5)
    # the door, swung open on its hinge
    M = T((-16.4, -7.4, C.z)) @ R(-0.40, 4, "Z") @ T((16.4, 0, 0)) @ FRONT
    k.lathe([(13.6, -2.2), (14.5, -1.6), (14.5, 1.5), (13.9, 2.1), (12.4, 2.1), (0, 2.1)], 32, "frost_stone", M=M)
    k.lathe([(13.3, 2.0), (13.3, 2.7), (13.0, 3.0), (11.9, 3.0), (11.6, 2.7), (11.6, 2.0)], 32, "frost_gold", M=M, caps=False)
    k.lathe([(11.7, 1.9), (11.7, 2.3), (0, 2.3)], 32, "frost_stone_dark", M=M)
    for i in range(8):                                       # the engravings: eight long kites, and a chevron between each two
        a = TAU * i / 8 + math.pi / 8
        kite(k, M @ T((0, 0, 2.3)), 6.9, 11.5, 1.5, 0.7, "frost_goldworn" if i % 2 else "frost_stone_pale", a, 0.55)
    k.lathe([(6.9, 2.2), (6.9, 3.2), (6.5, 3.6), (5.6, 3.6), (5.3, 3.2), (5.3, 2.2)], 24, "frost_stone_pale", M=M, caps=False)
    k.lathe([(3.7, 2.2), (3.7, 3.0), (3.4, 3.3), (0, 3.3)], 8, "frost_goldworn", M=M @ R(math.pi / 8, 4, "Z"))
    k.lathe([(1.7, 3.2), (1.7, 7.0), (0, 7.0)], 12, "frost_goldworn", M=M)
    W = M @ T((0, 0, 6.6)) @ R(0.22, 4, "Z")                 # the wheel
    k.lathe([(1.9, -0.7), (2.1, 0), (1.9, 0.8), (1.0, 1.4), (0, 1.5)], 14, "frost_gold", M=W)
    k.tube([W @ polar(TAU * i / 26, 6.2) for i in range(26)], 0.62, "frost_gold", 6, closed=True)
    for i in range(5):
        d = polar(TAU * i / 5 + math.pi / 2)
        k.tube([W @ (d * 1.4), W @ (d * 4.0), W @ (d * 6.2), W @ (d * 7.4), W @ (d * 8.5)], [0.62, 0.42, 0.5, 0.42, 0.66], "frost_gold", 6)
    for i in (0, 1, 7):                                      # three square bolts drawn back in the free edge
        a = TAU * i / 8
        k.box((3.0, 2.0, 1.9), (14.6, 0, -0.1), "frost_gold", 0.2, M=M @ R(a, 4, "Z"))
    for dz in (-6.4, 6.4):                                   # hinges
        k.cyl(1.7, 5.0, (-16.4, -7.6, C.z + dz - 2.5), "frost_goldworn", 14, bevel=0.2)
        k.cyl(2.05, 0.8, (-16.4, -7.6, C.z + dz - 0.4), "frost_stone_dark", 14)
        H = T((-16.4, -7.4, C.z + dz)) @ R(-0.40, 4, "Z")
        k.box((8.0, 1.2, 2.2), (4.4, -2.6, 0), "frost_goldworn", 0.25, M=H)
        k.box((5.0, 3.0, 2.6), (-18.6, -5.6, C.z + dz), "frost_goldworn", 0.3)
    # light in the gap, and what lies behind it
    g = s.part("GlowGold")
    m, A = 16, 1.25                                          # a long crescent on the lit side of the throat
    arcs = []
    for i in range(m + 1):
        a = -A + 2 * A * i / m
        w = 0.25 + 2.3 * math.cos(a / A * math.pi / 2) ** 0.8 if 0 < i < m else 0.15
        arcs.append([F0 @ (polar(a, r) + UP * z) for r, z in ((15.55, -1.6 - w), (15.0, -1.6 - w * 0.9), (15.0, -1.6 + w * 0.9), (15.55, -1.6 + w))])
    g.loft(arcs, "deep_glow")
    # steps
    for i in range(5):
        z1 = 8.4 - 1.68 * i
        hw = 15.5 + 1.5 * i
        y0 = -14.5 - 2.7 * i
        n = 4 + (i % 2)
        x = -hw
        for j in range(n):
            w = 2 * hw / n
            k.box((w - 0.06, -y0 - 3.0, 1.9 if i < 4 else 1.72), (x + w / 2, y0 / 2 - 1.5, z1 - 0.9), "frost_stone_pale" if (i + j) % 3 == 0 else "frost_stone_bare", 0.22)
            x += w
    k.box((29.0, 10, 7.0), (0, -8.4, 3.5), "frost_stone_dark", 0.1)
    for e in (-1, 1):                                        # cheeks of the stair
        k.box((4.0, 13.5, 8.0), (e * 20.6, -10.0, 4.0), "frost_stone", 0.4)
        k.box((4.8, 14.2, 1.2), (e * 20.6, -10.0, 8.3), "frost_stone_pale", 0.3)
    guardian(s, -28.5, -12.5, 45.0, -1)
    guardian(s, 28.5, -12.5, 41.0, 1)
    for e in (-1, 1):
        lantern(s, (e * 22.4, -14.6, 27.0), 1.5)
        k.tube([(e * 26.4, -14.0, 27.4), (e * 24.0, -14.6, 28.6), (e * 22.4, -14.6, 28.2), (e * 22.4, -14.6, 26.9)], 0.32, "frost_iron", 7)

    # ice: a frozen spill over the left shoulder and down the frame, and heaps at both feet
    def spill(q):
        rope(q, [(-22, 2, 47), (-22, -2.6, 45), (-23, -4.6, 38), (-22.6, -4.8, 28), (-24, -5.4, 16), (-25, -7, 5), (-26, -8, -1)], [3.4, 3.6, 3.0, 2.6, 2.9, 3.6, 5.0])
        rope(q, [(-16, 3, 49), (-15.4, -2.4, 46), (-16.4, -5.6, 41), (-19.0, -6.4, 35.5), (-20.4, -6.2, 29)], [3.0, 3.2, 2.5, 1.7, 0.4])
        rope(q, [(-10, 4, 50), (-9.6, -1.6, 47.6), (-9.6, -5.4, 44.6), (-11.4, -7.2, 40.4)], [2.8, 2.6, 1.7, 0.3])
        rope(q, [(-27, 3, 42), (-27.5, -2.0, 39), (-28, -3.4, 30), (-28, -3.0, 20)], [3.6, 3.4, 2.4, 0.5])
        rope(q, [(-26, 4, 43), (-18, 3, 47.5), (-9, 4, 50)], [3.0, 3.2, 2.0])
        lump(q, (-25, -8.5, 0), (8, 7, 5))
    melt(s, spill, "frost_ice_tall", 0.75, 1150, 5)

    def spill2(q):
        rope(q, [(19, 3, 43), (19.6, -2.0, 40.6), (21.4, -4.4, 35.6), (23.6, -4.2, 28.0), (25.6, -4.0, 20)], [2.6, 2.8, 2.2, 1.7, 1.2])
        rope(q, [(26, 2, 37), (26.4, -2.6, 35), (27.4, -4.0, 26), (27.0, -5.0, 12), (28, -6, 2)], [3.4, 3.2, 2.2, 2.4, 4.0])
        rope(q, [(27, 3, 35.6), (20, 3, 42), (13, 4.0, 45.6)], [3.0, 2.6, 1.8])
        lump(q, (25, -7, 0), (6, 6, 3.6))
    melt(s, spill2, "frost_ice_tall", 0.75, 640, 5)
    # blades of ice behind the crown
    for foot, tip, w, d, t in (((-17, 4, 40), (-23.6, 2, 56.0), 3.0, 2.0, 0.3), ((-20, 3, 38), (-28.4, 0.4, 49.0), 2.2, 1.6, -0.4), ((18, 5, 36), (24.6, 3, 52.6), 2.8, 1.9, 0.5), ((-31, 2, 12), (-37.0, -0.6, 27.0), 2.6, 1.8, 0.4), ((33, 0, 8), (37.6, -3.0, 20.0), 2.2, 1.6, -0.3)):
        blade(k, foot, tip, w, d, "frost_blade_top" if foot[2] > 30 else "frost_blade", t)
    # snow
    for x, y, z, rx, ry, th, sd in ((-9.8, 9.6, 70, 9.4, 5.0, 2.1, 1), (11.0, 10, 70, 9.0, 5.0, 2.0, 2), (0, -4.6, 60, 3.4, 2.6, 1.3, 3), (25, 7, 60, 7.4, 5.4, 1.9, 4), (-26, 7.6, 60, 7.0, 5.0, 1.8, 5)):
        snow(s, (x, y, z), rx, ry, th, seed=sd, over=0.4, sec=12)
    for x, y, rx, ry, th, sd in ((-20.6, -10, 2.4, 6.6, 1.2, 4), (20.6, -10, 2.3, 6.6, 1.1, 5)):
        snow(s, (x, y, 14), rx, ry, th, seed=sd, drop=2.0, over=0.3, sec=12)

    def drift(q):
        for x, y, z, a, b, c in ((-13.6, -11.6, 8.3, 2.0, 3.0, 1.1), (-15.2, -15.4, 6.6, 2.8, 2.3, 1.5), (-15.4, -18.4, 4.8, 2.6, 2.6, 1.6), (-16.6, -20.8, 3.2, 4.0, 2.6, 1.9), (-15.4, -23.6, 1.4, 5.0, 2.8, 1.9),
                                 (14.8, -13.0, 8.2, 1.7, 2.2, 0.8), (16.6, -18.0, 4.9, 2.0, 2.6, 1.5), (17.4, -21.0, 3.2, 3.6, 2.8, 1.8), (17.0, -23.8, 1.4, 4.4, 2.6, 1.7)):      # blown into the corners of the stair
            lump(q, (x, y, z), (a, b, c), low=1.6)
        for x, y, a, b, c in ((-19, -26, 10, 5, 3.4), (-29, -21, 9, 6, 4.4), (-10.5, -27.6, 6, 3.0, 1.7), (20, -25, 9, 4.6, 3.0), (30, -20, 8, 6, 3.8), (36, -8, 5, 8, 4.6), (-37, -8, 5, 8, 5.4)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, drift, "frost_snow", 0.6, 760, 5)
    s.weight = 0.42


# ===========================================================================
# Ice in place of trees
# ===========================================================================

def icepillar_a(s):
    """A frozen fountain: water that rose, spread over two basins of its own making, and never came down."""
    def ice(q):
        rope(q, [(0, 0, -2), (0.3, 0, 6), (0.8, 0.2, 16), (0.2, 0, 26), (-0.5, 0, 36), (-0.4, 0, 44), (-0.4, 0, 46)], [7.4, 5.2, 3.5, 3.2, 3.6, 5.6, 6.0], sides=14)
        for a, r0, w0, tw in ((0.2, 8.6, 2.8, 0.7), (1.35, 8.0, 2.2, 0.5), (2.3, 9.6, 3.0, 0.8), (3.5, 7.6, 2.0, 0.4), (4.35, 9.8, 2.7, 0.9), (5.4, 8.2, 2.4, 0.6)):
            rope(q, [polar(a, r0, -1.4), polar(a + tw * 0.15, r0 * 0.72, 3.0), polar(a + tw * 0.4, 3.7, 12), polar(a + tw * 0.7, 2.8, 24), polar(a + tw, 3.6, 34), polar(a + tw * 1.1, 6.0, 43)],
                 [w0 * 1.25, w0, w0 * 0.72, w0 * 0.5, w0 * 0.6, w0 * 0.9])
        lump(q, (-0.4, 0, 45.6), (9.6, 9.0, 2.7), 18)                         # the upper basin, and what runs over its edge
        lump(q, (3.4, -2.4, 44.6), (7.0, 6.6, 2.4), 14)
        for a, r, L, w in ((0.25, 9.2, 8.0, 1.7), (0.85, 9.0, 4.4, 1.9), (1.7, 8.0, 10.5, 1.8), (2.45, 8.2, 5.0, 2.0), (3.15, 8.8, 9.0, 1.7), (3.75, 8.4, 5.6, 1.9), (4.4, 8.0, 12.5, 1.9), (5.05, 8.8, 5.0, 2.1), (5.65, 9.8, 7.0, 1.8)):
            e = polar(a, r)
            rope(q, [e * 0.8 + UP * 45.6, e + UP * 44.6, e * 1.02 + UP * (44.0 - L * 0.5), e * 0.99 + UP * (43.8 - L)], [w * 0.9, w, w * 0.62, 0.28])
        c = polar(3.7, 4.6)                                                    # the lower one, on one side only
        lump(q, c + UP * 25.6, (5.2, 4.8, 1.9), 14)
        for a, L, w in ((2.7, 4.6, 1.3), (3.5, 8.0, 1.6), (4.3, 5.4, 1.4)):
            e = c + polar(a, 3.8)
            rope(q, [e * 0.9 + UP * 25.6, e + UP * 24.6, e * 1.02 + UP * (24.2 - L * 0.5), e * 1.0 + UP * (24.0 - L)], [w * 0.9, w, w * 0.62, 0.25])
    melt(s, ice, "frost_ice_tall", 0.6, 2700, 4)
    def white(q):
        lump(q, (-0.4, 0, 47.0), (9.4, 8.8, 2.3), 18)
        lump(q, (2.6, -1.6, 47.0), (7.6, 7.0, 2.7), 14)
        lump(q, (-4.6, 2.0, 47.0), (5.0, 4.8, 2.7), 12)
        lump(q, polar(3.72, 6.2) + UP * 26.7, (3.8, 3.7, 1.5), 12)
    melt(s, white, "frost_snow", 0.6, 520, 5, ground=False)
    rocks(s, ((9.2, -4.6, 4.6, 3.8, 3.2), (-9.6, 1.0, 4.0, 4.6, 2.8)))

    def bank(q):
        for x, y, a, b, c in ((-4.6, -9.0, 5.6, 2.6, 1.7), (8.6, -6.4, 4.0, 2.4, 1.4), (-9.6, 4.0, 3.4, 4.4, 1.8), (6.0, 8.6, 5.4, 2.6, 1.7)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.5, 300, 6)
    s.weight = 0.6


def icepillar_b(s):
    """Twin ice firs: spray that froze as it fell, skirt over skirt, with snow lying thick on each."""
    k = s.k

    def skirt(c, r, h, n, turn, amp=0.13):
        """A bell of ice with an uneven, swinging hem, and a quilt of snow over its shoulders."""
        m = n * 5
        A = [TAU * i / m for i in range(m)]
        lobe = lambda a: math.cos(n * a + turn + 0.5 * math.sin(a + turn))
        big = lambda a: 1 + 0.10 * math.sin(2 * a + turn * 2.0)
        hem = lambda a: -h * (0.10 * lobe(a) + 0.13 * math.sin(2 * a + turn) + 0.08 * math.sin(3 * a + turn * 3))
        def ring(q, z, w, dz=0.0):
            return [c + polar(a, r * q * big(a) * (1 + amp * w * lobe(a))) + UP * (h * z + hem(a) * w + dz) for a in A]
        k.loft([ring(0.50, 0.44, 0.4), ring(0.86, 0.10, 0.9), ring(1.0, -0.20, 1.3), ring(1.0, -0.36, 1.6), ring(0.88, -0.36, 1.5), ring(0.45, 0.02, 0.5)], "frost_ice_tall")
        t = 0.055 * r + 0.18
        k.loft([ring(0.10, 1.0, 0, t), ring(0.52, 0.53, 0.4, t * 1.6), ring(0.80, 0.19, 0.95, t * 1.3), ring(0.88, 0.08, 1.35, t * 0.5), ring(0.84, 0.10, 1.3, -t)], "frost_snow")

    def fir(x, y, H, r, tiers, lean):
        at = lambda z: V(x + lean[0] * (z / H) ** 1.7, y + lean[1] * (z / H) ** 1.7, z)
        for i, (z, q, h, n) in enumerate(tiers):
            skirt(at(H * z), r * q, h, n, x + i * 1.9)
        rope(k, [at(H * 0.80), at(H * 0.88), at(H * 0.95), at(H)], [r * 0.17, r * 0.13, r * 0.07, 0.06], "frost_ice_tall", 8)

    def trunk(q):
        for x, y, r, h in ((-3.6, 0.6, 5.0, 9.0), (7.0, -2.4, 3.9, 6.5)):
            rope(q, [(x, y, -1.5), (x, y, 2.0), (x + 0.2, y, h)], [r, r * 0.68, r * 0.5], sides=12)
            for i in range(5):
                a = i * TAU / 5 + x + 0.35 * math.sin(i * 2.1)
                L = r * (1.25 + 0.2 * math.sin(i * 2.6))
                rope(q, [V(x, y, h * 0.62), V(x, y, 0) + polar(a, r * 0.72, 1.9), V(x, y, 0) + polar(a, L, -0.8)], [r * 0.2, r * 0.3, r * 0.36])
    melt(s, trunk, "frost_ice_tall", 0.5, 400, 4)
    fir(-3.6, 0.6, 34.0, 8.0, ((0.22, 1.0, 7.0, 5), (0.42, 0.80, 6.2, 5), (0.60, 0.59, 5.4, 4), (0.76, 0.38, 4.6, 4)), (2.2, 0.3))
    fir(7.0, -2.4, 21.5, 6.0, ((0.25, 1.0, 5.0, 5), (0.50, 0.74, 4.4, 4), (0.72, 0.46, 3.8, 4)), (1.8, -0.4))

    def bank(q):
        for x, y, a, b, c in ((-7.4, -4.4, 4.6, 2.6, 1.5), (4.2, -6.4, 5.0, 2.2, 1.4), (1.6, 4.4, 6.0, 2.8, 1.7), (11.0, 0.6, 2.8, 3.4, 1.3)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.42, 260, 6)
    s.weight = 0.65


def icespire(s):
    """Four great blades of ice leaning out of a drift."""
    k = s.k
    blade(k, (0.0, 0.8, -1), (2.6, 0.6, 30.5), 3.9, 2.7, turn=0.25)
    blade(k, (-2.8, -0.6, -1), (-9.0, -1.8, 20.5), 3.0, 2.1, turn=-0.35, side=-0.4)
    blade(k, (3.6, -1.6, -1), (9.8, -4.4, 14.5), 2.5, 1.8, turn=0.7)
    blade(k, (-0.6, -2.8, -1), (-2.0, -6.4, 9.2), 1.9, 1.4, turn=0.1, side=-0.3)

    def drift(q):
        for x, y, a, b, c in ((0, -0.6, 6.6, 5.4, 3.0), (-4.8, -2.0, 4.4, 3.6, 2.4), (5.4, -2.4, 4.6, 3.6, 2.2), (1.2, 3.6, 5.4, 3.4, 2.6), (-7.8, -3.0, 2.6, 2.2, 1.0)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, drift, "frost_snow", 0.45, 420, 6)
    rocks(s, ((8.6, 1.6, 4.2, 3.6, 3.0), (-6.8, 2.4, 3.6, 3.2, 2.4)))


def limb(k, pts, r0, r1, sides=8, key="frost_bark"):
    q = sm([Vector(p) for p in pts])
    n = len(q) - 1
    k.tube(q, [r0 + (r1 - r0) * (i / n) ** 0.8 for i in range(n + 1)], key, sides)
    return q


def pad(s, c, r, key="frost_snow", tris=170, seed=0):
    """A heavy cushion of snow on a limb: three soft humps on top, nearly flat underneath."""
    c = Vector(c)

    def f(q):
        lump(q, c, r, 14, low=0.35)
        for i, (d, w, h) in enumerate(((0.46, 0.60, 1.05), (0.60, 0.50, 0.72), (0.56, 0.46, 0.80))):
            a = seed + i * 2.2
            lump(q, c + V(math.cos(a) * r[0] * d, math.sin(a) * r[1] * d, r[2] * 0.14), (r[0] * w, r[1] * w, r[2] * h), 12, low=0.45)
    melt(s, f, key, min(r) * 0.2, tris, 3, ground=False)


def frosttree(s):
    """A bare old tree in a skin of ice, a few heavy cushions of snow on its arms."""
    k = s.k
    arms = [([(-0.9, 0.2, 9.0), (-4.0, -1.2, 11.8), (-7.6, -2.0, 13.2), (-10.6, -2.4, 14.2)], 1.45), ([(-0.4, 0.2, 13.2), (3.4, -1.6, 15.0), (7.2, -2.6, 15.8), (10.0, -2.8, 17.0)], 1.35),
            ([(1.0, 0, 16.6), (-2.0, 1.6, 20.4), (-5.4, 2.4, 22.0), (-7.6, 2.4, 23.2)], 1.25), ([(1.2, 0, 19.8), (3.8, 0.8, 23.4), (6.6, 1.6, 24.8), (8.8, 1.8, 25.6)], 1.1), ([(0.4, 0.1, 15.2), (1.0, 3.6, 17.8), (1.6, 6.6, 18.9), (2.0, 8.6, 19.8)], 1.1),
            ([(-6.0, -1.7, 12.6), (-7.4, -3.4, 13.4), (-9.0, -4.2, 14.2)], 0.7), ([(5.6, -2.2, 15.4), (6.6, -1.0, 16.2), (7.4, 0.2, 17.0)], 0.65), ([(-3.8, 2.0, 21.2), (-4.4, 0.8, 22.4), (-5.4, 0.2, 23.2)], 0.6),
            ([(0.9, -0.5, 25.0), (2.6, -1.4, 26.8), (3.6, -1.6, 28.0)], 0.6), ([(0.9, -0.5, 24.4), (-0.8, 0.2, 26.6), (-1.8, 0.4, 28.0)], 0.6)]

    def wood(q):
        rope(q, [(0.4, 0, -0.6), (0.2, 0, 3), (-1.0, 0.2, 8), (-0.6, 0.2, 13), (1.2, 0, 17.4), (1.4, 0, 21.4), (0.8, -0.5, 25.0), (1.2, -0.7, 28.0)], [3.0, 2.3, 2.05, 1.95, 1.7, 1.3, 0.95, 0.6], sides=12)
        for a, L, h in ((0.3, 5.2, 4.4), (1.5, 4.2, 3.4), (2.7, 5.6, 5.0), (3.9, 4.8, 3.6), (5.0, 5.8, 4.6)):          # roots
            rope(q, [V(0, 0, h), polar(a, 2.1, h * 0.42), polar(a + 0.15, L * 0.7, 0.55), polar(a + 0.35, L, -0.5)], [1.0, 1.05, 0.85, 0.5])
        for a, r in arms:
            rope(q, a, [r, r * 0.8, r * 0.62, r * 0.42])
        rope(q, [(-1.0, -1.7, 8.6), (-1.7, -1.7, 7.4), (-1.5, -2.0, 5.0), (-1.2, -2.6, 2.6), (-1.4, -3.4, 0)], [0.5, 0.75, 0.75, 0.9, 1.3])     # ice run down the bole
    melt(s, wood, "frost_bark", 0.3, 1900, 2)
    for a, r in (([(-3.2, -0.9, 11.2), (-3.6, 0.6, 13.4), (-3.2, 1.4, 16.0), (-4.0, 1.6, 18.2)], 0.42), ([(3.0, -1.4, 14.8), (4.2, -2.8, 14.6), (6.0, -4.2, 15.0), (6.8, -5.4, 16.6)], 0.4), ([(-1.4, 1.4, 19.8), (-1.6, 2.6, 22.2), (-1.0, 3.2, 24.6)], 0.36), ([(4.0, 0.9, 23.4), (4.6, 2.6, 23.2), (6.0, 4.0, 24.4)], 0.32)):
        limb(k, a, r, 0.06, 6)                               # bare twigs between them
    for c, r, sd in (((-8.4, -2.6, 14.1), (4.5, 3.6, 2.9), 0.4), ((7.9, -2.2, 16.6), (4.1, 3.4, 2.7), 2.0), ((-5.9, 1.9, 22.9), (3.8, 3.2, 2.5), 1.0), ((6.9, 1.7, 25.5), (3.3, 2.9, 2.2), 2.8), ((0.9, -0.5, 27.9), (4.3, 3.6, 3.2), 0.2), ((1.8, 7.2, 19.6), (3.3, 3.0, 2.2), 1.2)):
        pad(s, c, r, seed=sd)
    for x, y, z, L, r in ((-10.6, -2.6, 13.7, 3.4, 0.42), (-6.4, -4.2, 13.7, 1.8, 0.3), (10.0, -2.6, 16.2, 2.8, 0.38), (-7.4, 1.4, 22.6, 2.4, 0.34), (5.9, 0.6, 25.2, 2.8, 0.36)):
        icicle(k, (x, y, z), L, r, "frost_ice_clear", sides=6, n=4)

    def foot(q):
        for x, y, a, b, c in ((-2.4, -3.0, 5.4, 3.2, 1.7), (4.0, 1.8, 4.2, 3.4, 1.5), (-3.8, 2.8, 3.4, 3.0, 1.2)):
            lump(q, (x, y, -0.1), (a, b, c))
    melt(s, foot, "frost_snow", 0.4, 220, 6)
    s.weight = 0.8


def frosttree_small(s):
    """A young one, bent by the wind off the vault."""
    k = s.k

    def wood(q):
        rope(q, [(-0.4, 0, -0.4), (-0.4, 0, 2), (0.2, 0.1, 5.4), (1.8, 0, 8.4), (4.0, -0.2, 10.4), (6.6, -0.3, 11.8)], [1.5, 1.05, 0.88, 0.72, 0.52, 0.3], sides=11)
        for a, L in ((0.5, 2.6), (2.2, 2.2), (3.6, 2.8), (5.1, 2.5)):
            rope(q, [V(-0.4, 0, 2.0), V(-0.4, 0, 0) + polar(a, 1.1, 0.75), V(-0.4, 0, 0) + polar(a + 0.2, L, -0.3)], [0.55, 0.55, 0.3])
        for a, r in (([(0.0, 0, 4.6), (-1.8, -0.8, 6.6), (-3.6, -1.1, 7.6)], 0.66), ([(1.4, 0, 7.8), (0.4, 0.8, 10.2), (-0.4, 1.0, 12.2)], 0.58), ([(-1.6, -0.7, 6.4), (-2.8, 0.2, 7.4), (-3.8, 0.5, 8.0)], 0.36)):
            rope(q, a, [r, r * 0.75, r * 0.45])
    melt(s, wood, "frost_bark", 0.17, 820, 2)
    for a, r in (([(0.9, 0, 6.6), (2.4, 1.6, 7.4), (3.2, 2.8, 9.2)], 0.28), ([(3.0, -0.2, 9.6), (4.0, -1.8, 9.8), (5.2, -2.6, 11.0)], 0.26)):
        limb(k, a, r, 0.05, 6)
    for c, r, sd in (((-3.4, -0.6, 7.9), (2.5, 2.1, 1.7), 0.5), ((-0.3, 1.0, 12.2), (2.3, 2.0, 1.7), 2.1), ((6.0, -0.4, 11.8), (2.8, 2.2, 1.7), 0.2)):
        pad(s, c, r, seed=sd, tris=150)
    for x, y, z, L, r in ((-4.7, -0.9, 7.6, 1.8, 0.25), (7.6, -0.6, 11.5, 2.2, 0.28)):
        icicle(k, (x, y, z), L, r, "frost_ice_clear", sides=6, n=4)

    def foot(q):
        lump(q, (0.2, -1.1, 0), (2.8, 1.9, 1.0))
        lump(q, (-1.8, 0.9, 0), (2.0, 1.7, 0.75))
    melt(s, foot, "frost_snow", 0.26, 130, 6)


# ===========================================================================
# Set pieces
# ===========================================================================

def icearch(s):
    """A bridge of ice and snowed rock over the trail."""
    k = s.k
    for a in ((-23.4, 1.0, 11, 12, 19.0, 3, 0.1, 0, 1), (23.6, 0.6, 11, 12, 22.0, 3, -0.1, 0, 2), (-27.4, -3.6, 7, 7, 8.4, 1, 0.3, 0, 3), (27.2, -4.4, 7, 7, 9.0, 1, 0.2, 0, 4), (-20.6, -4.6, 6.0, 6, 10.4, 2, 0, 0, 5), (20.4, 4.6, 6.2, 6, 12.4, 2, 0, 0, 6), (20.2, -5.0, 5.0, 5, 5.4, 1, 0, 0, 7), (-19.4, 5.0, 5.4, 5, 5.0, 1, 0, 0, 8)):
        crag(s, *a)
    def ice(q):
        rope(q, [(-23, 0, 6), (-21.4, 0, 16), (-17.4, 0, 25.0), (-10, 0.2, 31.0), (0, 0, 33.4), (10, -0.2, 31.4), (17.8, 0, 26.0), (22.2, 0, 17), (23.4, 0, 5)], [4.4, 4.0, 3.5, 2.7, 2.5, 3.1, 3.4, 4.1, 4.6], sides=14)
        rope(q, [(5, -2.0, 34.4), (12, -4.0, 31.6), (17.6, -4.6, 25.0), (20.6, -4.6, 16), (21.8, -5.6, 6), (22.4, -7.4, -1)], [1.4, 2.2, 2.4, 2.2, 2.7, 3.6])
        rope(q, [(-9, 2.6, 33.0), (-15.6, 4.0, 28.4), (-20.0, 4.4, 19), (-21.4, 5.4, 8), (-22, 7, -1)], [1.6, 2.4, 2.4, 2.8, 3.6])
        rope(q, [(-8, -2.4, 32.6), (-14.6, -4.2, 28.6), (-19.4, -4.6, 20), (-21.6, -5.4, 9), (-22.6, -7.0, -1)], [1.4, 2.2, 2.2, 2.0, 3.4])
        for x, y, z, L, w in ((-9.0, -3.6, 31.4, 5.6, 1.5), (5.0, -3.0, 33.4, 5.4, 1.5), (9.0, 3.2, 32.0, 6.0, 1.6), (17.4, 3.4, 26, 10, 1.9)):
            e = -1 if x < 0 else 1
            rope(q, [(x, y * 0.7, z + 1), (x, y, z), (x + e * 0.5, y * 1.05, z - L * 0.5), (x + e * 0.8, y, z - L)], [w, w, w * 0.7, 0.25])
    melt(s, ice, "frost_ice_tall", 0.62, 2100, 4)
    for x, y, L, r in ((-6.2, 0.6, 3.6, 0.8), (1.8, 0.8, 4.6, 0.95)):
        icicle(k, (x, y, 31.2), L, r, "frost_ice_tall")

    def quilt(q):                                            # one long quilt of snow over the back of it
        rope(q, [(-20.4, 0.2, 24.6), (-15.4, 0.4, 31.2), (-8, 0.2, 35.0), (0.6, 0.0, 35.6), (8.4, 0, 34.2), (15.4, 0.2, 30.8), (20.8, 0, 24.6)], [1.2, 2.5, 2.8, 2.2, 2.7, 2.6, 1.2], sides=12)
        rope(q, [(-14.0, -1.6, 31.6), (-5, 1.2, 35.0), (5, -1.2, 34.8), (13.4, 1.6, 31.2)], [2.6, 2.6, 2.4, 2.6], sides=12)
    melt(s, quilt, "frost_snow", 0.55, 640, 5, ground=False)
    for x, y, z, rx, ry, th, sd in ((-25.8, 1.2, 28, 3.6, 5.0, 1.5, 1), (26.4, 1.0, 31, 3.4, 5.0, 1.6, 2), (-20.8, -5.4, 13, 2.6, 2.3, 1.0, 3), (27.4, -4.6, 13, 3.0, 3.0, 1.2, 4), (-27.6, -3.8, 13, 3.0, 3.0, 1.2, 6)):
        snow(s, (x, y, z), rx, ry, th, seed=sd, drop=1.1)

    def drift(q):
        for x, y, a, b, c in ((-24, -7.0, 7, 3.0, 2.2), (-22.4, 7.0, 6, 3.0, 1.8), (24, -7.6, 6.4, 2.8, 2.0), (25, 6.8, 7, 3.2, 2.2)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, drift, "frost_snow", 0.55, 340, 6)
    s.weight = 0.6


def frozenfalls(s):
    """A waterfall stopped in mid fall, parting round a hollow where the ice shines."""
    k = s.k
    for a in ((-15.6, 3, 14, 13, 33, 3, 0, 0, 1), (16.0, 3, 14, 13, 28, 3, 0, 0, 2), (-8.6, 7, 14, 9, 40.5, 3, 0, 0, 3), (8.6, 7, 14, 9, 37.0, 3, 0, 0, 5), (-21.4, -2, 9, 9, 15, 2, 0, 0, 4), (21.4, -2, 9, 9, 11, 2, 0, 0, 6), (-14.4, -5.8, 7, 6, 7.4, 1, 0.2, 0, 7), (15.6, -5.8, 6.4, 6, 5.6, 1, -0.2, 0, 8)):
        crag(s, *a)
    stone(s, (21, 9, 21.5), (0, 3.4, 0))

    def fall(q):
        # the upper drop: broad folds side by side
        for x, w, z1, dy, sway in ((-6.6, 2.3, 18.5, 0.2, -0.9), (-3.0, 2.7, 17.5, -1.0, -0.3), (1.0, 2.5, 18.0, -0.5, 0.3), (4.4, 2.6, 17.5, -1.1, 0.6), (7.6, 1.9, 19.5, 0.2, 1.0)):
            rope(q, [(x * 0.85, 7.5, 38.4), (x * 0.88, 3.4, 38.2), (x * 0.92, 0.6 + dy * 0.6, 35.6), (x + sway * 0.4, -0.4 + dy, 28), (x + sway, -1.4 + dy, z1)], [w * 0.95, w, w * 1.05, w * 0.98, w * 1.1])
        # the lip half way, then two streams with a hollow between them
        rope(q, [(-9.4, -1.0, 18.4), (-3, -2.6, 19.0), (3.4, -2.6, 18.8), (9.6, -1.0, 18.2)], [2.2, 2.7, 2.6, 2.1])
        for x, w, dy, foot in ((-10.4, 2.2, 0.2, -11.8), (-6.9, 2.7, -1.2, -7.6), (-3.4, 2.3, -0.7, -5.4), (4.0, 2.5, -1.3, 6.4), (8.8, 2.5, -1.3, 9.8), (11.4, 1.7, 0.3, 12.6)):
            rope(q, [(x * 0.95, -1.2 + dy * 0.6, 18.8), (x, -3.0 + dy, 15), (x * 0.99, -3.4 + dy, 8), (foot, -4.6 + dy, 1.6), (foot * 1.05, -6.4 + dy, -1.2)], [w, w * 1.0, w * 0.92, w * 1.2, w * 1.5])
        for x, L in ((-0.9, 4.0), (1.5, 6.6)):    # drips over the hollow
            rope(q, [(x, -2.8, 18.4), (x * 1.05, -3.4, 18.4 - L * 0.55), (x * 1.05, -3.2, 18.4 - L)], [1.6, 0.95, 0.25])
    melt(s, fall, "frost_ice_falls", 0.62, 2500, 4)
    g = s.part("GlowIce")
    for foot, tip, w, a in (((0.3, -2.2, 0.2), (0.7, -2.4, 11.4), 1.15, 0.1), ((2.3, -2.6, 0.2), (3.0, -2.9, 6.8), 0.85, 0.5), ((-1.5, -2.6, 0.2), (-2.3, -2.9, 5.0), 0.75, -0.4)):
        blade(g, foot, tip, w, w * 0.7, "deep_glow", a)      # ice that shines, back in the hollow

    for x, y, z, L, r in ((1.9, -4.4, 13.0, 4.4, 0.6),):       # and two icicles before it
        icicle(k, (x, y, z), L, r, "frost_ice")

    def pool(q):
        rope(q, [(2.6, -5.0, -0.4), (2.5, -4.8, 1.8), (2.3, -4.7, 4.6)], [1.7, 0.95, 0.2])
        lump(q, (0, -8.4, -0.3), (12.5, 5.6, 1.5), sides=20)
        lump(q, (-6.6, -7.6, 0), (5.0, 3.6, 1.8))
        lump(q, (7.4, -7.6, 0), (4.4, 3.4, 1.6))
    melt(s, pool, "frost_ice", 0.5, 420, 5)

    def bank(q):
        for x, y, a, b, c in ((-14.4, -10.0, 6.6, 3.8, 2.8), (-7.4, -13.4, 6.0, 2.4, 1.5), (14.4, -9.6, 6.0, 4.0, 2.5), (9.0, -13.0, 4.6, 2.2, 1.2), (-21, -7, 4.6, 4, 2.6), (21, -7, 4.4, 4, 2.2)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.55, 460, 6)
    for x, y, z, rx, ry, th, sd in ((-16.4, 2.4, 50, 6.0, 5.4, 1.9, 1), (16.8, 2.4, 50, 6.0, 5.4, 1.8, 2), (-9.4, 7.4, 60, 6.0, 4.0, 1.8, 3), (9.6, 7.4, 60, 6.0, 4.0, 1.7, 4), (-21.6, -1.8, 22, 4.0, 4.2, 1.5, 5), (21.6, -1.8, 18, 4.0, 4.2, 1.4, 6), (-14.6, -5.8, 13, 3.2, 2.7, 1.1, 7), (15.6, -5.8, 11, 3.0, 2.7, 1.0, 8)):
        snow(s, (x, y, z), rx, ry, th, seed=sd)
    s.weight = 0.6


def icelake(s):
    """A still, frozen pond behind its bank of snow."""
    k = s.k
    n = 32
    rad = lambda a: 1 + 0.09 * math.sin(2 * a + 0.6) + 0.06 * math.sin(3 * a + 2)
    ring = lambda q, z: [V(math.cos(TAU * i / n) * 13.0 * q * rad(TAU * i / n), math.sin(TAU * i / n) * 9.0 * q * rad(TAU * i / n), z) for i in range(n)]
    k.loft([ring(1.0, 0), ring(1.0, 0.42), ring(0.97, 0.55), ring(0.5, 0.56), ring(0.02, 0.56)], "frost_lake")

    def crack(pts, w):
        """A long clean line in the ice, fine at both ends."""
        q = sm([V(x, y, 0) for x, y in pts])
        m = len(q) - 1
        rings = []
        for i, p in enumerate(q):
            d = (q[min(m, i + 1)] - q[max(0, i - 1)]).normalized()
            o = V(-d.y, d.x, 0) * w * (0.12 + 0.88 * math.sin(math.pi * min(1.0, (i + 0.3) / (m + 0.6))) ** 0.7)
            rings.append([p + o + UP * 0.5, p + o * 0.7 + UP * 0.60, p - o * 0.7 + UP * 0.60, p - o + UP * 0.5])
        k.loft(rings, "frost_snow")
    crack([(-9.6, 2.6), (-5.0, 1.2), (-1.4, 1.8), (3.0, -0.8), (6.8, -1.2), (10.6, -3.6)], 0.15)
    crack([(-1.4, 1.75), (0.2, 3.6), (3.4, 4.8), (4.8, 6.6)], 0.11)
    crack([(3.0, -0.75), (2.0, -3.2), (3.0, -5.6), (2.4, -7.6)], 0.10)

    def bank(q):
        for i in range(26):
            a = 0.10 + (TAU - 1.5) * i / 25 - math.pi / 2 + 0.75     # open towards the viewer
            t = i / 25
            h = 0.9 + 1.5 * math.sin(math.pi * t) ** 1.2 * (0.7 + 0.3 * math.sin(i * 0.9))
            w = 1.5 + 1.3 * math.sin(math.pi * t)
            f = 1.04 + 0.05 * math.sin(i * 1.3)
            lump(q, (math.cos(a) * 13.6 * f * rad(a), math.sin(a) * 9.6 * f * rad(a), 0.0), (w * 1.3, w * 1.2, h))
    melt(s, bank, "frost_snow", 0.45, 900, 7)
    for x, y, a, b, c in ((-13.6, 5.4, 5.4, 4.4, 4.6), (-10.2, 8.4, 4.0, 3.4, 3.2), (14.6, 3.8, 3.8, 3.2, 2.8)):
        stone(s, (a, b, c), (x, y, 0))
    snow(s, (-13.6, 5.4, 9), 2.4, 2.0, 1.1, seed=2)
    blade(k, (9.6, 8.8, -0.5), (11.6, 9.6, 8.4), 1.5, 1.05, "frost_blade", 0.2)
    blade(k, (7.8, 9.4, -0.5), (6.0, 10.2, 5.2), 1.15, 0.8, "frost_blade", -0.4, side=-0.3)
    blade(k, (11.6, 7.6, -0.5), (14.2, 7.6, 4.4), 0.95, 0.7, "frost_blade", 0.5)


def shaft(k, M, r, hs, broken=False):
    """Drums and gold bands of an Agartha column, up +z of M. Returns its height."""
    z = 0.0
    for i, h in enumerate(hs):
        last = broken and i == len(hs) - 1
        P.drum(k, M @ T((0, 0, z)) @ R(i * 0.2, 4, "Z"), r * (1 - 0.035 * i), h, "frost_stone_bare", 20, tip=(lambda j: 0.9 * math.sin(j * TAU / 20 + 1) + 0.35 * math.sin(j * TAU / 10)) if last else None)
        z += h
        if not last:
            rr = r * (1 - 0.035 * i)
            k.lathe([(rr * 0.95, -0.55), (rr * 1.07, -0.42), (rr * 1.11, 0), (rr * 1.07, 0.42), (rr * 0.95, 0.55)], 18, "frost_gold", M=M @ T((0, 0, z)), caps=False)
    return z


def frozencolumn(s):
    """A column of old Agartha, one side of it lost in ice."""
    k = s.k
    k.box((7.6, 7.6, 1.5), (0, 0, 0.75), "frost_stone", 0.25)
    k.box((6.2, 6.2, 1.1), (0, 0, 1.95), "frost_stone_pale", 0.22)
    k.lathe([(2.9, 0), (3.05, 0.5), (2.5, 1.1)], 18, "frost_goldworn", at=(0, 0, 2.4))
    z = 3.4 + shaft(k, T((0, 0, 3.4)), 2.25, (6.0, 5.6, 5.0))
    k.lathe([(2.0, -0.2), (2.3, 0.5), (2.35, 1.0), (3.3, 2.3), (3.35, 2.7)], 8, "frost_goldworn", at=(0, 0, z), rot=math.pi / 8)
    k.box((6.8, 6.8, 1.5), (0, 0, z + 3.3), "frost_stone_pale", 0.28)
    k.box((5.2, 5.2, 1.0), (0.1, 0, z + 4.5), "frost_stone", 0.22)
    for i in range(4):
        kite(k, T((0, 0, z + 3.3)) @ R(i * math.pi / 2, 4, "Z") @ FRONT @ T((0, 0, 3.34)), -1.3, 1.3, 0.5, 0.24, "frost_gold", 0.0, 0.5)

    def ice(q):
        for a, z1, r, o in ((0.2, 17.5, 1.9, 1.5), (1.2, 14.0, 1.8, 1.6), (-0.9, 11.5, 1.75, 1.7), (2.3, 9.5, 1.6, 1.8), (-1.8, 6.5, 1.3, 2.0)):
            rope(q, [polar(a, 5.0, -1), polar(a, 3.9, 2.0), polar(a, o + 0.9, 5.0), polar(a + 0.1, o, z1 * 0.72), polar(a + 0.15, o * 0.95, z1)], [r * 1.5, r * 1.2, r, r * 0.75, 0.35])
        lump(q, (2.4, -0.4, 0), (4.6, 4.6, 2.2))
    melt(s, ice, "frost_ice", 0.42, 850, 5)
    # ice poured over one corner of the capital
    def cap_ice(q):
        rope(q, [(0.6, 0, z + 5.0), (2.8, -1.4, z + 4.8), (3.7, -1.9, z + 3.0), (3.7, -2.0, z - 0.6), (3.6, -1.9, z - 3.6)], [1.3, 1.4, 1.1, 0.7, 0.18])
        rope(q, [(0.6, 1, z + 5.0), (3.0, 1.2, z + 4.8), (3.8, 1.4, z + 3.0), (3.8, 1.4, z + 0.4)], [1.3, 1.4, 1.0, 0.2])
    melt(s, cap_ice, "frost_ice_tall", 0.36, 330, 4)
    icicle(k, (-2.2, -2.8, z + 2.6), 2.6, 0.42, "frost_ice_hang", n=4)
    snow(s, (0, 0, z + 12), 3.0, 3.0, 1.3, seed=1, over=0.3)

    def bank(q):
        for x, y, a, b, c in ((-3.2, -4.2, 3.2, 1.7, 1.1), (3.8, -4.8, 3.4, 1.7, 1.0), (-1.0, 4.6, 4.6, 1.8, 1.3), (6.2, 1.6, 2.0, 2.8, 1.1)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.3, 240, 6)


def frozencolumnfallen(s):
    """The same, broken and half sunk in ice."""
    k = s.k
    base = R(math.pi / 2, 4, "Y")
    k.box((7.0, 7.0, 1.4), (0, 0, 0), "frost_stone", 0.25, M=T((-11.2, 0.4, 2.9)) @ R(0.10, 4, "Z") @ R(1.32, 4, "Y"))
    k.lathe([(2.9, 0), (3.0, 0.5), (2.4, 1.2)], 18, "frost_goldworn", M=T((-10.4, 0.4, 2.7)) @ R(0.05, 4, "Z") @ base)
    shaft(k, T((-9.4, 0.4, 2.3)) @ R(0.05, 4, "Z") @ base, 2.25, (6.0, 5.2), broken=True)
    shaft(k, T((3.8, 0.0, 2.05)) @ R(-0.26, 4, "Z") @ base, 2.1, (4.6,), broken=True)
    M = T((11.6, -2.6, 0)) @ R(-0.5, 4, "Z") @ R(0.42, 4, "Y")       # the capital, tipped on its corner
    k.box((5.8, 5.8, 1.4), (0, 0, 1.6), "frost_stone_pale", 0.26, M=M)
    k.lathe([(2.9, 0), (2.85, 0.4), (2.0, 1.7), (1.95, 2.2)], 8, "frost_goldworn", M=M @ T((0, 0, 2.3)) @ R(math.pi / 8, 4, "Z"))
    stone(s, (2.8, 2.2, 1.8), (2.2, -2.6, 0))
    stone(s, (3.6, 3.0, 2.2), (7.6, 3.2, 0))

    def ice(q):
        lump(q, (-3.4, 1.8, 0), (7.0, 4.0, 3.2))
        lump(q, (-7.6, -1.6, 0), (4.0, 3.0, 1.7))
        lump(q, (4.6, 1.4, 0), (5.0, 3.0, 1.9))
        rope(q, [(-5.6, 3.0, 1.0), (-5.2, 2.2, 3.6), (-4.8, 0.2, 5.0), (-4.6, -1.7, 4.2), (-4.7, -2.4, 2.2), (-5.0, -3.4, 0)], [2.2, 1.7, 1.2, 1.1, 1.0, 1.7])
        rope(q, [(-2.8, 3.0, 1.0), (-2.3, 2.0, 3.8), (-2.0, 0.4, 4.7), (-1.9, -1.0, 4.4), (-1.9, -1.9, 3.2)], [2.2, 1.6, 1.1, 0.8, 0.3])
    melt(s, ice, "frost_ice", 0.42, 900, 5)
    snow(s, (-7.6, 0.45, 9), 1.7, 1.25, 0.6, seed=1, drop=1.6, over=0.05)
    snow(s, (0.0, 0.7, 9), 2.5, 1.3, 0.65, seed=2, drop=1.6, over=0.05)
    snow(s, (6.0, -0.6, 9), 2.2, 1.2, 0.6, seed=3, drop=1.6, yaw=-0.26, over=0.05)
    snow(s, (-11.4, 0.6, 12), 0.9, 2.4, 0.8, seed=4, yaw=0.1)

    def bank(q):
        for x, y, a, b, c in ((-1.0, -3.4, 3.6, 1.7, 1.0), (9.6, 1.2, 4.0, 2.4, 1.3), (-11.8, 3.4, 3.4, 2.4, 1.5), (11.6, -4.6, 3.2, 2.0, 1.1)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.36, 300, 6)


# ===========================================================================
# Treasure and travellers
# ===========================================================================

def treasurechest(s):
    """A great chest, its lid held a hand's breadth open by the ice that has it."""
    k = s.k
    W, D, H = 11.0, 7.0, 5.2                                 # body
    Z = 0.7
    k.box((W, D, H), (0, 0, Z + H / 2), "frost_wood", 0.2)
    k.box((W + 0.7, D + 0.7, 0.9), (0, 0, Z + 0.35), "frost_goldworn", 0.18)
    k.box((W + 0.6, D + 0.6, 0.8), (0, 0, Z + H - 0.35), "frost_gold", 0.18)
    for e in (-1, 1):
        for y in (-1, 1):                                    # corner posts, feet
            k.box((1.45, 1.45, H + 0.5), (e * (W / 2 - 0.35), y * (D / 2 - 0.35), Z + H / 2), "frost_gold", 0.2)
            k.box((1.8, 1.8, 1.1), (e * (W / 2 - 0.4), y * (D / 2 - 0.4), 0.55), "frost_goldworn", 0.25)
        k.box((1.1, D + 0.4, H), (e * 2.7, 0, Z + H / 2), "frost_goldworn", 0.14)
        k.tube(sm([V(e * (W / 2 + 0.2), -1.3, Z + 3.5), V(e * (W / 2 + 1.0), -1.1, Z + 2.5), V(e * (W / 2 + 1.0), 1.1, Z + 2.5), V(e * (W / 2 + 0.2), 1.3, Z + 3.5)]), 0.3, "frost_iron", 7)
    # treasure: one smooth heap and a few bars
    zt = Z + H
    k.lathe([(1, 0), (0.86, 0.45), (0.55, 0.85), (0, 1.0)], 18, "frost_gold", M=T((0, 0.3, zt - 0.5)) @ Matrix.Diagonal((4.6, 2.9, 2.0, 1)))
    for x, y, z, a in ((-2.6, -2.0, 0.5, 0.35), (2.4, -2.1, 0.45, -0.3), (0.4, -2.3, 0.75, 0.05)):
        k.prism([(-0.55, 0), (0.55, 0), (0.38, 0.6), (-0.38, 0.6)], -1.1, 1.1, "frost_gold", axis="X", bevel=0.08, M=T((x, y, zt + z - 0.45)) @ R(a, 4, "Z"))
    g = s.part("GlowGold")
    g.lathe([(0, -1), (0.55, -0.8), (0.9, -0.4), (1, 0), (0.9, 0.4), (0.55, 0.8), (0, 1)], 14, "deep_glow", M=T((0, D / 2 - 2.3, zt + 0.55)) @ Matrix.Diagonal((W / 2 - 0.9, 0.9, 1.0, 1)))
    # lid: a half barrel, hinged at the back
    L = T((0, D / 2, zt + 0.1)) @ R(-0.46, 4, "X") @ T((0, -D / 2, 0))
    arc = lambda r, h, n=9: [(-r * math.cos(math.pi * i / n), h * math.sin(math.pi * i / n) ** 0.9 if 0 < i < n else 0.0) for i in range(n + 1)]
    k.prism([(y, z + 0.5) for y, z in arc(D / 2, 2.9)] , -W / 2, W / 2, "frost_wood", axis="X", bevel=0.12, M=L)
    k.box((W + 0.7, D + 0.6, 0.85), (0, 0, 0.35), "frost_gold", 0.18, M=L)
    for x, w, key in ((-W / 2 + 0.1, 1.3, "frost_gold"), (-2.7, 1.1, "frost_goldworn"), (2.7, 1.1, "frost_goldworn"), (W / 2 - 0.1, 1.3, "frost_gold")):
        k.prism([(y, z + 0.5) for y, z in arc(D / 2 + 0.28, 3.2)], x - w / 2, x + w / 2, key, axis="X", bevel=0.1, M=L)
    # the lock: a shield with a kite on it
    k.prism([(-1.35, 0.9), (1.35, 0.9), (1.35, -0.7), (0, -2.0), (-1.35, -0.7)], -0.4, 0.3, "frost_gold", axis="Y", bevel=0.12, M=T((0, -D / 2 - 0.35, zt - 1.0)))
    kite(k, T((0, -D / 2 - 0.72, zt - 1.35)) @ FRONT, -1.0, 1.0, 0.5, 0.3, "frost_stone_dark", math.pi / 2, 0.5)
    k.box((1.5, 0.5, 1.9), (0, -D / 2 - 0.15, 0.4), "frost_gold", 0.14, M=L)

    def ice(q):
        lump(q, (4.4, 0.8, 0), (4.6, 5.6, 3.4))
        lump(q, (6.4, 1.0, 1.4), (2.6, 4.2, 4.4))
        lump(q, (-1.0, 4.6, 0), (6.4, 2.6, 4.0))
        rope(q, [(6.4, 3.6, 0), (6.2, 3.2, 5), (5.4, 2.4, 8.6), (4.6, 0.6, 10.6)], [2.8, 2.4, 1.8, 1.0])
        rope(q, [(6.6, -2.2, 0), (6.3, -2.6, 3.0), (5.9, -3.3, 5.2)], [2.4, 1.5, 0.5])
        rope(q, [(3.2, -4.4, 0), (3.4, -3.9, 2.4), (3.6, -3.6, 4.0)], [1.9, 1.1, 0.4])
        lump(q, (-5.8, 2.6, 0), (2.4, 3.2, 2.0))
    melt(s, ice, "frost_ice", 0.42, 1000, 4)
    snow(s, (-1.6, 1.0, 16), 3.4, 2.6, 1.1, seed=1, drop=1.4)
    snow(s, (6.2, 1.2, 9.6), 2.3, 2.8, 1.2, seed=3, drop=1.8)

    def bank(q):
        for x, y, a, b, c in ((-5.6, -3.4, 3.6, 2.4, 1.5), (5.6, -4.6, 3.8, 2.0, 1.3), (-7.4, 1.6, 2.4, 3.6, 1.6)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.36, 280, 6)


def iceblockrelic(s):
    """A golden crown held in a great clear block of ice, on the plinth it was made for."""
    k = s.k
    k.box((12.4, 9.0, 1.4), (0, 0, 0.7), "frost_stone", 0.25)
    k.box((11.0, 7.8, 1.0), (0, 0, 1.8), "frost_stone_pale", 0.22)
    f = [(-5.1, -1.4), (-3.9, -3.5), (4.1, -3.4), (5.2, 1.4), (3.2, 3.4), (-3.9, 3.2)]           # a rough cut block, wider than tall and out of true
    lay = lambda z, q, dx=0.0, t=0.0, u=0.0: [V(x * q + dx, y * q, z + t * x + u * y) for x, y in f]
    k.loft([lay(2.0, 0.95), lay(3.6, 1.0), lay(8.4, 1.02, 0.1, 0.06), lay(11.2, 0.86, 0.35, 0.16, 0.05)], "frost_ice_block", bevel=0.24)
    # the crown stands a little proud of the front, so that it reads at a glance
    U = T((0.1, -3.05, 4.0)) @ R(0.10, 4, "Y") @ Matrix.Diagonal((1, 0.42, 1, 1))
    k.lathe([(2.75, 0), (2.95, 0.12), (2.95, 1.0), (2.75, 1.12), (2.6, 1.12), (2.6, 0)], 24, "frost_gold", M=U, caps=False, closed=True)
    for a, h in ((-0.98, 3.4), (-0.5, 4.3), (0.0, 5.2), (0.5, 4.3), (0.98, 3.4)):          # five tall points, the middle one tallest
        p = lambda q, z, r=2.86: U @ V(math.sin(a + q) * r, -math.cos(a + q) * r, z)
        w = 0.255
        k.loft([[p(-w, 1.0), p(w, 1.0), p(w * 0.8, h * 0.55), p(0, h), p(-w * 0.8, h * 0.55)], [p(-w, 1.0, 2.3), p(w, 1.0, 2.3), p(w * 0.8, h * 0.55, 2.3), p(0, h, 2.3), p(-w * 0.8, h * 0.55, 2.3)]], "frost_gold", bevel=0.05)
    kite(k, U @ T((0, -2.86, 2.55)) @ FRONT, -0.85, 0.85, 0.42, 0.75, "deep_cyan", math.pi / 2, 0.5)

    def ice(q):
        lump(q, (-5.6, -1.0, 0.6), (2.0, 3.4, 3.2))
        lump(q, (5.6, 0.8, 0.6), (1.9, 3.4, 4.6))
        lump(q, (5.0, -3.6, 0), (2.8, 1.9, 1.7))
        rope(q, [(-5.4, 1.6, 0), (-5.2, 1.6, 4), (-4.8, 1.6, 7.6)], [2.4, 1.5, 0.4])
        rope(q, [(0.6, 3.6, 0), (0.5, 3.0, 5), (0.4, 2.8, 9.6)], [2.8, 1.6, 0.5])
    melt(s, ice, "frost_ice", 0.4, 520, 5)
    snow(s, (0.2, 0.2, 20), 4.9, 3.4, 1.4, seed=1, over=0.4)

    def bank(q):
        lump(q, (-5.4, -3.6, 0), (3.0, 2.2, 1.2))
        lump(q, (5.8, 2.4, 0), (2.4, 3.4, 1.4))
    melt(s, bank, "frost_snow", 0.34, 170, 6)


def frostlantern(s):
    """A wrought post with a crook, and a warm lantern in it."""
    k = s.k
    stone(s, (3.8, 3.4, 1.7), (0, 0, 0))
    k.lathe([(1.05, 0), (1.1, 0.5), (0.7, 0.9), (0.5, 1.7)], 8, "frost_iron", at=(0, 0, 1.2))
    k.tube([(0, 0, 1.6), (0, 0, 6), (0, 0, 10.4)], [0.46, 0.36, 0.32], "frost_iron", 8)
    for z, r in ((3.6, 0.6), (8.6, 0.52)):
        band(k, 0, 0, z, r, 0.5, "frost_goldworn", 10)
    crook = sm([V(0, 0, 10.0), V(0.1, 0, 12.2), V(1.4, 0, 13.6), V(3.1, 0, 13.2), V(3.7, 0, 11.9)])
    k.tube(crook, [0.34 - 0.008 * i for i in range(len(crook))], "frost_iron", 8)
    k.tube(sm([V(0.1, 0, 9.4), V(1.5, 0, 9.6), V(2.1, 0, 10.8), V(1.3, 0, 11.4), V(0.9, 0, 10.8)]), [0.25 - 0.012 * i for i in range(13)], "frost_iron", 7)     # a scroll bracing the crook
    k.tube(sm([V(-0.1, 0, 10.6), V(-1.1, 0, 11.0), V(-1.5, 0, 12.0), V(-0.9, 0, 12.4)]), [0.22 - 0.012 * i for i in range(10)], "frost_iron", 7)
    lantern(s, (3.7, 0, 12.0), 1.25)
    pad(s, (3.7, 0, 11.45), (1.45, 1.4, 0.55), tris=110, seed=0.6)
    pad(s, (1.6, 0, 13.95), (1.3, 0.6, 0.42), tris=80, seed=0.2)
    icicle(k, (2.75, -0.3, 10.85), 1.5, 0.17, "frost_ice_hang", sides=6, n=3)
    snow(s, (0.2, -0.3, 1.9), 2.0, 1.7, 0.7, seed=2, drop=2.0)
    def bank(q):
        lump(q, (-0.9, -1.2, 0), (2.4, 1.7, 0.9))
        lump(q, (1.4, 0.8, 0), (2.0, 1.7, 0.7))
    melt(s, bank, "frost_snow", 0.24, 130, 6)


def explorersled(s):
    """Somebody came looking for the vault: a loaded sled, left in the snow."""
    k = s.k
    for e in (-1, 1):                                        # runners, sweeping up at the front (-X)
        y = e * 2.2
        q = sm([V(7.2, y, 0.55), V(3, y, 0.45), V(-3, y, 0.45), V(-6.4, y, 0.7), V(-8.2, y, 1.9), V(-8.6, y, 3.6), V(-7.6, y, 4.5)])
        k.tube(q, 0.32, "frost_wood_dark", 6)
        k.tube([p - UP * 0.26 for p in q[:12:2]], 0.2, "frost_iron", 4)
        for x in (-4.6, 0.2, 5.0):
            k.beam((x, y, 0.5), (x, y * 0.93, 2.3), 0.5, 0.4, (0, e, 0), "frost_wood_dark", 0.06)
        k.beam((-7.7, y * 0.97, 2.5), (6.8, y * 0.93, 2.45), 0.5, 0.45, (0, 0, 1), "frost_wood_dark", 0.07)
    for x in (-4.6, 0.2, 5.0):
        k.beam((x, -2.5, 2.2), (x, 2.5, 2.2), 0.55, 0.4, (0, 0, 1), "frost_wood_dark", 0.06)
    for i in range(5):                                       # deck
        k.box((13.2 - 0.4 * (i % 2), 0.92, 0.32), (0.3 + 0.1 * (i % 2), -2.05 + 1.02 * i, 2.82), "frost_wood", 0.06)
    k.tube([(-7.6, -2.3, 4.5), (-7.6, 2.3, 4.5)], 0.28, "frost_wood_dark", 8)

    def crate(x, y, z, w, d, h, a, key="frost_wood"):
        M = T((x, y, z)) @ R(a, 4, "Z")
        k.box((w, d, h), (0, 0, h / 2), key, 0.08, M=M)
        for u in (-1, 1):
            k.box((0.55, d + 0.24, h + 0.2), (u * (w / 2 - 0.25), 0, h / 2), "frost_wood_dark", 0.0, M=M)
            k.box((w + 0.12, d + 0.24, 0.5), (0, 0, h / 2 + u * (h / 2 - 0.16)), "frost_wood_dark", 0.07, M=M)
        k.beam(M @ V(-w / 2 + 0.4, -d / 2 - 0.02, 0.5), M @ V(w / 2 - 0.4, -d / 2 - 0.02, h - 0.5), 0.5, 0.18, M.to_3x3() @ V(0, -1, 0), "frost_wood_dark", 0.04)
    crate(4.2, 0.1, 2.95, 4.2, 4.2, 3.6, 0.05)
    crate(-0.6, 0.2, 2.95, 4.4, 3.8, 2.7, -0.06)
    crate(4.0, 0.2, 6.55, 2.6, 2.6, 1.9, 0.35)
    # a striped blanket thrown over the middle crate, and a bedroll on it
    rows = []
    for j in range(7):
        t = j / 6
        prof = sm([V(0, -2.55, 3.9), V(0, -2.35, 5.55), V(0, -1.4, 5.98), V(0, 1.5, 5.98), V(0, 2.4, 5.6), V(0, 2.6, 4.4)])
        x = -2.35 + 3.4 * t
        rows.append([V(x + 0.1 * math.sin(i * 0.8), p.y + (0.14 * math.sin(t * 9 + i) if i < 3 or i > 12 else 0), p.z + 0.05 * math.sin(t * 7 + i * 0.7) - (0.35 * math.sin(t * 5) if i in (0, 15) else 0)) for i, p in enumerate(prof)])
    thick = [r + [p + V(0, (0.22 if p.y < -2 else -0.22 if p.y > 2.2 else 0), -0.26 if abs(p.y) < 2.2 else 0) for p in reversed(r)] for r in rows]
    k.loft(thick, "frost_wool")
    B0 = T((-0.6, 0.3, 6.95)) @ R(0.12, 4, "Z")
    k.lathe([(0.0, -2.0), (0.34, -2.05), (0.4, -2.3), (0.78, -2.42), (1.02, -2.1), (0.96, -1.4), (1.1, -0.6), (1.1, 0.6), (0.96, 1.4), (1.02, 2.1), (0.78, 2.42), (0.4, 2.3), (0.34, 2.05), (0.0, 2.0)], 14, "frost_canvas", M=B0 @ R(math.pi / 2, 4, "X"))
    for y in (-1.4, 1.4):
        k.lathe([(0.94, -0.2), (1.05, -0.12), (1.05, 0.12), (0.94, 0.2)], 12, "frost_wood_dark", M=B0 @ T((0, y, 0)) @ R(math.pi / 2, 4, "X"), caps=False)
    # a coil of rope at the front, lashings, the pulling rope
    for i, r in enumerate((1.25, 1.2, 1.1)):
        k.tube([V(-4.9, 0.1, 3.22 + 0.4 * i) + polar(TAU * j / 14 + i, r) for j in range(12)], 0.24, "rope", 5, closed=True)
    for x in (2.9, 5.5):
        k.tube([(x, -2.5, 2.7), (x, -2.36, 6.4), (x, -2.1, 6.75), (x, 2.2, 6.75), (x, 2.46, 6.4), (x, 2.5, 2.7)], 0.13, "rope", 5)
    k.tube(sm([V(-7.6, -1.6, 4.5), V(-9.0, -1.8, 3.0), V(-10.2, -2.2, 0.6), V(-12.0, -2.6, 0.2), V(-13.0, -1.4, 0.2), V(-11.6, -0.2, 0.2), V(-9.6, 0.4, 1.2), V(-7.6, 1.6, 4.5)]), 0.16, "rope", 5)
    snow(s, (3.9, 0.3, 14), 1.7, 1.6, 0.7, seed=1)

    def bank(q):
        for x, y, a, b, c in ((5.6, -2.8, 3.6, 1.8, 1.3), (-1.0, 3.0, 5.0, 2.0, 1.4), (8.0, 1.2, 2.2, 2.4, 1.5), (-4.4, -2.8, 2.6, 1.2, 0.7)):
            lump(q, (x, y, 0), (a, b, c))
    melt(s, bank, "frost_snow", 0.32, 340, 6)


# ===========================================================================
# Rocks, drifts and low things
# ===========================================================================

def snowrock_a(s):
    """A tall leaning boulder with company, snow thick on their shoulders."""
    for x, y, a, b, c, t in ((-1.6, 0.8, 9.6, 7.4, 7.8, 0.12), (4.0, 0.4, 5.6, 5.4, 5.0, 0), (-5.4, -1.8, 4.0, 3.6, 3.0, 0), (2.0, -3.4, 3.2, 2.6, 1.9, 0)):
        stone(s, (a, b, c), (x, y, 0), rot=(t, 0, s.rng.uniform(-0.3, 0.3)), bevel=0.1)
    for x, y, z, rx, ry, th, sd in ((-1.8, 0.4, 14, 4.4, 3.5, 1.35, 1), (4.4, 0.4, 7.4, 2.7, 2.6, 1.2, 2), (-5.6, -1.8, 5, 1.9, 1.7, 0.9, 3)):
        snow(s, (x, y, z), rx, ry, th, seed=sd)

    def bank(q):
        lump(q, (-2.4, -3.8, 0), (4.6, 1.9, 1.3))
        lump(q, (5.4, -2.6, 0), (3.0, 1.8, 1.0))
        lump(q, (0, 4.0, 0), (6.0, 2.0, 1.6))
    melt(s, bank, "frost_snow", 0.36, 260, 6)


def snowrock_b(s):
    """Low slabs under one long quilt of snow, with a blade of ice."""
    for x, y, z, a, b, c, t in ((-0.6, 0.4, 0, 11.0, 6.4, 3.0, 0), (-2.2, 0.8, 2.4, 7.0, 4.8, 2.4, 0.05), (4.8, -1.2, 0, 4.6, 4.0, 2.2, 0), (-5.6, -1.8, 0, 3.4, 2.8, 1.8, 0)):
        stone(s, (a, b, c), (x, y, z), rot=(t, 0, s.rng.uniform(-0.3, 0.3)), bevel=0.11)
    snow(s, (-2.2, 0.7, 10), 3.5, 2.4, 1.3, seed=1)
    snow(s, (3.2, -0.2, 3.6), 3.2, 2.2, 1.0, seed=2, drop=1.8)
    snow(s, (-5.8, -1.8, 3), 1.6, 1.4, 0.7, seed=3)
    blade(s.k, (3.4, 2.4, -0.4), (5.4, 3.0, 7.2), 1.4, 1.0, "frost_blade", 0.2)
    blade(s.k, (5.0, 2.0, -0.4), (7.8, 1.8, 4.0), 1.0, 0.75, "frost_blade", 0.5)

    def bank(q):
        lump(q, (0.4, -3.0, 0), (4.4, 1.6, 1.0))
        lump(q, (4.6, 2.2, 0), (3.2, 2.0, 1.2))
    melt(s, bank, "frost_snow", 0.34, 190, 6)


def snowdrift(s):
    """A long wave of snow with a soft crest."""
    n, m = 18, 9
    prof = ((-1.0, 0.0), (-0.72, 0.16), (-0.4, 0.5), (-0.12, 0.88), (0.1, 1.0), (0.3, 0.92), (0.44, 0.62), (0.6, 0.26), (0.86, 0.0))
    rings = []
    for i in range(n + 1):
        t = i / n
        x = -9.5 + 19 * t
        h = 3.5 * math.sin(math.pi * t) ** 0.9 * (0.80 + 0.28 * math.sin(t * 7.0 + 0.6))
        w = 1.0 + 3.4 * math.sin(math.pi * t) ** 0.7
        yc = 1.6 * math.sin(t * 4.2 - 0.5) + 0.3 * h
        rings.append([V(x, yc + w * a, h * b + (0.25 if b else -0.3)) for a, b in prof])
    melt(s, lambda q: q.loft(rings, "frost_snow"), "frost_snow", 0.3, 460, 3)
    
    def more(q):                                             # a lower wave rolling in before it
        rope(q, [(-8.4, -2.4, -0.3), (-5.2, -3.6, 0.3), (-1.4, -3.2, 0.5), (2.6, -3.4, 0.1), (5.0, -2.6, -0.4)], [0.5, 1.3, 1.6, 1.1, 0.4], sides=10)
        lump(q, (5.6, 3.8, 0), (3.2, 1.8, 1.1))
    melt(s, more, "frost_snow", 0.32, 220, 6)


def snowmound(s):
    def f(q):
        lump(q, (0, 0, 0), (2.4, 1.8, 1.1))
        lump(q, (1.6, 0.5, 0), (1.6, 1.3, 0.75))
        lump(q, (-1.5, -0.6, 0), (1.4, 1.1, 0.55))
    melt(s, f, "frost_snow", 0.2, 170, 6)


def iceshards(s):
    k = s.k
    blade(k, (0, 0, -0.2), (0.7, 0.1, 3.3), 0.62, 0.44, "frost_blade_low", 0.2)
    blade(k, (-0.7, -0.3, -0.2), (-1.8, -0.7, 2.0), 0.46, 0.34, "frost_blade_low", -0.3, side=-0.3)
    blade(k, (0.8, -0.5, -0.2), (1.7, -1.2, 1.2), 0.36, 0.26, "frost_blade_low", 0.6)
    melt(s, lambda q: (lump(q, (0, -0.1, 0), (1.5, 1.1, 0.5)), lump(q, (0.9, -0.4, 0), (0.9, 0.7, 0.35))), "frost_snow", 0.14, 90, 5)


def frostgrass(s):
    """A few stiff pale blades, folded along the middle."""
    k = s.k
    for a, L, lean, w in ((0.2, 2.7, 0.5, 0.26), (1.5, 2.1, 0.75, 0.22), (2.7, 2.4, 0.6, 0.24), (3.7, 1.7, 0.95, 0.2), (4.6, 2.9, 0.3, 0.27), (5.6, 2.0, 0.8, 0.21)):
        d = polar(a)
        o = V(-d.y, d.x, 0)
        c = d * 0.25
        pt = lambda t: c + d * (L * lean * t ** 1.6) + UP * (L * t * (1 - 0.12 * t) - 0.05)
        up = lambda t: (UP * 0.5 - d).normalized() * 0.09
        rings = [[pt(t) + o * w * q, pt(t) - up(t) * 1.0, pt(t) - o * w * q, pt(t) + up(t)] for t, q in ((0, 0.75), (0.4, 1.0), (0.75, 0.66), (1.0, 0.04))]
        k.loft(rings, "frost_grass")
    melt(s, lambda q: lump(q, (0, 0, 0), (1.1, 0.95, 0.42)), "frost_snow", 0.14, 60, 5)


B.PAINTS["frost_grass"] = ("frostbark", dict(c0=(122, 168, 188), c1=(176, 214, 226), ice=(232, 248, 252), snow=1.6))
B.FINISH["frost_grass"] = dict(ao_amt=0.3, edge_amt=0.2, edge_r=0.04)


# ===========================================================================
# From the ceiling (the top of the model is at the ceiling)
# ===========================================================================

def boss(s, z, spots):
    """The rock the ice hangs from."""
    for x, y, a, b, c in spots:
        stone(s, (a, b, c), (x, y, z), "frost_rock_hang", (0, 0, s.rng.uniform(-0.3, 0.3)), 0.1, flip=True)


B.PAINTS["frost_rock_hang"] = ("frostrock", dict(c0=(134, 160, 200), snow=1.9))


def icicle_a(s):
    """One great icicle and two small ones."""
    Z = 27.0
    boss(s, Z, ((0, 0, 9.0, 8.0, 4.0), (4.0, 1.4, 5.0, 5.0, 3.0), (-4.2, -0.8, 4.6, 4.4, 2.6)))

    def ice(q):
        rope(q, [(0, 0, 25.4), (0, 0, 22), (0.2, 0, 16), (0.1, 0.1, 9), (0.5, 0, 3.4), (0.6, 0, 0.4)], [3.9, 3.1, 2.15, 1.5, 0.8, 0.22], sides=12)
        for a, z1, w in ((0.6, 11, 1.2), (2.4, 15, 1.35), (4.0, 8.5, 1.15), (5.3, 16.5, 1.25)):
            rope(q, [polar(a, 3.0, 25), polar(a + 0.2, 2.0, 21), polar(a + 0.5, 1.15, (21 + z1) / 2), polar(a + 0.8, 0.7, z1)], [w * 1.4, w * 1.1, w * 0.8, 0.3])
        rope(q, [(4.2, 1.0, 25.4), (4.2, 1.0, 22.6), (4.4, 1.0, 19.4), (4.5, 1.0, 16.2)], [2.0, 1.25, 0.7, 0.18])
        rope(q, [(-4.0, -1.0, 25.6), (-4.0, -1.0, 23.4), (-4.1, -1.0, 21.0), (-4.1, -1.0, 19.6)], [1.7, 1.0, 0.5, 0.16])
        lump(q, (0, 0, 24.6), (4.6, 3.6, 1.2))
    melt(s, ice, "frost_ice_hang", 0.40, 1100, 3, ground=False)


def icicle_b(s):
    Z = 14.4
    boss(s, Z, ((0, 0, 6.0, 5.0, 2.6), (2.8, 0.6, 3.4, 3.4, 1.9)))

    def ice(q):
        rope(q, [(-0.4, 0, 13.2), (-0.4, 0, 11), (-0.5, 0, 7), (-0.2, 0, 3), (-0.1, 0, 0.3)], [2.4, 1.8, 1.2, 0.65, 0.16], sides=11)
        for a, z1, w in ((1.0, 6.4, 0.75), (3.6, 8.0, 0.8)):
            rope(q, [polar(a, 1.7, 12.8), polar(a + 0.3, 1.1, 10), polar(a + 0.7, 0.55, z1)], [w * 1.3, w * 0.9, 0.2])
        rope(q, [(2.6, 0.4, 13.2), (2.6, 0.4, 11.4), (2.7, 0.4, 8.4)], [1.3, 0.8, 0.15])
        lump(q, (0.6, 0, 12.8), (3.4, 2.3, 0.9))
    melt(s, ice, "frost_ice_hang2", 0.27, 560, 3, ground=False)


B.PAINTS["frost_ice_hang2"] = ("frostice", dict(z0=16.0, z1=0.0, streak=0.6, snow=1.3, fold=1.4))
B.FINISH["frost_ice_hang2"] = B.FINISH["frost_ice"]


def icecurtain(s):
    """A drape of ice, folded like cloth."""
    Z = 19.0
    boss(s, Z, ((-7.6, 0.3, 9.4, 7.0, 3.0), (0.2, -0.2, 10.4, 7.4, 3.6), (7.8, 0.3, 9.4, 7.0, 2.8)))

    k = s.k
    n = 54
    X = lambda t: -10.2 + 20.4 * t
    end = lambda t: min(1.0, 7 * min(t, 1 - t) + 0.12)
    fold = lambda t, v: (0.55 + 0.75 * v) * math.sin(t * 27.0 + 1.6 * math.sin(t * 7) + 0.4 * v) + 1.3 * math.sin(t * 5.0 + 0.6)
    hem = lambda t: 4.4 + 3.0 * math.sin(t * 6.0 + 2.3) + 1.1 * math.sin(t * 17.0 + 1.0) + 0.7 * math.sin(t * 31.0) + 3.4 * (1 - end(t)) + 2.2 * t
    rings = []
    for i in range(n + 1):
        t = i / n
        e = hem(t)
        front, back = [], []
        for v in (0.0, 0.18, 0.42, 0.68, 0.88, 0.97, 1.0):
            z = 17.4 + (e - 17.4) * v
            h = (1.05 - 0.45 * v) * end(t) * (1.0 if v < 0.95 else 0.7 if v < 1 else 0.2)
            front.append(V(X(t), fold(t, v) - h, z))
            back.append(V(X(t), fold(t, v) + h, z))
        rings.append(front + back[::-1])
    k.loft(rings, "frost_ice_hang2")


def to_object(kit, name):
    """Kit.to_object for a finished kit: its normals are settled already, and turning them out again could flip the shells left open by `unseen`."""
    me = bpy.data.meshes.new(name)
    kit.bm.to_mesh(me)
    kit.bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(name, me)
    B.link_obj(o)
    for key in kit.keys:
        me.materials.append(B.paint_material(key))
    return o


LOOKS = [V(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
         for e, n in ((0.06, 24), (0.3, 20), (0.6, 16), (0.95, 11), (1.45, 4), (-0.15, 18), (-0.5, 12), (-1.0, 8)) for a in (TAU * (i + 0.3 + e) / n for i in range(n))]


def unseen(s, hangs):
    """Take away every triangle nobody can see from anywhere: buried in rock, ice or snow, or flat on the floor."""
    for kit in s.kits.values():
        bmesh.ops.recalc_face_normals(kit.bm, faces=kit.bm.faces[:])
        bmesh.ops.triangulate(kit.bm, faces=kit.bm.faces[:])
    trees = [BVHTree.FromBMesh(kit.bm) for kit in s.kits.values()]
    for kit in s.kits.values():
        dead = []
        for f in kit.bm.faces:
            n = f.normal
            c = f.calc_center_median()
            if n.length < 0.5 or f.calc_area() < 1e-6:
                dead.append(f)
                continue
            seen = False
            A, C, D = (v.co for v in f.verts)
            m = min(12, 2 + int(max(e.calc_length() for e in f.edges) / 0.8))              # big triangles are looked at in many places
            spots = [(i, j) for i in range(m + 1) for j in range(m + 1 - i)]
            for p in [c] + [c.lerp(A + (C - A) * (i / m) + (D - A) * (j / m), 0.985) for i, j in spots]:
                o = p + n * 0.015
                if not hangs and o.z < 0:
                    continue
                for d in LOOKS:
                    if d.dot(n) < 0.02:
                        continue
                    far = 400.0 if hangs or d.z >= 0 else o.z / -d.z
                    if d.z < 0 and not hangs and far < 6:
                        continue                             # only from under the floor
                    if all(t.ray_cast(o, d, far)[0] is None for t in trees):
                        seen = True
                        break
                if seen:
                    break
            if not seen:
                dead.append(f)
        bmesh.ops.delete(kit.bm, geom=dead, context="FACES")


def finished(fn, hangs=False):
    def f(s):
        fn(s)
        if not hangs:
            for kit in s.kits.values():
                for v in kit.bm.verts:
                    v.co.z = max(0.0, v.co.z)
        unseen(s, hangs)
        for kit in s.kits.values():
            kit.to_object = functools.partial(to_object, kit)
    f.__name__, f.__doc__ = fn.__name__, fn.__doc__
    return f


MODELS = {n: finished(f, n.startswith("Ic") and n[:5] in ("Icicl", "IceCu")) for n, f in dict(
    VaultDoor=vaultdoor, IcePillar_A=icepillar_a, IcePillar_B=icepillar_b, IceSpire=icespire, FrostTree=frosttree, FrostTree_Small=frosttree_small,
    IceArch=icearch, FrozenFalls=frozenfalls, IceLake=icelake, FrozenColumn=frozencolumn, FrozenColumnFallen=frozencolumnfallen,
    TreasureChest=treasurechest, IceBlockRelic=iceblockrelic, FrostLantern=frostlantern, ExplorerSled=explorersled,
    SnowRock_A=snowrock_a, SnowRock_B=snowrock_b, SnowDrift=snowdrift, SnowMound=snowmound, IceShards=iceshards, FrostGrass=frostgrass,
    Icicle_A=icicle_a, Icicle_B=icicle_b, IceCurtain=icecurtain).items()}
