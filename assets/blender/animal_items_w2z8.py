"""What the animals of World 2's zone 8 (the Lava Fields) give, all in ONE file: a shed skin, a scale, two eggs and a tooth.
Each is carried, held or worn by its animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z8.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z8.py --draft      # small quick bake into /tmp/goods_w2z8
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z8.glb and assets/textures/animal_items_w2z8.png. A pack like animal_items.py, whose
export it uses. Bodies and heads are sculpted as in animal_items_w2z2.py; the skulls are lofted from the measured sections of
assets/blender/<species>.py, drawn chunkier, in the first colour of each animal. Eyes and toes come from animal_items_w2z3.py.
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
import animal_items_w2z2 as S  # noqa: E402
import animal_items_w2z3 as D  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
from dino_common import Trunk, fbm  # noqa: E402

TAU, UP = math.tau, Vector((0, 0, 1))
sol, curve, ball, blob = A.sol, A.curve, A.ball, A.blob
smin, step, mix, cone_, oval_ = S.smin, S.step, S.mix, S.cone_, S.oval_
col, turned, into, join, tube_, sculpt, touch, flat = S.col, S.turned, S.into, S.join, S.tube_, S.sculpt, S.touch, S.flat

PAINTS = {
    "w8_ember": sol((66, 26, 18), (104, 42, 24)),
    "w8_mouth": sol((44, 26, 26), (58, 36, 34)),
    "w8_tooth": sol((236, 220, 186), (255, 248, 226), 2),
    "w8_water": sol((46, 128, 168), (116, 196, 214), 1.2),
    "w8_foam": sol((170, 222, 230), (222, 246, 246), 1.6),
    "w8_yellow": sol((206, 176, 52), (240, 214, 92)),
    "w8_claw": sol((52, 44, 42), (80, 68, 62), 2),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.12, edge_r=0.03) for key in PAINTS})
B.FINISH["w8_mouth"] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def start(k):
    """Both colour layers have to be there before the first shape: adding one later would lose the vertices held."""
    D.ready(k)
    if not k.bm.verts.layers.float_vector.get("tint"):
        k.bm.verts.layers.float_vector.new("tint")


def loft(stations, wide=None):
    """A part of a head from its sections (length ahead of the skull's back, height, half width, up, down, squareness), in a
    frame that looks along -y. `wide(a)` makes it broader at length a."""
    T = Trunk(stations, 60)

    def f(H):
        a = -H[:, 1]
        w = wide(a) if wide else 1.0
        return T(np.stack([H[:, 0] / w, a, H[:, 2]], 1)) * np.minimum(w, 1.0)
    return f


def pair(f, *more):
    """The same shape on both sides: f gets the points with x turned positive."""
    return lambda H: f(np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1), *more)


def bell(x, at, half):
    """1 at `at`, 0 from `half` away."""
    return 1 - step(0.0, half, np.abs(x - at))


def out_of(sdf, p, e=0.02):
    """Which way is out of the skin at p."""
    p = np.array(tuple(p), float)
    return Vector([float(sdf((p + d)[None])[0] - sdf((p - d)[None])[0]) for d in np.eye(3) * e]).normalized()


def lay_line(k, sdf, pts, d, r, key="w8_mouth", lift=0.004):
    """A line on the skin through the points, each brought down to it along d (a direction, or one for each point)."""
    ds = d if isinstance(d, list) else [d] * len(pts)
    S.line(k, [touch(sdf, p, q, lift) for p, q in zip(pts, ds)], r, key)


def drawn(k, verts, colour):
    return D.tint(k, verts, colour)


def drawn_egg(k, h, M, colour, sides=30, rows=20):
    """An egg coloured by colour(z), z 0 at its foot and 1 at its top."""
    n = len(k.bm.verts)
    A.egg(k, h, "z3_hide", M, sides, rows)
    k.bm.verts.ensure_lookup_table()
    inv = M.inverted()
    for v in k.bm.verts[n:]:
        D.draw(k, v, colour((inv @ v.co).z / h))


def horn(k, pts, radii, c0, c1, sides=14, per=4):
    """A smooth horn from colour c0 at the root to c1 at the tip."""
    line = curve(pts, per)
    n = len(line) - 1
    rad = [float(np.interp(i / n, np.linspace(0, 1, len(radii)), radii)) for i in range(n + 1)]
    vs = D.tube(k, line, rad, sides)
    for i, v in enumerate(vs):
        j = min(range(n + 1), key=lambda q: (line[q] - v.co).length)
        D.draw(k, v, D.mix(c0, c1, D.step(0.1, 0.95, j / n)))


def fang(k, root, tip, r, key="w8_tooth", bend=(0, 0, 0)):
    root, tip = Vector(root), Vector(tip)
    k.tube([root, root.lerp(tip, 0.5) + Vector(bend), tip], [r, r * 0.72, r * 0.12], key, 8)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def carnotaurus_egg(k, rng):
    """An egg cup with a temper: the short deep face is the cup, and its two horns keep hold of the egg."""
    start(k)
    hide, back, band, belly, snout = col(196, 62, 52), col(108, 38, 40), col(58, 34, 38), col(214, 178, 160), col(128, 58, 56)
    M = Matrix.Translation((0, 0.42, 1.2)) @ turned(10, 4) @ Matrix.Scale(0.62, 4)
    loc, sc = into(M)
    wide = lambda a: np.interp(a, [-0.2, 0.9, 1.7, 2.6], [1.5, 1.5, 1.22, 1.16])
    skull = loft([(-0.16, 0.0, 0.5, 0.5, 0.5), (0.33, 0.02, 0.6, 0.62, 0.6, 2.2), (0.82, 0.0, 0.59, 0.72, 0.6, 2.4), (1.23, 0.0, 0.5, 0.78, 0.57, 2.5), (1.65, 0.0, 0.42, 0.74, 0.54, 2.6),
                  (1.98, 0.0, 0.39, 0.67, 0.53, 2.6), (2.25, 0.0, 0.37, 0.57, 0.52, 2.7), (2.46, 0.0, 0.33, 0.45, 0.5, 2.7), (2.58, 0.0, 0.25, 0.29, 0.46, 2.5)], wide)
    jaw = loft([(0.05, -0.46, 0.44, 0.22, 0.3), (0.5, -0.46, 0.47, 0.22, 0.5, 2.3), (1.05, -0.46, 0.43, 0.22, 0.47, 2.4), (1.65, -0.46, 0.36, 0.22, 0.37, 2.5),
                (2.09, -0.42, 0.33, 0.22, 0.31, 2.5), (2.42, -0.36, 0.28, 0.17, 0.25, 2.5), (2.54, -0.32, 0.21, 0.09, 0.16, 2.3)], wide)
    drop = np.array(Matrix.Rotation(math.radians(12), 3, "X"))  # the jaw hangs open a little, from its joint

    def hung(H):
        return (H - (0, -0.25, -0.4)) @ drop + (0, -0.25, -0.4)
    seat = Vector((0, 0.16, 1.24))  # where the egg stands

    def face(H):
        a, b = -H[:, 1], H[:, 2]
        cheek = pair(lambda Q: join(0.12, oval_(Q, (0.62, -0.62, -0.12), (0.36, 0.55, 0.44)), oval_(Q, (0.52, -1.4, 0.68), (0.24, 0.4, 0.15))))(H)
        d = join(0.14, skull(H), cheek)
        return join(0.05, d, jaw(hung(H)))

    def beast(P):
        bowl = oval_(P, (0, 0.16, 1.4), (0.68, 0.66, 0.62))
        neck = tube_(P, [(0, 0.2, 0.2), (0, 0.24, 0.55), (0, 0.24, 0.95)], (0.5, 0.41, 0.5))
        H = loc(P)
        d = join(0.16, join(0.14, face(H) * sc, bowl), neck)
        d = -smin(-d, 1.76 - P[:, 2], 0.1)
        boss = pair(lambda Q: cone_(Q, (0.52, -1.1, 0.62), (0.86, -1.04, 0.86), 0.33, 0.27))(H) * sc
        inside = oval_(P, (0, 0.16, 1.92), (0.56, 0.55, 0.74))
        return np.maximum(-smin(-smin(d, boss, 0.1), inside, 0.05), 0.12 - P[:, 2])

    def paint(P, N):
        H = loc(P)
        x, a, b = H[:, 0], -H[:, 1], H[:, 2]
        wob, wild = fbm(P, 1.6, 3, 1) - 0.5, fbm(P, 4.0, 3, 2) - 0.5
        on = step(0.25, 0.9, a) * step(0.75, 0.95, P[:, 2] + 0.25 * step(0.3, 1.2, a))
        c = flat(P, hide)
        c = mix(c, belly, 0.9 * on * step(-0.55, -0.85, b + 0.25 * wob))
        c = mix(c, back, 0.8 * on * step(0.3, 0.7, b + 0.3 * wob))
        c = mix(c, snout, 0.8 * on * step(1.95, 2.4, a + 0.3 * wob) * step(-0.55, -0.3, b))
        streak = np.hypot(((a - 0.95) * 0.86 + (b - 0.2) * 0.5) / 0.5, ((a - 0.95) * -0.5 + (b - 0.2) * 0.86) / 0.16)
        c = mix(c, band, 0.55 * on * step(1.3, 0.5, streak + wild))
        mouth = step(0.0, -0.05, b + 0.45) * step(0.02, 0.05, hung(H)[:, 2] + 0.33) * step(0.93, 1.05, a) * step(-0.2, 0.1, 0.55 - np.abs(N @ np.array(M.to_3x3().normalized())[:, 0]))
        c = mix(c, col(98, 36, 38), mouth)
        # neck and foot: broad dark bands, a pale throat
        low = step(0.95, 0.8, P[:, 2]) * (1 - on)
        c = mix(c, belly, 0.85 * low * step(-0.35, -0.85, N[:, 1]) * step(0.45, 0.25, np.abs(P[:, 0])) * step(0.1, 0.25, P[:, 2]))
        c = mix(c, band, 0.8 * bell(P[:, 2] + 0.12 * wob, 0.62, 0.13) * step(-0.75, -0.3, N[:, 1]))
        c = mix(c, back, 0.75 * (1 - on) * step(0.0, 0.7, N[:, 1]) * step(0.8, 1.0, P[:, 2]))
        inner = step(0.02, -0.02, oval_(P, (0, 0.16, 1.92), (0.575, 0.565, 0.755)))
        c = mix(c, belly * 0.86, np.maximum(inner, step(1.66, 1.7, P[:, 2]) * step(0.3, 0.6, N[:, 2]) * step(-0.75, -0.55, P[:, 1] - 0.16)))
        return c * (1 + 0.22 * wob + 0.14 * wild)[:, None]
    sculpt(k, beast, (-1.1, -1.5, -0.12), (1.1, 1.1, 2.1), 0.034, paint, 0.2, lambda P: 0.45 * step(0.08, 0.0, face(loc(P))) * step(0.5, 0.9, -loc(P)[:, 1]))
    drawn(k, k.lathe([(0, 0), (0.68, 0), (0.75, 0.05), (0.75, 0.12), (0.68, 0.18), (0.54, 0.22), (0, 0.24)], 30, "z3_hide", at=(0, 0.2, 0)), (84, 46, 42))
    drawn_egg(k, 1.36, Matrix.Translation(seat), lambda z: D.mix((226, 150, 108), (255, 240, 214), D.step(0.2, 0.62, z)))
    for s in (-1, 1):
        at = touch(beast, M @ Vector((s * 1.4, -1.38, 0.4)), M.to_3x3() @ Vector((-s, 0.25, 0)))
        out = out_of(beast, at)
        D.eye(k, at - out * 0.035, out + Vector((0, -0.75, 0)), 0.14, lid=(116, 48, 38))
        for a, x, L in ((1.4, 0.5, 0.13), (1.78, 0.44, 0.17), (2.14, 0.38, 0.16), (2.42, 0.2, 0.12)):  # a few upper teeth
            t = M @ Vector((s * (x - 0.03), -a, -0.42))
            fang(k, t, t - UP * (L + 0.02), 0.052)
        n = touch(beast, M @ Vector((s * 0.8, -2.36, 0.2)), M.to_3x3() @ Vector((-s, 0.25, 0)))
        o = out_of(beast, n)
        blob(k, n - o * 0.004, (0.05, 0.014, 0.032), "w8_mouth", 10, 6, (-o).to_track_quat("Y", "Z").to_matrix())
        horn(k, [M @ Vector((s * 0.56, -1.08, 0.62)), M @ Vector((s * 0.86, -1.04, 0.88)), Vector((s * 0.76, -0.04, 2.04)), Vector((s * 0.66, 0.04, 2.28))], (0.185, 0.175, 0.12, 0.02), (48, 44, 46), (96, 88, 86))


def hung_jaw(jaw, joint, deg):
    """The jaw turned down by `deg` about its joint (length ahead, height), and the function that takes points into it."""
    R, c = np.array(Matrix.Rotation(math.radians(deg), 3, "X")), np.array((0, -joint[0], joint[1]))

    def back(H):
        return (H - c) @ R + c
    return (lambda H: jaw(back(H))), back


def trex_tooth(k, rng):
    """One tooth, far too much for two tiny arms. The big head has to look over the top."""
    start(k)
    hide, back, band, belly = col(98, 90, 88), col(56, 52, 56), col(224, 112, 44), col(192, 180, 166)
    M = Matrix.Translation((0.02, 0.62, 2.12)) @ turned(12, 3) @ Matrix.Scale(0.45, 4)
    loc, sc = into(M)
    skull = loft([(-0.12, 0, 0.6, 0.42, 0.45), (0.35, 0.02, 0.9, 0.54, 0.52, 2.3), (0.8, 0.02, 0.92, 0.58, 0.55, 2.4), (1.15, 0.02, 0.7, 0.6, 0.56, 2.4), (1.5, 0, 0.53, 0.56, 0.56, 2.5),
                  (2.1, 0, 0.47, 0.5, 0.55, 2.6), (2.6, 0, 0.43, 0.43, 0.52, 2.6), (2.95, -0.04, 0.35, 0.32, 0.44, 2.5), (3.14, -0.08, 0.2, 0.18, 0.3)])
    jaw, hung = hung_jaw(loft([(0.2, -0.72, 0.7, 0.2, 0.45), (0.6, -0.72, 0.78, 0.2, 0.5, 2.3), (1.2, -0.7, 0.53, 0.2, 0.42, 2.4), (2.0, -0.68, 0.43, 0.2, 0.34, 2.5), (2.7, -0.66, 0.37, 0.18, 0.28, 2.4), (2.98, -0.64, 0.24, 0.1, 0.18)]), (0.3, -0.5), 6)

    def face(H):
        brow = pair(lambda Q: join(0.1, oval_(Q, (0.55, -1.06, 0.52), (0.24, 0.42, 0.12)), oval_(Q, (0.62, -0.62, -0.12), (0.42, 0.5, 0.46))))(H)
        return join(0.05, join(0.16, skull(H), brow), jaw(H))
    tail = curve([(0, 0.75, 0.86), (0.36, 1.1, 0.6), (0.82, 1.06, 0.33), (1.16, 0.84, 0.2), (1.44, 0.5, 0.15)], 4)

    def body(P):
        d = join(0.2, oval_(P, (0, 0.55, 0.98), (0.5, 0.5, 0.58)), oval_(P, (0, 0.3, 1.18), (0.42, 0.34, 0.4)))
        d = smin(d, tube_(P, [(0, 0.45, 1.3), (0, 0.68, 1.72), (0, 0.64, 2.08)], (0.4, 0.35, 0.34)), 0.18)
        d = smin(d, tube_(P, tail, np.interp(np.linspace(0, 1, len(tail)), [0, 0.35, 0.7, 1], [0.42, 0.29, 0.15, 0.035])), 0.16)
        legs = pair(lambda Q: join(0.1, oval_(Q, (0.52, 0.42, 0.68), (0.29, 0.42, 0.42)), cone_(Q, (0.62, 0.2, 0.52), (0.66, 0.42, 0.24), 0.2, 0.13), cone_(Q, (0.66, 0.42, 0.22), (0.68, 0.1, 0.1), 0.13, 0.12)))(P)
        return smin(d, legs, 0.12)

    def beast(P):
        return np.maximum(smin(body(P), face(loc(P)) * sc, 0.12), 0.0 - P[:, 2])

    def paint(P, N):
        H = loc(P)
        a, b = -H[:, 1], H[:, 2]
        x, y, z = P.T
        wob, wild = fbm(P, 1.4, 3, 1) - 0.5, fbm(P, 4.0, 3, 2) - 0.5
        on = step(0.06, -0.04, face(H) * sc)
        c = flat(P, hide)
        # broad stripes over the tail, the back and the thighs
        c = mix(c, back, 0.85 * step(0.0, 0.8, N[:, 2] + 0.5 * N[:, 1] + 0.6 * wob))
        run = np.where(x > 0.25, 1.35 * x - 0.5 * y + 0.9, 1.5 * z) * step(0.55, 0.75, y) + 1.5 * z * step(0.75, 0.55, y)
        c = mix(c, band, 0.85 * (1 - on) * step(0.4, 0.65, 0.5 + 0.5 * np.cos(TAU * (run + 0.35 * wob) / 0.56)) * step(-0.75, -0.2, N[:, 1] + 0.5 * np.abs(N[:, 0])) * step(0.25, 0.4, z + 0.35 * step(0.7, 0.9, x)))
        c = mix(c, belly, 0.9 * (1 - on) * step(-0.35, -0.8, N[:, 1]) * step(0.42, 0.3, np.abs(x)) * step(0.4, 0.6, z))
        # face: a dark crown and snout, a warm streak along the cheek
        f = mix(flat(P, hide), belly, 0.85 * step(-0.55, -0.95, b + 0.3 * wob))
        f = mix(f, band, 0.7 * step(0.34, 0.12, np.abs(b + 0.16 + 0.3 * wild)) * step(1.15, 0.6, a + 0.6 * wob))
        f = mix(f, back, 0.9 * step(0.12, 0.45, b + 0.35 * wob))
        gap = step(-0.42, -0.5, b) * step(0.0, 0.04, hung(H)[:, 2] + 0.62) * step(1.15, 1.3, a)
        f = mix(f, col(104, 40, 42), gap)
        c = c * (1 - on[:, None]) + f * on[:, None]
        return c * (1 + 0.25 * wob + 0.16 * wild)[:, None]
    sculpt(k, beast, (-1.2, -1.2, -0.12), (1.7, 1.75, 2.65), 0.04, paint, 0.215, lambda P: 0.1 * step(0.08, 0.0, face(loc(P)) * sc))
    dark = (70, 55, 48)
    for s in (-1, 1):
        at = touch(beast, M @ Vector((s * 0.5, -3, 0.26)), M.to_3x3() @ Vector((s * 0.08, 1, 0)))
        out = out_of(beast, at)
        D.eye(k, at - out * 0.03, out + Vector((0, -0.8, 0)), 0.11, lid=(62, 56, 58), iris="w8_yellow")
        for a, x, L in ((1.66, 0.4, 0.07), (1.42, 0.5, 0.09), (1.18, 0.58, 0.11), (0.94, 0.61, 0.12), (0.7, 0.57, 0.1)):  # short spikes along the brow
            p = touch(beast, M @ Vector((s * x, -a, 1.5)), M.to_3x3() @ Vector((0, 0, -1)))
            d = (M.to_3x3() @ Vector((s * 0.7, 0.5, 0.7))).normalized()
            horn(k, [p - d * 0.05, p + d * L * 0.5, p + d * L + Vector((0, 0.02, 0))], [0.05, 0.036, 0.006], (62, 58, 60), (214, 210, 202), 7, 1)
        n = touch(beast, M @ Vector((s * 0.9, -2.86, 0.06)), M.to_3x3() @ Vector((-s, 0.3, 0)))
        o = out_of(beast, n)
        blob(k, n - o * 0.004, (0.042, 0.012, 0.026), "w8_mouth", 10, 6, (-o).to_track_quat("Y", "Z").to_matrix())
        for a, x, L in ((1.55, 0.44, 0.12), (2.0, 0.4, 0.17), (2.45, 0.36, 0.15), (2.82, 0.22, 0.12)):
            t = M @ Vector((s * x, -a, -0.46))
            fang(k, t, t - UP * L, 0.045)
        for d in (-26, 0, 26):
            D.toe(k, (s * 0.68, 0.08), -90 + s * 8 + d, 0.25 if d else 0.3, 0.075, dark)
        # the arms: tiny, two fingers each
        D.Hide(k, [(s * 0.36, 0.1, 1.24, 0.12), (s * 0.56, -0.04, 1.06, 0.09), (s * 0.5, -0.3, 1.1, 0.07)], (124, 98, 80), 4, 12)
        for j in (-1, 1):
            q = [Vector((s * 0.5, -0.3, 1.1 + 0.02 * j)), Vector((s * 0.49, -0.45, 1.1 + 0.06 * j)), Vector((s * 0.4, -0.6, 1.08 + 0.07 * j))]
            drawn(k, D.tube(k, curve(q, 3), [0.05, 0.048, 0.046, 0.043, 0.04, 0.036, 0.03], 8), (124, 98, 80))
            k.tube([q[2] + Vector((s * 0.02, 0.03, 0)), q[2] + Vector((-s * 0.05, -0.03, -0.01)), q[2] + Vector((-s * 0.11, -0.03, -0.03))], [0.036, 0.028, 0.006], "w8_claw", 7)
    # the tooth
    def enamel(s, h, a, p):
        q = D.mix((150, 98, 60), (214, 168, 114), D.step(1.5, 1.28, p.z))
        q = D.mix(q, (255, 244, 216), D.step(1.27, 1.15, p.z + 0.07 * math.cos(3.2 * p.x)))
        return D.mix(q, (255, 253, 244), 0.8 * D.bump(a, 2.1, 0.45) * D.step(1.2, 1.05, p.z))
    D.Hide(k, [(0.05, -0.4, 1.35, 0.37, 0.25, 0.25), (0.04, -0.42, 1.18, 0.43, 0.3, 0.28), (0.04, -0.46, 0.92, 0.45, 0.31, 0.28), (0.05, -0.47, 0.62, 0.36, 0.26, 0.23), (-0.02, -0.44, 0.3, 0.21, 0.17, 0.15), (-0.16, -0.38, 0.04, 0.035, 0.035, 0.035)],
           enamel, 5, 24, ups=[(0, -1, 0)] * 6)


def fire_salamander_skin(k, rng):
    """Shed in one piece and left to dry on a hot rock: the empty skin lies over it like a blanket."""
    start(k)
    black, warm, lining, fire, glow = col(48, 44, 50), col(68, 60, 66), col(132, 110, 104), col(250, 128, 28), col(255, 204, 84)
    M = Matrix.Translation((0, -0.66, 1.2)) @ turned(6, 52) @ Matrix.Scale(0.6, 4)
    loc, sc = into(M)
    skull = loft([(-0.1, 0, 0.6, 0.4, 0.42), (0.4, 0, 0.72, 0.41, 0.42, 2.2), (0.75, 0, 0.75, 0.41, 0.41, 2.3), (1.1, 0, 0.72, 0.39, 0.39, 2.3), (1.45, 0, 0.62, 0.33, 0.34, 2.2), (1.7, 0, 0.47, 0.26, 0.27, 2.1), (1.83, 0, 0.28, 0.17, 0.17), (1.89, 0, 0.1, 0.07, 0.07)])
    lip = lambda a: np.interp(a, [0.5, 0.8, 1.2, 1.6, 1.9], [0.0, -0.11, -0.12, -0.05, -0.02])

    def face(H):
        a, b = -H[:, 1], H[:, 2]
        d = join(0.1, skull(H * (1, 1, 1.22)), pair(lambda Q: oval_(Q, (0.47, -1.12, 0.3), (0.25, 0.3, 0.23)))(H))
        d = join(0.08, d, pair(lambda Q: oval_(Q, (0.5, -0.38, 0.24), (0.22, 0.38, 0.2)))(H))
        return d + 0.035 * np.exp(-((b - lip(a)) / 0.04) ** 2) * step(0.5, 0.75, a)

    def rock(P):
        d = join(0.3, oval_(P, (0.04, 0.12, 0.72), (0.98, 0.84, 1.36)), oval_(P, (0.06, 0.16, 0.2), (1.16, 0.96, 0.72)), oval_(P, (-0.42, 0.2, 0.9), (0.6, 0.66, 0.85)))
        return d + 0.16 * (fbm(P, 1.5, 2, 5) - 0.5)

    def onto(pts):
        """The points brought down onto the rock, from outside."""
        c = np.array((0, 0.12, 0.6))
        return [touch(rock, c + (np.array(p, float) - c) * 3, c - np.array(p, float)) for p in pts]
    back = onto(curve([(0, -0.85, 1.2), (0, -0.66, 1.6), (0, -0.2, 2.05), (0, 0.35, 2.05), (0, 0.8, 1.5)], 4))
    tail = onto(curve([(0, 0.8, 1.5), (0.35, 1.0, 1.0), (0.85, 0.75, 0.55), (1.2, 0.2, 0.3), (1.1, -0.45, 0.16)], 5))
    limbs, tips = [], []
    for s in (-1, 1):
        for pts, fan in (([(s * 0.35, -0.7, 1.5), (s * 0.72, -0.6, 1.3), (s * 0.9, -0.6, 0.8)], 4), ([(s * 0.35, 0.32, 1.95), (s * 0.8, 0.28, 1.6), (s * 1.05, 0.1, 1.0)], 4)):
            q = onto(curve(pts, 4))
            limbs.append(q)
            d = (q[-1] - q[-3]).normalized()
            w = d.cross(out_of(rock, q[-1]))
            for j in range(fan):
                t = (j - (fan - 1) / 2) * 0.62
                tips.append(onto([q[-1], q[-1] + (d * math.cos(t) + w * math.sin(t)) * 0.2, q[-1] + (d * math.cos(t) + w * math.sin(t)) * 0.36]))

    def region(P):
        """The outline of the skin on the rock, minus inside."""
        d = tube_(P, back, np.interp(np.linspace(0, 1, len(back)), [0, 0.35, 0.75, 1], [0.5, 0.66, 0.62, 0.38]))
        d = smin(d, tube_(P, tail, np.interp(np.linspace(0, 1, len(tail)), [0, 0.5, 1], [0.34, 0.19, 0.05])), 0.12)
        for q in limbs:
            d = smin(d, tube_(P, q, np.linspace(0.23, 0.15, len(q))), 0.12)
        for q in tips:
            d = smin(d, tube_(P, q, [0.1, 0.075, 0.06]), 0.04)
        return d

    def folds(P):
        return 0.034 * np.cos(8.0 * (P[:, 1] * 0.75 - P[:, 2] * 0.65) + 2.4 * np.abs(P[:, 0])) * step(0.05, 0.35, np.abs(P[:, 0]))

    def whole(P):
        rk = rock(P)
        near = np.abs(rk) < 0.3
        out = np.array(rk)
        Q = P[near]
        reg = region(Q)
        skin = -smin(-(rk[near] - 0.07 - 0.06 * step(-0.16, 0.0, reg) - folds(Q)), -reg, 0.05)
        out[near] = np.minimum(rk[near], skin)
        return np.maximum(smin(out, face(loc(P)) * sc, 0.05), -P[:, 2])

    def paint(P, N):
        H = loc(P)
        a, b = -H[:, 1], H[:, 2]
        x, y, z = P.T
        wob, wild = fbm(P, 1.7, 3, 1) - 0.5, fbm(P, 4.5, 3, 2) - 0.5
        # the rock: dark crust above, glowing towards the ground
        heat = step(1.15, 0.0, z + 0.7 * wob)
        c = mix(flat(P, col(156, 138, 132)), col(182, 162, 152), step(0.0, 0.8, N[:, 2]))
        c = mix(c, col(214, 62, 30), step(0.35, 0.72, heat))
        c = mix(c, col(255, 134, 48), step(0.75, 1.0, heat))
        # the skin
        reg = region(P)
        rk = rock(P)
        q = mix(flat(P, black), warm, step(0.0, 0.8, N[:, 2]) * 0.7 * (0.6 + wob))
        edge = np.abs(np.abs(x + 0.05 * wob) - 0.27) - 0.09 + 0.16 * wild
        away = np.min([tube_(P, t, np.full(len(t), 0.1)) for t in limbs], 0)
        stripe = step(0.02, -0.02, edge) * step(1.0, 0.9, y)
        core = step(-0.02, -0.08, edge)
        band = step(0.02, -0.02, np.abs(np.abs(x) - 0.8 + 0.06 * wob) - 0.07) * step(0.0, -0.03, away - 0.12) * (y < 1.0)
        along = tube_(P, tail, np.full(len(tail), 0.055))
        rear = step(0.03, -0.01, along)
        q = mix(q, fire, np.maximum(np.maximum(stripe * (np.abs(x) < 0.5), band), rear))
        q = mix(q, glow, 0.85 * np.maximum(np.maximum(stripe * core, 0.6 * band), rear * step(0.0, -0.04, along)))
        for y0, lean, far in ((-0.62, 0.35, 0.95), (-0.1, -0.3, 1.1), (0.42, 0.4, 0.95)):  # cracks of fire run down from the stripes
            crack = np.abs(y - y0 - lean * (np.abs(x) - 0.3) - 0.35 * wild - 0.2 * wob)
            there = step(0.24, 0.3, np.abs(x)) * step(far, far - 0.2, np.abs(x))
            q = mix(q, fire, step(0.055, 0.03, crack) * there)
            q = mix(q, glow, 0.7 * step(0.03, 0.01, crack) * there)
        q = mix(q, lining, step(-0.075, -0.045, reg) * 0.95)
        on = step(0.02, 0.04, rk) * step(0.03, 0.0, reg)
        c = c * (1 - on[:, None]) + q * on[:, None]
        # the face
        f = mix(flat(P, black), warm, 0.6 * step(0.1, 0.45, b + 0.2 * wob))
        ex = np.abs(np.abs(H[:, 0]) - np.interp(a, [0, 0.5, 0.9, 1.5], [0.44, 0.52, 0.5, 0.42])) - 0.17
        g = step(0.02, -0.03, ex + 0.06 * wild) * step(0.02, 0.12, b) * step(1.5, 1.36, a)
        f = mix(mix(f, fire, g), glow, 0.85 * g * step(-0.04, -0.12, ex))
        on = step(0.03, 0.0, face(H) * sc)
        c = c * (1 - on[:, None]) + f * on[:, None]
        return c * (1 + 0.2 * wob + 0.14 * wild)[:, None]
    sculpt(k, whole, (-1.6, -1.8, -0.12), (1.6, 1.5, 2.6), 0.04, paint, 0.27, lambda P: np.maximum(0.3 * step(0.08, 0.0, face(loc(P)) * sc), 0.28 * step(0.1, 0.0, region(P))))
    for s in (-1, 1):
        at = touch(whole, M @ Vector((s * 1.3, -1.2, 0.52)), M.to_3x3() @ Vector((-s, 0.05, -0.22)))
        out = out_of(whole, at)
        D.eye(k, at - out * 0.045, out + Vector((0, -0.7, 0.1)), 0.135, "w8_ember", lid=(58, 50, 54))
    side = [(0.55, 0.0), (0.8, -0.11), (1.1, -0.125), (1.4, -0.09)]
    pts = [Vector((s * 1.2, -a, b)) for s, row in ((-1, side), (1, side[::-1])) for a, b in row]
    pts[4:4] = [Vector((-0.42, -2.3, -0.05)), Vector((0, -2.4, -0.03)), Vector((0.42, -2.3, -0.05))]
    ways = [Vector((1, 0, 0))] * 4 + [Vector((0.15, 1, 0)), Vector((0, 1, 0)), Vector((-0.15, 1, 0))] + [Vector((-1, 0, 0))] * 4
    lay_line(k, whole, [M @ q for q in pts], [M.to_3x3() @ d for d in ways], 0.016)


def concavenator_scale(k, rng):
    """It steps out with one great scale on its hump, rigged like the sail of a ship."""
    start(k)
    hide, back, band, belly, hump = col(160, 118, 86), col(106, 76, 56), col(84, 58, 44), col(224, 198, 164), col(240, 116, 34)
    M = Matrix.Translation((-0.66, -0.1, 1.46)) @ turned(52, 4) @ Matrix.Scale(0.46, 4)
    loc, sc = into(M)
    wide = lambda a: 1.2
    skull = loft([(0.02, 0.0, 0.3, 0.3, 0.3), (0.3, 0.0, 0.38, 0.36, 0.34, 2.3), (0.62, 0.0, 0.36, 0.38, 0.33, 2.5), (0.95, 0.0, 0.28, 0.35, 0.31, 2.6), (1.3, -0.02, 0.24, 0.3, 0.285, 2.6),
                  (1.62, -0.04, 0.21, 0.24, 0.26, 2.5), (1.85, -0.07, 0.185, 0.185, 0.225, 2.4), (1.97, -0.1, 0.14, 0.12, 0.17, 2.2), (2.03, -0.12, 0.05, 0.05, 0.07)], wide)
    jaw, hung = hung_jaw(loft([(0.05, -0.33, 0.25, 0.15, 0.24), (0.4, -0.34, 0.31, 0.16, 0.255, 2.4), (0.8, -0.34, 0.26, 0.15, 0.215, 2.5), (1.25, -0.35, 0.21, 0.13, 0.16, 2.6), (1.65, -0.355, 0.185, 0.12, 0.155, 2.7),
                               (1.87, -0.35, 0.15, 0.1, 0.145, 2.6), (1.955, -0.34, 0.07, 0.06, 0.08)], wide), (0.16, -0.23), 9)

    def face(H):
        ridge = pair(lambda Q: join(0.08, cone_(Q, (0.2, -1.24, 0.19), (0.29, -0.82, 0.33), 0.04, 0.075), cone_(Q, (0.29, -0.82, 0.33), (0.36, -0.42, 0.28), 0.075, 0.09)))(H)
        return join(0.04, join(0.1, skull(H), ridge), jaw(H))
    spine = curve([(-0.62, -0.02, 1.42), (-0.52, 0, 1.16), (-0.26, 0, 0.98), (0.12, 0, 0.98), (0.42, 0.02, 0.98), (0.74, 0.08, 1.02), (1.0, 0.16, 1.12), (1.18, 0.24, 1.3)], 4)
    fat = np.interp(np.linspace(0, 1, len(spine)), [0, 0.14, 0.3, 0.45, 0.58, 0.72, 0.86, 1], [0.17, 0.2, 0.31, 0.31, 0.27, 0.17, 0.1, 0.035])

    def body(P):
        d = tube_(P, spine, fat)
        q = P - np.array((0.12, 0, 1.0))
        k0 = np.hypot(q[:, 0] / (0.36 * (1 - 0.45 * np.clip(q[:, 2] / 0.72, 0, 1))), q[:, 2] / 0.72)
        fin = np.maximum((k0 - 1) * 0.3, np.abs(q[:, 1]) - 0.13 + 0.08 * np.clip(q[:, 2] / 0.6, 0, 1))
        d = smin(d, fin, 0.12)
        for y, hip, knee, heel, ball_ in ((-0.2, (0.24, 0.86), (-0.02, 0.62), (0.14, 0.36), (-0.06, 0.1)), (0.2, (0.3, 0.86), (0.42, 0.58), (0.74, 0.42), (0.7, 0.14))):
            leg = join(0.1, oval_(P, ((hip[0] + knee[0]) / 2 + 0.03, y, (hip[1] + knee[1]) / 2 + 0.03), (0.22, 0.15, 0.27)), cone_(P, (knee[0], y, knee[1]), (heel[0], y, heel[1]), 0.13, 0.08))
            d = smin(d, join(0.05, leg, cone_(P, (heel[0], y, heel[1]), (ball_[0], y, ball_[1]), 0.08, 0.075)), 0.09)
        return d

    def beast(P):
        return np.maximum(smin(body(P), face(loc(P)) * sc, 0.1), -P[:, 2])

    def paint(P, N):
        H = loc(P)
        a, b = -H[:, 1], H[:, 2]
        x, y, z = P.T
        wob, wild = fbm(P, 1.8, 3, 1) - 0.5, fbm(P, 4.5, 3, 2) - 0.5
        c = mix(flat(P, hide), belly, 0.9 * step(-0.2, -0.75, N[:, 2] + 0.3 * wob) * step(0.62, 0.75, z))
        c = mix(c, back, 0.7 * step(0.35, 0.9, N[:, 2] + 0.5 * wob) * step(0.8, 1.0, z))
        c = mix(c, band, 0.8 * step(0.45, 0.7, 0.5 + 0.5 * np.cos(TAU * (x - 0.05 + 0.12 * wob) / 0.36)) * step(-0.3, 0.2, N[:, 2] + 0.3 * wob) * step(0.45, 0.6, x))
        c = mix(c, back, 0.7 * step(0.5, 0.25, z + 0.2 * wob))
        c = mix(c, hump, step(1.18, 1.3, z + 0.1 * wob) * step(-0.24, -0.12, x) * step(0.6, 0.5, x))
        f = mix(flat(P, hide), belly, 0.85 * step(-0.3, -0.5, b + 0.2 * wob))
        f = mix(f, back, 0.8 * step(0.08, 0.3, b + 0.2 * wob))
        f = mix(f, hump, 0.9 * np.exp(-((a - 0.72) / 0.3) ** 2 - ((b - 0.36) / 0.1) ** 2))
        f = mix(f, band, 0.75 * np.exp(-((b - 0.1 + 0.12 * (0.55 - a)) / 0.08) ** 2) * step(0.62, 0.45, a))
        f = mix(f, col(110, 44, 44), step(-0.2, -0.26, b) * step(0.0, 0.03, hung(H)[:, 2] + 0.25) * step(0.55, 0.66, a))
        on = step(0.05, -0.03, face(H) * sc)
        c = c * (1 - on[:, None]) + f * on[:, None]
        return c * (1 + 0.22 * wob + 0.14 * wild)[:, None]
    sculpt(k, beast, (-1.7, -1.3, -0.12), (1.5, 0.9, 2.0), 0.034, paint, 0.32, lambda P: 0.2 * step(0.06, 0.0, face(loc(P)) * sc))
    for s in (-1, 1):
        at = touch(beast, M @ Vector((s * 1.2, -0.72, 0.17)), M.to_3x3() @ Vector((-s, 0, 0)))
        out = out_of(beast, at)
        D.eye(k, at - out * 0.03, out + M.to_3x3() @ Vector((0, -1.0, 0)), 0.092, lid=(108, 78, 58), iris="w8_yellow")
        n = touch(beast, M @ Vector((s * 0.9, -1.8, 0.03)), M.to_3x3() @ Vector((-s, 0.2, 0)))
        o = out_of(beast, n)
        blob(k, n - o * 0.004, (0.03, 0.01, 0.018), "w8_mouth", 10, 6, (-o).to_track_quat("Y", "Z").to_matrix())
        for a, x, L in ((0.95, 0.27, 0.07), (1.3, 0.235, 0.085), (1.62, 0.2, 0.08), (1.87, 0.13, 0.07)):
            t = M @ Vector((s * x, -a, -0.23))
            fang(k, t, t - UP * L, 0.03)
    for y, x in ((-0.2, -0.06), (0.2, 0.7)):
        for d in (-28, 0, 28):
            D.toe(k, (x, y), 180 + d, 0.2 if d else 0.25, 0.052, (112, 74, 50))
    for y, ang in ((-1, 0), (1, 0.12)):
        D.Hide(k, [(-0.36, y * 0.2, 0.92, 0.1), (-0.3, y * 0.31, 0.72, 0.07), (-0.5, y * 0.33, 0.62 + ang, 0.052)], (152, 112, 82), 4, 12)
        for j in (-1, 0, 1):
            p = Vector((-0.5, y * 0.33, 0.62 + ang))
            k.tube([p + Vector((0, j * 0.03, 0)), p + Vector((-0.09, j * 0.055, -0.02)), p + Vector((-0.14, j * 0.06, -0.08))], [0.032, 0.026, 0.006], "w8_claw", 7)
    # the scale: rooted on the hump, broad growth bands, bellied like a sail in the wind
    side = [(0, 0), (0.2, 0.1), (0.46, 0.4), (0.62, 0.78), (0.5, 1.1), (0.24, 1.29), (0, 1.35)]
    half = [(p.x, p.z) for p in curve([(u, 0, v) for u, v in side], 3)]
    outline = half + [(-u, v) for u, v in reversed(half[1:-1])]
    T = Matrix.Translation((0.13, 0, 1.32)) @ Matrix.Scale(0.95, 4) @ Matrix.Rotation(math.radians(5), 4, "Y")
    dark, mid, pale = (150, 48, 24), (240, 128, 40), (255, 206, 112)

    def sheet(f, y):
        rows = []
        for u, v in outline:
            u, v = u * f, 0.05 + (v - 0.05) * (f if f > 0.5 else f)
            rows.append(T @ Vector((u, y - 0.3 * (u / 0.62) ** 2 * -1 * step(0.1, 0.6, np.float64(v)) - 0.14 * math.sin(math.pi * min(max(v / 1.35, 0), 1)), v)))
        return rows
    fs = [(0.03, 0.05), (0.3, 0.05), (0.6, 0.05), (0.85, 0.045), (0.97, 0.03), (1.0, 0.0), (0.97, -0.03), (0.92, -0.045), (0.86, -0.05), (0.8, -0.05), (0.75, -0.045), (0.7, -0.045), (0.64, -0.055), (0.58, -0.055), (0.53, -0.05), (0.48, -0.05), (0.42, -0.06), (0.3, -0.06), (0.16, -0.06), (0.03, -0.06)]
    vs = k.loft([sheet(f, y) for f, y in fs], "z3_hide")
    for i, v in enumerate(vs):
        f, y = fs[i // len(outline)]
        q = D.mix(mid, pale, D.step(0.95, 0.25, f))
        q = D.mix(q, dark, 0.85 * max(D.bump(f, 0.74, 0.1), D.bump(f, 0.5, 0.09), D.step(0.93, 1.0, f)))
        D.draw(k, v, D.mix(q, mid, 0.5) if y > 0.02 else q)
    # its rigging
    top = T @ Vector((0, -0.05, 1.2))
    for a, b in ((Vector((-0.4, 0, 1.31)), T @ Vector((-0.5, 0.06, 0.95))), (Vector((0.86, 0.11, 1.12)), T @ Vector((0.5, 0.06, 0.95)))):
        k.tube([a, a.lerp(b, 0.5) - UP * 0.03, b], 0.022, "twine", 6)
    k.tube([(-0.55 + 0.17 * math.cos(q), 0.2 * math.sin(q), 1.23 + 0.09 * math.cos(q)) for q in [TAU * i / 16 for i in range(16)]], 0.035, "leather", 7, closed=True)


def spinosaurus_egg(k, rng):
    """The river giant as a ferry: it swims flat, its sail set, with one passenger."""
    start(k)
    hide, back, band, belly, sail = col(122, 112, 110), col(74, 68, 72), col(84, 42, 44), col(206, 194, 180), col(222, 82, 50)
    # the water
    k.lathe([(0, 0), (1.18, 0), (1.27, 0.06), (1.28, 0.13), (1.22, 0.185), (1.08, 0.19), (0.98, 0.165), (0.86, 0.17), (0.76, 0.19), (0, 0.19)], 40, "w8_water", M=Matrix.Diagonal((1, 0.86, 1, 1)))
    for q, w in ((0.98, 0.05), (0.66, 0.04)):  # two broad ripples
        k.tube([(0.05 + 1.12 * q * math.cos(a), 0.94 * q * math.sin(a), 0.185) for a in [TAU * i / 36 for i in range(36)]], w, "w8_foam", 6, closed=True)
    M = Matrix.Translation((-0.6, -0.2, 1.1)) @ turned(28, 8) @ Matrix.Scale(0.37, 4)
    loc, sc = into(M)
    wide = lambda a: np.interp(a, [0, 1.5, 3.2], [1.2, 1.25, 1.35])
    skull = loft([(-0.15, 0.0, 0.44, 0.34, 0.42, 2.3), (0.3, 0.02, 0.51, 0.38, 0.44, 2.6), (0.75, 0.03, 0.46, 0.41, 0.4, 2.8), (1.15, 0.0, 0.37, 0.39, 0.34, 2.6), (1.55, -0.04, 0.3, 0.33, 0.28, 2.3), (1.95, -0.09, 0.27, 0.315, 0.25, 2.3),
                  (2.4, -0.17, 0.25, 0.31, 0.22, 2.3), (2.74, -0.14, 0.19, 0.22, 0.15), (3.0, -0.17, 0.25, 0.24, 0.2, 2.2), (3.16, -0.23, 0.22, 0.21, 0.19), (3.27, -0.27, 0.15, 0.15, 0.13)], wide)
    jaw, hung = hung_jaw(loft([(-0.1, -0.36, 0.36, 0.25, 0.3), (0.35, -0.42, 0.45, 0.3, 0.37, 2.2), (0.85, -0.42, 0.38, 0.28, 0.31, 2.3), (1.4, -0.42, 0.29, 0.2, 0.24, 2.3), (2.0, -0.45, 0.24, 0.16, 0.19, 2.3), (2.45, -0.45, 0.21, 0.14, 0.17),
                               (2.78, -0.4, 0.2, 0.17, 0.21, 2.2), (3.05, -0.43, 0.21, 0.15, 0.2, 2.2), (3.22, -0.46, 0.14, 0.11, 0.14)], wide), (0.12, -0.3), 6)

    def face(H):
        crest = oval_(H, (0, -1.3, 0.28), (0.1, 0.5, 0.16))
        brow = pair(lambda Q: oval_(Q, (0.4, -0.84, 0.36), (0.15, 0.34, 0.11)))(H)
        return join(0.04, join(0.12, skull(H), crest, brow), jaw(H))
    spine = curve([(-0.62, -0.12, 1.04), (-0.76, 0.02, 0.72), (-0.52, 0.04, 0.4), (0.0, 0.06, 0.32), (0.42, 0.06, 0.33), (0.8, 0.07, 0.33), (1.14, 0.13, 0.31), (1.46, 0.28, 0.3)], 4)
    fat = np.interp(np.linspace(0, 1, len(spine)), [0, 0.14, 0.29, 0.43, 0.57, 0.71, 0.86, 1], [0.2, 0.21, 0.3, 0.37, 0.35, 0.26, 0.16, 0.05])

    def sheet(P, c, rx, rz, half):
        q = P - np.array(c)
        e = np.stack([q[:, 0] / rx, q[:, 2] / rz], 1)
        k0 = np.maximum((np.abs(e) ** 2.3).sum(1) ** (1 / 2.3), 1e-6)
        d2 = (k0 - 1) * min(rx, rz) * 0.9
        w = np.abs(q[:, 1]) - half
        return np.hypot(np.maximum(d2 + 0.05, 0), np.maximum(w + 0.05, 0)) + np.minimum(np.maximum(d2 + 0.05, w + 0.05), 0) - 0.05

    def body(P):
        d = tube_(P, spine, fat)
        return d

    def beast(P):
        return np.maximum(smin(body(P), face(loc(P)) * sc, 0.1), 0.1 - P[:, 2])

    def paint(P, N):
        H = loc(P)
        a, b = -H[:, 1], H[:, 2]
        x, y, z = P.T
        wob, wild = fbm(P, 1.8, 3, 1) - 0.5, fbm(P, 4.5, 3, 2) - 0.5
        c = mix(flat(P, hide), back, 0.85 * step(0.1, 0.8, N[:, 2] + 0.6 * wob))
        c = mix(c, belly, 0.85 * step(0.0, -0.6, N[:, 0]) * step(-0.35, -0.6, x) * step(0.95, 0.8, z))
        f = mix(flat(P, hide), belly, 0.85 * step(-0.35, -0.6, b + 0.2 * wob))
        f = mix(f, back, 0.85 * step(0.05, 0.32, b + 0.06 * a + 0.2 * wob))
        f = mix(f, sail, 0.9 * step(1.25, 0.7, np.linalg.norm((H - (0, -1.38, 0.46)) / (0.16, 0.56, 0.2), axis=1)))
        f = mix(f, col(112, 46, 46), step(-0.2, -0.28, b) * step(0.0, 0.03, hung(H)[:, 2] + 0.33) * step(0.85, 1.0, a))
        on = step(0.05, -0.03, face(H) * sc)
        c = c * (1 - on[:, None]) + f * on[:, None]
        return c * (1 + 0.22 * wob + 0.14 * wild)[:, None]
    sculpt(k, beast, (-1.7, -1.7, -0.02), (1.7, 1.2, 1.9), 0.036, paint, 0.3, lambda P: 0.35 * step(0.06, 0.0, face(loc(P)) * sc))
    ragged_sail(k, spine, fat)
    horn(k, [M @ Vector(p) for p in ((0, -1.02, 0.36), (0, -0.88, 0.62), (0, -0.7, 0.8))], [0.075, 0.045, 0.006], (96, 60, 60), (66, 58, 62), 8, 2)
    drawn_egg(k, 0.86, Matrix.Translation((-0.15, 0.0, 0.57)) @ Matrix.Rotation(math.radians(-4), 4, "Y"), lambda z: D.mix((170, 196, 176), (240, 246, 226), D.step(0.2, 0.65, z)), 28, 18)
    for s in (-1, 1):
        at = touch(beast, M @ Vector((s * 1.4, -0.86, 0.16)), M.to_3x3() @ Vector((-s, 0, 0)))
        out = out_of(beast, at)
        D.eye(k, at - out * 0.03, out + M.to_3x3() @ Vector((0, -1.0, 0)), 0.085, lid=(82, 74, 76), iris="w8_yellow")
        n = touch(beast, M @ Vector((s * 1.2, -1.92, 0.0)), M.to_3x3() @ Vector((-s, 0, 0)))
        o = out_of(beast, n)
        blob(k, n - o * 0.004, (0.032, 0.01, 0.016), "w8_mouth", 10, 6, (-o).to_track_quat("Y", "Z").to_matrix())
        for a, x, L in ((1.4, 0.36, 0.08), (1.9, 0.31, 0.11), (2.4, 0.29, 0.08), (2.95, 0.28, 0.14), (3.16, 0.17, 0.11)):
            t = M @ Vector((s * x, -a, -0.3))
            fang(k, t, t - UP * L, 0.028)
        # hands paddling at its sides
        p = Vector((-0.55, 0.05 + s * 0.52, 0.22))
        D.Hide(k, [(-0.3, 0.05 + s * 0.24, 0.36, 0.13), (-0.38, 0.05 + s * 0.42, 0.28, 0.09), (*p, 0.075)], (118, 107, 106), 4, 12)
        for j in (-1, 0, 1):
            k.tube([p + Vector((0, j * 0.035, 0.01)), p + Vector((-0.12, j * 0.07, 0.02)), p + Vector((-0.2, j * 0.085, -0.03))], [0.045, 0.034, 0.008], "w8_claw", 7)


def ragged_sail(k, spine, fat):
    """The sail: from behind the shoulders to the end of the tail, dark ribs with red skin between, a point on every rib."""
    way, thick = np.array([tuple(p) for p in spine]), np.asarray(fat)
    high = [0.62, 1.0, 1.24, 1.36, 1.34, 1.2, 0.98, 0.72, 0.48, 0.28, 0.12]
    n = len(high) - 1
    dark, red = (58, 40, 42), (222, 78, 48)
    rows, marks = [], []
    for i in range(n * 4 + 1):
        t = i / 4
        j = i % 4
        x = 0.2 + 1.22 * t / n
        w = np.interp(x, way[11:, 0], np.arange(11, len(way)))
        c = np.array([np.interp(w, np.arange(len(way)), way[:, q]) for q in range(3)])
        r = np.interp(w, np.arange(len(way)), thick)
        h = np.interp(t, range(n + 1), high) * (1, 0.93, 0.86, 0.9)[j]
        low, half = c[2] + r * 0.55, 0.045 if j == 0 else 0.026
        lean = 0.1 * h * (1 - t / n)
        up = [(0, 1.3), (0.3, 1.1), (0.55, 1), (0.78, 0.8), (0.93, 0.6), (1, 0.15)]
        side = [(c[1] - half * f, low + h * u, u) for u, f in up]
        ring_ = side + [(c[1] + half * f, low + h * u, u) for u, f in reversed(up)]
        rows.append([Vector((x + lean * u, y, z)) for y, z, u in ring_])
        marks += [(u, j) for *_, u in ring_]
    for (u, j), v in zip(marks, k.loft(rows, "z3_hide")):
        D.draw(k, v, D.mix(dark, red, (0, 0.95, 1, 0.55)[j] * D.step(0.2, 0.6, u)))


MODELS = {
    "Good_FireSalamanderSkin": fire_salamander_skin,
    "Good_ConcavenatorScale": concavenator_scale,
    "Good_SpinosaurusEgg": spinosaurus_egg,
    "Good_TRexTooth": trex_tooth,
    "Good_CarnotaurusEgg": carnotaurus_egg,
}


def main():
    A.MODELS = MODELS
    A.OUT_DIR = "/tmp/goods_w2z8" if A.DRAFT else A.OUT_DIR
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z8.glb")
    A.TEXTURE = "animal_items_w2z8_draft" if A.DRAFT else "animal_items_w2z8"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z8.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
