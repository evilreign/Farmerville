"""The rodeo ring round the three mechanical bulls, as one pack to import.

    python assets/blender/bull_ring.py                  # assets/World1/W1Pack_BullRing.glb + texture + previews
    python assets/blender/bull_ring.py --draft          # quick low-quality run into /tmp/w1draft
Options: --no-preview, --only-preview

Follows the pack rules of world1_packs.py (meshes named <Model>__<Part>, models in a row along +X in alphabetical order,
fronts facing -Y). Every model is centred on its own footprint, because Assets.spawn puts that centre on the spot:

    BullRing_Rail    one length of fence, posts RAIL apart; its own post is at -X, the other end goes into the next one's
    BullRing_Banner  the same with two bunting fans
    BullRing_Wing    from the yard's arch to the first post, with a wagon wheel
    BullRing_Chutes  two bucking chutes with a deck, stairs and the announcer's booth; the game writes on its Sign part
    BullRing_Stand   three rows of benches

Where they go is in src/shared/Config/TrainingLayout.luau (RING_...); the preview reads its numbers from there. What
players bump into is made of plain boxes in src/server/World/BullRing.luau, so keep DECK, ROWS and the sizes the same.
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
import bull as BL  # noqa: E402  (its paints and small shapes)
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as WP  # noqa: E402
import world1_props as P  # noqa: E402

V, TAU, sol = B.V, math.tau, P.sol
LAYOUT = os.path.join(HERE, "..", "..", "src", "shared", "Config", "TrainingLayout.luau")

RAIL = 8.0                    # between the middles of two posts
POST = 0.6
HIGH = 4.4                    # top of a post, without its cap
DECK = 5.4                    # top of the chutes' deck
CHUTE_W, CHUTE_D = 16.0, 7.4  # between the middles of its corner posts
ROWS = ((1.3, 0.0), (2.6, 2.1), (3.9, 4.2))   # benches: height, how far back

B.PAINTS.update({
    "ring_oak": ("planks", dict(c0=(158, 110, 70), c1=(198, 148, 98), w=6.0, mode="h", gap=(100, 70, 48), grain=1.0)),
    "gate_red": ("planks", dict(c0=(178, 58, 50), c1=(208, 82, 66), w=0.8, mode="v", gap=(116, 38, 36), grain=0.6)),
    "booth_red": ("planks", dict(c0=(184, 74, 58), c1=(208, 98, 76), w=0.7, mode="v", gap=(122, 48, 40), grain=0.6)),
})


# ---------------------------------------------------------------------------
# Pieces they share
# ---------------------------------------------------------------------------
def post(k, x, y=0.0, h=HIGH, w=POST):
    k.box((w, w, h), (x, y, h / 2), "timber_v", 0.06)
    k.box((w + 0.06, w + 0.06, 0.26), (x, y, h - 0.62), "steel_d", 0.03)
    k.lathe([(w * 0.76, 0), (w * 0.76, 0.14), (0, 0.46)], 4, "brassy", at=(x, y, h), rot=math.pi / 4)


def planks(k, rng, x0, x1, y=0.0, heights=(0.85, 1.85, 2.85), key="ring_oak"):
    """Boards a little out of true, and a painted top rail."""
    for z in heights:
        a, b = rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)
        k.beam((x0, y, z + a), (x1, y, z + b), 0.52, 0.2, (0, 1, 0), key, 0.05)
    k.box((x1 - x0, 0.34, 0.36), ((x0 + x1) / 2, y, 3.8), "trim_cream", 0.06)


def fan(k, x, y, z, r=1.55, thick=0.5, wedges=10):
    """Half-round pleated bunting, seen from both sides when it is thicker than what it hangs on."""
    for (r0, r1), key in zip(((0.0, 0.36), (0.36, 0.7), (0.7, 1.0)), ("flag_blue", "trim_white", "flag_red")):
        for i in range(wedges):
            a0, a1 = math.pi + math.pi * i / wedges, math.pi + math.pi * (i + 1) / wedges
            t = thick / 2 + (0.05 if i % 2 else 0.0)
            pts = [(x + math.cos(a) * r * q, z + math.sin(a) * r * q) for a, q in ((a0, r1), (a1, r1), (a1, r0), (a0, r0))]
            k.prism(pts[:3] if r0 == 0 else pts, y - t, y + t, key, axis="Y")
    k.box((r * 2 + 0.1, thick + 0.16, 0.16), (x, y, z + 0.02), "flag_blue", 0.03)


def wheel(k, x, y, z, r):
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    k.lathe([(r, -0.15), (r, 0.15), (r - 0.24, 0.15), (r - 0.24, -0.15)], 24, "timber", M=M, closed=True)
    k.lathe([(r + 0.05, -0.1), (r + 0.05, 0.1), (r - 0.02, 0.1), (r - 0.02, -0.1)], 24, "steel_d", M=M, closed=True)
    k.lathe([(0, -0.3), (0.3, -0.24), (0.3, 0.24), (0, 0.3)], 10, "brassy", M=M)
    for i in range(10):
        a = TAU * i / 10
        k.beam((x + math.cos(a) * 0.22, y, z + math.sin(a) * 0.22), (x + math.cos(a) * (r - 0.14), y, z + math.sin(a) * (r - 0.14)), 0.17, 0.15, (0, 1, 0), "timber", 0.02)


def star(r, n=5, inner=0.42, x=0.0, z=0.0):
    return [(x + math.sin(TAU * i / (2 * n)) * r * (1 if i % 2 == 0 else inner), z + math.cos(TAU * i / (2 * n)) * r * (1 if i % 2 == 0 else inner)) for i in range(2 * n)]


# ---------------------------------------------------------------------------
# The fence
# ---------------------------------------------------------------------------
def rail(s):
    k = s.k
    post(k, -RAIL / 2)
    planks(k, s.rng, -RAIL / 2, RAIL / 2 + POST / 2)


def banner(s):
    rail(s)
    for x in (-1.85, 1.85):
        fan(s.k, x, 0, 3.66)


def wing(s):
    """6.4 long: the arch's post at one end and the first fence post at the other hide its ends."""
    k = s.k
    for z in (0.85, 2.85):
        k.beam((-3.2, 0, z), (3.2, 0, z), 0.52, 0.2, (0, 1, 0), "ring_oak", 0.05)
    k.box((6.4, 0.34, 0.36), (0, 0, 3.8), "trim_cream", 0.06)
    wheel(k, 0, 0, 1.86, 1.76)


