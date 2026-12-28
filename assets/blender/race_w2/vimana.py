"""Tier 35, Skyships of Agartha: Vimana, half bird, half flying temple. The golden ships of the old stories hover on
rings of turquoise light: ivory hulls, tiers with golden eaves, a bud and a spire on top."""
import math

import numpy as np

from race_courses import TAU, V, along, ring, sign, sol, torus, vine
from race_courses2 import X90, Y90, ball
from race_chickens import GOLD, Part, RaceChicken, SIDES, bc, collar, const_w, dress, mix, rgb, smoothstep
from race_w2.phoenix import Blade, plume, ramp
from mathutils import Matrix, Vector

Tr, Rot = Matrix.Translation, Matrix.Rotation

PAINTS = {
    "vimana_ivory": sol((226, 212, 184), (255, 248, 228), 0.45), "vimana_gold": sol((222, 160, 58), (255, 222, 122), 0.6),
    "vimana_amber": sol((196, 120, 44), (236, 170, 74), 0.6), "vimana_teal": sol((24, 122, 136), (62, 174, 178), 0.5),
    "vimana_deep": sol((20, 72, 96), (36, 108, 126), 0.5), "vimana_sand": sol((198, 172, 134), (234, 214, 178), 0.6),
    "vimana_mist": sol((168, 184, 204), (226, 234, 242), 0.5), "vimana_storm": sol((92, 108, 142), (138, 154, 184), 0.5), "vimana_gloom": sol((22, 28, 58), (38, 48, 86), 0.5),
    "vimana_aqua": sol((120, 222, 216), (196, 250, 240), 0.4),
}
THEME = {
    "rooster": "Vimana", "chicken": "Vimana", "size": 2.45, "boost": "TAKE OFF!",
    "hits": {"bale": "MAYDAY!", "hurdle": "GROUNDED!", "mud": "TURBULENCE!", "roller": "DIZZY!"},
    "sign": "AGARTHA SKYSHIPS", "signColor": (190, 255, 244),
    "track": ("Slate", ((82, 146, 154), (72, 134, 144))), "infield": ("Slate", (30, 80, 100)),
    "glow": (70, 245, 222), "tint": (120, 196, 200),
}
FACE = (1.04, 0.235, -0.03)
IVORY, EDGE, GOLDEN, SHADE = rgb(255, 246, 224), rgb(222, 206, 176), rgb(255, 204, 84), rgb(206, 138, 44)
AQUA, TEAL, FOAM = rgb(60, 236, 220), rgb(16, 126, 142), rgb(214, 255, 248)


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
def turned(c, d, prof, soft=0.006):
    """Something turned on a lathe: prof is [(radius, how far along d from c)]."""
    c, d = np.array(c, float), np.array(d, float) / np.linalg.norm(d)
    at, rad = [s for _, s in prof], [r for r, _ in prof]

    def sdf(P):
        q = P - c
        s = q @ d
        r = np.linalg.norm(q - s[:, None] * d, axis=1)
        return bc.smax((r - np.interp(s, at, rad)) * 0.75, np.maximum(at[0] - s, s - at[-1]), soft)
    return sdf


def hoop(c, d, r, half, thick, squash=1.0):
    """A band round the axis d through c: half as wide as `half`, twice `thick` through."""
    c, d = np.array(c, float), np.array(d, float) / np.linalg.norm(d)
    a = np.array((1.0, 0, 0))
    b = np.cross(d, a)

    def sdf(P):
        q = P - c
        rr = np.hypot(q @ a, (q @ b) / squash)
        return bc.smax(np.abs(rr - r) - thick, np.abs(q @ d) - half, 0.008)
    return sdf


