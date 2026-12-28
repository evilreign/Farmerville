"""Bone Canyon and Lava Fields: Canyon Colossus, Tyrant Rex, Phoenix Fury."""
import math

from mathutils import Matrix, Vector

from bull_w2 import BL

V, TAU, sol = BL.V, math.tau, BL.sol
TRUNK, SKULL = BL.TRUNK, BL.SKULL

PAINTS = {
    "colossus_red": BL.pl((186, 70, 36), (212, 92, 50), (146, 50, 30), 0.62, "h", 0.35), "colossus_deep": sol((122, 42, 28), (158, 62, 38), 0.8),
    "colossus_pale": sol((226, 150, 88), (252, 196, 128), 0.8), "colossus_cut": sol((58, 28, 30), (84, 42, 40), 0.6),
    "colossus_gold": sol((206, 140, 44), (255, 214, 112), 0.7), "colossus_teal": sol((18, 96, 104), (40, 142, 146), 0.6),
    "colossus_glow": sol((60, 240, 224), (130, 255, 240), 0.4), "colossus_sun": sol((255, 200, 70), (255, 228, 130), 0.4),
    "rex_hide": sol((88, 62, 50), (134, 98, 76), 0.9), "rex_dark": sol((54, 40, 40), (86, 64, 58), 0.7), "rex_belly": sol((196, 152, 108), (228, 190, 142), 0.8),
    "rex_stripe": sol((186, 44, 24), (232, 82, 38), 0.6), "rex_bone": sol((216, 186, 136), (250, 230, 188), 0.7), "rex_claw": sol((60, 44, 40), (98, 74, 62), 0.6),
    "rex_tooth": sol((244, 234, 206), (255, 252, 236), 0.6), "rex_iron": sol((112, 84, 66), (156, 120, 92), 0.7), "rex_rug": sol((150, 40, 30), (190, 66, 42), 0.6),
    "rex_rock": BL.pl((160, 82, 54), (182, 100, 66), (128, 62, 44), 0.7, "h", 0.4), "rex_sand": sol((206, 146, 98), (232, 178, 128), 0.8), "rex_pit": sol((92, 48, 38), (124, 68, 50), 0.7),
    "rex_glow": sol((255, 120, 30), (255, 160, 60), 0.4),
    "phoenix_deep": sol((134, 18, 28), (180, 36, 34), 0.7), "phoenix_red": sol((204, 40, 28), (240, 74, 38), 0.7), "phoenix_orange": sol((238, 104, 24), (255, 150, 48), 0.7),
    "phoenix_yellow": sol((250, 176, 44), (255, 214, 96), 0.7), "phoenix_gold": sol((222, 138, 30), (255, 202, 92), 0.7), "phoenix_claw": sol((70, 42, 40), (112, 74, 58), 0.6),
    "phoenix_plum": sol((74, 26, 58), (112, 44, 82), 0.6), "phoenix_twig": sol((64, 42, 38), (104, 70, 56), 1.0), "phoenix_ash": sol((58, 38, 42), (88, 58, 58), 0.8),
    "phoenix_obsidian": sol((36, 26, 40), (72, 54, 76), 0.9), "phoenix_fire": sol((255, 110, 20), (255, 150, 40), 0.5), "phoenix_light": sol((255, 214, 60), (255, 236, 130), 0.5),
}
GLOWS = ("colossus_glow", "colossus_sun", "rex_glow", "phoenix_fire", "phoenix_light")
SHINE = {"Colossus": ((48, 232, 214), (255, 190, 64)), "Rex": ((255, 106, 24), (255, 170, 50)), "Phoenix": ((255, 104, 16), (255, 214, 48))}


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def frame(p, rx=0.0, ry=0.0, rz=0.0):
    return Matrix.Translation(p) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")


def side(sx, p, rx=0.0, ry=0.0, rz=0.0):
    """The frame given for the +x side, or its mirror image."""
    return frame((p[0] * sx, p[1], p[2]), rx, ry * sx, rz * sx)


