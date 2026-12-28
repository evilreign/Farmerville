"""Mine Entrance and Gem Tunnels: Maverick, Drill, Geode."""
import math

import bmesh
from mathutils import Matrix, Vector

from bull_w2 import BL

V, TAU, sol, pl = BL.V, math.tau, BL.sol, BL.pl
on_trunk, on_skull = BL.on_trunk, lambda y, a, out=0.0: BL.on_trunk(y, a, out, BL.SKULL, 2.7)

PAINTS = {
    "maverick_iron": sol((58, 66, 82), (96, 108, 126), 0.7), "maverick_iron_l": sol((112, 122, 138), (166, 176, 190), 0.6),
    "maverick_dark": sol((36, 38, 48), (62, 66, 80), 0.6), "maverick_red": sol((158, 62, 42), (208, 98, 66), 0.6),
    "maverick_wood": pl((150, 100, 60), (200, 146, 92), (92, 58, 38), 0.42, "h", 0.9), "maverick_post": sol((128, 84, 54), (180, 126, 80), 1.1),
    "maverick_post_l": sol((166, 116, 72), (212, 160, 106), 1.1), "maverick_gold": sol((226, 156, 36), (255, 220, 96), 0.7),
    "maverick_dirt": sol((156, 118, 82), (196, 156, 112), 0.45), "maverick_rock": sol((112, 92, 88), (170, 144, 128), 0.8),
    "drill_yel": sol((232, 148, 26), (255, 194, 62), 0.6), "drill_org": sol((206, 92, 28), (244, 134, 50), 0.6),
    "drill_black": sol((38, 38, 46), (66, 68, 80), 0.7), "drill_iron": sol((78, 86, 102), (120, 130, 148), 0.7),
    "drill_steel": sol((160, 170, 184), (226, 234, 242), 0.5), "drill_rock": sol((104, 88, 90), (160, 138, 130), 0.8),
    "drill_rock_d": sol((72, 60, 66), (112, 96, 98), 0.8), "drill_rock_l": sol((146, 124, 114), (196, 172, 154), 0.7), "drill_hole": sol((22, 18, 26), (44, 36, 46), 0.5),
    "drill_glow": sol((255, 170, 40), (255, 200, 90), 0.3), "drill_hot": sol((255, 80, 20), (255, 120, 50), 0.3),
    "geode_rock": sol((104, 104, 120), (156, 156, 172), 0.8), "geode_rock_d": sol((62, 62, 80), (98, 98, 118), 0.8), "geode_rock_l": sol((146, 146, 160), (196, 196, 206), 0.7),
    "geode_white": sol((226, 218, 238), (255, 252, 255), 0.5), "geode_lilac": sol((176, 132, 222), (212, 178, 246), 0.5),
    "geode_vio": sol((118, 52, 196), (170, 98, 238), 0.6), "geode_vio_d": sol((70, 28, 134), (108, 54, 182), 0.6), "geode_vio_l": sol((166, 104, 236), (212, 164, 255), 0.6),
    "geode_gold": sol((214, 152, 50), (255, 216, 110), 0.6), "geode_cloth": sol((58, 30, 104), (92, 54, 148), 0.6),
    "geode_glow": sol((176, 84, 255), (200, 130, 255), 0.3), "geode_pale": sol((255, 214, 246), (255, 236, 252), 0.3),
    "maverick_brass": sol((190, 136, 52), (244, 200, 106), 0.6), "maverick_glow": sol((255, 206, 110), (255, 226, 150), 0.3),
}
GLOWS = ("maverick_glow", "drill_glow", "drill_hot", "geode_glow", "geode_pale")
SHINE = {"Maverick": ((255, 200, 84), (255, 150, 50)), "Drill": ((255, 176, 40), (255, 84, 24)), "Geode": ((136, 60, 255), (255, 190, 238))}


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def aim(at, d, up="Y"):
    """A frame at `at` whose z looks along d."""
    return Matrix.Translation(at) @ Vector(d).normalized().to_track_quat("Z", up).to_matrix().to_4x4()


def B_frame(at, x, y, z):
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = at
    return m


