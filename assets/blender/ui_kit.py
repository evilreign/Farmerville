"""The western UI kit: pictures for menus and the HUD, rendered front on with a clear background.

    python assets/blender/ui_kit.py [out_dir] [name ...]     # any Python with bpy and shapely

Writes assets/UI/<Name>.png. Sizes are in pixels of the finished picture (100 px = 1 unit).
A stretching picture keeps `slice` pixels at each edge as they are; those numbers belong
in src/shared/Config/UIArt.luau too.
"""
import math
import os
import sys

import bpy
from mathutils import Vector
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "UI")
K = 100.0  # pixels per unit


def rgb(hex_):
    c = [int(hex_[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1,)


# ---------------------------------------------------------------- materials
def material(name, color, rough=0.5, metal=0.0, grain=None, dark=None, bump=0.0, coat=0.0):
    """grain: (along x, along y) noise scale; low along the wood, high across it."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = rgb(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    if grain:
        co = t.nodes.new("ShaderNodeTexCoord")
        info = t.nodes.new("ShaderNodeObjectInfo")
        shift = t.nodes.new("ShaderNodeVectorMath")
        shift.operation = "MULTIPLY_ADD"
        shift.inputs[1].default_value = (1, 1, 1)
        spread = t.nodes.new("ShaderNodeVectorMath")
        spread.operation = "SCALE"
        spread.inputs[3].default_value = 40
        mp = t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (grain[0], grain[1], 1)
        noise = t.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1
        noise.inputs["Detail"].default_value = 3
        noise.inputs["Distortion"].default_value = 0.6
        ramp = t.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.34
        ramp.color_ramp.elements[0].color = rgb(dark or color)
        ramp.color_ramp.elements[1].position = 0.6
        ramp.color_ramp.elements[1].color = rgb(color)
        t.links.new(info.outputs["Random"], spread.inputs[0])
        t.links.new(co.outputs["Object"], shift.inputs[0])
        t.links.new(spread.outputs[0], shift.inputs[2])
        t.links.new(shift.outputs[0], mp.inputs[0])
        t.links.new(mp.outputs[0], noise.inputs[0])
        t.links.new(noise.outputs[0], ramp.inputs[0])
        t.links.new(ramp.outputs[0], p.inputs["Base Color"])
        if bump:
            b = t.nodes.new("ShaderNodeBump")
            b.inputs["Strength"].default_value = bump
            b.inputs["Distance"].default_value = 0.05
            t.links.new(noise.outputs[0], b.inputs["Height"])
            t.links.new(b.outputs[0], p.inputs["Normal"])
    return m


def wood():
    return material("wood", "E3AC68", 0.55, grain=(0.35, 5), dark="C98B4A", bump=0.35)


def wood_up():
    return material("wood_up", "A8672F", 0.5, grain=(5, 0.35), dark="7F4A20", bump=0.35)


def wood_edge():
    return material("wood_edge", "A8672F", 0.5, grain=(0.35, 5), dark="7F4A20", bump=0.35)


def iron():
    return material("iron", "4A4643", 0.42, 0.75, grain=(3, 3), dark="35312F", bump=0.12)


def nail():
    return material("nail", "7C7671", 0.3, 0.8)


def gold():
    return material("gold", "FFCB48", 0.24, 0.55, coat=0.3)


def gold_deep():
    return material("gold_deep", "D98A1C", 0.3, 0.55)


def paper():
    return material("paper", "F0DDB8", 0.9, grain=(1.1, 1.1), dark="E6CD9C", bump=0.05)


def paper_edge():
    return material("paper_edge", "C79A5C", 0.9, grain=(2, 2), dark="A97A3F")


def red():
    return material("red", "D8432F", 0.35, coat=0.4)


def red_deep():
    return material("red_deep", "641409", 0.55)


def leather():
    return material("leather", "A65A2A", 0.45, grain=(1.5, 1.5), dark="8E4820", bump=0.1, coat=0.15)


def leather_dark():
    return material("leather_dark", "5E3218", 0.5)


# ---------------------------------------------------------------- shapes
def rounded(x, y, w, h, r, n=10):
    """Points around a rounded box, centre x, y; all in pixels."""
    pts = []
    for cx, cy, a in ((x + w / 2 - r, y + h / 2 - r, 0), (x - w / 2 + r, y + h / 2 - r, 90), (x - w / 2 + r, y - h / 2 + r, 180), (x + w / 2 - r, y - h / 2 + r, 270)):
        for i in range(n + 1):
            t = math.radians(a + 90 * i / n)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


def circle(x, y, r, n=48):
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def star(x, y, r, inner=0.5, turn=90, n=5):
    return [(x + (r if i % 2 == 0 else r * inner) * math.cos(math.radians(turn + 180 * i / n)), y + (r if i % 2 == 0 else r * inner) * math.sin(math.radians(turn + 180 * i / n))) for i in range(n * 2)]


def soften(pts, r, n=5):
    """Rounds every corner of a polygon by about r pixels."""
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        def toward(q):
            d = math.dist(p, q)
            k = min(r, d * 0.45) / d
            return (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)
        s, e = toward(a), toward(b)
        for j in range(n + 1):
            t = j / n
            out.append(tuple((1 - t) ** 2 * s[k] + 2 * t * (1 - t) * p[k] + t * t * e[k] for k in (0, 1)))
    return out


def fit(outlines, r):
    """Gives every corner, inner and outer, a radius of at least r, so that a bevel fits."""
    shape = Polygon(outlines[0], outlines[1:])
    shape = shape.buffer(-r, 8).buffer(2 * r, 8).buffer(-r, 8).simplify(0.15)
    parts = shape.geoms if hasattr(shape, "geoms") else [shape]
    return [list(ring.coords)[:-1] for part in parts for ring in (part.exterior, *part.interiors)]


def slab(outlines, mat, z=0.0, thick=20, bevel=8, segments=5):
    """A flat piece with rounded edges. outlines: one list of points, or several where the
    later ones are holes. z is the height of its back, in pixels, toward the viewer."""
    if not isinstance(outlines[0], list):
        outlines = [outlines]
    outlines = fit(outlines, bevel * 1.4)
    c = bpy.data.curves.new("slab", "CURVE")
    c.dimensions = "2D"
    c.fill_mode = "BOTH"
    c.bevel_depth = bevel / K
    c.bevel_resolution = segments
    c.offset = -bevel / K
    c.extrude = max(thick / 2 - bevel, 0.1) / K
    for pts in outlines:
        s = c.splines.new("POLY")
        s.points.add(len(pts) - 1)
        for q, (x, y) in zip(s.points, pts):
            q.co = (x / K, y / K, 0, 1)
        s.use_cyclic_u = True
    o = bpy.data.objects.new("slab", c)
    o.location.z = (z + thick / 2) / K
    c.materials.append(mat)
    bpy.context.collection.objects.link(o)
    return o


def ball(x, y, z, r, mat, squash=0.55):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r / K, location=(x / K, y / K, z / K))
    o = bpy.context.object
    o.scale.z = squash
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def spin(profile, mat, x=0, y=0, tilt=0.0):
    """A turned shape standing up: profile is (radius, height) pairs in pixels."""
    n, verts, faces = 64, [], []
    for r, h in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((r * math.cos(a) / K, h / K, r * math.sin(a) / K))
    for j in range(len(profile) - 1):
        for i in range(n):
            faces.append((j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n))
    me = bpy.data.meshes.new("spin")
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.shade_smooth()
    o = bpy.data.objects.new("spin", me)
    o.location = (x / K, y / K, 1)
    o.rotation_euler.x = math.radians(tilt)
    bpy.context.collection.objects.link(o)
    return o


def outline(*shapes, by=7, z=-14):
    """A dark edge behind an icon, so that it reads on wood and paper at a small size."""
    grown = unary_union([Polygon(p).buffer(by, 8) for p in shapes])
    for part in getattr(grown, "geoms", [grown]):
        slab(list(part.exterior.coords)[:-1], leather_dark(), z, 20, 4)


# ---------------------------------------------------------------- scene
def new_scene(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 64
    s.cycles.use_denoising = True
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "Standard"
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = max(w, h) / K
    o = bpy.data.objects.new("cam", cam)
    o.location = (0, 0, 20)
    s.collection.objects.link(o)
    s.camera = o
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (1.0, 0.93, 0.84, 1)
    bg.inputs[1].default_value = 0.62
    s.world = world
    for power, angle, aim, color in ((2.5, 14, (38, -32), (1, 0.95, 0.86)), (0.5, 40, (-45, 40), (0.8, 0.88, 1))):
        l = bpy.data.lights.new("sun", "SUN")
        l.energy, l.angle, l.color = power, math.radians(angle), color
        o = bpy.data.objects.new("sun", l)
        # From the top left: tilted back over x, then over y.
        o.rotation_euler = (math.radians(aim[1]), math.radians(-aim[0]), 0)
        s.collection.objects.link(o)


# ---------------------------------------------------------------- pieces that stretch
def planks():
    """The wall of a board. Stretches sideways, repeats downward."""
    slab(rounded(0, 0, 1200, 700, 5), leather_dark(), -20, 20, 2)
    for y in (192, 64, -64, -192):
        slab(rounded(0, y, 1100, 126, 6), wood(), 0, 26, 6)


def bracket(sx, sy, half, reach=104, width=40):
    e = half - 4
    pts = [(e, e), (e - reach, e), (e - reach - 10, e - width / 2), (e - reach, e - width), (e - width, e - width), (e - width, e - reach), (e - width / 2, e - reach - 10), (e, e - reach)]
    slab(soften([(x * sx, y * sy) for x, y in pts], 12), iron(), 44, 14, 5)
    for x, y in ((e - 20, e - 20), (e - reach + 10, e - 20), (e - 20, e - reach + 10)):
        ball(x * sx, y * sy, 59, 9, nail())


def frame():
    """The edge of a board, open in the middle: four beams with iron corners."""
    half, beam = 256, 46
    m = half - beam / 2 - 3
    for s in (1, -1):
        slab(rounded(s * m, 0, beam, 2 * half - 6, 14), wood_up(), 0, 44, 14)
        slab(rounded(0, s * m, 2 * half - 6, beam, 14), wood_edge(), 4, 44, 14)
    for sx in (1, -1):
        for sy in (1, -1):
            bracket(sx, sy, half)


def sign():
    """A title plate: a thick plank with a darker rim and an iron band at each end."""
    w, h = 760, 150
    slab(rounded(0, 0, w, h, 34), wood_edge(), 0, 40, 14)
    slab(rounded(0, 0, w - 30, h - 30, 22), wood(), 26, 24, 7)
    for s in (1, -1):
        slab(rounded(s * (w / 2 - 58), 0, 36, h + 2, 8), iron(), 40, 18, 5)
        for y in (45, -45):
            ball(s * (w / 2 - 58), y, 59, 9, nail())


def wobble(w, h, amount, step=16, seed=0):
    """A box with an uneven, hand-torn edge."""
    pts = []
    def noise(t):
        return amount * (math.sin(t * 0.071 + seed) + 0.6 * math.sin(t * 0.173 + 2 * seed) + 0.4 * math.sin(t * 0.39))
    n = 0
    for (x0, y0), (x1, y1), nx, ny in (((-w, h), (w, h), 0, -1), ((w, h), (w, -h), -1, 0), ((w, -h), (-w, -h), 0, 1), ((-w, -h), (-w, h), 1, 0)):
        length = abs(x1 - x0) / 2 + abs(y1 - y0) / 2
        for i in range(int(length / step)):
            k = i * step / length
            d = noise(n) + 2 * amount
            pts.append(((x0 + (x1 - x0) * k) / 2 + nx * d, (y0 + (y1 - y0) * k) / 2 + ny * d))
            n += step
    return pts


def paper_card():
    slab(wobble(508, 508, 1.6), paper_edge(), 0, 8, 3)
    slab(wobble(496, 496, 1.6), paper(), 5, 6, 2)
    for sx in (1, -1):
        for sy in (1, -1):
            ball(sx * 224, sy * 224, 12, 10, nail())


def button(face, rim):
    slab(rounded(0, 0, 508, 156, 40), rim, 0, 40, 14)
    slab(rounded(0, 5, 480, 128, 30), face, 20, 40, 16, 8)


# ---------------------------------------------------------------- icons, 256 x 256
def chisel(rings, mat, z, height, smooth=False):
    """A cut face like a sheriff's star: each strip runs from an edge at z up to a ridge.
    rings: strips of (edge point, ridge point) pairs, in pixels, in order along the edge."""
    verts, faces = [], []
    for strip in rings:
        n = len(verts)
        for (ex, ey), (rx, ry) in strip:
            verts += [(ex / K, ey / K, z / K), (rx / K, ry / K, (z + height) / K)]
        faces += [(n + 2 * i, n + 2 * i + 2, n + 2 * i + 3, n + 2 * i + 1) for i in range(len(strip) - 1)]
    me = bpy.data.meshes.new("chisel")
    me.from_pydata(verts, [], faces)
    me.validate()
    me.materials.append(mat)
    o = bpy.data.objects.new("chisel", me)
    bpy.context.collection.objects.link(o)
    for f in me.polygons:
        if f.normal.z < 0:  # toward the viewer
            f.flip()
        f.use_smooth = smooth
    return o


def turned(pts, degrees):
    t = math.radians(degrees)
    return [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in pts]


def arrows(r=82, wide=1.0, neck=100, tip=151):
    """Two golden arrows racing in a circle, cut with a sharp ridge. wide: of the arrows; neck
    and tip: where the head starts and ends."""
    bright = material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5)
    tail = -5  # degrees, along the arrow

    def at(radius, degrees):
        a = math.radians(degrees)
        return (radius * math.cos(a), radius * math.sin(a))

    def arrow(inset):
        """Edges of one arrow, made `inset` pixels smaller: outer side, inner side, ridge."""
        steps = 40
        start, end = tail + inset * 1.4, neck - 0.2 * inset
        outer, inner, ridge = [], [], []
        for i in range(steps + 1):
            k = i / steps
            a = start + (end - start) * k
            half = max(wide * (8 + 15 * k ** 0.7) - inset, 1.0)  # thin at the tail, wide at the head
            outer.append(at(r + half, a))
            inner.append(at(r - half, a))
            ridge.append(at(r, a))
        barb = 37 * wide - 1.9 * inset
        point = at(r - 4, tip - 1.3 * inset)
        back = neck + 0.6 * inset
        return outer, inner, ridge, at(r + barb, back + 3), at(r - barb, back - 6), point

    def edge(inset):
        outer, inner, _, high, low, point = arrow(inset)
        return outer + [high, point, low] + inner[::-1]

    for turn in (0, 180):
        whole = turned(edge(0), turn)
        outline(whole, by=8)
        slab(whole, gold_deep(), 0, 26, 2.5)
        outer, inner, ridge, high, low, point = arrow(6)
        neck_ridge = ridge[-1]
        head = [(outer[-1], neck_ridge), (high, neck_ridge), (point, neck_ridge), (low, neck_ridge), (inner[-1], neck_ridge)]
        shaft = [list(zip(outer, ridge)), list(zip(inner, ridge))]
        for strips, smooth in ((shaft, True), ([head], False)):
            chisel([[tuple(turned(pair, turn)) for pair in strip] for strip in strips], bright, 26, 15, smooth)


def rebirth():
    """The two arrows round a red star."""
    ruby = material("ruby", "E8321F", 0.22, coat=0.6)
    arrows()
    size, waist = 45, 0.47
    whole = star(0, -2, size, waist)
    outline(whole, by=7, z=0)
    slab(whole, gold_deep(), 14, 26, 2)
    points = star(0, -2, size - 9, waist)
    chisel([[(q, (0, -2)) for q in points + points[:1]]], ruby, 40, 20)


def bolt():
    pts = [(26, 112), (-72, -14), (-14, -14), (-36, -112), (74, 26), (14, 26), (56, 112)]
    pts = fit([pts], 13)[0]
    outline(pts)
    slab(pts, gold(), 0, 34, 9)


def flame():
    """The bull ride's hot streak: three tongues, each a lighter one in front of the last."""
    def tongue(k, y):
        right = [(0, -112), (46, -104), (78, -72), (88, -28), (74, 14), (62, 44), (52, 16), (40, 2), (38, 44), (20, 82), (-14, 116)]
        left = [(-12, 78), (-30, 48), (-48, 22), (-60, 50), (-78, 10), (-88, -30), (-76, -74), (-44, -104)]
        return [(x * k, y + (v + 112) * k) for x, v in right + left]
    def smooth(pts):
        return soften(soften(pts, 40), 6)
    outer = smooth(tongue(1.0, -112))
    outline(outer)
    slab(outer, material("flame_red", "E2401C", 0.4, coat=0.4), 0, 34, 9)
    slab(smooth(tongue(0.7, -102)), material("flame_orange", "FF8A1E", 0.4, coat=0.4), 26, 26, 8)
    slab(smooth(tongue(0.42, -92)), material("flame_yellow", "FFD84A", 0.4, coat=0.4), 46, 22, 7)


def coins():
    def coin(x, y, z, r):
        slab(circle(x, y, r), gold_deep(), z, 24, 8)
        slab([circle(x, y, r - 5), circle(x, y, r - 17)], gold(), z + 14, 18, 4)
        slab(soften(star(x, y, r * 0.52), 5), gold(), z + 14, 18, 6)
    outline(circle(-48, 40, 62), circle(50, 28, 62), circle(-6, -44, 70))
    coin(-48, 40, 0, 62)
    coin(50, 28, 26, 62)
    coin(-6, -44, 52, 70)


def trophy():
    for s in (1, -1):
        slab([[(s * 62 + p[0], 50 + p[1]) for p in circle(0, 0, 46)], [(s * 62 + p[0], 50 + p[1]) for p in circle(0, 0, 27)]], gold_deep(), 80, 20, 6)
    cup = [(0, 100), (68, 100), (76, 104), (78, 97), (74, 91), (72, 58), (58, 18), (33, -10), (14, -22), (11, -50), (20, -60), (44, -66), (46, -74), (0, -74)]
    side = cup[1:-1]
    outline(side + [(-x, y) for x, y in reversed(side)], circle(62, 50, 46), circle(-62, 50, 46), rounded(0, -94, 118, 40, 9), z=0)
    spin(cup, gold(), tilt=10)
    slab(rounded(0, -94, 118, 40, 9), wood_edge(), 90, 60, 9)
    slab(soften(star(0, 48, 34), 5), red(), 176, 16, 6)


def boot():
    """A cowboy boot, toe to the right, with a spur."""
    leg = [(-66, 108), (-30, 92), (10, 110), (14, 20), (34, -18), (92, -40), (112, -58), (112, -84), (-10, -84), (-30, -70), (-66, -72), (-72, -30), (-58, 20)]
    leg = soften(leg, 22)
    sole = [(-72, -66), (-34, -64), (-16, -78), (110, -78), (110, -98), (-14, -98), (-34, -112), (-76, -112)]
    outline(leg, sole, star(-88, -40, 22, 0.55, 90, 7))
    slab(leg, leather(), 0, 60, 13, 8)
    slab(sole, leather_dark(), 0, 66, 5)
    slab(soften([(-60, 92), (-30, 78), (4, 94), (5, 70), (-30, 54), (-59, 68)], 6), gold(), 52, 14, 5)
    slab(star(-24, 20, 26), gold(), 52, 14, 3)
    slab(rounded(-34, -40, 74, 14, 6), leather_dark(), 54, 14, 4)
    slab(star(-88, -40, 24, 0.55, 90, 7), nail(), 20, 14, 3)


def dumbbell():
    parts = [(rounded(0, 0, 150, 30, 14), nail(), -10)]
    for s in (1, -1):
        parts += [(rounded(s * 52, 0, 34, 150, 14), iron(), 0), (rounded(s * 86, 0, 30, 112, 13), red(), 4), (rounded(s * 109, 0, 18, 44, 8), iron(), 10)]
    t, turned = math.radians(28), []
    for pts, mat, z in parts:
        turned.append(([(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in pts], mat, z))
    outline(*[p[0] for p in turned], z=-24)
    for pts, mat, z in turned:
        slab(pts, mat, z, 54, 5, 7)


def farm(lawn=True):
    """A red barn seen from the front, with white trim and crossed doors, on a bit of grass."""
    white = material("trim", "FFF4DC", 0.6)
    green = material("grass", "6DB04A", 0.7, grain=(3, 3), dark="569539", bump=0.15)
    walls = [(-74, -88), (74, -88), (74, 22), (50, 70), (0, 100), (-50, 70), (-74, 22)]
    grass = [(-104, -98), (104, -98), (112, -82), (92, -66), (66, -72), (-66, -72), (-92, -66), (-112, -82)]
    # The roof: a thick band along the top of the walls, hanging over a little.
    top = [(-94, 10), (-62, 78), (0, 116), (62, 78), (94, 10)]
    under = [(74, 2), (48, 60), (0, 89), (-48, 60), (-74, 2)]
    outline(walls, top + under, *([grass] if lawn else []))
    slab(walls, red(), 0, 30, 5)
    slab(top + under, wood_edge(), 14, 44, 6)
    slab([rounded(0, 34, 46, 42, 8), rounded(0, 34, 28, 24, 4)], white, 26, 16, 3)
    slab(rounded(0, 34, 30, 26, 4), leather_dark(), 20, 14, 2)
    slab(rounded(0, -42, 96, 84, 6), white, 26, 14, 3)
    for s in (1, -1):
        slab(rounded(s * 22, -42, 36, 68, 4), material("door", "B03024", 0.45), 32, 14, 3)
        for turn in (1, -1):
            a = math.radians(62 * turn)
            bar = [(x * math.cos(a) - y * math.sin(a) + s * 22, x * math.sin(a) + y * math.cos(a) - 42) for x, y in rounded(0, 0, 70, 9, 3)]
            slab(bar, white, 42 + turn, 9, 2)
    if lawn:
        slab(grass, green, 50, 26, 6)


def cut(pts, within):
    """The part of a shape that is inside another one."""
    part = Polygon(pts).intersection(Polygon(within))
    return list(part.exterior.coords)[:-1]


def moved(build, x, y, z, k):
    """Builds something k times as large, somewhere else."""
    before = set(bpy.context.scene.objects)
    build()
    for o in set(bpy.context.scene.objects) - before:
        o.scale = tuple(v * k for v in o.scale)
        o.location = (o.location.x * k + x / K, o.location.y * k + y / K, o.location.z * k + z / K)


def wheat(x, y, height, lean):
    """One golden ear on its stalk."""
    straw, grain = material("straw", "D9A23A", 0.6), material("grain", "FFC94A", 0.45, coat=0.2)
    def place(pts):
        return shifted(turned(pts, lean), x, y)
    slab(place(rounded(0, height / 2, 6, height, 2)), straw, 60, 8, 1.2)
    for i in range(4):
        for s in (1, -1):
            slab(place(shifted(turned(soften([(0, -9), (6, 0), (0, 11), (-6, 0)], 4), -28 * s), s * 6, height - 26 + i * 11)), grain, 64 + i, 12, 3)
    slab(place(shifted(soften([(0, -9), (6, 0), (0, 12), (-6, 0)], 4), 0, height + 18)), grain, 68, 12, 3)


def rebirth_farm():
    """The farm at sunrise, with the two golden arrows racing round it (UI/RebirthReady.luau)."""
    sky = circle(0, 0, 150, 96)
    dawn, ray = material("dawn", "FFB765", 0.8), material("ray", "FFE08A", 0.8)
    far, near = material("far", "8CC152", 0.75, grain=(3, 3), dark="7AB045", bump=0.1), material("near", "5FA541", 0.7, grain=(3, 3), dark="4C8E34", bump=0.15)
    slab(circle(0, 0, 160, 96), leather_dark(), -60, 20, 5)
    slab(sky, dawn, -50, 20, 4)
    for i in range(12):
        a = [math.radians(30 * i + d) for d in (-7.5, 7.5)]
        slab(cut([(0, -10)] + [(300 * math.cos(t), -10 + 300 * math.sin(t)) for t in a], circle(0, 0, 146, 96)), ray, -32, 6, 1.5)
    slab(cut(circle(0, -10, 104, 64), sky), material("sun", "FFF0B0", 0.7), -30, 12, 4)
    slab(cut(circle(-95, -190, 170, 96), circle(0, 0, 146, 96)), far, -24, 14, 5)
    slab(cut(circle(95, -200, 170, 96), circle(0, 0, 146, 96)), far, -22, 14, 5)
    slab(cut(circle(0, -330, 270, 128), circle(0, 0, 146, 96)), near, -10, 24, 7)
    moved(lambda: farm(lawn=False), 0, 8, 0, 0.95)
    slab(cut(circle(0, -330, 262, 128), circle(0, 0, 146, 96)), near, 50, 26, 7)
    for x, y, height, lean in ((-100, -98, 66, 8), (-80, -112, 78, 2), (-117, -80, 46, 16), (100, -98, 66, -8), (80, -112, 78, -2), (117, -80, 46, -16)):
        wheat(x, y, height, lean)
    arrows(184, 1.12, 112, 146)


def prize_star(won=True):
    """A cut golden star, or the wooden hollow that waits for one."""
    size, waist = 108, 0.52
    whole = star(0, -8, size, waist)
    if won:
        outline(whole, by=9, z=-14)
        slab(whole, gold_deep(), 0, 34, 5)
        points = star(0, -8, size - 17, waist)
        chisel([[(q, (0, -8)) for q in points + points[:1]]], material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5), 34, 34)
    else:
        rim = Polygon(whole).buffer(9, 8)
        slab([list(rim.exterior.coords)[:-1], star(0, -8, size - 22, waist)], wood_edge(), 0, 30, 6)
        slab(star(0, -8, size - 10, waist), material("hollow", "8A5A30", 0.8), -10, 14, 2)


# ------------------------------------------------ build mode's icons, 256 x 256
def leaf_green():
    return material("leaf", "7CC142", 0.4, coat=0.3)


def shifted(pts, x, y):
    return [(px + x, py + y) for px, py in pts]


def hammer():
    """The building hammer (assets/blender/hammer.py) seen from the side."""
    steel = material("steel", "C9D3DE", 0.3, 0.35)
    a = -38
    handle = turned([(-15, 60), (15, 60), (18, -20), (20, -96), (14, -108), (-14, -108), (-20, -96), (-18, -20)], a)
    head = turned([(-32, 44), (42, 44), (42, 92), (-20, 92), (-60, 84), (-88, 56), (-100, 16), (-74, 14), (-62, 38), (-46, 46)], a)
    end = turned([(38, 36), (74, 36), (74, 98), (38, 98)], a)
    handle, head, end = (shifted(p, -4, -6) for p in (handle, head, end))
    outline(handle, head, end)
    slab(handle, wood_edge(), 0, 40, 10)
    slab(shifted(turned(rounded(0, -62, 44, 76, 8), a), -4, -6), red(), 6, 44, 8)
    for y in (-42, -62, -82):
        slab(shifted(turned(rounded(0, y, 46, 5, 2), a), -4, -6), red_deep(), 46, 8, 1.5)
    slab(soften(head, 6), iron(), 16, 46, 9)
    slab(soften(end, 9), steel, 12, 56, 10)
    ball(*shifted(turned([(8, 68)], a), -4, -6)[0], 62, 11, gold())


def move():
    """A gold cross of four arrows."""
    pts = []
    for turn in (0, -90, -180, -270):
        pts += turned([(-19, 19), (-19, 56), (-46, 56), (0, 112), (46, 56), (19, 56)], turn)
    pts = fit([pts], 9)[0]
    outline(pts)
    slab(pts, gold_deep(), 0, 22, 3)
    inner = Polygon(pts).buffer(-5, 8)
    slab(list(inner.exterior.coords)[:-1], gold(), 12, 24, 5, 7)


def turn():
    """One gold arrow round to the right. Mirrored in the game for the other way."""
    r, w = 70, 17
    arc = [math.radians(d) for d in range(230, -11, -8)]
    body = [((r + w) * math.cos(t), (r + w) * math.sin(t)) for t in arc] + [((r - w) * math.cos(t), (r - w) * math.sin(t)) for t in reversed(arc)]
    head = [(r - 48, 4), (r + 48, 4), (r + 6, -62)]
    whole = unary_union([Polygon(body), Polygon(head)]).buffer(0.5)
    pts = fit([[(x - 4, y + 2) for x, y in list(whole.exterior.coords)[:-1]]], 8)[0]
    outline(pts)
    slab(pts, gold_deep(), 0, 22, 3)
    slab(list(Polygon(pts).buffer(-5, 8).exterior.coords)[:-1], gold(), 12, 26, 8)


def store():
    """A wooden crate with an arrow going in."""
    crate = rounded(0, -50, 190, 104, 8)
    arrow = fit([shifted([(-19, 60), (19, 60), (19, 12), (48, 12), (0, -42), (-48, 12), (-19, 12)], 0, 52)], 6)[0]
    outline(crate, arrow)
    slab(rounded(0, -50, 180, 96, 4), leather_dark(), 0, 14, 3)
    for y in (-18, -50, -82):
        slab(rounded(0, y, 182, 28, 4), wood(), 8, 20, 4)
    for s in (1, -1):
        slab(rounded(s * 80, -50, 28, 104, 6), wood_up(), 20, 24, 6)
        for y in (-18, -82):
            ball(s * 80, y, 45, 6, nail())
    slab(arrow, leaf_green(), 44, 26, 8)


def magnet():
    """A horseshoe magnet, its ends up, with two sparks."""
    white = material("steel", "DDE4EC", 0.3, 0.3)
    def shoe(y0, y1):
        arc = [math.radians(d) for d in range(180, 361, 6)]
        return [(-76, y1), (-76, y0)] + [(76 * math.cos(t), y0 + 76 * math.sin(t)) for t in arc] + [(76, y0), (76, y1), (30, y1), (30, y0)] + [(30 * math.cos(t), y0 + 30 * math.sin(t)) for t in reversed(arc)] + [(-30, y0), (-30, y1)]
    whole = turned(shoe(-26, 58), 0)
    outline(whole)
    slab(whole, red(), 0, 46, 11, 7)
    for s in (1, -1):
        slab(rounded(s * 53, 38, 48, 44, 7), white, 2, 50, 9)
        for x, y, a in ((s * 53, 88, 0), (s * 90, 80, -s * 35), (s * 22, 84, s * 25)):
            spark = shifted(turned(rounded(0, 0, 12, 24, 5), a), x, y)
            outline(spark, by=5)
            slab(spark, gold(), 4, 14, 2.5)


def check():
    pts = fit([[(-92, -2), (-62, 30), (-24, -10), (62, 84), (94, 52), (-24, -76)]], 9)[0]
    outline(pts)
    slab(pts, leaf_green(), 0, 38, 12, 7)


def cross():
    pts = []
    for i in range(4):
        pts += turned([(-19, 19), (-19, 92), (19, 92)], -90 * i)
    pts = fit([turned(pts, 45)], 8)[0]
    outline(pts)
    slab(pts, red(), 0, 38, 12, 7)


def picket(x, top=66, w=36):
    return [(x - w / 2, -82), (x + w / 2, -82), (x + w / 2, top - 22), (x, top), (x - w / 2, top - 22)]


def fence():
    posts = [picket(x) for x in (-78, -26, 26, 78)]
    rails = [rounded(0, y, 226, 24, 6) for y in (18, -42)]
    outline(*posts, *rails)
    for r in rails:
        slab(r, wood_edge(), 0, 26, 6)
    for p in posts:
        slab(p, wood(), 20, 24, 7)
    for x in (-78, -26, 26, 78):
        for y in (18, -42):
            ball(x, y, 44, 5, nail())


def gate():
    """A farm gate: two posts, a frame and its cross brace."""
    posts = [rounded(s * 92, 0, 32, 180, 7) for s in (1, -1)]
    bars = [rounded(0, y, 160, 22, 5) for y in (50, 2, -46)]
    brace = turned(rounded(0, 0, 176, 20, 4), 31)
    outline(*posts, *bars, shifted(brace, 0, 2))
    slab(shifted(brace, 0, 2), wood_edge(), 0, 22, 5)
    for b in bars:
        slab(b, wood(), 12, 24, 6)
    for p in posts:
        slab(p, wood_up(), 6, 44, 9)
    for y in (50, -46):
        slab(rounded(-66, y, 50, 14, 4), iron(), 36, 12, 3)
    ball(62, 2, 40, 9, gold())


def trough():
    """A wooden trough full of water, seen from the front."""
    water = material("water", "4FB4E6", 0.12, coat=0.6)
    side = [(-108, 34), (108, 34), (90, -56), (-90, -56)]
    legs = [[(s * 62 - 14, -50), (s * 62 + 14, -50), (s * 62 + 18, -92), (s * 62 - 10, -92)] for s in (1, -1)]
    top = [(108 * math.cos(math.radians(d)), 34 + 34 * math.sin(math.radians(d))) for d in range(0, 181, 6)]
    drop = soften([(0, 118), (22, 84), (0, 70), (-22, 84)], 14)
    outline(side, top, *legs, drop)
    slab(top + [(-108, 30), (108, 30)], wood_edge(), 0, 18, 5)
    slab([(88 * math.cos(math.radians(d)), 34 + 23 * math.sin(math.radians(d))) for d in range(0, 181, 6)] + [(-88, 26), (88, 26)], water, 14, 12, 3)
    for leg in legs:
        slab(leg, wood_up(), 0, 24, 5)
    for i in range(3):
        y1, y0 = 34 - i * 30, 6 - i * 30
        half = lambda y: 90 + 18 * (y + 56) / 90
        slab([(-half(y1), y1), (half(y1), y1), (half(y0), y0), (-half(y0), y0)], wood(), 20, 24, 5)
    for s in (1, -1):
        slab([(s * 70 - 9, 38), (s * 70 + 9, 38), (s * 64 + 9, -60), (s * 64 - 9, -60)], iron(), 40, 12, 3)
    slab(drop, water, 20, 26, 9)


def garden():
    """A flower in a clay pot."""
    clay = material("clay", "D5713F", 0.6)
    petal = material("petal", "FF7E9D", 0.45, coat=0.2)
    pot = [(-46, -40), (46, -40), (34, -108), (-34, -108)]
    rim = rounded(0, -36, 112, 26, 7)
    stem = rounded(0, 0, 13, 80, 5)
    leaves = [soften([(s * 4, -22), (s * 34, 10), (s * 68, 8), (s * 44, -18)], 16) for s in (1, -1)]
    petals = [shifted(circle(0, 0, 24, 24), 38 * math.cos(math.radians(72 * i + 90)), 53 + 38 * math.sin(math.radians(72 * i + 90))) for i in range(5)]
    outline(pot, rim, stem, *leaves, *petals)
    slab(stem, leaf_green(), 0, 16, 5)
    for l in leaves:
        slab(l, leaf_green(), 6, 18, 6)
    for p in petals:
        slab(p, petal, 14, 26, 11, 7)
    slab(circle(0, 53, 22), gold(), 34, 22, 9)
    slab(pot, clay, 6, 36, 8)
    slab(rim, clay, 14, 42, 9)


def path():
    """Paving stones that wind up through the grass."""
    stone = material("paving", "CFC3AE", 0.75, grain=(2, 2), dark="B3A68F", bump=0.12)
    green = material("grass", "6DB04A", 0.7, grain=(3, 3), dark="569539", bump=0.15)
    turf = soften([(-104, -96), (104, -96), (72, 96), (-72, 96)], 40)
    stones = [(-34, -66, 74, 44, 4), (40, -58, 62, 42, -8), (6, -16, 84, 34, 6), (-34, 22, 52, 32, -6), (26, 26, 54, 30, 5), (-4, 62, 62, 26, -4)]
    outline(turf)
    slab(turf, green, 0, 26, 9)
    for x, y, w, h, a in stones:
        slab(shifted(turned(rounded(0, 0, w, h, 12), a), x, y), stone, 16, 22, 7)


def decor():
    """A lantern."""
    glow = material("glow", "FFE48A", 0.3, coat=0.4)
    cap = [(-58, 40), (58, 40), (26, 76), (-26, 76)]
    body = [(-46, 40), (46, 40), (38, -62), (-38, -62)]
    base = rounded(0, -76, 124, 30, 8)
    ring = [circle(0, 90, 26), circle(0, 90, 14)]
    outline(cap, body, base, ring[0])
    slab(ring, iron(), 0, 16, 4)
    slab(body, glow, 0, 26, 6)
    slab(soften([(0, 24), (18, -14), (0, -40), (-18, -14)], 14), material("flame", "FF9A2E", 0.4, coat=0.3), 24, 14, 5)
    for s in (1, -1):
        slab([(s * 48 - 7, 42), (s * 48 + 7, 42), (s * 40 + 7, -64), (s * 40 - 7, -64)], iron(), 14, 26, 5)
    slab(cap, red(), 16, 34, 8)
    slab(base, red(), 10, 40, 8)


def ruler():
    """How big a pen is: a yellow rule."""
    a = 35
    bar = turned(rounded(0, 0, 226, 70, 8), a)
    outline(bar)
    slab(bar, gold(), 0, 30, 7)
    for i in range(9):
        long = i % 2 == 0
        h = 34 if long else 20
        slab(turned(rounded(-88 + i * 22, 33 - h / 2, 7, h, 2), a), leather_dark(), 28, 6, 1.5)



def shop():
    """A market stall seen from the front: a striped awning over a wooden counter, with a gold coin."""
    white = material("cloth", "FFF4DC", 0.6)
    bright = material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5)
    back = rounded(0, -22, 168, 140, 5)
    counter = rounded(0, -76, 204, 56, 8)
    top, low, drop = 106, 34, 20  # the awning: its ridge, where the scallops start, how far they hang
    n, narrow, wide = 5, 178, 226

    def side(i, y):
        """The x of the seam left of stripe i, at height y."""
        k = min(max((top - y) / (top - low), 0), 1)
        return ((narrow + (wide - narrow) * k) * (i / n - 0.5))

    def stripe(i):
        a, b = side(i, low), side(i + 1, low)
        mid, half = (a + b) / 2, (b - a) / 2
        hang = [(mid + half * math.cos(math.radians(d)), low + drop * math.sin(math.radians(d))) for d in range(0, -181, -12)]
        return [(side(i, top), top), (side(i + 1, top), top)] + hang

    outline(back, counter, *[stripe(i) for i in range(n)], by=8, z=-20)
    slab(back, leather_dark(), -8, 14, 2)
    for s in (1, -1):
        slab(rounded(s * 84, -10, 18, 120, 4), wood_up(), 0, 26, 4)
    # the counter: two planks and a top
    slab(counter, wood_edge(), 18, 34, 5)
    for y in (-68, -89):
        slab(rounded(0, y, 186, 18, 4), wood(), 40, 18, 3)
    slab(rounded(0, -51, 214, 16, 5), wood_up(), 30, 40, 4)
    for i in range(n):
        slab(stripe(i), red() if i % 2 == 0 else white, 50, 24, 5)
    slab(rounded(0, top, narrow + 12, 15, 6), wood_up(), 62, 26, 5)
    # the coin, in front of it all
    y, r = -26, 47
    slab(circle(0, y, r + 6, 72), leather_dark(), 72, 14, 3)
    slab(circle(0, y, r, 72), gold_deep(), 80, 22, 3)
    slab([circle(0, y, r - 1, 72), circle(0, y, r - 9, 72)], bright, 96, 14, 3)
    points = star(0, y - 1, r - 14, 0.5)
    chisel([[(q, (0, y - 1)) for q in points + points[:1]]], bright, 102, 14)


def trade():
    """A handshake of two work gloves, a red sleeve and a green one."""
    light, tan = material("glove", "FFD98C", 0.6), material("glove_tan", "C98646", 0.65)
    cloth = material("sleeve_green", "5FA541", 0.55)
    dark = leather_dark()
    lift = 25  # how far the arms slope down to the sides, in degrees

    def arm(pts, way):
        """Shapes are drawn for an arm lying flat with its hand at the middle; way 1 comes from the left."""
        return turned([(way * x, y) for x, y in pts], way * lift)

    def bar(x, y, long, wide, turn):
        """A finger: a round-ended bar with its middle at x, y."""
        a = math.radians(turn)
        line = LineString([(x - math.cos(a) * (long - wide) / 2, y - math.sin(a) * (long - wide) / 2), (x + math.cos(a) * (long - wide) / 2, y + math.sin(a) * (long - wide) / 2)])
        return list(line.buffer(wide / 2, 10).exterior.coords)[:-1]

    def part(pts, mat, z, thick, bevel, edge=5):
        """A piece with a dark rim, so that it stands out from what is under it."""
        slab(list(Polygon(pts).buffer(edge, 8).exterior.coords)[:-1], dark, z - 6, thick - 4, 3)
        slab(pts, mat, z, thick, bevel)

    up = 10
    hand = soften([(-74, 38), (-26, 60), (22, 58), (44, 34), (42, -22), (20, -52), (-28, -56), (-74, -36)], 18)
    sleeve = rounded(-90, 0, 40, 98, 8)
    cuff = rounded(-71, 0, 20, 112, 8)
    left = [[(x, y + up) for x, y in arm(p, 1)] for p in (hand, sleeve, cuff)]
    right = [[(x, y + up) for x, y in arm(p, -1)] for p in (hand, sleeve, cuff)]
    thumb = bar(14, 47 + up, 88, 37, -27)
    tips = [bar(-36 + 25 * i, -46 + up - (0, 8, 8, 1)[i], 58, 25, 70) for i in range(4)]
    outline(*left, *right, thumb, *tips, by=8, z=-20)
    part(right[0], tan, 0, 30, 9)
    part(left[0], light, 24, 30, 9)
    for (_, sleeve, cuff), mat in ((left, red()), (right, cloth)):
        slab(sleeve, mat, 20, 40, 9)
        part(cuff, paper(), 40, 34, 6, 4)
    for tip in tips:
        part(tip, tan, 76, 22, 7, 4)
    part(thumb, tan, 78, 26, 9, 4)


def news():
    """A poster nailed up at the sheriff's office: a red headline, a gold star and lines of print."""
    a = 5  # how crooked it hangs

    def at(pts):
        return shifted(turned(pts, a), 0, -4)

    sheet = at(wobble(168, 208, 1.6, 12))
    ink = material("ink", "7A5230", 0.7)
    bright = material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5)
    outline(sheet, by=9)
    slab(sheet, paper_edge(), 0, 14, 4)
    slab(at(wobble(156, 196, 1.6, 12)), paper(), 8, 12, 3)
    slab(at(rounded(0, 54, 132, 38, 7)), red_deep(), 18, 10, 3)
    slab(at(rounded(0, 56, 124, 30, 6)), red(), 22, 14, 5)
    for x, w in ((-34, 40), (22, 56)):  # the headline's two words
        slab(at(rounded(x, 56, w, 9, 4)), paper(), 34, 6, 2)
    middle = at([(0, -9)])[0]
    points = at(star(0, -9, 46, 0.48))
    slab(list(Polygon(points).buffer(7, 8).exterior.coords)[:-1], gold_deep(), 18, 14, 4)
    chisel([[(q, middle) for q in points + points[:1]]], bright, 32, 20)
    for y, w in ((-62, 118), (-79, 88)):
        slab(at(rounded(0, y, w, 10, 4)), ink, 18, 6, 2)
    x, y = at([(0, 90)])[0]
    ball(x, y, 26, 13, iron())


