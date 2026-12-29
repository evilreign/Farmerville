"""Farmerville Microraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/microraptor.py --preview     # options in zone6_common.py and dino_common.py

A raven-sized four-winged raptor, bigger than life: 5.5 studs long, hips at 1.36, the crown at 2.1. After the life
restorations Alex picked (black-blue plumage, long wing feathers on arms and shins, a frond of feathers on the far half of the
tail, a bare dark snout, shaggy nape, bare scaly feet with the sickle claw held up). It is the one feathered dinosaur here: the
hide of DINOSAUR_SKIN.md shows only on snout and feet.

Built on compsognathus.py: its checks for claws and fingers and the blend of flank and limb colours. Shape, plumage and motion
are its own. Every long feather is a thin blade of its own, fixed to the bone it grows from.

Clips (24 fps): Idle 72 (snapping looks, the hands open and close), Walk 18, Run 11, Graze 96 (pecks and tears), Startle 33 (throws its wings open),
Flee 9, Struggle 24, Exhausted 72, Squint 48.
"""

from compsognathus import Compsognathus
from dino_common import (SIDES, TAU, Z, _len, bands, cone, fbm, flat_cone, main, math, mix, np, rgb, smoothstep, spline, two_legs, unit)
from w2z4_mesh import drop_loose, free_overlaps


