"""What the five animals of World 2's zone 4, the Glowcap Forest, give, all in ONE file: two eggs, a tail quill, milk
and a shed skin. Each thing is held, worn or made by its own animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z4.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z4.py --draft      # small quick bake into /tmp/goods_w2z4
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z4.glb and assets/textures/animal_items_w2z4.png. The export and the pack rules are
those of animal_items.py. Bodies and faces are sculpted as in animal_items_w2z2.py (one smooth skin over soft shapes,
coloured point by point), the eyes of the reptiles are those of animal_items_w2z3.py. The colours are the first of each
animal's own script.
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
import animal_items_milk as K  # noqa: E402
import animal_items_w2z2 as S  # noqa: E402
import animal_items_w2z3 as D  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import zone6_common as Z  # noqa: E402

TAU, UP = math.tau, Vector((0, 0, 1))
sol, curve, ball, blob = A.sol, A.curve, A.ball, K.blob
col, flat, into, join, line, placed, sculpt, touch, tube_, turned = S.col, S.flat, S.into, S.join, S.line, S.placed, S.sculpt, S.touch, S.tube_, S.turned
layer_lathe = S.layer_lathe
smin, step, mix, cone_, oval_ = Z.smin, Z.smoothstep, Z.mix, Z.sd_roundcone, Z.sd_ellipsoid

PAINTS = {
    "w4_plume": S.hair((34, 48, 98), (74, 102, 180)), "w4_plume_d": S.hair((22, 28, 54), (52, 68, 120)),
    "w4_black": sol((14, 12, 16), (30, 28, 34)),
    "w4_line": sol((40, 32, 32), (56, 44, 42)),
    "w4_dark": sol((24, 20, 24), (36, 30, 34)),
    "w4_claw": sol((46, 42, 44), (76, 70, 72)),
    "w4_moss": sol((66, 122, 84), (112, 172, 112), 1.4),
    "w4_strap": sol((36, 116, 112), (66, 160, 148), 2),
    "w4_ink": sol((44, 40, 112), (82, 74, 170), 1.4),
    "w4_ear": sol((146, 92, 56), (180, 118, 74), 2), "w4_ear_l": sol((226, 194, 164), (246, 220, 194), 2),
    "w4_branch": sol((176, 142, 108), (232, 212, 178), 2.2),
    "w4_spike": sol((214, 196, 158), (248, 236, 206), 2),
    "w4_iguan_egg": ("blotch", dict(c0=(255, 240, 214), c1=(246, 222, 184), scale=1.3, at=0.5, soft=0.35)),
    "w4_micro_egg": ("blotch", dict(c0=(250, 246, 230), c1=(226, 236, 226), scale=1.3, at=0.5, soft=0.35)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.15, edge_r=0.03) for key in PAINTS})
for key in ("w4_line", "w4_dark"):
    B.FINISH[key] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def grad(sdf, p, e=0.02):
    """Which way is out of the skin at p."""
    g = np.array(tuple(p), float)
    return Vector([float(sdf((g + d)[None])[0] - sdf((g - d)[None])[0]) for d in np.eye(3) * e]).normalized()


def along(P, pts):
    """(how far along the line pts each point lies, 0 to 1; its distance from the line)."""
    pts = np.array([tuple(p) for p in pts], float)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    best, at = np.full(len(P), 1e9), np.zeros(len(P))
    for i in range(len(pts) - 1):
        a, d = pts[i], pts[i + 1] - pts[i]
        t = np.clip((P - a) @ d / (d @ d), 0, 1)
        q = np.linalg.norm(P - a - t[:, None] * d, axis=1)
        m = q < best
        best[m], at[m] = q[m], run[i] + t[m] * (run[i + 1] - run[i])
    return at / run[-1], best


def bands(t, n, wide=0.5, soft=0.18):
    """n broad soft bands over 0 to 1."""
    w = 0.5 + 0.5 * np.cos((t * n) * TAU)
    return step(1 - wide - soft, 1 - wide + soft, w)


def spread(r, n):
    """n radii between those given."""
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r)


def egg_at(h, t, az, lift=0.0, wide=1.0, foot=0.0):
    """The point on an egg (A.egg, `h` tall) at height t (0 to 1), az degrees round (-90 the front), `lift` off its shell."""
    q = math.acos(1 - 2 * t)
    r = math.sin(q) * h * 0.385 * (1 + 0.17 * math.cos(q)) * wide + lift * math.sin(q)
    a = math.radians(az)
    return Vector((math.cos(a) * r, math.sin(a) * r, foot + t * h - lift * math.cos(q)))


def spill(k, pts, d, wide, key, sides=12):
    """Something wet that has run over a brim: broad and flat, thicker towards its round end. d: which way it went."""
    e = Vector((-d.y, d.x, 0))
    pts = curve(pts, 3)
    n = len(pts) - 1
    rings = []
    for i, p in enumerate(pts):
        t = i / n
        w = wide * (1.0 - 0.45 * t + 0.22 * D.bump(t, 0.9, 0.2)) * (math.sqrt(max(0.0, 1 - ((t - 0.88) / 0.12) ** 2)) * 0.85 + 0.15 if t > 0.88 else 1)
        o = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        out = e.cross(o).normalized()
        out = out if out.dot(d + UP) > 0 else -out
        rings.append([p + e * math.cos(q) * w + out * math.sin(q) * (0.045 + 0.03 * t) * (0.5 if i == n else 1) for q in [TAU * m / sides for m in range(sides)]])
    k.loft(rings, key)


def claw(k, a, b, r, droop=0.3, key="w4_claw", sides=7):
    """A smooth hooked claw from a to b."""
    a, b = Vector(a), Vector(b)
    m = a.lerp(b, 0.55) + UP * (b - a).length * droop
    k.tube(curve([a, m, b], 3), [r, r, r * 0.92, r * 0.78, r * 0.55, r * 0.32, r * 0.08], key, sides)


def reptile_eyes(k, face, spot, r, ahead, iris, lid, sink=0.03, top=(0, 0, 1)):
    """A pair of eyes on a sculpted head that looks along -Y. `spot`: height and place on its side."""
    y, z = spot
    for s in (-1, 1):
        p = touch(face, (s * 0.9, y, z), (-s, 0, 0))
        out = grad(face, p)
        out = (out + Vector((0, -ahead, 0))).normalized()
        D.eye(k, p - out * sink, out, r, iris, top, lid)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def microraptor_egg(k, rng):
    """The little climber has come down on top of the egg, and spreads itself over it like a cloak."""
    hide, back, band = col(48, 60, 106), col(28, 34, 60), col(66, 90, 156)
    mask, cheek, bare = col(24, 27, 44), col(84, 92, 116), col(58, 60, 74)
    h, wide, foot = 1.8, 0.9, 0.08
    A.egg(k, h, "w4_micro_egg", Matrix.Translation((0, 0, foot)) @ Matrix.Diagonal((wide, wide, 1, 1)), 32, 22)
    k.lathe([(0, 0), (0.64, 0), (0.7, 0.03), (0.72, 0.09), (0.69, 0.16), (0.61, 0.22), (0.5, 0.25), (0, 0.25)], 32, "w4_moss")
    on = lambda t, az, lift: egg_at(h, t, az, lift, wide, foot)

    head = Matrix.Translation((0.0, -0.5, 2.34)) @ turned(20, 7) @ Matrix.Scale(1.05, 4)
    loc, sc = into(head)

    def face(H):
        """Low and three-cornered: high over the eyes, falling in a straight line to a narrow blunt snout."""
        skull = oval_(H, (0, 0.0, 0.02), (0.235, 0.32, 0.175))
        snout = cone_(H * np.array((0.95, 1, 1)), (0, -0.12, 0.0), (0, -0.64, -0.075), 0.18, 0.07)
        jaw = cone_(H * np.array((0.9, 1, 1)), (0, 0.05, -0.11), (0, -0.58, -0.125), 0.13, 0.055)
        return join(0.03, join(0.1, skull, snout), jaw)
    trunk = curve([(0, -0.46, 2.18), (0, -0.4, 1.98), (0, -0.1, 1.98), (0, 0.24, 1.94), (0.03, 0.5, 1.84), (0.12, 0.72, 1.86)], 4)
    tail = curve([(0.05, 0.56, 1.84), (0.22, 0.8, 1.98), (0.46, 1.0, 2.26), (0.68, 1.14, 2.56)], 4)
    limbs = []
    for s in (-1, 1):
        a = lambda q: -90 + s * q
        limbs.append((curve([(s * 0.12, -0.32, 1.98), on(0.82, a(58), 0.12), on(0.6, a(56), 0.12), on(0.46, a(36), 0.075)], 4), (0.15, 0.13, 0.085, 0.07, 0.07)))
        limbs.append((curve([(s * 0.1, 0.42, 1.88), on(0.72, a(112), 0.17), on(0.46, a(92), 0.17), on(0.3, a(104), 0.13), on(0.2, a(78), 0.075)], 4), (0.2, 0.2, 0.15, 0.085, 0.075)))
    skins = [(pts, spread(r, len(pts))) for pts, r in limbs]

    def body(P):
        t = tube_(P, trunk, spread((0.15, 0.2, 0.25, 0.25, 0.2, 0.13), len(trunk)))
        return smin(t, tube_(P, tail, spread((0.14, 0.09, 0.07, 0.042), len(tail))), 0.08)

    def bird(P):
        d = body(P)
        for pts, r in skins:
            d = smin(d, tube_(P, pts, r), 0.09)
        return smin(d, face(loc(P)) * sc, 0.09)

    def paint(P, N):
        t, _ = along(P, trunk)
        u, dist = along(P, tail)
        up = N[:, 2]
        c = mix(flat(P, hide), back, 0.7 * step(0.2, 0.95, up))
        c = mix(c, band, 0.85 * bands(t + 0.06 * np.abs(P[:, 0]), 3.5, 0.42) * step(0.08, 0.2, t) * step(1.0, 0.96, t))
        on_tail = step(0.05, 0.12, u)
        c = mix(c, mix(flat(P, back), band, bands(u, 4.5, 0.45)), on_tail)
        L = np.min([tube_(P, pts, r) for pts, r in skins], axis=0)
        limb = step(0.06, 0.0, L) * step(0.02, 0.09, body(P))
        for pts, r in skins:
            w, q = along(P, pts)
            near = step(0.2, 0.12, q - np.interp(w, np.linspace(0, 1, len(r)), r)) * limb
            c = mix(c, mix(mix(flat(P, hide), band, 0.85 * bands(w + 0.12, 2.0, 0.35) * step(0.85, 0.6, w)), bare, step(0.68, 0.85, w)), near)
        H = loc(P)
        x, y, z = H.T
        f = mix(flat(P, hide), back, step(0.06, 0.2, z + 0.12 * step(-0.2, -0.5, y)))
        f = mix(f, cheek, step(0.0, -0.05, z + 0.07 * step(-0.1, -0.6, y)))
        bar = z - 0.045 - 0.16 * (y + 0.13)
        f = mix(f, mask, 0.9 * step(0.07, 0.035, np.abs(bar)) * step(-0.42, -0.25, y) * step(0.3, 0.1, y))
        return mix(c, f, step(0.07, 0.01, face(H)))
    sculpt(k, bird, (-1.25, -1.35, 0.1), (1.25, 1.75, 2.85), 0.04, paint, 0.26, lambda P: 0.85 * step(0.08, 0.0, face(loc(P))))
    # its four wings: long feathers from the arms and the legs, combed back round the egg
    for s in (-1, 1):
        a = lambda q: -90 + s * q
        for (t0, t1), (q0, q1), n, dt, dq, w in (((0.84, 0.52), (62, 50), 7, 0.3, 24, 0.12), ((0.76, 0.36), (92, 88), 8, 0.26, 40, 0.13)):
            for i in range(n):
                f = i / (n - 1)
                t, q = t0 + (t1 - t0) * f, q0 + (q1 - q0) * f
                ends = [on(max(t - dt * v * (1 - 0.35 * f), 0.05), a(q + dq * v), (0.2 if q0 < 80 else 0.33) + 0.06 * math.sin(math.pi * v) - (0.08 if q0 < 80 else 0.15) * v) for v in (0, 0.25, 0.5, 0.75, 1)]
                nrm = Vector((ends[2].x, ends[2].y, 0.15)).normalized()
                F.blade(k, ends, w, nrm, "w4_plume_d" if i % 2 else "w4_plume", 0.2, ((0, 0.5), (0.3, 0.95), (0.6, 1.0), (0.85, 0.7), (1, 0.1)))
    n = len(tail) - 1  # and the tail, feathered on both sides
    for i in range(3, n + 1, 1):
        d = (tail[min(i + 1, n)] - tail[i - 1]).normalized()
        o = d.cross(Vector((0, 0, 1)).cross(d).normalized()).normalized()
        side = d.cross(o)
        for s in (-1, 1):
            e = d * 0.36 + side * s * 0.2
            F.blade(k, [tail[i] + e * v - o * 0.03 * v for v in (0, 0.3, 0.65, 1)], 0.085, o, "w4_plume_d" if i % 2 else "w4_plume", 0.2)
    with placed(k, head):
        reptile_eyes(k, face, (-0.13, 0.05), 0.115, 0.55, "z3_amber", (62, 72, 108))
        for s in (-1, 1):
            line(k, [touch(face, (s * 0.6, y, z), (-s, 0, 0), 0.0) for y, z in ((-0.05, -0.12), (-0.2, -0.095), (-0.4, -0.1), (-0.58, -0.115), (-0.68, -0.115))], 0.016, "w4_dark")
            p = touch(face, (s * 0.3, -0.62, -0.035), (-s, 0.1, 0))
            blob(k, p, (0.012, 0.026, 0.016), "w4_dark", 8, 5)
    # three long fingers with hooked claws; the feet with the big sickle claw lifted off the shell
    for s in (-1, 1):
        a = lambda q: -90 + s * q
        root = on(0.46, a(36), 0.07)
        for az, t, L in ((20, 0.42, 1), (26, 0.31, 1), (39, 0.29, 1)):
            tip = on(t, a(az), 0.045)
            mid = on((0.46 + t) / 2, a((36 + az) / 2), 0.075)
            D.tint(k, D.tube(k, curve([root, mid, tip], 3), [0.058, 0.054, 0.05, 0.047, 0.045, 0.043, 0.04], 8), (66, 72, 90))
            e = on(t - 0.085, a(az - (36 - az) * 0.3), 0.03)
            claw(k, tip, e, 0.036, 0.0)
        root = on(0.2, a(78), 0.07)
        for az, t in ((60, 0.14), (76, 0.085)):
            tip = on(t, a(az), 0.055)
            D.tint(k, D.tube(k, curve([root, on((0.2 + t) / 2, a((78 + az) / 2), 0.085), tip], 3), [0.066, 0.062, 0.057, 0.054, 0.052, 0.05, 0.046], 8), (66, 72, 90))
            claw(k, tip, on(max(t - 0.05, 0.03), a(az - 9), 0.07), 0.04, 0.05)
        a0, a1 = on(0.23, a(74), 0.1), on(0.25, a(58), 0.17)
        D.tint(k, D.tube(k, [a0, a0.lerp(a1, 0.6), a1], [0.055, 0.054, 0.048], 8), (66, 72, 90))
        k.tube(curve([a1, on(0.32, a(50), 0.2), on(0.31, a(42), 0.17), on(0.25, a(40), 0.12)], 3), list(spread((0.046, 0.05, 0.034, 0.005), 10)), "w4_claw", 8)


def psittacosaurus_quill(k, rng):
    """An ink pot that is its parrot-beaked head, and one of the great quills from its tail standing in it."""
    hide, back, belly = col(150, 122, 74), col(92, 76, 50), col(222, 198, 150)
    mask, horn, horn_d = col(62, 48, 38), col(214, 186, 146), col(160, 132, 102)
    head = Matrix.Translation((0, 0, 0.84)) @ turned(12, 0)
    loc, sc = into(head)
    top = 0.52

    def face(H):
        """Tall, short and round, with cheeks that flare out to a point and a deep, narrow parrot beak."""
        skull = oval_(H, (0, 0.12, 0.06), (0.52, 0.56, 0.62))
        front = oval_(H, (0, -0.24, 0.08), (0.36, 0.42, 0.46))
        q = H * np.array((1.4, 1, 1))
        beak = tube_(q, curve([(0, -0.4, 0.2), (0, -0.58, 0.1), (0, -0.7, -0.1), (0, -0.7, -0.33)], 3), spread((0.32, 0.31, 0.21, 0.05), 10)) / 1.2
        low = cone_(H * np.array((1.15, 1, 1)), (0, 0.05, -0.34), (0, -0.55, -0.36), 0.34, 0.13)
        x = np.abs(H[:, 0])
        cheek = tube_(np.stack([x, H[:, 1], H[:, 2]], 1), curve([(0.26, -0.02, -0.06), (0.62, 0.06, -0.16), (0.98, 0.18, -0.3)], 3), spread((0.3, 0.2, 0.085), 7))
        return join(0.1, join(0.025, join(0.05, join(0.12, skull, front), low), beak), cheek)

    def pot(P):
        """The head, open on top, on a foot."""
        H = loc(P)
        foot = cone_(P * np.array((1, 1, 1.0)), (0, 0.08, 0.02), (0, 0.08, 0.4), 0.6, 0.5)
        d = smin(face(H), foot, 0.16)
        d = np.maximum(d, 0.06 - P[:, 2])
        return -smin(-d, 0.84 + top - P[:, 2], 0.03)

    def paint(P, N):
        H = loc(P)
        x, y, z = np.abs(H[:, 0]), H[:, 1], H[:, 2]
        c = mix(flat(P, hide), back, step(0.12, 0.5, z + 0.25 * y))
        c = mix(c, belly, step(-0.16, -0.36, z + 0.1 * step(-0.2, -0.5, y)) * step(1.0, 0.7, x))
        c = mix(c, mask, 0.8 * step(0.1, 0.05, np.abs(z - 0.13 + 0.55 * (y + 0.18))) * step(-0.42, -0.3, y) * step(0.42, 0.25, y))
        c = mix(c, mask, 0.8 * step(0.5, 0.85, x + 0.2 * y))
        edge = y + 0.52 + 0.5 * np.maximum(-0.12 - z, 0) * step(-0.12, -0.2, z) * 0.2
        b = mix(flat(P, horn), horn_d, 0.85 * step(-0.15, -0.42, z) * step(-0.7, -0.8, y))
        c = mix(c, b, step(0.02, -0.015, edge) * step(0.6, 0.5, x))
        return mix(c, mix(flat(P, back), hide, 0.4), step(0.3, 0.2, P[:, 2]))
    sculpt(k, pot, (-1.15, -1.2, 0.0), (1.15, 0.95, 1.55), 0.042, paint, 0.42, lambda P: 0.8 * np.maximum(step(0.0, -0.3, loc(P)[:, 1]), step(0.55, 0.75, np.abs(loc(P)[:, 0]))))
    k.lathe([(0.4, 0), (0.68, 0), (0.71, 0.05), (0.68, 0.11), (0.4, 0.11)], 36, "goldy", closed=True, at=(0, 0.08, 0))
    # the brass rim, the ink and a run of ink down the brow
    c = head @ Vector((0, 0.12, top))
    k.lathe([(0.27, -0.12), (0.34, -0.1), (0.4, -0.03), (0.42, 0.04), (0.39, 0.09), (0.32, 0.09), (0.28, 0.03)], 32, "goldy", closed=True, at=tuple(c))
    k.lathe([(0, 0), (0.32, 0), (0.3, 0.035), (0, 0.045)], 28, "w4_ink", at=tuple(c))
    side = Vector((math.cos(math.radians(-96)), math.sin(math.radians(-96)), 0))
    pts = [c + side * 0.27 + UP * 0.03, c + side * 0.36 + UP * 0.1, c + side * 0.43 + UP * 0.03]
    for z in (0.48, 0.42, 0.34):
        p = head @ Vector((0.0, 0.12, z))
        pts.append(touch(pot, p + side * 0.9, -side) + side * 0.02)
    spill(k, pts, side, 0.13, "w4_ink")
    # the quill: smooth horn, banded, bending back as it did along the tail
    q = curve([c + Vector((-0.06, -0.02, -0.02)), c + Vector((0.0, 0.0, 0.5)), c + Vector((0.16, 0.06, 1.0)), c + Vector((0.42, 0.14, 1.46)), c + Vector((0.76, 0.24, 1.78))], 6)
    n = len(q)
    vs = D.tube(k, q, [float(v) for v in spread((0.085, 0.1, 0.108, 0.106, 0.1, 0.088, 0.07, 0.046, 0.012), n)], 16)
    t, _ = along(np.array([tuple(v.co) for v in vs]), q)
    for v, u in zip(vs, t):
        u = float(u)
        w = max(D.bump(u, 0.4, 0.13), D.bump(u, 0.7, 0.12), D.step(0.9, 0.95, u))
        D.draw(k, v, D.mix(D.mix((236, 200, 134), (255, 242, 206), D.step(0.05, 0.4, u)), (84, 52, 34), D.step(0.35, 0.65, w)))
    with placed(k, head):
        reptile_eyes(k, face, (-0.2, 0.16), 0.15, 0.55, "z3_amber", (166, 134, 82), 0.04)
        for s in (-1, 1):
            line(k, [touch(face, (s * 0.8, y, z), (-s, 0, 0), 0.0) for y, z in ((-0.26, -0.19), (-0.35, -0.23), (-0.44, -0.25), (-0.54, -0.25), (-0.62, -0.28))], 0.02, "w4_line")
            p = touch(face, (s * 0.6, -0.54, 0.3), (-s, 0, 0))
            blob(k, p, (0.012, 0.036, 0.024), "w4_dark", 9, 6, Matrix.Rotation(math.radians(-35), 3, "X"))


def cap(k, M, r, h, sides, bands_=True):
    """A broad smooth mushroom cap that glows at its rim. M stands on the middle of its underside, z up."""
    prof = [(0.0, 0.1), (0.86, -0.02), (1.02, 0.0), (0.99, 0.2), (0.83, 0.52), (0.5, 0.84), (0, 1.0)] if not bands_ else [(0.0, 0.1), (0.5, 0.06), (0.86, -0.02), (0.97, -0.05), (1.03, 0.0), (1.02, 0.09), (0.96, 0.27), (0.83, 0.5), (0.63, 0.74), (0.38, 0.91), (0.16, 0.985), (0, 1.0)]
    k.bm.verts.ensure_lookup_table()
    n = len(k.bm.verts)

    def paint(P, N):
        z, q = P[:, 2] / h, np.hypot(P[:, 0], P[:, 1]) / r
        c = mix(flat(P, col(28, 168, 208)), col(104, 222, 236), step(0.75, 0.25, z))
        if bands_:
            c = mix(c, col(150, 238, 244), 0.75 * step(0.1, 0.05, np.abs(z - 0.62)))
        c = mix(c, col(206, 255, 252), step(0.14, 0.08, z))
        return mix(c, col(196, 250, 246), step(0.99, 0.9, q) * step(0.12, 0.08, z))
    layer_lathe(k, [(a * r, b * h) for a, b in prof], sides, paint)
    k.bm.verts.ensure_lookup_table()
    for v in k.bm.verts[n:]:
        v.co = M @ v.co


def glowcap_stag_milk(k, rng):
    """A round milk jug that is the stag. The forest has grown on it: moss on its back, and a glowing cap for a lid."""
    prof = K.smooth([(0, 0), (0.5, 0), (0.62, 0.06), (0.86, 0.38), (0.93, 0.72), (0.82, 1.1), (0.66, 1.34), (0.66, 1.5)])

    def jug(P):
        r = np.hypot(P[:, 0], P[:, 1])
        return (r - np.interp(P[:, 2], [p[1] for p in prof], [p[0] for p in prof])) * 0.85
    head = Matrix.Translation((0, -0.66, 1.16)) @ turned(0, 44) @ Matrix.Scale(1.02, 4)
    loc, sc = into(head)

    def face(H):
        """A red deer's: long and narrow, with a straight nose and a fine muzzle."""
        skull = oval_(H, (0, 0.02, 0), (0.25, 0.3, 0.25))
        nose = cone_(H, (0, -0.08, -0.01), (0, -0.68, -0.1), 0.215, 0.118)
        cheek = oval_(H, (0, -0.12, -0.13), (0.18, 0.3, 0.18))
        end = oval_(H, (0, -0.74, -0.12), (0.128, 0.13, 0.118))
        chin = oval_(H, (0, -0.66, -0.21), (0.085, 0.14, 0.06))
        return join(0.05, join(0.12, skull, nose, cheek, end), chin)

    def stag(P):
        front = np.maximum(np.maximum(jug(P) + 0.02, P[:, 1] + 0.3), np.maximum(np.abs(P[:, 0]) - 0.55, np.maximum(0.45 - P[:, 2], P[:, 2] - 1.3)))
        return smin(front, face(loc(P)) * sc, 0.1)

    def coat(P, N):
        a = np.abs(np.arctan2(P[:, 0], -P[:, 1]))
        c = mix(flat(P, col(184, 116, 68)), col(140, 84, 52), step(0.45, 0.1, P[:, 2]))
        return mix(c, col(240, 218, 182), step(0.72, 0.42, a) * step(0.1, 0.32, P[:, 2]) * step(1.15, 0.85, P[:, 2]))

    def paint(P, N):
        H = loc(P)
        x, y, z = np.abs(H[:, 0]), H[:, 1], H[:, 2]
        c = mix(flat(P, col(182, 118, 72)), col(150, 88, 50), step(0.17, 0.03, x) * step(-0.05, 0.1, z) * step(-0.62, -0.3, y))
        c = mix(c, col(236, 210, 172), step(-0.1, -0.24, z))
        e = np.linalg.norm(np.stack([x, y, z], 1) - np.array((0.21, -0.17, 0.05)), axis=1)
        c = mix(c, col(236, 206, 164), 0.85 * step(0.17, 0.1, e))
        c = mix(c, col(238, 216, 182), step(-0.58, -0.68, y) * step(0.0, -0.1, z))
        return mix(coat(P, N), c, step(0.05, -0.01, face(H)))
    layer_lathe(k, prof[::2] + prof[-1:] + [(0.64, 1.55), (0.57, 1.54), (0.54, 1.44), (0, 1.42)], 34, coat)
    sculpt(k, stag, (-0.7, -1.7, 0.3), (0.7, -0.1, 1.75), 0.04, paint, 0.34, lambda P: step(0.05, 0.0, face(loc(P))) * step(-0.4, -0.65, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.8, -0.2, 0.05), (-s, 0.1, 0), 0.0)
            out = Vector((s, -0.55, 0.45))
            S.eye(k, at - out.normalized() * 0.042, 0.088, out)
            blob(k, (s * 0.05, -0.868, -0.075), (0.02, 0.012, 0.016), "w4_dark", 8, 6)
            line(k, [touch(face, (s * x, y, z), (-s * 1.0, dy, 0.0), 0.003) for x, y, z, dy in ((0.6, -0.52, -0.185, 0), (0.6, -0.64, -0.19, 0), (0.5, -0.8, -0.185, 0.3))] + [touch(face, (0, -1.1, -0.185), (0, 1, 0), 0.003)], 0.013)
        blob(k, (0, -0.81, -0.065), (0.1, 0.075, 0.075), "z2_nose", 14, 9)
        blob(k, (0, -0.825, -0.12), (0.05, 0.05, 0.06), "z2_nose", 12, 8)
    for s in (-1, 1):
        ear = Matrix.Translation((s * 0.27, -0.56, 1.24)) @ Matrix.Rotation(s * math.radians(82), 4, "Y") @ Matrix.Rotation(math.radians(-10), 4, "X")
        with placed(k, ear):
            blob(k, (0, 0, 0.25), (0.13, 0.055, 0.29), "w4_ear", 14, 10)
            blob(k, (0, -0.035, 0.25), (0.082, 0.04, 0.22), "w4_ear_l", 12, 9)

    # the moss: a mantle over the shoulders of the jug that hangs down in a few broad tongues
    def mantle(P):
        a = np.arctan2(P[:, 0], P[:, 1])  # 0 behind
        low = 0.76 + 0.2 * np.cos(4 * a + 0.4) + 0.5 * np.where(a > 0, step(1.35, 1.7, a), step(1.7, 2.3, -a))
        d = jug(P)
        return -join(0.12, -(d - 0.085), d + 0.05, -(low - P[:, 2]) * 0.8, -(P[:, 2] - 1.4))

    def mossy(P, N):
        c = mix(flat(P, col(78, 116, 52)), col(150, 178, 84), step(0.5, 1.35, P[:, 2]))
        return mix(c, col(58, 88, 42), 0.6 * step(0.2, -0.4, N[:, 2]))
    sculpt(k, mantle, (-1.15, -1.15, 0.3), (1.15, 1.15, 1.55), 0.055, mossy, 0.3)
    # milk that swells out from under the lid
    k.lathe([(0, 1.46), (0.57, 1.47), (0.6, 1.53), (0.45, 1.6), (0, 1.63)], 30, "milk")
    for a, wide, low in ((-20, 0.2, 0.74), (-158, 0.16, 0.95)):
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        spill(k, [d * q + UP * z for q, z in ((0.4, 1.53), (0.58, 1.57), (0.685, 1.5), (0.7, 1.36), (K.reach(prof, 1.16) + 0.015, 1.16), (K.reach(prof, low) + 0.015, low))], d, wide, "milk")
    # the lid is thrown back
    cap(k, Matrix.Translation((0, 0.52, 1.56)) @ Matrix.Rotation(math.radians(-36), 4, "X") @ Matrix.Translation((0, -0.5, 0.0)), 0.84, 0.6, 36)

    # antlers: pale branches with a small cap at a few tips
    lines = [([(0.13, -0.62, 1.34), (0.4, -0.72, 1.56), (0.8, -0.62, 1.8), (1.0, -0.52, 2.16), (0.98, -0.5, 2.42)], (0.085, 0.075, 0.07, 0.06, 0.05)),
             ([(0.32, -0.7, 1.5), (0.42, -0.92, 1.62), (0.44, -0.98, 1.84)], (0.065, 0.055, 0.045)),
             ([(0.84, -0.6, 1.84), (1.08, -0.66, 1.88), (1.2, -0.68, 2.04)], (0.06, 0.052, 0.045))]
    fine = [(curve(p, 4), r) for p, r in lines]

    def antler(P):
        return join(0.05, *[tube_(P, p, spread(r, len(p))) for p, r in fine])

    def bark(P, N):
        return mix(flat(P, col(168, 132, 98)), col(238, 224, 196), step(1.35, 1.75, P[:, 2]))
    for s in (-1, 1):
        flip = np.array((s, 1, 1))
        sculpt(k, lambda P: antler(P * flip), (min(s * 0.0, s * 1.4), -1.15, 1.15), (max(s * 0.0, s * 1.4), -0.3, 2.6), 0.035, lambda P, N: bark(P * flip, N), 0.25)
        for (p, _), r, lean in zip(fine, (0.25, 0.17, 0.17), ((0.1, 0.0), (0.1, -0.35), (0.3, -0.2))):
            t = Vector((p[-1].x * s, p[-1].y, p[-1].z))
            cap(k, Matrix.Translation(t - UP * 0.01) @ Vector((s * lean[0], lean[1], 1)).to_track_quat("Z", "Y").to_matrix().to_4x4(), r, r * 0.85, 16, False)
    # the handle, a bent branch behind
    h = curve([(0.0, 0.72, 1.16), (0.0, 1.06, 1.28), (0.0, 1.28, 1.0), (0.0, 1.2, 0.6), (0.0, 0.84, 0.42)], 4)
    turn = Matrix.Rotation(math.radians(-62), 3, "Z")
    k.tube([turn @ p for p in h], [float(v) for v in spread((0.12, 0.09, 0.095, 0.085, 0.11), len(h))], "w4_branch", 10)


