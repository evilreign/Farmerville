"""The surprises on the rooster race's courses, as one pack to import: W1Pack_RaceSurprises. All looks share them.

    python assets/blender/race_surprises.py              # pack, textures, pictures
    python assets/blender/race_surprises.py --draft      # quick low-quality run into /tmp/w1draft
Options: --no-preview, --no-build, --pack <name> (only that one), --only tornado,stampede,planks,hole (pictures),
         --clip <first> <last>

    Tornado       a funnel 23 high after photos of real ones, with the dust it throws up at its foot and the cloud it
                  hangs from. Funnel, Dust, Cloud and Debris turn round its middle at speeds of their own (client). The
                  funnel is bent, so that it writhes like a rope as it turns.
                  Gust is the wind round it.
    BoltA, B      lightning from the cloud to the ground at x = 0, beside the tornado, which is towards -x
    Crawl         lightning that runs down round the funnel
    PlankA, B     the two halves of a bridge's board that snaps, broken edge at +X and -X; the crack is at x = 0
    Splinters     what flies off as it does
    SignStampede, SignTornado    stand beside the track, ahead of what they warn of, facing the runner
    Hole          in a pack of its own, W1Pack_RaceHole: lies on a bridge where its boards gave way
The bulls of the stampede are the game's own (Cow_Bull). The pack rules are those of world1_packs.py.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise as mnoise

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
B.PAINTS.update({
    "s_dust1": sol((150, 124, 96), (186, 160, 128), 1.2), "s_dust2": sol((168, 144, 114), (204, 182, 150), 1.2),
    "s_cloud": sol((112, 118, 130), (158, 164, 174), 0.45),
    "s_board": ("planks", dict(c0=(158, 114, 76), c1=(202, 156, 108), w=1.1, mode="h", gap=(98, 66, 44))),
    "s_raw": sol((226, 188, 132), (250, 222, 172), 1.6), "s_warn": sol((246, 184, 44), (255, 214, 92), 0.7),
    "s_ink": sol((44, 34, 32), (62, 50, 46), 0.8), "s_deep": sol((22, 14, 12), (34, 23, 19), 0.8), "s_wall": sol((64, 42, 30), (86, 58, 42), 1.4),
    "s_water": sol((16, 48, 72), (24, 66, 92), 0.5), "s_water2": sol((26, 84, 114), (42, 112, 142), 0.5), "s_foam": sol((196, 232, 240), (232, 250, 252), 0.8),
    "s_straw": sol((214, 172, 82), (246, 214, 128), 1.6),
    "s_tin": sol((150, 160, 168), (206, 214, 220), 0.8), "s_gust": sol((236, 236, 232), (252, 252, 250), 0.5), "s_bolt": sol((226, 238, 255), (246, 250, 255), 0.3),
    "s_hat": sol((150, 98, 58), (192, 138, 88), 1.2),
})


HIGH = 23.2                                                  # of the funnel; the cloud it hangs from sits on top
TWIST = 0.34                                                # radians the streaks wind round for each stud up


def radius(z):
    """Of the funnel at a height: a long narrow neck that opens towards the cloud."""
    return 0.95 + 0.055 * z + 0.0035 * z * z + 0.00033 * z ** 3


def bend(z):
    """How far its middle is out of line: not at all where it touches the ground or meets the cloud."""
    t = z / HIGH
    return V(0.95 * math.sin(TAU * t) * (1 - 0.4 * t), 0.75 * math.sin(math.pi * t) ** 2, 0)


def ripple(a, z):
    """Low folds that wind up round it, as in the photos."""
    w = a - TWIST * z
    return 1 + 0.035 * math.sin(3 * w) + 0.022 * math.sin(7 * w + 1.3) + 0.01 * math.sin(11 * w + z * 0.4)


def funnel_paint():
    """Streaks drawn out along the way the wind goes: brown with dust below, the grey of the cloud above."""
    m = bpy.data.materials.new("paint_s_funnel")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    whirl = new("ShaderNodeAttribute")
    whirl.attribute_name = "whirl"
    split = new("ShaderNodeSeparateXYZ")
    link(whirl.outputs["Vector"], split.inputs[0])

    def ramp(stops, fac):
        r = new("ShaderNodeValToRGB")
        for i, (at, c) in enumerate(stops):
            e = r.color_ramp.elements[i] if i < 2 else r.color_ramp.elements.new(at)
            e.position, e.color = at, (*[(v / 255) ** 2.2 for v in c], 1)
        link(fac, r.inputs[0])
        return r.outputs[0]

    def noise(scale, detail):
        n = new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        link(whirl.outputs["Vector"], n.inputs["Vector"])
        return n.outputs[0]
    base = ramp([(0.0, (176, 152, 124)), (1.0, (122, 128, 140)), (0.2, (172, 158, 142)), (0.5, (152, 154, 160))], split.outputs[2])
    out_ = base
    for scale, detail, amount, low, high in ((3.2, 4, 0.55, 0.36, 0.66), (11.0, 3, 0.3, 0.35, 0.7)):
        shade = ramp([(low, (118, 118, 122)), (high, (250, 248, 244))], noise(scale, detail))
        mix = new("ShaderNodeMixRGB")
        mix.blend_type = "OVERLAY"
        mix.inputs[0].default_value = amount
        link(out_, mix.inputs[1])
        link(shade, mix.inputs[2])
        out_ = mix.outputs[0]
    e, o = new("ShaderNodeEmission"), new("ShaderNodeOutputMaterial")
    link(out_, e.inputs[0])
    link(e.outputs[0], o.inputs[0])


def billow(k, at, r, key, flat=0.8):
    k.lathe([(0, -r * flat)] + [(r * math.cos(math.radians(d)), r * flat * math.sin(math.radians(d))) for d in range(-60, 61, 24)] + [(0, r * flat)], 12, key, at=at)


def tornado(s):
    funnel_paint()
    k, sides, slices = s.part("Funnel"), 44, 44
    rings = []
    for i in range(slices + 1):
        z = HIGH * i / slices
        c = bend(z)
        rings.append([c + V(math.cos(a) * radius(z) * ripple(a, z), math.sin(a) * radius(z) * ripple(a, z), z) for a in (TAU * j / sides for j in range(sides))])
    k.loft(rings, "s_funnel", caps=False)
    rng = random.Random(12)
    # The dust it throws up where it touches the ground.
    k = s.part("Dust")
    for ring_, count, r, size in ((1.5, 7, 0.75, 0.9), (2.0, 10, 0.35, 0.62)):
        for i in range(count):
            a = TAU * (i + rng.uniform(-0.25, 0.25)) / count
            q = size * rng.uniform(0.75, 1.2)
            billow(k, (math.cos(a) * ring_, math.sin(a) * ring_, max(r * rng.uniform(0.7, 1.5), q * 0.5)), q, "s_dust%d" % (1 + i % 2))
    # The cloud it hangs from: dark underneath, ragged at the edge.
    k = s.part("Cloud")
    rings, sides_ = [], 56
    for i in range(26):
        u = i / 25
        d = math.pi * (1 - u) - math.pi / 2                 # out from the rim of the funnel, round the edge, and in over the top
        r = 6.2 + 4.4 * math.cos(d) if u < 0.5 else 10.6 * math.cos(d) ** 0.7
        z = 24.9 - 1.9 * math.sin(d)
        ring_ = []
        for j in range(sides_):
            a = TAU * j / sides_
            q = V(math.cos(a) * max(r, 0.05), math.sin(a) * max(r, 0.05), z)
            lump = 0.7 + sum(mnoise.noise(q * f + V(7, 3, n)) * w for n, (f, w) in enumerate(((0.24, 1.5), (0.55, 0.8))))
            edge = 0.25 + 0.75 * min(1, max(0, (r - 6.2) / 3))
            out_ = V(math.cos(a) * math.cos(d), math.sin(a) * math.cos(d), -math.sin(d) * 0.7)
            ring_.append(q + out_ * (lump - 0.7) * edge * 1.7)
        rings.append(ring_)
    k.loft(rings, "s_cloud", caps=False)
    # The game puts a model down by the middle of its box, and it has to turn round its foot.
    for i in (0, 1):
        ends = [v.co[i] for v in k.bm.verts]
        off = (min(ends) + max(ends)) / 2
        for v in k.bm.verts:
            v.co[i] -= off
    # What it has picked up.
    k = s.part("Debris")

    def frame(a, z, tilt, out=1.0):
        r = radius(z) + out
        return Matrix.Translation(bend(z) + V(math.cos(a) * r, math.sin(a) * r, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    k.box((0.26, 2.7, 0.66), key="s_board", bevel=0.05, M=frame(-0.9, 5.2, 0.5))
    k.box((0.24, 2.2, 0.6), key="s_board", bevel=0.05, M=frame(3.5, 9.6, -0.7))
    k.box((0.24, 1.9, 0.55), key="planks_red", bevel=0.05, M=frame(-1.9, 13.6, 0.9))
    k.box((1.5, 1.9, 1.1), key="s_straw", bevel=0.16, M=frame(4.2, 7.2, 0.4, 1.4))
    k.lathe([(0, 0), (1.05, -0.03), (1.12, 0.12), (0.62, 0.1), (0.56, 0.72), (0.34, 0.84), (0, 0.74)], 16, "s_hat", M=frame(-0.35, 11.2, 0.5, 1.3))
    M = frame(2.0, 6.0, 0.6, 1.9)                           # a wagon wheel
    k.tube([M @ V(0, math.cos(TAU * i / 20) * 1.15, math.sin(TAU * i / 20) * 1.15) for i in range(20)], 0.13, "s_board", 6, closed=True)
    for i in range(3):
        d = V(0, math.cos(math.pi * i / 3), math.sin(math.pi * i / 3)) * 1.1
        k.tube([M @ d, M @ -d], 0.07, "s_board", 5)
    k.lathe([(0, 0), (0.5, 0), (0.68, 1.1), (0.6, 1.1), (0.45, 0.1), (0, 0.1)], 14, "s_tin", M=frame(0.6, 14.6, 1.0, 1.2))
    for i in range(18):                                     # leaves, straw and splinters
        k.box((0.08, rng.uniform(0.5, 0.95), 0.26), key=("r_leaf", "s_straw", "s_board")[i % 3], bevel=0.02, M=frame(i * 2.4, 1.4 + i * 0.95, i * 1.3, 0.6 + 0.4 * (i % 3)))
    # Wind that whips round it, a little way off.
    k = s.part("Gust")
    for i, (z, turn, out_) in enumerate(((2.2, 2.3, 1.1), (5.5, 2.0, 1.5), (8.4, 2.4, 1.2), (11.8, 1.9, 1.6), (15.0, 2.2, 1.2), (18.2, 1.8, 1.5))):
        pts, rads = [], []
        for j in range(19):
            u = j / 18
            a, h = i * 2.2 + u * turn, z + u * 1.9
            q = radius(h) + out_ + 0.5 * math.sin(math.pi * u)
            pts.append(bend(h) + V(math.cos(a) * q, math.sin(a) * q, h))
            rads.append(0.015 + 0.075 * math.sin(math.pi * u) ** 0.8)
        k.tube(pts, rads, "s_gust", 5)
    s.weight = 1.0


def fork(k, a, b, r, seed, bow=0.0, depth=0):
    """A bolt from a to b that zigzags, with branches."""
    rng, a, b = random.Random(seed), Vector(a), Vector(b)
    n = 11 if depth == 0 else 5
    side = (b - a).cross(V(0, 1, 0)).normalized()
    pts = [a]
    for i in range(1, n):
        u = i / n
        wide = (b - a).length * (0.055 if depth == 0 else 0.09)
        pts.append(a.lerp(b, u) + side * (wide * (1 if i % 2 else -1) * rng.uniform(0.5, 1.2) + bow * math.sin(math.pi * u)) + V(0, rng.uniform(-0.6, 0.6) * (1 if depth == 0 else 0.5), 0))
    pts.append(b)
    for p, q, i in zip(pts, pts[1:], range(n)):             # straight pieces with sharp corners
        k.tube([p, q], [r * (1 - 0.5 * i / n), r * (1 - 0.5 * (i + 1) / n)], "s_bolt", 5)
    if depth == 0:
        for i, way in ((3, 1), (5, -1), (8, 1)):
            fork(k, pts[i], pts[i] + V(way * rng.uniform(2.2, 3.6), rng.uniform(-1, 1), -rng.uniform(3, 4.6)), r * 0.5, seed * 7 + i, 0, 1)


def bolta(s):                                               # strikes at x = 0; its top is towards -x
    fork(s.k, (-6, 0, 23.5), (0, 0, 0), 0.26, 3)


def boltb(s):
    fork(s.k, (-6, 0, 23.5), (0, 0, 0), 0.26, 8, 1.6)


def crawl(s):
    """Lightning that runs round the funnel. It stands on the tornado's own middle."""
    rng, pts = random.Random(21), []
    for i in range(19):
        u = i / 18
        z, a = 20.5 - 15.5 * u, 0.4 + u * 4.6 + rng.uniform(-0.16, 0.16)
        z += rng.uniform(-0.7, 0.7)
        r = radius(z) * 1.05 + 0.35 + rng.uniform(0, 0.3)
        pts.append(bend(z) + V(math.cos(a) * r, math.sin(a) * r, z))
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        k_ = 0.2 * (1 - 0.55 * i / 18)
        s.k.tube([p, q], [k_, k_ * 0.95], "s_bolt", 5)
        if i % 4 == 2:
            s.k.tube([p, p + V(p.x, p.y, 0).normalized() * 0.9 + V(0, 0, -1.6)], [k_ * 0.6, 0.02], "s_bolt", 4)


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


