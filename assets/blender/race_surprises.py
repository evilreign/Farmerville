"""The surprises on the rooster race's courses, as one pack to import: W1Pack_RaceSurprises. All looks share them.

    python assets/blender/race_surprises.py              # pack, textures, pictures
    python assets/blender/race_surprises.py --draft      # quick low-quality run into /tmp/w1draft
Options: --no-preview, --no-build, --only tornado,stampede,planks (pictures)

    Tornado       a dusty whirl, 16 high and as wide as one lane at its foot. Its parts Ring1 to Ring7, from the ground
                  up, and Debris turn round its middle at speeds of their own (client).
    PlankA, B     the two halves of a bridge's board that snaps, broken edge at +X and -X; the crack is at x = 0
    Splinters     what flies off as it does
    SignStampede, SignTornado    stand beside the track, ahead of what they warn of, facing the runner
The bulls of the stampede are the game's own (Cow_Bull). The pack rules are those of world1_packs.py.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import race_courses as RC  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as WP  # noqa: E402
import world1_props as P  # noqa: E402

V, TAU, sol = B.V, math.tau, P.sol
PACK = "RaceSurprises"
RINGS = 7
B.PAINTS.update({
    "s_dust1": sol((176, 142, 104), (214, 184, 142), 1.2), "s_dust2": sol((196, 166, 128), (232, 208, 170), 1.2),
    "s_dust3": sol((214, 192, 160), (246, 230, 202), 1.2), "s_streak": sol((240, 226, 200), (255, 250, 236), 0.9),
    "s_board": ("planks", dict(c0=(158, 114, 76), c1=(202, 156, 108), w=1.1, mode="h", gap=(98, 66, 44))),
    "s_raw": sol((226, 188, 132), (250, 222, 172), 1.6), "s_warn": sol((246, 184, 44), (255, 214, 92), 0.7),
    "s_ink": sol((44, 34, 32), (62, 50, 46), 0.8), "s_straw": sol((214, 172, 82), (246, 214, 128), 1.6),
    "s_hat": sol((150, 98, 58), (192, 138, 88), 1.2),
})


def radius(z):
    """Of the whirl at a height: a narrow foot that opens like a trumpet."""
    return 0.85 + 0.1 * z + 0.017 * z * z


def middle(z):
    """It bends as it goes up, so that it wriggles when the rings turn."""
    return V(0.55 * math.sin(z * 0.42) * min(1, z / 3), 0.4 * math.sin(z * 0.31 + 1) * min(1, z / 3), 0)


def tornado(s):
    step = 14.5 / RINGS
    for n in range(RINGS):
        k = s.part("Ring%d" % (n + 1))
        z0, key = n * step, ("s_dust1", "s_dust2", "s_dust3")[min(2, n * 3 // RINGS)]
        lean = V(math.cos(n * 2.1), math.sin(n * 2.1), 0) * 0.12
        # A skirt of dust: tight below, and at the top it flares out over the foot of the next one and curls in.
        rings = []
        for t, bulge in ((-0.1, 0.7), (0.1, 0.84), (0.4, 0.98), (0.75, 1.12), (0.98, 1.24), (1.1, 1.24), (1.16, 1.12), (1.06, 0.9)):
            z = max(0.0, z0 + t * step)
            r, c = radius(z) * bulge, middle(z)
            rings.append([p + V(0, 0, p.dot(lean)) for p in RC.ring(28, r, z, 0.025, n * 1.7 + t * 2.6, (c.x, c.y))])
        k.loft(rings, key)
        # Long flat streaks wind up round it, which is what shows that it turns.
        for j in range(4):
            a0, pts, rads = TAU * j / 4 + n * 0.8, [], []
            for i in range(14):
                u = i / 13
                t = 0.02 + 0.98 * u
                z = z0 + t * step
                a = a0 + u * 2.7
                r = radius(z) * (0.8 + 0.44 * t) + 0.03
                p = middle(z) + V(math.cos(a) * r, math.sin(a) * r, z)
                pts.append(p + V(0, 0, p.dot(lean)))
                rads.append((0.03 + 0.13 * math.sin(math.pi * u)) * (0.8 + 0.14 * n))
            k.tube(pts, rads, "s_streak", 6)
    # Dust that rolls outwards round its foot.
    k = s.part("Ring1")
    for r, z, t, waves in ((1.3, 0.3, 0.46, 5), (1.95, 0.14, 0.34, 7)):
        turn = [TAU * i / 36 for i in range(36)]
        k.tube([V(math.cos(a) * r * (1 + 0.07 * math.sin(a * waves)), math.sin(a) * r * (1 + 0.07 * math.sin(a * waves)), z) for a in turn],
               [t * (1 + 0.3 * math.sin(a * waves + 1)) for a in turn], "s_dust2", 8, closed=True)
    # What it has picked up.
    k, rng = s.part("Debris"), random.Random(4)

    def frame(a, z, tilt, out=1.0):
        r = radius(z) * 1.2 + out
        return Matrix.Translation(middle(z) + V(math.cos(a) * r, math.sin(a) * r, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    k.box((0.26, 2.7, 0.66), key="s_board", bevel=0.05, M=frame(-0.9, 5.2, 0.5))
    k.box((0.24, 2.2, 0.6), key="s_board", bevel=0.05, M=frame(3.5, 8.6, -0.7))
    k.box((0.24, 1.9, 0.55), key="planks_red", bevel=0.05, M=frame(-1.9, 11.6, 0.9))
    k.box((1.5, 1.9, 1.1), key="s_straw", bevel=0.16, M=frame(4.2, 6.2, 0.4, 1.3))
    k.lathe([(0, 0), (1.05, -0.03), (1.12, 0.12), (0.62, 0.1), (0.56, 0.72), (0.34, 0.84), (0, 0.74)], 16, "s_hat", M=frame(-0.35, 8.2, 0.5, 1.2))
    for i in range(14):                                     # leaves and straw
        k.box((0.08, rng.uniform(0.6, 0.95), 0.3), key="r_leaf" if i % 2 else "s_straw", bevel=0.02, M=frame(i * 2.4, 1.8 + i * 0.95, i * 1.3, 0.7 + 0.3 * (i % 3)))
    s.weight = 1.0


JAG = (0.34, -0.22, 0.46, -0.4, 0.2, -0.12, 0.42, -0.3, 0.26)


def half(s, way):
    """7.5 studs of a board 1.5 wide, that ends in teeth of raw wood at x = 0."""
    k = s.k
    n = len(JAG) - 1
    edge = [(JAG[i], -0.75 + 1.5 * i / n) for i in range(n + 1)]
    if way < 0:                                             # the board runs to the left of the crack
        prof = [(-7.5, -0.75)] + edge + [(-7.5, 0.75)]
    else:
        prof = [(7.5, 0.75)] + [(x + 0.05, y) for x, y in reversed(edge)] + [(7.5, -0.75)]
    k.loft([[V(x, y, z) for x, y in prof] for z in (0.0, 0.42)], "s_board", bevel=0.03)
    for i, (x, y) in enumerate(edge[1:-1]):                 # long splinters in the break
        RC.cone(k, (x + way * 0.35, y, 0.14 + 0.1 * (i % 3)), (-way, 0.12 * ((i % 3) - 1), 0.16), 0.75 + 0.3 * (i % 2), 0.1, "s_raw", 5)
    k.cyl(0.13, 0.08, (way * 6.7, 0.3, 0.4), "s_ink", sides=8)
    k.cyl(0.13, 0.08, (way * 6.7, -0.3, 0.4), "s_ink", sides=8)
    s.weight = 1.3


def planka(s):
    half(s, -1)


def plankb(s):
    half(s, 1)


def splinters(s):
    rng = random.Random(9)
    for i in range(11):
        at = (rng.uniform(-1.7, 1.7), rng.uniform(-0.9, 0.9), 0.3 + rng.uniform(0, 1.5))
        d = (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.1, 1))
        RC.cone(s.k, at, d, rng.uniform(0.6, 1.2), rng.uniform(0.08, 0.15), "s_raw" if i % 3 else "s_board", 4)
    s.weight = 1.2


def post(s):
    """A yellow diamond on a crooked post. Returns the frame of its face: x right, y up, z out of it."""
    k = s.k
    k.box((0.5, 0.5, 4.1), (0, 0.1, 2.05), "r_plank", 0.08)
    M = Matrix.Translation((0, -0.3, 4.9)) @ Matrix.Rotation(math.radians(4), 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X")
    turn = Matrix.Rotation(math.pi / 4, 4, "Z")
    k.box((3.5, 3.5, 0.24), key="s_ink", bevel=0.1, M=M @ turn)
    k.box((3.12, 3.12, 0.24), key="s_warn", bevel=0.08, M=M @ Matrix.Translation((0, 0, 0.09)) @ turn)
    return M @ Matrix.Translation((0, 0, 0.2))


def plate(k, M, pts, key="s_ink", t=0.14):
    k.loft([[M @ V(x, y, z) for x, y in pts] for z in (0.0, t)], key)


def signstampede(s):
    M, k = post(s), s.k
    plate(k, M, [(-0.4, -1.05), (0.4, -1.05), (0.52, -0.6), (0.42, -0.1), (0.62, 0.42), (0.3, 0.66), (-0.3, 0.66), (-0.62, 0.42), (-0.42, -0.1), (-0.52, -0.6)])
    for w in (-1, 1):                                       # horns and ears
        k.tube([M @ V(w * x, y, 0.08) for x, y in ((0.4, 0.5), (0.85, 0.52), (1.18, 0.78), (1.2, 1.2))], [0.2, 0.19, 0.14, 0.03], "s_ink", 8)
        e = [(w * 0.55, 0.36), (w * 1.05, 0.22), (w * 0.9, -0.02), (w * 0.52, 0.12)]
        plate(k, M, e if w > 0 else e[::-1])
        k.lathe([(0.12, 0), (0.12, 0.05)], 8, "s_warn", M=M @ Matrix.Translation((w * 0.25, 0.2, 0.13)))
        k.lathe([(0.09, 0), (0.09, 0.05)], 8, "s_warn", M=M @ Matrix.Translation((w * 0.2, -0.76, 0.13)))
    s.weight = 1.3


def signtornado(s):
    M, k = post(s), s.k
    for i, (x, y, w) in enumerate(((0.0, 1.02, 0.98), (0.1, 0.58, 0.82), (-0.02, 0.16, 0.62), (0.14, -0.24, 0.45), (0.04, -0.62, 0.3), (0.16, -0.98, 0.16))):
        k.tube([M @ V(x + math.cos(TAU * j / 14) * w, y + math.sin(TAU * j / 14) * w * 0.17, 0.08) for j in range(14)], 0.11, "s_ink", 6, closed=True)
    s.weight = 1.3


PIECES = {"Race_Surprise_PlankA": planka, "Race_Surprise_PlankB": plankb, "Race_Surprise_SignStampede": signstampede,
          "Race_Surprise_SignTornado": signtornado, "Race_Surprise_Splinters": splinters, "Race_Surprise_Tornado": tornado}
WP.PROPS[PACK] = PIECES


def build_model(pack, name):
    site = P.Site(700 + list(PIECES).index(name[3:]) * 7)
    PIECES[name[3:]](site)
    out = {n: kit.to_object(n) for n, kit in site.kits.items() if len(kit.bm.faces)}
    if "Tornado" in name or "Sign" in name:
        for o in out.values():
            for v in o.data.vertices:
                v.co.z = max(v.co.z, 0.0)
    for part, o in out.items():
        o.name = o.data.name = "%s__%s" % (name, part)
    return out, site.weight


WP.build_model = build_model


# ---------------------------------------------------------------------------------------------------------------------
# Pictures: each surprise as the racer meets it, on the farm's course
# ---------------------------------------------------------------------------------------------------------------------
def load(path, pick=lambda n: True):
    """{model: [(object, matrix)]}, hidden, each on its own origin."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    out = {}
    for o in [o for o in bpy.data.objects if o not in before]:
        o.hide_render = True
        if o.type == "MESH" and "__" in o.name and pick(o.name):
            out.setdefault(o.name.split("__")[0], []).append((o, o.matrix_world.copy()))
    return out


