"""Farmerville farmers market: shop stalls, market props, fountain and shopkeepers.

Run (Blender 5.x as a Python module):
    /tmp/bvenv/bin/python assets/blender/market.py                 # atlas + export + verify + previews
    /tmp/bvenv/bin/python assets/blender/market.py --only Prop_Cart --previews props
Options: --no-textures, --no-export, --no-verify, --no-preview, --previews stalls,props,npcs

Conventions (Roblox import): 1 Blender metre = 1 stud, origin at the bottom centre,
front / customer side faces Blender -Y, glTF binary Y-up with embedded textures,
one material per mesh object, at most 8 mesh objects per asset.

Look: every primitive is UV-mapped onto one whole cell of the painted atlas
(market_textures.py), so each piece carries a hand-painted warm-top / cool-bottom
gradient with brush texture, like the trees. Shapes are chunky, bevelled, and the
shopkeepers are box-modelled cages smoothed with Catmull-Clark subdivision.
"""
import math
import os
import random
import subprocess
import sys

import bpy  # noqa: I001
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import market_textures as MT  # noqa: E402
from small_assets import clear_scene, export_asset, link_obj, srgb, tex_material, tri_count  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
TEX = os.path.join(ROOT, "textures")
PREV = os.path.join(ROOT, "previews")
ATLAS = os.path.join(TEX, "market_atlas.png")
ATLAS_S = os.path.join(TEX, "market_atlas_512.png")

UP = Vector((0, 0, 1))


# ---------------------------------------------------------------------------
# Matrices
# ---------------------------------------------------------------------------

def M(x=0.0, y=0.0, z=0.0, rz=0.0, rx=0.0, ry=0.0, s=1.0):
    """Translation @ Rz @ Ry @ Rx @ uniform scale (angles in degrees)."""
    return (Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
            @ Matrix.Rotation(math.radians(ry), 4, "Y") @ Matrix.Rotation(math.radians(rx), 4, "X")
            @ Matrix.Diagonal((s, s, s, 1.0)))


def look_frame(d, hint=Vector((1, 0, 0))):
    d = Vector(d).normalized()
    a = hint - d * hint.dot(d)
    if a.length < 1e-4:
        a = Vector((0, 1, 0)) - d * d.y
    a.normalize()
    return a, d.cross(a)


# ---------------------------------------------------------------------------
# Primitive builders (each returns a fresh bmesh in local coordinates)
# ---------------------------------------------------------------------------

def bevel(bm, edges, off, seg=1, profile=0.5):
    if off > 0 and edges:
        bmesh.ops.bevel(bm, geom=list(edges), offset=off, offset_type="OFFSET", segments=seg,
                        profile=profile, affect="EDGES", clamp_overlap=True)


def box(sx, sy, sz, bv=0.06, seg=1):
    """Box centred on the origin."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1)))
    bevel(bm, bm.edges[:], min(bv, 0.45 * min(sx, sy, sz)), seg)
    return bm


def cyl(r1, r2, h, sides=10, bv=0.04, seg=1):
    """Cylinder / cone with its base at z = 0; only the cap rims are bevelled."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r1, radius2=r2,
                          depth=h, matrix=Matrix.Translation((0, 0, h / 2)))
    rim = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
    bevel(bm, rim, min(bv, 0.45 * min(r1 if r1 > 0 else 9, r2 if r2 > 0 else 9, h)), seg)
    return bm


