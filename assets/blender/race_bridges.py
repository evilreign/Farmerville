"""The bridges (one for each farm) on which a racer crosses the village's dirt paths, as one pack to import: W1Pack_RaceBridges.

    python assets/blender/race_bridges.py              # pack, textures, pictures
    python assets/blender/race_bridges.py --draft      # quick low-quality run into /tmp/w1draft
    python assets/blender/race_bridges.py --bend       # after a path or farm has moved: the same bridges at the new crossings
--bend keeps the textures and every piece's place on them, so only W1Pack_RaceBridges has to be imported again, and not the
packs with the looks. It takes the crossings from tools/farm_paths.py, and the bridge that is in the pack now from the first
line of Bridges.LIST. So run it once, before the lines it prints go into Bridges.luau.
Options: --no-preview, --no-build, --only Ice,Lava (with --draft: only the textures of those)

There is one model and a texture for each look of the course (its materials: race_bridge_looks.py). The pack carries the
farm's; the others travel in the packs of race_bridge_looks.py, and the game puts them on. Blender doesn't lay out the
texture the same way twice, so all of them are made in one go, and after it race_bridge_looks.py has to be run too.

One bridge is made straight and flat-footed, unwrapped and baked. Copies of it, one for each path, are then turned at the opening to run
along their path, and bent to the course: they share one place on the texture. The way of the course is read from
src/shared/Training/LongCourse.luau, the bridges from Bridges.luau beside it and the paths from
src/shared/Config/PathNetwork.luau. At the end it prints the x and z that Bridges.luau needs.

A bridge has a deck of boards on beams, two ramps with stone sides, and a pier at each corner of the opening with room for
something on top (race_bridge_looks.py). The course's own fence runs over it. A quarter of it and eight of its boards have
their own place on the texture and the rest shares it. The pack rules are those of world1_packs.py.
"""
import math
import os
import re
import sys

import bpy
import bmesh  # after bpy, which brings it
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import race_bridge_looks as LOOKS  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as WP  # noqa: E402
import world1_props as P  # noqa: E402

SRC = os.path.join(HERE, "..", "..", "src", "shared")
PACK = "RaceBridges"


def read(path):
    return open(os.path.join(SRC, path)).read()


# ---------------------------------------------------------------------------------------------------------------------
# The course, as in LongCourse.luau, and the paths. World x and z.
# ---------------------------------------------------------------------------------------------------------------------
BRIDGES = read("Training/Bridges.luau")
TOP, FLAT, REACH = (float(re.search(r"Bridges\.%s = ([\d.]+)" % n, BRIDGES)[1]) for n in ("TOP", "FLAT", "REACH"))
SPOTS = [float(s) for s in re.findall(r"\{ s = ([\d.]+), model", BRIDGES)]
EXPORTED = SPOTS[0], float(re.search(r"slant = (-?[\d.]+)", BRIDGES)[1])   # the first bridge in the pack
COURSE = read("Training/LongCourse.luau")
RADII = [float(v) for v in re.findall(r"[\d.]+", re.search(r"RADII = \{(.*?)\}", COURSE, re.S)[1])]
START = math.radians(float(re.search(r"START = math\.rad\((\d+)\)", COURSE)[1]))
LAY = float(re.search(r"LongCourse\.HEIGHT = ([\d.]+)", COURSE)[1])
LAYOUT = read("Config/TrainingLayout.luau")
STRAIGHT, TURN = (float(re.search(r"TrainingLayout\.%s = ([\d.]+)" % n, LAYOUT)[1]) for n in ("STRAIGHT", "TURN_RADIUS"))
LAPS = int(re.search(r"RoosterRace\.LAPS = (\d+)", read("Training/RoosterRace.luau"))[1])
LOOP = 2 * LAPS * (2 * STRAIGHT + 2 * math.pi * TURN)
PATHS = [[(float(a), float(b)) for a, b in re.findall(r"v\((-?[\d.]+), (-?[\d.]+)\)", line)]
         for line in read("Config/PathNetwork.luau").splitlines() if "points" in line]


