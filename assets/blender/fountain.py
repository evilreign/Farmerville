"""The grand fountain in the middle of the market: assets/Props/Market_Fountain_Grand.glb.

    python assets/blender/fountain.py [--size 2048] [--samples 16] [--no-bake] [--no-export]
    ... --bake Basin,Tower   only paints those pictures (they are kept in FOUNTAIN_TEX); --bake "" uses the kept ones for all

Needs bpy, numpy and pillow. 1 unit = 1 stud, origin on the ground in the middle, front -Y.

Four marble horses with gilded manes rear out of a scalloped limestone basin with a glazed tile band. Bulls' heads pour into
shells between them, two bowls spill over above, and a golden rooster crows on top. The horses, bulls and rooster are the game's
own animals (assets/Animals), posed with their rigs.

The fountain repeats round its middle, so only one eighth or one fourth of each piece is on the pictures and the copies share it.
That is where the sharpness comes from: Ring pieces carry `mult`, how often they repeat. Every mesh is unwrapped, and colour (with
shade in the hollows), normals and shine are baked from the paints below. The water that falls is made in the game
(src/client/Fountain.luau) from the numbers in WATER, so keep the two in step.
"""
import math
import os
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(ASSETS, "Props", "Market_Fountain_Grand.glb")
TEX = os.environ.get("FOUNTAIN_TEX", "/tmp/fountain_tex")
TAU = 2 * math.pi
rad = math.radians
T, R = Matrix.Translation, Matrix.Rotation

R0 = 10.4  # the basin wall's middle
FLOOR, BASIN = 1.15, 2.45  # the mosaic, and the water over it
BOWL1, BOWL2 = 9.72, 13.62  # the still water in the two bowls
PIER = 22.5  # the piers stand here and every 45 degrees on


def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


# ---------------------------------------------------------------------------
# Shapes. Each returns a bmesh with a UV layer; faces carry the index of their paint.
# ---------------------------------------------------------------------------
KINDS = ["stone", "blocks", "marble", "tile", "gold", "bronze", "leaf", "pink", "white", "yellow", "purple", "rock", "ruby", "gem"]


def new():
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bm.loops.layers.uv.new("Art")
    return bm


def rounded(pts, r=0.05, seg=1):
    """A profile with its corners rounded off, so that every edge catches the light."""
    pts = [Vector(p) for p in pts]
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = a - b, c - b
        k = min(r, u.length * 0.45, v.length * 0.45)
        if u.length < 1e-6 or v.length < 1e-6 or u.angle(v, math.pi) > rad(160):
            out.append(b)
            continue
        p, q = b + u.normalized() * k, b + v.normalized() * k
        for i in range(seg + 1):
            t = i / seg
            out.append(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t)
    return out + [pts[-1]]


def ring(profile, segs, mult=8, start=0.0, bend=None, kind="stone", kinds=None, round_=0.05, scale_uv=1.0):
    """One `mult`-th of a surface of revolution about Z. bend(angle, r, z, i) gives r; kinds = {profile span: kind}."""
    prof = rounded(profile, round_) if round_ else [Vector(p) for p in profile]
    bm = new()
    uvl, art = bm.loops.layers.uv["UVMap"], bm.loops.layers.uv["Art"]
    mid = max(p.x for p in prof)
    lens = [0.0]
    for a, b in zip(prof, prof[1:]):
        lens.append(lens[-1] + (b - a).length)
    grid = []
    for k in range(segs + 1):
        th = start + TAU / mult * k / segs
        row = []
        for p in prof:
            r = bend(th, p.x, p.y) if bend else p.x
            row.append(bm.verts.new((r * math.cos(th), r * math.sin(th), p.y)))
        grid.append(row)
    for k in range(segs):
        for i in range(len(prof) - 1):
            vs = [grid[k][i], grid[k + 1][i], grid[k + 1][i + 1], grid[k][i + 1]]
            f = bm.faces.new(vs)
            kk = kind
            zm = (prof[i] + prof[i + 1]) / 2
            for (x0, x1, z0, z1, *inside), name in (kinds or {}).items():  # a fifth value: only where the profile runs inwards
                if x0 <= zm.x <= x1 and z0 <= zm.y <= z1 and not (inside and prof[i + 1].x >= prof[i].x):
                    kk = name
            f.material_index = KINDS.index(kk)
            for l, (a, b) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                l[uvl].uv = (TAU / mult * a / segs * mid * scale_uv, lens[b])
                l[art].uv = (a / segs, prof[b].y)
    return bm


def loft(rings, kind="stone", closed=True, caps=(True, True)):
    """A skin over rings of points."""
    bm = new()
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(vr[0])
    for a, b in zip(vr, vr[1:]):
        for k in range(n if closed else n - 1):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if caps[0]:
        bm.faces.new(vr[0][::-1])
    if caps[1]:
        bm.faces.new(vr[-1])
    paint(bm, kind)
    return bm


def paint(bm, kind):
    for f in bm.faces:
        f.material_index = KINDS.index(kind)
    return bm


def post(w, d, profile, corner=0.12, kind="stone", round_=0.04):
    """A rounded box that follows `profile` = (offset outwards, z)."""
    rings = []
    for off, z in rounded(profile, round_):
        hw, hd = w / 2 + off, d / 2 + off
        c = corner + max(off, 0) * 0.3
        pts = []
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for i in range(3):
                a = rad(a0 + 45 * i)
                pts.append((sx * (hw - c) + math.cos(a) * c, sy * (hd - c) + math.sin(a) * c, z))
        rings.append(pts)
    return loft(rings, kind)


def frames(pts):
    """Frames that turn as little as possible along a curve."""
    out, a = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if a is None:
            a = d.orthogonal()
        a = (a - d * a.dot(d)).normalized()
        out.append((d, a, d.cross(a)))
    return out


def tube(pts, radii, sides=8, kind="gold", side=None, flat=1.0, caps=True):
    """A tube; `side` = the direction of its width, `flat` = thickness over width."""
    pts = [Vector(p) for p in pts]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    rings = []
    for p, r, (d, a, b) in zip(pts, radii, frames(pts)):
        if side is not None:
            s = Vector(side)
            a = (s - d * s.dot(d)).normalized()
            b = d.cross(a)
        rings.append([p + a * math.cos(TAU * k / sides) * r + b * math.sin(TAU * k / sides) * r * flat for k in range(sides)])
    return loft(rings, kind, caps=(caps, caps))


def bez(a, b, c, d, n=8):
    a, b, c, d = map(Vector, (a, b, c, d))
    return [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3 for t in (i / n for i in range(n + 1))]


def ball(r, u=12, v=8, kind="gold", scale=(1, 1, 1)):
    bm = new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r, matrix=Matrix.Diagonal((*scale, 1)))
    return paint(bm, kind)


def gem(l, w, kind="gold"):
    """A grain: 5 sides, pointed at both ends, along +Z from the origin."""
    n = 4
    return loft([[(math.cos(TAU * k / n) * r * w, math.sin(TAU * k / n) * r * w * 0.8, z * l) for k in range(n)]
                 for r, z in ((0.25, 0), (1, 0.38), (0.12, 1))], kind)


def join(*bms):
    out = new()
    for bm in bms:
        me = bpy.data.meshes.new("j")
        bm.to_mesh(me)
        bm.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


def moved(bm, *ms):
    m = Matrix.Identity(4)
    for x in ms:
        m = m @ x
    bm.transform(m)
    return bm


def aim(d, up=(0, 0, 1)):
    """Turns +Z to `d`, with +X level."""
    d = Vector(d).normalized()
    x = Vector(up).cross(d)
    x = x.normalized() if x.length > 1e-4 else Vector((1, 0, 0))
    y = d.cross(x)
    return Matrix((x, y, d)).transposed().to_4x4()


def polar(r, deg, z=0.0):
    return Matrix.Translation((r * math.cos(rad(deg)), r * math.sin(rad(deg)), z)) @ R(rad(deg), 4, "Z")


def beads(r, z, n, size, bend=None, mult=8, start=0.0, kind="gold"):
    """One mult-th of a string of beads."""
    out = []
    for i in range(n):
        th = start + TAU / mult * (i + 0.5) / n
        rr = bend(th, r, z) if bend else r
        out.append(moved(ball(size, 5, 3, kind), T((rr * math.cos(th), rr * math.sin(th), z))))
    return join(*out)


