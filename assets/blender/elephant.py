"""Farmerville African elephant generator (Blender 5.x, run as a Python module; pipeline in zone6_common.py).

    /tmp/bvenv/bin/python assets/blender/elephant.py --preview     # options in zone6_common.py

The biggest animal of the savannah, with the real one's landmarks: a saddle back, highest over the shoulders and rising
again to the hips, a sloping rump, a heavy belly, a domed head with sunken temples, brow ridges and cheekbones, ears shaped like
the African continent, tusks out of lip sheaths, a ringed trunk with two finger tips, and pillar legs on cushion feet.
An adult bull, modelled 8.9 studs at the shoulder, 9.2 at the crown and 12.5 from the tusks to the tail; the files are
1.3 times that (GROW: 11.6, 12.0 and 16.3), and so are the speeds below. The wrinkles are painted from a height field
(skin_height) as small lights and shadows. Extra bones: Jaw, Trunk1 to Trunk4 (a chain under Head) and EarL2, EarR2
(the outer half of each ear).

Clips (24 fps): Idle 72 (ears fanning, trunk swaying), Walk 48 (one foot at a time: hind, then the front of the same side; steady_legs.py), Run 20 and
Flee 16 (faster ambles: a foot is always down, the body rolls; Flee charges with the ears wide and the trunk up),
Graze 120 (the trunk curls round the grass and lifts it to the mouth), Startle 36 (a small rear and a trumpet),
Struggle 30 (swinging the head, stamping, tugging back), Exhausted 72 (the trunk limp on the ground), Squint 48.
Ground speeds in studs a second: Walk 2.70, Run 10.86, Flee 17.16.
"""

from __future__ import annotations

import math
import os
import sys
from contextlib import contextmanager

import bpy  # first: it brings bmesh and mathutils
import bmesh
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from zone6_common import (BODY, EYE, OUT_ANIMALS, OUT_PREV, SIDES, TAU, Part, Rx, Ry, Rz, _len, camera, chain_w, const_w,  # noqa: E402
	main, mix, noise3, pulse, render, render_setup, rgb, rot_x, sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline)
from grown import Grown  # noqa: E402
from steady_legs import SteadyLegs  # noqa: E402
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 1.3
# Both joints bend forward: an elephant's wrist and its low, human-like knee.
FRONT = dict(top=(1.15, 6.3), joint=(1.62, 3.5), foot=(1.37, 0.8), ground=1.42)
BACK = dict(top=(-3.55, 6.2), joint=(-3.03, 3.6), foot=(-3.6, 0.8), ground=-3.55)

# The body along y: top line, belly line, half width.
TORSO = [(-4.85, 6.85, 5.8, 0.65), (-4.6, 7.55, 5.25, 1.25), (-4.05, 8.22, 4.75, 1.72), (-3.4, 8.58, 4.35, 2.0), (-2.5, 8.38, 4.0, 2.25), (-1.5, 8.15, 3.86, 2.38),
	(-0.5, 8.28, 3.95, 2.32), (0.4, 8.7, 4.12, 2.08), (1.1, 8.9, 4.35, 1.76), (1.8, 8.7, 4.9, 1.36), (2.4, 8.35, 5.8, 0.9)]

# The head is modelled in a space of its own, then scaled down by HEAD_SCALE about HEAD_FROM and set at HEAD_AT (y, z).
HEAD_SCALE = 0.82
HEAD_FROM, HEAD_AT = (3.2, 8.08), (3.7, 8.2)

TRUNK = [(4.36, 7.68), (4.88, 6.95), (5.18, 5.95), (5.27, 4.8), (5.2, 3.55), (5.13, 2.35), (5.27, 1.4), (5.66, 0.76), (6.02, 0.64)]
TRUNK_R = [0.84, 0.79, 0.67, 0.58, 0.49, 0.41, 0.34, 0.29, 0.26]
TRUNK_S = (0.18, 0.39, 0.6, 0.81, 1.0)  # where Trunk1 to Trunk4 start and end
TIP = TRUNK[-1]
TAIL = [(-4.6, 7.1), (-4.88, 6.65), (-4.97, 5.9), (-4.97, 5.0), (-4.96, 4.15), (-4.96, 3.5)]
TAIL_R = [0.32, 0.22, 0.16, 0.13, 0.11, 0.08]
TAIL_S = (0.0, 0.34, 0.68, 1.0)
SHEATH = (0.9, 5.1, 6.2)  # where a tusk leaves its lip sheath
TUSK = [(0.72, 4.8, 6.85), (0.9, 5.1, 6.2), (1.1, 5.42, 5.4), (1.24, 5.95, 4.7), (1.28, 6.6, 4.42), (1.22, 7.05, 4.68), (1.14, 7.3, 5.2)]
TUSK_R = [0.25, 0.25, 0.24, 0.215, 0.175, 0.125, 0.05]

# An ear lies in its own plane: a runs outwards from the head, b upwards. Outline: the map of Africa.
EAR_AT = (0.86, 3.5, 7.62)
EAR_OUT = 58  # degrees the ears are folded back at rest
EAR_SHAPE = [(-0.36, 0.68), (0.21, 1.04), (0.98, 1.08), (1.8, 0.86), (2.5, 0.46), (2.84, -0.05), (2.7, -0.69), (2.27, -1.51),
	(1.83, -2.3), (1.42, -2.91), (1.05, -2.93), (0.8, -2.3), (0.58, -1.46), (0.23, -0.95), (-0.36, -0.73)]
EAR_THICK = 0.11
# Veins in the same plane: they fan out from the root and fork.
EAR_VEINS = [
	[(0.26, 0.08), (0.82, 0.24), (1.44, 0.46), (2.06, 0.5), (2.5, 0.3)], [(1.13, 0.37), (1.65, 0.27), (2.16, 0.18), (2.66, 0.0)],
	[(0.26, 0.0), (0.82, -0.17), (1.39, -0.34), (1.96, -0.39), (2.52, -0.45)], [(1.24, -0.29), (1.65, -0.73), (2.01, -1.01), (2.27, -1.34)],
	[(0.26, -0.11), (0.72, -0.67), (1.08, -1.29), (1.34, -1.96), (1.39, -2.63)], [(0.95, -1.03), (1.39, -1.34), (1.7, -1.79), (1.8, -2.18)],
	[(0.62, 0.18), (0.93, 0.5), (1.39, 0.7), (1.75, 0.72)], [(1.6, -0.37), (1.96, -0.06), (2.37, 0.0)], [(1.16, -1.51), (1.03, -1.96), (1.08, -2.46)],
]

# Folds of loose skin, side view (y, z), with their depth and half width.
FOLDS = [
	(1.0, 0.1, [(-0.26, 7.75), (-0.57, 7.05), (-0.66, 6.25), (-0.41, 5.45), (0.03, 4.90)]),
	(0.6, 0.08, [(-0.84, 7.45), (-1.15, 6.75), (-1.15, 5.85), (-0.84, 5.05)]),
	(0.4, 0.07, [(-1.53, 7.15), (-1.70, 6.35), (-1.59, 5.55)]),
	(0.9, 0.1, [(-2.45, 6.95), (-2.07, 6.25), (-1.99, 5.55), (-2.28, 4.85)]),
	(0.6, 0.08, [(-2.86, 6.35), (-2.51, 5.75), (-2.57, 5.15), (-2.86, 4.70)]),
	(0.5, 0.08, [(-0.43, 5.00), (-1.12, 4.80), (-1.93, 4.85)]),
	(0.5, 0.08, [(-4.23, 7.35), (-4.07, 6.45), (-3.86, 5.65), (-3.81, 4.95)]),
	(0.8, 0.09, [(1.79, 8.55), (1.74, 7.65), (1.63, 6.75), (1.79, 5.95)]),
	(0.6, 0.08, [(2.17, 8.45), (2.17, 7.45), (2.12, 6.65)]),
	(0.6, 0.08, [(0.43, 6.75), (0.66, 6.05), (1.07, 5.55), (1.63, 5.40)]),
	(0.5, 0.08, [(0.26, 5.85), (0.61, 5.35), (1.18, 5.05), (1.79, 5.05)]),
]
# Heights of the wrinkles round the legs: elbow, wrist and ankle; knee and ankle.
RINGS = {"F": (4.87, 4.60, 4.36, 3.81, 3.60, 3.43, 3.21, 2.93, 2.36, 1.78, 1.50, 1.28), "B": (4.68, 4.34, 4.05, 3.86, 3.67, 3.43, 3.16, 2.57, 1.94, 1.66, 1.40, 1.22)}


def to_head(P):
	"""World points in the head's own space."""
	return (P - np.array([0, *HEAD_AT])) / HEAD_SCALE + np.array([0, *HEAD_FROM])


def from_head(x, y, z):
	return x * HEAD_SCALE, HEAD_AT[0] + (y - HEAD_FROM[0]) * HEAD_SCALE, HEAD_AT[1] + (z - HEAD_FROM[1]) * HEAD_SCALE


def smooth_path(pts, rad, n):
	"""n points along a (y, z) path in the x = 0 plane, their radii and their share of the length."""
	x = np.linspace(0, len(pts) - 1, n)
	col = lambda v: [spline(q, list(enumerate(v))) for q in x]
	out = np.stack([np.zeros(n), col([p[0] for p in pts]), col([p[1] for p in pts])], 1)
	L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
	return out, np.array(col(rad)), L / L[-1]


