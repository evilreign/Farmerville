"""Builds World 1's scenery and exports it as packs to import: assets/World1/W1Pack_*.glb.

Six packs for the meadow (Trees, Zone1..Zone4, Rocks), five for the jungle (JungleTrees, Jungle4..Jungle6, JungleRocks)
and seven for the savannah (SavannahTrees, Savannah7..Savannah9, SavannahRocks, SavannahMine, SavannahPool).

    python assets/blender/world1_packs.py                      # textures, all packs, check
    python assets/blender/world1_packs.py --only Zone1,Rocks   # some of them
    python assets/blender/world1_packs.py --previews trees,zone1   # pictures of finished packs (or: all)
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
import world1_jungle_props as JP  # noqa: E402
import world1_jungle_textures as JTX  # noqa: E402
import world1_jungle_trees as JWT  # noqa: E402
import world1_mine as MP  # noqa: E402
import world1_props as P  # noqa: E402
import world1_savannah_props as SP  # noqa: E402
import world1_savannah_textures as STX  # noqa: E402
import world1_savannah_trees as SWT  # noqa: E402
import world1_spring_pool as PP  # noqa: E402
import world1_textures as TX  # noqa: E402
import world1_trees as WT  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT = "/tmp/w1draft" if DRAFT else os.path.join(SA.ROOT, "World1")
SIZE = 1024 if DRAFT else 2048
UV_GAP, UV_BLEED = 2.0, 4                                          # texels between the pieces on the texture, and how far each piece's colour runs over its edge
GAP = 14.0
LEAFY = ("Leaves", "Petals")
NEON = ("Lamp1", "Lamp2", "Lamp3", "Lamp4", "Lamp5", "Bulbs")       # one colour that the game makes shine: they take no room on the texture
PLANTS = {"Trees": WT.PLANTS, "JungleTrees": JWT.PLANTS, "SavannahTrees": SWT.PLANTS}
PROPS = {**P.ZONES, **JP.ZONES, **SP.ZONES, **MP.ZONES, **PP.ZONES}


def sheets(pack):
    """The names of a pack's shared foliage, flower and bark sheets start with this."""
    return "w1_jungle_" if pack.startswith("Jungle") else "w1_savannah_" if pack.startswith("Savannah") else "w1_"


def sheet(name, alpha):
    return bpy.data.materials.get(name) or SA.tex_material(name, SA.tex(name + ".png"), alpha=alpha, rough=0.9)


def neon():
    m = bpy.data.materials.get("neon")
    if not m:
        m = bpy.data.materials.new("neon")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 0.52, 0.12, 1.0)
    return m


def leaves_object(mb, part, tex):
    return mb.to_object(part, sheet(tex, True), foliage=True)


def build_model(pack, name):
    """Returns ({part: object}, weight, pivots) with the model's base at z = 0."""
    look = sheets(pack)
    if pack in PLANTS:
        parts = {}
        for part, mb in PLANTS[pack][name]().items():
            parts[part] = mb.to_object(part, sheet(look + "bark", False)) if part == "Trunk" else leaves_object(mb, part, look + ("flowers" if part == "Petals" else "foliage"))
        site = None
    else:
        fns = PROPS[pack]
        site = P.Site(100 + list(fns).index(name[3:]) * 7 + len(pack) * 31, JTX if pack in JP.ZONES else STX if pack.startswith("Savannah") else TX)
        fns[name[3:]](site)
        parts = {n: kit.to_object(n) for n, kit in site.kits.items()}
        if site.g.leaves.faces:
            site.g.leaves.clamp_ground(0.02)
            parts["Leaves"] = leaves_object(site.g.leaves, "Leaves", look + "foliage")
        for e in site.extras:
            for o in e():
                parts[o.name.split(".")[0]] = o
    if site and not getattr(site, "below", False):          # things that dig into the ground end at the ground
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


def bake(objs, weights, out_name, unwrapped=None):
    """One shared texture for every solid in the pack. unwrapped(objs) may change the objects once they have their places on the
    texture (copies then share the place of what they copy) and returns the ones to bake."""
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
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", shape_method="AABB", margin_method="FRACTION", margin=UV_GAP / SIZE)
    bpy.ops.object.mode_set(mode="OBJECT")
    if unwrapped:
        objs = unwrapped(objs)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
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
    sc.render.bake.margin = UV_BLEED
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
    return sorted(PLANTS[pack]) if pack in PLANTS else sorted("W1_" + n for n in PROPS[pack])


