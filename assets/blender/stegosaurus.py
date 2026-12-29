"""Farmerville stegosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/stegosaurus.py --draft --mouth     # options in zone6_common.py and dino_common.py

The big cousin of the kentrosaurus, and built on it: a small head on a gently raised neck, with a brow over
the eye, a round cheek, a long even snout and a blunt horny beak, a back that arches up to the
hips, straight pillars of hind legs, forelegs half as long, and a level tail. Seventeen tall kite-shaped plates stand along
the back in two rows that alternate, the biggest over the hips; the end of the tail carries four long spikes.
Every plate and spike is a stiff mesh of its own that stands in a low collar of skin, and moves with the skin round its root.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from dino_common import (MOUTH, PIECE, SIDES, Dino, Trunk, _len, bands, cone, ell, fbm, four_legs, main, mix, monotone, noise3,  # noqa: E402
	rgb, rot_x, smoothstep, spline, unit)
from kentrosaurus import Kentrosaurus  # noqa: E402
from velociraptor import closed_skin, fit_lining  # noqa: E402

# The plates from neck to tail, left and right in turn: y of the root, degrees out from the ridge of the back, height, half
# its width, degrees it leans back and outwards.
PLATES = [
	(5.52, 30, 0.42, 0.17, 12, 13),
	(5.0, 28, 0.54, 0.22, 12, 13),
	(4.42, 26, 0.72, 0.30, 12, 13),
	(3.76, 24, 0.98, 0.42, 13, 13),
	(3.02, 22, 1.30, 0.55, 14, 13),
	(2.2, 19, 1.64, 0.70, 15, 13),
	(1.28, 17, 2.0, 0.86, 15, 13),
	(0.26, 15, 2.34, 1.0, 14, 13),
	(-0.86, 14, 2.62, 1.11, 12, 13),
	(-2.05, 14, 2.78, 1.18, 10, 13),
	(-3.22, 16, 2.55, 1.07, 10, 13),
	(-4.26, 20, 2.1, 0.90, 12, 14),
	(-5.16, 24, 1.68, 0.72, 14, 15),
	(-5.92, 27, 1.32, 0.56, 16, 16),
	(-6.58, 30, 1.02, 0.43, 18, 17),
	(-7.14, 33, 0.78, 0.34, 20, 18),
	(-7.62, 36, 0.57, 0.25, 22, 19),
]
# The spikes of one side: y of the root, degrees out from the ridge, direction (x outwards), length, radius.
SPIKES = [
	(-8.25, 66, (0.80, -0.52, 0.36), 1.85, 0.15),
	(-8.9, 74, (0.66, -0.74, 0.20), 1.75, 0.13),
]
# Half the width of a plate over its height: a narrow foot, broad shoulders, a pointed top.
KITE = [(0, 0.66), (0.24, 0.87), (0.46, 1.0), (0.62, 0.9), (0.78, 0.63), (0.91, 0.3), (1.0, 0.0)]
# The head from the neck to the beak: (a, top, bottom, half its width, squareness). Deepest behind the eye, then a long snout
# that hardly gets lower, and a blunt end.
SKULL = [
	(-0.32, 0.19, -0.22, 0.2, 2.1),
	(-0.1, 0.285, -0.35, 0.27, 2.3),
	(0.12, 0.33, -0.415, 0.3, 2.5),
	(0.4, 0.33, -0.415, 0.29, 2.6),
	(0.7, 0.27, -0.395, 0.232, 2.6),
	(1.0, 0.21, -0.37, 0.198, 2.5),
	(1.25, 0.165, -0.345, 0.178, 2.4),
	(1.4, 0.115, -0.325, 0.158, 2.3),
	(1.5, 0.045, -0.305, 0.138, 2.3),
	(1.57, -0.04, -0.285, 0.112, 2.2),
	(1.61, -0.125, -0.255, 0.07, 2.0),
]
# The middle of the eye: (a, b).
EYE_AT = (0.44, 0.115)


class Stegosaurus(Kentrosaurus):
	SPECIES = "Stegosaurus"
	VARIANTS = ["Olive", "Rust", "Sandy", "Slate"]
	SPINE = [(-9.5, 4.42, 0.12, 0.12, 0.12), (-8.4, 4.38, 0.26, 0.26, 0.28), (-6.8, 4.42, 0.4, 0.46, 0.5), (-5.0, 4.64, 0.64, 0.74, 0.86),
		(-3.5, 5.0, 0.95, 1.08, 1.34), (-2.0, 5.27, 1.3, 1.45, 2.08), (-0.4, 5.12, 1.54, 1.45, 2.7), (1.2, 4.6, 1.44, 1.27, 2.38),
		(2.6, 4.02, 1.05, 0.98, 1.42), (3.7, 3.76, 0.7, 0.7, 0.82), (4.7, 3.9, 0.53, 0.54, 0.62), (5.6, 4.14, 0.36, 0.36, 0.41), (6.3, 4.28, 0.23, 0.24, 0.26)]
	TAIL_CUTS, FORE_CUTS = (4.3, 3.4, 2.5, 1.6, 0.8), (5.7, 6.9, 8.4, 10.0, 11.7)
	TOES_B = [(-34, 0.46), (0, 0.52), (34, 0.46)]
	TOES_F = [(-72, 0.32), (-36, 0.36), (0, 0.38), (36, 0.36), (72, 0.32)]
	RIBS = (5.7, 7.7)
	HIND = dict(x=0.98, top=(-1.9, 5.2), knee=(-1.6, 3.1), ankle=(-2.12, 1.2), ball=(-1.95, 0.36), ground=-1.75, toe=0.25, soft=(0.36, 0.26, 0.17, 0.14))
	FRONT = dict(x=1.02, blade=(1.6, 4.3), top=(2.4, 2.95), joint=(1.95, 1.75), foot=(2.18, 0.5), ground=2.33, toe=0.16, soft=(0.36, 0.25, 0.16, 0.12))
	HEAD_AT, TILT, HEAD_LONG = (6.22, 4.32), 4, 1.55
	LIP = [(0.5, -0.13), (0.7, -0.15), (0.95, -0.152), (1.2, -0.158), (1.36, -0.18), (1.48, -0.222), (1.56, -0.268), (1.72, -0.31)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.2, -0.1), 0.17, (0.055, 0.055), 16
	NOSTRILS = (0.15, 1.31, 0.035, 0.072, 0.05, -20)
	VOXEL = 0.04
	LO, HI = (-1.95, -9.9, -0.1), (1.95, 8.0, 7.2)
	SIZE = ((2.9, 3.7), (17.2, 18.8), (8.8, 9.7))
	TOE, HEEL, SOLE = 0.62, -0.52, 0.8
	LID = dict(open=37, low=-44, close=31, low_close=32, angry=7)
	EYE = dict(r=0.102, sink=0.36, origin=(0.02, 6.66, 4.42), aim=(1, 0.05, 0.06), gaze=(0.92, 0.38, 0.02))
	HEAD_LOOK = (0, 0.2, -0.12, 2.0)
	NECK = dict(at=(0, 5.0, 3.98), axis=(0, 1, 0.26), reach=1.9)
	SCALE = 0.052
	TRIS = 4380
	GAIT = four_legs(5.2, walk=(46, 0.7, 0.44, 0.05), run=(24, 0.5, 0.5, 0.08), flee=(19, 0.45, 0.56, 0.1))
	FOLDS = [
		([(6.12, 4.72), (5.98, 4.4), (5.98, 4.1), (6.14, 3.78)], 0.05, 0.065, -1),  # behind the jaw
		([(5.1, 4.3), (4.92, 3.95), (4.86, 3.6), (4.95, 3.2)], 0.018, 0.1, -1),  # neck
		([(4.2, 4.4), (4.0, 3.9), (3.92, 3.4), (4.0, 2.9)], 0.03, 0.13, -1),  # in front of the shoulder
		([(1.0, 5.1), (1.05, 4.4), (1.2, 3.7), (1.45, 3.0)], 0.07, 0.11, 1),  # behind the shoulder
		([(2.7, 2.2), (2.25, 2.08), (1.6, 2.25)], 0.05, 0.08, -1),  # elbow
		([(2.6, 0.92), (2.15, 0.84), (1.7, 0.92)], 0.03, 0.05, -1),  # wrist
		([(-0.45, 5.4), (-0.6, 4.7), (-0.7, 3.9), (-0.9, 3.2)], 0.08, 0.12, -1),  # groin, in front of the thigh
		([(-1.0, 2.95), (-1.6, 2.7), (-2.4, 2.78)], 0.05, 0.08, 1),  # knee
		([(-1.6, 1.05), (-2.05, 0.96), (-2.6, 1.08)], 0.035, 0.055, 1),  # ankle
		([(-3.35, 5.3), (-3.45, 4.6), (-3.25, 3.9)], 0.05, 0.1, 1),  # root of the tail
	]
	M = dict(look=12, breath=0.5, tail=3.5,
		walk=dict(bob=0.01, roll=1.8, yaw=2.4, sway=0.022, pump=1.6, tail=3.5),
		run=dict(bob=0.02, roll=1.8, yaw=2.6, pitch=-1, neck=-2, pump=2.2, tail=3.5, lift=-3),
		flee=dict(bob=0.025, roll=1.8, yaw=3, pitch=-1.5, neck=1, pump=2.6, tail=4, lift=-5, jaw=-6),
		graze=dict(hips=-3, chest=-9, neck=-42, head=-4, crouch=0.02, bow=0.07, bites=3, up=0.05),
		startle=dict(jump=0.06, crouch=0.05, pitch=4, neck=7, jaw=0.7),
		struggle=dict(back=0.03, crouch=0.04, pitch=2.5, thrash=9, step=0.05, tail=14),
		exhausted=dict(crouch=0.045, pitch=-2, neck=-24, head=2, jaw=0.4, heave=0.03))
	# foot, plate, edge: the plates, from the skin to their rim.
	HORN = dict(horn=rgb(172, 150, 114), root=rgb(112, 98, 76), tip=rgb(66, 56, 46), claw=rgb(92, 82, 68), beak=rgb(66, 60, 50), iris=rgb(196, 128, 48))
	COATS = {
		"Olive": dict(HORN, hide=rgb(130, 120, 78), back=rgb(94, 90, 56), belly=rgb(192, 176, 134), dark=rgb(42, 40, 30), band=rgb(56, 54, 36), lid=rgb(118, 113, 73),
			foot=rgb(66, 54, 36), plate=rgb(168, 84, 36), edge=rgb(206, 124, 58)),
		"Rust": dict(HORN, hide=rgb(156, 86, 56), back=rgb(118, 58, 40), belly=rgb(210, 168, 126), dark=rgb(56, 28, 20), band=rgb(78, 38, 30), lid=rgb(142, 80, 54),
			foot=rgb(48, 36, 32), plate=rgb(70, 52, 46), edge=rgb(214, 190, 146), beak=rgb(60, 46, 42)),
		"Sandy": dict(HORN, hide=rgb(184, 154, 106), back=rgb(150, 118, 76), belly=rgb(224, 204, 164), dark=rgb(74, 52, 34), band=rgb(118, 82, 52), lid=rgb(168, 136, 92),
			foot=rgb(84, 50, 36), plate=rgb(132, 62, 44), edge=rgb(176, 98, 66), beak=rgb(84, 68, 52)),
		"Slate": dict(HORN, hide=rgb(118, 120, 120), back=rgb(82, 86, 90), belly=rgb(182, 178, 166), dark=rgb(36, 38, 42), band=rgb(56, 60, 66), lid=rgb(106, 108, 109),
			foot=rgb(48, 54, 62), plate=rgb(92, 110, 126), edge=rgb(192, 142, 98), beak=rgb(52, 54, 58), claw=rgb(74, 74, 76)),
	}

	# -- armour --
	def armour(self):
		"""(name, plate?, root, direction, way along the back, length, radius) of all of it."""
		if "armour" not in self.memo:
			out = []
			for i, (y, off, long, r, lean, o) in enumerate(PLATES):
				root, d, t = self.stand(y, off, lean, o, 1 if i % 2 else -1)
				out.append((f"plate{i}", True, root, d, t, long, r))
			for s, sx in SIDES.items():
				for i, (y, off, d, long, r) in enumerate(SPIKES):
					root, _, t = self.stand(y, off, 0, 0, sx)
					out.append((f"spike{s}{i}", False, root, unit(np.array(d) * (sx, 1, 1)), t, long, r))
			self.memo["armour"] = out
		return self.memo["armour"]

	def skin_at(self, P, d, far):
		"""How far along d from each point the skin lies."""
		q = np.linspace(-far, far, 161)
		out = np.zeros(len(P))
		for i, p in enumerate(P):
			v = self.sdf(p + q[:, None] * d)
			k = np.nonzero((v[:-1] <= 0) & (v[1:] > 0))[0]
			out[i] = q[k[np.argmin(np.abs(k - 80))]] if len(k) else (-far if v[80] > 0 else far)
		return out

	def plate(self, name, root, d, t, long, r):
		"""A thin kite: rings from under the skin to its point, each a flat lens with a rounded edge."""
		wide = unit(t - (t @ d) * d)
		thick = np.cross(d, wide)
		big = r > 0.45
		U = (0.0, 0.0, 0.16, 0.32, 0.47, 0.62, 0.76, 0.88, 0.96) if big else (0.0, 0.0, 0.22, 0.44, 0.62, 0.8, 0.93)
		lens = [(1, 0), (0.62, 0.9), (-0.62, 0.9)]
		lens = np.array(lens + [(-a, -b) for a, b in lens])
		n, deep = len(lens), 0.045 + 0.05 * r
		half = lambda u: r * monotone(*np.array(KITE).T, np.asarray(u, float))
		back = lambda u: -0.34 * r * np.asarray(u) ** 2  # the point lies a little behind the middle
		foot = root + np.outer(lens[:, 0] * half(0), wide) + np.outer(lens[:, 1] * deep, thick)
		skin = self.skin_at(foot, d, 0.9 * r + 0.1)
		V, F = [], []
		for i, u in enumerate(U):
			up = u * long + skin * (1 - u) ** 2 + (-0.17 if i == 0 else 0.02 if i == 1 else 0)
			V.append(root + np.outer(lens[:, 0] * half(u) + back(u), wide) + np.outer(lens[:, 1] * deep * (1 - 0.72 * u ** 1.3), thick) + np.outer(up, d))
		V = np.concatenate([*V, [root + long * d + back(1) * wide]])
		m = len(U)
		for i in range(m - 1):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [((m - 1) * n + j, (m - 1) * n + (j + 1) % n, len(V) - 1) for j in range(n)]
		F.append(tuple(range(n - 1, -1, -1)))

		def paint(P, N, C):
			q = P - root
			u = np.clip(q @ d / long, 0, 1)
			x = (q @ wide - back(u)) / r
			rim = np.minimum(half(u) / r - np.abs(x), 0.75 * (1 - u))  # how far in from the edge
			slow = noise3(np.stack([x * 1.3 + 20 + long * 7, u * 0.8 + 20, np.full(len(P), 3.0)], 1)) - 0.5
			cloud = fbm(np.stack([x * 1.5 + 30, u * 2 + long * 11, np.zeros(len(P))], 1), 1.0, 3, 4) - 0.5
			c = mix(np.tile(C["foot"], (len(P), 1)), C["plate"], smoothstep(0.05, 0.5, u + 0.35 * slow + 0.1 * cloud))
			c = mix(c, C["edge"], 0.85 * smoothstep(0.3, 0.02, rim + 0.16 * cloud) * smoothstep(0.08, 0.42, u))
			# Shallow furrows, where the blood vessels ran, fan out from the root; the horn between them has a fine grain.
			way = np.stack([x / np.maximum(half(u) / r, 0.25) * (3 + 4 * r) + 0.9 * cloud + 40, u * 1.8 + long * 5 + 9, np.zeros(len(P))], 1)
			furrow = smoothstep(0.13, 0.0, np.abs(noise3(way) - 0.5)) * smoothstep(0.02, 0.16, u) * smoothstep(0.02, 0.22, rim)
			grain = fbm(q / 0.16, 1.0, 3, 6) - 0.5
			c = mix(c, C["foot"], 0.34 * furrow)
			c = mix(c, C["back"], 0.75 * smoothstep(0.14, 0.0, self.sdf(P) + 0.05 * cloud))  # skin creeps up the root
			return c * ((1 + 0.34 * slow + 0.3 * cloud + 0.3 * grain) * (0.95 + 0.1 * smoothstep(-0.4, 0.8, N[:, 2])))[:, None]
		self.piece(name, V, F, self.root_w(root), paint, 0.6, root)

	def extras(self):
		for name, flat, root, d, t, long, r in self.armour():
			if flat:
				self.plate(name, root, d, t, long, r)
				continue
			bow = unit(np.cross(np.cross(d, (0, -0.6, 0.8)), d)) * 0.1 * long  # the point bends up and back
			pts = np.array([root + d * long * u + bow * u ** 2 for u in (-0.045, 0.035, 0.3, 0.6, 0.84, 1.0)])
			self.spike(name, pts, r * np.array([0.95, 1.0, 0.84, 0.58, 0.3]), self.root_w(root), self.horn_paint(root, d, long, r), 8)
		self.tongue(0.75, 1.25, 0.06, n=6)
		for fb, L, toes, r in (("B", self.HIND, self.TOES_B, 0.22), ("F", self.FRONT, self.TOES_F, 0.145)):
			for s, sx in SIDES.items():
				for i, (deg, long) in enumerate(toes):
					q = math.radians(sx * deg)
					d = np.array([math.sin(q), math.cos(q), 0.0])
					k = 0.75 if abs(deg) > 40 else 1.0
					self.hoof(f"hoof{fb}{s}{i}", np.array([sx * L["x"], L["ball" if fb == "B" else "foot"][0], 0]) + d * (long + 0.25 * r), d, r * k, f"Leg{fb}{s}_Hoof")

	# -- anatomy --
	def shape(self):
		self.hind_leg((1.15, 0.66), 0.5, (0.54, 0.38), (0.4, 0.4), flat=0.6, k=0.5, lean=0.25)
		self.front_leg((0.66, 0.68), (0.6, 0.42), (0.43, 0.31), flat=0.7, k=0.42)
		for s, sx in SIDES.items():
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * self.FRONT["x"]
			self.add("elbow" + s, ell((x + sx * 0.12, 1.82, 2.0), (0.32, 0.36, 0.5), rot_x(20)), 0.28, w, "leg")
			self.add("breast" + s, ell((sx * 0.5, 2.6, 3.2), (0.6, 0.75, 0.85)), 0.6, self.axis_w, "torso")
		self.add("tailtip", ell((0, -9.5, 4.42), (0.13, 0.26, 0.13)), 0.05, self.axis_w, "torso")
		self.toes("B", self.TOES_B, (0.27, 0.22), k=0.06, pad=(0.44, 0.48, 0.34))
		self.toes("F", self.TOES_F, (0.175, 0.145), k=0.045, pad=(0.35, 0.36, 0.26))
		at = [(self.hp(0, a, (top + low) / 2), w, (top - low) / 2, sq) for a, top, low, w, sq in SKULL]
		self.add("skull", Trunk([(c[1], c[2], w, r, r, sq) for c, w, r, sq in at]), 0.12, self.head_w, "head")
		self.head_cone("hook", (0, 1.44, -0.07), (0, 1.565, -0.225), 0.1, 0.06, k=0.05, squash=(1.35, 1))  # the beak bends down over the lower jaw
		self.head_cone("chin", (0, 1.15, -0.27), (0, 1.495, -0.305), 0.1, 0.07, k=0.05, region="jaw", squash=(1.4, 1))  # and that ends in a small beak of its own
		self.head_cone("brow", (0.26, 0.26, 0.238), (0.216, 0.62, 0.208), 0.076, 0.054, k=0.05, pair=True)
		self.head_cone("ridge", (0.216, 0.62, 0.208), (0.12, 1.15, 0.1), 0.054, 0.05, k=0.07, pair=True)  # from the brow down to the nostril
		self.head_cone("cheek", (0.2, 0.42, -0.05), (0.15, 1.1, -0.06), 0.085, 0.055, k=0.08, pair=True)  # under the eye, above the mouth
		self.head("jowl", (0.23, 0.2, -0.16), (0.13, 0.25, 0.22), k=0.05, pair=True)
		for name, flat, root, d, t, long, r in self.armour():  # low collars of skin
			if flat:
				up = unit(d - (d @ t) * t)  # it lies flat along the back, though the plate leans
				R = np.stack([np.cross(up, t), t, up], 1)
				self.add("collar", ell(root, (0.1 + 0.13 * r, 0.6 * r, 0.07), R), 0.12 + 0.12 * r, self.collar_w(root), "torso")
			else:
				self.add("collar", cone(root - 0.12 * d, root + 0.06 * d, 1.3 * r, 1.08 * r), 0.8 * r, self.collar_w(root), "torso")

	def face_folds(self, P):
		"""(hollows, creases) of the face, in studs: the eye lies in a soft dip that runs on forwards under the brow; a crease
		bends round under the eye, another closes the corner of the mouth."""
		a, b = self.head_ab(P)
		side = smoothstep(0.05, 0.14, np.abs(P[:, 0]))
		dent = lambda q, w: np.exp(-(q / w) ** 2)
		c, h = self.LIP[0]
		e, k = EYE_AT
		hollow = 0.034 * dent(a - 0.78, 0.2) * dent(b - 0.09 + 0.15 * (a - 0.78), 0.08)
		socket = 0.034 * smoothstep(0.2, 0.1, np.hypot(a - e, b - k)) * smoothstep(0.15, 0.08, b - k)
		under = 0.022 * dent(np.hypot(a - e, (b - k) * 1.1) - 0.185, 0.026) * smoothstep(0.02, -0.08, b - k)
		corner = 0.034 * dent(a - c + 0.05 + 7 * (b - h + 0.03) ** 2, 0.036) * dent(b - h + 0.03, 0.1)
		return side * np.maximum(hollow, socket), side * np.maximum(under, corner)

	def fold_field(self, P):
		groove, bulge = super().fold_field(P)
		return np.maximum(groove, np.maximum(*self.face_folds(P))), bulge

	def eye_mesh(self, e):
		"""The upper lid gets thinner towards the back, so that it closes low and round under the brow and doesn't stand up."""
		V, F, K = super().eye_mesh(e)
		for i in [i for i, k in enumerate(K) if k == Z.LID_UP]:
			q = np.asarray(V[i]) - e["c"]
			shut = math.degrees(math.atan2(q @ e["u"], q @ e["f"])) % 360 - self.LID["close"]
			V[i] = e["c"] + q * (1 - 0.13 * smoothstep(25, 65, shut))
		return V, F, K

	def cut_mouth(self, V, F):
		"""A point of the skin moves into each corner of the mouth, so that the lips open as a wedge on both sides."""
		V, a = [np.array(v, float) for v in V], self.LIP[0][0] + 0.005
		corner = self.hp(0, a, float(self.lip(np.array([a]))[0]))
		for sx in SIDES.values():
			at = corner + (sx * self.skin_at(corner[None], np.array([1.0, 0, 0]), 0.5)[0], 0, 0)
			V[int(np.argmin(_len(np.array(V) - at)))] = at
		return fit_lining(self, *super().cut_mouth(V, closed_skin(V, F)))

	def detail(self, P):
		"""The legs, and most of all the feet, keep more triangles than the body."""
		low = 1 - 0.3 * smoothstep(3.0, 2.2, P[:, 2]) - 0.25 * smoothstep(1.1, 0.6, P[:, 2])
		c, h = self.head_ab(P)
		tip = 1 - 0.9 * smoothstep(1.25, 1.42, c)  # the rounding of the beak
		tip *= 1 - 0.8 * smoothstep(0.34, 0.2, np.hypot(c - self.LIP[0][0] - 0.05, h - self.LIP[0][1]))  # the corner of the mouth
		tip *= 1 - 0.6 * smoothstep(0.3, 0.18, _len(np.abs(P) - np.abs(self.eyes["R"]["c"])))
		chest = 1 - 0.35 * smoothstep(0.75, 1.0, np.abs(P[:, 0])) * smoothstep(0.2, 0.8, P[:, 1])  # the outline from the front
		return Dino.detail(self, P) * low * tip * chest * (1 - 0.5 * smoothstep(-7.8, -8.6, P[:, 1])) * (1 - 0.7 * smoothstep(-9.3, -9.5, P[:, 1]))

	def scales(self, P, region):
		"""The head is small on this body and wears finer scales than the base would give it. They get finer in steps from the
		neck on, each with a ragged border: a size that changes from scale to scale would draw them out into hairs."""
		a, _ = self.head_ab(P)
		a = np.where(P[:, 1] > 4.4, a + 1.6 * self.once("ragged", P, lambda: fbm(P, 5.0, 3, 13) - 0.5), -9)
		k = np.select([a > 0.5, a > 0.02, a > -0.45, a > -1.0], [0.42, 0.52, 0.66, 0.82], 1.0)
		return self.SCALE * np.where(P[:, 1] > 4.4, k, Dino.scales(self, P, region) / self.SCALE)

	def uv_scale(self, c):
		return 2.7 if Dino.uv_scale(self, c) > 1 else 1.0

	def head_w(self, P):
		"""The base's, but the cheek gives right from the corner of the mouth on, so that no crease tears open there."""
		a, b = self.head_ab(P)
		c, h = self.LIP[0][0], self.JAW_AT[0]
		wide = 0.05 + 0.4 * (c - h) * smoothstep(c, h, a)
		jaw = smoothstep(wide, -wide, b - self.lip(a)) * smoothstep(h - 0.18, h + 0.3, a)
		return {"Head": 1 - jaw, "Jaw": jaw}

	def nostril(self, P):
		"""On the sides of the snout, not across it."""
		return np.hypot(Dino.nostril(self, P), np.maximum(0, 0.06 - np.abs(P[:, 0])) / 0.02)

	# -- paint --
	def beak(self, P):
		"""1 on the horn of the beak, above and below."""
		a, b = self.head_ab(P)
		ragged = self.once("ragged", P, lambda: fbm(P, 5.0, 3, 13) - 0.5)
		return smoothstep(1.32, 1.36, a + 0.25 * b + 0.3 * ragged)

	def smooth_skin(self, P, region):
		return 1 - self.beak(P) * np.isin(region, ["head", "jaw"])

	def limbs(self, P):
		"""How much a point belongs to a leg, 0..1, without a border on the shoulder or the thigh."""
		def f():
			d = [np.min([p.sdf(P) for p in self.PARTS if (p.region in ("leg", "foot")) == leg], 0) for leg in (True, False)]
			return smoothstep(-0.18, 0.55, d[1] - d[0]) * smoothstep(5.0, 3.0, P[:, 2])
		return self.once("limbs", P, f)

	def pattern(self, P, N, region, C):
		col = self.counter(P, N, region, C)
		s, h = self.along(P)
		u = s * self.trunk.L[-1]
		a, b = self.head_ab(P)
		head, limb = np.isin(region, ["head", "jaw"]), self.limbs(P)
		trunk = (1 - limb) * smoothstep(0.55, -0.35, a)  # patterns fade out on the back of the head
		wob = self.once("bandwob", P, lambda: fbm(P, 0.6, 3, 5) - 0.5)
		fine = self.once("bandfine", P, lambda: fbm(P, 1.8, 3, 8) - 0.5)
		if C is self.COATS["Olive"]:  # broad dark bands that run out down the flanks
			w = bands(u + 1.3 * wob + 0.35 * fine + 0.2 * h, 1.55, 0.44, 0.3) * smoothstep(-0.75, 0.3, h + 0.5 * fine)
			col = mix(col, C["band"], 0.78 * w * trunk)
			col = mix(col, C["band"], 0.4 * limb * bands(P[:, 2] + 0.8 * wob + 0.2 * fine, 1.05, 0.38, 0.35) * smoothstep(0.5, 1.2, P[:, 2]) * smoothstep(4.0, 2.6, P[:, 2]))
		elif C is self.COATS["Rust"]:  # a dark saddle that hangs down in tongues
			hang = bands(u + 1.2 * wob, 1.9, 0.5, 0.5)
			col = mix(col, C["band"], 0.8 * smoothstep(0.0, 0.5, h - 0.35 + 0.65 * hang + 0.8 * wob + 0.5 * fine) * trunk)
			col = mix(col, C["band"], 0.5 * limb * smoothstep(2.0, 0.5, P[:, 2] + 0.9 * wob))
		elif C is self.COATS["Sandy"]:  # narrow soft bands, clearest on the tail
			w = bands(u + 1.1 * wob + 0.3 * fine, 1.2, 0.34, 0.34) * smoothstep(-0.6, 0.35, h + 0.5 * fine)
			col = mix(col, C["band"], (0.42 + 0.38 * smoothstep(8.5, 5.5, u)) * w * trunk)
			col = mix(col, C["band"], 0.4 * limb * smoothstep(1.7, 0.4, P[:, 2] + 0.9 * wob))
		else:  # slate clouds, drawn out into bands on the tail
			w = smoothstep(-0.02, 0.2, wob + 0.4 * fine)
			t = bands(u + 0.9 * wob + 0.3 * fine, 1.35, 0.46, 0.34) * smoothstep(-0.8, 0.1, h)
			col = mix(col, C["band"], 0.65 * np.maximum((w * np.maximum(trunk, limb)), t * smoothstep(8.5, 6.0, u) * trunk))
		# The face: a darker crown, a pale brow, cheek and throat, shade in its hollows and creases.
		head = head * smoothstep(-0.12, 0.3, a + 0.5 * fine)
		col = mix(col, C["band"], 0.45 * head * smoothstep(0.08, 0.24, b + 0.06 * a) * smoothstep(1.2, 0.7, a))
		col = mix(col, C["belly"], 0.45 * head * smoothstep(-0.03, -0.2, b + 0.1 * fine))
		col = mix(col, C["hide"] * 1.15, 0.7 * head * np.exp(-((b - 0.235 + 0.1 * np.maximum(a - 0.6, 0)) / 0.045) ** 2) * smoothstep(0.1, 0.25, a) * smoothstep(1.0, 0.6, a) * smoothstep(0.12, 0.2, np.abs(P[:, 0])))
		hollow, crease = self.once("face", P, lambda: self.face_folds(P))
		col = mix(col, C["band"], head * np.clip(0.16 * hollow / 0.034 + 0.6 * crease / 0.034, 0, 0.7))
		horn = C["beak"] * (0.95 + 0.5 * (noise3(np.stack([P[:, 0] * 14 + 20, b * 14 + 20, a * 2.5], 1)) - 0.5) + 0.12 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		horn = horn * (1 + 0.4 * np.exp(-((self.nostril(P) - 1.35) / 0.25) ** 2))[:, None]  # a paler rim round the nostril
		return mix(col, horn, self.beak(P) * np.isin(region, ["head", "jaw"]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		n = len(self.TAIL_CUTS)
		if clip == "Startle":  # the tail swings its spikes to one side and back
			for i in range(n):
				A[f"Tail{i + 1}"][1] += spline(f, [(0, 0), (6 + i, -3), (13 + i, 10), (20 + i, -7), (26 + i, 1.5), (33, 0)])

	def self_check(self, clips=None, every=1):
		"""The base's checks, but the base takes a point for inside when the nearest triangle faces away, which goes wrong high
		up beside a collar. So plates are tested by winding number here. And no plate or spike may run into another one."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" * p["name"].startswith("plate") + p["name"]
		try:
			bad = Dino.self_check(self, clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		skin = np.array([(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for p in self.ob.data.polygons
			if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH) for i in range(1, len(p.vertices) - 1)])  # closed by the mouth's lining
		hard = [(n, np.nonzero(self.kind == PIECE + k)[0], self.pieces[k]["F"]) for k, n in enumerate(names) if n.startswith(("plate", "spike"))]
		free = np.concatenate([i for n, i, _ in hard if n.startswith("plate")])
		free = free[self.sdf(rest[free]) > 0.05]  # not the roots, which sit in their collars
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits, least = {}, (9.0, 0, "", "")
			for f in range(0, self.CLIPS[clip] + 1, 2):
				V = self.pose_verts(clip, f)
				for i in free[self.inside(V[free], V[skin])]:
					hits.setdefault((names[self.kind[i] - PIECE], "the body"), f)
				trees = [BVHTree.FromPolygons(V[i].tolist(), F) for _, i, F in hard]
				for i, (a, _, _) in enumerate(hard):
					for j in range(max(0, i - 4), i):
						if trees[i].overlap(trees[j]):
							hits.setdefault((hard[j][0], a), f)
						gap = min(trees[j].find_nearest(V[k])[3] for k in hard[i][1])
						least = min(least, (gap, f, hard[j][0], a))
			print(f"  {clip}: nearest {least[2]} and {least[3]}, {least[0]:.2f} apart at frame {least[1]}", flush=True)
			for (a, b), f in hits.items():
				bad.append(f"{clip}: {a} touches {b} at frame {f}")
				print("  WRONG " + bad[-1])
		print(f"  {len(free)} points of plates tested against the skin", flush=True)
		return bad

	@staticmethod
	def inside(P, tri):
		"""Which points lie inside a closed skin: how often it winds round them."""
		a, b, c = (tri[None, :, k].astype(np.float32) - P[:, None].astype(np.float32) for k in range(3))
		la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
		den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
		return np.abs(np.arctan2((a * np.cross(b, c)).sum(-1), den).sum(1)) > 0.6 * math.tau


if __name__ == "__main__":
	main(Stegosaurus)
