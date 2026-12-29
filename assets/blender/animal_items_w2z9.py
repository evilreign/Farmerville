"""What the animals of World 2's zone 9, the Golden City, give, all in ONE file. Each item is its animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z9.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z9.py --draft      # small quick bake into /tmp/goods_w2z9
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z9.glb and assets/textures/animal_items_w2z9.png. The bodies are sculpted like those
of animal_items_w2z2.py: one smooth skin over soft shapes, coloured point by point. The eyes are those of the dinosaurs
in animal_items_w2z3.py. The first colour of each animal in the list of picks.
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
import animal_items_w2z2 as G  # noqa: E402
import animal_items_w2z3 as D  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU, UP = math.tau, Vector((0, 0, 1))
sol, curve, ball, ring, blob = A.sol, A.curve, A.ball, A.ring, A.blob
col, flat, turned, into, join, tube_, touch, placed, line = G.col, G.flat, G.turned, G.into, G.join, G.tube_, G.touch, G.placed, G.line
smin, step, mix, cone_, oval_ = G.smin, G.step, G.mix, G.cone_, G.oval_
eye, bump = D.eye, D.bump
blade, tuft, FEATHER = F.blade, F.tuft, G.FEATHER

PAINTS = {
    "w9_plume": G.hair((140, 90, 50), (190, 134, 82)),
    "w9_plume_d": G.hair((112, 70, 42), (156, 104, 62)),
    "w9_nape": G.hair((204, 150, 66), (246, 206, 124)),
    "w9_wing": G.hair((176, 122, 66), (226, 176, 108)),
    "w9_wing_d": G.hair((118, 78, 46), (172, 122, 76)),
    "w9_paw": sol((190, 138, 78), (220, 168, 104), 2),
    "w9_skin": ("skin", dict(grain=0.1)),
    "w9_line": sol((52, 36, 30), (68, 48, 40)),
    "w9_dark": sol((40, 30, 30), (54, 42, 40)),
    "w9_gold": sol((222, 154, 38), (255, 214, 98)),
    "w9_gold_d": sol((168, 106, 28), (214, 150, 52)),
    "w9_marble": ("marbled", dict(c0=(226, 216, 200), c1=(250, 246, 236), scale=0.9)),
    "w9_claw": sol((62, 48, 40), (86, 68, 56)),
    "w9_egg": sol((236, 222, 192), (255, 247, 226), 1.5),
    "w9_tongue": sol((206, 96, 92), (232, 128, 118)),
    "w9_yellow": sol((226, 172, 30), (250, 208, 62)),
    "w9_ivory": sol((236, 218, 178), (255, 248, 226), 2),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.12, edge_r=0.03) for key in PAINTS})
B.FINISH["w9_skin"] = dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.0)
for key in ("w9_line", "w9_dark"):
    B.FINISH[key] = dict(ao_amt=0.0, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def ready(k):
    """The layers have to be there before the first shape: adding one later would lose the vertices held."""
    D.ready(k)
    if not k.bm.verts.layers.float_vector.get("tint"):
        k.bm.verts.layers.float_vector.new("tint")


def sculpt(k, *args, **more):
    """G.sculpt in this pack's own paint."""
    k.bm.faces.ensure_lookup_table()
    n = len(k.bm.faces)
    G.sculpt(k, *args, **more)
    k.bm.faces.ensure_lookup_table()
    slot = k.mi("w9_skin")
    for f in k.bm.faces[n:]:
        f.material_index, f.smooth = slot, True


def both(P):
    """The left half laid over the right one."""
    return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)


def spine(P, N, pts, ups):
    """How far along the back each point lies (0 to 1), and how far it faces the back (1) or the belly (-1)."""
    pts, ups = np.array([tuple(p) for p in pts], float), np.array([tuple(u) for u in ups], float)
    best, at, h = np.full(len(P), 1e9), np.zeros(len(P)), np.zeros(len(P))
    n = len(pts) - 1
    for i in range(n):
        d = pts[i + 1] - pts[i]
        t = np.clip((P - pts[i]) @ d / (d @ d), 0, 1)
        far = np.linalg.norm(P - pts[i] - t[:, None] * d, axis=1)
        u = ups[i] * (1 - t[:, None]) + ups[i + 1] * t[:, None]
        u /= np.linalg.norm(u, axis=1)[:, None]
        near = far < best
        best[near], at[near], h[near] = far[near], ((i + t) / n)[near], np.sum(N * u, 1)[near]
    return at, h


def slope(sdf, at, e=0.02):
    """Which way is out of the skin at a point."""
    g = np.array(tuple(at), float)
    return Vector([float(sdf((g + d)[None])[0] - sdf((g - d)[None])[0]) for d in np.eye(3) * e]).normalized()


def look(k, face, s, y, z, r, lid, sunk=0.3, ahead=0.5, iris="z3_amber", up=0.0, slant=0.0):
    """An eye on the side of a head that looks along -y."""
    at = touch(face, (s * 0.9, y, z), (-s, 0, 0))
    out = slope(face, at)
    eye(k, at - out * r * sunk, out + Vector((0, -ahead, up)), r, iris, (0, -slant, 1), lid)


def nostril(k, face, p, d, size, key="w9_dark", rot=None):
    blob(k, touch(face, p, d, -0.002), size, key, 10, 6, rot)


