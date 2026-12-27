"""The four buckets Marina sells (wooden, tin, copper, golden), in ONE file. The plastic one is in water.py.

Run (Blender 5.x as a Python module):
    python assets/blender/buckets.py                 # atlas, export, check, preview
    python assets/blender/buckets.py --no-export --scale 50

Writes assets/Water/FarmPack_Buckets.glb with the models, pack rules and atlas of upgrade_shops.py
(run that first if its atlas changed; here it is half the size). The game adds the water
(src/shared/Models/Bucket.luau), so nothing may cross the inside: upgrade_shops.check_inside() looks down
into every bucket and has to see the floor.
"""
import os

import upgrade_shops as U  # noqa: I001  (first: loads bpy and sets up the path)
import bpy
import market as K
from PIL import Image

FULL_ATLAS = U.ATLAS
U.ATLAS = os.path.join(K.TEX, "buckets_atlas.png")
U.OUT = os.path.join(K.ROOT, "Water", "FarmPack_Buckets.glb")
U.MODELS = {"Bucket_" + kind: U.single(U.bucket, kind) for kind in U.BUCKETS}
U.PREVIEW_PREFIX = "buckets"
U.SHOTS = {"fill": ((1500, 1150), ((0, -9.5, 13.5), (0, -0.15, 0.4), 40))}
FILLS = (0.1, 0.5, 0.85, 1.0)


def make_atlas():
    im = Image.open(FULL_ATLAS).convert("RGB")
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(U.ATLAS)


def layout(_kind, place):
    """One column for each bucket, one row for each fill, with the surface the game adds."""
    water = bpy.data.materials.new("water")
    water.use_nodes = True
    water.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = U.srgb((92, 170, 196))
    sources = {o.name.split("__")[0]: o for o in bpy.data.objects if o.name.startswith("Bucket_")}
    for i, kind in enumerate(U.BUCKETS):
        for j, f in enumerate(FILLS):
            x, y = -3.3 + 2.2 * i, 2.7 - 1.95 * j
            o = sources["Bucket_" + kind].copy()
            o.name = "Shown"
            bpy.context.scene.collection.objects.link(o)
            o.matrix_world = K.M(x, y, 0)
            bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=(0.94 + 0.24 * f) / 2, depth=0.047, location=(x, y, 0.12 + 0.96 * f))
            bpy.context.object.data.materials.append(water)


U.make_atlas = make_atlas
U.layout = layout

if __name__ == "__main__":
    U.main()
    U.check_inside()
