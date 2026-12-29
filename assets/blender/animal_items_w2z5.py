"""What the five animals of World 2's zone 5 (Crystal Caverns) give, all in ONE file. Each item is its animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z5.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z5.py --draft      # small quick bake into /tmp/goods_w2z5
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z5.glb and assets/textures/animal_items_w2z5.png. A pack like animal_items.py, whose
export it uses. The bodies are sculpted as in animal_items_w2z2.py (one smooth skin, coloured point by point); tubes, eyes
and toes come from animal_items_w2z3.py. The faces follow assets/blender/<species>.py, in the first colour of each.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_fur as F  # noqa: E402
import animal_items_w2z2 as S  # noqa: E402
import animal_items_w2z3 as D  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import zone6_common as Z  # noqa: E402

TAU, UP = math.tau, Vector((0, 0, 1))
sol, curve, ball = A.sol, A.curve, A.ball
blob, blade, tuft, hair, placed, turned, into, join, touch, tube_ = S.blob, S.blade, S.tuft, S.hair, S.placed, S.turned, S.into, S.join, S.touch, S.tube_
col, flat, mix, step, smin, cone_, oval_ = S.col, S.flat, S.mix, S.step, S.smin, S.cone_, S.oval_
eye = D.eye

PAINTS = {

    **{"w5_%s_f" % key: hair(*c) for key, c in dict(blue=((24, 78, 184), (62, 140, 240)), green=((18, 128, 56), (112, 190, 62)), orange=((206, 84, 20), (246, 158, 44))).items()},
    "w5_coal": hair((50, 48, 56), (94, 90, 102)), "w5_coal_d": hair((34, 33, 38), (68, 66, 76)),
    "w5_skin": ("skin", dict(grain=0.1)),
    "w5_line": sol((58, 40, 40), (74, 52, 50)),
    # carbuncle, ruby
    "w5_coat": hair((206, 146, 124), (248, 218, 196)),
    "w5_coat_l": hair((226, 178, 156), (255, 236, 218)),
    "w5_pale": hair((236, 208, 190), (255, 250, 242)),
    "w5_rose": hair((160, 84, 82), (216, 148, 136)),
    "w5_dark": hair((116, 52, 56), (178, 100, 96)),
    "w5_iris": sol((104, 48, 28), (140, 70, 38)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06 if paint[0] in ("hair", "skin") else 0.2, edge_r=0.03) for key, paint in PAINTS.items()})
for key in ("w5_line", "w5_iris"):
    B.FINISH[key] = dict(ao_amt=0.0, edge_amt=0.0)


def linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mesh(k, V, faces, c, key="w5_skin"):
    """Points and faces with a colour of their own for each point."""
    layer = k.bm.verts.layers.float_vector.get("tint") or k.bm.verts.layers.float_vector.new("tint")
    vs = [k.bm.verts.new(p) for p in np.asarray(V).tolist()]
    for v, q in zip(vs, linear(c).tolist()):
        v[layer] = q
    slot = k.mi(key)
    for f in faces:
        k.bm.faces.new([vs[i] for i in f]).material_index = slot


def sculpt(k, sdf, lo, hi, h, paint, share=1.0, keep=None, smooth=3):
    """The smooth skin where `sdf` is 0, each point coloured by paint(P, N)."""
    V, faces = Z.surface_nets(sdf, np.array(lo, float), np.array(hi, float), h)[:2]
    V = Z.laplacian_smooth(V, faces, smooth)
    if share < 1:
        V, faces = S.thinned(V, faces, share, keep)
    else:
        faces = faces.tolist()
    n0 = len(faces)
    mesh(k, V, faces, paint(V, slope(sdf, V, h * 0.3)))
    print("   sculpted", n0)


def rod(k, pts, stations, sides=8, box=1.0, ups=UP):
    """A tube along `pts` of stations (share of the length, radius, colour), its section boxier the smaller `box` is."""
    pts = [Vector(p) for p in pts]
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + (b - a).length)

    def at(t):
        return Vector([float(np.interp(t * s[-1], s, [p[i] for p in pts])) for i in range(3)])
    V, c, faces = [], [], []
    for t, r, q in stations:
        d = (at(min(t + 0.04, 1)) - at(max(t - 0.04, 0))).normalized()
        side = d.cross(Vector(ups)).normalized()
        up = side.cross(d)
        for j in range(sides):
            a = TAU * (j + 0.5) / sides
            x, y = (math.copysign(abs(v) ** box, v) for v in (math.cos(a), math.sin(a)))
            V.append(at(t) + side * x * r + up * y * r)
            c.append(q)
    n = len(stations)
    for i in range(n - 1):
        faces += [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for j in range(sides)]
    faces += [tuple(range(sides))[::-1], tuple((n - 1) * sides + j for j in range(sides))]
    mesh(k, V, faces, np.array(c))


def slope(sdf, V, e=0.01):
    N = np.stack([sdf(V + np.eye(3)[i] * e) - sdf(V - np.eye(3)[i] * e) for i in range(3)], 1)
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]


def out_of(sdf, p):
    return Vector(slope(sdf, np.array(tuple(p), float)[None])[0])


def mirrored(P):
    return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)


def dist(P, c):
    return np.linalg.norm(P - np.array(c, float), axis=1)


def line(k, pts, r, key="w5_line"):
    S.line(k, pts, r, key)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def carbuncle_fur(k, rng):
    """A great soft puff of its fur, and the carbuncle in the middle of it: tall ears, big eyes and the ruby on its brow."""
    ruff_c, R = Vector((0, 0.12, 0.96)), 0.88
    head = Matrix.Translation((-0.02, -0.52, 1.1)) @ turned(6, 4) @ Matrix.Scale(1.02, 4)
    loc, sc = into(head)
    coat, back, dark, pale, inner, hollow = col(238, 200, 176), col(212, 154, 136), col(160, 88, 86), col(254, 245, 235), col(250, 214, 204), col(210, 134, 128)

    def ear(H):
        """In the ear's own axes: x across, y the way it opens, z to the tip."""
        q = mirrored(H) - np.array((0.25, 0.0, 0.34))
        a, b = math.radians(17), math.radians(16)
        x, z = q[:, 0] * math.cos(a) - q[:, 2] * math.sin(a), q[:, 0] * math.sin(a) + q[:, 2] * math.cos(a)
        return np.stack([x * math.cos(b) + q[:, 1] * math.sin(b), -x * math.sin(b) + q[:, 1] * math.cos(b), z], 1)

    def hollow_(H):
        i = (ear(H) + np.array((0, 0.1, 0))) / (1, 0.62, 1)
        return smin(cone_(i, (0, 0, 0.1), (0, 0, 0.42), 0.11, 0.185), cone_(i, (0, 0, 0.42), (0, 0, 1.08), 0.185, 0.07), 0.05) * 0.62

    def ears(H):
        q = ear(H) / (1, 0.42, 1)
        d = smin(cone_(q, (0, 0, 0), (0, 0, 0.42), 0.15, 0.24), cone_(q, (0, 0, 0.42), (0, 0, 1.12), 0.24, 0.12), 0.05) * 0.42
        return -smin(-d, hollow_(H), 0.03)

    def face(H):
        m = mirrored(H)
        d = join(0.14, oval_(H, (0, -0.17, 0.14), (0.44, 0.41, 0.35)), oval_(H, (0, -0.41, 0.175), (0.33, 0.255, 0.275)))
        d = join(0.1, d, cone_(H, (0, -0.54, -0.05), (0, -0.7, -0.14), 0.16, 0.12), cone_(H, (0, -0.45, -0.17), (0, -0.68, -0.21), 0.25, 0.175),
                 cone_(H, (0, -0.26, -0.27), (0, -0.64, -0.31), 0.21, 0.11))
        d = join(0.14, d, oval_(m, (0.31, -0.34, -0.07), (0.21, 0.27, 0.21)), oval_(m, (0.3, -0.17, -0.18), (0.24, 0.3, 0.22)))
        d = -smin(-d, oval_(m, (0.22, -0.72, 0.0), (0.09, 0.1, 0.09)), 0.1)  # the step down beside the bridge
        return d

    def whole(H):
        return smin(face(H), ears(H), 0.05)

    def lips(y):
        return np.interp(-y, (0.2, 0.4, 0.6, 0.8, 1.0), (-0.22, -0.265, -0.3, -0.315, -0.31))

    def paint(P, N):
        x, y, z = P.T
        m = mirrored(P)
        c = mix(flat(P, coat), back, 0.6 * step(0.12, 0.42, z) * step(-0.62, -0.2, y))
        edge = np.interp(-y, (-0.05, 0.15, 0.35, 0.5, 0.65, 0.8, 0.95), (-0.2, -0.1, -0.08, -0.1, -0.13, -0.15, -0.12))
        c = mix(c, pale, step(edge + 0.06, edge - 0.06, z))
        c = mix(c, pale, 0.45 * step(-0.55, -0.8, y))
        c = mix(c, pale, 0.85 * step(0.13, 0.05, dist(m, (0.23, -0.6, 0.2))))  # pale brows
        c = mix(c, dark, 0.5 * step(0.07, 0.02, np.abs(m[:, 0] - 0.13 - 0.35 * (-0.62 - y) * -1 * 0.5)) * step(-0.62, -0.7, y) * step(-0.2, -0.12, z) * step(0.02, -0.03, z))
        e = ear(P)
        half = np.interp(e[:, 2], (0, 0.42, 1.12, 1.24), (0.15, 0.24, 0.12, 0.02))
        wide = np.abs(e[:, 0]) / half
        ec = mix(flat(P, coat), dark, 0.95 * step(0.05, 0.55, e[:, 2]))
        ic = mix(flat(P, pale), hollow, step(0.86, 0.3, np.hypot(wide / 0.95, (e[:, 2] - 0.5) / 0.72)))
        ic = mix(ic, inner, 0.35)
        ec = mix(ec, ic, step(0.03, 0.012, hollow_(P)))
        return mix(c, ec, step(-0.02, 0.03, face(P)) * (ears(P) < 0.06))
    before = len(k.bm.verts)
    sculpt(k, whole, (-1.0, -1.15, -0.6), (1.0, 0.45, 1.75), 0.036, paint, 0.23, lambda P: 0.55 * step(-0.1, -0.35, P[:, 1]) + 0.55 * step(0.5, 0.6, P[:, 2]))
    k.bm.verts.ensure_lookup_table()
    for v in k.bm.verts[before:]:
        v.co = head @ v.co
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.255, -1.4, 0.03), (0, 1, 0))
            n = out_of(face, at)
            out = (n + Vector((0, -0.35, 0))).normalized()
            eye(k, at - n * 0.012, out, 0.17, "w5_iris", lid=(196, 128, 114))
            line(k, [touch(face, (s * x, -1.4, z), (0, 1, 0), 0.002) for x, z in ((0.0, -0.265), (0.045, -0.30), (0.1, -0.305), (0.155, -0.28))], 0.014)
        line(k, [touch(face, (0, -1.4, z), (0, 1, 0), 0.002) for z in (-0.2, -0.24, -0.27)], 0.012)
        p = touch(face, (0, -1.4, -0.15), (0, 1, 0))
        blob(k, p + Vector((0, 0.005, 0.0)), (0.078, 0.05, 0.05), "w5_nose", 14, 9)
        blob(k, p + Vector((0, 0.0, -0.032)), (0.04, 0.045, 0.04), "w5_nose", 10, 7)
        # the stone: one smooth oval, in a low collar of fur
        g = touch(face, (0, -1.4, 0.31), (0, 1, 0))
        n = out_of(face, g)
        G = Matrix.Translation(g - n * 0.0) @ Matrix((Vector((1, 0, 0)), n.cross(Vector((1, 0, 0))), n)).transposed().to_4x4()
        ruby(k, G, (0.115, 0.155, 0.085))
    # the puff
    base = np.array(tuple(ruff_c))
    sculpt(k, lambda P: oval_(P, tuple(base), (R, R * 0.95, R)), (-1.1, -1.0, 0.0), (1.1, 1.1, 2.0), 0.16, lambda P, N: flat(P, col(232, 190, 170)), 0.5)
    H = head.inverted()
    axis = (head.translation - ruff_c).normalized()
    m = 215
    for i in range(m):
        z = 1 - 2 * (i + 0.5) / m
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * F.GOLDEN) * q, math.sin(i * F.GOLDEN) * q, z))
        a = d.angle(axis)
        h = H @ (ruff_c + d * R)
        if a < 0.3 or float(whole(np.array(tuple(h))[None])[0]) < 0.0 or ruff_c.z + d.z * R < 0.1:
            continue
        flow = -(axis - d * axis.dot(d)).normalized() - UP * 0.3 + Vector([rng.uniform(-0.22, 0.22) for _ in range(3)])
        flow = (flow - d * flow.dot(d)).normalized()
        key = "w5_pale" if a < 1.0 else ("w5_coat_l", "w5_pale", "w5_coat_l")[i % 3] if a < 1.25 else ("w5_coat", "w5_coat_l")[i % 2] if a < 1.7 else ("w5_coat", "w5_rose", "w5_rose")[i % 3]
        L = 0.62 * rng.uniform(0.85, 1.15)
        lie = [(d * math.cos(t * L / R) + flow * math.sin(t * L / R), up) for t, up in ((-0.15, -0.06), (0.22, 0.045), (0.6, 0.075), (1, 0.09 + 0.05 * rng.random()))]
        blade(k, [ruff_c + e * (R + up) for e, up in lie], 0.175 * rng.uniform(0.85, 1.1), lie[1][0], key, 0.3, PLUSH)
    # the tail comes round in front, with its dark tip
    path = curve([(0.7, 0.6, 0.5), (1.06, 0.1, 0.36), (0.98, -0.5, 0.3), (0.56, -0.9, 0.27), (0.02, -1.03, 0.25), (-0.42, -0.98, 0.26)], 5)
    n = len(path) - 1
    rad = [float(np.interp(j / n, (0, 0.2, 0.55, 0.85, 1), (0.16, 0.24, 0.27, 0.2, 0.05))) for j in range(n + 1)]
    sculpt(k, lambda P: tube_(P, path, rad), (-0.75, -1.45, -0.1), (1.45, 0.95, 0.85), 0.09, lambda P, N: mix(flat(P, col(226, 176, 154)), dark, step(0.5, 0.25, P[:, 0]) * (P[:, 1] < -0.5)), 0.45)
    def along(t, a, up):
        t = min(max(t, 0), 1) * n
        i = min(int(t), n - 1)
        p, g = path[i].lerp(path[i + 1], t - i), (path[i + 1] - path[i]).normalized()
        side = g.cross(UP).normalized()
        return p + (side * math.cos(a) + side.cross(g) * math.sin(a)) * (rad[i] + (rad[i + 1] - rad[i]) * (t - i) + up), side * math.cos(a) + side.cross(g) * math.sin(a)
    for j in range(9):
        t0 = 0.02 + 0.092 * j
        for i in range(9):
            a = TAU * (i + 0.5 * (j % 2)) / 9 + rng.uniform(-0.1, 0.1)
            o = along(t0, a, 0)[1]
            if o.z < -0.75:
                continue
            key = "w5_dark" if t0 > 0.56 else "w5_rose" if t0 > 0.46 and i % 2 else ("w5_coat", "w5_coat_l")[(i + j) % 2]
            L, tw = 0.24 * rng.uniform(0.9, 1.15), rng.uniform(-0.2, 0.2)
            pts = [along(t0 + f * L, a + tw * f, up)[0] for f, up in ((-0.12, -0.05), (0.22, 0.03), (0.6, 0.05), (1, 0.06))]
            blade(k, pts, 0.125, o, key, 0.3, PLUSH)