def cog(teeth=8, tip=112, root=84, wide=0.3, narrow=0.2):
    """The outline of a cog. wide, narrow: half a tooth at its foot and at its tip, as a share of a step."""
    step, pts = 2 * math.pi / teeth, []
    for i in range(teeth):
        a = i * step + step / 2
        for r, b in ((root, -wide), (tip, -narrow), (tip, narrow), (root, wide)):
            pts.append((r * math.cos(a + b * step), r * math.sin(a + b * step)))
        for k in range(1, 4):  # round between two teeth
            b = wide + (1 - 2 * wide) * k / 4
            pts.append((root * math.cos(a + b * step), root * math.sin(a + b * step)))
    return pts


def settings():
    """An iron cog with a sheriff's star on its hub."""
    steel = material("steel", "B9B4AC", 0.34, 0.45, grain=(3, 3), dark="99938A", bump=0.08)
    bright = material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5)
    edge = soften(cog(), 7)
    outline(edge, by=8)
    slab(edge, steel, 0, 26, 8)
    slab([circle(0, 0, 70), circle(0, 0, 60)], iron(), 24, 8, 3)
    slab(circle(0, 0, 61), red_deep(), 18, 10, 3)
    points = star(0, 0, 50, 0.48)
    slab(list(Polygon(points).buffer(5, 8).exterior.coords)[:-1], gold_deep(), 26, 12, 4)
    chisel([[(q, (0, 0)) for q in points + points[:1]]], bright, 38, 20)