def course():
    n, step = len(RADII), math.tau / len(RADII)
    bend = [0.0] * n
    for _ in range(40):
        for i in range(n):
            bend[i] = (6 * (RADII[i - 1] - 2 * RADII[i] + RADII[(i + 1) % n]) / step ** 2 - bend[i - 1] - bend[(i + 1) % n]) / 4

    def radius(a):
        at = a / step % n
        i, b = int(at) % n, at % 1
        j, c = (i + 1) % n, 1 - b
        return c * RADII[i] + b * RADII[j] + ((c ** 3 - c) * bend[i] + (b ** 3 - b) * bend[j]) * step ** 2 / 6

    fine = 7280
    pts = [(math.sin(a) * radius(a), math.cos(a) * radius(a)) for a in (START - i / fine * math.tau for i in range(fine + 1))]
    s = [0.0]
    for p, q in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(p, q))
    fit = LOOP / s[-1]
    return [(x * fit, z * fit) for x, z in pts], [v * fit for v in s]


POINTS, GONE = course()


def at(s):
    """(x, z), and the direction you run, at s."""
    s %= LOOP
    lo, hi = 0, len(GONE) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if GONE[mid] <= s else (lo, mid)
    t = (s - GONE[lo]) / (GONE[hi] - GONE[lo])
    p, q = POINTS[lo], POINTS[hi]
    o, r = POINTS[(lo - 6) % (len(POINTS) - 1)], POINTS[(hi + 6) % (len(POINTS) - 1)]
    d = (r[0] - o[0], r[1] - o[1])
    L = math.hypot(*d)
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t), (d[0] / L, d[1] / L)


