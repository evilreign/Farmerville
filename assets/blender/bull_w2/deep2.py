"""Zones 5 and 6: Crystal Scorpion, Mammoth Mauler, Aurora Yak."""
import math

from mathutils import Matrix, Vector

from bull_w2 import BL

V, TAU, sol = BL.V, math.tau, BL.sol

PAINTS = {
    "scorpion_hide": sol((50, 26, 88), (82, 48, 134), 0.7), "scorpion_plate": sol((122, 52, 200), (176, 98, 246), 0.6), "scorpion_deep": sol((76, 32, 144), (118, 62, 196), 0.6),
    "scorpion_lilac": sol((166, 128, 240), (216, 190, 255), 0.5), "scorpion_metal": sol((54, 44, 92), (92, 80, 140), 0.7), "scorpion_teal": sol((16, 104, 128), (44, 160, 178), 0.6),
    "scorpion_stone": sol((38, 22, 78), (62, 40, 116), 0.8), "scorpion_cyan": sol((30, 132, 186), (86, 200, 232), 0.6), "scorpion_glow": sol((255, 40, 190), (255, 110, 220), 0.4), "scorpion_glow2": sol((40, 220, 255), (150, 246, 255), 0.4),
    "mammoth_coat": sol((112, 54, 32), (158, 84, 50), 0.8), "mammoth_dark": sol((70, 36, 28), (106, 56, 40), 0.8), "mammoth_light": sol((164, 92, 54), (206, 130, 80), 0.8),
    "mammoth_skin": sol((108, 74, 66), (146, 106, 92), 0.8), "mammoth_ivory": sol((232, 214, 176), (255, 246, 220), 0.6), "mammoth_horn": sol((52, 40, 42), (88, 70, 66), 0.6),
    "mammoth_ice": sol((112, 186, 236), (198, 236, 255), 0.6), "mammoth_deep": sol((40, 92, 150), (72, 134, 192), 0.8), "mammoth_blue": sol((30, 74, 146), (52, 108, 186), 0.6),
    "mammoth_shadow": sol((22, 52, 96), (36, 74, 124), 0.8), "mammoth_glow": sol((110, 226, 255), (200, 250, 255), 0.4),
    "aurora_night": sol((22, 28, 92), (42, 54, 138), 0.7), "aurora_mid": sol((48, 78, 178), (82, 122, 222), 0.6), "aurora_star": sol((150, 196, 246), (222, 242, 255), 0.5),
    "aurora_horn": sol((206, 214, 236), (250, 252, 255), 0.5), "aurora_horn_d": sol((74, 84, 140), (118, 130, 190), 0.6), "aurora_silver": sol((150, 164, 200), (214, 224, 246), 0.5),
    "aurora_veil": sol((132, 62, 214), (206, 120, 252), 0.6), "aurora_plum": sol((104, 44, 132), (152, 78, 180), 0.6), "aurora_sky": sol((14, 20, 88), (30, 42, 132), 0.9), "aurora_rock": sol((54, 64, 116), (90, 104, 164), 0.9),
    "aurora_glow": sol((60, 255, 160), (150, 255, 200), 0.4), "aurora_glow2": sol((220, 100, 255), (240, 160, 255), 0.4),
}
GLOWS = ("scorpion_glow", "scorpion_glow2", "mammoth_glow", "aurora_glow", "aurora_glow2")
SHINE = {"Scorpion": ((255, 50, 190), (60, 225, 255)), "Mammoth": ((120, 225, 255), (120, 225, 255)), "Aurora": ((40, 255, 120), (175, 70, 255))}


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def frame(at, z, x=(1, 0, 0)):
    """z runs along, x sideways."""
    z = Vector(z).normalized()
    x = Vector(x)
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    return Matrix(((x.x, y.x, z.x, at[0]), (x.y, y.y, z.y, at[1]), (x.z, y.z, z.z, at[2]), (0, 0, 0, 1)))


def many(v, n):
    """A width along n points: one number, or a list of stops spread evenly over them."""
    if not isinstance(v, (list, tuple)):
        return [v] * n
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(v) - 1)
        j = min(int(t), len(v) - 2)
        out.append(v[j] + (v[j + 1] - v[j]) * (t - j))
    return out


