"""Farmerville village buildings: soft storybook cottages, mills, barn, bridge and garden props.

Run (Blender 5.x as a Python module):
    /tmp/bvenv/bin/python assets/blender/buildings.py                       # textures, export, verify, previews
    /tmp/bvenv/bin/python assets/blender/buildings.py --only Building_Well --no-preview
Options: --no-textures, --no-export, --no-verify, --no-preview, --fast (small bakes, for iteration),
         --previews lineup,closeup

Conventions (Roblox import, see small_assets.py):
  1 Blender metre = 1 stud, origin at the bottom centre (ground contact z = 0), front/door faces -Y.
  glTF binary, Y-up, embedded textures, one material per mesh object, at most ~8 mesh objects.
  Every mesh object is painted by a procedural painterly shader (plaster, planks, tiles, thatch,
  fieldstone, brick...) with baked ambient occlusion and soft edge highlights; the result is baked
  into one texture per object (assets/textures/building_<asset>_<object>.png).
  Special parts:
    Building_Windmill  "Blades": the sails; object origin = hub centre, spin axis = Blender Y
                       (glTF/Roblox local Z, i.e. the model's front/back axis).
    Building_Watermill "Wheel": the water wheel; object origin = hub centre, axle = Blender X
                       (glTF/Roblox local X).
    Building_Greenhouse "Glass": glass panes (alpha texture).
    "Petals": alpha cut-out flower cards in window boxes / pots.
"""
import math
import os
import random
import subprocess
import sys

import bpy  # noqa: I001
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import small_assets as SA  # noqa: E402
from small_assets import MB, Nodes, clear_scene, emulate_roblox, link_obj, load_image, render, select_only, \
    setup_preview_scene, srgb, tex, tex_material, tri_count  # noqa: E402

ROOT = SA.ROOT
OUT_DIR = os.path.join(ROOT, "Buildings")
PREV = SA.PREV
FAST = "--fast" in sys.argv
UP = Vector((0, 0, 1))


def V(*a):
    return Vector(a if len(a) == 3 else a[0])


# ---------------------------------------------------------------------------
# Painterly procedural paint (baked)
# ---------------------------------------------------------------------------