def outward(x, y, z=0.0, turn=0.0):
    """A frame on the fence: x runs along it, y points away from the bull."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.atan2(y, x) - math.pi / 2 + turn, 4, "Z")


def sweep(k, pts, sizes, key, up=(0, 0, 1), n=12, p=2.6, caps=True):
    """A bent bar: (half width, half height) at every point; `up` is the way its height points."""
    pts, rows, m = [Vector(q) for q in pts], [], len(pts) - 1
    for i, q in enumerate(pts):
        d = (pts[min(i + 1, m)] - pts[max(i - 1, 0)]).normalized()
        u = Vector(up[i] if isinstance(up, list) else up)
        u = (u - d * u.dot(d)).normalized()
        a, (w, h) = u.cross(d), sizes[i]
        row = []
        for j in range(n):
            t = TAU * (j + 0.5) / n
            c, s = math.cos(t), math.sin(t)
            row.append(q + a * math.copysign(abs(c) ** (2 / p), c) * w + u * math.copysign(abs(s) ** (2 / p), s) * h)
        rows.append(row)
    k.loft(rows, key, caps=caps)


def ease(vals, n):
    """n + 1 values, evenly read off a short list."""
    out = []
    for i in range(n + 1):
        t = i / n * (len(vals) - 1)
        j = min(int(t), len(vals) - 2)
        a, b = vals[j], vals[j + 1]
        out.append(tuple(x + (y - x) * (t - j) for x, y in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * (t - j))
    return out


def hull(k, pts, key, M, bevel=0.0):
    """The convex solid round some points."""
    tmp = bmesh.new()
    for p in pts:
        tmp.verts.new(p)
    res = bmesh.ops.convex_hull(tmp, input=tmp.verts[:])
    bmesh.ops.delete(tmp, geom=[v for v in set(res["geom_interior"]) | set(res["geom_unused"]) if isinstance(v, bmesh.types.BMVert)], context="VERTS")
    bmesh.ops.dissolve_limit(tmp, angle_limit=0.16, verts=tmp.verts[:], edges=tmp.edges[:])
    if bevel:
        bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=bevel, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    new = {v: k.bm.verts.new(M @ v.co) for v in tmp.verts}
    idx = k.mi(key)
    for f in tmp.faces:
        k.bm.faces.new([new[v] for v in f.verts]).material_index = idx
    tmp.free()


def lump(k, rng, at, size, key, n=15, M=None, bevel=0.0):
    """A boulder or a nugget: the hull of n points spread evenly over an egg, so it has a few big faces."""
    pts, r0 = [], rng.uniform(0, TAU)
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a, q, f = r0 + i * 2.39996 + rng.uniform(-0.3, 0.3), math.sqrt(1 - z * z), rng.uniform(0.88, 1.08)
        pts.append((math.cos(a) * q * f * size[0], math.sin(a) * q * f * size[1], z * f * size[2]))
    hull(k, pts, key, Matrix.Translation(at) @ (M or Matrix.Identity(4)), bevel)


def crag(k, rng, at, size, key, yaw=0.0, bevel=0.1):
    """A block of broken rock standing on the ground: square-shouldered, a little narrower at the top, which slopes."""
    w, d, h = size
    pts, slope = [], rng.uniform(-0.12, 0.12)
    for z, q in ((0.0, 1.0), (rng.uniform(0.45, 0.62), 1.02), (0.92, 0.84), (1.0, 0.55)):
        for i in range(6):
            a = TAU * (i + 0.5) / 6 + rng.uniform(-0.22, 0.22)
            c, s = math.cos(a), math.sin(a)
            x = math.copysign(abs(c) ** 0.6, c) * w * q * rng.uniform(0.9, 1.06)
            pts.append((x, math.copysign(abs(s) ** 0.6, s) * d * q * rng.uniform(0.9, 1.04), h * min(1.0, z * (1 + slope * x / w * (z > 0.8)))))
    hull(k, pts, key, Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z"), bevel)


def band(k, pts, w, z0, z1, key):
    """A flat strip along a path on the mat; w may change along it."""
    pts, m = [Vector(p) for p in pts], len(pts) - 1
    w = w if isinstance(w, list) else [w] * (m + 1)
    rows = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, m)] - pts[max(i - 1, 0)]
        n = V(-d.y, d.x, 0).normalized() * w[i]
        rows.append([V(p.x - n.x, p.y - n.y, z0), V(p.x + n.x, p.y + n.y, z0), V(p.x + n.x * 0.9, p.y + n.y * 0.9, z1), V(p.x - n.x * 0.9, p.y - n.y * 0.9, z1)])
    k.loft(rows, key)


# ---------------------------------------------------------------------------
# 19. Maverick
# ---------------------------------------------------------------------------
def lantern(r, g, at, u=1.0):
    """A miner's lantern hanging from `at`."""
    at = Vector(at) - V(0, 0, 1.56 * u)
    q = lambda prof: [(a * u, b * u) for a, b in prof]
    r.lathe(q([(0.4, 0), (0.44, 0.1), (0.3, 0.24)]), 10, "maverick_dark", at=at)
    g.lathe(q([(0.27, 0.2), (0.35, 0.45), (0.35, 0.72), (0.26, 0.94)]), 10, "maverick_glow", at=at)
    for i in range(4):
        d = V(math.cos(TAU * i / 4 + 0.785), math.sin(TAU * i / 4 + 0.785), 0)
        r.tube([at + (d * a + V(0, 0, b)) * u for a, b in ((0.36, 0.16), (0.4, 0.58), (0.34, 0.98))], 0.04 * u, "maverick_dark", 5)
    r.lathe(q([(0.42, 0.9), (0.46, 0.98), (0.26, 1.18), (0.13, 1.24), (0.12, 1.34), (0, 1.38)]), 10, "maverick_brass", at=at)
    r.tube([at + V(math.cos(math.pi * i / 6) * 0.17, 0, 1.28 + math.sin(math.pi * i / 6) * 0.28) * u for i in range(7)], 0.04 * u, "maverick_dark", 5)


def wheel(k, c, r, sx):
    """A spoked rail wheel, its flange towards the bull."""
    M = Matrix.Translation(c) @ Matrix.Rotation(sx * math.pi / 2, 4, "Y")
    k.lathe([(r * 0.74, -0.13), (r * 1.1, -0.13), (r * 1.12, -0.04), (r * 0.98, 0.0), (r * 0.95, 0.17), (r * 0.76, 0.17)], 24, "maverick_red", M=M, closed=True)
    for i in range(6):
        d = V(math.cos(TAU * i / 6), math.sin(TAU * i / 6), 0)
        k.beam(M @ (d * r * 0.2), M @ (d * r * 0.82), r * 0.2, 0.13, M.to_3x3() @ V(0, 0, 1), "maverick_red", 0.03)
    k.lathe([(r * 0.34, -0.16), (r * 0.34, 0.2), (r * 0.24, 0.3), (0, 0.32)], 12, "maverick_iron_l", M=M)


def tub_wall(a, t):
    """The cart's side: a is the angle round it from the front, t = 0 at the sill and 1 at the rim. It dips under the neck and at the saddle."""
    s, c = math.sin(a), -math.cos(a)
    sx, cy = math.copysign(abs(s) ** 0.42, s), math.copysign(abs(c) ** 0.42, c)
    y = 0.22 + cy * (2.64 if cy < 0 else 2.52)
    lobe = min(1.0, abs(y - 0.25) / 1.05) ** 1.6                          # 0 at the saddle, 1 at chest and haunch
    top = 2.92 + 1.55 * lobe + (0.12 if y > 0 else 0)
    if y < -1.2:                                                          # room for the neck to nod
        top -= 1.15 * max(0.0, 1 - abs(sx) / 0.86) ** 0.6
    w = 1.05 + 0.4 * lobe
    flare = 0.36 * lobe * t
    return V(sx * (w + flare), y + cy * (0.16 if cy < 0 else 0.42) * t * min(1, lobe + 0.2), 2.42 + (top - 2.42) * t)


