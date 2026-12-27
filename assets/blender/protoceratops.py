"""Farmerville protoceratops generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/protoceratops.py --preview     # options in zone6_common.py and dino_common.py

A stocky four-legged plant eater with a head a third of its length: a deep narrow parrot beak, a slight bump over the nose
(no horn), cheek bones that flare to a point, and a broad thin frill that sweeps up and back over the short neck. The back
is highest at the hips, the hind legs are longer than the bent forelegs, the tail is deep from top to bottom.
The frill is part of the skin, so it grows out of the skull without a seam; it moves with the head alone.
Modelled 6.4 studs long, 2.5 high at the hips, 2.9 at the frill.
"""

from dino_common import *

# The frill, in head coordinates (a, b): where its sheet leaves the skull, and how far it rises against the skull's own axis.
FRILL_AT, FRILL_RISE = (0.22, 0.28), 17
# Its outline round a point MID behind the root: (degrees from straight back, radius). Wider at the back than at the skull.
MID = 0.55
RIM = [(0, 0.71), (20, 0.75), (42, 0.87), (62, 0.96), (85, 0.93), (112, 0.83), (145, 0.72), (180, 0.6)]
INSET = 0.055  # how far the skin of the frill ends inside that outline: rim_strip() makes the edge itself
ARCH, SWEEP = 0.5, 0.1  # how it falls off to the sides, and curls up towards the back


HIND_TOES = [(-36, 0.27), (-12, 0.34), (12, 0.34), (37, 0.27)]  # (degrees outwards, length)
FORE_TOES = [(-54, 0.17), (-27, 0.225), (0, 0.24), (27, 0.215), (56, 0.15)]
BIG = 1.1  # the head is drawn at one size and built this much larger


def scaled(pts, k=BIG):
	return tuple(tuple(v * k for v in p) for p in pts)