def slant(s):
    """How many studs further along the course the path is for each stud to the runner's right."""
    (x, z), (dx, dz) = at(s)
    best = None
    for path in PATHS:
        a, b = path[0], path[1]                                  # the path goes on to the farm's gate
        L = math.dist(a, b)
        for p, q in zip([(a[0] + (a[0] - b[0]) / L * 40, a[1] + (a[1] - b[1]) / L * 40)] + path, path):
            for i in range(24):
                t = i / 24
                d = math.dist((x, z), (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                if best is None or d < best[0]:
                    best = (d, q[0] - p[0], q[1] - p[1])
    d, px, pz = best
    assert d < 1.5, "no path at %.1f" % s
    return (px * dx + pz * dz) / (px * -dz + pz * dx)            # the runner's right is (-dz, dx)


# ---------------------------------------------------------------------------------------------------------------------
# One bridge: x to the runner's left, y against the way they run, z up. The middle is at 0.
# ---------------------------------------------------------------------------------------------------------------------
V = B.V
OPEN = 8.4                                                       # from the middle of the path to the stone
SIDE = 11.25                                                     # half the width of the deck
BOARD, BEAM = 0.34, 0.5


def rise(y):
    t = min(1.0, max(0.0, (REACH - abs(y)) / (REACH - FLAT)))
    return TOP * t * t * (3 - 2 * t)


def deck(y):
    """The top of the boards: a hair above the track it takes over from."""
    return LAY + 0.06 + rise(y)


COUNT = 48                                                       # boards
OWN = 8                                                          # of them with a place of their own on the texture
SLOTS = ("a", "b", "c", "beam", "trim", "stone", "block", "rock")
SKIN = 512 if WP.DRAFT else 1024
B.PAINTS.update({"rb_" + slot: P.sol((200, 200, 200), (220, 220, 220)) for slot in SLOTS})    # stand-ins, swapped before each bake


def board(i):
    """Where board i lies, and how long it is along the way."""
    wide = 2 * REACH / COUNT
    y0, y1 = -REACH + i * wide, -REACH + (i + 1) * wide
    z0, z1 = deck(y0), deck(y1)
    L = math.hypot(wide, z1 - z0)
    over = 0.12 * ((i * 7) % 5 - 2) / 2                          # their ends are not quite in line
    M = Matrix.Translation((over, (y0 + y1) / 2, (z0 + z1) / 2 - BOARD / 2 - 0.012 * (i % 2))) @ Matrix.Rotation(math.atan2(z1 - z0, wide), 4, "X")
    if i // OWN % 2:                                             # the same boards again, turned round
        M = M @ Matrix.Rotation(math.pi, 4, "Z")
    return M @ Matrix.Diagonal((1, L * COUNT / (2 * REACH), 1, 1))


def quarter(s):
    """Everything but the boards, for x > 0 and y > 0."""
    frame, stone = s.part("Frame"), s.part("Stone")
    # Stones at the foot of the wall, smaller towards the end of the ramp. First, while the
    # kit is empty: blob() can recolour faces that were bevelled before it.
    for y1, size in ((12.4, 1.5), (18.2, 1.15), (25.0, 0.9)):
        s.rock((size * 1.15, size * 1.5, size), (SIDE + 0.35, y1, 0), "rb_rock", kit=stone)

    def under(ys, x0, x1, top, low, key, kit):
        """A long piece from x0 to x1 that follows the deck: from `top` below it down to low(y)."""
        kit.loft([[(x0, y, low(y)), (x1, y, low(y)), (x1, y, max(low(y) + 0.02, deck(y) - top)), (x0, y, max(low(y) + 0.02, deck(y) - top))] for y in ys], key, caps=False)

    for x in (2.4, 7.2):
        under([(OPEN + 0.6) * i / 5 for i in range(6)], x - 0.35, x + 0.35, BOARD - 0.02, lambda y: deck(y) - BOARD - BEAM, "rb_beam", frame)
    # The edge beam runs from foot to foot, and a kerb on top of it.
    run = [(REACH - 0.6) * i / 22 for i in range(23)]
    under(run, SIDE - 0.02, SIDE + 0.5, 0.04, lambda y: max(0.0, deck(y) - 1.0), "rb_beam", frame)
    under(run, SIDE - 0.28, SIDE + 0.56, -0.3, lambda y: deck(y) - 0.06, "rb_trim", frame)
    # A curved brace from each side of the opening up to the beam.
    pts = []
    for i in range(8):
        a = i / 7 * math.pi / 2
        pts.append((SIDE + 0.24, OPEN + 0.1 - 5.2 * (1 - math.cos(a)), deck(0) - 4.1 + 3.2 * math.sin(a)))
    frame.tube(pts, 0.34, "rb_beam", 8)
    # The ramp: stone on the side and at the opening.
    high = lambda y: max(0.03, deck(y) - BOARD - 0.06)
    ys = [OPEN + i * (REACH - 1.6 - OPEN) / 15 for i in range(16)]
    stone.loft([[(SIDE - 0.5, y, 0), (SIDE - 0.12, y, 0), (SIDE - 0.12, y, high(y)), (SIDE - 0.5, y, high(y))] for y in ys], "rb_stone", caps=False)
    stone.box((SIDE - 0.12, 0.4, high(OPEN)), ((SIDE - 0.12) / 2, OPEN + 0.2, high(OPEN) / 2), "rb_stone", 0.0)
    # The corner of the opening: a pier of dressed blocks, clear of the fence.
    x, y, z = SIDE + PIER_OUT, OPEN + PIER_BACK, 0.0
    for i in range(6):
        h = (deck(OPEN) + 1.0) / 6
        w = 2.05 if i % 2 else 1.85
        stone.box((w, w, h * 1.01), (x, y, z + h / 2), "rb_block", 0.13, rz=0.03 * ((i * 5) % 3 - 1))
        z += h
    stone.box((2.5, 2.5, 0.4), (x, y, z + 0.18), "rb_trim", 0.14)


PIER_OUT, PIER_BACK = 0.75, 0.95
PIER_TOP = deck(OPEN) + 1.0 + 0.38


def tidy(o, hidden):
    """Leaves out the faces nobody can see."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if hidden(f.calc_center_median(), f.normal)], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def joined(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


def master():
    """The straight bridge, unwrapped: the objects with a place of their own on the texture, and all of it as {part: objects}.
    Its materials are the paints rb_*."""
    s = P.Site(4100)
    first = 3 * OWN                                              # the own boards are on top, where they are level
    own = []
    for i in range(first, first + OWN):
        kit = B.Kit("Deck%d" % i)
        kit.box((2 * SIDE + 0.3, 2 * REACH / COUNT, BOARD), (0, 0, 0), ("rb_a", "rb_b", "rb_c", "rb_b", "rb_a", "rb_c", "rb_b", "rb_a")[i % OWN], 0.05)
        o = kit.to_object(kit.name)
        tidy(o, lambda c, n: n.z < -0.9)
        own.append(o)
    quarter(s)
    parts = {name: kit.to_object(name) for name, kit in s.kits.items()}
    for o in parts.values():
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
    tidy(parts["Stone"], lambda c, n: abs(n.z) > 0.95 and (c.z < 0.02 or c.x < SIDE - 0.1) or n.x < -0.95 and c.x < SIDE - 0.4 or n.y > 0.95 and c.x < SIDE - 0.2)
    unwrap(own + list(parts.values()), [1.25] * OWN + [1.0] * len(parts))
    decks = []
    for i in range(COUNT):
        o = own[i % OWN]
        if not first <= i < first + OWN:
            o = o.copy()
            o.data = o.data.copy()
            bpy.context.scene.collection.objects.link(o)
        decks.append((o, board(i)))
    for o, M in decks:
        o.data.transform(M)
    decks = [o for o, _ in decks]
    own += parts.values()
    out = {"Deck": decks}
    for name, o in parts.items():
        copies = [o]
        for x, y in ((-1, 1), (1, -1), (-1, -1)):
            c = o.copy()
            c.data = o.data.copy()
            bpy.context.scene.collection.objects.link(c)
            c.data.transform(Matrix.Diagonal((x, y, 1, 1)))
            if x * y < 0:
                c.data.flip_normals()
            copies.append(c)
        out[name] = copies
    return own, out


def unwrap(objs, weights):
    """As WP.bake does."""
    def pick(mode):
        bpy.ops.object.mode_set(mode="OBJECT")
        if mode == "EDIT":
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        o.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = objs[0]
    pick("EDIT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    pick("OBJECT")
    for o, w in zip(objs, weights):
        for d in o.data.uv_layers.active.data:
            d.uv = d.uv * w
    pick("EDIT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", shape_method="AABB", margin_method="FRACTION", margin=2.0 / SKIN)
    pick("OBJECT")


def skins(objs):
    """A texture for each look, painted with its materials. The rest of the bridge only shades these."""
    slots = [[m.name.split("_")[-1] for m in o.data.materials] for o in objs]
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if WP.DRAFT and "--only" in sys.argv else LOOKS.MATERIALS
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 2 if WP.DRAFT else 8
    sc.render.bake.margin = 4
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    for look in only:
        img = bpy.data.images.new("skin_" + look, SKIN, SKIN, alpha=False)
        for o, names in zip(objs, slots):
            for i, slot in enumerate(names):
                m = B.paint_material(LOOKS.key(look, slot, slot in ("beam", "trim")))
                o.data.materials[i] = m
                n = m.node_tree.nodes.new("ShaderNodeTexImage")
                n.image = img
                m.node_tree.nodes.active = n
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.bake(type="EMIT")
        img.filepath_raw = LOOKS.skin_path(look)
        img.file_format = "PNG"
        img.save()
        print("SKIN", look, flush=True)


def shape(o, s, k=None):
    """Turns the opening to run along the path, keeps the deck's height, and bends it to the course."""
    k = slant(s) if k is None else k
    (cx, cz), (dx, dz) = at(s)
    for v in o.data.vertices:
        x, y, z = v.co
        if not o.name.split("__")[1].startswith("Deck"):
            # x is to the left, y is backwards: a stud to the right is k studs further on.
            t = min(1.0, max(0.0, (REACH - 3 - abs(y)) / (REACH - 3 - OPEN - 2)))
            y1 = y + x * k * t * t * (3 - 2 * t)
            if z > 0:
                z *= deck(y1) / deck(y)
            y = y1
        (px, pz), (ex, ez) = at(s - y)                       # the place on the course, then sideways from it
        px, pz = px + ez * x, pz - ex * x                    # left of (ex, ez) is (ez, -ex)
        px, pz = px - cx, pz - cz
        along, left = px * dx + pz * dz, px * dz - pz * dx
        v.co = (left, -along, z)
    o.data.update()


def as_exported(own):
    """Gives the master the places on the texture that the bridges in the exported pack have. Unwrapping it again can lay the
    pieces out another way, and then a new look's texture wouldn't fit the bridges that are already in the game."""
    from mathutils.kdtree import KDTree
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SA.ROOT, "World1", "W1Pack_%s.glb" % PACK))
    new = [o for o in bpy.data.objects if o not in before]
    corners = []                                                 # (middle of the triangle, its corners, their places)
    for o in new:
        if o.type == "MESH" and "Bridge_1__" in o.name:
            mesh = o.data
            mesh.calc_loop_triangles()
            uv = mesh.uv_layers[0].data
            shift = Matrix.Translation(-o.matrix_world.translation) @ o.matrix_world
            for t in mesh.loop_triangles:
                pts = [shift @ mesh.vertices[v].co for v in t.vertices]
                corners.append((sum(pts, Vector()) / 3, pts, [uv[i].uv.copy() for i in t.loops], shift.to_3x3() @ t.normal))
    tree = KDTree(len(corners))
    for i, c in enumerate(corners):
        tree.insert(c[0], i)
    tree.balance()
    worst = miss = 0.0
    for o in own:
        bent = o.copy()
        bent.data = o.data.copy()
        bent.name = "W1_Race_Bridge_1__" + ("Deck" if o.name.startswith("Deck") else "Rest")
        shape(bent, *EXPORTED)
        bent.data.calc_loop_triangles()
        layer = o.data.uv_layers.active.data
        for t in bent.data.loop_triangles:
            pts = [bent.data.vertices[v].co for v in t.vertices]
            near = tree.find_n(sum(pts, Vector()) / 3, 6)
            _, i, d = min(near, key=lambda n: n[2] + 0.5 * (1 - corners[n[1]][3].dot(t.normal)))
            worst = max(worst, d)
            for loop, p in zip(t.loops, pts):
                d, layer[loop].uv = min((((c - p).length, uv) for c, uv in zip(corners[i][1], corners[i][2])), key=lambda c: c[0])
                miss = max(miss, d)
        bpy.data.objects.remove(bent)
    for o in new:
        bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)                    # they have the names that the new ones get
    assert worst < 0.04 and miss < 0.04, "the bridges have changed since the pack was made: %.3f, %.3f" % (worst, miss)


