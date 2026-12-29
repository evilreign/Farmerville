"""Tier 22, Lodestone Loop: a chicken of lodestone and steel with a horseshoe magnet for a tail, and a course where
everything that is iron has come unstuck from the ground and stuck to something else."""
import math

import numpy as np

import race_chickens as C
from race_chickens import Part, RaceChicken, SIDES, bc, const_w, dress, mix, rgb, rot_x, smoothstep
from race_courses import B, Matrix, TAU, V, along, ball, cone, puddle, ring, sign, smooth, sol, spike, torus, vine  # noqa: F401
from race_courses2 import X90, Y90, bolt
from race_w2.drill import plate_wings

PAINTS = {
    "magnet_red": sol((186, 34, 40), (236, 72, 62), 0.6), "magnet_blue": sol((34, 78, 190), (78, 138, 246), 0.6),
    "magnet_tip": sol((178, 188, 204), (244, 248, 255), 0.6), "magnet_iron": sol((66, 70, 86), (112, 120, 142), 0.7),
    "magnet_dark": sol((44, 46, 62), (78, 82, 104), 0.7), "magnet_stone": sol((50, 48, 68), (98, 96, 126), 0.9),
    "magnet_steel": sol((124, 134, 154), (190, 200, 220), 0.7), "magnet_copper": sol((178, 88, 48), (242, 152, 96), 0.7),
    "magnet_fluid": sol((26, 24, 42), (58, 54, 90), 0.6),
}

THEME = dict(rooster="Magnus", chicken="Magnus", size=2.05, boost="SUPERCHARGED!",
             hits=dict(bale="STUCK!", hurdle="KA-CLANG!", mud="SLURP!", roller="COIL-LISION!"),
             sign="LODESTONE LOOP", signColor=(236, 240, 255), track=("Slate", ((92, 94, 112), (84, 86, 104))),
             infield=("Basalt", (62, 62, 80)), glow=(144, 96, 255), tint=(206, 200, 255))

FACE = (0.98, 0.17, -0.02)

RED, BLUE = (rgb(188, 32, 40), rgb(244, 82, 68)), (rgb(32, 74, 190), rgb(84, 146, 252))
TIP = (rgb(176, 186, 202), rgb(250, 252, 255))


class U:
    """A horseshoe: its bend round `at`, its legs up along the local z, lying in the local xz plane."""
    def __init__(self, at, rot, r, hw, hd, leg, tip):
        self.at, self.rot, self.r, self.hw, self.hd, self.leg, self.tip = np.array(at), rot, r, hw, hd, leg, tip

    def q(self, P):
        return (P - self.at) @ self.rot

    def world(self, p):
        return tuple(self.at + self.rot @ np.array(p))

    def sdf(self, P):
        x, y, z = self.q(P).T
        d = np.where(z < 0, np.abs(np.hypot(x, z) - self.r), np.abs(np.abs(x) - self.r)) - self.hw
        return bc.smax(bc.smax(d, np.abs(y) - self.hd, 0.02), z - self.leg, 0.015)

    def paint(self, P, N):
        x, y, z = self.q(P).T
        lit = smoothstep(-0.5, 0.8, N[:, 2])
        c = np.where((x < 0)[:, None], mix(RED[0], RED[1], lit), mix(BLUE[0], BLUE[1], lit))
        return np.where((z > self.leg - self.tip)[:, None], mix(TIP[0], TIP[1], lit), c)