def ribbon():
    """A red bandana ribbon for a word or two, stretching sideways, with a gold thread along both edges."""
    w, h = 500, 104
    ends = [(w / 2, h / 2), (w / 2 - 34, 0), (w / 2, -h / 2), (-w / 2, -h / 2), (-w / 2 + 34, 0), (-w / 2, h / 2)]
    slab(soften(ends, 8), red_deep(), 0, 16, 5)
    face = [(x * 0.972, y * 0.86) for x, y in ends]
    slab(soften(face, 7), red(), 12, 14, 5)
    for y in (33, -33):
        slab(rounded(0, y, w - 84, 5, 2), gold(), 25, 5, 1.6)


# ---------------------------------------------------------------- the bull ride
WAYS = {"Left": 180, "Down": -90, "Up": 90, "Right": 0}


def way_arrow(turn, size):
    pts = [(1, 0), (0.12, 0.86), (0.12, 0.36), (-0.9, 0.36), (-0.9, -0.36), (0.12, -0.36), (0.12, -0.86)]
    return soften(turned([(x * size, y * size) for x, y in pts], turn), size * 0.16)


def ride_disc(turn):
    """What the bull flings at you: a brass concho with a red leather face, stitched, and an arrow."""
    cream = material("cream", "FFF1D2", 0.45, coat=0.2)
    slab(circle(0, 0, 122), leather_dark(), -16, 24, 6)
    slab(circle(0, 0, 114), gold(), 0, 36, 13)
    slab(circle(0, 0, 91), red_deep(), 22, 20, 4)
    slab(circle(0, 0, 86), material("red_leather", "D23A28", 0.5, grain=(2, 2), dark="B82D1E", bump=0.12, coat=0.15), 28, 28, 10)
    for i in range(20):
        a = 360 / 20 * i
        slab(turned(rounded(74, 0, 5, 13, 2.4), a), cream, 52, 8, 1.6)
    slab(way_arrow(turn, 49), red_deep(), 50, 14, 3)
    slab(way_arrow(turn, 43), cream, 58, 16, 5)


