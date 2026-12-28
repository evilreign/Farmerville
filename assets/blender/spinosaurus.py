"""Farmerville Spinosaurus aegyptiacus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/spinosaurus.py --preview     # options in zone6_common.py and dino_common.py

The river giant: a long, low, narrow crocodile-like head with a swollen, downturned snout tip and a notch behind it, small
nostrils far back, a low crest before the eyes, an S-shaped neck, a tall round sail from shoulders to hips, strong arms with
a big hooked thumb claw, short sturdy legs on four long toes and a deep flat tail with a soft fin. Walks on two legs.

Measured on Sereno et al. 2022 (flesh model, table 7; 2 studs = 1 m): 27 long, tail 13.2, head 3.1, neck 4.4, trunk 2.6
deep, sail 3.9 above it and 7 long, tail with fin 2.8 deep at its root and 1.9 at the middle, hips 4.5 high. Skull (rostra
of Dal Sasso 2005, Sales & Schultz 2017): upper snout 0.10 of the skull's length deep at the tip, 0.07 at the notch (14% from
the tip), 0.11 at 26%, 0.13 at the nostrils (43%); eyes 73% back, high; rosette 0.12 wide, notch 0.08. The head is then drawn 13%
larger (BIG), with a thicker neck to carry it.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, Dino, Trunk, _len, bands, ell, fbm, main, mix, rgb, rot_x, smooth_path, smoothstep, spline, two_legs, unit)  # noqa: E402
from w2z8_common import MeatEater  # noqa: E402

HEAD, TILT = (9.0, 8.2), 14.0
BIG = 1.13  # the head's numbers are measured on the model of 27 studs; it is drawn this much larger, or it looks lost up there


def big(*v):
	return tuple(BIG * x for x in v)


def side_view(a, b):
	"""World (y, z) of a head point."""
	t = math.radians(TILT)
	return HEAD[0] + a * math.cos(t) + b * math.sin(t), HEAD[1] - a * math.sin(t) + b * math.cos(t)


def flatter(gaits, k):
	"""The feet pitch only to k of the usual: with toes this long the heel would come up to the belly."""
	for g in gaits.values():
		g["back"]["paw"] = [(u, a * k) for u, a in g["back"]["paw"]]
	return gaits


class Membrane:
	"""The sail and the fin on the tail: one thin sheet in the middle plane with a round edge, thick where it leaves the back.
	outline: its top edge (y, z) from the tail's tip forwards; foot: height of the back under it, as (y, z)."""
	CELL = 0.04

	def __init__(self, outline, foot, rim, base, fade):
		self.foot, self.rim, self.base, self.fade = np.array(foot, float), rim, base, fade
		edge = smooth_path(outline, 160)
		poly = np.concatenate([edge, np.stack([self.foot[:, 0], self.foot[:, 1] - np.interp(self.foot[:, 0], (-14.4, -12), (0.02, 0.55))], 1)[::-1]])
		self.lo = poly.min(0) - 1.0
		n = np.ceil((poly.max(0) + 1.0 - self.lo) / self.CELL).astype(int) + 1
		q = np.stack(np.meshgrid(*(self.lo[k] + self.CELL * np.arange(n[k]) for k in (0, 1)), indexing="ij"), -1).reshape(-1, 2)
		d, inside = np.full(len(q), 1e9), np.zeros(len(q), bool)
		for a, b in zip(poly, np.roll(poly, -1, 0)):
			e = b - a
			t = np.clip(((q - a) @ e) / max(e @ e, 1e-9), 0, 1)
			d = np.minimum(d, _len(q - a - t[:, None] * e))
			cross = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
			x = a[0] + (q[:, 1] - a[1]) * e[0] / (e[1] if e[1] else 1e-9)
			inside ^= cross & (q[:, 0] < x)
		self.D = np.where(inside, -d, d).reshape(n)

	def flat(self, P):
		"""Distance to the outline in the side view, minus inside."""
		u = (P[:, 1:] - self.lo) / self.CELL
		top = np.array(self.D.shape) - 1.001
		c = np.clip(u, 0, top)
		i = c.astype(int)
		f = c - i
		D, (x, y) = self.D, i.T
		v = (D[x, y] * (1 - f[:, 0]) + D[x + 1, y] * f[:, 0]) * (1 - f[:, 1]) + (D[x, y + 1] * (1 - f[:, 0]) + D[x + 1, y + 1] * f[:, 0]) * f[:, 1]
		return v + _len(u - c) * self.CELL

	def height(self, P):
		return P[:, 2] - np.interp(P[:, 1], self.foot[:, 0], self.foot[:, 1])

	def fold(self, P):
		"""-1..1: broad shallow folds that fan out from the back, as over the spines."""
		h = np.maximum(self.height(P), 0)
		lean = (P[:, 1] - 0.2) / (1 + 0.075 * h)
		return np.cos(math.tau * lean / 0.98) * smoothstep(0.5, 1.6, h) * smoothstep(-3.6, -2.4, P[:, 1])

	def __call__(self, P):
		t = self.rim + self.base * np.exp(-np.maximum(self.height(P), 0) / self.fade) * smoothstep(-15.0, -5.0, P[:, 1])
		x = np.abs(P[:, 0])
		d = self.flat(P) + self.rim
		return np.where(d > 0, np.hypot(d, x) - self.rim, np.maximum(x - t - 0.022 * self.fold(P) * smoothstep(0, -0.5, d), -t))


