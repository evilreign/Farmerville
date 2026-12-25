"""Farmerville lasso: a tileable piece of three-strand laid rope and the noose.

Run (Blender 5.x as a Python module, e.g. `uv pip install bpy` into a Python 3.11 venv):
    /tmp/bvenv/bin/python assets/blender/lasso.py              # texture + export + verify + previews
    /tmp/bvenv/bin/python assets/blender/lasso.py --no-preview
Options: --no-texture (reuse the painted PNG), --no-export, --no-verify, --no-preview,
         --previews rope,tiled,loop,honda

Same conventions as small_assets.py: 1 Blender metre = 1 stud, glTF binary, Y-up,
embedded texture, one material per mesh object, a lone mesh named after its file
(glb_names.name_single_mesh), so Studio imports a MeshPart called Lasso_Rope / Lasso_Loop.

Lasso_Rope  1.0 stud long along Blender Y (glTF Z, so Roblox Z after import), 0.2
            across, origin at its centre. Three strands (right-hand lay) turn
            120 + 360 degrees over the stud, so copies placed end to end with no
            rotation meet seamlessly: strand i's end is strand i+1's start, and
            the texture repeats once per stud along every strand. (LAY_EXTRA_TURNS
            = 0 gives a bare 120 degrees, but that lay is so long the strands look
            like three straight cords.)
Lasso_Loop  the noose, lying flat (thin axis vertical), ring centre at the origin,
            2.0 studs across outside. The honda (eye + rawhide seizing) sits on
            Blender +Y (glTF -Z, Roblox -Z), and the tail where the main line
            leaves comes out of it and points outward (+Y) in the ring's plane.
Both use assets/textures/Lasso_Rope.png: hemp fibres along each strand, twisted yarn
ridges, darker grooves with baked ambient occlusion; it tiles in both directions.
"""
import math
import os
import random
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh/mathutils)
import numpy as np
from mathutils import Vector
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from small_assets import (PREV, ROOT, clear_scene, export_asset, render, setup_preview_scene,  # noqa: E402
                          tex, tex_material, tri_count)

OUT = os.path.join(ROOT, "Lasso")
TEX_PATH = tex("Lasso_Rope.png")

# rope cross-section (studs): three round strands, each overlapping its neighbours a little
ROPE_R = 0.1                 # outer radius -> 0.2 across
STRAND_R = 0.05              # each strand's radius
STRAND_D = ROPE_R - STRAND_R  # strand centre distance from the rope's axis
# Lay: strands turn 120 + 360 = 480 degrees per stud. Any 120 + k*360 makes copies meet
# seamlessly with no rotation (strand i's end is strand i+1's start); k = 1 gives a
# 0.75-stud lay (about 3.7 x the diameter, like real rope) so the twist reads clearly.
LAY_EXTRA_TURNS = 1
TWIST = 2 * math.pi / 3 + 2 * math.pi * LAY_EXTRA_TURNS
VISIBLE = 125                # degrees of each strand's surface either side of outward
TEX_W, TEX_H = 256, 1024     # u around a strand, v along one stud of strand


# ---------------------------------------------------------------------------
# Texture: one strand's surface, u = around the strand (0.5 faces outward),
# v = along it (one stud). Periodic in both, so it tiles along the rope.
# ---------------------------------------------------------------------------

def _wrap_blur(a, sigma):
    """Gaussian blur that wraps round both edges (keeps the texture tileable)."""
    H, W = a.shape[:2]
    ky = np.fft.fftfreq(H)[:, None]
    kx = np.fft.fftfreq(W)[None, :]
    g = np.exp(-2 * (math.pi * sigma) ** 2 * (kx ** 2 + ky ** 2))
    if a.ndim == 3:
        return np.stack([np.real(np.fft.ifft2(np.fft.fft2(a[..., c]) * g)) for c in range(a.shape[2])], -1)
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def _periodic_noise(rng, H, W, sigma):
    n = np.array([[rng.random() for _ in range(W)] for _ in range(H)], np.float32)
    n = _wrap_blur(n, sigma)
    n -= n.min()
    return n / max(n.max(), 1e-6)


