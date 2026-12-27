"""Hank's delivery truck and the boxes it takes away (docs/ORDERS.md).

    python assets/blender/order_truck.py                       # bake, export, check, previews
    python assets/blender/order_truck.py --draft               # small quick bake into /tmp/decor_draft
Options: --no-export (only the previews, from the last export)  --no-preview

Writes assets/Decor/FarmPack_OrderTruck.glb and assets/textures/order_truck.png. How packs work is in decor_pack.py. After changing where a
part turns, run assets/animation/decor_rig.py. Four models:
  Item_order_truck    TruckBody rocks on its wheels, with the glass, the lamps and the driver on it. TruckGate is hinged on the
                      body and TruckArm is the arm the driver waves with. TruckHubL and TruckHubR steer, the front wheels turn on them.
  Item_order_box_a, _b, _c    one order each. All three fill the same place in the bed, but _c is open and has things sticking out,
                      so it only goes on top.
The bed's floor, the hinge and the wheels are where src/shared/Config/OrderTruck.luau says: change both together.
Alex has trypophobia: no holes, pits or crowds of little round things in anything here.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
import plot_gate as G
from decor_pack import TAU, ball, moved, sol
from village_props import wood

T, R = Matrix.Translation, Matrix.Rotation
SIDE = R(math.pi / 2, 4, "Y")                                      # a lathe's axis laid across the truck

WHEEL = 1.18                                                       # radius
TRACK = 2.42                                                       # middle of a wheel from the middle of the truck
FRONT_AXLE, REAR_AXLE = -4.35, 4.0
FLOOR = 2.72                                                       # top of the bed's floor
HINGE = (0.0, 6.92, 2.7)
SHOULDER = (1.52, -1.0, 4.42)
SMOOTH = dict(ao_dist=0.7, ao_amt=0.5, edge_amt=0.22, top=0.1, edge_r=0.06)

D.B.PAINTS.update({
    "tk_teal": sol((44, 134, 138), (78, 172, 170), 0.5), "tk_teal_d": sol((32, 100, 108), (54, 130, 134), 0.5),
    "tk_cream": sol((232, 214, 176), (248, 234, 202), 0.5), "tk_chrome": sol((176, 184, 200), (228, 234, 242), 0.6),
    "tk_iron": sol((58, 58, 72), (92, 94, 110), 0.8), "tk_dark": sol((44, 40, 50), (66, 60, 72), 0.8), "tk_tyre": sol((52, 48, 58), (80, 76, 88), 1.0),
    "tk_seat": sol((142, 82, 50), (178, 112, 72), 0.8), "tk_brass": sol((214, 152, 58), (252, 208, 112), 0.8), "tk_ink": sol((92, 44, 24), (110, 56, 32), 0.8),
    "tk_deck": wood((168, 116, 72), (206, 152, 100), "x", 0.72), "tk_side": wood((172, 114, 66), (212, 154, 98), "h"), "tk_post": wood((118, 76, 48), (152, 104, 68), "v"),
    "tk_sign": wood((246, 214, 166), (255, 232, 194), "h", 9.0, (204, 180, 140), 0.5), "tk_gate": wood((172, 114, 66), (212, 154, 98), "h", 0.62),
    "tk_skin": sol((240, 194, 156), (255, 216, 180), 0.8), "tk_shirt": sol((186, 62, 50), (218, 92, 72), 0.8), "tk_denim": sol((66, 98, 150), (96, 132, 184), 0.8),
    "tk_hair": sol((112, 66, 40), (142, 90, 56), 1.0), "tk_straw": sol((222, 176, 92), (252, 216, 138), 1.2), "tk_band": sol((52, 128, 134), (76, 156, 160), 0.8),
    "bx_wood": wood((198, 142, 86), (230, 180, 122), "h", 0.44), "bx_top": wood((206, 150, 94), (236, 188, 130), "y", 0.44), "bx_edge": wood((146, 96, 58), (180, 126, 80), "h"),
    "bx_edgev": wood((146, 96, 58), (180, 126, 80), "v"), "bx_rope": sol((222, 190, 132), (246, 220, 168), 1.4), "bx_tag": sol((252, 238, 206), (255, 249, 230), 0.8),
    "bx_teal": wood((52, 138, 140), (82, 170, 168), "h", 0.44), "bx_tealt": wood((58, 146, 148), (90, 178, 176), "y", 0.44), "bx_red": sol((196, 58, 48), (226, 86, 68), 0.8),
    "bx_milk": sol((244, 240, 230), (255, 253, 247), 0.8), "bx_wool": sol((240, 230, 210), (255, 249, 236), 1.4), "bx_straw": ("hay", dict(c0=(222, 176, 80), c1=(252, 220, 128))),
})
for _k in ("tk_teal", "tk_teal_d", "tk_cream", "tk_chrome"):
    D.B.FINISH[_k] = SMOOTH
D.B.FINISH["tk_ink"] = dict(ao_dist=0.2, ao_amt=0.12, edge_amt=0.0, top=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def rounded_box(w, h, r, n=4):
    """Half the width, half the height and the corner's radius -> points going round."""
    out = []
    for cx, cy, a0 in ((w - r, h - r, 0), (-w + r, h - r, 90), (-w + r, -h + r, 180), (w - r, -h + r, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return out


def along(k, rows, key):
    """A soft body from slices across the truck: (y, half width, bottom, top, corner)."""
    k.loft([[(x, y, (z0 + z1) / 2 + z) for x, z in rounded_box(w, (z1 - z0) / 2, r, 6)] for y, w, z0, z1, r in rows], key)


def upward(k, rows, key, n=5):
    """The same from level slices: (z, half width, front, back, corner)."""
    k.loft([[(x, (y0 + y1) / 2 + y, z) for x, y in rounded_box(w, (y1 - y0) / 2, r, n)] for z, w, y0, y1, r in rows], key)


def star(r, inner=0.44):
    return [(math.sin(TAU * i / 10) * r * (1 if i % 2 == 0 else inner), math.cos(TAU * i / 10) * r * (1 if i % 2 == 0 else inner)) for i in range(10)]


def badge(k, M, r, key="tk_brass", deep=0.09):
    """A star lying on a board that faces -Y."""
    moved(k, M, lambda q: q.prism(star(r), -deep, 0.02, key, "Y", 0.02))


def words(k, text, height, M, key):
    """Carved letters, their middle at M's origin, on a board that faces M's -Y."""
    x = -sum(G.SHAPES[c]["w"] for c in text) * height / 2
    for c in text:
        N = M @ T((x, 0, -height / 2)) @ Matrix.Diagonal((height, 0.45, height, 1))
        before = set(k.bm.faces)
        moved(k, N, lambda q: G.letter(q, G.SHAPES[c]["rings"], (0, 0, 0)))
        for f in set(k.bm.faces) - before:
            f.material_index = k.mi(key)
        x += G.SHAPES[c]["w"] * height


def wheel(k, at, out):
    """Tyre, cream rim, teal cap. `out` is the side that is seen."""
    M = T(at) @ SIDE @ (R(0, 4, "X") if out > 0 else R(math.pi, 4, "X"))
    w = 0.44
    k.lathe([(0.7, -w), (WHEEL - 0.12, -w), (WHEEL, -w + 0.14), (WHEEL, w - 0.14), (WHEEL - 0.12, w), (0.74, w), (0.7, w - 0.08)], 26, "tk_tyre", M=M, closed=True)
    k.lathe([(0.72, w - 0.1), (0.62, w - 0.02), (0.54, w - 0.16), (0.4, w - 0.16), (0.36, w - 0.02), (0.0, w + 0.06)], 22, "tk_cream", M=M, caps=False)
    k.lathe([(0.72, -w + 0.1), (0.0, -w + 0.1)], 14, "tk_dark", M=M, caps=False)
    k.lathe([(0.34, w - 0.02), (0.3, w + 0.08), (0.16, w + 0.14), (0.0, w + 0.15)], 16, "tk_teal", M=M, caps=False)
    for i in range(5):                                             # spokes, so that you can see it turn
        a = TAU * i / 5
        k.box((0.15, 0.32, 0.07), (0.5 * math.cos(a), 0.5 * math.sin(a), w - 0.1), "tk_brass", 0.02, M=M @ T((0, 0, 0)))


def fender(k, side, axle, x0, x1, path):
    """A crowned strip that follows path [(y, z)] over a wheel."""
    rows = []
    n = len(path)
    for i, (y, z) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, n - 1)]
        L = math.dist(a, b)
        ny, nz = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        row = []
        for f, up in ((0, 0.0), (0.3, 0.14), (0.65, 0.12), (0.92, 0.0), (1.0, -0.16), (0.95, -0.2), (0.6, -0.02), (0.0, -0.1)):
            row.append((side * (x0 + (x1 - x0) * f), y + ny * up, z + nz * up))
        rows.append(row)
    k.loft(rows, "tk_teal_d")