class Paint(Nodes):
    def __init__(self, mat):
        super().__init__(mat)
        tn = self.new("ShaderNodeSeparateXYZ")
        self.link(self.geo.outputs["True Normal"], tn.inputs[0])
        self.tnx, self.tny, self.tnz = tn.outputs[0], tn.outputs[1], tn.outputs[2]
        sp = self.new("ShaderNodeSeparateXYZ")
        self.link(self.obj, sp.inputs[0])
        self.x, self.y = sp.outputs[0], sp.outputs[1]
        sel = self.math("GREATER_THAN", self.math("ABSOLUTE", self.tnx), self.math("ABSOLUTE", self.tny))
        # horizontal coordinate along a wall: x on walls facing +-Y, y on walls facing +-X
        self.u = self.lerp(sel, self.x, self.y)

    def lerp(self, t, a, b):
        return self.math("ADD", a, self.math("MULTIPLY", t, self.math("SUBTRACT", b, a)))

    def combine(self, a, b, c=0.0):
        n = self.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((a, b, c)):
            self._set(n.inputs[i], v)
        return n.outputs[0]

    def white(self, vec):
        n = self.new("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        self._set(n.inputs["Vector"], vec)
        return n.outputs["Value"]

    def vnoise(self, vec, scale, detail=2.0, rough=0.5):
        n = self.new("ShaderNodeTexNoise")
        self._set(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", rand=1.0):
        n = self.new("ShaderNodeTexVoronoi", feature=feature)
        self._set(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n

    def red(self, col):
        n = self.new("ShaderNodeSeparateColor")
        self.link(col, n.inputs[0])
        return n.outputs[0]

    def mul(self, col, k):
        return self.mix(1.0, col, (k, k, k, 1.0), blend="MULTIPLY")

    def lighten(self, col, k):
        return self.mix(k, col, (1.0, 0.98, 0.93, 1.0))

    def scaled(self, v, k):
        return self.math("MULTIPLY", v, k)

    def centred(self, v, amt, base=0.5):
        return self.math("ADD", base, self.math("MULTIPLY", self.math("SUBTRACT", v, 0.5), amt))

    def finish(self, col, ao_dist=1.2, ao_amt=0.6, edge_amt=0.3, top=0.1, edge_r=0.08):
        nz = self.nz
        up = self.maprange(nz, -1.0, 0.7)
        col = self.mix(up, self.mix(1.0, col, (0.74, 0.72, 0.84, 1.0), blend="MULTIPLY"), col)
        col = self.mix(self.math("MULTIPLY", self.maprange(nz, 0.6, 1.0), top), col, (1.0, 0.97, 0.88, 1.0))
        if not FAST and ao_amt > 0:
            ao = self.new("ShaderNodeAmbientOcclusion")
            ao.samples = 12
            ao.inputs["Distance"].default_value = ao_dist
            occ = self.math("SUBTRACT", 1.0, ao.outputs["AO"])
            col = self.mix(self.math("MULTIPLY", occ, ao_amt), col, srgb((120, 104, 150)), blend="MULTIPLY")
        if not FAST and edge_amt > 0:
            bev = self.new("ShaderNodeBevel")
            bev.samples = 8
            bev.inputs["Radius"].default_value = edge_r
            dot = self.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
            self.link(bev.outputs["Normal"], dot.inputs[0])
            self.link(self.geo.outputs["True Normal"], dot.inputs[1])
            e = self.maprange(self.math("SUBTRACT", 1.0, dot.outputs["Value"]), 0.004, 0.09)
            col = self.mix(self.math("MULTIPLY", e, edge_amt), col, (1.0, 0.97, 0.9, 1.0))
        self.output(col)


def k_plaster(N, c0, c1, dirt=0.35):
    b = N.brush(0.4)
    n = N.vnoise(N.obj, 0.35, 3.0)
    v = N.math("ADD", N.centred(b, 0.9, 0.55), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.7), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    g = N.maprange(N.z, 1.8, 0.0, 0.0, dirt)
    return N.mix(g, col, N.mul(srgb(c0), 0.78))


def k_planks(N, c0, c1, w=0.7, mode="v", gap=(70, 46, 34), grain=0.9):
    if mode == "v":
        a, bb = N.u, N.z
    elif mode == "h":
        a, bb = N.z, N.u
    elif mode == "y":      # boards running along X, stacked along Y (bridge deck)
        a, bb = N.y, N.x
    else:                  # boards running along Y (floor), stacked along X
        a, bb = N.x, N.y
    t = N.math("DIVIDE", a, w)
    board = N.math("FLOOR", t)
    r = N.white(N.combine(board, 3.7, 1.3))
    base = N.mix(r, srgb(c0), srgb(c1))
    gv = N.combine(N.math("MULTIPLY", a, 2.5), N.math("MULTIPLY", bb, 0.18), N.math("MULTIPLY", board, 3.1))
    g = N.vnoise(gv, 3.0, 4.0, 0.6)
    b = N.brush(0.5)
    v = N.math("ADD", N.centred(g, 1.6 * grain), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.6), clamp=True)
    col = N.mix(v, N.mul(base, 0.8), N.lighten(base, 0.18))
    f = N.math("FRACT", t)
    d = N.math("MULTIPLY", N.math("MINIMUM", f, N.math("SUBTRACT", 1.0, f)), w)
    gm = N.maprange(d, 0.07, 0.0, 0.0, 0.85)
    return N.mix(gm, col, srgb(gap))


def k_tiles(N, c0, c1, w=0.9, hz=0.55, coord="u", gapc=None, scallop=False):
    if coord == "polar":
        u = N.math("MULTIPLY", N.math("ARCTAN2", N.y, N.x),
                   N.math("SQRT", N.math("ADD", N.math("MULTIPLY", N.x, N.x), N.math("MULTIPLY", N.y, N.y))))
    elif coord == "x":
        u = N.x
    elif coord == "y":
        u = N.y
    else:
        u = N.u
    tz = N.math("DIVIDE", N.z, hz)
    row = N.math("FLOOR", tz)
    off = N.math("MULTIPLY", N.math("FLOORED_MODULO", row, 2.0), 0.5)
    tu = N.math("ADD", N.math("DIVIDE", u, w), off)
    idx = N.math("FLOOR", tu)
    r = N.white(N.combine(idx, row, 0.5))
    base = N.mix(r, srgb(c0), srgb(c1))
    b = N.brush(0.6)
    base = N.mix(N.centred(b, 0.7), N.mul(base, 0.85), N.lighten(base, 0.12))
    fz = N.math("FRACT", tz)
    base = N.mix(N.maprange(fz, 0.3, 1.0, 0.0, 0.35), base, N.mul(base, 0.7))
    base = N.mix(N.maprange(fz, 0.15, 0.0, 0.0, 0.35), base, N.lighten(base, 0.3))
    fu = N.math("FRACT", tu)
    dd = N.math("MULTIPLY", N.math("MINIMUM", fu, N.math("SUBTRACT", 1.0, fu)), w)
    if scallop:
        # rounded tile bottoms: distance from the arc at each tile's lower edge
        cu = N.math("SUBTRACT", fu, 0.5)
        arc = N.math("SUBTRACT", fz, N.math("MULTIPLY", N.math("MULTIPLY", cu, cu), 1.2))
        dd = N.math("MINIMUM", dd, N.math("MULTIPLY", N.math("ABSOLUTE", arc), hz * 1.2))
    gm = N.maprange(dd, 0.06, 0.0, 0.0, 0.8)
    return N.mix(gm, base, srgb(gapc) if gapc else N.mul(base, 0.45))


def k_thatch(N, c0, c1):
    n1 = N.vnoise(N.combine(N.math("MULTIPLY", N.u, 3.0), N.math("MULTIPLY", N.z, 0.22), 0.0), 3.0, 4.0, 0.6)
    n2 = N.vnoise(N.combine(N.math("MULTIPLY", N.u, 10.0), N.math("MULTIPLY", N.z, 0.5), 5.0), 3.0, 2.0)
    b = N.brush(0.5)
    v = N.math("ADD", N.math("MULTIPLY", n1, 0.55), N.math("MULTIPLY", n2, 0.45))
    v = N.math("ADD", N.centred(v, 2.2), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.5), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    fz = N.math("FRACT", N.math("DIVIDE", N.z, 1.25))
    band = N.maprange(fz, 0.0, 0.22, 0.4, 0.0)
    return N.mix(band, col, N.mul(srgb(c0), 0.75))


def k_stone(N, c0, c1, mortar=(222, 212, 196), scale=0.9, sz=1.7):
    vec = N.combine(N.x, N.y, N.math("MULTIPLY", N.z, sz))
    f1 = N.voronoi(vec, scale, "F1", 0.85)
    de = N.voronoi(vec, scale, "DISTANCE_TO_EDGE", 0.85)
    r = N.red(f1.outputs["Color"])
    col = N.mix(r, srgb(c0), srgb(c1))
    b = N.brush(0.7)
    col = N.mix(N.centred(b, 0.8), N.mul(col, 0.85), N.lighten(col, 0.12))
    col = N.mix(N.maprange(f1.outputs["Distance"], 0.15, 0.75, 0.0, 0.3), col, N.mul(col, 0.7))
    m = N.maprange(de.outputs["Distance"], 0.045, 0.015)
    return N.mix(m, col, srgb(mortar))


def k_brick(N, c0, c1, mortar=(226, 214, 196)):
    br = N.new("ShaderNodeTexBrick", offset=0.5)
    N.link(N.combine(N.u, N.z, 0.0), br.inputs["Vector"])
    br.inputs["Color1"].default_value = srgb(c0)
    br.inputs["Color2"].default_value = srgb(c1)
    br.inputs["Mortar"].default_value = srgb(mortar)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.045
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Brick Width"].default_value = 0.95
    br.inputs["Row Height"].default_value = 0.38
    col = br.outputs["Color"]
    b = N.brush(0.8)
    return N.mix(N.centred(b, 0.7), N.mul(col, 0.88), N.lighten(col, 0.1))


def k_solid(N, c0, c1, scale=0.6):
    b = N.brush(scale)
    n = N.vnoise(N.obj, 0.8, 2.0)
    v = N.math("ADD", N.centred(b, 1.0), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.6), clamp=True)
    return N.mix(v, srgb(c0), srgb(c1))


def k_hay(N, c0, c1):
    n1 = N.vnoise(N.combine(N.math("MULTIPLY", N.x, 4.0), N.math("MULTIPLY", N.y, 1.0), N.math("MULTIPLY", N.z, 4.0)), 2.0, 4.0, 0.7)
    n2 = N.vnoise(N.combine(N.math("MULTIPLY", N.x, 1.0), N.math("MULTIPLY", N.y, 5.0), N.math("MULTIPLY", N.z, 5.0)), 2.5, 4.0, 0.7)
    v = N.centred(N.math("MULTIPLY", N.math("ADD", n1, n2), 0.5), 2.6)
    col = N.mix(N.math("ADD", v, 0.0, clamp=True), srgb(c0), srgb(c1))
    b = N.brush(1.0)
    return N.mix(N.centred(b, 0.8), N.mul(col, 0.85), N.lighten(col, 0.15))


def k_water(N, c0, c1):
    n = N.vnoise(N.combine(N.x, N.math("MULTIPLY", N.y, 3.0), 0.0), 1.5, 3.0)
    col = N.mix(N.centred(n, 1.8), srgb(c0), srgb(c1))
    s = N.math("SINE", N.math("MULTIPLY", N.math("ADD", N.x, N.math("MULTIPLY", n, 2.0)), 4.0))
    return N.mix(N.maprange(s, 0.8, 1.0, 0.0, 0.5), col, (1, 1, 1, 1))


def k_pane(N, c0, c1):
    d = N.math("ADD", N.u, N.math("MULTIPLY", N.z, 0.8))
    s = N.math("SINE", N.math("MULTIPLY", d, 2.4))
    n = N.vnoise(N.obj, 0.9, 2.0)
    col = N.mix(N.maprange(N.math("ADD", N.math("FRACT", N.math("DIVIDE", N.z, 2.5)), N.math("MULTIPLY", n, 0.4)), 0.1, 1.2), srgb(c0), srgb(c1))
    return N.mix(N.maprange(s, 0.82, 0.97, 0.0, 0.55), col, srgb((240, 250, 255)))


KINDS = {"plaster": k_plaster, "planks": k_planks, "tiles": k_tiles, "thatch": k_thatch, "stone": k_stone,
         "brick": k_brick, "solid": k_solid, "hay": k_hay, "water": k_water, "pane": k_pane}

PAINTS = {
    "plaster_cream": ("plaster", dict(c0=(228, 208, 172), c1=(252, 241, 214))),
    "plaster_peach": ("plaster", dict(c0=(232, 190, 150), c1=(252, 222, 186))),
    "plaster_white": ("plaster", dict(c0=(222, 216, 200), c1=(252, 248, 236))),
    "plaster_butter": ("plaster", dict(c0=(236, 208, 140), c1=(252, 232, 176))),
    "timber": ("planks", dict(c0=(104, 70, 48), c1=(134, 92, 62), w=7.0, mode="h", gap=(74, 50, 36), grain=1.2)),
    "timber_v": ("planks", dict(c0=(104, 70, 48), c1=(134, 92, 62), w=7.0, mode="v", gap=(74, 50, 36), grain=1.2)),
    "oak": ("planks", dict(c0=(156, 112, 72), c1=(196, 150, 100), w=0.9, mode="h", gap=(100, 70, 48))),
    "oak_v": ("planks", dict(c0=(156, 112, 72), c1=(196, 150, 100), w=0.8, mode="v", gap=(100, 70, 48))),
    "deck": ("planks", dict(c0=(150, 108, 70), c1=(194, 148, 96), w=0.95, mode="y", gap=(96, 66, 46))),
    "planks_red": ("planks", dict(c0=(166, 74, 58), c1=(196, 98, 74), w=0.85, mode="v", gap=(110, 50, 42))),
    "planks_sage": ("planks", dict(c0=(118, 156, 124), c1=(146, 184, 146), w=0.7, mode="v", gap=(80, 106, 84))),
    "door_green": ("planks", dict(c0=(66, 122, 92), c1=(88, 148, 110), w=0.55, mode="v", gap=(40, 76, 56))),
    "door_blue": ("planks", dict(c0=(70, 108, 156), c1=(92, 132, 180), w=0.55, mode="v", gap=(44, 68, 104))),
    "door_red": ("planks", dict(c0=(176, 66, 56), c1=(204, 90, 72), w=0.55, mode="v", gap=(110, 40, 36))),
    "door_oak": ("planks", dict(c0=(140, 96, 60), c1=(176, 128, 82), w=0.55, mode="v", gap=(86, 58, 40))),
    "shutter_blue": ("planks", dict(c0=(98, 140, 182), c1=(122, 164, 200), w=0.42, mode="v", gap=(62, 92, 128))),
    "shutter_green": ("planks", dict(c0=(92, 150, 110), c1=(118, 174, 130), w=0.42, mode="v", gap=(56, 100, 70))),
    "shutter_yellow": ("planks", dict(c0=(222, 176, 82), c1=(240, 200, 110), w=0.42, mode="v", gap=(150, 110, 50))),
    "trim_cream": ("solid", dict(c0=(232, 222, 198), c1=(252, 248, 236))),
    "trim_white": ("solid", dict(c0=(226, 228, 222), c1=(252, 252, 248))),
    "thatch": ("thatch", dict(c0=(176, 128, 62), c1=(236, 198, 118))),
    "thatch_dark": ("thatch", dict(c0=(140, 98, 48), c1=(196, 150, 82))),
    "tile_terra": ("tiles", dict(c0=(184, 84, 58), c1=(222, 124, 82), w=0.85, hz=0.6, scallop=True)),
    "tile_slate": ("tiles", dict(c0=(92, 108, 136), c1=(128, 146, 176), w=0.9, hz=0.55)),
    "shingle": ("tiles", dict(c0=(128, 96, 76), c1=(168, 128, 96), w=0.7, hz=0.5, scallop=True)),
    "shingle_teal": ("tiles", dict(c0=(84, 130, 130), c1=(112, 162, 158), w=0.7, hz=0.5, scallop=True)),
    "cap_slate": ("tiles", dict(c0=(92, 108, 136), c1=(130, 148, 178), w=0.8, hz=0.6, coord="polar", scallop=True)),
    "stone": ("stone", dict(c0=(150, 144, 156), c1=(204, 196, 196))),
    "stone_warm": ("stone", dict(c0=(176, 156, 130), c1=(222, 204, 172), mortar=(232, 220, 200))),
    "flagstone": ("stone", dict(c0=(160, 152, 160), c1=(206, 198, 196), scale=0.6, sz=0.4)),
    "roof_sage": ("solid", dict(c0=(110, 150, 140), c1=(140, 178, 166))),
    "roof_rose": ("solid", dict(c0=(200, 110, 96), c1=(226, 140, 120))),
    "waterfall": ("water", dict(c0=(130, 196, 226), c1=(214, 242, 252))),
    "brick": ("brick", dict(c0=(176, 88, 66), c1=(208, 122, 90))),
    "terracotta": ("solid", dict(c0=(190, 100, 66), c1=(224, 140, 96))),
    "metal": ("solid", dict(c0=(52, 54, 62), c1=(92, 94, 104))),
    "brass": ("solid", dict(c0=(180, 130, 56), c1=(236, 196, 110))),
    "rope": ("planks", dict(c0=(196, 164, 112), c1=(222, 196, 146), w=0.16, mode="h", gap=(150, 120, 80), grain=0.4)),
    "hay": ("hay", dict(c0=(224, 184, 92), c1=(254, 230, 150))),
    "water": ("water", dict(c0=(60, 120, 170), c1=(110, 180, 210))),
    "pane": ("pane", dict(c0=(66, 104, 144), c1=(150, 196, 220))),
    "cloth": ("solid", dict(c0=(228, 218, 196), c1=(252, 248, 236), scale=0.4)),
    "burlap": ("solid", dict(c0=(196, 170, 124), c1=(226, 206, 160), scale=1.2)),
    "hive_cream": ("planks", dict(c0=(236, 222, 190), c1=(250, 240, 214), w=0.35, mode="h", gap=(190, 172, 140), grain=0.5)),
    "hive_yellow": ("planks", dict(c0=(238, 200, 110), c1=(250, 222, 144), w=0.35, mode="h", gap=(190, 150, 70), grain=0.5)),
    "hive_blue": ("planks", dict(c0=(140, 178, 196), c1=(170, 204, 216), w=0.35, mode="h", gap=(96, 130, 150), grain=0.5)),
    "dark": ("solid", dict(c0=(40, 30, 28), c1=(66, 50, 44))),
    "soil": ("solid", dict(c0=(104, 72, 50), c1=(136, 98, 66), scale=1.5)),
    "leafy": ("solid", dict(c0=(84, 146, 62), c1=(138, 196, 86), scale=1.2)),
}

FINISH = {"pane": dict(ao_amt=0.25, edge_amt=0.0), "water": dict(ao_amt=0.3, edge_amt=0.0),
          "dark": dict(edge_amt=0.0), "hay": dict(edge_amt=0.15)}


def paint_material(key):
    m = bpy.data.materials.get("paint_" + key)
    if m:
        return m
    m = bpy.data.materials.new("paint_" + key)
    N = Paint(m)
    kind, params = PAINTS[key]
    col = KINDS[kind](N, **params)
    N.finish(col, **FINISH.get(key, {}))
    return m


# ---------------------------------------------------------------------------
# Geometry kit: bevelled primitives into one bmesh per mesh object
# ---------------------------------------------------------------------------

def frame_matrix(o, r, n, u):
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = r[i], n[i], u[i], o[i]
    return m


class Kit:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.keys = []

    def mi(self, key):
        if key not in self.keys:
            self.keys.append(key)
        return self.keys.index(key)

    def _fin(self, verts, key, bevel=0.0, seg=1, flt=None, profile=0.5):
        vs = set(verts)
        faces = {f for v in vs for f in v.link_faces}
        idx = self.mi(key)
        for f in faces:
            f.material_index = idx
        if bevel > 0:
            edges = {e for f in faces for e in f.edges}
            if flt:
                edges = {e for e in edges if flt(e)}
            res = bmesh.ops.bevel(self.bm, geom=list(edges), offset=bevel, offset_type="OFFSET", segments=seg,
                                  profile=profile, affect="EDGES", clamp_overlap=True)
            for f in res["faces"]:
                f.material_index = idx

    def box(self, size, at=(0, 0, 0), key="oak", bevel=0.06, seg=1, rz=0.0, M=None):
        m = (M if M is not None else Matrix.Identity(4)) @ Matrix.Translation(at) @ Matrix.Rotation(rz, 4, "Z") \
            @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._fin(res["verts"], key, bevel, seg)

    def beam(self, p0, p1, w, t, nrm, key="timber", bevel=0.05, seg=1, ext=0.0):
        """Box from p0 to p1 (extended by ext at both ends), width w, thickness t along nrm."""
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0)
        L = d.length + 2 * ext
        d.normalize()
        n = Vector(nrm)
        n = (n - d * n.dot(d)).normalized()
        b = n.cross(d)
        c = (p0 + p1) / 2
        m = frame_matrix(c, d, b, n) @ Matrix.Diagonal((L, w, t, 1))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._fin(res["verts"], key, bevel, seg)

    def prism(self, prof, d0, d1, key, axis="X", bevel=0.0, seg=1, M=None, flt=None):
        def P(a, b, d):
            return (d, a, b) if axis == "X" else (a, d, b)
        v0 = [self.bm.verts.new(P(a, b, d0)) for a, b in prof]
        v1 = [self.bm.verts.new(P(a, b, d1)) for a, b in prof]
        n = len(prof)
        self.bm.faces.new(v0)
        self.bm.faces.new(list(reversed(v1)))
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
        if M is not None:
            bmesh.ops.transform(self.bm, matrix=M, verts=v0 + v1)
        self._fin(v0 + v1, key, bevel, seg, flt)

    def loft(self, rings, key, caps=True, closed=True, bevel=0.0):
        vr = [[self.bm.verts.new(Vector(p)) for p in ring] for ring in rings]
        n = len(vr[0])
        for i in range(len(vr) - 1):
            for k in range(n if closed else n - 1):
                k2 = (k + 1) % n
                self.bm.faces.new((vr[i][k], vr[i][k2], vr[i + 1][k2], vr[i + 1][k]))
        if caps:
            self.bm.faces.new(vr[0])
            self.bm.faces.new(list(reversed(vr[-1])))
        allv = [v for r in vr for v in r]
        self._fin(allv, key, bevel)
        return allv

    def lathe(self, prof, sides, key, at=(0, 0, 0), closed=False, rot=0.0, M=None, caps=True, smooth_sides=True,
              bevel=0.0):
        """Revolve [(r, z)] around Z. closed=True joins the last profile point to the first."""
        cx, cy, cz = at
        rings = []
        for r, z in prof:
            if r < 1e-5:
                rings.append([self.bm.verts.new((cx, cy, cz + z))])
            else:
                rings.append([self.bm.verts.new((cx + r * math.cos(rot + 2 * math.pi * k / sides),
                                                 cy + r * math.sin(rot + 2 * math.pi * k / sides), cz + z))
                              for k in range(sides)])
        pairs = list(range(len(rings) - 1)) + ([len(rings) - 1] if closed else [])
        for i in pairs:
            a, b = rings[i], rings[(i + 1) % len(rings)]
            if len(a) == 1 and len(b) == 1:
                continue
            for k in range(sides):
                k2 = (k + 1) % sides
                if len(a) == 1:
                    self.bm.faces.new((a[0], b[k], b[k2]))
                elif len(b) == 1:
                    self.bm.faces.new((a[k], a[k2], b[0]))
                else:
                    self.bm.faces.new((a[k], a[k2], b[k2], b[k]))
        if caps and not closed:
            if len(rings[0]) > 1:
                self.bm.faces.new(list(reversed(rings[0])))
            if len(rings[-1]) > 1:
                self.bm.faces.new(rings[-1])
        allv = [v for r in rings for v in r]
        if M is not None:
            bmesh.ops.transform(self.bm, matrix=M, verts=allv)
        self._fin(allv, key, bevel)
        return allv

    def cyl(self, r, h, at, key, sides=10, axis="Z", r2=None, bevel=0.0):
        """Cylinder (or frustum) of height h starting at `at` along +axis."""
        M = Matrix.Translation(at)
        if axis == "X":
            M = M @ Matrix.Rotation(math.pi / 2, 4, "Y")
        elif axis == "Y":
            M = M @ Matrix.Rotation(-math.pi / 2, 4, "X")
        self.lathe([(r, 0), (r2 if r2 is not None else r, h)], sides, key, M=M, bevel=bevel)

    def tube(self, pts, radius, key, sides=6, caps=True, square=False, closed=False):
        pts = [Vector(p) for p in pts]
        n = len(pts)
        rads = radius if isinstance(radius, (list, tuple)) else [radius] * n
        rings = []
        prev_a = None
        for i, p in enumerate(pts):
            if closed:
                d = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
            else:
                d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            if prev_a is None:
                a = d.orthogonal().normalized()
                if abs(d.z) < 0.9:
                    a = d.cross(UP).cross(d).normalized()  # keep square tubes upright
            else:
                a = (prev_a - d * prev_a.dot(d)).normalized()
            prev_a = a
            b = d.cross(a)
            ring = []
            for k in range(sides):
                ang = 2 * math.pi * k / sides + (math.pi / 4 if square else 0)
                ring.append(self.bm.verts.new(p + (a * math.cos(ang) + b * math.sin(ang)) * rads[i]))
            rings.append(ring)
        idx = self.mi(key)
        segs = n if closed else n - 1
        for i in range(segs):
            r0, r1 = rings[i], rings[(i + 1) % n]
            for k in range(sides):
                k2 = (k + 1) % sides
                f = self.bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
                f.material_index = idx
        if caps and not closed:
            for f in (self.bm.faces.new(list(reversed(rings[0]))), self.bm.faces.new(rings[-1])):
                f.material_index = idx

    def to_object(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(38))
        o = bpy.data.objects.new(name, me)
        link_obj(o)
        for k in self.keys:
            me.materials.append(paint_material(k))
        return o


class F:
    """Wall frame: origin on the wall surface, r = along the wall (viewer's right), n = outward, u = up."""

    def __init__(self, o, r, n, u=(0, 0, 1)):
        self.o, self.r, self.n, self.u = Vector(o), Vector(r).normalized(), Vector(n).normalized(), Vector(u).normalized()

    def p(self, r, o, u):
        return self.o + self.r * r + self.n * o + self.u * u

    def M(self, r=0.0, o=0.0, u=0.0):
        return frame_matrix(self.p(r, o, u), self.r, self.n, self.u)


