"""Farmerville Giganotosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/giganotosaurus.py --preview     # options in zone6_common.py and dino_common.py

The giant meat eater of the Golden City, a carcharodontosaur: a very long, low and narrow head whose straight snout slopes
down to the tip, a rough low ridge along the top of it, a blunt bony brow over small eyes set high and far back, a square
chin; a thick S-shaped neck, a deep narrow chest, three-fingered hands on short strong arms, massive thighs over
three-toed feet with a small raised inner toe, and a long heavy tail held level.
About 26 studs long, 6.4 at the hip joint, 10 to the brow. The skull is 0.12 of the body's length, as in the real one.

Skull, measured on the drawing of the holotype, in shares of its length: height over the lips at the brow 0.42, at half
length 0.36, at the nostril 0.22; the eye 0.71 back from the snout and 0.30 over the lips; the nostril 0.13 back; the lower
jaw 0.13 deep at chin and middle, 0.21 at the back.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, Dino, Trunk, _len, bands, blob, cone, const_w, ell, fbm, main, mix, rgb, rot_x, smoothstep, spline, tube, two_legs, unit)  # noqa: E402

# The right hand: palm inwards, the fingers one below the other, thumb in front.
WRIST = np.array([1.26, 4.95, 4.32])
HAND = unit((-0.08, 0.72, -0.69))  # the way the fingers point
AHEAD = unit((0.0, 0.69, 0.72))  # across the palm, towards the thumb
# Fingers, thumb first: place across the palm, splay towards the thumb, length, radius, claw (length, radius)
FINGERS = [(0.17, 0.62, 0.32, 0.13, (0.38, 0.1)), (0.02, 0.08, 0.52, 0.125, (0.38, 0.098)), (-0.15, -0.32, 0.42, 0.115, (0.33, 0.09))]

BIG = 1.08  # the head is a little larger than life (0.13 of the length): it carries the animal
# Skull and lower jaw, lofted in head coordinates (times BIG): (a, b) of the line, half width, height over it, depth under it, squareness
SKULL = [(-0.1, -0.15, 0.4, 0.5, 0.5, 2.2), (0.35, -0.22, 0.54, 0.8, 0.5, 2.5), (0.9, -0.24, 0.55, 0.87, 0.44, 2.6), (1.4, -0.27, 0.47, 0.89, 0.38, 2.5),
	(2.1, -0.29, 0.38, 0.73, 0.36, 2.9), (2.6, -0.31, 0.34, 0.6, 0.32, 3.0), (2.95, -0.34, 0.31, 0.46, 0.3, 2.8), (3.12, -0.37, 0.27, 0.32, 0.26, 2.6), (3.2, -0.39, 0.2, 0.19, 0.17, 2.2)]
JAW = [(-0.05, -0.66, 0.32, 0.2, 0.26, 2.2), (0.55, -0.7, 0.47, 0.3, 0.54, 2.3), (1.2, -0.73, 0.42, 0.3, 0.42, 2.3), (1.9, -0.75, 0.355, 0.25, 0.3, 2.5),
	(2.55, -0.75, 0.32, 0.22, 0.29, 2.8), (3.0, -0.75, 0.295, 0.2, 0.35, 3.2), (3.13, -0.75, 0.265, 0.18, 0.32, 3.2)]


class Giganotosaurus(Dino):
	SPECIES = "Giganotosaurus"
	VARIANTS = ["GoldBrown", "BlackGold", "Jade", "Rust"]
	SPINE = [(-15.6, 6.0, 0.06, 0.06, 0.06), (-12.6, 6.12, 0.24, 0.27, 0.29), (-9.4, 6.2, 0.43, 0.48, 0.56), (-6.4, 6.27, 0.66, 0.72, 0.9),
		(-3.8, 6.38, 0.95, 0.95, 1.3), (-1.8, 6.5, 1.2, 1.18, 1.7), (0.0, 6.58, 1.34, 1.32, 2.0), (1.8, 6.55, 1.44, 1.3, 2.35),
		(3.5, 6.5, 1.36, 1.32, 2.3), (4.8, 6.68, 1.12, 1.28, 1.8), (5.7, 7.15, 0.88, 1.16, 1.35), (6.3, 7.88, 0.75, 0.9, 1.05),
		(6.75, 8.55, 0.68, 0.76, 0.86), (7.3, 9.03, 0.58, 0.6, 0.7), (7.9, 9.08, 0.46, 0.46, 0.6)]
	TAIL_CUTS = (5.2, 4.3, 3.4, 2.4, 1.2)
	FORE_CUTS = (6.5, 7.8, 9.2, 10.2, 11.2, 12.8)
	RIBS = (6.8, 9.0)
	HIND = dict(x=0.95, top=(0.0, 6.35), knee=(1.15, 3.95), ankle=(-0.5, 1.95), ball=(0.22, 0.45), ground=0.75, toe=0.6, soft=(0.42, 0.3, 0.2, 0.13))
	ARM = dict(top=(1.08, 4.55, 5.65), joint=(1.36, 4.1, 4.75), foot=tuple(WRIST), tip=tuple(WRIST + 0.7 * HAND), soft=0.14)
	HEAD_AT, TILT, HEAD_LONG = (6.95, 9.3), 10.0, 3.2 * BIG
	LIP = [(0.93, -0.46), (1.3, -0.555), (2.0, -0.615), (2.62, -0.575), (3.0, -0.59), (3.35, -0.65), (3.8, -0.66)]
	JAW_AT = (0.11, -0.65)
	MOUTH_DEPTH, MOUTH_INSET = (0.24, 0.2), 0.3
	NOSTRILS = (0.3, 2.99, 0.01, 0.125, 0.056, -32)
	MEAL = 0.18
	GAPE = 30
	LID = dict(Dino.LID, close=40, low_close=36)
	EYE_UV = (4.6, 3.2)
	EYE = dict(r=0.152, sink=0.45, origin=(0.02, 7.99, 9.51), aim=(1, 0.0, 0.0), gaze=(0.96, 0.28, 0.0))
	HEAD_LOOK = (0, 0.55, -0.45, 3.9)
	NECK = dict(at=(0, 6.1, 7.65), axis=(0, 0.62, 0.78), reach=2.4)
	VOXEL = 0.056
	LO, HI = (-2.6, -16.0, -0.1), (2.6, 11.0, 10.6)
	SIZE = ((2.8, 4.4), (25, 27), (9.5, 10.5))
	TOE, HEEL, SOLE = 1.35, -0.5, 1.7
	SCALE = 0.062
	TRIS = 5500
	FACE_DETAIL = 0.2
	START_AIR = 0  # a giant doesn't hop: it rears and stamps
	GAIT = two_legs(6.35, walk=(40, 0.64, 0.62, 0.075), run=(24, 0.45, 0.74, 0.1), flee=(18, 0.38, 0.86, 0.12), track=0.045)
	M = dict(look=13, tail=4, sway=0.025,
		walk=dict(bob=0.02, roll=2.2, yaw=3.5, pump=2, tail=4),
		run=dict(bob=0.025, pitch=-3, neck=-12, pump=2.5, tail=4, lift=-2, jaw=-4),
		flee=dict(bob=0.03, pitch=-5, neck=-20, pump=3, tail=5, lift=-3, jaw=-13),
		graze=dict(hips=-30, chest=-8, neck=-50, head=22, crouch=0.2, up=0.13),
		struggle=dict(thrash=14, tail=6),
		exhausted=dict(neck=-34, head=8, crouch=0.1))
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(5.0, 8.2), (5.25, 7.5), (5.35, 6.7), (5.1, 6.0)], 0.07, 0.11, -1),  # foot of the neck
		([(5.95, 8.4), (6.3, 7.8), (6.5, 7.2)], 0.05, 0.09, -1),
		([(6.55, 8.9), (7.0, 8.35), (7.2, 7.95)], 0.045, 0.08, -1),  # throat
		([(3.75, 7.2), (3.5, 6.4), (3.55, 5.6), (3.85, 5.0)], 0.06, 0.12, 1),  # behind the shoulder
		([(1.45, 6.6), (1.85, 5.8), (1.95, 5.1), (1.7, 4.4)], 0.07, 0.13, -1),  # in front of the thigh
		([(3.3, 4.65), (2.6, 4.45), (1.9, 4.5)], 0.045, 0.1, 1),  # belly
		([(-0.1, 3.95), (0.7, 3.62), (1.7, 3.62)], 0.035, 0.09, 1),  # knee
		([(-0.95, 2.45), (-0.45, 2.3), (0.15, 2.4)], 0.035, 0.07, 1),  # ankle
		([(3.75, 5.1), (4.1, 4.98), (4.5, 5.1)], 0.03, 0.06, 1),  # elbow
	]
	COATS = {
		"GoldBrown": dict(hide=rgb(176, 124, 60), back=rgb(74, 50, 30), belly=rgb(234, 200, 146), band=rgb(68, 45, 28), dark=rgb(40, 28, 18), lid=rgb(196, 152, 88), iris=rgb(214, 132, 36), claw=rgb(66, 54, 44)),
		"BlackGold": dict(hide=rgb(58, 53, 48), back=rgb(30, 28, 28), belly=rgb(196, 148, 70), band=rgb(206, 148, 52), dark=rgb(18, 15, 14), lid=rgb(188, 140, 62), iris=rgb(232, 168, 48), claw=rgb(58, 52, 48), light=True),
		"Jade": dict(hide=rgb(92, 134, 100), back=rgb(38, 66, 52), belly=rgb(206, 208, 164), band=rgb(32, 62, 50), dark=rgb(22, 36, 30), lid=rgb(136, 168, 124), iris=rgb(222, 160, 48), claw=rgb(62, 62, 54)),
		"Rust": dict(hide=rgb(162, 82, 46), back=rgb(72, 36, 28), belly=rgb(222, 178, 134), band=rgb(66, 32, 26), dark=rgb(42, 22, 18), lid=rgb(188, 116, 74), iris=rgb(226, 160, 52), claw=rgb(58, 46, 42)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.3, "thighL": 0.42, "thighR": 0.42, "hamL": 0.36, "hamR": 0.36}.get(p.name, p.tau)
		return out

	def loft(self, stations):
		"""A distance from stations in head coordinates."""
		body = Trunk([(*(BIG * v for v in q[:5]), q[5]) for q in stations], 80)

		def f(P):
			a, b = self.head_ab(P)
			return body(np.stack([P[:, 0], a, b], 1))
		return f

	def head(self, name, c, r, *args, **kw):
		super().head(name, BIG * np.array(c), BIG * np.array(r), *args, **kw)

	def head_cone(self, name, p, q, r1, r2, *args, **kw):
		super().head_cone(name, BIG * np.array(p), BIG * np.array(q), BIG * r1, BIG * r2, *args, **kw)

	def hollows(self, P):
		"""The shallow hollows of the face, 0..1: the long one before the eye, and one behind it."""
		a, b = (v / BIG for v in self.head_ab(P))
		side = smoothstep(0.1, 0.24, np.abs(P[:, 0])) * (_len(P - self.hp(0, 1.7, 0)) < 2.6)
		front = smoothstep(1.25, 0.35, np.hypot((a - 1.75) / 0.56, (b - 0.12 + 0.28 * (a - 1.75)) / 0.27))
		rear = smoothstep(1.25, 0.35, np.hypot((a - 0.38) / 0.26, (b - 0.16) / 0.27))
		return side * front, side * rear

	def shape(self):
		self.hind_leg((1.5, 0.84), 0.78, (0.64, 0.38), (0.38, 0.37), flat=0.7, k=0.42, lean=0.15)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The big tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.72, -1.2, 5.75), (0.62, 1.6, 0.98), rot_x(8)), 0.6, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.12, 3.92), (0.46, 0.44, 0.62), rot_x(-15)), 0.35, w, "leg")
			self.add("heel" + s, ell((x, -0.6, 2.0), (0.28, 0.3, 0.4)), 0.2, w, "leg")
			# The small inner toe, off the ground.
			hock = const_w(**{f"LegB{s}_Hock": 1.0})
			a, b = np.array([x - sx * 0.22, -0.02, 0.98]), np.array([x - sx * 0.44, 0.0, 0.62])
			self.add("dew" + s, cone(a, b, 0.17, 0.115), 0.08, hock, "foot", 0.03)
			self.claw("dewclaw" + s, b + (0, 0.02, -0.04), (-sx * 0.35, 0.35, -0.6), 0.27, 0.085, f"LegB{s}_Hock", droop=0.2)
			a = self.arm_w(s)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.06, 0.02), (0.27, 0.3, 0.31)), 0.15, a, "arm")
			self.add("shoulder" + s, ell((sx * 0.86, 4.35, 5.95), (0.46, 0.68, 0.95), rot_x(20)), 0.45, a, "torso", 0.2)
		# The low ridge over the spines of the back.
		T = self.trunk
		tops = [T.point(i) for i in np.linspace(2.0, 11.5, 16)]
		ups = [float(T.radii(np.array([T.length(i)]))[0, 1]) for i in np.linspace(2.0, 11.5, 16)]
		self.add("spines", tube([(0, y, z + u - 0.03) for (_, y, z), u in zip(tops, ups)], [0.03, 0.05, 0.08, 0.11, *[0.13] * 10, 0.1, 0.04], 48), 0.3, self.axis_w, "torso")
		self.toes("B", [(-27, 1.2), (0, 1.55), (27, 1.24)], (0.35, 0.215), k=0.08, claw=(0.5, 0.17), pad=(0.48, 0.55, 0.3))
		self.arm_parts((0.46, 0.29), (0.3, 0.19), k=0.3)
		self.hands()
		self.add("skull", self.loft(SKULL), 0.22, self.head_w, "head")
		# Blunt brow: a heavy boss in front of the eye, and a shelf running back over it.
		self.head("boss", (0.35, 1.24, 0.53), (0.165, 0.29, 0.165), 0.2, rot=-9, pair=True)
		self.head("brow", (0.445, 0.86, 0.57), (0.125, 0.33, 0.085), 0.14, rot=5, pair=True)
		# The rough ridge: a low, uneven crest along the edge of the snout's roof, on either side.
		for sx in (-1, 1):
			line = [self.hp(sx * x * BIG, a * BIG, b * BIG) for x, a, b in ((0.26, 1.4, 0.535), (0.215, 1.7, 0.475), (0.19, 2.0, 0.4), (0.17, 2.3, 0.31), (0.145, 2.62, 0.2))]
			self.add("ridge", tube(line, [0.07, 0.1, 0.075, 0.1, 0.05], 30), 0.09, self.head_w, "head")
		self.head_cone("cheek", (0.36, 0.25, -0.3), (0.36, 0.95, -0.27), 0.23, 0.17, 0.15, pair=True)
		self.add("jaw", self.loft(JAW), 0.05, self.head_w, "jaw")

	def hands(self):
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(AHEAD, HAND), AHEAD, HAND], 1) * m[:, None]
			self.add("palm" + s, ell((WRIST + 0.16 * HAND) * m, (0.17, 0.27, 0.32), R), 0.1, w, "arm")
			for i, (at, splay, long, r, claw) in enumerate(FINGERS):
				d = unit(HAND + splay * AHEAD)
				a = WRIST + 0.3 * HAND + at * AHEAD
				b = a + d * long
				self.add(f"finger{s}{i}", cone(a * m, b * m, r, r * 0.82), 0.04, w, "arm", 0.02)
				self.claw(f"handclaw{s}{i}", b * m, (d + (-0.1, 0, 0)) * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=0.5)

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.25)[0]
		if len(m):
			front, rear = self.hollows(P[m])
			d[m] += 0.15 * front + 0.09 * rear
		return d

	def extras(self):
		"""Thin blades, longest in the middle of the row. Shut, the lips cover them."""
		places = np.array([0.3, 0.41, 0.52, 0.63, 0.735, 0.835, 0.93])
		high = lambda q: 0.2 - 0.09 * abs(q - 0.68) / 0.4
		self.teeth(True, places, high, 0.052, inset=0.09, lean=0.3, n=6)
		self.teeth(False, places - 0.05, lambda q: 0.8 * high(q), 0.046, inset=0.09, lean=0.25, n=6)
		self.tongue(1.3, 2.95, 0.16)

	def detail(self, P):
		"""Hands, feet and the neck keep more of their triangles too."""
		hand = _len((P - (WRIST + 0.3 * HAND) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)))
		k = np.minimum(super().detail(P), 0.3 + 0.7 * smoothstep(0.85, 1.2, hand))
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.5, 1.0, P[:, 2]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.45, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	def m_startle(self, A, T, t, f):
		"""Sinks, rears up with a wide roar, lifts a foot and stamps it down: the shock runs through body and tail."""
		H = self.HIP
		q = lambda *p: spline(f, p)
		T["Hips"] += Vector((-0.045 * H * q((0, 0), (7, 0.1), (12, 1), (17, 1), (20, 0.2), (27, 0), (33, 0)), -0.02 * H * q((0, 0), (12, 1), (18, 0.8), (22, -0.5), (33, 0)),
			H * q((0, 0), (5, -0.055), (12, 0.005), (16, 0.005), (20, -0.075), (23, -0.03), (26, -0.045), (33, 0))))
		A["Hips"] = [q((0, 0), (5, -4), (12, 12), (17, 12), (21, -5), (25, 1), (33, 0)), 0, -2.5 * q((0, 0), (12, 1), (17, 1), (21, -0.4), (33, 0))]
		A["Chest"] = [q((0, 0), (5, -2), (12, 5), (17, 5), (21, -3), (26, 1), (33, 0)), 0, 0]
		self.spread(A, self.necks, 0, q((0, 0), (5, -7), (12, 8), (17, 7), (21, -9), (26, 2), (33, 0)))
		shake = q((0, 0), (20, 0), (22.5, 1), (25, -0.8), (28, 0.4), (33, 0))
		self.steady(A, pitch=q((0, 0), (5, -5), (12, 11), (17, 10), (21, -4), (26, 1), (33, 0)), yaw=6 * shake, roll=3 * shake, keep=0.7)
		A["Jaw"][0] = -self.GAPE * q((0, 0), (4, 0), (10, 0.95), (13, 1), (18, 1), (22, 0.85), (27, 0.3), (31, 0), (33, 0))
		self.wag(A, 0, t, pitch=q((0, 0), (5, 5), (12, 5), (17, 7), (21, -9), (25, 5), (33, 0)))
		for i in range(len(self.TAIL_CUTS)):
			A[f"Tail{i + 1}"][1] += 4 * q((0, 0), (13 + i, 0), (18 + i, 1), (23 + i, -0.7), (33, 0))
		self.arms(A, up=q((0, 0), (5, -6), (12, 20), (17, 18), (22, -5), (33, 0)), fore=q((0, 0), (5, 6), (12, -10), (21, 7), (33, 0)), out=q((0, 0), (12, 10), (20, 3), (33, 0)))
		self.breathe(T, 0.02 * H * q((0, 0), (5, 1), (13, -0.2), (18, -0.7), (26, 0.6), (33, 0)))

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":
			F, th = self.stance(P, leg)
			if key == "BR":  # up slowly, down hard
				up = max(0.0, spline(f, ((0, 0), (7, 0), (13, 0.85), (16, 1), (20, 0), (22, 0), (33, 0))))
				return F + Vector((0, 0.05 * self.HIP * up, 0.15 * self.HIP * up)), th - math.radians(16) * up
			return F, th
		return super().leg_target(clip, t, f, key, leg, P)

	# -- skin --
	def lie(self, P, region):
		"""The base's, with two changes: the wrinkles of face and neck pass over into each other, and none run in circles round
		the hip, where the thigh's bone begins."""
		U, A, share = super().lie(P, region)
		face = np.isin(region, ["head", "jaw"])
		a, _ = self.head_ab(P)
		share = np.where(face, 0.12 + 0.7 * smoothstep(0.7, -0.1, a), share)
		limb = U >= 40  # the base counts lengths along a limb from there
		return U, A, np.where(limb, share * smoothstep(40.3, 41.5, U), share)

	def scales(self, P, region):
		a, _ = self.head_ab(P)
		k = super().scales(P, region)
		return np.where(np.isin(region, ["head", "jaw"]), self.SCALE * (1 - 0.38 * smoothstep(-0.2, 1.0, a)), k)

	# -- colours --
	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			on = np.where(a > 0.9, head, smoothstep(-0.7, 0.9, a) * smoothstep(3.0, 2.3, _len(P - self.hp(0, 1.5, 0))))
			h = mix(h[:, None], ((b + 0.1) / 0.75)[:, None], on)[:, 0]
			return h, np.where(head, 0.0, smoothstep(0.0, 0.7, self.trunk(P)))
		return self.once("heights", P, f)

	def pattern(self, P, N, region, C):
		h, limb = self.heights(P, region)
		y, z = P[:, 1], P[:, 2]
		a, b = self.head_ab(P)
		wob = self.once("wob", P, lambda: fbm(P, 0.55, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.7, 4, 2) - 0.5)
		head = np.isin(region, ["head", "jaw"])
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		light = C.get("light", False)
		back = smoothstep(0.1, 0.95, h + 0.7 * wob + 0.35 * wild)
		low = smoothstep(-0.3 - 0.45 * head, -0.95 - 0.4 * head, h + 0.6 * wob + 0.25 * wild)
		foot = smoothstep(2.6, 0.5, z + 1.2 * wob)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.6 * limb), 0.65 * foot * limb))
		col = mix(col, C["belly"], low * (1 - limb) * (0.7 if light else 0.95) + (0.25 if light else 0.5) * inner * limb * (1 - foot))
		# Broad bands down the flanks, leaning a little, wide on the back and running out to points above the belly.
		s, _ = self.along(P)
		at = s * self.trunk.L[-1] + 0.35 * h + 1.3 * wob + 0.35 * wild
		reach = np.clip(0.5 + 0.55 * h + 0.5 * wob, 0, 1)
		v = np.abs((at / 1.75) % 1.0 - 0.5) * 2
		band = smoothstep(0.17, -0.17, v - (0.2 + 0.36 * reach)) * smoothstep(-0.62, -0.1, h + 0.5 * wob)
		band = band * (1 - limb) * ~head * smoothstep(8.2, 6.9, y)
		thigh = bands(z + 0.35 * y + 0.9 * wob + 0.3 * wild, 1.25, 0.36, 0.3) * limb * (1 - inner) * smoothstep(1.7, 2.6, z) * (y < 3.2)
		if light:
			band = band * (1 - 0.45 * smoothstep(0.55, 1.0, h + 0.3 * wob))
		col = mix(col, C["band"], (0.85 if light else 0.72) * band + 0.5 * thigh)
		# The face: dark along the ridge and round the eye, pale lips.
		mask = np.maximum(smoothstep(0.55, 1.0, h + 0.3 * wild), blob(np.stack([a, b, 0 * a], 1), (1.1, 0.42, 0), (0.54, 0.22, 1), 0.5)) * head
		col = mix(col, C["band"] if light else C["back"], 0.75 * mask)
		front, rear = self.once("hollows", P, lambda: self.hollows(P))
		col = col * (1 - (0.26 * front + 0.18 * rear) * head)[:, None]
		return col * (1 + 0.32 * wob + 0.26 * wild)[:, None]


if __name__ == "__main__":
	main(Giganotosaurus)
