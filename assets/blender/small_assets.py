"""Farmerville small assets: flowers, grass tufts, rocks and lamps (painterly stylized).

Run (Blender 5.x as a Python module):
    /tmp/bvenv/bin/python assets/blender/small_assets.py            # textures + export + verify + previews
    /tmp/bvenv/bin/python assets/blender/small_assets.py --only Rock_A,Lamp_Post_A --no-preview
Options: --no-textures (reuse painted PNGs), --no-export, --no-verify, --no-preview,
         --previews flowers,rocks,lamps

Conventions (Roblox import):
  1 Blender metre = 1 stud, origin at the bottom centre (ground contact at z = 0).
  glTF binary, Y-up, embedded textures, one material per mesh object.
  Mesh object names: flowers "Stems" + "Petals"; grass "Grass"; rocks "Rock";
  lamps "Post" + "Glass" (the game adds a warm PointLight to parts named *Glass*).
Painted textures come from small_textures.py (system python3 with Pillow); rocks and
lamps get a texture baked from a painterly procedural shader (brush strokes, lighter
sun-facing tops, edge highlights, moss caps) into assets/textures/small_*.png.
"""
import math
import os
import random
import subprocess
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh/mathutils)
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_names import name_single_mesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
TEX = os.path.join(ROOT, "textures")
PREV = os.path.join(ROOT, "previews")


def tex(name):
    return os.path.join(TEX, name)


# ---------------------------------------------------------------------------
# Scene / material helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(c, a=1.0):
    def f(x):
        x = x / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), a)


