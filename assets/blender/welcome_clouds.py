"""The clouds in the sky behind the world portal that spell "Welcome to Farmerville".

    python assets/blender/welcome_clouds.py                      # all three pictures, about a minute and a half, then the preview
    python assets/blender/welcome_clouds.py --only Farme         # one of them
    python assets/blender/welcome_clouds.py --draft              # small and grainy, to judge a change

Writes assets/UI/Sky/Welcome.png, Farme.png and Rville.png, and prints where each one goes in the sign. That table is LAYERS
in src/client/WelcomeClouds.luau: copy it over when it changes. Upload each picture as an image and put its number in
src/shared/Config/UIArt.luau (Sky).

The letters are real cloud: balls laid along their strokes are melted together and filled with fog, noise eats into the edges,
and the sun shines through what is left. The game shows them as flat pictures that turn to the player, because a picture of
fog keeps its soft edges and costs a phone almost nothing.
1 unit = 1 stud. The words face -Y, z is up.
"""
import math
import os
import random
import sys

import bpy
import bmesh  # after bpy, which brings it
import numpy as np
from mathutils import Vector
from PIL import Image
from scipy import ndimage

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "assets", "UI", "Sky")
PREVIEW = os.path.join(ROOT, "assets", "previews", "welcome_clouds.png")

CAP = 60.0          # studs from the foot to the top of a capital in "Farmerville"
SMALL = 0.8         # "Welcome to" beside that
STROKE = 0.15       # half the thickness of a stroke, in capitals, before the noise eats into it
XH = 0.76           # the middle of the stroke along the top of a small letter
GAP = 0.06          # air between two letters
SPACE = 0.42
BEND = 0.00036      # how much the lines arch, per stud
TOP_LINE = 83.0     # the foot of "Welcome to" above the foot of "Farmerville"
WIDTH = 1024        # pixels across a picture, the most Roblox keeps
EDGE = 9.0          # clear studs round the cloud in a picture


# ---------------------------------------------------------------------------
# The letters: strokes as lists of points, in capitals, from the baseline up
# ---------------------------------------------------------------------------

def arc(cx, cy, rx, ry, a0, a1, n=28):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


H = XH / 2
S = 0.02            # the straight strokes stand this far up, so that round and straight feet look level
GLYPHS = {
    "W": [[(0, 1), (0.27, S), (0.54, 0.76), (0.81, S), (1.08, 1)]],
    "F": [[(0, S), (0, 1), (0.60, 1)], [(0, 0.53), (0.48, 0.53)]],
    "e": [[(0.03, H), (0.66, H)] + arc(0.34, H, 0.34, H, 0, 306)],
    "l": [[(0, S), (0, 1.04)]],
    "c": [arc(0.33, H, 0.33, H, 48, 312)],
    "o": [arc(0.35, H, 0.35, H, 0, 360)],
    "m": [[(0, S), (0, XH)], arc(0.21, XH - 0.21, 0.21, 0.21, 180, 0) + [(0.42, S)], arc(0.63, XH - 0.21, 0.21, 0.21, 180, 0) + [(0.84, S)]],
    "t": [[(0.2, 0.98), (0.2, 0.2)] + arc(0.38, 0.2, 0.18, 0.18, 180, 290), [(0, XH), (0.46, XH)]],
    "a": [arc(0.33, H, 0.33, H, 0, 360), [(0.66, XH), (0.66, S)]],
    "r": [[(0, S), (0, XH)], arc(0.27, XH - 0.27, 0.27, 0.27, 180, 62)],
    "v": [[(0, XH), (0.3, S), (0.6, XH)]],
    "i": [[(0, S), (0, XH - 0.04)], [(0, 1.07), (0, 1.071)]],
}


def along(points, step):
    """Points every `step` along a stroke, its ends included."""
    pts = [np.array(p, float) for p in points]
    lens = [np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])]
    total = sum(lens)
    n = max(1, round(total / step))
    out = []
    for i in range(n + 1):
        d = total * i / n
        for a, b, L in zip(pts, pts[1:], lens):
            if d <= L + 1e-9:
                out.append(a + (b - a) * (d / L if L else 0))
                break
            d -= L
        else:
            out.append(pts[-1])
    return out


def letter_balls(char, rng):
    """(x, depth, height, radius) of every ball in a letter."""
    balls = []
    for stroke in GLYPHS[char]:
        for p in along(stroke, 0.05):                              # the letter itself, even enough to read
            balls.append((p[0], 0.0, p[1], STROKE * rng.uniform(0.92, 1.04)))
        for p in along(stroke, 0.12):                              # billows that swell out of it, mostly forward
            a = rng.uniform(0, 2 * math.pi)
            d = STROKE * rng.uniform(0.3, 0.62)
            balls.append((p[0] + d * math.cos(a) * 0.7, -abs(d * math.sin(a)) * 1.4, p[1] + d * math.cos(a + 1.3) * 0.7, STROKE * rng.uniform(0.6, 0.95)))
    return balls


