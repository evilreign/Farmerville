"""The milk of the animals in zones 4 to 9: a container of its own for each of them, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_milk.py              # bake, export, check, preview
    python assets/blender/animal_items_milk.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsMilk.glb and its texture assets/textures/animal_items_milk.png. The pack rules,
the shapes and the bake are those of animal_items.py, which holds the milk of zones 1 to 3.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (mathutils comes with it)
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU = math.tau
sol, curve, ring, ball = A.sol, A.curve, A.ring, A.ball

PAINTS = {
    "ink": sol((34, 28, 34), (52, 44, 50)),
    "ivory": sol((236, 220, 184), (255, 246, 222)),
    "leaf": sol((62, 132, 58), (112, 182, 78), 3),
    "leaf_d": sol((44, 102, 50), (74, 140, 62), 3),
    "bark": sol((104, 70, 46), (146, 104, 68), 4),
    # sloth
    "coco": sol((104, 66, 40), (146, 98, 60), 5),
    "sloth": sol((158, 132, 98), (196, 170, 130), 4),
    "sloth_face": sol((232, 212, 172), (250, 236, 204), 2),
    "sloth_mask": sol((92, 64, 46), (118, 84, 60), 3),
    "moss": sol((112, 154, 62), (160, 198, 92), 4),
    # hippo
    "hippo": sol((168, 122, 146), (202, 154, 174), 1.8),
    "hippo_l": sol((236, 160, 172), (252, 192, 198), 1.8),
    "hippo_d": sol((116, 76, 100), (140, 96, 120)),
    # jaguar
    "jaguar": sol((228, 150, 52), (252, 194, 92), 1.8),
    "jaguar_d": sol((184, 102, 36), (208, 126, 48)),
    # armadillo
    "plate": sol((176, 122, 88), (216, 162, 122), 3),
    "plate_l": sol((214, 164, 124), (242, 200, 160), 3),
    "plate_d": sol((124, 82, 62), (150, 104, 78), 3),
    # meerkat
    "sand": sol((222, 170, 98), (248, 208, 138), 3),
    "sand_d": sol((176, 122, 68), (206, 152, 92), 3),
    "meerkat": sol((206, 158, 104), (236, 194, 140), 3),
    "meerkat_l": sol((244, 222, 186), (255, 240, 212), 3),
    "meerkat_d": sol((76, 52, 42), (100, 72, 56)),
    # gazelle
    "gazelle": sol((206, 132, 68), (236, 170, 100), 1.8),
    "gazelle_w": sol((248, 236, 212), (255, 248, 232), 1.8),
    "gazelle_d": sol((78, 46, 34), (104, 66, 46), 2),
    # rhino
    "iron": sol((146, 152, 164), (182, 188, 198), 1.8),
    "iron_d": sol((74, 78, 92), (100, 106, 120), 2),
    "iron_l": sol((172, 178, 188), (206, 212, 220), 2),
    "horn": sol((206, 186, 152), (244, 228, 196), 2),
    # elephant
    "stave": sol((162, 102, 54), (200, 138, 80), 4),
    "stave_l": sol((186, 124, 70), (222, 162, 100), 4),
    "elephant": sol((122, 138, 166), (160, 176, 202), 1.8),
    "elephant_l": sol((222, 164, 170), (244, 194, 196), 1.8),
    "elephant_d": sol((90, 104, 132), (114, 128, 156)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def smooth(prof, per=4):
    """A rounder outline through the (r, z) points of a lathe."""
    return [(max(0.0, p.x), p.z) for p in curve([(r, 0, z) for r, z in prof], per)]


def reach(prof, z):
    """How far out the outline is at height z."""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return prof[-1][0] if z > prof[-1][1] else prof[0][0]


def on(prof, a, z, lift=0.0):
    """The point on a lathe at `a` degrees (-90 is the front) and height z."""
    r = reach(prof, z) + lift
    return Vector((math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r, z))


def patch(k, prof, a, z, outline, key, lift=0.02):
    """A flat shape laid round a lathe. The outline is in studs (across, up) from the middle."""
    r = max(reach(prof, z), 0.2)

    def row(f, up):
        return [on(prof, a + math.degrees(u * f / r), z + v * f, up) for u, v in outline]
    k.loft([row(0.3, lift), row(0.65, lift), row(0.93, lift), row(1.0, lift * 0.4), row(1.0, -0.05)], key)


def oval(w, h, n=16, wob=0.0, turn=0.0):
    out = []
    for i in range(n):
        t = TAU * i / n
        q = 1 + wob * math.sin(2 * t + turn) + wob * 0.7 * math.sin(3 * t + turn * 2)
        out.append((math.cos(t) * w * q, math.sin(t) * h * q))
    return out


def blob(k, at, size, key, sides=14, rows=8, rot=None):
    """A ball stretched to `size` (half its width, depth and height)."""
    M = Matrix.Translation(at) @ (rot.to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1))
    return ball(k, 1.0, None, key, sides, rows, M=M)


def eye(k, at, r, out=(0, -1, 0)):
    """A dark, shiny eye looking along `out`."""
    at, out = Vector(at), Vector(out).normalized()
    ball(k, r, at, "ink", 12, 8)
    ball(k, r * 0.34, at + out * r * 0.82 + Vector((-r * 0.3, 0, r * 0.42)), "label", 7, 5)


def run(k, pts, r, drop=1.35):
    """Milk that has run down, ending in a drop."""
    pts = curve(pts, 4)
    n = len(pts) - 1
    k.tube(pts, [r * (1.1 - 0.3 * math.sin(math.pi * i / n)) for i in range(n + 1)], "milk", 8)
    ball(k, r * drop, pts[-1], "milk", 10, 7)


def plate(k, outline, M, thick, key, round_=0.86):
    """A flat, soft-edged shape: `outline` in the local x-z plane, thickness along y."""
    c = Vector((sum(u for u, _ in outline) / len(outline), 0, sum(v for _, v in outline) / len(outline)))

    def row(f, y):
        return [M @ (c + (Vector((u, 0, v)) - c) * f + Vector((0, y, 0))) for u, v in outline]
    k.loft([row(round_, -thick), row(1, -thick * 0.45), row(1, thick * 0.45), row(round_, thick)], key)


def leaf(k, base, tip, width, key, bow=0.2):
    """A pointed leaf with a raised rib, bent downwards."""
    base, tip = Vector(base), Vector(tip)
    d = (tip - base)
    side = d.cross(Vector((0, 0, 1)))
    side = (side if side.length > 0.05 else Vector((1, 0, 0))).normalized()
    up = side.cross(d).normalized()
    secs = []
    for i in range(8):
        t = i / 7
        p = base + d * t + up * bow * math.sin(math.pi * t)
        w = width * max(0.05, math.sin(math.pi * min(1, t * 0.93 + 0.05)) ** 0.8)
        secs.append([p + side * w, p + up * 0.05, p - side * w, p - up * 0.03])
    k.loft(secs, key)


# ---------------------------------------------------------------------------
# Zone 4 to 6: the jungle
# ---------------------------------------------------------------------------

def sloth_milk(k, rng):
    """A coconut that hangs from a branch by two long arms, in no hurry."""
    shell = smooth([(0, 0), (0.42, 0.05), (0.78, 0.4), (0.86, 0.82), (0.74, 1.24)])
    k.lathe(shell + [(0.62, 1.26), (0.56, 1.1), (0, 1.1)], 26, "coco")
    k.lathe([(0.6, 1.18), (0.735, 1.2), (0.75, 1.27), (0.7, 1.32), (0.6, 1.3)], 26, "ivory", closed=True)
    k.lathe([(0, 1.12), (0.63, 1.16), (0.62, 1.22), (0.3, 1.27), (0, 1.28)], 22, "milk")
    # its sleepy face
    patch(k, shell, -90, 0.7, oval(0.56, 0.42, 22), "sloth_face", 0.04)
    for s in (-1, 1):
        c, q = math.cos(s * 0.42), math.sin(s * 0.42)
        patch(k, shell, -90 + s * 19, 0.74, [(u * c + v * q, -u * q + v * c) for u, v in oval(0.21, 0.115, 14)], "sloth_mask", 0.07)
        lid = [on(shell, -90 + s * (12 + 11 * t), 0.765 - 0.045 * math.sin(math.pi * t), 0.075) for t in (0, 0.25, 0.5, 0.75, 1)]
        k.tube(lid, 0.024, "ivory", 5)
    blob(k, on(shell, -90, 0.63, 0.06), (0.12, 0.08, 0.08), "ink", 12, 7)
    k.tube([on(shell, -90 + 17 * t, 0.46 + 0.07 * t * t, 0.045) for t in (-1, -0.6, -0.2, 0.2, 0.6, 1)], 0.024, "ink", 5)
    # the branch
    limb = curve([(-1.3, 0.02, 2.3), (-0.6, 0, 2.42), (0.1, 0, 2.36), (0.75, 0, 2.44), (1.28, 0.02, 2.58)], 4)
    k.tube(limb, [0.13, 0.15] + [0.14] * (len(limb) - 4) + [0.12, 0.1], "bark", 9)
    k.tube([(0.98, 0, 2.5), (1.12, -0.05, 2.74), (1.1, -0.06, 2.9)], [0.07, 0.055, 0.045], "bark", 6)
    leaf(k, (1.1, -0.06, 2.86), (0.62, -0.2, 3.02), 0.17, "leaf")
    leaf(k, (1.24, 0, 2.56), (1.42, -0.12, 2.05), 0.17, "leaf_d")
    leaf(k, (-1.24, 0, 2.32), (-1.42, -0.1, 1.84), 0.16, "leaf")
    blob(k, (0.05, -0.02, 2.49), (0.32, 0.13, 0.07), "moss", 12, 6)
    for s in (-1, 1):
        x = s * 0.66
        arm = curve([(s * 0.7, 0.02, 0.86), (s * 0.95, 0, 1.24), (s * 0.86, 0, 1.8), (x, 0.02, 2.26)], 4)
        k.tube(arm, [0.13, 0.17, 0.19, 0.2, 0.2, 0.19, 0.18, 0.175, 0.17, 0.17, 0.17, 0.17, 0.15], "sloth", 10)
        for t, r in ((3, 0.2), (6, 0.19), (9, 0.18)):  # shaggy cuffs
            p, d = arm[t], (arm[t + 1] - arm[t]).normalized()
            for i in range(7):
                a = TAU * i / 7 + t
                out = d.to_track_quat("Z", "Y") @ Vector((math.cos(a), math.sin(a), 0))
                A.lock(k, p + out * r * 0.55 + d * 0.12, p + out * (r + 0.09) - d * 0.2, "moss" if (i + t) % 4 == 0 else "sloth", 0.075, out * 0.04, 4, 5)
        for j in (-1, 0, 1):  # three claws over the branch
            c = x + j * 0.13
            top = 2.4 if s < 0 else 2.44
            k.tube(curve([(x + j * 0.09, 0.08, 2.2), (c, 0.2, top), (c, 0.02, top + 0.19), (c, -0.18, top + 0.06), (c, -0.19, top - 0.17)], 3),
                   [0.06, 0.065, 0.065, 0.065, 0.065, 0.065, 0.06, 0.06, 0.055, 0.05, 0.04, 0.03, 0.012], "ivory", 7)
    run(k, [(-0.42, -0.42, 1.27), (-0.53, -0.53, 1.28), (-0.6, -0.58, 1.08), (-0.61, -0.6, 0.9)], 0.085)


def hippo_milk(k, rng):
    """A big-bellied jug with a big mouth."""
    body = smooth([(0, 0), (0.78, 0), (0.98, 0.18), (1.06, 0.7), (0.95, 1.25), (0.74, 1.62), (0.7, 1.84), (0.82, 2.08)])
    k.lathe(body + [(0.86, 2.12), (0.84, 2.17), (0.76, 2.17), (0.66, 2.02), (0, 2.0)], 30, "hippo")
    k.lathe([(0, 2.02), (0.7, 2.02), (0.72, 2.08), (0.35, 2.13), (0, 2.14)], 24, "milk")
    handle = curve([(0.7, 0.06, 1.9), (1.16, 0.06, 1.98), (1.5, 0.06, 1.62), (1.4, 0.06, 1.05), (0.92, 0.06, 0.72)], 5)
    k.tube(handle, [0.15] * 3 + [0.14] * (len(handle) - 6) + [0.15] * 3, "hippo", 10)
    # the muzzle
    blob(k, (0, -0.92, 0.66), (0.8, 0.46, 0.4), "hippo_l", 24, 14)
    for s in (-1, 1):
        blob(k, (s * 0.4, -1.03, 0.84), (0.34, 0.36, 0.3), "hippo_l", 16, 10)
        blob(k, (s * 0.35, -1.3, 1.0), (0.1, 0.07, 0.085), "hippo_d", 10, 7)
        blob(k, (s * 0.38, -1.31, 0.4), (0.105, 0.075, 0.14), "ivory", 10, 7)
        blob(k, (s * 0.38, -0.78, 1.42), (0.21, 0.2, 0.2), "hippo", 14, 9)
        eye(k, (s * 0.39, -0.91, 1.44), 0.125)
        rot = Matrix.Rotation(s * 0.5, 3, "Y")
        blob(k, (s * 0.8, -0.3, 2.2), (0.17, 0.11, 0.23), "hippo", 12, 8, rot)
        blob(k, (s * 0.8, -0.38, 2.21), (0.1, 0.06, 0.15), "hippo_l", 10, 7, rot)
    grin = [Vector((x, -0.92 - 0.47 * math.sqrt(max(0, 1 - (x / 0.86) ** 2)), 0.53 + 0.16 * (x / 0.7) ** 2)) for x in [i * 0.14 for i in range(-5, 6)]]
    k.tube(grin, 0.03, "hippo_d", 6)
    run(k, [(-0.1, -0.62, 2.13), (-0.12, -0.83, 2.2), (-0.12, -0.84, 1.98), (-0.12, -0.76, 1.78), (-0.12, -0.84, 1.5)], 0.12)


def jaguar_milk(k, rng):
    """A calabash with a jaguar's rosettes, corked and tied with leather and a fang."""
    prof = smooth([(0, 0), (0.5, 0.03), (0.9, 0.42), (0.96, 0.82), (0.72, 1.3), (0.42, 1.62), (0.37, 1.84), (0.39, 2.06), (0.35, 2.3), (0.25, 2.52), (0.22, 2.68)], 5)
    k.lathe(prof, 28, "jaguar")
    k.lathe([(0.18, 2.62), (0.29, 2.64), (0.3, 2.74), (0.18, 2.76)], 18, "ivory", closed=True)
    k.lathe([(0.17, 2.6), (0.2, 2.78), (0.25, 2.98), (0.22, 3.02), (0, 3.03)], 14, "cork")

    def rosette(a, z, w):
        patch(k, prof, a, z, oval(w * 0.62, w * 0.62, 10, 0.08, a), "jaguar_d", 0.012)
        r, n, start = reach(prof, z), 3, rng.uniform(0, TAU)
        for i in range(n):
            arc = [start + TAU * (i + f) / n for f in (0.06, 0.2, 0.36, 0.52, 0.68, 0.8)]
            half = [w * q for q in (0.16, 0.3, 0.33, 0.33, 0.3, 0.16)]
            secs = []
            for t, h in zip(arc, half):  # a flat stroke that follows the gourd
                def at(q, up, t=t):
                    return on(prof, a + math.degrees(math.cos(t) * q / r), z + math.sin(t) * q, up)
                secs.append([at(w - h, -0.04), at(w - h * 0.8, 0.02), at(w, 0.028), at(w + h * 0.8, 0.02), at(w + h, -0.04)])
            k.loft(secs, "ink")
    for z, count, w, off in ((0.42, 7, 0.17, 0), (0.9, 7, 0.19, 26), (1.29, 5, 0.12, 8)):
        for i in range(count):
            rosette(-90 + off + 360 * i / count + rng.uniform(-4, 4), z + rng.uniform(-0.03, 0.03), w)
    for i in range(18):
        a, z = -70 + 137.5 * i, 1.92 + 0.5 * i / 17
        patch(k, prof, a, z, oval(0.07, 0.055, 9, 0.12, i), "ink", 0.02)
    for z in (1.63, 1.74):
        k.tube(ring(0.42, (0, 0, z), 20), 0.06, "leather", 7, closed=True)
    # jungle leaves tucked under the cord
    leaf(k, (-0.32, -0.12, 1.7), (-1.08, -0.42, 1.36), 0.27, "leaf", 0.2)
    leaf(k, (-0.34, 0.1, 1.72), (-1.02, 0.15, 1.92), 0.22, "leaf_d", 0.14)
    for s in (-1, 1):
        k.tube([(s * 0.05, -0.44, 1.68), (s * 0.04, -0.62, 1.42)], 0.032, "leather", 5)
    fang = curve([(0, -0.68, 1.46), (0.02, -0.86, 1.18), (-0.06, -0.96, 0.84)], 5)
    k.tube(fang, [0.1, 0.13, 0.135, 0.13, 0.12, 0.11, 0.095, 0.08, 0.06, 0.035, 0.01], "ivory", 10)
    ball(k, 0.12, (0, -0.65, 1.46), "leather", 10, 7)
    for v in k.bm.verts:  # it grew with a crook in its neck
        if v.co.z > 1.75:
            v.co.x += 0.3 * ((v.co.z - 1.75) / 1.25) ** 1.7


