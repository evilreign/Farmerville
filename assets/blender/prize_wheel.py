"""The prize wheel: wanted posters hanging from a spinning wagon wheel, all in ONE file.

Run (Blender 5.x as a Python module):
    python assets/blender/prize_wheel.py              # bake, export, check, preview
    python assets/blender/prize_wheel.py --draft      # small quick bake into /tmp/goods_draft
Options: --no-export (only the preview, from the last export)  --no-preview

Writes assets/Goods/FarmPack_Prizes.glb and assets/textures/prize_wheel.png. A pack like animal_items.py, whose
export it uses. The game puts the pieces together in src/client/UI/PrizeWheel.luau, with the middle of the
wheel's rim at height 0. The heights below are the ones that file uses, and check_heights() holds them to it.
"""
import math
import os
import random
import sys

import bpy  # noqa: I001
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animal_items as A  # noqa: E402
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
TAU = math.tau
sol = A.sol

RIM = 3.2  # the wheel's radius
WHEEL_BOTTOM = -0.75  # the wheel's lowest point
MOUNT_BOTTOM = -0.1  # the star's lower tip
POSTER_TOP = 0.2  # the straps go over the rim
POSTER_BOTTOM = -3.1
POSTER_OUT = 3.5  # how far from the axle a poster hangs
W, H = 2.2, 2.85  # the paper

SIZES = {  # paper, band and border, lettering
    "Big": ("sheet_l", "big", "cream"),
    "Huge": ("sheet_l", "huge", "cream"),
    "Gigantic": ("sheet_g", "gigantic", "inky"),
}

PAINTS = {
    "sheet": sol((206, 172, 118), (232, 204, 152), 1.6),
    "sheet_l": sol((244, 226, 184), (255, 243, 212), 1.6),
    "sheet_g": sol((255, 232, 158), (255, 246, 200), 1.6),
    "inky": sol((62, 38, 24), (86, 54, 34)),
    "faded": sol((128, 92, 60), (150, 110, 74)),
    "cream": sol((255, 246, 222), (255, 252, 238)),
    "big": sol((34, 98, 166), (58, 128, 196)),
    "huge": sol((112, 50, 166), (144, 80, 196)),
    "gigantic": sol((240, 172, 40), (255, 208, 84)),
    "star": sol((232, 168, 44), (255, 222, 112)),
    "star_d": sol((168, 104, 28), (206, 140, 48)),
    "strap": sol((120, 66, 36), (160, 96, 54)),
    "wheel": sol((150, 92, 52), (190, 126, 76), 3),
    "wheel_d": sol((104, 62, 38), (138, 86, 52), 3),
    "iron": sol((58, 58, 66), (96, 96, 108)),
}
B.PAINTS.update(PAINTS)
B.FINISH.update({key: dict(ao_dist=0.3, ao_amt=0.45, edge_amt=0.2, edge_r=0.03) for key in PAINTS})


# ---------------------------------------------------------------------------
# Shapes. Posters stand with the paper's top at H; the front faces -Y.
# ---------------------------------------------------------------------------

def paper(k, rng, key):
    """A sheet with worn edges, its lower corners curling forward."""
    nx, nz = 14, 18
    worn = {}

    def at(i, j, back):
        u, v = i / nx * 2 - 1, j / nz
        if (i, j) not in worn:
            edge = i in (0, nx) or j in (0, nz)
            worn[i, j] = (rng.uniform(-0.05, 0.02) if edge else 0, rng.uniform(-0.05, 0.02) if edge else 0)
        dx, dz = worn[i, j]
        x = u * (W / 2 + dx)
        z = v * H - (dz if j == 0 else -dz if j == nz else 0)
        low = max(0, 1 - v / 0.24)
        curl = 0.3 * low * low * abs(u) ** 2.5 + 0.06 * max(0, abs(u) - 0.86) / 0.14
        return Vector((x * (1 - 0.05 * low * abs(u)), -curl + (0.035 if back else 0), z + curl * 0.35))
    fronts = [[at(i, j, False) for i in range(nx + 1)] for j in range(nz + 1)]
    backs = [[at(i, j, True) for i in range(nx + 1)] for j in range(nz + 1)]
    k.loft([f + b[::-1] for f, b in zip(fronts, backs)], key, caps=False)
    for row in (0, nz):  # close the top and bottom edges
        for i in range(nx):
            k.loft([[fronts[row][i], fronts[row][i + 1]], [backs[row][i], backs[row][i + 1]]], key, caps=False, closed=False)


