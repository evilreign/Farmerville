"""Tier 36, Solarius's Inner Sun: King Solarius, who lights the world inside the world. The last race and the grandest:
royal blue, warm gold and white-hot sunlight, golden domes, crystal gardens and two winged guardians who hold up the sun."""
import math

import numpy as np

from race_courses import TAU, V, along, puddle, puff, sign, sol, spike, torus, vine
from race_courses2 import X90, ball
from race_chickens import Part, RaceChicken, SIDES, bc, const_w, mix, path, rgb, smoothstep
from race_w2.phoenix import Blade, plume, ramp
from race_w2.vimana import turned
from mathutils import Matrix

Tr, Rot = Matrix.Translation, Matrix.Rotation
FLIP = Matrix.Diagonal((-1, 1, 1, 1))

PAINTS = {
    "sun_gold": sol((222, 134, 20), (255, 190, 48), 0.6), "sun_amber": sol((184, 92, 16), (226, 134, 34), 0.6),
    "sun_pale": sol((255, 206, 92), (255, 236, 158), 0.5), "sun_white": sol((240, 224, 190), (255, 250, 232), 0.5),
    "sun_blue": sol((24, 44, 138), (46, 86, 204), 0.6), "sun_night": sol((14, 24, 84), (28, 48, 136), 0.6),
    "sun_crystal": sol((70, 128, 236), (164, 208, 255), 0.5), "sun_turq": sol((22, 164, 176), (84, 220, 214), 0.5),
    "sun_pool": sol((36, 74, 168), (84, 138, 220), 0.4), "sun_shine": sol((150, 196, 244), (214, 236, 255), 0.4),
}
THEME = {
    "rooster": "King Solarius", "chicken": "Solarius", "size": 2.5, "boost": "SUNRISE!",
    "hits": {"bale": "SHATTERED!", "hurdle": "SUNSET!", "mud": "SUN-SOAKED!", "roller": "SUNBURNED!"},
    "sign": "THE INNER SUN", "signColor": (255, 232, 140),
    "track": ("Marble", ((238, 200, 120), (228, 188, 106))), "infield": ("Slate", (30, 48, 128)),
    "glow": (255, 208, 84), "tint": (250, 208, 120),
}
FACE = (1.3, 0.2, -0.02)
WHITE, HOT, SUNNY, GOLDEN, AMBER, UMBER = rgb(255, 246, 222), rgb(255, 254, 240), rgb(255, 214, 96), rgb(255, 168, 28), rgb(240, 122, 18), rgb(204, 98, 20)
BLUE, NIGHT, SKY, TURQ = rgb(34, 66, 190), rgb(18, 34, 116), rgb(70, 120, 236), rgb(38, 206, 200)


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Bird(RaceChicken):
    """King Solarius: six wings, a sun behind his head, and a mantle that has never once been stepped on."""
    VARIANTS = ["Solarius"]
    TARGET_TRIS = 6600
    TRIS = (2000, 8000)
    LO, HI = (-0.82, -1.45, -0.03), (0.82, 0.85, 2.55)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(56, 120, 255)
    EYE = (0.032, 0.032, 0.035)
    PAL = dict(base=WHITE, light=HOT, deep=rgb(240, 200, 128), neck=WHITE, edge=SUNNY, tail=WHITE, leg=rgb(250, 176, 44), beak=rgb(255, 176, 40), comb=GOLDEN)
    HALO, FACING = np.array((0.0, 0.17, 1.7)), np.array((0.0, 1.0, 0.0))
    # the wings: (name, where they grow, their feathers' angles and lengths, how far out they reach, how much they beat)
    WINGS = (("A", (0.28, 0.0, 1.10), ((81, 1.02), (65, 1.08), (48, 0.92)), 0.42, 0.35),
             ("B", (0.30, -0.06, 0.99), ((20, 1.0), (5, 0.98), (-10, 0.82)), 0.40, 0.42),
             ("C", (0.27, -0.10, 0.86), ((-33, 0.68), (-49, 0.64), (-65, 0.5)), 0.36, 0.22))
    FAN = (np.array((0.0, -0.40, 1.10)), np.array((0.0, -0.60, 0.80)))

    def extras(self):
        out, self.blades, self.roots = [], {}, {}
        w = const_w(Head=1)

        def blade(name, region, pts, widths, normal, bones, thick, k=0.01):
            b = Blade(pts, widths, thick, normal)
            self.blades.setdefault(region, []).append(b)
            out.append(Part(name, b, k, bones, region, tau=0.008))
        # The sun behind his head: a disc with a raised rim, and nine broad rays; none points down at his neck.
        out.append(Part("disc", turned(self.HALO, self.FACING, [(0.27, -0.028), (0.285, -0.022), (0.285, 0.022), (0.27, 0.028)]), 0.0, w, "disc", tau=0.006))
        for i in range(9):
            a, L = math.radians(-26 + 29 * i), (0.45 if i % 2 else 0.56)
            d = np.array((math.cos(a), 0.0, math.sin(a)))
            pts = [self.HALO + d * r for r in (0.26, 0.31, 0.26 + (L - 0.26) * 0.6, L)]
            blade("ray%d" % i, "ray", pts, [0.07, 0.076, 0.048, 0.012], self.FACING, w, 0.024, 0.004)
        out.append(Part("neckpin", path([(0, 0.21, 1.62), (0, 0.34, 1.6)], [0.05, 0.055]), 0.0, w, "gold"))
        # The crown: a flared band with five tall leaves, a blue cap that rises out of it, and a flame of sunlight on top.
        c = np.array((0, 0.375, 1.715))

        def crown(P):
            q = P - c
            r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 0], q[:, 1])
            leaf = np.abs(np.cos(a * 2.5)) ** 1.6
            return bc.smax(np.abs(r - 0.128 - 0.24 * np.maximum(q[:, 2], 0)) - 0.02, np.maximum(-q[:, 2] - 0.02, (q[:, 2] - 0.045 - 0.2 * leaf) * 0.5), 0.01)
        out.append(Part("cap", turned((0, 0.385, 1.71), (0, 0, 1), [(0.125, 0.0), (0.145, 0.1), (0.14, 0.2), (0.105, 0.3), (0.05, 0.37), (0.036, 0.4)]), 0.0, w, "cap", tau=0.006))
        out.append(Part("crown", crown, 0.0, w, "gold", tau=0.006))
        out.append(Part("tip", path([(0, 0.385, 2.07), (0, 0.385, 2.17), (0, 0.38, 2.37)], [0.058, 0.07, 0.014]), 0.0, w, "tip", tau=0.006))

        def mantle(P):                                      # over his back and shoulders, open at the breast
            x, y, z = P.T
            d = np.abs(self.torso_sdf(P) - 0.02) - 0.022
            low = 0.8 + 0.5 * np.maximum(y - 0.1, 0) - 0.1 * np.minimum(y + 0.1, 0)
            d = bc.smax(d, low - z, 0.02)
            return bc.smax(d, y - 0.3 + 0.35 * np.maximum(1.1 - z, 0), 0.02)
        out.append(Part("mantle", mantle, 0.0, lambda P: self.back_w(P), "mantle", tau=0.008))

        def ruff(P):                                        # its collar: gold, high behind
            d = bc.sd_roundcone(P, (0, 0.17, 0.98), (0, 0.29, 1.3), 0.275, 0.19)
            return bc.smax(d, np.abs(P[:, 2] - 1.19 + 0.55 * (P[:, 1] - 0.27)) - 0.06, 0.03)
        out.append(Part("ruff", ruff, 0.0, const_w(Neck=0.5, Chest=0.5), "ruff", tau=0.008))
        out.append(Part("clasp", turned((0, 0.455, 1.03), (0, 1, 0.12), [(0.118, -0.08), (0.118, 0.02), (0.1, 0.036), (0.08, 0.03), (0.05, 0.055), (0.004, 0.066)]), 0.0, const_w(Chest=1), "clasp", tau=0.006))
        for s, sx in SIDES.items():
            for name, root, feathers, reach, beat in self.WINGS:
                p0 = np.array(root) * (sx, 1, 1)
                region = "wing" + name
                bones = const_w(**{"Wing%s_%s" % (s, "Upper" if name == "A" else "Lower"): beat, "Chest": 1 - beat})
                self.roots[region] = p0 * (sx, 1, 1)
                n = np.array((sx * 0.9, reach, 0.0))
                for i, (angle, L) in enumerate(feathers):
                    a = math.radians(angle)
                    o = np.array((sx * reach, -0.9, 0.0))
                    d = o * math.cos(a) + np.array((sx * 0.3, 0, 1.0)) * math.sin(a) if a > 0 else o * math.cos(a) + np.array((0, 0, 1.0)) * math.sin(a)
                    d /= np.linalg.norm(d)
                    lift = np.cross(d, n) * sx
                    lift = lift / np.linalg.norm(lift) * (1 if name != "C" else -1)
                    q = 0.104 * (L / 0.95) ** 0.5
                    blade("f%s%s%d" % (name, s, i), region, [p0, p0 + d * L * 0.4 - lift * 0.03, p0 + d * L * 0.76 - lift * 0.01, p0 + d * L + lift * 0.07], [q * 0.65, q, q * 0.92, 0.016], n, bones, 0.028)
        # The fan: seven broad feathers, edged in turquoise.
        p0, up = self.FAN
        up = up / np.linalg.norm(up)
        back = np.cross(up, (1.0, 0, 0))
        for i in range(7):
            a = math.radians((i - 3) * 19.5)
            L = (1.16, 1.12, 1.0, 0.82)[abs(i - 3)]
            d = up * math.cos(a) + np.array((math.sin(a), 0, 0))
            blade("fan%d" % i, "fan", [p0 + d * 0.05, p0 + d * L * 0.45, p0 + d * L * 0.8 + back * 0.02, p0 + d * L + back * 0.06], [0.05, 0.115, 0.14, 0.045], back, const_w(Tail1=0.6, Tail2=0.4), 0.03)
        out.append(Part("rump", path([(0, -0.3, 1.04), (0, -0.44, 1.17)], [0.17, 0.09]), 0.05, const_w(Hips=0.5, Tail1=0.5), "rump"))
        return out

    @staticmethod
    def back_w(P):
        y = P[:, 1]
        h, c = np.clip(-y / 0.35, 0, 1), np.clip((y - 0.08) / 0.2, 0, 1)
        return {"Hips": h, "Chest": c, "Spine": 1 - h - c}

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.6, 0.85, N[:, 2])
        put = lambda col, m, c: np.where(m[:, None], c, col)
        glow = mix(mix(rgb(240, 194, 116), WHITE, smoothstep(-0.75, 0.05, N[:, 2])), HOT, smoothstep(0.3, 0.9, N[:, 2]))
        gold = mix(mix(UMBER, GOLDEN, smoothstep(-0.6, 0.25, N[:, 2])), SUNNY, smoothstep(0.35, 0.95, N[:, 2]))
        body = np.isin(region, ["body", "neck", "head", "drum"])
        col = put(col, body, glow)
        thigh = np.isin(region, ["body", "drum"]) * smoothstep(0.62, 0.42, z)                            # golden stockings
        col = mix(col, GOLDEN, 0.9 * thigh)
        col = put(col, region == "gold", gold)
        # The mantle: royal blue, a broad golden hem with a white line in it.
        m = region == "mantle"
        low = 0.8 + 0.5 * np.maximum(y - 0.1, 0) - 0.1 * np.minimum(y + 0.1, 0)
        edge = np.minimum(z - low, (0.3 - 0.35 * np.maximum(1.1 - z, 0) - y) * 0.95)
        col = put(col, m, mix(NIGHT, BLUE, lit))
        hem = m * smoothstep(0.1, 0.085, edge)
        col = mix(col, gold, hem)
        col = mix(col, HOT, m * smoothstep(0.024, 0.01, np.abs(edge - 0.088)))
        col = put(col, region == "rump", mix(NIGHT, BLUE, lit))
        r0 = region == "ruff"
        col = put(col, r0, gold)
        q = np.linalg.norm((P - np.array((0, 0.45, 1.03)))[:, [0, 2]], axis=1)
        col = put(col, region == "clasp", mix(mix(mix(HOT, SUNNY, smoothstep(0.0, 0.05, q)), BLUE, smoothstep(0.05, 0.062, q)), gold, smoothstep(0.08, 0.092, q)))
        # The crown's cap, its ribs of gold.
        a = np.arctan2(x, y - 0.385)
        rib = smoothstep(0.22, 0.14, np.abs(((a / (TAU / 5) + 0.0) % 1) - 0.5) * 2 * (np.hypot(x, y - 0.385) + 0.05) / 0.12)
        cap = region == "cap"
        col = put(col, cap, mix(NIGHT, SKY, lit * 0.8))
        col = mix(col, gold, cap * np.maximum(rib, smoothstep(2.05, 2.07, z)))
        col = put(col, region == "tip", mix(gold, HOT, smoothstep(2.15, 2.26, z)))
        # The sun: white-hot in the middle and behind, ringed in blue and gold.
        q = np.linalg.norm((P - self.HALO)[:, [0, 2]], axis=1)
        sun = ramp(q, [(0.0, HOT), (0.1, rgb(255, 250, 216)), (0.17, SUNNY), (0.19, GOLDEN)])
        sun = mix(mix(sun, BLUE, smoothstep(0.186, 0.2, q)), GOLDEN, smoothstep(0.232, 0.246, q))
        col = put(col, region == "disc", sun)
        col = put(col, region == "ray", ramp(q, [(0.28, AMBER), (0.34, GOLDEN), (0.43, SUNNY), (0.54, HOT)]))
        # The wings: blue at the shoulder, then gold, then sunlight, in clean bands round the joint.
        mirrored = np.abs(x)
        for name, _, feathers, _, _ in self.WINGS:
            m = region == "wing" + name
            if not m.any():
                continue
            p = np.stack([mirrored[m], y[m], z[m]], 1)
            t = np.linalg.norm(p - self.roots["wing" + name], axis=1) / max(L for _, L in feathers)
            c = ramp(t, [(0.0, NIGHT), (0.24, BLUE), (0.32, BLUE), (0.335, UMBER), (0.36, AMBER), (0.6, GOLDEN), (0.76, SUNNY), (0.92, HOT), (1.0, HOT)])
            c = mix(c, HOT, smoothstep(0.034, 0.014, np.abs(t - 0.335)))                                   # a white line where the blue ends
            col[m] = c * (0.9 + 0.1 * lit[m])[:, None]
        m = region == "fan"
        if m.any():
            p, best, e, t = P[m], np.full(m.sum(), 9e9), np.zeros(m.sum()), np.zeros(m.sum())
            for b in self.blades["fan"]:
                ti, u, _, _, W = b.where(p)
                d = b(p)
                n = d < best
                best[n], e[n], t[n] = d[n], (np.abs(u) / np.maximum(W, 0.03))[n], ti[n]
            r = np.linalg.norm(p - self.FAN[0], axis=1)
            c = ramp(r, [(0.0, NIGHT), (0.36, BLUE), (0.385, BLUE), (0.4, AMBER), (0.6, GOLDEN), (0.8, SUNNY), (0.95, HOT)])
            c = mix(c, HOT, smoothstep(0.034, 0.014, np.abs(r - 0.395)))
            c = mix(c, TURQ, np.maximum(smoothstep(0.66, 0.74, e), smoothstep(0.93, 0.95, t)) * smoothstep(0.42, 0.47, r))
            col[m] = c * (0.92 + 0.08 * lit[m])[:, None]
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def rays(k, key, M, r0, r1, n, w, t=0.08, a0=0.0, a1=TAU, long=1.0, edge=None):
    """Broad rays in M's XZ plane, thickest along the middle. Every other one reaches `long` times as far. edge: a paint for the tips."""
    whole = abs(a1 - a0 - TAU) < 1e-6
    for i in range(n):
        a = a0 + (a1 - a0) * i / (n if whole else max(n - 1, 1))
        R = r1 * (long if i % 2 else 1.0)
        F = M @ Rot(-a, 4, "Y")
        row = lambda u, h: [F @ V(u, 0, h), F @ V(u, -t * (0.35 + h / w), 0), F @ V(u, 0, -h), F @ V(u, t * (0.35 + h / w), 0)]
        cut = r0 + (R - r0) * 0.62
        k.loft([row(r0, w / 2), row(r0 + (R - r0) * 0.25, w * 0.54), row(cut, w * 0.3)], key, caps=True)
        k.loft([row(cut, w * 0.3), row(R, 0.008)], edge or key, caps=True)


