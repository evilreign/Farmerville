"""The building hammer the player holds in build mode.

Run (Blender 5.x as a Python module):
    python assets/blender/hammer.py                 # export, verify, preview
    python assets/blender/hammer.py --no-export     # preview only

Same conventions and baked painterly shaders as buildings.py: 1 metre = 1 stud, one texture
(assets/textures/hammer_farm.png). Hammer_Farm.glb stands on the end of its handle, which is at
the origin in X and Y. It has two meshes: Face is the end that hits, Body is all the rest. The
game sees from the two which way an import turned the hammer (src/shared/Models/Hammer.luau).
"""
import math
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

OUT_DIR = os.path.join(SA.ROOT, "Shops")
NAME = "Hammer_Farm"
AXIS = 2.12  # height of the middle of the head

B.PAINTS.update({
    "hickory": ("planks", dict(c0=(182, 122, 66), c1=(226, 170, 104), w=9.0, mode="v", gap=(150, 98, 54), grain=1.3)),
    "leather_wrap": ("solid", dict(c0=(158, 44, 34), c1=(196, 66, 48), scale=2.5)),
    "leather_edge": ("solid", dict(c0=(92, 52, 32), c1=(122, 72, 44), scale=2.5)),
    "iron": ("solid", dict(c0=(74, 80, 94), c1=(120, 128, 144), scale=1.6)),
    "steel": ("solid", dict(c0=(150, 160, 176), c1=(196, 205, 217), scale=1.6)),
    "gold_pin": ("solid", dict(c0=(214, 158, 52), c1=(255, 218, 118), scale=1.0)),
})
# Everything here is far smaller than a building: narrow worn edges and close shadows.
SMALL = dict(ao_dist=0.22, ao_amt=0.55, edge_amt=0.16, edge_r=0.018, top=0.08)
B.FINISH.update({key: SMALL for key in ("hickory", "iron", "steel", "gold_pin")})
B.FINISH.update({key: dict(SMALL, edge_amt=0.05) for key in ("leather_wrap", "leather_edge")})


