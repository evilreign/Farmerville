"""Tier 24, Stone Age: a rooster who has invented the axe and is working on the wheel, and the camp he lives in:
mammoth tusks, painted hides, fires, and dinner on the bone."""
import math

import numpy as np

import race_chickens as C
from race_chickens import Part, RaceChicken, bc, cone as spikepart, const_w, dress, mix, path, rgb, smoothstep
from race_courses import B, Matrix, TAU, V, along, ball, cone, flame, puddle, sign, smooth, sol, torus, vine  # noqa: F401
from race_courses2 import X90, Y90
from race_w2.kraken import neck_band, wing_mask

PAINTS = {
    "stoneage_rock": sol((142, 126, 110), (200, 184, 162), 0.9), "stoneage_rock2": sol((108, 96, 90), (158, 144, 132), 0.9), "stoneage_slab": sol((206, 168, 120), (244, 212, 164), 0.7),
    "stoneage_log": sol((112, 70, 44), (168, 114, 72), 1.2), "stoneage_log2": sol((74, 48, 38), (116, 80, 58), 1.1), "stoneage_wood": sol((206, 160, 104), (244, 206, 150), 0.8),
    "stoneage_ivory": sol((230, 210, 170), (255, 248, 224), 0.6), "stoneage_bone": sol((236, 224, 200), (255, 252, 238), 0.6), "stoneage_rope": sol((196, 158, 104), (232, 200, 146), 1.4),
    "stoneage_hide": sol((196, 132, 78), (236, 180, 118), 0.8), "stoneage_hide2": sol((150, 86, 52), (196, 126, 80), 0.8), "stoneage_hide3": sol((226, 190, 136), (252, 228, 182), 0.8),
    "stoneage_ochre": sol((168, 52, 32), (212, 84, 50), 0.6), "stoneage_yellow": sol((226, 156, 46), (255, 204, 96), 0.6), "stoneage_soot": sol((46, 34, 34), (80, 62, 58), 0.6),
    "stoneage_fur": sol((116, 66, 42), (172, 108, 68), 1.4), "stoneage_fur2": sol((84, 46, 34), (130, 78, 54), 1.4), "stoneage_skin": sol((150, 104, 84), (200, 150, 124), 0.7),
    "stoneage_meat": sol((158, 70, 34), (222, 124, 62), 0.7), "stoneage_glaze": sol((214, 118, 50), (255, 178, 96), 0.7), "stoneage_white": sol((246, 246, 242), (255, 255, 255)),
    "stoneage_eye": sol((22, 18, 20), (42, 34, 36)),
}

THEME = dict(rooster="Ugg the Cluck", chicken="Ugg", size=2.1, boost="UGG WANT RACE!",
             hits=dict(bale="MAMMOTH MISTAKE!", hurdle="BONE-K!", mud="PAINTED!", roller="UGG INVENT WHEEL!"),
             sign="STONE AGE", signColor=(120, 34, 20), track=("Ground", ((178, 134, 94), (170, 126, 88))),
             infield=("Sandstone", (204, 164, 110)), glow=(255, 104, 30), tint=(255, 226, 190))

FACE = (1.04, 0.13, -0.02)