# ---------------------------------------------------------------------------
# The chutes
# ---------------------------------------------------------------------------
def gate(k, x, w):
    """A bucking chute's gate: red boards in a pipe frame, hinged on its left."""
    z0, z1, y = 0.45, 4.75, -0.12
    k.box((w - 0.3, 0.2, z1 - z0 - 0.2), (x, y, (z0 + z1) / 2), "gate_red", 0.03)
    for z in (z0, z1):
        k.tube([(x - w / 2 + 0.05, y - 0.04, z), (x + w / 2 - 0.05, y - 0.04, z)], 0.17, "steel_l", 8)
    for e in (-1, 1):
        k.tube([(x + e * (w / 2 - 0.12), y - 0.04, z0), (x + e * (w / 2 - 0.12), y - 0.04, z1)], 0.17, "steel_l", 8)
    a, b = V(x - w / 2 + 0.35, y - 0.17, z0 + 0.35), V(x + w / 2 - 0.35, y - 0.17, z1 - 0.35)
    k.beam(a, b, 0.42, 0.14, (0, -1, 0), "trim_cream", 0.03)
    k.beam((a.x, a.y - 0.01, b.z), (b.x, b.y - 0.01, a.z), 0.42, 0.14, (0, -1, 0), "trim_cream", 0.03)
    k.prism(star(0.78, x=x, z=(z0 + z1) / 2), y - 0.42, y - 0.2, "gold", axis="Y", bevel=0.03)
    for z in (1.1, 4.1):
        k.box((0.8, 0.2, 0.34), (x - w / 2 + 0.2, y - 0.2, z), "steel_d", 0.04)
    k.box((0.9, 0.24, 0.3), (x + w / 2 - 0.25, y - 0.22, 2.7), "steel_d", 0.04)     # the latch and its rope
    k.tube([(x + w / 2 - 0.5, y - 0.4, 2.7), (x + w / 2 - 0.55, y - 0.44, 2.0), (x + w / 2 - 0.45, y - 0.4, 1.5)], 0.075, "rope", 6)