class Bird(RaceChicken):
    """Magnus: iron follows him about. So do keys, spoons and one small gate."""
    VARIANTS = ["Magnus"]
    TARGET_TRIS = 5600
    TRIS = (2000, 8000)
    HI = (0.78, 0.9, 2.6)
    LO = (-0.78, -1.25, -0.03)
    IRIS = rgb(196, 142, 255)
    EYE = (0.032, 0.032, 0.035)
    DROP = ("comb", "wattle", "tail")
    PAL = dict(base=rgb(66, 70, 92), light=rgb(116, 124, 152), deep=rgb(38, 40, 58), neck=rgb(96, 104, 132), edge=rgb(150, 162, 186),
               tail=rgb(66, 70, 92), leg=rgb(168, 178, 198), beak=rgb(255, 178, 84), comb=rgb(212, 58, 50))
    TAIL = U((0, -0.66, 1.46), rot_x(12), 0.27, 0.115, 0.1, 0.5, 0.2)
    COMB = U((0, 0.35, 1.875), bc.rot_z(-90), 0.115, 0.05, 0.052, 0.15, 0.085)
    BARS = (((0.47, 0.0, 1.3), (0.074, 0.21, 0.074), 20, -16), ((0.33, -0.14, 1.6), (0.064, 0.16, 0.064), -24, 14))

    def build_parts(self):
        return plate_wings(self, super().build_parts())

    def extras(self):
        tail, head = const_w(Tail1=0.5, Tail2=0.5), const_w(Head=1)
        out = [Part("rump", C.cone((0, -0.36, 1.06), (0, -0.56, 1.16), 0.17, 0.09), 0.06, tail, "steel", tau=0.01),
               Part("tailU", self.TAIL.sdf, 0.0, tail, "tailU", tau=0.006), Part("combU", self.COMB.sdf, 0.0, head, "combU", tau=0.006)]
        t, c = self.TAIL, self.COMB                         # what jumps from pole to pole
        for h in (0.15, 0.33):
            pts = [t.world((math.cos(a) * t.r, 0, t.leg - 0.02 + math.sin(a) * h)) for a in np.linspace(math.pi, 0, 17)]
            out.append(Part("arc", (lambda pts: lambda P: bc.sd_capsule_path(P, pts, [0.036] * 17))(pts), 0.0, tail, "arc", tau=0.005))
        for zz in (0.02, 0.13):                             # two turns of copper round each leg of it
            out.append(Part("coil", (lambda zz: lambda P: bc.smax(np.maximum(np.abs(np.abs(t.q(P)[:, 0]) - t.r) - t.hw, np.abs(t.q(P)[:, 1]) - t.hd) - 0.032, np.abs(t.q(P)[:, 2] - zz) - 0.036, 0.02))(zz), 0.0, tail, "coil", tau=0.006))
        arc = [c.world((math.cos(a) * c.r, 0, c.leg - 0.01 + math.sin(a) * 0.1)) for a in np.linspace(math.pi, 0, 13)]
        out.append(Part("arc", lambda P: bc.sd_capsule_path(P, arc, [0.031] * 13), 0.0, head, "arc", tau=0.005))
        for sx in (-1, 1):                                  # iron that can't leave him alone
            for (x, y, z), half, a, b in self.BARS:
                R = bc.rot_y(sx * b) @ rot_x(a)
                out.append(Part("plate", (lambda at, half, R: lambda P: bc.sd_roundbox(P, at, half, 0.012, R))((sx * x, y, z), half, R), 0.0, const_w(Spine=1), "plate", tau=0.006))

        def breast(P):                                      # a steel keel over the chest
            d = np.abs(self.torso_sdf(P) - 0.012) - 0.022
            return bc.smax(d, np.maximum(0.2 - P[:, 1], np.abs(P[:, 0]) - 0.13 - 0.35 * (P[:, 2] - 0.8)), 0.02)
        out.append(Part("breast", breast, 0.0, const_w(Chest=0.7, Spine=0.3), "steel", tau=0.008))
        return out + [C.collar("steel", 1.2, 0.04, 0.012)]

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.5, 0.8, N[:, 2])
        rng = np.random.default_rng(3)                      # broken lodestone: big flat faces
        dirs = rng.normal(size=(30, 3))
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        k = np.argmax(N @ dirs.T, 1)
        tone = rng.uniform(0, 1, 30)[k]
        rock = np.isin(region, ["body", "drum", "neck", "head"])
        stone = mix(mix(rgb(42, 42, 64), rgb(116, 122, 158), tone), rgb(146, 154, 188), 0.35 * lit)
        col = np.where(rock[:, None], stone, col)
        wing = region == "wing"                             # a pole on either side, silver at the end of it
        top = smoothstep(0.78, 1.12, z)
        c = np.where((x < 0)[:, None], mix(RED[0], RED[1], top), mix(BLUE[0], BLUE[1], top))
        c = mix(c, mix(rgb(140, 150, 172), rgb(206, 214, 230), top), smoothstep(-0.192, -0.2, y + 0.35 * (z - 0.97)))
        col = np.where(wing[:, None], c, col)
        for name, u in (("tailU", self.TAIL), ("combU", self.COMB)):
            col = np.where((region == name)[:, None], u.paint(P, N), col)
        return dress(col, region, N, {"coil": (rgb(176, 88, 50), rgb(246, 158, 100)), "steel": (rgb(112, 122, 146), rgb(188, 198, 220)), "plate": (rgb(92, 98, 118), rgb(172, 182, 206)), "arc": (rgb(200, 150, 255), rgb(238, 216, 255))})


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def bar(k, rows, w, d, key, caps=True):
    """A square bar with its edges taken off, along rows of (point, direction across): w across, d along the other way."""
    c = min(w, d) * 0.16
    prof = [(-w + c, -d), (w - c, -d), (w, -d + c), (w, d - c), (w - c, d), (-w + c, d), (-w, d - c), (-w, -d + c)]
    out = []
    for i, (p, a) in enumerate(rows):
        q = (rows[min(i + 1, len(rows) - 1)][0] - rows[max(i - 1, 0)][0]).normalized()
        a = Vector_(a)
        b = q.cross(a).normalized()
        out.append([p + a * u + b * v for u, v in prof])
    k.loft(out, key, caps)