def wall_frames(W, D, z0=0.0, cx=0.0, cy=0.0):
    """Frames for the 4 walls of a W x D box: front (-Y), back (+Y), left (-X), right (+X)."""
    return {
        "front": F((cx, cy - D / 2, z0), (1, 0, 0), (0, -1, 0)),
        "back": F((cx, cy + D / 2, z0), (-1, 0, 0), (0, 1, 0)),
        "left": F((cx - W / 2, cy, z0), (0, -1, 0), (-1, 0, 0)),
        "right": F((cx + W / 2, cy, z0), (0, 1, 0), (1, 0, 0)),
    }


class Building:
    def __init__(self, name, seed=1):
        self.name = name
        self.kits = {}
        self.mb = None
        self.rng = random.Random(seed)
        self.pivots = {}          # object name -> world pivot (before centring)
        self.tex_size = {}
        self.glass = None

    def k(self, name):
        if name not in self.kits:
            self.kits[name] = Kit(name)
        return self.kits[name]

    @property
    def petals(self):
        if self.mb is None:
            self.mb = MB()
        return self.mb


# ---------------------------------------------------------------------------
# Building parts
# ---------------------------------------------------------------------------

def flower_cards(b, f, rc, oc, ub, length, height=1.0, strip=0, rng=None):
    """Two parallel double-sided flower strip cards (local to frame f) for window boxes."""
    rng = rng or b.rng
    mb = b.petals
    ulen = min(1.0, length / (4.0 * height))
    for k, (do, dh, sh) in enumerate(((-0.14, 0.0, 0.0), (0.14, -0.12, 0.25))):
        u0 = rng.uniform(0, 1 - ulen)
        v1 = 1 - strip / 4.0
        v0 = v1 - 0.25
        h = height * (1 + rng.uniform(-0.08, 0.08)) + dh
        p0 = f.p(rc - length / 2, oc + do, ub - 0.15)
        p1 = f.p(rc + length / 2, oc + do, ub - 0.15)
        p2 = f.p(rc + length / 2, oc + do + 0.12, ub - 0.15 + h)
        p3 = f.p(rc - length / 2, oc + do + 0.12, ub - 0.15 + h)
        mb.dface([p0, p1, p2, p3], [(u0, v0), (u0 + ulen, v0), (u0 + ulen, v1), (u0, v1)])


def bush_cards(b, centre, width, height, strip=None, n=2, rot=0.0):
    """Crossed upright flower-strip cards (a small leafy plant)."""
    mb = b.petals
    rng = b.rng
    strip = rng.randrange(4) if strip is None else strip
    c = Vector(centre)
    ulen = min(1.0, width / (4.0 * height))
    for i in range(n):
        a = rot + math.pi * i / n
        d = Vector((math.cos(a), math.sin(a), 0)) * width / 2
        u0 = rng.uniform(0, 1 - ulen)
        v1 = 1 - strip / 4.0
        v0 = v1 - 0.25
        mb.dface([c - d, c + d, c + d + Vector((0, 0, height)), c - d + Vector((0, 0, height))],
                 [(u0, v0), (u0 + ulen, v0), (u0 + ulen, v1), (u0, v1)])


def window(b, f, rc, uc, w, h, trim="trim_cream", shutters=None, box=None, cross=True, kit_wood="Wood",
           strip=None, sill=True, arch=False):
    """Window on the wall plane of frame f, centred at (rc, uc)."""
    kw = b.k(kit_wood)
    kp = b.k("Panes")
    fw = 0.28
    if arch:
        prof = [(-w / 2, -h / 2), (w / 2, -h / 2)]
        hr = h - w / 2
        for i in range(9):
            a = math.pi * i / 8
            prof.append((math.cos(a) * w / 2, -h / 2 + hr + math.sin(a) * w / 2))
        kp.prism([(x + rc, z + uc) for x, z in prof], -0.04, 0.06, "pane", axis="Y", M=f.M())
        pts = [f.p(rc - w / 2 - fw / 2, 0.12, uc - h / 2)] + \
              [f.p(rc + math.cos(math.pi - math.pi * i / 10) * (w / 2 + fw / 2), 0.12,
                   uc - h / 2 + hr + math.sin(math.pi - math.pi * i / 10) * (w / 2 + fw / 2)) for i in range(11)] + \
              [f.p(rc + w / 2 + fw / 2, 0.12, uc - h / 2)]
        kw.tube(pts, fw * 0.75, trim, sides=4, square=True)
    else:
        kp.box((w, 0.1, h), (rc, 0.01, uc), "pane", bevel=0.0, M=f.M())
        kw.box((w + 2 * fw, 0.26, fw), (rc, 0.12, uc + h / 2 + fw / 2), trim, 0.06, M=f.M())
        for s in (-1, 1):
            kw.box((fw, 0.26, h), (rc + s * (w / 2 + fw / 2), 0.12, uc), trim, 0.06, M=f.M())
    if cross:
        kw.box((0.13, 0.14, h - 0.05), (rc, 0.1, uc), trim, 0.03, M=f.M())
        kw.box((w - 0.05, 0.14, 0.13), (rc, 0.1, uc + (0.15 * h if not arch else -0.05)), trim, 0.03, M=f.M())
    if sill:
        kw.box((w + 0.9, 0.6, 0.26), (rc, 0.28, uc - h / 2 - 0.13), trim, 0.07, M=f.M())
    if shutters:
        sw = w / 2 + 0.05
        for s in (-1, 1):
            cx = rc + s * (w / 2 + fw + 0.08 + sw / 2)
            kw.box((sw, 0.14, h + 0.2), (cx, 0.08, uc), shutters, 0.05, M=f.M())
            kw.box((sw * 0.82, 0.08, 0.16), (cx, 0.17, uc + h * 0.3), shutters, 0.03, M=f.M())
            kw.box((sw * 0.82, 0.08, 0.16), (cx, 0.17, uc - h * 0.3), shutters, 0.03, M=f.M())
            kw.box((0.24, 0.08, 0.08), (rc + s * (w / 2 + fw + 0.02), 0.2, uc + h * 0.3), "metal", 0.0, M=f.M())
    if box:
        bw = w + 0.5
        kw.box((bw, 0.75, 0.6), (rc, 0.45, uc - h / 2 - 0.62), box, 0.07, M=f.M())
        kw.box((bw + 0.12, 0.85, 0.1), (rc, 0.47, uc - h / 2 - 0.3), box, 0.03, M=f.M())
        flower_cards(b, f, rc, 0.45, uc - h / 2 - 0.3, bw - 0.1, 1.25,
                     strip if strip is not None else b.rng.randrange(4))


def door(b, f, rc, w, h, key="door_green", frame="trim_cream", arch=True, step="Stone", step_key="stone",
         z0=0.0, kit_wood="Wood", frame_w=0.32, step_h=0.35):
    kw = b.k(kit_wood)
    prof = [(-w / 2, 0.0), (w / 2, 0.0)]
    if arch:
        hr = h - w / 2
        for i in range(11):
            a = math.pi * i / 10
            prof.append((math.cos(a) * w / 2, hr + math.sin(a) * w / 2))
    else:
        prof += [(w / 2, h), (-w / 2, h)]
    kw.prism([(x + rc, z + z0) for x, z in prof], -0.05, 0.16, key, axis="Y", M=f.M(), bevel=0.04)
    # frame
    if arch:
        pts = [f.p(rc - w / 2 - frame_w / 2, 0.16, z0)]
        for i in range(13):
            a = math.pi - math.pi * i / 12
            pts.append(f.p(rc + math.cos(a) * (w / 2 + frame_w / 2), 0.16, z0 + hr + math.sin(a) * (w / 2 + frame_w / 2)))
        pts.append(f.p(rc + w / 2 + frame_w / 2, 0.16, z0))
        kw.tube(pts, frame_w * 0.78, frame, sides=4, square=True)
    else:
        kw.box((w + 2 * frame_w, 0.32, frame_w), (rc, 0.16, z0 + h + frame_w / 2), frame, 0.06, M=f.M())
        for s in (-1, 1):
            kw.box((frame_w, 0.32, h), (rc + s * (w / 2 + frame_w / 2), 0.16, z0 + h / 2), frame, 0.06, M=f.M())
    # strap hinges + ring handle
    for zz in (0.25, 0.7):
        kw.box((w * 0.55, 0.06, 0.14), (rc - w * 0.2, 0.2, z0 + h * zz), "metal", 0.02, M=f.M())
    kw.cyl(0.09, 0.12, f.p(rc + w * 0.32, 0.16, z0 + h * 0.45), "brass", sides=8, axis="Y")
    hp = f.p(rc + w * 0.32, 0.29, z0 + h * 0.45)
    kw.tube([hp + f.u * 0.05 + f.r * math.cos(a) * 0.14 + f.u * math.sin(a) * 0.14 - f.u * 0.12
             for a in [math.pi * i / 6 - math.pi for i in range(7)]], 0.035, "brass", sides=4)
    if step:
        b.k(step).box((w + 1.6, 1.3, step_h), (rc, 0.55, z0 + step_h / 2 - 0.02), step_key, 0.08, seg=2, M=f.M())


def roof_gable(b, kit, key, axis, hs, a0, a1, H, R, ov, rows, thick=0.32, cx=0.0, cy=0.0, ridge_key=None,
               barge="timber", tilt=4.0, sides=(-1, 1), ridge=True, kit_wood="Wood", barge_ends=(True, True)):
    """Gable roof of stepped tile rows. Ridge along `axis` from a0 to a1 (along-coordinates),
    walls half-span hs (across), wall top H, rise R, eave overhang ov."""
    k = b.k(kit)
    kw = b.k(kit_wood)

    def W(al, ac, z):
        return Vector((cx + al, cy + ac, z)) if axis == "X" else Vector((cx + ac, cy + al, z))

    def D(al, ac, z):
        return Vector((al, ac, z)) if axis == "X" else Vector((ac, al, z))

    along = D(1, 0, 0)
    L_al = a1 - a0
    mid = (a0 + a1) / 2
    td = math.radians(tilt)
    for s in sides:
        e = Vector((s * (hs + ov), H - R * ov / hs))        # (across, z) eave
        r = Vector((0.0, H + R))                              # ridge
        sv = (r - e)
        L = sv.length
        sv.normalize()
        nv = Vector((-sv.y, sv.x)) if sv.x > 0 else Vector((sv.y, -sv.x))
        if nv.y < 0:
            nv = -nv
        s2 = sv * math.cos(td) - nv * math.sin(td)
        n2 = nv * math.cos(td) + sv * math.sin(td)
        step = L / rows
        for i in range(rows):
            lr = step * 1.45 if i < rows - 1 else step * 1.1
            t0 = i * step
            c = e + sv * (t0 + lr / 2) + nv * (thick / 2 + 0.04)
            if i == rows - 1:
                c = e + sv * (L - lr / 2 + 0.05) + nv * (thick / 2 + 0.04)
            c3 = W(mid, c.x, c.y)
            m = frame_matrix(c3, along, D(0, s2.x, s2.y), D(0, n2.x, n2.y)) @ Matrix.Diagonal((L_al, lr, thick, 1))
            res = bmesh.ops.create_cube(k.bm, size=1.0, matrix=m)
            k._fin(res["verts"], key, min(0.08, thick * 0.3), 1)
        # barge boards
        if barge:
            for end, a in ((0, a0), (1, a1)):
                if not barge_ends[end]:
                    continue
                aa = a + (0.12 if end == 0 else -0.12)
                p0 = W(aa, e.x, e.y) - D(0, nv.x, nv.y) * 0.1
                p1 = W(aa, r.x, r.y) - D(0, nv.x, nv.y) * 0.1
                kw.beam(p0, p1, 0.22, 0.6, D(0, nv.x, nv.y), barge, 0.05)
                if s == sides[-1]:
                    # little finial post where the barge boards meet
                    kw.box(D(0.3, 0.42, 1.25) if axis == "X" else Vector((0.42, 0.3, 1.25)),
                           W(aa, 0, H + R + 0.15), barge, 0.06)
    if ridge:
        z = H + R + thick * 0.75
        kk = b.k(kit)
        kk.tube([W(a0 + 0.3, 0, z), W(a1 - 0.3, 0, z)], thick * 1.25, ridge_key or key, sides=8)


def chimney(b, kit, x, y, z0, z1, w=2.0, d=1.8, key="stone", pots=2, cap_key=None):
    k = b.k(kit)
    k.box((w, d, z1 - z0), (x, y, (z0 + z1) / 2), key, 0.12, seg=2)
    k.box((w + 0.45, d + 0.45, 0.4), (x, y, z1 + 0.15), cap_key or key, 0.1, seg=2)
    k.box((w + 0.2, d + 0.2, 0.3), (x, y, z1 - 1.1), cap_key or key, 0.08)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * w * 0.45
        k.lathe([(0.34, 0), (0.3, 0.55), (0.36, 0.7), (0.36, 0.85), (0.26, 0.85), (0.26, 0.5)], 10, "terracotta",
                at=(px, y, z1 + 0.3), caps=True)


def plinth(b, W, D, h=0.9, key="stone", cx=0.0, cy=0.0):
    b.k("Stone").box((W, D, h), (cx, cy, h / 2 - 0.05), key, 0.18, seg=2)


def corner_quoins(b, W, D, z0, z1, key="stone_warm", size=0.55):
    k = b.k("Stone")
    n = int((z1 - z0) / 0.75)
    hh = (z1 - z0) / n
    for sx in (-1, 1):
        for sy in (-1, 1):
            for i in range(n):
                long_x = (i % 2 == 0)
                lx = 1.4 if long_x else 0.75
                ly = 0.75 if long_x else 1.4
                k.box((lx, ly, hh - 0.08), (sx * (W / 2 - lx / 2 + 0.12), sy * (D / 2 - ly / 2 + 0.12), z0 + hh * (i + 0.5)),
                      key, 0.07)


def body_gable(b, kit, key, W, D, H, R, axis="X", cx=0.0, cy=0.0, z0=0.0, bevel=0.14):
    """Closed house body with gable ends (ridge along axis)."""
    hs = D / 2 if axis == "X" else W / 2
    al = W / 2 if axis == "X" else D / 2
    prof = [(-hs, z0), (hs, z0), (hs, H), (0, H + R), (-hs, H)]
    c_ac = cy if axis == "X" else cx
    c_al = cx if axis == "X" else cy
    b.k(kit).prism([(a + c_ac, z) for a, z in prof], c_al - al, c_al + al, key, axis=axis, bevel=bevel, seg=2)


# ---------------------------------------------------------------------------
# Cottages
# ---------------------------------------------------------------------------