def pennant(k, x, y, z0, z1, key, side):
    k.tube([(x, y, z0), (x, y, z1)], [0.13, 0.09], "trim_cream", 8)
    BL.dot(k, (x, y, z1 + 0.1), 0.2, "gold", 8)
    rows = []
    for i in range(7):                                       # the cloth, narrowing and waving
        t = i / 6
        h, cx = 0.72 * (1 - t) + 0.02, x + side * (0.08 + 2.7 * t)
        cy, cz = y + 0.2 * math.sin(t * 5.2) * t ** 0.5, z1 - 0.95 - 0.18 * t
        rows.append([V(cx, cy - 0.05, cz - h), V(cx, cy + 0.05, cz - h), V(cx, cy + 0.05, cz + h), V(cx, cy - 0.05, cz + h)])
    k.loft(rows, key)


def speaker(k, x, y, z, side):
    """A brass horn loudspeaker."""
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(side * 0.4, 4, "Z") @ Matrix.Rotation(math.pi / 2 - 0.1, 4, "X")
    k.lathe([(0.2, -0.75), (0.2, -0.3), (0.16, 0.0), (0.3, 0.5), (0.66, 0.95), (0.72, 1.0), (0.6, 0.94), (0.22, 0.45), (0, 0.3)], 14, "brassy", M=M)
    k.tube([(x, y, z - 0.75), (x, y, z)], 0.09, "steel_d", 6)