def hew(k, M, size, key, b=0.14, top=(1, 1), seg=2, rng=None, rough=0.05):
    """A hewn block round the middle of M: slightly uneven, tapering to `top`, with soft worn edges."""
    x, y, z = (q / 2 for q in size)
    j = lambda: rng.uniform(-rough, rough) if rng else 0.0
    rows = [[M @ V(a * x * tx + j(), c * y * ty + j(), h * z + j()) for a, c in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for h, tx, ty in ((-1, 1, 1), (1, *top))]
    k._fin(k.loft(rows, key), key, b, seg)


def on_face(M, half, out="x", s=1):
    """Drawing board on a face of a block in frame M: x along, y up, z out of the stone."""
    o = {"x": V(s, 0, 0), "y": V(0, -1, 0), "z": V(0, 0, 1)}[out]
    up = V(0, 1, 0) if out == "z" else V(0, 0, 1)
    r = up.cross(o)
    return M @ Matrix.Translation(o * half) @ Matrix(((r.x, up.x, o.x, 0), (r.y, up.y, o.y, 0), (r.z, up.z, o.z, 0), (0, 0, 0, 1)))


def stroke(k, F, pts, w, t, key, closed=False, z0=-0.05):
    """A flat ribbon along pts on the drawing board F, its corners mitred."""
    pts = [Vector((p[0], p[1])) for p in pts]
    n, rows = len(pts), []
    for i, p in enumerate(pts):
        a = (p - pts[i - 1]).normalized() if i or closed else None
        b = (pts[(i + 1) % n] - p).normalized() if i < n - 1 or closed else None
        a, b = a or b, b or a
        m = Vector((-(a.y + b.y), a.x + b.x)).normalized()
        q = w / 2 / max(0.5, abs(m.dot(Vector((-a.y, a.x)))))
        rows.append([F @ V(*(p + m * q * e), h) for e, h in ((1, z0), (1, t), (-1, t), (-1, z0))])
    k.loft(rows + rows[:1] if closed else rows, key, caps=not closed)


def carve(k, g, F, lines, w, cut, glow, q=1.0):
    """Lines cut into stone, alight inside: a dark groove with a narrower glowing ribbon in it."""
    for line in lines:
        closed = line[0] == line[-1]
        pts = [(x * q, y * q) for x, y in (line[:-1] if closed else line)]
        stroke(k, F, pts, w * 1.9, 0.02, cut, closed)
        stroke(g, F, pts, w, 0.045, glow, closed)


# Signs of an old script, each in a square from -1 to 1
KEY = [[(-0.8, -0.9), (-0.8, 0.8), (0.8, 0.8), (0.8, -0.45), (-0.2, -0.45), (-0.2, 0.2), (0.3, 0.2)]]
HORNS = [[(-0.8, 0.9), (-0.7, 0.2), (0, -0.1), (0.7, 0.2), (0.8, 0.9)], [(0, -0.1), (0, -0.9)]]
PEAKS = [[(-0.8, -0.2), (0, 0.8), (0.8, -0.2)], [(-0.8, -0.95), (0, 0.05), (0.8, -0.95)]]
GEM = [[(0, 0.9), (0.65, 0), (0, -0.9), (-0.65, 0), (0, 0.9)]]
BOLT = [[(0.6, 0.9), (-0.6, 0.25), (0.6, -0.25), (-0.6, -0.9)]]
TREE = [[(0, -0.9), (0, 0.9)], [(-0.7, 0.75), (0, 0.1), (0.7, 0.75)]]


def sector(k, r0, r1, a0, a1, z0, z1, key, n=5, bevel=0.05):
    """A piece of a ring lying on the mat; degrees from the front."""
    lo, hi = BL.arc(r0, a0, a1, n), BL.arc(r1, a0, a1, n)
    loop = lo + hi[::-1]
    k.loft([[V(x, y, z0) for x, y in loop], [V(x, y, z1) for x, y in loop]], key, bevel=bevel)


def butte(k, rng, x, y, r, H, keys, layers=3, n=8, long=1.0):
    """A butte of canyon rock, `long` times as wide along the fence: thick uneven courses, a pale ledge under each, and a broad cap."""
    M, turn, z = Matrix.Rotation(math.atan2(y, x), 4, "Z"), rng.uniform(0, 1), 0.0
    hs = [1.3, 1.0, 1.15, 0.7][:layers - 1] + [0.75]
    qs = [1.0, 0.74, 0.8, 0.62][:layers - 1] + [0.9 if layers < 4 else 0.8]
    for i, (h, q) in enumerate(zip(hs, qs)):
        h, q = h / sum(hs) * H, q * r
        c = V(x + rng.uniform(-0.1, 0.1) * bool(i), y + rng.uniform(-0.1, 0.1) * bool(i), 0)
        wob = [rng.uniform(0.86, 1.08) for _ in range(n)]
        ring = lambda f, zz: [c + M @ V(math.cos(TAU * (j + 0.3 * i) / n + turn) * q * f * wob[j], math.sin(TAU * (j + 0.3 * i) / n + turn) * q * f * wob[j] * long, zz) for j in range(n)]
        if i:
            k.loft([ring(0.84, z - 0.06), ring(0.95, z), ring(0.93, z + 0.2), ring(0.84, z + 0.24)], keys[1])
            z += 0.2
            h -= 0.2
        k.loft([ring(0.9, z), ring(1.04, z + 0.14), ring(0.98, z + h - 0.16), ring(0.84, z + h)], keys[0])
        z += h
    k.loft([ring(0.86, z - 0.06), ring(0.8, z + 0.07)], keys[1])


def sun(k, F, r, n, key, t=0.1, r_in=0.55, w=0.3):
    """A sun carved in relief: a domed disc and n broad rays."""
    k.lathe([(r * r_in, -t), (r * r_in, t), (r * r_in * 0.75, t * 1.9), (0, t * 2.3)], 16, key, M=F)
    for i in range(n):
        R = F @ Matrix.Rotation(TAU * (i + 0.5) / n, 4, "Z")
        k.loft([[R @ V(-w * r, r * r_in * 0.92, h), R @ V(w * r, r * r_in * 0.92, h), R @ V(0, r, h)] for h in (-t, t)], key, bevel=0.02)


# ---------------------------------------------------------------------------
# The looks
# ---------------------------------------------------------------------------
def colossus(s):
    """Tier 31. Canyon Colossus: a golem of red canyon stone, its old script still alight."""
    red, deep, pale, cut, gold, gl = "colossus_red", "colossus_deep", "colossus_pale", "colossus_cut", "colossus_gold", "colossus_glow"
    BL.base_bull(s, dict(metal=deep, metal2=gold, hide=deep, hide2=pale, stud=gold, brow=red, blanket="colossus_teal", saddle="colossus_teal", saddle2=gold,
                         grip=gold, tail=red, tuft=gold, gears=False, ears=False, ring=False, own_tail=True))
    rng = s.rng
    b, h, jw, tl, o = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail", "Orbit"))
    gb, gh, gp, go, g2h, g2p = (s.part(n) for n in ("GlowBody", "GlowHead", "GlowPad", "GlowOrbit", "Glow2Head", "Glow2Pad"))
    blk = lambda M, size, key=red, bev=0.2, top=(1, 1), k=b: hew(k, M, size, key, bev, top, 2, rng)

    # Trunk: a keystone on the withers, boulder shoulders, block haunches, legs like pillars
    blk(frame((0, -1.62, 4.62), rx=-0.12), (1.75, 1.35, 1.0), red, 0.24, (0.72, 0.8))
    blk(frame((0, -1.72, 3.0)), (1.5, 1.5, 1.3), red, 0.24, (1.1, 1))
    blk(frame((0, 2.05, 4.3), rx=0.1), (1.7, 1.3, 1.0), red, 0.24, (0.75, 0.8))
    M = frame((0, 2.0, 5.42), rx=-0.24)                                # a standing stone on the rump, with the sun on its back
    blk(M, (1.9, 0.5, 2.0), pale, 0.2, (0.72, 0.9))
    F = on_face(M, 0.24, "y") @ Matrix.Rotation(math.pi, 4, "Y") @ Matrix.Translation((0, 0.05, 0.48))
    sun(b, F, 0.62, 8, gold, 0.07)
    s.part("Glow2Body").lathe([(0.24, 0.08), (0.22, 0.2), (0, 0.25)], 14, "colossus_sun", M=F)
    for sx in (1, -1):
        M = side(sx, (1.42, -1.62, 3.95), ry=0.14, rz=-0.08)
        blk(M, (1.35, 1.85, 1.9), red, 0.34, (0.82, 0.84))
        F = on_face(M @ Matrix.Rotation(sx * -0.07, 4, "Y"), 0.62, "x", sx)
        carve(b, gb, F, KEY, 0.12, cut, gl, 0.56)
        blk(side(sx, (1.5, -1.62, 5.02), ry=0.34, rz=-0.08), (1.75, 2.0, 0.5), pale, 0.18, (0.82, 0.84))    # a ledge over the shoulder
        blk(side(sx, (1.2, 1.98, 4.68), ry=0.3, rz=0.1), (1.45, 1.75, 0.42), pale, 0.15, (0.82, 0.84))
        blk(side(sx, (1.5, -1.62, 2.72), ry=-0.05), (0.98, 1.12, 0.8), pale, 0.16, (1.08, 1.08))
        blk(side(sx, (1.56, -1.7, 1.95), ry=-0.05), (1.28, 1.5, 0.92), red, 0.24, (0.82, 0.8))
        M = side(sx, (1.18, 1.95, 3.72), ry=0.1, rz=0.1)
        blk(M, (1.2, 1.7, 1.75), red, 0.32, (0.85, 0.85))
        carve(b, gb, on_face(M @ Matrix.Rotation(sx * -0.06, 4, "Y"), 0.56, "x", sx), PEAKS, 0.12, cut, gl, 0.46)
        blk(side(sx, (1.24, 1.9, 2.62)), (0.9, 1.0, 0.7), pale, 0.16, (1.08, 1.08))
        blk(side(sx, (1.3, 1.85, 1.95)), (1.15, 1.35, 0.85), red, 0.24, (0.82, 0.8))

    # Idol face: a heavy brow, a long straight nose, square cheeks and a carved beard
    blk(frame((0, -3.42, 5.16), rx=0.12), (1.95, 0.95, 0.5), red, 0.15, (0.86, 0.8), h)
    blk(frame((0, -4.47, 4.04)), (1.42, 0.95, 0.94), pale, 0.17, (0.9, 0.96), h)
    blk(frame((0, -4.26, 4.56), rx=0.2), (0.44, 1.05, 0.3), pale, 0.1, (0.75, 1), h)
    for sx in (1, -1):
        blk(side(sx, (0.86, -2.95, 4.2), ry=0.05), (0.4, 1.15, 1.15), red, 0.14, (0.9, 0.85), h)
        carve(h, gh, on_face(side(sx, (0.86, -2.95, 4.2), ry=0.05), 0.2, "x", sx), GEM, 0.09, cut, gl, 0.36)
    blk(frame((0, -4.1, 3.5), rx=-0.03), (1.2, 1.5, 0.42), red, 0.12, (1.05, 1), jw)
    blk(frame((0, -4.62, 2.98), rx=-0.1), (0.6, 0.42, 0.85), pale, 0.1, (1.3, 1), jw)
    sun(h, on_face(frame((0, -3.88, 5.12), rx=0.22), 0.0, "y"), 0.42, 8, gold, 0.06)
    g2h.lathe([(0.2, 0), (0.19, 0.17), (0, 0.22)], 14, "colossus_sun", M=on_face(frame((0, -3.88, 5.12), rx=0.22), 0.0, "y"))

    # Horns: carved pillars in drums, a glowing joint between each two
    path = [(0.7, -2.85, 5.0), (1.6, -2.8, 4.98), (2.6, -2.95, 5.4), (3.05, -3.1, 6.3), (2.85, -3.2, 7.2), (2.45, -3.2, 7.7)]
    for sx in (1, -1):
        c = BL.curve([(x * sx, y, z) for x, y, z in path], 4)
        n = len(c) - 1
        rad = [0.44 - 0.3 * (i / n) ** 1.2 for i in range(n + 1)]
        for a, e in ((0, 5), (5, 9), (9, 13), (13, 17)):
            row = c[a:e + 1]
            p, q = row[0] + (row[1] - row[0]) * 0.22, row[-1] - (row[-1] - row[-2]) * 0.22
            pts = [p, p + (row[1] - p) * 0.35] + row[1:-1] + [q - (q - row[-2]) * 0.35, q]
            rr = [rad[a] * 0.9, rad[a] * 1.1] + [r * 0.99 for r in rad[a + 1:e]] + [rad[e] * 1.1, rad[e] * 0.9]
            h.tube(pts, rr, red if a in (0, 9) else pale, 8)
        for i in (5, 9, 13):
            d = (c[i + 1] - c[i - 1]).normalized() * 0.12
            gh.tube([c[i] - d, c[i] + d], rad[i] * 0.86, gl, 8)
        h.tube([c[17].lerp(c[16], 0.5)] + c[17:], [rad[17] * 0.95, rad[17] * 1.2] + rad[18:n] + [0.03], gold, 8)

    # Tail: three stones on a cord, and a block for a club
    pts = BL.curve([(0, 2.6, 3.95), (0, 3.4, 4.2), (0, 3.95, 3.6), (0, 4.1, 2.7)], 4)
    tl.tube(pts, 0.13, gold, 7)
    for i, q in ((3, 0.62), (6, 0.54), (9, 0.46)):
        d = pts[i + 1] - pts[i - 1]
        blk(Matrix.Translation(pts[i]) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), (q, q, 0.5), red, 0.1, (0.85, 0.85), tl)
    blk(frame((0, 4.12, 2.35)), (0.8, 0.8, 0.95), pale, 0.16, (0.7, 0.7), tl)

    # Rune stones floating round him
    for i, sign in enumerate((KEY, HORNS, BOLT, GEM, PEAKS, TREE)):
        a = TAU * i / 6 + 0.35
        M = frame((math.cos(a) * 5.25, math.sin(a) * 5.25, 1.75 + 0.2 * (-1) ** i), rz=a) @ Matrix.Rotation(0.1 * (-1) ** i, 4, "X")
        blk(M, (0.5, 1.35, 1.75), red if i % 2 else pale, 0.16, (0.9, 0.85), o)
        for e in (1, -1):
            carve(o, go, on_face(M, 0.24, "x", e), sign, 0.11, cut, gl, 0.44)

    # Mat: a sun calendar
    k = BL.mat(s, red, deep)
    k.lathe([(2.15, 0.4), (2.2, 0.56), (2.62, 0.56), (2.67, 0.4)], 40, gold, caps=False)
    for i in range(8):
        a = 45 * i
        lo, hi = BL.arc(2.75, a - 17, a + 17, 2), BL.arc(4.15, a, a, 1)[:1]
        k.loft([[V(x, y, z) for x, y in lo + hi] for z in (0.4, 0.55)], pale if i % 2 else gold, bevel=0.04)
        sector(k, 4.4, 5.45, a + 3, a + 42, 0.4, 0.55, pale if i % 2 else red)
        x, y = BL.arc(4.92, a + 22.5, a + 22.5, 1)[0]
        F = frame((x, y, 0.55), rz=math.atan2(y, x) + math.pi / 2)
        carve(k, gp, F, (HORNS, GEM, PEAKS, TREE)[i % 4], 0.1, cut, gl, 0.36)
    gp.lathe([(4.2, 0.42), (4.22, 0.5), (4.33, 0.5), (4.35, 0.42)], 48, gl, caps=False)

    # Fence: buttes, and a gate of carved stone behind
    r = s.part("Ring")
    for a, q, H, long in ((70, 0.95, 1.8, 1.25), (92, 1.05, 3.5, 1.1), (116, 0.95, 2.2, 1.5), (141, 1.1, 5.0, 1.15)):
        for e in (1, -1):
            x, y = BL.arc(6.85, e * (a + (3 if e < 0 else 0)), 0, 1)[0]
            butte(r, rng, x, y, q, H * (1 if e > 0 else 0.86), (red, pale), 2 if H < 2.4 else 3 if H < 4 else 4, 8, long)
    for e in (1, -1):
        blk(frame((e * 1.95, 6.95, 0.4)), (1.45, 1.3, 0.85), deep, 0.14, (0.9, 0.9), r)
        M = frame((e * 1.9, 7.0, 2.4), ry=-0.06 * e)
        blk(M, (1.12, 1.05, 3.5), red, 0.16, (0.85, 0.9), r)
        carve(r, gp, on_face(M, 0.5, "y"), [[(0, -1.4), (0, -0.5), (0.28, -0.1), (0, 0.3), (-0.28, -0.1), (0, -0.5)], [(0, 0.3), (0, 1.3)]], 0.12, cut, gl)
    blk(frame((0, 7.0, 4.45)), (5.0, 1.2, 0.75), pale, 0.16, (0.94, 0.95), r)
    blk(frame((0, 7.0, 5.15)), (3.7, 1.05, 0.8), red, 0.18, (0.7, 0.9), r)
    for turn in (0, math.pi):
        F = on_face(frame((0, 7.0, 5.0), rz=turn), 0.54, "y")
        sun(r, F, 1.0, 8, gold, 0.1)
        g2p.lathe([(0.36, 0.1), (0.34, 0.26), (0, 0.32)], 16, "colossus_sun", M=F)


