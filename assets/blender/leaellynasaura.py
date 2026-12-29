"""Farmerville Leaellynasaura generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/leaellynasaura.py --preview     # options in zone6_common.py and dino_common.py

A small two-legged plant eater of polar Australia in a thick winter coat, after the two pictures Alex chose: a short round
head with a slate beak, large dark eyes and pale cheeks, a plump body, bare dark shins and feet, and a very long bushy tail,
ringed, with a black tuft, which it carries curled up over its back and stretches out behind when it runs.

Size: 2.9 studs to the crown, 4.4 to the tip of the tail, hips at 1.77; the tail is 5.4 long. In lengths of the head: height
0.6, eye at 0.55, corner of the mouth under the front of the eye, beak from 0.76.

The coat is painted hair by hair on the skin, with LOCKS real wisps of two triangles over it: fur() paints both. The skin
takes the square SKIN of the texture, the locks small patches along two of its sides.
"""

import bpy  # noqa: I001  (bpy must come before bmesh)
import bmesh
import dino_skin
import fur_locks
import skin_detail as S
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Z, _len, ell, fbm, flat_cone, main, math, mix, monotone, noise3, np, rgb, rot_x, seg_t, smoothstep, spline, two_legs, unit)


def unit_rows(V):
	return V / np.maximum(_len(V), 1e-9)[:, None]