def Vector_(a):
    return V(a[0], a[1], a[2]).normalized()


def shoe(k, M, r, w, d, leg, tip, n=7, red="magnet_red", blue="magnet_blue", squash=1.0):
    """A horseshoe magnet in M's XZ plane, its poles up, the bend r round the origin; w and d are half its thickness."""
    R = M.to_3x3()
    for e, key in ((-1, red), (1, blue)):
        rows = [(M @ V(math.sin(a) * r * e, 0, -math.cos(a) * r * squash), R @ V(math.sin(a) * e, 0, -math.cos(a))) for a in [math.pi / 2 * i / n for i in range(n + 1)]]
        rows.append((M @ V(e * r, 0, leg - tip), R @ V(e, 0, 0)))
        bar(k, rows, w, d, key)
        bar(k, [(M @ V(e * r, 0, leg - tip - 0.02 * w), R @ V(e, 0, 0)), (M @ V(e * r, 0, leg), R @ V(e, 0, 0))], w * 1.05, d * 1.05, "magnet_tip")


def coil(k, M, r, h, turns, t, key="magnet_copper", n=16, sides=6, sy=1.0):
    """Thick wire wound round M's Z."""
    N = int(turns * n)
    k.tube([M @ V(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r * sy, h * i / N) for i in range(N + 1)], t, key, sides)


def girder(k, M, L, w=0.3, h=0.42, key="magnet_iron"):
    """An I-beam along M's X."""
    t = 0.24 * w
    k.box((L, w * 2, t * 2), (0, 0, h), key, 0.03, M=M)
    k.box((L, w * 2, t * 2), (0, 0, -h), key, 0.03, M=M)
    k.box((L * 0.99, t * 2, h * 2), (0, 0, 0), key, 0, M=M)


def slab(k, at, size, key, a=0.0, b=0.0, c=0.0, bevel=0.1):
    k.box(size, (0, 0, 0), key, bevel, M=Matrix.Translation(at) @ Matrix.Rotation(c, 4, "Z") @ Matrix.Rotation(b, 4, "Y") @ Matrix.Rotation(a, 4, "X"))


