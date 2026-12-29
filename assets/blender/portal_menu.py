"""The pictures in the world portal's menu (src/client/UI/PortalMenu.luau).

Run (Blender 5.x as a Python module):
    python assets/blender/portal_menu.py                       # everything -> assets/UI/Portal/*.png
    python assets/blender/portal_menu.py --only World_1,Lock   # some of them
    python assets/blender/portal_menu.py --fast                # few samples, for iteration
    python assets/blender/portal_menu.py --loading             # the portal loading screen's -> assets/UI/Loading

  World_0 .. World_3   what you see through the portal: the farm world, World 1, World 2,
                       and a world nobody has been to yet (round, 512 x 512)
  Arch, ArchOff        the game's own stone portal from the front, awake and asleep. The
                       hole is see-through; its place is printed, for HOLE in PortalMenu.luau
  Swirl, SwirlRim      the portal's swirl, whole and only its outer rim (they turn in the game)
  Lock                 crossed chains and a padlock over a closed world
  Ticket, PortalIcon   small icons

With --loading the same things, sharp on a 4K screen (src/shared/LoadingScreen.luau). Roblox makes a
picture over 1024 smaller, so the large ones are in pieces, row by row from the top left:
  World_0_1..4 (and 1, 2)   the look into a world, 1408 x 1408 in quarters. A new world: add it to LOADING
  Swirl_1..8                the upper half of the swirl, 4096 across. The lower half is the same, upside down
  Rim                       its outer rim, 1024

The scenes are built out of the game's own models, so the menu shows the real thing.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
FAST = "--fast" in sys.argv
SHARP = "--loading" in sys.argv
OUT = os.path.join(ASSETS, "UI", "Loading" if SHARP else "Portal")
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def srgb(hex_):
    out = []
    for i in (0, 2, 4):
        c = int(hex_[i : i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1)


def reset(size, samples, transparent):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LOADED.clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 10 if FAST else samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    return sc


def material(name, color, rough=0.6, metal=0.0, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col = srgb(color)
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if glow:
        b.inputs["Emission Color"].default_value = col
        b.inputs["Emission Strength"].default_value = glow
    return m


def flat(name, color, strength=1.0):
    """Shows its colour as it is, in any light."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = srgb(color)
    e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return m


def sky(low, high, strength=1.0):
    """A soft light all round; the camera sees a gradient from `low` to `high`."""
    nt = bpy.context.scene.world.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    window, split, ramp = n("ShaderNodeTexCoord"), n("ShaderNodeSeparateXYZ"), n("ShaderNodeValToRGB")
    nt.links.new(window.outputs["Window"], split.inputs[0])
    nt.links.new(split.outputs[1], ramp.inputs[0])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.42, srgb(low)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 1.0, srgb(high)
    seen, light, mix, path = n("ShaderNodeBackground"), n("ShaderNodeBackground"), n("ShaderNodeMixShader"), n("ShaderNodeLightPath")
    nt.links.new(ramp.outputs[0], seen.inputs[0])
    light.inputs[0].default_value = srgb(high)
    light.inputs[1].default_value = strength
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(light.outputs[0], mix.inputs[1])
    nt.links.new(seen.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], n("ShaderNodeOutputWorld").inputs[0])


def plain_light(strength=0.6):
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.88, 1, 1)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = strength


