"""Farmerville Velociraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/velociraptor.py --preview     # options in zone6_common.py and dino_common.py

A lean, fast hunter: 8 studs long, more than half of it a straight, stiff tail, 2.2 at the hips, 3.5 to the crown. A big
wedge of a head: deep at the back with heavy jaw muscles, a flat crown, angular brows that jut over sunken eyes and run on
as ridges along the snout, which stays deep to its blunt tip. The mouth reaches back below the eye and droops there; the
tips of a few upper teeth show over the shut lip. Orange eyes with an upright pupil. A strong, upright S-shaped neck; the arms
held folded with the palms facing each other, three short, thick digits that run into big hooked claws. It walks on two
toes of each foot: the inner one is held up and carries the big sickle claw; the first is a small claw on the inner side
of the foot. Scaly hide, banded over back and tail.

Clips (24 fps): Idle 72 (quick looks, like a bird's), Walk 22, Run 13, Graze 96 (picks at something on the ground),
Startle 33, Flee 11, Struggle 24, Exhausted 72, Squint 48.
"""

from collections import defaultdict

from scipy.spatial import cKDTree

from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Trunk, Z, _len, bands, bpy, cone, fbm, flat_cone, main, math, mix, np, rgb, smoothstep, spline, two_legs, unit)


def unit_rows(q):
	return q / _len(q)[:, None]


def closed_skin(V, F):
	"""The faces of the skin without slits: points that lie on each other become one, and two faces back to back go."""
	one = np.arange(len(V))
	for i, j in sorted(cKDTree(np.array(V, float)).query_pairs(0.0015)):
		one[j] = one[i]
	F = one[np.array(F)]
	F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
	_, twin, count = np.unique(np.sort(F, 1), axis=0, return_inverse=True, return_counts=True)
	return [tuple(f) for f in F[count[twin.ravel()] == 1].tolist()]


def join_lips(dino, V, F, skin):
	"""Where the lip line runs round a loose triangle, cut_mouth() of dino_common.py also splits points beside it, and a hole opens
	behind the corner of the mouth: those become one again here, and move with the cheek (head_w)."""
	rim, first, whole = {tuple(p) for p in dino.rim}, {}, {}
	jaw = lambda i: dino.fixed.get(i, {}).get("Jaw", 0) > 0.5
	for i in range(skin):
		at = tuple(V[i])
		if at in first and at not in rim and jaw(i) != jaw(first[at]):  # one on each side: not just two on one spot
			whole[i] = first[at]
			for k in (i, first[at]):
				dino.fixed.pop(k, None)
		first.setdefault(at, i)
	if whole:
		print(f"mouth: {len(whole)} points beside the lip line joined again")
		F = [f for f in (tuple(whole.get(i, i) for i in f) for f in F) if len(set(f)) == len(f)]
	return V, F, skin


