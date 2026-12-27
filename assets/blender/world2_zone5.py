"""World 2 zone 5, Crystal Caverns: house-sized cut crystals in slate blue rock, still pools, and what the old people of Agartha left there.

Alex has trypophobia: every crystal is large and separate, three to five to a group, never a crust. Pale stone and gold are the old people's.
A crystal is the solid inside a set of planes, the way a real one grows: uneven sides, one broad slanted face at the point. Its edges are
bevelled and painted pale, and each face knows where it is (loop attribute "gem"), so the light inside runs along the crystal however it leans.
"""
import itertools
import random

import bmesh
import bpy

from world2_deep_common import *
import buildings as B
import world1 as W1
from buildings import srgb
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------
# Paint
# ---------------------------------------------------------------------------

def k_gem(N, deep, mid, pale, heart, light=0.0):
    """Clear crystal: dark and rich at the foot, a second colour glowing inside, soft light planes and one pale streak along each face."""
    at = N.new("ShaderNodeAttribute", attribute_name="gem")
    sp = N.new("ShaderNodeSeparateXYZ")
    N.link(at.outputs["Vector"], sp.inputs[0])
    t, u, f = sp.outputs[0], sp.outputs[1], sp.outputs[2]           # along 0..1, across -1..1, a number per face 0..1
    m = N.math
    tone = m("ADD", m("ADD", m("MULTIPLY", t, 0.50), 0.10 + light), m("MULTIPLY", m("SUBTRACT", f, 0.5), 0.56))
    # planes inside the crystal: a crisp slanted border between two tones
    d = m("ADD", m("ADD", m("MULTIPLY", u, 0.42), m("MULTIPLY", t, 1.5)), m("MULTIPLY", f, -1.1))
    tone = m("ADD", tone, m("MULTIPLY", N.maprange(d, 0.10, 0.13), 0.10))
    d2 = m("ADD", m("ADD", m("MULTIPLY", u, -0.55), m("MULTIPLY", t, 1.7)), m("MULTIPLY", f, -0.7))
    tone = m("ADD", tone, m("MULTIPLY", N.maprange(d2, 0.72, 0.75), 0.10))
    tone = m("ADD", tone, 0.0, clamp=True)
    col = N.mix(N.maprange(tone, 0.02, 0.50), srgb(deep), srgb(mid))
    col = N.mix(N.maprange(tone, 0.55, 1.0), col, srgb(pale))
    # the second colour: a glow deep inside, strongest a third of the way up
    g = m("MULTIPLY", N.maprange(t, 0.0, 0.26), N.maprange(t, 0.66, 0.30))
    g = m("MULTIPLY", g, N.maprange(N.vnoise(N.obj, 0.12, 1.0), 0.34, 0.62))
    col = N.mix(m("MULTIPLY", g, 0.62), col, srgb(heart))
    # the streak
    c = m("ADD", m("ADD", u, m("MULTIPLY", t, 0.35)), m("MULTIPLY", m("SUBTRACT", f, 0.5), -0.9))
    s = N.maprange(m("ABSOLUTE", m("SUBTRACT", c, 0.16)), 0.17, 0.03)
    s = m("MULTIPLY", s, m("MULTIPLY", N.maprange(t, 0.14, 0.42), N.maprange(t, 0.93, 0.70)))
    return N.mix(m("MULTIPLY", s, m("ADD", 0.25, m("MULTIPLY", f, 0.45))), col, srgb(pale))


def k_worked(N, c0, c1, low):
    """Pale stone worked smooth: big soft clouds of tone, a little darker towards the ground."""
    v = N.math("ADD", N.centred(N.brush(0.3), 0.7), N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.16, 2.0), 0.5), 0.9), clamp=True)
    return N.mix(N.maprange(N.z, 5.0, 0.0, 0.0, 0.45), N.mix(v, srgb(c0), srgb(c1)), srgb(low))


def k_crag(N, c0, c1, warm):
    """Slate blue cave rock, lighter on top, laid down in a few broad slanting beds."""
    m = N.math
    b = N.brush(0.16)
    v = m("ADD", m("MULTIPLY", N.maprange(N.nz, -0.6, 0.95), 0.62), m("MULTIPLY", m("SUBTRACT", b, 0.5), 0.6))
    h = m("ADD", m("ADD", N.z, m("MULTIPLY", N.x, 0.22)), m("MULTIPLY", N.vnoise(N.obj, 0.07, 1.0), 5.0))
    bed = N.vnoise(N.combine(0.0, 0.0, h), 0.26, 1.0)
    v = m("ADD", v, m("MULTIPLY", N.maprange(bed, 0.44, 0.54), 0.24), clamp=True)
    col = N.mix(v, srgb(c0), srgb(c1))
    return N.mix(N.maprange(N.vnoise(N.obj, 0.09, 1.0), 0.48, 0.72, 0.0, 0.35), col, srgb(warm))


def k_mirror(N, c0, c1, c2):
    """Water without a ripple: broad soft pools of the colours above it."""
    a, b = N.vnoise(N.obj, 0.075, 1.0), N.vnoise(N.obj, 0.05, 1.0)
    col = N.mix(N.maprange(a, 0.36, 0.64), srgb(c0), srgb(c1))
    return N.mix(N.maprange(b, 0.52, 0.72, 0.0, 0.8), col, srgb(c2))


B.KINDS.update(gem=k_gem, worked=k_worked, crag=k_crag, mirror=k_mirror)
HUES = {
    "violet": dict(deep=(80, 38, 172), mid=(152, 92, 240), pale=(222, 194, 255), heart=(86, 116, 255)),
    "cyan": dict(deep=(6, 92, 160), mid=(30, 190, 224), pale=(186, 250, 255), heart=(46, 236, 200)),
    "rose": dict(deep=(150, 28, 118), mid=(240, 84, 170), pale=(255, 204, 232), heart=(178, 72, 232)),
    "heart": dict(deep=(78, 40, 190), mid=(196, 84, 236), pale=(255, 214, 246), heart=(255, 104, 178)),
}
for _k, _v in HUES.items():
    B.PAINTS["crystal_" + _k] = ("gem", _v)
    B.FINISH["crystal_" + _k] = dict(ao_amt=0.22, edge_amt=0.0, top=0.0)
    B.PAINTS["crystal_%s_edge" % _k] = sol(tuple(int(a * 0.45 + b * 0.55) for a, b in zip(_v["mid"], _v["pale"])), _v["pale"], 0.12)
    B.FINISH["crystal_%s_edge" % _k] = dict(ao_amt=0.1, edge_amt=0.0, top=0.0)
B.PAINTS.update({
    "crystal_rock": ("crag", dict(c0=(52, 80, 114), c1=(150, 180, 202), warm=(116, 112, 168))),
    "crystal_rock_smooth": ("crag", dict(c0=(52, 80, 114), c1=(150, 180, 202), warm=(116, 112, 168))),
    "crystal_cut": sol((150, 132, 206), (196, 178, 236), 0.12),                    # the smooth inside of a split boulder
    "crystal_stone": ("worked", dict(c0=(216, 206, 196), c1=(250, 242, 226), low=(176, 170, 180))),
    "crystal_stone_dim": ("worked", dict(c0=(166, 160, 170), c1=(206, 198, 198), low=(140, 138, 158))),
    "crystal_gold": sol((242, 178, 50), (255, 224, 116), 0.4),
    "crystal_water": ("mirror", dict(c0=(30, 92, 176), c1=(52, 176, 214), c2=(146, 112, 226))),
    "crystal_fall": ("planks", dict(c0=(96, 222, 236), c1=(176, 246, 250), w=2.2, mode="v", gap=(206, 250, 255), grain=0.15)),
    "crystal_foam": sol((206, 246, 255), (246, 255, 255), 0.3),
    "crystal_grass": sol((52, 176, 184), (136, 240, 222), 0.5),
})
B.FINISH.update(crystal_water=dict(ao_amt=0.25, edge_amt=0.0), crystal_fall=dict(ao_amt=0.1, edge_amt=0.0),
                crystal_foam=dict(ao_amt=0.0, edge_amt=0.0), crystal_rock_smooth=dict(edge_amt=0.0, ao_amt=0.45),
                crystal_gold=dict(ao_amt=0.25, edge_amt=0.4))


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def solid(planes):
    """The convex solid inside planes [(normal, distance)]: a list of (plane number, corners in order)."""
    ps = [(Vector(n).normalized(), d / Vector(n).length) for n, d in planes]
    on = [[] for _ in ps]
    for i, j, l in itertools.combinations(range(len(ps)), 3):
        (a, da), (b, db), (c, dc) = ps[i], ps[j], ps[l]
        det = a.dot(b.cross(c))
        if abs(det) < 1e-6:
            continue
        p = (b.cross(c) * da + c.cross(a) * db + a.cross(b) * dc) / det
        if all(n.dot(p) <= d + 1e-4 for n, d in ps):
            for q in (i, j, l):
                if all((p - o).length > 0.02 for o in on[q]):
                    on[q].append(p)
    out = []
    for i, pts in enumerate(on):
        if len(pts) < 3:
            continue
        n, c = ps[i][0], sum(pts, Vector()) / len(pts)
        a = n.orthogonal().normalized()
        b = n.cross(a)
        pts.sort(key=lambda p: math.atan2((p - c).dot(b), (p - c).dot(a)))
        out.append((i, pts))
    return out


