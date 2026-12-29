"""The nine bags of animal feed, Common to Divine.

Run (Blender 5.x as a Python module, with numpy and Pillow):
    python assets/blender/feed_bags.py                              # export, check, previews
    python assets/blender/feed_bags.py --only Rare --no-preview
Options: --no-export, --no-verify, --no-preview

1 metre = 1 stud, origin at the bottom centre, the label faces -Y (+Z in Roblox). Each file holds
    Bag    the cloth, torn at the top
    Top    the sewn strip that the player tears off
    Feed   what shows in the mouth once Top is gone
    Trim   seams, bottom, lining, neck cord and its charm
Together they are 2.5 high. Between GRIP heights the sides are flat, GRIP_WIDTH apart: that is where
the hands go (docs/FEED.md), so keep them there.

Two 1024 textures per bag. One is the cloth alone, one side of the bag filling all of it and the back
wearing the same picture: that gives the label about 450 pixels per stud. The other is Top on its upper
part and the small things below. Roblox shows textures at 1024 at most in many places, so spend
the pixels on what is seen, not on a bigger picture.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import feed as F  # noqa: E402
import feed_bag_art as ART  # noqa: E402
import small_assets as SA  # noqa: E402

OUT_DIR = F.OUT_DIR
RARITIES = list(ART.STYLES)
N = 22                                  # pieces along one side of the bag
GRIP, GRIP_WIDTH = (0.75, 1.25), 1.7
TOP_V = 1 - ART.TOP[1] / ART.CLOTH[0]   # the strip lies above this line in the second texture
PIPE = 0.02

# Height, half width, half depth and squareness of the bag, bottom to mouth.
SIDE = [(0.0, 0.70, 0.27, 2.2), (0.035, 0.775, 0.35, 2.3), (0.12, 0.812, 0.415, 2.5), (0.3, 0.826, 0.44, 2.8), (0.52, 0.83, 0.45, 3.0),
        (0.75, 0.83, 0.45, 3.1), (1.0, 0.83, 0.447, 3.1), (1.25, 0.83, 0.438, 3.0), (1.45, 0.822, 0.415, 2.8), (1.62, 0.806, 0.375, 2.6),
        (1.76, 0.788, 0.325, 2.45), (1.86, 0.772, 0.283, 2.4), (1.93, 0.765, 0.268, 2.4), (2.02, 0.765, 0.262, 2.4), (2.1, 0.762, 0.255, 2.4)]
STRIP = [(1.995, 0.792, 0.298, 2.4), (2.09, 0.795, 0.29, 2.4), (2.16, 0.797, 0.262, 2.3), (2.23, 0.80, 0.175, 2.2), (2.275, 0.803, 0.095, 2.1),
         (2.3, 0.804, 0.06, 2.0), (2.3, 0.815, 0.078, 2.0), (2.4, 0.817, 0.07, 2.0), (2.485, 0.815, 0.058, 2.0), (2.5, 0.808, 0.04, 2.0)]


# ---------------------------------------------------------------------------
# Cloth: one side of a ring, left to right across the front. The back is the same turned round.
# ---------------------------------------------------------------------------

def side(z, a, d, e, rag=None, dent=None, wave=0.0):
    fine = []
    for i in range(401):
        t = math.pi * (1 + i / 400)
        c, s = math.cos(t), math.sin(t)
        fine.append((a * math.copysign(abs(c) ** (2 / e), c), d * math.copysign(abs(s) ** (2 / e), s)))
    at = [0.0]
    for p, q in zip(fine, fine[1:]):
        at.append(at[-1] + math.dist(p, q))
    out = []
    for i in range(N + 1):
        u = i / N
        j = min(range(401), key=lambda k: abs(at[k] - u * at[-1]))
        x, y = fine[j]
        if dent:
            y *= 1 - dent(u, z)
        y += wave * math.sin(3 * math.pi * x) * math.sin(math.pi * u)
        out.append((x, y, z + (rag[i % N] if rag else 0.0)))
    return out


def turned(row):
    return [(-x, -y, z) for x, y, z in row]


def dents(seed):
    """Lumps of feed under the cloth and gathers at the neck; never at the sides, where the hands are."""
    rng = random.Random(seed)
    a, b, c = (rng.uniform(0, 6.28) for _ in range(3))

    def f(u, z):
        inner = math.sin(math.pi * u) ** 2
        lump = 0.035 * math.sin(7 * u + 3.1 * z + a) * math.sin(4.3 * z + 5 * u + b)
        neck = max(0.0, min(1.0, (z - 1.45) / 0.45))
        foot = max(0.0, min(1.0, (0.4 - z) / 0.3))
        return inner * (lump * (1 - neck) + 0.075 * neck * math.sin(2 * math.pi * 6 * u + c) + 0.05 * foot * math.sin(2 * math.pi * 4 * u + a))
    return f


def sheet(name, rows, vs, inward=False):
    """Mesh from rows of points; u runs with the columns, vs gives v per row."""
    n = len(rows[0])
    verts = [p for r in rows for p in r]
    faces, uvs = [], []
    for j in range(len(rows) - 1):
        for i in range(n - 1):
            q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            if inward:
                q.reverse()
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                faces.append([jj * n + ii for jj, ii in tri])
                uvs += [(ii / (n - 1), vs[jj]) for jj, ii in tri]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(uvs):
        uv.data[i].uv = c
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return SA.link_obj(bpy.data.objects.new(name, me))


def ragged(seed, amount):
    rng = random.Random(seed)
    out = []
    for i in range(N):                                           # mostly small nicks, a deeper tear here and there
        out.append(amount * (rng.uniform(-0.45, 0.45) if rng.random() < 0.6 else rng.choice((-1, 1)) * rng.uniform(0.7, 1.0)))
    return out


def heights(profile, seed, rag_at=None, rag=None, wave=lambda z: 0.0):
    d = dents(seed)
    return [side(z, a, dd, e, rag if i == rag_at else None, d, wave(z)) for i, (z, a, dd, e) in enumerate(profile)]


def arc_v(profile):
    """How far up the cloth each row lies, 0..1, along the front."""
    at = [0.0]
    for (z0, _, d0, _), (z1, _, d1, _) in zip(profile, profile[1:]):
        at.append(at[-1] + math.hypot(z1 - z0, d1 - d0))
    return [q / at[-1] for q in at]


# ---------------------------------------------------------------------------
# Small things
# ---------------------------------------------------------------------------

srgb = SA.srgb
B.PAINTS.update({
    "lining": ("solid", dict(c0=(188, 160, 120), c1=(222, 198, 158), scale=0.8)),
    "torn": ("solid", dict(c0=(244, 234, 208), c1=(255, 250, 234), scale=1.0)),
    "straw": ("solid", dict(c0=(214, 168, 72), c1=(250, 216, 126), scale=1.5)),
    "clover": ("solid", dict(c0=(58, 142, 56), c1=(116, 192, 88), scale=1.2)),
    "silver": ("solid", dict(c0=(176, 190, 206), c1=(238, 244, 250), scale=1.0)),
    "satin": ("solid", dict(c0=(28, 92, 178), c1=(84, 160, 236), scale=0.8)),
    "apple": ("solid", dict(c0=(196, 34, 46), c1=(240, 84, 78), scale=1.0)),
    "carrot": ("solid", dict(c0=(228, 112, 28), c1=(252, 156, 66), scale=1.0)),
    "stem": ("solid", dict(c0=(92, 60, 38), c1=(128, 88, 56), scale=1.0)),
    "tassel": ("solid", dict(c0=(158, 34, 30), c1=(210, 66, 52), scale=1.2)),
    "fruit": ("solid", dict(c0=(250, 176, 36), c1=(255, 222, 104), scale=1.0)),
    "fruit_in": ("solid", dict(c0=(255, 232, 140), c1=(255, 246, 196), scale=1.0)),
    "violet": ("solid", dict(c0=(112, 40, 164), c1=(166, 92, 218), scale=0.9)),
    "glowcap": ("solid", dict(c0=(24, 160, 150), c1=(96, 236, 206), scale=0.9)),
    "glowcap_in": ("solid", dict(c0=(206, 255, 228), c1=(240, 255, 244), scale=0.9)),
    "bone": ("solid", dict(c0=(222, 200, 158), c1=(252, 242, 214), scale=0.9)),
    "amber": ("solid", dict(c0=(238, 118, 22), c1=(255, 190, 74), scale=0.9)),
    "ember": ("solid", dict(c0=(214, 40, 34), c1=(255, 112, 56), scale=0.9)),
})
for _n, _s in ART.STYLES.items():
    B.PAINTS["seam_" + _n] = ("solid", dict(c0=tuple(int(v * 0.72) for v in _s["cloth"]), c1=tuple(int(v * 0.95) for v in _s["cloth"]), scale=0.8))
    B.PAINTS["tab_" + _n] = ("solid", dict(c0=_s["dark"], c1=_s["ink"], scale=1.0))
    B.PAINTS["thread_" + _n] = ("solid", dict(c0=tuple(int(v * 0.88) for v in _s["thread"]), c1=_s["thread"], scale=1.0))
    for _i, _c in enumerate(F.FEEDS[_n][0]):
        B.PAINTS["piece_%s_%d" % (_n, _i)] = ("solid", dict(c0=tuple(int(v * 0.88) for v in _c), c1=tuple(min(255, int(v * 1.08)) for v in _c), scale=1.5))
    B.PAINTS["bed_" + _n] = ("feed", dict(colors=F.FEEDS[_n][0], piece=0.09))
    B.FINISH["bed_" + _n] = dict(ao_amt=0.5, ao_dist=0.12, edge_amt=0.0, top=0.0)
for _k in [k for k in B.PAINTS if k.split("_")[0] in ("piece", "seam", "tab", "thread", "lining", "torn", "straw", "clover", "silver", "satin", "apple", "carrot",
                                                      "stem", "tassel", "fruit", "violet", "glowcap", "bone", "amber", "ember")]:
    B.FINISH[_k] = dict(ao_dist=0.15, ao_amt=0.6, edge_amt=0.25, edge_r=0.012, top=0.1)
B.FINISH["gold"] = dict(ao_dist=0.15, ao_amt=0.6, edge_amt=0.5, edge_r=0.012)

NECK = 1.88


def ring_at(z):
    for p, q in zip(SIDE, SIDE[1:]):
        if z <= q[0]:
            t = (z - p[0]) / (q[0] - p[0])
            return [p[i] + (q[i] - p[i]) * t for i in range(4)]
    return SIDE[-1]


def around(z, off):
    """Closed path round the bag at height z, `off` outside the cloth."""
    _, a, d, e = ring_at(z)
    row = side(z, a + off, d + off, e)
    return row[:-1] + turned(row)[:-1]


def cord(k, z, r, key, twist=None):
    """Rope round the neck; twist adds a second colour winding round it."""
    pts = around(z, r * 0.8)
    if not twist:
        k.tube(pts[::2], r, key, sides=6, closed=True)
        return
    n = 60
    for s, key2 in ((0.0, key), (math.pi, twist)):
        out = []
        for i in range(n):
            f = i / n * len(pts)
            p, q = Vector(pts[int(f)]), Vector(pts[(int(f) + 1) % len(pts)])
            t = (q - p).normalized()
            side_ = t.cross(Vector((0, 0, 1))).normalized()
            w = 2 * math.pi * 22 * i / n + s
            out.append(p.lerp(q, f % 1) + (Vector((0, 0, 1)) * math.cos(w) + side_ * math.sin(w)) * r * 0.5)
        k.tube(out, r * 0.66, key2, sides=4, closed=True)


def disc(k, M, prof, n, key):
    k.lathe(prof, n, key, M=M @ Matrix.Rotation(math.pi / 2, 4, "X"))


def grain(k, M, L, w, key, sides=6, flat=0.7):
    k.lathe([(0.0, 0.0), (w * 0.42, L * 0.25), (w * 0.5, L * 0.5), (w * 0.3, L * 0.8), (0.0, L)], sides, key, M=M @ Matrix.Diagonal((1, flat, 1, 1)))


def at(x, y, z, deg=0.0, pitch=0.0):
    """Frame at a point: Z up, leaning deg to the right, its foot tipped pitch degrees off the bag."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Rotation(math.radians(deg), 4, "Y")


