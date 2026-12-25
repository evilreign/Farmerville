"""Farmerville feed assets: six food troughs, six bags of animal feed and the feed that fills a trough.

Run (Blender 5.x as a Python module; feed_labels.py first if the bags' print changed):
    python assets/blender/feed.py                                   # export, verify, previews
    python assets/blender/feed.py --only FeedBag_Rare --no-preview
Options: --no-export, --no-verify, --no-preview, --fast (small bakes, for iteration)

Same conventions and baked painterly shaders as water.py: 1 metre = 1 stud, origin at the bottom
centre, one texture per file (assets/textures/feed_<asset>.png).

FeedTrough_*  one mesh. Outer size and inside match the water trough of the same tier exactly
              (Config/Water.luau: `size` and `basin`), which verify checks.
FeedBag_*     "Bag" (torn edge at the top), "Top" (the sewn strip that is torn off) and "Feed" (what
              shows in the mouth once Top is gone). The label faces -Y, which is +Z in Roblox.
FeedPile_*    "Square" and "Round" (for the aluminum trough), each filling PILE. No underside.
"""
import math
import os
import random
import re
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import water as W  # noqa: E402
from feed_labels import STYLES  # noqa: E402

OUT_DIR = os.path.join(SA.ROOT, "Feed")
RARITIES = list(STYLES)
TIERS = ("Plastic", "Wooden", "Aluminum", "Concrete", "Gilded", "Marble")
PILE = (10.0, 3.5, 0.8)
PILE_EDGE = 0.3         # height of a pile's outside edge
rrect, shell, band = W.rrect, W.shell, W.band

# The colours of each feed's pieces, from dark to light, and the length of a piece in studs.
FEEDS = {
    "Common": (((176, 122, 56), (214, 168, 88), (234, 198, 120), (240, 176, 52)), 0.2),
    "Uncommon": (((104, 138, 54), (146, 172, 74), (188, 196, 104), (222, 206, 128)), 0.24),
    "Rare": (((120, 84, 62), (156, 112, 80), (184, 142, 104), (72, 146, 214)), 0.26),
    "Epic": (((198, 58, 66), (238, 138, 48), (232, 190, 104), (140, 84, 196)), 0.26),
    "Legendary": (((214, 142, 28), (250, 190, 48), (255, 220, 108), (206, 70, 44)), 0.24),
    "Mythic": (((226, 62, 126), (255, 132, 172), (255, 218, 104), (150, 92, 226)), 0.26),
}


# ---------------------------------------------------------------------------
# Extra paints
# ---------------------------------------------------------------------------

def k_feed(N, colors, piece):
    """Loose pieces of feed: one flat colour each, lighter in the middle, dark in the gaps."""
    vec = N.combine(N.x, N.math("MULTIPLY", N.y, 1.25), N.z)
    f1 = N.voronoi(vec, 1 / piece, "F1", 0.9)
    edge = N.voronoi(vec, 1 / piece, "DISTANCE_TO_EDGE", 0.9)
    r = N.red(f1.outputs["Color"])
    col = N.mix(N.maprange(r, 0.24, 0.28), srgb(colors[0]), srgb(colors[1]))
    col = N.mix(N.maprange(r, 0.52, 0.56), col, srgb(colors[2]))
    col = N.mix(N.maprange(r, 0.8, 0.84), col, srgb(colors[3]))
    col = N.mix(N.maprange(f1.outputs["Distance"], 0.4, 0.05, 0.0, 0.3), col, N.lighten(col, 0.6))
    col = N.mix(N.centred(N.brush(0.8), 0.6), N.mul(col, 0.9), col)
    return N.mix(N.maprange(edge.outputs["Distance"], 0.09, 0.0, 0.0, 0.62), col, N.mul(srgb(colors[0]), 0.5))


def weave(N, col, amt=0.12, w=0.045):
    """Coarse threads crossing, over any colour."""
    a = N.math("SINE", N.math("MULTIPLY", N.u, 2 * math.pi / w))
    b = N.math("SINE", N.math("MULTIPLY", N.z, 2 * math.pi / w))
    t = N.maprange(N.math("MULTIPLY", a, b), -0.7, 0.7)
    return N.mix(N.math("MULTIPLY", t, amt), col, N.mul(col, 0.55))


def k_print(N, rarity, amt):
    """The bag's cloth with feed_print_<rarity>.png on the front and, the right way round, the back."""
    u = N.lerp(N.math("GREATER_THAN", N.tny, 0.0), N.x, N.math("MULTIPLY", N.x, -1.0))
    t = N.new("ShaderNodeTexImage", extension="EXTEND")
    t.image = SA.load_image(SA.tex("feed_print_%s.png" % rarity.lower()))
    N.link(N.combine(N.math("DIVIDE", N.math("ADD", u, 0.9), 1.8), N.math("DIVIDE", N.z, 2.5)), t.inputs["Vector"])
    col = weave(N, t.outputs["Color"], amt)
    folds = N.vnoise(N.combine(N.math("MULTIPLY", N.u, 3.2), N.math("MULTIPLY", N.z, 0.9), N.y), 1.6, 2.0)
    col = N.mix(N.maprange(folds, 0.5, 0.75, 0.0, 0.3), col, N.mul(col, 0.72))
    return N.mix(N.maprange(folds, 0.45, 0.25, 0.0, 0.16), col, (1.0, 0.98, 0.93, 1.0))


