"""The Dino Footprint Stepping Stones: two stones a tile, a left and a right foot of the same dinosaur.

    python assets/blender/dino_stones.py --still cool heat full crust     # pictures into /tmp/dino
    python assets/blender/dino_stones.py --prints                         # all five footprints, cold
    python assets/blender/dino_stones.py --path                           # a path of four tiles beside a 5-stud figure
    python assets/blender/dino_stones.py --clip OUT.mp4 [--fps 12]        # the whole loop
    python assets/blender/dino_stones.py --export                         # assets/Decor/FarmPack_DinoStones.glb and its two pictures

How it moves, so that an ordinary Roblox clip can do it: every footprint is a stone of its own, all with the same outline and
rim. The clip raises a sheet of lava inside the rim (it fills the print first, then the rest); while it hides
everything inside the rim, the stone is changed for the next one; then the lava sinks and the new print comes out of it. The
cracks and the print heat up and cool down by the stone's emissive picture (Roblox: (light + mask * strength * tint) * colour).
"""
import math
import os
import subprocess
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "animation")]
from decor_dino_stones import COLD, COOL, DINOS, EACH, FULL, HOT, LATER, LAVA_FULL, LAVA_LOW, RISE, SINK, SPOTS, STRENGTH, SUNK, TINT, WARM  # noqa: E402  (the clip has the times)
OUT = "/tmp/dino"
TAU = math.tau

R = 1.93                                    # a stone's radius, studs
RIM, FLAT, DEEP = 0.555, 0.465, 0.27         # heights of the rim and inside it; how deep a print is
INNER = 0.85                                # share of the radius where the rim begins: inside it stones differ
HALF, PX = 2.25, 512                        # studs and pixels of a stone's picture
TRIS = 2600

ITEM, GROUND = "land_dino_stones", 0.2      # how far the stones reach into the ground


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# Footprints: chains of circles (x, y, radius), softly joined. A left foot; the right one is its mirror picture.
# ---------------------------------------------------------------------------
def toe(x0, y0, x1, y1, r0, r1, n=3, claw=0.0):
    """Pads along a line, and a pointed claw after the last."""
    pads = [("cap", x0, y0, x1, y1, r0 * 0.8, r1 * 0.8)]
    for i in range(n):
        t = i / max(n - 1, 1)
        pads.append(("cap", x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t, 0))
    if claw:
        d = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        pads.append(("cap", x1 + ux * r1 * 0.6, y1 + uy * r1 * 0.6, x1 + ux * (r1 + claw), y1 + uy * (r1 + claw), r1 * 0.55, 0.03))
    return pads


def prints(which):
    if which == "rex":
        return [("cap", 0.02, -1.12, 0, -0.55, 0.36, 0.5)] + toe(0, -0.35, 0.03, 0.78, 0.36, 0.27, 3, 0.36) \
            + toe(-0.22, -0.42, -0.86, 0.42, 0.33, 0.24, 3, 0.32) + toe(0.22, -0.42, 0.88, 0.36, 0.33, 0.24, 3, 0.32), 0.10
    if which == "longneck":
        out = [("cap", 0, -0.55, 0, 0.12, 0.86, 0.98)]
        for a, s in ((62, 1.0), (92, 1.05), (122, 1.0), (150, 0.85)):
            c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
            out.append(("cap", c * 0.95, 0.1 + d * 0.95, c * (0.95 + 0.32 * s), 0.1 + d * (0.95 + 0.32 * s), 0.19 * s, 0.09))
        return out, 0.05
    if which == "duckbill":
        return [("cap", -0.12, -0.92, 0.12, -0.92, 0.42, 0.42), ("cap", 0, -0.7, 0, -0.3, 0.55, 0.5)] + toe(0, 0.0, 0, 0.82, 0.42, 0.4, 2) \
            + toe(-0.4, -0.2, -0.88, 0.34, 0.38, 0.35, 2) + toe(0.4, -0.2, 0.88, 0.34, 0.38, 0.35, 2), 0.09
    if which == "anky":
        out = [("cap", -0.22, -0.35, 0.22, -0.35, 0.68, 0.68), ("cap", 0, -0.8, 0, -0.5, 0.48, 0.6)]
        for a, s in ((38, 0.9), (73, 1.0), (107, 1.0), (142, 0.9)):
            c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
            out.append(("cap", c * 0.72, -0.25 + d * 0.72, c * (0.95 + 0.25 * s), -0.25 + d * (0.98 + 0.3 * s), 0.25 * s, 0.19 * s))
        return out, 0.06
    # raptor: walks on two toes, its big claw is held up and only leaves a stub
    return [("cap", 0.02, -1.08, 0, -0.7, 0.27, 0.34)] + toe(0.02, -0.5, -0.12, 0.88, 0.32, 0.25, 2, 0.36) \
        + toe(0.22, -0.52, 0.8, 0.52, 0.30, 0.235, 2, 0.34) + toe(-0.26, -0.6, -0.55, -0.3, 0.2, 0.17, 2, 0.16), 0.07