def maverick(s):
    """Tier 19. Minecart Maverick: an ore cart that would not stay on its rails."""
    BL.base_bull(s, dict(metal="maverick_dark", metal2="maverick_red", hide="maverick_iron", hide2="maverick_iron_l", stud="maverick_brass", brow="maverick_red",
                         blanket="maverick_red", saddle="leather", saddle2="saddle_d", grip="maverick_post", tail="maverick_dark", tuft="maverick_dark",
                         gears=False, own_tail=True))
    b, h, gb, gh, gp, tl = (s.part(n) for n in ("Body", "Head", "GlowBody", "GlowHead", "GlowPad", "Tail"))
    N = 40
    angs = [TAU * (i + 0.5) / N for i in range(N)]
    out = [[tub_wall(a, t) for a in angs] for t in (0.0, 0.3, 0.65, 1.0)]    # planks outside, dark inside
    b.loft(out, "maverick_wood", caps=False)
    inner = lambda t, d: [V(p.x * (1 - d), 0.22 + (p.y - 0.22) * (1 - d * 0.6), p.z) for p in (tub_wall(a, t) for a in angs)]
    b.loft([out[-1], inner(1.0, 0.09), inner(0.72, 0.1), inner(0.7, 0.5)], "maverick_dark", caps=False)
    b.tube([tub_wall(a, 1.0) for a in angs], 0.115, "maverick_red", 7, closed=True)
    b.tube([tub_wall(a, 0.0) for a in angs], 0.13, "maverick_dark", 6, closed=True)
    for sx in (1, -1):
        for a in (22, 58, 122, 158):                                      # iron straps up the corners, one big bolt on each
            row = [tub_wall(math.radians(a), t) for t in (0, 0.3, 0.65, 1.0)]
            row = [V(p.x * sx, p.y, p.z) for p in row]
            nrm = V(sx * math.sin(math.radians(a)), -math.cos(math.radians(a)), 0.15).normalized()
            sweep(b, [p + nrm * 0.03 for p in row], [(0.15, 0.06)] * 4, "maverick_iron_l", nrm, 8, 5)
            BL.dot(b, row[2] + nrm * 0.1, 0.1, "maverick_brass", 8)
        b.beam((sx * 1.05, -1.9, 2.36), (sx * 1.05, 2.2, 2.36), 0.26, 0.24, (0, 0, 1), "maverick_dark", 0.05)    # chassis
        wheel(b, V(sx * 1.78, 1.7, 2.45), 1.02, sx)
        wheel(b, V(sx * 1.74, -1.55, 2.34), 0.84, sx)
    for y, z in ((1.7, 2.45), (-1.55, 2.34)):
        b.tube([(-1.6, y, z), (1.6, y, z)], 0.17, "maverick_dark", 8)
    for at, q, key in (((0.1, 2.05, 4.95), (0.74, 0.62, 0.62), "maverick_gold"), ((-0.86, 1.95, 4.55), (0.55, 0.5, 0.48), "maverick_rock"),
                       ((0.95, 2.1, 4.55), (0.5, 0.52, 0.44), "maverick_gold"), ((-0.35, 2.7, 4.6), (0.6, 0.42, 0.46), "maverick_gold"), ((0.55, 2.75, 4.45), (0.5, 0.36, 0.4), "maverick_rock")):
        lump(b, s.rng, at, q, key, 16, bevel=0.05)                         # today's load
    for sx in (1, -1):                                                    # a lantern swinging from a crook on each haunch
        crook = BL.curve([(sx * 1.62, 2.42, 3.3), (sx * 1.8, 2.6, 4.8), (sx * 1.95, 2.8, 6.3), (sx * 2.35, 2.95, 7.25), (sx * 3.0, 3.0, 7.3), (sx * 3.25, 3.0, 6.85)], 4)
        b.tube(crook, ease([0.15, 0.13, 0.12, 0.1, 0.08], len(crook) - 1), "maverick_iron_l", 8)
        b.lathe([(0.24, -0.14), (0.28, 0), (0.24, 0.14)], 10, "maverick_red", at=(sx * 1.74, 2.53, 4.3))
        lantern(b, gb, (sx * 3.25, 3.0, 6.95), 0.95)

    # The head: a lamp on a strap, and a pickaxe for horns
    BL.shell(h, BL.SKULL, -3.42, -3.12, "leather", 0.07, 2, 2.7)
    M = Matrix.Translation((0, -3.52, 5.42)) @ Matrix.Rotation(math.pi / 2 - 0.1, 4, "X")
    h.lathe([(0.0, -0.44), (0.24, -0.42), (0.34, -0.2), (0.46, 0.02), (0.5, 0.3), (0.42, 0.32), (0.36, 0.12)], 16, "maverick_brass", M=M)
    gh.lathe([(0.41, 0.2), (0.3, 0.3), (0, 0.35)], 16, "maverick_glow", M=M)
    h.box((0.5, 0.5, 0.3), (0, -3.36, 5.08), "maverick_dark", 0.06)
    for sx in (1, -1):
        m = lambda pts: [V(x * sx, y, z) for x, y, z in pts]
        h.tube(BL.curve(m([(0.5, -2.95, 4.9), (1.1, -2.97, 5.08), (1.8, -3.02, 5.36)]), 3), ease([0.33, 0.27, 0.29], 6), "maverick_post_l", 10)
        c = BL.curve(m([(1.6, -3.0, 5.27), (2.2, -3.12, 5.55), (2.85, -3.4, 6.08), (3.2, -3.75, 6.85), (3.15, -4.05, 7.6)]), 4)
        n = len(c) - 1
        size = ease([(0.26, 0.28), (0.25, 0.3), (0.2, 0.25), (0.13, 0.17), (0.015, 0.02)], n)
        side = V(sx * -0.55, -0.1, 0.83)
        j = n - 5
        sweep(h, c[:j + 1], size[:j + 1], "maverick_iron_l", side, 10, 4)
        sweep(h, c[j:], [(a * 1.06, q * 1.06) for a, q in size[j:]], "steel_l", side, 10, 4)
        d = (c[1] - c[0]).normalized()
        for t, q in ((0.05, 0.38), (-0.95, 0.38)):
            h.lathe([(q * 0.9, -0.12), (q, -0.07), (q, 0.07), (q * 0.9, 0.12)], 12, "maverick_dark", M=aim(c[0] + d * t, d))

    # The tail: five links of heavy chain and a hook
    P = [V(0, 2.95, 4.0), V(0, 3.42, 3.98), V(0, 3.78, 3.66), V(0, 3.96, 3.2), V(0, 4.02, 2.72)]
    tl.lathe([(0.3, -0.25), (0.34, 0.0), (0.2, 0.16)], 10, "maverick_red", M=aim((0, 2.78, 3.98), (0, 1, 0)))
    for i, c in enumerate(P):
        d = (P[min(i + 1, 4)] - P[max(i - 1, 0)]).normalized()
        u = V(1, 0, 0) if i % 2 else d.cross(V(1, 0, 0))
        ring = [c + d * (math.copysign(0.13, math.cos(t)) + math.cos(t) * 0.18) + u * math.sin(t) * 0.18 for t in [TAU * (j + 0.5) / 12 for j in range(12)]]
        tl.tube(ring, 0.075, "maverick_iron_l", 6, closed=True)
    hook = BL.curve([(0, 4.02, 2.45), (0, 4.02, 2.1), (0, 3.78, 1.72), (0, 3.95, 1.32), (0, 4.4, 1.36), (0, 4.52, 1.8)], 3)
    tl.tube(hook, ease([0.12, 0.13, 0.17, 0.18, 0.13, 0.02], len(hook) - 1), "maverick_red", 9)

    # The mat: packed earth, and the track that comes in at the front and runs round to the buffer stop
    BL.mat(s, "maverick_post", "maverick_dirt", None)
    p = s.part("Pad")
    for i in range(10):                                                   # iron straps on the timber rim
        a = TAU * (i + 0.5) / 10
        M = Matrix.Rotation(a, 4, "Z")
        sweep(p, [M @ V(x, 0, z) for x, z in ((6.5, 0.08), (6.56, 0.3), (6.4, 0.6), (6.0, 0.73), (5.62, 0.58))], [(0.2, 0.05)] * 5, "maverick_dark", [M @ V(*q) for q in ((1, 0, 0), (1, 0, 0.3), (0.6, 0, 1), (0, 0, 1), (-0.5, 0, 1))], 8, 5)
    way = BL.curve([(5.4, -4.5, 0), (3.6, -4.55, 0), (1.5, -4.5, 0), (-0.8, -4.25, 0), (-3.0, -3.0, 0), (-4.05, -0.7, 0), (-3.75, 1.7, 0), (-2.2, 3.7, 0), (-0.5, 4.7, 0), (0.0, 5.3, 0)], 6)
    m, side = len(way) - 1, []
    for i, q in enumerate(way):
        d = way[min(i + 1, m)] - way[max(i - 1, 0)]
        side.append(V(-d.y, d.x, 0).normalized())
    for i in range(4, m, 3):
        d = V(side[i].y, -side[i].x, 0)
        p.beam(way[i] - side[i] * 1.0 + V(0, 0, 0.47), way[i] + side[i] * 1.0 + V(0, 0, 0.47), 0.36, 0.12, (0, 0, 1), "maverick_post_l", 0.03)
    for e in (-0.62, 0.62):
        p.tube([w + V(0, 0, 0.6) for w in (q + n * e for q, n in zip(way, side)) if w.length < 5.72], 0.1, "maverick_iron_l", 6)

    # The fence: a gallery of mine timbers, tallest at the back
    r = s.part("Ring")
    for a, w, H, q in ((180, 2.45, 5.4, 0.62), (130, 1.75, 4.2, 0.52), (230, 1.75, 4.2, 0.52), (84, 1.45, 3.2, 0.46), (276, 1.45, 3.2, 0.46)):
        (x, y), = BL.arc(6.85, a, a, 1)[:1]
        M = outward(x, y)
        T3 = M.to_3x3()
        for e in (-1, 1):
            r.beam(M @ V(e * (w + 0.12), 0, 0), M @ V(e * w, 0, H - 0.1), q, q, T3 @ V(0, 1, 0), "maverick_post", 0.07)
            r.box((q + 0.12, q + 0.12, 0.26), (e * (w + 0.11), 0, 0.5), "maverick_dark", 0.04, M=M)
            r.box((q + 0.12, q + 0.12, 0.26), (e * w, 0, H - 0.75), "maverick_dark", 0.04, M=M)
            z = H - 1.55 if a != 180 else H - 1.9
            r.beam(M @ V(e * (w - 0.05), 0, z), M @ V(e * (w - (H - 0.15 - z)), 0, H - 0.05), q * 0.66, q * 0.6, T3 @ V(0, 1, 0), "maverick_post_l", 0.05)
        r.beam(M @ V(-w - 0.65, 0, H + 0.2), M @ V(w + 0.65, 0, H + 0.2), q + 0.1, q + 0.16, T3 @ V(0, 1, 0), "maverick_post_l", 0.08)
        for x_ in ((-1.5, 0, 1.5) if a == 180 else (0,)):
            r.box((0.34, q + 0.3, 0.4), (x_, 0, H + 0.2), "maverick_dark", 0.05, M=M)
        r.tube([M @ V(0, 0, H), M @ V(0, 0, H - 0.4)], 0.045, "maverick_dark", 5)
        lantern(r, gp, M @ V(0, 0, H - 0.25), 1.25 if a == 180 else 1.0)
    for i, a in enumerate((106, 254, 155, 205)):                           # rock between the frames
        (x, y), = BL.arc(6.95, a, a, 1)[:1]
        H = 0.95 if i < 2 else 1.6
        lump(r, s.rng, (x, y, H * 0.45), (0.95, 0.85, H), "maverick_rock", 16, bevel=0.07)
        (x, y), = BL.arc(7.05, a + (9 if i % 2 else -9), a, 1)[:1]
        lump(r, s.rng, (x, y, 0.25), (0.7, 0.62, 0.62), "maverick_rock", 13, bevel=0.06)
    M = outward(0, 6.55)                                                   # the buffer stop
    for e in (-1, 1):
        r.beam(M @ V(e * 0.85, 0.75, 0.1), M @ V(e * 0.85, -0.1, 1.75), 0.34, 0.3, (1, 0, 0), "maverick_post", 0.05)
        r.lathe([(0.17, 0), (0.17, 0.3), (0.42, 0.34), (0.44, 0.48), (0, 0.54)], 14, "maverick_iron_l", M=aim(M @ V(e * 0.85, -0.25, 1.45), (0, -1, 0)))
    r.beam((-1.5, 6.4, 1.45), (1.5, 6.4, 1.45), 0.62, 0.36, (0, 1, 0), "maverick_red", 0.06)