def load_image(path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def tex_material(name, image_path, alpha=False, rough=0.85, backface_cull=True, emission=None):
    """Principled BSDF with a Base Color texture (alpha linked for cards)."""
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = load_image(image_path)
    t.location = (-400, 200)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
    bsdf.inputs["Roughness"].default_value = rough
    for key in ("Specular IOR Level", "Specular"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.25
            break
    if emission is not None:
        nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission
    m.use_backface_culling = backface_cull
    return m


def link_obj(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


# ---------------------------------------------------------------------------
# Hand-built meshes (cards, petals, stems) with explicit UVs and normals
# ---------------------------------------------------------------------------

class MB:
    """Tiny mesh builder: faces carry their own UVs and (optionally) custom normals."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.uvs = []
        self.nrms = []

    def v(self, co):
        self.verts.append(Vector(co))
        return len(self.verts) - 1

    def face(self, pts, uvs, nrms=None):
        """pts: list of positions (new vertices each time)."""
        idx = [self.v(p) for p in pts]
        self.faces.append(idx)
        self.uvs.append(list(uvs))
        self.nrms.append(list(nrms) if nrms else None)

    def dface(self, pts, uvs, nrms=None):
        """Double-sided face (front + back copy with flipped winding).

        The two copies are pushed DFACE_GAP apart, each along its own winding
        normal, so the copy that faces the camera is always the nearer one:
        coincident copies z-fight (and, wherever the far copy wins, it is lit
        with the other side's normal: the dark/light patches seen in Studio)."""
        pts = [Vector(p) for p in pts]
        fn = newell_normal(pts)
        r = list(reversed(range(len(pts))))
        self.face([p + fn * DFACE_GAP for p in pts], uvs, nrms)
        self.face([pts[i] - fn * DFACE_GAP for i in r], [uvs[i] for i in r], [nrms[i] for i in r] if nrms else None)

    def grid(self, rows, uvrows, nrmrows=None, double=True):
        """rows: list of rows of points (same length). Builds quads between rows."""
        for j in range(len(rows) - 1):
            for i in range(len(rows[j]) - 1):
                p = [rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]
                u = [uvrows[j][i], uvrows[j][i + 1], uvrows[j + 1][i + 1], uvrows[j + 1][i]]
                n = None
                if nrmrows:
                    n = [nrmrows[j][i], nrmrows[j][i + 1], nrmrows[j + 1][i + 1], nrmrows[j + 1][i]]
                (self.dface if double else self.face)(p, u, n)

    def build(self, name, merge=True, foliage=False):
        """foliage=True: replace the authored normals with soft, mostly-up foliage
        normals (see foliage_normal), the same on both copies of every card."""
        if foliage:
            self.foliage_normals()
        else:
            self.face_safe_normals()
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        uvl = me.uv_layers.new(name="UVMap")
        li = 0
        loop_nrms = []
        has_n = any(n is not None for n in self.nrms)
        for fi, poly in enumerate(me.polygons):
            for k in range(poly.loop_total):
                uvl.data[poly.loop_start + k].uv = self.uvs[fi][k]
        me.update()
        for p in me.polygons:
            p.use_smooth = True
        if has_n:
            for fi, poly in enumerate(me.polygons):
                for k in range(poly.loop_total):
                    n = self.nrms[fi][k] if self.nrms[fi] else poly.normal
                    loop_nrms.append(Vector(n).normalized())
            me.normals_split_custom_set(loop_nrms)
        obj = bpy.data.objects.new(name, me)
        link_obj(obj)
        if merge:
            # Weld coincident vertices that share UVs (front faces of grids) without
            # touching custom normals: done by bmesh remove_doubles on a copy is
            # not normal-safe, so only weld when no custom normals are used.
            if not has_n:
                bm = bmesh.new()
                bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
                bm.to_mesh(me)
                bm.free()
        return obj


    def _centre(self):
        xs = [v.x for v in self.verts]
        ys = [v.y for v in self.verts]
        zs = [v.z for v in self.verts]
        c = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)))
        r = max(max(xs) - min(xs), max(ys) - min(ys)) / 2
        return c, max(r, 1e-3)

    def foliage_normals(self):
        c, r = self._centre()
        for fi, f in enumerate(self.faces):
            fn = newell_normal([self.verts[i] for i in f])
            self.nrms[fi] = [face_safe(foliage_normal(self.verts[i], c, r), fn) for i in f]

    def face_safe_normals(self):
        for fi, f in enumerate(self.faces):
            if self.nrms[fi]:
                fn = newell_normal([self.verts[i] for i in f])
                self.nrms[fi] = [face_safe(Vector(n).normalized(), fn) for n in self.nrms[fi]]


# Foliage normals (grass cards, petals). Roblox lights every card with its
# vertex normals; cards whose normals point sideways or at random flip between
# bright and dark as the camera moves. Instead every card gets the normal of a
# soft dome over the clump: mostly up, leaning a little outward at the rim, so
# the whole tuft lights as one soft volume from any side.
FOLIAGE_UP = 0.85
FOLIAGE_OUT = 0.3
# Every normal is kept at least this far on its own face's side (dot with the
# winding normal), never exactly edge-on: renderers that flip normals by face
# side (double-sided / back-face handling, LOD welding) can't flip them then.
# Copies only differ where this kicks in, and only by a few degrees.
FACE_SAFE_DOT = 0.15
# Half the distance between the front and back copy of a double-sided card.
DFACE_GAP = 0.008
UPV = Vector((0, 0, 1))


def newell_normal(pts):
    n = Vector((0, 0, 0))
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        n.x += (p.y - q.y) * (p.z + q.z)
        n.y += (p.z - q.z) * (p.x + q.x)
        n.z += (p.x - q.x) * (p.y + q.y)
    return n.normalized() if n.length > 1e-12 else UPV.copy()


def foliage_normal(p, centre, radius):
    d = Vector((p.x - centre.x, p.y - centre.y, 0))
    out = d / radius if d.length < radius else d.normalized()
    return (UPV * FOLIAGE_UP + out * FOLIAGE_OUT).normalized()


def face_safe(n, fn, min_dot=FACE_SAFE_DOT):
    """Smallest tilt of unit normal n toward face normal fn so that n.fn >= min_dot."""
    d = n.dot(fn)
    if d >= min_dot:
        return n
    if 1 - d * d < 1e-6:
        return fn.copy()
    t = -d + min_dot * math.sqrt((1 - d * d) / (1 - min_dot * min_dot))
    m = n + fn * t
    m = m.normalized() if m.length > 1e-6 else fn.copy()
    if m.z < 0 and n.z >= 0:
        # Don't let the tilt drop a foliage normal below the horizon when the
        # face still leans sideways enough (cards facing down-and-out): tilt
        # toward the face's horizontal direction instead, which keeps z >= 0.
        h = Vector((fn.x, fn.y, 0))
        if h.length > min_dot * 1.05:
            h.normalize()
            lo, hi = 0.0, 1000.0
            for _ in range(40):
                mid = (lo + hi) / 2
                if (n + h * mid).normalized().dot(fn) >= min_dot:
                    hi = mid
                else:
                    lo = mid
            return (n + h * hi).normalized()
    return m


def soft_normal(face_n, up=Vector((0, 0, 1)), k=0.65):
    return (Vector(face_n).normalized() * (1 - k) + up * k).normalized()


# --- foliage texture regions (small_foliage.png): u 0-0.5 stem, 0.5-1 leaf ---

def stem(mb, base, top, r0, r1, sides=4, segs=3, bend=Vector((0, 0, 0))):
    """Tapered stem along a quadratic curve; bend = sideways offset of the middle."""
    base, top = Vector(base), Vector(top)
    pts = []
    for j in range(segs + 1):
        t = j / segs
        p = base.lerp(top, t) + bend * (4 * t * (1 - t))
        pts.append(p)
    rows, uvr, nr = [], [], []
    for j, p in enumerate(pts):
        t = j / segs
        d = (pts[min(j + 1, segs)] - pts[max(j - 1, 0)]).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        r = r0 + (r1 - r0) * t
        row, uvrow, nrow = [], [], []
        for i in range(sides + 1):
            ang = 2 * math.pi * i / sides
            off = a * math.cos(ang) + b * math.sin(ang)
            row.append(p + off * r)
            uvrow.append((0.05 + 0.4 * i / sides, 0.02 + 0.96 * t))
            nrow.append(soft_normal(off, k=0.3))
        rows.append(row)
        uvr.append(uvrow)
        nr.append(nrow)
    mb.grid(rows, uvr, nr, double=False)
    return pts


def leaf(mb, base, direction, length, width, droop=0.35, fold=0.25, segs=3):
    """Lance-shaped leaf strip with a V fold along the midrib, double-sided."""
    base = Vector(base)
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    upv = side.cross(d).normalized()
    if upv.z < 0:
        upv = -upv
    rows, uvr, nr = [], [], []
    for j in range(segs + 1):
        t = j / segs
        w = width * math.sin(min(1.0, t * 1.1) * math.pi) ** 0.7 * 0.5 + 0.01 * (1 - t)
        c = base + d * (length * t) - Vector((0, 0, 1)) * (droop * length * t * t)
        row = [c + side * w - upv * (fold * w), c + upv * 0.0, c - side * w - upv * (fold * w)]
        rows.append(row)
        uvr.append([(0.52, t * 0.98 + 0.01), (0.75, t * 0.98 + 0.01), (0.98, t * 0.98 + 0.01)])
        n = soft_normal(upv, k=0.5)
        nr.append([n, n, n])
    mb.grid(rows, uvr, nr, double=True)


# --- petal atlas (small_petals.png): 4x4 cells, (col, row) from the top-left ---

CELLS = {
    "daisy": (0, 0), "poppy": (1, 0), "cosmos": (2, 0), "buttercup": (3, 0),
    "lavender": (0, 1), "tulip_red": (1, 1), "tulip_yellow": (2, 1), "bluebell": (3, 1),
    "cornflower": (0, 2), "tulip_purple": (1, 2), "yarrow": (2, 2), "marigold": (3, 2),
    "tulip_white": (0, 3),
}


def cell_uv(cell, u, v):
    """u,v in 0..1 within the cell (v=0 bottom of the cell) -> atlas UV."""
    c, r = CELLS[cell]
    pad = 0.004
    u0 = c / 4 + pad
    v0 = 1 - (r + 1) / 4 + pad
    s = 0.25 - 2 * pad
    return (u0 + u * s, v0 + v * s)


def bloom_disc(mb, center, axis, radius, cell, cup=0.25, n=8, rot=0.0):
    """Cupped radial disc (centre + 2 rings) mapped to a top-view bloom cell."""
    center = Vector(center)
    axis = Vector(axis).normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    nrm = soft_normal(axis, k=0.5)
    ctr = center + axis * (radius * 0.08)
    rings = []
    for rr, lift in ((0.45, cup * 0.25), (1.0, cup)):
        ring = []
        for i in range(n):
            ang = rot + 2 * math.pi * i / n
            off = a * math.cos(ang) + b * math.sin(ang)
            ring.append((center + off * (radius * rr) + axis * (radius * lift),
                         cell_uv(cell, 0.5 + 0.5 * rr * math.cos(ang), 0.5 + 0.5 * rr * math.sin(ang))))
        rings.append(ring)
    cuv = cell_uv(cell, 0.5, 0.5)
    for i in range(n):
        j = (i + 1) % n
        p0, p1 = rings[0][i], rings[0][j]
        mb.dface([ctr, p0[0], p1[0]], [cuv, p0[1], p1[1]], [nrm] * 3)
        q0, q1 = rings[1][i], rings[1][j]
        mb.dface([p0[0], q0[0], q1[0], p1[0]], [p0[1], q0[1], q1[1], p1[1]], [nrm] * 4)


def tulip(mb, base, axis, height, radius, cell, rng):
    """Six curved petals (two rings of three) around the stem tip."""
    base = Vector(base)
    axis = Vector(axis).normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    for ring in range(2):
        for k in range(3):
            a0 = ring * math.pi / 3 + k * 2 * math.pi / 3 + rng.uniform(-0.1, 0.1)
            half = math.radians(68)
            rr_scale = 1.0 if ring == 0 else 0.93
            rows, uvr, nr = [], [], []
            for j in range(4):
                t = j / 3
                rr = radius * rr_scale * (0.28 + 0.95 * math.sin(t * math.pi * 0.62) - 0.12 * t * t)
                hh = height * t * (1.0 if ring == 0 else 0.96)
                row, uvrow, nrow = [], [], []
                for s in (-1, 0, 1):
                    ang = a0 + s * half * (0.75 + 0.25 * t)
                    off = a * math.cos(ang) + b * math.sin(ang)
                    p = base + axis * hh + off * rr * (1.0 if s else 1.04)
                    row.append(p)
                    uvrow.append(cell_uv(cell, 0.5 + 0.5 * s * 0.96, 0.03 + t * 0.95))
                    nrow.append(soft_normal(off, axis, k=0.45))
                rows.append(row)
                uvr.append(uvrow)
                nr.append(nrow)
            mb.grid(rows, uvr, nr, double=True)


def bell(mb, attach, down, size, cell, sides=5, rng=None):
    """Drooping bell (bluebell): narrow top, flared rim, open mouth."""
    attach = Vector(attach)
    d = Vector(down).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    profile = [(0.0, 0.10), (0.55, 0.42), (1.0, 0.58)]  # (along, radius) * size
    rows, uvr, nr = [], [], []
    for j, (al, r) in enumerate(profile):
        row, uvrow, nrow = [], [], []
        for i in range(sides + 1):
            ang = 2 * math.pi * i / sides
            off = a * math.cos(ang) + b * math.sin(ang)
            flare = 0.12 * size if j == 2 else 0.0
            p = attach + d * (al * size) + off * (r * size) - d * flare * 0.5
            row.append(p)
            uvrow.append(cell_uv(cell, 0.05 + 0.9 * i / sides, 0.95 - 0.9 * al))
            nrow.append(soft_normal(off, -d, k=0.35))
        rows.append(row)
        uvr.append(uvrow)
        nr.append(nrow)
    mb.grid(rows, uvr, nr, double=True)


def spike_cards(mb, base, height, width, cell, yaw):
    """Two crossed vertical cards (lavender spike)."""
    base = Vector(base)
    for k in range(2):
        ang = yaw + k * math.pi / 2
        s = Vector((math.cos(ang), math.sin(ang), 0)) * (width / 2)
        pts = [base - s, base + s, base + s + Vector((0, 0, height)), base - s + Vector((0, 0, height))]
        uvs = [cell_uv(cell, 0.18, 0.0), cell_uv(cell, 0.82, 0.0), cell_uv(cell, 0.82, 1.0), cell_uv(cell, 0.18, 1.0)]
        n = Vector((0, 0, 1))
        nrm = soft_normal(Vector((-s.y, s.x, 0)), n, k=0.6)
        mb.dface(pts, uvs, [nrm] * 4)


# ---------------------------------------------------------------------------
# FLOWERS
# ---------------------------------------------------------------------------

def scatter(rng, n, radius, min_d):
    pts = []
    tries = 0
    while len(pts) < n and tries < 4000:
        tries += 1
        r = radius * math.sqrt(rng.random())
        a = rng.uniform(0, 2 * math.pi)
        p = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        if all((p - q).length >= min_d for q in pts):
            pts.append(p)
    return pts


def foliage_mound(sm, rng, n, radius, leaf_len, leaf_w, up=0.7, droop=0.45):
    """Basal rosette of leaves radiating from the clump centre: gives each clump body."""
    for k in range(n):
        ang = k * 2 * math.pi / n + rng.uniform(-0.25, 0.25)
        r0 = radius * math.sqrt(rng.random())
        a2 = rng.uniform(0, 2 * math.pi)
        at = Vector((math.cos(a2) * r0, math.sin(a2) * r0, 0.02))
        leaf(sm, at, Vector((math.cos(ang), math.sin(ang), up * rng.uniform(0.7, 1.3))), leaf_len * rng.uniform(0.75, 1.2),
             leaf_w * rng.uniform(0.85, 1.15), droop=droop, segs=3)


def disc_flower_clump(name, seed, cells, n, radius, h_range, bloom_r, cup, mound, leaf_len,
                      stem_r=0.035, spread_tilt=0.25, face_out=0.8):
    rng = random.Random(seed)
    sm, pm = MB(), MB()
    for p in scatter(rng, n, radius, bloom_r * 1.3):
        h = rng.uniform(*h_range)
        dirp = Vector((p.x, p.y, 0))
        dirp = dirp.normalized() if dirp.length > 1e-3 else Vector((1, 0, 0))
        lean = dirp * (spread_tilt * (p.length / max(radius, 0.01)) + 0.05) + Vector((rng.gauss(0, 0.06), rng.gauss(0, 0.06), 0))
        top = p + lean * h + Vector((0, 0, h))
        bend = Vector((rng.gauss(0, 0.05), rng.gauss(0, 0.05), 0))
        stem(sm, p * 0.6 + Vector((0, 0, -0.05)), top, stem_r, stem_r * 0.7, sides=3, segs=2, bend=bend)
        axis = (Vector((0, 0, 1)) + dirp * face_out * rng.uniform(0.6, 1.2) + Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), 0))).normalized()
        cell = rng.choice(cells)
        r = bloom_r * rng.uniform(0.8, 1.15)
        bloom_disc(pm, top, axis, r, cell, cup=cup * rng.uniform(0.7, 1.2), rot=rng.uniform(0, 6.3), n=7)
    foliage_mound(sm, rng, mound, radius * 0.55, leaf_len, leaf_len * 0.44, up=1.35, droop=0.55)
    return sm, pm


