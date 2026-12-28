"""Farmerville ankylosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/ankylosaurus.py --draft --mouth     # options in zone6_common.py and dino_common.py

A living tank: a wide, low, flat-backed barrel, widest and highest at the hips, on short strong legs, the front pair shorter
and bent. Built on kentrosaurus.py (hooves, body mesh, countershading).

Skull (CMN 8880 and AMNH 5214, Arbour and Mallon 2017; shares of its length): as wide over the brows as it is long, a triangle
from above, about half as high. Four pyramids of horn at the back corners: the upper pair runs on from the ridge of the brow,
back and out; the lower pair points down, back and out. The nostril lies far back on the side of the snout, under a swollen
bulge that hangs over the cheek, and can't be seen from in front. Beak broad, without teeth, narrower than the back of the
head. Eye small, low under the shelf of the brow, looking sideways.
Armour: two half rings of six plates over the neck, then a few large low keeled plates in loose cross rows, flat triangles
along flank and tail. Each is a mesh of its own that lies on the skin and moves with it. The back half of the tail is a stiff
handle; the club is one wide low knob, two large side lobes and a small end one (60 long, 49 wide, 19 high in AMNH 5214).
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (PIECE, SIDES, TAU, Dino, Trunk, _len, cone, const_w, ell, fbm, four_legs, main, mix, noise3, rgb,  # noqa: E402
	rot_x, seg_t, smoothstep, spline, unit)
from kentrosaurus import Kentrosaurus  # noqa: E402

# The armour of one side, neck to tail: y, degrees out from the ridge of the back, half length, half width, height of the
# keel, and how triangular it is (0 an oval, 1 a triangle that points outwards).
ARMOUR = [
	(4.62, 27, 0.33, 0.33, 0.10, 0.0), (4.5, 78, 0.33, 0.30, 0.13, 0.3),  # first half ring
	(3.55, 25, 0.46, 0.43, 0.11, 0.0), (3.42, 72, 0.46, 0.42, 0.15, 0.3),  # second half ring
	(2.0, 24, 0.68, 0.55, 0.12, 0.0), (1.8, 66, 0.66, 0.58, 0.19, 0.3),
	(0.4, 24, 0.68, 0.60, 0.12, 0.0), (0.2, 65, 0.68, 0.60, 0.21, 0.3),
	(-1.2, 25, 0.66, 0.56, 0.13, 0.0), (-1.4, 68, 0.62, 0.52, 0.25, 0.6),
	(-2.65, 27, 0.46, 0.38, 0.12, 0.0), (-2.75, 80, 0.48, 0.36, 0.24, 1.0),
	(-3.8, 80, 0.42, 0.26, 0.21, 1.0), (-4.75, 80, 0.33, 0.18, 0.16, 1.0),
]
# Middles of the few flat tiles on top of the skull (|x|, a), unequal in size, and how strongly each pushes its edges out.
TILES = np.array([(0, 1.5), (0.4, 0.98), (0, 0.38), (0.72, 0.4)])
PUSH = np.array([0.0, 0.06, 0.1, 0.0])
BIG = 1.12  # the head as a whole, against the measures of the skull below


class Ankylosaurus(Kentrosaurus):
	SPECIES = "Ankylosaurus"
	VARIANTS = ["Brown", "Slate", "Moss", "RedRock"]
	SPINE = [(-7.7, 1.06, 0.2, 0.17, 0.17), (-6.5, 1.06, 0.25, 0.21, 0.22), (-5.2, 1.22, 0.33, 0.29, 0.31), (-4.0, 1.84, 0.6, 0.54, 0.58),
		(-3.0, 2.56, 1.08, 0.94, 1.02, 2.1), (-2.0, 2.95, 1.74, 1.33, 1.28, 2.3), (-0.8, 3.02, 2.16, 1.46, 1.46, 2.4), (0.4, 3.02, 2.14, 1.42, 1.5, 2.4),
		(1.7, 2.92, 2.0, 1.32, 1.46, 2.4), (2.8, 2.82, 1.62, 1.2, 1.3, 2.4), (3.7, 2.64, 1.16, 0.94, 0.98, 2.2), (4.5, 2.52, 0.85, 0.7, 0.72), (5.3, 2.46, 0.6, 0.44, 0.5)]
	TAIL_CUTS, FORE_CUTS = (4.7, 3.9, 3.1, 2.2, 1.0), (7.0, 8.2, 9.6, 10.6, 11.5)
	TOES_B = [(-34, 0.4), (0, 0.45), (34, 0.4)]
	TOES_F = [(-74, 0.3), (-37, 0.33), (0, 0.35), (37, 0.33), (74, 0.3)]
	RIBS = (6.6, 9.0)
	HIND = dict(x=1.3, top=(-1.0, 2.75), knee=(-0.62, 1.72), ankle=(-1.08, 0.72), ball=(-0.95, 0.24), ground=-0.8, toe=0.22, soft=(0.26, 0.18, 0.12, 0.1))
	FRONT = dict(x=1.32, blade=(2.0, 2.65), top=(2.72, 1.85), joint=(2.3, 1.12), foot=(2.5, 0.34), ground=2.62, toe=0.14, soft=(0.26, 0.17, 0.11, 0.09))
	HEAD_AT, TILT, HEAD_LONG = (5.1, 2.62), 16, 2.1 * BIG
	LIP = [(1.12 * BIG, -0.36 * BIG), (1.45 * BIG, -0.375 * BIG), (1.8 * BIG, -0.4 * BIG), (2.3 * BIG, -0.46 * BIG)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.56, -0.33), 0.3, (0.1, 0.09), 18
	NOSTRILS = (0.6, 1.6, -0.02, 0.095, 0.055, -20)
	VOXEL = 0.04
	LO, HI = (-2.75, -8.9, -0.1), (2.75, 7.7, 5.3)
	SIZE = ((4.0, 5.4), (15.2, 16.8), (4.6, 5.4))
	TOE, HEEL, SOLE = 0.5, -0.4, 0.62
	LID = dict(Dino.LID, low=-64, low_close=52)
	EYE = dict(r=0.125, sink=0.54, origin=(0.3, 6.08, 2.4), aim=(1, 0.05, 0.0), gaze=(0.93, 0.34, 0.02))
	HEAD_LOOK = (0, 0.05, -0.1, 2.9)
	NECK = dict(at=(0, 4.1, 2.5), axis=(0, 1, -0.05), reach=2.2)
	SCALE = 0.05
	TRIS, FACE_DETAIL = 3950, 0.22
	GAIT = four_legs(2.75, walk=(40, 0.7, 0.55, 0.07), run=(20, 0.5, 0.6, 0.11), flee=(16, 0.44, 0.68, 0.13))
	FOLDS = [
		([(3.25, 3.0), (3.1, 2.55), (3.1, 2.1), (3.25, 1.75)], 0.04, 0.07, -1),  # in front of the shoulder
		([(1.45, 3.1), (1.5, 2.6), (1.65, 2.1), (1.9, 1.75)], 0.05, 0.08, 1),  # behind the shoulder
		([(2.95, 1.42), (2.6, 1.3), (2.0, 1.42)], 0.035, 0.055, -1),  # elbow
		([(2.8, 0.62), (2.45, 0.56), (2.1, 0.62)], 0.02, 0.035, -1),  # wrist
		([(0.15, 3.0), (0.08, 2.6), (0.05, 2.15), (-0.05, 1.75)], 0.055, 0.085, -1),  # groin, in front of the thigh
		([(-0.1, 1.55), (-0.6, 1.4), (-1.2, 1.5)], 0.035, 0.055, 1),  # knee
		([(-0.6, 0.66), (-1.05, 0.6), (-1.5, 0.7)], 0.024, 0.04, 1),  # ankle
	]
	M = dict(look=11, breath=0.6, tail=3,
		walk=dict(bob=0.012, roll=2.4, yaw=3, sway=0.03, pump=1.6, tail=5),
		run=dict(bob=0.025, roll=2, yaw=3, pitch=-1, neck=-1, pump=2.2, tail=5, lift=-5),
		flee=dict(bob=0.03, roll=2, yaw=3.5, pitch=-1.5, neck=1, pump=2.6, tail=6, lift=-7, jaw=-6),
		graze=dict(hips=-2, chest=-7, neck=-34, head=-6, crouch=0.02, bow=0.08, bites=3, up=0.07),
		startle=dict(jump=0.1, crouch=0.07, pitch=4, neck=7, jaw=0.7),
		struggle=dict(back=0.04, crouch=0.12, pitch=2, thrash=8, step=0.03, tail=0),
		exhausted=dict(crouch=0.06, pitch=-1.5, neck=-20, head=2, jaw=0.4, heave=0.035))
	HORN = dict(horn=rgb(134, 100, 68), root=rgb(106, 76, 48), tip=rgb(172, 142, 106), claw=rgb(92, 80, 64), beak=rgb(78, 66, 54), iris=rgb(168, 104, 42))
	COATS = {
		"Brown": dict(HORN, hide=rgb(158, 118, 76), back=rgb(118, 82, 50), belly=rgb(208, 178, 134), dark=rgb(52, 36, 26), band=rgb(92, 60, 38), lid=rgb(176, 136, 92)),
		"Slate": dict(HORN, hide=rgb(116, 122, 128), back=rgb(78, 84, 92), belly=rgb(180, 178, 170), dark=rgb(36, 38, 44), band=rgb(58, 64, 74), lid=rgb(136, 142, 146),
			horn=rgb(104, 109, 114), root=rgb(78, 83, 90), tip=rgb(152, 154, 150), claw=rgb(70, 70, 74), beak=rgb(58, 60, 66)),
		"Moss": dict(HORN, hide=rgb(112, 116, 66), back=rgb(74, 80, 44), belly=rgb(188, 178, 124), dark=rgb(34, 38, 24), band=rgb(54, 58, 34), lid=rgb(132, 136, 84),
			horn=rgb(104, 106, 64), root=rgb(76, 80, 46), tip=rgb(150, 146, 102), claw=rgb(78, 72, 52), beak=rgb(66, 62, 46)),
		"RedRock": dict(HORN, hide=rgb(166, 86, 56), back=rgb(118, 56, 40), belly=rgb(220, 172, 130), dark=rgb(54, 26, 22), band=rgb(88, 40, 32), lid=rgb(184, 108, 76),
			horn=rgb(142, 78, 54), root=rgb(110, 54, 40), tip=rgb(184, 126, 92), claw=rgb(84, 62, 52), beak=rgb(74, 52, 46)),
	}
	# The skull and the lower jaw as lofts from back to front: a, b of the line, half width, height over and depth under it, squareness.
	SKULL = [(-0.12, 0.0, 0.62, 0.34, 0.4, 2.4), (0.2, 0.05, 0.9, 0.43, 0.42, 2.4), (0.62, 0.06, 0.86, 0.47, 0.42, 2.3), (1.05, 0.02, 0.73, 0.45, 0.42, 2.3),
		(1.45, -0.05, 0.57, 0.37, 0.38, 2.4), (1.76, -0.2, 0.47, 0.35, 0.28, 2.4), (2.0, -0.35, 0.39, 0.27, 0.18, 2.4), (2.14, -0.43, 0.27, 0.1, 0.1, 2.2)]
	CHIN = [(0.3, -0.36, 0.5, 0.18, 0.2, 2.3), (0.75, -0.42, 0.52, 0.18, 0.2, 2.3), (1.3, -0.46, 0.44, 0.14, 0.17, 2.3), (1.75, -0.51, 0.36, 0.1, 0.13, 2.2), (2.08, -0.545, 0.25, 0.06, 0.07, 2.0)]
	# Horns (x, a, b): root, tip, radius at the root.
	CORNER = [((0.7, 0.36, 0.08), (1.17, -0.24, 0.2), 0.34), ((0.68, 0.52, -0.3), (1.06, 0.14, -0.66), 0.33)]

	# -- armour --
	def stand(self, y, off, lean, out, sx):
		"""kentrosaurus.py's, on a trunk too wide for its search: (point on the skin, way out of the body, way along the back)."""
		c, t = self.trunk, np.array([0, 1.0, 0])
		o = np.array([0, y, np.interp(y, c.C[:, 0], c.C[:, 1])])
		d = np.array([sx * math.sin(math.radians(off)), 0, math.cos(math.radians(off))])
		P = o + np.linspace(0, 3, 1501)[:, None] * d
		return P[int(np.argmax(self.sdf(P) > 0))], d, t

	def skin_w(self, P):
		"""The weights of the skin at each point, as skin() mixes them: a plate bends with what lies under it."""
		D = np.array([q.sdf(P) for q in self.PARTS])
		over = D - D.min(0)
		W = {}
		for q, o in zip(self.PARTS, over):
			m = np.where(o > 4 * q.tau, 0, np.exp(-o / q.tau))
			if m.any():
				for b, w in q.bones(P).items():
					W[b] = W.get(b, 0) + m * w
		out = []
		for i in range(len(P)):
			top = sorted(((b, float(w[i])) for b, w in W.items() if w[i] > 0), key=lambda v: -v[1])[:4]
			s = sum(w for _, w in top)
			top = [(b, w) for b, w in top if w > 0.02 * s]
			s = sum(w for _, w in top)
			out.append({b: w / s for b, w in top})
		return out

	def plate(self, name, y, off, long, wide, high, tri, sx):
		"""A low keeled plate that lies on the skin: a rim a little under it, a rounded edge, and a ridge along its middle."""
		root, d, t = self.stand(y, off, 0, off, sx)
		n = unit(self.gradient(root[None])[0])
		t = unit(t - (t @ n) * n)
		q = np.cross(t, n)
		q = q * np.sign(q @ (d - n * (d @ n)) + 1e-9) if abs(d @ q) > 1e-3 else q * sx
		q = q if q[0] * sx > 0 or abs(q[0]) < 0.3 else -q
		q = -q if q[2] > 0.3 else q  # outwards and down the flank
		N = 12
		ph = TAU * np.arange(N) / N
		c, s = np.cos(ph), np.sin(ph) * np.abs(np.sin(ph)) ** 0.15
		out = tri * np.clip(s, 0, 1)  # the side that points outwards narrows to a rounded corner
		rim = np.stack([c * long * (1 - 0.55 * out) - 0.18 * long * out, s * wide * (1 + 0.3 * out)], 1)
		mid = (0.08 + 0.2 * tri) * wide
		ridge = np.array([[u * long, mid + e * 0.07 * wide] for e in (1, -1) for u in (0.62 - 0.22 * tri, 0.0, -0.62)])  # a narrow blunt keel
		flat = np.concatenate([rim, rim * 0.985, rim * 0.86, ridge])
		rise = np.concatenate([np.full(N, -0.07), np.full(N, 0.05), np.full(N, 0.05 + 0.3 * high), np.tile(0.05 + high * np.array([0.66, 1.0, 0.74]), 2)])
		V, foot = [], []
		for (u, v), h in zip(flat, rise):
			o = root + t * u + q * v
			line = o + np.linspace(0.5, -0.9, 281)[:, None] * n
			p = line[int(np.argmax(self.sdf(line) <= 0))]
			foot.append(p)
			V.append(p + n * h)
		V, foot = np.array(V), np.array(foot)
		F = [tuple(range(N))[::-1]]
		for k in range(2):
			F += [(k * N + j, k * N + (j + 1) % N, (k + 1) * N + (j + 1) % N, (k + 1) * N + j) for j in range(N)]
		m = 3 * N
		near = [0, 0, 1, 1, 1, 2, 2, 5, 4, 4, 4, 3]  # the corner of the keel that each corner of the inner rim runs up to
		for j in range(N):
			a, b, i, k = 2 * N + j, 2 * N + (j + 1) % N, m + near[j], m + near[(j + 1) % N]
			F.append((a, b, k) if i == k else (a, b, k, i))
		F += [(m, m + 1, m + 4, m + 3), (m + 1, m + 2, m + 5, m + 4)]
		self.piece(name, V, F, "Hips", self.bone_paint(root, t, q, long, wide), 0.75, root)
		self.pieces[-1]["each"] = self.skin_w(foot)

	def bone_paint(self, root, t, q, long, wide):
		"""Weathered horn: rubbed pale along the ridge, darker towards the edge, with soft streaks."""
		seed = 7 * abs(root[1]) + 3 * abs(root[2])

		def paint(P, N, C):
			d = P - root
			u, v = d @ t / long, d @ q / wide
			r = np.hypot(u, v - 0.1)
			soft = noise3(np.stack([u * 1.3 + 20 + seed, v * 1.3 + 20, np.full(len(P), seed)], 1)) - 0.5
			streak = noise3(np.stack([u * 1.4 + 30, v * 7 + 30 + seed, np.full(len(P), seed)], 1)) - 0.5
			c = mix(np.tile(C["horn"], (len(P), 1)), C["root"], smoothstep(0.45, 1.0, r + 0.35 * soft))
			c = mix(c, C["tip"], 0.5 * smoothstep(0.34, 0.0, np.abs(v - 0.12) + 0.3 * soft) * smoothstep(0.95, 0.5, np.abs(u)))
			c = mix(c, C["dark"], 0.55 * smoothstep(0.035, -0.02, self.sdf(P)))
			return c * ((1 + 0.22 * soft + 0.16 * streak) * (0.9 + 0.14 * smoothstep(-0.4, 0.9, N[:, 2])))[:, None]
		return paint

	def extras(self):
		for s, sx in SIDES.items():
			for i, row in enumerate(ARMOUR):
				self.plate(f"plate{s}{i}", *row, sx)
		self.teeth(True, (0.14, 0.24, 0.34), 0.03, 0.02, inset=0.09, n=4)
		self.tongue(1.2, 1.8, 0.14, n=6)
		for fb, L, toes, r in (("B", self.HIND, self.TOES_B, 0.185), ("F", self.FRONT, self.TOES_F, 0.125)):
			for s, sx in SIDES.items():
				for i, (deg, long) in enumerate(toes):
					q = math.radians(sx * deg)
					d = np.array([math.sin(q), math.cos(q), 0.0])
					self.hoof(f"hoof{fb}{s}{i}", np.array([sx * L["x"], L["ball" if fb == "B" else "foot"][0], 0]) + d * (long + 0.25 * r), d, r, f"Leg{fb}{s}_Hoof")

	def build_mesh(self):
		ob = super().build_mesh()
		for k, p in enumerate(self.pieces):
			if "each" in p:
				self.fixed.update(zip(np.nonzero(self.kind == PIECE + k)[0].tolist(), p["each"]))
		return ob

	# -- anatomy --
	def head_loft(self, name, stations, k, region):
		T = Trunk([(*(BIG * v for v in s[:5]), s[5]) for s in stations], 60)
		self.add(name, lambda P: T(np.stack([P[:, 0], *self.head_ab(P)], 1)), k, self.head_w, region)

	def shape(self):
		self.hind_leg((0.86, 0.56), 0.46, (0.47, 0.36), (0.36, 0.37), flat=0.72, k=0.36, lean=0.25)
		self.front_leg((0.55, 0.58), (0.54, 0.42), (0.4, 0.31), flat=0.75, k=0.32)
		for s, sx in SIDES.items():
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * self.FRONT["x"]
			self.add("elbow" + s, ell((x + sx * 0.1, 2.18, 1.3), (0.3, 0.32, 0.38), rot_x(20)), 0.2, w, "leg")
			self.add("breast" + s, ell((sx * 0.6, 2.85, 2.2), (0.65, 0.65, 0.7)), 0.5, self.axis_w, "torso")
		self.toes("B", self.TOES_B, (0.24, 0.2), k=0.05, pad=(0.4, 0.42, 0.3))
		self.toes("F", self.TOES_F, (0.16, 0.135), k=0.04, pad=(0.33, 0.33, 0.24))
		# The club: two side lobes, a small end one, and the handle running into them.
		tail = const_w(**{f"Tail{len(self.TAIL_CUTS)}": 1.0})
		for sx in SIDES.values():
			self.add("lobe", ell((sx * 0.47, -7.4, 1.06), (0.47, 0.88, 0.37)), 0.05, tail, "club")
		self.add("lobe", ell((0, -8.28, 1.06), (0.46, 0.36, 0.28)), 0.05, tail, "club")
		self.head_loft("skull", self.SKULL, 0.22, "head")
		self.head_loft("jaw", self.CHIN, 0.05, "jaw")
		self.head_cone("brow", (0.93, 0.3, 0.2), (0.82, 1.3, 0.25), 0.17, 0.12, k=0.1, squash=(1.2, 0.75), pair=True)  # the shelf over the eye
		self.head("bulge", (0.5, 1.56, 0.11), (0.2, 0.36, 0.17), k=0.16, pair=True)  # over the nostril
		self.head("cheek", (0.74, 0.88, -0.34), (0.18, 0.4, 0.18), k=0.12, pair=True)
		for sx in SIDES.values():
			for p, q, r in self.CORNER:
				a, b = (self.hp(*(BIG * np.array(v) * (sx, 1, 1))) for v in (p, q))
				self.add("horn", cone(a, b, BIG * r, 0.055), 0.1, const_w(Head=1.0), "head", 0.05)

	def horns(self, P):
		"""0 on the skull, 1 at the tip of a corner horn."""
		def f():
			best = np.zeros(len(P))
			Q = np.stack([np.abs(P[:, 0]), *self.head_ab(P)], 1)
			for p, q, r in self.CORNER:
				p, q, r = BIG * np.array(p), BIG * np.array(q), BIG * r
				t = (Q - p) @ (q - p) / ((q - p) @ (q - p))
				d = _len(Q - p - np.clip(t, 0, 1)[:, None] * (q - p))
				best = np.maximum(best, np.clip(t, 0, 1) * (d < 1.4 * r))
			return best
		return self.once("horns", P, f)

	def detail(self, P):
		w = Dino.detail(self, P) * (1 - 0.3 * smoothstep(1.6, 1.2, P[:, 2]) - 0.25 * smoothstep(0.7, 0.4, P[:, 2]))
		return w * (1 - 0.4 * smoothstep(-6.2, -6.8, P[:, 1]))

	def nostril(self, P):
		return Dino.nostril(self, P)

	# -- paint --
	def club(self, P):
		return smoothstep(-6.45, -6.85, P[:, 1])

	def beak(self, P):
		"""A low band of horn round the front of the mouth."""
		def f():
			a, b = self.head_ab(P)
			rag = 0.06 * (fbm(P, 3, 2, 9) - 0.5)
			return smoothstep(1.56 * BIG, 1.66 * BIG, a + rag - 0.9 * np.abs(b - self.lip(a))) * smoothstep(0.27, 0.2, b - self.lip(a) + rag)
		return self.once("beak", P, f)

	def smooth_skin(self, P, region):
		a, _ = self.head_ab(P)
		face = np.isin(region, ["head", "jaw"])
		return (1 - self.beak(P) * face) * (1 - smoothstep(0.2, 0.36, self.horns(P))) * (1 - self.club(P))

	def pattern(self, P, N, region, C):
		col = self.counter(P, N, region, C)
		_, h = self.along(P)
		a, b = self.head_ab(P)
		head, limb = np.isin(region, ["head", "jaw"]), self.limbs(P)
		wob = self.once("bandwob", P, lambda: fbm(P, 0.8, 3, 5) - 0.5)
		fine = self.once("bandfine", P, lambda: fbm(P, 2.4, 3, 8) - 0.5)
		trunk = (1 - limb) * smoothstep(0.55, -0.35, a)
		col = mix(col, C["band"], 0.4 * smoothstep(0.1, 0.65, h + 1.3 * wob + 0.6 * fine) * trunk)  # a dark back with a ragged edge
		col = mix(col, C["band"], 0.4 * limb * smoothstep(1.2, 0.3, P[:, 2] + 0.6 * wob))
		# The skull: large flat tiles on top, horn on the corners, a dark beak.
		def tiles():
			d = np.sort(_len(np.abs(np.stack([P[:, 0], a / BIG], 1))[:, None] * (1 / BIG, 1) - TILES[None]) - PUSH, 1)
			mid = np.where(a > 1.3 * BIG, 9, 2 * np.abs(P[:, 0]) + 9 * smoothstep(0.62, 0.72, np.abs(a / BIG - 0.98) + 0.3))  # the seam between the two over the brows
			return np.minimum(d[:, 1] - d[:, 0], mid)
		top = smoothstep(0.35, 0.7, N @ self.UP) * smoothstep(1.85 * BIG, 1.6 * BIG, a) * smoothstep(-0.05, 0.2, a) * head
		gap = self.once("tiles", P, tiles)
		col = mix(col, C["horn"], 0.35 * top)
		col = mix(col, C["dark"], 0.34 * top * smoothstep(0.075, 0.0, gap))
		horn = smoothstep(0.2, 0.36, self.horns(P) + 0.3 * fine) * head
		streak = (noise3(np.stack([P[:, 0] * 5 + 20, a * 2 + 20, b * 5 + 20], 1)) - 0.5)[:, None]
		col = mix(col, mix(np.tile(C["root"], (len(P), 1)), C["tip"], self.horns(P)) * (1 + 0.25 * streak), 0.9 * horn)
		beak = self.beak(P) * head
		col = mix(col, C["beak"] * (0.95 + 0.4 * streak + 0.12 * smoothstep(0, 0.9, N[:, 2])[:, None]), beak)
		knob = C["horn"] * (1 + 0.3 * wob + 0.25 * fine + 0.3 * streak[:, 0])[:, None]
		return mix(col, mix(knob, C["root"], smoothstep(0.1, -0.7, N[:, 2])), self.club(P))

	# -- motion --
	def wag(self, A, size, t, n=1, late=0.09, at=0.0, pitch=0.0, zero=False):
		"""The tail bends in its front half only; the handle stays stiff and carries the club level."""
		for i, k in enumerate((1.0, 1.1, 0.8, 0.12, 0.0)):
			ph = at - late * i
			A[f"Tail{i + 1}"][1] += size * k * (math.sin(TAU * (n * t + ph)) - (math.sin(TAU * ph) if zero else 0))
			A[f"Tail{i + 1}"][0] += pitch * (0.4, 0.3, 0.2, 0.1, 0.0)[i]

	def act(self, A, T, clip, t, f):
		if clip == "Startle":  # the club lashes out to one side and back
			for i, k in enumerate((1.0, 1.0, 0.8, 0.15)):
				A[f"Tail{i + 1}"][1] += k * spline(f, [(0, 0), (6 + i, -7), (13 + i, 17), (20 + i, -9), (26 + i, 2), (33, 0)])
		elif clip == "Struggle":  # feet planted, the club thrown from side to side
			for i, k in enumerate((1.0, 1.0, 0.75, 0.15)):
				A[f"Tail{i + 1}"][1] += 17 * k * math.sin(TAU * (t - 0.07 * i))
				A[f"Tail{i + 1}"][0] -= 2.5 * k

		elif clip == "Exhausted":  # the club sinks, but not to the ground
			A["Tail1"][0] -= 3
			A["Tail2"][0] -= 3

	def self_check(self, clips=None, every=1):
		return Dino.self_check(self, clips, every)


if __name__ == "__main__":
	main(Ankylosaurus)
