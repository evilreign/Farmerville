"""Farmerville world portal: the round stone archway with its blue swirl, the
ticket booth and Tilly the ticket seller.

Run (Blender 5.x as a Python module):
    python assets/blender/portal.py                          # atlas + export + verify + previews
    python assets/blender/portal.py --only NPC_Tickets --previews tickets
Options: --only A,B  --no-export  --no-preview  --previews portal,tickets,tilly  --scale 50

Same conventions as market.py (1 m = 1 stud, origin at the bottom centre, front
faces Blender -Y, one material per mesh object) and built with its helpers.

The game (src/server/World/Portal.luau) relies on these mesh names:
  Portal_Arch    Stone, Runes, Crystals, Vines, SwirlBack, SwirlArms1..3, SwirlCore
                 The Swirl*, Runes and Crystals meshes have no picture: the game
                 makes them Neon. Each SwirlArms mesh turns round SwirlCore.
  Stall_Tickets  Frame, Awning, Sign, Goods, Glass
  NPC_Tickets    Body, Head, Tickets
Crystals, Sign and Tickets all sit on the front side, so the game can tell which
way an imported model faces.
"""
import argparse
import math
import os
import random
import sys

import bpy  # noqa: I001  (bmesh and mathutils come with it)
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import market as K  # noqa: E402
import market_textures as MT  # noqa: E402
from market import M, Acc, box, cage, cyl, lathe, limb, prism, sheet, sphere, tube  # noqa: E402
from small_assets import clear_scene, export_asset, srgb, tex_material, tri_count  # noqa: E402

ATLAS = os.path.join(K.TEX, "portal_atlas.png")
PREV = K.PREV

# ---------------------------------------------------------------------------
# Atlas: the market atlas with cells this set doesn't use painted over
# ---------------------------------------------------------------------------


def cell_rock(S, params, rng):
    """Lilac-grey stone: light gradient, soft chips and a mossy tint on top."""
    base, moss = params
    u, v = MT.coords(S)
    col = MT.light_grad(base, v, 0.74, 1.12) * MT.brush_field(S, rng, n=90, ln=(0.08, 0.22), wd=(0.05, 0.12), amp=0.1)[..., None]
    for _ in range(7):  # pale worn chips, each with a cool shadow below
        cx, cy, r = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.8), rng.uniform(0.03, 0.08)
        col = MT.paint(col, MT.blob(u, v, cx, cy - r * 0.5, r * 1.5, r), (96, 94, 124), 0.3)
        col = MT.paint(col, MT.blob(u, v, cx, cy, r * 1.4, r * 0.7), (206, 204, 222), 0.4)
    if moss:
        edge = 0.72 + 0.09 * np.sin(u * 17 + rng.uniform(0, 6)) + 0.05 * np.sin(u * 41)
        col = MT.paint(col, MT.smooth(edge - 0.05, edge + 0.08, v), (124, 172, 74), 0.85)
    return MT.top_edge(MT.bottom_shade(col, v), v)


def cell_ticket(S, _params, rng):
    """A gold-edged cream ticket with a blue star."""
    u, v = MT.coords(S)
    col = MT.light_grad((250, 236, 200), v, 0.94, 1.04)
    border = np.maximum(np.abs(u - 0.5), np.abs(v - 0.5))
    col = MT.paint(col, ((border > 0.38) & (border < 0.43)).astype(np.float32), (220, 160, 60))
    ang = np.arctan2(v - 0.5, u - 0.5) - math.pi / 2
    rad = np.hypot(u - 0.5, v - 0.5)
    k = np.abs(((ang / (2 * math.pi / 5)) % 1.0) - 0.5) * 2  # 1 at a point, 0 between
    col = MT.paint(col, (rad < 0.12 + 0.15 * k ** 1.3).astype(np.float32), (52, 120, 206))
    return col


def cell_face_tilly(S, _params, rng):
    # Marina's face drawing (lashes, dark brows) on a lighter skin.
    return MT.cell_face(S, ("skin_b", "marina"), rng)


NEW_CELLS = {  # market cell to replace -> (name, painter, params)
    "face_rosie": ("face_tilly", cell_face_tilly, None),
    "face_fenwick": ("rock_a", cell_rock, ((158, 156, 182), False)),
    "face_marina": ("rock_b", cell_rock, ((140, 139, 168), False)),
    "face_barley": ("rock_moss", cell_rock, ((154, 152, 178), True)),
    "face_mason": ("rock_dark", cell_rock, ((112, 112, 144), False)),
    "cork": ("ticket", cell_ticket, None),
}