CAIHONG = dict(hide=col(74, 71, 80), back=col(48, 47, 54), belly=col(92, 88, 96), lid=(116, 70, 58), bare=col(172, 110, 92), pale=col(206, 150, 126), blue=col(42, 112, 220),
               sheen=[col(232, 128, 24), col(104, 176, 44), col(28, 156, 70), col(22, 122, 180), col(42, 112, 220)])
# rows of neck feathers from the head down: height, how many, length, colour
RUFF = ((2.02, 8, 0.26, "w5_blue_f"), (1.88, 9, 0.3, "w5_blue_f"), (1.74, 10, 0.34, "w5_green_f"), (1.58, 11, 0.36, "w5_green_f"), (1.42, 11, 0.3, "w5_orange_f"))


def shimmer(ramp, t):
    """The colours of `ramp` one after the other, t from 0 to 1."""
    ramp = np.array(ramp)
    x = np.clip(t, 0, 1) * (len(ramp) - 1)
    i = np.minimum(x.astype(int), len(ramp) - 2)
    return mix(ramp[i], ramp[i + 1], step(0.15, 0.85, x - i))


def caihong_feather(k, rng):
    """One great rainbow feather in a gold frame, and the caihong that can't stop looking into it."""
    c = CAIHONG
    body = Matrix.Translation((0.32, 0.0, 0)) @ turned(74)
    head_l = Matrix.Translation((0, -0.2, 2.16)) @ turned(-10, -4) @ Matrix.Scale(1.12, 4)
    loc, sc = into(head_l)
    neck = curve([(0, -0.08, 1.42), (0, -0.02, 1.72), (0, 0.0, 1.95), (0, -0.14, 2.14)], 4)
    tail = curve([(0, 0.36, 1.06), (0, 0.68, 1.09), (0, 0.94, 1.2), (0, 1.1, 1.4)], 4)

    def face(H):
        m = mirrored(H)
        d = join(0.1, oval_(H, (0, -0.13, 0.02), (0.165, 0.25, 0.165)), cone_(H * (0.9, 1, 1), (0, -0.28, 0.005), (0, -0.74, -0.045), 0.135, 0.078))
        d = join(0.05, d, cone_(H, (0, -0.12, -0.09), (0, -0.7, -0.095), 0.1, 0.055))
        d = join(0.06, d, cone_(m, (0.1, -0.06, 0.12), (0.095, -0.36, 0.115), 0.05, 0.045))  # the brow
        return d

    def legs(m, near):
        x = 0.2
        d = smin(cone_(m * (1, 1, 1), (x, 0.2, 0.96), (x + 0.05, -0.1, 0.62), 0.215, 0.11), cone_(m, (x + 0.05, -0.1, 0.6), (x + 0.02, 0.24, 0.32), 0.115, 0.062), 0.08)
        return smin(d, cone_(m, (x + 0.02, 0.24, 0.3), (x + 0.02, 0.05, 0.07), 0.062, 0.058), 0.05)

    def arms(P):
        hip = tube_(P, curve([(0.2, -0.14, 1.42), (0.46, 0.12, 1.24), (0.3, 0.06, 0.98), (0.25, -0.02, 0.96)], 3), (0.1, 0.095, 0.085, 0.075, 0.07, 0.065, 0.06, 0.06, 0.058, 0.055))
        hold = tube_(P, curve([(-0.18, -0.16, 1.42), (-0.32, -0.36, 1.14), (-0.16, -0.72, 1.04), (-0.05, -0.95, 1.04)], 3), (0.1, 0.095, 0.085, 0.075, 0.07, 0.065, 0.06, 0.06, 0.058, 0.055))
        return np.minimum(hip, hold)

    def trunk(P):
        d = join(0.2, oval_(P, (0, 0.2, 1.03), (0.25, 0.32, 0.25)), oval_(P, (0, -0.04, 1.33), (0.235, 0.26, 0.29)))
        d = join(0.14, d, tube_(P, neck, np.linspace(0.2, 0.135, len(neck))), tube_(P, tail, np.linspace(0.2, 0.03, len(tail))))
        return d

    def whole(P):
        d = smin(trunk(P), legs(mirrored(P), 0), 0.1)
        d = smin(d, arms(P), 0.05)
        return smin(d, face(loc(P)) * sc, 0.08)

    def paint(P, N):
        x, y, z = P.T
        H = loc(P)
        out = N[:, 1] * 0.8 + N[:, 2] * 0.5  # 1 on the back, -1 on breast and belly
        q = mix(flat(P, c["hide"]), c["back"], step(0.0, 0.8, out))
        q = mix(q, c["belly"], 0.85 * step(-0.25, -0.85, out) * step(0.75, 1.0, z) * (y < 0.4))
        leg = step(0.8, 0.5, z)
        q = mix(q, c["back"], 0.7 * leg)
        wob = 0.05 * np.sin(5 * x + 3 * y)
        up = step(1.18, 1.5, z) * (arms(P) > 0.03)
        t = (z + wob - 1.22 - 0.22 * y) / 0.92  # rainbow bands up the neck
        q = mix(q, shimmer(c["sheen"], t), 0.86 * up * step(-1.1, -0.2, out))
        tl = step(0.35, 0.55, y)
        q = mix(q, c["back"], 0.5 * tl)
        q = mix(q, c["sheen"][0], 0.9 * step(0.045, 0.01, arms(P)) * step(1.0, 1.08, z))
        f = mix(flat(P, c["bare"]), c["pale"], step(-0.02, -0.12, H[:, 2]))
        f = mix(f, c["blue"], step(-0.2, -0.12, H[:, 1]))
        return mix(q, f, step(0.09, 0.01, face(H)))
    with placed(k, body):
        sculpt(k, whole, (-0.65, -1.35, -0.05), (0.7, 1.4, 2.75), 0.034, paint, 0.27, lambda P: 0.6 * step(0.1, 0.0, face(loc(P))) + 0.25 * step(0.7, 0.4, P[:, 2]))
        for row, (z, n, L, key) in enumerate(RUFF):  # the ruff, lying down the neck
            mid = min(neck, key=lambda q: abs(q.z - z))
            for i in range(n):
                a = TAU * (i + 0.5 * (row % 2)) / n
                d = Vector((math.cos(a), math.sin(a), 0))
                p = touch(trunk, Vector((0, mid.y, z)) + d * 0.7, -d)
                if float(face(loc(np.array(p)[None]))[0]) < 0.01:
                    continue
                F.tuft(k, p, out_of(trunk, p), Vector((0, 0, -1)) + d * 0.2, L * rng.uniform(0.9, 1.1), 0.085, 0.05, key, 0.3)
        for i in range(9):  # the fan of the tail
            a = math.radians(-44 + 11 * i)
            e = Vector((math.sin(a) * 0.95, math.cos(a), 0.55)).normalized()
            b = Vector((0, 0.98, 1.24))
            F.blade(k, [b + e * v for v in (0, 0.2, 0.42, 0.6)], 0.075, (0, -0.5, 1), "w5_coal_d" if i % 2 else "w5_coal", 0.22, F.SHAPE)
        for a, b, way, m in (((-0.31, -0.42, 1.12), (-0.09, -0.86, 1.03), (-0.14, 0.2, -0.46), 6), ((0.46, 0.13, 1.2), (0.31, 0.05, 0.99), (0.16, 0.3, -0.36), 5)):
            a, b, way = Vector(a), Vector(b), Vector(way)
            for i in range(m):  # the wings, hanging from the forearms
                p = a.lerp(b, i / (m - 1))
                e = way * (1 - 0.3 * i / (m - 1))
                F.blade(k, [p + e * v for v in (0, 0.33, 0.66, 1)], 0.075, (b - a).cross(way), "w5_coal_d" if i % 2 else "w5_coal", 0.22, F.SHAPE)
        for s in (-1, 1):  # feet: two toes down, and the sickle claw held up
            f = Vector((s * 0.22, 0.05, 0))
            for d, L in ((-6 + s * 14, 0.3), (-6 + s * 14 + s * 26, 0.26)):
                D.toe(k, f, -90 + d, L, 0.05, tuple(c["back"] * 255))
            b = f + Vector((-s * 0.05, -0.05, 0.07))
            D.tint(k, D.tube(k, [b, b + Vector((-s * 0.03, -0.08, 0.05)), b + Vector((-s * 0.03, -0.14, 0.08))], [0.045, 0.042, 0.038], 8), tuple(c["back"] * 255))
            k.tube(curve([b + Vector((-s * 0.03, -0.13, 0.08)), b + Vector((-s * 0.03, -0.21, 0.09)), b + Vector((-s * 0.03, -0.25, 0.01))], 3), [0.036, 0.036, 0.033, 0.028, 0.022, 0.014, 0.004], "w5_claw", 7)
        for j in (-1, 0, 1):  # a hand on the hip
            p = Vector((0.27, -0.02, 0.96 + 0.045 * j))
            k.tube([p, p + Vector((0.01, -0.09, -0.015 + 0.01 * j)), p + Vector((-0.02, -0.16, -0.03 + 0.012 * j))], [0.03, 0.028, 0.008], "w5_claw", 6)
    with placed(k, body @ head_l):
        for s in (-1, 1):
            at = touch(face, (s * 0.7, -0.22, 0.045), (-s, 0, 0))
            n = out_of(face, at)
            out = (n + Vector((0, -0.4, 0))).normalized()
            eye(k, at - n * 0.022, out, 0.098, "w5_amber", lid=c["lid"])
            line(k, [touch(face, (s * 0.7, y, z), (-s, 0, 0), 0.002) for y, z in ((-0.24, -0.045), (-0.33, -0.065), (-0.5, -0.066), (-0.62, -0.068), (-0.72, -0.078))] + [touch(face, (s * 0.02, -1.2, -0.085), (0, 1, 0), 0.002)], 0.012)
            p = touch(face, (s * 0.7, -0.72, -0.01), (-s, 0.1, 0))
            blob(k, p, (0.008, 0.026, 0.014), "z3_ink", 8, 5)
            # the little horn before each eye, out sideways and up
            D.tint(k, D.tube(k, curve([(s * 0.07, -0.36, 0.07), (s * 0.09, -0.37, 0.115), (s * 0.1, -0.365, 0.14), (s * 0.105, -0.36, 0.165)], 3), [0.066, 0.066, 0.064, 0.062, 0.06, 0.056, 0.05, 0.042, 0.03, 0.012], 9), (158, 98, 82))
    hand = body @ Vector((-0.05, -1.0, 1.04))
    T = Matrix.Rotation(math.radians(36), 4, "Z") @ Matrix.Rotation(math.radians(-13), 4, "Y")
    mirror_scale(k, Matrix.Translation(hand - T @ Vector((0, 0, 0.93))) @ T)
    grip = T.to_3x3()
    for j in range(3):  # fingers round the handle
        a = [hand + grip @ Vector((math.sin(q) * 0.088, -math.cos(q) * 0.088, -0.055 + 0.055 * j)) for q in (2.0, 1.2, 0.4, -0.5)]
        k.tube(a, [0.034, 0.034, 0.03, 0.01], "w5_claw", 6)