def leaf_blade(length, width, curl=0.5, kind="gold", lobes=3, rows=7, thick=0.05):
    """An acanthus leaf: grows along +Z, its back to -X, the tip curling over to +X. Lobed edges and a raised middle."""
    bm = new()
    front, back = [], []
    for j in range(rows + 1):
        t = j / rows
        w = width * (math.sin(math.pi * min(t * 0.92 + 0.12, 1)) ** 0.7) * (0.8 + 0.2 * math.cos(TAU * lobes * t)) * 0.5
        ang = curl * 3.2 * t ** 2.6
        x = curl * length * 0.42 * t ** 3
        z = length * (t - 0.22 * curl * t ** 4)
        n = Vector((math.cos(ang), 0, math.sin(ang)))
        front.append([bm.verts.new(Vector((x, w * s, z)) + n * (thick * (1.6 if s == 0 else 0.9 if abs(s) < 0.6 else 0))) for s in (-1, -0.5, 0, 0.5, 1)])
        back.append([bm.verts.new(Vector((x, w * s, z)) - n * thick * 0.4) for s in (-0.96, 0, 0.96)])
    for a, b in zip(front, front[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    for a, b in zip(back, back[1:]):
        for i in range(2):
            bm.faces.new((a[i + 1], a[i], b[i], b[i + 1]))
    return paint(bm, kind)


def wheat(stem, ear, rows=5, kind="gold"):
    """One ear of wheat on its stalk along +Z, nodding towards +X."""
    pts = bez((0, 0, 0), (0, 0, stem * 0.6), (0.02, 0, stem), (ear * 0.35, 0, stem + ear * 0.95), 6)
    parts = [tube(pts, [0.045, 0.045, 0.042, 0.04, 0.035, 0.03, 0.02], 4, kind)]
    top = bez((0, 0, stem), (0.03, 0, stem + ear * 0.3), (ear * 0.12, 0, stem + ear * 0.65), (ear * 0.35, 0, stem + ear), rows)
    for j in range(rows):
        d = (top[j + 1] - top[j]).normalized()
        k = 1 - 0.45 * (j / rows) ** 2
        for s in (-1, 0, 1):
            lean = Vector((0.5 if s == 0 else 0.05, s * 0.6, 0))
            parts.append(moved(gem(ear * 0.3 * k, ear * 0.095 * k, kind), T(top[j] + Vector((0, s * 0.05 * ear, 0))), aim(d + lean)))
    parts.append(moved(gem(ear * 0.35, ear * 0.07, kind), T(top[-1]), aim(top[-1] - top[-2])))
    return join(*parts)


# ---------------------------------------------------------------------------
# The game's animals as statues
# ---------------------------------------------------------------------------

def statue(name, pose, keep=None, also=None):
    """An animal of the game in a pose: its rig, still posed, and its skin as a mesh. pose = {bone: degrees} about X, in order."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, "Animals", name + ".glb"))
    fresh = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in fresh if o.type == "ARMATURE")
    body = next(o for o in fresh if o.name.startswith("Body"))
    rig.animation_data_clear()
    for p in rig.pose.bones:
        p.matrix_basis.identity()
    for bone, turn in pose.items():
        turn = turn if isinstance(turn, tuple) else (turn, "X")
        bpy.context.view_layer.update()
        p = rig.pose.bones[bone]
        h = p.matrix.translation.copy()
        p.matrix = T(h) @ R(rad(turn[0]), 4, turn[1]) @ T(-h) @ p.matrix
    bpy.context.view_layer.update()
    names = [g.name for g in body.vertex_groups]
    weight = [{names[g.group]: g.weight for g in v.groups} for v in body.data.vertices]
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = new()
    src = bmesh.new()
    src.from_mesh(ev.data)
    src.transform(body.matrix_world)
    vs = [bm.verts.new(v.co) for v in src.verts]
    for f in src.faces:
        ids = [v.index for v in f.verts]
        if keep is None or all(keep(weight[i]) for i in ids):
            bm.faces.new([vs[i] for i in ids]).material_index = 1 if also and all(also(body.data.vertices[i].co, weight[i]) for i in ids) else 0
    src.free()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    turn = {p.name: rig.matrix_world @ p.matrix @ p.bone.matrix_local.inverted() for p in rig.pose.bones}
    rest = body.data.copy()
    for o in fresh:
        bpy.data.objects.remove(o)
    return bm, turn, rest


HORSE_POSE = dict(Hips=48, Spine=6, Chest=4, Neck=-10, Head=-30, Jaw=-14, LegBL_Upper=-22, LegBL_Lower=-22, LegBR_Upper=-44,
                  LegBR_Lower=-6, LegBR_Hoof=8, LegFL_Upper=30, LegFL_Lower=-95, LegFL_Hoof=-30, LegFR_Upper=8, LegFR_Lower=-80,
                  LegFR_Hoof=-35)


def horse():
    """The horse facing +Y: marble body, and gilded mane, tail, hooves and eyes. The hind hooves stand near the origin."""
    body, turn, rest = statue("Horse_Grey", HORSE_POSE, lambda w: w.get("Tail2", 0) + w.get("Tail3", 0) + 0.6 * w.get("Tail1", 0) < 0.5,
                             lambda p, w: p.z < 0.36)
    for f in body.faces:
        f.material_index = KINDS.index("gold" if f.material_index else "marble")
    # the ridge of the neck, found on the horse at rest
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([v.co for v in rest.vertices], [p.vertices for p in rest.polygons])
    crest = []
    for i in range(10):
        t = i / 9
        y = 1.55 + 2.75 * t
        hit = tree.ray_cast(Vector((0, y - 1.6 * (1 - t * 0.2), 9.5)), Vector((0, 0.32, -1)))[0]
        crest.append(hit)
    gold = []
    rng = np.random.default_rng(7)
    for i, p in enumerate(crest):
        t = i / 9
        for s in (-1, 1):
            L = (1.55 + 0.5 * math.sin(t * math.pi)) * rng.uniform(0.85, 1.15)
            out, back = s * rng.uniform(0.42, 0.62), -rng.uniform(0.9, 1.35)
            a = p + Vector((s * 0.03, 0.16, -0.12))
            pts = bez(a, a + Vector((out * 0.7, back * 0.25, 0.42)), a + Vector((out * 1.5, back * 0.75, -0.1 * L)),
                      a + Vector((out * 1.35, back * 1.25, -0.62 * L)), 6)
            k = rng.uniform(0.9, 1.1)
            lock = tube(pts, [0.1 * k, 0.21 * k, 0.24 * k, 0.225 * k, 0.17 * k, 0.1 * k, 0.015], 6, side=(0, 0.8, 0.6), flat=0.55)
            gold.append(moved(lock, turn["Neck"]))
    for s in (-0.5, 0.5, 0.0):  # forelock
        a = Vector((s * 0.12, 4.52, 7.12))
        gold.append(moved(tube(bez(a, a + Vector((s * 0.2, 0.35, 0.35)), a + Vector((s * 0.45, 0.62, -0.1)), a + Vector((s * 0.5, 0.62, -0.75)), 6),
                               [0.08, 0.13, 0.14, 0.12, 0.09, 0.05, 0.01], 6, side=(1, 0, 0), flat=0.6), turn["Head"]))
    root = turn["Tail1"] @ Vector((0, -2.62, 5.15))
    for i in range(9):  # the tail, streaming
        a = TAU * i / 9
        c = Vector((math.cos(a), 0, math.sin(a))) * (0.16 if i < 6 else 0.05)
        L = rng.uniform(0.85, 1.1)
        pts = bez(root + c * 0.6 + Vector((0, 0.25, 0)), root + Vector((c.x * 1.5, -1.1, 0.9 + c.z)), root + Vector((c.x * 5, -2.0 * L, -0.6 + c.z * 3)),
                  root + Vector((c.x * 4.2, -1.75 * L - 0.25 * math.sin(a), -2.7 * L)), 8)
        gold.append(tube(pts, [0.12, 0.2, 0.25, 0.27, 0.26, 0.22, 0.16, 0.09, 0.015], 6, side=(1, 0, 0.3), flat=0.7))
    for s in (-1, 1):  # carved eyes
        gold.append(moved(ball(0.17, 10, 7, "marble", (0.55, 1.0, 0.85)), turn["Head"], T((s * 0.475, 4.98, 6.42))))
    # a bridle, a jewelled collar and a girth
    head, neck, chest = turn["Head"], turn["Neck"], turn["Chest"]
    turned = lambda m, v: (m.to_3x3() @ Vector(v)).normalized()
    for m, at, normal, w in ((head, (0, 5.3, 5.75), (0, 0.62, -0.78), 0.13), (head, (0, 4.72, 6.55), (0, 0.9, -0.42), 0.12),
                             (neck, (0, 2.55, 4.7), (0, 0.72, 0.69), 0.3), (chest, (0, 0.75, 4.2), (0, 1, 0.05), 0.26)):
        band, line = strap(body, m @ Vector(at), turned(m, normal), m @ Vector(at), w)
        gold.append(band)
        if w > 0.2:
            c = sum(line, Vector()) / len(line)
            for p in line[::2]:
                gold.append(moved(ball(0.085 if w > 0.28 else 0.055, 5, 3, "gem"), T(p + (p - c).normalized() * 0.12)))
    return body, join(*gold)


def bull_head():
    """A bull's head facing +Y with its mouth open; the neck ends near y = 0. Returns the head and the mouth's place."""
    bm, turn, _ = statue("Cow_Bull", dict(Neck=4, Head=-22, Jaw=-24), lambda w: w.get("Head", 0) + w.get("EarL", 0) + w.get("EarR", 0) + w.get("Jaw", 0)
                         + w.get("LidL", 0) + w.get("LidR", 0) + w.get("LidLowL", 0) + w.get("LidLowR", 0) + 0.9 * w.get("Neck", 0) > 0.45)
    paint(bm, "gold")
    at = Vector((0, 3.0, 4.0))
    eyes = [moved(ball(0.13, 8, 6, "gold", (0.7, 1, 0.9)), turn["Head"], T((s * 0.52, 4.12, 4.14))) for s in (-1, 1)]
    mouth = turn["Jaw"] @ Vector((0, 4.45, 3.62)) - at
    nose = turn["Head"] @ Vector((0, 4.62, 3.74)) - at
    ring_ = [nose + Vector((math.sin(a) * 0.22, 0.04 + 0.05 * math.cos(a), -0.2 + math.cos(a) * 0.22)) for a in np.linspace(0, TAU, 13)]
    return join(moved(join(bm, *eyes), T(-at)), tube(ring_, 0.04, 6, "bronze")), mouth


def rooster():
    """The golden rooster: the game's chicken stretched up to crow, with a comb, sickle tail and spread wings. Faces +Y, stands at 0."""
    bm, turn, _ = statue("Chicken_White", dict(Hips=16, Chest=8, Neck=6, Neck2=4, Head=16, Jaw=-26, LegL_Upper=-16, LegR_Upper=-16),
                         lambda w: w.get("WingL_Lower", 0) + w.get("WingR_Lower", 0) + w.get("Tail2", 0) < 0.6)
    paint(bm, "gold")
    parts = [bm]
    COMB = 1.63
    rng = np.random.default_rng(3)
    base = turn["Tail1"] @ Vector((0, -0.36, 1.12))
    for i in range(15):  # sickle feathers
        row, k = divmod(i, 5)
        s = (k - 2) / 2
        up = 1.75 - 0.4 * row
        L = 1.0 - 0.12 * row + 0.05 * (i % 2)
        pts = bez(base + Vector((s * 0.05, 0.12, 0)), base + Vector((s * 0.12, -0.2, up * 0.75)), base + Vector((s * 0.5, -0.75 * L, up * 1.0)),
                  base + Vector((s * 0.75, -1.05 * L, up * (0.18 + 0.12 * row))), 8)
        parts.append(tube(pts, [0.03, 0.06, 0.085, 0.095, 0.095, 0.085, 0.065, 0.04, 0.006], 6, side=(1, 0, 0), flat=0.35))
    for s in (-1, 1):  # wings, spread and lifted
        root = turn["Chest"] @ Vector((s * 0.27, 0.12, 1.12))
        arm = bez(root, root + Vector((s * 0.25, 0.08, 0.2)), root + Vector((s * 0.5, 0.06, 0.45)), root + Vector((s * 0.8, 0.0, 0.62)), 6)
        parts.append(tube(arm, [0.1, 0.1, 0.09, 0.08, 0.065, 0.05, 0.03], 8, side=(0, 1, 0), flat=0.7))
        for layer, (n, L, w) in enumerate(((11, 0.95, 0.075), (9, 0.55, 0.07), (7, 0.3, 0.06))):
            for i in range(n):
                t = i / (n - 1)
                a = arm[0].lerp(arm[-1], t) + Vector((0, 0.05 - 0.02 * layer, 0.05 * math.sin(t * math.pi)))
                a.y += 0.035 * layer
                ang = rad(-68 + 118 * t ** 1.25)  # from hanging to pointing up and out
                d = Vector((s * math.cos(ang), -0.35 + 0.1 * t, math.sin(ang))).normalized()
                k = L * (0.62 + 0.38 * t)
                bend = Vector((0, -0.12, 0.1 * t)) * k
                pts = [a + d * k * u + bend * u * u for u in (0, 0.25, 0.5, 0.75, 0.92, 1)]
                parts.append(tube(pts, [w * 0.6, w, w * 1.1, w, w * 0.7, 0.008], 6, side=d.cross(Vector((0, 1, 0.2))), flat=0.25))
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bm)
    neck, breast, head = (turn[n] for n in ("Neck", "Chest", "Head"))
    line = bez(head @ Vector((0, 0.3, 1.42)), neck @ Vector((0, 0.24, 1.22)), breast @ Vector((0, 0.16, 1.05)), breast @ Vector((0, 0.05, 0.72)), 8)
    for j, c in enumerate(line[:-1]):  # rows of feathers down the neck and breast
        d = (line[j + 1] - c).normalized()
        n = 9 + j
        for i in range(n):
            a = TAU * (i + 0.5 * (j % 2)) / n
            o = Vector((math.sin(a), math.cos(a), 0))
            o = (o - d * o.dot(d)).normalized()
            hit = tree.ray_cast(c + o * 2, -o)[0]
            if hit is None or (hit - c).length > 0.6:
                continue
            L = 0.15 + 0.012 * j
            tip = tree.find_nearest(hit + d * L)[0]
            nrm = tree.find_nearest(hit)[1]
            pts = [hit - nrm * 0.005, hit.lerp(tip, 0.45) + nrm * 0.022, tip + nrm * 0.035, tip + d * 0.045 + nrm * 0.03]
            w = 0.036 + 0.006 * j
            parts.append(tube(pts, [w * 0.6, w, w * 0.85, 0.006], 6, side=d.cross(nrm), flat=0.28))
    for up, y1, z1 in ((0, 0.70, 1.5), (1, 0.66, 1.39)):  # beak, open to crow
        a = Vector((0, 0.45, 1.525 - 0.05 * up))
        parts.append(moved(tube([a, a.lerp(Vector((0, y1, z1)), 0.5) + Vector((0, 0, 0.018 * (1 - up))), Vector((0, y1, z1))], [0.062, 0.042, 0.004], 6, "bronze", side=(1, 0, 0), flat=0.7), head))
    for i in range(6):  # comb
        y = 0.24 + 0.055 * i
        p = Vector((0, y, COMB + 0.03 * math.sin(i / 5 * math.pi)))
        h = 0.27 + 0.16 * math.sin(i / 5 * math.pi)
        parts.append(moved(tube([p, p + Vector((0, -0.03, h * 0.5)), p + Vector((0, -0.07, h))], [0.062, 0.055, 0.014], 6, "ruby", side=(0, 1, 0), flat=0.55), turn["Head"]))
    for s in (-1, 1):  # wattles and eyes
        p = Vector((s * 0.03, 0.47, 1.45))
        parts.append(moved(tube([p, p + Vector((s * 0.02, 0.02, -0.12)), p + Vector((s * 0.025, 0.01, -0.24)), p + Vector((s * 0.025, 0, -0.3))], [0.035, 0.065, 0.07, 0.012], 7, "ruby", side=(0, 1, 0), flat=0.5), turn["Head"]))
    for s in (-1, 1):
        parts.append(moved(ball(0.035, 7, 5, "ruby"), turn["Head"], T((s * 0.072, 0.43, 1.585))))
    return join(*parts)


def strap(bm, at, normal, near, width, kind="gold", out=0.03, thick=0.4):
    """A band round a body where a plane cuts it: the closed cut nearest to `near`."""
    c = bm.copy()
    res = bmesh.ops.bisect_plane(c, geom=c.verts[:] + c.edges[:] + c.faces[:], plane_co=at, plane_no=normal)
    edges = {e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)}
    loops = []
    while edges:
        e = edges.pop()
        chain = [e.verts[0], e.verts[1]]
        while True:
            nxt = next((x for x in chain[-1].link_edges if x in edges), None)
            if not nxt:
                break
            edges.discard(nxt)
            chain.append(nxt.other_vert(chain[-1]))
        loops.append([v.co.copy() for v in chain])
    c.free()
    loops = [l for l in loops if len(l) > 8]
    loop = min(loops, key=lambda l: (sum(l, Vector()) / len(l) - Vector(near)).length)
    if (loop[0] - loop[-1]).length < 1e-4:
        loop.pop()
    mid = sum(loop, Vector()) / len(loop)
    n = Vector(normal).normalized()
    total = [0.0]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        total.append(total[-1] + (b - a).length)
    N = 26
    even = []
    for i in range(N):
        d = total[-1] * i / N
        j = max(k for k in range(len(loop)) if total[k] <= d)
        even.append(loop[j].lerp(loop[(j + 1) % len(loop)], (d - total[j]) / max(total[j + 1] - total[j], 1e-6)))
    even = [(even[i - 1] + even[i] * 2 + even[(i + 1) % N]) / 4 for i in range(N)]
    rings = []
    for i, p in enumerate(even):
        t = (even[(i + 1) % N] - even[i - 1]).normalized()
        o = t.cross(n)
        if o.dot(p - mid) < 0:
            o = -o
        rings.append([p + n * (width * a) + o * (out + width * thick * b) for a, b in ((-0.5, -0.6), (-0.5, 0.3), (-0.2, 0.55), (0.2, 0.55), (0.5, 0.3), (0.5, -0.6))])
    return loft(rings + rings[:1], kind, caps=(False, False)), even


