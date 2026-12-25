"""The grand pieces of the Water Feature Crate: tiered fountain, rock waterfall, moonlit spring and mill water wheel.

Not run on its own: water_crate.py bakes, checks and pictures them (see there). Clips: assets/animation/decor_water_grand.py.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import TAU, ball, blades, bloom, circle, coat, curve, faces_of, fin, leaf, moved, pebble, rect, sector, sheet, slab

T, R = Matrix.Translation, Matrix.Rotation
srgb = D.srgb


# ---------------------------------------------------------------------------
# Paints
# ---------------------------------------------------------------------------

def k_marble(N, c0, c1, vein=(150, 150, 176), much=0.5):
    """Soft stone with a few veins wandering through it."""
    base = D.B.k_solid(N, c0, c1, 0.4)
    warp = N.vnoise(N.obj, 0.55, 4.0, 0.6)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.math("ADD", N.x, N.math("ADD", N.y, N.z)), 0.9), N.math("MULTIPLY", warp, 15.0)))
    return N.mix(N.maprange(N.math("ABSOLUTE", s), 0.0, 0.13, much, 0.0), base, srgb(vein))


def k_cliff(N, c0, c1, moss0=(78, 132, 54), moss1=(150, 196, 82), amount=0.62):
    """Layered rock, with moss wherever it faces the sky."""
    n = N.vnoise(N.obj, 0.8, 4.0, 0.6)
    col = N.mix(N.centred(n, 2.2), srgb(c0), srgb(c1))
    z = N.math("ADD", N.math("MULTIPLY", N.z, 2.1), N.math("MULTIPLY", N.vnoise(N.obj, 0.5, 2.0), 3.0))
    band = N.math("SINE", N.math("MULTIPLY", z, 2.6))
    col = N.mix(N.maprange(band, 0.55, 1.0, 0.0, 0.3), col, N.mul(col, 0.74))
    col = N.mix(N.maprange(band, -0.6, -1.0, 0.0, 0.28), col, N.lighten(col, 0.4))
    m = N.vnoise(N.obj, 1.7, 3.0, 0.6)
    moss = N.mix(N.centred(N.brush(1.4), 1.3), srgb(moss0), srgb(moss1))
    edge = N.math("ADD", N.nz, N.math("MULTIPLY", N.math("SUBTRACT", m, 0.5), 1.1))
    return N.mix(N.maprange(edge, amount, amount + 0.14), col, moss)


def k_night(N, c0, c1):
    """A night sky: deep blue, lighter towards the middle, full of stars."""
    r = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", N.x, N.x), N.math("MULTIPLY", N.y, N.y)))
    cloud = N.vnoise(N.obj, 0.7, 4.0, 0.6)
    col = N.mix(N.math("ADD", N.maprange(r, 4.2, 0.0, 0.0, 0.7), N.math("MULTIPLY", N.math("SUBTRACT", cloud, 0.5), 1.1), clamp=True), srgb(c0), srgb(c1))
    v = N.voronoi(N.obj, 3.4, "F1", 1.0)
    return N.mix(N.maprange(v.outputs["Distance"], 0.13, 0.05), col, (1, 1, 1, 1))


sol = D.sol
D.B.KINDS.update(wg_marble=k_marble, wg_cliff=k_cliff, wg_night=k_night)
D.B.PAINTS.update({
    "wg_marble": ("wg_marble", dict(c0=(228, 222, 216), c1=(255, 252, 246))),
    "wg_marble_l": ("wg_marble", dict(c0=(240, 236, 230), c1=(255, 254, 250), much=0.3)),
    "wg_marble_d": ("wg_marble", dict(c0=(202, 196, 204), c1=(230, 224, 226))),
    "wg_plum": sol((96, 56, 132), (138, 92, 176), 1.2), "wg_plum_l": sol((150, 108, 190), (190, 150, 222), 1.2),
    "wg_gold": sol((222, 164, 56), (255, 220, 120), 1.0), "wg_gold_d": sol((184, 124, 40), (222, 166, 70), 1.0),
    "wg_tiles": ("bits", dict(colors=((56, 128, 150), (78, 158, 172), (112, 186, 192), (66, 140, 170)), piece=0.3, gap=0.25)),
    "wg_cliff_a": ("wg_cliff", dict(c0=(126, 124, 146), c1=(180, 176, 190))),
    "wg_cliff_b": ("wg_cliff", dict(c0=(112, 112, 138), c1=(162, 160, 180), amount=0.7)),
    "wg_cliff_c": ("wg_cliff", dict(c0=(150, 142, 150), c1=(204, 196, 194))),
    "wg_cliff_w": ("wg_cliff", dict(c0=(84, 92, 118), c1=(124, 134, 156), amount=1.3)),     # wet, behind the falls
    "wg_stream": sol((196, 230, 244), (255, 255, 255), 2.2), "wg_foam": sol((226, 244, 250), (255, 255, 255), 1.6),
    "wg_fern": sol((66, 134, 58), (112, 178, 74), 1.4), "wg_fern_l": sol((116, 178, 70), (170, 214, 98), 1.4), "wg_vine": sol((52, 112, 50), (90, 154, 66), 1.4),
    "wg_ndl_c": sol((36, 88, 62), (54, 112, 72), 1.0), "wg_ndl_a": sol((52, 118, 76), (80, 148, 88), 1.0), "wg_ndl_l": sol((104, 166, 92), (146, 200, 108), 1.0),
    "wg_pearl": ("wg_marble", dict(c0=(190, 196, 222), c1=(226, 230, 246), vein=(170, 176, 220), much=0.35)),
    "wg_pearl_d": sol((186, 192, 222), (218, 222, 242), 0.9),
    "wg_silver": sol((118, 130, 166), (214, 224, 246), 1.1), "wg_silver_d": sol((136, 146, 178), (184, 194, 218), 1.1),
    "wg_night": ("wg_night", dict(c0=(30, 40, 104), c1=(70, 120, 196))), "wg_ink": sol((44, 50, 104), (66, 76, 140), 1.0),
    "wg_moon": sol((246, 238, 206), (255, 252, 236), 0.9), "wg_moon_d": sol((224, 208, 164), (244, 230, 192), 1.0), "wg_blush": sol((250, 176, 172), (255, 206, 196), 1.2),
    "wg_lotus": sol((236, 134, 196), (255, 202, 232), 2.0), "wg_lotus_l": sol((255, 206, 232), (255, 242, 250), 2.0),
    "wg_wheel": ("planks", dict(c0=(140, 98, 66), c1=(180, 132, 90), w=7.0, mode="h", gap=(90, 62, 44), grain=1.3)),
    "wg_wheel_d": ("planks", dict(c0=(104, 72, 52), c1=(142, 100, 70), w=7.0, mode="h", gap=(70, 48, 36), grain=1.3)),
    "wg_rim": sol((150, 106, 70), (188, 140, 96), 1.6), "wg_iron": sol((62, 66, 84), (106, 112, 132), 0.9),
    "wg_oak": ("planks", dict(c0=(156, 110, 72), c1=(196, 148, 102), w=7.0, mode="y", gap=(100, 70, 48), grain=1.2)),
    "wg_plaster": ("plaster", dict(c0=(236, 220, 190), c1=(255, 246, 224), dirt=0.0)),
    "wg_st_a": sol((158, 154, 170), (198, 192, 200), 0.8), "wg_st_b": sol((176, 164, 156), (216, 204, 192), 0.8), "wg_st_c": sol((136, 134, 154), (174, 172, 188), 0.8),
    "wg_mortar": sol((120, 112, 118), (146, 136, 138), 1.0), "wg_wet": sol((92, 108, 104), (126, 142, 128), 1.2),
    "wg_slate_a": sol((82, 100, 134), (116, 136, 168), 0.9), "wg_slate_b": sol((98, 116, 150), (132, 152, 182), 0.9), "wg_slate_c": sol((70, 88, 120), (100, 120, 152), 0.9),
    "wg_brick": ("brick", dict(c0=(176, 88, 66), c1=(208, 122, 90))),
    "wg_door": ("planks", dict(c0=(62, 124, 134), c1=(92, 158, 162), w=0.34, mode="v", gap=(36, 76, 86))), "wg_shut": ("planks", dict(c0=(62, 124, 134), c1=(92, 158, 162), w=0.3, mode="v", gap=(36, 76, 86))),
    "wg_sack": sol((206, 180, 134), (236, 216, 172), 1.4), "wg_flour": sol((244, 240, 230), (255, 254, 248), 1.0), "wg_grit": sol((196, 180, 158), (226, 212, 190), 1.6),
    "wg_yard": ("bits", dict(colors=((150, 136, 124), (172, 158, 144), (190, 176, 158)), piece=0.42, gap=0.4)),
})
for _k in ("wg_cliff_a", "wg_cliff_b", "wg_cliff_c", "wg_cliff_w"):
    D.B.FINISH[_k] = dict(ao_dist=1.4, ao_amt=0.75, edge_amt=0.12, top=0.0, edge_r=0.06)
for _k in ("wg_stream", "wg_foam"):
    D.B.FINISH[_k] = dict(ao_amt=0.0, edge_amt=0.0, top=0.0)
for _k in ("wg_marble", "wg_marble_l", "wg_marble_d", "wg_pearl", "wg_silver", "wg_gold", "wg_plum"):
    D.B.FINISH[_k] = dict(ao_dist=0.7, ao_amt=0.7, edge_amt=0.2, top=0.05, edge_r=0.04)
for _k in ("wg_night", "wg_tiles"):
    D.B.FINISH[_k] = dict(ao_dist=0.3, ao_amt=0.3, edge_amt=0.0, top=0.0)


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def carved(k, prof, sides, key, shape=lambda a: 0.0, at=(0, 0, 0), caps=False, rot=0.0):
    """Turned like a lathe, but [(r, z, how much of shape(angle) is added to r)]."""
    rings = []
    for p in prof:
        r, z, f = (tuple(p) + (0.0,))[:3]
        r = max(r, 0.002)
        rings.append([(at[0] + r * (1 + f * shape(a)) * math.cos(a), at[1] + r * (1 + f * shape(a)) * math.sin(a), at[2] + z) for a in [rot + TAU * i / sides for i in range(sides)]])
    return k.loft(rings, key, caps=caps)


def octo(a, z):
    """An octagon, flat side to the front, a from its middle to a side."""
    c = a / math.cos(math.pi / 8)
    return [(c * math.cos(TAU * (i + 0.5) / 8), c * math.sin(TAU * (i + 0.5) / 8), z) for i in range(8)]


def pour(k, key, pts, widths, thick, sides=8):
    """A ribbon of water along pts; across it is level."""
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        flat = Vector((pts[-1].x - pts[0].x, pts[-1].y - pts[0].y, 0)).normalized()
        side = Vector((-flat.y, flat.x, 0))
        out = side.cross(d).normalized()
        w, t = (widths[i] if isinstance(widths, (list, tuple)) else widths) / 2, (thick[i] if isinstance(thick, (list, tuple)) else thick) / 2
        rings.append([p + side * w * math.cos(TAU * q / sides) + out * t * math.sin(TAU * q / sides) for q in range(sides)])
    k.loft(rings, key)


def arc_fall(a, r0, z0, v, z1, n=6, g=24.0, back=0.3):
    """Water leaving a lip at angle a, distance r0, height z0, and falling to z1."""
    t1 = math.sqrt(2 * (z0 - z1) / g)
    out = [(r0 - back, z0 - 0.035), (r0 - back * 0.4, z0)]
    for i in range(n + 1):
        t = t1 * i / n
        out.append((r0 + v * t, z0 - g * t * t / 2))
    return [(r * math.cos(a), r * math.sin(a), z) for r, z in out]


def petal(k, at, a, length, width, rise, key, cup=0.35, tip=1.0, n=5):
    """A lotus petal: rooted at `at`, leaning out at angle a, `rise` degrees up from level, hollow like a spoon."""
    lay = D.soft_layer(k)
    out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    at = Vector(at)
    rows = []
    e = math.radians(rise)
    p = at.copy()
    for i in range(n + 1):
        u = i / n
        w = width / 2 * (math.sin(math.pi * min(u * 0.78 + 0.13, 1.0)) ** 0.8 if i < n else 0.06)
        ang = e + math.radians(26) * (u - 0.35) * tip
        d = out * math.cos(ang) + Vector((0, 0, 1)) * math.sin(ang)
        up = -out * math.sin(ang) + Vector((0, 0, 1)) * math.cos(ang)
        if i:
            p = p + d * length / n
        rows.append([p + side * w * s + up * (cup * w * s * s) for s in (-1, 0, 1)] + [up])
    for s in (1, -1):
        grid = [[k.bm.verts.new(q + r[3] * 0.008 * s) for q in r[:3]] for r in rows]
        for g, r in zip(grid, rows):
            for v in g:
                v[lay] = r[3] * s
        for g, h in zip(grid, grid[1:]):
            for j in range(2):
                f = (g[j], g[j + 1], h[j + 1], h[j])
                k.bm.faces.new(f if s > 0 else f[::-1]).material_index = k.mi(key)


def lotus(k, at, r, outer="wg_lotus", inner="wg_lotus_l", heart="lily_heart", turn=0.0, layers=((8, 12, 1.0), (8, 40, 0.86), (6, 64, 0.7))):
    x, y, z = at
    for q, (n, rise, f) in enumerate(layers):
        for i in range(n):
            petal(k, (x, y, z + 0.02 * q), turn + TAU * (i + 0.5 * (q % 2)) / n, r * f, r * 0.52 * f, rise, outer if q == 0 else inner, n=5 if r > 0.6 else 3)
    if heart:
        k.lathe([(0.0, 0.0), (r * 0.2, r * 0.04), (r * 0.24, r * 0.26), (r * 0.16, r * 0.34), (0.0, r * 0.36)], 10, heart, at=at, caps=False)


def pad(k, x, y, z, r, turn=0.0, n=20):
    """A lily pad with its notch, the rim turned up a little."""
    gap = 0.2
    rows = []
    angs = [turn + gap + (TAU - 2 * gap) * q / n for q in range(n + 1)]
    for f, dz in ((0.55, 0.012), (0.93, 0.02), (1.0, 0.06), (0.97, 0.03), (0.9, -0.012)):
        rows.append([k.bm.verts.new((x + r * f * (1 + 0.02 * math.sin(7 * a)) * math.cos(a), y + r * f * (1 + 0.02 * math.sin(7 * a)) * math.sin(a), z + dz)) for a in angs])
    c = k.bm.verts.new((x, y, z))
    top, rim, low = k.mi("pad"), k.mi("pad_rim"), k.mi("pad_rim")
    for i in range(n):
        k.bm.faces.new((c, rows[0][i], rows[0][i + 1])).material_index = top
        for q, m in ((0, top), (1, rim), (2, rim), (3, low)):
            k.bm.faces.new((rows[q][i], rows[q + 1][i], rows[q + 1][i + 1], rows[q][i + 1])).material_index = m
    for q in range(7):                                             # veins
        a = turn + gap + (TAU - 2 * gap) * (q + 0.5) / 7
        s = Vector((-math.sin(a), math.cos(a), 0)) * r * 0.025
        A, B = Vector((x, y, z + 0.018)), Vector((x + r * 0.84 * math.cos(a), y + r * 0.84 * math.sin(a), z + 0.034))
        k.bm.faces.new([k.bm.verts.new(p) for p in (A - s, B, A + s)]).material_index = k.mi("wg_fern_l")


def rock(k, rng, at, size, key, yaw=0.0, tilt=5.0, bevel=0.1, cuts=9, seg=1):
    """One weathered block: a box with its corners and edges broken off at random. `at` is its middle."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    for i in range(cuts):
        if i < 6:                                                  # a corner
            n = Vector((rng.choice((-1, 1)) * rng.uniform(0.5, 1), rng.choice((-1, 1)) * rng.uniform(0.5, 1), rng.choice((-1, 1)) * rng.uniform(0.35, 1)))
        else:                                                      # an edge
            n = Vector((rng.choice((-1, 1)), rng.choice((-1, 1)) * rng.uniform(0.4, 1), rng.uniform(-0.2, 0.2)))
        reach = abs(n.x) + abs(n.y) + abs(n.z)
        n_ = n.normalized()
        far = reach / n.length * rng.uniform(0.66, 0.84)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n_ * far, plane_no=n_, clear_outer=True)
        pts = [v.co.copy() for v in bm.verts]
        bm.clear()
        res = bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in pts])
        bmesh.ops.delete(bm, geom=[v for v in res["geom_interior"] if isinstance(v, bmesh.types.BMVert)], context="VERTS")
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(3), verts=bm.verts[:], edges=bm.edges[:])
    for v in bm.verts:                                             # a little wider at the foot
        f = 1.0 - 0.07 * v.co.z
        v.co = (v.co.x * f * size[0] / 2, v.co.y * f * size[1] / 2, v.co.z * size[2] / 2)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=min(size) * 0.06)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.1), offset_type="OFFSET", segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    r = lambda: math.radians(rng.uniform(-tilt, tilt))
    bm.transform(T(at) @ R(yaw + r(), 4, "Z") @ R(r(), 4, "X") @ R(r(), 4, "Y"))
    for v in bm.verts:
        v.co.z = max(v.co.z, 0.0)
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    base = len(k.bm.faces)
    k.bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    for f in faces_of(k, base):
        f.material_index = k.mi(key)


