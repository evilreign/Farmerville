"""Pictures of World 2 as the game builds it.

    lune run tests/world2/check.luau /tmp/w2.json          # first: where everything stands
    python assets/blender/world2_view.py --zone 1 [--view start,middle,back,side,hub] [--draft] [--out dir]

Reads the models from assets/World2 (or --packs dir) and the rock from the game's own layout. Light as in the cave: an even light
without sun shadows, the zone's haze, and a warm or coloured light at every glowing part.
"""
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world2_packs as W2P  # noqa: E402

arg = W2P.arg
DRAFT = "--draft" in sys.argv
ZONE = int(arg("--zone") or 1)
TOP = -46 - 400 * (ZONE - 1)
# name: camera (x off the trail, height, studs in), looks at (the same), lens
VIEWS = {
    "start": ((4, 9, 26), (0, 9, 150), 24),
    "middle": ((-14, 11, 120), (8, 9, 260), 24),
    "back": ((10, 10, 330), (0, 9, 180), 24),
    "side": ((34, 12, 175), (-70, 7, 215), 24),
    "other": ((-34, 12, 215), (70, 7, 175), 24),
    "wide": ((0, 40, 60), (0, 0, 260), 18),
    "border": ((3, 11, -75), (0, 9, 60), 22),                # through the zone's gate, from the zone before it
    "borderback": ((3, 11, 80), (0, 9, -60), 22),
    # Zone 9: the rocket
    "rocket": ((-49, 8, 296), (-53, 28, 352), 17),
    "rocketdoor": ((-56, 7, 306), (-55, 20, 352), 18),
    "rocketstreet": ((-20, 14, 215), (-20, 34, 352), 24),
    "rocketshaft": ((-56, 6, 316), (-56, 58, 352), 15),
    "hub": ((0, 10, -84), (0, 9, 0), 22),
}


def trail(z):
    if z > -46:
        return 0
    calm = 1
    for i in range(9):
        t = min(max((abs(z + 46 + 400 * i) - 15) / 115, 0), 1)
        calm = min(calm, t * t * (3 - 2 * t))
    return -math.sin((-46 - z) / 95) * 20 * calm


def at(x, y, z):
    """Studs in the game (y up, -z ahead) to Blender (z up, y ahead)."""
    return Vector((x, -z, y))


