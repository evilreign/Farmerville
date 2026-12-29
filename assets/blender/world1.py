"""World 1 assets: the meadow valley (cliffs, animal tunnel, gate, buildings, props, poplar).

Run (Blender 5.x as a Python module):
    python assets/blender/world1.py                                  # textures, export, verify, previews
    python assets/blender/world1.py --only W1_CaveMouth --no-preview
Options: --no-export, --no-verify, --no-preview, --fast (small bakes, for iteration),
         --previews tunnel,cliffs,hub,props

Same conventions and baked painterly shaders as buildings.py: 1 metre = 1 stud, origin at the bottom
centre, front faces -Y (Roblox +Z). Files go to assets/World1/W1_<Name>.glb and are placed by
src/server/World/World1.luau.
  W1_CaveMouth  "Void": the swirling black the animals walk out of (its centre is the middle of the
                opening, which the game lines the tunnel up with); "SwirlGlow": wisps the game spins
                slowly in front of it; "Glow": the glowing mushroom caps.
  W1_ZoneGate   "Sign": the blank board the game writes the zone's name on. The opening is
                GATE_OPENING studs wide.
"""
import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
from glb_names import name_single_mesh  # noqa: E402

OUT_DIR = os.path.join(SA.ROOT, "World1")
srgb = SA.srgb
V = B.V
CAVE_HALF, CAVE_SPRING = 8.0, 8.5     # opening: half width, height where the arch starts (top = 16.5)
GATE_OPENING = 44.0


# ---------------------------------------------------------------------------
# Extra paints
# ---------------------------------------------------------------------------

def k_mossrock(N, moss=0.72, scale=0.18):
    """The lilac-grey, moss-topped rock of Rock_A..C, for much bigger pieces."""
    b, b2 = N.brush(scale), N.brush(0.3)
    top = N.maprange(N.nz, -0.6, 0.95)
    v = N.math("ADD", N.math("MULTIPLY", top, 0.8), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb((104, 102, 150)), srgb((180, 176, 210)))
    # soft level strata, so tall faces don't look blank
    wob = N.vnoise(N.obj, 0.12, 2.0)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, 1.5), N.math("MULTIPLY", wob, 7.0)))
    col = N.mix(N.maprange(s, 0.55, 1.0, 0.0, 0.22), col, srgb((92, 90, 140)))
    n = N.vnoise(N.obj, 0.35, 3.0)
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 1.5))
    mv = N.math("ADD", mv, N.math("MULTIPLY", N.math("SUBTRACT", b2, 0.5), 0.5))
    m = N.maprange(mv, moss, moss + 0.07)
    mcol = N.mix(N.math("ADD", N.math("MULTIPLY", b2, 0.9), N.math("MULTIPLY", top, 0.3), clamp=True),
                 srgb((96, 160, 58)), srgb((156, 206, 80)))
    rim = N.math("MULTIPLY", N.maprange(mv, moss - 0.16, moss, 0.0, 0.45), N.math("SUBTRACT", 1.0, m))
    return N.mix(m, N.mix(rim, col, srgb((124, 150, 110))), mcol)


def k_throat(N, y0=-9.0, y1=-3.5, c0=(84, 80, 118), c1=(120, 114, 154)):
    """Tunnel lining: rock at the mouth, pure black further in."""
    return N.mix(N.maprange(N.y, y0, y1), B.k_solid(N, c0, c1, 0.3), srgb((3, 2, 7)))


def k_shroom(N, c0, c1):
    col = B.k_solid(N, c0, c1, 0.8)
    f = N.voronoi(N.obj, 1.6, "F1", 0.9)
    return N.mix(N.maprange(f.outputs["Distance"], 0.26, 0.18), col, srgb((255, 250, 236)))


def k_log(N, c0, c1):
    """Bark with long vertical ridges (logs lie or stand, so it follows the object's own noise)."""
    n = N.vnoise(N.obj, 1.6, 4.0, 0.65)
    return N.mix(N.centred(N.math("ADD", N.math("MULTIPLY", n, 0.7), N.math("MULTIPLY", N.brush(0.6), 0.3)), 2.0),
                 srgb(c0), srgb(c1))


