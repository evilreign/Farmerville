"""Gem Tunnels and The Breakthrough: Ruby Rampage, Amber Ancient, Tricerabull."""
import math
from mathutils import Matrix, Vector
from bull_w2 import BL

V, TAU, sol = BL.V, math.tau, BL.sol
TRUNK, SKULL, on_trunk, at_y, curve, arc, oval = BL.TRUNK, BL.SKULL, BL.on_trunk, BL.at_y, BL.curve, BL.arc, BL.oval

PAINTS = {
    "ruby_a": sol((104, 8, 34), (142, 18, 48), 0.6), "ruby_b": sol((160, 16, 46), (196, 30, 62), 0.6), "ruby_c": sol((206, 32, 66), (236, 58, 88), 0.6),
    "ruby_d": sol((240, 88, 118), (255, 136, 156), 0.5), "ruby_gold": sol((206, 144, 44), (255, 214, 104), 0.6), "ruby_gold_d": sol((150, 92, 30), (196, 134, 52), 0.6),
    "ruby_velvet": sol((58, 28, 98), (90, 48, 140), 0.6), "ruby_carpet": sol((112, 0, 22), (150, 6, 34), 0.7), "ruby_chest": sol((92, 50, 34), (132, 78, 50), 0.8),
    "ruby_em_a": sol((12, 104, 72), (24, 136, 92), 0.6), "ruby_em_b": sol((34, 168, 110), (70, 204, 142), 0.6), "ruby_em_c": sol((120, 228, 178), (168, 246, 208), 0.5),
    "ruby_sa_a": sol((24, 56, 148), (36, 78, 182), 0.6), "ruby_sa_b": sol((44, 104, 214), (78, 142, 240), 0.6), "ruby_sa_c": sol((132, 188, 252), (180, 216, 255), 0.5),
    "ruby_glow": sol((255, 70, 130), (255, 120, 160), 0.3),
    "amber_a": sol((206, 108, 14), (244, 158, 38), 0.7), "amber_l": sol((244, 164, 48), (255, 206, 104), 0.7), "amber_d": sol((150, 66, 10), (190, 96, 20), 0.6),
    "amber_fossil": sol((92, 38, 12), (128, 58, 20), 0.5), "amber_bark": sol((78, 54, 42), (120, 88, 64), 1.3), "amber_bark_d": sol((52, 36, 30), (80, 58, 44), 1.0),
    "amber_fern": sol((44, 110, 52), (84, 158, 70), 0.7), "amber_fern_l": sol((116, 180, 70), (166, 216, 104), 0.6), "amber_bronze": sol((104, 74, 46), (150, 112, 70), 0.7),
    "amber_wood": sol((196, 146, 92), (224, 180, 122), 0.8), "amber_wood_d": sol((146, 96, 56), (176, 122, 76), 0.8), "amber_seat": sol((82, 40, 26), (118, 62, 38), 0.6),
    "tricera_hide": sol((62, 112, 72), (104, 152, 92), 0.8), "tricera_hide_d": sol((34, 78, 66), (58, 110, 84), 0.7), "tricera_rust": sol((168, 70, 36), (210, 108, 58), 0.7),
    "tricera_cream": sol((224, 200, 150), (248, 232, 192), 0.6), "tricera_bone": sol((222, 206, 172), (252, 242, 216), 0.6), "tricera_beak": sol((70, 58, 54), (110, 94, 82), 0.6),
    "tricera_seat": sol((104, 48, 32), (142, 74, 46), 0.6), "tricera_weave": BL.pl((196, 142, 62), (222, 172, 88), (120, 52, 34), 0.5, "h"),
    "tricera_mud": sol((168, 118, 78), (202, 152, 106), 1.0), "tricera_mud_l": sol((200, 152, 106), (226, 184, 136), 0.8), "tricera_mud_d": sol((100, 62, 42), (128, 84, 58), 0.8),
    "tricera_stone": sol((176, 136, 92), (212, 176, 128), 1.0), "tricera_stone_d": sol((128, 104, 88), (164, 138, 116), 1.0), "tricera_leaf": sol((40, 124, 48), (84, 172, 66), 0.7),
    "tricera_leaf_l": sol((112, 184, 62), (164, 218, 96), 0.6), "tricera_twig": sol((94, 64, 42), (136, 98, 64), 1.0), "tricera_glow": sol((255, 140, 40), (255, 180, 80), 0.3),
    "amber_glow": sol((255, 190, 60), (255, 216, 110), 0.3),
}
GLOWS = ("ruby_glow", "amber_glow", "tricera_glow")
SHINE = {"Ruby": ((255, 74, 132), (255, 196, 90)), "Amber": ((255, 190, 58), (255, 236, 150)), "Tricera": ((255, 138, 36), (255, 214, 96))}
for _k in PAINTS:                                                     # cut stone has a fine light edge, not a worn one
    if _k.startswith("ruby_") and "gold" not in _k:
        BL.B.FINISH[_k] = dict(ao_amt=0.4, edge_amt=0.1)
RUBY, EMERALD, SAPPHIRE = ("ruby_a", "ruby_b", "ruby_c", "ruby_d"), ("ruby_em_a", "ruby_em_b", "ruby_em_b", "ruby_em_c"), ("ruby_sa_a", "ruby_sa_b", "ruby_sa_b", "ruby_sa_c")


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def place(at, out, up=(0, 0, 1)):
    """Local x to the right, y up, z out of the surface."""
    n = Vector(out).normalized()
    u = Vector(up) - n * Vector(up).dot(n)
    u = u.normalized() if u.length > 1e-4 else n.orthogonal().normalized()
    r = u.cross(n)
    return Matrix(((r.x, u.x, n.x, at[0]), (r.y, u.y, n.y, at[1]), (r.z, u.z, n.z, at[2]), (0, 0, 0, 1)))


def facet(k, pts, key, inner):
    """One flat face of a stone. It is a pyramid with its point inside the stone (inner), so its edges stay crisp and its normal is sure."""
    pts = [Vector(p) for p in pts]
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    c = sum(pts, V(0, 0, 0)) / len(pts)
    d = Vector(inner) - c
    size = max((p - c).length for p in pts)
    if d.length < 1e-4 or abs(n.dot(d.normalized())) < 0.3:
        d = -n * size
    tip = c + d.normalized() * min(size * 0.9, d.length * 0.9)
    vs = [k.bm.verts.new(p) for p in pts]
    t = k.bm.verts.new(tip)
    k.bm.faces.new(vs)
    for i in range(len(vs)):
        k.bm.faces.new((vs[i], vs[(i + 1) % len(vs)], t))
    k._fin(vs + [t], key)


def cushion(w, h, n=8, p=2.8):
    return [(math.copysign(abs(math.cos(a)) ** (2 / p), math.cos(a)) * w, math.copysign(abs(math.sin(a)) ** (2 / p), math.sin(a)) * h) for a in (TAU * (i + 0.5) / n for i in range(n))]


def pear(w, h):
    """A drop with its point up."""
    return [(0, h), (-w * 0.52, h * 0.42), (-w, -h * 0.18), (-w * 0.78, -h * 0.68), (0, -h * 0.92), (w * 0.78, -h * 0.68), (w, -h * 0.18), (w * 0.52, h * 0.42)]


def stone(k, M, outline, h, keys, table=0.56, glow=None):
    """The upper half of a cut gem: a flat table and a ring of triangles down to the girdle."""
    n = len(outline)
    g = [M @ V(x, y, 0) for x, y in outline]
    t = [M @ V((outline[i][0] + outline[(i + 1) % n][0]) / 2 * table, (outline[i][1] + outline[(i + 1) % n][1]) / 2 * table, h) for i in range(n)]
    c = M @ V(0, 0, -h * 0.6)
    for i in range(n):
        j = (i + 1) % n
        facet(k, (g[i], g[j], t[i]), keys[(0, 2, 1)[i % 3]], c)
        facet(k, (g[j], t[j], t[i]), keys[(1, 0, 2)[i % 3]] if i != 1 else keys[3], c)
    facet(glow or k, t, "ruby_glow" if glow else keys[3], c)


