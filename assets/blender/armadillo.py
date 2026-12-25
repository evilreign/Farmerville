"""Farmerville armadillo generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/armadillo.py --preview

A round armadillo, 1.75 studs tall and about 5.1 long with its tail: a banded shell over a soft belly, a shield on
the head, tall ears, a long nose, digging claws and a ringed tail. Startled, it springs straight up, as real ones
do. Variants: Brown, Grey, Pink, Golden.
"""

from zone7_common import (SIDES, TAU, Quad, Rx, Ry, Rz, blob, cone, const_w, ell, main, math, mix, np, rgb, rot_x, rot_y, sd_ellipsoid,
	seg_t, smoothstep, spline, tube)
from skin_detail import cells, fbm, folds, fur

BASE = dict(claw=rgb(238, 220, 188), nose=rgb(196, 122, 116), liner=rgb(70, 50, 44), iris=rgb(74, 46, 34))


class Armadillo(Quad):
	SPECIES = "Armadillo"
	VARIANTS = ["Brown", "Grey", "Pink", "Golden"]
	COATS = {
		"Brown": dict(BASE, shell=rgb(150, 116, 88), top=rgb(176, 142, 108), groove=rgb(106, 72, 54), skin=rgb(224, 184, 150), ear=rgb(236, 166, 150)),
		"Grey": dict(BASE, shell=rgb(140, 136, 134), top=rgb(172, 167, 163), groove=rgb(88, 84, 88), skin=rgb(206, 200, 204), ear=rgb(232, 172, 176), liner=rgb(58, 56, 68)),
		"Pink": dict(BASE, shell=rgb(222, 152, 152), top=rgb(238, 182, 176), groove=rgb(176, 100, 108), skin=rgb(255, 242, 230), ear=rgb(250, 176, 180), nose=rgb(232, 112, 126), liner=rgb(128, 70, 80)),
		"Golden": dict(BASE, shell=rgb(204, 158, 86), top=rgb(228, 188, 118), groove=rgb(144, 98, 52), skin=rgb(250, 226, 182), ear=rgb(244, 172, 140), liner=rgb(112, 70, 38)),
	}
	VOXEL = 0.022
	TRIS = 3850
	LO, HI = (-1.0, -3.15, -0.06), (1.0, 2.2, 1.95)
	SIZE = ((1.3, 1.8), (4.7, 5.4), (1.5, 1.9))
	SNOUT_Y, SNOUT_MAX = 1.9, 0.15
	FINS = ("shell", "shield", "ear")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.27, -0.24, 0.12, 0.26
	EYE = dict(r=0.07, sink=0.36, origin=(0.03, 1.36, 0.98), aim=(0.9, 0.2, 0.22), gaze=(0.86, 0.46, 0.16))
	LID_KIT = dict(cover=0.6, rise=0.18, angry=10, crease=20)  # the lid kit in zone6_common; lids between skin and shell (eye_look); a mild frown keeps the front corner open, for its white
	NECK = dict(at=(0, 1.08, 0.9), axis=(0, 0.95, 0.1), reach=0.9)
	FRONT = dict(top=(0.4, 0.6, 0.74), joint=(0.45, 0.47, 0.44), foot=(0.45, 0.62, 0.15), ground=(0.45, 0.74))
	BACK = dict(top=(0.42, -0.74, 0.76), joint=(0.49, -0.52, 0.46), foot=(0.48, -0.74, 0.15), ground=(0.48, -0.6))
	TAIL = [(0, -1.1, 0.72), (0, -1.5, 0.48), (0, -2.0, 0.28), (0, -2.5, 0.2), (0, -2.95, 0.26)]
	TAIL_BONES = 4
	TAIL_R = (0.2, 0.05)
	GAITS = {
		"Walk": dict(duty=0.62, exc=0.46, lift=0.13, flex=35, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.42, exc=0.58, lift=0.18, flex=50, phase={"BL": 0.0, "FR": 0.05, "BR": 0.5, "FL": 0.55}),
		"Flee": dict(duty=0.36, exc=0.7, lift=0.2, flex=55, phase={"BL": 0.0, "BR": 0.12, "FL": 0.48, "FR": 0.6}),
	}
	CLIPS = dict(Quad.CLIPS, Walk=20, Run=10, Flee=8)
	M = dict(look=10, nod=3, sway=4, bob=0.02, head_low=-6, pump=6, float=0.045, reach=5, run_neck=-3, flee_neck=-5, run_tail=(-9, -5, 2, 4),
		graze=dict(hips=-2, chest=-3, dz=-0.03, neck=-9, head=-1), jump=1.25, crouch=0.11, air_pitch=4, tuck=0.12, startle_tail=(10, 8, 6, 4),
		buck=8, twist=14, thrash=12, base=1.35, droop=-3, sag=-0.06)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.85, 0.88), (0, -0.4, 0.95), "Root"),
			"Spine": ((0, -0.4, 0.95), (0, 0.15, 0.97), "Hips"),
			"Chest": ((0, 0.15, 0.97), (0, 0.8, 0.92), "Spine"),
			"Neck": ((0, 0.8, 0.92), (0, 1.12, 0.92), "Chest"),
			"Head": ((0, 1.12, 0.92), (0, 1.95, 0.6), "Neck"),
			"Jaw": ((0, 1.35, 0.72), (0, 1.8, 0.56), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.14, 1.12, 1.14), (sx * 0.24, 1.02, 1.55), "Head")
		return self.tail_bones(self.leg_bones(B))

	def shape(self):
		add, W = self.add, self.torso_w(-0.5, 0.5)

		def shell(P):
			"""A dome with soft ridges between its bands, open below."""
			y = P[:, 1]
			ridge = 0.016 * np.cos((y + 0.05) * TAU / 0.17) * smoothstep(0.52, 0.4, np.abs(y + 0.05))
			rim = 0.028 * (smoothstep(0.05, 0.02, np.abs(y - 0.48)) + smoothstep(0.05, 0.02, np.abs(y + 0.58)))
			d = sd_ellipsoid(P, (0, -0.06, 0.82), (0.74, 1.18, 0.86)) - ridge - rim
			cut = 0.56 - P[:, 2] + 0.18 * (y + 0.05) ** 2 * 0.6
			k = 0.12
			h = np.maximum(k - np.abs(d - cut), 0) / k
			return np.maximum(d, cut) + h * h * k * 0.25
		add("belly", ell((0, -0.06, 0.76), (0.6, 1.02, 0.42)), 0, W, "skin")
		add("shell", shell, 0.03, W, "shell")
		self.limb("F", (0.19, 0.135, 0.1), 0.08, 0.7, low="skin", up="skin")
		self.limb("B", (0.21, 0.155, 0.105), 0.08, 0.7, low="skin", up="skin")
		self.muscle("elbow", "F", "Lower", (0.46, 0.44, 0.46), (0.45, 0.55, 0.28), 0.15, 0.125, 0.05, "skin")
		self.muscle("thigh", "B", "Upper", (0.44, -0.72, 0.72), (0.5, -0.56, 0.5), 0.25, 0.19, 0.08, "skin")
		self.add_tail(0.08)
		na, nb = (0, 0.75, 0.88), (0, 1.14, 0.92)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.6, 0, 1), 0.6 * np.clip((t - 0.65) / 0.35, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.33, 0.26), 0.1, neck_w, "skin")
		add("skull", ell((0, 1.28, 0.92), (0.215, 0.3, 0.22)), 0.08, H, "skin")
		add("snout", cone((0, 1.42, 0.85), (0, 1.98, 0.6), 0.165, 0.08), 0.1, H, "skin")
		add("nose", ell((0, 2.05, 0.585), (0.085, 0.06, 0.07)), 0.02, H, "nose")

		def jaw_w(P):
			j = smoothstep(1.35, 1.5, P[:, 1])
			return {"Jaw": j, "Head": 1 - j}
		add("jaw", cone((0, 1.36, 0.74), (0, 1.86, 0.55), 0.13, 0.06), 0.025, jaw_w, "skin")
		add("shield", ell((0, 1.33, 1.06), (0.185, 0.37, 0.1), rot_x(-22)), 0.03, H, "shield")
		for s, sx in SIDES.items():
			a, b = (sx * 0.14, 1.12, 1.14), (sx * 0.24, 1.02, 1.55)
			add("ear" + s, ell((sx * 0.2, 1.07, 1.37), (0.125, 0.055, 0.27), rot_y(sx * 14) @ rot_x(12)), 0.04, self.ear_w(a, b, "Ear" + s), "ear")
		for fb, s, sx, w, a, g in self.feet():
			add(f"paw{fb}{s}", ell((g[0], a[1] + 0.05, 0.1), (0.13, 0.17, 0.095)), 0.05, w, "skin")
			for j in (-1.5, -0.5, 0.5, 1.5):  # long digging claws in front, the middle two longest
				L = (0.18 if fb == "F" else 0.13) - 0.035 * (abs(j) - 0.5)
				add(f"toe{fb}{s}{j}", cone((g[0] + j * 0.062, a[1] + 0.12, 0.08), (g[0] + j * 0.07, a[1] + 0.19, 0.07), 0.05, 0.043), 0.02, w, "skin")
				add(f"claw{fb}{s}{j}", tube([(g[0] + j * 0.07, a[1] + 0.2, 0.08), (g[0] + j * 0.076, a[1] + 0.2 + 0.6 * L, 0.07), (g[0] + j * 0.08, a[1] + 0.2 + L, 0.032)], 0.036, 0.018, 8), 0.01, w, "claw", tau=0.012)

	def uv_scale(self, c):
		return 1.7 if c[1] > 1.0 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		nz = N[:, 2]
		once = lambda key, fn: self.once(key, P, fn)
		skin = region == "skin"
		col = np.tile(C["skin"], (len(P), 1))
		col = mix(col, C["shell"], 0.45 * skin * smoothstep(1.35, 1.95, y))
		col = mix(col, C["shell"], 0.35 * skin * (y < 0.95) * smoothstep(0.5, 0.15, z))
		# The shell: small plates on the shoulders and the rump, bands between.
		shell = region == "shell"
		c = mix(np.tile(C["shell"], (len(P), 1)), C["top"], smoothstep(0.0, 0.9, nz))
		mid = smoothstep(0.52, 0.46, np.abs(y + 0.05))
		ang = np.arctan2(x, z - 0.7)
		band = smoothstep(-0.35, -0.85, np.cos((y + 0.05) * TAU / 0.17))
		row = np.floor((y + 0.05) / 0.17 + 0.5)
		tooth = np.abs(((ang * 5.5 + 0.5 * (row % 2)) % 1.0) - 0.5) * 2
		groove = np.maximum(band, 0.55 * smoothstep(0.8, 0.94, tooth)) * mid
		u, v = ang * 5.0, y / 0.15
		vi = np.floor(v)
		q = np.hypot(((u + 0.5 * (vi % 2)) % 1.0) - 0.5, (v % 1.0) - 0.5)
		plates = smoothstep(0.36, 0.5, q) * (1 - mid) * 0.75
		c = mix(c, C["groove"], 0.8 * np.maximum(groove, plates))
		rim = smoothstep(0.045, 0.02, np.abs(np.abs(y + 0.05) - 0.53))
		c = mix(c, C["groove"], 0.5 * rim)
		c = mix(c, C["skin"], 0.5 * smoothstep(0.62, 0.54, z - 0.108 * (y + 0.05) ** 2))
		c = c * (0.86 + 0.28 * once("wear", lambda: fbm(P, 3.0, 3)))[:, None]  # worn unevenly
		col = np.where(shell[:, None], c, col)
		shield = region == "shield"
		q = np.hypot(((x / 0.13 + 0.5 * (np.floor(y / 0.12) % 2)) % 1.0) - 0.5, ((y / 0.12) % 1.0) - 0.5)
		col = np.where(shield[:, None], mix(mix(C["shell"], C["top"], smoothstep(0.2, 0.9, nz)), C["groove"], 0.6 * smoothstep(0.38, 0.5, q)), col)
		tail = region == "tail"
		s = self.tail_at(P)
		col = np.where(tail[:, None], mix(np.tile(C["shell"], (len(P), 1)), C["groove"], 0.7 * smoothstep(0.3, 0.75, np.cos(s * TAU * 11))), col)
		ear = region == "ear"
		col = np.where(ear[:, None], mix(np.tile(C["shell"], (len(P), 1)), C["ear"], smoothstep(-0.05, 0.35, N[:, 1])), col)
		# Scaly legs, creased and thinly haired skin.
		border, pick = once("scales", lambda: cells(P, 19))
		low = skin * (y < 0.95) * smoothstep(0.85, 0.5, z)
		col = mix(col, C["shell"] * (0.92 + 0.2 * pick)[:, None], 0.42 * low * smoothstep(0.03, 0.16, border))
		col = mix(col, C["groove"], 0.25 * skin * once("folds", lambda: folds(P, (0, 1.0, 0.2), 6)))
		hair = once("hair", lambda: fur(P, N, (0, -0.5, -1.0), 16, 0.2))
		col = col * (1 + 0.14 * skin * (hair - 0.5))[:, None]
		col = col * self.shade(N) * self.depth(P, N, 0.14)
		col = np.where((region == "claw")[:, None], C["claw"], col)
		nose = region == "nose"
		col = np.where(nose[:, None], C["nose"], col)
		for sx in SIDES.values():
			col = mix(col, C["nose"] * 0.4, nose * blob(P, (sx * 0.035, 2.1, 0.59), (0.022, 0.04, 0.02), 0.25))
		line = smoothstep(0.02, 0.008, np.abs(z - (0.745 - 0.36 * (y - 1.45)))) * smoothstep(1.46, 1.54, y) * (np.abs(x) > 0.03)
		col = mix(col, C["liner"], 0.6 * line * skin)
		return self.eye_liner(P, col, C["liner"], 1.3, 0.5)

	def eye_look(self, variant):
		# Lids halfway from skin to shell: the eye is nearly black and the band round it shell-coloured, so a lid in either would vanish.
		return dict(iris=self.COATS[variant]["iris"], pupil=26, ring=40, lid_rgb=mix(self.COATS[variant]["skin"], self.COATS[variant]["shell"], 0.5))

	def act(self, b, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Idle":  # sniffs the air
			sniff = spline(t * 72, ((0, 0), (22, 0), (32, 1), (50, 1), (60, 0), (72, 0)))
			self.turn(b, "Neck", Rx(9 * sniff))
			self.turn(b, "Head", Rx((9 + 2.5 * s(12)) * sniff))
		elif clip == "Startle":  # half curls up in the air
			tuck = spline(f, ((0, 0), (7, 0), (12, 1), (15, 1), (19, 0.2), (33, 0)))
			self.turn(b, "Chest", Rx(-9 * tuck))
			self.turn(b, "Neck", Rx(-26 * tuck))
			self.turn(b, "Head", Rx(-22 * tuck))
		elif clip == "Struggle":  # tucks its head and wriggles
			self.turn(b, "Hips", Ry(10 * s(1, 0.2)), (0, 0, 0.06))


if __name__ == "__main__":
	main(Armadillo)
