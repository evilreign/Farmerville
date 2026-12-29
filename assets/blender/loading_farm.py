"""The pictures of the farm loading screen (src/shared/LoadingScreen.luau).

Run (Blender 5.x as a Python module):
    python assets/blender/loading_farm.py                  # everything -> assets/UI/Loading/*.png
    python assets/blender/loading_farm.py --only Farm      # some of them
    python assets/blender/loading_farm.py --fast           # small and rough, for iteration

  Farm      the farm in the morning, seen through its gate (rendered at 3840 x 2160, saved at
            1024 x 576: it is there first). The windmill has no blades here; where they go is
            printed, for BLADES in LoadingScreen.luau
  Farm_1..4, Farm4K_1..12   the same at 2048 x 1152 and at 3840 x 2160, for small and large
            screens. In pieces, row by row, because Roblox makes a picture over 1024 smaller
  Blades    the windmill's blades (1024 x 1024), which turn in the game
  Sign_1, 2 the sign's left and right half (768 x 320 each), for large screens
  Chicken   a walking chicken, 8 pictures in 4 x 2 (1024 x 512)

Screens cut the sides or the top and bottom off, so what matters stays within the middle 75%
of its width and 80% of its height, and the lane at the bottom is where the game puts its sign.
Built out of the game's own models, but for the barn and the silo. The letters on the gate are
in Rye (Open Font License, github.com/google/fonts/tree/main/ofl/rye): put Rye-Regular.ttf
at /tmp/Rye.ttf, or give its place in RYE.
"""
import math
import os
import random
import subprocess
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector, noise
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portal_menu as pm  # noqa: E402
from portal_menu import add, animal, camera, flat, material, place, puff, render, scatter, srgb, sun  # noqa: E402

pm.OUT = os.path.join(pm.ASSETS, "UI", "Loading")
RYE = os.environ.get("RYE", "/tmp/Rye.ttf")
FULL = (3840, 2160)
MILL = (31, 58)  # where the windmill stands


def lane(y):
    return 9 * math.sin(max(0, y) * 0.03) * min(1, max(0, y) / 40) - 0.05 * max(0, y - 40)


def h(x, y):
    """The shape of the land: flat round the gate, hills behind."""
    far = max(0, (y - 70) / 100)
    return 13 * far**1.4 + 2.4 * noise.noise(Vector((x * 0.018, y * 0.018, 3))) * min(1, max(0, (y - 12) / 40)) + 9 * far * noise.noise(Vector((x * 0.012, y * 0.01, 9)))


# (middle x, middle y, half width, half depth, turn, colour of the rows, colour between them)
FIELDS = (
    (-74, 118, 30, 24, 14, "f2c94a", "d9a52f"),  # wheat
    (-22, 150, 24, 20, -8, "7fb53a", "8a6a42"),  # greens on brown earth
    (76, 128, 30, 24, -16, "5fa336", "7d5c3a"),
    (30, 168, 26, 20, 6, "f5d768", "e0b53e"),
)


