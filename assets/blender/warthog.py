"""Farmerville warthog generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/warthog.py --preview

A stocky, long-legged wild pig, 2.8 studs at the back: a big flat head with cheek warts and curling tusks, a
shaggy mane down the back and a thin tail with a tuft. It grazes on its front knees and runs with its tail
straight up, as real ones do. Variants: Grey, Red, Black, Sandy.
"""

from zone7_common import (SIDES, TAU, Quad, Rx, Rz, blob, cone, const_w, ell, main, math, mix, np, rgb, rot_x, rot_y, seg_t,
	smoothstep, tube, Vector)
from bird_common import sd_roundbox  # the one that turns
from skin_detail import fbm, folds, fur

BASE = dict(mane=rgb(84, 58, 44), tusk=rgb(250, 240, 214), hoof=rgb(66, 54, 52), snout=rgb(178, 132, 118), nostril=rgb(70, 46, 44),
	inner=rgb(206, 158, 142), liner=rgb(52, 40, 38), iris=rgb(120, 74, 36))


class Warthog(Quad):
	SPECIES = "Warthog"
	VARIANTS = ["Grey", "Red", "Black", "Sandy"]
	COATS = {
		"Grey": dict(BASE, coat=rgb(150, 134, 122), back=rgb(116, 100, 90), pale=rgb(184, 166, 150)),
		"Red": dict(BASE, coat=rgb(168, 104, 74), back=rgb(134, 76, 52), pale=rgb(204, 150, 116), mane=rgb(104, 50, 34), snout=rgb(206, 142, 118)),
		"Black": dict(BASE, coat=rgb(88, 80, 86), back=rgb(68, 62, 70), pale=rgb(118, 108, 112), mane=rgb(228, 206, 172), snout=rgb(132, 104, 106), liner=rgb(32, 26, 30), hoof=rgb(44, 38, 42), iris=rgb(214, 140, 50)),
		"Sandy": dict(BASE, coat=rgb(208, 178, 136), back=rgb(178, 144, 102), pale=rgb(232, 210, 176), mane=rgb(196, 118, 62), snout=rgb(232, 170, 148), hoof=rgb(108, 84, 70)),
	}
	VOXEL = 0.028
	TRIS = 3850
	LO, HI = (-0.95, -2.2, -0.06), (0.95, 3.35, 3.35)
	SIZE = ((1.2, 1.8), (4.4, 5.4), (2.8, 3.4))
	SNOUT_Y, SNOUT_MAX = 2.85, 0.25
	FINS = ("mane", "ear", "wart")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.16, -0.19, 0.18, 0.3
	EYE = dict(r=0.088, sink=0.36, origin=(0.05, 2.02, 2.46), aim=(0.9, 0.16, 0.16), gaze=(0.86, 0.48, 0.12))
	LID = dict(Quad.LID, close=60, angry=11)  # the squint edge 10 degrees under the gaze: about 60% of the eye; a mild frown keeps the front corner open, for its white
	NECK = dict(at=(0, 1.38, 2.2), axis=(0, 0.98, 0.18), reach=1.6)
	FRONT = dict(top=(0.35, 0.85, 1.66), joint=(0.36, 0.95, 0.88), foot=(0.36, 0.84, 0.22), ground=(0.36, 0.92))
	BACK = dict(top=(0.34, -1.12, 1.72), joint=(0.36, -1.4, 0.92), foot=(0.36, -1.2, 0.22), ground=(0.36, -1.12))
	TAIL = [(0, -1.62, 2.24), (0, -1.82, 2.1), (0, -1.88, 1.75), (0, -1.88, 1.4), (0, -1.9, 1.1)]
	TAIL_R = (0.07, 0.05)
	GAITS = {
		"Walk": dict(duty=0.62, exc=1.0, lift=0.24, flex=45, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.40, exc=1.35, lift=0.38, flex=70, phase={"BL": 0.0, "FR": 0.06, "BR": 0.5, "FL": 0.56}),
		"Flee": dict(duty=0.33, exc=1.6, lift=0.46, flex=85, phase={"BL": 0.0, "BR": 0.09, "FL": 0.46, "FR": 0.56}),
	}
	M = dict(nod=4, sway=2.5, bob=0.03, pump=6, float=0.08, reach=5, run_neck=6, flee_neck=8, run_tail=(-110, -26, -8), startle_tail=(-95, -20, -6),
		graze=dict(hips=-11, chest=-4, dz=-0.21, neck=-7, head=-2), jump=0.6, buck=13, thrash=17, base=2.0, droop=-13, sag=-0.1)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.15, 2.02), (0, -0.45, 2.04), "Root"),
			"Spine": ((0, -0.45, 2.04), (0, 0.3, 2.08), "Hips"),
			"Chest": ((0, 0.3, 2.08), (0, 1.0, 2.16), "Spine"),
			"Neck": ((0, 1.0, 2.16), (0, 1.62, 2.28), "Chest"),
			"Head": ((0, 1.62, 2.28), (0, 2.8, 1.98), "Neck"),
			"Jaw": ((0, 1.9, 1.98), (0, 2.7, 1.72), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.3, 1.66, 2.6), (sx * 0.52, 1.58, 2.95), "Head")
		return self.tail_bones(self.leg_bones(B))

	def shape(self):
		add, W, muscle = self.add, self.torso_w(-0.8, 0.7), self.muscle
		# Deep in the chest, tucked up at the flanks, highest over the shoulders.
		add("barrel", cone((0, -0.85, 2.0), (0, 0.55, 1.98), 0.5, 0.58), 0, W, "torso")
		add("chest", ell((0, 0.78, 1.9), (0.44, 0.56, 0.68)), 0.25, W, "torso")
		add("withers", ell((0, 0.72, 2.36), (0.3, 0.7, 0.32)), 0.28, W, "torso")
		add("rump", ell((0, -1.16, 1.98), (0.46, 0.5, 0.54)), 0.25, W, "torso")
		# Slim legs under big shoulders and hams, with real knees, hocks and fetlocks.
		self.limb("F", (0.2, 0.098, 0.072), 0.12)
		self.limb("B", (0.24, 0.1, 0.074), 0.14)
		muscle("shoulder", "F", "Upper", (0.34, 0.84, 1.98), (0.36, 0.9, 1.4), 0.3, 0.16, 0.14)
		muscle("forearm", "F", "Upper", (0.36, 0.86, 1.4), (0.36, 0.94, 1.04), 0.16, 0.095, 0.06)
		muscle("knee", "F", "Lower", (0.36, 0.965, 0.93), (0.36, 0.955, 0.82), 0.108, 0.1, 0.05)
		muscle("ham", "B", "Upper", (0.3, -1.06, 1.94), (0.35, -1.2, 1.42), 0.36, 0.2, 0.14)
		muscle("gaskin", "B", "Upper", (0.35, -1.22, 1.4), (0.36, -1.38, 1.02), 0.18, 0.09, 0.07)
		muscle("hock", "B", "Lower", (0.36, -1.43, 0.97), (0.36, -1.4, 0.84), 0.095, 0.085, 0.05)
		for fb, y in (("F", 0.84), ("B", -1.2)):
			muscle("fetlock", fb, "Lower", (0.36, y, 0.27), (0.36, y + 0.03, 0.22), 0.09, 0.085, 0.03)
		na, nb = (0, 0.95, 2.18), (0, 1.62, 2.3)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.55, 0, 1), 0.6 * np.clip((t - 0.7) / 0.3, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.52, 0.4), 0.22, neck_w, "torso")
		# The head: a long flat wedge, broad between the eyes, dished down the nose, wide again at the snout.
		add("skull", ell((0, 1.84, 2.34), (0.37, 0.42, 0.36)), 0.14, H, "head")
		add("brow", cone((-0.2, 2.02, 2.54), (0.2, 2.02, 2.54), 0.13, 0.13), 0.12, H, "head")
		add("face", lambda P: sd_roundbox(P, (0, 2.32, 2.16), (0.235, 0.52, 0.185), 0.13, rot_x(-19)), 0.1, H, "head")
		add("snout", cone((0, 2.6, 2.03), (0, 2.8, 1.95), 0.19, 0.2), 0.08, H, "head")
		add("disc", ell((0, 2.97, 1.91), (0.27, 0.07, 0.205), rot_x(-16)), 0.03, H, "disc")

		def jaw_w(P):
			j = smoothstep(1.95, 2.3, P[:, 1])
			return {"Jaw": j, "Head": 1 - j}
		add("jaw", cone((0, 1.92, 1.98), (0, 2.68, 1.76), 0.22, 0.12), 0.04, jaw_w, "jaw")
		for s, sx in SIDES.items():
			add("jowl" + s, ell((sx * 0.2, 1.86, 2.06), (0.2, 0.3, 0.24)), 0.1, H, "head")
			# The big warts stand out under the eyes, small ones over the tusks.
			add("cheek" + s, cone((sx * 0.3, 2.1, 2.2), (sx * 0.6, 2.05, 2.13), 0.12, 0.07), 0.07, H, "wart")
			add("wart" + s, cone((sx * 0.2, 2.5, 2.2), (sx * 0.34, 2.5, 2.27), 0.085, 0.05), 0.05, H, "wart")
			add("tusk" + s, tube([(sx * 0.17, 2.64, 1.93), (sx * 0.43, 2.72, 1.9), (sx * 0.58, 2.76, 2.08), (sx * 0.55, 2.8, 2.32), (sx * 0.41, 2.83, 2.47)], 0.07, 0.024, 18), 0.012, H, "tusk", tau=0.01)
			add("fang" + s, tube([(sx * 0.18, 2.52, 1.87), (sx * 0.36, 2.58, 1.93), (sx * 0.42, 2.62, 2.08)], 0.046, 0.02, 10), 0.012, H, "tusk", tau=0.01)
			a, b = (sx * 0.3, 1.66, 2.6), (sx * 0.52, 1.58, 2.95)
			add("ear" + s, ell((sx * 0.42, 1.63, 2.74), (0.15, 0.055, 0.23), rot_y(sx * 34)), 0.05, self.ear_w(a, b, "Ear" + s), "ear")
		# The mane: long hair from the brow to the loins, falling back and to both sides.
		tops = [(2.02, 2.66, H), (1.8, 2.7, H), (1.55, 2.68, neck_w), (1.3, 2.68, neck_w), (1.05, 2.69, neck_w), (0.8, 2.68, W), (0.55, 2.65, W), (0.3, 2.59, W), (0.05, 2.54, W), (-0.2, 2.5, W)]
		for i, (y, z, w) in enumerate(tops):
			L = (0.55, 0.75, 0.95, 1.1, 1.15, 1.15, 1.1, 1.0, 0.8, 0.6)[i]
			for sx in (-1, 1):
				lock = [(sx * 0.03, y + 0.04, z - 0.03), (sx * 0.08, y - 0.14 * L, z + 0.13 * L), (sx * 0.22, y - 0.34 * L, z + 0.07 * L), (sx * 0.36, y - 0.48 * L, z - 0.13 * L)]
				add(f"mane{i}{sx}", tube(lock, 0.085, 0.03, 12), 0.045, w, "mane")
		self.add_tail(0.05)
		add("tuft", ell((0, -1.9, 1.02), (0.065, 0.065, 0.2)), 0.05, const_w(**{"Tail3": 1}), "mane")
		for fb, s, sx, w, a, g in self.feet():  # two toes a foot, and the dewclaws behind
			for t in (-1, 1):
				add(f"hoof{fb}{s}{t}", ell((g[0] + t * 0.06, g[1] - 0.02, 0.085), (0.066, 0.155, 0.12)), 0.012, w, "hoof", tau=0.012)
				add(f"dew{fb}{s}{t}", ell((g[0] + t * 0.05, g[1] - 0.17, 0.17), (0.032, 0.035, 0.05)), 0.01, w, "hoof", tau=0.012)

	def uv_scale(self, c):
		return 1.7 if c[1] > 1.75 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax = np.abs(x)
		once = lambda key, fn: self.once(key, P, fn)
		col = np.tile(C["coat"], (len(P), 1))
		torso, leg = region == "torso", region == "leg"
		col = mix(col, C["back"], 0.7 * (torso | leg) * smoothstep(2.0, 2.6, z))
		col = mix(col, C["pale"], 0.55 * torso * smoothstep(1.75, 1.45, z))
		col = mix(col, C["back"], 0.55 * leg * smoothstep(1.1, 0.35, z))
		# Bare hide: uneven colour, soft folds at the neck and the shoulders, thin bristles.
		hide = np.isin(region, ["torso", "leg", "head", "jaw", "wart"])
		tone = once("tone", lambda: fbm(P, 2.2, 3))
		col = col * (1 + 0.22 * hide * (tone - 0.5))[:, None]
		hair = once("hair", lambda: fur(P, N, np.where((z < 1.4)[:, None], (0, -0.2, -1.0), (0, -1.0, -0.25)), 15, 0.3))
		col = col * (1 + 0.16 * (torso | leg) * (hair - 0.5))[:, None]
		fold = once("fold", lambda: folds(P, (0, 1.0, 0.3), 3.2))
		col = mix(col, C["back"] * 0.8, 0.3 * fold * torso * smoothstep(0.75, 1.1, y))
		head = np.isin(region, ["head", "jaw"])
		col = mix(col, C["back"], 0.45 * head * smoothstep(2.1, 2.7, y))
		col = mix(col, C["pale"], 0.3 * (region == "wart"))
		streak = blob(np.stack([ax, y, z + 0.12 * (y - 2.0)], 1), (0.3, 1.94, 1.95), (0.3, 0.38, 0.085), 0.5)
		col = mix(col, mix(C["pale"], rgb(246, 238, 222), 0.6), 0.75 * head * streak * (0.6 + 0.5 * hair))  # white whiskers on the jowls
		ear = region == "ear"
		col = mix(col, C["inner"], 0.8 * ear * smoothstep(0.1, 0.5, N[:, 1]))
		col = mix(col, C["back"], 0.6 * ear * smoothstep(0.1, -0.4, N[:, 1]))
		col = col * self.shade(N) * self.depth(P, N)
		disc = region == "disc"
		col = np.where(disc[:, None], C["snout"], col)
		for sx in SIDES.values():
			col = mix(col, C["nostril"], disc * blob(P, (sx * 0.1, 3.02, 1.92), (0.045, 0.14, 0.06), 0.2))
		col = mix(col, C["nostril"], 0.7 * np.isin(region, ["jaw", "head"]) * (y > 2.15) * smoothstep(0.028, 0.012, np.abs(z - (1.93 - 0.24 * (y - 2.15)))) * (ax > 0.1))
		mane = region == "mane"
		col = np.where(mane[:, None], C["mane"] * (0.78 + 0.4 * once("mane", lambda: fur(P, N, np.stack([np.sign(x) * 0.6, -1 + 0 * x, 0 * x], 1), 17, 0.3, 4)))[:, None], col)
		tusk = region == "tusk"
		col = np.where(tusk[:, None], mix(C["tusk"] * 0.78, C["tusk"], smoothstep(1.88, 2.2, z)), col)
		col = np.where((region == "hoof")[:, None], C["hoof"] * (0.85 + 0.25 * smoothstep(0.02, 0.18, z))[:, None], col)
		return self.eye_liner(P, col, C["liner"], 1.3)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=23, ring=40)  # room for white in the corners (zone7_common.paint_sclera)

	def lid_tone(self, variant):
		"""The black coat's lids would vanish in it, so they are a lighter grey-brown, from the coat and the pale mane."""
		C = self.COATS[variant]
		return mix(C["coat"], C["mane"], 0.45) if variant == "Black" else None

	def act(self, b, clip, t, f):
		if clip in ("Run", "Flee"):  # the tuft flutters at the top
			self.turn(b, "Tail3", Rz(14 * math.sin(TAU * (t + 0.2))))
		if clip == "Struggle":  # tusks up
			self.turn(b, "Head", Rx(8 * math.sin(TAU * (2 * t + 0.1))))

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Graze" and leg["front"]:
			# Down on its front knees, the hooves folded back under it.
			g = leg["ground"]
			return Vector((g.x, g.y - 0.72, 0.3)), math.radians(-82)
		return super().leg_target(clip, t, f, key, leg, P)


if __name__ == "__main__":
	main(Warthog)