class Spinosaurus(MeatEater):
	SPECIES = "Spinosaurus"
	VARIANTS = ["Red", "Orange", "Swamp", "Blue"]
	SPINE = [
		(-15.1, 5.16, 0.07, 0.07, 0.08), (-13.0, 4.82, 0.2, 0.34, 0.4), (-10.5, 4.66, 0.33, 0.5, 0.65), (-8.0, 4.64, 0.48, 0.62, 0.86),
		(-5.5, 4.76, 0.7, 0.75, 1.06), (-3.0, 5.0, 0.98, 0.86, 1.28), (-0.8, 5.14, 1.24, 0.9, 1.42), (1.5, 5.2, 1.4, 0.94, 1.58),
		(3.6, 5.25, 1.28, 0.9, 1.5), (5.1, 5.36, 1.04, 0.88, 1.34), (6.3, 5.8, 0.87, 0.8, 1.12), (7.2, 6.62, 0.78, 0.78, 0.94),
		(7.85, 7.5, 0.7, 0.7, 0.78), (8.5, 8.1, 0.6, 0.54, 0.66), (9.25, 8.14, 0.5, 0.4, 0.5)]
	TAIL_CUTS = (5.1, 4.2, 3.3, 2.4, 1.4)
	FORE_CUTS = (6.6, 7.9, 9.2, 10.1, 11.0, 11.9, 13.2)
	RIBS = (6.4, 8.8)
	HIND = dict(x=0.88, top=(-0.1, 4.75), knee=(1.02, 3.05), ankle=(-0.45, 1.4), ball=(0.3, 0.3), ground=0.7, toe=0.5, soft=(0.32, 0.22, 0.14, 0.1))
	ARM = dict(top=(1.05, 5.0, 4.6), joint=(1.28, 4.3, 3.45), foot=(1.12, 5.25, 2.72), tip=(1.02, 5.78, 2.1), soft=0.13)
	HEAD_AT, TILT, HEAD_LONG = HEAD, TILT, 3.3 * BIG
	CLOSE = True
	LIP = [big(*p) for p in [(1.25, -0.1), (1.65, -0.16), (2.1, -0.26), (2.42, -0.31), (2.78, -0.19), (3.0, -0.25), (3.2, -0.35), (3.5, -0.37)]]
	JAW_AT = big(0.12, -0.3)
	MOUTH_DEPTH, MOUTH_INSET = big(0.1, 0.14), 0.28
	GAPE = 24
	NOSTRILS = (*big(0.2, 1.9, 0.115, 0.085, 0.04), 14)
	EYE = dict(r=0.13, sink=0.62, origin=(0.02, *side_view(*big(0.8, 0.21))), aim=(1, 0.06, 0.16), gaze=(0.9, 0.42, 0.05))
	EYE_UV = (5.0, 3.6)
	HEAD_LOOK = (0, 0.85, -0.45, 4.4)
	NECK = dict(at=(0, 7.55, 7.05), axis=(0, 0.6, 0.8), reach=2.0)
	VOXEL = 0.055
	LO, HI = (-2.4, -15.4, -0.1), (2.4, 13.1, 11.4)
	SIZE = ((2.6, 4.4), (26, 28.8), (10.4, 11.4))
	TOE, HEEL, SOLE = 1.1, -0.45, 1.5
	SNOUT_Y, SNOUT_MAX = 11.8, 0.3
	MEAL = 0.14
	SCALE = 0.066
	RINGS = 18
	TRIS, MAX_TRIS = 5650, 9500
	FACE_DETAIL = 0.15
	FOLD_TAIL = 0.9
	GAIT = flatter(two_legs(4.75, walk=(36, 0.64, 0.7, 0.07), run=(22, 0.42, 0.78, 0.1), flee=(17, 0.36, 0.88, 0.11), track=0.04), 0.7)
	KNEE_MIN, ANKLE_MIN = 56, 62  # short legs under a long foot
	M = dict(look=13, tail=4,
		walk=dict(tail=4, bob=0.02, roll=2, yaw=3), run=dict(tail=4, lift=-1, neck=-10, pitch=-1), flee=dict(tail=5, lift=-1, neck=-16, pitch=-3),
		graze=dict(hips=-16, chest=-8, neck=-72, head=30, crouch=0.12, up=0.2), startle=dict(jump=0.07, crouch=0.07, pitch=5, neck=9),
		struggle=dict(thrash=12), exhausted=dict(neck=-30, head=8, pitch=-4))
	FOLDS = [
		([(6.75, 7.0), (6.5, 6.4), (6.45, 5.7), (6.6, 5.1)], 0.07, 0.1, 1),  # foot of the neck
		([(7.6, 7.5), (7.45, 7.0), (7.5, 6.5)], 0.045, 0.08, 1),
		([(4.25, 5.9), (3.85, 5.2), (3.8, 4.5), (4.05, 3.9)], 0.06, 0.1, 1),  # behind the shoulder
		([(1.05, 5.2), (1.5, 4.6), (1.55, 4.0), (1.3, 3.5)], 0.05, 0.11, -1),  # in front of the thigh
		([(0.2, 2.95), (0.7, 2.75), (1.4, 2.75)], 0.03, 0.08, 1),  # knee
		([(-0.85, 1.85), (-0.35, 1.7), (0.15, 1.8)], 0.035, 0.06, 1),  # ankle
		([(4.0, 3.75), (4.35, 3.6), (4.7, 3.75)], 0.035, 0.06, 1),  # elbow
	]
	# sail: the bright field; band: the dark tongues in it.
	COATS = {
		"Red": dict(hide=rgb(114, 90, 74), back=rgb(56, 48, 46), belly=rgb(176, 152, 124), dark=rgb(30, 24, 24), rim=rgb(124, 92, 76), lid=rgb(130, 104, 86),
			sail=rgb(162, 58, 40), band=rgb(74, 38, 34), iris=rgb(206, 138, 44), claw=rgb(62, 54, 50)),
		"Orange": dict(hide=rgb(74, 68, 64), back=rgb(36, 34, 36), belly=rgb(156, 134, 108), dark=rgb(20, 18, 20), rim=rgb(120, 82, 50), lid=rgb(104, 86, 72),
			sail=rgb(212, 112, 34), band=rgb(58, 40, 32), iris=rgb(226, 158, 48), claw=rgb(52, 48, 48)),
		"Swamp": dict(hide=rgb(108, 106, 70), back=rgb(56, 60, 42), belly=rgb(188, 178, 132), dark=rgb(30, 32, 22), rim=rgb(124, 118, 76), lid=rgb(130, 126, 86),
			sail=rgb(146, 122, 58), band=rgb(62, 66, 42), iris=rgb(190, 128, 42), claw=rgb(72, 66, 52)),
		"Blue": dict(hide=rgb(112, 122, 130), back=rgb(58, 68, 80), belly=rgb(190, 188, 176), dark=rgb(28, 34, 42), rim=rgb(122, 132, 140), lid=rgb(130, 138, 142),
			sail=rgb(74, 112, 142), band=rgb(48, 60, 76), iris=rgb(204, 146, 56), claw=rgb(64, 66, 70)),
	}
	OUTLINE = [(-14.5, 5.1), (-14.15, 5.5), (-13.4, 5.92), (-12.0, 6.12), (-9.5, 6.12), (-7.0, 6.28), (-5.2, 6.62), (-4.0, 7.05), (-3.25, 7.75), (-2.8, 8.85),
		(-2.3, 9.95), (-1.35, 10.75), (0.1, 10.95), (1.4, 10.72), (2.4, 9.95), (3.0, 8.8), (3.4, 7.5), (3.75, 6.35), (4.3, 5.7)]
	FOOT = [(-14.4, 5.18), (-13, 5.16), (-10.5, 5.16), (-8, 5.26), (-5.5, 5.5), (-3, 5.86), (-0.8, 6.04), (1.5, 6.14), (3.6, 6.15), (4.5, 6.2)]
	# The right hand's fingers, thumb first: see MeatEater.hand.
	FINGERS = [(0.24, 0.75, 0.46, 0.16, (0.74, 0.135)), (0.05, 0.12, 0.72, 0.13, (0.42, 0.102)), (-0.17, -0.22, 0.58, 0.115, (0.34, 0.09))]

	# -- shape --
	def parts(self):
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.26, "sail": 0.3, "thighL": 0.4, "thighR": 0.4, "hamL": 0.34, "hamR": 0.34}.get(p.name, p.tau)
		return out

	def shape(self):
		self.sail = Membrane(self.OUTLINE, self.FOOT, 0.17, 0.42, 0.55)
		self.add("sail", self.sail, 0.45, self.axis_w, "sail")
		self.hind_leg((1.12, 0.66), 0.62, (0.56, 0.35), (0.34, 0.31), flat=0.7, k=0.34, lean=0.12)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.66, -1.1, 4.45), (0.52, 1.4, 0.85), rot_x(10)), 0.5, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.0, 3.02), (0.42, 0.4, 0.56), rot_x(-15)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.5, 1.45), (0.27, 0.3, 0.36)), 0.18, w, "leg")
			a = self.arm_w(s)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.04, 0.02), (0.29, 0.31, 0.33)), 0.18, a, "arm")
			self.add("shoulder" + s, ell((sx * 0.78, 4.85, 4.9), (0.46, 0.72, 0.95), rot_x(18)), 0.4, a, "torso", 0.18)
		self.heavy_foot([(-36, 0.95), (-12, 1.38), (13, 1.45), (37, 1.12)], (0.27, 0.17), (0.42, 0.132), (0.4, 0.44, 0.26), k=0.07)
		self.arm_parts((0.5, 0.32), (0.34, 0.22), k=0.32)
		self.hand((0.17, 0.34, 0.36), self.FINGERS)
		self.skull()

	def loft(self, name, stations, k, region):
		"""A loft along the head: (a, b, half width, up, down, squareness), before BIG."""
		L = Trunk([big(*p[:5]) + tuple(p[5:]) for p in stations], 60)

		def f(P):
			a, b = self.head_ab(P)
			return L(np.stack([P[:, 0], a, b], 1))
		self.add(name, f, k * BIG, self.head_w, region)

	def lump(self, name, c, r, k, **more):
		"""head() with its numbers before BIG."""
		self.head(name, big(*c), big(*r), k * BIG, **more)

	def skull(self):
		self.loft("skull", [
			(-0.15, 0.0, 0.48, 0.38, 0.46, 2.3), (0.3, 0.02, 0.55, 0.43, 0.48, 2.5), (0.75, 0.03, 0.47, 0.42, 0.43, 2.7), (1.15, 0.0, 0.35, 0.38, 0.34, 2.6),
			(1.55, -0.04, 0.29, 0.33, 0.28, 2.3), (1.95, -0.09, 0.255, 0.305, 0.25, 2.3), (2.35, -0.16, 0.235, 0.28, 0.22, 2.3), (2.7, -0.15, 0.17, 0.2, 0.14),
			(3.0, -0.17, 0.23, 0.235, 0.18, 2.2), (3.18, -0.22, 0.21, 0.22, 0.17), (3.28, -0.26, 0.15, 0.16, 0.13)], 0.12, "head")
		self.lump("tip", (0, 3.1, -0.21), (0.232, 0.28, 0.23), 0.08)
		self.loft("jaw", [
			(-0.1, -0.38, 0.4, 0.27, 0.35), (0.35, -0.42, 0.49, 0.3, 0.42, 2.2), (0.85, -0.42, 0.39, 0.28, 0.34, 2.3), (1.4, -0.42, 0.28, 0.2, 0.24, 2.3),
			(2.0, -0.45, 0.225, 0.16, 0.18, 2.3), (2.45, -0.45, 0.19, 0.14, 0.16), (2.72, -0.4, 0.18, 0.18, 0.2, 2.2), (3.02, -0.42, 0.215, 0.15, 0.22, 2.2), (3.2, -0.42, 0.185, 0.12, 0.185), (3.32, -0.4, 0.1, 0.08, 0.1)], 0.06, "jaw")
		self.lump("crest", (0, 1.38, 0.29), (0.075, 0.62, 0.13), 0.16, rot=-13)
		self.head_cone("brow", big(0.36, 0.48, 0.365), big(0.25, 1.25, 0.275), *big(0.1, 0.055, 0.11), pair=True)
		self.lump("muscle", (0.4, 0.22, -0.12), (0.19, 0.4, 0.36), 0.14, pair=True)

	def hollow(self, P):
		"""1 in the shallow dip of the cheek between eye and nostril."""
		a, b = self.head_ab(P)
		a, b = a / BIG - 1.24, b / BIG - 0.13
		b = b + 0.2 * a
		return smoothstep(1.0, 0.15, np.hypot(a / 0.34, b / 0.17)) * smoothstep(0.12, 0.24, np.abs(P[:, 0]))

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.2) & (P[:, 1] > 9))[0]
		if len(m):
			d[m] += 0.085 * self.hollow(P[m])
		return d

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""The claws of the feet lie flatter: their points stay clear of the ground."""
		super().claw(name, at, out, long, r, bone, 0.28 if name.startswith("clawB") else droop, n)

	def extras(self):
		"""Along the jaws small teeth; two larger ones a side in the rosette, set far enough back to close behind the lips."""
		self.teeth(True, [0.2, 0.31, 0.42, 0.53, 0.64], 0.13, 0.05, inset=0.095, lean=0.06)
		self.teeth(True, [0.86, 0.93], 0.16, 0.054, inset=0.15, lean=0.05)
		self.teeth(False, [0.26, 0.37, 0.48, 0.59], 0.115, 0.045, inset=0.085, lean=0.06)
		self.teeth(False, [0.84, 0.92], 0.15, 0.05, inset=0.11, lean=0.05)
		self.tongue(*big(1.4, 2.6, 0.13))

	def detail(self, P):
		"""Hands, feet, neck and the sail's edge keep more triangles; the flat sides of the sail need few."""
		at = np.array(self.ARM["foot"]) + 0.6 * unit(np.array(self.ARM["tip"]) - self.ARM["foot"])
		k = np.minimum(super().detail(P), 0.15 + 0.85 * smoothstep(1.1, 1.6, _len(P - at * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1))))
		k = np.minimum(k, 1 - 0.55 * smoothstep(5.6, 6.6, P[:, 1]) * smoothstep(5.0, 5.6, P[:, 2]))
		rim = smoothstep(0.55, 0.25, np.abs(self.sail.flat(P))) * (self.sail.height(P) > 0.5) * (P[:, 1] < 4.6)
		tip = smoothstep(0.55, 0.35, _len(P - self.hp(0, *big(3.1, -0.3))))
		return np.minimum(k * (1 - 0.65 * tip) * (1 - 0.75 * rim), 0.55 + 0.45 * smoothstep(0.5, 1.0, P[:, 2]))

	# -- the sail stands far off the spine: it belongs to the spot right under it --
	def under(self, P):
		Q = np.array(P, float)
		y = np.clip(Q[:, 1], *self.trunk.C[[0, -1], 0])
		line = np.interp(y, self.trunk.C[:, 0], self.trunk.C[:, 1]) + 0.3
		Q[:, 2] = np.where(Q[:, 1] < 4.6, np.minimum(Q[:, 2], line), Q[:, 2])
		return Q

	def axis_w(self, P):
		return super().axis_w(self.under(P))

	def along(self, P):
		def f():
			Q = self.under(P)
			s, v, _, R = self.trunk.coords(Q)
			v = v + P[:, 2] - Q[:, 2]
			return s / self.trunk.L[-1], v / np.maximum(np.where(v > 0, R[:, 1], R[:, 2]), 0.01)
		return self.once("along", P, f)

	def lie(self, P, region):
		"""Few wrinkles on the sail and the fin: they would cut across its folds."""
		U, A, share = super().lie(P, region)
		return U, A, share * (1 - 0.8 * smoothstep(0.1, 0.9, self.sail.height(P)) * (P[:, 1] < 4.6))

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.6, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.7, 4, 2) - 0.5)
		a, b = (v / BIG for v in self.head_ab(P))
		head = np.isin(region, ["head", "jaw"])
		up = np.where(y < 4.6, self.sail.height(P), 0)
		off = self.once("off", P, lambda: self.trunk(P))
		limb = np.where(head | (up > 0.2), 0, smoothstep(0, 0.6, off))
		h = np.where(head, mix(h[:, None], (b / 0.42 + 0.35)[:, None], smoothstep(0.0, 0.7, a))[:, 0], h)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		foot = smoothstep(1.7, 0.3, z + 0.9 * wob)
		back = smoothstep(-0.15, 0.85, h + 0.9 * wob + 0.4 * wild)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.55 * limb), 0.6 * foot * limb))
		# Broad dark clouds come down over the flanks and the tail.
		q = y + 1.1 * wob + 0.25 * wild
		saddle = bands(q, 2.3, 0.42, 0.4) * smoothstep(-0.75, 0.2, h + 0.6 * wild) * (1 - limb) * smoothstep(8.6, 7.4, y)
		col = mix(col, C["back"], 0.75 * saddle)
		low = smoothstep(-0.2, -0.85, h + 0.6 * wob + 0.3 * wild)
		col = mix(col, C["belly"], low * (1 - limb) * np.where(head, 0.7, 0.85) + 0.5 * inner * limb * (1 - foot))
		# The sail: one glowing field, dark tongues rising into it from the back, its edge darker again. The fin has less of it.
		edge = -self.once("edge", P, lambda: self.sail.flat(P))
		fin = smoothstep(-3.0, -4.6, y)
		tall = 1.0 + 3.4 * smoothstep(-4.8, -2.6, y)
		t = up / tall
		tongue = bands(y / (1 + 0.075 * np.maximum(up, 0)) + 0.5 * wob, 2.6, 0.34, 0.62)
		glow = smoothstep(0.02, 0.72, t + 0.35 * wob - 0.3 * tongue) * smoothstep(0.02, 0.45, edge + 0.4 * wild + 0.1)
		wide = bands(y + 0.9 * wob, 2.3, 0.5, 0.45)
		glow = glow * (1 - fin) + fin * smoothstep(0.15, 0.8, t + 0.4 * wob) * (0.25 + 0.75 * wide)
		on = smoothstep(0.0, 0.35, up)
		col = mix(col, C["band"], 0.7 * on * (1 - 0.4 * fin))
		col = mix(col, C["sail"], 0.92 * glow * on)
		col = col * (1 + 0.07 * self.sail.fold(P) * (y < 4.6))[:, None]
		# A breath of the sail's colour on the crest and behind the eye.
		blush = head * np.maximum(0.45 * smoothstep(1.0, 0.0, np.hypot((a - 1.4) / 1.0, (b - 0.42) / 0.36) + 0.8 * wild), 0)
		col = mix(col, C["sail"], 0.7 * blush)
		col = col * (1 - 0.2 * head * self.hollow(P))[:, None]
		return col * (1 + 0.3 * wob + 0.24 * wild)[:, None]

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.5, 0.25, 0.1)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
			for s in SIDES:  # the hands are tucked up, clear of the ground
				A[f"LegF{s}_Upper"][0] += 8
				A[f"LegF{s}_Lower"][0] += 26

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":  # a low hop: the toes hang less than the base's
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=-0.02 * self.HIP * air, dz=0.02 * self.HIP * air, pitch=-9 * air, blend=0.1 * self.HIP)
		out = super().leg_target(clip, t, f, key, leg, P)
		if clip == "Struggle" and out:  # stamping, the foot rises far enough for the long toes that hang from it
			F, th = out
			F = F + Vector((0, 0, max(0.0, 1.95 * math.sin(max(0.0, -th)) - (F.z - leg["fet"].z))))
			return F, th
		return out


if __name__ == "__main__":
	main(Spinosaurus)
