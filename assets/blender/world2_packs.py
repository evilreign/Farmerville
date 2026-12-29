"""Builds World 2's scenery and exports it as packs to import: assets/World2/W2Pack_*.glb.

    python assets/blender/world2_packs.py --only Zone1,Mine      # Zone1..Zone9, and the skins Mine, Deep, Core
    python assets/blender/world2_packs.py --only Zone1 --draft   # small quick bake, written to /tmp/w2draft
    python assets/blender/world2_packs.py --sheet Zone1          # a picture of every model in a finished pack
Options: --pack MineMouths,... (with --only Mine: just these packs of it)  --models A,B (only these, for a quick look; use it with --draft)

One texture sheet serves a whole pack, so a full pack is a blurry one. World 1's props have 18 pixels a stud or more, its rocks 8 or more.
The export prints this for each model. To sharpen a pack, spread it: PACKS = {"Zone1": [...], "Zone1House": ["MineTippleHouse"]} beside MODELS
gives every named pack a sheet of its own. --only Zone1 builds them all.

A pack's models come from MODELS in world2_zone<N>.py, world2_mine.py, world2_deep.py or world2_core.py:
{"MineCart": builder} becomes W2_MineCart. A builder gets a world1_props.Site, as in World 1; the pack rules are
those of world1_packs.py, which does the baking.
Parts whose names begin with Glow, and Fire, get no texture detail: the game makes them shine.
"""
import importlib
import json
import os
import sys

import bpy
import bmesh  # after bpy, which brings it
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as W1P  # noqa: E402
import world1_props as P  # noqa: E402
import world1_textures as TX  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT = "/tmp/w2draft" if DRAFT else os.path.join(SA.ROOT, "World2")
W1P.DRAFT, W1P.OUT, W1P.SIZE = DRAFT, OUT, 1024 if DRAFT else 2048
UNBAKED = W1P.LEAFY + ("Void", "SwirlGlow", "FlameA", "FlameB", "FlameC", "Shade", "Shade1", "Shade2", "Shade3")   # one plain colour each
SKINS = ("Mine", "Deep", "Core")
PER_ROW = 5


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def module(pack):
    return importlib.import_module("world2_" + pack.lower())


def build_model(pack, name, fn, seed):
    """Returns ({part: object}, weight) with the model's base at z = 0."""
    site = P.Site(seed, TX)
    fn(site)
    parts = {n: kit.to_object(n) for n, kit in site.kits.items() if len(kit.bm.faces)}
    if site.g.leaves.faces:
        parts["Leaves"] = W1P.leaves_object(site.g.leaves, "Leaves", getattr(module(pack), "FOLIAGE", "w1_foliage"))
    for e in site.extras:
        for o in e():
            parts[o.name.split(".")[0]] = o
    lo = min(v.co.z for o in parts.values() for v in o.data.vertices)
    if lo < 0:                                               # what digs into the ground ends at the ground
        for o in parts.values():
            for v in o.data.vertices:
                v.co.z = max(v.co.z, 0.0)
        lo = 0.0
    for o in parts.values():                                 # a face with no area can take the whole texture sheet
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-5], context="FACES_ONLY")
        bm.to_mesh(o.data)
        bm.free()
    for part, o in parts.items():
        o.data.transform(Matrix.Translation((0, 0, -lo)))
        o.name = o.data.name = "W2_%s__%s" % (name, part)
    return parts, site.weight


def packs_of(source):
    """{pack: names of its models}; every model of the source is in exactly one."""
    mod = module(source)
    packs = getattr(mod, "PACKS", None) or {source: list(mod.MODELS)}
    assert sorted(n for names in packs.values() for n in names) == sorted(mod.MODELS), "PACKS and MODELS differ in world2_%s" % source.lower()
    return packs


def sharpness(objs):
    """Texture pixels a stud, by model."""
    found = {}
    for o in objs:
        me, uv = o.data, o.data.uv_layers.active.data
        me.calc_loop_triangles()
        area, texels = found.get(o.name.split("__")[0], (0, 0))
        for t in me.loop_triangles:
            a, b, c = (uv[i].uv for i in t.loops)
            area += t.area
            texels += abs((b - a).cross(c - a)) / 2 * W1P.SIZE ** 2
        found[o.name.split("__")[0]] = (area, texels)
    return {n: (t / a) ** 0.5 for n, (a, t) in found.items() if a}


