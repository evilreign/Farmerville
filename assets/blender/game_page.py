"""The pictures for the game's page on Roblox: the thumbnail and the icon.

Run (Blender 5.x as a Python module; Rye-Regular.ttf as in loading_farm.py):
    python assets/blender/game_page.py                 # both -> assets/UI/GamePage
    python assets/blender/game_page.py --only Icon     # one of them
    python assets/blender/game_page.py --fast          # small and rough, for iteration

  Thumbnail  1920 x 1080: a farmer has a T. rex on the lasso, a gold lion and a diamond horse run by
  Icon       1024 x 1024 (Roblox shows it at 512 and at 150)

Only things that are in the game: its own animals, posed with their own clips, its trees, windmill
and lasso; the farm is the one of the loading screen and the farmer the one of the emotes menu.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageChops, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emotes  # noqa: E402
import loading_farm as lf  # noqa: E402
import portal_menu as pm  # noqa: E402
from portal_menu import camera, material, place, puff, scatter, sun  # noqa: E402

rig = emotes.rig
pm.OUT = os.path.join(pm.ASSETS, "UI", "GamePage")
h = lf.h


# ---------------------------------------------------------------------------
# Animals and the farmer
# ---------------------------------------------------------------------------
def beast(name, clip, frame, at, size, turn, z=0.0, tweak=None):
    """An animal in the middle of one of its own clips. `turn` 0 looks at us, 90 to our right.
    `tweak` bone -> degrees (x, y, z) more. -> (object, bone -> (head, tail) in the world)"""
    before, acts = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(pm.ASSETS, "Animals", name + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    find = lambda: next((a for a in bpy.data.actions if a not in acts and a.name.split(".")[0] == clip), None)  # noqa: E731
    action = find()
    if not action:
        mine = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(pm.ASSETS, "Animals", "Clips", name.split("_")[0] + "_" + clip + ".glb"))
        action = find()
        new += [o for o in bpy.data.objects if o not in mine]
    if arm.animation_data is None:
        arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = action
    arm.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(int(frame), subframe=frame % 1)
    if tweak:
        saved = {b.name: b.matrix_basis.copy() for b in arm.pose.bones}
        arm.animation_data_clear()
        for b in arm.pose.bones:
            b.matrix_basis = saved[b.name]
        for bone, (x, y, zz) in tweak.items():
            b = arm.pose.bones[bone]
            b.matrix_basis = b.matrix_basis @ (Matrix.Rotation(math.radians(x), 4, "X") @ Matrix.Rotation(math.radians(y), 4, "Y") @ Matrix.Rotation(math.radians(zz), 4, "Z"))
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    body = next(o for o in new if o.type == "MESH" and o.data.materials and arm in (o.parent, o.find_armature()))
    me = bpy.data.meshes.new_from_object(body.evaluated_get(deps), depsgraph=deps)
    me.transform(body.matrix_world)
    m = Matrix.Translation((*at, z)) @ Matrix.Rotation(math.radians(turn + 180), 4, "Z") @ Matrix.Scale(size, 4)
    bones = {b.name: (m @ arm.matrix_world @ b.head, m @ arm.matrix_world @ b.tail) for b in arm.pose.bones}
    for o in new:
        bpy.data.objects.remove(o)
    ob = bpy.data.objects.new(name, me)
    ob.matrix_world = m
    bpy.context.scene.collection.objects.link(ob)
    return ob, bones


def face(parts):
    """A big happy face instead of the small one of the menu."""
    for ob in parts["Head"][1:4]:
        bpy.data.objects.remove(ob)
    head = [parts["Head"][0], *parts["Head"][4:]]
    for s in (-1, 1):
        head.append(emotes.ball((0.23, 0.35, 0.1), "24150F", (s * 0.25, 0.1, -0.56)))
        head.append(emotes.ball((0.09, 0.12, 0.05), "FFFFFF", (s * 0.25 + 0.045, 0.18, -0.61)))
        c = bpy.data.curves.new("brow", "CURVE")
        c.dimensions, c.bevel_depth, c.use_fill_caps = "3D", 0.035, True
        p = c.splines.new("POLY")
        p.points.add(6)
        for i, q in enumerate(p.points):
            t = i / 6 * 2 - 1
            q.co = (*(emotes.TO @ Vector((s * 0.25 + 0.15 * t, 0.37 - 0.05 * t * t, -0.59))), 1)
        c.materials.append(emotes.material("6B4024"))
        ob = bpy.data.objects.new("brow", c)
        bpy.context.collection.objects.link(ob)
        head.append(ob)

    def mouth(k, y, color, top):
        """An open smile: flat above, round below."""
        n = 24
        pts = [(-0.27 * k, y)] + [(0.27 * k * -math.cos(math.pi * i / n), y - 0.27 * k * math.sin(math.pi * i / n)) for i in range(1, n)] + [(0.27 * k, y)]
        verts = [emotes.TO @ Vector((x, v, top)) for x, v in pts] + [emotes.TO @ Vector((x, v, -0.5)) for x, v in pts]
        m = len(pts)
        ob = pm.add("Mouth", verts, [tuple(range(m))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)], emotes.material(color), False)
        head.append(ob)

    mouth(1, -0.09, "5A1C16", -0.585)
    n = 16  # teeth, a band along the top
    pts = [(-0.225, -0.105), (0.225, -0.105), (0.205, -0.175), (-0.205, -0.175)]
    head.append(pm.add("Teeth", [emotes.TO @ Vector((x, y, -0.592)) for x, y in pts], [(0, 1, 2, 3)], emotes.material("FFFFFF"), False))
    parts["Head"] = head


def farmer(pose, at, turn, size=1.0, z=0.0):
    """The farmer in a pose. `turn` 0 looks at us, 90 to our right. -> part -> matrix in the world"""
    parts = emotes.farmer()
    face(parts)
    world = rig.fk(pose)
    m = Matrix.Translation((*at, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(size, 4)
    out = {}
    for part, obs in parts.items():
        r, p = world[part]
        k = (emotes.TO @ Matrix(r) @ emotes.TO.transposed()).to_4x4()
        k.translation = emotes.TO @ Vector(p)
        out[part] = m @ k
        for ob in obs:
            ob.matrix_world = m @ k
    return out


# ---------------------------------------------------------------------------
# The lasso
# ---------------------------------------------------------------------------
def spline(points, step=0.05, closed=False):
    """Through all the points, evenly spaced."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    get = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (get(i + k) for k in (-1, 0, 1, 2))
        for s in range(24):
            t = s / 24
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    out.append(pts[0].copy() if closed else pts[-1].copy())
    even, left = [out[0]], step
    for a, b in zip(out, out[1:]):
        length = (b - a).length
        at = left
        while at <= length:
            even.append(a.lerp(b, at / length))
            at += step
        left = at - length
    return even