B.KINDS.update(mossrock=k_mossrock, throat=k_throat, shroom=k_shroom, log=k_log)
B.PAINTS.update({
    "mossrock": ("mossrock", dict()),
    "mossrock_bare": ("mossrock", dict(moss=1.15)),
    "throat": ("throat", dict()),
    "void_ring": ("solid", dict(c0=(60, 48, 96), c1=(98, 84, 140), scale=0.4)),
    "cap_blue": ("shroom", dict(c0=(84, 190, 214), c1=(140, 232, 240))),
    "cap_violet": ("shroom", dict(c0=(150, 112, 220), c1=(196, 164, 250))),
    "cap_red": ("shroom", dict(c0=(204, 66, 54), c1=(236, 104, 78))),
    "cap_tan": ("solid", dict(c0=(206, 160, 104), c1=(240, 206, 152), scale=0.6)),
    "shroom_stem": ("solid", dict(c0=(222, 208, 184), c1=(252, 244, 226), scale=0.8)),
    "bark": ("log", dict(c0=(92, 64, 48), c1=(150, 110, 80))),
    "logwall": ("log", dict(c0=(150, 104, 66), c1=(206, 158, 108))),
    "endgrain": ("solid", dict(c0=(206, 162, 108), c1=(240, 206, 152), scale=1.0)),
    "vine": ("solid", dict(c0=(70, 116, 48), c1=(112, 160, 66), scale=1.0)),
    "cloth_cream": ("planks", dict(c0=(238, 226, 200), c1=(252, 244, 224), w=1.6, mode="y", gap=(206, 190, 160), grain=0.3)),
    "flag_red": ("solid", dict(c0=(206, 84, 64), c1=(232, 120, 88), scale=0.4)),
    "wagon_blue": ("planks", dict(c0=(84, 132, 170), c1=(112, 162, 194), w=0.7, mode="h", gap=(54, 88, 118))),
})
B.FINISH["throat"] = dict(ao_amt=0.0, edge_amt=0.0, top=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def blob(k, rng, size, at, key="mossrock", yaw=None, tilt=0.0, bevel=0.09):
    """One chunky boulder (the same generator as Rock_A..C), its flat base at `at`."""
    me = SA.rock_bm(None, rng, size[0], size[1], size[2], npts=rng.randint(11, 13), bevel=min(size) * bevel)
    me.transform(Matrix.Translation(at) @ Matrix.Rotation(rng.uniform(-0.25, 0.25) if yaw is None else yaw, 4, "Z")
                 @ Matrix.Rotation(tilt, 4, "X"))
    n = len(k.bm.faces)
    k.bm.from_mesh(me)
    k.bm.faces.ensure_lookup_table()
    idx = k.mi(key)
    for f in k.bm.faces[n:]:
        f.material_index = idx
    bpy.data.meshes.remove(me)


class InsideKit(B.Kit):
    """A kit seen from the inside: its faces point inwards."""

    def to_object(self, name):
        o = super().to_object(name)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        out = sum((1 if f.normal.dot(f.calc_center_median() - Vector((c.x, f.calc_center_median().y, c.z))) > 0 else -1)
                  for f in bm.faces)
        if out > 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(o.data)
        bm.free()
        o.data.set_sharp_from_angle(angle=math.radians(38))
        return o


def arch(y, half, spring, n=12, z0=0.06):
    pts = [(-half, y, z0)]
    pts += [(math.cos(math.pi - math.pi * i / n) * half, y, spring + math.sin(math.pi - math.pi * i / n) * half)
            for i in range(n + 1)]
    return pts + [(half, y, z0)]


def mushroom(b, x, y, h, r, cap, z=0.0, lean=(0.0, 0.0), glow=False, stem_kit="Rock"):
    p = [V(x + lean[0] * t * t, y + lean[1] * t * t, z + h * t) for t in (0, 0.35, 0.7, 1.0)]
    b.k(stem_kit).tube(p, [r * 0.34, r * 0.25, r * 0.22, r * 0.24], "shroom_stem", sides=10)
    top = p[-1]
    b.k("Glow" if glow else stem_kit).lathe(
        [(0.0, -r * 0.05), (r * 0.8, -r * 0.16), (r, -r * 0.05), (r * 0.93, r * 0.22), (r * 0.62, r * 0.5), (0.0, r * 0.66)],
        18, cap, at=tuple(top))


def vine(b, p0, length, sway, rng):
    """A hanging vine with leaves."""
    p0 = V(p0)
    pts = [p0 + V(math.sin(t * 2.6) * sway, -0.15 * math.sin(t * 3), -length * t) for t in [i / 5 for i in range(6)]]
    b.k("Rock").tube(pts, [0.13, 0.12, 0.1, 0.09, 0.07, 0.04], "vine", sides=5)
    n = int(length * 3.4)
    for i in range(n):
        t = (i + 0.5) / n
        k = min(int(t * 5), 4)
        c = pts[k].lerp(pts[k + 1], t * 5 - k)
        a = rng.uniform(math.pi, 2 * math.pi)
        SA.leaf(b.petals, c, (math.cos(a), math.sin(a) - 0.2, rng.uniform(-0.7, 0.1)), rng.uniform(0.9, 1.4), 0.75, 0.3, 0.2, 2)


# ---------------------------------------------------------------------------
# The animal tunnel
# ---------------------------------------------------------------------------

def build_cave(b):
    rng = b.rng
    kr = b.k("Rock")
    ht = b.kits["Throat"] = InsideKit("Throat")
    ht.loft([arch(y, CAVE_HALF * s, CAVE_SPRING * s) for y, s in ((-9.6, 1.06), (-7, 1.0), (-3, 0.98), (2, 0.97), (9, 0.95))],
            "throat", caps=False)
    ht.loft([arch(9.0, CAVE_HALF * 0.95, CAVE_SPRING * 0.95), arch(9.05, 0.2, 0.2)], "throat", caps=False)
    # arch stones round the mouth: big, irregular, alternately proud
    H, S = CAVE_HALF, CAVE_SPRING
    for s in (-1, 1):
        z = 0.0
        for i in range(3):
            h = (S + 0.6) / 3
            w = 4.4 - 0.35 * i + rng.uniform(-0.3, 0.3)
            blob(kr, rng, (w, 5.0 + rng.uniform(-0.4, 0.6), h * 1.28), (s * (H + w * 0.40), -8.6 + rng.uniform(-0.4, 0.3), z),
                 "mossrock_bare")
            z += h
    n = 9
    for i in range(n):
        a = math.pi * (i + 0.5) / n
        d = V(math.cos(a), 0, math.sin(a))
        size = (4.0, 5.2 + (0.9 if i == n // 2 else rng.uniform(-0.5, 0.4)), (5.4 if i == n // 2 else 4.5))
        me = SA.rock_bm(None, rng, *size, npts=12, bevel=0.4)
        me.transform(B.frame_matrix(V(0, -8.7, S) + d * (H - 0.35), d.cross(V(0, 1, 0)), V(0, 1, 0), d))
        f0 = len(kr.bm.faces)
        kr.bm.from_mesh(me)
        kr.bm.faces.ensure_lookup_table()
        for f in kr.bm.faces[f0:]:
            f.material_index = kr.mi("mossrock_bare" if 1 < i < n - 2 else "mossrock")
        bpy.data.meshes.remove(me)
    # the mound: boulders stacked round and over the throat
    for x, y, z, sx, sy, sz in (
            (-17, 0, 0, 12, 17, 17), (17, 1, 0, 12, 17, 15), (-22, -3, 0, 8, 11, 8), (22.5, -3, 0, 8, 11, 9),
            (-12.5, 2, 12, 10, 15, 10), (12.5, 2, 11.5, 10, 15, 11), (-4.5, 2.5, 17.2, 14, 15, 7.5), (6, 3, 17.4, 13, 14, 6.4),
            (0.5, 5, 22, 12, 11, 5), (-12.6, -2.6, 0, 7.5, 9, 15), (12.6, -2.6, 0, 7.5, 9, 15)):
        blob(kr, rng, (sx, sy, sz), (x, y, z))
    for x, y, r in ((-13.5, -11.0, 3.6), (14.5, -11.2, 3.0), (-20, -9.5, 4.2), (20.5, -9.6, 4.6), (11.8, -12.4, 1.8)):
        blob(kr, rng, (r * 1.2, r, r * 0.75), (x, y, 0), yaw=rng.uniform(0, 6))
    for x, y, h, r, c, lx in ((-11.6, -13.0, 2.6, 1.25, "cap_blue", -0.3), (-10.2, -13.8, 1.5, 0.8, "cap_violet", 0.2),
                              (-13.2, -14.0, 1.2, 0.65, "cap_blue", -0.2), (12.0, -14.4, 2.1, 1.1, "cap_violet", 0.3),
                              (13.7, -13.6, 3.0, 1.4, "cap_blue", 0.3), (10.6, -14.6, 1.1, 0.6, "cap_blue", -0.1)):
        mushroom(b, x, y, h, r, c, lean=(lx, 0), glow=True)
    for i, x in enumerate((-7.0, -5.0, -2.6, 0.9, 3.4, 5.6, 7.4)):
        z = S + math.sqrt(max(H * H - x * x, 1)) + 1.6
        vine(b, (x, -11.6, z), (5.4, 3.0, 2.2, 1.8, 2.8, 3.2, 6.0)[i], rng.uniform(-0.6, 0.6), rng)
    b.extras.append(lambda: void_discs())
    b.tex_size = {"Rock": 2048, "Throat": 256, "Glow": 256}


def void_textures():
    """The void (opaque) and its wisps (see-through): spiral arms on near-black."""
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / (n - 1) * 2 - 1
    r = np.sqrt(x * x + y * y) + 1e-4
    a = np.arctan2(y, x)
    warp = 0.35 * np.sin(3 * a + 5 * r) + 0.2 * np.sin(7 * a - 9 * r)
    arms = 0.5 + 0.5 * np.sin(3 * a + 9.5 * np.log(r + 0.12) + warp)
    arms = np.clip(arms, 0, 1) ** 3
    band = np.clip((r - 0.10) / 0.35, 0, 1) * np.clip((1.02 - r) / 0.35, 0, 1)
    glow = arms * band
    rng = np.random.default_rng(5)
    stars = np.zeros((n, n), np.float32)
    for _ in range(70):
        cx, cy, s = rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), rng.uniform(0.004, 0.011)
        stars += np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * s * s)) * rng.uniform(0.3, 0.9)
    stars = np.clip(stars, 0, 1)
    base = np.array([5, 3, 12], np.float32)
    tint = np.array([64, 40, 116], np.float32)
    star = np.array([176, 160, 236], np.float32)
    rgb = base + tint * (glow * 0.42)[..., None] + star * (stars * 0.55)[..., None]
    wrgb = np.array([112, 84, 190], np.float32) + np.array([70, 90, 60], np.float32) * glow[..., None]
    save_png("w1_void.png", rgb, None)
    save_png("w1_void_swirl.png", wrgb, glow * 84)


