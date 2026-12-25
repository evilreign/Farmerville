"""The spirit tree of the Garden Crate: a sculpted trunk whose face is folds of its own bark, baked onto a light mesh.

    PYTHONPATH=/tmp/sculptlibs python assets/blender/spirit_tree.py --look willow --clay     the sculpt alone, quickly
    PYTHONPATH=/tmp/sculptlibs python assets/blender/spirit_tree.py --look willow            all of it, with pictures

sculpt.py says what it needs. The front is -Y and 1 m is 1 stud, as in the other packs (docs/CRATES.md).
"""
import math
import os
import pickle
import random
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sculpt as S  # noqa: E402
import spirit_leaves  # noqa: E402

TAU = math.tau
OUT = "/tmp/spirit"
os.makedirs(OUT, exist_ok=True)
CLAY = "--clay" in sys.argv


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


# What sets the looks apart. Colours of the bark run from the bottom of a crack to the top of a ridge.
LOOKS = {
    # a weeping tree, its blossom hanging to the ground like hair
    "willow": dict(seed=3, strands=7, twist=1.5, height=9.0, girth=1.0, lean=0.35, face=dict(eye=(0.72, 5.72), tilt=8, open=(0.46, 0.25), mouth=0.46, beard=1.6, nose=0.72), rise=(2.4, 3.6), reach=(4.4, 5.5),
                   bark=((0, (20, 16, 28)), (0.3, (58, 46, 66)), (0.62, (112, 92, 110)), (0.85, (156, 134, 142)), (1, (200, 178, 178))),
                   moss=((46, 84, 62), (120, 170, 104)), glow=(96, 255, 224),
                   leaves=dict(kind="blossom", strand=((92, 62, 168), (150, 112, 226), (206, 176, 250), (236, 226, 255)), clump=((58, 40, 120), (112, 82, 190), (168, 134, 236), (220, 200, 255)), heart=(200, 255, 240)),
                   pads=(2.5, 1.35), domes=(((0, 0.2, 15.6), (4.6, 4.6, 2.6)), ((0, 0.4, 13.6), (5.6, 5.4, 1.6))), hang=120, fall=(3.2, 7.6), petals=(214, 190, 255)),
    # an ancient pale tree that carries its leaves in layers, like a cloud pine
    "elder": dict(seed=12, strands=6, twist=2.3, height=8.6, girth=1.06, lean=0.75, face=dict(eye=(0.74, 5.62), tilt=14, open=(0.48, 0.23), mouth=0.54, beard=2.3, nose=0.84), rise=(1.4, 5.0), reach=(4.8, 5.6),
                  bark=((0, (34, 40, 52)), (0.3, (92, 98, 108)), (0.6, (158, 162, 162)), (0.85, (206, 206, 198)), (1, (240, 236, 224))),
                  moss=((30, 92, 84), (104, 190, 150)), glow=(84, 236, 255),
                  leaves=dict(kind="leaf", strand=((14, 84, 96), (30, 150, 150), (92, 220, 200), (200, 255, 236)), clump=((8, 58, 78), (22, 120, 128), (70, 196, 184), (190, 255, 232)), heart=(255, 255, 255)),
                  pads=(2.5, 1.0), domes=(((0.5, 0.2, 16.9), (3.5, 3.5, 1.7)),), hang=44, fall=(1.6, 3.6), petals=(170, 255, 236)),
    # dark wood with gold in its cracks under a cloud of pink blossom
    "ember": dict(seed=7, strands=8, twist=1.1, height=8.6, girth=1.0, lean=0.5, face=dict(eye=(0.7, 5.6), tilt=4, open=(0.46, 0.27), mouth=0.42, beard=1.3, nose=0.66), rise=(2.8, 4.4), reach=(4.4, 5.4),
                  bark=((0, (16, 10, 12)), (0.3, (50, 32, 30)), (0.62, (98, 66, 54)), (0.85, (140, 100, 80)), (1, (184, 142, 114))),
                  moss=((66, 84, 36), (150, 172, 82)), glow=(255, 196, 84),
                  leaves=dict(kind="cherry", strand=((150, 44, 92), (226, 96, 140), (252, 164, 190), (255, 226, 232)), clump=((112, 30, 76), (206, 78, 126), (248, 150, 182), (255, 226, 234)), heart=(255, 214, 110)),
                  pads=(2.6, 1.7), domes=(((0, 0.2, 15.6), (4.8, 4.8, 3.0)), ((0, 0.4, 13.4), (5.2, 5.2, 1.7))), hang=56, fall=(1.4, 3.8), petals=(255, 206, 220)),
}


# ---------------------------------------------------------------------------
# The sculpt
# ---------------------------------------------------------------------------
def polar(r, a, z, c=(0, 0)):
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z)


def sway(L, z):
    """Where the middle of the trunk is at a height."""
    return L["lean"] * math.sin(0.55 * z - 0.6), 0.25 * L["lean"] * math.sin(0.5 * z)


def strand_lines(L):
    rng = random.Random(L["seed"])
    n, H, g = L["strands"], L["height"], L["girth"]
    out = []
    for i in range(n):
        a = -math.pi / 2 + TAU * (i + 0.5) / n + rng.uniform(-0.1, 0.1)
        far = rng.uniform(5.4, 6.9)
        w = rng.choice((-1, 1)) * rng.uniform(0.18, 0.34)
        tw = L["twist"]
        k = rng.uniform(0.85, 1.12)
        hump = rng.uniform(0.0, 0.5)
        limb = rng.uniform(*L["reach"])
        top = H + rng.uniform(*L["rise"])
        pts = [polar(far, a - w, 0.0), polar(far * 0.8, a - w * 0.2, 0.12), polar(far * 0.6, a + w * 0.5, 0.3 + hump), polar(2.55 * g, a, 0.85), polar(1.75 * g, a + 0.08 * tw, 1.9, sway(L, 1.9)),
               polar(1.22 * g, a + 0.26 * tw, 3.7, sway(L, 3.7)), polar(1.0 * g, a + 0.5 * tw, 5.6, sway(L, 5.6)), polar(1.02 * g, a + 0.72 * tw, 7.4, sway(L, 7.4)), polar(1.6 * g, a + 0.9 * tw, H, sway(L, H)),
               polar(limb * 0.55, a + tw + w * 0.5, H + 1.5), polar(limb * 0.8, a + tw + w, H + 2.3 + hump), polar(limb, a + tw + w * 0.6, top)]
        rad = [0.05, 0.17, 0.33, 0.62, 0.8, 0.8, 0.76, 0.68, 0.58, 0.4, 0.25, 0.09]
        out.append((pts, [r * k * g for r in rad], a, w))
    return out


