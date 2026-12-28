"""What World 2's zone 1 animals give: skunk perfume, fox fur, bighorn wool, wolverine fur and cougar milk, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/animal_items_w2z1.py              # bake, export, check, preview
    python assets/blender/animal_items_w2z1.py --draft      # small quick bake into /tmp/goods_w2z1
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_GoodsW2Z1.glb and assets/textures/animal_items_w2z1.png. A pack like animal_items.py,
whose export it uses. Every item is its animal, with the face and markings of assets/previews/<animal>_closeup.png:
each head is one smooth shape, and its markings are painted on by where they lie on that head (paint kind "marked").
The locks of hair and their texture come from animal_items_fur.py, the jug's shapes from animal_items_milk.py.
"""
import math
import os
import sys

import bpy  # noqa: F401, I001  (first: it brings mathutils)
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import animal_items_fur as F  # noqa: E402
import animal_items_milk as K  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

TAU, GOLDEN, UP = math.tau, F.GOLDEN, F.UP
FRONT = Vector((0, -1, 0))
sol, curve, ball = A.sol, A.curve, A.ball
blob, smooth, patch, on = K.blob, K.smooth, K.patch, K.on
blade, tuft = F.blade, F.tuft
SOFT = ((0, 0.6), (0.4, 1.0), (0.72, 0.8), (1, 0.2))


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def k_marked(N, c0, c1, marks=(), grain=(6.0, 1.2, 6.0), amount=0.95):
    """A smooth coat with soft-edged markings, each (middle, half size, dark, light, softness): an egg-shaped area
    of the head or body, in the coordinates it was modelled in (the "skin" attribute)."""
    skin = F.skin_at(N)

    def vec(op, a, b):
        n = N.new("ShaderNodeVectorMath", operation=op)
        N._set(n.inputs[0], a)
        N._set(n.inputs[1], b)
        return n
    tone = N.centred(N.vnoise(vec("MULTIPLY", skin, grain).outputs[0], 2.2, 2.0, 0.55), amount)  # short strokes of hair
    wob = N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(vec("MULTIPLY", skin, grain).outputs[0], 3.0, 1.0), 0.5), 0.5)
    col = N.mix(tone, SA.srgb(c0), SA.srgb(c1))
    for at, size, m0, m1, soft in marks:
        far = vec("LENGTH", vec("DIVIDE", vec("SUBTRACT", skin, at).outputs[0], size).outputs[0], (0, 0, 0)).outputs["Value"]
        far = N.math("ADD", far, N.math("MULTIPLY", wob, min(1.0, soft * 2)))
        col = N.mix(N.maprange(far, 1 - soft, 1 + soft, 1.0, 0.0), col, N.mix(tone, SA.srgb(m0), SA.srgb(m1)))
    return col


def k_ringed(N, c0, c1, tip, rings=12.0, tip_at=0.8):
    """A ram's horn: broad soft growth rings along it (skin.x runs 0..1), dark towards the tip."""
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(F.skin_at(N), sp.inputs[0])
    wave = N.math("SINE", N.math("MULTIPLY", N.math("ADD", sp.outputs[0], N.math("MULTIPLY", N.vnoise(N.obj, 1.5, 1.0), 0.03)), TAU * rings))
    col = N.mix(N.maprange(wave, -1.0, 0.5), SA.srgb(c0), SA.srgb(c1))
    return N.mix(N.maprange(sp.outputs[0], tip_at - 0.12, tip_at + 0.12), col, SA.srgb(tip))


B.KINDS.update(marked=k_marked, ringed=k_ringed)


def both(at, size, c0, c1, soft):
    """The same mark on both sides of the face."""
    return [((s * at[0], at[1], at[2]), size, c0, c1, soft) for s in (-1, 1)]


def hair(c0, c1):
    return ("hair", dict(c0=c0, c1=c1))


WHITE = ((232, 226, 214), (255, 252, 244))
PAINTS = {
    "z1_ink": sol((24, 20, 24), (38, 33, 38)),
    "z1_shine": sol((255, 255, 255), (255, 255, 255)),
    # skunk
    "z1_skunk": ("marked", dict(c0=(34, 31, 38), c1=(66, 61, 72), marks=[
        ((0, 0.34, 0.2), (0.36, 0.26, 0.42), *WHITE, 0.1),
        ((0, -0.02, 0.36), (0.085, 0.42, 0.34), *WHITE, 0.08),
        ((0, -0.62, -0.14), (0.24, 0.3, 0.2), (56, 50, 58), (92, 84, 94), 0.5),
    ])),
    "z1_bottle": sol((26, 25, 34), (50, 48, 62), 1.2),
    "z1_flask": ("marked", dict(c0=(26, 25, 34), c1=(50, 48, 62), amount=0.8, marks=[  # two white stripes from the neck down its back
        ((0.5, 0.52, 0.8), (0.34, 0.6, 0.9), *WHITE, 0.03), ((-0.5, 0.52, 0.8), (0.34, 0.6, 0.9), *WHITE, 0.03), ((0, 0.8, 0.7), (0.24, 0.8, 2.0), (26, 25, 34), (50, 48, 62), 0.03)])),
    "z1_bottle_l": sol((112, 116, 140), (156, 162, 186), 1.2),
    "z1_scent": sol((140, 58, 190), (200, 118, 236), 1.5),
    "z1_scent_l": sol((226, 178, 250), (246, 214, 255), 1.5),
    "z1_gold": sol((214, 152, 44), (255, 214, 106)),
    "z1_bulb": sol((170, 56, 104), (222, 104, 146), 1.6),
    "z1_peg": sol((214, 164, 104), (246, 208, 150), 4),
    "z1_steel": sol((140, 148, 164), (198, 206, 218)),
    "z1_nose": sol((150, 92, 98), (190, 126, 130)),
    "z1_tail": hair((20, 18, 24), (78, 73, 88)),
    "z1_tail_w": hair((206, 200, 190), (255, 253, 246)),
    # iris colours
    "z1_amber": sol((214, 138, 34), (252, 190, 72)),
    "z1_brown": sol((128, 76, 40), (170, 108, 60)),
    "z1_green": sol((176, 184, 104), (216, 220, 146)),
}
B.PAINTS.update(PAINTS)


# ---------------------------------------------------------------------------
# Heads
# ---------------------------------------------------------------------------