def setting(k, M, outline, key, claws=(), w=0.13, deep=0.22, both=False, h=0.2):
    """The gold a gem sits in, with claws over its edge. both: open at the back too, for a stone seen from two sides."""
    def loop(q, z):
        r = max(max(abs(x), abs(y)) for x, y in outline)
        return [M @ V(x * (1 + q / r), y * (1 + q / r), z) for x, y in outline]
    prof = [(-0.05, 0.1), (w * 0.6, 0.13), (w * 1.2, 0.0), (w * 0.6, -0.13), (-0.05, -0.1)] if both else [(-0.05, 0.08), (w * 0.5, 0.12), (w, 0.0), (w * 0.3, -deep * 0.5), (-0.24, -deep)]
    k.loft([loop(q, z) for q, z in prof], key, caps=False)
    for i in claws:
        x, y = outline[i]
        for e in ((1, -1) if both else (1,)):
            k.tube([M @ V(x * 1.12, y * 1.12, 0.0), M @ V(x * 1.06, y * 1.06, e * h * 0.75), M @ V(x * 0.82, y * 0.82, e * h * 1.0)], [0.1, 0.1, 0.05], key, 6)


def cut(k, rings, ys, n, out, keys, p=2.5, skip=None):
    """A jacket of big triangles round a loft, like the faces of a cut stone."""
    rows = []
    for i, y in enumerate(ys):
        o = out[i] if isinstance(out, (list, tuple)) else out
        cz, hw, hh = at_y(rings, y)
        rows.append([V(math.copysign(abs(math.cos(a)) ** (2 / p), math.cos(a)) * (hw + o), y, cz + math.copysign(abs(math.sin(a)) ** (2 / p), math.sin(a)) * (hh + o))
                     for a in (TAU * (j + 0.5 * (i % 2)) / n + math.pi / 2 for j in range(n))])
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        mid = V(0, (ys[i] + ys[i + 1]) / 2, at_y(rings, (ys[i] + ys[i + 1]) / 2)[0])
        for j in range(n):
            q = (j + 1) % n
            tris = ((a[j], a[q], b[j]), (a[q], b[q], b[j])) if i % 2 == 0 else ((a[j], a[q], b[q]), (a[j], b[q], b[j]))
            for m, t in enumerate(tris):
                c = sum(t, V(0, 0, 0)) / 3
                lift = (c.z - mid.z) * 0.9 + (((i * 5 + min(j, n - 1 - j) * 3 + m * 4) % 7) - 3) * 0.33      # light from above, broken up
                facet(k, t, keys[max(0, min(3, int(lift + 1.5)))], mid)


def standing(a, r=6.75, z=0.0):
    """On the fence circle at angle a from the front: local x along the fence, y up, z towards the bull."""
    x, y = arc(r, a, a, 1)[0]
    return place((x, y, z), (-x, -y, 0))