def sculpt(L):
    rng = random.Random(L["seed"] + 1)
    c = S.Clay((-7.4, -7.4, -0.5), (7.4, 7.4, L["height"] + 5.4), 0.075 if CLAY else 0.065)
    c.tube([(*sway(L, z), z) for z in (0.6, 2, 4, 6, 8, L["height"])], [1.5, 1.25, 1.05, 0.95, 0.9, 0.8], 0.3, bark=False)
    lines = strand_lines(L)
    for pts, rad, a, w in lines:
        c.tube(pts, rad, 0.17, n=70)
        for q, (at, side) in enumerate(((2, 1), (1, -1), (2.6, -1))):     # rootlets
            i = int(at)
            p = np.array(pts[i]) * (1 - at + i) + np.array(pts[min(i + 1, 11)]) * (at - i)
            b = math.atan2(p[1], p[0]) + side * rng.uniform(0.35, 0.6)
            r0 = math.hypot(p[0], p[1])
            far = min(r0 + rng.uniform(1.3, 2.4), 7.0)
            c.tube([p, polar((r0 + far) / 2, (b + math.atan2(p[1], p[0])) / 2, p[2] * 0.55), polar(far, b, 0.0)], [0.24, 0.16, 0.04], 0.14, n=14)
        for q in range(2):                                         # boughs that split off the limb
            i = 9 + q
            p = np.array(pts[i])
            b = math.atan2(p[1], p[0]) + (1 if q else -1) * rng.uniform(0.4, 0.7)
            r0 = math.hypot(p[0], p[1])
            c.tube([p, polar(r0 + 0.9, (b + math.atan2(p[1], p[0])) / 2, p[2] + 0.55), polar(min(r0 + 2.1, 6.6), b, p[2] + rng.uniform(0.9, 1.7))], [0.26, 0.17, 0.05], 0.14, n=14)
    for q in range(5):                                             # thin roots that wind about the trunk
        a = rng.uniform(0, TAU)
        d = rng.choice((-1, 1))
        z0, z1 = rng.uniform(0.6, 1.6), rng.uniform(6.5, 9.0)
        pts = []
        for i in range(8):
            z = z0 + (z1 - z0) * i / 7
            r = np.interp(z, (0.6, 1.9, 3.7, 5.6, 7.4, 9.3), (3.1, 2.35, 1.92, 1.68, 1.62, 1.95)) * L["girth"]
            pts.append(polar(r, a + d * 0.36 * i, z, sway(L, z)))
        c.tube(pts, [0.2, 0.17, 0.14, 0.12, 0.11, 0.09, 0.05], 0.1)
    face(c, L)
    c.cracks = cracks(L, lines)
    for P, R in c.cracks:
        c.tube(P, R * 1.5 + 0.012, 0.06, dig=True, n=len(P))
    return c


def cracks(L, lines):
    """Where light shows through the bark: broken lines that climb the roots and the trunk. [(points, radii)]"""
    rng = random.Random(L["seed"] + 5)
    out = []
    for pts, rad, a, w in lines:
        n = 150
        P, R = S.through(pts, n), S.along(rad, n)
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        axis = np.stack([np.array(sway(L, z)) for z in P[:, 2]])
        side = np.concatenate([P[:, :2] - axis, np.zeros((n, 1))], 1)
        side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-6
        up = np.clip(1 - P[:, 2:3] / 2.2, 0, 1)                    # outwards on the trunk, upwards on the roots
        out_ = side * (1 - up) + np.array([0, 0, 1.0]) * up
        out_ -= T * (out_ * T).sum(1, keepdims=True)
        out_ /= np.linalg.norm(out_, axis=1, keepdims=True)
        across = np.cross(T, out_)
        for k in range(2):
            i = rng.randint(14, 24) + 12 * k
            phase = rng.uniform(0, 9)
            base = (-0.45, 0.5)[k]
            while i < 122:
                m = rng.randint(16, 34)
                j = np.arange(i, min(i + m, 128))
                if len(j) < 9:
                    break
                turn = base + 0.55 * np.sin(j * 0.16 + phase) + 0.13 * np.sin(j * 0.9 + phase * 2) + 0.09 * np.sin(j * 2.1)
                Q = P[j] + (out_[j] * np.cos(turn)[:, None] + across[j] * np.sin(turn)[:, None]) * (R[j] * 0.985)[:, None]
                f = np.linspace(0, 1, len(j))
                q = (0.062 * np.sin(math.pi * f) ** 0.6 + 0.004) * (0.75 + 0.35 * np.sin(j * 0.7 + phase))
                if not (np.abs(Q[:, 0] - sway(L, 5)[0]) < 2.0)[(Q[:, 1] < -0.9) & (Q[:, 2] > 2.9) & (Q[:, 2] < 8.2)].any():
                    out.append((Q, np.maximum(q, 0.004)))
                i += m + rng.randint(3, 9)
    return out


