"""Farmerville iguana generator (Blender 5.x, run as a Python module). Options in zone6_common.py.

    /tmp/bvenv/bin/python assets/blender/iguana.py --preview

A big savannah iguana, about 5.5 studs from nose to tail tip and 1.5 to the top of its crest: sprawling legs with
long toes, a throat fan, a round cheek shield, a row of soft spines and a long banded tail. It walks with its
whole body swinging from side to side. Every toe ends in a long curved claw. The mouth is a real slot, so the Jaw
bone opens it, with a fleshy pink tongue inside (bones Tongue, TongueTip) that flicks out now and then in Idle and
licks at the ground in Graze. Variants: Green, Blue, Red, Yellow.
"""

from zone7_common import (SIDES, TAU, Z, Quad, Rx, Ry, Rz, Vector, blob, cone, const_w, ell, main, math, mix, np, pulse, rgb, rot_x, seg_t,
	smoothstep, spline, tube, waves)
from skin_detail import cells, folds

CLAW, TONGUE = 4, 5  # vertex kinds, after zone6_common's
SLOT_Y = 1.66  # the back of the mouth
TOES = tuple(zip((-38, -10, 18, 46, 78), (0.25, 0.29, 0.31, 0.29, 0.22)))  # degrees outwards, length
FLICKS = dict(Idle=(0.17, 0.3), Graze=(0.2, 0.42, 0.72))  # when the tongue comes out, as a share of the clip


def lips(y):
	"""Height of the line between the lips."""
	return 0.955 + 0.05 * smoothstep(1.75, 1.5, y)


def gape(y):
	"""Half the gap between the lips at rest."""
	return 0.013 + 0.006 * np.clip(y - SLOT_Y, 0, 0.5)


BASE = dict(claw=rgb(58, 46, 42), mouth=rgb(70, 56, 44), liner=rgb(60, 62, 44), iris=rgb(236, 158, 44))


