"""Farmerville UI art: the inside of the bag behind the inventory, and the inventory's tab icons.

Run (Blender 5.x as a Python module):
    python assets/blender/ui.py                # render, export
    python assets/blender/ui.py --only bag     # or: icons
    python assets/blender/ui.py --fast         # few samples, for iteration

Each picture is modelled and lit here, rendered straight on, and saved to assets/textures/. It is
then exported as the texture of a flat panel (assets/UI/UI_*.glb), so it is imported into Studio
with the other meshes. The game never shows the panel: src/client/UI/Art.luau puts its texture in
an ImageLabel.

UI_BagInterior is drawn as a 9-slice: everything within RIM pixels of an edge (leather rim,
stitches) keeps its shape and the lining stretches. UI_InventoryIcons is a strip of 256-pixel
icons in the order of ICONS. Both are repeated in Art.luau, so change them together.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
OUT_DIR = os.path.join(ASSETS, "UI")
FAST = "--fast" in sys.argv

BAG_W, BAG_H = 1024, 656
RIM = 48
CELL = 256
ICONS = ["animals", "fences", "food_water", "decor"]
PX = 0.01  # one pixel of the bag picture in Blender units


def srgb(rgb):
    out = []
    for c in rgb:
        c /= 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1)


def reset(w, h, samples, transparent=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 12 if FAST else samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("World")
    return sc


def material(name, color, rough=0.8, grain=None, color2=None):
    """Plain painted material; `grain` = (scale, strength) adds a leathery bump and mottling."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb(color)
    bsdf.inputs["Roughness"].default_value = rough
    if grain:
        scale, strength = grain
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        mottle = nt.nodes.new("ShaderNodeTexNoise")
        mottle.inputs["Scale"].default_value = 1.3
        mottle.inputs["Detail"].default_value = 6
        ramp = nt.nodes.new("ShaderNodeMix")
        ramp.data_type = "RGBA"
        ramp.inputs["A"].default_value = srgb(color)
        ramp.inputs["B"].default_value = srgb(color2 or color)
        spread = nt.nodes.new("ShaderNodeMapRange")
        spread.inputs["From Min"].default_value = 0.35
        spread.inputs["From Max"].default_value = 0.65
        cells = nt.nodes.new("ShaderNodeTexVoronoi")
        cells.inputs["Scale"].default_value = scale
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = 0.02
        link = nt.links.new
        link(geo.outputs["Position"], mottle.inputs["Vector"])
        link(geo.outputs["Position"], cells.inputs["Vector"])
        link(mottle.outputs[0], spread.inputs["Value"])
        link(spread.outputs["Result"], ramp.inputs["Factor"])
        link(ramp.outputs["Result"], bsdf.inputs["Base Color"])
        link(cells.outputs["Distance"], bump.inputs["Height"])
        link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def mesh_object(name, verts, faces, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def light(kind, energy, loc, target=(0, 0, 0), size=1.0, color=(255, 240, 214)):
    data = bpy.data.lights.new(kind, kind)
    data.energy = energy
    data.color = srgb(color)[:3]
    if kind == "AREA":
        data.size = size
    else:
        data.angle = size
    ob = bpy.data.objects.new(kind, data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ob)
    return ob


def camera(loc, target, ortho):
    data = bpy.data.cameras.new("Camera")
    data.type = "ORTHO"
    data.ortho_scale = ortho
    ob = bpy.data.objects.new("Camera", data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ob)
    bpy.context.scene.camera = ob


# ---------------------------------------------------------------------------
# Inside of the bag
# ---------------------------------------------------------------------------

def rounded_rect(half_w, half_h, r, step=0.02):
    """Evenly spaced points round a rounded rectangle, with the direction of travel at each."""
    corners = [(half_w - r, half_h - r, 0), (-half_w + r, half_h - r, 90),
               (-half_w + r, -half_h + r, 180), (half_w - r, -half_h + r, 270)]
    dense = []
    for cx, cy, a0 in corners:
        for i in range(25):
            a = math.radians(a0 + 90 * i / 24)
            dense.append(Vector((cx + r * math.cos(a), cy + r * math.sin(a), 0)))
    out = []
    n = len(dense)
    lengths = [(dense[(i + 1) % n] - dense[i]).length for i in range(n)]
    count = round(sum(lengths) / step)
    step = sum(lengths) / count
    i, walked = 0, 0.0
    for k in range(count):
        at = k * step
        while walked + lengths[i] < at:
            walked += lengths[i]
            i += 1
        d = (dense[(i + 1) % n] - dense[i]).normalized()
        out.append((dense[i] + d * (at - walked), d))
    return out


def band(name, half_w, half_h, r, width, height, mat):
    """A rolled strip of leather following a rounded rectangle."""
    ring = rounded_rect(half_w, half_h, r)
    seg = 12
    verts, faces = [], []
    for p, d in ring:
        out = Vector((d.y, -d.x, 0))
        for j in range(seg + 1):
            a = math.pi * j / seg
            verts.append(p + out * (width / 2 * math.cos(a)) + Vector((0, 0, height * math.sin(a) ** 0.6)))
    n = len(ring)
    for i in range(n):
        for j in range(seg):
            a, b = i * (seg + 1) + j, ((i + 1) % n) * (seg + 1) + j
            faces.append((a, b, b + 1, a + 1))
    return mesh_object(name, verts, faces, mat)


def stitches(points, z, mat, length=0.13, radius=0.017):
    for p, d in points:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1, location=(p.x, p.y, z))
        ob = bpy.context.object
        ob.scale = (length / 2, radius, radius)
        ob.rotation_euler = (0, 0, math.atan2(d.y, d.x) + 0.12)
        ob.data.materials.append(mat)
        ob.data.shade_smooth()