def sweep(k, pts, w, t, key, nrm, sides=8, turn=0.0):
    """An oval bar along pts: half width w, half thickness t along nrm (one, or one for each point). key may be a list of (up to this share, key)."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    w, t = many(w, n), many(t, n)
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        m = Vector(nrm[i] if isinstance(nrm, list) else nrm)
        m = (m - d * m.dot(d)).normalized()
        b = d.cross(m)
        rings.append([p + b * math.cos(TAU * j / sides + turn) * w[i] + m * math.sin(TAU * j / sides + turn) * t[i] for j in range(sides)])
    a = 0
    for upto, c in key if isinstance(key, list) else [(1.0, key)]:
        e = round(upto * (n - 1))
        k.loft(rings[a:e + 1], c)
        a = e


def slab(k, poly, z0, z1, key):
    """A flat shape lying on the mat."""
    k.loft([[(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in poly]], key)


def strip(k, pts, w, key, z0=0.4, z1=0.52):
    """A flat band on the mat along pts, w wide on each side."""
    pts = [V(x, y, 0) for x, y in pts]
    n = len(pts)
    left, right = [], []
    for i, (p, q) in enumerate(zip(pts, many(w, n))):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        left.append(p + V(-d.y, d.x, 0) * q)
        right.append(p - V(-d.y, d.x, 0) * q)
    k.loft([[a + V(0, 0, z0), b + V(0, 0, z0), b + V(0, 0, z1), a + V(0, 0, z1)] for a, b in zip(left, right)], key)


def bend(pts, per=5):
    """BL.curve for flat points."""
    return [(p.x, p.y) for p in BL.curve([(x, y, 0) for x, y in pts], per)]


def crystal(k, at, d, H, r, key, sides=6, cut=0.3, rot=0.2):
    """One long cut crystal: straight sides and a point that is off the middle, so that its facets are all of different sizes."""
    M = frame(at, d)
    ring = lambda q, z: [M @ V(math.cos(rot + TAU * i / sides) * q, math.sin(rot + TAU * i / sides) * q, z(i)) for i in range(sides)]
    top = H * (1 - cut)
    k.loft([ring(r * 0.82, lambda i: 0), ring(r, lambda i: top + H * cut * 0.42 * math.cos(TAU * i / sides + 0.6))]
           + [[M @ V(r * 0.22 + 0.02 * math.cos(TAU * i / sides), 0.02 * math.sin(TAU * i / sides), H) for i in range(sides)]], key)


def mound(k, at, rx, ry, h, key, yaw=0.0):
    """A soft heap of snow."""
    M = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Diagonal((rx, ry, h, 1))
    k.lathe([(1.0, 0), (0.94, 0.34), (0.72, 0.7), (0.4, 0.93), (0, 1.0)], 10, key, M=M)


# ---------------------------------------------------------------------------
# 28. Crystal Scorpion
# ---------------------------------------------------------------------------
def scorpion(s):
    """Tier 28. Crystal Scorpion: plates of violet glass, two great pincers, and a tail that arches over the rider's hat."""
    BL.base_bull(s, dict(metal="scorpion_metal", metal2="scorpion_lilac", hide="scorpion_hide", hide2="scorpion_deep", stud="scorpion_lilac", brow="scorpion_plate",
                         blanket="scorpion_teal", saddle="scorpion_teal", saddle2="scorpion_lilac", grip="scorpion_lilac", tail="scorpion_hide", tuft="scorpion_hide",
                         ring=False, gears=False, ears=False, own_tail=True))
    b, h, tl, r = s.part("Body"), s.part("Head"), s.part("Tail"), s.part("Ring")
    gb, gh, gt, gp, cb, ct, cp = (s.part(n) for n in ("GlowBody", "GlowHead", "GlowTail", "GlowPad", "Glow2Body", "Glow2Tail", "Glow2Pad"))

    def plate(k, rings, y0, y1, key, lift, angs=(-122, -88, -56, -22, 22, 56, 88, 122), p=2.2):
        """An armour plate over the back: tucked in at y0, standing off at y1, in flat facets, its back edge drawn out along the spine."""
        rows = []
        for a in angs:
            e = y1 + 0.16 * math.cos(math.radians(a))
            rows.append([BL.on_trunk(y0, a, -0.05, rings, p), BL.on_trunk(y0, a, 0.12, rings, p), BL.on_trunk((y0 + e) / 2, a, 0.1 + lift * 0.7, rings, p),
                         BL.on_trunk(e, a, lift + 0.08, rings, p), BL.on_trunk(e, a, lift - 0.06, rings, p), BL.on_trunk((y0 + e) / 2, a, -0.05, rings, p)])
        k.loft(rows, key)

    for y0, y1, lift in ((-2.42, -1.88, 0.26), (-2.0, -1.4, 0.3), (-1.52, -0.98, 0.26), (1.3, 1.86, 0.24), (1.78, 2.34, 0.24), (2.24, 2.74, 0.2)):
        plate(b, BL.TRUNK, y0, y1, "scorpion_plate", lift)
        rows = [[BL.on_trunk(y1 + 0.16 * math.cos(math.radians(a)) + dy, a, o, p=2.2) for dy, o in ((-0.1, lift + 0.05), (-0.1, lift + 0.115), (0.03, lift + 0.12), (0.03, lift - 0.03))]
                for a in (-122, -88, -56, -22, 22, 56, 88, 122)]
        b.loft(rows, "scorpion_lilac")                                  # its polished rim
        rows = [[BL.on_trunk(y1 + 0.16 * math.cos(math.radians(a)) + dy, a, o) for dy, o in ((-0.1, 0.02), (-0.1, lift - 0.07), (0.07, lift - 0.12), (0.07, 0.02))]
                for a in range(-118, 119, 17)]
        gb.loft(rows, "scorpion_glow")                                  # light from under the edge
    plate(h, BL.SKULL, -2.95, -2.3, "scorpion_plate", 0.2, (-120, -80, -40, 0, 40, 80, 120))

    for sx in (1, -1):
        m = lambda *q: [V(sx * x, y, z) for x, y, z in q]
        # The pincer: two arm pieces, a swollen hand, a fixed finger outside and a hooked one inside
        sweep(b, m((0.75, -1.75, 3.2), (1.3, -1.85, 3.12), (1.8, -2.0, 2.9), (2.12, -2.2, 2.82)), [0.4, 0.36, 0.44, 0.34], [0.4, 0.34, 0.42, 0.32], "scorpion_deep", V(0, 0, 1), 6)
        sweep(b, m((2.0, -2.02, 2.8), (2.28, -2.4, 2.95), (2.52, -2.85, 3.15), (2.6, -3.15, 3.22)), [0.36, 0.42, 0.52, 0.34], [0.36, 0.4, 0.48, 0.32], "scorpion_plate", V(0, 0, 1), 6)
        sweep(b, m((2.58, -2.95, 3.2), (2.66, -3.3, 3.24), (2.72, -3.75, 3.3), (2.7, -4.2, 3.32), (2.66, -4.5, 3.32)), [0.3, 0.68, 0.86, 0.76, 0.5], [0.28, 0.5, 0.6, 0.5, 0.34], "scorpion_plate", V(0, 0, 1), 8, 0.39)
        sweep(b, BL.curve(m((3.05, -4.0, 3.32), (3.5, -4.5, 3.35), (3.35, -5.0, 3.38), (2.75, -5.6, 3.4)), 3), [0.4, 0.36, 0.27, 0.03], [0.42, 0.36, 0.26, 0.03], "scorpion_lilac", V(0, 0, 1), 6)
        sweep(b, BL.curve(m((2.25, -4.0, 3.34), (1.82, -4.45, 3.38), (1.8, -4.95, 3.4), (2.2, -5.5, 3.42)), 3), [0.33, 0.27, 0.2, 0.03], [0.4, 0.32, 0.24, 0.03], "scorpion_lilac", V(0, 0, 1), 6)
        sweep(gb, BL.curve(m((2.7, -4.35, 3.36), (3.08, -4.6, 3.37), (3.05, -4.95, 3.39), (2.72, -5.36, 3.41)), 3), [0.1, 0.12, 0.1, 0.02], [0.14, 0.17, 0.12, 0.02], "scorpion_glow", V(0, 0, 1), 6)    # its hot edge
        # Three folded legs: up to the knee, then down to a point of light
        for y, ky, ty in ((0.75, 0.75, 0.55), (1.35, 1.75, 1.95), (1.95, 2.75, 3.35)):
            x = 2.35 if ky < 2 else 2.15
            knee = V(sx * x, ky, 3.62)
            sweep(b, [V(sx * 0.85, y, 2.85), (V(sx * 0.85, y, 2.85) + knee) / 2 + V(0, 0, 0.12), knee + V(sx * 0.1, 0, 0.06)], [0.2, 0.25, 0.15], [0.2, 0.25, 0.15], "scorpion_deep", V(0, 1, 0), 6)
            foot = V(sx * (x + 0.85), ty, 1.75)
            sweep(b, [knee + V(sx * -0.06, 0, 0.12), knee.lerp(foot, 0.3) + V(sx * 0.12, 0, 0.05), knee.lerp(foot, 0.72)], [0.17, 0.23, 0.14], [0.17, 0.23, 0.14], "scorpion_plate", V(0, 1, 0), 6)
            sweep(cb, [knee.lerp(foot, 0.68), foot], [0.12, 0.02], [0.12, 0.02], "scorpion_glow2", V(0, 1, 0), 6)
        for a, y, H, q in ((44, -1.75, 1.25, 0.27), (66, -1.5, 0.95, 0.22), (60, -2.1, 0.8, 0.19)):    # crystals out of the shoulder, combed back
            crystal(b, BL.on_trunk(y, sx * a, 0.0), (sx * 0.75, 0.55, 0.75), H, q, "scorpion_lilac")
        # Horns like a pair of mandibles: out, forward, and hooked in
        pts = m((0.5, -2.85, 4.95), (1.3, -2.7, 5.2), (2.05, -3.0, 5.55), (2.3, -3.8, 5.85), (1.95, -4.55, 5.9), (1.45, -4.9, 5.72))
        c = BL.curve(pts, 4)
        sweep(h, c[:15], [0.4, 0.42, 0.36, 0.26], [0.38, 0.4, 0.34, 0.24], [(0.72, "scorpion_plate"), (1.0, "scorpion_lilac")], V(0, 0, 1), 6)
        sweep(gh, c[13:], [0.24, 0.2, 0.15, 0.02], [0.22, 0.18, 0.14, 0.02], "scorpion_glow", V(0, 0, 1), 6)
        sweep(h, m((2.08, -3.35, 5.7), (1.7, -3.6, 5.72), (1.45, -3.95, 5.68)), [0.24, 0.17, 0.02], [0.2, 0.14, 0.02], "scorpion_lilac", V(0, 0, 1), 6)    # its barb

    # The tail: five segments that widen towards their far end, then the sting. It keeps 6 studs from its joint, so it clears the hat when it whips forward.
    path = [V(0, 2.45, 3.75), V(0, 3.75, 4.35), V(0, 4.75, 5.45), V(0, 5.15, 6.9), V(0, 4.85, 8.35), V(0, 3.95, 9.5)]
    size = (0.9, 0.88, 0.84, 0.77, 0.68)
    for i, q in enumerate(size):
        a, e = path[i], path[i + 1]
        L = (e - a).length
        M = frame(a, e - a) @ Matrix.Diagonal((1.12, 0.94, 1, 1))
        tl.lathe([(q * 0.56, L * 0.04), (q * 0.84, L * 0.16), (q * 0.9, L * 0.5), (q * 1.04, L * 0.8), (q * 0.7, L * 0.93)], 8, "scorpion_plate" if i % 2 else "scorpion_deep", M=M, rot=TAU / 16)
        BL.globe(ct, e, q * 0.66, ("scorpion_glow2",), frame((0, 0, 0), path[min(i + 2, 5)] - a) if i < 4 else M.to_3x3().to_4x4(), 10, 6)    # a joint full of light
        out = ((e - a).normalized()).cross(V(1, 0, 0))
        if out.dot((a + e) / 2 - V(0, 2.0, 7.0)) < 0:
            out = -out
        for sx in (1, -1):                                             # a pair of crystal keels along its outer side
            f = lambda t, o: a.lerp(e, t) + V(sx * q * 0.42, 0, 0) + out * q * o
            sweep(tl, [f(0.08, 0.55), f(0.4, 0.84), f(0.78, 1.0), f(1.06, 1.22)], [0.08, 0.17, 0.17, 0.02], [0.08, 0.17, 0.2, 0.02], "scorpion_lilac", out, 6)
    c = BL.curve([(0, 3.75, 9.62), (0, 3.2, 10.08), (0, 2.5, 10.3), (0, 1.9, 10.32), (0, 1.35, 10.14), (0, 1.0, 9.72)], 3)
    sweep(tl, c[:11], [0.3, 0.78, 0.84, 0.62, 0.34], [0.28, 0.66, 0.7, 0.52, 0.32], "scorpion_plate", V(0, 0, 1), 8, TAU / 16)
    sweep(gt, c[9:], [0.28, 0.27, 0.2, 0.02], [0.26, 0.25, 0.19, 0.02], "scorpion_glow", V(0, 0, 1), 8)

    BL.mat(s, "scorpion_deep", "scorpion_stone")
    # The emblem: the turntable is the scorpion's body
    for sx in (1, -1):
        f = lambda pts: [(sx * x, y) for x, y in pts]
        strip(gp, bend(f([(1.45, -1.55), (2.5, -1.9), (3.05, -2.75)])), [0.22, 0.2, 0.24], "scorpion_glow")
        strip(gp, bend(f([(3.0, -2.9), (3.55, -3.5), (3.3, -4.2), (2.55, -4.75)])), [0.3, 0.46, 0.3, 0.02], "scorpion_glow")
        strip(gp, bend(f([(2.75, -3.1), (2.35, -3.6), (2.2, -4.2), (2.3, -4.6)])), [0.16, 0.28, 0.18, 0.02], "scorpion_glow")
        for y0, ky, ty in ((-0.5, -0.9, -0.1), (0.4, 0.55, 1.6), (1.2, 1.9, 3.2)):
            strip(gp, f([(2.05, y0), (3.5, ky), (4.75, ty)]), [0.17, 0.19, 0.04], "scorpion_glow")
    tail = [V(0, 2.1, 0), V(-0.1, 3.0, 0), V(0.05, 3.9, 0), V(0.65, 4.65, 0), V(1.6, 4.95, 0)]
    for i in range(4):
        d = tail[i + 1] - tail[i]
        a, e = tail[i] + d * 0.06, tail[i] + d * 0.92
        strip(gp, [(a.x, a.y), (e.x, e.y)], [0.34 - 0.04 * i, 0.46 - 0.05 * i], "scorpion_glow")
    strip(cp, bend([(1.65, 4.95), (2.35, 4.75), (2.65, 4.15), (2.35, 3.55)]), [0.2, 0.34, 0.2, 0.02], "scorpion_glow2")

    # Walls of crystal, tallest at the back: big blades side by side, with a lower row at their feet
    wall = ((64, 2.3, 0.62, 0.3), (78, 3.5, 0.72, 0.1), (93, 2.7, 0.66, -0.2), (109, 4.2, 0.8, 0.15), (125, 3.4, 0.7, -0.1), (141, 5.1, 0.86, 0.12), (158, 4.3, 0.76, -0.08), (177, 5.95, 0.98, 0.0))
    for i, (a, H, q, lean) in enumerate(wall):
        for sx in (1, -1) if a < 170 else (1,):
            H2 = H * (1 if sx > 0 else 0.92)
            x, y = BL.arc(6.75, a * sx, a * sx, 1)[0]
            d = V(x, y, 0).normalized()
            t = V(-d.y, d.x, 0) * sx
            crystal(r, (x, y, 0), d * 0.05 + t * lean + V(0, 0, 1), H2, q, ("scorpion_plate", "scorpion_deep", "scorpion_cyan", "scorpion_deep")[(i + (sx < 0)) % 4 if a < 170 else 0], cut=0.34, rot=0.2 + i)
            if i % 2 == 0:
                p = V(x, y, 0) - d * 0.55 + t * 0.75
                crystal(gp if i % 4 == 0 else cp, p, d * -0.3 + t * 0.3 + V(0, 0, 1), H2 * 0.36, 0.26, "scorpion_glow" if i % 4 == 0 else "scorpion_glow2")
            crystal(r, V(x, y, 0) + t * 0.85 - d * 0.1, t * 0.35 - d * 0.1 + V(0, 0, 1), H2 * 0.48, q * 0.6, "scorpion_deep" if i % 2 else "scorpion_plate", rot=i)


