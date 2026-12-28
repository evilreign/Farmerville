"""Farmerville woolly rhino generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/woolly_rhino.py --preview     # options in gem_common.py

Coelodonta antiquitatis, the woolly rhinoceros of the Ice Age steppe, after museum models, the Crane skull and living white rhinos.
SIZE_LINE
Head without the horns 0.57 of the height at the hump, carried nose down below the line of the back; eye half-way along it, just behind
the second horn; mouth a quarter of the head long; front horn 0.9 of the head, half as thick as it is deep; ears a fifth of the head.

SPEED_LINE
Startle: a snort and a stiff-legged hop; Graze: the horn sweeps the snow aside, then the wide lips crop; Struggle: it hooks the horn up.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import jpeg_images  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from skin_detail import fbm, folds, fur, noise  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

# Legs of the right side: x, then (y, z). The front one bends at the wrist (forward), the back one at the hock (backward).
FRONT = dict(x=1.04, top=(1.5, 4.0), joint=(1.8, 1.98), foot=(1.56, 0.65), ground=1.64)
BACK = dict(x=1.04, top=(-3.1, 4.1), joint=(-3.9, 2.2), foot=(-3.46, 0.65), ground=-3.38)
TAIL = [(-4.85, 5.0), (-5.12, 4.7), (-5.22, 4.15), (-5.25, 3.6), (-5.27, 3.1)]

# The head is drawn level, y forwards from the joint with the neck, and carried nose down.
HEAD_AT, HEAD_TILT = np.array((0, 3.3, 5.35)), rot_x(-38)
HINGE = np.array((0, 3.0, -0.73))  # the corner of the mouth, where the jaw turns
GAPE = 20  # degrees the mouth is modelled open; skin folds it shut

TONGUE, TOOTH, HORN, EAR = 4, 5, 6, 7  # vertex kinds after those of zone6_common


def to_head(P):
	return (np.asarray(P, float) - HEAD_AT) @ HEAD_TILT


def from_head(p):
	return np.asarray(p, float) @ HEAD_TILT.T + HEAD_AT


def lip_z(H):
	"""Height of the closed lips, head units: turned down a little at the corner, and the upper lip hangs in front."""
	y = H[:, 1]
	return -0.75 + 0.05 * smoothstep(3.0, 3.4, y) - 0.03 * smoothstep(3.6, 4.05, y)


def swing(H, deg):
	"""Turns points of the head about the corner of the mouth; + shuts."""
	return (H - HINGE) @ rot_x(deg).T + HINGE


def path(pts, n):
	"""n points on a smooth curve through pts, each with as many numbers as they have."""
	x = np.linspace(0, len(pts) - 1, n)
	return np.array([[spline(v, [(i, p[a]) for i, p in enumerate(pts)]) for a in range(len(pts[0]))] for v in x])


def loft(P, rows, n=2.4):
	"""Distance to a body drawn by its outlines: rows of (y, half width, top, bottom), a rounded box of power n across."""
	K = np.array(rows)
	y = np.linspace(K[0, 0], K[-1, 0], 160)
	a, top, low = (np.interp(P[:, 1], y, [spline(v, [(q[0], q[i]) for q in rows]) for v in y]) for i in (1, 2, 3))
	b, x, z = np.maximum(top - low, 0.04) / 2, np.abs(P[:, 0]), np.abs(P[:, 2] - (top + low) / 2)
	a = np.maximum(a, 0.02)
	u, v = np.maximum(x / a, 1e-4), np.maximum(z / b, 1e-4)
	k = (u ** n + v ** n) ** (1 / n)
	g = np.hypot((u / k) ** (n - 1) / a, (v / k) ** (n - 1) / b)
	return np.maximum(np.maximum((k - 1) / g, K[0, 0] - P[:, 1]), P[:, 1] - K[-1, 0])


# The head's outlines, a long wedge: the crown high at the back, a dip before the second horn, a low broad bridge and a square muzzle;
# a deep cheek, and a jaw that rises to the chin. (y, half width, top, bottom)
SKULL = [(-0.5, 0.42, 0.42, -0.7), (-0.2, 0.6, 0.62, -0.95), (0.2, 0.73, 0.62, -1.1), (0.7, 0.81, 0.46, -1.15), (1.2, 0.84, 0.32, -1.15), (1.7, 0.78, 0.27, -1.1),
	(2.2, 0.71, 0.28, -1.0), (2.7, 0.65, 0.26, -0.94), (3.1, 0.62, 0.3, -0.9), (3.5, 0.61, 0.3, -0.9), (3.75, 0.59, 0.2, -0.9), (3.93, 0.56, 0.03, -0.92),
	(4.07, 0.5, -0.17, -0.9), (4.14, 0.36, -0.34, -0.8)]
JAW = [(-0.4, 0.5, -0.3, -1.25), (0.2, 0.62, -0.3, -1.62), (0.8, 0.66, -0.3, -1.72), (1.4, 0.62, -0.3, -1.62), (2.0, 0.57, -0.35, -1.46), (2.6, 0.55, -0.4, -1.3),
	(3.1, 0.56, -0.4, -1.2), (3.5, 0.55, -0.4, -1.17), (3.8, 0.55, -0.4, -1.18), (4.0, 0.52, -0.45, -1.16), (4.12, 0.4, -0.5, -1.06)]
NOSTRIL = np.array([(0.65, 3.83, -0.27, 0.085), (0.675, 3.76, -0.2, 0.08), (0.695, 3.67, -0.15, 0.06), (0.7, 3.58, -0.14, 0.035), (0.69, 3.5, -0.17, 0.012)])  # a comma, its tail up and back


def curve(base, start, turn, length, n):
	"""The line of a horn in the head's plane: from base (y, z) at `start` degrees over the nose, bending back by `turn` degrees."""
	k = (np.arange(200) + 0.5) / 200
	a = np.radians(start + turn * k)
	C = np.concatenate([[(0.0, 0.0)], np.cumsum(np.stack([np.cos(a), np.sin(a)], 1), 0) * length / 200]) + np.array(base)
	return C[np.round(np.linspace(0, 200, n)).astype(int)]


# line, then half the depth (front to back) and half the thickness (side to side) along it: blades, not cones
HORNS = [
	dict(line=curve((3.32, 0.12), 66, 60, 3.75, 41), deep=[0.52, 0.47, 0.4, 0.33, 0.25, 0.16, 0.02], thick=[0.31, 0.25, 0.2, 0.165, 0.13, 0.09, 0.012], rings=11, sides=14),
	dict(line=curve((2.27, 0.1), 92, 26, 1.5, 41), deep=[0.36, 0.3, 0.235, 0.16, 0.02], thick=[0.23, 0.18, 0.135, 0.09, 0.012], rings=6, sides=12),
]


def horn_blade(q):
	"""A closed horn: vertices (head units), faces."""
	n, m = q["rings"], q["sides"]
	k = np.linspace(0, 1, n + 1)
	L = np.stack([np.interp(k, np.linspace(0, 1, 41), q["line"][:, i]) for i in (0, 1)], 1)
	T = np.gradient(L, axis=0)
	V, F = [], []
	for i in range(n):
		t = unit(T[i])
		at = lambda v: spline(k[i] * (len(v) - 1), list(enumerate(v)))
		d, w = at(q["deep"]), at(q["thick"])
		for j in range(m):
			a = TAU * j / m
			u, x = math.cos(a), math.sin(a)
			x = math.copysign(abs(x) ** 1.15, x)  # a rather keen front and back edge
			V.append((w * x, L[i, 0] + d * u * t[1], L[i, 1] - d * u * t[0]))
	V += [(0, L[0, 0], L[0, 1]), (0, *L[-1])]
	for i in range(n - 1):
		for j in range(m):
			F.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
	for j in range(m):
		F += [(n * m, (j + 1) % m, j), (n * m + 1, (n - 1) * m + j, (n - 1) * m + (j + 1) % m)]
	return outward(np.array(V), F)


def outward(V, F):
	"""Faces turned so that the closed shape is right side out."""
	vol = sum(np.dot(V[f[0]], np.cross(V[f[i]], V[f[i + 1]])) for f in F for i in range(1, len(f) - 1))
	return V, F if vol > 0 else [f[::-1] for f in F]


def tongue(line, wide, thick):
	"""A flat tongue along line (y, z), head units: vertices, faces."""
	m, V, F = 10, [], []
	for (y, z), w in zip(line, wide):
		V += [(w * math.cos(TAU * j / m), y, z + thick * math.sin(TAU * j / m)) for j in range(m)]
	V += [(0, line[0][0] - 0.03, line[0][1]), (0, line[-1][0] + 0.08, line[-1][1])]
	n = len(line)
	F += [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]
	for j in range(m):
		F += [(n * m, (j + 1) % m, j), (n * m + 1, (n - 1) * m + j, (n - 1) * m + (j + 1) % m)]
	return outward(np.array(V), F)


def ear_axes(sx):
	"""Root, tip and the axes (across, open side) of an ear, head units."""
	a, b = np.array((sx * 0.58, 0.1, 0.4)), np.array((sx * 0.96, -0.28, 1.0))
	d = unit(b - a)
	n = np.array((sx * 0.55, 0.75, 0.35))
	n = unit(n - (n @ d) * d)
	return a, b, np.cross(d, n), n


def ear_leaf(sx):
	"""A narrow leaf rolled into a cup, thick enough to have two sides: vertices (head units), faces."""
	a, b, s, n = ear_axes(sx)
	V, F, W = [], [], 7
	rows = [(0.0, 0.13, 0.15), (0.16, 0.165, 0.2), (0.36, 0.195, 0.21), (0.56, 0.19, 0.17), (0.75, 0.15, 0.1), (0.9, 0.09, 0.035), (0.97, 0.045, 0.01)]
	for t, w, cup in rows:
		c = a + t * (b - a)
		u = np.linspace(-1, 1, W)
		inner = [c + s * w * q + n * (cup * (abs(q) ** 2 - 0.75) + 0.02) for q in u]
		outer = [c + s * w * 1.02 * q - n * (cup * (1.55 - 0.9 * abs(q) ** 2 - 0.25) + 0.03 * (1 - q * q)) for q in u[-2:0:-1]]
		V += inner + outer
	m = 2 * W - 2
	for i in range(len(rows) - 1):
		for j in range(m):
			F.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
	V += [a - 0.1 * (b - a), b]
	e = (len(rows) - 1) * m
	for j in range(m):
		F += [(len(V) - 2, (j + 1) % m, j), (len(V) - 1, e + j, e + (j + 1) % m)]
	return outward(np.array(V), F)


NECK_A, NECK_B = (0, 1.7, 5.25), (0, 3.4, 4.85)