# ---------------------------------------------------------------------------
# The fountain
# ---------------------------------------------------------------------------

def lobe(th, r, z):
    """The basin's scallops: eight shallow lobes between the piers."""
    f = ((math.degrees(th) + PIER) % 45) - PIER
    return r + 0.62 * (1 - (f / PIER) ** 2)


def flutes(n, depth, z0, z1, power=1.0):
    """Upright flutes or gadroons between two heights, fading out at both ends."""
    def f(th, r, z):
        k = max(0.0, min(1.0, (z - z0) / (z1 - z0)))
        return r + depth * (abs(math.cos(n * th / 2)) ** power - 0.6) * math.sin(k * math.pi) ** 0.5
    return f


def scallop(n, depth, r0, r1, start=0.0):
    """A bowl whose underside is gadrooned and whose lip is scalloped: nothing at r0, all of it at r1."""
    def f(th, r, z):
        k = max(0.0, min(1.0, (r - r0) / (r1 - r0)))
        return r + depth * k * (abs(math.cos(n * (th - start) / 2)) ** 0.75 - 0.6)
    return f


class Group:
    def __init__(self, name, size, gilt=False):
        """gilt: what has no paint of its own is gold."""
        self.name, self.size, self.gilt, self.pieces = name, size, gilt, []

    def add(self, bm, mult=1, sharp=38, unwrap=True):
        """unwrap=False keeps the UVs that the shape came with (in studs)."""
        if self.gilt:
            for f in bm.faces:
                if KINDS[f.material_index] == "stone":
                    f.material_index = KINDS.index("gold")
        self.pieces.append((bm, mult, sharp, unwrap))