# ---------------------------------------------------------------------------
# Hair
# ---------------------------------------------------------------------------
def fall(rings, y, a, L, steps=6, flare=0.0, sway=0.0, p=2.2):
    """The way a lock of hair hangs: from the point at angle a over the side of the body, then straight down. Gives points, and the way out at each."""
    sg = 1 if a >= 0 else -1
    a, ds = abs(a), L / steps
    cz, hw, hh = BL.at_y(rings, y)
    pts, out, at = [], [], None
    for i in range(steps + 1):
        if a < 92 or at is None:
            at = BL.on_trunk(y, a, 0.0, rings, p)
            nx = BL.on_trunk(y, a + 4, 0.0, rings, p) - at
            nrm = V(-nx.z, 0, nx.x).normalized()
            a += 4 * ds / nx.length
        else:
            nrm = V(1, 0, 0.12)
            at = at + V(flare * ds, 0, -ds)
        t = i / steps
        pts.append(V(sg * at.x, y + sway * math.sin(t * 4.2) * t, at.z))
        out.append(V(sg * nrm.x, nrm.y, nrm.z))
    return pts, out


# ---------------------------------------------------------------------------
# 29. Mammoth Mauler
# ---------------------------------------------------------------------------
WOOL = [(-2.62, 3.95, 0.7, 0.85), (-2.45, 4.0, 1.12, 1.2), (-2.0, 4.18, 1.5, 1.48), (-1.5, 4.2, 1.62, 1.5), (-1.15, 4.05, 1.52, 1.25), (-0.92, 3.75, 1.3, 0.95)]
RUMP = [(1.3, 3.5, 1.2, 1.08), (1.55, 3.6, 1.42, 1.24), (2.1, 3.62, 1.46, 1.26), (2.6, 3.6, 1.15, 1.08), (2.9, 3.6, 0.6, 0.7)]