class Microraptor(Compsognathus):
	SPECIES = "Microraptor"
	VARIANTS = ["NightBlue", "ForestGreen", "Rust", "PaleMoss"]
	SIZE = ((0.7, 1.3), (5.2, 5.8), (2.0, 2.35))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-3.27, 1.5, 0.018, 0.018, 0.018), (-2.55, 1.475, 0.034, 0.034, 0.034), (-1.8, 1.455, 0.055, 0.056, 0.058),
		(-1.1, 1.44, 0.082, 0.084, 0.094), (-0.55, 1.435, 0.125, 0.122, 0.155), (-0.12, 1.43, 0.18, 0.15, 0.225),
		(0.2, 1.41, 0.205, 0.162, 0.245), (0.5, 1.41, 0.215, 0.172, 0.268), (0.73, 1.475, 0.18, 0.162, 0.225),
		(0.87, 1.6, 0.142, 0.142, 0.17), (0.955, 1.745, 0.118, 0.12, 0.13), (1.01, 1.87, 0.104, 0.104, 0.108), (1.1, 1.955, 0.086, 0.07, 0.088)]
	HIND = dict(x=0.14, top=(-0.08, 1.345), knee=(0.27, 1.03), ankle=(-0.25, 0.53), ball=(-0.02, 0.06), ground=0.1, toe=0.14, soft=(0.07, 0.04, 0.03, 0.02))
	ARM = dict(top=(0.15, 0.66, 1.41), joint=(0.34, 0.25, 1.3), foot=(0.345, 0.8, 1.2), tip=(0.36, 0.83, 0.93), soft=0.032)  # a half-folded wing, the hand hanging
	HEAD_AT, TILT, HEAD_LONG = (1.08, 1.98), 13, 0.62
	LIP = [(0.27, -0.064), (0.34, -0.057), (0.43, -0.052), (0.53, -0.056), (0.7, -0.062)]
	JAW_AT = (0.065, -0.056)
	MOUTH_DEPTH, MOUTH_INSET = (0.034, 0.02), 0.08
	GAPE = 23
	NOSTRILS = (0.036, 0.53, -0.008, 0.018, 0.008, 20)
	LO, HI = (-0.6, -3.4, -0.06), (0.6, 1.78, 2.3)
	FOREARM, FROM = 0.1, 0.6
	TOE, HEEL, SOLE = 0.3, -0.12, 0.42
	SNOUT_Y, SNOUT_MAX = 1.5, 0.1
	EYE = dict(r=0.067, sink=0.76, origin=(0.005, 1.08 + 0.2 * math.cos(math.radians(13)) + 0.01 * math.sin(math.radians(13)),
		1.98 + 0.01 * math.cos(math.radians(13)) - 0.2 * math.sin(math.radians(13))), aim=(1, 0.06, 0.06), gaze=(0.99, 0.03, 0.03))
	HEAD_LOOK = (0, 0.07, -0.03, 0.72)
	NECK = dict(at=(0, 0.945, 1.73), axis=(0, 0.35, 0.93), reach=0.3)
	GAIT = two_legs(1.36, walk=(18, 0.6, 0.72, 0.12), run=(11, 0.36, 0.82, 0.22), flee=(9, 0.3, 0.92, 0.27), track=0.02)
	# The long toes hang less, or their claws scrape.
	GAIT["Run"]["back"]["paw"] = [(at, max(deg, -54)) for at, deg in GAIT["Run"]["back"]["paw"]]
	GAIT["Flee"]["back"]["paw"] = [(at, max(deg, -50)) for at, deg in GAIT["Flee"]["back"]["paw"]]
	IRIS, PUPIL = 64, 29  # the pictures: a deep amber eye that is all iris, with a large round pupil
	SCALE = 0.0135
	TRIS, MAX_TRIS = 4300, 10500  # the feathers take 3,000
	FACE_DETAIL = 0.4
	CLAW = rgb(46, 42, 42)
	# hide, back (darkest), belly; vane and sheen: the long feathers and the shine on them; face and bare: snout and feet
	COATS = {
		"NightBlue": dict(hide=rgb(38, 42, 56), back=rgb(18, 20, 30), belly=rgb(58, 60, 74), vane=rgb(20, 22, 32), sheen=rgb(48, 88, 172), shaft=rgb(86, 98, 128),
			face=rgb(64, 60, 62), bare=rgb(44, 42, 46), dark=rgb(10, 10, 16), lid=rgb(70, 74, 92), iris=rgb(168, 82, 24), inner=rgb(226, 132, 48), claw=CLAW),
		"ForestGreen": dict(hide=rgb(38, 62, 44), back=rgb(16, 32, 24), belly=rgb(98, 112, 72), vane=rgb(24, 46, 34), sheen=rgb(36, 146, 92), shaft=rgb(104, 128, 92),
			face=rgb(70, 72, 58), bare=rgb(56, 56, 46), dark=rgb(10, 18, 12), lid=rgb(76, 96, 66), iris=rgb(196, 104, 28), inner=rgb(240, 168, 84), claw=CLAW),
		"Rust": dict(hide=rgb(146, 70, 36), back=rgb(86, 38, 24), belly=rgb(206, 154, 100), vane=rgb(74, 36, 28), sheen=rgb(214, 104, 46), shaft=rgb(190, 120, 76),
			face=rgb(92, 62, 50), bare=rgb(74, 54, 46), dark=rgb(30, 16, 14), lid=rgb(132, 74, 48), iris=rgb(150, 70, 22), inner=rgb(222, 128, 44), claw=CLAW),
		"PaleMoss": dict(hide=rgb(150, 154, 100), back=rgb(96, 106, 66), belly=rgb(222, 216, 176), vane=rgb(92, 102, 66), sheen=rgb(190, 200, 124), shaft=rgb(206, 204, 158),
			face=rgb(104, 100, 80), bare=rgb(98, 92, 74), dark=rgb(38, 42, 28), lid=rgb(128, 136, 92), iris=rgb(206, 112, 40), inner=rgb(246, 190, 120), claw=CLAW),
	}
	M = dict(look=30, quick=True, sway=0.015, tail=3, breath=0.8,
		walk=dict(bob=0.018, roll=1.6, yaw=3.5, sway=0.012, neck=0, pump=6, tail=2.5, arm=0, fore=0),
		run=dict(bob=0.035, roll=1.5, yaw=4, sway=0.0, pitch=-3, neck=-12, pump=4, tail=3, lift=-2, arm=-6, fore=8),
		flee=dict(bob=0.04, roll=1.5, yaw=4, sway=0.0, pitch=-6, neck=-22, pump=4, tail=3, lift=-3, arm=-8, fore=12),
		graze=dict(hips=-32, chest=-6, neck=-66, head=26, crouch=0.2, bites=4, up=0.12),
		startle=dict(jump=0.28, crouch=0.1, pitch=10, neck=12, jaw=0.8),
		struggle=dict(back=0.06, crouch=0.08, pitch=7, thrash=16, step=0.12, tail=5))
	TUCK = (30, 36, 4, 10)  # Graze: the wings
	STIFF = (0.46, 0.3, 0.1, 0.06, 0.04, 0.04)  # how the tail's bending is shared out: it swings from its root, as a rod

	# -- anatomy --
	def shape(self):
		self.hind_leg((0.215, 0.13), 0.13, (0.105, 0.06), (0.06, 0.052), flat=0.66, k=0.13, lean=0.055)
		self.arm_parts((0.1, 0.066), (0.066, 0.042), k=0.07)
		# The third and fourth toe carry it; the second, on the inside, is lifted.
		self.toes("B", [(4, 0.265), (30, 0.23)], (0.043, 0.03), k=0.022, claw=(0.09, 0.024))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.sickle(s, x, sx, w)
			# The bulge of the ankle, and the rump muscle that runs from the thigh into the tail.
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.255, 0.535), (0.045, 0.052, 0.058)), 0.03, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.06, -0.14, 1.34), (sx * 0.05, -0.62, 1.4), 0.135, 0.07, 0.75), 0.12, self.axis_w, "torso")
			# The deep breast muscle of an animal that climbs and flaps.
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.085, 0.63, 1.34), (0.07, 0.15, 0.15), Z.rot_x(-25)), 0.09, self.axis_w, "torso")
			a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
			self.add("palm" + s, lambda P, a=a, b=b: Z.sd_roundcone(P, a, a + 0.36 * (b - a), 0.034, 0.036), 0.02, self.arm_w(s), "arm")
			self.fingers(s, a + 0.36 * (b - a), unit(b - a))
		# The nape runs into the back of the skull in one line.
		self.add("nape", cone((0, 0.955, 1.775), self.hp(0, 0.12, 0.02), 0.09, 0.078), 0.08, self.axis_w, "torso")
		# The skull: high over the eyes, falling in a straight line to a narrow, blunt snout.
		self.head("skull", (0, 0.155, 0.008), (0.099, 0.19, 0.083), k=0.06)
		self.head_cone("snout", (0, 0.24, -0.002), (0, 0.584, -0.031), 0.095, 0.036, k=0.06, squash=(0.92, 1.0))
		self.head("brow", (0.066, 0.2, 0.058), (0.036, 0.115, 0.024), k=0.06, rot=-13, pair=True)
		# From each brow a low ridge runs down to the nostrils: the skull is a wedge, without a step before the eyes.
		self.head_cone("ridge", (0.052, 0.22, 0.044), (0.022, 0.5, -0.012), 0.046, 0.024, k=0.05, pair=True)
		self.head("cheek", (0.05, 0.14, -0.04), (0.042, 0.11, 0.058), k=0.045, pair=True)
		self.head_cone("jaw", (0, 0.1, -0.08), (0, 0.563, -0.077), 0.045, 0.023, k=0.018, region="jaw", squash=(1.2, 1.0))

	def sickle(self, s, x, sx, w):
		"""The second toe: its first joints fold up and back, so the big claw rides over the ground."""
		a, b, c = (np.array((x - sx * i, y, z)) for i, y, z in ((0.022, -0.03, 0.085), (0.058, 0.065, 0.15), (0.064, 0.125, 0.185)))
		self.add("toe2" + s, lambda P: np.minimum(Z.sd_roundcone(P, a, b, 0.032, 0.026), Z.sd_roundcone(P, b, c, 0.026, 0.025)), 0.02, w, "foot", 0.02)
		pts = [c + (0, dy, dz) for dy, dz in ((-0.02, -0.004), (0.04, 0.006), (0.09, -0.018), (0.122, -0.062), (0.132, -0.112))]

		def paint(P, N, C):
			t = np.clip(Z._len(P - pts[0]) / Z._len(np.array(pts[-1] - pts[0])[None])[0], 0, 1)
			col = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.5, 1), smoothstep(0.1, 1, t))
			return col * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike("clawsickle" + s, pts, (0.021, 0.022, 0.018, 0.011), f"LegB{s}_Hoof", paint, 8, flat=((1, 0, 0), 0.7))

	def fingers(self, s, at, along):
		"""No fingers: three hooked claws straight from the bend of the wing."""
		lead = np.array([0, along[2], -along[1]]) * -1
		for i, (long, off) in enumerate(((0.12, 0.03), (0.135, 0.0), (0.11, -0.028))):
			self.claw(f"clawF{s}{i}", at + along * 0.01 + lead * off, unit(along + lead * (0.35 + off * 9)), long, 0.021, f"LegF{s}_Hoof", droop=0.6, n=6)

	# -- feathers --
	def feather(self, name, root, d, long, wide, face, bone, sag=0.0, show=1.0, small=False):
		"""A broad blade with a round tip, ridged along its shaft. d: the way it points; face: the way its upper side looks;
		sag: how far its tip bends away from there."""
		root, d = np.asarray(root, float), unit(np.asarray(d, float))
		side = unit(np.cross(face, d))
		face = np.cross(d, side)
		at = lambda t: root + d * long * t - face * sag * long * t * t
		V, F = [], []
		rings = ((0.0, 0.4), (0.5, 1.0), (0.9, 0.62)) if small else ((0.0, 0.3), (0.3, 0.85), (0.68, 1.0), (0.92, 0.58))
		for t, w in rings:
			high = 0.0065 * (1 - 0.5 * t)
			V += [at(t) + side * wide * w, at(t) + face * high, at(t) - side * wide * w, at(t) - face * high]
		V.append(at(1.0))
		n = len(rings)
		F += [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(n - 1) for j in range(4)]
		F += [(4 * n - 4 + j, 4 * n - 4 + (j + 1) % 4, 4 * n) for j in range(4)] + [(3, 2, 1, 0)]
		own = math.sin(len(self.pieces) * 12.9898) * 0.5  # a shade of its own

		def paint(P, N, C):
			t = np.clip((P - root) @ d / long, 0, 1)
			x = (P - root) @ side
			v = np.abs(x) / (wide * np.interp(t, [q[0] for q in rings] + [1], [q[1] for q in rings] + [0.15]))
			soft = fbm(P, 7, 3, 9) - 0.5
			col = mix(np.tile(C["vane"], (len(P), 1)), C["back"], 0.5 * smoothstep(0.35, 0.0, t))
			# The shine lies on the outer part of the vane, strongest towards the tip.
			shine = smoothstep(0.3, 0.95, t + 0.5 * soft) * smoothstep(1.02, 0.7, v) * (0.55 + 0.45 * smoothstep(-0.1, 0.5, N @ face))
			col = mix(col, C["sheen"], show * (0.34 + 0.3 * own) * shine)
			barb = np.sin((t * long - 0.8 * np.abs(x)) * 300 + 5 * soft)  # fine barbs, slanting to the tip
			col = col * (1 + 0.1 * own + 0.07 * barb + 0.25 * soft)[:, None]
			col = mix(col, C["shaft"], 0.6 * smoothstep(0.0065, 0.003, np.abs(x)) * smoothstep(1.0, 0.8, t))
			col = mix(col, C["dark"], 0.55 * smoothstep(0.78, 1.0, v))
			return col * (0.86 + 0.2 * smoothstep(-0.4, 0.8, N[:, 2]))[:, None]
		self.piece(name, V, F, bone, paint, 0.9, root)

	def plumes(self):
		"""Four wings and the frond on the tail."""
		for s, sx in SIDES.items():
			E, W, T = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("joint", "foot", "tip"))
			K, A, B = (np.array((sx * self.HIND["x"], *self.HIND[n])) for n in ("knee", "ankle", "ball"))
			out = np.array([sx, 0, 0.0])
			way = lambda deg, x: np.array([sx * x, -math.cos(math.radians(deg)), -math.sin(math.radians(deg))])
			# Arm: seven feathers on the forearm, six long ones on the hand, a shorter row over their roots.
			lo, ha = f"LegF{s}_Lower", f"LegF{s}_Hoof"
			for i in range(7):
				q = i / 6
				self.feather(f"plumeA{s}{i}", E + (W - E) * (0.04 + 0.84 * q) + out * 0.003 * i, way(26 + 26 * q, 0.1 + 0.04 * q), 0.5 + 0.22 * q, 0.052, out, lo, 0.05)
			for i in range(6):
				q = i / 5
				w = {lo: 0.4 - 0.4 * q, ha: 0.6 + 0.4 * q} if i < 3 else ha
				self.feather(f"plumeH{s}{i}", W + (T - W) * (0.02 + 0.62 * q) + out * (0.021 + 0.003 * i), way(54 + 17 * q, 0.14), 0.76 + 0.08 * math.sin(math.pi * q) - 0.08 * q, 0.047, out, w, 0.07)
			for i in range(6):
				q = i / 5
				on = E + (W - E) * 1.15 * q if i < 5 else W + (T - W) * 0.3
				self.feather(f"plumeC{s}{i}", on + out * (0.03 + 0.003 * i) + (0, 0, 0.015), way(24 + 30 * q, 0.1), 0.3 + 0.06 * q, 0.058, out, lo if i < 5 else ha, 0.03, 0.25, True)
			# Leg: a wing from the calf down to the middle of the foot.
			lo, ho = f"LegB{s}_Lower", f"LegB{s}_Hock"
			for i in range(8):
				q = i / 7
				self.feather(f"plumeL{s}{i}", K + (A - K) * (0.16 + 0.8 * q) + out * (0.03 + 0.003 * i), way(8 + 9 * q, 0.26), 0.46 + 0.14 * q, 0.053, out, lo, 0.06)
			for i in range(4):
				q = i / 3
				self.feather(f"plumeM{s}{i}", A + (B - A) * (0.05 + 0.4 * q) + out * (0.054 + 0.003 * i), way(21 + 8 * q, 0.26), 0.58 - 0.27 * q, 0.049, out, ho, 0.05)
			for i in range(5):
				q = i / 4
				self.feather(f"plumeD{s}{i}", K + (A - K) * (0.12 + 0.78 * q) + out * (0.06 + 0.003 * i), way(10 + 10 * q, 0.2), 0.3 + 0.04 * q, 0.06, out, lo, 0.03, 0.25, True)
		# The tail: pairs that grow longer towards the tip, together the shape of a leaf.
		n = 9
		for i in range(n + 1):
			q = i / n
			c = self.trunk.point(2.05 * (1 - q) + 0.02)
			w = {b: float(v[0]) for b, v in self.axis_w(np.array([c])).items() if v[0] > 0.02}
			for sx in (-1, 1):
				turn = math.radians(26 - 14 * q) * sx
				d = (math.sin(turn), -math.cos(turn), 0.03 - 0.75 * abs(math.sin(turn)))  # the two sides slope like a roof: seen from every side
				self.feather(f"plumeT{sx}{i}", np.array(c) + (sx * 0.012, 0, 0.004 * (i % 2) + 0.012 * q), d, 0.34 + 0.27 * math.sin(math.pi * min(1, 0.1 + 0.5 * q)), 0.058, (0.8 * sx, 0, 1), w, 0.0)
		# Loose plumes down the nape: a ragged outline.
		for i in range(6):
			q = i / 5
			c = np.array(self.trunk.point(11.3 - 3.0 * q))
			w = {b: float(v[0]) for b, v in self.axis_w(c[None]).items() if v[0] > 0.02}
			self.feather(f"plumeN{i}", c + unit(np.array((0, -0.9 + 0.35 * q, 0.35 + 0.5 * q))) * 0.085, (0, -0.5 - 0.35 * q, -0.75 + 0.35 * q), 0.19, 0.06, (0, -0.7, 0.6), w, -0.1, 0.2, True)

	def extras(self):
		self.plumes()
		up = lambda q: 0.02 * (1 - 0.35 * q)
		self.teeth(True, [0.32, 0.46, 0.6, 0.73, 0.84, 0.93], up, 0.005, inset=0.013, lean=0.3, n=4)
		self.teeth(False, [0.4, 0.54, 0.67, 0.79, 0.9], 0.013, 0.0044, inset=0.0135, lean=0.25, n=4)
		self.tongue(0.26, 0.5, 0.024)

	def unwrap(self, ob):
		super().unwrap(ob)
		free_overlaps(self, ob)

	def body_mesh(self):
		return drop_loose(self, super().body_mesh())

	def detail(self, P):
		"""Elbows and wrists fold sharply and keep their triangles."""
		q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		near = np.minimum(*(_len(q - np.array(self.ARM[n])) for n in ("joint", "foot")))
		return np.minimum(super().detail(P), 1 - 0.5 * smoothstep(0.13, 0.08, near))

	# -- coat --
	def limbness(self, P, region):
		"""The folded forearm lies close to the ribs and is still a limb: no pale flank on it."""
		q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		a, b = (np.array(self.ARM[n]) for n in ("joint", "foot"))
		d = _len(q - (a + Z.seg_t(q, a, b)[:, None] * (b - a)))
		return np.maximum(super().limbness(P, region), (region == "arm") * smoothstep(0.1, 0.06, d))

	def paint(self, P, N, region, variant):
		self.COATS[variant].setdefault("rim", self.COATS[variant]["dark"])
		return super().paint(P, N, region, variant)

	def bald(self, P, region):
		"""1 on the bare hide: snout, hands and feet."""
		def f():
			a, b = self.head_ab(P)
			ragged = 0.05 * (fbm(P, 9, 3, 5) - 0.5)
			snout = smoothstep(0.23, 0.3, a + 0.45 * np.minimum(-b, 0.06) + ragged) * (np.isin(region, ["head", "jaw"]) & self.in_face(P))
			feet = smoothstep(0.44, 0.36, P[:, 2] + 2 * ragged) * np.isin(region, ["leg", "foot"])
			hand = smoothstep(1.12, 1.05, P[:, 2] + ragged) * (region == "arm") * (P[:, 1] > 0.6)
			return np.maximum(np.maximum(snout, feet), hand)
		return self.once("bald", P, f)

	def hide(self, P, N, region, C, col):
		"""Plumage: soft tufts that lie along the body in ragged, overlapping layers. Scales only where it is bald."""
		skin = super().hide(P, N, region, C, col)

		def f():
			U, A, _ = self.lie(P, region)
			A = A - (A * N).sum(1, keepdims=True) * N
			A = A / np.maximum(_len(A), 1e-3)[:, None]
			hair = sum(fbm(P + A * 0.009 * k, 75, 2, 6) for k in range(-4, 5)) / 9 - 0.5
			tuft = sum(fbm(P + A * 0.016 * k, 26, 2, 7) for k in range(-3, 4)) / 7 - 0.5
			layer = (U / 0.12 + 7 * tuft + 1.2 * (fbm(P, 6, 2, 8) - 0.5)) % 1.0
			return hair / hair.std(), tuft / tuft.std(), layer
		hair, tuft, layer = self.once("plumage", P, f)
		tip = smoothstep(0.0, 0.25, layer) * smoothstep(1.0, 0.55, layer)
		down = col * (1 + 0.11 * np.clip(hair, -2, 2) + 0.1 * np.clip(tuft, -2, 2) + 0.2 * (tip - 0.5))[:, None]
		down = mix(down, C["sheen"], 0.13 * tip * smoothstep(0.2, 1.4, tuft + 0.4 * hair) * smoothstep(-0.2, 0.5, N[:, 2]))
		return np.clip(mix(down, skin, self.bald(P, region)), 0, 1)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		wob = self.once("wob", P, lambda: fbm(P, 3.0, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		k = smoothstep(-0.03, 0.14, a) * (np.isin(region, ["head", "jaw"]) | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.01) / 0.09  # the shading runs on from the neck to the head without a seam
		limb = self.limbness(P, region)
		inner = N[:, 0] * np.sign(P[:, 0])
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], smoothstep(0.0, 0.9, hh + 0.8 * wob) * (1 - limb) + 0.4 * limb)
		col = mix(col, C["belly"], smoothstep(-0.3, -0.9, hh + 0.6 * wob) * (1 - limb) + 0.35 * smoothstep(0.2, -0.7, inner) * limb)
		# A gloss of the shining colour over shoulders and back.
		s0 = self.once("gloss", P, lambda: smoothstep(0.45, 0.75, fbm(P, 2.2, 3, 12)))
		col = mix(col, C["sheen"], 0.16 * s0 * smoothstep(-0.2, 0.6, h))
		skin = np.where(np.isin(region, ["head", "jaw"])[:, None], C["face"], C["bare"]) * (1 + 0.35 * wob)[:, None]
		skin = mix(skin, C["dark"], 0.4 * smoothstep(0.02, 0.07, b) * np.isin(region, ["head"]))
		return mix(col, skin, self.bald(P, region))

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		def wings(out, up=0.0, fore=0.0, hand=0.0):
			"""Both arms: lifted to the side, swung forward, and the two folds opened, in degrees."""
			for q, sx in SIDES.items():
				A[f"LegF{q}_Upper"][2] -= out * sx
				A[f"LegF{q}_Upper"][0] += up
				A[f"LegF{q}_Lower"][0] += fore
				A[f"LegF{q}_Hoof"][0] += hand
		if clip == "Idle":  # a dip of the head at each look; it shakes its wings out once and folds them again
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -9), (18, 0), (46, 0), (49, -11), (53, 0), (72, 0)])
			A["Jaw"][0] = -7 * spline(f, [(0, 0), (31, 0), (33, 1), (35, 0.2), (37, 1), (40, 0), (72, 0)])
			lift = spline(f, [(0, 0), (28, 0), (34, 1), (37, 0.75), (40, 1), (43, 0.75), (46, 0.9), (56, 0), (72, 0)])
			wings(26 * lift + 1.5 * (1 - s(1, 0.25)), 0, 5 * lift, 8 * lift)
		elif clip == "Walk":
			wings(3 + 2 * s(2))
		elif clip == "Graze":  # shakes each morsel before it swallows, the wings held up and back out of the way
			u = (t * self.M["graze"]["bites"]) % 1.0
			A["Head"][1] += 11 * spline(u, [(0, 0), (0.5, 0), (0.6, 1), (0.7, -1), (0.8, 0.6), (0.9, 0), (1, 0)])
			A["Tail1"][0] += 8
			wings(*self.TUCK)
		elif clip == "Startle":  # throws all its wings open while it is in the air
			wing = spline(f, [(0, 0), (6, -0.05), (11, 1), (14, 0.85), (17, 1), (22, 0.3), (27, 0.1), (33, 0)])
			wings(58 * wing, 8 * wing, 14 * wing, 16 * wing)
		elif clip == "Run":  # wings half open, for balance
			wings(24 + 5 * s(2), 0, 4)
		elif clip == "Flee":  # flaps as it goes
			wings(42 + 17 * s(1), 4 * s(1, 0.25), 6)
		elif clip == "Struggle":
			wings(38 + 24 * s(3), 6 * s(3, 0.2), 5)
		elif clip == "Exhausted":
			wings(16 + 3 * s(2), 6)
		for k in (0, 1):
			total = sum(A[f"Tail{i + 1}"][k] for i in range(6))
			for i, share in enumerate(self.STIFF):
				A[f"Tail{i + 1}"][k] = total * share


if __name__ == "__main__":
	main(Microraptor)
