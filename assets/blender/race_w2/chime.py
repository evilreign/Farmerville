"""Tier 27: Maestro Chime and the Singing Crystals: a pipe organ of crystal, bells, tuning forks, and an orchestra on the loose."""
import math

import numpy as np
from mathutils import Matrix, Vector

from race_chickens import (Part, RaceChicken, SIDES, bc, collar, cone as ccone, const_w, dress, mix, path, rgb, sd_ellipsoid, smoothstep)
from race_courses import TAU, V, along, puddle, sign, smooth, sol, spike, torus, vine
from race_courses2 import X90, Y90, ball
from race_w2.forge import calm, crisp
from race_w2.moth import curve, plate
from race_w2.phoenix import Blade

PAINTS = {
    "chime_ice": sol((116, 178, 236), (208, 238, 255), 0.45), "chime_white": sol((196, 214, 242), (255, 255, 255), 0.45), "chime_rose": sol((228, 134, 176), (255, 210, 226), 0.45),
    "chime_deep": sol((66, 104, 196), (128, 172, 240), 0.5), "chime_night": sol((26, 32, 78), (60, 72, 134), 0.6), "chime_silver": sol((150, 160, 186), (236, 242, 252), 0.6),
    "chime_velvet": sol((150, 38, 88), (212, 84, 132), 0.7), "chime_ink": sol((18, 22, 58), (44, 54, 112), 0.5), "chime_skin": sol((232, 230, 236), (255, 254, 250), 0.6),
    "chime_gold": sol((232, 172, 84), (255, 230, 158), 0.6),
}
THEME = dict(rooster="Maestro Chime", chicken="Chime", size=2.15, boost="HIGH NOTE!", hits=dict(bale="DONG!", hurdle="PLINK!", mud="GLISSANDO!", roller="BA-DUM!"),
             sign="SINGING CRYSTALS", signColor=(255, 236, 246), track=("Marble", ((142, 152, 196), (133, 143, 188))), infield=("Slate", (52, 60, 112)), glow=(140, 214, 255), tint=(236, 150, 190))
FACE = (1.02, 0.17, -0.02)