def mammoth(s):
    """Tier 29. Mammoth Mauler: a woolly mammoth with the temper of a bull, still half frozen."""
    BL.base_bull(s, dict(metal="mammoth_horn", metal2="gold", hide="mammoth_dark", hide2="mammoth_skin", stud="gold", brow="mammoth_dark", blanket="mammoth_blue",
                         saddle="mammoth_blue", saddle2="gold", grip="gold", tail="mammoth_dark", tuft="mammoth_coat", ring=False, gears=False, ears=False))
    b, h, r = s.part("Body"), s.part("Head"), s.part("Ring")
    gb, gh, gp = s.part("GlowBody"), s.part("GlowHead"), s.part("GlowPad")
    rng = s.rng
    b.loft([BL.oval(*q, p=2.2) for q in WOOL], "mammoth_dark")
    b.loft([BL.oval(*q, p=2.2) for q in RUMP], "mammoth_dark")

    def lock(k, rings, y, a, L, w, key, flare=0.12):
        pts, out = fall(rings, y, a, L, 6, flare, rng.uniform(-0.14, 0.14))
        sweep(k, pts, [w * 0.55, w * 0.95, w, w * 0.92, w * 0.62, 0.03], [0.06, 0.17, 0.2, 0.18, 0.13, 0.02], key, out, 8)
    # The coat, in tiers from the skirt up, each lying over the one below
    tones = ("mammoth_coat", "mammoth_light", "mammoth_coat", "mammoth_dark")
    n = 0
    for rings, ys in ((WOOL, (-2.3, -1.72, -1.15)), (RUMP, (1.5, 2.05, 2.55))):
        for a, L, dy, w in ((78, 2.25, 0.0, 0.46), (46, 1.95, 0.26, 0.44), (14, 1.6, 0.05, 0.42)):
            for y in ys:
                for sx in (1, -1):
                    y2 = min(max(y + dy, rings[0][0] + 0.12), rings[-1][0] - 0.12)
                    lock(b, rings, y2, sx * a, L * rng.uniform(0.94, 1.06), w, tones[n % 3 if a > 20 else (n + 1) % 3])
                n += 1
    for i, y in enumerate((-0.6, -0.05, 0.5, 1.05)):                      # the skirt goes on under the blanket
        for sx in (1, -1):
            lock(b, BL.TRUNK, y, sx * 106, 1.05 + 0.1 * (i % 2), 0.42, tones[(i + 1) % 3], 0.2)
    for x, L, key in ((-0.62, 2.0, "mammoth_coat"), (0.62, 2.0, "mammoth_coat"), (-0.22, 2.2, "mammoth_light"), (0.24, 2.15, "mammoth_dark")):    # over the rump
        sweep(b, BL.curve([(x * 0.8, 2.35, 4.72), (x, 2.8, 4.45), (x * 1.1, 3.02, 3.7), (x * 1.15, 3.04, 3.0), (x, 3.1, 4.4 - L)], 2), [0.25, 0.42, 0.44, 0.34, 0.03], [0.08, 0.18, 0.2, 0.15, 0.02], key, V(0, 1, 0.3), 8)
    # A wider blanket with a gold hem lies on the coat, a big ice crystal sewn on each side
    HEM = [(-0.6, 3.42, 1.24, 1.03), (1.3, 3.46, 1.26, 1.05)]
    for lo, hi, key, e in ((0.0, 100, "mammoth_blue", 0.0), (94, 106, "gold", 0.04)):
        for sx in (1, -1):
            b.loft([[BL.on_trunk(y, sx * a, o + e, HEM) for y, o in ((-0.52, -0.1), (-0.52, 0.02), (1.22, 0.02), (1.22, -0.1))] for a in [max(lo, 20) + (hi - max(lo, 20)) * i / 6 for i in range(7)]], key)

    # Head: a high dome, wool on it, small round ears, short horns
    DOME = [(-2.05, 4.75, 0.66, 0.75), (-2.35, 5.0, 0.86, 0.82), (-2.8, 5.1, 0.92, 0.84), (-3.25, 5.05, 0.84, 0.72), (-3.6, 4.9, 0.6, 0.48)]
    h.loft([BL.oval(*q, p=2.2) for q in DOME], "mammoth_dark")
    for y, a, L, w, key in ((-2.55, 84, 1.7, 0.42, "mammoth_coat"), (-2.95, 74, 1.5, 0.36, "mammoth_light"), (-2.35, 34, 1.3, 0.44, "mammoth_light"), (-2.85, 30, 1.2, 0.42, "mammoth_coat")):
        for sx in (1, -1):
            lock(h, DOME, y, sx * a, L, w, key, 0.06)
    for tip, key in (((-0.95, -3.62, 5.32), "mammoth_dark"), ((0.95, -3.62, 5.32), "mammoth_dark"), ((-0.55, -3.98, 5.36), "mammoth_coat"), ((0.55, -3.98, 5.36), "mammoth_coat"), ((0.03, -4.16, 5.2), "mammoth_light"),
                     ((-0.5, -1.75, 5.35), "mammoth_coat"), ((0.5, -1.75, 5.35), "mammoth_coat"), ((0.0, -1.6, 5.5), "mammoth_light")):    # a mop that parts at the crown and hangs in points over the brow
        c, e = V(0, -2.72, 5.9), V(*tip)
        sweep(h, BL.curve([c, c.lerp(e, 0.38) + V(0, 0, 0.18), c.lerp(e, 0.75) + V(0, 0, 0.17), e], 3), [0.18, 0.31, 0.28, 0.02], [0.12, 0.13, 0.11, 0.02], key, V(0, 0, 1), 6)
    for sx in (1, -1):
        m = lambda *q: [V(sx * x, y, z) for x, y, z in q]
        M = frame((sx * 1.28, -2.62, 4.75), (sx * 0.55, -1, 0.1), (0, 0, 1))
        h.lathe([(0.1, -0.12), (0.46, -0.08), (0.56, 0.0), (0.46, 0.08), (0.36, 0.03), (0, 0.02)], 14, "mammoth_coat", M=M)
        h.lathe([(0.35, 0.03), (0.3, 0.07), (0, 0.06)], 12, "mammoth_skin", M=M)
        c = BL.curve(m((0.6, -2.9, 5.2), (1.35, -2.85, 5.4), (1.95, -2.95, 5.85), (2.05, -3.1, 6.55), (1.75, -3.2, 7.1)), 4)
        sweep(h, c, [0.34, 0.33, 0.26, 0.17, 0.03], [0.34, 0.33, 0.26, 0.17, 0.03], "mammoth_horn", V(0, 1, 0), 10)
        for i in (4, ):
            h.lathe([(0.36, -0.1), (0.4, 0), (0.36, 0.1)], 12, "gold", M=frame(c[i], c[i + 1] - c[i - 1]))
        # Tusks: down and out of the lip, a wide sweep forward, up, and in again at the points
        c = BL.curve(m((0.5, -4.0, 3.95), (0.82, -4.55, 3.3), (1.45, -5.05, 2.6), (2.25, -5.3, 2.5), (2.85, -5.3, 3.1), (2.85, -5.35, 4.0), (2.3, -5.6, 4.6), (1.55, -5.85, 4.65)), 4)
        sweep(h, c, [0.33, 0.33, 0.32, 0.3, 0.27, 0.22, 0.15, 0.03], [0.33, 0.33, 0.32, 0.3, 0.27, 0.22, 0.15, 0.03], "mammoth_ivory", V(0, 1, 0), 10)
        h.lathe([(0.35, -0.22), (0.42, -0.16), (0.42, 0.12), (0.35, 0.18)], 12, "gold", M=frame(c[5], c[6] - c[4]))
        for i in (13, 17):
            gh.lathe([(0.27, -0.09), (0.33, -0.05), (0.33, 0.05), (0.27, 0.09)], 12, "mammoth_glow", M=frame(c[i], c[i + 1] - c[i - 1]))
    # Trunk: as wide as the muzzle where it starts, down, and curled up at the tip
    c = BL.curve([(0, -4.35, 4.3), (0, -4.95, 4.12), (0, -5.4, 3.65), (0, -5.55, 3.0), (0, -5.55, 2.4), (0, -5.8, 1.95), (0, -6.12, 2.05), (0, -6.12, 2.42)], 4)
    sweep(h, c, [0.5, 0.6, 0.5, 0.4, 0.34, 0.29, 0.25, 0.24], [0.36, 0.46, 0.44, 0.37, 0.32, 0.27, 0.22, 0.2], "mammoth_skin", V(0, 1, 0.2), 12)

    # Ice still frozen into the wool
    for sx in (1, -1):
        for y, a, d, H, q, k, key in ((-1.9, 40, (0.7, 0.3, 0.8), 1.15, 0.27, b, "mammoth_ice"), (-1.5, 58, (0.9, 0.35, 0.45), 0.9, 0.22, gb, "mammoth_glow"),
                                      (2.1, 46, (0.7, 0.5, 0.75), 1.0, 0.25, b, "mammoth_ice"), (2.45, 62, (0.9, 0.6, 0.35), 0.75, 0.2, gb, "mammoth_glow")):
            crystal(k, BL.on_trunk(y, sx * a, 0.0, WOOL if y < 0 else RUMP, 2.2), (sx * d[0], d[1], d[2]), H, q, key)

    BL.mat(s, "snow", "mammoth_deep")
    p = s.part("Pad")
    body = bend([(-3.0, 3.35), (-2.0, 2.75), (-0.7, 3.75), (1.3, 3.1), (3.0, 2.2), (3.75, 0.6), (3.7, -1.6), (3.75, -3.5), (2.5, -3.6), (2.3, -2.1), (0.6, -2.2), (-0.5, -2.3), (-0.6, -4.1), (-1.95, -4.1), (-2.2, -1.6),
                 (-3.0, -0.5), (-3.15, -2.0), (-3.7, -3.0), (-4.55, -2.7), (-4.5, -2.2), (-3.95, -2.2), (-3.95, -0.4), (-4.15, 1.3), (-3.85, 2.7), (-3.0, 3.35)], 3)[:-1]
    slab(p, body, 0.38, 0.5, "mammoth_shadow")
    strip(p, bend([(-3.4, 0.3), (-4.6, -0.5), (-5.15, 0.4), (-4.9, 1.5)]), [0.2, 0.2, 0.15, 0.02], "mammoth_ice", 0.4, 0.53)
    for a, w in ((0.35, 0.09), (1.25, 0.07), (2.75, 0.08), (4.2, 0.09), (5.3, 0.07)):    # cracks in the lake
        strip(gp, [(math.cos(a + 0.12 * math.sin(j * 2.3 + a)) * q, math.sin(a + 0.12 * math.sin(j * 2.3 + a)) * q) for j, q in enumerate((2.1, 2.9, 3.6, 4.4, 5.1, 5.5))], [w, w, w * 0.8, w, w * 0.6, 0.02], "mammoth_glow", 0.42, 0.55)

    # Arches of tusks, a banner in each
    for a, span, H in ((82, 17, 3.7), (129, 19, 4.8), (180, 21, 6.05), (231, 19, 4.8), (278, 17, 3.7)):
        o = V(*BL.arc(6.85, a, a, 1)[0], 0)
        d = o.normalized()
        t = V(-d.y, d.x, 0)
        half = math.radians(span) * 6.85
        for sg in (1, -1):
            up = V(0, 0, 1)
            c = BL.curve([o + t * sg * half * x + d * (0.22 * sg * (z > 0.5) - half * half / 13.7 * x * x) + up * H * z for x, z in ((0.92, 0.0), (1.08, 0.3), (0.98, 0.6), (0.6, 0.84), (0.02, 0.95), (-0.42, 0.98))], 4)
            q = 0.4 + 0.03 * H
            sweep(r, c, [q, q * 0.98, q * 0.86, q * 0.68, q * 0.42, 0.04], [q, q * 0.98, q * 0.86, q * 0.68, q * 0.42, 0.04], "mammoth_ivory", d, 8)
            r.lathe([(q * 0.98, -0.16), (q * 1.12, -0.1), (q * 1.12, 0.1), (q * 0.98, 0.16)], 10, "gold", M=frame(c[5], c[6] - c[4]))
            mound(r, c[0], 1.0, 0.8, 0.55, "snow", math.atan2(t.y, t.x))
        bar, w = H * 0.64, half * 0.5                                    # the banner, on a pole from tusk to tusk
        r.tube([o + t * half * 0.92 + V(0, 0, bar) - d * 0.1, o - t * half * 0.92 + V(0, 0, bar) - d * 0.1], 0.1, "mammoth_horn", 7)
        M = Matrix((( t.x, d.x, 0, o.x - d.x * 0.1), (t.y, d.y, 0, o.y - d.y * 0.1), (0, 0, 1, 0), (0, 0, 0, 1)))
        lo = H * 0.2
        r.prism([(-w, bar + 0.1), (w, bar + 0.1), (w, lo), (0, lo + 0.45), (-w, lo)], -0.05, 0.05, "mammoth_blue", axis="Y", M=M)
        r.prism([(-w, bar - 0.28), (w, bar - 0.28), (w, bar - 0.12), (-w, bar - 0.12)], -0.08, 0.08, "gold", axis="Y", M=M)
        z, q = (bar + lo) / 2 + 0.12, w * 0.55
        r.prism([(math.sin(TAU * j / 12) * (q if j % 2 == 0 else q * 0.3), z + math.cos(TAU * j / 12) * (q if j % 2 == 0 else q * 0.3)) for j in range(12)], -0.09, 0.09, "snow", axis="Y", M=M)    # a snow star
    for a, H in ((61, 1.9), (105, 2.3), (155, 2.9), (205, 2.6), (255, 2.4), (299, 1.8)):    # ice between them
        o = V(*BL.arc(6.7, a, a, 1)[0], 0)
        d = o.normalized()
        t = V(-d.y, d.x, 0)
        mound(r, o, 1.1, 0.85, 0.5, "snow", math.atan2(t.y, t.x))
        crystal(r, o, t * 0.08 + V(0, 0, 1), H, 0.42, "mammoth_ice")
        crystal(gp, o - t * 0.5 - d * 0.2, t * -0.3 + V(0, 0, 1), H * 0.6, 0.25, "mammoth_glow")
        crystal(r, o + t * 0.55, t * 0.35 + V(0, 0, 1), H * 0.55, 0.27, "mammoth_ice", rot=0.7)


