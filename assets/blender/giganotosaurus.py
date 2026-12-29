"""Farmerville Giganotosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/giganotosaurus.py --preview     # options in zone6_common.py and dino_common.py

The giant meat eater of the Golden City, a carcharodontosaur: a very long, low and narrow head whose straight snout runs
from a bony knob over the eye to a high blunt tip, a rough low ridge along either edge of its roof, a long shallow hollow in
front of small eyes that lie under the brow, a deep smooth chin; a thick neck carried low and forward, a deep chest,
three-fingered hands on short strong arms, massive thighs over three-toed feet with a small raised inner toe, and a long
heavy tail held level.
About 26 studs long, 6.4 at the hip joint, 9.6 to the brow. The skull is 0.14 of the body's length (0.12 in the real one).

Skull, measured on the drawing of the holotype, in shares of its length, heights over the row of teeth: 0.42 at the brow,
0.35 at half length, 0.27 at a fifth from the tip, 0.17 right behind the tip; the eye 0.70 back from the snout and 0.29 up;
the nostril 0.14 back and 0.18 up; the lower jaw 0.13 deep in front, 0.21 at the back.
"""

from __future__ import annotations

import math
import os
import re
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dino_skin  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import (PIECE, SIDES, Dino, Trunk, _len, bands, blob, cone, const_w, ell, fbm, main, mix, rgb, rot_x, smooth_path, smoothstep, spline, tube, two_legs, unit)  # noqa: E402
from golden_city_common import SealedMouth, SharpClaws  # noqa: E402

# The right hand: palm inwards, the fingers one below the other, thumb in front.
WRIST = np.array([1.42, 5.1, 3.92])
HAND = unit((-0.08, 0.72, -0.69))  # the way the fingers point
AHEAD = unit((0.0, 0.69, 0.72))  # across the palm, towards the thumb
# Fingers, thumb first: place across the palm, splay towards the thumb, length, radius, claw (length, radius)
FINGERS = [(0.17, 0.5, 0.12, 0.15, (0.52, 0.14)), (0.01, 0.08, 0.2, 0.15, (0.56, 0.14)), (-0.15, -0.3, 0.14, 0.14, (0.45, 0.125))]  # stubs that carry long hooked claws

BIG = 1.14  # the head is a little larger than life: it carries the animal
# Skull and lower jaw, lofted in head coordinates (times BIG): (a, b) of the line, half width, height over it, depth under it, squareness
SKULL = [(-0.1, -0.15, 0.5, 0.62, 0.5, 2.3), (0.35, -0.2, 0.6, 0.84, 0.5, 2.7), (0.9, -0.24, 0.57, 0.92, 0.46, 2.9), (1.4, -0.27, 0.47, 0.88, 0.42, 3.0),
	(2.0, -0.29, 0.4, 0.8, 0.4, 3.1), (2.6, -0.32, 0.37, 0.7, 0.38, 3.0), (3.0, -0.35, 0.345, 0.6, 0.35, 2.9), (3.24, -0.38, 0.31, 0.49, 0.31, 2.8),
	(3.38, -0.41, 0.25, 0.35, 0.2, 2.6), (3.45, -0.43, 0.15, 0.18, 0.11, 2.4)]
JAW = [(-0.1, -0.68, 0.44, 0.2, 0.46, 2.2), (0.5, -0.72, 0.56, 0.3, 0.86, 2.3), (1.15, -0.73, 0.46, 0.3, 0.7, 2.4), (1.9, -0.74, 0.335, 0.25, 0.44, 2.6),
	(2.6, -0.74, 0.295, 0.22, 0.37, 2.7), (3.0, -0.74, 0.27, 0.2, 0.36, 2.6), (3.2, -0.73, 0.23, 0.18, 0.29, 2.4), (3.3, -0.72, 0.15, 0.13, 0.15, 2.2)]
HEAD_AT, TILT = (7.45, 8.65), 9.0


def head_point(x, a, b):
	"""World place of a head point (a, b times BIG), for the settings below."""
	t = math.radians(TILT)
	return (x, HEAD_AT[0] + BIG * (a * math.cos(t) + b * math.sin(t)), HEAD_AT[1] + BIG * (b * math.cos(t) - a * math.sin(t)))


