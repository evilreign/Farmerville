"""The picture of the cobblestone path: round, domed stones of many sizes, close together in sand with a little moss.

    python assets/blender/path_cobble.py [out.png [samples]]     # also: path_sheets.py land_path_cobble

Writes assets/textures/Path_land_path_cobble.png. It repeats every CELL studs without a seam, and has no turn after which it
looks the same: LOOKS in src/shared/PathLayers.luau has to say so too.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

CELL = 8.0
PIXELS = 1024
STONES = 92
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textures", "Path_land_path_cobble.png")
# Lilac grey as the rocks of the game, and warm stones between them. The number: how many of each.
TONES = [((158, 156, 169), 5), ((177, 173, 184), 5), ((190, 180, 174), 4), ((204, 193, 176), 3), ((146, 145, 157), 3), ((192, 174, 160), 1)]
SAND, SAND_DARK, MOSS, MOSS_LIGHT = (204, 178, 136), (180, 152, 114), (112, 146, 72), (142, 176, 86)


def linear(c):
    return [(v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in c]


def clip(poly, a, b, c):
    """The part of a polygon where a x + b y <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def centre(poly):
    a = x = y = 0.0
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        w = p[0] * q[1] - q[0] * p[1]
        a, x, y = a + w, x + (p[0] + q[0]) * w, y + (p[1] + q[1]) * w
    return x / (3 * a), y / (3 * a)


def around(points, p, gap=0.0):
    """What is nearer to `p` than to any other point, on ground that repeats; `gap` studs are left free all round."""
    poly = [(p[0] + x, p[1] + y) for x, y in ((-2, -2), (2, -2), (2, 2), (-2, 2))]
    for q in points:
        for i in (-CELL, 0, CELL):
            for j in (-CELL, 0, CELL):
                dx, dy = q[0] + i - p[0], q[1] + j - p[1]
                d = math.hypot(dx, dy)
                if 1e-6 < d < 4:
                    a, b = dx / d, dy / d
                    poly = clip(poly, a, b, a * p[0] + b * p[1] + d / 2 - gap / 2)
    return poly


def layout(rng):
    """The stones' middles: even enough that none is tiny, uneven enough that no two are alike."""
    points = []
    while len(points) < STONES:                                    # the farthest of a few tries
        tries = [(rng.uniform(0, CELL), rng.uniform(0, CELL)) for _ in range(6)]
        far = lambda p: min((math.hypot((p[0] - q[0] + CELL / 2) % CELL - CELL / 2, (p[1] - q[1] + CELL / 2) % CELL - CELL / 2) for q in points), default=1)
        points.append(max(tries, key=far))
    for _ in range(3):
        points = [centre(around(points, p)) for p in points]
    return points


def rounded(poly, soft=0.12, n=56):
    """The outline with its corners worn off: each point becomes the mean of those within about `soft` studs."""
    p = np.array(poly)
    step = np.hypot(*(np.roll(p, -1, 0) - p).T)
    way = np.concatenate([[0], np.cumsum(step)])
    t = np.arange(n) * way[-1] / n
    p = np.stack([np.interp(t, way, np.append(p[:, i], p[0, i])) for i in (0, 1)], -1)
    f = np.exp(-2 * (np.pi * soft * np.fft.fftfreq(n, way[-1] / n)) ** 2)
    return [tuple(q) for q in np.fft.ifft(np.fft.fft(p, axis=0) * f[:, None], axis=0).real]