# ---------------------------------------------------------------------------
# 30. Aurora Yak
# ---------------------------------------------------------------------------
YAK = [(-2.62, 3.95, 0.66, 0.8), (-2.4, 4.0, 1.05, 1.15), (-1.95, 4.12, 1.36, 1.38), (-1.45, 4.12, 1.42, 1.36), (-1.1, 3.9, 1.34, 1.08), (-0.9, 3.7, 1.18, 0.9)]
YRUMP = [(1.3, 3.48, 1.18, 1.05), (1.6, 3.52, 1.3, 1.14), (2.1, 3.55, 1.32, 1.14), (2.6, 3.55, 1.05, 1.0), (2.9, 3.6, 0.55, 0.65)]


def curtain(k, k2, pts, nrm, w, key, key2, split=0.6, t=0.045, up=None):
    """A ribbon of northern light: green along one edge, violet along the other. nrm is the way each point of it faces."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    w = many(w, n)
    lo, hi = [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        f = Vector(nrm[i])
        f = (f - d * f.dot(d)).normalized()
        u = Vector(up) if up else f.cross(d)
        for out, a, e, q in ((lo, 0.0, split, t), (hi, split - 0.03, 1.0, t * 0.7)):
            A, E = p + u * w[i] * (a - 0.5), p + u * w[i] * (e - 0.5)
            out.append([A - f * q * 0.5, (A + E) / 2 - f * q, E - f * q * 0.5, E + f * q * 0.5, (A + E) / 2 + f * q, A + f * q * 0.5])
    k.loft(lo, key)
    k2.loft(hi, key2)


def aurora(s):
    """Tier 30. Aurora Yak: midnight silk to the ground, the widest horns of all, and the northern lights streaming from them."""
    BL.base_bull(s, dict(metal="aurora_silver", metal2="aurora_plum", hide="aurora_night", hide2="aurora_mid", stud="aurora_silver", brow="aurora_mid", blanket="aurora_plum",
                         saddle="aurora_plum", saddle2="aurora_silver", grip="aurora_silver", tail="aurora_night", tuft="aurora_night", gears=False, own_tail=True))
    b, h, tl, r = s.part("Body"), s.part("Head"), s.part("Tail"), s.part("Ring")
    gb, gh, gp, vb, vh, vp = (s.part(n) for n in ("GlowBody", "GlowHead", "GlowPad", "Glow2Body", "Glow2Head", "Glow2Pad"))
    rng = s.rng
    b.loft([BL.oval(*q, p=2.2) for q in YAK], "aurora_night")
    b.loft([BL.oval(*q, p=2.2) for q in YRUMP], "aurora_night")
    fade = [(0.5, "aurora_night"), (0.78, "aurora_mid"), (1.0, "aurora_star")]

    def silk(k, rings, y, a, L, w, flare=0.08, sway=0.1, tones=("aurora_star", "aurora_mid", "aurora_night"), ends=(1.0, 0.84, 0.64)):
        """A long lock that pales towards its end: three pointed layers, each a little shorter than the one under it."""
        pts, out = fall(rings, y, a, L, 10, flare, sway)
        for j, (key, e) in enumerate(zip(tones, ends)):
            i0, i1 = (0 if key == tones[-1] else round(10 * (e - 0.45))), round(10 * e)
            q = [p + n * 0.055 * j for p, n in zip(pts, out)][i0:i1 + 1]
            u = 1 - 0.1 * j
            sweep(k, q, [w * u * 0.75, w * u, w * u, w * u * 0.62, 0.02], [0.06, 0.12, 0.12, 0.08, 0.015], key, out[i0:i1 + 1], 6, TAU / 12)
    for rings, ys in ((YAK, (-2.32, -1.95, -1.55, -1.12)), (YRUMP, (1.45, 1.85, 2.25, 2.65))):
        for i, y in enumerate(ys):
            for sx in (1, -1):
                sway = 0.12 * (-1) ** i
                silk(b, rings, y, sx * 62, (3.0, 3.15)[i % 2], 0.36, sway=sway)
                silk(b, rings, min(max(y + 0.18, rings[0][0] + 0.1), rings[-1][0] - 0.1), sx * 10, 2.5 + 0.2 * (i % 2), 0.36, 0.1, -sway, ("aurora_mid", "aurora_night"), (1.0, 0.84))
    for i, y in enumerate((-0.62, -0.18, 0.26, 0.7, 1.12)):
        for sx in (1, -1):
            silk(b, BL.TRUNK, y, sx * 104, 1.45 + 0.12 * (i % 2), 0.32, 0.1, 0.06)

    # Head: a parted mop, and horns that go out sideways, up and round
    for sx in (1, -1):
        m = lambda *q: [V(sx * x, y, z) for x, y, z in q]
        sweep(h, BL.curve(m((0.1, -3.0, 5.25), (0.42, -3.3, 5.42), (0.86, -3.45, 5.2), (1.12, -3.4, 4.6), (1.1, -3.3, 3.9), (0.98, -3.25, 3.35)), 2), [0.2, 0.34, 0.36, 0.34, 0.24, 0.03], [0.1, 0.16, 0.14, 0.12, 0.09, 0.02], fade, V(sx, -0.4, 0.8), 6)
        sweep(h, BL.curve(m((0.1, -2.7, 5.25), (0.6, -2.6, 5.2), (1.0, -2.5, 4.7), (1.1, -2.45, 3.9), (1.0, -2.45, 3.1)), 2), [0.3, 0.42, 0.42, 0.32, 0.03], [0.1, 0.16, 0.14, 0.1, 0.02], fade, V(sx, 0, 0.8), 6)
        c = BL.curve(m((0.5, -2.95, 5.0), (1.5, -2.85, 5.0), (2.6, -2.8, 5.2), (3.5, -2.85, 5.8), (3.85, -3.0, 6.7), (3.55, -3.15, 7.55), (3.0, -3.2, 8.05)), 4)
        sweep(h, c, [0.45, 0.45, 0.42, 0.36, 0.28, 0.18, 0.03], [0.45, 0.45, 0.42, 0.36, 0.28, 0.18, 0.03], [(0.34, "aurora_horn_d"), (1.0, "aurora_horn")], V(0, 1, 0), 10)
        for i in (4, 8):
            h.lathe([(0.45, -0.12), (0.53, -0.06), (0.53, 0.06), (0.45, 0.12)], 12, "aurora_silver", M=frame(c[i], c[i + 1] - c[i - 1]))
        # From the horn: one ribbon, back past the rider
        c = BL.curve(m((3.82, -3.0, 6.5), (4.02, -2.1, 6.55), (4.2, -1.0, 6.45), (4.6, 0.2, 6.7), (4.5, 1.5, 7.2), (4.9, 2.7, 7.5)), 4)
        curtain(gh, vh, c, [V(sx, 0, 0)] * len(c), [0.3, 0.75, 1.0, 1.1, 0.9, 0.08], "aurora_glow", "aurora_glow2")
        # From the shoulder: a long one that rises behind
        c = BL.curve(m((1.2, -1.7, 4.8), (1.95, -0.9, 4.7), (2.35, 0.4, 4.6), (2.1, 1.7, 5.1), (2.6, 3.0, 6.2), (2.2, 4.0, 7.6), (3.1, 4.6, 8.9), (2.7, 5.0, 10.3)), 4)
        n = len(c)
        curtain(gb, vb, c, [V(sx, 0, 0).lerp(V(sx * 0.35, -1, 0), min(1, i / n * 1.4)) for i in range(n)], [0.1, 0.8, 1.0, 1.1, 1.3, 1.4, 1.1, 0.08], "aurora_glow", "aurora_glow2")

    # Tail: a long fall of hair
    tl.tube(BL.curve([(0, 2.6, 3.95), (0, 3.1, 4.2), (0, 3.5, 4.0)], 3), 0.2, "aurora_night", 7)
    for x, L, y in ((-0.3, 2.2, 0.0), (0.3, 2.2, 0.0), (-0.14, 2.5, 0.16), (0.14, 2.5, 0.16), (0, 2.35, -0.14)):
        sweep(tl, BL.curve([(x * 0.4, 3.0, 4.18), (x, 3.55 + y, 4.05), (x * 1.5, 3.85 + y, 4.05 - L * 0.4), (x * 1.6, 3.9 + y, 4.05 - L * 0.75), (x * 1.1, 4.1 + y, 4.05 - L)], 3), [0.12, 0.28, 0.3, 0.24, 0.03], [0.1, 0.16, 0.17, 0.13, 0.02], fade, V(0, 1, 0.3), 6)

    BL.mat(s, "snow", "aurora_sky")
    p = s.part("Pad")
    rim = lambda a, q=5.63: (math.sin(math.radians(a)) * q, -math.cos(math.radians(a)) * q)
    for key, z, hills in (("aurora_mid", 0.5, ((-5.0, -1.9), (-3.6, -1.0), (-2.2, -2.1), (0, -1.7), (2.2, -2.0), (3.7, -1.2), (5.0, -2.2))), ("snow", 0.53, ((-4.6, -3.2), (-2.6, -3.0), (0, -3.9), (2.3, -3.2), (4.7, -3.1)))):
        top = bend(hills, 5)
        a0, a1 = (math.degrees(math.atan2(abs(x), -y)) for x, y in (top[-1], top[0]))
        slab(p, [q for q in top if math.hypot(*q) < 5.6] + [rim(a0 - (a0 + a1) * i / 20) for i in range(21)], 0.38, z, key)    # snow hills in front
    for k, key, off, w in ((gp, "aurora_glow", 0.0, 0.34), (vp, "aurora_glow2", 0.5, 0.2)):    # and the lights over them
        strip(k, bend([(-5.0, 0.6 + off), (-3.9, 1.7 + off), (-2.6, 2.0 + off), (-1.4, 3.1 + off), (0.3, 3.0 + off), (1.6, 3.9 + off), (3.1, 3.4 + off * 0.9)]), [0.03, w, w * 1.2, w, w * 1.2, w, 0.03], key)

    def star(k, at, q, key, M=None):
        pts = [(math.sin(TAU * i / 8) * (q if i % 2 == 0 else q * 0.3), math.cos(TAU * i / 8) * (q if i % 2 == 0 else q * 0.3)) for i in range(8)]
        slab(k, [(at[0] + x, at[1] + y) for x, y in pts], 0.4, 0.53, key)
    for x, y, q in ((4.0, 1.6, 0.6), (-3.6, 3.6, 0.45), (3.3, 0.1, 0.35)):
        star(p, (x, y), q, "aurora_star")

    # Mountains, and the lights behind them
    def peak(a, H, wide, seed):
        o = V(*BL.arc(6.65, a, a, 1)[0], 0)
        d = o.normalized()
        t = V(-d.y, d.x, 0)
        n = 8
        def ring(q, z, jag=0.0, lift=0.0):
            return [o + (t * math.cos(TAU * i / n + 0.2) * wide * q + d * math.sin(TAU * i / n + 0.2) * 1.15 * q) * (1 + 0.14 * math.sin(i * 2.4 + seed)) * (1 + lift) + V(0, 0, z * H + jag * H * (1 if i % 2 else -1)) for i in range(n)]
        r.loft([ring(1.0, 0), ring(0.72, 0.28, 0.03), ring(0.42, 0.62), ring(0.05, 0.97)], "aurora_rock")
        r.loft([ring(0.5, 0.48, 0.09, 0.02), ring(0.5, 0.52, 0.09, 0.1), ring(0.3, 0.74, 0.02, 0.12), ring(0.02, 1.0)], "snow")
    for a, H, wide in ((64, 1.7, 1.2), (84, 2.5, 1.5), (106, 2.0, 1.3), (128, 3.1, 1.7), (152, 2.6, 1.5), (178, 4.0, 1.9), (204, 2.7, 1.5), (228, 3.3, 1.7), (252, 2.1, 1.3), (276, 2.6, 1.5), (296, 1.7, 1.2)):
        peak(a, H, wide, a)
    def sheet(k, key, side, a0, a1, lo, hi, rays, ph, n=34):
        """A hanging fold of light: woven through the other one, its foot behind the peaks, its top edge drawn up into a few soft rays."""
        rows = []
        for i in range(n + 1):
            u = i / n
            a = a0 + (a1 - a0) * u
            q = 7.42 + side * 0.32 * math.cos(u * rays * TAU)
            env = math.sin(math.pi * u) ** 0.7
            ray = (0.5 + 0.5 * math.cos((u * rays + ph) * TAU)) 
            top = lo + 0.12 + (hi - lo - 0.12) * env * (0.62 + 0.38 * ray)
            foot = lo + 0.25 * math.sin(u * 7 + ph)
            rows.append([V(*BL.arc(q + o, a, a, 1)[0], z) for o, z in ((-0.05, foot), (-0.05, (foot + top) / 2), (0, top), (0.05, (foot + top) / 2), (0.05, foot))])
        k.loft(rows, key)
    for a0, a1, lo, hi, rays in ((74, 134, 1.3, 4.7, 2), (131, 229, 1.5, 6.1, 3), (226, 286, 1.3, 4.7, 2)):
        sheet(r, "aurora_veil", 1, a0, a1, lo, hi, rays, 0.5)
        sheet(gp, "aurora_glow", -1, a0 + 2, a1 - 2, lo - 0.3, lo + (hi - lo) * 0.74, rays, 0.0)


LOOKS = {"Scorpion": scorpion, "Mammoth": mammoth, "Aurora": aurora}