class Giganotosaurus(SharpClaws, SealedMouth, Dino):
	SPECIES = "Giganotosaurus"
	VARIANTS = ["Amber", "Black", "Jade", "Rust"]
	SPINE = [(-15.0, 6.0, 0.06, 0.06, 0.06), (-12.2, 6.12, 0.28, 0.31, 0.34), (-9.2, 6.2, 0.52, 0.57, 0.68), (-6.3, 6.27, 0.82, 0.86, 1.12),
		(-3.8, 6.36, 1.14, 1.14, 1.6), (-1.8, 6.46, 1.38, 1.42, 2.0), (0.0, 6.52, 1.5, 1.64, 2.26), (1.8, 6.48, 1.6, 1.74, 2.66),
		(3.4, 6.5, 1.55, 1.76, 2.74), (4.5, 6.76, 1.32, 1.44, 2.26), (5.2, 6.98, 1.16, 1.3, 1.62), (5.95, 7.24, 1.07, 1.4, 1.5),
		(6.75, 7.52, 1.0, 1.62, 1.54), (7.5, 7.78, 0.86, 1.52, 1.42), (8.2, 7.98, 0.62, 0.95, 1.05)]  # low at the shoulders, then a deep arched neck
	TAIL_CUTS = (5.2, 4.3, 3.4, 2.4, 1.2)
	FORE_CUTS = (6.5, 7.8, 9.2, 10.2, 11.2, 12.8)
	RIBS = (6.8, 9.0)
	HIND = dict(x=0.95, top=(0.0, 6.35), knee=(1.15, 3.95), ankle=(-0.5, 1.95), ball=(0.22, 0.45), ground=0.75, toe=0.6, soft=(0.42, 0.3, 0.2, 0.13))
	ARM = dict(top=(1.2, 4.6, 5.45), joint=(1.52, 4.2, 4.4), foot=tuple(WRIST), tip=tuple(WRIST + 0.7 * HAND), soft=0.14)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 3.45 * BIG
	# A slight wave: low behind the eye, up to the back of the row of teeth, then nearly straight.
	LIP = [(BIG * a, BIG * b) for a, b in ((0.62, -0.64), (0.95, -0.655), (1.3, -0.61), (1.7, -0.565), (2.2, -0.56), (2.8, -0.595), (3.25, -0.65), (3.7, -0.665))]
	JAW_AT = (0.05, -0.6)
	MOUTH_DEPTH, MOUTH_INSET = (0.24, 0.2), 0.3
	NOSTRILS = (0.33, 3.05 * BIG, -0.03, 0.155, 0.075, -38)
	MEAL = 0.18
	GAPE = 30
	LID = dict(Dino.LID, close=40, low_close=36)
	EYE_UV = (4.6, 3.2)
	EYE = dict(r=0.124, sink=0.6, origin=head_point(0.02, 1.2, 0.34), aim=(1, 0.0, 0.0), gaze=(0.95, 0.31, 0.0))
	HEAD_LOOK = (0, 0.55, -0.45, 4.2)
	NECK = dict(at=(0, 6.2, 7.33), axis=(0, 0.945, 0.327), reach=2.7)
	VOXEL = 0.056
	LO, HI = (-2.6, -16.0, -0.1), (2.6, 11.7, 10.6)
	SIZE = ((2.8, 4.4), (25, 27), (9.0, 10.5))
	TOE, HEEL, SOLE = 1.62, -0.5, 1.7
	SCALE = 0.062
	TRIS = 3700
	PUPIL, SLIT, IRIS = 22, 0.55, 60  # a small upright pupil in a yellow eye, as in the films
	EYE_SEGS, LID_SEGS = 16, 12
	FACE_DETAIL = 0.2
	START_AIR = 0  # a giant doesn't hop: it rears and stamps
	GAIT = two_legs(6.35, walk=(40, 0.64, 0.62, 0.075), run=(24, 0.45, 0.74, 0.1), flee=(18, 0.38, 0.86, 0.15), track=0.026)
	GAIT["Flee"]["back"]["paw"][5:7] = [(1.25, -52), (1.62, -24)]  # the long toes hang less, or their claws would scrape the ground
	M = dict(look=13, tail=4, sway=0.025,
		walk=dict(bob=0.02, roll=2.2, yaw=3.5, pump=2, tail=4),
		run=dict(bob=0.025, pitch=-3, neck=-12, pump=2.5, tail=4, lift=-2, jaw=-4),
		flee=dict(bob=0.03, pitch=-5, neck=-20, pump=3, tail=5, lift=-3, jaw=-13),
		graze=dict(hips=-30, chest=-8, neck=-50, head=22, crouch=0.2, up=0.13),
		struggle=dict(thrash=14, tail=6),
		exhausted=dict(neck=-34, head=8, crouch=0.1))
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(4.65, 8.05), (5.05, 7.2), (5.15, 6.3), (4.95, 5.5)], 0.09, 0.14, -1),  # foot of the neck
		([(7.05, 8.75), (6.3, 7.95), (5.3, 7.35)], 0.07, 0.14, -1),  # the long muscles of the neck, from the skull to the shoulder
		([(7.25, 7.35), (6.4, 6.85), (5.4, 6.55)], 0.065, 0.13, -1),
		([head_point(0, a, b)[1:] for a, b in ((-0.02, -0.1), (-0.12, -0.55), (0.02, -1.0))], 0.1, 0.1, 1),  # behind the jaw
		([head_point(0, a, b)[1:] for a, b in ((0.05, -1.06), (0.6, -1.24), (1.25, -1.17), (1.85, -1.05))], 0.1, 0.1, 1),  # under the jaw, over the throat
		([head_point(0, a, b)[1:] for a, b in ((0.6, -0.6), (0.36, -0.67), (0.14, -0.8))], 0.045, 0.07, -1),  # from the corner of the mouth
		([(3.75, 7.2), (3.5, 6.4), (3.5, 5.5), (3.8, 4.7)], 0.06, 0.12, 1),  # behind the shoulder
		([(1.45, 6.6), (1.85, 5.8), (2.0, 5.0), (1.75, 4.2)], 0.07, 0.13, -1),  # in front of the thigh
		([(3.4, 4.35), (2.7, 4.12), (2.0, 4.15)], 0.045, 0.1, 1),  # belly
		([(-0.1, 3.95), (0.7, 3.62), (1.7, 3.62)], 0.035, 0.09, 1),  # knee
		([(-0.95, 2.45), (-0.45, 2.3), (0.15, 2.4)], 0.035, 0.07, 1),  # ankle
		([(3.85, 4.75), (4.2, 4.62), (4.6, 4.75)], 0.03, 0.06, 1),  # elbow
	]
	COATS = {
		"Amber": dict(hide=rgb(176, 124, 60), back=rgb(74, 50, 30), belly=rgb(234, 200, 146), band=rgb(68, 45, 28), dark=rgb(40, 28, 18), lid=rgb(196, 152, 88), iris=rgb(224, 184, 52), claw=rgb(66, 54, 44)),
		"Black": dict(hide=rgb(58, 53, 48), back=rgb(30, 28, 28), belly=rgb(196, 148, 70), band=rgb(206, 148, 52), dark=rgb(18, 15, 14), lid=rgb(188, 140, 62), iris=rgb(224, 184, 52), claw=rgb(58, 52, 48), light=True),
		"Jade": dict(hide=rgb(92, 134, 100), back=rgb(38, 66, 52), belly=rgb(206, 208, 164), band=rgb(32, 62, 50), dark=rgb(22, 36, 30), lid=rgb(136, 168, 124), iris=rgb(224, 184, 52), claw=rgb(62, 62, 54)),
		"Rust": dict(hide=rgb(162, 82, 46), back=rgb(72, 36, 28), belly=rgb(222, 178, 134), band=rgb(66, 32, 26), dark=rgb(42, 22, 18), lid=rgb(188, 116, 74), iris=rgb(224, 184, 52), claw=rgb(58, 46, 42)),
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
		"""The long shallow hollow of the face in front of the eye, 0..1, over the big opening of the skull. It narrows forward."""
		a, b = (v / BIG for v in self.head_ab(P))
		side = smoothstep(0.1, 0.24, np.abs(P[:, 0])) * (_len(P - self.hp(0, 1.7, 0)) < 2.8)
		u = np.clip((a - 1.8) / 0.85, 0, 1)
		mid, half = 0.12 - 0.2 * u, 0.36 - 0.17 * u
		return side * smoothstep(1.8, 1.92, a) * smoothstep(2.75, 2.45, a) * smoothstep(1.15, 0.65, np.abs(b - mid) / half)

	def socket(self, P):
		"""How far a point lies from the middle of the eye, in side view, for the deep round socket."""
		a, b = (v / BIG for v in self.head_ab(P))
		return np.where((np.abs(P[:, 0]) > 0.43) & (_len(P - self.hp(0, 1.4, 0)) < 2.6), np.hypot(a - 1.2, (b - 0.32) * 1.08), 9.0)

	def nostril(self, P):
		"""A drop: round in front, running out to a point behind and above."""
		x, a0, b0, ra, rb, turn = self.NOSTRILS
		a, b = self.head_ab(P)
		c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
		u, v = ((a - a0) * c + (b - b0) * s) / ra, ((b - b0) * c - (a - a0) * s) / rb
		return np.where(np.abs(np.abs(P[:, 0]) - x) < 0.36, np.hypot(u, v / (0.62 + 0.38 * np.clip(u, -1, 1))), 9.0)

	def shape(self):
		self.hind_leg((1.66, 0.96), 0.92, (0.74, 0.46), (0.46, 0.43), flat=0.72, k=0.42, lean=0.15)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The big tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.72, -1.2, 5.75), (0.62, 1.6, 0.98), rot_x(8)), 0.6, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.12, 3.92), (0.52, 0.48, 0.66), rot_x(-15)), 0.35, w, "leg")
			self.add("heel" + s, ell((x, -0.6, 2.0), (0.34, 0.36, 0.46)), 0.2, w, "leg")
			# The small inner toe, off the ground.
			hock = const_w(**{f"LegB{s}_Hock": 1.0})
			a, b = np.array([x - sx * 0.22, -0.02, 0.98]), np.array([x - sx * 0.44, 0.0, 0.62])
			self.add("dew" + s, cone(a, b, 0.17, 0.115), 0.08, hock, "foot", 0.03)
			self.claw("dewclaw" + s, b + (0, 0.02, -0.04), (-sx * 0.35, 0.35, -0.6), 0.27, 0.085, f"LegB{s}_Hock", droop=0.2)
			a = self.arm_w(s)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.06, 0.02), (0.27, 0.3, 0.31)), 0.15, a, "arm")
			self.add("shoulder" + s, ell((sx * 0.98, 4.4, 5.8), (0.5, 0.72, 1.05), rot_x(20)), 0.45, a, "torso", 0.2)
		# The low ridge over the spines of the back.
		T = self.trunk
		tops = [T.point(i) for i in np.linspace(2.0, 11.0, 18)]
		ups = [float(T.radii(np.array([T.length(i)]))[0, 1]) for i in np.linspace(2.0, 11.0, 18)]
		self.add("spines", tube([(0, y, z + u + 0.08) for (_, y, z), u in zip(tops, ups)], [0.03, 0.05, 0.08, 0.11, 0.14, *[0.16] * 10, 0.14, 0.1, 0.04], 48), 0.14, self.axis_w, "torso")
		self.toes("B", [(-27, 1.2), (0, 1.55), (27, 1.24)], (0.39, 0.235), k=0.08, claw=(0.56, 0.18), pad=(0.54, 0.6, 0.32))
		self.arm_parts((0.52, 0.33), (0.34, 0.23), k=0.3)
		self.hands()
		self.add("skull", self.loft(SKULL), 0.22, self.head_w, "head")
		# The brow: a shelf over the eye with rough horns that point up and back, the bar of bone in front of the eye and the one
		# behind it. Between them the eye lies deep.
		for name, p, q, r1, r2 in (("horn1", (0.43, 1.32, 0.58), (0.41, 1.02, 1.0), 0.2, 0.05), ("horn2", (0.42, 1.7, 0.48), (0.4, 1.46, 0.84), 0.17, 0.045),
			("horn3", (0.32, 2.12, 0.46), (0.32, 1.86, 0.76), 0.15, 0.04), ("horn0", (0.47, 0.9, 0.58), (0.47, 0.72, 0.8), 0.13, 0.04)):
			self.head_cone(name, p, q, r1, r2, 0.06, pair=True)
		self.head_cone("brow", (0.5, 1.6, 0.46), (0.54, 0.88, 0.57), 0.14, 0.15, 0.05, pair=True)
		self.head_cone("lacrimal", (0.49, 1.66, 0.44), (0.45, 1.72, 0.0), 0.11, 0.1, 0.09, pair=True)
		self.head_cone("postorbital", (0.51, 0.8, 0.5), (0.47, 0.78, -0.02), 0.11, 0.12, 0.1, pair=True)
		# The rough ridge: a low, uneven crest along the edge of the snout's roof, on either side.
		for sx in (-1, 1):
			line = [self.hp(sx * x * BIG, a * BIG, b * BIG) for x, a, b in ((0.3, 2.05, 0.52), (0.27, 2.25, 0.5), (0.25, 2.45, 0.44), (0.23, 2.75, 0.33), (0.2, 3.02, 0.2))]
			self.add("ridge", tube(line, [0.1, 0.14, 0.12, 0.1, 0.05], 36), 0.045, self.head_w, "head")
		# The jaw's muscle bulges behind the eye and at the corner of the mouth.
		self.head("temple", (0.37, 0.28, 0.02), (0.22, 0.26, 0.38), 0.15, rot=10, pair=True)
		self.head("cheek", (0.4, 0.5, -0.42), (0.24, 0.46, 0.22), 0.1, pair=True)
		self.head("muscle", (0.4, 0.8, -0.9), (0.2, 0.68, 0.25), 0.1, "jaw", rot=4, pair=True)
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
				self.claw(f"handclaw{s}{i}", b * m, (d + (-0.1, 0, 0)) * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=1.0)

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.25)[0]
		if len(m):
			d[m] += 0.3 * self.hollows(P[m]) + 0.17 * smoothstep(0.4, 0.2, self.socket(P[m]))
		return d

	def extras(self):
		"""The teeth of the painting: in the front half of the mouth alone, slender and very sharp, long and short ones by turns, set
		a little unevenly and leaning back. Shut, the upper ones hang over the narrower lower jaw."""
		places = np.array([0.44, 0.482, 0.522, 0.565, 0.603, 0.64, 0.688, 0.725, 0.782, 0.83, 0.88, 0.927, 0.965])
		highs = 1.25 * np.array([0.11, 0.15, 0.17, 0.16, 0.18, 0.26, 0.16, 0.25, 0.27, 0.18, 0.16, 0.27, 0.21])
		first = len(self.pieces)
		high = lambda q: float(np.interp(q, places, highs))
		self.teeth(True, places, high, lambda q: 0.036 + 0.085 * high(q), inset=0.0, lean=0.42, n=5)
		self.teeth(False, places[::1] - 0.02, lambda q: 0.6 * high(q + 0.02), 0.04, inset=0.11, lean=0.3, n=4)
		for p in self.pieces[first:]:  # drawn out to needle points
			n = 5 if p["name"] == "toothU" else 4
			for i, share in ((1, 0.88), (2, 0.62)):
				ring = p["V"][i * n:(i + 1) * n]
				p["V"][i * n:(i + 1) * n] = ring.mean(0) + (ring - ring.mean(0)) * share
		self.tongue(1.3, 3.05, 0.15)
		# One row of single spikes along the middle, from behind the head to the tail: high on the neck and over the shoulders.
		T, s = self.trunk, 1.2
		C = lambda s: np.array([0, np.interp(s, T.L, T.C[:, 0]), np.interp(s, T.L, T.C[:, 1])])
		self.quills()
		k = 0
		while s < T.L[-1] - 0.9:
			y = C(s)[1]
			tall = float(np.interp(y, [-14, -9, -3, 1, 3.5, 5, 6.6, 8], [0.18, 0.4, 0.56, 0.74, 0.88, 0.78, 0.74, 0.4]))
			way = unit(C(s + 0.05) - C(s - 0.05))  # towards the head
			up = unit(np.cross((1.0, 0, 0), way))
			root = C(s)
			lo, hi = 0.0, 3.0  # the skin over this place
			for _ in range(24):
				m = (lo + hi) / 2
				lo, hi = (m, hi) if self.sdf((root + up * m)[None])[0] < 0 else (lo, m)
			root = root + up * (lo - 0.1)
			pts = [root + up * (tall + 0.1) * t - way * 0.4 * tall * t * t for t in (0, 0.35, 0.72, 1)]
			w = 0.34 * tall + 0.03
			self.spike(f"spike{k}", pts, (w, 0.62 * w, 0.27 * w), "Hips", self.spike_paint, 6, ((1.0, 0, 0), 0.42), 0.8)
			on = self.axis_w(root[None])
			best = sorted(((b, float(v[0])) for b, v in on.items() if v[0] > 0.02), key=lambda e: -e[1])[:4]
			all_ = sum(v for _, v in best)
			self.pieces[-1]["each"] = [{b: v / all_ for b, v in best}] * len(self.pieces[-1]["V"])
			s, k = s + 0.62 + 0.95 * tall, k + 1

	def quills(self):
		"""One row of pale spikes under the throat, pointing down and back."""
		for k, (y, tall) in enumerate(((6.75, 0.24), (7.02, 0.28), (7.29, 0.3), (7.56, 0.36), (7.83, 0.36), (8.1, 0.34), (8.37, 0.28))):
			lo, hi = 0.0, 3.2  # down from the middle of the neck to the skin
			mid = np.array([0, y, float(np.interp(y, self.trunk.C[:, 0], self.trunk.C[:, 1]))])
			for _ in range(24):
				m = (lo + hi) / 2
				lo, hi = (m, hi) if self.sdf((mid - (0, 0, m))[None])[0] < 0 else (lo, m)
			root = mid - (0, 0, lo - 0.07)
			way = unit((0, -0.55, -1.0))
			pts = [root + way * (tall + 0.07) * t + np.array([0, -0.12, 0]) * tall * t * t for t in (0, 0.35, 0.7, 1)]
			self.spike(f"spikeq{k}", pts, (0.06, 0.042, 0.02), "Hips", self.quill_paint, 5, None, 0.8)
			best = sorted(((b, float(v[0])) for b, v in self.axis_w(root[None]).items() if v[0] > 0.02), key=lambda e: -e[1])[:4]
			total = sum(v for _, v in best)
			self.pieces[-1]["each"] = [{b: v / total for b, v in best}] * len(self.pieces[-1]["V"])

	def quill_paint(self, P, N, C):
		return np.tile(mix(C["belly"][None], np.ones((1, 3)), 0.25)[0], (len(P), 1))

	def spike_paint(self, P, N, C):
		return np.tile(mix(C["back"][None], C["dark"][None], 0.45)[0], (len(P), 1)) * (0.9 + 0.35 * smoothstep(-0.2, 0.8, N[:, 2]))[:, None]

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""The long claws of the feet hang less, so their points clear the ground when a foot swings."""
		super().claw(name, at, out, long, r, bone, 0.18 if name.startswith("clawB") else droop, n)

	def self_check(self, clips=None, every=1):
		"""The base's checks. A spike reported inside the body is looked at again: the base goes by the side of the nearest
		face, which can be the wrong side beside a fold of the skin. Here a line from each point is followed out through the skin."""
		bad = super().self_check(clips, every)
		skin = [tuple(p.vertices) for p in self.ob.data.polygons if all(self.kind[i] == Z.BODY for i in p.vertices)]
		kept = []
		for b in bad:
			m = re.match(r"(\w+): (spike\d+) is [\d.]+ inside the body at frame \d+ \(\d+ frames, also ([\w, ]+)\)", b)
			names = m and m[3].split(", ")
			if not m or not all(n.startswith("spike") for n in names):
				kept.append(b)
				continue
			ks = {k: p for k, p in enumerate(self.pieces) if p["name"] in names}
			deep = 0
			for f in range(0, self.CLIPS[m[1]] + 1, every):
				V = self.pose_verts(m[1], f)
				tree = BVHTree.FromPolygons(V.tolist(), skin)
				for k in ks:
					idx = np.nonzero(self.kind == PIECE + k)[0]
					tip = V[idx[-1]]
					inside = 0
					for way in ((0.31, 0.2, 0.93), (-0.4, 0.1, 0.9), (0.05, -0.3, 0.95)):
						at, hits = Vector(tip), 0
						while hits < 50:
							at = tree.ray_cast(at, Vector(way))[0]
							if at is None:
								break
							at, hits = at + Vector(way) * 1e-4, hits + 1
						inside += hits % 2
					deep += inside >= 2
			if deep:
				kept.append(b + f" (its point is really inside, {deep} times)")
			else:
				print(f"  {m[1]}: {', '.join(names)} stand clear of the body after all", flush=True)
		return kept

	def build_mesh(self):
		ob = super().build_mesh()
		for k, p in enumerate(self.pieces):
			if "each" in p:  # a spike bends with the back, it isn't fixed to one bone
				at = np.nonzero(self.kind == PIECE + k)[0]
				self.fixed.update((int(i), w) for i, w in zip(at, p["each"]))
		return ob

	def detail(self, P):
		"""Hands, feet and the neck keep more of their triangles too."""
		hand = _len((P - (WRIST + 0.3 * HAND) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)))
		k = np.minimum(super().detail(P), 0.12 + 0.88 * smoothstep(0.95, 1.3, hand))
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

	def hide(self, P, N, region, C, col):
		"""The base's hide with fine scales on the face that pass over into the larger ones of the neck. A net can't change its
		size from point to point without tearing, so two nets are laid down and one fades into the other."""
		def f():
			U, A, share = self.lie(P, region)
			a, _ = self.head_ab(P)
			face = np.where(np.isin(region, ["head", "jaw"]), smoothstep(-0.1, 0.5, a), 0)
			limb = np.where(np.isin(region, ["foot", "arm"]), 0.8, 1.0) * self.SCALE
			lay = lambda m, size: dino_skin.hide(P[m], N[m], U[m], A[m], size, self.WRINKLES * share[m], np.full(m.sum(), self.RINGS / self.HIP))
			out = [np.zeros(len(P)) for _ in range(5)]
			for m, size, k in ((face < 1, limb, 1 - face), (face > 0, np.full(len(P), 0.62 * self.SCALE), face)):
				if m.any():
					for o, v in zip(out, lay(m, size[m])):
						o[m] += k[m] * v
			return tuple(out)
		self.once("scales", P, f)
		return super().hide(P, N, region, C, col)

	# -- colours --
	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			on = np.where(a > 0.9, head, smoothstep(-0.7, 0.9, a) * smoothstep(3.0, 2.3, _len(P - self.hp(0, 1.6, 0))))
			h = mix(h[:, None], ((b + 0.1) / 0.8)[:, None], on)[:, 0]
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
		mask = np.maximum(smoothstep(0.55, 1.0, h + 0.3 * wild), blob(np.stack([a, b, 0 * a], 1), (1.2 * BIG, 0.45 * BIG, 0), (0.5, 0.3, 1), 0.5)) * head
		col = mix(col, C["band"] if light else C["back"], 0.75 * mask)
		col = col * (1 - 0.34 * self.once("hollows", P, lambda: self.hollows(P)) * head)[:, None]
		# The socket: deep shade round the eye, with folds of skin that run round it under the lid.
		far = self.socket(P)
		col = mix(col, C["dark"], 0.72 * smoothstep(0.42, 0.24, far) * head)
		for ring in (0.25, 0.335):
			col = col * (1 + 0.5 * np.exp(-((far - ring) / 0.017) ** 2) * smoothstep(0.42, 0.2, b / BIG) * head)[:, None]
		# Shade in the creases that set off the jaw and the muscles of the neck.
		for (line, _, _, _), dark in zip(self.FOLDS[1:6], (0.3, 0.3, 0.42, 0.5, 0.4)):
			pts = np.array(smooth_path([(0, *q) for q in line], 14))[:, 1:]
			near = np.min(np.stack([_len(P[:, 1:] - (p + np.clip(((P[:, 1:] - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)[:, None] * (q - p))) for p, q in zip(pts, pts[1:])]), 0)
			col = col * (1 - dark * np.exp(-(near / 0.075) ** 2) * smoothstep(0.25, 0.45, np.abs(P[:, 0])))[:, None]
		return col * (1 + 0.32 * wob + 0.26 * wild)[:, None]


if __name__ == "__main__":
	main(Giganotosaurus)
