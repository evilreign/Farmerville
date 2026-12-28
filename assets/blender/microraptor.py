"""Farmerville Microraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/microraptor.py --preview     # options in zone6_common.py and dino_common.py

A raven-sized climbing raptor, bigger than life: 4.9 studs long, two thirds of it a straight stiff rod of a tail, hips at 1.36,
the crown at 2.1. Proportions after the skeletal drawing of M. gui (IVPP V13352): a low three-cornered head with a round eye
in its back half, a short S of a neck, a compact trunk with a deep chest, arms nearly as long as the legs, folded back at the
flanks like wings, with three long clawed fingers and the palms inwards, and a sickle claw on the second toe that is held off the
ground. The real one had feathers on arms, legs and tail; ours wears scaly skin like every dinosaur here (DINOSAUR_SKIN.md).

Built on compsognathus.py: its checks for claws and fingers and the blend of flank and limb colours. Shape, coat and motion are its own.

Clips (24 fps): Idle 72 (snapping looks, the hands open and close), Walk 18, Run 11, Graze 96 (pecks and tears), Startle 33 (throws its arms open),
Flee 9, Struggle 24, Exhausted 72, Squint 48.
"""

from collections import Counter

from compsognathus import Compsognathus
from dino_common import (SIDES, TAU, Z, _len, bands, bpy, cone, fbm, flat_cone, main, math, mix, np, rgb, smoothstep, spline, two_legs, unit)