def fern(k, rng, at, size, n=7, face=None):
    """Arching fronds with leaflets. face: the angle they lean to, for one growing out of a wall."""
    at = Vector(at)
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.25, 0.25) if face is None else face + (i - (n - 1) / 2) * 0.42 + rng.uniform(-0.1, 0.1)
        L = size * rng.uniform(0.8, 1.15)
        out = Vector((math.cos(a), math.sin(a), 0))
        line = [at + out * L * f + Vector((0, 0, L * z)) for f, z in ((0.0, 0.0), (0.25, 0.36), (0.6, 0.5), (0.95, 0.3))]
        pts = curve(line, 7)
        k.tube(pts, [0.022, 0.02, 0.018, 0.016, 0.014, 0.01, 0.006], "wg_vine", 3, caps=False)
        side = Vector((-out.y, out.x, 0))
        for q in range(1, 7):
            w = size * 0.32 * math.sin(math.pi * (q + 0.8) / 8.6)
            d = (pts[q] - pts[q - 1]).normalized()
            up = side.cross(d).normalized()
            up = up if up.z > 0 else -up
            for s in (-1, 1):
                leaf(k, pts[q], up, side * s + d * 0.55, w, size * 0.17, "wg_fern" if (i + q) % 3 else "wg_fern_l", 0.05, 0.1)
        leaf(k, pts[-1], Vector((0, 0, 1)), out + Vector((0, 0, -0.5)), size * 0.12, size * 0.07, "wg_fern_l", 0.0, 0.1)