def distance(which, x, y):
    """Studs outside the print (negative inside)."""
    shapes, soft = prints(which)
    total = np.zeros_like(x)
    for _, x0, y0, x1, y1, r0, r1 in shapes:
        dx, dy = x1 - x0, y1 - y0
        long = dx * dx + dy * dy
        t = np.clip(((x - x0) * dx + (y - y0) * dy) / long, 0, 1) if long > 1e-9 else np.zeros_like(x)
        r = r0 + (r1 - r0) * t if long > 1e-9 else r0
        total += np.exp(-(np.hypot(x - x0 - dx * t, y - y0 - dy * t) - r) / (soft * 0.5))
    return -np.log(np.maximum(total, 1e-30)) * soft * 0.5


# ---------------------------------------------------------------------------
# A stone as a height for every place
# ---------------------------------------------------------------------------
def waves(seed, x, y, size, n=26):
    """Soft bumps about `size` studs across, -1 to 1."""
    rng = np.random.default_rng(seed)
    out = np.zeros_like(x)
    for a, p, k in zip(rng.uniform(0, TAU, n), rng.uniform(0, TAU, n), rng.uniform(0.6, 1.5, n)):
        out += np.sin((x * math.cos(a) + y * math.sin(a)) * k * TAU / (2 * size) + p)
    return np.clip(out / math.sqrt(n / 2) / 2, -1, 1)


def edge(foot, a):
    """The outline of a stone."""
    rng = np.random.default_rng(40 + foot)
    return R * (1 - 0.035 + sum(0.05 / k ** 0.8 * np.sin(k * a + p) for k, p in zip((2, 3, 4, 5, 7), rng.uniform(0, TAU, 5))) * 0.55)


def crack(seed, x, y, n):
    """How far from the nearest crack between n big plates, and which plate."""
    rng = np.random.default_rng(seed)
    pts = []
    while len(pts) < n:
        p = rng.uniform(-R, R, 2)
        if np.hypot(*p) < R and all(np.hypot(*(p - q)) > 2.35 * R / math.sqrt(n) * 0.62 for q in pts):
            pts.append(p)
    wx, wy = x + 0.09 * waves(seed + 1, x, y, 0.45), y + 0.09 * waves(seed + 2, x, y, 0.45)
    d = np.sort(np.stack([np.hypot(wx - p[0], wy - p[1]) for p in pts], -1), -1)
    which = np.argmin(np.stack([np.hypot(wx - p[0], wy - p[1]) for p in pts], -1), -1)
    return (d[..., 1] - d[..., 0]) / 2, which


def stone(which, foot, x, y):
    """Height, distance to the print, distance to a crack, plate, share of the radius."""
    out = np.hypot(x, y) / edge(foot, np.arctan2(y, x))
    d = distance(which, x if foot == 0 else -x, y)
    seed = 100 + 10 * DINOS.index(which) + foot
    inside, plate = crack(seed, x, y, 9)
    ring, _ = crack(77 + foot, x, y, 8)
    k = smooth(INNER, INNER + 0.05, out)
    # Cracks don't run through the print's floor.
    inside = inside + 0.5 * smooth(0.12, -0.05, d)
    far = inside * (1 - k) + ring * k
    z = FLAT + 0.014 * waves(seed, x, y, 0.5) * (1 - k)
    z = z + 0.022 * np.exp(-((d - 0.09) / 0.09) ** 2) - DEEP * smooth(0.03, -0.17, d) * (0.9 + 0.1 * smooth(0, 0.5, -d))
    z = z * (1 - k) + k * FLAT
    z = z + (RIM - FLAT) * smooth(INNER, INNER + 0.06, out) + 0.012 * waves(60 + foot, x, y, 0.4) * k
    z = z - 0.05 * np.exp(-(far / 0.035) ** 2)
    return z, d, far, plate, out


