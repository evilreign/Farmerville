"""The six bridges on which a racer crosses the village's dirt paths, as one pack to import: W1Pack_RaceBridges.

    python assets/blender/race_bridges.py              # pack, texture, pictures
    python assets/blender/race_bridges.py --draft      # quick low-quality run into /tmp/w1draft
Options: --no-preview, --no-build

One bridge is made straight and flat-footed, unwrapped and baked. Six copies of it are then turned at the opening to run
along their path, and bent to the course: they share one place on the texture. The way of the course is read from
src/shared/Training/LongCourse.luau, the bridges from Bridges.luau beside it and the paths from
src/shared/Config/PathNetwork.luau. At the end it prints the x and z that Bridges.luau needs.

A bridge has a deck of boards on beams, two ramps with fieldstone sides, and a lantern at each corner of the opening. The
course's own fence runs over it. The pack rules are those of world1_packs.py.
"""
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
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


wood = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=(110, 78, 54), grain=1.1))
B.PAINTS.update({
    "rb_a": wood((190, 138, 74), (224, 176, 102)), "rb_b": wood((204, 154, 88), (236, 192, 118)), "rb_c": wood((176, 124, 64), (210, 160, 92)),
    "rb_beam": wood((120, 74, 42), (158, 104, 62)),
    "rb_stone": ("stone", dict(c0=(164, 150, 138), c1=(214, 200, 182), mortar=(228, 216, 198), scale=0.72)),
    "rb_block": P.sol((186, 172, 156), (226, 214, 196), 0.8),
    "rb_glow": P.sol((255, 226, 160), (255, 236, 190)),
})


