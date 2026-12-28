"""Farmerville Velociraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/velociraptor.py --preview     # options in zone6_common.py and dino_common.py

A slim, fast hunter: 8 studs long, more than half of it a straight, stiff tail, 2.2 at the hips, 3.5 to the crown. A long,
low head with a dished, very narrow snout that widens suddenly at the eyes, so that they look partly forward over it. An
S-shaped neck, long arms held folded with the palms facing each other, three clawed fingers. It walks on two toes of each
foot: the inner one is held up and carries the big sickle claw; the first is a small claw on the inner side of the foot.
Scaly hide, banded over back and tail.

Clips (24 fps): Idle 72 (quick looks, like a bird's), Walk 22, Run 13, Graze 96 (picks at something on the ground),
Startle 33, Flee 11, Struggle 24, Exhausted 72, Squint 48.
"""

from collections import defaultdict

from scipy.spatial import cKDTree

from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Trunk, Z, _len, bands, bpy, cone, fbm, flat_cone, main, math, mix, np, rgb, smoothstep, spline, two_legs, unit)


def closed_skin(V, F):
	"""The faces of the skin without slits: points that lie on each other become one, and two faces back to back go."""
	one = np.arange(len(V))
	for i, j in sorted(cKDTree(np.array(V, float)).query_pairs(0.0015)):
		one[j] = one[i]
	F = one[np.array(F)]
	F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
	_, twin, count = np.unique(np.sort(F, 1), axis=0, return_inverse=True, return_counts=True)
	return [tuple(f) for f in F[count[twin.ravel()] == 1].tolist()]


