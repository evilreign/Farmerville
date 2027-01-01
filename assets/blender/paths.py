"""Diana's Path Crate: the twelve paths that come out of it and the crate itself, as one pack to import.

    python assets/blender/paths.py                 # bake, export, check, previews
    python assets/blender/paths.py --draft         # small quick bakes into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_Paths.glb and two textures (assets/textures/paths_still.png, paths_moving.png). How packs work
is in decor_pack.py.
"""
import math
import os
import random
import sys

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
import numpy as np
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import B, TAU, area, blades, bloom, cells, centre, circle, clip, clip_rect, inset, rect, rounded, sector, sheet, slab, sol, tidy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "animation"))
from decor_paths import DEPTH  # noqa: E402  (how far a path reaches into the ground)

# A path lies LOW to TOP studs above the grass and goes DEPTH into it, so it can be raised by a few thin layers without showing a gap.
# src/shared/PathLayers.luau has the lowest and highest surface of every path: change them there too.
LOW, TOP = 0.12, 0.175
CELL = 4.0                                  # what a pattern repeats in: build mode's grid

# Cogs of the clockwork path: teeth, centre, radius
COGS = {"PathCogA": (16, (-2.0, 2.0), 1.2), "PathCogB": (10, (2.0, 2.0), 1.14), "PathCogC": (8, (-2.0, -2.0), 1.1)}
PADS = {"PathPadA": (0.1, 3.0), "PathPadB": (-0.15, -2.95)}
STONE = (2.0, 2.0)                          # the stepping stone that the second koi swims round
HINGE = (0.0, 1.9, 3.3)
ROWS, ROW = 8, 1.0                          # of dragon scales
OPEN = False                                # path_sheets.py sets it: the scales at the edges are whole, for a picture that repeats

JOINTS = {n: (c[0], c[1], DEPTH) for n, (_, c, _) in COGS.items()}
JOINTS.update({n: (x, y, DEPTH + 0.19) for n, (x, y) in PADS.items()})
JOINTS.update({"PathFish": (0, 0, DEPTH), "PathFishB": (STONE[0], STONE[1], DEPTH), "CrateBody": (0, 0, 0), "CrateLid": HINGE})
JOINTS.update({"PathScale%d%s" % (r, q): (0, 4.0 - r * ROW, DEPTH + 0.125) for r in range(ROWS) for q in "AB"})
PLAIN = {"Ember": (255, 112, 32), "CrateGlow": (255, 214, 130), "WaterSkim": (140, 214, 222)}


# ---------------------------------------------------------------------------
# Paints that repeat every CELL studs and look the same after a quarter turn, so that two tiles of one kind that overlap
# on the grid show the very same picture. (Grain only survives a half turn.)
# ---------------------------------------------------------------------------
PIX = 512
PICS = {}