# ---------------------------------------------------------------------------
# The looks
# ---------------------------------------------------------------------------
def ruby(s):
    """Tier 22. Ruby Rampage: one great cut stone set in gold, with a fan of jewels behind the saddle like the back of a throne."""
    BL.base_bull(s, dict(metal="ruby_gold", metal2="ruby_gold_d", hide="ruby_b", hide2="ruby_c", stud="ruby_gold", brow="ruby_gold", blanket="ruby_velvet",
                         saddle="ruby_velvet", saddle2="ruby_gold", grip="ruby_gold", tail="ruby_gold", tuft="ruby_c", gears=False, ears=False, own_tail=True))
    b, h, tl, gb, gh, gp = (s.part(n) for n in ("Body", "Head", "Tail", "GlowBody", "GlowHead", "GlowPad"))
    cut(b, TRUNK, (-2.34, -1.68, -0.98), 8, (0.12, 0.36, 0.2), RUBY)
    cut(b, TRUNK, (1.3, 2.0, 2.72), 8, (0.2, 0.34, 0.2), RUBY)
    facet(b, [V(math.cos(TAU * i / 8) * 0.8, 2.9, 3.6 + math.sin(TAU * i / 8) * 0.78) for i in range(8)], "ruby_c", (0, 2, 3.6))
    for y in (-0.87, 1.24):                                            # gold bands that hold the two halves
        BL.shell(b, TRUNK, y - 0.12, y + 0.12, "ruby_gold", 0.17, 1)
    for sx in (1, -1):
        for y, r, z in ((-1.55, 0.8, 3.86), (1.95, 0.82, 3.8)):         # the great stones on shoulder and haunch
            M = place((sx * (at_y(TRUNK, y)[1] + 0.27), y, z), (sx, -0.1 if y < 0 else 0.1, 0.2))
            o = cushion(r, r * 0.96)
            setting(b, M, o, "ruby_gold", (0, 3, 4, 7), 0.14, 0.42, h=0.42)
            stone(b, M, o, 0.42, RUBY, 0.55, gb)
        for y in (1.62, -1.45):                                        # facetted knees and gold anklets
            M = Matrix.Translation((sx * 0.9, y, 3.05)) @ Matrix.Rotation(sx * -0.16, 4, "Y")
            pr = [(0.68, 0.1), (0.66, -0.38), (0.5, -0.8)]
            for i in range(2):
                for j in range(7):
                    q = [M @ V(math.cos(TAU * u / 7) * r, math.sin(TAU * u / 7) * r, z) for (r, z), u in ((pr[i], j), (pr[i], j + 1), (pr[i + 1], j + 1), (pr[i + 1], j))]
                    facet(b, q, RUBY[(j + i * 2) % 3], M @ V(0, 0, pr[i][1]))
    # The fan
    root = V(0, 2.0, 4.1)
    for i, a in enumerate((-68, -35, 0, 35, 68)):
        q = (1.05, 1.22, 1.45, 1.22, 1.05)[i]
        d = V(math.sin(math.radians(a)), 0.24 + 0.05 * abs(i - 2), math.cos(math.radians(a))).normalized()
        L = (2.6, 2.95, 3.3, 2.95, 2.6)[i]
        M = place(root + d * L, V(0, -1, 0.3), d)
        o = pear(0.6 * q, 0.95 * q)
        setting(b, M, o, "ruby_gold", (0, 2, 6), 0.14, both=True, h=0.26)
        for flip in (False, True):
            stone(b, M @ Matrix.Rotation(math.pi, 4, "Y") if flip else M, o, 0.26, RUBY, 0.55, gb if i == 2 else None)
        b.tube([root + d * 0.3, root + d * (L * 0.4), M @ V(0, -0.98 * q, 0)], [0.24, 0.13, 0.17], "ruby_gold", 8)
    b.lathe([(0.95, -0.2), (1.0, 0.0), (0.78, 0.2), (0.3, 0.34)], 14, "ruby_gold", M=Matrix.Translation(root + V(0, 0.05, 0.42)) @ Matrix.Rotation(0.05, 4, "X") @ Matrix.Diagonal((1, 0.62, 1, 1)))
    # Head
    cut(h, SKULL, (-2.3, -2.75, -3.25, -3.7), 8, (0.08, 0.14, 0.12, 0.04), RUBY, 2.7)
    cut(h, SKULL, (-4.18, -4.5, -4.82, -4.97), 8, (0.07, 0.15, 0.13, -0.02), RUBY[1:] + RUBY[3:], 2.7)
    M = place((0, -3.52, 5.2), (0, -0.62, 1), (0, 1, 1))
    o = cushion(0.56, 0.6)
    setting(h, M, o, "ruby_gold", (0, 3, 4, 7), 0.13, 0.3, h=0.3)
    stone(h, M, o, 0.32, RUBY, 0.6, gh)
    pts = [(0.5, -2.95, 4.95), (1.35, -2.9, 5.0), (2.15, -3.1, 5.4), (2.5, -3.4, 6.1)]
    for sx in (1, -1):
        c = curve([(x * sx, y, z) for x, y, z in pts], 5)
        h.tube(c, [0.42 - 0.012 * i for i in range(len(c))], "ruby_gold", 10)
        d = (c[-1] - c[-3]).normalized()
        T_ = place(c[-1] - d * 0.1, d)
        h.lathe([(0.24, -0.2), (0.36, 0.0), (0.34, 0.16), (0.24, 0.22)], 8, "ruby_gold", M=T_)
        spear(h, T_ @ Matrix.Translation((0, 0, 0.1)), 0.27, 1.5, RUBY)
        T_ = place(c[4], c[5] - c[3])
        h.lathe([(0.4, -0.12), (0.5, -0.05), (0.5, 0.05), (0.4, 0.12)], 10, "ruby_gold_d", M=T_)
    # A cut drop for a tassel
    c = curve([(0, 2.7, 3.95), (0, 3.2, 4.15), (0, 3.55, 3.75), (0, 3.68, 3.2), (0, 3.7, 2.75)], 3)
    tl.tube(c, [0.2 - 0.008 * i for i in range(len(c))], "ruby_gold", 8)
    spear(tl, Matrix.Translation((0, 3.72, 2.75)) @ Matrix.Rotation(math.pi - 0.15, 4, "X"), 0.36, 1.15, RUBY)
    tl.lathe([(0.12, 0.3), (0.3, 0.05), (0.34, -0.1), (0.2, -0.16)], 8, "ruby_gold", at=(0, 3.7, 2.72))
    # The mat: a star cut like a stone, on carpet
    BL.mat(s, "ruby_gold", "ruby_carpet", None)
    p = s.part("Pad")
    p.lathe([(5.5, 0.4), (5.5, 0.52), (5.25, 0.52), (5.25, 0.4)], 48, "ruby_gold", caps=False)
    for i in range(16):                                                # eight points; each has a light and a dark side
        a, big = TAU * (i // 2) / 8, (i // 2) % 2 == 0
        R = 5.15 if big else 4.0
        e = 1 if i % 2 else -1
        tip, side, mid = V(math.sin(a) * R, -math.cos(a) * R, 0.47), V(math.sin(a + e * TAU / 16) * 2.55, -math.cos(a + e * TAU / 16) * 2.55, 0.47), V(math.sin(a) * 1.8, -math.cos(a) * 1.8, 0.66)
        key = ("ruby_c" if e > 0 else "ruby_a") if big else ("ruby_gold" if e > 0 else "ruby_gold_d")
        inn = V(mid.x, mid.y, 0) if big else V(mid.x, mid.y, 0.1)
        low = V(math.sin(a + e * TAU / 16) * 1.8, -math.cos(a + e * TAU / 16) * 1.8, 0.55)
        facet(p, (tip, side, low, mid), key, inn)
        if big:
            gp.tube([tip + (tip - mid).normalized() * -0.1, side + V(0, 0, 0.0)], [0.05, 0.08], "ruby_glow", 5)
    # The fence
    r = s.part("Ring")
    kinds = (RUBY, EMERALD, SAPPHIRE)
    angles = (62, 90, 118, 146, 214, 242, 270, 298)
    tops = []
    for i, a in enumerate(angles):
        u = min(i, 7 - i)
        H = 1.5 + 0.45 * u
        M = standing(a)
        x, y = M.translation.x, M.translation.y
        r.lathe([(0.58, 0), (0.58, 0.22), (0.36, 0.42), (0.2, 0.7), (0.17, H - 0.35), (0.3, H - 0.15), (0.34, H)], 10, "ruby_gold", at=(x, y, 0))
        q = 0.62 + 0.07 * u
        o = cushion(q, q * 1.08)
        G = M @ Matrix.Translation((0, H + q * 1.08 + 0.06, 0))
        setting(r, G, o, "ruby_gold", (0, 3, 4, 7), 0.13, both=True, h=0.3)
        for f in (G, G @ Matrix.Rotation(math.pi, 4, "Y")):
            stone(r, f, o, 0.32, kinds[u % 3], 0.58)
        tops.append(V(x, y, H - 0.2))
    for i in (0, 1, 2, 4, 5, 6):                                         # gold swags with a drop in the middle
        A, C = tops[i], tops[i + 1]
        m = (A + C) / 2 - V(0, 0, 0.75)
        r.tube(curve([A, A.lerp(m, 0.55) - V(0, 0, 0.16), m, C.lerp(m, 0.55) - V(0, 0, 0.16), C], 3), 0.09, "ruby_gold", 6)
        spear(r, Matrix.Translation(m + V(0, 0, 0.05)) @ Matrix.Rotation(math.pi, 4, "X"), 0.2, 0.6, kinds[i % 3])
    treasure(s, r, gp, kinds)


def spear(k, M, r, h, keys, n=6):
    """A long cut crystal along z: a short waist, then a point."""
    lo, hi = [M @ V(math.cos(TAU * i / n) * r * 0.62, math.sin(TAU * i / n) * r * 0.62, 0) for i in range(n)], [M @ V(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, h * 0.32) for i in range(n)]
    tip, c = M @ V(0, 0, h), M @ V(0, 0, h * 0.3)
    for i in range(n):
        j = (i + 1) % n
        facet(k, (lo[i], lo[j], hi[j], hi[i]), keys[(i * 2) % 3], c)
        facet(k, (hi[i], hi[j], tip), keys[(i * 2 + 1) % 4], c)


def treasure(s, r, gp, kinds):
    """The arch at the back: two columns, a horseshoe of gold with a great ruby on top, and a chest under it."""
    M = standing(180, 6.95)
    for sx in (1, -1):
        r.lathe([(0.7, 0), (0.7, 0.3), (0.5, 0.45), (0.42, 0.6), (0.38, 2.6), (0.5, 2.75), (0.62, 2.95), (0.62, 3.15)], 12, "ruby_gold", at=M @ V(sx * 1.95, 0, 0))
    arch = [M @ V(math.cos(t) * 1.95, 3.1 + math.sin(t) * 1.75, 0) for t in (math.pi * i / 12 for i in range(13))]
    r.tube(arch, 0.36, "ruby_gold", 8)
    r.tube([M @ V(math.cos(t) * 1.52, 3.0 + math.sin(t) * 1.36, 0) for t in (math.pi * i / 12 for i in range(13))], 0.16, "ruby_gold_d", 6)
    o = cushion(0.82, 0.82)
    G = M @ Matrix.Translation((0, 5.0, 0.05))
    setting(r, G, o, "ruby_gold", (0, 3, 4, 7), 0.2, both=True, h=0.4)
    stone(r, G, o, 0.42, RUBY, 0.6, gp)
    stone(r, G @ Matrix.Rotation(math.pi, 4, "Y"), o, 0.42, RUBY, 0.6)
    # The chest, open towards the bull and full
    D = M @ Matrix.Translation((0, 0, 0.0))
    r.box((2.3, 1.0, 1.2), (0, 0.5, 0), "ruby_chest", 0.06, M=D)
    for x in (-0.85, 0.85):
        r.box((0.24, 1.08, 1.3), (x, 0.5, 0), "ruby_gold", 0.04, M=D)
    r.box((2.4, 0.16, 1.3), (0, 0.98, 0), "ruby_gold", 0.04, M=D)
    lid = [(math.cos(t) * 0.62, math.sin(t) * 0.55) for t in (math.pi * i / 6 for i in range(7))]
    L = D @ Matrix.Translation((0, 1.02, -0.62)) @ Matrix.Rotation(-1.25, 4, "X") @ Matrix.Translation((0, 0, 0.6))
    r.prism([(y, z) for z, y in lid], -1.15, 1.15, "ruby_chest", M=L)
    for x in (-0.85, 0.85):
        r.prism([(y * 1.1, z * 1.07) for z, y in lid], x - 0.12, x + 0.12, "ruby_gold", M=L)
    r.lathe([(1.0, 0), (0.8, 0.25), (0.35, 0.48), (0, 0.55)], 12, "ruby_gold", M=D @ Matrix.Translation((0, 0.98, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Diagonal((1, 0.55, 1, 1)))
    for x, y, q, key in ((-0.45, 1.42, 0.34, kinds[2]), (0.42, 1.4, 0.4, kinds[1])):
        T_ = D @ Matrix.Translation((x, y, 0.12)) @ Matrix.Rotation(-0.7, 4, "X")
        stone(r, T_, cushion(q, q), q * 0.55, key)


# ---------------------------------------------------------------------------
def flank(rings, sx, p=2.5):
    """The side of a loft as a sheet of paper: a function of (y, z, height above it)."""
    def at(y, z, out=0.0):
        def x_(y, z):
            cz, hw, hh = at_y(rings, y)
            return hw * max(0.0, 1 - min(1, abs(z - cz) / hh) ** p) ** (1 / p)
        x, e = x_(y, z), 0.05
        n = V(1, -(x_(y + e, z) - x_(y - e, z)) / (2 * e), -(x_(y, z + e) - x_(y, z - e)) / (2 * e)).normalized()
        return V(sx * (x + n.x * out), y + n.y * out, z + n.z * out)
    return at


def inlay(k, f, outline, key, out=0.05, deep=-0.08):
    """A slightly raised shape on a flank; outline in (y, z), seen as a star from its middle."""
    cy, cz = sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)
    k.loft([[f(cy + (y - cy) * q, cz + (z - cz) * q, o) for y, z in outline] for q, o in ((1.0, deep), (0.93, out * 0.8), (0.45, out * 1.1), (0.04, out * 1.1))], key)


def lens(at, d, L, w, n=10, fat=0.0):
    """Outline of a leaf or a wing that starts at `at` and points along d; fat moves its widest place outwards."""
    dx, dy = d[0] / math.hypot(*d), d[1] / math.hypot(*d)
    out = []
    for i in range(n):
        t = TAU * i / n
        u, v = (1 - math.cos(t)) / 2, math.sin(t) * (1 + fat * -math.cos(t)) * w / 2
        out.append((at[0] + dx * u * L - dy * v, at[1] + dy * u * L + dx * v))
    return out


def streak(k, f, pts, key, out=0.05):
    """A flowing band on a flank; pts are (y, z, half width)."""
    rows = []
    c = curve([(y, z, w) for y, z, w in pts], 4)
    for i, q in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)])
        n = V(-d.y, d.x, 0).normalized()
        w = max(q.z, 0.015)
        rows.append([f(q.x + n.x * w * u, q.y + n.y * w * u, o) for u, o in ((-1, -0.07), (-0.8, out * 0.7), (0, out * 1.3), (0.8, out * 0.7), (1, -0.07))])
    k.loft(rows, key)