def build_cottage_a(b):
    """Thatched cottage: cream plaster, fieldstone footing, thick rounded thatch, stone chimney."""
    W, D, H, R = 15.5, 10.5, 7.0, 5.0
    plinth(b, W + 0.7, D + 0.7, 0.9)
    body_gable(b, "Walls", "plaster_cream", W, D, H, R)
    # corner posts (soft timber) for a cosy cottage frame
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.k("Wood").box((0.55, 0.55, H - 0.8), (sx * (W / 2 - 0.15), sy * (D / 2 - 0.15), 0.8 + (H - 0.8) / 2),
                            "timber_v", 0.1)
    for sy in (-1, 1):
        b.k("Wood").box((W + 0.3, 0.5, 0.5), (0, sy * (D / 2 - 0.1), H - 0.2), "timber", 0.1)
    # thatch: lofted thick rounded roof with soft hipped ends
    T, ov = 1.15, 1.3
    hs = D / 2

    def ring(scale_y, scale_z, dz):
        outer, inner = [], []
        n = 12
        for i in range(n + 1):
            y = -(hs + ov) + 2 * (hs + ov) * i / n
            sa = math.sqrt(y * y + 1.4 ** 2) - 1.4
            z = H + R * (1 - sa / hs) + T * 0.85
            outer.append((y, z))
        # rounded eave lips
        pts = []
        for (y, z) in outer:
            pts.append((y * scale_y, (z - H) * scale_z + H + dz))
        lip = [(hs + ov + 0.25, None)]
        zi_e = H - R * ov / hs - 0.1
        ring_pts = pts + [((hs + ov + 0.2) * scale_y, (zi_e + T * 0.4 - H) * scale_z + H + dz),
                          ((hs + ov - 0.15) * scale_y, (zi_e - H) * scale_z + H + dz)]
        for i in range(n, -1, -1):
            y = -(hs + ov) + 2 * (hs + ov) * i / n
            if abs(y) > hs + ov - 0.2:
                continue
            z = H + R * (1 - abs(y) / hs) - 0.15
            if abs(y) < 0.01:
                z = H + R - 0.1
            ring_pts.append((y * scale_y, (z - H) * scale_z + H + dz))
        ring_pts += [(-(hs + ov - 0.15) * scale_y, (zi_e - H) * scale_z + H + dz),
                     (-(hs + ov + 0.2) * scale_y, (zi_e + T * 0.4 - H) * scale_z + H + dz)]
        return ring_pts

    xs = [(-(W / 2 + 1.75), 0.8, 0.7, -0.6), (-(W / 2 + 1.5), 0.92, 0.88, -0.25), (-(W / 2 + 1.0), 0.98, 0.97, -0.05),
          (-W / 4, 1.0, 1.02, 0.08), (W / 4, 1.0, 1.02, 0.08), ((W / 2 + 1.0), 0.98, 0.97, -0.05),
          ((W / 2 + 1.5), 0.92, 0.88, -0.25), ((W / 2 + 1.75), 0.8, 0.7, -0.6)]
    rings = []
    for x, sy, sz, dz in xs:
        rings.append([(x, y, z) for y, z in ring(sy, sz, dz)])
    b.k("Roof").loft(rings, "thatch")
    # ridge saddle with a pointed (diamond) pattern along its lower edge, the classic thatch ridge
    def z_o(y):
        sa = math.sqrt(y * y + 1.4 ** 2) - 1.4
        return (H + R * (1 - sa / hs) + T * 0.85 - H) * 1.02 + H + 0.08

    prof_o = [(y, z_o(y) + 0.32) for y in [-2.0 + 4.0 * i / 10 for i in range(11)]]
    prof_i = [(y, z_o(y) - 0.35) for y, _ in reversed(prof_o)]
    prof = prof_o + prof_i
    xr = W / 2 + 0.75
    rings = []
    for x, sc, dz in ((-xr - 0.45, 0.8, -0.55), (-xr, 1.0, -0.08), (xr, 1.0, -0.08), (xr + 0.45, 0.8, -0.55)):
        rings.append([(x, y * sc, z + dz) for y, z in prof])
    b.k("Roof").loft(rings, "thatch_dark")
    b.k("Roof").tube([(-xr - 0.2, 0, z_o(0) + 0.15), (-xr + 0.6, 0, z_o(0) + 0.42), (xr - 0.6, 0, z_o(0) + 0.42),
                      (xr + 0.2, 0, z_o(0) + 0.15)], 0.42, "thatch", sides=8)
    for sy in (-1, 1):
        ye = sy * 2.25
        dzdy = (z_o(ye + 0.01) - z_o(ye - 0.01)) / 0.02
        es = Vector((0, sy, dzdy * sy)).normalized()   # down-slope
        n = Vector((0, -es.z * 1, es.y)).normalized() if True else None
        if n.z < 0:
            n = -n
        ex = Vector((1, 0, 0))
        d1, d2 = (ex + es).normalized(), (ex - es).normalized()
        nd = int((2 * xr - 0.6) / 0.8)
        for i in range(nd):
            x = -xr + 0.3 + (2 * xr - 0.6) * (i + 0.5) / nd
            c = Vector((x, ye, z_o(ye) + 0.04))
            m = frame_matrix(c, d1, d2, n) @ Matrix.Diagonal((0.62, 0.62, 0.28, 1))
            res = bmesh.ops.create_cube(b.k("Roof").bm, size=1.0, matrix=m)
            b.k("Roof")._fin(res["verts"], "thatch_dark", 0.06)
    # stone chimney rising through the ridge
    chimney(b, "Stone", W / 2 - 2.0, 0.9, H - 0.5, H + R + T + 2.6, 2.0, 1.8, "stone", pots=2)
    fr = wall_frames(W, D)
    f = fr["front"]
    door(b, f, -0.8, 2.6, 5.0, "door_green", "oak")
    # little thatched porch hood over the door
    b.k("Wood").box((0.25, 1.4, 0.25), (-0.8 - 1.9, -D / 2 - 0.65, 5.45), "oak", 0.05)
    b.k("Wood").box((0.25, 1.4, 0.25), (-0.8 + 1.9, -D / 2 - 0.65, 5.45), "oak", 0.05)
    roof_gable(b, "Roof", "thatch", "Y", 1.9, -D / 2 - 1.6, -D / 2 + 0.2, 5.6, 1.4, 0.4, 2, thick=0.45,
               cx=-0.8, ridge_key="thatch_dark", barge="oak", barge_ends=(True, False))
    for x, w, s in ((-5.3, 2.2, 0), (4.3, 2.6, 1)):
        window(b, f, x, 3.4, w, 2.5, "trim_cream", "shutter_green", "oak", strip=s)
    window(b, fr["back"], -3.6, 3.6, 2.2, 2.4, "trim_cream", None, None)
    window(b, fr["back"], 3.6, 3.6, 2.2, 2.4, "trim_cream", None, None)
    window(b, fr["left"], 0.0, 3.4, 2.2, 2.4, "trim_cream", "shutter_green", "oak", strip=2)
    window(b, fr["left"], 0.0, H + 1.7, 1.4, 1.5, "trim_cream", None, None, sill=False)
    window(b, fr["right"], -2.2, 3.4, 2.0, 2.4, "trim_cream", None, "oak", strip=3)
    # a water butt by the side
    k = b.k("Wood")
    k.lathe([(0.75, 0), (0.85, 0.7), (0.75, 1.5), (0.0, 1.5)], 12, "oak_v", at=(W / 2 + 1.15, D / 2 - 2.6, 0.0))
    for z in (0.3, 1.15):
        k.lathe([(0.84, z), (0.88, z + 0.1), (0.84, z + 0.2)], 12, "metal", at=(W / 2 + 1.15, D / 2 - 2.6, 0.0), caps=False)
    b.tex_size = {"Walls": 1024, "Roof": 1024, "Wood": 1024, "Stone": 1024, "Panes": 256}


def build_cottage_b(b):
    """Two-storey tiled cottage: peach plaster, stone quoins, terracotta scalloped tiles, brick chimney,
    gabled porch, window boxes."""
    W, D, H, R = 16.0, 11.0, 9.4, 5.6
    plinth(b, W + 0.8, D + 0.8, 1.0)
    body_gable(b, "Walls", "plaster_peach", W, D, H, R)
    corner_quoins(b, W, D, 1.0, H - 0.2)
    # storey band
    k = b.k("Wood")
    for sy in (-1, 1):
        k.box((W + 0.1, 0.35, 0.45), (0, sy * (D / 2 + 0.05), 4.9), "timber", 0.08)
    for sx in (-1, 1):
        k.box((0.35, D + 0.1, 0.45), (sx * (W / 2 + 0.05), 0, 4.9), "timber", 0.08)
    roof_gable(b, "Roof", "tile_terra", "X", D / 2, -(W / 2 + 0.8), W / 2 + 0.8, H, R, 1.0, 8, thick=0.34,
               barge="timber")
    chimney(b, "Stone", W / 2 - 3.0, 1.2, H + 1, H + R + 2.4, 1.9, 1.7, "brick", pots=2, cap_key="stone_warm")
    chimney(b, "Stone", -W / 2 + 2.4, -0.2, H + 1, H + R + 1.4, 1.5, 1.4, "brick", pots=1, cap_key="stone_warm")
    fr = wall_frames(W, D)
    f = fr["front"]
    door(b, f, 0.0, 2.6, 4.3, "door_blue", "trim_cream", z0=0.75, step_h=0.8)
    # gabled porch on two brackets
    for s in (-1, 1):
        k.beam((s * 1.9, -D / 2, 3.6), (s * 1.9, -D / 2 - 1.5, 5.4), 0.25, 0.25, (1, 0, 0), "oak", 0.04)
    roof_gable(b, "Roof", "tile_terra", "Y", 2.0, -D / 2 - 1.9, -D / 2 + 0.1, 5.35, 1.5, 0.35, 3, thick=0.26,
               barge="trim_cream", barge_ends=(True, False))
    for x, s in ((-4.8, 0), (4.8, 1)):
        window(b, f, x, 3.1, 2.6, 2.2, "trim_cream", "shutter_blue", "trim_cream", strip=s)
        window(b, f, x, 7.2, 2.3, 2.1, "trim_cream", None, "trim_cream", strip=3 - s)
    window(b, f, 0.0, 7.3, 1.7, 1.9, "trim_cream", None, None, arch=True)
    for x in (-4.0, 4.0):
        window(b, fr["back"], x, 2.9, 2.3, 2.2, "trim_cream", None, None)
        window(b, fr["back"], x, 7.2, 2.1, 2.0, "trim_cream", None, None)
    for side in ("left", "right"):
        window(b, fr[side], 0.0, 2.9, 2.3, 2.2, "trim_cream", "shutter_blue", None)
        window(b, fr[side], 0.0, 7.2, 2.0, 2.0, "trim_cream", None, "trim_cream", strip=2)
        window(b, fr[side], 0.0, H + 2.1, 1.3, 1.6, "trim_cream", None, None, sill=False, arch=True, cross=False)
    b.tex_size = {"Walls": 1024, "Roof": 1024, "Wood": 1024, "Stone": 1024, "Panes": 256}


