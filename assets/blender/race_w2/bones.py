"""Tier 31: Tyrannocluck, a T. Rex fossil that got up again, and Bone Canyon, where it was dug out. Bones here are few and big."""
import math

import numpy as np
from mathutils import Matrix

import bird_common as bc
from bird_common import Part, SIDES, chain_w, const_w, mix, rgb, sd_ellipsoid, sd_roundbox, sd_roundcone, smax, smin, smoothstep, soft_ell
from race_bridge_looks import wall, wood
from race_chickens import RaceChicken, cone as spine, noise, path
from race_courses import TAU, V, along, lantern, ring, sign, sol, torus, vine
from race_courses2 import X90, Y90, ball
from race_w2.forge import crisp

PAINTS = {
    "bones_bone": sol((214, 194, 156), (252, 242, 214), 0.8), "bones_old": sol((176, 148, 112), (222, 198, 158), 0.8),
    "bones_tooth": sol((232, 210, 158), (255, 250, 226), 0.6), "bones_dark": sol((48, 36, 42), (78, 60, 64), 0.7), "bones_red": sol((164, 70, 48), (208, 108, 70), 0.8),
    "bones_pale": sol((206, 122, 80), (238, 166, 114), 0.8), "bones_deep": sol((128, 58, 44), (172, 88, 62), 0.8),
    "bones_tar": sol((36, 28, 38), (66, 52, 66), 0.5), "bones_tent": sol((206, 176, 122), (242, 220, 170), 0.7),
    "bones_sign": sol((120, 46, 38), (166, 74, 54), 0.7),
}
THEME = dict(rooster="Tyrannocluck", chicken="Tyrannocluck", size=2.3, boost="AMBER POWER!",
             hits=dict(bale="CHOMP!", hurdle="BONEHEAD!", mud="TAR-RIBLE!", roller="SHELL SHOCK!"),
             sign="BONE CANYON", signColor=(255, 226, 160), track=("Sandstone", ((148, 90, 72), (140, 84, 68))),
             infield=("Ground", (210, 138, 92)), glow=(255, 170, 36), tint=(196, 128, 96))
FACE = (1.02, 0.12, 0.0)
MATERIALS = dict(a=wood((214, 192, 152), (244, 228, 194)), b=wood((200, 176, 136), (232, 212, 174)), c=wood((186, 160, 122), (220, 198, 160)), beam=sol((118, 48, 42), (164, 76, 58), 0.8),
                 trim=sol((214, 194, 156), (252, 242, 214), 0.8), stone=wall((164, 70, 48), (214, 116, 76), (238, 176, 124), 0.55), block=sol((206, 122, 80), (238, 166, 114), 0.8),
                 rock=sol((164, 70, 48), (208, 108, 70), 0.8))
LINE_ROPE, SWING = "rope", ("rope", "rope")