class Bird(RaceChicken):
    """Ugg the Cluck. Ugg fast. Ugg not know why running. Ugg run anyway."""
    VARIANTS = ["Ugg"]
    SYMMETRIC = False
    TARGET_TRIS = 6000
    TRIS = (2000, 8000)
    LO, HI = (-0.78, -1.3, -0.03), (0.78, 0.9, 2.4)
    IRIS = rgb(120, 196, 92)
    DROP = ("comb", "wattle", "tail")
    PAL = dict(base=rgb(124, 78, 58), light=rgb(178, 122, 88), deep=rgb(78, 48, 42), neck=rgb(160, 104, 72), edge=rgb(92, 54, 44),
               tail=rgb(228, 104, 40), leg=rgb(240, 178, 96), beak=rgb(252, 194, 92), comb=rgb(228, 104, 40))
    CLUB = (np.array((0.32, -0.13, 1.1)), np.array((-0.29, -0.25, 1.78)))
    TEETH = [((sx * 0.13, 0.45 - 0.06 * abs(sx), 1.13 + 0.035 * abs(sx)), (sx * 0.16, 0.6 - 0.075 * abs(sx), 0.93 + 0.05 * abs(sx))) for sx in (-1, 0, 1)]

    def pelt(self, P):
        """From the left shoulder down across the chest, its hem cut with a flint, and a flap of it over the back."""
        x, y, z = P.T
        d = np.abs(self.torso_sdf(P) - 0.026) - 0.03
        a = np.arctan2(x, y + 0.05)
        zig = np.abs(((a * 5 / math.pi + 0.5) % 1) * 2 - 1)
        front = np.maximum.reduce([0.0 - y, (z - 1.06 + 0.8 * x) * 0.78, (0.69 + 0.085 * zig - z) * 0.8])
        back = np.maximum.reduce([y - 0.1, -0.25 - y + 0.4 * x, (1.09 - z), (x + 0.1 + 0.3 * y) * 0.9])
        q = np.stack([np.abs(x), y, z], 1)                  # it goes round the wings, not under them
        d = bc.smax(d, 0.022 - bc.wing_patch(q, (0.3, -0.1, 0.97), (0.2, 0.32, 0.165), -10), 0.02)
        return bc.smax(d, np.minimum(front, back), 0.025)

    def extras(self):
        head, back = const_w(Head=1), const_w(Spine=0.6, Hips=0.4)
        out = [Part("pelt", self.pelt, 0.0, const_w(Chest=0.7, Spine=0.3), "pelt", tau=0.008),
               Part("scalp", lambda P: bc.sd_ellipsoid(P, (0, 0.36, 1.69), (0.1, 0.13, 0.07)), 0.02, head, "hair", tau=0.01)]
        for bx, by, dx, dy, dz, r in ((0, 0.43, 0.02, 0.1, 0.32, 0.066), (-0.05, 0.38, -0.17, 0.03, 0.33, 0.066), (0.05, 0.38, 0.19, 0.04, 0.29, 0.066), (0, 0.33, -0.03, -0.09, 0.42, 0.076),
                                      (-0.05, 0.28, -0.2, -0.19, 0.25, 0.066), (0.05, 0.28, 0.18, -0.2, 0.28, 0.066), (0, 0.26, 0.02, -0.31, 0.2, 0.07)):       # hair, never combed
            p = (bx, by, 1.7)
            out.append(Part("hair", path([p, (bx + dx * 0.45, by + dy * 0.3, 1.7 + dz * 0.6), (bx + dx, by + dy, 1.7 + dz)], [r, r * 0.8, 0.012]), 0.02, head, "hair", tau=0.01))

        def bone(P):                                        # it keeps the hair up
            q = np.stack([np.abs(P[:, 0]), P[:, 1] - 0.36, P[:, 2] - 1.875 - 0.12 * P[:, 0]], 1)
            d = np.minimum(np.maximum(np.hypot(q[:, 1], q[:, 2]) - 0.036, q[:, 0] - 0.29), 9)
            return bc.smin(d, np.minimum(bc.sd_sphere(q, (0.3, 0, 0.042), 0.056), bc.sd_sphere(q, (0.3, 0, -0.042), 0.056)), 0.03)
        out.append(Part("bone", bone, 0.0, head, "bone", tau=0.008))
        out.append(Part("brow", path([(-0.105, 0.475, 1.688), (-0.05, 0.535, 1.672), (0.05, 0.535, 1.672), (0.105, 0.475, 1.688)], [0.02, 0.034, 0.034, 0.02]), 0.012, head, "hair", tau=0.008))
        # A club on his back: half a tree, thin where he holds it
        a, b = self.CLUB
        d = b - a
        out.append(Part("club", path([tuple(a), tuple(a + d * 0.4), tuple(a + d * 0.72), tuple(b)], [0.044, 0.056, 0.125, 0.15]), 0.0, back, "club", tau=0.006))
        out.append(Part("knob", lambda P: bc.sd_sphere(P, tuple(a), 0.066), 0.02, back, "club", tau=0.006))
        for s, sx in (("L", -1), ("R", 1)):                 # shoulders: they close the gap at the front of the wings
            out.append(Part("shoulder", spikepart((sx * 0.235, 0.15, 1.06), (sx * 0.25, 0.14, 0.92), 0.105, 0.1), 0.045, const_w(Chest=1), "body", tau=0.01))
        out.append(C.collar("lash", 1.2, 0.022, 0.016))
        for p0, p1 in self.TEETH:                           # one tooth for every fight he remembers
            out.append(Part("tooth", spikepart(p0, p1, 0.056, 0.014), 0.0, const_w(Neck=0.4, Chest=0.6), "bone", tau=0.006))
        tail = const_w(Tail1=0.5, Tail2=0.5)
        for sx, t, L, r in ((0, 62, 0.72, 0.1), (-0.55, 44, 0.7, 0.092), (0.55, 48, 0.66, 0.092), (-1, 24, 0.58, 0.084), (1, 20, 0.62, 0.084), (0, 30, 0.68, 0.09)):
            t = math.radians(t)
            p0, dd = np.array((sx * 0.09, -0.4, 1.1)), np.array((sx * 0.38, -math.cos(t), math.sin(t)))
            droop = np.array((0, 0, -0.1))
            out.append(Part("plume", path([tuple(p0), tuple(p0 + dd * L * 0.55 + (0, 0, 0.05)), tuple(p0 + dd * L + droop)], [r, r * 0.95, 0.014]), 0.02, tail, "plume", tau=0.01))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.5, 0.8, N[:, 2])
        top = smoothstep(0.8, 1.12, z)
        wing = region == "wing"
        w = mix(rgb(104, 62, 48), rgb(158, 104, 74), top)
        w = mix(w, mix(rgb(206, 88, 36), rgb(248, 140, 62), top), smoothstep(-0.2, -0.3, y + 0.2 * (z - 0.95)))
        # the body under it gets the same paint: wing and flank are one island of the texture, else each smudges the other
        col = mix(col, w, np.where(wing, 1.0, np.isin(region, ["body", "neck"]) * wing_mask(P)))
        fur = mix(rgb(226, 158, 70), rgb(255, 212, 130), lit)
        u = z * 0.9 - 0.62 * x - 0.35 * np.minimum(y, 0.1)  # a few broad stripes, each running thin to one side
        s = (u - 0.71) / 0.165
        fur = mix(fur, rgb(96, 52, 36), smoothstep(0.04, 0.0, np.abs(s - np.round(s)) - 0.2 - 0.22 * np.clip(-x, -0.4, 0.4)))
        col = np.where((region == "pelt")[:, None], fur, col)
        plume = mix(mix(rgb(216, 88, 32), rgb(255, 156, 66), lit), rgb(112, 58, 40), smoothstep(-0.74, -0.84, y - 0.35 * np.maximum(z - 1.4, 0)))
        col = np.where((region == "plume")[:, None], plume, col)
        hair = mix(mix(rgb(214, 82, 30), rgb(255, 148, 60), lit), rgb(255, 190, 96), 0.7 * smoothstep(1.86, 2.08, z))
        col = np.where((region == "hair")[:, None], hair, col)
        # The club: bark, a grip of hide, and the cut end of the tree
        a, b = self.CLUB
        t = (P - a) @ (b - a) / ((b - a) @ (b - a))
        club = mix(rgb(120, 72, 42), rgb(190, 126, 74), lit)
        club = mix(club, mix(rgb(196, 132, 78), rgb(250, 200, 128), lit), smoothstep(1.0, 1.05, t))
        club = mix(club, mix(rgb(92, 46, 34), rgb(150, 84, 54), lit), smoothstep(0.33, 0.31, t))
        col = np.where((region == "club")[:, None], club, col)
        col = dress(col, region, N, {"bone": (rgb(222, 208, 178), rgb(255, 252, 236)), "lash": (rgb(116, 70, 44), rgb(176, 118, 74))})
        col = mix(col, rgb(84, 44, 32), neck_band(P, region, 1.2, 0.02, ("neck", "body", "lash")))
        tooth = np.min([spikepart(p0, p1, 0.056, 0.014)(P) for p0, p1 in self.TEETH], 0)
        return mix(col, mix(rgb(222, 208, 178), rgb(255, 252, 236), lit), smoothstep(0.014, 0.008, tooth) * (y > 0.3))


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def banded(k, rings, keys, caps=True):
    """A skin over rings of points, one paint after another."""
    v = [[k.bm.verts.new(p) for p in ring] for ring in rings]
    n = len(v[0])
    for i in range(len(v) - 1):
        for j in range(n):
            k.bm.faces.new((v[i][j], v[i][(j + 1) % n], v[i + 1][(j + 1) % n], v[i + 1][j])).material_index = k.mi(keys[i % len(keys)])
    if caps:
        k.bm.faces.new(v[0]).material_index = k.mi(keys[0])
        k.bm.faces.new(v[-1]).material_index = k.mi(keys[(len(v) - 2) % len(keys)])