class Bird(RaceChicken):
    """Vimana: an ivory hull, golden vanes, an engine that hums, and a rooster's opinion of all other ships."""
    VARIANTS = ["Vimana"]
    TARGET_TRIS = 6300
    TRIS = (2000, 8000)
    LO, HI = (-0.8, -1.42, -0.03), (0.8, 0.95, 2.5)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(70, 245, 226)
    EYE = (0.032, 0.032, 0.035)
    PAL = dict(base=IVORY, light=rgb(255, 254, 244), deep=rgb(214, 190, 156), neck=IVORY, edge=EDGE,
        tail=IVORY, leg=rgb(244, 188, 74), beak=rgb(255, 196, 70), comb=GOLDEN)
    CORE = np.array((0.0, 0.455, 0.98))
    HOOP = (np.array((0.0, -0.04, 0.86)), np.array((0.0, 0.07, 1.0)))
    JET = (np.array((0.0, -0.4, 1.08)), np.array((0.0, -0.93, 0.36)))

    def blade(self, out, name, pts, widths, normal, bones, thick=0.03, k=0.008):
        b = Blade(pts, widths, thick, normal)
        self.blades[name] = b
        out.append(Part(name, b, k, bones, name, tau=0.008))

    def extras(self):
        out, self.blades = [], {}
        w = const_w(Head=1)
        # The crown: a little temple in three tiers with a spire on top.
        tiers = [(0.15, 1.66), (0.178, 1.69), (0.178, 1.712), (0.122, 1.73), (0.122, 1.8), (0.152, 1.82), (0.152, 1.842), (0.092, 1.86), (0.092, 1.915), (0.118, 1.935), (0.118, 1.955),
            (0.062, 1.972), (0.086, 2.015), (0.072, 2.06), (0.034, 2.11), (0.03, 2.135), (0.042, 2.17), (0.026, 2.22), (0.012, 2.35)]
        out.append(Part("crown", turned((0, 0.385, 0), (0, 0, 1), tiers), 0.0, w, "crown", tau=0.008))
        out.append(collar("gold", 1.215, 0.05, 0.034))
        out.append(Part("core", turned(self.CORE, (0, 1, 0.08), [(0.135, -0.1), (0.135, 0.02), (0.115, 0.036), (0.1, 0.03), (0.07, 0.055), (0.004, 0.07)]), 0.0, const_w(Chest=1), "core", tau=0.006))
        for s, sx in SIDES.items():
            # The shoulder: discs one upon another, and three broad vanes that ride on the wing bones.
            up = const_w(**{"Wing%s_Upper" % s: 0.55, "Chest": 0.45})
            out.append(Part("disc" + s, turned((sx * 0.27, 0.04, 1.06), (sx * 1.0, 0.0, 0.16), [(0.225, 0.0), (0.235, 0.045), (0.215, 0.07), (0.165, 0.072), (0.165, 0.105), (0.15, 0.115), (0.09, 0.112), (0.08, 0.135), (0.004, 0.155)]),
                0.0, up, "disc", tau=0.008))
            for i, (angle, L, q, swing) in enumerate(((2, 0.78, 0.095, 0.7), (30, 0.98, 0.115, 0.5), (60, 1.02, 0.115, 0.35))):
                a = math.radians(angle)
                o = np.array((sx * 0.5, -0.866, 0.0))
                d, lift = o * math.cos(a) + np.array((0, 0, math.sin(a))), -o * math.sin(a) + np.array((0, 0, math.cos(a)))
                p0 = np.array((sx * 0.33, 0.04, 1.06)) + d * 0.1
                self.blade(out, "vane%s%d" % (s, i), [p0, p0 + d * L * 0.3 - lift * 0.02 * L, p0 + d * L * 0.68, p0 + d * L * 0.95 + lift * 0.08 * L], [q * 0.55, q, q * 0.9, 0.016], (sx * 0.866, 0.5, 0.0),
                    const_w(**{"Wing%s_%s" % (s, "Lower" if i == 0 else "Upper"): swing, "Chest": 1 - swing}))
        # The engine: a nozzle at the back, a flame of light, and three rings that ride along on it.
        c, d = self.JET
        d = d / np.linalg.norm(d)
        t1 = const_w(Tail1=0.7, Tail2=0.3)
        out.append(Part("nozzle", turned(c - d * 0.1, d, [(0.17, 0.0), (0.185, 0.16), (0.215, 0.27), (0.215, 0.32), (0.18, 0.335), (0.12, 0.3)]), 0.05, const_w(Hips=0.4, Tail1=0.6), "nozzle"))
        out.append(Part("jet", turned(c, d, [(0.11, 0.16), (0.12, 0.3), (0.085, 0.56), (0.012, 0.98)]), 0.0, t1, "jet", tau=0.006))
        for i, (at, r) in enumerate(((0.36, 0.205), (0.52, 0.17), (0.67, 0.135))):
            out.append(Part("ring%d" % i, hoop(c + d * at, d, r, 0.026, 0.024), 0.0, t1, "gold", tau=0.005))
        for i, (sx, a, L) in enumerate(((0, 66, 0.74), (-1, 47, 0.7), (1, 47, 0.7))):                    # a rooster's tail, all the same
            t = math.radians(a)
            d2 = np.array((sx * 0.5, -math.cos(t), math.sin(t)))
            p0 = np.array((sx * 0.07, -0.36, 1.18))
            bend = np.array((0, -0.12, -0.05))
            self.blade(out, "fin%d" % i, [p0, p0 + d2 * L * 0.35 - bend * 0.3, p0 + d2 * L * 0.7, p0 + d2 * L + bend], [0.06, 0.1, 0.088, 0.014], (1, 0.3 * sx, -0.5 * sx) if sx else (1, 0, 0), t1)
        out.append(Part("hoop", hoop(self.HOOP[0], self.HOOP[1], 0.605, 0.042, 0.022, 1.2), 0.0, const_w(Spine=0.5, Hips=0.5), "hoop", tau=0.005))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.6, 0.85, N[:, 2])
        hull = np.isin(region, ["body", "neck", "head", "drum", "nozzle"])
        pearl = mix(mix(rgb(218, 196, 164), IVORY, smoothstep(-0.7, 0.2, N[:, 2])), rgb(255, 255, 250), smoothstep(0.35, 0.95, N[:, 2]))
        col = np.where(hull[:, None], pearl, col)
        body = region == "body"
        # Large panels: a golden back plate, seams of gold, and one line of light along each side.
        spine = body * smoothstep(0.012, -0.012, np.abs(x) - (0.115 + 0.05 * smoothstep(0.2, -0.3, y))) * smoothstep(0.95, 1.05, z)
        rim = body * smoothstep(0.02, 0.012, np.abs(np.abs(x) - (0.135 + 0.05 * smoothstep(0.2, -0.3, y)))) * (z > 1.0)
        gilt = mix(SHADE, GOLDEN, smoothstep(-0.2, 0.7, N[:, 2]))
        col = mix(col, gilt, spine)
        for at in (0.2, -0.2):
            col = mix(col, rgb(206, 150, 66), body * smoothstep(0.015, 0.008, np.abs(y - at - 0.1 * (z - 0.9))))
        line = np.abs(z - 0.86 - 0.16 * smoothstep(0.35, -0.45, y))
        col = mix(col, TEAL, body * smoothstep(0.036, 0.028, line))
        col = mix(col, AQUA, body * smoothstep(0.024, 0.016, line))
        col = mix(col, FOAM, body * smoothstep(0.012, 0.004, line))
        cap = (region == "head") * smoothstep(1.61, 1.63, z + 0.35 * (0.42 - y))                         # a golden helmet above the eyes
        col = mix(col, gilt, (cap * (z > 1.66)).astype(float))
        knee = (region == "drum") * smoothstep(0.03, 0.024, np.abs(z - 0.45))
        col = mix(col, GOLDEN, knee)
        gold = mix(mix(SHADE, GOLDEN, smoothstep(-0.5, 0.3, N[:, 2])), rgb(255, 234, 146), smoothstep(0.35, 0.95, N[:, 2]))
        col = np.where((region == "gold")[:, None], gold, col)
        # The crown: ivory drums, golden eaves and spire, light behind the first tier's windows.
        crown = region == "crown"
        drum = ((z > 1.73) & (z < 1.8)) | ((z > 1.86) & (z < 1.915)) | ((z > 1.975) & (z < 2.08))
        col = np.where(crown[:, None], np.where(drum[:, None], pearl, gold), col)
        col = mix(col, AQUA, crown * smoothstep(0.022, 0.014, np.abs(z - 1.765)))
        # Discs and core: rings of ivory and gold round a turquoise heart.
        q = np.linalg.norm(np.stack([y - 0.04, z - 1.06], 1), axis=1)
        disc = region == "disc"
        c = np.where((q > 0.212)[:, None], pearl, mix(gold, pearl, smoothstep(0.17, 0.16, q)) * 1.0)        # its rim is the hull's own white
        c = np.where((q > 0.142)[:, None], c, np.where((q > 0.135)[:, None], pearl, np.where((q > 0.088)[:, None], gold, mix(FOAM, AQUA, smoothstep(0.0, 0.06, q)))))
        col = np.where(disc[:, None], c, col)
        q = np.linalg.norm((P - self.CORE)[:, [0, 2]], axis=1)
        col = np.where((region == "core")[:, None], np.where((q > 0.098)[:, None], gold, mix(FOAM, AQUA, smoothstep(0.02, 0.085, q))), col)
        c0, d = self.JET
        s = (P - c0) @ (d / np.linalg.norm(d))
        col = np.where((region == "jet")[:, None], ramp(s, [(0.15, TEAL), (0.3, AQUA), (0.6, rgb(130, 250, 236)), (0.95, rgb(255, 255, 255))]), col)
        col = np.where((region == "nozzle")[:, None] & (s > 0.12)[:, None], gold, col)
        h0, hd = self.HOOP
        off = np.abs((P - h0) @ (hd / np.linalg.norm(hd)))
        col = np.where((region == "hoop")[:, None], np.where((off < 0.017)[:, None], AQUA, gold), col)
        for name, b in self.blades.items():
            m = region == name
            if m.any():
                t, u, _, _, W = b.where(P[m])
                e = np.abs(u) / np.maximum(W, 0.03)
                c = ramp(t, [(0.0, SHADE), (0.35, GOLDEN), (1.0, rgb(255, 226, 124))]) * (0.9 + 0.1 * lit[m])[:, None]
                c = mix(c, IVORY, smoothstep(0.5, 0.4, e) * smoothstep(0.82, 0.76, t))                   # an ivory panel, and light down its middle
                c = mix(c, AQUA, smoothstep(0.16, 0.1, e) * smoothstep(0.74, 0.68, t) * smoothstep(0.12, 0.18, t))
                col[m] = c
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
BUD = ((0.7, 0.0), (0.98, 0.14), (1.0, 0.3), (0.82, 0.48), (0.5, 0.64), (0.22, 0.78), (0.1, 0.86), (0.17, 0.9), (0.08, 1.0), (0, 1.4))


