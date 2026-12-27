"""Farmerville Compsognathus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/compsognathus.py --preview     # options in zone6_common.py and dino_common.py

A small, slender two-legged hunter, bigger than life: 4.4 studs long, more than half of it a thin whip of a tail held
level, hips at 1.3, the crown at 2. A long S of a neck, a low pointed head with a large eye far back, long bird's legs with
short thighs, short arms with two clawed fingers and a tiny third. Fine down is painted along the flow of the body; snout,
shins, feet and hands are bare. The tail is ringed, like that of its relative Sinosauropteryx.

Clips (24 fps): Idle 72 (a bird's snapping looks), Walk 20, Run 12, Graze 96 (pecks at something on the ground), Startle 33,
Flee 10, Struggle 24, Exhausted 72, Squint 48.
"""

from dino_common import (SIDES, TAU, Dino, Z, _len, bands, fbm, flat_cone, main, math, mix, noise3, np, rgb, smoothstep, spline, two_legs, unit)


class Compsognathus(Dino):
	SPECIES = "Compsognathus"
	VARIANTS = ["Chestnut", "Olive", "Slate", "Sandy"]
	SIZE = ((0.35, 0.8), (4.2, 4.7), (1.9, 2.15))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-2.62, 1.37, 0.016, 0.016, 0.016), (-2.0, 1.335, 0.028, 0.03, 0.03), (-1.4, 1.32, 0.044, 0.05, 0.052),
		(-0.88, 1.325, 0.066, 0.076, 0.088), (-0.46, 1.345, 0.1, 0.11, 0.145), (-0.1, 1.365, 0.14, 0.128, 0.205),
		(0.22, 1.365, 0.155, 0.128, 0.215), (0.52, 1.37, 0.138, 0.125, 0.2), (0.76, 1.43, 0.095, 0.1, 0.145),
		(0.95, 1.56, 0.072, 0.078, 0.092), (1.08, 1.72, 0.059, 0.062, 0.068), (1.2, 1.845, 0.055, 0.056, 0.062), (1.32, 1.89, 0.052, 0.048, 0.056)]
	TAIL_CUTS = (4.3, 3.5, 2.8, 2.1, 1.4, 0.7)
	FORE_CUTS = (5.6, 6.6, 7.8, 8.8, 9.8, 11.2)
	RIBS = (5.4, 7.6)
	HIND = dict(x=0.125, top=(-0.08, 1.275), knee=(0.2, 0.98), ankle=(-0.2, 0.5), ball=(0.0, 0.055), ground=0.1, toe=0.12, soft=(0.07, 0.04, 0.03, 0.02))
	ARM = dict(top=(0.115, 0.6, 1.27), joint=(0.15, 0.49, 1.07), foot=(0.135, 0.68, 1.0), tip=(0.125, 0.8, 0.95), soft=0.03)
	HEAD_AT, TILT, HEAD_LONG = (1.3, 1.885), 9, 0.55
	LIP = [(0.17, -0.052), (0.25, -0.05), (0.38, -0.036), (0.5, -0.04), (0.62, -0.046)]
	JAW_AT = (0.05, -0.045)
	MOUTH_DEPTH, MOUTH_INSET = (0.026, 0.016), 0.07
	GAPE = 24
	NOSTRILS = (0.024, 0.475, -0.004, 0.017, 0.0075, 15)
	VOXEL = 0.012
	LO, HI = (-0.55, -2.75, -0.06), (0.55, 1.98, 2.12)
	TOE, HEEL, SOLE = 0.26, -0.12, 0.4
	SNOUT_Y, SNOUT_MAX = 1.7, 0.1
	MEAL = 0.02
	EYE = dict(r=0.043, sink=0.78, origin=(0.005, 1.3 + 0.215 * math.cos(math.radians(9)), 1.885 + 0.032 - 0.215 * math.sin(math.radians(9))), aim=(1, 0.05, 0.1), gaze=(0.93, 0.33, 0.05))
	HEAD_LOOK = (0, 0.06, -0.03, 0.62)
	NECK = dict(at=(0, 1.02, 1.64), axis=(0, 0.6, 0.8), reach=0.3)
	GAIT = two_legs(1.3, walk=(20, 0.6, 0.72, 0.1), run=(12, 0.36, 0.8, 0.18), flee=(10, 0.3, 0.9, 0.2), track=0.03)
	NET = (0.05, 0.1)
	WRINKLES = 0.16
	FOLD_X = 0.03
	TRIS = 4750
	FACE_DETAIL = 0.5
	TEX_RES = 1024
	CLAW = rgb(58, 50, 44)
	COATS = {
		"Chestnut": dict(hide=rgb(156, 98, 56), back=rgb(98, 58, 36), belly=rgb(228, 206, 168), pale=rgb(226, 200, 158), ring=rgb(104, 60, 36), mask=rgb(74, 40, 28),
			bare=rgb(150, 112, 78), dark=rgb(48, 30, 24), lid=rgb(150, 98, 62), iris=rgb(196, 124, 42), claw=CLAW),
		"Olive": dict(hide=rgb(118, 118, 66), back=rgb(66, 72, 40), belly=rgb(202, 194, 146), pale=rgb(168, 162, 100), ring=rgb(54, 58, 36), mask=rgb(48, 50, 34),
			bare=rgb(120, 114, 74), dark=rgb(34, 36, 24), lid=rgb(128, 126, 78), iris=rgb(214, 156, 50), claw=CLAW),
		"Slate": dict(hide=rgb(116, 116, 117), back=rgb(58, 58, 61), belly=rgb(214, 211, 204), pale=rgb(200, 199, 196), ring=rgb(50, 50, 53), mask=rgb(42, 42, 45),
			bare=rgb(100, 97, 94), dark=rgb(30, 30, 33), lid=rgb(126, 125, 125), iris=rgb(206, 120, 44), claw=CLAW),
		"Sandy": dict(hide=rgb(214, 178, 120), back=rgb(172, 126, 76), belly=rgb(244, 232, 204), pale=rgb(238, 218, 176), ring=rgb(150, 100, 58), mask=rgb(128, 84, 52),
			bare=rgb(196, 158, 116), dark=rgb(82, 56, 38), lid=rgb(202, 164, 114), iris=rgb(176, 104, 40), claw=CLAW),
	}
	M = dict(look=26, quick=True, sway=0.015, tail=3.5, breath=0.8,
		walk=dict(bob=0.018, roll=1.6, yaw=3.5, sway=0.015, neck=0, pump=5, tail=4),
		run=dict(bob=0.035, roll=1.5, yaw=4, sway=0.0, pitch=-3, neck=-10, pump=4, tail=4, lift=-2),
		flee=dict(bob=0.04, roll=1.5, yaw=4, sway=0.0, pitch=-6, neck=-20, pump=4, tail=5, lift=-4),
		graze=dict(hips=-30, chest=-6, neck=-60, head=24, crouch=0.16, bites=4, up=0.12),
		startle=dict(jump=0.24, crouch=0.09, pitch=9, neck=12, jaw=0.8))

	# -- anatomy --
	def shape(self):
		self.hind_leg((0.158, 0.082), 0.082, (0.058, 0.031), (0.035, 0.032), flat=0.62, k=0.13, lean=0.05)
		self.arm_parts((0.056, 0.032), (0.035, 0.022), k=0.07)
		self.toes("B", [(-24, 0.2), (0, 0.27), (24, 0.2)], (0.032, 0.021), k=0.02, claw=(0.065, 0.015))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			# The bulge of the ankle, and the rump muscle that runs from the thigh into the tail.
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.205, 0.505), (0.033, 0.04, 0.045)), 0.03, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.06, -0.14, 1.27), (sx * 0.05, -0.55, 1.3), 0.125, 0.07, 0.75), 0.12, self.axis_w, "torso")
			# The breast muscle over the shoulder.
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.085, 0.6, 1.3), (0.055, 0.13, 0.11), Z.rot_x(-25)), 0.08, self.axis_w, "torso")
			# The palm; its fingers are pieces.
			a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
			self.add("palm" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, a + 0.38 * (b - a), 0.022, 0.024), 0.02, self.arm_w(s), "arm")
			self.fingers(s, a + 0.38 * (b - a), unit(b - a))
		self.head("skull", (0, 0.14, 0.012), (0.074, 0.15, 0.078), k=0.06)
		self.head_cone("snout", (0, 0.24, 0.004), (0, 0.535, -0.024), 0.062, 0.024, k=0.05, squash=(0.86, 1.0))
		self.head("brow", (0.043, 0.228, 0.064), (0.024, 0.1, 0.015), k=0.045, rot=-10, pair=True)
		self.head("cheek", (0.036, 0.12, -0.03), (0.034, 0.09, 0.05), k=0.04, pair=True)
		self.head_cone("jaw", (0, 0.08, -0.062), (0, 0.514, -0.059), 0.034, 0.016, k=0.018, region="jaw", squash=(1.15, 1.0))

	def fingers(self, s, at, along):
		"""Two long fingers and a tiny third on the outer side, each with a hooked claw, side by side in the plane of the palm."""
		sx = SIDES[s]
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		for i, (long, off, r) in enumerate(((0.1, 0.01, 0.0115), (0.125, -0.006, 0.0115), (0.06, -0.017, 0.008))):
			root = at - along * 0.022 - down * off + np.array([sx * 0.004 * (i - 1), 0, 0])
			spread = unit(along - down * off * 7)
			pts = [root + spread * long * t + down * 0.22 * long * t * t for t in (0, 0.4, 0.75, 1.0, 1.12)]
			self.spike(f"finger{s}{i}", pts, (r * 0.6, r, r * 0.92, r * 0.8), f"LegF{s}_Hoof", self.bare, n=6)
			self.claw(f"clawF{s}{i}", pts[3], unit(pts[3] - pts[2]) + down * 0.2, 0.3 * long + 0.014, r * 0.75, f"LegF{s}_Hoof", droop=0.7, n=5)

	def bare(self, P, N, C):
		"""Colour of the scaly skin on fingers."""
		return C["bare"] * (0.76 + 0.16 * smoothstep(-0.6, 0.8, N[:, 2]))[:, None]

	def extras(self):
		up = lambda q: 0.017 * (1 - 0.35 * q)
		self.teeth(True, [0.3, 0.45, 0.59, 0.72, 0.82, 0.91], up, 0.0042, inset=0.006, lean=0.25, n=4)
		self.teeth(False, [0.38, 0.53, 0.66, 0.78, 0.89], 0.011, 0.0036, inset=0.0115, lean=0.2, n=4)
		self.tongue(0.22, 0.44, 0.02)

	def detail(self, P):
		"""Face, feet and tail tip keep their triangles; they are thin."""
		d = super().detail(P)
		feet = smoothstep(0.16, 0.08, P[:, 2])
		return np.minimum(d, 1 - 0.55 * feet)

	# -- coat --
	def down(self, P, region):
		"""Where the skin wears down, 0..1."""
		a, _ = self.head_ab(P)
		edge = 0.05 * (fbm(P, 14, 2, 4) - 0.5)
		d = np.where(np.isin(region, ["head", "jaw"]), smoothstep(0.3, 0.12, a + edge), 1.0)
		d = np.where(region == "leg", smoothstep(0.62, 0.84, P[:, 2] + 2 * edge), d)
		d = np.where(region == "arm", smoothstep(1.0, 1.14, P[:, 2] + edge), d)
		return np.where(region == "foot", 0.0, d)

	def limbness(self, P, region):
		"""0 where a limb still lies in the trunk's own skin, 1 where it stands free: limb and flank share their colours."""
		limb = np.isin(region, ["leg", "arm", "foot"])
		return self.once("limb", P, lambda: smoothstep(-0.01, 0.075, self.trunk(P)) * (limb | (region == "torso") & (np.abs(P[:, 0]) > 0.08)))

	def strands(self, P, N, region):
		"""Light and dark filaments, combed from the snout to the tail and down the legs."""
		T = self.trunk
		s = T.coords(P)[0]
		t = np.stack([np.zeros(len(P)), -np.interp(s, T.L, T.T[:, 0]), -np.interp(s, T.L, T.T[:, 1])], 1)
		t[:, 2] -= 0.22
		t = mix(t, np.array([0, -0.45, -1.0]), self.limbness(P, region))
		return 0.6 * Z.fur_strands(P, N, t, 0.012, 0.13, 9) + 0.4 * Z.fur_strands(P + 3, N, t, 0.024, 0.2, 9)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		down = self.once("down", P, lambda: self.down(P, region))
		fur = self.once("fur", P, lambda: self.strands(P, N, region))
		wob = self.once("wob", P, lambda: fbm(P, 3.2, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		trunk = np.isin(region, ["torso", "head", "jaw"])
		face = np.isin(region, ["head", "jaw"]) & self.in_face(P)
		ragged = 0.18 * fur * down  # the filaments make every edge of the pattern a little ragged
		n = len(P)
		col = np.tile(C["hide"], (n, 1))
		k = smoothstep(-0.03, 0.14, a) * (np.isin(region, ["head", "jaw"]) | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.01) / 0.075  # the shading runs on from the neck to the head without a seam
		limb = self.limbness(P, region)
		up = smoothstep(0.05, 0.85, hh + 0.7 * wob + ragged) * (1 - limb) + 0.35 * smoothstep(-0.1, 0.8, N[:, 2]) * limb
		inner = N[:, 0] * np.sign(P[:, 0])
		low = smoothstep(-0.2, -0.75, hh + 0.5 * wob + ragged) * (1 - limb) + 0.75 * smoothstep(0.35, -0.7, inner + ragged) * limb
		col = mix(col, C["back"], up)
		col = mix(col, C["belly"], low)
		# Rings on the tail: they start faint behind the hips, on the back only, and close round it further out.
		L = s * self.trunk.L[-1]
		tail = trunk * (1 - limb) * smoothstep(2.35, 1.35, L + 0.3 * np.clip(-h, -1, 1) + 0.06 * fur)
		ring = bands(L + 0.05 * wob + 0.018 * fur, 0.27, 0.46, 0.2)
		col = mix(col, mix(np.tile(C["pale"], (n, 1)), C["ring"], ring), 0.92 * tail)
		# A dark mask through the eye, pale lips and throat.
		mask = np.exp(-((b - 0.03 - 0.1 * (a - 0.2)) / 0.03) ** 2) * smoothstep(0.46, 0.3, a) * smoothstep(0.0, 0.1, a) * face
		col = mix(col, C["mask"], 0.75 * mask)
		# Bare skin of shins, feet and hands.
		col = mix(col, C["bare"], np.where(np.isin(region, ["leg", "foot", "arm"]), 0.85 * (1 - down), 0))
		col = mix(col, C["mask"], 0.4 * smoothstep(0.5, 0.05, P[:, 2]) * np.isin(region, ["leg", "foot"]))
		dense = np.where(trunk, 0.6 + 0.4 * smoothstep(-0.5, 0.6, h), 0.75) * down
		col = col * (1 + 0.36 * dense * fur + 0.12 * wob)[:, None]
		return col

	def smooth_skin(self, P, region):
		return 1 - 0.85 * self.once("down", P, lambda: self.down(P, region))

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Idle":  # a quick dip of the head at each look, and once a low chirp
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -9), (18, 0), (46, 0), (49, -11), (53, 0), (72, 0)])
			A["Jaw"][0] = -7 * spline(f, [(0, 0), (31, 0), (33, 1), (35, 0.2), (37, 1), (40, 0), (72, 0)])
		elif clip == "Graze":  # shakes each morsel before it swallows; the tail keeps nearer to level
			u = (t * self.M["graze"]["bites"]) % 1.0
			A["Head"][1] += 11 * spline(u, [(0, 0), (0.5, 0), (0.6, 1), (0.7, -1), (0.8, 0.6), (0.9, 0), (1, 0)])
			A["Tail1"][0] += 5
			A["Tail2"][0] += 5
		elif clip in self.GAITS:  # the whip of the tail runs on to its thin end
			A["Tail6"][1] += 3 * s(1, -0.25)

	def previews(self):
		"""The line-up spaces its animals by the width of the box: this one is long and very narrow, so it needs a wider one."""
		lo, hi = self.LO, self.HI
		self.LO, self.HI = (-1.5, *lo[1:]), (1.5, *hi[1:])
		super().previews()
		self.LO, self.HI = lo, hi

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The base takes a point for inside when the nearest triangle faces away, which goes wrong in front of a fingertip or
		a toe: the nearest spot there is an edge between faces. So claws and fingers are tested here by winding number, and
		so are feet, forearms and shins, which the base leaves out."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super().self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, 10)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		hard = np.array([k >= 100 and names[k - 100].startswith(("claw", "finger")) for k in self.kind])
		hard[hard] = self.sdf(rest[hard]) > 0.0234  # not the roots, which sit in the toe's own skin
		elbow, wrist = (np.array(self.ARM[n]) for n in ("joint", "foot"))
		q = np.abs(rest * (1, 0, 0)) + rest * (0, 1, 1)
		limb = (region == "arm") & (Z.seg_t(q, elbow, wrist) > 0.35) | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 0.42) & (rest[:, 2] > 0.1)
		idx = np.nonzero(hard | limb)[0]
		part = lambda i: names[self.kind[i] - 100] if self.kind[i] >= 100 else str(region[i])
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				tri = V[F]
				n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
				nv = np.zeros_like(V)
				for k in range(3):
					np.add.at(nv, F[:, k], n)
				P = V[idx] + 0.006 * nv[idx] / np.maximum(_len(nv[idx]), 1e-9)[:, None] * limb[idx][:, None]
				a, b, c = (tri[None, :, k].astype(np.float32) - P[:, None].astype(np.float32) for k in range(3))
				la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
				det = (a * np.cross(b, c)).sum(-1)
				den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
				w = np.arctan2(det, den).sum(1) / TAU
				for i in idx[np.abs(w) > 0.6]:
					hits.setdefault(part(i), []).append(f)
			for n, fs in hits.items():
				bad.append(f"{clip}: {n} is inside the body in frames {sorted(set(fs))}")
		print("\n".join("  WRONG " + b for b in bad) if bad else f"  {len(idx)} points of claws, fingers, forearms and feet stay outside the skin", flush=True)
		return bad


if __name__ == "__main__":
	main(Compsognathus)
