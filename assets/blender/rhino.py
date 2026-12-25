"""Farmerville rhino generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/rhino.py --preview     # options in zone6_common.py

A white rhino: a long, heavy wedge of a head hung low from the nape hump, square lips, two fibrous horns, trumpet ears at
the back of the crown, a barrel belly, sculpted skin folds and stout legs on three broad toes. The hide is painted from a
height field (cracked net, wrinkles, folds), lit from above; the horns are turned as clean rings and set into fleshy pads.
Modelled about 5.5 studs at the hump, 10.4 long with the horn, 3.2 wide; the files are 1.3 times that (GROW: 7.2, 13.6, 4.2).
Bones: the shared four-legged set, Jaw, and FlankL / FlankR (the ribs, which swell with each breath).

Clips (24 fps): Idle 72, Walk 28 (head low, heavy nod), Run 15 (bouncy trot, diagonal pairs), Graze 96 (wide lips
cropping), Startle 34 (snort, stiff-legged hop, head tossed up), Flee 12 (charging gallop, horn first), Struggle 28
(dug in, hooking the horn up to each side, small bucks), Exhausted 72 (head hanging, flanks heaving), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, main, mix, noise3, pulse, rgb, rot_x,  # noqa: E402
	rot_z, sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from grown import Grown  # noqa: E402
from zone9_common import Zone9Animal  # noqa: E402

# Legs, side view (y, z). The front one bends at the wrist (forward), the back one at the hock (backward).
FRONT = dict(x=0.84, top=(1.25, 3.1), joint=(1.5, 1.52), foot=(1.3, 0.5), ground=1.36)
BACK = dict(x=0.84, top=(-2.3, 3.2), joint=(-2.96, 1.7), foot=(-2.62, 0.5), ground=-2.56)

# The head is built along its own axis: a = forward from the poll, b = up, tilted nose-down.
POLL, TILT = np.array([0.0, 2.5, 3.78]), math.radians(42)
FWD = np.array([0.0, math.cos(TILT), -math.sin(TILT)])
UP = np.array([0.0, math.sin(TILT), math.cos(TILT)])
HEAD_ROT = rot_x(-math.degrees(TILT))
# Points along each horn (a, b) and its radius there: a slim foot in the fleshy boss, then a long even taper, swept back.
HORN1 = [(3.02, 0.1, 0.34), (3.08, 0.42, 0.3), (3.13, 0.85, 0.235), (3.1, 1.3, 0.17), (2.98, 1.75, 0.1), (2.8, 2.15, 0.02)]
HORN2 = [(2.2, 0.12, 0.27), (2.23, 0.38, 0.225), (2.24, 0.65, 0.15), (2.2, 0.95, 0.018)]
TAIL = [(-3.8, 4.2), (-4.08, 3.9), (-4.2, 3.35), (-4.23, 2.8), (-4.26, 2.2)]

# Skin folds, side view (y, z): the line, its depth, its width and which side bulges over it (1: ahead of a line that runs down).
FOLDS = [
	([(2.3, 5.0), (1.98, 4.3), (1.74, 3.5), (1.72, 2.7), (1.95, 2.1)], 0.1, 0.1, -1),  # neck, in front of the shoulder
	([(2.62, 4.5), (2.34, 3.95), (2.16, 3.3), (2.25, 2.6)], 0.06, 0.08, -1),  # neck, behind the jaw
	([(0.3, 4.6), (0.08, 4.15), (-0.02, 3.6), (0.08, 2.9), (0.4, 2.3)], 0.12, 0.11, 1),  # behind the shoulder
	([(-1.8, 4.5), (-1.52, 4.15), (-1.34, 3.6), (-1.32, 2.9), (-1.7, 2.2)], 0.12, 0.11, -1),  # in front of the haunch
	([(2.2, 2.62), (1.6, 2.3), (1.05, 2.28), (0.55, 2.5)], 0.09, 0.08, -1),  # elbow
	([(2.2, 1.86), (1.6, 1.74), (0.85, 1.88)], 0.06, 0.06, -1),  # wrist
	([(2.2, 1.3), (1.5, 1.2), (0.85, 1.32)], 0.05, 0.06, -1),
	([(-1.7, 2.66), (-2.3, 2.36), (-2.9, 2.36), (-3.55, 2.68)], 0.09, 0.08, 1),  # knee
	([(-2.2, 1.98), (-2.8, 1.92), (-3.5, 2.1)], 0.05, 0.06, 1),  # hock
	([(-2.1, 1.3), (-2.7, 1.2), (-3.4, 1.3)], 0.05, 0.06, 1),
]


def hp(x, a, b):
	"""A point in head coordinates."""
	return np.array([x, 0, 0]) + POLL + a * FWD + b * UP


def head_ab(P):
	q = P - POLL
	return q @ FWD, q @ UP


def lip_line(a, x=0.0):
	"""Height of the closed mouth: straight, turned down a little at the corner."""
	return -0.5 - 0.14 * smoothstep(3.0, 2.4, a) + 0.03 * np.cos(np.asarray(x) * 5)


MOUTH = 0.03  # half the width of the dark gap between the lips


def cut_lips(V, F):
	"""Cuts the triangles along both edges of the closed mouth, so that it opens as a clean slit."""
	V = np.array(V, float)
	for level in (MOUTH, -MOUTH):
		a, b = head_ab(V)
		g = b - lip_line(a, V[:, 0]) - level
		front = a > 2.3
		snap = front & (np.abs(g) < 0.022)
		V[snap] -= g[snap, None] * UP
		g[snap] = 0
		new, extra, out = {}, [], []

		def cut(i, j):
			if g[i] * g[j] >= 0 or not (front[i] and front[j]):
				return None
			key = (min(i, j), max(i, j))
			if key not in new:
				p = V[i] + (V[j] - V[i]) * g[i] / (g[i] - g[j])
				pa, pb = head_ab(p[None])
				new[key] = len(V) + len(extra)
				extra.append(p - (pb - lip_line(pa, p[:1]) - level)[0] * UP)
			return new[key]
		for f in F:
			loop, cuts = [], []
			for k in range(len(f)):
				loop.append(f[k])
				c = cut(f[k], f[(k + 1) % len(f)])
				if c is not None:
					cuts.append(len(loop))
					loop.append(c)
			if not cuts:
				out.append(tuple(f))
				continue
			at = cuts[0]  # fan from one cut: its first diagonal is the lip line itself
			loop = loop[at:] + loop[:at]
			if len(cuts) == 2:
				k = cuts[1] - cuts[0]
				for part in (loop[:k + 1], loop[k:] + loop[:1]):
					out += [(part[0], part[i], part[i + 1]) for i in range(1, len(part) - 1)]
			else:
				out += [(loop[0], loop[i], loop[i + 1]) for i in range(1, len(loop) - 1)]
		if extra:
			V = np.concatenate([V, extra])
		F = out
	return [tuple(float(x) for x in v) for v in V], F


# -- ears --
def ear_axes(sx):
	"""Root, tip and the axes (across, open side, along) of an ear."""
	a, b = hp(sx * 0.42, 0.02, 0.4), hp(sx * 0.74, -0.42, 1.22)
	d = unit(b - a)
	n = np.array([sx * 0.55, 0.85, 0.0])
	n = unit(n - (n @ d) * d)
	return a, b, np.stack([np.cross(d, n), n, d], 1)


def ear_cup(P, sx, grow=0.0):
	"""The hollow of the trumpet."""
	a, b, R = ear_axes(sx)
	return sd_ellipsoid(P, a + 0.64 * (b - a) + 0.13 * R[:, 1], (0.155 + grow, 0.15 + grow, 0.34 + grow), R)


# The nostril, side view of the head (a, b, half width): a round front end and a tail that curls up and back.
NOSTRIL = [(3.36, -0.12, 0.078), (3.3, -0.05, 0.07), (3.2, -0.005, 0.05), (3.1, -0.02, 0.03), (3.03, -0.08, 0.01)]


def nostril(P):
	"""Distance to the comma on the sides of the muzzle (negative inside)."""
	a, b = head_ab(P)
	fine = np.array([[spline(v, [(i, p[k]) for i, p in enumerate(NOSTRIL)]) for k in range(3)] for v in np.linspace(0, 4, 25)])
	d = np.min([np.hypot(a - u, b - v) - r for u, v, r in fine], 0)
	return np.where(np.abs(P[:, 0]) > 0.25, d, 9.0)


def fold_field(P):
	"""(groove, bulge) of the skin folds, in studs; they fade out at their ends."""
	groove, bulge = np.zeros(len(P)), np.zeros(len(P))
	q = P[:, 1:]
	ahead = (P - POLL) @ FWD
	for pts, depth, width, side in FOLDS:
		pts = np.array(pts)
		m = np.nonzero(np.all((q > pts.min(0) - 0.45) & (q < pts.max(0) + 0.45), 1) & (np.abs(P[:, 0]) > 0.1))[0]
		if not len(m):
			continue
		n = 10
		C = np.array([[spline(v, [(i, p[k]) for i, p in enumerate(pts)]) for k in (0, 1)] for v in np.linspace(0, len(pts) - 1, n + 1)])
		best, sign, along = np.full(len(m), 9.0), np.ones(len(m)), np.zeros(len(m))
		for j in range(n):
			ba, pa = C[j + 1] - C[j], q[m] - C[j]
			t = seg_t(q[m], C[j], C[j + 1])
			d = _len(pa - t[:, None] * ba)
			w = d < best
			best[w], along[w] = d[w], (j + t[w]) / n
			sign[w] = np.sign(ba[1] * pa[w, 0] - ba[0] * pa[w, 1])
		fade = np.sin(np.pi * np.clip(along, 0, 1)) ** 0.9 * smoothstep(0.1, 0.55, np.abs(P[m, 0]))
		fade = fade * smoothstep(0.35, 0.1, ahead[m]) * depth
		groove[m] = np.maximum(groove[m], fade * np.exp(-(best / width) ** 2))
		s = best * sign * -side
		bulge[m] = np.maximum(bulge[m], fade * np.exp(-((s - 2.1 * width) / (1.5 * width)) ** 2))
	return groove, bulge


def cells(P):
	"""Distance to the nearest and second nearest of one scattered point a unit cell."""
	i = np.floor(P).astype(int)
	d1, d2 = np.full(len(P), 9.0), np.full(len(P), 9.0)
	for o in np.ndindex(3, 3, 3):
		c = i + np.array(o) - 1
		x, y, z = (c & 63).T
		q = c + 0.1 + 0.8 * np.stack([Z._LATTICE[x, y, z], Z._LATTICE[y, z, x], Z._LATTICE[z, x, y]], 1)
		d = _len(P - q)
		d1, d2 = np.minimum(d1, d), np.minimum(d2, np.maximum(d1, d))
	return d1, d2


def fbm(P, n=3):
	return sum(noise3(P * 2.0 ** k + 7.3 * k) * 0.5 ** k for k in range(n)) / sum(0.5 ** k for k in range(n))


NECK_A, NECK_B = (0, 1.3, 3.75), (0, 2.75, 3.55)


def torso_w(P):
	"""Weights of the whole trunk, neck included, by position alone, so nothing tears where its parts meet."""
	x, y, z = P.T
	wh = smoothstep(-0.6, -2.0, y)
	wc = smoothstep(-0.3, 1.0, y)
	mid = 1 - wh - wc
	rib = 0.75 * smoothstep(0.5, 1.2, np.abs(x)) * smoothstep(1.5, 0.3, np.abs(y + 0.8)) * smoothstep(4.7, 3.7, z)
	t = seg_t(P, (0, 0.95, 3.85), (0, 2.95, 3.4))
	nk, hd = smoothstep(0.05, 0.6, t), 0.85 * smoothstep(0.5, 1.0, t)
	wc = wc * (1 - rib)
	return {"Hips": wh * (1 - rib), "Spine": mid * (1 - rib), "Chest": wc * (1 - nk) * (1 - hd), "Neck": wc * nk * (1 - hd), "Head": wc * hd,
		"FlankL": rib * (x < 0), "FlankR": rib * (x > 0)}


def plate_w(leg):
	"""A shoulder or haunch plate: the trunk's weights, going over to the leg further down."""
	def f(P):
		w = 0.1 + 0.5 * smoothstep(3.5, 2.1, P[:, 2])
		return {**{b: v * (1 - w) for b, v in torso_w(P).items()}, leg: w}
	return f