BONE, AMBER = (rgb(190, 164, 122), rgb(246, 230, 192)), (rgb(240, 120, 14), rgb(255, 214, 80))


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Bird(RaceChicken):
    """Tyrannocluck: sixty-six million years in the ground, and up before the sun."""
    VARIANTS = ["Tyrannocluck"]
    TARGET_TRIS, TRIS = 6000, (2000, 8000)
    LO, HI = (-0.77, -1.5, -0.03), (0.77, 1.0, 2.45)
    IRIS = rgb(255, 176, 40)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    PAL = dict(base=rgb(70, 58, 82), light=rgb(112, 94, 124), deep=rgb(42, 34, 54), neck=rgb(86, 70, 98), edge=rgb(54, 44, 66),
               tail=rgb(70, 58, 82), leg=rgb(236, 218, 180), beak=rgb(255, 178, 52), comb=rgb(236, 218, 180))
    TAIL = [(0, -0.42, 1.12), (0, -0.67, 1.2), (0, -0.92, 1.36), (0, -1.1, 1.6), (0, -1.17, 1.92)]

    def paint(self, parts, P, N, variant, fp):
        self.parts = parts
        return super().paint(parts, P, N, variant, fp)

    def extras(self):
        w, out = const_w(Head=1), []

        def skull(P):                                       # worn low, as a helm: his own eyes look out under its brows
            q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
            d = sd_ellipsoid(q, (0, 0.32, 1.7), (0.195, 0.205, 0.175))
            d = smin(d, sd_roundbox(q, (0, 0.6, 1.768), (0.122, 0.25, 0.082), 0.055, bc.rot_x(-6)), 0.09)
            d = smin(d, sd_roundcone(q, (0.165, 0.29, 1.66), (0.15, 0.31, 1.45), 0.06, 0.04), 0.05)    # cheeks, behind the eyes
            d = smin(d, sd_roundcone(q, (0.125, 0.56, 1.775), (0.205, 0.33, 1.83), 0.05, 0.034), 0.025)   # brows
            return smax(d, np.minimum(1.685 - 0.05 * np.clip(q[:, 1] - 0.5, 0, 1) - q[:, 2], q[:, 1] - 0.37), 0.02)     # nothing low in front
        out.append(Part("skull", skull, 0.008, w, "bone", tau=0.008))
        for sx in (-1, 1):
            for y, L, r in ((0.7, 0.13, 0.042), (0.81, 0.15, 0.04)):
                out.append(Part("tooth", spine((sx * 0.1, y, 1.72), (sx * 0.106, y + 0.012, 1.72 - L), r, 0.01), 0.01, w, "tooth", tau=0.006))

        def ribs(P):                                        # three broad pairs, off one broad backbone
            T = self.torso_sdf(P)
            s = P[:, 1] + 0.3 * (P[:, 2] - 0.95)
            d = np.full(len(P), 9.0)
            for c, half in ((0.27, 0.05), (0.03, 0.056), (-0.2, 0.052)):
                d = np.minimum(d, np.abs(s - c) - half)
            d = smax(d, np.maximum(0.12 - np.abs(P[:, 0]), 0.96 - P[:, 2]) * 0.8, 0.02)                 # open at the breast
            d = smax(d, 0.74 - P[:, 2], 0.02)
            d = smin(d, smax(np.abs(P[:, 0]) - 0.06, np.maximum(1.05 - P[:, 2], P[:, 1] - 0.16), 0.02), 0.04)
            return smax(np.abs(T - 0.02) - 0.03, d, 0.025)
        back = lambda P: {"Hips": np.clip(0.5 - P[:, 1] / 0.35, 0, 1), "Chest": np.clip(0.5 + P[:, 1] / 0.35, 0, 1)}
        out.append(Part("ribs", ribs, 0.008, back, "bone", tau=0.008))
        for (y, z), L, b in (((-0.06, 1.26), 0.24, "Spine"),):      # one tall spine on the back
            out.append(Part("fin", spine((0, y, z - 0.02), (0, y - 0.1, z + L), 0.06, 0.03), 0.03, const_w(**{b: 1}), "bone", tau=0.01))
        for (y, z, r), b in (((0.15, 1.36, 0.075), "Neck2"), ((0.07, 1.17, 0.085), "Neck")):            # and two on the neck
            out.append(Part("nape", (lambda c, r: lambda P: sd_ellipsoid(P, c, (r, r * 0.85, r * 0.72), bc.rot_x(28)))((0, y, z), r), 0.015, const_w(**{b: 1}), "bone", tau=0.01))
        out.append(Part("heart", lambda P: sd_ellipsoid(P, (0, 0.44, 0.97), (0.085, 0.06, 0.1)), 0.0, const_w(Chest=1), "amber", tau=0.005))

        T = self.TAIL
        tw = chain_w(T, ["Tail1", "Tail1", "Tail2", "Tail2"], blend=0.4, start="Hips")
        out.append(Part("cord", path([(0, -0.3, 1.08)] + T, [0.17, 0.11, 0.075, 0.065, 0.055, 0.02]), 0.06, tw, "body"))
        for i in range(4):                                  # three great vertebrae and the tip
            a, b = np.array(T[i]), np.array(T[i + 1])
            d = (b - a) / np.linalg.norm(b - a)
            up = np.array((0, d[2], -d[1]))
            up = up if up[2] > 0 or up[1] < 0 else -up
            r, m = (0.175, 0.155, 0.135, 0.09)[i], (a + b) / 2 - 0.02 * d
            if i == 3:
                out.append(Part("tip", spine(tuple(a), tuple(b + 0.05 * d), 0.095, 0.015), 0.006, tw, "bone", tau=0.008))
                break

            def vertebra(P, m=m, d=d, up=up, r=r, i=i):
                q = P - m
                l, rad = q @ d, np.linalg.norm(q - np.outer(q @ d, d), axis=1)
                D = smax(np.abs(l) - 0.092, rad - r * (0.8 + 0.2 * smoothstep(0.0, 0.07, np.abs(l))), 0.025)
                D = smin(D, sd_roundcone(P, m, m + up * r * 2.0 - d * 0.03, r * 0.42, r * 0.24), 0.03)
                if i == 0:
                    return D
                q2 = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
                return smin(D, sd_roundcone(q2, m, m + np.array((r * 1.75, 0, 0)) - d * 0.03, r * 0.38, r * 0.22), 0.03)
            out.append(Part(f"vertebra{i}", vertebra, 0.006, tw, "bone", tau=0.008))
        for s, sx in SIDES.items():                         # the famous little arms
            u, lo = const_w(**{f"Wing{s}_Upper": 1}), const_w(**{f"Wing{s}_Lower": 1})
            S, E, H = (sx * 0.33, 0.1, 1.1), (sx * 0.435, -0.12, 0.99), (sx * 0.465, 0.14, 0.88)

            def limb(P, a, b, r):
                n = np.array((0, 0, r * 0.7))
                d = sd_roundcone(P, a, b, r, r)
                for p in (a, b):
                    for e in (-1, 1):
                        d = smin(d, sd_ellipsoid(P, np.array(p) + e * n, (r * 1.35,) * 3), 0.02)
                return d
            out.append(Part("arm" + s, (lambda S, E: lambda P: limb(P, S, E, 0.047))(S, E), 0.012, u, "limb", tau=0.01))
            out.append(Part("fore" + s, (lambda E, H: lambda P: limb(P, E, H, 0.04))(E, H), 0.01, lo, "limb", tau=0.01))
            for dx, dz in ((0.03, 0.045), (-0.02, -0.04)):
                out.append(Part("claw", path([H, (H[0] + sx * dx, 0.25, H[2] + dz), (H[0] + sx * dx * 0.6, 0.3, H[2] + dz - 0.09)], [0.04, 0.036, 0.012]), 0.01, lo, "amber", tau=0.008))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        dark = np.isin(region, ["body", "neck", "drum", "head"])
        col = mix(col, rgb(122, 92, 138), dark * 0.5 * smoothstep(0.2, 0.9, noise(P, 6, 11)))           # smoke
        warm = np.exp(-(np.linalg.norm(P - np.array((0, 0.44, 0.97)), axis=1) / 0.17) ** 2)             # lit by its own heart
        col = mix(col, rgb(255, 128, 30), dark * 0.85 * warm)
        for name, (c0, c1) in dict(bone=BONE, limb=BONE, tooth=(rgb(248, 226, 178), rgb(255, 252, 236)), amber=AMBER).items():
            col = mix(col, mix(c0, c1, smoothstep(-0.5, 0.8, N[:, 2])), crisp(self.parts, P, name, 0.0 if name == "limb" else 0.007))
        b = region == "bone"
        col = mix(col, rgb(184, 150, 108), b * 0.4 * smoothstep(0.3, 0.9, noise(P, 10, 5)))
        a = np.stack([np.abs(x), y, z], 1)                  # one window in the snout a side, and one nostril
        head = b * (y > 0.2) * (z > 1.6)
        col = mix(col, rgb(66, 46, 54), head * soft_ell(a, (0.14, 0.615, 1.79), (0.05, 0.06, 0.032), 0.12))
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def boulder(k, at, w, key, seed=0, h=0.62):
    """A cheap angular rock."""
    x, y, z = at
    rows = [(0.94, 0.0), (1.0, 0.3), (0.86, 0.72), (0.5, 1.0)]
    k.loft([[V(x + math.cos(TAU * j / 7 + seed) * w * 0.5 * q * (1 + 0.13 * math.sin(j * 2.4 + seed * 1.7 + i * 0.5)), y + math.sin(TAU * j / 7 + seed) * w * 0.46 * q * (1 + 0.13 * math.sin(j * 3.1 + seed + i * 0.6)),
             z + u * w * h * (1 + 0.1 * math.sin(j * 1.9 + seed) * (i > 1))) for j in range(7)] for i, (q, u) in enumerate(rows)], key)