def put(models, name, M):
    parts = models[name]
    x = parts[0][1].translation.x if not name.endswith("Tornado") else min(m.translation.x for _, m in parts)
    for o, m in parts:
        c = bpy.data.objects.new(o.name + "_c", o.data)
        bpy.context.scene.collection.objects.link(c)
        c.matrix_world = M @ Matrix.Translation((-x, 0, 0)) @ m


def at(x, y, z=0.0, yaw=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")


def bull(M, frame):
    """The game's own bull, in its running clip."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SA.ROOT, "Animals", "Cow_Bull.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers) and not o.parent:
            o.hide_render = True                            # the importer's bone shape
    for o in new:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
        if o.type == "ARMATURE":                            # this moment of the clip, and then it stays so
            o.animation_data_create()
            o.animation_data.action = next(a for a in reversed(bpy.data.actions) if a.name.split(".")[0] == "Flee")
            if hasattr(o.animation_data, "action_slot") and o.animation_data.action.slots:
                o.animation_data.action_slot = o.animation_data.action.slots[0]
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            held = {b.name: b.matrix_basis.copy() for b in o.pose.bones}
            o.animation_data_clear()
            for b in o.pose.bones:
                b.matrix_basis = held[b.name]
    return new


def person(x, y):
    """Somebody for scale, 5 studs tall and seen from behind: one of the market's own people."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SA.ROOT, "NPCs", "NPC_Builder.glb"))
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.parent is None:
            o.matrix_world = at(x, y, 0, math.pi) @ o.matrix_world


def dust(x, y, r, seed):
    rng = random.Random(seed)
    m = bpy.data.materials.get("dust") or RC.flat("dust", (226, 200, 160))
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Alpha"].default_value = 0.4
    for _ in range(7):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r * rng.uniform(0.4, 0.8), location=(x + rng.uniform(-r, r) * 1.3, y + rng.uniform(-r, r) * 0.7, rng.uniform(0.2, r * 0.8)))
        o = bpy.context.object
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(m)
        o.visible_shadow = False


