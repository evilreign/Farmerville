"""Farmerville Psittacosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/psittacosaurus.py --preview     # options in zone6_common.py and dino_common.py

The "parrot lizard": a stout little plant eater on two strong legs. Its skull is a tall, short box, flat on top, with a deep
narrow parrot beak whose front edge is almost upright, small nostrils high over it, large eyes in the middle of the skull and
cheek bones that flare out sideways to a point, so that the head is a wide triangle from the front. No frill. A thick neck,
short sturdy arms with three fingers and a tiny fourth, four toes, a thick tail, and on the front half of the tail a loose
fan of a few long, curved quills of smooth horn. The quills stand on bones of their own (Quill1..5, two on each), so that it
can raise and rattle them.
"""

from dino_common import *
from dino_common import _len
from w2z4_mesh import drop_loose

BIG = 1.12  # the head is drawn with a skull of length 1 (a from 0 at the back to 1 at the beak), and built this much larger
HEAD_AT, TILT = (2.08, 3.2), 10
# The skull as a loft: (a, b, half width, up, down, squareness). Measured from the skull A.M. 6254.
SKULL = [(-0.04, 0.06, 0.17, 0.17, 0.2, 2.2), (0.12, 0.09, 0.24, 0.258, 0.24, 2.5), (0.3, 0.1, 0.268, 0.285, 0.24, 2.9), (0.47, 0.1, 0.256, 0.295, 0.22, 2.9),
	(0.62, 0.1, 0.2, 0.29, 0.22, 2.6), (0.74, 0.09, 0.15, 0.27, 0.22, 2.3), (0.83, 0.07, 0.115, 0.225, 0.21, 2.1), (0.9, 0.05, 0.08, 0.15, 0.17, 2.0)]
JAW = [(0.08, -0.2, 0.16, 0.1, 0.1, 2.2), (0.27, -0.23, 0.195, 0.12, 0.155, 2.3), (0.45, -0.24, 0.186, 0.12, 0.175, 2.3), (0.62, -0.235, 0.14, 0.11, 0.17, 2.2),
	(0.76, -0.225, 0.1, 0.1, 0.13, 2.0), (0.865, -0.215, 0.064, 0.06, 0.08, 2.0)]
# Beak: a tube down the front of the face, (a, b, radius), squeezed from side to side.
BEAK, BEAK_FLAT = [(0.74, 0.17, 0.17), (0.828, 0.07, 0.17), (0.865, -0.04, 0.142), (0.905, -0.14, 0.098), (0.94, -0.215, 0.05)], 0.56

# The quills, front to back: place along the tail (y), lean back and to its left (degrees), length, bend
QUILLS = [(-0.76, 10, 5, 1.16, 0.62), (-0.9, 19, -8, 1.36, 0.48), (-1.05, 20, 3, 1.18, 0.6), (-1.19, 28, -4, 1.42, 0.44), (-1.34, 30, 10, 1.2, 0.56), (-1.48, 37, -6, 1.34, 0.44),
	(-1.63, 36, 4, 1.04, 0.5), (-1.78, 40, -9, 1.1, 0.4), (-1.94, 41, 7, 0.86, 0.44), (-2.1, 47, -3, 0.88, 0.32)]
QUILL_R = 0.047

# The right hand: palm inwards and back. Fingers, inner first: place across the palm, splay, length, radius, claw (length, radius)
WRIST = np.array([0.5, 1.33, 1.35])
HAND = unit((-0.06, 0.6, -0.8))
AHEAD = unit((-0.25, 0.75, 0.58))
FINGERS = [(0.085, 0.45, 0.19, 0.048, (0.11, 0.036)), (0.012, 0.06, 0.26, 0.05, (0.12, 0.037)), (-0.064, -0.34, 0.21, 0.046, (0.105, 0.034)), (-0.11, -0.9, 0.1, 0.036, None)]


def scaled(pts, k=BIG):
	return tuple(tuple(v * k for v in p) for p in pts)


def head_point(a, b):
	"""(y, z) of a point of the drawn head."""
	t = math.radians(TILT)
	return HEAD_AT[0] + BIG * (a * math.cos(t) + b * math.sin(t)), HEAD_AT[1] + BIG * (b * math.cos(t) - a * math.sin(t))


