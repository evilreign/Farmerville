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
from shapely.geometry import Polygon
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


def rebirth():
    """Two golden arrows racing in a circle round a red star, all cut with a sharp ridge."""
    bright = material("gold_cut", "FFC23A", 0.42, 0.3, coat=0.5)
    ruby = material("ruby", "E8321F", 0.22, coat=0.6)
    r, tail, neck, tip = 82, -5, 100, 151  # degrees, along the arrow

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
            half = max(8 + 15 * k ** 0.7 - inset, 1.0)  # thin at the tail, wide at the head
            outer.append(at(r + half, a))
            inner.append(at(r - half, a))
            ridge.append(at(r, a))
        barb = 37 - 1.9 * inset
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


def farm():
    """A red barn seen from the front, with white trim and crossed doors, on a bit of grass."""
    white = material("trim", "FFF4DC", 0.6)
    green = material("grass", "6DB04A", 0.7, grain=(3, 3), dark="569539", bump=0.15)
    walls = [(-74, -88), (74, -88), (74, 22), (50, 70), (0, 100), (-50, 70), (-74, 22)]
    grass = [(-104, -98), (104, -98), (112, -82), (92, -66), (66, -72), (-66, -72), (-92, -66), (-112, -82)]
    # The roof: a thick band along the top of the walls, hanging over a little.
    top = [(-94, 10), (-62, 78), (0, 116), (62, 78), (94, 10)]
    under = [(74, 2), (48, 60), (0, 89), (-48, 60), (-74, 2)]
    outline(walls, top + under, grass)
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
    slab(grass, green, 50, 26, 6)


# ---------------------------------------------------------------- the bull ride's falling circles
# Lanes from left to right: press left, down, up, right.
LANES = {"Left": (180, "4FB84A", "1F6B2A"), "Down": (-90, "E8432F", "7E1A10"), "Up": (90, "FFC42E", "9A6206"), "Right": (0, "3E97E8", "17498A")}
# The board seen from above and behind: how large things are at a height y of the picture. These are the
# sums of `at()` in src/client/Training/BullUI.luau, on its 560 x 380 board.
BOARD = (560, 380)
LINE_Y, FAR_Y, FAR_SCALE, LANE = 310, 30, 0.42, 112


def lane_scale(y):
    vanish = (FAR_Y - LINE_Y * FAR_SCALE) / (1 - FAR_SCALE)
    return (y - vanish) / (LINE_Y - vanish)


def lane_arrow(turn, size):
    pts = [(1, 0), (0.12, 0.86), (0.12, 0.36), (-0.9, 0.36), (-0.9, -0.36), (0.12, -0.36), (0.12, -0.86)]
    return soften(turned([(x * size, y * size) for x, y in pts], turn), size * 0.16)


def note(way):
    """A circle that falls: a coloured dome in a cream rim, with the arrow of its lane."""
    turn, color, dark = LANES[way]
    face = material("note_" + way, color, 0.28, coat=0.5)
    slab(circle(0, 0, 122), leather_dark(), -16, 24, 6)
    slab(circle(0, 0, 114), material("note_rim", "FFF1D2", 0.4, coat=0.3), 0, 34, 12)
    slab(circle(0, 0, 92), material("note_deep_" + way, dark, 0.5), 20, 20, 4)
    slab(circle(0, 0, 87), face, 26, 44, 20, 10)
    slab(lane_arrow(turn, 50), material("note_deep_" + way, dark, 0.5), 60, 14, 3)
    slab(lane_arrow(turn, 44), material("note_rim", "FFF1D2", 0.4, coat=0.3), 68, 16, 5)


def open_button(way):
    """The open button a circle falls into: an iron ring lined with the lane's colour, clear inside."""
    turn, color, dark = LANES[way]
    paint = material("open_" + way, color, 0.35, coat=0.4)
    slab([circle(0, 0, 125), circle(0, 0, 92)], iron(), 0, 40, 9)
    slab([circle(0, 0, 112), circle(0, 0, 86)], paint, 28, 24, 8)
    slab(lane_arrow(turn, 46), paint, 0, 16, 5)


def lane_board():
    """The board the circles slide down: four dark planks that run away from you between two rails."""
    w, h = BOARD
    def at(lanes, y):  # picture pixels, y down, to the middle of the scene, y up
        return (lanes * LANE * lane_scale(y), h / 2 - y)
    def strip(a, b, top, bottom):
        return [at(a, top), at(b, top), at(b, bottom), at(a, bottom)]
    top, bottom = 14, h - 8
    dark = material("lane", "4C2F1B", 0.65, grain=(5, 0.35), dark="3C2414", bump=0.3)
    dark2 = material("lane2", "583922", 0.65, grain=(5, 0.35), dark="472C19", bump=0.3)
    slab(strip(-2.1, 2.1, top, bottom), leather_dark(), -20, 20, 2)
    for i in range(4):
        slab(strip(i - 1.975, i - 1.025, top, bottom), dark if i % 2 else dark2, 0, 16, 3)
    for s in (1, -1):
        slab(strip(2.0 if s > 0 else -2.2, 2.2 if s > 0 else -2.0, top - 4, bottom + 4), gold_deep(), 0, 44, 2.6)
        for y in (60, 118, 196, 296):
            x, up = at(s * 2.1, y)
            ball(x, up, 45, 5.5 * lane_scale(y), nail())


PIECES = {
    # name: (width, height, build, how many times larger the picture is; 1 if left out)
    "Planks": (1024, 512, planks),
    "Frame": (512, 512, frame),
    "Sign": (768, 160, sign),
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
    # The bull ride (Ride in UIArt.luau)
    "Ride/Board": (*BOARD, lane_board, 1.8),
    **{"Ride/Note" + way: (256, 256, lambda way=way: note(way)) for way in LANES},
    **{"Ride/Open" + way: (256, 256, lambda way=way: open_button(way)) for way in LANES},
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