def ground():
    rows = []
    y = -58.0
    while y < 330:  # finer near us
        rows.append(y)
        y += 0.5 if y < 30 else 0.8 if y < 200 else 4
    xs = np.arange(-230, 231, 1.0)
    nx = len(xs)
    verts = [(x, y, h(x, y)) for y in rows for x in xs]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(rows) - 1) for i in range(nx - 1)]
    m = material("Grass", "8fd14a", 0.95)
    nt = m.node_tree
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    bsdf = nt.nodes["Principled BSDF"]
    nt.links.new(attr.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    ob = add("Ground", verts, faces, m)
    light, dark, sand, sand2 = (np.array(srgb(c)) for c in ("9ad64c", "68b53a", "ecca90", "d9ad70"))
    layer = ob.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    out = np.empty((len(verts), 4), np.float32)
    for i, (x, y, _) in enumerate(verts):
        t = min(1, max(0, 0.5 + 0.8 * noise.noise(Vector((x * 0.05, y * 0.05, 0))) + 0.25 * noise.noise(Vector((x * 0.6, y * 0.6, 2)))))
        c = light * (1 - t) + dark * t
        for fx, fy, hw, hd, turn, row, gap in FIELDS:
            a = math.radians(turn)
            u = (x - fx) * math.cos(a) + (y - fy) * math.sin(a)
            v = -(x - fx) * math.sin(a) + (y - fy) * math.cos(a)
            if abs(u) < hw and abs(v) < hd:
                k = 0.5 + 0.5 * math.sin(u * 1.55)
                c = np.array(srgb(row)) * k + np.array(srgb(gap)) * (1 - k)
        d = abs(x - lane(y)) - 4.6 + 1.0 * noise.noise(Vector((x * 0.3, y * 0.3, 5)))
        k = min(1, max(0, 0.5 - d / 1.5))
        if k > 0 and y < 105:
            s = min(1, max(0, 0.5 + noise.noise(Vector((x * 0.5, y * 0.25, 7)))))
            c = c * (1 - k) + (sand * (1 - s) + sand2 * s) * k
        out[i] = c
    layer.data.foreach_set("color", out.ravel())


def box(size, at, mat, turn=0.0, bevel=0.06, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=(0, turn, 0))
    ob = bpy.context.object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, 2
    ob.data.materials.append(mat)
    ob.parent = parent
    return ob


def barn(at, turn, size):
    """The red barn of every picture book: a bent roof, white edges, crossed doors, a hay door."""
    root = bpy.data.objects.new("Barn", None)
    bpy.context.scene.collection.objects.link(root)
    root.location, root.rotation_euler, root.scale = at, (0, 0, math.radians(turn)), (size,) * 3
    reds = [material("Red" + c, c, 0.75) for c in ("d8452f", "cc3c29", "df5038")]
    white, dark, hay = material("White", "fff6e6", 0.7), material("Dark", "4a1d16", 0.9), material("Hay", "e8bf55", 0.9)
    roofs = [material("Roof" + c, c, 0.8) for c in ("6d7484", "646b7b", "767d8e")]
    half, depth = 9.0, 24.0
    eave, knee, ridge = 10.0, 16.0, 19.5  # heights
    kx = 6.0  # the bend's distance from the middle

    def top(x):
        x = abs(x)
        return ridge - (ridge - knee) * x / kx if x < kx else knee - (knee - eave) * (x - kx) / (half - kx)

    rng = random.Random(3)
    n = 18
    for i in range(n):  # upright boards in front
        w = 2 * half / n
        x = -half + (i + 0.5) * w
        z = min(top(x - w / 2), top(x + w / 2)) + 0.25
        box((w * 0.97, 0.4, z), (x, 0.2, z / 2), rng.choice(reds), parent=root, bevel=0.04)
    for side in (-1, 1):  # and along the sides
        for i in range(24):
            box((0.4, depth / 24 * 0.97, eave), (side * (half - 0.2), (i + 0.5) * depth / 24, eave / 2), rng.choice(reds), parent=root, bevel=0.04)
    # the roof, in rows of shingles
    for side in (-1, 1):
        for (x0, z0), (x1, z1), count in (((0, ridge), (kx, knee), 6), ((kx, knee), (half + 0.9, eave - 1.6), 8)):
            length = math.hypot(x1 - x0, z1 - z0)
            tilt = math.atan2(z0 - z1, x1 - x0)
            for i in range(count):
                t = (i + 0.5) / count
                for j in range(13):
                    box((length / count * 1.18, 26.6 / 13 * 0.985, 0.26), (side * (x0 + (x1 - x0) * t), -1.3 + (j + 0.5) * 26.6 / 13, z0 + (z1 - z0) * t + 0.32), rng.choice(roofs), turn=side * (tilt - 0.05), parent=root, bevel=0.05)
    # white edges
    for side in (-1, 1):
        for (x0, z0), (x1, z1) in (((0, ridge), (kx, knee)), ((kx, knee), (half + 0.9, eave - 1.6))):
            box((math.hypot(x1 - x0, z1 - z0) + 0.3, 0.45, 1.0), (side * (x0 + x1) / 2, -1.25, (z0 + z1) / 2 - 0.1), white, turn=side * math.atan2(z0 - z1, x1 - x0), parent=root)
        box((0.8, 0.5, eave), (side * (half - 0.35), -0.05, eave / 2), white, parent=root)
    # the doors
    for side in (-1, 1):
        x = side * 2.35
        box((4.5, 0.3, 7.6), (x, -0.1, 3.9), reds[1], parent=root)
        for zz in (0.5, 7.4):
            box((4.6, 0.3, 0.55), (x, -0.3, zz), white, parent=root)
        for xx in (-2.05, 2.05):
            box((0.55, 0.3, 7.4), (x + xx, -0.3, 3.95), white, parent=root)
        for s in (-1, 1):
            box((7.6, 0.24, 0.5), (x, -0.27 - 0.03 * s, 3.95), white, turn=s * math.atan2(6.6, 3.8), parent=root)
    box((10.4, 0.5, 0.5), (0, -0.35, 8.1), dark, parent=root)
    # the hay door
    box((3.6, 0.2, 3.6), (0, -0.05, 12.6), dark, parent=root)
    for x, z, w, t in ((0, 10.65, 4.6, 0.5), (0, 14.55, 4.6, 0.5), (-2.05, 12.6, 0.5, 4.2), (2.05, 12.6, 0.5, 4.2)):
        box((w, 0.45, t), (x, -0.2, z), white, parent=root)
    for x, z in ((-0.85, 11.4), (0.85, 11.4), (0, 12.3)):
        box((1.6, 0.9, 0.95), (x, -0.15, z), hay, parent=root, bevel=0.16)
    # a little tower that lets the air through
    box((3.0, 3.0, 2.6), (0, 11, ridge + 1.2), white, parent=root)
    for i in range(4):
        box((2.2, 3.1, 0.22), (0, 11, ridge + 0.75 + i * 0.45), dark, parent=root, bevel=0)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=2.7, depth=2.2, location=(0, 11, ridge + 3.6), rotation=(0, 0, math.pi / 4))
    bpy.context.object.data.materials.append(roofs[1])
    bpy.context.object.parent = root
    silo_at = (-half - 5.6, 12)
    steel = [material("Steel" + c, c, 0.55, 0.15) for c in ("e9e4d6", "dcd6c6")]
    for i in range(12):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=4.1 if i % 2 else 4.2, depth=1.95, location=(*silo_at, 1 + i * 1.95))
        ob = bpy.context.object
        ob.data.materials.append(steel[i % 2])
        ob.modifiers.new("Bevel", "BEVEL").width = 0.12
        ob.parent = root
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=4.35, location=(*silo_at, 23.4))
    ob = bpy.context.object
    ob.scale.z = 0.8
    ob.data.materials.append(reds[0])
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.parent = root


