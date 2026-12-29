"""Tier 29: Ragnar Ruffbeak and THE VIKING VAULT, a mead hall in the ice. Timber, red shields and gold, runes lit from inside."""
import math

import numpy as np

import bird_common as bc
from bird_common import Part, SIDES, chain_w, const_w, mix, rgb, smoothstep
from race_chickens import GOLD, RaceChicken, dress
from race_courses import TAU, V, along, flame, ring, sign, smooth, sol, spike, torus
from race_courses2 import X90, Y90, ball, letter_bars
from mathutils import Matrix, Vector
from race_w2.kraken import along_w, curl, fade, fine, finger, frame, hull, near, place, sash, slab, tendril, tube, wing_mask

wood = lambda c0, c1, gap, w=0.7, mode="v": ("planks", dict(c0=c0, c1=c1, w=w, mode=mode, gap=gap))

PAINTS = {
	"viking_wood": wood((132, 84, 54), (180, 122, 80), (80, 48, 34)), "viking_woodh": wood((132, 84, 54), (180, 122, 80), (80, 48, 34), 0.7, "h"),
	"viking_dark": sol((84, 52, 40), (124, 80, 56), 1.1), "viking_carved": sol((150, 92, 52), (206, 144, 88), 0.9), "viking_red": sol((158, 34, 36), (212, 62, 52), 0.7),
	"viking_cream": sol((232, 218, 188), (255, 247, 226), 0.6), "viking_iron": sol((92, 104, 122), (156, 170, 188), 0.7), "viking_steel": sol((140, 154, 172), (208, 220, 232), 0.6),
	"viking_horn": sol((222, 200, 160), (255, 244, 216), 0.6), "viking_tip": sol((92, 70, 62), (140, 108, 88), 0.7), "viking_snow": sol((218, 232, 246), (255, 255, 255), 0.5),
	"viking_ice": fade((0, (72, 142, 200)), (2.0, (118, 188, 228)), (5.0, (190, 230, 248))), "viking_floe": sol((112, 178, 218), (180, 222, 242), 0.6),
	"viking_stone": sol((74, 82, 104), (118, 128, 150), 0.8), "viking_mead": sol((222, 134, 26), (250, 186, 66), 0.6), "viking_foam": sol((248, 236, 204), (255, 252, 238), 0.7),
	"viking_hall": wood((150, 52, 44), (190, 78, 60), (92, 30, 30), 0.8), "viking_blue": sol((36, 78, 128), (70, 124, 176), 0.7),
}

THEME = dict(
	rooster="Ragnar Ruffbeak", chicken="Ragnar", size=2.2, boost="MEAD HORN!",
	hits=dict(bale="HELM SPLITTER!", hurdle="SHIELD WALL!", mud="SLOSH!", roller="VALHALL-OUCH!"),
	sign="VIKING VAULT", signColor=(255, 236, 190),
	track=("Slate", ((92, 104, 126), (84, 96, 118))), infield=("Snow", (196, 214, 232)), glow=(255, 168, 60), tint=(150, 60, 50))
BRIGHT = True
FACE = (0.98, 0.12, -0.02)