class Protoceratops(Dino):
	SPECIES = "Protoceratops"
	VARIANTS = ["Sand", "Ochre", "Olive", "Russet"]
	BIPED = False
	SPINE = [(-3.3, 1.0, 0.03, 0.05, 0.05), (-2.95, 1.16, 0.075, 0.2, 0.16), (-2.35, 1.4, 0.14, 0.35, 0.28), (-1.7, 1.65, 0.26, 0.45, 0.39),
		(-1.1, 1.82, 0.44, 0.55, 0.58), (-0.5, 1.88, 0.6, 0.62, 0.82), (0.1, 1.8, 0.68, 0.58, 0.88), (0.6, 1.7, 0.63, 0.53, 0.78),
		(1.0, 1.66, 0.51, 0.46, 0.6), (1.3, 1.69, 0.43, 0.39, 0.47), (1.58, 1.74, 0.38, 0.34, 0.38)]
	TAIL_CUTS = (3.9, 3.0, 2.1, 1.1)
	FORE_CUTS = (5.8, 6.8, 7.9, 8.7, 9.45)
	RIBS = (4.8, 7.4)
	HIND = dict(x=0.43, top=(-0.6, 1.85), knee=(-0.14, 1.2), ankle=(-0.66, 0.62), ball=(-0.42, 0.16), ground=-0.28, toe=0.16, soft=(0.2, 0.12, 0.09, 0.05))
	FRONT = dict(x=0.42, blade=(0.68, 1.95), top=(0.98, 1.32), joint=(0.7, 0.78), foot=(0.86, 0.15), ground=0.96, toe=0.12, soft=(0.2, 0.14, 0.08, 0.05))
	HEAD_AT, TILT, HEAD_LONG = (1.42, 1.75), 20, 1.6 * BIG
	LIP = scaled([(0.74, -0.24), (0.95, -0.18), (1.2, -0.17), (1.42, -0.25), (1.7, -0.42)])
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET = (0.26, -0.18), (0.075, 0.075), 0.22
	GAPE = 20
	NOSTRILS = (0.11, 1.32, 0.03, 0.06, 0.036, 35)
	VOXEL = 0.027
	LO, HI = (-1.15, -3.6, -0.08), (1.15, 3.35, 3.15)
	SIZE = ((1.5, 2.2), (6.1, 6.7), (2.7, 3.05))
	SCALE = 0.021
	EMBOSS = 0.28  # its pale hide would look beady
	TRIS = 5000
	EYE_SEGS, LID_SEGS = 16, 13
	TOE, HEEL, SOLE = 0.3, -0.18, 0.42
	EYE = dict(r=0.097, sink=0.6, origin=(0.02, 2.15, 1.74), aim=(1, 0.05, 0.12), gaze=(0.9, 0.42, 0.04))
	HEAD_LOOK = (0, -0.15, 0.0, 2.9)
	SNOUT_Y, SNOUT_MAX = 2.75, 0.12
	NECK = dict(at=(0, 1.24, 1.6), axis=(0, 1, 0.1), reach=0.64)
	GAIT = four_legs(1.85, walk=(26, 0.65, 0.56, 0.09), run=(14, 0.46, 0.66, 0.15), flee=(11, 0.4, 0.76, 0.18))
	M = dict(
		look=13, breath=0.7, tail=5,
		walk=dict(bob=0.022, roll=2.8, yaw=4.5, tail=6),
		run=dict(bob=0.035, neck=-6, head=-3, tail=6),
		flee=dict(bob=0.045, pitch=-3, neck=-8, head=-4, jaw=-6, tail=7),
		graze=dict(hips=-5, chest=-8, neck=-30, head=-14, crouch=0.04, bow=0.16, up=0.1),
		startle=dict(jump=0.19, crouch=0.09, pitch=5, neck=5, jaw=0.6),
		struggle=dict(back=0.07, crouch=0.09, pitch=4, thrash=10, step=0.1, tail=8, neck=3),
		exhausted=dict(crouch=0.1, pitch=-4, neck=-16, head=-6, bow=0.06),
	)
	FOLDS = [
		([(1.3, 2.0), (1.16, 1.75), (1.12, 1.45), (1.24, 1.2)], 0.035, 0.045, -1),  # neck
		([(1.08, 2.06), (0.99, 1.8), (1.03, 1.5)], 0.03, 0.045, -1),
		([(0.42, 2.1), (0.3, 1.8), (0.3, 1.45), (0.45, 1.1)], 0.04, 0.05, 1),  # behind the shoulder
		([(0.02, 1.95), (0.12, 1.6), (0.08, 1.25), (-0.06, 1.02)], 0.035, 0.05, -1),  # in front of the thigh
		([(1.1, 0.98), (0.82, 0.88), (0.5, 0.96)], 0.028, 0.035, -1),  # elbow
		([(0.16, 1.02), (-0.2, 0.92), (-0.55, 0.98)], 0.022, 0.035, 1),  # knee
	]
	COATS = {
		"Sand": dict(shapes=False, bands=0.68, hide=rgb(196, 162, 118), back=rgb(166, 128, 84), belly=rgb(226, 208, 172), mark=rgb(96, 66, 42), frill=rgb(212, 172, 114), bloom=rgb(112, 70, 40),
			dark=rgb(66, 48, 34), lid=rgb(172, 138, 98), iris=rgb(168, 108, 44), claw=rgb(74, 60, 48), beak=rgb(62, 52, 45)),
		"Ochre": dict(shapes=True, bands=0.6, hide=rgb(184, 126, 60), back=rgb(150, 90, 34), belly=rgb(228, 192, 128), mark=rgb(84, 52, 26), frill=rgb(206, 148, 66), bloom=rgb(142, 58, 30),
			dark=rgb(58, 36, 22), lid=rgb(172, 118, 56), iris=rgb(176, 116, 46), claw=rgb(62, 48, 38), beak=rgb(50, 40, 34)),
		"Olive": dict(shapes=False, bands=0.6, hide=rgb(132, 124, 88), back=rgb(90, 88, 62), belly=rgb(188, 178, 140), mark=rgb(50, 50, 36), frill=rgb(146, 136, 94), bloom=rgb(52, 58, 46),
			dark=rgb(38, 38, 32), lid=rgb(140, 136, 106), iris=rgb(178, 132, 58), claw=rgb(58, 54, 48), beak=rgb(44, 43, 40)),
		"Russet": dict(shapes=True, bands=0.6, hide=rgb(138, 70, 46), back=rgb(98, 46, 32), belly=rgb(196, 144, 108), mark=rgb(56, 28, 22), frill=rgb(150, 78, 50), bloom=rgb(218, 176, 128),
			dark=rgb(46, 24, 20), lid=rgb(164, 100, 72), iris=rgb(186, 118, 48), claw=rgb(54, 42, 38), beak=rgb(40, 33, 31)),
	}

	# -- the head, drawn at its own size --
	def own_ab(self, P):
		a, b = self.head_ab(P)
		return a / BIG, b / BIG

	def head(self, name, c, r, k=0.1, **kw):
		super().head(name, *scaled((c, r)), k, **kw)

	def head_cone(self, name, p, q, r1, r2, k=0.1, **kw):
		super().head_cone(name, *scaled((p, q)), r1 * BIG, r2 * BIG, k, **kw)

	# -- the frill --
	def frill_uv(self, P):
		"""(u, x, n, share): along the frill from its root, across it, out of its sheet, and how near the rim (1: there)."""
		a, b = self.own_ab(P)
		c, s = math.cos(math.radians(FRILL_RISE)), math.sin(math.radians(FRILL_RISE))
		qa, qb = a - FRILL_AT[0], b - FRILL_AT[1]
		u, n, x = -qa * c + qb * s, qa * s + qb * c, P[:, 0] / BIG
		n = n + ARCH * x * x - SWEEP * np.clip(u, 0, 2) ** 2
		th = np.degrees(np.arctan2(np.abs(x), u - MID))
		R = monotone([t for t, _ in RIM], [r for _, r in RIM], th)
		return u, x, n, np.hypot(x, u - MID), R

	def frill_sdf(self, P):
		u, x, n, rho, R = self.frill_uv(P)
		q = np.clip(rho / R, 0, 1)
		half = 0.078 - 0.036 * smoothstep(0.35, 1.0, q)
		steep = 1 / np.sqrt(1 + (2 * ARCH * np.clip(x, -1, 1)) ** 2)
		e, h, r = rho - R + INSET, np.abs(n) * steep - half, 0.036
		e, h = e + r, h + r
		return (np.hypot(np.maximum(e, 0), np.maximum(h, 0)) + np.minimum(np.maximum(e, h), 0) - r) * BIG

	def shape(self):
		# Legs: a heavy haunch and calf behind, a short sturdy bent foreleg.
		self.hind_leg((0.62, 0.3), 0.25, (0.22, 0.15), (0.155, 0.16), k=0.28, lean=0.06)
		self.front_leg((0.38, 0.33), (0.3, 0.215), (0.2, 0.14), k=0.26)
		for fb, spread, rad, pad in (("B", HIND_TOES, (0.1, 0.085), (0.17, 0.18, 0.13)), ("F", FORE_TOES, (0.074, 0.062), (0.145, 0.145, 0.11))):
			self.toes(fb, spread, rad, k=0.025, pad=pad)
			self.hooves(fb, spread, rad[1], 1.75 * rad[1])
		# Skull: broad behind, narrowing to a deep snout.
		self.head("skull", (0, 0.42, 0.05), (0.36, 0.52, 0.38), k=0.24)
		self.head_cone("snout", (0, 0.62, 0.04), (0, 1.2, 0.0), 0.3, 0.19, k=0.16, squash=(0.88, 1.12))
		self.head_cone("bridge", (0, 0.8, 0.2), (0, 1.12, 0.14), 0.13, 0.12, k=0.12)
		self.head("nose", (0, 1.05, 0.265), (0.07, 0.15, 0.09), k=0.1)  # the bump, no more
		self.head("brow", (0.23, 0.62, 0.27), (0.09, 0.19, 0.07), k=0.1, pair=True)
		# Cheek bones: out, down and back to a blunt point.
		for sx in (-1, 1):
			self.add("jugal", tube([self.hp(sx * x, a, b) for x, a, b in scaled(((0.2, 0.72, -0.03), (0.35, 0.57, -0.15), (0.5, 0.42, -0.33)))], (0.21, 0.18, 0.055)), 0.14, const_w(Head=1), "head")
		self.head_cone("jaw", (0, 0.34, -0.33), (0, 1.12, -0.32), 0.27, 0.14, k=0.08, region="jaw", squash=(0.95, 1.0))
		# The beak: narrow, deep, hooked down over the lower one.
		self.add("beak", self.beak_sdf([(1.12, 0.02, 0.2), (1.32, -0.04, 0.175), (1.45, -0.15, 0.135), (1.5, -0.27, 0.085)], 0.68), 0.09, self.head_w, "beak")
		self.add("beaklow", self.beak_sdf([(1.05, -0.32, 0.13), (1.25, -0.31, 0.115), (1.43, -0.27, 0.05)], 0.72), 0.05, self.head_w, "beak")
		self.add("frill", self.frill_sdf, 0.2, const_w(Head=1), "frill", 0.03)

	def beak_sdf(self, pts, flat):
		"""A tube of the head through (a, b, radius), squeezed from side to side."""
		fine = smooth_path([(0, a, b, r) for a, b, r in scaled(pts)], 16)

		def f(P):
			a, b = self.head_ab(P)
			return sd_polyline(np.stack([P[:, 0] / flat, a, b], 1), fine[:, :3], fine[:, 3])[0] * (flat + 1) / 2
		return f

	def hooves(self, fb, spread, r, long):
		"""Broad blunt nails on the toes of toes()."""
		L = self.HIND if fb == "B" else self.FRONT
		y0 = L["ball" if fb == "B" else "foot"][0]
		for s, sx in SIDES.items():
			for i, (deg, far) in enumerate(spread):
				d = np.array([sx * math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0.0])
				tip = np.array([sx * L["x"], y0, 0]) + d * (far + r * 0.45)
				pts = [tip + d * long * t + (0, 0, z * r) for t, z in ((-0.4, 1.0), (0.2, 0.82), (0.62, 0.6), (0.8, 0.45))]
				self.spike(f"hoof{fb}{s}{i}", pts, (r * 1.04, r * 0.97, r * 0.6), f"Leg{fb}{s}_Hoof", self.hoof_paint(tip, d, long), 6, flat=((0, 0, 1), 0.74))

	@staticmethod
	def hoof_paint(tip, d, long):
		def paint(P, N, C):
			t = (P - tip) @ d / long
			c = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.5, 1), smoothstep(-0.1, 0.8, t))
			return c * (0.8 + 0.3 * smoothstep(-0.2, 0.9, N[:, 2]))[:, None]
		return paint

	def extras(self):
		self.rim_strip()
		self.tongue(0.85, 1.22, 0.06)

	def rim_strip(self, n=41):
		"""The frill's thin edge: a strip with clean rows round the outline. The skin's own edge ends inside it (INSET), and
		its inner rows lie just under the skin, so that no seam shows."""
		c, s = math.cos(math.radians(FRILL_RISE)), math.sin(math.radians(FRILL_RISE))
		rows = [(-0.2, 0.034), (-0.13, 0.049), (-0.07, 0.043), (-0.025, 0.026), (0.0, 0.0)]
		rows += [(e, -h) for e, h in rows[-2::-1]]
		V, F, m = [], [], len(rows)
		for th in np.linspace(-150, 150, n):
			R = float(monotone([t for t, _ in RIM], [r for _, r in RIM], np.array([abs(th)]))[0]) - 0.11 * float(smoothstep(118, 150, abs(th)))  # its ends sink in
			for e, h in rows:
				u, x = MID + (R + e) * math.cos(math.radians(th)), (R + e) * math.sin(math.radians(th))
				q = h * math.hypot(1, 2 * ARCH * x) + SWEEP * max(u, 0) ** 2 - ARCH * x * x
				V.append(self.hp(BIG * x, BIG * (FRILL_AT[0] - u * c + q * s), BIG * (FRILL_AT[1] + u * s + q * c)))
		for i in range(n - 1):
			F += [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for j in range(m - 1)]
		self.piece("rim", V, F, "Head", lambda P, N, C: self.paint(P, N, np.full(len(P), "frill", object), self.variant), 1.7)

	def paint_all(self, raster, variant):
		self.variant = variant  # for the strip, which is painted like the skin next to it
		return super().paint_all(raster, variant)

	def detail(self, P):
		"""The frill and the toes keep more of their triangles."""
		w = np.where(P[:, 2] < 0.24, 0.35, super().detail(P))
		return np.where(self.frill_sdf(P) < 0.03, np.minimum(w, 0.45), w)

	def uv_scale(self, c):
		return 1.7 if self.frill_sdf(c[None])[0] < 0.03 else super().uv_scale(c)

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Startle":  # tosses its head up and to one side, frill flashing
			q = lambda *p: spline(f, p)
			A["Head"][2] += q((0, 0), (8, 0), (12, 7), (16, -7), (20, 5), (25, -2), (33, 0))
			A["Head"][1] += q((0, 0), (8, 0), (13, 7), (17, -6), (22, 0), (33, 0))
			A["Hips"][1] += q((0, 0), (8, 0), (14, 3), (22, 2), (33, 0))
		elif clip == "Struggle":  # digs in with its chin down and tugs back, twice a loop
			tug = max(0.0, s(2, 0.05)) ** 2
			T["Hips"].y -= 0.05 * tug
			A["Head"][0] -= 5 * tug
			A["Chest"][2] += 3 * s(1, 0.3)
		elif clip == "Idle":  # sniffs at the ground now and then
			dip = spline(f, [(0, 0), (34, 0), (42, 1), (47, 0.7), (52, 1), (62, 0), (72, 0)])
			A["Neck2"][0] -= 4 * dip
			A["Head"][0] -= 5 * dip

	# -- paint --
	def horn(self, P):
		"""1 on the beak."""
		up = np.subtract(*(lambda a, b: (b, self.lip(a)))(*self.head_ab(P))) > 0
		a, b = self.own_ab(P)
		return np.where(up, smoothstep(1.2, 1.3, a - 0.35 * (b + 0.1)), smoothstep(1.1, 1.2, a + 0.25 * (b + 0.3))) * self.in_face(P)

	def smooth_skin(self, P, region):
		return (1 - self.once("horn", P, lambda: self.horn(P))) * np.where(region == "frill", 0.55, 1.0)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.own_ab(P)
		big = self.once("big", P, lambda: fbm(P, 1.6, 2, 5) - 0.5)
		fine = self.once("fine", P, lambda: fbm(P, 5.0, 3, 6) - 0.5)
		# Trunk and legs share one ground colour and pass over into each other: darker above, pale below, soft clouds.
		limb = smoothstep(0.05, 0.35, self.once("off", P, lambda: self.trunk(P)))
		out = N[:, 0] * np.sign(P[:, 0])
		slow = self.once("slow", P, lambda: noise3(P * 0.9 + 12) - 0.5)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], 0.9 * smoothstep(0.05, 0.95, h + 0.5 * big) * (1 - limb) + 0.25 * limb)
		pale = 0.95 * smoothstep(-0.25, -0.95, h + 0.5 * big) * (1 - limb) + 0.5 * smoothstep(0.3, -0.9, out) * limb
		col = mix(col, C["belly"], pale) * (1 + 0.24 * big + 0.12 * fine)[:, None]
		# Bands over the back that taper out down the flanks; on the tail they reach further round. They only bend: broken up
		# they would leave spots.
		u = s * self.trunk.L[-1]
		low = np.interp(u, [0, 1.6, 2.8, 4.2, 5.5], [-0.75, -0.55, -0.05, 0.05, 0.4])
		m = bands(u + 0.12 * h + 0.12 * slow, 0.5, 0.5 * smoothstep(low, 1.0, h), 0.16) * smoothstep(low, low + 0.3, h)
		m = m * np.isin(region, ["torso", "leg"]) * smoothstep(5.7, 5.0, u)
		col = mix(col, C["mark"], C["bands"] * m)
		col = mix(col, C["mark"], 0.45 * limb * smoothstep(0.8, 0.1, P[:, 2] + 0.12 * slow))
		# The face: dark over the brow, pale under the jaw, a soft dark streak from the eye down the cheek.
		up = (N @ self.UP)
		f = np.tile(C["hide"], (len(P), 1)) * (1 + 0.25 * big + 0.15 * fine)[:, None]
		f = mix(f, C["back"], 0.75 * smoothstep(0.05, 0.42, b + 0.2 * big))
		f = mix(f, C["belly"], 0.8 * smoothstep(-0.12, -0.42, b + 0.25 * big + 0.12 * fine) * smoothstep(0.35, -0.3, up))
		line = np.interp(a, [0.3, 0.62, 0.9, 1.2], [-0.2, 0.12, 0.2, 0.18])
		f = mix(f, C["mark"], 0.4 * smoothstep(0.17, 0.03, np.abs(b - line + 0.15 * big)) * smoothstep(1.15, 0.85, a) * smoothstep(0.2, 0.4, a))
		col = mix(col, f, smoothstep(0.0, 0.35, a) * self.once("clear", P, lambda: smoothstep(-0.03, 0.12, np.min([p.sdf(P) for p in self.PARTS if p.name[:3] in ("sho", "arm", "for")], 0))) * (P[:, 2] > 0.7))
		# The frill: broad soft bands along its rim, or two large vague shapes.
		uu, x, n, rho, R = self.once("frill", P, lambda: self.frill_uv(P))
		q = rho / R
		g = mix(np.tile(C["frill"], (len(P), 1)), C["back"], 0.5 * smoothstep(0.55, 0.0, uu)) * (1 + 0.3 * big + 0.2 * fine)[:, None]
		if C["shapes"]:
			w = np.hypot((np.abs(x) - 0.44) / 0.33, (uu - 0.74) / 0.42) + 1.0 * big + 0.4 * fine
			g = mix(g, C["bloom"], 0.8 * smoothstep(1.35, 0.55, w))
		else:
			v = q + 0.3 * big + 0.08 * fine
			g = mix(g, C["bloom"], 0.75 * np.maximum(smoothstep(0.15, 0.04, np.abs(v - 0.82)), 0.6 * smoothstep(0.15, 0.03, np.abs(v - 0.4)) * smoothstep(0.5, 0.75, uu)) * smoothstep(0.15, 0.5, uu))
		col = mix(col, g, (region == "frill") * smoothstep(-0.05, 0.02, n) * smoothstep(0.1, 0.55, uu))
		# The beak: dark horn, streaked along its length, worn paler at the edge.
		k = self.once("horn", P, lambda: self.horn(P))
		streak = noise3(np.stack([P[:, 0] * 14, a * 2.5, b * 14], 1) + 30) - 0.5
		horn = mix(np.tile(C["beak"], (len(P), 1)), C["beak"] * 1.7, 0.7 * smoothstep(1.25, 1.55, a)) * (1 + 0.5 * streak)[:, None]
		return mix(col, horn, k)

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""As in zone6_common.py, but measured from where P is: the middle of a large triangle lies a little under the exact
		surface, and would come out as a dark spot."""
		at, o = self.sdf(P), 0
		for d in reach:
			o = o + np.clip(1 - (self.sdf(P + N * d) - at) / d, 0, 1) / len(reach)
		return o

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The strip lies in the frill's own skin and the hooves in their own toes, which the shared check would report: here
		they are held against the rest of the body."""
		own = {i: p["name"] for i, p in enumerate(self.pieces) if p["name"].startswith(("rim", "hoof"))}
		for i in own:
			self.pieces[i]["name"] = "tongue"  # passed over by the shared check
		bad = super().self_check(clips, every)
		for i, n in own.items():
			self.pieces[i]["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		groups = {
			"rim": (np.isin(self.kind, [PIECE + i for i, n in own.items() if n == "rim"]) & (self.frill_uv(rest)[0] > 0.35), body & (region != "frill")),
			"hoof": (np.isin(self.kind, [PIECE + i for i, n in own.items() if n != "rim"]), body & (region != "foot") & (rest[:, 2] > 0.35))}
		polys = [tuple(p.vertices) for p in self.ob.data.polygons]
		groups = {n: (np.nonzero(a)[0], [f for f in polys if all(b[i] for i in f)]) for n, (a, b) in groups.items()}
		least = dict.fromkeys(groups, 9.0)
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			deep = dict.fromkeys(groups, 0.0)
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				for n, (mine, faces) in groups.items():
					tree = BVHTree.FromPolygons(V.tolist(), faces)
					for i in mine:
						at, nrm, _, dist = tree.find_nearest(Vector(V[i]))
						least[n] = min(least[n], dist)
						if (Vector(V[i]) - at).dot(nrm) < 0 and (n == "rim" or dist < 0.1):  # further off it is beyond the cut edge of the leg
							deep[n] = max(deep[n], dist)
			for n, v in deep.items():
				if v > 0.01:
					bad.append(f"{clip}: {n} is {v:.2f} inside the body")
					print("  WRONG " + bad[-1], flush=True)
		print("  nearest to the body in any clip: " + ", ".join(f"{n} {v:.2f}" for n, v in least.items()) + " studs", flush=True)
		return bad

	def clash_groups(self, P, region):
		"""The free part of the frill must stay out of neck, shoulders, back and legs."""
		u, _, _, _, _ = self.frill_uv(P)
		free = (region == "frill") & (self.trunk(P) > 0.08) & (u > 0.35)
		return {"frill": (free, region != "frill")}


if __name__ == "__main__":
	main(Protoceratops)
