"""Farmerville Caihong generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/caihong.py --preview     # options in zone6_common.py and dino_common.py

Caihong juji, bigger than life: 5.5 studs long, 2.6 to the crown, hips at 1.74. After Hu et al. 2018 (Nature Communications 9:217):
a long low skull whose snout is three fifths of it, a slender horn on the lacrimal, in front of and above each eye, that goes
out sideways and curves up at its tip, arms about 0.6 of the legs, a tail of some 2.6 thighbones (2.9 from the hip joint), and
the second toe held off the ground with an enlarged claw. No feathers (DINOSAUR_SKIN.md): their shimmer is painted on
the scales instead, in broad bands that turn with the form, over head, neck, breast and the root of the tail.

Clips (24 fps): Idle 72 (a bird's snapping looks), Walk 22, Run 13, Graze 96 (picks at something on the ground), Startle 33,
Flee 11, Struggle 24, Exhausted 72, Squint 48. Ground speed: Walk 2.30, Run 7.22, Flee 11.52 studs a second.
"""

import numba

from compsognathus import Compsognathus
from dino_common import (MOUTH, PIECE, SIDES, TAU, Z, bands, fbm, flat_cone, main, math, mix, noise3, np, rgb, smoothstep, smooth_path, spline, tube, two_legs, unit)

HEAD_AT, TILT = (2.1, 2.45), 8


def at(x, a, b):
	"""Head coordinates to studs."""
	t = math.radians(TILT)
	return (x, HEAD_AT[0] + a * math.cos(t) + b * math.sin(t), HEAD_AT[1] - a * math.sin(t) + b * math.cos(t))


@numba.njit(parallel=True, fastmath=True)
def winding(P, T):
	"""How often the closed skin of triangles T (n, 3, 3) winds round each point: 0 outside, 1 inside."""
	out = np.zeros(len(P))
	for i in numba.prange(len(P)):
		w = 0.0
		for t in T:
			a, b, c = t[0] - P[i], t[1] - P[i], t[2] - P[i]
			la, lb, lc = math.sqrt((a * a).sum()), math.sqrt((b * b).sum()), math.sqrt((c * c).sum())
			det = a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])
			w += math.atan2(det, la * lb * lc + (a * b).sum() * lc + (b * c).sum() * la + (c * a).sum() * lb)
		out[i] = w / TAU
	return out