def sundisc(k, g, M, r, t=0.12, sides=24, both=True):
    """A sun: a burning middle that swells out of a golden ring with a blue one in it. Looks along M's -Y (and +Y)."""
    k.lathe([(r * 0.7, -t), (r * 0.98, -t), (r, -t * 0.7), (r, t * 0.7), (r * 0.98, t), (r * 0.7, t)], sides, "sun_gold", M=M @ X90, closed=True)
    for e in ((1, -1) if both else (1,)):
        F = M @ (X90 if e > 0 else Rot(-math.pi / 2, 4, "X"))
        k.lathe([(r * 0.9, t * 0.95), (r * 0.88, t * 1.3), (r * 0.8, t * 1.3), (r * 0.78, t * 0.95)], sides, "sun_blue", M=F, caps=False)
        g.lathe([(r * 0.74, t * 0.5), (r * 0.66, t * 1.3), (r * 0.36, t * 2.2), (0, t * 2.6)], sides, "r_glow", M=F, caps=False)


DOME = ((1.0, 0.0), (1.07, 0.16), (1.04, 0.36), (0.88, 0.58), (0.6, 0.78), (0.3, 0.92), (0.12, 1.02), (0.06, 1.14))


def dome(k, g, at, r, h, key="sun_gold", sides=16, orb=True, band="sun_blue"):
    """Round and golden on a blue band, a small sun on its tip."""
    x, y, z = at
    k.lathe([(r * 1.0, -0.14 * r), (r * 1.12, -0.09 * r), (r * 1.12, 0.05 * r), (r * 0.95, 0.09 * r)], sides, band, at=at)
    k.lathe([(q * r, t * h) for q, t in DOME], sides, key, at=(x, y, z + 0.04 * r))
    if orb:
        ball(g, (x, y, z + h * 1.14 + r * 0.17), r * 0.18, "r_glow", 8, 5)