class Head:
    """A smooth head looking along -Y, modelled round its own origin and put in place by done(). `secs` are its cross
    sections from back to front: (y, middle z, half width, height above, depth below, squareness)."""

    def __init__(self, k, secs, key, sides=26, per=3, pitch=0):
        k.bm.verts.ensure_lookup_table()
        self.k, self.first, self.pitch = k, len(k.bm.verts), pitch  # it will be tipped down by `pitch` degrees
        rows = []
        for i in range(len(secs) - 1):
            a, b, c, d = secs[max(i - 1, 0)], secs[i], secs[i + 1], secs[min(i + 2, len(secs) - 1)]
            for j in range(per):
                t = j / per
                rows.append([0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)])
        rows.append(secs[-1])
        rings = []
        for y, z, w, hu, hd, n in rows:
            ring = []
            for j in range(sides):
                c, s = math.cos(TAU * j / sides), math.sin(TAU * j / sides)
                ring.append(Vector((math.copysign(abs(c) ** (2 / n), c) * max(w, 0.004), y, z + math.copysign(abs(s) ** (2 / n), s) * max(hu if s > 0 else hd, 0.004))))
            rings.append(ring)
        k.loft(rings, key)
        pts = [p for ring in rings for p in ring]
        self.tree = BVHTree.FromPolygons(pts, [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
                                               for i in range(len(rings) - 1) for j in range(sides)])

    def hit(self, start, along):
        p, n, _, _ = self.tree.ray_cast(Vector(start), Vector(along).normalized())
        if not p:  # just past the edge
            p, n, _, _ = self.tree.find_nearest(Vector(start) + Vector(along).normalized() * Vector(start).length)
            return p, (n if n.dot(p) > 0 else -n)
        return p, (-n if n.dot(Vector(along)) > 0 else n)

    def front(self, x, z, lift=0.0):
        """The point of the face seen at (x, z) from the front."""
        p, n = self.hit((x, -4, z), (0, 1, 0))
        return p + n * lift

    def line(self, pts, r, key, lift=0.0, sides=5, per=4):
        """A stroke that follows the face through the (x, z) points, thin at both ends."""
        path = curve([(x, 0, z) for x, z in pts], per)
        n = len(path) - 1
        self.k.tube([self.front(p.x, p.z, lift) for p in path], [r * (0.45 + 0.55 * math.sin(math.pi * i / n)) for i in range(n + 1)], key, sides)

    def eye(self, x, z, r, iris, look=(0.0, -1, 0.0), turned=0.6, out=0.4, wide=0.62, pupil=0.4, lid=None, lid_turn=0.0, lid_low=0.35, squash=1.0):
        """Both eyes: a dark ball in the face, a coloured ring, a round pupil and one highlight, under a soft lid."""
        k = self.k
        for s in (-1, 1):
            p, n = self.hit((s * x, -4, z), (0, 1, 0))
            d = (Vector((s * look[0], look[1], look[2])) + n * turned).normalized()
            c = p - d * r * (1 - out)
            turn = d.to_track_quat("Z", "Y").to_matrix().to_4x4()

            def cap(R, a, key, M, sides=16, rows=3, squash=1.0):  # a round (or flattened) piece of the eyeball's surface
                def row(q, deep=0.0):
                    pts = [(math.cos(TAU * j / sides) * math.sin(q) * R, math.sin(TAU * j / sides) * math.sin(q) * R * squash) for j in range(sides)]
                    return [c + M.to_3x3() @ Vector((x, y, math.sqrt(R * R - x * x - y * y) - deep)) for x, y in pts]
                k.loft([row(a * 0.96, 0.12 * r)] + [row(a * i / rows) for i in range(rows, 0, -1)] + [row(a * 0.15 / rows)], key)
            ball(k, r, None, "z1_ink", 16, 10, M=Matrix.Translation(c) @ turn)
            cap(r * 1.025, math.asin(wide), iris, turn)
            cap(r * 1.055, math.asin(pupil), "z1_ink", turn, 14, 2, squash)
            shine = (rot("X", -self.pitch).to_3x3() @ Vector((-0.24, -0.9, 0.34)) + d * 0.5).normalized()
            ball(k, r * 0.23, c + shine * r * 0.99, "z1_shine", 8, 6)
            if lid:  # a cap of skin over the top of the eye
                axis = (Vector((s * lid_turn, 0, 1)) + Vector((0, lid_low, 0))).normalized()
                cap(r * 1.13, math.radians(74), lid, axis.to_track_quat("Z", "Y").to_matrix().to_4x4(), 18, 5)

    def blob(self, at, size, key, sides=14, rows=9, rot=None):
        blob(self.k, at, size, key, sides, rows, rot)

    def ear(self, M, outline, key, inner, thick=0.07, rim=0.035, fill=0.8):
        """An upright ear: `outline` in M's x-z plane, open towards M's -y, with a rounded back and a rim."""
        k = self.k
        outline = [(p.x, p.z) for p in curve([(u, 0, v) for u, v in outline], 2)]
        c = Vector((sum(u for u, _ in outline) / len(outline), 0, sum(v for _, v in outline) / len(outline)))

        def row(f, y):
            return [M @ (c + (Vector((u, 0, v)) - c) * f + Vector((0, y, 0))) for u, v in outline]
        k.loft([row(fill * 0.6, -rim * 0.3), row(fill, -rim * 0.3), row(0.94, -rim), row(1.0, 0.0), row(0.9, thick * 0.7), row(0.55, thick)], key)
        k.loft([row(fill * 0.5, -rim * 0.3 - 0.012), row(fill * 1.01, -rim * 0.3 - 0.015), row(fill, 0.0)], inner)

    def done(self, M):
        """Remember where every point lies on the head, for the markings, and put it in place."""
        layer = self.k.bm.verts.layers.float_vector.get("skin") or self.k.bm.verts.layers.float_vector.new("skin")
        self.k.bm.verts.ensure_lookup_table()
        for v in self.k.bm.verts[self.first:]:
            v[layer] = v.co
            v.co = M @ v.co


def skinned(k, verts):
    """The same for the part that was just made."""
    count = len(verts)
    layer = k.bm.verts.layers.float_vector.get("skin") or k.bm.verts.layers.float_vector.new("skin")  # forgets `verts`
    for v in new_since(k, len(k.bm.verts) - count):
        v[layer] = v.co


def new_since(k, first):
    k.bm.verts.ensure_lookup_table()
    return k.bm.verts[first:]


def rot(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 4, axis)


def move(x, y, z):
    return Matrix.Translation((x, y, z))


def settle(k, z):
    """Hair that would hang through the floor lies on it."""
    for v in k.bm.verts:
        v.co.z = max(v.co.z, z)