def blur(a, r):
    f = np.fft.fftfreq(a.shape[0], 2 * HALF / a.shape[0])
    fx, fy = np.meshgrid(f, f)
    return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (math.pi * r) ** 2 * (fx ** 2 + fy ** 2))).real


def mix(t, *colours):
    at = np.linspace(0, 1, len(colours))
    return np.stack([np.interp(t, at, [c[i] for c in colours]) for i in range(3)], -1)


def grid():
    c = (np.arange(PX) + 0.5) / PX * 2 * HALF - HALF
    return np.meshgrid(c, c)


def save(name, rgb):
    im = bpy.data.images.new(name, PX, PX, alpha=False)
    if rgb.ndim == 2:
        rgb = np.repeat(rgb[..., None], 3, -1)
    im.pixels.foreach_set(np.concatenate([np.clip(rgb, 0, 1), np.ones((PX, PX, 1))], -1).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(OUT, name + ".png")
    im.file_format = "PNG"
    im.save()
    im.pack()
    return im


def paint(which, foot):
    """The colour of a stone and where it glows (mask)."""
    x, y = grid()
    z, d, far, plate, out = stone(which, foot, x, y)
    top = np.where(out > 0.97, blur(z, 0.05), z)
    tone = 0.5 + 0.22 * waves(5 + foot, x, y, 0.8) + 0.12 * waves(6, x, y, 0.22) + 0.06 * waves(7, x, y, 0.07)
    tone = tone + 0.10 * (np.random.default_rng(9 + foot).uniform(-1, 1, 16)[plate]) * (out < INNER)
    rgb = mix(np.clip(tone, 0, 1), (128, 108, 90), (154, 132, 108), (180, 157, 128))
    dent = np.clip((blur(top, 0.16) - top) / 0.12, -1, 1)          # hollows darker, edges lighter
    rgb = rgb * (1 - 0.36 * np.clip(dent, 0, 1) + 0.16 * np.clip(-dent, 0, 1))[..., None]
    deep = smooth(0.02, -0.16, d)
    rgb = rgb * (1 - deep[..., None] * np.array((0.34, 0.40, 0.44)))
    line = np.exp(-(far / 0.03) ** 2)
    rgb = rgb * (1 - 0.42 * line[..., None])
    side = smooth(0.965, 1.02, out)[..., None]
    rgb = rgb * (1 - side) + side * mix(np.clip(tone, 0, 1), (110, 91, 76), (140, 118, 96)) * 1.0
    heat = 0.17 + 0.05 * waves(8, x, y, 0.35) + 0.9 * np.exp(-(far / 0.055) ** 2) + 0.16 * np.exp(-far / 0.16)
    heat = np.maximum(heat, deep * (0.85 + 0.12 * waves(3, x, y, 0.3)))
    heat = heat * (1 - 0.35 * side[..., 0])
    name = "%s_%s" % (which, "LR"[foot])
    return save("stone_" + name, rgb / 255), save("heat_" + name, heat)


def lava_paint():
    x, y = grid()
    wx, wy = x + 0.5 * waves(21, x, y, 0.8), y + 0.5 * waves(22, x, y, 0.8)
    flow = np.abs(waves(23, wx, wy, 0.75))
    skin = smooth(0.02, 0.5, flow) * (0.82 + 0.18 * waves(24, x, y, 0.3))
    rgb = mix(np.clip(skin, 0, 1), (255, 204, 84), (255, 156, 42), (246, 106, 26), (214, 70, 20))
    return save("lava", rgb / 255)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def material(name, colour, mask=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.9
    p.inputs["Specular IOR Level"].default_value = 0.2
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = colour
    warm = nt.nodes.new("ShaderNodeVectorMath")
    warm.operation, warm.name = "MULTIPLY", "Warm"
    warm.inputs[1].default_value = (1, 1, 1)
    nt.links.new(tex.outputs["Color"], warm.inputs[0])
    out = warm.outputs[0]
    nt.links.new(out, p.inputs["Base Color"])
    if mask:
        heat = nt.nodes.new("ShaderNodeTexImage")
        heat.image = mask
        mask.colorspace_settings.name = "Non-Color"
        for b in (heat.outputs["Color"], TINT):
            mul = nt.nodes.new("ShaderNodeVectorMath")
            mul.operation = "MULTIPLY"
            nt.links.new(out, mul.inputs[0])
            if isinstance(b, tuple):
                mul.inputs[1].default_value = b
            else:
                nt.links.new(b, mul.inputs[1])
            out = mul.outputs[0]
    nt.links.new(out, p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = strength
    return m


def finish(name, verts, faces, mat, tris=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if tris:
        bpy.context.view_layer.objects.active = o
        dec = o.modifiers.new("d", "DECIMATE")
        me.calc_loop_triangles()
        dec.ratio = tris / len(me.loop_triangles)
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply({"object": o}, modifier="d") if bpy.app.version < (4, 0) else bpy.ops.object.modifier_apply(modifier="d")
        me = o.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    return o


def unwrap(o, foot):
    """From above; the sides run on outwards."""
    me = o.data
    uv = me.uv_layers.new()
    for l in me.loops:
        x, y, z = me.vertices[l.vertex_index].co
        r = math.hypot(x, y)
        if foot is not None and r > 1e-6:
            share = r / float(edge(foot, math.atan2(y, x)))
            if share > 0.985:
                k = 1 + max(0.0, RIM - 0.12 - z) * 0.16
                x, y = x * k, y * k
        uv.data[l.index].uv = (x / (2 * HALF) + 0.5, y / (2 * HALF) + 0.5)


def build_stone(which, foot):
    rings, seg = 84, 220
    a = np.arange(seg) / seg * TAU
    e = edge(foot, a)
    verts = [(0, 0, float(stone(which, foot, np.zeros(1), np.zeros(1))[0][0]))]
    for i in range(1, rings + 1):
        s = i / rings * 0.93
        x, y = np.cos(a) * e * s, np.sin(a) * e * s
        z = stone(which, foot, x, y)[0]
        verts += list(zip(x.tolist(), y.tolist(), z.tolist()))
    for s, h in ((0.965, RIM - 0.02), (0.988, RIM - 0.07), (1.0, RIM - 0.16), (1.004, 0.25), (1.01, -0.2)):
        x, y = np.cos(a) * e * s, np.sin(a) * e * s
        verts += list(zip(x.tolist(), y.tolist(), [h] * seg))
    rows = rings + 5
    faces = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for i in range(rows - 1):
        p, q = 1 + i * seg, 1 + (i + 1) * seg
        faces += [(p + j, q + j, q + (j + 1) % seg, p + (j + 1) % seg) for j in range(seg)]
    colour, mask = paint(which, foot)
    o = finish("Stone_%s_%s" % (which, "LR"[foot]), verts, faces, material(which + "LR"[foot], colour, mask), TRIS)
    unwrap(o, foot)
    return o


def build_lava(mat, foot):
    rings, seg = 9, 48
    r1 = R * 0.885
    verts, faces = [(0, 0, 0)], [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for i in range(1, rings + 1):
        for j in range(seg):
            x, y = math.cos(j / seg * TAU) * r1 * i / rings, math.sin(j / seg * TAU) * r1 * i / rings
            verts.append((x, y, 0.012 * float(waves(31 + foot, np.array([x]), np.array([y]), 0.6)[0])))
    for i in range(rings - 1):
        p, q = 1 + i * seg, 1 + (i + 1) * seg
        faces += [(p + j, q + j, q + (j + 1) % seg, p + (j + 1) % seg) for j in range(seg)]
    o = finish("Lava" + "LR"[foot], verts, faces, mat)
    unwrap(o, None)
    return o


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------
def state(t):
    """(which print, how hot 0-1, height of the lava) at t seconds."""
    t = t % (EACH * len(DINOS))
    n, s = int(t // EACH), t % EACH
    hot = float(smooth(WARM, FULL - 0.6, s) * (1 - smooth(COOL, COLD, s)))
    if s < COLD - EACH:
        hot = max(hot, float(1 - smooth(COOL, COLD, s + EACH)))
    up = float(smooth(RISE, FULL, s) * (1 - smooth(SINK, SUNK, s)))
    return (n + (s > (FULL + SINK) / 2)) % len(DINOS), hot, LAVA_LOW + (LAVA_FULL - LAVA_LOW) * up


LAVA_STRENGTH = 0.7


class Tile:
    def __init__(self, dinos=DINOS):
        self.flow = lava_paint()
        self.stones = {(w, f): build_stone(w, f) for w in dinos for f in (0, 1)}
        self.lava = [build_lava(material("lava%d" % f, self.flow, None, LAVA_STRENGTH), f) for f in (0, 1)]
        self.lamps = []
        for f, (x, y) in enumerate(SPOTS):
            for (w, g), o in self.stones.items():
                if g == f:
                    o.location = (x, y, 0)
            self.lava[f].location = (x, y, 0)
            d = bpy.data.lights.new("Heat", "POINT")
            d.color, d.shadow_soft_size = (1.0, 0.42, 0.12), 1.0
            o = bpy.data.objects.new("Heat", d)
            o.location = (x, y, 1.6)
            bpy.context.scene.collection.objects.link(o)
            self.lamps.append(o)

    def pose(self, t):
        for f in (0, 1):
            n, hot, z = state(t - LATER * f)
            for (w, g), o in self.stones.items():
                if g == f:
                    o.hide_render = w != DINOS[n]
                    nodes = o.data.materials[0].node_tree.nodes
                    nodes["Principled BSDF"].inputs["Emission Strength"].default_value = STRENGTH * hot ** 1.5
                    nodes["Warm"].inputs[1].default_value = [1 + (c - 1) * hot for c in HOT]
            self.lava[f].location.z = z
            # The lava loses its light while it sinks, so that it melts into the hot print.
            s = (t - LATER * f) % EACH
            self.lava[f].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = LAVA_STRENGTH * float(1 - 0.75 * smooth(SINK, 17.0, s))
            self.lava[f].rotation_euler.z = (t / (EACH * len(DINOS)) * 2 + 0.3 * f) * TAU * (1 if f else -1)
            self.lava[f].hide_render = z <= LAVA_LOW + 1e-4
            self.lamps[f].data.energy = 45 * hot ** 2


def render(path, eye, target, lens):
    import small_assets as SA
    SA.render(path, eye, target, lens)


def scene(res, samples):
    import small_assets as SA
    SA.clear_scene()
    SA.setup_preview_scene(res, samples)
    bpy.context.scene.render.threads = os.cpu_count()


VIEW = ((0, -9.6, 9.2), (0, -0.25, 0.2), 47)
WHEN = {"cool": 5, "warm": 9, "rise": 10.3, "full": 12.5, "crust": 15.4, "cooling": 18}


def export():
    """One model, all its pictures on one sheet. The shine is grey: it says how much of a place glows; the game gives it its colour."""
    root = os.path.dirname(os.path.dirname(HERE))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sheets = {"colour": np.zeros((4 * PX, 4 * PX, 4), np.float32), "shine": np.zeros((4 * PX, 4 * PX, 4), np.float32)}
    for a in sheets.values():
        a[..., 3] = 1
    everything = []

    # Beside the middle along +x, as in every pack: that is how the game finds its front (Assets.splitPacks).
    def put(o, cell, name, f, pictures, joint):
        i, j = cell % 4, cell // 4
        for l in o.data.uv_layers.active.data:
            l.uv = ((l.uv[0] + i) / 4, (l.uv[1] + j) / 4)
        for kind, im in pictures.items():
            px = np.ones((PX, PX, 4), np.float32) if im is None else np.empty(PX * PX * 4, np.float32)
            if im is not None:
                im.pixels.foreach_get(px)
            sheets[kind][j * PX:(j + 1) * PX, i * PX:(i + 1) * PX] = px.reshape(PX, PX, 4)
        o.name = o.data.name = "Item_%s__%s" % (ITEM, name)
        x, y = SPOTS[f]
        o.location = (x + 4, y, GROUND + (LAVA_LOW if joint else 0))
        everything.append(o)

    for n, w in enumerate(DINOS):
        for f in (0, 1):
            o = build_stone(w, f)
            put(o, n * 2 + f, "Stone%s%s" % (w.capitalize(), "LR"[f]), f, {"colour": bpy.data.images["stone_%s_%s" % (w, "LR"[f])], "shine": bpy.data.images["heat_%s_%s" % (w, "LR"[f])]}, False)
    flow = lava_paint()
    for f in (0, 1):
        put(build_lava(material("l%d" % f, flow), f), 2 * len(DINOS), "Lava" + "LR"[f], f, {"colour": flow, "shine": None}, True)
    images = {}
    for kind, a in sheets.items():
        im = images[kind] = bpy.data.images.new("dino_stones_" + kind, 4 * PX, 4 * PX, alpha=False)
        im.pixels.foreach_set(a.ravel())
        im.filepath_raw = os.path.join(root, "assets", "textures", "dino_stones_%s.png" % kind)
        im.file_format = "PNG"
        im.save()
    m = bpy.data.materials.new("DinoStones")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value, p.inputs["Emission Strength"].default_value = 0.9, 1.0
    for kind, socket in (("colour", "Base Color"), ("shine", "Emission Color")):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = images[kind]
        nt.links.new(t.outputs["Color"], p.inputs[socket])
    bpy.ops.object.select_all(action="DESELECT")
    lo, hi = np.full(3, 9.0), np.full(3, -9.0)
    for o in everything:
        o.data.materials.clear()
        o.data.materials.append(m)
        o.select_set(True)
        c = np.array([v.co for v in o.data.vertices]) + np.array(o.location)
        lo, hi = np.minimum(lo, c.min(0)), np.maximum(hi, c.max(0))
        o.data.calc_loop_triangles()
        print("%-40s %d triangles" % (o.name, len(o.data.loop_triangles)))
    print("from", lo.round(3), "to", hi.round(3))
    assert (np.abs(np.array([lo[:2], hi[:2]]) - (4, 0)) <= 4).all() and lo[2] > -1e-4 and hi[2] <= 0.6 + GROUND, (lo, hi)
    out = os.path.join(root, "assets", "Decor", "FarmPack_DinoStones.glb")
    bpy.context.scene.name = "FarmPack_DinoStones"
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True, export_materials="EXPORT", export_animations=False)
    print("exported %.1f MB" % (os.path.getsize(out) / 1e6))


def main(args):
    os.makedirs(OUT, exist_ok=True)
    if "--export" in args:
        return export()
    if "--prints" in args:
        scene((720, 576), 12)
        tile = Tile()
        for i, w in enumerate(DINOS):
            tile.pose(i * EACH + 5)
            render(os.path.join(OUT, "print_%d_%s.png" % (i, w)), *VIEW)
    elif "--path" in args:
        import buildings
        scene((1600, 900), 24)
        tile = Tile(DINOS[:1])
        tile.pose(3.5)
        for k in (-1, 1, 2):
            for o in [s for s in tile.stones.values()]:
                c = o.copy()
                c.location.y += 8 * k
                bpy.context.scene.collection.objects.link(c)
        buildings.figure(-1.9, 2.2)
        render(os.path.join(OUT, "path.png"), (13, -17, 13), (0, 3.5, 0.8), 42)
    elif "--clip" in args:
        fps = int(args[args.index("--fps") + 1]) if "--fps" in args else 12
        out = args[args.index("--clip") + 1]
        scene((720, 576), 4)
        cycles = bpy.context.scene.cycles
        cycles.max_bounces, cycles.denoising_quality, cycles.denoising_prefilter = 2, "FAST", "FAST"
        tile = Tile()
        frames = os.path.join(OUT, "frames")
        os.makedirs(frames, exist_ok=True)
        lines, still = [], None
        for i in range(int(EACH * len(DINOS) * fps)):
            t = i / fps
            now = [state(t - LATER * f) for f in (0, 1)]
            key = [(n, round(h, 3), round(z, 4)) for n, h, z in now]
            path = os.path.join(frames, "%05d.png" % i)
            if key != still or lines == []:
                if not os.path.exists(path):
                    tile.pose(t)
                    render(path, *VIEW)
                last = path
            still = key
            lines.append("file '%s'\nduration %.6f" % (last, 1 / fps))
        with open(os.path.join(OUT, "list.txt"), "w") as f:
            f.write("\n".join(lines) + "\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(OUT, "list.txt"), "-vf", "minterpolate=fps=24:mi_mode=blend,format=yuv420p",
                        "-c:v", "libx264", "-crf", "19", "-movflags", "+faststart", out], check=True)
    else:
        scene((960, 768), 20)
        tile = Tile(DINOS[:2])
        for name in args[args.index("--still") + 1:] if "--still" in args else ["cool"]:
            tile.pose(WHEN[name])
            render(os.path.join(OUT, name + ".png"), *VIEW)


if __name__ == "__main__":
    main(sys.argv[1:])