class Bird(RaceChicken):
	"""Ragnar Ruffbeak: has raided every henhouse on the coast, and was asked to leave most of them."""
	VARIANTS = ["Ragnar"]
	SYMMETRIC = False
	TARGET_TRIS = 6300
	TRIS = (2000, 8000)
	LO = (-0.75, -1.3, -0.03)
	HI = (0.75, 0.85, 2.45)
	IRIS = rgb(96, 190, 240)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(184, 82, 44), light=rgb(228, 128, 70), deep=rgb(126, 48, 34), neck=rgb(222, 122, 58), edge=rgb(120, 44, 34),
		tail=rgb(60, 40, 48), leg=rgb(236, 164, 74), beak=rgb(250, 164, 48), comb=rgb(206, 52, 46))
	SHIELD = frame((0, -0.2, 1.42), (1, 0, 0), (0, 0.74, 0.67))		# its face looks up and back
	R = 0.36

	def extras(self):
		w = const_w(Head=1)
		c = np.array((0, 0.385, 1.68))
		dome = lambda P: bc.smax(bc.smin(bc.sd_ellipsoid(P, tuple(c), (0.165, 0.19, 0.215)), bc.sd_roundcone(P, (0, 0.375, 1.86), (0, 0.365, 1.95), 0.05, 0.012), 0.05), c[2] - P[:, 2] + 0.2 * (P[:, 1] - 0.385), 0.01)

		def band(P):
			q = P - c
			return bc.smax(bc.sd_ellipsoid(P, tuple(c), (0.186, 0.212, 0.23)), np.abs(q[:, 2] - 0.2 * q[:, 1] - 0.026) - 0.032, 0.012)

		def ridge(P):		# a gold strap from brow to nape
			return bc.smax(bc.sd_ellipsoid(P, tuple(c), (0.186, 0.212, 0.236)), np.maximum(np.abs(P[:, 0]) - 0.03, c[2] + 0.02 - P[:, 2]), 0.012)
		out = [Part("dome", dome, 0.006, w, "steel", tau=0.008), Part("band", band, 0.0, w, "gold", tau=0.006), Part("ridge", ridge, 0.004, w, "gold", tau=0.006),
			Part("nose", slab(frame((0, 0.585, 1.7), (1, 0, 0), (0, 0.04, -1)), [(-0.04, -0.03), (0.04, -0.03), (0.034, 0.045), (0, 0.075), (-0.034, 0.045)], 0.018), 0.006, w, "steel", tau=0.006)]
		for e in (-1, 1):
			p, r = fine([(e * 0.13, 0.385, 1.76), (e * 0.29, 0.38, 1.76), (e * 0.44, 0.39, 1.87), (e * 0.485, 0.42, 2.06), (e * 0.4, 0.46, 2.26)], [0.082, 0.082, 0.07, 0.048, 0.014], 5)
			out.append(Part("horn", tendril(p, r), 0.0, w, "horn", tau=0.008))
			out.append(Part("cuff", lambda P, e=e: bc.smax(bc.sd_roundcone(P, (e * 0.15, 0.385, 1.76), (e * 0.24, 0.382, 1.755), 0.102, 0.098), np.abs(np.abs(P[:, 0]) - 0.196) - 0.026, 0.01), 0.0, w, "gold", tau=0.006))
			# half of the moustache, and a plait of four broad turns with a gold ring
			p, r = fine([(e * 0.012, 0.58, 1.478), (e * 0.08, 0.585, 1.44), (e * 0.15, 0.56, 1.435), (e * 0.205, 0.535, 1.475)], [0.034, 0.042, 0.032, 0.012], 4)
			out.append(Part("tache", tendril(p, r), 0.008, w, "hair", tau=0.008))
			top, d = np.array((e * 0.068, 0.54, 1.425)), np.array((e * 0.12, 0.03, -1.0))
			for i in range(4):
				q = 1 - 0.1 * i
				o = top + d * 0.088 * i
				out.append(Part("plait", (lambda o, q, a: lambda P: bc.sd_ellipsoid(P, tuple(o), (0.06 * q, 0.064 * q, 0.088 * q), bc.rot_y(a)))(o, q, 38 * (1 if i % 2 else -1)), 0.004, w, "hair%d" % (i % 2), tau=0.008))
			o = top + d * 0.36
			out.append(Part("tie", (lambda o: lambda P: bc.smax(np.hypot(P[:, 0] - o[0], P[:, 1] - o[1]) - 0.058, np.abs(P[:, 2] - o[2]) - 0.024, 0.01))(o), 0.0, w, "gold", tau=0.006))
			out.append(Part("tuft", bc_cone(o, o + d * 0.14, 0.046), 0.004, w, "hair0", tau=0.008))

		def fur(P):		# a thick collar in broad tufts
			q = P - np.array((0, 0.2, 1.13))
			q = np.stack([q[:, 0], q[:, 1], q[:, 2] + 0.5 * q[:, 1]], 1)
			a = np.arctan2(q[:, 0], q[:, 1])
			lobe = 0.5 + 0.5 * np.cos(a * 8)
			r = np.hypot(q[:, 0], q[:, 1] * 0.94)
			return np.hypot((r - 0.23) * 0.9, q[:, 2] + 0.02 * lobe) - 0.072 - 0.026 * lobe

		def cape(P):
			d = np.abs(self.torso_sdf(P) - 0.026) - 0.024
			a = 0.5 + 0.5 * np.cos(P[:, 1] * 17)
			return bc.smax(bc.smax(d, 1.08 + 0.05 * a - P[:, 2], 0.012), np.maximum(P[:, 1] - 0.2, -0.56 - P[:, 1]), 0.02)
		out.append(Part("cape", cape, 0.0, const_w(Spine=0.5, Hips=0.5), "cape", tau=0.01))
		out.append(Part("fur", fur, 0.0, const_w(Neck=0.35, Chest=0.65), "fur", tau=0.012))
		b = const_w(Spine=0.5, Hips=0.5)
		o, A = self.SHIELD

		def disc(P, r0, r1, z0, z1, dome=0.0):
			q = (P - o) @ A
			r = np.hypot(q[:, 0], q[:, 1])
			h = q[:, 2] - dome * (1 - np.minimum(r / self.R, 1.2) ** 2)
			return bc.smax(np.maximum(r - r1, r0 - r), np.maximum(z0 - h, h - z1), 0.01)
		box = (o - self.R - 0.05, o + self.R + 0.05)
		out += [Part("shield", near(lambda P: disc(P, -1, self.R - 0.01, -0.025, 0.025, 0.05), *box), 0.0, b, "shield", tau=0.006), Part("rim", near(lambda P: disc(P, self.R - 0.045, self.R + 0.012, -0.034, 0.036), *box), 0.0, b, "iron", tau=0.006),
			Part("boss", lambda P: bc.sd_ellipsoid((P - o) @ A, (0, 0, 0.05), (0.095, 0.095, 0.085)), 0.0, b, "gold", tau=0.006),
			Part("stay", cone_(tuple(o - A[:, 2] * 0.02), (0, -0.14, 1.2), 0.1, 0.1), 0.0, b, "cape", tau=0.006)]
		tail = const_w(Tail1=0.5, Tail2=0.5)
		self.plumes = []
		for i, (az, up, turn, L, hw) in enumerate(((0, 34, -95, 0.98, 0.095), (-24, 24, -80, 0.88, 0.085), (24, 24, -80, 0.88, 0.085), (-46, 26, -76, 0.74, 0.075), (46, 26, -76, 0.74, 0.075))):
			p, inn = curl((math.sin(math.radians(az)) * 0.16, -0.4, 1.1 - 0.0008 * az * az * 0.1), az, up, turn, L, 9, 1.2)
			t = np.linspace(0, 1, len(p))
			half = hw * (0.55 + 1.1 * t) * np.sqrt(np.clip(1.02 - t ** 5, 0, 1)) + 0.012
			s = np.tile(np.array((math.cos(math.radians(az)), math.sin(math.radians(az)), 0.25 * np.sign(-az))), (len(p), 1))
			out.append(Part("plume", sash(p, s, half, 0.024), 0.02, tail, "plume%d" % i, tau=0.01))
			self.plumes.append(p)
		h = const_w(Hips=0.7, Spine=0.3)		# an axe on his right hip
		x = 0.375
		out.append(Part("haft", cone_((x - 0.02, 0.2, 0.735), (x + 0.02, -0.52, 0.7), 0.027, 0.027), 0.0, h, "haft", tau=0.006))
		blade = [(-0.05, -0.045), (0.05, -0.045), (0.075, 0.09), (0.17, 0.18), (0.0, 0.235), (-0.17, 0.18), (-0.075, 0.09)]
		out.append(Part("axe", slab(frame((x + 0.012, -0.38, 0.705), (0, -1, 0), (0.1, 0, -1)), blade, 0.022), 0.0, h, "axe", tau=0.006))
		out.append(Part("belt", lambda P: bc.smax(np.abs(self.torso_sdf(P) - 0.014) - 0.02, np.abs(P[:, 2] - 0.755 - 0.05 * P[:, 1]) - 0.035, 0.01), 0.0, const_w(Spine=0.6, Hips=0.4), "belt", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		o, A = self.SHIELD
		q = (P - o) @ A
		four = smoothstep(-0.006, 0.006, q[:, 0]) * 2 - 1
		four = four * (smoothstep(-0.006, 0.006, q[:, 1]) * 2 - 1)
		face = mix(rgb(196, 40, 40), rgb(252, 240, 212), smoothstep(-0.3, 0.3, four))
		face = face * (0.82 + 0.18 * smoothstep(-0.2, 0.7, N[:, 2]))[:, None]
		col = np.where((region == "shield")[:, None], np.where((N @ A[:, 2] < -0.2)[:, None], rgb(120, 76, 50), face), col)
		for i, p in enumerate(self.plumes):
			m = region == "plume%d" % i
			if m.any():
				t = np.linalg.norm(P[m] - p[0], axis=1) / np.linalg.norm(p[-1] - p[0])
				col[m] = mix(mix(rgb(84, 34, 38), rgb(36, 46, 74), smoothstep(0.05, 0.4, t)), rgb(214, 58, 48), smoothstep(0.55, 0.95, t))
		horn = smoothstep(1.98, 2.2, z)
		col = np.where((region == "horn")[:, None], mix(mix(rgb(226, 204, 164), rgb(255, 246, 222), smoothstep(-0.4, 0.8, N[:, 2])), rgb(112, 82, 66), horn), col)
		body = np.isin(region, ["body", "drum"])
		col = mix(col, rgb(244, 170, 98), body * 0.8 * smoothstep(0.3, 0.9, N[:, 1]) * smoothstep(1.1, 0.8, z))
		up = smoothstep(0.8, 1.1, z)
		wing = mix(mix(rgb(150, 62, 38), rgb(206, 104, 56), up), mix(rgb(34, 42, 68), rgb(60, 74, 112), up), smoothstep(-0.12, -0.24, y + 0.25 * (z - 0.95)))
		on = np.where(region == "wing", 1.0, np.isin(region, ["body", "neck"]) * wing_mask(P))		# the body under it too, or it smudges the wing
		col = mix(col, wing, on)
		edge = smoothstep(0.55, 0.52, z)
		col = np.where((region == "axe")[:, None], mix(rgb(112, 124, 144), rgb(232, 240, 248), edge), col)
		cape = mix(rgb(56, 66, 92), rgb(110, 124, 152), smoothstep(-0.2, 0.9, N[:, 2]))
		col = np.where((region == "cape")[:, None], mix(cape, rgb(238, 228, 208), smoothstep(1.18, 1.12, z - 0.05 * (0.5 + 0.5 * np.cos(y * 17)))), col)
		return dress(col, region, N, {"steel": (rgb(108, 120, 140), rgb(214, 224, 236)), "iron": (rgb(96, 108, 128), rgb(196, 206, 220)), "gold": GOLD, "haft": (rgb(112, 70, 46), rgb(170, 114, 74)), "belt": (rgb(74, 44, 36), rgb(128, 80, 56)),
			"hair": (rgb(236, 190, 108), rgb(255, 236, 176)), "hair0": (rgb(226, 176, 92), rgb(255, 226, 156)), "hair1": (rgb(248, 210, 134), rgb(255, 244, 196)), "fur": (rgb(196, 178, 156), rgb(255, 248, 232))})


def cone_(a, b, r0, r1):
	return lambda P: bc.sd_roundcone(P, a, b, r0, r1)


def bc_cone(a, b, r):
	return cone_(tuple(a), tuple(b), r, 0.012)


# ---------------------------------------------------------------------------------------------------------------------
def shield(k, M, r, n=16, colours=("viking_red", "viking_cream"), rim="viking_iron"):
	"""A round shield in quarters, its face along M's +Z."""
	at = lambda q, z: [M @ V(math.cos(TAU * j / n) * q * r, math.sin(TAU * j / n) * q * r, z * r) for j in range(n)]
	hull(k, [at(0.93, 0.0), at(0.93, 0.1), at(0.2, 0.2)], lambda i, j: colours[(j * 4 // n) % 2] if i else "viking_dark")
	k.lathe([(0.9 * r, -0.03 * r), (1.03 * r, -0.03 * r), (1.03 * r, 0.16 * r), (0.9 * r, 0.16 * r)], n, rim, M=M, closed=True)
	k.lathe([(0.27 * r, 0.14 * r), (0.21 * r, 0.32 * r), (0, 0.4 * r)], 10, "r_gold", M=M)


def dragon(k, M, q, g=None, wood_="viking_carved"):
	"""The head of a carved dragon, looking along M's +X, the neck coming in at the origin from behind and below."""
	def jaw(rows, key):
		hull(k, [[M @ V(x * q, y * w * q, (z0 + (z1 - z0) * h) * q) for y, h in ((-0.7, 0), (-1, 0.3), (-1, 0.7), (-0.5, 1), (0.5, 1), (1, 0.7), (1, 0.3), (0.7, 0))] for x, w, z0, z1 in rows], key)
	jaw([(-0.5, 0.3, -0.42, 0.2), (-0.1, 0.38, -0.2, 0.44), (0.3, 0.32, -0.02, 0.46), (0.72, 0.24, 0.02, 0.24), (1.1, 0.22, 0.04, 0.3), (1.3, 0.12, 0.08, 0.2)], wood_)
	jaw([(-0.2, 0.3, -0.42, -0.1), (0.3, 0.24, -0.42, -0.2), (0.75, 0.18, -0.38, -0.22), (1.02, 0.1, -0.3, -0.2)], "viking_red")
	for e in (-1, 1):
		(g or k).lathe([(0.12 * q, 0), (0.09 * q, 0.08 * q), (0, 0.1 * q)], 8, "r_glow" if g else "r_gold", M=M @ Matrix.Translation((0.22 * q, e * 0.3 * q, 0.24 * q)) @ Matrix.Rotation(-e * math.pi / 2, 4, "X"))
		k.tube([M @ V(*[c * q for c in p]) for p in ((0.0, e * 0.24, 0.34), (-0.42, e * 0.36, 0.62), (-0.86, e * 0.34, 0.6), (-1.1, e * 0.3, 0.84))], [0.12 * q, 0.13 * q, 0.09 * q, 0.02 * q], "r_gold", 6)


def neck(k, pts, r0, r1, wood_="viking_carved", rim="r_gold", per=2):
	"""A carved board that curves: deep fore and aft, thin from side to side, gold along its back."""
	p, r = smooth(pts, [r0 + (r1 - r0) * i / (len(pts) - 1) for i in range(len(pts))], per)
	tube(k, p, r, lambda i, j: rim if j in (3, 4) else wood_, 8, wide=0.55)


def axe(k, M, L, q):
	"""Its haft along M's +Z, L long from the origin, the blade towards +X."""
	k.tube([M @ V(0, 0, 0), M @ V(0, 0, L)], 0.13 * q, "viking_dark", 7)
	z = L - 0.75 * q
	k.prism([(-0.28 * q, z - 0.22 * q), (0.3 * q, z - 0.2 * q), (0.85 * q, z - 0.72 * q), (1.12 * q, z - 0.3 * q), (1.16 * q, z + 0.2 * q), (0.95 * q, z + 0.66 * q), (0.3 * q, z + 0.2 * q), (-0.28 * q, z + 0.22 * q)], -0.13 * q, 0.13 * q, "viking_steel", axis="Y", M=M)
	k.lathe([(0.2 * q, -0.32 * q), (0.2 * q, 0.32 * q)], 8, "r_gold", M=M @ Matrix.Translation((0, 0, z)))


def drift(k, at, rx, ry, h, n=12, seed=1, key="viking_snow"):
	"""Snow that has blown up against something."""
	x, y, z = at
	k.loft([[V(x + (p.x - x) * rx, y + (p.y - y) * ry, p.z) for p in ring(n, q, z + h * u, 0.07, seed, (x, y))] for q, u in ((1, 0), (0.93, 0.45), (0.7, 0.85), (0.3, 1.0))], key)


def horn(k, pts, r, per=3, sides=10):
	"""A great curved horn with a dark tip and a gold cuff."""
	p, _ = smooth(pts, [1] * len(pts), per)
	n = len(p) - 1
	tube(k, p, [r * (1 - (i / n) ** 1.6) + 0.02 for i in range(n + 1)], lambda i, j: "viking_tip" if i >= n * 0.72 else "viking_horn", sides)
	k.lathe([(r * 1.04, -r * 0.35), (r * 1.2, -r * 0.2), (r * 1.2, r * 0.2), (r * 1.04, r * 0.35)], sides, "r_gold", M=along(p[0].lerp(p[1], 0.6), p[1] - p[0]))


def rune(g, M, which, q):
	"""One large sign, about 1 q high, in M's XZ plane. Our own, cut in straight strokes."""
	S = (([((0, -0.5), (0, 0.5)), ((0, 0.5), (0.36, 0.2)), ((0, 0.12), (0.36, -0.18))]), ([((-0.32, 0), (0, 0.5)), ((0, 0.5), (0.32, 0)), ((0.32, 0), (0, -0.5)), ((0, -0.5), (-0.32, 0))]), ([((0, -0.5), (0, 0.5)), ((-0.36, 0.16), (0, 0.5)), ((0.36, 0.16), (0, 0.5))]))[which]
	letter_bars(g, M, [((a * q, b * q), (c * q, d * q)) for (a, b), (c, d) in S], 0.13 * q, 0.14, "r_glow")


# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):
	k, g = s.k, s.part("Glow")
	for e in (-1, 1):
		drift(k, (e * 2.0, 0, 0), 0.62, 0.55, 0.36, 9, 2 + e)
		neck(k, [V(e * 1.95, 0, 0), V(e * 1.85, 0, 0.9), V(e * 1.98, 0, 1.55)], 0.42, 0.32)
		dragon(k, Matrix.Translation((e * 2.02, 0, 1.68)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 0.44, g)
	k.box((3.7, 0.3, 0.34), (0, 0, 1.5), "viking_woodh", 0.06)
	k.box((3.7, 0.36, 0.1), (0, 0, 1.72), "viking_snow", 0.04)
	shield(k, Matrix.Translation((0, -0.2, 0.96)) @ X90, 0.8)


def bale(s):
	"""A giant's helmet. Nobody has asked where he is."""
	k, g = s.k, s.part("Glow")
	drift(k, (0, 0, 0), 2.1, 1.8, 0.6, 14, 3)
	at = Matrix.Translation((0, 0, 0.35))
	k.lathe([(1.5, 0), (1.55, 0.7), (1.5, 1.4), (1.3, 2.05), (0.86, 2.6), (0.34, 2.9), (0.2, 3.1), (0, 3.4)], 20, "viking_steel", M=at)
	k.lathe([(1.54, 1.3), (1.68, 1.34), (1.68, 1.72), (1.5, 1.76)], 20, "r_gold", M=at, closed=True)
	k.lathe([(1.5, -0.05), (1.66, 0), (1.66, 0.24), (1.52, 0.28)], 20, "r_gold", M=at, closed=True)
	arc = [(math.cos(a) * 1.62, math.sin(a) * 1.24) for a in [math.pi * i / 10 for i in range(11)]]		# the strap over the top
	k.loft([[at @ V(x, y * 0.98, 1.6 + z) for x in (-0.17, 0.17)] + [at @ V(x, y * 0.86, 1.5 + z * 0.9) for x in (0.17, -0.17)] for y, z in arc], "r_gold")
	k.loft([[at @ V(x * w, y, z) for x, y in ((-1, -1.6), (-0.7, -1.82), (0.7, -1.82), (1, -1.6))] for w, z in ((0.32, 1.6), (0.26, 0.9), (0.16, 0.42))], "r_gold")		# the nose guard
	for e in (-1, 1):
		M = at @ Matrix.Rotation(e * 0.5, 4, "Z") @ Matrix.Translation((0, -1.5, 0.86)) @ X90
		k.lathe([(0.4, 0), (0.4, 0.08), (0.3, 0.1)], 14, "viking_tip", M=M @ Matrix.Diagonal((1, 0.72, 1, 1)))
		g.lathe([(0.17, 0.08), (0.15, 0.16), (0, 0.18)], 12, "r_glow", M=M)
		horn(k, [at @ V(*p) for p in ((e * 1.4, 0, 1.9), (e * 1.78, 0, 1.98), (e * 1.98, -0.05, 2.7), (e * 1.92, -0.1, 3.5), (e * 1.62, -0.2, 4.15))], 0.44)


def mud(s):
	"""Somebody dropped a tankard, and it was full."""
	k, g = s.k, s.part("Glow")
	k.loft([ring(24, r, z, 0.06, 4, sy=1.27) for r, z in ((2.3, 0.0), (2.2, 0.22), (2.02, 0.24), (1.88, 0.1))], "viking_foam", caps=False)
	k.loft([ring(24, 1.98, z, 0.06, 4, sy=1.27) for z in (0.0, 0.12)], "viking_mead")
	for x, y, r, i in ((-0.95, 1.2, 0.72, 1), (1.0, -1.35, 0.66, 2), (0.85, 1.55, 0.44, 5)):		# foam
		k.loft([ring(12, r * q, z, 0.1, i, (x, y)) for q, z in ((1, 0.1), (0.94, 0.24), (0.6, 0.3))], "viking_foam")
	pts = [V(math.cos(a) * r, math.sin(a) * r * 1.2 - 0.1, 0.13) for a, r in [(i * 0.42 + 0.6, 0.35 + 0.085 * i) for i in range(12)]]
	g.tube(pts, [0.03] + [0.07] * 10 + [0.03], "r_glow", 4)
	M = Matrix.Translation((-0.75, -0.75, 0.18)) @ Matrix.Rotation(0.7, 4, "Z") @ Y90
	k.lathe([(0.32, -0.6), (0.38, -0.2), (0.36, 0.55), (0.28, 0.55), (0, 0.2)], 12, "viking_wood", M=M)
	for z in (-0.42, 0.36):
		k.lathe([(0.37, -0.07), (0.41, -0.07), (0.41, 0.07), (0.37, 0.07)], 12, "r_gold", M=M @ Matrix.Translation((0, 0, z)), closed=True)
	k.tube([M @ V(*p) for p in ((0, 0.34, 0.3), (0, 0.72, 0.24), (0, 0.72, -0.3), (0, 0.34, -0.36))], 0.075, "viking_dark", 6)


def boost(s):
	k, g = s.k, s.part("Glow")
	p, _ = smooth([V(0.62, 0, 0.72), V(0.42, 0, 0.3), V(0.04, 0, 0.22), V(-0.3, 0, 0.6), V(-0.36, 0, 1.2), V(-0.2, 0, 1.75), V(-0.06, 0, 2.15)], [1] * 7, 3)
	n = len(p) - 1
	tube(k, p, [0.04 + 0.5 * (i / n) ** 1.05 for i in range(n + 1)], lambda i, j: "viking_tip" if i < 4 else "viking_horn", 12)
	for i, q in ((4, 1.25), (11, 1.16), (n, 1.12)):
		r = 0.04 + 0.5 * (i / n) ** 1.05
		k.lathe([(r * 0.9, -0.09), (r * q, -0.07), (r * q, 0.07), (r * 0.9, 0.09)], 12, "r_gold", M=along(p[i], p[min(i + 1, n)] - p[max(i - 1, 0)]), closed=True)
	T = along(p[n], p[n] - p[n - 1])
	for x, y, z, r in ((0, 0, 0.1, 0.4), (-0.24, -0.1, 0.16, 0.26), (0.24, 0.06, 0.18, 0.27)):		# a good head on it
		ball(k, T @ V(x, y, z), r, "viking_foam", 10, 6)
	torus(g, Matrix.Translation((-0.05, 0, 1.25)) @ Matrix.Rotation(-0.35, 4, "Y"), 0.86, 0.075, "r_glow", 22, 5)


def roller(s):
	"""Two shields with a barrel between them, which seemed like a good idea at the time."""
	k, g = s.k, s.part("Glow")
	C = Matrix.Translation((0, 0, 1.9)) @ X90
	k.lathe([(1.4, -1.12), (1.62, -0.6), (1.7, 0), (1.62, 0.6), (1.4, 1.12)], 20, "viking_carved", M=C)
	for z in (-0.5, 0.5):
		k.lathe([(1.6, -0.13), (1.74, -0.13), (1.74, 0.13), (1.6, 0.13)], 20, "viking_iron", M=C @ Matrix.Translation((0, 0, z)), closed=True)
	for e in (-1, 1):
		F = C @ (Matrix.Identity(4) if e > 0 else Matrix.Rotation(math.pi, 4, "X")) @ Matrix.Translation((0, 0, 1.05))
		shield(k, F, 1.84, 24, rim="r_gold")
		torus(g, F @ Matrix.Translation((0, 0, 0.3)), 1.08, 0.075, "r_glow", 20, 4)


def rail(s):
	k, g = s.k, s.part("Glow")
	k.box((0.62, 0.62, 2.3), (-4, 0, 1.15), "viking_wood", 0.07)
	k.box((0.74, 0.74, 0.24), (-4, 0, 2.2), "r_gold", 0.05)
	drift(k, (-4, 0, 0), 0.66, 0.66, 0.34, 8, 2)
	neck(k, [V(-4, 0, 2.2), V(-4.06, 0, 2.66), V(-3.95, 0, 3.0)], 0.3, 0.26, per=1)
	dragon(k, Matrix.Translation((-3.95, 0, 3.08)), 0.42, g)
	for z in (0.86, 1.8):
		k.box((7.5, 0.26, 0.34), (0, 0, z), "viking_woodh", 0.05)
	k.box((7.4, 0.34, 0.12), (0, 0, 2.01), "viking_snow", 0.05)
	for e in (-1, 1):
		shield(k, Matrix.Translation((0, e * 0.15, 1.32)) @ (X90 if e < 0 else X90.inverted()), 0.98, 12)


def arch(s):
	k, g = s.k, s.part("Glow")
	for e in (-1, 1):
		drift(k, (e * 11.4, 0, 0), 2.6, 2.4, 1.0, 12, 4 + e)
		k.box((1.5, 1.6, 12.6), (e * 10.7, 0, 6.6), "viking_wood", 0.12)
		for z in (2.4, 9.9):
			k.box((1.76, 1.86, 0.5), (e * 10.7, 0, z), "r_gold", 0.08)
		shield(k, Matrix.Translation((e * 10.7, -0.82, 6.2)) @ X90, 1.45)
		for x, y, h, r, lean in ((12.6, 0.4, 6.4, 0.85, 0.12), (12.3, -1.2, 3.8, 0.62, 0.2), (9.7, 1.2, 3.4, 0.5, -0.05), (13.5, -0.4, 2.6, 0.5, 0.3)):
			spike(k, (e * x, y, 0), (e * lean, -0.03, 1), h, r, "viking_ice", 6)
		# the gable: two beams that cross and look at each other
		a, b = V(e * 13.3, 0, 12.4), V(-e * 1.5, 0, 16.45)
		y = 0.3 * e
		k.beam(a + V(0, y, 0), b + V(0, y, 0), 0.56, 1.0, (0, 0, 1), "viking_carved", 0.08)
		k.beam(a + V(-e * 0.3, y, 0.66), V(e * 1.5, y, 16.2), 0.7, 0.3, (0, 0, 1), "viking_snow", 0.1)
		neck(k, [b + V(e * 0.8, y, -0.3), b + V(-e * 0.35, y, 0.25), b + V(-e * 0.75, y, 0.75)], 0.52, 0.42)
		dragon(k, Matrix.Translation(b + V(-e * 0.85, y, 0.72)) @ Matrix.Rotation(0 if e < 0 else math.pi, 4, "Z"), 0.86, g)
		neck(k, [a + V(-e * 0.6, y, 0.1), a + V(e * 0.5, y, 0.05), a + V(e * 1.1, y, 0.75), a + V(e * 0.95, y, 1.5)], 0.52, 0.42)
		dragon(k, Matrix.Translation(a + V(e * 1.05, y, 1.75)) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "Z"), 0.95, g)
		# a fire basket on the front of each post
		x = e * 8.0
		k.tube([(x, -0.5, 12.6), (x, -0.9, 11.6)], 0.09, "viking_iron", 5)
		k.lathe([(0.28, 0), (0.6, 0.5), (0.66, 0.72), (0.5, 0.66), (0, 0.5)], 8, "viking_iron", at=(x, -0.9, 10.5))
		flame(g, (x, -0.9, 10.95), 1.15, 0.42, "r_glow", e)
		k.tube([(x + 0.5, -0.9, 11.1), (x, -0.9, 11.8), (x - 0.5, -0.9, 11.1)], 0.06, "viking_iron", 4)
	k.box((24.0, 1.1, 0.9), (0, 0, 12.85), "viking_woodh", 0.1)
	k.prism([(-10.6, 13.0), (10.6, 13.0), (0, 16.0)], 0.14, 0.3, "viking_hall", axis="Y")
	for a in (-1, 1):
		axe(k, Matrix.Translation((a * -1.7, -0.36 + 0.08 * a, 13.2)) @ Matrix.Rotation(a * 0.95, 4, "Y") @ Matrix.Diagonal((1 if a > 0 else -1, 1, 1, 1)), 4.4, 1.05)
	shield(k, Matrix.Translation((0, -0.42, 14.62)) @ X90, 1.35, rim="r_gold")
	sign(s, 11.0, key="viking_hall", frame="r_gold", y=-0.8)


def decora(s):
	"""A longship the ice caught, sail and all."""
	k, g = s.k, s.part("Glow")
	drift(k, (0, 0, 0), 3.9, 2.9, 0.9, 16, 5, "viking_floe")
	R = Matrix.Translation((0.2, 0, 0.35)) @ Matrix.Rotation(0.12, 4, "Z") @ Matrix.Rotation(-0.07, 4, "Y") @ Matrix.Scale(0.93, 4)
	rows = [R.to_4x4() @ V(0, 0, 0)] and []
	H = ((-3.4, 0.1, 3.6, 2.5), (-2.9, 0.62, 3.0, 1.4), (-1.8, 1.25, 2.5, 0.4), (0, 1.5, 2.3, 0.1), (1.8, 1.25, 2.5, 0.4), (2.9, 0.62, 3.0, 1.4), (3.4, 0.1, 3.6, 2.5))
	for x, w, top_, keel in H:
		rows.append([R @ V(x, w * u, keel + (top_ - keel) * v) for u, v in ((-1.0, 1), (-1.05, 0.62), (-0.68, 0.2), (0, 0), (0.68, 0.2), (1.05, 0.62), (1.0, 1))])
	hull(k, rows, lambda i, j: "viking_red" if j in (0, 5) else "viking_woodh")
	for e in (-1, 1):
		k.tube([R @ V(x, e * w, z + 0.05) for x, w, z, _ in H], 0.13, "r_gold", 5)
	neck(k, [R @ V(*p) for p in ((-2.9, 0, 1.7), (-3.45, 0, 3.0), (-3.2, 0, 4.4), (-2.9, 0, 5.6), (-3.1, 0, 6.5))], 0.55, 0.42)
	dragon(k, R @ Matrix.Translation((-3.2, 0, 6.75)) @ Matrix.Rotation(math.pi, 4, "Z"), 0.72, g)
	neck(k, [R @ V(*p) for p in ((2.9, 0, 1.7), (3.4, 0, 3.0), (3.3, 0, 4.3), (2.7, 0, 4.9), (2.3, 0, 4.4))], 0.5, 0.2)
	for x in (-1.75, 0.0, 1.75):
		shield(k, R @ Matrix.Translation((x, -1.62 + abs(x) * 0.14, 2.2)) @ Matrix.Rotation(-x * 0.13, 4, "Z") @ X90, 0.78, 12)
	k.tube([R @ V(0.1, 0, 0.8), R @ V(0.1, 0, 10.0)], [0.26, 0.16], "viking_dark", 8)
	ball(k, R @ V(0.1, 0, 10.05), 0.27, "r_gold", 9, 6)
	k.tube([R @ V(-2.75, -0.25, 9.2), R @ V(2.95, -0.25, 9.2)], 0.15, "viking_dark", 7)
	n = 5		# a sail in broad stripes, full of wind that is long gone
	for i in range(n):
		grid = []
		for t in (0, 0.3, 0.65, 1.0):
			row = []
			for u in (i / n, (i + 1) / n):
				b = math.sin(math.pi * (0.12 + 0.8 * t)) * (0.35 + 0.65 * math.sin(math.pi * u))
				row.append(R @ V(0.1 + (u - 0.5) * (5.2 - 0.5 * t), -0.4 - 1.05 * b, 9.15 - 4.7 * t + 0.35 * t * math.sin(math.pi * u)))
			grid.append(row + [p + V(0, 0.12, 0) for p in reversed(row)])
		k.loft(grid, "viking_red" if i % 2 == 0 else "viking_cream")
	k.prism([(0, 0), (1.5, 0.12), (1.05, 0.4), (1.5, 0.72), (0, 0.8)], -0.04, 0.04, "viking_red", axis="Y", M=R @ Matrix.Translation((0.1, 0, 9.35)))		# her pennant
	for x in (-2.6, 2.8):
		k.tube([R @ V(0.1, 0, 9.9), R @ V(x, 0, 2.9)], 0.05, "rope", 4)
	for e in (-1, 1):		# lanterns fore and aft
		k.tube([R @ V(e * 2.5, 0, 2.0), R @ V(e * 2.5, 0, 3.7)], 0.09, "viking_dark", 5)
		ball(g, R @ V(e * 2.5, 0, 3.85), 0.24, "r_glow", 9, 6)
	for x, y, h, r, a in ((-2.3, -1.9, 2.0, 0.55, -0.25), (2.4, -1.8, 2.7, 0.6, 0.2), (3.0, 1.2, 4.6, 0.8, 0.12), (1.7, 1.9, 6.0, 0.9, 0.05), (-2.6, 1.6, 4.0, 0.75, -0.12), (0.7, -2.2, 1.3, 0.45, 0.1)):
		spike(k, (x, y, 0.2), (a, -0.12, 1), h, r, "viking_ice", 6)


def decorb(s):
	"""A rune stone. It says something about chickens."""
	k, g = s.k, s.part("Glow")
	drift(k, (0, 0.1, 0), 1.8, 1.5, 0.55, 12, 7)
	M = Matrix.Translation((0, 0, 0.1)) @ Matrix.Rotation(0.05, 4, "Y") @ Matrix.Rotation(0.06, 4, "X")
	rows = []
	for z, w, d in ((0, 1.2, 0.55), (1.2, 1.16, 0.5), (2.8, 1.05, 0.44), (3.9, 0.82, 0.38), (4.45, 0.4, 0.26)):
		rows.append([M @ V(x * w + 0.12 * z / 4.4, y * d, z + x * 0.12 * z / 4.4) for x, y in ((-0.8, -1), (0.8, -1), (1, -0.6), (1, 0.6), (0.8, 1), (-0.8, 1), (-1, 0.6), (-1, -0.6))])
	k.loft(rows, "viking_stone", bevel=0.0)
	for i, z in enumerate((3.35, 2.2, 1.08)):
		rune(g, M @ Matrix.Translation((0.05, -0.55 + z * 0.032, z)), i, 0.98)
	k.loft([[M @ V(0.12 + x * w, y * w * 0.6, z) for x, y in [(math.cos(TAU * j / 9), math.sin(TAU * j / 9)) for j in range(9)]] for w, z in ((0.5, 4.32), (0.58, 4.44), (0.36, 4.66), (0.08, 4.74))], "viking_snow")
	axe(k, Matrix.Translation((1.75, -0.5, 0.1)) @ Matrix.Rotation(-0.3, 4, "Y") @ Matrix.Rotation(-0.12, 4, "X"), 2.9, 0.75)
	for x, y, h, r, a in ((-1.35, -0.3, 1.9, 0.42, -0.22), (-1.0, -0.9, 1.0, 0.32, -0.15), (1.2, 0.7, 1.7, 0.4, 0.2)):
		spike(k, (x, y, 0), (a, -0.1, 1), h, r, "viking_ice", 6)


# ---------------------------------------------------------------------------------------------------------------------
_w = lambda c0, c1: ("planks", dict(c0=c0, c1=c1, w=900.0, mode="v", gap=c0, grain=1.1))
MATERIALS = dict(a=_w((150, 100, 66), (196, 142, 98)), b=_w((164, 112, 76), (208, 154, 108)), c=_w((134, 88, 58), (180, 128, 88)), beam=_w((88, 56, 42), (128, 86, 60)),
	trim=sol((166, 38, 38), (214, 68, 56), 0.7), stone=("stone", dict(c0=(104, 162, 204), c1=(176, 218, 240), mortar=(226, 242, 252), scale=0.55)), block=sol((82, 92, 114), (128, 138, 160), 0.8), rock=sol((206, 224, 242), (252, 254, 255), 0.5))
LINE_ROPE, SWING = "rope", ("chain", "viking_iron")


def top(s):
	"""A dragon off the front of somebody's ship."""
	k = s.k
	k.box((1.3, 1.3, 0.3), (0, 0, 0.15), "r_gold", 0.06)
	neck(k, [V(0.25, 0, 0.2), V(0.42, 0, 0.75), V(0.1, 0, 1.3), V(-0.12, 0, 1.75)], 0.42, 0.32)
	dragon(k, Matrix.Translation((-0.12, 0, 1.9)) @ Matrix.Rotation(math.pi, 4, "Z"), 0.56, s.part("Glow"))


def hanging(s, x, z, i):
	k, g = s.k, s.part("Glow")
	face = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 4 * (-1) ** i, 4, "Z")
	if i % 2:
		k.lathe([(0.1, 0), (0.34, -0.26), (0.3, -0.3)], 8, "viking_iron", at=(x, 0, z))
		g.lathe([(0.24, -0.28), (0.28, -0.52), (0.2, -0.76)], 8, "r_glow", at=(x, 0, z))
		k.lathe([(0.3, -0.74), (0.3, -0.84), (0, -0.94)], 8, "viking_iron", at=(x, 0, z))
	else:
		for a in (0, math.pi):
			shield(k, face @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.02, -0.52)) @ X90, 0.44, 12, rim="r_gold")


def emblem(s, M):
	k = s.k
	for a in (-1, 1):
		axe(k, M @ Matrix.Translation((-a * 0.72, -0.06 - 0.05 * a, -0.98)) @ Matrix.Rotation(a * 0.62, 4, "Y") @ Matrix.Diagonal((1 if a > 0 else -1, 1, 1, 1)), 2.35, 0.56)
	shield(k, M @ Matrix.Translation((0, -0.2, -0.05)) @ X90, 0.74, rim="r_gold")