def bridge(s):
    boards, frame, stone, glow = s.part("Deck"), s.part("Frame"), s.part("Stone"), s.part("Glow")
    # Boards, side by side with no gaps between them.
    count = 48
    wide = 2 * REACH / count
    for i in range(count):
        y0, y1 = -REACH + i * wide, -REACH + (i + 1) * wide
        z0, z1 = deck(y0), deck(y1)
        L = math.hypot(wide, z1 - z0)
        over = 0.12 * ((i * 7) % 5 - 2) / 2                      # their ends are not quite in line
        M = Matrix.Translation((over, (y0 + y1) / 2, (z0 + z1) / 2 - BOARD / 2 - 0.012 * (i % 2))) @ Matrix.Rotation(math.atan2(z1 - z0, wide), 4, "X")
        boards.box((2 * SIDE + 0.3, L * 1.05, BOARD), (0, 0, 0), ("rb_a", "rb_b", "rb_c", "rb_b", "rb_a", "rb_c", "rb_b")[i % 7], 0.05, M=M)

    def under(ys, x0, x1, top, low, key, kit):
        """A long piece from x0 to x1 that follows the deck: from `top` below it down to low(y)."""
        kit.loft([[(x0, y, low(y)), (x1, y, low(y)), (x1, y, max(low(y) + 0.02, deck(y) - top)), (x0, y, max(low(y) + 0.02, deck(y) - top))] for y in ys], key)

    span = [-OPEN - 0.6 + i * (2 * OPEN + 1.2) / 10 for i in range(11)]
    for x in (-9, -4.5, 0, 4.5, 9):
        under(span, x - 0.35, x + 0.35, BOARD - 0.02, lambda y: deck(y) - BOARD - BEAM, "rb_beam", frame)
    # The edge beam runs from foot to foot, and a kerb on top of it.
    run = [-REACH + 0.6 + i * (2 * REACH - 1.2) / 44 for i in range(45)]
    for e in (-1, 1):
        under(run, e * SIDE - 0.02, e * (SIDE + 0.5), 0.04, lambda y: max(0.0, deck(y) - 1.0), "rb_beam", frame)
        under(run, e * (SIDE - 0.28), e * (SIDE + 0.56), -0.3, lambda y: deck(y) - 0.06, "rb_beam", frame)
        # A curved brace from each side of the opening up to the beam.
        for f in (-1, 1):
            pts = []
            for i in range(8):
                a = i / 7 * math.pi / 2
                pts.append((e * (SIDE + 0.24), f * (OPEN + 0.1 - 5.2 * (1 - math.cos(a))), deck(0) - 4.1 + 3.2 * math.sin(a)))
            frame.tube(pts, 0.34, "rb_beam", 8)
    # The ramps: solid, with stone all round.
    for f in (-1, 1):
        ys = [f * (OPEN + i * (REACH - 1.6 - OPEN) / 15) for i in range(16)]
        rings = []
        for y in ys:
            z = max(0.03, deck(y) - BOARD - 0.06)
            rings.append([(-SIDE + 0.12, y, 0), (SIDE - 0.12, y, 0), (SIDE - 0.12, y, z), (-SIDE + 0.12, y, z)])
        stone.loft(rings, "rb_stone")
        for e in (-1, 1):
            # The corner of the opening: a pier of dressed blocks up to a lantern, clear of the fence.
            x, y, z = e * (SIDE + 0.75), f * (OPEN + 0.95), 0.0
            for i in range(6):
                h = (deck(OPEN) + 1.0) / 6
                w = 2.05 if i % 2 else 1.85
                stone.box((w, w, h * 1.01), (x, y, z + h / 2), "rb_block", 0.13, rz=0.03 * ((i * 5) % 3 - 1))
                z += h
            stone.box((2.5, 2.5, 0.4), (x, y, z + 0.18), "rb_block", 0.14)
            z += 0.38
            frame.box((1.25, 1.25, 0.2), (x, y, z + 0.1), "rb_beam", 0.05)
            glow.box((0.8, 0.8, 1.05), (x, y, z + 0.7), "rb_glow", 0.06)
            for a in (-1, 1):
                for b in (-1, 1):
                    frame.box((0.14, 0.14, 1.15), (x + a * 0.47, y + b * 0.47, z + 0.7), "rb_beam", 0.02)
            frame.lathe([(0.98, 0), (0.62, 0.34), (0.14, 0.66), (0.1, 0.9), (0, 0.98)], 4, "rb_beam", at=(x, y, z + 1.26), rot=math.pi / 4)
            # Mossy stones at the foot of the wall, smaller towards the end of the ramp.
            for y1, size in ((12.4, 1.5), (18.2, 1.15), (25.0, 0.9)):
                s.rock((size * 1.15, size * 1.5, size), (e * (SIDE + 0.35), f * y1, 0), "mossrock", kit=stone)


def shape(o, s):
    """Turns the opening to run along the path, keeps the deck's height, and bends it to the course."""
    k = slant(s)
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


WP.PROPS[PACK] = {"Race_Bridge_%d" % (i + 1): bridge for i in range(len(SPOTS))}


def build():
    T.clear_scene()
    site = P.Site(4100)
    bridge(site)
    master = {}
    for part, kit in site.kits.items():
        o = kit.to_object(part)
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
        o.name = o.data.name = "W1_Race_Bridge_0__" + part
        master[part] = o
    WP.bake(list(master.values()), [1.0] * len(master), "w1_racebridges")
    lines, everything, row = [], [], 0.0
    for i, s in enumerate(SPOTS):
        name, parts = "W1_Race_Bridge_%d" % (i + 1), []
        for part, m in master.items():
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
        lines.append('\t{ s = %.1f, model = "%s", x = %.2f, z = %.2f },' % (s, name, -(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2))
        row -= lo[0]
        for o in parts:
            o.location.x = row
            everything.append(o)
        row += hi[0] + WP.GAP
        print("%s: %.1f x %.1f x %.1f, %d tris, path slants %.2f" % (name, hi[0] - lo[0], hi[1] - lo[1], hi[2], sum(SA.tri_count(o) for o in parts), slant(s)))
    for o in master.values():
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