class Bird(RaceChicken):
    """Maestro Chime: taps twice, raises a wing, and every crystal in the cavern draws breath."""
    VARIANTS = ["Chime"]
    SYMMETRIC = False
    TARGET_TRIS = 6300
    TRIS = (2000, 8000)
    LO, HI = (-0.76, -1.25, -0.03), (0.76, 0.9, 2.45)
    DROP = ("comb", "wattle", "tail", "wingL", "wingR")
    IRIS = rgb(255, 128, 178)
    PAL = dict(base=rgb(150, 200, 244), light=rgb(238, 250, 255), deep=rgb(104, 136, 218), neck=rgb(214, 236, 255), edge=rgb(66, 74, 124),
        tail=rgb(150, 200, 244), leg=rgb(134, 150, 196), beak=rgb(255, 200, 120), comb=rgb(214, 224, 240))
    WING = ((0.075, 0.31, 0.165), (0.372, -0.08, 0.99), -12)   # the sleeve of the folded one: its half sizes, middle and tilt
    PIPES = ((-0.3, 0.5), (-0.155, 0.7), (0.0, 0.9), (0.155, 0.7), (0.3, 0.5))

    def pipe_axis(self, x):
        t = math.radians(60)
        return np.array((x * 0.72, -0.47 + 0.25 * abs(x), 1.1)), np.array((x * 0.5, -math.cos(t), math.sin(t))) / np.linalg.norm((x * 0.5, -math.cos(t), math.sin(t)))

    def paint(self, parts, P, N, variant, fp):
        self.parts = parts
        return super().paint(parts, P, N, variant, fp)

    def extras(self):
        out, w, self.blades = [], const_w(Head=1), {}
        turn = bc.rot_z(32)                                 # a tuning fork for a comb, set askew so that it reads from every side
        c = np.array((0, 0.41, 1.7))
        at = lambda x, z: tuple(c + turn @ np.array((x, 0, z)))
        out.append(Part("fork", path([at(0, -0.02), at(0, 0.13)], [0.034, 0.034]), 0.008, w, "gold", tau=0.006))
        bend = [at(-0.105, 0.5), at(-0.105, 0.25), at(-0.075, 0.165), at(0, 0.13), at(0.075, 0.165), at(0.105, 0.25), at(0.105, 0.5)]
        out.append(Part("tines", path(bend, [0.032, 0.034, 0.036, 0.038, 0.036, 0.034, 0.032]), 0.006, w, "gold", tau=0.006))
        out.append(Part("foot", lambda P: sd_ellipsoid(P, (0, 0.41, 1.705), (0.062, 0.07, 0.04)), 0.01, w, "gold", tau=0.006))

        chest = const_w(Chest=0.75, Spine=0.25)
        half = lambda z: 0.075 + 0.95 * np.clip(1.0 - z, 0, 1) ** 1.35        # how far the coat stands open in front
        shirt = lambda P: bc.smax(np.abs(self.torso_sdf(P) - 0.008) - 0.02, np.maximum(0.1 - P[:, 1], 0.7 - P[:, 2]), 0.02)
        out.append(Part("shirt", shirt, 0.0, chest, "shirt", tau=0.008))

        def coat(P):                                        # cut away in front, down to a point behind
            x, y, z = P.T
            d = np.abs(self.torso_sdf(P) - 0.03) - 0.024
            d = bc.smax(d, np.where(y > 0.0, (half(z) - np.abs(x)) * 0.8, -1.0), 0.014)
            return bc.smax(d, 0.8 + 0.1 * smoothstep(-0.25, 0.25, y) - z, 0.014)

        def satin(P):                                       # the lapels: a broad band along its edge
            x, y, z = P.T
            a = np.abs(x) - half(z)
            wide = 0.085 * smoothstep(0.84, 1.08, z)
            return bc.smax(np.abs(self.torso_sdf(P) - 0.05) - 0.022, np.maximum(np.maximum(-a, a - wide) * 0.8, np.maximum(0.1 - y, 0.86 - z)), 0.012)
        out.append(Part("lapel", satin, 0.0, chest, "satin", tau=0.006))

        def coat_w(P):
            y = P[:, 1]
            h, c_ = np.clip(-y / 0.35, 0, 1), np.clip((y - 0.08) / 0.2, 0, 1)
            return {"Hips": h, "Chest": c_, "Spine": 1 - h - c_}
        out.append(Part("coat", coat, 0.0, coat_w, "coat", tau=0.008))
        tails = curve([(0, -0.11), (0.2, -0.12), (0.42, -0.09), (0.6, 0.02), (0.44, 0.09), (0.2, 0.11), (0, 0.11)])
        for sx in (-1, 1):
            out.append(Part("tails", plate(tails, (sx * 0.12, -0.44, 0.98), (sx * 0.14, -0.62, -0.72), (sx * 1.0, 0.0, 0.1), 0.024, -0.35 * sx), 0.02, const_w(Hips=0.75, Tail1=0.25), "tails", tau=0.008))
        out.append(collar("shirt", 1.225, 0.05, 0.006))
        n = const_w(Neck=0.55, Chest=0.45)
        for sx in (-1, 1):                                  # the bow tie
            wing = curve([(0, -0.035), (0.1, -0.09), (0.18, -0.105), (0.19, 0.0), (0.18, 0.105), (0.1, 0.09), (0, 0.035)], 3)
            out.append(Part("bow", plate(wing, (0, 0.475, 1.2), (sx * 1, -0.12, 0.05), (0, 0.05, 1), 0.036, 0.0, 0.02), 0.01, n, "bow", tau=0.006))
        out.append(Part("knot", lambda P: sd_ellipsoid(P, (0, 0.49, 1.2), (0.048, 0.05, 0.056)), 0.0, n, "bow", tau=0.006))

        tail = const_w(Tail1=0.5, Tail2=0.5)                # the organ
        out.append(Part("rump", ccone((0, -0.36, 1.08), (0, -0.52, 1.2), 0.15, 0.1), 0.06, const_w(Hips=0.5, Tail1=0.5), "coat"))
        for i, (x, L) in enumerate(self.PIPES):
            p, d = self.pipe_axis(x)
            def tube(P, p=p, d=d, L=L, r=0.066):
                q = P - p
                a = q @ d
                rad = np.linalg.norm(q - a[:, None] * d, axis=1)
                return bc.smax(rad - r * (0.45 + 0.55 * smoothstep(0.02, 0.17, a)), np.abs(a - L / 2) - L / 2, 0.012)
            out.append(Part("pipe%d" % i, tube, 0.008, tail, "pipe%d" % i, tau=0.006))
            def ring(P, p=p, d=d, L=L, r=0.066):
                q = P - p
                a = q @ d
                rad = np.linalg.norm(q - a[:, None] * d, axis=1)
                return bc.smax(rad - r - 0.016, np.abs(a - L + 0.03) - 0.032, 0.008)
            out.append(Part("cap", ring, 0.0, tail, "gold", tau=0.005))
        rail = [tuple(self.pipe_axis(x)[0] + self.pipe_axis(x)[1] * 0.3 + (0, -0.062, -0.03)) for x in (-0.38, -0.155, 0, 0.155, 0.38)]
        out.append(Part("rail", path(rail, [0.034] * 5), 0.0, tail, "gold", tau=0.005))
        rail2 = [tuple(self.pipe_axis(x)[0] + self.pipe_axis(x)[1] * 0.3 + (0, 0.062, 0.03)) for x in (-0.38, -0.155, 0, 0.155, 0.38)]
        out.append(Part("rail", path(rail2, [0.034] * 5), 0.0, tail, "gold", tau=0.005))
        size, mid, tip = self.WING                          # the left wing, folded: a sleeve, a cuff and three feathers of crystal
        low = calm(bc.chain_w([(-0.33, 0.14, 1.1), (-0.33, -0.12, 1.02), (-0.31, -0.6, 0.94)], ["WingL_Upper", "WingL_Lower"], blend=0.3), 0.6)
        turn = bc.rot_x(tip)
        out.append(Part("sleeve", lambda P: bc.smax(sd_ellipsoid(P, (-mid[0], mid[1], mid[2]), size, turn), -0.27 - P[:, 1], 0.015), 0.004, low, "coat", tau=0.006))
        out.append(Part("cuff", lambda P: bc.smax(sd_ellipsoid(P, (-mid[0], mid[1], mid[2]), tuple(q + 0.03 for q in size), turn), np.abs(P[:, 1] + 0.275) - 0.034, 0.014), 0.0, low, "cuff", tau=0.006))
        for i, (z, dz, L) in enumerate(((0.86, -0.02, 0.24), (0.925, 0.03, 0.33), (0.99, 0.09, 0.38))):
            self.quill(out, "quillL%d" % i, [(-0.385, -0.22, z), (-0.405, -0.28 - L * 0.5, z + dz * 0.4), (-0.395, -0.28 - L, z + dz)], [0.055, 0.062, 0.012], (1, 0, 0), low)
        up = const_w(WingR_Upper=0.35, Chest=0.65)          # the right one is raised, and the whole cavern holds its breath
        S, E, H = (0.27, 0.08, 1.06), (0.47, -0.02, 1.1), (0.58, 0.02, 1.36)
        out.append(Part("arm", path([S, E, H], [0.125, 0.105, 0.075]), 0.02, up, "coat", tau=0.01))
        out.append(Part("cuff", ccone((0.572, 0.018, 1.34), (0.592, 0.024, 1.39), 0.092, 0.092), 0.0, up, "cuff", tau=0.006))
        for i, (dx, dy, L) in enumerate(((-0.09, 0.05, 0.2), (0.05, 0.12, 0.2), (0.02, -0.1, 0.24))):
            self.quill(out, "quillR%d" % i, [(0.6, 0.025, 1.4), (0.605 + dx * 0.6, 0.03 + dy * 0.6, 1.4 + L * 0.55), (0.61 + dx, 0.03 + dy, 1.4 + L)], [0.045, 0.05, 0.012], (0.75, 0.65, 0), up)
        out.append(Part("baton", path([(0.61, 0.03, 1.44), (0.6, 0.12, 1.7), (0.585, 0.22, 2.0)], [0.026, 0.024, 0.02]), 0.0, up, "baton", tau=0.005))
        out.append(Part("grip", lambda P: sd_ellipsoid(P, (0.612, 0.02, 1.44), (0.042, 0.042, 0.06)), 0.0, up, "bow", tau=0.005))
        return out

    def quill(self, out, name, pts, widths, normal, bones):
        self.blades[name] = b = Blade(pts, widths, 0.026, normal)
        out.append(Part(name, b, 0.008, bones, name, tau=0.006))

    def shade(self, col, region, P, N, fp):
        x, y, z = P.T
        blue, ice, rose, deep = rgb(112, 186, 250), rgb(232, 248, 255), rgb(255, 158, 200), rgb(66, 112, 220)
        sheen = smoothstep(-0.4, 0.8, N[:, 2])
        on = lambda name, c0, c1, col, grow=0.006: mix(col, mix(c0, c1, sheen), crisp(self.parts, P, name, grow))
        glass = np.isin(region, ["body", "neck", "drum", "head"])
        rng = np.random.default_rng(11)                     # broad planes, blue in the depths and rose where the light comes through
        dirs = rng.normal(size=(16, 3))
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        dots = N @ dirs.T
        k = np.argmax(dots, 1)
        shades = np.array([mix(mix(blue[None], rose[None], np.array([(0.0, 0.6, 0.1, 0.3)[i % 4]])), ice[None], np.array([(0.1, 0.2, 0.55, 0.3, 0.0)[i % 5]]))[0] for i in range(16)])
        c = mix(shades[k], deep, 0.45 * smoothstep(0.95, 0.6, z))
        col = np.where(glass[:, None], c, col)
        for i, (px, L) in enumerate(self.PIPES):            # the organ: blue at the foot, its own colour at the mouth
            p, d = self.pipe_axis(px)
            a = (P - p) @ d / L
            tint = (rose, blue, ice, blue, rose)[i]
            c = mix(deep, tint, smoothstep(0.05, 0.5, a)) * (0.88 + 0.14 * sheen)[:, None]
            col = np.where((region == "pipe%d" % i)[:, None], c, col)
        for name, b in self.blades.items():
            m = region == name
            if m.any():
                t, u, _, _, W = b.where(P[m])
                col[m] = mix(mix(deep, blue, smoothstep(0, 0.5, t)), ice, 0.25 + 0.5 * smoothstep(-0.006, 0.006, u))
        col = on("shirt", rgb(206, 214, 238), rgb(255, 255, 255), col, 0.003)
        col = on("coat", rgb(22, 24, 58), rgb(70, 78, 136), col, 0.02)
        col = on("tails", rgb(22, 24, 58), rgb(70, 78, 136), col, 0.004)
        lining = (region == "tails") & (N[:, 2] < -0.25)
        col = np.where(lining[:, None], rgb(214, 74, 130), col)
        col = on("satin", rgb(92, 104, 176), rgb(160, 174, 232), col, 0.003)
        col = on("cuff", rgb(206, 214, 238), rgb(255, 255, 255), col, 0.003)
        col = on("gold", rgb(220, 148, 56), rgb(255, 226, 140), col, 0.004)
        col = on("bow", rgb(206, 44, 108), rgb(255, 122, 170), col, 0.004)
        return dress(col, region, N, {"baton": (rgb(236, 232, 226), rgb(255, 255, 255))})


