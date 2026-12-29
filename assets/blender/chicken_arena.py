"""The western arena round the chicken run: a gate like the farms' with a hanging sign, two towers, covered stands, a judges' box and a fence.

    python assets/blender/chicken_arena.py                     # bake, export, check, previews
    python assets/blender/chicken_arena.py --draft             # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview  --shots above,gate

Writes assets/Props/FarmPack_ChickenArena.glb and its two textures. How packs work is in decor_pack.py. Fronts face -Y, towards the track:
  Prop_ArenaGate     the farm gate's own posts, beam and board (plot_gate.py), with CHICKEN RUN and the arrow's rooster on it
  Prop_ArenaTower    beside it, twice
  Prop_ArenaFence    one length, FENCE between the middles of its posts; its own post is at -X
  Prop_ArenaStand    a bay of three benches under a roof; Prop_ArenaBend is the same for the bends, wider at the back
  Prop_ArenaFrame    the posts between two bays; Prop_ArenaEnd the same with a boarded side, at both ends of the stands
  Prop_ArenaBox      the judges' box, on top of the frames of the middle bay
Where they go is in src/shared/Config/TrainingLayout.luau (ARENA_...); the preview reads its numbers from there and repeats the sums of
arena(). What players bump into is made of plain boxes in src/server/World/ChickenArena.luau, so keep ROWS and the sizes the same.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

import decor_pack as D
import bull_ring as BR
import chicken_run_sign as CR
import plot_gate as PG
from decor_pack import sol

T, R = Matrix.Translation, Matrix.Rotation

N = BR.number
HALF, TURN_R = N("STRAIGHT") / 2, N("TURN_RADIUS")
INNER = N("ARENA_OFFSET")                                          # front of the stands and the fence, from the middle of the track
BAY, BENDS, RAILS = N("ARENA_BAY"), int(N("ARENA_BENDS")), int(N("ARENA_RAILS"))
GATE_X, GATE_Z, TOWER = N("ARENA_GATE_X"), N("ARENA_GATE_Z"), N("ARENA_TOWER")
DEEP = 7.5                                                         # of the stands
ROWS = ((1.3, 1.7), (2.6, 3.8), (3.9, 5.9))                        # benches: height, how far back
FENCE = 2 * (TURN_R + INNER) * math.sin(math.pi / 4 / RAILS)
BEND = 2 * (TURN_R + INNER) * math.sin(math.pi / 4 / BENDS)        # between two frames in a bend, at the front
BEND_BACK = BEND * (TURN_R + INNER + DEEP) / (TURN_R + INNER)

D.B.PAINTS.update({"Eyes": sol((255, 253, 248), (255, 253, 248)), "Pupils": sol((38, 28, 34), (38, 28, 34))})
PG.BOARD = (15.6, 0.36, 3.7)                                       # longer than a farm's, for a longer name


def fan2(k, w, y, z, r):
    for x in (-w / 4, w / 4):
        BR.fan(k, x, y, z, r, 0.4, 8)


def ArenaGate(s, rng):
    for part, sx in (("PostL", -1), ("PostR", 1)):
        PG.post(s, rng, part, sx)
    PG.beam(s, rng)
    PG.sign(s, rng)
    k = s("Letters")
    wide = {w: sum(PG.SHAPES[c]["w"] for c in w) for w in ("CHICKEN", "RUN")}
    whole = wide["CHICKEN"] + 0.45 + wide["RUN"]
    h = (PG.BOARD[0] - 1.0) / whole
    start = len(k.bm.faces)
    for side in (0, math.pi):
        x = -whole / 2
        for word in ("CHICKEN", "RUN"):
            for c in word:
                M = R(side, 4, "Z") @ T((x * h, -PG.BOARD[1] / 2 + 0.005, PG.BOARD_Z - h / 2)) @ Matrix.Diagonal((h, 1.35, h, 1))
                D.moved(k, M, lambda kit: PG.letter(kit, PG.SHAPES[c]["rings"], (0, 0, 0)))
                x += PG.SHAPES[c]["w"]
            x += 0.45
    k.bm.faces.ensure_lookup_table()
    red = k.mi("ps_red")
    for f in list(k.bm.faces)[start:]:
        f.material_index = red
    CR.FOOT, CR.SCALE = PG.BEAM_Z + 1.05, 1.55
    CR.rooster(s)


def ArenaTower(s, rng):
    k = s("Body")
    c = 2.6
    for x in (-c, c):
        for y in (-c, c):
            k.box((1.2, 1.2, 0.7), (x, y, 0.35), "foot_a", 0.12, 2)
            k.box((0.8, 0.8, 15.9), (x, y, 8.5), "timber_v", 0.07)
    for i in range(4):
        M = R(i * math.pi / 2, 4, "Z")
        k.box((4.5, 0.3, 7.7), (0, -c, 4.95), "booth_red", 0.03, M=M)
        for z in (1.15, 8.8):
            k.box((4.5, 0.62, 0.55), (0, -c, z), "trim_cream", 0.05, M=M)
        for a in (1, -1):
            k.beam(M @ Vector((-a * 2.05, -c - 0.24 - 0.02 * a, 1.5)), M @ Vector((a * 2.05, -c - 0.24 - 0.02 * a, 8.45)), 0.46, 0.16, M.to_3x3() @ Vector((0, -1, 0)), "trim_cream", 0.03)
        # the lookout's railing, and braces under its floor and its roof
        k.box((5.2, 0.24, 0.42), (0, -c - 0.42, 12.75), "trim_cream", 0.05, M=M)
        k.box((5.2, 0.16, 0.34), (0, -c - 0.42, 11.5), "ring_oak", 0.03, M=M)
        for q in (-1, 1):
            k.beam(M @ Vector((q * 2.3, -c, 14.6)), M @ Vector((q * 0.9, -c, 16.0)), 0.34, 0.3, M.to_3x3() @ Vector((0, -1, 0)), "timber", 0.03)
        k.box((5.2, 0.6, 0.6), (0, -c, 16.15), "timber", 0.05, M=M)
        if i % 2 == 0:
            D.moved(k, M, lambda q: BR.fan(q, 0, -c - 0.52, 12.6, 2.0, 0.3, 10))
    k.box((6.9, 6.9, 0.36), (0, 0, 9.55), "ring_oak", 0.06)
    k.box((6.5, 6.5, 0.3), (0, 0, 9.24), "timber", 0.05)
    # a hipped roof with a small kick at its eaves
    rows = [[(a * h, b * h, z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for h, z in ((4.2, 16.35), (4.25, 16.62), (2.6, 18.5), (0.16, 21.6))]
    k.loft(rows, "shingle_teal")
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        k.tube([(a * 4.25, b * 4.25, 16.66), (a * 2.6, b * 2.6, 18.55), (a * 0.12, b * 0.12, 21.66)], 0.15, "timber", 6)
    BR.pennant(k, 0, 0, 21.4, 26.2, "flag_red", 1)


def ArenaFence(s, rng):
    k, a = s("Body"), FENCE / 2
    BR.post(k, -a)
    BR.planks(k, rng, -a, a)
    for x in (-FENCE / 4 + 0.1, FENCE / 4 + 0.1):
        BR.fan(k, x, 0, 3.66, 1.7, 0.46, 8)


def bay(s, rng, w, back):
    k = s("Body")
    at = lambda y: w + (back - w) * y / DEEP                       # how wide it is, y from the front
    def plank(y0, y1, z0, z1, key, bevel=0.0):
        a, b = at(y0) / 2, at(y1) / 2
        k.loft([[(q * a, y0, z0), (q * b, y1, z0), (q * b, y1, z1), (q * a, y0, z1)] for q in (-1, 1)], key, bevel=bevel)
    for i, (z, y) in enumerate(ROWS):
        plank(y - 0.62, y + 0.62, z - 0.12, z + 0.12, "ring_oak", 0.03)
        plank(y - 0.74, y - 0.55, z - 0.34, z + 0.09, "flag_red" if i % 2 == 0 else "trim_cream", 0.03)
        if i:
            plank(y - 1.5, y - 0.6, z - 1.4, z - 1.2, "deck", 0.03)
        for q in (-1, 1):
            k.box((0.34, 0.5, z - 0.1), (q * w * 0.24, y, z / 2 - 0.05), "timber_v", 0.04)
    plank(DEEP - 0.28, DEEP - 0.06, 0.25, 6.4, "booth_red")
    plank(DEEP - 0.42, DEEP + 0.06, 6.3, 6.62, "trim_cream", 0.05)
    plank(DEEP - 0.36, DEEP, 3.0, 3.3, "trim_cream", 0.03)
    # beams along the front and the back, bunting, and the roof
    plank(-0.3, 0.3, 10.3, 10.95, "timber", 0.05)
    plank(DEEP - 0.3, DEEP + 0.3, 12.85, 13.45, "timber", 0.05)
    fan2(k, w, -0.3, 10.35, w / 4 * 0.84)
    lo, hi, run = -1.4, DEEP + 1.2, 13.5 - 10.95
    z = lambda y: 10.98 + run * y / DEEP
    a, b = at(lo) / 2, at(hi) / 2
    k.loft([[(q * a, lo, z(lo)), (q * b, hi, z(hi)), (q * b, hi, z(hi) + 0.32), (q * a, lo, z(lo) + 0.32)] for q in (-1, 1)], "shingle_teal")
    a = at(lo - 0.1) / 2
    k.loft([[(q * a, lo - 0.16, z(lo) - 0.22), (q * a, lo + 0.04, z(lo) - 0.22), (q * a, lo + 0.04, z(lo) + 0.4), (q * a, lo - 0.16, z(lo) + 0.4)] for q in (-1, 1)], "trim_cream", bevel=0.04)


def frame(s, rng):
    k = s("Body")
    for y, h in ((0, 10.9), (DEEP, 13.4)):
        k.box((1.1, 1.1, 0.5), (0, y, 0.25), "foot_a", 0.1, 2)
        k.box((0.8, 0.8, h - 0.3), (0, y, h / 2 + 0.15), "timber_v", 0.07)
        k.box((0.9, 0.9, 0.3), (0, y, 1.5 if y == 0 else 7.6), "steel_d", 0.03)
    k.beam((0, 0.4, 10.6), (0, DEEP - 0.4, 12.85), 0.44, 0.44, (1, 0, 0), "timber", 0.05)
    k.beam((0, 0.3, 8.6), (0, 2.1, 11.0), 0.36, 0.34, (1, 0, 0), "timber", 0.04)
    k.beam((0, DEEP - 0.3, 10.0), (0, DEEP - 2.3, 12.2), 0.36, 0.34, (1, 0, 0), "timber", 0.04)
    k.beam((0, 0.4, 0.5), (0, DEEP - 0.4, 0.5), 0.4, 0.36, (1, 0, 0), "timber", 0.04)


def ArenaEnd(s, rng):
    frame(s, rng)
    k = s("Body")
    k.prism([(0.35, 0.3), (DEEP - 0.35, 0.3), (DEEP - 0.35, 6.3), (0.35, 3.2)], -0.12, 0.12, "booth_red", axis="X")
    k.beam((0, 0.3, 3.25), (0, DEEP - 0.3, 6.4), 0.34, 0.44, (1, 0, 0), "trim_cream", 0.05)


def ArenaBox(s, rng):
    k, w, y0, y1, z = s("Body"), BAY / 2, 0.1, 6.9, 14.9
    for x in (-w, w):
        for y in (y0, y1):
            low = 11.2 if y == y0 else 13.4
            k.box((0.7, 0.7, 20.7 - low), (x, y, (20.7 + low) / 2), "timber_v", 0.06)
    k.box((BAY + 1.7, y1 - y0 + 1.7, 0.34), (0, (y0 + y1) / 2, z), "deck", 0.05)
    k.box((BAY + 1.8, 0.26, 0.6), (0, y0 - 0.88, z - 0.12), "trim_cream", 0.05)
    k.box((BAY - 0.6, 0.26, 2.5), (0, y0, z + 1.4), "booth_red", 0.03)
    k.box((BAY - 0.6, 0.26, 2.5), (0, y1, z + 1.4), "booth_red", 0.03)
    for x in (-w, w):
        k.box((0.26, y1 - y0 - 0.6, 2.5), (x, (y0 + y1) / 2, z + 1.4), "booth_red", 0.03)
        k.box((0.6, y1 - y0 - 0.5, 0.26), (x, (y0 + y1) / 2, z + 2.74), "trim_cream", 0.05)
        BR.speaker(k, x + math.copysign(0.75, x), y0 - 0.2, z + 3.6, math.copysign(1, x))
    k.box((BAY - 0.4, 0.9, 0.26), (0, y0 - 0.1, z + 2.74), "ring_oak", 0.05)
    k.box((BAY - 0.4, 0.6, 0.26), (0, y1, z + 2.74), "trim_cream", 0.05)
    fan2(k, BAY - 0.5, y0 - 0.14, z + 2.58, 2.0)
    # the roof's ridge runs from front to back, so its gable looks at the track
    e, top, eave, a, b = w + 1.5, 24.9, 20.5, y0 - 1.3, y1 + 1.2
    for y in (y0, y1):
        k.box((BAY + 0.7, 0.5, 0.5), (0, y, 20.45), "timber", 0.05)
        k.prism([(-w - 0.1, 20.7), (w + 0.1, 20.7), (0, top - 0.55)], y - 0.13, y + 0.13, "trim_cream", axis="Y")
    k.prism(BR.star(1.15, z=22.1), y0 - 0.42, y0 - 0.12, "gold", axis="Y", bevel=0.04)
    for q in (-1, 1):
        k.loft([[(q * e, y, eave), (0, y, top), (0, y, top + 0.36), (q * e, y, eave + 0.32)] for y in (a, b)], "shingle_teal")
        for y in (a, b):
            k.beam((q * (e + 0.05), y, eave + 0.1), (0, y, top + 0.12), 0.2, 0.62, (0, 1, 0), "trim_cream", 0.04)
    k.tube([(0, a - 0.1, top + 0.36), (0, b + 0.1, top + 0.36)], 0.2, "timber", 8)
    BR.pennant(k, 0, (y0 + y1) / 2, top + 0.2, top + 5.4, "flag_blue", 1)


ArenaStand = lambda s, rng: bay(s, rng, BAY, BAY)
ArenaBend = lambda s, rng: bay(s, rng, BEND, BEND_BACK)
SIZES = {"ArenaGate": (28.7, 6.0, 20.6), "ArenaTower": (9.0, 9.0, 26.7), "ArenaFence": (FENCE + 1.1, 1.2, 5.0), "ArenaStand": (BAY + 0.2, 17.6, 14.6),
         "ArenaBend": (BEND_BACK + 0.8, 17.6, 14.6), "ArenaFrame": (1.2, 16.4, 13.6), "ArenaEnd": (1.2, 16.4, 13.6), "ArenaBox": (15.4, 16.6, 30.8)}
PACK = D.Pack("ChickenArena", {"chicken_arena_gate": {"ArenaGate": ArenaGate, "ArenaTower": ArenaTower, "ArenaBox": ArenaBox},
                               "chicken_arena_stands": {"ArenaStand": ArenaStand, "ArenaBend": ArenaBend, "ArenaFrame": frame, "ArenaEnd": ArenaEnd, "ArenaFence": ArenaFence}},
              SIZES, {}, {}, {"Letters": 0.5, "Rooster": 2.2, "ArenaFence": 1.3}, more=1.0, prefix="Prop_", folder="Props", gap=4.0)


# ---------------------------------------------------------------------------
# The whole of it, laid out as the game does. The track's (x, z) is Blender's (-x, z).
# ---------------------------------------------------------------------------
def on_oval(s, off):
    """+X along the way round, +Y outwards."""
    turn = math.pi * TURN_R
    s %= 4 * HALF + 2 * turn
    if s < HALF:
        x, z, a = s, -TURN_R - off, 0
    elif s < HALF + turn:
        a = (s - HALF) / TURN_R
        x, z = HALF + math.sin(a) * (TURN_R + off), -math.cos(a) * (TURN_R + off)
    elif s < 3 * HALF + turn:
        x, z, a = HALF - (s - HALF - turn), TURN_R + off, math.pi
    elif s < 3 * HALF + 2 * turn:
        a = math.pi + (s - 3 * HALF - turn) / TURN_R
        x, z = -HALF + math.sin(a) * (TURN_R + off), -math.cos(a) * (TURN_R + off)
    else:
        x, z, a = s - 4 * HALF - 2 * turn, -TURN_R - off, 0
    return T((-x, z, 0)) @ R(math.pi - a, 4, "Z")


def places():
    """[(model, matrix)], the same sums as TrainingLayout.arena()."""
    out, turn = [], math.pi * TURN_R
    joints = [HALF + turn / 2 + turn / 2 * i / BENDS for i in range(BENDS)]
    bays = round(2 * HALF / BAY)
    joints += [HALF + turn + BAY * i for i in range(bays)] + [3 * HALF + turn + turn / 2 * i / BENDS for i in range(BENDS + 1)]
    for i, s in enumerate(joints):
        out.append(("ArenaEnd" if i in (0, len(joints) - 1) else "ArenaFrame", on_oval(s, INNER)))
        if i < len(joints) - 1:
            straight = BENDS <= i < BENDS + bays
            M = on_oval((s + joints[i + 1]) / 2, INNER)
            if not straight:                                       # a bay goes straight from frame to frame
                M = M @ T((0, -(TURN_R + INNER) * (1 - math.cos(math.pi / 4 / BENDS)), 0))
            out.append(("ArenaStand" if straight else "ArenaBend", M))
    out.append(("ArenaBox", on_oval(2 * HALF + turn, INNER)))
    def fence(p, q):
        """From p to q, its own post at p."""
        c, d = (p + q) / 2, q - p
        out.append(("ArenaFence", T((-c.x, c.y, 0)) @ R(math.atan2(d.y, -d.x), 4, "Z")))
    r = TURN_R + INNER
    for side in (1, -1):
        rim = [Vector((side * (HALF + math.sin(math.pi / 2 * i / RAILS) * r), -math.cos(math.pi / 2 * i / RAILS) * r)) for i in range(RAILS + 1)]
        for a, b in zip(rim, rim[1:]):
            fence(a, b)
        # from the corner to the tower; the last length ends inside it
        way = (Vector((GATE_X + side * TOWER, GATE_Z)) - rim[0])
        n = int((way.length - 2.0) / FENCE + 0.5)
        way.normalize()
        for i in range(n):
            fence(rim[0] + way * FENCE * (i + 1), rim[0] + way * FENCE * i)
        out.append(("ArenaTower", T((-(GATE_X + side * TOWER), GATE_Z, 0)) @ R(math.pi if side > 0 else 0, 4, "Z")))
    out.append(("ArenaGate", T((-GATE_X, GATE_Z, 0))))
    return out


def arena():
    """Everything as Blender objects, with the track, its rails, the coop and the start arch."""
    bpy.ops.import_scene.gltf(filepath=PACK.out)
    bpy.context.view_layer.update()
    parts = {}
    for o in [o for o in bpy.data.objects if "__" in o.name]:
        parts.setdefault(o.name.split("__")[0][5:], []).append(o)
    # models stand in a row along X in the file
    row, x = {}, 0.0
    for n in sorted(SIZES, key=lambda n: "Prop_" + n):
        x += SIZES[n][0] / 2
        row[n] = x
        x += SIZES[n][0] / 2 + D.GAP
    for n, M in places():
        for o in parts[n]:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = M @ T((-row[n], 0, 0)) @ o.matrix_world
    for os_ in parts.values():
        for o in os_:
            bpy.data.objects.remove(o)
    training = os.path.join(D.SA.ROOT, "World1", "W1Pack_Training.glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=training)
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    rails = []
    for off in (N("RAIL_OFFSET"), -N("RAIL_OFFSET")):
        around, tt, turn = 4 * HALF + 2 * math.pi * (TURN_R + off), math.pi * (TURN_R + off), math.pi * TURN_R
        count = round(around / 8)
        for i in range(count):
            d = (i + 0.5) * around / count
            s = (d if d < HALF else HALF + (d - HALF) / (TURN_R + off) * TURN_R if d < HALF + tt else d - tt + turn if d < 3 * HALF + tt
                 else 3 * HALF + turn + (d - 3 * HALF - tt) / (TURN_R + off) * TURN_R if d < 3 * HALF + 2 * tt else d - around + 4 * HALF + 2 * turn)
            if off < 0 or not 4 < 4 * HALF + 2 * turn - s < 24:
                rails.append(on_oval(s, off))
    for name, spots in (("Rail", rails), ("ArchSpeed", [T((0, -TURN_R, 0)) @ R(math.pi / 2, 4, "Z")]), ("Coop", [T((19, -TURN_R - 18, 0))])):
        got = [o for o in new if o.type == "MESH" and o.name.startswith("W1_Train_%s__" % name)]
        pts = [o.matrix_world @ Vector(c) for o in got for c in o.bound_box]
        mid = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in (0, 1)]
        for o in got:
            for M in spots:
                c = o.copy()
                bpy.context.scene.collection.objects.link(c)
                c.matrix_world = M @ T((-mid[0], -mid[1], 0)) @ o.matrix_world
    for o in new:
        bpy.data.objects.remove(o)
    n, length = 96, 4 * HALF + 2 * math.pi * TURN_R
    me = bpy.data.meshes.new("track")
    me.from_pydata([tuple(on_oval(length * i / n, off) @ Vector((0, 0, 0.05))) for i in range(n) for off in (-9.5, 9.5)], [],
                   [(2 * i, 2 * i + 1, 2 * ((i + 1) % n) + 1, 2 * ((i + 1) % n)) for i in range(n)])
    m = bpy.data.materials.new("dirt")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = D.srgb((206, 172, 124))
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("track", me))
    D.B.figure(-GATE_X + 4, GATE_Z - 9)


SHOTS = {"above": ((-66, -168, 88), (2, -4, 0), 37), "gate": ((16, -102, 7.5), (9, -40, 10), 30), "inside": ((26, -34, 9), (-14, 30, 8), 24), "stand": ((-12, 24, 7), (6, 50, 9), 26)}


def previews(pack):
    want = sys.argv[sys.argv.index("--shots") + 1].split(",") if "--shots" in sys.argv else SHOTS
    for name in want:
        D.scene((1600, 900), 24)
        arena()
        D.shot("chicken_arena_" + name, *SHOTS[name])


if __name__ == "__main__":
    PACK.main(previews)
    if "--no-export" not in sys.argv:                              # for ARENA_SHIFT in TrainingLayout.luau: Assets.spawn puts the middle of a model's box on the spot
        for n in sorted(SIZES):
            D.SA.clear_scene()
            pts = [v.co for o in PACK.model(n).values() for v in o.data.vertices]
            print("SHIFT %-11s x %.3f  y %.3f" % (n, *[(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in (0, 1)]))