def rope(points, r=0.13, closed=False):
    """Three strands, twisted, along the points."""
    line = spline(points, r * 0.45, closed)
    m = bpy.data.materials.get("Rope") or material("Rope", "e2b56a", 0.8)
    normal = (line[1] - line[0]).orthogonal().normalized()
    frames = []
    for i, p in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        normal = (normal - d * normal.dot(d)).normalized()
        frames.append((p, normal.copy(), d.cross(normal)))
    for s in range(3):
        c = bpy.data.curves.new("Rope", "CURVE")
        c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", r * 0.56, 3, True
        sp = c.splines.new("POLY")
        sp.points.add(len(frames) - 1)
        for i, (p, u, v) in enumerate(frames):
            a = s * math.tau / 3 + i * 0.45 * 0.9
            sp.points[i].co = (*(p + (u * math.cos(a) + v * math.sin(a)) * r * 0.55), 1)
        sp.use_smooth = True
        c.materials.append(m)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("Rope", c))


def noose(ob, middle, along, toward, r=0.13, reach=4.0):
    """A loop pulled tight round the animal where a plane cuts it. -> the point of it nearest `toward`"""
    along = along.normalized()
    u = along.orthogonal().normalized()
    v = along.cross(u)
    n = 40
    far = [0.0] * n
    for q in ob.data.vertices:
        d = ob.matrix_world @ q.co - middle
        if abs(d.dot(along)) < 0.35 and d.length < reach:
            x, y = d.dot(u), d.dot(v)
            i = int((math.atan2(y, x) / math.tau) % 1 * n) % n
            far[i] = max(far[i], math.hypot(x, y))
    known = [i for i in range(n) if far[i] > 0]
    for i in range(n):
        if not far[i]:
            far[i] = far[min(known, key=lambda k: min((k - i) % n, (i - k) % n))]
    hull = [max(far[(i + k) % n] * (1 - 0.03 * abs(k)) for k in (-2, -1, 0, 1, 2)) for i in range(n)]
    ring = [middle + (u * math.cos((i + 0.5) / n * math.tau) + v * math.sin((i + 0.5) / n * math.tau)) * (hull[i] + r * 0.7) for i in range(n)]
    rope(ring, r, True)
    knot = min(ring, key=lambda p: (p - toward).length)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r * 2.1, location=knot)
    bpy.context.object.data.materials.append(bpy.data.materials["Rope"])
    return knot