def bud(k, at, r, h, key="vimana_gold", sides=12, M=None):
    k.lathe([(q * r, t * h) for q, t in BUD], sides, key, at=at, M=M)


def tier(k, at, r, h, sides=16, drum="vimana_ivory", roof="vimana_gold", over=1.28):
    """One storey: a drum and the golden eave over it. Returns the height it ends at."""
    x, y, z = at
    k.lathe([(r * 1.02, 0), (r * 0.94, h)], sides, drum, at=at, caps=False)
    k.lathe([(r * 0.9, h - 0.02), (r * over, h + 0.02), (r * (over + 0.05), h + h * 0.14), (r * 0.78, h + h * 0.42)], sides, roof, at=at)
    return z + h * 1.4


def windows(g, at, r, z0, z1, w, n, rot=0.0):
    """Tall lit doorways round a drum, few and large."""
    for i in range(n):
        M = Tr(at) @ Rot(TAU * i / n + rot, 4, "Z")
        g.prism([(-w / 2, z0), (w / 2, z0), (w / 2, z0 + (z1 - z0) * 0.7), (0, z1), (-w / 2, z0 + (z1 - z0) * 0.7)], -r - 0.03, -r + 0.12, "r_glow", axis="Y", M=M)


def vanes(k, at, r, L, w, n, a=0.35, rot=0.0, key="vimana_gold", t=0.09):
    """Broad golden blades standing out from a hull, swept up."""
    for i in range(n):
        plume(Tr(at) @ Rot(TAU * i / n + rot, 4, "Z"), (r, 0), a, L, w, [(k, "vimana_amber", 0.2), (k, key, 1.0)], 0.45, t, 0.6)