def build_pack(pack, only=None):
    T.clear_scene()
    if pack == "Rocks":
        P.void_textures_b()
    if pack == "JungleRocks":
        JP.void_textures()
    if pack == "SavannahRocks":
        SP.void_textures()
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
            if part in NEON:
                o.data.materials.clear()
                o.data.materials.append(neon())
            elif pack not in PLANTS and part not in LEAFY + ("Void", "SwirlGlow"):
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


# name: (pack, rows of models from front to back [(y, gap, [models])], camera distance, camera height, look-at height, lens, size)
SCENES = {
    "trees": ("Trees", [(0, 5, "Tree_Apple Tree_Clover_A Tree_Willow Tree_Fern Tree_Twisted Tree_Windswept Tree_Sapling"),
                        (34, 9, "Tree_Clover_B Tree_Alder Tree_Ancient Tree_Cypress Tree_Pine_A Tree_Pine_B")], 170, 30, 17, 36, (1800, 800)),
    "plants": ("Trees", [(0, 1.6, "Flowers_CloverBloom Flowers_Marigold Flowers_Windflower Flowers_Heather CloverPatch"),
                         (7, 1.6, "Flowers_Sunflower Flowers_Iris Flowers_Foxglove Flowers_Thistle Reeds TallGrass"),
                         (15, 2.2, "Bush_Clover Bush_Fern Bush_Ivy Bush_Juniper")], 34, 13, 1.2, 36, (1700, 800)),
    "zone1": ("Zone1", [(0, 3, "PumpkinPatch Signpost Scarecrow Stile Beehives"), (18, 6, "RoundBales HayRick Windpump StoneWall")], 74, 17, 12.5, 36, (1700, 900)),
    "zone2": ("Zone2", [(0, 5, "Rowboat SteppingStones MossyLog"), (22, 6, "Footbridge Pond Jetty WillowArch")], 66, 25, 2.0, 32, (1700, 820)),
    "zone3": ("Zone3", [(0, 6, "ColumnFallen Urn StoneWell RuinSteps"), (24, 6, "Column RuinArch StandingStones")], 74, 18, 9.0, 36, (1700, 860)),
    "zone4": ("Zone4", [(0, 6, "Cairn BigBoulders BalancedRock WindPennants Snag"), (30, 12, "Watchtower WaterfallCliff")], 88, 20, 13.0, 36, (1700, 920)),
    "rocks": ("Rocks", [(0, 8, "RockCluster_A RockCluster_B"), (24, 6, "Cliff_D CaveMouth_B Cliff_F Cliff_E")], 175, 30, 12.0, 34, (1800, 720)),
    "jungle_trees": ("JungleTrees", [(0, 3, "Tree_JungleSapling Tree_Banana Tree_Palm_B Tree_Flame Tree_BambooShort Tree_Mangrove Tree_Palm_A"),
                                     (36, 7, "Tree_Rubber Tree_Bamboo Tree_Kapok Tree_Strangler Tree_Umbrella")], 170, 30, 17, 36, (1800, 860)),
    "jungle_plants": ("JungleTrees", [(0, 1.5, "FernPatch Flowers_GiantBloom Flowers_PitcherPlant Flowers_Orchid Bush_Bromeliad"),
                                      (7.5, 1.5, "Flowers_Hibiscus Flowers_Ginger Flowers_BirdOfParadise Flowers_Torch Flowers_Heliconia JungleGrass"),
                                      (17, 1.8, "Bush_BigLeaf Bush_Croton Bush_Monstera Bush_JungleFern")], 34, 14, 1.4, 34, (1700, 860)),
    "jungle4": ("Jungle4", [(0, 4, "BambooFence TikiTorch BananaPile SupplyCrates"), (20, 5, "VineLog StiltHut ExplorerTent Hammock")], 72, 20, 9.0, 34, (1700, 860)),
    "jungle5": ("Jungle5", [(0, 4, "DugoutCanoe BambooPipe BambooRaft MangroveRoots"), (18, 7, "RopeBridge VineArch"), (44, 6, "Lagoon JungleFalls")], 84, 31, 9.0, 34, (1700, 900)),
    "jungle6": ("Jungle6", [(0, 5, "TempleRubble StoneIdol Brazier SnakeStatue TempleWall"), (26, 5, "StoneHead TempleArch TempleColumn"), (74, 5, "JungleTemple")], 90, 30, 15.0, 34, (1700, 960)),
    "jungle_rocks": ("JungleRocks", [(0, 60, "JungleRock_A JungleRock_B"), (26, 6, "JungleCliff_A CaveMouth_C CaveMouth_D JungleCliff_B JungleCliff_C")], 235, 40, 13.0, 34, (1900, 720)),
    "jungle_gate": ("JungleRocks", [(0, 5, "JungleGate")], 84, 14, 11.0, 34, (1700, 640)),
    "savannah_trees": ("SavannahTrees", [(0, 4, "Tree_SavannahSapling Tree_DoumPalm Tree_BaobabYoung Tree_Quiver Tree_Candelabra Tree_DeadThorn"),
                                         (38, 6, "Tree_Marula Tree_Acacia_A Tree_Baobab Tree_Acacia_B Tree_Acacia_Red Tree_Fever")], 170, 30, 15, 36, (1800, 860)),
    "savannah_plants": ("SavannahTrees", [(0, 1.5, "DryPatch Flowers_Everlasting Flowers_SunDaisy Flowers_DesertRose Flowers_Crinum"),
                                          (7.5, 1.5, "Flowers_LionsEar Flowers_Agapanthus Flowers_FireLily Flowers_Protea OliveGrass RedGrass"),
                                          (17, 1.8, "Bush_Thorn Bush_Golden Bush_Aloe Bush_Spear GoldenGrass Papyrus")], 38, 15, 1.6, 34, (1700, 860)),
    "savannah7": ("Savannah7", [(0, 4, "Gourds KraalFence Drums HornPost AcaciaLog"), (20, 6, "TermiteMound RoundHut SafariTower GrainStore TermiteTowers")], 74, 20, 10.5, 34, (1700, 900)),
    "savannah8": ("Savannah8", [(0, 4, "DriftBranch SafariTrunks Campfire Boardwalk"), (20, 6, "SafariTruck BaobabArch SafariTent"), (52, 6, "WateringHole SavannahFalls")], 92, 34, 9.0, 34, (1700, 900)),
    "savannah_pool": ("SavannahPool", [(0, 5, "SpringPool")], 56, 25, 7.5, 34, (1600, 940)),
    "savannah9": ("Savannah9", [(0, 4, "RedRubble FireBowl LionStatue RockPainting BoneRibs"), (24, 5, "SunTotem BalancedRed RockArch RedSpire"), (74, 5, "LionRock")], 90, 30, 14.0, 34, (1700, 960)),
    "savannah_rocks": ("SavannahRocks", [(0, 30, "SavannahRock_A SavannahRock_B RedRock"), (24, 6, "SavannahCliff_A CaveMouth_E SavannahCliff_B SavannahCliff_C"), (64, 6, "RedCliff_A CaveMouth_F RedCliff_B RedCliff_C")], 215, 58, 10.0, 34, (1900, 860)),
    "savannah_gate": ("SavannahRocks", [(0, 5, "SavannahGate")], 84, 14, 11.0, 34, (1700, 640)),
}


