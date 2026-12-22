"""The inside of the bag behind Farmerville's inventory.

Run (Blender 5.x as a Python module):
    python assets/blender/ui.py                # render and write BagLining.luau
    python assets/blender/ui.py --fast         # few samples, for iteration
    python assets/blender/ui.py --no-render    # only rewrite BagLining.luau from the last render

The bag is modelled and lit here and rendered straight on to assets/textures/ui_bag_interior.png.
A picture would need an upload id before Roblox could show it, so the soft shading of the lining
(folds, shadow under the rim) is written to src/client/UI/BagLining.luau as brightness numbers
instead, and BagBackground.luau draws it with gradients. The rim and stitches are drawn in code.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
FAST = "--fast" in sys.argv

BAG_W, BAG_H = 1024, 656
RIM_PX = 36  # the lining starts this far in
COLS, ROWS = 58, 72  # COLS is 3 gradients of 19 steps, plus one: see BagBackground.luau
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
# Output
# ---------------------------------------------------------------------------

def render(sc, name):
    sc.render.filepath = os.path.join(ASSETS, "textures", name + ".png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath


def write_lining(path):
    """Average the lining into a COLS x ROWS grid of brightness, two hex digits a cell."""
    img = bpy.data.images.load(path)
    px = np.empty(BAG_W * BAG_H * 4, np.float32)
    img.pixels.foreach_get(px)
    grey = px.reshape(BAG_H, BAG_W, 4)[::-1, :, :3].mean(2)
    grey = grey[RIM_PX:-RIM_PX, RIM_PX:-RIM_PX]
    rows = [r.mean(0) for r in np.array_split(grey, ROWS)]
    grid = np.array([[c.mean() for c in np.array_split(r, COLS)] for r in rows])
    lo, hi = np.percentile(grid, [0.5, 99.5])
    grid = np.clip((grid - lo) / (hi - lo) * 255, 0, 255).astype(int)
    out = os.path.join(ASSETS, "..", "src", "client", "UI", "BagLining.luau")
    with open(out, "w", newline="\n") as f:
        f.write("-- Written by assets/blender/ui.py. Brightness of the bag's lining, top row first:\n"
                "-- two hex digits a cell, 00 darkest and FF lightest.\nreturn {\n")
        for row in grid:
            f.write('\t"' + "".join("%02X" % v for v in row) + '",\n')
        f.write("}\n")


if __name__ == "__main__":
    picture = os.path.join(ASSETS, "textures", "ui_bag_interior.png")
    if "--no-render" not in sys.argv:
        picture = bag()
    write_lining(picture)