def sun(color, strength, tilt=(48, 0, -38), soft=6):
    """From the top left, towards the scene, like every picture on the game's screens."""
    light = bpy.data.lights.new("Sun", "SUN")
    light.color = srgb(color)[:3]
    light.energy = strength
    light.angle = math.radians(soft)
    ob = bpy.data.objects.new("Sun", light)
    ob.rotation_euler = [math.radians(a) for a in tilt]
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camera(at, to, lens=None, ortho=None):
    cam = bpy.data.cameras.new("Camera")
    cam.clip_end = 5000
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    else:
        cam.lens = lens or 35
    ob = bpy.data.objects.new("Camera", cam)
    ob.location = at
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def add(name, verts, faces, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


LOADED = {}


def load(path):
    """item name -> [mesh objects] of a glb, standing still and out of sight."""
    if path in LOADED:
        return LOADED[path]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, path + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    deps = bpy.context.evaluated_depsgraph_get()
    items = {}
    for o in new:
        if o.type != "MESH" or not o.data.materials:
            continue  # (the importer's bone shapes have no material)
        me = bpy.data.meshes.new_from_object(o.evaluated_get(deps), depsgraph=deps)
        me.transform(o.matrix_world)
        item, _, part = o.name.partition("__")
        items.setdefault(item if part else "", []).append((o.name, me))
    for o in new:
        bpy.data.objects.remove(o)
    LOADED[path] = items
    return items


def animal(name, at, size, turn, z=0.0):
    """`turn` 0 looks straight at us, 90 to our right."""
    place("Animals/" + name, at=at, size=size, turn=turn + 180, z=z)


def place(path, item="", at=(0, 0), size=1.0, turn=0.0, z=0.0, mat=None, skip=()):
    """Puts a model down with the middle of its foot at `at`. `turn` in degrees; 0 faces us."""
    parts = [(n, me) for n, me in load(path)[item] if not n.startswith(tuple(skip))] if skip else load(path)[item]
    co = [v.co for _, me in parts for v in me.vertices]
    mid = Vector(((min(c.x for c in co) + max(c.x for c in co)) / 2, (min(c.y for c in co) + max(c.y for c in co)) / 2, 0))
    matrix = Matrix.Translation((at[0], at[1], z)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(size, 4) @ Matrix.Translation(-mid)
    out = []
    for name, me in parts:
        if mat:
            me = me.copy()
            me.materials.clear()
            me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.matrix_world = matrix
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


def ground(color, dark, height, path_color=None, path_x=None, path_half=3.0, span=(-170, 170, -70, 260), step=2.0):
    """Rolling grass. `height(x, y)` is its shape; a path runs along x = path_x(y)."""
    x0, x1, y0, y1 = span
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    verts = [(x0 + i * step, y0 + j * step, height(x0 + i * step, y0 + j * step)) for j in range(ny) for i in range(nx)]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    m = material("Grass", color, 0.95)
    nt = m.node_tree
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    nt.links.new(attr.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.1
    ob = add("Ground", verts, faces, m)
    a, b = np.array(srgb(color)), np.array(srgb(dark))
    p = np.array(srgb(path_color)) if path_color else None
    layer = ob.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, (x, y, _) in enumerate(verts):
        t = min(1, max(0, 0.5 + 0.9 * noise.noise(Vector((x * 0.045, y * 0.045, 0)))))
        c = a * (1 - t) + b * t
        if path_x:
            d = abs(x - path_x(y)) - path_half + 0.9 * noise.noise(Vector((x * 0.3, y * 0.3, 5)))
            k = min(1, max(0, 0.5 - d / 1.6))
            c = c * (1 - k) + p * k
        layer.data[i].color = c
    return ob


def puff(x, y, z, size, mat, seed, flatness=0.55):
    """A cloud: a heap of balls."""
    rng = random.Random(seed)
    for i in range(9):
        t = i / 8 * 2 - 1
        r = size * (0.52 - 0.3 * abs(t)) * rng.uniform(0.85, 1.15)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r, location=(x + t * size, y + rng.uniform(-0.2, 0.2) * size, z + r * flatness * rng.uniform(0.6, 1.0)))
        ob = bpy.context.object
        ob.scale.z = 0.8
        ob.data.materials.append(mat)
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))


def scatter(path, items, n, area, keep, size, seed, height):
    rng = random.Random(seed)
    done = 0
    while done < n:
        x, y = rng.uniform(area[0], area[1]), rng.uniform(area[2], area[3])
        if not keep(x, y):
            continue
        place(path, rng.choice(items), (x, y), size * rng.uniform(0.8, 1.2), rng.uniform(0, 360), height(x, y) - 0.1)
        done += 1


def render(name, size):
    """Renders twice as large as `size` and brings it down, as clean edges as can be."""
    raw = os.path.join("/tmp", "portal_menu_" + name + ".png")
    bpy.context.scene.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    im = Image.open(raw).convert("RGBA")
    if im.size != size:
        a = np.asarray(im).astype(np.float32) / 255  # premultiplied, so no dark fringe
        a[..., :3] *= a[..., 3:]
        planes = [np.asarray(Image.fromarray(a[..., i]).resize(size, Image.LANCZOS)) for i in range(4)]
        a = np.clip(np.stack(planes, -1), 0, 1)
        a[..., :3] /= np.maximum(a[..., 3:], 1e-4)
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    return im


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name + ".png"))
    print("wrote", name, im.size)