def ride_loop(turn):
    """The open button: a loop of rope, clear inside but for a faint arrow."""
    ropes = [material("rope%d" % i, c, 0.85, grain=(3, 3), dark=d, bump=0.2) for i, (c, d) in enumerate((("E9C88C", "D2AC6C"), ("DDB878", "C49C5C"), ("F0D49E", "DAB87C")))]
    slab([circle(0, 0, 125), circle(0, 0, 88)], leather_dark(), -30, 20, 5)
    n, twists, big, small = 720, 17, 106.5, 7.6
    for k, mat in enumerate(ropes):
        c = bpy.data.curves.new("strand", "CURVE")
        c.dimensions = "3D"
        c.bevel_depth, c.bevel_resolution = 9.4 / K, 5
        s = c.splines.new("POLY")
        s.points.add(n - 1)
        for i, q in enumerate(s.points):
            a = 2 * math.pi * i / n
            b = twists * a + 2 * math.pi * k / 3
            r = big + small * math.cos(b)
            q.co = (r * math.cos(a) / K, r * math.sin(a) / K, (12 + small * math.sin(b)) / K, 1)
        s.use_cyclic_u = True
        c.materials.append(mat)
        bpy.context.collection.objects.link(bpy.data.objects.new("strand", c))
    slab(way_arrow(turn, 40), ropes[2], 0, 16, 5)