def on_tube(c, rad, u, a, out=0.0, p=2.0, flat=1.0):
    """Point on a tail that lies in the plane of the body: u along its curve c, a degrees from its upper side."""
    u = max(0.0, min(len(c) - 1.001, u))
    i, f = int(u), u - int(u)
    q, r = c[i].lerp(c[i + 1], f), rad[i] + (rad[i + 1] - rad[i]) * f
    e = lambda j: (c[min(j + 1, len(c) - 1)] - c[max(j - 1, 0)]).normalized()
    d = e(i).lerp(e(i + 1), f).normalized()
    x, up = V(1, 0, 0), V(0, -d.z, d.y)
    s, cc = math.sin(math.radians(a)), math.cos(math.radians(a))
    return q + x * s * (r * flat + out) + up * cc * (r + out)


def stripe(k, at, u, w, a, key, bend=0.0, out=0.03):
    """A tiger stripe over the back, broad on top and running to a point at a degrees down each side. at(u, a, out) is the skin."""
    rows = []
    for i in range(13):
        t = -1 + i / 6
        h, c = w * (1 - abs(t) ** 1.6) + 0.015, u + bend * abs(t)
        o = out if abs(t) < 0.99 else -0.02
        rows.append([at(c - h, t * a, -0.05), at(c - h * 0.7, t * a, o), at(c + h * 0.7, t * a, o), at(c + h, t * a, -0.05)])
    k.loft(rows, key)


def fang(k, p, d, L, r, key, bend=(0, 0, 0), sides=6):
    """A curved tooth or claw."""
    p, d, e = Vector(p), Vector(d).normalized(), Vector(bend)
    k.tube([p - d * L * 0.15, p + d * L * 0.3 + e * 0.1, p + d * L * 0.68 + e * 0.5, p + d * L + e * 1.1], [r, r * 0.92, r * 0.6, r * 0.08], key, sides)


