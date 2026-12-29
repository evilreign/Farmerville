"""World 2, zone 9: the hatch in the cave's roof that the rocket leaves by, and the stone shaft above it that goes up into the dark.

Eight golden doors hang from a lotus collar and swing down. Above them: a golden and turquoise rim, laid stone, blackness.
It is seen from below, and the camera flies up into it. It hangs out of the cave's roof, which is level round it (SHAFT in
World2Layout.luau), so the laid stone of its outside shows equally far on every side: up to OUTSIDE it has an outer wall, and above
that only an inside. The two walls are INNER and OUTER studs from the middle. The edge of the hole in the terrain comes between
them, and it is up to 5 studs off where it was cut: keep that much room there, or the rock comes through the stones.
Front faces -Y, 1 unit = 1 stud. No holes, dots or rows of small round things (Alex has trypophobia).
"""
import math
import random

import bpy  # noqa: F401  (before bmesh)
import bmesh

import buildings as B
import world2_zone9 as C
from world2_zone9 import GOLD, LIT, PALE, PI, RICH, Rot, STONE, TAU, TEAL, Tr, V

LOW = 2.2                                                      # the lowest point, the tips of the petals; the packer makes it z = 0
HINGE_R, HINGE_Z = 12.2, 5.5                                   # the doors turn about these; nothing of a door is above its hinge
OUTSIDE = 48.0
INNER, OUTER = 13.05, 18.4
CLEAR = 11.85                                                  # the collar's inner edge
HALF = TAU / 16                                                # half a door
LIT_TO, BLACK_AT = 25.0 - LOW, 60.0 - LOW                      # the wall goes dark between these heights (as painted: base at 0)
SHADES = (34.0, 46.0, 58.0)

RIG = {"Door%d" % (j + 1): (round(HINGE_R * math.cos(TAU * j / 8 + HALF), 4), round(HINGE_R * math.sin(TAU * j / 8 + HALF), 4), round(HINGE_Z - LOW, 4)) for j in range(8)}


def k_shaft(N, c0, c1):
    """Rough stone that gets darker with height, evenly to the eye, until it is black."""
    b, n = N.brush(0.4), N.vnoise(N.obj, 0.45, 3.0)
    col = N.mix(N.math("ADD", N.centred(b, 0.9), N.centred(n, 0.9, 0.0), clamp=True), C.srgb(c0), C.srgb(c1))
    left = N.maprange(N.z, LIT_TO, BLACK_AT, 1.0, 0.0, smooth=False)
    return N.mix(N.math("POWER", left, 2.2), (0, 0, 0, 1), col)


B.KINDS.update(shaft=k_shaft, black=lambda N: (0, 0, 0, 1))
BLOCKS = ["shaft_a", "shaft_b", "shaft_c", "shaft_d"]
B.PAINTS.update({
    "shaft_a": ("shaft", dict(c0=(150, 116, 88), c1=(196, 160, 124))), "shaft_b": ("shaft", dict(c0=(134, 104, 84), c1=(178, 144, 116))),
    "shaft_c": ("shaft", dict(c0=(166, 130, 94), c1=(212, 178, 138))), "shaft_d": ("shaft", dict(c0=(124, 100, 90), c1=(164, 138, 122))),
    "shaft_joint": ("shaft", dict(c0=(74, 54, 46), c1=(98, 74, 62))),
    "shaft_gold": ("shaft", dict(c0=(214, 140, 46), c1=(250, 200, 84))), "shaft_teal": ("shaft", dict(c0=(28, 122, 134), c1=(58, 164, 170))),
    "shaft_black": ("black", {}),
})
for _k in BLOCKS + ["shaft_joint", "shaft_gold", "shaft_teal"]:      # no pale edges: they would shine in the dark
    B.FINISH[_k] = dict(ao_amt=0.6, edge_amt=0.0, top=0.0)
B.FINISH["shaft_black"] = dict(ao_amt=0.0, edge_amt=0.0, top=0.0)


class Body(B.Kit):
    """A kit with one-sided walls. Blender would guess which way those face, so their faces wait here until the rest has been turned."""

    def __init__(self, name):
        super().__init__(name)
        self.wall = []

    def face(self, key, *pts, out=False):
        """pts: anticlockwise as seen from outside the shaft; it will face the middle, or away from it."""
        self.wall.append((self.mi(key), pts if out else pts[::-1]))

    def strip(self, key, prof, n):
        """A ring of wall along prof, [(r, z)] from the bottom up."""
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            for i in range(n):
                a, b = TAU * i / n, TAU * (i + 1) / n
                self.face(key, at(r0, a, z0), at(r0, b, z0), at(r1, b, z1), at(r1, a, z1))

    def to_object(self, name):
        o = super().to_object(name)
        w = bmesh.new()
        for key, pts in self.wall:
            w.faces.new([w.verts.new(p) for p in pts]).material_index = key
        bmesh.ops.remove_doubles(w, verts=w.verts[:], dist=1e-4)
        bmesh.ops.triangulate(w, faces=w.faces[:])
        me = bpy.data.meshes.new("wall")
        w.to_mesh(me)
        w.free()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.from_mesh(me)
        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(o.data)
        bm.free()
        bpy.data.meshes.remove(me)
        o.data.set_sharp_from_angle(angle=math.radians(30))
        return o