def early_bird():
    """The morning bonus: a robin that has caught its worm, in front of the rising sun (client UI/MorningBonus.luau)."""
    sky = circle(0, 0, 112, 96)
    inside = circle(0, 0, 105, 96)
    outline(sky, by=8, z=-50)
    slab(sky, material("dawn", "FFAE5C", 0.8), -40, 20, 4)
    for i in range(12):
        a = [math.radians(30 * i + d) for d in (-7.5, 7.5)]
        slab(cut([(0, -34)] + [(260 * math.cos(t), -34 + 260 * math.sin(t)) for t in a], inside), material("ray", "FFD678", 0.8), -24, 6, 1.5)
    slab(cut(circle(0, -34, 82, 64), inside), material("sun", "FFF0B0", 0.7), -20, 12, 4)
    slab(cut(circle(0, -196, 138, 96), inside), material("hill", "6DB04A", 0.7, grain=(3, 3), dark="569539", bump=0.15), -12, 24, 7)

    feather, wing = material("feather", "A8744A", 0.6), material("wing", "7A4C28", 0.6)
    body = soften([(-92, 6), (-52, 20), (-22, 60), (12, 82), (46, 68), (58, 36), (50, -12), (22, -52), (-22, -56), (-56, -26)], 34)
    breast = soften([(20, 44), (56, 32), (50, -12), (22, -51), (-18, -54), (-2, -18), (10, 8)], 22)
    beak = soften([(44, 66), (106, 44), (46, 24)], 5)
    legs = [rounded(x, -64, 11, 46, 5) for x in (-10, 16)]
    # The worm hangs from the beak in an S.
    line = [(82 + 12 * math.sin(t / 24 * math.pi * 2), 56 - 96 * t / 24) for t in range(25)]
    worm = list(LineString(line).buffer(9.5, 12).exterior.coords)[:-1]
    outline(body, beak, worm, *legs, by=5, z=8)
    for leg in legs:
        slab(leg, gold_deep(), 24, 14, 3)
    slab(body, feather, 20, 40, 13, 8)
    slab(cut(breast, body), material("breast", "F0562B", 0.5, coat=0.2), 46, 22, 8)
    slab(soften([(-84, 8), (-24, 34), (8, 12), (-6, -22), (-44, -22)], 20), wing, 54, 20, 8)
    slab(beak, gold(), 40, 22, 3.5)
    ball(30, 54, 68, 12, material("eye", "1B120C", 0.12, coat=1.0))
    ball(34, 59, 78, 4, material("glint", "FFFFFF", 0.2))
    slab(worm, material("worm", "F58BA0", 0.35, coat=0.5), 58, 18, 6)