def radial(im, alpha):
    """Multiplies the alpha with alpha(r), r = 1 at the middle of each side."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    r = np.hypot((x + 0.5) / w * 2 - 1, (y + 0.5) / h * 2 - 1)
    a = a.copy()
    a[..., 3] *= np.clip(alpha(r), 0, 1)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def pieces(im, across, down, name, count=None):
    w, tall = im.width // across, im.height // down
    for i in range(count or across * down):
        x, y = i % across * w, i // across * tall
        save(im.crop((x, y, x + w, y + tall)), name + str(i + 1))


def save_scene(name):
    if SHARP:
        size = 1408
        pieces(radial(render(name, (size, size)), lambda r: (1.0 - r) * size / 4), 2, 2, name + "_")
        return
    save(radial(render(name, (512, 512)), lambda r: (1.0 - r) * 128), name)


SCENE = (512, 512) if FAST else (1408, 1408) if SHARP else (768, 768)


# ---------------------------------------------------------------------------
# The worlds
# ---------------------------------------------------------------------------
def world_0():
    """The farm world: barn, windmill and cottage up a sunny lane, cows on the grass."""
    reset(SCENE, 96, False)
    sky("d6f1ff", "4fb0f2", 0.75)
    sun("fff0cf", 4.2)

    def lane(y):
        return 7 * math.sin(y * 0.035 + 0.5) - 3

    def h(x, y):
        return 9 * max(0, (y - 60) / 100) ** 1.5 + 2.2 * noise.noise(Vector((x * 0.02, y * 0.02, 3))) * min(1, max(0, (y + 10) / 40))

    ground("8fd14a", "6cb93a", h, "e9c98d", lane, 4.2)
    place("Buildings/Building_HayBarn", at=(-19, 42), size=1.35, turn=24, z=h(-19, 42) - 0.3)
    place("Buildings/Building_Windmill", at=(22, 66), size=1.15, turn=-16, z=h(22, 66) - 0.3)
    place("Buildings/Building_Cottage_B", at=(37, 34), size=1.0, turn=-38, z=h(37, 34) - 0.3)
    for x, y, s, t in ((-50, 72, 0.75, 0), (-36, 92, 0.8, 80), (48, 96, 0.8, 30), (4, 112, 0.7, 140), (60, 60, 0.7, 200), (-62, 44, 0.65, 220)):
        place("Trees/Tree_Broadleaf_A", at=(x, y), size=s, turn=t, z=h(x, y) - 0.5)
    for i in range(4):
        place("Shops/FarmPack_Fences", "Fence_T2_Panel6", (-27 + i * 7.7, 7), 1.0, 0, h(-27 + i * 7.7, 7)) if i < 3 else None
        place("Shops/FarmPack_Fences", "Fence_T2_Panel6", (13 + i * 7.7, 7), 1.0, 0, h(13 + i * 7.7, 7))
    animal("Cow_Holstein", (-13, -4), 2.0, 48)
    animal("Llama_Brown", (13, -5), 1.75, -40)
    animal("Chicken_White", (-4.2, -15), 1.5, 35)
    animal("Chicken_Brown", (3.4, -13), 1.5, -50)
    place("World1/W1Pack_Zone1", "W1_RoundBales", (-26, 20), 0.95, 20, h(-26, 20))
    place("World1/W1Pack_Zone1", "W1_PumpkinPatch", (18, 16), 1.0, 0, h(18, 16))
    beasts = ((-13, -6), (13, -7))  # nothing grows over their faces
    off = lambda x, y: abs(x - lane(y)) > 6 and all(math.hypot(x - a, y - b) > 9 for a, b in beasts)  # noqa: E731
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Sunflower", "W1_Flowers_Marigold", "W1_Flowers_Windflower"], 22, (-28, 28, -20, 6), off, 0.75, 4, h)
    puff(-46, 190, 74, 17, flat("Cloud", "ffffff"), 1)
    puff(42, 200, 88, 20, flat("Cloud", "ffffff"), 2)
    camera((0, -50, 12), (0, 30, 12.5), 36)
    save_scene("World_0")


def world_1():
    """World 1 in one look: meadow in front, jungle on the left, savannah on the right."""
    reset(SCENE, 96, False)
    sky("dff5ff", "3fa9ee", 0.75)
    sun("fff0cf", 4.2)

    def trail(y):
        return 6 * math.sin(y * 0.045 + 0.4)

    def h(x, y):
        return 13 * max(0, (abs(x) - 24) / 60) ** 1.4 * max(0, min(1, (y - 5) / 40)) + 1.5 * noise.noise(Vector((x * 0.03, y * 0.03, 8)))

    ground("97d44a", "76bf3c", h, "e4c284", trail, 3.6)
    place("World1/W1Pack_Zone4", "W1_WaterfallCliff", (-6, 118), 1.75, 0, h(-6, 118) - 1)
    place("World1/W1Pack_SavannahRocks", "W1_RedCliff_A", (56, 112), 1.5, -14, h(56, 112) - 9)
    place("World1/W1Pack_JungleTrees", "W1_Tree_Kapok", (-56, 86), 0.95, 0, h(-56, 86) - 1)
    place("World1/W1Pack_JungleTrees", "W1_Tree_Palm_A", (-24, 44), 0.95, 20, h(-24, 44) - 0.5)
    place("World1/W1Pack_JungleTrees", "W1_Tree_Palm_B", (-36, 58), 1.1, 160, h(-36, 58) - 0.5)
    place("World1/W1Pack_JungleTrees", "W1_Tree_Banana", (-26, 24), 0.95, 0, h(-26, 24) - 0.5)
    place("World1/W1Pack_JungleTrees", "W1_Bush_Monstera", (-19, 13), 1.0, 0, h(-19, 13))
    place("World1/W1Pack_JungleTrees", "W1_Flowers_Heliconia", (-20.5, 5), 0.9, 0, h(-20.5, 5))
    place("World1/W1Pack_SavannahTrees", "W1_Tree_Baobab", (43, 78), 1.0, 0, h(43, 78) - 1)
    place("World1/W1Pack_SavannahTrees", "W1_Tree_Acacia_A", (26, 60), 0.85, 0, h(26, 60) - 0.5)
    place("World1/W1Pack_SavannahTrees", "W1_GoldenGrass", (22, 11), 1.0, 0, h(22, 11))
    place("World1/W1Pack_SavannahTrees", "W1_GoldenGrass", (17, 24), 1.1, 90, h(17, 24))
    place("World1/W1Pack_SavannahRocks", "W1_RedRock", (20, 3), 1.0, 0, h(20, 3) - 0.6)
    animal("Giraffe_Reticulated", (13, 27), 2.4, -35, h(13, 27))
    animal("Elephant_Grey", (-8, 33), 1.45, 30, h(-8, 33))
    animal("Lion_Golden", (11, -4), 2.1, -42, h(11, -4))
    animal("Horse_Chestnut", (-11, -2), 1.6, 45, h(-11, -2))
    animal("Rabbit_Brown", (-1.5, -15), 1.6, 20, h(-1.5, -15))
    off = lambda x, y: abs(x - trail(y)) > 5  # noqa: E731
    scatter("World1/W1Pack_Trees", ["W1_Flowers_CloverBloom", "W1_Flowers_Iris", "W1_Flowers_Windflower", "W1_Flowers_Marigold"], 26, (-24, 24, -17, 4), off, 0.7, 9, h)
    puff(-58, 210, 86, 18, flat("Cloud", "ffffff"), 5)
    puff(34, 220, 104, 20, flat("Cloud", "ffffff"), 6)
    camera((0, -50, 12), (0, 30, 14), 36)
    save_scene("World_1")


def unknown(name, low, high, layers, extra):
    """A closed world: only shapes in the mist, one paler than the next."""
    reset(SCENE, 48, False)
    sky(low, high, 0.6)
    for color, things in layers:
        m = flat("Layer" + color, color)
        for path, item, at, size, turn, z in things:
            place(path, item, at, size, turn, z, m)
        y = max(t[2][1] for t in things) + 1
        n = 60
        seed = int(y)
        top = [(-220 + 440 * i / n, y, 4 + 5 * noise.noise(Vector((i * 0.17, seed, 0)))) for i in range(n + 1)]
        verts = top + [(x, y, -90) for x, _, _ in top]
        add("Hill", verts, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], m, False)
    extra()
    camera((0, -60, 11), (0, 30, 31), 34)
    save_scene(name)


ROCKS, DRY = "World1/W1Pack_SavannahRocks", "World1/W1Pack_SavannahTrees"
JUNGLE, RUINS, LODGE = "World1/W1Pack_JungleTrees", "World1/W1Pack_Zone3", "World1/W1Pack_Savannah9"


def disc(x, y, z, r, color, strength=1.0):
    n = 256
    verts = [(x + r * math.cos(a), y, z + r * math.sin(a)) for a in (i / n * math.tau for i in range(n))]
    return add("Disc", verts, [tuple(range(n))], flat("Disc" + color, color, strength), False)


def world_2():
    """World 2 in one look: glowcaps on the left, crystals and lava on the right, and the
    golden city shining at the far end of the cave."""
    reset(SCENE, 96, False)
    sky("ffc47a", "2a1c55", 0.0)
    nt = bpy.context.scene.world.node_tree
    ramp = next(n for n in nt.nodes if n.type == "VALTORGB").color_ramp
    ramp.elements[0].position = 0.4
    for at, color in ((0.58, "b0688f"), (0.76, "4b3280")):
        ramp.elements.new(at).color = srgb(color)
    light = next(n for n in nt.nodes if n.type == "BACKGROUND" and not n.inputs[0].is_linked)
    light.inputs[0].default_value, light.inputs[1].default_value = srgb("b9b4ff"), 0.75
    sun("ffe6c4", 2.6, (50, 0, -32), 10)

    def trail(y):
        return 6 * math.sin(y * 0.04 + 0.4)

    def h(x, y):
        return 14 * max(0, (abs(x) - 26) / 60) ** 1.4 * max(0, min(1, (y - 5) / 40)) + 1.2 * noise.noise(Vector((x * 0.03, y * 0.03, 8)))

    ground("3fae9c", "4a7fae", h, "d8bd92", trail, 3.8)

    def put(pack, item, x, y, size, turn=0, sink=0.5):
        place("World2/W2Pack_" + pack, item, (x, y), size, turn, h(x, y) - sink)

    def glow(x, y, z, color, power, size=4):
        lamp = bpy.data.lights.new("Glow", "POINT")
        lamp.color, lamp.energy, lamp.shadow_soft_size = srgb(color)[:3], power, size
        ob = bpy.data.objects.new("Glow", lamp)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)

    # the cave: a rough vault, with rock and crystals hanging from it
    def roof(x, y):
        return 88 * math.sqrt(max(0.0, 1 - (x / 112) ** 2)) + 5 * noise.noise(Vector((x * 0.05, y * 0.05, 1)))

    rows, ring = 46, 56
    verts = []
    for j in range(rows + 1):
        y = 20 + j * 5.2
        close = math.sqrt(max(0.0, 1 - max(0, (y - 190) / 69) ** 2))  # shut at the far end
        for i in range(ring + 1):
            a = math.pi * i / ring
            x, z = 112 * math.cos(a) * close, 88 * math.sin(a) * close
            k = 1 + 0.09 * noise.noise(Vector((x * 0.045, y * 0.045, z * 0.045))) + 0.05 * noise.noise(Vector((x * 0.13, y * 0.13, z * 0.13)))
            verts.append((x * k, y, z * k - 2))
    n = ring + 1
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(rows) for i in range(ring)]
    vault = add("Vault", verts, faces, material("Rock", "6b56a0", 0.95), False)
    vault.visible_shadow = vault.visible_diffuse = False  # the light comes in from everywhere
    for x, y, size in ((-52, 128, 1.1), (-27, 150, 1.5), (-8, 112, 0.9), (16, 140, 1.3), (38, 124, 1.2), (58, 150, 1.4), (4, 170, 1.2)):
        place("World2/W2Pack_Zone5Spires", "W2_CrystalHangRock", (x, y), size, 40 * x, roof(x, y) - 14 * size)

    # the golden city
    put("Zone9Palace", "W2_GoldSunPalaceGate", -1, 178, 0.82)
    put("Zone9Towers", "W2_GoldTower", -34, 160, 0.72)
    put("Zone9Towers", "W2_GoldTower", 33, 162, 0.72)
    glow(0, 130, 30, "ffcf7a", 90000, 12)
    # the glowcap forest
    put("Zone4Great", "W2_GlowGreatCap", -48, 92, 0.85)
    put("Zone4Caps", "W2_GlowCap_B", -25, 58, 0.62)
    put("Zone4Caps", "W2_GlowCap_D", -34, 40, 0.7, 20)
    put("Zone4Caps", "W2_GlowCapYoung", -19, 14, 0.9)
    put("Zone4", "W2_GlowTrailCaps", -21, 3, 0.9)
    glow(-28, 34, 14, "6ff0ff", 9000)
    # the crystals, and the lava behind them
    put("Zone8Falls", "W2_LavaFalls", 58, 118, 0.8, -14)
    put("Zone5Spires", "W2_CrystalSpireViolet", 41, 74, 0.72)
    put("Zone5Spires", "W2_CrystalSpireRose", 29, 46, 0.55)
    put("Zone5Spires", "W2_CrystalSpireCyan", 23, 72, 0.5)
    put("Zone5", "W2_CrystalRock_B", 24, 10, 0.55, 20)
    glow(28, 30, 12, "e58bff", 9000)
    glow(48, 98, 20, "ff8a3c", 30000)
    glow(0, 120, 62, "a58bff", 28000, 10)
    # who lives there
    animal("WoollyMammoth_Ginger", (-14, 46), 1.7, 32, h(-14, 46))
    animal("TRex_Red", (17, 42), 2.2, -34, h(17, 42))
    animal("GlowcapStag_MoonWhite", (-13.5, -3), 1.6, 42, h(-13.5, -3))
    animal("Kosmoceratops_Teal", (13, -5), 1.4, -42, h(13, -5))
    animal("Dodo_White", (-1.5, -15), 1.5, 20, h(-1.5, -15))
    off = lambda x, y: abs(x - trail(y)) > 5 and all(math.hypot(x - a, y - b) > 6 for a, b in ((-13.5, -5), (13, -7)))  # noqa: E731
    scatter("World2/W2Pack_Zone4", ["W2_GlowFernTuft", "W2_GlowSmallCaps"], 16, (-24, 0, -17, 6), off, 0.8, 9, h)
    scatter("World2/W2Pack_Zone5", ["W2_CrystalGrass", "W2_CrystalShards"], 14, (0, 24, -17, 6), off, 1.0, 5, h)
    camera((0, -50, 12), (0, 30, 14), 36)
    save_scene("World_2")


def world_3():
    def extra():
        disc(-34, 236, 96, 20, "f4e6ff")
        rng = random.Random(3)
        for i in range(70):  # stars
            disc(rng.uniform(-150, 150), 240, rng.uniform(50, 175), rng.uniform(0.4, 1.1), "ffffff")
        glow = {c: material("Orb" + c, c, 0.3, 0, 1.0) for c in ("7ff6ff", "ff9df2", "fff3a0")}
        for i in range(22):  # the strange lights: a bright core in fading shells
            c = rng.choice(list(glow))
            y = rng.choice((7, 45, 100))
            x, z, r = rng.uniform(-0.55, 0.55) * (y + 60), rng.uniform(5, 26 + y * 0.35), rng.uniform(0.45, 0.8) * (1 + y / 60)
            halo(x, y - 3, z, r * 4.5, c)
            disc(x, y - 3.5, z, r, "ffffff", 1.0)

    unknown("World_3", "b48ae6", "2b1657", [
        ("8a62c4", [(JUNGLE, "W1_Tree_Kapok", (-66, 200), 2.0, 0, 0), (JUNGLE, "W1_Tree_Umbrella", (64, 205), 2.3, 0, 0)]),
        ("61409c", [("World1/W1Pack_Jungle6", "W1_JungleTemple", (16, 135), 1.5, 0, -2)]),
        ("3f2673", [(JUNGLE, "W1_Tree_Strangler", (-34, 56), 1.05, 0, 0), (JUNGLE, "W1_Tree_Umbrella", (38, 58), 1.2, 0, 0)]),
        ("1e1040", [("World1/W1_Mushrooms", "", (-17, 8), 2.6, 0, 2), (JUNGLE, "W1_Bush_JungleFern", (22, 8), 1.6, 0, 1), (JUNGLE, "W1_Bush_BigLeaf", (4, 10), 1.0, 0, 0)]),
    ], extra)


def halo(x, y, z, r, color, strength=0.9):
    """A disc of light that fades to nothing."""
    ob = disc(x, y, z, r, color)
    m = bpy.data.materials.new("Halo")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    geo, sub, length, ramp = n("ShaderNodeNewGeometry"), n("ShaderNodeVectorMath"), n("ShaderNodeVectorMath"), n("ShaderNodeMapRange")
    sub.operation, length.operation = "SUBTRACT", "LENGTH"
    sub.inputs[1].default_value = (x, y, z)
    nt.links.new(geo.outputs["Position"], sub.inputs[0])
    nt.links.new(sub.outputs[0], length.inputs[0])
    nt.links.new(length.outputs["Value"], ramp.inputs[0])
    ramp.interpolation_type = "SMOOTHERSTEP"
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0, r
    ramp.inputs[3].default_value, ramp.inputs[4].default_value = strength, 0
    e, t, mix = n("ShaderNodeEmission"), n("ShaderNodeBsdfTransparent"), n("ShaderNodeMixShader")
    e.inputs[0].default_value = srgb(color)
    nt.links.new(ramp.outputs[0], mix.inputs[0])
    nt.links.new(t.outputs[0], mix.inputs[1])
    nt.links.new(e.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], n("ShaderNodeOutputMaterial").inputs[0])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


# ---------------------------------------------------------------------------
# The portal
# ---------------------------------------------------------------------------
ARCH = "Portal/Portal_Arch"
SWIRL_COLORS = {"SwirlBack": "1d3fd0", "SwirlArms1": "2f86f0", "SwirlArms2": "5fd0ff", "SwirlArms3": "ffffff", "SwirlCore": "ffffff"}


def box_of(names):
    co = [v.co for n, me in load(ARCH)[""] if n.startswith(names) for v in me.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    return lo, hi


def recolor(objects, colors):
    for ob in objects:
        for name, (color, glow) in colors.items():
            if ob.name.startswith(name):
                ob.data = ob.data.copy()
                ob.data.materials.clear()
                ob.data.materials.append(flat(name, color) if glow else material(name, color, 0.4))


def place_arch(skip):
    # place() puts the middle of what it places at 0; here everything stays where it is.
    out = []
    for name, me in load(ARCH)[""]:
        if not name.startswith(skip):
            ob = bpy.data.objects.new(name, me)
            bpy.context.scene.collection.objects.link(ob)
            out.append(ob)
    return out


def arch(name, awake):
    size = 640
    reset((size * (1 if FAST else 2),) * 2, 64, True)
    plain_light(0.75)
    sun("fff3dc", 3.4, (50, 0, -35))
    parts = place_arch(("Swirl",))
    if awake:
        recolor(parts, {"Runes": ("7df3ff", True), "Crystals": ("8ff4ff", False)})
    else:
        recolor(parts, {"Runes": ("4d4b66", False), "Crystals": ("6f7391", False)})
    lo, hi = box_of(("Stone", "Vines", "Crystals"))
    mid, wide = (lo + hi) / 2, max(hi.x - lo.x, hi.z - lo.z) * 1.03
    camera((mid.x, -100, mid.z), (mid.x, 0, mid.z), ortho=wide)
    save(render(name, (size, size)), name)
    a, b = box_of(("SwirlBack",))
    c = (a + b) / 2
    print("HOLE: middle %.4f, %.4f  width %.4f (of the picture)" % ((c.x - mid.x) / wide + 0.5, 0.5 - (c.z - mid.z) / wide, (b.x - a.x) / wide))


def swirl(name, rim):
    reset((1024, 1024), 16, True)
    parts = place_arch(("Stone", "Runes", "Crystals", "Vines"))
    recolor(parts, {k: (c, True) for k, c in SWIRL_COLORS.items()})
    a, b = box_of(("SwirlBack",))
    core_lo, core_hi = box_of(("SwirlCore",))
    c = (core_lo + core_hi) / 2  # it turns round its core
    wide = 2 * min(c.x - a.x, b.x - c.x, c.z - a.z, b.z - c.z)
    camera((c.x, -100, c.z), (c.x, 0, c.z), ortho=wide)
    im = render(name, (512, 512))
    if rim:
        im = radial(im, lambda r: np.minimum(np.clip((r - 0.7) / 0.26, 0, 1) ** 1.6, (1 - r) * 128))
    else:
        im = radial(im, lambda r: (1 - r) * 128)
    save(im, name)


def smooth_swirl():
    """The same swirl in finer steps than the game's model, whose corners show at this size."""
    r_out, n = 7.7, 720
    y_of = {"SwirlBack": 0.08, "SwirlCore": 0.55}
    for name, r in (("SwirlBack", r_out), ("SwirlCore", 0.95)):
        disc(0, -y_of[name], 0, r, SWIRL_COLORS[name]).data.materials[0].name = name
    # the numbers of `swirl` in portal.py: arms, from, to, sweep, width, thickness, phase
    for name, arms, r0, r1, sweep, width, thick, phase in (
        ("SwirlArms1", 8, 0.6, 7.65, 4.4, 1.75, 0.5, 0.0), ("SwirlArms2", 8, 0.8, 7.55, 4.3, 0.72, 0.8, 0.12), ("SwirlArms3", 6, 1.0, 7.0, 3.9, 0.22, 1.05, 0.2),
    ):
        verts, faces = [], []
        for arm in range(arms):
            first = len(verts)
            for i in range(n + 1):
                t = i / n
                r = r0 * (r1 / r0) ** t
                a = phase + math.tau * arm / arms + sweep * t
                w = max(0.02, width * (0.25 + 0.75 * r / r1) * math.sin(math.pi * min(1.0, t * 0.93 + 0.07)) ** 0.7)
                bulge = thick * (0.6 + 0.4 * math.sin(math.pi * t)) / 2
                for rr, y in ((min(r + w, r_out), 0), (r, -bulge), (max(r - w, 0.05), 0)):
                    verts.append((math.cos(a) * rr, y, math.sin(a) * rr))
            for i in range(n):
                p, q = first + 3 * i, first + 3 * i + 3
                faces += [(p, p + 1, q + 1, q), (p + 1, p + 2, q + 2, q + 1)]
        add(name, verts, faces, flat(name, SWIRL_COLORS[name]), False)
    camera((0, -100, 0), (0, 0, 0), ortho=2 * r_out)


