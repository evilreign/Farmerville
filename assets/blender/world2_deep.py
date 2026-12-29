"""The skins Crystal Deep's three zones share (Glowcap Forest, Crystal Caverns, Frozen Vault): gate, wall rocks, tunnel mouths.

Models W2_DeepGate, W2_DeepCliff_A/B/C, W2_DeepMouth_A/B. World 1's shared code places them, so the gate's opening, board and
lanterns are savannahgate's, and the mouths' throats come from JP.tunnel. Paints of this file start with "dk_".
No dots, pits or crusts anywhere (see world2_deep_common.py).
"""
import math

import bmesh
from mathutils import Matrix, Vector

import buildings as B
import world1 as W1
import world1_jungle_props as JP
import world1_props as P
import world1_savannah_props as SV
from buildings import srgb
from world2_deep_common import *
from world2_deep_common import shard, cap

V, UP, TAU = B.V, Vector((0, 0, 1)), math.tau
sm, sol = P.sm, P.sol


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------
B.FINISH["dk_throat"] = B.FINISH["throat"]


def k_strata(N, c0=(70, 90, 126), c1=(148, 170, 206), band=(104, 102, 158), pale=(180, 202, 226), top=(120, 200, 180), moss=0.8):
    """Cave rock laid down in layers: two soft bands of colour, and glowmoss or frost where it faces up."""
    b = N.brush(0.18)
    v = N.math("ADD", N.math("MULTIPLY", N.maprange(N.nz, -0.7, 0.95), 0.7), N.math("MULTIPLY", N.math("SUBTRACT", b, 0.5), 0.8), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    wob = N.vnoise(N.obj, 0.09, 2.0)
    wave = lambda f, w: N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.z, f), N.math("MULTIPLY", wob, w)))
    col = N.mix(N.maprange(wave(1.1, 7.0), 0.3, 0.95, 0.0, 0.46), col, srgb(band))
    col = N.mix(N.maprange(wave(2.3, 11.0), 0.6, 1.0, 0.0, 0.26), col, srgb(pale))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.22, 2.0), 0.5), 0.9))
    return N.mix(N.maprange(mv, moss, moss + 0.09), col, N.mix(b, srgb(tuple(int(q * 0.82) for q in top)), srgb(top)))


def k_deeproot(N, c0=(108, 78, 66), c1=(196, 156, 124), top=(98, 176, 168), moss=0.72):
    """An old root of the forest above: soft brown, paler on its ridges, moss along its back."""
    b = N.brush(0.35)
    v = N.math("ADD", N.math("MULTIPLY", N.maprange(N.nz, -0.8, 0.9), 0.55), N.math("MULTIPLY", b, 0.5), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    mv = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.3, 2.0), 0.5), 1.1))
    return N.mix(N.maprange(mv, moss, moss + 0.12), col, N.mix(b, srgb((74, 142, 138)), srgb(top)))


def k_agstone(N, c0, c1, damp=(104, 164, 172)):
    """Worked stone of old Agartha: pale and smooth, a breath of teal damp at its foot."""
    b, n = N.brush(0.45), N.vnoise(N.obj, 0.5, 3.0)
    v = N.math("ADD", N.centred(b, 0.9), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.8), clamp=True)
    return N.mix(N.math("MULTIPLY", N.maprange(N.z, 3.2, 0.0), 0.35), N.mix(v, srgb(c0), srgb(c1)), srgb(damp))


B.KINDS.update(agstone=k_agstone, strata=k_strata, deeproot=k_deeproot)
FROST = dict(c0=(84, 100, 146), c1=(158, 176, 214), top=(236, 246, 255))
GEM = dict(z0=20.0, z1=28.5)
B.PAINTS.update({
    "dk_throat": ("throat", dict(y0=-7.0, y1=-3.6, c0=(58, 62, 100), c1=(96, 104, 148))),
    "dk_rock": ("strata", dict()), "dk_bare": ("strata", dict(moss=1.9)), "dk_frost": ("strata", dict(**FROST, moss=0.62)),
    "dk_root": ("deeproot", dict()),
    "dk_stone": ("agstone", dict(c0=(134, 146, 184), c1=(204, 214, 236))),
    "dk_stone_pale": ("agstone", dict(c0=(164, 176, 208), c1=(226, 234, 248))), "dk_stone_deep": ("agstone", dict(c0=(108, 118, 160), c1=(172, 182, 214))),
    "dk_gold": sol((224, 164, 62), (255, 222, 124), 0.8), "dk_golddark": sol((176, 124, 54), (226, 178, 92), 0.8),
    "dk_moss": sol((82, 172, 156), (152, 228, 198), 0.5),
    "dk_under": sol((206, 196, 222), (238, 230, 246), 0.4),
    "dk_stem": sol((206, 196, 218), (248, 240, 248), 0.5),
    "dk_cap_teal": sol((52, 148, 170), (112, 212, 216), 0.35), "dk_cap_violet": sol((124, 92, 192), (182, 148, 236), 0.35),
    "dk_rim": sol((196, 240, 240), (232, 255, 252), 0.4),
    "dk_gem": ("facet", dict(c0=(70, 60, 190), c1=(104, 178, 240), c2=(222, 248, 255), tone=0.8, **GEM)),
    "dk_gemviolet": ("facet", dict(c0=(98, 62, 184), c1=(168, 124, 242), c2=(236, 216, 255), tone=0.7, z0=2.0, z1=22.0)),
    "dk_gemcyan": ("facet", dict(c0=(34, 112, 176), c1=(82, 200, 230), c2=(214, 252, 255), tone=0.6, z0=2.0, z1=24.0)),
})
for _k in ("dk_gem", "dk_gemviolet", "dk_gemcyan"):
    B.FINISH[_k] = dict(ao_amt=0.25, edge_amt=0.5, edge_r=0.10)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def ringnoise(rng, n, amp):
    """n values round a ring, soft enough that neighbours agree."""
    v = [rng.uniform(-1, 1) for _ in range(n)]
    return [amp * (v[i - 1] + 2 * v[i] + v[(i + 1) % n]) / 2.6 for i in range(n)]