def painted(name):
    """Rock in the colour of the terrain's material at each vertex, with soft brushwork."""
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 0.35
    n.inputs["Detail"].default_value = 6
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.65
    ramp.color_ramp.elements[0].color = (0.82, 0.82, 0.82, 1)
    ramp.color_ramp.elements[1].color = (1.12, 1.12, 1.12, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    a, mix = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMix")
    a.attribute_name, mix.data_type, mix.blend_type = "rock", "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1
    nt.links.new(a.outputs["Color"], mix.inputs["A"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["B"])
    out = mix.outputs["Result"]
    nt.links.new(out, b.inputs["Base Color"])
    return m


def rock(data, lo, hi):
    """The floor, walls and ceiling between two local z, from the grid the game's layout gave."""
    mats = [painted("floor"), painted("wall")]
    cells = {(x, z): (f, c, k, below, above) for x, z, f, c, k, below, above in data["grid"] if lo - 8 <= z <= hi + 8}
    for name, pick in (("Floor", 0), ("Ceiling", 1)):
        index, verts, faces, kinds = {}, [], [], []
        for key, cell in cells.items():
            index[key] = len(verts)
            verts.append(at(key[0], min(cell[0], cell[1] + 2) if pick == 0 else cell[1], key[1]))
        for (x, z), cell in cells.items():
            quad = [(x, z), (x + 4, z), (x + 4, z - 4), (x, z - 4)]
            if all(q in index for q in quad):
                faces.append([index[q] for q in quad])
                kinds.append(1 if pick or cell[2] == 2 else 0)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", kinds)
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
        shades = me.attributes.new("rock", "FLOAT_COLOR", "POINT")
        shades.data.foreach_set("color", [v for c in cells.values() for v in SA.srgb(tuple(255 * u for u in (c[3 + pick] or c[4 - pick] or (0.5, 0.5, 0.5))))])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)


def main():
    data = json.load(open(arg("--data") or "/tmp/w2.json"))
    out = arg("--out") or SA.PREV
    names = (arg("--view") or "start,middle,back,side").split(",")
    T.clear_scene()
    SA.setup_preview_scene((960, 540) if DRAFT else (1920, 1080), 16 if DRAFT else 24)
    sc = bpy.context.scene
    sc.render.threads_mode = "AUTO"
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 3, 1
    for o in list(sc.objects):
        bpy.data.objects.remove(o)
    lo, hi = TOP - 760, TOP + (140 if ZONE == 1 else 300)
    models = {}
    for f in sorted(glob.glob(os.path.join(arg("--packs") or os.path.join(SA.ROOT, "World2"), "*.glb"))):
        bpy.ops.import_scene.gltf(filepath=f)
    for o in list(sc.objects):
        if "__" in o.name:
            shiny = W2P.shine(o)
            models.setdefault(o.name.split("__")[0], []).append((o.data, o.location.copy(), shiny, o.name.split("__")[1].split(".")[0]))
        bpy.data.objects.remove(o)
    look = data["looks"][ZONE - 1]
    if "border" in names[0] and ZONE > 1:                    # in a gate the light is halfway between the two zones
        before = data["looks"][ZONE - 2]
        look = {k: [(p + q) / 2 for p, q in zip(v, before[k])] if k in ("ambient", "haze", "tint") else (v + before[k]) / 2 if k == "density" else v for k, v in look.items()}
    ambient = SA.srgb(tuple(c * 255 for c in look["ambient"]))
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    for link in list(sc.world.node_tree.links):
        if link.to_node.type == "BACKGROUND":
            sc.world.node_tree.links.remove(link)
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = ambient
    placed = [p for p in data["placed"] if lo <= p["at"][2] <= hi]
    for p in placed:
        parts = models.get(p["name"])
        if not parts:
            continue
        pts = [loc + v.co for me, loc, _, _ in parts for v in (me.vertices[i] for i in range(0, len(me.vertices), max(1, len(me.vertices) // 400)))]
        a, b = Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))
        base = Matrix.Translation(-Vector(((a.x + b.x) / 2, (a.y + b.y) / 2, 0)))
        M = Matrix.Translation(at(*p["at"])) @ Matrix.Rotation(p["yaw"], 4, "Z") @ Matrix.Scale(p["scale"], 4) @ base
        for me, loc, shiny, part in parts:
            o = bpy.data.objects.new(p["name"], me)
            sc.collection.objects.link(o)
            o.matrix_world = M @ Matrix.Translation(loc)
            if shiny and p["folder"] != "Small":
                c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
                ld = bpy.data.lights.new("Lamp", "POINT")
                ld.color = SA.srgb(W2P.GLOWS[part])[:3]
                ld.energy, ld.shadow_soft_size, ld.use_shadow = 900, 1.0, False
                lamp = bpy.data.objects.new("Lamp", ld)
                lamp.location = o.matrix_world @ c
                sc.collection.objects.link(lamp)
            o.visible_shadow = False
    rock(data, lo, hi)
    for name in ("Floor", "Ceiling"):
        bpy.data.objects[name].visible_shadow = bpy.data.objects[name].visible_diffuse = False   # or they keep the ambient light out
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.use_shadow, sun.color = 3.0, False, tuple(look["tint"])
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(38), 0, math.radians(30))
    sc.collection.objects.link(so)
    import buildings as B
    B.figure(trail(TOP - 62) + 3, -(TOP - 62))
    B.figure(trail(TOP - 235) - 4, -(TOP - 235))
    haze(sc, SA.srgb(tuple(c * 255 for c in look["haze"])), look["density"])
    for z in (lo, hi):                                       # haze, not sky, where the picture's part of the cave ends
        me = bpy.data.meshes.new("End")
        me.from_pydata([at(x, y, z) for x, y in ((-140, -20), (140, -20), (140, 110), (-140, 110))], [], [(0, 1, 2, 3)])
        m = bpy.data.materials.new("End")
        em = m.node_tree.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = SA.srgb(tuple(c * 255 for c in look["haze"]))
        m.node_tree.links.new(em.outputs[0], m.node_tree.nodes["Material Output"].inputs["Surface"])
        me.materials.append(m)
        o = bpy.data.objects.new("End", me)
        o.visible_diffuse = o.visible_shadow = False
        sc.collection.objects.link(o)
    os.makedirs(out, exist_ok=True)
    for name in names:
        eye, aim, lens = VIEWS[name]
        spot = [at(trail(TOP - s) + x, h, TOP - s) for x, h, s in (eye, aim)]
        path = os.path.join(out, "world2_zone%d_%s.png" % (ZONE, name))
        SA.render(path, spot[0], spot[1], lens)
        print("PICTURE", path, flush=True)


def haze(sc, color, density):
    """Things fade into the haze with distance, as in the game's Atmosphere."""
    far = 1500 * (0.28 / max(density, 0.05))
    for m in bpy.data.materials:
        nt = m.node_tree
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"] if nt else []
        if not outs or not outs[0].inputs["Surface"].links:
            continue
        old = outs[0].inputs["Surface"].links[0].from_socket
        cam, em, mix = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixShader")
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 40, far
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.0, 1.0
        em.inputs["Color"].default_value = color
        nt.links.new(cam.outputs["View Distance"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], mix.inputs["Fac"])
        nt.links.new(old, mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], outs[0].inputs["Surface"])


if __name__ == "__main__":
    main()