def iguanodon_egg(k, rng):
    """It sits up with its egg in its lap, and has just the thumb for telling you how it is getting on."""
    hide, back, belly = col(124, 146, 84), col(70, 92, 52), col(226, 216, 166)
    beak = col(78, 74, 74)
    A.egg(k, 1.26, "w4_iguan_egg", Matrix.Translation((0, -0.62, 0.04)) @ Matrix.Rotation(math.radians(4), 4, "X"), 30, 20)
    head = Matrix.Translation((-0.02, -0.16, 2.3)) @ turned(14, 8)
    loc, sc = into(head)

    def face(H):
        """Long, deep and flat-sided like a horse's, but it ends in a broad blunt beak."""
        skull = oval_(H, (0, 0.06, 0.02), (0.25, 0.3, 0.27))
        nose = join(0.1, cone_(H * np.array((1.18, 1, 1)), (0, -0.1, 0.03), (0, -0.66, -0.03), 0.23, 0.17), cone_(H * np.array((1.18, 1, 1)), (0, -0.1, -0.1), (0, -0.6, -0.13), 0.2, 0.13))
        tip = oval_(H, (0, -0.76, -0.09), (0.165, 0.13, 0.135))
        jaw = cone_(H * np.array((1.05, 1, 1)), (0, 0.0, -0.17), (0, -0.66, -0.22), 0.18, 0.09)
        return join(0.03, join(0.1, skull, nose, tip), jaw)
    spine = curve([(0, 0.34, 0.5), (0, 0.32, 0.95), (0, 0.22, 1.4), (0, 0.14, 1.8), (-0.01, -0.02, 2.22)], 4)
    wide = spread((0.56, 0.58, 0.44, 0.29, 0.22), len(spine))
    tail = curve([(0, 0.6, 0.42), (0.3, 1.0, 0.27), (0.72, 1.16, 0.17), (1.1, 1.1, 0.09)], 4)
    legs = [(curve([(s * 0.34, 0.16, 0.44), (s * 0.68, -0.28, 0.52), (s * 0.68, -0.6, 0.24), (s * 0.66, -0.74, 0.16)], 4), (0.36, 0.3, 0.2, 0.17)) for s in (-1, 1)]
    hold = (curve([(-0.32, 0.02, 1.5), (-0.62, -0.32, 1.14), (-0.5, -0.86, 0.94)], 5), (0.2, 0.155, 0.115))
    up = (curve([(0.32, 0.04, 1.5), (0.74, -0.16, 1.12), (0.94, -0.5, 1.42)], 5), (0.2, 0.155, 0.12))
    fist = Vector((0.96, -0.56, 1.52))

    def trunk(P):
        return smin(tube_(P, spine, wide), tube_(P, tail, spread((0.36, 0.24, 0.15, 0.06), len(tail))), 0.2)

    def limbs(P):
        d = np.min([tube_(P, p, spread(r, len(p))) for p, r in legs + [hold, up]], axis=0)
        for s in (-1, 1):
            for a in (-24, 0, 24):
                q = math.radians(-90 + s * 6 + a)
                f = np.array((s * 0.66, -0.72, 0.13))
                d = smin(d, cone_(P, tuple(f), tuple(f + np.array((math.cos(q) * 0.24, math.sin(q) * 0.24, -0.03))), 0.115, 0.095), 0.05)
        return smin(d, oval_(P, tuple(fist), (0.125, 0.14, 0.165)), 0.06)

    def beast(P):
        return smin(smin(trunk(P), limbs(P), 0.13), face(loc(P)) * sc, 0.12)

    def paint(P, N):
        t, _ = along(P, spine)
        u, _ = along(P, tail)
        front = -N[:, 1]
        c = mix(flat(P, hide), back, 0.85 * step(0.15, -0.8, front))
        c = mix(c, back, 0.75 * bands(t, 4.0, 0.36) * step(0.35, -0.2, front) * step(0.95, 0.85, t))
        c = mix(c, back, 0.75 * bands(u, 3.0, 0.4) * step(0.1, 0.25, u))
        c = mix(c, belly, step(0.36, 0.2, np.abs(P[:, 0])) * step(0.25, 0.65, front) * step(0.1, 0.0, trunk(P)))
        c = mix(c, hide, step(0.05, -0.02, limbs(P)) * step(-0.02, 0.06, trunk(P)))
        H = loc(P)
        x, y, z = H.T
        f = mix(flat(P, hide), back, step(0.08, 0.24, z + 0.1 * step(-0.2, -0.6, y)))
        f = mix(f, belly, step(-0.1, -0.2, z))
        f = mix(f, beak, step(0.02, -0.02, y + 0.72 + 0.35 * (z + 0.05)))
        return mix(c, f, step(0.08, 0.01, face(H)))
    sculpt(k, beast, (-1.2, -1.35, -0.1), (1.35, 1.45, 2.75), 0.048, paint, 0.3, lambda P: 0.85 * step(0.08, 0.0, face(loc(P))))
    with placed(k, head):
        reptile_eyes(k, face, (-0.1, 0.09), 0.105, 0.6, "z3_amber", (150, 160, 104))
        for s in (-1, 1):
            line(k, [touch(face, (s * 0.6, y, z), (-s, 0, 0), 0.0) for y, z in ((-0.22, -0.13), (-0.38, -0.155), (-0.55, -0.15), (-0.7, -0.17), (-0.84, -0.18))], 0.017, "w4_line")
            p = touch(face, (s * 0.4, -0.66, 0.035), (-s, 0, 0))
            blob(k, p, (0.014, 0.045, 0.026), "w4_dark", 9, 6, Matrix.Rotation(math.radians(-25), 3, "X"))
    # thumbs up: three fingers folded in, one above the other, and the great spike of a thumb
    for i, z in enumerate((0.095, 0.0, -0.095)):
        c = fist + UP * z
        pts = curve([c + Vector((0.08, -0.06, 0)), c + Vector((0.03, -0.16, 0)), c + Vector((-0.09, -0.165, 0)), c + Vector((-0.135, -0.06, 0))], 3)
        D.tint(k, D.tube(k, pts, [0.05, 0.056, 0.058, 0.058, 0.058, 0.058, 0.057, 0.054, 0.048, 0.034], 9), (124, 146, 84))
    k.tube(curve([fist + Vector((-0.01, -0.02, 0.08)), fist + Vector((-0.01, -0.03, 0.3)), fist + Vector((-0.04, -0.05, 0.6))], 4), [0.115, 0.112, 0.1, 0.09, 0.076, 0.06, 0.042, 0.024, 0.008], "w4_spike", 12)
    # the other hand lies on the egg, its fingers together
    for i, dx in enumerate((-0.09, 0.0, 0.09)):
        a = Vector((-0.5, -0.86, 0.94 - dx * 0.9))
        pts = curve([a, a + Vector((0.13, -0.1, 0.0 - dx * 0.1)), a + Vector((0.27, -0.13, -0.02 - dx * 0.2))], 3)
        D.tint(k, D.tube(k, pts, [0.075, 0.075, 0.072, 0.07, 0.066, 0.055, 0.03], 9), (124, 146, 84))
    k.tube(curve([(-0.5, -0.86, 1.02), (-0.42, -0.9, 1.18), (-0.36, -0.9, 1.36)], 4), [0.085, 0.082, 0.075, 0.066, 0.055, 0.044, 0.032, 0.02, 0.007], "w4_spike", 10)
    for s in (-1, 1):  # broad nails on the toes
        for a in (-24, 0, 24):
            q = math.radians(-90 + s * 6 + a)
            blob(k, (s * 0.66 + math.cos(q) * 0.3, -0.72 + math.sin(q) * 0.3, 0.1), (0.075, 0.075, 0.062), "w4_claw", 12, 7)