def width_of(char):
    xs = [p[0] for s in GLYPHS[char] for p in s]
    return max(xs)


def line_balls(text, size, base, rng):
    """The balls of a line of words centred on x = 0, one list for each word, in studs."""
    x, spots = 0.0, []
    for ch in text:
        if ch == " ":
            x += SPACE - GAP
            spots.append(None)
            continue
        spots.append(x)
        x += width_of(ch) + 2 * STROKE + GAP
    half = (x - GAP - 2 * STROKE) / 2
    words, now = [], []
    for ch, at in zip(text, spots):
        if at is None:
            words.append(now)
            now = []
            continue
        w = width_of(ch)
        mid = at + w / 2 - half
        turn = -2 * BEND * mid * size * 0.8                               # the letter leans along with the arch
        for bx, by, bz, r in letter_balls(ch, rng):
            dx, dz = bx - w / 2, bz - 0.35
            px = mid + dx * math.cos(turn) - dz * math.sin(turn)
            pz = 0.35 + dx * math.sin(turn) + dz * math.cos(turn) - BEND * mid * mid * size
            now.append((px * size, by * size, base + pz * size, r * size))
    words.append(now)
    return words


def layers():
    """The balls of each picture. "Farmerville" is cut in two between letters, so that no seam runs through a cloud."""
    rng = random.Random(27)
    farm, = line_balls("Farmerville", CAP, 0.0, rng)
    top = [b for word in line_balls("Welcome to", CAP * SMALL, TOP_LINE, rng) for b in word]
    xs = sorted((b[0] - b[3], b[0] + b[3]) for b in farm)          # the clear gaps between letters
    reach, gaps = xs[0][1], []
    for lo, hi in xs:
        if lo > reach:
            gaps.append((reach + lo) / 2)
        reach = max(reach, hi)
    cut = min(gaps, key=abs)
    print("cut at", round(cut, 1), "gaps", [round(g) for g in gaps])
    return {"Welcome": top, "Farme": [b for b in farm if b[0] < cut], "Rville": [b for b in farm if b[0] > cut]}


# ---------------------------------------------------------------------------
# Balls to cloud
# ---------------------------------------------------------------------------

