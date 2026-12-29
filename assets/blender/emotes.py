"""The emotes as pictures: a little farmer in the real poses of assets/animation/emotes_r15.py.

    python assets/blender/emotes.py icons [name ...]            # assets/UI/Emotes/<Name>.png, for the emote menu
    python assets/blender/emotes.py film <out dir> [part of]    # the frames of a film with all five, e.g. part 0 of 4: "0/4"

Any Python with bpy. Blender's x is Roblox's x turned round, so that the farmer faces the camera (-y).
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "animation"))
import chase_r15 as rig  # noqa: E402
import emotes_r15 as emotes  # noqa: E402

OUT = os.path.join(HERE, "..", "UI", "Emotes")
FPS = 20
# Roblox (x, y up, z back) -> Blender (x, y back, z up), looking at the front
TO = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))

SKIN, SHIRT, DENIM, BOOT, STRAW, BAND = "E8AE7C", "C8402C", "3E6C9E", "6B4024", "EBC466", "9C2F22"


def rgb(hex_):
    c = [int(hex_[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1,)


def material(color, rough=0.55):
    m = bpy.data.materials.get(color)
    if not m:
        m = bpy.data.materials.new(color)
        m.use_nodes = True
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = rgb(color)
        p.inputs["Roughness"].default_value = rough
    return m


def smooth(ob, bevel=0.0):
    for f in ob.data.polygons:
        f.use_smooth = True
    if bevel:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 4
    return ob


def box(size, color, at=(0, 0, 0), bevel=0.12):
    """size and at in Roblox's axes, inside the part it belongs to."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.data.transform(Matrix.Translation(TO @ Vector(at)) @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
    ob.data.materials.append(material(color))
    return smooth(ob, bevel)


def disc(radius, height, color, at, top=None, bevel=0.04):
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=radius, radius2=top or radius, depth=height)
    ob = bpy.context.object
    ob.data.transform(Matrix.Translation(TO @ Vector(at)))
    ob.data.materials.append(material(color))
    return smooth(ob, bevel)