HOLE_W, HOLE_L = 4.7, 12.0                                   # RoosterRace.HOLE long, a lane wide


def hole(s):
    """Lies on the boards of a bridge, which can't be cut: a hole broken through them, painted deep. The runner comes
    from -Y, so they see the far wall of it, and water at the bottom. Broken boards stick in from both sides."""
    rng, k = random.Random(33), s.k
    w, l = HOLE_W / 2, HOLE_L / 2
    def sheet(pts, z, key):
        k.loft([[V(x, y, q) for x, y in pts] for q in (z, z + 0.02)], key)
    def ragged(x0, x1, y0, y1, amount, seed):
        q, pts = random.Random(seed), []
        n = 9
        pts += [(x0 + (x1 - x0) * i / 6, y0 + q.uniform(0, amount)) for i in range(7)]
        pts += [(x1 - q.uniform(0, amount * 0.5), y0 + (y1 - y0) * i / n) for i in range(1, n)]
        pts += [(x1 - (x1 - x0) * i / 6, y1 - q.uniform(0, amount)) for i in range(7)]
        pts += [(x0 + q.uniform(0, amount * 0.5), y1 - (y1 - y0) * i / n) for i in range(1, n)]
        return pts
    sheet(ragged(-w + 0.3, w - 0.3, -l + 0.25, l - 0.25, 0.3, 4), 0.0, "s_deep")
    sheet([(-w + 0.6, l - 2.4), (w - 0.6, l - 2.4), (w - 0.5, l - 0.6), (-w + 0.5, l - 0.6)], 0.022, "s_wall")
    for i in range(1, 6):                                   # the beams the boards lay on
        x = -w + 0.6 + (HOLE_W - 1.2) * i / 6
        sheet([(x * 0.96 - 0.04, l - 2.4), (x * 0.96 + 0.04, l - 2.4), (x + 0.05, l - 0.6), (x - 0.05, l - 0.6)], 0.044, "s_deep")
    sheet(ragged(-w + 0.55, w - 0.55, -l + 0.5, l - 2.2, 0.35, 5), 0.05, "s_water")
    sheet(ragged(-w + 1.0, w - 1.0, -l + 1.6, l - 3.6, 0.5, 6), 0.072, "s_water2")
    for x, y, r_ in ((-0.4, -2.4, 0.8), (0.5, 1.2, 0.6), (-0.3, 2.6, 0.35)):   # ripples
        for q in (1.0, 0.55):
            k.tube([V(x + math.cos(TAU * j / 20) * r_ * q, y + math.sin(TAU * j / 20) * r_ * q * 1.25, 0.09) for j in range(20)], 0.035, "s_foam", 4, closed=True)
    rows = 8
    def stub(pts, tone):
        k.loft([[V(x, y, z) for x, y in pts] for z in (0.09, 0.17)], tone)
    for i in range(rows):                                   # what is left of the boards
        y0 = -l + 0.35 + (HOLE_L - 0.7) * i / rows + 0.03
        y1 = y0 + (HOLE_L - 0.7) / rows - 0.06
        for way in (-1, 1):
            back, long, n = w - (0 if i in (2, 5) else rng.uniform(0.05, 0.4)), rng.uniform(0.6, 1.35), 5
            tip = [(way * (w - long + rng.uniform(-0.3, 0.3)), y0 + (y1 - y0) * j / n) for j in range(n + 1)]
            pts = [(way * back, y0)] + tip + [(way * (back - 0.12), y1)]
            stub(pts if way < 0 else pts[::-1], "s_board")
            for x, y in tip[1:-1]:
                RC.cone(k, (x + way * 0.15, y, 0.14), (-way, rng.uniform(-0.3, 0.3), rng.uniform(-0.05, 0.3)), rng.uniform(0.35, 0.8), 0.07, "s_raw", 4)
    for end in (-1, 1):                                     # and the two boards across its ends, split along
        for j in range(5):
            x0 = -w + 0.45 + (HOLE_W - 0.9) * j / 5
            x1 = x0 + (HOLE_W - 0.9) / 5
            deep = rng.uniform(0.35, 0.9)
            pts = [(x0, end * (l - rng.uniform(0, 0.25) * (j % 2))), (x0 + 0.04, end * (l - deep * 0.6)), ((x0 + x1) / 2 + rng.uniform(-0.2, 0.2), end * (l - deep - 0.25)), (x1 - 0.04, end * (l - deep * 0.7)), (x1, end * l)]
            stub(pts if end < 0 else pts[::-1], "s_board")
            RC.cone(k, ((x0 + x1) / 2, end * (l - deep), 0.14), (rng.uniform(-0.4, 0.4), -end, rng.uniform(0, 0.4)), rng.uniform(0.35, 0.7), 0.07, "s_raw", 4)
    s.weight = 1.6


