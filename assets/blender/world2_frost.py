"""Frozen Vault's own wall rocks and tunnel mouths: Crystal Deep's shapes (world2_deep.py) in frosted rock, snow and ice.

Models W2_FrostCliff_A/B/C, W2_FrostMouth_A/B, in the sizes and with the openings of the Deep ones. No moss, roots or mushrooms here.
Nothing dotted, pitted or crusted (Alex).
"""
import buildings as B
import world1_jungle_props as JP
import world2_deep as D
import world2_zone6 as Z6
from world2_deep_common import *

ICE = dict(c0=(84, 150, 212), c1=(152, 208, 242), c2=(240, 252, 255), z0=0.0, tone=0.42)
ROCK = dict(c0=(96, 116, 166), c1=(180, 200, 230), band=(122, 134, 188), pale=(214, 230, 246), top=(240, 248, 255))
B.PAINTS.update({
    "fr_throat": ("throat", dict(y0=-7.0, y1=-3.6, c0=(84, 104, 154), c1=(136, 158, 200))),
    "fr_rock": ("strata", dict(**ROCK, moss=0.60)), "fr_bare": ("strata", dict(**ROCK, moss=1.9)),
    "fr_shard": ("facet", dict(**ICE, z1=24.0)), "fr_shard_deep": ("facet", dict(ICE, c0=(74, 118, 200), c1=(132, 178, 236), z1=24.0)),
})
B.FINISH["fr_throat"] = B.FINISH["throat"]
for _k in ("fr_shard", "fr_shard_deep"):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.4, edge_r=0.2)
FROSTED = {"dk_throat": "fr_throat", "dk_rock": "fr_rock", "dk_bare": "fr_bare", "dk_frost": "fr_rock", "dk_moss": "frost_snow", "deep_snow": "frost_snow",
           "dk_gemviolet": "fr_shard_deep", "dk_gemcyan": "fr_shard", "deep_pink": "fr_shard"}


def frosted(fn):
    """The model fn builds, in this zone's paints."""
    def build(s):
        fn(s)
        for kit in s.kits.values():
            kit.keys = [FROSTED.get(k, k) for k in kit.keys]
    return build


def bank(s, items, tris=420):
    """Snow drifted against the foot of it: (x, y, radii)."""
    def drift(q):
        for x, y, a, b, c in items:
            Z6.lump(q, (x, y, 0), (a, b, c))
    Z6.melt(s, drift, "frost_snow", 0.5, tris, 6)


def mouth_a(s):
    """A tunnel between great leaning blades of ice."""
    H, S = JP.tunnel(s, "deep_a", "dk_throat")
    lo, hi = D.mound(s, H, S)
    D.drape(s, lo, 0.8, 1.7)
    D.drape(s, hi, 0.9, 1.9)
    for a, b, w, d, t in (((-14.8, -10.0, -0.6), (-6.4, -11.4, 26.8), 2.9, 2.1, 0.25), ((14.8, -10.2, -0.6), (8.6, -11.2, 22.6), 2.6, 1.9, -0.3),
                          ((-19.0, -8.8, -0.6), (-21.0, -10.6, 18.4), 2.2, 1.6, -0.2), ((19.0, -8.4, -0.6), (23.0, -9.8, 15.8), 2.1, 1.6, 0.5)):
        Z6.blade(s.k, a, b, w, d, "frost_blade", t)
    g = s.part("GlowIce")
    shard(g, (-17.2, -12.0, 0.4), (-16.8, -13.6, 5.4), 0.72, "deep_glow", turn=0.3)
    shard(g, (17.2, -11.8, 0.4), (18.2, -13.4, 5.8), 0.78, "deep_glow", turn=0.6)
    bank(s, ((-17.0, -11.4, 5.0, 2.8, 1.9), (17.0, -11.4, 4.8, 2.8, 1.8), (-23.4, -8.8, 3.6, 3.0, 1.9), (22.8, -8.8, 3.6, 3.0, 2.0)))
    D.clear_opening(s, H, S)
    s.weight = 0.85


def mouth_b(s):
    """A tunnel under a frozen spring: ice that ran over the arch and down both sides, under a thick quilt of snow."""
    H, S = JP.tunnel(s, "deep_b", "dk_throat")
    lo, hi = D.mound(s, H, S)
    D.drape(s, hi, 0.9, 1.7, tongues=2)

    def ice(q):
        Z6.rope(q, [(-17.6, -11.8, -1.6), (-15.6, -11.0, 5.0), (-13.4, -10.8, 11.0), (-9.8, -10.7, 17.0), (-3.6, -10.6, 20.4), (3.8, -10.6, 20.4), (9.6, -10.6, 16.8), (13.2, -10.8, 11.0), (15.2, -11.0, 5.0), (17.0, -11.8, -1.6)],
                [4.0, 2.7, 2.3, 2.2, 2.2, 2.2, 2.2, 2.3, 2.7, 3.8], sides=14)
        for x, z, L, r in ((-15.8, 13.2, 8.4, 1.3), (-19.6, 12.2, 5.4, 1.1), (15.6, 13.4, 7.4, 1.3), (19.4, 11.8, 4.8, 1.0)):   # what ran over the shoulders
            Z6.rope(q, [(x * 0.94, -6.0, z + 2.6), (x, -8.6, z + 1.4), (x, -9.4, z - L * 0.45), (x, -9.4, z - L)], [r * 1.5, r * 1.4, r * 0.85, 0.25], sides=11)
    Z6.melt(s, ice, "frost_ice_falls", 0.5, 2000, 4)

    def quilt(q):
        Z6.rope(q, [(-11.4, -9.8, 17.0), (-7.4, -9.8, 20.6), (-2.6, -9.8, 22.6), (3.0, -9.8, 22.6), (7.8, -9.8, 20.2), (11.0, -9.8, 17.2)], [0.8, 1.9, 2.3, 2.2, 1.8, 0.7], sides=12)
    Z6.melt(s, quilt, "frost_snow", 0.45, 420, 6, ground=False)
    g = s.part("GlowIce")
    shard(g, (-20.8, -12.2, 0.4), (-21.4, -13.6, 5.2), 0.74, "deep_glow", turn=0.3)
    shard(g, (20.6, -12.0, 0.4), (21.6, -13.4, 4.8), 0.72, "deep_glow", turn=0.6)
    bank(s, ((-18.6, -11.8, 4.8, 2.8, 1.9), (18.4, -11.6, 4.8, 2.8, 1.8), (-24.0, -8.8, 3.4, 3.0, 2.0), (23.4, -8.8, 3.6, 3.0, 1.8)))
    D.clear_opening(s, H, S)
    s.weight = 0.85


MODELS = {n: trimmed(D.grounded(frosted(f), seed), against=True) for n, f, seed in (
    ("FrostCliff_A", D.cliff_a, 107), ("FrostCliff_B", D.cliff_b, 114), ("FrostCliff_C", D.cliff_c, 121), ("FrostMouth_A", mouth_a, 128), ("FrostMouth_B", mouth_b, 135))}
PACKS = {"FrostCliffs": ["FrostCliff_A", "FrostCliff_B", "FrostCliff_C"], "FrostMouths": ["FrostMouth_A", "FrostMouth_B"]}
