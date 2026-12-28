"""Builds World 2's bulls: three packs of six for Roblox, and a picture of each bull and of all of them.

    python assets/blender/bull_w2/build.py                  # everything
    python assets/blender/bull_w2/build.py --pack BullMine  # one pack
    python assets/blender/bull_w2/build.py --cards /tmp/cards [Look ...]   # one big picture of each look, out of the finished packs

--draft bakes small and fast into /tmp/w1draft. The packs can be built side by side, one process each.
"""
import math
import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from bpy_extras.mesh_utils import mesh_linked_uv_islands  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
import bull_w2 as W2  # noqa: E402

BL = W2.BL
# Where the pictures are taken from: at the height of its back, a little from the side.
CARD = ((-13.4, -17.6, 9.2), (0, 0.2, 4.3), 34)


THIN = 2.0                                                             # pixels: a piece narrower than this has no colour of its own on the texture

_plain_model, _plain_bake = BL.WP.build_model, BL.WP.bake


def drop_hidden(o, ground):
    """Takes out the faces that nothing outside the part can see (the backs of cut stones, ends inside other shapes). They would
    take up room on the texture. Each face looks out from its middle and near its corners in many directions."""
    me = o.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    n = 64
    dirs = [Vector((math.cos(i * 2.39996) * math.sqrt(1 - z * z), math.sin(i * 2.39996) * math.sqrt(1 - z * z), z)) for i, z in ((i, 1 - (2 * i + 1) / n) for i in range(n))]

    def seen(p):
        nrm, mid = p.normal, p.center
        for at in [mid] + [mid.lerp(me.vertices[v].co, 0.8) for v in p.vertices]:
            at = at + nrm * 0.002
            for d in dirs:
                if d.dot(nrm) > 0.05 and (not ground or d.z > -0.2) and tree.ray_cast(at, d)[0] is None:
                    return True
        return False
    gone = [p.index for p in me.polygons if not seen(p)]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context="FACES")
    bm.to_mesh(me)
    bm.free()


def build_model(pack, name):
    parts, w = _plain_model(pack, name)
    for part, o in parts.items():
        drop_hidden(o, part in ("Pad", "Ring"))
    return parts, w


def mend_thin(objs):
    """Edges of plates and the like can be thinner than a pixel, and would show the colour of whatever is beside them on the
    texture. They get their colour from the middle of the biggest face with the same paint instead."""
    size = BL.WP.SIZE
    best, thin = {}, []                                                # (model, paint): (area, middle)
    for o in objs:
        me, model = o.data, o.name.split("__")[0]
        uv = me.uv_layers.active.data
        for island in mesh_linked_uv_islands(me):
            pts = [uv[i].uv for f in island for i in me.polygons[f].loop_indices]
            far = max(max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts)) * size
            area = 0.0
            for f in island:
                q = [uv[i].uv for i in me.polygons[f].loop_indices]
                a = abs(sum(q[i - 1].x * q[i].y - q[i].x * q[i - 1].y for i in range(len(q)))) / 2 * size * size
                area += a
                key = (model, me.materials[me.polygons[f].material_index].name)
                if a > best.get(key, (0,))[0]:
                    best[key] = (a, sum(q, Vector((0, 0))) / len(q))
            if area < THIN * max(far, THIN):
                thin.append((o, model, island))
    for o, model, island in thin:
        uv = o.data.uv_layers.active.data
        for f in island:
            p = o.data.polygons[f]
            at = best[(model, o.data.materials[p.material_index].name)][1]
            for i in p.loop_indices:
                uv[i].uv = at
    print("%d pieces too thin for the texture" % len(thin))
    return objs


def bake(objs, weights, out_name, unwrapped=None):
    """Glowing parts are plain neon in the game, so they need next to no room."""
    _plain_bake(objs, [w * 0.12 if o.name.split("__")[1].startswith(("Glow", "Eye")) else w for o, w in zip(objs, weights)], out_name, mend_thin)


BL.WP.build_model, BL.WP.bake = build_model, bake


def neon(o, colour):
    """Glow parts in the game are plain neon of the look's own colour, and eyes are red."""
    m = bpy.data.materials.new(o.name)
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((v / 255) ** 2.2 for v in colour) + (1,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = 1.5
    o.data.materials[0] = m


def shine():
    out = {}
    for name in W2.FILES:
        out.update(sys.modules["bull_w2." + name].SHINE)
    return out


def load_packs(packs):
    """The finished packs, coloured as in the game: {look: {part: object}}."""
    keep = dict(BL.PACKS)
    BL.PACKS.clear()
    BL.PACKS.update({p: keep[p] for p in packs})
    models = {m[len("W1_Bull_"):]: parts for m, parts in BL.load().items()}
    BL.PACKS.clear()
    BL.PACKS.update(keep)
    for look, parts in models.items():
        one, two = shine()[look]
        for part, o in parts.items():
            if part.startswith(("Glow", "Eye")):
                neon(o, (255, 40, 30) if part.startswith("Eye") else two if part.startswith("Glow2") else one)
    return models


def cards(folder, looks):
    os.makedirs(folder, exist_ok=True)
    BL.T.clear_scene()
    BL.SA.setup_preview_scene((1000, 780), 12)
    models = load_packs([p for p, names in W2.PACKS.items() if set(names) & set(looks)])
    for look in looks:
        for name, parts in models.items():
            for o in parts.values():
                o.hide_render = name != look
        BL.SA.render(os.path.join(folder, look + ".png"), *CARD)


def lineup():
    BL.T.clear_scene()
    BL.SA.setup_preview_scene((2400, 1300), 24)
    models = load_packs(W2.PACKS)
    for i, look in enumerate(W2.ORDER):                                # tier 19 front left, tier 36 back right
        for o in models[look].values():
            o.matrix_world = BL.Matrix.Translation(((i % 6 - 2.5) * 18, -14 + (i // 6) * 21, 0)) @ BL.Matrix.Rotation(math.radians(-32), 4, "Z")
    BL.SA.render(os.path.join("/tmp/w1draft" if BL.WP.DRAFT else BL.SA.PREV, "bull_lineup_w2.png"), (0, -122, 72), (0, 5, 0), 42)


def main():
    a = sys.argv
    W2.load()
    if "--cards" in a:
        at = a.index("--cards") + 1
        cards(a[at], [x for x in a[at + 1:] if x in W2.ORDER] or list(W2.ORDER))
        return
    if "--only-preview" not in a:
        for pack in [a[a.index("--pack") + 1]] if "--pack" in a else W2.PACKS:
            BL.WP.build_pack(pack)
            BL.WP.check(pack)
    if "--pack" not in a:
        lineup()


if __name__ == "__main__":
    main()