def column(k, at, h, r, sides=12, shaft="sun_white", bands=(0.5,)):
    x, y, z = at
    k.lathe([(r * 1.5, 0), (r * 1.5, r * 0.45), (r * 1.15, r * 0.75)], sides, "sun_gold", at=at)
    k.lathe([(r * 1.05, r * 0.7), (r * 0.88, h - r * 0.7)], sides, shaft, at=at, caps=False)
    k.lathe([(r * 0.86, h - r * 0.8), (r * 1.3, h - r * 0.35), (r * 1.4, h - r * 0.2), (r * 1.4, h)], sides, "sun_gold", at=at)
    for b in bands:
        q = r * (1.05 - 0.17 * b)
        k.lathe([(q, -r * 0.3), (q * 1.12, -r * 0.2), (q * 1.12, r * 0.2), (q, r * 0.3)], sides, "sun_blue", at=(x, y, z + h * b), caps=False)


def crystal(k, at, d, h, r, key="sun_crystal"):
    spike(k, at, d, h, r, key, 6, 1.1)


def sunwing(k, M, q, n=6, up=1.35, out=0.0, stay=0.16, long=0.62):
    """A guardian's wing reaching along M's +X: long golden feathers that end in white, short blue ones over them."""
    arm = lambda t: V(q * 0.62 * t, 0, q * 0.24 * math.sin(t * math.pi * 0.7))
    lean = lambda t: up + (out - up) * t
    for i in range(n):
        t = i / (n - 1)
        p = arm(0.1 + 0.9 * t)
        plume(M @ Tr((0, 0.016 * q * (-1) ** i, 0)), (p.x, p.z), lean(t), q * long * (0.72 + 0.28 * math.sin(t * math.pi * 0.7)), q * stay, [(k, "sun_amber", 0.2), (k, "sun_gold", 0.62), (k, "sun_white", 1.0)], 0.12, 0.03 * q)
    for i in range(n - 1):
        t = (i + 0.5) / (n - 1)
        p = arm(0.1 + 0.9 * t)
        plume(M @ Tr((0, -0.045 * q, 0)), (p.x, p.z - 0.03 * q), lean(t), q * long * 0.46, q * stay * 0.95, [(k, "sun_blue", 0.8), (k, "sun_turq", 1.0)], 0.1, 0.026 * q)
    k.tube([M @ (arm(t / 5) + V(0, -0.06 * q, 0)) for t in range(6)], [q * w for w in (0.06, 0.07, 0.064, 0.054, 0.042, 0.02)], "sun_gold", 5)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # a sunset between two pillars
    k, g = s.k, s.part("Glow")
    for x in (-2.2, 2.2):
        column(k, (x, 0, 0), 1.5, 0.27, 10, bands=(0.45,))
        dome(k, g, (x, 0, 1.56), 0.27, 0.42, sides=10)
    k.box((4.0, 0.4, 0.24), (0, 0, 1.42), "sun_gold", 0.05)
    k.box((3.95, 0.5, 0.12), (0, 0, 1.24), "sun_blue", 0.03)
    k.box((4.0, 0.2, 0.16), (0, 0, 0.32), "sun_gold", 0.03)
    M = Tr((0, 0, 1.18))
    n = 14                                                  # half a sun, hanging under the bar
    half = lambda r, y: [M @ V(math.cos(-math.pi * i / n) * r, y, math.sin(-math.pi * i / n) * r) for i in range(n + 1)]
    g.loft([half(0.4, -0.16), half(0.4, 0.16)], "r_glow")
    k.loft([half(0.5, -0.1), half(0.5, 0.1)], "sun_gold")
    rays(k, "sun_gold", M, 0.52, 0.8, 5, 0.3, 0.08, -math.pi * 0.94, -math.pi * 0.06, 1.0)


