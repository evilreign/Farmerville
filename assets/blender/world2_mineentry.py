"""The way in from World 1 (W2Pack_MineEntry): the tunnel the player dug through, at the back of World 2's hub.

It goes 36 studs into the rock and ends in the dark, so that it seems to go on. Four things make that: its walls, frames and rails
get darker section by section, it narrows a little, the frames stand closer and closer, and three see-through black sheets (Shade1 to
Shade3) hang before the black end (Void). The mouth is at y = 0 and the tunnel runs to +Y. World 2's builder lets only West and East
collide: World2Layout.ENTRY and the hub's boundary keep players inside.
A builder gets a world1_props.Site; front faces -Y, as in world2_mine.py, whose paints and pieces these are.
"""
import math

from mathutils import Matrix

import buildings as B
import world1_mine as M1
import world2_mine as M2

V = B.V
HALF, TALL, DEEP = 7.4, 12.6, 36.0                           # half the width, the height, and how far in the black is
FRAMES = (6.0, 12.6, 18.4, 23.4, 27.6, 31.2)
SHADES = (25.4, 28.8, 32.4)
STEP = 2.4                                                   # length of a section of wall
ROCK = dict(c0=(100, 78, 72), c1=(168, 138, 116), band=(86, 66, 66), g0=(150, 122, 100), g1=(196, 166, 136))


def light(y):
    """How bright things are y studs in."""
    t = min(1, max(0, (y - 5.0) / 27.0))
    return 1 - 0.86 * t * t * (3 - 2 * t)


def narrow(y):
    return 1 - 0.2 * y / DEEP


def dim(key, y):
    """The paint `key` as dark as it is y studs in."""
    step = round(light(y) * 16)
    if step >= 16:
        return key
    name = "%s_dim%d" % (key, step)
    if name not in B.PAINTS:
        kind, spec = B.PAINTS[key]
        B.PAINTS[name] = (kind, {k: tuple(c * step / 16 for c in v) if isinstance(v, tuple) else v for k, v in spec.items()})
    return name


B.PAINTS.update({
    "mine_dug": ("sunrock", dict(ROCK, moss=1.9)), "mine_trod": M2.sol((142, 104, 72), (178, 136, 96), 0.35),
    "mine_heap": M2.sol((116, 84, 62), (160, 120, 88), 0.35), "mine_ember": M2.sol((196, 132, 66), (220, 156, 84)),
})
B.FINISH["mine_heap"] = B.FINISH["mine_trod"] = dict(edge_amt=0.0)


class TunnelKit(B.Kit):
    """A kit seen from the middle of the tunnel: each face looks at the point 5 studs over the rails beside it."""

    def to_object(self, name):
        o = super().to_object(name)
        for f in o.data.polygons:
            if f.normal.dot(V(0, f.center.y, 5) - f.center) < 0:
                f.flip()
        o.data.update()
        return o


def walls(s):
    """Rock walls, roof and floor, knobbly as a pickaxe leaves them."""
    t = s.kits["Throat"] = TunnelKit("Throat")
    shape = [(-1.02, 0), (-1.07, 0.26), (-1.08, 0.55), (-1.05, 0.84), (-0.82, 1.01), (-0.4, 1.06), (0, 1.09), (0.4, 1.06), (0.82, 1.01), (1.05, 0.84), (1.08, 0.55), (1.07, 0.26), (1.02, 0)]
    n = round((DEEP + 0.6) / STEP)
    rings = []
    for i in range(n + 1):
        y, q = i * STEP, narrow(i * STEP)
        rough = 0.0 if i == 0 else 0.42
        ring = []
        for x, z in shape:
            up = 0.0 if z == 0 else z * TALL * q + s.rng.uniform(-rough, rough)
            ring.append(V(x * HALF * q + (s.rng.uniform(-rough, rough) if z else 0), y + (s.rng.uniform(-rough, rough) if 0 < z and 0 < i < n else 0), up + (0.22 if i and not z else 0)))
        rings.append(ring)
    for i in range(n):
        y = (i + 0.5) * STEP
        t.loft([rings[i], rings[i + 1]], dim("mine_dug", y), caps=False, closed=False)
        t.loft([[rings[j][0], rings[j][-1]] for j in (i, i + 1)], dim("mine_trod", y), caps=False, closed=False)
    f = s.part("Frames")
    for i, y in enumerate((3.2, 9.4, 15.6, 21.0, 25.6, 29.6)):   # boulders the pickaxe went round, between each two frames
        q, e = narrow(y), 1 if i % 2 else -1
        for x, tall in ((e, (5.0, 7.4, 4.2)[i % 3]), (-e, (8.6, 3.4, 6.4)[i % 3])):
            s.rock((3.8 * q, 4.6 * q, tall * q), (x * HALF * q * 1.10, y + s.rng.uniform(-0.5, 0.5), 0), dim("mine_rock", y), yaw=s.rng.uniform(-0.5, 0.5), kit=f)