def stage(res=(1600, 900)):
    T.clear_scene()
    here = load(os.path.join(WP.OUT, "W1Pack_%s.glb" % PACK))
    farm = load(os.path.join(SA.ROOT, "World1", "W1Pack_Training.glb"))
    SA.setup_preview_scene(res, 12 if WP.DRAFT else 40)
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and max(o.dimensions) > 300:
            o.data.materials.clear()
            o.data.materials.append(RC.flat("grass", (112, 160, 72)))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 40, 0.02))
    t = bpy.context.object
    t.scale = (19, 170, 0.06)
    t.data.materials.append(RC.flat("track", (178, 136, 96)))
    for i in range(14):
        for x in (-10.5, 10.5):
            put(farm, "W1_Train_Rail", at(x, -20 + i * 8, 0, math.pi / 2))
    return here, farm


def out(name):
    return os.path.join("/tmp/w1draft" if WP.DRAFT else SA.PREV, "race_surprise_%s.png" % name)


def preview():
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ("tornado", "stampede", "planks")
    for name in only:
        globals()["show_" + name](*stage())


def show_tornado(here, farm):  # on the way, its sign before it
    put(here, "W1_Race_Surprise_Tornado", at(4, 16))
    put(here, "W1_Race_Surprise_SignTornado", at(-12.8, 4, 0, -0.25))
    put(farm, "W1_Train_Hurdle", at(-5, 34))
    person(-4, -2)
    SA.render(out("tornado"), (-1, -27, 10.5), (0, 8, 6.2), 30)