def build_cottage_c(b):
    """Timber-framed cottage: jettied upper storey, front cross gable, slate shingles, brick chimney."""
    W1, D1, H1 = 13.5, 10.0, 5.2
    W2, D2, H2 = 14.7, 11.2, 10.0
    R = 5.6
    plinth(b, W1 + 0.7, D1 + 0.7, 0.8, "stone")
    b.k("Walls").box((W1, D1, H1), (0, 0, H1 / 2), "plaster_white", 0.12, seg=2)
    # jetty floor band
    kw = b.k("Wood")
    kw.box((W2 + 0.2, D2 + 0.2, 0.5), (0, 0, H1 + 0.25), "timber", 0.1, seg=2)
    body_gable(b, "Walls", "plaster_white", W2, D2, H2, R, z0=H1 + 0.5)
    # cross gable wing on the front
    WG, PG = 6.0, 1.6
    b.k("Walls").prism([(-WG / 2, H1 + 0.5), (WG / 2, H1 + 0.5), (WG / 2, H2), (0, H2 + 3.2), (-WG / 2, H2)],
                       -D2 / 2 - PG, -D2 / 2 + 1.0, "plaster_white", axis="Y", bevel=0.12, seg=2)
    kw.box((WG + 0.2, PG + 0.2, 0.5), (0, -D2 / 2 - PG / 2 + 0.1, H1 + 0.25), "timber", 0.1, seg=2)
    # jetty brackets
    for x in (-W1 / 2 + 0.4, -WG / 2 + 0.3, WG / 2 - 0.3, W1 / 2 - 0.4):
        y0 = -D1 / 2
        y1 = -D2 / 2 - (PG if abs(x) < WG / 2 else 0) + 0.15
        kw.beam((x, y0, H1 - 1.6), (x, y1, H1 + 0.02), 0.32, 0.32, (1, 0, 0), "timber", 0.05)
    for x in (-W1 / 2 + 0.4, W1 / 2 - 0.4):
        kw.beam((x, D1 / 2, H1 - 1.6), (x, D2 / 2 - 0.15, H1 + 0.02), 0.32, 0.32, (1, 0, 0), "timber", 0.05)
    roof_gable(b, "Roof", "tile_slate", "X", D2 / 2, -(W2 / 2 + 0.8), W2 / 2 + 0.8, H2, R, 0.9, 8, thick=0.3,
               barge="timber", ridge_key="tile_slate")
    roof_gable(b, "Roof", "tile_slate", "Y", WG / 2, -D2 / 2 - PG - 0.7, -D2 / 2 + 2.6, H2, 3.2, 0.7, 5, thick=0.28,
               barge="timber", ridge_key="tile_slate", barge_ends=(True, False))
    chimney(b, "Stone", -W2 / 2 + 3.2, 2.6, H2 + 1, H2 + R + 1.8, 1.8, 1.6, "brick", pots=2, cap_key="stone")

    # timber framing (upper storey) ------------------------------------------------
    def frame_panel(f, r0, r1, z0, z1, gable_apex=None, braces=True, skip=()):
        t, wb = 0.2, 0.42
        span = r1 - r0
        n = max(1, int(round(span / 1.9)))
        xs = [r0 + span * i / n for i in range(n + 1)]
        xs[0] += wb / 2
        xs[-1] -= wb / 2
        for i, x in enumerate(xs):
            if any(a - 0.1 <= x <= b_ + 0.1 for a, b_ in skip):
                continue
            kw.box((wb, t, z1 - z0), (x, t / 2, (z0 + z1) / 2), "timber_v", 0.05, M=f.M())
        kw.box((span, t * 0.8, wb), (r0 + span / 2, t * 0.4, z1 - wb / 2), "timber", 0.05, M=f.M())
        kw.box((span, t * 0.8, wb), (r0 + span / 2, t * 0.4, z0 + wb / 2), "timber", 0.05, M=f.M())
        if braces:
            for i in (0, n - 1):
                if i < 0 or i >= n:
                    continue
                a, c = xs[i], xs[i + 1]
                if any(a2 - 0.1 <= (a + c) / 2 <= b2 + 0.1 for a2, b2 in skip):
                    continue
                p0 = f.p(a + (0.2 if i == 0 else 0), t / 2, z0 + wb)
                p1 = f.p(c - (0 if i == 0 else 0.2), t / 2, z1 - wb)
                if i != 0:
                    p0, p1 = f.p(c - 0.2, t / 2, z0 + wb), f.p(a, t / 2, z1 - wb)
                kw.beam(p0 - f.n * t * 0.05, p1 - f.n * t * 0.05, wb * 0.9, t * 0.9, f.n, "timber", 0.04)

    z0, z1 = H1 + 0.5, H2
    fr2 = wall_frames(W2, D2)
    for side in ("back", "left", "right"):
        span = W2 if side == "back" else D2
        frame_panel(fr2[side], -span / 2, span / 2, z0, z1, skip=((-1.6, 1.6),))
    fr_f = fr2["front"]
    frame_panel(fr_f, -W2 / 2, -WG / 2, z0, z1, skip=((-5.7, -3.3),))
    frame_panel(fr_f, WG / 2, W2 / 2, z0, z1, skip=((3.3, 5.7),))
    fg = F((0, -D2 / 2 - PG, 0), (1, 0, 0), (0, -1, 0))
    frame_panel(fg, -WG / 2, WG / 2, z0, z1, braces=True, skip=((-1.5, 1.5),))
    # gable timbers: king post + collar on the side gables and the cross gable
    for f, hs, apex, cf, king in ((fr2["left"], D2 / 2, R, 0.42, True), (fr2["right"], D2 / 2, R, 0.42, True),
                                  (fg, WG / 2, 3.2, 0.26, False)):
        if king:
            kw.box((0.42, 0.2, apex - 0.4), (0, 0.1, z1 + (apex - 0.4) / 2), "timber_v", 0.05, M=f.M())
        kw.box((hs * 1.1 * (1 - cf * 0.5), 0.16, 0.38), (0, 0.08, z1 + apex * cf), "timber", 0.05, M=f.M())
        for s in (-1, 1):
            kw.beam(f.p(s * hs * 0.55, 0.09, z1 + 0.2), f.p(s * 0.25, 0.09, z1 + apex * cf), 0.36, 0.18, f.n, "timber", 0.04)
    # ground floor: corner posts + windows / door
    for sx in (-1, 1):
        for sy in (-1, 1):
            kw.box((0.5, 0.5, H1 - 0.7), (sx * (W1 / 2 - 0.1), sy * (D1 / 2 - 0.1), 0.7 + (H1 - 0.7) / 2), "timber_v", 0.08)
    fr1 = wall_frames(W1, D1)
    door(b, fr1["front"], 0.0, 2.5, 4.3, "door_red", "timber", arch=True)
    for x, s in ((-3.95, 0), (3.95, 2)):
        window(b, fr1["front"], x, 2.7, 2.0, 2.1, "timber", "shutter_yellow", None)
    window(b, fr1["back"], -3.5, 2.7, 2.2, 2.0, "timber", None, None)
    window(b, fr1["back"], 3.5, 2.7, 2.2, 2.0, "timber", None, None)
    window(b, fr1["left"], 0.0, 2.7, 2.2, 2.0, "timber", "shutter_yellow", None)
    window(b, fr1["right"], 0.0, 2.7, 2.2, 2.0, "timber", "shutter_yellow", None)
    # upper windows with boxes
    window(b, fg, 0.0, 7.9, 2.4, 2.0, "timber", None, "door_oak", strip=0)
    window(b, fr_f, -4.5, 7.9, 2.0, 1.9, "timber", None, "door_oak", strip=1)
    window(b, fr_f, 4.5, 7.9, 2.0, 1.9, "timber", None, "door_oak", strip=3)
    window(b, fr2["back"], 0.0, 7.9, 2.2, 1.9, "timber", None, None)
    for side in ("left", "right"):
        window(b, fr2[side], 0.0, 7.9, 2.2, 1.9, "timber", None, "door_oak", strip=2)
    window(b, fg, 0.0, H2 + 1.75, 0.9, 1.1, "timber", None, None, sill=False, cross=False, arch=True)
    b.tex_size = {"Walls": 1024, "Roof": 1024, "Wood": 1024, "Stone": 512, "Panes": 256}


# ---------------------------------------------------------------------------
# Small buildings
# ---------------------------------------------------------------------------

def build_shed(b):
    W, D, H, R = 6.6, 5.2, 5.2, 2.4
    b.k("Stone").box((W + 0.4, D + 0.4, 0.45), (0, 0, 0.2), "flagstone", 0.1, seg=2)
    body_gable(b, "Walls", "planks_sage", W, D, H, R, axis="Y", z0=0.3, bevel=0.08)
    kw = b.k("Wood")
    for sx in (-1, 1):
        for sy in (-1, 1):
            kw.box((0.32, 0.32, H - 0.3), (sx * (W / 2 + 0.02), sy * (D / 2 + 0.02), 0.3 + (H - 0.3) / 2), "trim_cream", 0.06)
    roof_gable(b, "Roof", "shingle_teal", "Y", W / 2, -(D / 2 + 0.7), D / 2 + 0.7, H, R, 0.6, 4, thick=0.26,
               barge="trim_cream", ridge_key="shingle_teal")
    fr = wall_frames(W, D)
    f = fr["front"]
    door(b, f, -1.2, 2.2, 4.2, "door_oak", "trim_cream", arch=False, step=None, z0=0.4)
    # Z brace on the door
    kw.beam(f.p(-2.05, 0.2, 1.0), f.p(-0.35, 0.2, 3.6), 0.24, 0.08, f.n, "oak", 0.02)
    window(b, f, 1.9, 3.0, 1.4, 1.4, "trim_cream", None, "trim_cream", strip=0)
    window(b, fr["right"], 0.0, 3.0, 1.6, 1.4, "trim_cream", None, None)
    window(b, f, 0.0, H + 1.0, 0.8, 0.9, "trim_cream", None, None, sill=False, cross=False, arch=True)
    # tools: a rake leaning by the door, a little bench with a watering can
    kw.beam((-3.2, -D / 2 - 0.55, 0.0), (-3.0, -D / 2 - 0.12, 4.0), 0.12, 0.12, (0, -1, 0), "oak", 0.0)
    kw.box((0.9, 0.12, 0.12), (-3.0, -D / 2 - 0.16, 3.95), "metal", 0.0)
    for i in range(5):
        kw.box((0.06, 0.06, 0.3), (-3.4 + i * 0.2, -D / 2 - 0.16, 3.78), "metal", 0.0)
    kw.lathe([(0.0, 0.0), (0.5, 0.0), (0.5, 0.75), (0.0, 0.75)], 10, "shingle_teal", at=(3.6, -1.0, 0.0))
    kw.tube([(3.6 + 0.4, -1.0, 0.5), (3.6 + 0.95, -1.0, 1.0), (3.6 + 1.1, -1.0, 1.05)], 0.07, "shingle_teal", sides=5)
    kw.tube([(3.6 - 0.4, -1.0, 0.65), (3.6, -1.0, 1.15), (3.6 + 0.4, -1.0, 0.65)], 0.05, "metal", sides=4)
    b.tex_size = {"Walls": 512, "Roof": 512, "Wood": 512, "Stone": 256, "Panes": 128}


def build_greenhouse(b):
    W, D, Hb, H, R = 13.0, 9.0, 1.6, 6.2, 3.0
    ks, kf, kg = b.k("Stone"), b.k("Frame"), b.k("Glass")
    # brick base wall (gap for the door)
    t = 0.55
    ks.box((W, t, Hb), (0, D / 2 - t / 2, Hb / 2), "brick", 0.08)
    for s in (-1, 1):
        ks.box((t, D - 2 * t, Hb), (s * (W / 2 - t / 2), 0, Hb / 2), "brick", 0.08)
        ks.box((W / 2 - 1.3, t, Hb), (s * (W / 4 + 0.65), -D / 2 + t / 2, Hb / 2), "brick", 0.08)
    # cap stones
    ks.box((W + 0.2, 0.75, 0.22), (0, D / 2 - t / 2, Hb + 0.1), "stone_warm", 0.06)
    for s in (-1, 1):
        ks.box((0.75, D - 2 * t, 0.22), (s * (W / 2 - t / 2), 0, Hb + 0.1), "stone_warm", 0.06)
        ks.box((W / 2 - 1.3, 0.75, 0.22), (s * (W / 4 + 0.65), -D / 2 + t / 2, Hb + 0.1), "stone_warm", 0.06)
    ks.box((W - 1.0, D - 1.0, 0.15), (0, 0, 0.07), "flagstone", 0.0)
    zb = Hb + 0.2
    fw = 0.22
    # glass walls
    gl_t = 0.06
    kg.box((W - 0.3, gl_t, H - zb), (0, D / 2 - t / 2, (zb + H) / 2), "pane", 0.0)
    for s in (-1, 1):
        kg.box((gl_t, D - 0.3, H - zb), (s * (W / 2 - t / 2), 0, (zb + H) / 2), "pane", 0.0)
        kg.box((W / 2 - 1.3, gl_t, H - zb), (s * (W / 4 + 0.65), -D / 2 + t / 2, (zb + H) / 2), "pane", 0.0)
        kg.prism([(-D / 2 + t / 2, H), (D / 2 - t / 2, H), (0, H + R * (1 - 0.0))], s * (W / 2 - t / 2) - gl_t / 2,
                 s * (W / 2 - t / 2) + gl_t / 2, "pane", axis="X")
    kg.prism([(-1.1, zb - 1.6 + 0.05), (1.1, zb - 1.6 + 0.05), (1.1, 4.4), (-1.1, 4.4)], -D / 2 + t / 2 - 0.03,
             -D / 2 + t / 2 + 0.03, "pane", axis="Y")
    kg.box((2.2, gl_t, H - 4.6), (0, -D / 2 + t / 2, (4.6 + H) / 2), "pane", 0.0)
    # glass roof
    hs = D / 2 - t / 2
    for s in (-1, 1):
        e = Vector((s * (hs + 0.35), H - R * 0.35 / hs))
        r = Vector((0, H + R))
        sv = (r - e)
        L = sv.length
        sv.normalize()
        nv = Vector((-sv.y, sv.x)) if sv.x > 0 else Vector((sv.y, -sv.x))
        if nv.y < 0:
            nv = -nv
        c = e + sv * L / 2 + nv * 0.05
        m = frame_matrix(Vector((0, c.x, c.y)), Vector((1, 0, 0)), Vector((0, sv.x, sv.y)), Vector((0, nv.x, nv.y)))
        kg.box((W + 0.3, L, gl_t), (0, 0, 0), "pane", 0.0, M=m)
        # rafters + glazing bars on the roof
        for i in range(9):
            x = -W / 2 + W * i / 8
            x = max(-W / 2 + 0.15, min(W / 2 - 0.15, x))
            p0 = Vector((x, e.x, e.y)) + Vector((0, nv.x, nv.y)) * 0.12
            p1 = Vector((x, r.x, r.y)) + Vector((0, nv.x, nv.y)) * 0.12
            kf.beam(p0, p1, fw, 0.2, (0, nv.x, nv.y), "trim_white", 0.04)
        mid = e + sv * L * 0.5
        kf.beam((-W / 2 - 0.15, mid.x + nv.x * 0.12, mid.y + nv.y * 0.12), (W / 2 + 0.15, mid.x + nv.x * 0.12, mid.y + nv.y * 0.12),
                0.16, 0.16, (0, nv.x, nv.y), "trim_white", 0.03)
        kf.beam((-W / 2 - 0.2, e.x, e.y + 0.05), (W / 2 + 0.2, e.x, e.y + 0.05), 0.35, 0.3, (0, nv.x, nv.y), "trim_white", 0.05)
    kf.tube([(-W / 2 - 0.3, 0, H + R + 0.12), (W / 2 + 0.3, 0, H + R + 0.12)], 0.2, "trim_white", sides=6)
    # ridge cresting + finials
    for s in (-1, 1):
        kf.lathe([(0.15, 0), (0.15, 0.5), (0.28, 0.6), (0.0, 1.05)], 8, "brass", at=(s * (W / 2 + 0.15), 0, H + R + 0.1))
    # wall posts and rails
    def posts(f, span, skip=None):
        n = max(2, int(round(span / 1.6)))
        for i in range(n + 1):
            x = -span / 2 + span * i / n
            if skip and abs(x) < skip:
                continue
            kf.box((fw, 0.26, H - zb), (x, 0.05, (zb + H) / 2), "trim_white", 0.04, M=f.M())
        kf.box((span + 0.2, 0.3, fw), (0, 0.06, zb + 0.1), "trim_white", 0.04, M=f.M())
        kf.box((span + 0.2, 0.3, fw * 0.8), (0, 0.06, (zb + H) * 0.55), "trim_white", 0.04, M=f.M())
        kf.box((span + 0.2, 0.32, fw * 1.2), (0, 0.06, H - 0.05), "trim_white", 0.04, M=f.M())
    fr = wall_frames(W - t, D - t)
    posts(fr["back"], W - t)
    posts(fr["left"], D - t)
    posts(fr["right"], D - t)
    posts(fr["front"], W - t, skip=1.0)
    for f in (fr["left"], fr["right"]):
        kf.box((fw, 0.2, R - 0.3), (0, 0.05, H + (R - 0.3) / 2), "trim_white", 0.04, M=f.M())
        for s in (-1, 1):
            kf.beam(f.p(s * hs * 0.5, 0.05, H), f.p(s * hs * 0.5, 0.05, H + R * 0.5 - 0.1), fw, 0.2, f.n, "trim_white", 0.03)
    # glazed door
    f = fr["front"]
    for s in (-1, 1):
        kf.box((0.3, 0.3, 4.4), (s * 1.25, 0.06, 2.2), "trim_white", 0.05, M=f.M())
    kf.box((2.8, 0.3, 0.3), (0, 0.06, 4.55), "trim_white", 0.05, M=f.M())
    for zz in (0.2, 2.2, 4.2):
        kf.box((2.2, 0.2, 0.22), (0, 0.04, zz), "trim_white", 0.04, M=f.M())
    kf.box((0.18, 0.2, 4.2), (0, 0.04, 2.2), "trim_white", 0.04, M=f.M())
    kf.cyl(0.08, 0.2, f.p(0.7, 0.04, 2.2), "brass", sides=8, axis="Y")
    b.k("Stone").box((2.8, 1.2, 0.25), (0, -D / 2 - 0.5, 0.11), "flagstone", 0.06)
    # benches with pots and plants inside
    kw = b.k("Wood")
    for sy in (-1, 1):
        y = sy * (D / 2 - 1.6)
        kw.box((W - 2.4, 1.7, 0.18), (0, y, 2.4), "oak", 0.05)
        for x in (-W / 2 + 1.6, 0, W / 2 - 1.6):
            for dy in (-0.6, 0.6):
                kw.box((0.18, 0.18, 2.4), (x, y + dy, 1.2), "oak", 0.03)
        for i in range(6):
            x = -W / 2 + 2.0 + (W - 4.0) * i / 5
            b.k("Stone").lathe([(0.0, 0.0), (0.34, 0.0), (0.46, 0.6), (0.5, 0.62), (0.5, 0.75), (0.0, 0.7)], 10,
                               "terracotta", at=(x, y, 2.49))
            bush_cards(b, (x, y, 3.05), 1.3 + b.rng.uniform(-0.2, 0.3), 1.1 + b.rng.uniform(0, 0.4),
                       rot=b.rng.uniform(0, 3))
    # tall tomato plants in a bed at the back corners
    for x in (-W / 2 + 1.6, W / 2 - 1.6):
        kw.box((0.12, 0.12, 3.6), (x, 0.0, 1.8), "oak", 0.0)
    b.tex_size = {"Stone": 512, "Frame": 1024, "Wood": 512}
    b.glass = "Glass"