def make_daisy():
    return disc_flower_clump("Flowers_Daisy", 101, ["daisy"], 16, 1.15, (0.4, 0.85), 0.34, 0.12, 18, 0.8)


def make_poppy():
    return disc_flower_clump("Flowers_Poppy", 202, ["poppy", "poppy", "poppy", "buttercup"], 9, 1.2, (0.7, 1.4), 0.45, 0.5, 16, 0.95,
                             stem_r=0.03, spread_tilt=0.3, face_out=0.6)


def make_wild():
    return disc_flower_clump("Flowers_Wild_Mixed", 303,
                             ["cosmos", "buttercup", "cornflower", "yarrow", "marigold", "daisy", "cosmos", "cornflower"],
                             18, 1.5, (0.45, 1.2), 0.33, 0.2, 20, 0.9, spread_tilt=0.3)


def make_lavender():
    rng = random.Random(404)
    sm, pm = MB(), MB()
    # a mound of grey-green leaves + many upright stems with spike cards
    for k in range(18):
        ang = k * 2 * math.pi / 18 + rng.uniform(-0.2, 0.2)
        leaf(sm, Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), 0.03)), Vector((math.cos(ang), math.sin(ang), rng.uniform(0.8, 1.6))),
             rng.uniform(0.6, 0.9), 0.16, droop=0.3)
    for i in range(16):
        ang = rng.uniform(0, 2 * math.pi)
        r = 0.25 * math.sqrt(rng.random())
        base = Vector((math.cos(ang) * r, math.sin(ang) * r, 0.0))
        h = rng.uniform(1.0, 1.55)
        spread = rng.uniform(0.25, 0.5)
        top = base + Vector((math.cos(ang) * spread * h, math.sin(ang) * spread * h, h))
        stem(sm, base, top, 0.025, 0.018, sides=3, segs=2, bend=Vector((0, 0, 0)))
        spike_cards(pm, top - Vector((0, 0, 0.25)), rng.uniform(0.75, 0.95), 0.42, "lavender", rng.uniform(0, 3))
    return sm, pm


def make_tulip():
    rng = random.Random(505)
    sm, pm = MB(), MB()
    cols = ["tulip_red", "tulip_red", "tulip_yellow", "tulip_white", "tulip_purple"]
    for p in scatter(rng, 5, 0.9, 0.45):
        h = rng.uniform(1.0, 1.6)
        lean = Vector((rng.gauss(0, 0.06), rng.gauss(0, 0.06), 0))
        top = p + lean * h + Vector((0, 0, h))
        pts = stem(sm, p, top, 0.045, 0.035, sides=4, segs=3, bend=Vector((rng.gauss(0, 0.05), rng.gauss(0, 0.05), 0)))
        axis = (Vector((0, 0, 1)) + lean).normalized()
        tulip(pm, top - axis * 0.05, axis, rng.uniform(0.42, 0.5), rng.uniform(0.2, 0.24), rng.choice(cols), rng)
        for k in range(2):
            ang = rng.uniform(0, 2 * math.pi)
            leaf(sm, p + Vector((0, 0, 0.03)), Vector((math.cos(ang) * 0.35, math.sin(ang) * 0.35, 1.0)),
                 rng.uniform(0.8, 1.1), 0.26, droop=0.3, fold=0.35)
    return sm, pm


def make_bluebell():
    rng = random.Random(606)
    sm, pm = MB(), MB()
    for k in range(14):
        ang = k * 2 * math.pi / 14 + rng.uniform(-0.2, 0.2)
        leaf(sm, Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), 0.03)), Vector((math.cos(ang) * 0.6, math.sin(ang) * 0.6, 1.0)),
             rng.uniform(0.7, 1.0), 0.16, droop=0.55, fold=0.3)
    for p in scatter(rng, 6, 0.6, 0.28):
        h = rng.uniform(0.85, 1.3)
        ang = rng.uniform(0, 2 * math.pi)
        arch = Vector((math.cos(ang), math.sin(ang), 0))
        top = p + arch * 0.35 + Vector((0, 0, h))
        pts = stem(sm, p, top, 0.03, 0.02, sides=3, segs=4, bend=arch * 0.18 + Vector((0, 0, 0.1)))
        nb = 4
        for j in range(nb):
            t = 0.55 + 0.45 * j / (nb - 1)
            at = pts[0].lerp(pts[-1], t) + arch * 0.1 * (t - 0.5) * 0 + (pts[-1] - pts[0]) * 0
            # stem curve position at t (quadratic as in stem())
            at = Vector(p).lerp(top, t) + (arch * 0.18 + Vector((0, 0, 0.1))) * (4 * t * (1 - t))
            side = arch.cross(Vector((0, 0, 1))) * (0.5 if j % 2 else -0.5)
            down = (Vector((0, 0, -1)) + arch * 0.35 + side * 0.4).normalized()
            bell(pm, at + down * 0.02, down, rng.uniform(0.17, 0.22) * (0.8 + 0.3 * (1 - t)), "bluebell")
    return sm, pm