def drip(k, at, L, r, key, d=(0, 0, -1), sides=9):
    """Resin that ran down and hangs there: a neck and a drop."""
    k.lathe([(r * 0.5, -0.34), (r * 0.95, -0.16), (r * 0.98, 0.02), (r * 0.72, L * 0.3), (r * 0.6, L * 0.5), (r * 0.82, L * 0.72), (r * 0.72, L * 0.87), (r * 0.36, L * 0.97), (0, L)], sides, key, M=place(at, d))


def frond(k, at, yaw, H, reach, w, key, teeth=6, deep=0.5):
    """A big fern leaf that goes up and arches over towards yaw: one folded blade with a deeply toothed edge, seen from both sides."""
    o = V(math.cos(yaw), math.sin(yaw), 0)
    side = V(-o.y, o.x, 0)
    c = curve([Vector(at) + o * reach * u + V(0, 0, H * z) for u, z in ((0, 0), (0.12, 0.5), (0.4, 0.9), (0.75, 1.0), (1.0, 0.84))], 6)
    at_ = lambda t: c[min(int(t * (len(c) - 1)), len(c) - 2)].lerp(c[min(int(t * (len(c) - 1)), len(c) - 2) + 1], t * (len(c) - 1) - min(int(t * (len(c) - 1)), len(c) - 2))
    ts = [0.0, 0.16] + [0.2 + 0.8 * i / (2 * teeth) for i in range(2 * teeth + 1)]
    rows = []
    for i, t in enumerate(ts):
        p, d = at_(t), (at_(min(t + 0.04, 1)) - at_(max(t - 0.04, 0))).normalized()
        n = side.cross(d) * -1
        full = w * math.sin(math.pi * (0.2 + 0.78 * (t - 0.2) / 0.8)) if t >= 0.2 else 0.07
        q, on = (0.07, 0.0) if i < 2 else (full * (1.0 if i % 2 or deep == 1 else deep), 0.34 * full if i % 2 and deep < 1 else 0.0)      # a tooth points on towards the tip
        q = max(q, 0.03)
        e = [p + side * q * u + d * on - n * q * 0.42 for u in (-1, 1)]
        rows.append([e[0], p + n * 0.06, e[1], p - n * 0.05])
    k.loft(rows, key)


def fiddle(k, path, o, R, r0, key, turns=1.45, sides=9, rib=None):
    """A young fern, still rolled up: a stalk along path, and at its end a spiral that rolls over towards o."""
    c = curve(path, 4)[:-1]
    o = Vector(o).normalized()
    mid = Vector(path[-1]) + o * R
    n = int(15 * turns)
    for i in range(n + 1):
        a, q = TAU * turns * i / n, R * (1 - 0.86 * i / n)
        c.append(mid - o * math.cos(a) * q + V(0, 0, math.sin(a) * q))
    m = len(c) - 1
    rad = [r0 * (1 - 0.62 * i / m) for i in range(m + 1)]
    k.tube(c, rad, key, sides)
    if rib:                                                           # a light line along the outside
        w = o.cross(V(0, 0, 1))
        out = [(c[min(i + 1, m)] - c[max(i - 1, 0)]).normalized().cross(w) for i in range(m + 1)]
        k.tube([p + d * q * 0.72 for p, d, q in zip(c, out, rad)][1:-2], [q * 0.42 for q in rad][1:-2], rib, 6)
    return c, rad


def bark(k, at, r, zs, key, seed=0, sides=10, wob=0.1, jag=0.0, cap=None):
    """A trunk or a stump; zs are (height, share of r), jag breaks its top."""
    rows = []
    for m, (z, q) in enumerate(zs):
        row = []
        for i in range(sides):
            a = TAU * i / sides
            g = 1 + wob * (1 if i % 2 else -1) + 0.05 * math.sin(i * 2.3 + seed)
            row.append(V(at[0] + math.cos(a) * r * q * g, at[1] + math.sin(a) * r * q * g, at[2] + z + (jag * (0.5 + 0.5 * math.sin(i * 1.9 + seed * 1.3)) if m >= len(zs) - 1 else 0)))
        rows.append(row)
    k.loft(rows, key)
    if cap:
        top = rows[-1]
        c = sum(top, V(0, 0, 0)) / sides
        k.loft([[c + (p - c) * 0.86 + V(0, 0, h) for p in top] for h in (-0.05, 0.05)], cap)


AMB_F = [(-2.55, 3.95, 0.8, 0.86), (-2.35, 3.92, 1.12, 1.18), (-2.0, 3.88, 1.42, 1.44), (-1.5, 3.82, 1.6, 1.62), (-1.05, 3.64, 1.46, 1.36), (-0.8, 3.52, 1.2, 1.12), (-0.68, 3.48, 1.0, 0.96)]
AMB_R = [(1.27, 3.46, 1.18, 1.1), (1.5, 3.52, 1.42, 1.28), (2.0, 3.58, 1.56, 1.4), (2.5, 3.6, 1.34, 1.24), (2.85, 3.64, 0.9, 0.86), (3.0, 3.66, 0.4, 0.4)]


def smooth(rings, per=2):
    a, b = curve([r[:3] for r in rings], per), curve([(r[0], r[3], 0) for r in rings], per)
    return [(p.x, p.y, p.z, q.y) for p, q in zip(a, b)]


AMB_F, AMB_R = smooth(AMB_F), smooth(AMB_R)


