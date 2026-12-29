"""The abandoned mine at the end of World 1, the way down into World 2 (W1Pack_SavannahMine).

    python assets/blender/world1_packs.py --only SavannahMine [--draft] --no-textures
    python assets/blender/world1_mine_view.py                    # pictures: buried, half dug, open

One model, W1_AbandonedMine: a doorway in the red rock, and what buries it. Every piece of that is a mesh of its own,
because the game takes them away one by one while the player digs (src/client/AbandonedMine.luau): Boulder1.., Plank1.. and
Dirt1... Spoil1 and Spoil2 are the heaps beside it that grow meanwhile. Front faces -Y, 1 metre = 1 stud.
Same rules as everywhere in World 2's art: no holes, no clusters of small round things (docs/WORLD2.md).

Two more models are what the player holds while digging: W1_MinePickaxe for the stone, W1_MineShovel for the soil. One part
each, "Body", the handle straight up +Z at x = 0, y = 0. Pictures of them: python assets/blender/mine_tools_view.py
"""
import math

from mathutils import Matrix, Vector, noise

import buildings as B
import world1 as W1
import world1_props as P
import world1_savannah_props as SP
import world2_mine as M2

V, TAU = B.V, math.tau
sol = P.sol
HALF, TALL = 6.2, 12.6                                       # the doorway: half its width, and its height
FRONT_Y = -9.0                                               # its timbers stand here
DARK_Y = 38.0                                                # the tunnel behind them ends in the black here
DOWN_Y, SLOPE = 0.0, 0.2                                     # where its floor starts to go down, and how steeply
FRAMES = (-3.6, 4.6, 12.0, 18.6, 24.2, 28.8, 32.6)
SHADES = (24.0, 29.0, 33.8)

B.PAINTS.update({
    "soil_a": sol((150, 82, 56), (204, 126, 84), 0.35), "soil_b": sol((136, 74, 54), (188, 112, 78), 0.35),
    "soil_c": sol((164, 92, 60), (216, 140, 94), 0.35), "soil_fresh": sol((122, 68, 52), (172, 104, 76), 0.4),
    "mine_way": ("sunrock", dict(c0=(98, 58, 50), c1=(164, 104, 82), band=(82, 50, 48), g0=(138, 88, 68), g1=(186, 128, 100), moss=1.9)),
    "mine_path": sol((132, 82, 60), (172, 114, 82), 0.35), "mine_ember": sol((226, 158, 84), (246, 186, 110)), "mine_ember_far": sol((150, 98, 50), (172, 116, 62)),
})
for _k in ("soil_a", "soil_b", "soil_c", "soil_fresh"):      # loose earth has no worn, pale edges
    B.FINISH[_k] = dict(edge_amt=0.0)


def k_toolwood(N, c0, c1, axis="z"):
    """Old wood seen from close by: long grain along the axis, no gaps between boards."""
    a = dict(x=N.x, y=N.y, z=N.z)
    at = lambda across, along: N.combine(*(N.scaled(a[i], along if i == axis else across) for i in "xyz"))
    grain, streak, wear = N.vnoise(at(9.0, 0.55), 1.0, 3.0, 0.55), N.vnoise(at(24.0, 0.9), 1.0, 2.0), N.vnoise(at(1.5, 1.1), 1.0, 2.0)
    col = N.mix(N.centred(N.math("ADD", N.scaled(grain, 0.7), N.scaled(wear, 0.3)), 4.0), srgb(c0), srgb(c1))
    return N.mix(N.maprange(streak, 0.53, 0.64, 0.0, 0.65), col, N.mul(srgb(c0), 0.68))


def k_toolsteel(N, c0, c1, bright, z=None, y=None):
    """Worn steel. It is rubbed bright toward the end that works: from z[0] down to z[1], or from |y| = y[0] out to y[1]."""
    n = N.vnoise(N.obj, 1.7, 2.0)
    col = N.mix(N.math("ADD", N.centred(N.brush(0.9), 1.0), N.scaled(N.math("SUBTRACT", n, 0.5), 1.1), clamp=True), srgb(c0), srgb(c1))
    far, ends = (N.z, z) if z else (N.math("ABSOLUTE", N.y), y)
    far = N.math("ADD", far, N.scaled(N.math("SUBTRACT", N.vnoise(N.obj, 2.6, 2.0), 0.5), 0.5))
    return N.mix(N.maprange(far, ends[0], ends[1], 0.0, 0.85), col, srgb(bright))