def k_stitch(N, c0, c1, thread):
    """Tape with a line of stitches along the middle (z = 2.4)."""
    col = weave(N, B.k_solid(N, c0, c1, 0.8), 0.08)
    dash = N.math("LESS_THAN", N.math("FRACT", N.math("DIVIDE", N.x, 0.13)), 0.62)
    line = N.math("LESS_THAN", N.math("ABSOLUTE", N.math("SUBTRACT", N.z, 2.4)), 0.02)
    return N.mix(N.math("MULTIPLY", dash, line), col, srgb(thread))


srgb = SA.srgb
B.KINDS.update(feed=k_feed, print=k_print, stitch=k_stitch)
B.PAINTS.update({
    "maize": ("solid", dict(c0=(238, 162, 36), c1=(255, 198, 72), scale=0.3)),
    "maize_dark": ("solid", dict(c0=(206, 118, 24), c1=(232, 146, 40), scale=0.3)),
    "leaf_plastic": ("solid", dict(c0=(74, 142, 62), c1=(110, 178, 84), scale=0.4)),
    "wheat": ("solid", dict(c0=(222, 164, 60), c1=(252, 208, 112), scale=1.2)),
    "red_paint": ("planks", dict(c0=(150, 42, 32), c1=(184, 62, 44), w=7.0, mode="h", gap=(110, 44, 36), grain=0.9)),
    "red_paint_v": ("planks", dict(c0=(150, 42, 32), c1=(184, 62, 44), w=7.0, mode="v", gap=(110, 44, 36), grain=0.9)),
    "red_enamel": ("solid", dict(c0=(178, 54, 44), c1=(210, 82, 62), scale=0.4)),
    "sandstone": ("speckle", dict(c0=(206, 178, 138), c1=(236, 212, 172))),
    "terra_cast": ("solid", dict(c0=(178, 92, 60), c1=(210, 126, 86), scale=0.6)),
    "cherry": ("planks", dict(c0=(134, 48, 36), c1=(172, 70, 48), w=0.72, mode="h", gap=(84, 28, 24))),
    "marble_green": ("marble", dict(c0=(34, 92, 72), c1=(58, 124, 96), vein=(178, 206, 172))),
})
for _n, (_c, _p) in FEEDS.items():
    _s = STYLES[_n]
    B.PAINTS["feed_" + _n] = ("feed", dict(colors=_c, piece=_p))
    B.PAINTS["feedbag_" + _n] = ("feed", dict(colors=_c, piece=_p * 0.5))
    B.PAINTS["print_" + _n] = ("print", dict(rarity=_n, amt=0.5 if _n == "Common" else 0.22))
    B.PAINTS["tape_" + _n] = ("stitch", dict(c0=tuple(int(v * 0.9) for v in _s["stripe"]), c1=_s["stripe"], thread=_s["dark"] if _n != "Legendary" else (255, 226, 150)))
    B.PAINTS["cord_" + _n] = ("solid", dict(c0=_s["dark"], c1=_s["ink"], scale=1.0))
    B.FINISH["feed_" + _n] = B.FINISH["feedbag_" + _n] = dict(ao_amt=0.25, edge_amt=0.0, top=0.0)
    B.FINISH["print_" + _n] = dict(ao_dist=0.4, ao_amt=0.45, edge_amt=0.12, edge_r=0.03, top=0.0)
B.FINISH["red_paint"] = B.FINISH["red_paint_v"] = dict(edge_amt=0.12, top=0.0)
B.PAINTS["paper"] = ("solid", dict(c0=(206, 180, 140), c1=(232, 210, 174), scale=0.8))
B.PAINTS["paper_edge"] = ("solid", dict(c0=(240, 228, 200), c1=(255, 248, 230), scale=1.0))


# ---------------------------------------------------------------------------
# Food troughs. Every one wears the golden wheat, so it never reads as a water trough.
# ---------------------------------------------------------------------------

def facing(s, x, y, z, lean=0.0):
    """Frame on the long side s (-1 front, 1 back): X right, Z up, -Y out. lean tips the top outwards."""
    return Matrix.Translation((x, s * y, z)) @ Matrix.Rotation(0.0 if s < 0 else math.pi, 4, "Z") @ Matrix.Rotation(lean, 4, "X")


def ear(k, M, h, key, rows=4, stem=0.4):
    """An ear of wheat, h tall from the foot of its stem, lying against the frame M."""
    def grain(x, z, ang, L):
        G = M @ Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.radians(ang), 4, "Y") @ Matrix.Diagonal((1, 0.62, 1, 1))
        k.lathe([(0.0, 0.0), (L * 0.27, L * 0.36), (L * 0.2, L * 0.7), (0.0, L)], 6, key, M=G)
    L = h * 0.27
    k.box((h * 0.05, h * 0.06, h * 0.8), (0, 0, h * 0.4), key, 0.0, M=M)
    step = (h * (1 - stem) - L) / rows
    for i in range(rows):
        for s in (-1, 1):
            grain(s * h * 0.015, h * stem + i * step, s * 36, L)
    grain(0, h - L, 0, L)


def sheaf(k, M, h, key, tie, spread=26):
    """Three ears tied together."""
    for a in (-spread, spread, 0):
        ear(k, M @ Matrix.Translation((0, 0 if a else -h * 0.03, h * 0.18)) @ Matrix.Rotation(math.radians(a), 4, "Y")
            @ Matrix.Translation((0, 0, -h * 0.18)), h * (1.0 if a == 0 else 0.92), key, rows=3)
    k.box((h * 0.2, h * 0.16, h * 0.09), (0, 0, h * 0.2), tie, 0.02, M=M)