def horns(k, pts, r0, key, tip, cut=0.7, sides=11):
    """Both horns, running to a real point; pts for the +x one."""
    for s in (1, -1):
        c = BL.curve([(x * s, y, z) for x, y, z in pts], 5)
        n = len(c) - 1
        rad = [r0 * (1 - 0.8 * (i / n) ** 1.4) * min(1.0, (1.03 - i / n) / 0.16) ** 0.6 for i in range(n + 1)]
        m = int(n * cut)
        k.tube(c[:m + 1], rad[:m + 1], key, sides)
        k.tube(c[m:], [rad[m] * 0.98] + [r * 1.05 for r in rad[m + 1:]], tip, sides)


def rex(s):
    """Tier 32. Tyrant Rex: a tyrannosaur with a bull's horns and a bull's temper."""
    hide, dark, belly, red, bone, claw = "rex_hide", "rex_dark", "rex_belly", "rex_stripe", "rex_bone", "rex_claw"
    BL.base_bull(s, dict(metal=dark, metal2="rex_iron", hide=hide, hide2=hide, stud=bone, brow=hide, blanket="rex_rug", saddle="saddle_d", saddle2=bone,
                         grip=bone, tail=hide, tuft=hide, gears=False, ears=False, ring=False, own_tail=True))
    s.kits["Jaw"] = BL.B.Kit("Jaw")                                    # a bull's jaw is too small for these teeth
    b, h, jw, tl = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail"))
    gh, gp = s.part("GlowHead"), s.part("GlowPad")
    rng, trunk = s.rng, lambda u, a, out: BL.on_trunk(u, a, out)

    # Body: a deep chest, great thighs, broad bands of scale, a pale belly
    for ys in ((-1.0, -1.45, -1.9), (2.5, 2.05, 1.6)):
        for i, y in enumerate(ys):
            cz, hw, hh = BL.at_y(TRUNK, y)
            q = BL.at_y(TRUNK, y + 0.42)
            b.loft([BL.oval(y - 0.02, cz, hw + 0.02, hh + 0.02), BL.oval(y + 0.36, q[0], q[1] + 0.15, q[2] + 0.15), BL.oval(y + 0.44, q[0], q[1] + 0.02, q[2] + 0.02)], hide)
    for y, w, a, e in ((-2.05, 0.15, 95, 0.12), (-1.55, 0.17, 88, 0.12), (-1.08, 0.14, 70, 0.1), (1.6, 0.14, 70, -0.1), (2.08, 0.16, 60, -0.1)):
        stripe(b, trunk, y, w, a, red, e, 0.17)
    for sx in (1, -1):
        b.loft([BL.oval(y, cz, hw, hh, 16, 2.1, sx * cx) for y, cz, hw, hh, cx in
                ((0.7, 3.0, 0.08, 0.16, 1.2), (0.78, 3.03, 0.26, 0.45, 1.22), (1.0, 3.12, 0.44, 0.76, 1.24), (1.5, 3.3, 0.55, 1.0, 1.24), (2.1, 3.4, 0.5, 0.92, 1.14), (2.6, 3.45, 0.28, 0.5, 0.95), (2.75, 3.45, 0.06, 0.1, 0.9))], hide)
        b.tube(BL.curve([(sx * 1.42, 1.25, 3.0), (sx * 1.55, 1.75, 2.45), (sx * 1.6, 2.25, 2.1), (sx * 1.62, 2.1, 1.75), (sx * 1.64, 1.75, 1.5)], 3),
               [0.5, 0.46, 0.42, 0.38, 0.33, 0.28, 0.24, 0.22, 0.21, 0.21, 0.22, 0.24, 0.26], hide, 10)
        for e in (-1, 0, 1):                                            # three toes
            d = V(e * 0.42 + sx * 0.1, -1, 0).normalized()
            p = V(sx * 1.64, 1.72, 1.46)
            b.tube([p, p + d * 0.42 + V(0, 0, 0.05), p + d * 0.8 - V(0, 0, 0.06)], [0.2, 0.19, 0.15], hide, 8)
            fang(b, p + d * 0.8 - V(0, 0, 0.05), d + V(0, 0, -0.25), 0.42, 0.13, claw, (0, 0, -0.08))
        # The tiny arms, two claws each
        arm = BL.curve([(sx * 0.95, -1.95, 3.1), (sx * 1.28, -2.3, 2.75), (sx * 1.2, -2.75, 2.85), (sx * 1.08, -3.0, 2.75)], 3)
        b.tube(arm, [0.3, 0.27, 0.24, 0.21, 0.18, 0.16, 0.15, 0.14, 0.15, 0.13], hide, 9)
        for e in (-1, 1):
            fang(b, arm[-1] + V(e * 0.08, 0.02, 0), (e * 0.35, -1, -0.45), 0.38, 0.09, claw, (0, 0, -0.1))
    rows = []
    for i in range(7):                                                # belly, from the throat to the pedestal
        y = -2.32 + i * 0.24
        e = -0.03 if i in (0, 6) else 0.21
        rows.append([BL.on_trunk(y, 180 + j * 15, e if abs(j) < 3 else 0.12) for j in range(-3, 4)] + [BL.on_trunk(y, 180 + j * 15, -0.1) for j in range(3, -4, -1)])
    b.loft(rows, belly)
    # Bony ridge
    def plate(k, p, n, H, w, t):
        """A blunt keel of bone standing on the skin at p."""
        M = Matrix.Translation(p) @ Matrix.Rotation(-n, 4, "X")
        k.loft([[M @ V(x * t * f, y * w * f + lean, z * H) for x, y in ((1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7), (-1, 0), (-0.7, -0.7), (0, -1), (0.7, -0.7))]
                for z, f, lean in ((-0.25, 1.05, 0), (0.15, 1, 0), (0.6, 0.72, 0.1 * H), (0.92, 0.36, 0.24 * H), (1, 0.12, 0.28 * H))], bone)
    for y, H in ((-2.0, 0.6), (-1.3, 0.68), (1.72, 0.72), (2.42, 0.8)):
        plate(b, trunk(y, 0, 0.1), 0.1, H, 0.33, 0.19)

    # Tail: as thick as the haunches where it starts, held up and out
    tc = BL.curve([(0, 1.9, 3.55), (0, 2.75, 3.62), (0, 3.7, 3.72), (0, 4.6, 4.15), (0, 5.25, 5.0), (0, 5.5, 6.05), (0, 5.3, 7.0)], 4)
    n = len(tc) - 1
    tr = [0.98 * (1 - i / n) ** 0.82 * (1 - 0.1 * i / n) + 0.05 for i in range(n + 1)]
    tl.loft([[on_tube(tc, tr, i, 360 * j / 14, 0, 2.0, 0.94) for j in range(14)] for i in range(n + 1)], hide)
    tail = lambda u, a, out: on_tube(tc, tr, u, a, out, 2.0, 0.94)
    for i in range(7):
        u = 5.2 + i * 2.55
        stripe(tl, tail, u, 0.62, 118 - 4 * i, red, 0.5, 0.03)
    tl.loft([[tail(u, 180 + a, 0.05 if abs(a) < 40 else -0.03) for a in (-46, -30, 0, 30, 46)] + [tail(u, 180, -0.1)] for u in [4 + 2.2 * i for i in range(9)]], belly)
    for i, u in enumerate((5.6, 9.4, 13.0, 16.4)):
        p, q = tail(u, 0, -0.02), tail(u + 0.5, 0, -0.02)
        d = q - p
        plate(tl, p, -math.atan2(d.z, d.y), 0.76 - 0.1 * i, 0.36 - 0.04 * i, 0.17 - 0.018 * i)

    # Head: a deep box of a snout round the bull's muzzle, bulging cheeks, a jaw that hangs open
    h.loft([BL.oval(y, cz, hw, hh, 16, p) for y, cz, hw, hh, p in
            ((-2.5, 4.05, 0.7, 0.55, 2.4), (-2.85, 3.98, 1.04, 0.84, 2.3), (-3.3, 3.98, 1.08, 0.78, 2.4), (-3.7, 4.05, 0.95, 0.56, 2.7), (-4.25, 4.02, 0.8, 0.5, 3), (-4.65, 4.05, 0.76, 0.5, 3),
             (-4.9, 4.05, 0.64, 0.42, 3), (-4.975, 4.03, 0.52, 0.32, 2.6))], hide)
    for sx in (1, -1):
        for i, (y, x, L, r) in enumerate(((-4.86, 0.2, 0.42, 0.12), (-4.76, 0.52, 0.62, 0.15), (-4.4, 0.7, 0.78, 0.17), (-3.98, 0.76, 0.66, 0.165), (-3.58, 0.84, 0.5, 0.15))):
            fang(h, (sx * x, y, 3.64), (sx * 0.12, -0.1, -1), L, r, "rex_tooth", (0, 0.16, 0))
        h.tube(BL.curve([(sx * 0.7, -4.92, 3.68), (sx * 0.83, -4.4, 3.6), (sx * 0.95, -3.8, 3.62), (sx * 1.04, -3.3, 3.75)], 3), [0.05, 0.08, 0.1, 0.1, 0.1, 0.1, 0.09, 0.08, 0.06, 0.02], dark, 7)    # lip
        # brow: a heavy ridge from the snout over the eye to the horn
        h.tube(BL.curve([(sx * 0.16, -4.42, 4.6), (sx * 0.3, -4.14, 4.92), (sx * 0.72, -4.0, 5.14), (sx * 1.06, -3.7, 5.28), (sx * 1.08, -3.2, 5.14), (sx * 0.85, -2.7, 4.85)], 3),
               [0.06, 0.13, 0.18, 0.22, 0.25, 0.27, 0.29, 0.31, 0.32, 0.33, 0.33, 0.32, 0.3, 0.27, 0.22, 0.15], hide, 12)
        gh.tube(BL.curve([(sx * 1.06, -3.05, 4.55), (sx * 1.1, -3.25, 4.2), (sx * 0.98, -3.75, 3.98), (sx * 0.8, -4.3, 4.02)], 3), [0.03, 0.06, 0.09, 0.11, 0.12, 0.1, 0.08, 0.06, 0.04, 0.02], "rex_glow", 6)
    horns(h, [(0.62, -2.85, 5.0), (1.55, -2.72, 5.3), (2.3, -3.05, 5.55), (2.6, -3.85, 5.75), (2.35, -4.65, 6.15)], 0.43, bone, claw, 0.7, 11)
    skull = lambda u, a, out: BL.on_trunk(u, a, out, SKULL, 2.7)
    for y, w, a in ((-2.42, 0.13, 90), (-2.8, 0.13, 80)):
        stripe(h, skull, y, w, a, red, 0.08, 0.03)
    for y, H in ((-2.4, 0.42), (-2.85, 0.48)):
        plate(h, skull(y, 0, 0.0), -0.1, H, 0.23, 0.15)

    jy = lambda y: 3.42 + (y + 3.35) * 0.3                             # the lower jaw's upper edge, open a little
    jw.loft([BL.oval(y, jy(y) - hh, hw, hh, 14, p) for y, hw, hh, p in
             ((-2.95, 0.62, 0.2, 2.4), (-3.35, 0.82, 0.3, 2.5), (-3.9, 0.7, 0.25, 2.7), (-4.4, 0.62, 0.23, 2.7), (-4.75, 0.52, 0.24, 2.6), (-4.92, 0.3, 0.14, 2.4))], belly)
    jw.loft([[V(x * w, y, jy(y) + z) for x, z in ((-1, -0.05), (-0.6, 0.05), (0, 0.02), (0.6, 0.05), (1, -0.05))] + [V(0, y, jy(y) - 0.15)] for y, w in ((-3.1, 0.5), (-3.8, 0.42), (-4.4, 0.34), (-4.65, 0.16))], red)
    for sx in (1, -1):
        jw.cyl(0.3, 0.16, (sx * 0.8 if sx > 0 else sx * 0.8 - 0.16, -3.3, 3.35), "rex_iron", 10, "X")
        for y, x, L in ((-4.78, 0.22, 0.4), (-4.55, 0.47, 0.5), (-4.12, 0.57, 0.42)):
            fang(jw, (sx * x, y, jy(y) - 0.04), (sx * 0.1, -0.12, 1), L, 0.13, "rex_tooth", (0, 0.1, 0))

    # Mat: one giant footprint in the canyon floor, an ember glow in its cracks
    k = BL.mat(s, "rex_rock", "rex_sand")
    def print_(w, z0, z1, key, kit):
        for a, q, up in ((0, 1.0, 0.0), (44, 0.93, 0.004), (-44, 0.93, 0.008)):    # no two tops at one height, or they flicker
            M = Matrix.Rotation(math.radians(a), 4, "Z")
            toe = [(0.55, 1.2), (0.7, 2.2), (0.92, 2.85), (0.93, 3.35), (0.74, 3.85), (0.36, 4.2)]
            nail = [(0.3, 4.6), (0.37, 4.75), (0.22, 5.05), (0.0, 5.5)]
            for out in (toe, nail):
                m = [sum(p[1] for p in out) / len(out), 0.0]
                loop = [((x + w) if x else 0, y + (w * 0.8 if y > m[0] else -w * 0.8)) for x, y in out]
                loop = [(x * q, y * q) for x, y in loop + [(-x, y) for x, y in loop[::-1] if x]]
                kit.loft([[M @ V(x, -y, z) for x, y in loop] for z in (z0, z1 + up)], key)
        kit.lathe([(2.6 + w, z0), (2.6 + w, z1 + 0.012)], 32, key)
    print_(0.14, 0.4, 0.5, "rex_rock", k)
    print_(0.0, 0.4, 0.53, "rex_pit", k)
    for a, q in ((25, 1), (-25, -1), (96, 1), (-98, -1), (140, 1), (-138, -1), (180, 1)):    # cracks between the toes and out from the heel
        pts = []
        for i, f in enumerate((2.9 if abs(a) > 60 else 3.3, 3.7, 4.2, 4.8, 5.5)):
            x, y = BL.arc(f, a + q * (0, 5, -3, 4, -1)[i], 0, 1)[0]
            pts.append((x, y, 0.45))
        gp.tube(pts, [0.04, 0.13, 0.1, 0.12, 0.03], "rex_glow", 5)

    # Fence: he stands inside the ribs of an older, bigger one, whose skull lies behind
    r = s.part("Ring")
    for a, H in ((70, 3.0), (92, 4.1), (114, 5.1), (136, 5.9)):
        for e in (1, -1):
            row = []
            for q, z in ((6.9, 0.2), (7.4, H * 0.3), (7.5, H * 0.55), (7.2, H * 0.8), (6.4 - 0.12 * (H > 5) * H, H * 0.97), (5.9 - 0.2 * (H > 5) * H, H * 0.99)):
                x, y = BL.arc(q, e * a, 0, 1)[0]
                row.append((x, y, z))
            c = BL.curve(row, 3)
            w = 0.24 + 0.03 * H
            r.tube(c, [w * f for f in (1.25, 1.1, 1.0, 0.98, 1, 1, 1, 1, 1, 0.98, 0.95, 0.9, 0.82, 0.7, 0.5, 0.12)], bone, 9)
            x, y = BL.arc(6.85, e * a, 0, 1)[0]
            butte(r, rng, x, y, 0.8, 0.95, ("rex_rock", "rex_sand"), 2, 8, 1.3)
    for x, y, q, H in ((1.75, 6.75, 0.85, 1.2), (-1.75, 6.75, 0.85, 1.4), (0, 6.75, 1.05, 0.95)):
        butte(r, rng, x, y, q, H, ("rex_rock", "rex_sand"), 2, 8, 1.1)
    r.loft([BL.oval(y, cz, hw, hh, 16, q) for y, cz, hw, hh, q in
            ((7.85, 2.9, 0.4, 0.35, 2.1), (7.72, 2.95, 0.95, 0.72, 2.2), (7.4, 3.05, 1.35, 0.98, 2.3), (7.0, 3.15, 1.45, 1.02, 2.5), (6.6, 2.95, 1.05, 0.85, 2.5), (6.1, 2.6, 0.85, 0.68, 2.7), (5.65, 2.45, 0.8, 0.6, 2.7), (5.4, 2.38, 0.55, 0.4, 2.5))], bone)
    r.loft([BL.oval(y, cz, hw, 0.2, 12, 2.6) for y, cz, hw in ((7.5, 1.95, 0.8), (7.2, 1.7, 1.1), (6.6, 1.35, 0.9), (5.9, 1.16, 0.75), (5.45, 1.12, 0.5))], bone)
    c = BL.curve([(-1.3, 7.3, 2.5), (-1.45, 7.35, 3.3), (-0.95, 7.4, 4.05), (0, 7.42, 4.25), (0.95, 7.4, 4.05), (1.45, 7.35, 3.3), (1.3, 7.3, 2.5)], 3)
    r.tube(c, [0.1] + [0.2] * (len(c) - 2) + [0.1], bone, 8)            # crest round the back of the skull
    r.tube([(0, 7.4, 4.2), (0, 7.85, 3.6), (0, 7.88, 2.9)], [0.2, 0.13, 0.14], bone, 8)
    for e in (1, -1):
        M = Matrix.Translation((e * 1.12, 6.58, 3.15)) @ V(e * 0.8, -1, 0.1).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        r.lathe([(0.56, -0.4), (0.58, 0.02), (0.46, 0.12), (0.38, -0.05), (0, -0.08)], 14, bone, M=M, caps=False)
        gp.lathe([(0.36, -0.07), (0.2, 0.02), (0, 0.05)], 12, "rex_glow", M=M)
        r.tube(BL.curve([(e * 0.35, 5.7, 3.0), (e * 0.55, 6.15, 3.4), (e * 1.05, 6.4, 3.95), (e * 1.6, 6.85, 3.8)], 3), [0.08, 0.14, 0.18, 0.2, 0.22, 0.24, 0.25, 0.24, 0.2, 0.12], bone, 8)
        for y, x, L in ((5.5, 0.28, 0.6), (5.68, 0.66, 0.85), (6.12, 0.78, 0.75)):
            fang(r, (e * x, y, 2.0), (e * 0.1, -0.05, -1), L, 0.17, "rex_tooth", (0, 0.14, 0))