def gate_sign():
    """The farm's gate, with its name on the board."""
    parts = place("Props/Prop_Ranch_Gate", at=(0, 0), size=1.16, z=0)
    board = next(o for o in parts if o.name.startswith("Sign"))
    co = [board.matrix_world @ v.co for v in board.data.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    mid, w, tall = (lo + hi) / 2, hi.x - lo.x, hi.z - lo.z
    rng = random.Random(8)
    front = lo.y - 0.12
    for i in range(4):  # planks over the empty board
        wood = material("Plank%d" % i, ("9a623a", "a56b40", "935c35", "a0673c")[i], 0.75)
        nt = wood.node_tree
        grain, coord, scale, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexNoise", "ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeValToRGB"))
        scale.inputs["Scale"].default_value = (0.5, 1, 9)
        scale.inputs["Location"].default_value = (rng.uniform(0, 50), 0, 0)
        grain.inputs["Scale"].default_value = 1.6
        base = srgb(("9a623a", "a56b40", "935c35", "a0673c")[i])
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.35, tuple(c * 0.62 for c in base[:3]) + (1,)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.62, base
        nt.links.new(coord.outputs["Object"], scale.inputs[0])
        nt.links.new(scale.outputs[0], grain.inputs[0])
        nt.links.new(grain.outputs[0], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
        t = tall * 0.9 / 4
        box((w * 0.955, 0.25, t * 0.96), (mid.x, front, lo.z + tall * 0.05 + (i + 0.5) * t), wood, bevel=0.05)
    text = bpy.data.curves.new("Name", "FONT")
    text.body = "FARMERVILLE"
    text.font = bpy.data.fonts.load(RYE)
    text.align_x, text.align_y = "CENTER", "CENTER"
    text.extrude = 0.1
    ob = bpy.data.objects.new("Name", text)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.view_layer.update()
    ob.scale = (w * 0.88 / ob.dimensions.x, tall * 0.62 / ob.dimensions.y, 1)
    ob.location = (mid.x, front - 0.22, mid.z)
    text.materials.append(material("Cream", "fff0c8", 0.5, 0, 0.35))


def morning():
    """A warm sky with the sun low behind the farm on the left; soft blue light from above."""
    pm.sky("ffe7b8", "58b4f2", 0.85)
    ramp = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "VALTORGB").color_ramp
    ramp.elements[0].position = 0.5
    e = ramp.elements.new(0.68)
    e.color = srgb("bfe4fb")
    sun("ffe2ad", 4.4, (50, 0, -40), 5)


def farm():
    pm.reset(FULL if not pm.FAST else (1024, 576), 72, False)
    morning()
    ground()
    gate_sign()
    z = lambda x, y: h(x, y) - 0.25  # noqa: E731
    barn((-37, 44, z(-37, 44)), 24, 1.15)
    place("Buildings/Building_Windmill", at=MILL, size=1.15, z=z(*MILL), skip=("Blades",))
    place("Buildings/Building_Cottage_B", at=(61, 74), size=1.05, turn=-30, z=z(61, 74))
    for x, y, s, t, kind in (
        (-72, 58, 1.0, 0, "Broadleaf_A"), (-70, 88, 1.0, 80, "Broadleaf_C"), (-46, 100, 0.9, 30, "Broadleaf_B"),
        (8, 108, 0.85, 140, "Broadleaf_A"), (50, 104, 0.95, 200, "Broadleaf_D"), (86, 92, 1.0, 220, "Broadleaf_B"),
        (-100, 100, 1.0, 10, "Broadleaf_D"), (112, 120, 1.0, 60, "Broadleaf_A"), (-52, 20, 0.62, 100, "Broadleaf_B"), (45, 24, 0.62, 40, "Broadleaf_C"),
    ):
        place("Trees/Tree_" + kind, at=(x, y), size=s, turn=t, z=z(x, y) - 0.3)
    for i in range(6):  # a white fence from the gate to both sides
        for side in (-1, 1):
            x = side * (24.4 + i * 7.6)
            place("Shops/FarmPack_Fences", "Fence_T2_Panel6", (x, 0.4), 1.0, 0, h(x, 0.4))
            place("Shops/FarmPack_Fences", "Fence_T2_Post", (x + side * 3.8, 0.4), 1.0, 0, h(x, 0.4))
    # the yard
    place("World1/W1Pack_Zone1", "W1_RoundBales", (-17.5, 26), 0.8, 20, z(-17.5, 26))
    place("World1/W1Pack_Zone1", "W1_HayRick", (13.5, 44), 0.8, 0, z(13.5, 44))
    place("World1/W1Pack_Zone1", "W1_Scarecrow", (25, 20), 1.0, -12, z(25, 20))
    for x, y, t in ((19, 14, 0), (31, 15, 170), (23, 27, 90), (35, 27, 20)):
        place("World1/W1Pack_Zone1", "W1_PumpkinPatch", (x, y), 0.9, t, z(x, y) + 0.1)
    place("Props/Prop_Cart", at=(14.5, -7.5), size=1.0, turn=-24)
    place("Props/Prop_Crate_Stack", at=(-15.4, -3.6), size=0.95, turn=14)
    place("Props/Prop_Basket_Produce", at=(-11.4, -6.6), size=1.25, turn=0)
    # everyone who came to say hello
    animal("Cow_Holstein", (-19.5, -14), 1.9, 40)
    animal("Horse_Chestnut", (22.5, -12), 1.55, -42)
    animal("Sheep_Cream", (-9.5, 12), 1.5, 30)
    animal("Pig_Pink", (12.6, -19.5), 1.3, -46)
    animal("Chicken_Brown", (-10.4, -19.6), 1.45, 48)
    animal("Chicken_White", (-11.6, -23), 1.45, 25)
    animal("Duck_White", (8.6, -24), 1.35, -35)
    beasts = ((-19.5, -14), (22.5, -12), (-9.5, 12), (12.6, -19.5), (-10.4, -19.6), (-11.6, -23), (8.6, -24), (14.5, -7.5), (-14, -4))
    off = lambda x, y: abs(x - lane(y)) > 6.4 and all(math.hypot(x - a, y - b) > 5.4 and not (abs(x - a) < 5 and -9 < y - b < 0) for a, b in beasts)  # noqa: E731
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Marigold", "W1_Flowers_Windflower", "W1_Flowers_CloverBloom"], 34, (-36, 36, -34, -2), off, 0.72, 4, h)
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Sunflower"], 16, (-44, -20, 2, 8), off, 0.85, 5, h)
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Sunflower"], 12, (38, 60, 2, 10), off, 0.85, 6, h)
    grass = lambda x, y: abs(x - lane(y)) > 5.2  # noqa: E731
    for i, (n, area) in enumerate(((170, (-34, 34, -36, -4)), (90, (-46, 46, -4, 40)))):
        for j, kind in enumerate(GRASS):
            scatter("Grass/" + kind, [""], n // len(GRASS), area, grass, 0.6, 20 + i * 7 + j, h)
    cloud = material("Cloud", "ffffff", 1.0, 0, 0.62)
    for x, yy, zz, s, seed in ((-104, 260, 84, 23, 1), (34, 290, 99, 19, 2), (134, 260, 78, 23, 4), (-28, 300, 88, 13, 6)):
        puff(x, yy, zz, s, cloud, seed)
    cam = camera(CAMERA, (0, 30, 12.6), 31)
    bpy.context.view_layer.update()
    hub, reach = mill_hub()
    sc = bpy.context.scene
    a = world_to_camera_view(sc, cam, hub)
    b = world_to_camera_view(sc, cam, hub + Vector((reach, 0, 0)))
    print("BLADES: middle (%.4f, %.4f), size %.4f of the width" % (a.x, 1 - a.y, 2 * (b.x - a.x)))
    whole = render("Farm", FULL if not pm.FAST else (1024, 576)).convert("RGB")
    pm.save(whole.resize((1024, 576), Image.LANCZOS), "Farm")
    pieces(whole.resize((2048, 1152), Image.LANCZOS), 2, 2, "Farm_")
    pieces(whole.resize(FULL, Image.LANCZOS), 4, 3, "Farm4K_")


def pieces(whole, across, down, name):
    """Cut up, row by row from the top left, because Roblox makes a picture over 1024 smaller."""
    w, tall = whole.width // across, whole.height // down
    for i in range(across * down):
        x, y = i % across * w, i // across * tall
        pm.save(whole.crop((x, y, x + w, y + tall)), name + str(i + 1))


CAMERA = (0, -60, 11)
GRASS = sorted(f[:-4] for f in os.listdir(os.path.join(pm.ASSETS, "Grass")) if f.endswith(".glb"))[:3]


def mill_parts(only):
    return [(n, me) for n, me in pm.load("Buildings/Building_Windmill")[""] if n.startswith("Blades") == only]


def mill_hub():
    """The middle of the blades in the farm, and how far they reach."""
    body = [v.co for _, me in mill_parts(False) for v in me.vertices]  # what `place` centres on
    mid = Vector(((min(c.x for c in body) + max(c.x for c in body)) / 2, (min(c.y for c in body) + max(c.y for c in body)) / 2, 0))
    co = [v.co for _, me in mill_parts(True) for v in me.vertices]
    c = Vector([(min(v[i] for v in co) + max(v[i] for v in co)) / 2 for i in range(3)])
    reach = max(math.hypot(v.x - c.x, v.z - c.z) for v in co)
    at = Vector((*MILL, h(*MILL) - 0.25)) + 1.15 * (c - mid)
    return at, reach * 1.15


def blades():
    pm.reset((2048, 2048), 96, True)
    pm.plain_light(0.9)
    sun("ffe2ad", 3.6, (50, 0, -40), 5)
    co = [v.co for _, me in mill_parts(True) for v in me.vertices]
    c = Vector([(min(v[i] for v in co) + max(v[i] for v in co)) / 2 for i in range(3)])
    reach = max(math.hypot(v.x - c.x, v.z - c.z) for v in co)
    for n, me in mill_parts(True):
        ob = bpy.data.objects.new(n, me)
        ob.location = -c
        bpy.context.scene.collection.objects.link(ob)
    camera((0, -100, 0), (0, 0, 0), ortho=2 * reach)
    pm.save(render("Blades", (1024, 1024)), "Blades")


def chicken():
    """One round of its walk, seen from the side, going right."""
    pm.reset((512, 512), 64, True)
    pm.plain_light(0.62)
    sun("fff0d0", 2.7, (50, 0, -35), 6)
    bpy.ops.import_scene.gltf(filepath=os.path.join(pm.ASSETS, "Animals", "Clips", "Chicken_Walk.glb"))
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.type == "MESH" and not o.data.materials:
            o.hide_render = True
    action = max(bpy.data.actions, key=lambda a: a.frame_range[1] - a.frame_range[0])
    first, last = action.frame_range
    print("chicken", [a.name for a in bpy.data.actions], first, last, [(o.name, o.type) for o in bpy.data.objects][:6])
    deps = bpy.context.evaluated_depsgraph_get()
    body = [o for o in bpy.data.objects if o.type == "MESH" and o.data.materials]
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    frames = [first + (last - first) * i / 8 for i in range(8)]
    for f in frames:
        sc.frame_set(int(f), subframe=f % 1)
        deps.update()
        for o in body:
            e = o.evaluated_get(deps)
            for v in e.data.vertices:
                w = e.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
    mid = (lo + hi) / 2
    side = max(hi.y - lo.y, hi.z - lo.z) * 1.04
    camera((100, mid.y, lo.z + side / 2 - side * 0.02), (0, mid.y, lo.z + side / 2 - side * 0.02), ortho=side)
    # the sun keeps to the top left of the picture
    bpy.data.objects["Sun"].rotation_euler.z += math.pi / 2
    sheet = Image.new("RGBA", (1024, 512))
    for i, f in enumerate(frames):
        sc.frame_set(int(f), subframe=f % 1)
        sheet.paste(render("Chicken", (256, 256)), (i % 4 * 256, i // 4 * 256))
    pm.save(sheet, "Chicken")


def sign():
    """The sign of ui_kit.py for large screens, in a left and a right half."""
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_kit.py"), "/tmp/loading_sign", "SignLarge"], check=True)
    pieces(Image.open("/tmp/loading_sign/SignLarge.png").convert("RGBA"), 2, 1, "Sign_")


ALL = {"Farm": farm, "Blades": blades, "Chicken": chicken, "Sign": sign}

if __name__ == "__main__":
    for key, make in ALL.items():
        if not pm.ONLY or key in pm.ONLY:
            make()