def groove_ao(phi):
    """Ambient occlusion across a strand from the real cross-section: how close a
    surface point (angle phi from the outward direction) is to the neighbouring strands."""
    c = np.array([STRAND_D, 0.0])
    p = c[None, :] + STRAND_R * np.stack([np.cos(phi), np.sin(phi)], -1)
    dmin = np.full(phi.shape, 9.0)
    for k in (1, 2):
        a = 2 * math.pi * k / 3
        cj = STRAND_D * np.array([math.cos(a), math.sin(a)])
        dmin = np.minimum(dmin, np.linalg.norm(p - cj[None, :], axis=-1) - STRAND_R)
    open_ = np.clip(dmin / 0.035, 0.0, 1.0) ** 0.55      # 0 in the groove, 1 well clear of it
    face = 0.5 + 0.5 * np.cos(phi)                      # outward side sees more sky
    return np.clip(0.28 + 0.62 * open_ + 0.1 * face, 0.0, 1.0)


def paint_texture(path=TEX_PATH):
    rng = random.Random(41)
    H, W = TEX_H, TEX_W
    v = (np.arange(H)[:, None] + 0.5) / H * np.ones((1, W))
    u = (np.arange(W)[None, :] + 0.5) / W * np.ones((H, 1))
    phi = (u - 0.5) * 2 * math.pi

    base = np.array((196, 158, 102), np.float32)
    light = np.array((234, 206, 152), np.float32)
    dark = np.array((132, 96, 56), np.float32)
    # broad colour drift (manila: some yarns more golden, some greyer)
    drift = _periodic_noise(rng, H // 8, W // 8, 1.5)
    drift = np.kron(drift, np.ones((8, 8)))
    drift = _wrap_blur(drift, 4)
    col = base[None, None] * (0.9 + 0.2 * drift[..., None])

    # yarns: diagonal ridges twisted the other way to the lay. Integer frequencies
    # keep them periodic: 4 yarns around the strand, 15 ridges per stud.
    A, B = 4, 15
    ph = (A * u - B * v) % 1.0
    wob = 0.08 * np.sin(2 * math.pi * (u * 2 + v * 3)) + 0.05 * (drift - 0.5)
    ph = (ph + wob) % 1.0
    ridge = np.sin(math.pi * ph) ** 0.7                 # 0 in the crease between yarns, 1 on top
    lit = 0.5 + 0.5 * np.sin(2 * math.pi * ph - 0.6)   # one flank lighter than the other
    yarn = 0.62 + 0.28 * ridge + 0.14 * (lit - 0.5)
    col = col * yarn[..., None]

    # fine fibres: thin light and dark streaks running along the yarns
    # along a ridge A du = B dv, so (du, dv) ~ (B, A): in pixels (B * W, A * H)
    yarn_ang = math.atan2(A * H, B * W)
    acc = np.zeros((H, W), np.float32)
    for _ in range(5200):
        cx, cy = rng.uniform(0, W), rng.uniform(0, H)
        ang = yarn_ang + rng.gauss(0, 0.12)
        if rng.random() < 0.3:
            ang = math.pi / 2 + rng.gauss(0, 0.15)      # some loose fibres straight along the strand
        ln = rng.uniform(14, 60)
        wd = rng.uniform(0.5, 1.3)
        amp = rng.choice((1, 1, -1)) * rng.uniform(0.25, 0.7)
        dx, dy = math.cos(ang), math.sin(ang)
        hx, hy = abs(dx) * ln / 2 + 3, abs(dy) * ln / 2 + 3
        xs = np.arange(int(cx - hx), int(cx + hx) + 1)
        ys = np.arange(int(cy - hy), int(cy + hy) + 1)
        X, Y = np.meshgrid(xs + 0.5 - cx, ys + 0.5 - cy)
        t = np.clip(X * dx + Y * dy, -ln / 2, ln / 2)
        d = np.hypot(X - t * dx, Y - t * dy)
        a = np.clip(1.0 - d / wd, 0, 1) * (1 - (2 * t / ln) ** 2) ** 0.5
        acc[np.ix_(ys % H, xs % W)] += amp * a
    acc = np.clip(acc, -1.2, 1.2)
    pos, neg = np.clip(acc, 0, None)[..., None], np.clip(-acc, 0, None)[..., None]
    col = col + (light[None, None] - col) * np.clip(pos * 0.55, 0, 1)
    col = col + (dark[None, None] - col) * np.clip(neg * 0.6, 0, 1)

    # speckle (tiny fibre ends)
    sp = _periodic_noise(rng, H, W, 0.6)
    col *= (0.93 + 0.14 * sp)[..., None]

    # grooves between strands: ambient occlusion plus a warm brown shadow tint
    ao = groove_ao(phi)
    grooved = col * ao[..., None]
    tint = np.array((96, 66, 38), np.float32)
    col = grooved + (tint[None, None] - grooved) * np.clip(0.55 - ao, 0, 1)[..., None] * 0.8

    img = np.clip(col, 0, 255).astype(np.uint8)
    Image.fromarray(img).save(path)
    print("painted", path, "%dx%d" % (W, H))


# ---------------------------------------------------------------------------
# Geometry: sweep three strands along a path with frames (T, N, B), N x B = T
# ---------------------------------------------------------------------------

class Mesh:
    def __init__(self):
        self.verts, self.faces, self.uvs, self.smooth, self.normals = [], [], [], [], []

    def add_vert(self, p, n=None):
        self.verts.append(tuple(p))
        self.normals.append(n)
        return len(self.verts) - 1

    def face(self, idx, uvs, smooth=True):
        self.faces.append(tuple(idx))
        self.uvs.append(list(uvs))
        self.smooth.append(smooth)

    def build(self, name, mat):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        uvl = me.uv_layers.new(name="UVMap")
        k = 0
        for f, uvs in zip(me.polygons, self.uvs):
            for li, uv in zip(f.loop_indices, uvs):
                uvl.data[li].uv = uv
                k += 1
        me.polygons.foreach_set("use_smooth", self.smooth)
        me.validate()
        me.update()
        # exact surface normals where the sweep knows them (so the ends of a rope
        # piece shade exactly like the start of the next), Blender's elsewhere
        nrm = [tuple(n.normalized()) if n is not None else tuple(v.normal) for n, v in zip(self.normals, me.vertices)]
        me.normals_split_custom_set_from_vertices(nrm)
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def frames_xy(pts):
    """Frames for a path lying in the XY plane (B = +Z, N = B x T)."""
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        T = (b - a).normalized()
        B = Vector((0, 0, 1))
        out.append((T, B.cross(T).normalized(), B))
    return out


def sweep(m, pts, frames, s, scale=1.0, sides=8, theta0=0.0, twist=TWIST, cap_start=False, cap_end=False, cell=None):
    """Three strands round the path. s[k] is the arc length at pts[k] (studs);
    strand i sits at angle theta0 + 2*pi*i/3 + twist * s from N towards B.
    Each strand only gets the part of its round surface that can be seen
    (VISIBLE degrees either side of outward): the rest is buried in its neighbours.
    cell(strand, u) gives the texture u, for a texture with several ropes side by side."""
    cell = cell or (lambda _, u: u)
    sr, sd = STRAND_R * scale, STRAND_D * scale
    half = math.radians(VISIBLE)
    for i in range(3):
        rings = []
        for k, (P, (T, N, B)) in enumerate(zip(pts, frames)):
            th = theta0 + 2 * math.pi * i / 3 + twist * s[k]
            er = N * math.cos(th) + B * math.sin(th)
            et = -N * math.sin(th) + B * math.cos(th)
            c = P + er * sd
            ts = T + et * (sd * twist)   # the strand's own direction (helix)
            ring = []
            for j in range(sides + 1):
                ph = -half + 2 * half * j / sides
                radial = er * math.cos(ph) + et * math.sin(ph)
                g = -er * math.sin(ph) + et * math.cos(ph)  # round the cross-section
                n = g.cross(ts)
                if n.dot(radial) < 0:
                    n = -n
                ring.append(m.add_vert(c + radial * sr, n))
            rings.append(ring)
        us = [cell(i, 0.5 + (-half + 2 * half * j / sides) / (2 * math.pi)) for j in range(sides + 1)]
        for k in range(len(pts) - 1):
            r0, r1 = rings[k], rings[k + 1]
            v0, v1 = s[k], s[k + 1]
            for j in range(sides):
                m.face((r0[j], r0[j + 1], r1[j + 1], r1[j]), ((us[j], v0), (us[j + 1], v0), (us[j + 1], v1), (us[j], v1)))
        for k, out in ((0, -1), (len(pts) - 1, 1)):
            if (k == 0 and not cap_start) or (k == len(pts) - 1 and not cap_end):
                continue
            # flat fan from the rope's centre on its own vertices (keeps the sides' normals)
            T = frames[k][0] * out
            ctr = m.add_vert(pts[k], T)
            ids = [m.add_vert(m.verts[x], T) for x in rings[k]]
            for j in range(sides):
                a, b = ids[j], ids[j + 1]
                e = (Vector(m.verts[a]) - pts[k]).cross(Vector(m.verts[b]) - pts[k])
                tri = (ctr, a, b) if e.dot(T) > 0 else (ctr, b, a)
                m.face(tri, [(cell(i, u), s[k] % 1.0) for u in (0.5, 0.42, 0.58)], smooth=False)


def make_rope(name="Lasso_Rope", mat=None, twist=TWIST, cell=None):
    """Lasso_Rope: 1 stud along +Y, centred on the origin."""
    m = Mesh()
    n = 13   # 480 degrees over 13 segments (the strand helix is only 0.05 out, so that's smooth)
    ys = [-0.5 + k / n for k in range(n + 1)]
    pts = [Vector((0, y, 0)) for y in ys]
    T, B = Vector((0, 1, 0)), Vector((0, 0, 1))
    frames = [(T, B.cross(T), B)] * len(pts)
    sweep(m, pts, frames, [y + 0.5 for y in ys], sides=8, twist=twist, cap_start=True, cap_end=True, cell=cell)
    return m.build(name, mat or tex_material("Lasso_Rope", TEX_PATH, rough=0.9))


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def bezier(p0, p1, p2, p3, t):
    a = 1 - t
    return p0 * a ** 3 + p1 * 3 * a * a * t + p2 * 3 * a * t * t + p3 * t ** 3


LOOP_R = 0.9          # ring centreline radius -> 2.0 across outside
EYE_R = 0.2           # honda eye: centreline radius
EYE_SCALE = 0.8       # honda eye rope is a little thinner (0.16 across)
HONDA = Vector((0, LOOP_R, 0))


def loop_path(arc_segs=66, tail_segs=7):
    """One continuous rope: starts in the seizing under the honda eye, spirals out
    to the ring, goes clockwise (seen from above) once round, passes through the
    eye heading +X and leaves as the tail, turning outward to +Y."""
    pts = []
    a_start = 0.13                # just clockwise of +Y: inside the seizing
    sweep_ang = 2 * math.pi - a_start
    for k in range(arc_segs + 1):
        f = k / arc_segs
        a = math.pi / 2 - a_start - sweep_ang * f   # clockwise
        r = LOOP_R - EYE_R * (1 - smoothstep(f / 0.16))
        pts.append(Vector((math.cos(a) * r, math.sin(a) * r, 0)))
    p0 = pts[-1]
    tail = [bezier(p0, p0 + Vector((0.16, 0, 0)), p0 + Vector((0.27, 0.06, 0)), p0 + Vector((0.29, 0.36, 0)), k / tail_segs)
            for k in range(1, tail_segs + 1)]
    pts += tail
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + (b - a).length)
    return pts, s, len(pts) - len(tail) - 1


