"""Farmerville Tyrannosaurus rex generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/trex.py --preview     # options in zone6_common.py and dino_common.py

The heaviest hunter of the Lava Fields, after recreations of the living animal rather than its bones: a deep, heavy box of a
head, very wide behind the eyes and abruptly narrower in a blunt snout, so that both small eyes look forward from under a
slanting brow with a low rough horn; a swollen jaw muscle over a deep lower jaw with a clear corner; uneven teeth that hang
outside the lower lip when the mouth is shut; a bull neck; tiny arms that end in a mitt with two claws; massive thighs and a
long heavy tail that balances it all. About 24 studs long, 6.4 at the hip joint, 10 at the crown.

Clips (24 fps): Idle 72, Walk 40, Run 24 (a fast power walk, never both feet far off the ground), Graze 96 (tips at the hips,
tail up), Startle 33, Flee 20, Struggle 30, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (Dino, PIECE, SIDES, bands, cone, ell, fbm, main, mix, noise3, rgb, rot_x, smoothstep, spline, monotone, tube, two_legs, unit)  # noqa: E402, F401
from w2z8_common import MeatEater  # noqa: E402
from zone6_common import BODY  # noqa: E402


LONG = 3.8  # length of the skull; shares of it are measured from the tip of the snout backwards (p) and up from the teeth (b)
LEVEL = 0.17  # the b that lies on the head's own axis
# (p, half width, top, bottom, squareness, share by which it is narrower at the top (or, under 0, at the bottom)).
SKULL = [(-0.018, 0.06, 0.12, 0.03, 2.0, 0.1), (-0.004, 0.108, 0.19, -0.012, 2.4, 0.13), (0.02, 0.142, 0.232, -0.036, 2.8, 0.15),
	(0.06, 0.163, 0.28, -0.05, 3.1, 0.17), (0.12, 0.176, 0.322, -0.064, 3.3, 0.2), (0.2, 0.182, 0.354, -0.08, 3.3, 0.23),
	(0.29, 0.184, 0.362, -0.09, 3.2, 0.26), (0.38, 0.19, 0.35, -0.084, 3.0, 0.27), (0.46, 0.206, 0.338, -0.07, 3.1, 0.24), (0.54, 0.24, 0.35, -0.05, 3.3, 0.2),
	(0.62, 0.288, 0.386, -0.04, 3.6, 0.18), (0.72, 0.33, 0.412, -0.04, 3.6, 0.2), (0.84, 0.342, 0.405, -0.05, 3.0, 0.27), (0.95, 0.31, 0.36, -0.04, 2.3, 0.32),
	(1.04, 0.235, 0.3, 0.02, 2.0, 0.3)]
MANDIBLE = [(0.022, 0.05, -0.02, -0.12, 2.0, -0.1), (0.034, 0.09, 0.0, -0.17, 2.2, -0.15), (0.06, 0.115, 0.0, -0.215, 2.4, -0.2),
	(0.12, 0.132, 0.0, -0.25, 2.6, -0.24), (0.26, 0.142, 0.0, -0.266, 2.7, -0.27), (0.42, 0.164, 0.0, -0.285, 2.7, -0.3), (0.58, 0.215, 0.0, -0.316, 2.7, -0.3),
	(0.74, 0.286, 0.0, -0.35, 2.6, -0.32), (0.86, 0.3, 0.0, -0.355, 2.5, -0.33), (0.96, 0.26, 0.0, -0.285, 2.2, -0.32), (1.04, 0.2, 0.0, -0.18, 2.0, -0.3)]
# Broad hollows: (p, b, half length, half height, turn in degrees, depth): before the eye, its socket, behind it, and between jaw muscle and chin.
HOLLOWS = [(0.47, 0.2, 0.19, 0.12, 22, 0.05), (0.635, 0.3, 0.085, 0.066, -14, 0.04), (0.8, 0.27, 0.065, 0.09, 10, 0.032), (0.55, -0.17, 0.17, 0.07, -10, 0.014), (0.34, 0.262, 0.2, 0.05, 3, 0.02)]


def side(*pts):
	"""Places of the skull drawing in the side view (y, z), for FOLDS."""
	c, s = np.cos(np.radians(4.0)), np.sin(np.radians(4.0))
	out = []
	for p, b in pts:
		a, b = (1 - p) * LONG, (b - LEVEL) * LONG
		out.append((7.35 + a * c + b * s, 8.85 - a * s + b * c))
	return out

def loft(stations):
	"""A distance in head points (x, p, b), all in shares of LONG: rounded boxes strung along p."""
	st = np.array(stations, float)
	p = np.linspace(st[0, 0], st[-1, 0], 500)
	x, top, low, sq, lean = (monotone(st[:, 0], st[:, k], p) for k in (1, 2, 3, 4, 5))
	way = np.sign(st[0, 5])
	mid = low + (0.36 if way > 0 else 0.64) * (top - low)

	def f(Q):
		q = np.clip(Q[:, 1], p[0], p[-1])
		w, t, l, m, n, e = (np.interp(q, p, v) for v in (x, top, low, mid, sq, np.abs(lean)))
		v = Q[:, 2] - m
		h = np.where(v > 0, t - m, m - l)
		w = w * (1 - e * np.clip(v * way / h, 0, 1.2) ** 1.5)
		return ((np.abs(Q[:, 0]) / w) ** n + (np.abs(v) / h) ** n) ** (1 / n) - 1

	def d(Q):
		over = np.maximum(np.maximum(p[0] - Q[:, 1], Q[:, 1] - p[-1]), 0)
		v = f(Q)
		g = np.sqrt(sum(((f(Q + e) - v) / 2e-3) ** 2 for e in 2e-3 * np.eye(3)))
		e = np.maximum(v / np.maximum(g, 1.0), -0.12)
		return np.where(over > 0, np.hypot(np.maximum(e, 0), over), e)
	return d


def head_at(p, b):
	"""Head coordinates (a, b) in studs of a place on the skull drawing."""
	return (1 - p) * LONG, (b - LEVEL) * LONG


# The brow: one ridge from above the nostril, over the eye, to a knob behind it: (half way out, p, height over the skull there, radius).
BROW = np.array([(0.118, 0.13, 0.004, 0.02), (0.14, 0.26, 0.014, 0.03), (0.156, 0.39, 0.02, 0.037), (0.186, 0.52, 0.02, 0.043), (0.236, 0.62, 0.022, 0.046), (0.258, 0.705, 0.012, 0.042), (0.236, 0.785, -0.004, 0.036)])


def on_top(x, p):
	"""The height b of the skull's upper side at half width x."""
	d, b = loft(SKULL), np.linspace(0.6, 0.1, 501)
	return float(b[np.argmax(d(np.stack([np.full(501, x), np.full(501, p), b], 1)) < 0)])