srgb = B.srgb
B.KINDS.update(toolwood=k_toolwood, toolsteel=k_toolsteel)
_steel = dict(c0=(126, 132, 146), c1=(176, 184, 196), bright=(218, 224, 230))
B.PAINTS.update({
    "tool_wood": ("toolwood", dict(c0=(150, 104, 68), c1=(210, 162, 110))),
    "tool_grip": ("toolwood", dict(c0=(108, 74, 54), c1=(158, 112, 78), axis="x")),
    "tool_end": sol((196, 152, 104), (226, 186, 134), 0.8), "tool_iron": sol((78, 82, 94), (118, 124, 138), 0.9),
    "tool_pick": ("toolsteel", dict(_steel, y=(0.75, 1.4))), "tool_blade": ("toolsteel", dict(_steel, z=(0.62, 0.02))),
})
# They are held in a hand and seen from close by: narrow worn edges and close shadows, as on the hammer.
for _k in ("tool_wood", "tool_grip", "tool_end", "tool_iron", "tool_pick", "tool_blade"):
    B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.6, edge_amt=0.3, edge_r=0.035, top=0.08)


def light(y):
    """How bright things are y studs from the doorway's frame."""
    t = min(1, max(0, (y - 9.0) / 42.0))
    return 1 - 0.88 * t * t * (3 - 2 * t)


def dim(key, y):
    """The paint `key` as dark as it is y studs in."""
    step = round(light(y) * 20)
    if step >= 20:
        return key
    name = "%s_deep%d" % (key, step)
    if name not in B.PAINTS:
        kind, spec = B.PAINTS[key]
        B.PAINTS[name] = (kind, {k: tuple(c * step / 20 for c in v) if isinstance(v, tuple) else v for k, v in spec.items()})
        if key in B.FINISH:
            B.FINISH[name] = B.FINISH[key]
    return name


def drop(y):
    """How far the tunnel's floor has gone down, y in the model's own studs."""
    t = max(0.0, y - DOWN_Y)
    return SLOPE * (t * t / 12 if t < 6 else t - 3)


class DownKit(B.Kit):
    """A kit whose pieces are laid out along a level tunnel, and follow its floor down when they are done."""
    inside = False

    def to_object(self, name):
        o = super().to_object(name)
        if self.inside:                                      # each face looks at the point 5 studs over the rails beside it
            for f in o.data.polygons:
                if f.normal.dot(V(0, f.center.y, 5) - f.center) < 0:
                    f.flip()
        for v in o.data.vertices:
            v.co.z -= drop(v.co.y)
        o.data.update()
        return o