# ---------------------------------------------------------------------------
# The truck
# ---------------------------------------------------------------------------
def nose(s):
    k = s("TruckBody")
    along(k, [(-6.32, 1.02, 1.75, 3.62, 0.42), (-6.2, 1.2, 1.62, 3.82, 0.5), (-5.6, 1.36, 1.55, 3.98, 0.55), (-4.4, 1.58, 1.5, 4.12, 0.58), (-2.95, 1.86, 1.5, 4.22, 0.6)], "tk_teal")
    along(k, [(-6.4, 0.86, 1.86, 3.5, 0.36), (-6.3, 0.98, 1.78, 3.6, 0.4), (-6.2, 0.98, 1.78, 3.6, 0.4)], "tk_cream")       # radiator
    for i in range(5):
        x = (i - 2) * 0.3
        k.box((0.13, 0.12, 1.24 - 0.09 * abs(i - 2)), (x, -6.42, 2.66), "tk_chrome", 0.04)
    badge(k, T((0, -6.43, 3.42)), 0.2)
    k.tube([(0, -6.1, 3.88), (0, -5.6, 3.99), (0, -4.4, 4.13), (0, -2.98, 4.23)], 0.06, "tk_cream", 8)
    k.lathe([(0.0, 0.0), (0.2, 0.0), (0.16, 0.16), (0.1, 0.22), (0.0, 0.23)], 14, "tk_brass", at=(0, -5.86, 3.92), caps=False)  # a pair of longhorns
    for q in (-1, 1):
        k.tube([(0, -5.86, 4.1), (q * 0.28, -5.88, 4.12), (q * 0.56, -5.92, 4.2), (q * 0.7, -5.94, 4.44)], [0.1, 0.1, 0.075, 0.02], "tk_brass", 10)
    for q in (-1, 1):
        k.box((0.86, 2.1, 0.14), (q * 2.5, -0.72, 1.3), "tk_teal_d", 0.05)                                                     # running board
        for i in range(3):                                         # louvres
            k.box((0.05, 0.62, 0.09), (q * (1.62 + 0.03 * i), -3.9, 3.2 - 0.26 * i), "tk_teal_d", 0.02)
        path = [(-6.08, 1.62)]
        for i in range(10):
            a = math.radians(170 - 128 * i / 9)
            path.append((FRONT_AXLE - 0.05 + math.cos(a) * 1.72, 1.2 + math.sin(a) * 1.66))
        path += [(-2.75, 1.86), (-2.35, 1.52), (-1.7, 1.38), (0.3, 1.36)]
        fender(k, q, FRONT_AXLE, 1.15, 3.02, path)
        for i in range(3):                                         # treads on the running board
            k.box((0.09, 1.7, 0.05), (q * (2.3 + 0.24 * i), -0.72, 1.53), "tk_chrome", 0.02)
        # lamp on the wing
        M = T((q * 1.86, -5.72, 3.3)) @ R(math.pi / 2, 4, "X")
        k.lathe([(0.0, -0.62), (0.2, -0.5), (0.4, -0.12), (0.46, 0.18)], 18, "tk_teal", M=M, caps=False)
        k.lathe([(0.46, 0.16), (0.52, 0.18), (0.52, 0.28), (0.42, 0.3), (0.42, 0.16)], 18, "tk_chrome", M=M, closed=True)
        k.tube([(q * 1.86, -5.6, 2.62), (q * 1.86, -5.6, 3.02)], 0.12, "tk_iron", 8)
        s("TruckLamps").lathe([(0.42, 0.2), (0.3, 0.3), (0.0, 0.35)], 18, "TruckLamps", M=M, caps=False)
    k.tube([(-2.62, -6.5, 1.62), (-2.3, -6.82, 1.62), (0, -6.95, 1.62), (2.3, -6.82, 1.62), (2.62, -6.5, 1.62)], 0.2, "tk_chrome", 10)
    for q in (-1, 1):
        k.box((0.26, 0.2, 0.86), (q * 0.95, -6.95, 1.72), "tk_chrome", 0.08, 2)
        k.box((0.24, 0.9, 0.2), (q * 0.95, -6.45, 1.56), "tk_iron", 0.03)