class Microraptor(Compsognathus):
	SPECIES = "Microraptor"
	VARIANTS = ["NightBlue", "ForestGreen", "Rust", "PaleMoss"]
	SIZE = ((0.45, 1.05), (4.7, 5.2), (2.0, 2.3))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-3.27, 1.5, 0.018, 0.018, 0.018), (-2.55, 1.475, 0.03, 0.032, 0.032), (-1.8, 1.455, 0.042, 0.046, 0.048),
		(-1.1, 1.44, 0.058, 0.066, 0.074), (-0.55, 1.435, 0.09, 0.1, 0.13), (-0.12, 1.43, 0.142, 0.128, 0.2),
		(0.2, 1.41, 0.172, 0.14, 0.22), (0.5, 1.41, 0.186, 0.15, 0.245), (0.73, 1.475, 0.145, 0.135, 0.2),
		(0.87, 1.6, 0.108, 0.112, 0.14), (0.955, 1.745, 0.092, 0.096, 0.106), (1.01, 1.87, 0.086, 0.086, 0.094), (1.1, 1.955, 0.08, 0.064, 0.084)]
	HIND = dict(x=0.14, top=(-0.08, 1.345), knee=(0.27, 1.03), ankle=(-0.25, 0.53), ball=(-0.02, 0.06), ground=0.1, toe=0.14, soft=(0.07, 0.04, 0.03, 0.02))
	ARM = dict(top=(0.15, 0.66, 1.41), joint=(0.3, 0.25, 1.28), foot=(0.285, 0.76, 1.09), tip=(0.305, 0.43, 0.81), soft=0.032)  # folded as a wing
	HEAD_AT, TILT, HEAD_LONG = (1.08, 1.98), 13, 0.62
	LIP = [(0.27, -0.064), (0.34, -0.057), (0.43, -0.052), (0.53, -0.056), (0.7, -0.062)]
	JAW_AT = (0.065, -0.056)
	MOUTH_DEPTH, MOUTH_INSET = (0.034, 0.02), 0.08
	GAPE = 23
	NOSTRILS = (0.036, 0.53, -0.008, 0.018, 0.008, 20)
	LO, HI = (-0.6, -3.4, -0.06), (0.6, 1.78, 2.3)
	TOE, HEEL, SOLE = 0.3, -0.12, 0.42
	SNOUT_Y, SNOUT_MAX = 1.5, 0.1
	EYE = dict(r=0.067, sink=0.76, origin=(0.005, 1.08 + 0.2 * math.cos(math.radians(13)) + 0.01 * math.sin(math.radians(13)),
		1.98 + 0.01 * math.cos(math.radians(13)) - 0.2 * math.sin(math.radians(13))), aim=(1, 0.06, 0.06), gaze=(0.99, 0.03, 0.03))
	HEAD_LOOK = (0, 0.07, -0.03, 0.72)
	NECK = dict(at=(0, 0.945, 1.73), axis=(0, 0.35, 0.93), reach=0.3)
	GAIT = two_legs(1.36, walk=(18, 0.6, 0.72, 0.12), run=(11, 0.36, 0.82, 0.22), flee=(9, 0.3, 0.92, 0.27), track=0.02)
	GAIT["Flee"]["back"]["paw"] = [(at, max(deg, -54)) for at, deg in GAIT["Flee"]["back"]["paw"]]  # the long toes hang less, or their claws scrape
	SCALE = 0.0135
	TRIS = 4700
	FACE_DETAIL = 0.4
	CLAW = rgb(46, 42, 42)
	# hide, back (darkest), belly, band (the broad bands over the back; `show` is how strong they are), mask, bare (hands and feet)
	COATS = {
		"NightBlue": dict(hide=rgb(48, 60, 90), back=rgb(24, 29, 48), belly=rgb(140, 146, 158), band=rgb(94, 124, 164), show=0.8, mask=rgb(18, 22, 38),
			cheek=rgb(128, 146, 172), bare=rgb(70, 76, 92), dark=rgb(14, 16, 28), lid=rgb(74, 90, 126), iris=rgb(226, 168, 52), claw=CLAW),
		"ForestGreen": dict(hide=rgb(90, 122, 64), back=rgb(44, 66, 40), belly=rgb(196, 194, 142), band=rgb(32, 48, 34), show=0.85, mask=rgb(28, 42, 30),
			cheek=rgb(176, 180, 118), bare=rgb(92, 96, 62), dark=rgb(22, 30, 20), lid=rgb(96, 118, 68), iris=rgb(222, 132, 40), claw=CLAW),
		"Rust": dict(hide=rgb(168, 84, 44), back=rgb(104, 46, 30), belly=rgb(232, 204, 160), band=rgb(70, 34, 28), show=0.85, mask=rgb(56, 30, 26),
			cheek=rgb(226, 186, 134), bare=rgb(122, 78, 54), dark=rgb(44, 22, 18), lid=rgb(146, 78, 48), iris=rgb(230, 178, 60), claw=CLAW),
		"PaleMoss": dict(hide=rgb(174, 176, 112), back=rgb(110, 122, 72), belly=rgb(232, 226, 184), band=rgb(76, 90, 54), show=0.85, emboss=0.32, mask=rgb(52, 62, 42),
			cheek=rgb(224, 222, 184), bare=rgb(150, 146, 110), dark=rgb(56, 60, 42), lid=rgb(128, 138, 90), iris=rgb(190, 104, 40), claw=CLAW),
	}
	M = dict(look=30, quick=True, sway=0.015, tail=3, breath=0.8,
		walk=dict(bob=0.018, roll=1.6, yaw=3.5, sway=0.012, neck=0, pump=6, tail=2.5, arm=0, fore=0),
		run=dict(bob=0.035, roll=1.5, yaw=4, sway=0.0, pitch=-3, neck=-12, pump=4, tail=3, lift=-2, arm=-6, fore=8),
		flee=dict(bob=0.04, roll=1.5, yaw=4, sway=0.0, pitch=-6, neck=-22, pump=4, tail=3, lift=-3, arm=-8, fore=12),
		graze=dict(hips=-32, chest=-6, neck=-66, head=26, crouch=0.2, bites=4, up=0.12),
		startle=dict(jump=0.28, crouch=0.1, pitch=10, neck=12, jaw=0.8),
		struggle=dict(back=0.06, crouch=0.08, pitch=7, thrash=16, step=0.12, tail=5))
	TUCK = (14, 13, 0, 20)  # Graze: how far the arms turn out, swing forward and fold
	STIFF = (0.46, 0.3, 0.1, 0.06, 0.04, 0.04)  # how the tail's bending is shared out: it swings from its root, as a rod

	# -- anatomy --
	def shape(self):
		self.hind_leg((0.18, 0.102), 0.104, (0.086, 0.06), (0.063, 0.054), flat=0.66, k=0.13, lean=0.055)
		self.arm_parts((0.078, 0.05), (0.052, 0.034), k=0.07)
		# The third and fourth toe carry it; the second, on the inside, is lifted.
		self.toes("B", [(4, 0.265), (30, 0.23)], (0.043, 0.03), k=0.022, claw=(0.056, 0.018))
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
		"""Three long fingers side by side in the plane of the palm, which faces inwards: a short strong first on the leading edge
		(in front and below while the arm is folded), a long second, a slimmer third. Each bends down a little and ends in a hooked claw."""
		lead = np.array([0, along[2], -along[1]]) * -1
		bend = unit(np.array([0, 0, -1.0]) + along[2] * along)
		for i, (long, off, r) in enumerate(((0.15, 0.028, 0.0205), (0.27, 0.0, 0.0205), (0.215, -0.026, 0.0175))):
			root = at - along * 0.03 + lead * off
			spread = unit(along + lead * off * 6)
			pts = [root + spread * long * t + bend * 0.12 * long * t * t for t in (0, 0.4, 0.75, 1.0, 1.1)]
			self.spike(f"finger{s}{i}", pts, (r * 0.7, r, r * 0.95, r * 0.88), f"LegF{s}_Hoof", self.bare, n=7)
			self.claw(f"clawF{s}{i}", pts[3], unit(pts[3] - pts[2]) + bend * 0.2, 0.085 if i < 2 else 0.07, r * 0.82, f"LegF{s}_Hoof", droop=0.75, n=6)

	def extras(self):
		up = lambda q: 0.02 * (1 - 0.35 * q)
		self.teeth(True, [0.32, 0.46, 0.6, 0.73, 0.84, 0.93], up, 0.005, inset=0.013, lean=0.3, n=4)
		self.teeth(False, [0.4, 0.54, 0.67, 0.79, 0.9], 0.013, 0.0044, inset=0.0135, lean=0.25, n=4)
		self.tongue(0.26, 0.5, 0.024)

	def body_mesh(self):
		"""Thinning out with symmetry leaves loose triangles across the middle line, on top of a skin that is already closed:
		black fins on the nape and tail. They are the ones with an edge of their own on another edge that has two faces too many."""
		ob = super().body_mesh()
		me = ob.data
		F = [tuple(p.vertices) for p in me.polygons]
		edges = lambda f: [frozenset((f[k], f[(k + 1) % len(f)])) for k in range(len(f))]
		skin = lambda f: self.kind[f[0]] == Z.BODY
		loose = True
		while loose:
			count = Counter(e for f in F if skin(f) for e in edges(f))
			loose = {f for f in F if skin(f) and min(count[e] for e in edges(f)) == 1 and max(count[e] for e in edges(f)) > 2}
			F = [f for f in F if f not in loose]
		print(f"loose triangles dropped: {len(me.polygons) - len(F)}; open edges left: {sum(n == 1 for n in count.values())}", flush=True)
		new = bpy.data.meshes.new("Body")
		new.from_pydata([v.co[:] for v in me.vertices], [], F)
		new.validate()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		return ob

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
		"""The skin round the eye takes the mask's colour, not the lid's: no pale ring. A pale hide needs less relief."""
		C = self.COATS[variant]
		C.setdefault("rim", C["mask"])
		self.EMBOSS = C.get("emboss", 0.5)
		return super().paint(P, N, region, variant)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		fine = self.once("fine", P, lambda: fbm(P, 15, 3, 4) - 0.5)
		wob = self.once("wob", P, lambda: fbm(P, 3.0, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		trunk = np.isin(region, ["torso", "head", "jaw"])
		n = len(P)
		k = smoothstep(-0.03, 0.14, a) * (np.isin(region, ["head", "jaw"]) | (a > 0) & self.in_face(P))
		hh = h * (1 - k) + k * (b + 0.01) / 0.09  # the shading runs on from the neck to the head without a seam
		limb = self.limbness(P, region)
		inner = N[:, 0] * np.sign(P[:, 0])
		col = np.tile(C["hide"], (n, 1))
		up = smoothstep(0.1, 0.9, hh + 0.6 * wob + 0.5 * fine) * (1 - limb) + 0.35 * smoothstep(-0.1, 0.8, N[:, 2]) * limb
		low = smoothstep(-0.25, -0.8, hh + 0.5 * wob + 0.5 * fine) * (1 - limb) + 0.6 * smoothstep(0.3, -0.7, inner + 0.5 * fine) * limb
		col = mix(col, C["back"], up)
		col = mix(col, C["belly"], low)
		# Broad bands that lean back as they run down the flanks and close round the tail; none on the head.
		L = s * self.trunk.L[-1]
		neck = self.trunk.length(9.5)
		lean = L + 0.16 * np.clip(h, -1, 1) + 0.16 * wob + 0.05 * fine
		wide = bands(lean, 0.44, 0.44, 0.3) * smoothstep(neck + 0.12, neck - 0.1, L)
		# On the trunk the bands fade above the belly.
		wide *= np.where(L > self.trunk.length(4.3), smoothstep(-0.75, -0.05, h + 0.4 * wob), 1.0)
		col = mix(col, C["band"], C["show"] * wide * trunk * (1 - limb))
		# The thigh takes two fainter bars of the same colour.
		bar = bands(P[:, 2] + 0.35 * P[:, 1] + 0.12 * wob + 0.04 * fine, 0.3, 0.42, 0.3) * smoothstep(0.55, 0.75, P[:, 2]) * np.isin(region, ["leg"])
		col = mix(col, C["band"], 0.45 * bar * limb * smoothstep(-0.2, 0.5, inner))
		# A dark mask from the snout through the eye to the nape, over a pale cheek and throat.
		line = b - 0.02 - 0.06 * (0.19 - a)
		cheek = smoothstep(-0.028, -0.055, line + 0.03 * fine) * (trunk & self.in_face(P)) * smoothstep(-0.03, 0.16, a)
		col = mix(col, C["cheek"], 0.8 * cheek)
		mask = np.exp(-(np.abs(line) / 0.045) ** 3) * smoothstep(0.5, 0.33, a + 0.1 * fine) * smoothstep(-0.12, 0.04, a) * trunk
		col = mix(col, C["mask"], 0.7 * mask)
		# Shins, feet and hands.
		col = mix(col, C["bare"], 0.85 * np.isin(region, ["leg", "foot"]) * smoothstep(0.8, 0.45, P[:, 2] + 0.1 * fine))
		col = mix(col, C["bare"], 0.8 * (region == "arm") * smoothstep(0.62, 0.85, P[:, 1] + 0.1 * fine) * limb)
		col = mix(col, C["mask"], 0.35 * smoothstep(0.4, 0.05, P[:, 2]) * np.isin(region, ["leg", "foot"]))
		return col * (1 + 0.2 * wob)[:, None]

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Idle":  # a dip of the head at each look; the hands close once; a low chirp
			A["Head"][0] += spline(f, [(0, 0), (12, 0), (15, -9), (18, 0), (46, 0), (49, -11), (53, 0), (72, 0)])
			A["Jaw"][0] = -7 * spline(f, [(0, 0), (31, 0), (33, 1), (35, 0.2), (37, 1), (40, 0), (72, 0)])
			lift = spline(f, [(0, 0), (30, 0), (36, 1), (44, 1), (52, 0), (72, 0)])
			for q in SIDES:
				A[f"LegF{q}_Lower"][0] += 7 * lift
				A[f"LegF{q}_Hoof"][0] -= 12 * lift
		elif clip == "Graze":  # shakes each morsel before it swallows
			u = (t * self.M["graze"]["bites"]) % 1.0
			A["Head"][1] += 11 * spline(u, [(0, 0), (0.5, 0), (0.6, 1), (0.7, -1), (0.8, 0.6), (0.9, 0), (1, 0)])
			A["Tail1"][0] += 8
			for q, sx in SIDES.items():  # the long hands tuck up, clear of the ground and of the ribs
				out, up, fore, hand = self.TUCK
				A[f"LegF{q}_Upper"][2] -= out * sx
				A[f"LegF{q}_Upper"][0] += up
				A[f"LegF{q}_Lower"][0] += fore
				A[f"LegF{q}_Hoof"][0] += hand
		elif clip == "Startle":  # throws its arms open like wings while it is in the air
			wing = spline(f, [(0, 0), (6, 0), (11, 1), (15, 1), (20, 0.1), (24, 0), (33, 0)])
			for q, sx in SIDES.items():
				A[f"LegF{q}_Upper"][2] -= 30 * sx * wing
				A[f"LegF{q}_Lower"][0] -= 6 * wing
				A[f"LegF{q}_Hoof"][0] += 50 * wing
		elif clip in ("Run", "Flee"):  # hands held closer to the breast
			for q in SIDES:
				A[f"LegF{q}_Hoof"][0] -= 8
		for k in (0, 1):
			total = sum(A[f"Tail{i + 1}"][k] for i in range(6))
			for i, share in enumerate(self.STIFF):
				A[f"Tail{i + 1}"][k] = total * share


if __name__ == "__main__":
	main(Microraptor)