def make_buttercup():
    return disc_flower_clump("Flowers_Buttercup", 707, ["buttercup", "buttercup", "marigold"], 14, 1.1, (0.35, 0.8), 0.3, 0.35, 18, 0.75)


def make_cornflower():
    return disc_flower_clump("Flowers_Cornflower", 808, ["cornflower", "cornflower", "cosmos", "yarrow"], 12, 1.2, (0.6, 1.3), 0.36, 0.25, 16, 0.9,
                             stem_r=0.03, spread_tilt=0.35, face_out=0.7)


FLOWERS = {
    "Flowers_Buttercup": make_buttercup,
    "Flowers_Cornflower": make_cornflower,
    "Flowers_Daisy": make_daisy,
    "Flowers_Poppy": make_poppy,
    "Flowers_Lavender": make_lavender,
    "Flowers_Tulip": make_tulip,
    "Flowers_Bluebell": make_bluebell,
    "Flowers_Wild_Mixed": make_wild,
}


def build_flower(name):
    sm, pm = FLOWERS[name]()
    stems = sm.build("Stems")
    petals = pm.build("Petals", foliage=True)
    stems.data.materials.append(tex_material("small_stems", tex("small_foliage.png"), alpha=False))
    petals.data.materials.append(tex_material("small_petals", tex("small_petals.png"), alpha=True, rough=0.8))
    return ground_and_centre([stems, petals])


# ---------------------------------------------------------------------------
# GRASS TUFTS
# ---------------------------------------------------------------------------

def tuft_cards(mb, rng, centre, n, height, width, cellu, segs=3, outward=0.35):
    centre = Vector(centre)
    yaw0 = rng.uniform(0, math.pi)
    up = Vector((0, 0, 1))
    for k in range(n):
        yaw = yaw0 + k * math.pi / n + rng.uniform(-0.15, 0.15)
        s = Vector((math.cos(yaw), math.sin(yaw), 0))
        out = Vector((-s.y, s.x, 0)) * (1 if k % 2 else -1)
        h = height * rng.uniform(0.85, 1.1)
        w = width * rng.uniform(0.85, 1.1)
        rows, uvr, nr = [], [], []
        for j in range(segs + 1):
            t = j / segs
            lean = out * (outward * h * t * t)
            ww = w * (1 + 0.25 * t)
            c = centre + lean + Vector((0, 0, h * t)) + out * rng.uniform(-0.03, 0.03)
            rows.append([c - s * ww / 2, c + s * ww / 2])
            u0, u1 = cellu
            uvr.append([(u0 + 0.01, t * 0.99), (u1 - 0.01, t * 0.99)])
            nr.append([up, up])
        mb.grid(rows, uvr, nr, double=True)


def build_grass(name):
    rng = random.Random({"GrassTuft_A": 71, "GrassTuft_B": 72, "GrassTuft_C": 73}[name])
    mb = MB()
    A = (0.0, 0.5)
    B = (0.5, 1.0)
    if name == "GrassTuft_A":  # soft short dense tuft
        tuft_cards(mb, rng, (0, 0, 0), 4, 1.25, 1.6, A, segs=3, outward=0.3)
    elif name == "GrassTuft_B":  # taller wispy tuft
        tuft_cards(mb, rng, (0, 0, 0), 4, 2.3, 1.5, B, segs=3, outward=0.35)
    else:  # GrassTuft_C: low wide patch of several small tufts
        for (x, y, h) in ((0, 0, 1.15), (0.9, 0.35, 0.9), (-0.8, 0.45, 0.95), (0.25, -0.85, 0.8), (-0.4, -0.5, 0.75)):
            tuft_cards(mb, rng, (x, y, 0), 2 if h < 1 else 3, h, 1.1 * h + 0.2, A if rng.random() < 0.7 else B, segs=2, outward=0.3)
    g = mb.build("Grass", foliage=True)
    g.data.materials.append(tex_material("small_grass", tex("small_grass.png"), alpha=True, rough=0.9))
    return ground_and_centre([g])


# ---------------------------------------------------------------------------
# Baked painterly shaders (rocks, lamps)
# ---------------------------------------------------------------------------

class Nodes:
    def __init__(self, mat):
        try:
            mat.use_nodes = True
        except Exception:
            pass
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.new("ShaderNodeOutputMaterial")
        self.emit = self.new("ShaderNodeEmission")
        self.link(self.emit.outputs[0], self.out.inputs["Surface"])
        tc = self.new("ShaderNodeTexCoord")
        self.obj = tc.outputs["Object"]
        self.geo = self.new("ShaderNodeNewGeometry")
        sep = self.new("ShaderNodeSeparateXYZ")
        self.link(self.geo.outputs["Normal"], sep.inputs[0])
        self.nz = sep.outputs["Z"]
        sep2 = self.new("ShaderNodeSeparateXYZ")
        self.link(self.obj, sep2.inputs[0])
        self.z = sep2.outputs["Z"]
        self.point = self.geo.outputs["Pointiness"]

    def new(self, t, **kw):
        n = self.nt.nodes.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def _set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._set(n.inputs[0], a)
        self._set(n.inputs[1], b)
        return n.outputs[0]

    def maprange(self, x, f0, f1, t0=0.0, t1=1.0, smooth=True):
        n = self.new("ShaderNodeMapRange", clamp=True)
        if smooth:
            n.interpolation_type = "SMOOTHSTEP"
        self._set(n.inputs[0], x)
        n.inputs[1].default_value = f0
        n.inputs[2].default_value = f1
        n.inputs[3].default_value = t0
        n.inputs[4].default_value = t1
        return n.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        n.clamp_factor = True
        self._set(n.inputs[0], fac)
        self._set(n.inputs[6], a)
        self._set(n.inputs[7], b)
        return n.outputs[2]

    def brush(self, scale):
        m = self.new("ShaderNodeMapping")
        m.inputs["Scale"].default_value = (scale, scale, scale)
        self.link(self.obj, m.inputs["Vector"])
        t = self.new("ShaderNodeTexImage", projection="BOX", projection_blend=0.35, interpolation="Cubic")
        t.image = load_image(tex("small_brush.png"), non_color=True)
        self.link(m.outputs[0], t.inputs["Vector"])
        return t.outputs["Color"]

    def noise(self, scale, detail=2.0):
        n = self.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        self.link(self.obj, n.inputs["Vector"])
        return n.outputs["Fac"]

    def output(self, col, ao=None):
        if ao is not None:
            col = self.mix(1.0, col, ao, blend="MULTIPLY")
        self.link(col, self.emit.inputs["Color"])


def rock_paint_material(height, size):
    m = bpy.data.materials.new("paint_rock")
    N = Nodes(m)
    b = N.brush(1.6 / max(size, 1) * 2.2)
    b2 = N.brush(0.55)
    nz = N.nz
    top = N.maprange(nz, -0.5, 0.95)
    shade = N.math("ADD", N.math("MULTIPLY", top, 0.8), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.7), clamp=True)
    base = N.mix(shade, srgb((96, 94, 146)), srgb((174, 170, 208)))
    # cool bluish shadow side, warm-lilac light side
    edge = N.maprange(N.point, 0.5, 0.58, 0, 0.45)
    base = N.mix(edge, base, srgb((206, 204, 226)))
    nse = N.noise(2.2 / max(size, 1), 3.0)
    mossv = N.math("ADD", nz, N.math("MULTIPLY", N.math("SUBTRACT", nse, 0.5), 1.5))
    mossv = N.math("ADD", mossv, N.math("MULTIPLY", N.math("SUBTRACT", b2, 0.5), 0.5))
    moss = N.maprange(mossv, 0.74, 0.8)
    mcol = N.mix(N.math("ADD", N.math("MULTIPLY", b, 0.9), N.math("MULTIPLY", top, 0.3), clamp=True),
                 srgb((96, 160, 58)), srgb((156, 206, 80)))
    col = N.mix(moss, base, mcol)
    # moss creeping down a little as a darker rim
    rim = N.maprange(mossv, 0.6, 0.74, 0, 0.4)
    col = N.mix(N.math("MULTIPLY", rim, N.math("SUBTRACT", 1.0, moss)), col, srgb((124, 150, 110)))
    ao = N.mix(N.maprange(N.z, 0.0, height * 0.3, 0.0, 1.0), srgb((170, 170, 190)), srgb((255, 255, 255)))
    N.output(col, ao)
    return m