def lining(hw, hh, mat):
    """The cloth at the back: folds hanging from the mouth of the bag and fading downwards."""
    nx, ny = (320, 200) if FAST else (800, 500)
    x = np.linspace(-hw, hw, nx)
    y = np.linspace(-hh, hh, ny)
    X, Y = np.meshgrid(x, y)
    down = (hh - Y) / (2 * hh)  # 0 at the top, 1 at the bottom
    fan = X * (1 + 0.16 * down) + 0.10 * np.sin(1.3 * Y + 0.6)
    rng = np.random.default_rng(7)
    Z = np.zeros_like(X)
    for _ in range(14):
        c, w = rng.uniform(-hw, hw), rng.uniform(0.12, 0.34)
        reach = rng.uniform(0.6, 1.3)
        Z += rng.uniform(0.16, 0.34) * np.exp(-((fan - c) / w) ** 2) * np.clip(1 - down / reach, 0, 1) ** 0.8
        # and slack gathering at the bottom
        c, w = rng.uniform(-hw, hw), rng.uniform(0.3, 0.8)
        Z += rng.uniform(0.10, 0.22) * np.exp(-((X + 0.3 * (Y + hh) - c) / w) ** 2) * np.clip((down - 0.55) / 0.45, 0, 1)
    # hollow in the middle, rising to the sides
    Z += 0.5 * (np.abs(X / hw) ** 5 + np.abs(Y / hh) ** 7) - 0.95
    Z = np.minimum(Z, -0.1)  # never through the rim
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange(nx * ny).reshape(ny, nx)
    faces = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return mesh_object("Lining", verts.tolist(), faces.tolist(), mat)


def bag():
    sc = reset(BAG_W, BAG_H, 96)
    hw, hh = BAG_W * PX / 2, BAG_H * PX / 2
    cloth = material("Lining", (112, 74, 46), 0.9, (26, 0.25), (88, 56, 34))
    leather = material("Leather", (142, 88, 48), 0.55, (16, 0.5), (116, 68, 36))
    edge = material("Edge", (96, 56, 30), 0.6, (16, 0.3), (82, 46, 24))
    thread = material("Thread", (232, 200, 140), 0.8)
    lining(hw, hh, cloth)
    # leather under the corners, outside the curve of the rim
    mesh_object("Corners", [(-hw, -hh, -0.02), (hw, -hh, -0.02), (hw, hh, -0.02), (-hw, hh, -0.02),
                            (-hw + .2, -hh + .2, -0.02), (hw - .2, -hh + .2, -0.02), (hw - .2, hh - .2, -0.02),
                            (-hw + .2, hh - .2, -0.02)],
                [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], leather, False)
    band("Rim", hw - 0.13, hh - 0.13, 0.2, 0.34, 0.10, leather)
    band("Piping", hw - 0.31, hh - 0.31, 0.12, 0.07, 0.07, edge)
    ring = rounded_rect(hw - 0.15, hh - 0.15, 0.18, 0.2)
    stitches(ring, 0.105, thread)
    # light falls in through the open top
    light("AREA", 560, (-7, 5.5, 4.5), (0, 0.3, 0), 4)
    light("AREA", 130, (5, 1, 7), (0, 0, 0), 6, (255, 222, 190))
    sc.world.color = (0.12, 0.09, 0.07)
    camera((0, 0, 10), (0, 0, 0), BAG_W * PX)
    return render(sc, "ui_bag_interior")


# ---------------------------------------------------------------------------
# Tab icons
# ---------------------------------------------------------------------------

def load(path, loc=(0, 0, 0), scale=1.0, yaw=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, path))
    root = bpy.data.objects.new("Root", None)
    bpy.context.collection.objects.link(root)
    for ob in set(bpy.data.objects) - before - {root}:
        if ob.name.startswith("Icosphere"):  # the importer's bone shape
            ob.hide_render = True
        if ob.type == "ARMATURE":  # stand still, not in whichever clip came last
            ob.animation_data_clear()
            for bone in ob.pose.bones:
                bone.matrix_basis.identity()
        if ob.parent is None:
            ob.parent = root
    root.location, root.scale, root.rotation_euler = loc, (scale,) * 3, (0, 0, math.radians(yaw))
    return root


