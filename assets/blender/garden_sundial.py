"""The Garden Crate's Bronze Sundial, in a pack of its own so that it can change without baking and importing the whole garden again.

    python assets/blender/garden_sundial.py            # bake, export, check, preview
    python assets/blender/garden_sundial.py --draft    # a small quick bake into /tmp/decor_draft

Writes assets/Decor/FarmPack_Sundial.glb and assets/textures/garden_sundial.png. The shape is deco_sundial in garden.py.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)

import decor_pack as D
import garden

D.SIZE = 512 if D.DRAFT else 1024                                  # one small model needs less than a whole crate
JOINTS = {n: garden.JOINTS[n] for n in ("SundialRingA", "SundialRingB")}
PACK = D.Pack("Sundial", {"garden_sundial": {"deco_sundial": garden.deco_sundial}}, {"deco_sundial": (4, 4, 6)}, JOINTS, {}, more=1.7)


def previews(pack):
    D.scene((900, 1100))
    pack.load({"deco_sundial": (0, 0, math.radians(-18))})
    D.shot("garden_sundial", (0, -17, 6.5), (0, 0, 2.9), 60)


if __name__ == "__main__":
    PACK.main(previews)