# ---------------------------------------------------------------------------
# 20. Drill
# ---------------------------------------------------------------------------
def auger(k, hot, M, R, L, turns=1.6, m=24, hot_from=0.8, keys=("drill_steel", "drill_iron")):
    """A drill cone along z of M, two flutes wound round it: the rows turn with the flutes, so every ridge is a clean edge. Its tip is glowing metal."""
    prof = (1.0, 0.97, 0.9, 0.68, 0.64, 0.7)                                # one flute: a bright land, then the groove
    n, rows = len(prof) * 2, []
    for i in range(m + 1):
        t = i / m
        q = R * (1 - t) ** 0.8 + 0.015
        rows.append([M @ V(math.cos(a) * q * f, math.sin(a) * q * f, L * t) for a, f in ((TAU * (j / n + turns * t), prof[j % len(prof)]) for j in range(n))])
    cut = int(m * hot_from)
    a, b, ch = k.mi(keys[0]), k.mi(keys[1]), hot.mi("drill_hot")
    for kit, part in ((k, rows[:cut + 1]), (hot, rows[cut:])):
        vs = [[kit.bm.verts.new(p) for p in row] for row in part]
        for i in range(len(vs) - 1):
            for j in range(n):
                f = kit.bm.faces.new((vs[i][j], vs[i][(j + 1) % n], vs[i + 1][(j + 1) % n], vs[i + 1][j]))
                f.material_index = ch if kit is hot else (a if j % len(prof) in (0, 1, 5) else b)
        for row in (vs[0], vs[-1]):
            kit.bm.faces.new(row).material_index = ch if kit is hot else b


