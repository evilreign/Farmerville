"""The Core's shared pieces (W2Pack_Core): the gate, wall rocks and animal tunnels of zones 7 to 9.

Dark basalt, giant tusks and old gold: a little of Bone Canyon, the Lava Fields and the Golden City in each. Front faces -Y; the gate's and
the tunnels' openings are World 1's. No holes, spots or clusters of small round things anywhere (docs/WORLD2.md).
Rocks come first in every builder: Site.rock paints by face order, which a bevelled piece before it would upset.
"""
import math

from mathutils import Matrix, Vector

import buildings as B
import small_assets as SA
import world1 as W1
import world1_jungle_props as JP
import world1_savannah_props as SP
import world2_core_kit as CK
from world2_core_kit import FRONT, TAU, V, polar, sm

B.PAINTS.update({
    "core_carved": ("sunrock", dict(c0=(104, 84, 86), c1=(166, 138, 128), band=(94, 76, 80), g0=(186, 154, 124), g1=(214, 182, 146), moss=1.9)),
    "core_teal": CK.sol((44, 126, 138), (84, 172, 176), 0.4),
    "core_flame": CK.sol((255, 118, 34), (255, 160, 60), 0.4),
})
R, T = Matrix.Rotation, Matrix.Translation


def sun(k, M, r, rays=8, key="core_gold", ray="core_gold_deep"):
    """A round boss with a few broad rays, facing -Y."""
    k.lathe([(r * 0.62, -0.1), (r * 0.66, 0.16 * r), (r * 0.5, 0.3 * r), (0, 0.36 * r)], 20, key, M=M @ FRONT)
    for i in range(rays):
        a = TAU * i / rays + math.pi / 2
        L = r * (1.5 if i % 2 == 0 else 1.2)
        k.prism([(r * 0.74, -r * 0.2), (L * 0.86, -r * 0.13), (L, 0), (L * 0.86, r * 0.13), (r * 0.74, r * 0.2)], -0.16 * r, 0.05, ray, axis="Y", bevel=0.05 * r, M=M @ R(-a, 4, "Y"))


def tusk(k, pts, r, bands=()):
    """A great smooth tusk along pts, with broad gold bands at these steps."""
    q = sm([Vector(p) for p in pts])
    n = len(q) - 1
    rad = [r * (1 - 0.86 * (i / n) ** 1.7) for i in range(n + 1)]
    k.tube(q, rad, "core_bone", 14)
    for i in bands:
        d = (q[i + 1] - q[i - 1]).normalized() * r * 0.32
        k.tube([q[i] - d, q[i] + d], rad[i] * 1.12, "core_gold", 14)


def brazier(s, x, y, z, u=1.0):
    """A gold bowl with one lava-coloured flame."""
    s.k.lathe([(0.5 * u, 0), (0.42 * u, 0.5 * u), (1.0 * u, 1.1 * u), (1.35 * u, 1.9 * u), (1.15 * u, 1.95 * u), (0, 1.6 * u)], 14, "core_gold", at=(x, y, z))
    s.part("GlowLava").lathe([(0.75 * u, 1.65 * u), (1.0 * u, 2.3 * u), (0.62 * u, 3.3 * u), (0, 4.5 * u)], 10, "core_flame", at=(x, y, z))


