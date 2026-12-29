"""The Lost Mine's shared pieces (W2Pack_Mine): the gate, wall rocks and animal tunnels of zones 1 to 3, and what stands in the hub.

A builder gets a world1_props.Site; front faces -Y. The mine's paints and small helpers here are also used by world2_zone1.py.
World 2's art has no holes, spots or clusters of small round things anywhere (docs/WORLD2.md).
"""
import math

from mathutils import Matrix, Vector

import buildings as B
import small_assets as SA
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
import world1_savannah_props as SP

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar = P.sm, P.sol, JP.polar
FRONT = Matrix.Rotation(math.pi / 2, 4, "X")                 # turns a lathe so that its axis points at the viewer

plank = lambda c0, c1, w, mode, gap, grain=0.7: ("planks", dict(c0=c0, c1=c1, w=w, mode=mode, gap=gap, grain=grain))
B.PAINTS.update({
    "mine_rock": ("sunrock", dict(c0=(112, 90, 84), c1=(188, 158, 134), band=(98, 78, 78), g0=(150, 122, 100), g1=(196, 166, 136), moss=1.9)),
    "mine_throat": ("throat", dict(y0=-7.0, y1=-3.6, c0=(92, 72, 66), c1=(140, 114, 98))),
    "mine_rock_moss": ("sunrock", dict(c0=(112, 90, 84), c1=(188, 158, 134), band=(98, 78, 78), g0=(104, 132, 74), g1=(154, 178, 96), moss=0.86)),
    "mine_timber": plank((146, 100, 66), (190, 140, 94), 7.0, "h", (98, 66, 46), 1.1),
    "mine_timber_v": plank((146, 100, 66), (190, 140, 94), 7.0, "v", (98, 66, 46), 1.1),
    "mine_dark": plank((108, 74, 54), (146, 104, 74), 7.0, "h", (74, 50, 40), 1.0),
    "mine_dark_v": plank((108, 74, 54), (146, 104, 74), 7.0, "v", (74, 50, 40), 1.0),
    "mine_board": plank((164, 118, 78), (206, 158, 108), 0.95, "h", (104, 72, 50)),
    "mine_board_v": plank((164, 118, 78), (206, 158, 108), 0.95, "v", (104, 72, 50)),
    "mine_deck": plank((156, 112, 74), (198, 150, 102), 1.0, "y", (100, 70, 48)),
    "mine_roof": plank((112, 78, 62), (152, 110, 84), 1.1, "v", (76, 54, 46)),
    "mine_end": sol((196, 152, 104), (226, 186, 134), 0.8),
    "mine_iron": sol((78, 82, 94), (118, 124, 138), 0.5), "mine_steel": sol((150, 156, 166), (206, 212, 220), 0.5),
    "mine_rust": sol((148, 78, 54), (192, 112, 74), 0.7), "mine_brass": sol((190, 142, 62), (240, 200, 112), 0.6),
    "mine_red": sol((168, 66, 54), (204, 96, 74), 0.4), "mine_teal": sol((62, 122, 126), (96, 160, 160), 0.4),
    "mine_cream": sol((226, 212, 180), (250, 240, 214), 0.5),
    "mine_gold": sol((220, 160, 52), (255, 214, 104), 0.7), "mine_coal": sol((62, 58, 68), (104, 98, 110), 0.7),
    "mine_ore": sol((132, 108, 98), (178, 150, 132), 0.6), "mine_dirt": sol((132, 102, 78), (172, 138, 106), 0.5),
    "mine_glow": sol((255, 206, 134), (255, 226, 170)),
    "mine_canvas": sol((206, 186, 146), (238, 224, 190), 0.4),
})
B.FINISH["mine_glow"] = dict(ao_amt=0.0, edge_amt=0.0)
B.FINISH["mine_throat"] = B.FINISH["throat"]


# ---------------------------------------------------------------------------
# Small things used in many places
# ---------------------------------------------------------------------------

