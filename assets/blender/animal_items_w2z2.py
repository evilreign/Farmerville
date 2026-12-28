"""What the animals of World 2's zone 2 (the Ice Age giants and the dodo) give, all in ONE file. Each item is its animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z2.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z2.py --draft      # small quick bake into /tmp/goods_w2z2
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z2.glb and assets/textures/animal_items_w2z2.png. A pack like animal_items.py, whose
export it uses; the locks of hair and their texture come from animal_items_fur.py. The heads and bodies are sculpted: one
smooth skin over soft shapes (the distance fields of zone6_common.py), coloured point by point (`skin`), so that a face
has the lines of its animal in assets/blender/<species>.py and its colours run into each other.
"""
import math
import os
import sys
from contextlib import contextmanager

import bpy  # noqa: F401, I001  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_fur as F  # noqa: E402
import animal_items_milk as K  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import zone6_common as Z  # noqa: E402

TAU, GOLDEN, UP = math.tau, F.GOLDEN, F.UP
sol, curve, ball, blob = A.sol, A.curve, A.ball, K.blob
blade, tuft = F.blade, F.tuft
smin, step, mix, cone_, oval_ = Z.smin, Z.smoothstep, Z.mix, Z.sd_roundcone, Z.sd_ellipsoid


def hair(c0, c1):
    return ("hair", dict(c0=c0, c1=c1))


def k_skin(N, grain=0.16):
    """The colour each point of a sculpted skin carries, a little uneven like brushed paint."""
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "tint"
    n = N.vnoise(N.obj, 3.0, 2.0)
    v = N.math("ADD", 1 - grain / 2, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), grain * 2))
    return N.mix(1.0, at.outputs["Vector"], N.combine(v, v, v), blend="MULTIPLY")


B.KINDS["skin"] = k_skin
PAINTS = {
    "z2_skin": ("skin", dict()),
    "z2_eye": sol((26, 20, 22), (40, 31, 32)),
    "z2_line": sol((52, 36, 34), (70, 50, 46)),
    "z2_nose": sol((38, 31, 33), (62, 52, 54)),
    "z2_claw": sol((222, 200, 160), (252, 240, 212), 2),
    "z2_claw_d": sol((52, 44, 42), (84, 72, 66), 2),
    # dodo
    "z2_amber": sol((196, 120, 34), (240, 176, 70)),
    "z2_tongue": sol((196, 92, 94), (226, 128, 122)),
    "z2_iris": sol((238, 220, 160), (252, 240, 196)),
    "z2_grey": hair((126, 126, 134), (204, 204, 212)),
    "z2_grey_d": hair((104, 104, 113), (172, 172, 182)),
    "z2_plume": hair((226, 218, 200), (255, 252, 240)),
    "z2_leg": sol((226, 164, 48), (250, 200, 92), 2),
    "z2_egg": ("blotch", dict(c0=(252, 240, 212), c1=(238, 220, 182), scale=1.6, at=0.5, soft=0.3)),
    "z2_pan": sol((214, 154, 44), (252, 210, 100), 2),
    "z2_pan_d": sol((156, 102, 30), (198, 142, 52), 2),
    "z2_silt": sol((150, 116, 78), (186, 150, 106), 3),
    # procoptodon
    "z2_tan": hair((214, 158, 96), (252, 216, 154)),
    "z2_tan_l": hair((232, 186, 124), (255, 236, 190)),
    "z2_hide": sol((246, 220, 178), (255, 240, 210), 2),
    "z2_hide_d": sol((206, 156, 106), (232, 188, 138), 2),
    "z2_cord": sol((176, 58, 44), (216, 92, 66), 3),
    # andrewsarchus
    "z2_bris": hair((46, 35, 31), (122, 90, 66)),
    "z2_bris_d": hair((34, 26, 25), (82, 61, 49)),
    "z2_bris_l": hair((92, 68, 50), (184, 144, 104)),
    "z2_ruff": hair((150, 108, 70), (222, 178, 128)),
    # megatherium
    "z2_rug": hair((112, 68, 42), (184, 126, 80)),
    "z2_rug_l": hair((138, 90, 56), (212, 158, 108)),
    "z2_coat": hair((92, 68, 52), (164, 128, 96)),
    "z2_coat_l": hair((122, 92, 68), (200, 162, 122)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06 if paint[0] in ("hair", "skin") else 0.2, edge_r=0.03) for key, paint in PAINTS.items()})
FEATHER = ((0, 0.55), (0.3, 0.95), (0.62, 1.0), (1, 0.35))


# ---------------------------------------------------------------------------
# Sculpting
# ---------------------------------------------------------------------------

def col(*c):
    return np.array(c, float) / 255


def turned(heading=0.0, pitch=0.0, roll=0.0):
    """Looking along -Y, then nose down by `pitch` and round to the viewer's left by `heading` degrees."""
    return Matrix.Rotation(math.radians(-heading), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Y")


def into(M):
    """The function that takes points into the space of M (which may scale evenly), and that scale."""
    m = np.array(M.inverted())
    return (lambda P: P @ m[:3, :3].T + m[:3, 3]), M.to_scale().x


def join(k, *ds):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k)
    return d


def tube_(P, pts, radii, flat=(1, 1, 1)):
    f = np.array(flat, float)
    return Z.sd_polyline(P * f, np.array([tuple(p) for p in pts], float) * f, np.array(radii, float), 0.4)[0]


def thinned(V_, faces, share, keep):
    """Fewer triangles where the shape is plain; `keep(P)` is 1 where all of them stay (a face)."""
    me = bpy.data.meshes.new("thin")
    me.from_pydata(V_.tolist(), [], faces.tolist())
    o = bpy.data.objects.new("thin", me)
    SA.link_obj(o)
    mod = o.modifiers.new("thin", "DECIMATE")
    mod.ratio = share
    if keep:
        group = o.vertex_groups.new(name="thin")
        for i, w in enumerate(np.clip(1 - keep(V_), 0, 1).tolist()):
            group.add([i], w, "REPLACE")
        mod.vertex_group, mod.vertex_group_factor = "thin", 4.0
    done = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    P, tris = np.array([tuple(v.co) for v in done.vertices]), [list(f.vertices) for f in done.polygons]
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    return P, tris


def sculpt(k, sdf, lo, hi, h, paint, share=1.0, keep=None):
    """The smooth skin where `sdf` is 0, each point coloured by paint(P, N)."""
    V_, faces = Z.surface_nets(sdf, np.array(lo, float), np.array(hi, float), h)[:2]
    V_ = Z.laplacian_smooth(V_, faces, 3)
    if share < 1:
        V_, faces = thinned(V_, faces, share, keep)
    else:
        faces = faces.tolist()
    e = h * 0.3
    N_ = np.stack([sdf(V_ + np.eye(3)[i] * e) - sdf(V_ - np.eye(3)[i] * e) for i in range(3)], 1)
    N_ /= np.maximum(np.linalg.norm(N_, axis=1), 1e-9)[:, None]
    c = np.clip(paint(V_, N_), 0, 1)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    layer = k.bm.verts.layers.float_vector.get("tint") or k.bm.verts.layers.float_vector.new("tint")
    vs = [k.bm.verts.new(p) for p in V_.tolist()]
    for v, q in zip(vs, c.tolist()):
        v[layer] = q
    slot = k.mi("z2_skin")
    for f in faces:
        k.bm.faces.new([vs[i] for i in f]).material_index = slot