def boulder(k, at, size, key="stoneage_rock", seed=0, n=8, taper=0.72, yaw=0.0):
    """A roughly hewn block, w x d x h, standing on `at`."""
    rng = np.random.default_rng(seed)
    w, d, h = size
    rows = ((0.96, 0.0), (1.06, 0.16), (0.98, 0.62), (taper + 0.1, 0.9), (taper * 0.72, 1.0))
    push = rng.uniform(0.9, 1.1, n)
    rings = []
    for q, z in rows:
        ring = []
        for j in range(n):
            a = TAU * (j + 0.5) / n
            c, s_ = math.cos(a), math.sin(a)
            m = 0.5 / max(abs(c), abs(s_)) ** 0.75 * q * push[j] * rng.uniform(0.97, 1.03)
            x, y = c * m * w, s_ * m * d
            ring.append(V(at[0] + x * math.cos(yaw) - y * math.sin(yaw), at[1] + x * math.sin(yaw) + y * math.cos(yaw), at[2] + z * h + (rng.uniform(-0.04, 0.04) * h if 0 < z < 1 else 0)))
        rings.append(ring)
    k.loft(rings, key)


def tusk(k, pts, r, sides=9, per=4, tip=0.04, key="stoneage_ivory"):
    n = len(pts) - 1
    vine(k, pts, [r * (1 - 0.55 * (i / n) ** 1.4) if i < n else r * tip * 2 for i in range(n + 1)], key, sides, per)


def lashing(k, M, r, h=0.4, key="stoneage_rope", sides=8, turns=2):
    """A few turns of rope round M's Z."""
    prof = [(r, -h / 2)]
    for i in range(turns):
        z = -h / 2 + h * (i + 0.5) / turns
        prof += [(r * 1.13 + 0.03, z), (r, z + h / 2 / turns)]
    k.lathe(prof, sides, key, M=M, caps=False)


def log(k, a, b, r, key="stoneage_log", end="stoneage_wood", sides=9, r1=None):
    a, b = V(*a), V(*b)
    M, L = along(a, b - a), (b - a).length
    r1 = r1 or r
    k.lathe([(r, 0), (r1, L)], sides, key, M=M)
    for z, q, e in ((0, r, -1), (L, r1, 1)):
        k.lathe([(q * 0.78, z + e * 0.025), (0, z + e * 0.03)], sides, end, M=M, caps=False)
        k.lathe([(q * 0.8, z), (q * 0.78, z + e * 0.025)], sides, end, M=M, caps=False)


def femur(k, a, b, r, key="stoneage_bone", sides=10):
    a, b = V(*a), V(*b)
    M, L = along(a, b - a), (b - a).length
    k.lathe([(r * 1.25, 0), (r * 0.94, L * 0.2), (r * 0.86, L * 0.5), (r * 0.94, L * 0.8), (r * 1.25, L)], sides, key, M=M)
    for z, e in ((0, -1), (L, 1)):
        for f in (-1, 1):
            ball(k, (0, 0, 0), r * 1.32, key, 10, 6, 1.0, M @ Matrix.Translation((0, f * r * 0.95, z + e * r * 0.25)))


def fire(s, at, q, stones=6, logs=4):
    k, (x, y, z) = s.k, at
    for i in range(stones):
        a = TAU * i / stones + 0.2
        boulder(k, (x + math.cos(a) * q * 0.92, y + math.sin(a) * q * 0.92, z), (q * 0.62, q * 0.5, q * 0.36), ("stoneage_rock", "stoneage_rock2")[i % 2], i, 6, 0.7, a + math.pi / 2)
    for i in range(logs):
        a = TAU * i / logs + 0.6
        log(k, (x + math.cos(a) * q * 0.72, y + math.sin(a) * q * 0.72, z + 0.06 * q), (x - math.cos(a) * q * 0.12, y - math.sin(a) * q * 0.12, z + q * 0.85), q * 0.13, "stoneage_log2", "stoneage_log", 6)
    flame(s.part("Glow"), (x, y, z + 0.08 * q), q * 1.75, q * 0.5, "r_glow")


BISON = [(-1.0, 0.02), (-0.95, 0.34), (-0.72, 0.52), (-0.42, 0.78), (-0.08, 0.86), (0.3, 0.6), (0.78, 0.48), (1.0, 0.28), (0.98, -0.1), (0.94, -0.8), (0.74, -0.8), (0.7, -0.22), (0.3, -0.3), (-0.12, -0.28), (-0.24, -0.82), (-0.45, -0.82), (-0.46, -0.24), (-0.72, -0.26), (-0.88, -0.18)]