def way_in(s):
    """The tunnel behind the doorway. It goes down into the rock and fades to black: its paints get darker section by section, it
    narrows, its frames stand closer and closer, and see-through black sheets (Shade1 to Shade3) hang before the black end (Void)."""
    s.below = True
    t = s.kits["Throat"] = DownKit("Throat")
    t.inside = True
    f = s.kits["Frames"] = DownKit("Frames")
    narrow = lambda y: 1 - 0.22 * (y - FRONT_Y) / (DARK_Y - FRONT_Y)
    into = lambda y: y - FRONT_Y
    shape = [(-1.02, 0), (-1.07, 0.26), (-1.08, 0.55), (-1.05, 0.84), (-0.82, 1.0), (-0.4, 1.04), (0, 1.07), (0.4, 1.04), (0.82, 1.0), (1.05, 0.84), (1.08, 0.55), (1.07, 0.26), (1.02, 0)]
    n = 22
    ys = [FRONT_Y + 0.6 + (DARK_Y + 0.6 - FRONT_Y - 0.6) * i / n for i in range(n + 1)]
    rings = []
    for i, y in enumerate(ys):
        q, r = narrow(y), 0.0 if i == 0 else 0.36
        rings.append([V(x * HALF * q + (s.rng.uniform(-r, r) if z else 0), y + (s.rng.uniform(-r, r) if z and 0 < i < n else 0), z * TALL * q + (s.rng.uniform(-r, r) if z else 0.14)) for x, z in shape])
    for i in range(n):
        y = into((ys[i] + ys[i + 1]) / 2)
        t.loft([rings[i], rings[i + 1]], dim("mine_way", y), caps=False, closed=False)
        t.loft([[rings[j][0], rings[j][-1]] for j in (i, i + 1)], dim("mine_path", y), caps=False, closed=False)
    for i, y in enumerate(FRAMES):
        q = narrow(y)
        x, top, d = HALF * q - 0.5, TALL * q * 0.92, into(y)
        for e in (-1, 1):
            M2.post(f, e * x, y, 0, top, 1.3 * q, dim("mine_timber_v", d))
            M2.baulk(f, (e * x, y, top - 2.8 * q), (e * (x - 2.5 * q), y, top + 0.1), 0.8 * q, 0.9 * q, key=dim("mine_dark", d), ends=False)
        M2.baulk(f, (-x - 0.8, y, top + 0.5), (x + 0.8, y, top + 0.5), 1.35 * q, 1.4 * q, key=dim("mine_timber", d), ends=False)
    for i, y in enumerate((1.6, 9.0, 16.0, 22.0, 27.4)):     # boulders the pickaxe went round
        q, e = narrow(y), 1 if i % 2 else -1
        s.rock((3.4 * q, 4.4 * q, (5.0, 6.6, 4.2)[i % 3] * q), (e * HALF * q * 1.12, y, 0), dim("rrock_bare", into(y)), yaw=0.3 * e, kit=f)
    y = -1.0
    while y < DARK_Y:                                        # the track goes on into the dark
        f.box((6.0 * narrow(y), 1.15, 0.34), (0.1 * math.sin(y * 3.1), y, 0.24), dim("mine_dark", into(y)), 0.08)
        y += 2.5
    y = -2.0
    while y < DARK_Y:
        to = min(DARK_Y, y + 2.6)
        for e in (-1, 1):
            f.box((0.52, to - y + 0.06, 0.12), (e * M2.RAIL, (y + to) / 2, 0.42), dim("mine_rust", into(y)), 0.0)
            f.box((0.28, to - y + 0.06, 0.34), (e * M2.RAIL, (y + to) / 2, 0.62), dim("mine_steel", into(y)), 0.0)
        y = to
    for part, at, e, paint in (("Ember1", 0, -1, "mine_ember"), ("Ember2", 3, 1, "mine_ember_far")):   # dim lanterns, few and far between
        y, g = FRAMES[at] - 0.9, s.kits.setdefault(part, DownKit(part))
        q, d = narrow(y), into(y)
        x, z = e * (HALF * q - 2.6), TALL * q * 0.92 - 3.3
        f.tube([(x, y, z + 3.4), (x, y, z + 2.4)], 0.09, dim("mine_iron", d), 5)
        f.lathe([(0.7, 0), (0.6, 0.4)], 10, dim("mine_dark", d), at=(x, y, z))
        g.lathe([(0.46, 0.4), (0.58, 0.8), (0.58, 1.3), (0.45, 1.7)], 10, paint, at=(x, y, z))
        f.lathe([(0.7, 1.7), (0.5, 2.1), (0, 2.5)], 10, dim("mine_dark", d), at=(x, y, z))
    for i, y in enumerate(SHADES):
        s.part("Shade%d" % (i + 1)).box((HALF * 2.2, 0.1, TALL * 1.2), (0, y, TALL * 0.6 - drop(y)), "blackpaint", 0.0)
    s.part("Void").box((HALF * 2.2, 0.3, TALL * 1.2), (0, DARK_Y, TALL * 0.6 - drop(DARK_Y)), "blackpaint", 0.0)