def chutes(s):
    k, w, d = s.k, CHUTE_W, CHUTE_D
    hw, inner = w / 2, 2.8
    # Front: two gates, and boards with a steer's skull between them
    for x in (-hw, -inner, inner, hw):
        post(k, x, 0, DECK + 2.6 if abs(x) == hw else DECK - 0.2, 0.7)
    for e in (-1, 1):
        gate(k, e * (hw + inner) / 2, hw - inner - 0.7)
    k.box((inner * 2 - 0.6, 0.24, 4.7), (0, 0, 2.6), "oak_v", 0.04)
    k.loft([[V(x, y, z) for x, y in ((-a, -0.1), (-a * 0.7, -0.5), (a * 0.7, -0.5), (a, -0.1))]
            for z, a in ((1.1, 0.3), (1.5, 0.4), (2.1, 0.48), (2.8, 0.8), (3.35, 0.78), (3.6, 0.45))], "cow_white", bevel=0.05)
    BL.horn(k, [(0.55, -0.3, 3.2), (1.2, -0.32, 3.22), (1.95, -0.36, 3.5), (2.3, -0.4, 4.2)], 0.25, "horn", "horn_tip", 0.72)
    for e in (-1, 1):
        BL.dot(k, (e * 0.42, -0.47, 2.72), 0.16, "socket", 8)
        BL.dot(k, (e * 0.14, -0.5, 1.35), 0.08, "socket", 6)
    # Deck, legs and the boards round it
    k.box((w + 0.9, d + 0.6, 0.3), (0, d / 2, DECK - 0.15), "deck", 0.05)
    k.box((w + 1.0, 0.24, 0.62), (0, -0.4, DECK - 0.3), "trim_cream", 0.05)
    for x in (-hw, -inner, inner, hw):
        k.box((0.7, 0.7, DECK - 0.3), (x, d, (DECK - 0.3) / 2), "timber_v", 0.06)
    for e in (-1, 1):
        for z in (0.95, 2.2, 3.45):
            k.beam((e * hw, 0, z), (e * hw, d, z), 0.6, 0.2, (1, 0, 0), "ring_oak", 0.05)
    for z in (0.95, 2.2, 3.45):
        k.box((w, 0.2, 0.6), (0, d, z), "ring_oak", 0.05)
    # Railing on the deck; it leaves a gap at the back left for the stairs
    def railing(p, q, n, skip=()):
        p, q = V(*p), V(*q)
        nrm = V(-(q - p).y, (q - p).x, 0)
        for i in range(n + 1):
            if i in skip:                                    # a post is there already
                continue
            c = p.lerp(q, i / n)
            k.box((0.32, 0.32, 2.5), (c.x, c.y, DECK + 1.25), "timber_v", 0.04)
        k.beam((p.x, p.y, DECK + 2.5), (q.x, q.y, DECK + 2.5), 0.24, 0.42, nrm, "trim_cream", 0.05)
        k.beam((p.x, p.y, DECK + 1.3), (q.x, q.y, DECK + 1.3), 0.34, 0.16, nrm, "ring_oak", 0.03)
    for e in (-1, 1):
        railing((e * hw, 0, 0), (e * 3.2, 0, 0), 2, (0, 2))
        railing((e * hw, 0, 0), (e * hw, d, 0), 3, (0,))
        fan(k, e * (hw + 3.2) / 2, 0, DECK + 2.36, 1.75, 0.5)
    railing((-hw, d, 0), (-1.8, d, 0), 2, (0,))
    railing((0.75, d, 0), (hw, d, 0), 3, (3,))
    # The announcer's booth
    bw, y0, y1, z = 3.0, -0.1, 4.0, DECK
    for x in (-bw, bw):
        for y in (y0, y1):
            k.box((0.46, 0.46, 6.8), (x, y, z + 3.4), "trim_cream", 0.05)
    k.box((bw * 2, 0.26, 2.6), (0, y0, z + 1.3), "booth_red", 0.03)
    for x in (-bw, bw):
        k.box((0.26, y1 - y0, 2.6), (x, (y0 + y1) / 2, z + 1.3), "booth_red", 0.03)
    k.box((bw * 2 + 0.7, 1.0, 0.24), (0, y0 - 0.1, z + 2.7), "ring_oak", 0.05)                # counter
    fan(k, 0, y0 - 0.2, z + 2.5, 1.9, 0.2, 12)
    k.lathe([(0.3, 0), (0.3, 0.1), (0.07, 0.16), (0.07, 0.9), (0.2, 0.95), (0.24, 1.2), (0.16, 1.45), (0, 1.52)], 10, "steel_l", at=(0.9, y0, z + 2.8))
    k.box((bw * 2 + 0.2, 0.3, 0.4), (0, y0, z + 5.0), "trim_cream", 0.05)
    s.part("Sign").box((bw * 2 + 0.6, 0.26, 1.35), (0, y0 - 0.42, z + 5.75), "oak", 0.03)
    for zz in (z + 4.98, z + 6.52):
        k.box((bw * 2 + 1.1, 0.44, 0.24), (0, y0 - 0.42, zz), "timber", 0.05)
    for x in (-bw - 0.42, bw + 0.42):
        k.box((0.26, 0.46, 1.78), (x, y0 - 0.42, z + 5.75), "timber_v", 0.05)
    ym, hy, top = (y0 + y1) / 2, (y1 - y0) / 2 + 0.75, z + 8.95                                # roof, ridge along X
    for x in (-bw, bw):
        k.prism([(y0 - 0.2, z + 6.7), (y1 + 0.2, z + 6.7), (ym, top - 0.25)], x - 0.13, x + 0.13, "booth_red", axis="X")
    for e in (-1, 1):
        k.beam((0, ym + e * hy, z + 6.95), (0, ym - e * 0.08, top + 0.1), bw * 2 + 1.7, 0.28, (0, e * 0.6, 0.8), "shingle_teal", 0.05)
    k.tube([(-bw - 0.95, ym, top + 0.08), (bw + 0.95, ym, top + 0.08)], 0.2, "timber", 8)
    for e in (-1, 1):
        speaker(k, e * (bw + 0.75), y0 + 0.4, z + 3.9, e)
        k.beam((e * bw, y0 + 0.4, z + 3.15), (e * (bw + 0.85), y0 + 0.4, z + 3.15), 0.14, 0.14, (0, 1, 0), "steel_d", 0.02)
        pennant(k, e * hw, 0, DECK + 2.7, DECK + 8.6, "flag_red" if e < 0 else "flag_blue", e)
    # Stairs along the back, up to the gap in the railing
    x0, x1, n = 8.2, 0.9, 7
    for y in (d + 0.5, d + 2.6):
        k.beam((x0 + 0.5, y, 0.1), (x1 - 0.1, y, DECK - 0.25), 0.62, 0.2, (0, 1, 0), "timber", 0.04)
    for i in range(n):
        t = (i + 0.5) / n
        k.box((1.0, 2.2, 0.22), (x0 + (x1 - x0) * t, d + 1.55, DECK * (i + 1) / (n + 1)), "ring_oak", 0.04)
    k.box((2.9, 2.5, 0.3), (-0.5, d + 1.5, DECK - 0.15), "deck", 0.05)                          # landing
    for x in (-1.8, 0.75):
        k.box((0.4, 0.4, DECK - 0.3), (x, d + 2.55, (DECK - 0.3) / 2), "timber_v", 0.05)
    k.box((0.3, 0.3, 2.6), (-1.8, d + 2.55, DECK + 1.3), "timber_v", 0.04)
    k.box((0.3, 0.3, 2.6), (0.75, d + 2.55, DECK + 1.3), "timber_v", 0.04)
    k.box((0.3, 0.3, 2.9), (x0 + 0.2, d + 2.6, 1.45), "timber_v", 0.04)
    k.box((2.8, 0.36, 0.24), (-0.52, d + 2.55, DECK + 2.55), "trim_cream", 0.04)
    k.box((0.36, 2.5, 0.24), (-1.8, d + 1.35, DECK + 2.55), "trim_cream", 0.04)
    k.beam((0.75, d + 2.57, DECK + 2.5), (x0 + 0.2, d + 2.6, 2.85), 0.24, 0.32, (0, 1, 0), "trim_cream", 0.04)


