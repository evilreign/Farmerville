"""World 2, zone 4: Glowcap Forest. An underground forest of giant glowing mushrooms, teal dusk, soft moss, still water.

MODELS = {"Name": builder(site)}; the pack calls them W2_Glow<Name>. Front faces -Y, base at z = 0, 1 unit = 1 stud.
The Hanging* models hang: their top is the ceiling.

Alex has trypophobia: caps are plain, with a soft rim or broad stripes. No spots, no gills, no holes, nothing in rows of dots.

How the round pieces get smooth paint: `skin` (stems, caps, blades) writes a vector on every vertex ("glow_uv": x and y round the
piece, and t from its middle or foot to its rim or tip), and the paint kind `glowgrad` colours by it. It survives the pack's bake.
"""
import math
import random

from mathutils.bvhtree import BVHTree

from world2_deep_common import *
import buildings as B
import world1_props as P

LAYER = "glow_uv"


# ---------------------------------------------------------------------------
# Paint
# ---------------------------------------------------------------------------
def k_glowgrad(N, c0, c1, c2, mid=0.5, streak=0.0, stripes=0, cs=None, amount=0.6, moss=None, moss_h=0.2):
    """Three soft colours from t = 0 to t = 1. streak: faint long fibres. stripes: that many broad soft rays of cs. moss: colour creeping up from the foot."""
    a = N.new("ShaderNodeAttribute", attribute_name=LAYER)
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(a.outputs["Vector"], sp.inputs[0])
    x, y, t = sp.outputs[0], sp.outputs[1], sp.outputs[2]
    soft = N.vnoise(N.obj, 0.16, 1.0)
    tt = N.math("ADD", t, N.math("MULTIPLY", N.math("SUBTRACT", soft, 0.5), 0.10))
    col = N.mix(N.maprange(tt, 0.0, mid), srgb(c0), srgb(c1))
    col = N.mix(N.maprange(tt, mid, 1.0), col, srgb(c2))
    if stripes:
        ang = N.math("ARCTAN2", y, x)
        w = N.math("SINE", N.math("ADD", N.math("MULTIPLY", ang, float(stripes)), N.math("MULTIPLY", N.math("SUBTRACT", soft, 0.5), 0.8)))
        f = N.math("MULTIPLY", N.maprange(w, -0.25, 0.55), N.maprange(t, 0.14, 0.5))
        col = N.mix(N.math("MULTIPLY", f, amount), col, srgb(cs))
    if streak:
        n = N.vnoise(N.combine(N.math("MULTIPLY", x, 2.2), N.math("MULTIPLY", y, 2.2), N.math("MULTIPLY", t, 1.3)), 1.5, 2.0)
        col = N.mix(N.maprange(n, 0.42, 0.72, 0.0, streak), col, N.mul(col, 0.62))
    if moss:
        n = N.vnoise(N.obj, 0.32, 2.0)
        m = N.math("ADD", t, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), moss_h * 1.6))
        col = N.mix(N.maprange(m, moss_h, moss_h * 0.45), col, N.mix(N.brush(0.3), N.mul(srgb_node(N, moss), 0.8), srgb(moss)))
    return N.mix(N.math("MULTIPLY", N.brush(0.14), 0.10), col, srgb(c2))


def srgb_node(N, c):
    n = N.new("ShaderNodeRGB")
    n.outputs[0].default_value = srgb(c)
    return n.outputs[0]


def k_glowmoss(N, c0=(36, 104, 112), c1=(84, 176, 156), c2=(128, 206, 172), tag=False):
    """A deep soft cushion: dark at its skirts, pale where it faces up."""
    n = N.math("ADD", N.math("MULTIPLY", N.brush(0.35), 0.5), N.math("MULTIPLY", N.vnoise(N.obj, 0.35, 2.0), 0.5))
    v = N.math("ADD", N.maprange(N.nz, -0.2, 1.0, 0.0, 0.85), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.55), clamp=True)
    if tag:                                                    # on a cap: bright along its crest, deep where it hangs
        a = N.new("ShaderNodeAttribute", attribute_name=LAYER)
        sp = N.new("ShaderNodeSeparateXYZ")
        N.link(a.outputs["Vector"], sp.inputs[0])
        v = N.math("ADD", N.math("MULTIPLY", sp.outputs[2], 0.75), N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 0.7), clamp=True)
    return N.mix(N.maprange(v, 0.55, 1.0), N.mix(N.maprange(v, 0.0, 0.6), srgb(c0), srgb(c1)), srgb(c2))


MOSS = (72, 158, 146)
B.KINDS.update(glowgrad=k_glowgrad, glowmoss=k_glowmoss)
grad = lambda *c, **kw: ("glowgrad", dict(c0=c[0], c1=c[1], c2=c[2], **kw))
B.PAINTS.update({
    "glow_cap_teal": grad((14, 104, 136), (30, 158, 176), (156, 240, 226), mid=0.62, stripes=9, cs=(76, 196, 200), amount=0.4),
    "glow_cap_violet": grad((112, 62, 180), (168, 112, 222), (238, 204, 255), mid=0.62, stripes=7, cs=(196, 146, 240), amount=0.4),
    "glow_cap_rose": grad((186, 62, 132), (230, 112, 172), (255, 208, 226), mid=0.62, stripes=7, cs=(246, 150, 196), amount=0.4),
    "glow_cap_cream": grad((232, 190, 158), (246, 220, 194), (255, 246, 228), mid=0.6),
    "glow_cap_striped": grad((226, 168, 160), (248, 224, 204), (255, 246, 232), mid=0.45, stripes=9, cs=(112, 172, 196), amount=0.72),
    "glow_cap_great": grad((112, 52, 164), (176, 98, 212), (255, 188, 232), mid=0.66, stripes=9, cs=(212, 144, 236), amount=0.5),
    "glow_under": grad((132, 118, 186), (176, 170, 220), (214, 244, 246), mid=0.55),
    "glow_under_rose": grad((168, 118, 176), (220, 172, 212), (255, 226, 238), mid=0.55),
    "glow_stem": grad((124, 122, 176), (214, 204, 228), (242, 236, 248), mid=0.34, streak=0.45, moss=MOSS, moss_h=0.13),
    "glow_stem_warm": grad((150, 124, 158), (232, 212, 214), (252, 240, 234), mid=0.34, streak=0.4, moss=MOSS, moss_h=0.13),
    "glow_stem_plain": grad((140, 132, 184), (214, 204, 228), (242, 236, 248), mid=0.4, streak=0.35),
    "glow_skirt": grad((206, 194, 226), (232, 224, 242), (255, 248, 252), mid=0.5, streak=0.3),
    "glow_torn": grad((250, 236, 226), (228, 204, 214), (184, 160, 196), mid=0.6),
    "glow_veil": grad((34, 98, 106), (66, 156, 148), (158, 230, 196), mid=0.55, streak=0.35),
    "glow_veil_light": grad((62, 146, 138), (104, 192, 162), (184, 238, 200), mid=0.55, streak=0.25),
    "glow_veil_violet": grad((74, 62, 130), (120, 108, 188), (190, 186, 240), mid=0.55, streak=0.35),
    "glow_fern": grad((30, 112, 116), (70, 180, 154), (178, 242, 186), mid=0.5),
    "glow_fern_violet": grad((62, 62, 136), (104, 108, 194), (184, 188, 250), mid=0.55),
    "glow_reed": grad((26, 96, 110), (44, 144, 146), (110, 206, 190), mid=0.6),
    "glow_foot": grad((222, 212, 232), (178, 168, 210), (84, 138, 146), mid=0.45, streak=0.45),
    "glow_root": grad((88, 76, 116), (128, 108, 140), (168, 146, 170), mid=0.5, streak=0.7),
    "glow_root_moss": grad((92, 80, 120), (132, 112, 146), (150, 128, 156), mid=0.5, streak=0.7, moss=MOSS, moss_h=0.2),
    "glow_moss": ("glowmoss", dict()),
    "glow_moss_deep": ("glowmoss", dict(c0=(30, 84, 104), c1=(58, 140, 142), c2=(112, 194, 176))),
    "glow_moss_cap": ("glowmoss", dict(c0=(30, 104, 112), c1=(78, 172, 150), c2=(152, 224, 170), tag=True)),
    "glow_pad": sol((58, 150, 128), (122, 206, 158), 0.5), "glow_pad_rim": sol((140, 214, 176), (178, 234, 200), 0.5),
    "glow_water": ("solid", dict(c0=(34, 118, 146), c1=(74, 178, 194), scale=0.12)),
    "glow_rock": ("deeprock", dict(c0=(88, 98, 142), c1=(160, 172, 208), cap=(96, 180, 158), moss=0.80)), "glow_rock_bare": ("deeprock", dict(c0=(100, 108, 148), c1=(172, 182, 212), moss=1.9)),
    "glow_wall": ("plaster", dict(c0=(226, 208, 206), c1=(252, 240, 228))),
    "glow_wood": ("planks", dict(c0=(138, 94, 74), c1=(180, 130, 98), w=6.0, mode="h", gap=(100, 68, 58), grain=0.9)),
    "glow_deck": ("planks", dict(c0=(164, 116, 84), c1=(206, 158, 114), w=5.0, mode="h", gap=(110, 76, 60), grain=0.8)),
    "glow_door": ("planks", dict(c0=(34, 118, 128), c1=(62, 152, 154), w=0.62, mode="v", gap=(22, 74, 88))),
    "glow_door_plum": ("planks", dict(c0=(128, 66, 130), c1=(164, 96, 158), w=0.62, mode="v", gap=(82, 42, 88))),
})
for _k in list(B.PAINTS):
    if _k.startswith("glow_") and B.PAINTS[_k][0] in ("glowgrad", "glowmoss"):
        B.FINISH[_k] = dict(ao_amt=0.42, edge_amt=0.0, top=0.03)          # round things: the edge paint would show their facets