def make_loop(name="Lasso_Loop", mat=None, twist=TWIST, cell=None, eye_cell=None, bind_cell=None):
    m = Mesh()
    pts, s, k_honda = loop_path()
    sweep(m, pts, frames_xy(pts), s, sides=7, twist=twist, cap_end=True, cell=cell)
    # honda eye: a ring of thinner rope standing up in the YZ plane round the line
    eye_n = 16
    epts, eframes = [], []
    X = Vector((1, 0, 0))
    for k in range(eye_n + 1):
        b = 2 * math.pi * k / eye_n
        radial = Vector((0, -math.cos(b), math.sin(b)))
        epts.append(HONDA + radial * EYE_R)
        T = Vector((0, math.sin(b), math.cos(b)))
        eframes.append((T, X.cross(T).normalized(), X))
    es = [2 * math.pi * EYE_R * k / eye_n for k in range(eye_n + 1)]
    # a whole number of 120-degree turns round the eye, so its strands close up
    turns = max(1, round(es[-1] * TWIST / (2 * math.pi / 3)))
    sweep(m, epts, eframes, es, scale=EYE_SCALE, sides=5, twist=turns * (2 * math.pi / 3) / es[-1], cell=eye_cell or cell)
    seizing(m, cell=bind_cell or cell)
    return m.build(name, mat or tex_material("Lasso_Loop", TEX_PATH, rough=0.9)), pts, s, k_honda