def ball(size, color, at):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=24, ring_count=16)
    ob = bpy.context.object
    ob.data.transform(Matrix.Translation(TO @ Vector(at)) @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
    ob.data.materials.append(material(color, 0.3))
    return smooth(ob)


def smile():
    c = bpy.data.curves.new("smile", "CURVE")
    c.dimensions, c.bevel_depth = "3D", 0.035
    s = c.splines.new("POLY")
    s.points.add(12)
    for i, q in enumerate(s.points):
        a = math.radians(205 + 130 * i / 12)
        q.co = (*(TO @ Vector((0.24 * math.cos(a), -0.02 + 0.22 * math.sin(a), -0.61))), 1)
    c.materials.append(material("5A2A1C"))
    ob = bpy.data.objects.new("smile", c)
    bpy.context.collection.objects.link(ob)
    return ob


def farmer():
    """part -> its objects; their origin is the middle of the part."""
    parts = {
        "Head": [box((1.15, 1.15, 1.15), SKIN, bevel=0.3), smile(),
                 ball((0.17, 0.25, 0.1), "2A1B14", (-0.24, 0.1, -0.56)), ball((0.17, 0.25, 0.1), "2A1B14", (0.24, 0.1, -0.56)),
                 disc(1.0, 0.09, STRAW, (0, 0.47, 0)), disc(0.63, 0.5, STRAW, (0, 0.74, 0), 0.52, 0.1), disc(0.655, 0.14, BAND, (0, 0.56, 0), 0.63)],
        "UpperTorso": [box((1.9, 1.6, 1.0), SHIRT, bevel=0.2), box((1.15, 1.0, 0.12), DENIM, (0, -0.32, -0.5), 0.05),
                       box((0.24, 1.66, 1.08), DENIM, (-0.5, 0, 0), 0.08), box((0.24, 1.66, 1.08), DENIM, (0.5, 0, 0), 0.08),
                       ball((0.17, 0.17, 0.1), "F2C34A", (-0.46, 0.08, -0.56)), ball((0.17, 0.17, 0.1), "F2C34A", (0.46, 0.08, -0.56))],
        "LowerTorso": [box((1.9, 0.55, 1.02), DENIM, bevel=0.15)],
    }
    for side in ("Left", "Right"):
        parts[side + "UpperArm"] = [box((0.8, 1.2, 0.8), SHIRT, bevel=0.26)]
        parts[side + "LowerArm"] = [box((0.72, 1.05, 0.72), SKIN, bevel=0.24), box((0.82, 0.42, 0.82), SHIRT, (0, 0.34, 0), 0.07)]
        parts[side + "Hand"] = [box((0.72, 0.5, 0.72), SKIN, bevel=0.22)]
        parts[side + "UpperLeg"] = [box((0.88, 1.25, 0.9), DENIM, bevel=0.2)]
        parts[side + "LowerLeg"] = [box((0.84, 1.15, 0.86), DENIM, bevel=0.2)]
        parts[side + "Foot"] = [box((0.9, 0.36, 1.15), BOOT, (0, 0.02, -0.06), 0.13)]
    return parts


def pose(parts, clip, t, x=0.0):
    world = rig.fk_sample(clip.sample(t % clip.length if clip.loop else min(t, clip.length)))
    for part, obs in parts.items():
        turn, at = world[part]
        m = (TO @ Matrix(turn) @ TO.transposed()).to_4x4()
        m.translation = TO @ Vector(at) + Vector((x, 0, 0))
        for ob in obs:
            ob.matrix_world = m


def scene(width, height, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.resolution_x, s.render.resolution_y = width, height
    s.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.85, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.75
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = 3.0, 0.2, (1, 0.93, 0.82)
    ob = bpy.data.objects.new("sun", sun)
    ob.rotation_euler = (math.radians(48), 0, math.radians(-32))
    s.collection.objects.link(ob)
    return s


def camera(s, middle, size, turn=16, down=8):
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale = "ORTHO", size
    ob = bpy.data.objects.new("cam", cam)
    ob.rotation_euler = (math.radians(90 - down), 0, math.radians(turn))
    ob.location = Vector(middle) + ob.rotation_euler.to_matrix() @ Vector((0, 0, 40))
    s.collection.objects.link(ob)
    s.camera = ob


# name: (clip, second of the clip)
ICONS = {
    "Emotes": ("Emote_Wave", 0.55),  # the HUD's button: only the bust
    "Wave": ("Emote_Wave", 0.34),
    "SideStep": ("Emote_SideStep", 0.25),
    "Chicken": ("Emote_Chicken", 1.2),
    "Hoedown": ("Emote_Hoedown", 2.75),
    "Disco": ("Emote_Disco", 0.0),
}
BUST = ("Head", "UpperTorso", "LeftUpperArm", "RightUpperArm", "RightLowerArm", "RightHand")
EDGE = 14  # pixels kept free round the farmer, for the outline


def outline(path, px=9):
    """In the middle, as large as it goes, with a dark brown edge so that it reads on wood and on paper."""
    from PIL import Image, ImageChops, ImageFilter

    im = Image.open(path).convert("RGBA")
    size, im = im.width, im.crop(im.getchannel("A").point(lambda v: 255 * (v > 20)).getbbox())
    k = (size - 2 * EDGE) / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    whole = Image.new("RGBA", (size, size))
    whole.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    im = whole
    a = im.getchannel("A")
    wide = a.filter(ImageFilter.GaussianBlur(px / 2)).point(lambda v: min(255, v * 9))
    edge = Image.new("RGBA", im.size, (66, 38, 20, 255))
    edge.putalpha(ImageChops.lighter(wide, a))
    edge.alpha_composite(im)
    edge.save(path)


def icons(names):
    os.makedirs(OUT, exist_ok=True)
    clips = {c.name: c for c in emotes.clips()}
    for name in names or ICONS:
        clip, t = ICONS[name]
        s = scene(512, 512, 64)
        s.render.film_transparent = True
        camera(s, (0, 0, 3), 7.4)
        parts = farmer()
        pose(parts, clips[clip], t)
        for part, obs in parts.items():
            for ob in obs:
                ob.hide_render = name == "Emotes" and part not in BUST
        s.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
        outline(s.render.filepath)


def film(out, part="0/1", seconds=8.0):
    k, n = (int(v) for v in part.split("/"))
    clips = emotes.clips()
    s = scene(960, 330, 8)
    s.render.use_persistent_data = True
    s.render.threads_mode, s.render.threads = "FIXED", 1  # run one part for each core
    s.cycles.max_bounces = 2
    gap = 5.0
    camera(s, (0, 0, 2.75), gap * 5 + 0.6, turn=0, down=10)
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.object.data.materials.append(material("86B25A", 0.9))
    farmers = [farmer() for _ in clips]
    for i in range(k, int(float(seconds) * FPS), n):
        for j, clip in enumerate(clips):
            t = i / FPS
            if not clip.loop:
                t %= clip.length + 0.4
            pose(farmers[j], clip, t, (j - 2) * gap)
        s.render.filepath = os.path.join(os.path.abspath(out), f"{i:04d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or ["icons"]
    icons(rest) if what == "icons" else film(*rest)