def toe(k, at, yaw, L, r, colour):
    """One small toe lying on the ground, with a blunt claw."""
    M = D.pose((at[0], at[1], 0), yaw)
    D.tint(k, D.tube(k, [M @ Vector(p) for p in ((0, 0, r * 1.1), (L * 0.6, 0, r), (L * 0.9, 0, r * 0.9), (L, 0, r * 0.8))], [r, r, r * 0.85, r * 0.4], 7), colour)
    k.tube([M @ Vector(p) for p in ((L * 0.82, 0, r * 0.95), (L * 1.1, 0, r * 0.85), (L * 1.28, 0, r * 0.3))], [r * 0.6, r * 0.48, r * 0.12], "w9_claw", 6)


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def brachiosaurus_tooth(k, rng):
    """The long neck comes all the way down again, to balance one lost tooth on the nose. You can see where it is from."""
    ready(k)
    head = Matrix.Translation((-0.6, -0.22, 1.5)) @ turned(46, 0) @ Matrix.Scale(1.32, 4)
    loc, sc = into(head)

    def slit(H):
        """The smile: it goes up towards its corners."""
        return np.abs(H[:, 2] + 0.165 - 1.1 * np.maximum(H[:, 1] + 0.42, 0) ** 1.6) - 0.026 + 3 * np.maximum(H[:, 1] + 0.27, 0)

    def solid(H):
        skull = oval_(H, (0, 0.02, 0.0), (0.25, 0.29, 0.25))
        arch = oval_(H, (0, -0.13, 0.2), (0.155, 0.21, 0.25))
        snout = cone_(H * np.array((0.86, 1, 1.0)), (0, -0.16, -0.08), (0, -0.44, -0.09), 0.21, 0.165)
        tip = oval_(H, (0, -0.48, -0.09), (0.225, 0.17, 0.145))
        jaw = cone_(H * np.array((0.85, 1, 1)), (0, -0.1, -0.17), (0, -0.45, -0.21), 0.17, 0.125)
        return join(0.05, join(0.1, skull, arch, snout, tip), jaw)

    def face(H):
        return -smin(-solid(H), slit(H), 0.02)
    neck = curve([(0.42, 0.22, 1.02), (0.22, 0.14, 1.5), (0.04, 0.04, 1.98), (-0.2, -0.04, 2.22), (-0.44, -0.1, 2.1), (-0.52, -0.14, 1.82), (-0.56, -0.19, 1.56)], 4)
    tail = curve([(0.86, 0.36, 0.78), (1.12, 0.36, 0.62), (1.3, 0.24, 0.36), (1.36, 0.02, 0.17), (1.3, -0.24, 0.1)], 4)
    back = [*reversed(tail), *neck]
    ups = [Vector((0.6, 0, 0.8))] * len(tail) + [Vector(u) for u in curve([(0.3, 0, 0.9), (0.9, 0, 0.45), (0.8, 0, 0.6), (0, 0, 1), (-0.9, 0, 0.4), (-0.5, 0, 0.6), (0.3, 0.2, 0.9)], 4)]

    def body(P):
        d = join(0.2, oval_(P, (0.38, 0.2, 0.9), (0.42, 0.4, 0.42)), oval_(P, (0.76, 0.34, 0.8), (0.38, 0.37, 0.36)))
        d = join(0.16, d, tube_(P, neck, np.interp(np.linspace(0, 1, len(neck)), (0, 0.25, 0.55, 1), (0.38, 0.25, 0.2, 0.2))), tube_(P, tail, np.linspace(0.28, 0.035, len(tail))))
        for x, y, r, top in ((0.12, -0.1, 0.155, 0.8), (0.3, 0.48, 0.15, 0.8), (0.72, 0.02, 0.165, 0.66), (0.94, 0.58, 0.16, 0.66)):
            d = smin(d, cone_(P, (x, y, r * 0.55), (x + 0.03, y + 0.03, top), r, r * 1.15), 0.09)
        return np.maximum(d, -P[:, 2])

    def whole(P):
        return smin(body(P), face(loc(P)) * sc, 0.09)
    hide, dark, pale = col(150, 172, 88), col(84, 112, 54), col(246, 236, 182)

    def paint(P, N):
        t, h = spine(P, N, back, ups)
        w = step(0.05, 0.4, t)
        bands = np.max([step(0.034, 0.014, np.abs(t - c)) for c in (0.53, 0.64, 0.75, 0.86)], 0)
        c = mix(flat(P, pale), hide, step(-0.55, 0.0, h))
        c = mix(c, dark, np.maximum(step(0.4, 1.0, h) * 0.6, 0.85 * bands * w * step(-0.3, 0.25, h)))
        c = mix(c, hide, step(0.7, 0.55, P[:, 2]) * (np.abs(N[:, 2]) < 0.8) * 0.8)
        H = loc(P)
        x, y, z = H.T
        n = N @ np.array(head.to_3x3().normalized())
        f = mix(flat(P, pale), hide, step(-0.17, -0.03, z + 0.1 * n[:, 2]))
        f = mix(f, dark, 0.8 * step(0.14, 0.32, z))
        f = mix(f, col(120, 52, 48), step(0.022, 0.006, slit(H)) * step(-0.27, -0.31, y))
        return mix(c, f, step(0.09, 0.0, solid(H)) * step(0.24, 0.05, y))
    sculpt(k, whole, (-1.6, -1.25, -0.1), (1.6, 1.1, 2.6), 0.042, paint, share=0.33, keep=lambda P: 0.4 * step(0.06, 0.0, solid(loc(P))) * step(0.1, -0.1, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            look(k, face, s, -0.13, 0.05, 0.095, (92, 112, 58))
            nostril(k, solid, (s * 0.09, -1.2, -0.02), (0, 1, 0), (0.03, 0.016, 0.02))
        for a in (-62, -31, 33, 64):  # the smile, with one gap
            q = math.radians(a)
            p = Vector((math.sin(q) * 0.186, -0.445 - math.cos(q) * 0.16, -0.155))
            blob(k, p, (0.052, 0.028, 0.046), "w9_ivory", 10, 7, Matrix.Rotation(q, 3, "Z"))
    for x, y in ((0.12, -0.1), (0.72, 0.02), (0.3, 0.48), (0.94, 0.58)):
        for d in (-42, 0, 42):
            q = math.radians(-118 + d)
            blob(k, (x + math.cos(q) * 0.15, y + math.sin(q) * 0.15, 0.05), (0.055, 0.055, 0.05), "w9_claw", 9, 6)
    # the tooth: a long root, a broad spoon on top
    T = head @ Matrix.Translation((0, -0.44, 0.045)) @ turned(-28, 0) @ Matrix.Rotation(math.radians(-7), 4, "Y") @ Matrix.Scale(1.05 / 1.32, 4)
    tl, _ = into(T)

    def tooth(P):
        q = tl(P)
        crown = oval_(q, (0, 0, 0.84), (0.29, 0.175, 0.44))
        root = cone_(q * np.array((1, 1.1, 1)), (0, 0, 0.08), (0, 0.0, 0.6), 0.115, 0.17)
        d = smin(crown, root, 0.12)
        return -smin(-d, oval_(q, (0, -0.24, 0.92), (0.2, 0.17, 0.32)), 0.05)

    def enamel(P, N):
        q = tl(P)
        c = mix(flat(P, col(200, 152, 96)), col(255, 246, 220), step(0.3, 0.62, q[:, 2] - 0.12 * np.cos(q[:, 0] * 6)))
        return mix(c, col(236, 208, 160), 0.8 * step(0.03, -0.05, oval_(q, (0, -0.24, 0.92), (0.2, 0.17, 0.32))))
    c = T @ Vector((0, 0, 0.65))
    sculpt(k, tooth, [v - 0.8 for v in c], [v + 0.8 for v in c], 0.045, enamel, share=0.4)


def quetzalcoatlus_egg(k, rng):
    """It stands there like a stork, and has brought itself an egg."""
    ready(k)
    whole_ = Matrix.Translation((0.42, 0.28, 0)) @ turned(50)
    with placed(k, whole_):
        head = Matrix.Translation((0, -0.32, 2.56)) @ turned(0, 17) @ Matrix.Scale(1.22, 4)
        loc, sc = into(head)

        def face(H):
            skull = oval_(H, (0, 0.02, 0.02), (0.17, 0.215, 0.19))
            q = H * np.array((1.25, 1, 1))
            beak = cone_(q, (0, -0.12, -0.02), (0, -1.36, -0.08), 0.15, 0.03)
            return join(0.12, skull, beak)
        neck = curve([(0, 0.12, 1.28), (0, -0.1, 1.5), (0, -0.17, 1.9), (0, -0.21, 2.28), (0, -0.28, 2.56)], 3)

        def whole(P):
            m = both(P)
            d = join(0.18, oval_(P, (0, 0.12, 1.25), (0.27, 0.3, 0.24)), oval_(P, (0, 0.4, 1.12), (0.2, 0.28, 0.2)))
            d = smin(d, tube_(P, neck, np.interp(np.linspace(0, 1, len(neck)), (0, 0.4, 1), (0.22, 0.155, 0.155))), 0.12)
            arm = tube_(m, curve([(0.17, 0.02, 1.32), (0.34, 0.2, 1.0), (0.31, -0.04, 0.52), (0.34, -0.1, 0.07)], 3), np.interp(range(10), (0, 3, 6, 9), (0.14, 0.115, 0.092, 0.075)))
            leg = join(0.03, tube_(m, curve([(0.13, 0.45, 1.06), (0.2, 0.36, 0.68), (0.19, 0.52, 0.32), (0.19, 0.55, 0.07)], 3), np.interp(range(10), (0, 3, 6, 9), (0.17, 0.12, 0.085, 0.075))), cone_(m, (0.19, 0.56, 0.07), (0.2, 0.3, 0.05), 0.075, 0.07))
            tail = cone_(P, (0, 0.55, 1.08), (0, 0.8, 0.98), 0.1, 0.03)
            return np.maximum(smin(join(0.06, d, arm, leg, tail), face(loc(P)) * sc, 0.09), -P[:, 2])
        sand, cream, brown, rust = col(202, 158, 112), col(246, 234, 212), col(136, 94, 66), col(136, 94, 66)

        def paint(P, N):
            c = mix(flat(P, sand), cream, step(0.15, -0.5, N[:, 2] + 0.5 * N[:, 1]))
            c = mix(c, cream, 0.9 * step(1.35, 1.6, P[:, 2]) * step(0.35, -0.1, N[:, 1]))
            c = mix(c, brown, 0.75 * step(0.2, 0.8, N[:, 1]) * step(1.4, 1.7, P[:, 2]))
            c = mix(c, brown, 0.7 * step(0.7, 0.3, P[:, 2]))
            H = loc(P)
            x, y, z = H.T
            f = mix(flat(P, cream), sand, step(0.07, 0.13, z + 0.1 * y))
            f = mix(f, col(142, 118, 104), step(-0.32, -0.46, y))
            f = mix(f, col(92, 74, 68), step(-0.8, -1.15, y))
            f = mix(f, rust, 0.8 * step(0.12, 0.18, z) * step(-0.3, -0.2, y))
            f = mix(f, brown, 0.7 * step(0.07, 0.2, y) * step(-0.1, 0.05, z))
            return mix(c, f, step(0.06, 0.0, face(H)) * step(0.22, 0.1, y))
        sculpt(k, whole, (-0.7, -2.3, -0.1), (0.7, 1.05, 3.3), 0.036, paint, share=0.33, keep=lambda P: 0.3 * step(0.05, 0.0, face(loc(P))))
        with placed(k, head):
            for s in (-1, 1):
                look(k, face, s, -0.045, 0.045, 0.07, (150, 106, 72), ahead=0.55, iris="w9_yellow")
                line(k, [touch(face, (s * 0.5, y, z), (-s, 0, 0), 0.0) for y, z in ((0.03, -0.09), (-0.12, -0.085), (-0.4, -0.072), (-0.8, -0.08), (-1.3, -0.09))], 0.011, "w9_line")
                nostril(k, face, (s * 0.5, -0.36, 0.015), (-s, 0, 0), (0.008, 0.05, 0.012))
            horn = [(t, 0.15 * (1 - t) ** 1.25 + 0.004) for t in (0, 0.2, 0.4, 0.6, 0.8, 1)]  # a pointed fin at the root of the beak
            rings = [[(math.cos(a) * r * 0.48, -0.33 - 0.09 * t + math.sin(a) * r, 0.02 + 0.4 * t) for a in [TAU * i / 14 for i in range(14)]] for t, r in horn]
            for i, v in enumerate(k.loft(rings, "z3_hide")):
                D.draw(k, v, D.mix((30, 78, 168), (64, 142, 226), (i // 14) / 5))
        for s in (-1, 1):  # the long wing finger, folded up and back with its skin
            pts = [(s * 0.37, -0.06, 0.5, 0.05, 0.07, 0.07), (s * 0.47, 0.13, 0.76, 0.06, 0.085, 0.17), (s * 0.475, 0.42, 1.1, 0.06, 0.08, 0.24), (s * 0.4, 0.74, 1.42, 0.045, 0.06, 0.16), (s * 0.27, 1.02, 1.68, 0.025, 0.03, 0.04)]
            D.Hide(k, pts, lambda q, h, a, p: D.mix((204, 150, 112), (122, 78, 58), step(-0.1, 0.45, h)), 3, 10, ups=[(0, -0.7, 0.7)] * 5)
            for d in (-34, 0, 34):
                toe(k, (s * 0.34, -0.11), -90 + d, 0.15, 0.045, (166, 118, 76))
            for d in (-24, 0, 24):
                toe(k, (s * 0.2, 0.3), -90 + d, 0.18, 0.05, (166, 118, 76))
        tip = head @ Vector((0, -1.24, -0.08))
    tip = whole_ @ tip
    egg_in_cloth(k, tip)


def egg_in_cloth(k, tip):
    """An egg in a sling of red cloth, hung by its knot from `tip`."""
    h, low = 1.08, tip.z - 1.3
    at = Vector((tip.x, tip.y, low))
    A.egg(k, h, "w9_egg", Matrix.Translation(at), 24, 14)
    red, deep, gold = (206, 52, 48), (150, 30, 38), (246, 190, 74)
    turn, n = math.radians(-12), 28

    def rim(a):
        return 0.4 + 0.2 * abs(math.cos(a)) ** 3

    def row(t, off):
        out = []
        for i in range(n):
            a = TAU * i / n
            q = t * math.acos(1 - 2 * rim(a))
            z = -math.cos(q)
            r = math.sin(q) * h * 0.385 * (1 - 0.17 * z) + off + 0.012 * math.sin(a * 6) * t
            out.append(at + Vector((math.cos(a + turn) * r, math.sin(a + turn) * r, (z + 1) * h / 2 - off * (1 - t))))
        return out
    marks = [(0.04, 0.05), (0.2, 0.05), (0.4, 0.05), (0.6, 0.048), (0.78, 0.046), (0.88, 0.046), (0.93, 0.05), (1.0, 0.05), (1.02, 0.02), (0.96, -0.02)]
    vs = k.loft([row(t, off) for t, off in marks], "z3_hide")
    for i, v in enumerate(vs):
        t = marks[i // n][0]
        D.draw(k, v, gold if t > 0.9 else D.mix(red, deep, 0.6 * max(0, math.sin(6 * TAU * (i % n) / n)) * t))
    for s in (-1, 1):  # two corners go up to the knot
        d = Vector((math.cos(turn), math.sin(turn), 0)) * s
        flat_ = Vector((-d.y, d.x, 0))
        pts = [at + d * 0.44 + UP * h * 0.42, at + d * 0.5 + UP * h * 0.62, at + d * 0.42 + UP * h * 0.88, at + d * 0.2 + UP * h * 1.08, tip - UP * 0.05]
        D.Hide(k, [(*p, w, 0.035, 0.035) for p, w in zip(pts, (0.2, 0.19, 0.14, 0.09, 0.07))], lambda q, e, a, p: gold if abs(math.cos(a)) > 0.93 and q < 3.4 else D.mix(red, deep, 0.5 * step(2, 4, q)), 3, 10,
               ups=[d, d, d + UP * 0.5, d * 0.4 + UP, d * 0.4 + UP])
    D.tint(k, blob(k, tip - UP * 0.01, (0.13, 0.12, 0.12), "z3_hide", 14, 9), red)
    for s in (-1, 1):  # its two ears
        d = Vector((math.cos(turn), math.sin(turn), 0)) * s
        D.Hide(k, [(*(tip + d * 0.05 + UP * 0.03), 0.05, 0.035, 0.035), (*(tip + d * 0.18 + UP * 0.15), 0.1, 0.035, 0.035), (*(tip + d * 0.32 + UP * 0.2), 0.085, 0.025, 0.025), (*(tip + d * 0.42 + UP * 0.16), 0.03, 0.015, 0.015)],
               lambda q, e, a, p: D.mix(red, deep, 0.5 * step(1, 0, q)), 2, 10, ups=[(0, -1, 0.4)] * 4)


def giganotosaurus_tooth(k, rng):
    """First prize: the cup is its head, wide open, and the great tooth stands in the jaw."""
    ready(k)
    whole_ = Matrix.Translation((0.05, 0.05, 0)) @ turned(60)
    with placed(k, whole_):
        cup = [(0, 0), (0.62, 0), (0.66, 0.05), (0.62, 0.12), (0.5, 0.15), (0.46, 0.22), (0.2, 0.33), (0.15, 0.4), (0.2, 0.46), (0.22, 0.5), (0.17, 0.55), (0.2, 0.62), (0.42, 0.72), (0.5, 0.79), (0.5, 0.85), (0.4, 0.88), (0, 0.88)]
        k.lathe(cup, 32, "w9_gold")
    with placed(k, whole_ @ Matrix.Translation((0, 0, -0.24)) @ Matrix.Scale(1.1, 4)):
        hinge = Matrix.Translation((0, 0.12, 1.42))
        upper, lower = hinge @ turned(0, -52), hinge @ turned(0, -6)
        U, _ = into(upper)
        L, _ = into(lower)

        def skull(P):
            """Long, low and narrow, with a rough ridge along the snout and a bony brow over each eye."""
            q, m = P * np.array((1.12, 1, 1)), both(P)
            d = join(0.1, cone_(q, (0, 0.05, 0.16), (0, -0.4, 0.15), 0.31, 0.24), cone_(q, (0, -0.35, 0.13), (0, -0.85, 0.11), 0.215, 0.185), G.Z.sd_roundbox(q, (0, -0.95, 0.1), (0.165, 0.2, 0.165), 0.12))
            d = join(0.05, d, cone_(m, (0.19, -0.06, 0.38), (0.185, -0.44, 0.305), 0.085, 0.075), cone_(m, (0.075, -0.4, 0.305), (0.055, -0.98, 0.235), 0.05, 0.035))
            cut = -P[:, 2] + 0.0 + 0.05 * np.sin(np.clip((P[:, 1] + 1.1) / 0.8, 0, 1) * math.pi)
            return -smin(-d, -np.where(P[:, 1] < -0.1, cut, cut - 6 * (P[:, 1] + 0.1)), 0.05)

        def jaw(P):
            q = P * np.array((1.05, 1, 1))
            d = join(0.08, cone_(q, (0, 0.05, -0.14), (0, -0.55, -0.15), 0.25, 0.22), G.Z.sd_roundbox(P, (0, -0.86, -0.17), (0.175, 0.21, 0.17), 0.1))
            d = -smin(-d, -(P[:, 2] + 0.02), 0.04)
            return -smin(-d, oval_(P, (0, -0.56, 0.02), (0.125, 0.46, 0.13)), 0.03)

        def cheek(P):
            m = both(P)
            return join(0.08, cone_(m, (0.08, 0.02, 0.1), (0.1, -0.2, 0.18), 0.2, 0.13), oval_(P, (0, 0.12, 0.0), (0.3, 0.27, 0.33)))
        C, _ = into(hinge @ turned(0, -28))

        def whole(P):
            neck = tube_(P, curve([(0, 0.02, 0.9), (0, 0.1, 1.15), (0, 0.18, 1.42)], 3), np.linspace(0.42, 0.3, 7))
            d = smin(np.maximum(neck, 0.92 - P[:, 2]), cheek(C(P)), 0.12)
            return smin(d, np.minimum(skull(U(P)), jaw(L(P))), 0.07)
        hide, dark, pale = col(198, 140, 66), col(104, 66, 38), col(246, 222, 168)

        def paint(P, N):
            u, l = U(P), L(P)
            nu, nl = N @ np.array(upper.to_3x3()), N @ np.array(lower.to_3x3())
            up = skull(u) < jaw(l)
            c = mix(flat(P, hide), dark, 0.9 * step(0.0, 0.8, N[:, 1]))
            for z in (1.06, 1.42):  # two broad bands down the neck
                c = mix(c, dark, 0.85 * step(0.13, 0.05, np.abs(P[:, 2] - z + 0.25 * P[:, 1])) * step(-0.12, 0.1, P[:, 1]))
            c = mix(c, pale, step(0.2, 0.8, -N[:, 1]) * step(1.5, 1.3, P[:, 2]))
            a = mix(flat(P, col(222, 176, 104)), hide, step(0.03, 0.16, u[:, 2]))
            a = mix(a, dark, step(0.2, 0.34, u[:, 2] + 0.1 * step(-0.6, -1.0, u[:, 1])))
            b = mix(flat(P, pale), hide, step(-0.3, -0.12, l[:, 2]))
            j = np.where(up[:, None], a, b)
            c = mix(c, j, step(0.05, -0.15, C(P)[:, 1] + 0.05) * (P[:, 2] > 1.15))
            socket = np.linalg.norm(u[:, 1:] - np.array((-0.31, 0.19)), axis=1)
            c = mix(c, col(62, 40, 32), 0.9 * step(0.19, 0.12, socket) * up * step(0.1, 0.16, np.abs(P[:, 0])))
            wet = np.where(up, step(-0.55, -0.8, nu[:, 2]) * step(0.06, 0.04, u[:, 2]) * (u[:, 1] < -0.05), step(0.01, -0.01, oval_(l, (0, -0.56, 0.02), (0.135, 0.47, 0.135))))
            inside = step(0.1, 0.0, np.linalg.norm((C(P) - np.array((0, -0.24, 0.02))) / np.array((1, 1.0, 1.6)), axis=1) - 0.12) * step(-0.1, -0.5, (N @ np.array((hinge @ turned(0, -28)).to_3x3()))[:, 1])
            return mix(c, col(176, 70, 64), np.maximum(wet, inside))
        sculpt(k, whole, (-0.65, -1.4, 0.85), (0.65, 0.85, 2.95), 0.036, paint, share=0.5)
        to = np.array(upper)
        with placed(k, upper):
            for s in (-1, 1):
                look(k, lambda Q: whole(Q @ to[:3, :3].T + to[:3, 3]), s, -0.31, 0.19, 0.082, (70, 46, 34), ahead=0.25, up=0.05, sunk=0.16, slant=0.75, iris="w9_yellow")
                for y, h, r in ((-0.1, 0.2, 0.06), (-0.27, 0.27, 0.07), (-0.43, 0.17, 0.055)):  # jagged horns over the eye
                    thorn(k, (s * 0.18, y, 0.35), (s * 0.23, y + 0.07, 0.4 + h), r, (88, 54, 34), (0, -0.02, 0))
                nostril(k, skull, (s * 0.6, -1.03, 0.17), (-s, 0, 0), (0.014, 0.045, 0.026))
                for y, h in ((-1.05, 0.13), (-0.93, 0.21), (-0.79, 0.14), (-0.65, 0.19)):
                    fang(k, (s * (0.135 if y > -0.9 else 0.095), y, 0.05), -h, 0.036)
        with placed(k, lower):
            for s in (-1, 1):
                for y, h in ((-1.02, 0.1), (-0.9, 0.15), (-0.48, 0.12)):
                    fang(k, (s * (0.155 if y > -0.9 else 0.1), y, -0.05), h, 0.034)
            blob(k, (0, -0.4, -0.08), (0.1, 0.3, 0.05), "w9_tongue", 14, 8)
        # the handles, before and behind
        for pts in ([(0, -0.3, 0.86), (0, -0.78, 0.74), (0, -1.12, 0.92), (0, -1.08, 1.2), (0, -0.86, 1.3)], [(0, 0.3, 0.86), (0, 0.7, 0.76), (0, 0.96, 1.06), (0, 0.86, 1.46), (0, 0.45, 1.56)]):
            p = curve(pts, 7)
            n = len(p) - 1
            k.tube(p, [0.05 + 0.025 * math.sin(math.pi * i / n) for i in range(n + 1)], "w9_gold", 10)
        for z, tall in ((1.16, 0.24), (1.7, 0.26)):  # single spikes down the back of the neck
            p = Vector(touch(whole, (0, 0.95, z), (0, -1, 0), -0.05))
            thorn(k, p, p + Vector((0, 0.85, 0.5)).normalized() * (tall + 0.05), 0.07, (88, 54, 34))
        great_tooth(k, lower @ Vector((0, -0.68, -0.16)))


def thorn(k, a, b, r, colour, bend=(0, 0, 0)):
    """One pointed horn or spike from a to b."""
    a, b = Vector(a), Vector(b)
    pts = [a, a.lerp(b, 0.5) + Vector(bend), b]
    D.tint(k, D.tube(k, pts, [r, r * 0.62, r * 0.08], 8), colour)


def fang(k, at, h, r):
    """One flat, slightly backswept tooth, `h` long (downwards if negative)."""
    x, y, z = at
    k.loft([[(x + math.cos(a) * r * f * 0.6, y + g + math.sin(a) * r * f, z + h * t) for a in [TAU * i / 7 for i in range(7)]] for t, f, g in ((-0.2, 0.9, 0), (0.25, 1, 0), (0.65, 0.65, 0.008), (1, 0.1, 0.03))], "w9_ivory")


def great_tooth(k, at):
    """The tooth of a hunter that slices: a blade, bent back a little, brown at the root."""
    line_ = curve([(0, 0, 0), (0, -0.13, 0.5), (0, -0.15, 1.0), (0, 0.06, 1.55)], 7)
    n, sides, rings = len(line_) - 1, 20, []
    for i, p in enumerate(line_):
        t = i / n
        f = 1 - 0.1 * abs(t - 0.3) if t < 0.3 else (1 - ((t - 0.3) / 0.7) ** 1.9) + 0.02
        rings.append([at + p + Vector((math.cos(a) * 0.105 * f, math.copysign(abs(math.sin(a)) ** 1.15, math.sin(a)) * 0.185 * f, 0)) for a in [TAU * j / sides for j in range(sides)]])
    for i, v in enumerate(k.loft(rings, "z3_hide")):
        t = (i // sides) / n
        D.draw(k, v, D.mix(D.mix((166, 106, 58), (226, 184, 122), step(0.1, 0.36, t)), (255, 248, 226), step(0.34, 0.5, t)))


def griffin_feather(k, rng):
    """It sits like the statue at the gate, and holds up one golden feather like a banner."""
    ready(k)
    k.lathe([(0, 0), (0.86, 0), (0.88, 0.04), (0.86, 0.12), (0.76, 0.17), (0.74, 0.24), (0, 0.24)], 32, "w9_marble", at=(0.12, 0.1, 0))
    k.tube(ring(0.8, (0.12, 0.1, 0.17), 32), 0.035, "w9_gold", 7, closed=True)
    head = Matrix.Translation((0.08, -0.12, 1.86)) @ turned(28, 2) @ Matrix.Scale(1.15, 4)
    loc, sc = into(head)

    def face(H):
        m = both(H)
        d = join(0.08, oval_(H, (0, 0.03, 0.03), (0.23, 0.28, 0.22)), oval_(H, (0, -0.16, -0.02), (0.16, 0.18, 0.15)))
        beak = join(0.03, tube_(H, curve([(0, -0.24, 0.0), (0, -0.38, 0.01), (0, -0.48, -0.06), (0, -0.51, -0.17)], 4), np.interp(np.linspace(0, 1, 13), (0, 0.5, 1), (0.125, 0.085, 0.016))), cone_(H, (0, -0.2, -0.1), (0, -0.38, -0.11), 0.09, 0.045))
        d = join(0.03, d, beak)
        return smin(d, cone_(m, (0.1, -0.24, 0.12), (0.21, -0.03, 0.14), 0.045, 0.04), 0.035)

    def body(P):
        d = join(0.16, oval_(P, (0.2, 0.42, 0.62), (0.44, 0.46, 0.4)), oval_(P, (0.12, 0.06, 1.08), (0.36, 0.34, 0.5)))
        d = smin(d, cone_(P, (0.1, 0.0, 1.3), (0.08, -0.08, 1.8), 0.29, 0.22), 0.1)
        for s in (-1, 1):  # the lion's haunches and paws
            x = 0.2 + s * 0.4
            d = smin(d, oval_(P, (x, 0.34, 0.5), (0.2, 0.34, 0.3)), 0.07)
            d = smin(d, cone_(P, (x + s * 0.02, 0.1, 0.32), (x + s * 0.03, -0.14, 0.32), 0.105, 0.105), 0.06)
        d = smin(d, cone_(P, (0.33, -0.12, 0.95), (0.33, -0.34, 0.42), 0.13, 0.075), 0.06)  # one eagle's leg stands
        d = smin(d, tube_(P, curve([(-0.08, -0.08, 1.12), (-0.36, -0.3, 1.0), (-0.62, -0.46, 1.16)], 4), [0.14] * 3 + [0.1] * 3 + [0.075] * 3), 0.06)  # and one is raised
        tail = curve([(0.4, 0.8, 0.42), (0.72, 0.82, 0.32), (0.92, 0.5, 0.33), (0.86, 0.1, 0.34)], 4)
        return smin(d, tube_(P, tail, [0.075] * 13), 0.05)

    def whole(P):
        return smin(body(P), face(loc(P)) * sc, 0.08)
    lion, dark, pale, gold_, beak_ = col(206, 154, 88), col(160, 108, 58), col(154, 102, 60), col(244, 200, 84), col(238, 168, 48)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        c = mix(flat(P, lion), dark, 0.6 * step(0.3, 0.9, N[:, 1]))
        front = step(0.2, -0.05, P[:, 1]) * step(0.62, 0.8, P[:, 2])
        c = mix(c, pale, front)
        c = mix(c, beak_, step(0.045, 0.03, cone_(P, (0.33, -0.12, 0.95), (0.33, -0.34, 0.42), 0.13, 0.075)) * step(0.74, 0.66, P[:, 2]) * step(-0.1, -0.16, P[:, 1]))
        c = mix(c, beak_, step(-0.4, -0.48, P[:, 0]))
        f = mix(flat(P, pale), col(128, 82, 48), step(0.1, 0.24, z))
        f = mix(f, col(224, 170, 88), step(0.1, 0.24, y))
        f = mix(f, gold_, step(-0.24, -0.28, y))
        f = mix(f, col(128, 144, 174), step(-0.32, -0.36, y))
        f = mix(f, col(46, 50, 66), step(-0.42, -0.5, y))
        return mix(c, f, step(0.08, 0.0, face(H)))
    sculpt(k, whole, (-0.95, -0.95, 0.2), (1.25, 1.15, 2.35), 0.042, paint, share=0.3, keep=lambda P: 0.6 * step(0.06, 0.0, face(loc(P))))
    with placed(k, head):
        for s in (-1, 1):
            look(k, face, s, -0.13, 0.055, 0.07, (150, 112, 70), slant=0.25)
            nostril(k, face, (s * 0.9, -0.31, 0.03), (-s, 0, 0), (0.01, 0.026, 0.014))
            line(k, [touch(face, (s * 0.9, y, z), (-s, 0, 0), 0.002) for y, z in ((-0.19, -0.07), (-0.27, -0.065), (-0.35, -0.065), (-0.41, -0.085))], 0.012, "w9_line")
    # neck hackles and chest, broad and lying flat
    for row, (z, m, L) in enumerate(((1.72, 11, 0.3), (1.5, 12, 0.33), (1.26, 12, 0.34), (1.02, 12, 0.3))):
        for i in range(m):
            a = TAU * (i + 0.5 * (row % 2)) / m
            d = Vector((math.cos(a), math.sin(a), 0))
            o = Vector((0.1, 0.0 + 0.02 * row, z))
            if row > 1 and d.y > 0.35:
                continue
            q = touch(whole, o + d * 1.0, -d)
            if (q - o).length > 0.5:
                continue
            tuft(k, q, d, (0, 0, -1), L * rng.uniform(0.92, 1.1), 0.13, 0.03, "w9_nape" if row < 2 and d.y > -0.6 else "w9_plume" if (i + row) % 3 else "w9_plume_d", 0.24, shape=FEATHER)
    # the wings, folded along the back: three broad layers each
    for s in (-1, 1):
        for j, (L, w, key) in enumerate(((1.15, 0.17, "w9_wing_d"), (0.95, 0.17, "w9_wing"), (0.66, 0.15, "w9_plume"))):
            for i in range(3 + (j < 2)):
                f = i / 3
                a = Vector((0.12 + s * (0.33 + 0.05 * j), 0.08 + 0.13 * i, 1.38 - 0.1 * f + 0.02 * j))
                e = a + Vector((s * (0.16 - 0.02 * i), 0.42 + 0.1 * f, -0.52 + 0.26 * f)) * L
                blade(k, [a - (e - a) * 0.08, a.lerp(e, 0.35) + Vector((s * 0.09, 0, 0.05)), a.lerp(e, 0.72) + Vector((s * 0.07, 0, 0.03)), e], w, (s, 0.15, 0.2), key, 0.22, FEATHER)
        blob(k, (0.12 + s * 0.35, 0.08, 1.36), (0.13, 0.17, 0.15), "w9_plume", 12, 8)
    for i in range(5):  # the tuft of the tail
        a = TAU * i / 5
        tuft(k, Vector((0.86, 0.12, 0.34)) + Vector((math.cos(a) * 0.05, 0, math.sin(a) * 0.05)), Vector((math.cos(a), 0, math.sin(a))), (-0.25, -1, 0.05), 0.34, 0.09, 0.04, "w9_wing_d", 0.4)
    for x in (-0.2, 0.62):  # the lion's paws, the eagle's toes
        for t in (-1, 0, 1):
            blob(k, (x + t * 0.075, -0.22 + 0.02 * abs(t), 0.3), (0.05, 0.07, 0.06), "w9_paw", 10, 7)
    for t in (-38, 0, 38):
        q = math.radians(-90 + t)
        p = Vector((0.33, -0.36, 0.27))
        k.tube(curve([p + Vector((0, 0, 0.08)), p + Vector((math.cos(q) * 0.12, math.sin(q) * 0.12, 0.05)), p + Vector((math.cos(q) * 0.22, math.sin(q) * 0.22, 0.0))], 3), [0.055, 0.052, 0.05, 0.046, 0.042, 0.032, 0.012], "w9_claw", 8)
    # the feather, taller than its owner: one shaft and one broad smooth vane
    shaft = curve([(-0.58, -0.56, 0.42), (-0.64, -0.56, 1.1), (-0.76, -0.54, 1.75), (-1.12, -0.48, 2.5)], 10)
    n = len(shaft) - 1
    k.tube(shaft, [0.075 * (1 - 0.6 * i / n) for i in range(n + 1)], "w9_gold_d", 8)
    rings = []
    for i in range(9, n + 1):
        t = (i - 9) / (n - 9)
        w = 0.33 * math.sin(math.pi * min(1, 0.1 + 0.9 * t) ** 0.8) ** 0.6 if t < 1 else 0.02
        p = shaft[i]
        d = (shaft[min(i + 1, n)] - shaft[i - 1]).normalized()
        side = d.cross(Vector((0.25, -1, 0))).normalized()
        f = side.cross(d)
        rings.append([p + side * (math.cos(a) * w * (1.1 * (1 - 0.5 * bump(t, 0.36, 0.09)) if math.cos(a) > 0 else 0.85 * (1 - 0.5 * bump(t, 0.6, 0.09)))) - d * (abs(math.cos(a)) * w * 0.55) + f * (math.sin(a) * 0.035 + 0.05 * math.cos(a) ** 2) for a in [TAU * j / 16 for j in range(16)]])
    k.loft(rings, "w9_gold")
    grip = Vector((-0.63, -0.5, 1.17))
    for t in (-1, 0, 1):  # talons round the shaft
        p = grip + Vector((0, 0, 0.085 * t))
        k.tube(curve([p + Vector((0.05, 0.02, 0)), p + Vector((0.07, -0.11, 0)), p + Vector((-0.03, -0.17, 0)), p + Vector((-0.12, -0.08, -0.01))], 3), [0.05, 0.052, 0.05, 0.048, 0.044, 0.04, 0.034, 0.026, 0.02, 0.01], "w9_claw", 8)


def tsintaosaurus_skin(k, rng):
    """The skin of its face and tall crest, slipped off whole and hung on a hat stand. It makes a fine party hat."""
    ready(k)
    k.lathe([(0, 0), (0.56, 0), (0.58, 0.05), (0.54, 0.11), (0.3, 0.16), (0.12, 0.24), (0.075, 0.36), (0.07, 0.8), (0.11, 0.86), (0.07, 0.92), (0.07, 1.4), (0, 1.4)], 28, "w9_gold")
    head = Matrix.Translation((0.12, 0.02, 1.32)) @ turned(40, 2) @ Matrix.Scale(1.2, 4)
    loc, sc = into(head)

    def crest(H):
        """It starts at the tip of the snout, runs up over it and stands up, leaning a little back."""
        pts = curve([(0, -0.44, 0.03), (0, -0.25, 0.1), (0, -0.09, 0.26), (0, 0.02, 0.52), (0, 0.13, 0.8), (0, 0.27, 1.08)], 4)
        return tube_(H, pts, np.interp(np.linspace(0, 1, len(pts)), (0, 0.3, 0.55, 0.75, 0.9, 1), (0.05, 0.11, 0.14, 0.18, 0.2, 0.12)), (2.1, 1, 1)) * 0.6

    def skull(H):
        d = join(0.1, oval_(H, (0, 0.05, 0.0), (0.245, 0.29, 0.24)), cone_(H, (0, -0.1, -0.04), (0, -0.42, -0.11), 0.2, 0.13))
        bill = oval_(H, (0, -0.56, -0.15), (0.225, 0.2, 0.085))  # the broad duck bill
        return join(0.05, join(0.08, d, bill), cone_(H, (0, -0.05, -0.17), (0, -0.5, -0.215), 0.14, 0.1))

    def face(H):
        return smin(skull(H), crest(H), 0.06)

    def cape(P):
        """The empty neck: a soft bell with folds and an open, wavy hem."""
        x, y, z = P[:, 0] - 0.14, P[:, 1] - 0.14, P[:, 2]
        a = np.arctan2(y, x)
        t = np.clip((1.36 - z) / 0.82, 0, 1)
        r = 0.23 + 0.2 * t ** 0.8 + 0.05 * t * np.sin(5 * a + 0.6)
        d = (np.sqrt(x * x + y * y) - r) * 0.85
        hem = 0.56 + 0.06 * np.sin(3 * a + 1)
        return np.maximum(d, np.maximum(hem - z, z - 1.4))

    def whole(P):
        d = smin(cape(P), face(loc(P)) * sc, 0.1)
        x, y, z = P[:, 0] - 0.14, P[:, 1] - 0.14, P[:, 2]
        t = np.clip((1.36 - z) / 0.82, 0, 1)
        hollow = np.maximum((np.sqrt(x * x + y * y) - (0.15 + 0.2 * t ** 0.8)) * 0.85, z - 1.1)
        return -smin(-d, hollow, 0.02)
    hide, back, pale, red, bill_, inside = col(230, 212, 176), col(204, 158, 100), col(250, 238, 212), col(210, 146, 48), col(112, 96, 88), col(236, 200, 166)

    def paint(P, N):
        H = loc(P)
        x, y, z = H.T
        a = np.arctan2(P[:, 1] - 0.14, P[:, 0] - 0.14)
        c = mix(flat(P, hide), back, 0.75 * step(0.55, 0.85, 0.5 + 0.5 * np.cos((P[:, 2] - 1.2) * TAU / 0.3)) * step(-0.6, 0.1, np.sin(a - 0.6)))
        c = mix(c, pale, step(0.72, 0.6, P[:, 2]))
        r = np.sqrt((P[:, 0] - 0.14) ** 2 + (P[:, 1] - 0.14) ** 2)
        t = np.clip((1.36 - P[:, 2]) / 0.82, 0, 1)
        c = mix(c, inside, step(0.045, 0.01, np.abs(r - (0.15 + 0.2 * t ** 0.8))) * step(1.12, 1.05, P[:, 2]))
        f = mix(flat(P, hide), pale, step(-0.06, -0.18, z))
        f = mix(f, back, 0.6 * step(0.05, 0.2, z))
        f = mix(f, bill_, step(-0.47, -0.55, y))
        w = step(0.05, 0.0, crest(H)) * step(0.06, 0.2, z)
        q = mix(flat(P, red), col(250, 240, 214), step(0.42, 0.5, z - 0.4 * y) * step(0.66, 0.58, z - 0.4 * y))
        q = mix(q, col(250, 240, 214), step(0.8, 0.88, z - 0.4 * y))
        return mix(c, mix(f, q, w), step(0.08, 0.0, face(H)))
    sculpt(k, whole, (-1.0, -1.05, 0.4), (0.95, 0.95, 2.85), 0.036, paint, share=0.55, keep=lambda P: 0.3 * step(0.06, 0.0, face(loc(P))))
    with placed(k, head):
        for s in (-1, 1):
            look(k, skull, s, -0.12, 0.06, 0.092, (150, 112, 76))
            nostril(k, skull, (s * 0.075, -1.2, -0.1), (0, 1, 0), (0.028, 0.014, 0.018))
        pts = [touch(face, (-0.9, y, z), (1, 0, 0), 0.003) for y, z in ((-0.18, -0.13), (-0.34, -0.18), (-0.5, -0.195), (-0.62, -0.19))]
        pts += [touch(face, (0, -1.3, -0.19), (0, 1, 0), 0.003)]
        pts += [touch(face, (0.9, y, z), (-1, 0, 0), 0.003) for y, z in ((-0.62, -0.19), (-0.5, -0.195), (-0.34, -0.18), (-0.18, -0.13))]
        line(k, pts, 0.014, "w9_line")


MODELS = {name: F.fitted(make) for name, make in {
    "Good_GriffinFeather": griffin_feather,
    "Good_TsintaosaurusSkin": tsintaosaurus_skin,
    "Good_QuetzalcoatlusEgg": quetzalcoatlus_egg,
    "Good_GiganotosaurusTooth": giganotosaurus_tooth,
    "Good_BrachiosaurusTooth": brachiosaurus_tooth,
}.items()}


def bake_object(o, name, size, others, bake=B.bake_object):
    bake(o, name, size, others)
    for layer in ("tint", D.LAYER):  # only the painting needed them
        if layer in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[layer])


B.bake_object = bake_object


def main():
    F.MODELS = A.MODELS = MODELS
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z9"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z9.glb")
    A.TEXTURE = "animal_items_w2z9_draft" if A.DRAFT else "animal_items_w2z9"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z9.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