def save_png(name, rgb, alpha):
    h, w = rgb.shape[:2]
    out = np.ones((h, w, 4), np.float32)
    out[..., :3] = np.clip(rgb, 0, 255) / 255
    if alpha is not None:
        out[..., 3] = np.clip(alpha, 0, 255) / 255
    img = bpy.data.images.new(name, w, h, alpha=alpha is not None)
    img.pixels.foreach_set(out[::-1].ravel())
    img.filepath_raw = SA.tex(name)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def void_discs():
    out = []
    pts = arch(0, CAVE_HALF * 1.0, CAVE_SPRING * 1.0, 20)
    cz = (CAVE_SPRING + CAVE_HALF) / 2
    for name, yy, tex, alpha in (("Void", -3.4, "w1_void.png", False), ("SwirlGlow", -4.0, "w1_void_swirl.png", True)):
        me = bpy.data.meshes.new(name)
        if name == "Void":
            ring = [(p[0], yy, p[2]) for p in pts]
            R = 9.6
        else:
            R = 7.6
            ring = [(math.cos(2 * math.pi * i / 28) * R, yy, cz + math.sin(2 * math.pi * i / 28) * R) for i in range(28)]
            ring.reverse()
        me.from_pydata(ring, [], [list(range(len(ring)))])
        me.update()
        if me.polygons[0].normal.y > 0:
            me.flip_normals()
        uv = me.uv_layers.new(name="UVMap")
        for li, l in enumerate(me.loops):
            c = me.vertices[l.vertex_index].co
            uv.data[li].uv = (0.5 + c.x / (2 * R), 0.5 + (c.z - cz) / (2 * R))
        o = bpy.data.objects.new(name, me)
        SA.link_obj(o)
        me.materials.append(SA.tex_material("w1_" + name.lower(), SA.tex(tex), alpha=alpha, rough=1.0))
        out.append(o)
    return out


