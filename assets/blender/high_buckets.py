"""Marina's buckets above the golden one (tiers 6 to 10), in ONE file: frost, molten, thunder,
diamond and cosmic. They match the boots and lassos of high_gear.py, whose materials and ornaments they use.

Run (Blender 5.x as a Python module):
    python assets/blender/high_buckets.py                 # atlas, export, check, previews
    python assets/blender/high_buckets.py --no-export --previews line --scale 50
Options: --no-export  --no-preview  --previews line,fill  --scale 50

Writes assets/Water/FarmPack_HighBuckets.glb (pack rules as in upgrade_shops.py). The inside and
the grip's height are those of every other bucket, because src/shared/Models/Bucket.luau puts the
water and the hand there. The inside has a plain colour that blue water stands out from.
check_shape() makes sure that nothing crosses the inside and that the water stays in the middle.

No clusters of small holes, dots or bumps on any of it (owner's request).
"""
import math
import os

import high_gear as H  # noqa: I001  (first: loads bpy and sets up the path)
import bmesh
import bpy
import market as K
import upgrade_shops as U
from market import M, box, cyl, lathe, sphere, tube
from mathutils import Vector

U.OUT = os.path.join(K.ROOT, "Water", "FarmPack_HighBuckets.glb")
ATLAS = os.path.join(K.TEX, "high_buckets_atlas.png")
KINDS = ("Frost", "Molten", "Thunder", "Diamond", "Cosmic")
SIDES = 24
TURN = 2 * math.pi
INSIDE = [(0.62, 1.24), (0.6, 1.14), (0.47, 0.1), (0, 0.1)]  # as in upgrade_shops.bucket


def wall(outline, z):
    """The outside's radius at a height."""
    for (r0, z0), (r1, z1) in zip(outline, outline[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return outline[-1][0]


def body(a, outline, cell, inner, sides=SIDES, repeat=2):
    """The pail: one closed shape, so its faces all look outwards, painted in two colours."""
    for keep_inside, c in ((False, cell), (True, inner)):
        bm = lathe(outline + INSIDE, sides, True, False)
        rows = len(outline) - 1  # rows of faces on the outside
        bm.faces.ensure_lookup_table()
        out = set(range(rows * sides)) | {len(bm.faces) - 1}  # and the bottom, which comes last
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.index in out) == keep_inside], context="FACES")
        a.add(bm, M(), c, "cyl", u_repeat=repeat)


def ring(a, r, z, thick, cell, T=None, sides=SIDES, squash=1.0):
    """A hoop round the bucket."""
    pts = [(math.cos(TURN * k / sides) * r, math.sin(TURN * k / sides) * r, 0) for k in range(sides + 1)]
    a.add(tube(pts, [(thick, thick * squash)] * (sides + 1), 8, caps=False, hint=Vector((0, 0, 1))), (T or M()) @ M(0, 0, z), cell, "cyl")


def bail(a, cell, grip, ear, thick=0.042):
    """The handle, with its grip where the hand is."""
    for sx in (-1, 1):
        a.add(cyl(0.13, 0.1, 0.13, 12, 0.03), M(sx * 0.67, 0, 1.03, ry=90 * sx), ear, "cyl")
    a.add(tube([(0.77 * math.cos(math.pi * i / 20), 0, 1.05 + 0.95 * math.sin(math.pi * i / 20)) for i in range(21)], thick, 8), M(), cell, "cyl")
    a.add(cyl(0.085, 0.085, 0.5, 12, 0.02), M(-0.25, 0, 2.0, ry=90), grip, "cyl")
    for sx in (-1, 1):
        a.add(cyl(0.105, 0.105, 0.06, 12, 0.015), M(sx * 0.25 - 0.03, 0, 2.0, ry=90), ear, "cyl")


def around(degrees, r, z):
    """A place on the wall that faces outwards along -Y of its own; -90 is the front."""
    q = math.radians(degrees)
    return M(math.cos(q) * r, math.sin(q) * r, z, rz=degrees + 90)