def bison(k, M, q, key="stoneage_ochre", mirror=1):
    """Painted on M's XZ plane, facing -Y, by somebody with a thick finger."""
    pts = [(x * q * mirror, z * q) for x, z in BISON]
    k.prism(pts, -0.05, 0.06, key, axis="Y", M=M)
    P_ = lambda x, z: M @ V(x * q * mirror, -0.03, z * q)
    k.tube([P_(-0.78, 0.44), P_(-1.0, 0.6), P_(-0.96, 0.86)], [0.075 * q, 0.06 * q, 0.03 * q], key, 5)
    k.tube([P_(0.96, 0.24), P_(1.2, 0.1), P_(1.22, -0.3)], [0.06 * q, 0.05 * q, 0.07 * q], key, 5)


def hunter(k, M, q, key="stoneage_soot", mirror=1):
    """A man of sticks with a spear."""
    P_ = lambda x, z: M @ V(x * q * mirror, -0.03, z * q)
    k.lathe([(0.2 * q, -0.05), (0.2 * q, 0.07)], 10, key, M=M @ Matrix.Translation((0, 0, 0.72 * q)) @ X90)
    for pts, r in ((((0, 0.5), (0.02, -0.12)), 0.11), (((0.02, -0.1), (-0.3, -0.42), (-0.34, -0.85)), 0.085), (((0.02, -0.1), (0.32, -0.4), (0.5, -0.8)), 0.085),
                   (((0, 0.38), (-0.38, 0.32), (-0.6, 0.55)), 0.075), (((0, 0.38), (0.36, 0.2), (0.5, 0.42)), 0.075)):
        k.tube([P_(*p) for p in pts], r * q, key, 5)
    k.tube([P_(0.9, 0.22), P_(-1.15, 0.72)], 0.05 * q, key, 5)


def swirl(k, M, r, t, turns=2.0, n=22, key="stoneage_ochre", r0=0.12, sides=5):
    k.tube([M @ V(math.cos(TAU * turns * i / n) * (r0 + (r - r0) * i / n), math.sin(TAU * turns * i / n) * (r0 + (r - r0) * i / n), 0) for i in range(n + 1)], t, key, sides)


def skin(k, M, w, h, key="stoneage_hide", t=0.05, neck=True):
    """A hide stretched flat in M's XZ plane: four corners pulled out, the sides drawn in."""
    pts = [(-0.5, 0.5), (-0.2, 0.42), (0.2, 0.42), (0.5, 0.5), (0.42, 0.2), (0.4, -0.18), (0.5, -0.5), (0.18, -0.41), (0.0, -0.46), (-0.18, -0.41), (-0.5, -0.5), (-0.4, -0.18), (-0.42, 0.2)]
    k.prism([(x * w, z * h) for x, z in pts], -t, t, key, axis="Y", M=M)


def mammoth(s, M, q, trunk="down", tusks=1.0, per=2, small=False):
    """A woolly one's head, q its radius, looking along M's -Y."""
    k = s.k
    ball(k, (0, 0, 0), q, "stoneage_fur", 11 if small else 13, 7 if small else 8, 1.08, M)
    ball(k, (0, 0, 0), 0.62 * q, "stoneage_fur2", 9, 5, 0.95, M @ Matrix.Translation((0, 0.1 * q, 0.82 * q)))
    R = M.to_3x3()
    for i in range(5):                                      # the fringe
        a = (i - 2) * 0.42
        cone(k, M @ V(math.sin(a) * 0.5 * q, -0.32 * q - math.cos(a) * 0.12 * q, 1.12 * q), R @ V(math.sin(a) * 0.9, -0.85, -0.95), 0.72 * q, 0.24 * q, "stoneage_fur2", 5)
    for e in (-1, 1):
        ball(k, (0, 0, 0), 0.5 * q, "stoneage_fur2", 9, 5, 1.15, M @ Matrix.Translation((e * 1.08 * q, 0.12 * q, 0.12 * q)) @ Matrix.Rotation(e * 0.35, 4, "Y") @ Matrix.Diagonal((0.72, 0.3, 1, 1)))
        for i in range(3):                                  # and whiskers
            cone(k, M @ V(e * (0.62 + 0.13 * i) * q, (-0.5 + 0.34 * i) * q, -0.35 * q), R @ V(e * 0.3, -0.1, -1), 0.95 * q, 0.27 * q, "stoneage_fur" if i % 2 else "stoneage_fur2", 5)
        E = M @ Matrix.Translation((e * 0.44 * q, -0.86 * q, 0.2 * q)) @ Matrix.Rotation(e * 0.42, 4, "Z")
        ball(k, (0, 0, 0), 0.2 * q, "stoneage_white", 9, 5, 1.15, E @ Matrix.Diagonal((1, 0.5, 1, 1)))
        ball(k, (0, 0, 0), 0.12 * q, "stoneage_eye", 7, 4, 1.2, E @ Matrix.Translation((-e * 0.02 * q, -0.07 * q, -0.02 * q)) @ Matrix.Diagonal((1, 0.5, 1, 1)))
        tusk(k, [M @ V(e * x * q, y * q, z * q) for x, y, z in ((0.42, -0.62, -0.42), (0.66, -1.02 * tusks, -0.78), (1.0, -1.36 * tusks, -0.72), (1.2, -1.52 * tusks, -0.3), (1.12, -1.6 * tusks, 0.16))], 0.17 * q, 7 if small else 8, per)
    paths = {"down": ((0, -0.78, 0.0), (0, -1.14, -0.3), (0, -1.26, -0.78), (0, -1.42, -1.14), (0, -1.72, -1.2), (0, -1.88, -0.98)),
             "up": ((0, -0.78, 0.0), (0, -1.2, -0.36), (0.04, -1.6, -0.5), (0.1, -1.98, -0.2), (0.12, -2.02, 0.35), (0.1, -1.72, 0.62))}[trunk]
    vine(k, [M @ V(x * q, y * q, z * q) for x, y, z in paths], [0.38 * q, 0.34 * q, 0.27 * q, 0.22 * q, 0.18 * q, 0.15 * q], "stoneage_skin", 8 if small else 10, per)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # what is left of dinner
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        boulder(k, (e * 1.75, 0, 0), (1.1, 1.25, 1.12), "stoneage_rock", 3 + e, 8, 0.8)
        lashing(k, Matrix.Translation((e * 1.72, 0, 1.38)) @ Y90, 0.37, 0.42)
    femur(k, (-1.95, 0, 1.38), (1.95, 0, 1.38), 0.33)
    swirl(k, Matrix.Translation((-1.75, -0.66, 0.55)) @ X90, 0.3, 0.05, 1.5, 12)
    swirl(k, Matrix.Translation((1.75, -0.66, 0.55)) @ X90, 0.3, 0.05, 1.5, 12)
    fire(s, (0, 0.05, 0), 0.42, 4, 3)