class Caihong(Compsognathus):
	SPECIES = "Caihong"
	VARIANTS = ["RainbowBlack", "Violet", "Teal", "Rose"]
	SIZE = ((0.4, 1.05), (5.3, 5.7), (2.5, 2.75))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-2.46, 1.9, 0.022, 0.022, 0.022), (-1.98, 1.85, 0.048, 0.052, 0.052), (-1.52, 1.825, 0.074, 0.08, 0.084),
		(-1.06, 1.815, 0.108, 0.117, 0.136), (-0.59, 1.825, 0.155, 0.158, 0.215), (-0.13, 1.85, 0.2, 0.176, 0.282),
		(0.33, 1.85, 0.217, 0.176, 0.297), (0.77, 1.855, 0.2, 0.174, 0.282), (1.14, 1.92, 0.15, 0.152, 0.222),
		(1.44, 2.06, 0.13, 0.132, 0.165), (1.67, 2.22, 0.115, 0.114, 0.136), (1.89, 2.37, 0.106, 0.102, 0.122), (2.11, 2.44, 0.098, 0.088, 0.108), (2.28, 2.435, 0.077, 0.066, 0.088)]
	HIND = dict(x=0.18, top=(-0.11, 1.74), knee=(0.44, 1.135), ankle=(-0.31, 0.59), ball=(-0.03, 0.077), ground=0.11, toe=0.18, soft=(0.1, 0.06, 0.045, 0.028))
	ARM = dict(top=(0.165, 0.94, 1.72), joint=(0.215, 0.73, 1.375), foot=(0.2, 1.18, 1.21), tip=(0.18, 1.59, 1.04), soft=0.045)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 0.946
	LIP = [(0.375, -0.072), (0.495, -0.068), (0.66, -0.055), (0.815, -0.057), (1.045, -0.066)]
	JAW_AT = (0.077, -0.06)
	MOUTH_DEPTH, MOUTH_INSET = (0.033, 0.02), 0.1
	NOSTRILS = (0.044, 0.832, -0.007, 0.038, 0.0115, -7)
	VOXEL = 0.013
	LO, HI = (-0.72, -2.8, -0.06), (0.72, 3.2, 3.0)
	TOE, HEEL, SOLE = 0.36, -0.18, 0.5
	SNOUT_Y, SNOUT_MAX = 2.76, 0.11
	LID = dict(open=27, low=-35, close=18, low_close=21, angry=10)  # the lids lie over the top and the bottom of the ball: an almond
	IRIS, PUPIL = 64, 24
	EYE = dict(r=0.051, sink=0.62, origin=at(0.02, 0.285, 0.036), aim=(1, 0.16, 0.1), gaze=(0.95, 0.31, 0.01))
	HEAD_LOOK = (0, 0.16, -0.02, 1.05)
	NECK = dict(at=(0, 1.56, 2.14), axis=(0, 0.6, 0.8), reach=0.38)
	KNEE_MIN, ANKLE_MIN = 58, 64  # as far as a bird's fold: the long toes need the room in the swing
	GAIT = two_legs(1.76, walk=(22, 0.6, 0.72, 0.1), run=(13, 0.36, 0.8, 0.18), flee=(11, 0.3, 0.9, 0.2), track=0.03)
	FACE_DETAIL = 0.42
	FOLD_X = 0.044
	SCALE = 0.0152
	EMBOSS = 0.52
	TRIS, MAX_TRIS = 8800, 13000  # thin shins, toes and fingers need many before they look round
	CLAW = rgb(46, 43, 44)
	# sheen: the colours of the shimmer in the order in which they follow each other over the curve of the neck; tint: what is left of it on the body
	COATS = {
		"RainbowBlack": dict(hide=rgb(60, 60, 72), back=rgb(40, 41, 51), belly=rgb(98, 92, 98), bare=rgb(62, 59, 66), dark=rgb(13, 13, 19), lid=rgb(62, 64, 74), rim=rgb(40, 40, 48),
			sheen=[rgb(24, 116, 146), rgb(36, 140, 92), rgb(158, 128, 52), rgb(160, 66, 92), rgb(96, 62, 146)], tint=rgb(62, 58, 108), glow=0.8, crest=rgb(134, 122, 106), iris=rgb(60, 36, 19), claw=CLAW),
		"Violet": dict(hide=rgb(82, 52, 104), back=rgb(52, 34, 72), belly=rgb(140, 106, 142), bare=rgb(84, 62, 96), dark=rgb(26, 16, 36), lid=rgb(98, 68, 118), rim=rgb(66, 42, 86),
			sheen=[rgb(48, 92, 172), rgb(98, 66, 178), rgb(156, 64, 158), rgb(196, 96, 104), rgb(196, 146, 84)], tint=rgb(80, 68, 132), glow=0.76, crest=rgb(148, 110, 126), iris=rgb(68, 40, 21), claw=CLAW),
		"Teal": dict(hide=rgb(32, 94, 98), back=rgb(20, 58, 68), belly=rgb(118, 146, 128), bare=rgb(44, 82, 86), dark=rgb(8, 28, 34), lid=rgb(44, 100, 104), rim=rgb(24, 70, 76),
			sheen=[rgb(38, 86, 158), rgb(24, 142, 152), rgb(48, 156, 104), rgb(164, 156, 66), rgb(122, 92, 150)], tint=rgb(26, 118, 110), glow=0.76, crest=rgb(120, 132, 100), iris=rgb(64, 39, 20), claw=CLAW),
		"Rose": dict(hide=rgb(138, 70, 82), back=rgb(92, 38, 58), belly=rgb(206, 156, 142), bare=rgb(120, 66, 78), dark=rgb(46, 18, 30), lid=rgb(152, 82, 94), rim=rgb(112, 50, 68),
			sheen=[rgb(112, 74, 158), rgb(180, 62, 128), rgb(212, 92, 100), rgb(214, 156, 84), rgb(82, 146, 142)], tint=rgb(144, 68, 94), glow=0.74, crest=rgb(170, 122, 96), iris=rgb(65, 37, 20), claw=CLAW),
	}

	def shape(self):
		self.hind_leg((0.235, 0.132), 0.137, (0.1, 0.064), (0.064, 0.056), flat=0.62, k=0.18, lean=0.066)
		self.arm_parts((0.096, 0.063), (0.068, 0.046), k=0.1)
		self.toes("B", [(0, 0.36), (27, 0.3)], (0.05, 0.034), k=0.035, claw=(0.09, 0.0255))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.318, 0.595), (0.054, 0.062, 0.078)), 0.06, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.088, -0.19, 1.73), (sx * 0.072, -0.72, 1.78), 0.176, 0.1, 0.75), 0.165, self.axis_w, "torso")
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.12, 0.94, 1.76), (0.077, 0.187, 0.154), Z.rot_x(-25)), 0.11, self.axis_w, "torso")
			self.hand(s)
			self.sickle(s)
		self.head("skull", (0, 0.21, 0.013), (0.114, 0.236, 0.108), k=0.088)
		self.head_cone("snout", (0, 0.36, 0.009), (0, 0.898, -0.029), 0.096, 0.045, k=0.077, squash=(0.76, 1.0))
		self.head("brow", (0.07, 0.32, 0.084), (0.034, 0.13, 0.022), k=0.06, rot=-8, pair=True)
		self.head("socket", (0.109, 0.283, 0.089), (0.027, 0.088, 0.018), k=0.026, rot=-6, pair=True)
		self.head("cheek", (0.055, 0.175, -0.044), (0.053, 0.143, 0.068), k=0.06, pair=True)
		self.head_cone("jaw", (0, 0.11, -0.092), (0, 0.878, -0.082), 0.048, 0.023, k=0.035, region="jaw", squash=(1.5, 1.0))
		self.head_cone("crestfoot", (0.05, 0.405, 0.06), (0.09, 0.392, 0.092), 0.05, 0.034, k=0.045, pair=True, squash=(0.9, 1.0))

	CREST = [(0.066, 0.4, 0.074), (0.11, 0.39, 0.099), (0.158, 0.374, 0.119), (0.19, 0.35, 0.18)]  # (x, a, b), root to tip

	def crest(self, s):
		"""The horn on the lacrimal, in front of and above the eye: it goes out sideways and curves up at its slender tip. A
		mesh of its own keeps it round; its root wears the hide of the brow, which passes into bone further out."""
		t = np.sin(np.linspace(0, math.pi / 2, 13))  # rings close together over the tip
		line = np.array([self.hp(SIDES[s] * x, a, b) for x, a, b in self.CREST])
		pts = np.stack([[spline(3 * v, list(enumerate(line[:, k]))) for v in t] for k in range(3)], 1)
		rad = 0.042 * (1 - 0.78 * t ** 0.85) * np.sqrt(1 - t ** 8)

		def paint(P, N, C):
			region = np.full(len(P), "head", object)
			return self.hide(P, N, region, C, self.pattern(P, N, region, C)) * (0.94 + 0.09 * smoothstep(-0.2, 0.9, N[:, 2]))[:, None]
		self.spike("crest" + s, pts, rad, "Head", paint, 12, uv=2.0)

	def hand(self, s):
		"""The palm and three long fingers side by side in its plane, a short first one on top, the second the longest. All of
		it is skin, so the hand has no seams; only the claws are pieces."""
		sx, w = SIDES[s], self.arm_w(s)
		a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
		along = unit(b - a)
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		at = a + 0.36 * (b - a)
		self.add("palm" + s, lambda P: Z.sd_roundcone(P, a, at, 0.044, 0.05), 0.045, w, "arm")
		for i, (long, off, r) in enumerate(((0.17, 0.034, 0.026), (0.29, 0.0, 0.027), (0.235, -0.034, 0.024))):
			root = at - down * off + np.array([sx * 0.006 * (i - 1), 0, 0])
			spread = unit(along - down * off * 7)
			pts = [root + spread * long * t + down * 0.24 * long * t * t for t in (0, 0.4, 0.75, 1.0)]
			self.add(f"finger{s}{i}", tube(pts, (r * 1.1, r, r * 0.9, r * 0.8), 12), 0.016, w, "arm", 0.012)
			self.claw(f"clawF{s}{i}", pts[3], unit(pts[3] - pts[2]) + down * 0.2, 0.09, r * 0.84, f"LegF{s}_Hoof", droop=0.65, n=8)

	def sickle(self, s):
		"""The second toe, on the inside of the foot: held up off the ground, with its enlarged claw."""
		sx, x = SIDES[s], SIDES[s] * self.HIND["x"]
		pts = [(x - sx * 0.02, -0.03, 0.065), (x - sx * 0.056, 0.085, 0.11), (x - sx * 0.068, 0.17, 0.18)]
		self.add("toeup" + s, tube(pts, (0.044, 0.039, 0.033), 12), 0.03, self.leg_w("B" + s), "foot", 0.02)
		c = np.array(pts[-1])
		hook = smooth_path([c + (0, y, z) for y, z in ((-0.012, -0.002), (0.045, 0.018), (0.092, 0.002), (0.118, -0.04), (0.12, -0.086))], 8)
		self.spike("clawup" + s, hook, (0.022, 0.028, 0.028, 0.026, 0.022, 0.016, 0.009), f"LegB{s}_Hoof", self.horny(hook, "claw"), 9, flat=((1, 0, 0), 0.72))

	def horny(self, pts, colour):
		"""Paint of a smooth horn: darker at its root, paler towards the point."""
		p, q = np.asarray(pts[0], float), np.asarray(pts[-1], float)

		def paint(P, N, C):
			c = mix(np.tile(C[colour] * 0.75, (len(P), 1)), np.minimum(C[colour] * 1.3, 1), smoothstep(0.1, 0.95, Z.seg_t(P, p, q)))
			return c * (0.85 + 0.3 * smoothstep(-0.2, 0.9, N[:, 2]))[:, None]
		return paint

	def extras(self):
		"""Few, well separated teeth, the tongue and the crests."""
		up = lambda q: 0.024 * (1 - 0.3 * q)
		self.teeth(True, [0.3, 0.46, 0.61, 0.75, 0.87], up, 0.0066, inset=0.009, lean=0.25, n=5)
		self.teeth(False, [0.38, 0.54, 0.69, 0.82], 0.0155, 0.0055, inset=0.0165, lean=0.2, n=5)
		self.tongue(0.42, 0.77, 0.028)
		for s in SIDES:
			self.crest(s)

	def detail(self, P):
		"""Legs, feet and hands are thin as well: they keep more triangles than the trunk."""
		thin = np.maximum(smoothstep(1.5, 1.2, P[:, 2]), smoothstep(1.7, 1.55, P[:, 2]) * (P[:, 1] > 0.55))
		return np.minimum(super().detail(P), 1 - 0.6 * thin)

	def horn(self, P):
		"""1 at the tip of a crest, 0 where it is still skin."""
		a, b = self.head_ab(P)
		return smoothstep(0.108, 0.175, np.abs(P[:, 0])) * smoothstep(0.12, 0.07, np.abs(a - 0.376)) * smoothstep(0.05, 0.08, b)

	def smooth_skin(self, P, region):
		return 1 - 0.85 * self.horn(P)

	def make_eye(self, sx):
		"""The corners of the eye lie along the skull, the front one a little lower."""
		e = super().make_eye(sx)
		u = self.UP + 0.1 * self.FWD
		e["u"] = unit(u - (u @ e["f"]) * e["f"])
		e["s"] = np.cross(e["f"], e["u"])
		return e

	def act(self, A, T, clip, t, f):
		super().act(A, T, clip, t, f)
		if clip == "Flee":
			self.arms(A, out=self.FLEE_OUT)

	FLEE_OUT = 5  # degrees the arms are held off the breast at full speed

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
		col = mix(col, hue, np.clip(glow + 0.3 * cloud * limb * smoothstep(0.5, 1.3, P[:, 2]), 0, 0.92))
		self.glow = np.maximum(glow, 0.3 * cloud * (1 - k))
		horn = self.horn(P)
		self.glow = self.glow * (1 - horn)
		return mix(col * (1 + 0.22 * wob)[:, None], C["crest"], 0.85 * horn)

	def scales(self, P, region):
		"""One size all over: small on the body already, and no step where the neck becomes the head."""
		return np.full(len(P), self.SCALE)

	def hide(self, P, N, region, C, col):
		"""Each scale breaks the light a little differently from its neighbours, most where the shimmer is strongest."""
		col = super().hide(P, N, region, C, col)
		tone = self.once("scales", P, None)[2]  # worked out by the base just now
		flake = np.cos(TAU * tone[:, None] + np.array([0, 2.1, 4.2]))
		self.lit = np.clip(col * (1 + 0.2 * self.glow[:, None] * flake), 0, 1)
		return self.lit

	def paint(self, P, N, region, variant):
		"""The base draws the line of the mouth as wide as on a tall snout: on this slim one the scales run on right up to it."""
		col = super().paint(P, N, region, variant)
		a, b = self.head_ab(P)
		gap = np.abs(b - self.lip(a))
		near = smoothstep(0.005, 0.01, gap) * smoothstep(0.03, 0.02, gap) * (a > self.LIP[0][0] - 0.03) * np.isin(region, ["head", "jaw"]) * self.in_face(P)
		return mix(col, 0.9 * self.lit, near)

	def self_check(self, clips=None, every=1):
		"""As in Compsognathus, claws, hands, forearms and feet are tested by winding number, but this hand is skin all the way:
		points in the webs between the fingers, which lie against the next finger at rest already, are left out."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super(Compsognathus, self).self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		claw = np.array([k >= PIECE and names[k - PIECE].startswith("claw") for k in self.kind])
		claw[claw] = self.sdf(rest[claw]) > 0.0234  # not the roots, which sit in the skin of finger and toe
		elbow, wrist = (np.array(self.ARM[n]) for n in ("joint", "foot"))
		limb = (region == "arm") & (Z.seg_t(np.abs(rest * (1, 0, 0)) + rest * (0, 1, 1), elbow, wrist) > 0.35) | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 0.42) & (rest[:, 2] > 0.1)
		idx = np.nonzero(claw | limb)[0]

		def inside(V, idx):
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			nv = np.zeros_like(V)
			for k in range(3):
				np.add.at(nv, F[:, k], n)
			out = 0.006 * nv[idx] / np.maximum(np.linalg.norm(nv[idx], axis=1), 1e-9)[:, None]
			return np.abs(winding(V[idx] + out * limb[idx][:, None], V[F])) > 0.6
		web = inside(rest, idx)
		stuck = web & (rest[idx, 1] < self.ARM["foot"][1])  # only the hand has webs: anything else in the skin at rest is a fault
		self.web = rest[idx[web]]
		part = lambda i: names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else str(region[i])
		print(f"  {len(idx)} points of claws, hands, forearms and feet; {web.sum()} of them left out")
		idx = idx[~web]
		cut = [f"at rest: {stuck.sum()} points are inside the body, {web.sum()} in all"] if stuck.any() or web.sum() > 12 else []
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				for i in idx[inside(self.pose_verts(clip, f), idx)]:
					hits.setdefault(part(i), []).append((f, int(i)))
			cut += [f"{clip}: {len({i for _, i in h})} points of {n} are inside the body in frames {sorted({f for f, _ in h})}" for n, h in hits.items()]
		print("\n".join("  WRONG " + b for b in cut) if cut else "  they stay outside the skin", flush=True)
		return bad + cut


if __name__ == "__main__":
	main(Caihong)