def face(c, L):
    """Brow, nose and mouth are folds in the wood; the eyes are hollows under the brow. A calm old face, wider than it is stern."""
    f = L["face"]
    F = lambda x, y, z: (sway(L, z)[0] + x, sway(L, z)[1] + y, z)
    ex, ez = f["eye"]
    w, h = f["open"]
    c.lump(F(0, -0.95, 5.2), (1.3, 0.95, 2.1), blend=0.5)
    for q in (-1, 1):
        # the brow: out of the nose, over the eye, then up and back into the trunk
        c.tube([F(q * 0.1, -1.98, ez - 0.4), F(q * 0.17, -2.1, ez + 0.12), F(q * 0.42, -2.14, ez + 0.46), F(q * (ex + 0.1), -2.02, ez + 0.6), F(q * (ex + 0.62), -1.66, ez + 0.72), F(q * (ex + 0.82), -1.15, ez + 1.3), F(q * (ex + 0.66), -0.72, ez + 2.4)],
               [0.1, 0.16, 0.24, 0.29, 0.29, 0.25, 0.1], 0.18)
        # the cheek: out of the trunk beside the eye, in towards the mouth, then down into the feet
        c.tube([F(q * (ex + 0.72), -0.6, ez + 0.95), F(q * (ex + 0.8), -1.2, ez + 0.05), F(q * (ex + 0.56), -1.58, ez - 0.75), F(q * (ex + 0.14), -1.72, ez - 1.5), F(q * (ex + 0.0), -1.7, ez - 2.3), F(q * (ex + 0.25), -1.72, ez - 3.3), F(q * (ex + 0.5), -2.1, ez - 4.3)],
               [0.12, 0.28, 0.32, 0.26, 0.23, 0.2, 0.06], 0.22)
        # finer ones above, rising into the trunk like combed hair
        for k, (dx, r) in enumerate(((0.1, 0.13), (0.42, 0.13), (0.85, 0.14))):
            c.tube([F(q * (dx + 0.02), -2.0 + 0.08 * k, ez + 0.42 + 0.14 * k), F(q * (dx + 0.12), -1.9 + 0.1 * k, ez + 1.15), F(q * (dx + 0.22), -1.6 + 0.2 * k, ez + 2.0), F(q * (dx + 0.3), -1.0 + 0.2 * k, ez + 3.1)], [0.05, r, r, 0.04], 0.13)
        c.lump(F(q * ex, -2.0, ez), (w, 0.62, h), (0, q * f["tilt"], 0), 0.14, dig=True)
        # the fold under the eye, and a soft cheek
        c.tube([F(q * (ex + w * 0.75), -1.56, ez - h * 0.65 - 0.06 * f["tilt"] / 10), F(q * (ex + 0.05), -1.92, ez - h * 1.3), F(q * (ex - w * 0.85), -1.88, ez - h * 0.75)], [0.05, 0.085, 0.05], 0.09)
        c.lump(F(q * (ex + 0.12), -1.62, ez - 0.95), (0.42, 0.34, 0.42), blend=0.3)
    n = f["nose"]
    c.tube([F(0, -1.95, ez + 0.3), F(0, -2.1, ez - 0.1), F(0, -2.24, ez - n * 0.7), F(0, -2.2, ez - n)], [0.13, 0.13, 0.17, 0.13], 0.16)
    for q in (-1, 1):
        c.lump(F(q * 0.15, -2.1, ez - n * 0.95), (0.12, 0.15, 0.09), blend=0.1)
    m, mz = f["mouth"], ez - n - 0.62                              # a long crease between two folds, turned up at its ends
    c.tube([F(-m, -1.8, mz + 0.2), F(-m * 0.5, -1.98, mz + 0.12), F(0, -2.04, mz + 0.13), F(m * 0.5, -1.98, mz + 0.12), F(m, -1.8, mz + 0.2)], [0.05, 0.085, 0.07, 0.085, 0.05], 0.13)
    c.tube([F(-m * 0.8, -1.82, mz - 0.06), F(-m * 0.4, -1.98, mz - 0.17), F(0, -2.03, mz - 0.2), F(m * 0.4, -1.98, mz - 0.17), F(m * 0.8, -1.82, mz - 0.06)], [0.05, 0.08, 0.09, 0.08, 0.05], 0.13)
    c.tube([F(-m * 1.12, -1.9, mz + 0.17), F(-m * 0.55, -2.09, mz), F(0, -2.14, mz - 0.04), F(m * 0.55, -2.09, mz), F(m * 1.12, -1.9, mz + 0.17)], [0.02, 0.045, 0.055, 0.045, 0.02], 0.05, dig=True)
    rng = random.Random(9)
    for i in range(11):                                            # a beard of roots, running down into the feet
        x = -0.75 + 1.5 * i / 10
        L_ = f["beard"] * (1.25 - 0.75 * abs(x)) + rng.uniform(-0.3, 0.3)
        z = mz - 0.38 + 0.25 * abs(x)
        c.tube([F(x * 0.75, -1.84 + 0.3 * x * x, z), F(x * 1.0 + rng.uniform(-0.1, 0.1), -2.06 + 0.25 * x * x - 0.1 * L_ - 0.07 * (i % 2), z - L_ * 0.45), F(x * 0.8 + rng.uniform(-0.25, 0.25), -2.1 - 0.16 * L_ + 0.2 * abs(x), z - L_)], [0.12, 0.13, 0.03], 0.06)


def lids(L):
    """The closed eyes: two lids with a fold and a seam, in front of the hollows. [(side, verts, faces)]"""
    f = L["face"]
    x0, y0 = sway(L, L["face"]["eye"][1])
    ex, ez = f["eye"]
    w, h = f["open"]
    out = []
    for q in (-1, 1):
        at = np.array((x0 + q * ex, y0 - 1.64, ez))
        c = S.Clay(at - 0.95, at + 0.95, 0.025)
        turn = (0, q * f["tilt"], 0)
        c.lump(at, (w * 1.1, 0.34, h * 1.22), turn, 0.05)
        t = math.radians(q * f["tilt"])
        G = lambda x, y, z: (at[0] + x * math.cos(t) + z * math.sin(t), at[1] + y, at[2] - x * math.sin(t) + z * math.cos(t))
        arc = lambda k, y, r: [G(w * u, -0.34 * math.sqrt(max(1 - (u / 1.1) ** 2 - (k(u) / 1.22) ** 2, 0.0)) + y, h * k(u)) for u in (-0.95, -0.6, -0.25, 0.1, 0.45, 0.7, 0.95)]
        c.tube(arc(lambda u: -0.55 + 0.35 * u * u, 0.0, 0), [0.012, 0.03, 0.036, 0.036, 0.03, 0.012], 0.03, dig=True)    # the seam
        c.tube(arc(lambda u: 0.45 - 0.4 * u * u, 0.0, 0), [0.01, 0.024, 0.026, 0.024, 0.01], 0.03, dig=True)              # the fold
        out.append((q, *c.mesh()))
    return out