B.FINISH["glow_water"] = dict(ao_amt=0.2, edge_amt=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
FRONT_A = -math.pi / 2                                                     # the angle that faces the viewer
CS = lambda a: V(math.cos(a), math.sin(a), 0)
lerp = lambda a, b, t: a + (b - a) * t


def crv(pts, n):
    """n + 1 points along a smooth curve through pts (numbers or vectors)."""
    m, out = len(pts) - 1, []
    for i in range(n + 1):
        u = min(i / n * m, m - 1e-6)
        j, t = int(u), u - int(u)
        a, b, c, d = pts[max(j - 1, 0)], pts[j], pts[j + 1], pts[min(j + 2, m)]
        out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def skin(k, rings, tags, keys, closed_ends=(True, True)):
    """One closed skin over rings of points (a ring of one point is a tip). tags: glow_uv for each point. keys: a paint, or one for each gap between rings."""
    bm = k.bm
    lay = bm.verts.layers.float_vector.get(LAYER) or bm.verts.layers.float_vector.new(LAYER)
    vr = []
    for ring, tg in zip(rings, tags):
        vs = []
        for p, t in zip(ring, tg):
            v = bm.verts.new(p)
            v[lay] = t
            vs.append(v)
        vr.append(vs)
    for i in range(len(vr) - 1):
        a, b, idx = vr[i], vr[i + 1], k.mi(keys if isinstance(keys, str) else keys[i])
        n = max(len(a), len(b))
        for j in range(n):
            j2 = (j + 1) % n
            f = (a[0], b[j2], b[j]) if len(a) == 1 else (a[j], a[j2], b[0]) if len(b) == 1 else (a[j], a[j2], b[j2], b[j])
            bm.faces.new(f).material_index = idx
    for vs, want, idx in ((vr[0], closed_ends[0], 0), (vr[-1], closed_ends[1], -1)):
        if want and len(vs) > 2:
            bm.faces.new(vs).material_index = k.mi(keys if isinstance(keys, str) else keys[idx])


class Stem:
    """A smooth trunk along a curve. folds: how many soft lengthwise folds, deep at the foot (amp0) and faint above (amp1)."""

    def __init__(self, k, pts, radii, key="glow_stem", sides=16, n=14, folds=0, amp0=0.0, amp1=0.0, fall=0.3, phase=0.0, end=None, draw=True):
        self.P, self.R = crv([Vector(p) for p in pts], n), crv(list(radii), n)
        self.n, self.folds, self.amp0, self.amp1, self.fall, self.phase = n, folds, amp0, amp1, fall, phase
        self.fr, a = [], None
        for i in range(n + 1):
            d = (self.P[min(i + 1, n)] - self.P[max(i - 1, 0)]).normalized()
            a = (V(1, 0, 0) - d * d.x if abs(d.x) < 0.9 else V(0, 1, 0) - d * d.y).normalized() if a is None else (a - d * a.dot(d)).normalized()
            self.fr.append((d, a, d.cross(a)))
        if draw:
            rings = [[self.at(i / n, TAU * j / sides) for j in range(sides)] for i in range(n + 1)]
            tags = [[(math.cos(TAU * j / sides), math.sin(TAU * j / sides), i / n) for j in range(sides)] for i in range(n + 1)]
            skin(k, rings, tags, key)

    def _lerp(self, t):
        u = max(0.0, min(t, 1.0)) * self.n
        i = min(int(u), self.n - 1)
        return i, u - i

    def at(self, t, a, out=0.0):
        """The point on its skin at height t (0..1) and angle a (0 = +X, counter-clockwise from above)."""
        i, f = self._lerp(t)
        c, r = self.P[i].lerp(self.P[i + 1], f), lerp(self.R[i], self.R[i + 1], f)
        d, x, y = (self.fr[i][j].lerp(self.fr[i + 1][j], f).normalized() for j in range(3))
        if self.folds:
            q = lerp(self.amp0, self.amp1, min(1.0, t / self.fall) ** 0.6)
            r *= 1 + q * (math.cos(self.folds * a + self.phase) + 0.5 * math.sin((self.folds - 2) * a + self.phase * 2.3))
        return c + (x * math.cos(a) + y * math.sin(a)) * (r + out)

    def t_at(self, z):
        return min(range(201), key=lambda i: abs(self.centre(i / 200).z - z)) / 200

    def centre(self, t):
        i, f = self._lerp(t)
        return self.P[i].lerp(self.P[i + 1], f)

    def top(self, tilt=1.0):
        """Where a cap sits: at the end of the stem, leaning with it (tilt: how much)."""
        d = self.fr[-1][0]
        d = UP.lerp(d, tilt).normalized()
        return Matrix.Translation(self.P[-1]) @ UP.rotation_difference(d).to_matrix().to_4x4()


DOME = [(0, .66), (.26, .635), (.52, .54), (.76, .36), (.92, .16), (1.0, 0.0)]
BELL = [(0, 1.62), (.17, 1.55), (.36, 1.30), (.52, .92), (.66, .52), (.82, .20), (1.0, 0.0)]
HAT = [(0, .92), (.16, .86), (.36, .64), (.60, .40), (.84, .20), (1.0, 0.0)]
DISH = [(0, .34), (.14, .32), (.30, .255), (.55, .22), (.80, .13), (1.0, 0.0)]
BUTTON = [(0, 1.12), (.34, 1.07), (.68, .88), (.92, .54), (1.03, .22), (1.0, 0.0)]


class Cap:
    """A mushroom cap, one closed skin: painted top, soft rolled rim, smooth underside. Its middle sits at M's origin, r is its radius."""

    def __init__(self, k, M, r, prof=DOME, key="glow_cap_teal", under="glow_under", sides=28, rings=9, wob=0.03, droop=0.05, seed=1, glow=None,
                 glow_w=0.026, thick=0.06, cup=0.10, lobes=0, scal=0.016):
        rng = random.Random(seed * 77 + 5)
        M = M @ Matrix.Translation((0, 0, -(max(0.0, cup - thick) + 0.02) * r))          # settle it on its stem: no gap underneath
        self.M, self.r, self.ph = M, r, [rng.uniform(0, TAU) for _ in range(4)]
        self.wob, self.droop, self.lobes, self.scal = wob, droop, lobes, scal if lobes else 0.0
        self.q, self.h = crv([p[0] for p in prof], 24), crv([p[1] for p in prof], 24)
        # rings evenly spaced along the profile
        L = [0.0]
        for i in range(24):
            L.append(L[-1] + math.hypot(self.q[i + 1] - self.q[i], self.h[i + 1] - self.h[i]))
        self.L = [v / L[-1] for v in L]
        pro = []
        for g in [0.0, 0.42] + [float(i) for i in range(1, rings + 1)]:      # one more ring close to the top keeps the crown round
            s = L[-1] * g / rings
            j = min(max(0, sum(1 for v in L if v <= s) - 1), 23)
            f = (s - L[j]) / max(1e-6, L[j + 1] - L[j])
            pro.append((lerp(self.q[j], self.q[j + 1], min(f, 1)), lerp(self.h[j], self.h[j + 1], min(f, 1)), g / rings))
        low = [(0.985, -thick * 0.75, 1.0), (0.93, -thick, 0.96), (0.52, -thick + cup * 0.8, 0.52)]
        if sides <= 11:                                       # the little ones on the floor
            low, pro = [(0.95, -thick, 1.0)], [pro[0]] + pro[2:]
        A = [TAU * j / sides for j in range(sides)]
        rr = [[self.loc(q, h, a) for a in A] if q > 1e-4 else [self.M @ V(0, 0, h * r)] for q, h, t in pro + low] + [[self.M @ V(0, 0, (-thick + cup) * r)]]
        tg = [[(math.cos(a) * max(t, 0.02), math.sin(a) * max(t, 0.02), t) for a in A] if q > 1e-4 else [(0, 0, 0)] for q, h, t in pro + low] + [[(0, 0, 0)]]
        skin(k, rr, tg, [key] * (len(pro)) + [under] * len(low))
        if glow is not None:                                  # a soft shining band under the edge
            w, G = glow_w, []
            for q, h in ((0.995, -thick * 0.55), (1.010, -thick * 0.55 - w * 0.85), (0.978, -thick * 0.55 - w * 1.6), (0.93, -thick * 0.9)):
                G.append([self.loc(q, h, a) for a in A])
            skin(glow, G + [G[0]], [[(0, 0, 0)] * sides] * 5, "deep_glow", (False, False))
            import bmesh
            bmesh.ops.remove_doubles(glow.bm, verts=glow.bm.verts[:], dist=1e-4)

    def loc(self, q, h, a, out=0.0):
        p = self.ph
        w = 1 + self.wob * (math.sin(2 * a + p[0]) + 0.6 * math.sin(3 * a + p[1])) * min(1.0, q)
        d = self.droop * (math.sin(2 * a + p[2]) + 0.6 * math.sin(3 * a + p[3])) * q ** 3
        if self.lobes:                                        # broad soft waves round the rim
            e = self.scal * math.cos(self.lobes * a) * min(1.0, q) ** 5
            w, d = w + e, d + e * 0.9
        return self.M @ V(math.cos(a) * q * w * self.r, math.sin(a) * q * w * self.r, (h + d) * self.r + out)

    def top(self, s, a, out=0.0):
        """A point on the upper side, s of the way from the middle (0) to the rim (1) along the skin, `out` off it. Past the rim it hangs down."""
        def at(s, a):
            if s >= 1.0:
                return self.loc(1.0 + min(0.02, (s - 1) * 0.5), -(s - 1.0) * 1.15, a)
            i = next(i for i in range(24) if self.L[i + 1] >= s)
            f = (s - self.L[i]) / max(1e-6, self.L[i + 1] - self.L[i])
            return self.loc(lerp(self.q[i], self.q[i + 1], f), lerp(self.h[i], self.h[i + 1], f), a)
        p = at(s, a)
        if not out:
            return p
        ds = at(s + 0.02, a) - at(max(s - 0.02, 0.0), a)
        n = (at(max(s, 0.03), a + 0.05) - at(max(s, 0.03), a - 0.05)).cross(ds)
        return p - n.normalized() * out

    def rim(self, a, z=-0.04):
        return self.loc(0.97, z, a)

    def moss(self, k, a, span, depth, thick, key="glow_moss_cap", seed=0, n=18, drip=0.13):
        """Moss grown over the rim round angle a (half as wide as `span`, in radians), `depth` of the way up the cap, its lower edge hanging in soft tongues."""
        rng = random.Random(seed * 31 + 7)
        ph = [rng.uniform(0, TAU) for _ in range(4)]
        rr, tg = [], []
        for i in range(n + 1):
            u = 2 * i / n - 1
            e = max(0.0, 1 - u * u) ** 0.6                         # rounded ends
            hi = 1 - depth * e * (0.86 + 0.14 * math.sin(u * 3.2 + ph[0])) + 0.02
            lo = 1.0 + drip * e * max(0.0, 0.62 + 0.50 * math.sin(u * 5.6 + ph[2]))
            b, th = a + u * span, thick * (0.10 + 1.15 * e)
            row = [self.top(hi, b, -0.25), self.top(lerp(hi, 1, 0.06), b, th * 0.62), self.top(lerp(hi, 1, 0.25), b, th), self.top(lerp(hi, 1, 0.65), b, th), self.top(0.995, b, th), self.top(lerp(1.0, lo, 0.65), b, th * 0.85), self.top(lo + 0.01, b, th * 0.3), self.top(lerp(1.0, lo, 0.5), b, -0.3)]
            rr.append(row)
            tg.append([(0, 0, v * e) for v in (0.3, 0.75, 1.0, 0.7, 0.45, 0.2, 0.0, 0.0)])
        skin(k, rr, tg, key)


def skirt(k, M, r0, r1, drop, key="glow_skirt", sides=28, seed=0, ragged=0.35):
    """The ragged ring round a stem: a soft collar falling in a few uneven tongues."""
    rng = random.Random(seed * 13 + 3)
    p = [rng.uniform(0, TAU) for _ in range(3)]
    ln = lambda a: 1 - ragged * 0.5 + ragged * (0.6 * math.sin(3 * a + p[0]) + 0.18 * math.sin(4 * a + p[1]) + 0.35 * math.sin(2 * a + p[2]))
    A = [TAU * j / sides for j in range(sides)]
    rr, tg = [], []
    for q, z, t in ((0.0, 0.10, 0), (0.7, -0.22, 0.5), (1.0, -1.0, 1.0), (0.93, -0.98, 1.0), (0.62, -0.45, 0.5), (-0.1, -0.22, 0.0)):
        rr.append([M @ (CS(a) * lerp(r0, r1, q) + UP * z * drop * (ln(a) if z < -0.1 else 1)) for a in A])
        tg.append([(math.cos(a), math.sin(a), t) for a in A])
    skin(k, rr, tg, key, (True, True))


def mound(k, at, size, key="glow_moss", sides=14, seed=0, yaw=0.0, rings=4):
    """A soft cushion of moss with a wavy outline."""
    rng = random.Random(seed * 17 + 11)
    p = [rng.uniform(0, TAU) for _ in range(3)]
    lean = V(rng.uniform(-0.16, 0.16) * size[0], rng.uniform(-0.16, 0.16) * size[1], 0)
    R, rr, tg = Matrix.Rotation(yaw, 3, "Z"), [], []
    for i in range(rings + 1):
        u = 1 - i / rings
        z = (1 - u ** 2.6) ** 0.8 if u < 1 else 0
        ring = []
        for j in range(sides if u else 1):
            a = TAU * j / sides
            e = 1 + (0.09 * math.sin(2 * a + p[0]) + 0.08 * math.sin(3 * a + p[1]) + 0.04 * math.sin(5 * a + p[2]))
            ring.append(Vector(at) + R @ (V(math.cos(a) * size[0] * u * e, math.sin(a) * size[1] * u * e, z * size[2]) + lean * z))
        rr.append(ring)
        tg.append([(0, 0, 1 - u)] * len(ring))
    skin(k, rr, tg, key, (True, False))


def drape(k, at, size, thick=0.45, key="glow_moss", seed=0, yaw=0.0, drop=1.6, rays=16):
    """Moss lying over whatever is already built at (x, y): it follows the stones and hangs a little way over their edges."""
    bm = k.bm
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    rng = random.Random(seed * 41 + 3)
    p = [rng.uniform(0, TAU) for _ in range(3)]
    hit = lambda x, y: (tree.ray_cast(V(x, y, 200), -UP)[0] or V(0, 0, -99)).z
    z0, rr, tg = hit(at[0], at[1]), [], []
    for u, lift in ((0, 1.0), (0.35, 0.98), (0.62, 0.88), (0.84, 0.62), (0.97, 0.25), (1.0, -0.4)):
        ring = []
        for j in range(rays if u else 1):
            a = TAU * j / rays
            e = 1 + 0.12 * math.sin(2 * a + p[0]) + 0.11 * math.sin(3 * a + p[1]) + 0.05 * math.sin(5 * a + p[2])
            d = Matrix.Rotation(yaw, 3, "Z") @ V(math.cos(a) * size[0] * u * e, math.sin(a) * size[1] * u * e, 0)
            L, z, q = d.length, z0, 0.0
            d = d.normalized() if L else d
            while q < L:                                      # walk outwards to the stone's edge
                h = hit(at[0] + d.x * (q + 0.2), at[1] + d.y * (q + 0.2))
                if h < z - 0.45:
                    break
                z, q = lerp(z, h, 0.6), q + 0.2
            over = max(0.0, L - q)
            f = min(L, q) + min(over, 0.2)
            ring.append(V(at[0] + d.x * f, at[1] + d.y * f, z + thick * lift - min(over * 1.1, drop)) + d * thick * lift * min(1.0, over) * 0.7)
        rr.append(ring)
        tg.append([(0, 0, u)] * len(ring))
    skin(k, rr, tg, key, (False, True))


def torn(k, st, last, reach, key, seed=0, sides=20):
    """The ragged end of a broken stem: its skin runs on in soft uneven tongues, the pale flesh lies inside."""
    rng = random.Random(seed * 29 + 1)
    p = [rng.uniform(0, TAU) for _ in range(3)]
    t = 1.0 if last else 0.0
    d = st.fr[-1][0] if last else -st.fr[0][0]
    c = st.centre(t)
    A = [TAU * j / sides for j in range(sides)]
    e = lambda a: 0.42 + 0.36 * math.sin(2 * a + p[0]) + 0.26 * math.sin(3 * a + p[1]) + 0.16 * math.sin(5 * a + p[2])
    R = lambda q, h: [c.lerp(st.at(t, a), q) + d * h(a) for a in A]
    rr = [R(1.0, lambda a: 0), R(1.02, lambda a: reach * max(0.06, e(a)) * 0.6), R(0.95, lambda a: reach * max(0.10, e(a))), R(0.80, lambda a: reach * max(0.06, e(a)) * 0.55), R(0.55, lambda a: reach * 0.10), R(0.2, lambda a: 0.0)]
    skin(k, rr, [[(math.cos(a), math.sin(a), q) for a in A] for q in (1, 1, 0.9, 0.5, 0.2, 0)], [key, key, "glow_torn", "glow_torn", "glow_torn"])


def collar(k, at, r0, r1, h, key="glow_moss", sides=24, seed=0):
    """Moss banked up round a foot: high against it (radius r0), running out in soft uneven lobes (about r1)."""
    rng = random.Random(seed * 23 + 5)
    p = [rng.uniform(0, TAU) for _ in range(5)]
    A = [TAU * j / sides for j in range(sides)]
    e = lambda a: 1 + 0.11 * math.sin(2 * a + p[0]) + 0.10 * math.sin(3 * a + p[1]) + 0.04 * math.sin(5 * a + p[2])
    g = lambda a: 1 + 0.26 * math.sin(2 * a + p[3]) + 0.20 * math.sin(3 * a + p[4])
    rr = [[Vector(at) + CS(a) * lerp(r0, r1 * e(a), u) + UP * h * z * (g(a) if z else 0) for a in A] for u, z in ((-0.25, 1.05), (0.12, 1.0), (0.42, 0.88), (0.72, 0.62), (0.92, 0.28), (1.0, 0.0))]
    skin(k, rr, [[(0, 0, 0)] * sides] * 6, key)


def blade(k, pts, side, widths, thicks, key, sides=6, n=None):
    """A smooth solid blade along pts: wide along `side`, thin across it. The last width may be 0 for a point."""
    n = n or len(pts) - 1
    Q = crv([Vector(p) for p in pts], n) if n != len(pts) - 1 else [Vector(p) for p in pts]
    W, T = crv(list(widths), n), crv(list(thicks), n)
    side = Vector(side).normalized()
    rr, tg = [], []
    for i in range(n + 1):
        d = (Q[min(i + 1, n)] - Q[max(i - 1, 0)]).normalized()
        b = (side - d * side.dot(d)).normalized()
        m = d.cross(b)
        if i == n and W[i] < 0.03:
            rr.append([Q[i]])
            tg.append([(0, 0, 1)])
            continue
        rr.append([Q[i] + b * math.cos(TAU * j / sides) * max(W[i], 0.02) + m * math.sin(TAU * j / sides) * max(T[i], 0.015) for j in range(sides)])
        tg.append([(math.cos(TAU * j / sides), math.sin(TAU * j / sides), i / n) for j in range(sides)])
    skin(k, rr, tg, key)


def ribbon(k, top, L, w, seed=0, key="glow_veil", face=0.0, n=9, thick=0.15):
    """A long soft ribbon of moss: it sways a little, narrows at its root and has a rounded end."""
    rng = random.Random(seed * 19 + 1)
    p, q, f = rng.uniform(0, TAU), rng.uniform(0, TAU), rng.uniform(4.2, 5.4)
    u, v = CS(face), CS(face + math.pi / 2)
    T_ = [1 - (1 - i / n) ** 1.25 for i in range(n + 1)]                     # closer together towards the end
    sway = min(w * 0.40, L * 0.06)
    pts = [Vector(top) + u * (math.sin(p + t * f) - math.sin(p)) * sway * min(1, t * 2) + v * (math.sin(q + t * f * 0.8) - math.sin(q)) * sway * 0.8 - UP * L * t for t in T_]
    ws = [w * 0.5 * (0.62 + 0.38 * math.sin(min(1.0, t * 1.9) * math.pi / 2)) * (1 - 0.35 * t) * (1 + 0.13 * math.sin(q + t * 8)) * max(0.0, 1 - max(0.0, (t - 0.72) / 0.28) ** 2.4) ** 0.6 for t in T_]
    ws[-1] = 0
    blade(k, pts, u, ws, [thick * w * (1 - 0.55 * t) for t in T_], key, 6)


def root(k, pts, r0, r1, key="glow_root", sides=9, n=12, pw=1.0):
    return Stem(k, pts, [lerp(r0, r1, (i / 6) ** pw) for i in range(7)], key, sides, n, folds=3, amp0=0.07, amp1=0.07)


def mini(k, at, h, r, key="glow_cap_teal", lean=(0.0, 0.0), prof=DOME, seed=1, sides=16, rings=5, stem="glow_stem_plain", ss=8, n=5, under="glow_under", glow=None, fat=0.24):
    """A small mushroom, plain and separate."""
    at = Vector(at)
    top = at + V(lean[0], lean[1], h)
    st = Stem(k, [at - UP * 0.1, at + V(lean[0] * 0.15, lean[1] * 0.15, h * 0.4), top], [r * fat * 1.6, r * fat, r * fat * 0.85], stem, ss, n)
    return Cap(k, st.top(0.7), r, prof, key, under, sides, rings, seed=seed, wob=0.02, droop=0.03, glow=glow, cup=0.06)


def frond(k, at, a, h, curl, w, key="glow_fern", lean=0.35, turns=1.25, n1=7, step=0.62, sides=6):
    """A fern crozier: a smooth blade that rises, bends over and rolls itself up in one big curl of radius `curl`."""
    d, at = CS(a), Vector(at)
    pts, th, p = [], 0.06, at - UP * 0.2
    L = h / math.cos(lean * 0.55)
    for i in range(n1):                                       # the stalk
        pts.append(p.copy())
        th = 0.06 + lean * (i / n1) ** 1.4
        p = p + (d * math.sin(th) + UP * math.cos(th)) * L / n1
    phi, tot, rad = 0.0, turns * TAU, curl
    while phi < tot:                                         # the curl
        pts.append(p.copy())
        rad = curl * math.exp(-0.21 * phi)
        th += step
        phi += step
        p = p + (d * math.sin(th - step / 2) + UP * math.cos(th - step / 2)) * rad * step
    pts.append(p.copy())
    m = len(pts) - 1
    W = [w * (0.55 + 0.9 * math.sin(math.pi * min(1, (i / m) * 0.95 + 0.05)) ** 0.8) * (1 - 0.35 * i / m) for i in range(m + 1)]
    T_ = [w * lerp(0.42, 0.20, i / m) for i in range(m + 1)]
    blade(k, pts, UP.cross(d), W, T_, key, sides)


def arcblade(k, at, a, L, rise, w, key="glow_fern", droop=0.5, n=6, sides=4):
    """A plain broad blade arching outwards."""
    d, at = CS(a), Vector(at)
    pts = [at + d * L * t + UP * (rise * math.sin(min(t * 1.25, 1.35) * math.pi / 2 * 0.95) - rise * droop * max(0, t - 0.45) ** 1.5 * 2.2) for t in [i / n for i in range(n + 1)]]
    W = [w * (0.35 + 0.65 * math.sin(math.pi * (0.12 + 0.80 * i / n))) for i in range(n)] + [0]
    blade(k, pts, UP.cross(d), W, [w * 0.22] * (n + 1), key, sides)


def lantern(s, at, size=1.0, part="Glow", hang=0.0, key="glow_cap_rose"):
    """A lamp with a little cap for a roof. at: its foot. hang: length of cord above it."""
    k, g, at = s.k, s.part(part), Vector(at)
    q = size
    k.lathe([(0, 0), (0.48 * q, 0), (0.44 * q, 0.24 * q), (0, 0.24 * q)], 9, "glow_wood", at=at)
    g.lathe([(0, 0.2 * q), (0.36 * q, 0.22 * q), (0.5 * q, 0.62 * q), (0.40 * q, 1.02 * q), (0, 1.06 * q)], 10, "deep_glow", at=at, caps=False)
    Cap(k, Matrix.Translation(at + UP * 1.02 * q), 0.86 * q, DOME, key, "glow_under_rose", 12, 2, wob=0.01, droop=0.0, cup=0.02)
    if hang:
        k.tube([at + UP * 1.5 * q, at + UP * (1.5 * q + hang)], 0.07, "glow_wood", 5)


class Joiner:
    """Lets buildings.py's door and window build into a Site: panes shine, the rest is Body."""

    def __init__(self, s, part="Glow"):
        self.s, self.part = s, part

    def k(self, name):
        return self.s.part(self.part) if name == "Panes" else self.s.k


def arch_block(k, f, w, h, d0, d1, key, z0=0.0):
    """A solid behind a door or window, so that it sits in a frame and not on a round wall."""
    prof = [(-w / 2, z0), (w / 2, z0)] + [(math.cos(math.pi * i / 10) * w / 2, z0 + h - w / 2 + math.sin(math.pi * i / 10) * w / 2) for i in range(11)]
    k.prism(prof, d0, d1, key, axis="Y", M=f.M())


# ---------------------------------------------------------------------------
# Glowcaps: the forest's trees
# ---------------------------------------------------------------------------
def foot(s, spots, key="glow_moss"):
    for i, (x, y, rx, ry, h) in enumerate(spots):
        mound(s.k, (x, y, 0), (rx, ry, h), key if i % 3 != 1 else "glow_moss_deep", 14, seed=s.seed + i, yaw=i * 1.3)


def glowcap_a(s):
    """Broad dome on a gently curved stem, ragged skirt, shining rim."""
    k = s.k
    st = Stem(k, [(1.6, 0, 0), (0.6, 0.2, 8), (-1.2, 0.2, 19), (-0.6, 0, 33.4)], [5.8, 3.0, 2.4, 2.5, 2.8], "glow_stem", 24, 13, 5, 0.22, 0.03, 0.34)
    c = Cap(k, st.top(0.9), 17.2, DOME, "glow_cap_teal", "glow_under", 36, 9, 0.03, 0.05, 3, s.part("GlowCyan"), lobes=6)
    t = st.t_at(26)
    skirt(k, Matrix.Translation(st.centre(t)), 2.0, 5.1, 4.2, seed=2)
    c.moss(k, 3.95, 0.66, 0.42, 0.75, seed=4)
    for a, L, w, sd in ((4.25, 8.5, 1.5, 1), (3.75, 5.6, 1.15, 2), (0.9, 6.4, 1.2, 3)):
        ribbon(k, c.rim(a), L, w, sd, face=a + math.pi / 2)
    # two shelf mushrooms on the stem
    for a, z, r, key in ((-0.7, 12.5, 2.6, "glow_cap_violet"), (-2.6, 16.5, 1.9, "glow_cap_violet")):
        Cap(k, Matrix.Translation(st.at(st.t_at(z), a, r * 0.35)) @ Matrix.Rotation(0.16, 4, CS(a + math.pi / 2)), r, DISH, key, sides=16, rings=4, seed=int(z), cup=0.03, thick=0.1)
    collar(k, (1.6, 0, 0), 5.0, 10.4, 2.1, seed=1)
    mound(k, (-6.4, -3.4, 0), (3.2, 2.4, 1.3), "glow_moss_deep", 16, 4)
    mini(k, (-6.2, -3.8, 0.9), 3.4, 1.6, "glow_cap_violet", (-0.6, -0.4), seed=5)


def glowcap_b(s):
    """Tall and slim, with a long bell for a cap."""
    k = s.k
    st = Stem(k, [(0, 0, 0), (0.6, 0, 12), (-0.7, 0.3, 29), (0.3, 0, 49.3)], [4.9, 2.0, 1.65, 1.6, 1.75], "glow_stem", 22, 16, 5, 0.20, 0.03, 0.28, 0.6)
    M = st.top(0.8) @ Matrix.Translation((0, 0, -4.0))
    c = Cap(k, M, 9.4, BELL, "glow_cap_violet", "glow_under", 32, 13, 0.04, 0.06, 8, s.part("GlowViolet"), 0.032, 0.05, 0.30)
    c.moss(k, 5.4, 0.85, 0.36, 0.55, seed=9, drip=0.2)
    skirt(k, Matrix.Translation(st.centre(st.t_at(36.5))), 1.4, 3.0, 3.2, seed=5)
    # a young one from the same foot
    y = Stem(k, [(1.6, -0.8, 0.5), (4.2, -1.6, 5), (5.0, -1.4, 13), (4.4, -1.6, 19)], [1.7, 1.0, 0.85, 0.85], "glow_stem", 11, 10, 3, 0.1, 0.02)
    Cap(k, y.top(0.7) @ Matrix.Translation((0, 0, -1.2)), 4.0, BELL, "glow_cap_violet", "glow_under", 22, 8, 0.03, 0.05, 12, cup=0.26)
    collar(k, (0.4, -0.2, 0), 3.6, 8.0, 1.8, seed=3)
    for a, L, h in ((3.5, 4.4, 3.4), (4.4, 3.8, 4.2), (2.7, 4.0, 3.8)):
        arcblade(k, (-3.4, -2.6, 0.9), a, L, h, 0.75, sides=6)


def glowcap_c(s):
    """Two old friends leaning apart, one tall, one short."""
    k = s.k
    a = Stem(k, [(0.4, 0.4, 0), (-1.2, 0.6, 7), (-4.4, 0.6, 16), (-6.4, 0.4, 25)], [4.4, 2.15, 1.75, 1.85], "glow_stem_warm", 22, 13, 5, 0.18, 0.03)
    c = Cap(k, a.top(0.75), 11.0, HAT, "glow_cap_rose", "glow_under_rose", 30, 9, 0.045, 0.06, 14, s.part("GlowPink"))
    b = Stem(k, [(1.2, -0.8, 0), (3.6, -1.4, 5), (6.6, -1.8, 11), (8.0, -2.0, 16)], [3.2, 1.6, 1.3, 1.4], "glow_stem_warm", 18, 11, 5, 0.14, 0.03, phase=1)
    d = Cap(k, b.top(0.75), 7.2, HAT, "glow_cap_rose", "glow_under_rose", 26, 7, 0.045, 0.06, 21)
    skirt(k, Matrix.Translation(a.centre(a.t_at(19))), 1.5, 3.3, 2.8, seed=8, sides=24)
    skirt(k, Matrix.Translation(b.centre(b.t_at(12.4))), 1.1, 2.4, 2.0, seed=9, sides=20)
    c.moss(k, 3.5, 0.75, 0.42, 0.42, seed=2)
    collar(k, (0.8, -0.2, 0), 4.0, 8.0, 1.9, seed=6)
    mini(k, (-4.2, -3.2, 0.6), 2.8, 1.35, "glow_cap_teal", (-0.5, -0.2), HAT, 4)
    s.rock((2.6, 2.2, 1.7), (5.8, -4.6, 0), "glow_rock")


def glowcap_d(s):
    """A wide shallow umbrella with broad soft stripes."""
    k = s.k
    st = Stem(k, [(-1.0, 0, 0), (-0.4, 0, 6), (0.8, 0, 13), (0.2, 0, 22.6)], [5.6, 2.4, 1.8, 1.85, 2.3], "glow_stem_warm", 26, 14, 5, 0.20, 0.04, 0.4)
    M = st.top(0.6) @ Matrix.Rotation(0.05, 4, "Y")
    c = Cap(k, M, 15.4, DISH, "glow_cap_striped", "glow_under_rose", 36, 8, 0.03, 0.04, 31, thick=0.05, cup=0.05)
    skirt(k, Matrix.Translation(st.centre(st.t_at(17.6))), 1.6, 3.7, 2.2, seed=12, ragged=0.25)
    c.moss(k, 5.9, 0.50, 0.34, 0.42, seed=8)
    for a, L, w in ((5.6, 5.2, 1.2), (5.95, 7.4, 1.4), (2.9, 6.2, 1.3)):
        ribbon(k, c.rim(a), L, w, int(a * 9), "glow_veil_violet", face=a + math.pi / 2)
    collar(k, (-0.8, 0, 0), 4.4, 9.4, 1.9, seed=9)
    mini(k, (4.4, -3.4, 0.5), 4.6, 2.3, "glow_cap_striped", (0.9, -0.3), DISH, 6, sides=20, under="glow_under_rose")


def glowcap_young(s):
    """A plump young cap, not yet open."""
    k = s.k
    st = Stem(k, [(0, 0, 0), (0.5, 0, 3.0), (0.1, 0, 7.4)], [2.5, 1.55, 1.15, 1.1], "glow_stem", 18, 8, 5, 0.12, 0.02)
    Cap(k, st.top(0.9), 3.6, BUTTON, "glow_cap_teal", "glow_under", 24, 8, 0.025, 0.04, 2, s.part("GlowCyan"), 0.045, 0.06, 0.06)
    mini(k, (-2.4, -1.2, 0.2), 3.4, 1.5, "glow_cap_teal", (-0.7, -0.2), BUTTON, 9, sides=18, rings=6)
    collar(k, (-0.5, -0.2, 0), 1.9, 4.0, 0.9, seed=2, sides=20)


# ---------------------------------------------------------------------------
# Landmark
# ---------------------------------------------------------------------------
def greatglowcap(s):
    """The oldest mushroom in the forest, with somebody's home in its foot and a stair winding up to a balcony."""
    k, g = s.k, s.part("Glow")
    H = 51.0
    st = Stem(k, [(0, 0, 0), (0.2, 0.2, 13), (-0.8, 0.6, 28), (0.4, 0.4, 40), (1.0, 0, H)], [10.4, 7.9, 6.7, 5.9, 5.6, 5.7, 6.6], "glow_stem", 28, 16, 7, 0.055, 0.022, 0.5, 0.4)
    M = st.top(0.6) @ Matrix.Rotation(0.05, 4, "Y") @ Matrix.Translation((0, 0, -0.6))
    c = Cap(k, M, 29.0, [(0, .67), (.22, .65), (.46, .575), (.70, .42), (.88, .21), (1.0, 0.0)], "glow_cap_great", "glow_under", 44, 10, 0.035, 0.055, 41, s.part("GlowCyan"), 0.02, 0.05, 0.09, 8, 0.012)
    skirt(k, Matrix.Translation(st.centre(st.t_at(43))), 5.0, 11.4, 6.4, seed=3, sides=24, ragged=0.30)
    for a, sp, dp, th, sd in ((3.95, 0.42, 0.30, 1.3, 3), (5.85, 0.30, 0.22, 1.1, 5), (1.9, 0.5, 0.38, 1.2, 8)):
        c.moss(k, a, sp, dp, th, seed=sd, n=16, drip=0.13)
    for a, L, w, sd in ((3.62, 12.5, 2.3, 1), (3.95, 17.0, 2.7, 2), (4.32, 9.5, 2.0, 3), (0.15, 13.5, 2.4, 4), (2.3, 14.0, 2.6, 6)):
        ribbon(k, c.rim(a), L, w, sd, face=a + math.pi / 2, n=7)

    # roots: thick, uneven, leaving room for the door (front) and for the foot of the stair (front right)
    for a, L, z, r in ((-2.32, 17.0, 13.0, 3.5), (-1.02, 14.6, 9.0, 2.7), (0.62, 17.5, 7.0, 3.0), (1.42, 15.5, 14.0, 3.0), (2.28, 18.0, 11.0, 3.4), (3.12, 16.5, 14.5, 3.2)):
        o = lambda q, h, t=0.0: CS(a + t) * q + UP * h
        tw = 0.16 if int(a * 10) % 2 else -0.14
        Stem(k, [st.at((z + 4) / H, a, -r * 0.55), st.at(z * 0.62 / H, a, r * 0.10), o(lerp(10.6, L, 0.30), z * 0.22 + 0.9, tw * 0.2), o(L * 0.9, 1.0, tw * 1.2), o(L + 2.6, 0.45, tw * 1.2), o(L + 5.6, 0.12, tw * 2.6)], [r * 0.45, r * 1.05, r * 0.80, r * 0.50, r * 0.28, 0.16], "glow_foot", 9, 11, 3, 0.07, 0.05)
        mound(k, o(L + 4.6, 0, tw * 2.2), (2.5, 2.0, 0.95), "glow_moss", 9, int(L * 2), a, 3)

    # front door, in a deep wooden arch under a little cap
    f = B.F((0, -10.7, 0), (1, 0, 0), (0, -1, 0))
    arch_block(k, f, 6.6, 9.0, -4.0, 0.0, "glow_wall")
    B.door(Joiner(s), f, 0, 4.0, 7.2, "glow_door", "glow_wood", frame_w=0.7, step_key="deep_stone", step_h=0.5)
    g.prism([(-0.62, 4.9), (0.62, 4.9)] + [(math.cos(math.pi * i / 8) * 0.62, 5.5 + math.sin(math.pi * i / 8) * 0.62) for i in range(9)], 0.12, 0.24, "deep_glow", axis="Y", M=f.M())
    Cap(k, Matrix.Translation(f.p(0, 0.6, 9.0)) @ Matrix.Rotation(0.14, 4, "X"), 5.0, DISH, "glow_cap_rose", "glow_under_rose", 22, 4, 0.03, 0.03, 5, thick=0.09, cup=0.03)
    for e in (-1, 1):
        k.tube(crv([f.p(e * 3.0, 0.1, 5.4), f.p(e * 3.2, 1.6, 6.6), f.p(e * 3.0, 2.8, 8.4)], 3), 0.28, "glow_wood", 6)
    lantern(s, f.p(-3.0, 2.7, 6.0), 1.0, "Glow", 1.0)
    for x, y, w, d, h in ((0.2, -13.0, 5.4, 2.6, 0.5), (0.9, -16.0, 4.2, 2.3, 0.34)):   # a path of flat stones
        s.rock((w, d, h), (x, y, 0), "glow_rock_bare", yaw=0.1 * x)

    # windows, each looking its own way
    def win(a, z, w, h, trim="glow_wood", hood=None):
        n = CS(a)
        p = st.at(st.t_at(z), a)
        o = max((st.at(st.t_at(z), a + da) - p).dot(n) for da in (-0.14, 0, 0.14))
        f = B.F(p + n * (o + 0.28), UP.cross(n), n)
        arch_block(k, f, w + 0.9, h + 0.8, -1.6, 0.0, "glow_wall", -h / 2 - 0.4)
        B.window(Joiner(s), f, 0, 0, w, h, trim, arch=True)
        if hood:
            Cap(k, Matrix.Translation(f.p(0, 0.1, h / 2 + 0.7)) @ Matrix.Rotation(0.2, 4, UP.cross(n)), w * 0.95, DISH, hood, "glow_under_rose", 14, 2, 0.02, 0.02, 3, thick=0.1, cup=0.03)
    win(-1.18, 15.5, 2.3, 3.4, hood="glow_cap_teal")
    win(-1.62, 33.0, 2.0, 2.9)
    win(-0.55, 27.0, 2.0, 2.9, hood="glow_cap_teal")

    # the stair: from the front right, round the back, to the balcony at the front left
    a0, a1, z1, N = -0.66, 3.72, 22.0, 25
    rin = lambda z: 0.0
    path, rail = [], []
    for i in range(N):
        t = (i + 0.5) / N
        a, z = lerp(a0, a1, t), 0.75 + (z1 - 0.75) * t
        q = st.at(st.t_at(z), a)
        n = CS(a)
        ri = (q - st.centre(st.t_at(z))).length
        ctr = st.centre(st.t_at(z))
        ctr = V(ctr.x, ctr.y, 0)
        outer = max(ri + 3.7, 11.6 - 2.0 * min(1, z / 16))
        p = ctr + n * (ri - 0.8 + outer) / 2 + UP * (z - 0.2)
        k.box((outer - ri + 0.8, 1.96, 0.42), (0, 0, 0), "glow_deck", 0.0, M=Matrix.Translation(p) @ Matrix.Rotation(a, 4, "Z"))
        path.append(ctr + n * (outer - 0.5) + UP * (z - 0.62))
        rail.append(ctr + n * (outer - 0.45) + UP * (z + 2.9))
        if i % 5 == 2:
            k.tube([ctr + n * (outer - 0.45) + UP * (z - 0.7), rail[-1] + UP * 0.25], [0.24, 0.2], "glow_wood", 6)
        if i % 4 == 0 and i > 2:                             # struts back into the trunk
            k.tube([ctr + n * (outer - 0.7) + UP * (z - 0.7), st.at(st.t_at(max(0.5, z - 3.6)), a, -0.5)], [0.26, 0.32], "glow_wood", 6)
    k.tube([path[0] - UP * 0.5] + path[1::2] + [path[-1]], 0.34, "glow_wood", 6)
    k.tube(rail[::2] + [rail[-1]], 0.2, "glow_wood", 6)
    k.tube([rail[0] - UP * 3.6, rail[0] + UP * 0.8], [0.4, 0.34], "glow_wood", 8)
    lantern(s, rail[0] + UP * 0.7, 1.0)

    # balcony
    zb, b0, b1 = z1 + 0.3, 3.66, 5.05
    ctr = st.centre(st.t_at(zb))
    ctr = V(ctr.x, ctr.y, zb)
    ro = lambda a: 11.0 + 1.3 * math.sin((a - b0) / (b1 - b0) * math.pi)
    AA = [lerp(b0, b1, i / 9) for i in range(10)]
    k.loft([[ctr + CS(a) * 4.4 - UP * 0.5, ctr + CS(a) * ro(a) - UP * 0.5, ctr + CS(a) * ro(a), ctr + CS(a) * 4.4] for a in AA], "glow_deck")
    k.tube([ctr + CS(a) * (ro(a) + 0.02) - UP * 0.3 for a in AA], 0.36, "glow_wood", 6)
    edge = [ctr + CS(a) * (ro(a) - 0.3) for a in AA]
    for i in (0, 3, 6, 9):
        k.tube([edge[i] - UP * 0.4, edge[i] + UP * 3.3], [0.28, 0.24], "glow_wood", 5)
        k.tube(crv([edge[i] - UP * 0.5, ctr + CS(AA[i]) * 8.2 - UP * 2.6, st.at(st.t_at(zb - 6.5), AA[i], -0.4)], 4), 0.36, "glow_wood", 5)
    for h in (3.0, 1.6):
        k.tube([p + UP * h for p in edge] + ([ctr + CS(b1) * 6.4 + UP * h]), 0.2 if h > 2 else 0.14, "glow_wood", 6)
    n = CS(4.30)
    o = st.at(st.t_at(zb + 2.5), 4.30)
    f2 = B.F(V(o.x, o.y, zb) + n * 0.55, UP.cross(n), n)
    arch_block(k, f2, 4.4, 6.6, -2.2, 0.0, "glow_wall")
    B.door(Joiner(s), f2, 0, 2.6, 5.2, "glow_door_plum", "glow_wood", frame_w=0.5, step=None)
    Cap(k, Matrix.Translation(f2.p(0, 0.4, 6.7)) @ Matrix.Rotation(0.16, 4, UP.cross(n)), 3.5, DISH, "glow_cap_teal", "glow_under", 18, 3, 0.03, 0.03, 9, thick=0.09, cup=0.03)
    lantern(s, edge[3] + UP * 3.2, 0.95, "GlowGold")
    lantern(s, edge[9] + UP * 3.2, 0.95, "GlowGold")

    # its children: two on side stems, some at the foot
    b = Stem(k, [st.at(st.t_at(24), 0.15, -1.6), V(11.2, 1.8, 26.4), V(15.6, 1.4, 31.0), V(17.0, 1.0, 36.0)], [2.6, 1.9, 1.6, 1.6], "glow_stem_plain", 11, 9, 3, 0.05, 0.03)
    Cap(k, b.top(0.8), 7.6, HAT, "glow_cap_rose", "glow_under_rose", 24, 6, 0.04, 0.05, 17)
    skirt(k, Matrix.Translation(b.centre(0.82)), 1.4, 2.9, 1.9, seed=6, sides=20)
    b = Stem(k, [st.at(st.t_at(27.5), 3.0, -1.4), V(-11.0, 0.6, 28.4), V(-13.8, 0.2, 31.2), V(-14.4, 0.0, 34.8)], [1.9, 1.35, 1.15, 1.15], "glow_stem_plain", 9, 7, 3, 0.05, 0.03)
    Cap(k, b.top(0.8), 5.0, DOME, "glow_cap_teal", "glow_under", 20, 5, 0.04, 0.05, 19)
    mini(k, (-13.6, -10.6, 0.8), 7.0, 3.4, "glow_cap_teal", (-1.4, -0.8), DOME, 8, sides=20, rings=5, ss=9, n=5)
    mini(k, (-10.2, -13.4, 0.5), 4.0, 2.0, "glow_cap_teal", (0.3, -0.9), DOME, 12, sides=14, rings=4)
    mini(k, (14.6, -7.8, 0.6), 5.0, 2.6, "glow_cap_rose", (1.0, -0.6), HAT, 10, sides=16, rings=4, under="glow_under_rose")
    foot(s, ((-13.0, -11.0, 5.4, 4.2, 1.7), (14.0, -7.0, 4.6, 3.6, 1.4), (15.6, 5.0, 5.4, 4.8, 2.0), (-14.0, 4.0, 5.8, 5.2, 2.4), (3.0, 13.0, 6.4, 5.0, 2.6)))
    s.weight = 0.55


# ---------------------------------------------------------------------------
# Across the trail
# ---------------------------------------------------------------------------
def glowarch(s):
    """Two old glowcaps leaning together over the trail, their caps overlapping."""
    k = s.k
    a = Stem(k, [(-23.4, 0.6, 0), (-21.2, 0.6, 9), (-18.2, 0.4, 20), (-12.8, 0, 36.0)], [6.0, 3.1, 2.5, 2.4, 2.7], "glow_stem", 26, 15, 5, 0.20, 0.03)
    ca = Cap(k, a.top(0.42), 17.0, DOME, "glow_cap_teal", "glow_under", 36, 10, 0.04, 0.035, 51, s.part("GlowCyan"), 0.024, 0.05, 0.08, 6)
    b = Stem(k, [(22.8, -1.0, 0), (21.4, -1.0, 8), (19.0, -0.8, 17), (14.6, -0.6, 31.2)], [5.2, 2.7, 2.1, 2.05, 2.3], "glow_stem", 24, 14, 5, 0.20, 0.03, phase=1.2)
    cb = Cap(k, b.top(0.25), 13.0, DOME, "glow_cap_violet", "glow_under", 32, 9, 0.04, 0.03, 23, thick=0.05, cup=0.08)
    skirt(k, Matrix.Translation(a.centre(a.t_at(29.5))), 2.1, 4.3, 3.4, seed=21)
    skirt(k, Matrix.Translation(b.centre(b.t_at(24.5))), 1.8, 3.7, 2.8, seed=22, sides=26)
    ca.moss(k, 3.9, 0.56, 0.36, 0.75, seed=4)
    ca.moss(k, 1.6, 0.6, 0.40, 0.5, seed=5)
    cb.moss(k, 5.7, 0.52, 0.34, 0.65, seed=6)
    for c, an, L, w in ((ca, 3.35, 9.0, 1.7), (ca, 3.75, 6.0, 1.3), (ca, 2.6, 7.5, 1.5), (cb, 5.95, 7.6, 1.5), (cb, 0.35, 5.0, 1.2)):
        ribbon(k, c.rim(an), L, w, int(an * 7), face=an + math.pi / 2)
    collar(k, (-24.0, 0.4, 0), 5.0, 9.6, 2.2, seed=4)
    collar(k, (23.2, -0.8, 0), 4.4, 8.6, 2.0, seed=12)
    Cap(k, Matrix.Translation(a.at(a.t_at(11), -2.2, 0.9)) @ Matrix.Rotation(0.15, 4, CS(-2.2 + math.pi / 2)), 2.5, DISH, "glow_cap_violet", sides=16, rings=4, thick=0.1, cup=0.03)
    Cap(k, Matrix.Translation(b.at(b.t_at(9), -0.9, 0.8)) @ Matrix.Rotation(0.15, 4, CS(-0.9 + math.pi / 2)), 2.2, DISH, "glow_cap_teal", sides=16, rings=4, thick=0.1, cup=0.03)
    mini(k, (-28.6, -3.8, 0.6), 4.2, 2.0, "glow_cap_teal", (-0.8, -0.5), DOME, 3, sides=18)
    mini(k, (27.6, -3.6, 0.5), 3.2, 1.6, "glow_cap_violet", (0.7, -0.4), HAT, 6, sides=18)
    s.weight = 0.8


# ---------------------------------------------------------------------------
# Props
# ---------------------------------------------------------------------------
def mushroomhut(s):
    """A round cottage under a big soft cap."""
    k = s.k
    R = lambda z: 6.4 - 0.9 * math.sin(min(1, z / 9.5) * math.pi * 0.55) + 0.25 * math.cos(z)
    k.lathe([(6.9, 0), (6.95, 0.9), (6.6, 1.25)], 26, "deep_stone", caps=True)
    k.lathe([(R(z), z) for z in (1.0, 2.4, 4.0, 5.6, 7.2, 8.8, 10.4)], 26, "glow_wall")
    for a in (-2.78, -0.36, 0.75, 2.2, 3.05):                   # crooked timbers up the wall
        k.tube(crv([CS(a) * (R(1) + 0.1) + UP * 0.9, CS(a + 0.05) * (R(5) + 0.12) + UP * 5, CS(a - 0.02) * (R(10) + 0.1) + UP * 10.2], 5), 0.42, "glow_wood", 7)
    c = Cap(k, Matrix.Translation((0.2, 0, 10.4)) @ Matrix.Rotation(-0.07, 4, "Y") @ Matrix.Rotation(-0.03, 4, "X"), 10.2,
            [(0, .98), (.15, .93), (.34, .76), (.58, .54), (.82, .28), (1.0, 0.0)], "glow_cap_rose", "glow_under_rose", 32, 8, 0.03, 0.03, 7, thick=0.07, cup=0.12)
    c.moss(k, 0.5, 0.7, 0.45, 0.42, seed=3)
    c.moss(k, 3.95, 0.60, 0.42, 0.55, seed=9)
    f = B.F((0, -6.75, 0.6), (1, 0, 0), (0, -1, 0))
    arch_block(k, f, 5.0, 7.0, -1.6, 0.0, "glow_wood")
    B.door(Joiner(s), f, 0, 3.4, 5.9, "glow_door", "trim_cream", frame_w=0.4, step=None)
    s.rock((5.0, 2.6, 0.6), (0, -8.2, 0), "glow_rock_bare", yaw=0.05)
    s.rock((3.6, 2.0, 0.34), (0.6, -10.6, 0), "glow_rock_bare", yaw=-0.1)
    for a, w in ((-2.34, 1.9), (-0.80, 1.9), (0.1, 2.0)):
        n = CS(a)
        f = B.F(n * (R(5.0) + 0.22) + UP * 5.0, UP.cross(n), n)
        arch_block(k, f, w + 0.6, 3.4, -1.2, 0.0, "glow_wood", -1.7)
        B.window(Joiner(s), f, 0, 0, w, 2.5, "trim_cream", arch=True)
    # a round-topped little window in the roof
    f = B.F((-1.3, -7.3, 14.3), (1, 0.12, 0), (0.12, -1, 0.0))
    arch_block(k, f, 3.0, 3.6, -4.5, 0.0, "glow_wall", -1.8)
    B.window(Joiner(s), f, 0, 0.1, 1.7, 2.3, "trim_cream", arch=True, sill=False)
    Cap(k, Matrix.Translation(f.p(0, -0.7, 1.95)) @ Matrix.Rotation(-0.10, 4, "X"), 2.4, DOME, "glow_cap_rose", "glow_under_rose", 20, 5, 0.02, 0.02, 4, thick=0.09, cup=0.04)
    # chimney, leaning a little, with its own small cap
    ch = Matrix.Translation((4.4, 2.4, 11.4)) @ Matrix.Rotation(0.09, 4, "Y")
    for i, (z, w) in enumerate(((0.0, 2.3), (1.55, 2.15), (3.1, 2.2), (4.65, 2.1))):
        k.box((w, w, 1.6), (0.05 * (-1) ** i, 0, z + 0.8), "deep_stone", 0.16, rz=0.07 * (-1) ** i, M=ch)
    k.box((2.9, 2.9, 0.5), (0, 0, 6.4), "deep_stone_dark", 0.14, M=ch)
    k.cyl(0.62, 1.1, ch @ V(0, 0, 6.6), "terracotta", 10)
    Cap(k, ch @ Matrix.Translation((0, 0, 7.7)), 1.45, DOME, "glow_cap_teal", "glow_under", 16, 4, 0.01, 0.0, 3, cup=0.02)
    # lantern on a bracket by the door
    p = V(2.6, -6.6, 7.2)
    k.tube(crv([p, p + V(0.3, -1.4, 0.5), p + V(0.5, -2.2, 0.1)], 5), 0.17, "glow_wood", 6)
    lantern(s, p + V(0.5, -2.2, -1.9), 0.8, "Glow", 0.6, "glow_cap_teal")
    foot(s, ((-6.6, -4.2, 2.6, 2.0, 1.3), (6.8, -3.6, 2.8, 2.0, 1.5), (5.4, 5.2, 3.4, 2.4, 1.5), (-5.8, 4.8, 3.2, 2.6, 1.2)))
    mini(k, (-7.8, -5.0, 0.6), 2.9, 1.4, "glow_cap_teal", (-0.4, -0.3), DOME, 5)
    arcblade(k, (7.6, -4.4, 1.0), -0.3, 3.0, 2.2, 0.5)
    arcblade(k, (7.4, -4.6, 1.0), -1.3, 2.6, 2.6, 0.5)
    arcblade(k, (7.2, -4.2, 1.0), 1.0, 2.6, 2.4, 0.5)


def caplantern(s):
    """A crooked post like a shepherd's staff, with a capped lamp on its end."""
    k = s.k
    Stem(k, [(-1.2, 0, 0), (-1.45, 0, 3.4), (-1.0, 0.05, 7.6), (0.4, 0, 10.2), (2.2, 0, 10.2), (2.75, 0, 8.9)], [0.72, 0.5, 0.42, 0.40, 0.34, 0.26], "glow_root", 10, 20, 3, 0.10, 0.05)
    k.tube(crv([V(-1.3, 0, 6.0), V(-0.1, 0, 7.4), V(0.5, 0, 9.9)], 5), [0.24, 0.22, 0.21, 0.20, 0.19, 0.18], "glow_root", 7)
    at = V(2.75, 0, 5.5)
    k.lathe([(0, 0), (0.62, 0), (0.74, 0.16), (0.60, 0.34), (0, 0.34)], 12, "glow_wood", at=at)
    s.part("Glow").lathe([(0, 0.3), (0.55, 0.32), (0.84, 0.95), (0.74, 1.6), (0, 1.75)], 14, "deep_glow", at=at, caps=False)
    for i in range(3):
        a = TAU * i / 3 + 0.5
        k.tube([at + CS(a) * 0.62 + UP * 0.2, at + CS(a) * 0.93 + UP * 0.95, at + CS(a) * 0.8 + UP * 1.75], 0.09, "glow_wood", 5)
    Cap(k, Matrix.Translation(at + UP * 1.7), 1.9, HAT, "glow_cap_teal", "glow_under", 22, 7, 0.02, 0.03, 4, thick=0.08, cup=0.06)
    mound(k, (-1.0, 0.2, 0), (1.9, 1.6, 0.8), "glow_moss", 14, 3)
    s.rock((1.7, 1.4, 1.1), (0.7, -0.7, 0), "glow_rock")
    s.rock((1.1, 1.0, 0.7), (-2.6, -0.9, 0), "glow_rock")
    mini(k, (-2.0, -1.3, 0.2), 1.5, 0.7, "glow_cap_teal", (-0.2, -0.2), DOME, 2, sides=14, rings=4)


def fallencap(s):
    """A giant that toppled long ago: its stem broken off a ragged stump, moss and young caps growing on it."""
    k = s.k
    stump = Stem(k, [(-15.4, 1.5, 0), (-15.2, 1.4, 2.4), (-14.6, 1.3, 4.6)], [5.2, 3.1, 2.8], "glow_stem", 24, 6, 5, 0.18, 0.03, 0.6)
    torn(k, stump, True, 3.2, "glow_stem_plain", 3)
    log = Stem(k, [(-8.6, 0.0, 1.9), (-3.6, -0.3, 2.1), (2, -0.4, 2.8), (7.6, 0, 5.0)], [2.75, 2.5, 2.4, 2.6], "glow_stem_plain", 20, 11, 5, 0.035, 0.035)
    torn(k, log, False, 2.8, "glow_stem_plain", 8)
    # the moss on the log goes on before the cap is there: it looks for what lies under it
    drape(k, (-4.6, -0.4), (3.4, 2.0), 0.5, seed=3, drop=2.4)
    drape(k, (1.8, -0.6), (1.9, 1.7), 0.45, "glow_moss_deep", seed=6, drop=1.8)
    d = V(0.84, -0.30, 0.45).normalized()                       # the way the cap looks now: over on its side, resting on its rim
    R = UP.rotation_difference(d).to_matrix().to_4x4()
    M = Matrix.Translation((8.6, -0.4, 9.6)) @ R
    c = Cap(k, M, 12.4, DOME, "glow_cap_violet", "glow_under", 36, 9, 0.045, 0.06, 61, thick=0.06, cup=0.10)
    u = R.inverted() @ UP
    up = math.atan2(u.y, u.x)
    c.moss(k, up + 0.15, 0.85, 0.62, 0.55, seed=5, n=20)               # moss coming down from what is now its top
    mini(k, (-5.6, -0.5, 4.5), 3.4, 1.7, "glow_cap_teal", (-0.4, -0.3), DOME, 3, glow=s.part("GlowCyan"))
    mini(k, (-3.2, -0.8, 4.4), 2.0, 1.05, "glow_cap_teal", (0.4, -0.3), DOME, 7, sides=14)
    mini(k, (-12.4, -3.6, 0.5), 3.8, 1.9, "glow_cap_rose", (-0.3, -0.8), HAT, 9, under="glow_under_rose")
    collar(k, (-15.2, 1.4, 0), 4.0, 6.6, 1.5, seed=2, sides=20)
    foot(s, ((-10.8, -2.4, 3.8, 2.4, 1.1), (-2.0, -2.6, 4.6, 2.0, 1.4), (12.6, -5.4, 5.0, 3.2, 1.9), (6.0, 4.6, 5.4, 3.0, 1.8)))
    s.weight = 0.85


def glowpool(s):
    """A still pool in a bank of moss and stones."""
    k, w = s.k, s.part("Water")
    p = lambda a: 1 + 0.10 * math.sin(2 * a + 0.4) + 0.07 * math.sin(3 * a + 2.0)
    E = lambda a, q, z: V(math.cos(a) * 9.2 * p(a) * q, math.sin(a) * 6.8 * p(a) * q, z)
    A = [TAU * i / 40 for i in range(40)]
    w.loft([[E(a, 1.08, 0.0) for a in A], [E(a, 1.08, 0.42) for a in A]], "glow_water")
    wav = lambda a: 1 + 0.07 * math.sin(3 * a + 1) + 0.05 * math.sin(5 * a)
    hh = lambda a: 1 + 0.30 * math.sin(3 * a + 0.8) + 0.18 * math.sin(5 * a)
    B_ = [[E(a, q * (wav(a) if q > 1.05 else 1), z * hh(a) if z > 0.45 else z) for a in A] for q, z in ((0.98, 0.0), (0.97, 0.36), (1.04, 0.85), (1.15, 1.15), (1.30, 0.78), (1.42, 0.0))]
    skin(k, B_ + [B_[0]], [[(0, 0, 0)] * 40] * 7, "glow_moss", (False, False))
    for a, q, sx, sy, h in ((-2.75, 1.17, 4.4, 3.6, 2.7), (-1.15, 1.18, 3.4, 2.4, 1.5), (-0.25, 1.17, 4.2, 3.6, 2.9), (0.95, 1.18, 5.0, 3.8, 4.4), (1.42, 1.17, 3.6, 3.0, 2.6), (2.45, 1.17, 3.4, 2.8, 2.0)):
        s.rock((sx, sy, h), E(a, q, 0), "glow_rock", yaw=a)
    for a, sx, sy, sd in ((0.95, 2.2, 1.7, 3), (-0.25, 1.9, 1.5, 5), (-2.75, 1.9, 1.6, 6)):
        q = E(a, 1.19, 0)
        drape(k, (q.x, q.y), (sx, sy), 0.32, "glow_moss" if sd != 5 else "glow_moss_deep", sd, a, 1.1, 14)
    for x, y, r, a0 in ((-3.6, -1.6, 1.75, 0.9), (-0.9, 1.9, 1.35, 3.6), (4.3, -2.0, 1.5, 2.2)):         # flat pads with a notch
        n = 14
        o = lambda q, z: [V(x, y, 0.42 + z) + CS(a0 + 0.24 + (TAU - 0.48) * i / (n - 1)) * r * q for i in range(n)] + [V(x, y, 0.42 + z) + CS(a0) * r * 0.12]
        k.loft([o(0.94, 0.0), o(1.0, 0.10), o(0.97, 0.20)], "glow_pad_rim")
        k.loft([o(0.86, 0.17), o(0.84, 0.235)], "glow_pad")
    g = s.part("GlowCyan")                                                                          # light on the water: slim crescents
    for x, y, L, a, bend in ((0.9, -2.9, 3.4, 0.10, 0.45), (4.0, 1.6, 2.6, -0.16, -0.35), (-5.2, 1.5, 2.2, 0.22, 0.3)):
        u, v = CS(a), CS(a + math.pi / 2)
        n = 8
        Q = [V(x, y, 0.43) + u * L * (i / n - 0.5) + v * bend * math.sin(math.pi * i / n) for i in range(n + 1)]
        blade(g, Q, v, [0.03] + [0.17 * math.sin(math.pi * i / n) ** 0.7 for i in range(1, n)] + [0], [0.05] * (n + 1), "deep_glow", 4)
    for x, y, h, a in ((-7.6, 4.6, 6.4, 2.4), (-6.7, 5.3, 8.2, 1.6), (-8.4, 3.9, 4.8, 3.0)):
        blade(k, [V(x, y, 0.4), V(x, y, h * 0.5) + CS(a) * 0.3, V(x, y, h) + CS(a) * 1.5], CS(a + 1.57), [0.2, 0.42, 0.3, 0], [0.12, 0.12, 0.09, 0.05], "glow_reed", 6, 7)
    mini(k, (9.6, 3.4, 0.6), 5.0, 2.4, "glow_cap_teal", (0.7, 0.2), DOME, 6, sides=20, rings=6)
    mini(k, (11.2, 2.2, 0.3), 2.8, 1.4, "glow_cap_teal", (0.7, -0.4), DOME, 8)
    arcblade(k, (-9.6, -5.0, 0.5), 3.6, 3.4, 2.4, 0.6)
    arcblade(k, (-9.4, -5.2, 0.5), 4.5, 3.0, 3.0, 0.6)
    arcblade(k, (-9.2, -5.0, 0.5), 5.6, 3.0, 2.8, 0.6)


def curlfern(s):
    """A big fern still unrolling."""
    k = s.k
    for i, (a, h, c, w) in enumerate(((-0.45, 6.6, 1.35, 0.46), (0.30, 3.9, 1.05, 0.42), (-2.72, 5.2, 1.25, 0.46), (2.70, 7.6, 1.45, 0.46), (-2.2, 2.6, 0.9, 0.40))):
        frond(k, CS(a) * 0.55, a, h, c, w, "glow_fern", (0.62, 0.95, 0.78, 0.34, 1.0)[i])
    for a, L, r, w in ((-0.5, 5.4, 3.0, 0.75), (-1.95, 5.2, 2.7, 0.75), (3.45, 5.6, 3.0, 0.78), (0.95, 5.0, 3.4, 0.72), (2.05, 5.4, 2.8, 0.75)):
        arcblade(k, CS(a) * 0.4 + UP * 0.3, a, L, r, w, "glow_fern", 0.55, 8, 6)
    mound(k, (0, 0, 0), (2.1, 1.8, 0.9), "glow_moss_deep", 14, 5)


def glowreeds(s):
    """Five tall blades, well apart, each with one shining tip."""
    k, g = s.k, s.part("GlowCyan")
    for i, (x, y, h, a, b) in enumerate(((-1.9, 0.2, 7.2, 2.9, 1.2), (-0.7, -0.8, 5.0, 4.4, 0.9), (0.4, 0.7, 9.0, 1.2, 0.8), (1.5, -0.4, 6.4, -0.3, 1.3), (2.6, 0.7, 4.4, 0.4, 1.0))):
        q = crv([V(x, y, 0), V(x, y, h * 0.5) + CS(a) * b * 0.25, V(x, y, h) + CS(a) * b], 6)
        k.tube(q, [0.17, 0.15, 0.13, 0.11, 0.10, 0.09, 0.08], "glow_stem_plain", 6)
        d = (q[-1] - q[-2]).normalized()
        g.lathe([(0, -0.1), (0.17, 0.1), (0.21, 0.55), (0.12, 1.15), (0, 1.5)], 8, "deep_glow", M=Matrix.Translation(q[-1]) @ UP.rotation_difference(d).to_matrix().to_4x4(), caps=False)
    for x, y, h, a, L in ((-1.3, 0.5, 3.8, 2.2, 1.7), (0.9, -0.9, 3.4, 5.0, 1.6), (2.0, 0.6, 4.2, 0.9, 1.6), (-0.3, 0.6, 5.0, 1.9, 1.2)):
        blade(k, [V(x, y, 0), V(x, y, h * 0.6) + CS(a) * L * 0.25, V(x, y, h) + CS(a) * L], CS(a + 1.57), [0.18, 0.34, 0.24, 0], [0.1, 0.1, 0.08, 0.05], "glow_reed", 6, 6)
    mound(k, (0.3, 0, 0), (3.2, 1.7, 0.6), "glow_moss", 16, 6)


def mossrock_a(s):
    """Boulders bedded in moss."""
    k = s.k
    s.rock((8.0, 6.4, 6.6), (-0.6, 0.6, -0.3), "glow_rock", yaw=0.2, tilt=0.16)
    s.rock((5.4, 4.8, 4.2), (4.4, -1.4, -0.4), "glow_rock", yaw=0.8, tilt=-0.2)
    s.rock((3.6, 3.0, 2.1), (-4.8, -2.4, 0), "glow_rock")
    drape(k, (-1.4, 0.4), (3.5, 2.9), 0.55, seed=2, drop=2.3, rays=18)
    drape(k, (4.9, -1.6), (2.3, 1.9), 0.42, "glow_moss_deep", 4, drop=1.5)
    collar(k, (-0.2, 0, 0), 3.4, 7.0, 1.0, seed=7, sides=22)
    mini(k, (1.8, -4.4, 0.4), 3.0, 1.5, "glow_cap_rose", (0.3, -0.5), DOME, 5, under="glow_under_rose")
    mini(k, (3.6, -4.9, 0.1), 1.7, 0.9, "glow_cap_rose", (0.3, -0.2), DOME, 6, sides=14, rings=4, under="glow_under_rose")


def mossrock_b(s):
    """A tall leaning rock with moss hanging down its shoulder."""
    k = s.k
    s.rock((6.8, 5.6, 7.2), (0, 0, 0), "glow_rock", yaw=0.4)
    s.rock((5.4, 4.6, 5.8), (1.0, 0.4, 5.0), "glow_rock", yaw=0.9, tilt=-0.10)
    s.rock((4.2, 3.6, 3.4), (-3.8, -1.6, 0), "glow_rock", yaw=0.2)
    s.rock((2.8, 2.4, 1.7), (3.8, -2.8, 0), "glow_rock")
    drape(k, (1.1, 0.4), (2.5, 2.2), 0.5, seed=5, drop=2.2)
    drape(k, (-3.9, -1.7), (2.0, 1.8), 0.42, "glow_moss", 8, drop=1.4)
    collar(k, (0, 0, 0), 3.0, 6.0, 1.1, seed=3, sides=22)
    for x, y, a, L, h in ((3.4, 1.8, 0.2, 3.4, 3.6), (3.2, 2.0, 1.2, 3.2, 3.2), (3.5, 1.4, -0.7, 3.0, 2.8)):
        arcblade(k, (x, y, 0.8), a, L, h, 0.6, sides=6)


def roottangle(s):
    """Old roots arching out of the ground and back into it."""
    k = s.k
    for p, r0, r1 in ((((-8.6, 1.6, -0.8), (-6.8, 1.0, 4.6), (-1.4, 0.2, 8.2), (4.2, -0.6, 5.4), (6.6, -1.2, -0.8)), 1.45, 0.95),
                      (((-5.4, -3.4, -0.6), (-3.2, -2.4, 3.0), (1.8, 0.2, 5.4), (6.8, 2.0, 4.0), (9.4, 2.8, -0.6)), 1.05, 0.75),
                      (((-3.0, 4.2, -0.6), (-1.6, 2.6, 4.8), (1.6, 0.4, 7.0), (3.4, -2.6, 3.8), (3.8, -4.6, -0.6)), 0.95, 0.65)):
        r = root(k, p, r0, r1, "glow_root", 11, 18)
        for q in (0.0, 1.0):
            c = r.centre(0.03 if q == 0 else 0.97)
            mound(k, (c.x, c.y, 0), (2.3, 2.0, 1.0), "glow_moss", 12, int(c.x * 3) % 11)
        t = 0.5
        c = r.centre(t)
        n = r.n
        # moss lying along the crown of the arch
        pts = [r.centre(q) + UP * (r.R[int(q * n)] * 0.62) for q in (0.24, 0.36, 0.48, 0.60, 0.72)]
        blade(k, pts, V(0, 1, 0), [0.25, r0 * 0.8, r0 * 0.85, r0 * 0.6, 0.2], [0.2, r0 * 0.52, r0 * 0.55, r0 * 0.5, 0.2], "glow_moss", 10, 8)
    for x, y, z, L, sd in ((-3.4, 0.4, 6.6, 3.8, 3), (1.4, 0.1, 6.6, 3.0, 5)):
        ribbon(k, (x, y, z), L, 0.9, sd, "glow_veil", 0.2)
    mini(k, (-1.6, -2.8, 0.0), 2.8, 1.4, "glow_cap_violet", (-0.3, -0.4), DOME, 5)


def trailcaps(s):
    """Three plain mushrooms as tall as a player."""
    k = s.k
    mini(k, (-0.4, 0.6, 0.1), 5.2, 2.5, "glow_cap_violet", (-0.5, 0.2), DOME, 3, 22, 7, "glow_stem", 11, 7)
    mini(k, (2.7, -0.7, 0.1), 3.3, 1.75, "glow_cap_violet", (0.6, -0.2), DOME, 6, 20, 6, "glow_stem", 10, 6)
    mini(k, (-3.0, -1.3, 0.1), 2.2, 1.2, "glow_cap_violet", (-0.4, -0.2), BUTTON, 8, 18, 6, "glow_stem", 9, 5)
    mound(k, (0, 0.2, 0), (3.6, 2.2, 0.7), "glow_moss", 16, 4)


# ---------------------------------------------------------------------------
# Low things all over the floor (under 300 triangles)
# ---------------------------------------------------------------------------
def smallcaps(s):
    k = s.k
    mini(k, (0.1, 0.3, 0), 1.7, 0.95, "glow_cap_teal", (-0.15, 0.1), DOME, 3, 11, 3, ss=5, n=2)
    mini(k, (1.5, -0.3, 0), 1.1, 0.65, "glow_cap_teal", (0.2, -0.1), DOME, 5, 10, 2, ss=5, n=2)
    mini(k, (-1.3, -0.5, 0), 0.75, 0.5, "glow_cap_teal", (-0.1, -0.1), DOME, 6, 9, 2, ss=4, n=2)


def mossmound(s):
    mound(s.k, (0, 0, 0), (2.3, 1.8, 0.95), "glow_moss", 16, 3, rings=5)
    mound(s.k, (1.9, -0.9, 0), (1.3, 1.0, 0.5), "glow_moss_deep", 12, 5, rings=3)


def ferntuft(s):
    for i, (a, L, r) in enumerate(((-0.4, 1.9, 1.5), (-1.7, 1.7, 1.3), (3.5, 2.0, 1.6), (2.3, 1.8, 1.8), (0.9, 1.9, 1.7), (-2.5, 1.2, 2.2))):
        arcblade(s.k, CS(a) * 0.15, a, L, r, 0.34, "glow_fern", 0.5, 5, 4)


# ---------------------------------------------------------------------------
# From the ceiling (the top of the model is the ceiling)
# ---------------------------------------------------------------------------
def hangingroots(s):
    k, H = s.k, 24.0
    for x, y, L, r, bx, by in ((0.0, 0.0, 24.0, 1.25, 1.6, -0.8), (-3.4, 0.8, 16.5, 0.95, -1.5, 0.6), (3.0, 1.0, 19.0, 0.9, 1.0, 1.4), (1.2, -2.6, 12.0, 0.75, 1.2, -1.2)):
        root(k, [V(x * 0.7, y * 0.7, H + 0.0), V(x, y, H - L * 0.22), V(x + bx * 0.9, y + by * 0.6, H - L * 0.5), V(x + bx * 0.7, y + by * 1.1, H - L * 0.78), V(x + bx * 1.3, y + by * 1.3, H - L)], r, 0.10, "glow_root", 9, 13, 0.7)
        q = V(x + bx * 0.8, y + by * 0.55, H - L * 0.44)                      # a side root forking off
        root(k, [q, q + V(-bx * 0.9, -by * 0.7, -L * 0.10), q + V(-bx * 1.3, -by * 1.2, -L * 0.27)], r * 0.42, 0.07, "glow_root", 6, 6)
    for x, y, L, w, sd in ((-1.8, -1.4, 9.0, 1.3, 2), (4.0, -0.6, 7.0, 1.1, 4)):
        ribbon(k, (x, y, H - 0.6), L, w, sd)
    ceiling_moss(k, H, ((-2.2, 0.6, 4.0, 3.2, 2.0), (2.2, -0.6, 3.8, 3.4, 1.5)))


def ceiling_moss(k, H, pads):
    """The moss everything hangs from: cushions upside down against the ceiling."""
    n = len(k.bm.verts)
    for i, (x, y, rx, ry, h) in enumerate(pads):
        mound(k, (x, y, 0), (rx, ry, h), "glow_moss_deep" if i % 2 == 0 else "glow_moss", 14, i + len(pads))
    k.bm.verts.ensure_lookup_table()
    for v in k.bm.verts[n:]:
        v.co.z = H - v.co.z


def curtain(k, H, y, x0, x1, base, tongues, key, n, fold=0.55, thick=0.30, m=7):
    """A soft hanging sheet in loose folds, its lower edge running out in a few long tongues: (x, length, half width) each."""
    L = lambda x: base * min(1.0, (x - x0 + 0.3) * 0.9, (x1 - x + 0.3) * 0.9) + sum(l * math.exp(-abs((x - c) / w) ** 3.0) for c, l, w in tongues)
    top = max(L(x0 + (x1 - x0) * i / 60) for i in range(61))
    rr, tg = [], []
    for i in range(n + 1):
        x = lerp(x0, x1, i / n)
        ring, tags = [], []
        for side in (-1, 1):
            for j in (range(m) if side < 0 else range(m - 1, -1, -1)):
                q = j / (m - 1)
                d = L(x) * q
                sway = math.sin(d * 0.21 + x * 0.15) * 0.45 * min(1.0, d / 5)
                ring.append(V(x * (1 - 0.05 * q) + sway, y + math.sin(x * 1.35 + 0.6) * fold * (0.5 + 0.5 * q) + side * thick * (1 - 0.7 * q), H - 0.02 - d))
                tags.append((math.cos(x * 2), math.sin(x * 2), d / top))
        rr.append(ring)
        tg.append(tags)
    skin(k, rr, tg, key)


def hangingveil(s):
    """A curtain of moss off the ceiling: two loose layers, ending in a few long soft tongues of different lengths."""
    k, H = s.k, 21.0
    curtain(k, H, 0.5, -7.8, 7.8, 5.0, ((-5.6, 5.6, 1.7), (-1.2, 15.8, 2.1), (4.6, 10.0, 2.0)), "glow_veil", 40, m=6)
    curtain(k, H, -1.0, -4.6, 6.4, 2.4, ((-2.6, 2.4, 1.5), (1.9, 6.0, 1.8), (5.0, 1.4, 1.2)), "glow_veil_light", 26, 0.35, 0.26, 4)
    ceiling_moss(k, H, ((-5.0, 0, 4.4, 2.8, 1.5), (0.4, 0, 4.8, 3.2, 2.0), (5.4, 0, 4.0, 2.6, 1.3)))


def grounded(fn):
    """Whatever digs into the floor ends at the floor."""
    def build(s):
        fn(s)
        for kit in s.kits.values():
            for v in kit.bm.verts:
                v.co.z = max(v.co.z, 0.0)
    build.__doc__ = fn.__doc__
    return build


MODELS = {
    "Glowcap_A": glowcap_a, "Glowcap_B": glowcap_b, "Glowcap_C": glowcap_c, "Glowcap_D": glowcap_d, "Glowcap_Young": glowcap_young,
    "GreatGlowcap": greatglowcap, "GlowArch": glowarch,
    "MushroomHut": mushroomhut, "CapLantern": caplantern, "FallenCap": fallencap, "GlowPool": glowpool, "CurlFern": curlfern, "GlowReeds": glowreeds,
    "MossRock_A": mossrock_a, "MossRock_B": mossrock_b, "RootTangle": roottangle, "TrailCaps": trailcaps,
    "SmallCaps": smallcaps, "MossMound": mossmound, "FernTuft": ferntuft,
    "HangingRoots": hangingroots, "HangingVeil": hangingveil,
}
MODELS = {n: grounded(f) for n, f in MODELS.items()}

# In the game every name starts with the zone's tag, and every model keeps the seed it was drawn with.
MODELS = named(MODELS, dict(
    Glowcap_A="GlowCap_A", Glowcap_B="GlowCap_B", Glowcap_C="GlowCap_C", Glowcap_D="GlowCap_D", Glowcap_Young="GlowCapYoung",
    GreatGlowcap="GlowGreatCap", GlowArch="GlowArch", MushroomHut="GlowHut", CapLantern="GlowLantern", FallenCap="GlowFallenCap", GlowPool="GlowPool",
    CurlFern="GlowCurlFern", GlowReeds="GlowReeds", MossRock_A="GlowMossRock_A", MossRock_B="GlowMossRock_B", RootTangle="GlowRootTangle",
    TrailCaps="GlowTrailCaps", SmallCaps="GlowSmallCaps", MossMound="GlowMossMound", FernTuft="GlowFernTuft", HangingRoots="GlowHangRoots",
    HangingVeil="GlowHangVeil"), against=(), hangs=("GlowHangRoots", "GlowHangVeil"),
    weights=dict(GlowGreatCap=0.72, GlowArch=0.8, GlowFallenCap=0.85, GlowSmallCaps=1.3, GlowLantern=1.3))
PACKS = {
    "Zone4": ["GlowHut", "GlowLantern", "GlowPool", "GlowCurlFern", "GlowReeds", "GlowMossRock_A", "GlowMossRock_B", "GlowRootTangle", "GlowTrailCaps", "GlowSmallCaps", "GlowMossMound", "GlowFernTuft"],
    "Zone4Arch": ["GlowArch", "GlowFallenCap", "GlowHangRoots", "GlowHangVeil"],
    "Zone4Caps": ["GlowCap_A", "GlowCap_B", "GlowCap_C", "GlowCap_D", "GlowCapYoung"],
    "Zone4Great": ["GlowGreatCap"],
}