def frost(a):
    out = [(0.5, 0), (0.55, 0.05), (0.7, 1.12), (0.75, 1.17), (0.74, 1.25)]
    body(a, out, "ice", "frost")
    ring(a, 0.7, 1.21, 0.085, "frost")  # snow on the rim, with long icicles
    for k in range(14):
        q, h = TURN * (k + 0.5) / 14, (0.24, 0.42, 0.3, 0.5, 0.22, 0.38, 0.28)[k % 7]
        r = 0.735
        a.add(lathe([(0, 0), (0.03, h * 0.45), (0.06, h)], 8, False, True), M(math.cos(q) * r, math.sin(q) * r, 1.2 - h), "frost", "cyl")
    for d in (-90, 90):
        H.snowflake(a, around(d, 0.7, 0.58) @ M(rx=-8), 0.27)
    for d in (-150, -30, 30, 150):  # crystals growing up round the foot
        for turn, lean, h, r in ((0, 14, 0.82, 0.125), (-17, 26, 0.56, 0.105), (17, 26, 0.5, 0.105)):
            H.crystal(a, around(d + turn, 0.6, 0.0) @ M(rx=lean), r, h, "crystal" if turn else "frost")
    bail(a, "ice_deep", "frost", "ice_deep")


def molten(a):
    out = [(0.52, 0), (0.58, 0.06), (0.68, 0.5), (0.72, 1.14), (0.74, 1.25)]
    body(a, out, "magma", "coal", repeat=3)
    ring(a, 0.7, 1.215, 0.08, "lava")
    for k in range(10):  # lava runs over the rim and down
        q, h = TURN * (k + 0.3) / 10, (0.22, 0.5, 0.32, 0.62, 0.26)[k % 5]
        path = [Vector((math.cos(q) * wall(out, z), math.sin(q) * wall(out, z), z)) * 1.0 for z in (1.2, 1.2 - h * 0.4, 1.2 - h * 0.75, 1.2 - h)]
        for p in path:
            s = 1 + 0.012 / math.hypot(p.x, p.y)
            p.x, p.y = p.x * s, p.y * s
        a.add(tube(path, [0.085, 0.06, 0.058, 0.078], 8), M(), "lava", "cyl")
        a.add(sphere(0.082, 10, 7), M(*path[-1]), "lava", "cyl")
    for k in range(10):  # flames licking up from the foot
        d, size = -90 + 36 * k, (0.42, 0.3)[k % 2]
        H.flat(a, around(d, 0.635, 0.6 * size) @ M(rx=9), H.FLAME, size, 0.07, ("lava", "flame")[k % 2])
        if k % 2 == 0:
            H.flat(a, around(d, 0.675, 0.45 * size) @ M(rx=9), H.FLAME, size * 0.52, 0.06, "yellow")
    bail(a, "coal", "lava", "coal", 0.05)


def thunder(a):
    out = [(0.5, 0), (0.56, 0.05), (0.7, 0.62), (0.7, 1.1), (0.74, 1.25)]
    body(a, out, "storm", "cloud")
    ring(a, 0.565, 0.07, 0.055, "bolt")
    n = 72  # one long cloud lies on the rim
    H.cloud(a, M(), [(math.cos(TURN * k / n) * 0.77, math.sin(TURN * k / n) * 0.77, 1.17) for k in range(n + 1)], 0.15, 12, True)
    for d in (-90, 90):
        H.bolt(a, around(d, 0.755, 0.6), 0.46)
    for d in (-150, -30, 30, 150):
        H.bolt(a, around(d, 0.735, 0.55), 0.29)
    bail(a, "bolt", "cloud", "storm_deep")


def diamond(a):
    out = [(0.5, 0), (0.58, 0.07), (0.72, 0.62), (0.7, 1.12), (0.74, 1.25)]
    body(a, out, "diamond", "platinum", repeat=3)
    ring(a, 0.7, 1.215, 0.07, "platinum")
    ring(a, 0.575, 0.07, 0.055, "platinum")
    for k in range(12):  # a crown of cut stones standing on the rim, clear of the water and the handle
        d = 30 * k + 15
        H.crystal(a, around(d, 0.705, 1.16) @ M(rx=12), 0.1, (0.34, 0.44)[k % 2], "gem")
    for d in (-90, 90):
        H.gem(a, around(d, 0.74, 0.64), 0.27)
    for d in (-140, -40, 40, 140):
        H.gem(a, around(d, 0.735, 0.64), 0.15)
    bail(a, "platinum", "gem", "platinum")


