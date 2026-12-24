"""Farmerville warthog generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/warthog.py --preview

A stocky, long-legged wild pig, 2.8 studs at the back: a big flat head with cheek warts and curling tusks, a
shaggy mane down the back and a thin tail with a tuft. It grazes on its front knees and runs with its tail
straight up, as real ones do. Variants: Grey, Red, Black, Sandy.
"""

from zone7_common import (SIDES, TAU, Quad, Rx, Rz, blob, cone, const_w, ell, main, math, mix, np, rgb, rot_x, rot_y, seg_t,
	sd_roundbox, smoothstep, tube, Vector)

BASE = dict(mane=rgb(84, 58, 44), tusk=rgb(250, 240, 214), hoof=rgb(66, 54, 52), snout=rgb(178, 132, 118), nostril=rgb(70, 46, 44),
	inner=rgb(206, 158, 142), liner=rgb(52, 40, 38), iris=rgb(120, 74, 36))


class Warthog(Quad):
	SPECIES = "Warthog"
	VARIANTS = ["Grey", "Red", "Black", "Sandy"]
	COATS = {
		"Grey": dict(BASE, coat=rgb(168, 146, 132), back=rgb(140, 116, 102), pale=rgb(202, 180, 162)),
		"Red": dict(BASE, coat=rgb(190, 112, 74), back=rgb(164, 88, 56), pale=rgb(224, 164, 122), mane=rgb(104, 50, 34), snout=rgb(206, 142, 118)),
		"Black": dict(BASE, coat=rgb(88, 80, 86), back=rgb(68, 62, 70), pale=rgb(118, 108, 112), mane=rgb(228, 206, 172), snout=rgb(132, 104, 106), liner=rgb(32, 26, 30), hoof=rgb(44, 38, 42), iris=rgb(214, 140, 50)),
		"Sandy": dict(BASE, coat=rgb(230, 198, 150), back=rgb(212, 174, 122), pale=rgb(248, 228, 194), mane=rgb(196, 118, 62), snout=rgb(232, 170, 148), hoof=rgb(108, 84, 70)),
	}
	VOXEL = 0.028
	TRIS = 3500
	LO, HI = (-0.95, -2.2, -0.06), (0.95, 3.35, 3.35)
	SIZE = ((1.2, 1.8), (4.4, 5.4), (2.8, 3.4))
	SNOUT_Y, SNOUT_MAX = 2.85, 0.25
	FINS = ("mane", "ear", "wart")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.16, -0.19, 0.18, 0.3
	EYE = dict(r=0.105, sink=0.38, origin=(0.05, 2.02, 2.46), aim=(0.9, 0.28, 0.3), gaze=(0.86, 0.48, 0.14))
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
		add, W = self.add, self.torso_w(-0.8, 0.7)
		add("barrel", lambda P: sd_roundbox(P, (0, -0.2, 2.0), (0.55, 1.35, 0.6), 0.53), 0, W, "torso")
		add("chest", ell((0, 0.75, 2.02), (0.58, 0.68, 0.74)), 0.3, W, "torso")
		add("hump", ell((0, 0.7, 2.4), (0.36, 0.62, 0.34)), 0.3, W, "torso")
		add("rump", ell((0, -1.12, 2.02), (0.55, 0.56, 0.58)), 0.3, W, "torso")
		self.limb("F", (0.25, 0.135, 0.1), 0.16)
		self.limb("B", (0.31, 0.135, 0.1), 0.18)
		na, nb = (0, 0.95, 2.2), (0, 1.62, 2.3)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.55, 0, 1), 0.6 * np.clip((t - 0.7) / 0.3, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.56, 0.44), 0.22, neck_w, "torso")
		add("skull", ell((0, 1.86, 2.32), (0.4, 0.5, 0.42)), 0.14, H, "head")
		add("snout", cone((0, 2.05, 2.22), (0, 2.82, 1.96), 0.33, 0.235), 0.14, H, "head")
		add("disc", ell((0, 2.95, 1.92), (0.275, 0.085, 0.235), rot_x(-18)), 0.03, H, "disc")

		def jaw_w(P):
			j = smoothstep(1.95, 2.3, P[:, 1])
			return {"Jaw": j, "Head": 1 - j}
		add("jaw", cone((0, 1.95, 1.98), (0, 2.68, 1.72), 0.23, 0.14), 0.035, jaw_w, "jaw")
		for s, sx in SIDES.items():
			add("cheek" + s, cone((sx * 0.34, 1.98, 2.1), (sx * 0.62, 1.93, 1.98), 0.15, 0.085), 0.08, H, "wart")
			add("wart" + s, cone((sx * 0.26, 2.44, 2.2), (sx * 0.4, 2.45, 2.27), 0.1, 0.065), 0.05, H, "wart")
			add("tusk" + s, tube([(sx * 0.22, 2.62, 1.92), (sx * 0.46, 2.72, 1.92), (sx * 0.56, 2.78, 2.14), (sx * 0.47, 2.84, 2.4)], 0.078, 0.03, 14), 0.012, H, "tusk", tau=0.01)
			a, b = (sx * 0.3, 1.66, 2.6), (sx * 0.52, 1.58, 2.95)
			add("ear" + s, ell((sx * 0.42, 1.62, 2.78), (0.16, 0.07, 0.24), rot_y(sx * 30)), 0.05, self.ear_w(a, b, "Ear" + s), "ear")
		# The mane: tufts from the brow to the middle of the back, in pairs.
		tops = [(1.95, 2.68, H), (1.68, 2.72, H), (1.4, 2.72, neck_w), (1.12, 2.72, neck_w), (0.84, 2.72, W), (0.56, 2.7, W), (0.28, 2.64, W), (0.0, 2.58, W), (-0.28, 2.55, W)]
		for i, (y, z, w) in enumerate(tops):
			L = 0.36 if 1 < i < 7 else 0.24
			for sx in (-1, 1):  # both sides, so the body stays symmetric
				add(f"mane{i}{sx}", cone((sx * 0.05, y + 0.06, z - 0.03), (sx * 0.13, y - 0.22, z + L * 0.8), 0.13, 0.04), 0.05, w, "mane")
		self.add_tail(0.05)
		add("tuft", ell((0, -1.9, 1.02), (0.09, 0.09, 0.2)), 0.05, const_w(**{"Tail3": 1}), "mane")
		for fb, s, sx, w, a, g in self.feet():
			add(f"hoof{fb}{s}", ell((g[0], g[1] - 0.02, 0.09), (0.135, 0.17, 0.13)), 0.03, w, "hoof")

	def uv_scale(self, c):
		return 1.7 if c[1] > 1.75 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax = np.abs(x)
		col = np.tile(C["coat"], (len(P), 1))
		torso = region == "torso"
		col = mix(col, C["back"], 0.75 * torso * smoothstep(2.1, 2.6, z))
		col = mix(col, C["pale"], 0.8 * torso * smoothstep(1.75, 1.45, z))
		col = mix(col, C["back"], 0.5 * np.isin(region, ["leg"]) * smoothstep(1.0, 0.3, z))
		# Bristles: soft strokes running back.
		col = mix(col, C["back"], 0.22 * torso * smoothstep(0.35, 0.8, np.sin(z * 34 + 3 * np.sin(y * 5)) * np.sin(y * 9 + x * 4)))
		head = np.isin(region, ["head", "jaw"])
		col = mix(col, C["pale"], 0.5 * head * smoothstep(2.2, 2.7, y))
		col = mix(col, C["pale"], 0.55 * (region == "wart"))
		col = mix(col, C["pale"], 0.8 * (region == "jaw") * smoothstep(1.95, 2.2, y))
		ear = region == "ear"
		col = mix(col, C["inner"], ear * smoothstep(0.1, 0.5, N[:, 1]))
		col = mix(col, C["back"], 0.6 * ear * smoothstep(0.1, -0.4, N[:, 1]))
		col = col * self.shade(N)
		disc = region == "disc"
		col = np.where(disc[:, None], C["snout"], col)
		for sx in SIDES.values():
			col = mix(col, C["nostril"], disc * blob(P, (sx * 0.105, 3.02, 1.94), (0.05, 0.12, 0.075), 0.2))
		col = mix(col, C["nostril"], 0.7 * np.isin(region, ["jaw", "head"]) * (y > 2.15) * smoothstep(0.03, 0.012, np.abs(z - (1.93 - 0.32 * (y - 2.15)))) * (ax > 0.1))
		mane = region == "mane"
		strand = 0.88 + 0.16 * (0.5 + 0.5 * np.sin(x * 90 + y * 28))
		col = np.where(mane[:, None], C["mane"] * strand[:, None], col)
		tusk = region == "tusk"
		col = np.where(tusk[:, None], mix(C["tusk"] * 0.86, C["tusk"], smoothstep(1.9, 2.15, z)), col)
		hoof = region == "hoof"
		col = np.where(hoof[:, None], C["hoof"], col)
		split = hoof * smoothstep(0.02, 0.008, np.abs(ax - 0.36)) * smoothstep(0.0, 0.4, N[:, 1])
		col = mix(col, C["hoof"] * 0.5, split)
		return self.eye_liner(P, col, C["liner"], 1.25)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=30, ring=52)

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
