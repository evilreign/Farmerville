"""Farmerville Carnotaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/carnotaurus.py --preview     # options in zone6_common.py and dino_common.py

Carnotaurus sastrei, the horned runner, after recreations of the living animal: a deep heavy wedge of a head that goes over into a
neck as deep as itself, under a high arched nape; the profile slopes from the horns down to a blunt snout; two thick black horns, broad
at the root and sharp at the tip, right over a small hard eye; a mouth that runs back past the eye into a deep fold and always stands a
little open over uneven, yellowed teeth; a lower jaw that is slim in front and deep behind; folds down the pale throat. Tiny stubs of
arms without fingers, long muscular shins, a tail that is very thick at its root. Its real rows of larger scales are left out on purpose
(DINOSAUR_SKIN.md). About 19 studs long, 5 at the hips, 8.6 to the tips of the horns.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import SIDES, Trunk, _len, bands, blob, ell, fbm, main, mix, noise3, rgb, rot_x, seg_t, smoothstep, two_legs, unit  # noqa: E402
import zone6_common as Z  # noqa: E402
from w2z8_common import MeatEater  # noqa: E402

HEAD_AT, TILT = (6.0, 7.2), 6.0


def head_point(x, a, b):
	"""Head coordinates to studs, before the class is set up."""
	t = np.radians(TILT)
	return (x, HEAD_AT[0] + a * np.cos(t) + b * np.sin(t), HEAD_AT[1] - a * np.sin(t) + b * np.cos(t))


class Carnotaurus(MeatEater):
	SPECIES = "Carnotaurus"
	VARIANTS = ["Red", "Orange", "Brown", "Ash"]
	SPINE = [(-10.6, 5.2, 0.06, 0.06, 0.06), (-8.6, 5.06, 0.22, 0.22, 0.25), (-6.5, 5.03, 0.47, 0.43, 0.52), (-4.4, 5.06, 0.8, 0.66, 0.86),
		(-2.5, 5.1, 1.08, 0.86, 1.18), (-1.0, 5.15, 1.16, 0.95, 1.34), (0.4, 5.2, 1.1, 0.95, 1.4), (1.7, 5.2, 1.15, 0.92, 1.6),
		(2.9, 5.3, 1.12, 0.95, 1.62), (3.9, 5.6, 1.08, 1.05, 1.55), (4.65, 5.96, 1.0, 1.22, 1.5), (5.2, 6.36, 0.94, 1.36, 1.44),
		(5.75, 6.72, 0.88, 1.36, 1.38), (6.45, 7.0, 0.72, 1.12, 0.9)]
	TAIL_CUTS = (5.0, 4.1, 3.2, 2.3, 1.3)
	FORE_CUTS = (6.4, 7.5, 8.6, 9.5, 10.4, 11.3, 12.4)
	RIBS = (7.0, 9.0)
	HIND = dict(x=0.86, top=(0.0, 4.95), knee=(1.1, 3.4), ankle=(-0.6, 1.55), ball=(0.2, 0.36), ground=0.62, toe=0.45, soft=(0.32, 0.2, 0.13, 0.09))
	ARM = dict(top=(0.98, 3.5, 4.72), joint=(1.2, 3.04, 4.12), foot=(1.28, 2.78, 3.96), tip=(1.33, 2.46, 3.84), soft=0.07)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 2.76
	CLOSE = True
	LIP = [(0.3, 0.0), (0.5, -0.13), (0.75, -0.24), (1.08, -0.31), (1.4, -0.48), (1.72, -0.655), (2.02, -0.61), (2.28, -0.52), (2.55, -0.6), (2.95, -0.6)]
	JAW_AT = (-0.12, -0.05)
	MOUTH_DEPTH, MOUTH_INSET = (0.24, 0.15), 0.26
	CHEEK, GAPE = 0.5, 33
	AJAR = 8  # degrees the jaw hangs open at rest
	NOSTRILS = (0.33, 2.5, 0.0, 0.075, 0.045, 60)
	EYE = dict(r=0.115, sink=0.42, origin=head_point(0.05, 1.62, 0.33), aim=(1, 0.1, 0.0), gaze=(0.84, 0.54, -0.05))
	PUPIL, SLIT, IRIS = 34, 0.6, 60
	SCOWL = 13  # degrees by which the lids slant down to the front
	EYE_UV = (4.6, 3.4)
	LID = dict(open=25, low=-38, close=19, low_close=24, angry=8)
	NECK = dict(at=(0, 4.95, 6.4), axis=(0, 0.7, 0.72), reach=1.8)
	HEAD_LOOK = (0, -0.3, -0.3, 3.7)
	VOXEL = 0.05
	LO, HI = (-2.1, -10.9, -0.1), (2.1, 9.2, 9.3)
	SIZE = ((2.6, 3.8), (18.2, 19.8), (8.0, 9.2))
	TOE, HEEL, SOLE = 1.05, -0.4, 1.15
	SNOUT_Y, SNOUT_MAX = 7.9, 0.4
	MEAL = 0.2
	SCALE, HEAD_SCALE = 0.05, 0.056
	TRIS, MAX_TRIS = 4500, 9500
	FACE_DETAIL = 0.14
	FOLD_TAIL = 0.95
	GAIT = two_legs(4.95, walk=(30, 0.62, 0.7, 0.1), run=(15, 0.36, 0.86, 0.17), flee=(12, 0.3, 0.95, 0.2), track=0.09)
	M = dict(look=18,
		run=dict(pitch=-6, neck=-14, lift=2),
		flee=dict(pitch=-9, neck=-22, lift=2),
		graze=dict(hips=-34, chest=-8, neck=-46, head=26, crouch=0.14, up=0.14))
	COATS = {
		"Red": dict(hide=rgb(126, 47, 34), back=rgb(74, 30, 26), band=rgb(38, 28, 28), belly=rgb(180, 148, 126), snout=rgb(96, 60, 52), leg=rgb(92, 42, 34),
			dark=rgb(28, 18, 17), lid=rgb(110, 54, 42), iris=rgb(206, 116, 38), claw=rgb(44, 38, 36), horn=rgb(84, 69, 60)),
		"Orange": dict(hide=rgb(178, 98, 44), back=rgb(54, 40, 34), band=rgb(34, 28, 26), belly=rgb(196, 160, 118), snout=rgb(62, 48, 42), leg=rgb(58, 44, 37),
			dark=rgb(22, 17, 15), lid=rgb(92, 62, 42), iris=rgb(222, 150, 44), claw=rgb(42, 37, 35), horn=rgb(76, 63, 55)),
		"Brown": dict(hide=rgb(134, 88, 54), back=rgb(74, 46, 30), band=rgb(56, 35, 25), belly=rgb(196, 164, 124), snout=rgb(98, 66, 46), leg=rgb(88, 57, 38),
			dark=rgb(34, 23, 17), lid=rgb(118, 78, 50), iris=rgb(196, 122, 42), claw=rgb(54, 44, 38), horn=rgb(94, 76, 62)),
		"Ash": dict(hide=rgb(136, 131, 124), back=rgb(74, 72, 72), band=rgb(54, 53, 55), belly=rgb(196, 189, 176), snout=rgb(98, 94, 90), leg=rgb(92, 88, 84),
			dark=rgb(32, 31, 32), lid=rgb(114, 108, 102), iris=rgb(204, 128, 44), claw=rgb(48, 45, 44), horn=rgb(84, 78, 74)),
	}
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(4.3, 7.1), (4.0, 6.3), (3.95, 5.4), (4.3, 4.7)], 0.07, 0.1, 1),  # foot of the neck
		([(3.0, 6.0), (2.65, 5.3), (2.6, 4.6)], 0.05, 0.1, 1),  # behind the shoulder
		([(1.2, 5.6), (1.6, 4.9), (1.65, 4.3), (1.3, 3.8)], 0.05, 0.11, -1),  # in front of the thigh
		([(-0.2, 3.25), (0.5, 3.02), (1.35, 3.0)], 0.026, 0.08, 1),  # knee
		([(-1.05, 2.0), (-0.5, 1.85), (0.1, 1.95)], 0.03, 0.06, 1),  # ankle
	]
	FOLDS += [([head_point(0, a, b)[1:] for a, b in pts], depth, wide, side) for pts, depth, wide, side in (
		([(1.42, 0.2), (1.62, 0.14), (1.84, 0.22)], 0.035, 0.035, 1),  # bag under the eye
		([(1.3, 0.12), (1.55, 0.03), (1.8, 0.06)], 0.025, 0.035, 1),
		([(0.42, 0.16), (0.2, 0.12), (0.1, -0.08), (0.16, -0.36), (0.45, -0.62), (0.9, -0.76)], 0.09, 0.05, 1),  # round the corner of the mouth and under the lip's band
		([(0.1, 0.5), (-0.1, 0.1), (-0.12, -0.4), (0.15, -0.95)], 0.085, 0.08, 1),  # and down the throat, one behind the other
		([(-0.22, 0.4), (-0.4, -0.05), (-0.42, -0.6), (-0.15, -1.15)], 0.08, 0.075, 1),
		([(-0.55, 0.2), (-0.74, -0.3), (-0.74, -0.85), (-0.5, -1.35)], 0.075, 0.08, 1),
		([(-0.95, 0.0), (-1.12, -0.5), (-1.1, -1.05), (-0.9, -1.5)], 0.065, 0.08, 1))]
	# The skull and the jaw as lofts along the head: (a, b, half width, up, down, squareness).
	SKULL = [(-0.75, -0.1, 0.72, 1.0, 0.9), (-0.3, 0.0, 0.76, 1.08, 0.92), (0.2, 0.0, 0.77, 1.12, 0.86, 2.2), (0.7, 0.0, 0.7, 1.06, 0.72, 2.3), (1.2, 0.0, 0.6, 0.94, 0.62, 2.5),
		(1.65, 0.0, 0.52, 0.78, 0.67, 2.7), (2.0, 0.0, 0.47, 0.66, 0.7, 2.8), (2.3, 0.0, 0.43, 0.54, 0.69, 2.8), (2.52, 0.0, 0.39, 0.38, 0.68, 2.7),
		(2.68, 0.0, 0.33, 0.17, 0.67, 2.5), (2.77, 0.0, 0.22, 0.0, 0.62, 2.3)]
	JAW = [(-0.4, -0.45, 0.68, 0.3, 0.75), (0.3, -0.5, 0.68, 0.4, 0.72, 2.2), (0.9, -0.6, 0.57, 0.26, 0.5, 2.3), (1.5, -0.66, 0.44, 0.18, 0.36, 2.5),
		(2.05, -0.7, 0.375, 0.16, 0.25, 2.5), (2.4, -0.69, 0.345, 0.14, 0.22, 2.5), (2.6, -0.69, 0.29, 0.13, 0.19, 2.4), (2.71, -0.68, 0.19, 0.1, 0.12, 2.2)]
	HORN = [(0.3, 1.66, 0.52), (0.47, 1.66, 0.74), (0.62, 1.66, 0.9), (0.76, 1.66, 1.04), (0.87, 1.67, 1.17), (0.945, 1.69, 1.29), (0.98, 1.71, 1.4)]  # the right one: x, a, b
	HORN_R = (0.32, 0.292, 0.24, 0.175, 0.112, 0.055)
	# Relief of the skull under the skin, side view: ([(a, b), ...], width, height), + stands out, - is hollow. Laid on the flanks only.
	BAND = [(0.4, -0.1), (0.62, -0.32), (0.95, -0.48), (1.35, -0.62)]  # the thick lip and jaw muscle under the back of the mouth
	RELIEF = [
		([(1.5, 0.56), (1.85, 0.46), (2.2, 0.26), (2.42, 0.1)], 0.085, 0.075),  # ridge from the horn to the snout
		([(1.25, 0.5), (1.5, 0.53), (1.8, 0.47)], 0.07, 0.05),  # brow right over the eye
		([(1.3, 0.3), (1.62, 0.33)], 0.12, -0.07),  # socket
		([(1.88, 0.16), (2.12, 0.0)], 0.17, -0.1),  # the broad hollow in front of the eye
		([(2.0, -0.22), (1.6, -0.08), (1.15, 0.0), (0.75, 0.16)], 0.11, 0.085),  # cheekbone
		([(0.9, 0.52), (1.1, 0.42)], 0.16, -0.06),  # temple
		(BAND, 0.09, 0.09),
		([(0.1, 0.45), (-0.05, 0.0), (0.0, -0.45), (0.2, -0.8)], 0.14, 0.07),  # jaw muscle
		([(1.05, -0.22), (1.6, -0.42), (2.2, -0.42)], 0.09, 0.03),  # upper lip
		([(1.3, -0.86), (1.8, -0.82)], 0.09, -0.03),
	]

	# -- shape --
	def parts(self):
		"""Trunk and thigh share the skin over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.24, "thighL": 0.34, "thighR": 0.34, "hamL": 0.3, "hamR": 0.3, "skull": 0.24, "jaw": 0.24, "throat": 0.3}.get(p.name, p.tau)
		return out

	def loft(self, name, stations, k, region):
		"""A part of the head lofted along it."""
		T = Trunk(stations, 60)

		def f(P):
			a, b = self.head_ab(P)
			return T(np.stack([P[:, 0], a, b], 1))
		self.add(name, f, k, self.head_w, region)

	def shape(self):
		H = self.HIND
		self.hind_leg((1.12, 0.68), 0.66, (0.52, 0.32), (0.32, 0.29), flat=0.66, k=0.34, lean=0.12)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The great tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.68, -1.15, 4.6), (0.56, 1.35, 0.85), rot_x(8)), 0.5, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.1, 3.36), (0.37, 0.36, 0.52), rot_x(-20)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.66, 1.6), (0.24, 0.26, 0.32)), 0.15, w, "leg")
			self.add("shoulder" + s, ell((sx * 0.72, 3.45, 5.0), (0.42, 0.55, 0.75), rot_x(18)), 0.35, self.arm_w(s), "torso", 0.15)
		self.heavy_foot([(-26, 0.8), (0, 1.1), (26, 0.82)], (0.28, 0.185), (0.31, 0.135), (0.38, 0.46, 0.26), inner=(0.95, 0.2, 0.1, (0.18, 0.07)))
		self.arm_parts((0.34, 0.21), (0.2, 0.155), k=0.2)
		self.mitt((0.13, 0.155, 0.2), (0.13, 0.036))
		self.loft("skull", self.SKULL, 0.35, "head")
		self.head_cone("collar", (0.22, 1.66, 0.46), (0.36, 1.66, 0.64), 0.33, 0.31, 0.16, pair=True)
		self.loft("jaw", self.JAW, 0.12, "jaw")
		self.head("throat", (0, 0.1, -0.86), (0.6, 0.95, 0.42), 0.4, "jaw", rot=12)

	def relief(self, P):
		"""Height of the skull's relief at points of the head, in studs."""
		a, b = self.head_ab(P)
		q, out = np.stack([a, b], 1), np.zeros(len(P))
		for pts, wide, high in self.RELIEF:
			C = np.array(pts, float)
			d = np.min([_len(q - u - seg_t(q, u, v)[:, None] * (v - u)) for u, v in zip(C, C[1:])], 0)
			out += high * np.exp(-(d / wide) ** 2)
		return out * smoothstep(0.12, 0.3, np.abs(P[:, 0]))

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.3) & (_len(P - self.hp(0, 1.3, 0.1)) < 1.7))[0]
		if len(m):
			d[m] = d[m] - self.relief(P[m]) * smoothstep(0.3, 0.15, np.abs(d[m]))
		return d

	def mitt(self, palm, claw):
		"""Both hands: a rounded stub at the end of ARM, no fingers, only three tiny claws (length, radius) close together on its end.
		palm: radii (thickness, across, along)."""
		at, tip = np.array(self.ARM["foot"], float), np.array(self.ARM["tip"], float)
		d = unit(tip - at)
		up = np.array([0, 0.35, -1.0])
		up = unit(up - (up @ d) * d)
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(up, d), up, d], 1) * m[:, None]
			self.add("mitt" + s, ell((at + 0.5 * palm[2] * d) * m, palm, R), 0.6 * palm[0], w, "arm")
			for i, off in enumerate((0.07, 0.0, -0.07)):
				q = unit(d + 1.6 * off * up)
				super().claw(f"handclaw{s}{i}", (at + 1.36 * palm[2] * d + off * up) * m, q * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=0.4)

	def make_eye(self, sx):
		"""The base's, turned about its line of sight: the lids slant down to the front."""
		e = super().make_eye(sx)
		ahead = unit(np.array([-sx * 0.6, 1.0, 0.0]) - (np.array([-sx * 0.6, 1.0, 0.0]) @ e["f"]) * e["f"])
		t = np.radians(self.SCOWL)
		u = unit(np.cos(t) * e["u"] + np.sin(t) * ahead)
		return dict(e, u=u, s=np.cross(e["f"], u))

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""A runner's flatter claws."""
		super().claw(name, at, out, long, r, bone, min(droop, 0.26), n)

	def extras(self):
		pts = [self.hp(*p) for p in self.HORN]
		root, tip = pts[0], pts[-1]
		for s, sx in SIDES.items():
			def paint(P, N, C):
				"""Smooth dark sheath: grain along it, worn paler to the tip, darkest at the root."""
				Q = P * (sx, 1, 1)
				t = seg_t(Q, root, tip)
				off = Q - root - t[:, None] * (tip - root)
				turn = np.arctan2(off @ self.FWD, off @ np.cross(self.FWD, unit(tip - root)))
				# Streaks all round, a coarse and a fine set, that run out along the horn.
				way = np.stack([np.cos(turn), np.sin(turn)], 1)
				streak = sum(k * (noise3(np.column_stack([way * f, 2.5 * t]) + 40 + f) - 0.5) for f, k in ((4.5, 0.6), (11, 0.5)))
				c = mix(np.tile(C["horn"] * 0.62, (len(P), 1)), np.minimum(C["horn"] * (1.2, 1.17, 1.12), 1), smoothstep(0.35, 1.0, t + 0.25 * streak))
				edge = smoothstep(0.045, 0.0, self.sdf(P))  # where it comes out of the skin
				return c * ((0.92 + 0.16 * smoothstep(-0.2, 0.9, N[:, 2]) + 0.75 * streak) * (1 - 0.6 * edge))[:, None]
			self.spike("horn" + s, np.array(pts) * (sx, 1, 1), self.HORN_R, "Head", paint, 14, uv=3.2)
		for up, row in ((True, self.UPPER), (False, self.LOWER)):
			for i, (q, h, w) in enumerate(row):
				for sx in (-1, 1):
					self.fang(up, q + 0.006 * sx * np.sin(7 * i + up), h * (1 + 0.1 * sx * np.sin(5 * i + 1)), w, sx, 0.16 + 0.12 * np.sin(4 * i))
		self.tongue(1.0, 2.15, 0.17)

	# Teeth: (place along the lip from the corner to the middle of the snout, length, radius).
	UPPER = [(0.42, 0.06, 0.026), (0.485, 0.1, 0.032), (0.535, 0.08, 0.03), (0.59, 0.16, 0.038), (0.64, 0.11, 0.034), (0.69, 0.18, 0.04), (0.745, 0.12, 0.035),
		(0.79, 0.09, 0.032), (0.84, 0.14, 0.036), (0.89, 0.1, 0.033), (0.935, 0.13, 0.034), (0.98, 0.09, 0.03)]
	LOWER = [(0.44, 0.08, 0.028), (0.505, 0.12, 0.033), (0.57, 0.09, 0.031), (0.635, 0.15, 0.036), (0.7, 0.11, 0.033), (0.765, 0.16, 0.037),
		(0.83, 0.11, 0.033), (0.89, 0.15, 0.035), (0.95, 0.11, 0.032)]

	def fang(self, upper, q, h, r, sx, lean):
		"""A tooth `h` studs long. An upper one grows out of the lip's inner side and hangs down in front of the lower jaw, close
		to its skin; a lower one stands behind the upper lip."""
		p, into = self.rim_at(q, sx)
		up = -1.0 if upper else 1.0
		pts = []
		for t in (-0.3, 0.0, 0.45, 0.78, 1.0):
			at = p + self.UP * up * t * h - self.FWD * lean * h * max(t, 0) ** 2 + into * ((0.95 * r if t < 0 else 0.1 * r) if upper else 0.1)
			if upper and t > 0:
				line = at - np.linspace(-1.5 * r, 0.3, 96)[:, None] * into
				free = np.nonzero(self.sdf(line) > r * (0.45 if t < 1 else 0.2))[0]
				at = line[free[0]] if len(free) else at
			pts.append(at)
		pts = np.array(pts)

		def paint(P, N, C):
			t = np.clip(up * ((P - pts[1]) @ self.UP) / h, -0.4, 1)
			c = mix(np.tile(rgb(146, 114, 70), (len(P), 1)), rgb(226, 206, 164), smoothstep(-0.05, 0.5, t))
			return c * (0.88 + 0.2 * fbm(P * (1, 1, 0.25), 9, 2, 5))[:, None]
		self.spike("toothU" if upper else "toothL", pts, (r, r * 1.05, r * 0.78, r * 0.42), "Head" if upper else "Jaw", paint, 4, uv=0.8)

	def detail(self, P):
		"""Hands, feet, ankles and the neck keep more of their triangles too."""
		k = super().detail(P)
		hand = _len(P - np.array([1.3, 2.65, 3.92]) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1))
		k = np.minimum(k, 0.45 + 0.55 * smoothstep(0.35, 0.6, hand))
		k = np.minimum(k, 1 - 0.5 * smoothstep(4.3, 5.0, P[:, 1]) * smoothstep(5.0, 5.8, P[:, 2]))
		a, b = self.head_ab(P)
		for p0, b0, reach in ((1.62, 0.36, 0.42), (0.35, -0.05, 0.4), (2.6, -0.45, 0.4)):  # eye, corner of the mouth, tip of the snout
			k = np.minimum(k, 0.07 + 0.93 * smoothstep(0.6, 1.3, np.hypot(a - p0, b - b0) / reach))
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.4, 0.8, P[:, 2]))

	def unwrap(self, ob):
		"""The base's, but where a piece of skin is folded over in the texture (between arm and chest), its smaller triangles
		are cut loose, or they would show the colour of the other side."""
		super().unwrap(ob)
		me = ob.data
		skin = [p for p in me.polygons if len(p.vertices) == 3 and all(self.kind[i] == Z.BODY for i in p.vertices)]
		loops = np.array([list(p.loop_indices) for p in skin])
		n = len(me.loops)
		uv = np.empty(2 * n)
		me.uv_layers.active.data.foreach_get("uv", uv)
		uv = uv.reshape(-1, 2)
		cross = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
		loose = 0
		for turn in range(4):
			T = uv[loops]
			area = np.abs(cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
			gone = set()
			for i, c in enumerate(T.mean(1)):
				side = np.stack([cross(T[:, (k + 1) % 3] - T[:, k], c - T[:, k]) for k in range(3)], 1)
				for j in np.nonzero((side > 1e-9).all(1) | (side < -1e-9).all(1))[0]:
					if j != i and i not in gone and j not in gone:
						gone.add(i if area[i] < area[j] else int(j))
			if not gone:
				break
			for i in gone:
				uv[loops[i]] += (2 + turn, 2 * (loose % 40))
				loose += 1
		print(f"texture: {loose} folded triangles cut loose", flush=True)
		me.uv_layers.active.data.foreach_set("uv", uv.ravel())
		bpy.context.view_layer.objects.active = ob
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	def skin(self, ob, arm):
		"""The base's; then under the corner of the mouth the throat goes over from the neck to the jaw little by little (from
		trex.py), or the jaw tears a step into a throat as deep as this one."""
		super().skin(ob, arm)
		V = np.array([v.co[:] for v in ob.data.vertices])
		a, b = self.head_ab(V)
		W = np.zeros((len(V), len(ob.vertex_groups)))
		for i, v in enumerate(ob.data.vertices):
			for g in v.groups:
				W[i, g.group] = g.weight
		body = self.kind == Z.BODY
		free = body & (a > -1.3) & (a < 1.15) & (b - self.lip(a) < -0.3)
		E = np.array([e.vertices[:] for e in ob.data.edges])
		E = E[body[E].all(1)]
		deg = np.bincount(E.ravel(), minlength=len(V)).clip(1)[:, None]
		for _ in range(30):
			S = np.zeros_like(W)
			np.add.at(S, E[:, 0], W[E[:, 1]])
			np.add.at(S, E[:, 1], W[E[:, 0]])
			W[free] = 0.4 * W[free] + 0.6 * (S / deg)[free]
		for i in np.nonzero(free)[0]:
			w = np.where(W[i] >= np.sort(W[i])[-4], W[i], 0)
			w = np.where(w > 0.01, w, 0)
			w /= w.sum()
			for k, g in enumerate(ob.vertex_groups):
				if w[k] > 0:
					g.add([int(i)], float(w[k]), "REPLACE")
				else:
					g.remove([int(i)])

	# -- motion --
	def act(self, A, T, clip, t, f):
		A["Jaw"][0] = min(A["Jaw"][0], -self.AJAR - 0.5 * abs(A["Jaw"][0]) if clip != "Graze" else -3)  # never quite shut
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.4, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
			for s in SIDES:  # the stubs swing clear of the thighs
				A[f"LegF{s}_Upper"][0] += 26 * smoothstep(0, -20, A["Hips"][0])

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.head_ab(P)
		y, z = P[:, 1], P[:, 2]
		head = np.isin(region, ["head", "jaw"])
		on = smoothstep(0.1, 0.9, a) * head
		h = h * (1 - on) + (b / 0.95) * on
		limb = np.where(head, 0.0, smoothstep(0.0, 0.5, self.trunk(P)))
		wob = self.once("wob", P, lambda: fbm(P, 0.7, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.2, 4, 2) - 0.5)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		foot = smoothstep(2.6, 0.9, z + 0.9 * wob)
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], 0.85 * smoothstep(0.2, 0.95, h + 0.7 * wob + 0.4 * wild) * (1 - 0.7 * limb))
		# Broad dark bands over back, tail and thighs, uneven at their edges and thinning out down the flanks.
		q = s * self.trunk.L[-1] + 0.55 * (h - 0.5) * (1 - on) + 1.0 * wob + 0.35 * wild
		band = bands(q, 1.3, 0.46, 0.22) * smoothstep(-0.65, 0.15, h + 0.5 * wob + 0.3 * wild) * (1 - on)
		col = mix(col, C["band"], 0.86 * band * (1 - 0.35 * limb))
		low = smoothstep(-0.25, -0.9, h + 0.55 * wob + 0.25 * wild)
		col = mix(col, C["belly"], (0.85 - 0.3 * on) * low * (1 - limb) + 0.4 * inner * limb * (1 - foot))
		col = mix(col, C["leg"], 0.8 * foot * limb)
		# The head: a dark crown and snout, a dark streak from the eye to the cheek.
		col = mix(col, C["snout"], 0.8 * on * np.maximum(smoothstep(0.35, 0.95, h + 0.4 * wob + 0.4 * wild), smoothstep(2.1, 2.6, a + 0.3 * wild) * smoothstep(-0.65, -0.1, b)))
		at = np.stack([a, b], 1)
		streak = _len((at - (1.15, 0.25)) @ np.array([[0.8, 0.6], [0.6, -0.8]]) / (0.42, 0.13)) + 1.1 * wild + 0.6 * wob
		col = mix(col, C["band"], 0.5 * on * smoothstep(1.4, 0.4, streak))
		col = mix(col, C["horn"] * 0.7, 0.3 * self.collar(P))
		# The pale band of lip and muscle under the back of the mouth, and dark wrinkled skin round the eye.
		C0 = np.array(self.BAND, float)
		off = np.min([_len(at - u - seg_t(at, u, v)[:, None] * (v - u)) for u, v in zip(C0, C0[1:])], 0)
		col = mix(col, C["belly"], 0.5 * head * smoothstep(0.17, 0.05, off + 0.1 * wild))
		eye = np.minimum(*(_len(P - e["c"]) / e["r"] for e in self.eyes.values()))
		col = mix(col, C["dark"], 0.6 * head * smoothstep(3.4, 1.4, eye + 0.8 * wild))
		# Rubbed paler where the skull stands out, darker in its hollows.
		relief = self.once("relief", P, lambda: self.relief(P)) * head
		return col * (1 + 0.34 * wob + 0.26 * wild + np.clip(2.6 * relief, -0.3, 0.17))[:, None]

	def collar(self, P):
		"""1 on the skin round the root of a horn."""
		pts = np.array([self.hp(*p) for p in self.HORN[:3]])
		Q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		d = np.min([_len(Q - a - seg_t(Q, a, b)[:, None] * (b - a)) for a, b in zip(pts[1:], pts[2:])], 0)
		return smoothstep(0.38, 0.27, d)

	def scales(self, P, region):
		"""Larger on this big head than the base's, so that they still read from a few studs away."""
		return np.where(np.isin(region, ["head", "jaw"]), self.HEAD_SCALE, super().scales(P, region))


if __name__ == "__main__":
	main(Carnotaurus)