# ---------------------------------------------------------------------------------------------------------------------
# Instruments
# ---------------------------------------------------------------------------------------------------------------------
def pipe(s, at, h, r, key="chime_ice", M=None, sides=10, mouth=True):
    """An organ pipe of crystal: a foot, a lit mouth with a silver lip, and a silver collar."""
    k = s.k
    M = (M or Matrix.Identity(4)) @ Matrix.Translation(at)
    f = min(2.4 * r, h * 0.25)
    k.lathe([(r * 0.4, 0), (r, f)], sides, "chime_silver", M=M, caps=False)
    k.lathe([(r, f), (r, h - 0.5 * r)], sides, key, M=M, caps=False)
    k.lathe([(r * 1.14, h - 0.6 * r), (r * 1.14, h - 0.1 * r), (r * 0.86, h), (r * 0.7, h - 0.12 * r), (0, h - 0.12 * r)], sides, "chime_silver", M=M, caps=False)
    if mouth:
        g = s.part("Glow")
        g.prism([(-0.42 * r, f + 0.25 * r), (0.42 * r, f + 0.25 * r), (0.34 * r, f + 0.85 * r), (0, f + 1.15 * r), (-0.34 * r, f + 0.85 * r)], -r * 1.04, -r * 0.6, "r_glow", axis="Y", M=M)
        k.box((1.2 * r, 0.3 * r, 0.22 * r), (0, -r * 0.95, f + 0.12 * r), "chime_silver", 0, M=M)