def preview(kind):
    pack, rows, dist, height, aim, lens, res = SCENES[kind]
    T.clear_scene()
    SA.setup_preview_scene(res, 24)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, "W1Pack_%s.glb" % pack))
    models = {}
    for o in list(bpy.context.scene.objects):
        if "__" in o.name:
            models.setdefault(o.name.split("__")[0][3:], []).append(o)
    for y, gap, names in rows:
        names = names.split()
        spans = {}
        for n in names:
            xs = [(o.matrix_world @ v.co).x for o in models[n] for v in o.data.vertices]
            spans[n] = (min(xs), max(xs))
        x = -(sum(b - a for a, b in spans.values()) + gap * (len(names) - 1)) / 2
        for n in names:
            for o in models.pop(n):
                o.location.x += x - spans[n][0]
                o.location.y += y
                if o.name.endswith(("__Petals", "__SwirlGlow")) or (n.split("_")[0] in ("Bush", "Reeds", "TallGrass", "CloverPatch", "FernPatch", "JungleGrass", "GoldenGrass", "OliveGrass", "RedGrass", "DryPatch", "Papyrus")):
                    o.visible_shadow = False              # as in the game
            x += spans[n][1] - spans[n][0] + gap
    for left in models.values():
        for o in left:
            bpy.data.objects.remove(o)
    B.figure(0, rows[0][0] - (3.5 if kind.endswith("plants") else 7))        # a player, for scale
    SA.render(os.path.join(SA.PREV, "world1_scenery_%s.png" % kind), (0, rows[0][0] - dist, height), (0, rows[-1][0] * 0.5, aim), lens)


def main():
    args = sys.argv[1:]
    packs = list(PLANTS) + list(PROPS)
    if "--only" in args:
        packs = args[args.index("--only") + 1].split(",")
    if "--previews" in args:
        kinds = args[args.index("--previews") + 1]
        for kind in SCENES if kinds == "all" else kinds.split(","):
            preview(kind)
        return
    if "--no-textures" not in args:
        TX.make_all()
        JTX.make_all()
        STX.make_all()
    for pack in packs:
        build_pack(pack)
        check(pack)


if __name__ == "__main__":
    main()