def lamp_paint_material(kind, ao_height=None):
    m = bpy.data.materials.new("paint_" + kind)
    N = Nodes(m)
    pal = {
        "metal": ((14, 22, 20), (40, 58, 50), (84, 108, 96), 3.0),
        "gold": ((158, 108, 40), (236, 194, 104), (255, 236, 170), 3.0),
        "stone": ((112, 108, 136), (178, 174, 196), (210, 208, 224), 1.6),
    }[kind]
    dark, light, edgec, bscale = pal
    b = N.brush(bscale)
    top = N.maprange(N.nz, -0.7, 1.0)
    v = N.math("ADD", N.math("MULTIPLY", top, 0.75), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.55), clamp=True)
    col = N.mix(v, srgb(dark), srgb(light))
    edge = N.maprange(N.point, 0.52, 0.6, 0, 0.55)
    col = N.mix(edge, col, srgb(edgec))
    ao = None
    if ao_height:
        ao = N.mix(N.maprange(N.z, 0.0, ao_height, 0.0, 1.0), srgb((185, 185, 200)), srgb((255, 255, 255)))
    N.output(col, ao)
    return m


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def bake_to_texture(obj, out_name, size=1024, margin=0.02, final_name=None, rough=0.85):
    """Smart-UV the object, bake its emission-based paint shaders to one image and
    replace them with a single textured Principled material."""
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=margin, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(out_name, size, size, alpha=False)
    img.colorspace_settings.name = "sRGB"
    for m in obj.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 4
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    sc.render.bake.margin = 12
    sc.render.bake.use_clear = True
    bpy.ops.object.bake(type="EMIT")
    path = tex(out_name + ".png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    for m in list(obj.data.materials):
        pass
    obj.data.materials.clear()
    for p in obj.data.polygons:
        p.material_index = 0
    obj.data.materials.append(tex_material(final_name or out_name, path, alpha=False, rough=rough))
    return path


# ---------------------------------------------------------------------------
# ROCKS
# ---------------------------------------------------------------------------

def rock_bm(bm, rng, sx, sy, sz, centre=(0, 0), npts=13, bevel=0.12, yaw=0.0, tilt=0.0):
    """Chunky faceted boulder: convex hull of jittered ellipsoid points, flat base,
    flattened top, merged into big facets, soft 2-segment bevels."""
    tmp = bmesh.new()
    pts = []
    # blocky base shape: jittered, chamfered box corners (flat faces like the reference
    # boulders), plus a few points on the ellipsoid to break the box up
    for cx in (-1, 1):
        for cy in (-1, 1):
            for cz in (0, 1):
                for ch in range(2):  # two points per corner = chamfer
                    jx = rng.uniform(0.45, 0.85) if ch == 0 else rng.uniform(0.7, 1.0)
                    jy = rng.uniform(0.7, 1.0) if ch == 0 else rng.uniform(0.45, 0.85)
                    jz = rng.uniform(0.7, 1.0) if cz else 0.0
                    x = cx * sx * 0.5 * jx
                    y = cy * sy * 0.5 * jy
                    z = sz * (jz if cz else 0.0)
                    if cz:
                        z -= sz * rng.uniform(0.05, 0.35) * (abs(x) / (sx * 0.5)) * (1 if cx > 0 else 0.5)  # slanted tops
                    pts.append(Vector((x, y, z)))
    for i in range(npts - 4):
        th = rng.uniform(0, 2 * math.pi)
        phi = rng.uniform(0.3, 1.4)
        r = rng.uniform(0.95, 1.12)
        pts.append(Vector((math.sin(phi) * math.cos(th) * sx * 0.55 * r, math.sin(phi) * math.sin(th) * sy * 0.55 * r,
                           min(sz, sz * (0.45 + 0.55 * math.cos(phi)) * r))))
    for p in pts:
        tmp.verts.new(p)
    bmesh.ops.convex_hull(tmp, input=tmp.verts[:])
    loose = [v for v in tmp.verts if not v.link_faces]
    bmesh.ops.delete(tmp, geom=loose, context="VERTS")
    bmesh.ops.dissolve_limit(tmp, angle_limit=math.radians(14), verts=tmp.verts[:], edges=tmp.edges[:])
    bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=bevel, offset_type="OFFSET", segments=2, profile=0.6,
                    affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(tmp, faces=tmp.faces[:])
    mat = Matrix.Translation((centre[0], centre[1], 0)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    bmesh.ops.transform(tmp, matrix=mat, verts=tmp.verts[:])
    me = bpy.data.meshes.new("tmp")
    tmp.to_mesh(me)
    tmp.free()
    bm.from_mesh(me) if False else None
    return me


def build_rock(name):
    rng = random.Random({"Rock_A": 11, "Rock_B": 22, "Rock_C": 33, "Rock_Cluster": 44, "Rock_D": 55, "Rock_Pair": 66}[name])
    specs = {
        "Rock_A": [(3.6, 3.0, 2.6, (0, 0), 0.0, 0.0)],
        "Rock_B": [(4.6, 3.8, 5.6, (0, 0), 0.4, 0.04)],
        "Rock_C": [(7.0, 5.0, 2.6, (0, 0), 0.2, 0.0)],
        "Rock_Cluster": [(6.0, 5.0, 7.0, (0, 0), 0.3, 0.03), (4.4, 3.8, 3.8, (4.4, 1.2), 1.1, 0.0),
                         (3.2, 3.0, 2.4, (-3.6, 1.8), 2.0, 0.0), (2.4, 2.2, 1.6, (1.8, -3.4), 0.7, 0.0)],
        # Round 13: a low flat slab and a leaning pair.
        "Rock_D": [(6.4, 5.2, 1.5, (0, 0), 0.5, 0.05), (2.0, 1.8, 0.9, (3.6, -1.6), 1.3, 0.0)],
        "Rock_Pair": [(3.4, 3.0, 5.2, (0, 0), 0.2, 0.08), (2.8, 2.6, 3.4, (2.7, 0.8), 0.9, -0.06)],
    }[name]
    meshes = []
    for (sx, sy, sz, c, yaw, tilt) in specs:
        meshes.append(rock_bm(None, rng, sx, sy, sz, centre=c, npts=rng.randint(11, 13),
                              bevel=min(sx, sy, sz) * 0.09, yaw=yaw, tilt=tilt))
    objs = []
    for me in meshes:
        o = bpy.data.objects.new("part", me)
        link_obj(o)
        objs.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    rock = bpy.context.view_layer.objects.active
    rock.name = "Rock"
    rock.data.name = "Rock"
    me = rock.data
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(38))
    size = max(s[0] for s in specs)
    height = max(s[2] for s in specs)
    rock.data.materials.append(rock_paint_material(height, size))
    ground_and_centre([rock])
    bake_to_texture(rock, "small_" + name.lower(), size=1024 if name == "Rock_Cluster" else 512,
                    final_name="small_" + name.lower(), rough=0.9)
    return [rock]


# ---------------------------------------------------------------------------
# LAMPS
# ---------------------------------------------------------------------------

METAL, GOLD, STONE = 0, 1, 2


class Kit:
    """Builds bevelled primitives into one bmesh with material indices."""

    def __init__(self):
        self.bm = bmesh.new()
        self.seg = 2

    def _finish(self, verts, mat, bevel, seg=2, edges_filter=None):
        vs = set(verts)
        faces = {f for v in vs for f in v.link_faces}
        for f in faces:
            f.material_index = mat
        if bevel > 0:
            edges = {e for f in faces for e in f.edges}
            if edges_filter:
                edges = {e for e in edges if edges_filter(e)}
            bmesh.ops.bevel(self.bm, geom=list(edges), offset=bevel, offset_type="OFFSET", segments=seg,
                            profile=0.5, affect="EDGES", clamp_overlap=True)

    def cyl(self, r1, r2, h, z0, sides=8, mat=METAL, bevel=0.03, at=(0, 0), rot=0.0, seg=2, sharp_only=True):
        m = Matrix.Translation((at[0], at[1], z0 + h / 2)) @ Matrix.Rotation(rot, 4, "Z")
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sides,
                                    radius1=r1, radius2=r2, depth=h, matrix=m)
        flt = None
        if sharp_only and sides > 6:
            # bevel only the cap rims (keep round sides smooth and cheap)
            flt = lambda e: abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5
        self._finish(res["verts"], mat, bevel, seg, flt)

    def box(self, sx, sy, sz, centre, mat=METAL, bevel=0.03, rot=0.0, seg=None):
        seg = seg or self.seg
        m = Matrix.Translation(centre) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Diagonal((sx, sy, sz, 1))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._finish(res["verts"], mat, bevel, seg)

    def pyramid(self, half, h, z0, mat=METAL, tip=0.06, bevel=0.03, at=(0, 0), sides=4):
        r = half * math.sqrt(2) if sides == 4 else half
        m = Matrix.Translation((at[0], at[1], z0 + h / 2)) @ Matrix.Rotation(math.pi / 4 if sides == 4 else 0, 4, "Z")
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sides,
                                    radius1=r, radius2=tip, depth=h, matrix=m)
        self._finish(res["verts"], mat, bevel)

    def ball(self, r, centre, mat=GOLD, seg=8, rings=6):
        m = Matrix.Translation(centre)
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=r, matrix=m)
        self._finish(res["verts"], mat, 0)

    def tube(self, pts, radius, sides=6, mat=METAL, caps=True, square=False):
        """Sweep a circle (or square) along a polyline; radius may be a list."""
        pts = [Vector(p) for p in pts]
        n = len(pts)
        rads = radius if isinstance(radius, (list, tuple)) else [radius] * n
        rings = []
        prev_a = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            if prev_a is None:
                a = d.orthogonal().normalized()
            else:
                a = (prev_a - d * prev_a.dot(d)).normalized()
            prev_a = a
            b = d.cross(a)
            ring = []
            for k in range(sides):
                ang = 2 * math.pi * k / sides + (math.pi / 4 if square else 0)
                ring.append(self.bm.verts.new(p + (a * math.cos(ang) + b * math.sin(ang)) * rads[i]))
            rings.append(ring)
        new_faces = []
        for i in range(n - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                new_faces.append(self.bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k])))
        if caps:
            new_faces.append(self.bm.faces.new(list(reversed(rings[0]))))
            new_faces.append(self.bm.faces.new(rings[-1]))
        for f in new_faces:
            f.material_index = mat
        return new_faces

    def bar(self, p0, p1, w, mat=METAL):
        self.tube([p0, p1], w * 0.7071, sides=4, mat=mat, square=True)

    def ring(self, centre, r, thick, axis="Y", sides=10, mat=METAL):
        pts = []
        for i in range(sides + 1):
            a = 2 * math.pi * i / sides
            if axis == "Y":
                pts.append(Vector(centre) + Vector((math.cos(a) * r, 0, math.sin(a) * r)))
            else:
                pts.append(Vector(centre) + Vector((0, math.cos(a) * r, math.sin(a) * r)))
        self.tube(pts, thick, sides=5, mat=mat, caps=False)

    def to_object(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(40))
        o = bpy.data.objects.new(name, me)
        link_obj(o)
        return o