def touch(sdf, p, d, lift=0.0):
    """Where the line from p along d meets the skin."""
    p, d = np.array(tuple(p), float), np.array(tuple(d), float)
    d /= np.linalg.norm(d)
    for _ in range(80):
        s = float(sdf(p[None])[0])
        if abs(s) < 5e-4:
            break
        p = p + d * s * 0.8
    return Vector(p - d * lift)


@contextmanager
def placed(k, M):
    """Everything made inside is moved by M."""
    k.bm.verts.ensure_lookup_table()
    n = len(k.bm.verts)
    yield
    k.bm.verts.ensure_lookup_table()
    for v in k.bm.verts[n:]:
        v.co = M @ v.co


def flat(P, c):
    return np.tile(np.asarray(c, float), (len(P), 1))


def line(k, pts, r, key="z2_line"):
    pts = curve(pts, 3)
    n = len(pts) - 1
    k.tube(pts, [r * min(1, 0.35 + 3 * min(i / n, 1 - i / n)) for i in range(n + 1)], key, 6)


def eye(k, at, r, out, iris=None):
    """A dark eye with one highlight, set in a coloured ring if given."""
    at, out = Vector(at), Vector(out).normalized()
    if iris:
        ball(k, r * 1.55, at - out * r * 0.82, iris, 14, 9)
    ball(k, r, at, "z2_eye", 14, 9)
    glint = (out + UP * 0.42 + out.cross(UP).normalized() * (0.25 if out.x > 0 else -0.05)).normalized()
    blob(k, at + glint * r * 0.97, (r * 0.3, r * 0.3, r * 0.1), "label", 9, 5, glint.to_track_quat("Z", "Y").to_matrix())


# ---------------------------------------------------------------------------
# A roll of fur
# ---------------------------------------------------------------------------