def seizing(m, sides=12, cell=None):
    """Rawhide-wrapped binding where the eye's leg joins the noose: a short barrel
    round the rope's start, just +X of the eye's bottom. Texture runs round it,
    so the strand fibres read as wound cord."""
    cell = cell or (lambda _, u: u)
    y = LOOP_R - EYE_R
    prof = [(-0.07, 0.0), (-0.065, 0.085), (-0.045, 0.118), (0.08, 0.122), (0.115, 0.114), (0.13, 0.06), (0.132, 0.0)]
    rings = []
    for k, (x, r) in enumerate(prof):
        ring = []
        for j in range(sides + 1):
            a = 2 * math.pi * j / sides
            ring.append(m.add_vert((x + 0.03, y + math.cos(a) * r, math.sin(a) * r)))
        rings.append(ring)
    for k in range(len(prof) - 1):
        for j in range(sides):
            # u along the barrel (uses the yarn ridges as wraps), v round it
            m.face((rings[k][j], rings[k + 1][j], rings[k + 1][j + 1], rings[k][j + 1]),
                   ((cell(0, 0.3 + 0.4 * k / 6), j / sides * 0.6), (cell(0, 0.3 + 0.4 * (k + 1) / 6), j / sides * 0.6),
                    (cell(0, 0.3 + 0.4 * (k + 1) / 6), (j + 1) / sides * 0.6), (cell(0, 0.3 + 0.4 * k / 6), (j + 1) / sides * 0.6)))