def bark(o, limbs, L, cracks=(), fine=1.0):
    """Cuts the bark into the smooth sculpt and paints it."""
    P, N = S.co(o), S.eased(o, S.normals(o), 6)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    s, cx, sx, gap, who = S.limb_frame(P, limbs)
    f = L.get("face")                                             # an ordinary tree has none
    facing = np.zeros(len(P), np.float32) if not f else np.exp(-(((P[:, 0] - sway(L, 5.4)[0]) / 1.5) ** 2 + ((P[:, 2] - 5.1) / 1.9) ** 2) ** 2) * S.smooth(-P[:, 1], 0.9, 1.5)
    warp = 0.35 * S.noise(P * 0.9, 5)
    q = np.stack([cx * 2.6 + warp, sx * 2.6 + warp, s * 0.42 + who * 3.1], 1)
    big = S.ridges(q, 3, 11)
    small = S.ridges(np.stack([cx * 7 + warp * 2, sx * 7, s * 1.3], 1), 2, 23)
    grit = S.fbm(P * 11, 3, 41)
    r = np.sqrt(cx * cx + sx * sx)
    deep = S.smooth(r, 0.03, 0.42) * (1 - 0.4 * facing)
    grain = S.ridges(np.stack([P[:, 0] * 4.2 + warp * 1.6 + 0.5 * np.sin(P[:, 2] * 1.3), P[:, 1] * 2.0, P[:, 2] * 0.55 + 0.5 * np.abs(P[:, 0])], 1), 3, 57)
    h = facing * (grain - 0.6) * 0.1 + (big - 0.62) * 0.21 * deep + (small - 0.6) * (0.055 + 0.0 * deep) * S.smooth(r, 0.02, 0.35) * (1 - 0.35 * facing) + grit * 0.012
    near = np.full(len(P), 9.0, np.float32)
    if len(cracks):
        from scipy.spatial import cKDTree
        near = cKDTree(np.concatenate([S.through(c[0], len(c[0]) * 6) for c in cracks])).query(P, workers=4)[0].astype(np.float32)
    h *= S.smooth(near, 0.06, 0.24) * fine * (0.12 + 0.88 * S.smooth(gap, 0.02, 0.22))      # calm where two limbs meet, or they tear
    S.set_co(o, P + N * h[:, None])
    N2 = S.normals(o)
    calm = 0.3 + 0.7 * S.smooth(gap, 0.02, 0.22)
    t = 0.12 + 0.55 * (0.55 + (big - 0.55) * calm) * (0.5 + 0.5 * deep) + 0.28 * (0.6 + (small - 0.6) * calm) + 0.12 * grit
    t = t * (1 - 0.8 * facing) + 0.8 * facing * (0.2 + 0.62 * grain + 0.14 * grit) + 0.22 * (1 - S.smooth(r, 0.05, 0.35)) * (1 - facing)
    t = t * (1 - 0.45 * (1 - facing) * (1 - S.smooth(gap, 0.0, 0.3)))                # dark where two limbs meet
    tone = S.fbm(P * 0.55, 3, 77)
    col = S.ramp(np.clip(t + 0.1 * tone, 0, 1), *L["bark"])
    col *= (1 + 0.1 * np.stack([tone, 0 * tone, -tone], 1))
    # moss where it is flat, on the feet and in the shade
    up = S.smooth(N2[:, 2] + 0.45 * S.fbm(P * 1.6, 4, 91) - 0.05 * P[:, 2] * 0.6, 0.22, 0.6) * S.smooth(P[:, 2], 11.5, 7.5) * (1 - 0.85 * facing)
    m0, m1 = (np.array(c) / 255 for c in L["moss"])
    fuzz = np.clip(0.5 + 0.6 * S.fbm(P * 7, 3, 95) + 0.25 * small, 0, 1)[:, None]
    col = col * (1 - up[:, None]) + (m0 * (1 - fuzz) + m1 * fuzz) * up[:, None]
    S.set_co(o, S.co(o) + N2 * (up * (0.035 + 0.03 * fuzz[:, 0]))[:, None])
    # pale lichen
    li = S.smooth(S.noise(P * 3.1, 131) + 0.35 * S.noise(P * 12, 132), 0.6, 0.72) * (1 - up) * 0.3 * (1 - facing)
    col = col * (1 - li[:, None]) + np.array([0.62, 0.72, 0.66]) * li[:, None]
    g = np.array(L["glow"]) / 255                                  # charred beside the cracks, and lit by them
    col *= (1 - 0.55 * np.exp(-(near / 0.12) ** 2))[:, None]
    k = (0.95 * np.exp(-(near / 0.07) ** 2) + 0.07 * np.exp(-(near / 0.3) ** 2)).clip(0, 1)[:, None]
    col = col * (1 - k) + g * k
    # the hollows of the eyes shine from their depths
    well = np.zeros(len(P), np.float32)
    for q in (-1, 1) if f and len(cracks) else ():
        x, z = P[:, 0] - sway(L, f["eye"][1])[0] - q * f["eye"][0], P[:, 2] - f["eye"][1]
        t_ = math.radians(q * f["tilt"])
        u, v = (x * math.cos(t_) - z * math.sin(t_)) / f["open"][0], (x * math.sin(t_) + z * math.cos(t_)) / f["open"][1]
        y_ = sway(L, f["eye"][1])[1]
        well += np.exp(-1.5 * (u * u + v * v) ** 1.3) * S.smooth(P[:, 1], y_ - 1.95, y_ - 1.6) * (P[:, 1] < 0)
    k = (well * 1.15).clip(0, 1)[:, None]
    col = col * (1 - k) + (g * 0.9 + 0.1) * k
    col = np.where(col <= 0.04045, col / 12.92, ((np.clip(col, 0, 1) + 0.055) / 1.055) ** 2.4)      # painted values are linear
    S.paint(o, col.astype(np.float32))
    core = np.exp(-(near / 0.062) ** 2) + 0.1 * np.exp(-(near / 0.2) ** 2)
    core = np.maximum(core, well * 0.34)
    S.paint(o, np.repeat(core[:, None], 3, 1).clip(0, 1).astype(np.float32), "glow")