def trough_plastic(b):
    """Corn-yellow moulded tub on two green runners."""
    k = b.k("Body")
    shell(k, [(5.0, 2.1, 0.6, 0.14), (5.2, 2.3, 0.65, 0.24), (5.55, 2.65, 0.7, 1.72), (5.96, 3.06, 0.8, 1.8),
              (6.0, 3.1, 0.8, 1.9), (6.0, 3.1, 0.8, 2.12), (5.9, 3.0, 0.78, 2.2), (5.45, 2.55, 0.62, 2.2), (5.35, 2.45, 0.6, 2.1),
              (5.1, 2.2, 0.55, 0.3)], "maize")
    for s in (-1, 1):
        k.box((0.62, 2.5, 0.24), (s * 1.6, 0, 0.12), "leaf_plastic", 0.08, seg=2)
        for x in (-2.0, -1.35, 1.35, 2.0):                       # ribs either side of the emblem
            k.beam((x, s * 1.2, 0.3), (x, s * 1.35, 1.74), 0.2, 0.14, (0, s, 0), "maize_dark", 0.05)
        k.lathe([(0.0, 0.0), (0.66, 0.0), (0.66, 0.1), (0.58, 0.14), (0.0, 0.14)], 20, "leaf_plastic",
                M=facing(s, 0, 1.2, 1.0, 0.115) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        ear(k, facing(s, 0, 1.38, 0.5, 0.115), 1.02, "wheat")
        k.tube([(s * 2.98, -0.55, 1.95), (s * 3.2, -0.45, 1.9), (s * 3.2, 0.45, 1.9), (s * 2.98, 0.55, 1.95)], 0.0825,
               "leaf_plastic", sides=6)


def trough_wooden(b):
    """Upright oak staves in a red barn frame with crossed braces."""
    k = b.k("Body")
    L, D, z0, z1 = 7.6, 3.0, 0.5, 2.5
    rng = random.Random(4)
    k.box((L - 0.3, D - 0.3, 0.3), (0, 0, z0 + 0.15), "oak", 0.05)
    n = 10
    for s in (-1, 1):
        for i in range(n):
            w = (L - 0.2) / n
            low = rng.uniform(0.0, 0.12)
            k.box((w + 0.002, 0.28, z1 - z0 + low), (-L / 2 + 0.1 + w * (i + 0.5), s * (D / 2 - 0.14), (z0 + z1 - low) / 2), "oak_v", 0.05)
        k.box((0.28, D - 0.5, z1 - z0 - 0.02), (s * (L / 2 - 0.35), 0, (z0 + z1) / 2), "oak_v", 0.05)
        k.box((L + 0.2, 0.42, 0.18), (0, s * (D / 2 - 0.1), z1 + 0.06), "red_paint", 0.05)
        k.box((0.42, D - 0.6, 0.18), (s * (L / 2 - 0.3), 0, z1 + 0.06), "red_paint", 0.05)
        k.box((L - 1.3, 0.12, 0.26), (0, s * (D / 2 + 0.05), z0 + 0.2), "red_paint", 0.03)
        for t in (-1, 1):
            x = s * (L / 2 - 0.55)
            k.box((0.42, 0.42, z1 + 0.1), (x, t * (D / 2 + 0.12), (z1 + 0.1) / 2), "red_paint_v", 0.06)
            k.box((0.3, 0.12, z1 - z0 - 0.34), (s * 1.02, t * (D / 2 + 0.05), (z0 + z1) / 2 + 0.17), "red_paint_v", 0.03)
            for a, c in ((z0 + 0.36, z1 - 0.1), (z1 - 0.1, z0 + 0.36)):   # crossed braces
                k.beam((s * 1.2, t * (D / 2 + 0.05), a), (s * 3.02, t * (D / 2 + 0.05), c), 0.22, 0.1 if a < c else 0.13, (0, t, 0), "red_paint", 0.02)
            k.cyl(0.11, 0.08, (s * 2.11, t * (D / 2 + 0.1) - (0.08 if t < 0 else 0), (z0 + z1) / 2 + 0.13), "metal", sides=8, axis="Y")
        k.box((0.4, D - 0.1, 0.34), (s * (L / 2 - 0.55), 0, 0.33), "red_paint", 0.05)
        ear(k, facing(s, 0, D / 2 + 0.06, z0 + 0.42), 1.42, "wheat")


def track(L, D, z, n=88, amp=0.0):
    """Ring with half-circle ends, evenly spaced; amp presses upright corrugations into it."""
    r, a = D / 2, L - D
    P = 2 * a + 2 * math.pi * r
    out = []
    for i in range(n):
        d = P * i / n
        if d < a:
            p, q = (-a / 2 + d, -r), (0, -1)
        elif d < a + math.pi * r:
            t = (d - a) / r - math.pi / 2
            p, q = (a / 2 + r * math.cos(t), r * math.sin(t)), (math.cos(t), math.sin(t))
        elif d < 2 * a + math.pi * r:
            p, q = (a / 2 - (d - a - math.pi * r), r), (0, 1)
        else:
            t = (d - 2 * a - math.pi * r) / r + math.pi / 2
            p, q = (-a / 2 + r * math.cos(t), r * math.sin(t)), (math.cos(t), math.sin(t))
        e = -amp if i % 4 in (0, 1) else 0.0
        out.append((p[0] + q[0] * e, p[1] + q[1] * e, z))
    return out


def trough_aluminum(b):
    """Sheet metal pressed into upright folds, between two red enamel hoops."""
    k = b.k("Body")
    L, D, H = 9.7, 4.1, 2.6
    prof = [(L - 0.1, 0.02, 0.0), (L, 0.03, 0.05), (L + 0.12, 0.12, 0.12), (L + 0.12, 0.12, H - 0.3), (L + 0.1, 0.0, H - 0.2),
            (L + 0.24, 0.0, H - 0.14), (L + 0.2, 0.0, H - 0.02), (L + 0.1, 0.0, H), (L - 0.2, 0.0, H), (L - 0.28, 0.0, H - 0.15),
            (L - 0.3, 0.0, 0.25)]
    k.loft([track(l, l - L + D, z, amp=a) for l, a, z in prof], "aluminum")
    for z, h, t in ((0.0, 0.34, 0.12), (H - 0.42, 0.34, 0.19)):
        k.loft([track(L + e, D + e, zz, 44) for e, zz in ((-0.05, z), (2 * t, z + 0.03), (2 * t, z + h - 0.03), (-0.05, z + h))], "red_enamel", caps=False)
    for s in (-1, 1):
        x = s * (L / 2 + 0.1)
        k.box((0.16, 0.9, 0.34), (x + s * 0.03, 0, 1.75), "red_enamel", 0.03)
        k.tube([(x + s * 0.06, -0.4, 1.75), (x + s * 0.2, -0.38, 1.4), (x + s * 0.2, 0.38, 1.4), (x + s * 0.06, 0.4, 1.75)],
               0.0675, "aluminum_dark", sides=6)
        k.box((2.3, 0.12, 1.4), (0, s * 2.14, 1.24), "red_enamel", 0.05, seg=2)            # plate with a wheat badge
        for q in (-1, 1):
            for z in (0.7, 1.78):
                k.cyl(0.07, 0.05, (q * 0.98, s * 2.2 - (0.05 if s < 0 else 0), z), "aluminum", sides=6, axis="Y")
        for q in (-0.62, 0.0, 0.62):
            ear(k, facing(s, q, 2.215, 0.62), 1.2 if q == 0 else 1.0, "wheat")


def trough_concrete(b):
    """Warm cast stone with buttresses and terracotta wheat panels."""
    k = b.k("Body")
    shell(k, [(11.4, 4.4, 0.25, 0.3), (11.6, 4.6, 0.3, 0.5), (11.75, 4.75, 0.35, 2.3), (12.0, 5.0, 0.35, 2.42), (12.0, 5.0, 0.35, 2.65),
              (11.85, 4.85, 0.3, 2.8), (10.75, 3.75, 0.45, 2.8), (10.6, 3.6, 0.45, 2.65), (10.2, 3.2, 0.5, 0.75)], "sandstone")
    for s in (-1, 1):
        k.box((11.2, 0.9, 0.36), (0, s * 1.75, 0.18), "sandstone", 0.1, seg=2)             # long sleepers
        for x in (-5.35, -1.95, 1.95, 5.35):                      # buttresses
            k.prism([(s * 2.2, 0.0), (s * 2.594, 0.0), (s * 2.594, 0.5), (s * 2.5, 2.36), (s * 2.2, 2.36)], x - 0.24, x + 0.24, "sandstone",
                    bevel=0.05)
        for x in (-3.65, 3.65):
            k.box((2.5, 0.12, 1.3), (0, 0, 0), "terra_cast", 0.04, M=facing(s, x, 2.34, 1.4, 0.04))
            for q in (-0.8, 0.0, 0.8):
                ear(k, facing(s, x + q, 2.42, 0.86, 0.04), 1.08, "wheat")
        k.box((3.0, 0.12, 1.3), (0, 0, 0), "terra_cast", 0.04, M=facing(s, 0, 2.34, 1.4, 0.04))
        sheaf(k, facing(s, 0, 2.42, 0.82, 0.04), 1.16, "wheat", "sandstone", 34)


def trough_gilded(b):
    """Cherry wood in a gold frame, a gold sheaf in every panel and wheat buds on the corners."""
    k = b.k("Body")
    L, D = 12.2, 4.4
    shell(k, [(L - 0.7, D - 0.7, 0.3, 0.75), (L - 0.4, D - 0.4, 0.35, 0.95), (L, D, 0.4, 2.95), (L, D, 0.4, 3.1),
              (L - 0.9, D - 0.9, 0.3, 3.1), (L - 1.2, D - 1.2, 0.3, 1.15)], "cherry")
    k.loft([rrect(L - 1.0, D - 1.0, 0.3, 3.05), rrect(L + 0.35, D + 0.35, 0.5, 3.05), rrect(L + 0.45, D + 0.45, 0.55, 3.2),
            rrect(L + 0.3, D + 0.3, 0.5, 3.36), rrect(L - 0.8, D - 0.8, 0.35, 3.36), rrect(L - 0.95, D - 0.95, 0.3, 3.25)],
           "gold", caps=False)
    band(k, L - 0.42, D - 0.42, 0.35, 0.82, 0.24, 0.1, "gold")
    lean = math.atan2(0.2, 2.0)
    for s in (-1, 1):
        for x in (-5.4, -1.9, 1.9, 5.4):
            k.beam((x, s * (D / 2 - 0.22), 0.95), (x, s * (D / 2 + 0.03), 3.05), 0.26, 0.12, (0, s, 0), "gold", 0.03)
        for x, w in ((-3.65, 1.45), (0.0, 1.6), (3.65, 1.45)):    # arch over each sheaf
            M = facing(s, x, D / 2 - 0.12, 1.15, lean)
            k.tube([M @ Vector((w * math.cos(a), 0, 0.72 + 0.95 * math.sin(a))) for a in [math.pi * i / 10 for i in range(11)]], 0.06, "gold", sides=5)
            sheaf(k, M @ Matrix.Translation((0, -0.05, 0.02)), 1.5, "gold", "ruby", 32)
        for t in (-1, 1):
            k.box((1.5, 0.34, 0.5), (s * (L / 2 - 1.05), t * (D / 2 - 0.45), 0.6), "gold", 0.08)     # bracket feet
            k.box((0.8, 0.9, 0.78), (s * (L / 2 - 0.8), t * (D / 2 - 0.7), 0.39), "gold", 0.1, seg=2)
            at = (s * (L / 2 - 0.1), t * (D / 2 - 0.1), 3.3)
            k.lathe([(0.0, 0.0), (0.2, 0.0), (0.14, 0.08), (0.28, 0.2), (0.2, 0.38), (0.0, 0.5)], 8, "gold", at=at)


def trough_marble(b):
    """Green marble on three gold-ringed drums, with gold wheat and swags between rosettes."""
    k = b.k("Body")
    L, D = 14.4, 5.4
    for x in (-4.9, 0.0, 4.9):
        k.lathe([(0.0, 0.0), (2.0, 0.0), (2.0, 0.3), (1.8, 0.42), (1.62, 0.62), (1.75, 0.95), (1.9, 1.2), (0.0, 1.2)], 20, "marble_green", at=(x, 0, 0))
        k.lathe([(1.55, 0.5), (1.78, 0.5), (1.78, 0.66), (1.55, 0.66)], 20, "gold", at=(x, 0, 0), closed=True)
    shell(k, [(L - 2.2, D - 1.7, 0.7, 0.95), (L - 1.2, D - 0.9, 0.9, 1.15), (L - 0.5, D - 0.4, 1.0, 1.7), (L - 0.3, D - 0.3, 1.0, 3.1),
              (L + 0.3, D + 0.3, 1.1, 3.3), (L + 0.4, D + 0.4, 1.15, 3.5), (L + 0.2, D + 0.2, 1.1, 3.7), (L - 1.0, D - 1.0, 0.8, 3.7),
              (L - 1.2, D - 1.2, 0.75, 3.55), (L - 1.7, D - 1.7, 0.7, 1.5)], "marble_green", n=6)
    band(k, L - 0.33, D - 0.33, 1.0, 2.94, 0.16, 0.09, "gold", n=6)
    band(k, L - 0.47, D - 0.39, 1.0, 1.62, 0.12, 0.09, "gold", n=6)
    y = D / 2 - 0.16
    for s in (-1, 1):
        knots = (-5.7, -3.45, -1.2, 1.2, 3.45, 5.7)
        for i, x in enumerate(knots):
            k.lathe([(0.0, 0.0), (0.24, 0.0), (0.24, 0.08), (0.12, 0.12), (0.1, 0.18), (0.0, 0.2)], 10, "gold",
                    M=facing(s, x, y - 0.02, 2.66) @ Matrix.Rotation(math.pi / 2, 4, "X"))
            if i in (0, 1, 3, 4):                                 # swag of leaves to the next rosette, a wheat ear above it
                x1 = knots[i + 1]
                pts = [(x + (x1 - x) * t / 8, -s * 0 + s * (y + 0.02), 2.58 - 0.6 * math.sin(math.pi * t / 8)) for t in range(9)]
                k.tube(pts, [0.05, 0.08, 0.11, 0.13, 0.14, 0.13, 0.11, 0.08, 0.05], "gold", sides=6)
        sheaf(k, facing(s, 0, y + 0.01, 1.76), 1.14, "gold", "ruby", 34)
        for x in (-4.575, -2.325, 2.325, 4.575):
            ear(k, facing(s, x, y + 0.05, 1.98), 0.86, "gold", rows=3)


# ---------------------------------------------------------------------------
# Bags
# ---------------------------------------------------------------------------

BAG_N = 32


def oval(a, d, z, e=2.6, rag=0.0, seed=0, lump=0.0):
    """Superellipse ring, 2a wide and 2d deep; rag tears its height up and down, lump dents its sides."""
    rng = random.Random(seed)
    out = []
    for i in range(BAG_N):
        t = 2 * math.pi * i / BAG_N
        c, s = math.cos(t), math.sin(t)
        x = math.copysign(abs(c) ** (2 / e), c)
        y = math.copysign(abs(s) ** (2 / e), s)
        k = 1 - lump * (0.5 + 0.5 * math.sin(3 * t + 5 * z) * math.sin(2 * t - 3 * z))
        out.append((a * x, d * y * k, z + (rag * (1 if i % 2 else -1) * rng.uniform(0.35, 1.0) if rag else 0.0)))
    return out


def ring_at(z):
    """Half width and depth of the bag's side at height z."""
    for (z0, a0, d0), (z1, a1, d1) in zip(SIDE, SIDE[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return a0 + (a1 - a0) * t, d0 + (d1 - d0) * t
    return SIDE[-1][1:]


SIDE = [(0.0, 0.66, 0.3), (0.05, 0.78, 0.39), (0.18, 0.835, 0.435), (0.5, 0.85, 0.45), (0.9, 0.845, 0.45), (1.25, 0.84, 0.44), (1.55, 0.825, 0.41),
        (1.8, 0.8, 0.35), (1.98, 0.775, 0.28), (2.1, 0.76, 0.245)]


def bag(b, name):
    s, tier = STYLES[name], RARITIES.index(name)
    cloth = "print_" + name
    k = b.k("Bag")
    seed = 11 + tier
    k.loft([oval(a, d, z, lump=0.05 if 0.05 < z < 2 else 0.0, rag=0.05 if z == 2.1 else 0, seed=seed) for z, a, d in SIDE], cloth, caps=False)
    k.bm.faces.new([k.bm.verts.new(p) for p in reversed(oval(0.66, 0.3, 0.0))]).material_index = k.mi(cloth)
    # the pale torn lip, then the inside of the bag
    k.loft([oval(0.76, 0.245, 2.1, rag=0.05, seed=seed), oval(0.735, 0.222, 2.105, rag=0.05, seed=seed)], "paper_edge", caps=False)
    k.loft([oval(0.735, 0.222, 2.105, rag=0.05, seed=seed), oval(0.75, 0.25, 1.86)], "paper", caps=False)
    if tier >= 2:                                                # cloth ears on the bottom corners
        for q in (-1, 1):
            k.lathe([(0.0, 0.0), (0.12, 0.02), (0.13, 0.12), (0.0, 0.26)], 8, "tape_" + name,
                    M=Matrix.Translation((q * 0.72, 0, 0.0)) @ Matrix.Diagonal((1, 2.3, 1, 1)))
    if tier >= 1:                                                # cord round the neck, gold from Epic up
        cord = "gold" if tier >= 3 else ("rope" if tier == 1 else "tape_" + name)
        z = 1.93
        a, d = ring_at(z)
        r = 0.032 if tier < 3 else 0.042
        k.tube([Vector(p) for p in oval(a + 0.012, d + 0.012, z)][::1], r, cord, sides=5, closed=True)
        front = -(d + 0.05)
        if tier <= 2:                                            # a bow
            for q in (-1, 1):
                k.tube([(0, front, z), (q * 0.13, front - 0.03, z + 0.07), (q * 0.2, front - 0.02, z), (q * 0.13, front - 0.03, z - 0.06), (0, front, z)],
                       0.024, cord, sides=5)
                k.tube([(0, front, z), (q * 0.05, front - 0.05, z - 0.1), (q * 0.09, front - 0.06, z - 0.17)], 0.024, cord, sides=5)
        else:                                                    # a seal: gem, crown points or star
            M = Matrix.Translation((0, front + 0.02, z - 0.02)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            if tier == 3:
                k.lathe([(0.0, 0.0), (0.15, 0.0), (0.15, 0.05), (0.0, 0.05)], 12, "gold", M=M)
                k.lathe([(0.1, 0.04), (0.1, 0.07), (0.05, 0.11), (0.0, 0.11)], 6, "ruby", M=M, caps=False)
            else:
                n = 16 if tier == 4 else 10
                rad = [(0.17 if i % 2 == 0 else (0.135 if tier == 4 else 0.085)) for i in range(n)]
                ring = lambda f, h: [M @ Vector((f * q * math.sin(2 * math.pi * i / n), f * q * math.cos(2 * math.pi * i / n), h))
                                     for i, q in enumerate(rad)]
                k.loft([ring(1.0, 0.0), ring(1.0, 0.05), ring(0.75, 0.075)], "gold")
                k.lathe([(0.075, 0.07), (0.075, 0.1), (0.04, 0.13), (0.0, 0.13)], 6, "ruby" if tier == 4 else "sapphire", M=M, caps=False)

    f = b.k("Feed")
    rng = random.Random(seed)
    rings = [oval(0.742, 0.232, 1.95), oval(0.72, 0.21, 2.0), oval(0.5, 0.14, 2.09), oval(0.22, 0.06, 2.14)]
    f.loft([[(x, y, z + (rng.uniform(-0.02, 0.02) if i else 0)) for x, y, z in r] for i, r in enumerate(rings)], "feedbag_" + name, caps=False)
    f.bm.verts.ensure_lookup_table()
    f.bm.faces.new(list(f.bm.verts)[-BAG_N:])

    t = b.k("Top")
    lip = dict(rag=0.045, seed=seed + 40)
    t.loft([oval(0.792, 0.286, 2.0, **lip), oval(0.79, 0.283, 2.1), oval(0.795, 0.262, 2.17), oval(0.805, 0.15, 2.25), oval(0.81, 0.07, 2.32), oval(0.81, 0.035, 2.4)],
           cloth, caps=False)
    t.loft([oval(0.77, 0.264, 2.005, **lip), oval(0.792, 0.286, 2.0, **lip)], "paper_edge", caps=False)
    t.loft([oval(0.77, 0.264, 2.005, **lip), oval(0.772, 0.263, 2.1), oval(0.777, 0.242, 2.165), oval(0.785, 0.13, 2.24), oval(0.79, 0.045, 2.31)], "paper", caps=True)
    t.box((1.68, 0.12, 0.2), (0, 0, 2.4), "tape_" + name, 0.025)
    t.tube([(0.82, 0, 2.42), (0.875, 0, 2.43), (0.89, 0, 2.38)], 0.016, "cord_" + name, sides=5)
    t.box((0.05, 0.16, 0.24), (0.885, 0, 2.28), "cord_" + name, 0.015)                     # pull tab


# ---------------------------------------------------------------------------
# The feed in a trough
# ---------------------------------------------------------------------------

def pile(k, name, round_ends):
    L, D, H = PILE
    rng = random.Random(RARITIES.index(name) * 2 + round_ends)
    mx = 9
    rings = []
    for inset, h in ((0.0, 0.0), (0.0, PILE_EDGE), (0.35, 0.52), (0.85, 0.7), (1.35, 0.79)):
        l, d = L - 2 * inset, D - 2 * inset
        r = max(d / 2 - 0.001, 0.02) if round_ends else max(0.5 - inset * 0.5, 0.05)
        q = rrect(l, d, r, 0.0, 3)
        out = []
        for i in range(4):                                       # corner arc, then points along the side after it
            arc = q[i * 4:i * 4 + 4]
            nxt = q[((i + 1) * 4) % 16]
            out += arc
            m = mx if i in (0, 2) else 0
            out += [tuple(arc[-1][j] + (nxt[j] - arc[-1][j]) * t / (m + 1) for j in range(3)) for t in range(1, m + 1)]
        amp = 0.0 if h < 0.4 else 0.06
        rings.append([(x, y, h + rng.uniform(-amp, amp)) for x, y, _ in out])
    top = max(p[2] for r in rings for p in r)
    rings = [[(x, y, z * H / top if z > PILE_EDGE else z) for x, y, z in r] for r in rings]
    off = (D + 1.0) * round_ends                                 # apart, so the bake's shadows don't mix
    v = k.loft([[(x, y + off, z) for x, y, z in r] for r in rings], "feed_" + name, caps=False)
    k.bm.faces.new(v[-len(rings[0]):]).material_index = 0
    return off


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

ASSETS = {"FeedTrough_" + t: 1024 if t != "Plastic" else 512 for t in TIERS}
ASSETS.update({"FeedBag_" + r: 1024 for r in RARITIES})
ASSETS.update({"FeedPile_" + r: 1024 for r in RARITIES})


def bake_together(parts, name, size):
    """Bake several objects into one shared texture. parts: (object, y offset it is baked at).
    Returns new objects, back in place."""
    me = bpy.data.meshes.new("Joined")
    bm = bmesh.new()
    mats, ids = [], bm.faces.layers.int.new("part")
    for i, (o, off) in enumerate(parts):
        n0 = len(bm.faces)
        base = len(mats)
        mats += list(o.data.materials)
        o.data.transform(Matrix.Translation((0, off, 0)))
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]:
            f[ids] = i
            f.material_index += base
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    names = [o.name for o, _ in parts]
    for o, _ in parts:
        bpy.data.objects.remove(o)
    joined = SA.link_obj(bpy.data.objects.new("Joined", me))
    B.bake_object(joined, "feed_" + name.lower(), size, [joined])
    out = []
    for i, (_, off) in enumerate(parts):
        part = joined.data.copy()
        bm = bmesh.new()
        bm.from_mesh(part)
        ids = bm.faces.layers.int["part"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[ids] != i], context="FACES")
        bmesh.ops.translate(bm, vec=(0, -off, 0), verts=bm.verts[:])
        bm.to_mesh(part)
        bm.free()
        part.attributes.remove(part.attributes["part"])
        part.name = names[i]
        out.append(SA.link_obj(bpy.data.objects.new(names[i], part)))
    bpy.data.objects.remove(joined)
    return out


def build(name):
    kind, which = name.split("_")
    size = 256 if B.FAST else ASSETS[name]
    SA.clear_scene()
    b = B.Building(name)
    if kind == "FeedTrough":
        globals()["trough_" + which.lower()](b)
        o = b.kits["Body"].to_object("Body")
        B.bake_object(o, "feed_" + name.lower(), size, [o])
        return SA.export_asset(name, [o], OUT_DIR)
    if kind == "FeedBag":
        bag(b, which)
        # Top is baked away from the bag, so it doesn't darken the mouth it hides.
        objs = [(b.kits[n].to_object(n), 6.0 if n == "Top" else 0.0) for n in ("Bag", "Top", "Feed")]
    else:
        objs = []
        for i, n in enumerate(("Square", "Round")):
            k = b.k(n)
            pile(k, which, i)
            objs.append((k.to_object(n), 0.0))
        objs = bake_together(objs, name, size)
        objs[1].data.transform(Matrix.Translation((0, -(PILE[1] + 1.0), 0)))
        return SA.export_asset(name, objs, OUT_DIR)
    return SA.export_asset(name, bake_together(objs, name, size), OUT_DIR)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def water_config():
    """tier name -> (size x, y, z), floor (x, z), full (x, z), floorY, fullY from Config/Water.luau."""
    src = open(os.path.join(SA.ROOT, "..", "src", "shared", "Config", "Water.luau")).read()
    num = r"([\d.]+)"
    pat = (r"size = Vector3\.new\(%s, %s, %s\), asset = \"Trough_(\w+)\",\s*basin = \{ floor = Vector2\.new\(%s, %s\), "
           r"full = Vector2\.new\(%s, %s\), floorY = %s, fullY = %s") % ((num,) * 9)
    out = {}
    for m in re.findall(pat, src):
        v = [float(q) for i, q in enumerate(m) if i != 3]
        out[m[3]] = (v[0:3], v[3:5], v[5:7], v[7], v[8])
    return out


def load(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, name + ".glb"))
    bpy.context.view_layer.update()
    return {o.name.split(".")[0]: o for o in set(bpy.data.objects) - before if o.type == "MESH"}


def bounds(o):
    pts = [o.matrix_world @ v.co for v in o.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def verify(names):
    bad = []
    conf = water_config()
    assert len(conf) == len(TIERS), "could not read Config/Water.luau"
    for name in names:
        SA.clear_scene()
        objs = load(name)
        kind, which = name.split("_")
        tris = sum(SA.tri_count(o) for o in objs.values())
        print("%s  %d triangles, %d KB" % (name, tris, os.path.getsize(os.path.join(OUT_DIR, name + ".glb")) // 1024))
        for n, o in sorted(objs.items()):
            lo, hi = bounds(o)
            print("    %-8s size (Roblox X, Y, Z) %.3f, %.3f, %.3f   centre %.3f, %.3f, %.3f   %d triangles" % (
                n, hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1], (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, -(lo[1] + hi[1]) / 2, SA.tri_count(o)))
        if kind == "FeedTrough":
            size, floor, full, y0, y1 = conf[which]
            o = next(iter(objs.values()))
            lo, hi = bounds(o)
            for axis, want in ((0, size[0]), (2, size[1]), (1, size[2])):
                if abs(hi[axis] - lo[axis] - want) > 0.02 or (axis < 2 and abs(hi[axis] + lo[axis]) > 0.02):
                    bad.append("%s: axis %d runs %.3f..%.3f, want %.3f" % (name, axis, lo[axis], hi[axis], want))
            tree = BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
            down = tree.ray_cast(Vector((0.1, 0.05, 20)), Vector((0, 0, -1)))[0].z
            wall = []
            for z, want in ((y0 + 0.1, floor), (y1, full)):
                for d, half in ((Vector((1, 0, 0)), want[0] / 2), (Vector((0, 1, 0)), want[1] / 2)):
                    for s in (-1, 1):
                        hit = tree.ray_cast(Vector((0, 0, z)), d * s)
                        wall.append(hit[3] - half)
            print("    basin floor %.2f (surface starts at %.2f), walls beyond the surface's edge by %s" % (down, y0, ", ".join("%+.2f" % w for w in wall)))
            if down > y0 or min(wall) < -0.2 or max(wall) > 0.05:
                bad.append("%s: the basin does not match" % name)
        elif kind == "FeedBag" and set(objs) != {"Bag", "Top", "Feed"} or kind == "FeedPile" and set(objs) != {"Square", "Round"}:
            bad.append("%s: objects are %s" % (name, sorted(objs)))
        elif kind == "FeedPile":
            for n, o in objs.items():
                lo, hi = bounds(o)
                if max(abs(hi[i] - lo[i] - PILE[i]) for i in range(3)) > 0.01 or abs(hi[1] + lo[1]) > 0.01:
                    bad.append("%s %s: box is wrong" % (name, n))
    print("\n".join(["PROBLEMS"] + bad) if bad else "all checks passed")
    return not bad


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

def show(name, M, hide=()):
    objs = load(name)
    for n, o in objs.items():
        if n in hide:
            bpy.data.objects.remove(o)
        else:
            o.matrix_world = M @ o.matrix_world
    return objs


def fill(tier, rarity, M, level):
    """The pile as the game sets it: stretched to the basin and raised to `level` (0..1)."""
    _, floor, full, y0, y1 = water_config()[tier]
    size = [floor[i] + (full[i] - floor[i]) * level for i in range(2)]
    z = y0 + (y1 - y0) * level
    drop = Matrix.Translation((0, 0, z - PILE_EDGE)) @ Matrix.Diagonal((size[0] / PILE[0], size[1] / PILE[1], 1, 1))
    show("FeedPile_" + rarity, M @ drop, hide=("Square",) if tier == "Aluminum" else ("Round",))


def scene(res, samples=24):
    SA.clear_scene()
    SA.setup_preview_scene(res, samples)
    bpy.context.scene.render.threads = 4


def preview_troughs():
    scene((1800, 900))
    spots = [(-10.5, 0), (-1.5, 0), (9.0, 0), (-14.5, 9.5), (0.5, 9.5), (16.5, 9.5)]
    for t, r, (x, y) in zip(TIERS, RARITIES, spots):
        M = Matrix.Translation((x, y, 0))
        show("FeedTrough_" + t, M)
        fill(t, r, M, 0.85)
    B.figure(-17.0, 0)
    SA.render(os.path.join(SA.PREV, "feed_troughs.png"), (1.0, -32, 17), (1.0, 5.0, 0.6), 30)


def preview_filling():
    scene((1800, 700))
    for i, level in enumerate((None, 0.05, 0.5, 1.0)):
        M = Matrix.Translation(((i - 1.5) * 8.6, 0, 0))
        show("FeedTrough_Wooden", M)
        if level is not None:
            fill("Wooden", "Common", M, level)
    SA.render(os.path.join(SA.PREV, "feed_trough_filling.png"), (0, -26, 17), (0, 0, 0.8), 32)


def preview_bags():
    scene((1800, 1000))
    for i, r in enumerate(RARITIES):
        x = (i - 2.5) * 2.2
        show("FeedBag_" + r, Matrix.Translation((x, 1.6, 0)))
        show("FeedBag_" + r, Matrix.Translation((x, -1.2, 0)), hide=("Top",))
        show("FeedBag_" + r, Matrix.Translation((x + 0.1, -2.75, -1.94)) @ Matrix.Rotation(0.1, 4, "Z"), hide=("Bag", "Feed"))
    SA.render(os.path.join(SA.PREV, "feed_bags.png"), (0, -14.5, 8.2), (0, -0.3, 0.9), 36)


def preview_closeups():
    """Every trough from the front corner and the back, close enough to judge the paint."""
    scene((2000, 1500))
    for i, t in enumerate(TIERS):
        x, y = (i % 2 - 0.5) * 17, (i // 2) * 13
        show("FeedTrough_" + t, Matrix.Translation((x, y, 0)) @ Matrix.Rotation(0.45 if i % 2 else -0.45, 4, "Z"))
    SA.render(os.path.join(SA.PREV, "feed_troughs_closeup.png"), (0, -26, 25), (0, 10.5, 0), 38)


PREVIEWS = {"FeedTrough": (preview_troughs, preview_filling, preview_closeups), "FeedBag": (preview_bags,), "FeedPile": ()}


def main():
    args = sys.argv[1:]
    names = list(ASSETS)
    if "--only" in args:
        names = args[args.index("--only") + 1].split(",")
    if "--no-export" not in args:
        for n in names:
            print("exported", build(n), flush=True)
    ok = "--no-verify" in args or verify(names)
    if "--no-preview" not in args:
        for kind in dict.fromkeys(n.split("_")[0] for n in names):
            for fn in PREVIEWS[kind]:
                fn()
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