def curve(pts, n=16):
	"""A smooth curve through 2D points."""
	return np.stack([[spline(q, list(enumerate([p[k] for p in pts]))) for q in np.linspace(0, len(pts) - 1, n)] for k in (0, 1)], 1)


def ear_outline():
	n = len(EAR_SHAPE)
	at = np.linspace(0, n, 72, endpoint=False)
	p = np.stack([[spline(q, [(i, p[k]) for i, p in enumerate(EAR_SHAPE)], period=n) for q in at] for k in (0, 1)], 1)
	# Slightly ragged outer edge: small scallops and two old tears.
	d = np.roll(p, -1, 0) - np.roll(p, 1, 0)
	out = np.stack([-d[:, 1], d[:, 0]], 1) / _len(d)[:, None]
	bite = 0.035 * np.sin(at * 5.1) + 0.03 * np.sin(at * 8.3 + 1) - 0.17 * np.exp(-((at - 6.6) / 0.16) ** 2) - 0.12 * np.exp(-((at - 8.35) / 0.14) ** 2)
	return p + out * (bite * smoothstep(2.6, 4.2, at) * smoothstep(12.0, 10.5, at))[:, None]


def sd_polygon(q, poly):
	"""Signed distance of 2D points to a closed outline."""
	d = np.full(len(q), 1e9)
	s = np.ones(len(q))
	for a, b in zip(poly, np.roll(poly, 1, 0)):
		e, w = b - a, q - a
		c = w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e
		d = np.minimum(d, np.sum(c * c, 1))
		c1, c2, c3 = q[:, 1] >= a[1], q[:, 1] < b[1], e[0] * w[:, 1] > e[1] * w[:, 0]
		s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
	return s * np.sqrt(d)


def line_dist(q, pts):
	"""Distance of 2D points to an open curve, and the share of the way along it."""
	d, t = np.full(len(q), 1e9), np.zeros(len(q))
	n = len(pts) - 1
	for i in range(n):
		u = seg_t(q, pts[i], pts[i + 1])
		e = _len(q - pts[i] - u[:, None] * (pts[i + 1] - pts[i]))
		near = e < d
		d[near], t[near] = e[near], (i + u[near]) / n
	return d, t


_CELLS = np.random.default_rng(5).random((32, 32, 32, 3)).astype(np.float32)


def cracks(P):
	"""Distance to the nearest border of irregular cells one unit wide: 0 on a crack, about 0.4 in a cell's middle."""
	out = np.empty(len(P))
	for k in range(0, len(P), 100000):
		p = P[k:k + 100000]
		base = np.floor(p).astype(int)
		d1, d2 = np.full(len(p), 9.0), np.full(len(p), 9.0)
		for o in np.ndindex(3, 3, 3):
			c = base + np.array(o) - 1
			i = c & 31
			d = _len(c + _CELLS[i[:, 0], i[:, 1], i[:, 2]] - p)
			d2 = np.where(d < d1, d1, np.minimum(d2, d))
			d1 = np.minimum(d1, d)
		out[k:k + 100000] = d2 - d1
	return out


def smax(a, b, k):
	h = np.maximum(k - np.abs(a - b), 0.0) / k
	return np.maximum(a, b) + h * h * k * 0.25


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-1.0 - y) / 2.1, 0, 1)
	wc = np.clip((y + 0.8) / 1.6, 0, 1)
	total = np.maximum(wh + wc, 1)
	w = {"Hips": wh / total, "Chest": wc / total, "Spine": 1 - (wh + wc) / total}
	# The low flanks give a little with the legs, so the skin folds softly there.
	for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
		for s, sx in SIDES.items():
			d = np.abs(y - L["top"][0])
			q = 0.5 * smoothstep(7.2, 5.4, P[:, 2]) * smoothstep(0.1, 1.1, sx * P[:, 0]) * smoothstep(1.9, 0.5, d) * w[par]
			w[f"Leg{fb}{s}_Upper"] = q
	for fb, par in (("F", "Chest"), ("B", "Hips")):
		w[par] = w[par] - w[f"Leg{fb}L_Upper"] - w[f"Leg{fb}R_Upper"]
	return w