def halo(k, g, at, r, w=0.1, sides=24):
    """A ring of light lying flat, with a golden band inside it."""
    g.lathe([(r - w * 0.5, -w * 0.5), (r + w * 0.5, 0), (r - w * 0.5, w * 0.5)], sides, "r_glow", at=at, closed=True)
    if k:
        k.lathe([(r - w * 1.6, -w * 0.45), (r - w * 0.62, -w * 0.55), (r - w * 0.62, w * 0.55), (r - w * 1.6, w * 0.45)], sides, "vimana_gold", at=at, closed=True)


def hull(k, g, at, r, h, sides=18):
    """The underside of a flying thing: an upturned step pyramid of ivory and gold with its engine at the point."""
    x, y, z = at
    k.lathe([(r * 0.34, -h), (r * 0.42, -h * 0.8), (r * 0.62, -h * 0.62)], sides, "vimana_gold", at=at)
    k.lathe([(r * 0.58, -h * 0.66), (r * 0.68, -h * 0.5), (r * 0.86, -h * 0.28)], sides, "vimana_ivory", at=at, caps=False)
    k.lathe([(r * 0.82, -h * 0.32), (r * 0.94, -h * 0.26), (r * 1.0, -h * 0.05), (r * 1.06, 0), (r * 1.0, h * 0.09), (r * 0.6, h * 0.09)], sides, "vimana_gold", at=at)
    k.lathe([(r * 0.985, -h * 0.19), (r * 1.035, -h * 0.13), (r * 1.01, -h * 0.08)], sides, "vimana_teal", at=at, caps=False)
    g.lathe([(0, -h * 1.22), (r * 0.2, -h * 1.12), (r * 0.27, -h * 0.98)], sides // 2, "r_glow", at=at)


def skyship(s, at, r, storeys=3, blades=4, rot=0.0, sides=16, q=0.62):
    """A temple that flies. at: the middle of its deck."""
    k, g = s.k, s.part("Glow")
    x, y, z = at
    hull(k, g, at, r, r * 0.72, sides)
    zz, rr = z + r * 0.05, r * 0.66
    for i in range(storeys):
        h = r * q * 0.78 ** i
        if i == 0:
            windows(g, (x, y, zz), rr, h * 0.1, h * 0.84, r * 0.26, 4, rot)
        zz = tier(k, (x, y, zz), rr, h, sides)
        rr *= 0.7
    bud(k, (x, y, zz - 0.02), rr * 0.95, r * 0.6, sides=12)
    if blades:
        vanes(k, (x, y, z - r * 0.16), r * 0.86, r * 1.25, r * 0.42, blades, 0.42, rot + math.pi / 4, t=r * 0.055)
    return zz + r * 0.84


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def pylon(k, g, at, h, r):
    """A docking post: a stepped foot, an ivory shaft, a bud on top."""
    x, y, z = at
    k.lathe([(r * 1.9, 0), (r * 1.9, r * 0.5), (r * 1.45, r * 0.62), (r * 1.45, r * 1.0), (r * 1.05, r * 1.15)], 8, "vimana_gold", at=at, rot=math.pi / 8)
    k.lathe([(r, r * 1.0), (r * 0.72, h - r * 1.2)], 10, "vimana_ivory", at=at, caps=False)
    k.lathe([(r * 0.7, 0), (r * 1.35, r * 0.4), (r * 1.4, r * 0.6), (r * 0.8, r * 1.0)], 10, "vimana_gold", at=(x, y, z + h - r * 1.3))
    bud(k, (x, y, z + h - r * 0.35), r * 0.62, r * 1.6, sides=8)


def hurdle(s):                                              # a bridge of light, a short one
    k, g = s.k, s.part("Glow")
    for x in (-2.2, 2.2):
        pylon(k, g, (x, 0, 0), 1.75, 0.27)
        halo(None, g, (x, 0, 0.95), 0.42, 0.1, 14)
    k.box((4.0, 0.34, 0.2), (0, 0, 1.38), "vimana_gold", 0.05)
    k.box((3.9, 0.42, 0.1), (0, 0, 1.2), "vimana_ivory", 0.03)
    g.box((3.9, 0.2, 0.12), (0, 0, 1.54), "r_glow", 0.03)
    g.tube([(-1.95, 0, 0.72), (1.95, 0, 0.72)], 0.075, "r_glow", 6)
    for x in (-0.95, 0.95):
        k.prism([(x - 0.42, 1.18), (x + 0.42, 1.18), (x, 0.56)], -0.1, 0.1, "vimana_teal", axis="Y", bevel=0.02)


def bale(s):                                                # one that came down where you want to run
    k, g = s.k, s.part("Glow")
    skyship(s, (0, 0, 1.3), 1.78, 2, 0, 0.0, 18, 0.5)
    for i in range(4):
        M = Rot(TAU * i / 4 + math.pi / 4, 4, "Z")
        plume(M @ Tr((0, 0, 1.15)), (1.5, 0), 0.5, 1.5, 0.75, [(k, "vimana_amber", 0.2), (k, "vimana_gold", 1.0)], 0.5, 0.09, 0.6)
        k.tube([M @ V(1.2, 0, 0.85), M @ V(1.8, 0, 0.6), M @ V(1.95, 0, 0.12)], [0.12, 0.11, 0.1], "vimana_gold", 6)
        k.lathe([(0.32, 0), (0.3, 0.1), (0.12, 0.18)], 8, "vimana_teal", at=tuple(M @ V(1.95, 0, 0)))
    halo(None, g, (0, 0, 0.07), 1.05, 0.13, 20)


def swell(k, key, r, z, a0, a1, w, h, n=9, turn=0.0, inward=0.35):
    """An arm of cloud: it winds inwards from r, round and soft, thick in the middle and thin at both ends."""
    pts, rads = [], []
    for i in range(n + 1):
        t = i / n
        a, q = turn + a0 + (a1 - a0) * t, r * (1 - inward * t)
        pts.append(V(math.cos(a) * q, math.sin(a) * q * 1.28, z))
        rads.append(w * (0.22 + 0.78 * math.sin(math.pi * min(1, t * 1.15 + 0.08)) if t < 0.85 else 0.22 + 0.6 * (1 - t) / 0.15 * 0.6))
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        o = V(-d.y, d.x, 0)
        rows.append([p + o * rads[i] * c + V(0, 0, rads[i] / w * h * e) for c, e in ((-1, -0.3), (-0.62, 0.6), (0, 1.0), (0.62, 0.6), (1, -0.3))])
    k.loft(rows, key)


def mud(s):                                                 # a hole in the sky: cloud going round and round, and down
    k, g = s.k, s.part("Glow")
    el = lambda r, z, n=24, wob=0.0: [V(math.cos(TAU * i / n) * r * (1 + wob * math.sin(TAU * i / n * 5)), math.sin(TAU * i / n) * r * 1.28 * (1 + wob * math.sin(TAU * i / n * 5)), z) for i in range(n)]
    k.loft([el(r, z, 30, 0.05) for r, z in ((2.02, 0.0), (2.2, 0.12), (2.05, 0.28), (1.8, 0.26), (1.55, 0.08))], "vimana_mist", caps=False)
    k.loft([el(r, z) for r, z in ((1.75, 0.07), (0.9, 0.06), (0.02, 0.05))], "vimana_gloom", caps=False)
    for i in range(3):                                      # three great arms of mist, and the storm between them
        a = TAU * i / 3
        swell(k, "vimana_mist", 1.68, 0.12, 0.0, 2.9, 0.34, 0.3, 11, a, 0.72)
        swell(k, "vimana_storm", 1.5, 0.1, 0.0, 2.7, 0.24, 0.17, 9, a + 1.05, 0.74)
    swell(g, "r_glow", 1.02, 0.11, 0.0, 4.6, 0.09, 0.1, 13, 0.4, 0.72)


def boost(s):                                               # a very small ship in a great hurry
    k, g = s.k, s.part("Glow")
    k.lathe([(0.12, 0.62), (0.3, 0.8), (0.42, 1.12), (0.44, 1.4)], 14, "vimana_ivory")
    k.lathe([(0.44, 1.36), (0.54, 1.42), (0.54, 1.54), (0.42, 1.62)], 14, "vimana_gold")
    bud(k, (0, 0, 1.58), 0.42, 0.92, sides=14)
    g.lathe([(0, 0.0), (0.14, 0.3), (0.2, 0.55), (0.15, 0.68)], 10, "r_glow")
    for e in (-1, 1):
        for a, L in ((0.75, 0.46), (0.1, 0.38)):
            plume(Rot(0 if e > 0 else math.pi, 4, "Z"), (0.34, 1.22), a - 0.4, L, 0.34, [(k, "vimana_amber", 0.2), (k, "vimana_gold", 1.0)], 0.7, 0.07, 0.6)
    halo(None, g, (0, 0, 1.24), 0.66, 0.09, 20)


def roller(s):                                              # a gyroscope as tall as a cart
    k, g = s.k, s.part("Glow")
    c = Tr((0, 0, 1.9))
    band = lambda kit, M, r, w, t, key, n: kit.lathe([(r - t, -w), (r, -w), (r, w), (r - t, w)], n, key, M=M, closed=True)
    band(k, c @ X90, 1.9, 0.34, 0.2, "vimana_gold", 30)
    band(k, c @ X90, 1.925, 0.17, 0.06, "vimana_ivory", 30)
    for e in (-1, 1):
        band(g, c @ X90 @ Tr((0, 0, e * 0.35)), 1.82, 0.03, 0.07, "r_glow", 30)
    band(k, c @ X90 @ Rot(0.95, 4, "X"), 1.6, 0.16, 0.14, "vimana_ivory", 26)
    band(k, c @ X90 @ Rot(-0.95, 4, "Y"), 1.36, 0.14, 0.13, "vimana_teal", 24)
    ball(k, (0, 0, 0), 0.66, "vimana_gold", 14, 8, 1.0, c @ X90)
    g.lathe([(0.66, -0.13), (0.7, 0), (0.66, 0.13)], 16, "r_glow", M=c @ X90, caps=False)
    k.tube([(0, -1.12, 1.9), (0, 1.12, 1.9)], 0.11, "vimana_amber", 8)
    for i in range(3):                                      # spokes, so that you see it turn
        k.box((0.9, 0.2, 0.2), (1.15, 0, 0), "vimana_gold", 0.03, M=c @ Rot(TAU * i / 3, 4, "Y"))


def rail(s):                                                # a bridge of light between docking posts
    k, g = s.k, s.part("Glow")
    pylon(k, g, (-4.0, 0, 0), 2.95, 0.36)
    halo(None, g, (-4.0, 0, 1.35), 0.55, 0.11, 16)
    for z in (0.62, 2.0):
        k.box((7.5, 0.3, 0.16), (0, 0, z), "vimana_gold", 0.04)
    k.box((7.5, 0.4, 0.09), (0, 0, 2.15), "vimana_ivory", 0.0)
    g.tube([(-3.7, 0, 1.31), (3.7, 0, 1.31)], 0.1, "r_glow", 6)
    for x in (-2.5, 0.0, 2.5):                              # broad ivory plates with a golden heart
        k.prism([(x - 0.62, 0.7), (x + 0.62, 0.7), (x + 0.34, 1.31), (x + 0.62, 1.92), (x - 0.62, 1.92), (x - 0.34, 1.31)], -0.09, 0.09, "vimana_ivory" if x else "vimana_teal", axis="Y")
    k.lathe([(0.46, -0.16), (0.52, 0), (0.46, 0.16)], 14, "vimana_gold", M=Tr((0, 0, 1.31)) @ X90)
    g.lathe([(0.26, -0.21), (0.26, 0.21)], 12, "r_glow", M=Tr((0, 0, 1.31)) @ X90)


def dock(k, g, at, h, r, sides=12):
    """A docking tower: tapering ivory storeys between golden decks."""
    x, y, z = at
    k.lathe([(r * 1.45, 0), (r * 1.45, 0.5), (r * 1.25, 0.62), (r * 1.25, 1.05), (r * 1.05, 1.2)], sides, "vimana_gold", at=at)
    n, zz, rr = 3, z + 1.1, r
    H = (h - 1.1) / n
    for i in range(n):
        k.lathe([(rr, 0), (rr * 0.86, H)], sides, "vimana_ivory", at=(x, y, zz), caps=False)
        k.lathe([(rr * 0.8, H - 0.28), (rr * 1.18, H - 0.08), (rr * 1.22, H + 0.12), (rr * 0.8, H + 0.26)], sides, "vimana_gold", at=(x, y, zz))
        g.prism([(-0.24, H * 0.16), (0.24, H * 0.16), (0.24, H * 0.66), (0, H * 0.8), (-0.24, H * 0.66)], -rr * 1.0, -rr * 0.8, "r_glow", axis="Y", M=Tr((x, y, zz)))
        for e in (-1, 1):                                   # a turquoise pilaster on either side of the light
            k.box((0.2, 0.16, H * 0.72), (e * 0.52, -rr * 0.88, H * 0.46), "vimana_teal", 0.0, M=Tr((x, y, zz)))
        zz, rr = zz + H, rr * 0.86
    return zz, rr


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        x = e * 11.2
        zz, rr = dock(k, g, (x, 0, 0), 10.6, 1.45)
        bud(k, (x, 0, zz + 0.2), rr * 1.05, 2.6, sides=10)
        for z, r in ((3.3, 1.95), (6.6, 1.8)):
            halo(k, g, (x, 0, z), r, 0.14, 14)
        vanes(k, (x, 0, 9.4), rr * 0.9, 2.5, 1.15, 2, 0.75, 0.0 if e > 0 else math.pi, t=0.12)
    # Rings within rings: the bridge between the towers.
    def bow(kit, key, half, z0, rise, w, d, n=22, y=0.0):
        rows = []
        for i in range(n + 1):
            a = math.pi * i / n
            p, o = V(math.cos(a) * half, y, z0 + math.sin(a) * rise), V(math.cos(a) * rise, 0, math.sin(a) * half).normalized()
            rows.append([p - o * w / 2 + V(0, -d / 2, 0), p + o * w / 2 + V(0, -d / 2, 0), p + o * w / 2 + V(0, d / 2, 0), p - o * w / 2 + V(0, d / 2, 0)])
        kit.loft(rows, key)
    bow(k, "vimana_gold", 10.6, 9.9, 4.4, 0.5, 1.1)
    bow(k, "vimana_ivory", 10.1, 9.95, 3.85, 0.42, 0.8)
    bow(g, "r_glow", 9.72, 10.0, 3.48, 0.16, 0.5)
    k.box((12.4, 0.8, 0.46), (0, 0, 12.65), "vimana_gold", 0.06)
    # And their pride: the great ship, over the middle.
    skyship(s, (0, -0.2, 14.35), 1.75, 2, 0, math.pi / 4, 18, 0.5)
    for e in (-1, 1):
        F = Tr((0, -0.72, 14.0)) @ Rot(0 if e > 0 else math.pi, 4, "Z")
        for a, L, w in ((0.95, 3.1, 0.95), (0.6, 4.3, 1.05), (0.28, 4.9, 1.0)):
            plume(F @ Tr((0, 0.1 * (a > 0.5) + 0.1 * (a > 0.9), 0)), (1.3, 0.1), a - 0.18, L, w, [(k, "vimana_amber", 0.2), (k, "vimana_gold", 0.62), (k, "vimana_ivory", 1.0)], 0.35, 0.13, 0.55)
    sign(s, 11.0, key="vimana_deep", frame="vimana_gold", y=-0.8)


def decora(s):                                              # a temple in the air over its landing place
    k, g = s.k, s.part("Glow")
    k.lathe([(2.9, 0), (2.9, 0.35), (2.5, 0.45), (2.5, 0.8), (2.1, 0.9)], 20, "vimana_ivory")
    k.lathe([(2.92, 0.1), (3.0, 0.2), (2.92, 0.3)], 20, "vimana_gold", caps=False)
    k.lathe([(1.7, 0.88), (1.6, 1.05), (1.2, 1.05), (1.1, 0.92)], 18, "vimana_gold", closed=True)
    g.lathe([(1.12, 0.93), (0, 0.96)], 16, "r_glow", caps=False)
    for z, r in ((1.6, 1.3), (2.2, 1.0), (2.75, 0.7)):      # the light it stands on
        halo(None, g, (0, 0, z), r, 0.15, 22)
    skyship(s, (0, 0, 4.7), 2.3, 3, 4, 0.0, 18, 0.55)
    halo(k, g, (0, 0, 4.75), 3.0, 0.15, 28)
    for i in range(4):                                      # and four small lights round its place
        a = TAU * i / 4 + math.pi / 4
        pylon(k, g, (math.cos(a) * 2.5, math.sin(a) * 2.5, 0.35), 1.7, 0.2)


def decorb(s):                                              # a platform that never came down
    k, g = s.k, s.part("Glow")
    k.lathe([(1.25, 0), (1.25, 0.2), (0.95, 0.3), (0.95, 0.42)], 14, "vimana_ivory")
    k.lathe([(0.8, 0.4), (0.72, 0.55), (0.5, 0.55), (0.42, 0.42)], 14, "vimana_gold", closed=True)
    halo(None, g, (0, 0, 0.85), 0.55, 0.12, 16)
    hull(k, g, (0, 0, 2.0), 1.4, 0.85, 14)
    for i in range(4):
        a = TAU * i / 4 + math.pi / 4
        k.lathe([(0.17, 0), (0.12, 0.2), (0.11, 1.0), (0.2, 1.2)], 7, "vimana_ivory", at=(math.cos(a) * 0.85, math.sin(a) * 0.85, 2.05))
    g.lathe([(0, 0), (0.3, 0.32), (0.3, 0.52), (0, 1.0)], 6, "r_glow", at=(0, 0, 2.1))
    k.lathe([(1.0, 0), (1.3, 0.06), (1.34, 0.2), (0.85, 0.36)], 14, "vimana_gold", at=(0, 0, 3.2))
    bud(k, (0, 0, 3.5), 0.75, 1.0, "vimana_ivory", 14)
    k.lathe([(0.7, 0), (0.78, 0.1), (0.7, 0.2)], 14, "vimana_teal", at=(0, 0, 3.52), caps=False)
    for e in (-1, 1):
        plume(Rot(0 if e > 0 else math.pi, 4, "Z"), (1.2, 1.85), 0.25, 0.95, 0.55, [(k, "vimana_amber", 0.2), (k, "vimana_gold", 1.0)], 0.6, 0.08, 0.6)


# ---------------------------------------------------------------------------------------------------------------------
# The bridges
# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((226, 208, 170), (252, 240, 210), 0.5), b=sol((206, 224, 214), (236, 248, 238), 0.5), c=sol((206, 182, 140), (238, 218, 178), 0.5), beam=sol((24, 104, 122), (56, 154, 164), 0.6),
    trim=sol((222, 160, 58), (255, 222, 122), 0.6), stone=("stone", dict(c0=(210, 196, 166), c1=(248, 238, 214), mortar=(84, 186, 186), scale=0.42)),
    block=sol((226, 212, 184), (255, 248, 228), 0.45), rock=sol((70, 128, 140), (120, 180, 184), 0.7))
