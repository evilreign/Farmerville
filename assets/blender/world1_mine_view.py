"""Pictures of the abandoned mine beside the great lion, as the player finds it.

    python assets/blender/world1_mine_view.py [--draft] [--out dir] [--states buried,half,open] [--view front,close,side]
"""
import json
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402

arg = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
DRAFT = "--draft" in sys.argv
OUT = arg("--out", SA.PREV)
# Local places at the end of the valley, x and studs from its end, as World1Layout has them (MINE) and as World1.luau puts the rest.
MINE, LION = 42.0, -15.1
CLIFFS = json.load(open(arg("--cliffs"))) if "--cliffs" in sys.argv else [["W1_RedCliff_A", 78, 9, 0.95, 0], ["W1_RedRock", 19.5, 2, 1.5, 0], ["W1_RedCliff_C", 88, -30, 1.0, -1.57], ["W1_RedCliff_B", -62, 9, 1.0, 0.1]]
VIEWS = {"front": ((30, -74, 10), (30, 0, 10), 24), "close": ((40, -44, 6.5), (47, 0, 8.0), 26), "side": ((20, -34, 8), (48, -8, 6), 26), "eye": ((42, -20, 7.0), (42, 10, 4.6), 22), "door": ((41, -7.5, 5.4), (42.4, 14, 1.8), 20), "lion": ((-4, -96, 12), (10, 0, 14), 24)}
GONE = {"buried": 0, "rocks": 5, "half": 9, "soil": 11, "open": 99}
ORDER = ["Boulder1", "Plank1", "Boulder2", "Boulder3", "Plank2", "Boulder4", "Boulder5", "Plank3", "Boulder6", "Dirt1", "Dirt2", "Dirt3", "Dirt4", "Dirt5"]


def load(pack, where):
    bpy.ops.import_scene.gltf(filepath=os.path.join(where, "W1Pack_%s.glb" % pack))
    found = {}
    for o in list(bpy.context.selected_objects):
        if "__" in o.name:
            found.setdefault(o.name.split("__")[0], []).append(o)
    return found


def words(big, small):
    """The words the game writes on the board."""
    import world1_mine as MP
    for text, size, z in ((big, 1.35, 0.35), (small, 0.95, -1.05)):
        c = bpy.data.curves.new("Words", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.offset = text, size, "CENTER", "CENTER", 0.03
        o = bpy.data.objects.new("Words", c)
        o.matrix_world = Matrix.Translation((MINE, 4 + MP.FRONT_Y - 2.42, MP.TALL + 1.0)) @ Matrix.Rotation(MP.SIGN_TILT, 4, "Y") @ Matrix.Translation((0, 0, z)) @ Matrix.Rotation(1.5708, 4, "X")
        m = bpy.data.materials.new("Words")
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SA.srgb((58, 38, 24))
        c.materials.append(m)
        bpy.context.scene.collection.objects.link(o)


def main():
    T.clear_scene()
    SA.setup_preview_scene((960, 540) if DRAFT else (1920, 1080), 12 if DRAFT else 32)
    bpy.context.scene.render.threads_mode = "AUTO"
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:      # the preview's own lawn
        bpy.data.objects.remove(o)
    world = os.path.join(SA.ROOT, "World1")
    models = {**load("Savannah9", world), **load("SavannahRocks", world), **load("SavannahMine", arg("--packs", "/tmp/w1draft" if DRAFT else world))}
    origin = {}
    for name, parts in models.items():
        pts = [o.matrix_world @ v.co for o in parts for v in o.data.vertices]
        origin[name] = ((min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2)
        for o in parts:
            o.hide_render = True

    def place(name, x, y, scale=1.0, yaw=0.0, own_origin=None, z=0.0):
        ox, oy = own_origin or origin[name]
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4) @ Matrix.Translation((-ox, -oy, 0))
        out = []
        for o in models[name]:
            c = o.copy()
            c.matrix_world = M @ o.matrix_world
            c.hide_render = False
            bpy.context.scene.collection.objects.link(c)
            out.append(c)
        return out
    place("W1_LionRock", LION, -2)
    for name, x, y, scale, yaw in CLIFFS:
        place(name, x, y, scale, yaw)
    # The mine stands by the black end of its tunnel, as the game stands it.
    import world1_mine as MP
    void = next(o for o in models["W1_AbandonedMine"] if "__Void" in o.name)
    pts = [void.matrix_world @ v.co for v in void.data.vertices]
    vx, vz = sum(p.x for p in pts) / len(pts), sum(p.z for p in pts) / len(pts)
    sink = MP.TALL * 0.6 - MP.drop(MP.DARK_Y) - vz
    rubble = [o for o in place("W1_AbandonedMine", MINE, 4, own_origin=(vx, 0), z=sink) if o.name.split("__")[1].startswith(("Dirt", "Boulder", "Plank", "Spoil"))]
    # What the game does to the dark: black that no light changes, and sheets one sees through (SHADES in World1.luau).
    clear = {"Void": 0.0, "Shade1": 0.6, "Shade2": 0.5, "Shade3": 0.4}
    for o in list(bpy.context.scene.objects):
        part = o.name.split("__")[-1].split(".")[0]
        if part.startswith("Ember") and not o.hide_render:
            m = bpy.data.materials.new(part)
            e = m.node_tree.nodes["Principled BSDF"].inputs
            e["Emission Color"].default_value, e["Emission Strength"].default_value = SA.srgb((255, 186, 104) if part == "Ember1" else (176, 112, 54)), 1.0
            o.data.materials.clear()
            o.data.materials.append(m)
        if part in clear:
            m = bpy.data.materials.new("Black")
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
            m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 1 - clear[part]
            o.visible_shadow = o.visible_diffuse = False
            o.data.materials.clear()
            o.data.materials.append(m)
    words("ABANDONED MINE", "KEEP OUT!")
    me = bpy.data.meshes.new("Floor")
    me.from_pydata([(x, y, 0) for y in (-500, 4, 60) for x in (-300, MINE - 9, MINE + 9, 300)], [], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (4, 5, 9, 8), (6, 7, 11, 10)])
    m = bpy.data.materials.new("Floor")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SA.srgb((214, 156, 108))
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Floor", me))
    B.figure(39, -30)
    for state in arg("--states", "buried,half,open").split(","):
        n = GONE[state]
        for o in rubble:
            part = o.name.split("__")[1].split(".")[0]
            if part.startswith("Spoil"):
                o.scale.z = o.scale.x = o.scale.y = 1
                o.hide_render = n == 0
            else:
                o.hide_render = ORDER.index(part) < n
        for view in arg("--view", "close").split(","):
            eye, aim, lens = VIEWS[view]
            path = os.path.join(OUT, "mine_%s_%s.png" % (state, view))
            SA.render(path, eye, aim, lens)
            print("PICTURE", path, flush=True)


if __name__ == "__main__":
    main()