def lantern(k, g, base, scale=1.0, hanging=True):
    """Tapered four-sided lantern. base = point where the hook / foot attaches
    (top of the lantern when hanging, bottom when standing). Adds frame to kit k
    (Post) and panes + bulb to kit g (Glass). Returns (bottom_z, top_z)."""
    s = scale
    bx, by, bz = base
    k.seg = 1  # small lantern parts: single-segment bevels keep the triangle count down
    H = 1.55 * s            # body height (frame)
    top_half, bot_half = 0.42 * s, 0.30 * s
    if hanging:
        hook_top = bz
        k.ring((bx, by, bz - 0.12 * s), 0.1 * s, 0.025 * s, axis="Y")
        finial_top = bz - 0.2 * s
        roof_h = 0.5 * s
        roof_z0 = finial_top - 0.12 * s - roof_h
        body_top = roof_z0 - 0.02 * s
    else:
        foot_z = bz
        k.cyl(0.26 * s, 0.2 * s, 0.18 * s, foot_z, sides=8, mat=METAL, bevel=0.02 * s)
        k.cyl(0.12 * s, 0.16 * s, 0.1 * s, foot_z + 0.18 * s, sides=8, mat=GOLD, bevel=0.015 * s)
        body_bot = foot_z + 0.28 * s
        body_top = body_bot + H
        roof_z0 = body_top + 0.02 * s
        roof_h = 0.5 * s
    body_bot = body_top - H
    # frame rings
    k.box(2 * top_half + 0.1 * s, 2 * top_half + 0.1 * s, 0.12 * s, (bx, by, body_top - 0.06 * s), METAL, 0.025 * s)
    k.box(2 * bot_half + 0.1 * s, 2 * bot_half + 0.1 * s, 0.12 * s, (bx, by, body_bot + 0.06 * s), METAL, 0.025 * s)
    # gold band under the top ring
    k.box(2 * top_half + 0.02 * s, 2 * top_half + 0.02 * s, 0.05 * s, (bx, by, body_top - 0.145 * s), GOLD, 0.012 * s)
    # corner posts
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            p0 = Vector((bx + sx_ * bot_half, by + sy_ * bot_half, body_bot + 0.1 * s))
            p1 = Vector((bx + sx_ * top_half, by + sy_ * top_half, body_top - 0.1 * s))
            k.bar(p0, p1, 0.075 * s)
    # eave plate + roof + finial
    k.box(2 * top_half + 0.32 * s, 2 * top_half + 0.32 * s, 0.08 * s, (bx, by, roof_z0 + 0.04 * s), METAL, 0.025 * s)
    k.pyramid(top_half + 0.12 * s, roof_h, roof_z0 + 0.08 * s, METAL, tip=0.05 * s, bevel=0.02 * s, at=(bx, by))
    k.cyl(0.05 * s, 0.05 * s, 0.1 * s, roof_z0 + 0.08 * s + roof_h - 0.02 * s, sides=6, mat=GOLD, bevel=0, at=(bx, by))
    k.ball(0.09 * s, (bx, by, roof_z0 + 0.08 * s + roof_h + 0.12 * s), GOLD, seg=8, rings=5)
    # bottom: inverted pyramid with a gold drop
    k.pyramid(bot_half + 0.02 * s, -0.28 * s, body_bot + 0.02 * s, METAL, tip=0.06 * s, bevel=0.0, at=(bx, by)) if False else None
    m = Matrix.Translation((bx, by, body_bot - 0.14 * s)) @ Matrix.Rotation(math.pi / 4, 4, "Z")
    res = bmesh.ops.create_cone(k.bm, cap_ends=True, cap_tris=False, segments=4, radius1=0.06 * s,
                                radius2=(bot_half + 0.03 * s) * math.sqrt(2), depth=0.28 * s, matrix=m)
    k._finish(res["verts"], METAL, 0.015 * s)
    k.ball(0.07 * s, (bx, by, body_bot - 0.33 * s), GOLD, seg=8, rings=5)
    # glass panes (frustum without caps) + glowing bulb
    m = Matrix.Translation((bx, by, (body_top + body_bot) / 2)) @ Matrix.Rotation(math.pi / 4, 4, "Z")
    gh = H - 0.2 * s
    res = bmesh.ops.create_cone(g.bm, cap_ends=True, cap_tris=False, segments=4,
                                radius1=(bot_half - 0.02 * s) * math.sqrt(2), radius2=(top_half - 0.02 * s) * math.sqrt(2),
                                depth=gh, matrix=m)
    bulb = Matrix.Translation((bx, by, body_bot + H * 0.42))
    bmesh.ops.create_uvsphere(g.bm, u_segments=8, v_segments=5, radius=0.17 * s, matrix=bulb @ Matrix.Diagonal((1, 1, 1.5, 1)))
    k.seg = 2
    return body_bot, roof_z0 + roof_h