def bale(s):                                                # he was here first
    k, g = s.k, s.part("Glow")
    ball(k, (0, 0, 0), 1.62, "stoneage_fur", 12, 6, 0.96, Matrix.Translation((0, 0.55, 1.95)) @ Matrix.Diagonal((1.0, 1.05, 1, 1)))
    for x, y in ((-0.95, -0.45), (0.95, -0.45), (-0.95, 1.4), (0.95, 1.4)):
        k.lathe([(0.56, 0), (0.5, 1.5)], 8, "stoneage_fur2", at=(x, y, 0))
        if y < 0:
            ball(k, (0, 0, 0), 0.46, "stoneage_ivory", 8, 4, 0.6, Matrix.Translation((x, y - 0.2, 0.18)))
    n = 10
    for i in range(n):                                      # his skirts
        a = TAU * (i + 0.5) / n
        cone(k, (math.cos(a) * 1.42, 0.55 + math.sin(a) * 1.5, 1.6), (math.cos(a) * 0.3, math.sin(a) * 0.3, -1), 1.2, 0.5, "stoneage_fur" if i % 2 else "stoneage_fur2", 5)
    mammoth(s, Matrix.Translation((0, -0.55, 2.95)), 1.16, "up", 0.95, 2, True)
    for e in (-1, 1):                                       # a torch either side: he likes the warm
        k.tube([(e * 1.95, -0.5, 0), (e * 2.05, -0.55, 1.5)], [0.11, 0.13], "stoneage_log2", 7)
        k.lathe([(0.2, -0.16), (0.24, 0.14)], 8, "stoneage_hide2", at=(e * 2.05, -0.55, 1.5))
        flame(g, (e * 2.05, -0.55, 1.62), 0.85, 0.22, "r_glow")


def mud(s):                                                 # where the paint comes from
    k, g = s.k, s.part("Glow")
    puddle(s, "stoneage_ochre", "stoneage_rock", seed=9, wob=0.07)
    M = Matrix.Translation((0, 0, 0.15)) @ Matrix.Diagonal((1, 1.28, 1, 1))
    swirl(k, M, 1.5, 0.12, 2.25, 34, "stoneage_yellow", 0.1, 4)
    swirl(g, Matrix.Translation((0, 0, 0.17)) @ Matrix.Diagonal((1, 1.28, 1, 1)) @ Matrix.Rotation(math.pi, 4, "Z"), 1.42, 0.05, 2.0, 30, "r_glow", 0.35, 4)
    log(k, (0.5, 0.55, 0.3), (1.85, 2.15, 0.42), 0.12, "stoneage_log", "stoneage_wood", 7)      # and what puts it on the wall
    for i in range(3):
        cone(k, (0.52, 0.57, 0.3), (-1 + 0.35 * i, -0.75 - 0.35 * i, -0.1), 0.72, 0.13, "stoneage_fur2", 5)
    boulder(k, (-1.75, -1.75, 0.1), (0.9, 0.8, 0.45), "stoneage_rock2", 2, 7)


def boost(s):                                               # dinner itself
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0.0, 0, 0.0)) @ Matrix.Rotation(0.2, 4, "Y")
    k.lathe([(0.12, 0.95), (0.4, 1.12), (0.64, 1.55), (0.66, 1.95), (0.5, 2.38), (0.24, 2.62), (0, 2.68)], 14, "stoneage_meat", M=M)
    k.lathe([(0.35, 1.12), (0.46, 1.12), (0.72, 1.6), (0.71, 1.76), (0.6, 1.72)], 14, "stoneage_glaze", M=M, closed=True)
    k.lathe([(0.17, 0.25), (0.14, 0.6), (0.19, 1.05)], 10, "stoneage_bone", M=M)
    for e in (-1, 1):
        ball(k, (0, 0, 0), 0.2, "stoneage_bone", 10, 6, 1.0, M @ Matrix.Translation((e * 0.15, 0, 0.18)))
    torus(g, M @ Matrix.Translation((0, 0, 1.75)) @ Matrix.Rotation(-0.35, 4, "Y"), 0.88, 0.055, "r_glow", 22, 5)
    for x, z in ((-0.12, 0.0), (0.5, -0.12)):               # still steaming
        g.tube([(x + 0.4, 0, 2.62 + z), (x + 0.5, 0, 2.74 + z), (x + 0.36, 0, 2.88 + z)], [0.05, 0.045, 0.02], "r_glow", 5)