def gem(k, foot, tip, r, hue="violet", seed=1, sides=6, turn=0.0, point=0.24, taper=0.90, off=(0.12, 0.0), blunt=0.0, both=0.0, squash=1.0,
        bevel=None, ground=0.0, roof=None, wide=0.34, cut=True):
    """One cut crystal from foot to tip.
    point: length of the pointed end (part of the whole); one face of it runs `wide` further down. off: the tip's place off the middle (in r).
    blunt: cuts the very tip off. both > 0: pointed at the foot too (the widest place that far up). ground / roof: heights to cut it flat at."""
    rng = random.Random(seed * 7919 + 13)
    foot, tip = Vector(foot), Vector(tip)
    z = (tip - foot).normalized()
    L = (tip - foot).length
    x = (V(1, 0, 0) - z * z.x).normalized() if abs(z.x) < 0.9 else (V(0, 1, 0) - z * z.y).normalized()
    y = z.cross(x)
    W = lambda a, b, c: x * a + y * b + z * c
    T = V(off[0] * r, off[1] * r, L)
    planes = []
    big = rng.randrange(sides)
    low = both * L if both else 0.0
    for i in range(sides):
        a = TAU * i / sides + turn + rng.uniform(-0.17, 0.17)
        q = r * rng.uniform(0.84, 1.03)
        c, s = math.cos(a), math.sin(a) * squash
        lean = (1 - taper) * r / L * rng.uniform(0.5, 1.4)
        planes.append((V(c, s, lean), q + lean * low))
        h = L * (1 - point * (rng.uniform(0.55, 1.15) + (wide / point * 0.55 if i == big else 0)))    # where this side's end face starts
        qq = q - lean * (h - low)
        e = V(c * qq - T.x * 0, s * qq, h)
        run = qq - (T.x * c + T.y * s)
        n = V(c * (L - h), s * (L - h), run)
        planes.append((n, n.dot(T)))
        if both:
            h2 = low * rng.uniform(0.62, 1.0)
            n = V(c * h2, s * h2, -q)
            planes.append((n, 0.0))
    if cut:                                                  # one narrow side cut along an edge
        a = TAU * (big + 0.5) / sides + turn
        planes.append((V(math.cos(a), math.sin(a) * squash, (1 - taper) * r / L), r * 0.985))
    if blunt:
        n = V(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 1)
        planes.append((n, n.dot(T) - blunt * r))
    planes.append((V(0, 0, -1), r * 3 if ground is not None and not both and foot.z < ground + 0.5 else 0.0))   # a leaning one goes on into the ground
    world = [(foot * 0 + W(*n), d + W(*n).dot(foot)) for n, d in planes]
    if ground is not None:
        world.append((V(0, 0, -1), -ground))
    if roof is not None:
        world.append((V(0, 0, 1), roof))
    bm = bmesh.new()
    for _, pts in solid(world):
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new(vs)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bv = max(0.05, r * 0.055) if bevel is None else bevel
    edge = set()
    if bv:
        res = bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bv, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
        edge = set(res["faces"])
    kb = k.bm
    layer = kb.loops.layers.float_vector.get("gem") or kb.loops.layers.float_vector.new("gem")
    m0, m1 = k.mi("crystal_" + hue), k.mi("crystal_%s_edge" % hue)
    vm = {v: kb.verts.new(v.co) for v in bm.verts}
    order = {}
    for f in bm.faces:
        g = kb.faces.new([vm[v] for v in f.verts])
        g.material_index = m1 if f in edge else m0
        n = f.normal
        across = z.cross(n)
        across = across.normalized() if across.length > 0.05 else x
        mid = f.calc_center_median()
        order[f] = ((len(order) * 0.381 + rng.random() * 0.3) % 1.0)
        for lp in g.loops:
            p = lp.vert.co
            lp[layer] = V((p - foot).dot(z) / L, (p - mid).dot(across) / r * 1.7, order[f])
    bm.free()


def growth(k, foot, tip, r, hue, seed, ang, frac=0.7, q=0.56, ground=0.0, start=0.0):
    """A second crystal grown along the side of the big one between foot and tip: the step you see on real quartz. ang: the side it is on (-pi/2: front)."""
    foot, tip = Vector(foot), Vector(tip)
    z = (tip - foot).normalized()
    x = (V(1, 0, 0) - z * z.x).normalized()
    o = (x * math.cos(ang) + z.cross(x) * math.sin(ang)) * r * 0.72
    a = foot + o + (tip - foot) * start
    gem(k, a, foot + o * 0.96 + (tip - foot) * frac, r * q, hue, seed, turn=ang, point=0.24, taper=0.9, ground=ground, both=0.2 if start else 0.0)