BROW_B = np.array([on_top(x, p) + up for x, p, up, _ in BROW])


class TRex(MeatEater):
	SPECIES = "TRex"
	VARIANTS = ["Black", "Red", "Ash", "Brown"]
	SPINE = [(-13.2, 8.0, 0.07, 0.07, 0.07), (-11.0, 7.7, 0.21, 0.23, 0.25), (-8.5, 7.32, 0.4, 0.46, 0.54), (-6.0, 7.02, 0.64, 0.72, 0.95),
		(-3.6, 6.9, 0.94, 1.0, 1.5), (-1.4, 6.95, 1.18, 1.25, 1.95), (0.5, 6.95, 1.35, 1.35, 2.35), (2.4, 6.8, 1.52, 1.4, 2.6),
		(4.2, 6.85, 1.42, 1.38, 2.2), (5.5, 7.25, 1.22, 1.42, 1.8), (6.5, 7.9, 1.18, 1.42, 1.62), (7.3, 8.5, 1.12, 1.26, 1.5),
		(8.0, 8.8, 0.94, 0.86, 1.15)]
	TAIL_CUTS = (5.2, 4.2, 3.2, 2.2, 1.1)
	FORE_CUTS = (6.6, 7.6, 8.7, 9.5, 10.3, 11.0)
	RIBS = (6.6, 8.5)
	HIND = dict(x=1.08, top=(0.0, 6.4), knee=(1.2, 4.2), ankle=(-0.75, 1.95), ball=(0.2, 0.42), ground=0.7, toe=0.5, soft=(0.42, 0.3, 0.17, 0.12))
	ARM = dict(top=(0.92, 4.95, 5.85), joint=(1.1, 4.75, 5.1), foot=(1.02, 5.36, 4.86), tip=(0.95, 5.86, 4.55), soft=0.1)
	HEAD_AT, TILT, HEAD_LONG = (7.35, 8.85), 4.0, LONG
	# The lip is a wave: up under the nostril, down over the biggest teeth, up again to a corner far behind the eye.
	LIP = [head_at(p, b) for p, b in ((0.87, 0.034), (0.8, 0.052), (0.7, 0.056), (0.6, 0.028), (0.48, -0.03), (0.36, -0.068), (0.25, -0.074), (0.14, -0.05), (0.05, -0.022), (-0.08, -0.01))]
	JAW_AT = head_at(0.985, 0.05)
	MOUTH_DEPTH, MOUTH_INSET = (0.5, 0.42), 0.4
	NOSTRILS = (0.13 * LONG, *head_at(0.07, 0.232), 0.13, 0.07, 55)
	CLOSE = True
	GAPE = 24
	LID = dict(MeatEater.LID, open=27, close=21, low=-40, low_close=28)  # the upper lid cuts off the top of the eye
	SCOWL = 16  # degrees by which the lids slant down to the front
	PUPIL, SLIT, IRIS = 19, 1.0, 60
	EYE = dict(r=0.145, sink=0.4, origin=(0.3, 8.22, 9.22), aim=(0.85, 0.5, 0.0), gaze=(0.72, 0.69, -0.04))
	HEAD_LOOK = (0, 0.4, -0.35, 5.2)
	# The fold behind the corner of the mouth, one round the jaw muscle, and folds of the throat and neck.
	FOLDS = [(side((0.855, 0.05), (0.9, 0.03), (0.915, -0.03), (0.89, -0.1)), 0.17, 0.08, 1), (side((0.83, 0.1), (0.9, 0.095), (0.955, 0.04), (0.96, -0.06)), 0.13, 0.08, 1),
		(side((1.03, 0.14), (1.06, 0.0), (1.05, -0.16), (0.98, -0.3)), 0.11, 0.11, 1),
		(side((1.12, 0.14), (1.17, -0.05), (1.15, -0.24), (1.07, -0.42)), 0.1, 0.11, 1), (side((1.25, 0.1), (1.3, -0.1), (1.29, -0.32), (1.22, -0.52)), 0.09, 0.11, 1),
		# the skin sags in folds round the eye, and creases over the lip
		(side((0.725, 0.285), (0.7, 0.235), (0.65, 0.222), (0.6, 0.25)), 0.08, 0.055, 1), (side((0.765, 0.3), (0.735, 0.205), (0.66, 0.175), (0.585, 0.195)), 0.075, 0.06, 1),
		(side((0.2, 0.04), (0.27, 0.085), (0.35, 0.1), (0.43, 0.085)), 0.04, 0.06, 1)]
	NECK = dict(at=(0, 6.55, 7.95), axis=(0, 0.78, 0.63), reach=2.4)
	VOXEL = 0.062
	LO, HI = (-2.7, -13.6, -0.1), (2.7, 11.9, 10.7)
	SIZE = ((3.2, 5.0), (23, 25.2), (9.2, 10.6))
	TOE, HEEL, SOLE = 1.1, -0.5, 1.0
	SNOUT_Y = 10.0
	SCALE = 0.07
	TRIS, MAX_TRIS = 3400, 9500
	START_AIR = 0.12
	GAIT = two_legs(6.4, walk=(40, 0.66, 0.62, 0.075), run=(24, 0.5, 0.74, 0.1), flee=(20, 0.46, 0.8, 0.12), track=0.045)
	M = dict(look=14, tail=4,
		walk=dict(bob=0.02, roll=3, yaw=4, pump=2.5, tail=5, sway=0.035),
		run=dict(bob=0.022, roll=2.5, yaw=4.5, pitch=-3, neck=-6, pump=2.5, tail=5, lift=-3, jaw=-3),
		flee=dict(bob=0.028, roll=2.5, yaw=5, pitch=-4, neck=-10, pump=3, tail=6, lift=-4, jaw=-9),
		graze=dict(hips=-44, chest=-10, neck=-34, head=16, crouch=0.2, up=0.1),
		startle=dict(jump=0.055, crouch=0.07, pitch=7, neck=8),
		struggle=dict(thrash=13, pitch=5),
		exhausted=dict(crouch=0.1, pitch=-7, neck=-22, head=8))
	COATS = {
		"Black": dict(hide=rgb(70, 58, 50), back=rgb(38, 33, 31), belly=rgb(134, 112, 92), band=rgb(196, 92, 34), dark=rgb(24, 18, 16), rim=rgb(29, 22, 19),
			lid=rgb(46, 36, 30), iris=rgb(204, 142, 34), claw=rgb(52, 46, 42)),
		"Red": dict(hide=rgb(122, 58, 40), back=rgb(62, 32, 26), belly=rgb(178, 128, 98), band=rgb(52, 28, 24), dark=rgb(32, 16, 14), rim=rgb(38, 19, 17),
			lid=rgb(70, 37, 28), iris=rgb(204, 142, 34), claw=rgb(54, 42, 38)),
		"Ash": dict(hide=rgb(134, 130, 124), back=rgb(74, 72, 72), belly=rgb(188, 182, 170), band=rgb(58, 56, 58), dark=rgb(36, 34, 35), rim=rgb(43, 41, 42),
			lid=rgb(75, 72, 68), iris=rgb(204, 142, 34), claw=rgb(58, 55, 54)),
		"Brown": dict(hide=rgb(112, 80, 54), back=rgb(58, 40, 29), belly=rgb(176, 146, 110), band=rgb(46, 32, 25), dark=rgb(30, 21, 16), rim=rgb(36, 25, 19),
			lid=rgb(67, 50, 35), iris=rgb(204, 142, 34), claw=rgb(54, 45, 38)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch;
		so do head and neck, or the jaw's corner cuts a notch in the throat when the mouth opens."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.3, "thighL": 0.42, "thighR": 0.42, "hamL": 0.38, "hamR": 0.38,
				"skull": 0.3, "jaw": 0.3, "jowl": 0.3, "temple": 0.3}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((1.55, 0.92), 0.88, (0.75, 0.5), (0.51, 0.47), flat=0.7, k=0.4, lean=0.12)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.72, -1.3, 6.2), (0.62, 1.5, 1.05), rot_x(12)), 0.6, w, "torso", 0.25)
			self.add("kneecap" + s, ell((x, 1.24, 4.14), (0.52, 0.5, 0.72), rot_x(-15)), 0.4, w, "leg")
			self.add("heel" + s, ell((x, -0.84, 2.0), (0.32, 0.34, 0.42)), 0.2, w, "leg")
			a = self.arm_w(s)
			self.add("shoulder" + s, ell((sx * 0.85, 4.85, 6.15), (0.4, 0.65, 0.8), rot_x(20)), 0.4, a, "torso", 0.2)
		self.heavy_foot([(-26, 1.0), (0, 1.38), (26, 1.05)], (0.37, 0.24), (0.5, 0.18), (0.6, 0.64, 0.38), inner=(0.95, 0.3, 0.13, (0.26, 0.09)), k=0.12)
		self.arm_parts((0.36, 0.25), (0.24, 0.18), k=0.25)
		self.mitt((0.19, 0.27, 0.34), (0.42, 0.125))
		# Skull and lower jaw follow the drawing; on them the brow with its ridge to the snout, the cheekbone and the jowl.
		self.lofted("skull", SKULL, 0.05, "head")
		self.lofted("jaw", MANDIBLE, 0.025, "jaw")
		# The brow: one thick rough ridge from above the nostril, over the eye, to a knob behind it.
		self.ridge("brow", [(x, p, b) for (x, p, _, _), b in zip(BROW, BROW_B)], BROW[:, 3], 0.05)
		self.ridge("browroot", [(0.74 * x, p, b - 0.018) for (x, p, _, _), b in zip(BROW, BROW_B)], 1.15 * BROW[:, 3], 0.05)  # no gap under it
		self.ridge("socket", [(0.285, 0.775, 0.37), (0.296, 0.765, 0.3), (0.3, 0.71, 0.235)], (0.022, 0.026, 0.02), 0.04)
		self.ridge("jugal", [(0.2, 0.5, 0.09), (0.255, 0.61, 0.135), (0.312, 0.73, 0.155), (0.325, 0.87, 0.16)], (0.014, 0.028, 0.038, 0.03), 0.09)
		self.ridge("jugalroot", [(0.17, 0.5, 0.09), (0.215, 0.61, 0.135), (0.265, 0.73, 0.155), (0.28, 0.87, 0.16)], (0.02, 0.034, 0.045, 0.04), 0.05)
		self.head("temple", (0.225 * LONG, *head_at(0.93, 0.21)), (0.1 * LONG, 0.075 * LONG, 0.16 * LONG), 0.05 * LONG, pair=True)
		self.head("jowl", (0.225 * LONG, *head_at(0.9, -0.14)), (0.125 * LONG, 0.095 * LONG, 0.19 * LONG), 0.05 * LONG, "jaw", rot=-14, pair=True)

	def skin(self, ob, arm):
		"""The base's; then under the corner of the mouth the throat goes over from the neck to the jaw little by little. There the
		base gives all in front of the corner to the jaw alone, which tears a step into a throat as deep as this one."""
		super().skin(ob, arm)
		V = np.array([v.co[:] for v in ob.data.vertices])
		a, b = self.head_ab(V)
		n = len(ob.vertex_groups)
		W = np.zeros((len(V), n))
		for i, v in enumerate(ob.data.vertices):
			for g in v.groups:
				W[i, g.group] = g.weight
		free = (self.kind == BODY) & (np.abs(a - self.LIP[0][0]) < 1.0) & (b - self.lip(a) < -0.3)
		E = np.array([e.vertices[:] for e in ob.data.edges])
		E = E[(self.kind[E] == BODY).all(1)]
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

	def mitt(self, palm, claw):
		"""Both hands as one closed mitt at the end of ARM, no fingers: only two claws (length, radius) come out of its end,
		side by side. palm: radii (thickness, across, along)."""
		at, tip = np.array(self.ARM["foot"], float), np.array(self.ARM["tip"], float)
		d = unit(tip - at)
		up = unit(np.array([0, 0.75, 0.65]) - (np.array([0, 0.75, 0.65]) @ d) * d)
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(up, d), up, d], 1) * m[:, None]
			self.add("mitt" + s, ell((at + 0.62 * palm[2] * d) * m, palm, R), 0.5 * palm[0], w, "arm")
			for i, off in enumerate((0.115, -0.115)):
				q = unit(d + 0.9 * off * up)
				self.hook(f"handclaw{s}{i}", (at + 1.3 * palm[2] * d + off * up) * m, q * m, claw[0] * (1.12 - 0.1 * i), claw[1], f"LegF{s}_Hoof")

	def hook(self, name, at, out, long, r, bone):
		"""A hooked claw that thins all the way to a needle point."""
		pts = np.array([at + out * long * t + np.array([0, -0.1, -0.5]) * long * t * t for t in (-0.15, 0.25, 0.55, 0.8, 1.0)])

		def paint(P, N, C):
			t = np.clip((P - pts[0]) @ (pts[-1] - pts[0]) / ((pts[-1] - pts[0]) @ (pts[-1] - pts[0])), 0, 1)
			c = mix(np.tile(C["claw"] * 0.7, (len(P), 1)), np.minimum(C["claw"] * 1.4, 1), smoothstep(0.1, 0.95, t))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.86, r * 0.56, r * 0.27), bone, paint, 6)

	def make_eye(self, sx):
		"""The base's, turned about its line of sight: the lids slant down to the front."""
		e = super().make_eye(sx)
		ahead = unit(np.array([-sx * 0.6, 1.0, 0.0]) - (np.array([-sx * 0.6, 1.0, 0.0]) @ e["f"]) * e["f"])
		t = np.radians(self.SCOWL)
		u = unit(np.cos(t) * e["u"] + np.sin(t) * ahead)
		return dict(e, u=u, s=np.cross(e["f"], u))

	def lofted(self, name, stations, k, region):
		d = loft(stations)

		def f(P):
			a, b = self.head_ab(P)
			return LONG * d(np.stack([P[:, 0], LONG - a, b + LEVEL * LONG], 1) / LONG)
		self.add(name, f, k * LONG, self.head_w, region)

	def ridge(self, name, pts, rad, k):
		"""A low ridge on both sides through skull points (x, p, b) in shares of LONG."""
		for sx in (-1, 1):
			self.add(name, tube([self.hp(sx * x * LONG, *head_at(p, b)) for x, p, b in pts], [r * LONG for r in rad]), k * LONG, self.head_w, "head")

	def sdf(self, P):
		"""The base's, with the broad hollow in front of the eye and the shallow one behind the cheekbone."""
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 1.2) & (P[:, 1] > 6))[0]
		if len(m):  # fades out slowly with the depth, or it would open a gap under the skin
			d[m] += (LONG * self.hollow(P[m]) - 0.18 * self.rough(P[m])) * smoothstep(1.2, 0.0, np.abs(d[m]))
		return d

	def rough(self, P):
		"""Uneven lumps of the brow ridge, broad and without order, -0.5..0.5."""
		a, b = self.head_ab(P)
		q, v = 1 - a / LONG, b / LONG + LEVEL
		on = smoothstep(0.09, 0.03, np.abs(v - self.brow_at(q))) * smoothstep(0.12, 0.3, q) * smoothstep(0.88, 0.8, q) * smoothstep(0.05, 0.1, np.abs(P[:, 0]) / LONG)
		return on * (fbm(np.abs(P * (1, 0, 0)) * 0.8 + P * (0, 1, 1), 2.6, 3, 14) - 0.5) * 1.6

	@staticmethod
	def brow_at(q):
		return np.interp(q, BROW[:, 1], BROW_B + 0.6 * BROW[:, 3])

	def hollow(self, P):
		"""Depth of the hollows of the face, in shares of LONG."""
		a, b = self.head_ab(P)
		p, b, out = 1 - a / LONG, b / LONG + LEVEL, np.zeros(len(P))
		for p0, b0, rp, rb, turn, deep in HOLLOWS:
			c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
			u, v = (p - p0) * c + (b - b0) * s, (b - b0) * c - (p - p0) * s
			out += deep * np.exp(-2.6 * ((u / rp) ** 2 + (v / rb) ** 2))
		return out * smoothstep(0.03, 0.09, np.abs(P[:, 0]) / LONG)

	# (place from the corner to the middle of the snout, length, radius, tilt along the lip): uneven, the biggest a third back.
	UPPER = [(0.3, 0.13, 0.06, 0.2), (0.352, 0.2, 0.074, -0.05), (0.405, 0.31, 0.088, 0.22), (0.462, 0.24, 0.08, 0.0), (0.518, 0.47, 0.106, 0.16), (0.58, 0.36, 0.098, -0.12), (0.638, 0.54, 0.11, 0.1),
		(0.7, 0.3, 0.09, 0.24), (0.752, 0.42, 0.098, -0.06), (0.805, 0.22, 0.078, 0.18), (0.85, 0.3, 0.076, -0.1), (0.893, 0.2, 0.066, 0.12), (0.935, 0.27, 0.07, -0.06), (0.978, 0.19, 0.06, 0.1)]
	LOWER = [(0.36, 0.14, 0.062, 0.1), (0.425, 0.24, 0.076, -0.1), (0.49, 0.19, 0.072, 0.15), (0.555, 0.32, 0.09, 0.0), (0.622, 0.24, 0.082, 0.2), (0.69, 0.38, 0.096, -0.1), (0.76, 0.27, 0.084, 0.12),
		(0.83, 0.38, 0.088, 0.0), (0.895, 0.22, 0.068, 0.15), (0.955, 0.3, 0.07, -0.05)]

	def extras(self):
		for up, row in ((True, self.UPPER), (False, self.LOWER)):
			for i, (q, h, w, tilt) in enumerate(row):
				for sx in (-1, 1):
					self.fang(up, q + 0.007 * sx * np.sin(7 * i + up), h * (1 + 0.12 * sx * np.sin(5 * i + 1)), w, sx, tilt + 0.06 * sx * np.sin(3 * i))
		self.tongue(1.0, 3.05, 0.36)
		self.cheeks()
		self.brow_spikes()

	# Along the brow ridge from the snout to behind the eye: (p, length, radius), in studs. Few, uneven and well apart.
	SPIKES = [(0.33, 0.17, 0.085), (0.395, 0.2, 0.1), (0.465, 0.22, 0.11), (0.54, 0.24, 0.12), (0.615, 0.25, 0.125), (0.69, 0.25, 0.125), (0.762, 0.22, 0.115), (0.825, 0.17, 0.1)]

	def brow_spikes(self):
		"""Short, stout points of horn that stand on the brow and lean back a little, as on the film T. rex."""
		def paint(P, N, C):
			t = np.clip(self.sdf(P) / 0.4, 0, 1)
			c = mix(np.tile(C["hide"] * 0.9, (len(P), 1)), np.tile(0.55 * C["belly"] + 0.45 * rgb(196, 180, 146), (len(P), 1)), smoothstep(0.0, 0.45, t))
			return c * (0.8 + 0.3 * smoothstep(-0.3, 0.9, N[:, 2]) + 0.3 * (noise3(np.abs(P) * (9, 9, 3)) - 0.5))[:, None]
		for i, (p, long, r) in enumerate(self.SPIKES):
			x, b, thick = (float(np.interp(p, BROW[:, 1], v)) for v in (BROW[:, 0], BROW_B, BROW[:, 3]))
			for sx in (-1, 1):
				root = self.hp(sx * (x + 0.35 * thick) * LONG, *head_at(p, b + 0.35 * thick))
				out = unit(np.array([0.75 * sx, 0, 0]) + 0.65 * self.UP - 0.3 * self.FWD)
				T = np.linspace(0, 0.8, 81)  # from where the skin ends
				low = np.nonzero(self.sdf(root + T[:, None] * out) < 0)[0]
				root = root + (T[low[-1]] if len(low) else 0) * out
				pts = [root - 1.3 * r * out, root + 0.35 * long * out, root + 0.72 * long * out - 0.05 * long * self.FWD, root + long * out - 0.16 * long * self.FWD]
				self.spike(f"brow{i}", pts, (1.25 * r, 0.85 * r, 0.4 * r), "Head", paint, 5, (np.cross(out, self.FWD), 0.8))

	def fang(self, upper, q, h, r, sx, tilt):
		"""A tooth `h` studs long, thick and bent like a banana, its point towards the throat. An upper one grows out of the lip's
		inner side and hangs down in front of the lower jaw, close to its skin; a lower one stands behind the upper lip."""
		p, into = self.rim_at(q, sx)
		up = -1.0 if upper else 1.0
		back = unit(np.cross(into, self.UP) * (1 if np.cross(into, self.UP) @ self.FWD < 0 else -1))  # along the lip, away from the snout
		pts = []
		for t in (-0.3, 0.0, 0.38, 0.72, 1.0):
			at = p + self.UP * up * t * h + back * h * (tilt * t + 0.14 * max(t, 0) ** 2 - 0.1 * np.sin(np.pi * np.clip(t, 0, 1))) + into * ((0.95 * r if t < 0 else -0.05 * r) if upper else 0.17)
			if upper and t > 0:
				line = at - np.linspace(-1.5 * r, 0.4, 96)[:, None] * into
				free = np.nonzero(self.sdf(line) > r * (0.45 if t < 1 else 0.2))[0]
				at = line[free[0]] if len(free) else at
			pts.append(at)
		pts = np.array(pts)
		dull = 0.9 + 0.12 * np.sin(11 * q + sx)

		def paint(P, N, C):
			t = np.clip(up * ((P - pts[1]) @ self.UP) / h, -0.4, 1)
			c = mix(np.tile(rgb(92, 62, 38), (len(P), 1)), rgb(196, 162, 104), smoothstep(-0.08, 0.42, t))
			c = mix(c, rgb(212, 186, 136), smoothstep(0.45, 1.0, t))
			return c * dull * (0.82 + 0.32 * fbm(P * (1, 1, 0.25), 9, 2, 5))[:, None]
		self.spike("toothU" if upper else "toothL", pts, (r, r * 1.08, r * 0.86, r * 0.48), "Head" if upper else "Jaw", paint, 5, uv=0.8)

	def tongue(self, a0, a1, wide, n=10):
		"""A thick tongue with a furrow down its middle, raised off the floor of the mouth and rounded at its tip."""
		V, F = [], []
		stations = ((0.0, 0.9, 0.7), (0.2, 1.0, 0.95), (0.45, 1.05, 1.0), (0.7, 0.98, 0.9), (0.88, 0.74, 0.68), (1.0, 0.36, 0.36))
		for t, w, high in stations:
			a = a0 + (a1 - a0) * t
			b = float(self.lip(np.array([a]))[0]) - 0.09 + 0.04 * t
			for j in range(n):
				q = 2 * np.pi * (j + 0.5) / n
				x, z = np.cos(q), np.sin(q)
				if z > 0:
					z *= 1 - 0.34 * np.exp(-(x / 0.4) ** 2)
				V.append(self.hp(w * wide * x, a, b + 0.17 * high * z))
		m = len(stations)
		for i in range(m - 1):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [tuple(range(n - 1, -1, -1)), tuple((m - 1) * n + j for j in range(n))]

		def paint(P, N, C):
			a, _ = self.head_ab(P)
			c = mix(rgb(112, 48, 54), rgb(176, 92, 94), smoothstep(a0, a0 + 0.7 * (a1 - a0), a))
			c = mix(c, rgb(98, 40, 46), 0.6 * np.exp(-(P[:, 0] / 0.05) ** 2) * smoothstep(0, 0.5, N @ self.UP))
			return c * (0.8 + 0.2 * smoothstep(0, 1, N @ self.UP) + 0.16 * (fbm(P, 7, 3, 8) - 0.5))[:, None]
		self.piece("tongue", V, F, "Jaw", paint, 1.0)

	CHEEK_TO = 0.36  # share of the way from the corner to the snout over which skin is stretched between the jaws

	def cheeks(self):
		"""The pink skin stretched between the jaws at the corners of the open mouth; shut, it lies folded inside the lips."""
		cols, rows = 7, 5
		self.cheek_w = {}
		corner = self.LIP[0][0]
		for sx in (-1, 1):
			V, W = [], []
			for skin in (0.0, 0.02):
				for i in range(cols):
					for j in range(rows):
						t = j / (rows - 1)
						q = self.CHEEK_TO * i / (cols - 1) * (1 - 0.42 * np.sin(np.pi * t) * (i / (cols - 1)))
						p, into = self.rim_at(max(q, 0.004), sx)
						V.append(p + into * (0.05 + skin + 0.13 * np.sin(np.pi * t) * i / (cols - 1)) + self.UP * 0.05 * (1 - 2 * t))
						u = float(smoothstep(0.0, self.CHEEK * (self.HEAD_LONG - corner), self.head_ab(p)[0] - corner))
						h = (1 - 0.5 * (1 - u)) * (1 - t) + 0.5 * (1 - u) * t
						W.append({"Head": h, "Jaw": 1 - h})
			F, n = [], cols * rows
			for i in range(cols - 1):
				for j in range(rows - 1):
					a = i * rows + j
					F += [(a, a + 1, a + rows + 1, a + rows), (n + a, n + a + rows, n + a + rows + 1, n + a + 1)]
			for j in range(rows - 1):
				a = (cols - 1) * rows + j
				F.append((a, a + 1, n + a + 1, n + a))

			def paint(P, N, C):
				a, b = self.head_ab(P)
				c = mix(rgb(150, 78, 80), rgb(112, 50, 56), smoothstep(corner + 0.5, corner + 1.2, a))
				return c * (0.72 + 0.56 * fbm(P * (1, 1.6, 0.8), 6, 3, 17))[:, None]
			self.cheek_w[len(self.pieces)] = W
			self.piece("tonguecheek", V, F, "Head", paint, 1.4)

	def body_mesh(self):
		"""The base's repair closes up edges of folded triangles, which tears the skin in the tight creases round the brow. Here
		they are smoothed flat between their neighbours instead."""
		ob = Dino.body_mesh(self)
		me = ob.data
		V = np.array([v.co[:] for v in me.vertices])
		F = np.array([tuple(p.vertices) for p in me.polygons if len(p.vertices) == 3 and self.kind[p.vertices[0]] == BODY])
		pairs = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
		beside, faces = [[] for _ in V], {}
		for i, j in pairs.tolist():
			beside[i].append(j)
			beside[j].append(i)
		for k, f in enumerate(F.tolist()):
			for i, j in zip(f, f[1:] + f[:1]):
				faces.setdefault((min(i, j), max(i, j)), []).append(k)
		edges = np.array([ks for ks in faces.values() if len(ks) == 2])

		def folded():
			"""Triangles that lie back over a neighbour, or needles without an area."""
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			long = np.linalg.norm(n, axis=1)
			n = n / np.maximum(long, 1e-12)[:, None]
			sharp = edges[(n[edges[:, 0]] * n[edges[:, 1]]).sum(1) < 0.0]
			return np.unique(sharp)
		count = []
		for turn in range(60):
			bad = folded()
			count.append(len(bad))
			move = [i for i in np.unique(F[bad]) if V[i, 2] > 0.004] if len(bad) else []
			if not move:
				break
			if turn > 10:  # still caught: their neighbours give way too
				move = sorted({j for i in move for j in [i, *beside[i]] if V[j, 2] > 0.004})
			V[move] = 0.4 * V[move] + 0.6 * np.array([V[beside[i]].mean(0) for i in move])
		print(f"body: folded triangles {count[0]}, {count[-1]} left after {len(count)} turns", flush=True)
		me.vertices.foreach_set("co", V.ravel())
		me.update()
		return self.even(ob)

	def even(self, ob):
		"""Thinning out leaves the two sides of the head different: the left half of the skin is mirrored over to the right."""
		me = ob.data
		V, faces = np.array([v.co[:] for v in me.vertices]), [tuple(p.vertices) for p in me.polygons]
		skin = self.kind == BODY
		bm = bmesh.new()
		at = {i: bm.verts.new(V[i]) for i in np.nonzero(skin)[0]}
		for f in faces:
			if skin[f[0]]:
				bm.faces.new([at[i] for i in f])
		bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0), plane_no=(1, 0, 0), dist=0.012, clear_inner=True)
		for v in bm.verts:
			if abs(v.co.x) < 0.0121:
				v.co.x = 0
		bmesh.ops.triangulate(bm, faces=bm.faces)
		bm.verts.index_update()
		H, T = np.array([v.co[:] for v in bm.verts]), [tuple(v.index for v in f.verts) for f in bm.faces]
		bm.free()
		n, new, twin = len(H), list(H), np.arange(len(H))
		for i in np.nonzero(H[:, 0] > 0)[0]:
			twin[i] = len(new)
			new.append(H[i] * (-1, 1, 1))
		body = T + [tuple(int(twin[i]) for i in f[::-1]) for f in T if any(H[i, 0] > 0 for i in f)]
		rest = np.nonzero(~skin)[0]
		to = {int(i): len(new) + k for k, i in enumerate(rest)}
		out = bpy.data.meshes.new("Body")
		out.from_pydata([tuple(map(float, v)) for v in [*new, *V[rest]]], [], body + [tuple(to[i] for i in f) for f in faces if not skin[f[0]]])
		self.kind = np.concatenate([np.full(len(new), BODY), self.kind[rest]])
		self.side = np.concatenate([np.full(len(new), "", dtype=self.side.dtype), self.side[rest]])
		ob.data = out
		print(f"body: mirrored, {len(body)} triangles", flush=True)
		return ob

	def build_mesh(self):
		ob = super().build_mesh()
		for k, W in self.cheek_w.items():
			self.fixed.update(zip(np.nonzero(self.kind == PIECE + k)[0].tolist(), W))
		return ob

	def detail(self, P):
		"""Hands, feet, brow, tail and the front of the snout keep more of their triangles."""
		hand = np.linalg.norm(P * np.array([0, 1, 1]) - (0, 5.5, 4.8), axis=1)
		k = np.minimum(super().detail(P), 0.2 + 0.8 * smoothstep(0.8, 1.15, hand))
		a, b = self.head_ab(P)
		q, v = 1 - a / LONG, b / LONG + LEVEL
		for p0, b0, reach in ((0.69, 0.36, 0.24), (0.04, 0.1, 0.2), (0.87, 0.0, 0.12)):
			k = np.minimum(k, 0.1 + 0.9 * smoothstep(0.7, 1.3, np.hypot(q - p0, v - b0) / reach))
		k = np.minimum(k, 0.3 + 0.7 * smoothstep(-7, -4.5, P[:, 1]))  # or the end of the tail is thinned away altogether
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.6, 1.1, P[:, 2]))

	def uv_scale(self, c):
		return 1.0 + 0.5 * (super().uv_scale(c) - 1)

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail rises as the body tips, but does not stand on end
			for i, k in enumerate((0.3, 0.15, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":  # a heavy hop: the toes hardly hang
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=-0.02 * self.HIP * air, dz=0.01 * self.HIP * air, pitch=-6 * air, blend=0.1 * self.HIP)
		return super().leg_target(clip, t, f, key, leg, P)

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The base's, but the claws of the hands are held against everything except the arms: they are stiffly joined to fingers so
		thin that the base can't tell the inside from the outside of one, and reports a claw standing in front of its own finger.
		Nor can it beside the fold under the brow: whether the brow's points stand out of the skin is counted along rays."""
		own = [(k, p, p["name"]) for k, p in enumerate(self.pieces) if p["name"].startswith(("handclaw", "brow"))]
		for _, p, name in own:
			p["name"] = "tooth" + name  # a name the base passes over
		try:
			bad = super().self_check(clips, every)
		finally:
			for _, p, name in own:
				p["name"] = name
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == BODY
		free = body.copy()
		free[body] = self.regions(rest[body]) != "arm"
		faces = [tuple(p.vertices) for p in self.ob.data.polygons if all(free[i] for i in p.vertices)]
		claws = np.nonzero(np.isin(self.kind, [PIECE + k for k, _, name in own if name.startswith("handclaw")]))[0]
		skin = BVHTree.FromPolygons(rest.tolist(), [tuple(p.vertices) for p in self.ob.data.polygons if all(body[i] for i in p.vertices)])

		def inside(p, d):
			p, d, n = Vector(p), Vector(d).normalized(), 0
			while (hit := skin.ray_cast(p, d)[0]) is not None:
				p, n = hit + 1e-4 * d, n + 1
			return n % 2 == 1
		tips = [(name, rest[np.nonzero(self.kind == PIECE + k)[0][-1]]) for k, _, name in own if name.startswith("brow")]
		for name, tip in tips:  # they move with the head as one: at rest says it all
			if sum(inside(tip, d) for d in ((0.3 * np.sign(tip[0]), 0.2, 1), (np.sign(tip[0]), 0.3, 0.4), (0.1, 1, 0.7))) > 1:
				bad.append(f"{name} ends inside the skin")
				print("  WRONG " + bad[-1], flush=True)
		print(f"  brow: {len(tips)} points stand out of the skin or are listed above", flush=True)
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			deep = 0.0
			for f in range(0, self.CLIPS[clip] + 1, 2 * every):
				V = self.pose_verts(clip, f)
				tree = BVHTree.FromPolygons(V.tolist(), faces)
				for i in claws:
					at, nrm, _, dist = tree.find_nearest(Vector(V[i]))
					if (Vector(V[i]) - at).dot(nrm) < 0:
						deep = max(deep, dist)
			if deep > 0.012 * self.HIP:
				bad.append(f"{clip}: a claw of the hand is {deep:.2f} inside the body")
				print("  WRONG " + bad[-1], flush=True)
		print(f"  hands: {len(claws)} points of their claws held against {len(faces)} faces of the body", flush=True)
		return bad

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.55, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.7, 4, 2) - 0.5)
		a, b = self.head_ab(P)
		head = np.isin(region, ["head", "jaw"]) | ((region == "torso") & self.in_face(P))  # the throat with them
		on = smoothstep(0.0, 0.8, a) * head
		h = mix(h[:, None], (b / 0.75 + 0.24)[:, None], on)[:, 0]
		limb = np.where(head, 0.0, smoothstep(0.0, 0.6, self.once("off", P, lambda: self.trunk(P))))
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		col = np.tile(C["hide"], (len(P), 1))
		low = smoothstep(-0.3, -0.95, h + 0.7 * wob + 0.3 * wild)
		col = mix(col, C["belly"], np.maximum((0.8 - 0.42 * on) * low * (1 - limb), 0.45 * inner * limb * smoothstep(1.5, 3.5, z)))
		# Broad soft stripes from the back down the flanks and thighs, narrower to the end of the tail.
		q = s * self.trunk.L[-1]
		stripe = bands(q + 1.8 * wob + 0.5 * wild + 0.4 * h, 3.0, 0.46 + 0.2 * np.clip(-h, -0.6, 0.6), 0.4)
		where = smoothstep(-0.95, -0.35, h + 0.5 * wob) * smoothstep(1.02, 0.55, h + 0.3 * wild) * smoothstep(2.4, 4.4, z + wob) * (1 - on)
		col = mix(col, C["band"], 0.85 * stripe * where)
		col = mix(col, C["back"], 0.88 * smoothstep(0.35, 0.95, h + 0.7 * wob + 0.3 * wild) * (1 - 0.7 * limb))
		# The face: dark over the snout and round the eye, a warm streak along the cheek.
		cheek = on * smoothstep(0.42, 0.1, np.abs(b + 0.12 + 0.25 * wild)) * smoothstep(2.5, 1.2, a + 1.2 * wob)
		col = mix(col, C["band"], 0.28 * cheek)
		q, v = 1 - a / LONG, b / LONG + LEVEL
		ridge = on * smoothstep(0.05, 0.012, np.abs(v - self.brow_at(q))) * smoothstep(0.17, 0.45, q) * smoothstep(0.86, 0.76, q)
		ridge = ridge * smoothstep(0.05, 0.1, np.abs(x) / LONG)
		col = col * (1 + ridge * (0.25 + 0.9 * self.once("rough", P, lambda: self.rough(P))))[:, None]
		# Cheekbone and jaw muscle catch the light; the lip under the bone and the cleft in front of the muscle lie dark.
		w = np.abs(x) / LONG
		bone = v - np.interp(q, (0.5, 0.61, 0.73, 0.86), (0.1, 0.145, 0.165, 0.17))
		cheekbone = on * smoothstep(0.46, 0.6, q) * smoothstep(0.93, 0.84, q) * smoothstep(0.12, 0.18, w)
		col = col * (1 + cheekbone * (0.26 * np.exp(-(bone / 0.03) ** 2) - 0.2 * np.exp(-((bone + 0.062) / 0.026) ** 2)))[:, None]
		col = mix(col, C["dark"], 0.2 * on * np.clip(self.hollow(P) / 0.05, 0, 1) ** 1.3)
		# A dark wrinkled ring lies round the eye, softly edged.
		eye = np.min([np.linalg.norm(P - e["c"], axis=1) / e["r"] for e in self.eyes.values()], 0)
		wave = np.minimum(eye + 0.9 * wild, 9)
		col = mix(col, C["dark"], on * smoothstep(3.6, 1.5, wave) * (0.5 + 0.34 * np.cos(7.5 * wave)))
		col = mix(col, C["back"], 0.75 * smoothstep(2.6, 0.7, z + 1.5 * wob) * limb)
		return col * (1 + 0.32 * wob + 0.26 * wild)[:, None]


if __name__ == "__main__":
	main(TRex)