def amber(s):
    """Tier 23. Amber Ancient: a bull of liquid resin that ran down a tree and caught a dragonfly and a fern; a rolled fern for a tail."""
    BL.base_bull(s, dict(metal="amber_bronze", metal2="amber_bark", hide="amber_a", hide2="amber_l", stud="amber_l", brow="amber_bark", blanket="amber_fern",
                         saddle="amber_seat", saddle2="amber_bronze", grip="amber_bark_d", tail="amber_a", tuft="amber_a", gears=False, ears=False, ring=False, own_tail=True))
    b, h, j, tl, gb, gh, gp = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail", "GlowBody", "GlowHead", "GlowPad"))
    for rings, y0, y1 in ((AMB_F, -2.36, -0.92), (AMB_R, 1.42, 2.86)):
        b.loft([oval(*r, n=18) for r in rings], "amber_a")
        rows = []                                                     # a fresh, paler layer poured over the top
        for i in range(13):
            u = i / 12
            y = y0 + (y1 - y0) * u
            w = 40 + 17 * math.cos(u * TAU * 2.5 + 0.7)
            e = 0.0 if i in (0, 12) else 0.09
            rows.append([on_trunk(y, a / 4 * w, e if abs(a) < 4 else 0.0, rings) for a in range(-4, 5)] + [on_trunk(y, a / 4 * w, -0.08, rings) for a in (4, 0, -4)])
        b.loft(rows, "amber_l")
    for sx in (1, -1):
        f, g = flank(AMB_F, sx), flank(AMB_R, sx)
        # A dragonfly in the shoulder
        t = 0.3
        R = lambda y, z, c=(-1.52, 4.0): (c[0] + y * math.cos(t) - z * math.sin(t), c[1] + y * math.sin(t) + z * math.cos(t))
        for e in (1, -1):
            for z0, up, L in ((0.3, 0.32, 0.78), (0.12, -0.28, 0.7)):
                a, q = R(e * 0.05, z0), R(e * 1.0, z0 + up)
                inlay(b, f, lens(a, (q[0] - a[0], q[1] - a[1]), L, 0.3, 10, 0.3), "amber_l", 0.05)
        streak(b, f, [(*R(0, 0.42), 0.1), (*R(0, 0.22), 0.14), (*R(0, 0.0), 0.08), (*R(0.02, -0.45), 0.06), (*R(0.06, -0.85), 0.03)], "amber_fossil", 0.09)
        inlay(b, f, lens(R(0, 0.36), (R(0, 1)[0] - R(0, 0)[0], R(0, 1)[1] - R(0, 0)[1]), 0.24, 0.3, 8), "amber_fossil", 0.12)
        # A fern in the haunch
        st = [(1.55, 2.75, 0.055), (1.68, 3.3, 0.05), (1.95, 3.9, 0.04), (2.35, 4.35, 0.02)]
        streak(b, g, st, "amber_fossil", 0.05)
        c = curve([(y, z, 0) for y, z, _ in st], 4)
        for i in range(5):
            q, d = c[2 + 2 * i], (c[3 + 2 * i] - c[1 + 2 * i]).normalized() if 3 + 2 * i < len(c) else V(0.6, 0.6, 0)
            L = (0.5, 0.56, 0.5, 0.4, 0.28)[i]
            for e in (1, -1):
                dd = V(-d.y, d.x, 0) * e + d * 0.6
                inlay(b, g, lens((q.x, q.y), (dd.x, dd.y), L, 0.17, 8), "amber_fossil", 0.045)
        # Light in the depths, and resin that runs down
        streak(gb, f, [(-2.2, 3.75, 0.02), (-2.05, 3.35, 0.11), (-1.7, 3.05, 0.14), (-1.2, 2.98, 0.02)], "amber_glow", 0.03)
        streak(gb, g, [(2.72, 4.05, 0.02), (2.66, 3.6, 0.1), (2.42, 3.15, 0.13), (2.05, 2.95, 0.02)], "amber_glow", 0.03)
        for y, z, L, r in ((-2.02, 2.62, 0.75, 0.2), (-0.92, 2.6, 0.95, 0.2), (0.35, 2.56, 0.7, 0.19), (2.45, 2.5, 0.8, 0.2)):
            drip(b, (sx * (1.02 if y < 2 else 0.8), y, z), L, r, "amber_a")
        for y in (1.62, -1.45):                                        # feet like tree stumps
            bark(b, (sx * 1.02, y, 1.86), 0.62, ((0, 1.22), (0.22, 1.02), (0.62, 0.94), (0.86, 1.0)), "amber_bark", y + sx, 9, 0.07)
        # Horns: long drops, thick where they start, lit from inside
        pts = [(0.4, -2.85, 4.9), (1.25, -2.85, 5.0), (2.05, -2.95, 5.5), (2.4, -2.9, 6.3), (2.2, -2.6, 7.1), (1.75, -2.35, 7.35)]
        c = curve([(x * sx, y, z) for x, y, z in pts], 4)
        n = len(c) - 1
        rad = [0.56 * (1 - (i / n) ** 1.5 * 0.86) for i in range(n + 1)]
        h.tube(c, rad, "amber_a", 12)
        gh.tube([p + V(0, -0.1, 0.0) - V(0, rad[i] * 0.86, 0) + V(0, 0.1, 0) for i, p in enumerate(c)][5:17], [0.02, 0.08, 0.12, 0.14, 0.15, 0.15, 0.14, 0.12, 0.1, 0.08, 0.05, 0.02], "amber_glow", 6)
        for i, L in ((6, 0.75), (10, 0.5)):
            drip(h, c[i] - V(0, 0, rad[i] * 0.75), L, 0.17, "amber_a")
        for y, z, L in ((-3.1, 3.75, 0.7), (-4.62, 3.78, 0.42)):
            drip(h, (sx * 0.56, y, z), L, 0.14 if y > -4 else 0.1, "amber_a")
    drip(j, (0, -4.55, 3.44), 0.7, 0.15, "amber_l")
    h.loft([oval(y, z, w, q, 14) for y, z, w, q in ((-2.3, 4.75, 0.3, 0.3), (-2.7, 4.95, 0.62, 0.42), (-3.2, 5.0, 0.62, 0.34), (-3.6, 4.98, 0.36, 0.2), (-3.72, 4.96, 0.1, 0.06))], "amber_a")
    # The tail and its two young ones
    c, rad = fiddle(tl, [(0, 2.6, 3.75), (0, 3.3, 3.7), (0, 4.15, 4.1), (0, 4.6, 5.0), (0, 4.6, 6.1)], (0, -1, 0), 0.98, 0.42, "amber_fern", rib="amber_fern_l")
    for sx in (1, -1):
        fiddle(b, [(sx * 0.75, 2.2, 4.5), (sx * 1.15, 2.45, 5.0), (sx * 1.35, 2.6, 5.75)], (sx * 0.9, -0.3, 0), 0.42, 0.2, "amber_fern", 1.3, 8, "amber_fern_l")
    # The mat: a slice of the old tree, with a pool of resin on it
    BL.mat(s, "amber_bark", "amber_wood", None)
    p = s.part("Pad")
    for r0, r1 in ((4.85, 5.52), (3.6, 4.2), (2.55, 3.0)):
        band(p, r0, r1, 0.52, "amber_wood_d")
    pool = [(math.cos(TAU * i / 20) * (1.6 + 0.22 * math.sin(2 * TAU * i / 20 + 0.5) + 0.16 * math.sin(3 * TAU * i / 20)), math.sin(TAU * i / 20) * (1.15 + 0.2 * math.sin(3 * TAU * i / 20 + 1))) for i in range(20)]
    for a, q in ((-32, 1.0), (128, 0.85)):
        c = V(math.sin(math.radians(a)) * 3.95, -math.cos(math.radians(a)) * 3.95, 0)
        rot = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, "Z")
        p.loft([[rot @ V(x * q * u, y * q * u, z) for x, y in pool] for u, z in ((1.0, 0.42), (1.0, 0.56), (0.93, 0.66), (0.8, 0.68))], "amber_a")
        gp.loft([[rot @ V(x * q * u, y * q * u, z) for x, y in pool] for u, z in ((0.72, 0.6), (0.7, 0.71), (0.5, 0.74))], "amber_glow")
    # The fence: ferns and stumps, and the old tree broken open
    r = s.part("Ring")
    for i, (a, H, L) in enumerate(((62, 1.1, 0.8), (124, 1.7, 1.1), (236, 1.9, 1.2), (298, 1.2, 0.9))):
        x, y = arc(6.85, a, a, 1)[0]
        bark(r, (x, y, 0), 0.78, ((0, 1.25), (0.35, 1.0), (H, 0.94)), "amber_bark", i, 12, 0.06, 0, "amber_wood")
        M = Matrix.Translation((x, y, H)) @ Matrix.Rotation(i * 1.3, 4, "Z")
        lump(r, M, 0.86, L * 0.9, "amber_a")
        lump(r, Matrix.Translation(arc_v(6.85, a + 5.5, H - 0.05)) @ Matrix.Rotation(2.0 + i, 4, "Z"), 0.42, L * 0.62, "amber_l")
        lump(gp, Matrix.Translation(arc_v(6.95 - 0.5, a, H + 0.3)) @ Matrix.Diagonal((1, 1, 1, 1)), 0.4, L * 0.6, "amber_glow")
        d = V(-x, -y, 0).normalized()                                  # it ran down the side towards the bull
        drip(r, V(x, y, H + 0.05) + d * 0.66, H * 0.75, 0.2, "amber_a")
        drip(r, V(x, y, H + 0.05) + V(-d.y, d.x, 0) * 0.62 + d * 0.3, H * 0.5, 0.16, "amber_l")
    for i, (a, H) in enumerate(((93, 3.5), (150, 5.2), (210, 5.2), (267, 3.5))):
        x, y = arc(6.5, a, a, 1)[0]
        t = math.atan2(y, x) + math.pi / 2
        for m, (e, q, da) in enumerate(((1, 1.0, 0.15), (-1, 0.86, -0.1), (1, 0.62, -0.75), (-1, 0.66, 0.85), (0, 0.8, 0.0))):       # a crown of leaves, the lowest ones inwards
            if m == 4 and H < 5:
                continue
            yaw = t if e > 0 else t + math.pi if e < 0 else t - math.pi / 2
            frond(r, (x, y, 0), yaw + da, H * q, H * (0.44 if m < 2 else 0.32 if m < 4 else 0.18), H * 0.165, ("amber_fern", "amber_fern", "amber_fern_l", "amber_fern_l", "amber_fern_l")[m])
    x, y = arc(6.55, 180, 180, 1)[0]
    rows = []                                                         # a leaning trunk with deep folds in its bark, broken off at a slant
    for z, q, dx in ((0, 1.3, 0), (0.5, 1.1, 0), (1.5, 0.95, 0.06), (2.8, 0.9, 0.16), (4.0, 0.96, 0.2), (4.7, 1.04, 0.2)):
        rows.append([V(dx + math.cos(a) * q * g * 1.25, y + 0.05 + math.sin(a) * q * g * 0.95, z + (0 if z < 4.5 else 0.5 + 0.55 * math.cos(a - 0.4) + 0.35 * (i % 4 == 0)))
                     for i, a, g in ((i, TAU * i / 16, 1.06 if i % 4 in (0, 1) else 0.9) for i in range(16))])
    top = rows[-1]
    c = sum(top, V(0, 0, 0)) / 16
    rows.append([c + (p - c) * 0.72 for p in top])
    rows.append([c + (p - c) * 0.6 - V(0, 0, 0.7) for p in top])
    r.loft(rows, "amber_bark")
    for e, z, L in ((1, 3.1, 1.0), (-1, 2.3, 0.8)):                      # stumps of two boughs, with resin where they broke
        q = V(e * (1.0 + 0.1), y, z)
        d = V(e, 0.0, 0.75).normalized()
        r.tube([q - d * 0.5, q + d * 0.3, q + d * L], [0.42, 0.34, 0.32], "amber_bark", 8)
        r.lathe([(0.3, 0), (0.36, 0.1), (0.24, 0.3), (0, 0.38)], 9, "amber_a", M=place(q + d * L, d))
        drip(r, q + d * (L + 0.1) + V(e * 0.12, -0.1, -0.1), 0.8, 0.16, "amber_a")
    for x_, z, L, w in ((0.45, 4.6, 2.4, 0.26), (-0.5, 4.3, 1.5, 0.22)):   # and down the back
        drip(r, V(x_, y + 1.0, z), L, w, "amber_a", (0, -0.02, -1))
    for a, L in ((2.6, 1.0), (0.6, 1.0), (3.6, 0.9), (5.8, 0.9)):       # roots
        d = V(math.cos(a), math.sin(a) * 0.3, 0)
        r.tube([V(0, y, 0.95) + d * 0.7, V(0, y, 0.45) + d * 1.2, V(0, y, 0.1) + d * (0.9 + L)], [0.42, 0.34, 0.12], "amber_bark", 8)
    r.loft([oval_z(z, 0, y + dy, w, w * 0.62) for z, dy, w in ((0.5, -0.95, 0.3), (0.8, -0.98, 0.66), (1.6, -0.86, 0.86), (2.6, -0.72, 0.78), (3.6, -0.66, 0.5), (4.5, -0.7, 0.3), (5.0, -0.6, 0.1))], "amber_a")
    gp.loft([oval_z(z, 0, y + dy, w, 0.2) for z, dy, w in ((1.05, -1.38, 0.08), (1.4, -1.33, 0.4), (2.0, -1.24, 0.5), (2.7, -1.08, 0.36), (3.4, -0.88, 0.08))], "amber_glow")