def boulders(s, key, spots):
    for i, (x, y, w) in enumerate(spots):
        boulder(s.k, (x, y, 0), w, key, i * 1.3 + abs(x))


def femur(k, a, b, r, key="bones_bone"):
    a, b = V(*a), V(*b)
    d = (b - a).normalized()
    n = d.cross(V(0, 1, 0)).normalized()
    k.tube([a, a.lerp(b, 0.14), a.lerp(b, 0.5), a.lerp(b, 0.86), b], [r * 1.2, r, r * 0.84, r, r * 1.2], key, 8, caps=False)
    for p, e in ((a, -1), (b, 1)):
        for f in (-1, 1):
            ball(k, p + d * e * r * 0.5 + n * f * r * 0.9, r * 1.22, key, 8, 5)


def rex(s, M, q=1.0, key="bones_bone", jaw=0.0, eyes=True):
    """A T. Rex skull looking along M's -Y, its upper teeth's roots at z = 0, 3.3 long and 2.5 wide at q = 1. jaw: how far
    the lower one hangs open, None for none."""
    k, g = s.k, s.part("Glow")
    M = M @ Matrix.Diagonal((q, q, q, 1))

    def loft(rows, n=12, T=M):
        rings = []
        for f, w, z0, z1 in rows:
            pw = lambda v: math.copysign(abs(v) ** 0.72, v)
            rings.append([T @ V(pw(math.cos(TAU * i / n)) * w, -f, (z0 + z1) / 2 + pw(math.sin(TAU * i / n)) * (z1 - z0) / 2) for i in range(n)])
        k.loft(rings, key)
    loft(((-0.3, 0.6, 0.5, 1.6), (0.0, 1.15, 0.05, 2.0), (0.6, 1.27, -0.05, 2.1), (1.05, 1.05, 0.0, 1.98), (1.5, 0.82, 0.0, 1.62), (2.3, 0.8, -0.06, 1.5), (2.85, 0.68, 0.0, 1.3), (3.08, 0.42, 0.2, 1.0)))
    for e in (-1, 1):
        O = M @ Matrix.Translation((e * 0.92, -1.24, 1.2)) @ Matrix.Rotation(e * 0.55, 4, "Z") @ X90       # socket, its Z looks out
        k.lathe([(0.5, -0.15), (0.48, 0.1), (0.38, 0.12), (0.34, 0.0)], 12, key, M=O, caps=False)
        k.lathe([(0.42, 0.0), (0, 0.02)], 12, "bones_dark", M=O, caps=False)
        if eyes:
            ball(g, (0, 0, 0.04), 0.23, "r_glow", 8, 5, 1.0, O)
        vine(k, [M @ V(e * 0.5, -1.62, 1.5), M @ V(e * 0.98, -1.18, 1.86), M @ V(e * 1.3, -0.5, 2.0)], [0.12 * q, 0.24 * q, 0.1 * q], key, 6, 2)     # brow
        k.lathe([(0.27, -0.12), (0.27, 0.03), (0, 0.04)], 9, "bones_dark", M=M @ Matrix.Translation((e * 0.8, -1.95, 0.8)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y") @ Matrix.Diagonal((0.8, 1.3, 1, 1)))
        k.lathe([(0.1, -0.2), (0.1, 0.03), (0, 0.04)], 7, "bones_dark", M=M @ Matrix.Translation((e * 0.46, -2.93, 0.86)) @ Matrix.Rotation(e * 0.75, 4, "Z") @ X90 @ Matrix.Diagonal((1, 1.4, 1, 1)))
        for f, x, L, r in ((2.86, 0.3, 0.62, 0.17), (2.48, 0.64, 0.86, 0.2), (1.7, 0.7, 0.62, 0.18)):
            k.lathe([(r * q, 0), (r * 0.62 * q, L * 0.6 * q), (0, L * q)], 6, "bones_tooth", M=along(M @ V(e * x, -f, 0.08), M.to_3x3() @ V(0, -0.06, -1)))
    if jaw is not None:
        J = M @ Matrix.Translation((0, -0.35, 0.1)) @ Matrix.Rotation(jaw, 4, "X")
        loft(((-0.1, 1.05, -0.95, -0.1), (0.5, 1.05, -1.05, -0.45), (1.4, 0.76, -1.1, -0.62), (2.25, 0.62, -1.12, -0.6), (2.55, 0.4, -1.0, -0.66)), 10, J)
        for e in (-1, 1):
            for f, x in ((2.2, 0.42), (1.4, 0.56)):
                k.lathe([(0.15 * q, 0), (0.1 * q, 0.36 * q), (0, 0.6 * q)], 6, "bones_tooth", M=along(J @ V(e * x, -f, -0.7), J.to_3x3() @ V(0, -0.05, 1)))


def vertebra(k, M, r, L, key="bones_bone", n=12):
    """One bone of a spine: its axis along M's Z, its tall fin along M's Y."""
    k.lathe([(r * 0.9, 0), (r, L * 0.12), (r * 0.72, L * 0.5), (r, L * 0.88), (r * 0.9, L)], n, key, M=M)
    k.tube([M @ V(0, r * 0.5, L * 0.5), M @ V(0, r * 1.5, L * 0.5), M @ V(0, r * 2.1, L * 0.42)], [r * 0.4, r * 0.34, r * 0.24], key, 6)
    for e in (-1, 1):
        k.tube([M @ V(e * r * 0.5, 0, L * 0.5), M @ V(e * r * 1.6, r * 0.3, L * 0.5)], [r * 0.36, r * 0.2], key, 6)


def rib(k, pts, r, key="bones_bone", per=4):
    """A long curved bone: a knob where it began, a blunt point where it ends."""
    n = len(pts)
    vine(k, pts, [r * (1 - 0.72 * (i / (n - 1)) ** 1.3) for i in range(n)], key, 9, per)
    ball(k, pts[0], r * 1.25, key, 10, 6)


def ammonite(k, g, M, r, t, key="bones_pale", key2="bones_bone"):
    """A coiled shell lying in M's XY plane, seen from both sides; exactly round outside."""
    n = 14
    for i in range(n):                                      # the great whorl, in broad bands
        rows = []
        for j in range(3):
            a = TAU * (i + j / 2) / n
            rows.append([M @ V(math.cos(a) * (r - r * 0.21 + math.cos(b) * r * 0.21), math.sin(a) * (r - r * 0.21 + math.cos(b) * r * 0.21), math.sin(b) * t) for b in [TAU * m / 9 for m in range(9)]])
        k.loft(rows, key if i % 2 else key2, caps=False)
    pts, rad = [], []                                       # the ones inside it
    for i in range(26):
        u = i / 25
        a = u * TAU * 1.75
        pts.append(M @ V(math.cos(a) * r * (0.6 - 0.4 * u), math.sin(a) * r * (0.6 - 0.4 * u), 0))
        rad.append(r * (0.17 - 0.07 * u))
    k.tube(pts, rad, key, 8)
    k.lathe([(r * 0.7, -t * 0.25), (r * 0.7, t * 0.25)], 18, "bones_deep", M=M)
    for e in (-1, 1):
        g.lathe([(r * 0.15, 0.0), (r * 0.12, t * 0.45), (0, t * 0.55)], 12, "r_glow", M=M @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "X") @ Matrix.Translation((0, 0, t * 0.22)))


def cliff(k, at, w, d, h, seed, layers=5, lean=0.0):
    """Layered red rock with squarish corners."""
    x, y, z = at
    z0 = z
    for i in range(layers):
        z1 = z0 + h / layers * (0.8 if i % 2 else 1.2)
        q = 1 - 0.34 * i / layers + (0.05 if i % 2 else 0)
        rows = []
        for zz, f in ((z0, 1.0), (z1, 0.95)):
            rows.append([V(x + lean * zz + math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)) * w / 2 * q * f * (1 + 0.05 * math.sin(a * 3 + seed + i)),
                           y + math.copysign(abs(math.sin(a)) ** 0.6, math.sin(a)) * d / 2 * q * f * (1 + 0.05 * math.sin(a * 5 + seed + i)), zz) for a in [TAU * (j + 0.5) / 14 for j in range(14)]])
        k.loft(rows, ("bones_red", "bones_pale", "bones_deep")[(i + seed) % 3], bevel=0.12)
        z0 = z1 - 0.02