def words(k, text, key, at, height, width, deep=0.035):
    """Raised lettering on the front, no wider than `width`."""
    cu = bpy.data.curves.new("words", "FONT")
    cu.body, cu.font = text, bpy.data.fonts.load(FONT, check_existing=True)
    cu.align_x, cu.resolution_u, cu.extrude = "CENTER", 2, 0.02
    o = bpy.data.objects.new("words", cu)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
    sx = min(width / (hi[0] - lo[0]), 1.15 * height / (hi[1] - lo[1]))
    me.transform(Matrix.Translation(at) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Diagonal((sx, height / (hi[1] - lo[1]), deep / 0.04, 1))
                 @ Matrix.Translation([-(a + b) / 2 for a, b in zip(lo, hi)]))
    slot = k.mi(key)
    me.materials.clear()
    before = set(k.bm.faces)
    k.bm.from_mesh(me)
    for f in set(k.bm.faces) - before:
        f.material_index = slot
    bpy.data.meshes.remove(me)


def star(k, at, r, key, points=5, inner=0.45, deep=0.08, turn=0.0):
    """A star facing the front, its middle raised."""
    x, y, z = at
    rim = []
    for i in range(points * 2):
        a, q = math.pi / 2 + turn + math.pi * i / points, r if i % 2 == 0 else r * inner
        rim.append((math.cos(a) * q, math.sin(a) * q))
    k.loft([[(x + a * f, y - d, z + b * f) for a, b in rim] for f, d in ((1, -deep * 0.5), (1, 0), (0.12, deep))], key)


def straps(k):
    """Two leather straps, over the rim and down behind it."""
    top = POSTER_TOP - POSTER_BOTTOM - 0.02
    for s in (-1, 1):
        x = s * 0.62
        k.box((0.2, 0.04, top - H + 0.2), (x, -0.035, (top + H - 0.2) / 2), "strap", 0)
        k.box((0.2, 0.56, 0.04), (x, 0.225, top), "strap", 0)
        k.box((0.2, 0.04, 0.35), (x, 0.49, top - 0.175), "strap", 0)
        A.ball(k, 0.07, (x, -0.075, H - 0.1), "star", 8, 5)


def border(k, key, inset, w, y=-0.012):
    a, lo, hi = W / 2 - inset, inset + 0.36, H - inset
    for s in (-1, 1):
        k.box((w, 0.03, hi - lo), (s * a, y, (lo + hi) / 2), key, 0)
    for z in (lo, hi):
        k.box((a * 2 + w, 0.03, w), (0, y, z), key, 0)


def poster_plain(k, rng):
    paper(k, rng, "sheet")
    border(k, "faded", 0.13, 0.035)
    words(k, "WANTED", "inky", (0, -0.02, H - 0.47), 0.4, W - 0.44)
    for z, w in ((0.7, 1.3), (0.58, 0.9)):  # small print
        k.box((w, 0.03, 0.045), (0, -0.012, z), "faded", 0)
    straps(k)


def poster_sized(size):
    sheet, band, letters = SIZES[size]

    def make(k, rng):
        paper(k, rng, sheet)
        border(k, band, 0.12, 0.12)
        k.box((W - 0.12, 0.06, 0.68), (0, -0.02, H - 0.44), band, 0.02)
        words(k, size.upper(), letters, (0, -0.07, H - 0.44), 0.44, W - 0.38)
        for s in (-1, 1):
            star(k, (s * 0.72, -0.03, 0.72), 0.2, "star")
        straps(k)
    return make