def bale(s):                                                # a crystal as tall as a house
    k, g = s.k, s.part("Glow")
    k.lathe([(2.1, 0), (2.12, 0.3), (1.85, 0.42), (1.8, 0.75), (1.5, 0.8)], 16, "sun_gold")
    k.lathe([(2.0, 0.42), (2.06, 0.5), (1.98, 0.68), (1.84, 0.7)], 16, "sun_blue", caps=False)
    crystal(k, (0, 0.15, 0.6), (0, 0, 1), 3.95, 0.92, "sun_crystal")
    for a, h, r, key in ((0.55, 2.7, 0.52, "sun_blue"), (2.6, 2.9, 0.54, "sun_blue"), (4.05, 1.9, 0.44, "sun_white"), (5.4, 2.2, 0.46, "sun_turq"), (1.57, 2.4, 0.5, "sun_white")):
        c, d = math.cos(a), math.sin(a)
        crystal(k, V(c * 1.02, d * 0.95, 0.55), (c * 0.34, d * 0.34, 1), h, r, key)
    crystal(g, V(0.05, -1.05, 0.55), (0.02, -0.3, 1), 1.7, 0.36, "r_glow")
    torus(k, Tr((0, 0.1, 2.35)) @ Rot(0.22, 4, "Y") @ Rot(0.12, 4, "X"), 1.62, 0.11, "sun_gold", 24, 6)