def ground_cut(o):
    P = S.co(o)
    P[:, 2] = np.maximum(P[:, 2], 0)
    S.set_co(o, P)


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------
def stage(res, night=False, samples=24):
    import small_assets as SA
    for o in list(bpy.data.objects):
        if o.name.startswith(("Sun", "Ground")):
            bpy.data.objects.remove(o)
    SA.setup_preview_scene(res, samples)
    sc = bpy.context.scene
    sc.render.threads = 4
    if night:
        tree = sc.world.node_tree
        sky, sun = tree.nodes["Background"], next(o for o in bpy.data.objects if o.name.startswith("Sun")).data
        for l in list(sky.inputs["Color"].links):
            tree.links.remove(l)
        sky.inputs["Color"].default_value, sky.inputs["Strength"].default_value = (0.07, 0.10, 0.28, 1), 0.5
        sun.energy, sun.color = 0.45, (0.55, 0.68, 1)
    next(o for o in bpy.data.objects if o.name.startswith("Sun")).rotation_euler = (math.radians(62), 0, math.radians(-24))


def shot(name, eye, target, lens):
    import small_assets as SA
    SA.render(os.path.join(OUT, name + ".png"), eye, target, lens)


# ---------------------------------------------------------------------------
# The parts the game gets
# ---------------------------------------------------------------------------
def neon(name, c, strength=2.2, alpha=1.0):
    import small_assets as SA
    m = bpy.data.materials.new(name)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = SA.srgb(c)
    p.inputs["Emission Color"].default_value = p.inputs["Base Color"].default_value
    p.inputs["Emission Strength"].default_value = strength
    p.inputs["Alpha"].default_value = alpha
    return m


def light_mesh(high, low, L, tris=19000, size=2048):
    """The sculpt as a mesh the game can carry, with all its detail in pictures. The face gets half as much picture again."""
    S.set_co(low, S.co(high)[:len(low.data.vertices)])
    low.name = "Trunk"
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    S.modify(low, "DECIMATE", ratio=min(100000 / len(low.data.polygons), 1))
    x0, y0 = sway(L, 5.4)
    for face_, share in ((True, 0.24), (False, 0.76)):              # the face keeps more of its shape
        low.data.polygons.foreach_set("select", np.zeros(len(low.data.polygons), bool))
        low.data.edges.foreach_set("select", np.zeros(len(low.data.edges), bool))
        P = S.co(low)
        now = (np.abs(P[:, 0] - x0) < 1.8) & (P[:, 1] < y0 - 0.8) & (P[:, 2] > 2.9) & (P[:, 2] < 7.4)
        low.data.vertices.foreach_set("select", now == face_)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="VERT")
        bpy.ops.object.mode_set(mode="OBJECT")
        count = sum(q.select for q in low.data.polygons)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.decimate(ratio=min(tris * share / max(count, 1), 1))
        bpy.ops.object.mode_set(mode="OBJECT")
        print("face" if face_ else "rest", count, "->", sum(q.select for q in low.data.polygons), flush=True)
    S.modify(low, "TRIANGULATE")
    me = low.data
    me.shade_smooth()
    x0 = sway(L, 5.4)[0]
    c = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("center", c)
    c = c.reshape(-1, 3)
    face_ = (np.abs(c[:, 0] - x0) < 1.75) & (c[:, 1] < -0.9) & (c[:, 2] > 3.1) & (c[:, 2] < 7.4)
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    for part in (face_, ~face_):
        me.polygons.foreach_set("select", part)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002)
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    uv[np.repeat(face_, 3)] *= 1.6
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    return low, S.bake(high, low, size)


class Cards:
    """Leaf cards: bent sheets that all take the light as if they were one soft shape."""
    def __init__(self):
        self.v, self.f, self.uv, self.n = [], [], [], []

    def sheet(self, grid, cell, normals):
        """grid[row][col] points, row 0 at the top of the picture."""
        rows, cols = len(grid), len(grid[0])
        b = len(self.v)
        u0, v0, u1, v1 = cell
        for i, row in enumerate(grid):
            for j, p in enumerate(row):
                self.v.append(tuple(p))
                self.uv.append((u0 + (u1 - u0) * j / (cols - 1), v1 + (v0 - v1) * i / (rows - 1)))
                self.n.append(tuple(normals[i][j]))
        for i in range(rows - 1):
            for j in range(cols - 1):
                a = b + i * cols + j
                self.f.append((a, a + cols, a + cols + 1, a + 1))

    def build(self, name, material):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.shade_smooth()
        layer = me.uv_layers.new(name="UVMap")
        for l in me.loops:
            layer.data[l.index].uv = self.uv[l.vertex_index]
        me.normals_split_custom_set_from_vertices(self.n)
        me.materials.append(material)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def unit(v):
    return np.asarray(v, float) / (np.linalg.norm(v) + 1e-9)