def coregate(s):
    """Carved basalt posts, two tusks reaching up over the beam and an old gold sun in the middle."""
    k = s.k
    half = W1.GATE_OPENING / 2
    for e in (-1, 1):
        for x, y, a, b, c in ((half + 8.6, 1.2, 8.6, 8.4, 11.0), (half + 13.6, 1.4, 8.4, 8.4, 16.0), (half + 7.4, -4.4, 5.0, 4.2, 2.8), (half + 12.6, -4.6, 5.6, 4.6, 5.0)):
            s.rock((a, b, c), (e * x, y, 0), "core_rock")
    for e in (-1, 1):
        px = e * (half + 2.7)
        k.box((6.6, 6.6, 2.4), (px, 0, 1.2), "core_carved", 0.45)
        k.loft([[V(px + x * q, y * q, z) for x, y in ((-2.5, -2.5), (2.5, -2.5), (2.5, 2.5), (-2.5, 2.5))] for z, q in ((2.2, 1.06), (20.6, 0.88))], "core_carved", bevel=0.4)
        for z, w in ((3.4, 5.6), (18.6, 4.95)):
            k.box((w, w, 0.9), (px, 0, z), "core_gold", 0.14)
        k.box((5.8, 5.8, 1.6), (px, 0, 21.2), "core_carved", 0.35)
        k.box((2.3, 0.5, 8.6), (px, -2.5, 9.6), "core_teal", 0.16)          # an inlaid panel with one sun
        sun(k, T((px, -2.75, 11.0)), 0.95)
        tusk(k, ((e * (half + 7.6), -2.2, 0), (e * (half + 9.8), -2.6, 8.6), (e * (half + 7.8), -2.4, 18.0), (e * (half + 0.6), -1.8, 26.0), (e * 11.5, -1.2, 30.2)), 2.0, bands=(2, 6))
        lx = px - e * 4.0
        k.box((2.0, 1.8, 1.0), (px - e * 3.0, -0.9, 11.2), "core_carved", 0.2)
        brazier(s, lx, -0.9, 11.2, 0.8)
    k.box((2 * half + 9.6, 3.6, 3.0), (0, 0, 23.0), "core_carved", 0.5)
    k.box((2 * half - 2, 3.9, 0.7), (0, 0, 23.0), "core_gold", 0.12)
    k.prism([(-9.0, 24.2), (9.0, 24.2), (6.4, 27.6), (2.4, 29.2), (-2.4, 29.2), (-6.4, 27.6)], -1.5, 1.5, "core_carved", axis="Y", bevel=0.4)
    sun(k, T((0, -1.6, 26.6)), 2.5, 12)
    for x in (-6.6, 6.6):
        k.tube([(x, -0.6, 21.8), (x, -0.6, 18.8)], 0.24, "core_gold_deep", 8)
    k.box((17.8, 0.55, 5.7), (0, -0.45, 16.3), "core_gold_deep", 0.2)
    s.part("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "core_marble_warm", 0.08)
    s.weight = 0.9


def cliff_a(s):
    """Broad shelves of basalt, stepping back."""
    for a in ((-12.4, 0.4, 14, 13, 23, 4), (0.4, 1.4, 16, 13, 28, 5), (12.6, 0.4, 14, 13, 24, 4), (-6.0, 4.2, 12, 9, 28.5, 5), (7.0, 4.2, 12, 9, 28, 5), (-4.8, -5.2, 10, 6, 8.6, 2), (13.4, -4.8, 8, 6, 6.4, 1), (-15.0, -4.6, 6, 5, 4.6, 1)):
        SP.strata(s, "core_rock", *a)
    s.weight = 0.55


def cliff_b(s):
    """Tall leaning slabs with warm rock showing between them."""
    s.rock((26, 8, 24), (0, 4.6, 0), "core_ember", yaw=0.0)
    for x, y, a, b, c, t in ((-10.6, 0.6, 9.6, 9.0, 22.0, -0.05), (-2.0, 0.4, 9.4, 9.4, 28.0, -0.04), (7.4, 0.6, 9.8, 9.0, 25.0, -0.05), (12.6, -1.6, 6.4, 7.2, 14.0, 0.0), (-6.4, -4.8, 7.4, 5.4, 11.6, 0.0), (3.4, -5.2, 6.6, 4.8, 7.6, 0.0), (-13.0, -4.4, 4.8, 4.4, 4.4, 0.0)):
        s.rock((a, b, c), (x, y, 0), "core_rock", tilt=t, bevel=0.13)
    s.weight = 0.6


def cliff_c(s):
    """A wide wall with a carved panel the people of Agartha left: one great sun of old gold between two columns."""
    k = s.k
    for a in ((-17.6, 0.6, 13, 13, 25, 4), (17.8, 0.6, 13, 13, 22.5, 4), (0, 5.4, 25, 8, 28, 5), (-21.0, -4.8, 6, 5, 5.6, 1), (21.2, -4.6, 6, 6, 7.4, 2)):
        SP.strata(s, "core_rock", *a)
    s.rock((28, 12, 8.6), (0, 0.8, 18.6), "core_rock", yaw=0.0)
    s.rock((24, 8, 19.6), (0, 2.6, 0), "core_rock_bare", yaw=0.0)
    k.box((20.0, 3.0, 17.6), (0, -1.0, 9.2), "core_carved", 0.5)
    k.box((22.6, 5.6, 1.8), (0, -2.0, 0.9), "core_carved", 0.35)
    k.box((22.0, 4.8, 1.7), (0, -1.8, 18.4), "core_carved", 0.35)
    k.box((20.6, 4.9, 0.55), (0, -1.84, 17.4), "core_gold", 0.1)
    for e in (-1, 1):
        k.lathe([(1.7, 1.6), (1.7, 2.4), (1.3, 2.9), (1.15, 15.0), (1.65, 16.0), (1.65, 17.5)], 14, "core_carved", at=(e * 8.6, -3.0, 0))
        for z in (3.2, 14.6):
            k.lathe([(1.2, -0.3), (1.42, -0.2), (1.42, 0.2), (1.2, 0.3)], 14, "core_gold", at=(e * 8.6, -3.0, z), caps=False)
    sun(k, T((0, -2.45, 9.6)), 3.9, 12)
    s.weight = 0.6


def tunnel_rocks(s, H, S):
    for e in (-1, 1):
        for x, y, a, b, c in ((H + 4.6, -3.0, 8.4, 9.0, 13.0), (H + 9.6, -2.4, 9.4, 11.0, 19.0), (H + 15.0, -1.6, 9.0, 11.0, 23.0), (H + 10.4, -7.8, 5.0, 4.4, 4.2)):
            s.rock((a, b, c * s.rng.uniform(0.95, 1.05)), (e * x, y, 0), "core_rock")
    for x, y, z, a, b, c in ((-9, 2, 13.4, 15, 12, 9), (9, 2, 13.4, 15, 12, 10), (0, 1.8, 18.6, 24, 12, 8.4), (0.6, 3.4, 24.0, 19, 9, 5.0)):
        s.rock((a, b, c), (x, y, z), "core_rock", bevel=0.07)


def mouth_a(s):
    """A den in the basalt between two great banded tusks."""
    H, S = CK.tunnel(s, "core_a")
    tunnel_rocks(s, H, S)
    SP.rock_ring(s, H, S, "core_rock_warm", 7)
    JP.clear_opening(s)
    for e in (-1, 1):
        s.rock((6.2, 5.6, 4.4), (e * (H + 5.4), -10.6, 0), "core_rock")
        s.rock((4.6, 6.6, S + 1.8), (e * (H + 2.2), -7.6, 0), "core_rock_warm", yaw=0.0)      # jambs under the ring
    top = S + H
    for e in (-1, 1):
        tusk(s.k, ((e * (H + 5.0), -10.6, 0), (e * (H + 7.0), -11.6, 6.4), (e * (H + 5.4), -12.2, 13.4), (e * (H + 0.2), -12.2, top + 3.0), (e * 2.4, -11.8, top + 7.0)), 1.75, bands=(3, 8))
    s.k.box((4.6, 3.0, 4.6), (0, 0, 0), "core_carved", 0.4, M=T((0, -10.6, top + 5.2)) @ R(math.pi / 4, 4, "Y"))
    sun(s.k, T((0, -12.15, top + 5.2)), 1.5)
    s.weight = 0.85


def mouth_b(s):
    """A carved doorway from the old city, with a sun over the arch and a fire on each side."""
    k = s.k
    H, S = CK.tunnel(s, "core_b")
    tunnel_rocks(s, H, S)
    JP.clear_opening(s)
    top = S + H
    n = 9
    for i in range(n):                                       # the arch, stone by stone
        a = math.pi * (i + 0.5) / n
        d = V(math.cos(a), 0, math.sin(a))
        M = B.frame_matrix(V(0, -8.4, S) + d * (H + 1.55), V(0, 1, 0).cross(d), V(0, 1, 0), d)
        key = i == n // 2
        k.box((3.55, 5.4 + (0.8 if key else 0.2 * (i % 2)), 3.3 + (1.0 if key else 0)), (0, 0, 0.4 if key else 0), "core_gold" if key else "core_carved", 0.28, M=M)
    for e in (-1, 1):
        x = e * (H + 1.75)
        k.box((5.0, 6.8, 1.8), (x, -8.4, 0.9), "core_carved", 0.35)
        k.box((3.7, 5.6, S - 1.4), (x, -8.4, 1.6 + (S - 1.4) / 2), "core_carved", 0.35)
        k.box((4.0, 5.9, 0.7), (x, -8.4, S - 0.6), "core_gold", 0.12)
        fx = e * (H + 5.9)
        k.box((3.2, 3.2, 4.4), (fx, -10.6, 2.2), "core_carved", 0.4)
        k.box((3.5, 3.5, 0.6), (fx, -10.6, 3.8), "core_gold", 0.1)
        brazier(s, fx, -10.6, 4.4, 0.95)
    k.prism([(-7.0, top + 2.4), (7.0, top + 2.4), (5.0, top + 6.8), (0, top + 9.4), (-5.0, top + 6.8)], -10.4, -6.4, "core_carved", axis="Y", bevel=0.4)
    sun(k, T((0, -10.45, top + 5.8)), 1.9)
    s.weight = 0.9


def textures():
    """World 1's swirl in ember (A) and gold (B)."""
    import os

    import bpy
    import numpy as np
    for tag, order, gain in (("core_a", [2, 1, 0], (1.40, 0.62, 0.30)), ("core_b", [2, 1, 0], (1.45, 1.22, 0.50))):
        for src, out in (("w1_void", "w2_void_"), ("w1_void_swirl", "w2_void_swirl_")):
            if os.path.exists(SA.tex(out + tag + ".png")):
                continue
            im = bpy.data.images.load(SA.tex(src + ".png"))
            w, h = im.size
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[::-1]
            W1.save_png(out + tag + ".png", np.clip(a[..., order] * 255 * np.array(gain), 0, 255), a[..., 3] * 255 if "swirl" in src else None)
            bpy.data.images.remove(im)


MODELS = {"CoreGate": coregate, "CoreCliff_A": cliff_a, "CoreCliff_B": cliff_b, "CoreCliff_C": cliff_c, "CoreMouth_A": mouth_a, "CoreMouth_B": mouth_b}
PACKS = {"Core": ["CoreGate"], "CoreCliffs": ["CoreCliff_A", "CoreCliff_B", "CoreCliff_C"], "CoreMouths": ["CoreMouth_A", "CoreMouth_B"]}