def footprint(k, M, q, t, key):
    """Three toes and a heel, raised off M's XZ plane towards -Y."""
    for a, L, x in ((0.0, 0.95, 0.0), (0.62, 0.78, 0.14), (-0.62, 0.78, -0.14)):
        T = M @ Matrix.Translation((x * q, 0, -0.1 * q)) @ Matrix.Rotation(a, 4, "Y")
        k.prism([(-0.17 * q, 0), (-0.2 * q, L * 0.55 * q), (0, L * 1.05 * q), (0.2 * q, L * 0.55 * q), (0.17 * q, 0)], -t, 0, key, axis="Y", M=T)
    k.lathe([(0.34 * q, 0), (0.3 * q, t), (0, t * 1.05)], 10, key, M=M @ Matrix.Translation((0, 0, -0.22 * q)) @ X90)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # somebody's thigh bone
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        boulder(k, (e * 2.05, 0, 0), 1.2, "bones_red")
        rib(k, [(e * 1.95, 0.42, 0.3), (e * 2.25, 0.5, 1.2), (e * 2.2, 0.1, 2.1)], 0.2)
        rib(k, [(e * 1.95, -0.42, 0.3), (e * 2.25, -0.5, 1.2), (e * 2.2, -0.1, 2.1)], 0.2)
        g.lathe([(0.37, 0), (0.41, 0.12), (0.37, 0.24)], 12, "r_glow", M=Matrix.Translation((e * 1.2 - 0.12, 0, 1.4)) @ Y90)
    femur(k, (-2.1, 0, 1.4), (2.1, 0, 1.4), 0.33, "bones_bone")