def cab(s):
    k = s("TruckBody")
    upward(k, [(1.46, 2.0, -3.0, 0.3, 0.3), (1.7, 2.1, -3.02, 0.34, 0.34), (3.0, 2.16, -3.02, 0.36, 0.36), (4.1, 2.1, -2.98, 0.34, 0.36), (4.24, 2.04, -2.92, 0.3, 0.34)], "tk_teal")
    k.box((3.7, 2.86, 0.05), (0, -1.28, 4.25), "tk_dark", 0.0)
    # pillars, leaning in a little, and the roof
    for q in (-1, 1):
        k.beam((q * 1.92, -2.78, 4.1), (q * 1.74, -2.2, 6.32), 0.26, 0.24, (0, -1, 0.2), "tk_teal", 0.05)
        k.beam((q * 1.94, 0.14, 4.1), (q * 1.78, 0.06, 6.32), 0.5, 0.24, (1, 0, 0), "tk_teal", 0.05)
        k.beam((q * 2.02, -2.8, 4.24), (q * 2.02, 0.2, 4.24), 0.16, 0.16, (0, 0, 1), "tk_cream", 0.04)
        for z in (2.02, 3.92):                                     # the door's seams and handle
            k.box((0.05, 2.2, 0.06), (q * 2.16, -1.32, z), "tk_teal_d", 0.0)
        for y in (-2.42, -0.22):
            k.box((0.05, 0.06, 1.9), (q * 2.16, y, 2.97), "tk_teal_d", 0.0)
        k.box((0.12, 0.5, 0.13), (q * 2.24, -0.55, 3.56), "tk_chrome", 0.04)
        badge(k, T((q * 2.17, -1.32, 2.92)) @ R(q * math.pi / 2, 4, "Z"), 0.46, "tk_cream", 0.05)
        # mirror
        k.tube([(q * 2.04, -2.62, 4.4), (q * 2.6, -2.86, 4.72), (q * 2.62, -2.86, 5.0)], 0.05, "tk_iron", 6)
        k.lathe([(0.0, -0.06), (0.22, -0.05), (0.26, 0.0), (0.22, 0.06), (0.0, 0.07)], 20, "tk_chrome", M=T((q * 2.62, -2.86, 5.12)) @ R(math.pi / 2, 4, "X"), caps=False)
    k.box((3.5, 0.2, 0.3), (0, 0.1, 4.36), "tk_teal", 0.04)
    k.box((3.4, 0.2, 0.32), (0, 0.06, 6.2), "tk_teal", 0.04)
    k.box((3.4, 0.22, 0.26), (0, -2.24, 6.24), "tk_teal", 0.04)
    upward(k, [(6.22, 1.94, -2.62, 0.28, 0.6), (6.3, 2.06, -2.76, 0.38, 0.7), (6.42, 2.08, -2.78, 0.4, 0.7), (6.56, 2.0, -2.68, 0.32, 0.7),
               (6.7, 1.84, -2.48, 0.14, 0.7), (6.82, 1.56, -2.18, -0.12, 0.7), (6.9, 1.16, -1.8, -0.5, 0.55), (6.94, 0.6, -1.42, -0.9, 0.24)], "tk_cream", 8)
    for q in (-1, 0, 1):                                           # lamps over the windscreen
        k.lathe([(0.0, -0.2), (0.13, -0.12), (0.17, 0.08), (0.13, 0.09)], 12, "tk_chrome", M=T((q * 0.9, -2.62, 6.68)) @ R(math.pi / 2, 4, "X"), caps=False)
        s("TruckLamps").lathe([(0.14, 0.06), (0.1, 0.13), (0.0, 0.15)], 12, "TruckLamps", M=T((q * 0.9, -2.62, 6.68)) @ R(math.pi / 2, 4, "X"), caps=False)
    # seat, dash and steering wheel (the driver sits on the left, which is +X here)
    k.box((3.3, 0.5, 1.5), (0, -0.28, 4.8), "tk_seat", 0.16, 2)
    k.box((3.4, 0.5, 0.36), (0, -2.42, 4.38), "tk_teal_d", 0.08)
    W = T((0.92, -1.98, 4.66)) @ R(math.radians(62), 4, "X")
    k.lathe([(0.5 + 0.055 * math.cos(TAU * i / 6), 0.055 * math.sin(TAU * i / 6)) for i in range(6)], 20, "tk_cream", M=W, closed=True)
    for i in range(3):
        a = TAU * i / 3 + math.pi / 2
        k.beam(W @ Vector((0, 0, 0)), W @ Vector((0.48 * math.cos(a), 0.48 * math.sin(a), 0)), 0.09, 0.05, W.to_3x3() @ Vector((0, 0, 1)), "tk_chrome", 0.01)
    k.tube([tuple(W @ Vector((0, 0, 0))), (0.92, -2.42, 4.42)], 0.07, "tk_iron", 6)
    g = s("GlassTruck")
    def pane(pts):
        D.fin(g, pts, "GlassTruck", 0.03)
    pane([(-1.8, -2.72, 4.3), (1.8, -2.72, 4.3), (1.64, -2.24, 6.14), (-1.64, -2.24, 6.14)])
    pane([(-1.7, 0.1, 4.5), (1.7, 0.1, 4.5), (1.62, 0.06, 6.06), (-1.62, 0.06, 6.06)])
    pane([(-1.96, -2.5, 4.3), (-1.92, -0.1, 4.3), (-1.8, -0.14, 6.2), (-1.8, -2.06, 6.2)])                                 # the driver's own is wound down