def show_stampede(here, farm):  # the bulls run across
    put(here, "W1_Race_Surprise_SignStampede", at(12.8, 4, 0, 0.25))
    for i, (x, y) in enumerate(((-9.5, 13), (-3.5, 17), (2.5, 12.5), (-15.5, 17.5))):
        bull(at(x, y, 0, math.pi / 2), 2 + i * 3)
        dust(x + 4.5, y, 1.4, i)
    person(5, -4)
    SA.render(out("stampede"), (0, -25, 9.5), (0, 8, 2.8), 30)


def show_planks(here, farm):  # a board that has snapped behind the runner
    boards = [RC.flat("board%d" % i, c) for i, c in enumerate(((172, 126, 84), (186, 140, 96), (160, 116, 78)))]
    for i in range(26):
        if i in (9, 10):
            continue
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -10 + i * 1.6, 3.2))
        o = bpy.context.object
        o.scale = (19, 1.5, 0.42)
        o.data.materials.append(boards[i % 3])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 5.2, 0.4))
    o = bpy.context.object
    o.scale = (19, 3.2, 0.3)
    o.data.materials.append(RC.flat("deep", (60, 46, 40)))
    put(here, "W1_Race_Surprise_PlankA", at(-0.4, 4.5, 2.9) @ Matrix.Rotation(math.radians(20), 4, "Y"))
    put(here, "W1_Race_Surprise_PlankB", at(0.4, 4.5, 2.9) @ Matrix.Rotation(math.radians(-20), 4, "Y"))
    put(here, "W1_Race_Surprise_PlankA", at(-0.4, 6.1, 3.3) @ Matrix.Rotation(math.radians(8), 4, "Y"))
    put(here, "W1_Race_Surprise_PlankB", at(0.4, 6.1, 2.6) @ Matrix.Rotation(math.radians(-27), 4, "Y"))
    put(here, "W1_Race_Surprise_Splinters", at(0, 5.2, 3.6))
    SA.render(out("planks"), (0, -9, 12.5), (0, 6, 2.6), 30)


def main():
    if "--no-build" not in sys.argv:
        WP.build_pack(PACK)
        WP.check(PACK)
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
