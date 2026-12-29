"""World 2, Zone 3: The Breakthrough. The shapes behind W2Pack_Zone3, Zone3Wall and Zone3Wild.

The miners dug until they hit a wall nobody had built for them: huge old blocks with animals carved in them that no one had ever
seen. They broke through, and green light came out. Near the gate it is still the mine (drill, rails, scaffolds); beyond the
broken wall it is the lost world, with tree ferns, amber, sunstones in the roof and tracks far too big for any farm animal.

Same rules as world1_props.py: a builder gets a Site, front faces -Y, base at z = 0, 1 unit = 1 stud.
Nothing here has clusters of holes, spots or small round things: carvings are raised, tracks are flat, crystals few and large.
"""
import math

import bmesh
from mathutils import Matrix, Vector

import buildings as B
import trees as T
import world1_jungle_props as JP
import world1_jungle_textures as JTX
import world1_jungle_trees as JWT
import world1_props as P
import world1_savannah_props as SP

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar, lash, FRONT = P.sm, P.sol, JP.polar, JP.lash, SP.FRONT
MOSS = dict(g0=(84, 140, 66), g1=(146, 192, 86))
B.PAINTS.update({
    "break_rock": ("sunrock", dict(c0=(108, 88, 82), c1=(172, 146, 124), band=(96, 78, 76), moss=0.80, **MOSS)),
    "break_rock_bare": ("sunrock", dict(c0=(112, 92, 84), c1=(178, 152, 130), band=(100, 82, 78), moss=1.9, **MOSS)),
    "break_block": ("ruin", dict(c0=(160, 134, 108), c1=(218, 192, 154), moss=0.90)),
    "break_block_b": ("ruin", dict(c0=(142, 126, 118), c1=(200, 182, 164), moss=0.90)),
    "break_fresh": ("ruin", dict(c0=(202, 162, 120), c1=(240, 210, 168), moss=1.9)),
    "break_panel": sol((112, 92, 84), (150, 126, 110), 0.4),
    "break_gold": sol((214, 158, 74), (246, 202, 116), 0.5), "break_teal": sol((58, 130, 124), (104, 180, 164), 0.5),
    "break_red": sol((172, 74, 54), (206, 102, 74), 0.5),
    "break_timber": ("planks", dict(c0=(146, 102, 68), c1=(182, 134, 90), w=5.0, mode="h", gap=(100, 70, 48), grain=1.0)),
    "break_timber_v": ("planks", dict(c0=(146, 102, 68), c1=(182, 134, 90), w=5.0, mode="v", gap=(100, 70, 48), grain=1.0)),
    "break_deck": ("planks", dict(c0=(154, 110, 72), c1=(196, 146, 98), w=1.1, mode="y", gap=(100, 70, 48), grain=0.7)),
    "break_iron": sol((78, 84, 98), (118, 124, 138), 0.5), "break_steel": sol((146, 154, 164), (204, 210, 214), 0.4),
    "break_rust": sol((156, 82, 54), (192, 110, 74), 0.6), "break_brass": sol((196, 148, 68), (238, 196, 110), 0.5),
    "break_paint": sol((206, 128, 48), (238, 168, 80), 0.4), "break_paint_dark": sol((60, 118, 124), (92, 152, 154), 0.4),
    "break_sign": sol((232, 178, 66), (252, 210, 104), 0.4), "break_ink": sol((58, 46, 44), (84, 68, 62), 0.6),
    "break_tarp": ("planks", dict(c0=(206, 184, 138), c1=(238, 220, 178), w=2.6, mode="v", gap=(176, 150, 106), grain=0.4)),
    "break_bone": sol((222, 204, 170), (252, 242, 216), 0.5),
    "break_slab": ("sunrock", dict(c0=(118, 96, 84), c1=(168, 140, 116), band=(106, 86, 78), moss=1.9, **MOSS)),
    "break_bark": ("rootbark", dict(c0=(108, 76, 54), c1=(170, 126, 88))), "break_bark_old": ("log", dict(c0=(122, 92, 72), c1=(178, 142, 108))),
    "break_wood_end": sol((204, 160, 108), (236, 198, 144), 0.5),
    "break_stem": sol((86, 146, 78), (136, 190, 96), 0.4), "break_stem_dark": sol((60, 108, 66), (84, 134, 78), 0.4),
    "break_amber": sol((222, 132, 36), (255, 200, 92), 0.25),
    "break_earth": sol((150, 116, 86), (180, 146, 112), 0.4),
    "break_track": sol((146, 112, 82), (164, 128, 96), 0.3),
    "break_paper": sol((232, 216, 176), (250, 240, 208), 0.5), "break_rope": sol((196, 164, 112), (224, 198, 148), 0.8),
    "break_glow": sol((255, 206, 134), (255, 224, 164), 0.4),
})
B.FINISH.update(break_amber=dict(ao_amt=0.2, edge_amt=0.55), break_glow=dict(ao_amt=0.0, edge_amt=0.0), break_track=dict(ao_amt=0.0, edge_amt=0.0), break_ink=dict(edge_amt=0.0))


# ---------------------------------------------------------------------------
# Pieces used in many places
# ---------------------------------------------------------------------------

# Outlines of the carved animals, looking left, about 10 wide with their feet at 0: (body, pieces that stand behind it)
SAUROPOD = ([(-5.0, 4.75), (-4.75, 5.2), (-4.2, 5.25), (-3.75, 4.8), (-3.2, 3.7), (-2.4, 2.95), (-1.2, 2.95), (0.2, 3.1), (1.5, 2.7), (2.8, 1.9), (4.0, 1.4), (5.3, 1.2), (5.3, 1.0),
             (4.0, 0.95), (2.9, 1.15), (2.25, 1.0), (2.2, 0), (1.3, 0), (1.2, 0.95), (0.4, 0.85), (-0.7, 0.95), (-0.75, 0), (-1.65, 0), (-1.75, 1.35), (-2.6, 1.8), (-3.5, 3.0), (-4.1, 4.3), (-4.8, 4.4)],
            [[(0.3, 1.2), (0.25, 0.1), (0.9, 0.1), (1.0, 1.2)], [(-2.6, 1.7), (-2.7, 0.1), (-2.0, 0.1), (-1.7, 1.5)]])
THEROPOD = ([(-4.3, 4.0), (-4.2, 4.6), (-3.2, 5.05), (-2.3, 4.85), (-1.7, 4.1), (-0.7, 3.6), (0.6, 3.45), (2.4, 3.3), (4.9, 3.9), (4.95, 3.65), (2.8, 2.5), (1.7, 2.1), (1.75, 1.35), (1.2, 0.95), (1.25, 0.3), (1.25, 0),
             (0.0, 0), (0.0, 0.25), (0.55, 0.45), (0.45, 1.1), (-0.1, 1.75), (-1.0, 2.0), (-1.7, 2.6), (-2.2, 3.35), (-2.6, 3.55), (-4.1, 3.6)],
            [[(0.6, 2.2), (1.9, 1.5), (2.9, 1.25), (2.7, 0.3), (2.0, 0.25), (2.0, 0), (3.3, 0), (3.6, 1.5), (2.4, 2.6)], [(-1.2, 2.6), (-1.9, 2.0), (-2.5, 2.1), (-2.5, 1.8), (-1.8, 1.55), (-0.8, 2.1)]])
CERATOPS = ([(-4.3, 1.35), (-4.4, 1.95), (-4.35, 2.75), (-3.85, 2.25), (-3.4, 2.55), (-4.3, 4.1), (-2.75, 3.25), (-2.3, 4.1), (-1.5, 4.3), (-1.2, 3.35), (0.0, 3.5), (1.4, 3.3), (2.6, 2.5), (4.5, 1.5), (4.5, 1.25),
             (2.8, 1.5), (2.65, 1.0), (2.65, 0), (1.7, 0), (1.6, 0.95), (0.5, 0.85), (-0.6, 0.9), (-0.7, 0), (-1.65, 0), (-1.75, 1.15), (-2.6, 1.3), (-3.5, 1.0)],
            [[(0.7, 1.2), (0.7, 0.1), (1.35, 0.1), (1.5, 1.2)], [(-2.5, 1.4), (-2.5, 0.1), (-1.9, 0.1), (-1.6, 1.4)]])


