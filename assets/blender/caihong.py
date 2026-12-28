"""Farmerville Caihong generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/caihong.py --preview     # options in zone6_common.py and dino_common.py
"""

from compsognathus import Compsognathus
from dino_common import (SIDES, TAU, Dino, Z, bands, fbm, flat_cone, main, math, mix, noise3, np, rgb, smoothstep, smooth_path, spline, two_legs, unit)

HEAD_AT, TILT = (1.72, 2.4), 8


def at(x, a, b):
	"""Head coordinates to studs."""
	t = math.radians(TILT)
	return (x, HEAD_AT[0] + a * math.cos(t) + b * math.sin(t), HEAD_AT[1] - a * math.sin(t) + b * math.cos(t))


class Caihong(Compsognathus):
	SPECIES = "Caihong"
	VARIANTS = ["RainbowBlack", "Violet", "Teal", "Rose"]
	SIZE = ((0.4, 0.95), (5.3, 5.7), (2.5, 2.7))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-2.95, 1.76, 0.02, 0.02, 0.02), (-2.3, 1.7, 0.04, 0.042, 0.042), (-1.65, 1.665, 0.062, 0.068, 0.07),
		(-1.05, 1.65, 0.092, 0.1, 0.115), (-0.55, 1.66, 0.135, 0.14, 0.19), (-0.12, 1.68, 0.18, 0.16, 0.255),
		(0.28, 1.68, 0.197, 0.16, 0.27), (0.64, 1.69, 0.18, 0.158, 0.255), (0.95, 1.77, 0.13, 0.135, 0.195),
		(1.19, 1.93, 0.112, 0.116, 0.142), (1.36, 2.12, 0.098, 0.098, 0.116), (1.54, 2.3, 0.091, 0.09, 0.106), (1.73, 2.39, 0.088, 0.08, 0.098), (1.88, 2.385, 0.07, 0.06, 0.08)]
	HIND = dict(x=0.165, top=(-0.1, 1.58), knee=(0.36, 1.07), ankle=(-0.28, 0.54), ball=(-0.03, 0.07), ground=0.1, toe=0.16, soft=(0.09, 0.05, 0.035, 0.025))
	ARM = dict(top=(0.15, 0.78, 1.57), joint=(0.195, 0.6, 1.26), foot=(0.18, 0.99, 1.11), tip=(0.16, 1.36, 0.95), soft=0.035)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 0.86
	LIP = [(0.335, -0.066), (0.45, -0.062), (0.6, -0.05), (0.74, -0.052), (0.95, -0.06)]
	JAW_AT = (0.07, -0.055)
	MOUTH_DEPTH, MOUTH_INSET = (0.03, 0.018), 0.09
	NOSTRILS = (0.04, 0.755, -0.006, 0.036, 0.0105, -7)
	VOXEL = 0.0145
	LO, HI = (-0.65, -3.1, -0.06), (0.65, 2.68, 2.75)
	TOE, HEEL, SOLE = 0.32, -0.16, 0.45
	SNOUT_Y, SNOUT_MAX = 2.3, 0.1
	EYE = dict(r=0.056, sink=0.7, origin=at(0.018, 0.255, 0.035), aim=(1, 0.05, 0.1), gaze=(0.98, 0.17, 0.05))
	HEAD_LOOK = (0, 0.12, -0.02, 0.92)
	NECK = dict(at=(0, 1.27, 2.03), axis=(0, 0.6, 0.8), reach=0.36)
	GAIT = two_legs(1.6, walk=(22, 0.6, 0.72, 0.1), run=(13, 0.36, 0.8, 0.18), flee=(11, 0.3, 0.9, 0.2), track=0.03)
	FACE_DETAIL = 0.55
	FOLD_X = 0.04
	SCALE = 0.0155
	EMBOSS = 0.62
	TRIS = 5000
	CLAW = rgb(46, 43, 44)
	# sheen: the colours of the shimmer in the order in which they follow each other over the curve of the neck; tint: what is left of it on the body
	COATS = {
		"RainbowBlack": dict(hide=rgb(48, 48, 58), back=rgb(32, 33, 41), belly=rgb(86, 80, 86), bare=rgb(62, 59, 66), dark=rgb(13, 13, 19), lid=rgb(112, 104, 108), rim=rgb(40, 40, 48),
			sheen=[rgb(24, 116, 146), rgb(36, 140, 92), rgb(158, 128, 52), rgb(160, 66, 92), rgb(96, 62, 146)], tint=rgb(62, 58, 108), glow=0.8, crest=rgb(92, 74, 60), iris=rgb(198, 122, 42), claw=CLAW),
		"Violet": dict(hide=rgb(82, 52, 104), back=rgb(52, 34, 72), belly=rgb(140, 106, 142), bare=rgb(84, 62, 96), dark=rgb(26, 16, 36), lid=rgb(150, 116, 162), rim=rgb(66, 42, 86),
			sheen=[rgb(48, 92, 172), rgb(98, 66, 178), rgb(156, 64, 158), rgb(196, 96, 104), rgb(196, 146, 84)], tint=rgb(76, 66, 150), glow=0.76, crest=rgb(148, 110, 126), iris=rgb(214, 148, 52), claw=CLAW),
		"Teal": dict(hide=rgb(32, 94, 98), back=rgb(20, 58, 68), belly=rgb(118, 146, 128), bare=rgb(44, 82, 86), dark=rgb(8, 28, 34), lid=rgb(108, 156, 150), rim=rgb(24, 70, 76),
			sheen=[rgb(38, 86, 158), rgb(24, 142, 152), rgb(48, 156, 104), rgb(164, 156, 66), rgb(122, 92, 150)], tint=rgb(26, 118, 110), glow=0.76, crest=rgb(120, 132, 100), iris=rgb(214, 138, 46), claw=CLAW),
		"Rose": dict(hide=rgb(142, 62, 82), back=rgb(92, 38, 58), belly=rgb(206, 156, 142), bare=rgb(120, 66, 78), dark=rgb(46, 18, 30), lid=rgb(202, 134, 140), rim=rgb(112, 50, 68),
			sheen=[rgb(112, 74, 158), rgb(180, 62, 128), rgb(212, 92, 100), rgb(214, 156, 84), rgb(82, 146, 142)], tint=rgb(160, 60, 104), glow=0.74, crest=rgb(170, 122, 96), iris=rgb(204, 132, 44), claw=CLAW),
	}

	def shape(self):
		self.hind_leg((0.21, 0.118), 0.12, (0.086, 0.05), (0.054, 0.049), flat=0.62, k=0.16, lean=0.06)
		self.arm_parts((0.084, 0.052), (0.057, 0.038), k=0.09)
		self.toes("B", [(0, 0.34), (26, 0.28)], (0.042, 0.028), k=0.025, claw=(0.08, 0.02))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.285, 0.545), (0.044, 0.052, 0.058)), 0.04, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.08, -0.17, 1.57), (sx * 0.065, -0.68, 1.62), 0.16, 0.09, 0.75), 0.15, self.axis_w, "torso")
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.11, 0.78, 1.61), (0.07, 0.17, 0.14), Z.rot_x(-25)), 0.1, self.axis_w, "torso")
			a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
			self.add("palm" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, a + 0.38 * (b - a), 0.037, 0.042), 0.03, self.arm_w(s), "arm")
			self.fingers(s, a + 0.38 * (b - a), unit(b - a))
			self.sickle(s)
		self.head("skull", (0, 0.19, 0.012), (0.104, 0.215, 0.1), k=0.08)
		self.head_cone("snout", (0, 0.33, 0.008), (0, 0.812, -0.024), 0.088, 0.045, k=0.07, squash=(0.76, 1.0))
		self.head("brow", (0.062, 0.29, 0.078), (0.03, 0.12, 0.02), k=0.055, rot=-8, pair=True)
		self.head("cheek", (0.05, 0.16, -0.04), (0.048, 0.13, 0.062), k=0.055, pair=True)
		self.head_cone("jaw", (0, 0.1, -0.084), (0, 0.802, -0.076), 0.044, 0.021, k=0.024, region="jaw", squash=(1.15, 1.0))
		self.head_cone("crestfoot", (0.052, 0.375, 0.06), (0.074, 0.362, 0.098), 0.034, 0.02, k=0.045, pair=True)

	def fingers(self, s, at, along):
		"""Three long fingers side by side in the plane of the palm: a short first one on top, the second the longest."""
		sx = SIDES[s]
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		for i, (long, off, r) in enumerate(((0.15, 0.024, 0.0205), (0.285, 0.0, 0.0215), (0.23, -0.024, 0.0185))):
			root = at - along * 0.03 - down * off + np.array([sx * 0.005 * (i - 1), 0, 0])
			spread = unit(along - down * off * 5)
			pts = [root + spread * long * t + down * 0.24 * long * t * t for t in (0, 0.4, 0.75, 1.0, 1.1)]
			self.spike(f"finger{s}{i}", pts, (r * 0.6, r, r * 0.92, r * 0.85), f"LegF{s}_Hoof", self.bare, n=7)
			self.claw(f"clawF{s}{i}", pts[3], unit(pts[3] - pts[2]) + down * 0.2, 0.075, r * 0.85, f"LegF{s}_Hoof", droop=0.65, n=6)

	def sickle(self, s):
		"""The second toe, on the inside of the foot: held up off the ground, with its enlarged claw."""
		sx, x = SIDES[s], SIDES[s] * self.HIND["x"]
		pts = np.array([(x - sx * 0.02, -0.03, 0.055), (x - sx * 0.05, 0.075, 0.1), (x - sx * 0.06, 0.155, 0.165)])
		fine = smooth_path([(*p, r) for p, r in zip(pts, (0.036, 0.033, 0.029))], 10)
		self.add("toeup" + s, lambda P: Z.sd_polyline(P, fine[:, :3], fine[:, 3])[0], 0.02, self.leg_w("B" + s), "foot", 0.02)
		c = pts[-1]
		hook = [c + (0, y, z) for y, z in ((-0.012, 0.0), (0.04, 0.018), (0.082, 0.002), (0.106, -0.036), (0.108, -0.078))]
		self.spike("clawup" + s, hook, (0.02, 0.025, 0.021, 0.013), f"LegB{s}_Hoof", self.horny(hook, "claw"), 8, flat=((1, 0, 0), 0.7))

	def horny(self, pts, colour, root=None):
		"""Paint of a smooth horn: darker at its root (or in the colour `root`), paler towards the point."""
		p, q = np.asarray(pts[0], float), np.asarray(pts[-1], float)

		def paint(P, N, C):
			c = mix(np.tile(C[root] if root else C[colour] * 0.75, (len(P), 1)), np.minimum(C[colour] * 1.3, 1), smoothstep(0.1, 0.95, Z.seg_t(P, p, q)))
			return c * (0.85 + 0.3 * smoothstep(-0.2, 0.9, N[:, 2]))[:, None]
		return paint

	def extras(self):
		"""Teeth, the tongue, and the crest on each lacrimal: out sideways, then curved up."""
		up = lambda q: 0.022 * (1 - 0.3 * q)
		self.teeth(True, [0.3, 0.46, 0.61, 0.75, 0.87], up, 0.006, inset=0.008, lean=0.25, n=4)
		self.teeth(False, [0.38, 0.54, 0.69, 0.82], 0.014, 0.005, inset=0.015, lean=0.2, n=4)
		self.tongue(0.38, 0.7, 0.026)
		for s, sx in SIDES.items():
			pts = [self.hp(sx * x, a, b) for x, a, b in ((0.055, 0.375, 0.074), (0.079, 0.368, 0.098), (0.096, 0.36, 0.118), (0.105, 0.348, 0.143), (0.103, 0.334, 0.166))]
			pts = smooth_path(pts, 7)
			self.spike("crest" + s, pts, [0.031 * (1 - 0.86 * (i / 6) ** 2.6) ** 0.75 for i in range(6)], "Head", self.horny(pts, "crest", "hide"), 9, flat=(np.array([1.0, 0, 0]), 0.55), uv=1.5)

	def detail(self, P):
		"""Legs and arms are thin as well: they keep more triangles than the trunk."""
		return np.minimum(super().detail(P), 1 - 0.3 * smoothstep(1.3, 1.0, P[:, 2]))

	# -- coat --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		fine = self.once("fine", P, lambda: fbm(P, 12, 3, 4) - 0.5)
		wob = self.once("wob", P, lambda: fbm(P, 2.4, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		n = len(P)
		face = np.isin(region, ["head", "jaw"]) & self.in_face(P)
		trunk = np.isin(region, ["torso", "head", "jaw"])
		limb = self.limbness(P, region)
		k = smoothstep(-0.05, 0.2, a) * (np.isin(region, ["head", "jaw"]) | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.01) / 0.1  # the shading runs on from the neck to the head without a seam
		inner = N[:, 0] * np.sign(P[:, 0])
		col = mix(np.tile(C["hide"], (n, 1)), C["back"], smoothstep(0.1, 0.9, hh + 0.6 * wob + 0.4 * fine) * (1 - limb))
		col = mix(col, C["belly"], 0.8 * smoothstep(-0.3, -0.95, hh + 0.5 * wob + 0.4 * fine) * (1 - limb) + 0.4 * smoothstep(0.3, -0.8, inner) * limb)
		# The shimmer: its colour turns with the height on the body and the way the skin faces, so the bands follow the form.
		L = s * self.trunk.L[-1]
		neck, chest, hips = (self.trunk.length(c) for c in (self.FORE_CUTS[2], self.FORE_CUTS[1], self.FORE_CUTS[0]))
		turn = 0.5 - 0.3 * hh - 0.14 * N[:, 2] + 0.75 * wob + 0.16 * fine + 0.16 * np.sin(2.6 * (L - neck))
		ramp = np.array(C["sheen"])
		x = np.clip(turn, 0, 1) * (len(ramp) - 1)
		i = np.minimum(x.astype(int), len(ramp) - 2)
		q = smoothstep(0, 1, x - i)[:, None]
		hue = ramp[i] * (1 - q) + ramp[i + 1] * q
		front = smoothstep(chest - 0.25, neck + 0.05, L + 0.35 * wob + 0.12 * h)
		light = 0.62 + 0.38 * smoothstep(-0.25, 0.25, wob + 0.35 * np.sin(5.2 * L + 2.4 * h))  # brighter and darker, as the light would catch it
		tail = smoothstep(hips + 0.1, hips - 0.35, L)
		ring = bands(L + 0.06 * wob + 0.05 * fine, 0.36, 0.5, 0.28) * tail * smoothstep(0.7, 1.6, L)
		glow = C["glow"] * (front * light + 0.62 * ring * trunk) * (1 - limb)
		# Quieter on the face: snout and the skin round the eye stay dark, so the eye reads.
		glow = glow * (1 - k * (0.35 + 0.45 * smoothstep(0.5, 0.75, a)))
		# On the body a breath of it is left, in large clouds over back, thighs and shoulders.
		cloud = smoothstep(-0.1, 0.22, self.once("veil", P, lambda: fbm(P, 1.7, 3, 9) - 0.5) + 0.12 * N[:, 2])
		col = mix(col, C["tint"], 0.42 * cloud * smoothstep(-0.6, 0.3, hh + limb) * (1 - 0.7 * k))
		col = mix(col, hue, np.clip(glow, 0, 0.92))
		self.glow = np.maximum(glow, 0.3 * cloud * (1 - k))
		return col * (1 + 0.22 * wob)[:, None]


	def scales(self, P, region):
		"""One size all over: small on the body already, and no step where the neck becomes the head."""
		return np.full(len(P), self.SCALE)

	def hide(self, P, N, region, C, col):
		"""Each scale breaks the light a little differently from its neighbours, most where the shimmer is strongest."""
		col = super().hide(P, N, region, C, col)
		tone = self.once("scales", P, None)[2]  # worked out by the base just now
		flake = np.cos(TAU * tone[:, None] + np.array([0, 2.1, 4.2]))
		return np.clip(col * (1 + 0.2 * self.glow[:, None] * flake), 0, 1)


if __name__ == "__main__":
	main(Caihong)