def plume(k, rng, line, radius, keys, core, rows, round_, length, w, lift, first=0.0, last=0.95, flat=1.0, sides=12, tip_out=0.0, thick=0.35):
    """A bushy tail along `line`: `radius(t)` thick, its locks combed towards the tip. `keys(t, out)` is the paint of a lock
    at t that points outwards along `out`."""
    n = len(line) - 1

    def at(t):
        f = min(max(t, 0), 1) * n
        i = min(int(f), n - 1)
        return line[i].lerp(line[i + 1], f - i), (line[min(i + 2, n)] - line[max(i - 1, 0)]).normalized()

    def out_at(d, a):
        side = d.cross(Vector((0, 1, 0.001)))
        side = side.normalized() if side.length > 0.2 else Vector((1, 0, 0))
        up = side.cross(d).normalized()
        return (side * math.cos(a) + up * math.sin(a)).normalized()
    k.tube([at(i / 20)[0] for i in range(21)], [max(0.02, radius(i / 20) * 0.94) for i in range(21)], core, sides)
    for i in range(rows):
        t = first + (last - first) * (i + 0.5) / rows
        m = max(5, round(round_ * min(1.0, radius(t) / max(radius(j / 20) for j in range(21)) + 0.12)))
        p, d = at(t)
        for j in range(m):
            out = out_at(d, TAU * (j + 0.5 * (i % 2)) / m)
            tuft(k, p + out * radius(t) * 0.92, out, d + out * tip_out, length(t) * rng.uniform(0.88, 1.14), w * rng.uniform(0.9, 1.1), lift * rng.uniform(0.7, 1.3), keys(t, out),
                 thick=thick, curl=rng.uniform(-0.05, 0.05), shape=SOFT)


# ---------------------------------------------------------------------------
# The skunk
# ---------------------------------------------------------------------------

def skunk_perfume(k, rng):
    """A round flask of black glass that is a sitting skunk: violet scent behind a gold window, a squeeze bulb at its collar,
    and a clothes peg on its own nose."""
    body = smooth([(0, 0), (0.5, 0), (0.76, 0.14), (0.88, 0.5), (0.8, 0.9), (0.52, 1.2), (0.36, 1.3), (0.33, 1.42)])
    skinned(k, k.lathe(body, 36, "z1_flask"))
    # the window, with the scent behind it
    patch(k, body, -90, 0.58, K.oval(0.44, 0.4, 26), "z1_gold", 0.035)
    patch(k, body, -90, 0.58, K.oval(0.37, 0.33, 26), "z1_scent", 0.055)
    patch(k, body, -90, 0.735, [(-0.29, 0.02), (-0.15, -0.015), (0, 0.02), (0.15, 0.05), (0.29, 0.02), (0.2, 0.1), (0.08, 0.135), (-0.08, 0.135), (-0.2, 0.1)], "z1_scent_l", 0.068)
    patch(k, body, -26, 0.6, K.oval(0.04, 0.27, 14), "z1_bottle_l", 0.012)
    for s in (-1, 1):  # paws on the window, feet in front
        arm = curve([(s * 0.6, -0.36, 1.02), (s * 0.68, -0.72, 0.86), (s * 0.42, -0.9, 0.66)], 4)
        k.tube(arm, [0.13, 0.135, 0.13, 0.12, 0.115, 0.11, 0.11, 0.11, 0.1], "z1_bottle", 10)
        blob(k, arm[-1] + Vector((0, -0.02, 0)), (0.13, 0.1, 0.12), "z1_bottle", 12, 8)
        blob(k, (s * 0.46, -0.72, 0.1), (0.2, 0.3, 0.12), "z1_bottle", 14, 9, Matrix.Rotation(s * 0.25, 3, "Z"))
    k.lathe([(0.3, 1.32), (0.4, 1.33), (0.43, 1.39), (0.4, 1.46), (0.3, 1.47)], 24, "z1_gold", closed=True)
    # the squeeze bulb on its hose
    hose = curve([(-0.38, -0.06, 1.4), (-0.72, -0.12, 1.46), (-1.02, -0.2, 1.24), (-1.06, -0.26, 0.98)], 5)
    k.tube(hose, 0.05, "z1_gold", 8)
    blob(k, (-1.07, -0.28, 0.68), (0.23, 0.23, 0.3), "z1_bulb", 18, 12)
    k.lathe([(0.03, -0.02), (0.1, 0), (0.11, 0.06), (0.05, 0.1)], 12, "z1_gold", at=(-1.065, -0.27, 0.93))
    # the head
    h = Head(k, [(0.44, 0.02, 0.01, 0.01, 0.01, 2), (0.36, 0.02, 0.26, 0.24, 0.22, 2), (0.16, 0.02, 0.42, 0.37, 0.33, 2), (-0.08, 0.0, 0.45, 0.36, 0.34, 2), (-0.3, -0.05, 0.36, 0.27, 0.28, 2),
                 (-0.52, -0.11, 0.22, 0.17, 0.19, 2), (-0.7, -0.14, 0.145, 0.12, 0.13, 2), (-0.8, -0.14, 0.09, 0.08, 0.08, 2), (-0.83, -0.14, 0.01, 0.01, 0.01, 2)], "z1_skunk")
    h.eye(0.225, 0.05, 0.115, "z1_amber", out=0.46, wide=0.82, pupil=0.62)
    h.blob((0, -0.84, -0.115), (0.085, 0.06, 0.065), "z1_nose", 14, 9)
    for s in (-1, 1):
        M = move(s * 0.34, 0.06, 0.22) @ rot("Y", s * 32) @ rot("Z", s * -14)
        h.ear(M, [(-0.11, 0), (-0.125, 0.08), (-0.075, 0.16), (0, 0.19), (0.075, 0.16), (0.125, 0.08), (0.11, 0)], "z1_bottle", "z1_nose")
    # the peg: two wooden legs, one over and one under the snout
    P = move(0.01, -0.7, -0.14) @ rot("Y", 36) @ Matrix.Diagonal((0.62, 0.8, 0.8, 1))
    for s in (-1, 1):
        prof = [(-0.2, 0.125), (-0.05, 0.13), (0.1, 0.115), (0.34, 0.07), (0.56, 0.14), (0.94, 0.25), (0.96, 0.33), (0.9, 0.35), (0.34, 0.2), (0.12, 0.235), (-0.12, 0.235), (-0.21, 0.19)]
        k.loft([[P @ Vector((x, y, s * z)) for x, z in prof] for y in (-0.085, 0.085)], "z1_peg")
    k.tube([P @ Vector((0.36, y, 0)) for y in (-0.13, 0.13)], 0.085, "z1_steel", 12)
    for s in (-1, 1):
        k.tube([P @ Vector(q) for q in ((0.36, -0.11, 0.0), (0.27, -0.11, s * 0.14), (0.2, -0.1, s * 0.235), (0.2, 0.1, s * 0.235))], 0.022, "z1_steel", 6)
    h.done(move(0, -0.12, 1.7) @ rot("X", 3) @ Matrix.Scale(1.18, 4))
    # the tail: up behind, white down both sides, its tip curling over
    line = curve([(0, 0.55, 0.22), (0.1, 0.98, 0.55), (0.12, 1.02, 1.2), (0.05, 0.92, 1.9), (0.1, 0.78, 2.45), (0.45, 0.6, 2.78), (0.82, 0.5, 2.6)], 6)

    def radius(t):
        return 0.12 + 0.36 * math.sin(math.pi * min(1, t * 0.98) ** 0.9) ** 0.8

    def keys(t, out):
        return "z1_tail_w" if abs(out.x) > 0.36 and t > 0.12 or t > 0.86 else "z1_tail"
    plume(k, rng, line, radius, keys, "z1_tail", 13, 13, lambda t: 0.5 + 0.16 * math.sin(math.pi * t), 0.125, 0.09, 0.04, 0.97)