def bell(s, M, r, key="chime_silver", band="chime_rose", sides=14, clapper=True):
    """Hangs from M's origin; r is its mouth, and it is 2.1 r tall."""
    k = s.k
    k.lathe([(0.0, -0.2 * r), (0.3 * r, -0.24 * r), (0.5 * r, -0.44 * r), (0.6 * r, -1.0 * r)], sides, key, M=M, caps=False)
    k.lathe([(0.6 * r, -1.0 * r), (0.66 * r, -1.02 * r), (0.72 * r, -1.3 * r), (0.68 * r, -1.36 * r)], sides, band, M=M, caps=False)
    k.lathe([(0.67 * r, -1.33 * r), (0.8 * r, -1.62 * r), (1.0 * r, -1.86 * r), (1.0 * r, -1.98 * r), (0.86 * r, -1.98 * r), (0.6 * r, -1.4 * r), (0, -1.2 * r)], sides, key, M=M, caps=False)
    torus(k, M @ Matrix.Translation((0, 0, -0.1 * r)) @ X90, 0.16 * r, 0.06 * r, "chime_silver", 9, 4)
    if clapper:
        ball(s.part("Glow"), (0, 0, -1.98 * r), 0.24 * r, "r_glow", 9, 6, 1.0, M)


def fork(k, M, h, r, key="chime_silver", gap=0.17):
    """A tuning fork in M's XZ plane, standing on M's origin."""
    w = gap * h
    k.tube([M @ V(0, 0, z * h) for z in (0, 0.4)], [r * 0.9, r], key, 8)
    pts = [(-w, 1.0), (-w, 0.6), (-w * 0.8, 0.46), (0, 0.4), (w * 0.8, 0.46), (w, 0.6), (w, 1.0)]
    k.tube([M @ V(x, 0, z * h) for x, z in pts], [r, r * 1.05, r * 1.1, r * 1.15, r * 1.1, r * 1.05, r], key, 8)