def bed(s):
    k = s("TruckBody")
    for q in (-1, 1):
        k.box((0.3, 12.6, 0.4), (q * 0.95, 0.2, 1.72), "tk_iron", 0.04)
        for y in (1.2, 3.0, 5.0, 6.5):                             # bearers from the frame to the floor
            k.box((0.24, 0.24, 0.6), (q * 0.95, y, 2.1), "tk_iron", 0.03)
    k.tube([(-2.2, REAR_AXLE, WHEEL), (2.2, REAR_AXLE, WHEEL)], 0.14, "tk_iron", 8)
    k.tube([(-2.0, FRONT_AXLE, WHEEL), (2.0, FRONT_AXLE, WHEEL)], 0.14, "tk_iron", 8)
    ball(k, (0, REAR_AXLE, WHEEL), 0.34, "tk_iron", 12, 8)
    y0, y1, w = 0.62, 6.86, 3.02
    k.box((2 * w, y1 - y0, 0.24), (0, (y0 + y1) / 2, FLOOR - 0.12), "tk_deck", 0.03)
    for q in (-1, 1):
        k.box((0.16, y1 - y0 + 0.12, 0.4), (q * (w + 0.04), (y0 + y1) / 2, FLOOR - 0.18), "tk_teal_d", 0.04)
        x = q * (w - 0.12)
        for y in (0.78, 2.72, 4.72, 6.68):
            k.box((0.2, 0.26, 2.3), (x, y, FLOOR + 1.1), "tk_post", 0.05)
            k.box((0.05, 0.36, 0.3), (q * (w + 0.13), y, FLOOR - 0.16), "tk_iron", 0.02)
        for z, h, key in ((0.42, 0.44, "tk_side"), (1.98, 0.36, "tk_side")):
            k.box((0.12, y1 - y0 - 0.02, h), (q * (w - 0.0), (y0 + y1) / 2, FLOOR + z), key, 0.03)
        k.box((0.14, y1 - y0 + 0.02, 0.94), (q * (w + 0.0), (y0 + y1) / 2, FLOOR + 1.2), "tk_sign", 0.04)
        words(k, "HANK'S", 0.7, T((q * (w + 0.065), 3.74, FLOOR + 1.2)) @ R(q * math.pi / 2, 4, "Z"), "tk_ink")
        for y in (0.98, 6.48):
            badge(k, T((q * (w + 0.07), y + (0.1 if y < 3 else -0.1), FLOOR + 1.2)) @ R(q * math.pi / 2, 4, "Z"), 0.27, "bx_red", 0.04)
        # wings over the back wheels hang under the floor
        k.box((0.9, 0.08, 1.05), (q * TRACK, REAR_AXLE + 1.5, 1.95), "tk_dark", 0.03)
    # headboard, a little higher than the sides
    for i, z in enumerate((0.42, 1.2, 1.98, 2.72)):
        k.box((2 * w - 0.2, 0.14, 0.6), (0, 0.72, FLOOR + z), "tk_side", 0.03)
    for x in (-2.7, -0.95, 0.95, 2.7):
        k.box((0.24, 0.2, 3.1), (x, 0.88 if abs(x) < 1 else 0.86, FLOOR + 1.55), "tk_post", 0.05)
    k.tube([(-2.6, 7.0, 1.72), (2.6, 7.0, 1.72)], 0.17, "tk_chrome", 10)
    for q in (-1, 1):
        k.box((0.24, 0.8, 0.2), (q * 0.95, 6.6, 1.72), "tk_iron", 0.03)
        k.box((0.5, 0.24, 0.42), (q * 2.3, 6.86, 2.16), "tk_iron", 0.05)
        s("TruckTail").lathe([(0.16, 0.0), (0.12, 0.08), (0.0, 0.1)], 12, "TruckTail", M=T((q * 2.3, 6.98, 2.16)) @ R(-math.pi / 2, 4, "X"), caps=False)
    k.tube([(1.45, 0.6, 1.3), (1.5, 3.0, 1.22), (1.5, 6.2, 1.22), (1.55, 7.1, 1.18)], 0.12, "tk_iron", 8)                     # exhaust, on the left


