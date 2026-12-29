"""What the five animals of World 2's zone 6 (the Frozen Vault) give, all in ONE file. Each item is its animal.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z6.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z6.py --draft      # small quick bake into /tmp/goods_w2z6
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z6.glb and assets/textures/animal_items_w2z6.png. The sculpting is that of
animal_items_w2z2.py, the hides and eyes of the dinosaur those of animal_items_w2z3.py. Faces and colours follow the
first colour of each animal in assets/blender/<species>.py.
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
import animal_items_w2z2 as W2  # noqa: E402
import animal_items_w2z3 as W3  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU, GOLDEN, UP = math.tau, F.GOLDEN, F.UP
sol, curve, ball, blob = A.sol, A.curve, A.ball, K.blob
blade, tuft = F.blade, F.tuft
smin, step, mix, cone_, oval_ = W2.smin, W2.step, W2.mix, W2.cone_, W2.oval_
hair, col, turned, into, join, tube_ = W2.hair, W2.col, W2.turned, W2.into, W2.join, W2.tube_
sculpt, touch, placed, flat, line, eye = W2.sculpt, W2.touch, W2.placed, W2.flat, W2.line, W2.eye

PAINTS = {
    "w6_lea": hair((128, 112, 98), (186, 168, 150)), "w6_lea_d": hair((74, 64, 58), (118, 104, 94)), "w6_lea_l": hair((216, 216, 218), (252, 252, 252)), "w6_lea_c": hair((208, 196, 180), (240, 232, 220)), "w6_lea_k": hair((30, 28, 32), (62, 58, 64)),
    "w6_snow": hair((206, 214, 226), (252, 253, 255)),
    "w6_snow_d": hair((172, 188, 212), (226, 234, 246)),
    "w6_hide": sol((116, 124, 140), (146, 154, 168), 2),
    "w6_hide_d": sol((84, 90, 106), (108, 114, 130), 2),
    "w6_ice": sol((112, 172, 214), (176, 220, 244), 2),
    "w6_milk": sol((246, 244, 238), (255, 255, 255)),
    "w6_yarn": sol((132, 78, 46), (180, 116, 72), 3),
    "w6_yarn_d": sol((84, 50, 34), (116, 72, 46), 3),
    "w6_yarn_l": sol((176, 114, 68), (224, 164, 108), 3),
    "w6_mear": sol((176, 128, 104), (206, 156, 130)),
    "w6_tusk": sol((222, 194, 146), (255, 240, 206), 2),
    "w6_shell": sol((238, 226, 200), (255, 249, 232), 1.4),
    "w6_shell_in": sol((186, 164, 134), (212, 192, 162), 1.4),
    "w6_iris": sol((112, 66, 30), (150, 92, 44)),
    "w6_line": sol((58, 56, 62), (74, 72, 78)),
    "w6_claw": sol((62, 58, 58), (84, 78, 76)),
    # dire wolf
    "w6_wolf": hair((136, 129, 121), (206, 198, 184)),
    "w6_wolf_d": hair((88, 84, 83), (148, 141, 135)),
    "w6_wolf_l": hair((200, 190, 174), (250, 245, 234)),
    "w6_fleece": sol((236, 222, 194), (255, 248, 230), 3),
    "w6_wood": sol((150, 98, 56), (204, 146, 92), 2.2),
    "w6_wood_d": sol((108, 66, 38), (152, 100, 60), 2.2),
    "w6_stave": sol((176, 118, 66), (226, 168, 108), 2.4),
    "w6_stave_d": sol((152, 98, 54), (204, 146, 92), 2.4),
    # woolly rhino
    "w6_rug": hair((98, 62, 38), (172, 116, 72)),
    "w6_rug_d": hair((74, 48, 34), (136, 92, 60)),
    "w6_rug_l": hair((132, 84, 48), (208, 148, 94)),
    "w6_amber": sol((206, 136, 44), (244, 186, 84)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06 if paint[0] == "hair" else 0.18, edge_r=0.03) for key, paint in PAINTS.items()})
B.FINISH["w6_iris"] = B.FINISH["w6_line"] = dict(ao_amt=0.0, edge_amt=0.0)


def both(P):
    """Folds the right side onto the left, for pairs."""
    return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)


def normal(sdf, p):
    g = np.array(tuple(p), float)
    return Vector([float(sdf((g + e)[None])[0] - sdf((g - e)[None])[0]) for e in np.eye(3) * 0.02]).normalized()


def layers(k):
    """Every layer a paint needs has to be there before the first shape."""
    W3.ready(k)
    if not k.bm.verts.layers.float_vector.get("tint"):
        k.bm.verts.layers.float_vector.new("tint")
    if not k.bm.verts.layers.float_vector.get("hair"):
        k.bm.verts.layers.float_vector.new("hair")
    if not k.bm.faces.layers.int.get("lock"):
        k.bm.faces.layers.int.new("lock")
    if not k.bm.loops.layers.uv.get("UVMap"):
        k.bm.loops.layers.uv.new("UVMap")


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def zigzag(a, teeth, phase=0.0):
    """0 to 1: broad, uneven teeth round a broken shell."""
    t = (a / TAU * teeth + phase) % 1
    n = math.floor(a / TAU * teeth + phase) % teeth
    high = 0.72 + 0.28 * math.sin(n * 2.4 + 1)
    return (1 - abs(2 * t - 1)) * high


def shell(k, prof, rim, teeth, M=None, phase=0.0, tooth=0.16, thick=0.05, per=6):
    """A thick shell along `prof`, a function of t (0 the pole, 1 the rim's foot) giving (r, z), its rim broken in a zigzag."""
    M = M or Matrix.Identity(4)
    n = teeth * per

    def row(t, inset):
        out = []
        for j in range(n):
            a = TAU * j / n
            u = t * (1 + tooth * zigzag(a, teeth, phase))
            r, z = prof(u)
            out.append(M @ Vector((math.cos(a) * (r - inset), math.sin(a) * (r - inset), z + inset * (1 if t < 0.3 else 0))))
        return out
    ts = [0.06, 0.2, 0.36, 0.52, 0.68, 0.84, 1.0]
    k.loft([row(t, 0) for t in ts] + [row(1.0, thick * 0.9)], "w6_shell", caps=True)
    k.loft([row(t, thick) for t in reversed(ts[3:])], "w6_shell_in", caps=True)


def leaellynasaura_egg(k, rng):
    """It has only just hatched, and looks at you with eyes made for the long polar night. Its tail is out already."""
    layers(k)
    H = 2.1

    def egg_at(u):  # u: 0 at the foot, 1 where the rim's teeth begin
        q = math.pi * 0.6 * u
        z = -math.cos(q)
        return math.sin(q) * H * 0.385 * (1 - 0.17 * z), (z + 1) * H / 2
    shell(k, egg_at, None, 9, phase=0.2, tooth=0.2)

    head = Matrix.Translation((-0.02, -0.16, 1.98)) @ turned(20, 0) @ Matrix.Scale(1.8, 4)
    loc, sc = into(head)

    def face(P):
        m = both(P)
        skull = oval_(P, (0, 0.03, 0.04), (0.215, 0.25, 0.215))
        snout = cone_(P * np.array((1.12, 1, 1)), (0, -0.1, 0.0), (0, -0.33, -0.06), 0.17, 0.092)
        bill = cone_(P * np.array((1.1, 1, 1)), (0, -0.33, -0.05), (0, -0.44, -0.12), 0.09, 0.034)
        cheek = oval_(m, (0.09, -0.12, -0.1), (0.1, 0.18, 0.09))
        jaw = cone_(P, (0, 0.02, -0.12), (0, -0.355, -0.145), 0.13, 0.05)
        brow = cone_(m, (0.12, -0.02, 0.17), (0.125, -0.13, 0.14), 0.045, 0.04)
        return join(0.05, join(0.09, skull, snout, cheek), bill, jaw, brow)

    def body(P):
        m = both(P)
        d = tube_(P, curve([(0, 0.1, 0.75), (0, 0.12, 1.15), (0, 0.06, 1.55), (0, -0.02, 1.85)], 3), np.linspace(0.5, 0.25, 10))
        arm = tube_(m, curve([(0.3, -0.12, 1.2), (0.44, -0.36, 1.36), (0.38, -0.55, 1.5), (0.37, -0.69, 1.44)], 3), (0.15, 0.14, 0.125, 0.115, 0.105, 0.1, 0.095, 0.095, 0.095, 0.09))
        d = smin(d, arm, 0.08)
        return d

    def whole(P):
        return smin(body(P), face(loc(P)) * sc, 0.12)
    hide, back, belly, beak = col(166, 148, 132), col(112, 98, 88), col(244, 244, 242), col(60, 64, 78)

    def paint(P, N):
        x, y, z = loc(P).T
        c = mix(flat(P, hide), back, step(0.0, 0.45, P[:, 1] + 0.3 * N[:, 1]))
        c = mix(c, belly, step(0.24, 0.1, np.abs(P[:, 0])) * step(-0.1, -0.5, N[:, 1]) * step(-0.05, -0.16, z))
        f = mix(flat(P, hide), belly, step(0.0, -0.085, z + 0.1 * (y + 0.2)))
        f = mix(f, back, step(0.12, 0.26, z + 0.25 * y) * 0.9)
        ring = np.sqrt(((y + 0.16) / 1.1) ** 2 + (z - 0.055) ** 2)
        f = mix(f, belly, step(0.285, 0.255, ring) * step(0.0, 0.05, z) * step(0.07, 0.11, np.abs(x)))  # the pale brow
        f = mix(f, back, step(0.18, 0.16, ring) * step(0.07, 0.11, np.abs(x)))  # and the dark ring round the eye
        f = mix(f, beak, step(-0.285, -0.305, y - 0.25 * (z + 0.03)))
        return mix(c, f, step(0.12, 0.01, face(loc(P))))
    sculpt(k, whole, (-1.0, -1.25, 0.1), (1.0, 0.9, 2.8), 0.045, paint, 0.27, lambda P: 0.7 * step(0.1, 0.0, face(loc(P))) * step(0.15, 0.0, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.7, -0.16, 0.055), (-s, 0.1, 0), 0.0)
            out = (normal(face, at) + Vector((s * 0.1, -0.45, 0))).normalized()
            W3.eye(k, at - out * 0.028, out, 0.125, "w6_iris", lid=(238, 234, 228))
            for y, z, L, key in ((0.06, 0.06, 0.2, "w6_lea"), (0.02, -0.03, 0.2, "w6_lea_l"), (0.09, -0.06, 0.2, "w6_lea"), (-0.04, -0.12, 0.17, "w6_lea_l"), (0.06, -0.14, 0.18, "w6_lea_l")):  # its cheeks are furry
                p = touch(face, (s * 0.7, y, z), (-s, 0, 0), 0.0)
                F.tuft(k, p, normal(face, p), (s * 0.35, 0.55, -0.8), L, 0.065, 0.045, key, 0.3)
            line(k, [touch(face, (s * 0.6, y, z), (-s, 0, 0), 0.006) for y, z in ((-0.12, -0.065), (-0.17, -0.095), (-0.24, -0.118), (-0.32, -0.127), (-0.39, -0.13))] + [touch(face, (s * 0.03, -0.8, -0.137), (0, 1, 0), 0.006)], 0.011, "w6_line")
            blob(k, touch(face, (s * 0.6, -0.325, -0.03), (-s, 0, 0), 0.0), (0.008, 0.02, 0.012), "w6_line", 8, 5)
    for s in (-1, 1):
        for i in (-1, 0, 1):  # three fingers over the edge
            x = s * 0.37
            pts = [(x + 0.045 * i, -0.64, 1.48), (x + 0.1 * i, -0.755, 1.44), (x + 0.12 * i, -0.8, 1.34), (x + 0.125 * i, -0.8, 1.25)]
            W3.Hide(k, [(*p, w) for p, w in zip(pts, (0.05, 0.054, 0.052, 0.044))], (78, 72, 76), 2, 8, ups=[(0, 0.2, 1), (0, -0.6, 0.8), (0, -1, 0.2), (0, -1, 0)])
            k.tube([(x + 0.125 * i, -0.81, 1.26), (x + 0.127 * i, -0.82, 1.2), (x + 0.127 * i, -0.81, 1.16)], [0.036, 0.03, 0.01], "w6_claw", 7)
    # a piece of the shell still on its head

    def cap_at(u):
        q = 1.15 * u
        return math.sin(q) * 0.4, math.cos(q) * 0.46 - 0.46
    shell(k, cap_at, None, 6, M=head @ Matrix.Translation((0.02, 0.15, 0.345)) @ Matrix.Rotation(math.radians(-32), 4, "X") @ Matrix.Rotation(math.radians(9), 4, "Y") @ Matrix.Scale(0.66, 4), phase=0.4, tooth=0.3, thick=0.04)
    # the tail: over the edge behind, down the side and once round the foot
    way = [(40, 0.3, 1.0, 0.2), (36, 0.62, 1.46, 0.2), (26, 0.93, 1.38, 0.19), (14, 1.0, 0.95, 0.175), (-6, 0.98, 0.5, 0.165), (-34, 0.9, 0.2, 0.155), (-70, 0.86, 0.14, 0.145), (-106, 0.86, 0.13, 0.135), (-142, 0.9, 0.12, 0.12),
           (-176, 0.98, 0.14, 0.105), (-200, 1.08, 0.32, 0.085), (-212, 1.12, 0.6, 0.065), (-206, 1.1, 0.88, 0.045), (-194, 1.04, 1.02, 0.03)]
    secs, ups = [], []
    for a, r, z, w in way:
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        secs.append((*(d * r + UP * z), w))
        low = max(0, 1 - z / 0.5)
        ups.append(tuple(d + UP * 1.5 * low))

    def ringed(s, h, a, p):
        if s > 10.2:
            return W3.mix((246, 246, 248), (34, 32, 36), W3.step(11.2, 11.4, s))
        return W3.mix((226, 218, 206), (104, 90, 80), W3.step(0.4, 0.6, 0.5 + 0.5 * math.cos(TAU * (s - 0.45) / 1.5)))
    W3.Hide(k, secs, ringed, 4, 10, ups=ups)
    # its winter coat: locks down the neck and all along the tail
    for row, (z, n) in enumerate(((1.92, 11), (1.74, 12))):
        for i in range(n):
            a = TAU * (i + 0.5 * row) / n
            d = Vector((math.cos(a), math.sin(a), 0))
            p = touch(body, Vector((0, 0.06, z)) + d * 0.9, -d)
            F.tuft(k, p, d, (0, 0, -1), 0.3 * rng.uniform(0.9, 1.15), 0.115, 0.1, "w6_lea_l" if d.y < -0.35 else "w6_lea", 0.3)
    rope = curve([p[:3] for p in secs], 4)
    fat = [p.x for p in curve([(p[3], 0, 0) for p in secs], 4)]
    for i in range(3, len(rope) - 1, 2):
        s, w = i / 4, fat[i]
        d = (rope[i + 1] - rope[i - 1]).normalized()
        o = Vector((rope[i].x, rope[i].y, 0)).normalized()
        o = (o - d * o.dot(d)).normalized()
        u = d.cross(o)
        dark = math.cos(TAU * (s - 0.2) / 1.5) > 0
        key = "w6_lea_k" if s > 11.2 else "w6_lea_l" if s > 10.2 else "w6_lea_d" if dark else "w6_lea_c"
        for q in (-75, 0, 75):
            q = math.radians(q + (18 if i % 4 == 1 else -18))
            n = o * math.cos(q) + u * math.sin(q)
            p = rope[i] + n * w * 0.9
            if p.z > 0.05:
                F.tuft(k, p, n, d, max(0.26, w * 2.3) * rng.uniform(0.9, 1.1), max(w * 0.66, 0.05), 0.012, key, 0.3)
    e = (rope[-1] - rope[-3]).normalized()  # the black brush at its end
    for i in range(6):
        a = TAU * i / 6
        n = e.orthogonal().normalized()
        n = n * math.cos(a) + e.cross(n) * math.sin(a)
        F.tuft(k, rope[-2] + n * 0.02, n, e, 0.36, 0.06, 0.07, "w6_lea_k", 0.4)


def dire_wolf_fur(k, rng):
    """A trapper hat, fur side out, on its wooden block. The wolf it came from still looks out over the brim."""
    layers(k)
    # the block: a turned foot, a neck and a plain wooden head
    k.lathe([(0, 0), (0.62, 0), (0.66, 0.05), (0.64, 0.13), (0.5, 0.18), (0.22, 0.24), (0.17, 0.36), (0.2, 0.44)], 28, "w6_wood_d")
    k.lathe(K.smooth([(0.16, 0.4), (0.3, 0.46), (0.45, 0.7), (0.52, 1.0), (0.5, 1.35), (0.3, 1.6), (0, 1.68)], 3), 26, "w6_wood")

    head = Matrix.Translation((0, -0.34, 1.68)) @ turned(0, 4) @ Matrix.Scale(1.12, 4)
    loc, sc = into(head)

    def face(P):
        m = both(P)
        d = join(0.13, oval_(P, (0, -0.02, 0.085), (0.335, 0.36, 0.3)), oval_(P, (0, -0.28, 0.105), (0.235, 0.26, 0.19)), oval_(m, (0.245, -0.27, -0.02), (0.15, 0.22, 0.13)), oval_(m, (0.235, -0.11, -0.15), (0.2, 0.28, 0.2)))
        d = join(0.08, d, cone_(P, (0, -0.42, 0.035), (0, -0.84, -0.12), 0.14, 0.108), cone_(P, (0, -0.4, -0.13), (0, -0.8, -0.195), 0.21, 0.165))
        d = smin(d, cone_(P, (0, -0.25, -0.24), (0, -0.77, -0.32), 0.18, 0.105), 0.05)
        d = smin(d, cone_(m, (0.085, -0.5, 0.14), (0.23, -0.4, 0.155), 0.052, 0.045), 0.07)
        return smin(d, oval_(P, (0, -0.935, -0.145), (0.1, 0.065, 0.078)), 0.03)

    def hat(P):
        d = np.maximum(oval_(P, (0, 0.05, 1.5), (0.78, 0.74, 0.82)), 1.12 - P[:, 2])
        m = both(P)
        flap = oval_(m, (0.68, 0.1, 0.98), (0.13, 0.33, 0.6))
        return smin(d, flap, 0.12)

    def whole(P):
        return smin(hat(P), face(loc(P)) * sc, 0.12)
    coat, crown, pale, mask, bridge = col(172, 164, 152), col(112, 106, 102), col(252, 247, 236), col(78, 72, 72), col(176, 146, 116)

    def paint(P, N):
        x, y, z = loc(P).T
        ax = np.abs(x)
        c = mix(flat(P, coat), crown, step(1.5, 2.1, P[:, 2]))
        f = mix(flat(P, coat), crown, step(0.1, 0.32, z))
        f = mix(f, bridge, step(0.13, 0.04, ax) * step(-0.38, -0.5, y))
        f = mix(f, pale, step(0.0, -0.07, z + 0.12 * (y + 0.6)) * step(0.0, -0.15, y))  # cheeks, lips and chin
        f = mix(f, pale, step(0.2, 0.27, ax) * step(0.02, -0.06, z) * step(0.0, -0.1, y))
        f = mix(f, pale, np.exp(-(((ax - 0.13) / 0.075) ** 2 + ((z - 0.235) / 0.05) ** 2)) * step(-0.2, -0.3, y))  # spots over the eyes
        e = np.sqrt(((ax - 0.2) / 1.4) ** 2 + ((z - 0.075 - 0.35 * (ax - 0.2)) / 0.8) ** 2)
        f = mix(f, mask, 0.9 * step(0.125, 0.07, e) * step(-0.2, -0.32, y))
        return mix(c, f, step(0.12, 0.01, face(loc(P))))
    sculpt(k, whole, (-1.1, -1.65, 0.2), (1.1, 1.0, 2.5), 0.048, paint, 0.2, lambda P: 0.8 * step(0.1, 0.0, face(loc(P))) * step(-0.1, -0.25, loc(P)[:, 1]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.185, -1.0, 0.075), (0, 1, 0), 0.0)
            out = (normal(face, at) + Vector((s * 0.1, -0.7, 0))).normalized()
            eye(k, at + out * 0.016, 0.052, out, "w6_amber")
            lid = [at + out * 0.035 + Vector((s * u, 0.25 * abs(u), v)) for u, v in ((-0.105, -0.02), (-0.06, 0.035), (0.0, 0.066), (0.06, 0.082), (0.115, 0.07))]
            k.tube(curve(lid, 3), [0.012, 0.02, 0.026, 0.03, 0.032, 0.033, 0.034, 0.034, 0.032, 0.028, 0.022, 0.017, 0.01], "z2_line", 7)
            line(k, [touch(face, (s * 0.7, y, z), (-s, 0, 0), 0.003) for y, z in ((-0.4, -0.2), (-0.48, -0.245), (-0.62, -0.265), (-0.78, -0.27))] + [touch(face, (s * 0.02, -1.4, -0.262), (0, 1, 0), 0.002)], 0.016)
            # tall ears, rounded at the tip
            lean = Matrix.Translation((s * 0.27, 0.0, 0.3)) @ Matrix.Rotation(math.radians(s * 12), 4, "Y") @ Matrix.Rotation(math.radians(s * 16), 4, "Z")
            with placed(k, lean):
                for key, w, h, y0, t in (("w6_ear", 0.185, 0.62, 0.0, 0.065), ("w6_ear_l", 0.125, 0.47, -0.048, 0.03)):
                    prof = [(0.95, -0.1), (1.0, 0.08), (0.93, 0.3), (0.74, 0.55), (0.48, 0.78), (0.24, 0.94), (0.05, 1.0)]
                    k.loft([[(math.cos(a) * w * f, y0 + math.sin(a) * t * f ** 0.5 - 0.05 * (1 - f), v * h) for a in [TAU * i / 12 for i in range(12)]] for f, v in prof], key)
        blob(k, (0, -0.965, -0.13), (0.094, 0.06, 0.068), "z2_nose", 16, 10)
        blob(k, (0, -0.965, -0.17), (0.045, 0.05, 0.05), "z2_nose", 10, 7)
        for s in (-1, 1):
            blob(k, (s * 0.05, -1.012, -0.145), (0.02, 0.014, 0.016), "z2_eye", 8, 6)
    # the fleece lining, rolled out along the brim
    rim = [Vector((math.cos(a) * 0.66, 0.05 + math.sin(a) * 0.63, 1.15 + 0.03 * math.sin(3 * a))) for a in [TAU * i / 32 for i in range(32)]]
    k.tube(rim, 0.12, "w6_fleece", 9, closed=True)
    # the fur, combed back from the face and down
    inv = head.inverted()

    def lay(p, d, L, w, key, lift=0.07, flow=None):
        q = touch(whole, p, d)
        h = inv @ q
        if float(face(np.array(h)[None])[0]) < 0.03 and h.y < -0.12:
            return
        n = -Vector(d).normalized()
        flow = flow or Vector((n.x * 0.6, 0.9 + n.y, -0.75))
        tuft(k, q, n, flow, L * rng.uniform(0.85, 1.15), w, lift, key, 0.28, curl=rng.uniform(-0.06, 0.06))
    tone = lambda i, z: ("w6_wolf_d", "w6_wolf", "w6_wolf_d")[i % 3] if z > 0.6 else ("w6_wolf", "w6_wolf_d", "w6_wolf")[i % 3]
    for i in range(120):
        z = 1 - 1.3 * (i + 0.5) / 120
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        lay(Vector((0, 0.05, 1.5)) + d * 1.2, -d, 0.36, 0.13, tone(i, z), 0.03)
    for s in (-1, 1):
        for row in range(5):  # the flaps
            for j in range(5):
                a = math.radians(-62 + 31 * (j + 0.5 * (row % 2)))
                d = Vector((s * math.cos(a), math.sin(a) * 0.9 + 0.0, 0))
                p = Vector((s * 0.62, 0.1 + 0.18 * math.sin(a), 1.3 - 0.17 * row))
                lay(p + d * 0.7, -d, 0.36, 0.12, ("w6_wolf", "w6_wolf", "w6_wolf_d")[(j + row) % 3], 0.03, Vector((0, 0.1, -1)))
        for ring_, (y, L) in enumerate(((-0.24, 0.42), (-0.1, 0.46))):  # the pale ruff that frames the face
            for i in range(7):
                a = math.radians(22 - 88 * (i + 0.5 * ring_) / 6)
                rad = Vector((s * math.cos(a), 0, math.sin(a)))
                q = touch(face, Vector((0, y, -0.05)) + rad, -rad)
                tuft(k, head @ q, rad * 0.55 + Vector((0, -0.7, 0)), rad + Vector((0, 0.45, -0.45)), L * rng.uniform(0.9, 1.12), 0.125, 0.05, "w6_wolf_l" if i % 4 != 1 else "w6_wolf", 0.3)
        # fleece inside each flap
        blob(k, (s * 0.605, 0.08, 0.92), (0.085, 0.27, 0.5), "w6_fleece", 14, 10)
        # a cord on each flap
        k.tube(curve([(s * 0.68, -0.02, 0.5), (s * 0.7, -0.1, 0.34), (s * 0.64, -0.2, 0.2)], 4), 0.03, "leather", 7)
        ball(k, 0.06, (s * 0.64, -0.2, 0.17), "leather", 10, 7)


def lofted(P, K, n=2.5):
    """A solid through cross-sections along -Y, each (y, half width, top, bottom), with well-rounded corners."""
    K = np.array(K, float)
    y = -P[:, 1]
    w, t, b = (np.interp(y, K[:, 0], K[:, i]) for i in (1, 2, 3))
    c, h = (t + b) / 2, (t - b) / 2
    q = ((np.abs(P[:, 0]) / w) ** n + (np.abs(P[:, 2] - c) / h) ** n) ** (1 / n)
    return np.maximum((q - 1) * np.minimum(w, h), np.maximum(K[0, 0] - y, y - K[-1, 0]))


RHINO_SKULL = [(-0.5, 0.42, 0.42, -0.7), (-0.2, 0.6, 0.62, -0.95), (0.2, 0.73, 0.62, -1.1), (0.7, 0.81, 0.46, -1.15), (1.2, 0.84, 0.32, -1.15), (1.7, 0.78, 0.27, -1.1), (2.2, 0.71, 0.28, -1.0),
               (2.7, 0.65, 0.26, -0.94), (3.1, 0.64, 0.3, -0.92), (3.5, 0.66, 0.3, -0.95), (3.75, 0.65, 0.2, -0.95), (3.93, 0.6, 0.03, -0.93), (4.07, 0.5, -0.17, -0.9), (4.16, 0.3, -0.34, -0.8)]
RHINO_JAW = [(-0.4, 0.5, -0.3, -1.25), (0.2, 0.62, -0.3, -1.6), (0.8, 0.66, -0.3, -1.68), (1.4, 0.62, -0.3, -1.6), (2.0, 0.57, -0.35, -1.46), (2.6, 0.55, -0.4, -1.32), (3.1, 0.57, -0.4, -1.25), (3.5, 0.58, -0.4, -1.24),
             (3.75, 0.55, -0.4, -1.22), (3.95, 0.48, -0.45, -1.16), (4.05, 0.34, -0.5, -1.06)]


def woolly_rhino_milk(k, rng):
    """A keg on four short legs, in its own shaggy coat. The tap is in the mouth, under the great flat horn."""
    layers(k)
    whole_ = Matrix.Rotation(math.radians(-38), 4, "Z")
    with placed(k, whole_):
        mid, y0, y1 = 1.04, -0.1, 1.06

        def keg(y):
            t = 2 * (y - y0) / (y1 - y0) - 1
            return 0.66 + 0.13 * (1 - t * t)
        n = 14
        for i in range(n):  # the staves
            rings = []
            for j in range(7):
                y = y0 + (y1 - y0) * j / 6
                R = keg(y)
                arc = [TAU * (i + f) / n for f in (0.03, 0.35, 0.65, 0.97)]
                rings.append([(math.cos(a) * R, y, mid + math.sin(a) * R) for a in arc] + [(math.cos(a) * (R - 0.07), y, mid + math.sin(a) * (R - 0.07)) for a in (arc[3], arc[0])])
            k.loft(rings, "w6_stave" if i % 2 else "w6_stave_d")
        T = Matrix.Translation((0, 0, mid)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        k.lathe([(0, y0 + 0.06), (0.6, y0 + 0.06), (0.66, 0.4), (0.6, y1 - 0.07), (0, y1 - 0.07)], 24, "w6_wood_d", M=T)
        for y in (0.42, 0.9):
            R = keg(y)
            k.lathe([(R - 0.02, y - 0.06), (R + 0.03, y - 0.055), (R + 0.03, y + 0.055), (R - 0.02, y + 0.06)], 30, "steel_d", M=T, closed=True)
        k.lathe([(0, 0.6), (0.13, 0.6), (0.12, 0.84), (0.09, 0.88), (0, 0.88)], 16, "cork", at=(0, 0.66, mid + 0.06))

        head = Matrix.Translation((0, 0.0, 1.5)) @ turned(0, 13) @ Matrix.Scale(0.36, 4)
        loc, sc = into(head)

        def face(P):
            m = both(P)
            d = join(0.16, lofted(P, RHINO_SKULL), lofted(P, RHINO_JAW, 2.3))
            d = smin(d, oval_(P, (0, -3.3, 0.24), (0.42, 0.62, 0.2)), 0.15)
            d = smin(d, oval_(P, (0, -2.27, 0.22), (0.33, 0.45, 0.17)), 0.12)
            d = join(0.2, d, oval_(m, (0.68, -1.3, -0.42), (0.24, 0.85, 0.22)), oval_(m, (0.6, -1.95, 0.1), (0.22, 0.42, 0.15)))
            return smin(d, oval_(m, (0.55, -3.66, -0.12), (0.2, 0.42, 0.24)), 0.2)

        def body(P):
            """Shoulders and hump over the front of the keg, and four short legs."""
            d = join(0.2, oval_(P, (0, 0.08, 1.12), (0.78, 0.4, 0.78)), oval_(P, (0, 0.2, 1.68), (0.5, 0.42, 0.4)))
            m = both(P)
            for y in (-0.02, 0.84):
                d = smin(d, cone_(m, (0.4, y, 0.62), (0.42, y - 0.03, 0.14), 0.24, 0.2), 0.1)
            return np.maximum(d, 0.0 - P[:, 2])

        def whole(P):
            return smin(body(P), face(loc(P)) * sc, 0.15)
        coat, dark, skin, pale = col(134, 88, 56), col(78, 52, 38), col(166, 124, 92), col(206, 166, 126)

        def paint(P, N):
            x, y, z = loc(P).T
            c = mix(flat(P, coat), dark, step(0.5, 0.2, P[:, 2]))
            f = mix(flat(P, coat), skin, step(-1.5, -2.6, y))
            f = mix(f, col(96, 72, 58), 0.7 * step(0.0, 0.3, z) * step(-1.2, -2.0, y))
            f = mix(f, pale, step(-0.62, -0.85, z) * step(-2.6, -3.3, y))
            e = np.sqrt((y + 1.85) ** 2 + ((z + 0.12) / 0.8) ** 2)
            f = mix(f, dark, 0.8 * step(0.42, 0.2, e) * (np.abs(x) > 0.4))
            return mix(c, f, step(0.4, 0.05, face(loc(P))))
        sculpt(k, whole, (-1.0, -1.9, -0.06), (1.0, 1.25, 2.3), 0.055, paint, 0.15, lambda P: 0.7 * step(0.3, 0.0, face(loc(P))) * step(-0.8, -1.6, loc(P)[:, 1]))
        with placed(k, head):
            for s in (-1, 1):
                at = touch(face, (s * 1.6, -1.85, -0.1), (-s, 0.0, 0), 0.0)
                out = (normal(face, at) + Vector((s * 0.2, -0.45, 0.1))).normalized()
                eye(k, at + out * 0.0, 0.2, out, "w6_iris")
                lid = [at + out * 0.13 + Vector((s * 0.05, u, v)) for u, v in ((-0.36, 0.04), (-0.2, 0.2), (0.0, 0.26), (0.2, 0.2), (0.36, 0.02))]
                k.tube(curve(lid, 3), [0.03, 0.06, 0.08, 0.09, 0.1, 0.1, 0.1, 0.1, 0.1, 0.09, 0.08, 0.06, 0.03], "w6_fold", 7)
                nose = [touch(face, (s * 1.4, y, z), (-s, 0.15, 0), -0.02) for y, z in ((-3.84, -0.3), (-3.74, -0.2), (-3.6, -0.14))]
                k.tube(curve(nose, 3), [0.03, 0.08, 0.1, 0.1, 0.085, 0.06, 0.02], "z2_eye", 8)
                line(k, [touch(face, (s * 1.4, y, z), (-s, 0, 0), 0.01) for y, z in ((-2.75, -0.8), (-3.05, -0.92), (-3.4, -0.96), (-3.75, -0.92))] + [touch(face, (s * u, -5, -0.9), (0, 1, 0), 0.01) for u in (0.3, 0.02)], 0.05)
                ear = Matrix.Translation((s * 0.62, -0.1, 0.5)) @ Matrix.Rotation(math.radians(s * 34), 4, "Y") @ Matrix.Rotation(math.radians(s * 24), 4, "Z") @ Matrix.Scale(1.0, 4)
                with placed(k, ear):
                    blob(k, (0, 0, 0.45), (0.3, 0.17, 0.55), "w6_ear_r", 14, 10)
                    blob(k, (0, -0.1, 0.45), (0.19, 0.12, 0.42), "w6_ear_rl", 12, 9)
            # the horns: tall blades, thin from side to side
            for base, start, turn, length, deep, thick in (((-3.35, 0.1), 60, 66, 4.5, (0.56, 0.5, 0.45, 0.39, 0.32, 0.23, 0.13, 0.03), (0.34, 0.27, 0.22, 0.19, 0.155, 0.12, 0.08, 0.02)),
                                                           ((-2.27, 0.1), 88, 26, 1.7, (0.38, 0.33, 0.27, 0.2, 0.12, 0.02), (0.25, 0.2, 0.16, 0.12, 0.08, 0.015))):
                y, z, secs, ups, m = base[0], base[1], [], [], len(deep)
                for i in range(m):
                    a = math.radians(start + turn * i / (m - 1))
                    secs.append((0, y, z, thick[i], deep[i], deep[i]))
                    ups.append((0, math.sin(a), math.cos(a)))
                    y, z = y - math.cos(a) * length / (m - 1), z + math.sin(a) * length / (m - 1)
                W3.Hide(k, secs, lambda s, h, a, p, m=m: W3.mix(W3.mix((92, 72, 56), (158, 130, 98), W3.step(0.1, 1.6, s)), (226, 204, 164), W3.step(0.35, 1.0, s / (m - 1))), 3, 12, ups=ups, shape=lambda s, a: 1.0 - 0.0 * s)
            # the tap
            with placed(k, Matrix.Translation((0, -4.05, -0.92)) @ turned(0, -13) @ Matrix.Scale(0.8, 4)):
                k.tube([(0, 0.35, 0), (0, -0.55, 0)], 0.17, "goldy", 12)
                k.tube(curve([(0, -0.5, 0), (0, -0.8, -0.06), (0, -0.92, -0.35), (0, -0.92, -0.62)], 3), [0.17, 0.18, 0.18, 0.18, 0.17, 0.165, 0.165, 0.17, 0.18, 0.19], "goldy", 12)
                k.lathe([(0.12, 0), (0.24, 0.02), (0.24, 0.12), (0.12, 0.14)], 14, "goldy", M=Matrix.Translation((0, -0.22, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"), closed=True)
                k.tube([(0, -0.62, 0.05), (0, -0.62, 0.36)], 0.09, "goldy", 9)
                k.tube([(-0.3, -0.62, 0.38), (0, -0.62, 0.4), (0.3, -0.62, 0.38)], [0.1, 0.09, 0.1], "goldy", 9)
        # milk runs into the pail
        x, y, z = head @ Matrix.Translation((0, -4.05, -0.92)) @ turned(0, -13) @ Matrix.Scale(0.8, 4) @ Vector((0, -0.92, -0.55))
        k.tube([(x, y, z), (x, y, z - 0.1), (x, y, 0.42)], [0.045, 0.04, 0.05], "milk", 9)
        k.lathe([(0, 0), (0.22, 0), (0.235, 0.02), (0.3, 0.4), (0.33, 0.41), (0.33, 0.45), (0.28, 0.45), (0.27, 0.38), (0, 0.38)], 24, "tin", at=(x, y, 0))
        k.lathe([(0, 0.36), (0.285, 0.39), (0.2, 0.425), (0, 0.44)], 20, "milk", at=(x, y, 0))
        # the coat: hump and neck, then the long skirts
        inv = head.inverted()

        def lay(p, d, L, w, key, flow, lift=0.05):
            q = touch(whole, p, d)
            h = inv @ q
            if float(face(np.array(h)[None])[0]) < 0.12 and h.y < -0.75 - 0.5 * abs(h.x) + 0.6 * (h.z < 0):
                return
            tuft(k, q, -Vector(d).normalized(), flow, L * rng.uniform(0.88, 1.14), w, lift, key, 0.28, curl=rng.uniform(-0.07, 0.07))
        keys = ("w6_rug", "w6_rug_l", "w6_rug", "w6_rug_d")
        for row, (y, z, m) in enumerate(((-0.3, 1.45, 11), (-0.14, 1.4, 11), (0.04, 1.3, 11), (0.22, 1.2, 11), (0.4, 1.2, 10))):
            for i in range(m):
                a = math.radians(-24 + 228 * (i + 0.5 * (row % 2)) / (m - 0.5))
                d = Vector((math.cos(a), 0, math.sin(a)))
                lay(Vector((0, y, z)) + d * 1.3, -d, 0.44, 0.15, keys[(i * 3 + row) % 4], Vector((d.x * 0.2, 0.75, -0.75 + 0.3 * d.z)))
        for i in range(13):  # the breast
            a = math.radians(-90 + 150 * ((i % 7) / 6 - 0.5 + 0.08 * (i // 7)))
            d = Vector((math.cos(a), math.sin(a), 0))
            lay(Vector((0, 0.1, 1.12 - 0.28 * (i // 7))) + d * 1.2, -d, 0.44, 0.15, keys[(i * 3) % 4], Vector((0, 0, -1)))
        for s in (-1, 1):
            for row, (z, L, m) in enumerate(((0.62, 0.5, 8), (0.86, 0.58, 8), (1.1, 0.58, 7))):
                for i in range(m):
                    y = -0.12 + 1.16 * (i + 0.5 * (row % 2)) / (m - 0.5)
                    R = math.sqrt(max(keg(y) ** 2 - (z - mid) ** 2, 0.01)) if y > 0.3 else 0.74
                    at = Vector((s * (R + 0.02), y, z))
                    tuft(k, at, (s, 0, 0.1), Vector((s * 0.12, 0.12, -1)), L * rng.uniform(0.88, 1.12), 0.125, 0.05, keys[(i * 3 + row) % 4], 0.3, curl=rng.uniform(-0.07, 0.07))
        # nails
        for s in (-1, 1):
            for y in (-0.05, 0.81):
                for a in (-38, 0, 38):
                    q = math.radians(-90 + a)
                    blob(k, (s * 0.42 + math.cos(q) * 0.19, y + math.sin(q) * 0.19, 0.07), (0.07, 0.05, 0.075), "w6_nail", 9, 6)


EXTRA = {
    "w6_ear_r": sol((98, 64, 42), (138, 94, 62), 2), "w6_ear_rl": sol((170, 126, 96), (204, 160, 126), 2), "w6_fold": sol((104, 74, 54), (134, 98, 72), 2),
    "w6_nail": sol((128, 110, 90), (168, 148, 122), 2),
    "w6_ear": sol((104, 90, 78), (142, 124, 106), 2), "w6_ear_l": sol((206, 190, 172), (234, 222, 206), 2),
}
B.PAINTS.update(EXTRA)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.1, edge_r=0.03) for key in EXTRA})

def yeti_milk(k, rng):
    """A mug the size of a yeti, because it is the yeti. The handles are its own two arms."""
    layers(k)

    def body(P):
        d = join(0.2, oval_(P, (0, 0.05, 0.72), (0.82, 0.74, 0.74)), oval_(P, (0, 0.05, 1.5), (0.74, 0.7, 0.86)))
        d = np.maximum(d, P[:, 2] - 2.0)
        for s in (-1, 1):
            d = smin(d, cone_(P, (s * 0.4, -0.2, 0.13), (s * 0.45, -0.62, 0.1), 0.2, 0.17), 0.08)
        return np.maximum(d, -P[:, 2])

    def plate(P):
        """The bare face: heavy brow, broad flat nose, a wide mouth."""
        m = both(P)
        d = join(0.09, oval_(P, (0, -0.52, 1.36), (0.47, 0.22, 0.44)), oval_(P, (0, -0.62, 1.14), (0.4, 0.21, 0.24)))
        d = smin(d, cone_(m, (0.06, -0.72, 1.62), (0.34, -0.6, 1.6), 0.085, 0.075), 0.06)
        d = smin(d, oval_(P, (0, -0.76, 1.42), (0.09, 0.08, 0.14)), 0.06)
        d = smin(d, oval_(m, (0.11, -0.8, 1.31), (0.125, 0.09, 0.08)), 0.035)
        return d
    arms = [curve([(s * 0.62, 0.05, 1.68), (s * 1.04, -0.02, 1.6), (s * 1.2, -0.08, 1.2), (s * 1.08, -0.14, 0.76), (s * 0.76, -0.24, 0.56)], 4) for s in (-1, 1)]

    def whole(P):
        d = smin(body(P), plate(P), 0.05)
        for a in arms:
            d = smin(d, tube_(P, a, [0.19] * 5 + [0.165] * 6 + [0.15] * 6), 0.07)
        return d
    snow, shade, skin, brow_, pale = col(232, 236, 242), col(178, 194, 216), col(122, 130, 146), col(92, 98, 114), col(158, 164, 176)

    def paint(P, N):
        x, y, z = P.T
        c = mix(flat(P, snow), shade, step(0.9, 0.1, z) * 0.45)
        c = mix(c, skin, step(-0.3, -0.42, y) * step(0.32, 0.22, z))  # the feet
        for a in arms:
            q = np.array(a[-1])
            c = mix(c, skin, step(0.27, 0.2, np.linalg.norm(P - q, axis=1)))
        f = mix(flat(P, skin), brow_, step(1.54, 1.62, z))
        f = mix(f, pale, step(1.24, 1.12, z))
        f = mix(f, brow_, 0.7 * step(0.13, 0.09, np.sqrt((np.abs(x) - 0.2) ** 2 + ((z - 1.49) / 0.8) ** 2)))
        return mix(c, f, step(0.035, 0.0, plate(P)) * step(-0.4, -0.5, y))
    sculpt(k, whole, (-1.5, -1.1, -0.06), (1.5, 0.95, 2.1), 0.05, paint, 0.24, lambda P: 0.75 * step(0.06, 0.0, plate(P)))
    for s in (-1, 1):
        at = touch(plate, (s * 0.2, -1.4, 1.49), (0, 1, 0), 0.0)
        out = Vector((s * 0.12, -1, 0.02)).normalized()
        eye(k, at + out * 0.005, 0.062, out)
        lid = [at + out * 0.045 + Vector((u, 0, v)) for u, v in ((-0.1, 0.03), (-0.05, 0.066), (0, 0.076), (0.05, 0.066), (0.1, 0.03))]
        k.tube(curve(lid, 3), [0.014] + [0.03] * 11 + [0.014], "w6_hide_d", 7)
        blob(k, touch(plate, (s * 0.11, -1.4, 1.285), (0, 1, 0), 0.0), (0.042, 0.02, 0.026), "z2_eye", 10, 7)
        for j in range(3):  # fingers on the hips
            p = Vector((s * 0.72, -0.34, 0.62 - 0.115 * j))
            q = touch(whole, p + Vector((-s * 0.16, -0.6, 0)), (0, 1, 0), 0.0)
            k.tube(curve([p, (p + q) / 2 + Vector((0, -0.05, 0)), q + Vector((0, -0.01, 0))], 3), [0.062, 0.066, 0.066, 0.064, 0.06, 0.054, 0.04], "w6_hide", 8)
        for j in range(3):  # and broad toes
            blob(k, (s * 0.45 + (j - 1) * 0.125, -0.76 + 0.03 * abs(j - 1), 0.085), (0.066, 0.075, 0.08), "w6_hide", 10, 7)
    # the wide smile, and the milk it has had already
    smile = [touch(plate, (x, -1.5, 1.05 + 0.6 * x * x), (0, 1, 0), 0.004) for x in (-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3)]
    line(k, smile, 0.022, "w6_line")
    for s in (-1, 1):
        pts = [touch(plate, (s * x, -1.5, z), (0, 1, 0), 0.0) for x, z in ((0.0, 1.195), (0.12, 1.225), (0.23, 1.21), (0.32, 1.22), (0.37, 1.27))]
        k.tube(curve(pts, 3), [0.052, 0.06, 0.064, 0.066, 0.066, 0.064, 0.06, 0.056, 0.05, 0.044, 0.036, 0.026, 0.012], "w6_milk", 9)
    # the mug's mouth: a wooden rim and the milk, with one drip
    rim = lambda r, z, m=36: [Vector((math.cos(TAU * i / m) * r, 0.05 + math.sin(TAU * i / m) * r * 0.95, z)) for i in range(m)]
    k.tube(rim(0.62, 2.02), 0.085, "w6_ice", 9, closed=True)
    k.lathe([(0, 1.96), (0.6, 1.96), (0.6, 2.05), (0.3, 2.07), (0, 2.07)], 32, "w6_milk", M=Matrix.Translation((0, 0.05, 0)) @ Matrix.Diagonal((1, 0.95, 1, 1)))
    k.tube(curve([(0.36, -0.36, 2.06), (0.42, -0.5, 2.1), (0.45, -0.62, 1.98), (0.46, -0.66, 1.8)], 4), [0.07, 0.075, 0.08, 0.082, 0.08, 0.075, 0.07, 0.068, 0.066, 0.068, 0.075, 0.08, 0.05], "w6_milk", 9)
    # shaggy hair in broad clumps, open round the face
    def lay(p, d, L, w, flow, i):
        q = touch(whole, p, d)
        if float(plate(np.array(q)[None])[0]) < 0.03 or q.z < 0.3:
            return
        tuft(k, q, -Vector(d), flow, L * rng.uniform(0.88, 1.15), w, 0.05, ("w6_snow", "w6_snow", "w6_snow_d")[i % 3], 0.3, curl=rng.uniform(-0.06, 0.06))
    for row, z in enumerate((1.93, 1.7, 1.47, 1.24, 1.0, 0.77, 0.54)):
        for i in range(16):
            a = TAU * (i + 0.5 * (row % 2)) / 16 + 0.1
            d = Vector((math.cos(a), math.sin(a), 0))
            lay(Vector((0, 0.05, z)) + d * 1.02 if abs(d.x) < 0.8 else Vector((d.x * 0.86, 0.05 + d.y * 0.86, z)), -d, 0.36, 0.14, Vector((0, 0, -1)), i + row)
    for s in (-1, 1):
        for i in range(5):  # hair hanging from the arms
            p = arms[(s + 1) // 2][2 + 2 * i]
            for t, d in enumerate((Vector((s, -0.35, 0.2)), Vector((s * 0.3, -1, 0)), Vector((s * 0.5, 0.9, 0)))):
                d.normalize()
                tuft(k, p + d * 0.165, d, Vector((s * 0.25, 0, -1)), 0.33 * rng.uniform(0.9, 1.1), 0.12, 0.05, ("w6_snow", "w6_snow_d", "w6_snow")[(i + t) % 3], 0.3)
        for i in range(6):  # the ruff beside the face
            a = math.radians(70 - 26 * i)
            c = Vector((s * math.cos(a) * 0.5, -0.5, 1.36 + math.sin(a) * 0.48))
            tuft(k, c, Vector((s * math.cos(a) * 0.4, -1, 0)), Vector((s * math.cos(a), 0, math.sin(a) - 0.7)), 0.34 * rng.uniform(0.9, 1.1), 0.13, 0.06, "w6_snow" if i % 3 else "w6_snow_d", 0.3)


def woolly_mammoth_wool(k, rng):
    """The mammoth, wound up into one ball. The tusks are the knitting needles."""
    layers(k)
    c, R = Vector((0.12, 0.3, 1.0)), 0.94
    ball(k, R - 0.05, c, "w6_yarn_d", 28, 18)

    def wind(axis, heights, r, w, key):
        """Broad strands side by side round `axis`."""
        q = Vector(axis).normalized().to_track_quat("Z", "Y").to_matrix()
        for h in heights:
            s = math.sqrt(max(r * r - h * h, 0.01))
            m = max(14, int(30 * s / r))
            k.tube([c + q @ Vector((math.cos(TAU * i / m) * s, math.sin(TAU * i / m) * s, h)) for i in range(m)], w, key, 6, closed=True)
    wind((0.5, 0.2, 1), [-0.66, -0.44, -0.22, 0.0, 0.22, 0.44, 0.66], R - 0.03, 0.125, "w6_yarn")
    wind((1, -0.35, -0.45), [-0.3, -0.1, 0.1, 0.3], R + 0.06, 0.112, "w6_yarn_l")
    head = Matrix.Translation((-0.12, -0.5, 1.62)) @ turned(24, 6) @ Matrix.Scale(1.12, 4)
    loc, sc = into(head)
    trunk = curve([(0, -0.3, -0.12), (0, -0.44, -0.4), (0.02, -0.46, -0.72), (0.06, -0.52, -1.0), (0.13, -0.68, -1.14), (0.2, -0.82, -1.04), (0.2, -0.8, -0.9)], 4)

    def face(H):
        m = both(H)
        d = join(0.1, oval_(H, (0, 0.03, 0.36), (0.3, 0.32, 0.34)), oval_(H, (0, 0.0, 0.02), (0.38, 0.36, 0.34)), oval_(H, (0, -0.2, -0.08), (0.27, 0.24, 0.26)))
        d = smin(d, tube_(H, trunk, np.interp(np.linspace(0, 1, len(trunk)), (0, 0.4, 1), (0.2, 0.15, 0.085))), 0.08)
        d = smin(d, cone_(m, (0.2, -0.2, -0.18), (0.25, -0.37, -0.36), 0.145, 0.15), 0.06)
        d = smin(d, oval_(H, (0, -0.22, -0.34), (0.13, 0.13, 0.14)), 0.05)
        return smin(d, cone_(m, (0.14, -0.3, 0.17), (0.3, -0.2, 0.13), 0.055, 0.05), 0.07)

    def paint(P, N):
        x, y, z = loc(P).T
        f = mix(flat(P, col(152, 94, 58)), col(108, 66, 42), step(0.2, 0.5, z))
        f = mix(f, col(186, 128, 84), step(0.1, 0.0, z) * step(0.18, 0.3, np.abs(x)))
        f = mix(f, col(136, 100, 82), step(-0.3, -0.42, y))
        t = 0.5 + 0.5 * np.cos(z * 26)
        f = mix(f, col(104, 72, 58), 0.5 * step(0.7, 1.0, t) * step(-0.36, -0.46, y) * step(-0.2, -0.4, z))
        return mix(f, col(88, 56, 42), 0.6 * step(0.12, 0.07, np.sqrt((np.abs(x) - 0.27) ** 2 + (z - 0.07) ** 2)))
    sculpt(k, lambda P: face(loc(P)) * sc, (-1.2, -1.7, 0.1), (0.8, 0.3, 2.6), 0.046, paint, 0.42, lambda P: 0.4 * step(-0.35, -0.2, loc(P)[:, 2]))
    with placed(k, head):
        for s in (-1, 1):
            at = touch(face, (s * 0.9, -0.21, 0.07), (-s, 0, 0), 0.0)
            out = (normal(face, at) + Vector((0, -0.5, 0))).normalized()
            eye(k, at + out * 0.004, 0.06, out)
            lid = [at + out * 0.035 + Vector((0, u, v)) for u, v in ((-0.09, 0.015), (-0.05, 0.06), (0, 0.075), (0.05, 0.06), (0.09, 0.015))]
            k.tube(curve(lid, 3), [0.014] + [0.028] * 11 + [0.014], "w6_yarn_d", 7)
            # small round ears
            with placed(k, Matrix.Translation((s * 0.4, 0.05, 0.1)) @ Matrix.Rotation(math.radians(s * 30), 4, "Z") @ Matrix.Rotation(math.radians(s * -14), 4, "Y")):
                blob(k, (s * 0.09, 0, -0.04), (0.17, 0.05, 0.2), "w6_yarn", 14, 9)
                blob(k, (s * 0.09, -0.035, -0.04), (0.11, 0.03, 0.14), "w6_mear", 12, 8)
            # the tusks: down and out, then up and in until they cross in front
            tusk = curve([(s * 0.22, -0.3, -0.26), (s * 0.4, -0.5, -0.58), (s * 0.52, -0.8, -0.74), (s * 0.4, -1.02, -0.5), (s * 0.08, -1.06 - 0.07 * s, -0.12), (s * -0.16, -1.0 - 0.07 * s, 0.14)], 5)
            n = len(tusk) - 1
            k.tube(tusk, [0.1 * (1 - (i / n) ** 2.2) + 0.012 for i in range(n + 1)], "w6_tusk", 10)
        # the cap of hair on the dome
        for i in range(26):
            z = 1 - 0.75 * (i + 0.5) / 26
            q = math.sqrt(1 - z * z)
            d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
            p = touch(face, Vector((0, 0.03, 0.36)) + d * 0.8, -d)
            tuft(k, p, d, Vector((d.x * 0.5, 0.35 if d.y > -0.4 else -0.5, -0.8)), 0.27 * rng.uniform(0.85, 1.15), 0.115, 0.05, ("w6_rug", "w6_rug_d", "w6_rug_l")[i % 3], 0.3, curl=rng.uniform(-0.05, 0.05))
    # the loose end, held by the trunk
    tip = head @ Vector(trunk[-1])
    k.tube(curve([(0.75, -0.3, 0.42), (0.7, -0.75, 0.12), (0.3, -1.0, 0.1), tip + Vector((0.06, -0.02, -0.12)), tip, tip + Vector((-0.12, -0.1, 0.12)), tip + Vector((-0.28, -0.08, 0.02))], 5), 0.055, "w6_yarn_l", 7)


MODELS = {
    "Good_YetiMilk": yeti_milk,
    "Good_WoollyMammothWool": woolly_mammoth_wool,
    "Good_LeaellynasauraEgg": leaellynasaura_egg, "Good_DireWolfFur": dire_wolf_fur, "Good_WoollyRhinoMilk": woolly_rhino_milk}


def bake_object(o, name, size, others):
    F.bake_object(o, name, size, others)
    for extra in ("tint", W3.LAYER):  # only the painting needed them
        if extra in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[extra])


F.MODELS = MODELS  # for its check of the sizes
MODELS = {name: F.fitted(make) for name, make in MODELS.items()}
B.bake_object = bake_object


def main():
    A.MODELS = MODELS
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z6"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z6.glb")
    A.TEXTURE = "animal_items_w2z6_draft" if A.DRAFT else "animal_items_w2z6"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z6.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