def note(k, M, h, key="chime_velvet", kind=1, t=1.0):
    """A big note in M's XZ plane: head at the origin. kind 1 has a flag, 2 is a pair under one beam."""
    r = 0.25 * h
    for i in range(kind):
        H = M @ Matrix.Translation((i * 0.72 * h, 0, 0.1 * h * i))
        ball(k, (0, 0, 0), r, key, 12, 6, 0.74, H @ Matrix.Rotation(-0.38, 4, "Y") @ Matrix.Diagonal((1, 0.5 * t, 1, 1)))
        k.tube([H @ V(r * 0.86, 0, r * 0.15), H @ V(r * 0.86, 0, h)], 0.05 * h, key, 6)
    if kind == 2:
        k.beam(M @ V(r * 0.7, 0, h * 0.96), M @ V(r * 0.98 + 0.72 * h, 0, h * 1.06), 0.2 * h, 0.12 * h, M.to_3x3() @ V(0, -1, 0), key, 0.0)
    else:
        a = r * 0.86
        rows = [(a, h * 1.02, 0.2), (a + 0.16 * h, h * 0.8, 0.17), (a + 0.33 * h, h * 0.6, 0.12), (a + 0.3 * h, h * 0.36, 0.02)]
        k.loft([[M @ V(x, y * 0.045 * h, z + u * w * h) for y, u in ((-1, 0.5), (1, 0.5), (1, -0.5), (-1, -0.5))] for x, z, w in rows], key)