def shine(r, color, strength, solid, fall):
    """A flat round light: full strength up to `solid` of its radius, and then fading out to its edge."""
    m = bpy.data.materials.new("shine")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    co, length = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    span = t.nodes.new("ShaderNodeMapRange")
    span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = solid * r / K, r / K
    span.inputs["To Min"].default_value, span.inputs["To Max"].default_value = 1, 0
    power = t.nodes.new("ShaderNodeMath")
    power.operation = "POWER"
    power.inputs[1].default_value = fall
    scale = t.nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = strength
    clear, glow, both, out = (t.nodes.new("ShaderNode" + n) for n in ("BsdfTransparent", "Emission", "MixShader", "OutputMaterial"))
    glow.inputs["Color"].default_value = rgb(color)
    t.links.new(co.outputs["Object"], length.inputs[0])
    t.links.new(length.outputs["Value"], span.inputs["Value"])
    t.links.new(span.outputs[0], power.inputs[0])
    t.links.new(power.outputs[0], scale.inputs[0])
    t.links.new(scale.outputs[0], both.inputs[0])
    t.links.new(clear.outputs[0], both.inputs[1])
    t.links.new(glow.outputs[0], both.inputs[2])
    t.links.new(both.outputs[0], out.inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=2 * r / K)
    o = bpy.context.object
    o.data.materials.append(m)
    return o


