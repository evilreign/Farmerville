"""Farmerville baboon generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/baboon.py --preview

A big male baboon on all fours, 3.6 studs to the top of the head: a short square muzzle under a heavy brow, a thick
cape of fur over the shoulders and cheeks, long arms with real hands, a bright seat and a tail with its bend. It
picks food off the ground with one hand and eats it, and swats with both when it struggles.
Its coat is painted hair with real tufts standing off it (fur_tufts.py).
Variants: Olive, Golden, Silver, Black.
"""

from zone7_common import (SIDES, TAU, Quad, Rx, Ry, Rz, Vector, _len, blob, cone, const_w, ell, main, math, mix, np, pulse, rgb, rot_x, rot_y, rot_z, seg_t, smoothstep, spline)
from bird_common import sd_roundbox  # the one that turns
from fur_tufts import grow
from skin_detail import along, folds, fur, noise, strands

BASE = dict(face=rgb(92, 72, 74), hand=rgb(86, 68, 68), nose=rgb(58, 44, 46), seat=rgb(206, 124, 120), ridge=rgb(128, 104, 108), liner=rgb(48, 36, 38), iris=rgb(214, 138, 50))


class Baboon(Quad):
	SPECIES = "Baboon"
	VARIANTS = ["Olive", "Golden", "Silver", "Black"]
	COATS = {
		"Olive": dict(BASE, coat=rgb(134, 118, 78), cape=rgb(100, 86, 54), tip=rgb(178, 158, 96), pale=rgb(190, 172, 126)),
		"Golden": dict(BASE, coat=rgb(204, 164, 100), cape=rgb(184, 140, 78), tip=rgb(232, 200, 140), pale=rgb(240, 222, 184), face=rgb(122, 86, 80), hand=rgb(116, 84, 78), ridge=rgb(162, 122, 114)),
		"Silver": dict(BASE, coat=rgb(170, 164, 166), cape=rgb(222, 220, 224), tip=rgb(250, 250, 252), pale=rgb(214, 208, 208), face=rgb(238, 158, 148), hand=rgb(128, 108, 112), nose=rgb(190, 100, 100),
			ridge=rgb(250, 188, 176), seat=rgb(244, 112, 124), liner=rgb(124, 76, 76)),
		"Black": dict(BASE, coat=rgb(80, 68, 70), cape=rgb(62, 53, 58), tip=rgb(108, 92, 92), pale=rgb(122, 106, 102), face=rgb(60, 50, 56), hand=rgb(48, 40, 46), nose=rgb(36, 29, 34),
			ridge=rgb(122, 142, 186), seat=rgb(226, 98, 112), liner=rgb(30, 24, 30), iris=rgb(240, 172, 60)),
	}
	VOXEL = 0.027
	TRIS = 3250
	TUFTS = 650
	MAX_TRIS = 6500  # with the tufts
	TEX_RES = 720  # fine enough for hairs
	LO, HI = (-1.05, -2.6, -0.06), (1.05, 2.7, 3.8)
	SIZE = ((1.3, 1.9), (4.3, 5.1), (3.2, 3.75))
	FINS = ("cape", "ear")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.31, -0.29, 0.18, 0.36
	EYE = dict(r=0.076, sink=0.34, origin=(0.115, 1.5, 3.05), aim=(0.12, 1, 0.02), gaze=(0.22, 0.97, 0.02))
	# The eyes face forward under the brow, where the lid kit's lids can't hide, so these are the classic lids: the
	# squint edge 10 degrees under the gaze (about 60% of the eye), in pale lid_tone colours.
	LID = dict(Quad.LID, close=60, angry=16)
	SCLERA = dict(step=5)  # coarser steps in the eyes (zone7_common.paint_sclera): the Golden coat is at the file size limit
	LID_TONE = dict(Olive=rgb(228, 218, 200), Golden=rgb(236, 224, 206), Silver=rgb(246, 238, 236), Black=rgb(206, 196, 192))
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
			"Head": ((0, 1.25, 2.88), (0, 2.0, 2.86), "Neck"),
			"Jaw": ((0, 1.5, 2.72), (0, 1.95, 2.64), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.38, 1.35, 3.12), (sx * 0.52, 1.28, 3.24), "Head")
		return self.tail_bones(self.leg_bones(B))

	def shape(self):
		add, W, muscle = self.add, self.torso_w(-0.7, 0.5), self.muscle
		# A deep chest, a narrow waist and a back that slopes down to the tail.
		add("barrel", cone((0, -0.75, 2.02), (0, 0.5, 2.2), 0.4, 0.5), 0, W, "torso")
		add("chest", ell((0, 0.66, 2.16), (0.42, 0.48, 0.58)), 0.22, W, "torso")
		add("rump", ell((0, -1.02, 2.0), (0.38, 0.36, 0.38)), 0.18, W, "torso")
		self.limb("F", (0.2, 0.118, 0.082), 0.12)
		self.limb("B", (0.24, 0.13, 0.085), 0.14)
		muscle("shoulder", "F", "Upper", (0.4, 0.7, 2.16), (0.44, 0.58, 1.66), 0.25, 0.155, 0.12)
		muscle("elbow", "F", "Lower", (0.43, 0.44, 1.24), (0.43, 0.48, 1.12), 0.115, 0.11, 0.05)
		muscle("forearm", "F", "Lower", (0.44, 0.54, 1.08), (0.43, 0.6, 0.66), 0.15, 0.1, 0.06)
		muscle("thigh", "B", "Upper", (0.34, -0.96, 1.86), (0.41, -0.72, 1.32), 0.3, 0.19, 0.12)
		muscle("knee", "B", "Upper", (0.42, -0.6, 1.14), (0.42, -0.6, 1.04), 0.13, 0.125, 0.05)
		muscle("calf", "B", "Lower", (0.42, -0.76, 0.98), (0.41, -0.9, 0.58), 0.14, 0.09, 0.06)
		self.add_tail(0.08)
		add("tuft", ell((0, -2.32, 0.98), (0.085, 0.09, 0.18)), 0.06, const_w(Tail3=1), "tail")
		na, nb = (0, 0.8, 2.5), (0, 1.3, 2.95)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.55, 0, 1), 0.6 * np.clip((t - 0.7) / 0.3, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.42, 0.34), 0.2, neck_w, "torso")
		# The cape: one thick coat over neck, shoulders and upper arms, ending in ragged points.
		add("mantle", ell((0, 0.5, 2.48), (0.53, 0.82, 0.43), rot_x(18)), 0.2, W, "cape")
		add("nape", ell((0, 1.08, 2.82), (0.4, 0.42, 0.38)), 0.2, neck_w, "cape")
		for i in range(12):
			a = math.radians(-120 + 240 * (i + 0.5) / 12)
			c, s_ = math.cos(a), math.sin(a)
			p = (0.44 * s_, 0.06 - 0.1 * c + 0.22 * abs(s_) ** 3, 2.31 + 0.3 * c)
			q = (p[0] * 1.1, p[1] - 0.34 - 0.07 * (i % 2), p[2] - 0.2 + 0.06 * c)
			add(f"lock{i}", cone(p, q, 0.12, 0.03), 0.1, W, "cape")
		# The head: a low skull behind a heavy brow, and a short square muzzle with a ridge down each side.
		add("skull", ell((0, 1.42, 3.05), (0.35, 0.4, 0.36)), 0.12, H, "fur")
		add("brow", cone((-0.17, 1.76, 3.17), (0.17, 1.76, 3.17), 0.085, 0.085), 0.07, H, "fur")
		add("muzzle", lambda P: sd_roundbox(P, (0, 1.78, 2.87), (0.18, 0.24, 0.152), 0.115, rot_x(-10)), 0.08, H, "face")
		add("nose", ell((0, 2.01, 2.875), (0.12, 0.075, 0.085)), 0.04, H, "nose")

		def jaw_w(P):
			j = smoothstep(1.5, 1.68, P[:, 1])
			return {"Jaw": j, "Head": 1 - j}
		add("jaw", cone((0, 1.55, 2.72), (0, 1.825, 2.715), 0.175, 0.115), 0.035, jaw_w, "face")
		for s, sx in SIDES.items():
			add("ridge" + s, cone((sx * 0.112, 1.78, 3.0), (sx * 0.105, 1.93, 2.965), 0.06, 0.05), 0.035, H, "face")
			add("cheek" + s, cone((sx * 0.24, 1.5, 2.95), (sx * 0.2, 1.72, 2.92), 0.15, 0.1), 0.08, H, "fur")
			# Whiskers swept back over the cheeks.
			add("ruff" + s, ell((sx * 0.33, 1.26, 2.9), (0.15, 0.27, 0.32), rot_z(sx * 16)), 0.1, H, "cape")
			for i, (y, z) in enumerate(((1.16, 3.06), (1.1, 2.84), (1.16, 2.64))):
				add(f"wisp{s}{i}", cone((sx * 0.38, y + 0.08, z), (sx * 0.5, y - 0.2, z - 0.06), 0.1, 0.028), 0.07, H, "cape")
			a, b = (sx * 0.3, 1.4, 3.14), (sx * 0.44, 1.34, 3.22)
			add("ear" + s, ell((sx * 0.35, 1.45, 3.17), (0.075, 0.055, 0.11), rot_y(sx * 18)), 0.025, self.ear_w(a, b, "Ear" + s), "ear")
			add("seat" + s, ell((sx * 0.12, -1.36, 1.92), (0.115, 0.06, 0.15)), 0.035, const_w(Hips=1), "seat")
		for fb, s, sx, w, a, g in self.feet():
			x = g[0]
			add(f"palm{fb}{s}", ell((x, a[1] + 0.05, 0.085), (0.125, 0.2, 0.082)), 0.05, w, "hand")
			for j in (-1.5, -0.5, 0.5, 1.5):
				add(f"finger{fb}{s}{j}", cone((x + j * 0.062, a[1] + 0.18, 0.07), (x + j * 0.08, a[1] + 0.43 - 0.03 * abs(j), 0.04), 0.044, 0.032), 0.015, w, "hand")
			add(f"thumb{fb}{s}", cone((x - sx * 0.08, a[1] + 0.02, 0.07), (x - sx * 0.2, a[1] + 0.15, 0.045), 0.047, 0.033), 0.025, w, "hand")

	def uv_scale(self, c):
		return 1.8 if c[1] > 1.45 and c[2] > 2.3 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax = np.abs(x)
		once = lambda key, fn: self.once(key, P, fn)
		col = np.tile(C["coat"], (len(P), 1))
		torso, leg, tail = region == "torso", region == "leg", region == "tail"
		col = mix(col, C["pale"], 0.7 * torso * smoothstep(-0.1, -0.7, N[:, 2]))
		col = mix(col, C["pale"], 0.4 * leg * smoothstep(0.2, 0.8, -N[:, 0] * np.sign(x)))
		col = mix(col, C["hand"], 0.85 * leg * smoothstep(0.42, 0.24, z))
		col = mix(col, C["cape"], 0.6 * tail * smoothstep(1.5, 1.0, z))
		cape, fur_ = region == "cape", region == "fur"
		col = np.where((cape | fur_)[:, None], C["cape"], col)
		col = mix(col, C["tip"], 0.45 * cape * smoothstep(0.35, -0.3, y))
		col = mix(col, C["pale"], 0.5 * (cape | fur_) * blob(np.stack([ax, y, z], 1), (0.36, 1.34, 2.86), (0.2, 0.3, 0.26), 0.6))
		# Hair: down the legs, back over the body, away from the face. Coarse locks, fine hairs in them, and the
		# banded hairs of a baboon, which fleck the coat with the tip colour.
		lie = self.lie(P, region)
		hair = once("hair", lambda: smoothstep(0.28, 0.72, strands(P, along(lie, N), 40, 0.26, 0, 16)))
		lock = once("lock", lambda: smoothstep(0.25, 0.75, strands(P, along(lie, N), 17, 0.42, 9, 12)))
		fleck = once("fleck", lambda: smoothstep(0.52, 0.8, fur(P, N, lie, 34, 0.1, 4)) * smoothstep(0.3, 0.6, noise(P, 5, 2)))
		coat = torso | leg | tail | cape | fur_
		amount = np.where(cape | fur_, 1.0, 0.75) * coat * smoothstep(0.24, 0.5, z)
		col = col * (1 + amount * (0.42 * (hair - 0.5) + 0.3 * (lock - 0.5)))[:, None]
		col = mix(col, C["tip"], amount * np.clip(0.3 * hair * lock + 0.25 * fleck, 0, 0.6))
		# The bare face: round the eyes and down the muzzle, paler on the ridges.
		col = mix(col, C["face"], fur_ * blob(P, (0, 1.84, 2.99), (0.27, 0.2, 0.15), 0.12))
		face = region == "face"
		f = mix(np.tile(C["face"], (len(P), 1)), C["ridge"], 0.55 * blob(P, (0, 1.88, 3.02), (0.19, 0.17, 0.09), 0.5) * smoothstep(0.03, 0.08, ax))
		groove = once("groove", lambda: folds(P, (1.0, 0, 0.6), 11, 2, 0.12))
		f = mix(f, C["face"] * 0.7, 0.4 * groove * smoothstep(0.05, 0.1, ax) * smoothstep(1.75, 1.84, y) * smoothstep(2.03, 1.96, y))
		col = np.where(face[:, None], f, col)
		col = col * self.shade(N) * self.depth(P, N)
		nose = region == "nose"
		col = np.where(nose[:, None], C["nose"], col)
		for sx in SIDES.values():
			col = mix(col, C["nose"] * 0.4, nose * blob(P, (sx * 0.052, 2.075, 2.88), (0.032, 0.05, 0.03), 0.25))
		mz = 2.765 - 0.06 * (y - 1.8)
		col = mix(col, C["liner"], 0.7 * face * smoothstep(0.02, 0.008, np.abs(z - mz)) * smoothstep(1.64, 1.7, y))
		col = np.where((region == "hand")[:, None], C["hand"] * self.shade(N) * self.depth(P, N, 0.08, 0.7), col)
		col = np.where((region == "seat")[:, None], C["seat"], col)
		col = np.where((region == "ear")[:, None], mix(C["face"], C["face"] * 0.7, smoothstep(0.2, 0.6, N[:, 1])), col)
		return self.eye_liner(P, col, C["liner"], 1.25, 0.6)

	@staticmethod
	def lie(P, region):
		"""The way the hair lies at each point."""
		down = np.isin(region, ("leg", "tail"))
		D = np.where(down[:, None], (0, -0.25, -1.0), (0, -1.0, -0.45))
		side = np.stack([np.sign(P[:, 0]) * 0.7, np.full(len(P), -1.0), np.full(len(P), -0.35)], 1)
		return np.where((region == "cape")[:, None] & (np.abs(P[:, 0]) > 0.15)[:, None] & (P[:, 1] > 0.95)[:, None], side, D)

	# -- tufts --
	def tuft_sites(self, P, N):
		"""Where the tufts grow, how long they are and how they lie."""
		region = self.regions(P)
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		length = np.select([on("cape"), on("fur"), on("torso"), on("tail")], [0.33, 0.17, 0.24, 0.16], 0.17)
		chance = np.select([on("cape"), on("fur"), on("torso"), on("tail"), on("leg")], [0.75, 1.0, 0.42, 0.3, 0.32], 0.0)
		head = (on("cape") | on("fur")) & (y > 1.0)  # shorter and closer together on the head and cheeks
		length = np.where(head, 0.18, length)
		chance = np.where(head, 1.0, chance)
		chance = chance * smoothstep(0.5, 0.9, z)  # short hair on the shins
		bare = blob(P, (0, 1.9, 2.95), (0.34, 0.27, 0.36), 0.05)  # the face, and room round the eyes
		chance = np.where(bare > 0.05, 0, chance)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region in ("ear", "seat")], 0)
		chance = np.where(bald < 0.05, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 2.4 * e["r"], 0, chance)
		return chance, length * np.where(on("leg"), 0.75 + 0.25 * smoothstep(1.2, 2.0, z), 1), self.lie(P, region)

	def make_material(self, path):
		"""The tufts grow once the texture is painted: they take their colour from it."""
		body = (self.kind == 0)
		me, self.root_at = grow(self.ob.data, body, self.TUFTS, self.tuft_sites, width=0.3, lift=0.2)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.zeros(more, int)])
		self.side = np.concatenate([self.side, np.array([""] * more, self.side.dtype)])
		return super().make_material(path)

	def skin(self, ob, arm):
		"""A tuft moves with the skin it is rooted in."""
		at = np.array([v.co[:] for v in ob.data.vertices], np.float32)
		ob.data.vertices.foreach_set("co", self.root_at.astype(np.float32).ravel())
		super().skin(ob, arm)
		ob.data.vertices.foreach_set("co", at.ravel())
		ob.data.update()

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=23, ring=46)  # room for white in the corners (zone7_common.paint_sclera)

	def lid_tone(self, variant):
		"""Baboons really have pale lids, which stand out against the dark muzzle and the amber eye alike."""
		return self.LID_TONE[variant]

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
			mouth = M @ Vector((0.05, 1.93, 2.5))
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
