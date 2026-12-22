"""Builds World 1's scenery and exports it as six packs to import: assets/World1/W1Pack_*.glb.

    python assets/blender/world1_packs.py                      # textures, all packs, check
    python assets/blender/world1_packs.py --only Zone1,Rocks   # some of them (Trees, Zone1..Zone4, Rocks)
Options: --draft (small quick bakes, written to /tmp/w1draft), --no-textures

A pack is one .glb with many models in it, so there is one file to import and one set of textures to upload
instead of a dozen. Rules the game relies on (Assets.splitPacks in src/shared/Util/Assets.luau):
  * every mesh is named <Model>__<Part>, e.g. W1_Windpump__Fan;
  * the models stand in one row along +X, in alphabetical order. The game reads which way the row runs to
    see whether Studio turned the pack on import, and turns it back.
1 metre = 1 stud, each model's base at z = 0, front facing -Y (Roblox +Z).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_props as P  # noqa: E402
import world1_textures as TX  # noqa: E402
import world1_trees as WT  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT = "/tmp/w1draft" if DRAFT else os.path.join(SA.ROOT, "World1")
SIZE = 1024 if DRAFT else 2048
GAP = 14.0
LEAFY = ("Leaves", "Petals")


def sheet(name, alpha):
    return bpy.data.materials.get(name) or SA.tex_material(name, SA.tex(name + ".png"), alpha=alpha, rough=0.9)


def leaves_object(mb, part, tex):
    return mb.to_object(part, sheet(tex, True), foliage=True)


def build_model(pack, name):
    """Returns ({part: object}, weight, pivots) with the model's base at z = 0."""
    if pack == "Trees":
        parts = {}
        for part, mb in WT.PLANTS[name]().items():
            parts[part] = mb.to_object(part, sheet("w1_bark", False)) if part == "Trunk" else leaves_object(mb, part, "w1_flowers" if part == "Petals" else "w1_foliage")
        site = None
    else:
        fns = P.ZONES[pack]
        site = P.Site(100 + list(fns).index(name[3:]) * 7 + len(pack) * 31)
        fns[name[3:]](site)
        parts = {n: kit.to_object(n) for n, kit in site.kits.items()}
        if site.g.leaves.faces:
            site.g.leaves.clamp_ground(0.02)
            parts["Leaves"] = leaves_object(site.g.leaves, "Leaves", "w1_foliage")
        for e in site.extras:
            for o in e():
                parts[o.name.split(".")[0]] = o
    if site:                                                 # things that dig into the ground end at the ground
        for o in parts.values():
            for v in o.data.vertices:
                v.co.z = max(v.co.z, 0.0)
    lo = min(v.co.z for o in parts.values() for v in o.data.vertices)
    for part, o in parts.items():
        o.data.transform(Matrix.Translation((0, 0, -lo)))
        if site and part in site.pivot:
            c = site.pivot[part] - Vector((0, 0, lo))
            o.data.transform(Matrix.Translation(-c))
            o.location = c
        o.name = o.data.name = "%s__%s" % (name, part)
    return parts, site.weight if site else 1.0


def bake(objs, weights, out_name):
    """One shared texture for every solid in the pack."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for o, w in zip(objs, weights):
        for d in o.data.uv_layers.active.data:
            d.uv = d.uv * w
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", shape_method="AABB", margin_method="FRACTION", margin=2.0 / SIZE)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(out_name, SIZE, SIZE, alpha=False)
    seen = set()
    for o in objs:
        for m in o.data.materials:
            if m.name not in seen:
                seen.add(m.name)
                n = m.node_tree.nodes.new("ShaderNodeTexImage")
                n.image = img
                m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 2 if DRAFT else 8
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    sc.render.bake.margin = 4
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    leaves = [o for o in sc.objects if o.type == "MESH" and o not in objs]
    for o in leaves:
        o.hide_render = True
    bpy.ops.object.bake(type="EMIT")
    for o in leaves:
        o.hide_render = False
    path = os.path.join(OUT if DRAFT else SA.TEX, out_name + ".png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    mat = SA.tex_material(out_name, path, rough=0.85)
    for o in objs:
        o.data.materials.clear()
        for p in o.data.polygons:
            p.material_index = 0
        o.data.materials.append(mat)


def names_in(pack):
    return sorted(WT.PLANTS) if pack == "Trees" else sorted("W1_" + n for n in P.ZONES[pack])


def build_pack(pack, only=None):
    T.clear_scene()
    if pack == "Rocks":
        P.void_textures_b()
    x, solids, weights, rows, everything = 0.0, [], [], [], []
    for name in names_in(pack):
        if only and name not in only:
            continue
        parts, w = build_model(pack, name)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in parts.values() for v in o.data.vertices]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        x += -lo[0]
        for part, o in parts.items():
            o.location.x += x
            everything.append(o)
            if pack != "Trees" and part not in LEAFY + ("Void", "SwirlGlow"):
                solids.append(o)
                weights.append(w)
        x += hi[0] + GAP
        rows.append((name, [hi[i] - lo[i] for i in range(3)], {p: SA.tri_count(o) for p, o in parts.items()}))
    if solids:
        bake(solids, weights, "w1_%s" % pack.lower())
    os.makedirs(OUT, exist_ok=True)
    bpy.context.scene.name = "W1Pack_" + pack
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    path = os.path.join(OUT, "W1Pack_%s.glb" % pack)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    for name, s, tri in rows:
        print("%-24s %5.1f x %5.1f x %5.1f  %6d tris  %s" % (name, *s, sum(tri.values()), tri))
    print("PACK %s: %d models, %d meshes, %.1f MB" % (pack, len(rows), len(everything), os.path.getsize(path) / 1e6), flush=True)


def check(pack):
    """Reads the file back the way the game does."""
    d = open(os.path.join(OUT, "W1Pack_%s.glb" % pack), "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    first = {}
    for n in js["nodes"]:
        assert "__" in n["name"] and js["meshes"][n["mesh"]]["name"] == n["name"], n
        assert len(js["meshes"][n["mesh"]]["primitives"]) == 1, n["name"]
        first.setdefault(n["name"].split("__")[0], []).append(n.get("translation", [0, 0, 0])[0])
    order = sorted(first, key=lambda k: sum(first[k]) / len(first[k]))
    assert order == sorted(order) == names_in(pack), order
    print("CHECK %s ok: %d models, textures: %s" % (pack, len(order), [i["name"] for i in js.get("images", [])]))


def main():
    args = sys.argv[1:]
    packs = ["Trees"] + list(P.ZONES)
    if "--only" in args:
        packs = args[args.index("--only") + 1].split(",")
    if "--no-textures" not in args:
        TX.make_all()
    for pack in packs:
        build_pack(pack)
        check(pack)


if __name__ == "__main__":
    main()