def sharp_swirl():
    size = 1024 if FAST else 4096
    reset((size, size), 32, True)
    bpy.context.scene.cycles.use_denoising = False  # flat colours: nothing to clean up
    smooth_swirl()
    im = render("Swirl4K", (size, size))
    pieces(radial(im, lambda r: (1 - r) * size / 4), 4, 4, "Swirl_", 8)
    im = im.resize((1024, 1024), Image.LANCZOS)
    save(radial(im, lambda r: np.minimum(np.clip((r - 0.7) / 0.26, 0, 1) ** 1.6, (1 - r) * 256)), "Rim")


# ---------------------------------------------------------------------------
# Lock, ticket, icons
# ---------------------------------------------------------------------------
def rounded(name, outline, depth, mat, bevel):
    """A flat shape with thickness, facing us, with soft edges. `outline`: (x, z) points."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "2D"
    curve.fill_mode = "BOTH"
    curve.extrude = depth / 2 - bevel
    curve.bevel_depth = bevel
    curve.bevel_resolution = 5
    curve.offset = -bevel
    s = curve.splines.new("POLY")
    s.points.add(len(outline) - 1)
    for p, (x, z) in zip(s.points, outline):
        p.co = (x, z, 0, 1)
    s.use_cyclic_u = True
    curve.materials.append(mat)
    ob = bpy.data.objects.new(name, curve)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def round_box(w, h, r, cx=0, cz=0, n=12):
    pts = []
    for sx, sz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + sx * (w / 2 - r) + r * math.cos(a), cz + sz * (h / 2 - r) + r * math.sin(a)))
    return pts


def tube(points, radius, mat, closed=False):
    curve = bpy.data.curves.new("Tube", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 8
    s = curve.splines.new("POLY")
    s.points.add(len(points) - 1)
    for p, co in zip(s.points, points):
        p.co = (*co, 1)
    s.use_cyclic_u = closed
    s.use_smooth = True
    curve.materials.append(mat)
    ob = bpy.data.objects.new("Tube", curve)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def ball(x, y, z, r, mat, flatten=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r, location=(x, y, z))
    ob = bpy.context.object
    ob.scale.y = flatten
    ob.data.materials.append(mat)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    return ob


def studio():
    plain_light(0.7)
    sun("fff3dc", 3.2, (52, 0, -35), 12)


def chain(a, b, sag, link, iron):
    """Links from a to b, every other one on its side."""
    a, b = Vector(a), Vector(b)
    n = int((b - a).length / (link * 1.32))
    spots = [a.lerp(b, i / n) + Vector((0, 0, -sag * math.sin(math.pi * i / n))) for i in range(n + 1)]
    for i in range(n):
        p, d = (spots[i] + spots[i + 1]) / 2, (spots[i + 1] - spots[i]).normalized()
        front = Vector((0, -1, 0))
        side = d.cross(front)
        across = side if i % 2 == 0 else (front * 0.93 + side * 0.36)
        half, r = link * 0.5, link * 0.36
        pts = []
        for k in range(32):
            t = k / 32 * math.tau
            pts.append(p + d * (math.copysign(half * 0.75, math.cos(t)) + r * math.cos(t)) + across * r * math.sin(t))
        tube(pts, link * 0.155, iron, True)


def star(cx, cz, r, inner=0.5):
    return [(cx + (r if i % 2 == 0 else r * inner) * math.sin(i * math.pi / 5), cz + (r if i % 2 == 0 else r * inner) * math.cos(i * math.pi / 5)) for i in range(10)]


def lock():
    reset((1024, 1024), 64, True)
    studio()
    iron = material("Iron", "5a5f6c", 0.38, 0.55)
    dark = material("DarkIron", "2c2a33", 0.5, 0.3)
    brass = material("Brass", "f2b43c", 0.32, 0.35)
    gold = material("Gold", "ffd873", 0.3, 0.3)
    chain((-5.0, 0.1, 3.5), (5.0, 0.1, -2.6), 0.35, 1.05, iron)
    chain((-5.0, 0.6, -2.6), (5.0, 0.6, 3.5), 0.35, 1.05, iron)
    shackle = [(-1.05, -0.9, 0.3)] + [(-1.05 * math.cos(math.pi * i / 24), -0.9, 1.5 + 1.05 * math.sin(math.pi * i / 24)) for i in range(25)] + [(1.05, -0.9, 0.3)]
    tube(shackle, 0.32, iron)
    rounded("Body", round_box(3.5, 2.9, 0.65, 0, -0.75), 1.3, brass, 0.2).location.y = -0.9
    rounded("Plate", round_box(2.75, 2.15, 0.4, 0, -0.75), 0.3, gold, 0.1).location.y = -1.6
    hole = [(0.42 * math.cos(a), -0.45 + 0.42 * math.sin(a)) for a in (math.radians(-55 + i * 290 / 28) for i in range(29))] + [(-0.36, -1.45), (0.36, -1.45)]
    rounded("Hole", hole, 0.16, dark, 0.03).location.y = -1.76
    for x in (-1.12, 1.12):
        for z in (0.05, -1.55):
            ball(x, -1.75, z, 0.14, brass, 0.6)
    camera((0, -40, 0.4), (0, 0, 0.4), ortho=9.4)
    # the chains fade out under the stone ring
    save(render("Lock", (512, 512)), "Lock")


def ticket():
    reset((512, 512), 64, True)
    studio()
    red, cream, gold = material("Red", "e8503a", 0.5), material("Cream", "fff0cc", 0.6), material("Gold", "ffc93c", 0.3, 0.3)

    def outline(w, h, bite):
        pts = []  # anticlockwise, a bite out of every corner
        for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            corner = [(sx * (w / 2 - bite * math.cos(a)), sz * (h / 2 - bite * math.sin(a))) for a in (i / 10 * math.pi / 2 for i in range(11))]
            pts += corner[::-1] if sx * sz > 0 else corner
        return pts

    made = []
    for back, mat, tilt, dy in ((True, material("Blue", "3d8fe0", 0.5), 16, 0.5), (False, red, -14, 0)):
        group = [
            rounded("Ticket", outline(6.4, 3.5, 0.55), 0.42, mat, 0.12),
            rounded("Paper", outline(5.5, 2.65, 0.5), 0.2, cream, 0.05),
            rounded("Star", star(0, -0.05, 1.12), 0.3, gold, 0.07),
        ]
        for i, ob in enumerate(group):
            ob.rotation_euler = (math.pi / 2, math.radians(tilt), 0)
            ob.location = (0.25 if back else -0.1, dy - (0, 0.2, 0.36)[i], 0.6 if back else -0.35)
        made += group
    camera((0, -40, 0), (0, 0, 0), ortho=7.6)
    save(render("Ticket", (256, 256)), "Ticket")


def portal_icon():
    reset((512, 512), 48, True)
    plain_light(0.8)
    sun("fff3dc", 3.4, (50, 0, -35))
    parts = place_arch(("Vines",))
    recolor(parts, {"Runes": ("7df3ff", True), "Crystals": ("8ff4ff", False), **{k: (c, True) for k, c in SWIRL_COLORS.items()}})
    lo, hi = box_of(("Stone",))
    mid = (lo + hi) / 2
    camera((mid.x, -100, mid.z), (mid.x, 0, mid.z), ortho=max(hi.x - lo.x, hi.z - lo.z) * 1.03)
    save(render("PortalIcon", (256, 256)), "PortalIcon")


ALL = {
    "World_0": world_0,
    "World_1": world_1,
    "World_2": world_2,
    "World_3": world_3,
    "Arch": lambda: arch("Arch", True),
    "ArchOff": lambda: arch("ArchOff", False),
    "Swirl": lambda: swirl("Swirl", False),
    "SwirlRim": lambda: swirl("SwirlRim", True),
    "Lock": lock,
    "Ticket": ticket,
    "PortalIcon": portal_icon,
}
LOADING = {"World_0": world_0, "World_1": world_1, "World_2": world_2, "Swirl": sharp_swirl}  # world 3 is closed

if __name__ == "__main__":
    for key, make in (LOADING if SHARP else ALL).items():
        if not ONLY or key in ONLY:
            make()