def arc_v(r, a, z):
    x, y = arc(r, a, a, 1)[0]
    return V(x, y, z)


def lump(k, M, r, h, key):
    """A lump of resin: soft and lopsided."""
    rows = []
    for u, q, dx in ((-0.05, 0.86, 0), (0.12, 1.02, 0), (0.42, 0.98, 0.04), (0.72, 0.72, 0.12), (0.92, 0.4, 0.18), (1.0, 0.1, 0.2)):
        rows.append([M @ V((math.cos(TAU * i / 12) * (1 + 0.1 * math.sin(2 * TAU * i / 12)) * q + dx) * r, math.sin(TAU * i / 12) * q * r * 0.92, h * u) for i in range(12)])
    k.loft(rows, key)


def oval_z(z, x, y, a, b, n=14):
    return [(x + math.cos(TAU * i / n) * a, y + math.sin(TAU * i / n) * b, z) for i in range(n)]


def band(k, r0, r1, z, key, n=48):
    """A year ring on the mat: not quite round, as they are."""
    w = lambda a: 1 + 0.022 * math.sin(2 * a + 0.6) + 0.014 * math.sin(3 * a)
    rows = [[(math.cos(a) * r * w(a), math.sin(a) * r * w(a), h) for a in (TAU * i / n for i in range(n))] for r, h in ((r0, 0.4), (r0 + 0.05, z), (r1 - 0.05, z), (r1, 0.4))]
    k.loft(rows, key, caps=False)


# ---------------------------------------------------------------------------
TRI_F = smooth([(-2.6, 3.98, 0.78, 0.82), (-2.3, 3.92, 1.14, 1.12), (-1.95, 3.84, 1.4, 1.3), (-1.5, 3.72, 1.52, 1.4), (-1.05, 3.56, 1.4, 1.24), (-0.8, 3.5, 1.2, 1.1), (-0.68, 3.48, 1.0, 0.96)])
TRI_R = smooth([(1.27, 3.46, 1.18, 1.1), (1.5, 3.52, 1.42, 1.28), (2.0, 3.58, 1.56, 1.4), (2.5, 3.62, 1.36, 1.26), (2.9, 3.68, 0.98, 0.96), (3.1, 3.7, 0.5, 0.5)])
FRILL = [(0, 1.5), (18, 1.75), (36, 2.6), (52, 3.0), (72, 3.05), (95, 2.8), (115, 2.35), (130, 1.7)]     # degrees from the top, reach of the edge