def striped(k, rows, per, keys):
    """A closed collar of rows of points whose colour changes every `per` points: rows that run askew make slanting warning stripes."""
    vs, ids, n = [[k.bm.verts.new(p) for p in row] for row in rows], [k.mi(q) for q in keys], len(rows[0])
    for i in range(len(vs)):
        a, b = vs[i], vs[(i + 1) % len(vs)]
        for j in range(n):
            k.bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j])).material_index = ids[j // per % len(ids)]


def belt(circles, n):
    """n points evenly spaced round the belt that runs over these wheels (y, z, r), with the way out at each."""
    pts = [Vector((y + math.cos(TAU * i / 48) * r, z + math.sin(TAU * i / 48) * r)) for y, z, r in circles for i in range(48)]
    from mathutils.geometry import convex_hull_2d
    loop = [pts[i] for i in convex_hull_2d(pts)]
    L = [(loop[(i + 1) % len(loop)] - q).length for i, q in enumerate(loop)]
    out, step, i, run = [], sum(L) / n, 0, 0.0
    for j in range(n):
        while run + L[i] < j * step:
            run, i = run + L[i], i + 1
        out.append(loop[i].lerp(loop[(i + 1) % len(loop)], (j * step - run) / L[i]))
    mid = sum(out, Vector((0, 0))) / n
    res = []
    for j, q in enumerate(out):
        d = (out[(j + 1) % n] - out[j - 1]).normalized()
        o = Vector((d.y, -d.x))
        res.append((V(0, q.x, q.y), V(0, *(o if o.dot(q - mid) > 0 else -o)), V(0, d.x, d.y)))
    return res


def ram(k, a, b, r):
    """A hydraulic ram: a fat cylinder and its bright rod."""
    a, b = Vector(a), Vector(b)
    k.tube([a, a.lerp(b, 0.58)], r, "drill_black", 10)
    k.lathe([(r * 1.1, -0.07), (r * 1.25, 0), (r * 1.1, 0.07)], 10, "drill_org", M=aim(a.lerp(b, 0.58), b - a))
    k.tube([a.lerp(b, 0.55), b], r * 0.55, "drill_steel", 8)
    for p in (a, b):
        BL.dot(k, p, r * 1.35, "drill_iron", 10)


def drill(s):
    """Tier 20. Drillhorn: a tunnel-boring machine on tracks, with drills for horns and one more for a tail."""
    BL.base_bull(s, dict(metal="drill_iron", metal2="drill_org", hide="drill_yel", hide2="drill_iron", stud="drill_steel", brow="drill_black", blanket="drill_black",
                         saddle="drill_org", saddle2="drill_black", grip="drill_org", tail="drill_black", tuft="drill_black", gears=False, ears=False, own_tail=True, ring=False))
    b, h, tl, gb, gh, gp, hh, ht = (s.part(n) for n in ("Body", "Head", "Tail", "GlowBody", "GlowHead", "GlowPad", "Glow2Head", "Glow2Tail"))
    X = lambda x, y, z: Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y")

    # A caterpillar track down each side, over a high driving wheel
    wheels = ((2.2, 2.32, 0.6), (-1.95, 2.28, 0.58), (1.25, 3.42, 0.56))
    for sx in (1, -1):
        x = sx * 1.8
        pts = belt(wheels, 17)
        b.loft([[p + V(x + w * sx, 0, 0) - o * q for p, o, _ in pts] for w, q in ((-0.27, 0.14), (-0.27, -0.02), (0.27, -0.02), (0.27, 0.14))], "drill_black", caps=False)
        for p, o, d in pts:
            M = B_frame(p + o * 0.05 + V(x, 0, 0), V(1, 0, 0), d, o)
            b.box((0.72, 0.6, 0.13), (0, 0, 0), "drill_iron", 0.03, M=M)
            b.box((0.72, 0.15, 0.13), (0, 0, 0.1), "drill_iron", 0.03, M=M)
        side = [(q.y - o.y * 0.36, q.z - o.z * 0.36) for q, o, _ in pts]
        b.prism(side, x - sx * 0.2, x + sx * 0.1, "drill_yel", bevel=0.04)
        for y, z, r in wheels:
            M = X(x + sx * 0.1, y, z) if sx > 0 else X(x + sx * 0.1, y, z) @ Matrix.Rotation(math.pi, 4, "X")
            b.lathe([(r * 0.86, -0.05), (r * 0.86, 0.12), (r * 0.7, 0.17), (r * 0.6, 0.06), (r * 0.36, 0.06), (r * 0.32, 0.22), (0, 0.24)], 16, "drill_iron", M=M)
        b.box((0.5, 0.9, 0.5), (sx * 1.35, -1.95, 2.5), "drill_iron", 0.08)
        ram(b, (sx * 1.62, -1.32, 3.05), (sx * 1.12, -1.72, 4.62), 0.2)

    # Armour: a collar in warning stripes, a cowl on the chest, the engine behind the saddle
    ang = [TAU * i / 32 for i in range(32)]
    deg = lambda a, k: math.degrees(a) + k
    striped(b, [[on_trunk(y, deg(a, tw), o) for a in ang] for y, tw, o in ((-1.0, 20, -0.04), (-1.04, 20, 0.17), (-1.52, 0, 0.19), (-1.56, 0, -0.04))], 2, ("drill_yel", "drill_black"))
    BL.shell(b, BL.TRUNK, -2.2, -1.86, "drill_iron", 0.1, 2)
    eng = [BL.oval(y, z, w, q, 24, 5) for y, z, w, q in ((1.42, 4.35, 0.86, 0.6), (1.5, 4.35, 1.0, 0.74), (1.95, 4.35, 1.06, 0.95), (2.45, 4.25, 1.04, 0.92), (2.85, 4.0, 0.9, 0.86), (2.95, 3.98, 0.76, 0.72))]
    b.loft(eng, "drill_yel")
    BL.shell(b, [(1.42, 4.35, 0.86, 0.6), (1.5, 4.35, 1.0, 0.74), (1.95, 4.35, 1.06, 0.95), (2.45, 4.25, 1.04, 0.92), (2.95, 3.98, 0.76, 0.72)], 2.3, 2.52, "drill_iron", 0.05, 1, 5)
    for sx in (1, -1):
        for i in range(3):                                                # three broad vents, alight inside
            b.box((0.12, 0.7, 0.1), (sx * 1.07, 1.88, 4.86 - i * 0.26), "drill_black", 0.03)
        gb.box((0.06, 0.6, 0.62), (sx * 1.04, 1.88, 4.6), "drill_glow", 0.0)
        stack = BL.curve([(sx * 0.6, 1.95, 5.1), (sx * 0.72, 2.0, 5.7), (sx * 0.95, 2.15, 6.5), (sx * 1.25, 2.5, 7.3)], 3)
        b.tube(stack, 0.2, "drill_iron", 12)
        b.tube(stack[2:6], 0.28, "drill_steel", 12)
        b.lathe([(0.2, 0), (0.33, 0.22), (0.33, 0.42), (0.25, 0.42), (0.17, 0.12)], 12, "drill_org", M=aim(stack[-1] - V(0, 0, 0.05), stack[-1] - stack[-3]), closed=True)

    # The head: a heavy brow, a light bar, and the horns
    h.loft([BL.oval(y, z, w, q, 16, 5) for y, z, w, q in ((-4.42, 4.86, 0.5, 0.06), (-4.3, 4.93, 0.62, 0.14), (-3.7, 5.14, 0.8, 0.2), (-3.0, 5.2, 0.84, 0.22), (-2.5, 5.12, 0.62, 0.12))], "drill_yel")
    h.box((1.24, 0.34, 0.4), (0, -3.72, 5.5), "drill_black", 0.07)
    for x_ in (-0.3, 0.3):
        gh.box((0.46, 0.08, 0.24), (x_, -3.9, 5.5), "drill_glow", 0.03)
    for sx in (1, -1):
        at, d = V(sx * 0.72, -2.92, 5.0), V(sx * 0.8, -0.5, 0.34).normalized()
        M = aim(at, d)
        h.lathe([(0.5, -0.1), (0.62, 0.05), (0.62, 0.42), (0.52, 0.5), (0.52, 0.62), (0.74, 0.68), (0.78, 0.78), (0.78, 0.94), (0.7, 1.02)], 18, "drill_org", M=M)
        auger(h, hh, M @ Matrix.Translation((0, 0, 1.0)), 0.74, 2.7, 1.5 * sx)
        ram(h, (sx * 0.82, -2.62, 4.25), M @ V(0, 0, 0.8) + V(0, 0.5, -0.45), 0.13)

    # The tail: one more drill, on a ball joint
    M = aim((0, 2.86, 3.95), (0, 1, 0.1))
    tl.lathe([(0.42, -0.1), (0.5, 0.08), (0.5, 0.3), (0.66, 0.36), (0.7, 0.46), (0.7, 0.62), (0.62, 0.7)], 18, "drill_org", M=M)
    auger(tl, ht, M @ Matrix.Translation((0, 0, 0.66)), 0.62, 2.1, 1.3)

    # The mat: rock that a drill has gone round in
    BL.mat(s, "drill_iron", "drill_rock", None)
    p = s.part("Pad")
    ring = lambda r, z, a0: [V(math.cos(TAU * i / 80 + a0) * r, math.sin(TAU * i / 80 + a0) * r, z) for i in range(80)]
    striped(p, [ring(5.66, 0.56, 0), ring(5.72, 0.66, 0), ring(6.0, 0.745, 0.05), ring(6.3, 0.69, 0.1), ring(6.34, 0.6, 0.1)], 2, ("drill_yel", "drill_black"))
    for arm in range(4):
        for k, key, off, w0, z in ((p, "drill_rock_d", 0.0, 0.5, 0.485), (p, "drill_rock_l", 0.42, 0.3, 0.53), (gp, "drill_glow", 0.72, 0.09, 0.53)):
            pts, w = [], []
            for i in range(17):
                t = i / 16
                a, q = arm * TAU / 4 + 2.5 * t + off, 2.0 + 3.45 * t
                pts.append((math.cos(a) * q, math.sin(a) * q, 0))
                w.append(w0 * (0.35 + 1.5 * t) * min(1.0, 5 * (1 - t) + 0.12))
            band(k, pts, w, 0.4, z, key)

    # The fence: broken rock, and the tunnel it came out of
    r = s.part("Ring")
    M = Matrix.Translation((0, 6.3, 2.85)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    r.lathe([(2.08, 0.05), (2.0, 0.4), (1.8, 0.85), (0, 0.9)], 30, "drill_hole", M=M, caps=False)
    r.lathe([(2.05, -0.1), (2.2, -0.22), (2.55, -0.22), (2.68, -0.08), (2.68, 0.5), (2.05, 0.5)], 30, "drill_steel", M=M, closed=True)
    gp.lathe([(1.98, 0.12), (2.07, 0.02), (2.1, 0.2), (2.0, 0.26)], 30, "drill_glow", M=M, closed=True)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        r.box((0.8, 0.62, 0.95), (2.4, 0, 0.12), "drill_org" if i % 2 else "drill_black", 0.07, M=M @ Matrix.Rotation(a, 4, "Z"))
    crag(r, s.rng, (0, 7.44, 0), (2.35, 0.42, 5.9), "drill_rock_d")
    for a, rad, w, H, key in ((153, 6.89, 1.15, 5.4, "drill_rock"), (207, 6.89, 1.15, 4.7, "drill_rock_l"), (136, 6.93, 1.15, 3.5, "drill_rock_l"), (224, 6.93, 1.15, 4.0, "drill_rock"),
                              (119, 6.93, 1.15, 4.1, "drill_rock"), (241, 6.93, 1.15, 2.8, "drill_rock_d"), (102, 6.93, 1.1, 2.4, "drill_rock_d"), (258, 6.93, 1.1, 3.2, "drill_rock"),
                              (86, 6.89, 1.0, 2.8, "drill_rock"), (274, 6.89, 1.0, 1.9, "drill_rock_l"), (72, 6.93, 0.75, 1.3, "drill_rock_l"), (288, 6.93, 0.75, 1.3, "drill_rock")):
        (x, y), = BL.arc(rad, a, a, 1)[:1]
        crag(r, s.rng, (x, y, 0), (w, 0.72, H), key, math.atan2(y, x) - math.pi / 2)
    for a in (64, 113, 247, 296):                                          # warning lamps
        (x, y), = BL.arc(6.75 if a in (64, 296) else 6.0, a, a, 1)[:1]
        z = 0.0 if a in (64, 296) else 0.5
        r.lathe([(0.42, 0), (0.42, 0.18), (0.16, 0.34), (0.16, 2.1), (0.34, 2.2), (0.36, 2.38), (0.26, 2.42)], 10, "drill_black", at=(x, y, z))
        r.lathe([(0.19, 0), (0.19, 0.4)], 10, "drill_yel", at=(x, y, z + 1.0))
        gp.lathe([(0.27, 0), (0.29, 0.3), (0.2, 0.52), (0, 0.6)], 12, "drill_glow", at=(x, y, z + 2.4))


# ---------------------------------------------------------------------------
# 21. Geode
# ---------------------------------------------------------------------------
def facets(k, rows, key, deep=0.3, keys=None):
    """A sheet of points as broken rock: every triangle is a thin solid of its own, so it stays flat and sharp. Its back points at the row's middle."""
    for i in range(len(rows) - 1):
        for j in range(len(rows[i]) - 1):
            a, b, c, d = rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]
            for n, tri in enumerate(((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d))):
                mid = (tri[0] + tri[1] + tri[2]) / 3
                row = rows[i]
                heart = sum(row, V(0, 0, 0)) / len(row)
                apex = mid + (heart - mid).normalized() * deep
                vs, idx = [k.bm.verts.new(p) for p in (*tri, apex)], k.mi(key if not keys else keys[(i * 3 + j * 5 + n) % len(keys)])
                for f in ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)):
                    k.bm.faces.new([vs[q] for q in f]).material_index = idx