def carving(k, animal, at, u, key, back=None, flip=1, out=0.55):
    """An animal in raised relief on a wall that faces -Y; `at` is the ground under its middle."""
    body, behind = animal
    M = Matrix.Translation(at)
    for pts, d, kk in [(b, out * 0.55, back or key) for b in behind] + [(body, out, key)]:
        k.prism([(flip * x * u, z * u) for x, z in pts], -d, 0.3, kk, axis="Y", bevel=0.05 * u, M=M)


def rock(s, size, at, key="break_rock", yaw=None, tilt=0.0, bevel=0.09, kit=None):
    """Site.rock, but safe after bevels: Blender may slip a rock's faces in between older ones, and those would get its paint."""
    k = kit or s.k
    old = [(f, f.material_index) for f in k.bm.faces]
    s.rock(size, at, key, yaw=yaw, tilt=tilt, bevel=bevel, kit=k)
    new, i = set(k.bm.faces) - {f for f, _ in old}, k.mi(key)
    for f in new:
        f.material_index = i
    for f, m in old:
        f.material_index = m


def fern(s, at, n, L, w, up=1.25, droop=0.72, cell="fern", inner=0):
    """Fronds arching out of one point."""
    rings = [(n, L, w, up, droop, 0.14)]
    if inner:
        rings.append((inner, L * 0.86, w * 0.9, up * 2.4, droop * 0.8, 0.12))
    steps = (0, 0.2, 0.42, 0.63, 0.83, 1.0) if L > 5.5 else (0, 0.3, 0.64, 1.0)
    JWT.crown(s.g, at, rings, cell, T.Canopy(Vector(at) - UP * L * 0.3, V(L, L, L * 0.8)), steps)


def lantern(s, x, y, z, r=0.62, hang=0.0):
    """A miner's lantern: z is its foot. Its glass is the glowing part."""
    k = s.k
    k.lathe([(r * 1.15, 0), (r * 1.15, r * 0.3), (r * 0.8, r * 0.45)], 10, "break_brass", at=(x, y, z))
    s.part("Glow").lathe([(r * 0.72, r * 0.42), (r * 0.92, r * 1.1), (r * 0.72, r * 1.95)], 10, "break_glow", at=(x, y, z))
    for i in range(4):
        d = polar(i * TAU / 4 + 0.4, r * 1.02)
        k.tube([(x + d.x, y + d.y, z + r * 0.25), (x + d.x, y + d.y, z + r * 2.0)], r * 0.08, "break_iron", 4)
    k.lathe([(r * 1.2, r * 1.9), (r * 0.85, r * 2.3), (r * 0.35, r * 2.7), (0, r * 2.75)], 10, "break_brass", at=(x, y, z))
    top = z + r * 2.7
    k.tube([(x - r * 0.45, y, top - 0.05), (x - r * 0.3, y, top + r * 0.5), (x + r * 0.3, y, top + r * 0.5), (x + r * 0.45, y, top - 0.05)], r * 0.08, "break_iron", 4)
    if hang:
        k.tube([(x, y, top + r * 0.45), (x, y, top + r * 0.45 + hang)], 0.07, "break_iron", 4)


def ladder(k, x, y0, z0, y1, z1, w=1.5, step=1.15):
    n = max(2, round((z1 - z0) / step))
    for e in (-1, 1):
        k.beam((x + e * w / 2, y0, z0), (x + e * w / 2, y1, z1 + 0.9), 0.26, 0.3, (0, -1, 0), "break_timber_v", 0.04)
    for i in range(n):
        t = (i + 0.7) / n
        y, z = y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
        k.beam((x - w / 2, y, z), (x + w / 2, y, z), 0.2, 0.2, (0, 0, 1), "break_timber", 0.02)


def pick(k, foot, head, r=0.13, side=V(1, 0, 0)):
    """A pickaxe from the end of its handle to its iron."""
    foot, head = Vector(foot), Vector(head)
    d = (head - foot).normalized()
    k.tube([foot, head + d * 0.25], r, "break_timber_v", 6)
    side = (Vector(side) - d * Vector(side).dot(d)).normalized()
    k.tube(sm([head - side * 1.5 - d * 0.55, head, head + side * 1.5 - d * 0.55]), [0.05, 0.12, 0.17, 0.22, 0.17, 0.12, 0.05], "break_iron", 6)


def masonry(s, x0, x1, top, gap=lambda z: 0.0, d=8.0, H=5.0, yaw=0.0):
    """Courses of big blocks from x0 to x1. top(x) is how high the wall stands there and gap(z) half the opening round x = 0."""
    k, rng, laid, old = s.k, s.rng, [], set(s.k.bm.faces)
    for row in range(12):
        z, x = row * H, x0 - (3.6 if row % 2 else 0)
        while x < x1 - 0.5:
            w = rng.uniform(6.2, 9.6)
            a, b = max(x, x0), min(x + w, x1)
            if x1 - b < 2.6:
                b = x1
            x = b
            g = gap(z + H / 2)
            broken = False
            if g > 0:                                        # cut back to the edge of the breach, a little differently for each block
                j = rng.uniform(0.0, 1.8)
                if a < 0 and b > -g - j:
                    b, broken = -g - j, True
                    if x < g:
                        x = min(x, g) if x > -g else x
                elif b > 0 and a < g + j:
                    a, broken = g + j, True
            if b - a < 1.7 or top((a + b) / 2) < z + H * 0.7:
                continue
            q = d * rng.uniform(0.94, 1.05)
            key = "break_fresh" if broken else ("break_block" if rng.random() < 0.62 else "break_block_b")
            M = Matrix.Translation(((a + b) / 2, rng.uniform(-0.18, 0.18), z + H / 2)) @ Matrix.Rotation(rng.uniform(-0.012, 0.012), 4, "Y")
            k.box((b - a - 0.14, q, H - 0.12), (0, 0, 0), key, 0.34, M=M)
            laid.append((a, b, z, z + H))

    def hidden(f):
        """A side that lies against other blocks or the ground: nobody sees it, and it would take texture from those that show."""
        n = f.normal
        if abs(n.y) > 0.1 or max(abs(n.x), abs(n.z)) < 0.95 or f.calc_area() < 6:
            return False
        c = f.calc_center_median()
        pts = [c.lerp(v.co, 0.9) + n * 0.5 for v in f.verts]
        return all(p.z < 0 or any(a < p.x < b and z0 < p.z < z1 for a, b, z0, z1 in laid) for p in pts)
    k.bm.normal_update()
    new = [f for f in k.bm.faces if f not in old]
    bmesh.ops.delete(k.bm, geom=[f for f in new if hidden(f)], context="FACES_ONLY")


# ---------------------------------------------------------------------------
# The wall
# ---------------------------------------------------------------------------

OPEN_HALF, OPEN_SPRING = 13.0, 12.0                          # the way through, which stays clear: 26 studs wide, 25 high in the middle


def crack(kit, pts, w, y=-4.75):
    """A long crack in the wall's face, wide at the hole and running out to nothing."""
    n = len(pts) - 1
    p = [V(x, 0, z) for x, z in pts]
    sides = []
    for i, q in enumerate(p):
        d = (p[min(i + 1, n)] - p[max(i - 1, 0)]).normalized()
        o = V(-d.z, 0, d.x) * (w * (1 - i / n) ** 0.8 / 2 + 0.03)
        sides.append((q + o, q - o))
    for (a, b), (c, d) in zip(sides, sides[1:]):
        kit.prism([(v.x, v.z) for v in (a, b, d, c)], y, -3.6, "break_glow", axis="Y")