def oval(rx, ry, z, n=14):
    return [(rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def octagon(r, y, cut=0.36):
    """A box section with cut corners across the head, at y."""
    k = r * (1 - cut)
    return [(x, y, AXIS + z) for x, z in ((r, k), (k, r), (-k, r), (-r, k), (-r, -k), (-k, -r), (k, -r), (r, -k))]


def body(k):
    # The handle: a knob at the end, a waist for the hand, a swell, thin at the neck.
    prof = [(0.13, 0.15, 0.0), (0.175, 0.205, 0.05), (0.18, 0.21, 0.14), (0.145, 0.17, 0.3), (0.14, 0.165, 0.62), (0.152, 0.18, 0.95),
            (0.15, 0.178, 1.25), (0.12, 0.15, 1.62), (0.115, 0.145, 1.95), (0.115, 0.145, 2.44)]
    k.loft([oval(*p) for p in prof], "hickory")
    # Leather where the hand goes, wound round in bands.
    for i in range(6):
        z = 0.3 + i * 0.115
        k.loft([oval(0.16, 0.185, z), oval(0.186, 0.212, z + 0.025), oval(0.186, 0.212, z + 0.085), oval(0.16, 0.185, z + 0.11)], "leather_wrap")
    for z in (0.255, 0.99):
        k.loft([oval(0.17, 0.195, z), oval(0.2, 0.226, z + 0.02), oval(0.2, 0.226, z + 0.055), oval(0.17, 0.195, z + 0.075)], "leather_edge")
    # The head: a square eye round the handle and a neck toward the face.
    k.box((0.44, 0.5, 0.5), (0, 0, AXIS), "iron", 0.07, 2)
    k.loft([octagon(0.2, 0.2), octagon(0.16, 0.36), octagon(0.16, 0.42), octagon(0.24, 0.52)], "iron")
    k.box((0.27, 0.33, 0.07), (0, 0, AXIS + 0.265), "leather_edge", 0.02)
    k.box((0.05, 0.25, 0.04), (0, 0, AXIS + 0.305), "steel", 0.0)  # the wedge
    for s in (-1, 1):  # a brass star of a pin on both cheeks
        M = Matrix.Translation((s * 0.22, 0, AXIS)) @ Matrix.Rotation(s * math.pi / 2, 4, "Y")
        k.lathe([(0.0, 0.0), (0.12, 0.0), (0.1, 0.04), (0.0, 0.055)], 12, "gold_pin", M=M)
    # The claw: two prongs that part, curve down and thin out.
    k.loft([octagon(0.2, -0.2), octagon(0.185, -0.36)], "iron")
    for s in (-1, 1):
        rings = []
        for i in range(8):
            t = i / 7
            y = -0.3 - 0.62 * math.sin(t * 1.25) / math.sin(1.25)
            z = AXIS + 0.06 - 0.5 * t ** 2.1
            w, h = 0.095 - 0.025 * t, 0.15 * (1 - t) ** 0.8 + 0.03
            x = s * (0.095 + 0.075 * t ** 0.8)
            lean = 0.55 * t
            rings.append([(x + a * w, y + b * h * math.sin(lean), z + b * h * math.cos(lean)) for a, b in ((1, 0.6), (0.6, 1), (-0.6, 1), (-1, 0.6), (-1, -0.6), (-0.6, -1), (0.6, -1), (1, -0.6))])
        k.loft(rings, "iron")


def face(k):
    k.loft([octagon(0.255, 0.5), octagon(0.285, 0.54), octagon(0.285, 0.72), octagon(0.255, 0.77), octagon(0.22, 0.785)], "steel")


def build():
    SA.clear_scene()
    b = B.Building(NAME)
    body(b.k("Body"))
    face(b.k("Face"))
    parts = [b.kits[n].to_object(n) for n in ("Body", "Face")]
    for o in parts:
        o.vertex_groups.new(name=o.name).add(range(len(o.data.vertices)), 1.0, "REPLACE")
    # One bake and one texture for both, then apart again.
    SA.select_only(parts[0])
    parts[1].select_set(True)
    bpy.ops.object.join()
    o = parts[0]
    B.bake_object(o, "hammer_farm", 512, [o])
    group = o.vertex_groups["Face"].index
    SA.select_only(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in o.data.vertices:
        v.select = any(g.group == group for g in v.groups)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    other = next(x for x in bpy.context.selected_objects if x != o)
    o.name = o.data.name = "Body"
    other.name = other.data.name = "Face"
    for x in (o, other):
        x.vertex_groups.clear()
    return SA.export_asset(NAME, [o, other], OUT_DIR)


def verify():
    SA.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, NAME + ".glb"))
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            pts = [o.matrix_world @ v.co for v in o.data.vertices]
            lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
            print(o.name, SA.tri_count(o), "tris", [round(v, 3) for v in lo], [round(v, 3) for v in hi])


def preview():
    SA.clear_scene()
    SA.setup_preview_scene((1500, 800), 48)
    path = os.path.join(OUT_DIR, NAME + ".glb")
    for x, yaw, tip in ((-2.5, math.radians(60), 0), (0.0, math.radians(-60), 0), (2.6, math.radians(115), math.radians(-90))):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        M = Matrix.Translation((x, 0, 0.3 if tip else 0)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tip, 4, "Y")
        if tip:
            M = M @ Matrix.Translation((0, 0, -1.2))
        for o in set(bpy.data.objects) - before:
            if o.parent is None:
                o.matrix_world = M @ o.matrix_world
    SA.render(os.path.join(SA.PREV, "hammer.png"), (0.2, -9.5, 4.0), (0.05, 0, 1.15), 48)


if __name__ == "__main__":
    if "--no-export" not in sys.argv:
        print("exported", build())
    verify()
    preview()