def lathe(profile, sides=12, cap_bottom=True, cap_top=True, rx=1.0, ry=1.0):
    """Surface of revolution from (r, z) pairs (bottom to top). r = 0 ends become poles."""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        if r < 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((math.cos(2 * math.pi * k / sides) * r * rx,
                                        math.sin(2 * math.pi * k / sides) * r * ry, z)) for k in range(sides)])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(sides):
            k2 = (k + 1) % sides
            if len(a) == 1:
                bm.faces.new((a[0], b[k], b[k2]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[k2], b[0]))
            else:
                bm.faces.new((a[k], a[k2], b[k2], b[k]))
    if cap_bottom and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def tube(pts, radii, sides=6, caps=True, hint=Vector((1, 0, 0)), twist=0.0):
    """Sweep an ellipse along a polyline. radii: number, list of numbers or list of (rx, ry)."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    if isinstance(radii, tuple) or not isinstance(radii, list):
        radii = [radii] * n  # a tuple is one (rx, ry) ellipse for every point
    radii = [(r, r) if not isinstance(r, (list, tuple)) else r for r in radii]
    bm = bmesh.new()
    rings = []
    prev = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if prev is None:
            a, b = look_frame(d, hint)
        else:
            a = (prev - d * prev.dot(d)).normalized()
            b = d.cross(a)
        prev = a
        rx, ry = radii[i]
        ring = []
        for k in range(sides):
            ang = 2 * math.pi * k / sides + twist
            ring.append(bm.verts.new(p + a * math.cos(ang) * rx + b * math.sin(ang) * ry))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def prism(poly, thick, bv=0.03, axis="Y"):
    """Extrude a 2D polygon (x, z) by thick along Y (centred). Bevelled."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -thick / 2, z)) for x, z in poly]
    back = [bm.verts.new((x, thick / 2, z)) for x, z in poly]
    n = len(poly)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((front[k2], front[k], back[k], back[k2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bevel(bm, bm.edges[:], min(bv, thick * 0.45), 1)
    return bm


def sheet(rows, double=True):
    """Grid surface from rows of points (thin cloth / leaves), optionally two-sided."""
    bm = bmesh.new()
    vr = [[bm.verts.new(Vector(p)) for p in row] for row in rows]
    for j in range(len(rows) - 1):
        for i in range(len(rows[j]) - 1):
            bm.faces.new((vr[j][i], vr[j][i + 1], vr[j + 1][i + 1], vr[j + 1][i]))
    if double:
        vb = [[bm.verts.new(Vector(p)) for p in row] for row in rows]
        for j in range(len(rows) - 1):
            for i in range(len(rows[j]) - 1):
                bm.faces.new((vb[j + 1][i], vb[j + 1][i + 1], vb[j][i + 1], vb[j][i]))
    return bm


def sphere(r, seg=8, rings=5, sx=1.0, sy=1.0, sz=1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r,
                              matrix=Matrix.Diagonal((sx, sy, sz, 1)))
    return bm


def subsurf(bm, levels=1):
    """Catmull-Clark smooth a cage bmesh (via a temporary modifier)."""
    me = bpy.data.meshes.new("ss")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("ss", me)
    link_obj(ob)
    mod = ob.modifiers.new("ss", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    nb = bmesh.new()
    nb.from_object(ob, dg)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return nb


def cage(rings, sides=8, levels=1, caps=True):
    """Soft organic shape: loft of horizontal ellipses [(x, y, z, rx, ry), ...], smoothed."""
    bm = bmesh.new()
    vr = []
    for (x, y, z, rx, ry) in rings:
        vr.append([bm.verts.new((x + math.cos(2 * math.pi * (k + 0.5) / sides) * rx,
                                 y + math.sin(2 * math.pi * (k + 0.5) / sides) * ry, z)) for k in range(sides)])
    for i in range(len(vr) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            bm.faces.new((vr[i][k], vr[i][k2], vr[i + 1][k2], vr[i + 1][k]))
    if caps:
        bm.faces.new(list(reversed(vr[0])))
        bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return subsurf(bm, levels) if levels else bm


def limb(pts, radii, sides=6, levels=1):
    return subsurf(tube(pts, radii, sides=sides, caps=True), levels) if levels else tube(pts, radii, sides)


# ---------------------------------------------------------------------------
# UV mapping onto atlas cells + accumulation into mesh objects
# ---------------------------------------------------------------------------

def _bbox(bm):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for v in bm.verts:
        lo = Vector(map(min, lo, v.co))
        hi = Vector(map(max, hi, v.co))
    d = hi - lo
    d = Vector((max(d.x, 1e-4), max(d.y, 1e-4), max(d.z, 1e-4)))
    return lo, d


def uv_for(face, mapping, lo, d, opt):
    """Returns (cell_key, [(u, v) per loop]) for one face in local coordinates."""
    n = face.normal
    rel = [Vector(((l.vert.co.x - lo.x) / d.x, (l.vert.co.y - lo.y) / d.y, (l.vert.co.z - lo.z) / d.z)) for l in face.loops]
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
    key = "cell"
    if mapping == "box":
        if az >= max(ax, ay) and az > 0.3:
            if n.z > 0:
                key = "top"
                if opt.get("top_full"):
                    uv = [(r.x, r.y) if d.x >= d.y else (r.y, r.x) for r in rel]
                else:
                    uv = [(r.x, 0.8 + 0.16 * r.y) for r in rel]
            else:
                uv = [(r.x, 0.06 + 0.06 * r.y) for r in rel]
        elif ax > ay:
            uv = [(r.y, r.z) for r in rel]
        else:
            uv = [(r.x, r.z) for r in rel]
            if n.y < -0.7:
                key = "front"
    elif mapping == "cyl":
        if az > 0.85:
            uv = [(r.x, (0.8 + 0.16 * r.y) if n.z > 0 else 0.08) for r in rel]
            key = "top" if n.z > 0 else "cell"
        else:
            c = lo + d * 0.5
            rep = opt.get("u_repeat")
            if rep:  # tile the cell rep times around the full circle
                us = [((math.atan2(l.vert.co.y - c.y, l.vert.co.x - c.x)) / (2 * math.pi)) % 1.0 * rep for l in face.loops]
                fc = face.calc_center_median()
                k = math.floor(((math.atan2(fc.y - c.y, fc.x - c.x)) / (2 * math.pi)) % 1.0 * rep)
                us = [uu - k if uu - k > -0.5 else uu - k + rep for uu in us]
                uv = [(uu, r.z) for uu, r in zip(us, rel)]
            else:
                uv = [(abs(math.atan2(l.vert.co.y - c.y, l.vert.co.x - c.x)) / math.pi, r.z) for l, r in zip(face.loops, rel)]
    elif mapping == "xz":  # front projection (faces, signs)
        uv = [(r.x, r.z) for r in rel]
        if n.y > opt.get("back_ny", 0.35):
            key = "back"
    elif mapping == "xy":  # top projection (cloth, water)
        uv = [(r.x, r.y) for r in rel]
    elif mapping == "yz":
        uv = [(r.y, r.z) for r in rel]
    elif mapping == "along":  # u along local X, v along Z (planks, rails)
        uv = [(r.x, r.z) if az < 0.7 else (r.x, r.y) for r in rel]
    else:
        raise ValueError(mapping)
    if opt.get("rot"):
        uv = [(v, u) for u, v in uv]
    if opt.get("flip_v"):
        uv = [(u, 1 - v) for u, v in uv]
    return key, uv


class Acc:
    """Accumulates UV-mapped primitives into one mesh object."""

    def __init__(self):
        self.bm = bmesh.new()
        self.bm.loops.layers.uv.new("UVMap")

    def add(self, bm, mat, cell, mapping="box", **opt):
        bm.normal_update()
        uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        lo, d = _bbox(bm)
        if "lo" in opt:
            lo = Vector(opt["lo"])
            d = Vector(opt["hi"]) - lo
            d = Vector((max(d.x, 1e-4), max(d.y, 1e-4), max(d.z, 1e-4)))
        for f in bm.faces:
            key, uvs = uv_for(f, mapping, lo, d, opt)
            c = opt.get(key, cell) if key != "cell" else cell
            for l, (u, v) in zip(f.loops, uvs):
                l[uvl].uv = MT.cell_uv(c, u, v)
        bm.transform(mat)
        me = bpy.data.meshes.new("tmp")
        bm.to_mesh(me)
        bm.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)

    def empty(self):
        return len(self.bm.faces) == 0

    def build(self, name, material, sharp=42):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-6)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
        me.materials.append(material)
        ob = bpy.data.objects.new(name, me)
        link_obj(ob)
        return ob


_MATS = {}


def mat(kind="atlas"):
    if kind in _MATS and _MATS[kind].name in bpy.data.materials:
        return _MATS[kind]
    if kind == "atlas":
        m = tex_material("market_atlas", ATLAS, rough=0.85)
    elif kind == "small":
        m = tex_material("market_props", ATLAS_S, rough=0.85)
    elif kind == "water":
        m = tex_material("market_water", ATLAS_S, rough=0.15)
    elif kind == "water_l":
        m = tex_material("market_water", ATLAS, rough=0.15)
    elif kind == "glow":
        m = tex_material("market_glow", ATLAS, rough=0.3, emission=0.8)
    _MATS[kind] = m
    return m


def reset_mats():
    _MATS.clear()


# ---------------------------------------------------------------------------
# Small reusable things (goods / props). Every function adds into an Acc.
# ---------------------------------------------------------------------------

def crate(a, T, w=2.0, d=1.5, h=1.3, cell="wood_light", post="wood"):
    """Open slatted crate: base, corner posts, two slats per side."""
    a.add(box(w - 0.1, d - 0.1, 0.14, 0.03), T @ M(0, 0, 0.07), "planks_dark", "box", top_full=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.add(box(0.16, 0.16, h, 0.03), T @ M(sx * (w / 2 - 0.08), sy * (d / 2 - 0.08), h / 2), post)
    for z in (0.32 * h, 0.78 * h):
        for sy in (-1, 1):
            a.add(box(w, 0.07, 0.3 * h, 0.0), T @ M(0, sy * (d / 2 - 0.01), z), cell, "along")
        for sx in (-1, 1):
            a.add(box(0.07, d - 0.12, 0.3 * h, 0.0), T @ M(sx * (w / 2 - 0.01), 0, z), cell, "box")


def produce_fill(a, T, w, d, z, kind, rng, n=None):
    """Mound of produce filling a crate / basket of inner size w x d at height z."""
    if kind == "apple":
        cols = ["apple", "apple", "apple_green"] if rng.random() < 0.3 else ["apple"]
        step = 0.42
    elif kind == "orange":
        cols = ["orange"]
        step = 0.44
    else:
        cols = ["carrot"]
        step = 0.3
    nx = max(1, int(w / step))
    ny = max(1, int(d / step))
    for i in range(nx):
        for j in range(ny):
            x = -w / 2 + (i + 0.5) * w / nx + rng.uniform(-0.04, 0.04)
            y = -d / 2 + (j + 0.5) * d / ny + rng.uniform(-0.04, 0.04)
            mound = 0.18 * (1 - (2 * x / w) ** 2) * (1 - (2 * y / d) ** 2)
            if kind in ("apple", "orange"):
                r = step * 0.55
                a.add(sphere(r, 6, 4, 1, 1, 0.9), T @ M(x, y, z + r * 0.6 + mound, rz=rng.uniform(0, 90)),
                      rng.choice(cols), "cyl")
                if kind == "apple" and rng.random() < 0.5:
                    a.add(cyl(0.025, 0.02, 0.12, 4, 0), T @ M(x, y, z + r * 1.4 + mound), "wood_dark", "cyl")
            else:  # carrots lying across, with green tops
                yaw = rng.uniform(-20, 20)
                L = 0.85
                cm = T @ M(x, y, z + 0.14 + mound, rz=yaw, ry=90)
                a.add(cyl(0.11, 0.02, L, 6, 0.0), cm @ M(0, 0, -L / 2), "carrot", "cyl")
                a.add(cyl(0.05, 0.12, 0.25, 5, 0.0), cm @ M(0, 0, -L / 2 - 0.22), "leaf", "cyl")


def barrel(a, T, r=0.8, h=2.0, wood="wood", hoop="iron", lid=True):
    prof = [(r * 0.84, 0), (r * 0.95, h * 0.18), (r, h * 0.5), (r * 0.95, h * 0.82), (r * 0.84, h)]
    a.add(lathe(prof, 12), T, wood, "cyl", top="wood_dark")
    for t, k in ((0.1, 0.89), (0.3, 0.98), (0.7, 0.98), (0.9, 0.89)):
        a.add(cyl(r * k + 0.04, r * k + 0.04, 0.12, 12, 0.02), T @ M(0, 0, h * t - 0.06), hoop, "cyl")
    if lid:
        a.add(cyl(r * 0.8, r * 0.8, 0.06, 12, 0.02), T @ M(0, 0, h - 0.08), "wood_light", "cyl", top="wood_light")


def sack(a, T, w=1.2, h=1.5, cell="burlap", tie="wood_dark", lean=0.0, seed=0, open_top=None):
    """Stuffed sack: soft pillow body. Closed sacks get a tied, gathered top with
    flaps; open_top="hay"/"straw"/... rolls the rim down and shows the grain."""
    rng = random.Random(seed)
    j = lambda: rng.uniform(0.95, 1.06)
    d = w * 0.75
    if open_top:
        rings = [(0, 0, 0.0, w * 0.5, d * 0.42), (0, 0, 0.08, w * 0.6 * j(), d * 0.55), (lean * 0.1, 0, h * 0.45, w * 0.63 * j(), d * 0.6 * j()),
                 (lean * 0.2, 0, h * 0.85, w * 0.6, d * 0.56), (lean * 0.2, 0, h * 0.97, w * 0.66, d * 0.62),
                 (lean * 0.2, 0, h * 0.9, w * 0.56, d * 0.52)]
        a.add(cage(rings, 8, 1), T, cell, "cyl")
        a.add(cage([(lean * 0.2, 0, h * 0.78, w * 0.55, d * 0.5), (lean * 0.2, 0, h * 0.92, w * 0.45, d * 0.4),
                    (lean * 0.2, 0, h * 0.98, w * 0.1, d * 0.1)], 8, 1, caps=True), T, open_top, "cyl")
        return
    # closed feed bag: soft pillow body narrowing to a sewn ridge, with corner ears
    rings = [(0, 0, 0.0, w * 0.5, d * 0.4), (0, 0, 0.07, w * 0.6 * j(), d * 0.56), (lean * 0.15, 0, h * 0.4, w * 0.62 * j(), d * 0.6 * j()),
             (lean * 0.3, 0, h * 0.72, w * 0.6, d * 0.46), (lean * 0.42, 0, h * 0.92, w * 0.58, d * 0.18),
             (lean * 0.45, 0, h * 1.0, w * 0.54, d * 0.07)]
    a.add(cage(rings, 8, 1), T, cell, "cyl")
    for sx in (-1, 1):  # ears at the ridge corners
        a.add(cage([(0, 0, 0, 0.12 * w, 0.06 * w), (0, 0, 0.12 * w, 0.09 * w, 0.05 * w), (0, 0, 0.2 * w, 0.03 * w, 0.03 * w)], 5, 0),
              T @ M(lean * 0.45 + sx * w * 0.5, 0, h * 0.9, ry=sx * 35), cell, "cyl")
    a.add(box(w * 1.0, d * 0.06, 0.06, 0.0), T @ M(lean * 0.45, 0, h * 0.96), tie, "box")


def bucket(a, T, r=0.45, h=0.8, cell="wood", hoop="iron", water=None):
    prof = [(r * 0.78, 0), (r, h), (r * 0.9, h), (r * 0.72, 0.1)]
    a.add(lathe(prof, 10, cap_bottom=True, cap_top=True), T, cell, "cyl", top=cell)
    for t in (0.22, 0.78):
        rr = r * (0.78 + 0.22 * t) + 0.03
        a.add(cyl(rr, rr, 0.07, 10, 0.015), T @ M(0, 0, h * t), hoop, "cyl")
    arc = [Vector((math.cos(t) * r * 0.98, 0, h + math.sin(t) * r * 0.9)) for t in [math.pi * k / 8 for k in range(9)]]
    a.add(tube(arc, 0.03, 4), T, hoop, "cyl")
    if water is not None:
        water.add(cyl(r * 0.88, r * 0.88, 0.04, 10, 0), T @ M(0, 0, h * 0.82), "water", "xy")


def watering_can(a, T, r=0.42, h=0.8, cell="green_paint", trim="gold"):
    a.add(cyl(r, r * 0.95, h, 12, 0.06, 1), T, cell, "cyl")
    a.add(cyl(r * 0.45, r * 0.4, 0.12, 10, 0.02), T @ M(0, 0, h - 0.02), trim, "cyl")
    sp = [Vector((r * 0.7, 0, h * 0.25)), Vector((r * 1.5, 0, h * 0.6)), Vector((r * 2.2, 0, h * 1.05))]
    a.add(tube(sp, [0.08, 0.065, 0.055], 6), T, cell, "cyl")
    a.add(cyl(0.06, 0.13, 0.12, 8, 0.01), T @ M(r * 2.22, 0, h * 1.03, ry=40), trim, "cyl")
    arc = [Vector((-r * 0.85 + r * 1.2 * (k / 6), 0, h + 0.05 + math.sin(math.pi * k / 6) * 0.35)) for k in range(7)]
    a.add(tube(arc, 0.05, 5), T, cell, "cyl")
    back = [Vector((-r * 0.95, 0, h * 0.3)), Vector((-r * 1.3, 0, h * 0.6)), Vector((-r * 0.95, 0, h * 0.95))]
    a.add(tube(back, 0.045, 5), T, cell, "cyl")


def trough(a, T, L=3.0, w=1.2, h=1.0, water=None, cell="planks_dark"):
    t = 0.14
    a.add(box(L, w, t, 0.03), T @ M(0, 0, 0.3 + t / 2), cell, "box", top_full=True)
    for sy in (-1, 1):
        a.add(box(L, t, h - 0.3, 0.03), T @ M(0, sy * (w / 2 - t / 2), 0.3 + (h - 0.3) / 2), cell, "along")
    for sx in (-1, 1):
        a.add(box(t, w, h - 0.3, 0.03), T @ M(sx * (L / 2 - t / 2), 0, 0.3 + (h - 0.3) / 2), "wood", "box")
        a.add(box(0.2, w + 0.3, 0.32, 0.04), T @ M(sx * (L / 2 - 0.4), 0, 0.16), "wood_dark", "box")
    for sx in (-1, 0, 1):
        a.add(box(0.1, w + 0.04, 0.12, 0.02), T @ M(sx * L * 0.3, 0, h - 0.18), "iron", "box")
    if water is not None:
        water.add(box(L - 2 * t, w - 2 * t, 0.05, 0), T @ M(0, 0, h - 0.2), "water", "xy")


def hay_bale(a, T, L=1.8, w=1.0, h=0.9):
    a.add(box(L, w, h, 0.14, 2), T @ M(0, 0, h / 2), "hay", "box", top="hay")
    for x in (-L * 0.25, L * 0.25):
        a.add(box(0.08, w + 0.04, h + 0.04, 0.02), T @ M(x, 0, h / 2), "wood_dark", "box")


def leaf_mesh(length, width, bend=0.3, segs=2):
    rows = []
    for j in range(segs + 1):
        t = j / segs
        wd = width * math.sin(min(1.0, t * 1.05) * math.pi) ** 0.8 * 0.5 + 0.01
        y = length * t
        z = -bend * length * t * t
        rows.append([(-wd, y, z - wd * 0.25), (0, y, z), (wd, y, z - wd * 0.25)])
    return sheet(rows, True)


def leafy_plant(a, T, n=9, length=0.9, width=0.38, up=35, cell="leaf", seed=1):
    rng = random.Random(seed)
    for k in range(n):
        yaw = k * 360 / n + rng.uniform(-15, 15)
        pitch = up + rng.uniform(-12, 18)
        a.add(leaf_mesh(length * rng.uniform(0.8, 1.15), width, 0.35), T @ M(0, 0, 0, rz=yaw, rx=pitch),
              rng.choice([cell, cell, "leaf_dark"]), "xy")


def flower_head(a, T, r=0.22, petals=5, cell="pink", centre="yellow"):
    poly = []
    for k in range(petals * 2):
        ang = math.pi * k / petals
        rr = r if k % 2 == 0 else r * 0.45
        poly.append((math.cos(ang) * rr, math.sin(ang) * rr))
    # flat star prism lying in XY
    bm = prism(poly, 0.06, 0.0)
    bm.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    a.add(bm, T, cell, "xy")
    a.add(cyl(r * 0.32, r * 0.25, 0.08, 6, 0.01), T @ M(0, 0, 0.0), centre, "cyl")


def pot_plant(a, T, r=0.45, h=0.7, pot="terracotta", plant="leaf", flowers=None, seed=1):
    prof = [(r * 0.72, 0), (r * 0.9, h * 0.75), (r * 1.08, h * 0.78), (r * 1.08, h), (r * 0.92, h), (r * 0.88, h * 0.86)]
    a.add(lathe(prof, 10, True, True), T, pot, "cyl")
    a.add(cyl(r * 0.88, r * 0.88, 0.04, 10, 0), T @ M(0, 0, h * 0.84), "soil", "cyl")
    leafy_plant(a, T @ M(0, 0, h * 0.85), n=8, length=r * 2.0, width=r * 0.9, up=40, cell=plant, seed=seed)
    if flowers:
        rng = random.Random(seed + 5)
        for k in range(4):
            ang = k * 90 + rng.uniform(-20, 20)
            x, y = math.cos(math.radians(ang)) * r * 0.5, math.sin(math.radians(ang)) * r * 0.5
            zt = h + r * rng.uniform(0.9, 1.4)
            a.add(cyl(0.025, 0.02, zt - h * 0.8, 4, 0), T @ M(x, y, h * 0.8), "leaf_dark", "cyl")
            flower_head(a, T @ M(x, y, zt, rx=rng.uniform(-25, 25), ry=rng.uniform(-25, 25)), r * 0.5, 5, flowers)


def gift_box(a, T, s=0.8, h=None, cell="pink", ribbon="gold"):
    h = h or s * 0.8
    a.add(box(s, s, h, 0.05), T @ M(0, 0, h / 2), cell)
    a.add(box(s + 0.06, s * 1.04, h * 0.18, 0.03), T @ M(0, 0, h - h * 0.09), cell, "box")
    a.add(box(s * 0.16, s + 0.04, h + 0.03, 0.01), T @ M(0, 0, h / 2), ribbon)
    a.add(box(s + 0.04, s * 0.16, h + 0.03, 0.01), T @ M(0, 0, h / 2), ribbon)
    for sx in (-1, 1):  # bow loops
        loop = [Vector((0, 0, h)), Vector((sx * s * 0.2, 0, h + s * 0.22)), Vector((sx * s * 0.34, 0, h + s * 0.1)),
                Vector((sx * s * 0.08, 0, h + 0.02))]
        a.add(tube(loop, (0.04, s * 0.07), 4), T, ribbon, "cyl")


def lantern(frame, glass, T, s=1.0, frame_cell="iron"):
    """Small hanging lantern; T at the hook (top)."""
    a = frame
    a.add(cyl(0.05 * s, 0.05 * s, 0.3 * s, 4, 0), T @ M(0, 0, -0.3 * s), frame_cell, "cyl")
    a.add(cyl(0.38 * s, 0.06 * s, 0.32 * s, 6, 0.02), T @ M(0, 0, -0.62 * s), frame_cell, "cyl")
    a.add(cyl(0.34 * s, 0.34 * s, 0.08 * s, 6, 0.02), T @ M(0, 0, -0.7 * s), "gold", "cyl")
    glass.add(cyl(0.26 * s, 0.22 * s, 0.6 * s, 6, 0.02), T @ M(0, 0, -1.32 * s), "glow", "cyl")
    for k in range(6):
        ang = math.radians(60 * k + 30)
        x0, y0 = math.cos(ang) * 0.27 * s, math.sin(ang) * 0.27 * s
        a.add(box(0.05 * s, 0.05 * s, 0.6 * s, 0), T @ M(x0 * 0.92, y0 * 0.92, -1.02 * s, rz=60 * k), frame_cell)
    a.add(cyl(0.16 * s, 0.3 * s, 0.12 * s, 6, 0.02), T @ M(0, 0, -1.44 * s), frame_cell, "cyl")


def birdhouse(a, T, body="mint", roof="red"):
    a.add(box(0.7, 0.6, 0.8, 0.05), T @ M(0, 0, 0.4), body)
    for sx in (-1, 1):
        a.add(box(0.55, 0.85, 0.07, 0.02), T @ M(sx * 0.2, 0, 0.92, ry=sx * 40), roof, "box", top=roof)
    a.add(cyl(0.12, 0.12, 0.04, 8, 0), T @ M(0, -0.3, 0.5, rx=90), "charcoal", "cyl")
    a.add(cyl(0.025, 0.025, 0.18, 4, 0), T @ M(0, -0.3, 0.3, rx=90), "wood_dark", "cyl")


def picket_panel(a, T, L=3.0, H=2.2, cell="white", n=7):
    for z in (H * 0.25, H * 0.7):
        a.add(box(L, 0.1, 0.22, 0.03), T @ M(0, 0.1, z), cell, "along")
    for i in range(n):
        x = -L / 2 + (i + 0.5) * L / n
        poly = [(-0.16, 0), (0.16, 0), (0.16, H - 0.25), (0, H), (-0.16, H - 0.25)]
        a.add(prism(poly, 0.1, 0.025), T @ M(x, 0, 0), cell, "xz")


def rail_fence(a, T, L=3.2, H=2.0, cell="wood", post="wood_dark"):
    for sx in (-1, 1):
        a.add(box(0.32, 0.32, H, 0.06), T @ M(sx * (L / 2 - 0.16), 0, H / 2), post)
        a.add(cyl(0.18, 0.04, 0.2, 4, 0), T @ M(sx * (L / 2 - 0.16), 0, H, rz=45), post, "cyl")
    for z in (H * 0.35, H * 0.75):
        a.add(box(L - 0.2, 0.16, 0.26, 0.05), T @ M(0, 0.0, z), cell, "along")


def brick_pallet(a, T, w=1.6, d=1.2, h=1.0):
    a.add(box(w + 0.1, d + 0.1, 0.22, 0.03), T @ M(0, 0, 0.11), "planks_dark", "box", top_full=True)
    a.add(box(w, d, h, 0.04), T @ M(0, 0, 0.22 + h / 2), "bricks", "box", top="bricks")


def plank_stack(a, T, L=3.0, n=5, rng=None, cell="wood_light"):
    rng = rng or random.Random(3)
    for i in range(n):
        lay = i // 3
        x_off = rng.uniform(-0.15, 0.15)
        a.add(box(L, 0.5, 0.14, 0.02), T @ M(x_off, (i % 3 - 1) * 0.54, 0.07 + lay * 0.15, rz=rng.uniform(-2, 2)), cell, "along")


def slab_stack(a, T, s=1.3, n=4, cell="stone"):
    rng = random.Random(4)
    for i in range(n):
        a.add(box(s, s * 0.9, 0.2, 0.05), T @ M(rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 0.1 + i * 0.21,
                                                 rz=rng.uniform(-6, 6)), cell, "box", top=cell)


def shovel(a, T, L=3.0):
    a.add(cyl(0.06, 0.06, L * 0.7, 6, 0), T @ M(0, 0, L * 0.3), "wood", "cyl")
    a.add(box(0.36, 0.08, 0.1, 0.02), T @ M(0, 0, L - 0.05), "wood_dark")
    poly = [(-0.3, 0.1), (0, -0.25), (0.3, 0.1), (0.3, 0.75), (-0.3, 0.75)]
    a.add(prism(poly, 0.05, 0.015), T @ M(0, 0, 0.25 - 0.0), "silver", "xz")
    a.add(cyl(0.08, 0.06, 0.4, 6, 0), T @ M(0, 0, 0.95), "silver", "cyl")


def pickaxe(a, T, L=2.6):
    a.add(cyl(0.06, 0.06, L, 6, 0), T, "wood", "cyl")
    arc = [Vector((math.sin(t) * 0.9, 0, L - 0.1 - (1 - math.cos(t)) * 0.6)) for t in [(-1 + 2 * k / 8) * 1.2 for k in range(9)]]
    a.add(tube(arc, [0.03, 0.07, 0.09, 0.1, 0.11, 0.1, 0.09, 0.07, 0.03], 5), T, "silver", "cyl")


def hammer(a, T, L=1.2):
    a.add(cyl(0.05, 0.05, L, 6, 0), T, "wood", "cyl")
    a.add(box(0.5, 0.16, 0.18, 0.03), T @ M(0.05, 0, L), "silver")


# ---------------------------------------------------------------------------
# PROPS
# ---------------------------------------------------------------------------

def P_fountain():
    """The ranch fountain at the centre of the market (round 14; replaces the
    old marble tiers): an octagonal fieldstone basin with a plank cap, a
    rough stone column carrying a half-barrel tub with an iron hand pump,
    and four wooden flumes that spill into the basin. About 21 studs across.

    Water is kept apart so the game can animate it: "Water" (the still
    surfaces) and, for each falling stream k, segments "WaterFall_<k>_<i>"
    from the top (i = 1) down. Streams 1-4 fall from the flumes, 5 is the
    pump's pour into the tub."""
    st, wd, ir, pl, w = Acc(), Acc(), Acc(), Acc(), Acc()
    falls = {}
    rng = random.Random(1414)
    RO, RI, WALL_H = 9.7, 8.7, 2.2
    WATER_Z = 1.75
    # flagstone plinth and the octagonal basin wall
    st.add(cyl(10.5, 10.4, 0.35, 16, 0.08), M(), "stone_dark", "cyl", top="stone_dark")
    st.add(lathe([(RO, 0.3), (RO - 0.05, WALL_H), (RI, WALL_H), (RI, 0.3)], 8, False, False), M(), "stone_blocks", "cyl", u_repeat=10)
    st.add(cyl(RI + 0.05, RI + 0.05, 0.4, 8, 0), M(0, 0, 0.3), "stone_dark", "cyl", top="stone_dark")
    # plank cap on each side of the octagon, iron straps at the corners
    apo = math.cos(math.radians(22.5))
    side = 2 * RO * math.sin(math.radians(22.5))
    for k in range(8):
        ang = 22.5 + 45 * k
        r = (RO + RI) / 2 * apo
        x, y = r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang))
        wd.add(box(side + 0.25, 1.55, 0.36, 0.06), M(x, y, WALL_H + 0.18, rz=ang + 90), "planks", "box")
        cang = 45 * k
        cx, cy = (RO + RI) / 2 * math.cos(math.radians(cang)), (RO + RI) / 2 * math.sin(math.radians(cang))
        ir.add(box(0.5, 1.7, 0.1, 0.02), M(cx, cy, WALL_H + 0.41, rz=cang + 90), "iron")
    # rough stone column with boulders round its foot
    st.add(lathe([(2.05, 0.5), (1.9, 1.6), (1.7, 3.2), (1.6, 4.4), (1.75, 4.65)], 10, False, False), M(), "stone_blocks", "cyl", u_repeat=4)
    for k in range(7):
        a = k * 2 * math.pi / 7 + rng.uniform(-0.2, 0.2)
        r = rng.uniform(2.1, 2.6)
        st.add(sphere(rng.uniform(0.55, 0.85), 8, 5, 1.2, 1.0, 0.7), M(r * math.cos(a), r * math.sin(a), WATER_Z - 0.15, rz=rng.uniform(0, 90)), "stone", "cyl")
    # half-barrel tub: staves, floor, iron hoops
    TZ0, TZ1 = 4.6, 6.3
    wd.add(lathe([(2.45, TZ0), (2.8, TZ1), (2.6, TZ1), (2.3, TZ0 + 0.25)], 16, False, False), M(), "planks_dark", "cyl", u_repeat=8)
    wd.add(cyl(2.4, 2.4, 0.3, 16, 0.03), M(0, 0, TZ0), "planks_dark", "cyl")
    for z in (TZ0 + 0.35, TZ1 - 0.3):
        t = (z - TZ0) / (TZ1 - TZ0)
        rr = 2.45 + 0.35 * t
        ir.add(lathe([(rr + 0.03, z - 0.12), (rr + 0.07, z), (rr + 0.03, z + 0.12)], 16, False, False), M(), "iron", "cyl")
    w.add(cyl(2.62, 2.62, 0.05, 16, 0), M(0, 0, TZ1 - 0.18), "water", "xy")
    # iron hand pump standing in the tub, spout over the water
    ir.add(cyl(0.42, 0.38, 3.4, 10, 0.04), M(0, 0, TZ0 + 0.3), "iron", "cyl")
    ir.add(cyl(0.5, 0.2, 0.45, 10, 0.04), M(0, 0, TZ0 + 3.7), "iron", "cyl")
    ir.add(cyl(0.16, 0.13, 1.25, 8, 0.02), M(0.2, 0, TZ0 + 3.05, ry=90), "iron", "cyl")
    ir.add(box(0.2, 0.2, 0.42, 0.02), M(1.38, 0, TZ0 + 2.92), "iron")
    ir.add(box(2.3, 0.16, 0.16, 0.02), M(-1.05, 0, TZ0 + 4.25, ry=22), "iron")
    ir.add(sphere(0.22, 8, 5), M(-2.15, 0, TZ0 + 4.7), "wood_dark", "cyl")
    # the pump's pour (stream 5)
    ztop, zbot = TZ0 + 2.72, TZ1 - 0.2
    pour = [Vector((1.38 + 0.12 * t, 0, ztop - (ztop - zbot) * t)) for t in [i / 4 for i in range(5)]]
    falls[5] = [(pour[i], pour[i + 1], 0.13) for i in range(4)]
    # four flumes from the tub rim out over the basin, each on a post
    for k in range(4):
        ang = 45 + 90 * k
        d = Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
        r0, r1 = 2.5, 6.6
        z0, z1 = TZ1 - 0.35, 4.55
        ln = math.hypot(r1 - r0, z0 - z1)
        pitch = math.degrees(math.atan2(z0 - z1, r1 - r0))
        mid = d * ((r0 + r1) / 2)
        zm = (z0 + z1) / 2
        T = M(mid.x, mid.y, zm, rz=ang, ry=pitch)
        wd.add(box(ln, 1.1, 0.16, 0.03), T @ M(0, 0, -0.08), "planks")
        for sy in (-1, 1):
            wd.add(box(ln, 0.14, 0.5, 0.03), T @ M(0, sy * 0.55, 0.12), "planks")
        w.add(box(ln - 0.1, 0.94, 0.05, 0.0), T @ M(0, 0, 0.04), "water", "xy")
        end = d * (r1 - 0.6)
        wd.add(box(0.38, 0.38, z1 - 0.5, 0.04), M(end.x, end.y, 0.7 + (z1 - 0.9) / 2), "wood_dark")
        ir.add(box(0.5, 1.3, 0.1, 0.02), M(end.x, end.y, z1 - 0.15, rz=ang + 90), "iron")
        # falling sheet from the flume lip to the basin (6 segments)
        lip = d * (r1 + 0.05)
        pts = []
        for i in range(7):
            t = i / 6
            pts.append(Vector((lip.x, lip.y, 0)) + d * (0.9 * t) + Vector((0, 0, z1 - 0.05 - (z1 - WATER_Z) * t * t ** 0.3)))
        falls[k + 1] = [(pts[i], pts[i + 1], (ang, 0.8)) for i in range(6)]
    # lily pads and cattails in the basin
    for k in range(5):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(3.6, 7.6)
        pl.add(cyl(rng.uniform(0.45, 0.7), rng.uniform(0.45, 0.7), 0.05, 10, 0), M(r * math.cos(a), r * math.sin(a), WATER_Z + 0.04), "leaf", "xy")
    for a0 in (200, 335):
        for j in range(5):
            a = math.radians(a0 + rng.uniform(-6, 6))
            r = rng.uniform(7.2, 8.1)
            h = rng.uniform(2.2, 3.4)
            x, y = r * math.cos(a), r * math.sin(a)
            pl.add(cyl(0.05, 0.04, h, 5, 0), M(x, y, WATER_Z, rx=rng.uniform(-6, 6), ry=rng.uniform(-6, 6)), "leaf_dark", "cyl")
            pl.add(cyl(0.13, 0.13, 0.55, 6, 0.04), M(x, y, WATER_Z + h - 0.8), "wood_dark", "cyl")
    w.add(cyl(RI - 0.02, RI - 0.02, 0.06, 8, 0), M(0, 0, WATER_Z - 0.06), "water", "xy")
    out = [st.build("Fountain", mat("small")), wd.build("Timber", mat("small")), ir.build("Iron", mat("small")),
           pl.build("Plants", mat("small")), w.build("Water", mat("water"))]
    for k, segs in sorted(falls.items()):
        for i, (p0, p1, spec) in enumerate(segs):
            f = Acc()
            dv = p1 - p0
            if isinstance(spec, tuple):  # a flat sheet `width` wide
                ang, width = spec
                horiz = math.hypot(dv.x, dv.y)
                pitch = math.degrees(math.atan2(-dv.z, horiz))
                c = (p0 + p1) / 2
                f.add(box(dv.length + 0.12, width, 0.09, 0.0), M(c.x, c.y, c.z, rz=ang, ry=pitch), "water", "xy")
            else:  # a round stream
                f.add(tube([p0, p1 + (p1 - p0).normalized() * 0.08], [(spec, spec)] * 2, 6, caps=True), M(), "water", "cyl")
            out.append(f.build("WaterFall_%d_%d" % (k, i + 1), mat("water")))
    return out

def P_crate_a():
    a, b = Acc(), Acc()
    crate(a, M(), 2.2, 1.7, 1.4)
    produce_fill(b, M(0, 0, 0.9), 1.9, 1.4, 0.0, "apple", random.Random(2))
    return [a.build("Crate", mat("small")), b.build("Produce", mat("small"))]


def P_crate_stack():
    a, b = Acc(), Acc()
    crate(a, M(-0.6, 0, 0), 2.2, 1.7, 1.4)
    crate(a, M(1.2, 0.3, 0, rz=8), 2.2, 1.7, 1.4, cell="wood")
    crate(a, M(0.2, 0.1, 1.42, rz=-6), 2.2, 1.7, 1.4)
    produce_fill(b, M(0.2, 0.1, 2.2, rz=-6), 1.9, 1.4, 0.0, "carrot", random.Random(3))
    return [a.build("Crates", mat("small")), b.build("Produce", mat("small"))]


def P_barrel():
    a, b = Acc(), Acc()
    barrel(a, M(), 0.85, 2.1)
    produce_fill(b, M(0, 0, 2.04), 1.0, 1.0, 0.0, "apple", random.Random(5))
    return [a.build("Barrel", mat("small")), b.build("Apples", mat("small"))]


def P_sack_pile():
    a, b = Acc(), Acc()
    sack(a, M(-0.7, 0.2, 0, rz=10), 1.3, 1.6, seed=1)
    sack(a, M(0.6, 0.3, 0, rz=-20), 1.25, 1.5, lean=0.2, seed=2)
    sack(b, M(-0.3, -0.9, 0, rz=30), 1.3, 1.2, seed=3, open_top="hay")
    sack(b, M(1.4, -0.7, 0, rz=-10), 1.2, 1.2, cell="cream", tie="red", seed=4)
    return [a.build("Sacks", mat("small")), b.build("Flour", mat("small"))]


def P_basket():
    a, b = Acc(), Acc()
    prof = [(0.7, 0), (0.95, 0.65), (1.05, 0.72), (1.0, 0.78), (0.9, 0.7), (0.65, 0.1)]
    a.add(lathe(prof, 14, True, False), M(), "straw", "cyl")
    arc = [Vector((math.cos(t) * 0.95, 0, 0.72 + math.sin(t) * 0.9)) for t in [math.pi * k / 10 for k in range(11)]]
    a.add(tube(arc, 0.06, 5), M(), "straw", "cyl")
    rng = random.Random(8)
    for i in range(7):
        ang = i * 360 / 7
        r = 0.45 if i else 0.0
        x, y = math.cos(math.radians(ang)) * r, math.sin(math.radians(ang)) * r
        b.add(sphere(0.25, 7, 5, 1, 1, 0.9), M(x, y, 0.72 + (0.12 if i == 0 else 0)), rng.choice(["apple", "apple", "orange", "apple_green"]), "cyl")
    for k in range(3):
        b.add(cyl(0.09, 0.02, 0.7, 6, 0), M(-0.3 + k * 0.25, 0.4, 0.8, ry=70, rz=20 + k * 10), "carrot", "cyl")
    return [a.build("Basket", mat("small")), b.build("Produce", mat("small"))]


def P_bench():
    a, b = Acc(), Acc()
    L = 5.6
    for i in range(3):
        a.add(box(L, 0.42, 0.12, 0.03), M(0, -0.5 + i * 0.47, 1.45), "wood_light", "along")
    for i in range(2):
        a.add(box(L, 0.12, 0.38, 0.03), M(0, 0.75, 2.1 + i * 0.5, rx=-10), "wood_light", "along")
    for sx in (-1, 1):  # cast iron sides: leg, seat support, back post, armrest
        x = sx * (L / 2 - 0.5)
        b.add(tube([(x, -0.6, 0.0), (x, -0.5, 0.7), (x, -0.4, 1.38)], 0.09, 6), M(), "iron", "cyl")
        b.add(tube([(x, 0.55, 0.0), (x, 0.58, 0.7), (x, 0.65, 1.38), (x, 0.85, 2.3), (x, 0.92, 2.85)], 0.09, 6), M(), "iron", "cyl")
        b.add(box(0.14, 1.4, 0.1, 0.02), M(x, 0.05, 1.36), "iron")
        b.add(tube([(x, -0.55, 1.38), (x, -0.65, 1.8), (x, -0.4, 2.0), (x, 0.65, 2.0)], 0.07, 6), M(), "iron", "cyl")
        b.add(box(0.2, 0.3, 0.06, 0.02), M(x, -0.6, 0.03), "iron")
        b.add(box(0.2, 0.3, 0.06, 0.02), M(x, 0.55, 0.03), "iron")
    return [a.build("Seat", mat("small")), b.build("Frame", mat("small"))]


def P_cart():
    a, b, g = Acc(), Acc(), Acc()
    L, W = 5.0, 3.0
    z0 = 1.6
    a.add(box(L, W, 0.2, 0.04), M(0, 0, z0), "planks_dark", "box", top_full=True)
    for sy in (-1, 1):
        a.add(box(L, 0.14, 0.75, 0.04), M(0, sy * (W / 2 - 0.07), z0 + 0.45), "planks", "along")
    for sx in (-1, 1):
        a.add(box(0.14, W - 0.28, 0.75, 0.04), M(sx * (L / 2 - 0.07), 0, z0 + 0.45), "planks", "box")
    for sx in (-1, 1):  # corner stakes
        for sy in (-1, 1):
            a.add(box(0.2, 0.2, 1.1, 0.04), M(sx * (L / 2 - 0.1), sy * (W / 2 - 0.1), z0 + 0.5), "wood_dark")
    # axle, wheels at the sides (centre), handles out to -X, a resting leg
    b.add(cyl(0.12, 0.12, W + 0.6, 6, 0), M(0.4, -(W + 0.6) / 2, 1.0, rx=-90), "iron", "cyl")
    for sy in (-1, 1):
        y = sy * (W / 2 + 0.2)
        wm = M(0.4, y, 1.0, rx=90)
        b.add(lathe([(0.95, -0.1), (1.0, -0.12), (1.0, 0.12), (0.95, 0.1), (0.85, 0.1), (0.85, -0.1)], 12, False, False), wm, "wood_dark", "cyl")
        b.add(cyl(0.22, 0.22, 0.3, 8, 0.03), wm @ M(0, 0, -0.15), "iron", "cyl")
        for k in range(6):
            b.add(box(0.1, 0.65, 0.08, 0.0), wm @ M(0, 0, 0, rz=30 * k) @ M(0, 0.53, 0) if False else
                  wm @ M(0, 0, 0, rz=60 * k) @ M(0, 0.53, 0), "wood", "box")
        b.add(lathe([(1.0, -0.12), (1.05, -0.1), (1.05, 0.1), (1.0, 0.12)], 12, False, False), wm, "iron", "cyl")
    for sy in (-1, 1):
        b.add(box(1.8, 0.16, 0.16, 0.03), M(-L / 2 - 0.8, sy * (W / 2 - 0.3), z0 - 0.05, ry=8), "wood", "along")
    b.add(box(0.16, W - 0.5, 0.14, 0.03), M(-L / 2 - 1.55, 0, z0 - 0.15), "wood", "box")
    b.add(box(0.18, 0.18, 1.5, 0.03), M(-L / 2 + 0.6, 0, 0.75), "wood_dark")
    # produce: crates of apples and carrots + a sack
    rng = random.Random(12)
    crate(g, M(-1.2, 0, z0 + 0.1), 1.8, 1.5, 0.9)
    produce_fill(g, M(-1.2, 0, z0 + 0.65), 1.6, 1.3, 0.0, "apple", rng)
    crate(g, M(0.8, -0.55, z0 + 0.1, rz=5), 1.6, 1.3, 0.9, cell="wood")
    produce_fill(g, M(0.8, -0.55, z0 + 0.65, rz=5), 1.4, 1.1, 0.0, "orange", rng)
    sack(g, M(1.0, 0.75, z0 + 0.1, rz=20), 1.0, 1.3, seed=7)
    g.add(sphere(0.55, 8, 5, 1, 1, 0.75), M(1.9, 0.6, z0 + 0.5), "pumpkin", "cyl")
    g.add(cyl(0.06, 0.04, 0.25, 5, 0), M(1.9, 0.6, z0 + 0.85), "leaf_dark", "cyl")
    return [a.build("Cart", mat("small")), b.build("Wheels", mat("small")), g.build("Goods", mat("small"))]


def P_planter():
    a, b = Acc(), Acc()
    L, W, H = 4.0, 1.5, 1.3
    a.add(box(L, W, H, 0.08), M(0, 0, H / 2), "planks", "box", top="soil")
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.add(box(0.28, 0.28, H + 0.15, 0.05), M(sx * (L / 2 - 0.1), sy * (W / 2 - 0.1), (H + 0.15) / 2), "wood_dark")
    a.add(box(L + 0.2, W + 0.2, 0.14, 0.04), M(0, 0, H + 0.07), "wood_light", "box", top="soil")
    a.add(box(L - 0.3, W - 0.3, 0.06, 0), M(0, 0, H + 0.12), "soil", "box", top="soil")
    rng = random.Random(21)
    cols = ["pink", "yellow", "purple", "white", "red"]
    for i in range(9):
        x = -L / 2 + 0.4 + i * (L - 0.8) / 8 + rng.uniform(-0.1, 0.1)
        y = rng.uniform(-0.3, 0.3)
        leafy_plant(b, M(x, y, H + 0.12), n=5, length=0.55, width=0.28, up=45, seed=i)
        if i % 2 == 0 or rng.random() < 0.4:
            zt = H + rng.uniform(0.6, 1.0)
            b.add(cyl(0.025, 0.02, zt - H, 4, 0), M(x, y, H), "leaf_dark", "cyl")
            flower_head(b, M(x, y, zt, rx=rng.uniform(-20, 20), ry=rng.uniform(-20, 20)), 0.24, 5, rng.choice(cols))
    return [a.build("Planter", mat("small")), b.build("Plants", mat("small"))]


def P_notice_board():
    a, b = Acc(), Acc()
    W, H = 4.0, 2.6
    for sx in (-1, 1):
        a.add(box(0.36, 0.36, 6.0, 0.06), M(sx * (W / 2 + 0.2), 0, 3.0), "wood")
        a.add(box(0.6, 0.6, 0.3, 0.06), M(sx * (W / 2 + 0.2), 0, 0.15), "stone")
    a.add(box(W + 0.2, 0.3, H + 0.2, 0.05), M(0, 0.05, 4.2), "wood_dark")
    b.add(box(W - 0.1, 0.12, H - 0.15, 0.02), M(0, -0.12, 4.2), "cork", "box", front="cork")
    for sx in (-1, 1):  # little gable roof
        a.add(box(W / 2 + 0.7, 1.3, 0.12, 0.03), M(sx * (W / 4 + 0.27), 0, 6.15, ry=sx * 24), "red", "box", top="red")
    a.add(box(W + 0.4, 0.2, 0.3, 0.04), M(0, 0, 5.75), "wood")
    a.add(box(W - 0.2, 0.5, 0.12, 0.03), M(0, -0.2, 2.8), "wood_light", "along")  # little shelf
    return [a.build("Board", mat("small")), b.build("Notes", mat("small"))]


def P_bunting_pole():
    a, b = Acc(), Acc()
    Hh = 14.0
    a.add(cyl(0.9, 0.8, 0.5, 8, 0.06), M(), "stone", "cyl")
    a.add(cyl(0.6, 0.5, 0.5, 8, 0.05), M(0, 0, 0.5), "stone", "cyl")
    a.add(cyl(0.2, 0.15, Hh - 1.0, 8, 0.0), M(0, 0, 1.0), "white", "cyl")
    for z in (3.0, 7.0):  # painted spiral bands -> simple coloured collars
        a.add(cyl(0.22, 0.22, 0.25, 8, 0.02), M(0, 0, z), "red", "cyl")
    a.add(cyl(0.3, 0.3, 0.2, 10, 0.04), M(0, 0, Hh - 2.0), "gold", "cyl")
    a.add(sphere(0.3, 8, 6), M(0, 0, Hh + 0.2), "gold", "cyl")
    # crown hoop + hanging pennants
    hoop_z = Hh - 2.0
    Rh = 1.6
    ring = [Vector((math.cos(t) * Rh, math.sin(t) * Rh, hoop_z)) for t in [2 * math.pi * k / 16 for k in range(17)]]
    a.add(tube(ring, 0.06, 4, caps=False), M(), "gold", "cyl")
    for k in range(4):
        ang = math.pi * k / 2
        a.add(tube([(0, 0, hoop_z + 0.1), (math.cos(ang) * Rh, math.sin(ang) * Rh, hoop_z)], 0.05, 4), M(), "gold", "cyl")
    cols = ["red", "yellow", "blue", "pink", "mint", "orange"]
    n = 12
    for k in range(n):
        ang = 2 * math.pi * (k + 0.5) / n
        c = Vector((math.cos(ang) * Rh, math.sin(ang) * Rh, hoop_z - 0.05))
        tri = [(-0.36, 0), (0.36, 0), (0, -1.0)]
        bm = prism(tri, 0.04, 0.01)
        b.add(bm, M(c.x, c.y, c.z, rz=math.degrees(ang) + 90), cols[k % len(cols)], "xz")
    # streamers falling from the hoop
    for k in range(6):
        ang = 2 * math.pi * k / 6
        c = Vector((math.cos(ang) * Rh, math.sin(ang) * Rh, hoop_z))
        pts = [c + Vector((math.cos(ang) * 0.25 * t, math.sin(ang) * 0.25 * t, -3.2 * t + 0.15 * math.sin(t * 9))) for t in [i / 6 for i in range(7)]]
        b.add(tube(pts, (0.14, 0.015), 4, caps=False, hint=Vector((-math.sin(ang), math.cos(ang), 0))), M(), cols[(k * 2 + 1) % 6], "cyl")
    # swallow-tail flag at the top
    flag = [(0, 0), (2.4, 0.1), (1.9, -0.6), (2.4, -1.3), (0, -1.2)]
    rows = []
    for i in range(6):
        t = i / 5
        x = 2.4 * t
        wv = 0.18 * math.sin(t * 5)
        rows.append([(x, wv, Hh - 0.15), (x * 0.98, wv, Hh - 1.35 + (0.4 * t if t > 0.75 else 0))])
    b.add(sheet(rows, True), M(0.2, 0, 0), "red", "xz")
    return [a.build("Pole", mat("small")), b.build("Bunting", mat("small"))]


def P_market_sign():
    a, s, f = Acc(), Acc(), Acc()
    W = 11.0  # post spacing (clear walkway ~10)
    H = 9.0
    for sx in (-1, 1):
        x = sx * W / 2
        a.add(box(1.3, 1.3, 0.7, 0.1), M(x, 0, 0.35), "stone")
        a.add(box(0.7, 0.7, H + 1.2, 0.08), M(x, 0, 0.6 + (H + 1.2) / 2), "wood")
        a.add(box(0.95, 0.95, 0.3, 0.06), M(x, 0, H + 1.9), "wood_light")
        a.add(sphere(0.35, 8, 6), M(x, 0, H + 2.35), "gold", "cyl")
        # knee braces
        a.add(box(0.28, 0.32, 2.2, 0.04), M(x - sx * 0.75, 0, H - 0.6, ry=sx * 45), "wood_dark")
        # climbing flowers on the posts
        for k in range(4):
            leafy_plant(f, M(x + 0.2 * math.cos(k * 2), -0.38, 1.4 + k * 1.8, rx=-70), n=3, length=0.6, width=0.32, up=20, seed=k + sx)
            flower_head(f, M(x + 0.15 * math.sin(k), -0.45, 1.8 + k * 1.8, rx=-80), 0.26, 5, ["pink", "yellow", "white", "purple"][k])
    a.add(box(W + 1.6, 0.6, 0.55, 0.08), M(0, 0, H + 0.2), "wood")
    # arched top beam
    arc = [Vector((-W / 2 - 0.4 + (W + 0.8) * t, 0, H + 1.35 + 0.9 * math.sin(math.pi * t))) for t in [k / 12 for k in range(13)]]
    a.add(tube(arc, (0.28, 0.32), 6, hint=Vector((0, 0, 1))), M(), "wood_light", "cyl")
    for t in (0.25, 0.5, 0.75):
        x = -W / 2 - 0.4 + (W + 0.8) * t
        a.add(box(0.2, 0.25, 0.9 * math.sin(math.pi * t) + 0.9, 0.03), M(x, 0, H + 0.45 + (0.9 * math.sin(math.pi * t) + 0.9) / 2), "wood_dark")
    # bunting garland under the beam
    cols = ["red", "yellow", "blue", "pink", "mint"]
    n = 11
    for k in range(n):
        t = (k + 0.5) / n
        x = -W / 2 + 0.3 + (W - 0.6) * t
        z = H - 0.1 - 0.7 * math.sin(math.pi * t)
        f.add(prism([(-0.32, 0), (0.32, 0), (0, -0.8)], 0.04, 0.01), M(x, -0.3, z), cols[k % 5], "xz")
    rope = [Vector((-W / 2 + 0.3 + (W - 0.6) * t, -0.3, H - 0.1 - 0.7 * math.sin(math.pi * t))) for t in [k / 12 for k in range(13)]]
    f.add(tube(rope, 0.03, 4, caps=False), M(), "cream", "cyl")
    # blank sign board on the arch (the game writes on its -Y face)
    s.add(box(7.2, 0.3, 1.9, 0.08), M(0, -0.38, H + 1.45), "wood_dark", "box", front="sign")
    for sx in (-1, 1):
        a.add(box(0.2, 0.2, 0.5, 0.02), M(sx * 3.0, -0.3, H + 0.55), "iron")
    return [a.build("Arch", mat("small")), s.build("Sign", mat("small")), f.build("Garland", mat("small"))]


def P_barn_gate():
    """One leaf of a barn doorway gate (round 10): a framed picket leaf with a
    Z brace and iron strap hinges. 4 studs wide, 4.2 tall; the game stretches
    it to each doorway's width. The hinge side is -X."""
    a, b = Acc(), Acc()
    L, H = 4.0, 4.2
    for x in (-L / 2 + 0.18, L / 2 - 0.18):  # stiles
        a.add(box(0.36, 0.3, H, 0.05), M(x, 0, H / 2), "wood_dark")
    for z in (0.55, 2.25, H - 0.2):  # rails
        a.add(box(L - 0.5, 0.26, 0.34, 0.04), M(0, -0.03, z), "wood")
    n = 5
    for k in range(n):  # pickets with rounded tops
        x = -L / 2 + 0.36 + (k + 0.5) * (L - 0.72) / n
        a.add(box(0.5, 0.16, H - 0.65, 0.04), M(x, 0.06, 0.25 + (H - 0.65) / 2), "wood_light")
    ang = math.degrees(math.atan2(2.25 - 0.55, L - 0.72))  # Z brace, low at the hinge
    ln = math.hypot(L - 0.72, 2.25 - 0.55)
    a.add(box(ln, 0.24, 0.3, 0.04), M(0, -0.17, (0.55 + 2.25) / 2, ry=-ang), "wood")
    a.add(box(ln, 0.24, 0.3, 0.04), M(0, -0.17, (2.25 + H - 0.2) / 2, ry=-ang), "wood")
    for z in (0.75, H - 0.45):  # strap hinges
        b.add(box(1.5, 0.36, 0.2, 0.03), M(-L / 2 + 0.75, -0.02, z), "iron")
        b.add(cyl(0.12, 0.12, 0.5, 6, 0.02), M(-L / 2, 0, z - 0.25), "iron", "cyl")
    b.add(box(0.5, 0.4, 0.24, 0.03), M(L / 2 - 0.3, -0.05, 2.25), "iron")  # latch
    b.add(cyl(0.09, 0.09, 0.35, 6, 0.01), M(L / 2 - 0.3, -0.28, 2.1, rx=90), "gold", "cyl")
    return [a.build("Gate", mat("small")), b.build("Hardware", mat("small"))]


def P_stall_back():
    """Dressing for the back of every market stall (round 10): a white garden
    trellis with climbing roses, two flower planters, a crate of produce and a
    pair of lanterns. Front (-Y) faces away from the stall's back wall."""
    tr, pl, gr, fl, la, gl = Acc(), Acc(), Acc(), Acc(), Acc(), Acc()
    W, H = 12.0, 4.6
    rng = random.Random(77)
    for x in (-W / 2, -W / 6, W / 6, W / 2):  # trellis posts
        tr.add(box(0.32, 0.32, H + 0.4, 0.05), M(x, 0.3, (H + 0.4) / 2), "white")
        tr.add(box(0.5, 0.5, 0.25, 0.05), M(x, 0.3, H + 0.5), "white")
    tr.add(box(W + 0.5, 0.3, 0.3, 0.05), M(0, 0.3, H + 0.2), "white")
    tr.add(box(W + 0.2, 0.22, 0.22, 0.04), M(0, 0.3, 1.0), "white")
    for i in range(9):  # diagonal lattice, kept inside the frame
        x = -W / 2 + 1.6 + i * (W - 3.2) / 8
        for sgn in (-1, 1):
            tr.add(box(4.4, 0.1, 0.16, 0.02), M(x, 0.36, 2.6, ry=sgn * 45), "white")
    for i in range(26):  # climbing greenery and roses
        x = rng.uniform(-W / 2 + 0.3, W / 2 - 0.3)
        z = rng.uniform(1.6, H + 0.3)
        leafy_plant(gr, M(x, 0.1, z, rx=80), n=4, length=0.7, width=0.36, up=20, seed=100 + i)
        if rng.random() < 0.6:
            flower_head(fl, M(x + rng.uniform(-0.3, 0.3), -0.05, z + rng.uniform(-0.2, 0.3), rx=80 + rng.uniform(-15, 15)),
                        0.26, 5, rng.choice(["rose", "pink", "white", "yellow"]))
    for x in (-3.6, 3.6):  # planters along the base
        L, Wd, Hp = 4.2, 1.3, 1.0
        pl.add(box(L, Wd, Hp, 0.08), M(x, -0.6, Hp / 2), "planks", "box", top="soil")
        pl.add(box(L + 0.2, Wd + 0.2, 0.14, 0.04), M(x, -0.6, Hp + 0.07), "wood_light", "box", top="soil")
        for k in range(7):
            px = x - L / 2 + 0.4 + k * (L - 0.8) / 6
            leafy_plant(gr, M(px, -0.6, Hp + 0.1), n=5, length=0.55, width=0.28, up=45, seed=k + int(x * 10))
            zt = Hp + rng.uniform(0.5, 0.9)
            gr.add(cyl(0.025, 0.02, zt - Hp, 4, 0), M(px, -0.6, Hp), "leaf_dark", "cyl")
            flower_head(fl, M(px, -0.6, zt), 0.24, 5, rng.choice(["pink", "yellow", "purple", "white", "red"]))
    crate(pl, M(0, -0.7, 0, rz=4), 1.9, 1.4, 1.1)
    produce_fill(fl, M(0, -0.7, 0.75, rz=4), 1.7, 1.2, 0.0, "apple", rng)
    for x in (-W / 2, W / 2):  # lanterns on brackets at the outer posts
        tr.add(box(0.14, 1.0, 0.14, 0.02), M(x, -0.2, H - 0.2), "iron")
        lantern(la, gl, M(x, -0.65, H - 0.25), 0.9)
    return [tr.build("Trellis", mat("small")), pl.build("Planters", mat("small")), gr.build("Greenery", mat("small")),
            fl.build("Flowers", mat("small")), la.build("Lanterns", mat("small")), gl.build("Glass", mat("small"))]


def P_ranch_gate():
    """The entrance over every plot's front (round 13): a big ranch gate with
    log posts on stone footings, a log cross beam with knee braces, a blank
    sign board hung on chains (the game writes "Plot N" on both faces), an
    iron horseshoe on top and short split-rail wings. About 34 wide and 16
    tall; the opening between the posts is 20.6 studs. Front (-Y) faces the
    path, away from the plot."""
    a, st, ir, sg = Acc(), Acc(), Acc(), Acc()
    PX, PH = 11.0, 15.6
    rng = random.Random(1313)
    for sx in (-1, 1):
        x = sx * PX
        st.add(box(2.9, 2.9, 1.1, 0.18), M(x, 0, 0.55), "stone_blocks")
        st.add(box(2.4, 2.4, 0.35, 0.1), M(x, 0, 1.2), "stone")
        a.add(cyl(0.86, 0.76, PH, 10, 0.1), M(x, 0, 1.2, rz=rng.uniform(0, 40)), "wood", "cyl")
        a.add(cyl(0.82, 0.25, 0.55, 10, 0.05), M(x, 0, 1.2 + PH), "wood_dark", "cyl")
        # knee braces between the post and the tie beam
        ang = math.degrees(math.atan2(2.4, 3.2))
        a.add(box(4.2, 0.5, 0.5, 0.06), M(x - sx * 1.75, 0, 11.7, ry=sx * ang), "wood_dark")
        # split-rail wing out to a short end post
        ex = sx * (PX + 6.2)
        a.add(cyl(0.42, 0.38, 4.6, 8, 0.05), M(ex, 0.1, 0), "wood", "cyl")
        a.add(cyl(0.4, 0.15, 0.3, 8, 0.03), M(ex, 0.1, 4.6), "wood_dark", "cyl")
        for z, dz in ((1.7, 0.18), (3.5, -0.12)):
            x0 = x + sx * 0.6
            ln = abs(ex - x0) + 0.6
            a.add(cyl(0.22, 0.22, ln, 6, 0.03), M(min(x0, ex) - 0.3, 0.1, z + dz, ry=90), "wood_light", "cyl")
    # top log beam and the lower tie beam
    a.add(cyl(0.68, 0.62, 2 * PX + 5.0, 10, 0.08), M(-PX - 2.5, 0, 15.2, ry=90), "wood", "cyl")
    a.add(cyl(0.42, 0.42, 2 * PX, 8, 0.05), M(-PX, 0, 13.4, ry=90), "wood_dark", "cyl")
    for x in (-PX - 2.5, PX + 2.5):  # sawn beam ends
        a.add(cyl(0.6, 0.6, 0.06, 10, 0.0), M(x - (0.03 if x < 0 else -0.03), 0, 15.2, ry=90), "wood_light", "cyl")
    # sign board and its frame
    BW, BH, BZ = 11.0, 3.4, 9.6
    sg.add(box(BW, 0.4, BH, 0.04), M(0, 0, BZ), "cream")
    for z in (BZ - BH / 2 - 0.2, BZ + BH / 2 + 0.2):
        a.add(box(BW + 0.9, 0.56, 0.4, 0.06), M(0, 0, z), "wood_dark")
    for x in (-BW / 2 - 0.25, BW / 2 + 0.25):
        a.add(box(0.5, 0.56, BH + 0.8, 0.06), M(x, 0, BZ), "wood_dark")
    # chains from the tie beam to the board
    top = BZ + BH / 2 + 0.4
    for x in (-3.8, 3.8):
        n = 3
        for k in range(n):
            z = top + (13.0 - top) * (k + 0.5) / n
            ir.add(box(0.12 if k % 2 else 0.34, 0.34 if k % 2 else 0.12, (13.0 - top) / n + 0.12, 0.04), M(x, 0, z), "iron")
        ir.add(box(0.6, 0.6, 0.18, 0.03), M(x, 0, top + 0.05), "iron")
    # horseshoe on top of the beam (open end up, for luck)
    arc = [Vector((1.05 * math.cos(t), -0.05, 16.95 + 1.05 * math.sin(t)))
           for t in [math.radians(150 + 240 * k / 16) for k in range(17)]]
    ir.add(tube(arc, 0.17, 6), M(), "iron", "cyl")
    ir.add(box(0.3, 0.3, 0.5, 0.04), M(0, 0, 16.0), "iron")
    return [a.build("Gate", mat("small")), st.build("Footings", mat("small")),
            ir.build("Iron", mat("small")), sg.build("Sign", mat("small"))]


PROPS = {
    "Market_Fountain_Ranch": P_fountain, "Prop_Crate_A": P_crate_a, "Prop_Crate_Stack": P_crate_stack,
    "Prop_Barrel": P_barrel, "Prop_Sack_Pile": P_sack_pile, "Prop_Basket_Produce": P_basket,
    "Prop_Bench": P_bench, "Prop_Cart": P_cart, "Prop_Planter": P_planter,
    "Prop_NoticeBoard": P_notice_board, "Prop_Bunting_Pole": P_bunting_pole, "Prop_Market_Sign": P_market_sign,
    "Prop_Barn_Gate": P_barn_gate, "Prop_Stall_Back": P_stall_back,
    "Prop_Ranch_Gate": P_ranch_gate,
}

# STALLS and NPCS are appended below (market_stalls / market_npcs sections).
STALLS = {}
NPCS = {}


# ===========================================================================
# STALLS (front / customer side faces -Y)
# ===========================================================================

PX, FY, BY = 6.9, -3.9, 3.9       # post x, front / back post y
AW_X = 7.8                        # awning half width
AW_FRONT, AW_BACK = -5.3, 4.9     # awning front / back y
DECK = 0.4
COUNTER_Y, COUNTER_TOP = -3.1, 3.5
SHELF_Y = 3.45
SHELVES = (2.7, 4.7, 6.6)


def stripe_scallop(a, T, width, depth, k, cell, round_d=0.4):
    """One valance tab (one stripe wide) in local XZ: top edge at z = 0, hangs down."""
    pts = [(0, 0), (width, 0), (width, -depth)]
    for i in range(1, 6):
        t = i / 6
        pts.append((width * (1 - t), -depth - math.sin(t * math.pi) * round_d))
    pts.append((0, -depth))
    bm = prism(pts, 0.05, 0.0)
    k2 = k % 2
    u0, u1 = (k2 + 0.15) / MT.STRIPES, (k2 + 0.85) / MT.STRIPES
    dx = width / (u1 - u0)
    lo = (-u0 * dx, -1, -depth - round_d)
    hi = (lo[0] + dx, 1, 0)
    a.add(bm, T, cell, "xz", lo=lo, hi=hi, back_ny=2)


def awning_shed(aw, fr, th):
    """Single slope striped awning: high at the back, low at the front."""
    zf, zb = 9.6, 12.0
    zof = lambda y: zf + (y - AW_FRONT) / (AW_BACK - AW_FRONT) * (zb - zf)
    cell = th["stripe"]
    nx, ny = 16, 5
    rows = []
    for j in range(ny + 1):
        y = AW_FRONT + (AW_BACK - AW_FRONT) * j / ny
        row = []
        for i in range(nx + 1):
            x = -AW_X + 2 * AW_X * i / nx
            sag = 0.12 * math.sin(math.pi * (i % 2 + 0.5) / 2) if False else 0.0
            z = zof(y) - 0.25 * math.sin(math.pi * j / ny) + 0.06 * math.cos(2 * math.pi * x / (2 * AW_X / 8 * 2) * 2)
            row.append((x, y, z))
        rows.append(row)
    aw.add(sheet(rows, True), M(), cell, "xy", lo=(-AW_X, AW_FRONT, 0), hi=(AW_X, AW_BACK, 1))
    # rolled front edge + front scallops
    aw.add(tube([(-AW_X - 0.05, AW_FRONT, zf), (AW_X + 0.05, AW_FRONT, zf)], 0.2, 8), M(), cell, "xy",
           lo=(-AW_X, -10, 0), hi=(AW_X, 10, 1))
    w = 2 * AW_X / MT.STRIPES
    for k in range(MT.STRIPES):
        stripe_scallop(aw, M(-AW_X + k * w, AW_FRONT - 0.02, zf - 0.05), w, 0.55, k, cell)
    # side valances following the slope
    L = AW_BACK - AW_FRONT
    ang = math.degrees(math.atan2(zb - zf, L))
    n = 6
    for sx in (-1, 1):
        for k in range(n):
            T = M(sx * (AW_X + 0.03), AW_FRONT, zf, rz=90) @ M(0, 0, 0, ry=-ang) @ M(k * L / n, 0, -0.05)
            stripe_scallop(aw, T, L / n, 0.4, k, cell, 0.3)
    # timber: front + back beams, posts, rafters, front roll bar brackets
    for y, zt in ((FY, zof(FY) - 0.35), (BY, zof(BY) - 0.35)):
        fr.add(box(2 * PX + 0.8, 0.5, 0.5, 0.06), M(0, y, zt - 0.25), "wood", "along")
        for sx in (-1, 1):
            h = zt
            fr.add(box(0.6, 0.6, h, 0.07), M(sx * PX, y, h / 2), "wood")
    for x in (-PX, -PX / 3, PX / 3, PX):
        p0 = Vector((x, AW_FRONT + 0.2, zf - 0.22))
        p1 = Vector((x, AW_BACK - 0.1, zb - 0.32))
        fr.add(tube([p0, p1], (0.16, 0.16), 4, hint=Vector((1, 0, 0)), twist=math.pi / 4), M(), "wood_dark", "cyl")
    for sx in (-1, 1):  # side beams + corner braces
        fr.add(tube([(sx * PX, FY, zof(FY) - 0.6), (sx * PX, BY, zof(BY) - 0.6)], (0.22, 0.22), 4, twist=math.pi / 4), M(), "wood", "cyl")
        fr.add(tube([(sx * PX, FY, zof(FY) - 2.2), (sx * (PX - 1.6), FY, zof(FY) - 0.6)], (0.14, 0.14), 4, twist=math.pi / 4), M(), "wood_dark", "cyl")
    return zof(AW_FRONT), zof


def awning_gable(aw, fr, th):
    """Tent canopy: ridge front-to-back, eaves at the sides, striped front gable."""
    ze, zr = 9.8, 12.6
    cell = th["stripe"]
    ny = 8
    for sx in (-1, 1):
        rows = []
        for j in range(ny + 1):
            y = AW_FRONT + (AW_BACK - AW_FRONT) * j / ny
            row = []
            for i in range(5):
                t = i / 4
                x = sx * AW_X * t
                z = zr + (ze - zr) * t - 0.22 * math.sin(math.pi * t)
                row.append((x, y, z))
            rows.append(row if sx > 0 else row[::-1])
        aw.add(sheet(rows, True), M(), cell, "xy", lo=(-AW_X, AW_FRONT, 0), hi=(AW_X, AW_BACK, 1), rot=True)
        # eave roll + side scallops
        aw.add(tube([(sx * AW_X, AW_FRONT - 0.05, ze), (sx * AW_X, AW_BACK + 0.05, ze)], 0.18, 8), M(), cell, "yz",
               lo=(0, AW_FRONT, 0), hi=(1, AW_BACK, 1))
        L = AW_BACK - AW_FRONT
        for k in range(MT.STRIPES):
            T = M(sx * (AW_X + 0.02), AW_FRONT, ze - 0.05, rz=90) @ M(k * L / MT.STRIPES, 0, 0)
            stripe_scallop(aw, T, L / MT.STRIPES, 0.5, k, cell, 0.35)
    # front + back gable triangles (cloth) and the front valance
    for y in (AW_FRONT + 0.02, AW_BACK - 0.02):
        tri = [(-AW_X, ze), (AW_X, ze), (0, zr)]
        aw.add(prism(tri, 0.06, 0.0), M(0, y, 0), cell, "xz", lo=(-AW_X, -1, ze), hi=(AW_X, 1, zr), back_ny=2)
    w = 2 * AW_X / MT.STRIPES
    for k in range(MT.STRIPES):
        stripe_scallop(aw, M(-AW_X + k * w, AW_FRONT - 0.06, ze), w, 0.5, k, cell)
    aw.add(tube([(-AW_X, AW_FRONT - 0.05, ze), (AW_X, AW_FRONT - 0.05, ze)], 0.16, 8), M(), cell, "xy", lo=(-AW_X, -10, 0), hi=(AW_X, 10, 1))
    # timber: posts, beams, ridge pole, king posts
    for y in (FY, BY):
        fr.add(box(2 * PX + 0.8, 0.5, 0.5, 0.06), M(0, y, ze - 0.55), "wood", "along")
        for sx in (-1, 1):
            fr.add(box(0.6, 0.6, ze - 0.3, 0.07), M(sx * PX, y, (ze - 0.3) / 2), "wood")
        fr.add(box(0.4, 0.4, zr - ze, 0.05), M(0, y, ze - 0.3 + (zr - ze) / 2), "wood_dark")
    fr.add(tube([(0, AW_FRONT + 0.3, zr - 0.3), (0, AW_BACK - 0.3, zr - 0.3)], (0.2, 0.2), 4, twist=math.pi / 4), M(), "wood", "cyl")
    for sx in (-1, 1):
        fr.add(tube([(sx * PX, FY, ze - 0.7), (sx * PX, BY, ze - 0.7)], (0.22, 0.22), 4, twist=math.pi / 4), M(), "wood", "cyl")
        fr.add(tube([(sx * PX, FY, ze - 2.3), (sx * (PX - 1.6), FY, ze - 0.7)], (0.14, 0.14), 4, twist=math.pi / 4), M(), "wood_dark", "cyl")
    return ze, None


def stall_frame(fr, th):
    # deck of planks on a dark sill
    fr.add(box(2 * PX + 0.4, BY - COUNTER_Y + 0.6, DECK, 0.05), M(0, (BY + COUNTER_Y) / 2 + 0.1, DECK / 2), "planks", "box",
           top="planks", top_full=True)
    # stone footings
    for sx in (-1, 1):
        for y in (FY, BY):
            fr.add(box(1.2, 1.2, 0.55, 0.1), M(sx * PX, y, 0.27), "stone")
    # counter: plank body, painted panels framed in cream trim, thick top, kick board
    cw = 2 * (PX - 0.7)
    fr.add(box(cw, 1.5, COUNTER_TOP - 0.3, 0.06), M(0, COUNTER_Y, (COUNTER_TOP - 0.3) / 2), "planks_dark", "along")
    fr.add(box(cw + 1.2, 1.95, 0.32, 0.08, 2), M(0, COUNTER_Y - 0.08, COUNTER_TOP - 0.16), "wood_light", "box", top="planks", top_full=True)
    fr.add(box(cw + 0.2, 1.7, 0.4, 0.05), M(0, COUNTER_Y, 0.2), "wood_dark", "along")
    np_ = 3
    pw = (cw - 0.8) / np_
    for i in range(np_):
        x = -cw / 2 + 0.4 + pw * (i + 0.5)
        fr.add(box(pw - 0.5, 0.08, 1.9, 0.03), M(x, COUNTER_Y - 0.78, 1.75), th["paint"], "box")
        fr.add(box(pw - 0.2, 0.1, 0.16, 0.03), M(x, COUNTER_Y - 0.8, 2.78), th["trim"], "along")
        fr.add(box(pw - 0.2, 0.1, 0.16, 0.03), M(x, COUNTER_Y - 0.8, 0.72), th["trim"], "along")
        for sx in (-1, 1):
            fr.add(box(0.16, 0.1, 2.2, 0.03), M(x + sx * (pw - 0.36) / 2, COUNTER_Y - 0.8, 1.75), th["trim"])
    for sx in (-1, 1):
        fr.add(box(0.45, 1.75, COUNTER_TOP - 0.3, 0.06), M(sx * cw / 2, COUNTER_Y, (COUNTER_TOP - 0.3) / 2), "wood")
    # back wall (vertical boards) with framing and shelves on brackets
    wh = 8.0
    fr.add(box(2 * PX - 0.6, 0.3, wh, 0.04), M(0, BY + 0.15, DECK + wh / 2), "planks", "box", rot=True)
    fr.add(box(2 * PX - 0.4, 0.45, 0.4, 0.05), M(0, BY + 0.1, DECK + wh), "wood", "along")
    for i, z in enumerate(SHELVES):
        fr.add(box(2 * PX - 1.2, 1.0, 0.18, 0.04), M(0, SHELF_Y, DECK + z), "wood_light", "box", top="planks", top_full=True)
        for x in (-4.0, 0.0, 4.0):
            fr.add(prism([(0, 0), (0.75, 0), (0.75, -0.18), (0.15, -0.65), (0, -0.65)], 0.14, 0.02), M(x, SHELF_Y + 0.42, DECK + z - 0.09, rz=-90), "wood_dark", "xz")
    # side half-walls (low lattice-less rails between front and back posts)
    for sx in (-1, 1):
        fr.add(box(0.2, BY - FY - 0.6, 0.22, 0.03), M(sx * PX, 0, 3.0), "wood", "box")
        fr.add(box(0.2, BY - FY - 0.6, 0.22, 0.03), M(sx * PX, 0, 1.6), "wood", "box")


def stall_sign(sg, fr, z0, y, w=9.4, h=2.2):
    sg.add(box(w, 0.3, h, 0.1, 2), M(0, y, z0 + h / 2), "wood_dark", "box", front="sign")
    for sx in (-1, 1):
        fr.add(box(0.26, 0.26, 1.0, 0.03), M(sx * (w / 2 - 1.2), y + 0.2, z0 - 0.3), "iron")
        fr.add(sphere(0.16, 6, 4), M(sx * (w / 2 + 0.1), y, z0 + h + 0.05), "gold", "cyl")


# --- per-shop goods ------------------------------------------------------------

def goods_decor(g, fr, gl, th):
    rng = random.Random(31)
    zt = COUNTER_TOP
    gift_box(g, M(-4.6, COUNTER_Y, zt, rz=12), 0.9, cell="pink", ribbon="gold")
    gift_box(g, M(-3.5, COUNTER_Y - 0.2, zt, rz=-8), 0.7, cell="blue", ribbon="white")
    gift_box(g, M(-4.1, COUNTER_Y + 0.1, zt + 0.74, rz=30), 0.55, cell="purple", ribbon="gold")
    pot_plant(g, M(-1.4, COUNTER_Y, zt), 0.42, 0.6, pot="terracotta", flowers="pink", seed=2)
    birdhouse(g, M(1.2, COUNTER_Y, zt, rz=-15), "mint", "red")
    pot_plant(g, M(3.0, COUNTER_Y, zt), 0.4, 0.55, pot="blue", flowers="yellow", seed=3)
    birdhouse(g, M(4.6, COUNTER_Y + 0.1, zt, rz=12), "lilac", "teal")
    # shelves
    sz = [DECK + z + 0.09 for z in SHELVES]
    for i, x in enumerate((-5.0, -2.5, 0.0, 2.5, 5.0)):
        k = i % 3
        if k == 0:
            pot_plant(g, M(x, SHELF_Y, sz[0]), 0.4, 0.55, pot=["terracotta", "cream", "pink"][i % 3], flowers=["purple", "white", "red"][i % 3], seed=10 + i)
        elif k == 1:
            gift_box(g, M(x, SHELF_Y, sz[0], rz=rng.uniform(-15, 15)), 0.75, cell=["yellow", "mint"][i % 2], ribbon="red")
        else:
            birdhouse(g, M(x, SHELF_Y, sz[0], rz=rng.uniform(-10, 10)), "yellow", "blue")
    for i, x in enumerate((-4.6, -1.6, 1.6, 4.6)):
        lantern(g, gl, M(x, SHELF_Y, sz[1] + 1.55), 0.75, frame_cell=["iron", "gold", "iron", "teal"][i])
    for i, x in enumerate((-5.0, -3.0, -1.0, 1.0, 3.0, 5.0)):
        if i % 2:
            gift_box(g, M(x, SHELF_Y, sz[2], rz=rng.uniform(-15, 15)), 0.6, cell=["pink", "blue", "purple"][i % 3], ribbon="gold")
        else:
            pot_plant(g, M(x, SHELF_Y, sz[2]), 0.3, 0.42, pot="cream", seed=20 + i)
    # hanging lanterns along the front beam
    for x in (-4.0, 0.0, 4.0):
        g.add(cyl(0.03, 0.03, 0.6, 4, 0), M(x, FY, 8.55), "iron", "cyl")
        lantern(g, gl, M(x, FY, 8.6), 0.8, frame_cell="iron")
    # floor displays at the front corners
    pot_plant(g, M(-6.6, -4.8, 0), 0.75, 1.1, pot="terracotta", flowers="pink", seed=40)
    gift_box(g, M(6.5, -4.7, 0, rz=10), 1.1, cell="purple", ribbon="gold")
    gift_box(g, M(6.4, -4.7, 0.9, rz=-14), 0.8, cell="pink", ribbon="white")


def goods_fences(g, fr, gl, th):
    zt = COUNTER_TOP
    # mini sample panels on the counter
    picket_panel(g, M(-3.8, COUNTER_Y, zt), 2.2, 1.2, "white", 5)
    rail_fence(g, M(-0.6, COUNTER_Y, zt), 2.4, 1.1, "wood", "wood_dark")
    picket_panel(g, M(2.6, COUNTER_Y, zt), 2.0, 1.1, "sage", 5)
    g.add(cyl(0.3, 0.3, 0.45, 10, 0.03), M(4.8, COUNTER_Y - 0.2, zt), "white", "cyl")  # paint pots
    g.add(cyl(0.28, 0.28, 0.42, 10, 0.03), M(5.4, COUNTER_Y + 0.3, zt), "sage", "cyl")
    # timber on the shelves: stacked rails and post ends
    rng = random.Random(5)
    for i, z in enumerate(SHELVES[:2]):
        plank_stack(g, M(-2.8, SHELF_Y - 0.1, DECK + z + 0.09), 4.6, 4, rng, ["wood_light", "wood"][i])
        for k in range(3):
            g.add(cyl(0.22, 0.22, 3.6, 8, 0.03), M(2.6 + (k - 1) * 0.0, SHELF_Y - 0.25 + k * 0.0, DECK + z + 0.31 + k * 0.0, ry=90) @ M(0, (k - 1) * 0.46, -1.8), "wood", "cyl", top="wood_light")
    picket_panel(g, M(-2.5, SHELF_Y, DECK + SHELVES[2] + 0.09), 3.4, 1.2, "white", 7)
    picket_panel(g, M(2.5, SHELF_Y, DECK + SHELVES[2] + 0.09), 3.4, 1.2, "green_paint", 7)
    # full-size samples at the front corners + a bundle of posts
    picket_panel(g, M(-6.4, -4.9, 0, rz=-12), 2.6, 2.4, "white", 6)
    rail_fence(g, M(6.3, -4.9, 0, rz=10), 2.8, 2.2)
    for k, (dy, dz) in enumerate(((-0.25, 0.25), (0.25, 0.25), (0.0, 0.68))):
        g.add(cyl(0.25, 0.25, 3.0, 8, 0.04), M(-7.3, 0.8 + dy, dz, rx=90) @ M(0, 0, -1.5), "wood", "cyl", top="wood_light")


def well(g, wa, T):
    g.add(lathe([(1.2, 0), (1.25, 1.1), (1.1, 1.25), (0.85, 1.2), (0.85, 0.3)], 12, True, False), T, "stone_blocks", "cyl", u_repeat=4)
    wa.add(cyl(0.86, 0.86, 0.05, 12, 0), T @ M(0, 0, 0.8), "water", "xy")
    for sx in (-1, 1):
        g.add(box(0.22, 0.22, 2.9, 0.03), T @ M(sx * 1.05, 0, 1.45), "wood")
    g.add(cyl(0.08, 0.08, 2.3, 6, 0), T @ M(-1.15, 0, 2.2, ry=90), "wood_dark", "cyl")
    for sx in (-1, 1):
        g.add(box(1.0, 1.9, 0.1, 0.03), T @ M(sx * 0.42, 0, 3.1, ry=sx * 38), "red", "box", top="red")
    g.add(cyl(0.02, 0.02, 0.9, 4, 0), T @ M(0, 0, 1.4), "cream", "cyl")
    bucket(g, T @ M(0, 0, 0.9), 0.25, 0.45)


def goods_water(g, fr, gl, th, wa):
    zt = COUNTER_TOP
    bucket(g, M(-4.6, COUNTER_Y, zt), 0.45, 0.75, "wood", "iron", wa)
    watering_can(g, M(-2.6, COUNTER_Y, zt, rz=-20), 0.4, 0.75, "green_paint", "gold")
    bucket(g, M(-0.5, COUNTER_Y, zt), 0.42, 0.7, "silver", "charcoal", wa)
    watering_can(g, M(1.6, COUNTER_Y, zt, rz=200), 0.38, 0.7, "blue", "white")
    trough(g, M(4.4, COUNTER_Y, zt), 2.4, 0.9, 0.65, wa)
    sz = [DECK + z + 0.09 for z in SHELVES]
    for i, x in enumerate((-5.0, -2.5, 0.0, 2.5, 5.0)):
        if i % 2:
            watering_can(g, M(x, SHELF_Y, sz[0], rz=180 + 20 * i), 0.36, 0.65, ["teal", "yellow", "red"][i % 3], "gold")
        else:
            bucket(g, M(x, SHELF_Y, sz[0]), 0.38, 0.65, ["wood", "silver", "blue"][i % 3], "iron")
    for i, x in enumerate((-5.0, -3.0, -1.0, 1.0, 3.0, 5.0)):
        bucket(g, M(x, SHELF_Y, sz[1]), 0.34, 0.6, ["silver", "wood"][i % 2], "iron")
    barrel(g, M(-4.5, SHELF_Y, sz[2]), 0.55, 1.2, "wood", "iron")
    barrel(g, M(-3.0, SHELF_Y, sz[2]), 0.55, 1.2, "blue", "iron")
    trough(g, M(1.5, SHELF_Y, sz[2]), 3.0, 0.9, 0.6)
    # floor: barrels and a little wishing well at the front corners
    barrel(g, M(-6.6, -4.7, 0), 0.75, 1.9, "wood", "iron")
    barrel(g, M(-5.3, -5.0, 0), 0.6, 1.5, "blue", "iron", lid=True)
    well(g, wa, M(6.3, -5.0, 0, rz=10, s=0.85))


def goods_food(g, fr, gl, th):
    zt = COUNTER_TOP
    rng = random.Random(44)
    crate(g, M(-4.4, COUNTER_Y, zt, rz=4), 1.8, 1.3, 0.8)
    produce_fill(g, M(-4.4, COUNTER_Y, zt + 0.5, rz=4), 1.6, 1.1, 0.0, "apple", rng)
    crate(g, M(-2.2, COUNTER_Y, zt, rz=-3), 1.8, 1.3, 0.8, cell="wood")
    produce_fill(g, M(-2.2, COUNTER_Y, zt + 0.5, rz=-3), 1.6, 1.1, 0.0, "carrot", rng)
    sack(g, M(0.2, COUNTER_Y, zt), 1.2, 1.0, seed=51, open_top="hay")
    crate(g, M(2.4, COUNTER_Y, zt, rz=6), 1.8, 1.3, 0.8)
    produce_fill(g, M(2.4, COUNTER_Y, zt + 0.5, rz=6), 1.6, 1.1, 0.0, "orange", rng)
    g.add(sphere(0.55, 8, 5, 1, 1, 0.75), M(4.6, COUNTER_Y, zt + 0.42), "pumpkin", "cyl")
    g.add(cyl(0.06, 0.04, 0.3, 5, 0), M(4.6, COUNTER_Y, zt + 0.78), "leaf_dark", "cyl")
    sz = [DECK + z + 0.09 for z in SHELVES]
    for i, x in enumerate((-4.8, -2.4, 0.0, 2.4, 4.8)):
        sack(g, M(x, SHELF_Y, sz[0], rz=rng.uniform(-20, 20)), 1.1, 1.3, cell=["burlap", "cream"][i % 2], tie=["wood_dark", "red"][i % 2], seed=60 + i,
             open_top=[None, None, "hay"][i % 3])
    for i, x in enumerate((-4.5, -1.5, 1.5, 4.5)):
        hay_bale(g, M(x, SHELF_Y, sz[1], rz=rng.uniform(-6, 6)), 2.0, 0.85, 0.8)
    for i, x in enumerate((-5.0, -3.0, -1.0, 1.0, 3.0, 5.0)):
        g.add(sphere(0.45, 8, 5, 1, 1, 0.72), M(x, SHELF_Y, sz[2] + 0.32), ["pumpkin", "apple_green", "pumpkin"][i % 3], "cyl")
        g.add(cyl(0.05, 0.03, 0.22, 5, 0), M(x, SHELF_Y, sz[2] + 0.6), "leaf_dark", "cyl")
    # floor: hay stack and grain sacks at the front corners
    hay_bale(g, M(6.3, -4.8, 0, rz=90), 2.0, 1.1, 1.0)
    hay_bale(g, M(5.9, -4.8, 1.0, rz=80), 2.0, 1.1, 1.0)
    sack(g, M(-6.5, -4.9, 0, rz=15), 1.4, 1.4, seed=71, open_top="hay")
    sack(g, M(-5.3, -5.1, 0, rz=-25), 1.2, 1.4, cell="cream", tie="red", seed=72)
    sack(g, M(-6.9, -3.9 - 0.2, 0, rz=40), 1.2, 1.5, seed=73)


def goods_builder(g, fr, gl, th):
    zt = COUNTER_TOP
    brick_pallet(g, M(-4.3, COUNTER_Y, zt), 1.6, 1.1, 0.6)
    slab_stack(g, M(-1.8, COUNTER_Y, zt), 1.4, 3)
    hammer(g, M(0.3, COUNTER_Y - 0.2, zt + 0.08, ry=90, rz=20) @ M(0, 0, -0.6), 1.2)
    g.add(box(1.2, 0.8, 0.5, 0.05), M(2.0, COUNTER_Y, zt + 0.25), "red")  # toolbox
    g.add(tube([(1.6, COUNTER_Y, zt + 0.5), (1.6, COUNTER_Y, zt + 0.8), (2.4, COUNTER_Y, zt + 0.8), (2.4, COUNTER_Y, zt + 0.5)], 0.05, 4), M(), "charcoal", "cyl")
    g.add(cyl(0.35, 0.35, 0.5, 10, 0.03), M(4.2, COUNTER_Y, zt), "silver", "cyl")  # paint tins
    g.add(cyl(0.3, 0.3, 0.45, 10, 0.03), M(4.9, COUNTER_Y + 0.25, zt), "orange", "cyl")
    sz = [DECK + z + 0.09 for z in SHELVES]
    brick_pallet(g, M(-4.0, SHELF_Y, sz[0]), 2.0, 0.8, 0.8)
    slab_stack(g, M(-0.8, SHELF_Y, sz[0]), 1.2, 3, "stone_dark")
    brick_pallet(g, M(2.5, SHELF_Y, sz[0]), 2.0, 0.8, 0.7)
    plank_stack(g, M(-2.5, SHELF_Y - 0.1, sz[1]), 4.0, 3, random.Random(2), "wood_light")
    for i, x in enumerate((1.5, 3.2, 4.8)):
        g.add(cyl(0.3, 0.3, 0.5, 10, 0.03), M(x, SHELF_Y, sz[1]), ["yellow", "teal", "white"][i], "cyl")
    for i, x in enumerate((-4.6, -1.6, 1.4, 4.4)):  # top shelf: bricks, slabs, tins
        if i % 2:
            slab_stack(g, M(x, SHELF_Y, sz[2]), 1.1, 3, ["stone", "stone_dark"][i // 2])
        else:
            brick_pallet(g, M(x, SHELF_Y, sz[2]), 1.6, 0.8, 0.6)
    # tools leaning against the counter front corners
    shovel(g, M(4.9, -4.15, 0, rx=12, rz=8), 3.0)
    pickaxe(g, M(5.5, -4.15, 0, rx=12, rz=-10), 2.6)
    shovel(g, M(-4.6, -4.15, 0, rx=14, rz=-6), 2.8)
    # floor: brick pallet, plank pile, slabs
    brick_pallet(g, M(-6.4, -4.8, 0), 1.6, 1.3, 1.0)
    plank_stack(g, M(6.2, -4.7, 0, rz=88), 3.0, 5, random.Random(7))
    slab_stack(g, M(-5.0, -5.2, 0), 1.2, 4)


STALL_THEMES = {
    "Stall_Decor": dict(stripe="stripe_pink", paint="pink", trim="cream", roof="gable", goods=goods_decor),
    "Stall_Fences": dict(stripe="stripe_green", paint="sage", trim="cream", roof="shed", goods=goods_fences),
    "Stall_Water": dict(stripe="stripe_blue", paint="blue", trim="white", roof="shed", goods=goods_water),
    "Stall_Food": dict(stripe="stripe_gold", paint="yellow", trim="cream", roof="gable", goods=goods_food),
    "Stall_Builder": dict(stripe="stripe_rust", paint="orange", trim="cream", roof="shed", goods=goods_builder),
}


def make_stall(name):
    th = STALL_THEMES[name]
    fr, aw, sg, g, gl, wa = Acc(), Acc(), Acc(), Acc(), Acc(), Acc()
    stall_frame(fr, th)
    if th["roof"] == "shed":
        zfront, _ = awning_shed(aw, fr, th)
        stall_sign(sg, fr, zfront + 0.35, AW_FRONT + 0.15)
    else:
        ze, _ = awning_gable(aw, fr, th)
        stall_sign(sg, fr, ze + 0.25, AW_FRONT - 0.3, w=8.4)
    if name == "Stall_Water":
        th["goods"](g, fr, gl, th, wa)
    else:
        th["goods"](g, fr, gl, th)
    objs = [fr.build("Frame", mat()), aw.build("Awning", mat()), sg.build("Sign", mat()), g.build("Goods", mat())]
    if not gl.empty():
        objs.append(gl.build("Glass", mat("glow")))
    if not wa.empty():
        objs.append(wa.build("Water", mat("water_l")))
    return objs


for _n in STALL_THEMES:
    STALLS[_n] = (lambda n: (lambda: make_stall(n)))(_n)


# ===========================================================================
# SHOPKEEPERS: chunky box-modelled villagers (Catmull-Clark cages), face -Y
# ===========================================================================

def floor_clamp(bm, z=0.0):
    for v in bm.verts:
        if v.co.z < z:
            v.co.z = z
    return bm


def front_sheet(a, rings, span, cell, n=6, **opt):
    """Cloth panel hugging the front of the body. rings: [(z, rx, ry, cy)], span: half angle (deg)."""
    rows = []
    for (z, rx, ry, cy) in rings:
        row = []
        for i in range(n + 1):
            ang = math.radians(-90 - span + 2 * span * i / n)
            row.append((math.cos(ang) * rx, cy + math.sin(ang) * ry, z))
        rows.append(row)
    a.add(sheet(rows, True), M(), cell, "xz", back_ny=2, **opt)


def strap(a, pts, cell, w=0.16, t=0.05):
    a.add(tube(pts, (w, t), 4, hint=Vector((1, 0, 0))), M(), cell, "cyl")


ARMS = {
    "down": [(0.82, 0.0, 3.2), (1.06, -0.04, 2.5), (1.02, -0.18, 1.92)],
    "clasp": [(0.82, 0.0, 3.2), (1.02, -0.3, 2.55), (0.3, -0.82, 2.2)],
    "hip": [(0.82, 0.0, 3.2), (1.38, 0.12, 2.62), (0.98, -0.16, 2.02)],
    "wave": [(0.82, 0.0, 3.2), (1.42, -0.12, 3.62), (1.38, -0.28, 4.36)],
    "hold": [(0.82, 0.0, 3.2), (1.05, -0.2, 2.5), (0.85, -0.75, 2.4)],
}


def arm(a, side, pose, sleeve, skin, short=False):
    s = side
    pts = [Vector((p[0] * s, p[1], p[2])) for p in ARMS[pose]]
    if short:
        mid = pts[0].lerp(pts[1], 0.75)
        a.add(limb([pts[0] + Vector((-0.2 * s, 0, 0.0)), pts[0], mid], [0.26, 0.27, 0.25], 6, 1), M(), sleeve, "cyl")
        a.add(limb([pts[0].lerp(pts[1], 0.6), pts[1], pts[2]], [0.16, 0.16, 0.15], 6, 1), M(), skin, "cyl")
    else:
        a.add(limb([pts[0] + Vector((-0.2 * s, 0, 0.0)), pts[0], pts[1], pts[2] + (pts[2] - pts[1]).normalized() * 0.08],
                   [0.24, 0.25, 0.22, 0.21], 6, 1), M(), sleeve, "cyl")
    d = (pts[2] - pts[1]).normalized()
    h0 = pts[2] + d * 0.05
    a.add(limb([h0, h0 + d * 0.38], [(0.17, 0.13), (0.15, 0.11)], 6, 1), M(), skin, "cyl")
    thumb = h0 + d * 0.12 + Vector((-s * 0.12, -0.08, 0))
    a.add(limb([h0 + d * 0.05, thumb], [0.07, 0.06], 5, 1), M(), skin, "cyl")


def head(hd, face, skin):
    rings = [(0, 0.0, 3.48, 0.5, 0.45), (0, -0.02, 3.66, 0.84, 0.76), (0, -0.02, 4.05, 0.97, 0.88),
             (0, 0.0, 4.55, 0.94, 0.86), (0, 0.02, 4.96, 0.7, 0.66), (0, 0.02, 5.13, 0.3, 0.28)]
    hd.add(cage(rings, 8, 2), M(), face, "xz", back=skin, back_ny=0.3)
    hd.add(cage([(0, 0, 0, 0.1, 0.08), (0, -0.06, 0.08, 0.12, 0.1), (0, -0.04, 0.2, 0.07, 0.06)], 6, 1),
           M(0, -0.8, 3.98), skin, "cyl")
    for sx in (-1, 1):
        hd.add(cage([(0, 0, 0, 0.07, 0.12), (0, 0, 0.18, 0.1, 0.16), (0, 0, 0.36, 0.06, 0.1)], 6, 1),
               M(sx * 0.88, 0.06, 4.04, ry=sx * 15), skin, "cyl")


def hair_cap(hd, cell, back_len=3.85, fringe=True, volume=1.0):
    v = volume
    rings = [(0, 0.26, back_len, 0.8 * v, 0.64 * v), (0, 0.14, 4.3, 1.0 * v, 0.88 * v), (0, 0.06, 4.78, 0.99 * v, 0.92 * v),
             (0, 0.04, 5.1, 0.74 * v, 0.7 * v), (0, 0.04, 5.24, 0.3, 0.28)]
    hd.add(cage(rings, 10, 1), M(), cell, "cyl")
    if fringe:
        for k, x in enumerate((-0.48, -0.16, 0.16, 0.48)):
            hd.add(cage([(0, 0, 0, 0.2, 0.1), (0, 0, 0.18, 0.24, 0.13), (0, 0.04, 0.34, 0.16, 0.1)], 6, 1),
                   M(x, -0.72 + abs(x) * 0.18, 4.52 + abs(x) * 0.12, rx=-20, ry=x * 30), cell, "cyl")


def body_base(b, o):
    """Shoes, legs, hips/pants, torso, belt. o = outfit dict."""
    for sx in (-1, 1):
        x = sx * 0.4
        b.add(floor_clamp(limb([(x, 0.26, 0.18), (x, -0.14, 0.2), (x, -0.55, 0.16)], [(0.28, 0.22), (0.31, 0.23), (0.27, 0.18)], 6, 1)),
              M(), o["shoes"], "cyl")
        if o.get("boots"):
            b.add(limb([(x, 0.02, 0.2), (x, 0.0, 1.05)], [0.3, 0.32], 6, 1), M(), o["boots"], "cyl")
        b.add(limb([(x, 0.0, 0.32), (x, 0.0, 1.0), (x * 1.05, 0.0, 1.8)], [0.3, 0.31, 0.35], 6, 1), M(), o["legs"], "cyl")
    if o.get("skirt"):
        b.add(cage([(0, 0.02, 0.9, 1.1, 0.98), (0, 0.02, 1.05, 1.12, 1.0), (0, 0, 1.6, 0.95, 0.78), (0, 0, 2.25, 0.8, 0.62)], 10, 1, caps=True),
              M(), o["skirt"], "cyl")
    else:
        b.add(cage([(0, 0, 1.35, 0.82, 0.6), (0, 0, 1.55, 0.92, 0.7), (0, 0, 2.05, 0.9, 0.68), (0, 0, 2.3, 0.84, 0.64)], 8, 1),
              M(), o["legs"], "cyl")
    torso = [(0, 0, 1.75, 0.8, 0.6), (0, 0, 2.2, 0.86, 0.64), (0, 0, 2.9, 0.94, 0.7), (0, 0, 3.34, 0.86, 0.62), (0, 0, 3.56, 0.44, 0.38)]
    b.add(cage(torso, 10, 1), M(), o["shirt"], "cyl", **o.get("shirt_opt", {}))
    b.add(cyl(0.48, 0.42, 0.22, 10, 0.03), M(0, 0, 3.38), o.get("collar", o["shirt"]), "cyl")
    if o.get("belt"):
        b.add(lathe([(0.8, 2.1), (0.82, 2.18), (0.82, 2.32), (0.8, 2.4)], 12, False, False, 1.0, 0.76), M(), o["belt"], "cyl")


def bib_overalls(b, cell, strap_cell=None):
    strap_cell = strap_cell or cell
    front_sheet(b, [(2.15, 0.84, 0.66, 0.0), (2.6, 0.84, 0.68, 0.0), (3.0, 0.82, 0.7, 0.0)], 34, cell, 4)
    for sx in (-1, 1):
        strap(b, [(sx * 0.42, -0.66, 2.95), (sx * 0.5, -0.5, 3.36), (sx * 0.52, 0.0, 3.5), (sx * 0.48, 0.55, 3.2), (sx * 0.4, 0.62, 2.3)],
              strap_cell, 0.09, 0.04)
        b.add(cyl(0.07, 0.07, 0.05, 6, 0), M(sx * 0.42, -0.69, 2.92, rx=90), "gold", "cyl")


def npc_rosie():
    b, h = Acc(), Acc()
    o = dict(shoes="red", legs="cream", skirt="pink", shirt="rose", collar="white")
    body_base(b, o)
    front_sheet(b, [(1.02, 1.1, 1.0, 0.0), (1.6, 0.97, 0.8, 0.0), (2.2, 0.83, 0.65, 0.0)], 48, "cream", 6)  # apron
    front_sheet(b, [(2.2, 0.83, 0.65, 0.0), (2.7, 0.88, 0.68, 0.0), (3.05, 0.86, 0.68, 0.0)], 28, "cream", 4)  # bib
    b.add(lathe([(0.82, 2.12), (0.86, 2.2), (0.86, 2.3), (0.82, 2.36)], 12, False, False, 1.0, 0.78), M(), "cream", "cyl")
    for sx in (-1, 1):
        b.add(cage([(0, 0, 0, 0.14, 0.06), (0, 0, 0.2, 0.18, 0.07), (0, 0, 0.4, 0.1, 0.05)], 6, 1), M(sx * 0.12, 0.72, 1.8, ry=sx * 30), "cream", "cyl")
    arm(b, -1, "clasp", "rose", "skin_a", short=True)
    arm(b, 1, "clasp", "rose", "skin_a", short=True)
    head(h, "face_rosie", "skin_a")
    hair_cap(h, "hair_ginger", 3.6)
    for sx in (-1, 1):  # two plaits
        h.add(limb([(sx * 0.72, 0.18, 4.0), (sx * 0.86, 0.1, 3.5), (sx * 0.84, -0.05, 3.0)], [0.2, 0.17, 0.12], 6, 1), M(), "hair_ginger", "cyl")
        h.add(cyl(0.13, 0.13, 0.08, 6, 0.02), M(sx * 0.85, -0.02, 3.12), "pink", "cyl")
    # sun hat: wide pink brim, cream ribbon, flower
    hat = M(0, 0.05, 4.9, rx=-8) @ M(0, 0, -4.9)  # tilted back about the head
    h.add(lathe([(1.7, 4.82), (1.67, 4.92), (1.0, 5.05), (0.99, 5.24), (0.96, 5.5), (0.72, 5.68), (0, 5.72)], 12, True, False), hat, "pink", "cyl")
    h.add(lathe([(1.0, 5.05), (0.99, 5.25), (0.98, 5.27)], 12, False, False, 1.03, 1.03), hat, "cream", "cyl")
    flower_head(h, hat @ M(-0.88, -0.45, 5.2, ry=-70), 0.3, 5, "white", "yellow")
    flower_head(h, hat @ M(-0.98, -0.05, 5.26, ry=-80), 0.24, 5, "yellow", "orange")
    return [b.build("Body", mat()), h.build("Head", mat())]


def npc_fenwick():
    b, h = Acc(), Acc()
    o = dict(shoes="shoe", legs="brown_cloth", shirt="sage", belt="wood_dark")
    body_base(b, o)
    for sx in (-1, 1):  # suspenders
        strap(b, [(sx * 0.4, -0.7, 2.3), (sx * 0.44, -0.72, 2.9), (sx * 0.5, -0.52, 3.38), (sx * 0.5, 0.0, 3.52),
                  (sx * 0.44, 0.58, 3.2), (sx * 0.3, 0.68, 2.3)], "brown_cloth", 0.08, 0.04)
    arm(b, -1, "hip", "sage", "skin_b")
    arm(b, 1, "hip", "sage", "skin_b")
    # leather work apron hanging from the belt (tool pocket)
    front_sheet(b, [(1.2, 0.95, 0.8, 0.0), (1.7, 0.94, 0.76, 0.0), (2.2, 0.86, 0.68, 0.0)], 30, "shoe", 4)
    head(h, "face_fenwick", "skin_b")
    hair_cap(h, "hair_grey", 3.9, fringe=False)
    h.add(cage([(0, 0, 0, 0.34, 0.1), (0, -0.02, 0.1, 0.4, 0.12), (0, 0, 0.18, 0.2, 0.08)], 8, 1), M(0, -0.8, 3.86), "hair_grey", "cyl")  # moustache
    for sx in (-1, 1):
        h.add(cage([(0, 0, 0, 0.12, 0.08), (0, 0, 0.15, 0.14, 0.1), (0, 0, 0.26, 0.08, 0.06)], 6, 1), M(sx * 0.3, -0.84, 3.84, ry=sx * 70), "hair_grey", "cyl")
    # flat cap
    h.add(cage([(0, 0.06, 4.68, 1.0, 0.95), (0, 0.0, 4.95, 1.08, 1.02), (0, 0.04, 5.18, 0.86, 0.82), (0, 0.05, 5.28, 0.3, 0.3)], 8, 1),
          M(), "green_paint", "cyl")
    h.add(cage([(0, 0, 0, 0.6, 0.32), (0, -0.02, 0.06, 0.64, 0.36), (0, 0, 0.1, 0.56, 0.3)], 8, 1), M(0, -0.88, 4.7, rx=-12), "green_paint", "cyl")
    h.add(cyl(0.1, 0.08, 0.08, 6, 0.02), M(0, 0.04, 5.27), "green_paint", "cyl")
    return [b.build("Body", mat()), h.build("Head", mat())]


def npc_marina():
    b, h = Acc(), Acc()
    o = dict(shoes="yellow", boots="yellow", legs="navy", shirt="stripe_blue", shirt_opt=dict(rot=True), collar="white", belt="navy")
    body_base(b, o)
    bib_overalls(b, "navy")
    arm(b, -1, "down", "stripe_blue", "skin_c")
    arm(b, 1, "hold", "stripe_blue", "skin_c")
    bucket(b, M(0.92, -0.92, 1.38), 0.32, 0.55, "silver", "charcoal")
    head(h, "face_marina", "skin_c")
    hair_cap(h, "hair_dark", 3.7)
    h.add(limb([(0, 0.6, 4.4), (0, 0.85, 4.0), (0, 0.85, 3.4)], [0.24, 0.22, 0.12], 6, 1), M(), "hair_dark", "cyl")  # ponytail
    h.add(cyl(0.16, 0.16, 0.1, 6, 0.02), M(0, 0.72, 4.2, rx=-30), "white", "cyl")
    # bucket hat
    h.add(lathe([(1.32, 4.6), (1.28, 4.68), (1.0, 4.88), (0.97, 5.06), (0.95, 5.32), (0.66, 5.46), (0, 5.5)], 14, True, False), M(0, 0.04, 0), "blue", "cyl")
    h.add(lathe([(1.0, 4.86), (1.0, 5.04), (0.985, 5.06)], 14, False, False, 1.03, 1.03), M(0, 0.04, 0), "white", "cyl")
    return [b.build("Body", mat()), h.build("Head", mat())]


def npc_barley():
    b, h = Acc(), Acc()
    o = dict(shoes="shoe", legs="denim", shirt="yellow", belt="denim")
    body_base(b, o)
    bib_overalls(b, "denim")
    b.add(prism([(-0.4, 0), (0.4, 0), (0, -0.45)], 0.05, 0.01), M(0, -0.62, 3.45, rx=-25), "red", "xz")  # neckerchief
    arm(b, -1, "hip", "yellow", "skin_d")
    arm(b, 1, "wave", "yellow", "skin_d")
    head(h, "face_barley", "skin_d")
    hair_cap(h, "hair_ginger", 3.9)
    # straw farmer hat with a red band
    hat = M(0, 0.02, 4.9, rx=-6, ry=4) @ M(0, 0, -4.9)
    h.add(lathe([(1.55, 4.74), (1.52, 4.84), (1.0, 4.96), (0.98, 5.18), (0.94, 5.62), (0.62, 5.76), (0, 5.7)], 12, True, False), hat, "straw", "cyl")
    h.add(lathe([(0.99, 4.96), (0.97, 5.18), (0.96, 5.2)], 12, False, False, 1.03, 1.03), hat, "red", "cyl")
    h.add(limb([(0.8, -0.95, 4.86), (1.1, -1.4, 5.1)], [0.03, 0.02], 4, 0), hat, "hay", "cyl")  # straw stalk
    return [b.build("Body", mat()), h.build("Head", mat())]


def npc_mason():
    b, h = Acc(), Acc()
    o = dict(shoes="shoe", boots="wood_dark", legs="charcoal", shirt="orange", belt="wood_dark")
    body_base(b, o)
    for sx in (-1, 1):  # reflective work vest stripes
        strap(b, [(sx * 0.46, -0.66, 2.3), (sx * 0.48, -0.74, 2.9), (sx * 0.5, -0.52, 3.38), (sx * 0.5, 0.0, 3.52),
                  (sx * 0.46, 0.6, 3.2), (sx * 0.4, 0.68, 2.3)], "yellow", 0.12, 0.04)
    for sx in (-1, 1):  # tool pouches
        b.add(box(0.36, 0.22, 0.42, 0.06), M(sx * 0.62, -0.58, 2.0, rz=sx * 30), "wood_light")
    hammer(b, M(-0.9, -0.2, 1.3, ry=8), 0.95)
    arm(b, -1, "down", "orange", "skin_e")
    arm(b, 1, "hip", "orange", "skin_e")
    head(h, "face_mason", "skin_e")
    hair_cap(h, "hair_dark", 3.85, fringe=False)
    # short beard around the jaw (mouth stays visible)
    h.add(cage([(0, -0.1, 3.42, 0.5, 0.5), (0, -0.14, 3.62, 0.86, 0.74), (0, -0.08, 3.9, 0.92, 0.78), (0, 0.0, 4.02, 0.84, 0.74)], 8, 1),
          M(), "hair_dark", "cyl")
    # hard hat
    h.add(cage([(0, 0.03, 4.72, 1.0, 0.95), (0, 0.03, 5.05, 0.98, 0.94), (0, 0.03, 5.32, 0.7, 0.68), (0, 0.03, 5.42, 0.24, 0.24)], 8, 1),
          M(), "yellow", "cyl")
    h.add(lathe([(1.2, 4.68), (1.22, 4.74), (1.0, 4.82), (0.98, 4.76)], 14, False, False), M(0, -0.05, 0, rx=-4), "yellow", "cyl")
    h.add(box(0.3, 1.6, 0.16, 0.06, 2), M(0, 0.03, 5.36), "yellow")
    return [b.build("Body", mat()), h.build("Head", mat())]


NPCS.update({"NPC_Decor": npc_rosie, "NPC_Fences": npc_fenwick, "NPC_Water": npc_marina,
             "NPC_Food": npc_barley, "NPC_Builder": npc_mason})


# ===========================================================================
# PIPELINE: grounding, export, verification, previews
# ===========================================================================

def ground_and_centre(objs, centre_xy=True):
    """Bottom to z = 0. Props are centred on their bounds; stalls and NPCs keep their
    designed origin (stall: between the four posts; NPC: between the feet)."""
    xs, ys, zs = [], [], []
    for o in objs:
        for v in o.data.vertices:
            xs.append(v.co.x)
            ys.append(v.co.y)
            zs.append(v.co.z)
    off = Vector(((min(xs) + max(xs)) / 2 if centre_xy else 0.0, (min(ys) + max(ys)) / 2 if centre_xy else 0.0, min(zs)))
    for o in objs:
        o.data.transform(Matrix.Translation(-off))
        o.data.update()
    return objs


def registry():
    reg = {}
    for n, fn in PROPS.items():
        reg[n] = ("Props", fn)
    for n, fn in STALLS.items():
        reg[n] = ("Stalls", fn)
    for n, fn in NPCS.items():
        reg[n] = ("NPCs", fn)
    return reg


def glb_path(name):
    return os.path.join(ROOT, registry()[name][0], name + ".glb")


def build_and_export(name):
    folder, fn = registry()[name]
    clear_scene()
    reset_mats()
    objs = fn()
    if len(objs) == 1:
        objs[0].name = name
    ground_and_centre(objs, centre_xy=(folder == "Props"))
    path = export_asset(name, objs, os.path.join(ROOT, folder))
    print("exported", path, [(o.name, tri_count(o)) for o in objs])


def verify(names):
    rows = []
    for name in names:
        path = glb_path(name)
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=path)
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        parts = []
        total = 0
        for o in meshes:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
            mats = [m for m in o.data.materials if m]
            t = tri_count(o)
            total += t
            imgs = []
            for m in mats:
                for nd in m.node_tree.nodes:
                    if nd.type == "TEX_IMAGE" and nd.image:
                        imgs.append("%dpx" % nd.image.size[0])
            parts.append("%s %d (%d mat %s)" % (o.name, t, len(mats), ",".join(imgs) or "NO TEX"))
        size = hi - lo
        rows.append((name, size, lo, hi, total, os.path.getsize(path), parts))
    print()
    print("%-20s %-24s %-7s %-14s %-6s %-6s %s" % ("asset", "W x D x H (studs)", "minZ", "centre XY", "tris", "KB", "parts"))
    for name, size, lo, hi, total, fsize, parts in rows:
        print("%-20s %6.2f x %5.2f x %5.2f  %+6.3f  (%+5.2f,%+5.2f)  %6d %5.0f  %s" % (
            name, size.x, size.y, size.z, lo.z, (lo.x + hi.x) / 2, (lo.y + hi.y) / 2, total, fsize / 1024, "; ".join(parts)))
    return rows


def setup_preview_scene(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.filter_size = 1.6
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    world = bpy.data.worlds.new("Sky")
    try:
        world.use_nodes = True
    except Exception:
        pass
    nt = world.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (0.8, 0.88, 0.98, 1)
    ramp.color_ramp.elements[1].position = 0.58
    ramp.color_ramp.elements[1].color = (0.36, 0.58, 0.92, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.1
    sc.world = world
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(12)
    sun_d.color = (1.0, 0.95, 0.86)
    sun = bpy.data.objects.new("Sun", sun_d)
    sun.rotation_euler = (math.radians(45), 0, math.radians(-35))
    sc.collection.objects.link(sun)
    me = bpy.data.meshes.new("Ground")
    S = 300
    me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new()
    for i, uv in enumerate([(0, 0), (S / 20, 0), (S / 20, S / 20), (0, S / 20)]):
        uvl.data[i].uv = uv
    g = bpy.data.objects.new("Ground", me)
    sc.collection.objects.link(g)
    g.data.materials.append(tex_material("plaza", os.path.join(TEX, "market_preview_plaza.png"), rough=1.0))


def marker(x, y=0.0):
    """5-stud figure-height reference post (red/white)."""
    for i in range(5):
        bm = box(0.25, 0.25, 1.0, 0)
        me = bpy.data.meshes.new("mk")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("Marker", me)
        link_obj(o)
        o.location = (x, y, 0.5 + i)
        m = bpy.data.materials.new("mk%d" % (i % 2))
        m.diffuse_color = (0.8, 0.1, 0.1, 1) if i % 2 == 0 else (0.95, 0.95, 0.95, 1)
        try:
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = m.diffuse_color
        except Exception:
            pass
        me.materials.append(m)


def import_at(name, x, y=0.0, yaw=0.0, z=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path(name))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.location.x += x
            o.location.y += y
            o.location.z += z
            o.rotation_euler.z += math.radians(yaw)
    return new


def render(path, cam_loc, target, lens):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def preview(kind, out=None):
    clear_scene()
    if kind == "props":
        setup_preview_scene((1600, 900), 24)
        row = [("Prop_Crate_A", -16.5), ("Prop_Crate_Stack", -12.5), ("Prop_Barrel", -8.8), ("Prop_Sack_Pile", -5.6),
               ("Prop_Basket_Produce", -2.4), ("Prop_Bench", 2.2), ("Prop_Planter", 8.0), ("Prop_Cart", 14.5)]
        for n, x in row:
            import_at(n, x, 0)
        import_at("Market_Fountain_Ranch", -10, 14)
        import_at("Prop_Market_Sign", 6, 15)
        import_at("Prop_NoticeBoard", 16.5, 9)
        import_at("Prop_Bunting_Pole", -21, 10)
        marker(-19.5, -1)
        render(out or os.path.join(PREV, "props_lineup.png"), (0, -33, 12), (0, 6, 3.8), 30)
    elif kind == "stalls":
        setup_preview_scene((1800, 560), 24)
        xs = [-36, -18, 0, 18, 36]
        for n, x in zip(["Stall_Decor", "Stall_Fences", "Stall_Water", "Stall_Food", "Stall_Builder"], xs):
            import_at(n, x)
            if n.replace("Stall", "NPC") in NPCS and os.path.exists(glb_path(n.replace("Stall", "NPC"))):
                import_at(n.replace("Stall", "NPC"), x, -0.9, z=DECK)
        marker(-45.5, -4)
        render(out or os.path.join(PREV, "stalls_lineup.png"), (0, -76, 11), (0, 0, 5.8), 31)
    elif kind == "npcs":
        setup_preview_scene((1500, 640), 32)
        for n, x in zip(["NPC_Decor", "NPC_Fences", "NPC_Water", "NPC_Food", "NPC_Builder"], [-8.4, -4.2, 0, 4.2, 8.4]):
            import_at(n, x)
        marker(-11.2, 0.6)
        render(out or os.path.join(PREV, "npcs_lineup.png"), (0, -25, 4.6), (0, 0, 2.8), 45)
    elif kind.startswith("one:"):
        n = kind[4:]
        setup_preview_scene((900, 700), 16)
        new = import_at(n, 0)
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o in new:
            if o.type == "MESH":
                for v in o.data.vertices:
                    w = o.matrix_world @ v.co
                    lo = Vector(map(min, lo, w))
                    hi = Vector(map(max, hi, w))
        size = max((hi - lo).x, (hi - lo).z, 2)
        c = (lo + hi) / 2
        render(out or "/tmp/mk_%s.png" % n, (c.x + size * 0.9, c.y - size * 1.9, c.z + size * 0.7), c, 40)


def main():
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
    names = [n for n in registry() if not only or n in only]
    if "--no-textures" not in args:
        subprocess.check_call([sys.executable, os.path.join(HERE, "market_textures.py")])
    if "--no-export" not in args:
        for n in names:
            build_and_export(n)
    if "--no-verify" not in args:
        verify(names)
    if "--no-preview" not in args:
        os.makedirs(PREV, exist_ok=True)
        kinds = ["props", "stalls", "npcs"]
        if "--previews" in args:
            kinds = args[args.index("--previews") + 1].split(",")
        for k in kinds:
            preview(k)


if __name__ == "__main__":
    main()