def build_pack(source, pack, members, only=None):
    T.clear_scene()
    mod = module(source)
    names = sorted(mod.MODELS)
    x, solids, weights, everything, total = 0.0, [], [], [], 0
    for i, name in enumerate(names):
        if name not in members or (only and name not in only):
            continue
        parts, w = build_model(source, name, mod.MODELS[name], 300 + i * 7 + sum(map(ord, source)))
        pts = [v.co for o in parts.values() for v in o.data.vertices]
        lo, hi = Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))
        x += -lo.x
        for part, o in parts.items():
            o.location.x += x
            everything.append(o)
            if part not in UNBAKED:
                solids.append(o)
                weights.append(w * (0.25 if part.startswith(("Glow", "Fire")) else 1))
        x += hi.x + W1P.GAP
        tri = {p: SA.tri_count(o) for p, o in parts.items()}
        total += sum(tri.values())
        print("W2_%-24s %5.1f x %5.1f x %5.1f  %6d tris  %s" % (name, *(hi - lo), sum(tri.values()), tri))
    os.makedirs(OUT, exist_ok=True)
    W1P.bake(solids, weights, "w2_%s" % pack.lower())
    print("PIXELS A STUD %s: %s" % (pack, ", ".join("%s %.0f" % (n[3:], v) for n, v in sorted(sharpness([o for o in solids if "__Glow" not in o.name]).items()))))
    if not DRAFT:
        assert all(v > 4 for v in sharpness(solids).values()), "blurry: one stretched piece fills the sheet"
    bpy.context.scene.name = "W2Pack_" + pack
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    path = os.path.join(OUT, "W2Pack_%s.glb" % pack)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("PACK %s: %d meshes, %d tris, %.1f MB" % (pack, len(everything), total, os.path.getsize(path) / 1e6), flush=True)
    if not only:
        check(pack, path, members)


def check(pack, path, members):
    """Reads the file back the way the game does."""
    d = open(path, "rb").read()
    js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
    first = {}
    for n in js["nodes"]:
        assert "__" in n["name"] and js["meshes"][n["mesh"]]["name"] == n["name"], n
        assert len(js["meshes"][n["mesh"]]["primitives"]) == 1, n["name"]
        first.setdefault(n["name"].split("__")[0], []).append(n.get("translation", [0, 0, 0])[0])
    order = sorted(first, key=lambda k: sum(first[k]) / len(first[k]))
    assert order == sorted(order) == sorted("W2_" + n for n in members), order
    print("CHECK %s ok: %d models, textures: %s" % (pack, len(order), [i["name"] for i in js.get("images", [])]))


GLOWS = dict(Glow=(255, 206, 134), GlowCyan=(110, 226, 240), GlowGreen=(140, 236, 150), GlowViolet=(178, 136, 246), GlowPink=(246, 150, 206),
             GlowRed=(255, 118, 70), GlowLava=(255, 118, 34), GlowIce=(190, 230, 255), GlowGold=(255, 204, 92), Fire=(255, 170, 60),
             FlameA=(255, 120, 40), FlameB=(255, 190, 80), FlameC=(255, 244, 214), Shade=(0, 0, 0), Shade1=(0, 0, 0), Shade2=(0, 0, 0), Shade3=(0, 0, 0))


def shine(o):
    """Glowing parts as the game shows them (GLOWS in World/World2)."""
    part = o.name.split("__")[-1].split(".")[0]
    if part in GLOWS:
        m = bpy.data.materials.get("shine_" + part)
        if not m:
            m = bpy.data.materials.new("shine_" + part)
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = SA.srgb(GLOWS[part])
            b.inputs["Emission Color"].default_value = SA.srgb(GLOWS[part])
            b.inputs["Emission Strength"].default_value = 1.6
        o.data.materials.clear()
        o.data.materials.append(m)
    return part in GLOWS


def sheet(pack):
    """Every model of the pack in rows, on a plain floor, with a player for scale."""
    import buildings as B
    T.clear_scene()
    SA.setup_preview_scene((1800, 1000), 24)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, "W2Pack_%s.glb" % pack))
    models = {}
    for o in list(bpy.context.scene.objects):
        if "__" in o.name:
            shine(o)
            models.setdefault(o.name.split("__")[0], []).append(o)
    size = {}
    for n, objs in models.items():
        pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        size[n] = (Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts))))
    names = sorted(models, key=lambda n: size[n][1].z)        # low ones in front
    y, widest = 0.0, 0.0
    for r in range(0, len(names), PER_ROW):
        row = names[r:r + PER_ROW]
        width = sum(size[n][1].x - size[n][0].x for n in row) + 4 * (len(row) - 1)
        depth = max(size[n][1].y - size[n][0].y for n in row)
        x = -width / 2
        for n in row:
            lo, hi = size[n]
            for o in models[n]:
                o.location.x += x - lo.x
                o.location.y += y - lo.y
            x += hi.x - lo.x + 4
        y += depth + 5
        widest = max(widest, width)
    B.figure(0, -4)
    far = max(widest * 1.25, y * 1.3, 40)
    SA.render(os.path.join(SA.PREV, "world2_%s.png" % pack.lower()), (0, -far, far * 0.55), (0, y * 0.45, 3), 38)


def main():
    if arg("--sheet"):
        for pack in arg("--sheet").split(","):
            sheet(pack)
        return
    only = arg("--models")
    for pack in (arg("--only") or "Mine,Zone1").split(","):
        if hasattr(module(pack), "textures"):
            module(pack).textures()
        for name, members in packs_of(pack).items():
            if (not only or set(members) & set(only.split(","))) and (not arg("--pack") or name in arg("--pack").split(",")):
                build_pack(pack, name, members, only and only.split(","))


if __name__ == "__main__":
    main()
