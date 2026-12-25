"""Dusty's gear as the player uses it: boots to wear and lassos to throw, in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/worn_gear.py                      # texture, export, check, shapes, previews
    python assets/blender/worn_gear.py --no-export --previews boots
Options: --no-export  --no-preview  --previews boots,lassos

Writes assets/Shops/FarmPack_Worn.glb (pack rules as in upgrade_shops.py: every mesh is
called <Model>__<Part>, the models stand in one row along +X in alphabetical order) and
src/shared/Models/WornShapes.luau, the size and place of every boot mesh.

Gear_Worn_2..6    a pair of boots. FootL/FootR go on the feet and ShaftL/ShaftR on the lower
                  legs, so the ankles bend. Modelled round a Roblox block leg: foot
                  1 x 0.3 x 1, lower leg 1 x 1.2 x 1 on top of it, both centred on the
                  origin, front at Blender -Y. The game stretches them to the player's legs.
                  (Tier 1, Worn Sneakers, is what the avatar already wears.)
Lasso_Rope_1..6   as Lasso_Rope and Lasso_Loop in lasso.py (same size, axes and honda), in
Lasso_Loop_1..6   each lasso's own colours. The strands make one whole turn per stud, so a
                  two-coloured rope still meets end to end.
Lasso_Coil_1..6   the spare rope in the fist: loops hanging in the YZ plane from the binding
                  at the top, where the hand grips.

The boots use the shop's atlas and the ropes assets/textures/Lasso_Tiers.png: one column per
colour, each tiling along the rope.
"""
import argparse
import math
import os
import sys

import bpy  # noqa: I001
import numpy as np
from mathutils import Vector
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lasso as L  # noqa: E402
import market as K  # noqa: E402
import upgrade_shops as U  # noqa: E402
from market import M, Acc, box, cyl, prism, tube  # noqa: E402
from small_assets import srgb, tex_material, tri_count  # noqa: E402

U.OUT = os.path.join(K.ROOT, "Shops", "FarmPack_Worn.glb")
SHAPES = os.path.normpath(os.path.join(HERE, "..", "..", "src", "shared", "Models", "WornShapes.luau"))
ROPES = os.path.join(K.TEX, "Lasso_Tiers.png")

# ---------------------------------------------------------------------------
# Rope texture
# ---------------------------------------------------------------------------

# colour, how strongly the fibres show
COLOURS = {
    "old": ((150, 132, 104), 1.25),
    "manila": ((206, 164, 98), 1.0),
    "cream": ((238, 218, 172), 0.8),
    "red": ((186, 50, 42), 0.9),
    "leather": ((132, 78, 44), 0.75),
    "dark": ((70, 42, 30), 0.7),
    "silver": ((178, 188, 204), 0.8),
    "blue": ((44, 72, 140), 0.8),
    "gold": ((244, 190, 62), 0.75),
}
COLUMN = 1024 // len(COLOURS)


def paint_ropes():
    """The hemp of Lasso_Rope.png in every colour, side by side."""
    hemp = Image.open(L.TEX_PATH).convert("L").resize((COLUMN, L.TEX_H), Image.LANCZOS)
    grey = np.asarray(hemp, np.float32)
    grey = (grey / np.percentile(grey, 72))[..., None]
    columns = [np.clip(np.array(c, np.float32) * grey ** k, 0, 255) for c, k in COLOURS.values()]
    Image.fromarray(np.concatenate(columns, 1).astype(np.uint8)).save(ROPES)


def column(*names):
    """The texture columns of a rope's three strands (one name: all the same)."""
    at = [list(COLOURS).index(n) for n in names]
    return lambda strand, u: (at[strand % len(at)] + u) / len(COLOURS)


def rope_mat():
    return bpy.data.materials.get("lasso_tiers") or tex_material("lasso_tiers", ROPES, rough=0.9)


# strands, honda eye, bindings, star on the coil
LASSOS = [
    (("old",), "old", "old", None),
    (("manila",), "manila", "leather", None),
    (("red", "cream", "cream"), "leather", "red", None),
    (("leather", "dark", "leather"), "dark", "dark", None),
    (("silver", "silver", "blue"), "silver", "blue", "silver"),
    (("gold", "gold", "cream"), "gold", "red", "gold"),
]
TURN = 2 * math.pi


def rope(name, tier):
    return L.make_rope(name, rope_mat(), TURN, column(*LASSOS[tier - 1][0]))


def loop(name, tier):
    strands, eye, bind, _ = LASSOS[tier - 1]
    return L.make_loop(name, rope_mat(), TURN, column(*strands), column(eye), column(bind))[0]


