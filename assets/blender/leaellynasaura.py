"""Farmerville Leaellynasaura generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/leaellynasaura.py --preview     # options in zone6_common.py and dino_common.py

A small two-legged plant eater of polar Australia, sturdy and alert: a short deep head with cheeks and a horny beak, an eye
that is large for the skull but lies deep under a brow, a thick neck, a round belly, five-fingered hands, blunt claws, and
a very long tail. Skull after Hypsilophodon and Jeholosaurus.

Size: 7.2 studs long, 2.76 high, hips at 1.77. In hip heights: head 0.44, tail 2.8. In lengths of the skull: eye at 0.52, its
opening 0.11 long, corner of the mouth at 0.64, in front of the eye; beak from 0.82. Walks at 2.55, runs at 7.87 and flees at
12.74 studs a second. Clips: Idle, Walk, Run, Graze, Startle, Flee, Struggle, Exhausted, Squint.
"""

import dino_skin
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Z, _len, bands, ell, fbm, flat_cone, main, math, mix, monotone, noise3, np, rgb, rot_x, seg_t, smoothstep, spline, two_legs, unit)


def unit_rows(V):
	return V / np.maximum(_len(V), 1e-9)[:, None]


class Leaellynasaura(Dino):
	SPECIES = "Leaellynasaura"
	VARIANTS = ["Frost", "White", "Ice", "Brown"]
	SIZE = ((0.6, 1.2), (6.8, 7.5), (2.75, 3.05))
	# tail tip, tail, hips (7), belly, chest (9), neck, skull
	SPINE = [(-5.0, 1.84, 0.028, 0.028, 0.028), (-4.1, 1.74, 0.056, 0.058, 0.06), (-3.2, 1.69, 0.088, 0.092, 0.1), (-2.35, 1.7, 0.122, 0.13, 0.145),
		(-1.55, 1.755, 0.162, 0.17, 0.205), (-0.85, 1.83, 0.215, 0.205, 0.285), (-0.35, 1.875, 0.27, 0.222, 0.36), (0.02, 1.895, 0.33, 0.225, 0.45),
		(0.42, 1.885, 0.36, 0.22, 0.5), (0.78, 1.91, 0.31, 0.21, 0.42), (1.03, 2.01, 0.215, 0.185, 0.285), (1.2, 2.18, 0.165, 0.165, 0.2),
		(1.33, 2.38, 0.142, 0.15, 0.165), (1.46, 2.55, 0.135, 0.14, 0.145), (1.62, 2.62, 0.125, 0.125, 0.13)]
	TAIL_CUTS = (6.4, 5.6, 4.8, 4.0, 3.2, 2.4, 1.6, 0.8)
	FORE_CUTS = (7.6, 8.6, 9.7, 10.6, 11.7, 13.1)
	RIBS = (7.3, 9.5)
	HIND = dict(x=0.2, top=(-0.08, 1.77), knee=(0.31, 1.33), ankle=(-0.27, 0.66), ball=(0.0, 0.105), ground=0.14, toe=0.16, soft=(0.1, 0.06, 0.04, 0.03))
	ARM = dict(top=(0.2, 0.86, 1.72), joint=(0.265, 0.7, 1.43), foot=(0.235, 0.95, 1.27), tip=(0.22, 1.1, 1.19), soft=0.045)
	HEAD_AT, TILT, HEAD_LONG = (1.44, 2.585), 12, 0.78
	LIP = [(0.5, -0.092), (0.58, -0.094), (0.66, -0.098), (0.74, -0.112), (0.86, -0.12)]
	JAW_AT = (0.14, -0.13)
	MOUTH_DEPTH, MOUTH_INSET = (0.032, 0.024), 0.08
	GAPE = 14
	NOSTRILS = (0.054, 0.67, 0.0, 0.02, 0.01, 25)
	VOXEL = 0.017
	LO, HI = (-0.75, -5.2, -0.06), (0.75, 2.4, 3.05)
	TOE, HEEL, SOLE = 0.4, -0.16, 0.5
	SNOUT_Y, SNOUT_MAX = 2.0, 0.12
	MEAL = 0.03
	EYE = dict(r=0.071, sink=0.83, origin=(0.005, 1.44 + 0.405 * math.cos(math.radians(12)) + 0.05 * math.sin(math.radians(12)), 2.585 + 0.05 - 0.405 * math.sin(math.radians(12))), aim=(1, 0.2, 0.08), gaze=(0.955, 0.29, 0.0))
	LID = dict(open=17, low=-34, close=12, low_close=23, angry=6)  # the lids lie close on a ball that is sunk deep in the skull
	IRIS, PUPIL = 34, 18
	THICK = 1.06  # of the lids, in eye radii
	HEAD_LOOK = (0, 0.0, -0.06, 0.95)
	NECK = dict(at=(0, 1.27, 2.28), axis=(0, 0.55, 0.84), reach=0.5)
	GAIT = two_legs(1.77, walk=(20, 0.6, 0.72, 0.1), run=(12, 0.36, 0.8, 0.18), flee=(10, 0.3, 0.9, 0.2), track=0.03)
	SCALE = 0.021
	TRIS = 5100
	FACE_DETAIL = 0.4
	COATS = {
		"Frost": dict(hide=rgb(162, 168, 174), back=rgb(118, 125, 134), belly=rgb(236, 235, 230), ring=rgb(76, 83, 95), face=rgb(120, 124, 130), beak=rgb(108, 104, 100),
			bare=rgb(122, 124, 126), dark=rgb(42, 44, 50), lid=rgb(138, 141, 145), iris=rgb(79, 50, 26), claw=rgb(66, 62, 60)),
		"White": dict(hide=rgb(228, 222, 211), back=rgb(206, 200, 190), belly=rgb(242, 238, 229), ring=rgb(164, 161, 158), face=rgb(208, 201, 191), beak=rgb(122, 112, 102),
			bare=rgb(198, 189, 176), dark=rgb(112, 104, 98), lid=rgb(200, 192, 180), iris=rgb(72, 46, 28), claw=rgb(104, 96, 88), emboss=0.24),
		"Ice": dict(hide=rgb(142, 157, 168), back=rgb(98, 114, 128), belly=rgb(220, 224, 222), ring=rgb(66, 82, 99), face=rgb(108, 125, 139), beak=rgb(74, 80, 88),
			bare=rgb(110, 123, 133), dark=rgb(34, 44, 56), lid=rgb(122, 142, 156), iris=rgb(79, 53, 31), claw=rgb(58, 62, 68)),
		"Brown": dict(hide=rgb(134, 106, 78), back=rgb(90, 67, 48), belly=rgb(230, 212, 180), ring=rgb(66, 47, 35), face=rgb(102, 76, 54), beak=rgb(74, 60, 50),
			bare=rgb(114, 90, 68), dark=rgb(44, 30, 22), lid=rgb(136, 100, 70), iris=rgb(84, 50, 24), claw=rgb(60, 50, 42)),
	}
	M = dict(look=24, quick=True, sway=0.015, tail=2.2, breath=0.8,
		walk=dict(bob=0.018, roll=1.6, yaw=3.5, sway=0.015, neck=0, pump=4, tail=2.6),
		run=dict(bob=0.035, roll=1.5, yaw=4, sway=0.0, pitch=-3, neck=-8, pump=3.5, tail=2.6, lift=-3),
		flee=dict(bob=0.04, roll=1.5, yaw=4, sway=0.0, pitch=-6, neck=-16, pump=3.5, tail=3.2, lift=-6),
		graze=dict(hips=-30, chest=-6, neck=-60, head=24, crouch=0.16, bites=4, up=0.12),
		startle=dict(jump=0.2, crouch=0.09, pitch=9, neck=12, jaw=0.8),
		struggle=dict(tail=4))

	# -- anatomy --
	def shape(self):
		self.hind_leg((0.31, 0.175), 0.175, (0.135, 0.088), (0.092, 0.086), flat=0.62, k=0.16, lean=0.06)
		self.arm_parts((0.115, 0.07), (0.076, 0.05), k=0.16)
		self.toes("B", [(-24, 0.27), (0, 0.37), (24, 0.27)], (0.068, 0.046), k=0.03, claw=(0.1, 0.036))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("heel" + s, ell((x, -0.28, 0.67), (0.074, 0.082, 0.092)), 0.05, w, "leg")
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, 0.02, 0.012), (0.074, 0.085, 0.085)), 0.07, self.arm_w(s), "arm")
			self.add("rump" + s, flat_cone((sx * 0.1, -0.2, 1.72), (sx * 0.07, -0.85, 1.76), 0.21, 0.12, 0.75), 0.16, self.axis_w, "torso")
			self.add("breast" + s, ell((sx * 0.15, 0.84, 1.76), (0.085, 0.19, 0.17), rot_x(-25)), 0.12, self.axis_w, "torso")
			# The first toe: short, on the inside, its tip just touching down.
			a, b = np.array([x - sx * 0.05, -0.02, 0.12]), np.array([x - sx * 0.125, 0.1, 0.04])
			self.add("toe1" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, b, 0.036, 0.028), 0.025, w, "foot", 0.02)
			self.claw("clawB1" + s, b + 0.4 * 0.028 * unit(b - a), unit(b - a) * (1, 1, 0.3), 0.07, 0.024, f"LegB{s}_Hoof")
			a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
			self.add("palm" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, a + 0.45 * (b - a), 0.044, 0.05), 0.03, self.arm_w(s), "arm")
			self.fingers(s, a + 0.45 * (b - a), unit(b - a))
		self.head("skull", (0, 0.21, 0.035), (0.15, 0.225, 0.165), k=0.08)
		self.head("roof", (0, 0.42, 0.078), (0.11, 0.18, 0.075), k=0.07, rot=-14)
		self.head_cone("snout", (0, 0.4, 0.0), (0, 0.66, -0.035), 0.14, 0.068, k=0.05, squash=(0.88, 1.0))
		self.head_cone("upperjaw", (0.07, 0.36, -0.06), (0.026, 0.705, -0.088), 0.05, 0.03, k=0.035, pair=True)  # flat sides down to the lip
		self.head_cone("bill", (0, 0.6, -0.018), (0, 0.758, -0.093), 0.05, 0.03, k=0.025, squash=(0.8, 1.0))  # a narrow ridge on top
		self.head("brow", (0.113, 0.4, 0.115), (0.03, 0.1, 0.026), k=0.05, rot=-2, pair=True)
		self.head_cone("cheekbone", (0.088, 0.55, -0.045), (0.14, 0.27, -0.045), 0.022, 0.034, k=0.04, pair=True)
		self.head("cheek", (0.082, 0.32, -0.08), (0.062, 0.18, 0.075), k=0.06, pair=True)
		self.head_cone("jaw", (0, 0.13, -0.15), (0, 0.712, -0.138), 0.085, 0.034, k=0.025, region="jaw", squash=(1.2, 1.0))

	def claw(self, name, at, out, long, r, bone, droop=0.2, n=6):
		"""Short and blunt, like a small hoof."""
		out = unit(np.asarray(out, float))
		pts = [np.asarray(at, float) + out * long * t + np.array([0, 0, -droop * long * t * t]) for t in (-0.2, 0.35, 0.8, 1.0)]
		for p in pts:
			p[2] = max(p[2], 0.012)
		tip, base = pts[-1], pts[0]

		def paint(P, N, C):
			c = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.3, 1), smoothstep(0.1, 0.9, seg_t(P, base, tip)))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.95, r * 0.62), bone, paint, n)

	def fingers(self, s, at, along):
		"""Three main fingers with blunt claws, and two small ones without on the outer side."""
		sx = SIDES[s]
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		for i, (long, off, r) in enumerate(((0.1, 0.036, 0.021), (0.135, 0.014, 0.021), (0.125, -0.01, 0.02), (0.08, -0.03, 0.017), (0.062, -0.047, 0.015))):
			root = at - along * 0.03 - down * off + np.array([sx * 0.006 * (i - 1), 0, 0])
			spread = unit(along - down * off * 7)
			point = lambda t: root + spread * (long + 0.03) * t + down * 0.2 * long * t * t
			# A knuckle in the middle and a round end.
			self.spike(f"finger{s}{i}", [point(t) for t in (0, 0.45, 0.72, 0.92, 1.02, 1.07)], (r * 0.9, r * 1.04, r * 0.9, r * 0.88, r * 0.55), f"LegF{s}_Hoof", self.bare, n=7)
			if i < 3:
				self.claw(f"clawF{s}{i}", point(0.97), unit(point(1.0) - point(0.8)) + down * 0.15, 0.05, r * 0.72, f"LegF{s}_Hoof", n=6)

	def bare(self, P, N, C):
		"""Colour of the scaly skin on fingers."""
		along = np.tile([0.0, 0.88, -0.47], (len(P), 1))
		shade, seam, tone, ring, _ = dino_skin.hide(P, N, (P * along).sum(1), along, np.full(len(P), 0.7 * self.SCALE), np.full(len(P), 0.6), np.full(len(P), 16.0))
		light = 0.92 + 0.2 * smoothstep(-0.6, 0.8, N[:, 2]) + 0.3 * np.clip(shade, -1, 1) + 0.2 * (tone - 0.5) - 0.2 * seam - 0.25 * np.clip(ring, 0, 1)
		return C["bare"] * light[:, None]

	def extras(self):
		"""Small leaf-shaped teeth behind the beak."""
		self.teeth(True, [0.16, 0.27, 0.38, 0.49, 0.6], 0.018, 0.011, inset=0.02, lean=0.05, n=4)
		self.teeth(False, [0.21, 0.32, 0.43, 0.54], 0.014, 0.01, inset=0.024, lean=0.05, n=4)
		self.tongue(0.42, 0.68, 0.034)

	def detail(self, P):
		"""Feet, hands and tail tip keep more of their triangles; they are thin."""
		wrist = _len(np.abs(P * (1, 0, 0)) + P * (0, 1, 1) - self.ARM["foot"])
		thin = np.maximum.reduce([smoothstep(0.24, 0.12, P[:, 2]), 0.6 * smoothstep(-3.0, -4.2, P[:, 1]), smoothstep(0.3, 0.15, wrist)])
		return np.minimum(super().detail(P), 1 - 0.5 * thin)

	def eye_mesh(self, e):
		"""The lids lie closer to the ball than the pipeline's."""
		V, F, K = super().eye_mesh(e)
		for i, k in enumerate(K):
			d = V[i] - e["c"]
			q = _len(d[None])[0] / e["r"]
			if k != Z.EYE and q > 1.01:
				V[i] = e["c"] + d * self.THICK / q
		return V, F, K

	def cut_mouth(self, V, F):
		"""Closes two gaps that showed as black slits in the open mouth: lips cut apart behind the end of the lip line, and the
		middle of the back wall, where the linings of both sides meet only if the lip line ends at the same place on both."""
		V, F, skin = super().cut_mouth(V, F)
		on_rim = {tuple(np.round(p, 6)) for p in self.rim[1:-1]}
		first, same = {}, {}
		for i in range(skin):
			k = tuple(np.round(V[i], 6))
			if k in first and k not in on_rim:
				same[i] = first[k]
				self.fixed[first[k]] = {"Head": 0.5, "Jaw": 0.5}
			first.setdefault(k, i)
		n = len(self.rim)
		for row in (skin + 4 * n, skin + 9 * n):  # the innermost points of palate and floor
			V[row] = V[row + n - 1] = (V[row] + V[row + n - 1]) / 2
			self.fixed[row + n - 1] = dict(self.fixed[row])
		return V, [tuple(same.get(i, i) for i in f) for f in F], skin

	def head_w(self, P):
		"""Behind the corner of the mouth the pull of the jaw spreads over the whole cheek at once, so that no scale is torn long."""
		a, b = self.head_ab(P)
		c, h = self.LIP[0][0], self.JAW_AT[0]
		wide = 0.014 + 0.15 * np.sqrt(np.clip((c - a) / 0.2, 0, 1))
		j = smoothstep(wide, -wide, b - self.lip(a)) * smoothstep(h - 0.12, c - 0.02, a)
		return {"Head": 1 - j, "Jaw": j}

	def lip(self, a):
		L = type(self).LIP
		return monotone([p[0] for p in L], [p[1] for p in L], np.clip(a, L[0][0], L[-1][0]))

	def uv_scale(self, c):
		"""A hair's difference in scale between stretches of tail and trunk cuts their long islands into pieces that pack well."""
		return super().uv_scale(c) * (1 + 0.004 * (sum(c[1] < y for y in (-0.75, -2.1, -3.5)) % 2))

	# -- coat --
	def limbness(self, P, region):
		"""0 where a limb still lies in the trunk's own skin, 1 where it stands free: limb and flank share their colours."""
		limb = np.isin(region, ["leg", "arm", "foot"])
		return self.once("limb", P, lambda: smoothstep(-0.01, 0.12, self.trunk(P)) * (limb | (region == "torso") & (np.abs(P[:, 0]) > 0.12)))

	def bill(self, P):
		"""1 on the horn of the beak."""
		a, b = self.head_ab(P)
		edge = np.where(b > self.lip(a), 0.63 + 0.9 * np.clip(b + 0.11, 0, 1) + 0.5 * np.maximum(0.03 - np.abs(P[:, 0]), 0), 0.665)
		return self.in_face(P) * smoothstep(-0.02, 0.02, a - edge)

	def smooth_skin(self, P, region):
		return 1 - 0.92 * self.bill(P)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		fine = self.once("fine", P, lambda: fbm(P, 11, 3, 4) - 0.5)
		wob = self.once("wob", P, lambda: fbm(P, 2.3, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		head = np.isin(region, ["head", "jaw"])
		face = head & self.in_face(P)
		k = smoothstep(-0.05, 0.2, a) * (head | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.045) / 0.13  # the shading runs on from the neck to the head without a seam
		limb = self.limbness(P, region)
		inner = N[:, 0] * np.sign(P[:, 0])
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], smoothstep(0.05, 0.95, hh + 0.7 * wob + 0.3 * fine) * (1 - limb) + 0.4 * smoothstep(-0.1, 0.8, N[:, 2]) * limb)
		col = mix(col, C["belly"], smoothstep(-0.02, -0.55, hh + 0.4 * wob + 0.3 * fine) * (1 - limb) + 0.7 * smoothstep(0.35, -0.7, inner + 0.3 * fine) * limb)
		# Wide soft bands over back and tail; they reach down the flanks only half way and close round the tail further out.
		L = s * self.trunk.L[-1]
		tail = smoothstep(3.9, 2.6, L)
		band = bands(L + 0.1 * wob + 0.03 * fine, 0.5, 0.42, 0.24) * smoothstep(6.35, 5.7, L) * (1 - limb) * ~head
		col = mix(col, C["ring"], 0.9 * band * np.maximum(tail, smoothstep(-0.35, 0.45, h + 0.5 * wob)))
		# A darker cheek stripe from beak through the eye to the neck, and the horn of the beak.
		mask = np.exp(-((b - 0.02) / 0.055) ** 2) * smoothstep(0.02, 0.2, a) * face
		col = mix(col, C["face"], 0.45 * mask)
		col = mix(col, C["bare"], 0.8 * np.isin(region, ["leg", "foot", "arm"]) * smoothstep(1.4, 0.95, P[:, 2] + 0.12 * fine))
		col = mix(col, C["ring"], 0.45 * smoothstep(0.7, 0.05, P[:, 2]) * np.isin(region, ["leg", "foot"]))
		col = col * (1 + 0.2 * wob)[:, None]
		horn = C["beak"] * (1 + 0.2 * (noise3(np.stack([P[:, 0] * 14, a * 6, b * 40], 1)) - 0.5) - 0.3 * smoothstep(0.045, 0.0, np.abs(b - self.lip(a))) + 0.22 * smoothstep(0.03, 0.0, np.abs(P[:, 0])))[:, None]
		return mix(col, horn, self.bill(P))

	def occlusion(self, P, N, reach=(0.02, 0.05, 0.12)):
		"""Half as dark on the face, where the shade under the brows would read as smudges."""
		return super().occlusion(P, N, reach) * (1 - 0.6 * self.in_face(P))

	def paint(self, P, N, region, variant):
		"""No wide dark ring round the eye, which would make it look large and round: only the seam between lid and ball is dark."""
		eyes, self.eyes, self.LIP = self.eyes, {}, [(9, 0)]  # nor its soft lip line: a crisp one follows
		col = super().paint(P, N, region, variant)
		self.eyes = eyes
		del self.LIP
		a, b = self.head_ab(P)
		gap = np.abs(b - self.lip(a))
		lips = smoothstep(self.LIP[0][0] + 0.004, self.LIP[0][0] + 0.03, a) * self.in_face(P)
		col = np.minimum(col * (1 + 0.2 * lips * smoothstep(0.008, 0.012, gap) * smoothstep(0.026, 0.015, gap))[:, None], 1)
		col = mix(col, self.COATS[variant]["dark"] * 0.5, 0.88 * lips * smoothstep(0.0095, 0.005, gap))
		for e in eyes.values():
			col = mix(col, self.COATS[variant]["dark"] * 0.7, 0.6 * smoothstep(1.05, 0.99, _len(P - e["c"]) / e["r"]) * self.in_face(P))
		return col

	def paint_all(self, raster, variant):
		"""The lids wear the scales of the face round them, and the eye is dark and calm, its glint clear of the lid."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S = raster
		C = self.COATS[variant]
		a, _ = self.head_ab(P[M])
		throat = (K[M] == MOUTH) * smoothstep(0.03, 0.012, a - self.LIP[0][0])
		img[M] = mix(img[M], rgb(76, 27, 34), throat)  # the back wall is flesh from top to bottom
		eyes, self.eyes = self.eyes, {}
		for e in eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			edge = np.where(K[lid] == Z.LID_UP, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)
			out = unit(np.array(self.EYE["aim"]) * (e["sx"], 1, 1))
			col = self.paint(P[lid], np.tile(out, (len(q), 1)), np.full(len(q), "head"), variant)
			img[lid] = mix(col, C["dark"] * 0.6, 0.85 * smoothstep(5, 2.5, edge))
			ball = M & (K == Z.EYE) & (S == e["sx"])
			q = unit_rows(P[ball] - e["c"])
			x, y = np.degrees(q @ e["s"]), np.degrees(q @ e["u"])
			ang = np.degrees(np.arccos(np.clip(q @ e["f"], -1, 1)))
			turn = np.arctan2(y, x)
			rays = 0.5 + 0.25 * np.sin(23 * turn + 1.3) + 0.25 * np.sin(37 * turn)
			iris = C["iris"] * ((0.78 + 0.3 * rays) * (0.72 + 0.42 * smoothstep(12, -22, y)) * (1 - 0.45 * smoothstep(0.72, 1.0, ang / self.IRIS)))[:, None]
			c = mix(iris, rgb(20, 15, 15), smoothstep(self.IRIS - 1, self.IRIS + 2, ang))
			c = mix(c, rgb(16, 12, 13), smoothstep(self.PUPIL + 1.5, self.PUPIL - 1.5, ang))
			front = np.sign(e["s"][1]) * x
			img[ball] = mix(c, rgb(240, 240, 236), 0.95 * smoothstep(4.6, 3.2, np.hypot(front - 9, y - 7)))
		self.eyes = eyes
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def hide(self, P, N, region, C, col):
		self.EMBOSS = C.get("emboss", 0.42)  # a strong relief makes pale scales look like beads
		return super().hide(P, N, region, C, col)

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Idle":  # a quick dip of the head at each look
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -8), (18, 0), (46, 0), (49, -9), (53, 0), (72, 0)])

		elif clip == "Graze":  # the body tips far forward; the tail bends back towards level
			for i in range(4):
				A[f"Tail{i + 1}"][0] += 4.5

	def previews(self):
		"""The line-up spaces its animals by the width of the box: this one is long and very narrow, so it needs a wider one."""
		lo, hi = self.LO, self.HI
		self.LO, self.HI = (-1.8, *lo[1:]), (1.8, *hi[1:])
		super().previews()
		self.LO, self.HI = lo, hi

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The base takes a point for inside when the nearest triangle faces away, which goes wrong in front of a fingertip or
		a toe: the nearest spot there is an edge between faces. So fingers and claws are tested here by winding number."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super().self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		F = np.array([(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for p in self.ob.data.polygons
			if max(self.kind[k] for k in p.vertices) in (Z.BODY, MOUTH) for i in range(1, len(p.vertices) - 1)])
		hard = np.array([k >= PIECE and names[k - PIECE].startswith(("claw", "finger")) for k in self.kind])
		hard[hard] = self.sdf(rest[hard]) > 0.034  # not the roots, which sit in the skin of toe and palm
		idx = np.nonzero(hard)[0]
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				a, b, c = (V[None, F[:, k]] - V[idx, None] for k in range(3))
				la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
				det = (a * np.cross(b, c)).sum(-1)
				w = np.arctan2(det, la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb).sum(1) / TAU
				for i in idx[np.abs(w) > 0.6]:
					hits.setdefault(names[self.kind[i] - PIECE], set()).add(f)
			bad += [f"{clip}: {n} is inside the body in frames {sorted(fs)}" for n, fs in hits.items()]
		print("\n".join("  WRONG " + b for b in bad) if bad else f"  {len(idx)} points of claws and fingers stay outside the skin", flush=True)
		return bad


if __name__ == "__main__":
	main(Leaellynasaura)