def mud(s):                                                 # still water that shows you the sun
    k, g = s.k, s.part("Glow")
    puddle(s, "sun_pool", "sun_white", seed=5, wob=0.07)
    # The reflected sun, broken into strips by the ripples: deep and wet, not a thing to step on.
    for i, (y, w, h, dx) in enumerate(((1.15, 0.62, 0.2, 0.0), (0.78, 0.98, 0.24, 0.1), (0.36, 1.1, 0.24, -0.08), (-0.06, 0.98, 0.22, 0.12), (-0.48, 0.74, 0.19, -0.1), (-0.9, 0.48, 0.16, 0.08), (-1.28, 0.28, 0.12, -0.04))):
        pts = [(-1, 0), (-0.7, 0.62), (0, 1), (0.7, 0.62), (1, 0), (0.7, -0.62), (0, -1), (-0.7, -0.62)]
        g.loft([[V(dx + a * w, y + b * h / 2 + 0.05 * math.sin(a * 3 + i), z) for a, b in pts] for z in (0.1, 0.145)], "r_glow")
    for a0, a1, r in ((0.35, 1.5, 1.62), (2.0, 3.0, 1.68), (3.5, 4.5, 1.6), (5.0, 5.9, 1.66)):          # broad ripples round it
        rows = []
        for j in range(8):
            t = j / 7
            a, w = a0 + (a1 - a0) * t, 0.015 + 0.1 * math.sin(math.pi * t)
            rows.append([V(math.cos(a) * (r + e * w), math.sin(a) * (r + e * w) * 1.28, z) for e, z in ((-1, 0.1), (0, 0.16), (1, 0.1))])
        k.loft(rows, "sun_shine")
    for x, y, w in ((-1.95, 1.7, 0.85), (2.05, -1.5, 0.95), (1.75, 2.1, 0.6)):
        s.rock((w, w * 0.85, w * 0.6), (x, y, 0), "sun_gold", kit=k)


def boost(s):                                               # a sunburst
    k, g = s.k, s.part("Glow")
    M = Tr((0, 0, 1.4))
    k.lathe([(0.3, -0.2), (0.47, -0.16), (0.47, 0.16), (0.3, 0.2)], 18, "sun_blue", M=M @ X90, closed=True)
    ball(g, (0, 0, 0), 0.4, "r_glow", 14, 8, 0.8, M @ X90)
    for i in range(8):                                      # tall ones up and down, short ones across
        a = TAU * i / 8
        rays(k, "sun_gold", M, 0.42, (0.7, 0.8, 1.4, 0.8)[i % 4], 1, 0.36, 0.13, a, a + 1, edge="sun_white" if i % 4 == 2 else "sun_pale")


