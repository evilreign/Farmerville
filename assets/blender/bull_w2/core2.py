"""Lava Fields and the Golden City of Agartha: Core Crusher, Golden Griffin, The Inner Sun."""
import math

from mathutils import Matrix, Vector

from bull_w2 import BL

V, TAU, sol = BL.V, math.tau, BL.sol
curve, on_trunk, shell, arc, TRUNK, SKULL = BL.curve, BL.on_trunk, BL.shell, BL.arc, BL.TRUNK, BL.SKULL

PAINTS = {
    "core_crust": sol((36, 32, 40), (74, 66, 76), 0.8), "core_iron": sol((66, 58, 68), (112, 100, 108), 0.7), "core_deep": sol((24, 20, 27), (46, 38, 48), 0.6),
    "core_saddle": sol((124, 26, 24), (178, 52, 38), 0.5), "core_mantle": sol((236, 74, 14), (255, 128, 34), 0.9),
    "core_glow": sol((255, 220, 120), (255, 240, 180), 0.4), "core_glow2": sol((255, 84, 20), (255, 120, 40), 0.4),
    "griffin_gold": sol((206, 140, 38), (248, 196, 84), 0.7), "griffin_deep": sol((158, 92, 28), (206, 136, 48), 0.7), "griffin_pale": sol((236, 200, 122), (255, 234, 172), 0.6),
    "griffin_ivory": sol((226, 212, 180), (248, 238, 214), 0.5), "griffin_mane": sol((126, 66, 28), (178, 104, 46), 0.8), "griffin_beak": sol((226, 128, 28), (255, 180, 62), 0.6),
    "griffin_teal": sol((18, 122, 134), (44, 170, 176), 0.5), "griffin_claw": sol((54, 44, 48), (92, 78, 80), 0.6),
    "griffin_glow": sol((255, 206, 90), (255, 226, 140), 0.3), "griffin_glow2": sol((60, 236, 226), (120, 255, 246), 0.3),
    "sun_jade": sol((204, 224, 212), (238, 248, 240), 0.5), "sun_ivory": sol((226, 212, 182), (250, 242, 220), 0.5), "sun_gold": sol((222, 158, 44), (255, 218, 110), 0.6),
    "sun_deep": sol((200, 128, 34), (240, 178, 68), 0.6), "sun_teal": sol((16, 118, 130), (42, 166, 172), 0.5), "sun_stone": sol((214, 192, 154), (238, 222, 190), 0.9),
    "sun_glow": sol((255, 204, 84), (255, 226, 140), 0.3), "sun_glow2": sol((60, 236, 226), (120, 255, 246), 0.3),
}
GLOWS = ("core_glow", "core_glow2", "griffin_glow", "griffin_glow2", "sun_glow", "sun_glow2")
SHINE = {"Core": ((255, 214, 104), (255, 84, 22)), "Griffin": ((255, 200, 84), (56, 226, 216)), "Sun": ((255, 204, 82), (56, 226, 216))}


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def aim(at, d):
    return Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()


def stand(a, r, z=0.0):
    """A place on the fence: x along it, y outward, z up; its front (-y) looks at the bull. a is measured from the front."""
    return Matrix.Translation((math.sin(math.radians(a)) * r, -math.cos(math.radians(a)) * r, z)) @ Matrix.Rotation(math.radians(a + 180), 4, "Z")


def leaf(k, pts, n, w, t, key, tip=None, cut=0.72, wide=(0.42, 0.78, 0.96, 1.0, 0.92, 0.68, 0.06)):
    """A feather, ray or petal: a flat blade with a soft ridge on both faces, along pts. n: where its face looks. tip: another paint from cut on."""
    c = curve(pts, 4)
    n, m, rows = Vector(n), len(wide) - 1, []
    for i, q in enumerate(wide):
        f = i / m * (len(c) - 1)
        j = min(int(f), len(c) - 2)
        p, d = c[j].lerp(c[j + 1], f - j), (c[j + 1] - c[j]).normalized()
        side = d.cross(n).normalized()
        up, e = side.cross(d), min(1.0, 0.35 + q)
        rows.append([p + side * w * q, p + up * t * e, p - side * w * q, p - up * t * e])
    if tip:
        m = max(1, min(m - 1, round(cut * m)))
        k.loft(rows[:m + 1], key)
        k.loft(rows[m:], tip)
    else:
        k.loft(rows, key)


def slab(k, f, line, key, hs=(0.0, 0.16, 0.22), inset=0.86):
    """A thick plate with a soft edge on a curved surface. f(u, v, out) is the surface, line the outline in u, v (star-shaped)."""
    cu, cv = sum(p[0] for p in line) / len(line), sum(p[1] for p in line) / len(line)
    loop = lambda q, out: [f(cu + (u - cu) * q, cv + (v - cv) * q, out) for u, v in line]
    k.loft([loop(1, hs[0]), loop(1, hs[1]), loop(inset, hs[2]), loop(0.45, hs[2] * 1.06), loop(0.03, hs[2] * 1.08)], key)


def wheel(k, r0, r1, t, a0, a1, key, M, steps=0, ch=0.07):
    """A heavy piece of a ring, chamfered, turning about the z of M. A full turn has no ends."""
    full = a1 - a0 >= 359.9
    n = steps or max(2, int((a1 - a0) / 14))
    sec = [(r0, -t + ch), (r0 + ch, -t), (r1 - ch, -t), (r1, -t + ch), (r1, t - ch), (r1 - ch, t), (r0 + ch, t), (r0, t - ch)]
    if full:
        k.lathe(sec, n, key, M=M, closed=True)
        return
    rows = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        rows.append([M @ V(math.cos(a) * r, math.sin(a) * r, z) for r, z in sec])
    k.loft(rows, key)


def band(k, r0, r1, z, key, n=48, M=None, t=0.1):
    """A flat ring: laid in the mat with its top at z, or on M."""
    k.lathe([(r0, z - t), (r0, z), (r1, z), (r1, z - t)], n, key, M=M, caps=False)


def nostrils(h):
    for x, y, z in BL.NOSTRILS:
        h.lathe([(0.14, -0.06), (0.14, 0.0), (0, 0.01)], 10, "socket", M=Matrix.Translation((x, y + 0.01, z)) @ Matrix.Rotation(math.pi / 2, 4, "X"))


def disc(k, line, z0, z1, key):
    """A flat shape lying on the mat."""
    k.loft([[V(x, y, z0) for x, y in line], [V(x, y, z1) for x, y in line]], key)


def kite(k, a, r0, r1, w, z, keys, mid=0.3, lift=0.05):
    """A mosaic ray on the mat, light on one half and dark on the other."""
    M = Matrix.Rotation(a, 4, "Z")
    for e, key in zip((1, -1), keys):
        low = [M @ V(r0, 0, z - 0.1), M @ V(r0 + (r1 - r0) * mid, e * w, z - 0.1), M @ V(r1, 0, z - 0.1)]
        k.loft([low, [M @ V(r0, 0, z + lift), M @ V(r0 + (r1 - r0) * mid, e * w, z), M @ V(r1, 0, z)]], key)