def bale(s):                                                # still hungry
    boulders(s, "bones_red", ((-1.5, 0.5, 1.4), (1.5, 0.7, 1.3), (0.2, 1.0, 2.0)))
    boulder(s.k, (0, 0.5, 0), 2.9, "bones_pale", 1, 0.24)
    rex(s, Matrix.Translation((0, 0.75, 1.6)) @ Matrix.Rotation(-0.24, 4, "X"), 1.13, jaw=0.24)


def mud(s):                                                 # a tar pit: good for fossils, bad for shoes
    k, g = s.k, s.part("Glow")
    k.loft([ring(26, r, z, 0.09, 5, sy=1.28) for r, z in ((2.3, 0.0), (2.2, 0.24), (1.95, 0.24), (1.85, 0.06))], "bones_red")
    k.loft([ring(26, r, z, 0.09, 5, sy=1.28) for r, z in ((1.96, 0.05), (1.94, 0.12))], "bones_tar")
    femur(k, (-1.0, 0.9, 0.18), (0.5, 1.5, 0.2), 0.17, "bones_bone")
    for i, x in enumerate((-0.75, 0.0, 0.75)):              # three ribs of a slow walker
        vine(k, [(x - 0.5, -1.15 - 0.1 * i, 0.05), (x - 0.35, -0.85, 0.42), (x + 0.12, -0.62, 0.46), (x + 0.42, -0.5, 0.08)], [0.14, 0.13, 0.11, 0.06], "bones_bone", 7, 3)
    g.lathe([(0.34, 0), (0.28, 0.16), (0, 0.24)], 9, "r_glow", at=(1.05, 0.55, 0.1))


