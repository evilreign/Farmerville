"""What the five dinosaurs of World 2's zone 3 give, all in ONE file: two eggs, a scale, a shed skin and a spike.
Each is held, hugged or worn by the little dinosaur itself.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z3.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z3.py --draft      # small quick bake into /tmp/goods_w2z3
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z3.glb and assets/textures/animal_items_w2z3.png. The shapes, the export and
the pack rules are those of animal_items.py. The hides are drawn on the vertices (`hide`, `tint`), in the first
colour of each dinosaur's own script, so a dark back goes over softly into a pale belly.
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
sol, curve, ball, ring, blob = A.sol, A.curve, A.ball, A.ring, A.blob
LAYER = "z3_paint"
srgb = SA.srgb


def k_drawn(N):
    """The colours drawn on the vertices, with a little brushwork."""
    a = N.new("ShaderNodeAttribute")
    a.attribute_name = LAYER
    col, n = a.outputs["Color"], N.vnoise(N.obj, 1.6, 2.0)
    return N.mix(n, N.mul(col, 0.9), N.lighten(col, 0.07))


def k_bands(N, c0, c1, bands):
    """A few broad, soft bands round an egg, each (height, half its width). Its vertices carry their own place instead of a colour."""
    a = N.new("ShaderNodeAttribute")
    a.attribute_name = LAYER
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(a.outputs["Vector"], sp.inputs[0])
    z = N.math("ADD", sp.outputs[2], N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 1.8, 0.0), 0.5), 0.3))
    near = 9.0
    for at, half in bands:
        near = N.math("MINIMUM", near, N.math("DIVIDE", N.math("ABSOLUTE", N.math("SUBTRACT", z, at)), half))
    base = B.k_solid(N, tuple(v * 0.95 for v in c0), c0, 1.5)
    return N.mix(N.maprange(near, 0.8, 1.15, 1.0, 0.0), base, srgb(c1))


B.KINDS.update(z3_drawn=k_drawn, z3_bands=k_bands)
PAINTS = {
    "z3_hide": ("z3_drawn", {}),
    "z3_ink": sol((26, 21, 24), (38, 31, 34)),
    "z3_line": sol((58, 38, 30), (72, 48, 38)),
    "z3_shine": sol((255, 255, 255), (255, 255, 255)),
    "z3_amber": sol((204, 130, 42), (232, 162, 62)),
    "z3_claw": sol((62, 48, 40), (86, 68, 56)),
    "z3_compyegg": sol((226, 214, 186), (252, 244, 222), 1.5),
    "z3_plateoegg": ("z3_bands", dict(c0=(250, 236, 200), c1=(196, 184, 126), bands=[(0.52, 0.15), (1.12, 0.12)])),
    "z3_gold": sol((226, 164, 46), (255, 220, 112)),
    "z3_wood": sol((126, 78, 44), (172, 114, 68), 1.8),
    "z3_wood_d": sol((98, 60, 36), (136, 88, 52), 1.8),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.2, edge_r=0.03) for key in PAINTS})
for key in ("z3_line", "z3_ink", "z3_shine", "z3_amber"):
    B.FINISH[key] = dict(ao_amt=0.0, edge_amt=0.0)
B.FINISH["z3_claw"] = dict(ao_dist=0.35, ao_amt=0.4, edge_amt=0.0)
B.FINISH["z3_hide"] = dict(ao_dist=0.35, ao_amt=0.5, edge_amt=0.12, edge_r=0.03)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def step(lo, hi, x):
    t = min(max((x - lo) / (hi - lo), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def bump(x, at, half):
    """1 at `at`, 0 from `half` away."""
    return 1 - step(0.0, half, abs(x - at))


def draw(k, v, rgb):
    layer = k.bm.verts.layers.float_color.get(LAYER) or k.bm.verts.layers.float_color.new(LAYER)
    v[layer] = SA.srgb(rgb)


def ready(k):
    """The colour layer has to be there before the first shape: adding it later would lose the vertices held."""
    if not k.bm.verts.layers.float_color.get(LAYER):
        k.bm.verts.layers.float_color.new(LAYER)


def tint(k, verts, colour):
    for v in verts:
        draw(k, v, colour(v.co) if callable(colour) else colour)
    return verts


def pose(at, yaw, pitch=0.0, roll=0.0, size=1.0):
    """A frame whose +x looks along `yaw` degrees (-90 is the front), `pitch` up, with z for its top."""
    return Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-pitch), 4, "Y") \
        @ Matrix.Rotation(math.radians(roll), 4, "X") @ Matrix.Scale(size, 4)


class Hide:
    """A smooth skin over sections (x, y, z, half width, height above, depth below), each with an `up` of its own if
    given. `colour(s, h, a, p)`: s counts the sections, h is 1 along the back and -1 along the belly, a the angle."""

    def __init__(self, k, secs, colour, per=4, sides=16, ups=None, M=None, ends=(True, True), shape=None, key="z3_hide"):
        ready(k)
        self.M = M or Matrix.Identity(4)
        secs = [tuple(s) if len(s) == 6 else (*s, s[3], s[3]) for s in secs]
        n = len(secs)
        ups = ups or [(0, 0, 1)] * n
        rows = [[*s, *u] for s, u in zip(secs, ups)]
        self.rows, self.per = [], per
        for i in range(n - 1):
            a, b, c, d = rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, n - 1)]
            for j in range(per):
                t = j / per
                self.rows.append([0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                                  for p, q, r, s in zip(a, b, c, d)])
        self.rows.append(rows[-1])
        self.shape = shape
        rings, marks = [], []
        last = len(self.rows) - 1
        for i in range(last + 1):
            rings.append([self._point(i, TAU * j / sides, 1.0, 0.0) for j in range(sides)])
            marks.append(i / per)
        for end, i, sign in ((0, 0, -1), (1, last, 1)):  # round the ends off
            if ends[end]:
                r = self.rows[i]
                reach = (abs(r[3]) + abs(r[4]) + abs(r[5])) / 3 * 0.85
                extra = [[self._point(i, TAU * j / sides, math.cos(q), sign * math.sin(q) * reach) for j in range(sides)] for q in (0.5, 0.95, 1.32)]
                rings, marks = (list(reversed(extra)) + rings, [0.0] * 3 + marks) if end == 0 else (rings + extra, marks + [last / per] * 3)
        verts = k.loft(rings, key)
        for i, v in enumerate(verts):
            a = TAU * (i % sides) / sides
            draw(k, v, colour(marks[i // sides], math.sin(a), a, v.co) if callable(colour) else colour)

    def _frame(self, i):
        i = min(max(i, 0), len(self.rows) - 1)
        lo, hi = self.rows[max(i - 1, 0)], self.rows[min(i + 1, len(self.rows) - 1)]
        d = (Vector(hi[:3]) - Vector(lo[:3])).normalized()
        u = Vector(self.rows[i][6:])
        u = (u - d * u.dot(d)).normalized()
        return d, u, u.cross(d)

    def _point(self, i, a, f, along):
        r = self.rows[i]
        d, u, side = self._frame(i)
        c, s = math.cos(a), math.sin(a)
        if self.shape:
            f *= self.shape(i / self.per, a)
        return self.M @ (Vector(r[:3]) + d * along + side * c * r[3] * f + u * s * (r[4] if s > 0 else r[5]) * f)

    def at(self, s, deg, lift=0.0):
        """The point on the skin at section s and `deg` round (90 the back, 0 its left side, 180 its right), and which way is out."""
        i = min(max(s * self.per, 0), len(self.rows) - 1.001)
        a, j, t = math.radians(deg), int(i), i - int(i)
        p = self._point(j, a, 1, 0).lerp(self._point(j + 1, a, 1, 0), t)
        q = self._point(j, a + 0.05, 1, 0) - self._point(j, a - 0.05, 1, 0)
        w = self._point(j + 1, a, 1, 0) - self._point(j, a, 1, 0)
        out = q.cross(w).normalized()
        mid = self.M @ Vector(self.rows[j][:3])
        out = out if out.dot(p - mid) > 0 else -out
        return p + out * lift, out


def eye(k, at, out, r, iris="z3_amber", up=(0, 0, 1), lid=None):
    """A bright eye: a wide dark pupil in a coloured ring, one highlight, and a lid over it."""
    at, out = Vector(at), Vector(out).normalized()
    up = (Vector(up) - out * Vector(up).dot(out)).normalized()
    side = up.cross(out)
    R = Matrix((side, up, out)).transposed().to_4x4()

    def disc(c, q, deep, key, sides, rows):
        ball(k, 1.0, None, key, sides, rows, M=Matrix.Translation(c) @ R @ Matrix.Diagonal((q, q, deep, 1)))
    disc(at, r, r * 0.42, iris, 18, 8)
    disc(at + out * r * 0.09, r * 0.82, r * 0.42, "z3_ink", 16, 8)
    spot = side * (r * 0.24 if side.x < 0 else -r * 0.24)
    disc(at + out * r * 0.42 + up * r * 0.3 + spot, r * 0.25, r * 0.12, "z3_shine", 10, 5)
    if lid:
        pts = [at + out * r * 0.02 + side * math.cos(q) * r * 0.97 + up * math.sin(q) * r * 0.97 for q in [math.radians(18 + 144 * i / 8) for i in range(9)]]
        tint(k, tube(k, pts, [r * v for v in (0.05, 0.12, 0.18, 0.21, 0.22, 0.21, 0.18, 0.12, 0.05)], 6), lid)


def tube(k, pts, radius, sides=8, key="z3_hide"):
    ready(k)
    k.bm.verts.index_update()
    n = len(k.bm.verts)
    k.tube(pts, radius, key, sides)
    k.bm.verts.ensure_lookup_table()
    return k.bm.verts[n:]


def line(k, hide, s0, s1, deg, key="z3_line", r=0.014, lift=0.004, n=12):
    """A mouth: a thin line on the skin from s0 to s1. `deg(t)` is its height round the head."""
    k.tube([hide.at(s0 + (s1 - s0) * i / n, deg(i / n), lift)[0] for i in range(n + 1)], [r * 0.4] + [r] * (n - 1) + [r * 0.7], key, 5)


def mouth(k, hide, s0, s1, low, key="z3_line", r=0.014, dip=0.0):
    for right in (0, 1):
        line(k, hide, s0, s1, lambda t: (180 - (low + dip * math.sin(math.pi * t))) if right else low + dip * math.sin(math.pi * t), key, r)


def nostrils(k, hide, s, deg, r, key="z3_ink"):
    for a in (deg, 180 - deg):
        p, out = hide.at(s, a)
        d = (hide.at(s + 0.2, a)[0] - hide.at(s - 0.2, a)[0]).normalized()
        R = Matrix((d, out.cross(d), out)).transposed().to_4x4()
        ball(k, 1.0, None, key, 8, 5, M=Matrix.Translation(p) @ R @ Matrix.Diagonal((r * 1.4, r * 0.8, r * 0.4, 1)))


def toe(k, at, yaw, L, r, colour, claw=True):
    """One toe lying on the ground, with a blunt claw."""
    M = pose((at[0], at[1], 0), yaw)
    Hide(k, [(0, 0, r * 1.15, r * 1.05), (L * 0.55, 0, r, r), (L * 0.85, 0, r * 0.92, r * 0.85)], colour, 2, 8, M=M)
    if claw:
        k.tube([M @ Vector(p) for p in ((L * 0.8, 0, r * 0.95), (L * 1.1, 0, r * 0.9), (L * 1.3, 0, r * 0.3))], [r * 0.62, r * 0.5, r * 0.12], "z3_claw", 7)


def belly_to_back(c, lo=-0.55, hi=0.55):
    """Pale below, the hide on the flank, dark along the back."""
    return lambda h: mix(mix(c["belly"], c["hide"], step(lo - 0.25, lo + 0.25, h)), c["back"], step(hi - 0.35, hi + 0.45, h))


def nape(s, h):
    """The back of the skull takes the colour of the neck's back, so no pale edge shows where they meet."""
    return h + 0.9 * (1 - step(0.0, 0.9, s))