def tailgate(s):
    """Closed, it stands on its hinge at the end of the floor."""
    k = s("TruckGate")
    y, z = HINGE[1], HINGE[2]
    k.box((5.72, 0.16, 1.86), (0, y + 0.04, z + 0.98), "tk_gate", 0.03)
    for q in (-1, 1):
        k.box((0.24, 0.12, 1.9), (q * 2.1, y + 0.16, z + 0.98), "tk_post", 0.04)
        k.tube([(q * 2.1 - 0.24, y, z), (q * 2.1 + 0.24, y, z)], 0.1, "tk_iron", 8)
        k.box((0.3, 0.05, 0.5), (q * 2.1, y + 0.235, z + 0.34), "tk_iron", 0.02)
    k.box((2.3, 0.1, 1.2), (0, y + 0.15, z + 0.98), "tk_sign", 0.04)
    badge(k, T((0, y + 0.19, z + 0.96)) @ R(math.pi, 4, "Z"), 0.48, "bx_red", 0.06)


def driver(s):
    """A farmhand in a straw hat. He is seen from the chest up."""
    k = s("TruckBody")
    x, y = 0.92, -0.98
    k.loft([[(x + a, y + b, z) for a, b in rounded_box(w, d, r)] for z, w, d, r in ((4.2, 0.52, 0.36, 0.3), (4.5, 0.54, 0.38, 0.32), (4.8, 0.44, 0.33, 0.3), (4.95, 0.24, 0.22, 0.2))], "tk_shirt")
    for q in (-1, 1):
        k.box((0.13, 0.82, 0.66), (x + q * 0.27, y, 4.5), "tk_denim", 0.05)
    k.tube([(x - 0.48, y, 4.72), (x - 0.62, y - 0.32, 4.5), (x - 0.4, y - 0.86, 4.66)], [0.17, 0.16, 0.13], "tk_shirt", 10)
    ball(k, (x - 0.38, y - 0.94, 4.7), 0.16, "tk_skin", 10, 7)
    ball(k, (x, y - 0.06, 5.32), 0.47, "tk_skin", 18, 12, 0.98)
    ball(k, (x, y + 0.06, 5.38), 0.485, "tk_hair", 16, 10, 0.9)
    ball(k, (x, y - 0.54, 5.26), 0.09, "tk_skin", 8, 6)
    for q in (-1, 1):
        k.tube([(x, y - 0.52, 5.13), (x + q * 0.17, y - 0.5, 5.08), (x + q * 0.3, y - 0.42, 5.14)], [0.07, 0.07, 0.02], "tk_hair", 7)
        for part, at, r in (("TruckEyes", (x + q * 0.17, y - 0.43, 5.4), 0.095), ("TruckPupils", (x + q * 0.165, y - 0.485, 5.4), 0.066)):
            ball(s(part), at, r, part, 10, 7, 1.15)
    H = T((x, y + 0.02, 5.6)) @ R(math.radians(-6), 4, "X")
    k.lathe([(0.0, 0.05), (0.42, 0.02), (0.7, -0.03), (0.76, 0.02), (0.7, 0.05), (0.44, 0.09)], 20, "tk_straw", M=H, caps=False)
    k.lathe([(0.45, 0.02), (0.44, 0.2), (0.38, 0.38), (0.2, 0.46), (0.0, 0.44)], 20, "tk_straw", M=H, caps=False)
    k.lathe([(0.462, 0.07), (0.452, 0.2)], 20, "tk_band", M=H, caps=False)
    # the arm rests on the door; the clip lifts it to wave
    a = s("TruckArm")
    sx, sy, sz = SHOULDER
    a.tube([(sx - 0.14, sy, sz + 0.2), (sx + 0.28, sy, sz + 0.13), (sx + 0.74, sy - 0.04, sz + 0.04)], [0.17, 0.17, 0.15], "tk_shirt", 10)
    a.tube([(sx + 0.72, sy - 0.04, sz + 0.05), (sx + 0.84, sy - 0.4, sz + 0.02), (sx + 0.84, sy - 0.62, sz + 0.02)], [0.13, 0.12, 0.11], "tk_skin", 9)
    ball(a, (sx + 0.84, sy - 0.76, sz + 0.02), 0.17, "tk_skin", 10, 7, 0.8)