def crystal(k, at, d, L, r, key, turn=0.3):
    """A long six-sided point, widest above its foot."""
    k.lathe([(r * 0.72, -0.15), (r, L * 0.2), (r * 0.86, L * 0.7), (0, L)], 6, key, M=aim(at, d), rot=turn)


def spike(parts, pts, rad, sides=6):
    """One bent crystal in several colours: parts = [(kit, paint, first point, last point)]. The rows are shared, so the joints close."""
    pts, rows, a = [Vector(q) for q in pts], [], None
    for i, q in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.cross(V(0, 1, 0)) if a is None else a
        a = (a - d * a.dot(d)).normalized()
        e = d.cross(a)
        rows.append([q + (a * math.cos(TAU * j / sides) + e * math.sin(TAU * j / sides)) * rad[i] for j in range(sides)])
    for k, key, i, j in parts:
        k.loft(rows[i:j + 1], key)


def split_open(s, k, g, rings, p, ys, lips, outs, cols, thick=0.1):
    """Rock crust round a loft, split along the top: the crust, the pale band on its broken edge, and the glow in the gap."""
    on = lambda y, a, o: BL.on_trunk(y, a, o, rings, p)
    rows = []
    for i, (y, lip, o) in enumerate(zip(ys, lips, outs)):
        row = []
        for j in range(cols + 1):
            a = lip + (360 - 2 * lip) * j / cols
            edge = j in (0, cols)
            row.append(on(y + (0 if edge or i in (0, len(ys) - 1) else s.rng.uniform(-0.1, 0.1)), a + (0 if edge else s.rng.uniform(-5, 5)), o * (1 if edge else s.rng.uniform(0.75, 1.25))))
        rows.append(row)
    facets(k, rows, "geode_rock", keys=("geode_rock", "geode_rock", "geode_rock_d", "geode_rock", "geode_rock_l"))
    for e in (1, -1):
        rim = []
        for y, lip, o in zip(ys, lips, outs):
            rim.append([on(y, e * lip, o + 0.03), on(y, e * (lip + 5), o - 0.02), on(y, e * (lip + 2), -0.06), on(y, e * max(4, lip - 9), -0.04), on(y, e * max(4, lip - 9), thick)])
        k.loft(rim, "geode_white")
    m = 6
    g.loft([[on(y, -lip + 2 * lip * j / m, 0.05) for j in range(m + 1)] + [on(y, lip - 2 * lip * j / m, -0.1) for j in range(m + 1)] for y, lip in zip(ys, lips)], "geode_glow")