# ---------------------------------------------------------------------------
# Zone 7 to 9: the savannah
# ---------------------------------------------------------------------------

def armadillo_milk(k, rng):
    """A flask on its side in a coat of overlapping plates, with the neck for a head."""
    lay = Matrix.Translation((0.12, 0, 0.92)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")  # the axis: +z runs to -x, the head

    def girth(t):  # t runs from the tail (0) to the neck (1)
        return 0.78 * math.sin(math.pi * (0.1 + 0.77 * t)) ** 0.62

    def x(t):
        return -1.0 + 1.95 * t
    k.lathe([(0, x(0) - 0.02)] + [(girth(t / 14) * 0.95, x(t / 14)) for t in range(15)] + [(0, x(1) + 0.02)], 26, "plate_d", M=lay)
    cuts = [0.0, 0.28, 0.35, 0.42, 0.49, 0.56, 0.63, 0.7, 1.0]
    for i in range(8):  # hip shield, six bands, shoulder shield: each laps over the one in front
        t0, t1 = cuts[i], cuts[i + 1]
        big = i in (0, 7)
        rows = [t0 + (t1 - t0) * j / (7 if big else 2) for j in range(8 if big else 3)]
        if i == 7:
            outer = [(girth(t) * 1.1, x(t)) for t in rows]
        else:
            outer = [(girth(t) * (1.02 + 0.075 * (t - t0) / (t1 - t0) if not big else 1.1), x(t)) for t in rows]
        inner = [(girth(t) * 0.92, x(t)) for t in reversed(rows)]
        k.lathe(outer + inner, 26, "plate_l" if i % 2 else "plate", closed=True, M=lay)
    for _, ts in ((0, (0.07, 0.15, 0.23)), (7, (0.76, 0.84, 0.92))):  # studs on the two shields
        for j, t in enumerate(ts):
            n = 14
            for i in range(n):
                a = TAU * (i + 0.5 * (j % 2)) / n
                if math.cos(a) < -0.55:  # none underneath
                    continue
                r = girth(t) * 1.1
                p = lay @ Vector((math.cos(a) * r, math.sin(a) * r, x(t)))
                out = Vector((0, p.y, p.z - 0.92)).normalized()
                blob(k, p, (0.085, 0.085, 0.03), "plate_l", 8, 4, out.to_track_quat("Z", "X").to_matrix())
    for sx in (-0.5, 0.6):
        for sy in (-0.4, 0.4):
            blob(k, (sx, sy, 0.15), (0.2, 0.2, 0.17), "plate_d", 12, 7)
            for j in (-1, 0, 1):
                blob(k, (sx - 0.14, sy + j * 0.1, 0.07), (0.1, 0.045, 0.06), "ivory", 7, 5)
    # the neck, its cork and a pair of ears
    blob(k, (-0.7, 0, 0.94), (0.24, 0.6, 0.58), "plate_l", 18, 10)
    neck = Matrix.Translation((-0.76, 0, 1.12)) @ Matrix.Rotation(math.radians(-42), 4, "Y")
    k.lathe([(0.44, -0.1), (0.4, 0.1), (0.31, 0.34), (0.25, 0.78)], 20, "milk", M=neck)
    k.lathe([(0.2, 0.72), (0.31, 0.74), (0.32, 0.85), (0.2, 0.87)], 20, "glass", closed=True, M=neck)
    k.lathe([(0.17, 0.75), (0.18, 0.88), (0.21, 1.02), (0.17, 1.06), (0, 1.07)], 16, "cork", M=neck)
    k.lathe([(0.3, 0.13), (0.42, 0.14), (0.42, 0.26), (0.28, 0.27)], 20, "leather", closed=True, M=neck)
    for s in (-1, 1):
        rot = Matrix.Rotation(-s * 0.4, 3, "X") @ Matrix.Rotation(0.15, 3, "Y")
        blob(k, (-0.72, s * 0.3, 1.82), (0.09, 0.16, 0.36), "plate", 12, 8, rot)
        blob(k, (-0.775, s * 0.3, 1.82), (0.06, 0.1, 0.26), "hippo_l", 10, 7, rot)
        eye(k, neck @ Vector((0.1, s * 0.27, 0.46)), 0.07, (-0.3, s, 0.2))
    # the tail
    tail = curve([(0.98, 0, 0.82), (1.28, 0, 0.62), (1.52, -0.08, 0.74), (1.6, -0.12, 1.05)], 5)
    n = len(tail) - 1
    k.tube(tail, [(0.23 - 0.18 * i / n) * (1.14 if i % 2 else 0.92) for i in range(n + 1)], "plate", 10)


def meerkat_milk(k, rng):
    """A slim little vial that stands up out of its burrow and keeps watch."""
    k.lathe(smooth([(0, 0), (0.92, 0), (0.98, 0.1), (0.72, 0.36), (0.52, 0.48), (0.4, 0.42)], 3) + [(0.38, 0.2), (0, 0.2)], 22, "sand")
    for a, q, r in ((-125, 0.86, 0.16), (-100, 0.95, 0.1), (-38, 0.86, 0.18), (20, 0.9, 0.12), (75, 0.86, 0.16), (150, 0.88, 0.14)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        blob(k, (c * q, s * q, r * 0.6), (r * 1.15, r, r * 0.8), "sand_d", 9, 6)
    k.lathe(smooth([(0, 0.2), (0.3, 0.24), (0.43, 0.46), (0.44, 1.0), (0.42, 1.44), (0.3, 1.64), (0.28, 1.72)], 3), 22, "milk")
    k.lathe([(0.25, 1.62), (0.36, 1.64), (0.37, 1.75), (0.25, 1.77)], 20, "glass", closed=True)
    k.lathe([(0.2, 1.7), (0.24, 1.82), (0.26, 1.95), (0, 1.96)], 14, "cork")
    # two paws held in front
    for s in (-1, 1):
        arm = curve([(s * 0.42, -0.08, 1.4), (s * 0.5, -0.28, 1.16), (s * 0.3, -0.48, 1.0), (s * 0.13, -0.53, 0.98)], 4)
        k.tube(arm, [0.09] * 4 + [0.085] * 6 + [0.08, 0.08, 0.08], "meerkat", 8)
        blob(k, (s * 0.4, -0.07, 1.42), (0.13, 0.13, 0.13), "meerkat", 10, 7)
        blob(k, (s * 0.12, -0.54, 0.97), (0.11, 0.09, 0.1), "meerkat_d", 10, 7)
    # the stopper: its head
    head = (0, 0, 2.2)
    blob(k, head, (0.43, 0.4, 0.38), "meerkat", 20, 12)
    blob(k, (0, -0.35, 2.09), (0.21, 0.26, 0.16), "meerkat_l", 14, 9)
    blob(k, (0, -0.6, 2.14), (0.085, 0.065, 0.065), "ink", 10, 7)
    for s in (-1, 1):
        rot = Matrix.Rotation(s * 0.45, 3, "Y")
        blob(k, (s * 0.2, -0.29, 2.27), (0.145, 0.115, 0.17), "meerkat_d", 14, 9, rot)
        eye(k, (s * 0.2, -0.375, 2.28), 0.075)
        blob(k, (s * 0.43, 0.02, 2.3), (0.1, 0.1, 0.16), "meerkat_d", 12, 8)


def gazelle_milk(k, rng):
    """A slender ewer on one foot, with a gazelle's lyre horns for handles."""
    prof = smooth([(0.24, 0.3), (0.52, 0.52), (0.72, 0.98), (0.64, 1.42), (0.34, 1.78), (0.24, 2.0), (0.3, 2.2), (0.42, 2.32)], 5)
    k.lathe(smooth([(0, 0), (0.5, 0), (0.53, 0.1), (0.36, 0.2), (0.25, 0.32)], 3) + [(0.28, 0.4), (0, 0.44)], 24, "gazelle_d")
    k.lathe(prof + [(0.44, 2.38), (0.36, 2.39), (0.26, 2.26), (0, 2.24)], 26, "gazelle")
    k.lathe([(0, 2.26), (0.31, 2.26), (0.34, 2.33), (0.15, 2.37), (0, 2.38)], 18, "milk")

    def band(z0, z1, key, lift, wave=0.0):  # its pale belly, and the dark stripe above it
        n, rows = 26, []
        for f, up in ((0, -0.04), (0, lift), (0.33, lift), (0.67, lift), (1, lift), (1, -0.04)):
            rows.append([on(prof, 360 * i / n, z0(i / n) + (z1(i / n) - z0(i / n)) * f, up) for i in range(n)])
        rows.append(rows[0])
        k.loft(rows, key, caps=False)

    def dip(t):
        return 0.09 * math.sin(TAU * t * 2 + 0.6)
    band(lambda t: 0.36, lambda t: 0.95 + dip(t), "gazelle_w", 0.022)
    band(lambda t: 0.93 + dip(t), lambda t: 1.13 + dip(t), "gazelle_d", 0.034)
    k.lathe([(0.2, 1.93), (0.31, 1.95), (0.31, 2.03), (0.2, 2.05)], 20, "goldy", closed=True)
    for s in (-1, 1):
        horn = curve([(s * 0.46, 0, 1.52), (s * 0.78, 0, 1.72), (s * 1.0, 0.02, 2.12), (s * 0.84, 0.06, 2.56), (s * 0.72, 0.04, 2.84), (s * 0.84, -0.02, 3.1)], 7)
        n = len(horn) - 1
        k.tube(horn, [max(0.02, 0.14 * (1 - 0.35 * i / n) * (1.13 if i % 2 else 0.88)) if i < n * 0.72 else 0.1 * (1 - i / n) / 0.28 + 0.012 for i in range(n + 1)], "gazelle_d", 10)
        ear = Matrix.Rotation(s * 1.15, 3, "Y")
        blob(k, (s * 0.52, -0.16, 1.92), (0.13, 0.06, 0.31), "gazelle", 12, 9, ear)
        blob(k, (s * 0.52, -0.2, 1.92), (0.075, 0.045, 0.22), "gazelle_w", 10, 8, ear)
    run(k, [(0.05, -0.28, 2.36), (0.06, -0.43, 2.4), (0.06, -0.42, 2.24), (0.06, -0.33, 2.06)], 0.075)


def rhino_milk(k, rng):
    """A riveted iron churn that has been knocked about, with a rhino's horns on the lid."""
    wall = [(0.86, 0.02 + 1.5 * i / 14) for i in range(15)]
    vs = k.lathe([(0, 0), (0.8, 0)] + wall + [(0.8, 1.64), (0.66, 1.8), (0.64, 1.94)], 40, "iron")
    for a, z, w, deep in ((-134, 0.86, 0.4, 0.34), (-36, 0.62, 0.38, 0.32), (70, 0.8, 0.4, 0.3), (165, 0.7, 0.36, 0.26)):
        c = Vector((math.cos(math.radians(a)) * 0.86, math.sin(math.radians(a)) * 0.86, z))
        for v in vs:
            f = math.exp(-((v.co - c).length / w) ** 2 * 1.6)
            if f > 0.02 and v.co.z > 0.01:
                v.co.x -= math.cos(math.radians(a)) * deep * f
                v.co.y -= math.sin(math.radians(a)) * deep * f
    for z in (0.0, 1.4):
        k.lathe([(0.78, z), (0.94, z + 0.02), (0.94, z + 0.2), (0.78, z + 0.22)], 32, "iron_d", closed=True)
        for i in range(14):
            a = TAU * (i + 0.5) / 14
            ball(k, 0.055, (math.cos(a) * 0.945, math.sin(a) * 0.945, z + 0.11), "iron_l", 7, 5)
    # a patch over the worst of it
    flat = [(0.86, z / 10) for z in range(20)]
    patch(k, flat, -86, 0.8, [(-0.29, -0.27), (-0.1, -0.29), (0.1, -0.28), (0.3, -0.25), (0.31, 0), (0.28, 0.27), (0.1, 0.29), (-0.1, 0.27), (-0.31, 0.28), (-0.29, 0)], "iron_l", 0.045)
    for u in (-0.21, 0.21):
        for v in (-0.19, 0.19):
            ball(k, 0.05, on(flat, -86 + math.degrees(u / 0.86), 0.8 + v, 0.045), "iron_d", 7, 5)
    for s in (-1, 1):
        ear = curve([(s * 0.9, 0, 1.32), (s * 1.2, 0, 1.3), (s * 1.27, 0, 1.02), (s * 1.16, 0, 0.78), (s * 0.84, 0, 0.76)], 4)
        k.tube(ear, 0.085, "iron_d", 8)
    # the lid
    k.lathe([(0, 1.86), (0.78, 1.86), (0.82, 1.92), (0.8, 2.02), (0.6, 2.14), (0.3, 2.2), (0, 2.21)], 30, "iron_d")
    big = curve([(-0.26, -0.05, 2.08), (-0.46, -0.06, 2.4), (-0.52, -0.06, 2.75), (-0.38, -0.05, 3.1)], 5)
    k.tube(big, [0.29, 0.27, 0.25, 0.235, 0.215, 0.195, 0.175, 0.155, 0.13, 0.11, 0.09, 0.07, 0.05, 0.035, 0.02, 0.008], "horn", 14)
    small = curve([(0.32, -0.05, 2.08), (0.25, -0.05, 2.32), (0.3, -0.05, 2.6)], 5)
    k.tube(small, [0.2, 0.185, 0.17, 0.15, 0.135, 0.115, 0.095, 0.075, 0.05, 0.03, 0.008], "horn", 12)
    for x, r in ((-0.26, 0.31), (0.32, 0.22)):
        k.tube(ring(r, (x, -0.05, 2.17), 16), 0.05, "iron_l", 6, closed=True)
    run(k, [(0.3, -0.58, 1.86), (0.34, -0.74, 1.82), (0.36, -0.8, 1.66), (0.38, -0.9, 1.44)], 0.09)


def elephant_milk(k, rng):
    """A barrel for a whole village, with an elephant's ears for handles and its trunk for a tap."""
    def girth(z):
        return 0.76 + 0.15 * math.sin(math.pi * z / 2.3)
    n = 16
    for i in range(n):
        a0, a1 = TAU * (i + 0.03) / n, TAU * (i + 0.97) / n
        secs = []
        for j in range(8):
            z = 2.3 * j / 7
            r = girth(z)
            secs.append([(math.cos(a) * q, math.sin(a) * q, z) for a, q in ((a0, r - 0.02), ((a0 + a1) / 2, r + 0.015), (a1, r - 0.02), (a1, r - 0.14), (a0, r - 0.14))])
        k.loft(secs, "stave" if i % 2 else "stave_l")
    k.lathe([(0, 0.05), (0.72, 0.05), (0.8, 1.1), (0.68, 2.12), (0, 2.14)], 24, "stave")
    for z in (0.16, 1.86):
        k.lathe([(girth(z) - 0.05, z), (girth(z) + 0.055, z), (girth(z + 0.17) + 0.055, z + 0.17), (girth(z) - 0.05, z + 0.17)], 32, "iron_d", closed=True)
    k.lathe([(0, 2.1), (0.7, 2.1), (0.72, 2.2), (0.4, 2.25), (0, 2.26)], 22, "milk")
    run(k, [(-0.4, -0.4, 2.22), (-0.55, -0.57, 2.36), (-0.6, -0.62, 2.1), (-0.63, -0.66, 1.72)], 0.115)
    run(k, [(0.48, -0.35, 2.22), (0.64, -0.48, 2.35), (0.68, -0.52, 2.14), (0.7, -0.54, 1.98)], 0.095)
    side = [(0.0, 0.42), (0.2, 0.62), (0.48, 0.66), (0.7, 0.46), (0.76, 0.12), (0.68, -0.24), (0.5, -0.56), (0.3, -0.72), (0.16, -0.5), (0.04, -0.28)]
    outline = [(p.x, p.z) for p in curve([(u, 0, v) for u, v in side], 3)]
    for s in (-1, 1):
        M = Matrix.Translation((s * 0.74, -0.18, 1.28)) @ Matrix.Rotation(s * math.radians(14), 4, "Z") @ Matrix.Diagonal((s, 1, 1, 1))
        plate(k, outline, M, 0.09, "elephant")
        plate(k, [(0.1 + u * 0.72, v * 0.72) for u, v in outline], M @ Matrix.Translation((0.02, -0.075, 0)), 0.045, "elephant_l")
        eye(k, (s * 0.36, -0.84, 1.5), 0.105)
        tusk = curve([(s * 0.3, -0.84, 1.08), (s * 0.38, -1.12, 0.84), (s * 0.4, -1.36, 0.88)], 4)
        k.tube(tusk, [0.1, 0.1, 0.095, 0.09, 0.08, 0.07, 0.055, 0.035, 0.012], "ivory", 9)
    blob(k, (0, -0.8, 1.3), (0.34, 0.2, 0.32), "elephant", 18, 11)
    trunk = curve([(0, -0.88, 1.34), (0, -1.14, 1.05), (-0.02, -1.18, 0.62), (0.08, -1.24, 0.28), (0.34, -1.34, 0.2), (0.52, -1.38, 0.44)], 6)
    n = len(trunk) - 1
    k.tube(trunk, [(0.25 - 0.115 * i / n) * (1.06 if i % 2 else 0.95) for i in range(n + 1)], "elephant", 12)
    k.lathe([(0, -0.02), (0.1, -0.02), (0.115, 0.03), (0, 0.06)], 12, "milk", M=Matrix.Translation(trunk[-1]) @ (trunk[-1] - trunk[-2]).to_track_quat("Z", "Y").to_matrix().to_4x4())


# To the size of the other goods, and the meerkat's the smallest of them.
SIZE = {sloth_milk: 0.84, hippo_milk: 0.96, jaguar_milk: 0.94, armadillo_milk: 0.82, meerkat_milk: 0.85, gazelle_milk: 0.94, rhino_milk: 0.95, elephant_milk: 0.93}


def sized(make):
    def made(k, rng):
        make(k, rng)
        for v in k.bm.verts:
            v.co *= SIZE[make]
    return made


MODELS = {
    "Good_SlothMilk": sloth_milk, "Good_HippoMilk": hippo_milk, "Good_JaguarMilk": jaguar_milk, "Good_ArmadilloMilk": armadillo_milk,
    "Good_MeerkatMilk": meerkat_milk, "Good_GazelleMilk": gazelle_milk, "Good_RhinoMilk": rhino_milk, "Good_ElephantMilk": elephant_milk,
}
MODELS = {name: sized(make) for name, make in MODELS.items()}


def main():
    A.MODELS = MODELS
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsMilk.glb")
    A.TEXTURE = "animal_items_milk_draft" if A.DRAFT else "animal_items_milk"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_milk.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