# ---------------------------------------------------------------------------
# Cliffs
# ---------------------------------------------------------------------------

def build_cliff(widths, heights, seedless=None):
    def fn(b):
        rng = b.rng
        k = b.k("Rock")
        total = sum(widths)
        x = -total / 2
        for w, h in zip(widths, heights):
            cx = x + w / 2
            low = h * rng.uniform(0.52, 0.66)
            blob(k, rng, (w * 1.35, 13, low * 1.12), (cx, 0, 0))
            blob(k, rng, (w * 1.18, 11, (h - low) * 1.15), (cx + rng.uniform(-1, 1), 1.4, low * 0.86))
            if rng.random() < 0.6:                              # a ledge
                blob(k, rng, (w * 0.75, 6, h * 0.3), (cx + rng.uniform(-2, 2), -5.0, 0))
            x += w
        for _ in range(4):
            r = rng.uniform(1.8, 3.6)
            blob(k, rng, (r * 1.3, r, r * 0.8), (rng.uniform(-total / 2, total / 2), -8 - rng.uniform(0, 1.5), 0),
                 yaw=rng.uniform(0, 6))
        b.tex_size = {"Rock": 1024}
    return fn


# ---------------------------------------------------------------------------
# The zone gate
# ---------------------------------------------------------------------------