def cosmic(a):
    out = [(0.46, 0), (0.55, 0.06), (0.7, 0.38), (0.735, 0.66), (0.71, 0.98), (0.74, 1.25)]
    body(a, out, "cosmic", "nebula", repeat=2)
    ring(a, 0.7, 1.215, 0.07, "comet")
    ring(a, 0.53, 0.06, 0.055, "nebula")
    tilt = M(0, 0, 0.6) @ M(ry=12)  # an orbit with a planet at either end
    ring(a, 0.89, 0, 0.032, "comet", tilt, 40)
    for d in (-48, 132):
        q = math.radians(d)
        at = tilt @ Vector((math.cos(q) * 0.89, math.sin(q) * 0.89, 0))
        a.add(sphere(0.14, 16, 10), M(*at) @ M(ry=18), "planet", "xz")
    for d in (-132, 48):
        q = math.radians(d)
        at = tilt @ Vector((math.cos(q) * 0.89, math.sin(q) * 0.89, 0))
        U.star(a, M(*at) @ M(rz=d + 90) @ M(0, -0.03, 0), 0.16, "yellow")
    for d in (-90, 90):
        U.star(a, around(d, 0.765, 0.78), 0.2, "yellow")
    bail(a, "comet", "nebula", "night")


MAKERS = dict(Frost=frost, Molten=molten, Thunder=thunder, Diamond=diamond, Cosmic=cosmic)
U.MODELS = {"Bucket_" + kind: U.single(lambda a, _T, make=make: make(a)) for kind, make in MAKERS.items()}
U.PREVIEW_PREFIX = "high_buckets"
U.SHOTS = {"line": ((1800, 860), ((0, -15.5, 5.4), (0, 0, 1.0), 43)), "fill": ((1800, 1500), ((0, -10.5, 15), (0, -0.25, 0.4), 41))}
FILLS = (0.05, 0.35, 0.7, 1.0)


def check_shape():
    U.check_inside()
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        for k in range(2):  # the game puts the middle of the model where the water is
            c = [v.co[k] for v in o.data.vertices]
            assert abs(max(c) + min(c)) < 0.02, "%s is off centre: %.3f %.3f" % (o.name, min(c), max(c))
        for v in o.data.vertices:  # the room the water moves in
            r = math.hypot(v.co.x, v.co.y)
            assert not (0.11 < v.co.z < 1.13 and r < 0.47 + 0.125 * (v.co.z - 0.1) - 0.01), (o.name, v.co)
        size = [max(v.co[k] for v in o.data.vertices) - min(v.co[k] for v in o.data.vertices) for k in range(3)]
        print("  %s: %.2f x %.2f x %.2f" % (o.name, *size))
    print("CHECK ok: nothing in the way of the water")


def layout(kind, place):
    water = bpy.data.materials.new("water")
    water.use_nodes = True
    water.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = U.srgb((92, 170, 196))
    source = {k: next(o for o in bpy.data.objects if o.name.startswith("Bucket_" + k)) for k in KINDS}

    def show(k, x, y, f, yaw=0, s=1.0):
        o = source[k].copy()
        o.name = "Shown"
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = M(x, y, 0, rz=yaw, s=s)
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=(0.94 + 0.24 * f) / 2 * s, depth=0.047 * s, location=(x, y, (0.12 + 0.96 * f) * s))
        bpy.context.object.data.materials.append(water)

    for i, k in enumerate(KINDS):
        if kind == "line":
            show(k, (i - 2) * 2.45, 0, 0.9, 24)
        else:
            for j, f in enumerate(FILLS):
                show(k, (i - 2) * 2.35, 3.3 - 2.25 * j, f)


def setup():
    H.setup()
    U.ATLAS = ATLAS


U.setup_cells = setup
U.layout = layout

if __name__ == "__main__":
    U.main()
    check_shape()