def torso_w(P):
	"""Weights of the whole trunk, neck included, by position alone, so nothing tears where its parts meet."""
	x, y, z = P.T
	wh = smoothstep(-0.8, -2.6, y)
	wc = smoothstep(-0.4, 1.3, y)
	mid = 1 - wh - wc
	rib = 0.75 * smoothstep(0.65, 1.55, np.abs(x)) * smoothstep(2.0, 0.4, np.abs(y + 1.04)) * smoothstep(6.0, 4.8, z)
	t = seg_t(P, (0, 1.3, 5.2), (0, 3.85, 4.5))
	nk, hd = smoothstep(0.05, 0.6, t), 0.85 * smoothstep(0.5, 1.0, t)
	wc = wc * (1 - rib)
	return {"Hips": wh * (1 - rib), "Spine": mid * (1 - rib), "Chest": wc * (1 - nk) * (1 - hd), "Neck": wc * nk * (1 - hd), "Head": wc * hd,
		"FlankL": rib * (x < 0), "FlankR": rib * (x > 0)}


def plate_w(leg):
	"""A shoulder or haunch: the trunk's weights, going over to the leg further down."""
	def f(P):
		w = 0.1 + 0.5 * smoothstep(4.5, 2.7, P[:, 2])
		return {**{b: v * (1 - w) for b, v in torso_w(P).items()}, leg: w}
	return f