class Elephant(Grown, SteadyLegs, Zone9Animal):
	GROW = 1.3  # as tall as still fits under the first barn's ceiling
	SPECIES = "Elephant"
	VARIANTS = ["Grey", "Brown", "White", "Red"]
	CLIPS = {"Idle": 72, "Walk": 48, "Run": 20, "Graze": 120, "Startle": 36, "Flee": 16, "Struggle": 30, "Exhausted": 72}
	# A real elephant's walk: hind foot, then the front foot of the same side, then the other side. One foot moves at a
	# time, and each is down before the next lifts. The legs stay near-straight pillars.
	GAITS = {
		"Walk": dict(duty=0.77, exc=3.2, lift=(0.17, 0.16), flex=(8, 8), off=(7, 11), land=2, swing=(0.22, 0.1), hike=(0.19, 0.08),
			phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.56, exc=3.9, lift=(0.28, 0.26), flex=(14, 14), off=(10, 16), land=3, swing=(0.26, 0.12), hike=(0.18, 0.1),
			phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Flee": dict(duty=0.5, exc=4.4, lift=(0.34, 0.34), flex=(18, 18), off=(10, 18), land=3, swing=(0.28, 0.14), hike=(0.2, 0.12),
			phase={"BL": 0.0, "FL": 0.2, "BR": 0.5, "FR": 0.7}),
	}
	VOXEL = 0.055
	TRIS = 5160
	MAX_TRIS = 6500
	TEX_RES = 724
	LO, HI = (-3.7, -5.7, -0.1), (3.7, 7.9, 10.0)
	SIZE = ((4.6, 6.5), (10.5, 12.5), (8.8, 9.45))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.74, -0.74, 0.3, 1.05
	EYE = dict(r=0.2, sink=0.46, origin=from_head(0.05, 3.98, 7.52), aim=(0.93, 0.37, 0.0), gaze=(0.88, 0.47, 0.02))
	NECK = dict(at=(0, 2.7, 7.6), axis=(0, 0.97, 0.25), reach=2.6)
	LID = dict(Zone9Animal.LID, angry=20, open=42, close=48, low=-46, low_close=14)
	SNOUT_Y, SNOUT_MAX = 5.8, 0.3
	ROLL_TOE = 0.86
	START_AIR = 0
	HEAD_LOOK = (0, 0.1, -0.7, 5.6)

	def __init__(self, voxel_scale=1.0):
		pts, rad, S = smooth_path(TRUNK, TRUNK_R, 52)
		# Soft folds round the trunk; they also keep rings of vertices there for it to curl with.
		self.trunk = pts, rad + 0.03 * np.sin(TAU * (S * 13 + 0.5 * np.sin(S * 9))) * smoothstep(0.1, 0.25, S) * smoothstep(1.0, 0.9, S), S
		self.tail = smooth_path(TAIL, TAIL_R, 20)
		self.outline = ear_outline()
		self.hem = curve([(-0.1, 0.98), *[(a, b - 0.07) for a, b in EAR_SHAPE[1:6]]], 24)
		y = np.linspace(TORSO[0][0], TORSO[-1][0], 160)
		self.torso = y, *[np.array([spline(q, [(p[0], p[k]) for p in TORSO]) for q in y]) for k in (1, 2, 3)]
		self.heights = {}
		super().__init__(voxel_scale)

	# -- anatomy --
	def bones(self):
		def at(path, s):
			return tuple(float(np.interp(s, path[2], path[0][:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 1.0, 0), None),
			"Hips": ((0, -3.4, 6.5), (0, -1.5, 6.7), "Root"),
			"Spine": ((0, -1.5, 6.7), (0, 0.1, 6.8), "Hips"),
			"Chest": ((0, 0.1, 6.8), (0, 1.5, 7.1), "Spine"),
			"Neck": ((0, 1.5, 7.1), (0, 3.1, 7.7), "Chest"),
			"Head": ((0, 3.1, 7.7), (0, 4.5, 7.85), "Neck"),
			"Jaw": (from_head(0, 3.2, 6.45), from_head(0, 4.1, 5.85), "Head"),
		}
		for s, sx in SIDES.items():
			p = [tuple(self.ear_point(sx, a, -0.15 * a)) for a in (0.0, 1.25, 2.5)]
			B["Ear" + s] = (p[0], p[1], "Head")
			B[f"Ear{s}2"] = (p[1], p[2], "Ear" + s)
		for i in range(4):
			B[f"Trunk{i + 1}"] = (at(self.trunk, TRUNK_S[i]), at(self.trunk, TRUNK_S[i + 1]), f"Trunk{i}" if i else "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (at(self.tail, TAIL_S[i]), at(self.tail, TAIL_S[i + 1]), f"Tail{i}" if i else "Hips")
		return B

	@staticmethod
	def ear_axes(sx):
		c, s = math.cos(math.radians(EAR_OUT)), math.sin(math.radians(EAR_OUT))
		return np.array([sx * c, -s, 0]), np.array([sx * s, c, 0])  # outwards, forwards through the ear

	@staticmethod
	def ear_bend(a, b):
		"""The ear is a shallow dish whose rim curls back; the lower lobe lies over the shoulder, with slack waves towards the edge."""
		a = np.maximum(a, 0)
		return -0.03 * a ** 2 + 0.07 * np.sin(2.6 * b + 0.9 * a) * smoothstep(0.7, 2.4, a) + 0.16 * smoothstep(0.5, 1.4, a) + 0.45 * smoothstep(0.3, -1.3, b) * smoothstep(0.5, 1.9, a)

	def ear_point(self, sx, a, b):
		o, n = self.ear_axes(sx)
		return np.array(EAR_AT) * (sx, 1, 1) + a * o + self.ear_bend(a, b) * n + np.array([0, 0, b])

	def ear_ab(self, P, sx):
		o, n = self.ear_axes(sx)
		q = P - np.array(EAR_AT) * (sx, 1, 1)
		a = q @ o
		return a, q[:, 2], q @ n - self.ear_bend(a, q[:, 2])

	def sd_ear(self, P, sx):
		a, b, h = self.ear_ab(P, sx)
		d = np.full(len(P), 1.0)
		near = (a > -1.2) & (a < 3.7) & (b > -3.9) & (b < 2.4) & (np.abs(h) < 1.0)
		if near.any():
			q = np.stack([a, b], 1)[near]
			r = EAR_THICK * 0.9
			e = sd_polygon(q, self.outline)
			t = np.abs(h[near]) - EAR_THICK - 0.07 * smoothstep(0.0, -0.8, e) + r  # thin at the rim
			e = np.maximum(e + r, 0)
			flat = np.sqrt(e * e + np.maximum(t, 0) ** 2) + np.minimum(np.maximum(t, e - 1e-9), 0) - r
			# The top edge folds over to the front in a soft roll.
			u, s = line_dist(q, self.hem)
			roll = np.sqrt(u * u + (h[near] - 0.09) ** 2) - (0.07 + 0.09 * np.sin(math.pi * np.clip(s * 1.05, 0, 1)))
			k = 0.12
			m = np.maximum(k - np.abs(flat - roll), 0) / k
			d[near] = np.minimum(flat, roll) - m * m * k * 0.25
		return d

	def sd_torso(self, P):
		def ring(y):
			Y, top, low, wid = self.torso
			y = np.clip(y, Y[0], Y[-1])
			t, b, w = np.interp(y, Y, top), np.interp(y, Y, low), np.interp(y, Y, wid)
			h = (t - b) / 2
			q = (P[:, 2] - (t + b) / 2) / h
			w = w * (1 - 0.13 * np.clip(q, -1, 1.3) - 0.07 * np.clip(q, 0, 1.3) ** 2)  # heavy below, narrow over the spine
			u = np.abs(P[:, 0]) / w
			k0 = np.sqrt(u * u + q * q)
			return k0 * (k0 - 1) / np.maximum(np.sqrt((u / w) ** 2 + (q / h) ** 2), 1e-9)
		y = P[:, 1]
		d = ring(y)
		g = (ring(y + 0.05) - ring(y - 0.05)) / 0.1
		d = d / np.sqrt(1 + g * g)
		out = np.maximum(np.maximum(self.torso[0][0] - y, y - self.torso[0][-1]), 0)
		return np.where(out > 0, np.sqrt(np.maximum(d, 0) ** 2 + out ** 2), d)

	def sdf(self, P):
		"""The parts, with the hollows of the head pressed in: temples, eye sockets, the nostrils between the finger tips."""
		d = super().sdf(P)
		near = P[:, 1] > 3.0
		if near.any():
			tip = P[near] * (1, 1, 1) - (0, *TIP)
			tip[:, 0] = np.abs(tip[:, 0])
			q = to_head(P[near])
			q[:, 0] = np.abs(q[:, 0])
			v = d[near] / HEAD_SCALE
			v = smax(v, -sd_ellipsoid(q, (1.36, 3.82, 8.14), (0.5, 0.52, 0.42)), 0.28)
			v = smax(v, -sd_ellipsoid(q, (1.2, 4.3, 7.45), (0.24, 0.24, 0.17)), 0.12)
			d[near] = smax(v * HEAD_SCALE, -sd_ellipsoid(tip, (0.1, 0.26, 0.02), (0.075, 0.14, 0.09)), 0.04)
		return d

	def along(self, path, P):
		"""Share of the way along a trunk or tail path, blended over near segments so it has no steps."""
		pts, _, S = path
		D, T = [], []
		for i in range(len(pts) - 1):
			t = seg_t(P, pts[i], pts[i + 1])
			D.append(_len(P - pts[i] - t[:, None] * (pts[i + 1] - pts[i])))
			T.append(S[i] + (S[i + 1] - S[i]) * t)
		D, T = np.stack(D, 1), np.stack(T, 1)
		w = np.exp(-(D - D.min(1, keepdims=True)) / 0.06)
		return (w * T).sum(1) / w.sum(1)

	def trunk_w(self, P):
		s = self.along(self.trunk, P)
		wh = smoothstep(0.29, 0.1, s)
		c = [smoothstep(b - 0.15, b + 0.15, s) for b in TRUNK_S[1:4]]
		w = {"Head": wh, "Trunk1": 1 - c[0] - wh, "Trunk2": c[0] - c[1], "Trunk3": c[1] - c[2], "Trunk4": c[2]}
		w = {n: np.maximum(v, 0) for n, v in w.items()}
		total = sum(w.values())
		return {n: v / total for n, v in w.items()}

	def ear_w(self, P, s):
		a = self.ear_ab(P, SIDES[s])[0]
		w1, w2 = smoothstep(0.0, 0.8, a), smoothstep(0.85, 1.9, a)
		return {"Head": 1 - w1, "Ear" + s: w1 - w2 * w1, f"Ear{s}2": w1 * w2}

	def skin(self, ob, arm):
		"""The ears lie close over the shoulders and the tusks along the trunk, but must not move with them."""
		super().skin(ob, arm)
		P = np.array([v.co[:] for v in ob.data.vertices])
		reg = self.regions(P)
		for i in np.nonzero(self.kind == BODY)[0]:
			s = "R" if P[i, 0] > 0 else "L"
			if reg[i] == "tusk":
				own, k = {"Head": 1.0}, 1.0
			elif reg[i] == "ear":
				own = {b: float(w[0]) for b, w in self.ear_w(P[i:i + 1], s).items()}
				k = float(smoothstep(0.2, 0.7, self.ear_ab(P[i:i + 1], SIDES[s])[0])[0])
			else:
				continue
			old = {ob.vertex_groups[g.group].name: g.weight for g in ob.data.vertices[i].groups}
			w = {b: old.get(b, 0) * (1 - k) + own.get(b, 0) * k for b in {*old, *own}}
			w = dict(sorted(((b, v) for b, v in w.items() if v > 0.02), key=lambda q: -q[1])[:4])
			for b in old:
				ob.vertex_groups[b].remove([int(i)])
			for b, v in w.items():
				ob.vertex_groups[b].add([int(i)], v / sum(w.values()), "REPLACE")

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.08):
			out.append(Part(name, sdf, k, bones, region, tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("barrel", self.sd_torso, 0, torso_w, "torso", 0.2)
		for s, sx in SIDES.items():
			add("blade" + s, ell((sx * 1.12, 0.8, 6.9), (0.74, 0.98, 1.65), rot_x(-10)), 0.4, torso_w, "torso", 0.2)
			add("hip" + s, ell((sx * 1.06, -3.6, 7.2), (0.88, 1.05, 1.2), rot_x(12)), 0.45, torso_w, "torso", 0.2)
		na, nb = (0, 1.4, 7.3), (0, 3.4, 7.75)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.6, 0, 1)
			wh = np.clip((t - 0.55) / 0.45, 0, 1) * 0.8
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 1.34, 0.94), 0.5, neck_w, "torso")
		head = const_w(Head=1)

		def add_head(name, sdf, k, region):
			add(name, lambda P: HEAD_SCALE * sdf(to_head(P)), HEAD_SCALE * k, head, region)
		add_head("skull", ell((0, 3.2, 8.08), (1.12, 1.02, 1.2)), 0.35, "head")
		add_head("forehead", ell((0, 3.72, 7.72), (0.93, 0.78, 1.42), rot_x(24)), 0.35, "head")
		for s, sx in SIDES.items():
			add_head("jowl" + s, ell((sx * 0.62, 3.3, 6.85), (0.6, 0.78, 0.92)), 0.35, "head")
			add_head("cheekbone" + s, cone((sx * 1.02, 3.35, 7.12), (sx * 0.72, 4.45, 6.98), 0.3, 0.3), 0.3, "head")
			add_head("brow" + s, cone((sx * 0.98, 3.72, 7.84), (sx * 0.8, 4.32, 7.76), 0.15, 0.16), 0.25, "head")
			root = from_head(sx * 0.56, 4.1, 7.0)
			add("sheath" + s, cone(root, (sx * SHEATH[0], *SHEATH[1:]), 0.4, 0.315), 0.18, head, "head")

		add("trunk", lambda P: sd_polyline(P, *self.trunk[:2])[0], 0.35, self.trunk_w, "trunk")
		tip = const_w(Trunk4=1)
		add("fingerU", cone((0, TIP[0] + 0.02, TIP[1] + 0.13), (0, TIP[0] + 0.4, TIP[1] + 0.14), 0.13, 0.065), 0.08, tip, "trunk")
		add("fingerL", cone((0, TIP[0], TIP[1] - 0.14), (0, TIP[0] + 0.28, TIP[1] - 0.16), 0.12, 0.075), 0.08, tip, "trunk")
		ja, jb = from_head(0, 3.3, 6.35), from_head(0, 4.12, 5.72)
		add("lip", cone(ja, jb, 0.42, 0.17), 0.12, lambda P: (lambda w: {"Jaw": w, "Head": 1 - w})(smoothstep(0.0, 0.45, seg_t(P, ja, jb))), "jaw")
		for s, sx in SIDES.items():
			q = np.linspace(0, len(TUSK) - 1, 19)
			pts, rad = (np.array([[spline(u, list(enumerate(c))) for c in zip(*rows)] for u in q]) for rows in (TUSK, [(r,) for r in TUSK_R]))
			add("tusk" + s, (lambda pts, rad: lambda P: sd_polyline(P, pts, rad)[0])(pts * (sx, 1, 1), rad[:, 0]), 0.02, head, "tusk")

			add("ear" + s, (lambda sx: lambda P: self.sd_ear(P, sx))(sx), 0.1, (lambda s: lambda P: self.ear_w(P, s))(s), "ear", 0.05)

		def tail_w(P):
			s = self.along(self.tail, P)
			c = [smoothstep(b - 0.1, b + 0.1, s) for b in TAIL_S[1:3]]
			wh = np.clip(1 - s / 0.15, 0, 1)
			return {"Hips": wh, "Tail1": np.maximum(1 - c[0] - wh, 0), "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, *self.tail[:2])[0], 0.3, tail_w, "tail")
		add("tuft", ell((0, -4.97, 3.25), (0.12, 0.17, 0.65)), 0.1, const_w(Tail3=1), "tuft")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.92, 0.75, 0.62)), ("B", BACK, "Hips", (1.15, 0.77, 0.59))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x * 0.97, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				lower_w = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25)
				if fb == "F":  # the elbow stands out behind, the wrist is a broad knob in front
					add("elbow" + s, ell((x, 0.72, 5.0), (0.54, 0.55, 0.68)), 0.35, upper_w, "leg", 0.2)
				else:  # the thigh is a broad slab with a web of skin to the belly, the heel bone shows behind
					add("thigh" + s, ell((x * 0.98, -3.4, 5.6), (0.86, 1.25, 1.8), rot_x(8)), 0.4, upper_w, "leg", 0.2)
					add("web" + s, cone((x * 0.95, -2.7, 5.1), (x * 0.95, -1.95, 4.85), 0.45, 0.32), 0.4, upper_w, "leg", 0.2)
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.35, upper_w, "leg", 0.2)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.15, lower_w, "leg")
				add("knob" + fb + s, ell((x, L["joint"][0] + 0.2, L["joint"][1]), (0.6, 0.6, 0.55)) if fb == "F" else ell((x, -3.86, 1.45), (0.42, 0.45, 0.6)), 0.3, lower_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(1.0, 0.6, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, cone((x, g - 0.02, 0.85), (x, g + 0.06, 0.3), 0.63, 0.82 if fb == "F" else 0.77), 0.2, w, "foot")
		return out

	def outward(self, P, e=0.02):
		"""Direction away from the skin, from the parts themselves."""
		g = np.stack([self.sdf(P + e * d) - self.sdf(P - e * d) for d in np.eye(3)], 1)
		return g / np.maximum(_len(g), 1e-9)[:, None]

	def build_mesh(self):
		"""The shared mesh, with the few folded or needle-thin triangles the decimation leaves evened out:
		they would show as slits when the trunk and the legs bend."""
		ob = super().build_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		bm.verts.ensure_lookup_table()
		slim = lambda v: v.co.y < -4.8 and v.co.z < 5.9 and abs(v.co.x) < 0.45  # the thin tail is fine as it is
		skin_faces = lambda: [f for f in bm.faces if self.kind[f.verts[0].index] == BODY and not any(slim(v) for v in f.verts)]
		self.refine_sockets(bm)
		skin = skin_faces()

		def bad():
			N = self.outward(np.array([f.calc_center_median()[:] for f in skin]))
			out = []
			for f, n in zip(skin, N):
				f.normal_update()
				longest = max(e.calc_length() for e in f.edges)
				if f.normal.dot(Vector(n)) < 0.35 or longest ** 2 > 24 * max(f.calc_area(), 1e-9):
					out.append(f)
			return out
		first = len(bad())
		for _ in range(12):
			faces = bad()
			if not faces:
				break
			edges = {e for f in faces for e in f.edges}
			near = {f for e in edges for f in e.link_faces}
			bmesh.ops.beautify_fill(bm, faces=list(near), edges=list(edges), use_restrict_tag=False, method="AREA")
			skin = skin_faces()
			verts = [v for v in {v for f in bad() for v in f.verts} if v.co.z > 0.05]
			verts = [v for v, n in zip(verts, self.regions(np.array([v.co[:] for v in verts]).reshape(-1, 3))) if n != "tusk"]
			if not verts:
				continue
			P = np.array([(0.5 * v.co + 0.5 * sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges))[:] for v in verts])
			for _ in range(3):  # back onto the skin
				P = P - self.sdf(P)[:, None] * self.outward(P)
			for v, q in zip(verts, P):
				v.co = q
		print(f"triangles evened out: {first} poor ones, {len(bad())} left")
		bm.normal_update()
		bm.to_mesh(ob.data)
		bm.free()
		ob.data.shade_smooth()
		return ob

	def refine_sockets(self, bm):
		"""Finer skin round the eyes: the chase close-up shows one eye at a third of the screen."""
		near = [f for f in bm.faces if self.kind[f.verts[0].index] == BODY
			and any(_len((np.array(f.calc_center_median()) - e["c"])[None])[0] < 0.5 for e in self.eyes.values())]
		n = len(bm.verts)
		edges = list({e for f in near for e in f.edges if e.calc_length() > 0.13})
		bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1)
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3 and any(v.index >= n or v.index < 0 for v in f.verts)])
		bm.verts.index_update()
		bm.verts.ensure_lookup_table()
		new = bm.verts[n:]
		P = np.array([v.co[:] for v in new])
		for _ in range(3):
			P = P - self.sdf(P)[:, None] * self.outward(P)
		for v, q in zip(new, P):
			v.co = q
		self.kind = np.append(self.kind, np.full(len(new), BODY))
		self.side = np.append(self.side, np.full(len(new), ""))

	def unwrap(self, ob):
		"""Like the shared unwrap, but part by part: in one go the curled trunk, tusks and ears fold over each other
		inside an island and leave flecks of their colours on one another."""
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		mid = np.array([p.center[:] for p in me.polygons])
		kind = np.array([self.kind[p.vertices[0]] for p in me.polygons])
		reg = self.regions(mid)
		front = np.array([p.normal[:] for p in me.polygons]) @ self.ear_axes(1)[1] * (mid[:, 0] > 0) + np.array([p.normal[:] for p in me.polygons]) @ self.ear_axes(-1)[1] * (mid[:, 0] <= 0) > 0
		group = np.where(kind != BODY, 0, 1)
		for a, b in (("jaw", "head"), ("tuft", "tail"), ("foot", "leg")):
			reg = np.where(reg == a, b, reg)
		names = ["torso", "head", "trunk", "tusk", "ear", "tail", "leg"]
		for i, n in enumerate(names):
			group = np.where((kind == BODY) & (reg == n), 10 * (i + 1) + 2 * (mid[:, 0] > 0) + (front if n == "ear" else 0), group)
		me.uv_layers.new(name="UVMap")
		for g in np.unique(group):
			me.polygons.foreach_set("select", group == g)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.context.tool_settings.mesh_select_mode = (False, False, True)
			bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
			# smart_project fills the square with each group: back to one scale for all, times the part's own detail.
			uv = me.uv_layers.active.data
			flat = area = 0
			for i in np.nonzero(group == g)[0]:
				p = me.polygons[i]
				q = np.array([uv[li].uv[:] for li in p.loop_indices])
				flat += 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, 0))))
				area += p.area
			k = math.sqrt(area / flat) * 0.02 * (2.6 if g == 0 else self.uv_detail(mid[group == g].mean(0), reg[group == g][0]))
			for i in np.nonzero(group == g)[0]:
				for li in me.polygons[i].loop_indices:
					uv[li].uv = uv[li].uv * k + Vector((3.0 * int(g), 0))  # apart, so no two groups share a corner
		self.pack(me)

	def pack(self, me, G=400):
		"""Fits the islands into the texture on a grid of G cells, largest first, each in the lowest free spot.
		(Blender's own packer leaves most of the square empty with this many small islands.)"""
		uv = me.uv_layers.active.data
		at = np.array([u.uv[:] for u in uv])
		islands = []
		for faces in mesh_linked_uv_islands(me):
			loops = [list(me.polygons[i].loop_indices) for i in faces]
			used = np.array(sorted({li for f in loops for li in f}))
			at[used] -= at[used].min(0)
			islands.append((used, [t for f in loops for t in ((f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1))]))
		steps = [(i / 9, j / 9) for i in range(10) for j in range(10 - i)]
		bary = np.array([(1 - i - j, i, j) for i, j in steps])

		def mask(tris, scale):
			T = at[np.array(tris)] * scale
			q = [bary @ T]
			big = _len(T.max(1) - T.min(1)) > 8
			if big.any():  # finer samples in the large triangles
				m = 60
				fine = np.array([(1 - (i + j) / m, i / m, j / m) for i in range(m + 1) for j in range(m + 1 - i)])
				q.append(fine @ T[big])
			c = np.concatenate([a.reshape(-1, 2) for a in q]).astype(int) + 1
			M = np.zeros(c.max(0)[::-1] + 2, bool)
			for dx, dy in np.ndindex(3, 3):
				M[c[:, 1] + dy - 1, c[:, 0] + dx - 1] = True
			return M

		def lay(scale):
			masks = [mask(t, scale) for _, t in islands]
			full, spots = np.zeros((G, G)), [None] * len(islands)
			for i in sorted(range(len(islands)), key=lambda i: -masks[i].sum()):
				best = None
				F = np.fft.rfft2(full)
				for turn in (0, 1):
					M = masks[i].T if turn else masks[i]
					h, w = M.shape
					if h > G or w > G:
						continue
					hit = np.fft.irfft2(F * np.conj(np.fft.rfft2(M, (G, G))), (G, G))[:G - h + 1, :G - w + 1] < 0.5
					rows = np.nonzero(hit.any(1))[0]
					if len(rows) and (best is None or rows[0] + h < best[0]):
						best = rows[0] + h, turn, rows[0], int(np.argmax(hit[rows[0]])), M
				if best is None:
					return None
				_, turn, y, x, M = best
				full[y:y + M.shape[0], x:x + M.shape[1]] += M
				spots[i] = turn, y, x
			return spots
		area = sum(mask(t, 100.0).sum() for _, t in islands)
		lo, spots, step = 80.0 * G / math.sqrt(area), None, 1.25
		while spots is None:
			lo *= 0.8
			spots = lay(lo)
		while step > 1.02:  # grow until it no longer fits
			got = lay(lo * step)
			lo, spots, step = (lo * step, got, step) if got else (lo, spots, math.sqrt(step))
		for (used, _), (turn, y, x) in zip(islands, spots):
			q = at[used] * lo + 1
			at[used] = ((q[:, ::-1] if turn else q) + (x, y)) / G
		for u, q in zip(uv, at):
			u.uv = q

	def uv_detail(self, c, region):
		return {"head": 1.45, "trunk": 1.35, "tusk": 1.2, "ear": 1.05, "leg": 1.05, "torso": 0.95}.get(region, 1.0)

	# -- skin --
	# lid: flat and clear of both the eye and the skin round it, so the squint reads. crack: the colour down in the wrinkles; dust: earth on the skin; bare: unpigmented pink; back: dust-pale top line.
	SKINS = {
		"Grey": dict(skin=rgb(152, 133, 115), back=rgb(174, 155, 135), crack=rgb(72, 63, 58), bare=rgb(186, 146, 132), dust=rgb(160, 138, 112), amount=0.25,
			nail=rgb(196, 182, 160), tuft=rgb(44, 38, 36), tusk=rgb(240, 228, 198), iris=rgb(158, 94, 38), lid=rgb(196, 168, 144)),
		"Brown": dict(skin=rgb(124, 96, 74), back=rgb(150, 118, 90), crack=rgb(62, 43, 32), bare=rgb(176, 126, 104), dust=rgb(176, 138, 98), amount=0.85,
			nail=rgb(190, 164, 130), tuft=rgb(48, 34, 28), tusk=rgb(236, 220, 184), iris=rgb(156, 90, 36), lid=rgb(186, 148, 114)),
		"White": dict(skin=rgb(214, 193, 182), back=rgb(228, 212, 198), crack=rgb(152, 116, 106), bare=rgb(226, 164, 152), dust=rgb(222, 200, 176), amount=0.3,
			nail=rgb(236, 222, 202), tuft=rgb(176, 140, 112), tusk=rgb(246, 236, 210), iris=rgb(166, 106, 48), lid=rgb(180, 126, 110)),
		"Red": dict(skin=rgb(128, 108, 98), back=rgb(164, 94, 64), crack=rgb(84, 42, 28), bare=rgb(182, 122, 100), dust=rgb(163, 88, 57), amount=1.0,
			nail=rgb(186, 142, 110), tuft=rgb(60, 36, 28), tusk=rgb(236, 214, 176), iris=rgb(158, 92, 36), lid=rgb(208, 156, 126)),
	}

	def eye_look(self, variant):
		return dict(iris=self.SKINS[variant]["iris"], pupil=19, ring=self.SCLERA["ring"], ball=rgb(*self.SCLERA["rgb"]), lid=1.0)

	def paint_all(self, raster, variant):
		M, K = raster[2:4]
		k = K[M]
		self.on_lid = k[k != EYE] != BODY  # paint() gives the lids their own colour
		return self.shade_sclera(super().paint_all(raster, variant), raster, variant)

	SCLERA = dict(rgb=(236, 231, 222), ring=44, turn=0.2)  # the staredown keeps a corner of white open in the squint slit

	def shade_sclera(self, img, raster, variant):
		"""Repaints the eyeballs: an off-white of the eye round a smaller iris that is turned a little towards the nose
		(the animal glares at whoever is in front of it), shaded so it is not flat: greyer towards the back of the ball
		and under the upper lid. The squint slit keeps white at the corners in every frame."""
		P, M, K, S = raster[0], raster[2], raster[3], raster[4]
		L = self.eye_look(variant)
		ring, pupil = self.SCLERA["ring"], L["pupil"]
		for e in self.eyes.values():
			m = M & (K == Z.EYE) & (S == e["sx"])
			q = P[m] - e["c"]
			q /= _len(q)[:, None]
			f, u, s = e["f"], e["u"], e["s"]
			fw = np.array([0, 1.0, 0]) - f[1] * f
			g = Z.unit(f + self.SCLERA["turn"] * Z.unit(fw))
			back = np.degrees(np.arccos(np.clip(q @ f, -1, 1)))
			ang = np.degrees(np.arccos(np.clip(q @ g, -1, 1)))
			white = np.asarray(L["ball"], float) * (1 - 0.13 * smoothstep(ring + 8, 100, back) - 0.07 * smoothstep(0.1, 0.8, q @ u))[:, None]
			iris = np.asarray(L["iris"], float) * (0.8 + 0.35 * smoothstep(0.3, -0.5, q @ u))[:, None]
			iris = mix(iris, iris * 0.55, smoothstep(ring - 9, ring - 1, ang))  # a darker limbal rim
			c = mix(white, iris, smoothstep(ring + 2, ring - 2, ang))
			c = mix(c, rgb(24, 17, 20), smoothstep(pupil + 3, pupil - 3, ang))
			hl = Z.unit(g + 0.42 * u + 0.22 * s * np.sign(s[1] or 1))
			c = mix(c, rgb(253, 251, 247), smoothstep(14, 9, np.degrees(np.arccos(np.clip(q @ hl, -1, 1)))))
			img[m] = np.clip(c, 0, 1)
		return img

	def skin_height(self, P, reg):
		"""Relief of the skin: 0 on the smooth, about -1 down in a fold. reg: the regions as masks."""
		x, y, z = P.T
		ax = np.abs(x)
		n1, n2 = noise3(P * 0.9 + 7), noise3(P * 2.3 + 31)
		wob = (n2 - 0.5) * 0.3 + (n1 - 0.5) * 0.5
		dip = lambda d, w: np.exp(-(d / w) ** 2)
		leg = reg["leg"] | reg["foot"]
		# A net of cracks in two sizes. On the legs the cells lie flat; on the body they hang.
		tall = np.where(z < 4.5, (z - 4.5) * 1.35, (z - 4.5) * 0.62)
		Q = np.stack([x + 0.35 * wob, y + 0.45 * wob, tall + 0.25 * wob], 1)
		big, small = cracks(Q / 0.32), cracks(Q / 0.16 + 9)
		calm = np.where(reg["ear"], 0.25, np.where(reg["head"], 0.75, 1.0)) * (0.55 + 0.75 * smoothstep(0.3, 0.7, n1))
		h = -calm * (0.5 * smoothstep(0.17, 0.0, big) * smoothstep(0.25, 0.6, n2) + 0.24 * smoothstep(0.2, 0.0, small))
		# Larger folds on the flanks, neck, shoulder and groin.
		q = np.stack([y + 0.35 * wob, z + 0.2 * wob], 1)
		flank = (reg["torso"] | reg["leg"]) & (z > 3.9)
		if flank.any():
			f = np.zeros(flank.sum())
			for deep, w, pts in FOLDS:
				d, s = line_dist(q[flank], curve(pts))
				f = np.maximum(f, deep * dip(d, w * (0.45 + 0.8 * np.sin(math.pi * s))) * np.sin(math.pi * np.clip(s, 0.03, 0.97)) ** 0.5)
			h[flank] -= 1.0 * f
		# Loose stockings: wrinkles round the elbow, wrist, knee and ankle, never quite level.
		for fb, L in (("F", FRONT), ("B", BACK)):
			m = leg & (np.sign(y + 0.5) == (1 if fb == "F" else -1))
			for i, r in enumerate(RINGS[fb]):
				d = z[m] - r - 0.42 * wob[m] - 0.05 * np.sin(3 * (ax[m] + y[m]) + i * 2.1) - 0.09 * (y[m] - L["joint"][0])
				h[m] -= (0.55 + 0.35 * math.sin(i * 2.4)) * dip(d, 0.055) * smoothstep(0.2, 0.55, noise3(P[m] * 1.3 + i * 5.3))
		# The trunk: many rings, wide apart at the root and close at the tip, broken up on the sides.
		m = reg["trunk"]
		if m.any():
			s = self.along(self.trunk, P[m]) + 0.02 * wob[m]
			ring = np.zeros(m.sum())
			at, i = 0.05, 0
			while at < 0.96:
				gap = (0.03 - 0.012 * at) * (1 + 0.45 * math.sin(i * 2.7))
				ring = np.maximum(ring, (0.72 + 0.28 * math.sin(i * 1.9)) * dip(s - at - 0.004 * np.sin(ax[m] * 5 + i), 0.0052))
				at, i = at + gap, i + 1
			h[m] = 0.35 * h[m] - ring * (0.6 + 0.6 * smoothstep(0.3, 0.6, n2[m]))
		# The head: rings of fine folds round each eye, crow's feet and lines across the forehead's foot.
		m = reg["head"] | m
		for e in self.eyes.values():
			d = (P[m] - e["c"]) / HEAD_SCALE
			u, v = d @ e["s"] / 1.35, d @ e["u"] / 1.35
			f = np.zeros(m.sum())
			for i, (wide, high, deep) in enumerate(((0.3, 0.22, 1.0), (0.42, 0.31, 0.7), (0.6, 0.4, 0.5), (0.34, -0.2, 0.9), (0.5, -0.29, 0.65), (0.62, -0.4, 0.5), (0.7, -0.54, 0.35))):
				arc = high * (1 - (u / wide) ** 2) + 0.05 * u * e["sx"] + 0.16 * wob[m] * (i % 3 > 0)  # a bag of skin above, more below
				f = np.maximum(f, deep * dip(v - arc, 0.024) * smoothstep(1.15, 0.7, np.abs(u) / wide))
			r = _len(d)
			h[m] *= smoothstep(0.3, 0.5, r)  # smooth, calm skin next to the lids
			h[m] -= 0.8 * f * smoothstep(1.08, 0.95, r)
		# Ears: raised veins, slack ripples near the rim.
		for sx in (-1, 1):
			m = reg["ear"] & (np.sign(x) == sx)
			if not m.any():
				continue
			a, b, _ = self.ear_ab(P[m], sx)
			q = np.stack([a, b], 1) + 0.12 * (n2[m] - 0.5)[:, None]
			v = np.zeros(m.sum())
			for i, pts in enumerate(EAR_VEINS):
				d, s = line_dist(q, curve(pts))
				v = np.maximum(v, dip(d, 0.055 - 0.028 * s) * smoothstep(1.0, 0.75, s) * (1.0 if i in (0, 2, 4) else 0.75))
			h[m] += 0.8 * v
		return h

	def paint(self, P, N, region, variant):
		C = self.SKINS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		on = lambda *names: np.isin(region, names)
		reg = {n: region == n for n in ("torso", "head", "trunk", "jaw", "tusk", "ear", "tail", "tuft", "leg", "foot")}
		n = len(P)
		if n not in self.heights:  # the same for every colour
			up = np.array([0, 0.3, 1.0]) - (N @ np.array([0, 0.3, 1.0]))[:, None] * N
			up /= np.maximum(_len(up), 0.3)[:, None]
			h = self.skin_height(P, reg)
			slope = self.skin_height(P + 0.028 * up, reg) - self.skin_height(P - 0.028 * up, reg)
			occ = self.occlusion(P, N, (0.08, 0.2, 0.45))
			under = ~(reg["ear"] | reg["head"])
			with self.no_ears():  # the ears move: no shadow of theirs stays on the shoulders
				occ[under] = self.occlusion(P[under], N[under], (0.08, 0.2, 0.45))
			self.heights[n] = h, slope, occ
		h, slope, occ = self.heights[n]
		broad, blotch = noise3(P * 0.55 + 3), noise3(P * 1.7 + 17)
		s_trunk = np.where(reg["trunk"], self.along(self.trunk, P), 0)

		col = np.tile(C["skin"], (n, 1))
		col = mix(col, C["back"], 0.85 * smoothstep(5.2, 8.6, z + 0.8 * (broad - 0.5)) * smoothstep(-0.5, 0.8, nz))
		col = mix(col, C["skin"] * 0.8, 0.55 * smoothstep(5.4, 3.9, z) * smoothstep(0.2, -0.8, nz) * ~on("foot"))
		col = mix(col, C["skin"] * 0.82, 0.45 * smoothstep(2.6, 0.5, z) * on("leg", "foot"))
		col = col * (0.93 + 0.14 * blotch)[:, None] * (0.95 + 0.1 * noise3(P * 5.0 + 2))[:, None]
		# Earth: thrown over the back and head, thinning out down the sides, and caked round the feet.
		fall = z + 2.6 * (broad - 0.5) + 1.1 * (blotch - 0.5)
		dust = smoothstep(2.2, 8.4, fall) * (0.62 + 0.38 * smoothstep(-0.6, 0.7, nz))
		dust = dust * np.where(reg["trunk"], smoothstep(0.72, 0.12, s_trunk), 1)
		dust = np.maximum(dust, 0.6 * on("foot", "leg") * smoothstep(1.7, 0.2, z + blotch - 0.5))
		if variant == "Brown":  # dried mud: paler plates low on the body, still soft at the edges
			dust = np.maximum(0.45 * dust, 0.8 * smoothstep(0.5, 0.66, 0.6 * broad + 0.4 * blotch) * smoothstep(8.0, 5.5, z))
		col = mix(col, C["dust"] * (0.92 + 0.16 * blotch)[:, None], np.clip(C["amount"] * dust, 0, 0.92))
		# Ears: thinner, warmer skin in front, darker frayed edge.
		rim, front = np.zeros(n), np.zeros(n)
		for sx in (-1, 1):
			m = reg["ear"] & (np.sign(x) == sx)
			if m.any():
				a, b, _ = self.ear_ab(P[m], sx)
				rim[m] = smoothstep(-0.24, -0.02, sd_polygon(np.stack([a, b], 1), self.outline) + 0.12 * (blotch[m] - 0.5)) * smoothstep(0.3, 1.0, a)
				front[m] = smoothstep(0.0, 0.5, N[m] @ self.ear_axes(sx)[1]) * smoothstep(0.2, 1.0, a)
		col = mix(col, C["bare"], front * (0.3 if variant != "White" else 0.55))
		col = mix(col, C["crack"], 0.42 * rim)
		# Freckles of bare pink skin on the trunk's face and tip.
		fre = smoothstep(0.62, 0.74, noise3(P * 5.5 + 40)) * reg["trunk"] * smoothstep(0.3, 0.0, s_trunk) * smoothstep(0.0, 0.6, N[:, 1])
		col = mix(col, C["bare"], np.maximum(0.3 * fre, 0.6 * reg["trunk"] * smoothstep(0.93, 1.0, s_trunk)))
		# The mouth and the lips of the tusk sheaths.
		col = mix(col, C["bare"] * 0.75, 0.75 * reg["jaw"] * smoothstep(0.1, 0.6, nz) * smoothstep(3.5, 3.9, to_head(P)[:, 1]))
		gum = np.min([_len(P - np.array([sx * SHEATH[0], *SHEATH[1:]])) for sx in (-1, 1)], 0)
		col = mix(col, C["crack"], 0.45 * reg["head"] * smoothstep(0.36, 0.28, gum))
		# Relief: the wrinkles hold dark, their lower lips catch the light.
		deep = np.clip(-h, 0, 1.2)
		col = mix(col, C["crack"], np.clip(0.62 * deep, 0, 0.8))
		col = mix(col, C["crack"], 0.28 * np.clip(h, 0, 1) * reg["ear"])
		col = col * (1 - 0.26 * np.clip(slope, -1, 1))[:, None]
		# Dark damp skin close round the eyes.
		for e in self.eyes.values():
			r = _len((P - e["c"]) / HEAD_SCALE @ np.stack([e["s"] / 1.25, e["u"], e["f"]], 1))
			col = mix(col, C["crack"], 0.6 * smoothstep(0.34, 0.17, r) * on("head", "trunk"))
		# Two nostrils between the finger tips.
		for sx in (-1, 1):
			r = _len((P - np.array([sx * 0.1, TIP[0] + 0.17, TIP[1] + 0.01])) / np.array([0.09, 0.2, 0.1]))
			col = mix(col, C["crack"] * 0.45, reg["trunk"] * smoothstep(1.15, 0.7, r))
		# Tusks: ivory, stained and lined towards the root.
		t = smoothstep(6.3, 5.1, y + 0.35 * (noise3(P * np.array([9, 2, 2])) - 0.5))
		ivory = mix(np.tile(C["tusk"], (n, 1)), C["tusk"] * np.array([0.62, 0.48, 0.33]), 0.9 * t)
		ivory = ivory * (0.94 + 0.1 * noise3(P * np.array([14, 3, 14])))[:, None]
		col = np.where(reg["tusk"][:, None], ivory, col)
		col = mix(col, C["tuft"], np.maximum(reg["tuft"], reg["tail"] * smoothstep(4.15, 3.85, z)))
		# Toenails: worn, rounded shields with a dark cuticle.
		for L, nails in ((FRONT, (-64, -32, 0, 32, 64)), (BACK, (-51, -17, 17, 51))):
			for sx in (-1, 1):
				g = L["ground"] + 0.05
				near = reg["foot"] & (np.abs(y - g) < 1.1) & (np.abs(x - sx * LEG_X) < 1.1)
				ang = np.degrees(np.arctan2(x - sx * LEG_X, y - g))
				for a in nails:
					u, v = (ang - a) / 12.0, (z - 0.17) / np.where(z > 0.17, 0.25, 0.3)
					r = (np.abs(u) ** 2.4 + np.abs(v) ** 2.4) ** (1 / 2.4)
					col = mix(col, C["crack"], 0.7 * near * smoothstep(1.35, 1.05, r) * (nz > -0.6))
					col = mix(col, C["nail"] * (0.84 + 0.2 * smoothstep(-0.6, 0.8, v))[:, None], near * smoothstep(1.02, 0.86, r) * (nz > -0.6))
		shade = (0.97 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)) * (1 - 0.42 * occ)
		col = col * shade[:, None]
		# The lids: one clean tone, a touch deeper towards the brow.
		q = P[self.on_lid]
		if len(q):
			col[self.on_lid] = C["lid"]
			for e in self.eyes.values():
				lon = np.degrees(np.arctan2((q - e["c"]) @ e["u"], (q - e["c"]) @ e["f"]))
				mine = np.sign(q[:, 0]) == e["sx"]
				edge = np.where(lon > 0, lon - self.LID["open"], self.LID["low"] - lon)
				i = np.nonzero(self.on_lid)[0][mine]
				col[i] *= ((1 - 0.15 * smoothstep(30, 100, edge)) * (1 - 0.5 * smoothstep(9, 5, edge)))[mine][:, None]
		return col

	@contextmanager
	def no_ears(self):
		whole = self.PARTS
		self.PARTS = [p for p in whole if p.region != "ear"]
		try:
			yield
		finally:
			self.PARTS = whole

	def luau(self):
		"""The noose goes behind the ears, so they don't count when the neck is measured."""
		with self.no_ears():
			return super().luau()

	# -- pictures: the shared cameras, further back for the raised trunk --
	def view(self, name):
		cam = super().view(name)
		cam.data.lens *= 0.7
		cam.location.z += 1.1
		return cam

	def eye_view(self, arm=None):
		cam = super().eye_view(arm)
		cam.data.lens *= 0.6
		return cam

	def previews(self):
		super().previews()
		render_setup((900, 500), 12)
		self.load(os.path.join(OUT_ANIMALS, f"{self.SPECIES}_{self.VARIANTS[0]}.glb"), (0, 0, 0), 0)
		Z.capsule_player(0.0, self.HI[1] + 0.9)
		camera((24, 1.2, 5.5), (0, 1.2, 4.5), lens=40)
		render(os.path.join(OUT_PREV, "elephant_scale.png"))

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		v = lambda x, y, z: Vector((x, y, z))

		def trunk(*rots):  # a number pitches the joint (+ swings the trunk forwards and up)
			for i, R in enumerate(rots):
				b[f"Trunk{i + 1}"] = (R if hasattr(R, "to_4x4") else Rx(R), None)

		def ears(left, right=None, tip=0.0, tip_r=None, lift=0.0, hang=0.0):
			"""Degrees each ear swings out from its rest (- pins it back); tip: the outer half on top of that;
			hang: turns them back upright under a lowered head."""
			for n, sx, a, c in (("L", -1, left, tip), ("R", 1, left if right is None else right, tip if tip_r is None else tip_r)):
				b["Ear" + n] = (Rx(hang) @ Rz(sx * a) @ Ry(-sx * lift), None)
				b[f"Ear{n}2"] = (Rz(sx * c), None)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)
		if clip == "Idle":
			br = s(2)
			sway = s(1)
			b["Hips"] = (Ry(0.9 * sway), v(0.05 * sway, 0, -0.02))
			b["Spine"] = (Rx(0.5 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(0.4 * br), v(0, 0, -0.07 + 0.02 * br))  # low enough that the forelegs never stretch and lift the soles
			look = lambda ph: s(1, ph) * (0.6 - 0.4 * s(1, ph))  # hardly any turn at first: the squint plays then, and both eyes must show
			b["Neck"] = (Rz(3 * look(-0.05)) @ Rx(-1 + 1.0 * s(2, 0.1)), None)
			b["Head"] = (Rz(4 * look(-0.1)) @ Ry(-2 * s(1, 0.05)) @ Rx(1.2 * s(2, 0.2)), None)
			ears(4 + 8 * s(2, 0.0), tip=7 * s(2, -0.14))
			trunk(Ry(6 * s(1, -0.1)) @ Rx(2 * s(2)), Ry(8 * s(1, -0.2)) @ Rx(3 * s(2, -0.1)), Ry(10 * s(1, -0.3)) @ Rx(-4 + 5 * s(2, -0.2)), Ry(9 * s(1, -0.4)) @ Rx(8 + 14 * s(2, -0.3)))
			tail(Ry(6 * s(2, 0.1)), Ry(9 * s(2, -0.02)), Ry(13 * s(2, -0.14)))
		elif clip == "Walk":
			# Each end turns with the foot it is setting down, and the weight leans away from the side whose legs are swinging.
			c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
			b["Hips"] = (Rz(-2 * c(0.0)) @ Ry(-1.0 * c(0.9)), v(0.09 * c(0.05), 0, -0.05 + 0.02 * c(0.14, 2)))
			b["Spine"] = (Rz(c(0.0) - c(0.24)) @ Ry(0.5 * c(0.9)), None)
			b["Chest"] = (Rz(c(0.0) - c(0.24)) @ Ry(0.5 * c(0.9) - 0.8 * c(0.13)), v(0, 0, 0.02 * c(0.38, 2)))
			b["Neck"] = (Rz(1.5 * c(0.24)) @ Rx(-1.5 - 1.2 * c(0.32, 2)), None)
			b["Head"] = (Rz(0.5 * c(0.24)) @ Ry(1.0 * c(0.2)) @ Rx(0.5 - 1.0 * c(0.36, 2)), None)
			ears(3 + 6 * s(2, 0.05), tip=6 * s(2, -0.1))
			trunk(Ry(6 * s(1, -0.05)) @ Rx(3 * s(2, 0.0)), Ry(8 * s(1, -0.15)) @ Rx(4 * s(2, -0.1)), Ry(9 * s(1, -0.25)) @ Rx(-3 + 6 * s(2, -0.2)), Ry(9 * s(1, -0.35)) @ Rx(12 + 8 * s(2, -0.3)))
			tail(Ry(8 * s(1, 0.2)), Ry(10 * s(1, 0.08)), Ry(13 * s(1, -0.04)))
		elif clip in ("Run", "Flee"):
			A = 1.25 if clip == "Flee" else 1.0
			b["Hips"] = (Rz(4 * A * s(1, 0.05)) @ Ry(3 * A * s(1, 0.02)) @ Rx(0.6 * s(2, 0.3)), v(0.16 * s(1, 0.9), 0, -0.07 + 0.05 * A * s(2, 0.05)))
			b["Spine"] = (Rz(-3 * A * s(1, 0.05)) @ Ry(-2.2 * A * s(1, 0.95)), None)
			b["Chest"] = (Rz(-3.5 * A * s(1, 0.0)) @ Ry(-2.4 * A * s(1, 0.8)) @ Rx(0.6 * s(2, 0.3)), v(0, 0, 0.05 * s(2, 0.3)))
			if clip == "Run":
				b["Neck"] = (Rz(3 * s(1, 0.0)) @ Rx(3 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.5 * s(1, 0.9)) @ Ry(3 * s(1, 0.8)) @ Rx(4 + 2.5 * s(2, 0.95)), None)
				ears(19 + 14 * s(2, 0.0), tip=-6 + 13 * s(2, -0.15))
				trunk(Ry(6 * s(1)) @ Rx(12 + 5 * s(2)), Ry(8 * s(1, -0.1)) @ Rx(6 + 7 * s(2, -0.1)), Ry(9 * s(1, -0.2)) @ Rx(4 + 9 * s(2, -0.2)), Ry(9 * s(1, -0.3)) @ Rx(18 + 12 * s(2, -0.3)))
				tail(Rx(-24 + 5 * s(2)), Rx(-10 + 7 * s(2, -0.12)), Rx(-4 + 10 * s(2, -0.25)) @ Ry(8 * s(1)))
			else:
				b["Neck"] = (Rz(3 * s(1, 0.0)) @ Rx(7 + 3.5 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.5 * s(1, 0.9)) @ Ry(3 * s(1, 0.8)) @ Rx(6 + 3 * s(2, 0.95)), None)
				b["Jaw"] = (Rx(-14 - 4 * s(2)), None)
				ears(60 + 7 * s(2, 0.0), tip=6 + 9 * s(2, -0.15), lift=5)
				trunk(Ry(3 * s(1)) @ Rx(52 + 4 * s(2)), Ry(4 * s(1, -0.1)) @ Rx(50 + 5 * s(2, -0.1)), Ry(5 * s(1, -0.2)) @ Rx(44 + 7 * s(2, -0.2)), Rx(-4 + 9 * s(2, -0.3)))
				tail(Rx(-48 + 5 * s(2)), Rx(-26 + 7 * s(2, -0.12)), Rx(-8 + 10 * s(2, -0.25)) @ Ry(9 * s(1)))
		elif clip == "Graze":
			# Reach down (0-24), curl round the grass (24-44), lift it to the mouth (44-68), chew (68-92), let go.
			q = lambda *p: spline(f, p, period=120)
			chew = pulse(t, 0.72, 0.16) * math.sin(TAU * 10 * t)
			side = q((0, 0), (22, 5), (44, 2), (68, 0), (95, -2))
			b["Chest"] = (Rx(-2 + 0.4 * s(2)), v(0, 0, -0.05))
			b["Neck"] = (Rz(0.6 * side) @ Rx(q((0, -3), (24, -5), (44, -4), (68, 0), (90, -1))), None)
			b["Head"] = (Rz(0.6 * side) @ Rx(q((0, -2), (24, -4), (44, -3), (68, 4), (90, 1)) + chew), None)
			b["Jaw"] = (Rx(q((0, 0), (52, 0), (66, -20), (74, -6), (92, -3), (104, 0)) - 4 * abs(chew)), None)
			at = (0, 24, 44, 56, 68, 84, 102)
			pitch = lambda *deg: Rx(q(*zip(at, deg)))
			trunk(pitch(11, 23, 32, 56, 76, 76, 50) @ Ry(side), pitch(-9, 2, 10, -20, -74, -74, -24) @ Ry(side),
				pitch(9, 2, -38, -74, -90, -90, -60), pitch(13, -2, -70, -76, -86, -86, -46))
			ears(4 + 8 * s(3), tip=7 * s(3, -0.14))
			tail(Ry(7 * s(3, 0.1)), Ry(10 * s(3, -0.02)), Ry(14 * s(3, -0.14)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rear = q((0, 0), (4, -2), (12, 13), (17, 15), (23, 0), (26, -2.5), (31, 0.5), (36, 0))
			b["Hips"] = (Rx(rear), v(0, q((0, 0), (12, -0.25), (18, -0.25), (25, 0.1), (36, 0)), q((0, 0), (4, -0.2), (12, -0.12), (17, -0.1), (24, -0.24), (30, -0.05), (36, 0))))
			b["Spine"] = (Rx(q((0, 0), (12, 3), (17, 3), (25, -2), (36, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (12, 3), (17, 3), (25, -2), (36, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (4, -3), (13, 7), (18, 8), (25, -4), (30, 3), (36, 0))), None)
			b["Head"] = (Rz(q((0, 0), (12, 0), (16, 5), (20, -5), (25, 3), (36, 0))) @ Rx(q((0, 0), (4, -2), (13, 12), (18, 13), (25, 4), (30, 5), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (6, -4), (12, -26), (19, -28), (26, -14), (32, -3), (36, 0))), None)
			w = q((0, 0), (4, -8), (11, 62), (19, 66), (26, 57), (31, 22), (36, 0))
			ears(w, tip=q((0, 0), (6, -12), (13, 16), (17, 2), (21, 16), (27, -4), (36, 0)), lift=q((0, 0), (11, 9), (25, 7), (36, 0)))
			up = q((0, 0), (4, 0.04), (13, 0.97), (19, 1.05), (26, 0.7), (32, 0.12), (36, 0))
			buzz = q((0, 0), (11, 0), (13, 5), (15, -4), (17, 5), (19, -4), (22, 0), (36, 0))
			trunk(46 * up, 40 * up + buzz, 36 * up + buzz, -26 * up - buzz)
			stiff = q((0, 0), (10, 1), (24, 0.9), (36, 0))
			tail(Rx(-45 * stiff), Rx(-24 * stiff), Rx(-10 * stiff))
			share = min(1.0, max(0.0, q((0, 1), (9, 0), (27, 0), (36, 1))))  # of Idle's first pose, so the clip starts and ends in it
			for n, (R, tr) in self.body("Idle", 0, 0).items():
				R0, tr0 = b.get(n, (None, None))
				R = Quaternion().slerp((R or Rx(0)).to_quaternion(), share).to_matrix()
				b[n] = (R @ (R0 or Rx(0)), (tr or v(0, 0, 0)) * share + (tr0 or v(0, 0, 0)))
		elif clip == "Struggle":
			# Leaning back on the rope, swinging the head and trunk and stamping one forefoot, then the other.
			tw, tug = s(1), 0.5 + 0.5 * s(2, 0.1)
			b["Hips"] = (Rz(3.5 * tw) @ Ry(3 * s(1, 0.1)) @ Rx(4 + 3 * tug), v(0.12 * tw, -0.35 - 0.3 * tug, -0.35 - 0.1 * tug))
			b["Spine"] = (Rz(-3 * tw) @ Ry(-2 * tw), None)
			b["Chest"] = (Rz(-4 * tw) @ Ry(3.5 * s(1, 0.2)) @ Rx(2 * tug), None)
			b["Neck"] = (Rz(10 * s(1, 0.3)) @ Rx(3 + 7 * s(2, 0.3)), None)
			b["Head"] = (Rz(12 * s(1, 0.2)) @ Ry(-10 * s(1, 0.2)) @ Rx(5 + 8 * s(2, 0.2)), None)
			b["Jaw"] = (Rx(-16 - 7 * s(2)), None)
			ears(44 + 16 * s(2, 0.05), 44 + 16 * s(2, 0.15), tip=12 * s(2, -0.1), tip_r=12 * s(2, 0.0), lift=4)
			trunk(Ry(14 * s(1, 0.1)) @ Rx(34 + 14 * s(2, 0.15)), Ry(17 * s(1, 0.0)) @ Rx(18 + 16 * s(2, 0.02)), Ry(20 * s(1, -0.1)) @ Rx(12 + 18 * s(2, -0.1)), Ry(20 * s(1, -0.2)) @ Rx(14 + 20 * s(2, -0.22)))
			tail(Rx(-30) @ Ry(16 * s(2)), Rx(-14) @ Ry(18 * s(2, -0.12)), Ry(24 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(3) + 0.15 * s(6)
			sway = s(1)
			b["Hips"] = (Ry(1.6 * sway) @ Rx(0.5), v(0.09 * sway, 0, -0.16 + 0.03 * br))
			b["Spine"] = (Rx(-1.5 + 1.2 * br), v(0, 0, 0.05 * br))
			b["Chest"] = (Rx(-2.5 + 1.1 * br), v(0, 0, -0.06 + 0.05 * br))
			b["Neck"] = (Rz(2 * s(1, -0.07)) @ Rx(-13 + 1.3 * s(3, -0.12)), None)
			b["Head"] = (Rz(2 * s(1, -0.16)) @ Ry(2 * sway) @ Rx(-9 + 1.3 * s(3, -0.2)), None)
			b["Jaw"] = (Rx(-13 - 4 * s(3, -0.1)), None)
			ears(7 + 3 * s(3, -0.1), tip=1 + 2 * s(3, -0.2), lift=-1, hang=20)
			trunk(Rx(10), Rx(3) @ Ry(2 * sway), Rx(74), Rx(-14) @ Rz(6 * sway))
			tail(Ry(3 * sway), Ry(4 * s(1, -0.1)), Ry(6 * s(1, -0.2)))
		return b

	def trunk_gap(self, basis):
		"""How high the lowest point of the posed trunk is above the ground."""
		P = self.rig.fk(basis)
		# The two finger tips reach past the end of the path.
		pts = np.concatenate([self.trunk[0], [(0, TIP[0] + 0.4, TIP[1] + 0.14), (0, TIP[0] + 0.28, TIP[1] - 0.16)]])
		rad = np.append(self.trunk[1], (0.07, 0.08))
		z = np.zeros(len(pts))
		for bone, w in self.trunk_w(pts).items():
			M = np.array(P[bone] @ self.rig.rest[bone].inverted())
			z += w * (pts @ M[2, :3] + M[2, 3])
		return float((z - rad).min())

	def pose(self, clip, f):
		"""The trunk rests on the ground in Exhausted and never sinks into it in Graze or Startle: it bows to fit."""
		basis = super().pose(clip, f)
		if clip in ("Exhausted", "Graze", "Startle") and self.trunk_gap(basis) < 0.03:
			def turned(a):
				out = dict(basis)
				for n, q in (("Trunk1", a), ("Trunk2", -1.6 * a), ("Trunk3", 0.6 * a)):
					out[n] = basis[n] @ self.rig.basis(n, Rx(q))
				return out
			lo, hi = 0.0, 55.0
			for _ in range(16):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if self.trunk_gap(turned(mid)) < 0.03 else (lo, mid)
			basis = turned(hi)
		return basis

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle" and front:
			tuck = spline(f, [(0, 0), (8, 0), (13, 0.35), (19, 0.35), (24, 0), (36, 0)]) if key == "FL" else 0.0  # one forefoot folds higher than the other
			return self.air_follow(P, leg, dy=0.1, dz=tuck, pitch=-20 - 30 * tuck, blend=0.5)
		if clip == "Struggle" and front:
			up = pulse(t, 0.25 if key == "FL" else 0.75, 0.2)
			F, th = self.stance(P, leg)
			return F + Vector((0, 0.15 * up, 1.0 * up)), th * (1 - up) - math.radians(28) * up
		return None


if __name__ == "__main__":
	main(Elephant)