def fur_roll(k, rng, c, half, R, turns, thick, fur, inner, seam, around, across, length, w, start=-2.2, skip=None, shaggy=0.09):
    """Fur side out round the X axis, the skin side showing at the ends. `skip(d)` leaves locks out."""
    c = Vector(c)

    def spiral(t):
        return 0.1 + (R - 0.1 - thick / 2) * t, TAU * turns * t + start

    def way(a):
        return Vector((0, math.sin(a), -math.cos(a)))
    rows = 44
    rings, edge = [], []
    for i in range(rows + 1):
        r, a = spiral(i / rows)
        d = way(a)
        rings.append([c + d * q + UP * 0 + Vector((x, 0, 0)) for q, x in ((r - thick * 0.42, -half), (r - thick * 0.42, half), (r + thick * 0.42, half), (r + thick * 0.42, -half))])
        edge.append(d * (r + thick * 0.4))
    k.loft(rings, inner)
    for s in (-1, 1):
        k.tube([c + p + Vector((s * half, 0, 0)) for p in edge[1:rows - int(rows / turns * 0.9)]], thick * 0.16, seam, 4)
        k.lathe([(0, -0.02), (R * 0.86, -0.02), (R * 0.86, 0.02), (0, 0.02)], 20, seam, M=Matrix.Translation(c + Vector((s * (half - 0.05), 0, 0))) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.lathe([(0, -half + 0.05), (R * 0.97, -half + 0.05), (R, 0), (R * 0.97, half - 0.05), (0, half - 0.05)], 22, fur[0], M=Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    for i in range(around):
        for j in range(across):
            a = start + TAU * (turns - (i + 0.5 * (j % 2)) / around)
            if skip and skip(way(a)):
                continue
            x = (2 * (j + 0.5) / across - 1) * (half - 0.04) + rng.uniform(-0.03, 0.03)
            pts = []
            turn = length / R * rng.uniform(0.85, 1.15)
            sway = rng.uniform(-0.12, 0.12)
            for f, up in ((-0.12, -0.3), (0.2, 0.2), (0.5, 0.65), (0.77, 0.95), (1, 1.15)):
                d = way(a + f * turn)
                pts.append(c + d * (R + up * shaggy) + Vector((x + sway * math.sin(2.6 * f) + x * 0.05 * f, 0, 0)))
            blade(k, pts, w * rng.uniform(0.88, 1.12), way(a + 0.5 * turn), fur[(i * 2 + j) % 3 == 0], 0.3)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def dodo_egg(k, rng):
    """A great pale egg in a gold miner's pan, and the dodo sitting in there with it, arms and legs round it."""
    k.lathe([(0, 0), (0.86, 0), (1.18, 0.34), (1.27, 0.36), (1.28, 0.42), (1.2, 0.44), (1.13, 0.4), (0.84, 0.1), (0, 0.1)], 32, "z2_pan")
    k.lathe([(0, 0.1), (0.95, 0.16), (0.93, 0.22), (0, 0.26)], 24, "z2_silt")
    for x, y, r in ((-0.86, -0.42, 0.12), (0.12, -0.98, 0.1), (0.9, -0.3, 0.1)):
        ball(k, r, (x, y, 0.32), "goldy", 8, 5, 0.75)
    A.egg(k, 1.72, "z2_egg", Matrix.Translation((0, -0.26, 0.16)) @ Matrix.Rotation(math.radians(5), 4, "X"), 28, 18)

    head = Matrix.Translation((0.16, 0.16, 2.42)) @ turned(42, 12) @ Matrix.Scale(1.06, 4)
    loc, sc = into(head)

    def face(H):
        q = H * np.array((1.0, 1, 1))
        skull = oval_(q, (0, 0.02, 0.02), (0.29, 0.33, 0.33))
        root = cone_(q, (0, -0.16, -0.05), (0, -0.52, -0.08), 0.245, 0.185)
        horn = oval_(q, (0, -0.74, -0.03), (0.185, 0.27, 0.215))
        hook = tube_(q, [(0, -0.84, -0.03), (0, -0.965, -0.14), (0, -1.0, -0.26), (0, -0.985, -0.36)], (0.13, 0.1, 0.06, 0.018))
        low = cone_(q, (0, -0.1, -0.2), (0, -0.8, -0.215), 0.15, 0.09)
        return join(0.06, join(0.13, join(0.16, skull, root), horn, low), hook)

    body = [(0, 0.5, 0.95)]

    def bird(P):
        b = oval_(P, body[0], (0.74, 0.6, 0.72))
        neck = tube_(P, curve([(0, 0.55, 1.3), (0.1, 0.5, 1.8), (0.15, 0.28, 2.28)], 3), np.linspace(0.42, 0.235, 7))
        return join(0.06, join(0.25, b, neck), face(loc(P)) * sc)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        grey = mix(flat(P, col(138, 138, 146)), col(172, 172, 180), step(-0.4, 0.8, N[:, 2]))
        skin = mix(flat(P, col(168, 164, 162)), col(226, 214, 160), step(-0.16, -0.42, y))
        skin = mix(skin, col(196, 194, 194), 0.7 * step(0.05, 0.25, z) * step(-0.5, -0.2, y))
        horn = mix(flat(P, col(66, 54, 50)), col(98, 82, 74), step(0.3, 1.0, N[:, 2]))
        c = mix(skin, horn, step(0.028, -0.028, y + 0.535 + 0.22 * (z + 0.05)))
        bare = step(0.02, -0.02, y + 0.0 - 0.10 * np.cos((z + 0.05) * 5) + 0.75 * np.maximum(z - 0.14, 0)) * (P[:, 2] > 1.85)
        return mix(grey, c, bare)
    sculpt(k, bird, (-1.05, -1.1, 0.1), (1.05, 1.35, 3.05), 0.05, paint, 0.23, lambda P: 0.7 * step(0.08, 0.0, face(loc(P))) * step(0.15, 0.0, loc(P)[:, 1]))

    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.8, -0.2, 0.08), (-s, 0.12, 0), 0.0)
            out = Vector((s, -0.35, 0.05))
            eye(k, at - out.normalized() * 0.005, 0.056, out, "z2_iris")
            mouth = [touch(face, (s * 0.6, y, z), (-s, 0, 0), 0.004) for y, z in ((-0.03, -0.27), (-0.1, -0.2), (-0.25, -0.175), (-0.45, -0.19), (-0.65, -0.205), (-0.83, -0.2))]
            line(k, mouth, 0.02)
            line(k, [touch(face, (s * 0.6, y, z), (-s, 0, 0), 0.0) for y, z in ((-0.5, 0.0), (-0.475, -0.05), (-0.46, -0.1))], 0.022)
    # feathers: body, neck and hood
    inv = head.inverted()

    def lay(p, d, key, L, w):
        q = touch(bird, p, d)
        if (q - Vector((0, -0.26, 1.0))).length < 0.66:
            return
        h = inv @ q
        if q.z > 1.85 and h.y < 0.12 - 0.55 * max(0, h.z - 0.14):
            return
        n = -Vector(d).normalized()
        down = Vector((0, 0.35, -1)) if q.z < 2.2 else head.to_3x3() @ Vector((h.x * 0.2, 0.9, -0.75))
        tuft(k, q, n, down, L * rng.uniform(0.9, 1.1), w, 0.035 if L > 0.3 else 0.075, key, 0.22, shape=FEATHER)
    for i in range(118):
        z = 1 - 2 * (i + 0.5) / 118
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        if z < 0.75:
            lay(Vector(body[0]) + Vector((d.x * 1.3, d.y * 1.3, d.z * 1.1)), -d, "z2_grey_d" if i % 3 == 0 else "z2_grey", 0.34, 0.135)
    for j in range(5):
        for i in range(11):
            a = TAU * (i + 0.5 * (j % 2)) / 11
            z = 1.62 + 0.13 * j
            c = Vector((0.09, 0.5 - 0.1 * max(0, j - 1), z))
            d = Vector((math.cos(a), math.sin(a), 0))
            lay(c + d * 0.9, -d, "z2_grey_d" if (i + j) % 3 == 0 else "z2_grey", 0.24, 0.1)
    for i in range(26):
        z = 1 - 1.1 * (i + 0.5) / 26
        q = math.sqrt(1 - z * z)
        d = head.to_3x3().normalized() @ Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        lay(head.translation + d * 0.7, -d, "z2_grey_d" if i % 3 else "z2_grey", 0.24, 0.1)
    # stubby wings round the egg, with a few pale flight feathers
    for s in (-1, 1):
        arm = curve([(s * 0.6, 0.5, 1.38), (s * 0.86, 0.08, 1.2), (s * 0.74, -0.42, 1.02)], 4)
        r = [0.2, 0.22, 0.22, 0.21, 0.2, 0.18, 0.16, 0.13, 0.09]

        def wing(P, arm=arm, r=r):
            return tube_(P, arm, r)
        lo = [min(p[i] for p in arm) - 0.32 for i in range(3)]
        hi = [max(p[i] for p in arm) + 0.32 for i in range(3)]
        sculpt(k, wing, lo, hi, 0.07, lambda P, N: flat(P, col(150, 150, 158)), 0.6)
        for i in range(4):
            f = arm[6] + Vector((s * 0.05, 0, 0.1 - 0.075 * i))
            t = Vector((s * (0.42 + 0.03 * i), -0.93 + 0.05 * i, 1.0 - 0.17 * i))
            out = (Vector((t.x, t.y + 0.26, 0))).normalized()
            blade(k, [f, f.lerp(t, 0.4) + out * 0.12, f.lerp(t, 0.75) + out * 0.09, t], 0.085, out, "z2_plume", 0.35, FEATHER)
        for j, (t, m) in enumerate(((0, 6), (2, 6), (4, 6), (6, 5))):
            p, d = arm[t], (arm[t + 1] - arm[t]).normalized()
            for i in range(m):
                a = TAU * (i + 0.5 * (j % 2)) / m
                n = d.to_track_quat("Z", "Y") @ Vector((math.cos(a), math.sin(a), 0))
                if n.x * s > -0.3:
                    tuft(k, p + n * r[t] * 0.96, n, d - UP * 0.2, 0.34, 0.13, 0.03, "z2_grey_d" if (i + j) % 3 == 0 else "z2_grey", 0.22, shape=FEATHER)
        # legs and feet over the front of the pan
        k.tube(curve([(s * 0.52, 0.2, 0.42), (s * 0.84, -0.4, 0.38), (s * 0.72, -0.92, 0.5)], 3), [0.13, 0.12, 0.11, 0.1, 0.1, 0.105, 0.12], "z2_leg", 10)
        for a, L in ((-30, 0.3), (0, 0.36), (30, 0.3)):
            b = Vector((s * 0.72, -0.92, 0.5))
            q = Vector((math.sin(math.radians(a + s * 8)), -math.cos(math.radians(a)) * 0.7, 0.5)).normalized()
            k.tube(curve([b, b + q * L * 0.55, b + q * L], 3), [0.09, 0.085, 0.08, 0.08, 0.075, 0.065, 0.05], "z2_leg", 8)
            A.cone(k, b + q * L * 0.93, b + q * (L + 0.13), 0.05, "z2_claw_d", 1, 7)
    # the curly tail
    for i in range(7):
        a = math.radians(-54 + 18 * i)
        out = Vector((math.sin(a), 0.22, math.cos(a) * 0.75)).normalized()
        side = Vector((math.cos(a), 0, -math.sin(a))) * (1 if i >= 3 else -1)
        b = Vector((0.1 + math.sin(a) * 0.1, 0.9, 1.24))
        L = 0.62 + 0.1 * (i % 2)
        pts = curve([b, b + out * L * 0.5, b + out * L + side * 0.05, b + out * L * 1.12 + side * 0.22, b + out * L * 0.92 + side * 0.33], 2)
        n = len(pts) - 1
        blade(k, pts, 0.105, (0, -1, 0.2), "z2_plume", 0.5, [(j / n, (0.5, 0.75, 0.95, 1, 1, 0.95, 0.85, 0.6, 0.2)[j]) for j in range(n + 1)], 4)