def crown(L):
    """[(the tops, the hanging strands)] as Cards."""
    import spirit_leaves as SL
    rng = random.Random(L["seed"] + 40)
    G = lambda a=0, b=1: rng.gauss(a, b)
    pads = [(np.array(c, float), np.array(r, float)) for c, r in L["domes"]]
    R, Z = L["pads"]
    for pts, rad, a, w in strand_lines(L):
        for at, k in ((11, 1.0), (9.6, 0.8)):
            p = np.array(pts[int(at)]) * (1 - at % 1) + np.array(pts[min(int(at) + 1, 11)]) * (at % 1)
            r = math.hypot(p[0], p[1])
            p[:2] *= min(1, (7.7 - R * k) / r) if r > 0.1 else 1
            if at < 11 and p[1] < -1 and abs(p[0]) < 2.4:
                continue                                           # keep the forehead clear
            pads.append((p + (0, 0, 0.35 + rng.uniform(-0.7, 0.9)), np.array((R * k, R * k, Z * k))))
    tops, falls = Cards(), Cards()
    for c, r in pads:
        area = r[0] * (r[0] + 1.4 * r[2])
        for layer, (k, share, cell) in enumerate(((0.62, 0.5, 2), (0.84, 0.85, 1), (1.0, 1.15, 0))):
            n = max(3, int(area * share))
            for i in range(n):
                z = 1 - 1.55 * (i + rng.random()) / n
                a = i * 2.39996 + layer + rng.uniform(-0.3, 0.3)
                d = np.array([math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z])
                at = c + d * r * k * rng.uniform(0.9, 1.04)
                out = unit(d / r)
                face_ = unit(out + np.array([G(0, 0.3), G(0, 0.3), G(0.15, 0.3)]))
                x = unit(np.cross(face_, unit((G(), G(), G()))))
                y = np.cross(face_, x)
                s = rng.uniform(1.0, 1.35) * (0.62 + 0.17 * r[0])
                cup = 0.28 * s
                q = 3 if (cell == 0 and rng.random() < 0.3) else cell
                soft = unit(out + (0, 0, 0.35))
                grid = [[at + (x * u + y * v) * s - face_ * cup * (u * u + v * v) for u in (-1, 0, 1)] for v in (1, 0, -1)]
                tops.sheet(grid, SL.CLUMPS[q], [[unit(soft + 0.35 * (x * u + y * v)) for u in (-1, 0, 1)] for v in (1, 0, -1)])
    lo, hi = L["fall"]
    for i in range(L["hang"]):
        c, r = pads[rng.randrange(len(L["domes"]), len(pads))] if rng.random() < 0.72 else pads[len(L["domes"]) - 1]
        a = rng.uniform(0, TAU)
        k = rng.uniform(0.45, 1.0)
        p = c + np.array((math.cos(a) * r[0] * k, math.sin(a) * r[1] * k, -r[2] * 0.25))
        ang = math.atan2(p[1], p[0])
        front = max(0.0, math.cos(ang + math.pi / 2))              # 1 straight in front of the face
        long_ = rng.uniform(lo, hi) * (1 - 0.74 * front ** 2.2) * (0.75 + 0.25 * k)
        if math.hypot(p[0], p[1]) < 2.8:
            long_ *= 0.4
        long_ = min(long_, p[2] - 0.7)
        wide = 0.34 + 0.075 * long_
        o_ = np.array((math.cos(ang), math.sin(ang), 0))
        drift = np.array((G(0, 0.12), G(0, 0.12), 0)) * long_ * 0.5
        cell = SL.STRANDS[rng.randrange(4)]
        t0 = rng.uniform(0, math.pi)
        for turn in (0, math.pi / 2):
            side = np.array((math.cos(t0 + turn), math.sin(t0 + turn), 0))
            rows = 6
            grid, nor = [], []
            for q in range(rows):
                f = q / (rows - 1)
                m = p + drift * f * f + o_ * 0.16 * math.sin(f * 3) - np.array((0, 0, long_ * f))
                grid.append([m - side * wide, m + side * wide])
                nor.append([unit(o_ + (0, 0, 0.25) - side * 0.4), unit(o_ + (0, 0, 0.25) + side * 0.4)])
            falls.sheet(grid, cell, nor)
    return tops, falls


def turned(profile, at, up=(0, 0, 1), n=10, squash=1.0):
    """A turned shape: profile of (radius, height)."""
    up = unit(up)
    x = unit(np.cross(up, (0.3, 1, 0.2)))
    y = np.cross(up, x)
    v = [np.asarray(at) + up * h + (x * math.cos(TAU * i / n) + y * math.sin(TAU * i / n)) * r for r, h in profile for i in range(n)]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(profile) - 1) for i in range(n)]
    return v, f


def joined(name, bits, material, smooth=True):
    V, F = [], []
    for v, f in bits:
        b = len(V)
        V += [tuple(p) for p in v]
        F += [tuple(i + b for i in q) for q in f]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    if smooth:
        me.shade_smooth()
    me.materials.append(material)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def mushrooms(high, L):
    """Little families on the roots and shelves up the trunk. (stems, caps, spots)"""
    rng = random.Random(L["seed"] + 60)
    P, N = S.co(high), S.normals(high)
    r = np.hypot(P[:, 0], P[:, 1])
    clear = ~((np.abs(P[:, 0]) < 2.1) & (P[:, 1] < 0) & (P[:, 2] > 2.6))
    feet = np.flatnonzero((N[:, 2] > 0.75) & (P[:, 2] > 0.12) & (P[:, 2] < 2.2) & (r < 5.4) & clear)
    side = np.flatnonzero((np.abs(N[:, 2]) < 0.45) & (P[:, 2] > 1.6) & (P[:, 2] < 8.5) & (r < 3) & clear & (P[:, 1] < 0.8))
    stems, caps, spots = [], [], []
    for pool, families, up in ((feet, 13, 1), (side, 9, 0)):
        for q in range(families):
            i = pool[rng.randrange(len(pool))]
            near = pool[np.linalg.norm(P[pool] - P[i], axis=1) < (0.55 if up else 0.7)]
            for k in range(rng.randint(3, 5) if up else rng.randint(2, 4)):
                j = near[rng.randrange(len(near))]
                s = rng.uniform(0.1, 0.2) * (1.4 if k == 0 else 1)
                if up:
                    h = s * rng.uniform(1.8, 3.0)
                    d = unit(np.array((0, 0, 1)) + 0.35 * N[j])
                    stems.append(turned([(s * 0.3, -0.05), (s * 0.2, h * 0.5), (s * 0.2, h)], P[j], d, 6))
                    caps.append(turned([(s * 0.12, h - s * 0.05), (s * 0.95, h - s * 0.12), (s, h + s * 0.08), (s * 0.78, h + s * 0.48), (s * 0.4, h + s * 0.74), (0.004, h + s * 0.82)], P[j], d, 10))
                else:
                    s *= 1.5
                    caps.append(turned([(s * 0.1, -s * 0.12), (s * 0.95, -s * 0.06), (s, s * 0.05), (s * 0.7, s * 0.26), (0.004, s * 0.34)], P[j] + N[j] * s * 0.35, unit(np.array((0, 0, 1)) + 0.2 * N[j]), 10))
                a = rng.uniform(0, TAU)
    return stems, caps