def stand(s):
    """Three rows to watch from. The front is the lowest row."""
    k, w = s.k, 13.0
    for x in (-w / 2 + 0.4, 0, w / 2 - 0.4):
        for z, y in ROWS:
            k.box((0.4, 0.4, z - 0.1), (x, y + 0.15, z / 2 - 0.05), "timber_v", 0.05)
            k.box((0.3, 1.5, 0.3), (x, y + 0.4, z - 0.25), "timber", 0.04)
        k.beam((x, -0.4, 0.3), (x, ROWS[2][1] + 1.0, 0.3), 0.34, 0.3, (1, 0, 0), "timber", 0.04)
        k.box((0.4, 0.4, 6.3), (x, ROWS[2][1] + 1.3, 3.15), "timber_v", 0.05)
        k.beam((x, 0.4, 0.5), (x, ROWS[2][1] + 1.2, 3.6), 0.3, 0.2, (1, 0, 0), "timber", 0.04)
    for i, (z, y) in enumerate(ROWS):
        k.box((w, 1.25, 0.24), (0, y + 0.1, z), "ring_oak", 0.05)                              # bench
        k.box((w, 0.2, 0.42), (0, y - 0.5, z - 0.12), "flag_red" if i % 2 == 0 else "trim_cream", 0.04)
        if i:
            k.box((w, 0.95, 0.2), (0, y - 0.95, z - 1.3), "deck", 0.04)                         # where the feet go
    yb = ROWS[2][1] + 1.3
    for z in (5.0, 6.15):
        k.box((w, 0.24, 0.46), (0, yb, z), "ring_oak" if z < 6 else "trim_cream", 0.05)
    for x in (-w / 4 - 0.05, w / 4 + 0.05):
        fan(k, x, yb, 6.02, 1.75, 0.5)
    M = Matrix.Translation((-4.4, ROWS[2][1] + 0.1, ROWS[2][0] + 0.12)) @ Matrix.Rotation(0.35, 4, "Z")          # somebody's things
    k.box((1.5, 0.8, 0.7), (0, 0, 0.35), "hay", 0.1, M=M)
    k.lathe([(0.3, 0), (0.42, 0.75), (0.36, 0.72), (0.27, 0.1), (0, 0.1)], 10, "flag_blue", at=(3.6, ROWS[1][1] + 0.1, ROWS[1][0] + 0.12))