def lantern(s, x, y, z, u=1.0, bail=True):
    """A miner's lantern, standing on (x, y, z): iron foot and cap, four ribs, and the light between them."""
    k, g = s.k, s.part("Glow")
    at = (x, y, z)
    pr = lambda q: [(r * u, h * u) for r, h in q]
    k.lathe(pr([(0.80, 0), (0.86, 0.16), (0.72, 0.34), (0.62, 0.40)]), 10, "mine_iron", at=at)
    g.lathe(pr([(0.5, 0.40), (0.62, 0.8), (0.62, 1.35), (0.48, 1.72)]), 10, "mine_glow", at=at)
    for i in range(4):
        d = polar(TAU * (i + 0.5) / 4, 0.68 * u)
        k.tube([(x + d.x * 0.95, y + d.y * 0.95, z + 0.3 * u), (x + d.x, y + d.y, z + 1.0 * u), (x + d.x * 0.82, y + d.y * 0.82, z + 1.8 * u)], 0.075 * u, "mine_iron", 5)
    k.lathe(pr([(0.80, 1.70), (0.84, 1.84), (0.50, 2.20), (0.26, 2.30), (0.24, 2.50), (0, 2.56)]), 10, "mine_brass", at=at)
    if bail:
        k.tube([(x + math.cos(a) * 0.5 * u, y, z + (2.45 + math.sin(a) * 0.62) * u) for a in [math.pi * i / 8 for i in range(9)]], 0.06 * u, "mine_iron", 5)
    return z + 3.05 * u


def hang_lantern(s, x, y, z_hook, drop, u=1.0):
    """The same on a chain below a hook."""
    s.k.tube([(x, y, z_hook), (x, y, z_hook - drop)], 0.09, "mine_iron", 5)
    lantern(s, x, y, z_hook - drop - 3.0 * u, u)


def post(k, x, y, z0, z1, w=1.6, key="mine_timber_v", bands=()):
    """A squared mine timber, with iron straps."""
    k.box((w, w, z1 - z0), (x, y, (z0 + z1) / 2), key, 0.16)
    for z in bands:
        k.box((w + 0.2, w + 0.2, 0.6), (x, y, z), "mine_iron", 0.08)


def baulk(k, a, b, w=1.6, t=1.6, nrm=(0, -1, 0), key="mine_timber", ends=True):
    """A squared timber from a to b, with paler sawn ends."""
    a, b = Vector(a), Vector(b)
    k.beam(a, b, w, t, nrm, key, 0.16)
    if ends:
        d = (b - a).normalized()
        for p, e in ((a, -1), (b, 1)):
            k.beam(p + d * e * -0.05, p + d * e * 0.05, w * 0.78, t * 0.78, nrm, "mine_end", 0.02)


def pickaxe(k, M, L=5.0):
    """Handle along Z from the origin, head on top, its plane XZ."""
    k.tube([M @ V(0, 0, 0), M @ V(0, 0, L)], [0.2, 0.17], "mine_board", 7)
    pts = [V(-L * 0.36, 0, L - 0.75), V(-L * 0.2, 0, L - 0.25), V(0, 0, L - 0.05), V(L * 0.2, 0, L - 0.25), V(L * 0.36, 0, L - 0.75)]
    q = sm(pts)
    n = len(q) - 1
    k.tube([M @ p for p in q], [0.08 + 0.24 * math.sin(math.pi * i / n) for i in range(n + 1)], "mine_steel", 7)
    k.box((0.62, 0.62, 0.62), (0, 0, L - 0.1), "mine_iron", 0.1, M=M)


def shovel(k, M, L=5.0):
    k.tube([M @ V(0, 0, 0.9), M @ V(0, 0, L)], 0.15, "mine_board", 7)
    k.tube([M @ V(-0.45, 0, L), M @ V(0.45, 0, L)], 0.16, "mine_dark", 6)
    k.prism([(-0.7, 1.5), (-0.72, 0.5), (0, -0.2), (0.72, 0.5), (0.7, 1.5)], -0.09, 0.09, "mine_steel", axis="Y", bevel=0.05, M=M)


def barrel(k, x, y, z=0.0, r=1.35, h=3.5, key="mine_board_v"):
    k.lathe([(r * 0.84, 0), (r * 0.96, h * 0.2), (r, h * 0.5), (r * 0.96, h * 0.8), (r * 0.84, h), (r * 0.74, h), (r * 0.74, h - 0.2), (0, h - 0.2)], 14, key, at=(x, y, z))
    for t, q in ((0.14, 0.95), (0.86, 0.95)):
        k.lathe([(r * q, h * t - 0.16), (r * q + 0.09, h * t), (r * q, h * t + 0.16)], 14, "mine_iron", at=(x, y, z), caps=False)


