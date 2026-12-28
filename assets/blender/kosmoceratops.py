"""Farmerville kosmoceratops generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/kosmoceratops.py --preview     # options in zone6_common.py and dino_common.py
"""

from protoceratops import *

TILT = 22
HEAD_AT = (3.2, 4.2)
# The frill, in head coordinates (a, b): where its sheet leaves the skull, and how far it rises against the skull's own axis.
FRILL_AT, FRILL_RISE = (0.5, 0.6), 34
# Its outline round a point MID behind the root: (degrees from straight back, radius). Twice as wide as long.
MID = 0.75
RIM = [(0, 1.08), (25, 1.2), (45, 1.55), (62, 1.84), (84, 1.86), (105, 1.57), (128, 1.22), (150, 1.0), (180, 0.9)]
INSET = 0.1  # how far the skin of the frill ends inside that outline: rim_strip() makes the edge itself
ARCH, SWEEP = 0.17, 0.05  # how it falls off to the sides, and curls up towards the back
# Horns folded forward from its back edge: (degrees, direction in which they fold, half width, half thickness, length).
FOLDED = [(19, 3, 0.2, 0.12, 0.96), (42, 5, 0.24, 0.13, 1.04), (59.5, 9, 0.19, 0.12, 0.88)]
CORNER = (85, 0.2, 0.14, 0.8)  # the one that points sideways: degrees, half width, half thickness, length

HIND_TOES = [(-36, 0.42), (-12, 0.52), (12, 0.52), (37, 0.42)]  # (degrees outwards, length)
FORE_TOES = [(-56, 0.3), (-28, 0.38), (0, 0.42), (28, 0.37), (56, 0.28)]


def at(x, a, b):
	"""Own head coordinates to studs."""
	(x, a, b), t = scaled([(x, a, b)])[0], math.radians(TILT)
	return (x, HEAD_AT[0] + a * math.cos(t) + b * math.sin(t), HEAD_AT[1] - a * math.sin(t) + b * math.cos(t))


