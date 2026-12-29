"""Farmerville Quetzalcoatlus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/quetzalcoatlus.py --preview     # options in zone6_common.py and dino_common.py

A giant azhdarchid pterosaur on the ground, walking on four: a spear of a toothless beak nearly half as long as the animal is
tall, a pointed horn at the base of the beak, a round head on a thick neck of a few long bones, a short body and a stub of a tail. The front legs are its
folded wings: a short upper arm, a forearm, the long bone of the palm standing nearly upright on a small three-fingered hand,
and the wing finger folded up and back from the hand, past the elbow, to over the back. The hind feet are long and flat.
Not a dinosaur, but it wears the same hide, softer on the wing. No fur, and it never flies.
15.7 studs long, 14.6 tall, 7.8 at the shoulder.

Built after pictures of the living animal that Alex chose. How it differs from a Dino on four legs:
  * LegF*_Shoulder is the upper arm, _Upper the forearm, _Lower the palm bone (metacarpal), _Hoof the hand. The elbow points
    back, the wrist forwards;
  * the hind foot stands flat: LegB*_Hock is the sole from heel to ball. A gait's `pair` is how far the heel is lifted;
  * Wing*_1 and Wing*_2 (under LegF*_Lower) are the wing finger. pose() aims them past the same spot beside the body
    whatever the hand does, so the finger slides along the flank and neither stretches nor cuts in;
  * the membrane is one great sail on each side: from the whole arm over flank and thigh to the wing finger, which is its
    lower edge, and on along the finger to its tip.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402, F401
import bmesh  # noqa: E402
import dino_common  # noqa: E402
import dino_skin  # noqa: E402
from dino_common import *  # noqa: E402, F403
from dino_common import PIECE, Dino, Trunk, _len, cat_legs, gait, noise3  # noqa: E402
from golden_city_common import SharpClaws  # noqa: E402

BACK, TILT = (5.1, 13.8), 35.0  # the back of the skull, and how far the beak points down
_C, _S = math.cos(math.radians(TILT)), math.sin(math.radians(TILT))


def face(x, a, b):
	"""A point of the head, a along the beak from the back of the skull and b up from the line of the lips."""
	return (x, BACK[0] + a * _C + b * _S, BACK[1] - a * _S + b * _C)


# The closed head: along the beak, half width, height over the lips, depth under them.
HEAD = [(-0.02, 0.34, 0.5, 0.36), (0.35, 0.44, 0.7, 0.5), (0.85, 0.45, 0.76, 0.54), (1.5, 0.385, 0.67, 0.5), (2.4, 0.29, 0.51, 0.4), (3.5, 0.21, 0.35, 0.28),
	(4.95, 0.135, 0.2, 0.165), (6.1, 0.095, 0.115, 0.1), (6.7, 0.08, 0.085, 0.08), (6.9, 0.06, 0.06, 0.06)]
WING_ROOT, WING_TIP = np.array([1.36, 1.9, 0.64]), np.array([2.4, -4.9, 8.9])
IN = unit(np.cross((1.0, 0, 0), WING_TIP - WING_ROOT)) * -1.0  # across the finger, towards the body: forwards and up
WING_BEND = 0.45  # share of the wing finger where its second bone begins


def steps(frames, duty, exc, lift, heel, front, lead, early=0.0):
	"""A gait: hand and foot of one side swing nearly together, the hand a little ahead (as in pterosaur trackways)."""
	g = gait(frames, duty, exc, {"BL": 0.0, "BR": 0.5, "FL": 1 - lead, "FR": 0.5 - lead}, lift, front=dict(lift=1.15 * lift, centre=front, track=-0.24,
		paw=[(0, 7), (0.1, 0), (0.8, 0), (0.9, -9), (1, -28), (1.25, -58), (1.6, -34), (1.92, 7)]), track=0.24, centre=-0.1)
	g["back"]["paw"] = [(0, 9 - 20 * early), (0.12, 0), (0.84, 0), (1, -0.5 * heel), (1.25, -0.75 * heel), (1.6, -0.3 * heel), (1.92, 9 - 20 * early)]
	g["back"]["pair"] = [(0, 0), (0.45 - early, 0), (0.8 - 0.6 * early, 0.45 * heel), (1, heel), (1.3, 0.85 * heel), (1.7, (0.2 + early) * heel), (1.93, 0)]
	return g


class Quetzalcoatlus(SharpClaws, Dino):
	SPECIES = "Quetzalcoatlus"
	VARIANTS = ["Sand", "DarkGrey", "Rust", "TealCrest"]
	BIPED = False
	SPINE = [(-3.0, 5.44, 0.07, 0.07, 0.07), (-2.6, 5.7, 0.18, 0.17, 0.19), (-1.95, 6.02, 0.55, 0.46, 0.6), (-1.1, 6.36, 0.88, 0.74, 0.98),
		(0.0, 6.74, 1.0, 0.85, 1.16), (1.1, 7.08, 1.06, 0.9, 1.24), (1.95, 7.5, 0.95, 0.9, 1.14), (2.6, 8.2, 0.77, 0.82, 0.94), (3.12, 9.2, 0.64, 0.72, 0.77),
		(3.6, 10.35, 0.56, 0.65, 0.67), (4.03, 11.5, 0.52, 0.63, 0.64), (4.42, 12.55, 0.5, 0.66, 0.66), (4.95, 13.5, 0.46, 0.62, 0.55)]
	TAIL_CUTS = (2.3, 1.2)
	FORE_CUTS = (3.7, 5.1, 6.4, 7.8, 9.1, 10.4, 11.6)
	RIBS = (3.4, 5.6)
	HIND = dict(x=0.7, top=(-0.95, 6.0), knee=(-0.4, 3.5), ankle=(-1.0, 0.42), ball=(-0.12, 0.17), ground=0.2, toe=0.3, soft=(0.34, 0.2, 0.1, 0.07))
	FRONT = dict(x=1.02, blade=(1.8, 6.95), top=(0.98, 5.55), joint=(2.0, 3.72), foot=(1.92, 0.4), ground=1.82, toe=0.0, soft=(0.34, 0.24, 0.16, 0.08))
	HEAD_AT, TILT, HEAD_LONG = BACK, TILT, 6.9
	LIP = [(0.82, 0.0), (1.3, 0.0), (2.5, 0.0), (7.2, 0.0)]
	JAW_AT, GAPE = (0.34, -0.08), 13
	MOUTH_DEPTH, MOUTH_INSET, CHEEK = (0.085, 0.085), 1.5, 0.16
	NOSTRILS = (0.27, 2.72, 0.13, 0.2, 0.042, 7)
	EYE = dict(r=0.138, sink=0.5, origin=face(0.02, 0.6, 0.3), aim=(1, 0.05, 0.1), gaze=(0.93, 0.33, 0.02))
	LID = dict(Dino.LID, open=52, close=46)
	EYE_SEGS, LID_SEGS = 14, 11
	NECK = dict(at=(0, 3.99, 11.4), axis=(0, 0.33, 0.94), reach=1.4)
	HEAD_LOOK = (0, 1.9, -1.35, 6.4)
	VOXEL = 0.05
	LO, HI = (-2.0, -3.5, -0.1), (2.0, 10.8, 15.4)
	SIZE = ((2.6, 5.4), (12.6, 16.6), (13.9, 15.5))
	TOE, HEEL, SOLE = 0.7, -1.2, 0.9
	SNOUT_Y, SNOUT_MAX = 9.7, 0.25
	SCALE, RINGS, EMBOSS, WRINKLES = 0.06, 24, 0.42, 0.95
	KNEE_MIN, ANKLE_MIN = 60, 56
	TRIS, MEAL = 4200, 0.05
	GAIT = {"Walk": steps(40, 0.64, 3.3, 0.6, -34, 0.1, 0.09), "Run": steps(20, 0.44, 3.9, 0.85, -44, 0.05, 0.07, 0.2), "Flee": steps(16, 0.38, 4.2, 0.85, -46, 0.05, 0.06, 0.25)}
	FOLDS = [
		([(1.0, 8.0), (0.72, 7.4), (0.55, 6.75), (0.5, 6.2)], 0.045, 0.09, 1),  # behind the shoulder
		([(2.95, 8.0), (2.55, 7.5), (2.4, 6.95), (2.45, 6.5)], 0.045, 0.09, -1),  # in front of it
		([(-0.1, 6.5), (-0.25, 5.9), (-0.2, 5.3), (-0.3, 4.7)], 0.05, 0.09, -1),  # groin
	]
	M = dict(look=20, breath=0.5, sway=0.02, tail=4,
		walk=dict(bob=0.012, roll=2.2, yaw=3, sway=0.03, pump=2.6, neck=-3, tail=4),
		run=dict(bob=0.022, roll=2, yaw=3, sway=0.02, pitch=-1, neck=-12, head=6, pump=3, tail=4, lift=-6, jaw=0),
		flee=dict(bob=0.03, roll=2, yaw=3.5, sway=0.015, pitch=-2, neck=-20, head=11, pump=3.5, tail=5, lift=-10, jaw=-3),
		graze=dict(hips=-2, chest=-5, neck=-84, head=52, crouch=0.01, bow=0.04, bites=3, up=0.26, shares=(0.42, 0.22, 0.12, 0.24)),
		startle=dict(jump=0.075, crouch=0.05, pitch=5, neck=9, jaw=0.8),
		struggle=dict(back=0.03, crouch=0.045, pitch=4, thrash=13, step=0.11, tail=8, neck=5),
		exhausted=dict(crouch=0.05, pitch=-2, neck=-66, head=20, jaw=0.4, heave=0.025, bow=0.02))
	# wing: the membrane; mask: the pale face; crest and beak: horn; flush: warm clouds.
	COATS = {
		"Sand": dict(hide=rgb(190, 156, 110), back=rgb(122, 88, 58), belly=rgb(228, 210, 176), flush=rgb(204, 150, 92), leg=rgb(150, 116, 82), mask=rgb(236, 222, 192),
			beak=rgb(104, 84, 68), crest=rgb(38, 96, 142), wing=rgb(132, 88, 62), dark=rgb(56, 40, 30), lid=rgb(206, 158, 62), iris=rgb(226, 178, 44), claw=rgb(66, 54, 44)),
		"DarkGrey": dict(hide=rgb(98, 97, 98), back=rgb(46, 46, 50), belly=rgb(158, 155, 150), flush=rgb(118, 110, 104), leg=rgb(68, 67, 70), mask=rgb(190, 186, 178),
			beak=rgb(62, 61, 66), crest=rgb(172, 118, 52), wing=rgb(74, 66, 68), dark=rgb(24, 23, 26), lid=rgb(186, 128, 56), iris=rgb(228, 152, 40), claw=rgb(38, 37, 40)),
		"Rust": dict(hide=rgb(156, 82, 50), back=rgb(82, 40, 28), belly=rgb(212, 172, 132), flush=rgb(188, 98, 50), leg=rgb(108, 60, 42), mask=rgb(226, 196, 156),
			beak=rgb(74, 54, 48), crest=rgb(58, 40, 40), wing=rgb(112, 52, 40), dark=rgb(42, 22, 18), lid=rgb(214, 150, 62), iris=rgb(230, 186, 62), claw=rgb(48, 36, 32)),
		"TealCrest": dict(hide=rgb(140, 132, 112), back=rgb(66, 74, 72), belly=rgb(208, 200, 176), flush=rgb(116, 134, 122), leg=rgb(94, 94, 84), mask=rgb(214, 212, 190),
			beak=rgb(70, 78, 80), crest=rgb(28, 138, 136), wing=rgb(74, 92, 90), dark=rgb(30, 36, 36), lid=rgb(204, 176, 74), iris=rgb(234, 196, 56), claw=rgb(46, 48, 48)),
	}

	# -- bones --
	def more_bones(self):
		B = {}
		for s, sx in SIDES.items():
			a, b = WING_ROOT * (sx, 1, 1), WING_TIP * (sx, 1, 1)
			m = a + WING_BEND * (b - a)
			B[f"Wing{s}_1"] = (tuple(a), tuple(m), f"LegF{s}_Lower")
			B[f"Wing{s}_2"] = (tuple(m), tuple(b), f"Wing{s}_1")
		return B

	# -- shape --
	def in_face(self, P):
		"""The head is a long spear with the neck close under it: a sphere, as the base has it, would hold half the neck."""
		a, b = self.head_ab(P)
		return (a > -0.35) & (a < 7.4) & (np.abs(b) < 0.95) & (np.abs(P[:, 0]) < 0.8)

	def shape(self):
		self.out[0].tau = 0.12
		H, F = self.HIND, self.FRONT
		self.hind_leg((0.9, 0.46), 0.4, (0.38, 0.225), (0.22, 0.17), flat=0.66, k=0.3, lean=0.16)
		self.front_leg((0.62, 0.45), (0.45, 0.31), (0.31, 0.26), flat=0.72, k=0.3)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("heel" + s, ell((x, H["ankle"][0] - 0.1, 0.22), (0.23, 0.3, 0.22)), 0.12, w, "foot")
			self.add("sole" + s, ell((x, -0.42, 0.15), (0.27, 0.62, 0.15)), 0.1, w, "foot")
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * F["x"]
			self.add("wrist" + s, ell((x, F["joint"][0] - 0.02, F["joint"][1]), (0.31, 0.3, 0.44)), 0.22, w, "leg")
			self.add("knuckle" + s, ell((x + sx * 0.07, F["foot"][0], 0.42), (0.31, 0.29, 0.3)), 0.12, w, "leg")
			self.add("wingjoint" + s, ell((x + sx * 0.25, F["foot"][0] - 0.05, 0.68), (0.25, 0.31, 0.31)), 0.09, w, "leg")
			self.add("palm" + s, ell((x + sx * 0.04, F["foot"][0] - 0.03, 0.14), (0.3, 0.3, 0.14)), 0.1, w, "foot")
			self.add("breast" + s, ell((sx * 0.45, 1.95, 6.75), (0.52, 0.66, 0.78)), 0.4, self.axis_w, "torso")
		self.toes("B", [(-21, 0.6), (-7, 0.72), (7, 0.7), (22, 0.56)], (0.13, 0.1), k=0.05, claw=(0.34, 0.075))
		self.fingers()
		st = [(*face(0, a, 0)[1:], w, up, down, 2.0 if a > 3 else 2.15) for a, w, up, down in HEAD]
		self.add("beak", Trunk(st), 0.24, self.head_w, "head")
		# The back of the skull is a broad dome that runs down into a thick neck without a step.
		self.head("dome", (0, -0.08, -0.08), (0.42, 0.84, 0.84), 0.3)
		self.head("throat", (0, 0.1, -0.75), (0.32, 0.6, 0.45), 0.35, "jaw")
		self.head("brow", (0.27, 0.68, 0.52), (0.15, 0.42, 0.12), 0.12, rot=-6, pair=True)
		self.head("jawjoint", (0.27, 0.42, -0.12), (0.17, 0.34, 0.3), 0.16, pair=True)

	def horn(self):
		"""The pointed horn where the beak begins: a long slope up from the brow, a tip that leans forward, a hollow front."""
		n, V, F = 14, [], []
		line = [(0.0, 1.98, 0.3, 0.74, 0.235), (0.12, 2.0, 0.48, 0.66, 0.215), (0.3, 2.06, 0.7, 0.5, 0.17), (0.5, 2.15, 0.94, 0.35, 0.13), (0.7, 2.26, 1.18, 0.22, 0.092), (0.87, 2.37, 1.4, 0.11, 0.055)]
		for _, a, b, long, wide in line:  # each ring lies level with the lips
			V += [self.hp(wide * math.sin(TAU * i / n), a + long * math.cos(TAU * i / n), b - 0.1 * long * math.cos(TAU * i / n)) for i in range(n)]
		V.append(self.hp(0, 2.47, 1.57))
		for r in range(len(line) - 1):
			F += [(r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i) for i in range(n)]
		k = (len(line) - 1) * n
		F += [(k + i, k + (i + 1) % n, len(V) - 1) for i in range(n)] + [tuple(range(n - 1, -1, -1))]
		if np.cross(np.subtract(V[F[0][1]], V[F[0][0]]), np.subtract(V[F[0][3]], V[F[0][0]])) @ (np.array(V[0]) - self.hp(0, 1.98, 0.3)) < 0:
			F = [f[::-1] for f in F]

		def paint(P, N, C):
			a, b = self.head_ab(P)
			sweep = noise3(np.stack([P[:, 0] * 6 + 20, a * 5 + 9, b * 2 + 20], 1)) - 0.5  # growth lines from root to tip
			col = np.tile(C["crest"], (len(P), 1)) * (0.8 + 0.34 * sweep + 0.4 * smoothstep(0.5, 1.4, b))[:, None]
			return mix(col, C["back"], 0.85 * smoothstep(0.72, 0.5, b + 0.1 * sweep))
		self.piece("horn", V, F, "Head", paint, 1.6)

	def fingers(self):
		"""Three small fingers flat on the ground, pointing out and back, as the hand prints show."""
		F = self.FRONT
		for s, sx in SIDES.items():
			w = self.leg_w("F" + s)
			o = np.array([sx * (F["x"] + 0.04), F["foot"][0] - 0.03, 0.1])
			for i, (deg, long) in enumerate(((45, 0.5), (88, 0.58), (131, 0.62))):
				q = math.radians(deg)
				d = np.array([sx * math.sin(q), math.cos(q), 0.0])
				self.add(f"finger{s}{i}", cone(o, o + d * long, 0.13, 0.09), 0.05, w, "foot", 0.02)
				self.claw(f"claw{s}{i}", o + d * (long + 0.035), d + (0, 0, 0.12), 0.34, 0.072, f"LegF{s}_Hoof")

	def detail(self, P):
		a, b = self.head_ab(P)
		inside = self.in_face(P) | (np.abs(P[:, 0]) < 0.4) & (a > -0.6) & (a < 2.95) & (b > 0) & (b < 1.7)
		head = inside * smoothstep(3.4, 3.1, a)
		tail = smoothstep(-2.2, -2.7, P[:, 1])
		F, H = self.FRONT, self.HIND
		digits = (P[:, 2] < 0.32) * (np.maximum(np.hypot(np.abs(P[:, 0]) - F["x"], P[:, 1] - F["foot"][0]) > 0.2, 0) * (P[:, 1] > 1.0) + (P[:, 1] > 0) * (P[:, 1] < 1.0))
		feet = smoothstep(0.75, 0.4, P[:, 2])
		limb = smoothstep(5.2, 4.6, P[:, 2])
		neck = smoothstep(8.3, 9.3, P[:, 2]) * ~inside
		return 1 - np.maximum.reduce([0.7 * head, 0.8 * tail, 0.6 * feet, 0.9 * digits, 0.3 * limb, 0.25 * neck])

	def body_mesh(self):
		"""Thinning out folds a few triangles over; their corners go to the middle of their neighbours and back onto the skin,
		and where that is not enough the shortest edge is closed up (as gallimimus.py does)."""
		whole = self.sdf
		# The beak is blunt for now: thinned out, its spike would crumple. spear() makes it anew.
		self.sdf = lambda P: np.where(self.in_face(P), np.maximum(whole(P), self.head_ab(P)[0] - 3.5), whole(P))
		try:
			ob = super().body_mesh()
		finally:
			del self.sdf
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == 0])
		rest = [f for f in every if self.kind[f[0]] != 0]
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			beak = self.in_face(V[F].mean(1)) & (self.head_ab(V[F].mean(1))[0] > 3.2)
			return ((n * g).sum(1) < 0.35 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (V[F][:, :, 1].min(1) > -2.1) & ~beak
		for again in (False, True):
			if again:
				F = self.true_edges(V, F)
			for _ in range(12):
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
		bad = folded()
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V[:, 2] = np.maximum(V[:, 2], 0)
		V, F = self.spear(V, F.tolist())
		self.kind = np.concatenate([self.kind, np.zeros(len(V) - len(self.kind), int)])
		self.side = np.concatenate([self.side, np.full(len(V) - len(self.side), "")])
		F += rest
		keep = np.unique([i for f in F for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in F])
		ob.data = me
		return ob

	def true_edges(self, V, F):
		"""Evens out the points and turns each edge that cuts across a ridge along it: else crest and throat have a sawtooth outline."""
		F = [tuple(f) for f in F.tolist()]
		grad = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in 1e-3 * np.eye(3)], 1) / 2e-3

		def free(P, last=2.9):
			"""0 on the beak, which spear() makes anew, and at the tip of the tail, which would shrink."""
			return np.where(self.in_face(P), smoothstep(last, last - 0.5, self.head_ab(P)[0]), 1.0) * smoothstep(-2.35, -1.9, P[:, 1])
		for turn in range(5):
			beside = defaultdict(set)
			for f in F:
				for i in f:
					beside[i].update(f)
			move = np.array([i for i in beside if V[i, 2] > 0.6])
			a, b = self.head_ab(V[move])
			k = 0.45 * np.where(self.in_face(V[move]) & (b < 0.75) & (a > 0.15), 0.15, 1.0) * smoothstep(0.6, 1.0, V[move, 2]) * free(V[move])
			P = np.array([V[[j for j in beside[i] if j != i]].mean(0) for i in move])
			P = V[move] + k[:, None] * (P - V[move])
			for _ in range(2):
				g = grad(P)
				P = P - (self.sdf(P) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
			V[move] = P
			for _ in range(3):
				at = defaultdict(list)
				for n, f in enumerate(F):
					for i, j in zip(f, f[1:] + f[:1]):
						at[(min(i, j), max(i, j))].append((n, sum(f) - i - j, (i, j)))
				pairs = [(e, t) for e, t in at.items() if len(t) == 2 and (min(t[0][1], t[1][1]), max(t[0][1], t[1][1])) not in at]
				I, J, A, B = (np.array(q) for q in zip(*[(*t[0][2], t[0][1], t[1][1]) for _, t in pairs]))
				off = lambda p, q: np.abs(self.sdf((V[p] + V[q]) / 2))
				gain = off(I, J) - off(A, B)
				area = lambda p, q, r: np.cross(V[q] - V[p], V[r] - V[p])
				old, n1, n2 = area(I, J, A) + area(J, I, B), area(A, I, B), area(B, J, A)
				ok = (gain > 0.004) & ((n1 * old).sum(1) > 0.12 * _len(old) ** 2) & ((n2 * old).sum(1) > 0.12 * _len(old) ** 2) & (V[I][:, 2] > 0.5) & (free(V[I], 3.4) > 0)
				used, count = set(), 0
				for q in np.argsort(-gain):
					if not ok[q]:
						continue
					f, g = pairs[q][1][0][0], pairs[q][1][1][0]
					if used & {int(I[q]), int(J[q]), int(A[q]), int(B[q])}:
						continue
					used |= {int(I[q]), int(J[q]), int(A[q]), int(B[q])}
					F[f], F[g] = (int(A[q]), int(I[q]), int(B[q])), (int(B[q]), int(J[q]), int(A[q]))
					count += 1
				if not count:
					break
		# The base's thinned out points lie a hair under the skin: on the smooth face the difference would show.
		a, _ = self.head_ab(V)
		on = np.nonzero(self.in_face(V) & (a > 1.0) & (a < 3.3) & (self.kind[:len(V)] == 0))[0]
		for _ in range(2):
			g = grad(V[on])
			V[on] -= (self.sdf(V[on]) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
		return np.array(F)

	def spear(self, V, F, start=3.0):
		"""The beak from `start` on, made anew as clean rings that run to the point: thinned out, it would be ragged."""
		bm = bmesh.new()
		vs = [bm.verts.new(v) for v in V]
		for f in {tuple(sorted(f)): f for f in F}.values():
			bm.faces.new([vs[i] for i in f])
		# Thinning out can leave a loose flap or a slit: off with the flaps, and the slits are closed.
		for _ in range(6):
			loose = [f for f in bm.faces if sum(e.is_boundary for e in f.edges) >= 2]
			if not loose:
				break
			bmesh.ops.delete(bm, geom=loose, context="FACES_ONLY")
			bmesh.ops.delete(bm, geom=[e for e in bm.edges if e.is_wire], context="EDGES_FACES")
		slits = [e for e in bm.edges if e.is_boundary]
		if slits:
			new = bmesh.ops.holes_fill(bm, edges=slits, sides=12)["faces"]
			bmesh.ops.triangulate(bm, faces=[f for f in new if len(f.verts) > 3])
		print(f"body: {len(slits)} edges of slits closed, {sum(e.is_boundary for e in bm.edges)} open", flush=True)
		bm.verts.index_update()
		V = np.array([v.co[:] for v in vs])
		on = self.in_face(V)
		cut = self.hp(0, start, 0)
		faces = [f for f in bm.faces if all(on[v.index] for v in f.verts)]
		geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
		bmesh.ops.bisect_plane(bm, geom=geom, dist=0.02, plane_co=Vector(cut), plane_no=Vector(self.FWD), clear_outer=True)
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
		flat = lambda e: e.is_boundary and all(self.in_face(np.array([v.co]))[0] and abs(self.head_ab(np.array([v.co]))[0][0] - start) < 0.03 for v in e.verts)
		rim = [e for e in bm.edges if flat(e)]
		loop = [rim[0].verts[0], rim[0].verts[1]]
		while True:
			e = [e for e in loop[-1].link_edges if e in rim and e.other_vert(loop[-1]) is not loop[-2]]
			n = e[0].other_vert(loop[-1])
			if n is loop[0]:
				break
			loop.append(n)
		assert len(loop) == len(rim) > 7, "the beak is cut through more than once"
		H = np.array(HEAD[:-2] + [(6.9, 0.034, 0.038, 0.034)])
		size = lambda a: [float(monotone(H[:, 0], H[:, k], np.array([a]))[0]) for k in (1, 2, 3)]
		w, up, down = size(start)
		P = np.array([v.co[:] for v in loop])
		b = self.head_ab(P)[1]
		q = np.stack([P[:, 0] / w, b / np.where(b > 0, up, down)], 1)
		q /= _len(q)[:, None]
		# From here on 20 points round are enough, whatever the cut has. They start at the same point and go the same way round.
		k = int(np.argmax(q[:, 1]))
		loop, q = loop[k:] + loop[:k], np.roll(q, -k, 0)
		turn = np.unwrap(np.arctan2(q[:, 0], q[:, 1]))
		way = np.sign(turn[-1] - turn[0])
		at, to = np.append(np.maximum.accumulate(way * turn), TAU), np.linspace(0, TAU, 21)
		few = np.stack([np.sin(way * to[:-1]), np.cos(to[:-1])], 1)
		w, up, down = size(start)
		for v, (x, y) in zip(loop, q):
			v.co = self.hp(x * w, start, y * (up if y > 0 else down))
		last = loop
		for a in (3.7, 4.5, 5.3, 6.1, 6.9):
			w, up, down = size(a)
			ring = [self.hp(x * w, a, y * (up if y > 0 else down)) for x, y in few]
			new, n, m = [bm.verts.new(p) for p in ring], len(last), len(ring)
			i = j = 0
			while i < n or j < m:  # sew the two rings together, whichever is behind going first
				if j == m or i < n and at[i + 1] <= to[j + 1]:
					bm.faces.new((last[i % n], last[(i + 1) % n], new[j % m]))
					i += 1
				else:
					bm.faces.new((last[i % n], new[(j + 1) % m], new[j % m]))
					j += 1
			last, at = new, to
		tip = bm.verts.new(self.hp(0, 7.0, 0))
		for i in range(len(last)):
			bm.faces.new((last[i], last[(i + 1) % len(last)], tip))
		bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
		if bm.calc_volume(signed=True) < 0:
			bmesh.ops.reverse_faces(bm, faces=bm.faces)
		# The old points keep their numbers (eyes and lids are among them); the cut off ones just stay unused.
		at, out = {v: i for i, v in enumerate(vs) if v.is_valid}, [np.array(v) for v in V]
		for v in bm.verts:
			if v in at:
				out[at[v]] = np.array(v.co)
			else:
				at[v] = len(out)
				out.append(np.array(v.co))
		F = [tuple(at[v] for v in f.verts) for f in bm.faces]
		bm.free()
		print(f"beak: rings of {len(loop)} points", flush=True)
		return np.array(out), F

	# -- the wing: pieces whose points have weights of their own --
	def cut_mouth(self, V, F):
		out = super().cut_mouth(V, F)
		print(f"mouth: a rim of {len(self.rim)} points")
		return out

	def soft_piece(self, name, V, F, weights, paint, uv=1.0):
		self.piece(name, V, F, "Hips", paint, uv)
		self.pieces[-1]["each"] = weights

	def build_mesh(self):
		ob = super().build_mesh()
		for k, p in enumerate(self.pieces):
			if "each" in p:
				at = np.nonzero(self.kind == PIECE + k)[0]
				self.fixed.update((int(i), w) for i, w in zip(at, p["each"]))
		return ob

	def extras(self):
		self.tongue(1.0, 3.4, 0.1, thick=0.3, sink=0.6, n=6)
		self.horn()
		for s, sx in SIDES.items():
			self.wing_finger(s, sx)
			self.sail(s, sx)

	def rod(self, f, sx):
		"""A point of the wing finger, f from the hand to the tip: bowed down and back, as the taut skin pulls it."""
		a, b = WING_ROOT, WING_TIP
		p = a + (b - a) * f - IN * 0.62 * math.sin(math.pi * f ** 0.85)
		return p * (sx, 1, 1)

	def finger_w(self, s, f):
		q = float(smoothstep(WING_BEND - 0.12, WING_BEND + 0.12, f))
		return {b: w for b, w in ((f"Wing{s}_1", 1 - q), (f"Wing{s}_2", q)) if w > 0.02}

	def wing_finger(self, s, sx):
		"""The bones of the folded wing finger: a long tapering rod, the lower edge of the sail."""
		T, n = (0.0, 0.03, 0.08, 0.17, 0.27, 0.36, 0.43, 0.49, 0.58, 0.68, 0.78, 0.89, 1.0), 6
		pts = [self.rod(t, sx) - np.array([sx * 0.2 * (1 - smoothstep(0, 0.08, t)), 0, 0]) for t in T]
		V, F, W = [], [], []
		for i, t in enumerate(T):
			way = unit(pts[min(i + 1, len(T) - 1)] - pts[max(i - 1, 0)])
			side = unit(np.cross(way, IN))
			up = np.cross(side, way)
			r = float(np.interp(t, [0, 0.03, 0.1, 0.38, 0.44, 0.5, 0.75, 1], [0.14, 0.27, 0.21, 0.155, 0.19, 0.15, 0.1, 0.014]))
			V += [pts[i] + r * (math.cos(TAU * j / n) * side + math.sin(TAU * j / n) * up) for j in range(n)]
			W += [self.finger_w(s, t)] * n
		for i in range(len(T) - 1):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [tuple(range(n)), tuple((len(T) - 1) * n + j for j in reversed(range(n)))]
		a, b = WING_ROOT * (sx, 1, 1), WING_TIP * (sx, 1, 1)

		def paint(P, N, C):
			t = seg_t(P, a, b)
			col = self.leather(P, N, C, t * 10, N @ IN)
			col = mix(col, mix(np.tile(C["leg"], (len(P), 1)), C["back"], 0.4) * (0.9 + 0.3 * noise3(P * (9, 3, 3)))[:, None], 0.7)
			return mix(col, C["dark"], 0.35 * smoothstep(0.85, 1.0, t))
		self.soft_piece(f"wing{s}", V, F, W, paint, 1.0)

	def leather(self, P, N, C, u, v, clouds=0.5):
		"""Membrane: soft lengthwise folds, a few faint struts, only a hint of the hide's scales."""
		n = len(P)
		A = np.tile([0, 0, 1.0], (n, 1))
		shade, seam, tone, _, _ = dino_skin.hide(P, N, P[:, 2], A, np.full(n, self.SCALE * 0.8), np.zeros(n), np.full(n, 3.0))
		cloud = fbm(P, 1.1, 3, 5) - 0.5
		fold = noise3(np.stack([v * 9 + 20, u * 0.5 + 9, P[:, 0] * 2 + 9], 1)) - 0.5
		fine = noise3(np.stack([v * 26 + 20, u * 1.1 + 9, P[:, 0] * 2 + 9], 1)) - 0.5
		col = np.tile(C["wing"], (n, 1)) * (1 + clouds * cloud + 0.36 * fold + 0.2 * fine + 0.13 * np.clip(shade, -1, 1) + 0.08 * (tone - 0.5) - 0.08 * seam)[:, None]
		return col * (0.9 + 0.16 * smoothstep(-0.5, 0.9, N[:, 2] + 0.5 * np.abs(N[:, 0])))[:, None]

	def occlusion(self, P, N, **kw):
		"""The thigh right under the sail would show through it as a dark stain."""
		o = super().occlusion(P, N, **kw)
		return o * (1 - smoothstep(0.05, 0.1, np.abs(self.sdf(P))) * (P[:, 2] < 10.5))

	def sail(self, s, sx):
		"""The membrane, one wide sheet as in the pictures of the living animal: its front edge is the arm from the hand to the elbow,
		its upper edge lies on the flank, its lower edge is the wing finger, and past the hip it narrows along the finger to the tip."""
		# Rows across the sheet: where they start on the finger, and where they end (y, z) on arm or flank, or how wide the blade is.
		rows = [(0.0, (1.92, 0.75)), (0.035, (1.93, 1.6)), (0.075, (1.97, 2.7)), (0.125, (1.96, 3.7)), (0.18, (1.5, 4.7)), (0.235, (1.0, 5.6)), (0.3, (0.6, 6.5)),
			(0.37, (0.1, 6.9)), (0.44, (-0.45, 6.85)), (0.51, (-0.92, 6.62)), (0.59, (-1.4, 6.55)), (0.67, 1.36), (0.75, 1.12), (0.83, 0.8), (0.91, 0.44), (1.0, 0.02)]
		ns, arm_rows, flank_rows = 8, 6, 10
		S = np.linspace(0, 1, ns)
		x_skin = lambda y, z: max((x for x in np.linspace(0.3, 1.9, 81) if self.sdf(np.array([[x, y, z]]))[0] < 0), default=0.0)
		G, W = np.zeros((len(rows), ns, 3)), []
		for i, (f, end) in enumerate(rows):
			a = self.rod(f, 1)
			if i < arm_rows:
				b = np.array([1.06, *end])
			elif i < flank_rows:
				b = np.array([x_skin(*end) - 0.08, *end])
			else:
				b = WING_ROOT + (WING_TIP - WING_ROOT) * f + IN * end if i > flank_rows else np.array([0, *end])
				# The trailing edge leaves the hip little by little.
				b[0] = {0: x_skin(*b[1:]) + 0.1, 1: 1.25, 2: 1.85}.get(i - flank_rows, b[0])
			line = a + (b - a) * S[:, None]
			free = i >= flank_rows
			for j, p in enumerate(line):
				if not free and j == ns - 1:
					continue
				# It hangs clear of the thigh, which swings under it, and billows a little.
				near = min(1.0, 4 * (1 - S[j])) if i < flank_rows + 2 else 1.0
				thigh = 1.46 * smoothstep(1.7, 0.9, p[1]) * smoothstep(-3.0, -1.8, p[1]) * smoothstep(1.4, 2.4, p[2])
				p[0] = max(p[0] + 0.24 * math.sin(math.pi * S[j]) * (min(1.0, end / 1.5) if i > flank_rows else 1.0), thigh * near + p[0] * (1 - near), x_skin(p[1], p[2]) + 0.1)
			G[i] = line
			at = (line[-1] * (sx, 1, 1))[None]
			if i < arm_rows:
				end_w = self.leg_w("F" + s, own=(0.0, 1.1))(at)
			else:
				end_w = self.axis_w(at)
			end_w = {k: float(v[0]) for k, v in end_w.items() if not k.startswith("Flank")}
			total = sum(end_w.values())
			hold = 1.0 if i < flank_rows else (0.5, 0.15)[i - flank_rows] if i < flank_rows + 2 else 0.0  # how much the far end keeps to arm or flank
			for q in S:
				w = defaultdict(float)
				for k, v in self.finger_w(s, f).items():
					w[k] += v * (1 - q * hold)
				for k, v in end_w.items():
					w[k] += v / total * q * hold
				best = sorted(w.items(), key=lambda e: -e[1])[:4]
				total_ = sum(v for _, v in best)
				W.append({k: v / total_ for k, v in best if v > 0.02 * total_})
		for _ in range(2):  # no sharp steps where the sheet passes the thigh
			H = G.copy()
			H[1:-1, 1:-1, 0] = 0.4 * G[1:-1, 1:-1, 0] + 0.15 * (G[:-2, 1:-1, 0] + G[2:, 1:-1, 0] + G[1:-1, :-2, 0] + G[1:-1, 2:, 0])
			G = H
		nu, nv = len(rows), ns
		V = np.concatenate([G.reshape(-1, 3) + (h, 0, 0) for h in (-0.03, 0.03)])
		V[:, 0] *= sx
		at = lambda h, i, j: h * nu * nv + i * nv + j
		F = []
		for i in range(nu - 1):
			for j in range(nv - 1):
				q = [at(0, i, j), at(0, i + 1, j), at(0, i + 1, j + 1), at(0, i, j + 1)]
				F += [tuple(q), tuple(k + nu * nv for k in reversed(q))]
		edge = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
		for p, q in zip(edge, edge[1:] + edge[:1]):
			F.append((at(0, *q), at(0, *p), at(1, *p), at(1, *q)))

		def paint(P, N, C):
			y, z = P[:, 1] - WING_ROOT[1], P[:, 2] - WING_ROOT[2]
			fan = np.arctan2(-y, z)  # the folds spread from the hand: 0 up the arm, 0.7 along the finger
			far = np.hypot(y, z)
			col = self.leather(P, N, C, far, fan * 2.2, 0.2)
			thin = np.exp(-((fan - 0.42) / 0.2) ** 2) * smoothstep(1.5, 3.5, far) * smoothstep(7.0, 5.0, far)  # where light shines through
			col = mix(col, C["belly"] * 0.8, 0.26 * thin)
			for k in (0.12, 0.3, 0.5):
				col = mix(col, C["dark"], 0.2 * np.exp(-((fan - k) * far / 0.05) ** 2) * smoothstep(0.5, 2.0, far) * smoothstep(8.0, 5.5, far))
			return col
		self.soft_piece(f"web{s}", V, F, W + W, paint, 0.9)

	# -- paint --
	def uv_scale(self, c):
		"""Twice the detail round the eye, the mouth's corner and the crest; the smooth beak needs none."""
		a, b = self.head_ab(c[None])
		return 1.9 if -0.5 < a[0] < 3.0 and -0.7 < b[0] < 1.5 and abs(c[0]) < 0.8 else 1.0

	def bill(self, P):
		"""1 on the horn of the beak. Its edge runs forwards round the nostril and back under it."""
		a, b = self.head_ab(P)
		edge = np.where(b > 0, 3.0 - 0.5 * smoothstep(0.24, 0.45, b), 2.75 - 0.35 * smoothstep(0, -0.35, b))
		return self.in_face(P) * smoothstep(edge - 0.07, edge + 0.07, a)

	def smooth_skin(self, P, region):
		a, _ = self.head_ab(P)
		return (1 - 0.95 * self.bill(P)) * (1 - 0.35 * self.in_face(P) * smoothstep(0.2, 0.8, a))

	def scales(self, P, region):
		return super().scales(P, region) * np.where(np.isin(region, ["head", "crest"]), 0.75, 1.0)

	def paint_all(self, raster, variant):
		"""The base measures the line of the lips by the length of the head: on this spear it would be far too broad."""
		self.HEAD_LONG = 2.0
		try:
			return super().paint_all(raster, variant)
		finally:
			self.__dict__.pop("HEAD_LONG", None)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.55, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.9, 4, 2) - 0.5)
		a, b = self.head_ab(P)
		on_head = np.isin(region, ["head", "crest"]) & self.in_face(P) | (region == "crest")
		limb = self.once("limb", P, lambda: smoothstep(0.0, 0.5, self.trunk(P)) * smoothstep(7.2, 6.0, z) * ~np.isin(region, ["head", "crest"]))
		inner = smoothstep(0.3, -0.8, N[:, 0] * np.sign(x))
		neck = smoothstep(7.6, 9.2, z)
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["flush"], 0.7 * smoothstep(-0.1, 0.18, wob + 0.4 * wild) * smoothstep(-0.7, 0.2, h) * (1 - 0.6 * neck))
		col = mix(col, C["back"], (0.95 - 0.1 * neck) * smoothstep(-0.12, 0.5, h + 0.9 * wob + 0.4 * wild) * (1 - limb))
		col = mix(col, C["belly"], np.maximum((0.75 + 0.15 * neck) * smoothstep(0.05, -0.75, h + 0.7 * wob + 0.3 * wild) * (1 - limb), 0.5 * inner * limb))
		col = mix(col, C["leg"], 0.9 * smoothstep(4.4, 2.6, z + 1.2 * wob) * limb)
		col = mix(col, C["back"], 0.5 * smoothstep(1.3, 0.2, z + 0.7 * wild) * limb)
		# The arm is darker than the hind leg, like the wing it carries.
		col = mix(col, C["back"], 0.45 * limb * smoothstep(0.45, 0.9, y) * smoothstep(6.6, 5.2, z) * (1 - 0.6 * inner))
		# Broad soft bars: over the flanks, and down the back of the neck.
		bar = bands(y + 0.55 * wob + 0.2 * wild, 0.8, 0.36, 0.35) * smoothstep(-0.85, -0.1, h) * smoothstep(1.4, 0.4, y) * (1 - limb)
		col = mix(col, C["back"], 0.5 * bar * (1 - neck))
		bar = bands(z + 0.8 * wob + 0.25 * wild, 1.25, 0.34, 0.35) * smoothstep(-0.6, 0.2, h) * smoothstep(8.6, 9.6, z) * smoothstep(13.2, 12.4, z)
		col = mix(col, C["back"], 0.65 * bar)
		col = col * (1 + 0.28 * wob + 0.22 * wild)[:, None]
		# The face: a pale patch over the big opening before the eye, dark over crown and nape, a stripe through the eye.
		skin = mix(np.tile(C["mask"], (len(P), 1)), C["back"], 0.92 * smoothstep(0.52, 0.68, b + 0.22 * smoothstep(1.1, 0.7, a) + 0.12 * wild + 0.1 * np.clip(a - 1, 0, 2)))
		skin = mix(skin, C["back"], 0.85 * smoothstep(0.42, 0.12, a - 0.35 * wild - 0.1 * (b < 0)))
		stripe = smoothstep(0.2, 0.07, np.abs(b - 0.34 - 0.12 * np.clip(a - 0.6, 0, 1))) * smoothstep(1.35, 0.75, a)
		skin = mix(skin, C["back"], 0.85 * stripe)
		skin = mix(skin, C["flush"], 0.45 * smoothstep(0.5, 0.0, 2.75 - a) + 0.2 * smoothstep(-0.2, -0.5, b))
		skin = skin * (1 + 0.14 * wob + 0.16 * wild)[:, None]
		# A shallow hollow marks the opening under the skin.
		hollow = smoothstep(1.15, 0.75, np.hypot((a - 1.75) / 0.95, (b - 0.3 + 0.06 * (a - 1.75)) / 0.24))
		skin = skin * (1 - 0.09 * hollow)[:, None]
		col = mix(col, skin, on_head * 1.0)
		grain = noise3(np.stack([x * 12 + 20, a * 1.3 + 9, b * 14 + 20], 1)) - 0.5
		horn = C["beak"] * (1 + 0.32 * grain + 0.2 * smoothstep(5.2, 2.6, a) - 0.12 * smoothstep(0.02, -0.2, b))[:, None]
		horn = mix(horn, C["flush"], 0.22 * smoothstep(3.7, 2.7, a))
		col = mix(col, horn, self.bill(P))
		return col

	# -- motion --
	def m_graze(self, A, T, t, f):
		"""Picks about like a marabou: the stiff neck swings down from the shoulders, the tip of the beak nips at the ground, then
		the head comes up a little with the beak held flatter, to swallow."""
		m, H = self.M["graze"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		u = (t * m["bites"]) % 1.0
		up = min(1.0, max(0.0, spline(u, [(-0.2, 1), (0.0, 0), (0.08, 0), (0.36, 0), (0.42, 0), (0.62, 1), (0.8, 1), (1.0, 0), (1.08, 0)])))
		nip = max(0.0, math.sin(TAU * 2 * u / 0.5)) if u < 0.4 else 0.0
		jaw = -0.4 * self.GAPE * nip * (1 - up) - 0.25 * self.GAPE * up * (0.5 - 0.5 * math.cos(TAU * 2 * u / 0.6))
		want = self.MEAL * (1 + nip) + m["up"] * H * up

		def bend(k):
			B, S = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: Vector((0, 0, 0)))
			side = 5 * s(1)
			B["Hips"] = [k * m["hips"], 0, 0]
			B["Spine"], B["Chest"] = [0.4 * k * m["chest"], 0, 0], [0.6 * k * m["chest"], 0.3 * side, 0]
			S["Hips"].z, S["Chest"].z = -k * m["crouch"] * H, -k * m["bow"] * H
			self.spread(B, self.necks, 0, k * m["neck"], m["shares"])
			self.spread(B, self.necks, 1, side)
			B["Head"] = [k * m["head"] + 1.5 * nip + 9 * up, 0.4 * side, 0]
			B["Jaw"] = [jaw, 0, 0]
			return B, S
		lo, hi = 0.0, 1.6
		for _ in range(16):
			k = (lo + hi) / 2
			lo, hi = (k, hi) if self.snout_z(*bend(k)) > want else (lo, k)
		B, S = bend((lo + hi) / 2)
		A.update(B)
		T.update(S)
		self.wag(A, 0.8 * self.M["tail"], t, 1, 0.1, 0.0)
		self.breathe(T, 0.01 * H * s(3))

	# -- legs --
	def limb(self, leg):
		fresh = "D0" not in leg
		super().limb(leg)
		if fresh:
			L = self.rig.length
			leg["max"] = cat_legs.third(L[leg["up"]], L[leg["lo"]], 170)
			if not leg["front"]:  # to the ankle, not the ball
				leg["J0"] = self.rig.rest[leg["hk"]].translation - leg["fet"]
		return leg

	def stance(self, P, leg, dy=0.0, dx=0.0):
		"""The foot stays flat: out of reach, solve_back lifts the heel and the arm swings from the shoulder."""
		return leg["fet"] + Vector((dx, dy, 0)), 0.0

	def gait_target(self, clip, g, leg, t, P):
		return cat_legs.CatLegs.gait_target(self, clip, g, leg, t, P)

	def ankle(self, leg, F, lift):
		return F + Matrix.Rotation(lift, 3, "X") @ leg["J0"]

	def hip_drop(self, clip):
		"""For each frame of a gait, how far the hips have to sink for the ankles to be in reach."""
		key = ("drop", clip)
		if key not in self.memo:
			n, out = self.CLIPS[clip], []
			for f in range(n):
				P = self.rig.fk({b: self.rig.basis(b, R, tr) for b, (R, tr) in self.body(clip, f / n, f).items()})
				need = 0.0
				for leg in self.legs.values():
					if not leg["front"]:
						self.limb(leg)
						F, th = self.gait_target(clip, self.GAITS[clip], leg, f / n, P)
						J, S = self.ankle(leg, F, th + leg["pair"] - math.radians(6)), self.rig.frame0(P, leg["up"]).translation
						r, h = self.limb(leg)["max"] * 0.995, math.hypot(J.x - S.x, J.y - S.y)
						need = max(need, S.z - J.z - math.sqrt(max(r * r - h * h, 0.0)))
				out.append(need)
			d = np.array(out)
			d = np.maximum(d, np.maximum(np.roll(d, 1), np.roll(d, -1)))
			for _ in range(3):
				d = 0.25 * np.roll(d, 1) + 0.5 * d + 0.25 * np.roll(d, -1)
			self.memo[key] = np.maximum(d, out)
			print(f"{clip}: the hips sink {d.min():.2f} to {d.max():.2f} for the feet to reach", flush=True)
		return self.memo[key]

	def solve_back(self, basis, P, leg, F, theta):
		"""Hip and knee bring the ankle over the flat sole; the heel lifts as the gait says, or further if the hip can't reach."""
		rig, hk = self.rig, leg["hk"]
		S, top = rig.frame0(P, leg["up"]).translation, leg["max"]
		m = theta + (leg.get("pair") or 0.0)
		far = lambda q: (self.ankle(leg, F, q) - S).length - top
		if far(m) > 0:
			lo, hi = m, m - math.radians(40)
			for _ in range(24):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if far(mid) > 0 else (lo, mid)
			m = hi
		J = self.ankle(leg, F, m)
		fwd = P["Hips"].to_3x3() @ rig.rest["Hips"].to_3x3().inverted() @ Vector((0, 1, 0))
		self.two_bones(basis, P, leg["up"], leg["lo"], J, fwd, top)
		self.aim(basis, P, hk, F - J)

	def solve_front(self, basis, P, leg, F, theta):
		"""The upper arm swings about half as far as the hand and folds back as the hand is lifted; the wrist opens and closes
		forwards. If the hand is out of reach, the upper arm swings further."""
		rig, sh = self.rig, leg["sh"]
		M, rest = rig.frame0(P, sh), rig.rest
		chest = M.to_3x3() @ rest[sh].to_3x3().inverted()
		v = chest.transposed() @ (F - M.translation)
		v0, e0 = leg["fet"] - rest[sh].translation, rest[leg["up"]].translation - rest[sh].translation
		way = lambda q: math.atan2(q.y, -q.z)
		most = math.radians(38)
		turn = most * math.tanh((0.5 * (way(v) - way(v0)) - 0.55 * max(0.0, v0.length - v.length) / v0.length * 2) / most)
		far = lambda q: (v - Matrix.Rotation(q, 3, "X") @ e0).length - leg["max"]
		if far(turn) > 0:
			for i in range(1, 121):
				hit = [turn + k * math.radians(0.5 * i) for k in (1, -1) if far(turn + k * math.radians(0.5 * i)) <= 0]
				if hit:
					lo, hi = hit[0] - math.copysign(math.radians(0.5), hit[0] - turn), hit[0]
					for _ in range(12):
						mid = (lo + hi) / 2
						lo, hi = (mid, hi) if far(mid) > 0 else (lo, mid)
					turn = hi
					break
		basis[sh] = rig.basis(sh, Matrix.Rotation(turn, 3, "X"))
		P[sh] = M @ basis[sh]
		self.two_bones(basis, P, leg["up"], leg["lo"], F, chest @ Vector((0, 1, 0)), leg["max"])

	def pose(self, clip, f):
		"""The base's pose, then the wing fingers: each points from its hand past the same spot beside the flank."""
		basis = super().pose(clip, f)
		if clip == "Squint":
			return basis
		n = self.CLIPS[clip]
		wide, back = 0.0, 0.0  # degrees: how far the fingers open
		if clip == "Startle":
			k = spline(f, [(0, 0), (4, 0), (13, 1), (18, 0.75), (25, 0.25), (33, 0)])
			wide, back = 15 * k, 13 * k
		elif clip == "Struggle":
			k = 0.5 - 0.5 * math.cos(TAU * 2 * f / n)
			wide, back = 4 + 8 * k, 3 + 9 * k
		elif clip in ("Run", "Flee"):
			wide, back = 7.0, 3.0
		P = self.rig.fk(basis)
		for s, sx in SIDES.items():
			a, b = Vector(WING_ROOT * (sx, 1, 1)), Vector(WING_TIP * (sx, 1, 1))
			spot = P["Spine"] @ self.rig.rest["Spine"].inverted() @ (a + 0.76 * (b - a))
			for i, share in ((1, 1.0), (2, 1.25)):
				M = self.rig.frame0(P, f"Wing{s}_{i}")
				if i == 1:
					way = (spot - M.translation).normalized()
				turn = Matrix.Rotation(math.radians(sx * wide * share), 3, "Y") @ Matrix.Rotation(math.radians(back * share), 3, "X")
				self.aim(basis, P, f"Wing{s}_{i}", turn @ way)
		return basis

	def self_check(self, clips=None, every=1):
		"""The base's checks. The web is skin that hangs between arm, flank and thigh: its rim is meant to lie under theirs.
		The base takes a point for inside when the nearest skin faces away from it. Beside the sharp crease behind a thigh that
		is also so a stud out in the open, so against the whole skin a point counts only if rays from it say the same."""
		whole = sum(len(p.vertices) == 3 and self.kind[p.vertices[0]] == Z.BODY for p in self.ob.data.polygons)

		class Tree:
			@staticmethod
			def FromPolygons(V, faces):
				t = Tree()
				t.tree, t.closed = BVHTree.FromPolygons(V, faces), len(faces) >= whole
				return t

			def crossings(self, p, way):
				n, way = 0, Vector(way)
				while (hit := self.tree.ray_cast(p, way)[0]) is not None:
					n, p = n + 1, hit + 1e-4 * way
				return n

			def find_nearest(self, p):
				at, nrm, i, dist = self.tree.find_nearest(p)
				if self.closed and at is not None and (p - at).dot(nrm) < 0 and all(self.crossings(p, w) % 2 == 0 for w in ((0.13, 0.98, 0.07), (0.97, 0.2, 0.1), (-0.96, 0.15, 0.2))):
					nrm = -nrm
				return at, nrm, i, dist
		web = [p for p in self.pieces if p["name"].startswith("web")]
		for p in web:
			p["name"] = "tongue_" + p["name"]  # the base leaves tongues out
		try:
			dino_common.BVHTree = Tree
			return super().self_check(clips, every)
		finally:
			dino_common.BVHTree = BVHTree
			for p in web:
				p["name"] = p["name"][7:]


if __name__ == "__main__":
	main(Quetzalcoatlus)  # noqa: F405
