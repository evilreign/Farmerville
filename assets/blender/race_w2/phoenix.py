"""Tier 34, Firebird's Nest: Ember the Phoenix, all feathers, silk and light. Nests of glowing twigs, golden eggs,
burning feathers for banners and an arch that is the firebird itself, wings up.

The shapes at the top (blade, plume, tongue, nest, egg, brazier) are also used by vimana.py and sun.py.
"""
import math
import random

import numpy as np

import race_courses2 as R2
from race_courses import TAU, V, along, puddle, ring, sign, sol, spike, torus, vine
from race_courses2 import X90, Y90, ball, flame
from race_chickens import GOLD, Part, RaceChicken, SIDES, bc, collar, cone as cone_sdf, const_w, dress, mix, path, rgb, smoothstep
from mathutils import Matrix, Vector

Tr, Rot = Matrix.Translation, Matrix.Rotation

PAINTS = {
    "phoenix_wine": sol((112, 24, 42), (160, 40, 52), 0.6), "phoenix_crimson": sol((186, 30, 44), (226, 58, 54), 0.6),
    "phoenix_flame": sol((214, 66, 34), (246, 104, 46), 0.6), "phoenix_orange": sol((236, 98, 30), (255, 146, 54), 0.6), "phoenix_gold": sol((246, 172, 46), (255, 218, 100), 0.6),
    "phoenix_cream": sol((255, 230, 164), (255, 248, 214), 0.5), "phoenix_brass": sol((214, 142, 46), (255, 208, 106), 0.7),
    "phoenix_twig": sol((92, 48, 48), (142, 80, 62), 1.2), "phoenix_twig2": sol((126, 66, 48), (184, 108, 66), 1.2),
    "phoenix_ash": sol((112, 96, 112), (158, 140, 150), 0.6), "phoenix_soot": sol((66, 46, 60), (98, 72, 84), 0.6),
    "phoenix_silk": sol((196, 34, 52), (240, 76, 66), 0.4), "phoenix_silk2": sol((255, 178, 70), (255, 214, 120), 0.4),
}
THEME = {
    "rooster": "Ember the Phoenix", "chicken": "Ember", "size": 2.4, "boost": "REBORN!",
    "hits": {"bale": "EGG-SPLOSION!", "hurdle": "SINGED!", "mud": "ASHES TO ASHES!", "roller": "TOASTED!"},
    "sign": "FIREBIRD'S NEST", "signColor": (255, 236, 176),
    "track": ("Sandstone", ((226, 168, 124), (216, 156, 112))), "infield": ("Ground", (122, 58, 74)),
    "glow": (255, 150, 44), "tint": (236, 150, 110),
}
FACE = (1.08, 0.24, -0.04)


# ---------------------------------------------------------------------------------------------------------------------
# The rooster
# ---------------------------------------------------------------------------------------------------------------------
class Blade:
    """One long flat feather: a curved spine, a width and a thickness along it, and which way its flat side looks.
    It is a distance, and it also knows how far along itself and how far from its middle a point lies (for the paint)."""

    def __init__(self, pts, widths, thick, normal, per=3):
        p = [np.array(q, float) for q in pts]
        cp, cw, n = [], [], len(p)
        for i in range(n - 1):
            a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, n - 1)]
            for j in range(per):
                t = j / per
                cp.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                cw.append(widths[i] + (widths[i + 1] - widths[i]) * t)
        self.p, self.w = np.array(cp + [p[-1]]), np.array(cw + [widths[-1]])
        self.thick, self.n = thick, np.array(normal, float) / np.linalg.norm(normal)
        lengths = np.linalg.norm(np.diff(self.p, axis=0), axis=1)
        self.at = np.concatenate([[0], np.cumsum(lengths)])
        self.length = self.at[-1]
        pad = max(self.w) + 0.07
        self.lo, self.hi = self.p.min(0) - pad, self.p.max(0) + pad

    def where(self, P):
        best, t, u, v, over, W = np.full(len(P), 9e9), np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P))
        for i in range(len(self.p) - 1):
            a, ab, L = self.p[i], self.p[i + 1] - self.p[i], self.at[i + 1] - self.at[i]
            d = ab / L
            s = np.cross(d, self.n)
            s /= np.linalg.norm(s)
            q = P - a
            along_ = q @ d
            c = np.clip(along_, 0, L)
            off = q - c[:, None] * d
            dist = np.linalg.norm(off, axis=1)
            beyond = np.abs(along_ - c)                         # only its two ends end: at a bend the next piece carries on
            if 0 < i:
                beyond = np.where(along_ < 0, 0, beyond)
            if i < len(self.p) - 2:
                beyond = np.where(along_ > L, 0, beyond)
            m = dist < best
            best[m], t[m], u[m], v[m] = dist[m], (self.at[i] + c[m]) / self.length, off[m] @ s, off[m] @ np.cross(s, d)
            over[m], W[m] = beyond[m], self.w[i] + (self.w[i + 1] - self.w[i]) * c[m] / L
        return t, u, v, over, W

    def __call__(self, P):
        near = np.all((P > self.lo) & (P < self.hi), axis=1)
        out = np.linalg.norm(np.maximum(np.maximum(self.lo - P, P - self.hi), 0), axis=1) + 0.07
        if near.any():
            t, u, v, over, W = self.where(P[near])
            T = np.minimum(self.thick, W)
            k0, k1 = np.hypot(u / W, v / T), np.hypot(u / W ** 2, v / T ** 2)
            d = np.where(k1 > 1e-6, k0 * (k0 - 1) / np.maximum(k1, 1e-6), -T)
            out[near] = np.where(over > 1e-6, np.hypot(np.maximum(d, 0), over), d)
        return out