def roller(s):                                              # a small sun, but still a sun
    k, g = s.k, s.part("Glow")
    c = Tr((0, 0, 1.9))
    ball(g, (0, 0, 0), 1.24, "r_glow", 18, 10, 1.0, c @ X90)
    for e in (-1, 1):                                       # golden bands round it, and a blue face at each end of its axle
        k.lathe([(1.16, 0.26), (1.31, 0.3), (1.25, 0.56), (1.08, 0.54)], 20, "sun_gold", M=c @ (X90 if e > 0 else Rot(-math.pi / 2, 4, "X")), closed=True)
        F = c @ (X90 if e > 0 else Rot(-math.pi / 2, 4, "X"))
        k.lathe([(0.74, 0.92), (0.72, 1.12), (0.54, 1.22), (0.5, 1.1)], 16, "sun_blue", M=F, closed=True)
        k.lathe([(0.3, 1.16), (0.26, 1.34), (0, 1.42)], 12, "sun_gold", M=F)
    for i in range(10):
        a = TAU * i / 10
        F = c @ Rot(a, 4, "Y")
        key, h = ("sun_gold", 1.9) if i % 2 else ("sun_amber", 1.78)
        k.loft([[F @ V(x * q, y * q, z) for x, y in ((-0.3, 0), (0, -0.27), (0.3, 0), (0, 0.27))] for q, z in ((1.0, 1.14), (0.9, 1.4), (0.42, h - 0.08), (0.05, h))], key)


def rail(s):                                                # one sunrise after another
    k, g = s.k, s.part("Glow")
    column(k, (-4.0, 0, 0), 2.55, 0.36, 10, bands=(0.5,))
    dome(k, g, (-4.0, 0, 2.64), 0.36, 0.5, sides=10)
    k.box((7.5, 0.34, 0.2), (0, 0, 0.5), "sun_gold", 0.04)
    k.box((7.5, 0.24, 0.14), (0, 0, 0.67), "sun_blue", 0.0)
    k.box((7.5, 0.36, 0.2), (0, 0, 2.3), "sun_gold", 0.04)
    n = 10
    for x in (-1.88, 1.88):
        half = lambda r, y: [V(x + math.cos(math.pi * i / n) * r, y, 0.74 + math.sin(math.pi * i / n) * r) for i in range(n + 1)]
        g.loft([half(0.46, 0.15), half(0.46, -0.15)], "r_glow")
        k.loft([half(0.6, 0.09), half(0.6, -0.09)], "sun_blue")
        rays(k, "sun_gold", Tr((x, 0, 0.74)), 0.6, 1.68, 5, 0.5, 0.07, math.radians(12), math.radians(168), 0.9, edge="sun_pale")


def guardian(k, g, M, q):
    """Half king, half rooster, wings spread. M's -Y is its front, +X the wing that holds up the sun. About 5.4 q high."""
    k.lathe([(1.05 * q, 0), (1.12 * q, 0.2 * q), (0.8 * q, 0.9 * q), (0.62 * q, 2.0 * q), (0.8 * q, 2.9 * q), (0.62 * q, 3.5 * q), (0.3 * q, 3.9 * q)], 9, "sun_blue", M=M @ Matrix.Diagonal((1, 0.78, 1, 1)))
    k.lathe([(1.1 * q, 0.02 * q), (1.18 * q, 0.12 * q), (1.1 * q, 0.38 * q)], 9, "sun_gold", M=M @ Matrix.Diagonal((1, 0.78, 1, 1)), caps=False)
    P = M @ Tr((0, -0.3 * q, 2.0 * q)) @ Matrix.Diagonal((1, 0.72, 1, 1))
    k.lathe([(0, -0.7 * q), (0.42 * q, -0.1 * q), (0.58 * q, 0.7 * q), (0.46 * q, 1.35 * q), (0, 1.85 * q)], 8, "sun_white", M=P)
    k.lathe([(0.66 * q, 3.3 * q), (0.74 * q, 3.45 * q), (0.5 * q, 3.75 * q), (0.36 * q, 3.75 * q)], 9, "sun_gold", M=M)
    k.lathe([(0.32 * q, 3.6 * q), (0.36 * q, 4.1 * q), (0.45 * q, 4.45 * q), (0.4 * q, 4.8 * q), (0.2 * q, 5.0 * q), (0, 5.05 * q)], 8, "sun_white", M=M)
    k.lathe([(0.2 * q, 0), (0.12 * q, 0.3 * q), (0, 0.5 * q)], 6, "sun_gold", M=M @ along(V(0, -0.36 * q, 4.45 * q), V(0, -1, -0.3)))
    for e in (-1, 1):
        ball(k, (e * 0.27 * q, -0.31 * q, 4.62 * q), 0.1 * q, "sun_night", 5, 3, 1.0, M)
    for a, L in ((0, 0.95), (0.5, 0.78), (-0.5, 0.78)):
        plume(M @ Tr((0, 0.05 * q * abs(a), 0)), (math.sin(a) * 0.2 * q, 4.85 * q), math.pi / 2 - a, L * q, 0.4 * q, [(k, "sun_amber", 0.2), (k, "sun_gold", 0.8), (g, "r_glow", 1.0)], 0, 0.1 * q, 0.7)
    k.lathe([(0.42 * q, 4.78 * q), (0.5 * q, 4.86 * q), (0.4 * q, 4.98 * q)], 8, "sun_gold", M=M, caps=False)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        x = e * 11.0
        k.lathe([(2.0, 0), (2.0, 0.5), (1.7, 0.75), (1.7, 1.1), (1.45, 1.35)], 11, "sun_gold", at=(x, 0, 0))
        k.lathe([(1.36, 1.3), (1.14, 9.2)], 11, "sun_white", at=(x, 0, 0), caps=False)
        for z, r in ((3.4, 1.3), (6.8, 1.22)):
            k.lathe([(r * 1.1, -0.42), (r * 1.1, 0.42)], 11, "sun_blue", at=(x, 0, z), caps=False)
            for f in (-0.52, 0.52):
                k.lathe([(r, -0.15), (r * 1.2, 0), (r, 0.15)], 11, "sun_gold", at=(x, 0, z + f), caps=False)
        g.prism([(-0.32, 4.4), (0.32, 4.4), (0.32, 5.4), (0, 6.0), (-0.32, 5.4)], -1.38, -1.0, "r_glow", axis="Y", M=Tr((x, 0, 0)))       # a sunbeam let into the stone
        k.lathe([(1.1, 9.0), (1.75, 9.75), (1.75, 10.2), (1.3, 10.3)], 11, "sun_gold", at=(x, 0, 0))
        M = Tr((x, 0, 10.2)) @ (FLIP if e > 0 else Matrix.Identity(4))
        guardian(k, g, M, 1.18)
        sunwing(k, M @ Tr((0.45, 0.35, 3.0)), 7.3, 5, 1.05, 0.2, 0.2, 0.6)                           # this one holds up the sun
        sunwing(k, M @ Tr((-0.45, 0.35, 3.0)) @ FLIP, 3.2, 3, 1.25, -0.15, 0.34, 0.8)
        for dx, y, lean, h, r, key in ((2.3, -0.6, 0.12, 3.4, 0.62, "sun_crystal"), (1.9, -2.0, 0.02, 1.9, 0.5, "sun_turq")):
            crystal(k, V(x + e * dx, y, 0), (e * lean, -0.1, 1), h, r, key)
    rows = []                                               # the bow the sun stands on
    for i in range(12):
        a = math.pi * (0.08 + 0.84 * i / 11)
        p, o = V(math.cos(a) * 10.4, 0, 9.5 + math.sin(a) * 3.4), V(math.cos(a) * 3.4, 0, math.sin(a) * 10.4).normalized()
        rows.append((p, o))
    for key, lo, hi, w in (("sun_gold", -0.28, 0.26, 0.5), ("sun_blue", 0.22, 0.56, 0.36)):
        k.loft([[p + o * lo + V(0, -w, 0), p + o * hi + V(0, -w, 0), p + o * hi + V(0, w, 0), p + o * lo + V(0, w, 0)] for p, o in rows], key)
    M = Tr((0, 0.1, 14.85))
    sundisc(k, g, M, 1.95, 0.3, 18, False)
    g.lathe([(1.4, 0.2), (1.0, 0.5), (0, 0.62)], 14, "r_glow", M=M @ Rot(-math.pi / 2, 4, "X"), caps=False)
    rays(k, "sun_gold", M, 1.88, 2.55, 10, 1.15, 0.16, math.pi / 10, TAU + math.pi / 10, 1.22, edge="sun_pale")
    sign(s, 11.0, key="sun_night", frame="sun_gold", y=-0.8)