class WoollyRhino(GemAnimal):
	SPECIES = "WoollyRhino"
	VARIANTS = ["Brown", "Ginger", "Sandy", "Dark"]
	CLIPS = {"Idle": 72, "Walk": 32, "Run": 16, "Graze": 120, "Startle": 34, "Flee": 13, "Struggle": 28, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.68, exc=2.2, lift=0.4, flex=28, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.42, exc=2.6, lift=0.66, flex=52, phase={"BL": 0.0, "FR": 0.03, "BR": 0.5, "FL": 0.53}),
		"Flee": dict(duty=0.33, exc=3.3, lift=0.85, flex=66, phase={"BL": 0.0, "BR": 0.11, "FL": 0.45, "FR": 0.57}),
	}
	VOXEL = 0.045
	TRIS = 3400
	MAX_TRIS = 14500  # with the hair
	MAX_KB = 7168
	TEX_RES = 2048
	LO, HI = (-2.5, -6.2, -0.1), (2.5, 8.7, 7.7)
	SIZE = ((3.7, 4.6), (12.4, 13.8), (7.0, 7.8))
	# The opening between the lids, seen along the gaze, in eye radii: to the front corner, to the back one, up and down; how
	# far the front corner hangs (degrees), and how high the rim of skin stands (times the ball).
	ALMOND, SLANT, RIM = (1.02, 0.95, 0.47, 0.42), 24, 1.165
	TOE, HEEL, SHIFT_MAX, SOLE = 0.62, -0.55, 0.39, 0.85
	SNOUT_Y, SNOUT_MAX = 5.6, 0.45
	IRIS = 38
	SQUINT_COVER = (0.35, 0.72)
	EYE = dict(r=0.135, sink=0.86, origin=tuple(from_head((0.05, 1.86, -0.2))), aim=(0.97, 0.2, 0.08), gaze=(0.88, 0.46, 0.0))
	LID = dict(open=40, low=-42, close=43, low_close=14, angry=12)
	LID_KIT = dict(cover=0.44, rise=0.30, angry=12, thick=(1.12, 1.06), strip=0.6, margin=10)
	NECK = dict(at=(0, 2.9, 4.9), axis=(0, 1, -0.2), reach=2.5)
	HEAD_LOOK = (0, 0.1, 0.05, 4.6)
	START_AIR = 0.2

	# -- anatomy --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.8, 0), None),
			"Hips": ((0, -3.0, 4.7), (0, -1.3, 4.8), "Root"),
			"Spine": ((0, -1.3, 4.8), (0, 0.6, 4.9), "Hips"),
			"Chest": ((0, 0.6, 4.9), (0, 2.1, 5.1), "Spine"),
			"Neck": ((0, 2.1, 5.1), tuple(HEAD_AT), "Chest"),
			"Head": (tuple(HEAD_AT), tuple(from_head((0, 3.6, 0))), "Neck"),
			"Jaw": (tuple(from_head(HINGE)), tuple(from_head((0, 3.9, -0.8))), "Head"),
		}
		for s, sx in SIDES.items():
			a, b, _, _ = ear_axes(sx)
			B["Ear" + s] = (tuple(from_head(a)), tuple(from_head(b)), "Head")
			B["Flank" + s] = ((sx * 0.9, -1.05, 4.15), (sx * 1.7, -1.05, 4.15), "Spine")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i, (p, q) in enumerate(((0, 1), (1, 2), (2, 4))):
			B[f"Tail{i + 1}"] = ((0, *TAIL[p]), (0, *TAIL[q]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.07):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2, flat=1.0):
			"""A round cone; flat < 1: that much narrower from side to side."""
			q = np.array((flat, 1, 1))
			return lambda P: sd_roundcone(P / q, np.array(a) / q, np.array(b) / q, r1, r2) * min(flat, 1.0)
		# A long barrel, a tall hump over the shoulders, a dip behind it and a low rise over the hips.
		add("barrel", ell((0, -1.05, 4.05), (1.8, 3.6, 1.72)), 0, torso_w, "torso")
		add("belly", ell((0, -1.2, 3.55), (1.62, 2.5, 1.42)), 0.6, torso_w, "torso")
		add("back", cone((0, -3.1, 4.9), (0, 0.5, 4.8), 1.02, 1.05), 0.9, torso_w, "torso")
		add("hump", ell((0, 1.2, 5.4), (1.05, 1.5, 1.52), rot_x(-10)), 0.9, torso_w, "torso")
		add("rump", ell((0, -3.4, 4.45), (1.5, 1.45, 1.5)), 0.7, torso_w, "torso")
		add("brisket", ell((0, 1.65, 3.75), (1.35, 1.25, 1.25)), 0.7, torso_w, "torso")
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 1.05, 1.25, 4.3), (0.78, 1.1, 1.75), rot_x(12)), 0.45, plate_w(f"LegF{s}_Upper"), "torso", 0.15)
			add("haunch" + s, ell((sx * 1.02, -3.2, 4.0), (0.84, 1.36, 1.7), rot_x(-10)), 0.45, plate_w(f"LegB{s}_Upper"), "torso", 0.15)
			add("hip" + s, ell((sx * 0.7, -2.95, 5.45), (0.55, 0.85, 0.5)), 0.6, torso_w, "torso")
		add("neck", cone(NECK_A, NECK_B, 1.5, 0.98, 0.92), 0.6, torso_w, "neck")
		add("throat", cone((0, 1.9, 4.2), tuple(from_head((0, 0.35, -0.95))), 1.1, 0.6), 0.5, torso_w, "neck")
		self.head_parts(add, ell)
		pts, rad = np.array([(0, *p) for p in TAIL]), np.array([0.26, 0.17, 0.13, 0.1, 0.06])

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = seg + t
			wh, c1, c2 = 0.6 * smoothstep(0.5, 0, s), smoothstep(0.7, 1.3, s), smoothstep(1.7, 2.3, s)
			return {"Hips": wh, "Tail1": (1 - c1) * (1 - wh), "Tail2": c1 - c2, "Tail3": c2}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.15, tail_w, "tail")
		self.leg_parts(add, ell, cone)
		# Every part is only worked out near itself: 5 times as fast.
		ax = [np.arange(lo, hi + 0.3, 0.3) for lo, hi in zip(self.LO, self.HI)]
		G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
		for p in out:
			near = G[p.sdf(G) < 1.3]
			p.sdf = self.cull(p.sdf, near.min(0) - 0.3, near.max(0) + 0.3)
		return out

	@staticmethod
	def cull(sdf, lo, hi):
		def f(P):
			m = np.all((P > lo) & (P < hi), 1)
			d = np.full(len(P), 9.0)
			if m.any():
				d[m] = sdf(P[m])
			return d
		return f

	def head_parts(self, add, ell):
		def head(name, sdf, k):
			add(name, lambda P: sdf(to_head(P)), k, const_w(Head=1), "head", 0.03)
		head("skull", lambda P: loft(P, SKULL, 2.6), 0.4)
		head("jaw", lambda P: loft(P, JAW, 2.3), 0.16)
		head("boss", ell((0, 3.3, 0.24), (0.4, 0.62, 0.2)), 0.15)  # the pads the horns stand on
		head("boss2", ell((0, 2.27, 0.22), (0.33, 0.45, 0.17)), 0.12)
		head("lip", lambda P: sd_roundbox(P, (0, 3.69, -0.61), (0.665, 0.42, 0.32), 0.24), 0.25)  # square grazing lips
		for sx in SIDES.values():
			head("cheekbone", ell((sx * 0.7, 1.3, -0.42), (0.2, 0.85, 0.2), rot_x(-8)), 0.2)
			head("brow", ell((sx * 0.6, 1.92, 0.07), (0.2, 0.42, 0.13), rot_y(sx * 25)), 0.14)
			head("bag", ell((sx * 0.68, 1.8, -0.44), (0.16, 0.34, 0.13), rot_x(-14)), 0.12)
			head("wing", ell((sx * 0.55, 3.66, -0.1), (0.16, 0.5, 0.22), rot_x(-12)), 0.25)  # the swollen rim over the nostril

	def leg_parts(self, add, ell, cone):
		for fb, L, par, r in (("F", FRONT, "Chest", (0.8, 0.56, 0.46)), ("B", BACK, "Hips", (0.92, 0.52, 0.45))):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, par=par, n=n, zj=L["joint"][1]):
					z = P[:, 2]
					wp = 0.75 * smoothstep(2.85, 4.4, z)
					wl = 0.5 * smoothstep(zj + 0.45, zj, z)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.35, upper_w, "leg")
				low = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.12, low, "leg")
				if fb == "F":
					add("elbow" + s, ell((x * 1.04, 1.05, 2.95), (0.38, 0.42, 0.55), rot_x(20)), 0.3, upper_w, "leg")
				else:
					add("hock" + s, ell((x, -4.2, 2.3), (0.26, 0.27, 0.45), rot_x(15)), 0.3, low, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.8, 0.46, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, ell((x, g - 0.03, 0.26), (0.62, 0.62, 0.46)), 0.14, w, "foot", 0.04)
				for i in (-1, 0, 1):  # three broad toes, each with a nail; the middle one is the widest
					R = rot_z(-50 * i)
					at = lambda q, z: np.array([x, g - 0.03, z]) + R @ np.array([0, q, 0])
					wide = 0.26 if i == 0 else 0.2
					add(f"toe{fb}{s}{i}", ell(at(0.46, 0.25), (wide + 0.04, 0.25, 0.3), R), 0.08, w, "foot", 0.03)
					c0 = at(0.61, 0.16)
					add(f"nail{fb}{s}{i}", (lambda c0, R, wide: lambda P: sd_roundbox((P - c0) @ R, (0, 0, 0), (wide, 0.12, 0.19), 0.11))(c0, R, wide), 0.02, w, "toe", 0.03)

	def extras(self):
		"""What is too fine for the field, drawn by hand: horns, ears, tongue and cheek teeth. (kind, bone weights, vertices, faces)."""
		out = [(HORN, {"Head": 1.0}, *horn_blade(q)) for q in HORNS]
		out += [(EAR, "Ear" + s, *ear_leaf(sx)) for s, sx in SIDES.items()]
		V, F = tongue([(2.75, -0.93), (3.1, -0.9), (3.45, -0.86), (3.7, -0.85)], (0.2, 0.25, 0.26, 0.16), 0.06)
		out.append((TONGUE, {"Jaw": 1.0}, V, F))
		for up in (True, False):  # two flat ridges of cheek teeth in each jaw, far back: it has none in front
			for sx in (-1, 1):
				z0, z1 = (-0.5, -0.63) if up else (-1.0, -0.86)
				c = np.array([(sx * (0.32 + dx), y, z) for z, k in ((z0, 1.0), (z1, 0.85)) for dx, y in ((-0.06 * k, 3.03), (0.06 * k, 3.03), (0.05 * k, 3.3), (-0.06 * k, 3.3))])
				V, F = outward(c, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
				out.append((TOOTH, {"Head" if up else "Jaw": 1.0}, V, F))
		return out

	# -- the mouth: drawn shut, meshed GAPE degrees open so that it has real lips and an inside, folded shut by rasterize --
	def shut_sdf(self, P):
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		q = to_head(P)
		q[:, 0] = np.abs(q[:, 0])
		near = (q[:, 1] > 2.9) & (q[:, 1] < 4.4) & (np.abs(q[:, 2]) < 0.7) & (d < 0.4)
		if near.any():
			d[near] = -smin(-d[near], self.nostril(q[near]), 0.09)
		return np.maximum(d, -P[:, 2])

	@staticmethod
	def nostril(H):
		"""Distance to the comma in the side of the muzzle, for points with x >= 0."""
		return sd_polyline(H, NOSTRIL[:, :3], NOSTRIL[:, 3], margin=1.0)[0]

	def halves(self, P):
		"""Distances to the head over the lips and to the lowered jaw."""
		H = to_head(P)
		C = swing(H, GAPE)
		room = lambda q, z, h, x: sd_roundbox(q, (0, 3.38, z), (x, 0.36, h), 0.1)
		up = np.maximum(np.maximum(self.shut_sdf(P), lip_z(H) - H[:, 2]), -room(H, -0.6, 0.2, 0.42))
		low = np.maximum(np.maximum(self.shut_sdf(from_head(C)), C[:, 2] - lip_z(C)), -room(C, -0.82, 0.13, 0.36))
		low = np.maximum(low, C[:, 1] - 4.11 + 0.2 * C[:, 0] ** 2 + 1.2 * np.clip(-0.8 - C[:, 2], 0, 0.4) ** 2)  # behind the hanging upper lip
		return up, low

	@staticmethod
	def give(H):
		"""How much the skin of the throat, behind the corner of the mouth, goes with the jaw."""
		return smoothstep(-0.1, -0.3, H[:, 2] - HINGE[2]) * smoothstep(HINGE[1] - 0.85, HINGE[1], H[:, 1])

	def sdf(self, P):
		H = to_head(P)
		near = (H[:, 1] > HINGE[1] - 0.85) & (_len(H - HINGE) < 1.7)
		if not near.any():
			return self.shut_sdf(P)
		Q = P.copy()
		Q[near] = self.fold(P[near], self.give(H[near]), GAPE)
		d = self.shut_sdf(Q)
		m = near & (H[:, 1] > HINGE[1])
		if m.any():
			up, low = self.halves(P[m])
			d[m] = np.minimum(np.minimum(up, low), np.maximum(d[m], H[m, 1] - HINGE[1]))
		return np.maximum(d, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the jaw: all or nothing past the corner of the mouth, and
		only the skin under the throat gives."""
		w = np.zeros(len(P))
		H = to_head(P)
		m = (H[:, 1] > HINGE[1] - 0.85) & (_len(H - HINGE) < 1.7) & (H[:, 2] < 0.4)
		if m.any():
			up, low = self.halves(P[m])
			q = H[m]
			deep, ramp = smoothstep(-0.1, -0.3, q[:, 2] - HINGE[2]), self.give(q)
			w[m] = np.where(q[:, 1] > HINGE[1] + 0.02, low < up, 0.0)
			w[m] = np.where(q[:, 1] < HINGE[1] + 0.12, np.where(q[:, 1] > HINGE[1] + 0.02, np.minimum(w[m], np.maximum(ramp, 0.0) + (deep <= 0.01) * w[m]), ramp), w[m])
		return w

	def fold(self, P, w, deg=GAPE + 5.5):
		return P + w[:, None] * (from_head(swing(to_head(P), deg)) - P)

	# -- the eyes, as in irish_elk.py: a ball under a rim of skin with an almond opening; the lids slide out from under it --
	def eye_plane(self, P, e):
		"""For points round the eye e, in eye radii as seen along its gaze: how far in front of the middle, how far above it
		(both along the slant of the opening), how far out; and how they lie to the opening (1: on its edge, less: inside)."""
		q = (np.atleast_2d(P) - e["c"]) / e["r"]
		s = e["s"] * (1 if e["s"][1] > 0 else -1)
		k = math.radians(self.SLANT)
		a, b = q @ (math.cos(k) * s - math.sin(k) * e["u"]), q @ (math.sin(k) * s + math.cos(k) * e["u"])
		A, B, U, D = self.ALMOND
		rho = np.sqrt((a / np.where(a > 0, A, B)) ** 2 + (np.abs(b) / np.where(b > 0, U, D)) ** (2 / 1.3))
		return a, b, q @ e["f"], rho

	def setup_lid_kit(self):
		"""The lids rest under the rim round the opening."""
		def under(P):
			e = self.eyes["R" if P[0, 0] > 0 else "L"]
			_, _, d, rho = self.eye_plane(P, e)
			return np.where((rho > 1) | (d < 0), -1.0, 1.0)
		if getattr(self, "kit", None) is None:
			self.sdf = under
			try:
				super().setup_lid_kit()
			finally:
				del self.sdf

	def eye_rim(self, V, F, kind):
		"""Skin round the right eye drawn ring by ring, from the edge of a hole in the coarse skin to the opening."""
		e, n = self.eyes["R"], 16
		c, r, f = e["c"], e["r"], e["f"]
		aim = unit(unit(np.array(self.EYE["aim"])) + 0.6 * f)
		s = unit(np.cross((0, 0, 1.0), aim))
		up = np.cross(aim, s)
		q = np.array(V) - c
		flat = np.stack([q @ s, q @ up], 1) / r / (1.75, 1.45)
		close = (q @ aim > -1.6 * r) & (_len(q) < 5 * r)

		def far(T):
			"""How far a flat triangle is from the middle."""
			d, inside = [], []
			for a, b in zip(T, np.roll(T, -1, 0)):
				t = np.clip(-a @ (b - a) / max((b - a) @ (b - a), 1e-12), 0, 1)
				d.append(np.linalg.norm(a + t * (b - a)))
				inside.append(a[0] * b[1] - a[1] * b[0] > 0)
			return 0.0 if len(set(inside)) == 1 else min(d)
		out = [kind[t[0]] == Z.BODY and all(close[i] for i in t) and far(flat[list(t)]) < 1.06 for t in F]
		edges = {(t[i], t[(i + 1) % 3]) for t, o in zip(F, out) if o for i in range(3)}
		after = {a: b for a, b in edges if (b, a) not in edges}
		loop = [next(iter(after))]
		while after[loop[-1]] != loop[0]:
			loop.append(after[loop[-1]])
		assert len(loop) == len(after), "the hole round the eye isn't one loop"
		V, F, kind = list(V), [t for t, o in zip(F, out) if not o], list(kind)

		def skin(x, y):
			"""The height (eye radii) of the skin over a point of the plane across the eye."""
			h = np.linspace(-1.5, 2.5, 401)
			d = self.shut_sdf(c + r * (x * s + y * up + h[:, None] * aim))
			return float(h[np.nonzero(d < 0)[0][-1]])
		k = math.radians(self.SLANT)
		fw = e["s"] * (1 if e["s"][1] > 0 else -1)
		e1, e2 = math.cos(k) * fw - math.sin(k) * e["u"], math.sin(k) * fw + math.cos(k) * e["u"]
		A, B, U, D = self.ALMOND
		rim = []
		for a in np.arange(n) * TAU / n:
			x, y = math.cos(a), math.sin(a)
			x, y = x * (A if x > 0 else B), math.copysign(abs(y) ** 1.3, y) * (U if y > 0 else D)
			rim.append(x * e1 + y * e2 + math.sqrt(self.RIM ** 2 - x * x - y * y) * f)
		rim = np.array(rim)
		plane = np.stack([rim @ s, rim @ up], 1)
		if np.cross(np.append(plane[0], 0), np.append(plane[1], 0))[2] < 0:
			rim, plane = rim[::-1], plane[::-1]
		edge = plane / np.linalg.norm(plane / (1.75, 1.45), axis=1)[:, None]  # on the hole's oval, the same way out
		rings = []
		for share, puff in ((1.0, 0.0), (0.62, 0.02), (0.28, 0.05)):
			ring = []
			for p, o in zip(plane, edge):
				x, y = p + (o - p) * share
				h = skin(x, y) + puff
				ball = math.sqrt(max((self.RIM + 0.035) ** 2 - x * x - y * y, 0.0))
				h = h if share == 1 else float(np.log(np.exp(12 * h) + np.exp(12 * ball)) / 12) if ball > 0 else h
				ring.append(c + r * (x * s + y * up + h * aim))
			rings.append(ring)
		rings += [c + r * rim, c + r * 0.96 * rim / self.RIM]
		ids = []
		for ring in rings:
			ids.append(list(range(len(V), len(V) + n)))
			V += [tuple(map(float, p)) for p in ring]
			kind += [Z.BODY] * n
		for a, b in zip(ids, ids[1:]):
			for i in range(n):
				j = (i + 1) % n
				F += [(a[i], a[j], b[j]), (a[i], b[j], b[i])]
		# Between the hole's edge and the outer ring: triangles from the one or the other, whichever is behind.
		ang = lambda p: math.atan2(p[1], p[0])
		turned = lambda a, b: (b - a + math.pi) % TAU - math.pi
		if sum(turned(ang(flat[a]), ang(flat[b])) for a, b in zip(loop, loop[1:] + loop[:1])) < 0:
			loop = loop[::-1]
		oval = [ang(p / (1.75, 1.45)) for p in edge]
		at = min(range(len(loop)), key=lambda i: abs(turned(ang(flat[loop[i]]), oval[0])))
		loop = loop[at:] + loop[:at]
		ta, tb = [oval[0] + turned(oval[0], ang(flat[loop[0]]))], [oval[0]]
		for a, b in zip(loop, loop[1:] + loop[:1]):
			ta.append(ta[-1] + turned(ang(flat[a]), ang(flat[b])))
		for i in range(n):
			tb.append(tb[-1] + turned(oval[i], oval[(i + 1) % n]))
		i = j = 0
		while i < len(loop) or j < n:
			a, b = loop[i % len(loop)], ids[0][j % n]
			if j == n or (i < len(loop) and ta[i] + ta[i + 1] < tb[j] + tb[j + 1]):
				i += 1
				F.append((a, loop[i % len(loop)], b))
			else:
				j += 1
				F.append((a, ids[0][j % n], b))
		used = np.zeros(len(V), bool)
		used[[i for t in F for i in t]] = True
		new = np.cumsum(used) - 1
		return [v for v, u in zip(V, used) if u], [tuple(int(new[i]) for i in t) for t in F], [k for k, u in zip(kind, used) if u]

	def eye_rims(self, V, F):
		"""eye_rim on both sides: the left eye is done in the mirror."""
		flip = lambda V, F: ([(-v[0], v[1], v[2]) for v in V], [t[::-1] for t in F])
		for _ in range(2):
			V, F, _k = self.eye_rim(V, F, [Z.BODY] * len(V))
			V, F = flip(V, F)
		return V, F

	# -- mesh --
	def build_mesh(self):
		"""As in zone6_common, with more triangles kept in the head and feet, and the extras."""
		verts, quads = Z.surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = Z.laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		H = to_head(verts)
		inside = _len(H * (1, 0, 1)) < 2.0
		face = smoothstep(1.0, 1.7, H[:, 1]) * inside
		mouth = smoothstep(2.8, 3.0, H[:, 1]) * smoothstep(-0.45, -0.6, H[:, 2]) * inside
		hole = smoothstep(0.3, 0.12, self.nostril(H * np.where(H[:, :1] < 0, (-1, 1, 1), (1, 1, 1))))
		eyes = np.max([smoothstep(4.2, 3.4, _len(verts - e["c"]) / e["r"]) for e in self.eyes.values()], 0)
		feet = smoothstep(0.75, 0.5, verts[:, 2])
		keep = np.max([0.8 * face, 0.98 * eyes, 0.94 * mouth, 0.95 * smoothstep(3.3, 3.6, H[:, 1]) * inside, 0.97 * hole, 0.88 * feet], 0)
		group = ob.vertex_groups.new(name="keep")
		for i, w in enumerate(np.round(1 - keep, 2)):
			group.add([i], float(w), "REPLACE")
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.vertex_group, mod.vertex_group_factor = "keep", 1.0
		mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = True, "X", True
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		V = [tuple(v.co[:2]) + (max(v.co.z, 0.0),) for v in me2.vertices]
		F = [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(ob)
		V, F = self.eye_rims(V, F)
		kind, side = [Z.BODY] * len(V), [""] * len(V)
		self.jaw = list(self.jaw_w(np.array(V)))
		self.extra = []

		def join(v, f, k, s, jaw=0.0):
			n = len(V)
			V.extend(tuple(float(x) for x in p) for p in v)
			F.extend(tuple(n + i for i in q) for q in f)
			kind.extend(k)
			side.extend([s] * len(v))
			self.jaw.extend([jaw] * len(v))
			return n
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			join(ev, ef, ek, s)
		for k, w, v, f in self.extras():
			below = "Jaw" in w
			n = join(from_head(swing(v, -GAPE) if below else v), f, [k] * len(v), "", float(below))
			self.extra.append((n, len(v), w))
		self.kind, self.side, self.jaw = np.array(kind), np.array(side), np.array(self.jaw)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def uv_scale(self, c):
		H = to_head(c[None])[0]
		if H[1] > 1.35:
			return 3.0
		if H[1] > 0.3 and abs(H[0]) < 1:
			return 1.5
		if c[2] < 0.8:
			return 1.5
		return 0.8

	def unwrap(self, ob):
		kind = self.kind
		self.kind = np.where(kind > Z.LID_LOW, Z.BODY, kind)
		scale = self.uv_scale
		small = {tuple(np.round(p.center[:], 4)) for p in ob.data.polygons if kind[p.vertices[0]] > Z.LID_LOW}
		self.uv_scale = lambda c: 2.0 if tuple(np.round(c, 4)) in small else scale(c)
		me = ob.data

		def pack(*a, **kw):
			"""Before the islands are packed: each side of the face in one piece, so that no seam crosses the cheek."""
			bpy.ops.object.mode_set(mode="OBJECT")
			co, uv = to_head([v.co[:] for v in me.vertices]), me.uv_layers.active.data
			face, rest = {-1: [], 1: []}, []
			for p in me.polygons:
				c, sx = co[list(p.vertices)], np.sign(p.center.x)
				if kind[p.vertices[0]] != Z.BODY or not 0.9 < c[:, 1].min() or c[:, 1].max() > 4.4:
					continue
				if p.normal.x * sx > 0.4:
					face[int(sx)].append(p)
				else:
					rest.append(p)
			area = lambda q: 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, 0))))
			k = np.median([math.sqrt(area(np.array([uv[i].uv[:] for i in p.loop_indices])) / max(p.area, 1e-9)) for p in rest if p.area > 1e-4])
			for sx, P in face.items():
				for p in P:
					for i, v in zip(p.loop_indices, p.vertices):
						uv[i].uv = (k * (sx * co[v, 1] + 9 + 10 * sx), k * co[v, 2])
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.mesh.select_all(action="SELECT")
			bpy.ops.uv.select_all(action="SELECT")
			return bpy.ops.uv.pack_islands(*a, **kw)
		self.pack = pack
		self.unwrap_all(ob)
		del self.uv_scale
		self.kind = kind

	def unwrap_all(self, ob):
		"""unwrap of zone6_common.py, with self.pack for the last step."""
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			k = self.kind[poly.vertices[0]]
			s = self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k != Z.BODY else self.uv_scale(np.array(poly.center[:]))
			for i in poly.loop_indices:
				uv[i].uv = uv[i].uv * s
		self.pack(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- the coat --
	STRIP = 0.76  # the skin's share of the texture's height; the drawn locks lie above it
	TONES, DRAWN = 16, 5  # colours and drawings of locks in that strip: DRAWN rows of TONES
	LOCKS, GAP = 2070, 0.865  # at most so many locks; GAP: how far apart

	def lie(self, P, N, region):
		"""The way the hair hangs: parted along the spine, back a little and down the sides, always down."""
		x, y, z = P.T
		side = np.tanh(1.7 * x)
		D = np.stack([0.9 * side, np.full(len(P), -0.4), np.full(len(P), -0.85)], 1)
		neck = region == "neck"
		D[neck] = np.stack([0.7 * side, np.full(len(P), -0.45), np.full(len(P), -0.9)], 1)[neck]
		D[np.isin(region, ["leg", "foot", "toe"])] = (0, -0.25, -1)
		D[region == "tail"] = (0, -0.1, -1)
		H = to_head(P)
		h = region == "head"
		D[h] = (H - np.array((0, 3.9, 0.1)))[h] @ HEAD_TILT.T
		D[h] /= np.maximum(_len(D[h]), 1e-6)[:, None]
		D[h, 2] -= 0.9 * smoothstep(0.1, -0.7, H[h, 2])
		return D / np.maximum(_len(D), 1e-6)[:, None]

	@staticmethod
	def hairline(H):
		"""Where on the head the long hair starts (y): behind the eyes, and further forward under the jaw."""
		return 1.5 + 0.15 * smoothstep(-0.2, -0.6, H[:, 2]) + 1.0 * smoothstep(-0.7, -1.2, H[:, 2])

	def sites(self, P, N):
		"""(chance, length, lie) of a lock of hair at points on the closed skin."""
		region = self.shut_regions(P)
		x, y, z = P.T
		H = to_head(P)
		on = lambda *r: np.isin(region, r)
		under = smoothstep(-0.2, -0.75, N[:, 2])
		body = on("torso")
		L = np.where(body, 1.3 + 0.6 * smoothstep(5.0, 3.6, z) - 0.6 * under, 0)  # the skirt is the longest
		L = np.where(on("neck"), 1.35 - 0.35 * smoothstep(4.4, 5.6, z), L)
		L = np.where(on("leg"), 1.15 - 0.35 * smoothstep(2.6, 1.2, z), L)
		L = np.where(on("tail"), 0.6 + 0.7 * smoothstep(4.6, 3.6, z), L)
		head = on("head")
		back = self.hairline(H) - H[:, 1]
		L = np.where(head, np.where(back > 0, 0.24 + 0.5 * smoothstep(0, 1.3, back) + 0.4 * smoothstep(-0.8, -1.4, H[:, 2]) * smoothstep(0, 0.5, back), 0), L)
		# Nothing may brush the ground, nor bury the toes.
		floor = np.where(on("leg"), 0.42, np.where(on("tail"), 2.0, np.where(on("foot"), 0.3, 0.85)))
		L = np.where(on("foot"), 0.6 * smoothstep(0.38, 0.6, z), L)
		L = np.minimum(L, (z - floor) / 0.85)
		chance = (L > np.where(head, 0.12, 0.2)) * np.clip(0.105 / np.maximum(L * (0.1 + 0.115 * L), 0.05), 0.16, 1)  # as thick a coat of short hair as of long
		chance = np.where(np.abs(x) < 0.6, np.minimum(1, chance * (1 + 2.0 * smoothstep(0.5, 0.9, N[:, 2]))), chance)  # no bald parting
		chance = np.where(on("foot"), 0.55 * chance, chance)  # a loose fringe over the toes, not a frill
		chance *= self.shut_sdf(P + N * 0.12) > 0.045  # not deep in a fold
		chance = np.where(head, chance * (1 - 0.45 * smoothstep(0.4, 0.0, back)) * (1 + 0.5 * smoothstep(0.4, 0.7, N[:, 2])), chance)  # they thin out into the short hair of the face
		chance[head & (back < 0.35) & (N[:, 2] < -0.2)] = 0  # these would hang loose in the air under the jaw
		for e in self.eyes.values():
			chance *= _len(P - e["c"]) > 2.9 * e["r"]
		for sx in (-1, 1):
			chance *= _len(H - np.array((sx * 0.58, 0.1, 0.45))) > 0.17
		return chance, np.maximum(L, 0.12), self.lie(P, N, region)

	def shut_regions(self, P):
		return super().regions(P)

	def regions(self, P):
		return super().regions(self.fold(P, (self.jaw_w(P) > 0.5).astype(float), GAPE))

	def normal(self, P):
		g = np.stack([self.shut_sdf(P + e) - self.shut_sdf(P - e) for e in np.eye(3) * 0.03], 1)
		return g / np.maximum(_len(g), 1e-6)[:, None]

	def rasterize(self, ob, res):
		"""The texels of the open model; then the mouth is folded shut and the hair grown on it."""
		me = ob.data
		for c in me.uv_layers.active.data:
			c.uv = (c.uv[0], c.uv[1] * self.STRIP)
		raster = super().rasterize(ob, res)
		P = np.array([v.co[:] for v in me.vertices])
		P = self.fold(P, self.jaw)
		me.vertices.foreach_set("co", P.astype(np.float32).ravel())
		me.update()
		self.locks(ob, P)
		return raster

	def locks(self, ob, P0):
		"""Grows the coat: slim locks of long hair that hang over the roots of the locks below them. Each is a ribbon with a
		bend, split half-way into two or three thin tips of uneven length; the light on it is that of the body under it."""
		me = ob.data
		rng = np.random.default_rng(11)

		def fine(P):
			"""1 on the head, where one looks closest: slimmer locks, closer together."""
			return smoothstep(2.6, 3.6, P[:, 1]) * smoothstep(2.6, 3.2, P[:, 2])

		def spaced(P, N):
			"""As sites, but with the room a lock needs in place of its length."""
			chance, L, D = self.sites(P, N)
			region = self.shut_regions(P)
			on = lambda *r: np.isin(region, r)
			crown = smoothstep(0.5, 0.2, np.abs(P[:, 0])) * smoothstep(0.25, 0.6, N[:, 2]) * (P[:, 1] < 3.3)
			return chance, np.where(L < 0.62, 0.085 + 0.17 * L, 0.19 + 0.045 * L) * (1 - 0.25 * crown) * (1 - 0.26 * fine(P)) * np.select([on("head"), on("neck"), on("tail"), on("torso"), on("foot")], [0.9, 1.02, 0.8, 1.2, 0.9], 1.15), D
		S = fur_tufts.spread(me, self.kind == Z.BODY, self.LOCKS, spaced, rng, self.GAP)
		P, N = S["P"], S["N"]
		_, L, D = self.sites(P, N)
		n = len(P)
		L = L * rng.uniform(0.72, 1.22, n)
		region = self.shut_regions(P)
		head = region == "head"
		wave = np.stack([noise(P, 0.9, k) - 0.5 for k in (1, 2, 3)], 1)  # neighbours lean the same way
		D = D + 0.4 * wave + rng.normal(0, 0.06, (n, 3))
		top = smoothstep(0.55, 0.15, np.abs(P[:, 0])) * smoothstep(0.25, 0.6, N[:, 2]) * np.isin(region, ["torso", "neck"])
		side = np.where(np.abs(P[:, 0]) > 0.04, np.sign(P[:, 0]), rng.choice((-1.0, 1.0), n))
		# Along the spine the hair lies backwards, over the roots of the next, and fans out to either side of a clean parting.
		D = mix(D, np.stack([side * (0.16 + 2.2 * np.abs(P[:, 0])), np.full(n, -1.0), np.full(n, -0.25)], 1), top)
		L = L * (1 - 0.35 * top)
		steps = 12
		rise = np.where(head, 0.008 + 0.035 * L * rng.random(n), 0.03 + 0.12 * rng.random(n) ** 1.5 * np.minimum(L, 1.2)) * (1 - 0.8 * top)  # how far the end stands off
		me.calc_loop_triangles()
		tree = BVHTree.FromPolygons([tuple(q) for q in P0], [t.vertices[:] for t in me.loop_triangles])

		own = []  # how much each lock goes with the jaw
		for q in P:
			c, _, i, _ = tree.find_nearest(Vector(q))
			t = list(me.loop_triangles[i].vertices)
			w = 1 / np.maximum(_len(P0[t] - np.array(c)), 1e-4)
			own.append(float(np.clip(w @ self.jaw[t] / w.sum(), 0, 1)))

		def over(p):
			"""Height over the skin: over the coarse mesh where that lies higher than the true shape."""
			d = self.shut_sdf(p)
			for i, q in enumerate(p):
				if d[i] < 0.4:
					c, m, _, _ = tree.find_nearest(Vector(q))
					d[i] = min(d[i], (Vector(q) - c).dot(m))
			return d
		weight = np.where(head, 0.5, 1.0) * (1 - 0.85 * top)
		curl, bow = rng.uniform(0, TAU, n), rng.uniform(0.0, 0.22, n)
		p, g = P.copy(), N.copy()
		pts, nrm = [P - np.where(head, 0.015, 0.04 - 0.03 * top)[:, None] * N], [N]
		for i in range(1, steps + 1):
			k = i / steps
			d = D - np.sum(D * g, 1)[:, None] * g
			d = d / np.maximum(_len(d), 0.3)[:, None]
			d = d + np.array((0, 0, -1.0)) * (weight * (0.25 + 0.9 * k))[:, None]
			d /= np.maximum(_len(d), 1e-6)[:, None]
			d = d + np.cross(g, d) * (bow * np.sin(curl + 4.5 * k))[:, None]
			p = p + d * (L / steps)[:, None]
			f, h = over(p), rise * min(1.0, 1.6 * k) ** 0.8
			q = self.normal(p)
			p = p + q * (np.maximum(h - f, 0) - np.maximum(f - h, 0) * np.clip(1.4 * q[:, 2] + 0.2, 0, 0.9))[:, None]
			g = q * 0.5 + g * 0.5
			g /= _len(g)[:, None]
			pts.append(p)
			nrm.append(g)
		pts, nrm = np.array(pts), np.array(nrm)  # step, lock, xyz
		pts[..., 2] = np.maximum(pts[..., 2], 0.05)
		wide = np.where(head, 0.05 + 0.15 * L, 0.14 + 0.075 * L) * rng.uniform(0.75, 1.25, n)
		wide = wide * (1 - 0.3 * fine(P)) * np.where(np.isin(region, ["head", "neck"]), 1.06, 1.22)
		three = (rng.random(n) < 0.3) & (L > 0.5) & (fine(P) < 0.5)
		wide = np.where(three, 1.3 * wide, wide)
		V, U, G = [], [], []
		J = np.arange(n)

		def at(step, across, up=0.0):
			i = np.clip(step * np.ones(n), 0, steps)
			a, b = np.floor(i).astype(int), np.minimum(np.floor(i).astype(int) + 1, steps)
			f = (i - a)[:, None]
			c = pts[a, J] * (1 - f) + pts[b, J] * f
			m = nrm[np.round(i).astype(int), J]
			d = pts[np.minimum(a + 1, steps), J] - pts[np.maximum(a - 1, 0), J]
			s = np.cross(m, d)
			s /= np.maximum(_len(s), 1e-6)[:, None]
			V.append(c + s * (across * wide)[:, None] + m * (up * wide)[:, None])
			U.append(np.stack([i / steps, np.clip(across, -0.5, 0.5) + 0.5], 1))
			w = 0.35 * m + 0.65 * N + s * (0.22 * across)[:, None]
			G.append(w / _len(w)[:, None])
		one = np.ones(n)
		split = rng.uniform(4.6, 6.4, n)
		# Where the straight run between two bends would cut through a round back, both ends are lifted.
		half = lambda i: pts[np.round(i).astype(int), J]
		low1 = np.maximum(0, 0.02 - over(0.5 * (half(0 * one) + half(split))))
		low2 = np.maximum(0, 0.02 - over(0.5 * (half(split) + half(steps * one)) + nrm[6] * low1[:, None]))
		k = np.arange(steps + 1)[:, None] / split
		pts = pts + nrm * (np.minimum(low1, 0.08 - 0.045 * top) * np.interp(k, (0, 1, 2), (0.3, 1.7, 1.0)) + np.minimum(low2, 0.06 - 0.04 * top) * np.interp(k, (0, 1, 2), (0, 1.1, 1.0)))[..., None]
		at(0, 0 * one)
		for a, b in ((-0.5, -0.5), (rng.uniform(-0.12, 0.12, n), rng.uniform(-0.22, -0.12, n)), (0.5, rng.uniform(0.12, 0.22, n)), (0.5, 0.5)):
			at(split + rng.uniform(-0.5, 0.5, n), np.where(three, b, a) * one, np.where(np.abs(np.where(three, b, a)) < 0.4, 0.07, 0.0))
		tips = rng.uniform(0.72, 1.0, (n, 3))
		tips[J, rng.integers(0, 2, n)] = 1.0
		for i, (a, b) in enumerate(((-0.2, -0.34), (0.22, 0.02), (0.22, 0.34))):
			at(steps * tips[:, i], (np.where(three, b, a) + rng.uniform(-0.2, 0.2, n)) * one)
		crest = smoothstep(0.7, 0.45, np.abs(P[:, 0])) * smoothstep(0.15, 0.4, N[:, 2])  # nothing stands up along the nape and the spine
		V = [v - N * (crest * np.maximum(0, over(v) - np.where(head, 0.03, 0.06)))[:, None] for v in V]
		V, U, G = np.stack(V, 1), np.stack(U, 1), np.stack(G, 1)  # lock, 8 vertices
		F2 = [(0, 2, 1), (0, 3, 2), (1, 2, 5), (2, 3, 6)]
		F3 = [(0, 2, 1), (0, 3, 2), (0, 4, 3), (1, 2, 5), (2, 3, 6), (3, 4, 7)]
		if np.einsum("ij,ij->i", np.cross(V[:, 2] - V[:, 0], V[:, 1] - V[:, 0]), nrm[2]).sum() < 0:
			F2, F3 = [f[::-1] for f in F2], [f[::-1] for f in F3]
		# Each lock takes one of a few tones (found among the colours of the coat, over all variants) and one drawing.
		C = np.concatenate([self.tint(P, N, region, v) for v in self.VARIANTS], 1)
		self.tone, self.tones = self.cluster(C, self.TONES)
		cell = self.tone + self.TONES * rng.integers(0, self.DRAWN, n)
		col, row = cell % self.TONES, cell // self.TONES
		pad = 0.08
		tu = (col[:, None] + pad / 2 + (1 - pad) * U[..., 0]) / self.TONES
		share = np.clip(wide / 0.42, 0.25, 0.86)  # hairs equally thick on all: a slim lock shows a part of the drawing
		start = 0.07 + (0.86 - share) * rng.random(n)
		tv = self.STRIP + 0.004 + (0.996 - self.STRIP) * (row[:, None] + start[:, None] + share[:, None] * U[..., 1]) / self.DRAWN
		used = np.array([np.unique(F2 if not q else F3) for q in three], object)
		base = len(P0)
		uvd = me.uv_layers.active.data
		polys = [tuple(q.vertices) for q in me.polygons]
		uvs = [tuple(uvd[i].uv) for q in me.polygons for i in q.loop_indices]
		normals = [tuple(c.vector) for c in me.corner_normals]
		verts, roots, m = [], [], base
		for i in range(n):
			new_i = {int(j): m + k for k, j in enumerate(used[i])}
			verts += [tuple(V[i, j]) for j in new_i]
			roots += [P[i]] * len(new_i)
			m += len(new_i)
			for f in F3 if three[i] else F2:
				polys.append(tuple(new_i[j] for j in f))
				uvs += [(tu[i, j], tv[i, j]) for j in f]
				normals += [tuple(G[i, j]) for j in f]
		new = bpy.data.meshes.new("Body")
		new.from_pydata(P0.tolist() + verts, [], polys)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(normals)
		ob.data = new
		self.roots = np.concatenate([P0, np.array(roots)])
		more = len(verts)
		self.jaw = np.append(self.jaw, np.repeat(own, [len(u) for u in used]))
		self.kind, self.side = np.append(self.kind, np.zeros(more, int)), np.append(self.side, np.full(more, ""))
		z = np.array(verts)[:, 2]
		print(f"{self.SPECIES}: {n} locks of hair, {4 * n + 2 * three.sum()} triangles, lowest {z.min():.2f}, highest {z.max():.2f}")

	@staticmethod
	def cluster(C, k, rounds=30):
		rng = np.random.default_rng(2)
		m = C[rng.choice(len(C), k, replace=False)]
		for _ in range(rounds):
			own = np.argmin(((C[:, None] - m[None]) ** 2).sum(2), 1)
			m = np.array([C[own == i].mean(0) if (own == i).any() else m[i] for i in range(k)])
		return own, m

	def skin(self, ob, arm):
		"""Each lock moves with the skin at its root; the jaw, tongue, teeth, horns and ears go to their own bones."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		me.vertices.foreach_set("co", co.ravel())
		me.update()
		G = ob.vertex_groups
		for i in np.nonzero((self.jaw > 0.01) & (self.kind == Z.BODY))[0]:
			w, i = float(self.jaw[i]), int(i)
			for g in list(me.vertices[i].groups):
				if w > 0.99:
					G[g.group].remove([i])
				else:
					G[g.group].add([i], g.weight * (1 - w), "REPLACE")
			G["Jaw"].add([i], w, "REPLACE")
		for n, m, W in self.extra:
			if isinstance(W, str):  # an ear: its root stays with the head
				a, b, _, _ = ear_axes(SIDES[W[-1]])
				for i, w in enumerate(smoothstep(0.0, 0.4, seg_t(to_head(co[n:n + m]), a, b))):
					for bone, v in ((W, w), ("Head", 1 - w)):
						if v > 0.01:
							G[bone].add([n + i], float(v), "REPLACE")
			else:
				for b, w in W.items():
					G[b].add(list(range(n, n + m)), w, "REPLACE")

	# -- colour --
	BARE = dict(skin=rgb(134, 98, 74), crease=rgb(44, 34, 32), nail=rgb(120, 104, 86), foot=rgb(70, 57, 50), horn=rgb(124, 102, 78), horn_low=rgb(84, 67, 54), horn_tip=rgb(170, 148, 116), iris=rgb(58, 35, 22))
	COATS = {
		"Brown": dict(BARE, back=rgb(86, 54, 34), side=rgb(116, 72, 44), low=rgb(82, 50, 33), limb=rgb(68, 43, 31), neck=rgb(130, 83, 51), face=rgb(118, 78, 52)),
		"Ginger": dict(BARE, back=rgb(150, 70, 28), side=rgb(194, 98, 42), low=rgb(144, 66, 29), limb=rgb(114, 54, 28), neck=rgb(208, 114, 54), face=rgb(176, 100, 56), skin=rgb(158, 104, 76), crease=rgb(62, 40, 34)),
		"Sandy": dict(BARE, back=rgb(160, 118, 74), side=rgb(190, 146, 98), low=rgb(154, 110, 68), limb=rgb(130, 91, 58), neck=rgb(198, 154, 106), face=rgb(180, 138, 98), skin=rgb(172, 132, 104), crease=rgb(76, 56, 48), foot=rgb(98, 78, 66),
			horn=rgb(138, 114, 86), horn_low=rgb(98, 78, 62), horn_tip=rgb(186, 164, 130)),
		"Dark": dict(BARE, back=rgb(36, 29, 27), side=rgb(54, 44, 40), low=rgb(37, 30, 28), limb=rgb(34, 28, 26), neck=rgb(66, 54, 48), face=rgb(62, 51, 46), skin=rgb(78, 65, 59), crease=rgb(24, 21, 22), foot=rgb(44, 39, 39), nail=rgb(86, 78, 71),
			horn=rgb(94, 82, 70), horn_low=rgb(52, 45, 42), horn_tip=rgb(150, 134, 112)),
	}

	def tint(self, P, N, region, variant):
		"""The colour of the hair at points on the closed body, in broad soft fields."""
		C = self.COATS[variant]
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		c = np.tile(C["side"], (len(P), 1))
		wob = 0.5 * (fbm(P, 0.7, 2, 3) - 0.5)
		c = mix(c, C["back"], smoothstep(5.0, 6.0, z + wob) * smoothstep(1.4, 0.3, np.abs(x)) * smoothstep(3.4, 2.4, y))
		c = mix(c, C["low"], smoothstep(3.5, 2.4, z + wob))
		c = mix(c, C["neck"], smoothstep(1.4, 2.8, y + wob) * smoothstep(2.6, 3.6, z))
		c = mix(c, C["limb"], on("leg", "foot", "toe") * smoothstep(3.2, 1.6, z + wob))
		c = mix(c, C["limb"], on("tail") * smoothstep(4.6, 3.6, z))
		c = mix(c, C["face"], on("head") * smoothstep(0.6, 1.5, to_head(P)[:, 1] + 0.4 * wob))
		return c * (1 + 0.16 * (fbm(P, 1.1, 2, 8) - 0.5))[:, None]

	# Folds of loose skin round the eye, as arcs in eye radii: middle (forward, up), half axes, from and to which angle, depth.
	LID_FOLDS = ((0.0, 0.1, 1.6, 1.12, 5, 175, 1.0), (-0.5, 0.55, 2.3, 1.55, 60, 150, 0.45), (0.05, -0.12, 1.55, 1.1, -172, -10, 0.9), (0.35, -0.5, 1.9, 1.5, -125, -15, 0.6),
		(-0.5, -0.95, 2.6, 1.75, -150, -70, 0.4), (-3.1, 0.55, 1.7, 0.5, -80, 5, 0.5), (-3.2, -0.5, 1.8, 0.55, -5, 75, 0.45))

	def wrinkles(self, P):
		"""Height of the bare hide of the face, 0 or lower in a crease: folds that run in arcs over the nostrils and across the nose,
		loose skin round the eyes, and a fine grain."""
		H = to_head(P)
		y, z = H[:, 1], H[:, 2]
		X = np.stack([np.abs(H[:, 0]), y, z], 1)
		line = lambda d, w: np.exp(-(d / w) ** 2)
		d = self.nostril(X)
		f = np.zeros(len(P))
		behind = smoothstep(3.95, 3.6, y) * smoothstep(1.7, 2.3, y)
		for i, (at, k) in enumerate(((0.15, 0.75), (0.34, 0.7), (0.62, 0.5))):
			w = 0.011 + 0.014 * noise(H, 1.5, i)
			f = np.maximum(f, k * behind * line(d - at - 0.3 * (noise(H, 1.6, 20 + i) - 0.5) - 0.05 * (noise(H, 5, 30 + i) - 0.5), w) * smoothstep(0.36, 0.66, noise(H, 2.1, 40 + i)))
		q = X * np.array((0.6, 1, 1)) + 0.12 * np.stack([noise(X, 2.0, k) - 0.5 for k in (1, 2, 3)], 1)
		f = np.maximum(f, 0.6 * folds(q, (0, 1, 0.3), 3.6, 3, 0.2) * smoothstep(-0.1, 0.12, z) * smoothstep(1.5, 1.9, y))  # across the bridge
		f = np.maximum(f, 0.45 * folds(X, (0.6, 1, 0.0), 6.0, 5, 0.25) * smoothstep(0.32, 0.08, np.abs(z - lip_z(H))) * smoothstep(2.9, 3.2, y))  # short ones that run to the lips
		f = np.maximum(f, 0.28 * folds(H * (0.7, 1, 1) + 0.15 * noise(H, 3, 6)[:, None], (0.2, 0.3, 1), 6.5, 11, 0.3) * smoothstep(3.75, 3.95, y) * smoothstep(-0.75, -0.6, z) * smoothstep(0.62, 0.45, X[:, 0]))  # over the front of the nose
		f = np.maximum(f, 0.3 * folds(q, (0, 0.8, 0.5), 5.0, 9, 0.35))
		for e in self.eyes.values():
			mine = np.nonzero(_len(P - e["c"]) < 6 * e["r"])[0]
			if len(mine):
				a, b, _, _ = self.eye_plane(P[mine], e)
				a, b = a + 0.55 * (noise(P[mine], 4, 7) - 0.5), b + 0.55 * (noise(P[mine], 4, 8) - 0.5)
				ring = 0
				broad = 0.07 + 0.13 * noise(P[mine], 5, 9)  # a fold opens and closes along its way
				for ca, cb, ea, eb, t0, t1, k in self.LID_FOLDS:
					u, v = (a - ca) / ea, (b - cb) / eb
					t = np.degrees(np.arctan2(v, u))
					ring = np.maximum(ring, k * line((np.hypot(u, v) - 1) * min(ea, eb), broad) * smoothstep(t0, t0 + 50, t) * smoothstep(t1, t1 - 50, t))
				f[mine] = np.maximum(f[mine] * smoothstep(2.2, 3.6, np.hypot(a, b)), ring)
		return -0.03 * f + 0.007 * (fbm(P, 14, 3, 4) - 0.5)

	def detail(self, P, N, region):
		"""Hair, creases of the body, light on the wrinkles and their depth: the same for every colour."""
		if getattr(self, "_detail", (0,))[0] != len(P):
			lie = self.lie(P, N, region)
			near = to_head(P)[:, 1] > 0.0
			hair = np.where(near, fur(P, N, lie, 60, 0.17, 2), fur(P, N, lie, 32, 0.45, 1)) * 2 - 1
			lit, deep = np.zeros(len(P)), np.zeros(len(P))
			m = np.nonzero(to_head(P)[:, 1] > 0.9)[0]
			e = 0.012
			g = np.stack([self.wrinkles(P[m] + d) - self.wrinkles(P[m] - d) for d in np.eye(3) * e], 1) / (2 * e)
			g -= np.sum(g * N[m], 1)[:, None] * N[m]
			n = N[m] - g
			n /= _len(n)[:, None]
			light = unit((0.0, 0.35, 1.0))
			lit[m] = (n - N[m]) @ light
			deep[m] = np.clip(-self.wrinkles(P[m]) / 0.03, 0, 1)
			self._detail = len(P), hair, self.occlusion(P, N, (0.08, 0.2, 0.4)), lit, deep
		return self._detail[1:]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		kinds = self.kinds
		w = self.jaw_w(P)
		Q = self.fold(P, w, GAPE)  # the closed head
		H = to_head(Q)
		ax, hy, hz = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		hair, crease, lit, deep = self.detail(P, N, region)
		on = lambda *r: np.isin(region, r)
		nz = N[:, 2]
		head = on("head") * 1.0
		col = self.tint(Q, N, region, variant)
		col = np.where((on("head") | on("foot", "toe"))[:, None], col, col * 1.03)  # the undercoat lies in the shade of the locks: paler, or it shows as dark gaps
		# The bare hide of the muzzle, over the nose and round the eyes; short hair closes in from the cheeks and the brow.
		eye = np.full(len(P), 9.0)
		for e in self.eyes.values():
			eye = np.minimum(eye, _len(P - e["c"]) / e["r"])
		edge = 2.4 - 0.35 * smoothstep(-0.1, 0.25, hz) + 0.35 * smoothstep(-0.6, -1.1, hz) - 0.7 * smoothstep(0.5, 0.2, np.abs(hz + 0.2))  # further back before the eye
		bare = head * np.maximum(smoothstep(edge - 0.6, edge + 0.55, hy + 0.5 * hair + 0.45 * (fbm(Q, 1.6, 2, 6) - 0.5)), smoothstep(4.0, 1.9, eye + 0.9 * hair))
		hide = C["skin"] * (0.9 + 0.24 * fbm(Q, 2.2, 3, 12))[:, None]
		hide = mix(hide, C["crease"], 0.35 * smoothstep(3.35, 3.95, hy))  # darker on the lips
		col = mix(col, hide, 0.94 * bare)
		seam = np.abs(hz - lip_z(H))
		k = bare * (kinds == Z.BODY)
		col = col * (1 + 0.75 * k * np.clip(lit, -0.5, 0.45))[:, None]
		col = mix(col, C["crease"], 0.5 * k * deep)
		col = mix(col, C["crease"] * 0.6, 0.45 * head * smoothstep(0.11, 0.02, lip_z(H) - hz) * (hz < lip_z(H)) * smoothstep(3.0, 3.25, hy))  # the shade under the upper lip
		col = mix(col, C["crease"] * 0.45, 0.95 * head * smoothstep(0.045, 0.022, seam) * smoothstep(2.86, 3.02, hy))  # the line of the mouth
		for e in self.eyes.values():  # the bare edge of the lids
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 3 * e["r"])
			_, _, d, rho = self.eye_plane(P[mine], e)
			col[mine] = mix(col[mine], C["crease"] * 0.7, 0.9 * smoothstep(1.35, 1.1, np.where(d > 0, rho, 9)))
		X = np.stack([ax, hy, hz], 1)
		flat = np.array((0, 1, 1))
		hole = np.where(hy > 3.3, sd_polyline(X * flat, NOSTRIL[:, :3] * flat, NOSTRIL[:, 3], margin=1.0)[0], 1.0)
		col = mix(col, C["crease"] * 0.3, 0.95 * head * smoothstep(0.3, 0.4, ax) * smoothstep(0.035, -0.015, hole))  # dark within, soft at the rim
		for i, q in enumerate(HORNS):  # rough dark skin round the foot of each horn
			d = np.hypot(ax / (q["thick"][0] * 1.5), (hy - q["line"][1, 0]) / (q["deep"][0] * 1.22)) + 0.35 * (noise(Q, 9, i) - 0.5)
			col = mix(col, C["horn_low"] * 0.8, 0.8 * head * smoothstep(1.15, 0.9, d) * smoothstep(0.0, 0.12, hz))
		# Feet: tough dark skin under the last hair, three broad nails.
		foot = on("foot") * smoothstep(0.62, 0.42, Q[:, 2] + 0.05 * hair)
		col = mix(col, C["foot"] * (0.88 + 0.3 * fbm(Q, 5, 3, 2))[:, None], 0.9 * foot)
		near = np.nonzero(Q[:, 2] < 0.6)[0]
		nail = np.zeros(len(P))
		nail[near] = smoothstep(0.045, 0.005, np.min([p.sdf(Q[near]) for p in self.PARTS if p.region == "toe"], 0))
		col = mix(col, C["nail"] * (0.9 + 0.2 * noise(Q * (1, 1, 0.2), 16, 3))[:, None], nail)
		shade = (1 - 0.3 * crease) * (0.94 + 0.1 * smoothstep(-0.3, 0.9, nz))
		amount = np.where(head > 0, 0.55, np.where(on("foot", "toe"), 0.13, 0.6)) * (1 - 0.92 * bare) * (1 - nail)
		col = col * (shade * (1 + amount * hair))[:, None]
		# Inside the mouth: dark lips, then the palate and the floor.
		m = (head > 0) & (hy > HINGE[1] + 0.05) & (seam < 0.4) & (kinds == Z.BODY)
		if m.any():
			deep = -self.shut_sdf(Q[m])
			c = mix(col[m], rgb(46, 28, 28), smoothstep(0.045, 0.07, deep))
			c = mix(c, rgb(146, 78, 76), smoothstep(0.09, 0.16, deep))
			col[m] = mix(c, rgb(74, 30, 34), smoothstep(3.2, 3.02, hy[m]) * smoothstep(0.09, 0.16, deep))
		self.paint_extras(col, P, N, kinds, C)
		return col

	def paint_extras(self, col, P, N, kinds, C):
		nz = N[:, 2]
		H = to_head(P)
		k = np.nonzero(kinds == HORN)[0]
		if len(k):  # smooth horn: fibres that run up it, a few soft bands of growth, darker at the foot and along the edges
			h, best, u, off, first = H[k], np.full(len(k), 9.0), np.zeros(len(k)), np.zeros(len(k)), np.zeros(len(k), bool)
			for i, q in enumerate(HORNS):
				L = q["line"]
				d = np.linalg.norm(h[:, None, 1:] - L[None], axis=2)
				j = np.argmin(d, 1)
				T = np.gradient(L, axis=0)[j]
				T /= np.linalg.norm(T, axis=1)[:, None]
				r = h[:, 1:] - L[j]
				a = (r[:, 0] * T[:, 1] - r[:, 1] * T[:, 0]) / np.interp(j / 40, np.linspace(0, 1, len(q["deep"])), q["deep"])
				near = d[np.arange(len(k)), j] < best
				best[near], u[near], off[near], first[near] = d[np.arange(len(k)), j][near], (j + np.sum(r * T, 1) / np.linalg.norm(L[1] - L[0]))[near] / 40, a[near], i == 0
			s = np.sign(h[:, 0]) * 3
			fib = fbm(np.stack([off * 1.0 + s, u * 0.35 + 5 * first, s], 1), 11, 3, 3) - 0.5
			c = mix(np.tile(C["horn_low"], (len(k), 1)), C["horn"], smoothstep(0.02, 0.32, u + 0.12 * fib))
			c = mix(c, C["horn_tip"], 0.85 * smoothstep(0.45, 1.0, u + 0.1 * fib))
			band = np.sin(TAU * (np.where(first, 6.5, 3.5) * u + 0.35 * off ** 2 * 0.6 + 0.2 * fib))
			c = mix(c, C["horn_low"] * 0.75, 0.8 * smoothstep(0.1, 0.03, u + 0.16 * fib))  # rough where it leaves the skin
			c = c * (1 + 0.3 * fib + 0.045 * band * smoothstep(1.0, 0.5, u) - 0.2 * smoothstep(0.7, 1.0, np.abs(off)) * (1 - 0.6 * u))[:, None]
			col[k] = c * (0.93 + 0.13 * nz[k])[:, None]
		for sx in (-1, 1):  # ears: furred like the head, darker inside, with paler hair along the edges
			k = np.nonzero((kinds == EAR) & (np.sign(P[:, 0]) == sx))[0]
			if len(k):
				a, b, s, n = ear_axes(sx)
				t = seg_t(H[k], a, b)
				q = H[k] - a - t[:, None] * (b - a)
				w = np.interp(t, (0, 0.34, 0.74, 1), (0.13, 0.195, 0.15, 0.03))
				inner = smoothstep(0.0, 0.5, N[k] @ (HEAD_TILT @ n)) * smoothstep(1.0, 0.72, np.abs(q @ s) / w)
				hair = 2 * fur(H[k], N[k] @ HEAD_TILT, b - a, 40, 0.2, 6) - 1
				c = mix(np.tile(C["neck"] * 0.9, (len(k), 1)), mix(C["face"], C["crease"], 0.55), 0.85 * inner)
				c = mix(c, C["back"], 0.6 * smoothstep(0.62, 0.95, t))
				col[k] = c * (1 + 0.4 * hair)[:, None] * (0.93 + 0.1 * nz[k])[:, None]
		k = kinds == TONGUE
		col[k] = rgb(196, 112, 114) * (0.92 + 0.1 * nz[k] - 0.16 * smoothstep(0.05, 0.01, np.abs(H[k, 0])))[:, None]
		col[kinds == TOOTH] = rgb(214, 200, 170)

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.kinds = K[K != Z.EYE]
		img = super().paint_all(raster, variant)
		return self.paint_locks(img, variant)

	def paint_locks(self, img, variant):
		"""The drawn locks: single hairs from a dark root to a light tip."""
		res = len(img)
		y0 = int(res * self.STRIP) + 1
		i = self.VARIANTS.index(variant)
		rng = np.random.default_rng(4)
		h, w = (res - y0) / self.DRAWN, res // self.TONES
		for r in range(self.DRAWN):
			a, b = y0 + round(r * h), y0 + round((r + 1) * h)
			v = (np.arange(a, b) + 0.5 - a) / (b - a)
			u = (np.arange(w) + 0.5) / w
			U, V = np.meshgrid(u, v)
			tone = np.zeros_like(U)
			for amp, count in ((0.25, 6), (0.45, 15), (0.5, 27), (0.45, 44)):  # strands, then hairs, gently waving together
				ph = rng.uniform(0, TAU, 3)
				q = V * count + 0.05 * count * np.sin(2.4 * U + ph[0]) + 0.02 * count * np.sin(6 * U + ph[1])
				j = np.floor(q).astype(int)
				rnd = rng.uniform(-1, 1, 64)
				g = q - j
				tone += amp * (rnd[j % 64] * (1 - g) + rnd[(j + 1) % 64] * g) * 1.5
			light = 0.88 + 0.12 * smoothstep(0.0, 0.5, U + 0.12 * tone) + 0.07 * smoothstep(0.4, 1.0, U + 0.25 * tone)
			light = light * (1 + 0.36 * tone) * (0.98, 1.02, 1.0, 0.965, 1.035)[r]
			for t in range(self.TONES):
				c = self.tones[t, 3 * i:3 * i + 3]
				warm = c * light[..., None]
				img[a:b, t * w:(t + 1) * w] = np.clip(warm + 0.012 * smoothstep(0.5, 1, U)[..., None], 0, 1)
		return img

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(super().eye_look(variant), iris=C["iris"], pupil=24, lid_rgb=C["skin"] * 0.95)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)

		def ribs(k):
			b["FlankL"], b["FlankR"] = (None, v(-k, 0, 0)), (None, v(k, 0, 0))
		if clip == "Idle":
			lag = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # trails, but starts the loop at rest (Startle starts there too)
			env = 0.5 - 0.5 * math.cos(TAU * t)
			flick = lambda at: pulse(t, at, 0.035) + pulse(t, at + 0.075, 0.035)
			b["Hips"] = (Ry(0.5 * s(1)), v(0.05 * s(1), 0, 0.013 * (c(0, 2) - 1)))
			b["Chest"] = (Rx(0.4 * (c(0, 2) - 1)), v(0, 0, 0.016 * (c(0, 2) - 1)))  # breathes downwards: the front legs are at full reach
			b["Neck"] = (Rz(3.5 * s(1)) @ Rx(1.2 * lag(2, -0.08)), None)
			b["Head"] = (Rz(3.5 * lag(1, -0.05)) @ Ry(2 * s(1)) @ Rx(1.5 * lag(2, -0.12)), None)
			b["Jaw"] = (Rx(-1.2 * env), None)
			ears(Rz(24 * flick(0.22)) @ Rx(-6 * s(1)), Rz(-24 * flick(0.62)) @ Rx(6 * s(1)))
			ribs(0.045 * s(2))
			tail(Ry(9 * s(3) * env), Ry(14 * s(3, -0.1) * env), Ry(18 * s(3, -0.2) * env))
		elif clip == "Walk":
			# The head drops as each front foot takes the weight, a beat late: a heavy, slow nod.
			b["Hips"] = (Rz(2 * s(1, 0.05)) @ Ry(2.6 * s(1, 0.02)), v(0.07 * s(1), 0, -0.13 + 0.045 * s(2, 0.1)))
			b["Spine"] = (Rz(-2 * s(1, 0.05)) @ Ry(-2 * s(1)), None)
			b["Chest"] = (Rz(-2 * s(1, 0.1)) @ Ry(-2.6 * s(1, 0.27)) @ Rx(-1), v(0, 0, 0.045 * s(2, 0.35)))
			b["Neck"] = (Rz(2.5 * s(1, 0.1)) @ Rx(-3 + 3.6 * s(2, 0.22)), None)
			b["Head"] = (Rz(2 * s(1, 0.05)) @ Rx(3 + 2.8 * s(2, 0.1)), None)
			ears(Rx(5 * s(2, 0.0)) @ Rz(6 * s(1)))
			ribs(0.026 * s(2))
			tail(Ry(8 * s(1, 0.4)), Ry(12 * s(1, 0.3)), Ry(16 * s(1, 0.18)))
		elif clip == "Run":
			# Two springy bounces a loop, one for each diagonal pair.
			up = -c(0.2, 2)
			b["Hips"] = (Ry(3 * s(1, 0.05)) @ Rx(1.5 * s(2, 0.1)), v(0, 0, -0.07 + 0.19 * up))
			b["Spine"] = (Ry(-3 * s(1, 0.05)) @ Rx(-1.5 * s(2)), None)
			b["Chest"] = (Ry(-3 * s(1, 0.05)) @ Rx(-2 * s(2, 0.05)), None)
			b["Neck"] = (Rx(-3 - 4 * c(0.3, 2)), None)
			b["Head"] = (Rz(3 * s(1)) @ Rx(5 - 4 * c(0.36, 2)), None)
			b["Jaw"] = (Rx(-1.6 + 1.1 * c(0.3, 2)), None)
			ears(Rx(6 + 10 * c(0.3, 2)))
			ribs(0.04 * c(0.25, 2))
			tail(Rx(-38 - 6 * up), Rx(-22 + 12 * c(0.35, 2)), Rx(8 + 18 * c(0.42, 2)))
		elif clip == "Flee":
			# Horn first: the back stays flat, the head low and steady while the quarters drive under.
			b["Hips"] = (Rx(6.5 * c(0.3)), v(0, 0, -0.16 + 0.26 * c(0.82)))
			b["Spine"] = (Rx(-5.5 * c(0.08)), None)
			b["Chest"] = (Rx(-5 * c(0.12)), None)
			b["Neck"] = (Rx(-9 + 2 * c(0.62)), None)
			b["Head"] = (Rx(1 + 3 * c(0.68)), None)
			b["Jaw"] = (Rx(-3 - 1.5 * c(0.3)), None)
			ears(Rx(16 + 5 * s(1)))
			ribs(0.04 * c(0.3))
			tail(Rx(-62 - 8 * c(0.3)), Rx(-20 - 10 * c(0.42)), Rx(4 - 16 * c(0.55)))
		elif clip == "Graze":
			# First the horn brushes the snow aside, twice to each side; then the lips crop what lay under it.
			sweep = smoothstep(0.0, 0.07, t) * smoothstep(0.5, 0.4, t)
			swing_ = math.sin(TAU * 2 * (t - 0.02) / 0.46) * sweep
			trail = math.sin(TAU * 2 * (t - 0.035) / 0.46) * sweep
			crop = smoothstep(0.46, 0.56, t) * smoothstep(1.0, 0.94, t)
			chew = s(10) * crop
			tug = sum(pulse(t, a, 0.045) for a in (0.62, 0.74, 0.86))  # tears off a mouthful
			b["Hips"] = (Rx(-1) @ Rz(1.5 * swing_), v(0, 0, -0.05))
			b["Spine"] = (Rx(-1) @ Rz(-1.5 * swing_), None)
			b["Chest"] = (Rx(-2 + 0.4 * s(2)) @ Ry(2 * swing_), v(0, 0.05, -0.05))
			b["Neck"] = (Rz(13 * swing_ + 2 * s(1) * crop) @ Rx(-23 + 1.5 * sweep + 0.6 * s(2) + 1.5 * tug), None)
			b["Head"] = (Rz(9 * trail) @ Ry(-5 * swing_) @ Rx(-6 - 9 * sweep + 0.5 * chew + 2 * tug), None)
			b["Jaw"] = (Rx(-1 - crop * 1.8 - 2.4 * chew), None)
			ears(Rz(20 * pulse(t, 0.63, 0.04)) @ Rx(-6), Rz(-20 * pulse(t, 0.83, 0.04)) @ Rx(-6))
			ribs(0.04 * s(3))
			sw = pulse(t, 0.6, 0.2)
			tail(Ry(18 * s(5) * sw), Ry(22 * s(5, -0.12) * sw), Ry(26 * s(5, -0.24) * sw))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.2), (6, -0.38), (8, -0.1), (11, 0.72), (13, 0.88), (15, 0.62), (17.5, -0.06), (19.5, -0.38), (23, -0.13), (26, -0.05), (34, 0))
			b["Hips"] = (Rx(q((0, 0), (5, -2), (9, 6), (13, 3), (17, -2), (20, 3), (25, 0.5), (34, 0))), v(0, 0, rise))
			b["Spine"] = (Rx(q((0, 0), (6, 2), (12, -5), (18, 1), (24, 0), (34, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (5, -3), (12, 1), (19, -4), (25, 1), (34, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (5, -4), (11, 12), (16, 11), (20, -5), (25, 7), (34, 0))), None)
			b["Head"] = (Rz(q((0, 0), (17, 0), (21, 9), (24.5, -9), (28, 4), (34, 0))) @ Rx(q((0, 0), (5, -4), (11, 13), (16, 12), (20.5, 1), (25, 6), (34, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, 0), (9, -7), (14, -7.5), (19, -2.5), (22, -6), (27, -2), (34, 0))), None)
			ears(Rx(q((0, 0), (4, -14), (10, 10), (18, 12), (22, -12), (28, -9), (34, 0))))
			ribs(q((0, 0), (5, 0.1), (10, -0.05), (18, 0.08), (24, -0.03), (34, 0)))
			tail(Rx(q((0, 0), (6, -10), (12, -70), (18, -48), (25, -30), (34, 0))), Rx(q((0, 0), (12, -26), (18, 12), (25, -8), (34, 0))),
				Rx(q((0, 0), (12, -10), (19, 26), (26, -4), (34, 0))))
		elif clip == "Struggle":
			# Haunches back, front feet braced; the horn hooks up to one side, then the other, with a buck between.
			toss = 0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.02))
			side = s(1)
			buck = pulse(t, 0.02, 0.16) + pulse(t, 0.52, 0.16)
			b["Hips"] = (Rz(5 * side) @ Ry(3 * s(1, 0.2)) @ Rx(3 - 10 * buck), v(0.13 * side, -0.36, -0.28 + 0.6 * buck))
			b["Spine"] = (Rz(-6 * side) @ Rx(-3 + 5 * buck), None)
			b["Chest"] = (Rz(-6 * side) @ Ry(5 * side) @ Rx(-3 + 5 * buck), v(0, 0, -0.13))
			b["Neck"] = (Rz(-13 * side) @ Rx(-4 + 14 * toss), None)
			b["Head"] = (Rz(-11 * s(1, -0.04)) @ Ry(15 * s(1, -0.04)) @ Rx(-6 + 17 * (0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.06)))), None)
			b["Jaw"] = (Rx(-6 - 2.5 * s(2, 0.1)), None)
			ears(Rx(12 + 7 * s(2)))
			ribs(0.05 * s(2))
			tail(Rx(-30 - 24 * buck) @ Ry(18 * s(2)), Ry(24 * s(2, -0.12)) @ Rx(-10), Ry(28 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(4) + 0.18 * s(8, 0.1)
			sway = s(1)
			b["Hips"] = (Ry(2.2 * sway) @ Rx(1), v(0.12 * sway, 0, -0.17 + 0.026 * br))
			b["Spine"] = (Rx(-1.5 + 1.1 * br), v(0, 0, 0.04 * br))
			b["Chest"] = (Ry(-1.2 * sway) @ Rx(-3 + 1.1 * br), v(0, 0, -0.03 + 0.05 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-13 + 2 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.14)) @ Rx(-3 + 2.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-6.5 - 2 * s(4, -0.1)), None)
			ears(Ry(-20) @ Rx(12 + 3 * br), Ry(20) @ Rx(12 + 3 * br))
			ribs(0.06 + 0.17 * br)
			tail(Ry(3 * sway), Ry(5 * s(1, -0.1)), Ry(7 * s(1, -0.2)))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle":  # stiff legs: the feet leave and land together
			air = spline(f, ((0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (34, 0)))
			return self.air_follow(P, leg, dy=(0.2 if front else -0.18) * air, dz=0.05 * air, pitch=-16, blend=0.26)
		if clip == "Struggle":
			if front:
				return self.stance(P, leg, 0.45)
			return self.air_follow(P, leg, dy=-0.16, pitch=-34, blend=0.32, plant=self.stance(P, leg, -0.13))
		return None

	# -- files --
	def luau(self):
		"""The noose goes round the hair of the neck, not only round the skin."""
		self.march = lambda o, d, far=2.0: (lambda P: P[int(np.argmax(self.shut_sdf(P) > 0.1))])(np.asarray(o, float) + np.linspace(0, far, 2001)[:, None] * unit(d))
		try:
			return super().luau()
		finally:
			del self.march

	def export_all(self):
		"""The clip files get a tiny picture: they are only read for their motion."""
		self.mat.node_tree.nodes["Tex"].image = bpy.data.images.load(fur_locks.small(self.tex[self.VARIANTS[0]]))
		paths = super().export_all()
		for p in paths:
			jpeg_images(p)
		return paths


if __name__ == "__main__":
	main(WoollyRhino)