def flat_toes(gaits, k=0.72):
	"""Its toes are long against its low legs: they hang less in the swing, or the claws would touch the ground."""
	for g in gaits.values():
		g["back"]["paw"] = [(t, k * v if t >= 1 else v) for t, v in g["back"]["paw"]]
	return gaits


class Psittacosaurus(Dino):
	SPECIES = "Psittacosaurus"
	VARIANTS = ["MossBrown", "LeafGreen", "Ochre", "DuskyRed"]
	# tail tip, tail, hips (5), belly, chest (8), neck, skull
	SPINE = [(-3.33, 1.7, 0.06, 0.06, 0.06), (-2.7, 1.63, 0.105, 0.12, 0.12), (-2.0, 1.63, 0.165, 0.19, 0.2), (-1.35, 1.7, 0.27, 0.29, 0.34),
		(-0.75, 1.82, 0.41, 0.38, 0.52), (-0.2, 1.93, 0.54, 0.44, 0.68), (0.35, 2.02, 0.6, 0.45, 0.8), (0.85, 2.15, 0.57, 0.45, 0.74),
		(1.25, 2.36, 0.48, 0.41, 0.6), (1.55, 2.62, 0.41, 0.37, 0.5), (1.8, 2.91, 0.37, 0.34, 0.42), (2.04, 3.14, 0.33, 0.3, 0.35), (2.3, 3.21, 0.27, 0.25, 0.27)]
	TAIL_CUTS = (4.4, 3.5, 2.6, 1.7, 0.8)
	FORE_CUTS = (5.6, 6.8, 8.0, 9.0, 10.0, 11.1)
	RIBS = (5.4, 7.8)
	HIND = dict(x=0.4, top=(-0.1, 1.75), knee=(0.36, 1.2), ankle=(-0.2, 0.56), ball=(0.08, 0.13), ground=0.22, toe=0.16, soft=(0.14, 0.09, 0.06, 0.04))
	ARM = dict(top=(0.45, 1.12, 2.0), joint=(0.56, 0.94, 1.62), foot=tuple(WRIST), tip=tuple(WRIST + 0.26 * HAND), soft=0.055)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 1.0 * BIG
	LIP = scaled([(0.66, -0.1), (0.76, -0.102), (0.85, -0.122), (0.9, -0.17), (0.945, -0.245), (1.03, -0.4)])
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET = (0.2, -0.13), (0.05, 0.05), 0.12
	GAPE = 24
	NOSTRILS = (0.13, 0.845 * BIG, 0.2 * BIG, 0.036, 0.024, -50)
	VOXEL = 0.026
	LO, HI = (-1.05, -3.7, -0.08), (1.05, 3.5, 3.9)
	SIZE = ((1.0, 2.0), (6.3, 6.8), (3.45, 3.8))
	IRIS, PUPIL = 60, 21  # as on the life-size model: olive yellow, with a small round pupil
	SCALE = 0.021
	EMBOSS = 0.42
	TRIS = 4800
	TOE, HEEL, SOLE = 0.5, -0.2, 0.55
	EYE = dict(r=0.09, sink=0.62, origin=(0.02, *head_point(0.47, 0.2)), aim=(1, 0.05, 0.1), gaze=(0.93, 0.36, 0.05))
	HEAD_LOOK = (0, 0.0, -0.12, 1.7)
	SNOUT_Y, SNOUT_MAX = 2.95, 0.12
	NECK = dict(at=(0, 1.7, 2.8), axis=(0, 0.66, 0.75), reach=0.7)
	GAIT = flat_toes(two_legs(1.75, walk=(24, 0.62, 0.62, 0.085), run=(14, 0.4, 0.74, 0.14), flee=(11, 0.34, 0.84, 0.17), track=0.04))
	KNEE_MIN, ANKLE_MIN = 58, 66
	M = dict(look=17, tail=5, breath=0.8,
		walk=dict(bob=0.022, pump=3, tail=5),
		run=dict(bob=0.035, pitch=-6, neck=-10, tail=5, lift=2, arm=10, fore=2),  # the arms are held forward, clear of the knees
		flee=dict(bob=0.045, pitch=-10, neck=-18, tail=6, lift=3, arm=16, fore=0),
		graze=dict(hips=-34, chest=-10, neck=-52, head=8, crouch=0.14, up=0.14),
		startle=dict(jump=0.235, crouch=0.09, pitch=7, neck=8),
		exhausted=dict(neck=-30, head=6))
	FOLD_X = 0.06
	FOLDS = [
		([(1.98, 3.4), (1.88, 3.15), (1.94, 2.9), (2.1, 2.72)], 0.026, 0.04, 1),  # behind the jaw
		([(1.6, 3.0), (1.56, 2.69), (1.68, 2.4)], 0.028, 0.045, 1),  # neck
		([(1.3, 2.7), (1.22, 2.4), (1.34, 2.05)], 0.026, 0.045, 1),
		([(0.95, 2.45), (0.78, 2.15), (0.76, 1.85), (0.88, 1.6)], 0.032, 0.05, 1),  # behind the shoulder
		([(0.42, 2.1), (0.52, 1.8), (0.5, 1.5), (0.36, 1.32)], 0.028, 0.05, -1),  # in front of the thigh
		([(-0.02, 1.12), (0.2, 1.04), (0.46, 1.06)], 0.016, 0.035, 1),  # knee
		([(-0.36, 0.74), (-0.18, 0.68), (0.04, 0.74)], 0.016, 0.03, 1),  # ankle
	]
	COATS = {
		"MossBrown": dict(hide=rgb(128, 100, 56), back=rgb(66, 56, 34), belly=rgb(222, 196, 144), band=rgb(56, 48, 30), mask=rgb(48, 40, 30), dark=rgb(38, 30, 22), lid=rgb(142, 114, 70),
			iris=rgb(158, 126, 42), inner=rgb(194, 164, 74), claw=rgb(64, 54, 44), beak=rgb(168, 126, 74), quill=rgb(196, 156, 88)),
		"LeafGreen": dict(hide=rgb(116, 124, 66), back=rgb(62, 70, 40), belly=rgb(212, 208, 152), band=rgb(48, 56, 34), mask=rgb(42, 48, 32), dark=rgb(30, 34, 22), lid=rgb(132, 138, 80),
			iris=rgb(156, 134, 44), inner=rgb(192, 172, 78), claw=rgb(58, 56, 46), beak=rgb(170, 142, 88), quill=rgb(202, 184, 122)),
		"Ochre": dict(hide=rgb(196, 142, 68), back=rgb(128, 82, 38), belly=rgb(240, 212, 152), band=rgb(112, 68, 32), mask=rgb(82, 52, 32), dark=rgb(62, 40, 24), lid=rgb(196, 146, 82),
			iris=rgb(172, 126, 40), inner=rgb(210, 168, 80), claw=rgb(74, 58, 44), beak=rgb(120, 92, 64), quill=rgb(222, 186, 116)),
		"DuskyRed": dict(hide=rgb(142, 80, 58), back=rgb(80, 44, 36), belly=rgb(222, 172, 134), band=rgb(66, 32, 30), mask=rgb(50, 28, 28), dark=rgb(42, 22, 20), lid=rgb(158, 92, 68),
			iris=rgb(166, 126, 46), inner=rgb(204, 166, 80), claw=rgb(58, 46, 42), beak=rgb(134, 104, 80), quill=rgb(212, 174, 128)),
	}

	# -- the head, drawn at its own size --
	def own_ab(self, P):
		a, b = self.head_ab(P)
		return a / BIG, b / BIG

	def head(self, name, c, r, k=0.1, **kw):
		super().head(name, *scaled((c, r)), k, **kw)

	def loft(self, stations):
		"""A Trunk that runs along the head."""
		T = Trunk(stations)

		def f(P):
			a, b = self.own_ab(P)
			return T(np.stack([P[:, 0] / BIG, a, b], 1)) * BIG
		return f

	def beak_sdf(self, P):
		fine = self.once("beakline", np.zeros((1, 3)), lambda: smooth_path([(0, a, b, r) for a, b, r in scaled(BEAK)], 20))
		a, b = self.head_ab(P)
		return sd_polyline(np.stack([P[:, 0] / BEAK_FLAT, a, b], 1), fine[:, :3], fine[:, 3])[0] * (BEAK_FLAT + 1) / 2

	# -- anatomy --
	def parts(self):
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.09, "thighL": 0.13, "thighR": 0.13, "hamL": 0.12, "hamR": 0.12}.get(p.name, p.tau)
		return out

	def shape(self):
		H = self.HIND
		self.add("tailtip", cone((0, -3.3, 1.7), (0, -3.46, 1.712), 0.058, 0.028), 0.03, self.axis_w, "torso")
		self.hind_leg((0.47, 0.27), 0.255, (0.225, 0.14), (0.14, 0.135), flat=0.72, k=0.18, lean=0.06)
		self.arm_parts((0.21, 0.145), (0.145, 0.1), k=0.14)
		for s, sx in SIDES.items():
			w, x, a = self.leg_w("B" + s), sx * H["x"], self.arm_w(s)
			self.add("ham" + s, ell((sx * 0.26, -0.45, 1.68), (0.22, 0.5, 0.32), rot_x(8)), 0.22, w, "torso", 0.08)
			self.add("heel" + s, ell((x, -0.235, 0.58), (0.105, 0.115, 0.14)), 0.07, w, "leg")
			self.add("shoulder" + s, ell((sx * 0.36, 1.08, 2.04), (0.2, 0.28, 0.36), rot_x(20)), 0.18, a, "torso", 0.07)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.03, 0.0), (0.135, 0.15, 0.155)), 0.07, a, "arm")
		# Four toes: three that carry it and a short inner one.
		self.toes("B", [(-62, 0.23), (-24, 0.38), (5, 0.46), (34, 0.37)], (0.1, 0.074), k=0.022, claw=(0.155, 0.057), pad=(0.165, 0.19, 0.13))
		self.hands()
		self.add("skull", self.loft(SKULL), 0.14, self.head_w, "head")
		self.head("brow", (0.19, 0.5, 0.29), (0.07, 0.17, 0.055), 0.07, rot=-4, pair=True)
		self.head("cheek", (0.12, 0.46, -0.1), (0.11, 0.2, 0.14), 0.08, pair=True)
		# Cheek bones: out, down and back to a point.
		for sx in (-1, 1):
			self.add("jugal", tube([self.hp(sx * x, a, b) for x, a, b in scaled(((0.15, 0.48, 0.0), (0.29, 0.37, -0.07), (0.46, 0.26, -0.15)))], np.array((0.15, 0.115, 0.045)) * BIG), 0.12, const_w(Head=1), "head")
		self.add("jaw", self.loft(JAW), 0.05, self.head_w, "jaw")
		self.add("beak", self.beak_sdf, 0.1, self.head_w, "beak")

	def hands(self):
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(AHEAD, HAND), AHEAD, HAND], 1) * m[:, None]
			self.add("palm" + s, ell((WRIST + 0.06 * HAND) * m, (0.078, 0.125, 0.13), R), 0.05, w, "arm")
			for i, (at, splay, long, r, claw) in enumerate(FINGERS):
				d = unit(HAND + splay * AHEAD)
				a = WRIST + 0.1 * HAND + at * AHEAD
				b = a + d * long
				# Fingers are pieces with the same skin: this thin they would come out ragged in the body's own mesh.
				end = b + d * r * 0.5
				self.spike(f"finger{s}{i}", [(a + (end - a) * t + np.array([0, 0, 0.1 * long * math.sin(math.pi * max(t, 0))])) * m for t in (-0.15, 0.3, 0.65, 0.9, 1.0)],
					(r * 0.95, r * 1.02, r * 0.9, r * 0.78), f"LegF{s}_Hoof", lambda P, N, C: self.paint(P, N, np.full(len(P), "arm", object), self.variant), 7)
				if claw:
					self.claw(f"handclaw{s}{i}", b * m, (d + (-0.05, 0, 0)) * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=0.35)

	# -- quills --
	def quill(self, i):
		"""(root on the skin, the way it points, its bend back along the tail, length) of a quill."""
		y, lean, side, long, bend = QUILLS[i]
		T = self.trunk
		k = np.interp(y, T.C[:, 0], np.arange(len(T.C)))
		at = lambda A: float(np.interp(k, np.arange(len(T.C)), A))
		t = unit((0, at(T.T[:, 0]), at(T.T[:, 1])))
		n = np.cross((1, 0, 0), t)
		q, o = math.radians(lean), math.radians(side)
		d = unit(math.cos(q) * n - math.sin(q) * t + math.sin(o) * np.array([-1.0, 0, 0]))
		return np.array([0, at(T.C[:, 0]), at(T.C[:, 1])]) + at(T.R[:, 1]) * n, d, -t * bend, long

	def more_bones(self):
		"""A bone for each two quills, between their roots, on the tail bone below them."""
		at = [self.trunk.point(c)[1] for c in self.TAIL_CUTS]
		B = {}
		for j in range(len(QUILLS) // 2):
			(a, d, _, long), (b, e, _, _) = self.quill(2 * j), self.quill(2 * j + 1)
			root = (a + b) / 2
			tail = max([0] + [i for i, y in enumerate(at) if root[1] < y])
			B[f"Quill{j + 1}"] = (tuple(root), tuple(root + unit(d + e) * (1, 1, 1) * 0.6 * long), f"Tail{tail + 1}")
		return B

	def extras(self):
		for i in range(len(QUILLS)):
			root, d, back, long = self.quill(i)
			pts = np.array([root + d * long * u + back * long * u * abs(u) for u in (-0.1, 0.04, 0.19, 0.35, 0.52, 0.69, 0.86, 1.0)])
			r = QUILL_R * (0.8 + 0.2 * long)
			self.spike(f"quill{i}", pts, r * np.array((0.9, 1.0, 0.97, 0.9, 0.78, 0.6, 0.36)), f"Quill{i // 2 + 1}", self.quill_paint(root, d, long), 6)
		self.tongue(0.7 * BIG, 0.82 * BIG, 0.04)

	def quill_paint(self, root, d, long):
		"""Smooth horn: darker where it leaves the skin, a warm shaft, a dark tip."""
		def paint(P, N, C):
			u = np.clip((P - root) @ d / long, 0, 1)
			c = mix(np.tile(C["quill"] * 0.62, (len(P), 1)), C["quill"], smoothstep(0.0, 0.22, u))
			c = mix(c, C["quill"] * 0.42, 0.85 * smoothstep(0.62, 0.98, u))
			return c * (0.86 + 0.2 * smoothstep(-0.6, 0.9, N[:, 2]))[:, None]
		return paint

	def body_mesh(self):
		"""Thinning out folds a few triangles over on beak, neck and hands, as on Gallimimus. There the points are smoothed and put back on the surface;
		where that is not enough, the shortest edge is closed up."""
		ob = super().body_mesh()
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if self.kind[f[0]] != Z.BODY]
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01)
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
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V[:, 2] = np.maximum(V[:, 2], 0)
		F = self.no_slivers(V, F)
		F = [tuple(f) for f in F.tolist()] + rest
		keep = np.unique([i for f in F for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in F])
		ob.data = me
		return drop_loose(self, ob)

	@staticmethod
	def no_slivers(V, F, poor=0.3):
		"""Turns the long edge of thin triangles the other way. In a fold of the flank such a sliver, flat while it stands, springs
		open as a dark notch as soon as the leg moves."""
		F = [tuple(f) for f in F.tolist()]
		cross = lambda f: np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
		good = lambda f: 2 * math.sqrt(3) * np.linalg.norm(cross(f)) / max(sum(((V[f[i]] - V[f[i - 1]]) ** 2).sum() for i in range(3)), 1e-12)
		for _ in range(12):
			at = {}
			for n, f in enumerate(F):
				for i in range(3):
					at[f[i], f[(i + 1) % 3]] = n
			q = [good(f) for f in F]
			used, turned = set(), 0
			for n in sorted((n for n in range(len(F)) if q[n] < poor), key=lambda n: q[n]):
				f = F[n]
				for i in sorted(range(3), key=lambda i: -np.linalg.norm(V[f[i]] - V[f[(i + 1) % 3]]))[:2]:
					a, b, c = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
					m = at.get((b, a))
					if m is None or {a, b, c} & used:
						continue
					d = next(k for k in F[m] if k not in (a, b))
					if d in used or (c, d) in at or (d, c) in at:
						continue
					new, was = ((c, a, d), (d, b, c)), unit(cross(f) + cross(F[m]))
					if min(map(good, new)) > 1.15 * min(q[n], q[m]) and all(unit(cross(g)) @ was > 0.75 for g in new):
						F[n], F[m] = new
						used |= {a, b, c, d}
						turned += 1
						break
			if not turned:
				break
		print(f"body: {sum(good(f) < 0.12 for f in F)} slivers left", flush=True)
		return np.array(F)

	def cut_mouth(self, V, F):
		"""A point of the mesh that lies on the lip line just at its corner leaves a small hole beside the mouth: then the corner is
		moved by a hair."""
		a0, b0 = self.LIP[0]
		for k in range(12):
			self.LIP = ((a0 + 0.004 * ((k + 1) // 2) * (-1) ** k, b0), *self.LIP[1:])
			out, faces, skin = super().cut_mouth(V, F)
			uses = defaultdict(int)
			for f in faces:
				if f[0] < skin:
					for i, j in zip(f, f[1:] + f[:1]):
						uses[min(i, j), max(i, j)] += 1
			on = {tuple(np.round(p, 5)) for p in self.rim}
			holes = [e for e, n in uses.items() if n == 1 and any(tuple(np.round(out[i], 5)) not in on for i in e)]
			if not holes:
				break
		print(f"mouth: corner moved by {self.LIP[0][0] - a0:+.3f}, {len(holes)} open edges beside it", flush=True)
		return out, faces, skin

	def skin(self, ob, arm):
		"""The weights are evened out over the skin between shoulder and thigh, so that the flank gives instead of creasing, and
		behind the corner of the mouth, where the cheek would fold over when the jaw drops."""
		super().skin(ob, arm)
		n, names = len(ob.data.vertices), [g.name for g in ob.vertex_groups]
		W, P = np.zeros((n, len(names))), np.array([v.co[:] for v in ob.data.vertices])
		for v in ob.data.vertices:
			for g in v.groups:
				W[v.index, g.group] = g.weight
		E = np.array([e.vertices[:] for e in ob.data.edges])
		E = E[(self.kind[E] == Z.BODY).all(1)]
		E = np.concatenate([E, E[:, ::-1]])
		k = smoothstep(-0.9, -0.5, P[:, 1]) * smoothstep(1.35, 1.0, P[:, 1]) * smoothstep(0.95, 1.25, P[:, 2]) * (self.kind == Z.BODY)
		k = k * smoothstep(0.1, -0.05, self.trunk(P) - 0.06)  # not down the limbs
		a, b = self.head_ab(P)
		c = self.LIP[0][0]
		cheek = smoothstep(c - 0.32, c - 0.2, a) * (a <= c) * smoothstep(0.24, 0.12, np.abs(b - self.LIP[0][1])) * (self.kind == Z.BODY)
		cheek[list(self.fixed)] = 0
		k = np.maximum(k, cheek)
		many = np.maximum(np.bincount(E[:, 0], minlength=n), 1)
		was = W.copy()
		for _ in range(6):
			mean = np.zeros_like(W)
			np.add.at(mean, E[:, 0], W[E[:, 1]])
			W += (0.6 * k)[:, None] * (mean / many[:, None] - W)
		for i in np.nonzero(k > 0.01)[0]:
			top = np.argsort(-W[i])[:4]
			new = {j: W[i, j] for j in top if W[i, j] > 0.02}
			for j in np.nonzero(was[i])[0]:
				if j not in new:
					ob.vertex_groups[int(j)].remove([int(i)])
			for j, w in new.items():
				ob.vertex_groups[int(j)].add([int(i)], float(w / sum(new.values())), "REPLACE")

	def detail(self, P):
		"""Hands, feet and the thin end of the tail keep more of their triangles."""
		hand = _len((P - (WRIST + 0.12 * HAND) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)))
		k = np.minimum(super().detail(P), 0.35 + 0.65 * smoothstep(0.2, 0.4, hand))
		k = np.minimum(k, 0.25 + 0.75 * smoothstep(-2.4, -1.9, P[:, 1]))  # and the end of the tail, or it is a three-sided spike
		return np.minimum(k, 0.45 + 0.55 * smoothstep(0.2, 0.4, P[:, 2]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		quills = [f"Quill{j + 1}" for j in range(len(QUILLS) // 2)]
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.45, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
		if clip == "Startle":  # the quills go up and fan out, and rattle
			up = spline(f, [(0, 0), (4, 0), (10, 1), (24, 0.9), (33, 0)])
			for j, q in enumerate(quills):
				A[q][0] -= (14 + 5 * j) * up  # the low ones behind rise most
				A[q][2] += up * (11 * (-1) ** j + 4 * math.sin(TAU * f / 4 + 1.9 * j))
		elif clip != "Squint":  # they give a little, each later than the one before
			n = 2 if clip in self.GAITS else 1
			for j, q in enumerate(quills):
				A[q][0] += (1.6 if clip in self.GAITS else 0.8) * (s(n, -0.07 * j) - (s(0, -0.07 * j) if clip == "Idle" else 0))

	def leg_w(self, key, own=(-0.15, 0.9)):
		"""The skin of flank and thigh stretches over a longer way, or the groin creases when the leg swings forward."""
		return super().leg_w(key, own)

	def uv_scale(self, c):
		"""The body is cut into lengths for the texture (another scale cuts an island): in one piece, from tail to neck, it would
		be the longest thing on it and make everything else small."""
		return super().uv_scale(c) * (1 + 0.012 * (int((c[1] + 3.6) / self.cut) % 4))

	def unwrap(self, ob):
		"""How well the pieces pack depends much on where the cuts fall: takes the sharpest of a few."""
		def sharp():
			me, uv = ob.data, ob.data.uv_layers.active.data
			at = lambda p: [uv[i].uv for i in p.loop_indices]
			k = [abs((q[1] - q[0]).cross(q[2] - q[0])) / 2 / p.area for p in me.polygons
				if len(p.vertices) == 3 and p.area > 1e-6 and p.center.y < 1.5 and max(self.kind[i] for i in p.vertices) == Z.BODY for q in (at(p),)]
			return float(np.median(np.sqrt(k)))
		best = (0.0, 0.0)
		for self.cut in (1.35, 1.15, 0.95, 0.8, 0.65):
			super().unwrap(ob)
			best = max(best, (sharp(), self.cut))
		self.cut = best[1]
		super().unwrap(ob)
		print(f"unwrap: cut into lengths of {self.cut} studs, {sharp() * self.TEX_RES:.0f} texels a stud on the body", flush=True)

	def paint_all(self, raster, variant):
		self.variant = variant  # for the fingers, which are painted like the skin next to them
		return super().paint_all(raster, variant)

	def leg_target(self, clip, t, f, key, leg, P):
		out = super().leg_target(clip, t, f, key, leg, P)
		if clip == "Struggle" and out is not None:  # the long toes hang less, as in the gaits
			F, th = out
			lift = max(0.0, F.z - leg["fet"].z)
			th = max(th, -math.asin(min(1.0, 0.8 * lift / 0.7))) if th < 0 else th
			out = F, th
		return out

	# -- colours --
	def beak_edge(self, P):
		"""How far a point of the face lies in front of the edge of the horn."""
		a, b = self.head_ab(P)
		up = b > self.lip(a)
		a, b = a / BIG, b / BIG
		wob = 0.03 * (self.once("beakwob", P, lambda: noise3(P * 5 + 9)) - 0.5)
		return wob + np.where(up, a - 0.8 - 0.22 * (b + 0.1) - 0.9 * np.maximum(b + 0.1, 0) ** 2, a - 0.8 - 0.35 * (b + 0.17))

	def horn(self, P):
		"""1 on the beak. Skin and horn pass over into each other, or the beak looks like a plate that was put on."""
		return self.once("horn", P, lambda: smoothstep(-0.008, 0.012, self.beak_edge(P)) * self.in_face(P))

	def smooth_skin(self, P, region):
		return 1 - self.horn(P)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.own_ab(P)
		n = len(P)
		big = self.once("big", P, lambda: fbm(P, 1.5, 3, 5) - 0.5)
		fine = self.once("fine", P, lambda: fbm(P, 5.0, 3, 6) - 0.5)
		slow = self.once("slow", P, lambda: noise3(P * 0.8 + 12) - 0.5)
		limb = self.once("off", P, lambda: smoothstep(0.02, 0.24, self.trunk(P)) * ~np.isin(region, ["head", "jaw", "beak"]))
		out = N[:, 0] * np.sign(P[:, 0])
		# Countershading: dark back, pale belly and insides of the legs, without a border between trunk and limbs.
		col = mix(np.tile(C["hide"], (n, 1)), C["back"], 0.8 * smoothstep(0.1, 0.95, h + 0.6 * big) * (1 - limb) + 0.12 * limb)
		low = smoothstep(-0.12, -0.6, h + 0.45 * big) * (1 - limb)
		low = np.maximum(low, 0.85 * smoothstep(0.1, -0.7, out + 0.3 * fine) * limb * smoothstep(0.25, 0.7, P[:, 2]))
		col = mix(col, C["belly"], low)
		# A few broad soft bands over back and tail, running out down the flanks.
		u = s * self.trunk.L[-1]
		m = bands(u + 0.1 * h + 0.25 * slow, 0.86, 0.4, 0.26) * smoothstep(-0.5, 0.2, h + 0.4 * big) * smoothstep(5.75, 5.2, u) * smoothstep(0.1, 0.6, u)
		col = mix(col, C["band"], 0.8 * m * (1 - limb))
		col = mix(col, C["back"], 0.6 * limb * smoothstep(0.85, 0.15, P[:, 2] + 0.15 * slow) * (P[:, 1] < 0.9))
		col = mix(col, C["back"], 0.5 * limb * smoothstep(1.5, 1.2, P[:, 2]) * (P[:, 1] > 0.9))
		col = col * (1 + 0.26 * big + 0.16 * fine)[:, None]
		# The face: a dark mask from the crown over the eye and the cheek bone, paler lips, chin and throat.
		f = mix(np.tile(C["hide"], (n, 1)), C["back"], 0.8 * smoothstep(0.12, 0.34, b + 0.2 * big))
		f = mix(f, C["belly"], 0.75 * smoothstep(-0.18, -0.31, b + 0.15 * big) * smoothstep(0.75, 0.2, out))
		w = np.hypot((a - 0.4 - 0.25 * (b - 0.05)) / 0.25, (b + 0.0) / 0.24) + 0.9 * big + 0.3 * fine
		f = mix(f, C["mask"], 0.82 * smoothstep(1.2, 0.6, w))
		f = f * (1 + 0.2 * big + 0.14 * fine)[:, None]
		face = smoothstep(-0.02, 0.2, a) * self.in_face(P) * np.where(np.isin(region, ["head", "jaw", "beak"]), 1.0, smoothstep(0.02, 0.2, a))
		col = mix(col, f, face)
		# The beak: horn, streaked along its length, worn paler towards the edge.
		streak = noise3(np.stack([P[:, 0] * 16, a * 14, b * 3], 1) + 30) - 0.5
		horn = mix(np.tile(C["beak"] * 1.08, (n, 1)), C["beak"] * 0.72, np.maximum(smoothstep(0.05, 0.25, b), smoothstep(-0.12, -0.24, b)))
		k = self.horn(P)
		at = self.beak_edge(P)
		col = mix(col, C["back"], 0.45 * smoothstep(-0.13, -0.01, at) * self.in_face(P))
		horn = mix(C["back"] * 0.3 + C["beak"] * 0.45, horn, smoothstep(-0.01, 0.045, at + 0.05 * streak))  # young horn at its root is dark
		return mix(col, horn * (1 + 0.42 * streak)[:, None], k)

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""As in zone6_common.py, but measured from where P is: the middle of a large triangle lies a little under the exact
		surface, and would come out as a dark spot."""
		at, o = self.sdf(P), 0
		for d in reach:
			o = o + np.clip(1 - (self.sdf(P + N * d) - at) / d, 0, 1) / len(reach)
		return o


if __name__ == "__main__":
	main(Psittacosaurus)