def wheel(k, rng):
    """A wagon wheel lying flat: iron tyre, wooden rim, eight spokes."""
    k.lathe([(RIM - 0.2, -0.13), (RIM + 0.08, -0.13), (RIM + 0.08, 0.13), (RIM - 0.2, 0.13)], 40, "wheel", closed=True)
    k.lathe([(RIM + 0.07, -0.15), (RIM + 0.14, -0.15), (RIM + 0.14, 0.15), (RIM + 0.07, 0.15)], 40, "iron", closed=True)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        c, s = math.cos(a), math.sin(a)
        k.tube([(c * q, s * q, 0) for q in (0.4, 0.9, 1.7, 2.5, RIM - 0.1)], [0.1, 0.15, 0.12, 0.1, 0.12], "wheel_d", 8)
        k.cyl(0.05, 0.05, (c * (RIM - 0.05), s * (RIM - 0.05), 0.12), "iron", 6)
    k.lathe([(0, -0.42), (0.34, -0.4), (0.5, -0.2), (0.5, 0.2), (0.36, 0.42), (0, 0.44)], 18, "wheel")
    for z in (-0.3, 0.22):
        k.lathe([(0.4, z), (0.52, z), (0.52, z + 0.1), (0.4, z + 0.1)], 18, "iron", closed=True)
    k.lathe([(0, WHEEL_BOTTOM), (0.1, WHEEL_BOTTOM + 0.06), (0.12, -0.6), (0.07, -0.5), (0.2, -0.4)], 12, "star")