def order_truck(s, rng):
    nose(s)
    cab(s)
    bed(s)
    tailgate(s)
    driver(s)
    for q, side in ((1, "L"), (-1, "R")):
        s("TruckHub" + side).lathe([(0.3, -0.3), (0.5, -0.24), (0.5, 0.1), (0.0, 0.12)], 14, "tk_iron", M=T((q * (TRACK - 0.42), FRONT_AXLE, WHEEL)) @ SIDE @ (R(0 if q > 0 else math.pi, 4, "X")))
        wheel(s("TruckWheelF" + side), (q * TRACK, FRONT_AXLE, WHEEL), q)
        wheel(s("TruckWheelsBack"), (q * TRACK, REAR_AXLE, WHEEL), q)


# ---------------------------------------------------------------------------
# The boxes: 1.62 wide, 1.78 deep and 1.3 high
# ---------------------------------------------------------------------------
BW, BD, BH = 0.81, 0.89, 1.3


def case(k, side, edge, edgev, top=None):
    k.box((2 * BW - 0.12, 2 * BD - 0.12, BH - 0.1), (0, 0, BH / 2 - 0.03), side, 0.02)
    for x in (-1, 1):
        for y in (-1, 1):
            k.box((0.2, 0.2, BH - 0.06), (x * (BW - 0.1), y * (BD - 0.1), BH / 2 - 0.03), edgev, 0.03)
    for z in (0.1, BH - 0.18):
        for y in (-1, 1):
            k.box((2 * BW - 0.3, 0.1, 0.2), (0, y * (BD - 0.05), z), edge, 0.02)
        for x in (-1, 1):
            k.box((0.1, 2 * BD - 0.3, 0.2), (x * (BW - 0.05), 0, z), edge, 0.02)
    if top:
        k.box((2 * BW, 2 * BD, 0.12), (0, 0, BH - 0.06), top, 0.03)