PAINTS2 = {}

# ---------------------------------------------------------------------------
# The fox
# ---------------------------------------------------------------------------

FOX_W = ((228, 214, 194), (255, 250, 238))
PAINTS2.update({
    "z1_fox": ("marked", dict(c0=(204, 92, 34), c1=(244, 142, 66), marks=[
        *both((0.42, -0.22, -0.16), (0.24, 0.42, 0.2), *FOX_W, 0.1),
        ((0, -0.5, -0.36), (0.36, 0.6, 0.25), *FOX_W, 0.1),
        ((0, -0.55, 0.02), (0.1, 0.42, 0.12), (182, 82, 34), (216, 114, 54), 0.5),
    ])),
    "z1_fox_core": sol((150, 58, 22), (190, 84, 34)),
    "z1_fox_h": hair((158, 56, 18), (246, 142, 62)),
    "z1_fox_hl": hair((196, 92, 34), (255, 182, 98)),
    "z1_fox_w": hair((216, 200, 180), (255, 252, 242)),
    "z1_sock": sol((38, 30, 32), (64, 52, 54)),
    "z1_cream": sol((232, 208, 178), (252, 236, 212)),
    "z1_brass": sol((168, 116, 44), (232, 184, 92), 1.4),
    "z1_brass_d": sol((116, 78, 38), (164, 116, 58), 1.4),
    "z1_glow": sol((255, 190, 72), (255, 226, 130), 1.0),
    "z1_flame": sol((255, 246, 196), (255, 254, 232), 1.0),
})


def fox_fur(k, rng):
    """A fox of brushed-out fur, asleep, curled round a miner's lantern to keep warm."""
    Lx, Ly = 0.04, 0.16
    k.lathe([(0, 0.02), (0.46, 0.02), (0.5, 0.1), (0.5, 0.62), (0.44, 0.74), (0.32, 0.8), (0.32, 0.9), (0, 0.9)], 24, "z1_brass", at=(Lx, Ly, 0))
    k.lathe([(0.3, 0.86), (0.42, 0.88), (0.44, 0.96), (0.3, 0.98)], 24, "z1_brass_d", at=(Lx, Ly, 0), closed=True)
    glass = smooth([(0.3, 0.94), (0.4, 1.08), (0.43, 1.28), (0.38, 1.52), (0.3, 1.66)], 3)
    k.lathe(glass, 24, "z1_glow", at=(Lx, Ly, 0))
    flame = [(0, -0.17), (0.09, -0.13), (0.12, -0.03), (0.08, 0.08), (0.02, 0.21), (-0.02, 0.21), (-0.08, 0.08), (-0.12, -0.03), (-0.09, -0.13)]
    first = len(k.bm.verts)
    patch(k, glass, -62, 1.27, flame, "z1_flame", 0.02)
    for v in new_since(k, first):
        v.co += Vector((Lx, Ly, 0))
    for i in range(4):
        a = math.radians(-45 + 90 * i)
        c, s = math.cos(a), math.sin(a)
        k.tube(curve([(Lx + c * 0.41, Ly + s * 0.41, 0.9), (Lx + c * 0.49, Ly + s * 0.49, 1.28), (Lx + c * 0.4, Ly + s * 0.4, 1.68)], 4), 0.034, "z1_brass_d", 7)
    k.lathe([(0, 1.62), (0.42, 1.62), (0.5, 1.66), (0.5, 1.72), (0.36, 1.84), (0.24, 1.9), (0.24, 2.04), (0.33, 2.07), (0.33, 2.13), (0.18, 2.24), (0, 2.27)], 24, "z1_brass", at=(Lx, Ly, 0))
    k.tube([(Lx + math.cos(a) * 0.62, Ly, 1.62 + math.sin(a) * 0.82) for a in [math.pi * i / 16 for i in range(17)]], 0.045, "z1_brass_d", 8)
    for s in (-1, 1):
        k.tube([(Lx + s * 0.4, Ly, 1.6), (Lx + s * 0.67, Ly, 1.6)], 0.07, "z1_brass_d", 9)
    for v in k.bm.verts:
        v.co.z *= 0.98
    # the body lies round the back, the tail comes round the front
    def around(deg, z=0.42, rx=0.9, ry=0.62):
        return Vector((Lx + math.cos(math.radians(deg)) * rx, Ly + math.sin(math.radians(deg)) * ry, z))
    trunk = [around(a) for a in range(238, -31, -12)]
    plume(k, rng, trunk, lambda t: 0.24 + 0.21 * math.sin(math.pi * min(1, 0.12 + t * 0.8)) ** 0.7, lambda t, out: "z1_fox_hl" if rng.random() < 0.3 else "z1_fox_h", "z1_fox_core",
          14, 10, lambda t: 0.5, 0.125, 0.09, -0.02, 0.98)
    tail = [around(a, 0.3, 1.02, 0.98) for a in range(12, -120, -11)]
    plume(k, rng, tail, lambda t: 0.09 + 0.22 * math.sin(math.pi * min(1, 0.08 + t * 0.88)) ** 0.7, lambda t, out: "z1_fox_w" if t > 0.6 else ("z1_fox_hl" if rng.random() < 0.45 else "z1_fox_h"), "z1_fox_core",
          11, 10, lambda t: 0.42, 0.11, 0.08, 0.0, 0.97)
    # the head
    h = Head(k, [(0.42, 0.0, 0.01, 0.01, 0.01, 2), (0.34, 0.0, 0.28, 0.24, 0.2, 2), (0.14, 0.02, 0.46, 0.35, 0.3, 2), (-0.06, 0.0, 0.5, 0.34, 0.32, 2), (-0.24, -0.05, 0.4, 0.26, 0.27, 2),
                 (-0.42, -0.12, 0.235, 0.16, 0.18, 2), (-0.62, -0.16, 0.15, 0.11, 0.12, 2), (-0.76, -0.17, 0.1, 0.08, 0.09, 2), (-0.8, -0.17, 0.01, 0.01, 0.01, 2)], "z1_fox")
    h.blob((0, -0.81, -0.125), (0.085, 0.07, 0.065), "z1_ink", 14, 9)
    for s in (-1, 1):
        h.line([(s * 0.13, 0.035), (s * 0.19, -0.015), (s * 0.27, -0.02), (s * 0.35, 0.04)], 0.034, "z1_ink", 0.006)
        h.line([(0, -0.215), (s * 0.05, -0.235), (s * 0.115, -0.215)], 0.016, "z1_ink", 0.004, per=3)
        M = move(s * 0.29, 0.06, 0.2) @ rot("Y", s * 17) @ rot("Z", s * -10) @ rot("X", -6)
        h.ear(M, [(-0.17, 0), (-0.155, 0.17), (-0.085, 0.4), (-0.015, 0.53), (0.03, 0.53), (0.1, 0.38), (0.165, 0.17), (0.17, 0)], "z1_sock", "z1_cream", 0.09, fill=0.74)
        for j in range(8):  # cheek ruff
            a = math.radians(24 - 15 * j)
            p, n = h.hit((s * 2, -0.02 + 0.03 * (j % 2), math.sin(a) * 0.32), (-s, 0, 0))
            tuft(k, p, n, (s * 0.55, 0.62, -0.18 - 0.05 * j), 0.27, 0.075, 0.08, "z1_fox_hl" if j < 2 else "z1_fox_w", 0.4, shape=SOFT)
    h.done(move(-0.3, -0.6, 0.9) @ rot("Z", 3) @ rot("X", 1) @ Matrix.Scale(1.08, 4))
    blob(k, (-0.62, -0.5, 0.42), (0.34, 0.36, 0.38), "z1_cream", 16, 10)  # its chest, and a black paw in front
    for i in range(22):
        a = math.radians(172 + 137.5 * i % 150)
        z = 0.32 - 0.5 * i / 22
        d = Vector((math.cos(a), math.sin(a), z))
        tuft(k, Vector((-0.62, -0.5, 0.42)) + Vector((d.x * 0.33, d.y * 0.35, d.z)), d, (d.x * 0.3 + rng.uniform(-0.4, 0.4), d.y * 0.2, -1), rng.uniform(0.26, 0.36), 0.095, 0.07, "z1_fox_w", 0.4,
             curl=rng.uniform(-0.08, 0.08), shape=((0, 0.6), (0.35, 1.0), (0.7, 0.7), (1, 0.08)))
    blob(k, (-0.72, -0.9, 0.12), (0.14, 0.27, 0.11), "z1_sock", 14, 9)
    settle(k, 0.02)