def mound(k, x, y, rx, ry, h, key, seed, z=0.0, lean=(0.0, 0.0), sides=30, rings=9, rough=0.20):
    """A heap of loose earth: a soft dome with an uneven rim and lumps in it."""
    out = []
    for i in range(rings + 1):
        t = i / rings
        q = max(1 - t, 0.04)                                  # from the rim to the top
        ring = []
        for j in range(sides):
            a = TAU * j / sides
            n = noise.noise(V(math.cos(a) * 1.5 + seed, math.sin(a) * 1.5, t * 1.7 + seed * 0.37))
            m = noise.noise(V(math.cos(a) * 3.4 * q + seed, math.sin(a) * 3.4 * q, 5.0 + seed))
            w = q * (1 + rough * 1.5 * n)
            ring.append(V(x + math.cos(a) * rx * w + lean[0] * t, y + math.sin(a) * ry * w + lean[1] * t, z + h * (1 - q ** 1.9) ** 1.15 * (1 + rough * m)))
        out.append(ring)
    k.loft(out, key)


def entrance(s):
    """A timbered doorway in the red rock, a crooked board over it, a lamp, and rails that run out into the open."""
    k = s.k
    # the rock it is cut into, stepping down to both sides
    for e in (-1, 1):
        for a in ((e * 11.0, -2.0, 8.6, 13, 17.0, 4), (e * 17.6, -1.4, 9.4, 12, 22.5 + e * 2.0, 5), (e * 12.6, -8.6, 6.6, 5.6, 7.0, 2), (e * 19.4, -7.6, 6.4, 5.4, 4.6, 1)):
            SP.strata(s, "rrock", *a, lip=0.11)
    for a in ((-7.4, 3.0, 17, 11, 27.0, 6), (6.8, 3.4, 16, 11, 31.0, 7)):
        x, y, w, d, h, n = a
        for i in range(3):                                   # only over the doorway: under it is the way in
            s.rock((w, d, 6.2), (x, y + i * 0.6, 14.4 + i * 4.6), "rrock", yaw=0.0, bevel=0.11)
    s.rock((17.5, 9.6, 5.2), (0.4, -3.0, TALL + 1.2), "rrock_bare", yaw=0.0, bevel=0.10)
    for e in (-1, 1):                                        # and beside its posts, so no sky shows past them
        s.rock((5.6, 7.0, 8.4), (e * 9.4, -2.6, 0), "rrock_bare", yaw=0.0, bevel=0.10)
        s.rock((6.4, 7.4, 8.0), (e * 9.2, -2.2, 7.6), "rrock", yaw=0.0, bevel=0.10)
    for e in (-1, 1):                                        # behind it, on both sides of the way in and over it
        s.rock((9.0, 6.0, 17.0), (e * 11.6, 5.4, 0), "rrock_bare", yaw=0.0, bevel=0.06)
    for y, top in ((10.0, 11.0), (17.0, 8.6)):
        s.rock((22, 9.0, 7.0), (0, y, top + 3.4), "rrock_bare", yaw=0.0, bevel=0.06)
        for e in (-1, 1):
            s.rock((7.0, 9.0, top + 4.0), (e * 11.4, y, 0), "rrock_bare", yaw=0.0, bevel=0.06)
    way_in(s)
    # the front frame
    for e in (-1, 1):
        M2.post(k, e * (HALF + 0.9), FRONT_Y - 0.6, 0, TALL + 0.4, 2.0, bands=(2.2, TALL - 2.0))
        M2.baulk(k, (e * (HALF + 0.5), FRONT_Y - 0.6, TALL - 4.4), (e * (HALF - 3.6), FRONT_Y - 0.6, TALL + 0.4), 1.2, 1.3, ends=False)
    M2.baulk(k, (-HALF - 4.4, FRONT_Y - 0.6, TALL + 1.4), (HALF + 4.4, FRONT_Y - 0.6, TALL + 1.4), 2.3, 2.4)
    for i in range(5):
        k.box((3.1, 4.6, 0.7), (-7.0 + 3.5 * i, FRONT_Y + 0.8, TALL + 2.9 + 0.12 * (i % 2)), "mine_deck", 0.1)
    # the board, hanging from one corner more than the other. The words are put on "Sign" by the game.
    tilt = Matrix.Translation((0, FRONT_Y - 2.1, TALL + 1.0)) @ Matrix.Rotation(SIGN_TILT, 4, "Y")
    k.box((13.6, 0.5, 4.4), (0, 0.24, 0), "mine_dark", 0.18, M=tilt)
    s.part("Sign").box((12.6, 0.36, 3.5), (0, -0.1, 0), "mine_board", 0.08, M=tilt)
    for x, z in ((-5.4, TALL + 5.6), (5.4, TALL + 5.6)):
        top = V(x, FRONT_Y - 1.4, z - 1.4)
        k.tube([top, tilt @ V(x, 0.1, 2.1)], 0.14, "mine_iron", 6)
    M2.baulk(k, (-7.4, FRONT_Y - 1.2, TALL + 4.3), (7.4, FRONT_Y - 1.2, TALL + 4.3), 1.0, 1.1, key="mine_dark")
    for e in (-1, 1):
        M2.post(k, e * 6.6, FRONT_Y - 0.9, TALL + 2.4, TALL + 4.2, 1.0, "mine_dark_v")
    # a lamp on an arm. It lights when the way is open.
    M2.baulk(k, (HALF + 0.9, FRONT_Y - 1.4, TALL - 1.2), (HALF + 0.9, FRONT_Y - 5.0, TALL - 1.2), 0.6, 0.6, key="mine_dark", ends=False)
    M2.hang_lantern(s, HALF + 0.9, FRONT_Y - 4.5, TALL - 1.4, 0.5, 1.25)
    # rails out into the open, up to a buffer
    M2.track(k, -31.5, -2.0)
    k.box((6.6, 1.0, 1.0), (0, -32.1, 1.5), "mine_dark", 0.12)
    for e in (-1, 1):
        k.box((0.9, 0.9, 1.9), (e * 2.4, -32.1, 0.95), "mine_dark_v", 0.1)
    # what the miners left
    crate = M2.crate
    crate(k, -12.6, -15.0, 0, 3.6, 3.2, 3.0, 0.22)
    crate(k, -13.0, -14.8, 3.0, 2.8, 2.6, 2.4, -0.16)
    M2.barrel(k, -9.4, -16.4)
    M2.pickaxe(k, Matrix.Translation((HALF + 4.4, FRONT_Y - 4.2, 0.2)) @ Matrix.Rotation(0.20, 4, "Y") @ Matrix.Rotation(-0.34, 4, "X"), 6.0)
    M2.shovel(k, Matrix.Translation((11.6, -20.0, 0.3)) @ Matrix.Rotation(0.16, 4, "Y") @ Matrix.Rotation(0.12, 4, "X"), 5.6)
    SP.topping(s, ((-7.6, -0.4, 28.4, 3.2), (7.0, 0.4, 28.6, 3.4), (-17.6, -3.0, 20.2, 3.0), (17.6, -3.0, 24.2, 3.0), (-12.8, -8.8, 6.8, 2.2)), "grass_r")
    s.g.puff((0.6, 3.0, 28.8), (4.0, 3.0, 1.8), 3.6, 1.0, ("rust", "rust", "gold_d"))
    s.g.bake_puffs()
    SP.tufts(s, ((-17.0, -11.4, 4.0), (16.4, -11.8, 4.2), (20.8, -10.8, 3.6), (-21.0, -10.6, 3.6)), "grass_r")
    SP.aloe(s, 15.6, -13.6, k=1.0)
    s.weight = 0.8