HOLE = {"Race_Surprise_Hole": hole}                          # a pack of its own, as it came later
PIECES = {"Race_Surprise_BoltA": bolta, "Race_Surprise_BoltB": boltb, "Race_Surprise_Crawl": crawl, "Race_Surprise_PlankA": planka, "Race_Surprise_PlankB": plankb, "Race_Surprise_SignStampede": signstampede,
          "Race_Surprise_SignTornado": signtornado, "Race_Surprise_Splinters": splinters, "Race_Surprise_Tornado": tornado}
WP.PROPS[PACK] = PIECES
WP.PROPS["RaceHole"] = HOLE


def build_model(pack, name):
    every = {**PIECES, **HOLE}
    site = P.Site(700 + list(every).index(name[3:]) * 7)
    every[name[3:]](site)
    out = {n: kit.to_object(n) for n, kit in site.kits.items() if len(kit.bm.faces)}
    if "Tornado" in name or "Sign" in name:
        for o in out.values():
            for v in o.data.vertices:
                v.co.z = max(v.co.z, 0.0)
    for part, o in out.items():
        if part in ("Funnel", "Cloud"):                     # soft all over
            sharp = o.data.attributes.get("sharp_edge")
            if sharp:
                o.data.attributes.remove(sharp)
        if part == "Funnel":   # where the paint is on the unrolled funnel
            at_ = o.data.attributes.new("whirl", "FLOAT_VECTOR", "POINT")
            for v, d in zip(o.data.vertices, at_.data):
                w = math.atan2(v.co.y - bend(v.co.z).y, v.co.x - bend(v.co.z).x) - TWIST * v.co.z
                d.vector = (math.cos(w), math.sin(w), v.co.z / HIGH)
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
    x = parts[0][1].translation.x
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