def crag(k, at, size, seed, yaw=0.0, lean=(0.0, 0.0), taper=0.74, key="crystal_rock", segs=2, up=1, bevel=0.075):
    """One upright cave rock: straight worn sides, a slanted head with broken shoulders, soft edges. up=-1: hanging from at."""
    rng = random.Random(seed * 131 + 7)
    a, b, h = size[0] / 2, size[1] / 2, size[2]
    n = rng.choice((6, 7))
    planes = [(V(0, 0, -1), 0.0)]
    for i in range(n):
        g = TAU * (i + rng.uniform(-0.2, 0.2)) / n
        c, s = math.cos(g), math.sin(g)
        planes.append((V(c / a, s / b, (1 - taper) / h * rng.uniform(0.3, 1.6)), rng.uniform(0.90, 1.05)))
    g = rng.uniform(0, TAU)
    for j, (tl, q) in enumerate(((0.34, 1.0), (0.95, 0.96), (1.25, 0.98))):       # the head: one broad slope and two shoulders
        e = g + j * 2.2 + rng.uniform(-0.3, 0.3)
        nn = V(math.cos(e) * tl * h / max(a, h * 0.5) * 0.7, math.sin(e) * tl * h / max(b, h * 0.5) * 0.7, 1)
        planes.append((nn, h * q + (abs(nn.x) * a + abs(nn.y) * b) * (0.0 if j == 0 else 0.34)))
    planes.append((V(0, 0, 1), h))
    bm = bmesh.new()
    for _, pts in solid(planes):
        bm.faces.new([bm.verts.new(p) for p in pts])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=min(a, b) * 0.06)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel:
        ed = [e for e in bm.edges if (e.verts[0].co.z + e.verts[1].co.z) > 1e-3]
        bmesh.ops.bevel(bm, geom=ed, offset=min(a, b) * 2 * bevel, offset_type="OFFSET", segments=segs, profile=0.6, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z")
    idx = k.mi(key)
    vm = {}
    for v in bm.verts:
        c = v.co
        p = M @ V(c.x, c.y, 0)
        vm[v] = k.bm.verts.new((p.x + lean[0] * c.z, p.y + lean[1] * c.z, at[2] + max(0.0, c.z) * up))
    for f in bm.faces:
        k.bm.faces.new([vm[v] for v in f.verts]).material_index = idx
    bm.free()


def crags(s, items):
    """items: (x, y, width, depth, height, seed[, lean x, lean y])."""
    for x, y, a, b, h, sd, *l in items:
        crag(s.k, (x, y, 0), (a, b, h), sd, yaw=sd * 0.7, lean=tuple(l) or (0.0, 0.0))


def smooth_rock(k, at, size, seed, key="crystal_rock_smooth", planes=(), cutkey="crystal_cut", level=3, wob=0.10, bevel=0.0, M=None, ground=0.0):
    """A big water-worn boulder. planes: [(point, normal)] in its own space, cut flat (the side the normal points to goes)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=level, radius=1.0)
    dirs = [V(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)).normalized() for _ in range(9)]
    flat = [V(rng.gauss(0, 1), rng.gauss(0, 1), rng.uniform(-0.2, 1)).normalized() for _ in range(6)]
    for v in bm.verts:
        p = v.co.copy()
        q = 1 + wob * sum(math.sin(p.dot(d) * (1.4 + 0.22 * i) + i) for i, d in enumerate(dirs)) / 4
        for d in flat:                                       # broad worn faces
            h = p.dot(d) * q
            if h > 0.80:
                q -= (h - 0.80) * 0.72
        v.co = V(p.x * q * size[0] / 2, p.y * q * size[1] / 2, p.z * q * size[2] / 2)
    idx, cdx = k.mi(key), k.mi(cutkey)
    for f in bm.faces:
        f.material_index = 0
    for co, no in planes:
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True, dist=0.001)
        for f in bmesh.ops.contextual_create(bm, geom=[e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)])["faces"]:
            f.material_index = 1
    if bevel:
        ed = [e for e in bm.edges if len(e.link_faces) == 2 and e.link_faces[0].material_index != e.link_faces[1].material_index]
        bmesh.ops.bevel(bm, geom=ed, offset=bevel, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True, material=0)
    bmesh.ops.transform(bm, matrix=M if M is not None else Matrix.Translation(at), verts=bm.verts[:])
    if ground is not None:                                   # flat where it stands
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=V(0, 0, ground), plane_no=V(0, 0, -1), clear_outer=True, dist=0.001)
        bmesh.ops.contextual_create(bm, geom=[e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)])
    vm = {v: k.bm.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        g = k.bm.faces.new([vm[v] for v in f.verts])
        g.material_index = cdx if f.material_index == 1 else idx
    bm.free()


def rib(k, pts, a, w, d, key, at=(0, 0, 0), out=0.0, cham=0.22):
    """A curved stone arm in the upright plane at angle a. pts: (distance from the middle, height); w: width, d: depth (numbers or lists)."""
    n = len(pts)
    w = w if isinstance(w, (list, tuple)) else [w] * n
    d = d if isinstance(d, (list, tuple)) else [d] * n
    R, S, at = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0), Vector(at)
    rings = []
    for i, (r, z) in enumerate(pts):
        r0, z0 = pts[max(i - 1, 0)]
        r1, z1 = pts[min(i + 1, n - 1)]
        t = (R * (r1 - r0) + UP * (z1 - z0)).normalized()
        o = S.cross(t).normalized()
        c = at + R * r + UP * z + o * (out[i] if isinstance(out, list) else out)
        hw, hd = w[i] / 2, d[i] / 2
        q = min(hw, hd) * 2 * cham
        rings.append([c + S * sx + o * so for sx, so in ((hw - q, -hd), (hw, -hd + q), (hw, hd - q), (hw - q, hd), (-hw + q, hd), (-hw, hd - q), (-hw, -hd + q), (-hw + q, -hd))])
    k.loft(rings, key)


def curve2(pts):
    return [(p.x, p.z) for p in sm([V(a, 0, b) for a, b in pts])]


def rune(k, M, strokes, w=0.34, t=0.24, key="crystal_gold"):
    """A sign of a few broad gold strokes on the plane y = 0 of M. strokes: [(x0, z0, x1, z1)]."""
    n = (M.to_3x3() @ V(0, -1, 0)).normalized()
    for i, (x0, z0, x1, z1) in enumerate(strokes):
        k.beam(M @ V(x0, 0, z0), M @ V(x1, 0, z1), w, t + 0.02 * i, n, key, 0.06, ext=w * 0.42)


RUNES = (                                                      # invented signs, none of them from a real alphabet
    ((-0.62, -0.9, -0.62, 0.05), (0, -0.9, 0, 1.0), (0.62, -0.9, 0.62, 0.45)),       # three crystals standing
    ((0, 1, 0.62, 0), (0.62, 0, 0, -1), (0, -1, -0.62, 0), (-0.62, 0, 0, 1)),        # a cut stone
    ((-0.7, -0.8, -0.7, 0.8), (-0.7, 0.8, 0.7, 0.8), (0.7, 0.8, 0.7, -0.3), (0.7, -0.3, 0, -0.3), (0, -0.3, 0, 0.2)),  # the way down
    ((-0.6, -0.8, 0, -0.1), (0, -0.1, 0.6, -0.8), (-0.6, 0.1, 0, 0.8), (0, 0.8, 0.6, 0.1)),  # rising
)


def sign(k, M, i, size, w=None):
    rune(k, M, [tuple(q * size for q in st) for st in RUNES[i % len(RUNES)]], w or size * 0.26, max(0.16, size * 0.14))


def prismring(k, n, prof, key, at=(0, 0, 0), rot=None, bevel=0.0):
    """An upright block with n flat sides, one of them facing the front."""
    k.lathe(prof, n, key, at=at, rot=(-math.pi / 2 + math.pi / n) if rot is None else rot, bevel=bevel)


# ---------------------------------------------------------------------------
# Crystals as tall as trees
# ---------------------------------------------------------------------------

def spire_violet(s):
    """One great shard with a lower twin grown along its side."""
    s.weight = 0.5
    k = s.k
    f, t = V(0, 0, 0), V(1.8, 0.8, 48)
    gem(k, f, t, 4.8, "violet", 3, turn=0.2, point=0.19, taper=0.78, off=(0.35, -0.15), wide=0.42)
    growth(k, f, t, 4.8, "violet", 8, -0.75, 0.66, 0.60)
    growth(k, f, t, 4.8, "violet", 6, -2.5, 0.40, 0.46)
    gem(k, (-5.4, -2.6, 0), (-13.0, -5.4, 16.5), 2.0, "violet", 5, turn=0.7, point=0.30)
    gem(k, (5.0, -5.0, 0), (9.0, -10.0, 9.6), 1.35, "rose", 11, turn=0.1, point=0.34)
    crags(s, ((-4.6, 3.0, 9.0, 8.0, 10.5, 1, -0.10, 0.0), (5.6, 3.0, 9.0, 8.0, 7.6, 2, 0.12, 0.0), (-1.2, -5.0, 7.4, 5.4, 4.4, 3, 0.0, -0.12), (8.6, -2.6, 5.6, 5.0, 4.2, 4, 0.18, 0.0), (-9.0, 0.0, 5.6, 5.4, 4.8, 5, -0.16, 0.0)))


def spire_cyan(s):
    """Two shards crossing."""
    s.weight = 0.55
    k = s.k
    f, t = V(-7.0, 1.4, 0), V(8.8, 0.8, 38)
    gem(k, f, t, 3.8, "cyan", 14, turn=0.35, point=0.22, taper=0.84, off=(-0.3, 0.1), wide=0.42)
    growth(k, f, t, 3.8, "cyan", 15, -2.4, 0.46, 0.55)
    gem(k, (7.0, -3.2, 0), (-7.6, -4.4, 29.0), 2.7, "cyan", 21, turn=0.1, point=0.26, taper=0.88, off=(0.3, 0))
    gem(k, (0.6, -6.2, 0), (1.8, -9.6, 9.6), 1.4, "violet", 4, turn=0.4, point=0.32)
    crags(s, ((-8.8, 2.0, 9.0, 8.4, 8.0, 11, -0.16, 0.0), (8.4, -1.4, 8.6, 7.8, 7.4, 12, 0.14, 0.0), (0.4, 3.0, 8.4, 6.8, 5.0, 13), (-3.8, -4.4, 5.8, 4.8, 3.6, 14, 0.0, -0.15), (11.8, -5.0, 4.4, 4.0, 2.8, 15, 0.1, -0.1)))


def spire_rose(s):
    """A broad leaning blade with a slanted end."""
    s.weight = 0.6
    k = s.k
    f, t = V(-5.4, 0, 0), V(10.0, -1.6, 26.0)
    gem(k, f, t, 4.3, "rose", 9, turn=0.0, point=0.26, taper=0.94, off=(0.5, 0.1), squash=1.28, wide=0.55, blunt=0.35)
    growth(k, f, t, 4.3, "rose", 19, -1.1, 0.56, 0.50)
    gem(k, (-7.4, -1.6, 0), (-13.4, -4.2, 14.4), 2.0, "rose", 17, turn=0.5, point=0.28)
    gem(k, (3.4, -4.2, 0), (6.6, -8.6, 7.0), 1.2, "violet", 6, turn=0.2, point=0.34)
    crags(s, ((-8.0, 2.4, 9.4, 8.4, 9.0, 21, -0.12, 0.0), (1.8, 1.4, 8.6, 8.6, 5.6, 22, 0.16, 0.0), (-4.2, -5.0, 6.8, 5.0, 4.0, 23, 0.0, -0.14), (6.8, 1.8, 4.8, 4.6, 2.8, 24, 0.14, 0.0)))


def spire_twin(s):
    """A crystal pointed at both ends, standing in a cradle of rock."""
    s.weight = 0.45
    k = s.k
    gem(k, (0, 0, 0.6), (-1.2, 0, 54), 6.3, "violet", 31, turn=0.25, point=0.27, taper=0.80, off=(-0.35, 0.1), both=0.36, wide=0.36)
    gem(k, (5.6, -3.6, 0), (4.6, -3.0, 34), 2.8, "violet", 33, turn=0.3, point=0.22, taper=0.88, off=(-0.3, 0))
    crags(s, ((8.8, -2.4, 6.4, 6.0, 9.0, 39, 0.05, 0), (5.0, -7.4, 5.8, 5.0, 5.4, 40, 0, -0.1)))
    for a, r, w, h, b in ((0.25, 6.8, 7.4, 15.0, 35), (2.6, 6.8, 8.0, 18.0, 36), (4.15, 6.6, 7.0, 10.0, 37), (1.5, 6.8, 7.4, 13.0, 38)):   # the cradle leans in
        c = polar(a, r, 0)
        crag(k, c, (w, w, h), b, yaw=a, lean=tuple(-polar(a, 0.06, 0))[:2], taper=0.62)
        c = polar(a + 0.62, r + 2.4, 0)
        crag(k, c, (w * 0.8, w * 0.72, h * 0.44), b + 10, yaw=a + 0.8, lean=tuple(polar(a, 0.12, 0))[:2])
    gem(k, (11.6, -4.4, 0), (17.6, -7.6, 15.5), 1.9, "cyan", 23, turn=0.3, point=0.30)
    gem(k, (-8.4, -3.6, 0), (-12.4, -7.0, 9.0), 1.35, "violet", 24, turn=0.1, point=0.34)


def giantbeam(s):
    """A fallen giant, its foot in the ground and its middle on a rock."""
    s.weight = 0.5
    k = s.k
    f, t = V(-21, 0.8, -1.4), V(19.8, -1.0, 22.6)
    gem(k, f, t, 4.9, "cyan", 41, turn=0.5, point=0.19, taper=0.86, off=(0.1, 0.4), wide=0.44)
    growth(k, f, t, 4.9, "cyan", 45, -0.9, 0.62, 0.52)
    crags(s, ((9.4, 1.0, 13.0, 12.0, 11.6, 51, -0.05, 0.0), (15.4, 3.0, 8.6, 8.0, 6.6, 52, 0.14, 0.0), (11.6, -6.2, 7.0, 5.6, 5.0, 53, 0.0, -0.14),
              (-19.4, 5.2, 8.6, 6.8, 7.2, 54, -0.1, 0.1), (-20.6, -4.6, 7.4, 6.0, 4.8, 55, -0.1, -0.1), (-14.4, -6.6, 5.0, 4.2, 2.8, 56), (-25.0, 1.0, 6.0, 7.0, 6.4, 57, -0.12, 0.0)))
    gem(k, (-22.0, 6.4, 0), (-28.0, 9.0, 14.6), 1.9, "violet", 47, turn=0.2, point=0.30)
    gem(k, (16.0, -4.4, 0), (20.6, -7.0, 8.4), 1.2, "rose", 48, turn=0.2, point=0.34)


# ---------------------------------------------------------------------------
# The landmark
# ---------------------------------------------------------------------------

def heartcrystal(s):
    """The Heart: a colossal cut crystal held over a round dais by six arms of stone and gold."""
    k = s.k
    z = 0.0
    for i, (r, h) in enumerate(((23.5, 1.5), (20.0, 1.5), (16.5, 1.5))):         # three broad round steps
        k.lathe([(r, 0), (r, h - 0.3), (r - 0.3, h)], 40, "crystal_stone_dim" if i == 1 else "crystal_stone", at=(0, 0, z))
        z += h
    k.lathe([(16.75, -0.95), (16.85, -0.8), (16.85, -0.45), (16.75, -0.3)], 40, "crystal_gold", at=(0, 0, z), caps=False)
    k.lathe([(13.2, 0), (13.2, 0.16), (12.2, 0.16), (12.2, 0)], 40, "crystal_gold", at=(0, 0, z), caps=False)
    # the front stair, between two stone cheeks
    for i in range(5):
        k.box((9.6, 2.4, 0.9 * (i + 1)), (0, -26.8 + 2.2 * i, 0.45 * (i + 1)), "crystal_stone", 0.1)
    for e in (-1, 1):
        k.box((2.6, 9.6, 3.0), (e * 6.1, -23.4, 1.5), "crystal_stone_dim", 0.25)
        k.box((3.0, 10.0, 0.5), (e * 6.1, -23.4, 3.2), "crystal_gold", 0.14)
        k.box((3.2, 3.2, 5.6), (e * 6.1, -27.4, 2.8), "crystal_stone", 0.3)
        prismring(k, 4, [(2.7, 0), (2.7, 0.5), (1.5, 1.4), (0, 1.7)], "crystal_gold", at=(e * 6.1, -27.4, 5.5))
        sign(k, Matrix.Translation((e * 6.1, -29.0, 2.9)), 0, 1.45)
    # the pedestal: eight sides with one sign on each
    prismring(k, 8, [(10.2, 0), (10.2, 0.9), (9.2, 1.5), (8.4, 1.9), (8.0, 6.4), (9.0, 7.1), (9.6, 7.4), (9.6, 8.2), (8.8, 8.6), (5.4, 8.6)], "crystal_stone", at=(0, 0, z))
    prismring(k, 8, [(9.72, 7.48), (9.88, 7.6), (9.88, 8.0), (9.72, 8.12)], "crystal_gold", at=(0, 0, z))
    for i in range(8):
        a = -math.pi / 2 + TAU * i / 8
        M = Matrix.Translation((0, 0, z + 4.15)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Translation((0, -7.58, 0)) @ Matrix.Rotation(-0.08, 4, "X")
        sign(k, M, (1, 0, 3, 2)[i % 4], 1.75)
    k.lathe([(5.0, 0), (6.6, 1.2), (7.2, 2.6), (6.8, 2.7), (5.6, 1.4), (0, 0.9)], 24, "crystal_gold", at=(0, 0, z + 8.5))   # the bowl
    s.part("GlowCyan").lathe([(5.9, 0), (5.6, 0.7), (0, 0.9)], 24, "deep_glow", at=(0, 0, z + 9.9))
    # the crystal: pointed both ways, with a girdle of cut corners
    foot, top = z + 10.2, 66.0
    gem(k, (0, 0, foot), (0, 0, top), 9.4, "heart", 53, sides=8, turn=math.pi / 8, point=0.34, taper=0.80, off=(0.05, 0), both=0.40, wide=0.16, bevel=0.42)
    # the arms
    for i in range(6):
        a = TAU * i / 6
        tall = i in (0, 2, 4)
        q = curve2([(12.0, z - 0.2), (13.8, z + 5.0), (15.4, z + 13.0), (14.4, z + 21.5), (10.8, z + 28.0), (8.3, z + 31.5)] if not tall else
                   [(12.0, z - 0.2), (14.6, z + 5.0), (17.4, z + 15.0), (17.2, z + 26.0), (13.2, z + 35.0), (7.6, z + 40.5)])
        n = len(q)
        w = [4.6 - 2.8 * (j / (n - 1)) for j in range(n)]
        d = [4.4 - 2.8 * (j / (n - 1)) for j in range(n)]
        cut = n - 5
        rib(k, q[:cut + 1], a, w[:cut + 1], d[:cut + 1], "crystal_stone")
        rib(k, q[cut:], a, [v * 1.12 for v in w[cut:-1]] + [0.3], [v * 1.12 for v in d[cut:-1]] + [0.3], "crystal_gold")
        rib(k, [(r, h) for r, h in q[2:cut + 1]], a, [v * 0.30 for v in w[2:cut + 1]], 0.5, "crystal_gold", out=[v / 2 for v in d[2:cut + 1]])
        c = polar(a, 12.2, z)
        k.box((5.8, 6.4, 2.6), (c.x, c.y, z + 1.2), "crystal_stone_dim", 0.35, rz=a)
        k.box((6.1, 6.7, 0.5), (c.x, c.y, z + 2.2), "crystal_gold", 0.12, rz=a)
    # great shards standing round it
    for x, y, tx, ty, L, r, hue, sd in ((-25, 5, -31, 7, 31, 3.5, "violet", 61), (-20.5, 14, -23, 19, 21, 2.6, "cyan", 62), (25.5, 6, 31, 8, 25, 3.2, "cyan", 63), (19.5, 15, 22, 21, 33, 3.4, "violet", 64), (28.5, -5.5, 33, -8, 12, 1.9, "rose", 65)):
        gem(k, (x, y, 0), (tx, ty, L), r, hue, sd, turn=sd * 0.4, point=0.24, taper=0.86)
        if r > 3:
            growth(k, (x, y, 0), (tx, ty, L), r, hue, sd + 9, -1.9 if x > 0 else -1.0, 0.55, 0.5)
    crags(s, ((-28, 9, 9, 8, 9.0, 61, -0.1, 0), (-23.6, 9.6, 8, 7, 6, 62), (-29.6, 2.0, 7, 6.4, 5.0, 63, -0.15, 0), (28.6, 10, 9, 8, 7.6, 64, 0.12, 0), (21.2, 19, 9, 7.6, 9, 65), (29.8, 2.6, 7, 6, 4.6, 66, 0.1, 0), (30.6, -8, 5.0, 4.4, 2.8, 67), (-19, 18, 7, 6, 6, 68)))
    s.weight = 0.5


# ---------------------------------------------------------------------------
# Over the trail, against the walls
# ---------------------------------------------------------------------------

def crystalarch(s):
    """Two giants leaning together over the trail."""
    s.weight = 0.45
    k = s.k
    gem(k, (-22.4, 0.6, 0), (4.8, -1.6, 46), 4.7, "violet", 71, turn=0.3, point=0.20, taper=0.80, off=(0.15, 0), wide=0.3)
    gem(k, (22.0, 1.4, 0), (-3.4, 3.8, 38.5), 4.2, "cyan", 72, turn=0.2, point=0.20, taper=0.82, off=(-0.15, 0), wide=0.3)
    growth(k, (-22.4, 0.6, 0), (4.8, -1.6, 46), 4.7, "violet", 76, 2.6, 0.60, 0.55)
    growth(k, (22.0, 1.4, 0), (-3.4, 3.8, 38.5), 4.2, "cyan", 77, -0.7, 0.50, 0.55)
    gem(k, (-25.6, -2.6, 0), (-31.4, -5.0, 19), 2.4, "violet", 73, turn=0.6, point=0.28)
    gem(k, (25.6, -1.6, 0), (30.0, -3.8, 24), 2.6, "cyan", 74, turn=0.2, point=0.26)
    gem(k, (21.8, -5.4, 0), (23.2, -9.0, 9.0), 1.4, "rose", 75, turn=0.4, point=0.34)
    crags(s, ((-27.4, 4.0, 10.4, 10.0, 11.5, 71, -0.10, 0), (-22.2, -4.2, 7.0, 6.0, 5.4, 72, 0, -0.1), (-30.6, -1.8, 6.4, 6.0, 5.4, 73, -0.15, 0), (-21.6, 6.0, 7.4, 6.4, 5.6, 74),
              (27.0, 4.4, 10.0, 10.0, 9.0, 75, 0.12, 0), (21.6, -3.2, 6.4, 5.8, 6.6, 76, 0, -0.1), (30.2, -1.4, 6.4, 6.0, 4.2, 77, 0.15, 0), (21.4, 6.6, 7.0, 6.4, 5.0, 78)))


def rim(k, seed, rx, ry, w, h, key, n=30, low=None):
    """One smooth bank round a pool. Returns the shore as a function of the angle."""
    rng = random.Random(seed)
    ph = [rng.uniform(0, TAU) for _ in range(6)]
    R = lambda a: 1 + 0.10 * math.sin(2 * a + ph[0]) + 0.06 * math.sin(3 * a + ph[1])
    H = lambda a: h * (0.75 + 0.35 * math.sin(2 * a + ph[2]) + 0.20 * math.sin(5 * a + ph[3])) * (1 if low is None else (0.45 + 0.55 * min(1, abs(math.atan2(math.sin(a - low), math.cos(a - low))) / 0.9)))
    ring = lambda off, q, z: [V(math.cos(TAU * i / n) * (rx * R(TAU * i / n) + off), math.sin(TAU * i / n) * (ry * R(TAU * i / n) + off), z + q * max(0.4, H(TAU * i / n))) for i in range(n)]
    k.loft([ring(w * 1.15, 0, 0), ring(w * 0.95, 0.62, 0), ring(w * 0.55, 1.0, 0), ring(w * 0.12, 0.86, 0), ring(-w * 0.16, 0.0, 0.5), ring(-w * 0.22, 0, 0.0)], key, caps=False)
    return lambda a, off=0.0: V(math.cos(a) * (rx * R(a) + off), math.sin(a) * (ry * R(a) + off), 0)


def still(k, shore, z, key="crystal_water", n=30, q=0.4):
    ring = lambda f: [shore(TAU * i / n, q) * f + UP * z for i in range(n)]
    k.loft([[p - UP * 0.5 for p in ring(1.0)], ring(1.0), [p + UP * 0.03 for p in ring(0.55)], [p + UP * 0.04 for p in ring(0.06)]], key)


def mirrorpool(s):
    """Still water with three crystals standing over it."""
    s.weight = 0.6
    k = s.k
    shore = rim(k, 5, 13.6, 9.4, 3.0, 1.7, "crystal_rock", low=-math.pi / 2)
    still(s.part("Water"), shore, 0.75)
    gem(k, (9.4, 6.6, 0), (11.8, 9.0, 21), 2.5, "violet", 81, turn=0.2, point=0.24, taper=0.84)
    gem(k, (4.2, 8.8, 0), (2.6, 11.4, 13.4), 1.9, "cyan", 82, turn=0.5, point=0.28)
    gem(k, (13.4, 2.6, 0), (17.6, 3.0, 11.0), 1.5, "rose", 83, turn=0.1, point=0.32)
    crags(s, ((8.0, 10.6, 8.0, 6.4, 6.8, 81), (13.4, 7.0, 6.6, 6.0, 5.2, 82, 0.1, 0.1), (2.0, 11.8, 6.0, 5.0, 4.4, 83, 0, 0.1), (16.2, 1.6, 4.8, 5.0, 3.2, 84, 0.1, 0), (-14.2, 5.4, 7.0, 6.0, 5.4, 85, -0.1, 0.1), (-17.0, 0.4, 5.0, 4.8, 3.2, 86)))
    # a flat stone to step on
    k.lathe([(2.6, 0), (2.7, 0.7), (2.4, 1.1), (0, 1.15)], 11, "crystal_stone", at=(-4.2, -7.6, 0))
    k.lathe([(2.46, 1.0), (2.3, 1.2), (1.8, 1.24), (1.7, 1.1)], 11, "crystal_gold", at=(-4.2, -7.6, 0), caps=False)


def sheet(k, prof, x0, x1, key, n=6, bow=0.8, thick=0.6):
    """A smooth ribbon of water. prof: [(y, z, widening)] from the lip down."""
    rings = []
    for i, (y, z, g) in enumerate(prof):
        y0, z0, _ = prof[max(i - 1, 0)]
        y1, z1, _ = prof[min(i + 1, len(prof) - 1)]
        o = V(0, z1 - z0, -(y1 - y0)).normalized()               # out of the sheet, towards the viewer
        if o.y > 0:
            o = -o
        c, h = (x0 + x1) / 2, (x1 - x0) / 2 * g
        fr = [V(c + h * u, y, z) + o * bow * (1 - u * u) for u in [j / n * 2 - 1 for j in range(n + 1)]]
        rings.append(fr + [V(c + h * 0.96, y, z) - o * thick, V(c - h * 0.96, y, z) - o * thick])
    k.loft(rings, key)


def crystalfalls(s):
    """Glowing water out of an old stone spout, down a rock face into a basin."""
    k = s.k
    crags(s, ((0, 9.4, 21, 11, 37, 91), (-10.6, 7.6, 14, 13, 30, 92, -0.03, 0), (11.4, 7.8, 14, 13, 33, 93, 0.03, 0), (-17.4, 5.6, 11, 11, 19, 94, -0.04, 0), (18.2, 5.4, 11, 11, 16, 95, 0.05, 0),
              (-11.0, 2.4, 9.4, 9, 15.5, 96), (12.0, 2.4, 9.6, 9, 12, 97), (0, 4.6, 15, 9, 21, 98), (-18.2, -0.8, 7.4, 7, 8, 99), (18.4, -1.0, 7.6, 7, 7, 100)))
    w = s.part("Water")
    # the upper fall runs out of a stone mouth in the rock and over the ledge
    k.box((9.6, 6.6, 1.6), (0, 3.0, 29.0), "crystal_stone", 0.25)
    for e in (-1, 1):
        k.box((1.7, 6.8, 4.4), (e * 4.4, 3.0, 31.4), "crystal_stone", 0.25)
        k.box((2.1, 7.2, 0.7), (e * 4.4, 3.0, 33.8), "crystal_gold", 0.14)
    k.box((10.0, 0.5, 0.8), (0, -0.42, 29.0), "crystal_gold", 0.12)
    prof = [(p.y, p.z, 1 + 0.42 * i / 21) for i, p in enumerate(sm([V(0, 5.6, 30.4), V(0, 0.4, 30.4), V(0, -1.6, 29.0), V(0, -2.2, 24), V(0, -2.5, 17.5), V(0, -3.6, 15.4), V(0, -5.0, 11), V(0, -5.6, 1.0)]))]
    sheet(w, prof, -3.1, 3.1, "crystal_fall")
    shore = None
    n = 32
    ring = lambda q, zz, yy=0.0: [V(math.cos(TAU * i / n) * 13.0 * q, -8.4 + yy + math.sin(TAU * i / n) * 6.4 * q, zz) for i in range(n)]
    # basin: half old masonry, a broad rounded lip with a gold line
    k.loft([ring(1.16, 0), ring(1.16, 1.5), ring(1.12, 1.9), ring(1.0, 1.9), ring(0.97, 1.5), ring(0.97, 0)], "crystal_stone", caps=False)
    k.loft([ring(1.165, 0.9), ring(1.18, 1.0), ring(1.18, 1.35), ring(1.165, 1.45)], "crystal_gold", caps=False)
    w.loft([ring(0.99, 0.6), ring(0.99, 1.1), ring(0.5, 1.13), ring(0.05, 1.14)], "crystal_water")
    w.lathe([(5.0, 1.12), (4.4, 1.5), (3.0, 1.75), (0, 1.9)], 16, "crystal_foam", M=Matrix.Translation((0, -6.6, 0)) @ Matrix.Diagonal((1.05, 0.5, 1, 1)), caps=False)
    gem(k, (-11.6, 0.4, 10), (-15.4, -5.2, 25), 2.2, "violet", 91, turn=0.3, point=0.28)
    gem(k, (12.4, 0.6, 7), (16.4, -4.8, 23), 2.5, "cyan", 92, turn=0.2, point=0.26)
    gem(k, (20.6, -4.4, 0), (25.4, -8.0, 8.6), 1.4, "rose", 93, turn=0.6, point=0.34)
    gem(k, (-19.8, -4.4, 0), (-24.6, -7.6, 11.5), 1.7, "cyan", 94, turn=0.6, point=0.32)
    s.weight = 0.7


# ---------------------------------------------------------------------------
# What the old people left
# ---------------------------------------------------------------------------

def stoneshrine(s):
    """A small open shrine: a crystal in a gold frame under a stone roof."""
    k = s.k
    k.box((17, 13, 1.1), (0, 0, 0.55), "crystal_stone_dim", 0.2)
    k.box((14.4, 10.6, 1.1), (0, 0.3, 1.6), "crystal_stone", 0.2)
    k.box((6.4, 2.4, 1.1), (0, -6.4, 0.55), "crystal_stone", 0.18)
    k.box((5.6, 1.6, 0.55), (0, -5.6, 1.35), "crystal_stone", 0.12)
    z = 2.15
    for x, y, h in ((-5.4, -3.2, 11.0), (5.4, -3.2, 11.0), (-5.4, 3.6, 11.0), (5.4, 3.6, 11.0)):
        k.box((2.7, 2.7, 1.2), (x, y, z + 0.6), "crystal_stone_dim", 0.2)
        prismring(k, 8, [(1.08, 1.0), (0.94, h - 1.6)], "crystal_stone", at=(x, y, z))
        prismring(k, 8, [(1.12, h - 2.1), (1.22, h - 1.9), (1.22, h - 1.5), (1.12, h - 1.3)], "crystal_gold", at=(x, y, z))
        prismring(k, 4, [(1.3, h - 1.4), (2.0, h - 0.3), (2.0, h)], "crystal_stone_dim", at=(x, y, z))
    z += 11.0
    k.box((15.2, 11.6, 1.3), (0, 0.2, z + 0.6), "crystal_stone", 0.22)
    k.box((15.6, 12.0, 0.5), (0, 0.2, z + 1.4), "crystal_gold", 0.12)
    # a roof that sweeps up at its corners, in two tiers
    def tier(z0, wx, wy, h, tx, ty, lift):
        rings = []
        for q in (0.0, 0.10, 0.35, 0.7, 1.0):
            f = (1 - q) ** 1.7
            ax, ay, zz = tx + (wx - tx) * f, ty + (wy - ty) * f, z0 + h * q
            up = lift * (1 - q) ** 4
            rings.append([V(sx * ax * c, 0.2 + sy * ay * d, zz + up * e) for sx, sy, c, d, e in
                          ((1, -1, 1, 1, 1), (1, 0, 0.94, 0, 0), (1, 1, 1, 1, 1), (0, 1, 0, 0.94, 0), (-1, 1, 1, 1, 1), (-1, 0, 0.94, 0, 0), (-1, -1, 1, 1, 1), (0, -1, 0, 0.94, 0))])
        base = [p - UP * 0.75 for p in rings[0]]
        k.loft([[V(p.x * 0.9, p.y * 0.9, p.z) for p in base], base, rings[0]], "crystal_gold")
        k.loft(rings, "crystal_stone_dim")
    tier(z + 2.2, 10.6, 8.6, 3.8, 4.6, 3.4, 1.5)
    k.box((8.4, 6.2, 1.5), (0, 0.2, z + 6.4), "crystal_stone", 0.2)
    tier(z + 7.4, 6.6, 5.2, 3.4, 0.8, 0.7, 1.0)
    prismring(k, 6, [(1.0, 0), (1.35, 0.5), (0.8, 1.1), (0.5, 1.3)], "crystal_gold", at=(0, 0.2, z + 10.6))
    gem(k, (0, 0.2, z + 11.6), (0, 0.2, z + 16.2), 0.95, "cyan", 101, turn=0.2, point=0.42)
    # the crystal in its frame
    prismring(k, 8, [(3.0, 0), (3.0, 0.5), (2.3, 0.9), (2.1, 2.2), (2.7, 2.7), (2.7, 3.2)], "crystal_stone_dim", at=(0, 0.6, 2.15))
    prismring(k, 8, [(2.78, 2.7), (2.9, 2.8), (2.9, 3.05), (2.78, 3.15)], "crystal_gold", at=(0, 0.6, 2.15))
    zc = 9.1
    n = 24
    for (r0, r1, d) in ((3.45, 2.85, 0.55),):
        o = [(math.cos(TAU * i / n + TAU / 48), math.sin(TAU * i / n + TAU / 48)) for i in range(n)]
        rings = [[V(c * r0, 0.6 - d, zc + q * r0) for c, q in o], [V(c * r0, 0.6 + d, zc + q * r0) for c, q in o], [V(c * r1, 0.6 + d, zc + q * r1) for c, q in o], [V(c * r1, 0.6 - d, zc + q * r1) for c, q in o]]
        k.loft(rings + [rings[0]], "crystal_gold", caps=False)
    s.part("GlowViolet").loft([[V(math.cos(TAU * i / 6) * r, 0.6 + math.sin(TAU * i / 6) * r * 0.8, zc + h) for i in range(6)] for r, h in ((0.12, -2.95), (1.35, -0.7), (1.35, 0.8), (0.12, 2.95))], "deep_glow")
    k.box((3.6, 0.8, 3.2), (0, -5.7, z + 0.2), "crystal_stone_dim", 0.2)              # the keystone and its sign
    sign(k, Matrix.Translation((0, -6.12, z - 0.1)), 0, 1.05, 0.34)
    crags(s, ((-9.8, 4.0, 5.8, 5.4, 5.0, 101, -0.1, 0), (10.0, 4.8, 5.2, 5.0, 3.6, 102, 0.1, 0)))
    gem(k, (-10.4, 1.4, 0), (-14.0, -0.6, 10.0), 1.3, "violet", 103, turn=0.4, point=0.34)


def shaft(k, M, z0, z1, r0, r1, key="crystal_stone", n=8, broken=None):
    """An eight-sided pillar shaft. broken: how far its end slants."""
    rings = []
    for z, r in ((z0, r0), (z1, r1)):
        rings.append([M @ V(math.cos(TAU * (i + 0.5) / n) * r, math.sin(TAU * (i + 0.5) / n) * r, z + (broken * (math.cos(TAU * i / n + 0.6) + 0.5 * math.cos(TAU * 2 * i / n)) if broken and z == z1 else 0)) for i in range(n)])
    k.loft(rings, key, bevel=0.10)


def runepillar(s):
    """A carved pillar with a crystal held on top."""
    k = s.k
    I = Matrix.Identity(4)
    k.box((7.0, 7.0, 1.0), (0, 0, 0.5), "crystal_stone_dim", 0.2)
    k.box((5.6, 5.6, 1.0), (0, 0, 1.4), "crystal_stone", 0.2)
    shaft(k, I, 1.8, 15.6, 2.3, 1.85)
    prismring(k, 8, [(2.42, 2.0), (2.62, 2.2), (2.62, 3.0), (2.42, 3.2)], "crystal_gold", rot=TAU / 16)
    for z, i in ((6.4, 0), (10.6, 1)):
        for a in (0, math.pi / 2, math.pi, -math.pi / 2):
            r = (2.3 - 0.45 * (z - 1.8) / 13.8) * math.cos(TAU / 16)
            M = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -r, z)) @ Matrix.Rotation(-0.032, 4, "X")
            sign(k, M, i, 1.25 if i == 0 else 1.15, 0.30)
    prismring(k, 8, [(1.98, 13.2), (2.2, 13.4), (2.2, 14.3), (1.98, 14.5)], "crystal_gold", rot=TAU / 16)
    prismring(k, 8, [(1.8, 15.4), (2.9, 16.8), (2.9, 17.6), (2.5, 17.9), (0, 17.9)], "crystal_stone_dim", rot=TAU / 16)
    gem(k, (0, 0, 17.4), (0.2, 0, 25.4), 1.5, "cyan", 111, turn=0.3, point=0.36, taper=0.92)
    for i in range(4):                                       # four gold claws
        a = math.pi / 4 + i * math.pi / 2
        rib(k, curve2([(1.9, 17.7), (2.35, 18.8), (2.0, 20.2), (1.42, 21.1)]), a, [0.8, 0.8, 0.78, 0.74, 0.7, 0.66, 0.6, 0.54, 0.46, 0.3], 0.5, "crystal_gold")
    s.rock((3.4, 2.8, 1.8), (3.9, -2.2, 0), "crystal_rock", yaw=0.4)
    s.rock((2.6, 2.4, 1.2), (-3.9, 2.0, 0), "crystal_rock", yaw=-0.3)


def brokenpillar(s):
    """The same pillar, fallen: a stump, the shaft on the ground, the crystal come loose."""
    k = s.k
    c = V(-7.6, 1.2, 0)
    k.box((7.0, 7.0, 1.0), c + UP * 0.5, "crystal_stone_dim", 0.2, rz=0.12)
    k.box((5.6, 5.6, 1.0), c + UP * 1.4, "crystal_stone", 0.2, rz=0.12)
    S = Matrix.Translation(c) @ Matrix.Rotation(0.12, 4, "Z")
    shaft(k, S, 1.8, 6.0, 2.3, 2.16, broken=0.8)
    k.lathe([(2.42, 2.0), (2.62, 2.2), (2.62, 3.0), (2.42, 3.2)], 8, "crystal_gold", rot=TAU / 16, M=S)
    ax = V(math.cos(-0.22), math.sin(-0.22), 0.055).normalized()               # from the break to the head, which holds it up a little
    sx = V(0, 0, 1).cross(ax).normalized()
    D = B.frame_matrix(V(-2.2, -0.4, 2.12), sx, ax.cross(sx), ax)
    shaft(k, D, 9.6, 0.4, 1.9, 2.2, broken=-0.7)
    k.lathe([(1.96, 7.0), (2.2, 7.2), (2.2, 8.1), (1.96, 8.3)], 8, "crystal_gold", rot=TAU / 16, M=D)
    k.lathe([(1.9, 9.4), (2.86, 10.7), (2.86, 11.6), (2.5, 11.9), (0, 11.9)], 8, "crystal_stone_dim", rot=TAU / 16, M=D)
    M = D @ Matrix.Rotation(0, 4, "Z")
    # its sign, on the side that faces the viewer
    best = min(range(8), key=lambda i: (D.to_3x3() @ V(math.cos(TAU * i / 8), math.sin(TAU * i / 8), 0)).dot(V(0, 1, -0.6)))
    a = TAU * best / 8
    F = D @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Translation((0, -2.02 * math.cos(TAU / 16), 4.0))
    sign(k, F, 1, 1.25, 0.32)
    gem(k, (11.6, -4.6, 0.2), (17.6, -7.2, 3.0), 1.5, "cyan", 111, turn=0.3, point=0.36, taper=0.92)
    s.rock((4.4, 3.6, 2.4), (11.6, 1.0, 0), "crystal_rock", yaw=0.4)
    s.rock((2.6, 2.2, 1.3), (1.6, -4.4, 0), "crystal_stone", yaw=0.5, bevel=0.08)
    s.rock((1.8, 1.6, 0.9), (4.4, -5.4, 0), "crystal_stone", yaw=-0.5, bevel=0.08)


def crystallamp(s):
    """A lamp post of the old people: one crystal in a cage of three gold bows."""
    k = s.k
    k.lathe([(2.0, 0), (2.0, 0.6), (1.7, 0.9), (1.2, 1.1)], 8, "crystal_stone_dim")
    prismring(k, 8, [(1.15, 1.0), (0.95, 1.8), (0.66, 2.6), (0.58, 7.2), (0.9, 7.8)], "crystal_stone")
    prismring(k, 8, [(0.76, 2.5), (0.9, 2.6), (0.9, 3.0), (0.74, 3.1)], "crystal_gold")
    k.lathe([(0.6, 7.4), (1.1, 7.7), (1.5, 8.3), (1.35, 8.5), (0, 8.3)], 10, "crystal_gold")
    gl = s.part("GlowCyan")
    gl.loft([[V(math.cos(TAU * i / 6 + 0.3) * r, math.sin(TAU * i / 6 + 0.3) * r, h) for i in range(6)] for r, h in ((0.1, 8.2), (0.8, 9.2), (0.86, 10.5), (0.08, 12.2))], "deep_glow")
    for i in range(3):
        rib(k, curve2([(1.3, 8.2), (1.75, 9.4), (1.62, 11.0), (0.9, 12.3), (0.12, 12.9)]), -math.pi / 2 + math.pi / 3 + TAU * i / 3, 0.36, 0.3, "crystal_gold")
    k.lathe([(0.42, 12.6), (0.5, 12.9), (0.2, 13.4), (0, 14.4)], 6, "crystal_gold")
    s.weight = 1.3


# ---------------------------------------------------------------------------
# Rocks
# ---------------------------------------------------------------------------

def splitboulder(s):
    """A great smooth boulder split in two by what grew inside."""
    s.weight = 0.6
    k = s.k
    n = V(1, 0.12, 0.10).normalized()
    A = Matrix.Translation((-3.2, 0, 5.2)) @ Matrix.Rotation(-0.30, 4, "Z") @ Matrix.Rotation(-0.15, 4, "Y")
    C = Matrix.Translation((3.4, 0.2, 5.2)) @ Matrix.Rotation(0.34, 4, "Z") @ Matrix.Rotation(0.22, 4, "Y")
    smooth_rock(k, (0, 0, 0), (19, 15, 14), 7, planes=[(V(0, 0, 0), n)], M=A, bevel=0.45)
    smooth_rock(k, (0, 0, 0), (19, 15, 14), 7, planes=[(V(0, 0, 0), -n)], M=C, bevel=0.45)
    gem(k, (0.4, 0.6, 0), (1.4, 1.2, 18.5), 1.95, "violet", 121, turn=0.3, point=0.28, taper=0.88)
    gem(k, (-0.4, -2.6, 0), (-1.6, -4.8, 12.0), 1.35, "rose", 122, turn=0.1, point=0.32)
    gem(k, (0.8, -4.6, 0), (3.0, -8.8, 7.0), 1.0, "violet", 123, turn=0.4, point=0.36)
    s.rock((3.6, 3.0, 1.8), (-6.6, -6.8, 0), "crystal_rock", yaw=0.3)


def balancedcrystal(s):
    """A great slab of rock that two crystals lifted off the ground as they grew."""
    s.weight = 0.6
    k = s.k
    gem(k, (-5.6, 0.4, 0), (-4.6, 0, 15.0), 2.9, "cyan", 131, turn=0.2, point=0.16, taper=0.92, blunt=0.7)
    growth(k, (-5.6, 0.4, 0), (-4.6, 0, 15.0), 2.9, "cyan", 134, -2.2, 0.60, 0.55)
    gem(k, (8.0, 0.8, 0), (5.4, 0.2, 11.5), 2.2, "violet", 135, turn=0.5, point=0.18, taper=0.92, blunt=0.6)
    W1.blob(k, random.Random(198), (13.0, 24.0, 7.2), (0.4, 0, 10.2), "crystal_rock", math.pi / 2 + 0.08, -0.16, 0.10)   # always this very shape: it has to rest on both
    gem(k, (4.6, 1.0, 12.0), (8.4, 1.6, 24.0), 1.5, "cyan", 132, turn=0.5, point=0.32, ground=None)
    gem(k, (-9.4, -2.4, 0), (-13.6, -5.0, 8.0), 1.2, "violet", 133, turn=0.3, point=0.34)
    crags(s, ((-8.4, 3.0, 6.0, 6.0, 5.6, 131, -0.1, 0), (10.8, 2.0, 6.0, 6.0, 4.6, 132, 0.12, 0), (-2.6, -3.2, 4.8, 4.2, 2.8, 133, 0, -0.1), (6.2, -2.6, 4.0, 3.6, 2.4, 134)))


def caverock_a(s):
    """A stand of tall worn rocks with one crystal in its shoulder."""
    s.weight = 0.5
    k = s.k
    crags(s, ((1.4, 1.2, 10.5, 9.4, 21.5, 141, 0.05, 0), (-4.6, 0.2, 9.0, 8.4, 13.5, 142, -0.06, 0), (7.4, -0.8, 7.4, 7.0, 10.0, 143, 0.08, 0), (0.6, -4.8, 7.4, 5.8, 6.2, 144, 0, -0.08), (-9.4, -2.0, 5.8, 5.4, 5.2, 145, -0.1, 0)))
    gem(k, (-4.8, -5.4, 0), (-10.0, -8.2, 14.5), 1.5, "violet", 141, turn=0.3, point=0.32)


def caverock_b(s):
    """Low worn boulders."""
    s.weight = 0.6
    k = s.k
    smooth_rock(k, (0, 0, 2.6), (12.5, 9.6, 9.0), 23)
    smooth_rock(k, (6.8, -1.8, 1.5), (7.0, 6.4, 5.4), 24)
    smooth_rock(k, (-5.6, -3.4, 1.0), (4.8, 4.2, 3.6), 25, level=2)


def shardsmall(s):
    k = s.k
    gem(k, (0, 0, 0), (0.7, 0.2, 3.0), 0.52, "violet", 151, turn=0.2, point=0.36, bevel=0)
    gem(k, (-0.9, -0.3, 0), (-1.9, -0.8, 1.9), 0.38, "cyan", 152, turn=0.5, point=0.40, bevel=0)
    crag(k, (-0.2, 0.45, 0), (2.0, 1.4, 0.8), 153, segs=1)
    s.weight = 1.5


def stonesmall(s):
    crag(s.k, (0, 0, 0), (2.7, 2.1, 1.4), 154, segs=1, bevel=0.1)
    crag(s.k, (1.8, -0.6, 0), (1.4, 1.2, 0.8), 155, segs=1, bevel=0.1)


def cavegrass(s):
    """A tuft of broad smooth blades."""
    k, rng = s.k, s.rng
    for i in range(6):
        a = TAU * i / 6 + rng.uniform(-0.3, 0.3)
        L, o = rng.uniform(1.9, 3.3), rng.uniform(0.5, 1.2)
        c = polar(a, 0.28, 0)
        q = [c, c + polar(a, o * 0.25, L * 0.45), c + polar(a, o * 0.65, L * 0.82), c + polar(a, o * 1.15, L)]
        d, t = polar(a, 1, 0), polar(a + math.pi / 2, 1, 0)
        k.loft([[p + t * w, p + d * w * 0.45, p - t * w, p - d * w * 0.45] for p, w in zip(q, (0.20, 0.34, 0.25, 0.03))], "crystal_grass")
    s.weight = 1.5


# ---------------------------------------------------------------------------
# From the ceiling (top of the model at the ceiling)
# ---------------------------------------------------------------------------

def boss(s, items, top):
    """Worn rock under the ceiling, tapering downwards."""
    for x, y, a, b, h, sd in items:
        crag(s.k, (x, y, top), (a, b, h), sd, yaw=sd * 0.7, taper=0.72, up=-1, bevel=0.10)


def hangcrystal_a(s):
    s.weight = 0.45
    H = 28.0
    k = s.k
    boss(s, ((0, 0.6, 13.5, 11, 6.4, 171), (6.4, -1.4, 8.4, 8, 4.4, 172), (-6.0, 1.4, 7.6, 7, 4.6, 173)), H)
    gem(k, (0, 0, H), (-1.0, 0, 0), 3.0, "violet", 161, turn=0.3, point=0.28, taper=0.84, ground=None, roof=H)
    growth(k, (0, 0, H), (-1.0, 0, 0), 3.0, "violet", 165, 0.9, 0.62, 0.55, ground=None)
    gem(k, (5.0, -1.8, H), (9.4, -3.6, H - 16), 1.8, "violet", 162, turn=0.1, point=0.30, ground=None, roof=H)
    gem(k, (-4.4, 1.0, H), (-7.2, 1.0, H - 9.5), 1.3, "cyan", 163, turn=0.5, point=0.34, ground=None, roof=H)


def hangcrystal_b(s):
    s.weight = 0.5
    H = 16.0
    k = s.k
    boss(s, ((0.4, 0.6, 8.0, 6.8, 5.0, 165), (-3.4, -0.6, 5.4, 5.0, 3.8, 166)), H)
    gem(k, (0.6, 0, H), (1.8, -0.4, 0), 1.9, "cyan", 171, turn=0.3, point=0.32, taper=0.86, ground=None, roof=H)
    gem(k, (-2.4, -0.6, H), (-4.8, -1.6, H - 9), 1.2, "rose", 172, turn=0.2, point=0.34, ground=None, roof=H)


def hangrock(s):
    """Two smooth stalactites of different length."""
    s.weight = 0.4
    k = s.k
    H = 19.0
    for x, y, L, r, sd in ((0, 0, 19.0, 3.6, 1), (4.9, -1.2, 10.6, 2.5, 2)):
        rng = random.Random(sd)
        n, m = 14, 9
        ph = [rng.uniform(0, TAU) for _ in range(4)]
        rings = []
        for i in range(m + 1):
            t = i / m
            q = r * (0.42 * (1 - t) ** 3.2 + 0.58 * (1 - t) ** 0.85) + (0.16 if i < m else 0.10)
            q *= 1 + 0.12 * math.sin(t * 13 + ph[0]) * (1 - t * 0.6)
            c = V(x + 0.5 * math.sin(t * 2.2 + ph[1]) - 0.5 * math.sin(ph[1]), y, H - L * t)
            rings.append([c + polar(TAU * j / n, q * (1 + 0.16 * math.sin(3 * TAU * j / n + ph[2]) * (1 - t)), 0) for j in range(n)])
        k.loft(rings, "crystal_rock_smooth")
    boss(s, ((-3.8, 1.2, 6.0, 5.4, 4.2, 167), (2.6, 2.4, 5.4, 5.0, 3.0, 168)), H)


MODELS = {
    "Spire_Violet": spire_violet, "Spire_Cyan": spire_cyan, "Spire_Rose": spire_rose, "Spire_Twin": spire_twin, "GiantBeam": giantbeam,
    "HeartCrystal": heartcrystal, "CrystalArch": crystalarch, "MirrorPool": mirrorpool, "CrystalFalls": crystalfalls,
    "StoneShrine": stoneshrine, "RunePillar": runepillar, "BrokenPillar": brokenpillar, "CrystalLamp": crystallamp,
    "SplitBoulder": splitboulder, "BalancedCrystal": balancedcrystal, "CaveRock_A": caverock_a, "CaveRock_B": caverock_b,
    "ShardSmall": shardsmall, "StoneSmall": stonesmall, "CaveGrass": cavegrass,
    "HangCrystal_A": hangcrystal_a, "HangCrystal_B": hangcrystal_b, "HangRock": hangrock,
}

# In the game every name starts with the zone's tag, and every model keeps the seed it was drawn with.
MODELS = named(MODELS, dict(
    Spire_Violet="CrystalSpireViolet", Spire_Cyan="CrystalSpireCyan", Spire_Rose="CrystalSpireRose", Spire_Twin="CrystalSpireTwin",
    GiantBeam="CrystalBeam", HeartCrystal="CrystalHeart", CrystalArch="CrystalArch", MirrorPool="CrystalPool", CrystalFalls="CrystalFalls",
    StoneShrine="CrystalShrine", RunePillar="CrystalRuneColumn", BrokenPillar="CrystalFallenColumn", CrystalLamp="CrystalLamp",
    SplitBoulder="CrystalSplitBoulder", BalancedCrystal="CrystalBalanced", CaveRock_A="CrystalRock_A", CaveRock_B="CrystalRock_B",
    ShardSmall="CrystalShards", StoneSmall="CrystalStones", CaveGrass="CrystalGrass", HangCrystal_A="CrystalHang_A", HangCrystal_B="CrystalHang_B",
    HangRock="CrystalHangRock"), against=("CrystalFalls",), hangs=("CrystalHang_A", "CrystalHang_B", "CrystalHangRock"),
    weights=dict(CrystalHeart=0.85, CrystalFalls=0.75, CrystalRock_A=0.8, CrystalSplitBoulder=0.85, CrystalBalanced=0.85, CrystalPool=0.9, CrystalLamp=1.3, CrystalShards=1.4, CrystalGrass=1.4, CrystalArch=0.9))
PACKS = {
    "Zone5": ["CrystalShrine", "CrystalRuneColumn", "CrystalFallenColumn", "CrystalLamp", "CrystalRock_B", "CrystalShards", "CrystalStones", "CrystalGrass"],
    "Zone5Falls": ["CrystalFalls", "CrystalPool", "CrystalSplitBoulder", "CrystalBalanced", "CrystalRock_A"],
    "Zone5Heart": ["CrystalHeart"],
    "Zone5Spires": ["CrystalSpireViolet", "CrystalSpireCyan", "CrystalSpireRose", "CrystalSpireTwin", "CrystalHangRock"],
    "Zone5Arch": ["CrystalBeam", "CrystalArch", "CrystalHang_A", "CrystalHang_B"],
}