# ---------------------------------------------------------------------------
# The farm behind them
# ---------------------------------------------------------------------------
def farm(barn_at, barn_turn, mill_at, trees, keep, clouds, mill_size=1.15):
    z = lambda x, y: h(x, y) - 0.25  # noqa: E731
    lf.ground()
    lf.barn((*barn_at, z(*barn_at)), barn_turn, 1.15)
    place("Buildings/Building_Windmill", at=mill_at, size=mill_size, z=z(*mill_at))
    for x, y, s, t, kind in trees:
        place("Trees/Tree_Broadleaf_" + kind, at=(x, y), size=s, turn=t, z=z(x, y) - 0.3)
    for i in range(-6, 7):
        x = i * 7.6
        place("Shops/FarmPack_Fences", "Fence_T2_Panel6", (x, 22), 1.0, 0, h(x, 22))
        place("Shops/FarmPack_Fences", "Fence_T2_Post", (x + 3.8, 22), 1.0, 0, h(x, 22))
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Marigold", "W1_Flowers_Windflower", "W1_Flowers_CloverBloom"], 40, (-36, 36, -44, 18), keep, 0.72, 4, h)
    scatter("World1/W1Pack_Trees", ["W1_Flowers_Sunflower"], 22, (-44, 44, 23, 28), lambda x, y: True, 0.95, 5, h)
    for j, kind in enumerate(lf.GRASS):
        scatter("Grass/" + kind, [""], 80, (-36, 36, -46, 20), keep, 0.55, 20 + j, h)
    cloud = material("Cloud", "ffffff", 1.0, 0, 0.62)
    for x, yy, zz, s, seed in clouds:
        puff(x, yy, zz, s, cloud, seed)


def fill():
    """Soft light from our side, so that no face is dark."""
    light = bpy.data.lights.new("Fill", "SUN")
    light.color, light.energy, light.angle = pm.srgb("fff4e2")[:3], 1.5, 1.2
    light.use_shadow = False
    ob = bpy.data.objects.new("Fill", light)
    ob.rotation_euler = (math.radians(72), 0, math.radians(18))
    bpy.context.scene.collection.objects.link(ob)


def title(size, words, wide, middle, tilt=0.0):
    """The game's name in raised letters, with a dark edge, over the picture (transparent)."""
    pm.reset(size, 64, True)
    pm.plain_light(0.8)
    sun("fff0d0", 3.2, (40, 0, -30), 5)
    text = bpy.data.curves.new("Name", "FONT")
    text.body, text.font = words, bpy.data.fonts.load(lf.RYE)
    text.align_x, text.align_y = "CENTER", "CENTER"
    text.extrude = 0.07  # (no bevel: it grows thorns on Rye's sharp corners)
    ob = bpy.data.objects.new("Name", text)
    bpy.context.scene.collection.objects.link(ob)
    cream = material("Cream", "ffd84a", 0.35, 0, 0.25)
    nt = cream.node_tree  # gold below, cream above
    co, sep, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.25, pm.srgb("ffb31f")
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.8, pm.srgb("fff6cf")
    nt.links.new(co.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[1], ramp.inputs[0])
    b = nt.nodes["Principled BSDF"]
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    nt.links.new(ramp.outputs[0], b.inputs["Emission Color"])
    text.materials.append(cream)
    bpy.context.view_layer.update()
    k = wide / ob.dimensions.x
    ob.scale = (k, k * 1.12, k)
    ob.rotation_euler = (math.pi / 2, math.radians(tilt), 0)
    ob.location = (middle[0], 0, middle[1])
    camera((0, -40, 0), (0, 0, 0), ortho=16)
    im = pm.render("Title", size)
    a = im.getchannel("A")
    px = size[0] / 1920

    def grown(d):
        return a.filter(ImageFilter.GaussianBlur(d * px / 2)).point(lambda v: min(255, v * 12))

    out = Image.new("RGBA", size)
    for radius, color, drop in ((26, (58, 30, 14, 255), 9), (17, (122, 62, 26, 255), 0)):
        edge = Image.new("RGBA", size, color)
        mask = grown(radius)
        if drop:
            mask = ImageChops.lighter(mask, ImageChops.offset(mask, 0, round(drop * px)))
        edge.putalpha(mask)
        out.alpha_composite(edge)
    out.alpha_composite(im)
    return out