def bow(k, y, z, key, w=0.2, r=0.02):
    for s in (-1, 1):
        k.tube([(0, y, z), (s * w * 0.5, y - 0.035, z + w * 0.34), (s * w, y - 0.02, z + w * 0.16), (s * w * 0.9, y - 0.01, z - w * 0.12), (s * w * 0.4, y - 0.02, z - w * 0.06),
                (0, y, z)], r, key, sides=6)
        k.tube([(0, y - 0.01, z), (s * w * 0.3, y - 0.05, z - w * 0.5), (s * w * 0.55, y - 0.075, z - w * 1.05)], r, key, sides=6)
    k.lathe([(0.0, -r * 1.7), (r * 1.8, -r), (r * 1.8, r), (0.0, r * 1.7)], 8, key, at=(0, y - 0.02, z))


def flat_ribbon(k, z, h, key):
    """Satin ribbon round the neck."""
    rows = [around(z + q * h / 2, off) for q, off in ((-1, 0.004), (-0.8, 0.02), (0.8, 0.02), (1, 0.004))]
    k.loft([r[::2] for r in rows], key, caps=False)


def ribbon_bow(k, y, z, key, w=0.27, h=0.1):
    """Two flat loops and two forked tails."""
    for s in (-1, 1):
        prof = [(0, 0), (0.45, 0.045), (0.85, 0.06), (1.0, 0.03), (0.85, 0.0), (0.4, -0.004)]
        k.loft([[(s * w * u, y - 0.012 - v, z + s2 * h / 2 * (0.35 + 0.75 * min(1, u * 1.4))) for u, v in prof] for s2 in (-1, 1)], key, caps=True)
        a = math.radians(24)
        d, o = Vector((s * math.sin(a), 0, -math.cos(a))), Vector((s * math.cos(a), 0, math.sin(a)))
        c = Vector((s * 0.02, y - 0.02, z))
        L = 0.3
        front = [c + o * -0.045, c + d * L * 0.98 + o * -0.055, c + d * (L - 0.06), c + d * L * 1.02 + o * 0.055, c + o * 0.045]
        lift = [0, -0.05, -0.05, -0.05, 0]
        k.loft([[p + Vector((0, q + t, 0)) for p, q in zip(front, lift)] for t in (0.0, -0.014)], key)
    k.box((0.085, 0.07, h * 0.95), (0, y - 0.035, z), key, 0.02, seg=2)