def crate(k, x, y, z, w, d, h, yaw=0.0, key="mine_board"):
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")
    k.box((w, d, h), (0, 0, h / 2), key, 0.08, M=M)
    for e in (-1, 1):
        for f in (-1, 1):
            k.box((0.34, 0.34, h + 0.06), (e * (w / 2 - 0.08), f * (d / 2 - 0.08), h / 2), "mine_dark_v", 0.05, M=M)
        for zz in (0.2, h - 0.2):
            k.box((w + 0.08, 0.2, 0.36), (0, e * (d / 2), zz), "mine_dark", 0.05, M=M)
            k.box((0.2, d + 0.08, 0.36), (e * (w / 2), 0, zz), "mine_dark", 0.05, M=M)
    return M


def chunk(s, size, at, key="mine_ore", kit=None):
    s.rock((size, size * 0.92, size * 0.82), at, key, yaw=s.rng.uniform(0, 6), bevel=0.12, kit=kit)


RAIL = 1.9                                                   # half the track's gauge


def track(k, y0, y1, step=2.5, x=0.0, z=0.0):
    """Two rails on sleepers, running along Y."""
    n = max(1, round((y1 - y0) / step))
    for i in range(n):
        y = y0 + (y1 - y0) * (i + 0.5) / n
        k.box((6.4, 1.15, 0.34), (x + (0.12 if i % 2 else -0.1), y, z + 0.17), "mine_dark", 0.08)
    for e in (-1, 1):
        k.box((0.52, y1 - y0, 0.12), (x + e * RAIL, 0.5 * (y0 + y1), z + 0.38), "mine_rust", 0.0)
        k.box((0.28, y1 - y0, 0.34), (x + e * RAIL, 0.5 * (y0 + y1), z + 0.58), "mine_steel", 0.05)


# ---------------------------------------------------------------------------
# The gate, the walls and the tunnels
# ---------------------------------------------------------------------------