def procoptodon_fur(k, rng):
    """The giant short-faced kangaroo with a fat roll of its fur stuffed into the pouch."""
    head = Matrix.Translation((0, -0.1, 2.14)) @ turned(18, 2) @ Matrix.Scale(1.34, 4)
    loc, sc = into(head)

    def face(H):
        skull = oval_(H, (0, 0.03, 0.1), (0.33, 0.36, 0.27))
        jaw = oval_(H, (0, -0.02, -0.16), (0.345, 0.35, 0.29))
        muzzle = oval_(H, (0, -0.28, -0.1), (0.235, 0.26, 0.3))
        chin = oval_(H, (0, -0.32, -0.31), (0.19, 0.19, 0.13))
        return join(0.06, join(0.12, skull, jaw, muzzle), chin)

    def body(P):
        d = join(0.3, oval_(P, (0, 0.2, 0.72), (0.7, 0.62, 0.7)), cone_(P, (0, 0.18, 1.05), (0, 0.02, 1.72), 0.5, 0.33))
        m = P * np.array((1, 1, 1.0))
        m = np.stack([np.abs(m[:, 0]), m[:, 1], m[:, 2]], 1)
        thigh = oval_(m, (0.62, 0.1, 0.44), (0.28, 0.5, 0.42))
        d = smin(d, thigh, 0.12)
        foot = cone_(m * np.array((1, 1, 1.35)), (0.66, 0.2, 0.17), (0.7, -0.92, 0.15), 0.15, 0.135)
        d = smin(d, foot, 0.08)
        tail = tube_(P, curve([(0, 0.55, 0.45), (0.25, 0.98, 0.22), (0.72, 1.08, 0.16), (1.12, 0.8, 0.13)], 3), np.linspace(0.32, 0.1, 10))
        return smin(d, tail, 0.12)

    def arms(P):
        m = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        return tube_(m, curve([(0.4, 0.05, 1.52), (0.74, -0.16, 1.42), (0.66, -0.58, 1.42), (0.42, -0.88, 1.36)], 3), (0.24, 0.23, 0.21, 0.19, 0.175, 0.165, 0.155, 0.145, 0.14, 0.13))

    def whole(P):
        return smin(join(0.16, body(P), face(loc(P)) * sc), arms(P), 0.07)

    def paint(P, N):
        H = loc(P)
        x, y, z = P.T
        c = mix(flat(P, col(184, 134, 92)), col(136, 92, 62), step(0.1, 0.7, y + 0.25 * N[:, 1]))
        c = mix(c, col(222, 186, 142), step(0.35, 0.05, np.abs(x)) * step(-0.05, -0.3, y) * (z > 0.3) * (z < 1.6))
        far = tuple(np.array((0.7, -1.0, 0.1)))
        c = mix(c, col(92, 64, 48), step(0.42, 0.1, np.linalg.norm(np.stack([np.abs(x), y, z], 1) - far, axis=1)))
        c = mix(c, col(92, 64, 48), step(0.3, 0.12, np.linalg.norm(np.stack([np.abs(x), y, z], 1) - np.array((0.4, -0.95, 1.34)), axis=1)))
        f = mix(flat(P, col(190, 142, 98)), col(232, 200, 156), step(-0.12, -0.34, H[:, 2]) * step(0.2, -0.1, H[:, 1]))
        f = mix(f, col(236, 206, 164), 0.9 * step(-0.38, -0.5, H[:, 1]) * step(0.0, -0.12, H[:, 2]))
        f = mix(f, col(140, 98, 66), step(0.24, 0.38, H[:, 2]))
        f = mix(f, col(110, 76, 54), 0.6 * step(0.14, 0.05, np.abs(H[:, 0])) * step(0.05, 0.2, H[:, 2]))
        return mix(c, f, step(1.6, 1.78, z) * step(0.5, 0.2, H[:, 1]))
    sculpt(k, whole, (-1.3, -1.35, -0.1), (1.45, 1.5, 2.9), 0.055, paint, 0.235, lambda P: 0.5 * step(0.1, 0.0, face(loc(P))) * step(0.4, 0.1, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.52, -0.8, 0.1), (-s * 0.5, 0.8, 0), 0.0)
            out = Vector((s * 0.55, -1, 0.05))
            eye(k, at - out.normalized() * 0.042, 0.082, out)
            line(k, [touch(face, (s * x, -0.9, z), (0, 1, 0), 0.003) for x, z in ((0, -0.262), (0.06, -0.268), (0.12, -0.268), (0.175, -0.255))], 0.014)
            lean = Matrix.Rotation(math.radians(s * 12), 3, "Y") @ Matrix.Rotation(math.radians(s * 14), 3, "Z")
            blob(k, (s * 0.235, 0.09, 0.5), (0.125, 0.075, 0.3), "z2_ear", 14, 10, lean)
            blob(k, (s * 0.232, 0.045, 0.5), (0.08, 0.05, 0.23), "z2_ear_l", 12, 9, lean)
        # the nose: a broad black shield
        for z, size in ((0.065, (0.135, 0.075, 0.07)), (0.0, (0.085, 0.06, 0.075))):
            blob(k, touch(face, (0, -0.9, z), (0, 1, 0), -0.015), size, "z2_nose", 16, 9)
        for s in (-1, 1):
            p = touch(face, (0, -0.9, 0.065), (0, 1, 0), -0.015)
            blob(k, p + Vector((s * 0.062, -0.062, -0.022)), (0.026, 0.014, 0.018), "z2_eye", 8, 6)
        line(k, [touch(face, (0, -0.9, z), (0, 1, 0), 0.003) for z in (-0.03, -0.12, -0.26)], 0.013)
    # the roll, tied with a cord
    c = Vector((0, -0.62, 0.98))
    fur_roll(k, rng, c, 0.84, 0.4, 2.2, 0.15, ("z2_tan", "z2_tan_l"), "z2_hide", "z2_hide_d", 11, 14, 0.46, 0.088, start=2.2, skip=lambda d: d.y > 0.55 or d.z < -0.8)
    for x in (-0.09, 0.09):
        k.tube([c + Vector((x, math.sin(a) * 0.485, -math.cos(a) * 0.485)) for a in [TAU * i / 24 for i in range(24)]], 0.05, "z2_cord", 6, closed=True)
    # the pouch it is stuffed into: a deep pocket with a rolled, pale lip
    pc = np.array((0, -0.4, 0.62))

    def brim(P):
        return 0.8 + 0.5 * P[:, 0] ** 2

    def pocket(P):
        return np.maximum(oval_(P, tuple(pc), (0.74, 0.76, 0.6)), P[:, 2] - brim(P))
    sculpt(k, pocket, (-0.9, -1.3, -0.1), (0.9, 0.5, 1.25), 0.06, lambda P, N: mix(flat(P, col(206, 160, 112)), col(240, 210, 166), step(0.1, 0.75, P[:, 2])), 0.25)
    lip = []
    for i in range(17):
        a = math.radians(188 + 164 * i / 16)
        p = np.array((1.0 * math.cos(a), pc[1] + 1.0 * math.sin(a), 0.8 + 0.5 * (0.6 * math.cos(a)) ** 2))
        lip.append(touch(lambda P: oval_(P, tuple(pc), (0.74, 0.76, 0.6)), p, (-math.cos(a), -math.sin(a), 0), -0.02))
    k.tube(lip, 0.07, "z2_hide", 8)
    for s in (-1, 1):
        for j in (-1, 1):  # two long claws over the roll, and one big toe
            b = Vector((s * 0.4 + j * 0.055, -0.88, 1.35))
            k.tube(curve([b, b + Vector((-s * 0.05, -0.17, -0.05)), b + Vector((-s * 0.08, -0.2, -0.24))], 3), [0.066, 0.064, 0.06, 0.052, 0.042, 0.028, 0.01], "z2_claw_d", 7)
        k.tube(curve([(s * 0.7, -0.96, 0.13), (s * 0.7, -1.16, 0.13), (s * 0.7, -1.32, 0.03)], 3), [0.09, 0.092, 0.085, 0.075, 0.06, 0.04, 0.012], "z2_claw_d", 9)