def boost(s):                                               # amber, and somebody walked on it
    k, g = s.k, s.part("Glow")
    c = V(0, 0, 1.3)
    g.lathe([(0, -1.0), (0.42, -0.86), (0.68, -0.4), (0.7, 0.1), (0.5, 0.62), (0.22, 1.05), (0, 1.4)], 10, "r_glow", M=Matrix.Translation(c) @ Matrix.Diagonal((1, 0.62, 1, 1)), smooth_sides=False)
    for a in (0, math.pi):
        footprint(k, Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.36, 1.2)), 0.6, 0.12, "bones_deep")
    for e in (-1, 1):
        vine(k, [(0, 0, 0.12), (e * 0.42, 0, 0.3), (e * 0.72, 0, 0.95), (e * 0.66, 0, 1.75)], [0.13, 0.14, 0.12, 0.03], "bones_bone", 7)
    ball(k, (0, 0, 0.16), 0.2, "bones_bone", 9, 6)


def roller(s):
    ammonite(s.k, s.part("Glow"), Matrix.Translation((0, 0, 1.9)) @ X90, 1.9, 0.62)


def rail(s):
    k, g = s.k, s.part("Glow")
    boulder(k, (-4.0, 0, 0), 1.3, "bones_red")
    vine(k, [(-4.0, 0.0, 0.2), (-3.98, 0.1, 1.2), (-4.0, 0.05, 2.2), (-4.0, -0.25, 3.05)], [0.36, 0.32, 0.27, 0.07], "bones_bone", 9)
    for z in (1.12, 2.12):
        femur(k, (-3.78, 0, z), (3.62, 0, z), 0.19 if z > 2 else 0.17, "bones_bone")
    g.lathe([(0.35, 0), (0.39, 0.12), (0.35, 0.24)], 10, "r_glow", at=(-4.0, 0.08, 1.52))
    boulders(s, "bones_pale", ((-0.4, 0.1, 0.9), (2.2, -0.1, 0.7)))


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        rib(k, [(e * 10.7, -0.3, 0.4), (e * 12.1, -0.3, 4.2), (e * 12.0, -0.3, 8.6), (e * 9.8, -0.2, 12.3), (e * 5.6, 0, 14.6), (e * 2.3, 0, 15.0)], 1.12)
        rib(k, [(e * 11.4, 1.9, 0.3), (e * 13.0, 1.9, 4.0), (e * 13.0, 1.8, 8.0), (e * 11.3, 1.5, 11.4), (e * 8.6, 1.2, 13.4)], 0.82, "bones_old")
        boulders(s, "bones_red", ((e * 10.9, -0.6, 3.0), (e * 12.7, 1.0, 2.6)))
        boulders(s, "bones_deep", ((e * 13.0, -1.4, 1.7),))
        boulders(s, "bones_pale", ((e * 10.4, 1.9, 1.7),))
        g.lathe([(1.13, 0), (1.22, 0.22), (1.13, 0.44)], 14, "r_glow", M=along((e * 12.1, -0.3, 5.3), (0, 0, 1)), caps=False)
        k.lathe([(1.12, 0), (1.16, 0.18), (1.12, 0.36)], 14, "bones_deep", M=along((e * 12.12, -0.3, 6.1), (0, 0, 1)), caps=False)
        lantern(s, (e * 7.7, -0.35, 10.7), 1.5)
        k.tube([(e * 7.7, -0.35, 11.9), (e * 7.7, -0.2, 13.4)], 0.09, "rope", 5)
        for x in (4.9,):
            k.tube([(e * x, -0.65, 12.2), (e * x, -0.1, 14.3)], 0.16, "rope", 6)
    for x in (-3.4, 1.9):                                   # the backbone the ribs belong to
        vertebra(k, Matrix.Translation((x, 0.35, 14.9)) @ Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1))) @ Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Z"), 0.8, 1.5)
    rex(s, Matrix.Translation((0, 0.9, 14.0)) @ Matrix.Rotation(0.06, 4, "X"), 1.75, jaw=None)
    sign(s, 11.0, key="bones_sign", frame="bones_old", y=-0.8)