def roller(s):                                              # version one
    k, g = s.k, s.part("Glow")
    c = Matrix.Translation((0, 0, 1.9)) @ X90
    n, rng = 18, np.random.default_rng(6)
    push = rng.uniform(0.965, 1.0, n)
    at = lambda r, z: [c @ V(math.cos(TAU * j / n) * r * push[j], math.sin(TAU * j / n) * r * push[j], z) for j in range(n)]
    banded(k, [at(1.7, -0.78), at(1.9, -0.6), at(1.9, 0.6), at(1.7, 0.78), at(0.62, 0.72)] , ("stoneage_rock",), False)
    banded(k, [at(1.7, -0.78), at(0.62, -0.72)], ("stoneage_rock",), False)
    log(k, (0, -1.35, 1.9), (0, 1.35, 1.9), 0.5, "stoneage_log", "stoneage_wood", 12)
    for e in (-1, 1):
        F_ = c @ Matrix.Translation((0, 0, e * 0.76))
        for i in range(4):                                  # four broad strokes, so you see it turn
            a = TAU * i / 4 + 0.5
            pts = [F_ @ V(math.cos(a + b) * r, math.sin(a + b) * r, 0) for r, b in ((0.82, -0.25), (1.15, 0.05), (1.4, 0.42), (1.36, 0.8))]
            vine(k, pts, [0.09, 0.15, 0.15, 0.06], "stoneage_ochre" if i % 2 else "stoneage_yellow", 6, 3)
        torus(g, c @ Matrix.Translation((0, 0, e * 0.74)), 0.64, 0.07, "r_glow", 18, 4)
        k.tube([c @ V(-0.28, 0.75, e * 1.1), c @ V(0.28, -0.75, e * 1.1)], 0.12, "stoneage_bone", 7)      # the pin that holds it on


def rail(s):
    k, g = s.k, s.part("Glow")
    boulder(k, (-4.0, 0, 0), (1.05, 0.95, 2.2), "stoneage_rock", 5, 8, 0.78)
    lashing(k, Matrix.Translation((-4.0, 0, 1.45)) @ Matrix.Diagonal((1.08, 1, 1, 1)), 0.52, 0.42)
    k.lathe([(0.22, 0), (0.42, 0.22), (0.44, 0.34), (0.2, 0.3)], 9, "stoneage_rock2", at=(-4.0, 0, 2.12))
    flame(g, (-4.0, 0, 2.36), 0.95, 0.27, "r_glow")
    log(k, (-4.05, -0.05, 1.95), (4.05, -0.05, 1.85), 0.18, "stoneage_log", "stoneage_wood", 8)
    log(k, (-4.05, 0.03, 0.55), (4.05, 0.03, 0.6), 0.18, "stoneage_log", "stoneage_wood", 8)
    for e in (-1, 1):                                       # a tusk either side of a painted hide
        tusk(k, [(e * 2.05, 0, 0.1), (e * 2.6, -0.04, 0.9), (e * 2.5, -0.04, 1.8), (e * 1.95, 0, 2.55)], 0.21, 8, 3)
        for z in (0.6, 1.88):
            lashing(k, Matrix.Translation((e * (2.4 if z < 1 else 2.42), -0.02, z)) @ Y90, 0.24, 0.3, sides=8)
    M = Matrix.Translation((0, 0, 1.22))
    skin(k, M, 3.7, 1.5, "stoneage_hide3", 0.06)
    bison(k, M @ Matrix.Translation((0, -0.08, 0.0)), 0.6)
    bison(k, M @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((0, -0.08, 0.0)), 0.6)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        boulder(k, (e * 11.0, 0, 0), (3.5, 3.4, 4.0), "stoneage_rock", 11 + e, 9, 0.86)
        boulder(k, (e * 10.85, 0.05, 3.8), (2.7, 2.7, 3.2), "stoneage_rock2", 21 + e, 9, 0.84, 0.3)
        boulder(k, (e * 11.0, 0, 6.8), (3.6, 3.0, 1.35), "stoneage_rock", 31 + e, 9, 0.9, -0.15)
        swirl(k, Matrix.Translation((e * 11.0, -1.78, 2.05)) @ X90, 0.95, 0.13, 2.0, 18)
        # the tusks, out of the stones and over
        tusk(k, [(e * 10.9, 0, 7.9), (e * 12.3, -0.1, 10.0), (e * 12.2, -0.2, 13.0), (e * 10.2, -0.25, 15.6), (e * 7.2, -0.3, 16.8), (e * 4.9, -0.3, 16.6)], 0.92, 11, 4)
        lashing(k, along((e * 11.35, -0.02, 8.5), (e * 0.55, 0, 1)), 0.98, 0.9, sides=12, turns=3)
        boulder(k, (e * 13.5, -0.5, 0), (1.9, 2.0, 1.7), "stoneage_rock2", 41 + e, 8)
        log(k, (e * 9.65, -1.95, 0), (e * 9.75, -1.75, 4.6), 0.2, "stoneage_log2", "stoneage_log", 7)     # torches
        k.lathe([(0.22, 0), (0.5, 0.35), (0.52, 0.6), (0.3, 0.55)], 9, "stoneage_hide2", at=(e * 9.75, -1.75, 4.5))
        flame(g, (e * 9.75, -1.75, 4.95), 2.0, 0.5, "r_glow")
        lashing(k, Matrix.Translation((e * 11.9, 0, 12.75)) @ Y90, 0.5, 0.9)
        skin(k, Matrix.Translation((e * 8.7, -0.45, 10.95)) @ Matrix.Rotation(e * 0.08, 4, "Y"), 2.1, 2.3, "stoneage_hide" if e < 0 else "stoneage_hide2")
        for x in (7.85, 9.6):
            k.tube([(e * x, -0.4, 12.75), (e * x, -0.45, 11.95)], 0.07, "stoneage_rope", 5)
    log(k, (-12.9, 0, 12.75), (12.9, 0, 12.75), 0.45, "stoneage_log", "stoneage_wood", 10)
    mammoth(s, Matrix.Translation((0, 0.1, 14.75)), 1.75, "up", 1.0)
    for e in (-1, 1):
        k.tube([(e * 4.3, -0.4, 12.75), (e * 4.3, -0.85, 12.3)], 0.13, "stoneage_rope", 6)
    sign(s, 11.05, key="stoneage_slab", frame="stoneage_log", y=-0.9)