def arthropleura_skin(k, rng):
    """The long empty skin, rolled up like a sleeping bag and strapped. The end with the face on it stays out."""
    coat, pale, deep, under = (116, 68, 68), (222, 122, 66), (56, 34, 42), (150, 104, 74)
    shine, limb = (226, 206, 214), (204, 112, 52)
    c0, R, gap = Vector((0, 0.2, 0.92)), 0.8, 0.2
    D.ready(k)

    def roll(q, lift=0.0):
        a = math.radians(q)
        r = R - gap * q / 360 + lift
        return c0 + Vector((0, -math.cos(a) * r, math.sin(a) * r))
    # from the head over the top, down behind, under, and round again
    neck = [Vector((0, -0.84, 1.62)), Vector((0, -0.6, 1.71)), Vector((0, -0.3, 1.755))]
    path = curve(neck + [roll(q) for q in range(82, 82 + 23 * 22, 22)], 6)
    run = [0.0]
    for a, b in zip(path, path[1:]):
        run.append(run[-1] + (b - a).length)

    def at(s):
        """(the place, the way back along the skin, the way out) at s studs from the head."""
        s = min(max(s, 0), run[-1] - 1e-4)
        i = max(j for j in range(len(run) - 1) if run[j] <= s)
        t = (s - run[i]) / (run[i + 1] - run[i])
        d0 = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        d1 = (path[min(i + 2, len(path) - 1)] - path[i]).normalized()
        d = d0.lerp(d1, t).normalized()
        return path[i].lerp(path[i + 1], t), d, Vector((0, -d.z, d.y))
    # one closed skin, whose broad plates each lie a step over the next
    cols = [-1, -0.92, -0.72, -0.5, -0.3, 0, 0.3, 0.5, 0.72, 0.92, 1]
    m, rings, paint = len(cols), [], []
    n, s = 0, 0.02
    while n < 13:
        pitch, w = min(0.38 + 0.05 * n, 0.56), min(0.76 + 0.17 * n, 1.09)
        for f in (0.0, 0.25, 0.42, 0.6, 0.92, 1.0):
            top, low = [], []
            for u in cols:
                a = abs(u)
                t = max(0.0, (a - 0.5) / 0.5)
                p, _, out = at(s + pitch * f + 0.18 * t ** 2)
                high = 0.11 * f ** 1.5 - 0.02 * (f == 1.0) - 0.03 * min(a, 0.5) / 0.5 - (0.15 if s < 1.1 else 0.07) * (0.35 * t + 0.65 * t * t) - 0.03 * math.exp(-((a - 0.5) / 0.09) ** 2)
                p = p + Vector((u * w * (1 - 0.1 * abs(2 * f - 1) ** 3), 0, 0))
                top.append(p + out * high)
                low.append(p + out * (min(high, 0.0) - 0.05 - 0.02 * (1 - a)))
                q = D.mix(coat, deep, 0.9 * D.step(0.4, 0.0, f))
                q = D.mix(q, pale, 0.7 * D.step(0.6, 1.0, a))
                q = D.mix(q, pale, 0.95 * D.step(0.7, 0.95, f))
                gleam = max(0.0, 1 - abs(f - 0.42) / 0.17) * (1.0 if 0.25 < a < 0.75 else 0.5)
                paint.append(D.mix(q, shine, 0.95 * gleam))  # polished like armour
            rings.append(top + low[::-1])
            paint += [under] * m
        s += pitch
        n += 1
    for v, q in zip(k.loft(rings, "z3_hide"), paint):
        D.draw(k, v, q)
    # the rest of it, rolled up inside: only its edge shows, wound like a cake roll
    rings, edges = [], []
    for i in range(61):
        q = 82 + (360 * 3.55 - 82) * i / 60
        g, r = math.radians(q), R - gap * q / 360 - 0.075
        o = Vector((0, -math.cos(g), math.sin(g)))
        wide = 1.14 + 0.015 * math.sin(g * 1.5)
        rings.append([c0 + o * (r + h) + Vector((u, 0, 0)) for u, h in ((-wide, -0.03), (wide, -0.03), (wide + 0.02, 0.0), (wide, 0.03), (-wide, 0.03), (-wide - 0.02, 0.0))])
    for j, v in enumerate(k.loft(rings, "z3_hide")):
        D.draw(k, v, D.mix(under, pale, 0.5) if j % 6 in (2, 5) else under)
    # the hollow neck under the first plates
    D.Hide(k, [(0, -0.86, 1.54, 0.36, 0.09, 0.12), (0, -0.62, 1.6, 0.44, 0.1, 0.13), (0, -0.3, 1.63, 0.46, 0.08, 0.12), (0, 0.0, 1.64, 0.46, 0.04, 0.06)], under, 4, 16)
    for y, x, L in ((-0.74, 0.36, 0.8), (-0.4, 0.5, 0.9)):  # two pairs of legs
        for e in (-1, 1):
            q = curve([(e * x, y, 1.56), (e * (x + 0.26), y - 0.06, 1.56), (e * (x + 0.42), y - 0.12, 1.5 - 0.2 * L), (e * (x + 0.46), y - 0.18, 1.5 - 0.42 * L)], 4)
            vs = D.tube(k, q, [float(v) for v in spread((0.1, 0.095, 0.085, 0.065, 0.035), len(q))], 10)
            D.tint(k, vs, lambda p: D.mix(limb, deep, D.step(1.42, 1.2, p.z)))
    # the head: a small rounded shield, eyes on short stalks, bent feelers
    head = Matrix.Translation((0, -0.92, 1.6)) @ turned(0, 4) @ Matrix.Scale(1.08, 4)
    loc, sc = into(head)

    def face(H):
        m = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
        shield = oval_(H, (0, -0.04, 0.02), (0.56, 0.4, 0.21))
        chin = oval_(H, (0, -0.16, -0.14), (0.3, 0.28, 0.17))
        stalk = cone_(m, (0.3, -0.1, 0.04), (0.47, -0.17, 0.09), 0.13, 0.15)
        return join(0.07, shield, chin, stalk)

    def paint(P, N):
        H = loc(P)
        c = mix(flat(P, np.array(deep) / 255), np.array(coat) / 255, step(0.0, 0.2, H[:, 2]))
        c = mix(c, np.array(pale) / 255, 0.8 * step(-0.02, -0.07, H[:, 2]) * step(-0.17, -0.1, H[:, 2]))
        gleam = np.exp(-((H[:, 1] + 0.16 + 0.5 * H[:, 0] ** 2) / 0.05) ** 2) * step(0.1, 0.17, H[:, 2]) * step(0.3, 0.2, np.abs(H[:, 0]))
        return mix(c, np.array(shine) / 255, 0.75 * gleam)
    sculpt(k, lambda P: face(loc(P)) * sc, (-0.95, -1.75, 1.15), (0.95, -0.4, 2.2), 0.04, paint, 0.47, lambda P: 0.6 * step(-0.1, -0.2, loc(P)[:, 1]))
    with placed(k, head):
        for e in (-1, 1):
            out = Vector((e * 0.8, -0.6, 0.12)).normalized()
            p = touch(face, Vector((e * 0.47, -0.17, 0.09)) + out * 0.5, -out)
            D.eye(k, p - out * 0.02, out, 0.135, "w4_black", lid=(74, 44, 48))
            q = curve([(e * 0.15, -0.36, 0.0), (e * 0.2, -0.58, 0.04), (e * 0.29, -0.76, 0.22), (e * 0.42, -0.86, 0.5), (e * 0.64, -0.88, 0.8)], 4)
            vs = D.tube(k, q, [float(v) for v in spread((0.055, 0.05, 0.045, 0.04, 0.034, 0.014), len(q))], 9)
            t, _ = along(np.array([tuple(v.co) for v in vs]), q)
            for v, u in zip(vs, t):
                D.draw(k, v, D.mix(limb, deep, D.step(0.55, 0.9, 0.5 + 0.5 * math.cos(float(u) * TAU * 4))))
            # the great jaws: broad at the root, hooked towards each other, sharp and black at the tip
            q = curve([(e * 0.2, -0.24, -0.17), (e * 0.36, -0.46, -0.2), (e * 0.31, -0.72, -0.21), (e * 0.07, -0.86, -0.19)], 5)
            vs = D.tube(k, q, [float(v) for v in spread((0.1, 0.115, 0.095, 0.06, 0.012), len(q))], 10)
            t, _ = along(np.array([tuple(v.co) for v in vs]), q)
            for v, u in zip(vs, t):
                D.draw(k, v, D.mix(limb, (30, 22, 28), D.step(0.3, 0.6, float(u))))
    # two straps with a buckle each; in front they pass under the neck
    for x in (-0.56, 0.56):
        def far(q):
            """How far out the roll is at q degrees: the free end leaves it at the top."""
            return R - gap * (q + 360 * (1 - D.step(48, 82, q))) / 360
        r = []
        for i in range(48):
            g = TAU * i / 48
            o = Vector((0, -math.cos(g), math.sin(g)))
            r.append((c0 + o * far(360 * i / 48) + Vector((x, 0, 0)), o))
        k.loft([[p + o * h + Vector((u, 0, 0)) for u, h in ((-0.09, -0.04), (0.09, -0.04), (0.09, 0.035), (0.07, 0.05), (-0.07, 0.05), (-0.09, 0.035))] for p, o in r + r[:1]], "w4_strap", caps=False)
        g = math.radians(8)
        o, d = Vector((0, -math.cos(g), math.sin(g))), Vector((0, math.sin(g), math.cos(g)))
        c = c0 + o * (far(8) + 0.06) + Vector((x, 0, 0))
        k.tube([c + Vector((u, 0, 0)) + d * v for u, v in ((-0.13, -0.09), (-0.1, -0.12), (0.1, -0.12), (0.13, -0.09), (0.13, 0.09), (0.1, 0.12), (-0.1, 0.12), (-0.13, 0.09))], 0.03, "goldy", 7, closed=True)
        k.tube([c - d * 0.12, c + o * 0.02 + d * 0.1], 0.024, "goldy", 6)


MODELS = {
    "Good_MicroraptorEgg": microraptor_egg, "Good_PsittacosaurusQuill": psittacosaurus_quill, "Good_GlowcapStagMilk": glowcap_stag_milk,
    "Good_IguanodonEgg": iguanodon_egg, "Good_ArthropleuraSkin": arthropleura_skin,
}


PLAIN_BAKE = B.bake_object


def bake_object(o, name, size, others):
    (F.bake_object if "lock" in o.data.attributes else PLAIN_BAKE)(o, name, size, others)
    for extra in ("tint", D.LAYER):  # only the painting needed them
        if extra in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[extra])


def main():
    F.MODELS = MODELS  # for its check of the sizes
    A.MODELS = {name: F.fitted(make) for name, make in MODELS.items()}
    B.bake_object = bake_object
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z4"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z4.glb")
    A.TEXTURE = "animal_items_w2z4_draft" if A.DRAFT else "animal_items_w2z4"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z4.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