def frames(s):
    k = s.part("Frames")
    for i, y in enumerate(FRAMES):
        q = narrow(y)
        x, top = HALF * q - 0.7, TALL * q * 0.9
        w = 1.35 * q
        for e in (-1, 1):
            M2.post(k, e * x, y, 0, top, w, dim("mine_timber_v", y))
            M2.baulk(k, (e * x, y, top - 3.0 * q), (e * (x - 2.8 * q), y, top + 0.1), 0.85 * q, 0.95 * q, key=dim("mine_dark", y), ends=False)
        M2.baulk(k, (-x - 0.9, y, top + 0.6), (x + 0.9, y, top + 0.6), 1.4 * q, 1.5 * q, key=dim("mine_timber", y), ends=False)
        if i < 4:                                            # boards that hold the roof up from this frame to the next
            to = FRAMES[i + 1]
            for x0 in (-3.4, 0.2, 3.7):
                k.box((1.9, to - y + 0.8, 0.35), (x0 * q, (y + to) / 2, top + 1.35 * q), dim("mine_deck", (y + to) / 2), 0.06)


def rails(s):
    """A track from the hub's floor into the dark."""
    k = s.part("Rails")
    y = -9.0
    while y < DEEP - 1:
        k.box((6.2, 1.15, 0.34), (0.1 * math.sin(y * 3.1), y, 0.17 + (0.2 if y > 0 else 0)), dim("mine_dark", y), 0.08)
        y += 2.5
    y = -9.6
    while y < DEEP - 0.5:
        to = min(DEEP, y + 3.8)
        for e in (-1, 1):
            z = 0.2 if y > 0 else 0.1
            k.box((0.52, to - y, 0.12), (e * M2.RAIL, (y + to) / 2, 0.38 + z), dim("mine_rust", (y + to) / 2), 0.0)
            k.box((0.28, to - y, 0.34), (e * M2.RAIL, (y + to) / 2, 0.58 + z), dim("mine_steel", (y + to) / 2), 0.0)
        y = to


def lamps(s):
    """One over the mouth and one inside that shine, and one far in that is only painted: a glimmer in the dark."""
    k = s.k
    k.box((0.7, 3.2, 0.7), (0, -2.0, TALL + 1.5), "mine_iron", 0.08)
    M2.hang_lantern(s, 0, -3.0, TALL + 1.4, 0.5, 1.2)
    q = narrow(FRAMES[1])
    M2.hang_lantern(s, -HALF * q + 3.0, FRAMES[1] - 1.0, TALL * q * 0.9 + 0.2, 0.6, 1.0)
    y, q = FRAMES[3], narrow(FRAMES[3])
    x, z = HALF * q - 2.8, TALL * q * 0.9 - 3.2
    k.tube([(x, y - 0.9, z + 3.2), (x, y - 0.9, z + 2.4)], 0.09, "mine_iron", 5)
    k.lathe([(0.7, 0), (0.6, 0.4)], 10, "mine_dark", at=(x, y - 0.9, z))
    k.lathe([(0.46, 0.4), (0.58, 0.8), (0.58, 1.3), (0.45, 1.7)], 10, "mine_ember", at=(x, y - 0.9, z))
    k.lathe([(0.7, 1.7), (0.5, 2.1), (0, 2.5)], 10, "mine_dark", at=(x, y - 0.9, z))