COMPY = dict(hide=(176, 104, 58), back=(112, 62, 38), belly=(240, 216, 174), mask=(92, 48, 32), lid=(140, 84, 52))
PROTO = dict(hide=(210, 188, 154), back=(172, 142, 106), belly=(240, 228, 200), mark=(104, 68, 46), frill=(228, 208, 170), beak=(66, 55, 50), lid=(166, 134, 100))
GALLI = dict(hide=(232, 212, 168), back=(168, 134, 92), belly=(255, 246, 220), beak=(98, 84, 80), inside_l=(236, 206, 172), lid=(120, 92, 64))
PLATEO = dict(hide=(146, 148, 78), back=(84, 92, 50), belly=(238, 226, 176), lid=(104, 106, 60))
KENTRO = dict(hide=(152, 158, 106), back=(118, 126, 82), belly=(222, 216, 170), mark=(62, 72, 52), beak=(58, 55, 54), plate=(238, 222, 184), lid=(108, 114, 76))


# ---------------------------------------------------------------------------
# The five
# ---------------------------------------------------------------------------

def compsognathus_egg(k, rng):
    """An egg cup that has made off with the egg, and with the spoon."""
    c = COMPY
    ready(k)
    shade = belly_to_back(c)
    A.egg(k, 1.34, "z3_compyegg", Matrix.Translation((0.08, 0, 0.84)) @ Matrix.Rotation(math.radians(5), 4, "Y"), 24, 16)
    bowl = curve([(0, 0, 0), (0.3, 0, 0.03), (0.5, 0, 0.2), (0.57, 0, 0.42), (0.57, 0, 0.56)], 3)
    prof = [(max(0, p.x), p.z) for p in bowl] + [(0.55, 0.61), (0.5, 0.62), (0.46, 0.57), (0.42, 0.4), (0, 0.3)]
    vs = k.lathe(prof, 28, "z3_hide", M=Matrix.Translation((0.08, 0, 0.6)) @ Matrix.Diagonal((1.1, 0.94, 1, 1)))
    tint(k, vs, lambda p: mix(mix(c["belly"], c["hide"], step(0.68, 0.86, p.z)), c["back"], step(0.95, 1.13, p.z) * 0.5) if p.z < 1.165 else c["belly"])
    # neck and head
    neck = [(-0.3, -0.02, 0.86, 0.27, 0.26, 0.26), (-0.62, -0.05, 1.02, 0.2, 0.2, 0.2), (-0.86, -0.06, 1.36, 0.145, 0.145, 0.15), (-0.9, -0.06, 1.74, 0.13, 0.13, 0.13), (-0.8, -0.04, 2.06, 0.14, 0.14, 0.14)]
    Hide(k, neck, lambda s, h, a, p: shade(h), 4, 14, ups=[(0.2, 0, 1), (0.6, 0, 0.8), (1, 0, 0.2), (1, 0.2, 0), (0.8, 0.6, 0.2)])
    M = pose((-0.78, -0.02, 2.12), -108, -8, 0, 1.0)
    head = Hide(k, [(-0.02, 0, 0.0, 0.13, 0.13, 0.13), (0.14, 0, 0.02, 0.185, 0.175, 0.16), (0.34, 0, 0.0, 0.185, 0.165, 0.15), (0.54, 0, -0.04, 0.13, 0.1, 0.11),
                    (0.72, 0, -0.075, 0.095, 0.075, 0.085), (0.86, 0, -0.095, 0.07, 0.056, 0.06)],
                lambda s, h, a, p: mix(shade(nape(s, h)), c["mask"], 0.75 * step(0.35, 0.8, h)), 4, 16, M=M)
    mouth(k, head, 2.0, 5.0, -16)
    nostrils(k, head, 4.7, 38, 0.02)
    for a in (22, 158):
        p, out = head.at(1.9, a)
        eye(k, p - out * 0.035, out + M.to_3x3() @ Vector((0.55, 0, 0)), 0.105, lid=c["lid"])
    # the tail, ringed towards its tip
    tail = [(0.45, 0.02, 0.95, 0.27), (0.75, 0.05, 1.0, 0.16), (1.02, 0.08, 1.14, 0.1), (1.24, 0.1, 1.4, 0.065), (1.3, 0.1, 1.72, 0.045), (1.2, 0.1, 2.0, 0.028)]
    Hide(k, tail, lambda s, h, a, p: mix(shade(h), c["belly"] if int(s * 1.6) % 2 else c["mask"], step(2.3, 2.6, s)), 6, 12, ups=[(0, 0, 1)] * 2 + [(-0.6, 0, 1), (-1, 0, 0.3), (-1, 0, 0), (-1, 0, -0.3)])
    # running legs
    for pts, y, foot in (([(-0.02, 0.84, 0.22), (-0.34, 0.62, 0.165), (-0.4, 0.42, 0.085), (-0.28, 0.24, 0.06), (-0.42, 0.07, 0.055)], -0.32, (-0.42, 180)),
                         ([(0.22, 0.8, 0.2), (0.22, 0.56, 0.15), (0.42, 0.44, 0.085), (0.68, 0.34, 0.06), (0.66, 0.1, 0.055)], 0.24, (0.68, 180))):
        Hide(k, [(x, y, z, r) for x, z, r in pts], lambda s, h, a, p: mix(c["hide"], c["back"], step(1.2, 3.0, s)), 6, 16, ups=[(1, 0, 0.3)] * 5)
        for d in (-32, 0, 32):
            toe(k, (foot[0], y), foot[1] + d, 0.25 if d else 0.31, 0.048, c["back"])
    # arms: one carries the spoon
    for y, pts in ((-1, [(-0.5, -0.24, 1.0, 0.09), (-0.6, -0.42, 0.86, 0.062), (-0.86, -0.5, 0.94, 0.05)]), (1, [(-0.5, 0.2, 1.0, 0.09), (-0.68, 0.34, 0.86, 0.062), (-0.86, 0.34, 0.98, 0.045)])):
        Hide(k, pts, c["hide"], 4, 10)
    for j in (-1, 0, 1):
        k.tube([(-0.86, 0.34 + 0.02 * j, 0.99), (-0.95, 0.34 + 0.05 * j, 1.03), (-1.0, 0.34 + 0.06 * j, 1.0)], [0.03, 0.024, 0.008], "z3_claw", 6)
    spoon = [Vector((-0.8, -0.53, 0.5)), Vector((-0.89, -0.55, 0.94)), Vector((-1.04, -0.6, 1.3))]
    k.tube(curve(spoon, 4), [0.045, 0.04, 0.036, 0.034, 0.032, 0.032, 0.034, 0.038, 0.045], "z3_gold", 8)
    R = (spoon[2] - spoon[1]).to_track_quat("Z", "Y").to_matrix().to_4x4()
    M = Matrix.Translation(spoon[2] + (spoon[2] - spoon[1]).normalized() * 0.19) @ R
    ball(k, 1.0, None, "z3_gold", 16, 10, M=M @ Matrix.Diagonal((0.165, 0.06, 0.225, 1)))
    for i in range(3):
        blob(k, Vector((-0.9 + 0.017 * i, -0.6, 0.86 + 0.075 * i)), (0.06, 0.035, 0.034), "z3_claw", 8, 5)


