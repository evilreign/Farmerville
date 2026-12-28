"""Glowcap Forest and Crystal Caverns: Glowcap, Moonmoth, Prism."""
import math
from mathutils import Matrix, Vector
from bull_w2 import BL

V, TAU, sol = BL.V, math.tau, BL.sol
TRUNK, SKULL, on_trunk, curve, arc = BL.TRUNK, BL.SKULL, BL.on_trunk, BL.curve, BL.arc

PAINTS = {
    "glowcap_bark": sol((62, 58, 84), (104, 92, 116), 1.0), "glowcap_root": sol((92, 74, 88), (142, 116, 122), 0.9), "glowcap_pale": sol((196, 188, 214), (238, 232, 246), 0.6),
    "glowcap_moss": sol((38, 128, 104), (82, 184, 138), 0.8), "glowcap_moss_l": sol((86, 186, 138), (146, 226, 170), 0.8), "glowcap_moss_d": sol((22, 88, 86), (46, 130, 112), 0.8),
    "glowcap_teal": sol((30, 142, 168), (86, 206, 212), 1.2), "glowcap_violet": sol((132, 78, 200), (190, 138, 240), 1.2), "glowcap_pink": sol((222, 104, 164), (252, 164, 200), 1.2),
    "glowcap_floor": sol((34, 96, 96), (58, 134, 118), 1.4), "glowcap_saddle": sol((112, 46, 134), (160, 78, 180), 0.6), "glowcap_glow": sol((90, 250, 240), (150, 255, 250), 0.4), "glowcap_glow2": sol((196, 140, 255), (220, 180, 255), 0.4),
    "moonmoth_jade": sol((112, 198, 172), (170, 232, 204), 0.8), "moonmoth_mint": sol((178, 232, 208), (222, 250, 232), 0.7), "moonmoth_cream": sol((236, 224, 196), (255, 250, 232), 0.7),
    "moonmoth_plum": sol((104, 40, 92), (152, 72, 132), 0.6), "moonmoth_silk": sol((146, 62, 132), (200, 112, 180), 0.6), "moonmoth_gold": sol((206, 168, 96), (248, 222, 156), 0.6),
    "moonmoth_night": sol((34, 40, 92), (60, 70, 134), 0.9), "moonmoth_pool": sol((16, 34, 84), (32, 66, 128), 1.6), "moonmoth_wave": sol((60, 118, 176), (96, 164, 208), 0.8),
    "moonmoth_glow": sol((160, 255, 200), (200, 255, 220), 0.4), "moonmoth_glow2": sol((255, 224, 130), (255, 240, 180), 0.4),
}
GLOWS = ("glowcap_glow", "glowcap_glow2", "moonmoth_glow", "moonmoth_glow2")
SHINE = {"Glowcap": ((70, 240, 235), (164, 92, 255)), "Moonmoth": ((120, 245, 165), (255, 214, 104))}


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def leaf(k, pts, w, nrm, thick, key, n=8, tip=0.05):
    """A soft flat lock, leaf or ribbon along pts. w: half widths; thick: half thickness as a share of the width, or a list."""
    pts = [Vector(p) for p in pts]
    m, rings = len(pts), []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized()
        q = Vector(nrm(i / (m - 1), p) if callable(nrm) else nrm)
        q = (q - d * q.dot(d)).normalized()
        b, r = d.cross(q), max(w[i], tip * 0.3)
        h = thick[i] if isinstance(thick, (list, tuple)) else r * thick
        rings.append([p + b * math.cos(TAU * (j + 0.5) / n) * r + q * math.sin(TAU * (j + 0.5) / n) * h for j in range(n)])
    k.loft(rings, key)


def sheet(k, front, back, key):
    """A closed skin: two grids of points (rows of columns) sewn together round the edge. key: a paint, or f(row, column)."""
    bm, R, C = k.bm, len(front), len(front[0])
    F, B = ([[bm.verts.new(Vector(p)) for p in row] for row in g] for g in (front, back))
    at = key if callable(key) else lambda i, j: key

    def face(vs, i, j):
        bm.faces.new(vs).material_index = k.mi(at(min(i, R - 2), min(j, C - 2)))
    for i in range(R - 1):
        for j in range(C - 1):
            face((F[i][j], F[i][j + 1], F[i + 1][j + 1], F[i + 1][j]), i, j)
            face((B[i][j], B[i + 1][j], B[i + 1][j + 1], B[i][j + 1]), i, j)
    for i in range(R - 1):
        for j in (0, C - 1):
            face((F[i][j], F[i + 1][j], B[i + 1][j], B[i][j]), i, j)
    for j in range(C - 1):
        for i in (0, R - 1):
            face((F[i][j], B[i][j], B[i][j + 1], F[i][j + 1]), i, j)


def towards(at, d, roll=0.0):
    return Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")