def box(size, loc, mat, bevel=0.06, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width, mod.segments = bevel, 3
    ob.data.materials.append(mat)
    ob.data.shade_smooth()
    return ob


def cylinder(r, h, loc, mat, r2=None, verts=40):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=h, location=loc)
    ob = bpy.context.object
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width, mod.segments = 0.05, 3
    ob.data.materials.append(mat)
    ob.data.shade_smooth()
    return ob


def icon_animals():
    load("Animals/Cow_Holstein.glb", yaw=180)
    return (8, -9, 4.5), (0, -0.75, 2.05), 6.3


def icon_fences():
    wood = material("Post", (190, 136, 86), 0.75, (6, 0.2), (168, 114, 68))
    rail = material("Rail", (218, 170, 116), 0.75, (6, 0.2), (198, 146, 94))
    for x in (-2.2, 0, 2.2):
        box((0.62, 0.62, 3.5), (x, 0, 1.75), wood, 0.1)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.52, radius2=0.05, depth=0.45,
                                        location=(x, 0, 3.7), rotation=(0, 0, math.radians(45)))
        bpy.context.object.data.materials.append(wood)
    for z in (1.0, 2.5):
        box((6.2, 0.26, 0.62), (0, -0.36, z), rail, 0.08)
    return (4, -10, 4.5), (0, 0, 1.95), 6.7


def icon_food_water():
    load("Water/Trough_Wooden.glb", (0, 0.5, 0))
    water = material("Water", (84, 178, 226), 0.12)
    box((7.0, 2.7, 0.1), (0, 0.5, 2.2), water, 0.02)
    # a sack of feed with grain heaped on top, leaning on the front
    sack = material("Sack", (222, 192, 142), 0.9, (30, 0.4), (204, 170, 118))
    grain = material("Grain", (246, 196, 74), 0.7)
    cylinder(1.25, 2.3, (1.5, -2.5, 1.15), sack, 1.1)
    bpy.ops.mesh.primitive_torus_add(location=(1.5, -2.5, 2.3), major_radius=1.05, minor_radius=0.2)
    bpy.context.object.data.materials.append(sack)
    bpy.context.object.data.shade_smooth()
    rng = random.Random(3)
    for _ in range(240):
        r, a = 1.0 * math.sqrt(rng.random()), rng.uniform(0, math.tau)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.15,
                                             location=(1.5 + r * math.cos(a), -2.5 + r * math.sin(a),
                                                       2.3 + 0.75 * (1 - r * r)))
        bpy.context.object.data.materials.append(grain)
        bpy.context.object.data.shade_smooth()
    return (4.5, -10, 7.5), (0.1, -0.5, 1.45), 8.3


def icon_decor():
    load("Trees/Tree_Broadleaf_A.glb", (-0.6, 1.2, 0), 0.155)
    load("Lamps/Lamp_Garden_Short.glb", (2.1, -0.6, 0), 0.95)
    load("Flowers/Flowers_Tulip.glb", (0.5, -1.7, 0), 1.0)
    load("Flowers/Flowers_Tulip.glb", (-1.5, -1.5, 0), 0.95, 70)
    return (3, -10, 4.5), (0.1, 0, 2.65), 6.3


def icons():
    strip = np.zeros((CELL, CELL * len(ICONS), 4), np.float32)
    for i, name in enumerate(ICONS):
        sc = reset(CELL, CELL, 96, True)
        loc, target, ortho = globals()["icon_" + name]()
        light("SUN", 3.4, (-4, -6, 9), size=0.4)
        light("SUN", 1.0, (7, -5, 3), size=0.8, color=(210, 226, 255))
        sc.world.color = (0.42, 0.42, 0.45)
        camera(loc, target, ortho)
        path = render(sc, "_icon_" + name)
        img = bpy.data.images.load(path)
        px = np.empty(CELL * CELL * 4, np.float32)
        img.pixels.foreach_get(px)
        strip[:, i * CELL:(i + 1) * CELL] = px.reshape(CELL, CELL, 4)
        os.remove(path)
    out = bpy.data.images.new("strip", CELL * len(ICONS), CELL, alpha=True)
    out.pixels.foreach_set(strip.ravel())
    out.filepath_raw = os.path.join(ASSETS, "textures", "ui_inventory_icons.png")
    out.file_format = "PNG"
    out.save()
    return out.filepath_raw


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def render(sc, name):
    sc.render.filepath = os.path.join(ASSETS, "textures", name + ".png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath


def export_panel(name, path, alpha):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img = bpy.data.images.load(path)
    w, h = img.size[0] * PX, img.size[1] * PX
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = nt.nodes["Principled BSDF"]
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    ob = mesh_object(name, [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [(0, 1, 2, 3)], mat, False)
    uv = ob.data.uv_layers.new()
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT_DIR, name + ".glb"), export_format="GLB")


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if only in (None, "bag"):
        export_panel("UI_BagInterior", bag(), False)
    if only in (None, "icons"):
        export_panel("UI_InventoryIcons", icons(), True)