SIGN_TILT = math.radians(5.5)


def rubble(s):
    """The slide that buries it. Boulders and boards lie on the earth, so they go first."""
    # earth, from the front to the back: each heap leans on the next
    for i, (x, y, rx, ry, h, key) in enumerate((
        (1.0, -22.6, 10.6, 6.6, 3.8, "soil_c"), (-6.4, -17.6, 10.0, 8.8, 7.0, "soil_a"), (6.8, -17.2, 10.2, 9.0, 7.6, "soil_b"),
        (-0.4, -14.6, 11.0, 9.6, 10.0, "soil_c"), (0.4, -8.6, 9.6, 8.6, 12.0, "soil_a"))):
        mound(s.part("Dirt%d" % (i + 1)), x, y, rx, ry, h, key, 3.1 + i * 4.7)
    # boulders: few and big
    for i, (size, at, tilt) in enumerate((
        ((5.2, 4.6, 4.0), (-1.6, -24.2, 1.6), 0.1), ((6.4, 5.4, 5.0), (7.6, -20.2, 3.6), -0.12), ((5.6, 5.0, 4.4), (-7.6, -20.4, 3.4), 0.14),
        ((7.0, 6.0, 5.4), (0.8, -17.8, 6.2), 0.08), ((5.0, 4.6, 4.2), (-5.0, -13.0, 7.2), -0.1), ((4.6, 4.2, 4.0), (5.4, -12.4, 7.8), 0.12))):
        s.rock(size, at, "rrock_bare" if i % 2 else "rrock", tilt=tilt, bevel=0.12, kit=s.part("Boulder%d" % (i + 1)))
    # broken boards across the slide
    for i, (a, b) in enumerate((((-9.6, -20.6, 7.6), (1.8, -21.4, 4.4)), ((9.4, -15.0, 10.6), (-0.4, -19.6, 9.8)), ((-8.0, -11.8, 12.2), (3.0, -13.2, 9.6)))):
        k = s.part("Plank%d" % (i + 1))
        k.beam(a, b, 1.9, 0.5, (0, -0.5, 1), "mine_board", 0.08)
        d = (Vector(b) - Vector(a)).normalized()
        k.beam(Vector(b) - d * 0.1, Vector(b) + d * 1.0, 1.0, 0.4, (0, -0.5, 1), "mine_end", 0.06)
    # where the earth goes
    mound(s.part("Spoil1"), -18.8, -21.0, 7.4, 7.0, 5.8, "soil_fresh", 31.0)
    s.rock((3.8, 3.4, 2.8), (-15.8, -25.0, 0), "rrock", kit=s.part("Spoil1"))
    mound(s.part("Spoil2"), 19.0, -20.0, 7.2, 7.4, 6.4, "soil_fresh", 47.0)
    s.rock((4.4, 3.8, 3.2), (16.2, -24.6, 0), "rrock_bare", kit=s.part("Spoil2"))
    s.weight = 0.8