def build_well(b):
    ks, kw = b.k("Stone"), b.k("Wood")
    ks.lathe([(1.65, 0.0), (2.45, 0.0), (2.5, 2.2), (2.72, 2.3), (2.72, 2.75), (1.6, 2.75), (1.6, 1.9)], 16, "stone",
             closed=True, rot=math.pi / 16)
    ks.cyl(1.7, 0.1, (0, 0, 1.85), "water", sides=16)
    ks.lathe([(0.0, 0.0), (1.66, 0.0), (1.66, 1.85), (0.0, 1.85)], 16, "stone")
    # posts
    for s in (-1, 1):
        kw.box((0.5, 0.5, 5.4), (s * 2.25, 0, 0.9 + 2.7), "timber_v", 0.08)
        kw.beam((s * 2.25, -0.25, 1.6), (s * 2.25, -1.4, 2.6), 0.3, 0.3, (1, 0, 0), "timber", 0.04)
        kw.beam((s * 2.25, 0.25, 1.6), (s * 2.25, 1.4, 2.6), 0.3, 0.3, (1, 0, 0), "timber", 0.04)
    kw.box((5.2, 0.5, 0.45), (0, 0, 6.2), "timber", 0.08)
    # winch drum, rope, crank
    kw.cyl(0.32, 4.1, (-2.05, 0, 4.9), "oak", sides=10, axis="X")
    kw.cyl(0.46, 1.5, (-0.75, 0, 4.9), "rope", sides=12, axis="X")
    kw.tube([(2.3, 0, 4.9), (2.8, 0, 4.9), (2.8, 0, 4.1), (3.05, 0, 4.1)], 0.08, "metal", sides=5)
    kw.cyl(0.11, 0.55, (3.05, 0, 4.1), "oak", sides=6, axis="X")
    kw.cyl(0.06, 1.35, (0, -0.42, 3.15), "rope", sides=5)
    # bucket
    kw.lathe([(0.0, 0.0), (0.46, 0.0), (0.56, 0.8), (0.5, 0.8), (0.42, 0.1), (0.0, 0.1)], 12, "oak_v",
             at=(0, -0.42, 2.45), closed=True)
    for z in (0.15, 0.62):
        kw.lathe([(0.49 + z * 0.12, z), (0.52 + z * 0.12, z + 0.06), (0.49 + z * 0.12, z + 0.12)], 12, "metal",
                 at=(0, -0.42, 2.45), caps=False)
    kw.tube([(-0.55, -0.42, 3.2), (-0.35, -0.42, 3.55), (0, -0.42, 3.65), (0.35, -0.42, 3.55), (0.55, -0.42, 3.2)],
            0.04, "metal", sides=4)
    # roof
    roof_gable(b, "Roof", "shingle", "X", 1.5, -3.0, 3.0, 6.25, 1.6, 0.55, 3, thick=0.24, barge="timber")
    b.tex_size = {"Stone": 512, "Wood": 512, "Roof": 512}


def build_beehives(b):
    kw, kh, kr = b.k("Wood"), b.k("Hives"), b.k("Roof")
    # stand: plank top on two trestles
    kw.box((7.8, 2.4, 0.22), (0, 0, 0.95), "oak", 0.05)
    for x in (-3.4, 3.4):
        for s in (-1, 1):
            kw.beam((x, s * 1.0, 0.0), (x, s * 0.75, 0.86), 0.24, 0.24, (1, 0, 0), "timber", 0.03)
        kw.box((0.22, 2.1, 0.22), (x, 0, 0.45), "timber", 0.03)
    for i, (x, key) in enumerate(((-2.6, "hive_cream"), (0.0, "hive_yellow"), (2.6, "hive_blue"))):
        z = 1.06
        kh.box((1.9, 2.0, 0.18), (x, -0.05, z + 0.09), key, 0.04)
        kh.box((1.2, 0.5, 0.08), (x, -1.2, z + 0.12), key, 0.03)   # landing board
        z += 0.18
        lifts = (0.7, 0.62, 0.62) if i != 1 else (0.7, 0.62, 0.62, 0.5)
        for j, hh in enumerate(lifts):
            w0 = 1.55 + 0.05 * (j % 2)
            kh.box((w0, w0, hh), (x, 0, z + hh / 2), key, 0.05)
            kh.box((w0 + 0.22, w0 + 0.22, 0.14), (x, 0, z + hh - 0.07), key, 0.04)   # flared lip
            z += hh
        kh.box((0.8, 0.06, 0.12), (x, -0.8, 1.34), "dark", 0.0)       # entrance slot
        kr.prism([(-1.15, z), (1.15, z), (0.0, z + 0.62)], -1.15, 1.15, "roof_sage" if i != 1 else "roof_rose",
                 axis="X", M=Matrix.Translation((x, 0, 0)), bevel=0.06)
        kr.box((2.2, 2.2, 0.16), (x, 0, z + 0.06), key, 0.04)
    b.tex_size = {"Wood": 512, "Hives": 512, "Roof": 256}


def build_haybarn(b):
    W, D, H, R = 18.0, 12.0, 8.2, 5.8
    ks, kw, kwall = b.k("Stone"), b.k("Wood"), b.k("Walls")
    # stone footing under the three closed walls
    ks.box((W + 0.6, 0.9, 0.9), (0, D / 2 - 0.1, 0.4), "stone", 0.15, seg=2)
    for s in (-1, 1):
        ks.box((0.9, D + 0.2, 0.9), (s * (W / 2 - 0.1), 0.0, 0.4), "stone", 0.15, seg=2)
    t = 0.4
    kwall.box((W, t, H - 0.8), (0, D / 2 - 0.1, 0.8 + (H - 0.8) / 2), "planks_red", 0.06)
    for s in (-1, 1):
        kwall.prism([(-D / 2, 0.8), (D / 2, 0.8), (D / 2, H), (0, H + R), (-D / 2, H)], s * (W / 2 - 0.1) - t / 2,
                    s * (W / 2 - 0.1) + t / 2, "planks_red", axis="X", bevel=0.06)
    # little louvred cupola on the ridge
    zc = H + R - 0.6
    kwall.box((2.2, 2.2, 2.0), (0, 0, zc + 1.0), "planks_red", 0.08)
    for f in wall_frames(2.2, 2.2, zc).values():
        for i in range(4):
            kw.box((1.4, 0.18, 0.12), (0, 0.06, 0.6 + i * 0.3), "trim_cream", 0.02, M=f.M())
        kw.box((1.7, 0.2, 0.18), (0, 0.05, 1.85), "trim_cream", 0.03, M=f.M())
        kw.box((0.2, 0.2, 1.8), (-0.95, 0.05, 1.0), "trim_cream", 0.03, M=f.M())
    roof_gable(b, "Roof", "tile_slate", "X", 1.1, -1.5, 1.5, zc + 2.0, 1.1, 0.35, 2, thick=0.22, barge="trim_cream",
               ridge_key="tile_slate")
    kw.lathe([(0.12, 0.0), (0.12, 0.6), (0.0, 0.7)], 6, "metal", at=(0, 0, zc + 3.3))
    kw.box((1.0, 0.06, 0.06), (0, 0, zc + 3.75), "metal", 0.0)
    kw.lathe([(0.0, 0.0), (0.18, 0.12), (0.0, 0.4)], 6, "brass", at=(0, 0, zc + 3.85))
    # front posts with knee braces and a head beam
    xs = [-W / 2 + 0.25, -W / 6, W / 6, W / 2 - 0.25]
    for x in xs:
        ks.box((1.0, 1.0, 0.5), (x, -D / 2 + 0.3, 0.22), "stone", 0.12)
        kw.box((0.6, 0.6, H - 0.45), (x, -D / 2 + 0.3, 0.45 + (H - 0.45) / 2), "timber_v", 0.08)
    kw.box((W + 0.3, 0.6, 0.7), (0, -D / 2 + 0.3, H - 0.1), "timber", 0.08, seg=2)
    for x in xs:
        for s in (-1, 1):
            if abs(x + s * 1.4) > W / 2:
                continue
            kw.beam((x, -D / 2 + 0.3, H - 1.7), (x + s * 1.5, -D / 2 + 0.3, H - 0.45), 0.4, 0.4, (0, 1, 0), "timber", 0.05)
    # corner trims
    for s in (-1, 1):
        kw.box((0.4, 0.4, H - 0.8), (s * (W / 2 + 0.05), D / 2 + 0.05, 0.8 + (H - 0.8) / 2), "trim_cream", 0.05)
    roof_gable(b, "Roof", "tile_slate", "X", D / 2, -(W / 2 + 0.9), W / 2 + 0.9, H, R, 1.1, 9, thick=0.32,
               barge="trim_cream", ridge_key="tile_slate")
    # hay: stacked bales + a loose heap in front
    kh = b.k("Hay")
    rng = b.rng
    bl, bw, bh = 2.4, 1.2, 1.15
    rows = [(6, 0), (5, 1), (4, 2), (2, 3)]
    for n, lvl in rows:
        for depth in range(2):
            y = D / 2 - 1.0 - depth * (bw + 0.08) - lvl * 0.3
            for i in range(n):
                x = (i - (n - 1) / 2) * (bl + 0.08) + rng.uniform(-0.1, 0.1) + (-2.2 if lvl == 3 else 0)
                kh.box((bl, bw, bh), (x, y, 0.02 + bh / 2 + lvl * bh), "hay", 0.18, seg=2, rz=rng.uniform(-0.04, 0.04))
                for s in (-0.6, 0.6):
                    kh.box((0.06, bw + 0.04, bh + 0.04), (x + s, y, 0.02 + bh / 2 + lvl * bh), "rope", 0.0)
    # loose bales in front
    for x, y, rz in ((-5.8, -2.4, 0.3), (-3.6, -3.4, -0.2), (5.0, -3.0, 1.2)):
        kh.box((bl, bw, bh), (x, y, bh / 2), "hay", 0.18, seg=2, rz=rz)
    # loose hay heap (irregular low mound)
    prof = []
    for i in range(7):
        t = i / 6
        prof.append((2.6 * math.cos(t * math.pi / 2) ** 0.7, 1.6 * math.sin(t * math.pi / 2)))
    vs = kh.lathe(prof, 12, "hay", at=(4.2, 1.0, 0.0))
    for v in vs:
        d = Vector((v.co.x - 4.2, v.co.y - 1.0))
        a = math.atan2(d.y, d.x)
        v.co.x = 4.2 + d.x * (1 + 0.12 * math.sin(3 * a))
        v.co.y = 1.0 + d.y * (1 + 0.12 * math.sin(3 * a)) * 1.2
        v.co.z += 0.12 * math.sin(5 * a) * (v.co.z / 1.6)
    # ladder leaning on the stack + pitchfork
    p0, p1 = Vector((-1.2, -0.9, 0.0)), Vector((-1.2, 1.9, 5.3))
    for s in (-0.45, 0.45):
        kw.beam(p0 + Vector((s, 0, 0)), p1 + Vector((s, 0, 0)), 0.16, 0.12, (0, -1, 0.5), "oak", 0.02)
    for i in range(1, 9):
        p = p0.lerp(p1, i / 9)
        kw.box((0.9, 0.1, 0.1), p, "oak", 0.0)
    kw.beam((6.6, -4.2, 0.0), (6.9, -4.6, 3.8), 0.1, 0.1, (0, -1, 0), "oak", 0.0)
    for i in range(3):
        kw.beam((6.65 + (i - 1) * 0.22, -4.55, 3.7), (6.95 + (i - 1) * 0.25, -4.75, 4.6), 0.05, 0.05, (0, -1, 0), "metal", 0.0)
    b.tex_size = {"Walls": 1024, "Wood": 1024, "Roof": 1024, "Stone": 512, "Hay": 1024}


# ---------------------------------------------------------------------------
# Mills + bridge
# ---------------------------------------------------------------------------