def metronome(s, M, h):
    """Ticking, always a little faster than you."""
    k = s.k
    w = 0.36 * h
    k.lathe([(w * 1.3, 0), (w * 1.3, 0.08 * h)], 4, "chime_silver", M=M @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    k.lathe([(w * 1.12, 0.08 * h), (w * 0.5, 0.86 * h)], 4, "chime_night", M=M @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    k.lathe([(w * 0.62, 0.86 * h), (w * 0.62, 0.91 * h), (0, 1.0 * h)], 4, "chime_silver", M=M @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    y = lambda z: -(w * 1.12 + (w * 0.5 - w * 1.12) * (z - 0.08 * h) / (0.78 * h)) * 0.707
    k.loft([[M @ V(q * x, y(z * h) - d, z * h) for x, d in ((-1, 0.012 * h), (1, 0.012 * h), (1, -0.02 * h), (-1, -0.02 * h))] for z, q in ((0.2, 0.15 * h), (0.78, 0.085 * h))], "chime_skin")
    a, b = M @ V(0, y(0.2 * h) - 0.035 * h, 0.22 * h), M @ V(0.17 * h, y(0.8 * h) - 0.05 * h - 0.05 * h, 0.82 * h)
    k.tube([a, b], 0.018 * h, "chime_silver", 5)
    c = a.lerp(b, 0.6)
    s.part("Glow").box((0.15 * h, 0.07 * h, 0.12 * h), (0, 0, 0), "r_glow", 0, M=Matrix.Translation(c) @ Matrix.Rotation(0.27, 4, "Y"))


def lyre(s, M, h):
    """In M's XZ plane on M's origin."""
    k = s.k
    k.lathe([(0.2 * h, 0), (0.2 * h, 0.07 * h), (0.1 * h, 0.13 * h)], 10, "chime_gold", M=M)
    ball(k, (0, 0, 0.22 * h), 0.17 * h, "chime_rose", 12, 7, 0.8, M @ Matrix.Diagonal((1.5, 0.7, 1, 1)))
    for e in (-1, 1):
        pts, rads = smooth([(e * 0.08 * h, 0, 0.2 * h), (e * 0.32 * h, 0, 0.34 * h), (e * 0.33 * h, 0, 0.58 * h), (e * 0.23 * h, 0, 0.78 * h), (e * 0.3 * h, 0, 0.94 * h), (e * 0.42 * h, 0, 0.93 * h)],
                           [0.06 * h, 0.062 * h, 0.055 * h, 0.045 * h, 0.04 * h, 0.03 * h], 3)
        k.tube([M @ p for p in pts], rads, "chime_gold", 7)
        ball(k, (e * 0.42 * h, 0, 0.9 * h), 0.055 * h, "chime_gold", 8, 5, 1, M)
    k.tube([M @ V(-0.3 * h, 0, 0.78 * h), M @ V(0.3 * h, 0, 0.78 * h)], 0.035 * h, "chime_gold", 7)
    for x in (-0.12, 0, 0.12):
        s.part("Glow").tube([M @ V(x * h, 0, 0.26 * h), M @ V(x * h, 0, 0.78 * h)], 0.016 * h, "r_glow", 5)


def plinth(k, at, w, d, h, key="chime_night", trim="chime_silver"):
    x, y, z = at
    k.box((w + 0.3, d + 0.3, 0.24), (x, y, z + 0.12), trim, 0.05)
    k.box((w, d, h - 0.4), (x, y, z + h / 2), key, 0.08)
    k.box((w + 0.24, d + 0.24, 0.24), (x, y, z + h - 0.12), trim, 0.05)


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
BARS = ("chime_deep", "chime_ice", "chime_white", "chime_rose", "chime_white", "chime_ice", "chime_deep")


def hurdle(s):                                              # a xylophone on its side
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        k.box((0.5, 1.3, 0.24), (e * 2.2, 0, 0.12), "chime_silver", 0.05)
        k.lathe([(0.22, 0.2), (0.16, 0.5), (0.16, 1.6), (0.26, 1.7), (0.26, 1.82)], 10, "chime_night", at=(e * 2.2, 0, 0))
        ball(k, (e * 2.2, 0, 1.95), 0.22, "chime_silver", 10, 6)
    for z in (0.78, 1.42):
        k.tube([(-2.2, 0.06, z), (2.2, 0.06, z)], 0.09, "chime_silver", 7)
    for i, key in enumerate(BARS):
        h = 1.24 - 0.07 * i
        k.box((0.46, 0.2, h), (-1.62 + i * 0.54, -0.1, 1.1), key, 0.06)
    g.tube([(-2.05, 0.06, 0.34), (2.05, 0.06, 0.34)], 0.06, "r_glow", 6)


def bale(s):                                                # the great bell, on its way to the tower
    k = s.k
    plinth(k, (0, 0, 0), 4.0, 1.9, 0.75)
    for e in (-1, 1):
        k.lathe([(0.34, 0.7), (0.22, 1.0), (0.2, 3.7), (0.34, 3.85), (0.34, 4.1), (0.12, 4.25), (0, 4.55)], 10, "chime_silver", at=(e * 1.85, 0, 0))
    k.tube([(-1.85, 0, 3.75), (-0.9, 0, 4.12), (0, 0, 4.22), (0.9, 0, 4.12), (1.85, 0, 3.75)], [0.17, 0.2, 0.22, 0.2, 0.17], "chime_night", 8)
    bell(s, Matrix.Translation((0, 0, 4.12)), 1.56, "chime_gold", sides=20)


def mud(s):                                                 # spilt ink, and what was written with it
    puddle(s, "chime_ink", "chime_silver", seed=9, wob=0.06)
    k, g = s.k, s.part("Glow")
    M = Matrix.Translation((0, 0, 0.13)) @ Matrix.Rotation(0.45, 4, "Z")
    for i in range(5):                                      # the stave
        v = (i - 2) * 0.42
        L = (1.35, 1.7, 1.8, 1.7, 1.35)[i]
        k.tube([M @ V(x * L, v + 0.16 * math.sin(x * 2.6), 0.0) for x in (-1, -0.6, -0.2, 0.2, 0.6, 1)], 0.05, "chime_white", 4)
    F = M @ Matrix.Rotation(-math.pi / 2, 4, "X")
    note(g, F @ Matrix.Translation((-0.85, -0.05, 0.3)) @ Matrix.Diagonal((1, 0.5, 1, 1)), 1.15, "r_glow")
    note(k, F @ Matrix.Translation((0.25, -0.05, -0.7)) @ Matrix.Diagonal((1, 0.6, 1, 1)), 1.05, "chime_rose", 2)


def boost(s):
    k = s.k
    note(k, Matrix.Translation((-0.24, 0, 0.62)), 2.1, "chime_gold", 1, 1.1)
    torus(s.part("Glow"), Matrix.Translation((-0.2, 0, 0.62)) @ Matrix.Rotation(0.3, 4, "Y"), 0.62, 0.065, "r_glow", 20, 5)


def roller(s):                                              # the bass drum has left
    k = s.k
    C = Matrix.Translation((0, 0, 1.9)) @ X90
    k.lathe([(1.72, -1.15), (1.76, 0), (1.72, 1.15)], 24, "chime_night", M=C, caps=False)
    n = 7
    for i in range(n):                                      # its ropes, up and down
        a, b, c = TAU * i / n, TAU * (i + 0.5) / n, TAU * (i + 1) / n
        for p, q, y in ((a, b, 1), (b, c, -1)):
            pts = [V(math.cos(p + (q - p) * f) * 1.79, y * (-0.98 + 1.96 * f), 1.9 + math.sin(p + (q - p) * f) * 1.79) for f in (0, 0.5, 1)]
            k.tube(pts, 0.07, "chime_rose", 5)
    for e in (-1, 1):
        k.lathe([(1.7, e * 0.94), (1.9, e * 0.94), (1.9, e * 1.26), (1.7, e * 1.26)], 24, "chime_silver", M=C, closed=True)
        k.lathe([(1.72, e * 1.12), (0, e * 1.17)], 24, "chime_skin", M=C, caps=False)
        torus(s.part("Glow"), C @ Matrix.Translation((0, 0, e * 1.16)), 1.36, 0.06, "r_glow", 22, 4)
        note(k, Matrix.Translation((-0.32 * -e, e * 1.2, 1.32)) @ Matrix.Rotation(0 if e < 0 else math.pi, 4, "Z"), 1.25, "chime_velvet", 1, 0.5)


def rail(s):                                                # five lines, and the tune of the race
    k, g = s.k, s.part("Glow")
    k.lathe([(0.48, 0), (0.48, 0.2), (0.24, 0.42), (0.17, 0.7)], 10, "chime_night", at=(-4.0, 0, 0))
    fork(k, Matrix.Translation((-4.0, 0, 0.55)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 2.8, 0.135, gap=0.13)
    for i in range(5):
        z = 0.72 + i * 0.36
        pts = [(x, 0, z + 0.13 * math.sin(math.pi * x / 4)) for x in (-4, -3, -2, -1, 0, 1, 2, 3, 4)]
        (g if i == 4 else k).tube(pts, 0.055, "r_glow" if i == 4 else "chime_silver", 5)
    note(k, Matrix.Translation((-2.55, -0.12, 1.0)), 1.25, "chime_velvet")
    note(k, Matrix.Translation((-0.35, -0.12, 1.2)), 1.05, "chime_ice", 2)
    note(k, Matrix.Translation((2.35, -0.12, 1.55)), 1.2, "chime_velvet")


KEYS = ("chime_ice", "chime_rose", "chime_white", "chime_deep")


def arch(s):
    k, g = s.k, s.part("Glow")
    for e in (-1, 1):
        plinth(k, (e * 11.7, 0, 0), 4.6, 3.0, 2.2)
        g.box((3.4, 0.12, 0.3), (e * 11.7, -1.53, 1.1), "r_glow", 0)
        for i, (x, y, h, r) in enumerate(((10.1, -0.2, 9.4, 0.62), (11.6, 0.3, 13.0, 0.82), (13.1, -0.2, 9.4, 0.62), (10.85, -1.0, 5.0, 0.4), (12.35, -1.0, 5.0, 0.4))):
            pipe(s, (e * x, y, 2.1), h, r, ("chime_ice", "chime_white", "chime_ice", "chime_rose", "chime_rose")[i], sides=10 if r > 0.5 else 8)
        k.box((4.3, 2.0, 0.42), (e * 11.6, 0, 8.3), "chime_silver", 0.08)
        for i, (x, h) in enumerate(((8.2, 3.3), (6.7, 2.8), (5.2, 2.35), (3.8, 1.95))):    # a rank along the beam
            pipe(s, (e * x, 0, 13.45), h, 0.5, KEYS[(i + 1) % 4], sides=8, mouth=False)
        bell(s, Matrix.Translation((e * 7.7, -0.1, 12.6)), 0.95, "chime_gold", sides=10)
        k.tube([(e * 5.0, -0.5, 12.2), (e * 5.0, -0.3, 13.0)], 0.13, "chime_silver", 6)
    rows = lambda z: [(x, 0, z + 0.35 * (1 - (x / 10.6) ** 2)) for x in (-10.6, -8, -5.3, -2.7, 0, 2.7, 5.3, 8, 10.6)]
    k.loft([[V(x, y, z + u) for y, u in ((-0.6, -0.36), (0.6, -0.36), (0.6, 0.36), (-0.6, 0.36))] for x, _, z in rows(13.0)], "chime_night", bevel=0.0)
    for y in (-0.62, 0.62):
        k.tube([(x, y, z + 0.36) for x, _, z in rows(13.0)], 0.14, "chime_silver", 5)
    g.tube([(x, -0.62, z - 0.02) for x, _, z in rows(13.0)], 0.09, "r_glow", 5)
    lyre(s, Matrix.Translation((0, -0.1, 13.65)), 4.3)
    sign(s, 11.0, key="chime_night", frame="chime_silver", y=-0.8)


def decora(s):                                              # the organ itself
    k, g = s.k, s.part("Glow")
    plinth(k, (0, 0.5, 0), 7.2, 3.2, 0.6, "chime_silver", "chime_night")
    plinth(k, (0, 0.6, 0.55), 6.4, 2.4, 2.4)
    for i, (x, h) in enumerate(((0, 7.7), (1.05, 6.7), (2.0, 5.5), (2.85, 4.2))):
        for e in ((-1, 1) if x else (1,)):
            pipe(s, (e * x, 0.5 - 0.12 * i, 2.85), h, (0.6, 0.48, 0.44, 0.4)[i], ("chime_white", "chime_ice", "chime_rose", "chime_deep")[i], sides=(12, 10, 10, 9)[i])
    k.tube([(-3.5, 0.0, 5.0), (-1.9, -0.3, 5.5), (0, -0.45, 5.8), (1.9, -0.3, 5.5), (3.5, 0.0, 5.0)], [0.16, 0.19, 0.21, 0.19, 0.16], "chime_silver", 8)
    for e in (-1, 1):
        ball(k, (e * 3.55, 0.0, 5.0), 0.3, "chime_silver", 9, 6)
    k.box((3.4, 1.2, 0.34), (0, -1.05, 1.85), "chime_silver", 0.06)                         # the keys: broad enough for wings
    for i in range(7):
        k.box((0.42, 0.8, 0.14), (-1.38 + i * 0.46, -1.2, 2.08), "chime_skin" if i % 2 == 0 else "chime_velvet", 0.02)
    for e in (-1, 1):
        k.box((0.3, 1.0, 1.75), (e * 1.5, -1.0, 0.95), "chime_night", 0.05)
    k.lathe([(0.75, 0), (0.75, 0.14), (0.2, 0.26), (0.2, 0.85), (0.7, 0.95), (0.62, 1.12), (0, 1.15)], 12, "chime_velvet", at=(0, -2.5, 0))
    note(g, Matrix.Translation((-0.35, -0.68, 1.15)) @ Matrix.Diagonal((1, 0.6, 1, 1)), 0.0001 + 0.8, "r_glow")


def decorb(s):
    k, g = s.k, s.part("Glow")
    k.lathe([(1.0, 0), (1.0, 0.24), (0.55, 0.42), (0.3, 0.75)], 14, "chime_night", at=(-0.35, 0.3, 0))
    fork(k, Matrix.Translation((-0.35, 0.3, 0.6)), 4.2, 0.2, gap=0.14)
    for r in (0.95, 1.4):                                   # it is humming
        for e in (-1, 1):
            g.tube([(-0.35 + e * math.cos(a) * r, 0.3, 4.1 + math.sin(a) * r) for a in (-0.55, -0.28, 0, 0.28, 0.55)], [0.03, 0.06, 0.07, 0.06, 0.03], "r_glow", 5)
    metronome(s, Matrix.Translation((1.05, -0.75, 0)) @ Matrix.Rotation(-0.25, 4, "Z"), 2.1)
    for x, y, h, r, key in ((-1.4, -0.4, 1.5, 0.28, "chime_rose"), (-1.0, -0.95, 1.0, 0.24, "chime_ice")):
        pipe(s, (x, y, 0), h, r, key, sides=9, mouth=False)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((172, 190, 230), (224, 236, 255), 0.5), b=sol((150, 172, 222), (204, 222, 250), 0.5), c=sol((222, 170, 200), (250, 214, 232), 0.5), beam=sol((34, 42, 94), (72, 84, 148), 0.6),
                 trim=sol((168, 178, 204), (242, 246, 255), 0.6), stone=("stone", dict(c0=(74, 86, 148), c1=(122, 136, 194), mortar=(178, 190, 224), scale=0.55)), block=sol((112, 126, 184), (170, 184, 228), 0.6),
                 rock=sol((120, 172, 230), (208, 234, 255), 0.5))
LINE_ROPE, SWING = "chime_silver", ("chain", "chime_silver")


def top(s):
    metronome(s, Matrix.Identity(4), 2.45)


def hanging(s, x, z, i):
    if i % 2:
        F = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 4, 4, "Z")
        note(s.k, F @ Matrix.Translation((-0.16, 0, -0.82)), 0.8, "chime_velvet", 1, 1.3)
    else:
        bell(s, Matrix.Translation((x, 0, z)), 0.42, "chime_gold", sides=8)


def emblem(s, M):
    lyre(s, M @ Matrix.Translation((0, -0.14, -1.08)), 2.2)