def breach(s):
    """The landmark: the old wall and the ragged hole the miners blew in it. It is narrow and deep, so the lost world shows only as a
    bright green light until you squeeze through; pale raw stone all round it and glowing cracks in the wall point to it from afar."""
    k, rng = s.k, s.rng
    top = lambda x: 46 - 0.0035 * x * x - (5 if x > 27 else 0) - (4 if -20 < x < -9 else 0)
    gap = lambda z: 15.0 * math.sqrt(max(0.0, 1 - (max(0, z - OPEN_SPRING) / 15.5) ** 2))
    masonry(s, -42, 42, top, gap)
    # the torn edge, three rows deep: raw pale chunks where it broke, bare rock behind
    H, S = OPEN_HALF, OPEN_SPRING
    for y, out, n, size, keys in ((-6.4, 2.2, 9, 5.4, ("break_fresh", "break_fresh", "break_rock_bare")), (0.5, 1.4, 8, 6.4, ("break_rock_bare",)), (7.0, 2.4, 9, 5.8, ("break_rock_bare", "break_rock"))):
        for i in range(n):
            a = math.pi * (i + 0.5 + rng.uniform(-0.12, 0.12)) / n
            r = size * rng.uniform(0.82, 1.2)
            q = H + out + rng.uniform(-0.3, 1.4)
            rock(s, (r * 1.1, 7.6, r), (-math.cos(a) * q, y, S + math.sin(a) * q - r / 2), keys[i % len(keys)], bevel=0.08)
        for e in (-1, 1):
            z = 0.0
            for h in (7.2, 6.0):
                w = rng.uniform(5.6, 7.0)
                rock(s, (w, 8.0, h), (e * (H + w / 2 + rng.uniform(0.0, 0.7)), y, z), keys[(e > 0) + (z > 0)] if len(keys) > 2 else keys[0], yaw=0.0, bevel=0.09)
                z += h - 0.8
    for v in k.bm.verts:                                      # nothing reaches into the way through
        c = v.co
        r = math.hypot(c.x, max(c.z - S, 0.0))
        if r < H:
            q = H / max(r, 1e-3)
            c.x *= q
            c.z = S + (c.z - S) * q if c.z > S else c.z
    # the cracks: the light of the lost world shines through them
    g = s.part("GlowGreen")
    for pts, w in (([(-15.5, 15.5), (-19.0, 18.6), (-20.6, 22.8), (-25.4, 25.6), (-27.0, 31.0)], 1.5), ([(-10.5, 24.6), (-12.6, 28.6), (-11.4, 32.0), (-14.8, 37.0)], 1.3),
                   ([(-1.6, 28.4), (-3.4, 31.0), (-2.2, 34.0)], 1.0), ([(9.4, 25.4), (12.8, 28.8), (12.0, 33.0), (17.4, 38.0)], 1.4), ([(15.4, 16.6), (19.4, 18.4), (21.0, 23.4), (25.8, 26.6), (26.4, 32.6)], 1.5),
                   ([(-18.6, 8.6), (-22.0, 10.8), (-25.6, 9.6), (-29.6, 12.2)], 1.1), ([(18.8, 7.6), (22.4, 9.0), (25.6, 12.4), (30.2, 12.0)], 1.1)):
        crack(g, pts, w)
    # the carvings: a hunter on the left, a horned one on the right, both looking at the opening
    for e, animal, key, u in ((-1, THEROPOD, "break_red", 1.25), (1, CERATOPS, "break_teal", 1.32)):
        k.box((13.2, 1.2, 11.2), (e * 35.2, -4.2, 21.4), "break_panel", 0.25)
        for z in (15.5, 27.3):
            k.box((14.2, 1.7, 0.95), (e * 35.2, -4.3, z), "break_gold", 0.2)
        carving(k, animal, (e * 35.2, -4.8, 17.4), u, key, flip=e)
    M = Matrix.Translation((0, -4.3, 39.4))                    # the sun over the way in
    k.lathe([(3.3, 0), (3.1, 0.6), (2.4, 0.95), (0, 1.1)], 20, "break_gold", M=M @ FRONT)
    for i in range(12):
        a = TAU * i / 12
        d, o, L = V(math.cos(a), 0, math.sin(a)), V(-math.sin(a), 0, math.cos(a)), (5.5 if i % 2 else 6.3) * (0.8 if abs(math.sin(a)) > 0.8 else 1)
        q = [d * 3.7 + o * 0.62, d * 3.7 - o * 0.62, d * L]
        k.prism([(p.x, p.z) for p in q], -0.6, 0.2, "break_red" if i % 2 else "break_gold", axis="Y", M=M)
    # props the miners set against the loose wall, with a lantern on each side of the hole
    for e in (-1, 1):
        k.beam((e * 22.6, -14.6, 0.0), (e * 21.0, -4.6, 19.0), 1.6, 1.6, (1, 0, 0), "break_timber_v", 0.16)
        k.beam((e * 29.0, -13.0, 0.0), (e * 27.6, -4.6, 13.4), 1.3, 1.3, (1, 0, 0), "break_timber_v", 0.14)
        k.beam((e * 18.6, -4.9, 19.6), (e * 30.0, -4.9, 13.2), 1.7, 1.2, (0, -1, 0), "break_timber", 0.14)
        k.box((3.2, 3.6, 1.0), (e * 22.6, -14.4, 0.5), "break_iron", 0.15)
        k.beam((e * 21.6, -8.6, 13.0), (e * 18.6, -11.4, 13.4), 0.8, 0.8, (0, 0, 1), "break_timber", 0.08)
        lantern(s, e * 18.8, -11.2, 8.6, 1.05, 1.4)
    # what the blast threw out into the mine: a fan of raw blocks on both sides, clear of the trail
    for x, y, w, d, h, a, t, key in ((-19.4, -13.2, 5.8, 4.4, 4.2, 0.5, 0.12, "break_fresh"), (18.2, -14.6, 5.2, 4.2, 4.0, -0.4, -0.10, "break_fresh"), (-26.0, -18.4, 4.4, 3.8, 3.4, 1.0, 0.2, "break_block"),
                                     (25.8, -18.0, 4.8, 3.8, 3.6, 0.7, -0.16, "break_block"), (33.2, -11.8, 6.0, 4.2, 4.0, -0.5, 0.09, "break_block"), (-34.0, -11.2, 6.2, 4.2, 4.0, 0.4, 0.09, "break_block_b")):
        k.box((w, d, h), (0, 0, 0), key, 0.3, M=Matrix.Translation((x, y, h * 0.47)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(t, 4, "Y"))
    for x, y, r in ((-37, -8.2, 5.0), (37, -8.6, 5.4), (-15.8, -17.2, 2.8), (15.2, -19.0, 2.4), (-35, 8.0, 4.8), (34, 8.4, 5.0), (-24.6, 9.2, 5.0), (25.2, 9.0, 4.6)):
        rock(s, (r * 1.3, r * 1.1, r * 0.72), (x, y, 0), "break_rock")
    for x, y, z, L in ((-38, -0.5, 40, 5.2), (-26, 0.5, 44, 4.6), (12, 0, 45, 5.0), (24, 1, 44, 4.4), (38, -0.5, 35.4, 5.2), (-40, 9.0, 0.1, 5.0), (39, 10.0, 0.1, 5.2),
                       (-17.4, 12.0, 0.1, 5.4), (17.8, 12.2, 0.1, 5.6), (-16.8, -10.6, 12.6, 3.8), (16.2, -10.4, 13.4, 3.8), (-15.4, -14.6, 0.1, 3.8), (15.0, -15.4, 0.1, 3.6)):   # green finds its way out through the hole
        fern(s, (x, y, z), 9, L, L * 0.42, inner=4)
    for x, y, z, L in ((-29.5, -4.6, 41.0, 8.0), (29.8, -4.6, 38.0, 8.6), (-40.0, -4.6, 34.0, 7.0), (-9.6, -9.6, 25.0, 6.4), (8.6, -9.8, 25.4, 5.4), (0.6, 10.2, 28.6, 5.0)):
        s.hang(x, y, z, L, 4.6)


def wall_a(s):
    """The wall goes on beside the breach: a long-neck in relief."""
    k = s.k
    masonry(s, -15, 15, lambda x: 36 - (5 if x < -8 else 0), d=7.4)
    k.box((25.0, 1.2, 14.6), (0, -3.9, 17.4), "break_panel", 0.25)
    for z in (9.7, 25.2):
        k.box((26.4, 1.7, 1.0), (0, -4.0, z), "break_gold", 0.2)
    carving(k, SAUROPOD, (-0.3, -4.5, 11.4), 2.25, "break_teal", out=0.65)
    for x, y, z, L in ((-11, 0, 30, 5.0), (3, 0.6, 35, 5.4), (11.6, -0.4, 35, 4.2), (-13, -6.4, 0.1, 4.6), (12.4, -6.2, 0.1, 4.2)):
        fern(s, (x, y, z), 9, L, L * 0.42, inner=4)
    s.hang(-5.4, -4.1, 32.4, 7.4, 4.4)
    rock(s, (5.4, 4.4, 3.2), (8.0, -6.0, 0), "break_rock")
    rock(s, (3.2, 2.8, 1.8), (4.4, -6.8, 0), "break_rock")


def wall_b(s):
    """The end of the wall, half fallen, going into the rock on its +X side."""
    k = s.k
    masonry(s, -12, 12, lambda x: 21 + (5 if x > -3 else 0) + (5 if x > 5 else 0), d=7.0)
    for x, y, w, a, t in ((-9.6, -6.6, 6.0, 0.5, 0.12), (-3.2, -7.2, 5.0, -0.3, -0.1)):
        k.box((w, 3.8, 3.8), (0, 0, 0), "break_block_b", 0.34, M=Matrix.Translation((x, y, 1.85)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(t, 4, "Y"))
    rock(s, (6.0, 5.0, 4.0), (6.4, -5.6, 0), "break_rock")
    for x, y, z, L in ((-7.6, 0, 20, 5.0), (1.2, 0, 25, 4.6), (9.0, 0.4, 30, 5.0), (1.6, -6.6, 0.1, 4.4)):
        fern(s, (x, y, z), 9, L, L * 0.42, inner=4)
    s.hang(5.6, -3.9, 27.6, 7.6, 4.4)


# ---------------------------------------------------------------------------
# What the miners left
# ---------------------------------------------------------------------------

def drill(s):
    """The steam drill that did it."""
    k = s.k
    for e in (-1, 1):                                        # frame and wheels
        k.beam((e * 2.5, -6.4, 2.7), (e * 2.5, 9.4, 2.7), 0.9, 1.1, (0, 0, 1), "break_iron", 0.1)
        for y, r in ((-3.6, 2.3), (6.4, 2.7)):
            W = Matrix.Translation((e * 3.9, y, r)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
            k.lathe([(r, -0.65), (r, 0.65), (r * 0.80, 0.65), (r * 0.80, -0.65)], 20, "break_iron", closed=True, M=W)
            k.lathe([(0.62, -0.8), (0.62, 0.8), (0.3, 0.95), (0, 0.95)], 10, "break_brass", M=W)
            for i in range(6):
                d = V(0, math.cos(i * TAU / 6), math.sin(i * TAU / 6))
                k.beam(V(e * 3.9, y, r) + d * 0.5, V(e * 3.9, y, r) + d * r * 0.84, 0.42, 0.34, (1, 0, 0), "break_rust", 0.04)
    for y, r in ((-3.6, 2.3), (6.4, 2.7)):
        k.tube([(-4.2, y, r), (4.2, y, r)], 0.32, "break_steel", 8)
    BM = Matrix.Translation((0, 0, 5.6)) @ FRONT               # the boiler, its axis along -Y
    k.lathe([(2.2, -4.6), (2.9, -4.2), (2.9, 4.6), (2.5, 5.2), (0, 5.2)], 20, "break_paint", M=BM)
    for y in (-3.8, 0.2, 4.2):
        k.lathe([(2.92, y - 0.26), (3.08, y - 0.2), (3.08, y + 0.2), (2.92, y + 0.26)], 20, "break_brass", M=BM, caps=False)
    k.box((4.6, 1.8, 4.6), (0, -5.9, 5.4), "break_iron", 0.35)      # gearbox
    CM = Matrix.Translation((0, -6.7, 5.2)) @ FRONT               # the bit
    k.lathe([(1.5, 0), (1.5, 1.0), (3.3, 1.2), (3.4, 2.0), (3.1, 2.3), (0.35, 9.6), (0, 9.9)], 20, "break_steel", M=CM)
    k.lathe([(3.36, 1.24), (3.62, 1.36), (3.62, 1.84), (3.42, 1.96)], 20, "break_rust", M=CM, caps=False)
    for j in range(2):                                       # two broad cutting ridges winding to the point
        pts, rad = [], []
        for i in range(34):
            t = i / 33
            r = 3.14 * (1 - t) + 0.30 * t
            pts.append(CM @ V(math.cos(j * math.pi + t * 9.6) * r, math.sin(j * math.pi + t * 9.6) * r, 2.4 + 7.1 * t))
            rad.append(0.40 * (1 - t) + 0.13)
        k.tube(pts, rad, "break_iron", 5)
    k.lathe([(0.85, 0), (0.7, 0.4), (0.62, 3.6), (1.05, 4.6), (1.15, 5.0), (0.8, 5.0), (0.7, 4.4)], 12, "break_iron", at=(0, -2.6, 8.2))      # chimney
    k.lathe([(0.9, 0), (0.95, 0.9), (0.5, 1.5), (0, 1.6)], 12, "break_brass", at=(0, 1.4, 8.2))
    k.box((6.2, 5.6, 0.5), (0, 7.2, 3.5), "break_deck", 0.08)       # the driver's stand
    for e in (-1, 1):
        for y in (4.9, 9.7):
            k.beam((e * 2.8, y, 3.5), (e * 2.8, y, 11.2), 0.34, 0.34, (0, 1, 0), "break_timber_v", 0.04)
        k.box((0.3, 4.6, 2.4), (e * 2.8, 7.3, 4.9), "break_paint_dark", 0.08)
        k.tube(sm([V(e * 2.3, -4.6, 7.0), V(e * 3.4, -2.6, 7.4), V(e * 3.4, 2.4, 7.2), V(e * 2.6, 4.4, 7.0)]), 0.24, "break_brass", 7)
    k.prism([(-3.7, 11.0), (3.7, 11.0), (3.4, 11.7), (0, 12.6), (-3.4, 11.7)], 4.2, 10.5, "break_paint_dark", axis="Y", bevel=0.1)
    k.box((2.8, 1.0, 2.6), (0, 5.2, 5.0), "break_iron", 0.14)
    for x, L in ((-0.8, 1.8), (0.0, 2.2), (0.8, 1.6)):
        k.tube([(x, 5.4, 6.2), (x + 0.1, 5.9, 6.2 + L)], [0.09, 0.09], "break_steel", 5)
    lantern(s, 0, -4.4, 8.7, 0.72)


def scaffold(s):
    k = s.k
    for x in (-5.4, 5.4):
        for y in (-2.4, 2.4):
            k.tube([(x, y, 0), (x * 0.99, y, 17.4)], [0.42, 0.34], "break_bark_old", 8)
            for z in (7.4, 14.6):
                lash(k, (x, y, z), (0, 0, 1), 0.54, 0.7)
    for z in (7.4, 14.6):
        for y in (-2.4, 2.4):
            k.tube([(-6.6, y * 1.12, z), (6.6, y * 1.12, z)], 0.3, "break_bark_old", 7)
        k.box((12.6, 6.0, 0.34), (0, 0, z + 0.44), "break_deck", 0.06)
        k.tube([(-5.4, 2.6, z + 2.9), (5.4, 2.6, z + 2.7)], 0.2, "break_bark_old", 6)
    k.tube([(-5.4, 2.8, 0.6), (5.4, 2.8, 7.0)], 0.22, "break_bark_old", 6)
    k.tube([(5.4, 2.8, 7.8), (-5.4, 2.8, 14.2)], 0.22, "break_bark_old", 6)
    ladder(k, -2.8, -4.6, 0, -3.1, 8.0)
    ladder(k, 2.6, -1.9, 7.9, -1.0, 15.0)
    k.beam((4.6, 0, 16.4), (9.4, 0, 18.6), 0.5, 0.5, (0, 1, 0), "break_timber", 0.06)        # hoist
    k.lathe([(0.7, -0.2), (0.5, 0), (0.7, 0.2)], 12, "break_iron", M=Matrix.Translation((9.1, 0, 17.8)) @ FRONT)
    k.tube([(9.6, 0, 17.8), (9.6, 0, 5.4)], 0.1, "break_rope", 5)
    k.lathe([(0.9, 0), (1.25, 1.9), (1.1, 1.9), (0.85, 0.4), (0, 0.4)], 12, "break_timber_v", at=(9.6, 0, 3.0))
    k.lathe([(1.12, 1.2), (1.22, 1.25), (1.24, 1.5), (1.16, 1.55)], 12, "break_iron", at=(9.6, 0, 3.0), caps=False)
    k.tube([(8.5, 0, 4.8), (9.6, 0, 5.8), (10.7, 0, 4.8)], 0.07, "break_iron", 4)
    lantern(s, -4.2, -1.6, 8.0, 0.62)
    k.box((2.4, 1.8, 1.6), (3.2, 1.0, 8.6), "break_timber", 0.1, rz=0.2)


def rubble(s):
    """Blocks out of the wall, and the tools they were left with."""
    k = s.k
    for x, y, z, w, d, h, a, t in ((-2.6, 0.6, 1.9, 6.4, 4.4, 4.0, 0.25, 0.08), (3.8, -0.4, 1.7, 5.4, 4.2, 3.6, -0.5, -0.10), (0.6, 1.0, 5.0, 5.6, 4.0, 3.4, 0.7, 0.16), (-0.6, -3.6, 1.1, 3.0, 2.6, 2.4, -0.2, 0.2)):
        k.box((w, d, h), (0, 0, 0), "break_block" if x < 1 else "break_block_b", 0.32, M=Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(t, 4, "Y"))
    rock(s, (3.6, 3.0, 2.0), (6.6, 2.0, 0), "break_rock")
    rock(s, (2.6, 2.2, 1.4), (-6.0, -1.8, 0), "break_rock")
    pick(k, (3.6, -5.2, 0.1), (3.0, -2.5, 4.9))
    fern(s, (-5.0, 2.6, 0.1), 8, 3.8, 1.6, inner=3)


def blastbox(s):
    """The box with the plunger, its wire and three kegs."""
    k = s.k

    def keg(x, y, r, h, M=None):
        k.lathe([(r * 0.82, 0), (r * 0.98, h * 0.25), (r * 1.04, h * 0.5), (r * 0.98, h * 0.75), (r * 0.82, h), (r * 0.72, h), (r * 0.72, h - 0.12), (0, h - 0.12)], 14, "break_red", at=(x, y, 0) if M is None else (0, 0, 0), M=M)
        for t in (0.2, 0.8):
            k.lathe([(r * 0.95, h * t - 0.16), (r * 1.06, h * t - 0.12), (r * 1.06, h * t + 0.12), (r * 0.95, h * t + 0.16)], 14, "break_iron", at=(x, y, 0) if M is None else (0, 0, 0), M=M, caps=False)
    keg(-3.0, 0.8, 1.4, 3.4)
    keg(-0.1, 1.4, 1.4, 3.4)
    keg(0, 0, 1.35, 3.2, Matrix.Translation((-3.4, -2.4, 1.4)) @ Matrix.Rotation(0.3, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    k.box((2.4, 1.8, 2.2), (3.4, -0.8, 1.1), "break_timber", 0.12)
    for x in (2.5, 4.3):
        k.box((0.24, 1.9, 2.3), (x, -0.8, 1.12), "break_iron", 0.05)
    k.tube([(3.4, -0.8, 2.1), (3.4, -0.8, 4.4)], 0.14, "break_steel", 7)
    k.tube([(2.4, -0.8, 4.4), (4.4, -0.8, 4.4)], 0.2, "break_timber", 8)
    k.lathe([(0.85, -0.7), (0.85, 0.7), (0.4, 0.7), (0.4, -0.7)], 16, "break_rope", closed=True, M=Matrix.Translation((4.2, 1.8, 0.88)) @ FRONT)
    k.tube(sm([V(4.0, 1.2, 0.3), V(2.6, 2.4, 0.12), V(1.6, -0.6, 0.12), V(2.3, -0.9, 0.5)]), 0.08, "break_ink", 5)


def railend(s):
    """Where the rails stop: a buffer, and a tipper full of broken wall."""
    k, rng = s.k, s.rng
    for i in range(6):
        k.box((7.0, 1.2, 0.5), (rng.uniform(-0.15, 0.15), -8.0 + 3.0 * i, 0.25), "break_timber", 0.1, rz=rng.uniform(-0.04, 0.04))
    for e in (-1, 1):
        k.beam((e * 2.2, -9.6, 0.75), (e * 2.2, 8.4, 0.75), 0.4, 0.55, (0, 0, 1), "break_steel", 0.06)
        k.beam((e * 2.2, 8.2, 0), (e * 2.2, 8.2, 4.6), 0.9, 0.9, (0, 1, 0), "break_timber_v", 0.08)
        k.beam((e * 2.2, 8.4, 4.0), (e * 2.2, 11.4, 0.1), 0.7, 0.7, (1, 0, 0), "break_timber", 0.06)
    k.box((6.8, 1.0, 1.6), (0, 7.6, 3.7), "break_red", 0.14)
    for e in (-1, 1):
        k.box((1.3, 0.3, 1.62), (e * 1.9, 7.1, 3.7), "break_bone", 0.05)
        for y in (-2.6, 1.6):
            k.lathe([(1.05, -0.28), (1.05, 0.28), (0.4, 0.4), (0, 0.4)], 14, "break_iron", M=Matrix.Translation((e * 2.2, y, 2.05)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"))
    k.box((3.4, 6.4, 0.6), (0, -0.5, 2.5), "break_timber", 0.1)
    ring = lambda w, l, z: [(-w, -l - 0.5, z), (w, -l - 0.5, z), (w, l - 0.5, z), (-w, l - 0.5, z)]
    k.loft([ring(1.9, 2.9, 2.8), ring(3.1, 3.9, 5.9), ring(2.8, 3.6, 5.9), ring(2.6, 3.4, 5.0)], "break_rust", bevel=0.0)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        q = ring(3.05, 3.85, 5.95)
        k.beam(q[a], q[b], 0.45, 0.5, (0, 0, 1), "break_iron", 0.06, ext=0.2)
    rock(s, (3.6, 3.4, 2.6), (-0.8, -2.0, 4.9), "break_fresh")
    rock(s, (3.2, 3.2, 2.2), (0.9, 1.1, 4.9), "break_rock_bare")
    rock(s, (2.2, 2.0, 1.5), (1.2, -2.2, 5.6), "break_rock_bare")


def lanternpost(s):
    k = s.k
    k.tube(sm([V(0, 0, 0), V(0.15, 0, 4), V(-0.1, 0, 8), V(0.1, 0, 11.4)]), 0.4, "break_bark_old", 8)
    k.tube([(-0.6, 0, 9.4), (3.0, 0, 10.7)], [0.26, 0.2], "break_bark_old", 7)
    k.tube([(0, 0, 7.4), (1.9, 0, 10.2)], 0.17, "break_bark_old", 6)
    lash(k, (0, 0, 9.7), (0, 0, 1), 0.56, 0.7)
    lantern(s, 2.6, 0, 7.1, 0.78, 0.9)
    for a in (0.4, 2.4, 4.5):
        rock(s, (1.7, 1.4, 1.0), polar(a, 0.95), "break_rock")
    fern(s, (-1.4, -0.9, 0.1), 7, 2.5, 1.1)


def bigbone(k, a, b, r):
    """A leg bone, its ends two smooth knuckles."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    o = d.cross(UP).normalized()
    k.tube([a, a.lerp(b, 0.16), a.lerp(b, 0.5), a.lerp(b, 0.84), b], [r * 1.25, r * 0.9, r * 0.72, r * 0.9, r * 1.25], "break_bone", 10)
    for c, n in ((a, 1), (b, -1)):
        for e in (-1, 1):
            M = B.frame_matrix(c + o * e * r * 0.72, d, o, d.cross(o) * -1)
            q = r * 1.02
            k.lathe([(0, -q), (q * 0.71, -q * 0.71), (q, 0), (q * 0.71, q * 0.71), (0, q)], 10, "break_bone", M=M)


def digsite(s):
    """The miners' own dig: a leg bone longer than a man, under a tarp."""
    k = s.k
    for x, y, h in ((-6.6, -4.4, 7.6), (6.6, -4.4, 7.4), (-6.6, 4.4, 9.4), (6.6, 4.4, 9.6)):
        k.tube([(x, y, 0), (x, y, h)], [0.32, 0.26], "break_bark_old", 7)
    rows = []
    for j in range(6):
        t = j / 5
        rows.append([V(-7.4 + 14.8 * i / 7, -5.2 + 10.4 * t, 7.5 + 2.0 * t - 0.75 * math.sin(math.pi * i / 7) - 0.35 * math.sin(math.pi * t)) for i in range(8)])
    k.loft([r + [p + UP * 0.14 for p in reversed(r)] for r in rows], "break_tarp")
    k.lathe([(6.0, 0), (5.6, 0.5), (4.2, 0.85), (0, 1.0)], 20, "break_earth", M=Matrix.Diagonal((1.0, 0.62, 1, 1)))
    bigbone(k, (-4.2, 0.5, 1.7), (4.0, -0.7, 1.9), 0.98)
    for x in (-2.6, 2.4):
        k.beam((x, -2.4, 1.0), (x, 2.4, 1.0), 0.6, 0.5, (0, 0, 1), "break_timber", 0.06)
    for x, y in ((-6.4, -5.0), (6.4, -5.0)):
        k.tube([(x, y, 0), (x, y, 2.0)], 0.16, "break_timber_v", 6)
    k.tube(sm([V(-6.4, -5.0, 1.7), V(0, -5.1, 1.1), V(6.4, -5.0, 1.7)]), 0.09, "break_rope", 5)
    k.box((3.0, 2.0, 1.9), (4.4, 3.6, 0.95), "break_timber", 0.12, rz=0.15)
    for i, (x, a) in enumerate(((3.8, 0.1), (4.6, -0.2))):
        k.tube([(x, 3.0 + 0.3 * i, 2.1), (x + 1.0, 4.4, 2.1)], 0.22, "break_paper", 8)
    pick(k, (-5.9, 2.2, 0.1), (-6.5, 3.9, 4.6))
    lantern(s, -4.6, 3.4, 0.0, 0.7)


def fossilslab(s):
    """A great slab with a whole skeleton lying in it, head thrown back."""
    k = s.k
    M = Matrix.Rotation(-0.14, 4, "X")
    k.box((18.4, 3.2, 13.0), (0, 0, 6.2), "break_slab", 0.9, M=M)
    rock(s, (11.0, 5.4, 9.0), (3.4, 3.4, 0), "break_rock")
    rock(s, (8.0, 5.0, 6.4), (-5.8, 3.2, 0), "break_rock")
    at = lambda x, z, y=0.0: M @ V(x, -1.62 - y, z)
    t = lambda pts, r, sides=7: k.tube([at(*p) for p in pts], r, "break_bone", sides)
    curve = lambda pts: [(p.x, p.y) for p in sm([V(x, z, 0) for x, z in pts])]
    spine = curve([(-3.0, 10.9), (-3.5, 9.5), (-2.7, 8.2), (-1.0, 7.7), (1.2, 7.4), (3.2, 6.6), (5.4, 6.7), (7.2, 8.2), (7.5, 10.2)])
    k.tube([at(x, z, 0.02) for x, z in spine], [0.34 + 0.16 * math.sin(math.pi * min(1, i / 16)) - 0.012 * max(0, i - 12) for i in range(len(spine))], "break_bone", 8)
    k.prism([(-3.6, 11.4), (-3.3, 12.0), (-2.3, 12.1), (-1.0, 11.6), (0.3, 11.0), (0.3, 10.7), (-1.4, 10.8), (-2.8, 10.6)], -2.1, -1.4, "break_bone", axis="Y", bevel=0.12, M=M)
    k.prism([(-2.7, 10.45), (-1.4, 10.55), (0.1, 10.35), (0.1, 10.1), (-1.4, 10.1), (-2.6, 10.1)], -1.98, -1.4, "break_bone", axis="Y", bevel=0.08, M=M)
    k.prism([(-2.5, 11.35), (-2.2, 11.62), (-1.8, 11.5), (-2.1, 11.25)], -2.16, -1.9, "break_slab", axis="Y", M=M)
    for i in range(6):                                       # ribs
        x = -2.3 + 0.72 * i
        L = 2.5 + 0.9 * math.sin(math.pi * (i + 1) / 7)
        t(curve([(x, 7.9 - 0.12 * i), (x + 0.75, 7.0 - 0.1 * i), (x + 0.7, 7.9 - L - 0.12 * i)]), [0.2, 0.2, 0.19, 0.18, 0.16, 0.14, 0.1], 5)
    for pts in (((3.0, 6.6), (1.9, 4.5), (3.7, 2.9), (2.7, 1.5)), ((3.4, 6.5), (5.0, 4.6), (4.6, 2.6), (6.0, 1.7))):       # legs
        for i, r in ((0, 0.36), (1, 0.28), (2, 0.22)):
            t((pts[i], pts[i + 1]), [r * 1.2, r * 0.85, r * 1.2][:2], 7)
        fx, fz = pts[3]
        for dx, dz in ((-1.5, -0.1), (-1.2, -0.75), (-0.5, -1.0)):
            t(((fx, fz), (fx + dx, fz + dz)), [0.2, 0.07], 5)
    for pts in (((-2.4, 7.8), (-3.8, 6.4), (-5.2, 6.7), (-6.3, 6.2)), ((-1.9, 7.6), (-3.2, 5.2), (-4.6, 5.0), (-5.6, 4.2))):      # arms
        for i in range(3):
            t((pts[i], pts[i + 1]), [0.24, 0.16], 6)
    k.tube(sm([V(-9.0, -3.8, 0.1), V(-7.6, -3.3, 3.0), V(-7.0, -2.0, 6.0)]), 0.12, "break_rope", 5)
    lantern(s, 7.6, -3.4, 0, 0.75)
    fern(s, (-8.4, -2.8, 0.1), 9, 3.8, 1.6, inner=3)


def warningsign(s):
    """Beware of the... whatever it is."""
    k = s.k
    for x in (-2.7, 2.7):
        k.tube([(x, 0.25, 0), (x * 0.98, 0.25, 8.4)], [0.34, 0.28], "break_bark_old", 7)
    M = Matrix.Translation((0, -0.2, 5.6)) @ Matrix.Rotation(0.05, 4, "Y")
    k.box((8.0, 0.55, 5.0), (0, 0, 0), "break_sign", 0.16, M=M)
    for z in (-2.35, 2.35):
        k.box((8.3, 0.75, 0.46), (0, 0, z), "break_ink", 0.08, M=M)
    carving(k, THEROPOD, M @ V(0.1, -0.24, -1.85), 0.72, "break_ink", out=0.2)
    M2 = Matrix.Translation((0.2, -0.25, 1.9)) @ Matrix.Rotation(-0.06, 4, "Y")
    k.prism([(-3.2, -0.65), (2.9, -0.65), (3.9, 0), (2.9, 0.65), (-3.2, 0.65)], -0.25, 0.2, "break_red", axis="Y", bevel=0.08, M=M2)
    rock(s, (2.0, 1.7, 1.1), (-3.2, -0.4, 0), "break_rock")
    rock(s, (1.5, 1.4, 0.8), (3.2, 0.9, 0), "break_rock")
    fern(s, (3.4, -0.6, 0.1), 7, 2.4, 1.05)


def lookout(s):
    """The miners' lookout, for watching what comes out of the ferns."""
    k = s.k
    H, b, t = 14.0, 5.6, 4.2
    C = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    q = lambda c, z: V(c[0] * (b + (t - b) * z / H), c[1] * (b + (t - b) * z / H), z)
    for i in range(4):
        a, c = C[i], C[(i + 1) % 4]
        k.tube([q(a, 0), q(a, H), V(a[0] * t, a[1] * t, H + 8.4)], [0.52, 0.44, 0.34], "break_bark_old", 8)
        rock(s, (2.0, 1.9, 1.0), q(a, 0), "break_rock")
        n = V(a[0] + c[0], a[1] + c[1], 0)
        for z0, z1 in ((0.8, 6.6), (7.0, 13.0)):
            if i or z0 > 5:
                k.tube([q(a, z0), q(c, z1)], 0.22, "break_bark_old", 6)
                k.tube([q(c, z0), q(a, z1)], 0.22, "break_bark_old", 6)
        k.tube([q(a, 6.8), q(c, 6.8)], 0.26, "break_bark_old", 6)
        k.tube([q(a, H - 0.5) + n * 0.1, q(c, H - 0.5) + n * 0.1], 0.34, "break_bark_old", 7)
        if i:                                                # the rail is open where the ladder comes up
            for z in (H + 1.9, H + 3.3):
                k.tube([V(a[0] * t, a[1] * t, z), V(c[0] * t, c[1] * t, z)], 0.19, "break_bark_old", 6)
        lash(k, q(a, H - 0.5), (0, 0, 1), 0.62, 0.8)
    k.box((10.0, 10.0, 0.4), (0, 0, H + 0.1), "break_deck", 0.08)
    ladder(k, 0, -7.4, 0, -5.0, H + 0.6, 1.8)
    for e in (-1, 1):                                        # a plank roof in two slopes
        k.beam((e * 5.9, 0, H + 7.6), (0, 0, H + 11.4), 12.4, 0.4, (e * 0.55, 0, 1), "break_deck", 0.08)
    k.beam((0, -6.4, H + 11.6), (0, 6.4, H + 11.6), 0.6, 0.6, (0, 0, 1), "break_timber", 0.08)
    for a in range(3):                                       # the telescope
        k.tube([V(0, 1.4, H + 3.4), V(0, 1.4, H + 0.3) + polar(a * TAU / 3 + 0.5, 1.2)], 0.12, "break_timber_v", 5)
    k.tube([(0, 2.9, H + 3.2), (0, 0.6, H + 3.9), (0, 0.6, H + 3.9), (0, -1.2, H + 4.45)], [0.24, 0.24, 0.36, 0.42], "break_brass", 10)
    lantern(s, 3.2, -4.0, H + 4.2, 0.78, 1.5)


# ---------------------------------------------------------------------------
# The lost world on the other side
# ---------------------------------------------------------------------------

def footprint(s):
    """One huge three-toed track, painted flat on the ground (never a pit). It walks towards -Y."""
    half = [(0.0, 1.9), (0.75, 1.6), (1.1, 0.7), (1.45, -0.4), (2.3, -1.6), (2.95, -3.0), (3.0, -4.3), (2.3, -3.9), (1.6, -2.9), (1.05, -2.1),
            (1.2, -3.2), (1.05, -4.5), (0.5, -5.6), (0.0, -6.1)]
    ring = [V(x, y, 0) for x, y in half] + [V(-x, y, 0) for x, y in half[-2:0:-1]]
    s.k.loft([ring, [p + UP * 0.08 for p in ring]], "break_track")
    s.weight = 0.7


def cycad(s):
    k = s.k
    prof = [(1.75, 0)]
    for i in range(6):                                       # soft rings where old fronds sat
        z = 0.95 * i
        prof += [(1.82 - 0.06 * i, z + 0.35), (1.58 - 0.06 * i, z + 0.95)]
    k.lathe(prof + [(1.0, 6.2), (0, 6.4)], 14, "break_bark")
    fern(s, (0, 0, 5.9), 13, 8.6, 3.4, 0.62, 0.62, "palm", 8)
    fern(s, (2.0, -1.4, 0.1), 7, 2.8, 1.2)


def treefern(s):
    k = s.k
    pts = sm([V(0, 0, 0), V(0.7, 0, 6), V(0.4, 0.2, 12), V(1.3, 0, 18.4)])
    n = len(pts)
    k.tube(pts, [1.35 - 0.62 * (i / (n - 1)) ** 0.6 for i in range(n)], "break_bark", 10)
    k.lathe([(2.2, 0), (1.7, 0.5), (1.2, 1.8)], 10, "break_bark", caps=False)
    fern(s, (1.3, 0, 18.2), 14, 11.4, 4.6, 0.52, 0.60, "fern", 8)
    fern(s, (1.2, 0, 17.6), 7, 8.0, 3.2, -0.12, 0.62, "fern")
    fern(s, (-1.7, -1.1, 0.1), 8, 3.6, 1.5, inner=3)


def fernbush(s):
    fern(s, (0, 0, 0.1), 10, 5.6, 2.5, 1.3, 0.78, "fern", 5)
    fern(s, (2.9, -1.6, 0.1), 8, 3.6, 1.6, 1.3, 0.75, "fern", 4)
    rock(s, (2.4, 2.0, 1.3), (-2.4, -1.4, 0), "break_rock")


def horsetails(s):
    """Giant horsetails: straight jointed stems, each ending in a brush."""
    k = s.k
    for x, y, h, r in ((0, 0.4, 12.0, 0.56), (1.9, -0.6, 9.4, 0.48), (-1.9, -0.3, 10.2, 0.50), (0.6, -2.0, 6.6, 0.42), (-1.0, 2.0, 8.2, 0.46)):
        lean = V(x * 0.05, y * 0.05, 0)
        c = V(x, y, 0)
        k.tube([c, c + lean * h * 0.5 + UP * h * 0.5, c + lean * h + UP * h], [r, r * 0.86, r * 0.6], "break_stem", 9)
        k.tube([c + lean * h + UP * h, c + lean * (h + 1.4) + UP * (h + 1.4)], [r * 0.6, 0.06], "break_stem_dark", 9)
        for t in (0.26, 0.52, 0.78):
            p = c + lean * h * t + UP * h * t
            k.tube([p - UP * 0.16, p + UP * 0.16], r * 1.12, "break_stem_dark", 9)
        for t, L in ((0.52, 2.6), (0.78, 2.2)):
            p = c + lean * h * t + UP * h * t
            fern(s, p, 6, L * h / 11, 0.7, 0.55, 0.35, "banana")
    fern(s, (2.6, 1.7, 0.1), 7, 2.8, 1.2)


def greatpine(s):
    """An umbrella pine from before there were flowers: flat green clouds on a tall bare trunk.
    Its branches are a part with "Leaf" in the name, which the game lets you walk through: only the trunk blocks the way."""
    k = s.k
    pts = sm([V(0, 0, 0), V(-0.6, 0.3, 10), V(0.5, 0, 21), V(0.2, 0, 33)])
    n = len(pts)
    k.tube(pts, [2.1 - 1.35 * (i / (n - 1)) ** 0.8 for i in range(n)], "break_bark_old", 11)
    for i in range(5):
        a = i * TAU / 5 + 0.3
        k.tube(sm([polar(a, 0.9, 3.2), polar(a, 2.2, 1.0), polar(a, 4.4, 0.0)]), [0.9, 0.85, 0.8, 0.7, 0.55, 0.4, 0.25], "break_bark_old", 7)
    for a, L, z, r in ((0.4, 9.5, 27.0, 5.6), (2.5, 9.0, 24.4, 5.2), (4.5, 9.6, 28.4, 5.6)):
        c = polar(a, L, z)
        s.part("LeafBranches").tube(sm([V(0.3, 0, z - 6.5), polar(a, L * 0.55, z - 3.0), c]), [0.7, 0.66, 0.6, 0.5, 0.42, 0.34, 0.26], "break_bark_old", 7)
        s.g.puff(c + UP * 1.0, (r * 1.15, r * 1.15, r * 0.46), 4.6, 0.8, JWT.GLOSSY)
    s.g.puff((0.2, 0, 35.0), (7.2, 7.2, 3.2), 5.0, 0.8, JWT.GLOSSY)
    s.g.bake_puffs()
    fern(s, (3.4, -2.6, 0.1), 8, 3.8, 1.6, inner=3)
    s.weight = 0.7


def fallentrunk(s):
    k = s.k
    pts = [V(-8.4, 0, 1.9), V(-3, 0.3, 2.0), V(3, 0, 1.9), V(8.2, -0.4, 1.6)]
    k.tube(sm(pts), [2.05 - 0.055 * i for i in range(10)], "break_bark", 12)
    for x, r, e in ((-8.4, 2.0, -1), (8.2, 1.52, 1)):         # sawn-looking ends, one soft ring each
        M = Matrix.Translation((x, 0 if e < 0 else -0.4, 1.9 if e < 0 else 1.6)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y")
        k.lathe([(r * 0.9, 0), (r * 0.86, 0.14), (0, 0.18)], 14, "break_wood_end", M=M)
        k.lathe([(r * 0.56, 0.12), (r * 0.52, 0.22), (r * 0.44, 0.22), (r * 0.40, 0.12)], 14, "break_bark_old", M=M, caps=False)
    k.tube(sm([V(2.0, 0, 3.2), V(2.8, 0.4, 5.0), V(4.0, 0.6, 6.4)]), [0.7, 0.66, 0.6, 0.54, 0.48, 0.42, 0.3], "break_bark", 8)
    fern(s, (-4.0, 0.2, 3.8), 8, 3.4, 1.5, inner=4)
    fern(s, (-6.8, -2.4, 0.1), 8, 3.8, 1.6, inner=3)
    fern(s, (6.2, -1.8, 0.1), 8, 3.4, 1.5, inner=3)
    rock(s, (2.8, 2.4, 1.5), (0.8, -2.6, 0), "break_rock")


def amber(s):
    """Three great lumps of amber; two lumps in front that glow."""
    k = s.k
    rock(s, (9.0, 6.6, 2.4), (0, 0.4, 0), "break_rock")
    rock(s, (5.2, 4.4, 8.6), (-0.6, 0.4, 1.4), "break_amber", yaw=0.0, bevel=0.12)
    rock(s, (3.2, 2.9, 4.0), (-3.7, -0.7, 0.9), "break_amber", yaw=0.6, tilt=-0.1, bevel=0.14)
    for x, y, h, r, lean in ((2.9, -0.9, 5.0, 1.45, 0.5), (1.0, -2.6, 2.6, 0.95, -0.1)):
        s.part("GlowGold").tube([(x, y, 0.8), (x + lean * 0.3, y, 1.0 + h * 0.3), (x + lean * 0.7, y, 1.0 + h * 0.7), (x + lean, y, 1.0 + h)], [r * 0.86, r, r * 0.72, r * 0.16], "break_glow", 7)
    fern(s, (-5.2, -2.4, 0.1), 8, 3.2, 1.4, inner=3)
    fern(s, (4.9, 1.4, 0.1), 8, 3.2, 1.4, inner=3)


def shard(kit, a, b, r, key, sides=6):
    """One long crystal, thickest near its root."""
    a, b = Vector(a), Vector(b)
    kit.tube([a, a.lerp(b, 0.30), a.lerp(b, 0.76), b], [r * 0.82, r, r * 0.74, 0.04], key, sides)


def sunstone(s):
    """The light of the lost world: five long golden crystals hanging from the roof. The roof is at its top."""
    k, g = s.k, s.part("GlowGold")
    top = 17.0
    for i in range(4):
        a = i * TAU / 4 + 0.4
        c = polar(a, 4.0, top - 4.0)
        rock(s, (7.6, 6.4, 4.0), c, "break_rock_bare", yaw=a)
    rock(s, (7.4, 7.4, 3.4), (0, 0, top - 3.4), "break_rock_bare")
    for x, y, L, r, lx, ly in ((0, 0, 15.6, 1.9, 0, 0), (3.0, 0.8, 11.0, 1.35, 2.2, 0.6), (-2.8, 1.4, 10.0, 1.25, -2.2, 1.0), (0.8, -3.0, 9.0, 1.15, 0.7, -2.2), (-1.8, -2.4, 7.0, 0.95, -1.7, -1.9)):
        shard(g, (x, y, top - 2.6), (x + lx, y + ly, top - L), r, "break_glow")


def vines(s):
    """Creepers trailing down from the roof."""
    top = 16.0
    rock(s, (8.0, 5.4, 3.4), (0, 0, top - 3.4), "break_rock_bare")
    rock(s, (5.0, 4.4, 2.8), (4.2, 1.0, top - 2.8), "break_rock_bare")
    for x, y, L, w in ((-2.6, -1.9, 12.4, 4.4), (1.2, -2.3, 9.4, 4.2), (4.6, -0.9, 11.2, 4.2), (-0.4, 1.8, 10.6, 4.4)):
        s.hang(x, y, top - 2.4, L, w)
    fern(s, (0, -0.4, top - 3.2), 9, 4.6, 2.0, 0.1, 0.8)


def sprout(s):
    fern(s, (0, 0, 0.05), 6, 2.0, 0.9, 1.0, 0.6)


def chips(s):
    rock(s, (1.9, 1.5, 0.7), (0, 0, 0), "break_rock")
    rock(s, (1.1, 0.9, 0.45), (1.3, -0.7, 0), "break_fresh")


def in_jungle_leaves(fn):
    """The leaves come from the jungle's sheet, so nothing new has to be uploaded for them."""
    def build(s):
        s.g.art = JTX
        fn(s)
    return build


FOLIAGE = "w1_jungle_foliage"
WALL = {"BreachArch": breach, "WallA": wall_a, "WallB": wall_b}
MINERS = {
    "Drill": drill, "ScaffoldFrame": scaffold, "Rubble": rubble, "BlastBox": blastbox, "RailEnd": railend, "LanternPost": lanternpost,
    "DigFrame": digsite, "WarningSign": warningsign, "LookoutFrame": lookout,
}
WILD = {
    "FossilSlab": fossilslab, "Footprint": footprint, "Cycad": cycad, "TreeFern": treefern, "FernBush": fernbush, "Horsetails": horsetails,
    "GreatPine": greatpine, "FallenTrunk": fallentrunk, "Amber": amber, "Sunstone": sunstone, "Vines": vines, "Sprout": sprout, "Chips": chips,
}
MODELS = {"Break" + name: in_jungle_leaves(fn) for name, fn in {**WALL, **MINERS, **WILD}.items()}
PACKS = {pack: ["Break" + name for name in names] for pack, names in (("Zone3", MINERS), ("Zone3Wall", WALL), ("Zone3Wild", WILD))}