def letter(k, M, which, q, key="magnet_dark"):
    segs = {"N": [((-0.6, -1), (-0.6, 1)), ((-0.6, 1), (0.6, -1)), ((0.6, -1), (0.6, 1))],
            "S": [((0.6, 1), (-0.6, 1)), ((-0.6, 1), (-0.6, 0)), ((-0.6, 0), (0.6, 0)), ((0.6, 0), (0.6, -1)), ((0.6, -1), (-0.6, -1))]}[which]
    for i, (a, b) in enumerate(segs):                       # each a hair prouder than the last, or their faces flicker
        k.beam(M @ V(a[0] * q, -0.02 * (i % 2), a[1] * q), M @ V(b[0] * q, -0.02 * (i % 2), b[1] * q), 0.36 * q, 0.16, M.to_3x3() @ V(0, -1, 0), key, 0.0, ext=0.18 * q)


def field(g, pts, t, per=6, sides=5):
    g.tube(*smooth(pts, [t] * len(pts), per), "r_glow", sides)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # two magnets with an iron bar between them that touches neither
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        M = Matrix.Translation((e * 1.66, 0, 1.02)) @ Matrix.Rotation(-e * math.pi / 2, 4, "Y")
        shoe(k, M, 0.62, 0.24, 0.3, 0.62, 0.3, 5)
        k.box((1.0, 1.1, 0.18), (e * 1.74, 0, 0.09), "magnet_dark", 0.05)
    slab(k, (0, 0, 1.32), (1.84, 0.4, 0.4), "magnet_steel", 0.0, 0.0, 0.0, 0.06)
    for e, key in ((-1, "magnet_red"), (1, "magnet_blue")):
        slab(k, (e * 0.66, 0, 1.32), (0.34, 0.46, 0.46), key, 0, 0, 0, 0.05)
    for z, up in ((1.66, 0.16), (0.42, 0.28)):
        field(g, [(-1.02, 0, z), (-0.5, 0, z + up * 0.75), (0, 0, z + up), (0.5, 0, z + up * 0.75), (1.02, 0, z)], 0.055, 3)


def bale(s):                                                # a lifting magnet that won't give back what it has lifted
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0, 0, 2.72)) @ Matrix.Rotation(math.pi, 4, "Y")
    shoe(k, M, 1.28, 0.42, 0.55, 2.6, 0.75, 7)
    for e in (-1, 1):
        coil(k, Matrix.Translation((e * 1.28, 0, 1.15)), 0.66, 1.15, 3, 0.14, n=12, sy=1.12)
    slab(k, (0, 0.05, 1.15), (1.6, 1.7, 1.7), "magnet_iron", 0.0, 0.12, 0.2, 0.16)
    slab(k, (0.05, 0.0, 2.5), (1.15, 1.2, 0.72), "magnet_steel", 0.0, -0.2, -0.3, 0.12)
    for x, y, z, q, b in ((-1.68, -0.62, 0.46, 0.85, 0.2), (1.7, -0.6, 0.4, 0.75, -0.25)):
        slab(k, (x, y, z), (q, q, q), "magnet_dark", 0.1, b, b * 2, 0.1)
    girder(k, Matrix.Translation((0, 0.85, 0.42)) @ Matrix.Rotation(0.1, 4, "Z"), 4.1, 0.22, 0.32, "magnet_steel")
    field(g, [(-1.62, -0.3, 3.6), (-0.95, -0.4, 4.25), (0, -0.45, 4.5), (0.95, -0.4, 4.25), (1.62, -0.3, 3.6)], 0.075, 4)