def elk_milk(k, rng):
    """A wide jug that is an Irish elk, its great palmed antlers standing up from the brim."""
    prof = K.smooth([(0, 0), (0.6, 0), (0.7, 0.08), (0.86, 0.45), (0.88, 0.8), (0.76, 1.22), (0.64, 1.5), (0.7, 1.78)])
    top = [(0.74, 1.83), (0.72, 1.88), (0.64, 1.87), (0.6, 1.74), (0, 1.72)]

    def jug(P):
        r = np.hypot(P[:, 0], P[:, 1])
        return r - np.interp(P[:, 2], [p[1] for p in prof], [p[0] for p in prof])
    head = Matrix.Translation((0, -0.6, 1.52)) @ turned(0, 48) @ Matrix.Scale(1.12, 4)
    loc, sc = into(head)

    def face(H):
        skull = oval_(H, (0, 0.03, 0), (0.27, 0.31, 0.27))
        brow = cone_(H, (0, -0.08, 0.0), (0, -0.62, -0.1), 0.245, 0.15)
        cheek = oval_(H, (0, -0.1, -0.14), (0.2, 0.32, 0.2))
        end = oval_(H, (0, -0.7, -0.12), (0.155, 0.16, 0.14))
        chin = oval_(H, (0, -0.62, -0.23), (0.105, 0.15, 0.07))
        return join(0.05, join(0.14, skull, brow, cheek, end), chin)

    def elk(P):
        front = np.maximum(np.maximum(jug(P) + 0.02, P[:, 1] + 0.3), np.maximum(np.abs(P[:, 0]) - 0.6, np.maximum(0.5 - P[:, 2], P[:, 2] - 1.72)))
        return smin(front, face(loc(P)) * sc, 0.1)

    def coat(P, N):
        a = np.abs(np.arctan2(P[:, 0], -P[:, 1]))
        c = mix(flat(P, col(172, 98, 54)), col(122, 68, 42), step(1.0, 1.8, P[:, 2]) * 0.5)
        c = mix(c, col(104, 60, 40), step(0.32, 0.12, P[:, 2]))
        edge = 0.62 + 0.1 * np.sin(P[:, 2] * 7)
        return mix(c, col(240, 214, 174), step(edge + 0.16, edge - 0.16, a) * step(0.16, 0.36, P[:, 2]) * step(1.35, 1.0, P[:, 2]))

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        c = mix(flat(P, col(166, 98, 56)), col(112, 66, 42), step(0.17, 0.02, np.abs(x)) * step(-0.05, 0.1, z) * step(-0.7, -0.4, y))
        c = mix(c, col(236, 206, 164), step(-0.1, -0.26, z))
        e = np.linalg.norm(np.stack([np.abs(x), y, z], 1) - np.array((0.24, -0.17, 0.05)), axis=1)
        c = mix(c, col(236, 200, 154), 0.85 * step(0.17, 0.1, e))
        c = mix(c, col(240, 214, 176), step(-0.56, -0.7, y) * step(0.02, -0.08, z))
        return mix(coat(P, N), c, step(0.03, -0.03, face(H)))
    layer_lathe(k, prof[::2] + prof[-1:] + top, 34, coat)
    sculpt(k, elk, (-0.75, -1.7, 0.4), (0.75, -0.1, 2.1), 0.042, paint, 0.45, lambda P: step(0.05, 0.0, face(loc(P))) * step(-0.35, -0.6, loc(P)[:, 1]))
    k.lathe([(0, 1.76), (0.655, 1.77), (0.67, 1.83), (0.4, 1.92), (0, 1.94)], 28, "milk")
    k.lathe([(0.58, 0), (0.72, 0.01), (0.75, 0.08), (0.7, 0.14), (0.58, 0.14)], 32, "z2_hoof", closed=True)
    for a, r0, low in ((-14, 0.11, 1.12), (9, 0.09, 1.42)):  # over the brim
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        K.run(k, [d * q + UP * z for q, z in ((0.55, 1.83), (0.68, 1.9), (0.73, 1.78), (0.66, 1.5), (K.reach(prof, low) + 0.01, low))], r0, 1.2)
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.8, -0.2, 0.05), (-s, 0.1, 0), 0.0)
            out = Vector((s, -0.55, 0.45))
            eye(k, at - out.normalized() * 0.045, 0.088, out)
            blob(k, (s * 0.058, -0.86, -0.075), (0.024, 0.014, 0.018), "z2_eye", 8, 6)
            line(k, [touch(face, (s * x, y, z), (-s * 1.0, dy, 0.0), 0.003) for x, y, z, dy in ((0.6, -0.5, -0.2, 0), (0.6, -0.62, -0.205, 0), (0.5, -0.8, -0.2, 0.3))] + [touch(face, (0, -1.1, -0.2), (0, 1, 0), 0.003)], 0.014)
        blob(k, (0, -0.79, -0.06), (0.118, 0.09, 0.085), "z2_nose", 14, 9)
        blob(k, (0, -0.815, -0.12), (0.06, 0.06, 0.07), "z2_nose", 12, 8)
    for s in (-1, 1):
        ear = Matrix.Translation((s * 0.36, -0.52, 1.66)) @ Matrix.Rotation(s * math.radians(76), 4, "Y") @ Matrix.Rotation(math.radians(-10), 4, "X")
        with placed(k, ear):
            blob(k, (0, 0, 0.24), (0.14, 0.055, 0.29), "z2_elk", 14, 10)
            blob(k, (0, -0.035, 0.24), (0.09, 0.04, 0.22), "z2_ear_l", 12, 9)

    # the antlers
    def antler(P):
        beam = tube_(P, curve([(0.19, -0.62, 1.78), (0.34, -0.55, 1.98), (0.62, -0.42, 2.1), (0.86, -0.36, 2.22)], 3), (0.105, 0.09, 0.085, 0.085, 0.085, 0.09, 0.095, 0.1, 0.1, 0.09))
        Q = P - np.array((0.9, -0.36, 2.34))
        a = math.radians(-34)
        R = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
        Q = Q @ R
        Q[:, 1] += 0.35 * Q[:, 0] ** 2 + 0.35 * Q[:, 2] ** 2
        palm = oval_(Q, (0, 0, 0), (0.4, 0.085, 0.27))
        d = smin(beam, palm, 0.1)
        tines = [((0.3, -0.58, 1.95), (0.36, -0.8, 2.1), (0.36, -0.88, 2.32)), ((0.66, -0.36, 2.32), (0.57, -0.4, 2.6), (0.48, -0.42, 2.88)), ((0.86, -0.36, 2.48), (0.83, -0.4, 2.8), (0.76, -0.44, 3.1)),
                 ((1.04, -0.34, 2.54), (1.08, -0.4, 2.83), (1.05, -0.46, 3.1)), ((1.14, -0.34, 2.42), (1.27, -0.42, 2.55), (1.32, -0.48, 2.78)), ((1.1, -0.34, 2.22), (1.25, -0.4, 2.22), (1.36, -0.46, 2.32))]
        for t in tines:
            d = smin(d, tube_(P, curve(t, 3), (0.095, 0.09, 0.083, 0.075, 0.066, 0.055, 0.04)), 0.07)
        return d

    def horn(P, N):
        c = mix(flat(P, col(122, 82, 54)), col(178, 132, 88), step(1.9, 2.3, P[:, 2]))
        return mix(c, col(244, 226, 190), step(2.56, 2.86, P[:, 2] + 0.35 * np.maximum(P[:, 0] - 1.12, 0) * 3 + 0.9 * np.maximum(-P[:, 1] - 0.72, 0) * 3))
    for s in (-1, 1):
        flip = np.array((s, 1, 1))
        sculpt(k, lambda P: antler(P * flip), (min(s * 0.02, s * 1.55), -1.05, 1.6), (max(s * 0.02, s * 1.55), -0.1, 3.3), 0.042, lambda P, N: horn(P * flip, N), 0.4)
        k.lathe([(0.09, -0.04), (0.15, -0.02), (0.15, 0.03), (0.09, 0.05)], 14, "z2_hoof", closed=True, M=Matrix.Translation((s * 0.2, -0.61, 1.8)) @ Vector((s * 0.6, 0.25, 0.8)).to_track_quat("Z", "Y").to_matrix().to_4x4())
    blob(k, (0, 0.8, 1.16), (0.13, 0.1, 0.2), "z2_ear_l", 14, 9, Matrix.Rotation(math.radians(22), 3, "X"))  # a scut behind