def puffs(spots, colour, alpha):
    """Soft specks as the game's smoke draws them, turned to the camera."""
    m = bpy.data.materials.new("puff")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*[(v / 255) ** 2.2 for v in colour], 1)
    b.inputs["Roughness"].default_value = 1
    c, g, k = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexGradient"), nt.nodes.new("ShaderNodeMath")
    n, q = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMath")
    g.gradient_type = "SPHERICAL"
    n.inputs["Scale"].default_value = 2.2
    k.operation, q.operation = "MULTIPLY", "MULTIPLY"
    q.inputs[1].default_value = alpha * 2
    nt.links.new(c.outputs["Object"], g.inputs[0])
    nt.links.new(c.outputs["Object"], n.inputs["Vector"])
    nt.links.new(g.outputs[1], k.inputs[0])
    nt.links.new(n.outputs[0], k.inputs[1])
    nt.links.new(k.outputs[0], q.inputs[0])
    nt.links.new(q.outputs[0], b.inputs["Alpha"])
    for x, y, z, r in spots:
        bpy.ops.mesh.primitive_plane_add(size=2, location=(x, y, z), rotation=(math.pi / 2, 0, 0))
        o = bpy.context.object
        o.scale = (r, r, r)
        o.data.materials.append(m)
        o.visible_shadow = False