def hanging(k, rng, at, length, out, n=12, flower=None):
    """A vine down a rock face that looks along `out`."""
    at, out = Vector(at), Vector(out).normalized()
    side = Vector((-out.y, out.x, 0))
    pts = curve([at - out * 0.15 + Vector((0, 0, 0.1)), at + out * 0.1, at + out * 0.12 + side * 0.1 - Vector((0, 0, length * 0.5)), at + out * 0.06 - side * 0.05 - Vector((0, 0, length))], 8)
    k.tube(pts, 0.025, "wg_vine", 5)
    for i in range(n):
        p = pts[1 + i * 6 // n] .lerp(pts[2 + i * 6 // n], rng.random())
        s = 1 if i % 2 else -1
        leaf(k, p + out * 0.03, out, side * s * rng.uniform(0.5, 1) + Vector((0, 0, -0.8)), rng.uniform(0.26, 0.38), 0.24, rng.choice(("wg_fern", "wg_vine", "wg_fern_l")), 0.35)
        if flower and i % 4 == 1:
            bloom(k, p + out * 0.14 + side * s * 0.1, out + Vector((0, 0, 0.3)), 0.14, flower)


def star(k, M, r, key, thick=0.08, points=5, inner=0.46):
    """A puffy star, facing z of M."""
    rim = [(math.cos(math.pi / 2 + math.pi * i / points) * r * (1 if i % 2 == 0 else inner), math.sin(math.pi / 2 + math.pi * i / points) * r * (1 if i % 2 == 0 else inner)) for i in range(points * 2)]
    v = [k.bm.verts.new(M @ Vector((x, y, 0))) for x, y in rim]
    a, b = k.bm.verts.new(M @ Vector((0, 0, thick))), k.bm.verts.new(M @ Vector((0, 0, -thick)))
    for i in range(len(v)):
        q = (i + 1) % len(v)
        k.bm.faces.new((v[i], v[q], a)).material_index = k.mi(key)
        k.bm.faces.new((v[q], v[i], b)).material_index = k.mi(key)


# ---------------------------------------------------------------------------
# Tiered fountain, 10 x 10 x 10
# ---------------------------------------------------------------------------
# Every bowl: lobes, radius to the tip of a lobe, height of its lip, height of its water.
BOWLS = ((8, 2.62, 4.2, 4.08), (6, 1.74, 6.52, 6.42), (4, 1.02, 8.3, 8.21))
BASIN = 1.08                                                       # the water in the basin
SPEED = (1.7, 1.35, 1.0)                                           # how fast water leaves each bowl
LILIES = {"FountainLilyA": (-2.55, -2.35, 0.62), "FountainLilyB": (3.0, -1.55, 0.5), "FountainLilyC": (0.75, 3.25, 0.58)}


def lobes(n):
    return lambda a: abs(math.cos(n * a / 2)) ** 0.75 - 1


def deco_tiered_fountain(s, rng):
    k = s("Body")
    for i in range(16):                                            # paving round it
        a = TAU * i / 16
        slab(k, sector(4.2, 4.99, a + 0.012, a + TAU / 16 - 0.012, 2), 0.0, rng.uniform(0.13, 0.17), rng.choice(("wg_st_a", "wg_st_b", "wg_st_a", "wg_st_c")), 0.035)
    k.loft([octo(a, z) for a, z in ((4.42, 0.0), (4.42, 0.32), (4.34, 0.4), (4.24, 0.46), (4.2, 0.56), (4.2, 1.14), (4.26, 1.22), (4.4, 1.28), (4.46, 1.36), (4.46, 1.46), (4.38, 1.53), (3.94, 1.53), (3.86, 1.46), (3.86, 0.2))], "wg_marble", caps=False)
    k.lathe([(4.1, 0.24), (0.0, 0.24)], 32, "wg_tiles", caps=False)
    for i in range(8):
        a = TAU * i / 8 - math.pi / 2
        M = R(a + math.pi / 2, 4, "Z") @ T((0, -4.2, 0.86)) @ R(math.pi / 2, 4, "X")    # x along the side, y up, z out
        k.box((2.5, 0.5, 0.03), (0, 0, 0.01), "wg_plum", 0.0, M=M)
        for q in (-1, 1):
            k.box((2.62, 0.07, 0.07), (0, q * 0.26, 0.03), "wg_marble_l", 0.0, M=M)
            k.box((0.07, 0.5, 0.07), (q * 1.27, 0, 0.03), "wg_marble_l", 0.0, M=M)
            k.lathe([(0.17, 0.0), (0.13, 0.05), (0.0, 0.07)], 4, "wg_gold", M=M @ T((q * 0.78, 0, 0.02)), caps=False)
            k.tube([M @ Vector(p) for p in ((q * 0.34, -0.12, 0.04), (q * 0.46, 0.08, 0.05), (q * 0.56, -0.04, 0.045))], [0.035, 0.03, 0.012], "wg_gold", 4, caps=False)
        for j in range(5):                                         # a scallop shell
            t = math.radians(22 + 34 * j)
            k.tube([M @ Vector((0, -0.17, 0.03)), M @ Vector((0.17 * math.cos(t), -0.17 + 0.2 * math.sin(t), 0.075)), M @ Vector((0.27 * math.cos(t), -0.17 + 0.37 * math.sin(t), 0.03))], [0.02, 0.06, 0.066], "wg_marble_l", 4, caps=False)
        c = (4.62 * math.cos(a + math.pi / 8), 4.62 * math.sin(a + math.pi / 8))
        P = T((c[0], c[1], 0)) @ R(a + math.pi / 8, 4, "Z")
        k.box((0.6, 0.6, 0.36), (0, 0, 0.18), "wg_marble_d", 0.0, M=P)
        k.box((0.48, 0.48, 1.2), (0, 0, 0.9), "wg_marble", 0.05, 1, M=P)
        k.box((0.62, 0.62, 0.16), (0, 0, 1.54), "wg_marble_l", 0.05, 1, M=P)
        k.lathe([(0.24, 1.6), (0.1, 1.69), (0.19, 1.78), (0.26, 1.93), (0.16, 2.11), (0.0, 2.3)], 8, "wg_marble_l", at=(c[0], c[1], 0), caps=False)
    flute = lambda n: (lambda a: abs(math.sin(n * a / 2)) - 0.6)
    k.lathe([(1.3, 0.2), (1.3, 0.5), (1.22, 0.58), (1.0, 0.62), (0.98, 0.84), (0.9, 0.92), (0.7, 0.98)], 32, "wg_marble", caps=False)
    # stem, bowl, stem, bowl, stem, bowl
    carved(k, [(0.72, 0.96), (0.76, 1.1), (0.6, 1.24, 0.03), (0.52, 1.45, 0.1), (0.62, 1.9, 0.12), (0.74, 2.35, 0.12), (0.7, 2.7, 0.12), (0.5, 3.02, 0.08), (0.44, 3.14), (0.56, 3.2), (0.56, 3.32), (0.46, 3.38)], 40, "wg_marble", flute(8))
    k.lathe([(0.5, 1.2), (0.68, 1.22), (0.68, 1.3), (0.5, 1.32)], 28, "wg_gold", caps=False)
    k.lathe([(0.4, 3.08), (0.54, 3.1), (0.54, 3.17), (0.4, 3.19)], 24, "wg_gold", caps=False)
    stems = (((0.62, 4.02), (0.6, 4.3), (0.44, 4.4, 0.05), (0.38, 4.62, 0.1), (0.48, 5.0, 0.12), (0.5, 5.3, 0.12), (0.34, 5.62, 0.06), (0.32, 5.72), (0.42, 5.78), (0.4, 5.9)),
             ((0.42, 6.34), (0.4, 6.6), (0.3, 6.68, 0.05), (0.27, 6.86, 0.1), (0.34, 7.12, 0.12), (0.32, 7.36, 0.12), (0.23, 7.58, 0.05), (0.3, 7.64), (0.28, 7.74)))
    for prof in stems:
        carved(k, prof, 32, "wg_marble", flute(8))
    for q, (n, r, lip, water) in enumerate(BOWLS):
        d = (0.88, 0.7, 0.52)[q]
        f = 0.13
        z0 = lip - d
        prof = [(0.3 * r * 0.55, z0), (r * 0.36, z0 + d * 0.06, f * 0.3), (r * 0.62, z0 + d * 0.24, f * 0.8), (r * 0.83, z0 + d * 0.5, f), (r * 0.94, z0 + d * 0.76, f), (r * 0.985, z0 + d * 0.86, f),
                (r, lip - 0.03, f), (r * 0.985, lip + 0.02, f), (r * 0.93, lip + 0.02, f), (r * 0.89, lip - 0.06, f), (0.2 * r, lip - d * 0.4, f)]
        carved(k, prof, n * 8, "wg_marble_l" if q != 1 else "wg_marble", lobes(n))
        for i in range(n):                                         # beads in the creases, a leaf under every lobe
            a = TAU * (i + 0.5) / n
            rr = r * 0.985 * (1 - f)
            ball(k, (rr * math.cos(a), rr * math.sin(a), lip - 0.1), 0.09 - 0.012 * q, "wg_gold", 6, 3)
    z = BOWLS[2][2]
    k.lathe([(0.3, z - 0.18), (0.28, z + 0.12), (0.16, z + 0.2), (0.15, z + 0.3), (0.3, z + 0.36), (0.3, z + 0.42), (0.2, z + 0.47)], 24, "wg_marble", caps=False)
    ball(k, (0, 0, z + 0.86), 0.27, "wg_gold_d", 10, 5, 1.62)
    for row in range(8):                                           # the pinecone
        t = math.radians(-66 + 19.5 * row)
        n = (6, 9, 10, 10, 9, 8, 6, 4)[row]
        for i in range(n):
            a = TAU * (i + 0.5 * (row % 2)) / n
            p = Vector((0.27 * math.cos(t) * math.cos(a), 0.27 * math.cos(t) * math.sin(a), z + 0.86 + 0.44 * math.sin(t)))
            nn = Vector((math.cos(t) * math.cos(a), math.cos(t) * math.sin(a), 0.6 * math.sin(t))).normalized()
            leaf(k, p, nn, Vector((0, 0, 1)), 0.2, 0.19, "wg_gold", 0.42, 0.3)
    for i in range(10):                                            # coins people threw in
        a, r = rng.uniform(0, TAU), rng.uniform(1.7, 3.5)
        k.lathe([(0.1, 0.0), (0.1, 0.025), (0.0, 0.03)], 8, "wg_gold", at=(r * math.cos(a), r * math.sin(a), 0.25), caps=False)

    w = s("WaterFountain")
    w.lathe([(3.92, BASIN), (0.0, BASIN)], 8, "WaterFountain", caps=False, rot=math.pi / 8)
    w.bm.faces.ensure_lookup_table()
    for (n, r, lip, water) in BOWLS:
        carved(w, [(r * 0.9, water, 0.13), (0.1, water)], n * 8, "WaterFountain", lobes(n))
    f = s("WaterFountainFall")
    below = (BASIN, BOWLS[0][3], BOWLS[1][3])
    for q, (n, r, lip, water) in enumerate(BOWLS):
        for i in range(n):
            pts = arc_fall(TAU * i / n, r, lip + 0.035, SPEED[q], below[q] - 0.02)
            m = len(pts)
            w0 = (0.66, 0.5, 0.36)[q]
            pour(f, "WaterFountainFall", pts, [w0 * (1.25 - 0.6 * (j / (m - 1)) ** 0.7) for j in range(m)], [0.05] * 2 + [0.09 + 0.05 * j / m for j in range(m - 2)], 5)
    for i, (name, (x, y, r)) in enumerate(LILIES.items()):
        p = s(name)
        pad(p, x, y, BASIN + 0.02, r, 1.2 + 2.1 * i, 18)
        pad(p, x + r * 1.25 * math.cos(2.0 + i), y + r * 1.25 * math.sin(2.0 + i), BASIN + 0.02, r * 0.55, 3.0 * i, 12)
        if i != 1:
            lotus(p, (x + 0.05, y, BASIN + 0.05), 0.36, "lily", "wg_lotus_l", layers=((7, 16, 1.0), (5, 52, 0.75)))


# ---------------------------------------------------------------------------
# Rock waterfall, 14 wide, 12 deep, 14 high
# ---------------------------------------------------------------------------
# The two falls: top (hidden behind the stone above), foot, half width. Their streaks slide down by FALLS_STEP and jump back.
FALL_A, FALL_B = ((1.75, 11.3), (1.35, 7.62), 0.95), ((0.25, 7.2), (-0.35, 0.7), 1.3)   # (y, z)
FALLS_STEP = (1.5, 1.3)
POND = (0.0, -1.25)
POND_Z = 0.72


def streaks(k, rng, top, foot, half, step, ends, key="wg_stream"):
    """Strands of falling water that repeat every `step`, from `step` above the lip to the foot."""
    (y0, z0), (y1, z1) = top, foot
    L = math.hypot(y1 - y0, z1 - z0)
    d = Vector((0, y1 - y0, z1 - z0)) / L
    out = Vector((0, d.z, -d.y))                                   # to the front
    out = out if out.y < 0 else -out
    n = round(half * 2 / 0.15)
    for i in range(n):
        x = -half + 2 * half * (i + 0.5 + 0.3 * math.sin(5 * i)) / n
        phase = (i * 0.618) % 1.0
        length = step * (0.42 + 0.45 * ((i * 0.38) % 1.0))
        fat = (0.034, 0.062, 0.026, 0.045)[i % 4]
        for q in range(-2, 12):
            a = (q + phase) * step
            a, b = max(a, -step), min(a + length, L + ends)
            if b - a < 0.15:
                continue
            bulge = 0.15 + 0.03 * math.cos(2.2 * x) + 0.02 * (i % 3)
            line = [Vector((x + 0.02 * math.sin(2 * j + i), y0, z0)) + d * (a + (b - a) * j / 3) + out * bulge for j in range(4)]
            wid = [0.004, fat, fat * 0.8, 0.004] if i % 2 else [0.004, fat * 0.7, fat, 0.006]
            rings = [[p + Vector((1, 0, 0)) * w * math.cos(TAU * c / 4) + out * w * 0.6 * math.sin(TAU * c / 4) for c in range(4)] for p, w in zip(line, wid)]
            k.loft(rings, key, caps=False)


def fall_sheet(k, key, top, foot, half, rows=7, cols=10):
    """The see-through sheet behind the strands."""
    (y0, z0), (y1, z1) = top, foot
    f, b = [], []
    for r in range(rows + 1):
        u = r / rows
        wide = half * (0.94 + 0.14 * u * u)
        front, back = [], []
        for c in range(cols + 1):
            t = -1 + 2 * c / cols
            y = y0 + (y1 - y0) * u - 0.13 * (1 - t * t * 0.8) - 0.03 * math.sin(9 * t)
            front.append((wide * t, y, z0 + (z1 - z0) * u))
            back.append((wide * t, y0 + (y1 - y0) * u + 0.06, z0 + (z1 - z0) * u))
        f.append(front + back[::-1])
    k.loft(f, key)


def deco_waterfall(s, rng):
    k = s("Body")
    px, py = POND
    k.lathe([(4.7, 0.0), (4.7, 0.1), (0.0, 0.1)], 40, "sandbed", at=(px, py, 0), caps=False)
    for i in range(30):
        a, r = rng.uniform(math.pi, TAU), rng.uniform(1.6, 3.9)
        pebble(k, rng, px + r * math.cos(a), py + r * math.sin(a), 0.08, rng.uniform(0.12, 0.28), rng.choice(("peb_a", "peb_b", "cob_c", "wet_a")))
    # the rim: marble with a line of gold, open to the cliff at the back
    n = 48
    a0, a1 = math.radians(162), math.radians(378)
    rim = lambda r, z: [(px + r * math.cos(a0 + (a1 - a0) * i / n), py + r * math.sin(a0 + (a1 - a0) * i / n), z) for i in range(n + 1)]
    def ring(kit, prof, key):
        rows = [[(r, z) for r, z in prof]]
        kit.loft([[(px + r * math.cos(a), py + r * math.sin(a), z) for r, z in prof] for a in [a0 + (a1 - a0) * i / n for i in range(n + 1)]], key)
    ring(k, [(4.0, 0.0), (4.0, 0.8), (4.06, 0.88), (4.62, 0.88), (4.7, 0.82), (4.7, 0.72), (4.62, 0.64), (4.55, 0.58), (4.55, 0.26), (4.68, 0.2), (4.72, 0.0)], "wg_marble")
    ring(k, [(4.28, 0.84), (4.28, 0.905), (4.31, 0.92), (4.39, 0.92), (4.42, 0.905), (4.42, 0.84)], "wg_gold")
    ring(k, [(4.5, 0.4), (4.58, 0.41), (4.58, 0.47), (4.5, 0.48)], "wg_gold")
    for i in range(9):                                             # little piers with shells of gold
        a = math.radians(178 + 184 * i / 8)
        M = T((px, py, 0)) @ R(a, 4, "Z")
        k.box((0.86, 0.5, 0.98), (4.36, 0, 0.49), "wg_marble_l", 0.05, 2, M=M)
        k.box((0.7, 0.36, 0.06), (4.36, 0, 1.0), "wg_gold", 0.02, M=M)
    # the cliff. Rows of blocks, the falls' cleft left free in the middle (x, y, z, width, depth, height)
    A, B, C, W = "wg_cliff_a", "wg_cliff_b", "wg_cliff_c", "wg_cliff_w"
    k.box((8.4, 1.6, 7.4), (0, 4.0, 3.75), W, 0.3)                 # the heart of it, behind the blocks
    k.box((4.6, 1.6, 4.4), (0, 3.9, 9.3), W, 0.3)
    blocks = [
        (-5.2, 3.6, 1.9, 3.5, 4.5, 3.9, A), (5.2, 3.7, 1.75, 3.5, 4.3, 3.6, B), (-3.1, 2.4, 2.4, 3.1, 3.4, 4.9, B), (3.15, 2.5, 2.5, 3.1, 3.4, 5.1, A),
        (-5.7, 0.9, 0.8, 2.3, 2.5, 1.7, C), (5.75, 0.9, 0.75, 2.3, 2.7, 1.6, A), (-3.8, 0.45, 1.1, 2.2, 1.9, 2.3, A), (4.0, 0.5, 1.0, 2.2, 1.9, 2.1, C),
        (-2.25, 1.0, 2.9, 1.7, 2.2, 3.0, C), (2.3, 1.0, 2.7, 1.8, 2.2, 2.7, B),
        (-4.7, 3.9, 4.9, 3.6, 3.7, 3.2, C), (4.6, 4.0, 4.9, 3.5, 3.6, 3.4, A), (-2.55, 2.2, 5.6, 2.5, 3.0, 3.5, A), (2.6, 2.3, 5.7, 2.6, 3.0, 3.3, C),
        (-1.95, 0.75, 6.3, 1.4, 1.9, 3.0, B), (2.0, 0.75, 6.2, 1.5, 1.9, 3.1, A),
        (-3.6, 3.8, 7.6, 3.2, 3.7, 3.0, B), (3.7, 4.0, 7.7, 3.1, 3.5, 3.2, C), (-2.1, 2.6, 8.7, 2.1, 2.9, 3.0, C), (2.15, 2.6, 8.8, 2.2, 2.8, 3.1, B),
        (-2.8, 3.9, 10.2, 2.9, 3.4, 3.0, A), (2.9, 4.0, 10.2, 2.8, 3.2, 2.8, A), (-1.75, 2.5, 10.9, 1.7, 2.5, 2.7, B), (1.8, 2.5, 10.9, 1.8, 2.5, 2.5, C),
        (0.2, 4.2, 11.6, 3.8, 3.0, 2.9, B), (-1.9, 4.0, 12.2, 2.2, 2.6, 1.7, C),
        (-1.7, 5.0, 2.2, 3.9, 1.9, 4.5, C), (2.2, 5.0, 2.4, 4.2, 1.9, 4.9, A), (0.3, 5.0, 5.8, 4.2, 1.8, 3.4, B), (-0.7, 4.8, 9.0, 3.4, 2.0, 3.6, A), (1.5, 4.9, 8.4, 2.4, 1.8, 3.0, C),    # the back
    ]
    for x, y, z, w, d, h, key in blocks:
        rock(k, rng, (x, y, z), (w, d, h), key, rng.uniform(-0.2, 0.2), 4, 0.11)
    rock(k, rng, (0.1, 1.95, 12.2), (3.7, 2.4, 1.9), A, 0.05, 2, 0.11, 8)          # the stone the spring comes out from under
    rock(k, rng, (0.05, 0.42, 8.1), (3.9, 1.6, 1.6), C, -0.04, 2, 0.11, 8)          # the bridge before the second fall
    k.box((2.6, 0.5, 5.2), (0, 2.35, 9.4), W, 0.08)                # wet stone behind the falls
    k.box((3.0, 0.6, 7.0), (0, 1.0, 3.5), W, 0.08)
    for x, y, r in ((-2.5, -0.6, 0.62), (2.65, -0.5, 0.72), (-1.85, -1.25, 0.36), (2.0, -1.2, 0.3), (-3.25, -1.0, 0.4), (3.4, -1.2, 0.34)):   # stones in the pool
        rock(k, rng, (x, y, r * 0.75), (r * 1.9, r * 1.6, r * 1.7), rng.choice((A, C)), rng.uniform(0, 3), 6, 0.07, 7)
    # green on it
    g = s("Canopy")
    for at, size, face in (((-4.1, -0.25, 2.15), 1.15, None), ((4.2, -0.15, 1.95), 1.05, None), ((-2.6, 0.85, 4.3), 0.95, -2.0), ((2.75, 0.9, 4.0), 0.9, -1.1), ((-1.5, -0.1, 7.75), 0.8, -1.9),
                           ((3.3, 1.7, 7.2), 0.95, -1.0), ((-3.5, 2.2, 7.1), 1.0, -2.1), ((2.2, 1.35, 9.8), 0.8, -1.2), ((-5.9, 0.0, 1.55), 0.95, None), ((5.9, -0.1, 1.45), 0.9, None)):
        fern(g, rng, at, size, 7 if face is None else 5, face)
    for at, L, out, fl in (((-2.3, 1.0, 9.6), 1.9, (-0.3, -1, 0), None), ((2.6, 1.15, 9.6), 1.5, (0.3, -1, 0), "lily"), ((-1.2, 0.72, 11.6), 1.3, (0, -1, 0), None), ((1.45, 0.75, 11.7), 1.6, (0, -1, 0), None),
                           ((-1.35, -0.45, 7.7), 1.7, (0, -1, 0), "daisy"), ((1.5, -0.45, 7.6), 1.4, (0, -1, 0), None), ((-4.4, 2.35, 6.1), 1.9, (-0.2, -1, 0), "lily"), ((4.5, 2.5, 6.0), 1.6, (0.2, -1, 0), None),
                           ((-3.1, 0.75, 4.2), 1.4, (0, -1, 0), None), ((3.5, 0.95, 4.4), 1.5, (0.2, -1, 0), "daisy")):
        hanging(g, rng, at, L, out, 13, fl)
    tops = [(-5.4, 2.9, 3.8), (5.5, 2.9, 3.35), (-3.2, 1.5, 4.6), (4.6, 3.2, 6.3), (-4.9, 3.2, 6.4), (3.9, 3.2, 9.05), (-3.8, 3.0, 8.9), (3.1, 3.4, 11.5), (0.9, 1.5, 13.05), (-5.5, 0.5, 1.7), (5.6, 0.4, 1.6), (1.4, 0.2, 8.85), (-0.9, 0.2, 8.85)]
    for i, (x, y, z) in enumerate(tops):                           # flowers and grass on the ledges
        blades(g, rng, x + 0.3, y, z - 0.08, "turf_l", 6, 0.42, z + 0.6)
        blades(g, rng, x - 0.35, y + 0.15, z - 0.08, "moss", 6, 0.36, z + 0.6)
        for _ in range(4):
            fx, fy, h = x + rng.uniform(-0.5, 0.5), y + rng.uniform(-0.3, 0.3), rng.uniform(0.3, 0.55)
            g.tube([(fx, fy, z - 0.12), (fx + 0.03, fy, z + h)], 0.022, "stem", 4, caps=False)
            bloom(g, (fx + 0.03, fy, z + h), (rng.uniform(-0.3, 0.3), -0.55, 1), rng.uniform(0.15, 0.21), ("daisy", "rose_p", "violet", "tulip_y", "sky_f")[(i + _) % 5], "lily_heart", 6)
    # a crooked little pine leaning out over the falls
    trunk = curve([(-2.1, 4.0, 12.5), (-2.5, 3.7, 13.0), (-1.9, 3.1, 13.25), (-1.0, 2.6, 13.1), (-0.3, 2.1, 13.3)], 14)
    k.tube(trunk, [0.24 - 0.012 * i for i in range(14)], "trunk", 10)
    for at, r in (((-2.75, 3.7, 13.4), 0.68), ((-1.6, 3.0, 13.52), 0.6), ((-0.3, 2.05, 13.42), 0.66)):
        start = len(g.bm.faces)
        ball(g, at, r, "wg_ndl_c", 12, 6, 0.42)
        coat(g, rng, start, ("wg_ndl_a", "wg_ndl_a", "wg_ndl_l"), 0.2, 0.34, 0.13, lift=0.55, lit="wg_ndl_l", soft=(at[0], at[1], at[2] - 0.3), keep=lambda p, n: n.z > -0.3)
    for v in list(g.bm.verts) + list(k.bm.verts):
        v.co.x, v.co.y, v.co.z = min(max(v.co.x, -6.99), 6.99), min(max(v.co.y, -5.99), 5.99), min(max(v.co.z, 0), 13.99)

    w = s("WaterFalls")
    w.lathe([(4.05, POND_Z), (0.0, POND_Z)], 44, "WaterFalls", at=(px, py, 0), caps=False)
    pl = [(-1.35, 0.9), (1.35, 0.9), (1.35, 2.0), (-1.35, 2.0)]
    sheet(w, pl, 7.72, "WaterFalls")
    f = s("WaterFallsSheet")
    fall_sheet(f, "WaterFallsSheet", *FALL_A)
    fall_sheet(f, "WaterFallsSheet", *FALL_B)
    streaks(s("FallsStreamA"), rng, *FALL_A, FALLS_STEP[0], 0.1)
    streaks(s("FallsStreamB"), rng, *FALL_B, FALLS_STEP[1], 0.35)
    foam = s("FallsFoam")
    for i in range(17):
        a = math.pi + math.pi * (i + 0.5) / 17
        x, y = 1.55 * math.cos(a), -0.42 + 0.62 * math.sin(a) * (1 + 0.15 * math.sin(5 * i))
        r = 0.17 + 0.09 * abs(math.sin(2.4 * i))
        ball(foam, (x, y, POND_Z), r, "wg_foam", 9, 4, 0.5)
        if i % 2:
            ball(foam, (x * 0.6, -0.42 + (y + 0.42) * 0.62, POND_Z + 0.04), r * 1.1, "wg_foam", 9, 4, 0.6)
    for i, (name, (x, y, r)) in enumerate(FALLS_LILIES.items()):
        p = s(name)
        pad(p, x, y, POND_Z + 0.02, r, 2.0 + i)
        pad(p, x + 0.8, y + 0.32, POND_Z + 0.02, r * 0.6, 4.0 + i, 18)
        lotus(p, (x - 0.05, y, POND_Z + 0.05), 0.42, "lily", "wg_lotus_l", layers=((7, 14, 1.0), (6, 46, 0.8)))


FALLS_LILIES = {"FallsLilyA": (-2.0, -3.5, 0.62), "FallsLilyB": (1.7, -3.9, 0.56)}


# ---------------------------------------------------------------------------
# Moonlit spring, 12 x 12 x 8
# ---------------------------------------------------------------------------
MOON = (0, 0, 5.75)
MOON_WATER = 1.26
PETALS = 8
MOTES = {"MoonwellMotesA": (3.1, 3.1, 4), "MoonwellMotesB": (3.9, 4.4, 5), "MoonwellMotesC": (2.5, 6.6, 3)}      # radius, height, how many
MOON_PADS = {"MoonwellPadA": (-2.35, -1.75, 0.72), "MoonwellPadB": (2.6, -1.3, 0.62), "MoonwellPadC": (0.5, 2.75, 0.75)}
STARS = {"MoonwellStarsA": (3.3, 2.5, 9), "MoonwellStarsB": (2.7, 4.2, 7), "MoonwellStarsC": (2.15, 7.0, 6)}


def crystal(k, base, d, r, h, key, sides=6, turn=0.0):
    d = Vector(d).normalized()
    M = T(base) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    k.lathe([(r * 0.8, 0.0), (r, h * 0.12), (r * 0.94, h * 0.74), (r * 0.42, h * 0.93), (0.0, h)], sides, key, rot=turn, M=M, caps=False)


def deco_moonwell(s, rng):
    k = s("Body")
    k.lathe([(5.95, 0.0), (5.95, 0.18), (5.78, 0.34), (5.4, 0.34), (5.4, 0.56), (5.24, 0.7), (4.0, 0.7)], 72, "wg_pearl", caps=False)
    k.lathe([(5.75, 0.32), (5.66, 0.4), (5.57, 0.32)], 72, "wg_silver", caps=False)
    k.lathe([(4.86, 0.66), (4.86, 0.8), (4.76, 0.86), (4.7, 0.92), (4.7, 1.3), (4.76, 1.36)], 72, "wg_pearl", caps=False)
    k.lathe([(4.7, 1.32), (4.94, 1.39), (4.94, 1.5), (4.8, 1.6), (4.3, 1.6), (4.16, 1.5), (4.16, 0.6)], 72, "wg_silver", caps=False)
    k.lathe([(4.2, 0.64), (0.0, 0.64)], 48, "wg_night", caps=False)
    g = s("MoonwellShine")                                         # what always glows: runes, gems, stars on the floor
    for i in range(16):                                            # the moon through a month, round the outside
        a = TAU * i / 16 - math.pi / 2
        M = R(a + math.pi / 2, 4, "Z") @ T((0, -4.68, 1.12)) @ R(math.pi / 2, 4, "X")
        k.lathe([(0.0, 0.05), (0.15, 0.05), (0.165, 0.09), (0.2, 0.09), (0.215, 0.05), (0.215, -0.04)], 20, "wg_silver", M=M, caps=False)
        k.lathe([(0.15, 0.055), (0.0, 0.055)], 20, "wg_ink", M=M, caps=False)
        phase = (i / 16 + 0.5) % 1.0                               # 0 new, 0.5 full, the full one at the front
        c = math.cos(TAU * phase)
        side = 1 if phase < 0.5 else -1
        if abs(phase) > 0.01:
            pts = [(side * 0.135 * math.sin(t), 0.135 * math.cos(t)) for t in [math.pi * q / 10 for q in range(11)]]
            back = [(side * 0.135 * c * math.sin(t), 0.135 * math.cos(t)) for t in [math.pi * q / 10 for q in range(9, 0, -1)]]
            poly = [M @ Vector((x, y, 0.075)) for x, y in pts + back]
            k.bm.faces.new([k.bm.verts.new(p) for p in poly]).material_index = k.mi("wg_moon")
        if i % 2 == 0:
            b = a + TAU / 32
            ball(g, (4.56 * math.cos(b), 4.56 * math.sin(b), 1.6), 0.11, "MoonwellShine", 10, 6, 0.8)
            k.lathe([(0.19, 0.0), (0.17, 0.05), (0.11, 0.07), (0.08, 0.02)], 14, "wg_silver", at=(4.56 * math.cos(b), 4.56 * math.sin(b), 1.59), caps=False)
            star(g, T((5.56 * math.cos(b), 5.56 * math.sin(b), 0.35)) @ R(b - math.pi / 2, 4, "Z"), 0.15, "MoonwellShine", 0.03, 4, 0.34)
    for arm in range(3):                                           # a galaxy on the floor of the pool
        pts = []
        for q in range(16):
            u = q / 15
            a, r = TAU * arm / 3 + 3.6 * u, 0.5 + 3.3 * u
            pts.append((r * math.cos(a), r * math.sin(a), 0.68))
        g.loft([[Vector(p) + Vector((-p[1], p[0], 0)).normalized().cross(Vector((0, 0, 1))) * w * f for f in (-1, 1)] for p, w in zip(pts, [0.02 + 0.13 * math.sin(math.pi * q / 15) for q in range(16)])], "MoonwellShine", caps=False, closed=False)
        for q in range(7):
            u = (q + 1) / 8
            a, r = TAU * arm / 3 + 3.6 * u + 0.34, 0.7 + 3.1 * u
            star(g, T((r * math.cos(a), r * math.sin(a), 0.7)) @ R(rng.uniform(0, 3), 4, "Z"), rng.uniform(0.08, 0.16), "MoonwellShine", 0.02, 4, 0.34)
    # crystals, moonflowers and grass on the step
    for q in range(4):
        a = math.pi / 4 + q * math.pi / 2
        c = Vector((5.12 * math.cos(a), 5.12 * math.sin(a), 0.62))
        gem, core = s("GemMoonA" if q % 2 else "GemMoonB"), s("MoonwellCoreA" if q % 2 else "MoonwellCoreB")
        out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        for off, lean, r, h in ((0.0, 0.05, 0.27, 2.0), (0.36, 0.3, 0.2, 1.35), (-0.36, -0.34, 0.21, 1.5), (0.62, 0.62, 0.13, 0.8), (-0.6, -0.7, 0.13, 0.75), (0.1, 0.0, 0.15, 0.85)):
            b = c + side * off + out * (0.22 if h < 0.9 else 0.0)
            d = Vector((0, 0, 1)) + side * lean + out * (0.12 if h > 0.9 else 0.45)
            crystal(gem, b, d, r, h, gem.name, turn=off * 3)
            if h > 1:
                crystal(core, b, d, r * 0.36, h * 0.8, core.name)
        for i in range(7):
            p = c + side * rng.uniform(-0.85, 0.85) + out * rng.uniform(-0.1, 0.25)
            pebble(k, rng, p.x, p.y, 0.68, rng.uniform(0.1, 0.17), "wg_pearl_d")
    fl = s("MoonwellBlooms")
    for i in range(20):
        a = TAU * (i + 0.5) / 20
        if abs((a - math.pi / 4) % (math.pi / 2)) < 0.24 or abs((a - math.pi / 4) % (math.pi / 2) - math.pi / 2) < 0.24:
            continue
        r = 5.1 + rng.uniform(-0.1, 0.14)
        x, y, h = r * math.cos(a), r * math.sin(a), rng.uniform(0.38, 0.8)
        blades(k, rng, x + 0.1, y, 0.68, "wg_fern", 7, 0.42, 1.3)
        blades(k, rng, x - 0.15, y + 0.12, 0.68, "wg_fern_l", 6, 0.32, 1.3)
        top = Vector((x + math.cos(a) * 0.1, y + math.sin(a) * 0.1, 0.7 + h))
        k.tube(curve([(x, y, 0.66), (x, y, 0.7 + h * 0.6), top], 4), 0.025, "stem", 5, caps=False)
        for q in range(3):
            t = a + q * 2.1
            leaf(k, Vector((x, y, 0.72 + 0.12 * q)), Vector((0, 0, 1)), Vector((math.cos(t), math.sin(t), 0)), 0.34, 0.13, "wg_fern_l", 0.6)
        bloom(fl, top, Vector((math.cos(a), math.sin(a), 1.4)), rng.uniform(0.2, 0.27), "MoonwellBlooms", None, 6, 0.45, a)

    w = s("WaterMoonwell")
    w.lathe([(4.2, MOON_WATER), (0.0, MOON_WATER)], 56, "WaterMoonwell", caps=False)
    # the great lotus in the middle opens to the moon
    b = s("MoonwellLotus")
    pad(b, 0, 0, MOON_WATER + 0.02, 1.55, 1.1, 40)
    for i in range(PETALS):
        a = TAU * i / PETALS
        petal(b, (0.16 * math.cos(a + 0.4), 0.16 * math.sin(a + 0.4), MOON_WATER + 0.1), a + math.pi / PETALS, 0.86, 0.5, 58, "wg_lotus_l", 0.4, 1.0, 6)
        p = s("MoonwellPetal%d" % i)
        petal(p, (0.24 * math.cos(a), 0.24 * math.sin(a), MOON_WATER + 0.06), a, 1.25, 0.72, 34, "wg_lotus", 0.4, 1.2, 7)
    b.lathe([(0.0, 0.0), (0.2, 0.02), (0.26, 0.2), (0.1, 0.3)], 16, "wg_gold", at=(0, 0, MOON_WATER + 0.06), caps=False)
    h = s("MoonwellHeart")
    ball(h, (0, 0, MOON_WATER + 0.46), 0.2, "MoonwellHeart", 16, 10)
    for i, (name, (x, y, r)) in enumerate(MOON_PADS.items()):
        p = s(name)
        pad(p, x, y, MOON_WATER + 0.02, r, 2.0 + i * 1.7)
        pad(p, x + 0.72 * r * 1.6, y + 0.5 * r, MOON_WATER + 0.02, r * 0.55, 0.6 + i, 18)
        lotus(p, (x, y, MOON_WATER + 0.05), 0.46, "wg_lotus", "wg_lotus_l")
    # the crescent, asleep. Its hollow side is the face, in profile, so it has one from both sides
    m = s("MoonwellMoon")
    cx, cy, cz = MOON
    pts, rad = [], []
    N_ = 34
    for i in range(N_ + 1):
        t = -1 + 2 * i / N_
        a = math.pi + math.radians(136) * t
        fat = 0.5 * max(1 - abs(t) ** 2.2, 0.0) ** 0.8 + 0.012
        rr = 1.62 - fat
        pts.append((cx + 0.25 + rr * math.cos(a), cz + rr * math.sin(a), a))
        rad.append(fat)
    rings = [[(x + math.cos(a) * f * math.cos(TAU * j / 18), cy + 0.62 * f * math.sin(TAU * j / 18), z + math.sin(a) * f * math.cos(TAU * j / 18)) for j in range(18)] for (x, z, a), f in zip(pts, rad)]
    m.loft(rings, "wg_moon")
    X = lambda x, z: (cx + x, cz + z)
    nose = curve([(cx - 0.52, cy, cz + 0.36), (cx - 0.32, cy, cz + 0.2), (cx - 0.14, cy, cz + 0.02), (cx - 0.36, cy, cz - 0.06), (cx - 0.6, cy, cz - 0.02)], 9)
    m.tube(nose, [0.05, 0.1, 0.13, 0.15, 0.16, 0.15, 0.15, 0.12, 0.05], "wg_moon", 12)
    for z, r in ((-0.27, 0.085), (-0.41, 0.075)):                  # lips
        ball(m, (cx - 0.47, cy, cz + z), r * 1.5, "wg_blush", 10, 6, 0.55)
    for q in (-1, 1):
        y = lambda d: cy + q * d
        m.tube(curve([(cx - 0.86, y(0.31), cz + 0.3), (cx - 0.74, y(0.325), cz + 0.2), (cx - 0.6, y(0.295), cz + 0.24)], 6), [0.018, 0.03, 0.034, 0.034, 0.03, 0.018], "wg_ink", 6)
        for j in range(3):                                         # lashes
            x0 = cx - 0.82 + 0.09 * j
            m.tube([(x0, y(0.32), cz + 0.23 - 0.02 * (j == 1)), (x0 - 0.02 + 0.02 * j, y(0.345), cz + 0.12)], [0.016, 0.006], "wg_ink", 5)
        m.tube(curve([(cx - 0.9, y(0.28), cz + 0.52), (cx - 0.74, y(0.27), cz + 0.58), (cx - 0.6, y(0.24), cz + 0.5)], 6), [0.012, 0.03, 0.036, 0.036, 0.03, 0.012], "wg_moon_d", 6)
        ball(m, (cx - 0.76, y(0.245), cz - 0.12), 0.13, "wg_blush", 12, 7, 0.9)
        for x, z, r in ((-1.02, -0.62, 0.11), (-0.72, -0.98, 0.075), (-1.0, 0.82, 0.09), (-1.16, 0.02, 0.08), (-0.62, 1.12, 0.06)):   # craters
            m.lathe([(r, 0.0), (r * 0.8, 0.035), (r * 0.6, 0.01), (0.0, 0.0)], 12, "wg_moon_d", caps=False, M=T((cx + x, y(0.27 - 0.06 * (abs(z) > 0.9)), cz + z)) @ R(-q * math.pi / 2, 4, "X"))
    tip = Vector((cx + 0.25 + 1.6 * math.cos(math.pi + math.radians(136)), cy, cz + 1.6 * math.sin(math.pi - math.radians(136))))
    m.tube([tip, tip - Vector((0, 0, 0.62))], 0.014, "wg_silver", 6)
    star(s("MoonwellStarlet"), T((tip.x, tip.y, tip.z - 0.86)) @ R(math.pi / 2, 4, "X"), 0.26, "MoonwellStarlet", 0.1)
    for i, (name, (r, z, n)) in enumerate(MOTES.items()):
        p = s(name)
        for q in range(n):
            a = TAU * q / n + i
            zz = z + 0.45 * math.sin(2.7 * q + i)
            ball(p, (r * math.cos(a), r * math.sin(a), zz), (0.1, 0.13, 0.085)[q % 3], name, 10, 7)
            star(p, T((r * math.cos(a + 0.35), r * math.sin(a + 0.35), zz + 0.3)) @ R(a + math.pi / 2, 4, "Z") @ R(math.pi / 2, 4, "X"), 0.12, name, 0.04, 4, 0.36)
    for i, (name, (r, z, n)) in enumerate(STARS.items()):          # they light up when the moon rises
        p = s(name)
        for q in range(n):
            a = TAU * q / n + 0.5 * i
            star(p, T((r * math.cos(a), r * math.sin(a), z + 0.18 * math.sin(3 * q))) @ R(a + math.pi / 2, 4, "Z") @ R(math.pi / 2, 4, "X") @ R(0.3 * math.sin(5 * q), 4, "Z"), 0.27 + 0.07 * (q % 2), name, 0.09)


# ---------------------------------------------------------------------------
# Mill water wheel, 10 wide, 16 deep, 16 high
# ---------------------------------------------------------------------------
WHEEL = (1.85, 0.0, 5.9)
WR = 5.0
RACE_Z = 1.35
GEAR = dict(MillCog=(18, (4.82, 0.0, 5.9)), MillPinion=(9, (4.82, -1.62, 4.9635)))
MODULE = 2 * math.hypot(1.62, 5.9 - 4.9635) / 27


def deg_x(a):
    return R(a, 4, "X")


def gear(k, name, x0, x1, key, turn=0.0, spokes=6):
    teeth, (cx, cy, cz) = GEAR[name]
    r = MODULE * teeth / 2
    step = TAU / teeth
    pts = []
    for i in range(teeth):
        for q, d in ((-0.31, r - 0.1), (-0.16, r + 0.085), (0.16, r + 0.085), (0.31, r - 0.1)):
            a = turn + (i + q) * step
            pts.append((cy + d * math.cos(a), cz + d * math.sin(a)))
    n = len(pts)
    hole = r - 0.32 if spokes else 0.12
    inner = [(cy + hole * math.cos(turn + TAU * (i / n) - 0.31 * step), cz + hole * math.sin(turn + TAU * (i / n) - 0.31 * step)) for i in range(n)]
    k.loft([[(x, y, z) for y, z in p] for x, p in ((x0, inner), (x0, pts), (x1, pts), (x1, inner), (x0, inner))], key, caps=False)
    for i in range(spokes):
        a = turn + TAU * i / spokes
        k.beam((((x0 + x1) / 2), cy, cz), ((x0 + x1) / 2, cy + (hole + 0.04) * math.cos(a), cz + (hole + 0.04) * math.sin(a)), 0.15, (x1 - x0) * 0.8, (1, 0, 0), key, 0.02)


def stones(k, rng, a, b, z0, z1, out, rows, keys, avg=1.25, deep=0.24, skip=None):
    """A course wall from a to b (x, y), stones standing out towards `out`."""
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    L = (b - a).length
    d = (b - a) / L
    out = Vector((out[0], out[1], 0))
    h = (z1 - z0) / rows
    M0 = Matrix(((d.x, out.x, 0, a.x), (d.y, out.y, 0, a.y), (0, 0, 1, 0), (0, 0, 0, 1)))
    for r in range(rows):
        t = 0.0
        while t < L - 0.02:
            w = rng.uniform(0.7, 1.3) * avg
            if L - t - w < 0.55 * avg:
                w = L - t
            if not (skip and skip(t + w / 2, z0 + h * (r + 0.5))):
                e, c, m = deep / 2 + rng.uniform(0, 0.06), t + w / 2, z0 + h * (r + 0.5)
                face = lambda g, y: [M0 @ Vector((c + a * (w / 2 - 0.025 - g), y, m + b * (h / 2 - 0.025 - g))) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                v = k.loft([face(0, -0.1), face(0, e - 0.06), face(0.065, e)], rng.choice(keys), caps=False)
                k.bm.faces.new(v[8:]).material_index = v[8].link_faces[0].material_index
            t += w


def deco_water_wheel(s, rng):
    k = s("Body")
    ST = ("wg_st_a", "wg_st_a", "wg_st_b", "wg_st_c")
    WET = ("wg_wet", "wg_st_c", "wg_wet")
    wx, wy, wz = WHEEL
    k.box((9.96, 15.96, 0.12), (0, 0, 0.06), "wg_yard", 0.03)
    # the race: floor, two walls, coping
    for q, x in ((-1, 0.18), (1, 4.24)):
        wide = 0.9 if q > 0 else 0.8
        k.box((wide - 0.2, 15.7, 2.2), (x, 0, 1.2), "wg_mortar", 0.0)
        for face in (-1, 1):
            fx = x + face * (wide / 2 - 0.1)
            stones(k, rng, (fx, -7.92), (fx, 7.92), 0.08, 2.3, (face, 0), 3, WET if face != q else ST, 1.75, 0.2)
        for e in (-1, 1):
            stones(k, rng, (x - wide / 2 + 0.02, e * 7.84), (x + wide / 2 - 0.02, e * 7.84), 0.08, 2.3, (0, e), 3, ST, 1.4, 0.24)
        y = -7.98
        while y < 7.9:                                             # flat stones along the top
            L = min(rng.uniform(1.2, 1.9), 7.98 - y)
            if 7.98 - y - L < 0.6:
                L = 7.98 - y
            k.box((wide + 0.16, L - 0.05, 0.2), (x, y + L / 2, 2.38), rng.choice(("sand_s", "grey_s", "wg_st_b")), 0.05)
            y += L
    k.box((3.3, 15.7, 0.2), (2.2, 0, 0.16), "wg_wet", 0.0)
    for e in (-1, 1):                                              # sills that keep the water in
        k.box((3.3, 0.3, 1.1), (2.2, e * 7.6, 0.65), "wg_mortar", 0.0)
        stones(k, rng, (0.55, e * 7.78), (3.82, e * 7.78), 0.08, 1.24, (0, e), 2, WET, 1.0, 0.24)
        k.box((3.26, 0.42, 0.14), (2.2, e * 7.72, 1.26), "sand_s", 0.04)
    # pier under the axle, with the bearing
    stones(k, rng, (3.92, -1.32), (3.92, 1.32), 2.45, 4.4, (-1, 0), 3, ST, 1.1, 0.26)
    stones(k, rng, (4.6, -1.32), (4.6, 1.32), 2.45, 4.4, (1, 0), 3, ST, 1.1, 0.26)
    for q in (-1, 1):
        stones(k, rng, (3.8, q * 1.24), (4.72, q * 1.24), 2.45, 4.4, (0, q), 3, ST, 0.9, 0.26)
    k.box((0.8, 2.4, 1.95), (4.26, 0, 3.42), "wg_mortar", 0.0)
    k.box((1.06, 2.9, 0.22), (4.26, 0, 4.5), "grey_s", 0.06, 2)
    for q in (-1, 1):
        k.beam((4.26, q * 1.1, 4.6), (4.26, q * 0.3, 5.75), 0.34, 0.34, (1, 0, 0), "edge_wood", 0.04)
        k.cyl(0.07, 0.1, (4.4, q * 0.72, 5.18), "wg_iron", 8, "X")
    k.box((0.5, 1.0, 0.5), (4.26, 0, 5.68), "edge_wood", 0.06, 2)
    k.lathe([(0.22, -0.32), (0.4, -0.32), (0.4, 0.32), (0.22, 0.32)], 18, "wg_iron", closed=True, M=T((4.26, 0, wz)) @ R(math.pi / 2, 4, "Y"))
    py, pz = GEAR["MillPinion"][1][1:]                             # the grindstone's stand, on the coping
    for x in (3.95, 4.5):
        k.box((0.18, 0.26, 2.7), (x, py, 3.8), "edge_wood", 0.03)
        k.beam((x, py - 0.75, 2.46), (x, py - 0.05, 3.9), 0.16, 0.16, (1, 0, 0), "edge_wood", 0.03)
    # the house
    x0, x1, y0, y1 = -4.4, -0.5, -6.35, 6.35
    k.box((x1 - x0 - 0.1, y1 - y0 - 0.1, 4.3), ((x0 + x1) / 2, 0, 2.15), "wg_mortar", 0.0)
    door = lambda t, z: abs(t - 1.95) < 0.95 and z < 3.3
    stones(k, rng, (x0, y0), (x1, y0), 0.1, 4.25, (0, -1), 5, ST, 1.15, 0.26, door)
    stones(k, rng, (x0, y1), (x1, y1), 0.1, 4.25, (0, 1), 5, ST, 1.3, 0.26)
    stones(k, rng, (x0, y0), (x0, y1), 0.1, 4.25, (-1, 0), 5, ST, 1.75, 0.26)
    stones(k, rng, (x1, y0), (x1, y1), 2.45, 4.25, (1, 0), 2, WET, 1.75, 0.26)
    h = s("House")
    cx = (x0 + x1) / 2
    eave, ridge = 8.8, 11.6
    h.box((x1 - x0, y1 - y0, eave - 4.2), (cx, 0, (eave + 4.2) / 2), "wg_plaster", 0.02)
    h.prism([(x0, eave), (x1, eave), (cx, ridge)], y0, y1, "wg_plaster", "Y")
    turn_ = [0]
    def tim(a, b, w, t, n):                                        # no two faces in one plane
        turn_[0] += 1
        h.beam(a, b, w, t + 0.012 * (turn_[0] % 9), n, "timber", 0.03)
    for q, y in ((-1, y0), (1, y1)):
        f = y + q * 0.04
        for x in (x0 + 0.1, x1 - 0.1):
            tim((x, f, 4.25), (x, f, eave), 0.34, 0.2, (0, q, 0))
        for z in (4.38, 6.2, eave - 0.05):
            tim((x0, f, z), (x1, f, z), 0.28, 0.2, (0, q, 0))
        tim((cx, f, eave), (cx, f, ridge - 0.3), 0.26, 0.18, (0, q, 0))
        for p in (-1, 1):
            tim((cx + p * 1.95, f, 4.5), (cx + p * 1.0, f, 6.1), 0.22, 0.16, (0, q, 0))
            tim((cx, f, eave + 0.25), (cx + p * 0.95, f, eave + 1.25), 0.2, 0.16, (0, q, 0))
            tim((cx + p * 2.3, f - q * -0.12, eave - 0.45), (cx, f - q * -0.12, ridge + 0.02), 0.34, 0.16, (0, q, 0))
    for q, x in ((-1, x0), (1, x1)):
        f = x + q * 0.04
        for y in (y0 + 0.1, -3.2, 0.0, 3.2, y1 - 0.1):
            tim((f, y, 4.25), (f, y, eave), 0.3, 0.2, (q, 0, 0))
        for z in (4.38, eave - 0.3):
            tim((f, y0, z), (f, y1, z), 0.28, 0.2, (q, 0, 0))
        for y in (-4.8, 4.8):
            p = 1 if y > 0 else -1
            tim((f, y + p * 1.35, 4.5), (f, y - p * 1.35, 8.3), 0.22, 0.16, (q, 0, 0))
    # windows: front one, two on the open side
    lit = s("MillWindow")
    def window(M, w, hh, shutters=True):                           # x along the wall, y up, z out
        lit.box((w, hh, 0.04), (0, 0, 0.12), "MillWindow", 0.0, M=M)
        for q in (-1, 1):
            h.box((0.13, hh + 0.24, 0.18), (q * (w / 2 + 0.06), 0, 0.12), "white_w", 0.025, M=M)
            h.box((w + 0.24, 0.13, 0.18), (0, q * (hh / 2 + 0.06), 0.12), "white_w", 0.025, M=M)
            if shutters:
                h.box((0.52, hh + 0.16, 0.09), (q * (w / 2 + 0.42), 0, 0.14), "wg_shut", 0.02, M=M)
                for z in (-0.3, 0.3):
                    h.box((0.46, 0.09, 0.05), (q * (w / 2 + 0.42), z * hh, 0.2), "white_w", 0.0, M=M)
        h.box((0.07, hh, 0.08), (0, 0, 0.15), "white_w", 0.0, M=M)
        h.box((w, 0.07, 0.08), (0, 0, 0.15), "white_w", 0.0, M=M)
        h.box((w + 0.5, 0.36, 0.34), (0, -hh / 2 - 0.26, 0.3), "wg_oak", 0.03, M=M)      # a box of flowers
        for i in range(8):
            p = M @ Vector((-w / 2 - 0.1 + (w + 0.2) * i / 7, -hh / 2 - 0.04 + rng.uniform(0, 0.12), 0.32 + rng.uniform(-0.05, 0.1)))
            n = (M.to_3x3() @ Vector((rng.uniform(-0.3, 0.3), 0.7, 0.8))).normalized()
            for q in range(3):
                leaf(h, p - n * 0.1, n, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), -0.6)), 0.24, 0.13, rng.choice(("lf_a", "lf_b", "lf_c")), 0.3)
            bloom(h, p, n, 0.14, ("gera", "rose_p", "daisy")[i % 3])
    F = T((cx, y0, 0)) @ R(math.pi / 2, 4, "X")
    window(F @ T((0, 7.45, 0)), 1.05, 1.1)
    for y in (-1.6, 1.6):
        window(T((x0, y, 6.7)) @ R(-math.pi / 2, 4, "Z") @ R(math.pi / 2, 4, "X"), 1.0, 1.3)
    # the door, its arch, the lantern
    h.box((1.5, 2.75, 0.16), (0, 1.5, 0.08), "wg_door", 0.02, M=F)
    for z in (0.75, 2.3):
        h.box((1.2, 0.1, 0.05), (-0.12, z, 0.18), "wg_iron", 0.015, M=F)
    h.lathe([(0.05, 0.0), (0.09, 0.03), (0.09, 0.08), (0.0, 0.12)], 10, "wg_gold", M=F @ T((0.55, 1.45, 0.17)), caps=False)
    for q in (-1, 1):
        for i in range(4):
            h.box((0.34, 0.7, 0.34), (q * 0.92, 0.45 + 0.71 * i, 0.1), ("sand_s", "grey_s")[i % 2], 0.05, M=F)
    for i in range(7):
        a = math.pi * (i + 0.5) / 7
        h.box((0.42, 0.46, 0.36 + 0.06 * (i == 3)), (0, 0, 0.1), ("sand_s", "grey_s")[i % 2], 0.05, M=F @ T((0.96 * math.cos(a), 2.88 + 0.5 * math.sin(a), 0)) @ R(a - math.pi / 2, 4, "Z"))
    h.box((1.5, 0.4, 0.1), (0, 2.98, 0.1), "wg_oak", 0.0, M=F)
    k.box((2.1, 0.9, 0.2), (cx, y0 - 0.55, 0.2), "sand_s", 0.05, 2)
    h.tube(curve([(x1 - 0.35, y0 - 0.1, 3.9), (x1 - 0.35, y0 - 0.6, 4.1), (x1 - 0.35, y0 - 0.85, 3.86)], 7), 0.045, "wg_iron", 8)
    lx, ly = x1 - 0.35, y0 - 0.85
    L = s("MillLantern")
    L.lathe([(0.04, 3.88), (0.05, 3.74), (0.26, 3.6), (0.28, 3.54), (0.2, 3.54)], 10, "wg_iron", at=(lx, ly, 0), caps=False)
    L.lathe([(0.2, 2.98), (0.24, 2.98), (0.24, 3.05), (0.2, 3.07)], 10, "wg_iron", at=(lx, ly, 0), closed=True)
    L.lathe([(0.2, 3.0), (0.0, 2.92)], 10, "wg_iron", at=(lx, ly, 0), caps=False)
    for i in range(5):
        a = TAU * i / 5
        L.tube([(lx + 0.21 * math.cos(a), ly + 0.21 * math.sin(a), 3.02), (lx + 0.21 * math.cos(a), ly + 0.21 * math.sin(a), 3.56)], 0.02, "wg_iron", 5)
    s("MillLamp").lathe([(0.0, 3.04), (0.13, 3.08), (0.16, 3.28), (0.1, 3.46), (0.0, 3.5)], 12, "MillLamp", at=(lx, ly, 0), caps=False)
    # roof of slates, each its own
    r_ = s("Roof")
    top = ridge + 0.32
    for q in (-1, 1):
        a, b = Vector((cx, 0, top)), Vector((cx + q * 2.5, 0, eave - 0.32))
        up = Vector((q * (top - b.z), 0, 2.5)).normalized()
        r_.beam(a - up * 0.12, b - up * 0.12, 13.3, 0.12, up, "timber", 0.0)
        rows, cols = 8, 14
        for i in range(rows):
            p0, p1 = a.lerp(b, i / rows), a.lerp(b, min((i + 1.3) / rows, 1.02))
            y = -6.78
            for j in range(cols + (i % 2)):
                w = 13.56 / cols * (0.5 if i % 2 and j in (0, cols) else 1.0)
                lift = up * rng.uniform(0.0, 0.03)
                r_.beam(p0 + up * 0.02 + Vector((0, y + w / 2, 0)), p1 + up * 0.1 + lift + Vector((0, y + w / 2, 0)), w - 0.035, 0.08, up, rng.choice(("wg_slate_a", "wg_slate_a", "wg_slate_b", "wg_slate_c")), 0.0)
                y += w
        for _ in range(9):                                         # moss on the slates
            t, y = rng.uniform(0.55, 0.95), rng.uniform(-6.2, 6.2)
            c = a.lerp(b, t) + up * 0.14 + Vector((0, y, 0))
            for _ in range(5):
                leaf(r_, c + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.25, 0.25), 0)), up, Vector((q, rng.uniform(-1, 1), -0.6)), 0.26, 0.17, rng.choice(("moss", "lf_c")), 0.25)
    for i in range(12):
        y = -6.78 + 13.56 * (i + 0.5) / 12
        r_.cyl(0.21, 1.08, (cx, y - 0.54, top + 0.02), ("wg_slate_c", "wg_slate_b")[i % 2], 10, "Y", r2=0.24)
    r_.box((1.0, 1.0, 3.9), (cx - 0.95, 4.2, 11.6), "wg_brick", 0.03)
    r_.box((1.22, 1.22, 0.2), (cx - 0.95, 4.2, 13.0), "sand_s", 0.05)
    r_.box((1.3, 1.3, 0.2), (cx - 0.95, 4.2, 13.6), "sand_s", 0.05)
    r_.lathe([(0.3, 13.68), (0.34, 13.7), (0.27, 14.2), (0.32, 14.24), (0.32, 14.32), (0.22, 14.32), (0.2, 13.9)], 14, "pot", at=(cx - 0.95, 4.2, 0), caps=False)
    # a fish for a weathervane
    vx, vy = cx, -5.2
    r_.tube([(vx, vy, top), (vx, vy, 14.4)], [0.07, 0.05], "wg_iron", 8)
    ball(r_, (vx, vy, 13.0), 0.14, "wg_gold", 10, 7)
    for (dx, dy) in ((1, 0), (0, 1)):
        r_.tube([(vx - 0.62 * dx, vy - 0.62 * dy, 13.35), (vx + 0.62 * dx, vy + 0.62 * dy, 13.35)], 0.035, "wg_iron", 6)
        for q in (-1, 1):
            ball(r_, (vx + 0.62 * q * dx, vy + 0.62 * q * dy, 13.35), 0.075, "wg_gold", 8, 5)
    v = s("MillVane")
    v.tube([(vx, vy, 14.34), (vx, vy, 14.62)], 0.075, "wg_gold", 8)
    prof = [(1.0, 0.02), (0.92, 0.13), (0.7, 0.27), (0.38, 0.38), (0.0, 0.4), (-0.4, 0.29), (-0.7, 0.15), (-0.86, 0.1)]
    v.loft([[(vx + 0.42 * w * math.cos(TAU * i / 12), vy - y, 15.06 + w * math.sin(TAU * i / 12)) for i in range(12)] for y, w in prof], "copper")
    fin(v, [(vx, vy + 0.78, 15.06), (vx, vy + 1.3, 15.5), (vx, vy + 1.16, 15.06), (vx, vy + 1.3, 14.64)], "patina", 0.06)
    fin(v, [(vx, vy - 0.36, 15.4), (vx, vy - 0.1, 15.78), (vx, vy + 0.36, 15.62), (vx, vy + 0.42, 15.28)], "patina", 0.06)
    for q in (-1, 1):
        ball(v, (vx + q * 0.115, vy - 0.66, 15.14), 0.055, "wg_gold", 8, 5)
        fin(v, [(vx + q * 0.15, vy - 0.3, 14.98), (vx + q * 0.3, vy + 0.16, 14.72), (vx + q * 0.17, vy + 0.12, 14.98)], "patina", 0.04)
    # the flume on its trestle
    f = s("Flume")
    fz = 11.62
    for q in (-1, 0, 1):
        f.box((0.52, 7.3, 0.12), (wx + q * 0.54, 4.3, fz - 0.06), "wg_oak", 0.02)
    for q in (-1, 1):
        f.box((0.13, 7.3, 0.72), (wx + q * 0.84, 4.3, fz + 0.28), "wg_oak", 0.03)
        for y in (1.0, 3.6, 6.2, 7.7):
            f.box((0.12, 0.2, 0.92), (wx + q * 0.96, y, fz + 0.2), "edge_wood", 0.02)
    for y in (1.0, 3.6, 6.2, 7.7):
        f.box((2.04, 0.2, 0.16), (wx, y, fz - 0.2), "edge_wood_x", 0.02)
    f.box((1.55, 0.12, 0.7), (wx, 7.9, fz + 0.28), "wg_oak", 0.02)
    y = 6.55
    for q in (-1, 1):
        f.beam((wx + q * 1.9 + (0.1 if q < 0 else 0.45), y, 2.46), (wx + q * 0.8, y, fz - 0.25), 0.32, 0.32, (0, 1, 0), "edge_wood", 0.04)
    for za, zb in ((3.4, 6.6), (6.9, 10.2)):
        half = lambda z: 2.2 - 1.35 * (z - 2.46) / 9
        f.beam((wx - half(za) + 0.1, y - 0.18, za), (wx + half(zb), y - 0.18, zb), 0.2, 0.12, (0, 1, 0), "edge_wood", 0.02)
        f.beam((wx + half(za), y + 0.18, za), (wx - half(zb) + 0.1, y + 0.18, zb), 0.2, 0.12, (0, 1, 0), "edge_wood", 0.02)
    f.box((3.0, 0.22, 0.26), (wx, y, 6.75), "edge_wood_x", 0.03)
    f.beam((x1 + 0.05, 2.0, 8.9), (wx - 0.75, 2.0, fz - 0.28), 0.24, 0.24, (0, 1, 0), "edge_wood", 0.03)
    f.box((1.7, 0.24, 0.24), ((x1 + wx - 0.8) / 2 + 0.05, 2.0, fz - 0.4), "edge_wood_x", 0.03)
    # the wheel
    w = s("MillWheel")
    C = T(WHEEL)
    X90 = C @ R(math.pi / 2, 4, "Y")
    for q in (-1, 1):
        x = q * 1.02
        w.lathe([(4.2, x - 0.11), (4.24, x - 0.14), (4.92, x - 0.14), (WR - 0.03, x - 0.1), (WR - 0.03, x + 0.1), (4.92, x + 0.14), (4.24, x + 0.14), (4.2, x + 0.11)], 56, "wg_rim", closed=True, M=X90)
        for r in (4.3, 4.78):                                      # iron tyres let into the rim
            w.lathe([(r, x + q * 0.13), (r, x + q * 0.165), (r + 0.09, x + q * 0.165), (r + 0.09, x + q * 0.13)], 56, "wg_iron", caps=False, M=X90)
        for i in range(8):
            a = TAU * i / 8
            M = C @ deg_x(a)
            w.box((0.24, 0.42, 3.9), (x, 0, 2.4), "wg_wheel", 0.04, M=M)
            for z in (1.02, 4.45):
                w.lathe([(0.1, 0.0), (0.08, 0.06), (0.0, 0.08)], 8, "wg_iron", M=M @ T((x + q * 0.12, 0, z)) @ R(q * math.pi / 2, 4, "Y"), caps=False)
            M2 = C @ deg_x(a + TAU / 16)
            w.beam(M @ Vector((x, 0, 2.5)), C @ deg_x(a + TAU / 8) @ Vector((x, 0, 2.5)), 0.24, 0.14, (1, 0, 0), "wg_wheel_d", 0.0)
        w.lathe([(0.3, x - 0.24), (0.8, x - 0.22), (0.86, x - 0.16), (0.86, x + 0.16), (0.8, x + 0.22), (0.3, x + 0.24)], 28, "wg_wheel_d", M=X90, closed=True)
        w.lathe([(0.66, x + q * 0.2), (0.66, x + q * 0.27), (0.76, x + q * 0.27), (0.76, x + q * 0.2)], 28, "wg_gold", closed=True, M=X90)
    w.lathe([(0.46, -0.9), (0.46, 0.9)], 20, "wg_wheel_d", M=X90, caps=False)
    for i in range(16):                                            # buckets, open to the falling water
        M = C @ deg_x(TAU * (i + 0.5) / 16)
        w.box((1.86, 0.1, 0.95), (0, 0, 0), "wg_wheel", 0.0, M=M @ T((0, 0.12, 4.52)) @ deg_x(math.radians(28)))
        w.box((1.86, 0.1, 0.62), (0, 0, 0), "wg_wheel_d", 0.0, M=M @ T((0, -0.1, 4.2)) @ deg_x(math.radians(-58)))
    ax = X90
    w.lathe([(0.2, -2.6), (0.24, -2.6), (0.24, 3.12), (0.0, 3.16)], 16, "wg_iron", M=ax, caps=False)
    c = s("MillCog")
    gear(c, "MillCog", 4.72, 4.92, "wg_gold_d", TAU / 36)
    c.lathe([(0.3, 0.0), (0.3, 0.12), (0.22, 0.17), (0.0, 0.18)], 14, "wg_iron", M=T((4.81, 0, wz)) @ R(math.pi / 2, 4, "Y"), caps=False)
    p = s("MillPinion")
    # teeth into gaps where the two meet
    way = math.atan2(pz - wz, py - 0.0)
    gear(p, "MillPinion", 4.72, 4.92, "wg_iron", way + math.pi + TAU / 18 + ((way - TAU / 36) / (TAU / 18) % 1.0) * TAU / 9, 0)
    P90 = T((0, py, pz)) @ R(math.pi / 2, 4, "Y")
    p.lathe([(0.0, 4.95), (0.13, 4.95), (0.13, 3.75), (0.0, 3.75)], 12, "wg_iron", M=P90, caps=False)
    p.lathe([(0.12, 4.02), (0.72, 4.02), (0.78, 4.07), (0.78, 4.36), (0.72, 4.41), (0.12, 4.41)], 32, "wg_grit", M=P90, caps=False)
    p.lathe([(0.12, 3.99), (0.26, 4.0), (0.26, 4.43), (0.12, 4.44)], 12, "wg_iron", M=P90, caps=False)
    # by the door: sacks of flour, a shovel, the old millstone; an axe waiting for the grindstone
    for x, y, z, r, a in ((-4.35, -7.2, 0.12, 0.42, 0.2), (-3.62, -7.35, 0.12, 0.38, -0.4), (-4.05, -7.12, 0.9, 0.36, 0.7)):
        M = T((x, y, z)) @ R(a, 4, "Z")
        k.lathe([(0.0, 0.0), (r * 0.8, 0.0), (r, 0.14), (r * 1.04, 0.42), (r * 0.9, 0.74), (r * 0.4, 0.88), (r * 0.3, 0.94), (r * 0.5, 1.06), (r * 0.36, 1.1), (0.0, 1.0)], 16, "wg_sack", M=M, caps=False)
        k.lathe([(r * 0.36, 0.88), (r * 0.42, 0.91), (r * 0.36, 0.95)], 10, "rope", M=M, caps=False)
    for q in range(9):                                             # flour spilt
        ball(k, (-3.3 + rng.uniform(-0.3, 0.3), -7.6 + rng.uniform(-0.2, 0.2), 0.12), rng.uniform(0.08, 0.2), "wg_flour", 8, 4, 0.3)
    k.lathe([(0.24, 0.0), (0.84, 0.0), (0.9, 0.05), (0.9, 0.3), (0.84, 0.35), (0.24, 0.35)], 32, "wg_grit", closed=True, M=T((-1.0, -7.1, 1.0)) @ R(math.radians(80), 4, "X"))
    for i in range(8):
        a = TAU * i / 8
        k.box((0.5, 0.05, 0.05), (0.56, 0, 0.36), "wg_st_c", 0.0, M=T((-1.0, -7.1, 1.0)) @ R(math.radians(80), 4, "X") @ R(a, 4, "Z"))
    k.tube([(4.72, -2.75, 2.48), (4.62, -2.2, 4.1)], 0.05, "edge_wood", 7)
    k.loft([[(4.6 + d, y, z) for y, z in ((-2.3, 4.12), (-2.1, 4.16), (-1.98 - 0.42, 3.74), (-2.34, 3.8))] for d in (-0.05, 0.05)], "wg_iron")
    for x, y in [(-4.85, y) for y in (-5.5, -3.8, -2.2, 0.4, 2.0, 3.7, 5.6)] + [(-3.9, 6.9), (-2.2, 7.0), (-0.9, 6.85), (4.88, -5.6), (4.88, 3.4), (4.88, 6.1), (4.88, -4.0)]:
        blades(k, rng, x, y, 0.1, rng.choice(("turf", "turf_l", "moss")), 7, 0.5, 0.75)
        blades(k, rng, x, y + 0.35, 0.1, rng.choice(("turf", "turf_l")), 6, 0.4, 0.75)
    for y in (-6.4, -2.6, 2.7, 5.9):                                # ferns in the wet walls
        fern(k, rng, (3.9, y, 1.9), 0.62, 4, math.pi)
    for v_ in list(k.bm.verts) + list(h.bm.verts):
        v_.co.x, v_.co.y = min(max(v_.co.x, -4.99), 4.99), min(max(v_.co.y, -7.99), 7.99)

    a = s("WaterMill")
    a.box((3.2, 15.8, 0.06), (2.18, 0, RACE_Z - 0.03), "WaterMill", 0.0)
    a.box((1.54, 7.1, 0.06), (wx, 4.25, fz + 0.36), "WaterMill", 0.0)
    f2 = s("WaterMillFall")
    pts = [(0, 1.3, fz + 0.36), (0, 0.8, fz + 0.36)] + [(0, 0.65 - 2.6 * t, fz + 0.35 - 12 * t * t) for t in [0.05 * i for i in range(7)]]
    f2.loft([[(wx + 0.72 * (1 - 0.02 * i) * x, y + (0.05 if up else -0.05), z) for x, up in ((-1, 0), (-0.4, 0), (0.4, 0), (1, 0), (1, 1), (0.4, 1), (-0.4, 1), (-1, 1))] for i, (_, y, z) in enumerate(pts)], "WaterMillFall")
    fo = s("MillFoam")
    for i in range(17):
        t = TAU * i / 17
        r = 0.21 + 0.08 * abs(math.sin(2.1 * i))
        ball(fo, (wx + 1.2 * math.cos(t), 1.55 * math.sin(t), RACE_Z), r, "wg_foam", 8, 4, 0.5)