def rocks(s):
    """The rock it comes out of. In the game its front looks north, so -X is east. West and East stand on the floor; what hangs over the way is in the Body."""
    for e, side in ((-1, "East"), (1, "West")):
        k = s.part(side)
        for x, y, a, b, c in ((HALF + 4.9, 4.6, 8.0, 9.4, 14.0), (HALF + 10.2, 3.6, 9.4, 11.0, 19.5), (HALF + 16.0, 2.0, 9.4, 11.0, 23.5), (HALF + 10.4, -2.6, 5.0, 4.6, 4.4)):
            s.rock((a, b, c * s.rng.uniform(0.95, 1.05)), (e * x, y, 0), "mine_rock", kit=k)
        M2.post(k, e * (HALF + 0.9), -0.4, 0, TALL + 0.6, 1.9, bands=(2.4, TALL - 2.2))
    for x, y, z, a, b, c in ((-9, 6.4, TALL + 1.0, 15, 12, 9), (9, 6.4, TALL + 1.0, 15, 12, 10), (0, 6.2, TALL + 5.6, 24, 12, 8.4), (0.6, 7.6, TALL + 11.0, 21, 11, 7.0),
                             (-14, 7.6, TALL + 9.0, 14, 11, 7.0), (14, 7.6, TALL + 9.0, 14, 11, 7.6)):
        s.rock((a, b, c), (x, y, z), "mine_rock", bevel=0.07)


def mouth(s):
    k = s.k
    for e in (-1, 1):
        M2.baulk(k, (e * (HALF + 0.5), -0.4, TALL - 3.8), (e * (HALF - 4.0), -0.4, TALL + 0.6), 1.3, 1.4, ends=False)
    M2.baulk(k, (-HALF - 4.0, -0.4, TALL + 1.7), (HALF + 4.0, -0.4, TALL + 1.7), 2.2, 2.3)
    for i in range(6):                                       # boards over the frame
        k.box((3.0, 4.4, 0.7), (-8.4 + 3.36 * i, 1.4, TALL + 3.1 + 0.1 * (i % 2)), "mine_deck", 0.1)
    # what was dug out lies to both sides, with the pickaxe that did it
    M1.mound(s.part("West"), HALF + 5.0, -5.4, 5.4, 4.6, 4.2, "mine_heap", 11.0)
    M1.mound(s.part("East"), -HALF - 5.8, -4.0, 4.6, 3.8, 3.4, "mine_heap", 23.0)
    s.rock((3.6, 3.2, 2.8), (HALF + 9.4, -7.4, 0), "mine_rock", kit=s.part("West"))
    s.rock((2.8, 2.6, 2.4), (-HALF - 2.6, -6.4, 0), "mine_rock", kit=s.part("East"))
    M2.pickaxe(k, Matrix.Translation((HALF + 4.4, -9.6, 0.1)) @ Matrix.Rotation(-0.16, 4, "Y") @ Matrix.Rotation(-0.42, 4, "X"), 6.0)
    M2.shovel(k, Matrix.Translation((-HALF - 6.4, -7.6, 0.2)) @ Matrix.Rotation(0.12, 4, "Y") @ Matrix.Rotation(-0.36, 4, "X"), 5.6)


def entrymouth(s):
    walls(s)
    frames(s)
    rails(s)
    rocks(s)
    mouth(s)
    lamps(s)
    for i, y in enumerate(SHADES):
        s.part("Shade%d" % (i + 1)).box((HALF * 2.4, 0.1, TALL * 1.2), (0, y, TALL * 0.6), "blackpaint", 0.0)
    s.part("Void").box((HALF * 2.4, 0.3, TALL * 1.2), (0, DEEP, TALL * 0.6), "blackpaint", 0.0)
    s.weight = 1.0


MODELS = {"MineEntryMouth": entrymouth}