def ribbon(k, pts, w, z, key, h=0.05):
    """Something flat lying on the mat. w: half widths."""
    pts, F, B = [Vector((p[0], p[1], 0)) for p in pts], [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        b = V(-d.y, d.x, 0) * w[i]
        F.append([p + b + V(0, 0, z), p - b + V(0, 0, z)])
        B.append([p + b + V(0, 0, z - h), p - b + V(0, 0, z - h)])
    sheet(k, F, B, key)


def lock_down(k, rings, y0, a0, y1, a1, w, key, lift=0.12, hang=0.5, sweep=0.0, p=2.5, n=8):
    """A big lock of moss or fur that lies on the body from angle a0 round to a1, then hangs free."""
    pts = [on_trunk(y0 + (y1 - y0) * t, a0 + (a1 - a0) * t, (-0.05, lift * 0.8, lift, lift)[i], rings, p) for i, t in enumerate((0, 0.33, 0.67, 1))]
    o = pts[-1] - pts[-2]
    o = V(o.x * 0.4, o.y + sweep, o.z).normalized()
    side = V(pts[-1].x, 0, 0).normalized() if abs(pts[-1].x) > 0.2 else V(0, 0, 1)
    pts += [pts[-1] + V(o.x * 0.3, o.y * 0.3, -0.55 if abs(a1) > 60 else o.z * 0.4) * hang, pts[-1] + V(-side.x * 0.06, sweep, -1.0 if abs(a1) > 60 else o.z) * hang]
    ws = [w * q for q in (0.5, 0.95, 1.05, 1.0, 0.8, 0.26)]
    cz = lambda y: BL.at_y(rings, y)[0]
    leaf(k, pts, ws, lambda t, q: V(q.x, 0, q.z - cz(q.y)) + side * 0.4 * t, [w * q for q in (0.2, 0.4, 0.48, 0.46, 0.36, 0.14)], key, n)


# ---------------------------------------------------------------------------
# 25. Glowcap
# ---------------------------------------------------------------------------
CAP = [(1.0, 0.0), (1.02, 0.1), (0.96, 0.32), (0.8, 0.62), (0.55, 0.86), (0.28, 0.97), (0.0, 1.0)]


def mushroom(k, g, foot, top, r, h, key, lean=(0, 0, 1), stem=0.26, stripes=0, g2=None, sides=16, skirt=True, foot_w=1.4, stem_key="glowcap_pale", bend=0.0):
    """Foot to top: a stem with a collar, and a cap with a glowing lip and a glowing smooth underside."""
    foot, top, up = Vector(foot), Vector(top), Vector(lean).normalized()
    L = (top - foot).length
    mid = foot + (top - foot) * 0.5 + V(top.x - foot.x, top.y - foot.y, 0) * bend
    pts = curve([foot, mid, top - up * L * 0.12, top + up * h * 0.25], 2)
    n = len(pts) - 1
    k.tube(pts, [stem * r * (foot_w - (foot_w - 0.9) * smooth(i / n * 1.6)) for i in range(n + 1)], stem_key, 8)
    M = towards(top, up)
    k.lathe([(q * r, z * h) for q, z in CAP], sides, key, M=M, caps=False)
    g.lathe([(r * 0.97, 0.12 * r), (r * 1.05, 0.06 * r), (r * 1.05, -0.03 * r), (r * 0.72, h * 0.12), (stem * r * 0.6, h * 0.2)], sides, "glowcap_glow", M=M, caps=False)
    if skirt:
        c = towards(top - up * r * 0.42, up)
        k.lathe([(stem * r * 0.85, 0.12 * r), (stem * r * 1.5, -0.02 * r), (stem * r * 1.95, -0.2 * r), (stem * r * 1.7, -0.18 * r), (stem * r * 0.8, -0.02 * r)], 12, stem_key, M=c, closed=True)
    for i in range(stripes):                                          # broad flames of light down the cap
        a0, F, B = TAU * (i + 0.5) / stripes, [], []
        for j, (q, z) in enumerate(((1.02, 0.1), (0.96, 0.32), (0.8, 0.62), (0.62, 0.81), (0.42, 0.92))):
            wd = (0.3, 0.29, 0.24, 0.12, 0.01)[j] * TAU / stripes
            F.append([M @ V(math.cos(a0 + u * wd) * q * r * 1.015, math.sin(a0 + u * wd) * q * r * 1.015, z * h * 1.0 + 0.025 * r) for u in (-1, 0, 1)])
            B.append([M @ V(math.cos(a0 + u * wd) * q * r * 0.94, math.sin(a0 + u * wd) * q * r * 0.94, z * h - 0.04 * r) for u in (-1, 0, 1)])
        sheet(g2 or g, F, B, "glowcap_glow2" if g2 else "glowcap_glow")


def glowcap(s):
    """Tier 25. Glowcap Stomper: an old forest beast of root and moss, with glowing mushrooms growing from its back."""
    BL.base_bull(s, dict(metal="glowcap_root", metal2="glowcap_bark", hide="glowcap_bark", hide2="glowcap_root", stud="glowcap_pale", brow="glowcap_root", blanket="glowcap_moss_d",
                         saddle="glowcap_saddle", saddle2="glowcap_pale", grip="glowcap_pale", ring=False, gears=False, own_tail=True))
    b, h, j, tl, g, g2, gh = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail", "GlowBody", "Glow2Body", "GlowHead"))
    for sx in (1, -1):
        for y, lean in ((1.62, 0.35), (-1.45, -0.35)):                    # each leg is a stump: roots run down it and grip outward
            for i, (dy, L) in enumerate(((-0.42, 0.7), (0.08, 0.95), (0.5, 0.7))):
                b.tube(curve([(sx * 0.95, y + dy * 0.5, 3.95), (sx * 1.4, y + dy * 0.8, 3.2), (sx * 1.46, y + dy * 1.1, 2.45), (sx * (1.46 + 0.55 * L), y + dy * 1.8, 1.92)], 3),
                       [0.1, 0.19, 0.25, 0.28, 0.29, 0.3, 0.29, 0.25, 0.17, 0.05], "glowcap_root" if i == 1 else "glowcap_bark", 7)
    # moss: a cushion along the back, and big locks in two layers hanging from it
    for y0, y1 in ((-2.3, -0.95), (1.3, 2.7)):
        rows = []
        for i in range(6):
            y, e = y0 + (y1 - y0) * i / 5, (0.02, 0.2, 0.28, 0.28, 0.2, 0.02)[i]
            rows.append([on_trunk(y, a * 14, e * (1 - (a / 4.6) ** 4)) for a in range(-4, 5)] + [on_trunk(y, a * 14, -0.1) for a in range(4, -5, -1)])
        b.loft(rows, "glowcap_moss")
    for sx in (1, -1):
        for y, a0, a1, w, hang, key in ((-1.0, 40, 98, 0.36, 0.85, "glowcap_moss_d"), (-1.5, 40, 104, 0.4, 1.15, "glowcap_moss"), (-2.05, 40, 100, 0.38, 1.0, "glowcap_moss_d"),
                                        (1.5, 40, 98, 0.36, 0.7, "glowcap_moss_d"), (2.05, 40, 102, 0.4, 1.0, "glowcap_moss"), (2.5, 40, 100, 0.34, 0.8, "glowcap_moss_d"),
                                        (-1.28, 14, 66, 0.36, 0.7, "glowcap_moss_l"), (-1.85, 14, 72, 0.38, 0.8, "glowcap_moss_l"), (1.8, 14, 66, 0.36, 0.65, "glowcap_moss_l"), (2.36, 14, 62, 0.33, 0.6, "glowcap_moss_l")):
            lock_down(b, TRUNK, y, sx * a0, y + (0.12 if y > 0 else -0.05), sx * a1, w, key, 0.17, hang)
    for x, L, w in ((-0.75, 0.75, 0.3), (0.75, 0.75, 0.3), (-0.3, 1.15, 0.34), (0.3, 1.0, 0.34)):    # on the breast
        leaf(b, [(x, -2.15, 3.35), (x * 1.05, -2.5, 2.95), (x * 1.0, -2.5, 2.7 - L * 0.4), (x * 0.9, -2.35, 2.7 - L)], [w * 0.7, w * 1.1, w * 1.05, w * 0.35], (0, -1, 0), 0.45, "glowcap_moss_d" if abs(x) > 0.5 else "glowcap_moss")
    for x, L, key in ((-0.62, 1.5, "glowcap_moss_d"), (0.62, 1.4, "glowcap_moss_d"), (0, 1.0, "glowcap_moss")):    # over the rump
        leaf(b, [(x * 0.6, 2.35, 4.5), (x * 0.9, 2.86, 4.28), (x * 1.1, 3.06, 3.7), (x * 1.15, 3.05, 4.2 - L), (x * 1.1, 2.95, 3.9 - L)], [0.25, 0.42, 0.45, 0.36, 0.12], (0, 1, 0.3), 0.4, key)
    # the mushrooms
    mushroom(b, g, (0.7, 2.1, 4.2), (1.75, 2.75, 6.5), 1.5, 1.15, "glowcap_teal", (0.35, 0.25, 1), 0.24, 5)
    mushroom(b, g, (-0.75, 2.0, 4.1), (-1.95, 2.6, 5.45), 1.1, 0.9, "glowcap_violet", (-0.5, 0.25, 1), 0.27, 5, g2)
    mushroom(b, g, (-0.8, -1.55, 4.3), (-1.75, -1.7, 5.35), 0.82, 0.68, "glowcap_teal", (-0.55, -0.15, 1), 0.28, 5)
    mushroom(b, g, (0.85, -1.5, 4.2), (1.95, -1.6, 5.1), 0.95, 0.78, "glowcap_violet", (0.6, -0.15, 1), 0.28, 5, g2)
    # head: a fringe of moss, a beard, root antlers with caps, and a bridle of vine
    for i, (x, L, w) in enumerate(((-0.62, 0.62, 0.2), (0.62, 0.62, 0.2), (-0.32, 0.72, 0.24), (0.32, 0.72, 0.24), (0, 0.8, 0.26))):
        leaf(h, [(x * 0.7, -2.6, 5.0), (x * 0.9, -2.95, 5.34), (x * 1.05, -3.3, 5.36), (x * 1.1, -3.3 - L * 0.6, 5.1)], [w * 0.8, w, w * 0.9, 0.03], (0, 0, 1), 0.45, "glowcap_moss_l" if i > 1 else "glowcap_moss")
    for sx in (1, -1):
        for y, z, L, w in ((-2.35, 4.35, 1.5, 0.34), (-2.8, 4.25, 1.2, 0.3)):        # cheeks
            leaf(h, [(sx * 0.66, y, z + 0.35), (sx * 0.92, y - 0.02, z), (sx * 0.9, y + 0.05, z - L * 0.45), (sx * 0.7, y + 0.12, z - L)], [w * 0.6, w, w * 0.8, 0.03], (sx, 0, 0), 0.42, "glowcap_moss" if y < -2.5 else "glowcap_moss_d")
        main = curve([(sx * 0.45, -2.9, 4.95), (sx * 1.15, -2.8, 5.2), (sx * 1.95, -2.75, 5.4), (sx * 2.75, -2.95, 6.0), (sx * 2.95, -3.05, 6.75)], 4)
        h.tube(main, [0.34 - 0.21 * (i / 16) for i in range(17)], "glowcap_root", 9)
        h.tube(curve([main[7], (sx * 1.8, -3.05, 5.85), (sx * 1.72, -3.3, 6.2)], 3), [0.2, 0.17, 0.15, 0.12, 0.09, 0.06, 0.02], "glowcap_root", 7)
        h.tube(curve([main[10], (sx * 2.85, -3.15, 5.6), (sx * 3.45, -3.35, 5.85)], 3), [0.2, 0.17, 0.15, 0.13, 0.12, 0.11, 0.1], "glowcap_root", 7)
        for at, r, key, up in (((sx * 2.95, -3.05, 6.85), 0.6, "glowcap_teal", (sx * 0.15, 0, 1)), ((sx * 3.5, -3.35, 5.9), 0.42, "glowcap_violet", (sx * 0.4, -0.2, 1))):
            at = V(*at)
            mushroom(h, gh, at - V(0, 0, 0.12), at + V(0, 0, 0.12), r, r * 0.85, key, up, 0.24, 0, None, 13, False)
        h.tube([on_trunk(y, sx * a, 0.09, SKULL, 2.7) for y, a in ((-4.22, 112), (-4.22, 90), (-4.22, 68), (-4.21, 52), (-4.2, 38), (-4.2, 18), (-4.2, 0))], 0.075, "glowcap_moss_l", 6)
        h.tube(curve([on_trunk(-4.22, sx * 100, 0.08, SKULL, 2.7), on_trunk(-3.5, sx * 118, 0.1, SKULL, 2.7), on_trunk(-2.7, sx * 112, 0.1, SKULL, 2.7)], 3), 0.08, "glowcap_moss_l", 6)
    for x, L, w in ((-0.3, 0.75, 0.2), (0.3, 0.75, 0.2), (0, 1.25, 0.28)):
        leaf(j, [(x, -4.2, 3.55), (x * 1.1, -4.42, 3.3), (x, -4.42, 3.3 - L * 0.5), (x * 0.7, -4.25, 3.3 - L)], [w * 0.8, w, w * 0.8, 0.03], (0, -1, 0), 0.5, "glowcap_moss" if x else "glowcap_moss_l")
    # tail: a root, with moss and a small cap at the end
    pts = curve([(0, 2.6, 3.95), (0, 3.25, 4.2), (0, 3.65, 3.7), (0, 3.65, 3.0), (0, 3.95, 2.55)], 3)
    tl.tube(pts, [0.24 - 0.011 * i for i in range(len(pts))], "glowcap_root", 8)
    for x, y in ((0.18, 3.75), (-0.18, 3.75), (0, 3.95)):
        leaf(tl, [(x * 0.4, 3.66, 3.05), (x * 1.3, y, 2.7), (x * 1.5, y + 0.05, 2.25), (x, y + 0.1, 1.8)], [0.12, 0.24, 0.2, 0.03], (x, y - 3.65, 0), 0.5, "glowcap_moss")

    # Mat: moss with a stream of light, and its mossy banks
    BL.mat(s, "glowcap_moss", "glowcap_floor")
    p, gp, r = s.part("Pad"), s.part("GlowPad"), s.part("Ring")
    way = curve([(-5.45, 1.0), (-4.2, -0.2), (-3.7, -1.9), (-2.1, -3.3), (0.2, -3.2), (2.2, -3.9), (3.7, -3.1), (4.0, -1.1), (4.5, 0.6), (5.5, 1.0)], 4)
    ws = [0.5 + 0.1 * math.sin(i * 0.9) for i in range(len(way))]
    ribbon(gp, way, ws, 0.5, "glowcap_glow")
    ribbon(p, way, [w + 0.22 for w in ws], 0.47, "glowcap_moss_l", 0.04)
    for x, y, q in ((-2.9, 4.2, 0.9), (3.3, 3.9, 1.1), (-4.5, -2.6, 0.65)):       # soft mounds
        p.lathe([(q, 0.36), (q * 0.92, 0.5), (q * 0.6, 0.66), (0, 0.74)], 14, "glowcap_moss_l", at=(x, y, 0))

    # Fence: a stand of giant mushrooms, tallest behind, with roots arching between them
    for a, q, H, R, key in ((66, 6.95, 2.3, 0.95, "glowcap_violet"), (92, 6.75, 3.6, 1.25, "glowcap_teal"), (120, 6.7, 2.7, 1.05, "glowcap_pink"), (146, 6.55, 4.5, 1.45, "glowcap_violet"), (178, 6.3, 4.95, 1.7, "glowcap_teal"),
                            (209, 6.6, 3.6, 1.3, "glowcap_pink"), (236, 6.6, 4.4, 1.4, "glowcap_teal"), (264, 6.85, 2.7, 1.1, "glowcap_violet"), (295, 7.05, 2.9, 0.88, "glowcap_teal")):
        x, y = arc(q, a, a, 1)[0]
        d = V(x, y, 0).normalized()
        mushroom(r, gp, V(x, y, 0), V(x, y, H) - d * 0.1, R, R * 0.72, key, V(0, 0, 1) + d * 0.08, 0.2, 0, None, 16, True, 1.9)
        if R > 1.35:                                                  # moss lies over the big caps and hangs from the edge
            for u, w in ((a + 122, 0.42), (a + 62, 0.3))[:2 if R > 1.42 else 1]:
                M, c, t = Matrix.Translation(V(x, y, H) - d * 0.1), math.cos(math.radians(u)), math.sin(math.radians(u))
                leaf(r, [M @ V(c * q * R, t * q * R, z * R) for q, z in ((0.3, 0.68), (0.62, 0.62), (0.92, 0.36), (1.09, 0.02), (1.13, -0.3), (1.1, -0.62))], [w * R * e for e in (0.3, 0.85, 1.05, 1.0, 0.68, 0.16)],
                     lambda _, q, o=M @ V(0, 0, -0.6 * R): q - o, 0.22, "glowcap_moss")
        r.lathe([(R * 0.75, 0), (R * 0.68, 0.24), (R * 0.4, 0.42), (0, 0.46)], 12, "glowcap_moss", at=(x, y, 0))
    for a, c, H in ((74, 106, 1.9), (112, 152, 2.6), (152, 196, 3.1), (196, 244, 2.8), (246, 284, 2.0)):
        A, C = arc(7.1, a, a, 1)[0], arc(7.1, c, c, 1)[0]
        m = arc(7.05, (a + c) / 2 - 5, (a + c) / 2 - 5, 1)[0]
        q1, q3 = arc(7.25, a + 4, a + 4, 1)[0], arc(7.0, c - 5, c - 5, 1)[0]
        pts = curve([(A[0], A[1], 0), (q1[0], q1[1], H * 0.62), (m[0], m[1], H), (q3[0], q3[1], H * 0.55), (C[0], C[1], 0)], 3)
        r.tube(pts, [0.36 - 0.015 * i for i in range(len(pts))], "glowcap_root", 7)


# ---------------------------------------------------------------------------
# 26. Moonmoth
# ---------------------------------------------------------------------------
def crescent(k, at, r, key, t=0.06, n=16, off=0.42, r2=0.8):
    """A new moon, open towards +x. at(x, y, d) puts a point of it in place; it goes d = -t to t through."""
    x0 = (1 + off * off - r2 * r2) / (2 * off)                          # where the two circles cross
    a0, b0 = math.acos(x0), math.atan2(math.sqrt(1 - x0 * x0), x0 - off)
    rows = []
    for i in range(n + 1):
        a, b = a0 + (TAU - 2 * a0) * i / n, b0 + (TAU - 2 * b0) * i / n
        rows.append(((math.cos(a) * r, math.sin(a) * r), ((off + math.cos(b) * r2) * r, math.sin(b) * r2 * r)))
    sheet(k, [[at(*p, t) for p in row] for row in rows], [[at(*p, -t) for p in row] for row in rows], key)


# One wing, flat, in studs out from and up from its joint. A luna moth's: arched front edge with a hooked tip, and a hindwing with a long tail.
FORE = [(4.35, 5.55), (4.45, 5.0), (4.15, 4.1), (3.98, 3.2), (4.0, 2.4), (3.8, 1.7), (3.2, 1.25)]
HIND = [(3.0, 1.9), (3.65, 1.3), (3.75, 0.5), (3.55, -0.3), (3.05, -0.95), (2.35, -1.2), (1.6, -1.05), (0.9, -0.75)]
TAIL = [(2.1, 0.55), (2.62, -0.45), (3.0, -1.2), (3.15, -1.9), (3.2, -2.35), (3.5, -2.72), (3.95, -2.78), (4.35, -2.5)]


def moth_wing(s, sx, part):
    w, g, g2 = s.part("Wing" + part), s.part("GlowWing" + part), s.part("Glow2Wing" + part)

    def at(u, v, d=0.0):                                              # the wing bends back towards its tip, and the hindwing lies behind
        return V(sx * (0.95 + u), 1.45 + 0.08 * u + 0.05 * u * u - 0.09 * min(v, 0.0) * u * 0.4 + d, 4.3 + v)

    def ray(m, t, bulge):
        return m[0] * t - m[1] / 6 * bulge * math.sin(math.pi * t), m[1] * t + m[0] / 6 * bulge * math.sin(math.pi * t)

    def skin(edge, n, bulge, back, stops, keys, thick, veins):
        M = curve([(a, b, 0) for a, b in edge], n)
        R = len(M) - 1

        def grid(k, ts, th, key):
            F, B = ([[at(*ray(m, t, bulge * (1 - i / R) - 0.25 * i / R), back + e * th * (1.15 - 0.6 * t)) for t in ts] for i, m in enumerate(M)] for e in (-1, 1))
            sheet(k, F, B, key)
        grid(w, stops, thick, lambda i, j: keys[j])
        grid(g, (0.6, 0.72), thick + 0.05, "moonmoth_glow")               # a broad band of light
        for i in veins:                                               # veins, on both faces
            bg = bulge * (1 - i / R) - 0.25 * i / R
            w.tube([at(*ray(M[i], t, bg), back) for t in (0.04, 0.25, 0.45, 0.65, 0.8, 0.91)], [0.16, 0.14, 0.13, 0.13, 0.1, 0.04], "moonmoth_mint", 6)
        return M
    stops = (0.0, 0.2, 0.4, 0.6, 0.72, 0.9, 1.0)
    keys = ("moonmoth_cream", "moonmoth_jade", "moonmoth_jade", "moonmoth_jade", "moonmoth_mint", "moonmoth_plum")
    M = skin(FORE, 3, 1.0, 0.0, stops, keys, 0.09, (5, 10, 14))
    w.tube([at(*ray(M[0], t / 10, 1.0)) for t in range(11)], [0.3, 0.29, 0.27, 0.25, 0.23, 0.21, 0.19, 0.17, 0.14, 0.1, 0.03], "moonmoth_plum", 8)    # the strong front edge
    skin(HIND, 3, 0.5, 0.2, stops, keys, 0.08, (4, 9, 16))
    T = curve([(a, b, 0) for a, b in TAIL], 3)                          # the tail, twisting and curling up at its end
    n = len(T) - 1
    ws = [(0.12, 0.6, 0.52, 0.36, 0.27, 0.3, 0.38, 0.42, 0.36)[min(i // 3, 7)] * (1 - i % 3 / 3) + (0.12, 0.6, 0.52, 0.36, 0.27, 0.3, 0.38, 0.42, 0.36)[min(i // 3, 7) + 1] * (i % 3 / 3) for i in range(n - 1)] + [0.28, 0.08]
    P = [at(p[0], p[1], 0.2 - 0.3 * smooth(i / n * 1.5 - 0.5)) for i, p in enumerate(T)]
    leaf(w, P[4:], ws[4:], (0, 1, 0), [0.07] * (n - 4) + [0.03], "moonmoth_plum", 8)
    leaf(w, P[:-1], [q * 0.68 for q in ws[:-2]] + [0.08], (0, 1, 0), [0.12] * (n - 1) + [0.05], "moonmoth_jade", 8)
    c, q = math.cos(0.5), math.sin(0.5)
    crescent(g2, lambda x, y, d: at(2.28 + x * c - y * q, 2.72 + x * q + y * c, d), 0.62, "moonmoth_glow2", 0.17)


def moonmoth(s):
    """Tier 26. Moonmoth: a velvet moth of the glowing forest, with a great ruff, feathered antennae and long-tailed luna wings."""
    BL.base_bull(s, dict(metal="moonmoth_gold", metal2="moonmoth_plum", hide="moonmoth_jade", hide2="moonmoth_cream", stud="moonmoth_gold", brow="moonmoth_plum", blanket="moonmoth_plum",
                         saddle="moonmoth_silk", saddle2="moonmoth_gold", grip="moonmoth_gold", gears=False, ears=False, own_tail=True))
    b, h, tl, g2h = (s.part(n) for n in ("Body", "Head", "Tail", "Glow2Head"))
    for sx, part in ((1, "L"), (-1, "R")):
        moth_wing(s, sx, part)
    # the ruff: three rings of thick fluff standing out round the neck
    for row, (y, n, L, back, key) in enumerate(((-1.25, 11, 1.25, 1.1, "moonmoth_mint"), (-1.7, 12, 1.45, 0.65, "moonmoth_cream"), (-2.12, 11, 1.2, 0.1, "moonmoth_cream"))):
        for i in range(n):
            a = 360 * (i + 0.5 * (row % 2)) / n
            p = on_trunk(y, a if a <= 180 else a - 360, -0.12)
            c = BL.at_y(TRUNK, y)[0]
            o = V(p.x, 0, p.z - c).normalized()
            l, tw = L * (1 + 0.16 * math.sin(i * 2.3 + row)), V(-o.z, 0, o.x) * 0.22 * math.sin(i * 1.7 + row)
            leaf(b, [p, p + o * l * 0.4 + V(0, back * 0.1, 0), p + o * l * 0.75 + V(0, back * 0.4, -0.05) + tw * 0.3, p + o * l + V(0, back * 0.95, -0.22) + tw], [0.36, 0.42, 0.27, 0.02], (0, -1, 0), 0.7, key, 8)
    for sx in (1, -1):                                                # fluff lying back over the hips, and boots
        for y, a0, a1, w, hang, key in ((1.55, 22, 88, 0.42, 0.3, "moonmoth_mint"), (2.15, 58, 118, 0.42, 0.3, "moonmoth_cream"), (2.2, 8, 66, 0.4, 0.3, "moonmoth_cream")):
            lock_down(b, TRUNK, y, sx * a0, y + 0.35, sx * a1, w, key, 0.2, hang, 0.25)
        for y in (1.62, -1.45):
            for i in range(5):
                a = TAU * i / 5 + 0.3
                d = V(math.cos(a), math.sin(a), 0)
                c = V(sx * 0.93, y, 0)
                leaf(b, [c + d * 0.42 + V(0, 0, 2.95), c + d * 0.62 + V(0, 0, 2.65), c + d * 0.72 + V(0, 0, 2.3), c + d * 0.8 + V(0, 0, 2.0)], [0.26, 0.38, 0.38, 0.12], d, 0.45, "moonmoth_cream", 8)
        # antennae: a horn-like rib with broad barbs both sides, like a feather
        c = curve([(sx * 0.48, -2.95, 4.95), (sx * 1.25, -2.92, 5.3), (sx * 2.15, -2.85, 5.45), (sx * 3.05, -2.75, 5.85), (sx * 3.65, -2.7, 6.75)], 5)
        h.tube(c, [0.3 - 0.0125 * i for i in range(21)], "moonmoth_plum", 9)
        for i in range(8):
            j = 5 + 2 * i if i < 7 else 18
            d = (c[j + 1] - c[j - 1]).normalized()
            up = V(0, -0.15, 1)
            up = (up - d * up.dot(d)).normalized()
            for e in (1, -1):
                L = (0.45, 0.62, 0.74, 0.78, 0.74, 0.64, 0.5, 0.34)[i] * (1 if e > 0 else 0.85)
                q = c[j]
                leaf(h, [q, q + up * e * L * 0.45 + d * L * 0.22, q + up * e * L * 0.85 + d * L * 0.6, q + up * e * L * 1.0 + d * L * 0.95], [0.14, 0.2, 0.14, 0.02], (0, -1, 0), 0.32, "moonmoth_mint", 6)
        for y, z, L in ((-2.5, 4.55, 0.85), (-2.75, 4.05, 0.75)):          # cheek fluff
            leaf(h, [(sx * 0.66, y, z), (sx * 0.98, y + 0.1, z), (sx * 1.18, y + 0.35, z - 0.12), (sx * 1.24, y + L * 0.8, z - 0.3)], [0.24, 0.34, 0.28, 0.06], (0, -0.5, 1), 0.6, "moonmoth_cream", 8)
    for x, L in ((-0.36, 0.5), (0.36, 0.5), (0, 0.62)):                    # a soft crest
        leaf(h, [(x * 0.7, -3.2, 5.0), (x, -3.1, 5.4), (x * 1.25, -2.8, 5.45 + L * 0.35), (x * 1.4, -2.4, 5.4 + L * 0.4)], [0.2, 0.3, 0.26, 0.06], (0, -0.6, 1), 0.6, "moonmoth_jade", 8)
    crescent(g2h, lambda x, y, d: V(y, -3.7 - d - 0.25 * (x - 0.2), 5.42 + x), 0.48, "moonmoth_glow2", 0.07, 12)
    # abdomen: soft fat rings, narrowing
    c = curve([(0, 2.45, 3.75), (0, 3.2, 3.75), (0, 3.95, 3.5), (0, 4.6, 3.55), (0, 5.05, 3.95)], 2)
    for i in range(6):
        p, q = c[i + 1], c[min(i + 3, 8)]
        r = (0.88, 0.82, 0.72, 0.6, 0.46, 0.32)[i]
        M = towards(p, q - p)
        tl.lathe([(0, -0.3), (r * 0.7, -0.28), (r, 0.0), (r * 0.96, 0.22), (r * 0.6, 0.5), (0, 0.56)], 14, "moonmoth_cream" if i % 2 == 0 else "moonmoth_jade", M=M)
    for x in (-0.3, 0.3, 0):
        leaf(tl, [(x * 0.5, 4.75, 3.7), (x * 1.1, 5.1, 4.1), (x * 1.9, 5.25, 4.6), (x * 2.7, 5.1, 5.05 + (0.25 if not x else 0))], [0.2, 0.27, 0.22, 0.03], (0, 1, -0.4), 0.5, "moonmoth_plum", 8)

    # Mat: a night pool with the moon in it
    BL.mat(s, "moonmoth_night", "moonmoth_pool")
    p, gp, gp2, r = s.part("Pad"), s.part("GlowPad"), s.part("Glow2Pad"), s.part("Ring")
    c, q = math.cos(math.radians(62)), math.sin(math.radians(62))         # open to the back left
    crescent(gp, lambda x, y, d: V(x * c - y * q, x * q + y * c, 0.47 + d), 5.1, "moonmoth_glow", 0.05, 40, 0.3, 0.78)
    for q, a0, a1 in ((5.2, 128, 218), (4.3, 140, 205), (3.4, 150, 196)):    # its light on the water
        ribbon(p, arc(q, a0, a1, 16), [0.02 + 0.11 * math.sin(math.pi * i / 16) for i in range(17)], 0.5, "moonmoth_wave")

    # Fence: slender lamp posts, each holding up a new moon, with silk hung between them and a seed of light in each bay
    turn = (66, 104, 142, 180, 218, 256, 294)
    H = (3.0, 3.7, 4.3, 4.75, 4.3, 3.7, 3.0)
    P = [arc(6.85, a, a, 1)[0] for a in turn]
    for (x, y), z in zip(P, H):
        d = V(x, y, 0).normalized()
        t = V(-d.y, d.x, 0)
        r.lathe([(0.52, 0), (0.55, 0.16), (0.36, 0.34), (0.2, 0.6), (0.13, z * 0.5), (0.11, z - 0.12)], 10, "moonmoth_night", at=(x, y, 0))
        r.lathe([(0.2, -0.1), (0.24, 0), (0.2, 0.1)], 10, "moonmoth_gold", at=(x, y, z * 0.42))
        r.lathe([(0.1, -0.16), (0.27, 0.02), (0.3, 0.12), (0.12, 0.2)], 10, "moonmoth_gold", at=(x, y, z - 0.1))
        crescent(gp2, lambda u, v, w: V(x, y, z + 0.7 + u) + t * v + d * w, 0.72, "moonmoth_glow2", 0.13, 14)
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(P, P[1:])):
        A, C, zA, zC = V(x0, y0, 0), V(x1, y1, 0), H[i] - 0.25, H[i + 1] - 0.25
        d = ((A + C) / 2).normalized()
        F, B = [], []
        for j in range(13):
            t = j / 12
            sag = 4 * t * (1 - t)
            m = A + (C - A) * t + V(0, 0, zA + (zC - zA) * t)
            row = []
            for u in range(4):                                        # it hangs in three soft folds
                z = -0.12 - sag * (0.35 + 0.42 * u) - 0.16 * u * (1 - sag) - 0.08
                row.append(m + V(0, 0, z) + d * (0.16 * math.sin(u * 2.4) * sag))
            F.append([v + d * 0.04 for v in row])
            B.append([v - d * 0.04 for v in row])
        key = ("moonmoth_silk", "moonmoth_cream")[i % 2]
        sheet(r, F, B, lambda a, c, key=key: "moonmoth_gold" if c == 2 else key)
        m = (A + C) / 2 + V(0, 0, (zA + zC) / 2 - 1.75)
        r.tube([m + V(0, 0, 0.4), m - V(0, 0, 0.2)], 0.05, "moonmoth_gold", 5)
        r.lathe([(0.05, 0.12), (0.2, 0.0), (0.27, -0.2), (0.2, -0.16), (0, -0.05)], 8, "moonmoth_gold", at=m - V(0, 0, 0.12))
        gp.lathe([(0, 0.0), (0.18, -0.12), (0.27, -0.42), (0.18, -0.72), (0, -0.98)], 10, "moonmoth_glow", at=m - V(0, 0, 0.12))


LOOKS = {"Glowcap": glowcap, "Moonmoth": moonmoth}