def frill_at(a, t, out=0.0):
    """Point on the frill: a degrees from the top (+ is the +x side), t from the neck (0) to the edge (1), out in front of it."""
    q, e = abs(a), None
    for (a0, r0), (a1, r1) in zip(FRILL, FRILL[1:]):
        if a0 <= q <= a1:
            u = (q - a0) / (a1 - a0)
            e = r0 + (r1 - r0) * u * u * (3 - 2 * u)
    e = e or FRILL[-1][1]
    r = 0.62 + (e - 0.62) * t
    back = 0.55 * (e - 0.62) * t - 0.32 * math.sin(math.pi * min(t, 1.0)) * (0.4 + 0.6 * min(q, 70) / 70)       # leans back, and is hollow in front like a dish
    s_, c_ = math.sin(math.radians(a)), math.cos(math.radians(a))
    return V(s_ * r, -2.72 + back - out, 4.4 + c_ * r)


def flame(k, a, w, t0, t1, key, out, flip=1):
    """A broad painted tongue on the frill, pointed at both ends."""
    rows = []
    for i in range(9):
        u = i / 8
        h = w * math.sin(math.pi * (0.03 + 0.94 * u ** 1.15)) ** 1.05
        t = t0 + (t1 - t0) * u
        rows.append([frill_at(a + h * v, t, o * flip) for v, o in ((-1, out - 0.1), (-0.9, out), (0, out), (0.9, out), (1, out - 0.1))])
    k.loft(rows, key)


def stripe(k, rings, y, w, A, key, lean=0.0, n=12, out=0.045):
    """A broad stripe over the back that runs out into a point on each flank."""
    rows = []
    for i in range(n + 1):
        v = -1 + 2 * i / n
        q = w * (1 - abs(v) ** 2.4) + 0.012
        c = y + lean * abs(v) ** 1.5
        rows.append([on_trunk(c + q * u, v * A, o, rings) for u, o in ((-1, -0.05), (-0.85, out), (0, out), (0.85, out), (1, -0.05))])
    k.loft(rows, key)