class Iguana(Quad):
	SPECIES = "Iguana"
	VARIANTS = ["Green", "Blue", "Red", "Yellow"]
	COATS = {
		"Green": dict(BASE, coat=rgb(112, 164, 74), back=rgb(80, 130, 62), pale=rgb(206, 226, 142), band=rgb(74, 108, 62), crest=rgb(238, 158, 72), fan=rgb(240, 178, 92), shield=rgb(222, 240, 204)),
		"Blue": dict(BASE, coat=rgb(104, 160, 178), back=rgb(70, 122, 152), pale=rgb(196, 232, 222), band=rgb(48, 84, 126), crest=rgb(152, 222, 214), fan=rgb(132, 212, 206), shield=rgb(224, 244, 240), liner=rgb(38, 58, 80)),
		"Red": dict(BASE, coat=rgb(196, 102, 66), back=rgb(158, 70, 50), pale=rgb(248, 198, 142), band=rgb(110, 50, 48), crest=rgb(250, 196, 86), fan=rgb(248, 170, 82), shield=rgb(252, 224, 184), liner=rgb(80, 38, 36), iris=rgb(250, 210, 80)),
		"Yellow": dict(BASE, coat=rgb(226, 194, 98), back=rgb(200, 158, 68), pale=rgb(254, 242, 196), band=rgb(226, 138, 56), crest=rgb(255, 246, 214), fan=rgb(252, 160, 104), shield=rgb(255, 250, 232), liner=rgb(140, 86, 44), iris=rgb(206, 64, 52)),
	}
	VOXEL = 0.023
	TRIS = 3850
	MAX_TRIS = 5600  # with the claws and the tongue
	LO, HI = (-1.25, -3.75, -0.06), (1.25, 2.35, 1.75)
	SIZE = ((1.6, 2.4), (5.2, 6.0), (1.35, 1.75))
	SNOUT_Y, SNOUT_MAX = 2.0, 0.2
	FINS = ("crest", "fan")
	TOE, HEEL, SHIFT_MAX, SOLE = 0.3, -0.24, 0.12, 0.32
	LID = dict(open=50, low=-50, close=59, low_close=18, angry=11)  # the squint edge 9 degrees under the gaze: about 60% of the eye; the lower lid up 16%; a mild frown keeps the front corner open, for its white
	EYE = dict(r=0.095, sink=0.3, origin=(0.04, 1.68, 1.13), aim=(0.9, 0.14, 0.3), gaze=(0.9, 0.4, 0.12))
	NECK = dict(at=(0, 1.2, 0.86), axis=(0, 0.86, 0.5), reach=0.75)
	FRONT = dict(top=(0.26, 0.72, 0.68), joint=(0.7, 0.5, 0.72), foot=(0.78, 0.72, 0.17), ground=(0.82, 0.86))
	BACK = dict(top=(0.26, -0.78, 0.64), joint=(0.76, -0.5, 0.74), foot=(0.78, -0.82, 0.17), ground=(0.83, -0.68))
	TAIL = [(0, -0.95, 0.62), (0, -1.5, 0.5), (0, -2.1, 0.33), (0, -2.8, 0.18), (0, -3.5, 0.1)]
	TAIL_BONES = 5
	TAIL_R = (0.27, 0.055)
	GAITS = {
		"Walk": dict(duty=0.62, exc=0.72, lift=0.16, flex=30, phase={"BL": 0.0, "FR": 0.08, "BR": 0.5, "FL": 0.58}),
		"Run": dict(duty=0.46, exc=0.9, lift=0.22, flex=40, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}),
		"Flee": dict(duty=0.40, exc=1.05, lift=0.26, flex=45, phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
	}
	CLIPS = dict(Quad.CLIPS, Run=12, Flee=9)
	M = dict(look=11, nod=2, sway=0, bob=0.012, graze=dict(hips=-1, chest=-2, dz=-0.02, neck=-24, head=2), jump=0.42, crouch=0.14, air_pitch=8, tuck=0.06,
		buck=4, twist=17, thrash=22, base=1.5, droop=-11, sag=-0.07, float=0.03, pump=0, reach=0)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.85, 0.66), (0, -0.35, 0.68), "Root"),
			"Spine": ((0, -0.35, 0.68), (0, 0.25, 0.7), "Hips"),
			"Chest": ((0, 0.25, 0.7), (0, 0.85, 0.74), "Spine"),
			"Neck": ((0, 0.85, 0.74), (0, 1.4, 1.0), "Chest"),
			"Head": ((0, 1.4, 1.0), (0, 2.1, 1.02), "Neck"),
			"Jaw": ((0, 1.55, 0.93), (0, 2.05, 0.86), "Head"),
			"Tongue": ((0, 1.68, 0.95), (0, 1.9, 0.95), "Jaw"),
			"TongueTip": ((0, 1.9, 0.95), (0, 2.08, 0.95), "Tongue"),
		}
		return self.tail_bones(self.leg_bones(B))

	def shape(self):
		add, W = self.add, self.torso_w(-0.65, 0.55)
		add("barrel", ell((0, -0.1, 0.66), (0.4, 1.18, 0.35)), 0, W, "torso")
		add("shoulder", ell((0, 0.68, 0.7), (0.35, 0.42, 0.31)), 0.2, W, "torso")
		add("rump", ell((0, -0.78, 0.64), (0.33, 0.45, 0.29)), 0.2, W, "torso")
		self.add_tail(0.16)
		# Sprawling legs: full upper arms and thighs, thin wrists and ankles.
		self.limb("F", (0.15, 0.1, 0.062), 0.1, 0.7)
		self.limb("B", (0.17, 0.115, 0.066), 0.11, 0.7)
		self.muscle("arm", "F", "Upper", (0.34, 0.68, 0.7), (0.58, 0.55, 0.73), 0.135, 0.105, 0.07)
		self.muscle("forearm", "F", "Lower", (0.72, 0.54, 0.62), (0.76, 0.64, 0.38), 0.105, 0.07, 0.05)
		self.muscle("thigh", "B", "Upper", (0.36, -0.73, 0.66), (0.66, -0.56, 0.73), 0.175, 0.13, 0.08)
		self.muscle("calf", "B", "Lower", (0.77, -0.54, 0.62), (0.78, -0.7, 0.36), 0.12, 0.072, 0.05)
		na, nb = (0, 0.82, 0.76), (0, 1.42, 1.0)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc, wh = np.clip(1 - t / 0.55, 0, 1), 0.6 * np.clip((t - 0.7) / 0.3, 0, 1)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		H = const_w(Head=1)
		add("neck", cone(na, nb, 0.28, 0.235), 0.14, neck_w, "torso")

		def mouth_w(P):
			"""Below the lips the skin follows the jaw."""
			j = smoothstep(1.52, 1.7, P[:, 1]) * smoothstep(0.012, -0.012, P[:, 2] - lips(P[:, 1]))
			return {"Jaw": j, "Head": 1 - j}
		add("skull", ell((0, 1.62, 1.08), (0.25, 0.34, 0.21)), 0.1, mouth_w, "head")
		add("snout", cone((0, 1.76, 1.05), (0, 2.05, 1.0), 0.185, 0.135), 0.1, mouth_w, "head")
		add("jaw", cone((0, 1.58, 0.92), (0, 2.04, 0.88), 0.17, 0.085), 0.03, mouth_w, "jaw")
		for s, sx in SIDES.items():
			add("jowl" + s, ell((sx * 0.165, 1.5, 0.95), (0.13, 0.2, 0.17)), 0.07, mouth_w, "head")
			add("browridge" + s, cone((sx * 0.13, 1.56, 1.255), (sx * 0.14, 1.86, 1.2), 0.055, 0.045), 0.05, H, "head")
			add("fold" + s, cone((sx * 0.2, 1.22, 0.9), (sx * 0.24, 0.98, 0.72), 0.085, 0.09), 0.07, neck_w, "torso")
		add("fan", ell((0, 1.42, 0.65), (0.036, 0.28, 0.29), rot_x(-18)), 0.06, lambda P: {"Neck": np.full(len(P), 0.5), "Head": np.full(len(P), 0.5)}, "fan")
		# The crest: soft spines from the nape to the tail.
		tw = self.tail_w
		for i in range(24):
			y = 1.42 - i * 0.145
			L = (0.2 + 0.13 * math.sin(math.pi * min(1, i / 11))) * (1 if i < 12 else max(0.35, 1 - (i - 11) * 0.065))
			base = np.interp(y, [-2.1, -1.5, -0.95, -0.6, 0.0, 0.6, 0.9, 1.42], [0.5, 0.71, 0.88, 0.92, 0.99, 0.99, 1.02, 1.2])
			w = H if i == 0 else neck_w if y > 0.8 else W if y > -0.9 else tw
			add(f"spine{i}", tube([(0, y + 0.02, base - 0.05), (0, y - 0.05, base + 0.5 * L), (0, y - 0.18, base + L)], 0.055, 0.02, 8), 0.025, w, "crest", tau=0.015)
		for fb, s, sx, w, a, g in self.feet():
			add(f"palm{fb}{s}", ell((sx * 0.8, a[1] + 0.05, 0.085), (0.1, 0.14, 0.075)), 0.05, w, "leg")
			for j, (ang, L) in enumerate(TOES):
				q = math.radians(ang)
				d = (sx * math.sin(q) * L, math.cos(q) * L)
				add(f"toe{fb}{s}{j}", cone((sx * 0.8, a[1] + 0.08, 0.07), (sx * 0.8 + d[0], a[1] + 0.08 + d[1], 0.045), 0.046, 0.03), 0.018, w, "toe")

	def whole(self, P):
		"""The body without the mouth."""
		return super().sdf(P)

	def sdf(self, P):
		y, z = P[:, 1], P[:, 2]
		return np.maximum(self.whole(P), -np.maximum(np.abs(z - lips(y)) - gape(y), SLOT_Y - y))

	# -- claws and tongue: small sharp shapes, so they are their own pieces instead of parts of the body --
	def claws(self):
		"""(verts, faces, foot bone) of the twenty claws: out of the toe, over in an arch and down to a point."""
		n = 6
		for fb, s, sx, _, a, _ in self.feet():
			for ang, L in TOES:
				q = math.radians(ang)
				out = np.array([sx * math.sin(q), math.cos(q), 0.0])
				side, up = np.array([out[1], -out[0], 0.0]), np.array([0, 0, 1.0])
				toe = np.array([sx * 0.8, a[1] + 0.08, 0.0]) + out * L
				V, F = [], []
				for d, z, wide, tall in ((-0.03, 0.045, 0.022, 0.024), (0.045, 0.064, 0.022, 0.026), (0.105, 0.053, 0.017, 0.02)):
					for j in range(n):
						t = TAU * j / n
						V.append(toe + out * d + side * wide * math.cos(t) + up * (z + tall * math.sin(t)))
				V.append(toe + out * 0.175 + up * 0.012)
				for i in range(2):
					F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
				F += [(2 * n + j, 2 * n + (j + 1) % n, 3 * n) for j in range(n)]
				F.append(tuple(range(n - 1, -1, -1)))
				yield V, F, f"Leg{fb}{s}_Hoof"

	def tongue(self):
		"""A flat, fleshy tongue lying in the mouth, a little notched at the tip."""
		n = 8
		V, F = [], []
		rings = ((1.68, 0.05, 0.014), (1.78, 0.066, 0.02), (1.88, 0.066, 0.021), (1.97, 0.06, 0.02), (2.04, 0.048, 0.016), (2.08, 0.03, 0.01))
		for i, (y, wide, tall) in enumerate(rings):
			for j in range(n):
				t = TAU * j / n
				tip = 0.02 * abs(math.cos(t)) if i == len(rings) - 1 else 0
				V.append(np.array([wide * math.cos(t), y + tip, lips(y) - 0.006 + tall * math.sin(t)]))
		for i in range(len(rings) - 1):
			F += [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for j in range(n)]
		F += [tuple(range(n)), tuple(range(len(V) - 1, len(V) - 1 - n, -1))]
		return V, F

	def build_mesh(self):
		ob = super().build_mesh()
		me = ob.data
		V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
		self.own = {}  # vertex -> bone, of the claws
		kind = []

		def join(verts, faces, k):
			"""Faces turned outwards, whichever way round they were listed."""
			A, n = np.array(verts), len(V)
			vol = sum(float(A[f[0]] @ np.cross(A[f[i]], A[f[i + 1]])) for f in faces for i in range(1, len(f) - 1))
			V.extend(tuple(float(x) for x in v) for v in A)
			F.extend(tuple(n + i for i in (f if vol > 0 else f[::-1])) for f in faces)
			kind.extend([k] * len(A))
			return range(n, n + len(A))
		for verts, faces, bone in self.claws():
			self.own.update((i, bone) for i in join(verts, faces, CLAW))
		join(*self.tongue(), TONGUE)
		new = me.copy()
		new.clear_geometry()
		new.from_pydata(V, [], F)
		new.update()
		new.shade_smooth()
		ob.data = new
		me.user_clear()
		me.name = "Old"
		new.name = "Body"
		self.kind = np.concatenate([self.kind, kind])
		self.side = np.concatenate([self.side, np.full(len(kind), "")])
		return ob

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)  # leaves the claws and the tongue without weights
		for i, bone in self.own.items():
			ob.vertex_groups[bone].add([i], 1.0, "REPLACE")
		for i in np.nonzero(self.kind == TONGUE)[0]:
			y = ob.data.vertices[int(i)].co.y
			w, root = float(smoothstep(1.84, 1.98, y)), float(smoothstep(1.76, 1.69, y))  # the root stays in the mouth: the tongue stretches
			for b, v in (("Jaw", root), ("Tongue", 1 - w - root), ("TongueTip", w)):
				if v > 0.02:
					ob.vertex_groups[b].add([int(i)], v, "REPLACE")

	def paint_all(self, raster, variant):
		img = super().paint_all(raster, variant)
		P, N, M, K, _ = raster
		C = self.COATS[variant]
		own = M & (K == CLAW)
		p, nz = P[own], N[own][:, 2]
		c = np.tile(C["claw"], (len(p), 1)) * (0.8 + 0.55 * smoothstep(0.1, 0.9, nz))[:, None]  # a sheen along the top
		img[own] = mix(c, C["claw"] * 0.55, smoothstep(0.045, 0.015, p[:, 2]))
		own = M & (K == TONGUE)
		p = P[own]
		c = mix(rgb(222, 108, 116), rgb(190, 58, 78), smoothstep(1.85, 2.05, p[:, 1]))
		c = mix(c, c * 0.72, smoothstep(0.012, 0.003, np.abs(p[:, 0])) * (N[own][:, 2] > 0))  # the groove down the middle
		img[own] = c * (0.88 + 0.14 * smoothstep(-0.5, 0.8, N[own][:, 2]))[:, None]
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def uv_scale(self, c):
		return 1.7 if c[1] > 1.3 else 1.0

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		once = lambda key, fn: self.once(key, P, fn)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		col = np.tile(C["coat"], (len(P), 1))
		torso, tail, leg = region == "torso", region == "tail", np.isin(region, ["leg", "toe"])
		head = np.isin(region, ["head", "jaw"])
		col = mix(col, C["back"], 0.7 * (torso | tail | leg) * smoothstep(0.1, 0.9, nz))
		col = mix(col, C["pale"], 0.9 * (torso | tail) * smoothstep(-0.05, -0.6, nz))
		# Broken bars on the flanks, rings on the tail and the legs.
		bar = waves(y + 0.12 * np.sin(z * 9) + 0.05 * z, 2.6, 0.3) * smoothstep(0.42, 0.62, z) * smoothstep(1.02, 0.86, z) * smoothstep(-1.0, -0.8, y) * smoothstep(1.0, 0.8, y)
		col = mix(col, C["band"], 0.6 * bar * torso)
		ring = waves(y, 2.5, 0.46) * smoothstep(-1.15, -1.5, y)
		col = mix(col, C["band"], 0.85 * ring * tail)
		col = mix(col, C["band"], 0.4 * leg * waves(ax + z, 4.0, 0.35) * (z > 0.14))
		# Scales: small on the body, larger on the head, in rings along the tail.
		size = lambda Q, k: np.where((k == "head") | (k == "jaw"), 11.0, np.where(k == "tail", 13.0, 15.0))[:, None]
		border, pick = once("scales", lambda: cells(P * size(P, region), 1.0))
		skin = torso | tail | leg | head
		col = col * (1 + skin * (0.13 * (pick - 0.5) - 0.17 * smoothstep(0.14, 0.0, border)))[:, None]
		col = mix(col, C["pale"], 0.22 * (pick > 0.86) * skin * smoothstep(-0.2, 0.2, nz))
		col = mix(col, C["pale"], 0.6 * head * smoothstep(1.56, 1.72, y) * smoothstep(0.0, -0.03, z - lips(y)) + 0.35 * head * smoothstep(1.7, 2.1, y))
		crease = once("folds", lambda: folds(P, (0.2, 1.0, -0.3), 5))
		col = mix(col, C["band"], 0.3 * crease * torso * smoothstep(0.65, 0.95, y))
		col = col * self.shade(N) * self.depth(P, N, 0.14)
		for sx in SIDES.values():  # the round shield on the cheek
			d = blob(P, (sx * 0.28, 1.47, 0.95), (0.12, 0.08, 0.076), 0.12) * head
			rim = blob(P, (sx * 0.28, 1.47, 0.95), (0.18, 0.125, 0.12), 0.18) * head
			col = mix(col, C["band"], 0.6 * rim)
			col = mix(col, C["shield"], 0.85 * d)
			col = mix(col, C["mouth"], 0.8 * blob(P, (sx * 0.11, 2.14, 1.06), (0.035, 0.035, 0.028), 0.25) * head)
		# The lip line, and inside the mouth pink flesh, darker at the back.
		off = np.abs(z - lips(y))
		col = mix(col, C["mouth"], 0.85 * head * smoothstep(gape(y) + 0.02, gape(y) + 0.008, off) * smoothstep(1.55, 1.62, y))
		deep = once("mouth", lambda: -self.whole(P))
		inside = head * smoothstep(gape(y) + 0.012, gape(y) + 0.004, off) * smoothstep(SLOT_Y - 0.03, SLOT_Y, y) * smoothstep(0.012, 0.028, deep)
		col = mix(col, mix(rgb(96, 34, 42), rgb(196, 98, 102), smoothstep(SLOT_Y, 1.95, y)), inside)
		fan = region == "fan"
		col = np.where(fan[:, None], mix(C["fan"], C["fan"] * 0.82, waves(y + z, 7, 0.4)), col)
		crest = region == "crest"
		col = np.where(crest[:, None], mix(C["crest"] * 0.86, C["crest"], smoothstep(-0.2, 0.6, nz)), col)
		tip = (region == "toe") * smoothstep(0.24, 0.33, np.hypot(ax - 0.8, y - np.where(y > 0, 0.8, -0.74)))
		col = mix(col, C["band"], 0.5 * tip)
		return self.eye_liner(P, col, C["liner"], 1.2, 0.35)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=18, ring=40)  # room for white in the corners (zone7_common.paint_sclera)

	def air_follow(self, P, leg, dy=0.0, dz=0.0, pitch=0.0, **kw):
		"""Off the ground the feet stay nearly flat: hanging, the long claws would reach into it."""
		return super().air_follow(P, leg, dy=dy, dz=dz, pitch=0.25 * pitch, **kw)

	def act(self, b, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip in ("Walk", "Run", "Flee"):
			# The body snakes from side to side, the tail following in a wave.
			A = dict(Walk=11, Run=13, Flee=15)[clip]
			lift = dict(Walk=0.0, Run=0.03, Flee=0.06)[clip]
			b["Hips"] = (Rz(A * s(1, 0.18)), Vector((0, 0, lift + 0.012 * s(2))))
			b["Spine"] = (Rz(-A * s(1, 0.18)), None)
			b["Chest"] = (Rz(-A * s(1, 0.18)), None)
			b["Neck"] = (Rz(0.7 * A * s(1, 0.18)) @ Rx(3 if clip == "Walk" else 7), None)
			b["Head"] = (Rz(0.3 * A * s(1, 0.18)) @ Rx(-2 if clip == "Walk" else -5), None)
			for i in range(5):
				b[f"Tail{i + 1}"] = (Rz((A + 2 * i) * s(1, 0.05 - 0.14 * i)) @ Rx(-lift * 40 if i == 0 else 0), None)
		elif clip == "Idle":  # two quick bobs of the head
			bob = pulse(t, 0.5, 0.05) + pulse(t, 0.6, 0.05)
			self.turn(b, "Neck", Rx(13 * bob))
			self.turn(b, "Head", Rx(-7 * bob))
		elif clip == "Startle":  # rears its head, throat fan out, and whips its tail
			for i in range(5):
				b[f"Tail{i + 1}"] = (Rz(spline(f, ((0, 0), (6, 8), (12, -14), (18, 16), (23, -14), (28, 6), (33, 0)))), None)
		elif clip == "Struggle":  # rolls hard from side to side
			self.turn(b, "Hips", Ry(9 * s(1, 0.2)), (0, 0, 0.05))
			for i in range(5):
				b[f"Tail{i + 1}"] = (Rz((20 + 2 * i) * s(2, -0.13 * i)), None)
		elif clip == "Exhausted":  # flat on its belly, the tail limp
			for i in range(5):
				b[f"Tail{i + 1}"] = (Rz((3 + i) * s(1, -0.08 * i)) @ Rx(4 if i == 0 else 0), None)
		if clip == "Graze":
			self.turn(b, "Head", Rx(5 * s(4)))
		self.turn(b, "Jaw", Rx(2.6))  # lips together: the model needs a gap between them at rest
		self.flick(b, clip, f)

	def flick(self, b, clip, f):
		"""The tongue: out of the mouth in an eighth of a second, a dab down and up, and back in."""
		n = self.CLIPS[clip]
		out = dab = 0.0
		tilt, down, up = (21, 20, 34) if clip == "Graze" else (3, -22, 16)  # it laps along the ground
		for at in FLICKS.get(clip, ()):
			k = f - at * n
			out = max(out, spline(k, ((0, 0), (3, 1), (7, 0.94), (10, 0))) if 0 < k < 10 else 0.0)
			dab += spline(k, ((0, 0), (3, down), (6, up), (10, 0))) if 0 < k < 10 else 0.0
		if out <= 0:
			return
		self.turn(b, "Jaw", Rx(-11 * out))
		b["Tongue"] = (Rx(tilt * out), Vector((0, 0.34 * out, 0.006 * out)))
		b["TongueTip"] = (Rx(dab), Vector((0, 0.1 * out, 0)))


if __name__ == "__main__":
	main(Iguana)