MODELS = {"BullRing_Banner": banner, "BullRing_Chutes": chutes, "BullRing_Rail": rail, "BullRing_Stand": stand, "BullRing_Wing": wing}
SHIFT = {}                    # model: how far its own origin is from the middle of its footprint


def build_model(_pack, name):
    """Like world1_packs.build_model, but centred on the footprint."""
    site = P.Site(1300 + list(MODELS).index(name[3:]) * 7)
    MODELS[name[3:]](site)
    parts = {n: kit.to_object(n) for n, kit in site.kits.items()}
    pts = [v.co for o in parts.values() for v in o.data.vertices]
    mid = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(2)]
    SHIFT[name] = mid
    for part, o in parts.items():
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
        o.data.transform(Matrix.Translation((-mid[0], -mid[1], 0)))
        o.name = o.data.name = "%s__%s" % (name, part)
    return parts, {"W1_BullRing_Chutes": 0.75, "W1_BullRing_Stand": 0.8, "W1_BullRing_Banner": 1.15}.get(name, 1.1)


# ---------------------------------------------------------------------------
# Pictures: the whole yard, laid out as the game does
# ---------------------------------------------------------------------------
def number(name):
    """A plain number from TrainingLayout.luau."""
    return float(re.search(r"TrainingLayout\.%s = (-?[\d.]+)" % name, open(LAYOUT).read()).group(1))


GAME = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # game (x, y, z) to Blender (-x, z, y); its own inverse


def frame(x, z, yaw):
    """CFrame.new(x, 0, z) * CFrame.Angles(0, yaw, 0)"""
    return Matrix.Translation((x, 0, z)) @ Matrix.Rotation(yaw, 4, "Y")


def spots():
    """The same sums as TrainingLayout.ring(): (model, frame in the yard) for every piece."""
    r, z0, post_x = number("RING_RADIUS"), number("RING_FRONT"), number("RING_ARCH_HALF")
    count = int(number("RING_RAILS"))
    out = []
    corner = math.sqrt(r * r - z0 * z0)
    a0 = math.atan2(corner, -z0)                              # from the front, where the arch is
    a1 = math.pi - math.asin(CHUTE_W / 2 / r)
    for side in (1, -1):
        out.append(("Wing", frame(side * (post_x + corner) / 2, z0, 0)))
        for i in range(count):
            p, q = (V(math.sin(a) * r * side, 0, -math.cos(a) * r) for a in (a0 + (a1 - a0) * i / count, a0 + (a1 - a0) * (i + 1) / count))
            c, d = (p + q) / 2, (p - q).normalized()          # its own post stands at p
            out.append(("Banner" if i % 2 else "Rail", frame(c.x, c.z, math.atan2(-d.z, d.x))))
        a = math.radians(number("STAND_ANGLE")) * side
        q = number("STAND_DISTANCE")
        out.append(("Stand", frame(math.sin(a) * q, -math.cos(a) * q, -a + math.pi)))
    out.append(("Chutes", frame(0, number("CHUTES_Z"), 0)))
    return out


BULLS = [((-14.5, 6), -18), ((0, 13), 0), ((14.5, 6), 18)]