def periodic(seed, size):
    """Soft blotches about `size` studs across, 0 to 1, that repeat every CELL studs."""
    n = PIXELS // 2
    f = np.fft.fftfreq(n, CELL / n)
    fx, fy = np.meshgrid(f, f)
    a = np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).standard_normal((n, n))) * np.exp(-2 * (np.pi * size / 2) ** 2 * (fx ** 2 + fy ** 2))).real
    lo, hi = np.percentile(a, (2, 98))
    return np.clip((a - lo) / (hi - lo), 0, 1)


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def matte(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out, shade = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfDiffuse")
    links.new(shade.outputs[0], out.inputs[0])
    return nodes, links, shade, m


def mesh(name, verts, faces, colours, material):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    at = me.color_attributes.new("Tone", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", np.hstack([np.array(colours, dtype=np.float32), np.ones((len(colours), 1), np.float32)]).ravel())
    me.materials.append(material)
    return bpy.data.objects.new(name, me)


def dome(verts, faces, colours, poly, height, tint, seed, lean=(0.0, 0.0), rings=12):
    """A stone: steep at its sides, nearly flat on top, a little uneven."""
    c = centre(poly)
    n = len(poly)
    first = len(verts)
    for r in range(rings + 1):
        s = math.cos(r / rings * math.pi / 2) if r < rings else 0.0
        for x, y in poly if r < rings else [c]:
            dx, dy = (x - c[0]) * s, (y - c[1]) * s
            at = Vector((c[0] + dx, c[1] + dy, seed * 3.7))
            z = height * (1 - s ** 2.7) ** (1 / 2.2) + lean[0] * dx + lean[1] * dy + 0.022 * noise.noise(at * 2.6) * (1 - s ** 4)
            verts.append((at.x, at.y, z))
            tone = 1 + 0.10 * noise.noise(at * 1.7) + 0.07 * noise.noise(at * 5.5) + 0.06 * (1 - s) - 0.10 * s ** 6
            colours.append([v * tone for v in tint])
    for r in range(rings - 1):
        for i in range(n):
            a, b = first + r * n + i, first + r * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    top = first + rings * n
    faces.extend((top - n + i, top - n + (i + 1) % n, top) for i in range(n))


def build():
    rng = random.Random(21)
    points = layout(rng)
    moss = periodic(5, 1.5)
    at = lambda a, x, y: a[int((y % CELL) / CELL * len(a)) % len(a), int((x % CELL) / CELL * len(a)) % len(a)]
    bag = [t for t, count in TONES for _ in range(count)]
    verts, faces, colours = [], [], []
    picked = []
    for n, p in enumerate(points):
        near = [t for q, t in picked if math.hypot((p[0] - q[0] + CELL / 2) % CELL - CELL / 2, (p[1] - q[1] + CELL / 2) % CELL - CELL / 2) < 1.15]
        tint = rng.choice([t for t in bag if t not in near] or bag)     # neighbours differ
        picked.append((p, tint))
        poly = rounded(around(points, p, rng.uniform(0.015, 0.05)))
        light = rng.uniform(0.95, 1.04)
        lean = (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05))
        dome(verts, faces, colours, poly, rng.uniform(0.2, 0.27), linear([v * light for v in tint]), n, lean)
    # Pebbles where three stones leave room, and little cushions of moss where it grows.
    corners = {}
    for p in points:
        for x, y in around(points, p):
            corners[round(x % CELL, 2) % CELL, round(y % CELL, 2) % CELL] = (x % CELL, y % CELL)
    for n, (x, y) in enumerate(corners.values()):
        green = at(moss, x, y) > 0.74
        if not green and rng.random() < 0.55:
            continue
        r = rng.uniform(0.07, 0.11) if green else rng.uniform(0.06, 0.085)
        poly = [(x + r * (1 + 0.14 * math.sin(2 * a + n)) * math.cos(a), y + r * (1 + 0.14 * math.sin(2 * a + n)) * math.sin(a)) for a in [math.tau * i / 20 for i in range(20)]]
        tint = [a + (b - a) * rng.random() for a, b in zip(MOSS, MOSS_LIGHT)] if green else rng.choice(TONES[1:4])[0]
        dome(verts, faces, colours, poly, 0.13 if green else 0.1, linear(tint), 200 + n, rings=6)
    nodes, links, shade, m = matte("Stone")
    tone = nodes.new("ShaderNodeVertexColor")
    tone.layer_name = "Tone"
    links.new(tone.outputs[0], shade.inputs[0])
    stones = mesh("Stones", verts, faces, colours, m)

    # The bed: sand, darker in places, and moss.
    grain = 0.6 * periodic(6, 0.5) + 0.4 * periodic(7, 0.06)
    sand = np.array(linear(SAND_DARK)) + (np.array(linear(SAND)) - linear(SAND_DARK)) * grain[..., None]
    green = np.array(linear(MOSS)) + (np.array(linear(MOSS_LIGHT)) - linear(MOSS)) * grain[..., None]
    k = smooth(moss + 0.2 * (grain - 0.5), 0.64, 0.84)[..., None]
    bed = sand * (1 - k) + green * k
    im = bpy.data.images.new("bed", len(bed), len(bed), float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate([bed, np.ones_like(bed[..., :1])], -1).astype(np.float32).ravel())
    im.update()
    nodes, links, shade, m = matte("Bed")
    where, scale, tex = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeVectorMath"), nodes.new("ShaderNodeTexImage")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / CELL
    tex.image = im
    links.new(where.outputs["Position"], scale.inputs[0])
    links.new(scale.outputs[0], tex.inputs[0])
    links.new(tex.outputs[0], shade.inputs[0])
    e = 2 * CELL
    bed = mesh("Bed", [(-e, -e, 0.02), (e, -e, 0.02), (e, e, 0.02), (-e, e, 0.02)], [(0, 1, 2, 3)], [(1, 1, 1)] * 4, m)
    return stones, bed


def render(out=OUT, samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    stones, bed = build()
    sc.collection.objects.link(bed)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            c = stones.copy()
            c.location = (i * CELL, j * CELL, 0)
            sc.collection.objects.link(c)
    # Mostly light from all of the sky: the game has a sun of its own, and a path can lie any way round.
    sc.world = bpy.data.worlds.new("Sky")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.92
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle = 0.95, math.radians(40)
    sun.rotation_euler = (math.radians(-38), math.radians(-30), 0)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", CELL
    cam.location = (CELL / 2, CELL / 2, 10)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = samples, False
    sc.render.resolution_x = sc.render.resolution_y = PIXELS
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    sc.render.dither_intensity = 0
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGB"
    sc.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(PIXELS, PIXELS, 4)[..., :3]
    print("cobble seam %.4f, inside %.4f, mean %s" % (abs(a[0] - a[-1]).mean() + abs(a[:, 0] - a[:, -1]).mean(), abs(a[100] - a[101]).mean() + abs(a[:, 100] - a[:, 101]).mean(),
                                                      (a.mean((0, 1)) * 255).round()), flush=True)


if __name__ == "__main__":
    render(*sys.argv[1:2], *map(int, sys.argv[2:3]))