def fit_lining(dino, V, F, skin):
	"""Fits the lining of the mouth (what cut_mouth() of dino_common.py gives) into a thin beak or chin: its floor stays inside
	the lower jaw, and all of it faces the hollow, also at the tip, where the lip line bends down."""
	n, thin = len(dino.rim), 0.014 * dino.HEAD_LONG
	for i in range(skin + 6 * n, skin + 10 * n):  # five rings of the palate, then five of the floor; the first ones are the lips
		a, b = (float(v[0]) for v in dino.head_ab(V[i][None]))
		ways = V[i] + np.outer(np.linspace(0, float(dino.lip(np.array([a]))[0]) - b, 9), dino.UP)
		inside = np.nonzero(dino.sdf(ways) < -thin)[0]
		V[i] = ways[inside[0] if len(inside) else -1]
	for i, p in enumerate(dino.rim):  # the last rings meet in the middle: they reach a little across, or a crack stays open there
		for k in (4, 9):
			V[skin + k * n + i][0] = -0.06 * p[0]
	out = []
	for f in F:
		low = {(i - skin) // (5 * n) for i in f}
		if min(f) >= skin and len(low) == 1:
			k = f.index(min(f))
			along = f[(k + 1) % len(f)] == f[k] + 1  # the rings run from the left cheek round the tip to the right one
			if along == (low == {1}):
				f = f[::-1]
		out.append(f)
	return V, out, skin


class Velociraptor(Dino):
	SPECIES = "Velociraptor"
	VARIANTS = ["Tan", "Rust", "Slate", "Olive"]
	SIZE = ((0.6, 1.4), (7.6, 8.4), (3.3, 3.75))
	# tail tip, tail (4), hips, belly, chest (3), neck (4), skull
	SPINE = [(-5.0, 2.4, 0.032, 0.034, 0.034), (-4.0, 2.4, 0.052, 0.056, 0.058), (-3.0, 2.385, 0.082, 0.09, 0.098), (-2.1, 2.37, 0.115, 0.13, 0.155),
		(-1.3, 2.36, 0.165, 0.18, 0.25), (-0.65, 2.335, 0.235, 0.22, 0.37), (0.0, 2.3, 0.285, 0.24, 0.44), (0.5, 2.28, 0.31, 0.24, 0.49),
		(0.95, 2.29, 0.295, 0.24, 0.47), (1.28, 2.38, 0.24, 0.22, 0.375), (1.52, 2.57, 0.198, 0.195, 0.265), (1.66, 2.81, 0.17, 0.178, 0.22),
		(1.74, 3.05, 0.158, 0.162, 0.19), (1.87, 3.24, 0.148, 0.155, 0.17), (2.03, 3.3, 0.13, 0.15, 0.15)]
	TAIL_CUTS = (5.4, 4.4, 3.4, 2.3, 1.2)
	FORE_CUTS = (6.6, 7.7, 8.8, 9.8, 10.8, 11.8, 13.2)
	RIBS = (6.6, 8.8)
	HIND = dict(x=0.235, top=(0.0, 2.17), knee=(0.48, 1.47), ankle=(-0.24, 0.66), ball=(0.05, 0.095), ground=0.2, toe=0.2, soft=(0.12, 0.07, 0.05, 0.03))
	ARM = dict(top=(0.215, 1.12, 2.08), joint=(0.31, 0.76, 1.7), foot=(0.28, 1.17, 1.55), tip=(0.26, 1.52, 1.3), soft=0.05)
	HEAD_AT, TILT, HEAD_LONG = (1.93, 3.31), 9, 1.05
	# The skull and the lower jaw as lofts along (a, b), like SPINE: from the back of the head to the tip of the snout.
	SKULL = [(-0.14, -0.01, 0.07, 0.06, 0.08), (-0.05, 0.02, 0.105, 0.098, 0.12), (0.05, 0.035, 0.145, 0.11, 0.158, 2.3), (0.17, 0.045, 0.166, 0.125, 0.17, 2.5), (0.28, 0.035, 0.156, 0.13, 0.165, 2.5),
		(0.39, 0.02, 0.122, 0.122, 0.145, 2.4), (0.48, 0.005, 0.09, 0.104, 0.13, 2.4), (0.62, -0.005, 0.07, 0.081, 0.12, 2.5), (0.78, -0.005, 0.057, 0.067, 0.1, 2.5),
		(0.9, 0.0, 0.05, 0.068, 0.092, 2.3), (0.96, -0.016, 0.045, 0.058, 0.093, 2.3), (1.01, -0.025, 0.039, 0.036, 0.09, 2.3), (1.035, -0.028, 0.033, 0.012, 0.086, 2.2)]
	MANDIBLE = [(0.06, -0.11, 0.09, 0.05, 0.075), (0.25, -0.125, 0.112, 0.06, 0.1), (0.45, -0.125, 0.08, 0.05, 0.09), (0.7, -0.12, 0.056, 0.04, 0.072),
		(0.88, -0.114, 0.046, 0.04, 0.066), (0.96, -0.12, 0.044, 0.03, 0.06), (1.01, -0.126, 0.039, 0.024, 0.05), (1.04, -0.13, 0.03, 0.02, 0.034), (1.052, -0.13, 0.018, 0.012, 0.016)]
	LIP = [(0.42, -0.112), (0.5, -0.126), (0.6, -0.127), (0.71, -0.112), (0.81, -0.096), (0.9, -0.094), (0.99, -0.104), (1.1, -0.115)]
	JAW_AT = (0.1, -0.1)
	MOUTH_DEPTH, MOUTH_INSET = (0.05, 0.034), 0.12
	GAPE = 24
	CHEEK = 0.32
	NOSTRILS = (0.04, 0.92, 0.026, 0.036, 0.015, 14)
	EYE = dict(r=0.066, sink=0.8, origin=(0.01, 2.225, 3.3), aim=(1, 0.28, 0.08), gaze=(0.92, 0.39, 0.02))
	LID = dict(open=36, low=-46, close=30, low_close=34, angry=15)
	HEAD_LOOK = (0, 0.18, -0.07, 1.15)
	NECK = dict(at=(0, 1.62, 2.75), axis=(0, 0.4, 0.92), reach=0.6)
	VOXEL = 0.019
	LO, HI = (-0.95, -5.25, -0.1), (0.95, 3.25, 3.75)
	TOE, HEEL, SOLE = 0.48, -0.2, 0.7
	SNOUT_Y, SNOUT_MAX = 2.6, 0.12
	MEAL = 0.03
	GAIT = two_legs(2.17, walk=(22, 0.6, 0.72, 0.1), run=(13, 0.35, 0.82, 0.18), flee=(11, 0.29, 0.92, 0.2), track=0.03)
	FOLD_X = 0.05
	SCALE = 0.021
	EMBOSS = 0.4
	TRIS = 4350
	FACE_DETAIL = 0.25
	CLAW = rgb(50, 43, 38)
	# back: over the spine; band: stripes on back and tail (`bands` strong, one every `every` studs); mask: the stripe through the eye.
	COATS = {
		"Tan": dict(hide=rgb(190, 146, 92), back=rgb(146, 100, 58), belly=rgb(216, 188, 142), band=rgb(104, 66, 38), bands=0.85, every=0.46, mask=rgb(88, 54, 34),
			bare=rgb(150, 112, 74), dark=rgb(52, 34, 24), lid=rgb(146, 104, 64), iris=rgb(222, 146, 40), claw=CLAW),
		"Rust": dict(hide=rgb(162, 82, 44), back=rgb(122, 56, 32), belly=rgb(212, 166, 122), band=rgb(56, 30, 22), bands=1.0, every=0.4, mask=rgb(52, 28, 22),
			bare=rgb(118, 72, 48), dark=rgb(40, 22, 18), lid=rgb(130, 68, 40), iris=rgb(230, 164, 48), claw=CLAW),
		"Slate": dict(hide=rgb(118, 122, 126), back=rgb(52, 55, 61), belly=rgb(184, 182, 174), band=rgb(44, 46, 52), bands=0.8, every=0.5, mask=rgb(38, 40, 46),
			bare=rgb(88, 88, 90), dark=rgb(28, 29, 33), lid=rgb(92, 94, 98), iris=rgb(232, 158, 44), claw=CLAW),
		"Olive": dict(hide=rgb(124, 112, 62), back=rgb(76, 70, 40), belly=rgb(190, 176, 124), band=rgb(48, 44, 28), bands=0.9, every=0.44, mask=rgb(44, 40, 28),
			bare=rgb(104, 92, 60), dark=rgb(34, 31, 22), lid=rgb(100, 90, 54), iris=rgb(226, 170, 52), claw=CLAW),
	}
	M = dict(look=26, quick=True, sway=0.015, tail=2.5, breath=0.8,
		walk=dict(bob=0.018, roll=1.6, yaw=3.5, sway=0.015, neck=0, pump=4, tail=3),
		run=dict(bob=0.035, roll=1.5, yaw=4, sway=0.0, pitch=-3, neck=-26, pump=3, tail=3, lift=2, arm=6, fore=4),
		flee=dict(bob=0.04, roll=1.5, yaw=4, sway=0.0, pitch=-5, neck=-38, pump=3, tail=4, lift=4, arm=10, fore=4),
		graze=dict(hips=-24, chest=-6, neck=-60, head=24, crouch=0.2, bites=4, up=0.12),
		startle=dict(jump=0.22, crouch=0.09, pitch=9, neck=12, jaw=0.8))

	# -- anatomy --
	def along_head(self, stations):
		"""A loft like the trunk's from stations in head coordinates."""
		return Trunk([(*self.hp(0, a, b)[1:], *r) for a, b, *r in stations])

	def shape(self):
		self.out[0].tau = 0.08
		self.hind_leg((0.37, 0.185), 0.18, (0.12, 0.072), (0.078, 0.078), flat=0.62, k=0.16, lean=0.06)
		self.toes("B", [(-3, 0.36), (22, 0.33)], (0.068, 0.047), k=0.035, claw=(0.13, 0.034))
		self.arm_parts((0.125, 0.07), (0.075, 0.05), k=0.12)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			# The bulge of the ankle, and the rump muscle that runs from the thigh into the tail.
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.25, 0.665), (0.075, 0.085, 0.1)), 0.05, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.11, -0.2, 2.16), (sx * 0.08, -0.95, 2.26), 0.24, 0.12, 0.7), 0.2, self.axis_w, "torso")
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.16, 1.1, 2.14), (0.11, 0.24, 0.23), Z.rot_x(-25)), 0.14, self.axis_w, "torso")
			self.sickle(s)
			self.hand(s)
		self.add("skull", self.along_head(self.SKULL), 0.09, self.head_w, "head")
		self.add("jaw", self.along_head(self.MANDIBLE), 0.012, self.head_w, "jaw")
		self.head_cone("brow", (0.122, 0.17, 0.106), (0.088, 0.5, 0.04), 0.046, 0.026, k=0.05, pair=True)
		self.head_cone("ridge", (0.15, 0.235, 0.107), (0.098, 0.425, 0.094), 0.029, 0.023, k=0.024, pair=True)
		self.head("cheek", (0.12, 0.14, -0.065), (0.066, 0.13, 0.1), k=0.045, pair=True)

	def head_w(self, P):
		"""The skin just behind the corner of the mouth gives as much as the lips in front of it, so the cheek stretches without a crease."""
		a, b = self.head_ab(P)
		c = self.LIP[0][0]
		g = b - self.lip(a)
		half = 0.5 * np.exp(-(g / (0.12 * self.HEAD_LONG)) ** 2)
		near = smoothstep(c - 0.6 * (c - self.JAW_AT[0]), c, a)
		j = (1 - near) * super().head_w(P)["Jaw"] + near * np.where(g < 0, 1 - half, half)
		return {"Head": 1 - j, "Jaw": j}

	def sdf(self, P):
		"""A shallow hollow in front of the eye, where the skull has its great opening: it sets off snout, brow and cheek."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.1)[0]
		a, b = self.head_ab(P[m])
		d[m] += 0.013 * smoothstep(1.0, 0.2, np.hypot((a - 0.52) / 0.13, (b + 0.005 + 0.1 * (a - 0.52)) / 0.055)) * smoothstep(0.03, 0.055, np.abs(P[m, 0]))
		return d

	def sickle(self, s):
		"""The inner toe, drawn up off the ground, with its big claw; and the tiny first toe behind it."""
		sx, w = SIDES[s], self.leg_w("B" + s)
		x, y = sx * self.HIND["x"], self.HIND["ball"][0]
		at = lambda inn, fwd, up: np.array([x - sx * inn, y + fwd, up])
		a, b, c = at(0.06, 0.0, 0.13), at(0.105, 0.155, 0.185), at(0.112, 0.2, 0.285)
		self.add("toe2a" + s, cone(a, b, 0.062, 0.05), 0.03, w, "foot", 0.02)
		self.add("toe2b" + s, cone(b, c, 0.05, 0.047), 0.015, w, "foot", 0.02)
		pts = [at(0.113, *p) for p in ((0.19, 0.265), (0.215, 0.325), (0.262, 0.366), (0.322, 0.378), (0.378, 0.358), (0.418, 0.31), (0.437, 0.25), (0.432, 0.185))]
		self.spike("clawSickle" + s, pts, (0.042, 0.048, 0.049, 0.045, 0.038, 0.029, 0.017), f"LegB{s}_Hoof", self.horn(pts[0], pts[-1]), 8, flat=((1, 0, 0), 0.72))
		inner = at(0.055, -0.07, 0.26)
		self.claw("clawFirst" + s, inner, (-sx * 0.55, 0.35, -0.7), 0.12, 0.026, f"LegB{s}_Hock", n=5)

	def hand(self, s):
		"""The palm, turned to the other hand, and three long fingers one above the other: a short thumb on top, the second the
		longest. They bend towards the palm."""
		sx = SIDES[s]
		a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
		d = unit(b - a)
		down = unit(np.array([0, 0, -1.0]) + d[2] * d)
		curl = unit(np.array([-sx * 0.75, 0, 0]) + 0.65 * down)
		end = a + 0.17 * d
		self.add("palm" + s, lambda P: Z.sd_roundcone(P, a, end, 0.054, 0.066), 0.03, self.arm_w(s), "arm")
		for i, (long, off, r) in enumerate(((0.25, 0.036, 0.031), (0.38, 0.0, 0.032), (0.31, -0.036, 0.027))):
			root = end - d * 0.1 - down * off
			way = unit(d - down * off * 5)
			pts = [root + way * long * t + curl * 0.2 * long * t * t for t in (0, 0.4, 0.75, 1.0, 1.1)]
			self.spike(f"finger{s}{i}", pts, (r * 0.8, r, r * 0.9, r * 0.8), f"LegF{s}_Hoof", self.finger_skin, 6)
			go, big = unit(pts[3] - pts[2]), 0.13 + 0.12 * long
			nail = [pts[3] + go * big * t + curl * 0.55 * big * t * t for t in (-0.12, 0.3, 0.68, 1.0)]
			self.spike(f"clawF{s}{i}", nail, (r * 0.8, r * 0.82, r * 0.5), f"LegF{s}_Hoof", self.horn(nail[0], nail[-1]), 6)

	def horn(self, base, tip):
		"""Colour of a claw: smooth, paler towards the point."""
		def paint(P, N, C):
			c = mix(np.tile(C["claw"] * 0.8, (len(P), 1)), np.minimum(C["claw"] * 1.5, 1), smoothstep(0.1, 0.9, Z.seg_t(P, base, tip)))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		return paint

	def finger_skin(self, P, N, C):
		col = C["bare"] * (0.8 + 0.16 * smoothstep(-0.6, 0.8, N[:, 2]) + 0.14 * (fbm(P, 14, 2, 6) - 0.5))[:, None]
		return self.hide(P, N, np.full(len(P), "hand", object), C, col)

	def extras(self):
		self.teeth(True, [0.2, 0.36, 0.51, 0.65, 0.78, 0.9], lambda q: 0.042 * (1 - 0.3 * abs(q - 0.5)), 0.0085, inset=0.013, lean=0.35, n=5)
		self.teeth(False, [0.28, 0.44, 0.58, 0.72, 0.85], 0.024, 0.007, inset=0.022, lean=0.3, n=5)
		self.tongue(0.45, 0.86, 0.034)

	def detail(self, P):
		"""Feet and hands are small and the neck is thin: they keep more of their triangles. Most of all the narrow tip of the snout."""
		thin = np.maximum.reduce([smoothstep(0.45, 0.3, P[:, 2]), smoothstep(2.4, 2.7, P[:, 2]), smoothstep(0.3, 0.2, _len(np.abs(P) - (0.26, 1.35, 1.42)))])
		tip = smoothstep(0.24, 0.12, _len(P - self.hp(0, 0.98, -0.07)))
		return np.minimum(super().detail(P), 1 - 0.5 * thin) * (1 - 0.75 * tip)

	def body_mesh(self):
		"""Thinning out folds a few triangles over on back, chin and feet. There the points are smoothed and put back on the surface;
		where that is not enough, the shortest edge is closed up. The blunt tip of the snout needs none of it."""
		ob = super().body_mesh()
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if self.kind[f[0]] != Z.BODY]
		# Along the middle it leaves loose flaps: triangles that hang on the skin by one side only.
		_, side, uses = np.unique(np.sort(F[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), 1), axis=0, return_inverse=True, return_counts=True)
		F = F[(uses[side.ravel()].reshape(-1, 3) == 1).sum(1) < 2]
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (self.head_ab(V[F].mean(1))[0] < 0.97)
		for _ in range(5):
			beside = defaultdict(set)
			for f in F.tolist():
				for i in f:
					beside[i].update(f)
			for _ in range(5):
				bad = folded()
				move = [i for i in np.unique(F[bad]) if V[i, 2] > 0.004]
				if not move:
					break
				P = np.array([V[[j for j in beside[i] if j != i]].mean(0) for i in move])
				g = slope(P)
				V[move] = P - (self.sdf(P) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
			bad = folded()
			if not bad.any():
				break
			touched = set()
			for f in F[bad].tolist():
				for i, j in sorted(zip(f, f[1:] + f[:1]), key=lambda e: _len(V[e[0]] - V[e[1]])):
					if not touched & (beside[i] | beside[j]) and len((beside[i] & beside[j]) - {i, j}) == 2:
						touched |= beside[i] | beside[j]
						F[F == j] = i
						break
			F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
			_, twin, count = np.unique(np.sort(F, 1), axis=0, return_inverse=True, return_counts=True)
			F = F[count[twin.ravel()] == 1]  # two on the same three points: nothing between them
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V[:, 2] = np.maximum(V[:, 2], 0)
		F = [tuple(f) for f in F.tolist()] + rest
		keep = np.unique([i for f in F for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in F])
		ob.data = me
		return ob

	def cut_mouth(self, V, F):
		return fit_lining(self, *super().cut_mouth(V, F))

	# -- coat --
	def limbness(self, P, region):
		"""0 where a limb still lies in the trunk's own skin, 1 where it stands free: limb and flank share their colours."""
		limb = np.isin(region, ["leg", "arm", "foot"])
		return self.once("limb", P, lambda: smoothstep(-0.02, 0.14, self.trunk(P)) * (limb | (region == "torso") & (np.abs(P[:, 0]) > 0.15)))

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		fine = self.once("fine", P, lambda: fbm(P, 9, 3, 4) - 0.5)
		wob = self.once("wob", P, lambda: fbm(P, 1.8, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		on_head = np.isin(region, ["head", "jaw"])
		face = on_head & self.in_face(P)
		ragged = 0.5 * fine  # no edge of the pattern is drawn with a ruler
		k = smoothstep(-0.06, 0.22, a) * (on_head | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.03) / 0.13  # the shading runs on from the neck to the head without a seam
		limb = self.limbness(P, region)
		inner = N[:, 0] * np.sign(P[:, 0])
		col = np.tile(C["hide"], (len(P), 1))
		up = smoothstep(0.0, 0.85, hh + 0.7 * wob + ragged) * (1 - limb) + 0.35 * smoothstep(-0.1, 0.8, N[:, 2]) * limb
		low = smoothstep(-0.2, -0.75, hh + 0.5 * wob + ragged) * (1 - limb) + 0.7 * smoothstep(0.35, -0.7, inner + ragged) * limb
		col = mix(col, C["back"], up)
		col = mix(col, C["belly"], low)
		# Bands: saddles over the back that end in points on the flank, wider down the tail.
		L = s * self.trunk.L[-1]
		tail = smoothstep(4.6, 3.2, L)
		width = 0.5 - 0.42 * smoothstep(0.6, -0.5 - 0.6 * tail, h + 0.4 * wob)
		stripe = smoothstep(0.16, -0.16, np.abs(((L + 0.16 * wob + 0.05 * fine) / C["every"]) % 1.0 - 0.5) * 2 - width) * smoothstep(-0.45 - 0.7 * tail, 0.25 - 0.7 * tail, h)
		col = mix(col, C["band"], C["bands"] * stripe * (1 - k) * (1 - limb) * (0.55 + 0.45 * smoothstep(7.7, 6.6, L)))
		# Two or three bars across the outside of the thigh.
		bar = bands(P[:, 2] + 0.35 * P[:, 1] + 0.1 * wob + 0.04 * fine, 0.3, 0.36, 0.25) * smoothstep(-0.1, 0.5, inner) * smoothstep(1.1, 1.4, P[:, 2]) * smoothstep(2.2, 1.9, P[:, 2])
		col = mix(col, C["band"], 0.6 * C["bands"] * bar * limb * (region == "leg"))
		# A dark stripe through the eye, from the lores to the back of the head.
		mask = np.exp(-((b - 0.055 + 0.14 * np.maximum(a - 0.3, 0)) / 0.042) ** 2) * smoothstep(0.74, 0.46, a + 0.1 * fine) * smoothstep(-0.02, 0.14, a) * face
		col = mix(col, C["mask"], 0.72 * mask)
		# Shins, feet and hands.
		col = mix(col, C["bare"], 0.85 * np.isin(region, ["leg", "foot", "arm"]) * smoothstep(1.75, 1.15, P[:, 2] + 0.2 * fine))
		col = mix(col, C["band"], 0.45 * smoothstep(0.85, 0.05, P[:, 2]) * np.isin(region, ["leg", "foot"]))
		return col * (1 + 0.22 * wob + 0.12 * fine)[:, None]

	def lie(self, P, region):
		"""The wrinkles of the neck fade out towards the skull: none ends at it like a collar."""
		U, A, share = super().lie(P, region)
		a, _ = self.head_ab(P)
		near = self.in_face(P) | np.isin(region, ["head", "jaw"])
		return U, A, np.where(near, np.minimum(share, 0.12 + 0.88 * smoothstep(0.05, -0.25, a)), share)

	# -- motion --
	def wag(self, A, size, t, n=1, late=0.09, at=0.0, pitch=0.0, zero=False):
		"""The tail is stiffened by long bony rods: it swings from its root as one piece and hardly gives further out."""
		m = len(self.TAIL_CUTS)
		for i, give in enumerate((1.5, 0.7, 0.22, 0.14, 0.1)[:m]):
			ph = at - late * i
			A[f"Tail{i + 1}"][1] += size * give * (math.sin(TAU * (n * t + ph)) - (math.sin(TAU * ph) if zero else 0))
			A[f"Tail{i + 1}"][0] += pitch * give / 2.66

	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		for i in range(2, len(self.TAIL_CUTS)):
			A[f"Tail{i + 1}"] = [0.25 * v for v in A[f"Tail{i + 1}"]]
		if clip in ("Run", "Flee"):  # the elbows give way to the thighs
			self.arms(A, out=10)
		if clip == "Idle":  # a quick dip of the head at each look, and once a low chirp
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -9), (18, 0), (46, 0), (49, -11), (53, 0), (72, 0)])
			A["Jaw"][0] = -7 * spline(f, [(0, 0), (31, 0), (33, 1), (35, 0.2), (37, 1), (40, 0), (72, 0)])
		elif clip == "Graze":  # shakes each morsel before it swallows
			u = (t * self.M["graze"]["bites"]) % 1.0
			A["Tail1"][0] += 7
			A["Head"][1] += 10 * spline(u, [(0, 0), (0.5, 0), (0.6, 1), (0.7, -1), (0.8, 0.6), (0.9, 0), (1, 0)])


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
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		hard = np.array([k >= PIECE and names[k - PIECE].startswith(("claw", "finger")) for k in self.kind])
		hard[hard] = self.sdf(rest[hard]) > 0.03  # not the roots, which sit in the skin of toe and palm
		elbow, wrist = (np.array(self.ARM[n]) for n in ("joint", "foot"))
		right = rest * (np.where(rest[:, :1] < 0, -1, 1) * (1, 0, 0) + (0, 1, 1))
		limb = (region == "arm") & (Z.seg_t(right, elbow, wrist) > 0.35) | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 0.8) & (rest[:, 2] > 0.15)
		idx = np.nonzero(hard | limb)[0]
		part = lambda i: names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else str(region[i])
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				tri = V[F]
				n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
				nv = np.zeros_like(V)
				for k in range(3):
					np.add.at(nv, F[:, k], n)
				P = V[idx] + 0.01 * nv[idx] / np.maximum(_len(nv[idx]), 1e-9)[:, None] * limb[idx][:, None]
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
	main(Velociraptor)