def mount(k, rng):
    """What stays still: the pole it hangs from, and a beam with a sheriff's star over the poster that counts. The
    beam is the same at both ends, so the pole is the middle of the model."""
    k.lathe([(0.17, 0.42), (0.17, 5.4)], 10, "wheel_d")
    for z in (0.44, 1.35):
        k.lathe([(0.15, z), (0.25, z), (0.25, z + 0.12), (0.15, z + 0.12)], 12, "iron", closed=True)
    reach = POSTER_OUT + 0.35
    k.box((0.34, reach * 2, 0.34), (0, 0, 1.1), "wheel", 0.05)
    for s in (-1, 1):
        k.box((0.42, 0.14, 0.42), (0, s * (reach - 0.45), 1.1), "iron", 0.02)
        k.tube([(0, s * 0.15, 2.3), (0, s * 1.9, 1.24)], 0.07, "iron", 6)
    r = 0.78
    middle = MOUNT_BOTTOM + r + 0.08
    y = -reach - 0.1
    star(k, (0, y, middle), r, "star", 6, 0.52, 0.16)
    k.lathe([(0.33, 0.0), (0.36, 0.06), (0.3, 0.1), (0, 0.1)], 20, "star_d", M=Matrix.Translation((0, y - 0.06, middle)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    star(k, (0, y - 0.17, middle), 0.24, "star", 5, 0.45, 0.06)
    for i in range(6):
        a = math.pi / 2 + TAU * i / 6
        A.ball(k, 0.1, (math.cos(a) * r * 0.98, y - 0.01, middle + math.sin(a) * r * 0.98), "star", 10, 7)
    k.box((0.5, 0.2, 0.5), (0, reach + 0.21, 1.1), "iron", 0.04)  # the far end


MODELS = {"Prize_Wheel": wheel, "Prize_Mount": mount, "Prize_PosterPlain": poster_plain}
MODELS.update({"Prize_Poster" + size: poster_sized(size) for size in SIZES})


# ---------------------------------------------------------------------------
# The pack
# ---------------------------------------------------------------------------

def check_heights():
    """The game trusts these: where each piece ends, and that its axle is in the middle."""
    SA.clear_scene()
    bpy.ops.import_scene.gltf(filepath=A.OUT)
    for name in MODELS:
        o = bpy.data.objects[name + "__Body"]
        lo = [min(c[i] for c in o.bound_box) for i in range(3)]
        hi = [max(c[i] for c in o.bound_box) for i in range(3)]
        print(name, [round(v, 2) for v in lo], [round(v, 2) for v in hi])
        if "Poster" in name:
            assert abs(hi[2] - lo[2] - (POSTER_TOP - POSTER_BOTTOM)) < 0.08, name
        else:
            assert abs(lo[1] + hi[1]) < 0.12, name
    size = bpy.data.objects["Prize_Wheel__Body"].dimensions
    assert abs(size.z - 0.44 + WHEEL_BOTTOM) < 0.05, size


def preview():
    """The wheel put together as the game does it, seen from where the game looks."""
    SA.clear_scene()
    SA.setup_preview_scene((1200, 860), 8 if A.DRAFT else 48)
    sc = bpy.context.scene
    sc.render.threads = 4
    sun = bpy.data.objects["Sun"]
    sun.rotation_euler, sun.data.energy = (math.radians(48), 0, math.radians(-24)), 3.4
    bpy.data.objects.remove(bpy.data.objects["Ground"])
    sc.world.node_tree.links.clear()
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = SA.srgb((150, 186, 206))
    bg.inputs["Strength"].default_value = 1.2
    bpy.ops.import_scene.gltf(filepath=A.OUT)
    made = {name: bpy.data.objects[name + "__Body"] for name in MODELS}
    bpy.ops.import_scene.gltf(filepath=os.path.join(SA.ROOT, "Goods", "FarmPack_GoodsMilkFarm.glb"))
    milk = bpy.data.objects["Good_CowMilk__Body"]
    for o in list(sc.objects):
        if o.type == "MESH":
            o.hide_render = True

    def put(o, m):
        c = o.copy()
        c.hide_render = False
        SA.link_obj(c)
        c.matrix_world = m
    put(made["Prize_Wheel"], Matrix.Translation((0, 0, WHEEL_BOTTOM)) @ Matrix.Rotation(0.1, 4, "Z"))
    put(made["Prize_Mount"], Matrix.Translation((0, 0, MOUNT_BOTTOM)))
    kinds = ["Huge", "Plain", "Gigantic", "Plain", "Big", "Plain", "Huge", "Plain"]
    for i, kind in enumerate(kinds):
        turn = Matrix.Rotation(TAU * i / 8 + 0.06, 4, "Z")
        put(made["Prize_Poster" + kind], turn @ Matrix.Translation((0, -POSTER_OUT, POSTER_BOTTOM)))
        s = 0.36 if kind == "Plain" else 0.48
        put(milk, turn @ Matrix.Translation((0, -POSTER_OUT - 0.42, POSTER_BOTTOM + 1.42 - 1.45 * s)) @ Matrix.Scale(s, 4))
    field = bpy.data.materials.new("field")
    field.use_nodes = True
    field.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SA.srgb((132, 176, 98))
    me = bpy.data.meshes.new("Wall")
    me.from_pydata([(-90, 60, -90), (90, 60, -90), (90, 60, 90), (-90, 60, 90)], [], [(0, 1, 2, 3)])
    me.materials.append(field)
    SA.link_obj(bpy.data.objects.new("Wall", me))
    cam = bpy.data.cameras.new("Cam")
    cam.angle = math.radians(30)
    co = bpy.data.objects.new("Cam", cam)
    co.location = (0, -20.5, 3.2)
    co.rotation_euler = (Vector((0, 0, -0.75)) - co.location).to_track_quat("-Z", "Y").to_euler()
    SA.link_obj(co)
    sc.camera = co
    sc.render.film_transparent = False
    sc.render.filepath = A.PREVIEW
    bpy.ops.render.render(write_still=True)
    print("preview", A.PREVIEW)


def main():
    A.MODELS = MODELS
    A.OUT = os.path.join(A.OUT_DIR, "FarmPack_Prizes.glb")
    A.TEXTURE = "prize_wheel_draft" if A.DRAFT else "prize_wheel"
    A.PREVIEW = os.path.join(A.OUT_DIR if A.DRAFT else SA.PREV, "prize_wheel.png")
    if "--no-export" not in sys.argv:
        A.export()
        A.check()
        check_heights()
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