def noise(seed, size, stretch=1.0, turns=4):
    """Soft blotches about `size` studs across, 0 to 1. stretch: that much longer along x."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(PIX, CELL / PIX)
    fx, fy = np.meshgrid(f * stretch, f)
    a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((PIX, PIX))) * np.exp(-2 * (fx ** 2 + fy ** 2) * size ** 2)).real
    a = sum(np.rot90(a, i * (4 // turns)) for i in range(turns))
    lo, hi = np.percentile(a, (2, 98))
    return np.clip((a - lo) / (hi - lo), 0, 1)


def blend(t, *colours):
    """Colours along t, 0 to 1."""
    at = np.linspace(0, 1, len(colours))
    return np.stack([np.interp(t, at, [c[i] for c in colours]) for i in range(3)], -1)


def chips(seed, count):
    """Which of about 4 x count angular pieces every pixel is in, as a number from 0 to 1."""
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0, CELL, (count, 2))
    p = np.concatenate([pts, np.stack([CELL - pts[:, 1], pts[:, 0]], -1), CELL - pts, np.stack([pts[:, 1], CELL - pts[:, 0]], -1)])
    tone = np.tile(rng.uniform(0, 1, count), 4)
    c = (np.arange(PIX) + 0.5) * CELL / PIX
    out = np.empty((PIX, PIX))
    for i, y in enumerate(c):
        d = np.abs(np.stack(np.broadcast_arrays(c[:, None] - p[None, :, 0], y - p[None, :, 1]), -1))
        out[i] = tone[(np.minimum(d, CELL - d) ** 2).sum(-1).argmin(1)]
    return out


def pic(name, rgb):
    """Keeps a picture for the paint kind "pic"; row 0 is y = 0."""
    im = bpy.data.images.new("pic_" + name, PIX, PIX, alpha=False)
    im.pixels.foreach_set(np.concatenate([np.clip(rgb, 0, 255) / 255, np.ones((PIX, PIX, 1))], -1).astype(np.float32).ravel())
    im.pack()
    return im


def pictures():
    big, mid, fine = noise(1, 0.5), noise(2, 0.16), noise(3, 0.04)
    PICS["tone"] = lambda: pic("tone", blend(0.65 * big + 0.35 * mid, (0, 0, 0), (255, 255, 255)))
    PICS["soil"] = lambda: pic("soil", blend(0.35 * big + 0.4 * mid + 0.25 * fine, (160, 114, 76), (184, 136, 92), (206, 162, 114)))
    # crushed stone: pieces barely lighter or darker than each other, no gaps between them
    PICS["crushed"] = lambda: pic("crushed", blend(0.65 * chips(4, 200) + 0.25 * mid + 0.1 * big, (160, 147, 126), (185, 171, 148), (208, 195, 171)))
    ripple = np.clip(1 - np.abs(noise(5, 0.75) - 0.5) / 0.03, 0, 1) * mid
    c = np.abs((np.arange(PIX) + 0.5) / PIX * CELL - CELL / 2) - CELL / 2
    ripple *= np.clip((np.hypot(c[:, None], c[None]) - 0.6) / 0.4, 0, 1)       # only round the stones: no little rings between them
    PICS["brook"] = lambda: pic("brook", blend(noise(6, 0.6), (88, 164, 170), (102, 176, 178), (118, 188, 188)) + ripple[..., None] * np.array((60, 40, 36)))
    PICS["grain"] = lambda: pic("grain", blend(0.6 * noise(7, 0.05, 22, 2) + 0.4 * noise(8, 0.12, 8, 2), (0, 0, 0), (255, 255, 255)))


def image(N, name):
    if name not in bpy.data.images and "pic_" + name not in bpy.data.images:
        PICS[name]()
    n = N.new("ShaderNodeTexImage")
    n.image = bpy.data.images["pic_" + name]
    N.link(N.combine(N.math("DIVIDE", N.x, CELL), N.math("DIVIDE", N.y, CELL)), n.inputs["Vector"])
    return n.outputs["Color"]


def k_pic(N, name, side):
    """A picture on top, one colour down the sides."""
    return N.mix(N.maprange(N.tnz, 0.3, 0.7), D.srgb(side), image(N, name))


def k_tint(N, c0, c1, name="tone"):
    return N.mix(N.red(image(N, name)), D.srgb(c0), D.srgb(c1))


B.KINDS.update(pic=k_pic, tint=k_tint)
tint = lambda c0, c1, name="tone": ("tint", dict(c0=c0, c1=c1, name=name))
B.PAINTS.update({
    "p_soil": ("pic", dict(name="soil", side=(140, 98, 66))), "p_crushed": ("pic", dict(name="crushed", side=(160, 150, 142))),
    "p_brook": ("pic", dict(name="brook", side=(176, 156, 122))),
    "p_sand": tint((186, 164, 130), (206, 184, 148)), "p_turf": tint((98, 158, 62), (128, 186, 78)), "p_bark": tint((112, 78, 54), (142, 102, 70)),
    "p_mortar": tint((150, 112, 90), (172, 132, 106)), "p_grout": tint((222, 216, 200), (238, 232, 218)), "p_dark": tint((92, 64, 46), (112, 80, 56)),
    "p_stone": tint((150, 120, 92), (168, 136, 104)),
    "cob_side": tint((138, 128, 132), (152, 142, 142)), "slab_side": tint((98, 110, 130), (114, 126, 144)), "brick_side": tint((140, 72, 56), (156, 84, 66)),
    "p_brick_a": tint((188, 94, 70), (208, 114, 84)), "p_brick_b": tint((200, 108, 78), (220, 130, 96)), "p_brick_c": tint((174, 84, 66), (194, 102, 78)),
    "p_brick_d": tint((208, 124, 90), (228, 146, 110)),
    "p_board_a": tint((170, 116, 68), (212, 156, 98), "grain"), "p_board_b": tint((156, 104, 62), (198, 142, 90), "grain"), "p_board_c": tint((184, 130, 80), (224, 172, 114), "grain"),
    "log_top": ("planks", dict(c0=(198, 146, 90), c1=(222, 174, 114), w=9.0, mode="y", gap=(150, 110, 70), grain=1.0)),
    "log_top2": ("planks", dict(c0=(184, 132, 80), c1=(210, 160, 102), w=9.0, mode="y", gap=(150, 110, 70), grain=1.0)),
    "seed_rim": tint((150, 98, 58), (166, 112, 68)), "seed_heart": tint((122, 78, 50), (138, 90, 58)),
    "bark_rim": tint((104, 70, 48), (128, 90, 62)), "gold_side": sol((188, 126, 40), (206, 146, 54)),
})
for _k in B.PAINTS:
    if _k.startswith("p_") or _k.endswith("_side") or _k in ("bark_rim", "seed_rim", "seed_heart"):
        B.FINISH[_k] = dict(ao_dist=0.12, ao_amt=0.6, edge_amt=0.0, top=0.0)
B.FINISH["p_brook"] = dict(ao_amt=0.0, edge_amt=0.0, top=0.0)            # or the koi leave their shadow in it
for _k in list(B.PAINTS):
    if _k.startswith(("tess", "cob_", "slab_")) and not _k.endswith("_side"):
        B.FINISH[_k] = dict(ao_dist=0.12, ao_amt=0.4, edge_amt=0.1, top=0.03, edge_r=0.03)
for _k in ("p_brick_a", "p_brick_b", "p_brick_c", "p_brick_d", "p_board_a", "p_board_b", "p_board_c", "log_top", "log_top2"):
    B.FINISH[_k] = dict(ao_dist=0.12, ao_amt=0.4, edge_amt=0.2, top=0.04, edge_r=0.04)


# ---------------------------------------------------------------------------
# What the tiles share
# ---------------------------------------------------------------------------

def quarters(half=4.0):
    """Where the 2 x 2 square with its corner in the middle goes to fill a tile: turned four ways round, every CELL studs. Outermost
    first; the last one stays where it is, because that one gets painted."""
    out = []
    n = round(half / CELL)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            for q in range(4):
                M = Matrix.Translation((CELL * i, CELL * j, 0)) @ Matrix.Rotation(q * math.pi / 2, 4, "Z")
                c = M @ Vector((1, 1, 0))
                if max(abs(c.x), abs(c.y)) < half:
                    out.append((-max(abs(c.x), abs(c.y)), (i, j, q) == (0, 0, 0), len(out), M))
    return [m[-1] for m in sorted(out, key=lambda m: m[:3])]


def warp(x, y, amount=0.12):
    """Moves a point a little, the same way in every quarter: joints get wavy and still meet, also between two tiles."""
    def g(x, y):
        w = math.pi / 2
        return math.sin(w * x + 0.7) * math.cos(w * 2 * y + 0.4) + 0.6 * math.sin(w * 2 * x + 2.1 + w * y), math.sin(w * y * 2 + 1.9) * math.cos(w * x) + 0.5 * math.sin(w * y + 0.5)
    dx = dy = 0.0
    for q in range(4):
        c, s = (1, 0, -1, 0)[q], (0, 1, 0, -1)[q]
        u, v = g(c * x - s * y, s * x + c * y)
        dx, dy = dx + (c * u + s * v) / 4, dy + (-s * u + c * v) / 4
    return x + amount * dx, y + amount * dy


def flag(k, poly, key, side, top=TOP, bevel=0.07, low=LOW - 0.01, dome=0.0):
    """One flat stone: sloping sides and a top. No underside and nothing upright, because it only rises a finger above its bed."""
    if len(poly) < 3:
        return
    if area(poly) < 0:
        poly = poly[::-1]
    c = centre(poly)
    f = 1 - min(bevel / min(math.dist(p, c) for p in poly), 0.4)
    n = len(poly)
    a = [k.bm.verts.new((x, y, low)) for x, y in poly]
    b = [k.bm.verts.new((c[0] + (x - c[0]) * f, c[1] + (y - c[1]) * f, top - dome)) for x, y in poly]
    for i in range(n):
        k.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = k.mi(side)
    if dome:
        m = k.bm.verts.new((c[0], c[1], top))
        for i in range(n):
            k.bm.faces.new((b[i], b[(i + 1) % n], m)).material_index = k.mi(key)
    else:
        k.bm.faces.new(b).material_index = k.mi(key)


def worn(poly, r=0.24):
    """Corners cut off once."""
    out = []
    for i, p in enumerate(poly):
        a, b = poly[i - 1], poly[(i + 1) % len(poly)]
        out += [(p[0] + (a[0] - p[0]) * r, p[1] + (a[1] - p[1]) * r), (p[0] + (b[0] - p[0]) * r, p[1] + (b[1] - p[1]) * r)]
    return tidy(out)


def ground(s, key, half=4.0, z=LOW, part="Body"):
    """The bed with a soft, wavy edge: it goes a little past the tile and slopes into the grass, so nothing ends in a straight line
    and two different tiles side by side leave no gap. Past the tile it lies a hair lower: a neighbour of the same kind covers it."""
    u = s.repeat(part, quarters(half), "bed")
    sheet(u, rect(0, 0, 2, 2), z, key)
    k = s(part)
    idx = k.mi(key)
    out, r = 0.2, 0.5
    per = 2 * half + 2 * out - 2 * r                               # one straight side; then a quarter circle
    arc = r * math.pi / 2
    n = round(per / 0.28)
    side = [((-per / 2 + per * i / n, -half - out), (0, -1), i / n) for i in range(n)]
    side += [((per / 2 + r * math.sin(a), -half - out + r - r * math.cos(a)), (math.sin(a), -math.cos(a)), 0.0) for a in [arc / r * i / 5 for i in range(5)]]
    rings = []
    for q in range(4):
        c, t = (1, 0, -1, 0)[q], (0, 1, 0, -1)[q]
        for (x, y), (nx, ny), f in side:
            w = 0.05 * math.sin(TAU * f * 3 * half / 4) + 0.035 * math.sin(TAU * f * 7 * half / 4 + 1) - 0.035 * math.sin(1)
            p = lambda d: (x + nx * (w + d), y + ny * (w + d))
            turn = lambda p: (c * p[0] - t * p[1], t * p[0] + c * p[1])
            e = turn(p(0.0))
            inner = (min(max(e[0], -half), half), min(max(e[1], -half), half))
            rings.append((inner + (z,), e + (z - 0.02,), turn(p(0.06)) + (z - 0.07,), turn(p(0.08)) + (-DEPTH,)))
    v = [[k.bm.verts.new(p) for p in ring] for ring in rings]
    for i in range(len(v)):
        a, b = v[i], v[(i + 1) % len(v)]
        for j in range(3):
            if j == 0 and (a[0].co - b[0].co).length < 1e-6:
                k.bm.faces.new((a[0], a[1], b[1])).material_index = idx
            else:
                k.bm.faces.new((a[j], a[j + 1], b[j + 1], b[j])).material_index = idx


def block(k, key, z=LOW, half=4.0):
    """The bed of a tile with straight sides."""
    e = 0.02
    v = [[k.bm.verts.new((x, y, h)) for x, y in rect(-w, -w, w, w)] for w, h in ((half, -DEPTH), (half, z - e), (half - e, z))]
    for a, b in zip(v, v[1:]):
        for i in range(4):
            k.bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i])).material_index = k.mi(key)
    k.bm.faces.new(v[2]).material_index = k.mi(key)


def wavy(poly, amount=0.12):
    return [warp(x, y, amount) for x, y in poly]


# ---------------------------------------------------------------------------
# The paths. The grass is z = 0. Without borders: a pattern runs to the edge of its tile and goes on in the next one.
# ---------------------------------------------------------------------------

def path_dirt(s, rng):
    """Trodden earth."""
    ground(s, "p_soil", z=TOP - 0.03)


def land_path_gravel(s, rng):
    """Finely crushed stone."""
    ground(s, "p_crushed", z=TOP - 0.02)


def land_gravel_yard(s, rng):
    ground(s, "p_crushed", 8.0, z=TOP - 0.02)


def land_path_cobble(s, rng):
    """Rounded cobbles in sand."""
    ground(s, "p_sand")
    k = s.repeat("Body", quarters())
    for r, cuts in enumerate(((0, 0.95, 2), (0, 0.62, 1.34, 2), (0, 1.08, 2))):
        for a, b in zip(cuts, cuts[1:]):
            p = inset(rect(a, r * 2 / 3, b, (r + 1) * 2 / 3), 0.018)
            flag(k, wavy(worn(p, 0.2)), rng.choice(("cob_a", "cob_b", "cob_c", "cob_d")), "cob_side", TOP, 0.055, dome=0.012)


def land_path_flagstone(s, rng):
    """Big slates sunk in turf."""
    ground(s, "p_turf", z=LOW + 0.005)
    k = s.repeat("Body", quarters())
    for key, p in (("slab_a", [(0, 0), (1.15, 0), (0.95, 1.1), (0, 0.95)]), ("slab_c", [(1.15, 0), (2, 0), (2, 1.3), (0.95, 1.1)]), ("slab_b", [(0, 0.95), (0.95, 1.1), (2, 1.3), (2, 2), (0, 2)])):
        flag(k, wavy(worn(inset(p, 0.06), 0.16)), key, "slab_side", TOP + 0.003, 0.05)


def land_path_boardwalk(s, rng):
    """Weathered planks, level with the ground."""
    k = s("Body")
    block(k, "p_dark")
    w = CELL / 5
    starts = (1, 0, 2, 0, 3)                                       # where a row's planks meet: no two rows alike, and the same after a half turn
    for r in range(10):
        for c in range(-1, 3):
            x0 = -4 + starts[r % 5] + c * CELL
            p = clip_rect(rect(x0, -4 + r * w, x0 + CELL, -4 + r * w + w), -4, -4, 4, 4)
            if len(p) >= 3 and abs(area(p)) > 0.1:
                flag(k, inset(p, 0.025), ("p_board_a", "p_board_b", "p_board_c", "p_board_b", "p_board_a")[r % 5], "p_dark", TOP + 0.006, 0.0 + 0.03)


def path_brick(s, rng):
    """Bricks laid zigzag."""
    k = s("Body")
    block(k, "p_mortar")
    L, W = 1.0, 0.5
    keys = ("p_brick_a", "p_brick_a", "p_brick_b", "p_brick_c", "p_brick_d")
    def key(c):                                                    # the same every CELL studs and after a half turn
        a = min(tuple(round(q * v * 4) % 16 for v in c) for q in (-1, 1))
        return random.Random("brick%d,%d" % a).choice(keys)
    for i in range(-20, 21):                                       # an L of two bricks, repeated along the diagonal; a brick lies on the middle
        for j in range(-12, 13):
            ox, oy = i * W + j * 2 * W - L / 2, i * W - j * 2 * W - W / 2
            for box in ((ox, oy, ox + L, oy + W), (ox, oy + W, ox + W, oy + W + L)):
                p = clip_rect(rect(*box), -4, -4, 4, 4)
                if len(p) >= 3 and abs(area(p)) > 0.03:
                    flag(k, inset(p, 0.022), key(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)), "brick_side", TOP - 0.003, 0.03)


def path_log(s, rng):
    """Split logs laid flat in bark, a quarter turn from one block to the next."""
    ground(s, "p_bark")
    k = s.repeat("Body", quarters())
    for i, h in enumerate((0.66, 0.7, 0.64)):
        y = (0.0, 0.66, 1.36)[i]
        x0, x1 = 0.05 + 0.04 * (i == 1), 1.95 - 0.05 * (i == 2)
        a, b, e = y + 0.015, y + h - 0.015, 0.12
        poly = wavy([(x0, a + e), (x0 + e * 0.7, a + 0.02), (x0 + 0.6, a), (x1 - 0.6, a + 0.015), (x1 - e * 0.7, a + 0.02), (x1, a + e), (x1, b - e), (x1 - e * 0.7, b - 0.02),
                     (x1 - 0.6, b), (x0 + 0.6, b - 0.015), (x0 + e * 0.7, b - 0.02), (x0, b - e)], 0.05)
        c = centre(poly)
        shrink = lambda d: [(X - d * (1 if X > c[0] else -1), Y - d * (1 if Y > c[1] else -1)) for X, Y in poly]
        flag(k, poly, "bark_rim", "bark_rim", TOP - 0.02, 0.03)
        flag(k, shrink(0.05), ("log_top", "log_top2", "log_top")[i], "bark_rim", TOP + 0.008, 0.02, TOP - 0.022)


def path_mosaic(s, rng):
    """Sunflowers laid in little tiles, one in every 4 x 4 studs."""
    block(s("Body"), "p_grout")
    k = s.repeat("Body", quarters())
    mx = my = CELL / 2
    def t(poly, key, d=0.02):
        p = tidy(inset([(x + mx, y + my) for x, y in poly], d))
        flag(k, p, key, "p_grout", TOP, 0.025)
    # the heart is one calm brown disc with a rim: dark little tiles in pale grout would look like holes
    flag(k, [(mx, my)] + [(mx + 0.74 * math.cos(a), my + 0.74 * math.sin(a)) for a in [math.pi + math.pi / 2 * q / 6 for q in range(7)]], "seed_rim", "seed_rim", TOP - 0.004, 0.0)
    flag(k, [(mx, my)] + [(mx + 0.52 * math.cos(a), my + 0.52 * math.sin(a)) for a in [math.pi + math.pi / 2 * q / 6 for q in range(7)]], "seed_heart", "seed_heart", TOP, 0.0, TOP - 0.004)
    n = 12
    for i in range(n):
        a, w = TAU * i / n, TAU / n * 0.5
        if not math.pi - 1e-6 <= a < 1.5 * math.pi - 1e-6:
            continue
        P = lambda r, q, at=a: (r * math.cos(at + q * w), r * math.sin(at + q * w))
        for q in (-1, 1):
            t([P(0.76, 0), P(0.76, 0.9 * q), P(1.2, 0.92 * q), P(1.66, 0)][::q], ("tess_amber", "tess_gold")[q > 0], 0.014)
        b = a + w
        t([P(1.24, 0, b), P(1.5, 0.52, b), P(1.76, 0.42, b), P(1.76, -0.42, b), P(1.5, -0.52, b)], "tess_leaf", 0.014)
    for i in range(4):                                             # sky out to the corners
        a0, a1 = math.pi * (1 + i / 8), math.pi * (1 + (i + 1) / 8)
        p = tidy(clip_rect([(1.76 * math.cos(a), 1.76 * math.sin(a)) for a in (a1, a0)] + [(4 * math.cos(a0), 4 * math.sin(a0)), (4 * math.cos(a1), 4 * math.sin(a1))], -2, -2, 0, 0))
        if len(p) >= 3 and abs(area(p)) > 0.02:
            t(p, ("tess_sky", "tess_blue", "tess_blue", "tess_sky")[i], 0.018)


def fish(k, r, a, size, flip=1, spots=(), middle=(0.0, 0.0)):
    """A koi seen from above, swimming round `middle` at distance r."""
    M = Matrix.Translation(middle + (0.0,)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r, 0, 0.15)) @ Matrix.Rotation(math.pi / 2 * flip, 4, "Z") @ Matrix.Diagonal((size, size, size * 0.7, 1))
    prof = [(0.5, 0.0), (0.42, 0.1), (0.24, 0.155), (0.0, 0.15), (-0.24, 0.1), (-0.44, 0.045)]
    bend = lambda x: -0.18 * flip * x * x
    n = 8
    rings = [[M @ Vector((x, bend(x) + max(w, 0.004) * math.cos(TAU * i / n), 0.055 * (w / 0.155) ** 0.5 * math.sin(TAU * i / n))) for i in range(n)] for x, w in prof]
    for i in range(len(rings) - 1):
        k.loft(rings[i:i + 2], "koi_o" if i in spots else "koi_w", caps=False)
    def fin(pts, key):
        v = [k.bm.verts.new(M @ Vector((x, y + bend(x), z))) for x, y, z in pts]
        k.bm.faces.new(v).material_index = k.mi(key)
        w = [k.bm.verts.new(M @ Vector((x, y + bend(x), z - 0.01))) for x, y, z in pts]
        k.bm.faces.new(w[::-1]).material_index = k.mi(key)
    fin([(-0.42, 0.0, 0.03), (-0.72, 0.2, 0.03), (-0.62, 0.0, 0.03), (-0.72, -0.2, 0.03)], "koi_o")
    for q in (-1, 1):
        fin([(0.2, q * 0.14, 0.0), (0.02, q * 0.32, 0.0), (0.04, q * 0.13, 0.0)][::q], "koi_w")


def path_brook(s, rng):
    """Stepping stones in a brook where koi swim, and two lily pads."""
    ground(s, "p_brook")
    k = s.repeat("Body", [Matrix.Translation((x, y, 0)) for x, y in ((-4, -4), (-4, 0), (0, -4), (0, 0))], "stone")
    n = 20
    poly = [(STONE[0] + r * math.cos(t), STONE[1] + r * math.sin(t)) for t, r in [(TAU * i / n, 0.92 + 0.05 * math.cos(4 * TAU * i / n + 0.6)) for i in range(n)]]
    flag(k, poly, "wet_a", "wet_b", 0.24, 0.12, dome=0.012)
    sheet(s("WaterSkim"), rect(-4, -4, 4, 4), 0.185, "WaterSkim")
    fish(s("PathFish"), 1.0, 0.2, 1.0, 1, (0, 2, 4))
    fish(s("PathFish"), 1.05, 0.2 + math.pi, 0.8, 1, (1, 2))
    fish(s("PathFishB"), 1.42, 3.5, 0.85, -1, (1, 3), STONE)
    for i, (name, (x, y)) in enumerate(PADS.items()):
        p = s(name)
        n = 18
        r = 0.55 if i == 0 else 0.45
        gap = 0.32
        pts = [(x, y)] + [(x + r * math.cos(a), y + r * math.sin(a)) for a in [gap + (TAU - 2 * gap) * q / n + i * 2 for q in range(n + 1)]]
        big = [p.bm.verts.new((X, Y, 0.2 if j == 0 else 0.212)) for j, (X, Y) in enumerate(pts)]
        low = [p.bm.verts.new((X, Y, 0.19)) for X, Y in pts]
        for j in range(1, n + 1):
            p.bm.faces.new((big[0], big[j], big[j + 1])).material_index = p.mi("pad")
            p.bm.faces.new((low[j], low[j + 1], big[j + 1], big[j])).material_index = p.mi("pad_rim")
        if i == 0:
            bloom(p, (x, y, 0.21), (0, 0, 1), 0.24, "lily", "lily_heart", 7, 0.2)


def cog(k, name, key, hub, spokes):
    teeth, (cx, cy), out = COGS[name]
    z0, z1, a0 = 0.115, 0.165, 0.0
    r, root = out - 0.1, out - 0.22
    pts = []
    step = TAU / teeth
    for i in range(teeth):
        a = a0 + i * step
        for q, d in ((-0.31, root), (-0.17, out), (0.17, out), (0.31, root)):
            pts.append((cx + d * math.cos(a + q * step), cy + d * math.sin(a + q * step)))
    n = len(pts)
    rim = root - 0.16
    b = 0.02
    def shrink(f, z):
        return [(cx + (x - cx) * f, cy + (y - cy) * f, z) for x, y in pts]
    inner = lambda rr, z: [(cx + rr * math.cos(math.atan2(y - cy, x - cx)), cy + rr * math.sin(math.atan2(y - cy, x - cx)), z) for x, y in pts]
    k.loft([shrink(1, z0), shrink(1, z1 - b), shrink(1 - b / r, z1), inner(rim, z1), inner(rim - 0.03, z1 - b), inner(rim - 0.03, z0)], key, caps=False)
    for i in range(spokes):
        a = a0 + TAU * i / spokes
        k.beam((cx + 0.1 * math.cos(a), cy + 0.1 * math.sin(a), (z0 + z1) / 2 - 0.01), (cx + (rim + 0.02) * math.cos(a), cy + (rim + 0.02) * math.sin(a), (z0 + z1) / 2 - 0.01),
               0.19, 0.036, (0, 0, 1), key, 0.012)
    h = 0.3 * r
    k.lathe([(h, z0), (h, z1 + 0.0), (h * 0.8, z1 + 0.018), (h * 0.55, z1 + 0.018)], 16, "copper", at=(cx, cy, 0), caps=False)
    k.lathe([(h * 0.56, z1), (h * 0.5, z1 + 0.026), (0.0, z1 + 0.034)], 8, hub, at=(cx, cy, 0), caps=False)


def path_cogs(s, rng):
    """Golden bricks round four windows: three with a cog turning in them and one with a brass sun."""
    k = s("Body")
    block(k, "clock_bed", 0.11)
    R = 1.42
    keys = ("gold_a", "gold_a", "gold_b", "gold_c")
    windows = [(x, y) for x in (-2.0, 2.0) for y in (-2.0, 2.0)]
    for at in windows:
        k.lathe([(R, 0.105), (R + 0.03, 0.19), (R + 0.17, 0.19), (R + 0.2, 0.105)], 28, "brass_l", at=at + (0,), caps=False)
    L, W = 1.0, 0.5                                                # running bond, cut round the windows
    for r in range(16):
        for c in range(-1, 9):
            x0, y0 = -4 + c * L + (0.5 if r % 2 else 0), -4 + r * W
            if OPEN and x0 < -4:
                continue                                           # it is the one that runs over the right edge
            p = clip_rect(rect(x0, y0, x0 + L, y0 + W), -4, -4, 4.5 if OPEN and x0 < 4 else 4, 4)
            for wx, wy in windows + ([(x + 8, y) for x, y in windows] if OPEN else []):
                if len(p) < 3 or min(math.dist(q, (wx, wy)) for q in p + [centre(p)]) > R + 0.21:
                    continue
                if max(math.dist(q, (wx, wy)) for q in p) < R + 0.3:
                    p = []
                    continue
                m = centre([q for q in p if math.dist(q, (wx, wy)) > R + 0.2])
                d = math.dist(m, (wx, wy))
                a, b = (wx - m[0]) / d, (wy - m[1]) / d
                p = tidy(clip(p, a, b, a * wx + b * wy - (R + 0.21)))
            if len(p) >= 3 and abs(area(p)) > 0.03:
                flag(k, inset(p, 0.02), rng.choice(keys), "gold_side", TOP, 0.03, 0.1)
    cog(s("PathCogA"), "PathCogA", "brass_l", "gem_red", 8)
    cog(s("PathCogB"), "PathCogB", "brass_m", "gem_red", 5)
    cog(s("PathCogC"), "PathCogC", "copper", "brass_l", 4)
    sx, sy = 2.0, -2.0                                             # the sun
    flag(k, circle(sx, sy, 1.36, 28), "brass_m", "brass_m", 0.135, 0.03, 0.105)
    for i in range(12):
        a, w = TAU * i / 12, 0.11
        flag(k, [(sx + r * math.cos(a + q), sy + r * math.sin(a + q)) for r, q in ((0.66, -w * 1.4), (1.22, 0), (0.66, w * 1.4))], "gold_b", "gold_c", 0.16, 0.03, 0.13)
    flag(k, circle(sx, sy, 0.58, 20), "brass_l", "gold_c", 0.175, 0.06, 0.13)
    flag(k, circle(sx, sy, 0.24, 8), "gem_red", "gem_red", 0.2, 0.08, 0.17)


def path_dragon(s, rng):
    """Dragon scales like tiles over glowing embers. Every row lifts in two halves, PathScale<row>A and B, about its back edge."""
    block(s("Body"), "scale_bed", 0.108)
    e = 4.05 if OPEN else 3.97
    sheet(s("Ember"), rect(-e, -e, e, e), 0.115, "Ember")
    for r in range(ROWS):
        y0 = 4.0 - r * ROW
        end = r == ROWS - 1 and not OPEN
        length = ROW - 0.005 if end else 1.6
        edge = 9.0 if OPEN else 3.995
        first = None
        for c in range(9 if r % 2 else 8):
            x0 = -4 + c + (0.0 if r % 2 else 0.5)
            w = 0.49
            shape = [(-w * 0.62, 0.0), (w * 0.62, 0.0), (w, -0.32), (w * 0.98, -0.8), (w * 0.62, -1.2), (0.0, -1.6), (-w * 0.62, -1.2), (-w * 0.98, -0.8), (-w, -0.32)]
            shape = tidy(clip_rect([(x0 + x, y0 + y) for x, y in shape[::-1]], -edge, y0 - length, edge, y0))
            q = s("PathScale%d%s" % (r, "AB"[c % 2]))
            tone = rng.choice(("scale_a", "scale_a", "scale_b", "scale_c"))
            first = first or tone
            if OPEN and c == 8:
                tone = first                                       # it is the first one again
            low = lambda y: 0.125 + 0.055 * min((y0 - y) / 1.3, 1.0) * (0.75 if end else 1)
            cx, cy = min(max(x0, 0.095 - edge), edge - 0.095), y0 - 0.72
            ring = lambda f, up: [(cx + (x - cx) * f, cy + (y - cy) * f, low(cy + (y - cy) * f) + up) for x, y in shape]
            q.loft([ring(1.0, 0.0), ring(0.99, 0.022), ring(0.9, 0.036)], "scale_rim", caps=False)
            keel = lambda fx, fy, up: [(cx + (x - cx) * fx, cy + (y - cy) * fy + 0.05, low(cy + (y - cy) * fy) + up) for x, y in shape]
            q.loft([ring(0.9, 0.036), keel(0.5, 0.82, 0.058)], tone, caps=False)
            v = q.loft([keel(0.5, 0.82, 0.058), keel(0.07, 0.7, 0.085)], "scale_b" if tone == "scale_a" else "scale_c" if tone == "scale_b" else "scale_l", caps=False)
            q.bm.faces.new(v[len(shape):]).material_index = q.mi("scale_l")
            low_ = [q.bm.verts.new(P) for P in ring(1.0, 0.0)]
            q.bm.faces.new(low_[::-1]).material_index = q.mi("scale_under")   # seen from the front when they are up; face_down in decor_pack.py


def sign(plate, disc, below):
    """Sky, sun, two hills and the path winding over them."""
    plate(disc, 0.045, "sign_sky", 0.045)
    plate(circle(0.42, 0.48, 0.24, 16), 0.06, "sign_sun")
    plate(below(lambda x: 0.12 + 0.16 * math.sin(2.2 * x + 2.4)), 0.075, "sign_hill2")
    plate(below(lambda x: -0.12 + 0.14 * math.sin(2.0 * x - 0.5)), 0.1, "sign_hill")
    way = [(-0.06, -0.96, 0.3), (0.2, -0.72, 0.25), (0.26, -0.5, 0.2), (0.02, -0.32, 0.155), (-0.2, -0.2, 0.12), (-0.14, -0.06, 0.085), (0.02, 0.06, 0.06), (0.05, 0.16, 0.035)]
    plate([(x + w, y) for x, y, w in way] + [(x - w, y) for x, y, w in way[::-1]], 0.125, "sign_path")


def lid_top(lid, z, rng):
    """Cobbles winding through grass."""
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), z + 0.3, "turf")
    way = lambda y: 0.42 * math.sin(1.9 * y)
    stones = cells(random.Random(8), (-1.6, -1.6, 1.6, 1.6), 46, 3)
    for p in stones:
        cx, cy = centre(p)
        if abs(cx - way(cy)) < 0.62:
            slab(lid, rounded(inset(p, 0.03), 0.2), z + 0.28, z + rng.uniform(0.4, 0.44), rng.choice(("cob_a", "cob_b", "cob_c", "cob_d")), 0.05, 0.02)
        else:
            blades(lid, rng, cx, cy, z + 0.3, rng.choice(("turf_l", "moss")), 6, 0.24, z + 0.69)
    for x, y, c in ((-1.15, -0.9, "lily"), (1.2, 0.75, "tess_gold"), (-1.05, 1.1, "tess_cream"), (1.1, -1.2, "lily")):   # little flowers
        for q in range(5):
            a = TAU * q / 5
            lid.lathe([(0.075, 0.0), (0.06, 0.05), (0.0, 0.06)], 6, c, at=(x + 0.1 * math.cos(a), y + 0.1 * math.sin(a), z + 0.46), caps=False)
        lid.lathe([(0.06, 0.0), (0.0, 0.05)], 6, "lily_heart", at=(x, y, z + 0.5), caps=False)
        lid.cyl(0.03, 0.2, (x, y, z + 0.29), "turf", 5)


def crate_path(s, rng):
    D.crate(s, rng, sign, lid_top)


STILL = {f.__name__: f for f in (path_dirt, land_path_gravel, land_gravel_yard, land_path_cobble, land_path_flagstone, land_path_boardwalk, path_brick, path_log, path_mosaic)}
MOVING = {f.__name__: f for f in (path_brook, path_cogs, path_dragon, crate_path)}
SIZES = {n: (8, 8, 0.9) for n in list(STILL) + list(MOVING)}
SIZES.update({n: (8.7, 8.7, 0.9) for n in ("path_dirt", "land_path_gravel", "land_path_cobble", "land_path_flagstone", "path_log", "path_brook")})   # with their soft edge
SIZES.update(land_gravel_yard=(16.7, 16.7, 0.9), crate_path=(4.1, 4.1, 4))
SINK = {n: DEPTH for n in SIZES if n != "crate_path"}
WEIGHT = dict(crate_path=1.5, PathFish=1.5, PathFishB=1.5, PathPadA=1.5, PathPadB=1.5)
PACK = D.Pack("Paths", {"paths_still": STILL, "paths_moving": MOVING}, SIZES, JOINTS, PLAIN, WEIGHT, hang={"CrateLid": "CrateBody", "CrateGlow": "CrateBody"}, more=1.6, sink=SINK)
pictures()


LIFT = {"PathScale%d%s" % (r, q): Matrix.Rotation(-math.radians(26 * max(0.0, math.sin(r * 0.8 + (q == "B") * 0.5))), 4, "X") for r in range(ROWS) for q in "AB"}


def previews(pack):
    order = ["path_dirt", "land_path_gravel", "land_path_cobble", "land_path_flagstone", "land_path_boardwalk", "path_brick", "path_log", "path_mosaic",
             "path_brook", "path_cogs", "path_dragon"]
    D.scene((1800, 1240))
    places = {n: ((i % 4 - 1.5) * 9.4 + 0, -(i // 4) * 9.6, 0) for i, n in enumerate(order)}
    places["crate_path"] = (14.4, -19.6, math.radians(-24))
    pack.load(places)
    D.shot("paths_all", (0, -54, 38), (0, -11, 0), 46)


if __name__ == "__main__":
    PACK.main(previews, {"path_dragon": LIFT})
