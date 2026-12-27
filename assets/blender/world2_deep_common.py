"""What Crystal Deep's three zones and its gate share: the paints, and the shapes for crystals, ice and mushrooms.

World 2 zones 4 (Glowcap Forest), 5 (Crystal Caverns) and 6 (Frozen Vault). Builders get a Site from world1_props.py.
Alex has trypophobia: crystals are few, large and separate; caps are plain; nothing is dotted, pitted or crusted.
"""
import functools
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import buildings as B
import world1 as W1
import world1_jungle_props as JP
import world1_packs as W1P
import world1_props as P
from buildings import srgb

W1P.UV_GAP = 5.0                                            # with less, a seam here and there takes on the colour of its neighbour on the texture
V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar = P.sm, P.sol, JP.polar
FRONT = Matrix.Rotation(math.pi / 2, 4, "X")                 # turns a lathe so that its axis points at the viewer


def k_deeprock(N, c0=(74, 80, 122), c1=(142, 150, 194), cap=(98, 176, 168), moss=0.84):
    """Blue-violet cave rock, lighter where it faces up, with a soft bed of glowmoss (or frost) on top."""
    b = N.brush(0.18)
    top = N.maprange(N.nz, -0.6, 0.95)
    v = N.math("ADD", N.math("MULTIPLY", top, 0.72), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    col = N.mix(N.maprange(N.vnoise(N.obj, 0.09, 2.0), 0.45, 0.7, 0.0, 0.3), col, srgb((132, 112, 176)))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.22, 2.0), 0.5), 0.9))
    return N.mix(N.maprange(mv, moss, moss + 0.09), col, N.mix(b, srgb(tuple(int(q * 0.82) for q in cap)), srgb(cap)))


def k_facet(N, c0, c1, c2, z0=0.0, z1=14.0, tone=0.5):
    """Crystal or ice only, never on round shapes (it would look like a chequerboard): every flat face has its own calm tone, deep at the foot (z0) and pale at the tip (z1)."""
    up = N.maprange(N.z, z0, z1)
    face = N.white(N.combine(N.math("ROUND", N.scaled(N.tnx, 7.0)), N.math("ROUND", N.scaled(N.tny, 7.0)), N.math("ROUND", N.scaled(N.tnz, 7.0))))
    v = N.math("ADD", N.math("MULTIPLY", up, 1.0 - tone * 0.5), N.math("MULTIPLY", N.math("SUBTRACT", face, 0.3), tone), clamp=True)
    col = N.mix(N.maprange(v, 0.0, 0.55, smooth=False), srgb(c0), srgb(c1))
    col = N.mix(N.maprange(v, 0.5, 1.0, smooth=False), col, srgb(c2))
    return N.mix(N.math("MULTIPLY", N.brush(0.12), 0.12), col, srgb(c2))


B.KINDS.update(deeprock=k_deeprock, facet=k_facet)
B.PAINTS.update({
    "deep_rock": ("deeprock", dict()), "deep_rock_bare": ("deeprock", dict(moss=1.9)),
    "deep_rock_dark": ("deeprock", dict(c0=(58, 62, 100), c1=(108, 114, 160), moss=1.9)),
    "deep_rock_frost": ("deeprock", dict(c0=(92, 108, 152), c1=(166, 184, 218), cap=(236, 246, 255), moss=0.66)),
    "deep_cyan": ("facet", dict(c0=(34, 122, 172), c1=(82, 200, 226), c2=(206, 250, 255))),
    "deep_violet": ("facet", dict(c0=(92, 62, 176), c1=(162, 122, 238), c2=(230, 210, 255))),
    "deep_pink": ("facet", dict(c0=(166, 62, 146), c1=(238, 130, 204), c2=(255, 220, 244))),
    "deep_ice": ("facet", dict(c0=(98, 156, 208), c1=(166, 212, 240), c2=(240, 252, 255), tone=0.4)),
    "deep_snow": sol((214, 230, 246), (255, 255, 255), 0.5),
    "deep_gold": sol((200, 144, 52), (246, 206, 110), 0.8), "deep_goldworn": sol((158, 116, 62), (214, 170, 96), 0.8),
    "deep_stone": ("ruin", dict(c0=(110, 116, 154), c1=(176, 184, 212), moss=1.9)),      # worked stone of old Agartha
    "deep_stone_dark": ("ruin", dict(c0=(76, 80, 118), c1=(122, 128, 168), moss=1.9)),
    "deep_moss": sol((64, 136, 134), (118, 196, 180), 0.9),
    "deep_stem": ("planks", dict(c0=(214, 204, 222), c1=(246, 238, 246), w=1.5, mode="v", gap=(188, 176, 208), grain=0.4)),
    "deep_glow": sol((230, 250, 255), (255, 255, 255)),        # any Glow part: the game gives it its colour
})
for _k in ("deep_cyan", "deep_violet", "deep_pink", "deep_ice"):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.45, edge_r=0.10)
B.FINISH["deep_glow"] = dict(ao_amt=0.0, edge_amt=0.0)