def geode_half(s, r, g, g2, M, w, h, deep, shards):
    """One half of a cracked geode, its hollow looking down -y of M: crust, white band, violet, light, and long points."""
    n = 15
    wob = [s.rng.uniform(0.93, 1.07) for _ in range(n)]
    ring = lambda q, y: [M @ V(math.cos(TAU * i / n) * w * q * wob[i], y, h + math.sin(TAU * i / n) * h * q * wob[i]) for i in range(n)]
    rows = [ring(1.0, 0), ring(1.04, 0.3 * deep), ring(0.84, 0.8 * deep), ring(0.36, deep)]
    T3 = M.to_3x3()
    for i in (1, 2):                                                      # the back is rough, not a wheel
        rows[i] = [p + T3 @ V(s.rng.uniform(-0.1, 0.1) * w, s.rng.uniform(-0.16, 0.1) * deep, s.rng.uniform(-0.09, 0.09) * h) for p in rows[i]]
    looks = ["geode_rock", "geode_rock_d", "geode_rock", "geode_rock_l", "geode_rock", "geode_rock", "geode_rock_d"]
    facets(r, [row + row[:1] for row in rows], "geode_rock", 0.2, looks)
    r.loft([rows[-1], ring(0.1, deep * 1.04)], "geode_rock")
    r.loft([ring(1.0, 0.02), ring(0.97, -0.09), ring(0.87, -0.06)], "geode_white", caps=False)
    r.loft([ring(0.87, -0.06), ring(0.75, 0.14 * deep)], "geode_vio_d", caps=False)
    g.loft([ring(0.75, 0.14 * deep), ring(0.45, 0.5 * deep), ring(0.1, 0.6 * deep)], "geode_glow")
    for x, z, tilt, L, q, key in shards:                                 # foot (x, z) in the hollow, lean, length, thickness
        at, d = M @ V(x * w, 0.35 * deep, h * z), T3 @ V(math.sin(tilt), -0.2, math.cos(tilt))
        crystal(g2 if key == "geode_pale" else r, at, d, L * h, q * h, key, x)