def sun():
    """The sun in the sky (client DayNight.luau): a warm disc in a wide glow."""
    shine(128, "FFC65A", 0.75, 0.38, 2.4).location.z = 0
    shine(60, "FFD873", 1, 0.93, 1).location.z = 0.1
    shine(55, "FFF6CF", 1, 0.55, 1.2).location.z = 0.2


def moon():
    """The full moon in the sky (client DayNight.luau), with craters and dark seas."""
    shine(128, "9DB6F2", 0.42, 0.55, 2.2).location.z = -1.2
    m = bpy.data.materials.new("moon")
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Roughness"].default_value = 1
    p.inputs["Emission Strength"].default_value = 0.35
    co = t.nodes.new("ShaderNodeTexCoord")
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.1, 2
    ramp = t.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.42, rgb("A9B0C6")
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.56, rgb("F3EFDD")
    t.links.new(co.outputs["Object"], noise.inputs[0])
    t.links.new(noise.outputs[0], ramp.inputs[0])
    t.links.new(ramp.outputs[0], p.inputs["Base Color"])
    t.links.new(ramp.outputs[0], p.inputs["Emission Color"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=0.78)
    o = bpy.context.object
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    # Craters: a bowl with a raised rim, pressed into the side that faces us.
    for x, y, r in ((-0.3, 0.34, 0.17), (0.26, 0.4, 0.1), (0.36, -0.02, 0.2), (-0.12, -0.08, 0.11), (-0.46, -0.12, 0.13), (0.08, -0.46, 0.17), (-0.32, -0.44, 0.09), (0.02, 0.6, 0.08), (0.56, 0.3, 0.09), (0.48, -0.38, 0.1), (-0.02, 0.2, 0.06), (-0.6, 0.18, 0.08)):
        at = Vector((x, y, math.sqrt(0.78 ** 2 - x * x - y * y)))
        for v in o.data.vertices:
            d = (v.co - at).length / r
            if d < 1.35:
                push = -0.3 * r * (1 - d * d) if d < 0.9 else 0.09 * r * (1 - abs(d - 1.05) / 0.3)
                v.co += v.co.normalized() * push


# ---------------------------------------------------------------- danger ahead on the chicken run
def danger():
    """A road sign: a yellow triangle with a dark rim. What is coming goes on top, dark, from z = 26."""
    big, small = [soften([(0, 122 - d), (126 - d * 0.9, -98 + d * 0.55), (-126 + d * 0.9, -98 + d * 0.55)], 34) for d in (0, 24)]
    slab(big, material("danger_rim", "2B1A12", 0.4, coat=0.3), -14, 32, 9)
    slab(small, material("danger", "FFC21F", 0.35, coat=0.4), 10, 20, 7)


def ink():
    return material("danger_ink", "2B1A12", 0.45)


def edged(shapes, by=7, z=26):
    """The dark edge round everything that stands in front of the sign."""
    grown = unary_union([Polygon(q).buffer(0.1).buffer(by, 8) for q in shapes])
    for part in getattr(grown, "geoms", [grown]):
        slab(list(part.exterior.coords)[:-1], ink(), z, 16, 4)


def both(pts):
    """A shape on the right, and the same on the left."""
    return [pts, [(-x, y) for x, y in reversed(pts)]]


def danger_bull():
    """An angry brown bull's head from the front."""
    danger()
    hide, deep, snout = material("hide", "A4582C", 0.5, coat=0.25), material("hide_dark", "6E3518", 0.55), material("snout", "F0B99A", 0.45, coat=0.3)
    horn, white = material("horn", "FFF3D6", 0.35, coat=0.4), material("eye_white", "FFFFFF", 0.3, coat=0.5)
    horns = both(soften([(20, 22), (47, 24), (58, 38), (54, 66), (74, 46), (75, 18), (56, 2), (24, 0)], 9))
    ears = both(soften([(34, 6), (62, 0), (72, -16), (54, -22), (36, -14)], 8))
    head = soften([(-34, 26), (34, 26), (42, -4), (34, -40), (24, -58), (-24, -58), (-34, -40), (-42, -4)], 18)
    nose = soften([(-26, -36), (26, -36), (37, -56), (31, -82), (-31, -82), (-37, -56)], 16)
    tuft = soften([(-27, 28), (-12, 37), (0, 32), (12, 38), (27, 28), (19, 8), (8, 14), (0, 0), (-9, 14), (-19, 8)], 5)
    edged(horns + ears + [head, nose, tuft])
    for q in horns:
        slab(q, horn, 40, 20, 6)
    for q in ears:
        slab(q, deep, 40, 16, 5)
    slab(head, hide, 42, 26, 9)
    slab(tuft, deep, 60, 16, 5)
    slab(nose, snout, 56, 24, 9)
    for q in both(circle(14, -58, 6.5)):
        slab(q, deep, 74, 10, 2)
    for q in both(soften([(7, -21), (7, -9), (27, 0), (28, -18)], 4)):
        slab(q, white, 60, 14, 2)
    for q in both(circle(15, -14, 5)):
        slab(q, ink(), 70, 8, 1.5)
    for q in both(soften([(3, -7), (4, 0), (31, 12), (33, 3)], 2)):          # brows
        slab(q, deep, 68, 12, 2)


def danger_tornado():
    """A grey twister in front of the sign, hanging from a storm cloud, winding down to a point and throwing up dust."""
    danger()
    before = set(bpy.data.objects)
    top, foot = 80, -86
    def across(y):                                          # half as wide as the funnel is at a height, and where its middle is
        t = (y - foot) / (top - foot)
        return 7 + 72 * t ** 1.5, 27 * math.sin(t * 5.4 + 0.3) * (1 - 0.85 * t)
    def level(y, tilt=0.0, n=20):                           # the front of a ring round it, from left to right
        w, x = across(y)
        return [(x - w * math.cos(math.pi * k / n), y - w * 0.27 * math.sin(math.pi * k / n) + tilt * math.cos(math.pi * k / n) * w) for k in range(n + 1)]
    cloud = [(-74, 88, 19), (-50, 98, 20), (-22, 100, 20), (6, 99, 20), (34, 100, 20), (60, 96, 20), (80, 87, 17), (-34, 86, 18), (-4, 84, 18), (26, 85, 18), (52, 84, 17)]
    dust = [(-36, -88, 15), (-13, -94, 18), (14, -94, 19), (38, -88, 15)]
    levels = [top - (top - foot) * q for q in (0, 0.19, 0.37, 0.54, 0.7, 0.85, 1)]
    whole = level(top) + [(across(y)[1] + across(y)[0], y) for y in range(top - 6, foot, -6)] + [(across(y)[1] - across(y)[0], y) for y in range(foot, top, 6)]
    grown = unary_union([Polygon(q).buffer(0.1).buffer(8, 8) for q in (whole, *[circle(*q) for q in cloud + dust])])
    for part in getattr(grown, "geoms", [grown]):
        slab(list(part.exterior.coords)[:-1], ink(), 26, 18, 4)
    light, mid, dark = material("twist_light", "E9F0F6", 0.5, coat=0.2), material("twist_mid", "A9BACB", 0.5, coat=0.2), material("twist_dark", "64788F", 0.6)
    for x, y, r in cloud:
        ball(x, y, 62, r, dark, 0.8)
    for k, (a, b) in enumerate(zip(levels, levels[1:])):    # bands that wind round it
        slab(level(a - 2, 0.07) + level(b + 3, 0.07)[::-1], light if k % 2 == 0 else mid, 42 + k, 18, 3)
    for x, y, r in dust:
        ball(x, y, 58, r, material("dust", "E2B77C", 0.8), 0.8)
    for o in set(bpy.data.objects) - before:                # drawn large; no larger than the others on the sign
        o.scale = [v * 0.76 for v in o.scale]
        o.location.x, o.location.y = o.location.x * 0.76, o.location.y * 0.76 - 0.17


def danger_boards():
    """A bridge of brown boards, broken through the middle, with water splashing in the gap."""
    danger()
    tan, brown = material("deck", "D9944F", 0.55, grain=(0.6, 6), dark="BC7636", bump=0.2), material("deck2", "B8743A", 0.55, grain=(0.6, 6), dark="97592A", bump=0.2)
    raw, water, foam = material("raw", "FFE0A3", 0.6), material("water", "2FA4E0", 0.2, coat=0.8), material("foam", "DDF5FF", 0.3, coat=0.5)
    rows = []
    for y, wide, gap in ((23, 37, 12), (-8, 50, 17), (-39, 63, 14), (-70, 76, 20)):
        h = 13.5
        rows.append([[(-wide, y + h), (-gap - 6, y + h), (-gap + 5, y + 6), (-gap - 5, y), (-gap + 4, y - 7), (-gap - 3, y - h), (-wide - 6, y - h)],
                     [(wide + 6, y - h), (gap + 5, y - h), (gap - 5, y - 6), (gap + 4, y + 1), (gap - 4, y + 7), (gap + 5, y + h), (wide, y + h)]])
    pool = [(-24, 36), (24, 36), (38, -84), (-38, -84)]
    drops = [circle(x, y, r) for x, y, r in ((0, 57, 8), (-17, 47, 6), (17, 48, 6.5))]
    edged([pool, *drops, *[q for row in rows for q in row]])
    slab(pool, water, 38, 10, 3)
    for y, w in ((8, 9), (-24, 12), (-56, 12)):              # ripples
        slab(rounded(0, y, w * 2, 5, 2.4), foam, 46, 6, 1.5)
    for x, y, r in ((0, 57, 8), (-17, 47, 6), (17, 48, 6.5)):
        ball(x, y, 56, r, water, 0.8)
    for i, row in enumerate(rows):
        for q in row:
            slab(q, tan if i % 2 == 0 else brown, 50, 20, 3.5)
        for way, q in zip((1, -1), row):                     # splinters, and a nail in each board
            tips = q[2:5]
            for x, y in tips[::2]:
                slab([(x - way * 7, y + 3.5), (x + way * 7, y), (x - way * 7, y - 3.5)], raw, 62, 10, 1)
        for x in (-1, 1):
            ball(x * (abs(row[0][0][0]) - 7), (row[0][0][1] + row[0][-1][1]) / 2, 71, 3.6, nail())


PIECES = {
    # name: (width, height, build, how many times larger the picture is; 1 if left out)
    "Planks": (1024, 512, planks),
    "Frame": (512, 512, frame),
    "Sign": (768, 160, sign),
    "SignLarge": (768, 160, sign, 2),  # only for loading_farm.py, which cuts it in two
    "Paper": (512, 512, paper_card),
    "ButtonGold": (512, 160, lambda: button(gold(), gold_deep())),
    "ButtonWood": (512, 160, lambda: button(wood(), wood_edge())),
    "ButtonRed": (512, 160, lambda: button(red(), red_deep())),  # the chase's LEAVE button
    "Rebirth": (256, 256, rebirth, 2),
    "Bolt": (256, 256, bolt),
    "Coins": (256, 256, coins),
    "Trophy": (256, 256, trophy),
    "Boot": (256, 256, boot),
    "Dumbbell": (256, 256, dumbbell),
    "Farm": (256, 256, farm),
    "Shop": (256, 256, shop, 2),
    "Trade": (256, 256, trade, 2),
    # The changelog (src/client/UI/ChangelogMenu.luau)
    "News": (256, 256, news, 2),
    "Ribbon": (512, 112, ribbon),
    "Settings": (256, 256, settings, 2),  # src/client/UI/SettingsMenu.luau

    # The bull ride (Ride in UIArt.luau)
    **{"Ride/Disc" + way: (256, 256, lambda turn=turn: ride_disc(turn)) for way, turn in WAYS.items()},
    **{"Ride/Loop" + way: (256, 256, lambda turn=turn: ride_loop(turn)) for way, turn in WAYS.items()},
    "Ride/Flame": (256, 256, flame),

    # What is coming on the chicken run (src/client/Training/RaceDanger.luau)
    "Danger/Bull": (256, 256, danger_bull),
    "Danger/Tornado": (256, 256, danger_tornado),
    "Danger/Boards": (256, 256, danger_boards),

    # The sky and the morning bonus
    "Sky/Sun": (256, 256, sun, 2),
    "Sky/Moon": (256, 256, moon, 2),
    "EarlyBird": (256, 256, early_bird, 2),

    "Star": (256, 256, prize_star),
    "StarEmpty": (256, 256, lambda: prize_star(False)),
    "RebirthFarm": (472, 472, rebirth_farm, 2),
    # Build mode (src/client/Build/BuildUI.luau)
    "Hammer": (256, 256, hammer),
    "Move": (256, 256, move),
    "Turn": (256, 256, turn),
    "Store": (256, 256, store),
    "Magnet": (256, 256, magnet),
    "Check": (256, 256, check),
    "Cross": (256, 256, cross),
    "Fence": (256, 256, fence),
    "Gate": (256, 256, gate),
    "Trough": (256, 256, trough),
    "Garden": (256, 256, garden),
    "Decor": (256, 256, decor),
    "Path": (256, 256, path),
    "Ruler": (256, 256, ruler),
}


def main():
    args = [a for a in sys.argv[1:] if a != "--"]
    out = args[0] if args else OUT
    os.makedirs(out, exist_ok=True)
    for name in args[1:] or PIECES:
        w, h, build, *times = PIECES[name]
        new_scene(w, h)
        bpy.context.scene.render.resolution_percentage = round(100 * (times[0] if times else 1))
        build()
        bpy.context.scene.render.filepath = os.path.join(os.path.abspath(out), name + ".png")
        bpy.ops.render.render(write_still=True)


main()