# ---------------------------------------------------------------------------
# The bighorn
# ---------------------------------------------------------------------------

PAINTS2.update({
    "z1_ram": ("marked", dict(c0=(104, 74, 54), c1=(148, 112, 82), marks=[
        ((0, -0.83, -0.12), (0.4, 0.27, 0.5), (232, 220, 202), (255, 249, 238), 0.1),
        *both((0.3, -0.2, 0.03), (0.13, 0.2, 0.13), (156, 122, 92), (190, 156, 122), 0.4),
    ])),
    "z1_ram_f": sol((104, 74, 54), (140, 104, 76)),
    "z1_ram_in": sol((214, 184, 158), (240, 214, 190)),
    "z1_ram_n": sol((62, 48, 48), (88, 70, 68)),
    "z1_wool_core": sol((92, 64, 46), (122, 88, 64), 3),
    "z1_wool": hair((116, 82, 58), (196, 154, 114)),
    "z1_wool_l": hair((146, 108, 80), (228, 192, 150)),
    "z1_horn": ("ringed", dict(c0=(176, 138, 94), c1=(218, 184, 134), tip=(104, 78, 58), rings=15.0, tip_at=0.86)),
})


def crimp(k, at, nrm, flow, length, w, lift, key, wave):
    """A lock of wool: it waves from side to side on its way down."""
    at, nrm = Vector(at), Vector(nrm).normalized()
    flow = (Vector(flow) - nrm * Vector(flow).dot(nrm)).normalized()
    side = nrm.cross(flow)
    pts = []
    for i in range(6):
        t = -0.12 + 1.12 * i / 5
        pts.append(at + flow * length * t + nrm * (lift * math.sin(1.9 * max(0, t)) - w * 0.4 * (t < 0)) + side * wave * math.sin(TAU * 0.85 * t))
    blade(k, pts, w, nrm, key, 0.42, ((0, 0.6), (0.3, 1.0), (0.65, 0.85), (1, 0.12)))