def shard(k, foot, tip, r, key, sides=6, turn=0.0, point=0.26, waist=0.86):
    """One big crystal from foot to tip: straight flat faces, a little wider above the foot, and a slanted point."""
    foot, tip = Vector(foot), Vector(tip)
    d = (tip - foot).normalized()
    L = (tip - foot).length
    a = d.orthogonal().normalized()
    if abs(d.z) > 0.3:                                       # the same facing for any lean
        a = (V(1, 0, 0) - d * d.x).normalized()
    b = d.cross(a)
    ring = lambda t, q, slant=0.0: [foot + d * (L * t + slant * r * math.cos(TAU * i / sides + turn + 0.7)) + (a * math.cos(TAU * i / sides + turn) + b * math.sin(TAU * i / sides + turn)) * r * q
                                    for i in range(sides)]
    k.loft([ring(0.0, waist), ring(0.42, 1.0), ring(1.0 - point, 0.88, 0.34), ring(1.0, 0.07)], key)


def cluster(s, at, items, kit=None):
    """A few separate crystals out of one spot. items: (lean x, lean y, length, radius, paint)."""
    for i, (lx, ly, L, r, key) in enumerate(items):
        d = V(lx, ly, 1).normalized()
        foot = Vector(at) + V(lx, ly, 0) * r * 1.6
        shard(kit or s.k, foot - UP * 0.2, foot + d * L, r, key, turn=i * 0.9)


def cap(k, at, r, key, h=0.62, sides=20, rim=None, under="deep_stem", tilt=(0.0, 0.0)):
    """A plain mushroom cap with a smooth underside. rim: paint of a soft band round its edge."""
    M = Matrix.Translation(at) @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y")
    k.lathe([(0, -r * 0.02), (r * 0.55, -r * 0.10), (r * 0.93, -r * 0.16)], sides, under, M=M, caps=False)
    if rim:
        k.lathe([(r * 0.93, -r * 0.16), (r, -r * 0.08), (r * 0.985, r * 0.05)], sides, rim, M=M, caps=False)
    else:
        k.lathe([(r * 0.93, -r * 0.16), (r, -r * 0.08), (r * 0.985, r * 0.05)], sides, key, M=M, caps=False)
    k.lathe([(r * 0.985, r * 0.05), (r * 0.88, r * h * 0.45), (r * 0.66, r * h * 0.76), (r * 0.36, r * h * 0.95), (0, r * h)], sides, key, M=M, caps=False)


def straight_edges(kit):
    """Cuts loose the pale strips along a crystal's edges (paints that end in _edge). Each then lies straight on the texture; as part of
    a slanted face its side would come out as a row of steps."""
    pale = {i for i, key in enumerate(kit.keys) if key.endswith("_edge")}
    cut = []
    for e in kit.bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces
            if a.material_index in pale or b.material_index in pale:
                if a.material_index != b.material_index or a.normal.dot(b.normal) < 0.9986:
                    cut.append(e)
    bmesh.ops.split_edges(kit.bm, edges=cut)


def to_object(kit, name):
    """Kit.to_object for a finished kit: its normals are settled already, and turning them out again could flip the shells left open by `unseen`."""
    straight_edges(kit)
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


def unseen(s, hangs=False, against=False):
    """Take away every triangle nobody can see from anywhere: buried in rock, ice or snow, or flat on the floor.
    against: it stands with its back to a wall, so nobody looks at that side."""
    looks = [d for d in LOOKS if d.y < 0.15] if against else LOOKS
    kits = [k for n, k in s.kits.items() if n != "Throat"]        # that one is seen from the inside
    for kit in kits:
        bmesh.ops.recalc_face_normals(kit.bm, faces=kit.bm.faces[:])
        bmesh.ops.triangulate(kit.bm, faces=kit.bm.faces[:])
        bmesh.ops.dissolve_degenerate(kit.bm, dist=0.03, edges=kit.bm.edges[:])      # needles too thin for the texture
        bmesh.ops.triangulate(kit.bm, faces=kit.bm.faces[:])
    trees = [BVHTree.FromBMesh(kit.bm) for kit in kits]
    for kit in kits:
        dead, hidden = [], set()
        for f in kit.bm.faces:
            n = f.normal
            c = f.calc_center_median()
            if n.length < 0.5 or f.calc_area() < 1e-6 or (against and n.y > 0.5):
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
                for d in looks:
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
                hidden.add(f)
        gone = hidden | set(dead)
        for f in list(hidden):                                   # a needle in a crease, all alone: without it there would be a slit
            alive = sum(any(o not in gone for o in e.link_faces if o is not f) for e in f.edges)
            thin = 2 * f.calc_area() / max(e.calc_length() for e in f.edges) < 0.12
            if alive == 3 or (alive == 2 and thin):
                hidden.discard(f)
        dead += hidden
        bmesh.ops.delete(kit.bm, geom=dead, context="FACES")
        kit.to_object = functools.partial(to_object, kit)


def trimmed(fn, hangs=False, against=False):
    def build(s):
        fn(s)
        unseen(s, hangs, against)
    return build


def named(models, names, against=(), hangs=(), weights={}):
    """{name in the game: builder}, each with its own fixed random numbers, whatever else is in the pack.
    weights: texture detail, relative to the other models in the same pack (1 if not given)."""
    assert list(models) == list(names), "a model without a name, or in another place"

    def steady(n, fn, seed):
        def build(s):
            s.seed, s.rng, s.g = seed, random.Random(seed), P.Site(seed).g
            fn(s)
            s.weight = weights.get(names[n], 1.0)
        return build
    return {names[n]: trimmed(steady(n, fn, 100 + i * 7), names[n] in hangs, names[n] in against) for i, (n, fn) in enumerate(models.items())}