def mud(s):                                                 # iron that has melted and still feels the pull
    k, g = s.k, s.part("Glow")
    puddle(s, "magnet_fluid", "magnet_stone", seed=5, wob=0.07)
    P_ = (Matrix.Translation((-0.1, 0.1, 0.25)) @ Matrix.Rotation(0.4, 4, "Z") @ Matrix.Rotation(math.pi / 2 + 0.05, 4, "X"))
    shoe(k, P_, 0.5, 0.2, 0.17, 0.75, 0.25, 5)
    for q in (0.86, 1.2, 1.55):                             # waves in it, one inside the other
        torus(g, Matrix.Translation((0, 0, 0.13)) @ Matrix.Diagonal((1, 1.3, 1, 1)), q, 0.045, "r_glow", 26, 4)
    for x, y, q in ((-1.85, 1.75, 0.6), (1.95, -1.5, 0.66)):
        slab(k, (x, y, q * 0.36), (q, q, q * 0.62), "magnet_iron", 0.12, 0.1, x, 0.07)


def boost(s):
    k, g = s.k, s.part("Glow")
    shoe(k, Matrix.Translation((0, 0, 0.75)), 0.45, 0.2, 0.22, 1.35, 0.4, 7)
    bolt(g, Matrix.Translation((0, 0, 1.55)), 0.62, t=0.1)
    pts = [(math.cos(a) * 0.45, 0, 2.12 + math.sin(a) * 0.6) for a in [math.pi - math.pi * i / 8 for i in range(9)]]
    g.tube(pts, 0.055, "r_glow", 5)


def roller(s):                                              # a reel of copper between two poles
    k, g = s.k, s.part("Glow")
    c = Matrix.Translation((0, 0, 1.9)) @ X90               # local z looks at -Y
    for e, a, b in ((1, "magnet_red", "magnet_blue"), (-1, "magnet_blue", "magnet_red")):
        for i in range(4):                                  # quarters, so you see it turn
            a0, n = TAU * i / 4 + 0.4, 6
            rim = [V(math.cos(a0 + TAU / 4 * j / n), math.sin(a0 + TAU / 4 * j / n), 0) for j in range(n + 1)]
            rows = [[c @ V(p.x * q, p.y * q, e * z) for p in rim] + [c @ V(p.x * 0.4, p.y * 0.4, e * z) for p in reversed(rim)] for q, z in ((1.9, 0.72), (1.9, 1.02), (1.8, 1.12))]
            k.loft(rows, a if i % 2 == 0 else b)
        k.lathe([(0.62, e * 0.7), (0.62, e * 1.28), (0.46, e * 1.4), (0, e * 1.42)], 14, "magnet_tip", M=c, caps=False)
        torus(g, c @ Matrix.Translation((0, 0, e * 1.14)), 1.15, 0.07, "r_glow", 20, 4)
    prof = [(1.2, -0.75)]
    for i in range(4):
        z = -0.56 + 0.375 * i
        prof += [(1.34, z - 0.17), (1.52, z), (1.34, z + 0.17)]
    k.lathe(prof + [(1.2, 0.75)], 20, "magnet_copper", M=c)