def feather(parts, pts, w, nrm, t=0.05, prof=(0.45, 0.8, 1.0, 1.0, 0.86, 0.55, 0.05), cup=0.0, full=False):
    """A long soft blade along pts, facing nrm: a vane that is thickest along its shaft. Flames are made of it too.
    parts: ((kit, paint, to), ...), the share of the length up to which each paint goes, so that a tip can be of another colour. full: a rounder section."""
    n = len(prof) - 1
    c = BL.curve(pts, 6)
    pts = [c[round(i * (len(c) - 1) / n)] for i in range(n + 1)]
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        x = d.cross(Vector(nrm)).normalized()
        z = x.cross(d)
        h, q = w / 2 * prof[i], t * (0.5 + 0.5 * prof[i]) * (1 if i < n else 0.4)
        rows.append([p + x * h * u + z * (q * v - cup * w * abs(u) ** 2 * prof[i]) for u, v in (((1, 0), (0.45, 0.8), (-0.45, 0.8), (-1, 0), (-0.45, -0.8), (0.45, -0.8)) if full else ((1, 0), (0, 1), (-1, 0), (0, -1)))])
    a = 0
    for kit, key, to in parts:
        e = min(n, round(n * to))
        if e > a:
            kit.loft(rows[a:e + 1], key)
        a = e


