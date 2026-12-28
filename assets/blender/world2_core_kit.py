"""Paints and small helpers shared by The Core (World 2, zones 7 to 9): Bone Canyon, Lava Fields, Golden City of Agartha.

The rules of world1_props.py hold: a builder gets a Site, the front faces -Y, 1 unit is 1 stud, the base is at z = 0.
Alex has trypophobia: no holes, pits, pores, bubbles, or groups of small round things on anything.
"""
import math

from mathutils import Matrix, Vector

import buildings as B
import small_assets as SA
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
import world1_savannah_props as SP  # noqa: F401  (its paints are used too)

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol, polar, srgb = P.sm, P.sol, JP.polar, SA.srgb
FRONT = Matrix.Rotation(math.pi / 2, 4, "X")                 # turns a lathe so that its axis points at the viewer


def k_flow(N, c0, c1, bright, w=2.2):
    """Slow molten rock: long soft streaks that follow the length of the stream (X or Z), never cells or bubbles."""
    a = N.vnoise(N.combine(N.math("MULTIPLY", N.u, 0.10), N.math("MULTIPLY", N.y, 0.45), N.math("MULTIPLY", N.z, 0.10)), 1.0 / w, 2.0)
    col = N.mix(N.centred(a, 1.8), srgb(c0), srgb(c1))
    return N.mix(N.maprange(a, 0.56, 0.74, 0.0, 0.8), col, srgb(bright))


B.KINDS.update(flow=k_flow)
ROCK = dict(c0=(74, 60, 66), c1=(142, 118, 114), band=(62, 50, 58))
B.PAINTS.update({
    # the walls of The Core: dark warm basalt in soft layers, pale dust lying on the tops
    "core_rock": ("sunrock", dict(**ROCK, g0=(164, 134, 112), g1=(196, 164, 134), moss=0.84)),
    "core_rock_bare": ("sunrock", dict(**ROCK, g0=(164, 134, 112), g1=(196, 164, 134), moss=1.9)),
    "core_rock_warm": ("sunrock", dict(c0=(122, 92, 80), c1=(196, 156, 126), band=(108, 80, 74), g0=(206, 172, 132), g1=(232, 202, 160), moss=0.84)),
    "core_ember": ("sunrock", dict(c0=(92, 56, 54), c1=(176, 92, 66), band=(78, 48, 52), g0=(214, 122, 66), g1=(240, 160, 88), moss=1.9)),
    "core_dust": sol((176, 146, 116), (214, 184, 148), 0.5),
    "core_throat": sol((58, 44, 48), (92, 70, 70), 0.4),
    # bone: smooth, warm ivory, no pores
    "core_bone": sol((214, 194, 160), (252, 240, 214), 0.45), "core_bone_dark": sol((172, 146, 116), (216, 190, 154), 0.45),
    # gold and pale stone
    "core_gold": sol((214, 150, 48), (254, 214, 112), 0.5), "core_gold_deep": sol((168, 108, 40), (216, 156, 66), 0.5),
    "core_marble": ("ruin", dict(c0=(214, 196, 166), c1=(252, 242, 220), moss=1.9)), "core_marble_warm": ("ruin", dict(c0=(196, 160, 120), c1=(238, 208, 164), moss=1.9)),
    # lava, for pieces that aren't Neon
    "core_lava": ("flow", dict(c0=(226, 82, 30), c1=(250, 140, 44), bright=(255, 206, 96))),
    "core_lava_edge": sol((150, 50, 34), (206, 84, 44), 0.4),
})
B.FINISH["core_lava"] = dict(ao_amt=0.0, edge_amt=0.0)
B.FINISH["core_gold"] = dict(ao_amt=0.5, edge_amt=0.45)


def tunnel(s, tag):
    """The inside of an animal tunnel, as in World 1, with swirl w2_void_<tag>.png in the dark. Returns (half width, spring height)."""
    H, S = W1.CAVE_HALF, W1.CAVE_SPRING
    t = s.kits["Throat"] = W1.InsideKit("Throat")
    t.loft([W1.arch(y, H * q, S * q) for y, q in ((-9.6, 1.06), (-7, 1.0), (-3, 0.98), (2, 0.97), (9, 0.95))], "core_throat", caps=False)
    t.loft([W1.arch(9.0, H * 0.95, S * 0.95), W1.arch(9.05, 0.2, 0.2)], "core_throat", caps=False)

    def voids():
        out = W1.void_discs()
        for o, tx in zip(out, ("w2_void_" + tag, "w2_void_swirl_" + tag)):
            o.data.materials.clear()
            o.data.materials.append(SA.tex_material(tx, SA.tex(tx + ".png"), alpha="swirl" in tx, rough=1.0))
        return out
    s.extras.append(voids)
    return H, S