def decora(s):                                              # the big one, still in the wall
    k, g = s.k, s.part("Glow")
    cliff(k, (0.2, 1.5, 0), 7.6, 4.2, 10.2, 1, 7)
    k.prism([(-3.5, 0), (3.5, 0), (3.3, 3.4), (3.0, 7.2), (1.4, 8.6), (-1.9, 8.3), (-3.1, 6.6), (-3.4, 3.0)], -1.15, 0.6, "bones_pale", axis="Y", bevel=0.16)
    F = Matrix.Translation((0, -1.2, 0))
    pts = [V(-1.5, 0, 6.5), V(-0.35, 0, 6.7), V(0.75, 0, 6.1), V(1.4, 0, 5.0), V(1.55, 0, 3.8), V(1.1, 0, 2.7), V(0.2, 0, 1.9), V(-0.8, 0, 1.45)]
    for i in range(1, 7):                                   # its back
        d = pts[i + 1] - pts[i]
        r = (0.32, 0.36, 0.4, 0.4, 0.34, 0.28, 0.22)[i]
        ax = d.normalized()
        side = V(ax.z, 0, -ax.x)
        T = Matrix.Translation(F @ pts[i]) @ Matrix(((V(0, 1, 0).x, side.x, ax.x, 0), (1, side.y, ax.y, 0), (0, side.z, ax.z, 0), (0, 0, 0, 1)))
        k.lathe([(r * 0.9, 0.06), (r, 0.16), (r * 0.74, d.length * 0.45), (r, d.length * 0.78), (r * 0.9, d.length * 0.88)], 10, "bones_bone", M=T)
        k.tube([F @ (pts[i] + ax * d.length * 0.45), F @ (pts[i] + ax * d.length * 0.45 + side * r * 2.0)], [r * 0.42, r * 0.24], "bones_bone", 6)
    vine(k, [F @ V(-0.8, 0, 1.5), F @ V(-1.7, 0, 1.3), F @ V(-2.6, 0, 1.6), F @ V(-2.95, 0, 2.3)], [0.2, 0.17, 0.12, 0.04], "bones_bone", 7)
    for i, (x, z) in enumerate(((0.75, 5.8), (1.05, 4.85), (1.05, 3.9))):     # three ribs round a heart of amber
        vine(k, [F @ V(x, -0.05, z), F @ V(x - 0.8, -0.35, z + 0.12 - 0.12 * i), F @ V(x - 1.75 + 0.1 * i, -0.4, z - 0.45), F @ V(x - 2.15 + 0.2 * i, -0.15, z - 1.0 + 0.1 * i)], [0.2, 0.21, 0.17, 0.08], "bones_bone", 6, 3)
    g.lathe([(0.42, 0), (0.36, 0.28), (0, 0.4)], 10, "r_glow", M=F @ Matrix.Translation((-0.35, 0.02, 4.0)) @ X90)
    femur(k, F @ V(1.0, -0.15, 2.4), F @ V(2.5, -0.15, 1.5), 0.25, "bones_bone")
    femur(k, F @ V(2.45, -0.15, 1.3), F @ V(1.7, -0.15, 0.35), 0.2, "bones_bone")
    rex(s, F @ Matrix.Translation((-1.15, -0.05, 6.4)) @ Matrix.Rotation(-0.75, 4, "Z") @ Matrix.Rotation(0.12, 4, "X"), 0.95, jaw=0.3)
    boulders(s, "bones_red", ((-2.9, -1.9, 1.7), (3.0, -1.7, 1.5)))
    boulders(s, "bones_deep", ((0.3, -2.1, 1.0),))
    for e, z in ((-1, 0), (1, 0)):                          # a digger's ladder
        k.tube([(3.0 + e * 0.32, -2.2, 0), (2.7 + e * 0.32, -1.35, 5.6)], 0.09, "bark", 6)
    for i in range(5):
        t = 0.14 + 0.18 * i
        k.tube([(3.0 - 0.3 * t - 0.36, -2.2 + 0.85 * t, 5.6 * t), (3.0 - 0.3 * t + 0.36, -2.2 + 0.85 * t, 5.6 * t)], 0.075, "bark", 5)