def skin(balls):
    """One closed skin round all the balls."""
    unit = bmesh.new()
    bmesh.ops.create_icosphere(unit, subdivisions=3, radius=1.0)
    v = np.array([x.co[:] for x in unit.verts])
    f = np.array([[x.index for x in p.verts] for p in unit.faces])
    unit.free()
    b = np.array(balls)
    verts = (v[None] * b[:, 3, None, None] + b[:, None, :3]).reshape(-1, 3)
    faces = (f[None] + (np.arange(len(b)) * len(v))[:, None, None]).reshape(-1, 3)
    me = bpy.data.meshes.new("skin")
    me.from_pydata(verts.tolist(), [], faces.tolist())
    o = bpy.data.objects.new("skin", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("melt", "REMESH")
    m.mode, m.voxel_size = "VOXEL", 1.0
    o.hide_render = True
    return o


def fog(o, mat):
    """Fills the skin with fog that thickens inwards."""
    data = bpy.data.volumes.new("fog")
    data.materials.append(mat)
    vo = bpy.data.objects.new("fog", data)
    bpy.context.scene.collection.objects.link(vo)
    m = vo.modifiers.new("fill", "MESH_TO_VOLUME")
    m.object, m.resolution_mode, m.voxel_size, m.interior_band_width, m.density = o, "VOXEL_SIZE", 0.8, 8.0, 1.0
    return vo


def cloud_material():
    mat = bpy.data.materials.new("cloud")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new

    def math_(op, a, b):
        n = new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                link(x, n.inputs[i])
        return n.outputs[0]

    here = new("ShaderNodeTexCoord").outputs["Object"]

    def noise(scale, detail, rough):
        n = new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        link(here, n.inputs["Vector"])
        return n.outputs[0]

    depth = new("ShaderNodeAttribute")
    depth.attribute_name = "density"
    eaten = math_("MULTIPLY", math_("SUBTRACT", noise(0.075, 7, 0.64), 0.30), 1.45)
    clamp = new("ShaderNodeClamp")
    link(math_("MULTIPLY", math_("SUBTRACT", depth.outputs["Fac"], eaten), 2.4), clamp.inputs[0])
    scatter = new("ShaderNodeVolumeScatter")
    scatter.inputs["Color"].default_value = (1, 1, 1, 1)
    scatter.inputs["Anisotropy"].default_value = 0.2
    link(math_("MULTIPLY", clamp.outputs[0], 0.5), scatter.inputs["Density"])
    out = new("ShaderNodeOutputMaterial")
    link(scatter.outputs[0], out.inputs["Volume"])
    return mat


def stage(draft):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 20 if draft else 40
    sc.cycles.use_denoising = not draft
    sc.cycles.volume_bounces, sc.cycles.max_bounces = 8, 12
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    bg = next(x for x in w.node_tree.nodes if x.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.46, 0.64, 1.0, 1), 0.7
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 6.5, 0.1, (1, 0.95, 0.86)
    sun.rotation_euler = Vector((0.45, 0.6, -0.95)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.clip_end = "ORTHO", 2000
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.collection.objects.link(cam)
    sc.camera = cam


def box(balls):
    b = np.array(balls)
    lo = (b[:, (0, 2)] - b[:, 3:]).min(0) - EDGE
    hi = (b[:, (0, 2)] + b[:, 3:]).max(0) + EDGE
    return lo, hi


def bleed(path):
    """Gives the clear pixels the colour of the cloud beside them, or a dark rim shows when the game shrinks the picture."""
    px = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    a = px[..., 3] / 255
    a[a < 0.012] = 0
    near, wide = np.zeros(px.shape[:2] + (3,), np.float32), np.zeros(px.shape[:2] + (3,), np.float32)
    for size, to in ((1.2, near), (14.0, wide)):
        w = ndimage.gaussian_filter(a, size)
        for c in range(3):
            to[..., c] = ndimage.gaussian_filter(px[..., c] * a, size) / np.maximum(w, 1e-5)
        to[w < 1e-4] = (236, 242, 252)
    keep = np.clip(a * 4, 0, 1)[..., None]
    rgb = near * keep + wide * (1 - keep)
    Image.fromarray(np.dstack([rgb, a * 255]).round().clip(0, 255).astype(np.uint8), "RGBA").save(path)


def bake(name, balls, draft):
    lo, hi = box(balls)
    size = hi - lo
    sc = bpy.context.scene
    made = fog(skin(balls), sc["mat"])
    sc.render.resolution_x = WIDTH // 3 if draft else WIDTH
    sc.render.resolution_y = round(sc.render.resolution_x * size[1] / size[0])
    cam = sc.camera
    cam.data.sensor_fit, cam.data.ortho_scale = "HORIZONTAL", size[0]
    cam.location = ((lo[0] + hi[0]) / 2, -500, (lo[1] + hi[1]) / 2)
    path = os.path.join("/tmp" if draft else OUT, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bleed(path)
    bpy.data.objects.remove(made.modifiers[0].object)
    bpy.data.objects.remove(made)


def preview(boxes, folder, path):
    """The three pictures put together on a blue sky."""
    lo = np.min([b[0] for b in boxes.values()], 0)
    hi = np.max([b[1] for b in boxes.values()], 0)
    k = 1600 / (hi[0] - lo[0])
    h = round((hi[1] - lo[1]) * k)
    g = np.linspace(0, 1, h)[:, None, None]
    sky = np.broadcast_to(np.array([92, 156, 228]) * (1 - g) + np.array([158, 200, 240]) * g, (h, 1600, 3))
    im = Image.fromarray(sky.astype(np.uint8), "RGB").convert("RGBA")
    for name, (a, b) in boxes.items():
        pic = Image.open(os.path.join(folder, name + ".png"))
        pic = pic.resize((round((b[0] - a[0]) * k), round((b[1] - a[1]) * k)), Image.LANCZOS)
        im.alpha_composite(pic, (max(0, round((a[0] - lo[0]) * k)), max(0, round((hi[1] - b[1]) * k))))
    im.convert("RGB").save(path)


if __name__ == "__main__":
    draft = "--draft" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage(draft)
    bpy.context.scene["mat"] = cloud_material()
    parts = layers()
    boxes = {name: box(balls) for name, balls in parts.items()}
    lo = np.min([b[0] for b in boxes.values()], 0)
    hi = np.max([b[1] for b in boxes.values()], 0)
    mid = (lo + hi) / 2
    print("SIZE = Vector2.new(%.1f, %.1f)" % tuple(hi - lo))
    for name, (a, b) in boxes.items():                             # the middle and size of each picture, y up, from the middle of the sign
        c, s = (a + b) / 2 - mid, b - a
        print("%s = { at = Vector2.new(%.1f, %.1f), size = Vector2.new(%.1f, %.1f) }," % (name, *c, *s))
    for name, balls in parts.items():
        if only in (None, name):
            bake(name, balls, draft)
    folder = "/tmp" if draft else OUT
    if all(os.path.exists(os.path.join(folder, n + ".png")) for n in parts):
        preview(boxes, folder, "/tmp/welcome_draft.png" if draft else PREVIEW)
