"""Pictures of the two tools the player digs the abandoned mine open with (W1_MinePickaxe, W1_MineShovel), as they are in the pack.

    python assets/blender/mine_tools_view.py                                    # assets/previews/mine_tools.png
    python assets/blender/mine_tools_view.py --draft [--packs dir] [--out dir]   # each from the front, the side and close by
"""
import math
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402

arg = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
DRAFT = "--draft" in sys.argv
OUT = arg("--out", "/tmp/w1draft" if DRAFT else SA.PREV)
PACKS = arg("--packs", "/tmp/w1draft" if DRAFT else os.path.join(SA.ROOT, "World1"))


def main():
    T.clear_scene()
    SA.setup_preview_scene((1200, 900) if DRAFT else (1920, 1080), 16 if DRAFT else 64)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PACKS, "W1Pack_SavannahMine.glb"))
    tools = {}
    for o in set(bpy.data.objects) - before:
        if o.name in ("W1_MinePickaxe__Body", "W1_MineShovel__Body"):
            pts = [v.co for v in o.data.vertices]
            print(o.name, SA.tri_count(o), "tris", [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)], flush=True)
            tools[o.name[7:].split("__")[0]] = o
        o.hide_render = True

    def stand(name, x, yaw, lean=0.0, y=0.0):
        c = tools[name].copy()
        c.matrix_world = Matrix.Translation((x, y, 0.02)) @ Matrix.Rotation(lean, 4, "Y") @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        c.hide_render = False
        bpy.context.scene.collection.objects.link(c)
        return c

    if not DRAFT:
        stand("Pickaxe", 4.0 - 1.9, 62)            # beside x = 0, where two tiles of the lawn meet
        stand("Shovel", 4.0 + 1.9, -28)
        SA.render(os.path.join(OUT, "mine_tools.png"), (4.0, -10.5, 4.3), (4.0, 0, 2.3), 37)
        return
    for name in ("Pickaxe", "Shovel"):
        shown = [stand(name, -3.0, 0), stand(name, 0.0, 90), stand(name, 3.0, 145)]   # its front, its side, and from behind
        SA.render(os.path.join(OUT, "tool_%s.png" % name.lower()), (0, -13, 3.0), (0, 0, 2.3), 52)
        for o in shown:
            bpy.data.objects.remove(o)
        shown = [stand(name, 0, 40)]
        z = 4.0 if name == "Pickaxe" else 0.9
        SA.render(os.path.join(OUT, "tool_%s_close.png" % name.lower()), (0, -4.6, z + 1.0), (0, 0, z), 45)
        for o in shown:
            bpy.data.objects.remove(o)


if __name__ == "__main__":
    main()