def yard(tiers=(3, 4, 5)):
    """Everything in the yard as Blender objects on the finished packs."""
    models = BL.load()
    path = os.path.join(WP.OUT, "W1Pack_BullRing.glb")
    bpy.ops.import_scene.gltf(filepath=path)
    for o in [o for o in bpy.context.scene.objects if o.name.startswith("W1_BullRing_")]:
        model, part = o.name.split("__")
        models.setdefault(model, {})[part] = o
    for name, parts in models.items():
        if "BullRing" in name:
            pts = [o.matrix_world @ v.co for o in parts.values() for v in o.data.vertices]
            m = Matrix.Translation((-(min(p.x for p in pts) + max(p.x for p in pts)) / 2, -(min(p.y for p in pts) + max(p.y for p in pts)) / 2, 0))
            for o in parts.values():
                o.data.transform(m @ o.matrix_world)
                o.matrix_world = Matrix.Identity(4)
        for o in parts.values():
            o.hide_render = True

    def put(name, cf):
        for o in models[name].values():
            c = bpy.data.objects.new(o.name + "_c", o.data)
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = GAME @ cf @ GAME
    for name, cf in spots():
        put("W1_BullRing_" + name, cf)
    put("W1_Bull_Arch", frame(0, -21, 0))
    for ((x, z), turn), tier in zip(BULLS, tiers):
        pad = frame(x, z, math.radians(turn))
        put("W1_Bull_" + BL.ORDER[tier - 1], pad)
        put("W1_Bull_Console", pad @ Matrix.Translation((-5, 0, -6.6)))
    # The dirt the game paints inside the fence
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=number("RING_RADIUS"), fill_type="NGON", location=(0, 0, 0.03))
    m = bpy.data.materials.new("dirt")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SA.srgb((206, 172, 124))
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
    bpy.context.object.data.materials.append(m)


def write(text, at, turn, size, color):
    """A stand-in for the SurfaceGui text."""
    c = bpy.data.curves.new("text", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.extrude = text, size, "CENTER", "CENTER", 0.01
    o = bpy.data.objects.new("text", c)
    bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
    m = bpy.data.materials.new("ink")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SA.srgb(color)
    o.data.materials.append(m)


# The ride camera of client/Training/BullGame.luau
EYE, AIM, PAN = V(6, 7.4, -13.5), V(0, 4.7, -0.3), math.radians(19)


def ride_eye(bull, turn=0.0):
    (x, z), yaw = BULLS[bull]
    pad = frame(x, z, math.radians(yaw))
    eye = Matrix.Rotation(turn, 4, "Y") @ EYE.lerp(AIM, 0.05)
    return GAME @ pad @ eye, GAME @ pad @ AIM


def lens(fov, w, h):
    """Blender's lens for Roblox's up-and-down field of view."""
    return 36 / (2 * math.tan(math.radians(fov) / 2) * w / h)


def preview():
    out = "/tmp/w1draft" if WP.DRAFT else SA.PREV
    T.clear_scene()
    full = (900, 500) if WP.DRAFT else (1800, 1000)
    SA.setup_preview_scene(full, 12 if WP.DRAFT else 24)
    bpy.context.scene.render.threads = 4
    yard()
    write("BUCKING BULLS", (0, -21.76, 9.9), 0, 1.15, (74, 44, 28))
    write("RODEO", (0, number("CHUTES_Z") - 4.63 - 0.68, DECK + 5.75), 0, 1.05, (74, 44, 28))
    B.figure(3.2, -26)
    B.figure(-4.6, -11)
    shots = {"bull_ring": ((-24, -58, 30), (0, 1, 1.5), lens(46, *full)), "bull_ring_entrance": ((5, -47, 7.5), (0, 0, 5.2), lens(60, *full)),
             "bull_ring_chutes": ((9, -6, 8), (0, 26, 6.0), lens(60, *full)), "bull_ring_stand": ((31, -15, 13), (25, 16, 2.5), lens(56, *full)),
             "bull_ring_back": ((-19, 50, 17), (0, 27, 4), lens(56, *full))}
    for i in range(3):
        shots["bull_ring_ride%d" % (i + 1)] = (*ride_eye(i), lens(70, *full))
    only = sys.argv[sys.argv.index("--shots") + 1].split(",") if "--shots" in sys.argv else shots
    for name in only:
        SA.render(os.path.join(out, name + ".png"), *shots[name])


P.ZONES["BullRing"] = WP.PROPS["BullRing"] = MODELS
WP.build_model = build_model


def main():
    if "--only-preview" not in sys.argv:
        WP.build_pack("BullRing")
        WP.check("BullRing")
        for name, mid in SHIFT.items():
            print("SHIFT %-20s x %.3f  y %.3f" % (name, *mid))
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
