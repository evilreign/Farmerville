"""The Garden Crate's Victorian Greenhouse, in a pack of its own so that it can change without baking and importing the whole garden again.

    python assets/blender/garden_greenhouse.py            # bake, export, check, preview
    python assets/blender/garden_greenhouse.py --draft    # a small quick bake into /tmp/decor_draft

Writes assets/Decor/FarmPack_Greenhouse.glb and assets/textures/garden_greenhouse.png. The shape is deco_greenhouse in garden.py.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)

import decor_pack as D
import garden

JOINTS = {n: garden.JOINTS[n] for n in ("VentL", "VentR", "GreenBasket")}
PLAIN = {n: garden.GLASS for n in ("Glass", "GlassL", "GlassR")}
HANG = {n: garden.HANG[n] for n in ("GlassL", "GlassR")}
PACK = D.Pack("Greenhouse", {"garden_greenhouse": {"deco_greenhouse": garden.deco_greenhouse}}, {"deco_greenhouse": (14, 10, 13.5)}, JOINTS, PLAIN, hang=HANG, more=1.7)


def previews(pack):
    D.scene((1300, 1100))
    pack.load({"deco_greenhouse": (0, 0, math.radians(-25))})
    D.shot("garden_greenhouse", (0, -40, 13), (0, 0, 7), 60)


if __name__ == "__main__":
    PACK.main(previews)