def bighorn_wool(k, rng):
    """A great ball of brown winter wool behind the ram's face, with the horns curling round it."""
    c, R = Vector((0, 0.14, 1.0)), 0.92
    ball(k, R * 0.97, c, "z1_wool_core", 20, 13)
    horn = curve([(0.17, -0.62, 1.5), (0.3, -0.5, 1.92), (0.62, -0.22, 2.16), (0.95, 0.02, 1.98), (1.12, 0.06, 1.52), (1.1, -0.16, 1.08), (1.06, -0.52, 0.9), (1.14, -0.86, 1.04), (1.26, -1.02, 1.3)], 6)
    count = 185
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        q = math.sqrt(1 - z * z)
        d = Vector((math.cos(i * GOLDEN) * q, math.sin(i * GOLDEN) * q, z))
        if d.z < -0.86 or d.y < -0.45 and abs(d.x) < 0.66 and -0.12 < d.z < 0.85 or d.y < 0 and d.z > 0.93:
            continue  # its face and ears, and underneath
        flow = Vector((d.x * 0.35, d.y * 0.25, -1)) if d.z < 0.8 else Vector((d.x, d.y + 0.8, -0.3))
        tip = c + d * (R + 0.1) + (flow - d * flow.dot(d)).normalized() * 0.4
        if min((Vector((abs(q.x), q.y, q.z)) - h).length - 0.22 * (1 - j / len(horn)) for q in (tip, c + d * R) for j, h in enumerate(horn)) < 0.04:
            continue  # it would poke through a horn
        if d.z < -0.55:
            flow = Vector((d.x, d.y, -0.1))  # flat underneath, so that it sits
        crimp(k, c + d * R, d, flow, 0.66 * rng.uniform(0.85, 1.15), 0.145 * rng.uniform(0.9, 1.1), 0.12 * rng.uniform(0.7, 1.4), "z1_wool_l" if i % 3 == 0 else "z1_wool", 0.07 * (1 if i % 2 else -1))
    for v in k.bm.verts:  # a little shorter than it is wide
        v.co.y = c.y + (v.co.y - c.y) * 0.86
    h = Head(k, [(0.34, 0.0, 0.01, 0.01, 0.01, 2), (0.26, 0.0, 0.22, 0.2, 0.2, 2), (0.08, 0.02, 0.32, 0.29, 0.3, 2.1), (-0.14, 0.0, 0.33, 0.27, 0.31, 2.2), (-0.34, -0.04, 0.27, 0.21, 0.27, 2.3),
                 (-0.52, -0.08, 0.22, 0.17, 0.22, 2.3), (-0.7, -0.1, 0.21, 0.165, 0.2, 2.3), (-0.82, -0.11, 0.16, 0.13, 0.15, 2.2), (-0.88, -0.11, 0.01, 0.01, 0.01, 2)], "z1_ram", pitch=24)
    h.eye(0.25, 0.05, 0.115, "z1_amber", look=(0.0, -1, 0.3), turned=0.75, out=0.58, wide=0.88, pupil=0.56, squash=0.8, lid="z1_ram_f", lid_turn=0.1, lid_low=2.4)
    for s in (-1, 1):
        h.blob(h.front(s * 0.085, -0.075, -0.012), (0.05, 0.03, 0.024), "z1_ram_n", 12, 8, rot("Y", s * -28).to_3x3())
        h.line([(0, -0.185), (s * 0.05, -0.205), (s * 0.1, -0.195)], 0.014, "z1_ram_n", 0.003, per=3)
        M = move(s * 0.27, 0.04, 0.1) @ rot("Y", s * 82) @ rot("Z", s * -22)
        h.ear(M, [(-0.06, 0), (-0.12, 0.14), (-0.1, 0.32), (0, 0.46), (0.1, 0.32), (0.12, 0.14), (0.06, 0)], "z1_ram_f", "z1_ram_in", 0.06)
    h.line([(0, -0.12), (0, -0.185)], 0.014, "z1_ram_n", 0.003, per=3)
    h.done(move(0, -0.66, 1.22) @ rot("X", 24) @ Matrix.Scale(1.14, 4))
    for s in (-1, 1):
        path = [Vector((s * p.x, p.y, p.z)) for p in horn]
        n = len(path) - 1
        first = len(k.bm.verts)
        k.tube(path, [(0.27 * (1 - (i / n)) ** 0.62 + 0.035) if i < n else 0.02 for i in range(n + 1)], "z1_horn", 12)
        verts = new_since(k, first)
        layer = k.bm.verts.layers.float_vector.get("skin")
        for i, v in enumerate(verts):
            v[layer] = ((i // 12) / n, 0, 0)
    settle(k, 0.1)
    for i in range(13):  # a forelock hides where the horns meet
        x = (i % 5 - 2) * 0.09
        p = Vector((x, -0.6 - 0.05 * (i // 5), 1.62 - 0.03 * (i // 5)))
        tuft(k, p, (x, -0.6, 0.8), (x * 1.2, -0.8, -0.5), 0.3 * rng.uniform(0.9, 1.15), 0.085, 0.08, "z1_wool_l" if i % 2 else "z1_wool", 0.45, curl=rng.uniform(-0.06, 0.06), shape=SOFT)


# ---------------------------------------------------------------------------
# The wolverine
# ---------------------------------------------------------------------------

BAND = ((184, 134, 84), (240, 198, 140))
PAINTS2.update({
    "z1_wolv": ("marked", dict(c0=(66, 42, 31), c1=(104, 68, 46), marks=[
        ((0, -0.02, 0.0), (0.72, 0.4, 0.62), *BAND, 0.22),
        ((0, -0.62, -0.14), (0.5, 0.52, 0.42), (40, 30, 29), (68, 52, 48), 0.14),
    ], grain=(6.0, 1.6, 6.0))),
    "z1_wolv_m": sol((40, 30, 29), (62, 48, 45)),
    "z1_wolv_core": sol((58, 38, 29), (82, 54, 40), 3),
    "z1_wolv_h": hair((38, 24, 18), (112, 74, 50)),
    "z1_wolv_hd": hair((28, 18, 15), (80, 54, 40)),
    "z1_wolv_b": hair((168, 112, 62), (246, 198, 134)),
    "z1_wolv_ear": sol((84, 56, 42), (120, 82, 60)),
    "z1_lining": sol((150, 84, 58), (188, 114, 80), 2),
    "z1_wood": sol((166, 112, 66), (212, 158, 104), 3),
    "z1_wood_d": sol((126, 82, 50), (166, 114, 72), 3),
    "z1_cord": sol((178, 116, 62), (220, 160, 98), 3),
})


def wolverine_fur(k, rng):
    """A thick winter hood with the wolverine's own face for its front, kept on a peg stand."""
    k.lathe([(0, 0), (0.58, 0), (0.62, 0.05), (0.6, 0.13), (0.5, 0.18), (0, 0.18)], 26, "z1_wood", at=(0, 0.1, 0))
    k.lathe([(0, 0.16), (0.2, 0.16), (0.13, 0.26), (0.11, 0.5), (0.12, 1.4), (0, 1.4)], 14, "z1_wood_d", at=(0, 0.1, 0))
    c = Vector((0, 0.16, 0.24))
    shape = smooth([(0.94, 0.5), (0.9, 0.8), (0.8, 1.15), (0.7, 1.5), (0.62, 1.85), (0.42, 2.14), (0, 2.24)], 3)
    squash = Matrix.Translation(c) @ Matrix.Diagonal((1, 0.82, 1, 1))
    k.lathe([(0, 1.05), (0.5, 1.0), (0.76, 0.62)] + shape, 26, "z1_wolv_core", M=squash)
    k.lathe([(0.7, 0.56), (0.93, 0.47), (0.99, 0.52), (0.95, 0.6), (0.74, 0.66)], 26, "z1_lining", M=squash, closed=True)
    rows = ((0.62, 26, 0.34), (0.8, 26, 0.42), (0.98, 25, 0.44), (1.16, 24, 0.44), (1.34, 23, 0.44), (1.52, 21, 0.44), (1.7, 20, 0.44), (1.88, 17, 0.44), (2.03, 13, 0.42), (2.13, 11, 0.42), (2.2, 8, 0.42))
    for r_, (z, m, L) in enumerate(rows):
        for j in range(m):
            p = on(shape, 360 * (j + 0.5 * (r_ % 2)) / m, z)
            d = Vector((p.x, p.y, 0)).normalized()
            front = d.y < -0.6
            if front and 1.6 < z < 2.0:
                continue  # the face
            slope = Vector((d.x * 0.25, d.y * 0.25, -1)) if z < 1.8 else Vector((d.x * 0.6, 0.45 + 0.4 * d.y, -0.45)) if z < 2.0 else Vector((d.x * 0.3, 1, 0.05))
            throat = front and abs(d.x) < 0.5 and 0.9 < z < 1.7
            key = "z1_wolv_b" if throat or (r_ in (2, 3) and not front) else ("z1_wolv_hd" if (j + r_) % 3 == 0 else "z1_wolv_h")
            tuft(k, squash @ p, d + UP * (0.25 if z < 1.8 else 1.0), slope, L * rng.uniform(0.92, 1.18), 0.12 * rng.uniform(0.92, 1.1), (0.1 if z < 2.0 else 0.05) * rng.uniform(0.7, 1.5), key, thick=0.4,
                 curl=rng.uniform(-0.08, 0.08), shape=((0, 0.6), (0.35, 1.0), (0.7, 0.7), (1, 0.08)))
    for i in range(16):  # the top of its head, combed back
        x, y = (i % 4 - 1.5) * 0.17 + 0.06 * (i // 4 % 2), 0.02 + 0.13 * (i // 4)
        tuft(k, squash @ Vector((x, y, 2.22 - 0.5 * (x * x + y * y))), (x * 0.5, 0.3, 1), (x * 0.6, 1, -0.35 - y), 0.42 * rng.uniform(0.9, 1.15), 0.12, 0.09, "z1_wolv_hd" if i % 3 == 0 else "z1_wolv_h",
             thick=0.4, curl=rng.uniform(-0.06, 0.06), shape=((0, 0.6), (0.35, 1.0), (0.7, 0.7), (1, 0.08)))
    h = Head(k, [(0.5, 0.02, 0.01, 0.01, 0.01, 2), (0.42, 0.02, 0.34, 0.26, 0.26, 2), (0.2, 0.03, 0.6, 0.42, 0.42, 2), (-0.06, 0.02, 0.66, 0.44, 0.46, 2), (-0.3, -0.03, 0.55, 0.36, 0.41, 2),
                 (-0.52, -0.1, 0.36, 0.23, 0.31, 2.1), (-0.76, -0.14, 0.27, 0.18, 0.24, 2.1), (-0.92, -0.15, 0.2, 0.14, 0.18, 2.1), (-0.98, -0.15, 0.01, 0.01, 0.01, 2)], "z1_wolv", sides=30)
    h.eye(0.285, 0.075, 0.1, "z1_brown", out=0.5, wide=0.84, pupil=0.58)
    h.blob((0, -0.96, -0.04), (0.145, 0.1, 0.1), "z1_ink", 16, 10)
    h.line([(0, -0.12), (0, -0.235)], 0.018, "z1_ink", 0.003, per=3)
    h.line([(-0.28, -0.22), (-0.15, -0.255), (0, -0.235), (0.15, -0.255), (0.28, -0.22)], 0.022, "z1_ink", 0.004)
    for s in (-1, 1):
        M = move(s * 0.53, 0.14, 0.24) @ rot("Y", s * 40) @ rot("Z", s * -8)
        h.ear(M, [(-0.17, 0), (-0.19, 0.1), (-0.13, 0.22), (0, 0.27), (0.13, 0.22), (0.19, 0.1), (0.17, 0)], "z1_wolv_ear", "z1_wolv_m", 0.1, rim=0.05)
        for j in range(13):  # pale cheeks
            a = math.radians(22 - 9 * j)
            p, n = h.hit((s * 2, 0.06 - 0.12 * (j % 2), math.sin(a) * 0.42), (-s, 0, 0))
            tuft(k, p, n, (s * 0.4, 0.6, -0.25 - 0.06 * j), 0.34, 0.085, 0.06, "z1_wolv_b", 0.4, curl=rng.uniform(-0.05, 0.05), shape=((0, 0.6), (0.35, 1.0), (0.7, 0.7), (1, 0.08)))
    h.done(move(0, -0.3, 1.98) @ rot("X", 5))


# ---------------------------------------------------------------------------
# The cougar
# ---------------------------------------------------------------------------

PALE = ((234, 218, 196), (255, 250, 238))
PAINTS2.update({
    "z1_cougar": ("marked", dict(c0=(190, 128, 74), c1=(234, 176, 114), marks=[
        ((0, -0.3, 0.42), (0.16, 0.5, 0.3), (156, 104, 66), (190, 134, 88), 0.5),
        ((0, -0.6, 0.02), (0.15, 0.4, 0.2), (150, 108, 78), (184, 138, 102), 0.45),
        *both((0.22, -0.46, 0.21), (0.1, 0.2, 0.05), (222, 186, 146), (244, 214, 178), 0.5),
        ((0, -0.5, -0.4), (0.44, 0.6, 0.18), *PALE, 0.14),
        *both((0.2, -0.66, -0.13), (0.13, 0.26, 0.12), (40, 28, 28), (62, 46, 44), 0.1),
    ])),
    "z1_cougar_f": sol((196, 134, 80), (232, 174, 114)),
    "z1_cougar_w": sol(*PALE),
    "z1_cougar_n": sol((188, 104, 96), (222, 138, 126)),
    "z1_cougar_e": sol((54, 42, 40), (84, 66, 60)),
    "z1_cougar_i": sol((228, 188, 158), (248, 216, 188)),
    "z1_jug": ("marked", dict(c0=(188, 126, 72), c1=(230, 172, 110), marks=[((0, -0.95, 0.55), (0.42, 0.6, 0.85), *PALE, 0.12)])),
})


def cougar_milk(k, rng):
    """A tall jug that is a sitting cougar, its long tail for the handle."""
    body = smooth([(0, 0), (0.58, 0), (0.74, 0.1), (0.82, 0.42), (0.76, 0.92), (0.62, 1.35), (0.57, 1.75), (0.62, 2.12), (0.7, 2.36)])
    skinned(k, k.lathe(body + [(0.72, 2.42), (0.69, 2.46), (0.62, 2.45), (0.57, 2.3), (0, 2.28)], 30, "z1_jug"))
    k.lathe([(0, 2.28), (0.6, 2.3), (0.61, 2.36), (0.3, 2.41), (0, 2.42)], 24, "milk")
    for s in (-1, 1):  # front legs and paws
        leg = curve([(s * 0.34, -0.56, 0.95), (s * 0.35, -0.76, 0.55), (s * 0.34, -0.8, 0.14)], 4)
        k.tube(leg, [0.08, 0.15, 0.17, 0.17, 0.165, 0.16, 0.155, 0.155, 0.15], "z1_cougar_f", 12)
        blob(k, (s * 0.34, -0.88, 0.12), (0.2, 0.25, 0.13), "z1_cougar_f", 14, 9)
        for j in (-1, 1):
            k.tube([(s * 0.34 + j * 0.06, -1.11, 0.17), (s * 0.34 + j * 0.065, -1.13, 0.07)], [0.012, 0.012], "z1_cougar_e", 5)
    # the tail
    tail = curve([(0.62, 0.2, 0.26), (1.02, 0.22, 0.24), (1.3, 0.2, 0.62), (1.28, 0.16, 1.2), (1.02, 0.12, 1.66), (0.8, 0.1, 2.02), (0.96, 0.08, 2.42), (1.26, 0.06, 2.5)], 6)
    n = len(tail) - 1
    cut = round(n * 0.8)
    k.tube(tail[:cut + 1], [0.15 - 0.02 * i / n for i in range(cut + 1)], "z1_cougar_f", 12)
    tail.append(tail[-1] + (tail[-1] - tail[-2]).normalized() * 0.05)
    k.tube(tail[cut:], [0.145 + 0.02 * math.sin(math.pi * i / (n - cut)) - 0.05 * (i / (n - cut)) ** 3 for i in range(n - cut)] + [0.09, 0.02], "z1_cougar_e", 12)
    k.tube([(0.5, 0.08, 1.94), (0.86, 0.1, 1.96)], [0.12, 0.12], "z1_cougar_f", 12)
    # the head
    h = Head(k, [(0.4, 0.02, 0.01, 0.01, 0.01, 2), (0.32, 0.02, 0.3, 0.26, 0.24, 2), (0.12, 0.03, 0.53, 0.42, 0.4, 2), (-0.1, 0.0, 0.57, 0.41, 0.42, 2), (-0.3, -0.05, 0.47, 0.32, 0.37, 2),
                 (-0.46, -0.11, 0.31, 0.21, 0.28, 2.1), (-0.62, -0.14, 0.24, 0.17, 0.22, 2.2), (-0.72, -0.15, 0.18, 0.14, 0.17, 2.2), (-0.75, -0.15, 0.01, 0.01, 0.01, 2)], "z1_cougar", sides=30)
    h.eye(0.235, 0.085, 0.105, "z1_green", out=0.45, wide=0.86, pupil=0.5, lid="z1_cougar_f", lid_turn=-0.12, lid_low=1.1)
    for s in (-1, 1):
        h.blob((s * 0.115, -0.68, -0.225), (0.15, 0.14, 0.115), "z1_cougar_w", 18, 11)
        M = move(s * 0.42, 0.04, 0.27) @ rot("Y", s * 32) @ rot("Z", s * -10)
        h.ear(M, [(-0.17, 0), (-0.18, 0.13), (-0.12, 0.27), (0, 0.33), (0.12, 0.27), (0.18, 0.13), (0.17, 0)], "z1_cougar_e", "z1_cougar_i", 0.1, rim=0.05)
    h.blob((0, -0.63, -0.375), (0.18, 0.14, 0.09), "z1_cougar_w", 14, 9)
    nose = [(-0.125, -0.02), (-0.1, 0.03), (0.1, 0.03), (0.125, -0.02), (0.04, -0.12), (-0.04, -0.12)]
    k.loft([[Vector((x * f, y + (0.05 if z > 0 else 0), z * f - 0.09)) for x, z in nose] for f, y in ((0.9, -0.62), (1.0, -0.78), (0.8, -0.83))], "z1_cougar_n")
    k.tube([(0, -0.815, -0.2), (0, -0.8, -0.3)], 0.014, "z1_cougar_e", 5)
    h.done(move(0, -0.4, 1.52) @ rot("X", 2) @ Matrix.Scale(1.12, 4))
    drip = curve([(-0.2, -0.46, 2.4), (-0.25, -0.67, 2.475), (-0.26, -0.7, 2.34), (-0.23, -0.6, 2.14)], 5)
    drip = drip[:-1] + [drip[-1] + Vector((0, 0.008 * j, -0.045 * j)) for j in range(5)]
    n = len(drip) - 1
    k.tube(drip, [0.09 - 0.018 * math.sin(math.pi * i / (n - 4)) if i < n - 4 else (0.1, 0.112, 0.11, 0.085, 0.03)[i - n + 4] for i in range(n + 1)], "milk", 14)


B.PAINTS.update(PAINTS2)
PAINTS.update(PAINTS2)
B.FINISH.update({key: dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.06 if paint[0] in ("hair", "marked", "ringed") else 0.2, edge_r=0.03) for key, paint in PAINTS.items()})
for dark in ("z1_wolv_h", "z1_wolv_hd", "z1_tail", "z1_bottle", "z1_ink", "z1_sock", "z1_cougar_e", "z1_wolv_m", "z1_cougar_n"):  # no pale lines on the edges of these
    B.FINISH[dark] = dict(ao_dist=0.35, ao_amt=0.45, edge_amt=0.03, edge_r=0.03)
B.FINISH["z1_shine"] = dict(ao_amt=0, edge_amt=0)

MODELS = {
    "Good_SkunkPerfume": skunk_perfume, "Good_RedFoxFur": fox_fur, "Good_BighornWool": bighorn_wool, "Good_WolverineFur": wolverine_fur, "Good_CougarMilk": cougar_milk,
}


def main():
    F.MODELS = MODELS  # for its check of the sizes
    A.MODELS = {name: F.fitted(make) for name, make in MODELS.items()}
    B.bake_object = F.bake_object
    if A.DRAFT:
        A.OUT_DIR = "/tmp/goods_w2z1"
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_GoodsW2Z1.glb")
    A.TEXTURE = "animal_items_w2z1_draft" if A.DRAFT else "animal_items_w2z1"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "animal_items_w2z1.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        F.check_sizes()
    if "--no-preview" not in sys.argv:
        A.preview()


if __name__ == "__main__":
    main()