def at(r, a, z):
    return V(r * math.cos(a), r * math.sin(a), z)


def stones(k, rng, z0, z1, rows, out=False):
    """Courses of big blocks laid by hand: each one its own width, depth, tilt and colour. On the inside of the shaft, or round its outside."""
    count = (17, 18) if out else (12, 13)
    z, step, last = z0, (z1 - z0) / rows, None
    for row in range(rows):
        up = z1 if row == rows - 1 else z + step * rng.uniform(0.88, 1.12)
        n = rng.choice(count)
        cuts = [(i + rng.uniform(-0.17, 0.17) + 0.5 * (row % 2)) * TAU / n for i in range(n)]
        for i in range(n):
            a, b = cuts[i], cuts[(i + 1) % n] + (TAU if i == n - 1 else 0)
            last = rng.choice([q for q in BLOCKS if q != last])
            r, lean, turn = rng.uniform(11.98, 12.4), rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)
            m, e, h = (a + b) / 2, 0.24 / (OUTER if out else 12), 0.2
            front = (lambda d: OUTER + 12.4 - d) if out else (lambda d: d)     # d: as on the inside, 11.94 to 12.56
            O = [at(OUTER - 0.4 if out else 12.95, q, h0) for q, h0 in ((a, z), (m, z), (b, z), (b, up), (m, up), (a, up))]
            I = [at(front(max(11.94, r + lean * v + turn * u + rng.uniform(0, 0.08))), q, h0 + rng.uniform(-0.05, 0.05)) for q, h0, u, v in
                 ((a + e, z + h, -1, -1), (m, z + h, 0, -1), (b - e, z + h, 1, -1), (b - e, up - h, 1, 1), (m, up - h, 0, 1), (a + e, up - h, -1, 1))]
            k.face(last, I[0], I[1], I[4], I[5], out=out)
            k.face(last, I[1], I[2], I[3], I[4], out=out)
            for p in range(6):
                q = (p + 1) % 6
                k.face(last, O[p], O[q], I[q], I[p], out=out)
        z = up


def door(k, m):
    """A wedge with its middle at angle m. Heights are from the hinge, and all below it, so that an open door stays clear of the shaft."""
    d, o = V(math.cos(m), math.sin(m), 0), V(-math.sin(m), math.cos(m), 0)
    P = lambda x, y, h: d * x + o * y + V(0, 0, HINGE_Z + h)

    def sector(r, h, gap=0.0, n=6):
        """The wedge out to r, with its two straight sides drawn in by gap."""
        a = HALF - math.asin(gap / r)
        return [P(gap / math.sin(HALF), 0, h)] + [P(r * math.cos(q), r * math.sin(q), h) for q in (a * (2 * i / n - 1) for i in range(n + 1))]

    def plate(key, pts, h0, h1, h2, q=0.86):
        """A raised shape with sloping sides."""
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        k.loft([[P(x, y, h0) for x, y in pts], [P(x, y, h1) for x, y in pts], [P(cx + (x - cx) * q, cy + (y - cy) * q, h2) for x, y in pts]], key)

    k.loft([sector(HINGE_R, -0.2), sector(HINGE_R, -0.72), sector(HINGE_R - 0.08, -0.8, 0.07)], GOLD)
    # underneath: an eighth of the city's sun, golden rays on turquoise in a golden ring
    k.loft([sector(11.0, -0.75, 0.07), sector(11.0, -0.86, 0.07)], TEAL)
    k.loft([[P(r * math.cos(q), r * math.sin(q), h) for r, h in ((10.7, -0.7), (10.85, -1.02), (11.95, -1.02), (12.12, -0.7))] for q in ((HALF - 0.006) * (i / 3 - 1) for i in range(7))], GOLD)
    k.loft([sector(3.9, -0.7, n=4), sector(3.8, -1.1, n=4), sector(2.4, -1.4, n=4)], GOLD)
    plate(GOLD, [(3.6, -0.95), (6.1, -1.55), (10.6, 0), (6.1, 1.55), (3.6, 0.95)], -0.8, -0.95, -1.14)
    c, s = math.cos(HALF), math.sin(HALF)
    for e in (-1, 1):                                          # half of the short ray that it shares with its neighbour
        pts = [(x * c + w * s, e * (x * s - w * c)) for x, w in ((3.6, 0.0), (8.8, 0.0), (6.0, 0.8), (3.6, 0.55))]
        k.loft([[P(x, y, h) for x, y in pts] for h in (-0.8, -1.05)], RICH)
    # on top, seen when it hangs open: a turquoise panel with a golden leaf
    k.loft([sector(11.3, -0.25, 0.75), sector(11.2, -0.1, 0.82)], TEAL)
    k.loft([[P(x, y, h) for x, y in ((4.6, 0), (8.3, -1.5), (10.6, 0), (8.3, 1.5))] for h in (-0.15, -0.05)], GOLD)