def rail(s):
    k, g = s.k, s.part("Glow")
    k.box((1.1, 1.1, 0.4), (-4.0, 0, 0.2), "magnet_dark", 0.08)
    k.box((0.66, 0.66, 1.9), (-4.0, 0, 1.2), "magnet_iron", 0.07)
    shoe(k, Matrix.Translation((-4.0, 0, 2.62)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Z"), 0.36, 0.17, 0.2, 0.7, 0.25, 4)
    for e, key in ((-1, "magnet_red"), (1, "magnet_blue")):  # the top rail is one long bar magnet
        slab(k, (e * 1.9, 0, 1.78), (3.62, 0.36, 0.46), key, bevel=0.06)
        k.box((0.24, 0.42, 0.52), (e * 3.62, 0, 1.78), "magnet_tip", 0.04)
    k.box((0.5, 0.46, 0.56), (0, 0, 1.78), "magnet_tip", 0.05)
    girder(k, Matrix.Translation((0, 0, 0.55)), 7.5, 0.17, 0.2, "magnet_iron")
    coil(k, Matrix.Translation((-0.5, 0, 0.55)) @ Y90, 0.36, 1.0, 3, 0.085, n=10, sides=5)
    for e in (-1, 1):
        field(g, [(e * 0.25, 0, 1.5), (e * 0.9, 0, 1.12), (e * 2.0, 0, 0.98), (e * 3.0, 0, 1.12), (e * 3.6, 0, 1.5)], 0.055, 3, 4)


def arch(s):                                                # the arch is the magnet
    k, g = s.k, s.part("Glow")
    ax, bz, z0 = 10.35, 7.7, 9.0                            # the middle of its bend
    for e, key in ((-1, "magnet_red"), (1, "magnet_blue")):
        rows = [(V(e * ax, 0, 2.9), V(e, 0, 0)), (V(e * ax, 0, z0), V(e, 0, 0))]
        for i in range(1, 13):
            a = math.pi / 2 * i / 12
            rows.append((V(e * math.cos(a) * ax, 0, z0 + math.sin(a) * bz), V(e * math.cos(a) / ax, 0, math.sin(a) / bz)))
        bar(k, rows, 1.12, 1.25, key)
        bar(k, [(V(e * ax, 0, 0.7), V(e, 0, 0)), (V(e * ax, 0, 2.95), V(e, 0, 0))], 1.17, 1.32, "magnet_tip")
        k.box((3.7, 4.0, 0.75), (e * 11.05, 0, 0.37), "magnet_dark", 0.16)
        coil(k, Matrix.Translation((e * ax, 0, 4.0)), 1.62, 3.0, 5, 0.3, n=14, sides=6, sy=1.08)
        for q, z1, z2 in ((13.4, 3.2, 8.7), (14.4, 1.9, 10.6)):  # field lines, out one side
            field(g, [(e * 11.4, 0, z1), (e * (q - 0.6), 0, z1 + 0.9), (e * q, 0, (z1 + z2) / 2), (e * (q - 0.6), 0, z2 - 0.9), (e * 11.3, 0, z2)], 0.11, 4)
        slab(k, (e * 12.9, -0.5, 4.9), (1.5, 1.5, 1.5), "magnet_iron", 0.4, e * 0.35, 0.5, 0.14)     # and what is caught in them
        slab(k, (e * 13.0, 0.3, 7.7), (0.9, 0.9, 0.9), "magnet_steel", 0.5, e * 0.6, 0.2, 0.09)
        girder(k, Matrix.Translation((e * 12.35, -1.1, 2.6)) @ Matrix.Rotation(e * 1.2, 4, "Y"), 5.0, 0.36, 0.46, "magnet_steel")
        # stuck to the top of it, every which way
        slab(k, (e * 8.7, -0.2, 15.35), (1.7, 1.9, 1.1), "magnet_iron", 0.1, e * 0.95, 0.3, 0.14)
        k.box((0.24, 0.24, 2.6), (e * 4.9, -0.6, 13.6), "magnet_steel", 0.03)
        letter(k, Matrix.Translation((e * ax, -1.36, 1.8)), "N" if e < 0 else "S", 0.62)
        a = 0.86                                            # a silver band on each shoulder
        k.box((0.6, 2.72, 2.46), (0, 0, 0), "magnet_tip", 0.1, M=Matrix.Translation((e * math.cos(a) * ax, 0, z0 + math.sin(a) * bz)) @ Matrix.Rotation(e * math.atan2(math.cos(a) * bz, math.sin(a) * ax) + 0, 4, "Y"))
    slab(k, (0, 0, z0 + bz), (1.0, 2.75, 2.5), "magnet_tip", bevel=0.12)
    girder(k, Matrix.Translation((-3.6, 0.2, 16.95)) @ Matrix.Rotation(-0.26, 4, "Y") @ Matrix.Rotation(0.2, 4, "Z"), 4.4, 0.36, 0.42, "magnet_steel")
    slab(k, (3.9, 0, 16.85), (1.4, 1.6, 1.3), "magnet_iron", 0.0, 0.32, 0.4, 0.13)
    sign(s, 11.1, key="magnet_dark", frame="magnet_steel", y=-0.9)


def decora(s):                                              # the mother lode, held up by nothing at all
    k, g = s.k, s.part("Glow")
    s.rock((6.6, 5.4, 1.5), (0, 0, 0), "magnet_stone")
    shoe(k, Matrix.Translation((0, 0, 3.0)), 2.1, 0.62, 0.75, 2.7, 0.95, 9)
    for e in (-1, 1):
        coil(k, Matrix.Translation((e * 2.1, 0, 3.0)), 0.98, 1.3, 3, 0.18, n=12, sy=1.12)
        field(g, [(e * 2.1, 0, 5.75), (e * 2.75, 0, 6.8), (e * 2.7, 0, 8.4), (e * 1.7, 0, 9.4)], 0.09, 4)
        field(g, [(e * 1.6, 0, 5.75), (e * 1.2, 0, 6.05), (e * 0.8, 0, 6.5)], 0.08, 3)
    rock(k, (0, 0, 7.9), 2.05, 1.6, "magnet_stone", 4)
    girder(k, Matrix.Translation((0.5, -0.95, 8.3)) @ Matrix.Rotation(-0.5, 4, "Y"), 4.6, 0.34, 0.44, "magnet_steel")
    slab(k, (-1.5, -0.7, 9.0), (1.2, 1.2, 1.2), "magnet_iron", 0.4, 0.5, 0.2, 0.12)
    slab(k, (0.3, 0.2, 9.75), (1.6, 1.3, 0.5), "magnet_steel", 0.15, -0.3, 0.3, 0.08)
    slab(k, (-3.1, -0.9, 6.2), (0.8, 0.8, 0.8), "magnet_iron", 0.5, 0.3, 0.6, 0.09)
    slab(k, (3.2, 0.5, 9.6), (0.7, 0.7, 0.7), "magnet_iron", 0.2, 0.7, 0.3, 0.08)
    slab(k, (-1.9, -2.0, 1.2), (1.2, 1.1, 1.0), "magnet_iron", 0.1, 0.2, 0.5, 0.12)


def rock(k, c, r, h, key, seed):
    """A broken stone hanging in the air."""
    rows = [(0.16, -h), (0.72, -h * 0.72), (1.0, h * 0.05), (0.8, h * 0.62), (0.3, h)]
    n, rng = 6, np.random.default_rng(seed)
    k.loft([[V(c[0] + math.cos(TAU * (j + 0.5 * (i % 2)) / n) * r * q * rng.uniform(0.84, 1.14), c[1] + math.sin(TAU * (j + 0.5 * (i % 2)) / n) * r * 0.82 * q * rng.uniform(0.84, 1.14), c[2] + z + rng.uniform(-0.12, 0.12) * h)
             for j in range(n)] for i, (q, z) in enumerate(rows)], key, bevel=0.07)


def decorb(s):                                              # somebody left a hammer too near
    k, g = s.k, s.part("Glow")
    s.rock((3.1, 2.6, 1.5), (0, 0, 0), "magnet_stone")
    M = Matrix.Translation((-0.25, 0.1, 1.0)) @ Matrix.Rotation(-0.16, 4, "Y")     # a bar magnet, standing
    for z, key in ((0.75, "magnet_red"), (2.15, "magnet_blue")):
        k.box((0.85, 0.7, 1.4), (0, 0, z), key, 0.08, M=M)
    k.box((0.92, 0.77, 0.2), (0, 0, 1.45), "magnet_tip", 0.03, M=M)
    k.box((0.92, 0.77, 0.3), (0, 0, 2.9), "magnet_tip", 0.06, M=M)
    letter(k, M @ Matrix.Translation((-0.06, -0.38, 2.15)), "S", 0.27, "magnet_tip")
    H = M @ Matrix.Translation((0.62, -0.12, 1.75)) @ Matrix.Rotation(1.15, 4, "Y")    # the hammer
    k.box((0.42, 0.42, 1.0), (0, 0, 0), "magnet_steel", 0.07, M=H @ Matrix.Rotation(-1.15 - 0.16, 4, "Y"))
    k.tube([H @ V(0, 0, 0.1), H @ V(0, 0, 1.35)], 0.1, "bark", 7)
    slab(k, (-1.15, -0.55, 1.35), (0.75, 0.75, 0.75), "magnet_iron", 0.3, 0.5, 0.4, 0.08)
    for e in (-1, 1):
        field(g, [M @ V(e * 0.2, 0, 3.05), M @ V(e * 0.95, 0, 3.35), M @ V(e * 1.35, 0, 2.2), M @ V(e * 0.95, 0, 0.75), M @ V(e * 0.4, 0, 0.6)], 0.07, 4)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
_wall = ("stone", dict(c0=(70, 72, 92), c1=(116, 120, 146), mortar=(44, 44, 60), scale=0.6))
MATERIALS = dict(a=sol((104, 110, 132), (148, 156, 180), 0.7), b=sol((92, 98, 120), (136, 144, 168), 0.7), c=sol((116, 122, 146), (160, 168, 192), 0.7),
                 beam=sol((48, 50, 68), (86, 90, 114), 0.7), trim=sol((186, 34, 40), (236, 72, 62), 0.6), stone=_wall,
                 block=sol((56, 58, 78), (98, 102, 128), 0.8), rock=sol((50, 48, 68), (98, 96, 126), 0.9))
LINE_ROPE = "magnet_copper"
SWING = ("chain", "magnet_steel")


def top(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(0.72, 0), (0.72, 0.2), (0.34, 0.34), (0.34, 0.5)], 12, "magnet_iron")
    shoe(k, Matrix.Translation((0, 0, 1.16)), 0.52, 0.22, 0.26, 1.05, 0.34, 6)
    ball(g, (0, 0, 1.62), 0.25, "r_glow", 10, 7)
    g.tube([(math.cos(a) * 0.52, 0, 2.2 + math.sin(a) * 0.36) for a in [math.pi - math.pi * i / 7 for i in range(8)]], 0.055, "r_glow", 5)


def hanging(s, x, z, i):
    k, g = s.k, s.part("Glow")
    turn = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 4 * (-1) ** i, 4, "Z")
    if i % 2:
        shoe(k, turn @ Matrix.Translation((0, 0, -0.42)) @ Matrix.Rotation(math.pi, 4, "Y"), 0.25, 0.1, 0.12, 0.5, 0.17, 4)
    else:                                                   # a lamp in a coil
        k.lathe([(0.3, -0.16), (0.3, -0.04), (0.12, 0.06)], 10, "magnet_iron", at=(x, 0, z))
        g.lathe([(0.15, -0.8), (0.15, -0.14)], 9, "r_glow", at=(x, 0, z))
        coil(k, Matrix.Translation((x, 0, z - 0.76)), 0.25, 0.56, 3, 0.06, n=9, sides=4)
        k.lathe([(0.2, -0.94), (0.28, -0.88), (0.28, -0.78)], 10, "magnet_iron", at=(x, 0, z))


def emblem(s, M):
    k, g = s.k, s.part("Glow")
    k.lathe([(1.16, 0), (1.16, 0.12), (1.02, 0.18)], 20, "magnet_dark", M=M @ X90)
    shoe(k, M @ Matrix.Translation((0, -0.26, -0.22)), 0.46, 0.18, 0.16, 0.8, 0.26, 6)
    bolt(g, M @ Matrix.Translation((0, -0.24, 0.2)), 0.46, t=0.07)