def order_box_a(s, rng):
    """Tied up with rope, with a label."""
    k = s("Body")
    case(k, "bx_wood", "bx_edge", "bx_edgev", "bx_top")
    e = 0.035
    for x0, y0, x1, y1 in ((-BW - e, 0.0, BW + e, 0.0), (0.16, -BD - e, 0.16, BD + e)):
        k.tube([(x0, y0, 0.06), (x0, y0, BH + 0.01), (x1, y1, BH + 0.01), (x1, y1, 0.06)], 0.06, "bx_rope", 7)
    for q in (-1, 1):
        k.tube([(0.16, 0, BH + 0.05), (0.16 + q * 0.2, 0.12, BH + 0.1), (0.16 + q * 0.36, 0.02, BH + 0.06), (0.16 + q * 0.2, -0.1, BH + 0.06), (0.16, 0, BH + 0.05)], 0.045, "bx_rope", 6)
    for y in (-1, 1):
        k.box((0.72, 0.04, 0.56), (-0.32, y * (BD + 0.0), 0.62), "bx_tag", 0.02)
        badge(k, T((-0.32, y * (BD + 0.015), 0.62)) @ R(0 if y < 0 else math.pi, 4, "Z"), 0.2, "bx_red", 0.03)


def order_box_b(s, rng):
    """Painted in the stall's colours, with a star on every side."""
    k = s("Body")
    case(k, "bx_teal", "tk_cream", "tk_cream", "bx_tealt")
    k.box((0.26, 2 * BD + 0.02, 0.05), (0, 0, BH - 0.005), "tk_cream", 0.02)
    for i, r in enumerate((BD, BW, BD, BW)):
        badge(k, R(i * math.pi / 2, 4, "Z") @ T((0, -r + 0.05, 0.62)), 0.3, "tk_cream", 0.05)