FLAME = (0.55, 0.92, 1.0, 0.86, 0.62, 0.34, 0.03)


def phoenix(s):
    """Tier 33. Phoenix Fury: a bull of living fire with the wings, the beak and the train of a phoenix."""
    deep, red, orange, yellow, gold, claw, plum = ("phoenix_" + n for n in ("deep", "red", "orange", "yellow", "gold", "claw", "plum"))
    BL.base_bull(s, dict(metal=gold, metal2=plum, hide=red, hide2=gold, stud=gold, brow=deep, blanket=plum, saddle=plum, saddle2=gold,
                         grip=gold, tail=red, tuft=orange, gears=False, ears=False, ring=False, own_tail=True))
    s.kits["Jaw"] = BL.B.Kit("Jaw")                                    # it gets the lower half of a beak instead
    b, h, jw, tl = (s.part(n) for n in ("Body", "Head", "Jaw", "Tail"))
    gh, g2h, gt, g2t = (s.part(n) for n in ("GlowHead", "Glow2Head", "GlowTail", "Glow2Tail"))
    fire, light = "phoenix_fire", "phoenix_light"

    # Plumage: big feathers in layers, each lying over the root of the next
    def coat(k, rings, y, angles, L, w, key, lift=0.16, p=2.5):
        for a in angles:
            pts = [BL.on_trunk(y + L * f, a, o, rings, p) for f, o in ((0, 0.0), (0.35, 0.09), (0.7, lift), (1, lift + 0.03))]
            feather([(k, key, 1)], pts, w, BL.on_trunk(y + L / 2, a, 1, rings, p) - BL.on_trunk(y + L / 2, a, 0, rings, p), 0.06, (0.7, 0.95, 1.0, 0.8, 0.08), 0.14)
    for i, (y, key) in enumerate(((-1.5, orange), (-1.9, red), (-2.28, deep))):
        coat(b, TRUNK, y, [36 * j + 18 * (i % 2) for j in range(10)], 0.82, 0.98 - 0.08 * i, key, 0.2 + 0.05 * i)
    for i, (y, key) in enumerate(((2.15, orange), (1.75, red), (1.36, deep))):
        coat(b, TRUNK, y, [36 * j + 18 * (i % 2) for j in range(-3, 4)], 0.8, 0.9, key, 0.14 + 0.05 * i)

    # Feathered thighs, golden shanks and talons
    for sx in (1, -1):
        for y in (1.62, -1.45):
            for i, a in enumerate((-60, -20, 20, 60)):
                d = V(math.cos(math.radians(a)) * sx, math.sin(math.radians(a)), 0)
                p = V(sx * 0.88, y, 3.35)
                feather([(b, orange if i % 2 else red, 1)], [p + d * 0.52, p + d * 0.68 - V(0, 0, 0.5), p + d * 0.62 - V(0, 0, 1.12)], 0.66, d, 0.07, (0.7, 1, 0.95, 0.6, 0.06), 0.1)
            f = V(sx * 1.05, y - 0.05, 1.72)
            b.tube([f + V(0, 0.05, 0.55), f + V(0, 0, 0.05)], [0.24, 0.27], gold, 9)
            for a in (-38, 0, 38, 180):
                d = V(math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)
                L = 0.42 if a == 180 else 0.56
                b.tube([f + V(0, 0, 0.06), f + d * L * 0.6 + V(0, 0, 0.14), f + d * L + V(0, 0, -0.04)], [0.17, 0.17, 0.13], gold, 7)
                fang(b, f + d * L - V(0, 0, 0.02), d + V(0, 0, -0.9), 0.42, 0.12, claw, -d * 0.12)

    # Beak: gold, hooked, deep enough to take in the muzzle
    h.loft([BL.oval(y, cz, hw, hh, 16, p) for y, cz, hw, hh, p in ((-4.02, 4.2, 0.72, 0.56, 2.6), (-4.4, 4.16, 0.7, 0.52, 2.5), (-4.8, 4.14, 0.62, 0.48, 2.3), (-5.02, 4.12, 0.5, 0.45, 2.1))]
           + [[V(math.cos(TAU * (i + 0.5) / 16) * w, y + math.sin(TAU * (i + 0.5) / 16) * dy, z + math.sin(TAU * (i + 0.5) / 16) * dz) for i in range(16)]
              for y, z, w, dy, dz in ((-5.2, 4.0, 0.36, -0.1, 0.36), (-5.3, 3.78, 0.22, -0.15, 0.24), (-5.3, 3.52, 0.11, -0.1, 0.1), (-5.22, 3.3, 0.02, -0.02, 0.02))], gold)
    h.loft([BL.oval(y, cz, hw, hh, 16, 2.6) for y, cz, hw, hh in ((-3.98, 4.2, 0.72, 0.56), (-4.06, 4.19, 0.8, 0.63), (-4.3, 4.18, 0.77, 0.59), (-4.4, 4.17, 0.68, 0.5))], orange)    # cere
    for sx in (1, -1):
        M = Matrix.Translation((sx * 0.555, -4.86, 4.24)) @ V(sx * 0.9, -0.55, 0.25).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        h.lathe([(0.16, -0.12), (0.17, 0.04), (0.11, 0.07), (0.1, -0.02)], 10, gold, M=M, closed=True)
        h.lathe([(0.12, 0.02), (0, 0.03)], 10, "socket", M=M)
        h.tube(BL.curve([(sx * 0.42, -5.0, 3.78), (sx * 0.68, -4.5, 3.74), (sx * 0.8, -3.95, 3.8), (sx * 0.84, -3.5, 3.95)], 3), [0.03, 0.06, 0.08, 0.09, 0.09, 0.09, 0.08, 0.07, 0.05, 0.02], yellow, 6)
    jw.loft([BL.oval(y, z, w, hh, 14, 2.4) for y, z, w, hh in ((-3.1, 3.6, 0.5, 0.2), (-3.7, 3.52, 0.62, 0.22), (-4.3, 3.46, 0.56, 0.2), (-4.75, 3.46, 0.38, 0.15), (-4.98, 3.52, 0.12, 0.06))], gold)

    # Cheeks and a crest of flame, low enough to look over
    skull = lambda y, a, o: BL.on_trunk(y, a, o, SKULL, 2.7)
    for sx in (1, -1):
        for a, key, L in ((112, orange, 1.15), (84, red, 1.3), (56, deep, 1.15)):
            feather([(h, key, 1)], [skull(-3.42, sx * a, -0.02), skull(-3.05, sx * a, 0.16), skull(-2.6, sx * a, 0.3) + V(sx * 0.1, 0, 0), skull(-2.4, sx * a, 0.36) + V(sx * 0.28, (L - 0.9), 0.05)],
                    0.62, skull(-3, sx * a, 1) - skull(-3, sx * a, 0), 0.08, (0.6, 0.95, 1, 0.75, 0.05), 0.1)
    for x, L, up in ((0, 1.75, 0.62), (0.3, 1.6, 0.5), (-0.3, 1.6, 0.5), (0.56, 1.35, 0.35), (-0.56, 1.35, 0.35)):
        p = V(x, -3.35 + abs(x) * 0.5, 5.1 - abs(x) * 0.12)
        feather([(h, red if x == 0 or abs(x) > 0.5 else orange, 0.5), (gh, fire, 0.76), (g2h, light, 1)], [p, p + V(x * 0.25, L * 0.36, up * 0.75), p + V(x * 0.5, L * 0.72, up * 0.8), p + V(x * 0.9, L, up * 1.25)],
                0.44, (x, 0, 1), 0.13, FLAME, 0, True)
    pts = [(0.6, -2.95, 4.98), (1.4, -2.95, 5.02), (2.15, -3.05, 5.5), (2.5, -3.05, 6.3), (2.2, -2.9, 7.2)]
    for sx in (1, -1):                                                 # horns: gold, burning at the ends
        c = BL.curve([(x * sx, y, z) for x, y, z in pts], 5)
        rad = [0.36 * (1 - 0.55 * i / 20) for i in range(21)]
        h.tube(c[:14], rad[:14], gold, 11)
        h.lathe([(0.3, -0.12), (0.34, 0), (0.3, 0.12)], 11, plum, M=Matrix.Translation(c[13]) @ (c[14] - c[12]).to_track_quat("Z", "Y").to_matrix().to_4x4())
        for off, w, L, kit, key in ((0.0, 0.62, 1.0, gh, fire), (-0.12, 0.34, 0.72, g2h, light)):
            q = [c[13], c[15], c[18], c[20], c[20] + V(sx * -0.1, 0.1, 0.55)]
            q = [c[13] + (p - c[13]) * L + V(0, off, 0) for p in q]
            feather([(kit, key, 1)], q, w, (0, -1, 0), 0.17, (0.7, 1, 0.95, 0.75, 0.5, 0.26, 0.03), 0, True)

    # Wings: shoulder, elbow, wrist; nine primaries from the hand, eight secondaries from the forearm, coverts over their roots
    for sx, name in ((1, "WingL"), (-1, "WingR")):
        k, gk = s.part(name), s.part("Glow2" + name)
        S, E, W, H = V(0.95, 1.5, 4.3), V(2.0, 2.2, 4.95), V(2.6, 1.95, 6.7), V(3.0, 2.05, 7.65)
        m = lambda p: V(p.x * sx, p.y, p.z)
        def quill(root, ang, L, w, parts, dy, bend=0.22, prof=(0.4, 0.72, 0.95, 1.0, 0.92, 0.66, 0.06), t=0.05):
            d = V(math.cos(math.radians(ang)), 0, math.sin(math.radians(ang)))
            p = lambda f: root + V(0, dy, 0) + d * L * f + V(0.1 * f * f, 0.32 * f * f, -bend * f * f) * L * 0.5
            while math.hypot(p(1).x, p(1).y) > 6.2 or p(1).z > 10.7:
                L *= 0.98
            feather(parts, [m(p(f)) for f in (0, 0.33, 0.67, 1)], w, (-0.25 * sx, -1, 0.1), t, prof, 0.08)
        k.tube([m(p) for p in BL.curve([S - V(0.25, 0.05, 0.05), S.lerp(E, 0.5) - V(0, 0, 0.08), E, E.lerp(W, 0.5) + V(0.12, 0, 0), W, H, H + V(0.2, 0.05, 0.35)], 3)],
               [0.36, 0.42, 0.45, 0.45, 0.43, 0.41, 0.4, 0.39, 0.37, 0.35, 0.33, 0.31, 0.29, 0.26, 0.23, 0.2, 0.16, 0.11, 0.05], deep, 10)
        for i in range(8):
            f = i / 7
            quill(W.lerp(H, 0.05 + 0.95 * f), -20 + 100 * f, 3.45 - 0.5 * abs(f - 0.55), 0.74, [(k, orange, 0.68), (gk, light, 1)], 0.1 - 0.024 * i, 0.3 - 0.3 * f)
        for i in range(7):
            f = i / 6
            quill(E.lerp(W, f * 0.95), -86 + 62 * f, 1.9 + 1.2 * f, 0.74, [(k, orange, 0.72), (gk, light, 1)], 0.3 - 0.026 * i)
        for i in range(3):
            quill(S.lerp(E, 0.45 + 0.27 * i), -100 + 7 * i, 1.35 + 0.22 * i, 0.62, [(k, orange, 0.7), (gk, light, 1)], 0.3 - 0.02 * i)
        for face in (-1, 1):                                            # coverts, on both sides of the wing
            for i in range(3):
                quill(S.lerp(E, 0.3 + 0.3 * i), -98 + 6 * i, 0.95, 0.72, [(k, deep if i % 2 else red, 1)], 0.05 + face * (0.34 - 0.02 * i), 0.1, (0.7, 0.95, 1, 0.8, 0.1), 0.06)
            for i in range(8):
                f = i / 7
                root = E.lerp(W, f * 1.7) if f < 0.588 else W.lerp(H, (f - 0.588) / 0.412)
                a = -84 + 66 * f * 1.7 if f < 0.588 else -18 + 84 * (f - 0.588) / 0.412
                quill(root, a, 1.4 + 0.3 * f, 0.72, [(k, red, 1)], 0.1 + face * 0.17 - 0.012 * i, 0.15, (0.6, 0.9, 1, 1, 0.9, 0.62, 0.08))
                if i < 7 and face < 0:
                    quill(root, a + 6, 0.86, 0.72, [(k, deep, 1)], 0.05 + face * 0.3 - 0.01 * i, 0.1, (0.7, 0.95, 1, 0.8, 0.1), 0.06)

    # The train: seven long plumes that rise, spread and curl over, each ending in a flame
    for i, (a, H, L) in enumerate(((-48, 2.4, 2.7), (48, 2.4, 2.7), (-32, 3.8, 3.0), (32, 3.8, 3.0), (-16, 5.1, 3.1), (16, 5.1, 3.1), (0, 6.1, 3.0))):
        u = V(math.sin(math.radians(a)), math.cos(math.radians(a)), 0)
        p = V(0, 2.5, 3.95 + 0.03 * i)
        pts = [p, p + u * L * 0.4 + V(0, 0, H * 0.08), p + u * L * 0.8 + V(0, 0, H * 0.36), p + u * L * 0.96 + V(0, 0, H * 0.72), p + u * L * 1.02 + V(u.x * 1.5, 0, H)]
        feather([(tl, deep if i % 4 > 1 else red, 0.4), (tl, orange, 0.62), (gt, fire, 0.8), (g2t, light, 1)], pts, 0.76, V(u.x, u.y, 0) * -1 + V(0, 0, 0.9), 0.09, (0.3, 0.36, 0.42, 0.5, 0.6, 0.78, 0.98, 1.0, 0.8, 0.45, 0.03), 0.05)

    # Mat: a nest of dark twigs round a floor of flame
    k = BL.mat(s, "phoenix_twig", "phoenix_ash")
    gp, g2p = s.part("GlowPad"), s.part("Glow2Pad")
    for i in range(12):
        a0, q = 360 / 12 * i, (i % 2) * 2 - 1
        pts = []
        for j in range(8):
            f = j / 7
            x, y = BL.arc(6.08 + q * 0.42 * math.cos(f * math.pi), a0 + 62 * f, 0, 1)[0]
            pts.append((x, y, 0.5 + 0.24 * math.sin(f * math.pi) + 0.05 * (i % 3)))
        k.tube(pts, [0.08, 0.15, 0.19, 0.2, 0.2, 0.18, 0.14, 0.05], "phoenix_twig" if i % 3 else "phoenix_claw", 6)
    for i in range(8):
        def tongue(kit, key, r0, r1, w, z, sw):
            pts = []
            for f in (0, 0.33, 0.67, 1):
                x, y = BL.arc(r0 + (r1 - r0) * f, 45 * i + sw * f * f - 8, 0, 1)[0]
                pts.append((x, y, z))
            feather([(kit, key, 1)], pts, w, (0, 0, 1), 0.05, (0.7, 0.95, 1, 0.9, 0.68, 0.38, 0.03))
        tongue(gp, fire, 1.95, 5.25 if i % 2 else 4.5, 1.15, 0.47, 34)
        tongue(g2p, light, 1.95, 4.0 if i % 2 else 3.5, 0.55, 0.52, 26)

    # Fence: flames that curl up out of black glass, and at the back the egg it will rise from again
    r = s.part("Ring")
    def blaze(a, H, q, inner=True):
        """A flame of three tongues, tangent to the ring, leaning to the side q."""
        x, y = BL.arc(6.7, a, 0, 1)[0]
        d = V(x, y, 0).normalized()
        c, tn = V(x, y, 0), V(-d.y, d.x, 0) * q
        def lick(kit, key, off, h, w, curl, out, t):
            p = c + tn * off + d * out
            feather([(kit, key, 1)], [p - V(0, 0, 0.1), p + tn * -0.15 * h + V(0, 0, h * 0.28), p + tn * -0.05 * h + V(0, 0, h * 0.58), p + tn * curl * 0.8 * h + V(0, 0, h * 0.82), p + tn * curl * h * 0.95 + V(0, 0, h)], w, -d, t, FLAME, 0, True)
        lick(r, red, 0.0, H, H * 0.34, 0.26, 0.2, 0.3)
        lick(r, orange, 0.55, H * 0.68, H * 0.24, 0.3, 0.05, 0.26)
        lick(r, orange, -0.55, H * 0.52, H * 0.22, 0.16, 0.05, 0.26)
        lick(r, yellow, -0.05, H * 0.56, H * 0.17, 0.2, 0.52, 0.2)
        lick(gp, fire, 0.05, H * 0.66, H * 0.2, 0.18, -0.16, 0.24)
        lick(g2p, light, 0.05, H * 0.4, H * 0.12, 0.14, -0.34, 0.2)
    def glass(a, H, w):
        for off, f, l in ((0, 1, 0.1), (4.5, 0.62, 0.3), (-4.5, 0.5, -0.34)):
            x, y = BL.arc(6.73, a + off, 0, 1)[0]
            d = V(x, y, 0).normalized()
            BL.shard(r, (x, y, -0.05), V(0, 0, 1) + V(-d.y, d.x, 0) * l + d * 0.06, H * f, w * (0.6 + 0.4 * f), "phoenix_obsidian", 5)
    for a, H in ((74, 2.6), (106, 3.7), (138, 4.9)):
        for q in (1, -1):
            blaze(a * q, H, q)
            glass((a + 16) * q, H * 0.72, 0.5)
    glass(63, 1.5, 0.45)
    glass(-63, 1.5, 0.45)
    c = V(0, 6.94, 1.95)
    r.lathe([(1.0, 0.0), (1.05, 0.35), (0.8, 0.75), (0.55, 0.9)], 9, "phoenix_obsidian", at=(0, 6.9, 0))
    egg = [(math.sin(math.pi * i / 12) * (1.0 - 0.13 * math.cos(math.pi * i / 12) * -1 * -1), -math.cos(math.pi * i / 12) * 1.32) for i in range(13)]
    egg[0], egg[-1] = (0, -1.32), (0, 1.32)
    r.lathe(egg[:5], 18, orange, at=c, caps=False)
    r.lathe(egg[4:], 18, yellow, at=c, caps=False)
    for i in range(6):                                                # fire painted up the shell
        M = Matrix.Translation(c) @ Matrix.Rotation(TAU * i / 6, 4, "Z")
        def shell(z, o):
            j = (math.acos(max(-1, min(1, -z / 1.32))) / math.pi) * 12
            e = min(11, int(j))
            return egg[e][0] + (egg[e + 1][0] - egg[e][0]) * (j - e) + o
        feather([(gp if i % 2 else r, fire if i % 2 else red, 1)], [M @ V(shell(z, 0.02), sw, z) for z, sw in ((-0.75, 0), (-0.2, -0.06), (0.3, 0.05), (0.85 if i % 2 else 0.6, 0.16))], 0.82, M.to_3x3() @ V(1, 0, 0.1), 0.05, FLAME)
    for x, H, curl in ((-1.35, 4.6, -1), (1.35, 4.6, 1), (0, 6.0, 1)):
        p = V(x, 7.15 if x else 7.48, 0)
        for kit, key, f, w, y, t in ((r, red if x else deep, 1, 0.3, 0, 0.26), (gp, fire, 0.74, 0.17, -0.24, 0.2)):
            feather([(kit, key, 1)], [p + V(0, y, 0), p + V(curl * 0.25, y, H * f * 0.3), p + V(curl * -0.1, y, H * f * 0.62), p + V(curl * 0.36, y, H * f * 0.84), p + V(curl * 0.4, y, H * f)], H * w, (0, -1, 0), t, FLAME, 0, True)


LOOKS = {"Colossus": colossus, "Rex": rex, "Phoenix": phoenix}