def decora(s):                                              # his palace
    k, g = s.k, s.part("Glow")
    for r, z, h, key in ((3.9, 0.0, 0.45, "sun_white"), (3.45, 0.42, 0.45, "sun_blue"), (3.1, 0.84, 0.36, "sun_white")):
        k.lathe([(r, z), (r, z + h * 0.8), (r - 0.1, z + h)], 20, key)
    k.lathe([(2.05, 1.15), (2.0, 4.1)], 16, "sun_blue", caps=False)
    for i in range(8):
        a = TAU * i / 8 + math.pi / 8
        column(k, (math.cos(a) * 2.5, math.sin(a) * 2.5, 1.15), 2.95, 0.27, 7, bands=())
    for i in range(4):
        M = Rot(TAU * i / 4, 4, "Z")
        g.prism([(-0.55, 1.2), (0.55, 1.2), (0.55, 2.9), (0, 3.6), (-0.55, 2.9)], -2.14, -1.8, "r_glow", axis="Y", M=M)
    k.lathe([(1.9, 4.0), (2.95, 4.08), (3.05, 4.25), (3.05, 4.5), (2.5, 4.7), (2.2, 4.7)], 20, "sun_gold")
    k.lathe([(2.12, 4.65), (2.05, 5.3)], 18, "sun_white", caps=False)
    dome(k, g, (0, 0, 5.4), 2.15, 3.1, sides=20, orb=False)
    M = Tr((0, 0, 9.75))
    sundisc(k, g, M, 0.62, 0.13, 14)
    rays(k, "sun_gold", M, 0.6, 0.95, 10, 0.36, 0.08, math.pi / 10, TAU + math.pi / 10, 1.2, edge="sun_pale")
    for i in range(4):                                      # four towers with domes of their own
        a = TAU * i / 4 + math.pi / 4
        x, y = math.cos(a) * 3.1, math.sin(a) * 3.1
        k.lathe([(0.62, 0), (0.62, 0.9), (0.5, 1.1), (0.45, 4.7), (0.66, 5.0), (0.66, 5.2)], 10, "sun_white", at=(x, y, 0))
        dome(k, g, (x, y, 5.3), 0.6, 1.0, sides=10)