def build_windmill(b):
    ks, kw, kwall, kr, kb = b.k("Stone"), b.k("Wood"), b.k("Walls"), b.k("Roof"), b.k("Blades")
    rot = math.pi / 8  # flat octagon faces towards -Y/+-X
    ks.lathe([(6.3, 0.0), (6.3, 1.3), (6.0, 1.5), (0.0, 1.5)], 8, "stone", rot=rot, bevel=0.0)
    r0, r1, z0, z1 = 5.6, 4.0, 1.4, 20.0
    kwall.lathe([(r0, z0), (r1, z1), (0.0, z1)], 8, "plaster_cream", rot=rot)
    # corner timbers
    for i in range(8):
        a = rot + 2 * math.pi * i / 8
        kw.beam((math.cos(a) * (r0 + 0.05), math.sin(a) * (r0 + 0.05), z0),
                (math.cos(a) * (r1 + 0.05), math.sin(a) * (r1 + 0.05), z1), 0.42, 0.3,
                (math.cos(a), math.sin(a), 0), "timber", 0.06)
    for z in (z0 + 0.1, 7.0, z1 - 0.15):
        rr = r0 + (r1 - r0) * (z - z0) / (z1 - z0) + 0.12
        kw.lathe([(rr, z - 0.22), (rr + 0.12, z), (rr, z + 0.22)], 8, "timber", rot=rot, caps=False)
    # gallery (stage) at z ~ 7.2
    zg = 7.2
    kw.lathe([(4.9, zg - 0.35), (7.6, zg - 0.35), (7.6, zg), (4.9, zg)], 16, "deck", closed=True)
    for i in range(16):
        a = 2 * math.pi * (i + 0.5) / 16
        kw.box((0.2, 0.2, 1.35), (math.cos(a) * 7.35, math.sin(a) * 7.35, zg + 0.67), "oak", 0.03, rz=a)
    kw.tube([(math.cos(2 * math.pi * i / 24) * 7.35, math.sin(2 * math.pi * i / 24) * 7.35, zg + 1.4) for i in range(24)],
            0.13, "oak", sides=4, square=True, closed=True)
    for i in range(8):
        a = rot + 2 * math.pi * i / 8 + math.pi / 8
        rr = r0 + (r1 - r0) * (zg - 3.4 - z0) / (z1 - z0)
        kw.beam((math.cos(a) * rr, math.sin(a) * rr, zg - 3.4), (math.cos(a) * 7.2, math.sin(a) * 7.2, zg - 0.4),
                0.3, 0.3, (0, 0, 1), "timber", 0.04)
    # door + windows on tilted wall frames
    slope = math.atan((r0 - r1) / (z1 - z0))

    def face_frame(ang, z):
        rr = (r0 + (r1 - r0) * (z - z0) / (z1 - z0)) * math.cos(math.pi / 8)
        n = Vector((math.cos(ang), math.sin(ang), 0))
        rgt = Vector((-math.sin(ang), math.cos(ang), 0))
        nn = (n * math.cos(slope) + UP * math.sin(slope)).normalized()
        uu = (UP * math.cos(slope) - n * math.sin(slope)).normalized()
        o = n * rr + Vector((0, 0, z))
        return F(o - uu * (z - 0), rgt, nn, uu) if False else F(o, rgt, nn, uu)

    fdoor = face_frame(-math.pi / 2, z0)
    door(b, fdoor, 0.0, 2.6, 4.4, "door_red", "timber", z0=0.0, step="Stone", step_key="flagstone", step_h=0.3)
    b.k("Stone").box((3.6, 1.6, 1.4), (0, -r0 - 0.2, 0.65), "stone", 0.12, seg=2)
    for ang, z, w, h in ((-math.pi / 2, 11.5, 1.6, 2.0), (0.0, 4.6, 1.5, 1.9), (math.pi, 4.6, 1.5, 1.9),
                         (math.pi / 4 * 1, 13.0, 1.4, 1.8), (math.pi * 3 / 4, 13.0, 1.4, 1.8), (-math.pi / 2, 16.4, 1.3, 1.6),
                         (math.pi / 2, 10.0, 1.5, 1.9)):
        fw = face_frame(ang, z)
        window(b, fw, 0.0, 0.0, w, h, "trim_cream", None, None, arch=True, cross=True)
    # gallery door
    fg = face_frame(-math.pi / 2, zg)
    door(b, fg, 0.0, 1.9, 2.8, "door_oak", "timber", z0=0.0, step=None)
    # cap: onion-ish dome of slate shingles
    prof = []
    for i in range(9):
        t = i / 8
        prof.append((4.75 * math.cos(t * math.pi / 2) ** 0.75 * (1 + 0.06 * math.sin(t * math.pi)), z1 + 0.2 + 6.0 * math.sin(t * math.pi / 2) ** 1.2))
    prof[-1] = (0.0, prof[-1][1])
    kr.lathe([(4.75, z1 - 0.15)] + prof, 16, "cap_slate", rot=rot)
    kw.lathe([(4.85, z1 - 0.35), (5.0, z1 + 0.05), (4.85, z1 + 0.35), (4.3, z1 + 0.35), (4.3, z1 - 0.35)], 16, "timber",
             closed=True)
    ztop = prof[-1][1]
    kw.lathe([(0.35, ztop - 0.3), (0.3, ztop + 0.4), (0.12, ztop + 0.6), (0.12, ztop + 1.2)], 8, "brass")
    kw.lathe([(0.0, ztop + 1.15), (0.3, ztop + 1.35), (0.3, ztop + 1.5), (0.0, ztop + 1.75)], 8, "brass")
    # windshaft + hub (hub is the spin pivot of the sails)
    zh = 22.3
    yh = -5.9
    kw.cyl(0.55, 2.2, (0, -3.9, zh), "timber", sides=10, axis="Y")
    kw.box((1.6, 2.6, 1.0), (0, -3.6, zh - 1.0), "timber", 0.1)  # cap frame under the shaft
    b.pivots["Blades"] = Vector((0, yh, zh))
    # sails: 4 stocks with lattice frames and cloth
    kb.cyl(0.95, 1.4, (0, yh + 0.7, zh), "timber", sides=12, axis="Y", r2=0.95)
    kb.lathe([(0.0, 0.0), (0.7, 0.0), (0.55, 0.6), (0.0, 0.75)], 10, "brass",
             M=Matrix.Translation((0, yh - 0.6, zh)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    Rs = 11.4
    for i in range(4):
        a = math.radians(12) + i * math.pi / 2
        d = Vector((math.cos(a), 0, math.sin(a)))
        p = Vector((-math.sin(a), 0, math.cos(a)))
        hub = Vector((0, yh - 0.1, zh))
        kb.beam(hub, hub + d * Rs, 0.5, 0.5, (0, -1, 0), "oak", 0.08)
        r_in, r_out, wid = 2.6, Rs - 0.2, 3.0
        # rails
        for off in (0.35, wid):
            kb.beam(hub + d * r_in + p * off - Vector((0, 0.1, 0)), hub + d * r_out + p * off - Vector((0, 0.1, 0)),
                    0.18, 0.18, (0, -1, 0), "oak", 0.02)
        for k in range(10):
            rr = r_in + (r_out - r_in) * k / 9
            kb.beam(hub + d * rr + p * 0.1 - Vector((0, 0.18, 0)), hub + d * rr + p * (wid + 0.12) - Vector((0, 0.18, 0)),
                    0.14, 0.14, (0, -1, 0), "oak", 0.0)
        # cloth panel (slightly behind the lattice)
        c = hub + d * (r_in + r_out) / 2 + p * (wid / 2 + 0.25) + Vector((0, 0.12, 0))
        m = frame_matrix(c, d, Vector((0, -1, 0)).cross(d), Vector((0, -1, 0)))
        m = frame_matrix(c, d, p, Vector((0, -1, 0)).cross(d).cross(p).normalized() if False else d.cross(p))
        kb.box((r_out - r_in - 0.3, wid - 0.45, 0.1), (0, 0, 0), "cloth", 0.03, M=m)
        # brace from the stock tip to the trailing rail
        kb.beam(hub + d * r_out, hub + d * (r_out - 0.2) + p * wid, 0.16, 0.16, (0, -1, 0), "oak", 0.0)
    b.tex_size = {"Walls": 1024, "Wood": 1024, "Roof": 1024, "Stone": 512, "Panes": 256, "Blades": 1024}


def build_watermill(b):
    W, D = 12.0, 9.5
    Hs, H, R = 3.6, 9.0, 5.2
    ks, kw, kwall = b.k("Stone"), b.k("Wood"), b.k("Walls")
    ks.box((W + 0.5, D + 0.5, Hs + 0.6), (0, 0, (Hs + 0.6) / 2 - 0.3), "stone", 0.18, seg=2)
    body_gable(b, "Walls", "plaster_butter", W, D, H, R, z0=Hs)
    kw.box((W + 0.3, D + 0.3, 0.45), (0, 0, Hs + 0.25), "timber", 0.08, seg=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            kw.box((0.48, 0.48, H - Hs - 0.4), (sx * (W / 2), sy * (D / 2), Hs + 0.4 + (H - Hs - 0.4) / 2), "timber_v", 0.07)
    for sy in (-1, 1):
        kw.box((W + 0.2, 0.4, 0.42), (0, sy * D / 2, H - 0.2), "timber", 0.07)
    # braces on the upper storey walls
    fr = wall_frames(W, D)
    for side, span in (("front", W), ("back", W)):
        f = fr[side]
        for s in (-1, 1):
            kw.beam(f.p(s * (span / 2 - 0.3), 0.08, Hs + 0.5), f.p(s * (span / 2 - 2.2), 0.08, H - 0.4), 0.36, 0.2, f.n, "timber", 0.04)
    roof_gable(b, "Roof", "tile_terra", "X", D / 2, -(W / 2 + 0.8), W / 2 + 0.8, H, R, 0.9, 7, thick=0.32, barge="timber")
    chimney(b, "Stone", -W / 2 + 2.2, 1.0, H, H + R + 2.0, 1.8, 1.6, "stone", pots=2)
    f = fr["front"]
    frs = wall_frames(W + 0.5, D + 0.5)
    door(b, frs["front"], -2.4, 2.6, 3.4, "door_green", "stone_warm", z0=0.0, step_key="flagstone", step_h=0.3)
    window(b, frs["front"], 2.6, 2.0, 1.8, 1.5, "stone_warm", None, None)
    window(b, f, -3.0, 6.3, 2.2, 2.0, "trim_cream", "shutter_green", "trim_cream", strip=1)
    window(b, f, 3.0, 6.3, 2.2, 2.0, "trim_cream", "shutter_green", "trim_cream", strip=0)
    window(b, f, 0.0, H + 1.8, 1.4, 1.6, "trim_cream", None, None, sill=False, arch=True) if False else None
    window(b, fr["left"], 0.0, 6.3, 2.2, 2.0, "trim_cream", None, "trim_cream", strip=2)
    window(b, fr["left"], 0.0, H + 1.9, 1.2, 1.5, "trim_cream", None, None, sill=False, arch=True, cross=False)
    window(b, frs["left"], 2.0, 1.9, 1.5, 1.4, "stone_warm", None, None)
    window(b, fr["back"], 0.0, 6.3, 2.2, 2.0, "trim_cream", None, None)
    window(b, fr["right"], -2.6, 6.3, 1.8, 1.8, "trim_cream", None, None)
    window(b, fr["right"], 0.0, H + 1.9, 1.2, 1.5, "trim_cream", None, None, sill=False, arch=True, cross=False)
    # grain sacks by the door
    for x, y, rz, sc in ((-5.1, -D / 2 - 1.1, 0.3, 1.0), (-4.0, -D / 2 - 1.3, -0.4, 0.85), (1.1, -D / 2 - 0.95, 0.1, 0.9)):
        kw.box((1.15 * sc, 0.9 * sc, 1.0 * sc), (x, y, 0.5 * sc), "burlap", 0.32 * sc, seg=2, rz=rz)
        kw.lathe([(0.0, 0.0), (0.22 * sc, 0.0), (0.12 * sc, 0.22 * sc), (0.2 * sc, 0.4 * sc), (0.0, 0.42 * sc)], 8,
                 "burlap", at=(x, y, 0.92 * sc))
    # water wheel on the +X side, axle along X
    Rw, ww = 5.2, 2.2
    hub = Vector((W / 2 + 0.6 + 0.5 + ww / 2, 0.3, Rw + 0.35))
    b.pivots["Wheel"] = hub.copy()
    kwh = b.k("Wheel")
    for sx in (-ww / 2, ww / 2):
        pts = [hub + Vector((sx, math.cos(2 * math.pi * i / 20) * Rw, math.sin(2 * math.pi * i / 20) * Rw)) for i in range(20)]
        kwh.tube(pts, 0.24, "oak", sides=4, square=True, closed=True)
        pts = [hub + Vector((sx, math.cos(2 * math.pi * i / 20) * (Rw - 1.2), math.sin(2 * math.pi * i / 20) * (Rw - 1.2))) for i in range(20)]
        kwh.tube(pts, 0.16, "oak", sides=4, square=True, closed=True)
        for i in range(8):
            a = 2 * math.pi * i / 8 + 0.2
            kwh.beam(hub + Vector((sx, 0, 0)), hub + Vector((sx, math.cos(a) * Rw, math.sin(a) * Rw)), 0.3, 0.26,
                     (1, 0, 0), "timber", 0.04)
    for i in range(16):
        a = 2 * math.pi * (i + 0.5) / 16
        dr = Vector((0, math.cos(a), math.sin(a)))
        tg = Vector((0, -math.sin(a), math.cos(a)))
        c = hub + dr * (Rw - 0.45)
        m = frame_matrix(c, Vector((1, 0, 0)), tg, dr)
        kwh.box((ww + 0.2, 0.14, 1.2), (0, 0, 0), "oak", 0.03, M=m @ Matrix.Rotation(math.pi / 2, 4, "X"))
    kwh.cyl(0.75, ww + 0.5, hub - Vector((ww / 2 + 0.25, 0, 0)), "timber", sides=10, axis="X")
    kwh.cyl(0.4, ww + 1.0, hub - Vector((ww / 2 + 0.5, 0, 0)), "metal", sides=8, axis="X")
    # static axle stub out of the wall + bearing block
    kw.cyl(0.35, hub.x - ww / 2 - W / 2 - 0.2, (W / 2 + 0.2, hub.y, hub.z), "metal", sides=8, axis="X")
    ks.box((0.9, 1.3, 1.3), (W / 2 + 0.55, hub.y, hub.z - 0.2), "stone", 0.12)
    # flume: trough on posts bringing water over the top of the wheel from behind (+Y)
    zt = hub.z + Rw + 0.55
    y0, y1 = hub.y - 0.6, D / 2 + 4.0
    x = hub.x
    kw.box((1.9, y1 - y0, 0.2), (x, (y0 + y1) / 2, zt), "oak", 0.04)
    for s in (-1, 1):
        kw.box((0.18, y1 - y0, 0.8), (x + s * 0.86, (y0 + y1) / 2, zt + 0.45), "oak", 0.03)
    ks.box((1.5, y1 - y0 - 0.1, 0.08), (x, (y0 + y1) / 2, zt + 0.48), "water", 0.0)
    for i in range(4):   # thin curved sheet of water spilling onto the wheel
        a0, a1 = 0.1 + i * 0.12, 0.1 + (i + 1) * 0.12
        p0 = hub + Vector((0, -math.sin(a0) * (Rw + 0.35), math.cos(a0) * (Rw + 0.35)))
        p1 = hub + Vector((0, -math.sin(a1) * (Rw + 0.35), math.cos(a1) * (Rw + 0.35)))
        if i == 0:
            p0 = Vector((x, y0 + 0.02, zt + 0.35))
        ks.beam(p0, p1, 1.3, 0.06, (0, -1, 0.3), "waterfall", 0.0)
    for y in (D / 2 + 0.6, y1 - 0.5):
        for s in (-1, 1):
            kw.box((0.32, 0.32, zt), (x + s * 0.75, y, zt / 2), "timber_v", 0.04)
        kw.box((2.0, 0.3, 0.3), (x, y, zt - 0.3), "timber", 0.04)
        kw.beam((x - 0.75, y, 0.8), (x + 0.75, y, zt - 0.5), 0.2, 0.2, (0, 1, 0), "timber", 0.0)
    b.tex_size = {"Walls": 1024, "Roof": 1024, "Wood": 1024, "Stone": 1024, "Panes": 256, "Wheel": 1024}


def build_footbridge(b):
    kw, ks = b.k("Wood"), b.k("Stone")
    Lh, Wd = 15.0, 7.2
    zend, rise = 2.5, 1.6

    def s(y):
        return zend + rise * (1 - (y / Lh) ** 2)

    def ds(y):
        return -2 * rise * y / (Lh * Lh)

    # deck planks across X, each tangent to the arch
    n = 31
    for i in range(n):
        y = -Lh + 2 * Lh * (i + 0.5) / n
        a = math.atan(ds(y))
        c = Vector((0, y, s(y) - 0.17))
        m = Matrix.Translation(c) @ Matrix.Rotation(a, 4, "X")
        kw.box((Wd + (0.15 if i % 2 else 0.0), 2 * Lh / n - 0.06, 0.34), (0, 0, 0), "deck", 0.05, M=m)
    # stringers under the deck
    ys = [-Lh + 2 * Lh * i / 16 for i in range(17)]
    for x in (-Wd / 2 + 0.6, -1.2, 1.2, Wd / 2 - 0.6):
        kw.tube([(x, y, s(y) - 0.6) for y in ys], 0.32, "timber", sides=4, square=True)
    # arched side beams (visible from the creek)
    for x in (-Wd / 2 + 0.3, Wd / 2 - 0.3):
        pts = []
        for i in range(17):
            t = -1 + 2 * i / 16
            y = t * (Lh - 2.0)
            z = 0.9 + (s(0) - 1.4) * (1 - t * t) ** 0.8
            pts.append((x, y, z))
        kw.tube(pts, 0.38, "timber", sides=4, square=True)
        for t in (-0.6, -0.3, 0.0, 0.3, 0.6):
            y = t * (Lh - 2.0)
            z = 0.9 + (s(0) - 1.4) * (1 - t * t) ** 0.8
            if s(y) - 0.7 - z > 0.2:
                kw.box((0.3, 0.3, s(y) - 0.7 - z + 0.3), (x, y, (z + s(y) - 0.7) / 2), "timber_v", 0.03)
    # railings
    xr = Wd / 2 - 0.15
    npost = 9
    for sx in (-1, 1):
        for i in range(npost):
            y = -Lh + 0.4 + (2 * Lh - 0.8) * i / (npost - 1)
            hgt = 2.0 if i in (0, npost - 1) else 1.7
            kw.box((0.36, 0.36, hgt + 0.3), (sx * xr, y, s(y) + hgt / 2 - 0.15), "timber_v", 0.06)
            kw.lathe([(0.26, 0.0), (0.26, 0.1), (0.0, 0.32)], 4, "oak", at=(sx * xr, y, s(y) + hgt + 0.0), rot=math.pi / 4)
        rail = [(sx * xr, y, s(y) + 1.55) for y in [-Lh + 0.4 + (2 * Lh - 0.8) * i / 20 for i in range(21)]]
        kw.tube(rail, 0.17, "oak", sides=4, square=True)
        rail2 = [(sx * xr, y, s(y) + 0.75) for y in [-Lh + 0.4 + (2 * Lh - 0.8) * i / 20 for i in range(21)]]
        kw.tube(rail2, 0.1, "oak", sides=4, square=True)
        # X braces between posts
        for i in range(npost - 1):
            y0 = -Lh + 0.4 + (2 * Lh - 0.8) * i / (npost - 1)
            y1 = -Lh + 0.4 + (2 * Lh - 0.8) * (i + 1) / (npost - 1)
            kw.beam((sx * xr, y0 + 0.2, s(y0) + 0.75), (sx * xr, y1 - 0.2, s(y1) + 1.45), 0.12, 0.1, (sx, 0, 0), "oak", 0.0)
    # stone abutments + steps at both ends
    for sy in (-1, 1):
        yA = sy * (Lh - 1.7)
        ks.box((Wd + 1.2, 3.4, zend - 0.3), (0, yA, (zend - 0.3) / 2), "stone", 0.15, seg=2)
        for sx in (-1, 1):
            ks.box((1.0, 3.6, zend + 0.2), (sx * (Wd / 2 + 0.6), yA, (zend + 0.2) / 2), "stone", 0.15, seg=2)
            ks.box((1.25, 1.25, 0.3), (sx * (Wd / 2 + 0.6), sy * (Lh - 0.6), zend + 0.35), "stone_warm", 0.08)
        for k, h in enumerate((zend * 2 / 3, zend / 3)):
            ks.box((Wd - 0.6, 0.85, h), (0, sy * (Lh + 0.42 + k * 0.85), h / 2), "flagstone", 0.08)
    b.tex_size = {"Wood": 1024, "Stone": 512}


BUILDERS = {
    "Building_Cottage_A": (build_cottage_a, 11),
    "Building_Cottage_B": (build_cottage_b, 12),
    "Building_Cottage_C": (build_cottage_c, 13),
    "Building_Shed": (build_shed, 14),
    "Building_Greenhouse": (build_greenhouse, 15),
    "Building_Well": (build_well, 16),
    "Building_Beehives": (build_beehives, 17),
    "Building_HayBarn": (build_haybarn, 18),
    "Building_Windmill": (build_windmill, 19),
    "Building_Watermill": (build_watermill, 20),
    "Building_Footbridge": (build_footbridge, 21),
}


# ---------------------------------------------------------------------------
# Assembly: objects, bake, pivots, export
# ---------------------------------------------------------------------------

def bake_object(obj, out_name, size, others):
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=2.5 / size, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(out_name, size, size, alpha=False)
    img.colorspace_settings.name = "sRGB"
    for m in obj.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 2 if FAST else 10
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    sc.render.bake.margin = 6
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    hidden = []
    for o in others:
        if o.name.split(".")[0] in ("Glass", "Petals"):
            o.hide_render = True
            hidden.append(o)
    bpy.ops.object.bake(type="EMIT")
    for o in hidden:
        o.hide_render = False
    path = tex(out_name + ".png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    obj.data.materials.clear()
    for p in obj.data.polygons:
        p.material_index = 0
    obj.data.materials.append(tex_material(out_name, path, alpha=False, rough=0.85))


def assemble(name):
    fn, seed = BUILDERS[name]
    b = Building(name, seed)
    fn(b)
    objs = []
    for kname, kit in b.kits.items():
        if kname == "Glass":
            continue
        objs.append(kit.to_object(kname))
    if b.glass:
        g = b.kits["Glass"].to_object("Glass")
        g.data.materials.clear()
        select_only(g)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=6.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        g.data.materials.append(tex_material("building_glass", tex("building_glass.png"), alpha=True, rough=0.1))
        objs.append(g)
    if b.mb is not None:
        p = b.mb.build("Petals", merge=False)
        p.data.materials.append(tex_material("building_flowerbox", tex("building_flowerbox.png"), alpha=True, rough=0.8))
        objs.append(p)
    # centre: bottom at z = 0, XY bbox centre at the origin
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for v in o.data.vertices:
            lo = Vector(map(min, lo, v.co))
            hi = Vector(map(max, hi, v.co))
    off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in objs:
        o.data.transform(Matrix.Translation(-off))
        o.data.update()
    # bake
    base = name.lower().replace("building_", "building_")
    for o in objs:
        if o.name in ("Glass", "Petals"):
            continue
        size = b.tex_size.get(o.name, 512)
        if FAST:
            size = min(size, 256)
        bake_object(o, "%s_%s" % (base, o.name.lower()), size, objs)
    # pivots (spinning parts): object origin at the hub
    for oname, piv in b.pivots.items():
        o = next(x for x in objs if x.name == oname)
        hubp = piv - off
        o.data.transform(Matrix.Translation(-hubp))
        o.location = hubp
    return objs, {k: (v - off) for k, v in b.pivots.items()}


def export_asset(name, objs):
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.context.scene.name = name
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_normals=True, export_texcoords=True, export_materials="EXPORT",
                              export_image_format="AUTO", export_animations=False, export_cameras=False,
                              export_lights=False)
    return path


def glb_path(name):
    return os.path.join(OUT_DIR, name + ".glb")


def verify(names):
    rows = []
    for name in names:
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=glb_path(name))
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        parts = []
        total = 0
        for o in meshes:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
            mats = [m for m in o.data.materials if m]
            imgs = []
            for m in mats:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        imgs.append("%dpx" % n.image.size[0])
            t = tri_count(o)
            total += t
            extra = ""
            if o.location.length > 1e-4:
                extra = " origin=(%.2f,%.2f,%.2f)" % tuple(o.location)
            parts.append("%s %d tris %dmat %s%s" % (o.name, t, len(mats), ",".join(imgs) or "NOTEX", extra))
        size = hi - lo
        rows.append((name, size, lo, hi, total, os.path.getsize(glb_path(name)), parts))
    print()
    for name, size, lo, hi, total, fsize, parts in rows:
        print("%-22s %5.1f x %5.1f x %5.1f minZ %+.3f ctr(%+.2f,%+.2f) %6d tris %5.0fKB | %s" % (
            name, size.x, size.y, size.z, lo.z, (lo.x + hi.x) / 2, (lo.y + hi.y) / 2, total, fsize / 1024, "; ".join(parts)))
    return rows


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

def import_at(name, x, y=0.0, yaw=0.0, folder=None):
    before = set(bpy.data.objects)
    path = os.path.join(folder, name + ".glb") if folder else glb_path(name)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    if folder:
        emulate_roblox(new)
    else:
        # our flower cards are explicit double-sided pairs; Cycles skips the coincident
        # copy when back faces are made transparent, so only drop their shadows here
        for o in new:
            if o.name.split(".")[0] in ("Petals", "Glass"):
                o.visible_shadow = False
    for o in new:
        if o.parent is None:
            R = Matrix.Rotation(yaw, 4, "Z")
            o.matrix_world = Matrix.Translation((x, y, 0)) @ R @ o.matrix_world
    return new


def figure(x, y):
    """5-stud figure-height marker (simple capsule-ish person stand-in)."""
    k = Kit("Figure")
    k.cyl(0.55, 3.2, (x, y, 0), "trim_white", sides=10)
    k.lathe([(0.0, 0.0), (0.6, 0.3), (0.65, 0.9), (0.6, 1.5), (0.0, 1.8)], 10, "trim_white", at=(x, y, 3.2))
    o = k.to_object("Figure")
    o.data.materials.clear()
    m = bpy.data.materials.new("fig")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.25, 0.2, 1)
    o.data.materials.append(m)


def preview(kind):
    clear_scene()
    trees = os.path.join(ROOT, "Trees")
    if kind == "lineup":
        setup_preview_scene((1800, 900), 12 if FAST else 24)
        back = [("Building_Windmill", -50), ("Building_Watermill", -24), ("Building_HayBarn", 2), ("Building_Greenhouse", 25),
                ("Building_Footbridge", 49)]
        for n, x in back:
            import_at(n, x, 40, yaw=(math.pi / 2 if n == "Building_Footbridge" else 0.0))
        front = [("Building_Cottage_A", -44), ("Building_Cottage_B", -21), ("Building_Cottage_C", 1),
                 ("Building_Shed", 19), ("Building_Well", 31), ("Building_Beehives", 43)]
        for n, x in front:
            import_at(n, x, 0)
        figure(-32.5, -7)
        import_at("Tree_Broadleaf_A", -66, 52, folder=trees)
        import_at("Tree_Oak_Large", 64, 58, folder=trees)
        render(os.path.join(PREV, "buildings_lineup.png"), (0, -100, 74), (0, 18, 2), 30)
    elif kind == "closeup":
        setup_preview_scene((1600, 900), 32)
        for n, x in (("Building_Cottage_A", -23), ("Building_Cottage_B", 0), ("Building_Cottage_C", 22)):
            import_at(n, x, 0)
        figure(-11.5, -8)
        import_at("Tree_Broadleaf_B", -40, 14, folder=trees)
        render(os.path.join(PREV, "buildings_closeup.png"), (8, -62, 17), (0, 0, 7.0), 40)
    elif kind == "mills":
        setup_preview_scene((1600, 900), 32)
        import_at("Building_Windmill", -18, 4)
        import_at("Building_Watermill", 6, 0, yaw=-0.5)
        import_at("Building_Footbridge", 26, 6, yaw=0.9)
        figure(-6, -10)
        render(os.path.join(PREV, "buildings_mills.png"), (0, -62, 16), (2, 0, 11), 38)
    elif kind == "small":
        setup_preview_scene((1600, 800), 32)
        for n, x in (("Building_Shed", -21), ("Building_Well", -11), ("Building_Beehives", -2), ("Building_Greenhouse", 12)):
            import_at(n, x, 0)
        figure(-15.5, -4)
        render(os.path.join(PREV, "buildings_small.png"), (-3, -34, 10), (-3, 0, 3.2), 42)
    elif kind == "barn":
        setup_preview_scene((1400, 800), 32)
        import_at("Building_HayBarn", 0, 0, yaw=0.35)
        figure(-6, -10)
        render(os.path.join(PREV, "buildings_barn.png"), (0, -36, 9), (0, 0, 6.5), 40)


# ---------------------------------------------------------------------------

def main():
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
    names = [n for n in BUILDERS if not only or n in only]
    if "--no-textures" not in args:
        subprocess.check_call(["python3", os.path.join(HERE, "building_textures.py")])
    if "--no-export" not in args:
        for name in names:
            clear_scene()
            objs, piv = assemble(name)
            path = export_asset(name, objs)
            print("exported", path, [(o.name, tri_count(o)) for o in objs], piv)
    if "--no-verify" not in args:
        verify(names)
    if "--no-preview" not in args:
        os.makedirs(PREV, exist_ok=True)
        kinds = ["lineup", "closeup"]
        if "--previews" in args:
            kinds = args[args.index("--previews") + 1].split(",")
        for kind in kinds:
            preview(kind)


if __name__ == "__main__":
    main()
