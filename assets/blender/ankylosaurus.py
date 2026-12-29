"""Farmerville ankylosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/ankylosaurus.py --draft --mouth     # options in zone6_common.py and dino_common.py

A living tank: a wide, low, flat-backed barrel, widest and highest at the hips, on short strong legs, the front pair shorter
and bent. Built on kentrosaurus.py (hooves, body mesh, countershading).

Head after the life models people know: broad, deep and triangular, covered with eight large thick tiles of horn, an angular
shelf over the eye, a pair of pyramid horns at the back corners that point out, back and up, and a pair on the cheeks that
points out and down. The nostril lies far back on the side of the snout; the beak is without teeth.
Armour: a tough dark shell over neck, back and tail that ends in a thick lip along the flank; under it the hide is pale and
finely creased. On the shell stand keeled spikes, each on a plate of its own with hide all round it, tallest over the
shoulders, and a row that points outwards along the edge and down both sides of the tail. All horn fades from its own colour
at the base to off-white at the tip. The back half of the tail is a stiff handle for the club.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Trunk, _len, const_w, ell, fbm, four_legs, main, mix, noise3, rgb,  # noqa: E402
	rot_x, seg_t, smoothstep, spline, unit)
import gem_eyes  # noqa: E402
import zone6_common as Z  # noqa: E402
from kentrosaurus import Kentrosaurus  # noqa: E402

# The armour of one side, neck to tail: y, degrees out from the ridge of the back, half length, half width, height of the
# point, and how far the point leans back, in shares of the height.
ARMOUR = [
	(4.35, 27, 0.33, 0.27, 0.34, 0.35), (4.3, 78, 0.34, 0.27, 0.46, 0.5),  # over the neck
	(3.3, 25, 0.42, 0.34, 0.5, 0.35), (3.2, 72, 0.44, 0.34, 0.66, 0.45),  # over the shoulders
	(2.1, 20, 0.5, 0.38, 0.56, 0.4), (2.0, 50, 0.52, 0.4, 0.66, 0.45), (1.75, 80, 0.55, 0.33, 0.6, 0.85),
	(0.7, 20, 0.48, 0.37, 0.48, 0.4), (0.55, 49, 0.5, 0.38, 0.54, 0.45), (0.35, 80, 0.5, 0.31, 0.55, 0.85),
	(-0.65, 20, 0.46, 0.35, 0.42, 0.4), (-0.8, 49, 0.47, 0.36, 0.48, 0.45), (-1.0, 80, 0.48, 0.3, 0.52, 0.85),
	(-1.95, 23, 0.42, 0.31, 0.36, 0.4), (-2.25, 76, 0.45, 0.29, 0.52, 0.85),
	(-3.15, 30, 0.32, 0.23, 0.28, 0.4), (-3.4, 80, 0.38, 0.23, 0.44, 0.8),
	(-4.45, 78, 0.32, 0.18, 0.36, 0.8), (-5.4, 78, 0.27, 0.15, 0.28, 0.8),
]
# The tiles of the skull, corners as (degrees out from the middle of the top, a): thickness, extra thickness of the side
# that lies outwards, on both sides or not.
TILES = [
	([(3, -0.02), (3, 0.5), (24, 0.62), (42, 0.44), (43, -0.02)], 0.075, 0.0, True),  # crown
	([(0, 0.57), (-25, 0.69), (-31, 1.08), (0, 1.21), (31, 1.08), (25, 0.69)], 0.085, 0.0, False),  # forehead
	([(31, 0.67), (47, 0.51), (79, 0.57), (77, 1.18), (37, 1.11)], 0.085, 0.1, True),  # brow
	([(0, 1.27), (-29, 1.15), (-33, 1.6), (0, 1.86), (33, 1.6), (29, 1.15)], 0.06, 0.0, False),  # bridge of the snout
	([(37, 1.18), (73, 1.29), (70, 1.68), (52, 1.84), (39, 1.64)], 0.055, 0.0, True),  # side of the snout
]
mix1 = lambda a, b, t: a + (b - a) * t
BIG = 1.12  # the head as a whole, against the measures of the skull below


class Ankylosaurus(Kentrosaurus):
	SPECIES = "Ankylosaurus"
	VARIANTS = ["Brown", "Slate", "Moss", "RedRock"]
	SPINE = [(-7.7, 1.06, 0.2, 0.17, 0.17), (-6.5, 1.06, 0.25, 0.21, 0.22), (-5.2, 1.22, 0.33, 0.29, 0.31), (-4.0, 1.84, 0.6, 0.54, 0.58),
		(-3.0, 2.56, 1.08, 0.94, 1.02, 2.1), (-2.0, 2.95, 1.76, 1.5, 1.28, 2.3), (-0.8, 3.02, 2.04, 1.72, 1.46, 2.3), (0.4, 3.02, 2.0, 1.68, 1.5, 2.3),
		(1.7, 2.92, 1.92, 1.5, 1.46, 2.3), (2.8, 2.82, 1.62, 1.26, 1.3, 2.4), (3.7, 2.64, 1.16, 0.94, 0.98, 2.2), (4.5, 2.52, 0.85, 0.7, 0.72), (5.3, 2.46, 0.6, 0.44, 0.5)]
	TAIL_CUTS, FORE_CUTS = (4.7, 3.9, 3.1, 2.2, 1.0), (7.0, 8.2, 9.6, 10.6, 11.5)
	TOES_B = [(-34, 0.4), (0, 0.45), (34, 0.4)]
	TOES_F = [(-74, 0.3), (-37, 0.33), (0, 0.35), (37, 0.33), (74, 0.3)]
	RIBS = (6.6, 9.0)
	HIND = dict(x=1.3, top=(-1.0, 2.75), knee=(-0.62, 1.72), ankle=(-1.08, 0.72), ball=(-0.95, 0.24), ground=-0.8, toe=0.22, soft=(0.26, 0.18, 0.12, 0.1))
	FRONT = dict(x=1.32, blade=(2.0, 2.65), top=(2.72, 1.85), joint=(2.3, 1.12), foot=(2.5, 0.34), ground=2.62, toe=0.14, soft=(0.26, 0.17, 0.11, 0.09))
	HEAD_AT, TILT, HEAD_LONG = (5.1, 2.62), 16, 2.1 * BIG
	LIP = [(1.12 * BIG, -0.36 * BIG), (1.45 * BIG, -0.375 * BIG), (1.8 * BIG, -0.4 * BIG), (2.3 * BIG, -0.46 * BIG)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.56, -0.33), 0.3, (0.1, 0.09), 18
	NOSTRILS = (0.6, 1.6, -0.02, 0.115, 0.047, -24)
	VOXEL = 0.04
	LO, HI = (-2.75, -8.9, -0.1), (2.75, 7.7, 5.3)
	SIZE = ((4.0, 5.7), (15.2, 16.8), (4.6, 5.4))
	TOE, HEEL, SOLE = 0.5, -0.4, 0.62
	LID = dict(Dino.LID, open=33, close=26, low=-60, low_close=47)
	EYE_SEGS, LID_SEGS = 16, 12
	EYE = dict(r=0.108, sink=0.5, origin=(0.3, 6.08, 2.36), aim=(1, 0.05, 0.0), gaze=(0.9, 0.42, 0.0))
	HEAD_LOOK = (0, 0.05, -0.1, 2.9)
	NECK = dict(at=(0, 4.1, 2.5), axis=(0, 1, -0.05), reach=2.2)
	SCALE = 0.05
	TRIS, MAX_TRIS, FACE_DETAIL = 5000, 12000, 0.3
	LIPZ, THICK = -0.3, 0.13  # the edge of the shell against the middle of the trunk, and its thickness
	GAIT = four_legs(2.75, walk=(40, 0.7, 0.55, 0.07), run=(20, 0.5, 0.6, 0.11), flee=(16, 0.44, 0.68, 0.13))
	FOLDS = [
		([(3.25, 2.75), (3.1, 2.45), (3.1, 2.1), (3.25, 1.75)], 0.04, 0.07, -1),  # in front of the shoulder
		([(1.45, 2.8), (1.5, 2.5), (1.65, 2.1), (1.9, 1.75)], 0.05, 0.08, 1),  # behind the shoulder
		([(2.95, 1.42), (2.6, 1.3), (2.0, 1.42)], 0.035, 0.055, -1),  # elbow
		([(2.8, 0.62), (2.45, 0.56), (2.1, 0.62)], 0.02, 0.035, -1),  # wrist
		([(0.15, 2.8), (0.08, 2.5), (0.05, 2.15), (-0.05, 1.75)], 0.055, 0.085, -1),  # groin, in front of the thigh
		([(-0.1, 1.55), (-0.6, 1.4), (-1.2, 1.5)], 0.035, 0.055, 1),  # knee
		([(-0.6, 0.66), (-1.05, 0.6), (-1.5, 0.7)], 0.024, 0.04, 1),  # ankle
	]
	M = dict(look=11, breath=0.6, tail=3,
		walk=dict(bob=0.012, roll=2.4, yaw=3, sway=0.03, pump=1.6, tail=5),
		run=dict(bob=0.025, roll=2, yaw=3, pitch=-1, neck=-1, pump=2.2, tail=5, lift=-5),
		flee=dict(bob=0.03, roll=2, yaw=3.5, pitch=-1.5, neck=1, pump=2.6, tail=6, lift=-7, jaw=-6),
		graze=dict(hips=-2, chest=-7, neck=-34, head=-6, crouch=0.02, bow=0.08, bites=3, up=0.07),
		startle=dict(jump=0.1, crouch=0.07, pitch=4, neck=7, jaw=0.7),
		struggle=dict(back=0.04, crouch=0.12, pitch=2, thrash=8, step=0.09, tail=0),
		exhausted=dict(crouch=0.06, pitch=-1.5, neck=-20, head=2, jaw=0.4, heave=0.035))
	HORN = dict(horn=rgb(146, 110, 74), root=rgb(98, 70, 46), tip=rgb(200, 172, 136), white=rgb(240, 232, 214), claw=rgb(92, 80, 64), beak=rgb(78, 66, 54), iris=rgb(112, 66, 32))
	COATS = {
		"Brown": dict(HORN, hide=rgb(176, 136, 92), back=rgb(98, 66, 42), belly=rgb(226, 198, 154), dark=rgb(52, 36, 26), band=rgb(92, 60, 38), lid=rgb(176, 136, 92)),
		"Slate": dict(HORN, hide=rgb(142, 142, 140), back=rgb(70, 73, 79), belly=rgb(206, 200, 188), dark=rgb(38, 38, 41), band=rgb(62, 65, 70), lid=rgb(140, 141, 140),
			horn=rgb(108, 108, 107), root=rgb(82, 83, 85), tip=rgb(184, 181, 172), claw=rgb(70, 70, 74), beak=rgb(58, 60, 66)),
		"Moss": dict(HORN, hide=rgb(134, 132, 88), back=rgb(62, 65, 42), belly=rgb(210, 200, 146), dark=rgb(34, 38, 24), band=rgb(54, 55, 37), lid=rgb(130, 130, 90),
			horn=rgb(108, 104, 75), root=rgb(78, 77, 54), tip=rgb(184, 177, 142), claw=rgb(78, 72, 52), beak=rgb(66, 62, 46)),
		"RedRock": dict(HORN, hide=rgb(172, 114, 86), back=rgb(92, 50, 40), belly=rgb(226, 188, 152), dark=rgb(50, 29, 24), band=rgb(84, 46, 37), lid=rgb(170, 112, 84),
			horn=rgb(130, 91, 71), root=rgb(101, 65, 51), tip=rgb(204, 162, 132), claw=rgb(84, 62, 52), beak=rgb(74, 52, 46)),
	}
	# The skull and the lower jaw as lofts from back to front: a, b of the line, half width, height over and depth under it, squareness.
	SKULL = [(-0.12, 0.0, 0.68, 0.44, 0.42, 2.5), (0.2, 0.06, 0.88, 0.58, 0.44, 2.5), (0.62, 0.08, 0.85, 0.62, 0.46, 2.5), (1.05, 0.04, 0.71, 0.57, 0.45, 2.5),
		(1.45, -0.05, 0.54, 0.49, 0.4, 2.5), (1.76, -0.17, 0.43, 0.43, 0.3, 2.4), (1.95, -0.29, 0.34, 0.37, 0.22, 2.3), (2.08, -0.39, 0.26, 0.27, 0.15, 2.1), (2.16, -0.43, 0.2, 0.17, 0.1, 2.0), (2.2, -0.46, 0.11, 0.07, 0.06, 2.0)]
	CHIN = [(0.3, -0.36, 0.5, 0.18, 0.24, 2.3), (0.75, -0.42, 0.52, 0.18, 0.25, 2.3), (1.3, -0.46, 0.43, 0.14, 0.21, 2.3), (1.75, -0.51, 0.35, 0.1, 0.17, 2.2), (1.95, -0.53, 0.28, 0.08, 0.145, 2.1), (2.07, -0.53, 0.2, 0.07, 0.11, 2.0), (2.13, -0.52, 0.1, 0.05, 0.05, 2.0)]
	# Horns (x, a, b): root, tip, radius at the root.
	CORNER = [((0.66, 0.24, 0.3), (1.24, -0.42, 0.8), 0.33), ((0.66, 0.42, -0.3), (1.2, 0.12, -0.82), 0.27)]

	# -- the shell --
	def edge(self, P):
		"""How high a point lies over the lower edge of the shell, in studs: the edge dips a little under each spike of the last row."""
		y, c = P[:, 1], self.trunk
		full = smoothstep(-4.2, -2.2, y) * smoothstep(4.3, 2.6, y)
		return P[:, 2] - np.interp(y, c.C[:, 0], c.C[:, 1]) - self.LIPZ * full + 0.05 * np.cos(TAU * (y - 0.35) / 1.38) * full + 0.1 * (1 - full)

	def shell(self, P):
		"""1 on the shell, 0 on the soft hide under it."""
		return smoothstep(-0.03, 0.03, self.edge(P)) * smoothstep(5.0, 4.75, P[:, 1]) * smoothstep(-6.3, -5.9, P[:, 1])

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.3)[0]
		if len(m):
			Q = P[m]
			slim = 0.55 + 0.45 * smoothstep(-5.0, -2.8, Q[:, 1])
			d[m] -= self.shell(Q) * slim * (self.THICK + 0.09 * smoothstep(0.34, 0.08, self.edge(Q)))  # thickest along its lip
		return d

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

	def star(self, name, rings, top, bone, paint, feet=None, base=None):
		"""A piece of rings from the rim to a point. In the texture it lies unrolled round its point, so that no side is squeezed."""
		N = len(rings[0])
		V = np.concatenate([*rings, [top]])
		F = [tuple(range(N))[::-1]]
		for k in range(len(rings) - 1):
			F += [(k * N + j, k * N + (j + 1) % N, (k + 1) * N + (j + 1) % N, (k + 1) * N + j) for j in range(N)]
		F += [((len(rings) - 1) * N + j, (len(rings) - 1) * N + (j + 1) % N, len(V) - 1) for j in range(N)]
		far, at = [], np.zeros(N)
		for a, b in zip([np.tile(top, (N, 1))] + rings[::-1], rings[::-1]):
			at = at + _len(b - a)
			far.append(at)
		w = np.concatenate([[0], np.cumsum(_len(np.roll(rings[1], -1, 0) - rings[1]))])[:N]
		w = TAU * w / (w[-1] + _len(rings[1][:1] - rings[1][-1:])[0])
		way = np.stack([np.cos(w), np.sin(w)], 1)
		self.piece(name, V, F, bone, paint, 0.75, base)
		self.pieces[-1]["F"].pop(0)  # nobody sees the underside
		self.pieces[-1].update(flat=np.concatenate([way * f[:, None] for f in far[::-1]] + [np.zeros((1, 2))]))
		if feet is not None:
			self.pieces[-1]["each"] = self.skin_w(feet)

	def onto(self, o, n):
		"""Where the line through each point o along n meets the skin."""
		t = np.linspace(0.5, -0.9, 281)
		P = (o[:, None] + t[None, :, None] * n).reshape(-1, 3)
		return P.reshape(len(o), -1, 3)[np.arange(len(o)), np.argmax(self.sdf(P).reshape(len(o), -1) <= 0, 1)]

	def plate(self, name, y, off, long, wide, high, lean, sx):
		"""A keeled spike: a thick plate on the shell that sweeps up to a sharp point leaning back."""
		root, d, t = self.stand(y, off, 0, off, sx)
		n = unit(self.gradient(root[None], 0.12)[0])
		t = unit(t - (t @ n) * n)
		q = np.cross(t, n)
		q = q * (np.sign(q[0] * sx) or 1)
		rng = np.random.default_rng([ord(c) for c in name if c not in SIDES])  # both sides alike
		N = 10 if long > 0.36 else 8
		ph = TAU * np.arange(N) / N
		c, s = np.cos(ph), np.sin(ph)
		worn = 1 + 0.03 * np.cos(2 * ph + rng.uniform(0, TAU)) + 0.025 * np.cos(3 * ph + rng.uniform(0, TAU))
		oval = np.stack([c * long, np.sign(s) * np.abs(s) ** 0.9 * wide], 1) * worn[:, None]
		rim = 0.05 + 0.07 * wide / 0.35
		rows = [(1.0, 1.0, -0.08), (0.99, 0.98, rim), (0.8, 0.74, rim + 0.07 * high), (0.5, 0.36, rim + 0.42 * high), (0.24, 0.13, rim + 0.78 * high)]
		if N == 8:
			rows.pop(3)
		rings, feet = [], []
		for a, b, h in rows:
			uv = oval * (a, b)
			f = self.onto(root + uv[:, :1] * t + uv[:, 1:] * q, n)
			back = lean * high * max(0, (h - rim) / high) ** 1.3
			rings.append(f + n * h - t * back)
			feet.append(f)
		top = root + n * (rim + high) - t * lean * high
		self.star(name, rings, top, "Hips", self.bone_paint(root, t, q, n, long, wide, rim, high, lean), np.concatenate(feet + [root[None]]), root)

	def tile(self, name, corners, thick, brow, sx):
		"""A thick tile of horn on the skull, with a bevelled edge and a gap of skin round it."""
		c = np.array(corners, float) * (sx, 1)
		m = c.mean(0)
		cuts = (0.1, 0.5, 0.9) if len(c) < 6 else (0.13, 0.87)
		rim = np.array([a + (b - a) * f for a, b in zip(c, np.roll(c, -1, 0)) for f in cuts])
		line = np.array([(s[0], s[1]) for s in self.SKULL])
		out = np.abs(rim[:, 0]) / np.abs(c[:, 0]).max()
		more = brow * smoothstep(0.6, 1.0, out)
		rings, feet = [], []
		for k, h in ((1.0, -0.07), (0.985, 0.55 * thick), (0.89, thick), (0.5, 1.06 * thick), (0.0, 1.08 * thick)):
			uv = m + (rim - m) * k if k else m[None]
			th, a = np.radians(uv[:, 0]), uv[:, 1]
			o = np.array([self.hp(0, BIG * v, BIG * np.interp(v, line[:, 0], line[:, 1])) for v in a])
			d = np.sin(th)[:, None] * np.array([1.0, 0, 0]) + np.cos(th)[:, None] * self.UP
			t = np.linspace(0.2, 1.5, 400)
			P = (o[:, None] + t[None, :, None] * d[:, None]).reshape(-1, 3)
			f = P.reshape(len(o), -1, 3)[np.arange(len(o)), np.argmax(self.sdf(P).reshape(len(o), -1) > 0, 1)]
			e = more * (1 if k > 0.8 else k) if k and h > 0 else 0
			rings.append(f + self.gradient(f, 0.08) * np.reshape(h + e, (-1, 1)))
			feet.append(f)
		mid, rad = feet[-1][0], _len(feet[0] - feet[-1][0]).max()
		seed = 5 * abs(m[1]) + 0.1 * abs(m[0])

		def paint(P, N, C):
			q = P - mid
			soft = noise3(np.stack([np.abs(q[:, 0]) * 3 + 20 + seed, q[:, 1] * 3 + 20, q[:, 2] * 3 + 20], 1)) - 0.5
			at = lambda k, m: noise3(np.stack([np.abs(q[:, 0]) * m + 20 + seed, q[:, 1] * k + 20, q[:, 2] * k + 20], 1)) - 0.5
			grain = 0.16 * at(7, 11) + 0.5 * at(4, 30) + 0.5 * at(26, 40)
			c = mix(np.tile(mix(C["horn"], C["back"], 0.3), (len(P), 1)), C["tip"], 0.38 * smoothstep(1.0, 0.1, _len(q) / rad + 0.5 * soft))
			c = mix(c, C["dark"], 0.75 * smoothstep(0.75 * thick, 0.0, self.sdf(P)))
			return c * (1 + 0.3 * soft + 0.5 * grain)[:, None]
		self.star(name, rings[:-1], rings[-1][0], "Head", paint, np.concatenate(feet), mid)
		self.pieces[-1]["uv"] = 1.4

	def horn(self, name, p, q, r, sx):
		"""A pyramid with rounded edges and a swollen root, bent a little upwards."""
		a, b = (self.hp(*(BIG * np.array(v) * (sx, 1, 1))) for v in (p, q))
		L, N, r = _len((b - a)[None])[0], 12, BIG * r
		d = (b - a) / L
		e = unit(np.cross(d, (0, 0, 1.0))) * sx
		g = np.cross(d, e)
		ph = TAU * (np.arange(N) + 0.5) / N
		four = 1 - 0.15 * np.cos(4 * ph)  # four edges
		way = (np.cos(ph) * four)[:, None] * e + (0.9 * np.sin(ph) * four)[:, None] * g
		bend = lambda t: np.array([0, 0, 1.0]) * 0.16 * L * (t * t - t) * (1 if b[2] > a[2] else -0.6)
		rings = [a + d * L * t + bend(t) + way * r * k for t, k in ((0.0, 1.1), (0.17, 1.02), (0.36, 0.82), (0.58, 0.55), (0.82, 0.24))]

		for _ in range(4):  # the root hugs the skull
			rings[0] = rings[0] - self.gradient(rings[0], 0.05) * (self.sdf(rings[0]) + 0.07)[:, None]

		def paint(P, N, C):
			t = np.clip((P - a) @ d / L, 0, 1)
			v, w = (P - a) @ e, (P - a) @ g
			c = 0.3 / (np.hypot(v, w) + 1e-6)
			at = lambda n, m: noise3(np.stack([t * L * n + 40, c * v * m + 40, c * w * m + 40], 1)) - 0.5
			f = 0.3 * at(0.9, 17) + 0.4 * at(1.3, 38) + 0.35 * at(2.2, 2.2)
			col = self.fade(t, 0.28, C) * (1 + (0.6 - 0.3 * t) * f)[:, None]
			return mix(col, C["dark"], 0.65 * smoothstep(0.07, -0.01, self.sdf(P)))
		self.star(name, rings, b, "Head", paint, None, a)

	def fade(self, t, start, C):
		"""Horn from its own colour at the root slowly to off-white at the point."""
		c = mix(np.tile(C["root"], (len(t), 1)), C["horn"], smoothstep(0, start, t))
		return mix(c, C["white"], np.clip((t - 0.7 * start) / (0.96 - 0.7 * start), 0, 1) ** 1.1)

	def grain(self, u, v, w, k=1.0):
		"""Old horn, about -1..1: worn patches with faint fibres along u."""
		at = lambda a, b: noise3(np.stack([u * a + 40, v * b + 40, w * b + 40], 1)) - 0.5
		return 0.3 * at(1.8 * k, 7 * k) + 0.35 * at(5 * k, 19 * k) + 0.7 * at(1.7 * k, 1.7 * k) + 0.6 * at(4.3 * k, 4.3 * k)

	def bone_paint(self, root, t, q, n, long, wide, rim, high, lean):
		"""Weathered horn with fibres that run up to the point; a dark foot, an off-white tip."""
		seed = 7 * abs(root[1]) + 3 * abs(root[2])

		def paint(P, N, C):
			d = P - root
			h = np.clip(((d @ n) - rim) / high, 0, 1)
			u, v = d @ t + lean * high * h ** 1.3, np.abs(d @ q)
			c = 0.3 / (np.hypot(u / long, v / wide) + 0.25)
			at = lambda k, m: noise3(np.stack([h * high * k + 40 + seed, c * u / long * m + 40, c * v / wide * m + 40], 1)) - 0.5
			soft, grain = at(2.0, 2.0), 0.35 * at(1.6, 13) + 0.4 * at(2.2, 30)
			g = self.sdf(P)
			col = self.fade(np.clip(h + 0.12 * soft, 0, 1), 0.2, C)
			col = mix(col, C["dark"], 0.7 * smoothstep(0.06, -0.01, g))
			return col * ((1 + 0.25 * soft + (0.55 - 0.3 * h) * grain) * (0.92 + 0.1 * smoothstep(-0.4, 0.9, N[:, 2])))[:, None]
		return paint

	def extras(self):
		for s, sx in SIDES.items():
			for i, row in enumerate(ARMOUR):
				self.plate(f"plate{s}{i}", *row, sx)
			for i, (p, q, r) in enumerate(self.CORNER):
				self.horn(f"horn{s}{i}", p, q, r, sx)
			for i, (c, h, brow, pair) in enumerate(TILES):
				if pair or sx > 0:
					self.tile(f"tile{s if pair else ''}{i}", c, h, brow, sx)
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

	def unwrap(self, ob):
		"""Every plate lies in the texture as one piece, seen from above: cut up, its narrow keel would show the cuts."""
		super().unwrap(ob)
		me = ob.data
		uv = me.uv_layers.active.data
		area = lambda q: 0.5 * abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(q, q[1:] + q[:1])))
		skin = [f for f in me.polygons if all(self.kind[i] == 0 for i in f.vertices)]
		k = math.sqrt(np.median([area([uv[i].uv for i in f.loop_indices]) / max(f.area, 1e-9) for f in skin]))
		first = {PIECE + i: int(np.argmax(self.kind == PIECE + i)) for i, p in enumerate(self.pieces) if "flat" in p}
		for f in me.polygons:
			n = int(self.kind[f.vertices[0]])
			if n in first:
				for i, v in zip(f.loop_indices, f.vertices):
					uv[i].uv = Vector(self.pieces[n - PIECE]["flat"][v - first[n]]) * k * self.pieces[n - PIECE]["uv"] / 0.75 + Vector((3 * (n - PIECE + 1), 0))
			elif max(self.kind[i] for i in f.vertices) == MOUTH:  # the lining lay over the jaw
				for i in f.loop_indices:
					uv[i].uv += Vector((0, 5 if f.normal.z < 0 else 8))
			elif n == 0 and f.normal.z < -0.3:  # and so did the underside of the upper lip
				a, b = self.head_ab(np.array([me.vertices[i].co[:] for i in f.vertices]))
				if a.min() > self.LIP[0][0] and (b - self.lip(a)).min() > -1e-3 and self.in_face(np.array([f.center[:]]))[0]:
					for i in f.loop_indices:
						uv[i].uv += Vector((0, 11))
		bpy.context.view_layer.objects.active = ob
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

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
		self.head_cone("brow", (0.9, 0.3, 0.27), (0.74, 1.3, 0.24), 0.2, 0.14, k=0.06, squash=(1.12, 0.8), pair=True)  # the shelf over the eye
		self.head("bulge", (0.5, 1.56, 0.11), (0.2, 0.36, 0.17), k=0.16, pair=True)  # over the nostril
		self.head("cheek", (0.74, 0.88, -0.34), (0.18, 0.4, 0.18), k=0.12, pair=True)

	def detail(self, P):
		w = Dino.detail(self, P) * (1 - 0.3 * smoothstep(1.6, 1.2, P[:, 2]) - 0.25 * smoothstep(0.7, 0.4, P[:, 2]))
		w = np.minimum(w, np.where(self.head_ab(P)[0] > 1.75 * BIG, 0.13, 1.0))
		w = np.minimum(w, mix1(1.0, 0.015, smoothstep(1.75 * BIG, 2.0 * BIG, self.head_ab(P)[0])))  # the round of the beak
		lip = smoothstep(0.24, 0.12, np.abs(self.edge(P) - 0.02)) * smoothstep(5.0, 4.6, P[:, 1]) * smoothstep(-6.3, -5.9, P[:, 1]) * (np.abs(P[:, 0]) > 0.3)
		return w * (1 - 0.4 * smoothstep(-6.2, -6.8, P[:, 1])) * (1 - 0.8 * lip)

	def body_mesh(self):
		"""Thinning out can lose a face; one lost on the lip line broke the cut of the mouth there. Close every hole."""
		ob = super().body_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		bm.verts.ensure_lookup_table()
		rim = [e for e in bm.edges if e.is_boundary and all(self.kind[v.index] == 0 for v in e.verts)]
		new = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"] if rim else []
		bmesh.ops.triangulate(bm, faces=new)
		print(f"body: {len(rim)} open edges, {len(new)} holes closed")
		bm.to_mesh(ob.data)
		bm.free()
		return ob

	def nostril(self, P):
		return Dino.nostril(self, P)  # kentrosaurus.py's is for a narrow beak

	# -- paint --
	def club(self, P):
		return smoothstep(-6.45, -6.85, P[:, 1])

	def beak(self, P):
		"""Horn round the front of the mouth, upper and lower edge in one curve that meets at the lips."""
		def f():
			a, b = self.head_ab(P)
			rag = 0.05 * (fbm(P, 3, 2, 9) - 0.5)
			return smoothstep(1.04, 0.96, np.hypot((2.3 * BIG - a) / (0.6 * BIG), (b - self.lip(a)) / (0.36 * BIG)) + rag)
		return self.once("beak", P, f)

	def smooth_skin(self, P, region):
		a, _ = self.head_ab(P)
		face = np.isin(region, ["head", "jaw"])
		return (1 - self.beak(P) * face) * (1 - self.club(P))

	def scales(self, P, region):
		return super().scales(P, region) * (1 + 0.9 * self.shell(P))

	def lie(self, P, region):
		"""Hardly a wrinkle on the shell, many fine ones on the soft hide under it."""
		U, A, share = super().lie(P, region)
		return U, A, share * np.where(np.isin(region, ["head", "jaw"]), 1.0, mix1(1.15, 0.3, self.shell(P)))

	def pattern(self, P, N, region, C):
		a, b = self.head_ab(P)
		head, limb = np.isin(region, ["head", "jaw"]), self.limbs(P)
		wob = self.once("bandwob", P, lambda: fbm(P, 0.8, 3, 5) - 0.5)
		fine = self.once("bandfine", P, lambda: fbm(P, 2.4, 3, 8) - 0.5)
		# Soft hide: pale on the belly and the inside of the legs.
		e, on = self.edge(P), self.shell(P)
		inner = smoothstep(0.35, -0.7, N[:, 0] * np.sign(P[:, 0]))
		low = np.where(head, smoothstep(0.1, -0.35, b), np.maximum((1 - limb) * smoothstep(0.15, -0.75, e + 0.5 * wob + 0.3 * fine), 0.8 * limb * inner))
		col = mix(np.tile(C["hide"], (len(P), 1)), C["belly"], low)
		col = mix(col, C["band"], 0.3 * limb * (1 - 0.6 * inner) * smoothstep(1.0, 0.2, P[:, 2] + 0.6 * wob))
		col = col * (1 + 0.16 * wob + 0.12 * fine)[:, None]
		col = mix(col, C["dark"], 0.62 * smoothstep(-0.2, -0.02, e) * smoothstep(5.0, 4.6, P[:, 1]) * smoothstep(-6.3, -5.9, P[:, 1]) * (1 - on))  # the shadow of the lip
		# The shell: much darker, its lip worn a little paler.
		tough = mix(np.tile(C["back"], (len(P), 1)), C["band"], 0.7 * smoothstep(0.5, 1.6, e + 1.2 * wob)) * (1 + 0.2 * wob + 0.2 * fine)[:, None]
		tough = mix(tough, C["horn"], 0.4 * smoothstep(0.24, 0.1, e + 0.12 * fine))
		col = mix(col, tough, on)
		# The skull: dark skin in the gaps between the tiles.
		top = smoothstep(0.1, 0.45, N @ self.UP) * smoothstep(0.12, 0.28, b / BIG + 0.22 * a) * smoothstep(2.3 * BIG, 2.0 * BIG, a) * head
		col = mix(col, mix(C["back"], C["dark"], 0.55), 0.85 * top)
		streak = self.once("grain", P, lambda: self.grain(a, P[:, 0], b, 1.5))[:, None]
		beak = self.beak(P) * head
		col = mix(col, C["beak"] * (0.95 + 0.3 * streak + 0.12 * smoothstep(0, 0.9, N[:, 2])[:, None]), beak)
		grain = self.once("knob", P, lambda: self.grain(P[:, 1], P[:, 0], P[:, 2], 1.3))
		knob = mix(np.tile(C["horn"], (len(P), 1)), C["tip"], 0.5 * smoothstep(0.55, 0.95, np.abs(P[:, 0]) + 0.5 * fine)) * (1 + 0.3 * wob + 0.25 * fine + 0.4 * grain)[:, None]
		return mix(col, mix(knob, C["root"], smoothstep(0.1, -0.7, N[:, 2])), self.club(P))

	def paint_all(self, raster, variant):
		"""The lids wear the skin over and under the eye, scales and all, instead of one flat colour."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S = raster
		dark = self.COATS[variant]["dark"]
		for e in self.eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			up = K[lid] == Z.LID_UP
			edge = np.where(up, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)

			def near():
				skin = np.nonzero((M & (K == Z.BODY)).ravel())[0]
				skin = skin[_len(P.reshape(-1, 3)[skin] - e["c"]) < 4.5 * e["r"]]
				tree = KDTree(len(skin))
				for i, p in zip(skin.tolist(), P.reshape(-1, 3)[skin].tolist()):
					tree.insert(p, i)
				tree.balance()
				to = e["c"] + 1.1 * (q @ e["s"])[:, None] * e["s"] + (np.where(up, 1, -1) * e["r"] * (1.6 + np.clip(edge, 0, 90) / 60))[:, None] * e["u"]
				return np.array([tree.find(p)[1] for p in to.tolist()], int)
			c = img.reshape(-1, 3)[self.once(f"lid{e['sx']}", P[lid], near)] * (1 - 0.1 * smoothstep(15, 60, edge))[:, None]
			img[lid] = mix(c, dark * 0.45, 0.9 * smoothstep(8, 4, edge))
		return gem_eyes.paint(self, img, raster, iris=self.COATS[variant]["iris"], pupil=26, ring=50, rim=0.8)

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

	def leg_target(self, clip, t, f, key, leg, P):
		if clip != "Struggle":
			return super().leg_target(clip, t, f, key, leg, P)
		# Stamping: the wide foot comes up nearly level, or its toes would dig in.
		u = (t + 0.5 * (leg["ground"].x > 0) + 0.25 * leg["front"]) % 1.0
		up = math.sin(math.pi * min(1.0, u / 0.36)) ** 1.3
		F, th = self.stance(P, leg)
		return F + Vector((0, 0, self.M["struggle"]["step"] * self.HIP * up)), th - math.radians(8) * up

	def self_check(self, clips=None, every=1):
		return Dino.self_check(self, clips, every)


if __name__ == "__main__":
	main(Ankylosaurus)