def build_gate(b):
    rng = b.rng
    kr, kw = b.k("Rock"), b.k("Wood")
    half = GATE_OPENING / 2
    for s in (-1, 1):
        for x, y, z, sx, sy, sz in ((half + 5.0, 0, 0, 9.0, 8.5, 9.5), (half + 5.2, 0.2, 8.2, 7.4, 7.2, 7.6),
                                    (half + 9.5, 1.2, 0, 7, 7.5, 6), (half + 6, -4.6, 0, 5, 4, 3.2)):
            blob(kr, rng, (sx, sy, sz), (s * x, y, z))
        px = s * (half + 1.0)
        kw.tube([(px, 0, 0), (px + s * 0.15, 0, 9), (px, 0, 21.5)], [1.15, 1.0, 0.95], "bark", sides=10)
        kw.lathe([(1.25, 0), (1.3, 1.1), (1.05, 1.3)], 10, "stone", at=(px, 0, 0))
        for z in (17.9, 19.6):
            kw.lathe([(1.12, z), (1.2, z + 0.12), (1.2, z + 0.5), (1.12, z + 0.62)], 10, "rope", at=(px, 0, 0), caps=False)
        kw.beam((px - s * 5.4, 0, 18.9), (px, 0, 13.6), 0.7, 0.7, (0, -1, 0), "bark", 0.12)
        # lantern on a bracket
        lx = px - s * 2.4
        kw.beam((px, -0.9, 12.4), (lx, -0.9, 12.4), 0.3, 0.3, (0, -1, 0), "timber", 0.05)
        kw.tube([(lx, -0.9, 12.3), (lx, -0.9, 11.6)], 0.06, "metal", sides=5)
        kw.lathe([(0.0, 1.95), (0.75, 1.5), (0.6, 1.42)], 8, "metal", at=(lx, -0.9, 9.7))
        kw.lathe([(0.62, 0.0), (0.66, 0.18), (0.0, 0.18)], 8, "metal", at=(lx, -0.9, 9.7))
        b.k("Glow").lathe([(0.0, 0.18), (0.5, 0.18), (0.5, 1.42), (0.0, 1.42)], 8, "trim_cream", at=(lx, -0.9, 9.7), caps=False)
    kw.tube([(-half - 4.5, 0, 20.2), (-half * 0.4, 0, 20.9), (half * 0.4, 0, 20.9), (half + 4.5, 0, 20.2)], [1.05, 1.0, 1.0, 1.05],
            "bark", sides=10)
    kw.tube([(-half - 2.5, 0.3, 23.0), (0, 0.3, 23.9), (half + 2.5, 0.3, 23.0)], [0.6, 0.6, 0.6], "bark", sides=8)
    for x in (-15, -7.5, 0, 7.5, 15):
        kw.beam((x, 0.15, 20.9), (x, 0.15, 23.7), 0.55, 0.55, (0, -1, 0), "timber", 0.08)
    # hanging name board
    for x in (-6.6, 6.6):
        kw.tube([(x, -0.6, 20.4), (x, -0.6, 18.9)], 0.13, "rope", sides=6)
    b.k("Wood").box((17.4, 0.55, 5.4), (0, -0.45, 16.3), "timber", 0.15)
    b.k("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "oak", 0.08)
    for i, x in enumerate((-20, -16, -11.5, 11.8, 16.5, 19.6)):
        vine(b, (x, -1.0, 20.3), (3.4, 2.0, 1.6, 1.8, 2.6, 3.6)[i], rng.uniform(-0.4, 0.4), rng)
    b.tex_size = {"Rock": 1024, "Wood": 1024, "Sign": 512, "Glow": 64}


# ---------------------------------------------------------------------------
# Hub buildings
# ---------------------------------------------------------------------------

def build_lodge(b):
    """Ranger's log lodge: round log walls, shingle roof, stone chimney, a deep front porch."""
    kw, ks = b.k("Wood"), b.k("Stone")
    W, D, H, R = 19.0, 12.0, 8.4, 6.2
    B.plinth(b, W + 1.2, D + 1.2, 1.1)
    ks.box((W + 1.2, 5.2, 0.9), (0, -D / 2 - 2.8, 0.42), "stone", 0.15, seg=2)
    kl = b.k("Logs")
    r, z = 0.52, 1.5
    while z < H:
        for y in (-D / 2, D / 2):
            kl.cyl(r, W + 1.9, (-W / 2 - 0.95, y, z), "logwall", sides=8, axis="X")
        for x in (-W / 2, W / 2):
            kl.cyl(r, D + 1.9, (x, -D / 2 - 0.95, z + 0.45), "logwall", sides=8, axis="Y")
        z += 0.92
    top = H + 0.35
    kl.prism([(-D / 2, top), (D / 2, top), (0, top + R)], -W / 2 + 0.1, W / 2 - 0.1, "oak_v", axis="X")
    kl.box((W - 0.4, D - 0.4, H), (0, 0, H / 2 + 0.3), "oak_v", 0.0)
    B.roof_gable(b, "Roof", "shingle_teal", "X", D / 2, -W / 2 - 1.5, W / 2 + 1.5, top, R, 1.3, 9, barge="trim_cream")
    # porch roof on four log posts
    yb, yf = -D / 2 - 0.2, -D / 2 - 5.0
    z0, z1 = 8.9, 7.2
    for i in range(4):
        t0, t1 = i / 4, (i + 1) / 4
        kr = b.k("Roof")
        kr.beam((0, yb + (yf - 0.9 - yb) * t0, z0 + (z1 - z0) * t0 + 0.32), (0, yb + (yf - 0.9 - yb) * t1 - 0.4, z0 + (z1 - z0) * t1 + 0.1),
                W * 0.86, 0.3, (0, 0.3, 1), "shingle_teal", 0.06)
    for x in (-7.6, -2.9, 2.9, 7.6):
        kw.cyl(0.4, z1 - 0.9, (x, yf, 0.8), "bark", sides=8)
        kw.beam((x, yf, z1 - 1.7), (x + (1.1 if x < 0 else -1.1), yf, z1 - 0.2), 0.3, 0.3, (0, -1, 0), "bark", 0.04)
    kw.beam((-8.3, yf, z1 - 0.05), (8.3, yf, z1 - 0.05), 0.5, 0.55, (0, 0, 1), "bark", 0.08)
    for x0, x1 in ((-7.6, -2.9), (2.9, 7.6)):
        for zz in (1.9, 3.1):
            kw.beam((x0, yf, zz), (x1, yf, zz), 0.3, 0.3, (0, -1, 0), "bark", 0.05)
    f = B.wall_frames(W + 1.0, D + 1.0, 0.9)
    B.door(b, f["front"], 0.0, 3.0, 5.7, "door_red", "trim_cream", step=None)
    for x in (-5.4, 5.4):
        B.window(b, f["front"], x, 3.7, 2.3, 2.6, "trim_cream", "shutter_yellow", None)
    for side in ("left", "right"):
        B.window(b, f[side], 0.0, 3.8, 2.4, 2.7, "trim_cream", "shutter_yellow", None)
    for x in (-4.6, 4.6):
        B.window(b, f["back"], x, 3.8, 2.2, 2.5, "trim_cream", "shutter_yellow", None)
    B.chimney(b, "Stone", W / 2 - 3.4, 2.4, 9.0, 17.2, 2.4, 2.2)
    # antler-free trophy board: a painted horseshoe over the door, and a firewood stack
    kw.tube([(math.cos(a) * 0.62, -D / 2 - 0.75, 7.75 + math.sin(a) * 0.75) for a in [math.pi * (-0.32 + 1.64 * i / 10) for i in range(11)]],
            0.13, "brass", sides=6)
    for i in range(3):
        for j in range(5 - i):
            kw.cyl(0.42, 2.3, (W / 2 + 0.95, -2.6 + j * 0.86 + i * 0.43, 0.45 + i * 0.75), "endgrain" if (i + j) % 3 == 0 else "bark",
                   sides=8, axis="X")
    b.tex_size = {"Logs": 1024, "Roof": 1024, "Wood": 1024, "Stone": 512, "Panes": 256}


def build_lookout(b):
    """Timber lookout tower over the meadow gate."""
    kw, ks = b.k("Wood"), b.k("Stone")
    zf = 14.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            ks.box((2.0, 2.0, 1.1), (sx * 4.6, sy * 4.6, 0.5), "stone", 0.18, seg=2)
            kw.beam((sx * 4.6, sy * 4.6, 0.8), (sx * 3.5, sy * 3.5, 21.0), 0.85, 0.85, (0, sy, 0), "timber_v", 0.1)
    for (a, c) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        n = V((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 0)
        for z0, z1 in ((1.8, 7.2), (7.2, 12.6)):
            s0, s1 = 4.6 - 1.1 * z0 / 20.2, 4.6 - 1.1 * z1 / 20.2
            kw.beam(V(a[0] * s0, a[1] * s0, z0), V(c[0] * s1, c[1] * s1, z1), 0.4, 0.35, n, "oak", 0.05)
            kw.beam(V(c[0] * s0, c[1] * s0, z0) + n * 0.2, V(a[0] * s1, a[1] * s1, z1) + n * 0.2, 0.4, 0.35, n, "oak", 0.05)
            kw.beam(V(a[0] * s1, a[1] * s1, z1), V(c[0] * s1, c[1] * s1, z1), 0.5, 0.5, n, "timber", 0.06)
    kw.box((11.4, 11.4, 0.55), (0, 0, zf), "deck", 0.08)
    for s in (-1, 1):
        kw.box((11.8, 0.5, 0.8), (0, s * 5.5, zf - 0.55), "timber", 0.08)
    for s in (-1, 1):                                           # railing
        for ax in (0, 1):
            for z in (1.5, 2.9):
                p0, p1 = V(-5.4, s * 5.4, zf + z), V(5.4, s * 5.4, zf + z)
                if ax:
                    p0, p1 = V(p0.y, p0.x, p0.z), V(p1.y, p1.x, p1.z)
                kw.beam(p0, p1, 0.32, 0.32, (0, 0, 1), "oak", 0.05)
            for i in range(5):
                t = -5.4 + 2.7 * i
                p = (t, s * 5.4) if ax == 0 else (s * 5.4, t)
                kw.box((0.34, 0.34, 3.1), (p[0], p[1], zf + 1.6), "oak_v", 0.05)
    # hipped shingle roof in stepped rings
    kr = b.k("Roof")
    for i in range(6):
        t0, t1 = i / 6, (i + 1) / 6
        a, c = 7.4 * (1 - t0) + 0.3, 7.4 * (1 - t1) + 0.3
        z = 20.6 + 5.4 * t0
        q = math.sqrt(2)
        kr.lathe([(a * q, z), (a * q, z + 0.32), (c * q * 1.0, z + 5.4 / 6 + 0.3)], 4, "shingle_teal", rot=math.pi / 4)
    kw.cyl(0.22, 4.6, (0, 0, 25.8), "timber", sides=8)
    kw.prism([(0.1, 28.4), (4.0, 28.9), (3.1, 29.35), (4.0, 29.9), (0.1, 30.2)], -0.06, 0.06, "flag_red", axis="Y")
    kw.lathe([(0, 0), (0.36, 0.3), (0, 0.66)], 8, "brass", at=(0, 0, 30.3))
    # ladder up the front, through a gap below the deck
    for s in (-1, 1):
        kw.beam((s * 0.95, -7.2, 0), (s * 0.95, -5.7, zf + 3.0), 0.3, 0.4, (0, -1, 0), "oak_v", 0.05)
    for i in range(13):
        z = 1.0 + i * 1.15
        kw.beam((-0.95, -7.2 + 1.5 * z / (zf + 3), z), (0.95, -7.2 + 1.5 * z / (zf + 3), z), 0.26, 0.26, (0, 0, 1), "oak", 0.03)
    b.tex_size = {"Wood": 1024, "Roof": 512, "Stone": 256}


def build_wagon(b):
    """Covered wagon parked in the hub (runs along X)."""
    kw = b.k("Wood")
    kw.box((11.5, 5.2, 0.4), (0, 0, 3.0), "deck", 0.06)
    for s in (-1, 1):
        kw.box((11.7, 0.32, 1.9), (0, s * 2.65, 4.0), "wagon_blue", 0.07)
        kw.box((12.0, 0.42, 0.3), (0, s * 2.7, 5.0), "trim_cream", 0.06)
        kw.box((0.32, 5.2, 1.9), (s * 5.75, 0, 4.0), "wagon_blue", 0.07)
    kw.box((10.5, 0.7, 0.7), (0, 0, 2.5), "timber", 0.08)
    kwh = b.k("Wood")
    for x, R in ((-3.8, 2.1), (3.8, 2.5)):
        kwh.cyl(0.24, 7.0, (x, -3.5, R), "metal", sides=8, axis="Y")
        for s in (-1, 1):
            y = s * 3.35
            M = Matrix.Translation((x, y, R)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            kwh.lathe([(R - 0.42, -0.2), (R, -0.2), (R, 0.2), (R - 0.42, 0.2)], 20, "oak", closed=True, M=M)
            kwh.lathe([(0.0, -0.36), (0.5, -0.36), (0.5, 0.36), (0.0, 0.36)], 10, "timber", M=M)
            for i in range(10):
                a = 2 * math.pi * i / 10
                d = V(math.cos(a), 0, math.sin(a))
                kwh.beam(V(x, y, R) + d * 0.4, V(x, y, R) + d * (R - 0.3), 0.22, 0.18, (0, 1, 0), "oak", 0.0)
    kc = b.k("Cloth")
    n = 12
    prof = lambda sc: [(math.cos(math.pi * i / n) * 2.95 * sc, 5.0 + math.sin(math.pi * i / n) * 4.3 * sc) for i in range(n + 1)]
    xs = [(-6.6, 1.05), (-5.4, 1.0), (-2.7, 0.98), (0, 1.01), (2.7, 0.98), (5.4, 1.0), (6.6, 1.05)]
    outer = [[(x, p[0], p[1]) for p in prof(sc)] for x, sc in xs]
    inner = [[(x, p[0], p[1]) for p in prof(sc * 0.95)] for x, sc in xs]
    rings = [o + list(reversed(i)) for o, i in zip(outer, inner)]
    kc.loft(rings, "cloth_cream", caps=True)
    kw.beam((-5.6, 0, 2.6), (-11.0, 0, 1.0), 0.4, 0.4, (0, 0, 1), "timber", 0.06)
    kw.beam((-10.9, -1.6, 1.05), (-10.9, 1.6, 1.05), 0.32, 0.32, (0, 0, 1), "oak", 0.05)
    b.tex_size = {"Wood": 1024, "Cloth": 512}


# ---------------------------------------------------------------------------
# Meadow props
# ---------------------------------------------------------------------------

def build_log(b):
    """A hollow, mossy fallen log with mushrooms."""
    rng = b.rng
    k = b.k("Rock")
    n, L = 14, 15.0
    rings = []
    for x, r0 in ((-L / 2, 2.35), (-L / 4, 2.2), (0, 2.1), (L / 4, 2.15), (L / 2, 1.95)):
        rings.append([(x + (rng.uniform(-0.7, 0.7) if abs(x) > 7 else 0), math.cos(2 * math.pi * i / n) * r0 * rng.uniform(0.94, 1.05),
                       2.1 + math.sin(2 * math.pi * i / n) * r0 * rng.uniform(0.94, 1.05)) for i in range(n)])
    inner = [[(p[0] * 0.995, p[1] * 0.74, 2.1 + (p[2] - 2.1) * 0.74) for p in ring] for ring in rings]
    path = rings + list(reversed(inner))
    vs = [[k.bm.verts.new(p) for p in ring] for ring in path]
    for i in range(len(vs)):
        a, c = vs[i], vs[(i + 1) % len(vs)]
        for j in range(n):
            f = k.bm.faces.new((a[j], a[(j + 1) % n], c[(j + 1) % n], c[j]))
            f.material_index = k.mi("endgrain" if i in (4, 9) else ("dark" if i > 4 else "bark"))
    k.tube([(2.6, 0.6, 3.9), (3.5, 1.4, 5.8), (3.3, 1.9, 7.2)], [0.75, 0.5, 0.3], "bark", sides=7)
    for x, y, sx, sy in ((-3.6, -0.1, 5.6, 2.9), (1.2, -0.2, 3.4, 2.5), (5.4, 0.1, 3.2, 2.2)):
        blob(k, rng, (sx, sy, 0.7), (x, y, 3.88), "leafy", bevel=0.2)
    for x, y, z, h, r in ((-1.2, -1.6, 3.2, 1.0, 0.6), (-0.3, -1.9, 2.8, 0.8, 0.45), (-5.4, -2.6, 0, 1.6, 0.9), (-6.3, -3.0, 0, 1.0, 0.55)):
        mushroom(b, x, y, h, r, "cap_red", z=z, lean=(0, -0.2))
    b.tex_size = {"Rock": 512}


def build_stump(b):
    rng = b.rng
    k = b.k("Rock")
    n = 14
    ring = lambda r, z, j: [(math.cos(2 * math.pi * i / n) * r * (1 + j * (0.22 if i % 3 == 0 else -0.05)),
                            math.sin(2 * math.pi * i / n) * r * (1 + j * (0.22 if i % 3 == 0 else -0.05)), z) for i in range(n)]
    k.loft([ring(3.3, 0, 1.2), ring(2.5, 1.0, 0.7), ring(2.15, 2.4, 0.2), ring(2.1, 3.3, 0.1)], "bark")
    k.lathe([(1.86, 3.28), (1.86, 3.42), (0, 3.46)], n, "endgrain")
    k.lathe([(1.2, 3.44), (1.2, 3.5), (0.95, 3.5), (0.95, 3.44)], n, "bark", closed=True)
    for a, h, r in ((-1.9, 1.7, 1.0), (-1.35, 1.0, 0.6), (-2.6, 1.2, 0.7), (0.5, 1.3, 0.75)):
        mushroom(b, math.cos(a) * 3.8, math.sin(a) * 3.8, h, r, "cap_tan" if r < 0.7 else "cap_red")
    b.tex_size = {"Rock": 512}


def build_mushrooms(b):
    """A ring of giant meadow mushrooms, taller than the player."""
    for x, y, h, r, c, lx, ly in ((0, 0.6, 8.6, 4.0, "cap_red", 0.6, 0), (-3.9, -0.8, 5.4, 2.5, "cap_tan", -0.6, -0.2),
                                  (3.7, -1.2, 4.4, 2.2, "cap_red", 0.5, -0.3), (1.3, -3.3, 2.4, 1.2, "cap_tan", 0.1, -0.2),
                                  (-2.0, -3.6, 1.7, 0.9, "cap_red", -0.2, -0.1)):
        mushroom(b, x, y, h, r, c, lean=(lx, ly))
    b.tex_size = {"Rock": 512}


def build_fence(b):
    """Split-rail meadow fence, one 12-stud bay (runs along X)."""
    k = b.k("Rock")
    rng = b.rng
    for x in (-6, 6):
        k.tube([(x, 0, 0), (x + rng.uniform(-0.1, 0.1), 0, 2.4), (x, 0, 4.7)], [0.52, 0.46, 0.4], "bark", sides=7)
    for i, z in enumerate((1.3, 2.7, 4.0)):
        dy = 0.35 if i % 2 else -0.35
        k.tube([(-6.8, dy, z + 0.12), (0, dy + rng.uniform(-0.1, 0.1), z - 0.12), (6.8, dy, z + rng.uniform(-0.15, 0.2))],
               [0.24, 0.3, 0.22], "logwall", sides=6)
    b.tex_size = {"Rock": 256}


def build_boulders(b):
    """A valley-edge outcrop that blends the cliffs into the meadow."""
    rng = b.rng
    k = b.k("Rock")
    for x, y, sx, sy, sz in ((0, 1, 10, 8, 10.5), (-7, 0, 8, 7, 6), (6.6, -0.4, 7.5, 7, 7.2), (-3, -5, 5, 4, 3), (3.4, -5.2, 4, 3.4, 2.2),
                             (11.0, -1.6, 4, 4, 3)):
        blob(k, rng, (sx, sy, sz), (x, y, 0))
    b.tex_size = {"Rock": 1024}


BUILDERS = {
    "W1_CaveMouth": (build_cave, 3),
    "W1_Cliff_A": (build_cliff((12, 14, 11), (24, 30, 22)), 21),
    "W1_Cliff_B": (build_cliff((15, 12), (20, 27)), 32),
    "W1_Cliff_C": (build_cliff((10, 13, 13, 10), (26, 21, 31, 25)), 43),
    "W1_Outcrop": (build_boulders, 54),
    "W1_ZoneGate": (build_gate, 7),
    "W1_Lodge": (build_lodge, 8),
    "W1_Lookout": (build_lookout, 9),
    "W1_Wagon": (build_wagon, 10),
    "W1_HollowLog": (build_log, 11),
    "W1_Stump": (build_stump, 12),
    "W1_Mushrooms": (build_mushrooms, 13),
    "W1_RailFence": (build_fence, 14),
}
POPLAR = dict(seed=211, height=44, stems=1, split=0.30, trunk_r=1.0, wiggle=0.3, canopy_z=25, canopy_r=(5.4, 5.4, 18), branches=5,
              twigs=4, clusters=120, card=(5.6, 7.4), lobes=24, lobe_r=1.0, palette="birch", bark="brown", zmin=-0.6)


# ---------------------------------------------------------------------------
# Assemble, export, preview
# ---------------------------------------------------------------------------

def assemble(name):
    fn, seed = BUILDERS[name]
    b = B.Building(name, seed)
    b.extras = []
    fn(b)
    objs = [kit.to_object(n) for n, kit in b.kits.items()]
    if b.mb is not None:
        o = b.mb.build("Leaves", merge=False)
        o.data.materials.append(SA.tex_material("small_foliage", SA.tex("small_foliage.png"), rough=0.9))
        objs.append(o)
    solid = [o for o in objs if o.name != "Leaves"]
    lo = min((v.co.z for o in objs for v in o.data.vertices))
    for o in objs:
        o.data.transform(Matrix.Translation((0, 0, -lo)))
        o.data.update()
    for o in solid:
        size = b.tex_size.get(o.name, 512)
        B.bake_object(o, "%s_%s" % (name.lower(), o.name.lower()), min(size, 256) if B.FAST else size, objs)
    for e in b.extras:
        objs += e()
    return objs


def main():
    args = sys.argv[1:]
    B.OUT_DIR = OUT_DIR
    names = list(BUILDERS) + ["W1_Poplar"]
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
        names = [n for n in names if n in only]
    if "--no-export" not in args:
        for name in names:
            if name == "W1_Poplar":
                import trees as T
                T.clear_scene()
                T.export_asset(name, T.make_asset(name, POPLAR, "tree"), OUT_DIR)
                continue
            B.clear_scene()
            if name == "W1_CaveMouth":
                void_textures()
            objs = assemble(name)
            name_single_mesh(B.export_asset(name, objs))
            print("exported", name, [(o.name, SA.tri_count(o)) for o in objs], flush=True)
    if "--no-verify" not in args:
        B.verify(names)
    if "--no-preview" not in args:
        kinds = ["tunnel", "cliffs", "hub", "props"]
        if "--previews" in args:
            kinds = args[args.index("--previews") + 1].split(",")
        for kind in kinds:
            preview(kind)


def preview(kind):
    B.clear_scene()
    spp = 12 if B.FAST else 32
    at = B.import_at
    if kind == "tunnel":
        SA.setup_preview_scene((1500, 900), spp)
        at("W1_CaveMouth", 0, 0)
        at("W1_Cliff_B", -36, 4)
        at("W1_Cliff_A", 40, 4)
        at("Cow_Holstein", 1, -17, yaw=0.15, folder=os.path.join(SA.ROOT, "Animals"))
        B.figure(9, -20)
        SA.render(os.path.join(SA.PREV, "world1_tunnel.png"), (-8, -62, 13), (0, 0, 11), 34)
    elif kind == "cliffs":
        SA.setup_preview_scene((1700, 760), spp)
        for n, x in (("W1_Cliff_A", -52), ("W1_Cliff_B", -14), ("W1_Cliff_C", 28), ("W1_Outcrop", 66)):
            at(n, x, 0)
        at("W1_Poplar", -30, 14)
        at("W1_Poplar", 7, 16, yaw=1.0)
        B.figure(-34, -14)
        SA.render(os.path.join(SA.PREV, "world1_cliffs.png"), (4, -104, 24), (4, 0, 14), 32)
    elif kind == "hub":
        SA.setup_preview_scene((1700, 900), spp)
        at("W1_ZoneGate", 0, 26)
        at("W1_Lodge", -31, 0, yaw=0.35)
        at("W1_Lookout", 30, 4, yaw=-0.35)
        at("W1_Wagon", 6, -6, yaw=-0.3)
        B.figure(-4, -10)
        SA.render(os.path.join(SA.PREV, "world1_hub_assets.png"), (0, -78, 24), (0, 6, 9), 34)
    elif kind == "props":
        SA.setup_preview_scene((1600, 700), spp)
        for n, x in (("W1_HollowLog", -22), ("W1_Stump", -8), ("W1_Mushrooms", 4), ("W1_RailFence", 19)):
            at(n, x, 0)
        B.figure(11, -3)
        SA.render(os.path.join(SA.PREV, "world1_props.png"), (-1, -42, 13), (-1, 0, 3.6), 36)


if __name__ == "__main__":
    main()