def mirror_scale(k, M):
    """The mirror: a broad feather with its rainbow in arcs and a gold quill, in a slim gold frame with a handle."""
    right = [(0, -0.62), (0.17, -0.56), (0.35, -0.3), (0.41, 0.05), (0.38, 0.4), (0.27, 0.75), (0.14, 1.02), (0.05, 1.18)]
    left = [(0.02, 1.2), (-0.12, 1.02), (-0.27, 0.72), (-0.38, 0.38), (-0.4, 0.05), (-0.34, -0.3), (-0.17, -0.56), (0, -0.62)]
    outline = [(p.x, p.z) for half in (right, left) for p in curve([(u, 0, v) for u, v in half], 3)[:-1]]
    T = M @ Matrix.Translation((0, 0, 1.78))
    layer = k.bm.verts.layers.float_vector.get("tint") or k.bm.verts.layers.float_vector.new("tint")
    rows = [(0.5, 0.05), (0.97, 0.05), (1.0, 0.0), (0.97, -0.05), (0.85, -0.075), (0.6, -0.1), (0.3, -0.115), (0.04, -0.12)]
    vs = k.loft([[T @ Vector((u * f, y, v * f)) for u, v in outline] for f, y in rows], "w5_rainbow")
    for i, v in enumerate(vs):
        f, (u, w) = rows[i // len(outline)][0], outline[i % len(outline)]
        v[layer] = (u * f, w * f, 0)
    k.tube([T @ Vector((u * 1.0, 0, v * 1.0)) for u, v in outline], 0.052, "w5_gold", 8, closed=True)
    k.tube(curve([T @ Vector(p) for p in ((0, 0.055, -0.6), (0, 0.075, 0.0), (0.01, 0.075, 0.6), (0.025, 0.05, 1.12))], 4), [0.038 - 0.0025 * i for i in range(13)], "w5_pale", 7)  # the quill
    k.tube([T @ Vector((0, -0.12 * (1 - 0.6 * abs(z - 0.1)), z)) for z in (-0.55, -0.2, 0.1, 0.5, 1.0)], [0.04, 0.038, 0.034, 0.026, 0.012], "w5_pale", 7)
    k.tube([T @ Vector((0, 0, z)) for z in (-0.56, -0.68, -0.8, -1.05, -1.12, -1.17)], [0.1, 0.075, 0.062, 0.068, 0.085, 0.05], "w5_gold", 10)


def k_rainbow(N, colours, root=-0.95, first=0.36, last=1.62):
    """Broad arcs round the root of a scale, and two slanting gleams as on a mirror."""
    a = N.new("ShaderNodeAttribute")
    a.attribute_name = "tint"
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(a.outputs["Vector"], sp.inputs[0])
    u, v = sp.outputs[0], sp.outputs[1]
    w = N.math("SUBTRACT", v, root)
    r = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", u, u), N.math("MULTIPLY", w, w)))
    out = SA.srgb(colours[0])
    wide = (last - first) / len(colours)
    for i, q in enumerate(colours[1:]):
        at = first + wide * (i + 1)
        out = N.mix(N.maprange(r, at - 0.035, at + 0.035), out, SA.srgb(q))
    s = N.math("ADD", N.math("MULTIPLY", u, 0.8), N.math("MULTIPLY", v, -0.6))
    for at, half in ((-0.17, 0.075), (0.02, 0.028)):
        out = N.mix(N.maprange(N.math("ABSOLUTE", N.math("SUBTRACT", s, at)), half - 0.012, half + 0.012, 0.5, 0.0), out, SA.srgb((255, 255, 255)))
    return out


B.KINDS["w5_rainbow"] = k_rainbow


def pulmonoscorpius_shell(k, rng):
    """Its old shell, empty and open along the back: a treasure chest on eight legs, with the tail for a handle."""
    shell, deep, joint, claw, inside = col(92, 106, 128), col(60, 70, 90), col(232, 208, 170), col(74, 88, 116), col(244, 212, 164)
    limb_c = col(104, 112, 128)
    mid = (0, 0.32, 1.0)

    def outer(P):
        """The trunk, its broad plates lying over each other like roof tiles."""
        t = (P[:, 1] + 0.42) / 0.36
        saw = np.clip(t - np.floor(t), 0, 1)
        return oval_(P, mid, (0.86, 0.86, 0.74)) - 0.05 * saw ** 1.5 * step(1.02, 0.8, np.abs(P[:, 1] - 0.32))

    def bowl(P):
        rim = P[:, 2] - 1.2 + 0.1 * step(0.1, 0.8, np.abs(P[:, 1] - 0.32))
        d = np.maximum(outer(P), -oval_(P, (0, 0.32, 1.1), (0.76, 0.75, 0.66)))
        return -smin(-d, -rim, 0.05)

    def hood(P):
        """The one plate over the head, wider behind, with a notch in front."""
        m = mirrored(P)
        w = 0.62 - 0.1 * step(-0.45, -0.9, P[:, 1])
        q = np.stack([P[:, 0] / w * 0.6, P[:, 1], P[:, 2] + 0.12 * (P[:, 0] / w) ** 2], 1)
        d = Z.sd_roundbox(q, (0, -0.62, 0.93), (0.6, 0.36, 0.26), 0.2)
        d = -smin(-d, oval_(P, (0, -1.03, 0.95), (0.13, 0.12, 0.5)), 0.12)
        d = smin(d, oval_(m, (0.42, -0.86, 1.07), (0.21, 0.19, 0.2)), 0.12)
        return smin(d, oval_(P, (0, -0.66, 1.18), (0.17, 0.2, 0.09)), 0.1)

    def jaws(P):
        m = mirrored(P)
        return smin(oval_(m, (0.15, -1.0, 0.76), (0.135, 0.22, 0.14)), cone_(m, (0.14, -1.14, 0.74), (0.1, -1.25, 0.6), 0.075, 0.022), 0.05)

    def body(P):
        return np.minimum(smin(bowl(P), hood(P), 0.05), jaws(P))

    def paint(P, N):
        x, y, z = P.T
        t = (y + 0.42) / 0.36
        saw = t - np.floor(t)
        c = mix(flat(P, shell), deep, 0.75 * step(0.05, 0.85, saw))
        c = mix(c, joint, 0.75 * step(0.86, 0.97, saw) + 0.75 * step(0.06, 0.0, saw))
        c = mix(c, joint, step(0.5, 0.36, z))
        inn = step(0.03, 0.0, np.abs(oval_(P, (0, 0.32, 1.1), (0.76, 0.75, 0.66)))) * (np.hypot(x / 0.8, (y - 0.32) / 0.8) < 0.99)
        c = mix(c, inside, np.maximum(inn, step(1.03, 1.12, z + 0.08 * step(0.1, 0.8, np.abs(y - 0.32))) * (y > -0.45)))
        h = mix(flat(P, shell), deep, 0.7 * step(-0.95, -0.35, y))
        h = mix(h, joint, 0.8 * step(0.76, 0.7, z))
        c = mix(c, h, step(0.03, -0.02, hood(P)) * step(-0.18, -0.26, y))
        j = mix(flat(P, claw), col(40, 44, 58), step(0.72, 0.62, z) * step(-1.1, -1.18, y))
        return mix(c, j, step(0.02, 0.0, jaws(P)))
    sculpt(k, body, (-1.1, -1.4, 0.15), (1.1, 1.4, 1.5), 0.042, paint, 0.25, lambda P: 0.45 * step(-0.45, -0.75, P[:, 1]))
    for s in (-1, 1):
        at = touch(body, (s * 0.56, -1.6, 1.1), (-s * 0.08, 1, 0))
        n = out_of(body, at)
        out = (n + Vector((s * 0.1, -0.8, 0))).normalized()
        eye(k, at - n * 0.03, out, 0.155, "w5_amber", lid=(128, 138, 154))
        ball(k, 0.05, touch(body, (s * 0.085, -0.74, 1.6), (0, 0, -1)), "z3_ink", 10, 7)

    # arms and great claws
    E, W = np.array((1.06, -0.58, 0.94)), np.array((1.1, -0.86, 0.72))
    R = np.array(Matrix.Rotation(math.radians(-24), 3, "Z") @ Matrix.Rotation(math.radians(8), 3, "X") @ Matrix.Rotation(math.radians(30), 3, "Y") @ Matrix.Scale(1.16, 3))

    def pincer(P):
        q = (mirrored(P) - W) @ R / 1.16 ** 2
        palm = join(0.08, cone_(q, (0, 0.02, 0), (0, -0.12, 0), 0.11, 0.14), oval_(q, (0.0, -0.33, 0), (0.27, 0.32, 0.2)))
        fixed = tube_(q, [(-0.12, -0.5, 0), (-0.19, -0.72, 0), (-0.15, -0.9, 0), (-0.04, -1.02, 0)], np.array((0.13, 0.105, 0.075, 0.025)))
        move = tube_(q, [(0.15, -0.5, 0), (0.29, -0.7, 0), (0.27, -0.9, 0), (0.15, -1.04, 0)], np.array((0.13, 0.11, 0.078, 0.025)))
        return np.minimum(smin(palm, fixed, 0.05), move) * 1.16, move, q

    def arm(P):
        m = mirrored(P)
        return np.minimum(cone_(m, (0.5, -0.7, 0.78), E, 0.12, 0.16), cone_(m, E, W, 0.165, 0.12))

    def limbs(P):
        return np.minimum(pincer(P)[0], arm(P))

    def paint_arm(P, N):
        d, move, q = pincer(P)
        m = mirrored(P)
        c = mix(flat(P, limb_c), joint, step(0.17, 0.1, np.abs(np.linalg.norm(m - E, axis=1) - 0.02)))
        c = mix(c, joint, step(0.16, 0.08, dist(m, W + np.array((0, 0.02, 0)))))
        pc = mix(flat(P, claw), col(44, 48, 64), step(-0.62, -0.95, q[:, 1]))
        pc = mix(pc, joint, step(0.1, 0.03, np.abs(q[:, 1] + 0.02)))
        pc = mix(pc, col(122, 138, 168), 0.5 * step(0.2, 0.9, N[:, 2]) * step(-0.8, -0.4, q[:, 1]))
        return mix(c, pc, step(0.02, -0.01, d))
    sculpt(k, limbs, (-1.85, -2.35, 0.0), (1.85, -0.3, 1.45), 0.042, paint_arm, 0.25)

    # four pairs of stout legs
    for (hx, hy), (x, y), (fx, fy) in (((0.55, -0.36), (1.04, -0.36), (1.26, -0.5)), ((0.7, -0.02), (1.14, 0.0), (1.42, -0.04)), ((0.7, 0.34), (1.12, 0.42), (1.38, 0.5)), ((0.55, 0.68), (0.96, 0.84), (1.16, 1.02))):
        for m in (-1, 1):
            rod(k, [(m * hx, hy, 0.6), (m * x, y, 0.78)], [(0, 0.11, limb_c), (0.35, 0.135, limb_c), (0.8, 0.12, limb_c), (0.9, 0.105, joint), (1.0, 0.1, joint), (1.14, 0.05, joint)], 9)
            rod(k, [(m * x, y, 0.8), (m * (x + fx) / 2 + m * 0.03, (y + fy) / 2, 0.42), (m * fx, fy, 0.0)], [(0, 0.1, joint), (0.1, 0.115, limb_c), (0.35, 0.115, limb_c), (0.75, 0.085, deep), (0.93, 0.07, deep), (1, 0.04, deep)], 9, ups=(0, 1, 0))

    # the tail, over the top for a handle: five boxy rings, the bulb and the sting
    J = [Vector((0, *p)) for p in ((0.88, 0.8), (1.2, 1.24), (1.26, 1.82), (1.0, 2.32), (0.54, 2.54), (0.08, 2.44))]
    for i in range(5):
        w = (0.27, 0.255, 0.24, 0.222, 0.205)[i]
        d = (J[i + 1] - J[i]).normalized() * 0.05
        rod(k, [J[i] - d, J[i + 1] + d], [(0, w * 0.62, joint), (0.1, w * 0.9, joint), (0.25, w, joint), (0.29, w * 1.05, shell), (0.6, w * 1.08, shell), (0.86, w * 1.06, deep), (0.96, w * 0.92, deep), (1, w * 0.6, deep)], 12, 0.62, (1, 0, 0))
    amber, dark = col(84, 98, 126), col(74, 48, 44)
    rod(k, curve([(0, 0.14, 2.46), (0, -0.1, 2.4), (0, -0.32, 2.26), (0, -0.45, 2.06), (0, -0.45, 1.82)], 4),
        [(0, 0.12, joint), (0.05, 0.17, amber), (0.17, 0.225, amber), (0.32, 0.225, amber), (0.46, 0.165, amber), (0.58, 0.1, mix(amber, dark, 0.5)), (0.76, 0.066, dark), (0.9, 0.036, dark), (1, 0.008, dark)], 12, ups=(1, 0, 0))

    # three great stones
    for at, tilt, r, key in (((-0.32, 0.1, 1.2), (20, -14), 0.4, "w5_red"), ((0.34, 0.28, 1.22), (10, 20), 0.4, "w5_blue"), ((-0.16, 0.64, 1.36), (22, -8), 0.4, "w5_green")):
        stone(k, Matrix.Translation(at) @ Matrix.Rotation(math.radians(tilt[0]), 4, "X") @ Matrix.Rotation(math.radians(tilt[1]), 4, "Y"), r, key)


def stone(k, M, r, key):
    """A cut gem with a flat table on top."""
    k.lathe([(0, -0.8 * r), (r, 0), (r * 0.97, 0.1 * r), (r * 0.62, 0.48 * r), (0, 0.48 * r)], 8, key, M=M)


ANKY = dict(hide=col(206, 176, 134), back=col(106, 68, 46), belly=col(230, 206, 166), horn=(196, 158, 118), root=(136, 96, 66), tip=(244, 236, 218), lid=(150, 108, 74), crown=col(158, 114, 80))


def plate(k, M, w, h, deep=0.09, tri=0.0):
    """A broad flat plate standing on M: `w` half its width, `h` its height, smooth, with a soft swelling in the middle."""
    side = [(-0.86, -0.12), (-1.0, 0.3 - 0.1 * tri), (-0.72 + 0.2 * tri, 0.74), (-0.3 + 0.1 * tri, 0.97), (0, 1.02 + 0.06 * tri), (0.3 - 0.1 * tri, 0.97), (0.72 - 0.2 * tri, 0.74), (1.0, 0.3 - 0.1 * tri), (0.86, -0.12)]
    leaf = [(q.x, q.z) for q in curve([(u, 0, v) for u, v in side], 2)]
    rows = [(0.45, -1.0), (0.8, -0.72), (1.0, 0.0), (0.8, 0.72), (0.45, 1.0)]
    vs = k.loft([[M @ Vector((u * w * f, y * deep, (0.42 + (v - 0.42) * f) * h)) for u, v in leaf] for f, y in rows], "z3_hide")
    n = len(leaf)
    c = ANKY
    for j, v in enumerate(vs):
        f, t = rows[j // n][0], leaf[j % n][1]
        q = D.mix(c["root"], c["horn"], D.step(0.0, 0.5, 0.42 + (t - 0.42) * f))
        D.draw(k, v, D.mix(q, c["tip"], D.step(0.55, 1.05, 0.42 + (t - 0.42) * f)))


def spike(k, at, way, h, r):
    """A pointed horn cone, brown at the root and fading to off-white."""
    at, way = Vector(at), Vector(way).normalized()
    c = ANKY
    fs = (-0.15, 0.0, 0.25, 0.5, 0.75, 0.94, 1.0)
    vs = D.tube(k, [at + way * h * f for f in fs], [r * v for v in (1.0, 0.98, 0.72, 0.48, 0.26, 0.09, 0.02)], 12)
    D.tint(k, vs, lambda p: D.mix(D.mix(c["root"], c["horn"], D.step(0.0, 0.3, (p - at).dot(way) / h)), c["tip"], D.step(0.25, 0.75, (p - at).dot(way) / h)))


def ankylosaurus_egg(k, rng):
    """The egg lies in the middle of the armour like a jewel in a safe, and the club lies ready beside it."""
    c = ANKY
    D.ready(k)
    body = turned(56)
    head_l = Matrix.Translation((0.02, -1.08, 0.9)) @ turned(-36, 3) @ Matrix.Scale(1.42, 4)
    loc, sc = into(head_l)
    beak, horn, tip = col(66, 54, 48), col(196, 158, 112), col(236, 208, 164)
    tail = curve([(0.05, 0.7, 0.56), (0.3, 1.18, 0.5), (0.86, 1.26, 0.36), (1.22, 0.86, 0.27), (1.26, 0.34, 0.25)], 4)

    def face(H):
        m = mirrored(H)
        d = join(0.12, oval_(H, (0, -0.06, 0.0), (0.37, 0.33, 0.2)), cone_(H * (0.8, 1, 1.08), (0, -0.22, -0.01), (0, -0.56, -0.08), 0.215, 0.15))
        d = join(0.06, d, cone_(H * (0.85, 1, 1.1), (0, -0.1, -0.14), (0, -0.56, -0.17), 0.2, 0.115))
        d = join(0.06, d, cone_(m * (1, 1, 1.25), (0.3, 0.02, 0.17), (0.235, -0.36, 0.14), 0.085, 0.06))  # the shelf over the eye
        d = join(0.05, d, oval_(m, (0.14, -0.55, 0.03), (0.085, 0.13, 0.07)))  # over the nostril
        up = cone_(m, (0.28, 0.02, 0.09), (0.56, 0.2, 0.24), 0.14, 0.028)
        low = cone_(m, (0.28, -0.05, -0.1), (0.53, 0.06, -0.27), 0.125, 0.028)
        return join(0.05, d, up, low)

    def club(P):
        d = smin(oval_(P, (1.09, -0.06, 0.27), (0.23, 0.34, 0.215)), oval_(P, (1.45, -0.06, 0.27), (0.23, 0.34, 0.215)), 0.06)
        return smin(d, oval_(P, (1.27, -0.34, 0.25), (0.2, 0.15, 0.16)), 0.05)

    def legs(P):
        m = mirrored(P)
        d = np.minimum(cone_(m, (0.56, -0.44, 0.5), (0.68, -0.5, 0.12), 0.26, 0.18), cone_(m, (0.56, 0.58, 0.5), (0.66, 0.62, 0.12), 0.3, 0.19))
        return np.maximum(d, -P[:, 2])

    def whole(P):
        d = oval_(P, (0, 0.1, 0.6), (0.86, 0.98, 0.46))
        d = smin(d, cone_(P, (0, -0.6, 0.62), (0, -1.02, 0.82), 0.38, 0.27), 0.16)
        d = smin(d, legs(P), 0.08)
        d = smin(d, tube_(P, tail, np.interp(np.linspace(0, 1, len(tail)), (0, 0.3, 0.7, 1), (0.36, 0.24, 0.13, 0.115))), 0.12)
        return smin(smin(d, face(loc(P)) * sc, 0.08), club(P), 0.04)

    def paint(P, N):
        x, y, z = P.T
        H = loc(P)
        m = mirrored(H)
        q = mix(flat(P, c["hide"]), c["back"], step(0.46, 0.54, z + 0.03 * np.sin(5 * y)))
        q = mix(q, c["belly"], 0.85 * step(0.42, 0.24, z) * step(0.1, -0.5, N[:, 2]))
        q = mix(q, c["back"], 0.3 * step(0.3, 0.05, z) * (legs(P) < 0.03))
        k_ = mix(flat(P, col(*c["horn"])), col(*c["root"]), step(0.25, 0.08, z))
        k_ = mix(k_, tip, 0.7 * step(0.38, 0.47, z))
        q = mix(q, k_, step(0.04, -0.01, club(P)))
        f = mix(flat(P, c["hide"]), c["crown"], step(0.08, 0.13, H[:, 2]))
        f = mix(f, c["belly"], 0.8 * step(-0.1, -0.2, H[:, 2]))
        f = mix(f, beak, step(-0.4, -0.45, H[:, 1] + 0.6 * np.maximum(H[:, 2] + 0.08, 0)))
        far = np.maximum(step(0.36, 0.5, m[:, 0] + 0.35 * m[:, 1]), 0)
        f = mix(f, horn, step(0.36, 0.41, m[:, 0]))
        f = mix(f, tip, step(0.43, 0.52, m[:, 0]))
        return mix(q, f, step(0.1, 0.02, face(H)))
    with placed(k, body):
        sculpt(k, whole, (-1.2, -2.3, -0.06), (1.85, 1.7, 1.45), 0.05, paint, 0.265, lambda P: 0.65 * step(0.1, 0.0, face(loc(P))))
        A.egg(k, 1.5, "w5_egg", Matrix.Translation((0, 0.12, 0.52)), 28, 18)
        for i in range(6):  # the ring of broad plates that holds it
            a = TAU * (i + 0.5) / 6 - math.pi / 2
            at = Vector((math.cos(a) * 0.62, 0.12 + math.sin(a) * 0.62, 0.86))
            spike(k, at + Vector((math.cos(a), math.sin(a), 0)) * 0.03, (math.cos(a) * 0.42, math.sin(a) * 0.42, 1), 0.66, 0.24)
        for s in (-1, 1):  # two on the neck
            spike(k, (s * 0.24, -0.72, 0.96), (s * 0.5, 0.1, 1), 0.34, 0.13)
        for s in (-1, 1):  # flat triangles along the flank
            for y, w, h in ((-0.46, 0.27, 0.46), (0.12, 0.31, 0.54), (0.7, 0.27, 0.46)):
                x = 0.8 * math.sqrt(1 - ((y - 0.1) / 0.98) ** 2)
                spike(k, (s * (x - 0.02), y, 0.64), (s, 0.25 * (y - 0.1), 0.3), h * 0.85, w * 0.58)
            for y0, x0, w in ((-0.5, 0.68, 0.075), (0.62, 0.66, 0.08)):
                for d in (-38, 0, 38):
                    q = math.radians(-90 + s * 14 + d)
                    blob(k, (s * x0 + math.cos(q) * 0.17, y0 + math.sin(q) * 0.17, 0.06), (w, w, 0.065), "w5_hoof", 10, 6)
    with placed(k, body @ head_l):
        for s in (-1, 1):
            at = touch(face, (s * 0.9, -0.28, 0.035), (-s, 0.05, 0))
            n = out_of(face, at)
            out = (n + Vector((0, -0.55, 0.05))).normalized()
            eye(k, at - n * 0.02, out, 0.088, "w5_amber", lid=c["lid"])
            line(k, [touch(face, (s * x, y, z), (-s * 0.9, dy, 0), 0.002) for x, y, z, dy in ((0.8, -0.2, -0.125, 0), (0.8, -0.32, -0.15, 0), (0.7, -0.46, -0.14, 0), (0.6, -0.6, -0.135, 0.1))] + [touch(face, (s * 0.05, -1.2, -0.14), (0, 1, 0), 0.002)], 0.014)
            p = touch(face, (s * 0.7, -0.58, 0.02), (-s, 0, 0))
            blob(k, p, (0.014, 0.036, 0.024), "z3_ink", 9, 6)
        for x, y, w, d in ((0, 0.02, 0.15, 0.15), (0, -0.27, 0.13, 0.14), (-0.235, -0.12, 0.1, 0.17), (0.235, -0.12, 0.1, 0.17)):  # the broad plates of the helmet
            p = touch(face, (x, y, 1.0), (0, 0, -1))
            n = out_of(face, p)
            M = Matrix.Translation(p) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
            D.tint(k, k.loft([[M @ Vector((math.cos(TAU * (j + 0.5) / 6) * w * f, math.sin(TAU * (j + 0.5) / 6) * d * f, z)) for j in range(6)] for f, z in ((1.0, -0.05), (0.98, 0.004), (0.8, 0.022), (0.3, 0.026))], "z3_hide"), (180, 138, 100))


PLUSH = ((0, 0.75), (0.3, 1.0), (0.62, 0.78), (1, 0.04))


def ruby(k, M, size, shades=((84, 2, 20), (206, 14, 44), (255, 110, 104))):
    """A polished oval stone: dark at the rim, lit from within, one clear highlight."""
    m, n = 9, 24
    deep, main, glow = (col(*c) for c in shades)
    V, c, faces = [], [], []
    for i in range(m):
        a = math.radians(4 + 104 * i / m)
        for j in range(n):
            b = TAU * j / n
            V.append((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
    V.append((0, 0, 1))
    V.append((0, 0, math.cos(math.radians(100))))
    V = np.array(V)
    x, y = V[:, 0], V[:, 1]
    r = np.hypot(x, y)
    back = V[:, 2] < 0.02
    q = mix(np.tile(main, (len(V), 1)), deep, 0.8 * step(0.55, 1.0, np.where(back, 1, r)))
    q = mix(q, glow, 0.8 * step(1, 0, np.hypot((x + 0.1) / 0.75, (y + 0.45) / 0.45)))
    for i in range(m - 1):
        faces += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    faces += [(m * n, (j + 1) % n, j) for j in range(n)]
    faces += [((m - 1) * n + j, (m - 1) * n + (j + 1) % n, m * n + 1) for j in range(n)]
    P = [tuple(M @ Vector((a * size[0], b * size[1], h * size[2]))) for a, b, h in V.tolist()]
    faces = [f[::-1] for f in faces]
    mesh(k, P, faces, q, "w5_gem")
    p = Vector((0.3, 0.38, 0))
    p.z = math.sqrt(1 - p.length_squared)
    w = Vector([a * b for a, b in zip(p, size)])
    nn = Vector([a / b for a, b in zip(p, size)]).normalized()
    blob(k, M @ w, (size[0] * 0.19, size[1] * 0.24, size[2] * 0.08), "label", 10, 6, (M.to_3x3().normalized() @ nn).to_track_quat("Z", "Y").to_matrix())


MORE = {
    "w5_nose": sol((56, 34, 40), (86, 56, 62)),
    "w5_gem": ("skin", dict(grain=0.0)),
    "w5_rainbow": ("w5_rainbow", dict(colours=[(150, 84, 206), (62, 124, 226), (44, 190, 170), (118, 206, 80), (255, 214, 70), (252, 146, 56), (236, 78, 92)])),
    "w5_gold": sol((214, 150, 40), (255, 216, 104)),
    "w5_claw": sol((52, 46, 52), (84, 74, 78)),
    "w5_egg": ("blotch", dict(c0=(206, 232, 222), c1=(176, 214, 206), scale=1.5, at=0.5, soft=0.3)),
    "w5_hoof": sol((92, 78, 62), (128, 108, 86)),
    "w5_red": sol((186, 16, 44), (250, 74, 84), 2.5),
    "w5_blue": sol((22, 84, 210), (84, 176, 255), 2.5),
    "w5_green": sol((8, 142, 84), (74, 226, 140), 2.5),
    "w5_amber": sol((214, 128, 36), (246, 172, 62)),
}
B.PAINTS.update(MORE)
B.FINISH.update({"w5_nose": dict(ao_dist=0.35, ao_amt=0.3, edge_amt=0.1, edge_r=0.03), "w5_gem": dict(ao_amt=0.0, edge_amt=0.0), "w5_amber": dict(ao_amt=0.0, edge_amt=0.0),
                 "w5_rainbow": dict(ao_dist=0.2, ao_amt=0.2, edge_amt=0.0), "w5_gold": dict(ao_dist=0.35, ao_amt=0.4, edge_amt=0.2, edge_r=0.03),
                 **{q: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.0) for q in ("w5_egg", "w5_hoof")},
                 **{q: dict(ao_dist=0.2, ao_amt=0.3, edge_amt=0.7, edge_r=0.03) for q in ("w5_red", "w5_blue", "w5_green")},
                 "w5_claw": dict(ao_dist=0.35, ao_amt=0.4, edge_amt=0.0)})

def kosmoceratops_horn(k, rng):
    """It blows its own horn: a great hollow sheath, bell up, with the whole frill spread out behind the tune."""
    D.ready(k)
    if not k.bm.verts.layers.float_vector.get("tint"):
        k.bm.verts.layers.float_vector.new("tint")
    head = Matrix.Translation((0.42, 0.12, 1.5)) @ turned(38, 4) @ Matrix.Scale(1.22, 4)
    loc, sc = into(head)

    def frill(H):
        tilt = into(Matrix.Translation((0, 0.24, 0.12)) @ Matrix.Rotation(math.radians(-24), 4, "X"))[0](H)
        return oval_(tilt, (0, 0, 0.2), (0.74, 0.095, 0.44))

    def skull(H):
        m = mirrored(H)
        d = join(0.1, oval_(H, (0, 0.02, 0.0), (0.27, 0.33, 0.27)), cone_(H * np.array((1, 1, 0.92)), (0, -0.15, -0.05), (0, -0.46, -0.1), 0.23, 0.165))
        beak = join(0.05, cone_(H, (0, -0.52, -0.08), (0, -0.68, -0.16), 0.14, 0.075), cone_(H, (0, -0.68, -0.16), (0, -0.72, -0.26), 0.07, 0.03))
        jaw = cone_(H, (0, -0.1, -0.2), (0, -0.58, -0.24), 0.14, 0.075)
        cheek = cone_(m, (0.22, 0.04, -0.14), (0.45, 0.12, -0.25), 0.1, 0.03)
        blade_ = oval_(H, (0, -0.32, 0.15), (0.035, 0.12, 0.11))
        brow = cone_(m, (0.17, -0.2, 0.13), (0.24, 0.02, 0.17), 0.055, 0.05)
        return smin(join(0.04, join(0.06, d, beak, jaw), cheek, blade_), brow, 0.05)

    def face(H):
        return smin(skull(H), frill(H), 0.06)

    def body(P):
        m = P.copy()
        d = join(0.16, oval_(P, (0.3, 0.36, 0.72), (0.5, 0.5, 0.6)), cone_(P, (0.32, 0.26, 1.1), (0.4, 0.14, 1.4), 0.3, 0.26))
        d = smin(d, tube_(P, curve([(0.5, 0.75, 0.42), (0.85, 0.9, 0.26), (1.15, 0.72, 0.14), (1.28, 0.42, 0.1)], 4), np.linspace(0.26, 0.05, 13)), 0.12)
        for x, y, a in ((-0.12, -0.12, -128), (0.78, 0.02, -68)):  # it sits, hind feet out in front
            q = math.radians(a)
            d = smin(d, oval_(m, (x, y + 0.14, 0.34), (0.25, 0.3, 0.3)), 0.08)
            d = smin(d, cone_(m, (x, y, 0.13), (x + math.cos(q) * 0.2, y + math.sin(q) * 0.2, 0.12), 0.15, 0.14), 0.07)
        for a, b, e in (((0.0, 0.12, 1.02), (-0.22, -0.14, 0.86), (-0.38, -0.42, 0.98)), ((0.62, 0.06, 1.0), (0.46, -0.32, 0.86), (0.08, -0.62, 1.02))):
            d = smin(d, tube_(m, curve([a, b, e], 4), np.linspace(0.16, 0.105, 9)), 0.06)
        return np.maximum(d, -P[:, 2])

    def whole(P):
        return smin(body(P), face(loc(P)) * sc, 0.07)
    hide, back, belly, mark, web, bloom = col(166, 142, 122), col(108, 90, 84), col(226, 206, 178), col(66, 52, 50), col(196, 164, 168), col(118, 74, 152)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        c = mix(flat(P, hide), belly, step(0.0, -0.6, N[:, 1]) * step(0.5, 0.2, np.abs(P[:, 0] - 0.28)) * step(1.35, 1.1, P[:, 2]) * step(0.2, 0.45, P[:, 2]))
        c = mix(c, back, 0.8 * step(0.2, 0.8, N[:, 1]))
        f = mix(flat(P, hide), belly, step(-0.1, -0.24, z))
        f = mix(f, back, 0.7 * step(0.1, 0.28, z) * step(-0.05, -0.2, y))
        f = mix(f, mark, step(-0.5, -0.57, y))
        q = np.sqrt((x / 0.7) ** 2 + ((z - 0.3) / 0.42) ** 2)  # the frill: a dark rim round one broad bloom on each side
        w = mix(flat(P, web), bloom, step(0.42, 0.28, np.sqrt(((np.abs(x) - 0.36) / 0.8) ** 2 + ((z - 0.33) / 0.9) ** 2)))
        w = mix(w, mark, 0.75 * step(0.8, 0.95, q))
        f = mix(f, w, step(0.05, 0.0, frill(H)) * step(0.0, 0.05, skull(H)))
        return mix(c, f, step(0.07, 0.0, face(H)))
    sculpt(k, whole, (-0.9, -1.0, -0.06), (1.6, 1.3, 2.7), 0.046, paint, 0.32, lambda P: 0.25 * step(0.08, 0.0, skull(loc(P))))
    bone = lambda p: (240, 226, 194)
    with placed(k, head):
        for s in (-1, 1):
            at = touch(skull, (s * 0.9, -0.2, 0.06), (-s, 0, 0), 0.0)
            out = Vector((s, -0.55, 0.08)).normalized()
            eye(k, at - out * 0.02, out, 0.085, lid=(128, 106, 92))
            blob(k, touch(skull, (s * 0.9, -0.5, -0.04), (-s, 0, 0), 0.0), (0.012, 0.03, 0.02), "z3_ink", 8, 6)
            # the brow horns: up and out, then down to a point
            D.tint(k, D.tube(k, curve([(s * 0.17, -0.12, 0.16), (s * 0.3, -0.16, 0.38), (s * 0.5, -0.18, 0.46), (s * 0.68, -0.2, 0.36), (s * 0.74, -0.22, 0.2)], 4), [0.085 * (1 - (i / 16) ** 1.6) + 0.006 for i in range(17)], 9), bone)
        # the hooks: eight broad ones folded forward over the edge, and one at each side
        R = Matrix.Translation((0, 0.24, 0.12)) @ Matrix.Rotation(math.radians(-24), 4, "X")
        for i in range(8):
            a = math.radians(90 + (i - 3.5) * 13.5)
            e = Vector((math.cos(a) * 0.7, 0.0, 0.2 + math.sin(a) * 0.42))
            o = Vector((math.cos(a) * 0.6, 0, math.sin(a))).normalized()
            pts = [R @ (e - o * 0.05), R @ (e + o * 0.05 + Vector((0, -0.03, 0))), R @ (e + o * 0.02 + Vector((0, -0.13, 0))), R @ (e - o * 0.12 + Vector((0, -0.17, 0)))]
            pts = curve(pts, 3)
            wide = R.to_3x3() @ Vector((-math.sin(a), 0, math.cos(a)))
            ups = [tuple(wide.cross((pts[min(j + 1, 9)] - pts[max(j - 1, 0)]).normalized()).normalized()) for j in range(10)]
            D.Hide(k, [(*p, 0.098 * (1 - (j / 9) ** 2 * 0.7), 0.035, 0.035) for j, p in enumerate(pts)], (232, 212, 176), 1, 8, ups=ups)
        for s in (-1, 1):
            D.tint(k, D.tube(k, curve([R @ Vector((s * 0.62, 0, 0.26)), R @ Vector((s * 0.82, -0.02, 0.24)), R @ Vector((s * 0.95, -0.03, 0.08))], 4), [0.095 * (1 - (i / 8) ** 1.7) + 0.006 for i in range(9)], 9), bone)
    # the horn: from the beak down, round and up into its bell
    lip = head @ Vector((0, -0.7, -0.21))
    pts = curve([lip + (head.to_3x3() @ Vector((0, 0.04, 0.0))), lip + Vector((-0.12, -0.16, -0.2)), Vector((-0.42, -0.72, 0.9)), Vector((-0.86, -0.66, 0.98)), Vector((-1.06, -0.5, 1.4)), Vector((-1.12, -0.46, 1.84))], 5)
    n = len(pts) - 1
    r = [0.06 + 0.17 * (i / n) + 0.21 * max(0, (i / n - 0.6) / 0.4) ** 2 for i in range(n + 1)]
    d = (pts[-1] - pts[-3]).normalized()

    def horn(p):
        t = min(range(n + 1), key=lambda i: (pts[i] - p).length) / n
        return D.mix(D.mix((70, 52, 48), (206, 160, 106), D.step(0.0, 0.45, t)), (252, 236, 200), D.step(0.45, 0.95, t))
    vs = list(D.tube(k, pts + [pts[-1] + d * 0.012, pts[-1] - d * 0.16, pts[-1] - d * 0.3], r + [r[-1] * 0.88, r[-1] * 0.7, 0.02], 20))
    D.tint(k, vs, horn)
    D.tint(k, vs[20 * (n + 1):], (92, 62, 48))  # hollow
    k.tube([pts[-1] + q for q in A.ring(r[-1] * 0.93, (0, 0, 0), 22, d.to_track_quat("Z", "Y").to_matrix())], 0.035, "w5_gold", 7, closed=True)
    i = int(n * 0.42)
    w = (pts[i + 1] - pts[i - 1]).normalized()
    k.tube([pts[i] + q for q in A.ring(r[i] * 1.02, (0, 0, 0), 16, w.to_track_quat("Z", "Y").to_matrix())], 0.035, "w5_gold", 7, closed=True)


MODELS = {
    "Good_KosmoceratopsHorn": kosmoceratops_horn,
    "Good_CarbuncleFur": carbuncle_fur, "Good_CaihongFeather": caihong_feather, "Good_PulmonoscorpiusShell": pulmonoscorpius_shell,
    "Good_AnkylosaurusEgg": ankylosaurus_egg,
}
MODELS = {name: F.fitted(make) for name, make in MODELS.items()}


PLAIN_BAKE = B.bake_object


def bake_object(o, name, size, others):
    (F.bake_object if "lock" in o.data.attributes else PLAIN_BAKE)(o, name, size, others)
    for extra in ("tint", D.LAYER):  # only the painting needed them
        if extra in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[extra])


B.bake_object = bake_object


def main():
    F.MODELS = A.MODELS = MODELS
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z5"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z5.glb")
    A.TEXTURE = "animal_items_w2z5_draft" if A.DRAFT else "animal_items_w2z5"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z5.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