def face(s, M, q, key, look):
    """One of the family, carved into a post of radius q, looking along M's -Y."""
    k = s.k
    for e in (-1, 1):
        k.lathe([(0.36 * q, 0), (0.36 * q, 0.16 * q), (0.24 * q, 0.2 * q)], 10, "stoneage_bone", M=M @ Matrix.Translation((e * 0.42 * q, -0.86 * q, 0.42 * q)) @ Matrix.Rotation(e * 0.4, 4, "Z") @ X90)
        k.lathe([(0.17 * q, 0), (0.17 * q, 0.27 * q)], 8, "stoneage_soot", M=M @ Matrix.Translation((e * 0.4 * q, -0.86 * q, 0.4 * q)) @ Matrix.Rotation(e * 0.4, 4, "Z") @ X90)
        k.box((0.8 * q, 0.35 * q, 0.2 * q), (0, 0, 0), key, 0.05 * q, M=M @ Matrix.Translation((e * 0.44 * q, -0.94 * q, 0.86 * q)) @ Matrix.Rotation(e * 0.4, 4, "Z") @ Matrix.Rotation(-e * (0.25 if look == "cross" else -0.2), 4, "Y"))
    if look == "beak":
        k.lathe([(0.42 * q, 0), (0.3 * q, 0.5 * q), (0, 1.15 * q)], 4, "stoneage_yellow", M=M @ along((0, -0.8 * q, 0.02 * q), (0, -1, -0.32)))
    else:
        k.box((0.36 * q, 0.5 * q, 0.6 * q), (0, -1.0 * q, 0.12 * q), key, 0.08 * q, M=M)
        k.box((1.05 * q, 0.3 * q, 0.34 * q), (0, -0.92 * q, -0.48 * q), "stoneage_soot", 0.06 * q, M=M)
        for e in (-1, 1):                                   # two big ones
            k.box((0.24 * q, 0.2 * q, 0.26 * q), (e * 0.28 * q, -1.06 * q, (-0.42 if look == "cross" else -0.54) * q), "stoneage_bone", 0.03 * q, M=M)


def totem(s, at, q, heads):
    k, (x, y, z) = s.k, at
    h = 2.15 * q
    for i, (key, look) in enumerate(heads):
        zz = z + h * i
        k.lathe([(q * 0.94, 0), (q * 1.02, h * 0.1), (q * 1.02, h * 0.86), (q * 0.9, h * 0.95), (q * 0.9, h)], 11, key, at=(x, y, zz))
        face(s, Matrix.Translation((x, y, zz + h * 0.46)), q, "stoneage_log2" if i % 2 else "stoneage_log", look)
    zz = z + h * len(heads)
    return zz