def decorb(s):                                              # the dig camp
    k = s.k
    for e in (-1, 1):
        k.loft([[V(0.35 + e * 0.0, y, 3.15), V(0.35 + e * 1.55, y, 0.05), V(0.35 + e * 1.4, y, 0.0), V(0.35, y, 2.95)] for y in (-0.5, 1.7)], "bones_tent")
        k.tube([(0.35 - e * 0.18, -0.55, 3.45), (0.35 + e * 1.6, -0.55, 0)], 0.09, "bark", 6)
    k.box((2.3, 0.08, 0.08), (0.35, 1.6, 0.04), "bark", 0)
    k.prism([(-1.05, 0.0), (1.75, 0.0), (0.35, 2.9)], 1.4, 1.5, "bones_dark", axis="Y")
    k.box((1.2, 0.95, 0.75), (0.45, 0.3, 0.375), "r_plankh", 0.04)
    for x in (-0.15, 1.05):
        k.box((0.18, 1.02, 0.8), (x, 0.3, 0.4), "r_plank", 0.0)
    femur(k, (0.25, 0.2, 0.75), (0.42, 0.0, 1.7), 0.15, "bones_bone")
    lantern(s, (1.55, -0.95, 0), 1.35)
    boulder(k, (-1.25, -0.5, 0), 1.5, "bones_red")
    k.tube([(-1.45, -0.6, 0.6), (-1.25, -0.5, 2.5)], 0.075, "bark", 6)      # a spade
    k.tube([(-1.5, -0.5, 2.5), (-1.0, -0.5, 2.48)], 0.08, "bark", 6)
    rex(s, Matrix.Translation((-0.45, -1.25, 0.42)) @ Matrix.Rotation(-0.35, 4, "Z") @ Matrix.Translation((0, 0.3, 0)), 0.42, jaw=None)


# ---------------------------------------------------------------------------------------------------------------------
# On the bridges
# ---------------------------------------------------------------------------------------------------------------------
def top(s):                                                 # four claws round a lump of amber
    k, g = s.k, s.part("Glow")
    k.lathe([(0.85, 0), (0.85, 0.22), (0.6, 0.4), (0.42, 0.62)], 10, "bones_red")
    for i in range(4):
        a = TAU * i / 4 + math.pi / 4
        c, d = math.cos(a), math.sin(a)
        vine(k, [(c * 0.35, d * 0.35, 0.3), (c * 0.78, d * 0.78, 0.85), (c * 0.8, d * 0.8, 1.6), (c * 0.3, d * 0.3, 2.45)], [0.2, 0.19, 0.15, 0.03], "bones_bone", 7)
    ball(g, (0, 0, 1.3), 0.55, "r_glow", 9, 6, 1.2)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    if i % 2:                                               # amber in a cap of bone
        g.lathe([(0, -1.05), (0.2, -0.85), (0.28, -0.58), (0.14, -0.2), (0, -0.16)], 9, "r_glow", at=(x, 0, z))
        k.lathe([(0.2, -0.3), (0.16, -0.08), (0, 0.04)], 8, "bones_bone", at=(x, 0, z))
    else:                                                   # a tooth
        k.lathe([(0, -1.1), (0.14, -0.7), (0.24, -0.3), (0.24, -0.16)], 9, "bones_bone", at=(x, 0, z))
        k.lathe([(0.27, -0.24), (0.27, -0.06), (0, 0.04)], 9, "bones_deep", at=(x, 0, z))


def emblem(s, M):
    rex(s, M @ Matrix.Diagonal((1, 0.3, 1, 1)) @ Matrix.Translation((0, 0.3, -0.62)), 0.84, jaw=None)