# ---------------------------------------------------------------------------

MODELS = {f.__name__: f for f in (deco_tiered_fountain, deco_waterfall, deco_moonwell, deco_water_wheel)}
SIZES = dict(deco_tiered_fountain=(10, 10, 10), deco_waterfall=(14, 12, 14), deco_moonwell=(12, 12, 8), deco_water_wheel=(10, 16, 16))
JOINTS = {n: (x, y, BASIN) for n, (x, y, r) in LILIES.items()}
JOINTS.update({n: (x, y, POND_Z) for n, (x, y, r) in FALLS_LILIES.items()})
JOINTS.update({"FallsStreamA": (0, 1.5, 9.0), "FallsStreamB": (0, 0, 4.0), "FallsFoam": (0, -0.4, POND_Z)})
JOINTS.update({n: (x, y, MOON_WATER) for n, (x, y, r) in MOON_PADS.items()})
JOINTS.update({"MoonwellPetal%d" % i: (0.24 * math.cos(TAU * i / PETALS), 0.24 * math.sin(TAU * i / PETALS), MOON_WATER + 0.06) for i in range(PETALS)})
JOINTS.update({n: (0, 0, z) for n, (r, z, q) in list(MOTES.items()) + list(STARS.items())})
JOINTS.update({"MoonwellMoon": MOON, "MoonwellHeart": (0, 0, MOON_WATER + 0.46)})
JOINTS.update({"MillWheel": WHEEL, "MillCog": GEAR["MillCog"][1], "MillPinion": GEAR["MillPinion"][1], "MillVane": (-2.45, -5.2, 14.6), "MillLantern": (-0.85, -7.2, 3.86), "MillFoam": (WHEEL[0], 0, RACE_Z)})
WATER, FALL = (96, 184, 204), (190, 228, 242)
PLAIN = {"WaterFountain": WATER, "WaterFountainFall": FALL, "WaterFalls": (84, 176, 190), "WaterFallsSheet": (170, 220, 238), "WaterMoonwell": (96, 168, 220), "WaterMill": (92, 172, 188), "WaterMillFall": FALL,
         "MoonwellShine": (140, 232, 255), "MoonwellBlooms": (150, 196, 255), "MoonwellHeart": (255, 226, 150), "MoonwellStarlet": (255, 232, 160), "MoonwellCoreA": (120, 236, 255), "MoonwellCoreB": (196, 150, 255),
         "GemMoonA": (130, 226, 250), "GemMoonB": (180, 140, 255), "MoonwellMotesA": (96, 220, 255), "MoonwellMotesB": (255, 140, 210), "MoonwellMotesC": (166, 130, 255),
         "MoonwellStarsA": (140, 220, 255), "MoonwellStarsB": (255, 176, 226), "MoonwellStarsC": (255, 222, 130), "MillWindow": (255, 214, 140), "MillLamp": (255, 206, 120)}
WEIGHT = dict(deco_waterfall=0.8, deco_water_wheel=0.75, deco_moonwell=1.35, MoonwellMoon=1.6, FallsStreamA=0.5, FallsStreamB=0.5, FallsFoam=0.5, MillFoam=0.4, Roof=0.8)
LOOSE = []
HANG = {"MoonwellStarlet": "MoonwellMoon", "MillLamp": "MillLantern"}


def previews(pack):
    D.scene((1800, 900))
    yaw = math.radians(-14)
    pack.load({"deco_tiered_fountain": (-20, -2, 0), "deco_waterfall": (-6.6, 0, 0), "deco_moonwell": (7.4, -3, 0), "deco_water_wheel": (20.5, 1, math.radians(-30))}, {n: T((0, 0, -90)) for n in STARS})
    D.shot("water_crate_grand", (0.8, -56, 24), (0.8, 0, 5.2), 34)