def tricera(s):
    """Tier 24. Tricerabull: a bull with the frill, the beak and the horns of a Triceratops, and the weight of one."""
    BL.base_bull(s, dict(metal="tricera_bone", metal2="tricera_beak", hide="tricera_hide", hide2="tricera_cream", stud="tricera_bone", brow="tricera_hide_d", blanket="tricera_weave",
                         saddle="tricera_seat", saddle2="tricera_bone", grip="tricera_beak", tail="tricera_hide", tuft="tricera_hide", gears=False, ears=False, ring=False, own_tail=True))
    b, h, j, tl, gh, gp = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail", "GlowHead", "GlowPad"))
    # Body: heavy shoulders and haunches, striped, with a pale belly
    for rings, st in ((TRI_F, ((-1.98, 0.17, 96), (-1.32, 0.2, 100))), (TRI_R, ((1.62, 0.17, 92), (2.16, 0.2, 96), (2.68, 0.15, 80)))):
        b.loft([oval(*r, n=18) for r in rings], "tricera_hide")
        for y, w, A in st:
            stripe(b, rings, y, w, A, "tricera_rust", 0.12 if y > 0 else -0.08)
        y0, y1 = (-2.38, -0.85) if rings is TRI_F else (1.4, 2.9)
        rows = []
        for i in range(8):
            y = y0 + (y1 - y0) * i / 7
            w = 62 - 22 * abs(2 * i / 7 - 1) ** 2.5
            rows.append([on_trunk(y, 180 + a / 3 * w, 0.05 if abs(a) < 3 else -0.03, rings) for a in range(-3, 4)] + [on_trunk(y, 180 + a, -0.1, rings) for a in (30, -30)])
        b.loft(rows, "tricera_cream")
    for sx in (1, -1):
        for y in (1.68, -1.45):                                        # legs like pillars, with three broad nails
            w = 1.08 if y > 0 else 1.0
            M = Matrix.Translation((sx * 1.02, y, 1.74))
            b.lathe([(0.6 * w, 0), (0.7 * w, 0.14), (0.62 * w, 0.42), (0.6 * w, 0.8), (0.72 * w, 1.5), (0.5 * w, 1.95)], 14, "tricera_hide", M=M)
            for a in (-52, 0, 52):
                d = Matrix.Rotation(math.radians(a + sx * 22), 4, "Z") @ V(0, -1, 0)
                b.loft([[M @ (d * q + V(d.y, -d.x, 0) * -x + V(0, 0, z)) for x, z in ((-u, -0.02), (u, -0.02), (u * 0.8, v), (0, v * 1.25), (-u * 0.8, v))] for q, u, v in ((0.5 * w, 0.2, 0.3), (0.74 * w, 0.2, 0.28), (0.86 * w, 0.13, 0.12))], "tricera_bone")
    # Tail: as thick as the rump where it starts
    c = curve([(0, 2.35, 3.72), (0, 3.1, 3.74), (0, 3.9, 3.5), (0, 4.75, 3.25), (0, 5.55, 3.32), (0, 6.2, 3.75)], 4)
    n = len(c) - 1
    rad = [1.02 * (1 - i / n) ** 0.82 + 0.05 for i in range(n + 1)]
    tl.tube(c, rad, "tricera_hide", 14)
    for i in (5, 9, 13):
        w = c[i + 1] - c[i]
        tl.tube([c[i], c[i] + w * 0.12, c[i + 1], c[i + 2] - w * 0.12, c[i + 2]], [rad[i] - 0.03, rad[i] + 0.045, rad[i + 1] + 0.045, rad[i + 2] + 0.045, rad[i + 2] - 0.03], "tricera_rust", 14)
    # The frill
    loops = []
    for i in range(29):
        a = -130 + 260 * i / 28
        front = [frill_at(a, t) for t in (0.0, 0.25, 0.5, 0.75, 0.94)]
        back = [frill_at(a, t, -d) for t, d in ((1.0, 0.1), (0.94, 0.22), (0.75, 0.26), (0.5, 0.3), (0.2, 0.36))]
        loops.append(front + back)
    h.loft(loops, "tricera_hide_d")
    h.tube([frill_at(-130 + 260 * i / 28, 0.97, -0.1) for i in range(29)], 0.17, "tricera_cream", 8)
    for sx in (1, -1):
        for a, w, t0, t1 in ((36, 7.5, 0.3, 0.9), (64, 10, 0.24, 0.93), (95, 10, 0.24, 0.92)):
            flame(h, sx * a, w * 1.5, t0 - 0.08, t1, "tricera_rust", 0.045)
            flame(gh, sx * a, w * 0.85, t0 + 0.05, t1 - 0.1, "tricera_glow", 0.085)
            flame(h, sx * a, w * 1.3, 0.3, 0.9, "tricera_rust", 0.33, -1)
        for a, q in ((20, 0.8), (44, 1.0), (69, 1.1), (94, 1.0), (118, 0.85)):      # broad blunt points round the edge
            p, o = frill_at(sx * a, 0.96, -0.1), frill_at(sx * a, 0.5, -0.1)
            d = (p - o).normalized()
            t = (frill_at(sx * a + 4, 0.96) - frill_at(sx * a - 4, 0.96)).normalized()
            h.lathe([(0.4 * q, -0.1), (0.38 * q, 0.1), (0.25 * q, 0.36), (0.1 * q, 0.52), (0, 0.55)], 10, "tricera_bone", M=place(p, d, d.cross(t)) @ Matrix.Diagonal((1, 0.5, q, 1)))
        # Brow horns, long and forward; the cheek horn; the collar of hide they grow from
        c = curve([(sx * x, y, z) for x, y, z in ((0.55, -3.1, 4.95), (0.95, -3.55, 5.42), (1.5, -4.2, 5.78), (1.95, -4.95, 6.2), (2.15, -5.5, 6.85))], 5)
        n = len(c) - 1
        h.tube(c, [0.4 * (1 - (i / n) ** 1.6 * 0.92) for i in range(n + 1)], "tricera_bone", 12)
        h.lathe([(0.42, -0.35), (0.56, -0.05), (0.52, 0.12), (0.36, 0.22)], 12, "tricera_hide_d", M=place(c[4], c[6] - c[2]))
        h.lathe([(0.34, -0.25), (0.3, 0.05), (0.14, 0.42), (0, 0.6)], 9, "tricera_bone", M=place((sx * 0.84, -3.35, 3.95), (sx * 0.85, -0.1, -0.5)))
    h.loft([oval(y, z, w, q, 14) for y, z, w, q in ((-4.34, 4.6, 0.16, 0.1), (-4.22, 4.72, 0.34, 0.26), (-3.9, 4.88, 0.46, 0.32), (-3.4, 4.96, 0.5, 0.3), (-3.0, 4.94, 0.4, 0.2))], "tricera_hide_d")
    # Nose horn, and a beak below the nostrils that joins it along the bridge
    c = curve([(0, -4.35, 4.3), (0, -4.6, 4.66), (0, -4.98, 5.02)], 4)
    h.tube(c, [0.32, 0.31, 0.29, 0.26, 0.22, 0.17, 0.12, 0.07, 0.02], "tricera_bone", 10)
    h.loft([oval(y, z, w, q, 14, 2.3) for y, z, w, q in ((-4.3, 3.74, 0.56, 0.12), (-4.7, 3.72, 0.58, 0.16), (-5.02, 3.7, 0.5, 0.2), (-5.28, 3.64, 0.35, 0.25), (-5.46, 3.5, 0.2, 0.27), (-5.55, 3.3, 0.09, 0.2), (-5.55, 3.14, 0.02, 0.06))], "tricera_beak")
    h.tube(curve([(0, -5.24, 3.74), (0, -5.06, 4.02), (0, -4.94, 4.28), (0, -4.62, 4.46)], 3), [0.12, 0.12, 0.11, 0.1, 0.1, 0.1, 0.11, 0.13, 0.15, 0.18], "tricera_beak", 8)
    j.loft([oval(y, z, w, q, 12, 2.3) for y, z, w, q in ((-4.2, 3.44, 0.54, 0.14), (-4.75, 3.42, 0.5, 0.17), (-5.02, 3.4, 0.36, 0.15), (-5.2, 3.44, 0.12, 0.06))], "tricera_beak")
    # The mat: dried mud with three great footprints
    BL.mat(s, "tricera_stone", "tricera_mud", None)
    p = s.part("Pad")
    for a, turn, q in ((-36, 20, 1.0), (86, 12, 0.92), (196, 25, 1.0)):
        M = Matrix.Translation(arc_v(3.9, a, 0)) @ Matrix.Rotation(math.radians(a + turn), 4, "Z") @ Matrix.Diagonal((q, q, 1, 1))
        for grow, z, key in ((0.17, 0.52, "tricera_mud_l"), (0.0, 0.56, "tricera_mud_d")):
            for d, L, w, at in ((0, 1.95, 0.72, (0, -0.35)), (-46, 1.55, 0.62, (0.05, -0.3)), (46, 1.55, 0.62, (-0.05, -0.3)), (180, 1.15, 0.95, (0, -0.35))):
                dd = (-math.sin(math.radians(d)), -math.cos(math.radians(d)))
                o = lens((at[0] - dd[0] * grow, at[1] - dd[1] * grow), dd, L + 2 * grow, w + 2 * grow, 14, -0.12)
                m = V(sum(x for x, _ in o) / 14, sum(y for _, y in o) / 14, 0)
                p.loft([[M @ V(x, y, zz) for x, y in o] for zz in (0.42, z - 0.03 + 0.004 * (d % 7))] + [[M @ (m + (V(x, y, 0) - m) * 0.86 + V(0, 0, z + 0.004 * (d % 7))) for x, y in o]], key)
    # The fence: the wall the miners broke, with the jungle behind it
    r = s.part("Ring")
    rng = s.rng

    def block(M, size, key):
        r.box(size, (0, 0, 0), key, 0.14, M=M @ Matrix.Rotation(rng.uniform(-0.06, 0.06), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "X"))
    A, B = "tricera_stone", "tricera_stone_d"
    G = standing(180, 6.6)                                             # the gateway at the back: x to the side, y up
    for sx in (1, -1):
        for i, (x, w, k) in enumerate(((2.55, 1.6, A), (2.5, 1.4, B), (2.6, 1.55, A), (2.45, 1.35, A))):
            block(G @ Matrix.Translation((sx * x, 0.5 + i * 0.98, 0)), (w, 0.96, 1.15), k)
    for i, t in enumerate((160, 125, 90, 55, 20)):
        x, y = math.cos(math.radians(t)) * 2.25, 3.95 + math.sin(math.radians(t)) * 1.42
        block(G @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(t - 90), 4, "Z"), ((1.12, 1.3, 1.36, 1.3, 1.12)[i], 0.92, 1.1), (A, B, A, A, B)[i])
    for a, n_ in ((63, 1), (78, 2), (108, 2), (123, 3), (138, 4), (222, 4), (237, 3), (252, 2), (298, 1)):    # what is left of the wall at the sides
        for i in range(n_):
            block(standing(a + (4 if i % 2 else 0) * (1 if a > 180 else -1), 6.75) @ Matrix.Translation((0, 0.48 + 0.93 * i, 0)), (1.72 - 0.1 * i, 0.94, 1.0), B if (i + int(a)) % 3 == 0 else A)
    leaves = [(180, 6.9, 4.4, 0.5, 90, "tricera_leaf", 0.5), (174, 6.8, 3.4, 1.0, 60, "tricera_leaf_l", 0.5), (186, 6.8, 3.6, 1.0, 120, "tricera_leaf", 0.5), (180, 7.2, 2.5, 0.7, 88, "tricera_leaf_l", 1)]
    for a, H, q in ((115, 4.6, 1.9), (245, 4.6, 1.9), (147, 5.2, 1.6), (213, 5.2, 1.6), (92, 3.4, 1.3), (268, 3.0, 1.0)):
        leaves += [(a, 7.05, H, q, 20, "tricera_leaf", 0.5), (a, 7.05, H * 0.85, q, 160, "tricera_leaf_l", 0.5)] + ([(a, 6.3, H * 0.55, q * 0.6, 95, "tricera_leaf", 1)] if a != 268 else [])
    for a, R_, H, q, yaw, key, deep in leaves:                            # yaw: 0 along the fence, 90 to the bull
        x, y = arc(R_, a, a, 1)[0]
        u, d = V(-x, -y, 0).normalized(), V(y, -x, 0).normalized()
        d = d * math.cos(math.radians(yaw)) + u * math.sin(math.radians(yaw))
        frond(r, (x, y, 0), math.atan2(d.y, d.x), H, q, H * (0.17 if deep < 1 else 0.3), key, 6 if deep < 1 else 3, deep)
    for x, L, lean in ((-0.75, 1.9, -0.25), (0.75, 1.4, 0.3)):             # glowing stone in the gateway
        spear(gp, G @ Matrix.Translation((x, 0, 0.5)) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Rotation(lean, 4, "Y"), 0.36, L, ("tricera_glow",) * 4)
    # A nest with two eggs
    N = Matrix.Translation(arc_v(6.7, 281, 0))
    r.lathe([(1.15, 0), (1.3, 0.3), (1.15, 0.62), (0.85, 0.66), (0.7, 0.4), (0, 0.32)], 14, "tricera_twig", M=N)
    for i in range(5):
        a = TAU * i / 5
        r.tube([N @ V(math.cos(a + u) * q, math.sin(a + u) * q, z) for u, q, z in ((-0.62, 1.24, 0.22), (0, 1.26, 0.5), (0.62, 1.12, 0.74))], [0.1, 0.15, 0.08], "tricera_twig", 6)
    for x, y, q, lean in ((-0.36, 0.1, 1.0, -0.2), (0.42, -0.12, 0.86, 0.24)):
        E = N @ Matrix.Translation((x, y, 0.3)) @ Matrix.Rotation(lean, 4, "Y")
        prof = [(0, 0), (0.32, 0.08), (0.5, 0.36), (0.52, 0.62), (0.44, 0.95), (0.26, 1.22), (0, 1.34)]
        for u0, u1, key in ((0, 3, "tricera_cream"), (3, 4, "tricera_rust"), (4, 6, "tricera_cream")):
            r.lathe([(rr * q, z * q) for rr, z in prof[u0:u1 + 1]], 14, key, M=E, caps=False)


LOOKS = {"Ruby": ruby, "Amber": amber, "Tricera": tricera}