def geode(s):
    """Tier 21. Geode Grinder: a boulder that split open, and amethyst is what it is made of."""
    BL.base_bull(s, dict(metal="geode_rock_d", metal2="geode_rock", hide="geode_rock_d", hide2="geode_rock_l", stud="geode_gold", brow="geode_rock_l", blanket="geode_cloth",
                         saddle="geode_vio", saddle2="geode_gold", grip="geode_gold", tail="geode_rock", tuft="geode_vio", gears=False, ears=False, own_tail=True, ring=False))
    b, h, tl, r, gb, gh, gp, g2b, g2h, g2p = (s.part(n) for n in ("Body", "Head", "Tail", "Ring", "GlowBody", "GlowHead", "GlowPad", "Glow2Body", "Glow2Head", "Glow2Pad"))
    rng, vio = s.rng, ("geode_vio", "geode_vio_l", "geode_vio_d")

    split_open(s, b, gb, BL.TRUNK, 2.5, (-2.34, -2.05, -1.6, -1.12, -0.8), (14, 38, 47, 38, 14), (0.14, 0.42, 0.54, 0.44, 0.14), 9)
    split_open(s, b, gb, BL.TRUNK, 2.5, (1.36, 1.68, 2.12, 2.55, 2.84), (14, 40, 50, 42, 16), (0.12, 0.42, 0.56, 0.46, 0.18), 9)
    for x, y, d, L, q, key in ((0.08, -1.42, (0.06, 0.05, 1), 0.97, 0.33, 0), (0.55, -1.72, (0.7, -0.15, 1), 1.0, 0.25, 1), (-0.5, -1.55, (-0.6, 0.0, 1), 1.02, 0.28, 2),
                               (-0.05, -1.98, (-0.1, -0.5, 1), 0.72, 0.2, 3), (0.62, -1.12, (0.9, 0.25, 0.9), 0.62, 0.17, 2),
                               (0.0, 2.05, (0.04, 0.22, 1), 2.75, 0.42, 0), (0.46, 2.2, (0.42, 0.35, 1), 2.1, 0.33, 1), (-0.48, 2.1, (-0.5, 0.25, 1), 2.25, 0.34, 2),
                               (-0.2, 2.5, (-0.2, 0.75, 1), 1.6, 0.27, 1), (0.75, 1.85, (0.95, 0.05, 1), 1.25, 0.24, 2), (-0.78, 2.3, (-1.0, 0.4, 0.9), 1.15, 0.22, 3), (0.32, 2.62, (0.4, 1.0, 0.75), 1.1, 0.22, 3)):
        cz, hw, hh = BL.at_y(BL.TRUNK, y)
        at = V(x, y, cz + hh * (1 - (abs(x) / hw) ** 2.5) ** 0.4)
        crystal(b if key < 3 else g2b, at, d, L, q, vio[key] if key < 3 else "geode_pale", y)
    for sx in (1, -1):                                                    # boulders for shoulders, haunches and feet
        for at, q, key in (((1.42, -1.5, 3.45), (0.62, 0.74, 0.92), "geode_rock"), ((1.46, 1.92, 3.4), (0.62, 0.82, 0.96), "geode_rock"),
                           ((1.12, -1.5, 2.55), (0.68, 0.7, 0.6), "geode_rock_d"), ((1.14, 1.74, 2.55), (0.72, 0.76, 0.62), "geode_rock_d")):
            lump(b, rng, (at[0] * sx, at[1], at[2]), q, key, 12, bevel=0.025)

    # The head: split across the brow, horns of amethyst
    split_open(s, h, gh, BL.SKULL, 2.7, (-2.42, -2.62, -2.95, -3.28, -3.52), (24, 50, 58, 52, 26), (0.1, 0.2, 0.22, 0.16, 0.1), 8, 0.08)
    for x, y, d, L, q, key in ((0.05, -3.02, (0.05, -0.35, 1), 0.8, 0.25, 1), (0.42, -2.86, (0.6, 0.0, 1), 0.72, 0.19, 0), (-0.42, -2.92, (-0.55, -0.1, 1), 0.76, 0.21, 2), (-0.2, -3.3, (-0.4, -0.9, 0.9), 0.5, 0.14, 3)):
        crystal(h if key < 3 else g2h, (x, y, 5.12), d, L, q, vio[key] if key < 3 else "geode_pale", y)
    lump(h, rng, (0, -3.72, 5.02), (0.46, 0.26, 0.24), "geode_rock", 13, bevel=0.03)
    for sx in (1, -1):
        c = BL.curve([(x * sx, y, z) for x, y, z in ((0.7, -2.9, 4.9), (1.5, -2.9, 5.0), (2.35, -3.1, 5.4), (2.85, -3.45, 6.2), (2.75, -3.75, 7.15))], 3)
        spike([(h, "geode_vio_d", 0, 5), (h, "geode_vio", 5, 9), (g2h, "geode_pale", 9, 12)], c, ease([0.5, 0.5, 0.42, 0.29, 0.015], 12))
        lump(h, rng, (sx * 0.98, -2.9, 4.93), (0.42, 0.6, 0.6), "geode_rock", 15, bevel=0.04)
        crystal(h, c[4] - V(0, 0, 0.1), (sx * 0.25, -0.1, 1), 0.95, 0.2, "geode_vio_l")

    # The tail: boulders getting smaller, and a mace of crystal
    for i, (y, z, q) in enumerate(((2.95, 3.85, 0.42), (3.42, 3.72, 0.36), (3.86, 3.86, 0.31), (4.2, 4.2, 0.28))):
        lump(tl, rng, (0, y, z), (q, q, q), ("geode_rock", "geode_rock_l")[i % 2], 13, bevel=0.03)
    for d, L, q, key in (((0, 0.35, 1), 1.35, 0.25, 0), ((0.75, 0.4, 0.8), 0.95, 0.19, 1), ((-0.75, 0.5, 0.7), 1.0, 0.19, 2), ((0.1, 1.0, 0.15), 0.85, 0.18, 1)):
        crystal(tl, (0, 4.28, 4.34), d, L, q, vio[key], L)

    # The mat: a slice of agate, with crystal points growing in towards the middle
    BL.mat(s, "geode_rock", "geode_vio_d", None)
    p = s.part("Pad")
    wave = lambda R, amp, z, ph: [V(math.cos(t) * q, math.sin(t) * q, z) for t, q in ((TAU * i / 72, R + amp * (math.sin(3 * TAU * i / 72 + ph) + 0.6 * math.sin(5 * TAU * i / 72 + 2 * ph))) for i in range(72))]
    flat = lambda R: [V(math.cos(TAU * i / 72) * R, math.sin(TAU * i / 72) * R, 0.3) for i in range(72)]
    for k, R, amp, z, ph, key in ((p, 5.62, 0.0, 0.475, 0.0, "geode_white"), (p, 5.2, 0.1, 0.495, 0.4, "geode_lilac"), (gp, 4.78, 0.12, 0.51, 0.6, "geode_glow"), (p, 4.62, 0.12, 0.525, 0.7, "geode_vio"), (p, 4.0, 0.12, 0.54, 1.0, "geode_vio_d")):
        k.loft([[V(q.x, q.y, 0.3) for q in wave(R, amp, 0, ph)], wave(R, amp, z, ph), [V(q.x * 2.02 / 3, q.y * 2.02 / 3, z) for q in ([V(math.cos(TAU * i / 72) * 3, math.sin(TAU * i / 72) * 3, 0) for i in range(72)])], ], key, caps=False)
    for i in range(8):                                                    # broad points side by side, like the cut face of a gem
        L = (1.9, 1.45)[i % 2]
        w = 3.95 * math.tan(TAU / 16) - 0.03
        hull(p, [(0.05, -w, 0), (0.05, w, 0), (-L, 0, 0), (0.05, 0, 0), (-0.35, 0, 0.3), (-0.2, -w * 0.45, 0.16), (-0.2, w * 0.45, 0.16)], ("geode_vio_l", "geode_vio")[i % 2],
             Matrix.Rotation(TAU * i / 8 + TAU / 16, 4, "Z") @ Matrix.Translation((3.95, 0, 0.5)))

    # The fence: geodes as big as a barn door, cracked open towards the bull
    A, B_, C_, D = "geode_vio", "geode_vio_l", "geode_vio_d", "geode_pale"
    for a, w, H, deep, turn, shards in (
            (180, 2.75, 2.7, 1.15, 0.0, ((0.12, 0.5, 0.1, 1.62, 0.25, A), (-0.26, 0.55, -0.32, 1.25, 0.19, B_), (0.42, 0.55, 0.62, 0.98, 0.15, C_), (-0.45, 0.45, -1.0, 0.62, 0.12, C_), (-0.08, 0.42, -0.08, 0.75, 0.13, D))),
            (129, 1.95, 1.95, 1.1, 0.0, ((-0.14, 0.5, -0.16, 1.66, 0.27, B_), (0.28, 0.5, 0.42, 1.1, 0.2, C_), (-0.42, 0.45, -0.95, 0.7, 0.14, A), (0.12, 0.36, 0.1, 0.62, 0.13, D))),
            (231, 1.95, 1.85, 1.1, 0.0, ((0.16, 0.5, 0.2, 1.7, 0.27, A), (-0.27, 0.5, -0.4, 1.15, 0.2, B_), (0.48, 0.45, 1.0, 0.66, 0.14, C_), (-0.08, 0.36, -0.1, 0.62, 0.13, D))),
            (84, 1.45, 1.35, 0.9, 0.0, ((0.12, 0.5, 0.2, 1.65, 0.28, C_), (-0.26, 0.5, -0.45, 1.05, 0.2, B_))),
            (276, 1.45, 1.35, 0.9, 0.0, ((-0.12, 0.5, -0.2, 1.65, 0.28, A), (0.26, 0.5, 0.45, 1.05, 0.2, C_)))):
        (x, y), = BL.arc(6.5, a, a, 1)[:1]
        M = outward(x, y, -0.12, turn) @ Matrix.Rotation(-0.06, 4, "X")
        geode_half(s, r, gp, g2p, M, w, H, deep, shards)
    for i, a in enumerate((106.5, 253.5, 153.5, 206.5)):                   # crystals and rock in the gaps
        (x, y), = BL.arc(7.0, a, a, 1)[:1]
        o = V(x, y, 0).normalized()
        crag(r, rng, (x, y, 0), (0.95, 0.6, 0.5 if i < 2 else 0.8), "geode_rock", math.atan2(y, x) - math.pi / 2, 0.06)
        side = V(-o.y, o.x, 0) * (-1) ** i
        crystal(r, V(x, y, 0.2) + side * 0.4, side * 0.5 + V(0, 0, 1), 1.3 if i < 2 else 1.9, 0.26, vio[(i + 1) % 3])
        crystal(r, (x, y, 0.4), o * 0.1 + V(0, 0, 1), 2.3 if i < 2 else 3.6, 0.4 if i < 2 else 0.5, vio[i % 3])


LOOKS = {"Maverick": maverick, "Drill": drill, "Geode": geode}