def buttress(s, at, size, layers, key="dk_rock", n=13, yaw=0.0, lean=(0.0, 0.0), dip=0.05, sq=0.62, rough=0.14):
    """One mass of cave rock, worn into layers. layers: (share of the height, how far out) from the ground up; a wide layer over
    a narrow one makes an overhang, a narrow one over a wide one a ledge. Clefts run down through all of them.
    Returns the lip of every layer, for drape()."""
    rng = s.rng
    (x, y, z), (w, d, h) = at, size
    body, cleft = ringnoise(rng, n, rough), rng.randrange(n)
    out = []
    for i in range(n):
        a = TAU * (i + rng.uniform(-0.2, 0.2)) / n
        c, si = math.cos(a), math.sin(a)
        q = 1 + body[i] - (0.17 if i in (cleft, (cleft + n // 2) % n) else 0)
        out.append((math.copysign(abs(c) ** sq, c) * q * w / 2, math.copysign(abs(si) ** sq, si) * q * d / 2))
    cy, sy = math.cos(yaw), math.sin(yaw)
    total, z0, rings, lips, slip = sum(l[0] for l in layers), 0.0, [], [], V(0, 0, 0)
    waves = ringnoise(rng, n, 0.55)

    def ring(zz, q, wob, first=False):
        r = []
        for i, (ox, oy) in enumerate(out):
            u = q * (1 + wob[i])
            px, py = ox * u, oy * u
            up = 0.0 if first else waves[i] + dip * px
            r.append(slip + V(x + px * cy - py * sy + lean[0] * zz / h, y + px * sy + py * cy + lean[1] * zz / h, z + zz + up))
        return r
    for j, (share, q) in enumerate(layers):
        z1 = z0 + h * share / total
        t, wob = z1 - z0, ringnoise(rng, n, 0.07)
        slip = V(rng.uniform(-0.035, 0.035) * w, rng.uniform(-0.03, 0.01) * d, 0) if j else V(0, 0, 0)
        rings += [ring(z0 + (0.12 if j else 0), q * 0.93, wob, j == 0), ring(z1 - 0.34 * t, q, wob), ring(z1, q * 0.93, wob)]
        lips.append(ring(z1, q * 0.975, wob))
        z0 = z1
    s.k.loft(rings + [ring(z0 + 0.25, layers[-1][1] * 0.55, [0.0] * n)], key)
    return lips


def drape(s, lip, h=0.5, drop=1.8, key="dk_moss", tongues=3, out=0.34, front=True):
    """A thick soft blanket of moss or snow that follows a lip and hangs over it in a few broad tongues."""
    n, rng = len(lip), s.rng
    c = sum(lip, Vector()) / n
    pts = []
    for i in range(n):
        a, b, e, f = lip[i - 1], lip[i], lip[(i + 1) % n], lip[(i + 2) % n]
        pts += [b.copy(), (b + e) * 0.5625 - (a + f) * 0.0625]
    ph, ph2, m = rng.uniform(0, TAU), rng.uniform(0, TAU), len(pts)
    skirt, edge, rim, mid = [], [], [], []
    for i, p in enumerate(pts):
        o = V(p.x - c.x, p.y - c.y, 0).normalized()
        a = math.atan2(o.y, o.x)
        t = 0.5 + 0.42 * math.tanh(1.5 * (math.sin(tongues * 1.5 * a + ph) + 0.5 * math.sin(2 * a + ph2)))
        t = min(0.9, max(0.12, t)) * (1.0 if not front else max(0.12, min(1.0, 0.45 - o.y)))
        skirt.append(p + o * (out * 0.55) - UP * (0.25 + drop * t))
        edge.append(p + o * out - UP * (0.12 + drop * t * 0.7))
        rim.append(p + o * (out * 0.7) + UP * h * 0.55)
        mid.append(V(p.x + (c.x - p.x) * 0.22, p.y + (c.y - p.y) * 0.22, p.z + (c.z - p.z) * 0.15 + h + 0.12))
    s.k.loft([skirt, edge, rim, mid], key)


def root(k, pts, radii, key="dk_root", sides=10, lobes=3, twist=0.16, depth=0.11):
    """A root with soft ridges that wind round it; pts are smoothed, radii spread evenly along it (small at both ends goes into the ground)."""
    pts = sm([V(*p) for p in pts])
    n, prev, rings = len(pts), None, []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized() if prev is None else (prev - d * prev.dot(d)).normalized()
        prev, b = a, d.cross(a)
        f = i / (n - 1) * (len(radii) - 1)
        j = min(int(f), len(radii) - 2)
        r = radii[j] + (radii[j + 1] - radii[j]) * (f - j)
        rings.append([p + (a * math.cos(TAU * q / sides) + b * math.sin(TAU * q / sides)) * r * (1 + depth * math.cos(lobes * TAU * q / sides + i * twist)) for q in range(sides)])
    k.loft(rings, key)
    return pts


def clear_opening(s, H, S, gap=0.52):
    """Push anything that strayed into a tunnel's opening back to its edge."""
    for v in s.k.bm.verts:
        c = v.co
        if c.y > 9:
            continue
        if c.z < S:
            if abs(c.x) < H + gap:
                c.x = math.copysign(H + gap, c.x)
        else:
            r = math.hypot(c.x, c.z - S)
            if r < H + gap:
                q = (H + gap) / max(r, 1e-3)
                c.x, c.z = c.x * q, S + (c.z - S) * q


def shroom(s, x, y, h, r, key, lean=(0.0, 0.0), z=0.0, rim="dk_rim", tall=0.62, sides=18, glow=None):
    """A plain mushroom: a stout stem with a swollen foot and one smooth cap with a pale rim."""
    q = lambda t: V(x + lean[0] * t * t, y + lean[1] * t * t, z + h * t)
    s.k.tube([q(0) - UP * 0.1, q(0.12), q(0.4), q(0.75), q(1.0)], [r * 0.34, r * 0.33, r * 0.22, r * 0.18, r * 0.24], "dk_stem", 10)
    cap(s.k, q(1.0) + UP * r * 0.12, r, key, h=tall, sides=sides, rim=rim, under="dk_under", tilt=(-lean[1] * 0.10, lean[0] * 0.10))
    if glow:                                                  # light under the cap, a smooth disc
        M = Matrix.Translation(q(1.0) + UP * r * 0.12) @ Matrix.Rotation(-lean[1] * 0.10, 4, "X") @ Matrix.Rotation(lean[0] * 0.10, 4, "Y")
        s.part(glow).lathe([(r * 0.26, -r * 0.09), (r * 0.60, -r * 0.13), (r * 0.86, -r * 0.18), (r * 0.80, -r * 0.13)], sides, "deep_glow", M=M, caps=False)


def void_textures():
    """The dark of the two tunnels: slow spiral arms in cyan-blue (deep_a) and violet-teal (deep_b). No stars: Alex dislikes specks."""
    import numpy as np
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / (n - 1) * 2 - 1
    r = np.sqrt(x * x + y * y) + 1e-4
    a = np.arctan2(y, x)
    warp = 0.35 * np.sin(3 * a + 5 * r) + 0.2 * np.sin(7 * a - 9 * r)
    arms = np.clip(0.5 + 0.5 * np.sin(3 * a + 9.5 * np.log(r + 0.12) + warp), 0, 1) ** 3
    glow = arms * np.clip((r - 0.10) / 0.35, 0, 1) * np.clip((1.02 - r) / 0.35, 0, 1)
    for tag, base, near, far, w0, w1 in (("deep_a", (4, 8, 20), (20, 92, 150), (20, 60, 130), (64, 150, 214), (60, 90, 40)),
                                         ("deep_b", (8, 5, 20), (96, 52, 160), (14, 104, 116), (120, 96, 214), (10, 110, 20))):
        q = np.clip(r / 0.9, 0, 1)[..., None]
        tint = np.array(near, np.float32) * (1 - q) + np.array(far, np.float32) * q
        W1.save_png("w1_void_%s.png" % tag, np.array(base, np.float32) + tint * (glow * 0.62)[..., None], None)
        W1.save_png("w1_void_swirl_%s.png" % tag, np.array(w0, np.float32) * (1 - 0.3 * q) + np.array(w1, np.float32) * glow[..., None] * (0.5 + q), glow * 88)


# ===========================================================================
# The gate
# ===========================================================================

def lozenge(k, c, w, h, y0, key, t=0.24, d=0.16):
    """A flat diamond outline on a face that looks at the viewer."""
    x, z = c
    q = lambda f, y: [V(x, y, z - h / 2 * f), V(x + w / 2 * f, y, z), V(x, y, z + h / 2 * f), V(x - w / 2 * f, y, z)]
    f = 1 - t * 2.4 / min(w, h)
    rows = [q(1, y0 - d * 0.5), q(f, y0 - d * 0.5), q(f, y0 + d), q(1, y0 + d)]
    for i in range(4):                                        # mitred, so that no gaps show at the corners
        k.loft([[r[i] for r in rows], [r[(i + 1) % 4] for r in rows]], key)


def deepgate(s):
    """The old Agartha gate: worked pale stone and gold, taken over by crystal, root, mushroom and frost."""
    k, rng = s.k, s.rng
    half = W1.GATE_OPENING / 2
    g = s.part("GlowCyan")

    def slab(x, z0, z1, w0, d0, w1, d1, key, ch=0.5):         # a course with cut corners
        ring = lambda z, w, d: [V(x + a * w / 2 - math.copysign(ch, a) * (1 - m), b * d / 2 - math.copysign(ch, b) * m, z)
                                for a, b, m in ((-1, -1, 1), (-1, -1, 0), (1, -1, 0), (1, -1, 1), (1, 1, 1), (1, 1, 0), (-1, 1, 0), (-1, 1, 1))]
        k.loft([ring(z0, w0, d0), ring(z1, w1, d1)], key, bevel=0.09)

    for e in (-1, 1):
        px = e * (half + 2.9)
        slab(px, 0, 1.7, 6.2, 6.0, 6.0, 5.8, "dk_stone_deep")
        slab(px, 1.6, 2.7, 5.4, 5.2, 5.0, 4.8, "dk_stone")
        z, i = 2.6, 0
        for h in (4.3, 4.7, 4.4, 3.4):                         # the shaft, in four tall drums
            q = 1 - 0.016 * z
            slab(px, z, z + h - 0.10, 4.5 * q, 4.3 * q, 4.5 * (q - 0.016 * h), 4.3 * (q - 0.016 * h), ("dk_stone", "dk_stone_pale")[i % 2])
            z, i = z + h, i + 1
        for zz, w in ((6.9, 4.42), (16.0, 3.86)):               # gold bands
            slab(px, zz - 0.42, zz + 0.42, w, w - 0.2, w, w - 0.2, "dk_gold", 0.42)
            slab(px, zz - 0.66, zz - 0.40, w - 0.16, w - 0.36, w - 0.16, w - 0.36, "dk_golddark", 0.42)
        lozenge(k, (px, 11.5), 2.1, 5.4, -1.92, "dk_gold")
        k.prism([(px - 0.42, 11.5), (px, 10.2), (px + 0.42, 11.5), (px, 12.8)], -2.12, -1.5, "dk_golddark", axis="Y", bevel=0.05)
        for z0, sgn in ((7.75, 1), (15.2, -1)):                # chevrons above and below the diamond
            for q in (0, 0.62):
                y0 = -2.06 if sgn > 0 else -1.86
                for f in (-1, 1):
                    k.beam((px + f * 1.15, y0 + 0.02, z0 + sgn * (q + 0.62)), (px, y0, z0 + sgn * q), 0.2, 0.2, (0, -1, 0), "dk_gold", 0.03, ext=0.06)
        # capital: three steps out, with a gold line between
        slab(px, 19.2, 20.0, 4.0, 3.9, 4.8, 4.6, "dk_stone")
        slab(px, 19.95, 20.3, 4.9, 4.7, 4.9, 4.7, "dk_gold")
        slab(px, 20.25, 21.3, 5.6, 5.2, 5.8, 5.4, "dk_stone_pale")
        # lantern: one crystal in a gold frame on a bracket
        lx = e * (half + 1.9 - 3.9)
        k.tube(sm([V(px - e * 1.6, -0.9, 11.2), V(px - e * 2.9, -0.9, 11.5), V(px - e * 3.6, -0.9, 12.5), V(lx, -0.9, 12.7), V(lx, -0.9, 12.1)]), 0.17, "dk_gold", 7)
        k.lathe([(0.0, 2.55), (0.2, 2.3), (0.86, 1.9), (0.8, 1.72), (0.0, 1.72)], 6, "dk_gold", at=(lx, -0.9, 9.7))
        k.lathe([(0.0, -0.55), (0.42, -0.25), (0.72, 0.0), (0.66, 0.14), (0.0, 0.14)], 6, "dk_gold", at=(lx, -0.9, 9.7))
        for j in range(3):
            a = TAU * (j + 0.25) / 3 + 0.26
            c, si = math.cos(a), math.sin(a)
            k.beam((lx + 0.68 * c, -0.9 + 0.68 * si, 9.75), (lx + 0.76 * c, -0.9 + 0.76 * si, 11.5), 0.13, 0.13, (c, si, 0), "dk_gold", 0.02)
        g.loft([[V(lx + r * math.cos(TAU * j / 6), -0.9 + r * math.sin(TAU * j / 6), 9.7 + zz) for j in range(6)] for r, zz in ((0.12, 0.12), (0.5, 0.55), (0.52, 1.12), (0.1, 1.74))], "deep_glow")

    # the lintel: long stones that rise towards the middle, a gold line let into them, a coping on top
    zu = lambda x: 20.2 + 0.7 * (1 - min(1, abs(x) / 22) ** 2)
    xs = [-26.0, -20.4, -14.6, -9.2, -3.7, 3.7, 9.2, 14.6, 20.4, 26.0]
    for i in range(9):
        a, b = xs[i] + 0.06, xs[i + 1] - 0.06
        if i in (0, 8):
            a, b = (a + 0.6, b) if i == 0 else (a, b - 0.6)
        t = 2.5 + (0.5 if i in (3, 5) else 0) + (1.1 if i == 4 else 0)
        base = 1.0 if i in (0, 8) else 0
        ring = lambda y, dz: [V(a, y, zu(a) + base + dz), V(b, y, zu(b) + base + dz), V(b, y, zu(b) + t - dz), V(a, y, zu(a) + t - dz)]
        k.loft([ring(-1.55, 0.0), ring(1.55, 0.0)], ("dk_stone", "dk_stone_pale")[i % 2], bevel=0.16)
        if i not in (0, 4, 8):
            for z in (0.62, 1.86):
                k.beam((a + 0.25, -1.56, zu(a) + z), (b - 0.25, -1.56, zu(b) + z), 0.2, 0.16, (0, -1, 0), "dk_gold", 0.03)
            m = (a + b) / 2
            lozenge(k, (m, zu(m) + 1.24), 2.3, 0.86, -1.56, "dk_gold", 0.16)
            k.loft([[V(q, y, zu(q) + t + z) for q, y, z in ((a - 0.1, sy, 0), (b + 0.1, sy, 0), (b + 0.1, sy * 0.82, 0.5), (a - 0.1, sy * 0.82, 0.5))] for sy in (-1.95, 1.95)], "dk_stone_deep", bevel=0.1)
    # the great cut crystal in its gold setting
    c = V(0, -0.7, 23.7)
    ring = lambda y, w, h: [c + V(w * a, y, h * b) for a, b in ((0, -1), (0.72, -0.56), (1, 0.12), (0.66, 0.62), (0, 1), (-0.66, 0.62), (-1, 0.12), (-0.72, -0.56))]
    k.loft([ring(-1.75, 1.15, 1.75), ring(-0.95, 2.1, 3.0), ring(0.1, 2.5, 3.55), ring(1.2, 2.1, 3.0), ring(1.9, 1.1, 1.7)], "dk_gem")
    o, i_ = ring(0.05, 3.0, 4.1), ring(0.05, 2.45, 3.5)
    for j in range(8):                                        # the setting: a gold ring in eight straight pieces
        j2 = (j + 1) % 8
        k.loft([[o[j] + V(0, -0.5, 0), o[j2] + V(0, -0.5, 0), i_[j2] + V(0, -0.62, 0), i_[j] + V(0, -0.62, 0)],
                [o[j] + V(0, 0.9, 0), o[j2] + V(0, 0.9, 0), i_[j2] + V(0, 0.9, 0), i_[j] + V(0, 0.9, 0)]], "dk_gold", bevel=0.05)
    for e in (-1, 1):                                         # stone wings that hold it
        k.prism([(e * 2.6, 22.9), (e * 9.0, 23.0), (e * 8.4, 23.9), (e * 5.4, 24.6), (e * 3.9, 26.4), (e * 2.7, 26.2)], -1.1, 1.2, "dk_stone", axis="Y", bevel=0.18)
        k.beam((e * 8.0, -1.12, 23.55), (e * 5.2, -1.12, 24.1), 0.18, 0.14, (0, -1, 0), "dk_gold", 0.03)
        k.beam((e * 5.2, -1.12, 24.1), (e * 3.75, -1.12, 25.8), 0.18, 0.14, (0, -1, 0), "dk_gold", 0.03, ext=0.05)

    # name board, exactly where World 1 has it
    for x in (-6.6, 6.6):
        k.tube([(x, -0.6, 21.0), (x, -0.6, 18.9)], 0.16, "dk_gold", 6)
    k.box((17.4, 0.55, 5.4), (0, -0.45, 16.3), "dk_stone", 0.15)
    s.part("Sign").box((16.4, 0.35, 4.4), (0, -0.75, 16.3), "oak", 0.08)
    for e in (-1, 1):
        for z, dz in ((19.0, 1), (13.6, -1)):                   # gold corners
            k.prism([(e * 8.9, z), (e * 6.6, z), (e * 6.9, z - dz * 0.42), (e * 8.45, z - dz * 0.42), (e * 8.45, z - dz * 1.7), (e * 8.9, z - dz * 2.0)], -0.98, 0.0, "dk_gold", axis="Y", bevel=0.05)

    # left: two great shards; right: a root that climbs the post and lies along the lintel, and one of ice
    shard(k, (-29.6, 1.4, -0.3), (-26.6, 0.8, 23.6), 2.0, "dk_gemviolet", turn=0.3)
    shard(k, (-29.4, -2.6, -0.3), (-33.0, -4.6, 13.4), 1.55, "dk_gemcyan", turn=0.9)
    shard(k, (-25.6, -3.6, -0.3), (-24.8, -5.4, 7.0), 0.95, "dk_gemviolet", turn=0.1)
    shard(k, (30.8, 1.6, -0.3), (34.2, 1.0, 14.6), 1.7, "deep_ice", turn=0.5)
    shard(k, (28.6, -3.2, -0.3), (29.8, -4.8, 7.4), 1.0, "deep_ice", turn=0.2)
    px = half + 2.9
    spin = [(px + 8.0, -2.4, -0.9), (px + 5.6, -2.8, 0.8), (px + 2.6, -3.0, 2.6)]
    for j in range(9):
        a = -1.25 - j * 0.62
        c, rr = math.cos(a), 2.95 - 0.045 * j
        spin.append((px + rr * c * (0.84 if c < 0 else 1.0), rr * math.sin(a), 3.6 + j * 1.12))
    spin += [(px + 2.75, -0.9, 15.0), (px + 2.9, -1.5, 17.4), (px + 3.6, -1.6, 19.6), (px + 3.1, -2.2, 21.6), (px + 0.8, -2.5, 22.3), (px - 2.6, -2.4, 22.8), (18.6, -2.2, 23.8), (15.2, -2.0, 24.3), (12.4, -2.4, 23.6), (11.3, -2.6, 22.0), (11.8, -2.5, 20.3)]
    root(k, spin, [0.5, 1.15, 0.95, 0.85, 0.72, 0.62, 0.5, 0.14], sides=9)
    root(k, [(px + 4.4, -2.5, 1.5), (px + 2.5, -3.6, 1.5), (px + 0.8, -4.9, 0.6), (px + 0.1, -5.8, -0.5)], [0.12, 0.66, 0.45, 0.15], sides=7)
    root(k, [(px + 3.2, -1.7, 20.0), (px + 4.4, -2.2, 20.7), (px + 5.2, -2.4, 19.2), (px + 4.9, -2.3, 17.2), (px + 5.4, -2.2, 15.4)], [0.35, 0.42, 0.3, 0.1], sides=7)

    # rock, moss, mushrooms and a little snow
    for x, y, a, b, c_, kk in ((-31.4, 0.6, 9.0, 8.2, 4.6, "dk_rock"), (-36.0, 0.8, 6.0, 6.6, 2.8, "dk_rock"), (32.4, 0.8, 8.6, 8.0, 5.0, "dk_rock"), (36.6, 0.4, 5.6, 6.0, 2.6, "dk_frost"),
                               (-27.4, -4.4, 5.0, 3.6, 1.5, "dk_rock"), (29.6, -4.2, 5.2, 3.4, 1.7, "dk_rock")):
        s.rock((a, b, c_), (x, y, 0), kk)
    shroom(s, -30.6, -5.4, 4.6, 2.3, "dk_cap_teal", (-0.8, -0.3))
    shroom(s, -26.4, -6.2, 2.4, 1.35, "dk_cap_violet", (0.4, -0.2))
    shroom(s, 33.6, -4.6, 3.8, 2.0, "dk_cap_violet", (0.7, -0.3))
    shroom(s, 30.4, -6.6, 2.0, 1.2, "dk_cap_teal", (-0.3, -0.2))
    def lay(x0, x1, z0, z1, d, *a, **q):                      # over the straight edge of a coping stone
        m = 7
        lip = [V(x0 + (x1 - x0) * i / m, -d, z0 + (z1 - z0) * i / m) for i in range(m + 1)] + [V(x1 - (x1 - x0) * i / m, d, z1 + (z0 - z1) * i / m) for i in range(m + 1)]
        for i in (0, m, m + 1, 2 * m + 1):                    # rounded ends
            lip[i].y *= 0.88
        drape(s, lip, *a, **q)
    lay(-20.2, -10.6, zu(20) + 3.0, zu(10.6) + 3.0, 1.93, 0.55, 1.9, tongues=3)
    lay(20.7, 25.3, 22.72, 22.72, 1.6, 0.7, 1.2, "deep_snow", tongues=2)
    lay(-25.3, -20.7, 22.72, 22.72, 1.6, 0.7, 1.1, "deep_snow", tongues=2)
    s.weight = 1.0


# ===========================================================================
# Wall rocks
# ===========================================================================

def flow(s, pts, r0, r1, r2, key="dk_bare", sides=8):
    """A pillar of flowstone between floor and overhang, thin in the waist."""
    pts = sm([V(*p) for p in pts])
    n = len(pts) - 1
    rad = [(r0 + (r1 - r0) * math.sin(min(1, 2 * i / n) * math.pi / 2)) if i * 2 <= n else (r1 + (r2 - r1) * (2 * i / n - 1) ** 2) for i in range(n + 1)]
    s.k.tube(pts, [r * s.rng.uniform(0.95, 1.06) for r in rad], key, sides)


def cliff_a(s):
    """Three worn towers stepping back, the left one with a deep overhang; violet crystals on a block in front."""
    a = buttress(s, (-10.6, 0.8, 0), (15.0, 12.8, 19.4), ((1.5, 1.0), (1.3, 0.80), (0.9, 1.06), (0.9, 0.72)), yaw=0.08, dip=-0.05)
    b = buttress(s, (1.6, 2.2, 0), (15.4, 12.6, 25.8), ((1.1, 1.0), (0.8, 0.88), (0.6, 1.0), (2.0, 0.78), (0.9, 0.90)), lean=(-1.0, 0.6), yaw=-0.1)
    c = buttress(s, (12.6, 1.0, 0), (12.6, 12.0, 16.6), ((1.1, 1.0), (1.2, 0.84), (0.8, 0.98), (0.6, 0.66)), yaw=0.15, dip=0.07)
    f = buttress(s, (4.6, -5.6, 0), (9.6, 6.2, 4.4), ((1.0, 1.0), (0.7, 0.84)), n=11)
    s.rock((6.4, 5.0, 3.4), (-15.4, -5.4, 0), "dk_rock")
    s.rock((9.0, 8.0, 7.0), (7.0, 3.6, 14.0), "dk_rock")
    drape(s, a[2], 0.5, 2.0)
    drape(s, b[2], 0.45, 1.6, tongues=2)
    drape(s, b[4], 0.5, 1.7)
    drape(s, c[2], 0.5, 1.7, tongues=2)
    shard(s.k, (6.0, -5.6, 3.4), (8.0, -7.2, 13.2), 1.45, "dk_gemviolet", turn=0.2)
    shard(s.k, (3.6, -6.0, 3.4), (1.6, -7.8, 9.4), 1.0, "dk_gemviolet", turn=0.9)
    s.weight = 0.75


def cliff_b(s):
    """One leaning tower under a broad brow; cyan crystals high on its shoulder."""
    a = buttress(s, (-6.4, 1.0, 0), (15.2, 12.8, 26.6), ((1.1, 1.0), (1.9, 0.86), (0.6, 0.98), (1.6, 0.74), (0.9, 1.04), (0.6, 0.62)), lean=(3.4, 0.4), yaw=-0.08, dip=0.06)
    b = buttress(s, (7.4, 1.6, 0), (15.0, 11.8, 11.6), ((1.2, 1.0), (1.2, 0.82), (0.8, 0.96)), yaw=0.12, dip=-0.05)
    buttress(s, (-9.6, -5.2, 0), (8.4, 5.6, 5.0), ((1.0, 1.0), (0.6, 0.8)), n=11)
    s.rock((8.4, 8.6, 15.0), (1.6, 3.0, 5.0), "dk_rock", tilt=-0.05)
    s.rock((6.8, 5.0, 2.8), (9.8, -5.8, 0), "dk_rock")
    s.rock((4.0, 3.2, 1.7), (1.0, -6.8, 0), "dk_rock")
    drape(s, a[4], 0.55, 2.4)
    drape(s, a[2], 0.4, 1.5, tongues=2)
    drape(s, b[0], 0.45, 1.5, tongues=2)
    drape(s, b[2], 0.5, 1.8, tongues=2)
    shard(s.k, (8.6, -0.6, 10.8), (11.2, -2.0, 21.4), 1.45, "dk_gemcyan", turn=0.3)
    shard(s.k, (6.4, -1.6, 10.8), (5.6, -3.6, 16.8), 1.0, "dk_gemcyan", turn=1.0)
    s.weight = 0.75


def cliff_c(s):
    """A long wall with a shady gallery under one broad lip, held up by flowstone; pink crystals stand in the shade."""
    a = buttress(s, (-16.4, 1.0, 0), (14.2, 12.8, 21.4), ((1.3, 1.0), (1.3, 0.84), (0.8, 1.0), (0.9, 0.74)), yaw=0.08, dip=0.05, n=12)
    b = buttress(s, (16.8, 1.0, 0), (13.6, 12.6, 17.6), ((1.1, 1.0), (1.3, 0.82), (0.9, 0.96)), yaw=-0.1, dip=-0.06, n=12)
    f = buttress(s, (0.4, 1.0, 0), (25.0, 11.6, 5.0), ((1.0, 1.0),), n=14, dip=0.0)
    buttress(s, (0.2, 5.0, 4.0), (25.0, 6.6, 11.0), ((1.0, 1.0), (0.9, 0.98)), "dk_bare", n=11)
    r = buttress(s, (0.6, 0.6, 13.8), (28.0, 13.8, 5.4), ((0.5, 0.90), (1.0, 1.0)), n=15, dip=0.015)
    t = buttress(s, (-4.4, 2.8, 18.6), (14.6, 9.6, 8.2), ((1.0, 1.0), (0.8, 0.74)), lean=(0.8, 0.0))
    s.rock((9.6, 8.0, 5.0), (8.4, 2.8, 18.4), "dk_rock")
    s.rock((8.4, 5.0, 3.2), (-9.6, -6.2, 0), "dk_rock")
    flow(s, ((-7.0, -1.6, 3.8), (-6.5, -2.0, 9.2), (-7.0, -1.8, 15.0)), 1.6, 0.95, 2.2)
    flow(s, ((7.6, -1.4, 3.8), (7.2, -1.8, 9.6), (7.8, -1.6, 15.0)), 1.35, 0.7, 1.8)
    drape(s, r[1], 0.55, 2.3, tongues=3)
    drape(s, a[2], 0.5, 1.9)
    drape(s, b[2], 0.5, 1.8, tongues=2)
    drape(s, t[1], 0.5, 1.6, tongues=2)
    shard(s.k, (1.0, -1.6, 4.0), (3.0, -3.6, 12.2), 1.3, "deep_pink", turn=0.2)
    shard(s.k, (-1.6, -2.0, 4.0), (-3.4, -4.2, 9.4), 0.95, "deep_pink", turn=0.8)
    s.weight = 0.75


# ===========================================================================
# Tunnel mouths
# ===========================================================================

def mound(s, H, S, crown="dk_rock", moss="dk_moss"):
    """The hill round a throat: jambs and layered shoulders beside it, boulders round the arch and a crown over it."""
    rng = s.rng
    for e in (-1, 1):
        for x, y, a, b, c, t in ((H + 3.1, -6.2, 6.6, 7.4, 12.0, 0.0), (H + 3.6, 0.6, 8.0, 12.0, 14.5, 0.0)):
            s.rock((a, b, c * rng.uniform(0.95, 1.05)), (e * x, y, 0), "dk_bare", tilt=t)
        a = buttress(s, (e * (H + 9.0), -0.4, 0), (11.4, 12.8, 15.4 + e * 0.8), ((1.2, 1.0), (1.1, 0.84), (0.8, 1.0)), yaw=e * 0.1, dip=-e * 0.05)
        b = buttress(s, (e * (H + 14.6), 0.6, 0), (9.6, 10.6, 9.6 - e * 0.8), ((1.0, 1.0), (0.9, 0.86)), yaw=-e * 0.1, n=11, dip=-e * 0.08)
        drape(s, a[2], 0.5, 1.7, moss, tongues=2)
        drape(s, b[1], 0.45, 1.5, moss, tongues=2)
        s.rock((13.0, 7.0, 17.5), (e * (H + 6.6), 4.6, 0), "dk_rock")
    SV.rock_ring(s, H, S, "dk_bare", 7)
    s.rock((14, 12, 8.0), (-9.4, 2, 13.4), "dk_rock")
    s.rock((14, 12, 8.6), (9.2, 2, 13.4), "dk_rock")
    a = buttress(s, (0.2, 1.4, 17.0), (22.0, 12.6, 5.6), ((0.6, 0.94), (1.0, 1.0)), crown, n=14, dip=0.02)
    b = buttress(s, (-1.8, 2.6, 21.8), (13.4, 9.4, 5.4), ((0.8, 0.92), (0.9, 1.0)), crown, lean=(0.6, 0), dip=-0.04)
    return a[1], b[1]


def mouth_a(s):
    """A tunnel between great leaning crystals."""
    k = s.k
    H, S = JP.tunnel(s, "deep_a", "dk_throat")
    lo, hi = mound(s, H, S)
    drape(s, lo, 0.5, 1.6)
    drape(s, hi, 0.5, 1.8)
    for a, b, r, kk, t in (((-14.6, -10.2, -0.4), (-5.0, -11.6, 27.4), 2.4, "dk_gemviolet", 0.2), ((14.4, -10.4, -0.4), (7.2, -11.2, 23.0), 2.1, "dk_gemcyan", 0.7),
                           ((-18.4, -8.8, -0.4), (-19.8, -10.6, 19.0), 1.8, "dk_gemcyan", 0.5), ((18.6, -8.4, -0.4), (22.2, -9.8, 16.4), 1.75, "dk_gemviolet", 0.1),
                           ((-21.4, -9.0, -0.4), (-27.0, -11.4, 9.6), 1.3, "dk_gemviolet", 0.9), ((4.8, -0.6, 22.0), (8.4, -2.0, 29.2), 1.35, "dk_gemviolet", 0.4)):
        shard(k, a, b, r, kk, turn=t)
    g = s.part("GlowCyan")
    shard(g, (-17.0, -11.8, 0.6), (-16.4, -13.8, 5.8), 0.72, "deep_glow", turn=0.3)
    shard(g, (17.0, -11.4, 0.6), (18.0, -13.6, 6.2), 0.78, "deep_glow", turn=0.6)
    for x, y, a, b, c in ((-16.6, -11.6, 7.4, 4.8, 2.4), (16.4, -11.4, 7.0, 4.6, 2.2), (-23.0, -8.8, 5.4, 4.8, 2.4), (22.4, -8.6, 5.6, 4.8, 2.8)):
        s.rock((a, b, c), (x, y, 0), "dk_rock")
    clear_opening(s, H, S)
    s.weight = 0.85


def mouth_b(s):
    """A tunnel in rock under one giant arched root, with glowcaps on its back and frost on the highest stones."""
    k = s.k
    H, S = JP.tunnel(s, "deep_b", "dk_throat")
    lo, hi = mound(s, H, S, "dk_frost")
    drape(s, hi, 0.6, 1.5, "deep_snow", tongues=2)
    root(k, [(-23.4, -13.4, -1.2), (-19.4, -12.0, 0.8), (-16.0, -11.0, 5.0), (-13.6, -10.8, 11.0), (-9.8, -10.7, 17.0), (-3.6, -10.7, 20.6), (3.8, -10.6, 20.6), (9.6, -10.6, 16.8), (13.0, -10.8, 11.0), (14.6, -11.0, 5.4), (17.2, -11.8, 1.0), (21.0, -13.0, -1.2)],
         [0.5, 2.1, 2.5, 2.4, 2.2, 2.1, 2.0, 1.8, 0.4], sides=14, lobes=4, twist=0.12, depth=0.12)
    root(k, [(-12.6, -11.8, -0.8), (-13.2, -12.4, 3.0), (-14.8, -13.0, 8.0), (-13.4, -13.0, 13.4), (-9.2, -11.4, 19.6), (-3.6, -9.6, 22.8), (3.0, -9.4, 22.8), (9.0, -11.4, 19.4), (12.6, -12.9, 13.6), (14.4, -13.2, 8.0), (12.8, -12.8, 3.0), (12.0, -12.6, -0.8)],
         [0.5, 0.95, 1.0, 0.95, 0.85, 0.8, 0.4], sides=9)
    root(k, [(-13.0, -10.0, 13.6), (-18.0, -9.0, 15.0), (-22.4, -8.0, 12.6), (-25.0, -8.0, 7.0), (-25.6, -9.0, 2.0), (-27.0, -10.4, -0.8)], [1.3, 1.1, 0.9, 0.75, 0.3], sides=9)
    root(k, [(12.0, -10.0, 13.8), (16.8, -8.6, 15.4), (21.2, -7.8, 13.0), (23.6, -8.0, 7.4), (24.4, -9.0, 2.0), (25.8, -10.4, -0.8)], [1.1, 0.95, 0.8, 0.65, 0.25], sides=8)
    for q, r in ((((-17.0, -11.4, 3.6), (-17.2, -13.6, 2.4), (-17.0, -15.4, 0.6), (-17.2, -16.8, -0.7)), 1.2), (((15.4, -11.4, 3.8), (15.4, -13.4, 2.4), (15.8, -15.0, 0.6), (15.6, -16.2, -0.7)), 1.0)):
        root(k, q, [r, r * 0.8, r * 0.55, r * 0.25], sides=8)
    shroom(s, -9.6, -11.4, 3.8, 3.3, "dk_cap_teal", (-1.0, -0.6), z=18.4, sides=22, glow="GlowCyan")
    shroom(s, -4.0, -11.0, 2.2, 1.8, "dk_cap_violet", (0.4, -0.5), z=21.8)
    shroom(s, 9.6, -11.2, 3.0, 2.5, "dk_cap_violet", (0.9, -0.6), z=18.0, sides=20)
    shroom(s, 20.8, -12.4, 6.2, 3.2, "dk_cap_teal", (0.8, -0.5), sides=22, glow="GlowCyan")
    shroom(s, -21.2, -14.6, 3.0, 1.7, "dk_cap_violet", (-0.5, -0.3))
    for x, y, a, b, c in ((-23.4, -8.8, 5.6, 4.6, 2.6), (22.4, -8.8, 5.6, 4.8, 2.2)):
        s.rock((a, b, c), (x, y, 0), "dk_rock")
    clear_opening(s, H, S)
    s.weight = 0.85


def grounded(fn, seed):
    """The same shapes whatever pack they land in; what reaches below the floor is cut off flat at z = 0."""
    def build(s):
        s.rng.seed(seed)
        fn(s)
        for kit in s.kits.values():
            for v in kit.bm.verts:
                v.co.z = max(0.0, v.co.z)
            under = [f for f in kit.bm.faces if all(v.co.z == 0.0 for v in f.verts)]
            bmesh.ops.delete(kit.bm, geom=under, context="FACES")
    return build


MODELS = {n: grounded(f, seed) for n, f, seed in (("DeepGate", deepgate, 100), ("DeepCliff_A", cliff_a, 107), ("DeepCliff_B", cliff_b, 114), ("DeepCliff_C", cliff_c, 121),
                                      ("DeepMouth_A", mouth_a, 128), ("DeepMouth_B", mouth_b, 135))}
MODELS = {n: trimmed(f, against=n != "DeepGate") for n, f in MODELS.items()}
PACKS = {"Deep": ["DeepGate", "DeepCliff_A", "DeepCliff_B", "DeepCliff_C"], "DeepMouths": ["DeepMouth_A", "DeepMouth_B"]}


def textures():
    void_textures()