class Kosmoceratops(Protoceratops):
	SPECIES = "Kosmoceratops"
	VARIANTS = ["Violet", "Rose", "Teal", "Sandy"]
	SPINE = [(-6.8, 1.75, 0.06, 0.1, 0.1), (-6.1, 2.1, 0.18, 0.34, 0.3), (-5.0, 2.75, 0.4, 0.62, 0.58), (-3.9, 3.3, 0.72, 0.9, 0.9),
		(-2.8, 3.6, 1.1, 1.15, 1.3), (-1.6, 3.66, 1.42, 1.25, 1.65), (-0.2, 3.52, 1.62, 1.28, 1.85), (1.0, 3.42, 1.55, 1.28, 1.72),
		(1.9, 3.5, 1.22, 1.24, 1.44), (2.6, 3.7, 1.02, 1.1, 1.22), (3.2, 3.94, 0.88, 0.88, 1.05)]
	HIND = dict(x=0.86, top=(-1.75, 3.5), knee=(-1.0, 2.2), ankle=(-1.72, 0.98), ball=(-1.42, 0.32), ground=-1.2, toe=0.26, soft=(0.38, 0.22, 0.17, 0.1))
	FRONT = dict(x=0.92, blade=(1.15, 3.7), top=(1.95, 2.55), joint=(1.45, 1.55), foot=(1.75, 0.32), ground=1.95, toe=0.2, soft=(0.38, 0.27, 0.16, 0.1))
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 3.0 * BIG
	LIP = scaled([(1.38, -0.5), (1.75, -0.41), (2.2, -0.38), (2.55, -0.48), (3.1, -0.76)])
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET = (0.55, -0.44), (0.14, 0.14), 0.4
	NOSTRILS = (0.27, 2.4, 0.16, 0.19, 0.095, 115)
	VOXEL = 0.05
	LO, HI = (-2.5, -7.1, -0.15), (2.5, 6.6, 7.3)
	SIZE = ((3.6, 5.4), (12.6, 13.4), (6.7, 7.3))
	SCALE = 0.045
	EMBOSS = 0.34
	symmetric = False  # thinning out both sides alike leaves slits along the middle
	TRIS, MAX_TRIS = 5000, 10500  # ten large horns, each a mesh of its own
	TOE, HEEL, SOLE = 0.5, -0.32, 0.8
	EYE = dict(r=0.158, sink=0.6, origin=at(0.02, 1.2, 0.38), aim=(1, 0.05, 0.1), gaze=(0.92, 0.38, 0.03))
	HEAD_LOOK = (0, -0.3, 0.2, 5.0)
	SNOUT_Y, SNOUT_MAX = 5.6, 0.25
	NECK = dict(at=(0, 2.3, 3.5), axis=(0, 1, 0.15), reach=1.5)
	GAIT = four_legs(3.5, walk=(30, 0.66, 0.5, 0.075), run=(17, 0.47, 0.6, 0.12), flee=(13, 0.41, 0.7, 0.15))
	M = dict(
		look=11, breath=0.6, tail=5,
		walk=dict(bob=0.018, roll=2.4, yaw=3.5, tail=5),
		run=dict(bob=0.03, neck=-5, head=-3, tail=5),
		flee=dict(bob=0.038, pitch=-2, neck=-7, head=-4, jaw=-6, tail=6),
		graze=dict(hips=-5, chest=-8, neck=-26, head=-14, crouch=0.04, bow=0.14, up=0.08),
		startle=dict(jump=0.13, crouch=0.07, pitch=4, neck=4, jaw=0.6),
		struggle=dict(back=0.06, crouch=0.07, pitch=3, thrash=7, step=0.09, tail=7, neck=3),
		exhausted=dict(crouch=0.08, pitch=-3, neck=-14, head=-6, bow=0.05),
	)
	FOLDS = [
		([(0.55, 4.3), (0.42, 3.6), (0.5, 2.9), (0.85, 2.2)], 0.07, 0.09, 1),  # behind the shoulder
		([(-0.45, 4.1), (-0.3, 3.4), (-0.4, 2.75), (-0.7, 2.15)], 0.06, 0.09, -1),  # in front of the thigh
		([(2.45, 3.9), (2.25, 3.4), (2.3, 2.8), (2.5, 2.4)], 0.06, 0.08, -1),  # neck
		([(2.2, 1.9), (1.7, 1.7), (1.1, 1.85)], 0.05, 0.065, -1),  # elbow
		([(-0.55, 1.95), (-1.1, 1.75), (-1.75, 1.85)], 0.045, 0.065, 1),  # knee
	]
	COATS = {
		"Violet": dict(shapes=True, hide=rgb(134, 116, 100), back=rgb(92, 78, 70), belly=rgb(190, 172, 148), mark=rgb(62, 50, 48), frill=rgb(150, 126, 128), bloom=rgb(106, 74, 130),
			dark=rgb(44, 36, 36), lid=rgb(158, 136, 124), iris=rgb(150, 98, 46), claw=rgb(66, 58, 52), beak=rgb(58, 51, 48), horn=rgb(188, 170, 142)),
		"Rose": dict(shapes=False, hide=rgb(134, 92, 66), back=rgb(90, 58, 42), belly=rgb(194, 156, 122), mark=rgb(58, 36, 28), frill=rgb(176, 124, 104), bloom=rgb(166, 58, 72),
			dark=rgb(46, 30, 26), lid=rgb(168, 122, 94), iris=rgb(160, 104, 44), claw=rgb(60, 48, 40), beak=rgb(52, 43, 38), horn=rgb(196, 172, 136)),
		"Teal": dict(shapes=True, hide=rgb(116, 116, 94), back=rgb(74, 78, 66), belly=rgb(178, 172, 142), mark=rgb(44, 48, 42), frill=rgb(136, 140, 114), bloom=rgb(34, 108, 110),
			dark=rgb(34, 38, 34), lid=rgb(140, 140, 114), iris=rgb(166, 118, 50), claw=rgb(56, 54, 48), beak=rgb(46, 46, 43), horn=rgb(180, 168, 138)),
		"Sandy": dict(shapes=False, hide=rgb(182, 148, 104), back=rgb(142, 108, 72), belly=rgb(218, 196, 156), mark=rgb(90, 64, 42), frill=rgb(208, 168, 108), bloom=rgb(150, 92, 42),
			dark=rgb(62, 46, 34), lid=rgb(168, 134, 96), iris=rgb(146, 92, 40), claw=rgb(74, 62, 50), beak=rgb(64, 54, 46), horn=rgb(206, 188, 154)),
	}

	# -- horns and frill, drawn like the head at its own size --
	def own_hp(self, x, a, b):
		return self.hp(x * BIG, a * BIG, b * BIG)

	def blade_sdf(self, P):
		"""The nose horn: a flat blade standing on the snout, long at its base, blunt and rounded at the top."""
		a, b = self.own_ab(P)
		fine = smooth_path([(1.74, 0.66, 0.24), (1.86, 0.75, 0.24), (1.98, 0.82, 0.22)], 10)
		base = smooth_path([(1.5, 0.56, 0.16), (1.85, 0.57, 0.24), (2.28, 0.42, 0.2)], 10)
		Q = np.stack([P[:, 0] * 0, a, b], 1)
		flat = np.minimum(*(sd_polyline(Q, np.insert(c[:, :2], 0, 0, 1), c[:, 2])[0] for c in (fine, base)))
		r, half = 0.075, 0.095
		e, h = flat + r, np.abs(P[:, 0]) / BIG - half + r
		return (np.hypot(np.maximum(e, 0), np.maximum(h, 0)) + np.minimum(np.maximum(e, h), 0) - r) * BIG

	def frill_uv(self, P):
		"""(u, x, n, share): along the frill from its root, across it, out of its sheet, and how near the rim (1: there)."""
		a, b = self.own_ab(P)
		c, s = math.cos(math.radians(FRILL_RISE)), math.sin(math.radians(FRILL_RISE))
		qa, qb = a - FRILL_AT[0], b - FRILL_AT[1]
		u, n, x = -qa * c + qb * s, qa * s + qb * c, P[:, 0] / BIG
		n = n + ARCH * x * x - SWEEP * np.clip(u, 0, 4) ** 2
		th = np.degrees(np.arctan2(np.abs(x), u - MID))
		return u, x, n, np.hypot(x, u - MID), monotone([t for t, _ in RIM], [r for _, r in RIM], th)

	def frill_at(self, u, x, n):
		"""The other way round: a point n over the sheet."""
		c, s = math.cos(math.radians(FRILL_RISE)), math.sin(math.radians(FRILL_RISE))
		q = n * math.hypot(1, 2 * ARCH * x) + SWEEP * max(u, 0) ** 2 - ARCH * x * x
		return self.own_hp(x, FRILL_AT[0] - u * c + q * s, FRILL_AT[1] + u * s + q * c)

	def frill_sdf(self, P):
		u, x, n, rho, R = self.frill_uv(P)
		half = 0.17 - 0.085 * smoothstep(0.3, 1.0, np.clip(rho / R, 0, 1))
		steep = 1 / np.sqrt(1 + (2 * ARCH * np.clip(x, -2, 2)) ** 2)
		r = 0.075
		e, h = rho - R + INSET + r, np.abs(n) * steep - half + r
		return (np.hypot(np.maximum(e, 0), np.maximum(h, 0)) + np.minimum(np.maximum(e, h), 0) - r) * BIG

	def shape(self):
		# Legs: a heavy haunch and calf behind, a massive foreleg a little bent.
		self.hind_leg((1.12, 0.62), 0.5, (0.47, 0.34), (0.36, 0.36), k=0.5, lean=0.1)
		self.front_leg((0.78, 0.68), (0.66, 0.5), (0.47, 0.37), k=0.48)
		for fb, spread, rad, pad in (("B", HIND_TOES, (0.2, 0.17), (0.4, 0.42, 0.3)), ("F", FORE_TOES, (0.17, 0.145), (0.39, 0.38, 0.28))):
			self.toes(fb, spread, rad, k=0.05, pad=pad)
			self.hooves(fb, spread, rad[1], 1.75 * rad[1])
		# Skull: broad behind, narrowing to a deep snout; the forehead swells up between the eyes.
		self.head("skull", (0, 0.72, 0.05), (0.72, 0.95, 0.72), k=0.4)
		self.head_cone("snout", (0, 1.2, 0.02), (0, 2.25, 0.0), 0.6, 0.44, k=0.3, squash=(0.82, 1.1))
		self.head("hump", (0, 1.42, 0.5), (0.3, 0.38, 0.27), k=0.2)
		self.head("brow", (0.42, 1.12, 0.6), (0.2, 0.34, 0.15), k=0.18, pair=True)
		self.add("nosehorn", self.blade_sdf, 0.14, const_w(Head=1), "beak", 0.03)
		# Cheek bones: out, down and back to the pointed cheek horn.
		for sx in (-1, 1):
			self.add("jugal", tube([self.own_hp(sx * x, a, b) for x, a, b in ((0.38, 1.25, -0.1), (0.66, 1.0, -0.44), (0.84, 0.86, -0.72), (0.96, 0.79, -0.88))], (0.4, 0.3, 0.14, 0.06)), 0.24, const_w(Head=1), "head")
		self.head_cone("jaw", (0, 0.65, -0.66), (0, 2.1, -0.62), 0.46, 0.26, k=0.16, region="jaw", squash=(0.95, 1.0))
		# The beak: narrow, deep, hooked down over the lower one.
		self.add("beak", self.beak_sdf([(2.15, 0.02, 0.4), (2.5, -0.08, 0.36), (2.78, -0.28, 0.27), (2.88, -0.5, 0.15)], 0.68), 0.16, self.head_w, "beak")
		self.add("beaklow", self.beak_sdf([(1.95, -0.66, 0.24), (2.35, -0.66, 0.21), (2.66, -0.6, 0.1)], 0.66), 0.1, self.head_w, "beak")
		self.add("frill", self.frill_sdf, 0.34, const_w(Head=1), "frill", 0.05)
		for sx in (-1, 1):  # the skin round the foot of a brow horn
			self.add("horncore", cone(self.own_hp(sx * 0.44, 1.06, 0.62), self.own_hp(sx * 0.82, 1.03, 0.86), 0.26, 0.09), 0.2, const_w(Head=1), "head", 0.04)

	# -- horns --
	def sheath(self, name, pts, wide, thick, side, n=10, rings=11, full=2.2):
		"""A smooth horn along a curve through pts, oval in section: `wide` along `side`, `thick` across it; blunt at the root,
		a rounded point at the tip. full: the higher, the longer it keeps its width."""
		C = smooth_path(pts, rings)
		T = np.gradient(C, axis=0)
		V, F = [], []
		for i in range(rings - 1):
			q = i / (rings - 1)
			k = (1 - q ** full) ** 0.8
			t = unit(T[i])
			w = unit(side - (side @ t) * t)
			h = np.cross(t, w)
			V += [C[i] + BIG * k * (wide * math.cos(TAU * j / n) * w + thick * math.sin(TAU * j / n) * h) for j in range(n)]
		V.append(C[-1])
		for i in range(rings - 2):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [((rings - 2) * n + j, (rings - 2) * n + (j + 1) % n, len(V) - 1) for j in range(n)] + [tuple(range(n - 1, -1, -1))]
		fine = smooth_path(pts, 40)

		def paint(P, N, C):
			t = np.argmin(((P[:, None] - fine[None]) ** 2).sum(-1), 1) / 39
			return self.horn_colour(C, t, P, N)
		self.piece(name, V, F, "Head", paint, 1.5, C[0])

	@staticmethod
	def horn_colour(C, t, P, N):
		"""Pale at the root, darker towards the tip, with broad soft clouds."""
		c = mix(np.tile(C["horn"], (len(P), 1)), C["horn"] * 0.5, 0.85 * smoothstep(0.25, 1.0, t))
		c = mix(c, C["back"], 0.45 * smoothstep(0.22, 0.0, t))
		return c * (1 + 0.22 * (fbm(P, 2.2, 2, 8) - 0.5) + 0.1 * smoothstep(-0.3, 0.9, N[:, 2]))[:, None]

	def extras(self):
		self.rim_strip()
		self.tongue(1.55 * BIG, 2.3 * BIG, 0.12)
		rim = lambda th: float(monotone([t for t, _ in RIM], [r for _, r in RIM], np.array([th]))[0])
		for s, sx in SIDES.items():
			for i, (th, way, w, h, long) in enumerate(FOLDED):
				R, q = rim(th), math.radians(th)
				u0, x0 = MID + R * math.cos(q), R * math.sin(q)
				d = np.array([math.cos(math.radians(way)), math.sin(math.radians(way))])
				pts = [self.frill_at(u0 + e * long * d[0], sx * (x0 + e * long * d[1]), n * long)
					for e, n in ((-0.22, 0.0), (0.02, 0.05), (0.17, 0.19), (0.14, 0.37), (-0.08, 0.45), (-0.42, 0.41), (-0.76, 0.25))]
				self.sheath(f"fringe{s}{i}", pts, w, h, np.array([1.0, 0, 0]), full=3.4)
			th, w, h, long = CORNER
			R, q = rim(th), math.radians(th)
			pts = [self.frill_at(MID + (R + e * long) * math.cos(q), sx * (R + e * long) * math.sin(q), n * long) for e, n in ((-0.35, 0.0), (0.1, 0.05), (0.55, 0.02), (0.98, -0.22))]
			self.sheath(f"corner{s}", pts, w, h, unit(self.frill_at(1, 0, 0) - self.frill_at(0, 0, 0)))
			pts = [self.own_hp(sx * x, a, b) for x, a, b in ((0.86, 0.85, -0.74), (0.96, 0.78, -0.89), (1.1, 0.68, -1.12))]
			self.sheath(f"cheek{s}", pts, 0.18, 0.165, self.FWD, n=8, rings=6)
			pts = [self.own_hp(sx * x, a, b) for x, a, b in ((0.6, 1.05, 0.74), (0.88, 1.02, 0.9), (1.22, 1.0, 0.98), (1.54, 1.0, 0.88), (1.76, 1.03, 0.6))]
			self.sheath(f"brow{s}", pts, 0.215, 0.205, self.FWD)

	def rim_strip(self, n=39):
		"""The frill's thin edge: a strip with clean rows round the outline. The skin's own edge ends inside it (INSET), and
		its inner rows lie just under the skin, so that no seam shows."""
		rows = [(-0.38, 0.07), (-0.25, 0.1), (-0.13, 0.088), (-0.045, 0.052), (0.0, 0.0)]
		rows += [(e, -h) for e, h in rows[-2::-1]]
		V, F, m = [], [], len(rows)
		for th in np.linspace(-140, 140, n):
			R = float(monotone([t for t, _ in RIM], [r for _, r in RIM], np.array([abs(th)]))[0]) - 0.22 * float(smoothstep(108, 140, abs(th)))  # its ends sink in
			V += [self.frill_at(MID + (R + e) * math.cos(math.radians(th)), (R + e) * math.sin(math.radians(th)), h) for e, h in rows]
		for i in range(n - 1):
			F += [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for j in range(m - 1)]
		self.piece("rim", V, F, "Head", lambda P, N, C: self.paint(P, N, np.full(len(P), "frill", object), self.variant), 1.7)

	def detail(self, P):
		"""The frill, the nose horn and the toes keep more of their triangles."""
		w = np.where(P[:, 2] < 0.45, 0.35, Dino.detail(self, P))
		w = np.where(self.frill_sdf(P) < 0.05, np.minimum(w, 0.5), w)
		return np.where(self.blade_sdf(P) < 0.06, 0.15, w)

	def uv_scale(self, c):
		return 1.5 if self.frill_sdf(c[None])[0] < 0.05 else 1.7 if Dino.uv_scale(self, c) > 1 else 1.0

	# -- paint --
	def horn(self, P):
		"""1 on the beak and the nose horn."""
		a, b = self.own_ab(P)
		up = b > self.lip(a * BIG) / BIG
		k = np.where(up, smoothstep(2.42, 2.52, a - 0.3 * (b + 0.1)), smoothstep(2.16, 2.26, a + 0.2 * (b + 0.6)))
		return np.maximum(k, self.blade(P)) * self.in_face(P)

	def blade(self, P):
		a, b = self.own_ab(P)
		return smoothstep(0.05, 0.02, self.blade_sdf(P)) * smoothstep(0.6, 0.68, b)

	def smooth_skin(self, P, region):
		return (1 - self.once("horn", P, lambda: self.horn(P))) * np.where(region == "frill", 0.7, 1.0)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.own_ab(P)
		big = self.once("big", P, lambda: fbm(P, 0.8, 2, 5) - 0.5)
		fine = self.once("fine", P, lambda: fbm(P, 2.6, 3, 6) - 0.5)
		slow = self.once("slow", P, lambda: noise3(P * 0.45 + 12) - 0.5)
		# Trunk and legs share one ground colour and pass over into each other: darker above, pale below, soft clouds.
		limb = smoothstep(0.1, 0.65, self.once("off", P, lambda: self.trunk(P)))
		out = N[:, 0] * np.sign(P[:, 0])
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], 0.9 * smoothstep(0.0, 0.95, h + 0.5 * big) * (1 - limb) + 0.25 * limb)
		pale = 0.9 * smoothstep(-0.3, -0.95, h + 0.5 * big) * (1 - limb) + 0.45 * smoothstep(0.3, -0.9, out) * limb
		col = mix(col, C["belly"], pale) * (1 + 0.24 * big + 0.12 * fine)[:, None]
		# A few broad saddles over the back that taper out down the flanks.
		u = s * self.trunk.L[-1]
		low = np.interp(u, [0, 3, 5.5, 8, 10.5], [-0.75, -0.5, 0.0, 0.1, 0.4])
		m = bands(u + 0.25 * h + 0.3 * slow, 1.25, 0.5 * smoothstep(low, 1.0, h), 0.2) * smoothstep(low, low + 0.35, h)
		col = mix(col, C["mark"], 0.5 * m * np.isin(region, ["torso", "leg"]) * smoothstep(10.6, 9.4, u))
		col = mix(col, C["mark"], 0.4 * limb * smoothstep(1.5, 0.2, P[:, 2] + 0.25 * slow))
		# The face: dark over the brow, pale under the jaw, a soft dark streak from the eye down the cheek.
		up = N @ self.UP
		f = np.tile(C["hide"], (len(P), 1)) * (1 + 0.25 * big + 0.15 * fine)[:, None]
		f = mix(f, C["back"], 0.75 * smoothstep(0.1, 0.8, b + 0.4 * big))
		f = mix(f, C["belly"], 0.75 * smoothstep(-0.3, -0.85, b + 0.45 * big + 0.2 * fine) * smoothstep(0.35, -0.3, up))
		line = np.interp(a, [0.55, 1.2, 1.7, 2.2], [-0.45, 0.2, 0.36, 0.3])
		f = mix(f, C["mark"], 0.35 * smoothstep(0.32, 0.06, np.abs(b - line + 0.3 * big)) * smoothstep(2.1, 1.6, a) * smoothstep(0.35, 0.75, a))
		f = mix(f, C["bloom"], 0.22 * smoothstep(0.35, 0.1, np.abs(b - line - 0.1)) * smoothstep(1.0, 0.5, a))
		body = self.once("clear", P, lambda: smoothstep(-0.05, 0.22, np.min([p.sdf(P) for p in self.PARTS if p.name[:3] in ("sho", "arm", "for")], 0)))
		col = mix(col, f, smoothstep(0.0, 0.6, a) * body * (P[:, 2] > 1.4))
		# The frill: one broad soft band along its rim, or two large vague shapes.
		uu, x, n, rho, R = self.once("frill", P, lambda: self.frill_uv(P))
		q = rho / R
		g = mix(np.tile(C["frill"], (len(P), 1)), C["back"], 0.45 * smoothstep(0.8, 0.0, uu)) * (1 + 0.3 * big + 0.2 * fine)[:, None]
		if C["shapes"]:
			w = np.hypot((np.abs(x) - 0.88) / 0.66, (uu - 0.9) / 0.72) + 0.9 * big + 0.35 * fine
			g = mix(g, C["bloom"], 0.85 * smoothstep(1.35, 0.55, w))
		else:
			v = q + 0.3 * big + 0.08 * fine
			g = mix(g, C["bloom"], 0.8 * smoothstep(0.26, 0.06, np.abs(v - 0.74)) * smoothstep(0.2, 0.8, uu))
		col = mix(col, g, (region == "frill") * (0.35 + 0.65 * smoothstep(-0.1, 0.04, n)) * smoothstep(0.1, 0.8, uu))
		# The beak: dark horn, streaked along its length, worn paler at the edge; the nose horn like the others.
		k = self.once("horn", P, lambda: self.horn(P))
		streak = noise3(np.stack([P[:, 0] * 7, a * 1.2, b * 7], 1) + 30) - 0.5
		horn = mix(np.tile(C["beak"], (len(P), 1)), C["beak"] * 1.7, 0.7 * smoothstep(2.45, 3.0, a)) * (1 + 0.4 * streak)[:, None]
		horn = mix(horn, self.horn_colour(C, 0.8 * (b - 0.5) / 0.5, P, N), self.once("blade", P, lambda: self.blade(P)))
		return mix(col, horn, k)

	# -- checks --
	def clash_groups(self, P, region):
		return {}  # self_check() does it

	def self_check(self, clips=None, every=1):
		"""The shared check takes the way a point's nearest face looks for inside or outside, which goes wrong beyond the thin
		edge of a wide frill. Here horns, frill and hooves are inside the body when rays up, out and back all leave through it."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tongue"  # passed over by the shared check
		bad = Dino.self_check(self, clips, every)
		for p, n in zip(self.pieces, names):
			p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		piece = np.array([names[k - PIECE] if k >= PIECE else "" for k in self.kind], object)
		has = lambda *n: np.array([p.startswith(n) for p in piece])
		trunk = body & np.isin(region, ["torso", "leg"]) & (self.head_ab(rest)[0] < 0.35)
		free = self.frill_uv(rest)[0] > 0.35
		# What to watch, and what it must stay out of.
		groups = {
			"horns": (has("fringe", "corner", "brow", "cheek"), body & ~np.isin(region, ["frill"])),
			"frill": ((body & (region == "frill") | has("rim")) & free & (self.trunk(rest) > 0.05), trunk),
			"hooves": (has("hoof"), body & (region != "foot"))}
		polys = [tuple(p.vertices) for p in self.ob.data.polygons]

		def inside(tree, V, idx):
			"""{point: depth} of the points inside the skin of the tree."""
			out = {}
			for i in idx:
				p = Vector(V[i])
				for d in ((0.05, 0, 1), (1 if p.x > 0 else -1, 0.03, 0.1), (0.04, -1, 0.3)):
					d = Vector(d).normalized()
					_, nrm, _, _ = tree.ray_cast(p, d)
					if nrm is None or nrm.dot(d) < 0:
						break
				else:
					out[i] = tree.find_nearest(p)[3]
			return out
		watch, least = {}, {}
		for n, (mine, wall) in groups.items():
			faces = [f for f in polys if all(wall[i] for i in f)]
			root = inside(BVHTree.FromPolygons(rest.tolist(), faces), rest, np.nonzero(mine)[0])  # set into the skin at rest
			watch[n], least[n] = ([i for i in np.nonzero(mine)[0] if i not in root], faces), 9.0
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			deep = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				for n, (idx, faces) in watch.items():
					tree = BVHTree.FromPolygons(V.tolist(), faces)
					for i, d in inside(tree, V, idx).items():
						deep[n] = max(deep.get(n, (0,)), (d, f, piece[i] or str(region[i])))
					if n == "horns":
						least[n] = min([least[n]] + [tree.find_nearest(Vector(V[i]))[3] for i in idx if piece[i].startswith(("fringe", "corner"))])
			for n, (d, f, who) in deep.items():
				if d > 0.012 * self.HIP:
					bad.append(f"{clip}: {n} ({who}) {d:.2f} inside the body at frame {f}")
					print("  WRONG " + bad[-1], flush=True)
		print(f"  horns, frill and hooves looked at; the frill's horns come no nearer than {least['horns']:.2f} studs to head, neck and back", flush=True)
		return bad


if __name__ == "__main__":
	main(Kosmoceratops)
