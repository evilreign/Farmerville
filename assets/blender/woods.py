"""Sculpted trunks for the trees of the packs: a high-detail sculpt (sculpt.py) baked to colour and normal pictures.

`trunk(limbs, look, ...)` gives a function for Pack.ready. sculpt.py says what this needs (PYTHONPATH=/tmp/sculptlibs).
"""
import math
import random

import bpy
import numpy as np

import sculpt as S
import spirit_tree as W

LOOKS = {
    "maple": dict(bark=((0, (44, 28, 22)), (0.3, (92, 64, 48)), (0.6, (142, 104, 76)), (0.85, (182, 142, 106)), (1, (212, 176, 136))), moss=((86, 116, 44), (160, 186, 84))),
    "pine": dict(bark=((0, (40, 24, 22)), (0.3, (90, 54, 42)), (0.6, (140, 92, 66)), (0.85, (180, 126, 90)), (1, (208, 158, 118))), moss=((60, 104, 58), (124, 168, 92))),
}


def trunk(limbs, look, roots=7, reach=3.4, foot=1.3, step=0.07, tris=5000, size=1024, seed=1):
    """limbs: [(points, radii)]; the first is the trunk itself. Roots grow out of its foot."""
    def make(where):
        rng = random.Random(seed)
        L = dict(lean=0.0, glow=(0, 0, 0), **LOOKS[look])
        P = np.concatenate([np.array(p, float) for p, _ in limbs])
        side = max(reach + 0.6, np.abs(P[:, :2]).max() + 0.8)
        c = S.Clay((-side, -side, -0.5), (side, side, P[:, 2].max() + 0.7), step)
        body, rad = limbs[0]
        c.tube(body, rad, 0.3, n=70, bark=False)
        for i in range(roots):                                     # the trunk is a bundle of the strands its roots grow into
            a = math.tau * i / roots + rng.uniform(-0.12, 0.12)
            b = a + rng.choice((-1, 1)) * rng.uniform(0.15, 0.4)
            far = reach * rng.uniform(0.82, 1.0)
            pts, r = [(far * math.cos(b), far * math.sin(b), 0.0), (far * 0.72 * math.cos(b), far * 0.72 * math.sin(b), 0.1), (foot * 1.35 * math.cos(a), foot * 1.35 * math.sin(a), 0.34)], [0.04, 0.16, 0.34]
            for k in range(1, 7):
                t = k / 6
                q = S.through(body, 13)[2 * k]
                w = float(np.interp(t, np.linspace(0, 1, len(rad)), rad))
                pts.append((q[0] + w * 0.72 * math.cos(a + 0.5 * t), q[1] + w * 0.72 * math.sin(a + 0.5 * t), q[2]))
                r.append(w * (0.42 - 0.06 * t))
            c.tube(pts, r, 0.13, n=60)
            m = np.array(pts[1])
            d = b + rng.choice((-1, 1)) * 0.5
            c.tube([m, (far * 0.9 * math.cos(d), far * 0.9 * math.sin(d), 0.0)], [0.14, 0.03], 0.12, n=12)
        for p, r in limbs[1:]:
            c.tube(p, r, 0.25, n=40)
        high = S.biggest(S.to_object("clay", *c.mesh()))
        S.modify(high, "SMOOTH", iterations=2, factor=0.5)
        low = S.finer(high)
        S.modify(high, "SMOOTH", iterations=3, factor=0.5)
        light = c.open_(S.co(high), S.eased(high, S.normals(high), 3))
        S.paint(high, np.repeat(light[:, None], 3, 1), "shade")
        W.bark(high, c.limbs, L)
        W.ground_cut(high)
        S.set_co(low, S.co(high)[:len(low.data.vertices)])
        S.modify(low, "DECIMATE", ratio=tris / len(low.data.polygons))
        S.modify(low, "TRIANGULATE")
        low.data.shade_smooth()
        bpy.ops.object.select_all(action="DESELECT")
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        colour, normal, _ = S.bake(high, low, size)
        bpy.data.objects.remove(high)
        S.picture(colour, where + ".png")
        S.picture(normal, where + "_n.png")
        low.data.materials.clear()
        low.data.materials.append(S.textured("own_" + low.name, where + ".png", where + "_n.png"))
        return low
    return make