def setup_cells():
    for old, (new, painter, params) in NEW_CELLS.items():
        i = MT.INDEX.pop(old)
        MT.PAINTERS[new] = painter
        MT.CELLS[i] = (new, new, params)
        MT.INDEX[new] = i


def make_atlas():
    S = MT.CS * MT.GRID
    img = np.zeros((S, S, 3), np.uint8)
    for i, (_, kind, params) in enumerate(MT.CELLS):
        cell = MT.PAINTERS[kind](MT.CS, params, random.Random(1000 + i))
        c, r = i % MT.GRID, i // MT.GRID
        img[r * MT.CS:(r + 1) * MT.CS, c * MT.CS:(c + 1) * MT.CS] = np.clip(cell, 0, 255).astype(np.uint8)
    Image.fromarray(img).filter(ImageFilter.GaussianBlur(0.6)).save(ATLAS)


_MATS = {}


def atlas_mat():
    if "atlas" not in _MATS:
        _MATS["atlas"] = tex_material("portal_atlas", ATLAS, rough=0.85)
    return _MATS["atlas"]


def glow_mat(name, rgb, strength):
    """Plain glowing colour: the game swaps it for Neon in the same colour."""
    if name not in _MATS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = srgb(rgb)
        b.inputs["Emission Color"].default_value = srgb(rgb)
        b.inputs["Emission Strength"].default_value = strength
        _MATS[name] = m
    return _MATS[name]


# ---------------------------------------------------------------------------
# Portal
# ---------------------------------------------------------------------------
CZ = 9.4            # height of the ring's centre
R_IN, R_OUT = 7.6, 10.0
SWIRL_R = 7.7       # tucked just behind the ring's inner edge
N_STONES = 18


def polar(r, a, y=0.0):
    return Vector((math.cos(a) * r, y, CZ + math.sin(a) * r))