class Leaellynasaura(Dino):
	SPECIES = "Leaellynasaura"
	VARIANTS = ["Brown", "Frost", "White", "Ice"]
	SIZE = ((0.7, 1.4), (4.9, 6.2), (4.0, 4.8))
	# tail tip, tuft, tail (3-11), hips (13), belly, chest (15), neck, skull
	SPINE = [(-1.26, 4.18, 0.06, 0.06, 0.06), (-1.36, 3.97, 0.125, 0.125, 0.125), (-1.62, 3.77, 0.125, 0.125, 0.125), (-2.05, 3.71, 0.12, 0.12, 0.12),
		(-2.5, 3.6, 0.126, 0.126, 0.126), (-2.86, 3.28, 0.132, 0.132, 0.132), (-3.0, 2.8, 0.138, 0.138, 0.138), (-2.82, 2.32, 0.148, 0.148, 0.15),
		(-2.4, 1.98, 0.162, 0.16, 0.17), (-1.85, 1.83, 0.186, 0.178, 0.215), (-1.3, 1.82, 0.222, 0.208, 0.29), (-0.8, 1.85, 0.268, 0.235, 0.375),
		(-0.35, 1.88, 0.325, 0.255, 0.47), (0.02, 1.9, 0.375, 0.262, 0.56), (0.42, 1.9, 0.4, 0.255, 0.61), (0.78, 1.93, 0.355, 0.245, 0.52),
		(1.02, 2.03, 0.265, 0.22, 0.365), (1.17, 2.2, 0.205, 0.197, 0.255), (1.27, 2.4, 0.178, 0.178, 0.2), (1.37, 2.57, 0.163, 0.16, 0.17), (1.52, 2.66, 0.14, 0.14, 0.14)]
	TAIL_CUTS = (12.4, 11.2, 10.0, 8.7, 7.4, 6.1, 4.6, 2.8)
	FORE_CUTS = (13.6, 14.6, 15.7, 16.6, 17.7, 19.1)
	RIBS = (13.3, 15.5)
	HIND = dict(x=0.2, top=(-0.08, 1.77), knee=(0.31, 1.33), ankle=(-0.27, 0.66), ball=(0.0, 0.105), ground=0.14, toe=0.16, soft=(0.1, 0.06, 0.04, 0.03))
	ARM = dict(top=(0.2, 0.86, 1.72), joint=(0.275, 0.7, 1.4), foot=(0.245, 0.97, 1.22), tip=(0.23, 1.13, 1.1), soft=0.045)
	HEAD_AT, TILT, HEAD_LONG = (1.4, 2.65), 11, 0.71
	LIP = [(0.45, -0.076), (0.505, -0.094), (0.56, -0.104), (0.62, -0.109), (0.8, -0.128)]
	JAW_AT = (0.12, -0.1)
	MOUTH_DEPTH, MOUTH_INSET = (0.03, 0.022), 0.08
	GAPE = 14
	NOSTRILS = (0.046, 0.568, -0.03, 0.016, 0.009, 35)
	VOXEL = 0.017
	LO, HI = (-0.75, -3.35, -0.06), (0.75, 2.4, 4.5)
	TOE, HEEL, SOLE = 0.4, -0.16, 0.5
	SNOUT_Y, SNOUT_MAX = 1.95, 0.12
	MEAL = 0.03
	EYE_AT = (0.39, 0.052)
	EYE = dict(r=0.077, sink=0.62, origin=(0.005, 1.4 + 0.39 * math.cos(math.radians(11)) + 0.052 * math.sin(math.radians(11)), 2.65 + 0.052 * math.cos(math.radians(11)) - 0.39 * math.sin(math.radians(11))),
		aim=(1, 0.3, 0.06), gaze=(0.93, 0.37, 0.02))
	LID = dict(open=33, low=-37, close=27, low_close=25, angry=6)
	IRIS, PUPIL = 50, 29
	THICK = 1.07  # of the lids, in eye radii
	HEAD_LOOK = (0, -0.03, -0.06, 0.95)
	NECK = dict(at=(0, 1.22, 2.3), axis=(0, 0.45, 0.89), reach=0.5)
	GAIT = two_legs(1.77, walk=(20, 0.6, 0.72, 0.1), run=(12, 0.36, 0.8, 0.18), flee=(10, 0.3, 0.9, 0.2), track=0.03)
	SCALE = 0.021
	TRIS, MAX_TRIS = 4700, 14600
	FACE_DETAIL = 0.35
	LOCKS, SKIN = 3500, 0.86
	COATS = {
		"Brown": dict(hide=rgb(140, 123, 106), back=rgb(99, 85, 72), belly=rgb(206, 199, 188), pale=rgb(240, 236, 226), ring=rgb(112, 94, 78), light=rgb(212, 198, 176), dark=rgb(38, 34, 34), tuft=rgb(34, 31, 32),
			warm=rgb(178, 140, 108), beak=rgb(68, 70, 78), bare=rgb(74, 70, 70), lid=rgb(104, 98, 102), iris=rgb(108, 84, 54), claw=rgb(44, 40, 40)),
		"Frost": dict(hide=rgb(152, 153, 156), back=rgb(102, 103, 108), belly=rgb(222, 222, 222), pale=rgb(246, 248, 249), ring=rgb(94, 96, 102), light=rgb(224, 225, 226), dark=rgb(32, 36, 44), tuft=rgb(34, 38, 47),
			warm=rgb(164, 166, 172), beak=rgb(62, 68, 80), bare=rgb(68, 72, 80), lid=rgb(80, 85, 93), iris=rgb(108, 88, 62), claw=rgb(38, 40, 46)),
		"White": dict(hide=rgb(236, 232, 223), back=rgb(217, 210, 198), belly=rgb(249, 247, 242), pale=rgb(253, 252, 249), ring=rgb(190, 180, 167), light=rgb(248, 245, 238), dark=rgb(66, 58, 54), tuft=rgb(104, 94, 87),
			warm=rgb(222, 200, 176), beak=rgb(96, 90, 88), bare=rgb(98, 90, 86), lid=rgb(128, 117, 110), iris=rgb(108, 80, 52), claw=rgb(58, 52, 50)),
		"Ice": dict(hide=rgb(134, 178, 200), back=rgb(78, 128, 158), belly=rgb(214, 232, 238), pale=rgb(243, 250, 252), ring=rgb(62, 108, 140), light=rgb(200, 226, 236), dark=rgb(24, 40, 56), tuft=rgb(28, 50, 72),
			warm=rgb(160, 188, 200), beak=rgb(56, 68, 84), bare=rgb(60, 74, 88), lid=rgb(74, 92, 106), iris=rgb(106, 88, 66), claw=rgb(34, 42, 52)),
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
		self.hind_leg((0.35, 0.205), 0.205, (0.14, 0.082), (0.084, 0.08), flat=0.66, k=0.16, lean=0.06)
		self.arm_parts((0.145, 0.092), (0.092, 0.055), k=0.16)
		self.toes("B", [(-24, 0.28), (0, 0.36), (24, 0.28)], (0.066, 0.04), k=0.03, claw=(0.135, 0.032))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("heel" + s, ell((x, -0.28, 0.67), (0.068, 0.076, 0.088)), 0.05, w, "leg")
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, 0.02, 0.012), (0.078, 0.088, 0.088)), 0.07, self.arm_w(s), "arm")
			self.add("rump" + s, flat_cone((sx * 0.1, -0.2, 1.72), (sx * 0.07, -0.85, 1.76), 0.23, 0.14, 0.75), 0.16, self.axis_w, "torso")
			self.add("breast" + s, ell((sx * 0.15, 0.84, 1.76), (0.09, 0.2, 0.2), rot_x(-25)), 0.12, self.axis_w, "torso")
			# The first toe: short, on the inside, its tip just touching down.
			a, b = np.array([x - sx * 0.05, -0.02, 0.12]), np.array([x - sx * 0.125, 0.09, 0.045])
			self.add("toe1" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, b, 0.034, 0.026), 0.025, w, "foot", 0.02)
			self.claw("clawB1" + s, b + 0.4 * 0.028 * unit(b - a), unit(b - a) * (1, 1, 0.0), 0.1, 0.02, f"LegB{s}_Hoof", droop=0.2)
			a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
			self.add("palm" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, a + 0.45 * (b - a), 0.044, 0.05), 0.03, self.arm_w(s), "arm")
			self.fingers(s, a + 0.45 * (b - a), unit(b - a))
		# The head: a round skull, wide at the eyes, that runs straight down into a short deep beak.
		self.head("skull", (0, 0.235, 0.04), (0.172, 0.245, 0.198), k=0.08)
		self.head("forehead", (0, 0.39, 0.065), (0.115, 0.15, 0.12), k=0.08, rot=-18)
		self.head_cone("snout", (0, 0.4, -0.01), (0, 0.57, -0.05), 0.135, 0.074, k=0.05, squash=(0.92, 1.0))
		self.head_cone("bill", (0, 0.51, -0.018), (0, 0.65, -0.088), 0.066, 0.036, k=0.03, squash=(0.78, 1.0))  # its ridge runs on from the forehead
		self.head_cone("upperjaw", (0.066, 0.36, -0.06), (0.019, 0.625, -0.086), 0.052, 0.03, k=0.035, pair=True)  # flat sides down to the lip
		self.head("brow", (0.118, 0.385, 0.118), (0.034, 0.1, 0.03), k=0.05, rot=-4, pair=True)
		self.head("cheek", (0.088, 0.28, -0.07), (0.078, 0.18, 0.095), k=0.07, pair=True)
		self.head_cone("jaw", (0, 0.12, -0.13), (0, 0.628, -0.132), 0.1, 0.036, k=0.03, region="jaw", squash=(1.08, 1.0))

	def claw(self, name, at, out, long, r, bone, droop=0.42, n=6):
		"""Slim and curved, dark, with a tip as sharp as a thorn."""
		out = unit(np.asarray(out, float))
		pts = [np.asarray(at, float) + out * long * t + np.array([0, 0, -droop * long * t * t]) for t in (-0.2, 0.35, 0.75, 1.0)]
		for p in pts:
			p[2] = max(p[2], 0.01)
		tip, base = pts[-1], pts[0]

		def paint(P, N, C):
			c = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.35, 1), smoothstep(0.1, 0.9, seg_t(P, base, tip)))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.82, r * 0.42), bone, paint, n)

	def fingers(self, s, at, along):
		"""A small paw: three short stubs that run straight into long curved claws, nothing like fingers."""
		sx = SIDES[s]
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		for i, (long, off, r) in enumerate(((0.05, 0.03, 0.025), (0.066, 0.0, 0.027), (0.05, -0.029, 0.024))):
			root = at - along * 0.03 - down * off + np.array([sx * 0.005 * (i - 1), 0, 0])
			spread = unit(along - down * off * 7)
			point = lambda t: root + spread * (long + 0.03) * t + down * 0.1 * long * t * t
			self.spike(f"finger{s}{i}", [point(t) for t in (0, 0.6, 1.0, 1.1)], (r, r * 0.98, r * 0.86), f"LegF{s}_Hoof", self.bare, n=7)
			self.claw(f"clawF{s}{i}", point(0.95), unit(spread + down * 0.15), 0.115, r * 0.84, f"LegF{s}_Hoof", droop=0.55)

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
		self.tongue(0.38, 0.58, 0.032)

	def detail(self, P):
		"""Feet and hands keep more of their triangles; what lies under the locks needs few."""
		wrist = _len(np.abs(P * (1, 0, 0)) + P * (0, 1, 1) - self.ARM["foot"])
		thin = np.maximum.reduce([smoothstep(0.24, 0.12, P[:, 2]), 0.6 * smoothstep(0.85, 0.7, P[:, 2]), smoothstep(0.3, 0.15, wrist)])
		tip = smoothstep(0.47, 0.55, self.head_ab(P)[0]) * self.near_head(P)
		return np.minimum(super().detail(P), 1 - 0.55 * thin) * (1 - 0.6 * tip)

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
		"""Face, hands and feet show their skin; under the locks half as many texels will do. The hair's difference in scale
		between stretches of tail and trunk cuts their long islands into pieces that pack well."""
		a, b = self.head_ab(c[None])
		face = np.linalg.norm(c - self.hp(0, 0.42, -0.02)) < 0.36
		if face:
			return 2.3 if a[0] > 0.2 else 1.6
		if c[2] < 0.8 or np.linalg.norm(np.abs(c) - self.ARM["foot"]) < 0.16:
			return 1.25
		s = self.trunk.coords(c[None])[0][0]
		return 0.85 * (1 + 0.004 * (int(s / 1.1) % 2))

	# -- where the coat grows, and which way --
	def limbness(self, P, region):
		"""0 where a limb still lies in the trunk's own skin, 1 where it stands free: limb and flank share their colours."""
		limb = np.isin(region, ["leg", "arm", "foot"])
		return self.once("limb", P, lambda: smoothstep(-0.01, 0.12, self.trunk(P)) * (limb | (region == "torso") & (np.abs(P[:, 0]) > 0.12)))

	def bill(self, P):
		"""1 on the horn of the beak: it reaches further back along the mouth than on the ridge, and ends in a curve."""
		a, b = self.head_ab(P)
		x = np.abs(P[:, 0])
		up = 0.535 - 0.05 * np.clip(b + 0.05, 0, 1) + 0.6 * np.maximum(x - 0.05, 0) * smoothstep(-0.09, -0.02, b) - 0.35 * np.clip(-0.045 - b, 0, 0.05)
		edge = np.where(b > self.lip(a), up, 0.555)
		return self.in_face(P) * smoothstep(-0.009, 0.009, a - edge)

	def near_head(self, P):
		"""Head and the top of the neck, by place: no seam where one part of the body passes into the next."""
		return _len(P - self.hp(0, 0.25, -0.02)) < 0.6

	def face_w(self, P):
		return smoothstep(0.0, 0.25, self.head_ab(P)[0]) * self.near_head(P)

	def eye_ring(self, P):
		"""Distance to the nearer eye in its radii."""
		return np.min([_len(P - e["c"]) / e["r"] for e in (self.eyes or self.rims).values()], 0)

	def wrist(self, P):
		"""How far past the wrist a point of the arm lies, studs."""
		Q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		a, b = np.array(self.ARM["foot"]), np.array(self.ARM["tip"])
		return (Q - a) @ unit(b - a)

	def furry(self, P, region, rag=0.0):
		"""1 on fur, 0 on bare skin: shins and feet, hands, beak and the rim of the eye. rag: studs, frays the edge."""
		f = np.where(np.isin(region, ["leg", "foot"]), smoothstep(0.775, 0.8, P[:, 2] + rag), 1.0)
		f = np.where(region == "arm", smoothstep(0.015, -0.01, self.wrist(P) + rag), f)
		near = self.eye_ring(P)
		return f * (1 - self.bill(P)) * np.where(near < 2, smoothstep(1.12, 1.24, near + 3 * rag), 1)

	def flow(self, P, region):
		"""The way the hair lies: from the beak back over the head, down the neck, along body and tail, down the limbs."""
		_, A, _ = self.lie(P, region)
		limb = np.isin(region, ["leg", "arm", "foot"]) & (self.trunk(P) > 0.03)
		D = np.where(limb[:, None], A, -A)
		s, h = self.along(P)
		L = s * self.trunk.L[-1]
		body = (L > self.trunk.length(9)) & ~limb
		D = D + np.where(body, 0.45 * smoothstep(0.6, -0.2, h), 0)[:, None] * np.array((0, 0, -1.0))
		a, b = self.head_ab(P)
		k = smoothstep(-0.02, 0.22, a) * self.near_head(P)
		back = -self.FWD[None] - 0.55 * self.UP[None] * smoothstep(0.05, -0.08, b)[:, None] + np.stack([0.5 * np.sign(P[:, 0]) * smoothstep(0.02, 0.1, np.abs(P[:, 0])), 0 * a, 0 * a], 1) * smoothstep(0.35, 0.5, a)[:, None]
		return unit_rows(mix(D, back, k))

	# -- colours --
	def hue(self, P, N, region, C):
		"""The coat's colour, the same for the skin and for the locks."""
		s, h = self.along(P)
		L = s * self.trunk.L[-1]
		a, b = self.head_ab(P)
		x = np.abs(P[:, 0])
		wob, cloud, fine = fbm(P, 2.3, 3, 1) - 0.5, fbm(P, 3.6, 3, 7) - 0.5, fbm(P, 11, 2, 4) - 0.5
		limb = smoothstep(0.0, 0.12, self.trunk(P)) * smoothstep(0.04, 0.14, x) * smoothstep(self.trunk.length(16.4), self.trunk.length(15.6), L) * smoothstep(self.trunk.length(9), self.trunk.length(10), L)
		inner = N[:, 0] * np.sign(P[:, 0])
		neck = smoothstep(self.trunk.length(15.6), self.trunk.length(17.2), L)
		tail = smoothstep(self.trunk.length(11.2), self.trunk.length(9.2), L)
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], np.clip(smoothstep(-0.1, 0.9, h + 0.9 * wob) * (1 - limb) * (1 - 0.35 * neck) + 0.55 * smoothstep(0.05, 0.3, cloud), 0, 1) * (1 - 0.6 * tail))
		col = mix(col, C["light"], 0.4 * smoothstep(0.04, 0.28, -cloud + 0.4 * fine))
		# Pale below, up to the whole front of the neck.
		edge = -0.5 + 0.55 * neck
		col = mix(col, C["belly"], 0.92 * smoothstep(edge + 0.3, edge - 0.3, h + 0.6 * wob + 0.3 * fine) * (1 - limb) * (1 - 0.75 * tail))
		col = mix(col, C["pale"], 0.75 * neck * smoothstep(-0.1, -0.75, h + 0.4 * wob))
		col = mix(col, C["belly"], 0.7 * limb * smoothstep(0.25, -0.6, inner + 0.4 * fine))
		col = mix(col, C["light"], 0.35 * limb * smoothstep(1.5, 1.0, P[:, 2] + 0.2 * wob))
		# Soft rings round the tail, a white stretch and a black tuft at its end.
		at = L + 0.16 * wob + 0.05 * fine
		wave = smoothstep(-0.8, 0.8, np.sin(TAU * (at - 1.32) / 0.66))
		rings = mix(np.tile(C["light"], (len(P), 1)), C["ring"], 0.12 + 0.8 * wave)
		rings = mix(rings, C["pale"], smoothstep(1.44, 1.24, at) * smoothstep(0.58, 0.72, at))
		rings = mix(rings, C["dark"], 0.65 * smoothstep(1.2, 1.36, at) * smoothstep(1.7, 1.46, at))
		rings = mix(rings, C["tuft"], smoothstep(0.76, 0.62, at))
		col = mix(col, rings * (1 + 0.25 * cloud)[:, None], tail)
		# The head: brown crown, a pale arch over the eye, a dark line behind it, a warm spot before it, white cheeks and throat.
		m = np.nonzero(self.near_head(P) & (a > -0.03))[0]
		if len(m):
			a, b, x = a[m], b[m], x[m]
			on = smoothstep(-0.02, 0.2, a)
			ea, eb = self.EYE_AT
			u, v = a - ea, b - eb
			r = np.hypot(u, v)
			side = smoothstep(0.05, 0.09, x)
			f = mix(np.tile(C["hide"], (len(m), 1)), C["back"], 0.6 * smoothstep(0.06, 0.18, b) * smoothstep(0.6, 0.3, a) + 0.8 * cloud[m].clip(0, 1))
			low = np.interp(a, (0, 0.12, 0.25, 0.36, 0.46, 0.56), (-0.02, 0.0, 0.0, -0.015, -0.04, -0.05))
			f = mix(f, C["pale"], 0.96 * smoothstep(low + 0.025, low - 0.03, b + 0.12 * fine[m]))
			arch = smoothstep(0.028, 0.006, np.abs(r - 0.108)) * smoothstep(-0.02, 0.05, v + 0.25 * np.abs(u))
			arch = np.maximum(arch, smoothstep(0.03, 0.01, np.abs(v + 0.02 - 0.35 * (u + 0.1))) * smoothstep(-0.2, -0.12, u) * smoothstep(-0.07, -0.1, u) * 0.7)
			f = mix(f, C["pale"], 0.72 * arch * side)
			f = mix(f, C["warm"], 0.75 * smoothstep(1.25, 0.5, np.hypot((a - 0.505) / 0.045, (b + 0.012) / 0.05)))
			line = smoothstep(0.02, 0.006, np.abs(v + 0.018 + 0.12 * (u + 0.1)) + 0.05 * np.clip(-u - 0.1, 0, 1)) * smoothstep(-0.24, -0.17, u) * smoothstep(-0.06, -0.09, u)
			f = mix(f, C["dark"], 0.72 * line * side)
			f = mix(f, C["dark"], 0.5 * smoothstep(0.09, 0.08, r) * side)
			col[m] = mix(col[m], f, on)
		return np.clip(col * (1 + 0.14 * wob)[:, None], 0, 1)

	def hairs(self, P, N, region):
		"""(single hairs, wisps, fray): painted hair along the way it lies, short and thick on the face."""
		def f():
			T = S.along(self.flow(P, region), N)
			bend = S.noise(P, 3.2, 5)[:, None] - 0.5
			T = S.along(T + 0.7 * bend * np.cross(N, T), N)
			face = self.face_w(P)
			both = lambda f0, l0, f1, l1, seed: (1 - face) * S.strands(P, T, f1, l1, seed, 2 * round(f1 * l1) + 1) + face * S.strands(P, T, f0, l0, seed, 2 * round(f0 * l0) + 1)
			one, wisp = both(170, 0.05, 90, 0.1, 1), both(75, 0.075, 34, 0.17, 3)
			return one, wisp, (0.05 - 0.04 * face) * (both(110, 0.05, 40, 0.1, 8) - 0.5)
		return self.once("hairs", P, f)

	def pattern(self, P, N, region, C):
		a, b = self.head_ab(P)
		_, _, rag = self.hairs(P, N, region)
		T = S.along(self.flow(P, region), N)
		col = self.hue(P + 1.4 * T * rag[:, None], N, region, C)
		horn = C["beak"] * (1 + 0.25 * (noise3(np.stack([P[:, 0] * 14, a * 6, b * 40], 1)) - 0.5) - 0.3 * smoothstep(0.045, 0.0, np.abs(b - self.lip(a))) + 0.35 * smoothstep(0.035, 0.0, np.abs(P[:, 0])) * smoothstep(-0.08, -0.03, b))[:, None]
		skin = np.tile(C["bare"], (len(P), 1)) * (1 + 0.3 * smoothstep(0.2, 0.9, N[:, 2]))[:, None]
		skin = mix(skin, C["lid"], 1.0 * np.isin(region, ["head", "jaw"]))
		return mix(mix(skin, horn, self.bill(P)), col, self.furry(P, region, rag))

	def smooth_skin(self, P, region):
		return (1 - 0.92 * self.bill(P)) * (0.1 + 0.9 * smoothstep(2.0, 2.4, self.eye_ring(P)))

	def hide(self, P, N, region, C, col):
		"""Hair where there is fur; on shins, feet and hands the scales of a bird, in broad plates down the front."""
		one, wisp, rag = self.hairs(P, N, region)
		fur = self.furry(P, region, rag)
		bare = super().hide(P, N, region, C, col)
		U, _, _ = self.lie(P, region)
		foot = np.isin(region, ["leg", "foot"])
		plate = np.abs((U / 0.05) % 1 - 0.5) * 2 * foot * smoothstep(0.1, 0.6, np.maximum(N[:, 1], N[:, 2] * (P[:, 2] < 0.16)))
		bare = bare * (1 - 0.5 * smoothstep(0.7, 0.97, plate) + 0.14 * smoothstep(0.6, 0.0, plate) * (plate > 0))[:, None]
		bright = 1 - 0.55 * smoothstep(0.4, 0.8, col.mean(1))  # white fur has little contrast, or it looks grey
		shade = 0.42 * (wisp - 0.55) + (0.72 - 0.1 * self.face_w(P)) * (one - 0.5)
		hair = col * ((1 - 0.26 * bright * (1 - wisp) ** 1.5) * (1 + 0.7 * bright * shade))[:, None]
		return np.clip(mix(bare, hair, fur), 0, 1)

	def occlusion(self, P, N, reach=(0.02, 0.05, 0.12)):
		"""Half as dark on the face, where the shade under the brows would read as smudges."""
		return super().occlusion(P, N, reach) * (1 - 0.6 * self.in_face(P))

	def paint(self, P, N, region, variant):
		"""Only the seam between lid and ball is dark, and the mouth is a crisp line that thins out to its corner."""
		eyes, self.eyes, self.LIP = self.eyes, {}, [(9, 0)]  # nor the base's soft lip line
		self.rims = eyes
		col = super().paint(P, N, region, variant)
		self.eyes = eyes
		del self.LIP
		a, b = self.head_ab(P)
		gap = np.abs(b - self.lip(a))
		lips = smoothstep(self.LIP[0][0] - 0.004, self.LIP[0][0] + 0.05, a) * self.in_face(P)
		col = mix(col, self.COATS[variant]["dark"] * 0.5, 0.88 * lips * smoothstep(0.0095, 0.005, gap))
		for e in eyes.values():
			col = mix(col, self.COATS[variant]["dark"] * 0.7, 0.6 * smoothstep(1.05, 0.99, _len(P - e["c"]) / e["r"]) * self.in_face(P))
		return col

	def paint_all(self, raster, variant):
		"""The lids wear the bare skin round them, the eye is dark and calm; then a patch of hair for every lock."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S_ = raster
		C = self.COATS[variant]
		a, _ = self.head_ab(P[M])
		throat = (K[M] == MOUTH) * smoothstep(0.03, 0.012, a - self.LIP[0][0])
		img[M] = mix(img[M], rgb(76, 27, 34), throat)  # the back wall is flesh from top to bottom
		for e in self.eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S_ == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			edge = np.where(K[lid] == Z.LID_UP, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)
			c = np.tile(C["lid"], (len(q), 1)) * (1 + 0.25 * (S.noise(P[lid], 60, 2) - 0.5) + 0.12 * smoothstep(4, 10, edge) * smoothstep(20, 12, edge) - 0.3 * smoothstep(4, 0, np.abs(edge - 22)))[:, None]
			corner = np.abs(q @ e["s"]) / np.maximum(_len(q), 1e-9)
			img[lid] = mix(c, C["dark"] * 0.5, 0.9 * smoothstep(7, 4, edge) * smoothstep(0.86, 0.7, corner))
			ball = M & (K == Z.EYE) & (S_ == e["sx"])
			q = unit_rows(P[ball] - e["c"])
			x, y = np.degrees(q @ e["s"]), np.degrees(q @ e["u"])
			ang = np.degrees(np.arccos(np.clip(q @ e["f"], -1, 1)))
			turn = np.arctan2(y, x)
			rays = 0.5 + 0.25 * np.sin(23 * turn + 1.3) + 0.25 * np.sin(37 * turn)
			iris = C["iris"] * ((0.62 + 0.3 * rays) * (0.7 + 0.5 * smoothstep(14, -24, y)) * (1 - 0.6 * smoothstep(0.7, 1.0, ang / self.IRIS)))[:, None]
			c = mix(iris, rgb(20, 15, 15), smoothstep(self.IRIS - 2, self.IRIS + 2, ang))
			c = mix(c, rgb(14, 11, 12), smoothstep(self.PUPIL + 1.5, self.PUPIL - 1.5, ang))
			front = np.sign(e["s"][1]) * x
			img[ball] = mix(c, rgb(244, 244, 240), 0.95 * smoothstep(6.0, 4.4, np.hypot(front - 9, y - 12)))
		img = Z.dilate(np.where(M[..., None], img, 0), M)
		return self.paint_locks(img, variant) if self.LOCKS else img

	# -- the locks --
	def unwrap(self, ob):
		super().unwrap(ob)
		if not self.LOCKS:
			return
		for d in ob.data.uv_layers.active.data:
			d.uv = d.uv * self.SKIN
		R, n, best = self.TEX_RES, self.LOCKS, (0,)
		s = int(R * self.SKIN) + 3
		for down in range(2, 16):  # rows in the strip across the top
			ch = (R - s) // down
			for cw in range(4, 40):
				top = [(i * cw, R - (j + 1) * ch) for j in range(down) for i in range(R // cw)]
				side = [(R - (i + 1) * cw, j * ch) for j in range((R - down * ch) // ch) for i in range((R - s) // cw)]
				good = cw * ch * min(1, 3.4 * cw / ch)
				if len(top + side) >= n and good > best[0]:
					best = good, cw, ch, (top + side)[:n]
		_, self.cw, self.ch, self.cell_at = best

	def lock_size(self, P, N, region):
		"""Length of the lock that grows at each point, studs; 0 for none."""
		s, h = self.along(P)
		L = s * self.trunk.L[-1]
		a, b = self.head_ab(P)
		T = self.trunk
		head = np.isin(region, ["head", "jaw"])
		out = np.interp(L, [0, 0.6, 1.4, T.length(8), T.length(11), T.length(14), T.length(16), T.length(18), T.length(20)], [0.3, 0.27, 0.23, 0.22, 0.2, 0.18, 0.17, 0.12, 0.09])
		out = out * np.where(region == "torso", 1 + 0.25 * smoothstep(-0.4, -0.9, h) * (L > T.length(12)), 1)
		out = np.where(np.isin(region, ["leg", "foot"]), 0.13 + 0.06 * smoothstep(1.0, 1.6, P[:, 2]), out)
		out = np.where(region == "arm", 0.095, out)
		out = np.where(head, 0.07 * smoothstep(0.28, 0.0, a) + 0.016, out)
		ok = (self.furry(P, region) > 0.99) & (self.sdf(P + N * 0.04) > 0.008)
		ok &= ~(head & (a > 0.2))  # the face wears painted hair only
		ok &= self.eye_ring(P) > 2.0
		return np.where(ok, out, 0)

	def comb(self, me):
		"""Roots spread evenly, closer where the hair is short; each lock follows the skin and lifts off towards its tip."""
		rng = np.random.default_rng(8)
		me.calc_loop_triangles()
		body = self.kind == Z.BODY
		tris = np.array([t.vertices[:] for t in me.loop_triangles if body[list(t.vertices)].all()])
		co, vn = np.array([v.co[:] for v in me.vertices]), np.array([v.normal[:] for v in me.vertices])
		A, B, C = (co[tris[:, i]] for i in range(3))
		area = _len(np.cross(B - A, C - A))
		pick = rng.choice(len(tris), 60000, p=area / area.sum())
		u, v = np.sqrt(rng.random(len(pick))), rng.random(len(pick))
		bary = np.stack([1 - u, u * (1 - v), u * v], 1)
		P, N = (co[tris[pick]] * bary[..., None]).sum(1), unit_rows((vn[tris[pick]] * bary[..., None]).sum(1))
		L = self.lock_size(P, N, self.regions(P))
		k = L > 0
		P, N, L, pick, bary = P[k], N[k], L[k], pick[k], bary[k]
		W = 0.004 + 0.075 * L
		lo, hi = 0.2, 2.5
		for _ in range(9):  # as close together as the number of locks allows
			g = (lo + hi) / 2
			k = fur_locks._scatter(np.random.default_rng(4), P, g * np.sqrt(L * W))
			lo, hi = (g, hi) if len(k) > self.LOCKS else (lo, g)
		k = fur_locks._scatter(np.random.default_rng(4), P, hi * np.sqrt(L * W))[:self.LOCKS]
		P, N, L, W, pick, bary = P[k], N[k], L[k], W[k], pick[k], bary[k]
		n, region = len(P), self.regions(P)
		s = self.along(P)[0] * self.trunk.L[-1]
		rand = lambda a, b: rng.uniform(a, b, n)
		L, W = L * rand(0.75, 1.25), W * rand(0.85, 1.2)
		tail = smoothstep(self.trunk.length(11), self.trunk.length(8), s)
		lift = L * (np.where(np.isin(region, ["head", "jaw", "arm"]), rand(0.03, 0.09), rand(0.1, 0.22)) + tail * rand(0.04, 0.16))
		turn = np.radians(rand(-13, 13))[:, None]

		def normal(p):
			return unit_rows(np.stack([self.sdf(p + e) - self.sdf(p - e) for e in np.eye(3) * 0.012], 1))
		p, pts, nrm = P, [P], [N]
		for share, rise in ((0.45, 0.5), (0.55, 1.0)):
			g = nrm[-1]
			f = self.flow(p, region)
			f = unit_rows(f - np.sum(f * g, 1)[:, None] * g)
			f = f * np.cos(turn) + np.cross(g, f) * np.sin(turn)
			p = p + f * (share * L)[:, None]
			end = s < 0.35  # the tuft runs out past the end of the tail
			for _ in range(3):
				off = self.sdf(p) - (lift * rise + 0.01)
				p = p - normal(p) * (off * np.where(off > 0, np.where(end, 0.1, 0.8), 1))[:, None]
			p[:, 2] = np.maximum(p[:, 2], 0.3)
			pts.append(p)
			nrm.append(normal(p))
		self.hair = dict(p=np.stack(pts, 1), g=np.stack(nrm, 1), w=W, region=region, n=n, tri=tris[pick], bary=bary)
		print(f"{self.SPECIES}: {n} locks of hair, patches of {self.cw} x {self.ch} texels", flush=True)

	def rasterize(self, ob, res):
		raster = super().rasterize(ob, res)
		if self.LOCKS:
			self.comb(ob.data)
		return raster

	def paint_locks(self, img, variant):
		"""Every lock has the coat's colour where it grows, darker at the root, light at the tip, with single hairs along it."""
		C, H, rng = self.COATS[variant], self.hair, np.random.default_rng(12)
		n, cw, ch = H["n"], self.cw, self.ch
		root, N, reg = H["p"][:, 0], H["g"][:, 0], H["region"]
		rag = self.flow(root, reg) * rng.normal(0, 0.035, (n, 1))
		c0 = self.hue(root + rag, N, reg, C)
		c1 = self.hue(root + 0.6 * (H["p"][:, 2] - root) + rag, N, reg, C)
		occ = super().occlusion(root, N, (0.08, 0.2))
		tone = np.exp(rng.normal(0, 0.06, n)) * (1 - 0.28 * occ) * (0.97 + 0.07 * smoothstep(-0.2, 0.9, N[:, 2]) - 0.07 * smoothstep(0.0, -0.8, N[:, 2]))
		u, v = (np.arange(cw) + 0.5) / cw, (np.arange(ch) + 0.5) / ch
		for i in range(n):
			hair = rng.normal(0, 1, cw)
			wander = 0.1 * hair[None] + 0.025 * rng.normal(0, 1, (ch, cw))
			bright = 1 - 0.55 * smoothstep(0.4, 0.8, c0[i].mean())
			c = mix(np.tile(c0[i], (ch, cw, 1)), c1[i], np.repeat(smoothstep(0.2, 0.9, v)[:, None], cw, 1))
			k = (0.8 + 0.16 * smoothstep(0.0, 0.45, v) + 0.1 * smoothstep(0.5, 1, v))[:, None] * (1 + wander)
			c = c * (k ** bright * tone[i])[..., None]
			c = mix(c, np.minimum(c * 1.08 + 0.015, 1), smoothstep(0.4, 0.85, v[:, None] + 0.15 * hair[None]))
			X, Y = self.cell_at[i]
			img[Y:Y + ch, X:X + cw] = np.clip(c, 0, 1)
		return img

	def build(self, variants, tex_dir, res=None):
		super().build(variants, tex_dir, res)
		self.bald = self.ob.data.copy()  # the checks look at the skin alone
		if self.LOCKS:
			self.plant()

	def plant(self):
		"""Adds the locks to the finished, skinned mesh: each moves with the skin at its root."""
		H, me = self.hair, self.ob.data
		p, g, W, n = H["p"], H["g"], H["w"][:, None], H["n"]
		s1 = unit_rows(np.cross(p[:, 2] - p[:, 1], g[:, 1]))
		V = np.stack([p[:, 0] - g[:, 0] * 0.008, p[:, 1] - s1 * W, p[:, 1] + s1 * W, p[:, 2]], 1)
		F = np.array([(0, 2, 1), (1, 2, 3)])
		if np.einsum("ij,ij->i", np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), g[:, 0]).sum() > 0:
			F = F[:, ::-1]
		lit = np.stack([g[:, 0], unit_rows(g[:, 0] + g[:, 1] - 0.1 * s1), unit_rows(g[:, 0] + g[:, 1] + 0.1 * s1), unit_rows(g[:, 1] + g[:, 2])], 1)  # nearly like the skin, so that they melt into it
		U = np.array([(0.5, 0), (0, 0.45), (1, 0.45), (0.5, 1)])
		uv = (np.array(self.cell_at[:n], float)[:, None] + 0.8 + U[None] * (np.array((self.cw, self.ch)) - 1.6)) / self.TEX_RES
		G = np.zeros((len(me.vertices), len(self.ob.vertex_groups)))
		for v in me.vertices:
			for q in v.groups:
				G[v.index, q.group] = q.weight
		Wt = np.einsum("ij,ijk->ik", H["bary"], G[H["tri"]])
		keep = np.zeros_like(Wt, bool)
		np.put_along_axis(keep, np.argsort(-Wt, 1)[:, :4], True, 1)
		Wt = np.where(keep & (Wt > 0.02), Wt, 0)
		Wt /= Wt.sum(1, keepdims=True)
		vn = [tuple(v.normal) for v in me.vertices]
		bm = bmesh.new()
		bm.from_mesh(me)
		layer, deform = bm.loops.layers.uv.active, bm.verts.layers.deform.verify()
		for i in range(n):
			vs = [bm.verts.new(q) for q in V[i]]
			for x in vs:
				for b in np.nonzero(Wt[i])[0]:
					x[deform][int(b)] = float(Wt[i, b])
			for t in F:
				face = bm.faces.new([vs[j] for j in t])
				face.smooth = True
				for loop, j in zip(face.loops, t):
					loop[layer].uv = uv[i, j]
		bm.to_mesh(me)
		bm.free()
		me.normals_split_custom_set_from_vertices(vn + [tuple(q) for q in lit.reshape(-1, 3)])
		me.calc_loop_triangles()
		print(f"with fur: {len(me.loop_triangles)} triangles", flush=True)

	def load(self, path, loc, yaw):
		"""In pictures the hair is seen from outside only, as in the game."""
		out = super().load(path, loc, yaw)
		for m in bpy.data.materials:
			if m.use_nodes and m.use_backface_culling:
				fur_locks.cull(m)
		return out

	# -- motion --
	def uncurl(self, A, k):
		"""Stretches the tail: 1 lays it straight back from the hips."""
		if "curl" not in self.memo:
			T = self.trunk
			way = [unit(-np.array([np.interp(T.length(c - 0.6), T.L, T.T[:, i]) for i in (0, 1)])) for c in (self.TAIL_CUTS[0], *self.TAIL_CUTS)]
			ang = np.unwrap([math.atan2(w[1], -w[0]) for w in way])
			self.memo["curl"] = np.degrees(np.diff(ang))
		for i, d in enumerate(self.memo["curl"]):
			A[f"Tail{i + 1}"][0] += k * d

	def act(self, A, T, clip, t, f):
		wave = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Idle":  # a quick dip of the head at each look; the curl breathes
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -8), (18, 0), (46, 0), (49, -9), (53, 0), (72, 0)])
			self.uncurl(A, 0.05 * wave(1))
		elif clip == "Walk":
			self.uncurl(A, 0.22 + 0.03 * wave(2))
		elif clip == "Run":
			self.uncurl(A, 0.72 + 0.03 * wave(2))
		elif clip == "Flee":
			self.uncurl(A, 0.86)
		elif clip == "Graze":
			self.uncurl(A, 0.45 + 0.04 * wave(1))
		elif clip == "Startle":
			self.uncurl(A, spline(f, [(0, 0), (5, -0.08), (12, 0.45), (18, 0.2), (24, 0.3), (33, 0)]))
		elif clip == "Struggle":
			self.uncurl(A, 0.4 + 0.1 * wave(1, 0.2))
		elif clip == "Exhausted":
			self.uncurl(A, 0.8 + 0.02 * wave(1))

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
		furred, self.ob.data = self.ob.data, self.bald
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
		self.ob.data = furred
		return bad


if __name__ == "__main__":
	main(Leaellynasaura)