LINE_ROPE = "vimana_gold"
SWING = ("chain", "vimana_gold")


def top(s):                                                 # a landing light
    k, g = s.k, s.part("Glow")
    k.lathe([(0.82, 0), (0.82, 0.18), (0.6, 0.26), (0.5, 0.5)], 12, "vimana_ivory")
    k.lathe([(0.46, 0.46), (0.72, 0.56), (0.72, 0.68), (0.4, 0.76)], 12, "vimana_gold")
    g.lathe([(0.34, 0.74), (0.38, 1.24)], 12, "r_glow")
    for i in range(4):
        a = TAU * i / 4 + math.pi / 4
        k.tube([(math.cos(a) * 0.45, math.sin(a) * 0.45, 0.7), (math.cos(a) * 0.5, math.sin(a) * 0.5, 1.25)], 0.06, "vimana_ivory", 5)
    k.lathe([(0.5, 1.2), (0.78, 1.26), (0.8, 1.36), (0.42, 1.5)], 12, "vimana_gold")
    bud(k, (0, 0, 1.46), 0.42, 0.78, "vimana_ivory", 12)
    k.lathe([(0.39, 1.5), (0.47, 1.58), (0.41, 1.68)], 12, "vimana_teal", caps=False)


def hanging(s, x, z, i):                                    # little ships in a row, and drops of light
    k, g = s.k, s.part("Glow")
    k.tube([(x, 0, z + 0.03), (x, 0, z - 0.2)], 0.035, "vimana_gold", 5)
    if i % 2:
        k.lathe([(0, -0.14), (0.16, -0.3), (0.32, -0.42), (0.34, -0.5), (0.2, -0.56)], 10, "vimana_gold", at=(x, 0, z))
        k.lathe([(0.24, -0.54), (0.16, -0.72), (0.1, -0.78)], 10, "vimana_ivory", at=(x, 0, z))
        g.lathe([(0.1, -0.76), (0.07, -0.88), (0, -0.98)], 7, "r_glow", at=(x, 0, z))
    else:
        for q in (0, 1):
            torus(k, Tr((x, 0, z - 0.52)) @ Rot(math.pi / 2 * q + math.pi / 4, 4, "Z") @ X90, 0.36 - 0.05 * q, 0.045, "vimana_gold", 14, 4)
        ball(g, (x, 0, z - 0.52), 0.18, "r_glow", 8, 6)