def rocketshaft(s):
    """The way out of the cave. It hangs, so its lowest point, the tips of the petals, is the base (the doors are shut in the model)."""
    k = s.kits["Body"] = Body("Body")
    rng, z, n = random.Random(9), HINGE_Z, 48
    # the collar: a golden lip over the doors' edges, the glowing ring in its groove, and a pale rim outside the reach of the open doors
    k.lathe([(CLEAR, z + 0.04), (13.0, z + 0.04), (13.1, z + 0.14), (13.1, z + 0.8), (CLEAR, z + 1.5)], n, GOLD, closed=True)
    s.part("GlowGold").lathe([(13.05, z + 0.3), (14.1, z + 0.3), (13.6, z + 0.8)], n, LIT, closed=True)
    k.lathe([(14.05, z + 0.9), (14.05, z - 0.5), (14.4, z - 0.95), (15.4, z - 0.95), (15.8, z - 0.4), (15.8, z + 1.5), (14.05, z + 2.0)], n, PALE, closed=True)
    k.lathe([(14.45, z - 0.9), (14.65, z - 1.3), (15.15, z - 1.3), (15.35, z - 0.9)], n, GOLD, closed=True)
    # the outside: a cornice over the petals, then laid stone up into the rock
    k.lathe([(14.5, z + 1.8), (14.5, z + 4.0)], n, STONE, caps=False)
    k.lathe([(14.4, z + 3.5), (18.6, z + 4.6), (19.1, z + 4.8), (19.1, z + 5.3), (14.4, z + 5.3)], n, GOLD, closed=True)
    k.lathe([(14.4, z + 5.2), (18.7, z + 5.2), (18.7, z + 6.9), (14.4, z + 6.9)], n, TEAL, closed=True)
    k.lathe([(14.4, z + 6.8), (19.0, z + 6.8), (19.0, z + 7.5), (14.4, z + 7.5)], n, GOLD, closed=True)
    k.lathe([(OUTER - 0.3, z + 7.4), (OUTER - 0.3, OUTSIDE)], n, "shaft_joint", caps=False)
    stones(k, random.Random(4), z + 7.5, z + 32.5, 6, out=True)
    DOWN = Rot(PI, 4, "X")
    for i, (key, L, w, r, tilt, up) in enumerate(((GOLD, 7.6, 7.9, 15.4, 0.55, 2.7), (TEAL, 8.4, 9.4, 15.2, 0.25, 3.073))):
        for j in range(10):
            C.petal(k, key, Tr((0, 0, z + up)) @ Rot(TAU * (j + i * 0.5) / 10, 4, "Z") @ DOWN @ Tr((0, r, 0)) @ Rot(-tilt, 4, "X"), L, w, 0.55, 0.3, 6)
    # the wall, from the lip up into the dark: rim, laid stone, a second band, and laid stone to the end
    for h, last in ((z + 1.5, 0), (24.4, 1)):
        if last:                                               # its underside shows in the joints of the stones below
            k.strip("shaft_joint", [(12.95, h), (CLEAR, h)], n)
        k.strip("shaft_gold", [(CLEAR, h), (CLEAR, h + 0.95), (12.05, h + 1.05)], n)
        k.strip("shaft_teal", [(12.05, h + 1.05), (12.05, h + 3.0)], n)
        k.strip("shaft_gold", [(12.05, h + 3.0), (CLEAR, h + 3.1), (CLEAR, h + 3.8), (12.95, h + 3.9)], n)
    k.strip("shaft_joint", [(INNER, 10.8), (INNER, 75.0)], 24)      # what shows between the blocks
    stones(k, rng, z + 5.4, 24.4, 4)
    stones(k, rng, 28.3, 75.0, 12)
    for j in range(8):
        door(s.part("Door%d" % (j + 1)), TAU * j / 8 + HALF)
    # the dark: a lid that ends the hole, and three veils that the game makes see-through
    for part, h, r in [("Shade", 70.0, 13.0)] + [("Shade%d" % (i + 1), h, 13.0) for i, h in enumerate(SHADES)]:
        s.part(part).lathe([(0, h - 0.05), (r, h), (0, h + 0.05)], 24, "shaft_black", caps=False)
    lo = min(v.co.z for q in s.kits.values() for v in q.bm.verts)
    assert abs(lo - LOW) < 0.02, "the lowest point is at %.3f: move the petals or change LOW, which RIG and the game's placing rest on" % lo
    s.weight = 0.5