def decorb(s):                                              # a golden tree among crystals
    k, g = s.k, s.part("Glow")
    k.lathe([(1.75, 0), (1.75, 0.3), (1.55, 0.4), (1.5, 0.55)], 14, "sun_white")
    k.lathe([(1.45, 0.5), (0, 0.62)], 14, "sun_blue", caps=False)
    vine(k, [(0, 0.2, 0.5), (0.16, 0.2, 1.3), (-0.12, 0.2, 2.1), (0.0, 0.2, 2.9)], [0.3, 0.2, 0.17, 0.12], "sun_amber", 7, 3)
    for a, h, z in ((0.3, 0.95, 1.7), (2.5, 1.0, 1.9)):
        c, d = math.cos(a), math.sin(a) * 0.5
        vine(k, [(0, 0.2, z), (c * 0.6, 0.2 + d * 0.5, z + 0.35), (c * h, 0.2 + d, z + 0.95)], [0.13, 0.1, 0.07], "sun_amber", 6, 2)
    for x, y, z, r in ((0.95, 0.35, 2.75, 0.68), (-0.9, 0.5, 3.0, 0.72), (0.0, 0.2, 3.75, 0.92)):         # clouds of golden leaves
        puff(k, (x, y, z), r, "sun_gold", int(z * 10), 0.8)
        puff(k, (x - 0.2 * r, y - 0.28 * r, z + 0.36 * r), r * 0.68, "sun_pale", int(z * 7), 0.8, 8, 5)
    ball(g, (0.42, -0.5, 2.5), 0.27, "r_glow", 10, 6)       # two suns for fruit
    ball(g, (-0.5, -0.45, 2.15), 0.24, "r_glow", 10, 6)
    k.tube([(0.42, -0.5, 2.74), (0.35, -0.2, 3.2)], 0.04, "sun_amber", 5)
    k.tube([(-0.5, -0.45, 2.36), (-0.5, -0.1, 2.75)], 0.04, "sun_amber", 5)
    crystal(k, (-0.95, -0.55, 0.45), (-0.25, -0.2, 1), 1.5, 0.3, "sun_crystal")
    crystal(k, (0.98, -0.6, 0.45), (0.22, -0.2, 1), 1.15, 0.27, "sun_turq")
    crystal(k, (0.15, -1.05, 0.45), (0.05, -0.28, 1), 0.8, 0.24, "sun_white")


# ---------------------------------------------------------------------------------------------------------------------
# The bridges
# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((238, 190, 96), (255, 220, 138), 0.5), b=sol((250, 226, 172), (255, 244, 212), 0.5), c=sol((224, 164, 62), (250, 198, 98), 0.5), beam=sol((24, 44, 138), (46, 86, 204), 0.6),
    trim=sol((222, 134, 20), (255, 190, 48), 0.6), stone=("stone", dict(c0=(236, 218, 180), c1=(255, 248, 226), mortar=(230, 158, 44), scale=0.42)),
    block=sol((28, 50, 146), (52, 92, 208), 0.6), rock=sol((58, 104, 210), (138, 184, 250), 0.6))
LINE_ROPE = "sun_gold"
SWING = ("chain", "sun_gold")


def top(s):                                                 # a lantern with the sun in it
    k, g = s.k, s.part("Glow")
    k.lathe([(0.82, 0), (0.82, 0.2), (0.62, 0.3), (0.55, 0.48)], 12, "sun_gold")
    ball(g, (0, 0, 0.92), 0.42, "r_glow", 12, 7)
    for i in range(4):
        a = TAU * i / 4 + math.pi / 4
        c, d = math.cos(a), math.sin(a)
        k.tube([(c * 0.5, d * 0.5, 0.42), (c * 0.62, d * 0.62, 0.9), (c * 0.52, d * 0.52, 1.4)], 0.075, "sun_white", 6)
    dome(k, g, (0, 0, 1.45), 0.58, 0.86, sides=12)


def hanging(s, x, z, i):                                    # little suns, and blue bells between them
    k, g = s.k, s.part("Glow")
    k.tube([(x, 0, z + 0.03), (x, 0, z - 0.24)], 0.035, "sun_gold", 5)
    if i % 2:
        k.lathe([(0.08, -0.16), (0.24, -0.26), (0.3, -0.46), (0.3, -0.62), (0.4, -0.8), (0.3, -0.78)], 10, "sun_blue", at=(x, 0, z))
        k.lathe([(0.37, -0.82), (0.43, -0.77), (0.35, -0.68)], 10, "sun_gold", at=(x, 0, z), caps=False)
        ball(g, (x, 0, z - 0.86), 0.12, "r_glow", 8, 5)
    else:
        M = Tr((x, 0, z - 0.6)) @ Rot(math.pi / 2, 4, "Z")
        ball(g, (0, 0, 0), 0.21, "r_glow", 10, 6, 1.0, M)
        rays(k, "sun_gold", M, 0.18, 0.42, 8, 0.2, 0.07, 0.0, TAU, 0.86)


def emblem(s, M):                                           # the sun between his wings
    k, g = s.k, s.part("Glow")
    k.lathe([(1.12, 0), (1.12, 0.08), (0.98, 0.12)], 24, "sun_night", M=M @ X90)
    torus(k, M @ X90 @ Tr((0, 0, 0.08)), 1.09, 0.07, "sun_gold", 24, 5)
    F = M @ Tr((0, -0.2, 0.12))
    rays(k, "sun_gold", F, 0.3, 0.62, 12, 0.22, 0.05, math.pi / 12, TAU + math.pi / 12, 1.2)
    sundisc(k, g, F, 0.38, 0.07, 18, False)
    for e in (-1, 1):
        for a, L in ((-0.05, 0.62), (-0.42, 0.62), (-0.8, 0.56)):
            plume(M @ Tr((0, -0.16, 0)) @ (Matrix.Identity(4) if e > 0 else FLIP), (0.22, -0.2), a, L, 0.24, [(k, "sun_blue", 0.42), (k, "sun_gold", 0.8), (k, "sun_white", 1.0)], 0.35, 0.05, 0.6)