def wisp(at, s, heading, seed, tail=5.2):
    """A spirit: a bright heart in a veil of light that trails away behind it. (hearts, veils)"""
    rng = random.Random(seed)
    at = np.array(at, float)
    h = unit(heading)
    x = unit(np.cross(h, (0, 0, 1)))
    y = np.cross(x, h)
    path = lambda f, k=0.0: at - h * s * tail * f + (x * math.sin(f * 5 + k) + y * 0.7 * math.sin(f * 4.1 + 1.3 + k)) * s * 1.25 * f

    def ribbon(k, r0, f1, n=14, m=8):
        V, F = [], []
        for i in range(n + 1):
            f = i / n * f1
            c = path(f, k)
            r = r0 * (math.sqrt(max(1 - (1 - f / 0.12) ** 2, 0)) if f < 0.12 else (1 - (f - 0.12) / (f1 - 0.12)) ** 1.15) + 0.003
            c = c + h * r0 * 0.9 * (f < 0.12) * (1 - f / 0.12)
            V += [c + (x * math.cos(TAU * j / m) + y * math.sin(TAU * j / m)) * r for j in range(m)]
        for i in range(n):
            F += [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for j in range(m)]
        return V, F
    ball = lambda c, r: turned([(0.004, -r), (r * 0.7, -r * 0.7), (r, 0), (r * 0.7, r * 0.7), (0.004, r)], c, (0, 0, 1), 8)
    hearts = [ball(at - h * s * 0.2, s * 0.36)] + [ball(path(f, 0.4), s * q) for f, q in ((0.55, 0.09), (0.78, 0.07), (1.02, 0.05), (1.2, 0.035))]
    veils = [ribbon(0, s * 0.78, 0.62), ribbon(0.0, s * 0.55, 1.0), ribbon(1.5, s * 0.3, 0.85), ribbon(-1.4, s * 0.26, 0.75)]
    return hearts, veils


def eyes(L):
    """The bright heart of each eye; the hollow round it shines by the bark's glow picture."""
    f = L["face"]
    x0, y0 = sway(L, L["face"]["eye"][1])
    ex, ez = f["eye"]
    h = f["open"][1]
    bright = []
    for q in (-1, 1):
        c = np.array((x0 + q * ex, y0 - 1.52, ez))
        ball = lambda c, a, b, d: ([c + (a * math.cos(t) * math.cos(p), d * math.sin(t) * math.cos(p), b * math.sin(p)) for p in np.linspace(-1.55, 1.55, 9) for t in np.linspace(0, TAU, 16, False)],
                                   [(i * 16 + j, i * 16 + (j + 1) % 16, (i + 1) * 16 + (j + 1) % 16, (i + 1) * 16 + j) for i in range(8) for j in range(16)])
        bright.append(ball(c + (0, -0.05, 0.02), h * 0.42, h * 0.55, 0.07))
    return bright


def build(look, L):
    """The whole tree, as objects named after their parts."""
    c = sculpt(L)
    high = S.biggest(S.to_object("clay", *c.mesh()))
    S.modify(high, "SMOOTH", iterations=2, factor=0.5)
    low = S.finer(high, 2)
    S.modify(high, "SMOOTH", iterations=3, factor=0.5)
    light = c.open_(S.co(high), S.eased(high, S.normals(high), 3))
    S.paint(high, np.repeat(light[:, None], 3, 1), "shade")
    bark(high, c.limbs, L, c.cracks)
    ground_cut(high)
    path = os.path.join(OUT, look)
    low, (colour, normal, glow) = light_mesh(high, low, L)
    S.picture(colour, path + "_bark.png")
    S.picture(normal, path + "_bark_n.png")
    S.picture(glow, path + "_bark_glow.png")
    lid = []
    for q, v, f in lids(L):
        o = S.to_object("Lid", v, f)
        S.modify(o, "SMOOTH", iterations=2, factor=0.5)
        bark(o, c.limbs, L, (), 0.35)
        S.modify(o, "DECIMATE", ratio=0.5)
        o.data.materials.append(S.painted())
        o.data.shade_smooth()
        lid.append(o)
    stems, caps = mushrooms(high, L)
    bpy.data.objects.remove(high)
    leaves = spirit_leaves.sheet(L["leaves"], path)
    tops, falls = crown(L)
    print("tris", len(low.data.polygons), "leaves", len(tops.f) * 2, len(falls.f) * 2, flush=True)
    return dict(path=path, trunk=low, lids=lid, leaves=leaves, tops=tops, falls=falls, stems=stems, caps=caps)