def show_tornado(here, farm, clock=0.02, clip=False):  # on the way, its sign before it
    """At a moment of the client's clock: RaceSurprises turns it and lets the lightning go the same way."""
    put(here, "W1_Race_Surprise_SignTornado", at(-12.8, 4, 0, -0.25))
    put(farm, "W1_Train_Hurdle", at(-5, 34))
    person(-4, -2)
    x, y = 4 - (1.6 * math.sin(clock * 1.3) if clip else 0), 16
    spin = {"Funnel": -7, "Dust": -5, "Cloud": -0.9, "Debris": -3.4, "Gust": -9}
    whole = here["W1_Race_Surprise_Tornado"]
    x0 = whole[0][1].translation.x
    glow = bpy.data.materials.new("bolt")
    glow.use_nodes = True
    n = next(n for n in glow.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Emission Color"].default_value, n.inputs["Emission Strength"].default_value = (0.28, 0.58, 1, 1), 4
    pale = RC.flat("gust", (244, 246, 248))
    next(n for n in pale.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = 0.5

    def one(o, M, mat=None):
        c = bpy.data.objects.new(o.name + "_c", o.data.copy() if mat else o.data)
        bpy.context.scene.collection.objects.link(c)
        c.matrix_world = M
        if mat:
            c.data.materials.clear()
            c.data.materials.append(mat)
            c.visible_shadow = False
    for o, m in whole:
        part = o.name.split("__")[1].split(".")[0]
        one(o, at(x, y, 0, spin[part] * clock) @ Matrix.Translation((-x0, 0, 0)) @ m, pale if part == "Gust" else None)
    k, since = int(clock // 1.4), clock % 1.4
    v = 1 if since < 0.08 else max(0, 1 - (since - 0.08) / 0.24)
    if v > 0.05:
        name = ("BoltA", "Crawl", "BoltB")[k % 3]
        o, m = here["W1_Race_Surprise_" + name][0]
        spot = at(x, y) if name == "Crawl" else at(14.5, y - 3 + 5 * (k % 2))
        n.inputs["Emission Strength"].default_value = 4 * v
        n.inputs["Alpha"].default_value = min(1, v * 1.4)
        one(o, spot @ Matrix.Translation((-m.translation.x, 0, 0)) @ m, glow)
        for z, power, size in ((19.5, 5200, 4), (2.5 if name != "Crawl" else 9, 900, 1)):
            light = bpy.data.lights.new("flash", "POINT")
            light.energy, light.color, light.shadow_soft_size = power * v, (0.7, 0.84, 1), size
            l = bpy.data.objects.new("flash", light)
            l.location = (x - 1 if z > 15 else spot.translation.x, y - 9 if z > 15 else y - 5, z)
            bpy.context.scene.collection.objects.link(l)
    rng = random.Random(5)
    tau = clock if clip else 0
    puffs([(x + rng.gauss(0, 1.9) + 0.5 * math.sin(tau * 5 + i), y + rng.uniform(-3, 1), abs(rng.gauss(0.7, 0.9)) + 0.3, rng.uniform(0.9, 2.1)) for i in range(34)], (196, 172, 140), 0.8)
    puffs([(x + rng.uniform(-1, 1) * (1.2 + z * 0.16), y - 4, z, 1 + z * 0.07) for z in [(rng.uniform(2, 21) + tau * 5) % 19 + 2 for _ in range(26)]], (184, 178, 172), 0.45)
    puffs([(x + rng.uniform(-11, 11), y + rng.uniform(-10, -3), 23.4 + rng.uniform(-1, 1.5), rng.uniform(2, 4)) for _ in range(40)], (150, 156, 168), 0.8)
    if clip:
        SA.render(os.path.join("/tmp/w1clip", "f%03d.png" % round(clock * 15)), (-1, -27, 9.5), (0, 8, 10.8), 23)
    else:
        SA.render(out("tornado"), (-1, -27, 9.5), (0, 8, 10.8), 23)


def clip():
    """Frames of the tornado at 15 a second into /tmp/w1clip: --clip <first> <last>."""
    i = sys.argv.index("--clip")
    os.makedirs("/tmp/w1clip", exist_ok=True)
    for f in range(int(sys.argv[i + 1]), int(sys.argv[i + 2])):
        here, farm = stage((800, 450))
        show_tornado(here, farm, f / 15 + 0.001, True)


def show_stampede(here, farm):  # the bulls run across
    put(here, "W1_Race_Surprise_SignStampede", at(12.8, 4, 0, 0.25))
    def leap(x):                                            # over the fence on each side, as RaceSurprises has them
        return max(0, 4.8 * (1 - ((abs(x) - 10.5) / 6) ** 2))
    for i, (x, y) in enumerate(((11.5, 13), (-8.5, 13), (14.4, 18), (-5.6, 18), (2.5, 23))):
        front, back = leap(x - 1.8), leap(x + 1.8)
        bull(at(x, y, (front + back) / 2, math.pi / 2) @ Matrix.Rotation(math.atan2(front - back, 3.6), 4, "X") @ Matrix.Scale(0.8, 4), 2 + i * 3)
        if front + back < 0.2:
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


def show_hole(here, farm):  # the hole ahead in one lane, as RaceSurprises.hole lays it on the boards
    boards = [RC.flat("board%d" % i, c) for i, c in enumerate(((172, 126, 84), (186, 140, 96), (160, 116, 78)))]
    def box(x, y, z, w, d, h, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
        o = bpy.context.object
        o.scale = (w, d, h)
        o.data.materials.append(mat)
    for i in range(50):
        box(0, -22 + i * 1.6, 3.2, 19, 1.5, 0.42, boards[i % 3])
    put(load(os.path.join(WP.OUT, "W1Pack_RaceHole.glb")), "W1_Race_Surprise_Hole", at(4, 11, 3.41))
    for i, y in enumerate((7, 11, 15)):
        for k, name in ((-1, "PlankA"), (1, "PlankB")):
            t = 0.22 + 0.05 * i
            put(here, "W1_Race_Surprise_" + name, at(4 + k * (1 + 5 * t), y, 3.5 + 12 * t - 16 * t * t) @ Matrix.Rotation(k * 4 * t, 4, "Y") @ Matrix.Rotation(t * (4 + i), 4, "X") @ Matrix.Scale(0.32, 4))
    before = set(bpy.data.objects)
    person(-1, -2)
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.matrix_world = Matrix.Translation((0, 0, 3.4)) @ o.matrix_world
    SA.render(out("hole"), (0, -21, 12.9), (0, 10, 4.4), 30)


def main():
    if "--no-build" not in sys.argv:
        for pack in [a for a in ("RaceHole", PACK) if "--pack" not in sys.argv or a == sys.argv[sys.argv.index("--pack") + 1]]:
            WP.build_pack(pack)
            WP.check(pack)
    if "--clip" in sys.argv:
        clip()
    elif "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