def order_box_c(s, rng):
    """Open, with straw, a bottle of milk and a fleece."""
    k = s("Body")
    case(k, "bx_wood", "bx_edge", "bx_edgev")
    k.loft([[(x, y, z) for x, y in rounded_box(w, d, 0.2)] for z, w, d in ((BH - 0.2, BW - 0.1, BD - 0.1), (BH + 0.02, BW - 0.14, BD - 0.14), (BH + 0.12, BW - 0.36, BD - 0.4))], "bx_straw")
    for x, y in ((-0.38, 0.34), (-0.34, -0.3)):
        k.lathe([(0.0, 0.0), (0.25, 0.0), (0.26, 0.5), (0.13, 0.72), (0.13, 0.84)], 16, "bx_milk", at=(x, y, BH - 0.16), caps=False)
        k.lathe([(0.16, 0.78), (0.16, 0.92), (0.0, 0.94)], 14, "bx_red", at=(x, y, BH - 0.16), caps=False)
    ball(k, (0.32, 0.04, BH + 0.16), 0.42, "bx_wool", 18, 12, 0.86, wob=lambda d: 1 + 0.07 * math.sin(d.x * 7 + 1) * math.cos(d.y * 6) + 0.05 * math.sin(d.z * 8))
    k.tube([(0.32, 0.04 + 0.45 * math.cos(TAU * i / 18), BH + 0.16 + 0.39 * math.sin(TAU * i / 18)) for i in range(19)], 0.045, "bx_rope", 6)


JOINTS = {
    "TruckHubL": (TRACK - 0.42, FRONT_AXLE, WHEEL), "TruckHubR": (-TRACK + 0.42, FRONT_AXLE, WHEEL),
    "TruckWheelFL": (TRACK, FRONT_AXLE, WHEEL), "TruckWheelFR": (-TRACK, FRONT_AXLE, WHEEL), "TruckWheelsBack": (0, REAR_AXLE, WHEEL),
    "TruckBody": (0, 0, 1.7), "TruckGate": HINGE, "TruckArm": SHOULDER,
}
HANG = {"TruckGate": "TruckBody", "TruckArm": "TruckBody", "GlassTruck": "TruckBody", "TruckLamps": "TruckBody", "TruckTail": "TruckBody", "TruckEyes": "TruckBody",
        "TruckPupils": "TruckBody", "TruckWheelFL": "TruckHubL", "TruckWheelFR": "TruckHubR"}
PLAIN = {"GlassTruck": (196, 228, 240), "TruckLamps": (255, 226, 150), "TruckTail": (232, 70, 54), "TruckEyes": (255, 253, 248), "TruckPupils": (38, 28, 34)}
PACK = D.Pack("OrderTruck", {"order_truck": {"order_truck": order_truck, "order_box_a": order_box_a, "order_box_b": order_box_b, "order_box_c": order_box_c}},
              {"order_truck": (7.0, 14.4, 7.2), "order_box_a": (1.76, 1.92, 1.5), "order_box_b": (1.76, 1.92, 1.4), "order_box_c": (1.76, 1.92, 2.2)},
              JOINTS, PLAIN, {"order_box_a": 1.5, "order_box_b": 1.5, "order_box_c": 1.5, "TruckWheelsBack": 0.7}, hang=HANG, gap=4.0)

# Where the boxes stand: the same sums as Config/OrderTruck.luau (its x is -x here, and its z is y)
COLUMNS, ROWS = (-1.74, 0.0, 1.74), (2.0, 3.88, 5.76)


def slots():
    return [(x, y, FLOOR + 0.01 + layer * (BH + 0.02)) for layer in range(2) for y in ROWS for x in COLUMNS]


def loaded(n, at=(0, 0, 0)):
    """{model: places} for the first n boxes in a truck standing at (x, y, yaw)."""
    out = {}
    M = T((at[0], at[1], 0)) @ R(at[2], 4, "Z")
    for i, (x, y, z) in enumerate(slots()[:n]):
        p = M @ Vector((x, y, z))
        kind = "abcab"[(i * 2 + i // 3) % 5] if i >= 9 else "ab"[(i + i // 3) % 2]
        out.setdefault("order_box_" + kind, []).append((p.x, p.y, at[2] + math.pi * (i % 2), p.z))
    return out


OPEN = {"TruckGate": R(math.radians(-96), 4, "X")}


def previews(pack):
    r = math.radians
    D.scene((1500, 1000))
    pack.load({"order_truck": (0, 0, r(32))})
    D.shot("order_truck_front", (0, -30, 7.5), (0, 0, 3.4), 60)
    D.scene((1500, 1000))
    at = (0, 0, r(205))
    pack.load({"order_truck": at, **loaded(11, at)}, OPEN)
    D.shot("order_truck_loading", (0, -30, 11), (0, 0, 3.2), 58)
    D.scene((1500, 700))
    pack.load({"order_box_a": (-3, 0, r(-25)), "order_box_b": (0, 0, r(-25)), "order_box_c": (3, 0, r(-25))})
    D.shot("order_truck_boxes", (0, -13, 4.6), (0, 0, 0.75), 60)


if __name__ == "__main__":
    PACK.main(previews)