def dress(look, L, parts, awake):
    """Puts the materials on, asleep or awake, and what only shows then."""
    for o in list(bpy.data.objects):
        if o.name.startswith("x_"):
            bpy.data.objects.remove(o)
    p = parts["path"]
    t = parts["trunk"].data.materials
    t.clear()
    t.append(S.textured("Bark", p + "_bark.png", p + "_bark_n.png", glow=p + "_bark_glow.png", shine=4.0 if awake else 0.7))
    leaf = S.textured("Leaves", parts["leaves"][0], alpha=True, glow=parts["leaves"][1], shine=0.9 if awake else 0.15)
    parts["tops"].build("x_Leaves", leaf)
    parts["falls"].build("x_Strands", leaf)
    g = L["glow"]
    pale = tuple(int(v + (255 - v) * 0.65) for v in g)
    joined("x_Stems", parts["stems"], neon("Stem", (226, 214, 196), 0.05))
    joined("x_Caps", parts["caps"], neon("Cap", tuple(int(v * 0.62) for v in g), 1.5 if awake else 0.5))
    bright = eyes(L)
    for o in parts["lids"]:
        o.hide_render = awake
    if awake:
        joined("x_Pupils", bright, neon("Pupils", pale, 2.2))
        rng = random.Random(4)
        hearts, veils = [], []
        for i in range(7):
            a = -math.pi / 2 + TAU * (i + 0.5) / 7
            r = rng.uniform(5.0, 6.6)
            q, v = wisp((r * math.cos(a), r * math.sin(a), rng.uniform(3.2, 9.5)), rng.uniform(0.3, 0.44), (-math.sin(a), math.cos(a), rng.uniform(0.1, 0.6)), i)
            hearts += q
            veils += v
        joined("x_Hearts", hearts, neon("Heart", pale, 6))
        joined("x_Veils", veils, neon("Veil", g, 0.9, 0.2))
        bits = []
        for i in range(150):                                       # petals on a rising swirl
            f = rng.random()
            a = f * 11 + rng.uniform(-0.5, 0.5) + (i % 3) * TAU / 3
            r = 4.6 + 2.2 * math.sin(f * 3.1) + rng.uniform(-0.6, 0.6)
            c = np.array((r * math.cos(a), r * math.sin(a), 0.5 + 13 * f))
            if c[1] < -4.6:
                continue
            x, n = unit((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))), unit((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
            y = unit(np.cross(n, x))
            s = rng.uniform(0.07, 0.14)
            bits.append(([c - x * s, c - y * s * 0.55, c + x * s, c + y * s * 0.55], [(0, 1, 2, 3)]))
        joined("x_Petals", bits, neon("Petal", L["petals"], 1.2), smooth=False)


def lamps(L, awake, night):
    for o in list(bpy.data.objects):
        if o.name.startswith("lamp"):
            bpy.data.objects.remove(o)
    k = (0.6 if awake else 0.3) * (1 if night else 0.35)
    x0 = sway(L, 5.4)[0]
    for i, (at, watts, c, size) in enumerate((((0, -0.5, 11.2), 900, L["glow"], 1.5), ((x0, -4.2, 5.0), 130, L["glow"], 0.6), ((0, -5.5, 1.6), 160, L["glow"], 1.0), ((0, 5, 4), 200, L["glow"], 1.0), ((5.5, -3, 9), 260, L["petals"], 1.0), ((-5.5, -3, 9), 260, L["petals"], 1.0))):
        d = bpy.data.lights.new("lamp%d" % i, "POINT")
        d.energy, d.color, d.shadow_soft_size = watts * k, [(v / 255) ** 2.2 for v in c], size
        o = bpy.data.objects.new("lamp%d" % i, d)
        o.location = at
        bpy.context.scene.collection.objects.link(o)


def bloomed(path, amount):
    """The soft shine round bright things that the game's own bloom gives."""
    from PIL import Image, ImageChops, ImageFilter
    im = Image.open(path).convert("RGB")
    w, h = im.size
    hot = im.resize((w // 4, h // 4), Image.BOX).point(lambda v: max(0, v - 165) * 255 // 90)
    for r, k in ((3, 0.5), (9, 0.4)):
        soft = hot.filter(ImageFilter.GaussianBlur(r)).resize((w, h), Image.BICUBIC).point(lambda v, k=k: int(v * k * amount))
        im = ImageChops.screen(im, soft)
    im.save(path)


def main():
    import time
    t0 = time.time()
    say = lambda *a: print("[%.0fs]" % (time.time() - t0), *a, flush=True)
    look = arg("--look", "willow")
    L = LOOKS[look]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not CLAY:
        kept = os.path.join(OUT, look + "_kept")
        if "--again" in sys.argv:                                  # the trunk of the last run, only the rest anew
            bpy.ops.wm.open_mainfile(filepath=kept + ".blend")
            with open(kept, "rb") as f:
                stems, caps = pickle.load(f)
            tops, falls = crown(L)
            parts = dict(path=os.path.join(OUT, look), trunk=bpy.data.objects["Trunk"], lids=[o for o in bpy.data.objects if o.name.startswith("Lid")], stems=stems, caps=caps,
                         tops=tops, falls=falls, leaves=spirit_leaves.sheet(L["leaves"], os.path.join(OUT, look)))
        else:
            parts = build(look, L)
            bpy.ops.wm.save_as_mainfile(filepath=kept + ".blend")
            with open(kept, "wb") as f:
                pickle.dump((parts["stems"], parts["caps"]), f)
        say("built")
        x0 = sway(L, 5.4)[0]
        quick = "--quick" in sys.argv
        for name, awake, night in (("day", False, False), ("night", True, True)):
            stage((750, 800) if quick else (960, 1024), night, 14 if quick else 20)
            dress(look, L, parts, awake)
            lamps(L, awake, night)
            shot("%s_%s" % (look, name), (-9, -33, 7.5), (0, 0, 9.0), 58)
            shot("%s_%s_face" % (look, name), (x0 - 2.6, -10.4, 5.2), (x0, 0, 5.4), 50)
            if night:
                for v in ("", "_face"):
                    bloomed(os.path.join(OUT, "%s_%s%s.png" % (look, name, v)), 0.9)
            say(name)
        return
    c = sculpt(L)
    say("clay")
    o = S.biggest(S.to_object("clay", *c.mesh()))
    S.modify(o, "SMOOTH", iterations=2, factor=0.5)
    S.modify(o, "SUBSURF", levels=1, subdivision_type="SIMPLE")
    S.modify(o, "SMOOTH", iterations=3, factor=0.5)
    say("mesh", len(o.data.vertices))
    bark(o, c.limbs, L, c.cracks)
    ground_cut(o)
    say("bark")
    if CLAY:
        o.data.materials.append(S.painted())
        stage((1500, 900), samples=16)
        o.location.x = -8
        d = o.copy()
        d.location.x, d.rotation_euler.z = 7.5, 2.4
        bpy.context.scene.collection.objects.link(d)
        shot("clay_" + look, (0, -40, 11), (0, 0, 6.2), 50)
        shot("clay_face_" + look, (-9.5, -11, 6.2), (-7.9, 0, 5.2), 50)
        say("pictures")


if __name__ == "__main__":
    main()