def build():
    basin, tower, rim = Group("Basin", 2048), Group("Tower", 2048), Group("Urns", 1024)
    horses, manes, statues, trim = Group("Horses", 2048), Group("GoldManes", 1024, True), Group("GoldStatues", 2048, True), Group("GoldTrim", 1024, True)
    crown, rocks = Group("GoldCrown", 1024, True), Group("Rocks", 1024)
    P0 = rad(PIER)

    # --- basin: two steps, a tiled wall with a heavy lip, eight piers -------------------------------------------------
    s1 = [(R0 - 1.0, 0.0), (R0 + 1.35, 0.0), (R0 + 1.35, 0.36), (R0 + 0.9, 0.36)]
    s2 = [(R0 + 1.0, 0.3), (R0 + 0.98, 0.7), (R0 + 0.4, 0.7)]
    basin.add(ring(s1, 12, 8, P0, lobe, "blocks", round_=0.09), 8, 38, False)
    basin.add(ring(s2, 12, 8, P0, lobe, "blocks", round_=0.09), 8, 38, False)
    wall = [(0.5, 0.66), (0.62, 0.74), (0.66, 0.86), (0.6, 0.98), (0.46, 1.02), (0.42, 1.1), (0.3, 1.14), (0.24, 1.22), (0.24, 1.26), (0.16, 1.28),
            (0.16, 2.12), (0.24, 2.14), (0.24, 2.18), (0.32, 2.26), (0.36, 2.36), (0.52, 2.42), (0.66, 2.54), (0.72, 2.68), (0.7, 2.84), (0.6, 2.96), (0.42, 3.02),
            (-0.28, 3.02), (-0.44, 2.97), (-0.52, 2.86), (-0.5, 2.74), (-0.38, 2.66), (-0.3, 2.56), (-0.3, FLOOR - 0.05)]
    w = ring([(R0 + a, z) for a, z in wall], 12, 8, P0, lobe, "stone", {(R0, R0 + 0.2, 1.3, 2.1): "tile", (R0 - 0.36, R0 - 0.29, 1.2, 2.5): "tile"}, round_=0.035)
    basin.add(w, 8, 50, False)
    pier = [(0.2, 0.66), (0.24, 0.74), (0.2, 0.9), (0.06, 0.98), (0.0, 1.06), (0.0, 1.16), (-0.05, 1.2), (-0.05, 2.2), (0.0, 2.24), (0.0, 2.36), (0.1, 2.44),
            (0.16, 2.6), (0.24, 2.72), (0.26, 2.96), (0.2, 3.1), (0.06, 3.16), (0.0, 3.22), (-0.35, 3.24)]
    pier_r = R0 + 0.22
    basin.add(moved(post(1.62, 1.7, pier, 0.14), polar(pier_r, PIER), R(rad(90), 4, "Z")), 8, 42)
    # raised frame on each pier's front
    for y, z, a, b in ((0, 1.36, 1.1, 0.07), (0, 2.06, 1.1, 0.07), (-0.55, 1.71, 0.07, 0.77), (0.55, 1.71, 0.07, 0.77)):
        basin.add(moved(post(0.1, a, [(0, -b / 2), (0, b / 2)], 0.02, round_=0), polar(pier_r + 0.82, PIER, z), T((0, y, 0))), 8)

    # --- gold on the basin: sunflowers in the tiles, horseshoes on the piers, beads under the lip ---------------------
    petals = []
    for i in range(14):
        a = TAU * i / 14
        for lay in (0, 1):
            b = a + lay * TAU / 28
            petals.append(moved(tube([(0, 0, 0.12), (0, 0, 0.29), (0, 0, 0.42 - 0.04 * lay)], [0.04, 0.064, 0.008], 4, side=(0, 1, 0), flat=0.4),
                                T((0.05 - 0.03 * lay, 0, 0)), R(b, 4, "X")))
    disc = moved(ring([(0.0, 0.1), (0.1, 0.095), (0.15, 0.06), (0.17, 0.0)], 14, 1, round_=0, kind="bronze"), R(rad(90), 4, "Y"))
    trim.add(moved(join(disc, *petals), polar(lobe(0, R0 + 0.17, 0), 0, 1.7)), 8, 60)
    shoe = [Vector((0, math.sin(a) * 0.27, -math.cos(a) * 0.27)) for a in np.linspace(rad(35), rad(325), 15)]
    shoe[0].y, shoe[-1].y = shoe[0].y * 0.85, shoe[-1].y * 0.85
    nails = [moved(ball(0.026, 4, 3, "bronze"), T(p + Vector((0.055, 0, 0)))) for p in shoe[2:-2:2]]
    trim.add(moved(join(tube(shoe, [0.055] + [0.07] * 13 + [0.055], 6, side=(0, 0, 1), flat=1), *nails), polar(pier_r + 0.82, PIER, 1.72)), 8, 60)
    trim.add(beads(R0 + 0.36, 2.33, 24, 0.056, lobe, 8, P0), 8, 80)

    # --- the piers carry flower urns and lanterns in turn --------------------------------------------------------------
    urn_r = pier_r - 0.02
    gad = flutes(14, 0.07, 0.55, 1.3)
    urn = [(0.0, 0.0), (0.5, 0.0), (0.52, 0.08), (0.44, 0.16), (0.24, 0.26), (0.2, 0.36), (0.27, 0.42), (0.27, 0.5), (0.3, 0.56), (0.55, 0.74), (0.72, 0.98), (0.76, 1.2),
           (0.7, 1.36), (0.7, 1.44), (0.84, 1.52), (0.88, 1.6), (0.82, 1.67), (0.72, 1.66), (0.64, 1.52), (0.0, 1.5)]
    UR = polar(urn_r, PIER, 3.22)
    rim.add(moved(ring(urn, 28, 1, 0, gad, "marble", round_=0), UR), 4, 45, False)
    trim.add(moved(ring([(0.7, 1.36), (0.76, 1.38), (0.76, 1.42), (0.7, 1.44)], 24, 1, round_=0), UR), 4, 60)
    rng = np.random.default_rng(11)
    plants = []
    for i in range(36):  # leaves: a dome, and some trailing over the edge
        a, u = rng.uniform(0, TAU), math.sqrt(rng.uniform(0.02, 1))
        trail = i % 3 == 0
        p = Vector((math.cos(a) * u * 0.6, math.sin(a) * u * 0.6, 1.55 + 0.35 * (1 - u * u)))
        d = Vector((math.cos(a) * (0.35 + u), math.sin(a) * (0.35 + u), 0.15 if trail else 1.0 - 0.45 * u))
        L = rng.uniform(0.5, 0.75)
        plants.append(moved(leaf_blade(L, 0.3, 0.75, "leaf", 1, 3, 0.02), T(p), aim(d), R(rad(180), 4, "Z") @ R(0, 4, "Z")))
    for i in range(30):
        a, u = i * 2.39996, math.sqrt((i + 0.5) / 30)
        p = Vector((math.cos(a) * u * 0.86, math.sin(a) * u * 0.86, 2.2 - 0.62 * u * u + rng.uniform(-0.05, 0.08)))
        kind = ("pink", "white", "purple", "pink", "yellow")[i % 5]
        size = rng.uniform(0.17, 0.23)
        flower = []
        for q in range(5):
            b = TAU * q / 5
            bm = new()
            c, s = Vector((math.cos(b), math.sin(b), 0)), Vector((-math.sin(b), math.cos(b), 0))
            pts = [Vector((0, 0, 0)), c * 0.55 - s * 0.42 + Vector((0, 0, 0.2)), c * 1.05 - s * 0.24 + Vector((0, 0, 0.22)), c * 1.05 + s * 0.24 + Vector((0, 0, 0.22)),
                   c * 0.55 + s * 0.42 + Vector((0, 0, 0.2)), c * 0.6 + Vector((0, 0, 0.07))]
            v = [bm.verts.new(x * size) for x in pts]
            for x, y in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0)):
                bm.faces.new((v[x], v[y], v[5]))
            back = [bm.verts.new(x * size - Vector((0, 0, 0.012))) for x in pts[:5]]
            bm.faces.new(back[::-1])
            flower.append(paint(bm, kind))
        flower.append(moved(ball(0.2 * size / 0.7, 5, 3, "yellow" if kind != "yellow" else "bronze"), T((0, 0, 0.05 * size))))
        plants.append(moved(join(*flower), T(p), aim((math.cos(a) * u * 0.9, math.sin(a) * u * 0.9, 1.0 - 0.4 * u)), R(a, 4, "Z")))
    rim.add(moved(join(*plants), UR), 4, 80)
    LA = polar(urn_r, PIER + 45, 3.22)
    trim.add(moved(ring([(0.0, 0.0), (0.48, 0.0), (0.5, 0.1), (0.4, 0.18), (0.2, 0.28), (0.13, 0.42), (0.13, 0.62), (0.2, 0.7), (0.2, 0.76), (0.13, 0.82), (0.16, 0.94), (0.38, 1.06),
                         (0.42, 1.14), (0.34, 1.18), (0.0, 1.18)], 14, 1, round_=0), LA), 4, 45)
    trim.add(moved(ring([(0.36, 2.0), (0.46, 2.02), (0.47, 2.1), (0.36, 2.2), (0.2, 2.34), (0.1, 2.42), (0.08, 2.5), (0.13, 2.58), (0.12, 2.66), (0.05, 2.78), (0.0, 2.92)], 14, 1, round_=0), LA), 4, 45)
    for k in range(4):
        rib = [(math.cos(t) * 0.6, 0, 1.6 + math.sin(t) * 0.5) for t in np.linspace(rad(-62), rad(62), 7)]
        trim.add(moved(tube(rib, 0.03, 5), LA, R(k * TAU / 4 + TAU / 8, 4, "Z")), 4, 60)
    lamp = moved(ball(0.5, 16, 10, "white"), LA, T((0, 0, 1.6)))

    # --- the drum the horses leap from --------------------------------------------------------------------------------
    drum = [(3.5, FLOOR - 0.05), (3.5, 1.9), (3.55, 2.75), (3.35, 2.86), (3.2, 2.9), (3.1, 3.02), (3.02, 3.1), (3.02, 3.16), (2.94, 3.18), (2.94, 4.72), (3.02, 4.74), (3.02, 4.8), (3.12, 4.88), (3.2, 5.02),
            (3.42, 5.12), (3.5, 5.26), (3.46, 5.42), (3.3, 5.5), (2.6, 5.56), (1.7, 5.62)]
    tower.add(ring(drum, 6, 8, P0, None, "stone", {(2.9, 2.96, 3.2, 4.7): "tile"}, round_=0.04), 8, 45, False)
    pil = [(0.12, 2.84), (0.12, 3.02), (0.02, 3.12), (0.0, 3.2), (0.0, 4.55), (0.04, 4.62), (0.1, 4.7), (0.12, 4.88), (0.05, 4.9)]
    tower.add(moved(post(0.62, 0.6, pil, 0.08), polar(2.92, PIER), R(rad(90), 4, "Z")), 8, 42)
    trim.add(moved(leaf_blade(1.15, 0.5, 0.35), polar(3.23, PIER, 3.3)), 8, 60)
    trim.add(beads(3.17, 4.95, 14, 0.055, None, 8, P0), 8, 80)
    # shells under the bulls' heads
    fan = []
    n = 18
    for j, (k, z, up) in enumerate(((0.12, 0.0, 0), (0.45, 0.02, 0.2), (0.75, 0.14, 0.6), (0.95, 0.36, 1), (1.0, 0.5, 1), (0.93, 0.5, 1), (0.7, 0.28, 0.6), (0.4, 0.16, 0.2), (0.05, 0.13, 0))):
        row = []
        for i in range(n * 2 + 1):
            a = rad(-100 + 200 * i / (n * 2))
            rr = 1.55 * k * (1 + 0.055 * up * (1 if i % 2 else -1))
            row.append((rr * math.cos(a) * 1.05, rr * math.sin(a), z + 0.05 * up * (1 if i % 2 else -1)))
        fan.append(row)
    SH = T((3.35, 0, 2.86))
    rocks.add(moved(loft(fan, "marble", False, (False, False)), SH), 4, 70)
    trim.add(moved(tube([(0.55, 0, 0.12), (0.65, 0, -0.25), (0.3, 0, -0.75), (0.1, 0, -1.0)], [0.34, 0.26, 0.17, 0.06], 8), SH), 4, 60)

    # --- lower column and the big bowl --------------------------------------------------------------------------------
    col1 = [(1.75, 5.55), (1.78, 5.72), (1.7, 5.86), (1.45, 5.94), (1.36, 6.04), (1.42, 6.14), (1.42, 6.2), (1.2, 6.32), (1.02, 6.6), (0.95, 7.1), (0.98, 7.7), (1.12, 8.15), (1.2, 8.25), (1.2, 8.36), (1.34, 8.44), (1.5, 8.62)]
    tower.add(ring(col1, 6, 8, 0, flutes(16, 0.13, 6.25, 8.2), "marble", round_=0.03), 8, 50, False)
    crown.add(moved(leaf_blade(1.25, 0.72, 0.6), polar(1.03, PIER, 6.3)), 8, 60)
    crown.add(moved(leaf_blade(0.85, 0.6, 0.8), polar(1.12, 0, 7.7)), 8, 60)
    crown.add(ring([(1.2, 8.24), (1.29, 8.26), (1.29, 8.35), (1.2, 8.37)], 5, 8, round_=0.02), 8, 60, False)
    crown.add(ring([(1.36, 6.02), (1.49, 6.08), (1.49, 6.18), (1.36, 6.22)], 5, 8, round_=0.03), 8, 60, False)
    b1 = [(1.35, 8.55), (1.6, 8.6), (2.4, 8.66), (3.3, 8.84), (4.1, 9.12), (4.65, 9.42), (4.86, 9.56), (5.02, 9.66), (5.12, 9.78), (5.1, 9.92), (4.96, 9.98), (4.8, 9.92), (4.7, 9.78), (4.5, 9.62), (3.4, 9.3), (1.0, 9.2)]
    sc1 = scallop(16, 0.4, 1.5, 4.6, rad(11.25))
    tower.add(ring(b1, 12, 8, 0, sc1, "marble", {(1.0, 4.62, 9.2, 9.7, 1): "tile"}, round_=0.06), 8, 60, False)
    crown.add(ring([(4.98, 9.6), (5.16, 9.66), (5.24, 9.78), (5.16, 9.9), (5.04, 9.94)], 12, 8, 0, lambda th, r, z: sc1(th, r, z) + 0.02, round_=0), 8, 60, False)
    crown.add(moved(leaf_blade(1.7, 1.0, 0.5), polar(1.62, 0, 8.52), R(rad(66), 4, "Y"), R(rad(180), 4, "Z")), 8, 60)
    # --- upper column and bowl ----------------------------------------------------------------------------------------
    col2 = [(1.25, 9.15), (1.28, 9.86), (1.2, 10.0), (0.95, 10.06), (0.88, 10.16), (0.94, 10.26), (0.8, 10.36), (0.64, 10.6), (0.58, 11.1), (0.62, 11.7), (0.74, 12.15), (0.8, 12.22), (0.8, 12.32), (0.92, 12.4), (1.0, 12.55)]
    tower.add(ring(col2, 6, 8, 0, flutes(16, 0.09, 10.35, 12.1), "marble", round_=0.03), 8, 50, False)
    crown.add(moved(leaf_blade(0.95, 0.5, 0.65), polar(0.66, 0, 10.3)), 8, 60)
    crown.add(moved(leaf_blade(0.65, 0.42, 0.9), polar(0.72, PIER, 11.7)), 8, 60)
    crown.add(ring([(0.8, 12.2), (0.88, 12.22), (0.88, 12.31), (0.8, 12.33)], 4, 8, round_=0.02), 8, 60, False)
    b2 = [(0.9, 12.5), (1.2, 12.56), (1.8, 12.74), (2.3, 13.04), (2.6, 13.34), (2.72, 13.48), (2.8, 13.62), (2.78, 13.76), (2.68, 13.82), (2.56, 13.76), (2.48, 13.62), (2.3, 13.46), (1.6, 13.26), (0.5, 13.2)]
    tower.add(ring(b2, 12, 8, 0, scallop(16, 0.24, 1.0, 2.5, rad(11.25)), "marble", {(0.5, 2.4, 13.1, 13.6, 1): "tile"}, round_=0.05), 8, 60, False)
    # --- the rooster's perch: a ball in a crown of wheat --------------------------------------------------------------
    perch = [(0.75, 13.15), (0.78, 13.86), (0.7, 13.96), (0.5, 14.04), (0.42, 14.2), (0.42, 14.5), (0.52, 14.6), (0.52, 14.7), (0.4, 14.78), (0.55, 14.9), (0.74, 15.14), (0.8, 15.4), (0.74, 15.66), (0.55, 15.88), (0.3, 15.98), (0.0, 16.0)]
    tower.add(ring(perch, 4, 8, 0, None, "marble", round_=0.03), 8, 50, False)
    crown.add(ring([(0.8, 15.32), (0.87, 15.35), (0.87, 15.45), (0.8, 15.48)], 4, 8, round_=0.02), 8, 60, False)
    crown.add(moved(wheat(1.0, 1.05), polar(0.52, 0, 13.95), R(rad(24), 4, "Y")), 8, 70)
    crown.add(moved(wheat(0.65, 0.85), polar(0.55, PIER, 13.95), R(rad(38), 4, "Y")), 8, 70)

    # --- statues ------------------------------------------------------------------------------------------------------
    body, gold = horse()
    H = polar(5.95, 45, 2.8) @ R(rad(-90), 4, "Z") @ Matrix.Scale(0.92, 4)
    horses.add(moved(body, H), 4, 80)
    manes.add(moved(gold, H), 4, 80)
    # the rocks they leap from
    from mathutils import noise
    for i, (dx, dy, rx, ry, top) in enumerate(((0.0, 0.0, 1.5, 1.35, 2.86), (1.35, 0.5, 0.95, 0.9, 2.35), (0.9, -1.15, 0.9, 0.75, 2.6), (-0.2, 1.35, 0.85, 0.7, 2.5), (2.0, -0.45, 0.6, 0.65, 1.95), (-1.0, -1.1, 0.7, 0.6, 2.3))):
        rock = new()
        bmesh.ops.create_icosphere(rock, subdivisions=2, radius=1.0)
        for v in rock.verts:
            d = v.co.normalized()
            for q in range(7):  # flat faces, as on split stone
                n = noise.random_unit_vector() if False else Vector((math.sin(q * 2.4 + i), math.cos(q * 1.7 + i * 2.1), 0.75 * math.sin(q * 3.1 + i * 1.3) + 0.35)).normalized()
                d -= n * max(0.0, d.dot(n) - 0.8)
            d += Vector((noise.noise(d * 2 + Vector((i, 0, 0))), noise.noise(d * 2 + Vector((0, i, 5))), 0)) * 0.12
            z = min(d.z, 0.72) / 0.72
            v.co = Vector((d.x * rx * 1.15, d.y * ry * 1.15, z * (top - FLOOR)))
        bmesh.ops.delete(rock, geom=[f for f in rock.faces if f.calc_center_median().z < -0.05], context="FACES")
        rocks.add(moved(paint(rock, "rock"), polar(5.95, 45, FLOOR - 0.05), T((dx, dy, 0))), 4, 32)
    head, mouth = bull_head()
    B = T((2.72, 0, 4.12)) @ R(rad(-90), 4, "Z") @ Matrix.Scale(0.8, 4)
    statues.add(moved(head, B), 4, 80)
    statues.add(moved(rooster(), T((0, 0, 15.92)), R(rad(180), 4, "Z"), Matrix.Scale(2.35, 4)), 1, 80)
    # wishes on the floor
    for i in range(9):
        a, r = rng.uniform(0, 90), rng.uniform(4.6, 9.2)
        coin = ring([(0.17, 0.0), (0.17, 0.045), (0.13, 0.035), (0.0, 0.035)], 8, 1, round_=0)
        trim.add(moved(coin, polar(r, a, FLOOR + 0.02), R(rng.uniform(-0.2, 0.2), 4, "X")), 4, 50)

    water = {"mouth": B @ mouth}
    return [basin, tower, rim, horses, manes, statues, trim, crown, rocks], lamp, water


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------
class Nodes:
    """Short words for building a shader."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.hollows = []
        geo = self.n("NewGeometry")
        self.pos, self.normal = geo.outputs["Position"], geo.outputs["Normal"]
        s = self.n("SeparateXYZ")
        self.link(self.pos, s.inputs[0])
        self.x, self.y, self.z = s.outputs

    def n(self, kind, **props):
        node = self.nt.nodes.new("ShaderNode" + kind)
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        if hasattr(a, "node"):
            self.nt.links.new(a, b)
        else:
            b.default_value = a

    def math(self, op, a, b=0.0, c=0.0):
        m = self.n("Math", operation=op)
        for i, v in enumerate((a, b, c)):
            self.link(v, m.inputs[i])
        return m.outputs[0]

    def step(self, v, a, b, lo=0.0, hi=1.0):
        m = self.n("MapRange", interpolation_type="SMOOTHSTEP")
        for i, x in enumerate((v, a, b, lo, hi)):
            self.link(x, m.inputs[i])
        return m.outputs[0]

    def mix(self, f, a, b, how="MIX"):
        m = self.n("Mix", data_type="RGBA", blend_type=how)
        self.link(f, m.inputs[0])
        self.link(rgb(a), m.inputs[6])
        self.link(rgb(b), m.inputs[7])
        return m.outputs[2]

    def noise(self, scale, detail=4, rough=0.55, warp=0.0, at=None):
        m = self.n("TexNoise")
        self.link(at or self.pos, m.inputs["Vector"])
        m.inputs["Scale"].default_value, m.inputs["Detail"].default_value = scale, detail
        m.inputs["Roughness"].default_value, m.inputs["Distortion"].default_value = rough, warp
        return m.outputs[0]

    def cells(self, scale, feature="F1"):
        m = self.n("TexVoronoi", feature=feature)
        self.link(self.pos, m.inputs["Vector"])
        m.inputs["Scale"].default_value = scale
        return m.outputs["Distance"]

    def hollow(self, dist, inside=False):
        """How open a spot is. Baked first, as a small smooth picture of its own (see shade), because it is the slow part."""
        m = self.n("AmbientOcclusion", samples=1, inside=inside)
        m.inputs["Distance"].default_value = dist
        way = self.nt.nodes.new("NodeReroute")
        self.nt.links.new(m.outputs["AO"], way.inputs[0])
        self.hollows.append((m, way))
        return way.outputs[0]

    def shade(self, image):
        t, c = self.n("TexImage", interpolation="Cubic"), self.n("SeparateColor")
        t.image = image
        uv = self.n("UVMap", uv_map="UVMap")
        self.nt.links.new(uv.outputs[0], t.inputs[0])
        self.nt.links.new(t.outputs[0], c.inputs[0])
        for i, (_, way) in enumerate(self.hollows):
            self.nt.links.new(c.outputs[i], way.inputs[0])

    def finish(self, colour, rough, height=None, bump=0.1, metal=0.0):
        """Keeps the three looks that are baked; `look` picks the one to show."""
        bsdf, em, out = self.n("BsdfPrincipled"), self.n("Emission"), self.n("OutputMaterial")
        self.link(colour, bsdf.inputs["Base Color"])
        self.link(rough, bsdf.inputs["Roughness"])
        self.link(metal, bsdf.inputs["Metallic"])
        self.metal = metal
        if height is not None:
            b = self.n("Bump")
            b.inputs["Distance"].default_value = bump
            b.inputs["Strength"].default_value = 1.0
            self.link(height, b.inputs["Height"])
            self.nt.links.new(b.outputs[0], bsdf.inputs["Normal"])
        self.colour, self.rough, self.em, self.bsdf, self.out = colour, rough, em, bsdf, out
        return self

    def look(self, what):
        if what == "normal":
            self.nt.links.new(self.bsdf.outputs[0], self.out.inputs[0])
        else:
            c = None
            if what == "shade":
                c = self.n("CombineColor")
                for i, (ao, _) in enumerate(self.hollows):
                    self.link(ao.outputs["AO"], c.inputs[i])
            if what == "rough":  # as glTF wants it: green = roughness, blue = metal
                c = self.n("CombineColor")
                self.link(1.0, c.inputs[0])
                self.link(self.rough, c.inputs[1])
                self.link(self.metal, c.inputs[2])
            self.link(self.colour if what == "colour" else c.outputs[0], self.em.inputs[0])
            self.nt.links.new(self.em.outputs[0], self.out.inputs[0])


def rgb(c):
    if isinstance(c, tuple) and len(c) == 3:
        return tuple((v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in c) + (1,)
    return c


def shaded(N, colour, dirt, small=0.35, big=1.6, amount=0.75, wear=(255, 252, 244), worn=0.5):
    """Dirt gathers in the hollows, and edges are rubbed light."""
    a = N.math("MULTIPLY", N.step(N.hollow(small), 0.25, 0.95), N.step(N.hollow(big), 0.0, 0.9, 0.35, 1.0))
    colour = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, a), amount), colour, N.mix(1.0, colour, dirt, "MULTIPLY"))
    edge = N.step(N.hollow(0.07, True), 0.8, 0.35, 0.0, worn)
    return N.mix(edge, colour, wear)


def paint_stone(name, c0, c1, blocks=False):
    N = Nodes(name)
    big, mid, fine = N.noise(0.55, 3), N.noise(3.2, 5, 0.6), N.noise(22, 4, 0.7)
    col = N.mix(N.step(big, 0.3, 0.7), c0, c1)
    col = N.mix(N.step(mid, 0.35, 0.7, 0.0, 0.35), col, (206, 186, 156))
    col = N.mix(N.step(fine, 0.5, 0.75, 0.0, 0.18), col, (176, 154, 126))
    pits = N.step(N.math("ADD", N.cells(9), N.math("MULTIPLY", N.noise(5), 0.25)), 0.16, 0.24)
    height = N.math("ADD", N.math("MULTIPLY", fine, 0.35), N.math("ADD", N.math("MULTIPLY", mid, 0.5), N.math("MULTIPLY", pits, 0.35)))
    col = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, pits), 0.35), col, (150, 126, 100))
    if blocks:  # joints between the stones of the steps, half a stone on from step to step
        turn = N.math("DIVIDE", N.math("ARCTAN2", N.y, N.x), TAU)
        up = N.math("GREATER_THAN", N.z, 0.365)
        k = N.math("FRACT", N.math("ADD", N.math("MULTIPLY", turn, 40.0), N.math("ADD", N.math("MULTIPLY", up, 0.5), 10.25)))
        joint = N.step(N.math("ABSOLUTE", N.math("SUBTRACT", k, 0.5)), 0.006, 0.022)
        stone = N.math("FLOOR", N.math("ADD", N.math("MULTIPLY", turn, 40.0), N.math("ADD", N.math("MULTIPLY", up, 0.5), 9.75)))
        w = N.n("TexWhiteNoise", noise_dimensions="1D")
        N.link(N.math("MODULO", N.math("ADD", stone, 80), 5.0), w.inputs["W"])
        col = N.mix(N.math("MULTIPLY", w.outputs[0], 0.35), col, (196, 176, 152))
        col = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, joint), 0.8), col, (120, 98, 80))
        height = N.math("ADD", height, N.math("MULTIPLY", joint, 2.2))
    col = shaded(N, col, (142, 112, 92))
    return N.finish(col, N.step(fine, 0.2, 0.8, 0.55, 0.78), height, 0.03)


def paint_marble(name, c0, c1, vein, dirt, rock=False):
    N = Nodes(name)
    col = N.mix(N.step(N.noise(0.7, 4), 0.3, 0.7), c0, c1)
    warp = N.noise(0.9, 5, 0.6)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.math("ADD", N.x, N.math("ADD", N.y, N.math("MULTIPLY", N.z, 1.3))), 1.6), N.math("MULTIPLY", warp, 16)))
    v = N.math("MULTIPLY", N.step(N.math("ABSOLUTE", s), 0.0, 0.32, 0.5, 0.0), N.step(N.noise(1.7, 3), 0.42, 0.62))
    col = N.mix(v, col, vein)
    fine = N.noise(16, 4, 0.65)
    if rock:
        crag = N.noise(2.4, 6, 0.62, 0.8)
        col = N.mix(N.step(crag, 0.35, 0.65), N.mix(1.0, col, (170, 170, 186), "MULTIPLY"), col)
        height = N.math("ADD", N.math("MULTIPLY", crag, 5), fine)
    else:
        height = N.math("ADD", N.math("MULTIPLY", fine, 0.25), N.math("MULTIPLY", N.noise(3.5, 3), 0.8))
    col = shaded(N, col, dirt, 0.3, 1.4, 0.8)
    return N.finish(col, N.step(fine, 0.2, 0.8, 0.26, 0.42) if not rock else 0.7, height, 0.02)


def paint_gold(name, c0, c1, deep):
    N = Nodes(name)
    n = N.noise(1.6, 4)
    col = N.mix(N.step(n, 0.3, 0.7), c0, c1)
    a = N.math("MULTIPLY", N.step(N.hollow(0.16), 0.15, 0.9), N.step(N.hollow(0.7), 0.0, 0.85, 0.45, 1.0))
    col = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, a), 0.9), col, deep)
    dents = N.cells(7, "SMOOTH_F1")
    height = N.math("ADD", N.math("MULTIPLY", dents, 0.8), N.math("MULTIPLY", N.noise(9, 3), 0.3))
    rough = N.math("ADD", N.step(N.noise(6, 4), 0.3, 0.7, 0.2, 0.33), N.math("MULTIPLY", N.math("SUBTRACT", 1.0, a), 0.35))
    return N.finish(col, rough, height, 0.035, 1.0)


def paint_tile(name, path):
    """The glazed tiles: a picture painted by tiles(), four across each eighth."""
    N = Nodes(name)
    img = bpy.data.images.load(path)
    uv = N.n("UVMap", uv_map="Art")
    s = N.n("SeparateXYZ")
    N.link(uv.outputs[0], s.inputs[0])
    # on walls the tiles stand upright; in the bowls (nearly level) they are laid by angle and radius
    r = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", N.x, N.x), N.math("MULTIPLY", N.y, N.y)))
    nz = N.n("SeparateXYZ")
    N.link(N.normal, nz.inputs[0])
    flat = N.math("GREATER_THAN", nz.outputs[2], 0.6)
    across = N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", 1.0, flat), N.step(r, 3.5, 6.0, 3.0, 10.0)), N.math("MULTIPLY", flat, 4.0))
    c = N.n("CombineXYZ")
    N.link(N.math("MULTIPLY", s.outputs[0], across), c.inputs[0])
    wall = N.math("MULTIPLY", N.math("SUBTRACT", N.z, N.math("ADD", 1.28, N.math("MULTIPLY", N.math("LESS_THAN", r, 5.0), 1.9))), 1 / 0.84)
    wall2 = N.math("ADD", N.math("MULTIPLY", wall, N.math("SUBTRACT", 1.0, N.math("LESS_THAN", r, 5.0))), N.math("MULTIPLY", N.math("LESS_THAN", r, 5.0), N.math("DIVIDE", N.math("SUBTRACT", N.z, 3.18), 0.77)))
    N.link(N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", 1.0, flat), wall2), N.math("MULTIPLY", flat, N.math("MULTIPLY", r, 1.15))), c.inputs[1])
    t = N.n("TexImage", interpolation="Cubic")
    t.image = img
    N.link(c.outputs[0], t.inputs[0])
    grout = N.math("SUBTRACT", 1.0, t.outputs[1])
    col = N.mix(N.step(N.noise(1.2, 3), 0.3, 0.7, 0.0, 0.16), t.outputs[0], (255, 255, 255))
    col = shaded(N, col, (120, 110, 130), 0.25, 1.2, 0.7, worn=0.15)
    height = N.math("ADD", N.math("MULTIPLY", t.outputs[1], 1.0), N.math("MULTIPLY", N.noise(2.5, 2), 0.3))
    return N.finish(col, N.math("ADD", 0.12, N.math("MULTIPLY", grout, 0.6)), height, 0.03)


def paint_plant(name, c0, c1, c2):
    N = Nodes(name)
    col = N.mix(N.step(N.noise(5, 2), 0.35, 0.65), c0, c1)
    col = N.mix(N.step(N.hollow(0.5), 0.2, 0.85, 0.75, 0.0), col, c2)
    return N.finish(col, 0.6)


def tiles(path, n=512):
    """One glazed tile in the Spanish manner: a sunflower star in a blue ring, with quarter flowers in the corners. Alpha = glaze, not grout."""
    from PIL import Image, ImageFilter
    S = n * 3
    y, x = np.mgrid[0:S, 0:S] / S * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    img = np.empty((S, S, 3))
    img[:] = (246, 240, 224)
    navy, blue, sky, gold, rust, green = (24, 62, 132), (38, 120, 186), (120, 200, 222), (246, 184, 48), (206, 92, 44), (52, 140, 104)

    def put(m, c):
        img[m] = c
    cr, ca = np.hypot(1 - abs(x), 1 - abs(y)), np.arctan2(1 - abs(y), 1 - abs(x))  # corners
    put(cr < 0.62, navy)
    put(cr < 0.56, sky)
    pet = 0.3 + 0.19 * abs(np.cos(ca * 4)) ** 0.7
    put(cr < pet + 0.035, navy)
    put(cr < pet, blue)
    put(cr < 0.2, navy)
    put(cr < 0.165, gold)
    dia = abs(x) + abs(y)
    side = np.minimum(np.hypot(abs(x) - 0.93, y * 1.0), np.hypot(x, abs(y) - 0.93))
    put(side < 0.17, navy)
    put(side < 0.13, rust)
    put(side < 0.055, gold)
    put((r < 0.74), navy)
    put((r < 0.69), (250, 246, 232))
    p1 = 0.36 + 0.29 * abs(np.cos(a * 4 + math.pi / 2)) ** 0.8
    put(r < p1 + 0.02, navy)
    put(r < p1 - 0.02, green)
    p2 = 0.3 + 0.32 * abs(np.cos(a * 4)) ** 0.75
    put(r < p2 + 0.03, navy)
    put(r < p2, gold)
    put((r < p2 * 0.78) & (abs(np.cos(a * 4)) > 0.86), rust)
    put(r < 0.27, navy)
    put(r < 0.235, rust)
    put(r < 0.14, gold)
    glaze = (np.maximum(abs(x), abs(y)) < 0.955).astype(float)
    put(glaze < 0.5, (188, 172, 150))
    rng = np.random.default_rng(1)
    im = Image.fromarray(img.astype(np.uint8)).resize((n, n), Image.LANCZOS)
    al = Image.fromarray((glaze * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(S / 160)).resize((n, n), Image.LANCZOS)
    im.putalpha(al)
    im.save(path)
    return path


def mosaic(path, n=2048):
    """The floor under the water: a giant sunflower among waves, in small stones laid ring by ring. One quarter (0 to 90 degrees)."""
    from PIL import Image
    S = n
    RMAX = R0 + 0.5
    y, x = (np.mgrid[0:S, 0:S] + 0.5) / S * RMAX
    r, a = np.hypot(x, y), np.arctan2(y, x)
    w = 0.21
    k = np.floor(r / w)
    count = np.maximum(np.round((k + 0.5) * w * TAU / w / 4 / 1.05), 1)  # stones in this quarter ring
    turn = a / (math.pi / 2) * count
    m = np.floor(turn)
    fr, fa = r / w - k, turn - m
    rc, ac = (k + 0.5) * w, (m + 0.5) / count * math.pi / 2
    h = np.sin(k * 127.1 + m * 311.7) * 43758.5453
    h = h - np.floor(h)
    h2 = np.sin(k * 269.5 + m * 183.3) * 24634.634
    h2 = h2 - np.floor(h2)
    pal = {"deep": (18, 78, 140), "blue": (26, 116, 178), "teal": (30, 158, 176), "aqua": (104, 208, 210), "foam": (226, 246, 240), "gold": (250, 190, 52), "amber": (232, 134, 36), "brown": (120, 62, 30), "cream": (250, 236, 200)}
    col = np.zeros((S, S, 3))

    def put(mask, c):
        col[mask] = pal[c]
    wave = np.sin(ac * 16 + rc * 0.9) * 0.55 + rc
    band = np.mod(wave, 1.9) / 1.9
    put(band >= 0, "blue")
    put(band < 0.75, "teal")
    put(band < 0.5, "aqua")
    put(band < 0.3, "teal")
    put(band < 0.18, "deep")
    p2 = 5.0 + 2.6 * np.abs(np.cos(ac * 8 + math.pi / 2)) ** 0.8
    p1 = 4.7 + 2.5 * np.abs(np.cos(ac * 8)) ** 0.8
    put(rc < p2 + 0.24, "deep")
    put(rc < p2, "amber")
    put(rc < p1 + 0.2, "brown")
    put(rc < p1, "gold")
    put((rc < p1 - 0.7) & (np.abs(np.cos(ac * 8)) > 0.9), "cream")
    put(rc < 4.6, "brown")
    put(rc > R0 - 1.25, "deep")
    put(rc > R0 - 1.0, "gold")
    put(rc > R0 - 0.8, "deep")
    put(rc > R0 - 0.55, "foam")
    col = col * (0.84 + 0.26 * h[..., None]) + (h2[..., None] - 0.5) * 22
    gap = 0.075
    d = np.minimum(np.minimum(fr, 1 - fr), np.minimum(fa, 1 - fa))
    g = np.clip((d - gap) / 0.05, 0, 1)[..., None]
    lit = 1 + 0.16 * np.clip((fr - 0.5) * 1.4, -1, 1)[..., None]
    col = (206, 206, 190) * (1 - g) + np.clip(col * lit, 0, 255) * g
    Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)[::-1]).save(path, quality=93)
    return path


def paints():
    os.makedirs(TEX, exist_ok=True)
    tile = tiles(os.path.join(TEX, "tile.png"))
    P = {
        "stone": paint_stone("stone", (226, 208, 180), (240, 228, 206)),
        "blocks": paint_stone("blocks", (214, 196, 170), (232, 218, 194), True),
        "marble": paint_marble("marble", (232, 228, 224), (246, 243, 238), (166, 160, 172), (140, 124, 128)),
        "rock": paint_marble("rock", (170, 172, 186), (206, 206, 214), (130, 130, 150), (96, 96, 122), True),
        "tile": paint_tile("tile", tile),
        "gold": paint_gold("gold", (250, 190, 74), (255, 214, 112), (150, 84, 22)),
        "bronze": paint_gold("bronze", (176, 104, 48), (206, 132, 66), (84, 42, 18)),
        "ruby": paint_gold("ruby", (206, 34, 40), (240, 66, 58), (96, 8, 24)),
        "gem": paint_gold("gem", (24, 132, 196), (60, 190, 226), (10, 48, 110)),
        "leaf": paint_plant("leaf", (92, 164, 62), (150, 206, 88), (40, 98, 46)),
        "pink": paint_plant("pink", (244, 112, 158), (255, 164, 194), (184, 50, 104)),
        "white": paint_plant("white", (248, 244, 240), (255, 252, 248), (196, 190, 210)),
        "yellow": paint_plant("yellow", (255, 206, 66), (255, 226, 120), (220, 138, 30)),
        "purple": paint_plant("purple", (150, 96, 206), (186, 140, 232), (92, 48, 148)),
    }
    return [P[k] for k in KINDS]


# ---------------------------------------------------------------------------
# Meshes, unwrapping, baking
# ---------------------------------------------------------------------------

def to_object(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def only(*objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def assemble(g, mats, unwrapped=True):
    """The whole mesh of a group. The first copy of every piece gets a place on the picture, the others wait one picture further."""
    whole, count = [], 0
    for bm, mult, sharp, unwrap in g.pieces:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]) if unwrap else None
        me = bpy.data.meshes.new("p")
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-7], context="FACES")
        lay, src = bm.faces.layers.int.new("copy"), bm.faces.layers.int.new("src")
        un = bm.faces.layers.int.new("unwrap")
        for f in bm.faces:
            f.smooth = True
            f[un] = 1 if unwrap else 0
            f[src] = count
            count += 1
        bm.to_mesh(me)
        bm.free()
        acc = bmesh.new()
        for k in range(mult):
            n0 = len(acc.faces)
            m2 = me.copy()
            m2.transform(R(TAU * k / mult, 4, "Z"))
            acc.from_mesh(m2)
            bpy.data.meshes.remove(m2)
            acc.faces.ensure_lookup_table()
            lay = acc.faces.layers.int["copy"]
            for f in acc.faces[n0:]:
                f[lay] = k
        bmesh.ops.remove_doubles(acc, verts=acc.verts[:], dist=2e-4)
        for e in acc.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > rad(sharp):
                e.smooth = False
        bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new("p")
        acc.to_mesh(me)
        acc.free()
        whole.append(me)
    bm = bmesh.new()
    for me in whole:
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    o = to_object(g.name, bm)
    for m in mats:
        o.data.materials.append(m.mat)
    o.data.uv_layers["UVMap"].active = True
    if not unwrapped:
        return o
    # unwrap the first copies
    only(o)
    bpy.ops.object.mode_set(mode="EDIT")
    b = bmesh.from_edit_mesh(o.data)
    b.select_mode = {"FACE"}
    copy, un = b.faces.layers.int["copy"], b.faces.layers.int["unwrap"]

    def pick(test):
        for f in b.faces:
            f.select_set(False)
            f.hide_set(False)
        for f in b.faces:
            if test(f):
                f.select_set(True)
            else:
                f.hide_set(True)
        bmesh.update_edit_mesh(o.data)
    if any(f[un] == 1 for f in b.faces):
        pick(lambda f: f[copy] == 0 and f[un] == 1)
        bpy.ops.uv.smart_project(angle_limit=rad(68), island_margin=0.0, area_weight=0.3, scale_to_bounds=False)
        b = bmesh.from_edit_mesh(o.data)
        copy, un = b.faces.layers.int["copy"], b.faces.layers.int["unwrap"]
    pick(lambda f: f[copy] == 0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="SCALED", margin=0.0022, shape_method="CONVEX")
    b = bmesh.from_edit_mesh(o.data)
    for f in b.faces:
        f.hide_set(False)
    bmesh.update_edit_mesh(o.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


def share_uvs(o, g):
    """Each copy's corners take the UVs of the same corner of the first copy, one picture to the right."""
    me = o.data
    n = len(me.polygons)
    copy, src = np.empty(n, np.int32), np.empty(n, np.int32)
    me.attributes["copy"].data.foreach_get("value", copy)
    me.attributes["src"].data.foreach_get("value", src)
    uv = np.empty(n * 6, np.float32)
    me.uv_layers["UVMap"].data.foreach_get("uv", uv)
    uv = uv.reshape(n, 3, 2)
    first = np.full(src.max() + 1, -1)
    first[src[copy == 0]] = np.nonzero(copy == 0)[0]
    k = copy > 0
    uv[k] = uv[first[src[k]]] + (1, 0)
    me.uv_layers["UVMap"].data.foreach_set("uv", uv.ravel())