def tint(bm_acc, bm, T, cell):
    """Adds a plain-coloured shape: a patch of one rope column round its brightest yarn."""
    bm.normal_update()
    bm.transform(T)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uvl].uv = (cell(0, 0.42 + 0.16 * (lp.vert.co.z % 1)), 0.5 + 0.1 * lp.vert.co.y)
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    bm_acc.bm.from_mesh(me)
    bpy.data.meshes.remove(me)


COIL_R = 0.4


def coil(name, tier):
    strands, _, bind, star = LASSOS[tier - 1]
    loops, thick, n = 3, 0.6, 30
    m = L.Mesh()
    pts = []
    for i in range(n * loops + 1):
        t = i / n
        ang = TURN * t
        r = COIL_R + 0.045 * math.sin(2.3 * t * math.pi) + 0.02 * t
        pts.append(Vector(((t - loops / 2) * 0.1, math.sin(ang) * r, math.cos(ang) * r - COIL_R)))
    frames, s = [], [0.0]
    for i, p in enumerate(pts):
        T = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        B = (Vector((1, 0, 0)) - T * T.x).normalized()
        frames.append((T, B.cross(T), B))
        if i:
            s.append(s[-1] + (p - pts[i - 1]).length)
    L.sweep(m, pts, frames, s, scale=thick, sides=5, twist=TURN * 1.6, cap_start=True, cap_end=True, cell=column(*strands))
    ropes = m.build("coil", rope_mat())
    a = Acc()
    a.bm.from_mesh(ropes.data)
    bpy.data.objects.remove(ropes)
    for k in (-1, 0, 1):  # the binding the fist closes on
        ang = k * 0.2
        T = M(0, math.sin(ang) * COIL_R, math.cos(ang) * COIL_R - COIL_R, rx=90 - math.degrees(ang))
        band = tube([(math.cos(q) * 0.21, math.sin(q) * 0.105, 0) for q in [TURN * i / 14 for i in range(15)]], 0.034, 5, hint=Vector((0, 0, 1)))
        tint(a, band, T, column(bind))
    if star:
        for side in (-1, 1):
            pts2 = [(math.sin(math.pi * k / 5) * (0.13 if k % 2 == 0 else 0.06), math.cos(math.pi * k / 5) * (0.13 if k % 2 == 0 else 0.06)) for k in range(10)]
            tint(a, prism(pts2, 0.05, 0.012), M(side * 0.2, 0, -2 * COIL_R + 0.03, rz=90), column(star))
    return a.build(name, rope_mat())


# ---------------------------------------------------------------------------
# Boots
# ---------------------------------------------------------------------------

FOOT = 0.3   # height of the foot under the lower leg
LEG = 1.2

# shaft height (of the lower leg), shaft, foot, trim, sole
BOOTS = {
    2: (0.86, "green_paint", "green_paint", "yellow", "charcoal"),
    3: (0.5, "leather", "leather", "yellow", "wood_dark"),
    4: (0.88, "leather_dark", "leather", "cream", "wood_dark"),
    5: (0.88, "navy", "navy", "silver", "charcoal"),
    6: (0.88, "white", "white", "gold", "gold"),
}


def rounded(half, corner, n=3):
    """Outline of a leg seen from above: a square with round corners."""
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(n + 1):
            q = math.radians(a0 + 90 * k / n)
            out.append((sx * (half - corner) + math.cos(q) * corner, sy * (half - corner) + math.sin(q) * corner))
    return out