def emblem(s, M):                                           # a ship seen from the front, its ring round it
    k, g = s.k, s.part("Glow")
    k.lathe([(1.12, 0), (1.12, 0.08), (0.98, 0.12)], 24, "vimana_deep", M=M @ X90)
    torus(g, M @ X90 @ Tr((0, 0, 0.09)), 1.07, 0.055, "r_glow", 24, 5)
    F = M @ Tr((0, -0.14, 0)) @ Matrix.Diagonal((1, 0.42, 1, 1))
    k.lathe([(0.1, -0.5), (0.2, -0.36), (0.44, -0.16), (0.48, -0.08), (0.32, -0.04)], 12, "vimana_gold", M=F)
    k.lathe([(0.3, -0.06), (0.27, 0.2)], 12, "vimana_ivory", M=F, caps=False)
    k.lathe([(0.24, 0.17), (0.38, 0.2), (0.38, 0.27), (0.2, 0.34)], 12, "vimana_gold", M=F)
    k.lathe([(0.2, 0.32), (0.17, 0.46)], 12, "vimana_ivory", M=F, caps=False)
    bud(k, (0, 0, 0.44), 0.2, 0.3, sides=10, M=F)
    for e in (-1, 1):
        for a, L in ((0.75, 0.52), (0.2, 0.58)):
            plume(M @ Tr((0, -0.16, 0)) @ (Matrix.Identity(4) if e > 0 else Matrix.Diagonal((-1, 1, 1, 1))), (0.36, -0.12), a - 0.15, L, 0.24, [(k, "vimana_gold", 1.0)], 0.4, 0.05, 0.6)
    g.lathe([(0.09, -0.5), (0.06, -0.62), (0, -0.7)], 8, "r_glow", M=F)