def post_column(k, top_z, base_r=0.95, shaft_r=0.16):
    """Stone plinth + flared iron foot + fluted shaft with collars, up to top_z."""
    k.cyl(base_r, base_r * 0.9, 0.55, 0.0, sides=8, mat=STONE, bevel=0.06, rot=math.pi / 8, sharp_only=False)
    k.cyl(base_r * 0.74, base_r * 0.7, 0.25, 0.55, sides=8, mat=STONE, bevel=0.04, rot=math.pi / 8, sharp_only=False)
    k.cyl(0.46, 0.4, 0.18, 0.8, sides=12, mat=METAL, bevel=0.03)
    k.cyl(0.36, 0.2, 1.1, 0.98, sides=12, mat=METAL, bevel=0.02)
    k.cyl(0.26, 0.26, 0.1, 2.08, sides=12, mat=GOLD, bevel=0.02)
    k.cyl(0.22, 0.22, 0.16, 2.18, sides=12, mat=METAL, bevel=0.03)
    k.cyl(shaft_r * 1.05, shaft_r * 0.85, top_z - 2.34, 2.34, sides=8, mat=METAL, bevel=0.0)
    mid = 2.34 + (top_z - 2.34) * 0.55
    k.cyl(shaft_r * 1.45, shaft_r * 1.45, 0.14, mid, sides=12, mat=METAL, bevel=0.025)
    k.cyl(shaft_r * 1.25, shaft_r * 1.25, 0.06, mid + 0.14, sides=12, mat=GOLD, bevel=0.0)
    k.cyl(shaft_r * 1.5, shaft_r * 1.3, 0.22, top_z, sides=12, mat=METAL, bevel=0.03)


def scroll_arm(k, start, direction, length, rise, end_drop, mat=METAL, r=0.07):
    """Arm leaving the post horizontally, curving gently up, ending with a small
    down-hook where a lantern hangs. Plus a decorative curl underneath."""
    sx, sy, sz = start
    dx, dy = direction
    pts = []
    for i in range(13):
        t = i / 12
        x = length * t
        z = rise * math.sin(t * math.pi * 0.85) - end_drop * max(0, t - 0.85) / 0.15 * 0.0
        pts.append(Vector((sx + dx * x, sy + dy * x, sz + z)))
    k.tube(pts, [r * (1.0 - 0.3 * i / 12) for i in range(13)], sides=6, mat=mat)
    end = pts[-1]
    # small end cap ball
    k.ball(r * 1.2, end + Vector((dx * 0.04, dy * 0.04, 0)), GOLD, seg=8, rings=5)
    # decorative curl: from the post below the arm, sweeping out and up into a spiral
    curl = []
    cx, cz = length * 0.42, sz - 0.25
    for i in range(22):
        t = i / 21
        if t < 0.45:
            u = t / 0.45
            x = length * 0.02 + (cx - length * 0.02) * u
            z = sz - 0.95 + (cz - (sz - 0.95)) * (math.sin(u * math.pi / 2))
            curl.append(Vector((sx + dx * x, sy + dy * x, z)))
        else:
            u = (t - 0.45) / 0.55
            ang = -math.pi / 2 + u * math.pi * 1.6
            rad = 0.32 * (1 - 0.55 * u)
            x = cx + math.cos(ang) * rad
            z = cz + 0.32 + math.sin(ang) * rad
            curl.append(Vector((sx + dx * x, sy + dy * x, z)))
    k.tube(curl, [r * 0.55] * len(curl), sides=5, mat=mat)
    # bracket collar on the post
    k.cyl(0.2, 0.2, 0.18, sz - 0.08, sides=12, mat=METAL, bevel=0.025, at=(sx - dx * 0.0, sy))
    return end


def build_lamp(name):
    k, g = Kit(), Kit()
    if name == "Lamp_Post_A":
        top = 10.6
        post_column(k, top)
        k.pyramid(0.16, 0.5, top + 0.22, METAL, tip=0.04, bevel=0.015, sides=8)
        k.ball(0.13, (0, 0, top + 0.82), GOLD)
        end = scroll_arm(k, (0.0, 0, top - 0.3), (1, 0), 2.1, 0.45, 0.0)
        lantern(k, g, (end.x - 0.02, end.y, end.z - 0.02), scale=1.0, hanging=True)
    elif name == "Lamp_Post_Double":
        top = 11.2
        post_column(k, top, base_r=1.05, shaft_r=0.18)
        # tall ornate top: collar, spire and gold ball
        k.cyl(0.3, 0.22, 0.3, top + 0.22, sides=12, mat=METAL, bevel=0.03)
        k.pyramid(0.14, 0.9, top + 0.52, METAL, tip=0.03, bevel=0.0, sides=8)
        k.ball(0.17, (0, 0, top + 1.55), GOLD, seg=10, rings=6)
        for dx in (1, -1):
            end = scroll_arm(k, (0.0, 0, top - 0.35), (dx, 0), 2.0, 0.42, 0.0)
            lantern(k, g, (end.x - 0.02 * dx, end.y, end.z - 0.02), scale=0.95, hanging=True)
    elif name == "Lamp_Garden_Short":
        # square stone footing + square iron post + standing lantern on top
        k.box(1.0, 1.0, 0.36, (0, 0, 0.18), STONE, 0.06)
        k.box(0.78, 0.78, 0.16, (0, 0, 0.44), STONE, 0.04)
        k.box(0.42, 0.42, 0.16, (0, 0, 0.6), METAL, 0.03)
        k.box(0.26, 0.26, 1.5, (0, 0, 1.43), METAL, 0.04)
        k.box(0.34, 0.34, 0.06, (0, 0, 1.0), GOLD, 0.015)
        k.box(0.44, 0.44, 0.14, (0, 0, 2.2), METAL, 0.03)
        lantern(k, g, (0, 0, 2.27), scale=0.8, hanging=False)
    post = k.to_object("Post")
    glass = g.to_object("Glass")
    for p in glass.data.polygons:
        p.use_smooth = True
    post.data.materials.append(lamp_paint_material("metal"))
    post.data.materials.append(lamp_paint_material("gold"))
    post.data.materials.append(lamp_paint_material("stone", ao_height=0.5))
    # glass: UV from a simple cube projection onto the glow texture
    select_only(glass)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=2.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    gm = tex_material("small_lamp_glass", tex("small_glass.png"), alpha=True, rough=0.2, emission=0.6)
    glass.data.materials.append(gm)
    ground_and_centre([post, glass])
    bake_to_texture(post, "small_" + name.lower(), size=1024, final_name="small_" + name.lower(), rough=0.7)
    return [post, glass]


# ---------------------------------------------------------------------------
# Grounding + export + verification
# ---------------------------------------------------------------------------

def ground_and_centre(objs):
    """Moves mesh data so the group's bottom is at z=0 and its XY bbox centre at the origin."""
    xs, ys, zs = [], [], []
    for o in objs:
        for v in o.data.vertices:
            xs.append(v.co.x)
            ys.append(v.co.y)
            zs.append(v.co.z)
    off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)))
    for o in objs:
        o.data.transform(Matrix.Translation(-off))
        o.data.update()
    return objs