def tassel(k, x, y, z, key, L=0.17):
    k.tube([(x * 0.55, y, z + 0.1), (x, y - 0.01, z)], 0.014, "gold", sides=5)
    k.lathe([(0.0, 0.03), (0.034, 0.015), (0.04, -0.02), (0.03, -0.045)], 8, "gold", at=(x, y - 0.01, z))
    k.lathe([(0.026, -0.04), (0.045, -0.12), (0.054, -L), (0.0, -L + 0.02)], 9, key, at=(x, y - 0.01, z))


def soft_star(k, M, r, h, key, deep=0.52, n=40, dome=0.0):
    ring = [(r * (deep + (1 - deep) * (0.5 + 0.5 * math.cos(5 * 2 * math.pi * i / n)) ** 0.8), 2 * math.pi * i / n) for i in range(n)]
    rows = [[M @ Vector((q * f * math.sin(t), -y, q * f * math.cos(t))) for q, t in ring] for f, y in ((1.0, 0.0), (1.0, h * 0.7), (0.93, h), (0.4, h + dome))]
    k.loft(rows, key)


def charm(k, name):
    """What hangs at the neck, one for each kind of feed."""
    y = -(ring_at(NECK)[2]) - 0.03
    if name == "Common":                                         # twine bow with a sprig of wheat
        bow(k, y - 0.02, NECK, "rope", 0.17, 0.017)
        for x, deg in ((-0.03, -16), (0.05, 14)):
            M = at(x, y - 0.045, NECK - 0.16, deg, 7) @ Matrix.Scale(1.3, 4)
            k.tube([M @ Vector(p) for p in ((0, 0, -0.1), (0, 0, 0.12))], 0.008, "straw", sides=4)
            for i in range(3):
                for s in (-1, 1):
                    grain(k, M @ at(s * 0.006, 0, 0.06 + i * 0.04, s * 34), 0.085, 0.042, "straw", 5)
            grain(k, M @ at(0, 0, 0.17), 0.085, 0.042, "straw", 5)
    elif name == "Uncommon":                                     # a tuft of hay and a clover
        for i in range(11):
            a = -52 + i * 10.4
            M = at(0, y - 0.03 - 0.012 * (i % 3), NECK, a, 6)
            k.tube([M @ Vector(p) for p in ((0, 0, -0.17), (0.0, -0.01, 0.0), (0.012, 0, 0.17 + 0.03 * (i % 2)))], 0.0085, "straw", sides=4)
        bow(k, y - 0.055, NECK, "rope", 0.15, 0.015)
        for i in range(3):
            M = at(0.0, y - 0.105, NECK, 120 * i)
            for s in (-1, 1):
                disc(k, M @ Matrix.Translation((s * 0.026, 0, 0.066)), [(0.0, 0.0), (0.042, 0.0), (0.036, 0.018), (0.0, 0.022)], 9, "clover")
    elif name == "Rare":                                         # blue satin with a silver rosette and a gem
        ribbon_bow(k, y, NECK, "satin")
        M = at(0, y - 0.07, NECK)
        n = 24
        ring = lambda f, h: [M @ Vector((q * f * math.sin(2 * math.pi * i / n), -h, q * f * math.cos(2 * math.pi * i / n)))
                             for i, q in enumerate([0.115, 0.095] * (n // 2))]
        k.loft([ring(1, 0), ring(1, 0.018), ring(0.72, 0.034)], "silver")
        disc(k, M, [(0.074, 0.03), (0.068, 0.052), (0.036, 0.078), (0.0, 0.078)], 6, "sapphire")
    elif name == "Epic":                                         # gold cord with an apple and a carrot
        bow(k, y - 0.03, NECK, "gold", 0.16, 0.017)
        k.lathe([(0.0, 0.0), (0.05, 0.006), (0.086, 0.05), (0.09, 0.095), (0.062, 0.14), (0.022, 0.142), (0.0, 0.128)], 12, "apple", at=(-0.085, y - 0.105, NECK - 0.24))
        k.tube([(-0.085, y - 0.105, NECK - 0.115), (-0.07, y - 0.1, NECK - 0.05), (-0.02, y - 0.06, NECK)], 0.009, "stem", sides=5)
        grain(k, at(-0.08, y - 0.12, NECK - 0.1, 58), 0.09, 0.05, "clover", 5, 0.4)
        M = at(0.1, y - 0.095, NECK - 0.07, 180 - 14)
        k.lathe([(0.0, -0.01), (0.036, 0.0), (0.044, 0.03), (0.034, 0.11), (0.012, 0.2), (0.0, 0.22)], 9, "carrot", M=M)
        for a in (-28, 0, 28):
            grain(k, M @ at(0, 0, 0.0, 180 + a), 0.1, 0.035, "clover", 5, 0.5)
    elif name == "Legendary":                                    # gold medal with a crown, two red tassels
        for s in (-1, 1):
            tassel(k, s * 0.27, y - 0.045, NECK - 0.07, "tassel")
        M = at(0, y - 0.045, NECK)
        n = 32
        ring = lambda f, h: [M @ Vector((q * f * math.sin(2 * math.pi * i / n), -h, q * f * math.cos(2 * math.pi * i / n)))
                             for i, q in enumerate([0.155, 0.138] * (n // 2))]
        k.loft([ring(1, 0), ring(1, 0.028), ring(0.86, 0.042), ring(0.8, 0.03)], "gold")
        disc(k, M, [(0.118, 0.026), (0.112, 0.036), (0.0, 0.036)], 20, "tassel")
        c = [(-0.068, -0.05), (-0.085, 0.045), (-0.04, 0.006), (0, 0.075), (0.04, 0.006), (0.085, 0.045), (0.068, -0.05)]
        k.loft([[M @ Vector((x, -h, z)) for x, z in c] for h in (0.03, 0.056)], "gold")
        disc(k, M @ Matrix.Translation((0, -0.05, -0.022)), [(0.018, 0.0), (0.014, 0.016), (0.0, 0.02)], 6, "sapphire")
    elif name == "Exotic":                                       # a glowcap between two leaves
        for s in (-1, 1):
            grain(k, at(0, y - 0.03, NECK - 0.02, s * 74, 4), 0.27, 0.12, "clover", 7, 0.3)
        M = at(0, y - 0.07, NECK - 0.02, 8)
        k.lathe([(0.034, -0.15), (0.026, -0.06), (0.03, 0.0)], 10, "bone", M=M)
        k.lathe([(0.03, -0.018), (0.118, 0.0)], 18, "glowcap_in", M=M)
        k.lathe([(0.118, 0.0), (0.126, 0.018), (0.112, 0.066), (0.07, 0.108), (0.0, 0.122)], 18, "glowcap", M=M)
    elif name == "Ancient":                                      # a drop of amber between two tusks
        for s in (-1, 1):
            pts = [(s * 0.02, y - 0.04, NECK - 0.13), (s * 0.12, y - 0.05, NECK - 0.13), (s * 0.19, y - 0.055, NECK - 0.05), (s * 0.2, y - 0.06, NECK + 0.05), (s * 0.165, y - 0.06, NECK + 0.13)]
            for p, q, r in zip(pts, pts[1:], (0.036, 0.034, 0.028, 0.018)):
                k.tube([p, q], r, "bone", sides=8)
        M = at(0, y - 0.075, NECK - 0.13)
        k.lathe([(0.0, 0.0), (0.066, 0.03), (0.086, 0.085), (0.066, 0.15), (0.028, 0.21), (0.0, 0.25)], 12, "amber", M=M @ Matrix.Diagonal((1, 0.6, 1, 1)))
        k.lathe([(0.034, 0.2), (0.036, 0.25), (0.0, 0.262)], 9, "stem", M=M)
    elif name == "Divine":                                       # a gold sun with a burning heart
        for s in (-1, 1):
            tassel(k, s * 0.3, y - 0.045, NECK - 0.07, "ember")
        M = at(0, y - 0.05, NECK)
        n = 48
        for deep, r, h, key in ((0.6, 0.2, 0.026, "gold"),):
            ring = [(r * (deep + (1 - deep) * abs(math.cos(6 * 2 * math.pi * i / n)) ** 1.5), 2 * math.pi * i / n) for i in range(n)]
            k.loft([[M @ Vector((q * f * math.sin(t), -d, q * f * math.cos(t))) for q, t in ring] for f, d in ((1, 0), (1, h), (0.7, h + 0.012))], key)
        disc(k, M, [(0.112, 0.03), (0.104, 0.052), (0.08, 0.056)], 24, "gold")
        disc(k, M, [(0.086, 0.05), (0.07, 0.074), (0.036, 0.088), (0.0, 0.092)], 20, "ember")
    else:                                                        # violet satin with a slice of starfruit
        ribbon_bow(k, y, NECK, "violet", 0.29, 0.11)
        M = at(0, y - 0.075, NECK - 0.005, 8)
        soft_star(k, M, 0.17, 0.04, "fruit")
        soft_star(k, M @ Matrix.Translation((0, -0.036, 0)), 0.132, 0.012, "fruit_in", 0.48, 30)
        for i in range(5):
            grain(k, M @ at(0, -0.05, 0, 36 + 72 * i) @ Matrix.Translation((0, 0, 0.022)), 0.036, 0.018, "stem", 4, 0.6)


def trim(b, name, rag):
    k = b.k("Trim")
    cloth_ = "seam_" + name
    # underside, a little hollow
    row = side(*SIDE[0])
    k.loft([(row[:-1] + turned(row)[:-1])[::2], [(x * 0.8, y * 0.7, 0.012) for x, y, _ in (row[:-1] + turned(row)[:-1])[::2]]], cloth_)
    # corded seam down each side: it covers where the front and the back of the cloth meet
    for s in (-1, 1):
        k.tube([(s * (a - 0.002), 0, max(z, PIPE + 0.004)) for z, a, _, _ in SIDE[1:]], PIPE + 0.002, cloth_, sides=6)
        k.lathe([(0.0, 0.0), (0.05, 0.004), (0.045, 0.05), (0.0, 0.1)], 7, cloth_, at=(s * 0.765, 0, 0))
    # the torn edge and the lining
    z, a, d, e = SIDE[-1]
    outer = side(z, a, d, e, rag)
    lip = side(z + 0.004, a - 0.018, d - 0.018, e, rag)
    deep = side(1.88, a - 0.015, d - 0.012, e)
    whole = lambda r: r[:-1] + turned(r)[:-1]
    k.loft([whole(outer), whole(lip)], "torn", caps=False)
    k.loft([whole(lip), whole(deep)], "lining", caps=False)
    if name in ("Common", "Uncommon"):
        cord(k, NECK, 0.03, "rope", "stem" if name == "Common" else "straw")
    elif name == "Rare":
        flat_ribbon(k, NECK, 0.1, "satin")
    elif name == "Mythic":
        flat_ribbon(k, NECK, 0.11, "violet")
        for q in (-1, 1):
            cord(k, NECK + q * 0.052, 0.01, "gold")
    elif name in ("Exotic", "Ancient"):
        cord(k, NECK, 0.034, *(("clover", "stem") if name == "Exotic" else ("bone", "stem")))
    else:
        cord(k, NECK, 0.034, "gold", "stem" if name == "Epic" else "tassel")
    charm(b.k("Charm"), name)


def feed_mouth(b, name):
    """A bed of feed with loose pieces lying on it."""
    k = b.k("Feed")
    rng = random.Random(name)
    _, a, d, e = SIDE[-1]
    whole = lambda r: (r[:-1] + turned(r)[:-1])[::2]
    top_ = lambda x, y: 2.0 + 0.1 * max(0.0, 1 - (x / 0.72) ** 2 - (y / 0.23) ** 2)
    rows = [[(x * f, y * f, top_(x * f, y * f) + (rng.uniform(-0.008, 0.008) if f < 1 else -0.03)) for x, y, _ in whole(side(2.0, a - 0.02, d - 0.018, e))]
            for f in (1.0, 0.86, 0.55, 0.2)]
    k.loft(rows, "bed_" + name, caps=False)
    k.bm.verts.ensure_lookup_table()
    k.bm.faces.new(list(k.bm.verts)[-len(rows[0]):])
    L = {"Common": 0.1, "Uncommon": 0.15, "Rare": 0.1, "Epic": 0.1, "Legendary": 0.11, "Mythic": 0.11, "Exotic": 0.12, "Ancient": 0.12, "Divine": 0.11}[name]
    for i in range(26):
        x, y = ((i + 0.5) / 26 * 2 - 1) * 0.6, rng.uniform(-0.13, 0.13)
        key = "piece_%s_%d" % (name, rng.randrange(4))
        M = Matrix.Translation((x, y, top_(x, y) + 0.012)) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(math.radians(rng.uniform(62, 100)), 4, "Y") \
            @ Matrix.Translation((0, 0, -L / 2))
        if name == "Rare":
            k.lathe([(0.0, 0.0), (0.03, 0.006), (0.03, L - 0.006), (0.0, L)], 6, key, M=M)
        elif name == "Uncommon" and i % 4:
            k.tube([M @ Vector(p) for p in ((0, 0, -0.03), (0.015, 0, L / 2), (0, 0, L + 0.03))], 0.011, key, sides=4)
        elif name == "Mythic" and i % 4 == 0:
            soft_star(k, M @ Matrix.Translation((0, 0, L / 2)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 0.07, 0.025, key, 0.5, 10)
        elif name == "Exotic" and i % 3 == 0:                    # little mushroom caps
            k.lathe([(0.0, 0.0), (0.05, 0.0), (0.045, 0.03), (0.0, 0.05)], 9, key, M=Matrix.Translation((x, y, top_(x, y))) @ Matrix.Rotation(rng.uniform(-0.5, 0.5), 4, "Y"))
        elif name in ("Epic", "Legendary", "Ancient") and i % 3 == 0:
            k.box((0.08, 0.07, 0.075), (0, 0, L / 2), key, 0.014, M=M)
        else:
            grain(k, M, L, L * 0.55, key, 5)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def shade_image(front, size, dist):
    """Bakes soft shadows and light from above on to the front sheet's own UVs. Returns rows from the top."""
    m = bpy.data.materials.new("shade")
    N_ = B.Paint(m)
    ao = N_.new("ShaderNodeAmbientOcclusion")
    ao.samples = 24
    ao.inputs["Distance"].default_value = dist
    v = N_.math("SUBTRACT", 1.0, N_.math("MULTIPLY", N_.math("SUBTRACT", 1.0, ao.outputs["AO"]), 0.62))
    v = N_.math("MULTIPLY", v, N_.maprange(N_.nz, -0.9, 0.5, 0.8, 1.0))
    N_.output(N_.mix(v, (0, 0, 0, 1), (1, 1, 1, 1)))
    front.data.materials.clear()
    front.data.materials.append(m)
    img = bpy.data.images.new("shade", size, size, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = img
    m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.render.bake.margin = 4
    SA.select_only(front)
    bpy.ops.object.bake(type="EMIT")
    a = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, :1]
    bpy.data.images.remove(img)
    return a


def stretch(a, h, w):
    from PIL import Image
    return np.asarray(Image.fromarray((np.clip(a[..., 0], 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32)[..., None] / 255


def save(a, name):
    from PIL import Image
    path = SA.tex(name + ".png")
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)
    return path


def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = objs[0]
    o.name = o.data.name = name
    return o


def weld_normals(o):
    """Front and back sheets share their edges, so the shading runs on round the bag."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(o.data)
    bm.free()


def build(name):
    i = RARITIES.index(name)
    seed = 11 + i
    SA.clear_scene()
    b = B.Building(name)
    rag, rag2 = ragged(seed, 0.045), ragged(seed + 40, 0.04)
    rows = heights(SIDE, seed, len(SIDE) - 1, rag)
    v = arc_v(SIDE)
    front, back = sheet("Bag", rows, v), sheet("BagBack", [turned(r) for r in rows], v)
    trim(b, name, rag)
    feed_mouth(b, name)
    trim_o, charm_o, feed_o = (b.kits[n].to_object(n) for n in ("Trim", "Charm", "Feed"))

    # cloth
    for o in (charm_o, feed_o):
        o.hide_render = True
    size = ART.SIZE
    cloth = ART.cloth(name)[:size, :size]
    cloth = cloth * stretch(shade_image(front, 512, 0.3), *cloth.shape[:2])
    cloth_png = save(cloth, "feed_bag_%s" % name.lower())

    # the strip, away from the rest
    for o in (front, back, trim_o):
        o.hide_render = True
    h, tape = ART.TOP[1], ART.TAPE
    srows = heights(STRIP, seed, 0, rag2, lambda z: 0.03 if z > 2.28 else 0.0)
    seam = 5                                                     # rows up to here are cloth, the rest is tape
    along = arc_v(STRIP[:seam + 1])
    sv = [q * (h - tape) for q in along] + [h - tape + tape * q for q in arc_v(STRIP[seam + 1:])]
    sv = [TOP_V + (1 - TOP_V) * q / h for q in sv]
    sv[seam + 1] = sv[seam]
    tf, tb = sheet("Top", srows, sv), sheet("TopBack", [turned(r) for r in srows], sv)
    k = b.k("TopParts")
    whole = lambda r: r[:-1] + turned(r)[:-1]
    z, a, d, e = STRIP[0]
    lip = side(z + 0.004, a - 0.018, d - 0.018, e, rag2)
    k.loft([whole(srows[0]), whole(lip)], "torn", caps=False)
    k.loft([whole(lip), whole(side(2.16, 0.777, 0.238, 2.3)), whole(side(2.27, 0.783, 0.07, 2.1))], "lining", caps=False)
    k.bm.faces.new([k.bm.verts.new(p) for p in whole(srows[-1])[::2]]).material_index = k.mi("thread_" + name)
    k.tube([(0.8, 0, 2.4), (0.85, 0, 2.425), (0.885, 0, 2.39)], 0.014, "thread_" + name, sides=6)
    k.box((0.05, 0.17, 0.2), (0.885, 0, 2.295), "tab_" + name, 0.018, seg=2)                 # pull tab
    k.tube([(-0.81, 0, 2.43), (-0.85, 0.01, 2.36), (-0.838, 0.02, 2.24), (-0.852, 0.02, 2.14)], 0.011, "thread_" + name, sides=5)   # loose thread
    parts_o = k.to_object("TopParts")
    parts_o.hide_render = True
    strip = ART.top(name)
    ao = shade_image(tf, 512, 0.2)
    ao = ao[:round((1 - TOP_V) * 512)]
    strip = strip * stretch(ao, *strip.shape[:2])
    tf.hide_render = tb.hide_render = True

    # everything small shares the rest of the second texture
    small = [trim_o, charm_o, feed_o, parts_o]
    for o in (*small, front, back):
        o.hide_render = False
    parts_o.data.transform(Matrix.Translation((0, 6, 0)))        # so it doesn't shade the mouth
    tags = []
    for j, o in enumerate(small):
        for m in o.data.materials:
            m.use_fake_user = True
        o.data.attributes.new("part", "INT", "FACE").data.foreach_set("value", [j] * len(o.data.polygons))
        tags.append(o.name)
    one = join("Small", small)
    pack(one, TOP_V - 0.006)
    img = bake(one, size)
    at_ = size - strip.shape[0]
    second = img
    second[:strip.shape[0]] = strip
    second_png = save(second, "feed_bag_%s_trim" % name.lower())
    assert at_ > 0
    pieces = split(one, 4)
    pieces[3].data.transform(Matrix.Translation((0, -6, 0)))

    m1, m2 = SA.tex_material("FeedBag_%s" % name, cloth_png, rough=0.85), SA.tex_material("FeedBag_%s_Trim" % name, second_png, rough=0.8)
    for o, m in ((front, m1), (back, m1), (tf, m2), (tb, m2), *((p, m2) for p in pieces)):
        o.data.materials.clear()
        o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    bag_o = join("Bag", [front, back])
    weld_normals(bag_o)
    strip_o = join("Strip", [tf, tb])
    weld_normals(strip_o)
    strip_o.data.set_sharp_from_angle(angle=math.radians(50))
    out = [bag_o, join("Top", [strip_o, pieces[3]]), join("Trim", [pieces[0], pieces[1]]), pieces[2]]
    out[3].name = out[3].data.name = "Feed"
    return SA.export_asset("FeedBag_" + name, out, OUT_DIR)


def pack(o, top_):
    """UVs for the small things, in the part of the texture below top_."""
    SA.select_only(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    # packed into a square drawn wide, so that squeezing it into the band leaves it true
    uv = o.data.uv_layers.active
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = o.data.uv_layers.active
    for d in uv.data:
        d.uv = (d.uv[0], d.uv[1] / top_)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=False, margin_method="FRACTION", margin=0.003, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = o.data.uv_layers.active
    for d in uv.data:
        d.uv = (d.uv[0], d.uv[1] * top_)


def bake(o, size):
    """Bakes the painted materials. Returns rows from the top, 0..1, sRGB."""
    img = bpy.data.images.new("small", size, size, alpha=False)
    img.colorspace_settings.name = "sRGB"
    for m in o.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.cycles.samples = 12
    sc.render.threads_mode = "AUTO"
    sc.render.bake.margin = 4
    sc.render.bake.margin_type = "EXTEND"
    SA.select_only(o)
    bpy.ops.object.bake(type="EMIT")
    a = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, :3].copy()
    bpy.data.images.remove(img)
    return a


def split(o, n):
    import bmesh
    out = []
    for i in range(n):
        me = o.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        tag = bm.faces.layers.int["part"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] != i], context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.attributes.remove(me.attributes["part"])
        out.append(SA.link_obj(bpy.data.objects.new("Part%d" % i, me)))
    bpy.data.objects.remove(o)
    return out


# ---------------------------------------------------------------------------
# Checks and previews
# ---------------------------------------------------------------------------

def verify(names):
    bad = []
    for name in names:
        SA.clear_scene()
        objs = F.load("FeedBag_" + name)
        if set(objs) != {"Bag", "Top", "Feed", "Trim"}:
            bad.append("%s: objects are %s" % (name, sorted(objs)))
            continue
        tris = {n: SA.tri_count(o) for n, o in objs.items()}
        box = {n: F.bounds(o) for n, o in objs.items()}
        lo, hi = [min(b[0][i] for b in box.values()) for i in range(3)], [max(b[1][i] for b in box.values()) for i in range(3)]
        print("%-10s %d triangles %s, %d KB, x %.3f..%.3f, front %.3f, back %.3f, height %.3f" % (
            name, sum(tris.values()), tris, os.path.getsize(os.path.join(OUT_DIR, "FeedBag_%s.glb" % name)) // 1024, lo[0], hi[0], lo[1], hi[1], hi[2] - lo[2]))
        if abs(hi[2] - 2.5) > 0.01 or abs(lo[2]) > 0.01:
            bad.append("%s: runs %.3f..%.3f, want 0..2.5" % (name, lo[2], hi[2]))
        xs = [abs((o.matrix_world @ v.co).x) for n, o in objs.items() if n != "Top" for v in o.data.vertices if GRIP[0] <= (o.matrix_world @ v.co).z <= GRIP[1]]
        if abs(2 * max(xs) - GRIP_WIDTH) > 0.012:
            bad.append("%s: %.3f wide where the hands go, want %.3f" % (name, 2 * max(xs), GRIP_WIDTH))
        o = objs["Bag"]
        me = o.data
        uv = me.uv_layers.active.data
        px = []
        for p in me.polygons:
            c = o.matrix_world @ p.center
            if 0.5 < c.z < 1.6 and abs(c.x) < 0.6:
                a, b_, c_ = (Vector(uv[i].uv) for i in p.loop_indices)
                px.append(ART.SIZE * math.sqrt(abs((b_ - a).cross(c_ - a)) / 2 / p.area))
        print("           label: %.0f pixels per stud" % (sum(px) / len(px)))
        if sum(tris.values()) > 6500:
            bad.append("%s: %d triangles" % (name, sum(tris.values())))
    print("\n".join(["PROBLEMS"] + bad) if bad else "all checks passed")
    return not bad


def preview_lineup(names, path, folder=None, res=(2400, 1150)):
    F.scene(res, 32)
    if folder:
        F.OUT_DIR, keep = folder, F.OUT_DIR
    for i, r in enumerate(names):
        x = (i - (len(names) - 1) / 2) * 2.15
        F.show("FeedBag_" + r, Matrix.Translation((x, 1.9, 0)) @ Matrix.Rotation(0.0, 4, "Z"))
        F.show("FeedBag_" + r, Matrix.Translation((x, -1.2, 0)), hide=("Top",))
    if folder:
        F.OUT_DIR = keep
    away = 1.0 if len(names) <= 6 else len(names) / 6
    SA.render(path, (0, -15.2 * away, 7.4 * away), (0, 0.1, 1.0), 37 if len(names) > 3 else 62)


def preview_closeup(name, path):
    F.scene((1500, 1100), 48)
    F.show("FeedBag_" + name, Matrix.Translation((-1.15, 0, 0)) @ Matrix.Rotation(0.25, 4, "Z"))
    F.show("FeedBag_" + name, Matrix.Translation((1.15, 0, 0)) @ Matrix.Rotation(-0.3, 4, "Z"), hide=("Top",))
    SA.render(path, (0, -6.4, 3.7), (0, 0, 1.2), 42)


def main():
    args = sys.argv[1:]
    names = args[args.index("--only") + 1].split(",") if "--only" in args else RARITIES
    if "--no-export" not in args:
        for n in names:
            print("exported", build(n), flush=True)
    ok = "--no-verify" in args or verify(names)
    if "--no-preview" not in args:
        for n in names:
            preview_closeup(n, os.path.join(SA.PREV, "feed_bag_%s.png" % n.lower()))
        preview_lineup(names, os.path.join(SA.PREV, "feed_bags.png"))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