# ---------------------------------------------------------------------------
# 34. Core Crusher
# ---------------------------------------------------------------------------
def continents(k, rim, c, r, dirs, rng, gap=0.08, thick=0.17):
    """Breaks the crust of a planet (centre c, radii r) into plates round dirs: each is what lies nearer to its own middle than to
    the next one's, less the gap. rim: the hot underside that shows round every plate."""
    dirs = [Vector(d[:3]).normalized() for d in dirs]
    size = [rng.uniform(-0.07, 0.07) for _ in dirs]
    for i, d in enumerate(dirs):
        a = d.orthogonal().normalized()
        b = d.cross(a)
        poly = [(-1.1, -1.1), (1.1, -1.1), (1.1, 1.1), (-1.1, 1.1)]
        for j, e in enumerate(dirs):
            if i == j:
                continue
            m = (d - e).normalized()
            g = lambda p: m.dot(d) + p[0] * m.dot(a) + p[1] * m.dot(b) - gap + size[i] - size[j]    # big lands and small ones
            out = []
            for p, q in zip(poly, poly[1:] + poly[:1]):
                if g(p) > 0:
                    out.append(p)
                if (g(p) > 0) != (g(q) > 0):
                    t = g(p) / (g(p) - g(q))
                    out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            poly = out
        line = []                                                     # a broken coast: every side has a bend, every corner is worn
        for p, q in zip(poly, poly[1:] + poly[:1]):
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            if L < 0.08:
                continue
            nx, ny, j = (q[1] - p[1]) / L, (p[0] - q[0]) / L, rng.uniform(-0.13, 0.03) * min(1, L * 1.6)
            line.append((p[0] + (q[0] - p[0]) * 0.13, p[1] + (q[1] - p[1]) * 0.13))
            for t, e in (((0.34, j), (0.62, -0.25 * j)) if L > 0.6 else ((0.5, j),) if L > 0.35 else ()):
                line.append((p[0] + (q[0] - p[0]) * t + nx * e, p[1] + (q[1] - p[1]) * t + ny * e))
            line.append((p[0] + (q[0] - p[0]) * 0.87, p[1] + (q[1] - p[1]) * 0.87))
        h = thick * rng.uniform(0.85, 1.25)

        def f(u, v, out):
            q = (d + a * u + b * v).normalized() * (1 + out)
            return V(c[0] + q.x * r[0], c[1] + q.y * r[1], c[2] + q.z * r[2])
        slab(k, f, line, "core_crust" if i % 3 else "core_iron", (h * 0.35, h * 0.8, h), 0.88)
        cu, cv = sum(p[0] for p in line) / len(line), sum(p[1] for p in line) / len(line)
        big = [(cu + (u - cu) * 1.05, cv + (v - cv) * 1.05) for u, v in line]
        rim.loft([[f(u, v, o) for u, v in big] for o in (-0.02, h * 0.5)], "core_glow2")


def planet(k, c, r, key):
    k.loft([[V(c[0] + math.cos(TAU * j / 16) * math.sin(math.pi * t / 8) * r[0], c[1] - math.cos(math.pi * t / 8) * r[1], c[2] + math.sin(TAU * j / 16) * math.sin(math.pi * t / 8) * r[2])
             for j in range(16)] for t in [0.15] + list(range(1, 8)) + [7.85]], key)