def protoceratops_scale(k, rng):
    """The scale is the shield, and the shield-headed one stands behind it."""
    c = PROTO
    ready(k)
    shade = belly_to_back(c)
    Hide(k, [(0.72, 0.9, 0.13, 0.05), (0.46, 0.98, 0.22, 0.16), (0.14, 0.76, 0.44, 0.38, 0.36, 0.36), (0, 0.36, 0.66, 0.56, 0.5, 0.56), (0, 0.04, 0.96, 0.46, 0.4, 0.46), (0, -0.12, 1.36, 0.34, 0.3, 0.34)],
         lambda s, h, a, p: mix(shade(h), c["mark"], 0.6 * step(0.0, 0.7, h) * max(bump(s, q, 0.34) for q in (0.9, 1.9, 2.9))), 4, 18,
         ups=[(0, 0, 1)] * 3 + [(0, 0.4, 1), (0, 1, 0.5), (0, 1, 0.2)])
    for s in (-1, 1):  # haunches and feet
        Hide(k, [(s * 0.4, 0.42, 0.42, 0.3), (s * 0.54, 0.2, 0.2, 0.2), (s * 0.56, 0.0, 0.12, 0.13)], c["hide"], 4, 14)
        for d in (-26, 0, 26):
            toe(k, (s * 0.56, -0.02), -90 + s * 10 + d, 0.2, 0.06, c["hide"])
    M = pose((0, -0.12, 1.6), -90, -20, 0, 1.12)
    head = Hide(k, [(-0.05, 0, 0.02, 0.3, 0.26, 0.28), (0.2, 0, 0.0, 0.34, 0.25, 0.26), (0.42, 0, -0.02, 0.28, 0.22, 0.22), (0.6, 0, -0.05, 0.21, 0.2, 0.18), (0.76, 0, -0.12, 0.16, 0.19, 0.14), (0.87, 0, -0.24, 0.085, 0.13, 0.09)],
                lambda s, h, a, p: mix(mix(c["belly"], c["hide"], step(-0.7, 0.1, nape(s, h))), c["beak"], step(3.1, 3.4, s - 0.25 * h)), 5, 18, M=M)
    mouth(k, head, 1.7, 4.6, -22, dip=8)
    nostrils(k, head, 2.95, 32, 0.028)
    for s in (-1, 1):  # the cheeks end in a blunt point
        Hide(k, [(0.32, s * 0.18, -0.1, 0.15), (0.2, s * 0.32, -0.19, 0.1), (0.08, s * 0.42, -0.28, 0.04)], c["hide"], 4, 12, M=M)
        p, out = head.at(1.8, 26 if s > 0 else 154)
        eye(k, p - out * 0.035, out + M.to_3x3() @ Vector((0.6, 0, 0)), 0.115, lid=c["lid"])
    # the frill: a broad smooth fan that sweeps up and back from the brow
    side = [(0.0, -0.34), (0.26, -0.32), (0.52, -0.16), (0.8, 0.12), (1.0, 0.44), (0.98, 0.74), (0.7, 0.92), (0.34, 0.95), (0, 0.92)]
    half = [(p.x, p.z) for p in curve([(u, 0, v) for u, v in side], 3)]
    outline = half + [(-u, v) for u, v in reversed(half[1:-1])]
    F = Matrix.Translation((0, -0.12, 1.61)) @ Matrix.Rotation(math.radians(-24), 4, "X") @ Matrix.Scale(0.94, 4)

    def row(f, y):  # hollow like a dish, and swelling into the skull at the foot
        return [F @ Vector((u * f, y + 0.12 * f * f * abs(u) ** 1.5 - 0.16 * math.exp(-((u * f / 0.34) ** 2 + ((v * f) / 0.42) ** 2)), v * f + 0.02)) for u, v in outline]
    fs = [(0.06, -0.02), (0.18, -0.02), (0.3, -0.025), (0.42, -0.03), (0.52, -0.035), (0.62, -0.035), (0.72, -0.035), (0.8, -0.035), (0.88, -0.035), (0.95, -0.02), (0.985, 0.0), (1.0, 0.035), (0.97, 0.075), (0.88, 0.1), (0.5, 0.15), (0.1, 0.2)]
    vs = k.loft([row(f, y) for f, y in fs], "z3_hide")
    for i, v in enumerate(vs):
        f, y = fs[i // len(outline)]
        up = outline[i % len(outline)][1]
        q = mix(c["hide"], c["frill"], step(0.2, 0.5, f))
        if y < 0.02:
            q = mix(q, c["mark"], max(1.0 * bump(f, 0.82, 0.15) * step(-0.1, 0.3, up), 0.6 * bump(f, 0.52, 0.14) * step(0.4, 0.85, up)))
        elif y > 0.06:
            q = c["hide"]
        draw(k, v, q)
    scale_shield(k, Matrix.Translation((0, -0.92, 0.02)) @ Matrix.Rotation(math.radians(-8), 4, "X"))
    for s in (-1, 1):
        Hide(k, [(s * 0.36, -0.14, 0.98, 0.2), (s * 0.7, -0.4, 0.84, 0.165), (s * 0.84, -0.8, 0.84, 0.13)], c["hide"], 3, 12)
        for j in (-1, 0, 1):  # toes over the edge
            tint(k, blob(k, (s * 0.8, -0.97, 0.84 + j * 0.118), (0.13, 0.075, 0.064), "z3_hide", 10, 6), c["hide"])
            blob(k, (s * 0.69, -1.0, 0.84 + j * 0.112), (0.065, 0.05, 0.042), "z3_claw", 8, 5)


def scale_shield(k, M):
    """A smooth domed scale. It grew downwards from a root under the chin, and shows it in three broad bands."""
    side = [(0, 0), (0.18, 0.07), (0.5, 0.32), (0.78, 0.68), (0.9, 1.02), (0.78, 1.26), (0.42, 1.33), (0, 1.34)]
    half = [(p.x, p.z) for p in curve([(u, 0, v) for u, v in side], 4)]
    outline = half + [(-u, v) for u, v in reversed(half[1:-1])]
    root, dark, sand, pale = 1.25, (186, 112, 50), (236, 174, 88), (255, 212, 134)

    def row(f, y, about=root):
        return [(u * f, y, about + (v - about) * f) for u, v in outline]
    rows = [row(0.5, 0.07, 0.7), row(0.96, 0.06, 0.7), row(1.0, 0.02), row(1.0, -0.04), row(0.99, -0.075)]
    cols = [(156, 96, 48)] * 3 + [(196, 128, 62), (222, 156, 80)]
    for f in (0.96, 0.9, 0.82, 0.765, 0.74, 0.715, 0.66, 0.58, 0.525, 0.5, 0.475, 0.42, 0.32, 0.18, 0.04):
        rows.append([(u, -0.09 - 0.21 * max(0.0, 1 - (u / 0.9) ** 2 - ((v - 0.76) / 0.76) ** 2), v) for u, _, v in row(f, 0)])
        line = max(bump(f, 0.74, 0.05), bump(f, 0.5, 0.05))
        cols.append(mix(mix(sand, pale, max(bump(f, 0.88, 0.12), bump(f, 0.63, 0.12), 0.7 * bump(f, 0.4, 0.12))), dark, 0.62 * line))
        rows[-1] = [(x, y + 0.018 * line, z) for x, y, z in rows[-1]]
    vs = k.loft([[M @ Vector(p) for p in r] for r in rows], "z3_hide")
    for i, v in enumerate(vs):
        draw(k, v, cols[i // len(outline)])


def gallimimus_skin(k, rng):
    """Shed whole, like a snake's, and hung over a wooden rail: the empty hide, its tail, its legs and its face."""
    c = GALLI
    ready(k)
    top, bar = 2.12, 0.085
    k.tube([(-1.2, 0.04, top - 0.02), (-0.4, 0, top), (0.4, 0, top - 0.01), (1.2, 0.03, top + 0.01)], bar, "z3_wood", 10)
    for x in (-1.0, 1.0):  # crossed legs, so that it stands by itself
        for s in (-1, 1):
            k.tube([(x, s * 0.5, 0), (x + 0.01, s * 0.2, 1.3), (x, -s * 0.09, top + 0.26)], [0.085, 0.08, 0.07], "z3_wood", 9)
        k.tube([(x, -0.33, 0.72), (x, 0.33, 0.72)], 0.055, "z3_wood_d", 8)
        k.tube(ring(0.145, (x, 0, top - 0.02), 14, Matrix.Rotation(math.pi / 2, 3, "Y")), 0.04, "leather", 6, closed=True)

    def band(x):
        """Broad dark bands across the back, which run on over the neck and the tail."""
        return 0.75 * step(0.35, 0.85, 0.5 + 0.5 * math.cos((x - 0.3) * TAU / 0.42))

    mid, half = 0.28, 0.56
    rows, cols = 30, 26

    def sheet(u, v, side):
        """u: -1 to 1 across the rail; v: 0 the front hem, 1 the back hem."""
        front, back = 1.3 - 0.14 * math.cos(2.2 * u) + 0.05 * math.sin(5 * u + 1), 1.05 + 0.08 * math.sin(4 * u)
        R, arc = bar + 0.05, math.pi * (bar + 0.05)
        q = v * (front + arc + back) - front
        x = mid + u * half * (1 + 0.1 * min(1, abs(q - arc / 2) / 1.2))
        if q < 0:
            y, z, n, low = -R - 0.1 * (-q) ** 0.8, top + q, Vector((0, -1, 0.05)), -q / front
        elif q < arc:
            w = q / arc * math.pi
            y, z, n, low = -R * math.cos(w), top + R * math.sin(w), Vector((0, -math.cos(w), math.sin(w))), 0
        else:
            y, z, n, low = R + 0.1 * (q - arc) ** 0.8, top - (q - arc), Vector((0, 1, 0.05)), (q - arc) / back
        fold = 0.075 * min(1, low * 1.6) * math.sin(u * 6.4 + 0.7 + 0.6 * low)
        return Vector((x, y, z)) + n * (fold + side * 0.028), low
    rings, col = [], []
    for i in range(rows + 1):
        r = []
        for side, us in ((1, range(cols + 1)), (-1, range(cols, -1, -1))):
            for j in us:
                u = 2 * j / cols - 1
                p, low = sheet(u, i / rows, side)
                r.append(p)
                edge = max(step(0.86, 1.0, low), step(0.9, 1.0, abs(u)))
                col.append(mix(mix(c["hide"], c["back"], band(p.x) * (1 - 0.55 * low)), c["belly"], 0.85 * edge) if side > 0 else c["inside_l"])
        rings.append(r)
    for v, q in zip(k.loft(rings, "z3_hide"), col):
        draw(k, v, q)

    def limb(x, z, L, yaw):
        """An empty leg hanging from the hem, flat, with its three toes."""
        y = -0.29
        pts = [(x, y + 0.1, z + 0.42, 0.24), (x, y + 0.03, z + 0.16, 0.23), (x + 0.01, y, z - 0.04, 0.15), (x + yaw * 0.05, y, z - L * 0.55, 0.085), (x + yaw * 0.07, y - 0.03, z - L, 0.09)]
        Hide(k, [(a, b, d, w, 0.04, 0.04) for a, b, d, w in pts], lambda s, h, a, p: mix(c["hide"], c["back"], 0.5 * step(2.2, 4, s)), 3, 14, ups=[(0, -1, 0)] * 5)
        for t in (-1, 0, 1):
            e = Vector((x + yaw * 0.07, y - 0.03, z - L))
            d = Vector((t * 0.5 + yaw * 0.1, -0.12, -1)).normalized()
            Hide(k, [(*(e + d * f), w, 0.042, 0.042) for f, w in ((-0.03, 0.05), (0.13, 0.055), (0.24, 0.045))], c["back"], 2, 8, ups=[(0, -1, 0)] * 3)
            k.tube([e + d * 0.24, e + d * 0.33, e + d * 0.39], [0.034, 0.024, 0.006], "z3_claw", 7)
    limb(0.02, 0.92, 0.36, -1)
    limb(0.56, 0.92, 0.36, 1)
    tail = [(0.72, 0, 2.11, 0.12, 0.12), (0.82, -0.01, 2.13, 0.155, 0.155), (0.93, -0.09, 2.13, 0.145, 0.15), (1.02, -0.2, 2.02, 0.1, 0.13), (1.07, -0.25, 1.65, 0.075, 0.1), (1.05, -0.28, 1.25, 0.05, 0.07), (1.12, -0.32, 0.92, 0.02, 0.03)]
    Hide(k, [(x, y, z, w, h, h) for x, y, z, w, h in tail], lambda s, h, a, p: mix(c["hide"], c["back"], 0.75 * step(0.3, 0.8, 0.5 + 0.5 * math.cos(s * 4.6))), 5, 14,
         ups=[(0, 0, 1), (0, -0.3, 1), (0.4, -0.6, 0.7), (0.8, -0.6, 0.3), (0.8, -0.6, 0), (0.8, -0.6, 0), (0.8, -0.6, 0)])
    # the neck comes over the rail and lets the head hang
    neck = [(-0.14, 0, 2.11, 0.12, 0.12), (-0.26, 0, 2.15, 0.165, 0.165), (-0.38, -0.05, 2.23, 0.165, 0.175), (-0.48, -0.2, 2.28, 0.15, 0.17), (-0.52, -0.37, 2.2, 0.145, 0.165), (-0.54, -0.48, 1.94, 0.15, 0.17), (-0.54, -0.5, 1.7, 0.17, 0.18)]
    crease = lambda s, a: 1 + 0.045 * math.sin(s * 9) * step(0.3, 1, s) * (1 - step(5, 6, s))
    Hide(k, [(x, y, z, w, h, h) for x, y, z, w, h in neck], lambda s, h, a, p: mix(mix(mix(c["belly"], c["hide"], step(-0.7, 0.0, h)), c["back"], 0.75 * step(0.3, 0.8, 0.5 + 0.5 * math.cos(s * 3.6)) * step(-0.3, 0.3, h) * (1 - step(5, 5.8, s))), c["back"], 0.5 * step(0.3, 0.9, h)), 5, 16,
         ups=[(0, 0, 1), (0, 0, 1), (0, -0.2, 1), (-0.5, -0.5, 0.8), (-0.5, -0.9, 0.3), (-0.5, -0.9, 0), (-0.5, -0.9, 0.1)], shape=crease)
    M = pose((-0.53, -0.44, 1.64), -128, -8, 0, 1.15)
    head = Hide(k, [(-0.06, 0, 0, 0.17, 0.18, 0.18), (0.12, 0, 0.03, 0.22, 0.22, 0.2), (0.34, 0, 0.02, 0.22, 0.2, 0.19), (0.56, 0, -0.03, 0.165, 0.135, 0.145), (0.78, 0, -0.07, 0.14, 0.1, 0.11), (0.98, 0, -0.1, 0.125, 0.08, 0.085)],
                lambda s, h, a, p: mix(mix(mix(c["belly"], c["hide"], step(-0.7, 0.0, h)), c["back"], 0.7 * step(0.3, 0.9, h)), c["beak"], step(2.8, 3.5, s)), 4, 20, M=M)
    mouth(k, head, 1.75, 5.0, -8, dip=-16)
    nostrils(k, head, 3.9, 38, 0.026, "z3_line")
    for a in (22, 158):
        p, out = head.at(1.8, a)
        eye(k, p - out * 0.035, out + M.to_3x3() @ Vector((0.5, 0, 0)), 0.115, lid=c["lid"])


def plateosaurus_egg(k, rng):
    """All neck and tail, and all of it round the egg."""
    c = PLATEO
    ready(k)
    shade = belly_to_back(c, -0.35, 0.5)
    n = len(k.bm.verts)
    A.egg(k, 1.72, "z3_plateoegg", Matrix.Translation((0, 0, 0.02)), 32, 20)
    k.bm.verts.ensure_lookup_table()
    layer = k.bm.verts.layers.float_color[LAYER]
    for v in k.bm.verts[n:]:
        v[layer] = (*v.co, 1.0)
    path = [(0.72, -0.86, 0.1, 0.04), (0.3, -0.98, 0.14, 0.1), (-0.3, -0.9, 0.2, 0.17), (-0.8, -0.5, 0.27, 0.25), (-0.88, 0.2, 0.38, 0.35), (-0.45, 0.76, 0.52, 0.46),
            (0.22, 0.86, 0.66, 0.47), (0.74, 0.54, 0.92, 0.34), (0.98, 0.2, 1.32, 0.225), (0.96, 0.0, 1.72, 0.175), (0.78, -0.06, 2.0, 0.17), (0.52, -0.12, 2.06, 0.165)]
    ups = [(0, 0, 1)] * 6 + [(0.1, 0.3, 1), (0.6, 0.6, 0.7), (1, 0.4, 0.2), (1, 0, 0.4), (0.6, 0, 1), (0, 0, 1)]
    Hide(k, path, lambda s, h, a, p: shade(h), 5, 18, ups=ups)
    M = pose((0.56, -0.1, 2.06), -142, -16, 0, 1.0)
    head = Hide(k, [(-0.02, 0, 0, 0.17, 0.17, 0.17), (0.16, 0, 0.01, 0.19, 0.185, 0.17), (0.35, 0, 0.0, 0.18, 0.175, 0.16), (0.55, 0, -0.03, 0.145, 0.14, 0.14), (0.72, 0, -0.055, 0.125, 0.125, 0.12), (0.84, 0, -0.07, 0.11, 0.11, 0.1)],
                lambda s, h, a, p: shade(nape(s, h)), 4, 16, M=M)
    mouth(k, head, 2.1, 5.0, -18, dip=5)
    nostrils(k, head, 4.4, 38, 0.026)
    for a in (22, 158):
        p, out = head.at(1.95, a)
        eye(k, p - out * 0.035, out + M.to_3x3() @ Vector((0.6, 0, 0)), 0.1, lid=c["lid"])
    for pts in ([(0.66, 0.5, 0.84, 0.17), (0.86, 0.1, 0.72, 0.11), (0.66, -0.26, 0.82, 0.085)], [(0.25, 0.78, 0.98, 0.16), (-0.36, 0.7, 1.1, 0.12), (-0.66, 0.3, 1.08, 0.1), (-0.66, -0.12, 0.98, 0.085)]):
        Hide(k, pts, lambda s, h, a, p: c["hide"], 4, 12)
        p = Vector(pts[-1][:3])
        for j in (-1, 0, 1):
            q = p + Vector((-0.12 * (1 if p.x > 0 else -1), -0.14, 0.07 * j))
            k.tube([p + Vector((0, 0, 0.045 * j)), p.lerp(q, 0.6) + Vector((0.03 if p.x > 0 else -0.03, 0, 0)), q], [0.045, 0.04, 0.02], "z3_claw", 7)
    leg = [(0.62, 0.72, 0.5, 0.3), (0.98, 0.42, 0.42, 0.21), (0.94, 0.3, 0.17, 0.11), (0.92, 0.06, 0.1, 0.09)]
    Hide(k, leg, lambda s, h, a, p: c["hide"], 5, 16, ups=[(0, 0, 1), (0.2, -0.7, 0.7), (0, -1, 0.5), (0, -0.2, 1)])
    for d in (-24, 4, 32):
        toe(k, (0.92, 0.06), -90 + d, 0.27, 0.06, c["hide"])


def kentrosaurus_spike(k, rng):
    """One great polished spike, and the small kentrosaurus that grew it."""
    c = KENTRO
    ready(k)
    shade = belly_to_back(c)

    def striped(s, h, a, p):
        return mix(shade(h), c["mark"], 0.9 * step(-0.35, 0.25, h) * max(bump(s, q, 0.36) for q in (0.9, 1.7, 2.5, 3.3, 4.1)))
    Hide(k, [(1.24, 0.2, 0.36, 0.05), (0.98, 0.12, 0.36, 0.13), (0.62, 0.04, 0.46, 0.31, 0.36, 0.31), (0.18, 0, 0.54, 0.45, 0.54, 0.42), (-0.28, -0.03, 0.5, 0.38, 0.4, 0.35), (-0.58, -0.08, 0.5, 0.25), (-0.76, -0.14, 0.56, 0.19)], striped, 7, 22)
    M = pose((-0.7, -0.12, 0.6), -122, -14, 0, 0.92)
    head = Hide(k, [(-0.02, 0, 0, 0.2, 0.19, 0.19), (0.16, 0, 0.02, 0.23, 0.22, 0.2), (0.36, 0, 0.0, 0.21, 0.19, 0.18), (0.54, 0, -0.05, 0.15, 0.14, 0.14), (0.7, 0, -0.1, 0.12, 0.11, 0.1), (0.78, 0, -0.13, 0.1, 0.085, 0.08)],
                lambda s, h, a, p: mix(shade(nape(s, h) - 0.35), c["beak"], step(2.95, 3.15, s)), 6, 18, M=M)
    mouth(k, head, 2.0, 5.0, -20, dip=4)
    nostrils(k, head, 4.0, 45, 0.02)
    for a in (22, 158):
        p, out = head.at(1.85, a)
        eye(k, p - out * 0.035, out + M.to_3x3() @ Vector((0.6, 0, 0)), 0.105, lid=c["lid"])
    for x, y, r in ((-0.3, -0.29, 0.15), (-0.26, 0.27, 0.15), (0.5, -0.27, 0.17), (0.5, 0.28, 0.17)):
        Hide(k, [(x, y * 0.85, 0.42, r * 1.2), (x, y, 0.26, r), (x, y, 0.13, r * 1.06)], c["hide"], 4, 14, ups=[(1, 0, 0)] * 3)
        for d in (-38, 0, 38):
            q = math.radians(-150 + d)
            blob(k, (x + math.cos(q) * r * 1.02, y + math.sin(q) * r * 1.02, 0.055), (0.065, 0.065, 0.055), "z3_claw", 10, 6)
    # the spike, polished: dark at the root, ivory at the tip, a soft shine down one side
    pts = curve([(0.2, 0, 0.62), (0.23, 0, 1.05), (0.33, 0, 1.65), (0.54, 0, 2.2), (0.74, 0, 2.62)], 6)
    n, sides = len(pts) - 1, 24
    vs = tube(k, pts, [0.33 * (1 - (i / n) ** 1.45) + 0.014 for i in range(n + 1)], sides)
    for v in vs:
        q = mix(mix((142, 80, 40), (224, 164, 92), step(0.85, 1.45, v.co.z)), (255, 244, 216), step(1.35, 2.3, v.co.z))
        mid = min(pts, key=lambda p: (p - v.co).length)
        d = v.co - mid
        q = mix(q, (255, 250, 236), 0.55 * bump(math.atan2(d.y, d.x), math.radians(-112), 0.42) * step(0.95, 1.2, v.co.z))
        draw(k, v, q)
    # broad plates in pairs, from the neck to the spike
    for x, z, h, lean in ((-0.62, 0.7, 0.25, 26), (-0.43, 0.8, 0.34, 24), (-0.19, 0.91, 0.44, 24)):
        for s in (-1, 1):
            P = Matrix.Translation((x, s * 0.15 - 0.05, z - 0.06)) @ Matrix.Rotation(math.radians(-s * lean), 4, "X") @ Matrix.Rotation(math.radians(-14), 4, "Y")
            leaf = [(p.x, p.z) for p in curve([(-0.2, 0, 0), (-0.34, 0, 0.42), (-0.17, 0, 0.82), (0, 0, 1.0), (0.17, 0, 0.82), (0.34, 0, 0.42), (0.2, 0, 0)], 3)]
            vs = k.loft([[P @ Vector((u * h * f, y, v * h * (f if v > 0 else 1))) for u, v in leaf] for f, y in ((0.8, -0.05), (0.95, -0.03), (1, 0.0), (0.95, 0.03), (0.8, 0.05))], "z3_hide")
            tint(k, vs, lambda p, z=z, h=h: mix((158, 126, 88), c["plate"], step(z, z + h * 0.7, p.z)))
    for s in (-1, 1):  # and one small pair on the tail
        q = curve([(1.02, 0.13 + s * 0.05, 0.4), (1.1, 0.13 + s * 0.13, 0.56), (1.22, 0.13 + s * 0.17, 0.72)], 3)
        tint(k, tube(k, q, [0.075, 0.075, 0.07, 0.06, 0.045, 0.03, 0.01], 10), c["plate"])


MODELS = {
    "Good_CompsognathusEgg": compsognathus_egg, "Good_ProtoceratopsScale": protoceratops_scale, "Good_GallimimusSkin": gallimimus_skin,
    "Good_PlateosaurusEgg": plateosaurus_egg, "Good_KentrosaurusSpike": kentrosaurus_spike,
}


def main():
    A.MODELS = MODELS
    A.OUT_DIR = "/tmp/goods_w2z3" if A.DRAFT else A.OUT_DIR
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z3.glb")
    A.TEXTURE = "animal_items_w2z3_draft" if A.DRAFT else "animal_items_w2z3"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z3.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