def layer_lathe(k, prof, sides, paint):
    """A lathe coloured point by point."""
    before = len(k.bm.verts)
    k.lathe(prof, sides, "z2_skin")
    k.bm.verts.ensure_lookup_table()
    vs = k.bm.verts[before:]
    P = np.array([tuple(v.co) for v in vs])
    c = np.clip(paint(P, np.zeros_like(P)), 0, 1)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    layer = k.bm.verts.layers.float_vector.get("tint") or k.bm.verts.layers.float_vector.new("tint")
    k.bm.verts.ensure_lookup_table()
    for v, q in zip(k.bm.verts[before:], c.tolist()):
        v[layer] = q


def andrewsarchus_hair(k, rng):
    """A stout hand broom of coarse mane; you hold it by the neck of the beast itself, which would rather you did not."""
    head = Matrix.Translation((0.2, 0.06, 2.2)) @ turned(38, 3) @ Matrix.Scale(1.12, 4)
    loc, sc = into(head)

    def gape(H):
        """The open mouth: a wedge that starts at the corner of the lips, below the eye."""
        f = np.maximum(-0.3 - H[:, 1], 0)
        return (np.abs(H[:, 2] + 0.2 + 0.3 * f) - 0.03 - 0.23 * f) * 0.95 + 8 * np.maximum(H[:, 1] + 0.3, 0)

    def face(H):
        skull = oval_(H, (0, 0.05, 0.05), (0.36, 0.36, 0.3))
        cheek = join(0.06, oval_(H, (0.27, -0.05, -0.1), (0.19, 0.3, 0.25)), oval_(H, (-0.27, -0.05, -0.1), (0.19, 0.3, 0.25)))
        snout = cone_(H * np.array((0.88, 1, 1.08)), (0, -0.15, -0.02), (0, -0.8, -0.1), 0.3, 0.2)
        nose = oval_(H, (0, -0.9, -0.06), (0.19, 0.14, 0.13))
        lip = join(0.05, oval_(H, (0.13, -0.8, -0.18), (0.13, 0.2, 0.12)), oval_(H, (-0.13, -0.8, -0.18), (0.13, 0.2, 0.12)))
        jaw = cone_(H * np.array((0.85, 1, 1)), (0, -0.08, -0.3), (0, -0.76, -0.55), 0.24, 0.15)
        brow = join(0.02, oval_(H, (0.2, -0.27, 0.2), (0.14, 0.12, 0.06)), oval_(H, (-0.2, -0.27, 0.2), (0.14, 0.12, 0.06)))
        d = join(0.05, join(0.1, skull, cheek, snout), join(0.05, nose, lip), jaw, brow)
        return -smin(-d, gape(H), 0.04)

    def neck(P):
        return tube_(P, curve([(0.0, 0.02, 1.15), (0.05, 0.1, 1.55), (0.16, 0.2, 2.0)], 3), np.linspace(0.45, 0.54, 7))

    def beast(P):
        return smin(np.maximum(neck(P), 1.12 - P[:, 2]), face(loc(P)) * sc, 0.12)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        c = mix(flat(P, col(132, 104, 80)), col(232, 198, 150), step(0.04, -0.2, z) * step(-0.7, -0.35, y))
        c = mix(c, col(74, 56, 48), step(0.06, 0.24, z + 0.12 * (np.abs(x) < 0.12)))
        c = mix(c, col(66, 53, 50), step(-0.42, -0.7, y))
        c = mix(c, col(34, 28, 30), step(0.03, 0.0, oval_(H, (0, -0.93, -0.03), (0.17, 0.14, 0.1))))
        c = mix(c, col(134, 46, 48), step(0.035, 0.012, np.abs(gape(H))) * step(-0.3, -0.36, y))
        n = mix(flat(P, col(120, 88, 62)), col(160, 122, 86), step(0.3, -0.5, N[:, 1]))
        return mix(n, c, step(0.06, -0.06, face(H)))
    sculpt(k, beast, (-1.35, -1.4, 1.0), (1.0, 1.0, 2.95), 0.045, paint, 0.25, lambda P: 0.75 * step(0.1, 0.0, face(loc(P))))
    with placed(k, head):
        blob(k, (0, -0.56, -0.41), (0.12, 0.26, 0.045), "z2_tongue", 14, 8, Matrix.Rotation(math.radians(18), 3, "X"))
        for s in (-1, 1):
            at = touch(face, (s * 0.24, -1.2, 0.1), (0, 1, 0), 0.0)
            g = np.array(at)
            out = Vector([float(face((g + e)[None])[0] - face((g - e)[None])[0]) for e in np.eye(3) * 0.03]).normalized()
            out = (out + Vector((s * 0.1, -0.25, 0))).normalized()
            eye(k, at + out * 0.012, 0.064, out, "z2_amber")
            blob(k, touch(face, (s * 0.075, -1.5, -0.04), (0, 1, 0), 0.0), (0.035, 0.014, 0.028), "z2_eye", 10, 7)
            # the big fangs, above and below, and one shearing tooth behind them
            for x, y, z, h, r in ((0.17, -0.82, -0.25, -0.27, 0.062), (0.17, -0.55, -0.2, -0.12, 0.062), (0.12, -0.8, -0.5, 0.2, 0.05)):
                p = Vector((s * x, y, z))
                k.tube([p - UP * h * 0.2, p + UP * h * 0.4 + Vector((s * 0.012, -0.01, 0)), p + UP * h + Vector((0, 0.03, 0))], [r, r * 0.82, 0.008], "z2_claw", 9)
            lean = Matrix.Rotation(math.radians(s * 30), 3, "Y") @ Matrix.Rotation(math.radians(s * 20), 3, "Z")
            with placed(k, Matrix.Translation((s * 0.29, 0.06, 0.24)) @ lean.to_4x4()):
                blob(k, (0, 0, 0.1), (0.12, 0.055, 0.2), "z2_ear_d", 12, 9)
                blob(k, (0, -0.033, 0.09), (0.072, 0.036, 0.135), "z2_ear_l", 10, 8)
    # the shaggy coat: from the brow back over the crown, and all round the neck, lying flat like a wolf's
    H = head.to_3x3().normalized()
    back, side = H @ Vector((0, 1, 0)), H @ Vector((1, 0, 0))
    for i in range(16):
        x, y = ((i * 0.618) % 1 * 2 - 1) * 0.2, -0.08 + 0.4 * i / 15
        q = touch(beast, head @ Vector((x, y, 0.8)), -(H @ UP))
        tuft(k, q, H @ Vector((x, 0.2, 1)), back - UP * 0.15, 0.32 * rng.uniform(0.85, 1.2), 0.11, 0.07, ("z2_bris", "z2_bris_d", "z2_bris_l")[i % 3], 0.3, curl=rng.uniform(-0.06, 0.06))
    for row, (z, m, L) in enumerate(((2.4, 16, 0.44), (2.22, 18, 0.46), (2.04, 20, 0.42), (1.86, 20, 0.4), (1.7, 20, 0.34), (1.54, 20, 0.18))):
        for i in range(m):
            a = TAU * (i + 0.5 * (row % 2)) / m
            d = Vector((math.cos(a), math.sin(a), 0))
            c = Vector((0.06 + 0.12 * (z - 1.5), 0.1 + 0.14 * (z - 1.5), z))
            q = touch(beast, c + d * 1.3, -d)
            h = head.inverted() @ q
            if (q - c).length > 0.9 or (h.y < -0.02 and float(face(np.array(h)[None])[0]) < 0.03):
                continue
            key = ("z2_bris", "z2_bris_d", "z2_bris")[(i + row) % 3] if d.y > -0.35 else ("z2_ruff", "z2_bris_l", "z2_ruff")[(i + row) % 3]
            tuft(k, q, d, back * 0.5 - UP if z > 1.75 else -UP, L * rng.uniform(0.85, 1.2), 0.13, 0.07, key, 0.3, curl=rng.uniform(-0.08, 0.08))
    # the band that holds the broom together
    k.lathe([(0.3, 1.06), (0.47, 1.07), (0.52, 1.13), (0.52, 1.31), (0.47, 1.37), (0.3, 1.37)], 28, "leather", closed=True)
    for z in (1.12, 1.31):
        k.tube(A.ring(0.525, (0, 0, z), 26), 0.04, "goldy", 7, closed=True)
    # the bristles
    k.lathe([(0, 1.2), (0.42, 1.2), (0.5, 0.8), (0.66, 0.12), (0, 0.12)], 20, "z2_bris_d")
    m = 110
    for i in range(m):
        a = i * GOLDEN
        q = 1 if i < 74 else math.sqrt((i - 73.5) / (m - 74)) * 0.9
        d = Vector((math.cos(a), math.sin(a) * 0.92, 0))
        w = Vector((-d.y, d.x, 0)) * rng.uniform(-0.06, 0.06)
        r = rng.uniform(0.95, 1.06)
        foot = rng.uniform(0.0, 0.1)
        blade(k, [d * 0.42 * q + UP * 1.14, d * 0.56 * q * r + UP * 0.8, d * 0.74 * q * r + w + UP * 0.38, d * 0.86 * q * r + w * 1.6 + UP * foot], 0.085 if q == 1 else 0.11, d if q > 0.1 else (0, -1, 0),
              "z2_bris_l" if i % 5 == 0 else "z2_bris_d" if i % 3 == 0 else "z2_bris", 0.7, ((0, 0.55), (0.35, 0.8), (0.7, 1.0), (1, 0.25)), 3 if q < 1 else 5)