def core(s):
    """Tier 34. Core Crusher: the inside of the planet. Two blazing globes for shoulders and haunches under a broken crust, and heavy rings that turn."""
    BL.base_bull(s, dict(metal="core_iron", metal2="core_deep", hide="core_crust", hide2="core_iron", stud="core_iron", brow="core_crust", blanket="core_iron",
                         saddle="core_saddle", saddle2="core_deep", grip="core_iron", gears=False, ears=False, own_tail=True, ring=False))
    b, h, tl, o, ha = (s.part(n) for n in ("Body", "Head", "Tail", "Orbit", "Halo"))
    gb, gh, gp, gt, go, gha = (s.part("Glow" + n) for n in ("Body", "Head", "Pad", "Tail", "Orbit", "Halo"))
    hb, hh, hp, hha = (s.part("Glow2" + n) for n in ("Body", "Head", "Pad", "Halo"))

    front, back = ((0, -1.55, 3.68), (1.72, 1.02, 1.55)), ((0, 2.08, 3.56), (1.56, 0.92, 1.36))
    for c, r in (front, back):
        planet(gb, c, r, "core_glow")
    both = lambda rows: [(x * e, y, z) for x, y, z in rows for e in ((1, -1) if x else (1,))]
    continents(b, hb, *front, both([(0, 0.1, 1), (0.8, -0.5, 0.75), (1, 0.35, 0.35), (0.9, -0.45, -0.25), (0.8, 0.5, -0.65), (0.25, -0.4, -1.1)]), s.rng)
    continents(b, hb, *back, both([(0, -0.15, 1), (0.75, 0.45, 0.7), (1, -0.3, 0.2), (0.75, 0.75, -0.25), (0.75, -0.2, -0.8), (0, 1, 0.25)]), s.rng)
    M = aim((0, -2.46, 2.8), (0, -0.85, -0.36))                       # the white-hot heart in its heavy ring
    wheel(b, 0.5, 0.86, 0.24, 0, 360, "core_iron", M, 20, 0.1)
    gb.lathe([(0.52, 0.0), (0.5, 0.2), (0.36, 0.38), (0, 0.46)], 16, "core_glow", M=M)
    for sx in (1, -1):                                                # armour on the legs, held off a hot knee
        for y in (1.62, -1.45):
            w = 0.66 if y > 0 else 0.62
            L = Matrix.Translation((sx * 0.86, y, 3.1)) @ Matrix.Rotation(sx * -0.16, 4, "Y")
            hb.lathe([(w * 1.0, -0.55), (w * 1.04, -0.36), (w * 1.0, -0.2)], 14, "core_glow2", M=L)
            b.lathe([(w * 0.86, -1.12), (w * 1.16, -1.06), (w * 1.2, -0.7), (w * 1.08, -0.54), (w * 0.8, -0.54)], 14, "core_crust", M=L)

    # Head: the same crust over a hot skull
    shell(gh, SKULL, -4.28, -2.35, "core_glow", 0.03, 6, 2.7)
    f = lambda y, a, out: on_trunk(y, a, out, SKULL, 2.7)
    for sx in (1, -1):
        for line in ([(-2.4, 6), (-2.65, 6), (-2.9, 6), (-3.12, 14), (-3.1, 32), (-2.85, 50), (-2.4, 48), (-2.4, 34), (-2.4, 20)],                                    # crown
                     [(-2.4, 60), (-2.9, 60), (-3.12, 72), (-3.18, 96), (-3.3, 116), (-3.1, 128), (-2.4, 126), (-2.4, 104), (-2.4, 82)],                    # cheek
                     [(-3.44, 108), (-3.6, 98), (-4.0, 90), (-4.24, 88), (-4.24, 122), (-3.5, 126)]):                              # lip
            slab(h, f, [(y, sx * a) for y, a in line], "core_crust", (0.02, 0.12, 0.17), 0.88)
    slab(h, f, [(-4.02, -44), (-4.24, -48), (-4.26, -24), (-4.26, 0), (-4.26, 24), (-4.24, 48), (-4.02, 44), (-3.94, 22), (-3.9, 0), (-3.94, -22)], "core_iron", (0.02, 0.11, 0.14), 0.84)
    hs = [(0.5, -2.9, 5.0), (1.3, -2.8, 5.02), (2.25, -2.6, 5.4), (2.85, -2.25, 6.25), (2.8, -1.95, 7.25), (2.3, -1.8, 8.0)]
    for sx in (1, -1):                                                # horns fresh from the forge: black, then red, then white
        c = curve([(x * sx, y, z) for x, y, z in hs], 4)
        rad = [0.36 * (1 - (i / 20) ** 1.7) + 0.012 for i in range(21)]
        h.tube(c[:6], [r * 1.22 for r in rad[:6]], "core_crust", 10)
        h.tube(c[5:7], [rad[5] * 1.42, rad[6] * 1.34], "core_iron", 10)
        hh.tube(c[6:12], rad[6:12], "core_glow2", 10)
        h.tube(c[9:11], [rad[9] * 1.26, rad[10] * 1.24], "core_iron", 10)
        gh.tube(c[11:], [r * 1.03 for r in rad[11:]], "core_glow", 10)

    # A short tail of plates, close to the rump, clear of the turning rings
    c = curve([(0, 2.6, 4.0), (0, 3.0, 3.7), (0, 3.06, 3.1), (0, 2.98, 2.5)], 3)
    gt.tube(c, 0.13, "core_glow", 8)
    for i in (2, 4, 6):
        tl.lathe([(0.16, -0.17), (0.25, -0.12), (0.2, 0.17)], 9, "core_crust", M=aim(c[i], c[i + 1] - c[i - 1]))
    tl.lathe([(0.12, -0.1), (0.32, 0.12), (0.26, 0.42), (0, 0.8)], 6, "core_crust", M=aim(c[-1], (0, -0.1, -1)))

    # Halo: three rings of the machine that turns the planet
    H = Matrix.Translation((0, 3.42, 6.6)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    for r0, r1, t, n, off, key in ((3.4, 4.08, 0.2, 4, 0, "core_crust"), (2.5, 3.02, 0.17, 3, 20, "core_iron"), (1.8, 2.18, 0.14, 2, 60, "core_crust")):
        step = 360 / n
        for i in range(n):
            a = off + i * step
            wheel(ha, r0, r1, t, a + 9, a + step - 9, key, H)
        hha.lathe([(r0 + 0.1, -t * 0.55), (r1 - 0.12, -t * 0.55), (r1 - 0.12, t * 0.55), (r0 + 0.1, t * 0.55)], 40, "core_glow2", M=H, closed=True)
        for e in (1, -1):                                             # a white-hot line let into both faces
            gha.lathe([((r0 + r1) / 2 - 0.06, e * t * 0.9), ((r0 + r1) / 2, e * (t + 0.035)), ((r0 + r1) / 2 + 0.06, e * t * 0.9)], 40, "core_glow", M=H, caps=False)
    for i in range(6):                                                # spokes
        Q = H @ Matrix.Rotation(TAU * i / 6 + 0.5, 4, "Z")
        ha.beam(Q @ V(2.1, 0, 0), Q @ V(2.58, 0, 0), 0.3, 0.16, Q.to_3x3() @ V(0, 0, 1), "core_deep", 0.03)
        ha.beam(Q @ V(2.94, 0, 0), Q @ V(3.48, 0, 0), 0.36, 0.18, Q.to_3x3() @ V(0, 0, 1), "core_deep", 0.03)

    # Orbit: one great ring, tilted, under the muzzle and outside everything
    O = Matrix.Translation((0, 0, 2.4)) @ Matrix.Rotation(0.17, 4, "X")
    for i in range(3):
        wheel(o, 5.62, 6.08, 0.15, i * 120 + 14, i * 120 + 106, "core_iron" if i == 1 else "core_crust", O, 8)
    go.lathe([(5.74, -0.08), (5.94, -0.08), (5.94, 0.08), (5.74, 0.08)], 48, "core_glow", M=O, closed=True)

    # The planet cut open: crust, mantle, core
    BL.mat(s, "core_crust", "core_deep", None)
    p = s.part("Pad")
    def coast(r, w, n, turn):                                         # a shore with a few broad bays
        return [(math.cos(TAU * i / n) * q, math.sin(TAU * i / n) * q) for i in range(n)
                for q in [r + w * (0.6 * math.sin(5 * TAU * i / n + turn) + 0.4 * math.sin(8 * TAU * i / n + 2 * turn))]]
    disc(hp, coast(4.85, 0.24, 44, 0.4), 0.3, 0.47, "core_glow2")
    disc(p, coast(4.55, 0.24, 44, 0.4), 0.3, 0.49, "core_mantle")
    disc(gp, coast(3.05, 0.2, 36, 1.7), 0.3, 0.52, "core_glow")
    for i in range(5):                                                # slow currents in the mantle
        a = TAU * i / 5
        c = [(math.cos(a + t * 0.95) * (3.5 + 0.62 * math.sin(math.pi * t)), math.sin(a + t * 0.95) * (3.5 + 0.62 * math.sin(math.pi * t)), 0.47) for t in [j / 9 for j in range(10)]]
        gp.tube(c, [0.02] + [0.05 + 0.08 * math.sin(math.pi * j / 9) for j in range(1, 9)] + [0.02], "core_glow", 5)

    # Fence: one river of lava, carried round in the forks of obsidian prongs and poured out at both ends
    r = s.part("Ring")
    top = lambda a: 1.55 + 3.5 * max(0.0, math.cos(math.radians((a - 180) * 0.78))) ** 1.5
    R = 7.15
    stations = [70, 97, 125, 153, 180, 207, 235, 263, 290]
    for i, a in enumerate(stations):
        M, z = stand(a, R), top(a)
        q = 0.75 + 0.07 * z
        r.tube([M @ V(x, y, zz) for x, y, zz in ((0, 0.1, 0), (0.05, 0.06, z * 0.3), (0, 0, z * 0.68), (0, 0, z - 0.16))], [0.62 * q, 0.44 * q, 0.32 * q, 0.36 * q], "core_crust", 7)
        for e in (1, -1):
            r.tube(curve([M @ V(0, e * 0.05, z - 0.4), M @ V(0, e * 0.44, z - 0.05), M @ V(0, e * 0.56, z + 0.45), M @ V(0, e * 0.38, z + 1.12)], 3),
                   [t * q for t in (0.3, 0.29, 0.27, 0.25, 0.23, 0.2, 0.16, 0.12, 0.07, 0.015)], "core_iron" if i % 2 else "core_crust", 6)
        for e in (1, -1):                                             # a stub of the same rock at the foot
            r.lathe([(0.42 * q, 0), (0.3 * q, 0.4 * q), (0, (1.0 + 0.3 * e) * q)], 6, "core_iron", M=M @ Matrix.Translation((e * 0.62 * q, 0.1, 0)) @ Matrix.Rotation(e * 0.3, 4, "Y"))
    path = []
    for i in range(57):
        a = 66 + 228 * i / 56
        u = min(abs(a - t) for t in stations)
        path.append((a, top(a) + 0.1 - 0.2 * min(1, u / 13) ** 1.3))
    ends = lambda M, z: [M @ V(0, 0, t) for t in (0.1, z * 0.35, z * 0.75)]
    c = ends(stand(62.5, R), path[0][1]) + [stand(a, R) @ V(0, 0, z) for a, z in path] + ends(stand(297.5, R), path[-1][1])[::-1]
    for k, key, lift, w, t in ((hp, "core_glow2", 0.0, 0.3, 0.17), (gp, "core_glow", 0.14, 0.13, 0.08)):
        rows = []
        for i, q in enumerate(c):
            d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized()
            out = V(q.x, q.y, 0).normalized()
            up = d.cross(out).normalized()                             # up on the level, and away from the prongs where it falls
            fat = 1 + 0.16 * math.sin(i * 0.9)
            rows.append([q + up * lift + out * math.cos(TAU * j / 6) * w * fat + up * math.sin(TAU * j / 6) * t for j in range(6)])
        k.loft(rows, key)
    for a in (62.5, 297.5):                                           # and the pools it falls into
        M = stand(a, R)
        r.lathe([(0.8, 0), (0.86, 0.22), (0.68, 0.34), (0.6, 0.2), (0, 0.2)], 12, "core_iron", M=M)
        hp.lathe([(0.62, 0.2), (0.6, 0.29), (0, 0.3)], 12, "core_glow2", M=M)


# ---------------------------------------------------------------------------
# 35. Golden Griffin
# ---------------------------------------------------------------------------
def along(c, t):
    f = max(0.0, min(1.0, t)) * (len(c) - 1)
    j = min(int(f), len(c) - 2)
    return c[j].lerp(c[j + 1], f - j)


def wing(k, glow, sx, arm, tips, n, w, keys, face=(0, -1, 0), hand=0.42, rows=((0.56, 0.12), (0.3, 0.2)), bone=(0.3, 0.12), gkey=None, bend=0.14):
    """A bird's wing in the true order: the arm bone, long flight feathers from the hand (primaries) and forearm (secondaries), and rows
    of coverts over their roots on both faces. arm: from the shoulder to the hand; tips: the outline from the first long feather to the
    body. keys: flight, tip, coverts..., arm. Points are for the +x side."""
    X = lambda p: V(sx * p[0], p[1], p[2])
    arm_c, tip_c, face = curve([X(p) for p in arm], 6), curve([X(p) for p in tips], 6), X(face)
    root = lambda t: along(arm_c, 1 - t * 0.93 if t > 0.02 else 1)
    edge = lambda t: V(0, 0, 0) + (along(tip_c, t) - along(tip_c, 0.5))
    for i in range(n):
        t = i / (n - 1)
        a, e = root(t ** 1.15), along(tip_c, t)
        d = e - a
        side = d.cross(face).normalized()
        q = (face + side * 0.16).normalized()                          # every feather lies a little over the next
        prim = t < hand
        mid = a.lerp(e, 0.5) - side * d.length * bend * (-1 if side.dot(along(tip_c, 0) - along(tip_c, 1)) < 0 else 1) * -0.5
        leaf(k, [a, mid, e], q, w * (0.86 if prim else 1.0) * (0.75 + 0.25 * min(1, d.length / 2.5)), 0.055, keys[0], keys[1], 0.7,
             (0.4, 0.8, 1.0, 1.0, 0.86, 0.6, 0.05) if prim else (0.4, 0.8, 1.0, 1.04, 1.0, 0.8, 0.1))
        if glow is not None and prim:                                  # the shaft of a primary shines
            for o in (1, -1):
                c = [p + face * o * 0.062 for p in curve([a.lerp(mid, 0.9), mid.lerp(e, 0.35), a.lerp(e, 0.8)], 2)]
                glow.tube(c, [0.02, 0.045, 0.045, 0.035, 0.012], gkey, 3)
    for r, (reach, off) in enumerate(rows):
        m = max(4, n - 5 - r * 4)
        for i in range(m):
            t = (i + 0.3) / (m - 0.4)
            a, e = root(t), along(tip_c, t)
            e = a.lerp(e, reach) if (e - a).length * reach < 1.9 else a + (e - a).normalized() * 1.9
            side = (e - a).cross(face).normalized()
            for o in (1, -1):
                leaf(k, [a + face * o * off * 0.8, a.lerp(e, 0.5) + face * o * (off + 0.04), e + face * o * off * 0.55], (face + side * 0.14 * o).normalized(),
                     w * (1.35 + 0.1 * r), 0.06, keys[2 + r], None, 0.7, (0.7, 1.0, 0.95, 0.6, 0.06))
    m = len(arm_c)
    k.tube(arm_c, [bone[0] + (bone[1] - bone[0]) * (i / (m - 1)) ** 0.8 for i in range(m)], keys[-1], 9)
    BL.dot(k, arm_c[-1], bone[1] * 1.05, keys[-1], 9)


def ruff(k, rings, y, a0, a1, n, L, w, key, tip=None, lift=0.3, p=2.5, out=0.02, tilt=0.0):
    """A row of broad feathers or locks lying back over the body from y, tips a little off it."""
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        q, up = on_trunk(y, a, out, rings, p), on_trunk(y, a, 1.0, rings, p) - on_trunk(y, a, 0.0, rings, p)
        e = on_trunk(y + L * 0.8, a + tilt * math.copysign(1, a), out, rings, p) if y + L * 0.8 < 2.5 else q + V(0, L, 0)
        e = V(e.x, y + L, e.z) + up * lift
        leaf(k, [q - up * 0.08, q.lerp(e, 0.45) + up * lift * 0.45, e], up, w, 0.1, key, tip, 0.6, (0.75, 1.0, 0.95, 0.65, 0.06))


def column(k, M, H, r, stone, gold, teal):
    k.lathe([(r * 1.7, 0), (r * 1.7, 0.24), (r * 1.4, 0.32)], 8, stone, M=M)
    k.lathe([(r * 1.3, 0.3), (r * 1.4, 0.4), (r * 1.2, 0.5)], 10, gold, M=M)
    k.lathe([(r * 1.1, 0.46), (r * 0.9, H - 0.55)], 10, stone, M=M, caps=False)
    k.lathe([(r * 0.98, H - 0.72), (r * 0.98, H - 0.52)], 10, teal, M=M)
    k.lathe([(r * 0.9, H - 0.54), (r * 1.0, H - 0.4), (r * 1.6, H - 0.16)], 10, gold, M=M)
    k.box((r * 3.2, r * 3.2, 0.18), (0, 0, H - 0.09), stone, 0.0, M=M)


def griffin(s):
    """Tier 35. Golden Griffin: an eagle before and a lion behind, with wings that fill the sky and turquoise enamel."""
    BL.base_bull(s, dict(metal="griffin_deep", metal2="griffin_teal", hide="griffin_gold", hide2="griffin_beak", stud="griffin_pale", brow="griffin_deep", blanket="griffin_teal",
                         saddle="griffin_ivory", saddle2="griffin_gold", grip="griffin_gold", gears=False, ears=False, own_tail=True, ring=False))
    b, h, j, tl, wl, wr = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail", "WingL", "WingR"))
    gp, hb, hh, hp = s.part("GlowPad"), s.part("Glow2Body"), s.part("Glow2Head"), s.part("Glow2Pad")

    arm = [(0.75, 1.45, 4.15), (1.7, 1.6, 5.0), (2.35, 1.75, 6.2), (2.95, 1.9, 7.5), (3.35, 2.05, 8.3)]
    tips = [(3.75, 2.5, 10.75), (4.75, 2.65, 10.1), (5.45, 2.8, 8.9), (5.6, 2.95, 7.5), (5.2, 3.05, 6.2), (4.4, 3.1, 5.1), (3.3, 3.05, 4.3), (2.2, 2.8, 3.75)]
    for k, g, g2, sx in ((wl, "GlowWingL", "Glow2WingL", 1), (wr, "GlowWingR", "Glow2WingR", -1)):
        wing(k, s.part(g), sx, arm, tips, 15, 0.42, ("griffin_gold", "griffin_ivory", "griffin_pale", "griffin_gold", "griffin_deep"), (0.12, -1, 0.1), gkey="griffin_glow")
        p = V(sx * 2.35, 1.75, 6.2)                                    # an enamel clasp at the elbow
        k.lathe([(0.3, -0.16), (0.34, 0), (0.3, 0.16)], 12, "griffin_teal", M=aim(p, V(sx * 0.6, 0.15, 1.25)))
        for e in (0.17, -0.17):
            k.lathe([(0.3, -0.05), (0.36, 0), (0.3, 0.05)], 12, "griffin_pale", M=aim(p + V(sx * 0.6, 0.15, 1.25).normalized() * e, V(sx * 0.6, 0.15, 1.25)))

    # Lion's mane behind the collar, eagle's feathers before it
    ruff(b, TRUNK, -1.62, -150, 150, 11, 0.95, 0.47, "griffin_mane", None, 0.26)
    ruff(b, TRUNK, -1.95, -158, 158, 11, 0.95, 0.46, "griffin_deep", None, 0.3)
    ruff(b, TRUNK, -2.28, -160, 160, 9, 0.8, 0.44, "griffin_pale", "griffin_ivory", 0.28)
    for sx in (1, -1):
        slab(b, lambda y, a, out: on_trunk(y, a, out), [(1.35 + 0.62 + math.cos(TAU * i / 14) * 0.72, sx * (72 + math.sin(TAU * i / 14) * 44)) for i in range(14)], "griffin_gold", (-0.02, 0.1, 0.17), 0.8)    # haunch

    # Head
    shell(h, SKULL, -4.28, -2.5, "griffin_ivory", 0.03, 6, 2.7)
    nostrils(h)
    ruff(h, SKULL, -2.75, -140, 140, 9, 0.95, 0.36, "griffin_pale", "griffin_ivory", 0.34, 2.7)
    ruff(h, SKULL, -3.12, -52, 52, 4, 0.85, 0.34, "griffin_ivory", None, 0.24, 2.7)
    beak = []                                                         # the hooked beak: a broad cere on the snout, then a keel between the nostrils that hooks down
    for y, z, w, t, tw in ((-3.86, 4.6, 0.5, 0.2, 0), (-4.2, 4.6, 0.62, 0.3, 0.05), (-4.5, 4.56, 0.58, 0.34, 0.2), (-4.84, 4.44, 0.42, 0.3, 0.5), (-5.1, 4.2, 0.26, 0.22, 0.95), (-5.22, 3.88, 0.19, 0.17, 1.35),
                           (-5.22, 3.56, 0.11, 0.12, 1.6), (-5.12, 3.26, 0.02, 0.03, 1.9)):
        d, u = V(0, -math.cos(tw), -math.sin(tw)), V(0, -math.sin(tw), math.cos(tw))
        beak.append([V(math.cos(TAU * i / 12) * w, y, z) + u * math.sin(TAU * i / 12) * t for i in range(12)])
    h.loft(beak[:3], "griffin_pale")
    h.loft(beak[2:], "griffin_beak")
    j.loft([[V(math.cos(TAU * i / 10) * w, y, z + math.sin(TAU * i / 10) * t) for i in range(10)] for y, z, w, t in ((-4.5, 3.44, 0.42, 0.14), (-4.85, 3.42, 0.34, 0.14), (-5.06, 3.42, 0.06, 0.05))], "griffin_beak")
    for sx in (1, -1):                                                # brow feathers that sweep back over the ears
        for i, (e, w, key) in enumerate((((2.15, -1.95, 5.5), 0.26, "griffin_ivory"), ((1.95, -1.75, 5.02), 0.26, "griffin_pale"), ((1.7, -1.7, 4.5), 0.25, "griffin_gold"))):
            a = V(sx * (0.72 - 0.02 * i), -3.55 + 0.2 * i, 5.12 - 0.26 * i)
            e = V(sx * e[0], e[1], e[2])
            leaf(h, [a, a.lerp(e, 0.5) + V(sx * 0.28, 0, 0.05), e], (sx * 0.75, -0.25, 0.65), w, 0.09, key, None, 0.7, (0.6, 1.0, 1.0, 0.8, 0.5, 0.05))
    BL.horn(h, [(0.5, -2.95, 5.05), (1.25, -2.8, 5.25), (2.0, -2.45, 5.75), (2.35, -1.95, 6.55), (2.2, -1.6, 7.3)], 0.34, "griffin_gold", "griffin_ivory", 0.66)
    for sx in (1, -1):
        h.lathe([(0.34, -0.12), (0.4, 0), (0.34, 0.12)], 12, "griffin_teal", M=aim((sx * 0.82, -2.9, 5.11), (sx * 0.75, 0.15, 0.2)))
    slab(h, lambda x, z, out: V(x, -4.22 - out, z), [(0, 4.42), (0.26, 4.72), (0, 5.12), (-0.26, 4.72)], "griffin_pale", (-0.1, 0.02, 0.05), 0.86)
    hh.loft([[V(x * q, -4.22 - o, 4.76 + z * q) for x, z in ((0, -0.3), (0.21, 0), (0, 0.32), (-0.21, 0))] for q, o in ((0.8, 0.0), (0.8, 0.1), (0.4, 0.17))], "griffin_glow2")

    # Enamel collar and breast jewel
    ring_at = lambda y, z, w, t: [V(math.sin(TAU * i / 26) * w, y - 0.5 * max(0, -math.cos(TAU * i / 26)) * 0.3, z + math.cos(TAU * i / 26) * t) for i in range(26)]
    b.tube(ring_at(-2.32, 3.74, 1.13, 1.2), 0.17, "griffin_teal", 8, closed=True)
    for y, q in ((-2.5, -0.06), (-2.14, 0.08)):
        b.tube(ring_at(y, 3.74, 1.13 + q, 1.2 + q), 0.085, "griffin_pale", 6, closed=True)
    M = aim((0, -2.62, 2.5), (0, -1, -0.35)) @ Matrix.Rotation(math.pi, 4, "Z")
    for i in range(8):
        a = TAU * i / 8
        L = 0.72 if i % 2 == 0 else 0.55
        leaf(b, [M @ V(math.cos(a) * 0.2, math.sin(a) * 0.2, 0), M @ V(math.cos(a) * L * 0.6, math.sin(a) * L * 0.6, 0.02), M @ V(math.cos(a) * L, math.sin(a) * L, 0)], M.to_3x3() @ V(0, 0, 1), 0.14, 0.07, "griffin_pale", None, 0.7, (0.5, 1, 0.8, 0.05))
    b.lathe([(0.36, -0.08), (0.38, 0.08), (0.3, 0.14)], 14, "griffin_gold", M=M)
    hb.lathe([(0.27, 0.1), (0.2, 0.24), (0, 0.3)], 12, "griffin_glow2", M=M)

    # Talons in front, lion's paws behind
    for sx in (1, -1):
        c = V(sx * 1.02, -1.5, 2.2)
        b.lathe([(0.4, 0.05), (0.36, -0.25), (0.3, -0.42)], 10, "griffin_beak", at=c)
        for dx, dy, L in ((0, -1, 1.0), (0.75, -0.6, 0.9), (-0.7, -0.6, 0.8), (0.15, 0.9, 0.7)):
            d = V(sx * dx, dy, 0).normalized()
            q = c + V(0, 0, -0.38)
            b.tube(curve([q, q + d * L * 0.42 + V(0, 0, 0.06), q + d * L * 0.72 - V(0, 0, 0.12)], 2), [0.21, 0.19, 0.18, 0.18, 0.14], "griffin_beak", 7)
            b.tube(curve([q + d * L * 0.66 - V(0, 0, 0.06), q + d * L * 1.0 - V(0, 0, 0.2), q + d * L * 1.02 - V(0, 0, 0.56)], 2), [0.12, 0.13, 0.11, 0.07, 0.01], "griffin_claw", 6)
        c = V(sx * 1.04, 1.52, 2.02)
        b.lathe([(0.42, 0.25), (0.46, 0.0), (0.4, -0.3)], 11, "griffin_gold", at=c)
        for x, y, q in ((0, -0.3, 0.3), (0.3, -0.18, 0.26), (-0.3, -0.18, 0.26)):
            BL.globe(b, c + V(sx * x, y - 0.08, -0.24), q, ("griffin_pale",), Matrix.Diagonal((0.85, 1.25, 0.9, 1)), 9, 5)
            b.tube([c + V(sx * x, y - 0.36, -0.24), c + V(sx * x, y - 0.54, -0.3), c + V(sx * x, y - 0.58, -0.46)], [0.08, 0.07, 0.01], "griffin_claw", 5)

    c = curve([(0, 2.6, 3.95), (0, 3.4, 4.0), (0, 4.0, 3.45), (0, 4.5, 3.3), (0, 4.95, 3.95), (0, 4.9, 4.75)], 4)     # the lion's tail
    tl.tube(c, [0.2 - 0.004 * i for i in range(len(c))], "griffin_gold", 8)
    for i in range(6):
        a = TAU * i / 6
        d = V(math.cos(a) * 0.5, math.sin(a) * 0.5 - 0.1, 1)
        e = c[-1] + V(math.cos(a) * 0.12, -0.35 + math.sin(a) * 0.12, 1.25)
        leaf(tl, [c[-1] - V(0, 0, 0.18), c[-1] + V(d.x * 0.62, d.y * 0.62, 0.45), e], (math.cos(a), math.sin(a), 0), 0.27, 0.13, "griffin_mane" if i % 2 else "griffin_deep", None, 0.7, (0.5, 1, 1, 0.6, 0.05))
    tl.lathe([(0.17, -0.1), (0.23, 0), (0.17, 0.1)], 10, "griffin_teal", M=aim(c[-2], c[-1] - c[-3]))

    # A compass of ivory, gold and turquoise
    BL.mat(s, "griffin_gold", "griffin_ivory", None)
    p = s.part("Pad")
    band(p, 5.1, 5.4, 0.5, "griffin_teal")
    band(p, 3.35, 3.6, 0.5, "griffin_gold", 40)
    for i in range(8):
        kite(p, TAU * i / 8 + TAU / 16, 1.8, 4.3, 0.56, 0.52, ("griffin_teal", "griffin_ivory"), 0.3)
    for i in range(8):
        kite(p, TAU * i / 8, 1.8, 5.4 if i % 2 == 0 else 4.7, 0.74, 0.54, ("griffin_gold", "griffin_deep") if i % 2 == 0 else ("griffin_pale", "griffin_gold"), 0.26, 0.07)
    gp.lathe([(5.5, 0.45), (5.44, 0.53), (5.38, 0.45)], 48, "griffin_glow", closed=True)

    # Agartha's columns, each with a griffin's wings, and banners between
    r = s.part("Ring")
    stations = [66, 106, 150, 210, 254, 294]
    height = lambda a: 2.2 + 2.6 * max(0.0, math.cos(math.radians((a - 180) * 0.75)))
    for a in stations:
        M, H = stand(a, 7.2), height(a)
        column(r, M, H, 0.35, "griffin_ivory", "griffin_gold", "griffin_teal")
        T = M @ Matrix.Translation((0, 0, H))
        r.lathe([(0.2, 0), (0.3, 0.12), (0.12, 0.3)], 10, "griffin_gold", M=T)
        gp.lathe([(0.1, 0.24), (0.21, 0.42), (0.19, 0.58), (0, 0.8)], 10, "griffin_glow", M=T)
        for e in (1, -1):
            for i in range(3):
                q = T @ V(e * 0.12, 0, 0.2)
                w = T @ V(e * (0.62 + 0.1 * i), 0.05, 1.12 - 0.36 * i)
                leaf(r, [q, q.lerp(w, 0.5) + T.to_3x3() @ V(e * 0.16, 0, -0.12), w], T.to_3x3() @ V(0, -1, 0.15 * i), 0.14, 0.06, "griffin_gold" if i % 2 else "griffin_pale", None, 0.7, (0.6, 1, 0.9, 0.05))
    for a, c in zip(stations, stations[1:]):
        z = min(height(a), height(c)) - 0.75
        if a == 150:                                                # the gate at the back: an arch over the longest gap, with the griffin's sun
            A, C = stand(a, 7.2) @ V(0, 0, height(a) - 0.1), stand(c, 7.2) @ V(0, 0, height(c) - 0.1)
            m = (A + C) / 2
            pts = curve([A, A.lerp(m, 0.4) + V(0, 0.2, 0.5), m + V(0, 0.3, 0.7), C.lerp(m, 0.4) + V(0, 0.2, 0.5), C], 4)
            rows = []
            for i, q in enumerate(pts):
                d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
                u = V(0, -1, 0).cross(d).normalized()
                rows.append([q + V(0, y, 0) + u * v for y, v in ((-0.24, -0.17), (0.24, -0.17), (0.24, 0.17), (-0.24, 0.17))])
            r.loft(rows, "griffin_ivory")
            r.tube([q + V(0, -0.27, 0) for q in pts[1:-1]], 0.08, "griffin_gold", 6)
            S = Matrix.Translation(m + V(0, 0.15, 0.62)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            for i in range(8):
                q = S @ Matrix.Rotation(TAU * i / 8, 4, "Z")
                L = 0.86 if i % 2 == 0 else 0.72
                leaf(r, [q @ V(0.3, 0, 0), q @ V(0.52, 0, 0), q @ V(L, 0, 0)], (0, -1, 0), 0.17, 0.09, "griffin_gold", None, 0.7, (0.6, 1, 0.7, 0.05))
            r.lathe([(0.42, -0.3), (0.46, 0), (0.42, 0.3)], 16, "griffin_gold", M=S)
            hp.lathe([(0, -0.4), (0.3, -0.33), (0.3, 0.33), (0, 0.4)], 14, "griffin_glow2", M=S)
            continue
        M = stand((a + c) / 2, 7.0)
        w = 1.75
        r.tube([stand(a, 7.2) @ V(0, 0, z), stand(c, 7.2) @ V(0, 0, z)], 0.08, "griffin_gold", 6)
        L = z - 0.55
        for q, thick, key in ((1.0, 0.05, "griffin_gold"), (0.84, 0.09, "griffin_teal")):    # banner with a gold hem and a swallow's tail, swelling in the wind
            rows = []
            for i in range(6):
                t = i / 5
                y = -0.16 * math.sin(t * math.pi)
                zz = [z - 0.02 - (1 - q) * 0.35 - (L - (1 - q) * 0.8) * t - (0.38 * abs(x) * t ** 3 if i == 5 else 0) for x in (-1, 0, 1)]
                rows.append([M @ V(x * w / 2 * q, y - e, zz[k]) for e, order in ((thick, (0, 1, 2)), (-thick, (2, 1, 0))) for k in order for x in ((-1, 0, 1)[k],)])
            r.loft(rows, key)
        gp.prism([(x * 0.34, y * 0.34) for x, y in BL.star5(1.0, 0.45)], -0.3, 0.0, "griffin_glow", axis="Y", M=M @ Matrix.Translation((0, 0, z - 0.45 * L)))


# ---------------------------------------------------------------------------
# 36. The Inner Sun
# ---------------------------------------------------------------------------
def scroll(k, f, y, a, r, turns, turn0, key, hand=1, w=0.075, squash=44.0, tail=None):
    """One clean curl of filigree on a surface f(y, a, out): from tail, round and into the middle."""
    pts, n = [], int(8 * turns)
    for i in range(n + 1):
        t = i / n
        q, g = r * (1 - 0.86 * t), turn0 + hand * TAU * turns * t
        pts.append(f(y + math.cos(g) * q, a + math.sin(g) * q * squash, 0.02))
    lead = []
    if tail:
        lead = curve([f(tail[0], tail[1], 0.02), f((tail[0] + y + math.cos(turn0) * r) / 2 - hand * math.sin(turn0) * 0.0, (tail[1] + a + math.sin(turn0) * r * squash) / 2, 0.02), pts[0]], 3)[:-1]
    c = lead + pts
    m = len(c) - 1
    k.tube(c, [w * (0.3 + 0.9 * math.sin(math.pi * min(1, 0.12 + 0.8 * i / m)) ** 0.8) for i in range(m + 1)], key, 6)


def onion(k, M, r, key, leafs, sides=10):
    """A dome of Agartha: the turquoise lotus cup, the gold onion, the spire. About 2.2 r high."""
    k.lathe([(r * x, r * z) for x, z in ((0.96, 0.36), (0.97, 0.62), (0.74, 0.98), (0.4, 1.28), (0.15, 1.54), (0.09, 1.72), (0.17, 1.82), (0.05, 1.94), (0, 2.3))], sides, key, M=M, caps=False)
    n = 7
    pt = lambda i, q, z: M @ V(math.cos(TAU * i / (2 * n)) * r * q, math.sin(TAU * i / (2 * n)) * r * q, r * z)
    k.loft([[pt(i, 0.6, 0) for i in range(2 * n)], [pt(i, 0.95, 0.14) for i in range(2 * n)], [pt(i, 1.2 if i % 2 else 1.08, 0.62 if i % 2 else 0.34) for i in range(2 * n)],
            [pt(i, 1.06 if i % 2 else 0.98, 0.58 if i % 2 else 0.3) for i in range(2 * n)], [pt(i, 0.7, 0.2) for i in range(2 * n)]], leafs)


def window(k, g, M, w, h, frame):
    """Agartha's keyhole window, on a wall that M stands on, looking to -y."""
    out = [(-0.72, 0), (0.72, 0), (0.6, 0.52), (1.0, 0.68), (0.86, 0.86), (0, 1.12), (-0.86, 0.86), (-1.0, 0.68), (-0.6, 0.52)]
    k.prism([(x * w / 2, z * h) for x, z in out], -0.1, 0.12, frame, axis="Y", M=M)
    g.prism([(x * w / 2 * 0.68, 0.07 * h + z * h * 0.82) for x, z in out], -0.14, 0.0, "sun_glow", axis="Y", M=M)


def tower(k, g, a, R, r, H, win=True, belt=True):
    """A round tower, H high with its spire."""
    M, z = stand(a, R), H - 2.3 * r * 1.12
    k.lathe([(r * 1.28, 0), (r * 1.28, 0.22), (r * 1.12, 0.36)], 10, "sun_stone", M=M, caps=False)
    k.lathe([(r * 1.06, 0.34), (r * 0.86, z - 0.3)], 10, "sun_ivory", M=M, caps=False)
    k.lathe([(r * 0.92, z - 0.46), (r * 0.92, z - 0.26)], 10, "sun_teal", M=M, caps=False)
    k.lathe([(r * 0.9, z - 0.28), (r * 1.14, z - 0.1), (r * 1.14, z + 0.03), (r * 0.6, z + 0.03)], 10, "sun_ivory", M=M, caps=False)
    k.lathe([(r * 1.16, 0.34), (r * 1.18, 0.42), (r * 1.08, 0.48)], 10, "sun_gold", M=M, caps=False)
    onion(k, M @ Matrix.Translation((0, 0, z)), r * 1.12, "sun_gold", "sun_teal")
    if win:
        h = min(1.1, (z - 1.0) * 0.5)
        zz = 0.6 + (z - 1.1 - h) * 0.65
        window(k, g, M @ Matrix.Translation((0, -r * (1.06 - 0.2 * zz / z), zz)), r * 0.95, h, "sun_teal")


def sun(s):
    """Tier 36. The Inner Sun: King of Agartha, white jade and gold, with the sun of the hollow earth turning behind the rider."""
    BL.base_bull(s, dict(metal="sun_gold", metal2="sun_teal", hide="sun_jade", hide2="sun_ivory", stud="sun_gold", brow="sun_gold", blanket="sun_teal",
                         saddle="sun_ivory", saddle2="sun_gold", grip="sun_gold", gears=False, ears=False, own_tail=True))
    b, h, tl, o, ha = (s.part(n) for n in ("Body", "Head", "Tail", "Orbit", "Halo"))
    gb, gh, gp, gha = (s.part("Glow" + n) for n in ("Body", "Head", "Pad", "Halo"))
    hb, ho, hha = (s.part("Glow2" + n) for n in ("Body", "Orbit", "Halo"))
    body, skull = (lambda y, a, out: on_trunk(y, a, out)), (lambda y, a, out: on_trunk(y, a, out, SKULL, 2.7))

    # Halo: the inner sun
    H = Matrix.Translation((0, 3.32, 6.6)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    N = (0, -1, 0)
    ray = lambda k, i, n, r0, r1, w, t, key, off=0.0, wide=(0.55, 0.9, 1.0, 0.8, 0.45, 0.04), sway=0.0: leaf(
        k, [H @ Matrix.Rotation(TAU * i / n + off, 4, "Z") @ V(q, y, 0) for q, y in ((r0, 0), (r0 + (r1 - r0) * 0.35, sway), (r0 + (r1 - r0) * 0.7, -sway), (r1, 0))], N, w, t, key, None, 0.7, wide)
    for i in range(8):
        ray(ha, i, 8, 2.1, 4.2, 0.5, 0.2, "sun_gold")
        ray(gha, i, 8, 2.3, 3.8, 0.19, 0.27, "sun_glow")
        ray(ha, i, 8, 2.1, 3.45, 0.46, 0.14, "sun_ivory", TAU / 16)
        ray(hha, i, 8, 2.25, 3.05, 0.17, 0.2, "sun_glow2", TAU / 16)
        ray(gha, i, 8, 2.0, 3.62, 0.13, 0.07, "sun_glow", TAU / 32, (0.6, 1.0, 0.85, 0.5, 0.05), 0.07)
        ray(gha, i, 8, 2.0, 3.62, 0.13, 0.07, "sun_glow", -TAU / 32, (0.6, 1.0, 0.85, 0.5, 0.05), -0.07)
    wheel(ha, 2.0, 2.42, 0.24, 0, 360, "sun_gold", H, 32, 0.1)
    ha.lathe([(1.72, -0.19), (2.02, -0.19), (2.02, 0.19), (1.72, 0.19)], 32, "sun_teal", M=H, closed=True)
    wheel(ha, 1.48, 1.74, 0.25, 0, 360, "sun_gold", H, 32, 0.09)
    gha.lathe([(0, -0.16), (0.9, -0.13), (1.52, -0.05), (1.52, 0.05), (0.9, 0.13), (0, 0.16)], 32, "sun_glow", M=H)
    for i in range(8):                                                # a swirl of flames on the disc, front and back
        for e in (1, -1):
            c = [H @ Matrix.Rotation(TAU * i / 8, 4, "Z") @ V(math.cos(t) * q, math.sin(t) * q, e * (0.17 - 0.055 * q)) for q, t in ((0.42, 0), (0.8, 0.12), (1.15, 0.42), (1.42, 0.85))]
            leaf(ha, c, N, 0.14, 0.07, "sun_gold", None, 0.7, (0.5, 1.0, 0.75, 0.05))
    ha.lathe([(0, -0.3), (0.3, -0.24), (0.44, -0.1), (0.44, 0.1), (0.3, 0.24), (0, 0.3)], 16, "sun_gold", M=H)

    # Crescent horns, joined by the crown
    pts = [(0.35, -2.95, 5.12), (1.25, -2.85, 4.95), (2.3, -2.72, 5.2), (3.05, -2.6, 6.0), (3.3, -2.5, 7.0), (3.0, -2.42, 7.95), (2.35, -2.4, 8.65)]
    for sx in (1, -1):
        c = curve([(x * sx, y, z) for x, y, z in pts], 3)
        n = len(c) - 1
        def sec(i, angles, grow):                                     # the moon's section: fat in the middle, flat from front to back
            q, d = c[i], (c[min(i + 1, n)] - c[max(i - 1, 0)]).normalized()
            y = (V(0, 1, 0) - d * d.y).normalized()
            u, w = d.cross(y).normalized(), 0.02 + 0.5 * max(0.0, math.sin(math.pi * (0.2 + 0.8 * i / n))) ** 0.9
            return [q + u * math.cos(a) * w * g + y * math.sin(a) * w * g * 0.66 for a, g in zip(angles, grow)]
        rnd = [TAU * j / 12 for j in range(12)]
        h.loft([sec(i, rnd, [1] * 12) for i in range(n + 1)], "sun_gold")
        for i, key in ((4, "sun_teal"),):
            h.loft([sec(j, rnd, [g] * 12) for j, g in ((i - 1, 1.04), (i, 1.16), (i + 1, 1.04))], key)
        for e in (1, -1):                                             # an ivory moon let into both faces
            rows = []
            for i in range(7, n):
                q = 0.06 + 0.92 * math.sin(math.pi * (i - 6.6) / (n - 6.6)) ** 0.7
                rows.append(sec(i, [e * math.pi / 2 + q * v for v in (-1, -0.4, 0.4, 1, 0.5, -0.5)], [1.03, 1.1, 1.1, 1.03, 0.8, 0.8]))
            h.loft(rows, "sun_ivory")
    hoop = [V(math.sin(a) * 0.92, -2.95 - math.cos(a) * 0.52, 5.2 - 0.16 * abs(math.sin(a)) ** 2) for a in [math.radians(-90 + 180 * i / 12) for i in range(13)]]
    h.loft([[p + V(0, 0.12, -0.2), p + V(0, -0.06, -0.2), p + V(0, -0.1, 0.0), p + V(0, -0.06, 0.2), p + V(0, 0.12, 0.2)] for p in hoop], "sun_gold")
    for i, (a, L) in enumerate(((-66, 0.5), (-36, 0.62), (36, 0.62), (66, 0.5))):
        q = math.radians(a)
        p = V(math.sin(q) * 0.9, -2.93 - math.cos(q) * 0.52, 5.28)
        leaf(h, [p, p + V(math.sin(q) * 0.1, -0.06, L * 0.5), p + V(math.sin(q) * 0.22, 0.02, L)], (math.sin(q), -math.cos(q), 0.15), 0.2, 0.08, "sun_gold", None, 0.7, (0.8, 1.0, 0.75, 0.05))
    S = Matrix.Translation((0, -3.6, 5.42)) @ Matrix.Rotation(math.pi / 2 - 0.12, 4, "X")     # the small sun on the brow
    for i in range(8):
        L = 0.62 if i % 2 == 0 else 0.55
        Q = S @ Matrix.Rotation(TAU * i / 8 + TAU / 16, 4, "Z")
        leaf(h, [Q @ V(0.25, 0, 0), Q @ V(0.42, 0, 0), Q @ V(L, 0, 0)], (0, -1, 0.1), 0.13, 0.07, "sun_gold", None, 0.7, (0.7, 1.0, 0.7, 0.05))
    h.lathe([(0.3, -0.1), (0.4, -0.02), (0.4, 0.08), (0.32, 0.14)], 18, "sun_gold", M=S)
    BL.globe(gh, S @ V(0, 0, 0.08), 0.32, ("sun_glow",), None, 12, 7)

    nostrils(h)
    blaze = lambda q, out: [skull(y, a * q, out) for y, a in ((-3.86, 0), (-4.0, 13), (-4.24, 25), (-4.5, 13), (-4.76, 0), (-4.5, -13), (-4.24, -25), (-4.0, -13))]
    h.loft([blaze(1, 0.0), blaze(1, 0.12), blaze(0.7, 0.16)], "sun_gold")                       # a gold blaze on the nose

    # Filigree: a few large curls
    for sx in (1, -1):
        scroll(b, body, -1.52, sx * 74, 0.58, 1.5, math.pi * 0.5 * sx, "sun_gold", -sx, 0.1, 44, (-1.05, sx * 128))
        scroll(b, body, -1.98, sx * 44, 0.26, 1.2, math.pi, "sun_gold", sx, 0.06, 40, (-1.75, sx * 76))
        scroll(h, skull, -2.72, sx * 84, 0.27, 1.3, 0.0, "sun_gold", -sx, 0.06, 62, (-3.0, sx * 130))
        for y in (1.62, -1.45):                                       # cuffs
            w = 0.6 if y > 0 else 0.56
            L = Matrix.Translation((sx * 0.86, y, 3.1)) @ Matrix.Rotation(sx * -0.16, 4, "Y")
            b.lathe([(w * 0.86, -0.34), (w * 1.1, -0.38), (w * 1.02, -0.62), (w * 0.8, -0.66)], 14, "sun_gold", M=L)
            hb.lathe([(w * 1.0, -0.46), (w * 1.12, -0.5), (w * 1.0, -0.54)], 14, "sun_glow2", M=L, caps=False)

    # Breastplate: a sun on the chest
    M = aim((0, -2.4, 2.74), (0, -1, -0.42)) @ Matrix.Rotation(math.pi, 4, "Z")
    for i in range(10):
        a = TAU * i / 10 + TAU / 20
        L = 0.84 if i % 2 == 0 else 0.76
        leaf(b, [M @ V(math.cos(a) * q, math.sin(a) * q, z) for q, z in ((0.3, 0.08), (0.56, 0.06), (L, 0.0))], M.to_3x3() @ V(0, 0, 1), 0.2, 0.09, "sun_gold" if i % 2 == 0 else "sun_teal", None, 0.7, (0.7, 1, 0.8, 0.05))
    b.lathe([(0.44, -0.1), (0.5, 0.1), (0.4, 0.2)], 18, "sun_gold", M=M)
    gb.lathe([(0.38, 0.14), (0.28, 0.32), (0, 0.4)], 14, "sun_glow", M=M)

    # The cape: gold plates that overlap down the rump
    for y0, n, L, key in ((2.08, 6, 0.8, "sun_deep"), (1.5, 6, 0.85, "sun_gold")):
        for i in range(n):
            a = -84 + 168 * (i + 0.5) / n
            q, up = on_trunk(y0, a, 0.06), (on_trunk(y0, a, 1) - on_trunk(y0, a, 0)).normalized()
            y1 = min(2.8, y0 + L)
            e = on_trunk(y1, a, 0.16)
            leaf(b, [q, on_trunk((y0 + y1) / 2, a, 0.14), e], up, 0.42, 0.08, key, None, 0.7, (0.9, 1.0, 1.0, 0.7, 0.1))
    shell(b, TRUNK, 1.36, 1.6, "sun_gold", 0.14, 1)

    # A pair of small wings at the haunches, before the sun
    for sx in (1, -1):
        wing(b, None, sx, [(0.95, 1.6, 4.15), (1.5, 1.8, 4.6), (2.05, 1.95, 5.2)], [(2.75, 2.45, 6.75), (3.35, 2.5, 6.2), (3.55, 2.6, 5.4), (3.2, 2.65, 4.65), (2.4, 2.6, 4.1)], 8, 0.27,
             ("sun_ivory", "sun_gold", "sun_gold"), (0.1, -1, 0.1), 0.4, ((0.45, 0.1),), (0.22, 0.1))

    c = curve([(0, 2.6, 4.0), (0, 2.96, 3.75), (0, 3.0, 3.2), (0, 2.92, 2.75)], 3)                     # tail, close to the rump
    tl.tube(c, 0.13, "sun_jade", 8)
    tl.lathe([(0.15, -0.12), (0.22, 0), (0.15, 0.12)], 10, "sun_gold", M=aim(c[-2], c[-1] - c[-3]))
    for i in range(5):
        a = TAU * i / 5
        leaf(tl, [c[-1] + V(0, 0, 0.1), c[-1] + V(math.cos(a) * 0.22, math.sin(a) * 0.12, -0.35), c[-1] + V(math.cos(a) * 0.08, 0, -0.95)], (math.cos(a), math.sin(a), 0), 0.17, 0.09, "sun_gold", None, 0.7, (0.5, 1, 1, 0.6, 0.05))

    # Orbit: four moons on a gold ring
    o.lathe([(5.44, -0.06), (5.62, 0), (5.44, 0.06)], 44, "sun_gold", at=(0, 0, 2.1), closed=True)
    for i in range(4):
        a = TAU * i / 4 + 0.4
        p = V(math.cos(a) * 5.5, math.sin(a) * 5.5, 2.1)
        o.lathe([(0.3, -0.08), (0.36, 0), (0.3, 0.08)], 12, "sun_gold", M=aim(p, (-math.sin(a), math.cos(a), 0)))
        if i % 2 == 0:
            BL.globe(o, p, 0.48, ("sun_ivory",), None, 12, 7)
            o.lathe([(0.47, -0.07), (0.54, 0), (0.47, 0.07)], 18, "sun_gold", M=Matrix.Translation(p) @ Matrix.Rotation(0.35, 4, "X"), closed=True)
        else:
            ho.lathe([(0, -0.62), (0.4, -0.1), (0.4, 0.1), (0, 0.62)], 8, "sun_glow2", at=p)

    # The mosaic
    BL.mat(s, "sun_gold", "sun_ivory", None)
    p = s.part("Pad")
    band(p, 5.2, 5.42, 0.52, "sun_teal")
    band(p, 2.9, 3.12, 0.53, "sun_teal", 40)
    band(p, 1.88, 2.9, 0.5, "sun_gold", 40)
    for i in range(12):
        M = Matrix.Translation((0, 0, 0.47)) @ Matrix.Rotation(TAU * i / 12, 4, "Z")
        if i % 2 == 0:                                                # straight rays, light and dark
            kite(p, TAU * i / 12, 2.95, 5.2, 0.6, 0.52, ("sun_gold", "sun_deep"), 0.16, 0.06)
        else:                                                         # and flames between
            leaf(p, [M @ V(3.1, 0, 0), M @ V(3.75, 0.2, 0), M @ V(4.4, -0.16, 0), M @ V(5.05, 0.05, 0)], (0, 0, 1), 0.27, 0.07, "sun_teal", None, 0.7, (0.8, 1.0, 1.0, 0.8, 0.5, 0.05))
    gp.lathe([(5.52, 0.45), (5.47, 0.55), (5.42, 0.45)], 48, "sun_glow", closed=True)

    # The skyline of the Golden City
    r = s.part("Ring")
    for a, R, q, z, w in ((66, 7.15, 0.52, 3.0, True), (96, 7.2, 0.5, 3.8, False), (125, 7.15, 0.6, 4.6, True), (153, 7.2, 0.56, 5.5, True)):
        for e in (a, 360 - a):
            tower(r, gp, e, R, q, z, w)
    for a, c, z in ((66, 96, 1.05), (96, 125, 1.4), (125, 153, 1.9)):      # walls between, with a coping
        for e in (1, -1):
            A, C = stand(180 + e * (180 - a), 7.22), stand(180 + e * (180 - c), 7.22)
            A, C = A @ V(0, 0, 0), C @ V(0, 0, 0)
            n = V(A.x + C.x, A.y + C.y, 0)
            up = lambda t: V(0, 0, t)
            r.beam(A + up(z / 2), C + up(z / 2), z, 0.5, n, "sun_stone", 0.0)
            r.beam(A + up(z - 0.22), C + up(z - 0.22), 0.16, 0.58, n, "sun_teal", 0.0)
            r.beam(A + up(z), C + up(z), 0.2, 0.68, n, "sun_ivory", 0.0)
    M = stand(180, 7.25)                                               # the palace gate
    box = lambda w, d, z: [M @ V(x * w, y * d - 0.08, z) for x, y in ((-1, -0.8), (-0.9, -1), (0.9, -1), (1, -0.8), (1, 0.8), (0.9, 1), (-0.9, 1), (-1, 0.8))]
    r.loft([box(1.6, 0.68, 0), box(1.6, 0.68, 0.25), box(1.45, 0.62, 0.35)], "sun_stone")
    r.loft([box(1.42, 0.6, 0.3), box(1.3, 0.54, 3.0)], "sun_ivory")
    r.loft([box(1.36, 0.58, 2.62), box(1.35, 0.58, 2.84)], "sun_teal")
    r.loft([box(1.36, 0.6, 2.9), box(1.52, 0.7, 3.04), box(1.52, 0.7, 3.18)], "sun_ivory")
    r.lathe([(0.9, 3.1), (0.82, 3.7)], 14, "sun_ivory", M=M @ Matrix.Translation((0, -0.33, 0)), caps=False)
    r.lathe([(0.88, 3.5), (0.88, 3.72), (0.7, 3.78)], 14, "sun_teal", M=M @ Matrix.Translation((0, -0.33, 0)))
    onion(r, M @ Matrix.Translation((0, -0.33, 3.72)), 0.94, "sun_gold", "sun_teal", 14)
    for y, turn in ((-0.6, 0), (0.6, math.pi)):
        window(r, gp, M @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Translation((0, -0.6, 0.35)), 1.7, 1.95, "sun_gold")


LOOKS = {"Core": core, "Griffin": griffin, "Sun": sun}