# ---------------------------------------------------------------------------
# Export, verify, previews
# ---------------------------------------------------------------------------

ASSETS = {"Lasso_Rope": make_rope, "Lasso_Loop": lambda: make_loop()[0]}


def glb(name):
    return os.path.join(OUT, name + ".glb")


def export(name):
    clear_scene()
    ob = ASSETS[name]()
    path = export_asset(name, [ob], OUT)
    print("exported", path, "%d tris" % tri_count(ob), "%.0f KB" % (os.path.getsize(path) / 1024))


def corner_normals(me):
    try:
        return [Vector(c.vector) for c in me.corner_normals]
    except AttributeError:
        me.calc_normals_split()
        return [Vector(lp.normal) for lp in me.loops]


def verify():
    import json
    import struct
    ok = True
    print()
    print("%-11s %-11s %-26s %-7s %-6s %s" % ("asset", "node/mesh", "size X x Y x Z (Blender)", "tris", "KB", "material / texture"))
    for name in ASSETS:
        path = glb(name)
        data = open(path, "rb").read()
        jlen = struct.unpack_from("<I", data, 12)[0]
        js = json.loads(data[20:20 + jlen])
        nodes = [n.get("name") for n in js["nodes"]]
        meshes = [mm.get("name") for mm in js["meshes"]]
        gmin = js["accessors"][js["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]["min"]
        gmax = js["accessors"][js["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]["max"]
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=path)
        obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        o = obs[0]
        co = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
        lo, hi = co.min(0), co.max(0)
        mats = [mm for mm in o.data.materials if mm]
        imgs = ["%s %dx%d" % (n.image.name, *n.image.size) for mm in mats for n in mm.node_tree.nodes
                if n.type == "TEX_IMAGE" and n.image]
        tris = tri_count(o)
        print("%-11s %-11s %5.3f x %5.3f x %5.3f      %-7d %-6.0f %d mat, %s" % (
            name, "/".join(set(nodes + meshes)), *(hi - lo), tris, os.path.getsize(path) / 1024, len(mats), ", ".join(imgs)))
        print("            glTF POSITION min %s max %s" % (["%.3f" % x for x in gmin], ["%.3f" % x for x in gmax]))
        print("            Blender bbox x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f" % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        ok &= len(obs) == 1 and nodes == [name] and meshes == [name] and len(mats) == 1 and bool(imgs)
        if name == "Lasso_Rope":
            ok &= tris <= 700 and abs((hi - lo)[1] - 1.0) < 1e-4 and abs((hi - lo)[0] - 0.2) < 0.01
            # seam: the end ring (side faces only) must be the start ring moved 1 stud, normals too
            me = o.data
            nrm = corner_normals(me)
            ends = {0: [], 1: []}
            for p in me.polygons:
                if abs(p.normal.y) > 0.9:
                    continue  # caps
                for li in p.loop_indices:
                    w = o.matrix_world @ me.vertices[me.loops[li].vertex_index].co
                    n = (o.matrix_world.to_3x3() @ nrm[li]).normalized()
                    for side, yv in ((0, lo[1]), (1, hi[1])):
                        if abs(w.y - yv) < 1e-5 and math.hypot(w.x, w.z) > 0.055:  # outside the grooves (where strands meet)
                            ends[side].append((w.x, w.z, n))
            worst_p = worst_n = 0.0
            for (x, z, n) in ends[1]:
                gap = min(math.hypot(e[0] - x, e[1] - z) for e in ends[0])
                same = [e for e in ends[0] if math.hypot(e[0] - x, e[1] - z) < gap + 1e-5]
                worst_p = max(worst_p, gap)
                worst_n = max(worst_n, min((e[2] - n).length for e in same))
            print("            tiling seam: %d corner pairs, worst position gap %.6f, worst normal diff %.4f" % (
                len(ends[1]), worst_p, worst_n))
            ok &= worst_p < 1e-4 and worst_n < 0.02
        else:
            ok &= tris <= 4000 and abs((hi - lo)[0] - 2.0) < 0.02
    print("VERIFY", "OK" if ok else "FAILED")
    return ok


def place(name, loc=(0, 0, 0), rz=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb(name))
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.location = Vector(loc)
            o.rotation_euler.z = rz
    return o


def tag_marker(loc, rgb, r=0.02):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc)
    o = bpy.context.active_object
    m = bpy.data.materials.new("mark")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    o.data.materials.append(m)


def preview(kind):
    clear_scene()
    os.makedirs(PREV, exist_ok=True)
    if kind == "rope":
        setup_preview_scene((1000, 640), 32)
        place("Lasso_Rope", (0, 0, 0.1))
        render(os.path.join(PREV, "lasso_rope.png"), (0.95, -0.25, 0.5), (0, 0, 0.1), 50)
    elif kind == "tiled":
        setup_preview_scene((1600, 560), 32)
        for i in range(4):   # end to end along Blender Y: no rotation, 1 stud apart
            place("Lasso_Rope", (0, -1.5 + i, 0.1))
        render(os.path.join(PREV, "lasso_rope_tiled.png"), (1.55, -0.6, 0.75), (0, 0.15, 0.1), 32)
    elif kind == "loop":
        setup_preview_scene((1200, 920), 32)
        place("Lasso_Loop", (0, 0, 0.12))
        _, _, tip = loop_tip()
        # the main line carrying on from the tail tip: rope pieces along +Y
        for i in range(3):
            place("Lasso_Rope", (tip.x, tip.y + 0.5 + i, 0.12))
        render(os.path.join(PREV, "lasso_loop.png"), (1.2, -3.0, 3.6), (0, 0.45, 0), 38)
    elif kind == "honda":
        setup_preview_scene((1100, 820), 40)
        place("Lasso_Loop", (0, 0, 0.12))
        _, _, tip = loop_tip()
        place("Lasso_Rope", (tip.x, tip.y + 0.5, 0.12))
        render(os.path.join(PREV, "lasso_honda.png"), (-0.75, 0.15, 0.75), (0.08, 0.95, 0.1), 42)


def loop_tip():
    pts, s, k = loop_path()
    return pts, s, pts[-1]


def main():
    args = sys.argv[1:]
    if "--no-texture" not in args:
        paint_texture()
    if "--no-export" not in args:
        os.makedirs(OUT, exist_ok=True)
        for name in ASSETS:
            export(name)
        pts, s, k = loop_path()
        print("loop: tail tip (Blender) %.3f %.3f %.3f, tail length past the honda %.3f, rope length %.3f" % (
            pts[-1].x, pts[-1].y, pts[-1].z, s[-1] - s[k] - 0.0, s[-1]))
    if "--no-verify" not in args:
        verify()
    if "--no-preview" not in args:
        kinds = ["rope", "tiled", "loop", "honda"]
        if "--previews" in args:
            kinds = args[args.index("--previews") + 1].split(",")
        for kind in kinds:
            preview(kind)


if __name__ == "__main__":
    main()