def mine(s):
    entrance(s)
    rubble(s)


# ---------------------------------------------------------------------------
# The tools in the player's hand
# ---------------------------------------------------------------------------

def turned(k, prof, key, sides=12):
    """Something round up the handle: [(half its width in X, half its depth in Y, z)]."""
    k.loft([[V(rx * math.cos(TAU * i / sides), ry * math.sin(TAU * i / sides), z) for i in range(sides)] for rx, ry, z in prof], key)


def cut_box(w, h, y, z, cut=0.34):
    """A slice across the pickaxe's head at y: a box with cut corners, half sizes w and h, its middle at z."""
    c = min(w, h) * 2 * cut
    return [V(a, y, z + b) for a, b in ((w, h - c), (w - c, h), (c - w, h), (-w, h - c), (-w, c - h), (c - w, -h), (w - c, -h), (w, c - h))]


def hand_pickaxe(s):
    """For the stone. Foot at z = 0, the head's points at y = -1.5 and 1.5."""
    k = s.k
    turned(k, ((0.115, 0.125, 0.0), (0.15, 0.17, 0.035), (0.155, 0.178, 0.12), (0.128, 0.142, 0.27), (0.122, 0.134, 0.8), (0.127, 0.14, 1.5), (0.122, 0.134, 2.3),
               (0.13, 0.15, 3.0), (0.145, 0.175, 3.6), (0.145, 0.175, 4.36), (0.12, 0.15, 4.4)), "tool_wood")
    k.box((0.05, 0.23, 0.05), (0, 0, 4.4), "tool_iron", 0.012)                # the wedge that holds the head
    drop = lambda y: 4.07 - 0.34 * (abs(y) / 1.5) ** 1.7                       # the head bows down to its points
    for e in (-1, 1):
        k.loft([cut_box(w, h, e * y, drop(y)) for y, w, h in ((0.2, 0.205, 0.235), (0.42, 0.165, 0.215), (0.7, 0.135, 0.18), (1.0, 0.108, 0.138), (1.25, 0.078, 0.092), (1.42, 0.044, 0.05), (1.5, 0.016, 0.018))], "tool_pick")
    k.loft([cut_box(w, h, y, 4.07, 0.2) for y, w, h in ((-0.36, 0.2, 0.235), (-0.3, 0.235, 0.27), (-0.12, 0.275, 0.285), (0.12, 0.275, 0.285), (0.3, 0.235, 0.27), (0.36, 0.2, 0.235))], "tool_iron")
    turned(k, ((0.165, 0.195, 3.38), (0.195, 0.225, 3.41), (0.195, 0.225, 3.51), (0.172, 0.202, 3.54), (0.18, 0.212, 3.7), (0.205, 0.24, 3.84)), "tool_iron")
    s.weight = TOOL_DETAIL