def loft(layers):
    """Walls through outlines [(outline, z)], closed at both ends."""
    import bmesh
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z if not callable(z) else z(x, y))) for x, y in o] for o, z in layers]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def side_view(rows):
    """Loft of cross-sections along the foot: [(y, half width, bottom, top)], back to front."""
    import bmesh
    bm = bmesh.new()
    rings = []
    for y, w, z0, z1 in rows:
        c, h = (z0 + z1) / 2, (z1 - z0) / 2
        ring = []
        for k in range(16):
            q = TURN * (k + 0.5) / 16
            cx, cz = math.cos(q), math.sin(q)
            # between a circle and a box, so it closes round a square foot
            e = 0.42
            ring.append(bm.verts.new((math.copysign(abs(cx) ** e, cx) * w, y, c + math.copysign(abs(cz) ** e, cz) * h)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(16):
            bm.faces.new((a[k], b[k], b[(k + 1) % 16], a[(k + 1) % 16]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def foot(a, tier, side):
    _, _, cell, trim, sole = BOOTS[tier]
    cowboy = tier >= 4
    toe = -0.98 if cowboy else -0.8
    # the foot, high at the ankle and low at the toe
    end = [(-0.66, 0.4, 0.0, 0.32), (-0.84, 0.27, 0.0, 0.25), (toe, 0.1, 0.03, 0.17)] if cowboy else [(-0.68, 0.47, 0.0, 0.36), (toe, 0.34, 0.02, 0.26)]
    a.add(side_view([(0.59, 0.42, 0.02, 0.44), (0.54, 0.55, 0.0, 0.52), (0.1, 0.57, 0.0, 0.54), (-0.36, 0.57, 0.0, 0.5), (-0.53, 0.55, 0.0, 0.42)] + end), M(), cell, "cyl")
    # welt all round, and a heel block
    def welt(grow):
        return side_view([(0.62 + grow, 0.44, -0.035, 0.075), (0.57, 0.585 + grow, -0.035, 0.08), (-0.5, 0.6 + grow, -0.035, 0.08)]
                         + [(y - (0.04 if i == len(end) - 1 else 0), w + 0.045 + grow, -0.035, 0.08) for i, (y, w, _, _) in enumerate(end)])
    a.add(welt(0.0), M(), sole, "cyl")
    a.add(box(1.24, 0.5, 0.2 if cowboy else 0.13, 0.03), M(0, 0.4, 0.065 if cowboy else 0.03), sole)
    if tier == 2:  # a rubber toe cap
        a.add(side_view([(-0.52, 0.585, 0.02, 0.2), (-0.7, 0.49, 0.02, 0.2), (toe - 0.025, 0.36, 0.02, 0.17)]), M(), trim, "cyl")
    if cowboy:  # stitched toe: two rows of cord over the vamp
        for k in range(2):
            y = -0.56 - 0.13 * k
            w, top = (0.44, 0.385) if k == 0 else (0.37, 0.325)
            a.add(tube([(-w, y + 0.12, top - 0.2), (-w * 0.6, y, top - 0.035), (0, y - 0.07, top - 0.01), (w * 0.6, y, top - 0.035), (w, y + 0.12, top - 0.2)], 0.022, 5), M(), trim, "cyl")
    if tier == 5:  # spurs
        for sx in (-1, 1):
            a.add(tube([(sx * 0.6, -0.12, 0.36), (sx * 0.62, 0.3, 0.33), (sx * 0.42, 0.63, 0.33), (0, 0.68, 0.33)], 0.045, 6), M(), "silver", "cyl")
        a.add(tube([(0, 0.66, 0.33), (0, 0.84, 0.36)], 0.05, 6), M(), "silver", "cyl")
        U.star(a, M(0, 0.92, 0.37, rz=90), 0.17, "silver")
        for sx in (-1, 1):
            a.add(cyl(0.08, 0.08, 0.05, 10, 0.01), M(sx * 0.6, -0.12, 0.36, ry=90 * sx), "gold", "cyl")


def shaft(a, tier, side):
    height, cell, _, trim, sole = BOOTS[tier]
    cowboy = tier >= 4
    z0, top = FOOT - 0.02, FOOT + LEG * height
    oval = lambda g: rounded(0.565 + g, 0.15 + g)  # noqa: E731
    if cowboy:  # the top dips in the middle of the front and back... and rises at the sides
        def rim(up):
            return lambda x, y: top + up + 0.13 * (abs(x) / 0.6) ** 2 - 0.13 * max(0.0, 1 - abs(x) / 0.3) * (abs(y) / 0.6)
    else:
        def rim(up):
            return lambda x, y: top + up
    a.add(loft([(oval(-0.02), z0), (oval(-0.01), z0 + 0.18), (oval(0.0), z0 + (top - z0) * 0.5), (oval(0.05), rim(-0.05)), (oval(0.05), rim(0.0))]), M(), cell, "cyl")
    # trim round the rim
    edge = [(x, y, rim(0.0)(x, y)) for x, y in oval(0.045)]
    a.add(tube(edge + edge[:1], 0.055, 6, hint=Vector((0, 0, 1)), caps=False), M(), trim, "cyl")
    if tier == 2:  # a band at the ankle
        ring = [(x, y, z0 + 0.24) for x, y in oval(0.01)]
        a.add(tube(ring + ring[:1], 0.045, 6, hint=Vector((0, 0, 1)), caps=False), M(), trim, "cyl")
    if tier == 3:  # laces, and a padded tongue behind them
        a.add(box(0.44, 0.08, top - z0 - 0.02, 0.03), M(0, -0.575, (z0 + top) / 2 + 0.05), "leather_dark")
        for k in range(4):
            z = z0 + 0.12 + k * 0.14
            for sx in (-1, 1):
                a.add(tube([(-0.2 * sx, -0.625, z), (0.2 * sx, -0.625, z + 0.12)], 0.028, 5), M(), trim, "cyl")
                a.add(cyl(0.045, 0.045, 0.04, 8, 0.01), M(0.2 * sx, -0.6, z, rx=90), "iron", "cyl")
    if cowboy:
        for sx in (-1, 1):
            # pull straps
            a.add(box(0.05, 0.26, 0.36, 0.02), M(sx * 0.645, 0, top - 0.02), trim)
            # scrolls of stitching either side of the star, on the front and the sides
            curl = [(sx * (0.2 + 0.16 * math.sin(q)), -0.6 + 0.02 * abs(math.sin(q)), z0 + 0.24 + 0.42 * q / math.pi) for q in [math.pi * i / 10 for i in range(11)]]
            a.add(tube(curl, 0.024, 5), M(), trim, "cyl")
            line = [(sx * (0.585 + 0.012 * i / 6), 0.25 * math.cos(math.pi * i / 6), z0 + 0.2 + 0.09 * i) for i in range(7)]
            a.add(tube(line, 0.024, 5), M(), trim, "cyl")
        U.star(a, M(0, -0.62, z0 + 0.52), 0.2, trim)
    if tier == 6:  # a wing on the outside of the ankle
        for k in range(5):
            size, up = 0.86 - 0.13 * k, 48 - 19 * k
            pts = [(0, -0.085), (size * 0.6, -0.12), (size, 0.03), (size * 0.55, 0.12), (0, 0.085)]
            a.add(prism(pts, 0.07, 0.02), M(side * (0.64 + 0.012 * (k % 2)), -0.12, z0 + 0.42 - 0.075 * k, rz=90 + side * -16, ry=-up), ["gold", "yellow"][k % 2], "xz", back_ny=2)


def boots(name, tier):
    out = []
    for letter, side in (("L", -1), ("R", 1)):  # the player's own left is at -X seen from behind (front is -Y)
        # Seen from the front the wearer's left leg is on the +X side.
        for part, make in (("Foot", foot), ("Shaft", shaft)):
            a = Acc()
            make(a, tier, -side)
            ob = a.build("%s__%s%s" % (name, part, letter), U.atlas_mat())
            ob.location.x = -side * 0.8
            out.append(ob)
    return out


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------

def one(make, tier):
    return lambda name: [make(name + "__Body", tier)]


MODELS = {"Gear_Worn_%d" % t: (lambda name, t=t: boots(name, t)) for t in BOOTS}
for t in range(1, 7):
    MODELS["Lasso_Rope_%d" % t] = one(rope, t)
    MODELS["Lasso_Loop_%d" % t] = one(loop, t)
    MODELS["Lasso_Coil_%d" % t] = one(coil, t)


def bounds(ob):
    co = np.array([tuple(v.co) for v in ob.data.vertices])
    return co.min(0), co.max(0)


def export():
    U.fresh()
    everything, x, shapes = [], 0.0, {}
    for name in sorted(MODELS):
        objs = MODELS[name](name)
        for o in objs:
            o.data.name = o.name
            lo, hi = bounds(o)
            c, d = (lo + hi) / 2, hi - lo
            # Blender (x, y, z) is Roblox (x, z, -y)
            shapes.setdefault(name, {})[o.name.split("__")[1]] = (c[0], c[2], -c[1], d[0], d[2], d[1])
        lows = [bounds(o)[0][0] + o.location.x for o in objs]
        highs = [bounds(o)[1][0] + o.location.x for o in objs]
        for o in objs:
            o.location.x += x - min(lows)
            o.location.z = -min(bounds(p)[0][2] for p in objs)
        x += max(highs) - min(lows) + 2.0
        everything += objs
        print("%-14s %s" % (name, {o.name.split("__")[1]: tri_count(o) for o in objs}))
    bpy.context.scene.name = "FarmPack_Worn"
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=U.OUT, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported %s: %d meshes, %.1f MB" % (U.OUT, len(everything), os.path.getsize(U.OUT) / 1e6))
    write_shapes(shapes)


def write_shapes(shapes):
    row = lambda v: "{ " + ", ".join("%g" % round(n, 3) for n in v) + " }"  # noqa: E731
    out = ["--!strict", "-- Written by assets/blender/worn_gear.py. Don't edit by hand.",
           "-- Every boot mesh in FarmPack_Worn: { middle x, y, z, size x, y, z } in studs. The sole",
           "-- is at Y = 0 and the toe points to +Z. They fit a foot of FOOT with a lower leg of LEG on it.",
           "return {", "\tFOOT = Vector3.new(1, %g, 1)," % FOOT, "\tLEG = Vector3.new(1, %g, 1)," % LEG, "\tBOOTS = {"]
    for name in sorted(shapes):
        if name.startswith("Gear_"):
            out.append("\t\t[%s] = {" % name.rsplit("_", 1)[1])
            out += ["\t\t\t%s = %s," % (part, row(v)) for part, v in sorted(shapes[name].items())]
            out.append("\t\t},")
    out += ["\t} :: { [number]: { [string]: { number } } },", "}", ""]
    with open(SHAPES, "w") as f:
        f.write("\n".join(out))


def check():
    import json
    d = open(U.OUT, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    at = {}
    for n in js["nodes"]:
        mesh = js["meshes"][n["mesh"]]
        assert mesh["name"] == n["name"] and "__" in n["name"], n
        assert len(mesh["primitives"]) == 1, n["name"]
        tris = js["accessors"][mesh["primitives"][0]["indices"]]["count"] // 3
        assert tris < 10000, (n["name"], tris)
        at.setdefault(n["name"].split("__")[0], n.get("translation", [0])[0])
    assert sorted(at, key=at.get) == sorted(MODELS), at
    assert len(js["images"]) == 2, js["images"]
    print("CHECK ok: %d models, 2 textures" % len(at))


# ---------------------------------------------------------------------------
# Previews (from the exported file, so they show what Studio gets)
# ---------------------------------------------------------------------------

def dummy(x, skin=(236, 190, 150), jeans=(70, 96, 150), y=0.0):
    """The legs of a Roblox block avatar, to see the boots on."""
    for sx in (-0.5, 0.5):
        for size, z, c in (((1, 1, FOOT), FOOT / 2, skin), ((1, 1, LEG), FOOT + LEG / 2, jeans), ((1, 1, 0.9), FOOT + LEG + 0.45, jeans)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x + sx * 1.02, y, z))
            o = bpy.context.active_object
            o.scale = size
            m = bpy.data.materials.new("dummy")
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb(c)
            o.data.materials.append(m)


def preview(kind):
    U.fresh()
    K.setup_preview_scene({"boots": (1700, 950), "lassos": (1700, 900)}[kind], 32)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=U.OUT)
    parts = {}
    for o in set(bpy.data.objects) - before:
        parts.setdefault(o.name.split("__")[0], {})[o.name.split("__")[1]] = o
    shown = set()

    def put(o, T):
        # the importer already turned the mesh back to Blender's axes
        o.matrix_world = T
        shown.add(o)

    if kind == "boots":
        for row, yaw in ((0, 25), (1, 205)):
            for t in BOOTS:
                x, y = (t - 4) * 3.3, row * 4.2
                for part, o in parts["Gear_Worn_%d" % t].items():
                    sx = 0.51 if part.endswith("L") else -0.51  # from the front the left leg is at +X
                    put(o if row == 0 else copy(o), M(x, y, 0, rz=yaw) @ M(sx))
                n0 = set(bpy.data.objects)
                dummy(0)
                bpy.context.view_layer.update()
                for o in set(bpy.data.objects) - n0:
                    o.matrix_world = M(x, y, 0, rz=yaw) @ o.matrix_world
                    shown.add(o)
        cam = ((0, -17, 7.5), (0, 1.3, 0.9), 38)
    else:
        for t in range(1, 7):
            x = (t - 3.5) * 2.7
            put(parts["Lasso_Coil_%d" % t]["Body"], M(x, 1.6, 2.3, rz=60))
            put(parts["Lasso_Loop_%d" % t]["Body"], M(x, 0, 0.12))
            tip = L.loop_tip()[2]
            for k in range(3):
                o = parts["Lasso_Rope_%d" % t]["Body"]
                # the main line, coming towards the camera from a second noose turned round
                put(o if k == 0 else copy(o), M(x - 0.6, -1.9 - k, 0.12))
        cam = ((0, -13, 8.5), (0, -0.6, 0.7), 31)
    for d in parts.values():
        for o in d.values():
            if o not in shown:
                o.hide_render = True
    K.render(os.path.join(K.PREV, "worn_%s.png" % kind), *cam)


def copy(o):
    c = o.copy()
    bpy.context.scene.collection.objects.link(c)
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", default="boots,lassos")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    o = ap.parse_args()
    U.setup_cells()
    if not o.no_export:
        paint_ropes()
        export()
        check()
    if not o.no_preview:
        for kind in o.previews.split(","):
            preview(kind)


if __name__ == "__main__":
    main()