def fit_lining(dino, V, F, skin):
	"""Fits the lining of the mouth (what cut_mouth() of dino_common.py gives) into a thin beak or chin: its floor stays inside
	the lower jaw, and all of it faces the hollow, also at the tip, where the lip line bends down."""
	V, F, skin = join_lips(dino, V, F, skin)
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
	VARIANTS = ["Tan", "Olive", "Slate", "Rust"]
	SIZE = ((0.7, 1.7), (7.6, 8.4), (3.9, 4.5))
	# tail tip, tail (4), hips, belly, chest (3), neck (4), skull
	SPINE = [(-5.05, 2.3, 0.05, 0.05, 0.05), (-4.5, 2.37, 0.066, 0.068, 0.07), (-3.8, 2.42, 0.09, 0.095, 0.1), (-2.9, 2.45, 0.13, 0.14, 0.155), (-2.0, 2.45, 0.185, 0.19, 0.235),
		(-1.25, 2.42, 0.25, 0.24, 0.35), (-0.65, 2.38, 0.31, 0.28, 0.5), (0.0, 2.34, 0.36, 0.3, 0.57), (0.5, 2.34, 0.385, 0.32, 0.62),
		(0.95, 2.42, 0.37, 0.32, 0.6), (1.26, 2.62, 0.315, 0.3, 0.48), (1.45, 2.9, 0.265, 0.265, 0.36), (1.52, 3.2, 0.24, 0.25, 0.315),
		(1.55, 3.47, 0.23, 0.24, 0.3), (1.66, 3.68, 0.22, 0.22, 0.28), (1.85, 3.74, 0.19, 0.2, 0.24)]
	TAIL_CUTS = (6.4, 5.4, 4.4, 3.3, 2.0)
	FORE_CUTS = (7.6, 8.7, 9.8, 10.8, 11.8, 12.8, 14.2)
	RIBS = (7.6, 9.8)
	HIND = dict(x=0.28, top=(0.0, 2.17), knee=(0.48, 1.47), ankle=(-0.24, 0.66), ball=(0.05, 0.1), ground=0.2, toe=0.2, soft=(0.12, 0.07, 0.05, 0.03))
	ARM = dict(top=(0.28, 1.12, 2.16), joint=(0.44, 0.66, 1.72), foot=(0.44, 1.17, 1.54), tip=(0.42, 1.56, 1.3), soft=0.06)
	HEAD_AT, TILT, HEAD_LONG = (1.72, 3.8), 13, 1.55
	# The skull and the lower jaw as lofts along (a, b), like SPINE: from the back of the head to the tip of the snout.
	SKULL = [(-0.18, -0.05, 0.13, 0.15, 0.2), (-0.04, -0.01, 0.2, 0.225, 0.3), (0.11, 0.0, 0.245, 0.255, 0.33, 2.4), (0.27, 0.01, 0.262, 0.27, 0.32, 2.7), (0.42, 0.01, 0.238, 0.268, 0.3, 2.8),
		(0.57, 0.0, 0.192, 0.25, 0.28, 2.8), (0.75, -0.005, 0.158, 0.225, 0.265, 2.8), (0.96, -0.01, 0.138, 0.21, 0.255, 2.8), (1.15, -0.015, 0.128, 0.2, 0.245, 2.8),
		(1.3, -0.02, 0.122, 0.192, 0.24, 2.9), (1.42, -0.025, 0.114, 0.175, 0.24, 2.9), (1.48, -0.035, 0.105, 0.14, 0.235, 2.8), (1.515, -0.06, 0.09, 0.1, 0.21, 2.6)]
	MANDIBLE = [(0.0, -0.31, 0.19, 0.1, 0.22), (0.14, -0.33, 0.228, 0.1, 0.3, 2.6), (0.28, -0.33, 0.216, 0.09, 0.285, 2.6), (0.46, -0.325, 0.18, 0.085, 0.215, 2.4), (0.7, -0.305, 0.142, 0.07, 0.18, 2.4),
		(0.97, -0.285, 0.118, 0.06, 0.16, 2.4), (1.24, -0.275, 0.106, 0.06, 0.15, 2.4), (1.39, -0.275, 0.1, 0.05, 0.145, 2.5), (1.47, -0.28, 0.086, 0.04, 0.125, 2.4), (1.51, -0.28, 0.062, 0.03, 0.08)]
	LIP = [(0.27, -0.325), (0.4, -0.305), (0.6, -0.262), (0.85, -0.235), (1.07, -0.242), (1.25, -0.224), (1.4, -0.22), (1.7, -0.225)]
	JAW_AT = (0.1, -0.26)
	MOUTH_DEPTH, MOUTH_INSET = (0.075, 0.05), 0.14
	GAPE = 32
	CHEEK = 0.3
	NOSTRILS = (0.09, 1.36, 0.07, 0.042, 0.025, 30)
	EYE = dict(r=0.1, sink=0.66, origin=(0.01, 2.2, 3.78), aim=(1, 0.28, 0.0), gaze=(0.9, 0.43, 0.0))
	EYE_SLANT = 12  # degrees the eye's upper edge falls towards the snout
	LID = dict(open=32, low=-44, close=27, low_close=32, angry=8)
	IRIS, PUPIL, SLIT = 60, 26, 0.8
	HEAD_LOOK = (0, 0.2, -0.1, 1.7)
	NECK = dict(at=(0, 1.53, 3.25), axis=(0, 0.2, 0.98), reach=0.7)
	VOXEL = 0.019
	LO, HI = (-1.0, -5.3, -0.1), (1.0, 3.5, 4.45)
	TOE, HEEL, SOLE = 0.48, -0.2, 0.7
	SNOUT_Y, SNOUT_MAX = 2.75, 0.17
	MEAL = 0.03
	GAIT = two_legs(2.17, walk=(22, 0.6, 0.72, 0.1), run=(13, 0.35, 0.82, 0.18), flee=(11, 0.29, 0.92, 0.2), track=0.03)
	FOLD_X = 0.05
	SCALE = 0.021
	EMBOSS = 0.4
	TRIS = 3850
	FACE_DETAIL = 0.25
	CLAW, FLESH, TONGUE = rgb(50, 43, 38), rgb(150, 42, 50), rgb(178, 66, 74)
	# back: over the spine; band: stripes on back and tail (`bands` strong, one every `every` studs); mask: the stripe through the eye.
	COATS = {
		"Tan": dict(hide=rgb(158, 112, 82), back=rgb(122, 78, 58), belly=rgb(196, 160, 126), band=rgb(112, 52, 42), bands=0.55, every=0.27, mask=rgb(74, 44, 34), blotch=rgb(134, 74, 58), blotches=0.35,
			cheek=rgb(168, 122, 84), lip=rgb(186, 150, 114), bare=rgb(120, 82, 60), dark=rgb(46, 28, 22), lid=rgb(136, 78, 58), iris=rgb(214, 112, 34), claw=CLAW, flesh=FLESH, tongue=TONGUE),
		"Olive": dict(hide=rgb(124, 112, 72), back=rgb(74, 74, 54), belly=rgb(172, 164, 146), band=rgb(54, 54, 40), bands=0.35, every=0.42, mask=rgb(40, 38, 30), blotch=rgb(172, 148, 74), blotches=0.6,
			cheek=rgb(176, 150, 88), lip=rgb(168, 160, 140), bare=rgb(84, 74, 56), dark=rgb(34, 31, 24), lid=rgb(78, 70, 50), iris=rgb(216, 160, 48), claw=CLAW, flesh=FLESH, tongue=TONGUE),
		"Slate": dict(hide=rgb(112, 108, 92), back=rgb(56, 58, 52), belly=rgb(180, 168, 142), band=rgb(34, 36, 34), bands=0.9, every=0.38, mask=rgb(36, 38, 38), blotch=rgb(86, 88, 78), blotches=0.4,
			cheek=rgb(178, 116, 62), lip=rgb(170, 152, 118), bare=rgb(84, 78, 68), dark=rgb(28, 28, 27), lid=rgb(62, 92, 98), iris=rgb(196, 104, 42), claw=CLAW, nape=rgb(52, 104, 114), flesh=FLESH, tongue=TONGUE),
		"Rust": dict(hide=rgb(150, 74, 42), back=rgb(92, 44, 30), belly=rgb(204, 160, 118), band=rgb(48, 26, 22), bands=0.85, every=0.36, mask=rgb(44, 26, 22), blotch=rgb(118, 54, 34), blotches=0.4,
			cheek=rgb(190, 116, 56), lip=rgb(198, 156, 116), bare=rgb(96, 58, 42), dark=rgb(38, 22, 18), lid=rgb(110, 56, 36), iris=rgb(226, 158, 44), claw=CLAW, flesh=FLESH, tongue=TONGUE),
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
		self.hind_leg((0.56, 0.29), 0.255, (0.155, 0.097), (0.092, 0.092), flat=0.62, k=0.16, lean=0.06)
		self.toes("B", [(-3, 0.36), (22, 0.33)], (0.08, 0.056), k=0.035, claw=(0.23, 0.043))
		self.arm_parts((0.165, 0.095), (0.1, 0.066), k=0.12)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			# The bulge of the ankle, and the rump muscle that runs from the thigh into the tail.
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.25, 0.665), (0.09, 0.1, 0.12)), 0.05, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.11, -0.2, 2.16), (sx * 0.1, -1.15, 2.32), 0.32, 0.17, 0.7), 0.25, self.axis_w, "torso")
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.2, 1.12, 2.14), (0.15, 0.3, 0.32), Z.rot_x(-25)), 0.14, self.axis_w, "torso")
			self.sickle(s)
			self.hand(s)
		self.add("skull", self.along_head(self.SKULL), 0.09, self.head_w, "head")
		self.add("jaw", self.along_head(self.MANDIBLE), 0.012, self.head_w, "jaw")
		self.head_cone("brow", (0.19, 0.26, 0.235), (0.21, 0.56, 0.245), 0.05, 0.062, k=0.045, pair=True)
		self.head_cone("browFront", (0.18, 0.62, 0.25), (0.13, 0.86, 0.205), 0.062, 0.032, k=0.03, pair=True)
		self.head_cone("ridge", (0.125, 0.82, 0.205), (0.09, 1.3, 0.165), 0.034, 0.03, k=0.03, pair=True)
		self.head("cheek", (0.17, 0.14, -0.17), (0.09, 0.19, 0.2), k=0.06, pair=True)
		self.head_cone("orbit", (0.2, 0.36, -0.03), (0.17, 0.62, -0.04), 0.03, 0.03, k=0.04, pair=True)
		self.head("premax", (0.04, 1.475, -0.12), (0.068, 0.085, 0.1), k=0.07, pair=True)
		self.head("nose", (0.075, 1.32, 0.075), (0.035, 0.09, 0.05), k=0.03, pair=True)

	def make_eye(self, sx):
		"""The eye's frame leans towards the snout: the lids slant like a scowl."""
		e = super().make_eye(sx)
		t = math.radians(self.EYE_SLANT) * -sx
		u, s = e["u"], e["s"]
		return dict(e, u=math.cos(t) * u + math.sin(t) * s, s=math.cos(t) * s - math.sin(t) * u)

	def head_w(self, P):
		"""The skin just behind the corner of the mouth gives as much as the lips in front of it, so the cheek stretches without a crease."""
		a, b = self.head_ab(P)
		c = self.LIP[0][0]
		g = b - self.lip(a)
		half = 0.5 * np.exp(-(g / (0.12 * self.HEAD_LONG)) ** 2)
		near = smoothstep(c - 0.6 * (c - self.JAW_AT[0]), c, a)
		j = (1 - near) * super().head_w(P)["Jaw"] + near * np.where(g < 0, 1 - half, half)
		# The throat below the corner of the jaw goes with the neck: with the jaw it would stick out as a flap when the neck is lowered.
		below = smoothstep(-0.4, -0.54, b) * smoothstep(0.46, 0.24, a)
		W = {n: w * below for n, w in self.axis_w(P).items()}
		W["Head"], W["Jaw"] = W.get("Head", 0) + (1 - j) * (1 - below), W.get("Jaw", 0) + j * (1 - below)
		return W

	def sdf(self, P):
		"""A shallow hollow in front of the eye, where the skull has its great opening: it sets off snout, brow and cheek."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.1)[0]
		a, b = self.head_ab(P[m])
		d[m] += 0.034 * smoothstep(1.0, 0.2, np.hypot((a - 0.79) / 0.19, (b + 0.01 + 0.1 * (a - 0.79)) / 0.095)) * smoothstep(0.04, 0.07, np.abs(P[m, 0]))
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
		"""The palm, turned to the other hand, and three short, thick digits held together one above the other, the second the
		longest. Each runs into a big claw, hooked towards the palm."""
		sx = SIDES[s]
		a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
		d = unit(b - a)
		down = unit(np.array([0, 0, -1.0]) + d[2] * d)
		curl = unit(np.array([-sx * 0.75, 0, 0]) + 0.65 * down)
		end = a + 0.17 * d
		self.add("palm" + s, lambda P: Z.sd_roundcone(P, a, end, 0.074, 0.094), 0.03, self.arm_w(s), "arm")
		for i, (long, off, r) in enumerate(((0.22, 0.056, 0.05), (0.33, 0.0, 0.052), (0.27, -0.054, 0.047))):
			root = end - d * 0.1 - down * off
			way = unit(d - down * off * 2)
			pts = [root + way * long * t + curl * 0.4 * long * t * t for t in (0, 0.4, 0.75, 1.0, 1.1)]
			self.spike(f"finger{s}{i}", pts, (r * 0.9, r, r * 0.95, r * 0.92), f"LegF{s}_Hoof", self.finger_skin, 6)
			go, big = unit(pts[3] - pts[2]), 0.16 + 0.3 * long
			nail = [pts[3] + go * big * t + curl * 0.8 * big * t * t - go * 0.2 * big * t ** 3 for t in (-0.1, 0.25, 0.5, 0.75, 1.0)]
			self.spike(f"clawF{s}{i}", nail, (r * 0.88, r * 0.9, r * 0.72, r * 0.42), f"LegF{s}_Hoof", self.horn(nail[0], nail[-1]), 6)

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
		self.teeth(True, [0.24, 0.32, 0.5, 0.67, 0.8, 0.94], lambda q: 0.075 * (1 - 0.6 * abs(q - 0.6)), 0.0125, inset=0.016, lean=0.4, n=5)
		self.teeth(False, [0.3, 0.41, 0.53, 0.66, 0.79, 0.92], lambda q: 0.046 + 0.008 * math.sin(31 * q), 0.011, inset=0.022, lean=0.35, n=5)
		self.tongue(0.45, 1.3, 0.055)

	def paint_all(self, raster, variant):
		"""A hunter's eye: amber, darker and redder towards its black rim, faint rays, a slit, and only a small, dim reflection."""
		img = super().paint_all(raster, variant)
		P, _, M, K, S = raster
		for e in self.eyes.values():
			m = M & (K == Z.EYE) & (S == e["sx"])
			q = unit_rows(P[m] - e["c"])
			x, y = q @ e["s"], q @ e["u"]
			out = np.degrees(np.arccos(np.clip(q @ e["f"], -1, 1)))
			rays = 0.5 + 0.5 * np.sin(np.arctan2(y, x) * 17 + 2 * np.sin(np.arctan2(y, x) * 5))
			iris = self.COATS[variant]["iris"]
			c = mix(np.minimum(iris * (1.08, 1.12, 1.0), 1) * (0.92 + 0.08 * rays)[:, None], iris * (0.72, 0.42, 0.3), smoothstep(18, 46, out))
			c = c * (1 - 0.4 * smoothstep(0.1, 0.55, y))[:, None]  # in the shade of the brow
			c = mix(c, rgb(20, 13, 12), smoothstep(self.IRIS - 16, self.IRIS - 8, out))
			tall = np.sin(math.radians(self.PUPIL))
			slit = np.abs(x) - self.SLIT * tall * np.sqrt(np.clip(1 - (y / tall) ** 2, 0, 1))
			c = mix(c, rgb(12, 8, 8), smoothstep(0.03, -0.01, slit) * (np.abs(y) < tall))
			glint = np.hypot(x - 0.2 * np.sign(e["s"][1]), y - 0.27)
			img[m] = np.clip(mix(c, rgb(255, 236, 200), 0.55 * smoothstep(0.09, 0.04, glint)), 0, 1)
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def detail(self, P):
		"""Feet and hands are small and the neck is thin: they keep more of their triangles. Most of all the narrow tip of the snout."""
		thin = np.maximum.reduce([smoothstep(0.45, 0.3, P[:, 2]), smoothstep(2.8, 3.1, P[:, 2]), smoothstep(0.3, 0.2, _len(np.abs(P) - (0.32, 1.4, 1.45)))])
		tip = smoothstep(0.26, 0.13, _len(P - self.hp(0, 1.46, -0.1)))
		return np.minimum(super().detail(P), 1 - 0.5 * thin) * (1 - 0.75 * tip)

	def body_mesh(self):
		"""Thinning out folds a few triangles over on back, chin and feet. There the points are smoothed and put back on the surface;
		where that is not enough, the shortest edge is closed up. Not on the thin tail, which would be eaten away. The blunt tip of the snout needs none of it."""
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
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (self.head_ab(V[F].mean(1))[0] < 1.46) & (V[F][:, :, 1].min(1) > -2.4)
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
		V, F, skin = super().cut_mouth(V, F)
		# The throat under the corner of the jaw reaches as far forward as the lips begin, but it belongs to the neck (head_w).
		a, b = self.head_ab(np.array(V[:skin]))
		for i in np.nonzero((a < 0.5) & (b < -0.42))[0].tolist():
			self.fixed.pop(i, None)
		return fit_lining(self, V, F, skin)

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
		k = smoothstep(-0.3, 0.42, a + 0.25 * wob + 0.1 * fine) * (on_head | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.05) / 0.2  # the shading runs on from the neck to the head without a seam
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
		clouds = self.once("clouds", P, lambda: fbm(P * (1, 0.6, 1), 5.5, 3, 9) - 0.5)
		col = mix(col, C["blotch"], C["blotches"] * smoothstep(0.02, 0.16, clouds) * smoothstep(-0.55, 0.1, hh) * (1 - k))
		stripe = smoothstep(0.3, -0.22, np.abs(((L + 0.3 * wob + 0.12 * fine) / C["every"]) % 1.0 - 0.5) * 2 - width) * smoothstep(-0.45 - 0.7 * tail, 0.25 - 0.7 * tail, h)
		col = mix(col, C["band"], C["bands"] * stripe * (0.45 + 0.55 * smoothstep(-0.12, 0.12, clouds)) * (1 - k) * (1 - limb) * (0.55 + 0.45 * smoothstep(7.7, 6.6, L)))
		# Two or three bars across the outside of the thigh.
		bar = bands(P[:, 2] + 0.35 * P[:, 1] + 0.25 * wob + 0.1 * fine, 0.3, 0.3, 0.4) * smoothstep(-0.1, 0.5, inner) * smoothstep(1.1, 1.4, P[:, 2]) * smoothstep(2.2, 1.9, P[:, 2])
		col = mix(col, C["band"], 0.45 * C["bands"] * bar * limb * (region == "leg"))
		# The face: pale lips and lower jaw, a warm patch before the eye, and a dark mask round the eye that runs on to the
		# nostril under the ridge and back to the nape.
		lips = smoothstep(0.075, 0.02, b - self.lip(a) + 0.03 * fine) * smoothstep(0.05, 0.3, a) * face
		col = mix(col, C["lip"], 0.75 * lips)
		eye_a, eye_b = self.head_ab(next(iter(self.eyes.values()))["c"][None])
		da, db = a - eye_a, b - eye_b
		if "nape" in C:
			col = mix(col, C["nape"], 0.75 * smoothstep(0.3, -0.05, da + 0.4 * wob) * smoothstep(-0.36, -0.12, b + 0.1 * fine) * face)
		col = mix(col, C["cheek"], 0.8 * smoothstep(1.15, 0.5, np.hypot((da - 0.4) / 0.36, (db + 0.1 + 0.1 * da) / 0.13) + 0.8 * fine) * face)
		ring = smoothstep(0.215, 0.12, np.hypot(da * 0.9, db) + 0.05 * fine)
		streak = np.exp(-((db + 0.02 - 0.05 * smoothstep(0.1, 0.4, da) + 0.05 * np.maximum(da, 0)) / 0.045) ** 2) * smoothstep(0.75, 0.3, da + 0.1 * fine) * smoothstep(-0.45, -0.15, da)
		col = mix(col, C["mask"], face * np.maximum(0.85 * ring, 0.65 * streak))
		# Shins, feet and hands.
		col = mix(col, C["bare"], 0.85 * np.isin(region, ["leg", "foot", "arm"]) * smoothstep(1.75, 1.15, P[:, 2] + 0.2 * fine))
		col = mix(col, C["band"], 0.45 * smoothstep(0.85, 0.05, P[:, 2]) * np.isin(region, ["leg", "foot"]))
		return col * (1 + 0.22 * wob + 0.12 * fine)[:, None]

	def lie(self, P, region):
		"""The wrinkles of the neck fade out towards the skull: none ends at it like a collar. The hind leg's line is drawn out
		upwards, past the body: its end inside the hip would show as a swirl in the scales."""
		H = self.HIND
		(y, z), (_, kz) = H["top"], H["knee"]
		self.HIND = dict(H, top=(y - 0.35 * (z - kz), z + 1.1 * (z - kz)))
		U, A, share = super().lie(P, region)
		self.HIND = H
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
		out = 6 * math.sin(math.pi * f / 33) if clip == "Startle" else dict(Walk=4, Run=16, Flee=16, Graze=14).get(clip)
		if out:  # the elbows give way to chest and thighs
			self.arms(A, out=out)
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
		t = Z.seg_t(right, elbow, wrist)
		near = _len(right - elbow - t[:, None] * (wrist - elbow)) < 0.2  # not the shoulder above it, which is a part of the flank
		limb = (region == "arm") & (t > 0.35) & near | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 0.8) & (rest[:, 2] > 0.15)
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