def megatherium_fur(k, rng):
    """The giant ground sloth and its rug: a fat shaggy roll held in both arms, the loose half spilling to the ground."""
    head = Matrix.Translation((0.05, -0.12, 2.3)) @ turned(30, 8) @ Matrix.Scale(1.28, 4)
    loc, sc = into(head)

    def face(H):
        skull = oval_(H, (0, 0.05, 0), (0.33, 0.4, 0.33))
        snout = cone_(H * np.array((1, 1, 1.0)), (0, -0.12, -0.01), (0, -0.66, -0.06), 0.28, 0.215)
        end = np.maximum(oval_(H, (0, -0.68, -0.07), (0.225, 0.26, 0.225)), -(H[:, 1] + 0.86))
        jaw = cone_(H, (0, -0.05, -0.2), (0, -0.6, -0.22), 0.2, 0.12)
        return join(0.1, skull, snout, end, jaw)

    def whole(P):
        m = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        d = join(0.3, oval_(P, (0, 0.3, 0.95), (0.86, 0.5, 0.95)), oval_(P, (0, 0.2, 1.68), (0.64, 0.4, 0.42)))
        d = smin(d, oval_(m, (0.62, 0.2, 0.28), (0.34, 0.5, 0.3)), 0.15)
        d = smin(d, face(loc(P)) * sc, 0.18)
        arm = tube_(m, curve([(0.52, 0.2, 1.68), (0.82, -0.28, 1.66), (0.72, -0.8, 1.46), (0.6, -1.0, 1.2)], 3), (0.3, 0.29, 0.28, 0.26, 0.25, 0.235, 0.215, 0.2, 0.18, 0.15))
        return smin(d, arm, 0.08)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        c = mix(flat(P, col(104, 74, 52)), col(140, 102, 70), step(-0.3, 0.8, N[:, 2]))
        c = mix(c, col(74, 54, 44), step(-0.78, -0.98, P[:, 1]) * step(0.35, 0.5, np.abs(P[:, 0])) * (P[:, 2] < 1.5))
        f = mix(flat(P, col(226, 188, 142)), col(110, 86, 76), step(-0.42, -0.72, y))
        e = np.linalg.norm(np.stack([np.abs(x), y, z], 1) - np.array((0.26, -0.24, 0.1)), axis=1)
        f = mix(f, col(74, 54, 46), 0.75 * step(0.15, 0.07, e))
        return mix(c, f, step(0.03, -0.03, face(H)) * step(0.1, -0.04, y))
    sculpt(k, whole, (-1.3, -1.35, -0.12), (1.3, 1.2, 3.0), 0.06, paint, 0.13, lambda P: 0.7 * step(0.1, 0.0, face(loc(P))) * step(0.1, -0.1, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.9, -0.28, 0.1), (-s, 0.12, 0), 0.0)
            out = Vector((s, -0.7, 0.1))
            eye(k, at - out.normalized() * 0.036, 0.074, out)
            blob(k, touch(face, (s * 0.082, -1.4, 0.02), (0, 1, 0), 0.0), (0.046, 0.014, 0.048), "z2_eye", 10, 7)
            line(k, [touch(face, (s * 0.7, y, z), (-s, dy, 0), 0.002) for y, z, dy in ((-0.36, -0.26, 0), (-0.46, -0.2, 0), (-0.62, -0.19, 0), (-0.78, -0.21, 0.1))] + [touch(face, (s * 0.04, -1.4, -0.215), (0, 1, 0), 0.0)], 0.016)
            blob(k, (s * 0.33, 0.06, 0.1), (0.07, 0.09, 0.11), "z2_ear_d", 10, 7)
    # its coat
    inv = head.inverted()

    def lay(p, d, L, w, key):
        q = touch(whole, p, d)
        h = inv @ q
        if (face(np.array([tuple(h)]))[0] < 0.05 and h.y < 0.02) or (q.y < 0.0 and q.z < 1.4) or q.z < 0.12:
            return
        n = -Vector(d).normalized()
        flow = Vector((n.x * 0.3, 0.15 if q.y > -0.2 else -0.5, -1))
        if n.z > 0.7:
            flow = Vector((n.x * 0.4, 1, -0.2))
        if h.length < 0.5:
            if L > 0.33:
                return
            flow = head.to_3x3() @ Vector((h.x * 0.6, 0.9, -0.8))
        tuft(k, q, n, flow, L * rng.uniform(0.85, 1.2), w, 0.06 if L > 0.33 else 0.035, key, 0.28, curl=rng.uniform(-0.06, 0.06))
    for i in range(108):
        z = 1 - 1.85 * (i + 0.5) / 108
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        lay(Vector((0, 0.4, 1.05)) + Vector((d.x * 1.5, d.y * 1.4, d.z * 1.4)), -d, 0.52, 0.15, "z2_coat_l" if i % 3 == 0 else "z2_coat")
    for i in range(22):  # the haunches
        a = math.radians(-10 + 200 * (i % 11 + 0.5 * (i // 11)) / 10.5)
        d = Vector((math.cos(a), math.sin(a), 0))
        lay(Vector((0, 0.25, 0.36 + 0.24 * (i // 11))) + d * 1.6, -d, 0.36, 0.13, "z2_coat_l" if i % 3 == 0 else "z2_coat")
    for i in range(46):
        z = 1 - 1.7 * (i + 0.5) / 46
        q = math.sqrt(1 - z * z)
        d = head.to_3x3().normalized() @ Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        lay(head.translation + d * 0.9, -d, 0.32, 0.085, "z2_coat_l" if i % 2 == 0 else "z2_coat")
    for s in (-1, 1):  # shaggy arms
        arm = curve([(s * 0.52, 0.2, 1.68), (s * 0.82, -0.28, 1.66), (s * 0.72, -0.8, 1.46), (s * 0.6, -1.0, 1.2)], 3)
        for t in (1, 3, 5, 7):
            p, d = arm[t], (arm[t + 1] - arm[t]).normalized()
            for i in range(7):
                a = TAU * (i + 0.5 * (t % 4 == 1)) / 7
                n = d.to_track_quat("Z", "Y") @ Vector((math.cos(a), math.sin(a), 0))
                if n.z > -0.75:
                    tuft(k, p + n * (0.295 - 0.017 * t), n, d - UP * 0.35, 0.46 * rng.uniform(0.85, 1.15), 0.145, 0.05, "z2_coat_l" if (i + t) % 3 == 0 else "z2_coat", 0.28)
        for j in (-1, 0, 1):  # three long curved claws
            b = Vector((s * 0.6 + j * 0.125, -1.02, 1.24))
            tip = curve([b + Vector((0, 0.08, 0.02)), b + Vector((0, -0.16, -0.02)), b + Vector((-s * 0.02, -0.23, -0.32)), b + Vector((-s * 0.05, -0.12, -0.6))], 4)
            k.tube(tip, [0.078, 0.08, 0.08, 0.076, 0.07, 0.062, 0.057, 0.051, 0.044, 0.036, 0.027, 0.018, 0.006], "z2_claw", 7)
    # the rug
    c, half, R = Vector((0, -0.56, 0.94)), 1.2, 0.44
    fur_roll(k, rng, c, half, R, 2.4, 0.15, ("z2_rug", "z2_rug_l"), "z2_hide", "z2_hide_d", 8, 14, 0.66, 0.12, start=2.2, shaggy=0.12, skip=lambda d: d.y > 0.6 or d.z < -0.3)
    path = curve([(0, c.y - R * 0.86, c.z + 0.05), (0, c.y - R * 1.0, c.z - 0.3), (0, c.y - R * 1.06, c.z - 0.64), (0, c.y - R * 1.35, 0.08), (0, c.y - R * 1.8, 0.05)], 4)
    ways = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        ways.append((p, d, Vector((0, d.z, -d.y))))
    for key, lo, hi in (("z2_rug", -0.01, 0.04), ("z2_hide", -0.055, -0.01)):
        k.loft([[p + Vector((x, 0, 0)) + n * u for x, u in ((-half, hi), (half, hi), (half, lo), (-half, lo))] for p, d, n in (ways if key == "z2_rug" else ways[:-4])], key)

    def along(t):  # the rug's face, t from the roll to its end, and on along the ground
        f = min(t, 1) * (len(path) - 1)
        i = min(int(f), len(path) - 2)
        over = max(0, t - 1) * 1.3
        n = ways[i][2].lerp(ways[i + 1][2], f - i).normalized()
        return path[i].lerp(path[i + 1], f - i) + Vector((0, -over, 0)), n
    for row, t in enumerate((0.0, 0.19, 0.38, 0.57, 0.76)):
        for j in range(14):
            x = (2 * (j + 0.5 * (row % 2) + 0.25) / 14 - 1) * (half - 0.02)
            L = 0.5 * rng.uniform(0.8, 1.2) * (0.85 if t > 0.7 else 1)
            sway, pts = rng.uniform(-0.15, 0.15), []
            for f, up in ((-0.06, -0.03), (0.2, 0.03), (0.5, 0.09), (0.77, 0.14), (1, 0.17)):
                p, n = along(max(0, t + f * L))
                p = p + n * (up * (1 - 0.75 * t) + 0.02) + Vector((x + sway * math.sin(2.4 * f), 0, 0))
                p.z = max(p.z - 0.45 * max(0, t + f * L - 0.85), 0.02)
                pts.append(p)
            blade(k, pts, 0.118, n, "z2_rug_l" if rng.random() < 0.3 else "z2_rug", 0.35)


EXTRA = {
    "z2_ear": sol((150, 106, 72), (180, 132, 92), 2), "z2_ear_l": sol((222, 178, 148), (244, 210, 182), 2), "z2_ear_d": sol((92, 66, 48), (124, 90, 64), 2),
    "z2_elk": sol((146, 84, 48), (182, 112, 66), 2), "z2_hoof": sol((88, 56, 42), (118, 78, 56), 2),
}
B.PAINTS.update(EXTRA)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.1, edge_r=0.03) for key in EXTRA})

MODELS = {
    "Good_DodoEgg": dodo_egg, "Good_ProcoptodonFur": procoptodon_fur, "Good_IrishElkMilk": elk_milk,
    "Good_AndrewsarchusHair": andrewsarchus_hair, "Good_MegatheriumFur": megatherium_fur,
}


def bake_object(o, name, size, others):
    F.bake_object(o, name, size, others)
    if "tint" in o.data.attributes:  # only the painting needed it
        o.data.attributes.remove(o.data.attributes["tint"])


def main():
    F.MODELS = MODELS  # for its check of the sizes
    A.MODELS = {name: F.fitted(make) for name, make in MODELS.items()}
    B.bake_object = bake_object
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z2"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z2.glb")
    A.TEXTURE = "animal_items_w2z2_draft" if A.DRAFT else "animal_items_w2z2"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z2.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