def arc_block(a0, a1, r0, r1, depth, bv=0.16, segs=2):
    """One wedge-shaped stone of the ring."""
    bm = bmesh.new()
    loops = []
    for y in (-depth / 2, depth / 2):
        ring = [bm.verts.new(polar(r0, a0 + (a1 - a0) * k / segs, y)) for k in range(segs + 1)]
        ring += [bm.verts.new(polar(r1, a1 + (a0 - a1) * k / segs, y)) for k in range(segs + 1)]
        loops.append(ring)
    n = len(loops[0])
    bm.faces.new(loops[0])
    bm.faces.new(loops[1][::-1])
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((loops[0][k2], loops[0][k], loops[1][k], loops[1][k2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    sharp = [e for e in bm.edges if e.calc_face_angle(0) > math.radians(35)]
    K.bevel(bm, sharp, bv, 2)
    return bm


def boulder(r, seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in bm.verts:
        v.co *= rng.uniform(0.86, 1.08)
        v.co.z *= 0.72
    return bm


RUNES = [  # strokes in a 1 x 1 box
    [((0, -0.5), (0, 0.5)), ((0, 0.5), (0.35, 0.15)), ((0, 0.1), (0.35, -0.25))],
    [((-0.3, -0.5), (-0.3, 0.5)), ((0.3, -0.5), (0.3, 0.5)), ((-0.3, 0.2), (0.3, -0.2))],
    [((0, -0.5), (0, 0.5)), ((-0.35, 0.1), (0, 0.5)), ((0.35, 0.1), (0, 0.5))],
    [((-0.3, -0.5), (0.3, 0.5)), ((0.3, -0.5), (-0.3, 0.5))],
    [((0, 0.5), (0.35, 0)), ((0.35, 0), (0, -0.5)), ((0, -0.5), (-0.35, 0)), ((-0.35, 0), (0, 0.5))],
    [((-0.25, -0.5), (-0.25, 0.5)), ((-0.25, 0.5), (0.3, 0.2)), ((0.3, 0.2), (-0.25, 0))],
]


def crystal(a, T, h, r):
    a.add(lathe([(r * 0.7, 0), (r, h * 0.3), (r * 0.8, h * 0.72), (0, h)], 6), T, "blue", "cyl")


def swirl(arms, r0, r1, sweep, width, thick, phase, segs=34):
    """Tapered spiral arms, solid so both faces of the portal show them."""
    a = Acc()
    for arm in range(arms):
        bm = bmesh.new()
        rows = []
        for i in range(segs + 1):
            t = i / segs
            r = r0 * (r1 / r0) ** t
            th = phase + 2 * math.pi * arm / arms + sweep * t
            w = max(0.02, width * (0.25 + 0.75 * r / r1) * math.sin(math.pi * min(1.0, t * 0.93 + 0.07)) ** 0.7)
            ro, ri = min(r + w, SWIRL_R), max(r - w, 0.05)
            bulge = thick * (0.6 + 0.4 * math.sin(math.pi * t))
            rows.append([bm.verts.new(polar(ro, th)), bm.verts.new(polar(r, th, -bulge / 2)),
                         bm.verts.new(polar(ri, th)), bm.verts.new(polar(r, th, bulge / 2))])
        for p, q in zip(rows, rows[1:]):
            for k in range(4):
                bm.faces.new((p[k], p[(k + 1) % 4], q[(k + 1) % 4], q[k]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1][::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        a.add(bm, M(), "blue", "xz")
    return a


def disc(r, thick, sides=48):
    return M(0, 0, CZ, rx=90) @ M(0, 0, -thick / 2), cyl(r, r, thick, sides, 0)


def make_portal():
    st, ru, cr, vi = Acc(), Acc(), Acc(), Acc()
    rng = random.Random(5)
    step = 2 * math.pi / N_STONES
    top = N_STONES // 4  # index whose centre is straight up
    for i in range(N_STONES):
        mid = math.pi / 2 + (i - top) * step
        a0, a1 = mid - step / 2 + 0.012, mid + step / 2 - 0.012
        if i == top:
            continue  # the keystone goes here
        depth = 3.3 if i % 2 else 2.9
        r1 = R_OUT + (0.25 if i % 2 else 0.0) + rng.uniform(-0.08, 0.1)
        mossy = math.sin(mid) > 0.3 and i % 3 != 0
        cell = "rock_moss" if mossy else ("rock_a" if i % 2 else "rock_b")
        T = Matrix.Translation(polar(0, 0)) @ Matrix.Rotation(rng.uniform(-0.012, 0.012), 4, "X") @ Matrix.Translation(-polar(0, 0))
        st.add(K.floor_clamp(arc_block(a0, a1, R_IN, r1, depth)), T, cell)
        if math.sin(mid) > -0.72:  # a rune on both faces of each stone clear of the steps
            for side in (-1, 1):
                for (p, q) in RUNES[i % len(RUNES)]:
                    F = Matrix.Translation(polar((R_IN + R_OUT) / 2 + 0.1, mid, side * (depth / 2 + 0.02))) \
                        @ Matrix.Rotation(-(mid - math.pi / 2), 4, "Y")
                    v0, v1 = (Vector((s[0] * 1.15, 0, s[1] * 1.25)) for s in (p, q))
                    ru.add(tube([v0, v1], 0.085, 6), F, "blue", "cyl")
    # solid mortar behind the joints, so no daylight shows between the stones
    for i in range(36):
        a0 = 2 * math.pi * i / 36
        st.add(K.floor_clamp(arc_block(a0, a0 + 2 * math.pi / 36 + 0.002, R_IN + 0.1, R_OUT - 0.3, 2.4, 0.0, 1)), M(), "rock_dark")
    # dark inner lip that frames the swirl
    for i in range(24):
        a0 = 2 * math.pi * i / 24
        st.add(K.floor_clamp(arc_block(a0, a0 + 2 * math.pi / 24, R_IN - 0.35, R_IN + 0.3, 1.9, 0.08, 1)), M(), "rock_dark")
    # keystone with a crystal on each face
    st.add(prism([(-1.35, -1.75), (1.35, -1.75), (1.85, 1.75), (0, 2.35), (-1.85, 1.75)], 4.0, 0.22), M(0, 0, CZ + 9.0), "rock_moss", "xz", back_ny=2)
    for side in (-1, 1):
        ru.add(lathe([(0, -0.95), (0.62, 0), (0, 0.95)], 6, rx=1.0, ry=0.5), M(0, side * 2.02, CZ + 9.1), "blue", "cyl")
        for k in range(8):
            t = 2 * math.pi * k / 8
            st.add(box(0.42, 0.3, 0.26, 0.06), M(math.cos(t) * 0.98, side * 2.02, CZ + 9.1 + math.sin(t) * 1.2, ry=-math.degrees(t) + 90), "gold")
    # steps, front and back
    for k, (w, d, h) in enumerate(((17.0, 9.6, 0.7), (15.0, 7.4, 1.4), (13.2, 5.2, 2.1))):
        n = 5 - k
        for i in range(n):
            bw = w / n
            st.add(box(bw - 0.06, d + rng.uniform(-0.15, 0.15), h, 0.13, 2), M(-w / 2 + bw * (i + 0.5), 0, h / 2), ("rock_a", "rock_b")[(i + k) % 2])
    # boulders and glowing crystals at the feet; the front gets the bigger clusters
    for (x, y, r, s) in ((-9.6, -2.6, 1.35, 1), (-10.2, 0.9, 1.6, 2), (-8.6, -3.9, 0.8, 3), (9.7, -2.4, 1.5, 4), (10.2, 1.2, 1.3, 5), (8.8, 3.2, 0.9, 6), (-8.9, 3.0, 0.9, 7)):
        st.add(K.floor_clamp(boulder(r, s)), M(x, y, r * 0.35, rz=40 * s), "rock_moss" if s % 2 else "rock_a")
    for (x, y, h, r, tx, ty) in ((-9.0, -3.5, 2.5, 0.42, -12, 14), (-9.9, -3.7, 1.6, 0.32, -28, 18), (-8.3, -4.2, 1.2, 0.26, 14, 20),
                                 (9.0, -3.6, 2.2, 0.4, 14, 12), (9.9, -3.4, 1.5, 0.3, 30, 8), (8.4, -4.2, 1.0, 0.24, -12, 22)):
        crystal(cr, M(x, y, -0.1, ry=tx, rx=ty), h, r)
    # leafy vines climbing the ring
    for (deg0, deg1, y, seed) in ((205, 118, -1.55, 1), (-22, 38, -1.55, 2), (200, 150, 1.55, 3), (-18, 52, 1.55, 4)):
        r2 = random.Random(seed)
        pts = [polar(R_OUT + 0.05 + 0.3 * math.sin(k * 1.3), math.radians(deg0 + (deg1 - deg0) * k / 12), y * (1.0 + 0.12 * math.sin(k))) for k in range(13)]
        vi.add(tube(pts, [0.13 - 0.007 * k for k in range(13)], 5), M(), "leaf_dark", "cyl")
        for k, p in enumerate(pts[1:]):
            K.leafy_plant(vi, Matrix.Translation(p) @ M(rx=90 if y < 0 else -90, rz=r2.uniform(0, 360)), n=5, length=0.8, width=0.46, up=24,
                          cell="leaf" if k % 2 else "leaf_dark", seed=seed * 20 + k)
            if k % 4 == 1:
                K.flower_head(vi, Matrix.Translation(p + Vector((0, 0.3 if y > 0 else -0.3, 0))) @ M(rx=90 if y < 0 else -90), 0.3, 5, "white", "yellow")
    # the swirl
    back = Acc()
    T, d = disc(SWIRL_R, 0.16)
    back.add(d, T, "navy", "cyl")
    core = Acc()
    core.add(lathe([(0, -0.55), (0.6, -0.4), (0.95, 0), (0.6, 0.4), (0, 0.55)], 24), M(0, 0, CZ, rx=90), "white", "cyl")
    objs = [
        st.build("Stone", atlas_mat()), vi.build("Vines", atlas_mat()),
        ru.build("Runes", glow_mat("rune", (110, 214, 255), 2.0)),
        cr.build("Crystals", glow_mat("crystal", (92, 190, 255), 1.2), 25),
        back.build("SwirlBack", glow_mat("swirl_back", (14, 44, 140), 0.5)),
        swirl(8, 0.6, 7.65, 4.4, 1.75, 0.5, 0.0).build("SwirlArms1", glow_mat("swirl_1", (28, 104, 226), 0.8)),
        swirl(8, 0.8, 7.55, 4.3, 0.72, 0.8, 0.12).build("SwirlArms2", glow_mat("swirl_2", (96, 200, 255), 1.1)),
        swirl(6, 1.0, 7.0, 3.9, 0.22, 1.05, 0.2).build("SwirlArms3", glow_mat("swirl_3", (226, 248, 255), 1.4)),
        core.build("SwirlCore", glow_mat("swirl_core", (236, 250, 255), 1.6)),
    ]
    return objs


# ---------------------------------------------------------------------------
# Ticket booth (about 9.4 wide, 7 deep): front faces -Y
# ---------------------------------------------------------------------------

def make_booth():
    fr, aw, sg, g, gl = Acc(), Acc(), Acc(), Acc(), Acc()
    X, Y = 3.9, 2.6
    fr.add(box(2 * X + 1.0, 2 * Y + 1.0, 0.4, 0.08), M(0, 0, 0.2), "rock_a", "box")
    fr.add(box(2 * X + 0.2, 2 * Y + 0.2, 0.12, 0.03), M(0, 0, 0.42), "planks", "box", top="planks", top_full=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            fr.add(cyl(0.34, 0.3, 8.3, 10, 0.05), M(sx * X, sy * Y, 0.4), "cream", "cyl")
            fr.add(cyl(0.5, 0.42, 0.5, 10, 0.06), M(sx * X, sy * Y, 0.4), "gold", "cyl")
            fr.add(cyl(0.38, 0.52, 0.4, 10, 0.06), M(sx * X, sy * Y, 8.2), "gold", "cyl")
    # panelled counter wrapping the front, half walls at the sides, full back wall
    H = 2.55
    fr.add(box(2 * X - 0.4, 0.5, H, 0.05), M(0, -Y, 0.45 + H / 2), "navy")
    fr.add(box(2 * X + 0.7, 1.5, 0.3, 0.1, 2), M(0, -Y - 0.1, 0.45 + H + 0.1), "wood_light", "box", top="planks", top_full=True)
    for i in range(3):
        x = (i - 1) * 2.4
        fr.add(box(2.0, 0.1, 1.8, 0.04), M(x, -Y - 0.27, 1.72), "blue")
        for sz in (-1, 1):
            fr.add(box(2.2, 0.14, 0.15, 0.03), M(x, -Y - 0.29, 1.72 + sz * 0.92), "gold", "along")
        for sx in (-1, 1):
            fr.add(box(0.17, 0.18, 2.05, 0.03), M(x + sx * 1.03, -Y - 0.29, 1.72), "gold")
    for sx in (-1, 1):
        fr.add(box(0.4, 2 * Y - 0.4, H, 0.05), M(sx * X, 0, 0.45 + H / 2), "navy")
        fr.add(box(0.6, 2 * Y - 0.4, 0.2, 0.05), M(sx * X, 0, 0.45 + H + 0.05), "gold")
        fr.add(prism([(-1.5, -0.8), (1.5, -0.8), (1.5, -0.25), (1.3, 0), (1.5, 0.25), (1.5, 0.8), (-1.5, 0.8), (-1.5, 0.25), (-1.3, 0), (-1.5, -0.25)], 0.12, 0.03),
               M(sx * (X + 0.25), 0, 1.75, rz=90 * sx) @ M(ry=-10), "ticket", "xz", back_ny=2)
    fr.add(box(2 * X - 0.4, 0.3, 7.8, 0.05), M(0, Y, 0.45 + 3.9), "planks", "box", rot=True)
    fr.add(box(2 * X - 0.2, 0.42, 0.34, 0.05), M(0, Y, 0.45 + H), "gold", "along")
    # the outside of the back wall: a big ticket between two trim boards
    fr.add(prism([(-2.6, -1.35), (2.6, -1.35), (2.6, -0.4), (2.3, 0), (2.6, 0.4), (2.6, 1.35), (-2.6, 1.35), (-2.6, 0.4), (-2.3, 0), (-2.6, -0.4)], 0.18, 0.05),
           M(0, Y + 0.24, 5.9, ry=-6), "ticket", "xz", back_ny=2)
    # beams and the striped hip roof
    for sy in (-1, 1):
        fr.add(box(2 * X + 0.9, 0.42, 0.42, 0.06), M(0, sy * Y, 8.7), "wood", "along")
    for sx in (-1, 1):
        fr.add(box(0.42, 2 * Y + 0.4, 0.42, 0.06), M(sx * X, 0, 8.7), "wood")
    ex, ey, ze, zt = X + 0.9, Y + 1.0, 8.75, 11.6
    corners = [Vector((-ex, -ey, ze)), Vector((ex, -ey, ze)), Vector((ex, ey, ze)), Vector((-ex, ey, ze))]
    for s in range(4):
        p, q = corners[s], corners[(s + 1) % 4]
        rows = []
        for j in range(7):
            t = j / 6
            k = (1 - t) ** 1.35 * 0.9 + 0.1 * (1 - t)  # sweeps up to a point like a tent
            rows.append([(p.lerp(q, i / 8).x * k, p.lerp(q, i / 8).y * k, ze + (zt - ze) * t) for i in range(9)])
        # u runs along the eave so the stripes climb to the peak
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        for flip in (False, True):
            vr = [[bm.verts.new(c) for c in row] for row in rows]
            for j in range(6):
                for i in range(8):
                    quad = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                    f = bm.faces.new([vr[a][b] for a, b in (quad[::-1] if flip else quad)])
                    for l, (a, b) in zip(f.loops, quad[::-1] if flip else quad):
                        l[uvl].uv = MT.cell_uv("stripe_blue", b / 8, 0.15 + 0.8 * a / 6)
        me = bpy.data.meshes.new("roof")
        bm.to_mesh(me)
        aw.bm.from_mesh(me)
        bm.free()
        L = (q - p).length
        ang = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
        for k in range(MT.STRIPES):
            K.stripe_scallop(aw, M(p.x, p.y, ze + 0.04, rz=ang) @ M(k * L / MT.STRIPES, 0, 0), L / MT.STRIPES, 0.5, k, "stripe_blue", 0.35)
    aw.add(sphere(0.42, 10, 7), M(0, 0, zt + 0.15), "gold", "cyl")
    aw.add(lathe([(0.16, 0), (0.1, 0.5), (0, 1.0)], 8), M(0, 0, zt + 0.4), "gold", "cyl")
    # sign over the front eave
    sg.add(box(6.6, 0.3, 1.7, 0.1, 2), M(0, -ey - 0.12, ze + 0.95), "gold", "box", front="sign", back="sign")
    for sx in (-1, 1):
        fr.add(box(0.22, 1.5, 0.22, 0.03), M(sx * 2.4, -ey + 0.7, ze + 0.75), "iron")
    # counter goods: ticket roll, brass bell, stacks of tickets, a plant
    ct = 0.45 + H + 0.25
    g.add(cyl(0.5, 0.5, 0.34, 16, 0.04), M(-2.6, -Y - 0.02, ct + 0.52, rx=90) @ M(0, 0, -0.17), "ticket", "cyl")
    g.add(cyl(0.16, 0.16, 0.5, 8, 0.02), M(-2.6, -Y - 0.02, ct + 0.52, rx=90) @ M(0, 0, -0.25), "wood_dark", "cyl")
    for sy in (-1, 1):
        g.add(box(0.16, 0.08, 0.6, 0.02), M(-2.6, -Y - 0.02 + sy * 0.26, ct + 0.28), "wood_dark")
    g.add(sheet([[(-0.22, 0, 0), (0.22, 0, 0)], [(-0.22, -0.3, 0.06), (0.22, -0.3, 0.06)], [(-0.22, -0.62, 0.02), (0.22, -0.62, 0.02)]]),
          M(-2.0, -Y - 0.1, ct + 0.05, rz=20), "ticket", "xy")
    g.add(cyl(0.42, 0.42, 0.1, 14, 0.03), M(1.2, -Y - 0.3, ct), "wood_dark", "cyl")
    g.add(lathe([(0.36, 0), (0.34, 0.12), (0.24, 0.26), (0, 0.32)], 14), M(1.2, -Y - 0.3, ct + 0.1), "gold", "cyl")
    g.add(cyl(0.07, 0.07, 0.12, 8, 0.02), M(1.2, -Y - 0.3, ct + 0.4), "red", "cyl")
    for k in range(3):
        g.add(box(0.9, 0.5, 0.12, 0.03), M(0.05 + 0.03 * k, -Y - 0.2, ct + 0.07 + 0.12 * k, rz=8 - 9 * k), "white", "box", top="ticket", top_full=True)
    K.pot_plant(g, M(2.8, -Y - 0.05, ct), 0.32, 0.5, "terracotta", "leaf", "yellow", 3)
    # posters inside the back wall: one for each world
    for x, c in ((-2.3, "leaf"), (0, "orange"), (2.3, "purple")):
        g.add(box(1.7, 0.08, 2.2, 0.03), M(x, Y - 0.2, 6.2), "white")
        g.add(box(1.4, 0.06, 1.3, 0.02), M(x, Y - 0.25, 6.45), c)
        g.add(cyl(0.28, 0.28, 0.06, 12, 0), M(x + 0.3, Y - 0.27, 6.75, rx=90), "yellow", "cyl")
        g.add(box(1.1, 0.06, 0.14, 0.02), M(x, Y - 0.25, 5.45), "charcoal")
    # travel trunks beside the booth
    for (z, w, d, h, c, rz) in ((0, 1.7, 1.15, 1.1, "brown_cloth", 8), (1.12, 1.35, 0.95, 0.8, "red", -10)):
        T = M(X + 1.05, -1.0, z, rz=90 + rz)
        g.add(box(w, d, h, 0.12, 2), T @ M(0, 0, h / 2), c)
        for sx in (-1, 1):
            g.add(box(0.16, d + 0.06, h + 0.05, 0.03), T @ M(sx * w * 0.3, 0, h / 2), "gold")
        g.add(tube([(-0.25, 0, 0), (-0.2, 0, 0.18), (0.2, 0, 0.18), (0.25, 0, 0)], 0.05, 5), T @ M(0, 0, h), "wood_dark", "cyl")
    for sx in (-1, 1):
        K.lantern(g, gl, M(sx * (X - 0.7), -Y - 0.4, 8.45), 0.95, "iron")
    return [fr.build("Frame", atlas_mat()), aw.build("Awning", atlas_mat()), sg.build("Sign", atlas_mat()), g.build("Goods", atlas_mat()),
            gl.build("Glass", atlas_mat())]


# ---------------------------------------------------------------------------
# Tilly, the ticket seller: navy conductor's uniform, cap and ticket satchel
# ---------------------------------------------------------------------------

def make_tilly():
    b, h, t = Acc(), Acc(), Acc()
    K.body_base(b, dict(shoes="charcoal", legs="navy", skirt="navy", shirt="navy", collar="white"))
    b.add(lathe([(0.9, 2.12), (0.95, 2.18), (0.95, 2.36), (0.9, 2.42)], 20, True, True, 1.0, 0.8), M(), "gold", "cyl")
    b.add(lathe([(1.11, 0.98), (1.135, 1.06), (1.09, 1.2)], 20, False, False, 1.0, 0.89), M(), "gold", "cyl")
    K.front_sheet(b, [(2.45, 0.9, 0.7, 0.0), (2.9, 0.965, 0.735, 0.0), (3.3, 0.9, 0.67, 0.0)], 14, "white", 4)
    b.add(prism([(-0.13, 0), (0.13, 0), (0.17, -0.55), (0, -0.75), (-0.17, -0.55)], 0.07, 0.02), M(0, -0.76, 3.26, rx=-6), "red", "xz")
    for sx in (-1, 1):
        for z in (2.5, 2.8, 3.1):
            b.add(sphere(0.075, 8, 5), M(sx * 0.42, -0.66 - 0.02 * (z - 2.5), z), "gold", "cyl")
        b.add(box(0.42, 0.5, 0.1, 0.04), M(sx * 0.7, 0, 3.42, ry=sx * 22), "gold")
    K.arm(b, -1, "down", "navy", "skin_b")
    K.arm(b, 1, "hold", "navy", "skin_b")
    # satchel on a strap across the body
    K.strap(b, [(0.55, 0.3, 3.45), (0.42, -0.5, 3.36), (-0.1, -0.79, 2.9), (-0.7, -0.62, 2.3), (-0.98, -0.2, 1.95)], "wood", 0.1, 0.05)
    K.strap(b, [(0.55, 0.3, 3.45), (0.1, 0.74, 2.9), (-0.7, 0.6, 2.3), (-0.98, 0.1, 1.95)], "wood", 0.1, 0.05)
    b.add(box(0.34, 0.95, 0.75, 0.1, 2), M(-1.16, -0.05, 1.62, ry=8), "wood")
    b.add(box(0.4, 0.99, 0.36, 0.08), M(-1.17, -0.05, 1.86, ry=8), "wood_dark")
    b.add(sphere(0.08, 8, 5), M(-1.38, -0.05, 1.7), "gold", "cyl")
    K.head(h, "face_tilly", "skin_b")
    K.hair_cap(h, "hair_brown", 3.75)
    for sx in (-1, 1):  # bob that curls in at the jaw
        h.add(limb([(sx * 0.86, 0.12, 4.5), (sx * 0.98, 0.02, 4.0), (sx * 0.84, -0.12, 3.6)], [0.22, 0.24, 0.15], 6, 1), M(), "hair_brown", "cyl")
    # conductor's cap: gold band, wide flat crown, dark peak and a badge
    T = M(0, 0.03, 4.9, rx=-5) @ M(0, 0, -4.9)
    h.add(lathe([(1.0, 4.72), (1.03, 4.8), (1.03, 5.1), (1.24, 5.36), (1.2, 5.5), (0.7, 5.62), (0, 5.64)], 18, True, False), T, "navy", "cyl")
    h.add(lathe([(1.045, 4.84), (1.05, 5.02)], 18, False, False), T, "gold", "cyl")
    h.add(cage([(0, 0, 0, 0.72, 0.36), (0, -0.03, 0.06, 0.76, 0.4), (0, 0, 0.12, 0.66, 0.33)], 10, 1), T @ M(0, -0.95, 4.72, rx=14), "charcoal", "cyl")
    h.add(cyl(0.22, 0.22, 0.08, 12, 0.02), T @ M(0, -1.08, 5.08, rx=80), "gold", "cyl")
    h.add(cyl(0.12, 0.12, 0.1, 8, 0.02), T @ M(0, -1.1, 5.08, rx=80), "blue", "cyl")
    # a fan of tickets in the raised hand
    for k in range(3):
        T = M(0.8, -1.16 - 0.04 * k, 2.42, ry=(k - 1) * 24)
        t.add(prism([(-0.24, 0), (0.24, 0), (0.24, 0.78), (-0.24, 0.78)], 0.035, 0.008), T @ M(0, 0, 0.02), "ticket", "xz", back_ny=2)
    return [b.build("Body", atlas_mat()), h.build("Head", atlas_mat()), t.build("Tickets", atlas_mat())]


ASSETS = {"Portal_Arch": ("Portal", make_portal), "Stall_Tickets": ("Stalls", make_booth), "NPC_Tickets": ("NPCs", make_tilly)}


def fresh():
    clear_scene()
    K.reset_mats()
    _MATS.clear()


def export(name):
    folder, fn = ASSETS[name]
    fresh()
    objs = fn()
    for o in objs:  # flat on the ground, around the designed origin
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
    path = export_asset(name, objs, os.path.join(K.ROOT, folder))
    print("exported", path, "%d KB" % (os.path.getsize(path) // 1024))
    for o in objs:
        lo = [min(v.co[k] for v in o.data.vertices) for k in range(3)]
        hi = [max(v.co[k] for v in o.data.vertices) for k in range(3)]
        print("   %-11s %6d tris  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f" % (o.name, tri_count(o), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))


def place(name, x=0.0, y=0.0, z=0.0, yaw=0.0):
    """Imports the exported file, so previews show what Studio gets."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(K.ROOT, ASSETS[name][0], name + ".glb"))
    T = M(x, y, z, rz=yaw)
    for o in set(bpy.context.scene.objects) - before:
        if o.parent is None:
            o.matrix_world = T @ o.matrix_world


def grass():
    m = bpy.data.materials.new("grass")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = srgb((122, 176, 74))
    for o in bpy.context.scene.objects:
        if o.name.startswith("Ground"):
            o.data.materials.clear()
            o.data.materials.append(m)


SHOTS = {
    "portal": ((1500, 1000), ((-9, -46, 10), (5, 0, 8.2), 38)),
    "tickets": ((1300, 1000), ((-7, -23, 7.5), (0, 0, 5.4), 38)),
    "tilly": ((900, 1000), ((-2.5, -12, 4.2), (0, 0, 2.9), 48)),
}


def preview(kind, scale):
    fresh()
    res, shot = SHOTS[kind]
    K.setup_preview_scene([v * scale // 100 for v in res], 48)
    grass()
    if kind == "portal":
        place("Portal_Arch")
        place("Stall_Tickets", 17.5, -3, yaw=-14)
        place("NPC_Tickets", 17.6, -2.6, 0.48, yaw=-14)
    elif kind == "tickets":
        place("Stall_Tickets")
        place("NPC_Tickets", 0, 0.2, 0.48)
    else:
        place("NPC_Tickets")
    K.render(os.path.join(PREV, "portal_%s.png" % kind if kind != "portal" else "portal_lineup.png"), *shot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(ASSETS))
    ap.add_argument("--previews", default=",".join(SHOTS))
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--scale", type=int, default=100, help="preview size in percent")
    o = ap.parse_args()
    setup_cells()
    if not o.no_export:
        make_atlas()
        for name in o.only.split(","):
            export(name)
    if not o.no_preview:
        for kind in o.previews.split(","):
            preview(kind, o.scale)


if __name__ == "__main__":
    main()