BEND = "--bend" in sys.argv
if BEND:
    sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
    import farm_paths  # noqa: E402
    SPOTS = [round(s, 1) for s, _ in farm_paths.crossings(farm_paths.paths())[0]]
WP.PROPS[PACK] = {"Race_Bridge_%d" % (i + 1): None for i in range(len(SPOTS))}


def build():
    T.clear_scene()
    own, parts_ = master()
    if BEND:
        as_exported([o for objs in parts_.values() for o in objs])
    else:
        skins(own)
    skin = SA.tex_material("w1_racebridge_farm", LOOKS.skin_path("Farm"), rough=0.85)
    parts_ = {part: joined(objs, part) for part, objs in parts_.items()}
    for part, o in parts_.items():
        o.name = o.data.name = "W1_Race_Bridge_0__" + part
        o.data.materials.clear()
        for p in o.data.polygons:
            p.material_index = 0
        o.data.materials.append(skin)
    lines, everything, row = [], [], 0.0
    for i, s in enumerate(SPOTS):
        name, parts = "W1_Race_Bridge_%d" % (i + 1), []
        for part, m in parts_.items():
            o = m.copy()
            o.data = m.data.copy()
            o.name = o.data.name = "%s__%s" % (name, part)
            bpy.context.scene.collection.objects.link(o)
            shape(o, s)
            parts.append(o)
        pts = [v.co for o in parts for v in o.data.vertices]
        lo, hi = [min(p[a] for p in pts) for a in range(3)], [max(p[a] for p in pts) for a in range(3)]
        assert abs(lo[2]) < 1e-4
        # Blender's x is the runner's left and y is behind them; in LongCourse.at's frame x is right and z is behind.
        lines.append('\t{ s = %.1f, model = "%s", x = %.2f, z = %.2f, slant = %.3f },' % (s, name, -(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, slant(s)))
        row -= lo[0]
        for o in parts:
            o.location.x = row
            everything.append(o)
        row += hi[0] + WP.GAP
        print("%s: %.1f x %.1f x %.1f, %d tris, path slants %.2f" % (name, hi[0] - lo[0], hi[1] - lo[1], hi[2], sum(SA.tri_count(o) for o in parts), slant(s)))
    for o in parts_.values():
        bpy.data.objects.remove(o)
    os.makedirs(WP.OUT, exist_ok=True)
    bpy.context.scene.name = "W1Pack_" + PACK
    bpy.ops.object.select_all(action="DESELECT")
    for o in everything:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(WP.OUT, "W1Pack_%s.glb" % PACK), export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                              export_normals=True, export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    WP.check(PACK)
    print("For Bridges.LIST:\n" + "\n".join(lines))


def preview():
    T.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(WP.OUT, "W1Pack_%s.glb" % PACK))
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        if "Bridge_1__" not in o.name:
            bpy.data.objects.remove(o)
        else:
            o.location.x = 0
    SA.setup_preview_scene((1600, 900), 10 if WP.DRAFT else 28)
    B.figure(0, 0)
    B.figure(-3, 4)
    out = "/tmp/w1draft" if WP.DRAFT else SA.PREV
    SA.render(os.path.join(out, "race_bridge_path.png"), (-46, -14, 9), (0, 0, 3.6), 30)
    SA.render(os.path.join(out, "race_bridge_side.png"), (-62, -44, 26), (0, 0, 3.0), 32)


if __name__ == "__main__":
    if "--no-build" not in sys.argv:
        build()
    if "--no-preview" not in sys.argv:
        preview()