def ramp(t, stops):
    """A smooth gradient through (place, colour)."""
    t = np.asarray(t)
    return np.stack([np.interp(t, [a for a, _ in stops], [c[i] for _, c in stops]) for i in range(3)], 1)


CRIMSON, RED, ORANGE, AMBER, PALE = rgb(188, 28, 42), rgb(222, 46, 40), rgb(255, 120, 32), rgb(255, 196, 66), rgb(255, 246, 196)
FIRE = [(0.0, AMBER), (0.14, ORANGE), (0.4, RED), (0.62, ORANGE), (0.82, AMBER), (1.0, PALE)]


class Bird(RaceChicken):
    """Ember: a firebird. Crimson at the back, white gold at the heart, and burning at every edge."""
    VARIANTS = ["Ember"]
    TARGET_TRIS = 6400
    TRIS = (2000, 8000)
    LO, HI = (-0.8, -1.62, -0.03), (0.8, 0.85, 2.62)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(255, 232, 110)
    EYE = (0.032, 0.032, 0.035)
    PAL = dict(base=rgb(206, 42, 42), light=rgb(244, 84, 50), deep=rgb(150, 22, 42), neck=rgb(255, 150, 48), edge=rgb(150, 22, 42),
        tail=rgb(222, 46, 40), leg=rgb(250, 178, 60), beak=rgb(255, 180, 62), comb=rgb(255, 150, 48))

    def feather(self, out, name, pts, widths, normal, bones, k=0.012, thick=0.024, stops=FIRE):
        b = Blade(pts, widths, thick, normal)
        self.blades[name] = (b, stops)
        out.append(Part(name, b, k, bones, name, tau=0.008))

    def extras(self):
        out, self.blades = [], {}
        # The crest: five flames, the middle one tallest, leaning back like a fire in the wind.
        w = const_w(Head=1)
        crest = [(0.0, RED), (0.35, ORANGE), (0.7, AMBER), (1.0, PALE)]
        for i, (sx, y, L, lean, q) in enumerate(((0, 0.475, 0.36, 0.25, 0.085), (0, 0.39, 0.68, 0.42, 0.115), (0, 0.29, 0.44, 0.75, 0.09), (-1, 0.37, 0.4, 0.45, 0.075), (1, 0.37, 0.4, 0.45, 0.075))):
            x = sx * 0.05
            pts = [(x, y, 1.64), (x + sx * 0.08, y - lean * L * 0.25 - 0.03, 1.66 + L * 0.35), (x + sx * 0.15, y - lean * L * 0.8, 1.66 + L * 0.7), (x + sx * 0.13, y - lean * L * 0.9 + 0.03, 1.66 + L)]
            self.feather(out, "crest%d" % i, pts, [q * 0.9, q, q * 0.55, 0.012], (1, 0.35 * -sx, 0), w, 0.03, 0.036, crest)
        # The wings: five great separate feathers a side, held up and back. The low ones ride on the wing bones and spread
        # when it runs; the high ones only sway, so they never fold across the back.
        for s, sx in SIDES.items():
            for i, (up, L, q, swing) in enumerate(((8, 0.74, 0.085, 0.8), (28, 0.88, 0.095, 0.6), (47, 1.0, 0.1, 0.45), (65, 1.04, 0.1, 0.35), (83, 0.92, 0.09, 0.3))):
                a = math.radians(up)
                o = np.array((sx * 0.62, -0.78, 0.0))
                d = o * math.cos(a) + np.array((0, 0, 1.0)) * math.sin(a)
                lift = -o * math.sin(a) + np.array((0, 0, 1.0)) * math.cos(a)
                p0 = np.array((sx * 0.3, 0.06 - 0.03 * i, 1.0 + 0.045 * i))
                pts = [p0, p0 + d * L * 0.36 - lift * L * 0.05, p0 + d * L * 0.74 - lift * L * 0.02, p0 + d * L + lift * L * 0.13]
                n = np.array((sx * 0.78, 0.62, 0.0))
                bone = "Wing%s_%s" % (s, "Lower" if i < 2 else "Upper")
                self.feather(out, "wing%s%d" % (s, i), pts, [q * 0.5, q, q * 0.92, 0.014], n, const_w(**{bone: swing, "Chest": 1 - swing}), 0.01)
            out.append(Part("arm" + s, path([(sx * 0.27, 0.16, 0.98), (sx * 0.33, 0.07, 1.1), (sx * 0.33, -0.05, 1.2)], [0.07, 0.085, 0.05]), 0.04,
                const_w(**{"Wing%s_Upper" % s: 0.4, "Chest": 0.6}), "arm", tau=0.01))
        # The train: five plumes that rise, arch over and end in flames.
        tail = lambda t: const_w(Tail1=1 - t, Tail2=t)
        for i, (sx, L, rise, q) in enumerate(((0, 1.1, 0.9, 0.12), (-0.5, 1.06, 0.7, 0.115), (0.5, 1.06, 0.7, 0.115), (-1, 0.98, 0.36, 0.105), (1, 0.98, 0.36, 0.105))):
            p0 = np.array((sx * 0.1, -0.4, 1.12 - 0.05 * abs(sx)))
            f = lambda out_, back, up: tuple(p0 + np.array((sx * out_, -back * L, up)))
            pts = [tuple(p0), f(0.14, 0.22, rise * 0.48), f(0.34, 0.52, rise * 0.88), f(0.48, 0.82, rise), f(0.62, 1.06, rise * 0.86)]
            self.feather(out, "tail%d" % i, pts, [0.05, q * 0.68, q, q * 0.8, 0.014], (sx * 0.7, 0.62, 0.78), tail(0.5), 0.012, 0.034)
        out.append(Part("rump", cone_sdf((0, -0.34, 1.08), (0, -0.52, 1.26), 0.17, 0.07), 0.06, const_w(Hips=0.4, Tail1=0.6), "body"))
        return out

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        lit = smoothstep(-0.7, 0.8, N[:, 2])
        # Body: from white gold on the chest over orange to deep crimson at the rump, in one sweep.
        body = np.isin(region, ["body", "drum", "neck", "head", "wing", "arm"])
        t = np.clip((0.52 - y) / 0.95 + 0.25 * np.clip(z - 1.15, 0, 1), 0, 1)
        c = ramp(t, [(0.0, PALE), (0.13, AMBER), (0.34, ORANGE), (0.6, RED), (1.0, CRIMSON)])
        c = np.where((region == "head")[:, None], ramp(np.clip((z - 1.5) / 0.2, 0, 1), [(0, ORANGE), (0.6, RED), (1, RED)]), c)
        c = mix(c, ORANGE, 0.75 * smoothstep(1.02, 0.6, z) * smoothstep(0.1, -0.15, y))              # lit from under
        c = c * (0.86 + 0.16 * lit)[:, None]
        col = np.where(body[:, None], c, col)
        wing = region == "wing"
        col = np.where(wing[:, None], ramp(np.clip((0.2 - y) / 0.55, 0, 1), [(0, AMBER), (0.4, ORANGE), (1, RED)]) * (0.88 + 0.14 * lit)[:, None], col)
        for name, (b, stops) in self.blades.items():
            m = region == name
            if m.any():
                t, u, _, _, W = b.where(P[m])
                c = ramp(t, stops)
                c = mix(c, PALE, 0.55 * smoothstep(0.14, 0.05, np.abs(u) / np.maximum(W, 0.03)) * smoothstep(1.0, 0.7, t))    # its shaft
                col[m] = c * (0.9 + 0.1 * lit[m])[:, None]
        return col


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def plume(M, at, a, L, w, bands, curl=0.0, t=0.09, base=0.35):
    """A flat feather in M's XZ plane from `at` (x, z), setting off at angle a and bending by curl.
    bands: (kit, paint, where it ends) from the quill to the tip."""
    marks = [0.0, 0.2, 0.42, 0.62, 0.8, 1.0]
    wide = {0.0: base, 0.2: 0.76, 0.42: 1.0, 0.62: 0.94, 0.8: 0.66, 1.0: 0.02}
    p, rows, last = V(at[0], 0, at[1]), [], 0.0
    for u in marks:
        b = a + curl * u
        d = V(math.cos(b), 0, math.sin(b))
        p = p + d * L * (u - last)
        n, h, last = V(-d.z, 0, d.x), w / 2 * wide[u], u
        th = t * (1 - 0.7 * u)
        v = d * L * 0.1 * math.sin(math.pi * min(1, u * 1.1)) if 0 < u < 1 else d * 0            # the colours change in arrows, as barbs grow
        rows.append([M @ (p + n * h - v * 0.6), M @ (p + v + V(0, -th, 0)), M @ (p - n * h - v * 0.6), M @ (p + v + V(0, th, 0))])
    i = 0
    for kit, key, end in bands:
        j = min(range(len(marks)), key=lambda m: abs(marks[m] - end))
        if kit is not None:
            kit.loft(rows[i:j + 1], key, caps=i == 0)
        i = j