class Rhino(Grown, Zone9Animal):
	GROW = 1.3
	SPECIES = "Rhino"
	VARIANTS = ["Grey", "White", "Black", "Red"]
	SIZE = ((2.9, 3.4), (9.8, 10.8), (5.35, 5.75))
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 15, "Graze": 96, "Startle": 34, "Flee": 12, "Struggle": 28, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.66, exc=1.75, lift=0.32, flex=30, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.4, exc=2.1, lift=0.55, flex=60, phase={"BL": 0.0, "FR": 0.03, "BR": 0.5, "FL": 0.53}),
		"Flee": dict(duty=0.32, exc=2.6, lift=0.7, flex=75, phase={"BL": 0.0, "BR": 0.11, "FL": 0.45, "FR": 0.57}),
	}
	VOXEL = 0.042
	TRIS, MAX_TRIS = 4850, 6500
	TEX_RES = 800
	LO, HI = (-1.9, -4.8, -0.1), (1.9, 6.7, 5.9)
	TOE, HEEL, SHIFT_MAX, SOLE = 0.5, -0.42, 0.3, 0.68
	SNOUT_Y, SNOUT_MAX = 4.7, 0.4
	EYE = dict(r=0.18, sink=0.4, origin=tuple(hp(0.05, 1.72, -0.1)), aim=(1, 0.05, 0.1), gaze=(0.86, 0.5, 0.02))
	WIDE = 0.3
	LID = dict(Zone9Animal.LID, open=42, low=-46, close=46, low_close=16, angry=24)
	NECK = dict(at=(0, 2.38, 3.36), axis=(0, 1, -0.12), reach=1.9)
	HEAD_LOOK = (0, 0.25, -0.15, 3.4)

	# -- anatomy --
	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.2)[0]
		if not len(m):
			return d
		Q, v = P[m], d[m]
		groove, bulge = fold_field(Q)
		v = v + groove - 0.5 * bulge
		a, b = head_ab(Q)
		h = (a > 2.2) & (b < 0.3)
		if h.any():
			n = nostril(Q[h])
			v[h] += 0.07 * smoothstep(0.03, -0.07, n) - 0.035 * np.exp(-((n - 0.09) / 0.05) ** 2)  # a dent with a raised rim
			v[h] += 0.055 * np.exp(-((b[h] - lip_line(a[h], Q[h, 0])) / 0.05) ** 2) * smoothstep(2.4, 2.65, a[h])
		d[m] = v
		return np.maximum(d, -P[:, 2])

	def build_mesh(self):
		"""The horns are turned as clean rings of their own: they stand in the skin like real ones, with fine tips."""
		every, self.PARTS = self.PARTS, [p for p in self.PARTS if p.region != "horn"]
		ob = super().build_mesh()
		self.PARTS = every
		old = len(ob.data.vertices)
		F = [tuple(p.vertices) for p in ob.data.polygons]
		skin = [f for f in F if self.kind[f[0]] == Z.BODY]
		V, skin = cut_lips([tuple(v.co) for v in ob.data.vertices], skin)
		F = skin + [f for f in F if self.kind[f[0]] != Z.BODY]
		for pts, rings, n in ((HORN1, 9, 14), (HORN2, 5, 12)):
			C = np.array([[spline(v, [(i, p[k]) for i, p in enumerate(pts)]) for k in range(3)] for v in np.linspace(0, len(pts) - 1, rings + 1)])
			base = len(V)
			for i, (a, b, r) in enumerate(C[:-1]):
				da, db = unit(C[i + 1, :2] - C[max(i - 1, 0), :2])
				for j in range(n):
					q = TAU * j / n
					u = r * math.cos(q) * (1.12 if i < 3 else 1.0)  # a little longer than wide at the foot
					V.append(tuple(float(x) for x in hp(r * math.sin(q), a + u * db, b - u * da)))
			V.append(tuple(float(x) for x in hp(0, C[-1, 0], C[-1, 1])))
			for i in range(rings):
				for j in range(n):
					k, at = (j + 1) % n, base + i * n
					F.append((at + k, at + j, len(V) - 1) if i == rings - 1 else (at + k, at + j, at + n + j, at + n + k))
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.shade_smooth()
		ob.data = me
		self.kind = np.concatenate([self.kind, np.full(len(V) - old, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(len(V) - old, "")])
		return ob

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.6, 0), None),
			"Hips": ((0, -2.3, 3.6), (0, -1.0, 3.65), "Root"),
			"Spine": ((0, -1.0, 3.65), (0, 0.5, 3.7), "Hips"),
			"Chest": ((0, 0.5, 3.7), (0, 1.6, 3.75), "Spine"),
			"Neck": ((0, 1.6, 3.75), (0, 2.5, 3.8), "Chest"),
			"Head": ((0, 2.5, 3.8), tuple(hp(0, 3.2, 0)), "Neck"),
			"Jaw": (tuple(hp(0, 0.8, -0.45)), tuple(hp(0, 3.2, -0.7)), "Head"),
		}
		for s, sx in SIDES.items():
			a, b, _ = ear_axes(sx)
			B["Ear" + s] = (tuple(a), tuple(b), "Head")
			B["Flank" + s] = ((sx * 0.7, -0.8, 3.2), (sx * 1.3, -0.8, 3.2), "Spine")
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

		def add(name, sdf, k, bones, region, tau=0.05):
			out.append(Part(name, sdf, k, bones, region, tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def box(c, half, rad, rot=None):  # rounded box in head axes
			R = HEAD_ROT if rot is None else rot
			return lambda P: sd_roundbox((P - c) @ R, (0, 0, 0), half, rad)
		add("barrel", ell((0, -0.85, 3.2), (1.6, 2.9, 1.5)), 0, torso_w, "torso")
		add("belly", ell((0, -0.95, 2.75), (1.32, 1.9, 1.12)), 0.5, torso_w, "torso")
		add("back", cone((0, -2.6, 4.1), (0, 0.9, 4.0), 0.85, 0.85), 0.8, torso_w, "torso")
		add("hump", ell((0, 1.2, 4.3), (0.82, 1.15, 1.2), rot_x(-12)), 0.7, torso_w, "torso")
		add("rump", ell((0, -2.7, 3.75), (1.22, 1.12, 1.32)), 0.6, torso_w, "torso")
		add("brisket", ell((0, 1.25, 2.8), (1.05, 0.95, 0.9)), 0.6, torso_w, "torso")
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.86, 1.02, 3.35), (0.6, 0.86, 1.4), rot_x(12)), 0.3, plate_w(f"LegF{s}_Upper"), "torso", 0.12)
			add("haunch" + s, ell((sx * 0.82, -2.5, 3.2), (0.68, 1.08, 1.4), rot_x(-10)), 0.3, plate_w(f"LegB{s}_Upper"), "torso", 0.12)
			add("hip" + s, ell((sx * 0.6, -2.35, 4.6), (0.4, 0.6, 0.4)), 0.4, torso_w, "torso")
		add("neck", cone(NECK_A, NECK_B, 1.2, 0.84), 0.45, torso_w, "torso")
		for s, sx in SIDES.items():
			add("nape" + s, ell((sx * 0.42, 2.0, 3.45), (0.62, 0.95, 0.85), rot_x(-25)), 0.4, torso_w, "torso")
		add("throat", ell((0, 2.05, 2.95), (0.62, 0.8, 0.6), rot_x(-30)), 0.5, torso_w, "torso")

		def head_w(P):
			a, b = head_ab(P)
			g = b - lip_line(a, P[:, 0])
			j = smoothstep(MOUTH, -MOUTH, g) * smoothstep(2.25, 2.7, a) + smoothstep(-0.05, -0.35, g) * smoothstep(1.3, 2.2, a) * (1 - smoothstep(2.25, 2.7, a))
			return {"Head": 1 - j, "Jaw": j}
		H = HEAD_ROT
		add("skull", ell(hp(0, 0.4, 0.0), (0.68, 1.05, 0.6), H), 0.3, head_w, "head")
		add("crown", ell(hp(0, 0.12, 0.38), (0.55, 0.45, 0.28), H), 0.25, head_w, "head")
		add("bridge", cone(hp(0, 0.7, -0.1), hp(0, 3.0, -0.12), 0.56, 0.44), 0.3, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell(hp(sx * 0.34, 0.95, -0.52), (0.37, 0.9, 0.58), H), 0.25, head_w, "head")
			add("jowl" + s, ell(hp(sx * 0.33, 0.85, -0.88), (0.35, 0.52, 0.46), H), 0.2, head_w, "head")
			add("brow" + s, ell(hp(sx * 0.41, 1.62, 0.07), (0.21, 0.36, 0.14), H), 0.15, head_w, "head")
			add("lid" + s, ell(hp(sx * 0.45, 1.7, -0.18), (0.17, 0.28, 0.17), H), 0.12, head_w, "head")
		add("jaw", box(hp(0, 2.0, -0.68), (0.42, 1.25, 0.3), 0.24), 0.25, head_w, "jaw")
		add("chin", box(hp(0, 3.15, -0.74), (0.52, 0.42, 0.2), 0.17), 0.15, head_w, "jaw")
		# The square muzzle: a broad flat front, a little wider than the nose behind it.
		add("muzzle", box(hp(0, 3.12, -0.22), (0.6, 0.56, 0.42), 0.26), 0.3, head_w, "lips")
		add("lip", box(hp(0, 3.42, -0.38), (0.68, 0.3, 0.2), 0.17), 0.15, head_w, "lips")
		# The fleshy pads the horns grow from.
		add("boss", ell(hp(0, 3.0, 0.16), (0.42, 0.48, 0.24), H), 0.2, head_w, "head")
		add("boss2", ell(hp(0, 2.18, 0.3), (0.34, 0.36, 0.17), H), 0.2, head_w, "head")
		for name, pts in (("horn", HORN1), ("horn2", HORN2)):
			line, rad = np.array([hp(0, a, b) for a, b, _ in pts]), np.array([p[2] for p in pts])
			add(name, (lambda l, r: lambda P: sd_polyline(P, l, r)[0])(line, rad), 0.05, const_w(Head=1), "horn", 0.02)
		for s, sx in SIDES.items():
			a, b, R = ear_axes(sx)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(-0.05, 0.5, seg_t(P, a, b))))(a, b, "Ear" + s)
			add("stalk" + s, cone(a, a + 0.45 * (b - a), 0.17, 0.17), 0.1, w, "ear", 0.02)

			def trumpet(P, a=a, b=b, R=R, sx=sx):
				d = smin(sd_ellipsoid(P, a + 0.58 * (b - a), (0.25, 0.18, 0.42), R), sd_roundcone(P, a + 0.6 * (b - a), b, 0.15, 0.05), 0.1)
				return np.maximum(d, -ear_cup(P, sx))
			add("ear" + s, trumpet, 0.06, w, "ear", 0.02)
		pts, rad = np.array([(0, *p) for p in TAIL]), np.array([0.19, 0.12, 0.09, 0.08, 0.08])

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = seg + t
			wh, c1, c2 = 0.6 * smoothstep(0.5, 0, s), smoothstep(0.7, 1.3, s), smoothstep(1.7, 2.3, s)
			return {"Hips": wh, "Tail1": (1 - c1) * (1 - wh), "Tail2": c1 - c2, "Tail3": c2}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		add("tuft", ell((0, -4.27, 2.1), (0.1, 0.17, 0.42)), 0.06, const_w(Tail3=1), "tuft")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.6, 0.42, 0.35)), ("B", BACK, "Hips", (0.7, 0.38, 0.34))):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, par=par, n=n, zj=L["joint"][1]):
					z = P[:, 2]
					wp = 0.75 * smoothstep(2.2, 3.4, z)
					wl = 0.5 * smoothstep(zj + 0.35, zj, z)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.25, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.08, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				# The point of the elbow behind the forearm, and of the hock behind the shank.
				if fb == "F":
					add("elbow" + s, ell((x * 1.04, 0.86, 2.3), (0.3, 0.32, 0.42), rot_x(20)), 0.25, upper_w, "leg")
				else:
					add("hock" + s, ell((x, -3.22, 1.78), (0.2, 0.2, 0.34), rot_x(15)), 0.25, chain_w(b, c, n + "Lower", parent=n + "Upper", top=0.4), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.62, 0.36, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, ell((x, g - 0.02, 0.2), (0.5, 0.5, 0.36)), 0.12, w, "leg")
				for i in (-1, 0, 1):  # three broad toes, each with a nail; the middle one is the widest
					R = rot_z(-50 * i)
					at = lambda q, z: np.array([x, g - 0.02, z]) + R @ np.array([0, q, 0])
					wide = 0.2 if i == 0 else 0.15
					add(f"toe{fb}{s}{i}", ell(at(0.36, 0.2), (wide + 0.03, 0.2, 0.25), R), 0.06, w, "leg", 0.02)
					add(f"nail{fb}{s}{i}", box(at(0.47, 0.13), (wide, 0.1, 0.15), 0.09, R), 0.02, w, "toe", 0.02)
		return out

	def uv_scale(self, c):
		a, b = head_ab(np.array([c]))
		return 2.0 if a[0] > 2.5 else 1.6 if c[1] > 2.6 else 1.0

	# -- hide --
	HORN = dict(horn=rgb(84, 75, 66), horn_dark=rgb(52, 46, 42), horn_tip=rgb(158, 143, 122))
	COATS = {
		"Grey": dict(HORN, lid=rgb(172, 144, 125), hide=rgb(138, 126, 115), back=rgb(122, 112, 103), pale=rgb(156, 142, 128), fold=rgb(62, 55, 52), pink=rgb(156, 134, 124),
			nail=rgb(174, 160, 138), inner=rgb(132, 106, 96), tuft=rgb(44, 39, 37), iris=rgb(128, 74, 36)),
		"White": dict(HORN, lid=rgb(150, 116, 98), hide=rgb(188, 178, 160), back=rgb(176, 165, 147), pale=rgb(204, 193, 175), fold=rgb(112, 98, 84), pink=rgb(202, 176, 160),
			nail=rgb(158, 142, 120), inner=rgb(194, 156, 142), tuft=rgb(96, 84, 72), iris=rgb(128, 74, 36), horn=rgb(112, 100, 86), horn_dark=rgb(74, 65, 57)),
		"Black": dict(HORN, lid=rgb(134, 113, 101), hide=rgb(70, 64, 60), back=rgb(60, 56, 54), pale=rgb(84, 76, 70), fold=rgb(30, 26, 25), pink=rgb(88, 76, 71),
			nail=rgb(106, 97, 86), inner=rgb(92, 72, 66), tuft=rgb(24, 21, 21), iris=rgb(140, 82, 38), horn=rgb(66, 59, 53), horn_dark=rgb(38, 34, 32)),
		"Red": dict(HORN, lid=rgb(188, 150, 122), hide=rgb(136, 121, 108), back=rgb(122, 108, 97), pale=rgb(146, 130, 118), fold=rgb(62, 50, 45), pink=rgb(154, 128, 114),
			nail=rgb(150, 116, 92), inner=rgb(136, 104, 92), tuft=rgb(70, 40, 30), iris=rgb(128, 74, 36), mud=rgb(158, 82, 50), mud_dry=rgb(184, 114, 78), mud_dark=rgb(102, 50, 32)),
	}

	def relief(self, P, region):
		"""Height of the hide (0 = open skin, lower = deeper), from a fine cracked net and longer wrinkles."""
		x, y, z = P.T
		a, b = head_ab(P)
		on_head = smoothstep(0.1, 0.5, a) * (y > 2.0)
		is_leg = np.isin(region, ["leg", "toe"]) * 1.0
		W = P + 0.12 * np.stack([noise3(P * 2.6 + 3), noise3(P * 2.6 + 17), noise3(P * 2.6 + 31)], 1)  # bends every line
		net = 0
		for size, k in ((0.2, 0.55), (0.115, 0.5)):
			d1, d2 = cells(W / (size * (1 - 0.3 * on_head))[:, None])
			net = net + k * smoothstep(0.17, 0.0, d2 - d1) * (0.35 + 0.9 * noise3(P * 3.3 + 11 * k))
		# Wrinkles are the level lines of a stretched noise: down the neck and flanks, round the legs, across the nose.
		line = lambda Q, w: smoothstep(w, 0.0, np.abs(noise3(Q) - 0.5))
		body = line(np.stack([x * 0.8, W[:, 1] * 3.2, W[:, 2] * 0.75], 1) + 5, 0.07)
		neck = smoothstep(0.7, 1.7, y) * (1 - on_head)
		flank = np.exp(-((y - 0.2) / 0.6) ** 2) + np.exp(-((y + 1.3) / 0.6) ** 2)
		legs = line(np.stack([x * 1.1, y * 1.1, W[:, 2] * 5.0], 1) + 9, 0.09)
		snout = line(np.stack([x * 1.2, a * 5.0, b * 1.4], 1) + 13, 0.09)
		wr = body * smoothstep(0.35, 0.6, noise3(P * 1.7 + 90)) * np.clip(0.25 + 0.6 * neck + 0.5 * flank, 0, 1) * (1 - is_leg) * (1 - on_head)
		wr = wr + legs * is_leg * 0.8 + snout * on_head * (0.35 + 0.4 * smoothstep(1.2, 0.7, np.abs(a - 2.4)))
		eye = 0
		for e in self.eyes.values():  # rings of loose skin round the eye
			q = P - e["c"]
			d = _len(q * np.array([1, 0.85, 1.15])) + 0.025 * noise3(P * 7)
			for r, k in ((0.25, 0.9), (0.32, 0.8), (0.4, 0.6), (0.49, 0.35)):
				eye = np.maximum(eye, k * smoothstep(0.03, 0.0, np.abs(d - r)) * smoothstep(0.75, 0.25, noise3(P * 5 + r * 40)))
		return net, np.maximum(wr, eye)

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.on_lid = K[K != Z.EYE] != Z.BODY  # paint() gives the lids a colour of their own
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

	def lid_paint(self, P, C):
		"""Plain skin that stands out from the hide and the eye, with a dark lash edge."""
		col = np.tile(C["lid"], (len(P), 1))
		for e in self.eyes.values():
			q = P - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			edge = np.where(lon > 0, lon - self.LID["open"], self.LID["low"] - lon)
			near = np.sign(P[:, 0]) == e["sx"]
			col = mix(col, C["fold"] * 0.5, smoothstep(12, 8, edge) * near)
		return col

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		a, b = head_ab(P)
		is_leg = np.isin(region, ["leg", "toe"])
		head = np.isin(region, ["head", "lips", "jaw"])
		ear, horn = region == "ear", region == "horn"
		hide = ~(horn | (region == "toe") | (region == "tuft"))
		n = len(P)
		col = np.tile(C["hide"], (n, 1))
		col = mix(col, C["back"], 0.8 * smoothstep(3.4, 5.0, z) * smoothstep(0.0, 0.8, nz))
		col = mix(col, C["pale"], 0.8 * smoothstep(2.7, 1.9, z) * smoothstep(0.2, -0.6, nz) * ~is_leg)
		col = mix(col, C["pink"], 0.6 * (head & (a > 2.2)) * np.maximum(smoothstep(3.0, 3.55, a), smoothstep(0.14, 0.0, np.abs(b - lip_line(a, x)))))
		tone = fbm(P * 1.1, 4) - 0.5  # weathering: warm and cool patches
		col = col * (1 + 0.34 * tone)[:, None]
		col = mix(col, col * np.array([1.05, 0.99, 0.93]), smoothstep(-0.1, 0.12, fbm(P * 0.8 + 21) - 0.5))

		net, wr = self.relief(P, region)
		fresh = 1.0
		if "mud" in C:
			# Dried red earth: a coat up the legs that breaks into patches on belly and flanks, then splashes.
			blob, fine = fbm(P * np.array([0.85, 0.85, 1.0]) + 40, 2), fbm(P * 4.0 + 50, 3)
			reach = 2.4 + 3.2 * (blob - 0.5) + 1.5 * (fine - 0.5) + 0.35 * np.exp(-((y - 1.0) / 0.8) ** 2)
			m = smoothstep(-0.16, 0.16, reach - z) * (1 - 0.65 * smoothstep(2.1, 2.9, a) * head)
			spots = smoothstep(0.62, 0.7, fbm(P * 3.1 + 60, 2)) * smoothstep(4.4, 2.6, z)
			m = np.maximum(m, 0.85 * spots)
			m = np.maximum(m, 0.8 * head * smoothstep(0.5, 0.62, fbm(P * 2.2 + 80, 3) + 0.25 * smoothstep(-0.3, -0.7, b)))
			m = m * (hide | is_leg | (region == "tuft"))
			d1, d2 = cells((P + 0.06 * noise3(P * 5)[:, None]) / 0.16)  # plates of dried mud, some fallen off
			crack = smoothstep(0.1, 0.02, d2 - d1)
			mud = mix(np.tile(C["mud"], (n, 1)), C["mud_dry"], smoothstep(0.35, 0.65, fbm(P * 1.7 + 70)) * smoothstep(0.4, 1.4, z))
			mud = mix(mud, C["mud_dark"], 0.45 * smoothstep(1.0, 0.2, z))
			mud = mix(mud, C["mud_dark"], 0.42 * crack * (0.3 + noise3(P * 2.7 + 5)))
			col = mix(col, mud, 0.93 * m)
			fresh = 1 - 0.5 * m
		# The relief: dark in the cracks, a touch of light on the skin between them.
		smooth = np.where(ear, 0.4, 1.0) * hide * fresh
		col = mix(col, C["fold"], 0.27 * net * smooth)
		col = mix(col, C["fold"], 0.36 * wr * np.where(ear, 0.2, 1.0) * hide)
		col = col * (1 + 0.05 * (1 - net) * smooth * smoothstep(0.35, 0.7, noise3(P * 9)))[:, None]
		groove, bulge = fold_field(P)
		fold_col = C["fold"] if "mud" not in C else mix(np.tile(C["fold"], (n, 1)), C["mud_dark"], 0.7 * m)
		col = mix(col, fold_col, 0.75 * np.clip(groove / 0.1, 0, 1) ** 1.5 * hide)
		col = col * (1 + 0.13 * np.clip(bulge / 0.1, 0, 1) * hide)[:, None]

		# Toenails: horn-grey, ridged, darker at the quick.
		nail = C["nail"] * (0.96 + 0.12 * noise3(P * np.array([14, 14, 2.5])))[:, None]
		nail = mix(nail, C["fold"], 0.5 * smoothstep(0.23, 0.29, z))
		if "mud" in C:
			nail = mix(nail, C["mud"], 0.45)
		col = mix(col, nail, (region == "toe") * 1.0)
		# Horns: fibres that run up them, dark and rough at the foot, worn lighter at the tip.
		rest = np.min([p.sdf(P) for p in self.PARTS if p.name in ("skull", "bridge", "muzzle", "boss", "boss2")], 0)
		for name, pts in (("horn", HORN1), ("horn2", HORN2)):
			l = np.array([hp(0, p[0], p[1]) for p in pts])
			u = np.clip(np.interp((P - l[0]) @ UP, (l - l[0]) @ UP, np.linspace(0, 1, len(l))), 0, 1)  # share of the way up
			d = next(p for p in self.PARTS if p.name == name).sdf(P)
			mine = smoothstep(0.02, -0.04, d - rest - 0.05 * (noise3(P * 9) - 0.5)) * (d < 0.3)
			mid = np.stack([np.interp(u * (len(l) - 1), np.arange(len(l)), l[:, k]) for k in range(3)], 1)
			q = P - mid
			ang = np.arctan2(q[:, 0], q @ FWD)
			fib = noise3(np.stack([np.cos(ang) * 6 + 30, np.sin(ang) * 6 + 30, u * 5], 1)) - 0.5
			fib = (1 - 0.6 * u) * fib + 0.7 * (1 - u) * (noise3(np.stack([np.cos(ang) * 13 + 30, np.sin(ang) * 13 + 30, u * 9], 1)) - 0.5)
			h = mix(np.tile(C["horn_dark"], (n, 1)), C["horn"], smoothstep(0.0, 0.4, u))
			h = mix(h, C["horn_tip"], 0.9 * smoothstep(0.5, 1.0, u + 0.12 * fib))
			h = h * (1 + 0.75 * fib * (1 - 0.5 * u))[:, None]
			h = h * (1 - 0.18 * smoothstep(0.5, 0.95, np.sin(u * 34 + 3 * noise3(P * 3))) * smoothstep(0.55, 0.1, u))[:, None]
			col = mix(col, h, mine)
		# Ears: bare inside, a dark hairy fringe round the tip.
		for sx in (-1, 1):
			ea, eb, R = ear_axes(sx)
			t = seg_t(P, ea, eb)
			on = ear * (np.sign(x) == sx)
			cup = smoothstep(0.05, -0.01, ear_cup(P, sx))
			col = mix(col, C["inner"] * (0.75 + 0.35 * smoothstep(0.2, 0.9, t))[:, None], 0.9 * cup * on)
			fringe = smoothstep(0.72, 0.9, t + 0.12 * (noise3(P * 16) - 0.5)) * (1 - 0.6 * cup)
			col = mix(col, C["tuft"], 0.85 * fringe * on)
		col = mix(col, C["tuft"] * (0.8 + 0.5 * noise3(P * np.array([16, 16, 2])))[:, None], (region == "tuft") * (0.95 if "mud" not in C else 0.6))
		# Nostrils and the closed lips.
		d = nostril(P)
		col = mix(col, C["fold"] * 0.35, 0.96 * smoothstep(0.022, -0.012, d) * head)
		col = col * (1 + 0.12 * np.exp(-((d - 0.09) / 0.045) ** 2) * head)[:, None]
		gap = np.abs(b - lip_line(a, x))
		mouth = smoothstep(MOUTH + 0.016, MOUTH + 0.004, gap) * smoothstep(2.42, 2.56, a)
		col = mix(col, C["fold"] * 0.5, 0.95 * mouth * head)
		for e in self.eyes.values():
			col = mix(col, C["fold"] * 0.8, 0.55 * smoothstep(0.25, 0.18, _len(P - e["c"])) * head)
		# Light from above and shadow in every crease.
		shade = 0.93 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * (shade * (1 - 0.42 * smoothstep(0.1, 0.85, self.creases(P, N))))[:, None]
		if self.on_lid.any():
			col[self.on_lid] = self.lid_paint(P[self.on_lid], C)
		return col

	def creases(self, P, N):
		"""occlusion(), worked out once: every variant paints the same texels."""
		if getattr(self, "occ", None) is None or len(self.occ) != len(P):
			self.occ = self.occlusion(P, N)
		return self.occ

	def build(self, *a, **k):
		super().build(*a, **k)
		print("size", [round(v, 2) for v in self.ob.dimensions], "triangles", len(self.ob.data.loop_triangles))

	def load(self, path, loc, yaw):
		return super().load(path, (loc[0] - (1.3 if yaw < -90 else 0), *loc[1:]), yaw)  # the long nose stays inside the lineup

	def eye_look(self, variant):
		iris = self.COATS[variant]["iris"]
		return dict(iris=iris, pupil=19, ring=self.SCLERA["ring"], ball=rgb(*self.SCLERA["rgb"]), lid=1.0)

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
			br = s(2)
			lag = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # trails, but starts the loop at rest (Startle starts there too)
			env = 0.5 - 0.5 * math.cos(TAU * t)
			flick = lambda at: pulse(t, at, 0.035) + pulse(t, at + 0.075, 0.035)
			b["Hips"] = (Ry(0.5 * s(1)), v(0.04 * s(1), 0, 0.01 * (c(0, 2) - 1)))
			b["Chest"] = (Rx(0.4 * (c(0, 2) - 1)), v(0, 0, 0.012 * (c(0, 2) - 1)))  # breathes downwards: the front legs are at full reach
			b["Neck"] = (Rz(3.5 * s(1)) @ Rx(1.2 * lag(2, -0.08)), None)
			b["Head"] = (Rz(3.5 * lag(1, -0.05)) @ Ry(2 * s(1)) @ Rx(1.5 * lag(2, -0.12)), None)
			b["Jaw"] = (Rx(-1.2 * env), None)
			ears(Rz(28 * flick(0.22)) @ Rx(-6 * s(1)), Rz(-28 * flick(0.62)) @ Rx(6 * s(1)))
			ribs(0.035 * br)
			tail(Ry(10 * s(3) * env), Ry(16 * s(3, -0.1) * env), Ry(22 * s(3, -0.2) * env))
		elif clip == "Walk":
			# The head drops as each front foot takes the weight, a beat late: a heavy, slow nod.
			b["Hips"] = (Rz(2 * s(1, 0.05)) @ Ry(2.6 * s(1, 0.02)), v(0.05 * s(1), 0, -0.1 + 0.035 * s(2, 0.1)))
			b["Spine"] = (Rz(-2 * s(1, 0.05)) @ Ry(-2 * s(1)), None)
			b["Chest"] = (Rz(-2 * s(1, 0.1)) @ Ry(-2.6 * s(1, 0.27)) @ Rx(-1), v(0, 0, 0.035 * s(2, 0.35)))
			b["Neck"] = (Rz(2.5 * s(1, 0.1)) @ Rx(-5 + 4 * s(2, 0.22)), None)
			b["Head"] = (Rz(2 * s(1, 0.05)) @ Rx(4 + 3 * s(2, 0.1)), None)
			ears(Rx(5 * s(2, 0.0)) @ Rz(6 * s(1)))
			ribs(0.02 * s(2))
			tail(Ry(8 * s(1, 0.4)), Ry(12 * s(1, 0.3)), Ry(16 * s(1, 0.18)))
		elif clip == "Run":
			# Two springy bounces a loop, one for each diagonal pair.
			up = -c(0.2, 2)
			b["Hips"] = (Ry(3 * s(1, 0.05)) @ Rx(1.5 * s(2, 0.1)), v(0, 0, -0.05 + 0.15 * up))
			b["Spine"] = (Ry(-3 * s(1, 0.05)) @ Rx(-1.5 * s(2)), None)
			b["Chest"] = (Ry(-3 * s(1, 0.05)) @ Rx(-2 * s(2, 0.05)), None)
			b["Neck"] = (Rx(-6 - 5 * c(0.3, 2)), None)
			b["Head"] = (Rz(3 * s(1)) @ Rx(5 - 5 * c(0.36, 2)), None)
			b["Jaw"] = (Rx(-1.6 + 1.1 * c(0.3, 2)), None)
			ears(Rx(6 + 10 * c(0.3, 2)))
			ribs(0.03 * c(0.25, 2))
			tail(Rx(-38 - 6 * up), Rx(-22 + 12 * c(0.35, 2)), Rx(8 + 18 * c(0.42, 2)))
		elif clip == "Flee":
			# Horn first: the back stays flat, the head low and steady while the quarters drive under.
			b["Hips"] = (Rx(6.5 * c(0.3)), v(0, 0, -0.12 + 0.2 * c(0.82)))
			b["Spine"] = (Rx(-5.5 * c(0.08)), None)
			b["Chest"] = (Rx(-5 * c(0.12)), None)
			b["Neck"] = (Rx(8.5 + 2 * c(0.62)), None)
			b["Head"] = (Rx(-2 + 3 * c(0.68)), None)
			b["Jaw"] = (Rx(-3 - 1.5 * c(0.3)), None)
			ears(Rx(15 + 5 * s(1)))
			ribs(0.03 * c(0.3))
			tail(Rx(-62 - 8 * c(0.3)), Rx(-20 - 10 * c(0.42)), Rx(4 - 16 * c(0.55)))
		elif clip == "Graze":
			chew = s(8)
			tug = pulse(t, 0.2, 0.06) + pulse(t, 0.45, 0.06) + pulse(t, 0.72, 0.06) + pulse(t, 0.95, 0.06)  # tears off a mouthful
			b["Hips"] = (Rx(-2), v(0, 0, -0.04))
			b["Spine"] = (Rx(-2), None)
			b["Chest"] = (Rx(-1.5 + 0.4 * s(2)), v(0, 0.05, -0.04))
			b["Neck"] = (Rz(5 * s(1)) @ Rx(1.8 + 0.7 * s(2) + 1 * tug), v(0, 0.12, -0.05))
			b["Head"] = (Rz(4 * s(1, -0.06)) @ Rx(-0.5 + 0.5 * chew + 1.6 * tug), None)
			b["Jaw"] = (Rx(-2.4 - 2.4 * chew), None)
			ears(Rz(24 * pulse(t, 0.33, 0.04)) @ Rx(-6), Rz(-24 * pulse(t, 0.83, 0.04)) @ Rx(-6))
			ribs(0.03 * s(2))
			sw = pulse(t, 0.3, 0.2) + pulse(t, 0.8, 0.2)
			tail(Ry(22 * s(4) * sw), Ry(26 * s(4, -0.12) * sw), Ry(30 * s(4, -0.24) * sw))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.16), (6, -0.3), (8, -0.08), (11, 0.6), (13, 0.72), (15, 0.5), (17.5, -0.05), (19.5, -0.3), (23, -0.1), (26, -0.04), (34, 0))
			b["Hips"] = (Rx(q((0, 0), (5, -2), (9, 6), (13, 3), (17, -2), (20, 3), (25, 0.5), (34, 0))), v(0, 0, rise))
			b["Spine"] = (Rx(q((0, 0), (6, 2), (12, -5), (18, 1), (24, 0), (34, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (5, -3), (12, 1), (19, -4), (25, 1), (34, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (5, -4), (11, 14), (16, 13), (20, -6), (25, 9), (34, 0))), None)
			b["Head"] = (Rz(q((0, 0), (17, 0), (21, 9), (24.5, -9), (28, 4), (34, 0))) @ Rx(q((0, 0), (5, -5), (11, 17), (16, 16), (20.5, 2), (25, 8), (34, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, 0), (9, -6), (14, -6.5), (19, -2.5), (22, -5), (27, -2), (34, 0))), None)
			ears(Rx(q((0, 0), (4, -16), (10, 12), (18, 14), (22, -14), (28, -10), (34, 0))))
			ribs(q((0, 0), (5, 0.09), (10, -0.04), (18, 0.07), (24, -0.02), (34, 0)))
			tail(Rx(q((0, 0), (6, -10), (12, -70), (18, -48), (25, -30), (34, 0))), Rx(q((0, 0), (12, -26), (18, 12), (25, -8), (34, 0))),
				Rx(q((0, 0), (12, -10), (19, 26), (26, -4), (34, 0))))
		elif clip == "Struggle":
			# Haunches back, front feet braced; the horn hooks up to one side, then the other, with a buck between.
			toss = 0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.02))
			side = s(1)
			buck = pulse(t, 0.02, 0.16) + pulse(t, 0.52, 0.16)
			b["Hips"] = (Rz(5 * side) @ Ry(3 * s(1, 0.2)) @ Rx(3 - 11 * buck), v(0.1 * side, -0.28, -0.22 + 0.48 * buck))
			b["Spine"] = (Rz(-6 * side) @ Rx(-3 + 5 * buck), None)
			b["Chest"] = (Rz(-6 * side) @ Ry(5 * side) @ Rx(-3 + 5 * buck), v(0, 0, -0.1))
			b["Neck"] = (Rz(-15 * side) @ Rx(1 + 13.5 * toss), None)
			b["Head"] = (Rz(-13 * s(1, -0.04)) @ Ry(17 * s(1, -0.04)) @ Rx(-4 + 17 * (0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.06)))), None)
			b["Jaw"] = (Rx(-4.5 - 2.5 * s(2, 0.1)), None)
			ears(Rx(12 + 7 * s(2)))
			ribs(0.04 * s(2))
			tail(Rx(-30 - 24 * buck) @ Ry(18 * s(2)), Ry(24 * s(2, -0.12)) @ Rx(-10), Ry(28 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(4) + 0.18 * s(8, 0.1)
			sway = s(1)
			b["Hips"] = (Ry(2.2 * sway) @ Rx(1), v(0.09 * sway, 0, -0.13 + 0.02 * br))
			b["Spine"] = (Rx(-1.5 + 1.1 * br), v(0, 0, 0.03 * br))
			b["Chest"] = (Ry(-1.2 * sway) @ Rx(-3 + 1.1 * br), v(0, 0, -0.02 + 0.04 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(1.7 + 2 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.14)) @ Rx(2 + 2.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-4.5 - 2 * s(4, -0.1)), None)
			ears(Ry(-24) @ Rx(12 + 3 * br), Ry(24) @ Rx(12 + 3 * br))
			ribs(0.05 + 0.13 * br)
			tail(Ry(3 * sway), Ry(5 * s(1, -0.1)), Ry(7 * s(1, -0.2)))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle":  # stiff legs: the feet leave and land together
			air = spline(f, ((0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (34, 0)))
			return self.air_follow(P, leg, dy=(0.16 if front else -0.14) * air, dz=0.04 * air, pitch=-16, blend=0.2)
		if clip == "Struggle":
			if front:
				return self.stance(P, leg, 0.35)
			return self.air_follow(P, leg, dy=-0.12, pitch=-34, blend=0.25, plant=self.stance(P, leg, -0.1))
		return None


if __name__ == "__main__":
	main(Rhino)