def hand_shovel(s):
    """For the soil. The blade's tip at z = 0, its hollow side to the front, the grip's middle at z = 4.6."""
    k = s.k
    # z, half the width, half the thickness. The top edge is rolled, for the foot.
    rows = [(1.5 * q, 0.6 * math.sin(math.pi / 2 * min(1.0, (q / 0.62) ** 0.62)) + 0.03 * (1 - q), 0.018 + 0.018 * min(1.0, q * 4)) for q in (0.0, 0.012, 0.035, 0.075, 0.13, 0.2, 0.29, 0.4, 0.55, 0.72, 0.9)]
    rows += [(1.385, 0.602, 0.074), (1.46, 0.6, 0.08), (1.5, 0.58, 0.058)]
    rings = []
    for z, w, t in rows:
        mid = 0.06 - 0.2 * (1 - z / 1.5) ** 2                                  # the tip comes forward
        side = [(w * q, mid - 0.27 * (w * q / 0.6) ** 2) for q in (-1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1)]
        rings.append([V(x, y - t, z) for x, y in side] + [V(x, y + t, z) for x, y in reversed(side)])
    k.loft(rings, "tool_blade")
    # the socket grows out of the blade and takes the shaft
    k.loft([[V(rx * math.cos(TAU * i / 12), y + ry * math.sin(TAU * i / 12), z) for i in range(12)] for rx, ry, y, z in (
        (0.02, 0.02, 0.0, 0.62), (0.075, 0.075, 0.015, 0.85), (0.13, 0.125, 0.015, 1.2), (0.17, 0.165, 0.0, 1.55), (0.16, 0.16, 0.0, 2.1), (0.185, 0.185, 0.0, 2.13), (0.185, 0.185, 0.0, 2.24), (0.155, 0.155, 0.0, 2.27))], "tool_iron")
    turned(k, ((0.13, 0.13, 2.2), (0.135, 0.135, 2.8), (0.128, 0.128, 3.6), (0.138, 0.138, 4.2), (0.15, 0.15, 4.55)), "tool_wood")
    turned(k, ((0.155, 0.155, 4.2), (0.18, 0.18, 4.23), (0.18, 0.18, 4.32), (0.165, 0.165, 4.36), (0.19, 0.165, 4.52)), "tool_iron")
    k.loft([[V(x, r * math.cos(TAU * i / 12), 4.6 + r * math.sin(TAU * i / 12)) for i in range(12)] for x, r in (
        (-0.56, 0.1), (-0.53, 0.135), (-0.45, 0.15), (-0.32, 0.135), (-0.16, 0.14), (0.0, 0.15), (0.16, 0.14), (0.32, 0.135), (0.45, 0.15), (0.53, 0.135), (0.56, 0.1))], "tool_grip")
    s.weight = TOOL_DETAIL


TOOL_DETAIL = 7.0                                            # they are small, and fill the screen in first person

ZONES = {"SavannahMine": dict(AbandonedMine=mine, MinePickaxe=hand_pickaxe, MineShovel=hand_shovel)}
