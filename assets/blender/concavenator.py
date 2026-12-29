"""Farmerville Concavenator generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/concavenator.py --preview     # options in zone6_common.py and dino_common.py

A lean, mid-sized hunter from Spain, a small relative of Acrocanthosaurus: a long, low, wedge-shaped head with a bony brow
over the eye, one tall pointed fin of skin just in front of the hips, a second low rise at the root of the tail, strong
three-fingered arms and long running legs.
15 studs long, 4.8 at the hips, 7.4 to the top of the hump.
Measured on Acrocanthosaurus (life head, skull, body outline): head with jaw 1.9 times as long as deep, upper skull 2.6; eye
0.70 of the way back and high; snout depth 0.55, 0.8 and 0.95 of the depth at the eye at 25, 50 and 75%; head 0.12 of the
body's length, hips 0.6 of the way from tail tip to snout. Concavenator's head is a little lower: 2.1 to 2.2 here.
From its skull (Cuesta et al. 2018, abstract): the lacrimal touches a well-grown, rounded postorbital boss, so one brow overhangs the
eye; hollows along the side of the nasal and a long pointed one behind the nostril.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402, F401
from dino_common import *  # noqa: E402, F403
from dino_common import Dino, Trunk, _len, monotone, smooth_path  # noqa: E402
from w2z8_common import MeatEater  # noqa: E402

AT, TILT, BIG = (4.64, 6.5), 7.0, 1.12  # back of the skull; everything on the head is given for a head 2 studs long and drawn BIG times that


def on_head(x, a, b):
	"""A head point in studs."""
	t, a, b = math.radians(TILT), a * BIG, b * BIG
	return (x, AT[0] + a * math.cos(t) + b * math.sin(t), AT[1] - a * math.sin(t) + b * math.cos(t))


# Upper skull and lower jaw as lofts in head coordinates: (a, b of the line, half width, up, down, squareness)
SKULL = [(0.02, 0.0, 0.29, 0.25, 0.3), (0.3, 0.0, 0.36, 0.33, 0.34, 2.3), (0.62, 0.0, 0.33, 0.37, 0.33, 2.5), (0.92, 0.0, 0.265, 0.4, 0.31, 2.8),
	(1.3, -0.02, 0.225, 0.355, 0.285, 2.9), (1.6, -0.04, 0.205, 0.285, 0.265, 2.8), (1.84, -0.06, 0.185, 0.225, 0.245, 2.7), (1.97, -0.09, 0.155, 0.16, 0.195, 2.8), (2.03, -0.12, 0.085, 0.09, 0.12, 2.6)]
JAW = [(0.05, -0.33, 0.25, 0.15, 0.27), (0.38, -0.34, 0.31, 0.16, 0.33, 2.4), (0.8, -0.34, 0.255, 0.15, 0.235, 2.5), (1.25, -0.35, 0.2, 0.13, 0.155, 2.7),
	(1.65, -0.355, 0.175, 0.12, 0.165, 2.9), (1.87, -0.35, 0.16, 0.1, 0.185, 3.0), (1.98, -0.345, 0.13, 0.08, 0.155, 3.0), (2.015, -0.34, 0.05, 0.05, 0.07)]
# Outline of the hump from the side, front foot to back foot (y, z), rooted inside the back; then the low rise behind it.
HUMP = [(2.55, 5.3), (2.3, 5.72), (1.95, 6.2), (1.65, 6.74), (1.42, 7.12), (1.22, 7.34), (1.05, 7.38), (0.92, 7.22), (0.82, 6.8), (0.66, 6.25), (0.36, 5.75), (0.1, 5.3)]
RISE = [(-0.35, 5.3), (-0.75, 5.86), (-1.25, 6.1), (-1.8, 6.03), (-2.5, 5.7), (-3.1, 5.2)]


def outline(pts, n=72):
	"""Signed distance in the side view to a smooth closed outline."""
	C = smooth_path(pts, n)
	D = np.roll(C, -1, 0)

	def f(q):
		best, inside = np.full(len(q), 9.0), np.zeros(len(q), bool)
		for a, b in zip(C, D):
			best = np.minimum(best, _len(q - a - seg_t(q, a, b)[:, None] * (b - a)))
			cross = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
			inside ^= cross & (q[:, 0] < (b[0] - a[0]) * (q[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
		return np.where(inside, -best, best)
	return f


class Concavenator(MeatEater):
	SPECIES = "Concavenator"
	VARIANTS = ["Orange", "Red", "Black", "Sand"]
	SPINE = [
		(-8.4, 5.0, 0.06, 0.07, 0.07), (-6.8, 4.9, 0.18, 0.21, 0.23), (-4.9, 4.87, 0.35, 0.42, 0.5), (-3.2, 4.9, 0.54, 0.6, 0.82),
		(-1.7, 4.95, 0.72, 0.76, 1.06), (-0.4, 4.97, 0.86, 0.84, 1.2), (0.9, 4.94, 0.96, 0.85, 1.28), (2.0, 4.92, 0.94, 0.82, 1.3),
		(2.95, 5.1, 0.78, 0.76, 1.1), (3.65, 5.48, 0.6, 0.66, 0.84), (4.2, 5.95, 0.47, 0.54, 0.64), (4.7, 6.32, 0.39, 0.4, 0.52),
		(5.2, 6.45, 0.3, 0.27, 0.36)]
	TAIL_CUTS = (4.4, 3.5, 2.6, 1.8, 0.9)
	FORE_CUTS = (5.4, 6.6, 7.8, 8.8, 9.7, 10.8)
	RIBS = (5.9, 8.0)
	HIND = dict(x=0.68, top=(0.0, 4.75), knee=(1.0, 3.25), ankle=(-0.42, 1.66), ball=(0.22, 0.28), ground=0.58, toe=0.4, soft=(0.28, 0.17, 0.1, 0.07))
	ARM = dict(top=(0.7, 2.8, 4.45), joint=(0.92, 2.3, 3.5), foot=(0.84, 3.08, 3.08), tip=(0.76, 3.62, 2.62), soft=0.11)
	HEAD_AT, TILT, HEAD_LONG = AT, TILT, 2.0 * BIG
	CLOSE = True
	LIP = [(a * BIG, b * BIG) for a, b in ((0.68, -0.27), (0.95, -0.245), (1.3, -0.24), (1.65, -0.27), (2.07, -0.255))]
	JAW_AT = (0.16, -0.23)
	MOUTH_DEPTH, MOUTH_INSET = (0.14, 0.19), 0.25
	GAPE = 24
	NOSTRILS = (0.17, 1.8 * BIG, 0.045 * BIG, 0.095, 0.048, 30)
	# The eye of a carcharodontosaur: small and hard, a small dark pupil in amber, under a low lid that slants down to the front.
	EYE = dict(r=0.0885, sink=0.48, origin=on_head(0.02, 0.69, 0.17), aim=(1, 0.12, 0.1), gaze=(0.88, 0.47, 0.03))
	PUPIL, SLIT = 21, 0.85
	LID = dict(open=19, low=-42, close=13, low_close=30, angry=8)
	SCOWL = 20  # degrees of that slant
	NECK = dict(at=(0, 3.95, 5.72), axis=(0, 0.75, 0.66), reach=1.3)
	HEAD_LOOK = (0, 0.36, -0.22, 2.6)
	VOXEL = 0.036
	FACE_DETAIL = 0.2
	LO, HI = (-1.75, -8.7, -0.1), (1.75, 7.25, 7.7)
	SIZE = ((1.9, 3.4), (14.6, 15.9), (7.1, 7.7))
	TOE, HEEL, SOLE = 0.9, -0.3, 0.9
	SCALE = 0.042
	TRIS = 5700
	MAX_TRIS = 9500
	GAIT = two_legs(4.75, walk=(27, 0.61, 0.72, 0.11), run=(15, 0.35, 0.82, 0.17), flee=(12, 0.29, 0.92, 0.2), track=0.06)
	M = dict(look=18, tail=4,
		walk=dict(bob=0.022, pump=2.5, tail=4),
		run=dict(neck=-9, pitch=-2, tail=4, lift=-2),
		flee=dict(neck=-16, pitch=-4, tail=5, lift=-3, jaw=-6),
		graze=dict(hips=-34, chest=-12, neck=-58, head=26, crouch=0.13, up=0.14),
		exhausted=dict(neck=-28, head=10))
	FOLDS = [
		([(3.95, 6.35), (3.65, 5.9), (3.55, 5.3), (3.7, 4.85)], 0.05, 0.075, 1),  # foot of the neck
		([(4.55, 6.75), (4.32, 6.4), (4.25, 5.95), (4.4, 5.6)], 0.035, 0.055, 1),  # behind the head
		([(2.55, 5.5), (2.25, 4.95), (2.2, 4.4), (2.45, 3.95)], 0.045, 0.08, 1),  # behind the shoulder
		([(1.05, 5.1), (1.38, 4.6), (1.42, 4.1), (1.2, 3.7)], 0.04, 0.09, -1),  # in front of the thigh
		([(0.15, 3.05), (0.7, 2.9), (1.35, 2.92)], 0.02, 0.06, 1),  # knee
		([(-0.8, 2.05), (-0.35, 1.95), (0.1, 2.05)], 0.022, 0.045, 1),  # ankle
	]
	# hump: the fin; band: soft bars over back and tail; cheek: the glow on brow and throat
	COATS = {
		"Orange": dict(hide=rgb(134, 90, 56), back=rgb(66, 42, 28), belly=rgb(196, 160, 118), leg=rgb(98, 68, 46), hump=rgb(236, 116, 24), edge=rgb(150, 44, 16), band=rgb(56, 35, 24),
			dark=rgb(34, 22, 16), lid=rgb(88, 58, 38), iris=rgb(222, 122, 22), claw=rgb(50, 40, 34)),
		"Red": dict(hide=rgb(124, 46, 36), back=rgb(56, 22, 20), belly=rgb(186, 134, 108), leg=rgb(84, 36, 30), hump=rgb(196, 48, 28), edge=rgb(70, 18, 18), band=rgb(42, 18, 18),
			dark=rgb(30, 14, 14), lid=rgb(84, 37, 30), iris=rgb(224, 130, 26), claw=rgb(44, 36, 34)),
		"Black": dict(hide=rgb(78, 60, 42), back=rgb(38, 32, 28), belly=rgb(166, 132, 78), leg=rgb(56, 45, 35), hump=rgb(222, 166, 42), edge=rgb(74, 52, 26), band=rgb(26, 23, 22),
			dark=rgb(22, 18, 16), lid=rgb(62, 49, 34), iris=rgb(226, 134, 28), claw=rgb(38, 34, 32)),
		"Sand": dict(hide=rgb(180, 146, 100), back=rgb(120, 86, 54), belly=rgb(222, 202, 164), leg=rgb(146, 112, 76), hump=rgb(206, 138, 74), edge=rgb(122, 72, 40), band=rgb(104, 72, 46),
			dark=rgb(60, 42, 30), lid=rgb(120, 91, 62), iris=rgb(206, 112, 26), claw=rgb(70, 56, 44)),
	}

	# -- shape --
	def make_eye(self, sx):
		"""The base's, turned about its line of sight: the lids slant down to the front."""
		e = super().make_eye(sx)
		ahead = np.array([-sx * 0.6, 1.0, 0.0])
		ahead = unit(ahead - (ahead @ e["f"]) * e["f"])
		t = math.radians(self.SCOWL)
		u = unit(math.cos(t) * e["u"] + math.sin(t) * ahead)
		return dict(e, u=u, s=np.cross(e["f"], u))

	def leg_w(self, key, own=(-0.15, 0.8)):
		return super().leg_w(key, own)

	def in_head(self, loft, pinch=0.0, mid=0.0):
		"""A loft given in head coordinates; pinch narrows it above b = mid."""
		def f(P):
			a, b = (v / BIG for v in self.head_ab(P))
			k = 1 + pinch * np.clip((b - mid) / 0.4, -0.5, 1) * smoothstep(0.75, 1.1, a)
			return loft(np.stack([P[:, 0] / BIG * k, a, b], 1)) / np.maximum(k, 1) * BIG
		return f

	def head(self, name, c, r, *more, **kw):
		super().head(name, np.multiply(c, BIG), np.multiply(r, BIG), *more, **kw)

	def head_cone(self, name, p, q, r1, r2, *more, **kw):
		super().head_cone(name, np.multiply(p, BIG), np.multiply(q, BIG), r1 * BIG, r2 * BIG, *more, **kw)

	def fin(self, pts, low, high, base, top, e=0.09):
		"""An upright blade with a round edge: half thickness base at height low, top at height high."""
		side = outline(pts)

		def f(P):
			d = side(P[:, 1:]) + e
			w = np.abs(P[:, 0]) - (base + (top - base) * smoothstep(low, high, P[:, 2])) + e
			return np.hypot(np.maximum(d, 0), np.maximum(w, 0)) + np.minimum(np.maximum(d, w), 0) - e
		return f

	def shape(self):
		self.out[0].tau = 0.14
		self.add("hump", self.fin(HUMP, 5.45, 7.15, 0.46, 0.13, 0.12), 0.42, self.axis_w, "torso", 0.05)
		self.add("rise", self.fin(RISE, 5.5, 6.05, 0.34, 0.16), 0.3, self.axis_w, "torso", 0.05)
		self.hind_leg((1.0, 0.56), 0.56, (0.44, 0.27), (0.27, 0.27), flat=0.64, k=0.26, lean=0.1)
		H = self.HIND
		for s, sx in SIDES.items():
			w = self.leg_w("B" + s)
			self.add("ham" + s, ell((sx * 0.5, -0.8, 4.5), (0.4, 1.05, 0.66), rot_x(12)), 0.4, w, "torso", 0.2)
			self.add("heel" + s, ell((sx * H["x"], H["ankle"][0] - 0.05, H["ankle"][1] + 0.05), (0.2, 0.22, 0.3)), 0.12, w, "leg")
			a = self.arm_w(s)
			self.add("shoulder" + s, ell((sx * 0.56, 2.72, 4.6), (0.32, 0.5, 0.62), rot_x(18)), 0.3, a, "torso", 0.15)
		self.heavy_foot([(-26, 0.62), (0, 0.88), (25, 0.68)], (0.235, 0.16), (0.32, 0.115), (0.33, 0.36, 0.2), inner=(0.62, 0.26, 0.095, (0.2, 0.065)))
		self.arm_parts((0.36, 0.22), (0.23, 0.15), k=0.22)
		self.hand((0.13, 0.22, 0.23), [(0.13, 0.55, 0.27, 0.098, (0.34, 0.09)), (0.0, 0.1, 0.42, 0.092, (0.3, 0.082)), (-0.15, -0.34, 0.36, 0.088, (0.23, 0.074))])
		# Head: skull and jaw, then what stands out on them.
		self.add("skull", self.in_head(Trunk(SKULL), 0.3), 0.12, self.head_w, "head")
		self.add("jaw", self.in_head(Trunk(JAW)), 0.05, self.head_w, "jaw")
		self.head_cone("nasal", (0.185, 0.95, 0.365), (0.115, 1.72, 0.13), 0.06, 0.035, 0.1, pair=True)  # low rough ridge along each side of the snout
		self.head_cone("lacrimal", (0.21, 0.88, 0.35), (0.205, 0.98, 0.02), 0.08, 0.04, 0.14, pair=True)  # peak in front of the eye and the bar below it
		self.head("boss", (0.28, 0.6, 0.31), (0.1, 0.22, 0.075), 0.1, pair=True)  # postorbital: overhangs the eye, meets the lacrimal
		self.head_cone("bar", (0.3, 0.43, 0.22), (0.305, 0.5, -0.1), 0.055, 0.05, 0.15, pair=True)  # behind the eye, down to the cheekbone
		self.head_cone("cheekbone", (0.24, 0.98, -0.12), (0.315, 0.36, -0.14), 0.05, 0.09, 0.13, pair=True)
		self.head("throat", (0, 0.3, -0.4), (0.24, 0.42, 0.24), 0.15, "jaw")
		self.head("jawmuscle", (0.27, 0.2, -0.17), (0.15, 0.2, 0.28), 0.08, pair=True)

	def sdf(self, P):
		"""The broad shallow hollow in the side of the snout in front of the eye, and a weak one behind the bar of the eye."""
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.3) & self.in_face(P))[0]
		if len(m):
			a, b = (v / BIG for v in self.head_ab(P[m]))
			r = np.sqrt(((a - 1.27) / 0.3) ** 2 + ((b - 0.06 + 0.15 * (a - 1.27)) / 0.19) ** 2)
			back = np.hypot((a - 0.27) / 0.1, (b - 0.12) / 0.16)
			d[m] += (0.08 * smoothstep(1.2, 0.5, r) + 0.025 * smoothstep(1.4, 0.3, back)) * smoothstep(0.05, 0.13, np.abs(P[m, 0]))
		return d

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""The hands' claws bend a little less than the base's, and their roots wrap the fingertip."""
		hand = name.startswith("hand")
		super().claw(name, at, out, long, r * 1.06 if hand else r, bone, 0.32 if hand else droop, 8 if hand else n)

	def extras(self):
		size = lambda q: 0.1 + 0.055 * math.sin(math.pi * min(1, q / 0.95)) ** 2
		blade = ((1, 0, 0), 0.55)  # thin from side to side; the front pair is rounder
		places = np.linspace(0.18, 0.93, 9)
		self.teeth(True, places[:-1], size, lambda q: 0.27 * size(q), inset=0.075, lean=0.45, n=5, flat=blade)
		self.teeth(True, places[-1:], 0.105, 0.032, inset=0.08, lean=0.3, n=5)
		low = places - 0.045
		self.teeth(False, low[:-1], lambda q: 0.8 * size(q), lambda q: 0.25 * size(q), inset=0.09, lean=0.4, n=5, flat=blade)
		self.teeth(False, low[-1:], 0.09, 0.028, inset=0.09, lean=0.3, n=5)
		self.tongue(0.9, 1.85, 0.11)

	def detail(self, P):
		"""Hands, feet, neck and the fin's edge keep more triangles."""
		k = super().detail(P)
		k = np.minimum(k, 0.1 + 0.9 * smoothstep(0.55, 0.95, _len(P - np.array(self.ARM["foot"]) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1) - np.array([0, 0.3, -0.25]))))
		k = np.minimum(k, 1 - 0.4 * smoothstep(3.4, 4.0, P[:, 1]) * smoothstep(4.6, 5.0, P[:, 2]))
		k = np.minimum(k, 1 - 0.4 * smoothstep(5.9, 6.3, P[:, 2]) * (P[:, 1] < 2.4))
		k = np.minimum(k, 1 - 0.6 * smoothstep(6.2, 6.6, P[:, 2]) - 0.32 * smoothstep(6.8, 7.1, P[:, 2]) * (P[:, 1] < 2.4))
		return np.minimum(k, 0.4 + 0.6 * smoothstep(0.4, 0.75, P[:, 2]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail rises with the tipping body, but does not stand straight up
			for i, k in enumerate((0.3, 0.12, 0.04)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	# -- paint --
	def paint(self, P, N, region, variant):
		"""The base's, with a narrow ring of dark skin round the eye, creased along the lids."""
		col, C = super().paint(P, N, region, variant), self.COATS[variant]
		for e in self.eyes.values():
			q = P - e["c"]
			d = _len(q) / e["r"]
			m = np.nonzero((d < 3) & np.isin(region, ["head", "jaw"]))[0]
			if not len(m):
				continue
			x, y = q[m] @ e["s"] / e["r"], q[m] @ e["u"] / e["r"]
			ring = np.hypot(x / 1.25, y) + 0.3 * (fbm(P[m], 7, 2, 61) - 0.5)
			col[m] = mix(col[m], C["dark"] * 1.35, 0.68 * smoothstep(1.65, 1.15, ring))
			# Two short creases under the eye and one over it, running out towards the corners.
			for r, up, least in ((1.38, -1, 0.35), (1.66, -1, 0.8), (1.5, 1, 0.6)):
				col[m] = mix(col[m], C["dark"] * 0.5, 0.6 * smoothstep(0.09, 0.02, np.abs(ring - r)) * smoothstep(least, least + 0.5, up * y))
		return col

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.8, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.6, 4, 2) - 0.5)
		a, b = (v / BIG for v in self.head_ab(P))
		face = np.isin(region, ["head", "jaw"])
		limb = self.once("limb", P, lambda: smoothstep(0.0, 0.45, self.trunk(P)) * ~face * (z < 5.4))
		inner = smoothstep(0.3, -0.8, N[:, 0] * np.sign(x))
		hh = np.where(face, mix(h[:, None], ((b + 0.02) / 0.34)[:, None], smoothstep(0.0, 0.5, a))[:, 0], h)
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], 0.85 * smoothstep(0.1, 0.95, hh + 0.8 * wob + 0.35 * wild) * (1 - limb))
		col = mix(col, C["belly"], np.maximum(0.85 * smoothstep(-0.2, -0.9, hh + 0.6 * wob + 0.25 * wild) * (1 - limb), 0.5 * inner * limb))
		col = mix(col, C["leg"], smoothstep(3.2, 1.8, z + 1.0 * wob) * limb)
		col = mix(col, C["back"], 0.45 * smoothstep(0.8, 0.1, z + 0.5 * wild))
		# Bars over back and tail, broken up, fading out down the flanks.
		bar = bands(y + 0.55 * wob + 0.2 * wild, 0.95, 0.4, 0.3) * smoothstep(-0.55, 0.3, h + 0.5 * wob) * smoothstep(4.6, 3.6, y) * (1 - 0.6 * limb)
		col = mix(col, C["band"], 0.62 * bar)
		# The fin: a deep tone rising out of the back, glowing brighter and brighter towards the tip, with soft slanting bars.
		on = (y < 3.0) * (y > -0.2) * ~face
		lift = z + 0.3 * wob + 0.15 * wild
		col = mix(col, C["edge"], 0.85 * smoothstep(5.75, 6.2, lift) * on)
		col = mix(col, C["hump"], 0.95 * smoothstep(6.0, 6.9, lift) * on)
		col = mix(col, C["edge"], 0.5 * bands(y - 0.3 * z + 0.3 * wob, 0.45, 0.25, 0.4) * smoothstep(6.0, 6.3, z) * smoothstep(7.2, 6.7, z) * on)
		col = np.minimum(col * (1 + 0.18 * smoothstep(6.8, 7.3, z) * on)[:, None], 1)
		tail = smoothstep(5.75, 6.05, z + 0.3 * wob) * (y <= -0.2) * ~face
		col = mix(col, C["hump"], 0.5 * tail)
		# The face: a touch of the same colour on the brow, a dark streak from the eye to the neck.
		brow = np.exp(-((a - 0.82) / 0.32) ** 2 - ((b - 0.4 + 0.2 * np.maximum(a - 0.9, 0)) / 0.09) ** 2) * smoothstep(0.1, 0.2, np.abs(x)) * face
		col = mix(col, C["hump"], 0.6 * brow)
		hollow = np.exp(-((a - 1.27) / 0.26) ** 2 - ((b - 0.05) / 0.14) ** 2) * face
		col = mix(col, C["back"], 0.5 * hollow)
		streak = np.exp(-((b - 0.12 + 0.12 * (0.55 - a)) / 0.075) ** 2) * smoothstep(0.6, 0.45, a) * smoothstep(-0.7, 0.0, a) * (y > 3.6)
		col = mix(col, C["band"], 0.6 * streak)
		return col * (1 + 0.3 * wob + 0.24 * wild)[:, None]


if __name__ == "__main__":
	main(Concavenator)  # noqa: F405