def burning(k, g):
    """A feather of the firebird: wine red at the quill, alight at the tip."""
    return [(k, "phoenix_wine", 0.2), (k, "phoenix_crimson", 0.42), (k, "phoenix_flame", 0.62), (k, "phoenix_orange", 0.8), (g, "r_glow", 1.0)]


def tongue(k, at, h, r, key, lean=(0.0, 0.0), seed=0, sides=7):
    """A flame, lighter than race_courses' own."""
    x, y, z = at
    s = 0.35 * r * (-1) ** seed
    vine(k, [(x, y, z), (x + s, y + lean[1] * 0.3, z + h * 0.3), (x - s * 0.8 + lean[0] * 0.6, y + lean[1] * 0.6, z + h * 0.66), (x + s * 0.7 + lean[0], y + lean[1], z + h)], [r * 0.62, r, r * 0.52, r * 0.03], key, sides, 2)


def nest(k, g, at, r, h, seed=1, twigs=20, lit=4, thick=0.13):
    """Round and deep, woven of thick twigs, some still glowing."""
    x, y, z = at
    k.lathe([(r * 0.62, 0), (r * 0.96, h * 0.45), (r * 0.98, h * 0.82), (r * 0.8, h * 0.86), (r * 0.62, h * 0.5), (0, h * 0.42)], 16, "phoenix_twig", at=at)
    rng = random.Random(seed)
    for i in range(twigs):
        a, q = TAU * i / twigs + rng.uniform(-0.1, 0.1), ((i * 3 + i // 4) % 4) / 3
        z0 = z + h * (0.2 + 0.68 * q)
        R = r * (0.86 + 0.2 * q)
        span, dz = rng.uniform(0.55, 0.8), rng.uniform(-0.2, 0.24) * h
        kit, key = (g, "r_glow") if lit and i % (twigs // lit) == 1 else (k, "phoenix_twig2" if i % 2 else "phoenix_twig")
        pts = [V(x + math.cos(a + e * span) * R * (1.0 if e == 0 else 1.05), y + math.sin(a + e * span) * R * (1.0 if e == 0 else 1.05), z0 + e * dz) for e in (-1, 0, 1)]
        q = thick * rng.uniform(0.8, 1.15)
        kit.tube(pts, [q * 0.7, q, q * 0.45], key, 5)


def egg(k, at, r, h, key="phoenix_brass", M=None, points=6):
    """Golden, and flames painted round its lower half."""
    M, n = (M or Matrix.Identity(4)) @ Tr(at), points * 2
    prof = [(0, 0), (0.55, 0.05), (0.86, 0.2), (1.0, 0.4), (0.9, 0.62), (0.62, 0.84), (0.3, 0.965), (0, 1.0)]
    wide = lambda t: float(np.interp(t, [t for _, t in prof], [q for q, _ in prof]))
    row = lambda t: [M @ V(math.cos(TAU * i / n) * r * wide(t[i % 2]), math.sin(TAU * i / n) * r * wide(t[i % 2]), t[i % 2] * h) for i in range(n)]
    zones = (("phoenix_crimson", ((0.02, 0.02), (0.1, 0.16), (0.2, 0.36), (0.26, 0.5))), ("phoenix_orange", ((0.26, 0.5), (0.36, 0.62), (0.44, 0.72))),
             (key, ((0.44, 0.72), (0.62, 0.78), (0.84, 0.84), (0.965, 0.965), (0.995, 0.995))))
    for key2, marks in zones:
        k.loft([row(t) for t in marks], key2, caps=False)


def brazier(s, at, q=1.0, h=1.0, fire=1.0):
    """A golden bowl on a stem, with a fire in it. h: the height of the stem."""
    k, (x, y, z) = s.k, at
    k.lathe([(0.5 * q, 0), (0.5 * q, 0.16 * q), (0.2 * q, 0.34 * q), (0.17 * q, h), (0.5 * q, h + 0.28 * q), (0.62 * q, h + 0.55 * q), (0.5 * q, h + 0.55 * q), (0, h + 0.4 * q)], 12, "phoenix_brass", at=at)
    k.lathe([(0.6 * q, h + 0.3 * q), (0.66 * q, h + 0.4 * q), (0.62 * q, h + 0.5 * q)], 12, "phoenix_crimson", at=at, caps=False)
    if fire:
        g = s.part("Glow")
        tongue(g, (x, y, z + h + 0.42 * q), 1.5 * q * fire, 0.36 * q, "r_glow")
        tongue(k, (x - 0.24 * q, y - 0.12 * q, z + h + 0.42 * q), 0.9 * q * fire, 0.22 * q, "phoenix_orange", (-0.12 * q, 0), 1, 6)
        tongue(k, (x + 0.26 * q, y - 0.1 * q, z + h + 0.42 * q), 1.0 * q * fire, 0.22 * q, "phoenix_crimson", (0.12 * q, 0), 0, 6)


def firewing(k, g, M, q, feathers=8, up=1.45, out=0.12):
    """A wing of flame reaching along M's +X, its feathers up: long ones behind, short golden ones before them."""
    arm = lambda t: V(q * t, 0, q * 0.3 * math.sin(min(1, t * 1.1) * math.pi * 0.72))
    lean = lambda t: up + (out - up) * t ** 1.3
    for i in range(feathers):
        t = i / (feathers - 1)
        p = arm(0.12 + 0.88 * t)
        plume(M @ Tr((0, 0.02 * q + 0.014 * q * (-1) ** i, 0)), (p.x, p.z), lean(t), q * (0.37 + 0.2 * math.sin(t * math.pi * 0.85)), q * 0.19, burning(k, g), 0.34 * (1 - t) - 0.12, 0.03 * q)
    for i in range(feathers - 2):
        t = i / (feathers - 3)
        p = arm(0.08 + 0.86 * t)
        plume(M @ Tr((0, -0.05 * q, 0)), (p.x, p.z - 0.05 * q), lean(t) - 0.1, q * 0.27, q * 0.19, [(k, "phoenix_flame", 0.42), (k, "phoenix_orange", 0.62), (k, "phoenix_gold", 1.0)], 0.15, 0.026 * q)
    k.tube([M @ (arm(t / 7) + V(0, -0.07 * q, -0.045 * q)) for t in range(8)], [q * w for w in (0.07, 0.075, 0.07, 0.064, 0.056, 0.046, 0.034, 0.018)], "phoenix_crimson", 7)


def twist(k, a, b, r, n=3, turns=1.0, keys=("phoenix_twig", "phoenix_twig2", "phoenix_twig"), per=8, sides=6, swell=0.0, spread=0.62):
    """Branches wound round one another from a to b."""
    M = along(a, V(*b) - V(*a))
    L = (V(*b) - V(*a)).length
    for i in range(n):
        pts = []
        for j in range(per + 1):
            t = j / per
            q = r * spread * (1 + swell * abs(2 * t - 1) ** 2)
            pts.append(M @ V(math.cos(TAU * (i / n + turns * t)) * q, math.sin(TAU * (i / n + turns * t)) * q, L * t))
        k.tube(pts, r * 0.56, keys[i % len(keys)], sides)


def swag(k, g, a, b, drop, w, key="phoenix_silk", n=8):
    """Silk hung between two points, its hem alight."""
    a, b, rows = V(*a), V(*b), []
    low = lambda t: a.lerp(b, t) - V(0, 0, drop * 4 * t * (1 - t))
    for i in range(n + 1):
        t = i / n
        p, h = low(t), w * (0.35 + 0.65 * math.sin(math.pi * min(1, max(0, t))))
        rows.append([p + V(0, -0.05, 0), p + V(0, -0.16, -h * 0.5), p + V(0, -0.05, -h), p + V(0, 0.05, -h), p + V(0, -0.04, -h * 0.5), p + V(0, 0.05, 0)])
    k.loft(rows, key)
    g.tube([low(i / n) + V(0, 0, -w * (0.35 + 0.65 * math.sin(math.pi * i / n))) for i in range(n + 1)], 0.055, "r_glow", 5)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):                                              # two braziers and a branch with silk over it
    k, g = s.k, s.part("Glow")
    for x in (-2.2, 2.2):
        brazier(s, (x, 0, 0), 0.72, 1.25, 0.75)
    twist(k, (-2.15, 0, 1.4), (2.15, 0, 1.4), 0.17, 2, 2.0, per=11)
    twist(k, (-2.15, 0, 0.62), (2.15, 0, 0.62), 0.13, 2, 1.5, sides=5)
    swag(k, g, (-1.9, -0.12, 1.42), (0, -0.12, 1.42), 0.12, 0.55)
    swag(k, g, (0, -0.12, 1.42), (1.9, -0.12, 1.42), 0.12, 0.55)


def bale(s):                                                # the egg itself
    k, g = s.k, s.part("Glow")
    nest(k, g, (0, 0, 0), 1.95, 1.5, 4, 24, 6, 0.17)
    egg(k, (0, 0, 0.5), 1.28, 3.55, points=7)
    for e in (-1, 1):
        plume(Tr((0, 0.75, 0)), (e * 1.15, 0.7), math.pi / 2 - e * 0.2, 3.7, 1.0, burning(k, g), e * 0.1, 0.12)
        plume(Tr((0, 0.15, 0)), (e * 1.55, 0.8), math.pi / 2 - e * 0.3, 2.3, 0.75, burning(k, g), e * 0.12, 0.1)


def swirl(kit, key, r, z, n=7, depth=0.3, turn=0.0, sy=1.28, h=0.05):
    """A flat sun of flames, all leaning the same way."""
    pts = []
    for i in range(n):
        for da, q in ((0.0, 1 - depth), (0.34, 1 - depth * 0.62), (0.72, 0.93), (0.98, 1.0), (0.93, 0.88)):
            a = TAU * (i + da) / n + turn
            pts.append((math.cos(a) * r * q, math.sin(a) * r * q * sy))
    kit.loft([[V(x, y, z) for x, y in pts], [V(x, y, z + h) for x, y in pts]], key)


def mud(s):                                                 # ash, and a fire that is still alive in it
    k, g = s.k, s.part("Glow")
    puddle(s, "phoenix_ash", "phoenix_soot", seed=7, wob=0.05)
    swirl(k, "phoenix_crimson", 1.78, 0.1)
    swirl(k, "phoenix_flame", 1.42, 0.13, turn=0.2)
    swirl(k, "phoenix_orange", 1.08, 0.16, turn=0.4)
    swirl(g, "r_glow", 0.72, 0.19, turn=0.6)
    for a in (0.5, 2.5, 4.4):                               # three charred twigs at the edge
        c, d = math.cos(a) * 2.05, math.sin(a) * 2.62
        k.tube([(c - d * 0.22, d + c * 0.3, 0.2), (c, d, 0.34), (c + d * 0.2, d - c * 0.34, 0.24)], [0.1, 0.13, 0.05], "phoenix_twig", 6)


def boost(s):                                               # a feather that fell off him, in a ring of flame
    k, g = s.k, s.part("Glow")
    M = Rot(0.16, 4, "Y")
    plume(M @ Tr((0, 0, 0.0)), (-0.1, 0.1), math.pi / 2, 2.7, 1.0, [(k, "phoenix_crimson", 0.2), (k, "phoenix_flame", 0.42), (k, "phoenix_orange", 0.62), (k, "phoenix_gold", 0.8), (k, "phoenix_cream", 1.0)], -0.12, 0.2)
    k.tube([M @ V(-0.1, 0, -0.02), M @ V(-0.1, 0, 0.5)], [0.05, 0.09], "phoenix_brass", 7)
    for e in (-1, 1):
        k.tube([M @ V(-0.1, e * 0.17, 0.4), M @ V(-0.08, e * 0.2, 1.1), M @ V(0.0, e * 0.15, 1.75), M @ V(0.03, e * 0.08, 2.2)], [0.06, 0.06, 0.045, 0.02], "phoenix_brass", 5)
    torus(g, Tr((0, 0, 1.3)) @ Rot(0.35, 4, "Y") @ Rot(0.2, 4, "X"), 0.72, 0.065, "r_glow", 22, 6)


def roller(s):                                              # a wheel of fire
    k, g = s.k, s.part("Glow")
    c = Tr((0, 0, 1.9))
    k.lathe([(1.08, -0.4), (1.24, -0.28), (1.24, 0.28), (1.08, 0.4)], 22, "phoenix_brass", M=c @ X90, closed=True)
    g.lathe([(1.1, -0.2), (0.75, -0.44), (0.3, -0.56), (0, -0.58), ], 20, "r_glow", M=c @ X90, caps=False)
    g.lathe([(1.1, 0.2), (0.75, 0.44), (0.3, 0.56), (0, 0.58)], 20, "r_glow", M=c @ X90, caps=False)
    for i in range(12):
        M = c @ Rot(TAU * i / 12, 4, "Y")
        key = ("phoenix_crimson", "phoenix_orange", "phoenix_gold")[i % 3]
        pts = [M @ V(x, 0, z) for x, z in ((0.0, 1.1), (0.16, 1.42), (0.46, 1.66), (0.92, 1.66))]
        k.tube(pts, [0.3, 0.29, 0.19, 0.02], key, 6)
    for e in (-1, 1):                                       # a flame of three on either side
        for i in range(3):
            M = c @ Rot(TAU * i / 3, 4, "Y") @ Tr((0, e * 0.6, 0))
            plume(M, (0.0, 0.0), math.pi / 2, 1.05, 0.5, [(k, "phoenix_crimson", 1.0)], -0.9, 0.08, 0.7)
        k.lathe([(0.3, -0.1), (0.24, 0.12), (0, 0.18)], 10, "phoenix_brass", M=c @ Tr((0, e * 0.62, 0)) @ (X90 if e < 0 else Rot(-math.pi / 2, 4, "X")))


def rail(s):
    k, g = s.k, s.part("Glow")
    twist(k, (-4.0, 0, 0), (-4.0, 0, 2.2), 0.3, 3, 0.7, per=6, swell=0.5)
    k.lathe([(0.2, 0), (0.46, 0.24), (0.52, 0.46), (0.4, 0.46), (0, 0.34)], 12, "phoenix_brass", at=(-4.0, 0, 2.05))
    tongue(g, (-4.0, 0, 2.4), 1.1, 0.27, "r_glow")
    twist(k, (-3.8, 0, 1.95), (3.9, 0, 1.95), 0.15, 2, 2.5, per=14)
    twist(k, (-3.8, 0, 0.5), (3.9, 0, 0.5), 0.13, 2, 2.5, ("phoenix_twig2", "phoenix_twig"), per=12, sides=5)
    for x in (-1.9, 1.9):
        swag(k, g, (x - 1.85, -0.12, 1.98), (x + 1.85, -0.12, 1.98), 0.22, 0.72, "phoenix_silk")
    plume(Tr((0, -0.2, 0)), (0, 0.35), math.pi / 2, 2.4, 0.62, burning(k, g), 0.0, 0.1)


def firebird(k, g, M, q):
    """Its breast, neck and head, seen from the front, rising out of a ring of flame. About 4.6 q high."""
    k.lathe([(0, 0), (0.62 * q, 0.35 * q), (0.86 * q, 1.0 * q), (0.7 * q, 1.7 * q), (0.4 * q, 2.3 * q), (0.34 * q, 2.7 * q)], 10, "phoenix_crimson", M=M @ Matrix.Diagonal((1, 0.72, 1, 1)))
    P = M @ Tr((0, -0.5 * q, 0.35 * q)) @ Matrix.Diagonal((1, 0.5, 1, 1))
    k.lathe([(0, 0), (0.36 * q, 0.25 * q), (0.5 * q, 0.75 * q), (0.36 * q, 1.35 * q), (0, 1.9 * q)], 10, "phoenix_gold", M=P)
    ball(k, (0, -0.05 * q, 2.95 * q), 0.5 * q, "phoenix_orange", 10, 6, 1.0, M)
    R2.cone(k, M @ V(0, -0.45 * q, 2.92 * q), M.to_3x3() @ V(0, -1, -0.45), 0.55 * q, 0.2 * q, "phoenix_gold", 7)
    for e in (-1, 1):
        ball(k, (e * 0.27 * q, -0.4 * q, 3.1 * q), 0.12 * q, "phoenix_soot", 8, 5, 1.0, M)
    for a, L in ((0, 1.6), (0.42, 1.25), (-0.42, 1.25), (0.85, 0.85), (-0.85, 0.85)):
        plume(M @ Tr((0, 0.08 * abs(a) * q, 0)), (math.sin(a) * 0.25 * q, 3.25 * q), math.pi / 2 - a, L * q, 0.42 * q, [(k, "phoenix_flame", 0.2), (k, "phoenix_orange", 0.42), (k, "phoenix_gold", 0.8), (g, "r_glow", 1.0)], a * 0.35, 0.1 * q)


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        x = e * 10.9
        k.lathe([(1.9, 0), (1.9, 0.4), (1.45, 0.7), (1.15, 1.0)], 10, "phoenix_brass", at=(x, 0, 0))
        twist(k, (x, 0, 0.3), (x, 0, 10.4), 0.72, 3, 0.9, per=7, sides=5, swell=0.55, spread=0.72)
        twist(g, (x, 0, 0.6), (x, 0, 10.2), 0.3, 1, 0.9, ("r_glow",), per=9, sides=4, spread=3.1)
        k.lathe([(0.55, 0), (0.62, 9.6)], 8, "phoenix_wine", at=(x, 0, 0.6))
        for z in (3.6, 6.9):
            k.lathe([(1.02, -0.22), (1.18, 0), (1.02, 0.22)], 10, "phoenix_brass", at=(x, 0, z), caps=False)
        k.lathe([(0.7, 0), (1.35, 0.7), (1.6, 1.4), (1.3, 1.4), (0, 1.1)], 12, "phoenix_brass", at=(x, 0, 10.1))
        k.lathe([(1.5, 0.92), (1.64, 1.1), (1.5, 1.3)], 12, "phoenix_crimson", at=(x, 0, 10.1), caps=False)
        tongue(g, (x, 0, 11.2), 3.4, 0.85, "r_glow", sides=7)
        tongue(k, (x - 0.55, -0.45, 11.2), 2.1, 0.5, "phoenix_orange", (-0.2, 0), 1, 5)
        tongue(k, (x + 0.55, -0.4, 11.2), 2.3, 0.5, "phoenix_crimson", (0.2, 0), 0, 5)
        for i, (dx, y, h, a) in enumerate(((2.1, 0.2, 6.6, 0.1), (1.5, -1.6, 4.4, 0.02))):       # feathers for banners
            plume(Tr((e * (10.9 + dx), y, 0)), (0, 0.2), math.pi / 2 - e * a, h, 1.35 - 0.3 * i, burning(k, g), -e * 0.16, 0.16)
        firewing(k, g, Tr((e * 0.75, 0, 12.75)) @ (Matrix.Identity(4) if e > 0 else Rot(math.pi, 4, "Z") @ Matrix.Diagonal((1, -1, 1, 1))), 7.3)
    twist(k, (-10.6, 0.1, 12.45), (10.6, 0.1, 12.45), 0.42, 2, 1.5, per=12, sides=5)
    torus(g, Tr((0, 0.35, 15.0)) @ X90, 2.35, 0.14, "r_glow", 24, 5)
    firebird(k, g, Tr((0, -0.75, 12.3)), 1.08)
    sign(s, 11.0, key="phoenix_wine", frame="phoenix_brass", y=-0.8)


def decora(s):                                              # the nest, on the tree that holds it up
    k, g = s.k, s.part("Glow")
    for i in range(5):
        a = TAU * i / 5 + 0.3
        c, d = math.cos(a), math.sin(a)
        vine(k, [(c * 2.3, d * 2.0, 0), (c * 1.15, d * 1.0, 1.1), (c * 0.62, d * 0.55, 2.6), (c * 1.5, d * 1.4, 4.4)], [0.5, 0.42, 0.42, 0.24], "phoenix_twig" if i % 2 else "phoenix_twig2", 7, 3)
    k.lathe([(0.8, 0), (0.66, 3.4)], 8, "phoenix_twig")
    nest(k, g, (0, 0, 3.7), 2.75, 1.9, 9, 28, 6, 0.22)
    egg(k, (0, 0, 4.6), 1.45, 3.7, points=7)
    for i, (x, y, L, a) in enumerate(((-1.9, 0.9, 4.8, 0.2), (1.9, 0.9, 4.8, -0.2), (-2.4, -0.3, 3.3, 0.34), (2.4, -0.3, 3.3, -0.34))):
        plume(Tr((0, y, 0)), (x, 4.7), math.pi / 2 + a, L, 1.25, burning(k, g), -a * 0.3, 0.15)
    M = Tr((0, 0, 9.0)) @ Rot(0.14, 4, "X")
    torus(k, M, 1.25, 0.15, "phoenix_brass", 22, 6)         # a crown of flame over it
    for i in range(6):
        a = TAU * i / 6
        p = M @ V(math.cos(a) * 1.25, math.sin(a) * 1.25, 0.05)
        tongue(g if i % 2 else k, p, 1.35, 0.27, "r_glow" if i % 2 else "phoenix_orange", (math.cos(a) * 0.25, math.sin(a) * 0.25), i, 6)
    brazier(s, (1.7, -2.3, 0), 0.85, 1.0, 1.0)


def decorb(s):                                              # a brazier between two burning feathers, and a clutch of eggs
    k, g = s.k, s.part("Glow")
    brazier(s, (0.1, 0.2, 0), 1.25, 1.7, 1.0)
    for e, h in ((-1, 3.7), (1, 3.1)):
        plume(Tr((0, 0.35, 0)), (0.1 + e * 0.75, 0.0), math.pi / 2 - e * 0.32, h, 0.95, burning(k, g), -e * 0.22, 0.12)
    nest(k, g, (-0.75, -0.95, 0), 0.8, 0.6, 3, 12, 2, 0.09)
    egg(k, (-0.75, -0.95, 0.2), 0.5, 1.3, points=5)


# ---------------------------------------------------------------------------------------------------------------------
# The bridges
# ---------------------------------------------------------------------------------------------------------------------
_w = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
MATERIALS = dict(a=_w((186, 72, 50), (222, 108, 68)), b=_w((214, 118, 58), (244, 160, 88)), c=_w((156, 48, 50), (194, 78, 64)), beam=sol((92, 48, 48), (142, 80, 62), 1.2),
    trim=sol((214, 142, 46), (255, 208, 106), 0.7), stone=("stone", dict(c0=(176, 112, 104), c1=(222, 164, 142), mortar=(250, 196, 120), scale=0.55)),
    block=sol((204, 146, 122), (240, 194, 160), 0.7), rock=sol((104, 62, 74), (152, 100, 104), 0.8))
LINE_ROPE = "phoenix_brass"
SWING = ("chain", "phoenix_brass")


def top(s):                                                 # an egg about to hatch
    k, g = s.k, s.part("Glow")
    nest(k, g, (0, 0, 0), 0.76, 0.75, 5, 14, 2, 0.085)
    egg(k, (0, 0, 0.3), 0.5, 1.35, points=5)
    for i in range(4):
        M = Rot(TAU * i / 4 + math.pi / 4, 4, "Z")
        plume(M, (0.62, 0.35), math.pi / 2 - 0.1, 2.0, 0.42, burning(k, g), 0.25, 0.06)


def hanging(s, x, z, i):                                    # feathers, two crossed so that you see one from everywhere
    k, g = s.k, s.part("Glow")
    k.lathe([(0.1, -0.16), (0.13, -0.05), (0, 0.04)], 7, "phoenix_brass", at=(x, 0, z))
    if i % 2:
        for q in (0.25, 0.75):
            plume(Tr((x, 0, z)) @ Rot(q * math.pi, 4, "Z"), (0, -0.05), -math.pi / 2, 1.05, 0.34, burning(k, g), 0.0, 0.05)
    else:
        egg(k, (x, 0, z - 0.95), 0.29, 0.82, points=4)


def emblem(s, M):                                           # the firebird, wings up
    k, g = s.k, s.part("Glow")
    k.lathe([(1.1, 0), (1.1, 0.08), (0.96, 0.12)], 24, "phoenix_wine", M=M @ X90)
    torus(k, M @ X90 @ Tr((0, 0, 0.08)), 1.08, 0.07, "phoenix_brass", 24, 5)
    F = M @ Tr((0, -0.2, 0))
    for e in (-1, 1):
        for a, L in ((1.2, 0.78), (0.75, 0.86), (0.3, 0.8)):
            plume(F, (e * 0.12, -0.12), a if e > 0 else math.pi - a, L, 0.27, burning(k, g), 0.4 * e, 0.05)
        plume(F, (e * 0.05, -0.3), -math.pi / 2 + e * 0.35, 0.62, 0.22, burning(k, g), e * 0.3, 0.05)
    plume(F @ Tr((0, -0.04, 0)), (0, -0.62), math.pi / 2, 1.25, 0.42, [(k, "phoenix_orange", 0.42), (k, "phoenix_gold", 0.8), (k, "phoenix_cream", 1.0)], 0.0, 0.1)
    ball(k, (0, -0.06, 0.5), 0.17, "phoenix_gold", 9, 6, 1.0, F)
