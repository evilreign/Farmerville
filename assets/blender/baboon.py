"""Farmerville baboon generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/baboon.py --preview

A big male baboon on all fours, 3.6 studs to the top of the head: a long dog-like muzzle under a heavy brow, a thick
cape of fur over the shoulders and cheeks, long arms with real hands, a bright seat and a tail with its bend. It
picks food off the ground with one hand and eats it, and swats with both when it struggles.
Variants: Olive, Golden, Silver, Black.
"""

from zone7_common import (SIDES, TAU, Quad, Rx, Ry, Rz, Vector, blob, cone, const_w, ell, main, math, mix, np, pulse, rgb, seg_t, smoothstep, spline)

BASE = dict(face=rgb(92, 72, 74), hand=rgb(86, 68, 68), nose=rgb(58, 44, 46), seat=rgb(232, 120, 124), ridge=rgb(128, 104, 108), liner=rgb(48, 36, 38), iris=rgb(214, 138, 50))


class Baboon(Quad):
	SPECIES = "Baboon"
	VARIANTS = ["Olive", "Golden", "Silver", "Black"]
	COATS = {
		"Olive": dict(BASE, coat=rgb(142, 126, 76), cape=rgb(124, 108, 62), tip=rgb(178, 158, 96), pale=rgb(190, 172, 126)),
		"Golden": dict(BASE, coat=rgb(230, 178, 88), cape=rgb(218, 156, 66), tip=rgb(250, 212, 130), pale=rgb(254, 236, 194), face=rgb(122, 86, 80), hand=rgb(116, 84, 78), ridge=rgb(162, 122, 114)),
		"Silver": dict(BASE, coat=rgb(170, 164, 166), cape=rgb(222, 220, 224), tip=rgb(250, 250, 252), pale=rgb(214, 208, 208), face=rgb(238, 158, 148), hand=rgb(128, 108, 112), nose=rgb(190, 100, 100),
			ridge=rgb(250, 188, 176), seat=rgb(244, 112, 124), liner=rgb(124, 76, 76)),
		"Black": dict(BASE, coat=rgb(80, 68, 70), cape=rgb(62, 53, 58), tip=rgb(108, 92, 92), pale=rgb(122, 106, 102), face=rgb(60, 50, 56), hand=rgb(48, 40, 46), nose=rgb(36, 29, 34),
			ridge=rgb(122, 142, 186), seat=rgb(226, 98, 112), liner=rgb(30, 24, 30), iris=rgb(240, 172, 60)),
	}
	VOXEL = 0.027
	TRIS = 3500
	LO, HI = (-1.05, -2.6, -0.06), (1.05, 2.7, 3.8)
	SIZE = ((1.3, 1.9), (4.3, 5.1), (3.2, 3.75))
	FINS = ("cape", "ear")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.31, -0.29, 0.18, 0.36
	EYE = dict(r=0.09, sink=0.34, origin=(0.13, 1.5, 3.08), aim=(0.12, 1, 0.02), gaze=(0.22, 0.97, 0.02))
	NECK = dict(at=(0, 1.12, 2.72), axis=(0, 0.8, 0.6), reach=1.2)
	FRONT = dict(top=(0.4, 0.68, 2.2), joint=(0.43, 0.5, 1.2), foot=(0.42, 0.68, 0.2), ground=(0.42, 0.82))
	BACK = dict(top=(0.34, -0.95, 1.86), joint=(0.42, -0.62, 1.08), foot=(0.4, -1.0, 0.2), ground=(0.4, -0.84))
	TAIL = [(0, -1.36, 2.12), (0, -1.68, 2.44), (0, -2.0, 2.4), (0, -2.2, 1.95), (0, -2.28, 1.4), (0, -2.32, 0.95)]
	TAIL_R = (0.105, 0.075)
	GAITS = {
		"Walk": dict(duty=0.62, exc=1.15, lift=0.24, flex=40, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.38, exc=1.6, lift=0.42, flex=65, phase={"BL": 0.0, "BR": 0.12, "FL": 0.46, "FR": 0.58}),
		"Flee": dict(duty=0.32, exc=1.9, lift=0.5, flex=75, phase={"BL": 0.0, "BR": 0.08, "FL": 0.47, "FR": 0.55}),
	}
	ZOOM = 1.75
	M = dict(look=13, nod=3, sway=3.5, bob=0.03, head_low=-5, pump=8, float=0.09, reach=8, run_neck=-6, flee_neck=-9, run_tail=(-14, 6, 12), startle_tail=(-20, -8, 4),
		graze=dict(hips=-4, chest=-7, dz=-0.14, neck=-12, head=-8), jump=0.75, crouch=0.2, buck=13, thrash=20, base=1.7, droop=-20, sag=-0.14)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.95, 2.02), (0, -0.4, 2.14), "Root"),
			"Spine": ((0, -0.4, 2.14), (0, 0.2, 2.28), "Hips"),
			"Chest": ((0, 0.2, 2.28), (0, 0.85, 2.52), "Spine"),
			"Neck": ((0, 0.85, 2.52), (0, 1.25, 2.88), "Chest"),
			"Head": ((0, 1.25, 2.88), (0, 2.2, 2.85), "Neck"),
			"Jaw": ((0, 1.58, 2.7), (0, 2.15, 2.6), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.38, 1.35, 3.12), (sx * 0.52, 1.28, 3.24), "Head")
		return self.tail_bones(self.leg_bones(B))

	def shape(self):
		add, W = self.add, self.torso_w(-0.7, 0.5)
		add("barrel", cone((0, -0.8, 2.0), (0, 0.55, 2.22), 0.46, 0.56), 0, W, "torso")
		add("chest", ell((0, 0.68, 2.2), (0.5, 0.5, 0.6)), 0.25, W, "torso")
		add("rump", ell((0, -1.0, 1.98), (0.46, 0.42, 0.44)), 0.2, W, "torso")
		self.limb("F", (0.26, 0.17, 0.13), 0.14)
		self.limb("B", (0.32, 0.18, 0.125), 0.16)
		self.add_tail(0.08)
		add("tuft", ell((0, -2.32, 0.98), (0.11, 0.12, 0.2)), 0.06, const_w(Tail3=1), "tail")
		na, nb = (0, 0.8, 2.5), (0, 1.3, 2.95)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.55, 0, 1), 0.6 * np.clip((t - 0.7) / 0.3, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.46, 0.4), 0.2, neck_w, "torso")
		# The cape: rows of thick locks over the shoulders.
		add("mantle", ell((0, 0.5, 2.5), (0.58, 0.78, 0.46)), 0.2, W, "cape")
		for r, (y, z, n, R, L) in enumerate(((0.95, 2.72, 6, 0.52, 0.34), (0.55, 2.6, 7, 0.6, 0.38), (0.12, 2.5, 6, 0.55, 0.34))):
			for i in range(n):
				a = math.radians(-105 + 210 * (i + 0.5) / n)
				p = (R * math.sin(a), y, z - 0.42 + 0.5 * math.cos(a))
				q = (p[0] * 1.13, y - L * 0.8, p[2] - 0.14 + 0.02 * math.cos(a))
				add(f"lock{r}{i}", cone(p, q, 0.17, 0.05), 0.07, W if r else neck_w, "cape")
		add("skull", ell((0, 1.42, 3.12), (0.39, 0.4, 0.38)), 0.12, H, "fur")
		add("brow", cone((-0.22, 1.76, 3.2), (0.22, 1.76, 3.2), 0.1, 0.1), 0.08, H, "fur")
		add("muzzle", cone((0, 1.66, 2.95), (0, 2.24, 2.82), 0.26, 0.185), 0.09, H, "face")
		add("nose", ell((0, 2.4, 2.88), (0.135, 0.08, 0.085)), 0.035, H, "nose")

		def jaw_w(P):
			j = smoothstep(1.55, 1.8, P[:, 1])
			return {"Jaw": j, "Head": 1 - j}
		add("jaw", cone((0, 1.6, 2.74), (0, 2.18, 2.63), 0.2, 0.13), 0.035, jaw_w, "face")
		for s, sx in SIDES.items():
			for i, (y, z, r, L) in enumerate(((1.4, 3.12, 0.16, 0.26), (1.38, 2.9, 0.17, 0.3), (1.42, 2.7, 0.15, 0.26))):
				add(f"cheek{s}{i}", cone((sx * 0.33, y, z), (sx * 0.56, y - L, z - 0.12), r, 0.05), 0.07, H, "cape")
			a, b = (sx * 0.36, 1.4, 3.18), (sx * 0.5, 1.34, 3.26)
			add("ear" + s, ell((sx * 0.42, 1.42, 3.24), (0.09, 0.07, 0.12)), 0.03, self.ear_w(a, b, "Ear" + s), "ear")
			add("seat" + s, ell((sx * 0.17, -1.38, 1.9), (0.16, 0.09, 0.19)), 0.04, const_w(Hips=1), "seat")
		for fb, s, sx, w, a, g in self.feet():
			x = g[0]
			add(f"palm{fb}{s}", ell((x, a[1] + 0.06, 0.1), (0.145, 0.2, 0.1)), 0.05, w, "hand")
			for j in (-1.5, -0.5, 0.5, 1.5):
				add(f"finger{fb}{s}{j}", cone((x + j * 0.07, a[1] + 0.2, 0.075), (x + j * 0.085, a[1] + 0.42 - 0.03 * abs(j), 0.05), 0.052, 0.04), 0.02, w, "hand")
			add(f"thumb{fb}{s}", cone((x - sx * 0.1, a[1] + 0.04, 0.075), (x - sx * 0.22, a[1] + 0.16, 0.05), 0.055, 0.04), 0.025, w, "hand")

	def uv_scale(self, c):
		return 1.8 if c[1] > 1.45 and c[2] > 2.3 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax = np.abs(x)
		col = np.tile(C["coat"], (len(P), 1))
		torso, leg = region == "torso", region == "leg"
		col = mix(col, C["pale"], 0.75 * torso * smoothstep(-0.1, -0.7, N[:, 2]))
		col = mix(col, C["pale"], 0.5 * leg * smoothstep(0.2, 0.8, -N[:, 0] * np.sign(x)))
		col = mix(col, C["hand"], 0.8 * leg * smoothstep(0.5, 0.22, z))
		cape = np.isin(region, ["cape", "fur"])
		strand = 0.5 + 0.5 * np.sin(x * 26 + z * 9 + 2.0 * np.sin(y * 6 + x * 5))
		c = mix(np.tile(C["cape"], (len(P), 1)), C["tip"], 0.5 * strand + 0.3 * smoothstep(0.2, 0.9, N[:, 2]))
		col = np.where(cape[:, None], c, col)
		fleck = smoothstep(0.35, 0.85, np.sin(z * 30 + 3 * np.sin(y * 6)) * np.sin(y * 11 + x * 5))
		col = mix(col, C["tip"], 0.25 * fleck * (torso | leg | (region == "tail")) * (z > 0.5))
		col = mix(col, C["cape"], 0.6 * (region == "tail") * smoothstep(1.5, 1.0, z))
		# The bare face: a mask round the eyes and down the muzzle.
		mask = blob(P, (0, 1.82, 3.04), (0.3, 0.24, 0.16), 0.16) * (region == "fur")
		col = mix(col, C["face"], mask)
		face = region == "face"
		f = mix(np.tile(C["face"], (len(P), 1)), C["ridge"], 0.8 * smoothstep(0.03, 0.09, np.abs(ax - 0.02)) * smoothstep(0.17, 0.12, ax) * smoothstep(0.3, 0.7, N[:, 2]) * smoothstep(1.8, 1.92, y))
		col = np.where(face[:, None], f, col)
		col = col * self.shade(N)
		nose = region == "nose"
		col = np.where(nose[:, None], C["nose"], col)
		for sx in SIDES.values():
			col = mix(col, C["nose"] * 0.4, nose * blob(P, (sx * 0.06, 2.46, 2.87), (0.035, 0.05, 0.035), 0.25))
		mz = 2.742 - 0.17 * (y - 1.9)
		col = mix(col, C["liner"], 0.75 * face * smoothstep(0.024, 0.01, np.abs(z - mz)) * smoothstep(1.72, 1.8, y))
		col = np.where((region == "hand")[:, None], C["hand"] * self.shade(N), col)
		col = np.where((region == "seat")[:, None], C["seat"], col)
		col = np.where((region == "ear")[:, None], mix(C["face"], C["face"] * 0.75, smoothstep(0.2, 0.6, N[:, 1])), col)
		return self.eye_liner(P, col, C["liner"], 1.25, 0.6)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=26, ring=52)

	@staticmethod
	def bite(t):
		"""How near the mouth the right hand is in Graze, 0 (on the ground) to 1; two bites a loop."""
		return spline((t * 2 % 1.0) * 48, ((0, 0), (10, 0), (21, 1), (33, 1), (43, 0), (48, 0)))

	def act(self, b, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Graze":
			u = self.bite(t)
			self.turn(b, "Neck", Rz(-5) @ Rx(10 * u))
			self.turn(b, "Head", Rz(-7) @ Rx(-6 * u))
			b["Jaw"] = (Rx(-3 - u * (6 + 6 * s(12))), None)
		elif clip == "Struggle":  # up on its hind legs, swatting
			up = 27 + 6 * s(2, 0.1)
			b["Hips"] = (Rz(7 * s(1)) @ Rx(0.75 * up), Vector((0, -0.05, -0.12 + 0.05 * s(2))))
			b["Spine"] = (Rz(-10 * s(1)) @ Rx(0.25 * up), None)
			self.turn(b, "Neck", Rx(-14))
			b["Jaw"] = (Rx(-22 - 7 * s(3)), None)
		elif clip == "Startle":  # shows its teeth
			self.turn(b, "Jaw", Rx(-6 * spline(f, ((0, 0), (9, 1), (24, 1), (33, 0)))))
		elif clip == "Idle":  # raises its brow at things
			self.turn(b, "Head", Rx(5 * pulse(t, 0.55, 0.12)))

	def leg_target(self, clip, t, f, key, leg, P):
		g = leg["ground"]
		if clip == "Graze" and key == "FR":
			u = self.bite(t)
			M = P["Head"] @ self.rig.rest["Head"].inverted()
			mouth = M @ Vector((0.05, 2.2, 2.5))
			spot = Vector((0.3, 1.42, 0.27))
			F = spot.lerp(mouth, u)
			F.y += 0.12 * math.sin(math.pi * u)
			return F, math.radians(70 * u)
		if clip == "Struggle" and leg["front"]:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))
			side = 1 if g.x > 0 else -1
			return self.air_follow(P, leg, dy=0.25 + 0.7 * w, dz=0.6 + 0.65 * w, dx=-side * 0.12 * w, pitch=-20 + 70 * w, blend=0.05)
		if clip == "Struggle":
			return None
		return super().leg_target(clip, t, f, key, leg, P)


if __name__ == "__main__":
	main(Baboon)