def export_asset(name, objs, folder):
    os.makedirs(folder, exist_ok=True)
    bpy.context.scene.name = name
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(folder, name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    name_single_mesh(path)  # lone mesh -> node/mesh named after the file (Studio part name)
    return path


ASSETS = {}
for _n in FLOWERS:
    ASSETS[_n] = ("Flowers", build_flower)
for _n in ("GrassTuft_A", "GrassTuft_B", "GrassTuft_C"):
    ASSETS[_n] = ("Grass", build_grass)
for _n in ("Rock_A", "Rock_B", "Rock_C", "Rock_Cluster", "Rock_D", "Rock_Pair"):
    ASSETS[_n] = ("Rocks", build_rock)
for _n in ("Lamp_Post_A", "Lamp_Post_Double", "Lamp_Garden_Short"):
    ASSETS[_n] = ("Lamps", build_lamp)


def glb_path(name):
    return os.path.join(ROOT, ASSETS[name][0], name + ".glb")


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
        for o in meshes:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
            mats = [m for m in o.data.materials if m]
            imgs = []
            for m in mats:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        imgs.append("%s %dx%d" % (n.image.name, n.image.size[0], n.image.size[1]))
            parts.append("%s(%d tris, %d mat, %s)" % (o.name, tri_count(o), len(mats), ",".join(imgs) or "NO TEX"))
        size = hi - lo
        rows.append((name, bpy.context.scene.name, size, lo, hi, os.path.getsize(path), parts))
    print()
    print("%-20s %-20s %-22s %-8s %-14s %-7s %s" % ("asset", "scene", "size WxDxH (studs)", "minZ", "centre XY", "KB", "parts"))
    for name, scn, size, lo, hi, fsize, parts in rows:
        print("%-20s %-20s %5.2f x %5.2f x %5.2f  %+6.3f  (%+5.2f,%+5.2f)  %6.0f  %s" % (
            name, scn, size.x, size.y, size.z, lo.z, (lo.x + hi.x) / 2, (lo.y + hi.y) / 2, fsize / 1024, "; ".join(parts)))
    return rows


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

def setup_preview_scene(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 64
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.filter_size = 1.8
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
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
    ramp.color_ramp.elements[0].color = (0.75, 0.87, 1.0, 1)
    ramp.color_ramp.elements[1].position = 0.56
    ramp.color_ramp.elements[1].color = (0.22, 0.5, 0.95, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.2
    sc.world = world
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 3.0
    sun_d.angle = math.radians(14)
    sun_d.color = (1.0, 0.96, 0.88)
    sun = bpy.data.objects.new("Sun", sun_d)
    sun.rotation_euler = (math.radians(48), 0, math.radians(30))
    sc.collection.objects.link(sun)
    # painted ground
    me = bpy.data.meshes.new("Ground")
    S = 400
    me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new()
    for i, uv in enumerate([(0, 0), (40, 0), (40, 40), (0, 40)]):
        uvl.data[i].uv = uv
    g = bpy.data.objects.new("Ground", me)
    sc.collection.objects.link(g)
    gm = tex_material("ground", tex("small_preview_ground.png"), rough=1.0)
    g.data.materials.append(gm)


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


def emulate_roblox(objs):
    """Preview only: Roblox culls back faces and the game turns shadows off for
    flowers and grass. Cycles has neither, so emulate both on imported objects."""
    done = set()
    for o in objs:
        if o.type != "MESH":
            continue
        if o.name.split(".")[0] in ("Grass", "Petals", "Stems"):
            o.visible_shadow = False
        for m in o.data.materials:
            if not m or m.name in done or o.name.split(".")[0] not in ("Grass", "Petals", "Stems"):
                continue
            done.add(m.name)
            nt = m.node_tree
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            nt.links.new(geo.outputs["Backfacing"], inv.inputs[1])
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            src = bsdf.inputs["Alpha"].links[0].from_socket if bsdf.inputs["Alpha"].is_linked else None
            if src is not None:
                nt.links.new(src, mul.inputs[0])
            else:
                mul.inputs[0].default_value = 1.0
            nt.links.new(inv.outputs[0], mul.inputs[1])
            nt.links.new(mul.outputs[0], bsdf.inputs["Alpha"])


def import_at(name, x, y=0.0, yaw=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path(name))
    new = [o for o in bpy.data.objects if o not in before]
    emulate_roblox(new)
    for o in new:
        if o.parent is None:
            o.location.x += x
            o.location.y += y
            o.rotation_euler.z += yaw
    return new


def preview(kind):
    clear_scene()
    if kind == "flowers":
        setup_preview_scene((1600, 600), 40)
        names = ["Flowers_Daisy", "Flowers_Poppy", "Flowers_Lavender", "Flowers_Tulip", "Flowers_Bluebell",
                 "Flowers_Wild_Mixed", "GrassTuft_A", "GrassTuft_B", "GrassTuft_C"]
        widths = [3.0, 3.6, 2.0, 2.0, 2.0, 4.0]
        gap = 0.7
        total = sum(widths) + gap * (len(widths) - 1)
        x = -total / 2
        for n, w in zip(names[:6], widths):
            import_at(n, x + w / 2)
            x += w + gap
        for n, x in zip(names[6:], (-5.0, 0.0, 5.0)):
            import_at(n, x, 4.0)
        rng = random.Random(7)
        for i in range(26):
            import_at(rng.choice(["GrassTuft_A", "GrassTuft_C", "GrassTuft_A"]), rng.uniform(-24, 24), rng.uniform(7, 22), rng.uniform(0, 6))
        render(os.path.join(PREV, "flowers_grass_lineup.png"), (0, -19.5, 3.8), (0, 2.0, 0.7), 35)
    elif kind == "rocks":
        setup_preview_scene((1400, 620), 40)
        for n, x in (("Rock_A", -14.0), ("Rock_B", -8.5), ("Rock_C", -1.5), ("Rock_Cluster", 10.5)):
            import_at(n, x)
        rng = random.Random(9)
        for i in range(10):
            import_at(rng.choice(["GrassTuft_A", "GrassTuft_C"]), rng.uniform(-18, 18), rng.uniform(-4, 6), rng.uniform(0, 6))
        for n, x, y in (("Flowers_Daisy", -12.2, -2.2), ("Flowers_Wild_Mixed", 5.0, -3.5), ("Flowers_Bluebell", 15.5, -3.0)):
            import_at(n, x, y)
        render(os.path.join(PREV, "rocks_lineup.png"), (0, -36, 9.0), (0, 0, 2.2), 42)
    elif kind == "lamps":
        setup_preview_scene((1200, 760), 40)
        for n, x in (("Lamp_Post_A", -6.5), ("Lamp_Post_Double", 0.5), ("Lamp_Garden_Short", 6.5)):
            import_at(n, x)
        rng = random.Random(5)
        for i in range(10):
            import_at(rng.choice(["GrassTuft_A", "GrassTuft_C"]), rng.uniform(-12, 12), rng.uniform(-2, 8), rng.uniform(0, 6))
        import_at("Flowers_Lavender", 4.6, -1.4)
        import_at("Flowers_Daisy", -8.6, -1.6)
        render(os.path.join(PREV, "lamps_lineup.png"), (0, -24, 6.5), (0, 0, 5.6), 45)


# ---------------------------------------------------------------------------

def main():
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
    names = [n for n in ASSETS if not only or n in only]
    if "--no-textures" not in args:
        subprocess.check_call(["python3", os.path.join(HERE, "small_textures.py")])
    if "--no-export" not in args:
        for name in names:
            folder_name, fn = ASSETS[name]
            clear_scene()
            objs = fn(name)
            # objects must be unparented, transforms applied (data already in place)
            path = export_asset(name, objs, os.path.join(ROOT, folder_name))
            print("exported", path, [(o.name, tri_count(o)) for o in objs])
    if "--no-verify" not in args:
        verify(names)
    if "--no-preview" not in args:
        os.makedirs(PREV, exist_ok=True)
        kinds = ["flowers", "rocks", "lamps"]
        if "--previews" in args:
            kinds = args[args.index("--previews") + 1].split(",")
        for kind in kinds:
            preview(kind)


if __name__ == "__main__":
    main()