def lean(head=(0, 0, 0), **more):
    """The first pose of Chase_Hold: leaning back on the rope. More degrees on top, by the names of chase_r15.py."""
    return rig.add(rig.hold_pose(), hd=head, **more)


def hand(world, side):
    return world[side + "Hand"].translation.copy()


# ---------------------------------------------------------------------------
# The pictures
# ---------------------------------------------------------------------------
ROAR = {"Neck": (-18, 0, 0), "Neck2": (-10, 0, 0), "Jaw": (-14, 0, 0)}  # head low, towards the farmer, mouth wide open
REX = "TRex_Black"


def pull(who, knot, r):
    """The rope from the loop through both hands, its end hanging down behind them."""
    first, second = sorted((hand(who, "Left"), hand(who, "Right")), key=lambda p: (p - knot).length)
    d = (second - first).normalized()
    rope([second + d * 3 - Vector((0, 0, 2.6)), second + d * 0.9 - Vector((0, 0, 0.35)), second, first, first.lerp(knot, 0.5) - Vector((0, 0, 0.5)), knot], r)


def thumbnail():
    size = (960, 540) if pm.FAST else (1920, 1080)
    pm.reset((960, 540) if pm.FAST else size, 96, False)
    lf.morning()
    fill()
    who = farmer(lean(head=(8, -34, 0), lua=(-22, 0, -8), rua=(-34, 0, 14)), (-9.8, -32), 44, 1.7)
    rex, bones = beast(REX, "Startle", 11, (8.7, -16), 1.5, -46, tweak=ROAR)
    a, b = bones["Neck2"]
    pull(who, noose(rex, (a + b) / 2, b - a, Vector((2, -60, 0)), 0.17), 0.15)
    beast("Lion_Gold", "Run", 4, (-0.8, -9), 1.6, -8)
    beast("Horse_Diamond", "Run", 5, (19.5, -12), 1.4, -28)
    beast("Chicken_White", "Flee", 3, (0.2, -34), 1.6, 25)
    beast("Pig_Pink", "Run", 3, (12.6, -34), 1.5, -38)
    farm((-32, 56), 20, (30, 66), ((-62, 60, 1.0, 0, "A"), (-6, 104, 0.9, 30, "B"), (12, 92, 0.85, 140, "A"), (58, 74, 1.0, 200, "D"), (50, 40, 0.8, 220, "B"), (-58, 34, 0.8, 100, "C")),
         lambda x, y: math.hypot(x + 9, y + 34) > 5 and not (y < -34 and abs(x) > 8 and False), ((-104, 260, 74, 23, 1), (134, 260, 78, 23, 4)))
    camera((0, -62, 6.2), (0, 0, 10.2), 33)
    im = pm.render("Thumbnail", size)
    im.alpha_composite(title(size, "FARMERVILLE", 10.4, (0, 3.5)))
    pm.save(im.convert("RGB"), "Thumbnail")


def icon():
    """The same two, close by."""
    size = (512, 512) if pm.FAST else (1024, 1024)
    pm.reset(size if pm.FAST else size, 128, False)
    lf.morning()
    fill()
    who = farmer(lean(head=(8, -22, 0), lua=(-22, 0, -8), rua=(-34, 0, 14)), (-2.2, -36), 30, 1.75)
    turn = -38
    _, bones = beast(REX, "Startle", 11, (0, 0), 1.5, turn, tweak=ROAR)
    bpy.data.objects.remove(bpy.data.objects[REX])
    by = Vector((2.0, -29, 11.2)) - bones["Head"][0].lerp(bones["Head"][1], 0.6)
    rex, bones = beast(REX, "Startle", 11, by.xy, 1.5, turn, by.z, ROAR)
    a, b = bones["Neck2"]
    pull(who, noose(rex, (a + b) / 2, b - a, hand(who, "Left"), 0.2), 0.18)
    farm((-14, 40), 8, (40, 80), ((-40, 50, 1.0, 0, "A"), (27, 62, 0.8, 30, "B"), (-2, 120, 0.9, 200, "D")), lambda x, y: y > -26, ((-40, 260, 70, 23, 1), (44, 260, 84, 23, 4)))
    camera((0.1, -60, 8.4), (0.1, 0, 8.9), 82)
    pm.save(pm.render("Icon", size).convert("RGB"), "Icon")


if __name__ == "__main__":
    for key, make in {"Thumbnail": thumbnail, "Icon": icon}.items():
        if not pm.ONLY or key in pm.ONLY:
            make()