def bake(o, mats, g, size, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.use_denoising = False
    only(o)
    pics = {}
    nodes = []
    used = {p.material_index for p in o.data.polygons}
    for what, kind, n in (("shade", "EMIT", samples * 4), ("colour", "EMIT", 3), ("normal", "NORMAL", 3), ("rough", "EMIT", 3)):
        s = size if what in ("colour", "normal") else size // 2
        img = bpy.data.images.new(g.name + "_" + what, s, s, float_buffer=what == "shade")
        img.colorspace_settings.name = "sRGB" if what == "colour" else "Non-Color"
        for i in used:
            m = mats[i]
            m.look(what)
            t = m.nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            for x in m.nt.nodes:
                x.select = False
            t.select = True
            m.nt.nodes.active = t
            nodes.append((m, t))
        sc.cycles.samples = n
        t0 = time.time()
        bpy.ops.object.bake(type=kind, margin=max(4, s // 128), margin_type="EXTEND", use_clear=True)
        print(f"    {what}: {time.time() - t0:.0f} s", flush=True)
        for m, t in nodes:
            m.nt.nodes.remove(t)
        nodes.clear()
        a = np.empty(s * s * 4, np.float32)
        img.pixels.foreach_get(a)
        if what == "shade":  # smooth its grain, and hand it to the paints
            b = a.reshape(s, s, 4)
            for axis in (0, 1):
                b = (np.roll(b, 1, axis) + 2 * b + np.roll(b, -1, axis)) / 4
            img.pixels.foreach_set(b.ravel())
            for i in used:
                mats[i].shade(img)
            continue
        a = a.reshape(s, s, 4)[::-1, :, :3]
        from PIL import Image
        path = os.path.join(TEX, f"{g.name}_{what}.jpg")
        Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=90 if what != "normal" else 84, subsampling=0)
        bpy.data.images.remove(img)
        pics[what] = path
    return pics


def baked(name, pics=None, colour=None, metal=0.0, rough=0.5, alpha=1.0, emit=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value, p.inputs["Alpha"].default_value = metal, rough, alpha
    if colour:
        p.inputs["Base Color"].default_value = rgb(colour)
        if emit:
            p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = rgb(colour), emit

    def tex(path, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path)
        t.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        return t.outputs[0]
    pics = pics or {}
    if "colour" in pics:
        nt.links.new(tex(pics["colour"], False), p.inputs["Base Color"])
    if "normal" in pics:
        k = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex(pics["normal"], True), k.inputs["Color"])
        nt.links.new(k.outputs[0], p.inputs["Normal"])
    if "rough" in pics:
        s = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex(pics["rough"], True), s.inputs[0])
        nt.links.new(s.outputs[1], p.inputs["Roughness"])
        nt.links.new(s.outputs[2], p.inputs["Metallic"])
    return m


def disc(name, radius, z, segs=48, uv=None, bend=None):
    bm = new()
    l1 = bm.loops.layers.uv["UVMap"]
    c = bm.verts.new((0, 0, z))
    rim = []
    for k in range(segs):
        a = TAU * k / segs
        r = bend(a, radius, z) if bend else radius
        rim.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
    for k in range(segs):
        f = bm.faces.new((c, rim[k], rim[(k + 1) % segs]))
        q = int(k * 4 / segs)
        for l in f.loops:
            p = R(-q * TAU / 4, 3, "Z") @ l.vert.co
            l[l1].uv = (p.x / (R0 + 0.5), p.y / (R0 + 0.5)) if uv else (l.vert.co.x / 24 + 0.5, l.vert.co.y / 24 + 0.5)
    return to_object(name, bm)


def make(size=2048, samples=16, do_bake=True, log=print, unwrapped=True, names=None):
    """Builds everything into the open scene and returns {name: object} and where the water starts.
    names: bake only these groups and use the pictures in TEX for the others, so that groups can be baked in turns."""
    groups, lamp, water = build()
    mats = paints()
    objs = {}
    for g in groups:
        t = time.time()
        mine = unwrapped and (names is None or g.name in names)
        o = assemble(g, mats, mine)
        if mine:
            share_uvs(o, g)
        objs[g.name] = o
        log(f"{g.name}: {len(o.data.polygons)} triangles ({time.time() - t:.0f} s)")
    floor = disc("Mosaic", R0 + 0.45, FLOOR, 64, True)
    if do_bake:
        done = {}
        for g in groups:
            t = time.time()
            if names and g.name not in names:
                continue
            if names is not None and g.name not in names:
                done[g.name] = {k: os.path.join(TEX, f"{g.name}_{k}.jpg") for k in ("colour", "normal", "rough")}
                # the unwrap can come out differently each time, so the places on the pictures are kept with them
                objs[g.name].data.uv_layers["UVMap"].data.foreach_set("uv", np.load(os.path.join(TEX, g.name + "_uv.npy")))
                continue
            kept = np.empty(len(objs[g.name].data.loops) * 2, np.float32)
            objs[g.name].data.uv_layers["UVMap"].data.foreach_get("uv", kept)
            np.save(os.path.join(TEX, g.name + "_uv.npy"), kept)
            done[g.name] = bake(objs[g.name], mats, g, g.size * size // 2048, samples)
            log(f"{g.name}: baked ({time.time() - t:.0f} s)")
        if names:
            return objs, water
        for g in groups:
            o = objs[g.name]
            uv = o.data.uv_layers["UVMap"].data
            for p in o.data.polygons:
                if sum(uv[l].uv.x for l in p.loop_indices) / 3 > 1:
                    for l in p.loop_indices:
                        uv[l].uv.x -= 1
                p.material_index = 0
            o.data.materials.clear()
            o.data.materials.append(baked(g.name, done[g.name]))
            o.data.uv_layers.remove(o.data.uv_layers["Art"])
    else:
        for m in mats:
            m.look("normal")
    floor.data.materials.append(baked("Mosaic", {"colour": mosaic(os.path.join(TEX, "mosaic.jpg"), size)}, rough=0.35))
    objs["Mosaic"] = floor
    acc = bmesh.new()
    me = bpy.data.meshes.new("l")
    lamp.to_mesh(me)
    for k in range(4):
        m2 = me.copy()
        m2.transform(R(TAU * k / 4, 4, "Z"))
        acc.from_mesh(m2)
    for f in acc.faces:
        f.smooth = True
        f.material_index = 0
    objs["LampGlass"] = to_object("LampGlass", acc)
    objs["LampGlass"].data.materials.append(baked("LampGlass", colour=(255, 232, 178), rough=0.2, emit=0.6))
    parts = [disc("Water", R0 - 0.3, BASIN, 64, bend=lobe), disc("w", 4.72, BOWL1, 48), disc("w", 2.5, BOWL2, 32)]
    only(*parts)
    bpy.ops.object.join()
    objs["Water"] = parts[0]
    parts[0].data.materials.append(baked("Water", colour=(120, 214, 226), rough=0.03, alpha=0.4))
    return objs, water


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    names = [n for n in arg("--bake", "-").split(",") if n] if "--bake" in sys.argv else None
    objs, water = make(arg("--size", 2048), arg("--samples", 16), "--no-bake" not in sys.argv, names=names)
    if names:
        sys.exit()
    print("water:", water)
    total = sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in objs.values())
    print("triangles:", total)
    if "--no-export" not in sys.argv:
        only(*objs.values())
        bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_image_format="AUTO",
                                  export_jpeg_quality=92, export_animations=False)
        print(OUT, os.path.getsize(OUT) // 1024, "KB")
    if "--blend" in sys.argv:
        bpy.ops.wm.save_as_mainfile(filepath=arg("--blend", ""), compress=False)