def minegate(s):
    """W1_ZoneGate for the mine: the same opening and board, in heavy timber."""
    k = s.k
    half = W1.GATE_OPENING / 2
    for e in (-1, 1):
        px = e * (half + 1.9)
        for dy in (-1.0, 1.0):
            post(k, px, dy, 0, 21.0, 1.9, bands=(3.0, 17.6))
        post(k, px + e * 4.6, 0.2, 0, 17.0, 1.7, "mine_dark_v")
        baulk(k, (px + e * 4.6, 0.2, 16.4), (px, 0.2, 20.6), 1.3, 1.3, ends=False)
        baulk(k, (px - e * 0.6, 0, 14.8), (px - e * 6.0, 0, 20.4), 1.3, 1.3, ends=False)
        for x, y, a, b, c in ((half + 3.0, 0.4, 8.2, 7.4, 2.8), (half + 8.2, 0.8, 7.6, 7.4, 9.0), (half + 13.0, 1.2, 7.8, 7.4, 13.0), (half + 7.6, -4.0, 3.8, 3.4, 2.2)):
            s.rock((a, b, c), (e * x, y, 0), "mine_rock")
        lx = px - e * 3.6
        baulk(k, (px, -1.0, 13.4), (lx - e * 0.6, -1.0, 13.4), 0.6, 0.6, key="mine_dark", ends=False)
        hang_lantern(s, lx, -1.0, 13.2, 0.7, 1.25)
        pickaxe(k, Matrix.Translation((e * (half + 5.2), -2.4, 0.6)) @ Matrix.Rotation(-e * 0.22, 4, "Y") @ Matrix.Rotation(-0.24, 4, "X"), 6.4)
    baulk(k, (-half - 5.4, 0, 21.9), (half + 5.4, 0, 21.9), 2.1, 3.4)
    baulk(k, (-half + 3.5, 0, 24.2), (half - 3.5, 0, 24.2), 1.5, 2.2, key="mine_dark")
    for x in (-14.5, 14.5):
        k.box((2.0, 3.7, 0.9), (x, 0, 23.2), "mine_iron", 0.1)
    M = Matrix.Translation((0, -1.9, 22.6))                   # crossed pickaxes on a round shield over the board
    k.lathe([(2.5, 0), (2.6, 0.25), (2.2, 0.5), (0, 0.56)], 20, "mine_brass", M=M @ Matrix.Translation((0, 0.2, 0.9)) @ FRONT)
    for e in (-1, 1):
        pickaxe(k, M @ Matrix.Translation((e * 2.4, -0.62 - 0.2 * (e > 0), -2.0)) @ Matrix.Rotation(-e * 0.72, 4, "Y"), 6.6)
    for x in (-6.6, 6.6):
        k.tube([(x, -0.6, 21.4), (x, -0.6, 18.9)], 0.16, "mine_iron", 6)
    k.box((17.6, 0.55, 5.6), (0, -0.45, 16.3), "mine_dark", 0.18)
    s.part("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "mine_board", 0.08)
    s.weight = 0.8


def shoring(s, x0, x1, y, h, boards=4, lean=0.05):
    """Boards held against the rock by posts."""
    k = s.k
    tall = (h - 0.6) / boards                                # board against board: no dark gaps between them
    for i in range(boards):
        k.box((x1 - x0 + 1.2 + (0.7 if i % 2 else 0), 0.5, tall - 0.08), ((x0 + x1) / 2 + (0.25 if i % 2 else -0.2), y + 0.75, tall * (i + 0.5)), "mine_board", 0.1)
    n = max(2, round((x1 - x0) / 7) + 1)
    for i in range(n):
        x = x0 + (x1 - x0) * i / (n - 1)
        post(k, x, y, 0, h, 1.3, bands=(h - 1.0,))
    baulk(k, (x0 - 1.0, y, h + 0.5), (x1 + 1.0, y, h + 0.5), 1.2, 1.6)


def moss(s, spots):
    """A soft cushion of clover and moss at (x, y, z, size)."""
    for x, y, z, r in spots:
        s.ivy((x, y, z - 0.1), (r, r * 0.8, r * 0.34), 7, 1.9, "clover")


def cliff_a(s):
    """Broad shelves of brown rock."""
    for a in ((-12.4, 0.4, 14, 13, 24, 4), (0.4, 1.4, 16, 13, 28, 5), (12.6, 0.4, 14, 13, 23, 4), (-6.0, 4.2, 12, 9, 29, 5), (7.0, 4.2, 12, 9, 29, 5), (-4.8, -5.2, 10, 6, 8.0, 2), (13.4, -4.8, 8, 6, 6.0, 1), (-15.0, -4.6, 6, 5, 4.4, 1)):
        SP.strata(s, "mine_rock", *a)
    s.weight = 0.55


def cliff_b(s):
    """Rock held back with boards and posts."""
    for a in ((-9.4, 1.0, 13, 12, 24, 4), (9.4, 1.0, 13, 12, 25.5, 4), (0, 3.4, 14, 10, 29, 5)):
        SP.strata(s, "mine_rock", *a)
    s.rock((9, 5, 4.6), (-10.6, -5.2, 0), "mine_rock")
    shoring(s, -4.4, 9.4, -6.6, 13.0)
    hang_lantern(s, 2.6, -7.9, 13.0, 0.9, 1.15)
    s.k.box((0.5, 1.8, 0.5), (2.6, -7.3, 13.1), "mine_iron", 0.06)
    for x, y, q in ((-4.0, -8.6, 2.2), (11.8, -7.6, 2.8)):
        chunk(s, q, (x, y, 0), "mine_rock")
    s.weight = 0.6


def cliff_c(s):
    """A wide wall with an old side passage, boarded up."""
    k = s.k
    for a in ((-17.4, 0.6, 13, 13, 25, 4), (17.6, 0.6, 13, 13, 23.5, 4), (0, 5.4, 25, 8, 28, 5), (-20.6, -4.8, 6, 5, 5.6, 1), (21.4, -4.6, 6, 6, 7.0, 2)):
        SP.strata(s, "mine_rock", *a)
    s.rock((27, 11, 9.0), (0, 0.8, 17.4), "mine_rock", yaw=0.0)
    s.rock((9, 11, 19.0), (-9.4, 0.8, 0), "mine_rock", yaw=0.0)
    s.rock((9, 11, 19.0), (9.4, 0.8, 0), "mine_rock", yaw=0.0)
    k.box((10.6, 0.6, 14.4), (0, -2.0, 7.2), "dark", 0.0)
    for e in (-1, 1):
        post(k, e * 5.6, -4.6, 0, 13.8, 1.7, bands=(1.6, 12.2))
    baulk(k, (-7.6, -4.6, 14.7), (7.6, -4.6, 14.7), 1.8, 1.9)
    for z, t in ((2.0, 0.05), (4.6, -0.07), (7.4, 0.10), (10.2, -0.05), (12.3, 0.03)):
        k.box((13.4, 0.42, 1.7), (0, 0, 0), "mine_board", 0.1, M=Matrix.Translation((0.2, -5.7, z)) @ Matrix.Rotation(t, 4, "Y"))
    k.box((5.2, 0.3, 2.2), (0, 0, 0), "mine_red", 0.12, M=Matrix.Translation((0.4, -6.15, 8.4)) @ Matrix.Rotation(-0.08, 4, "Y"))
    k.box((3.8, 0.3, 0.42), (0, 0, 0), "mine_cream", 0.06, M=Matrix.Translation((0.4, -6.3, 8.4)) @ Matrix.Rotation(-0.08, 4, "Y"))
    hang_lantern(s, 5.6, -6.4, 13.2, 0.6, 1.1)
    baulk(k, (5.6, -4.6, 13.3), (5.6, -7.0, 13.3), 0.5, 0.5, (0, 0, 1), "mine_dark", False)
    for x, y, q in ((-8.4, -7.0, 2.6), (8.6, -7.2, 3.0)):
        chunk(s, q, (x, y, 0), "mine_rock")
    s.weight = 0.55


def tunnel_rocks(s, H, S):
    for e in (-1, 1):
        for x, y, a, b, c in ((H + 4.6, -3.0, 8.4, 9.0, 13.0), (H + 9.6, -2.4, 9.4, 11.0, 19.0), (H + 15.0, -1.6, 9.0, 11.0, 23.0), (H + 9.4, -7.8, 5.0, 4.4, 4.2)):
            s.rock((a, b, c * s.rng.uniform(0.95, 1.05)), (e * x, y, 0), "mine_rock")
    for x, y, z, a, b, c in ((-9, 2, 13.4, 15, 12, 9), (9, 2, 13.4, 15, 12, 10), (0, 1.8, 18.6, 24, 12, 8.4), (0.6, 3.4, 24.0, 19, 9, 5.0)):
        s.rock((a, b, c), (x, y, z), "mine_rock", bevel=0.07)


def mouth_a(s):
    """A proper mine door: squared timbers, a lamp over it and rails running out."""
    k = s.k
    H, S = JP.tunnel(s, "minea", "mine_throat")
    tunnel_rocks(s, H, S)
    JP.clear_opening(s)
    top = S + H
    for e in (-1, 1):
        for y in (-9.4, -7.2):
            post(k, e * (H + 1.0), y, 0, top + 0.6, 1.9, bands=(2.4, top - 2.2) if y < -9 else ())
        baulk(k, (e * (H + 0.6), -9.4, S + 2.8), (e * (H - 4.6), -9.4, top + 0.6), 1.3, 1.4, ends=False)
    baulk(k, (-H - 4.0, -9.4, top + 1.7), (H + 4.0, -9.4, top + 1.7), 2.2, 2.3)
    baulk(k, (-H - 3.0, -7.2, top + 1.6), (H + 3.0, -7.2, top + 1.6), 1.9, 2.0, key="mine_dark")
    for i in range(6):                                       # lagging over the frame
        x = -8.4 + 3.36 * i
        k.box((3.0, 5.4, 0.7), (x, -7.6, top + 3.1 + 0.1 * (i % 2)), "mine_deck", 0.1)
    hang_lantern(s, 0, -10.9, top + 1.4, 0.5, 1.2)
    k.box((0.7, 2.4, 0.7), (0, -10.4, top + 1.6), "mine_iron", 0.08)
    track(k, -15.0, -4.4)
    for x, y, q in ((-H - 3.4, -11.6, 2.8), (H + 4.4, -11.4, 2.2)):
        chunk(s, q, (x, y, 0), "mine_rock")
    s.weight = 0.8


def mouth_b(s):
    """A rough way through the rock, propped with crooked logs."""
    k = s.k
    H, S = JP.tunnel(s, "mineb", "mine_throat")
    tunnel_rocks(s, H, S)
    SP.rock_ring(s, H, S, "mine_rock", 7)
    JP.clear_opening(s)
    for e, lean in ((-1, 0.6), (1, -0.4)):
        k.tube(sm([V(e * (H + 1.6), -11.0, 0), V(e * (H + 1.4) + lean, -11.2, 7), V(e * (H + 0.9), -11.2, S + H - 0.4)]), 1.0, "mine_dark_v", 10)
    k.tube(sm([V(-H - 4.6, -11.2, S + H - 0.2), V(0, -11.5, S + H + 1.1), V(H + 4.4, -11.2, S + H + 0.1)]), 1.1, "mine_timber", 10)
    for e in (-1, 1):
        k.lathe([(1.22, -0.45), (1.3, 0), (1.22, 0.45)], 12, "rope", M=Matrix.Translation((e * (H + 1.0), -11.2, S + H - 0.6)))
    hang_lantern(s, H + 3.4, -11.4, S + H - 0.4, 1.6, 1.15)
    barrel(k, -H - 4.8, -11.6)
    chunk(s, 2.8, (-H - 8.0, -10.4, 0), "mine_rock")
    chunk(s, 2.4, (H + 5.4, -11.6, 0), "mine_rock")
    s.weight = 0.8


def textures():
    """The first tunnel's swirl in lamp gold (A) and deep teal (B)."""
    import os

    import bpy
    import numpy as np
    for tag, order, gain in (("minea", [2, 1, 0], (1.40, 1.12, 0.40)), ("mineb", [0, 1, 2], (0.45, 1.30, 0.95))):
        for src in ("w1_void", "w1_void_swirl"):
            if os.path.exists(SA.tex("%s_%s.png" % (src, tag))):
                continue
            im = bpy.data.images.load(SA.tex(src + ".png"))
            w, h = im.size
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[::-1]
            W1.save_png("%s_%s.png" % (src, tag), np.clip(a[..., order] * 255 * np.array(gain), 0, 255), a[..., 3] * 255 if "swirl" in src else None)
            bpy.data.images.remove(im)


# ---------------------------------------------------------------------------
# The hub, and what every zone of the mine can use
# ---------------------------------------------------------------------------

def lanternpost(s):
    k = s.k
    post(k, 0, 0, 0, 10.4, 1.0, bands=(1.0,))
    k.box((2.2, 2.2, 0.7), (0, 0, 0.35), "mine_dark", 0.14)
    baulk(k, (0, 0.7, 9.6), (0, -3.4, 9.6), 0.75, 0.8, (0, 0, 1), "mine_timber")
    k.beam((0, -0.4, 7.6), (0, -2.2, 9.3), 0.5, 0.5, (1, 0, 0), "mine_dark", 0.06)
    hang_lantern(s, 0, -2.7, 9.3, 0.4, 1.3)
    s.weight = 1.1


def crates(s):
    k = s.k
    crate(k, -1.9, 0.3, 0, 3.6, 3.4, 3.2, 0.1)
    crate(k, 2.1, 0.2, 0, 3.4, 3.4, 3.0, -0.12)
    M = crate(k, -0.2, 0.3, 3.2, 3.2, 3.0, 2.6, 0.32)
    k.box((1.9, 0.12, 0.9), (0, -1.58, 1.3), "mine_red", 0.05, M=M)
    crate(k, 0.6, -2.9, 0, 2.4, 2.2, 1.7, 0.5)


def barrels(s):
    k = s.k
    barrel(k, -1.5, 0.4)
    barrel(k, 1.5, 0.5)
    barrel(k, 0.1, -1.9, r=1.15, h=2.9)
    lantern(s, -1.5, 0.4, 3.3, 0.95)


def toolrack(s):
    k = s.k
    for x in (-3.4, 3.4):
        post(k, x, 0, 0, 5.8, 0.7)
        baulk(k, (x, 1.6, 0.3), (x, 0.1, 4.2), 0.45, 0.45, (1, 0, 0), "mine_dark", False)
    for z in (1.5, 4.6):
        baulk(k, (-4.1, 0, z), (4.1, 0, z), 0.6, 0.55)
    lean = Matrix.Rotation(-0.13, 4, "X")
    for i, x in enumerate((-2.3, -0.75, 0.85, 2.4)):
        M = Matrix.Translation((x, -1.05, 0.05)) @ lean
        if i % 2:
            shovel(k, M, 5.4)
        else:
            pickaxe(k, M @ Matrix.Rotation(0.5, 4, "Z"), 5.6)


def officehouse(s):
    """The foreman's office: a board cabin with a porch, a stovepipe and a lamp by the door."""
    k = s.k
    W, D, H = 14.0, 10.0, 8.6
    k.box((W + 1.0, D + 1.0, 0.9), (0, 0, 0.45), "mine_dark", 0.12)
    k.box((W + 1.0, 4.4, 0.7), (0, -D / 2 - 2.4, 0.35), "mine_deck", 0.1)
    k.box((W, D, H), (0, 0, 0.9 + H / 2), "mine_board", 0.1)
    for x in (-W / 2, W / 2):
        for y in (-D / 2, D / 2):
            post(k, x, y, 0.4, H + 1.0, 0.9)
    k.prism([(-D / 2, H + 0.8), (D / 2, H + 0.8), (0, H + 5.2)], -W / 2 + 0.05, W / 2 - 0.05, "mine_board_v", axis="X")
    for e in (-1, 1):                                        # the roof, in three overlapping courses
        for i in range(3):
            t0, t1 = i / 3, (i + 1) / 3 + 0.05
            a, b = V(0, e * (D / 2 + 1.4), H + 0.1), V(0, 0, H + 5.7)
            k.beam(a.lerp(b, t0), a.lerp(b, min(1, t1)), W + 2.4, 0.45, (0, e * 0.6, 1), "mine_roof", 0.08)
    baulk(k, (-W / 2 - 1.4, 0, H + 6.0), (W / 2 + 1.4, 0, H + 6.0), 0.9, 0.9, (0, 0, 1), "mine_dark")
    yf = -D / 2 - 4.0
    for x in (-6.6, 6.6):
        post(k, x, yf, 0.6, 7.2, 0.7)
    baulk(k, (-7.6, yf, 7.5), (7.6, yf, 7.5), 0.7, 0.8)
    k.beam((0, yf - 1.0, 7.7), (0, -D / 2 + 0.2, 9.0), W + 2.0, 0.4, (0, -0.2, 1), "mine_roof", 0.08)
    y = -D / 2
    k.box((3.4, 0.4, 6.4), (-2.6, y - 0.1, 4.1), "mine_dark_v", 0.08)                   # door
    k.box((2.7, 0.4, 5.8), (-2.6, y - 0.25, 3.9), "mine_teal", 0.1)
    k.box((0.3, 0.4, 0.3), (-1.6, y - 0.55, 3.9), "mine_brass", 0.08)
    g = s.part("Glow")
    for cx, w in ((3.2, 3.4),):                              # lit window
        k.box((w + 0.8, 0.4, 3.4), (cx, y - 0.1, 5.0), "mine_dark", 0.08)
        g.box((w, 0.3, 2.6), (cx, y - 0.24, 5.0), "mine_glow", 0.02)
        k.box((0.24, 0.3, 2.6), (cx, y - 0.4, 5.0), "mine_dark_v", 0.03)
        k.box((w, 0.3, 0.24), (cx, y - 0.4, 5.0), "mine_dark", 0.03)
    k.box((6.4, 0.4, 1.7), (0, yf - 0.55, 8.2), "mine_cream", 0.12)                     # a plain painted board
    for x in (-2.0, 0, 2.0):
        k.box((1.2, 0.2, 0.7), (x, yf - 0.8, 8.2), "mine_red", 0.06)
    k.tube([(4.4, 1.6, 9.0), (4.4, 1.6, 15.4)], 0.55, "mine_iron", 10)
    k.lathe([(0.95, 0), (0.9, 0.2), (0, 0.9)], 10, "mine_iron", at=(4.4, 1.6, 15.7))
    barrel(k, 5.4, -D / 2 - 1.7, 0.7, 1.1, 2.8)
    lantern(s, 5.4, -D / 2 - 1.7, 3.3, 0.9)
    s.weight = 0.9


def headframe(s):
    """The winding tower: four legs, a spoked wheel on top and the cage below."""
    k = s.k
    top = 24.0
    legs = [(e * 5.4, f * 4.8, e * 2.2, f * 2.0) for e in (-1, 1) for f in (-1, 1)]
    for x0, y0, x1, y1 in legs:
        baulk(k, (x0, y0, 0), (x1, y1, top), 1.3, 1.3, (0, 1, 0), "mine_timber_v", False)
        k.box((2.6, 2.6, 1.0), (x0, y0, 0.5), "mine_rock", 0.2)
    at = lambda t: (5.4 + (2.2 - 5.4) * t, 4.8 + (2.0 - 4.8) * t, top * t)
    for t in (0.36, 0.66, 0.97):
        x, y, z = at(t)
        for f in (-1, 1):
            baulk(k, (-x - 0.6, f * y, z), (x + 0.6, f * y, z), 0.9, 0.8, (0, 0, 1), "mine_dark")
            baulk(k, (f * x, -y - 0.6, z), (f * x, y + 0.6, z), 0.9, 0.8, (0, 0, 1), "mine_dark")
    for t0, t1 in ((0.38, 0.64), (0.68, 0.95)):
        x0, y0, z0 = at(t0)
        x1, y1, z1 = at(t1)
        for f in (-1, 1):
            baulk(k, (f * x0, -y0, z0), (f * x1, y1, z1), 0.55, 0.5, (1, 0, 0), "mine_timber", False)
            baulk(k, (-x0, f * y0, z0), (x1, f * y1, z1), 0.55, 0.5, (0, 1, 0), "mine_timber", False)
    k.box((6.4, 5.8, 0.6), (0, 0, top + 0.3), "mine_deck", 0.1)
    W = Matrix.Translation((0, 0, top + 4.0)) @ FRONT                        # the wheel
    k.lathe([(3.1, -0.4), (3.5, -0.5), (3.3, 0), (3.5, 0.5), (3.1, 0.4)], 28, "mine_red", M=W, closed=True)
    k.lathe([(0, -0.8), (0.7, -0.8), (0.7, 0.8), (0, 0.8)], 12, "mine_iron", M=W)
    for i in range(6):
        d = V(math.cos(TAU * i / 6), 0, math.sin(TAU * i / 6))
        k.tube([V(0, 0, top + 4.0) + d * 0.5, V(0, 0, top + 4.0) + d * 3.2], 0.2, "mine_iron", 6)
    for f in (-1, 1):
        baulk(k, (-2.6, f * 1.3, top + 0.5), (0, f * 1.3, top + 4.3), 0.6, 0.5, (0, 1, 0), "mine_dark", False)
        baulk(k, (2.6, f * 1.3, top + 0.5), (0, f * 1.3, top + 4.3), 0.6, 0.5, (0, 1, 0), "mine_dark", False)
    k.tube([(3.3, 0, top + 4.0), (0.4, 0, 9.2)], 0.12, "rope", 6)
    for x in (-2.2, 2.2):                                     # the cage
        for y in (-2.0, 2.0):
            k.box((0.4, 0.4, 7.4), (x, y, 4.4), "mine_iron", 0.05)
    k.box((5.0, 4.6, 0.5), (0, 0, 0.7), "mine_deck", 0.08)
    k.box((5.0, 4.6, 0.5), (0, 0, 8.2), "mine_iron", 0.12)
    for z in (2.2, 3.8):
        for y in (2.0,):
            k.box((4.6, 0.25, 0.4), (0, y, z), "mine_iron", 0.05)
        for x in (-2.2, 2.2):
            k.box((0.25, 4.2, 0.4), (x, 0, z), "mine_iron", 0.05)
    k.lathe([(0.7, 0), (0.5, 0.6), (0, 0.8)], 10, "mine_brass", at=(0, 0, 8.4))
    hang_lantern(s, 0, -4.0, 8.4, 0.3, 1.1)
    k.box((0.5, 2.0, 0.5), (0, -3.4, 8.5), "mine_iron", 0.06)
    s.weight = 0.85


MODELS = {
    "MineGate": minegate, "MineCliff_A": cliff_a, "MineCliff_B": cliff_b, "MineCliff_C": cliff_c, "MineMouth_A": mouth_a, "MineMouth_B": mouth_b,
    "MineLanternPost": lanternpost, "MineCrates": crates, "MineBarrels": barrels, "MineToolRack": toolrack, "MineOfficeHouse": officehouse, "MineHeadFrame": headframe,
}
PACKS = {
    "Mine": [n for n in MODELS if not n.startswith(("MineCliff", "MineMouth"))],
    "MineCliffs": [n for n in MODELS if n.startswith("MineCliff")],
    "MineMouths": [n for n in MODELS if n.startswith("MineMouth")],
}