def hut(s, at, r, h):
    """Hides over a ring of tusks."""
    k, g, (x, y, z) = s.k, s.part("Glow"), s.k and at
    n = 12
    prof = ((1.0, 0.0), (1.02, 0.22), (0.92, 0.48), (0.68, 0.74), (0.34, 0.92), (0.14, 0.97))
    rings = [[V(x + math.cos(TAU * (j + 0.5) / n - math.pi / 2) * r * q * (1 + 0.03 * (-1) ** j), y + math.sin(TAU * (j + 0.5) / n - math.pi / 2) * r * q * (1 + 0.03 * (-1) ** j), z + t * h) for j in range(n)] for q, t in prof]
    v = [[k.bm.verts.new(p) for p in ring] for ring in rings]
    keys = ("stoneage_hide", "stoneage_hide", "stoneage_hide2", "stoneage_hide3", "stoneage_hide3", "stoneage_hide")
    for i in range(len(v) - 1):
        for j in range(n):
            k.bm.faces.new((v[i][j], v[i][(j + 1) % n], v[i + 1][(j + 1) % n], v[i + 1][j])).material_index = k.mi(keys[((j + 1) // 2 + (i // 2) * 2) % 6])
    k.bm.faces.new(v[-1]).material_index = k.mi("stoneage_soot")
    for j in range(6):
        a = TAU * (j + 0.5) / 6 - math.pi / 2
        c, d = math.cos(a), math.sin(a)
        tusk(k, [(x + c * r * 1.1, y + d * r * 1.1, z), (x + c * r * 1.1, y + d * r * 1.1, z + h * 0.32), (x + c * r * 0.86, y + d * r * 0.86, z + h * 0.68), (x + c * r * 0.16, y + d * r * 0.16, z + h * 1.02), (x - c * r * 0.22, y - d * r * 0.22, z + h * 1.22)], 0.2 * r ** 0.5, 7, 3)
    lashing(k, Matrix.Translation((x, y, z + h * 1.02)), r * 0.25, h * 0.09)
    M = Matrix.Translation((x, y - r * 1.02, z)) @ Matrix.Rotation(-0.06, 4, "X")
    w, t = r * 0.42, h * 0.52
    door = [(-w, 0), (w, 0), (w * 0.86, t * 0.62), (w * 0.4, t * 0.96), (-w * 0.4, t * 0.96), (-w * 0.86, t * 0.62)]
    k.prism(door, -0.08, 0.35, "stoneage_soot", axis="Y", M=M)
    g.prism([(a * 0.62, b * 0.7) for a, b in door], -0.14, 0.1, "r_glow", axis="Y", M=M)
    for e in (-1, 1):
        tusk(k, [M @ V(e * w * 1.35, -0.1, 0), M @ V(e * w * 1.3, -0.22, t * 0.55), M @ V(e * w * 0.6, -0.2, t * 1.05), M @ V(-e * w * 0.35, -0.12 - 0.12 * e, t * 1.32)], 0.17 * r ** 0.5, 7, 3)


def decora(s):                                              # home
    k, g = s.k, s.part("Glow")
    hut(s, (0.98, 0.9, 0), 2.35, 5.3)
    zz = totem(s, (-2.6, 0.4, 0), 0.9, (("stoneage_hide2", "cross"), ("stoneage_yellow", "smile"), ("stoneage_ochre", "beak")))
    for e in (-1, 1):                                       # the top one means to fly
        for i in range(3):
            k.box((1.2 - 0.24 * i, 0.16 + 0.03 * i, 0.4), (0, 0, 0), ("stoneage_ochre", "stoneage_yellow", "stoneage_slab")[i], 0.05,
                  M=Matrix.Translation((-2.6 + e * (1.2 - 0.1 * i), 0.4, 5.33 - 0.4 * i)) @ Matrix.Rotation(-e * 0.3, 4, "Y"))
    k.lathe([(0.8, 0), (0.95, 0.3), (0.95, 0.5), (0.4, 0.45)], 11, "stoneage_rock2", at=(-2.6, 0.4, zz - 0.02))
    flame(g, (-2.6, 0.4, zz + 0.35), 2.0, 0.6, "r_glow")
    fire(s, (-0.6, -2.55, 0), 0.72, 6, 3)
    for e in (-1, 1):                                       # and dinner is nearly ready
        log(k, (-0.6 + e * 1.25, -2.55, 0), (-0.6 + e * 1.12, -2.55, 1.9), 0.1, "stoneage_log2", "stoneage_log", 6)
    k.tube([(-2.1, -2.55, 1.82), (0.9, -2.55, 1.82)], 0.07, "stoneage_wood", 6)
    k.lathe([(0.15, -0.85), (0.44, -0.55), (0.52, 0.05), (0.38, 0.6), (0.14, 0.85)], 11, "stoneage_meat", M=Matrix.Translation((-0.6, -2.55, 1.82)) @ Y90)


def decorb(s):                                              # the news
    k, g = s.k, s.part("Glow")
    n = 9
    prof = [(-1.62, 0), (1.6, 0), (1.72, 1.3), (1.5, 2.7), (1.08, 3.9), (0.3, 4.35), (-0.7, 4.15), (-1.45, 3.0), (-1.75, 1.4)]
    M = Matrix.Translation((0, 0.65, 0)) @ Matrix.Rotation(-0.08, 4, "X")
    k.prism(prof, -0.36, 0.42, "stoneage_rock", axis="Y", bevel=0.12, M=M)
    k.prism([(x * 0.84, 0.32 + z * 0.84) for x, z in prof], -0.4, 0.0, "stoneage_slab", axis="Y", M=M)
    bison(k, M @ Matrix.Translation((0.08, -0.42, 2.78)), 0.98)
    hunter(k, M @ Matrix.Translation((0.62, -0.42, 1.18)), 0.74)
    swirl(k, M @ Matrix.Translation((-0.78, -0.42, 1.3)) @ X90, 0.42, 0.065, 1.75, 16, "stoneage_yellow")
    fire(s, (-0.95, -1.05, 0), 0.62, 6, 3)
    boulder(k, (1.35, -0.5, 0), (1.05, 0.95, 0.75), "stoneage_rock2", 7)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
_wood = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
MATERIALS = dict(a=_wood((184, 134, 86), (222, 176, 122)), b=_wood((200, 150, 98), (236, 192, 138)), c=_wood((166, 116, 74), (206, 156, 106)), beam=_wood((96, 60, 42), (140, 94, 64)),
                 trim=sol((168, 52, 32), (212, 84, 50), 0.6), stone=("stone", dict(c0=(150, 132, 114), c1=(206, 188, 164), mortar=(104, 82, 66), scale=0.52)),
                 block=sol((142, 126, 110), (200, 184, 162), 0.9), rock=sol((108, 96, 90), (158, 144, 132), 0.9))
LINE_ROPE = "stoneage_rope"
SWING = ("rope", "stoneage_rope")


def top(s):                                                 # fire, in the arms of two tusks
    k, g = s.k, s.part("Glow")
    k.lathe([(0.5, 0), (0.42, 0.25), (0.66, 0.7), (0.7, 0.92), (0.5, 0.86), (0, 0.8)], 10, "stoneage_rock")
    flame(g, (0, 0, 0.8), 1.6, 0.42, "r_glow")
    for i in range(3):
        a = TAU * i / 3 - math.pi / 2
        c, d = math.cos(a), math.sin(a)
        tusk(k, [(c * 0.5, d * 0.5, 0.02), (c * 0.8, d * 0.8, 0.7), (c * 0.78, d * 0.78, 1.45), (c * 0.45, d * 0.45, 2.05)], 0.15, 7, 3)
    lashing(k, Matrix.Translation((0, 0, 0.32)), 0.52, 0.26)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    if i % 2:                                               # a joint, curing
        k.lathe([(0, -1.02), (0.2, -0.96), (0.32, -0.68), (0.22, -0.36), (0.08, -0.24)], 10, "stoneage_meat", at=(x, 0, z))
        k.lathe([(0.07, -0.3), (0.06, -0.08)], 7, "stoneage_bone", at=(x, 0, z))
        for e in (-1, 1):
            ball(k, (x + e * 0.06, 0, z - 0.05), 0.09, "stoneage_bone", 7, 5)
    else:                                                   # an ember in a cage of hide
        g.lathe([(0, -0.84), (0.19, -0.7), (0.22, -0.42), (0, -0.24)], 9, "r_glow", at=(x, 0, z))
        k.lathe([(0.34, -0.42), (0.26, -0.16), (0.06, 0.02)], 8, "stoneage_hide2", at=(x, 0, z))
        for j in range(3):
            a = TAU * j / 3
            c, d = math.cos(a), math.sin(a)
            k.tube([(x + c * 0.3, d * 0.3, z - 0.4), (x + c * 0.32, d * 0.32, z - 0.66), (x, 0, z - 0.96)], [0.05, 0.05, 0.03], "stoneage_ivory", 5)


def emblem(s, M):
    k, g = s.k, s.part("Glow")
    k.lathe([(1.14, 0), (1.18, 0.1), (1.04, 0.2)], 13, "stoneage_slab", M=M @ X90)
    bison(k, M @ Matrix.Translation((0.0, -0.22, 0.0)), 0.74)
    torus(g, M @ Matrix.Translation((0, -0.17, 0)) @ X90, 1.0, 0.045, "r_glow", 24, 4)
