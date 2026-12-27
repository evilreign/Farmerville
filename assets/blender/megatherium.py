"""Farmerville Megatherium generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/megatherium.py --preview     # options in gem_common.py

Megatherium americanum, the giant ground sloth of the Ice Age pampas: an adult on all fours.

5.0 wide, 15.5 long and 7.2 studs high, in a coat of about 2,200 hanging locks of long hair. Ground speeds: Walk 1.8, Run 4.5,
Flee 8.9 studs a second. Startle: it stands up and spreads its claws; Graze: it rakes in food with one hand and eats it.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
import zone6_common as Z  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from skin_detail import fbm, fur, noise  # noqa: E402
from steady_legs import SteadyLegs  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, ease, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

ARM = dict(top=(1.12, 2.35, 4.55), joint=(1.6, 1.55, 2.75), foot=(1.42, 2.3, 1.02), ground=(1.42, 2.66))
LEG = dict(top=(1.12, -2.35, 4.2), joint=(1.45, -1.4, 2.3), foot=(1.36, -2.2, 0.72), ground=(1.4, -1.85))
TAIL = [(0, -3.3, 5.35), (0, -4.3, 4.75), (0, -5.3, 3.75), (0, -6.2, 2.65), (0, -7.0, 1.7), (0, -7.75, 1.05)]
TAIL_R = [1.35, 1.2, 0.95, 0.72, 0.52, 0.3]
TAIL_BONES = 4
NECK_A = (0, 2.3, 5.25)

# The head is drawn level, y forwards from the joint with the neck, and carried nearly level.
HEAD_AT, HEAD_TILT = np.array((0, 4.75, 6.15)), rot_x(-2)
HINGE = np.array((0, 1.63, -0.17))  # the corner of the mouth, where the jaw turns
GAPE = 24  # degrees the mouth is modelled open; skin folds it shut

CLAW, TONGUE, TOOTH, LOCK = 4, 5, 6, 7  # vertex kinds after those of zone6_common


def to_head(P):
	return (np.asarray(P, float) - HEAD_AT) @ HEAD_TILT


def from_head(p):
	return np.asarray(p, float) @ HEAD_TILT.T + HEAD_AT


NECK_B = tuple(from_head((0, -0.1, -0.3)))


def lip_z(H):
	"""Height of the closed lips, head units: a short arch from the corner of the mouth to the point of the upper lip, which
	hangs over the lower in front."""
	y = H[:, 1]
	return -0.165 + 0.065 * smoothstep(1.6, 1.87, y) - 0.13 * smoothstep(1.9, 2.18, y)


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


# The head's outlines: a flat top line from the crown to the nose, a stout deep muzzle with a blunt end, and a lower jaw that
# bulges very deep under the cheek teeth and runs into the throat. (y, half width, top, bottom)
SKULL = [(-0.4, 0.5, 0.37, -0.7), (0.1, 0.55, 0.42, -0.75), (0.5, 0.56, 0.44, -0.75), (0.9, 0.51, 0.44, -0.72), (1.15, 0.445, 0.43, -0.65), (1.45, 0.365, 0.415, -0.5),
	(1.75, 0.305, 0.39, -0.42), (1.95, 0.275, 0.36, -0.36), (2.06, 0.25, 0.315, -0.34), (2.13, 0.215, 0.245, -0.33), (2.185, 0.16, 0.14, -0.31), (2.215, 0.08, 0.02, -0.27)]
JAW = [(-0.5, 0.5, 0.0, -1.0), (0.2, 0.52, 0.0, -1.14), (0.7, 0.5, 0.0, -1.14), (1.1, 0.44, 0.0, -1.0), (1.4, 0.365, -0.04, -0.78), (1.6, 0.31, -0.06, -0.58),
	(1.8, 0.255, -0.08, -0.42), (1.95, 0.22, -0.08, -0.34), (2.03, 0.18, -0.08, -0.3), (2.08, 0.12, -0.1, -0.24)]


def horn(pts, r0, r1, sides=6, rings=5, flat=1.0):
	"""A curved claw (or a tongue) through pts, closed at both ends: vertices, faces."""
	C = path(pts, rings)
	t = np.gradient(C, axis=0)
	V, F = [], []
	up = np.array((0.0, 0, 1))
	for i, (c, d) in enumerate(zip(C, t)):
		d = unit(d)
		a = unit(np.cross(d, up))
		b = np.cross(a, d)
		k = i / (rings - 1)
		r = r0 + (r1 - r0) * k ** 1.3
		V += [c + r * (math.cos(q) * a + flat * math.sin(q) * b) for q in np.arange(sides) * TAU / sides]
	V += [C[0] - unit(t[0]) * r0 * 0.4, C[-1] + unit(t[-1]) * r1 * 1.2]
	n = rings * sides
	for i in range(rings - 1):
		for j in range(sides):
			k = (j + 1) % sides
			F.append((i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j))
	for j in range(sides):
		k = (j + 1) % sides
		F += [(n, k, j), (n + 1, n - sides + j, n - sides + k)]
	return outward(np.array(V), F)


def outward(V, F):
	"""Faces turned so that the closed shape is right side out."""
	vol = sum(np.dot(V[f[0]], np.cross(V[f[i]], V[f[i + 1]])) for f in F for i in range(1, len(f) - 1))
	return V, F if vol > 0 else [f[::-1] for f in F]


def torso_w(P):
	y = P[:, 1]
	wh = smoothstep(-0.3, -2.0, y)
	wc = smoothstep(-0.4, 1.5, y)
	return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = smoothstep(0.55, 0.0, t)
	wh = 0.75 * smoothstep(0.62, 1.0, t)
	return {"Chest": wc, "Neck": np.maximum(1 - wc - wh, 0), "Head": wh}


class Megatherium(SteadyLegs, GemAnimal):
	SPECIES = "Megatherium"
	VARIANTS = ["Brown", "Rust", "Dark", "Blond"]
	CLIPS = {"Idle": 72, "Walk": 40, "Run": 26, "Graze": 96, "Startle": 48, "Flee": 20, "Struggle": 32, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.77, exc=2.3, lift=(0.3, 0.2), flex=(22, 10), off=(6, 12), land=2, swing=(0.2, 0.1), hike=(0.16, 0.1),
			phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.6, exc=2.9, lift=(0.42, 0.28), flex=(28, 14), off=(8, 16), land=3, swing=(0.24, 0.14), hike=(0.18, 0.12),
			phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Flee": dict(duty=0.46, exc=3.4, lift=(0.6, 0.42), flex=(34, 18), off=(10, 20), land=4, swing=(0.28, 0.18), hike=(0.22, 0.16),
			phase={"BL": 0.0, "BR": 0.14, "FL": 0.46, "FR": 0.61}),
	}
	VOXEL = 0.042
	TRIS = 2330
	MAX_TRIS = 14000  # with the hair
	MAX_KB = 3584
	TEX_RES = 1024
	LO, HI = (-2.7, -8.4, -0.1), (2.7, 7.5, 7.9)
	SIZE = ((4.4, 5.9), (14.0, 15.6), (7.1, 7.9))
	# The opening between the lids, seen along the gaze, in eye radii: to the front corner, to the back one, up and down; how
	# far the front corner hangs (degrees), and how high the rim of skin stands (times the ball).
	ALMOND, SLANT, RIM = (1.0, 0.9, 0.64, 0.52), 10, 1.165
	TOE, HEEL, SHIFT_MAX, SOLE = 0.4, -0.4, 0.35, 1.0
	IRIS = 38
	SQUINT_COVER = (0.35, 0.72)
	EYE = dict(r=0.088, sink=0.86, origin=tuple(from_head((0.05, 1.02, 0.2))), aim=(0.92, 0.38, 0.1), gaze=(0.85, 0.5, 0.1))
	LID = dict(open=40, low=-42, close=43, low_close=14, angry=12)
	LID_KIT = dict(cover=0.44, rise=0.30, angry=12, thick=(1.12, 1.06), strip=0.6, margin=10)
	NECK = dict(at=(0, 3.7, 5.6), axis=(0, 1, 0.3), reach=2.2)
	HEAD_LOOK = (0, -0.1, -0.25, 3.0)
	START_AIR = 0

	# -- anatomy --
	def __init__(self, voxel_scale=1.0):
		self.tail = path([(*p, r) for p, r in zip(TAIL, TAIL_R)], 40)
		self.hold = {}
		super().__init__(voxel_scale)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.8, 0), None),
			"Hips": ((0, -2.5, 4.7), (0, -1.1, 4.95), "Root"),
			"Spine": ((0, -1.1, 4.95), (0, 0.6, 5.0), "Hips"),
			"Chest": ((0, 0.6, 5.0), (0, 2.5, 5.05), "Spine"),
			"Neck": (NECK_A, tuple(HEAD_AT), "Chest"),
			"Head": (tuple(HEAD_AT), tuple(from_head((0, 2.0, 0))), "Neck"),
			"Jaw": (tuple(from_head(HINGE)), tuple(from_head((0, 2.05, -0.2))), "Head"),
			"Tongue1": (tuple(from_head((0, 1.3, -0.24))), tuple(from_head((0, 1.72, -0.2))), "Jaw"),
			"Tongue2": (tuple(from_head((0, 1.72, -0.2))), tuple(from_head((0, 2.0, -0.17))), "Tongue1"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(from_head((sx * 0.52, 0.2, 0.0))), tuple(from_head((sx * 0.74, 0.06, 0.14))), "Head")
		for fb, L, par in (("F", ARM, "Chest"), ("B", LEG, "Hips")):
			for s, sx in SIDES.items():
				at = lambda p: (sx * p[0], p[1], p[2] if len(p) > 2 else 0.0)
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (at(L["top"]), at(L["joint"]), par)
				B[n + "Lower"] = (at(L["joint"]), at(L["foot"]), n + "Upper")
				B[n + "Hoof"] = (at(L["foot"]), at(L["ground"]), n + "Lower")
		at = lambda s: tuple(float(v) for v in self.tail[round(39 * s)][:3])
		for i in range(TAIL_BONES):
			B[f"Tail{i + 1}"] = (at(i / TAIL_BONES), at((i + 1) / TAIL_BONES), "Hips" if i == 0 else f"Tail{i}")
		return B

	def tail_w(self, P):
		_, seg, t = sd_polyline(P, self.tail[:, :3], self.tail[:, 3], margin=9)
		s = (seg + t) / 39 * TAIL_BONES
		c = [np.ones(len(P))] + [smoothstep(i - 0.4, i + 0.4, s) for i in range(1, TAIL_BONES)] + [np.zeros(len(P))]
		w = {f"Tail{i + 1}": c[i] - c[i + 1] for i in range(TAIL_BONES)}
		root = 0.85 * smoothstep(0.75, 0.0, s)
		w["Tail1"] = w["Tail1"] * (1 - root)
		w["Hips"] = root
		return w

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.08):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2, flat=1.0):
			"""A round cone; flat < 1: that much narrower from side to side."""
			q = np.array((flat, 1, 1))
			return lambda P: sd_roundcone(P / q, np.array(a) / q, np.array(b) / q, r1, r2) * min(flat, 1.0)
		# A huge pelvis, the back arching up over the loins, a barrel of a body and a chest that narrows to the neck.
		add("barrel", cone((0, -1.9, 4.95), (0, 1.0, 4.75), 2.05, 1.72, 0.96), 0, torso_w, "torso")
		add("pelvis", ell((0, -2.55, 4.85), (1.78, 1.5, 1.85), rot_x(18)), 0.6, torso_w, "torso")
		add("arch", ell((0, -1.2, 6.1), (1.0, 2.3, 0.95), rot_x(4)), 0.7, torso_w, "torso")
		add("withers", ell((0, 1.2, 5.75), (0.85, 1.7, 0.9), rot_x(-10)), 0.6, torso_w, "torso")
		add("belly", ell((0, -0.5, 3.9), (1.85, 2.3, 1.75)), 0.6, torso_w, "torso")
		add("chest", ell((0, 1.85, 4.6), (1.42, 1.3, 1.6)), 0.6, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.55 * smoothstep(5.4, 3.6, P[:, 2])))(s)
			add("shoulder" + s, ell((sx * 1.0, 2.1, 4.75), (0.75, 1.0, 1.3), rot_x(-14)), 0.45, fore, "torso")
			ham = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.75 * smoothstep(5.0, 3.0, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 1.15, -2.3, 4.1), (0.95, 1.35, 1.6), rot_x(14)), 0.5, ham, "torso")
		add("neck", cone(NECK_A, NECK_B, 1.3, 0.69, 0.83), 0.6, neck_w, "neck")
		add("throat", cone((0, 2.6, 4.35), tuple(from_head((0, 0.1, -0.58))), 0.98, 0.54, 0.95), 0.4, neck_w, "neck")
		pts, rad = self.tail[:, :3], self.tail[:, 3]
		add("tail", lambda P: sd_polyline(P, pts, rad, margin=1.0)[0], 0.5, self.tail_w, "tail")
		self.head_parts(add, ell, cone)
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

	def head_parts(self, add, ell, cone):
		"""Stout and deep: see SKULL and JAW; small round ears low in the fur, and a bare nose at the upper front corner."""
		def head(name, sdf, k, region="head", bones=None):
			add(name, lambda P: sdf(to_head(P)), k, bones or const_w(Head=1), region, 0.03)
		head("skull", lambda P: loft(P, SKULL, 2.7), 0.3)
		head("jaw", lambda P: loft(P, JAW), 0.12)
		head("nose", ell((0, 2.06, 0.2), (0.205, 0.145, 0.15), rot_x(-20)), 0.06, "nose")
		for s, sx in SIDES.items():
			a, b = np.array((sx * 0.52, 0.2, 0.0)), np.array((sx * 0.74, 0.06, 0.14))
			w = (lambda a, b, n: lambda P: (lambda v: {n: v, "Head": 1 - v})(smoothstep(0.0, 0.5, seg_t(to_head(P), a, b))))(a, b, "Ear" + s)
			head("ear" + s, ell((sx * 0.69, 0.13, 0.1), (0.19, 0.07, 0.17), rot_z(sx * -40) @ rot_y(sx * -35)), 0.05, "ear", w)

	def leg_parts(self, add, ell, cone):
		for s, sx in SIDES.items():
			at = lambda p: (sx * p[0], p[1], p[2])
			# Arms: a heavy upper arm, a long thick forearm, a hand that stands on its knuckles and outer edge.
			n = f"LegF{s}_"
			a, b, c = at(ARM["top"]), at(ARM["joint"]), at(ARM["foot"])

			def upper_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.7 * smoothstep(0.5, 0.0, t)
				wl = 0.5 * smoothstep(0.74, 1.0, t)
				return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperF" + s, cone(a, b, 0.86, 0.66), 0.3, upper_w, "arm")
			add("elbow" + s, ell((b[0] + sx * 0.02, b[1] - 0.22, b[2] + 0.06), (0.42, 0.42, 0.5)), 0.25, upper_w, "arm")
			low = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.18)
			fat = np.array(b) * 0.68 + np.array(c) * 0.32
			add("bicep" + s, cone(b, fat, 0.66, 0.73), 0.15, low, "arm")
			add("lowerF" + s, cone(fat, c, 0.73, 0.48), 0.12, low, "arm")
			hw = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(1.12, 0.72, P[:, 2])))(n)
			gx, gy = sx * ARM["ground"][0], ARM["ground"][1]
			add("palm" + s, cone((c[0], c[1] + 0.05, 0.92), (gx - sx * 0.04, gy, 0.46), 0.42, 0.44), 0.12, hw, "hand", 0.04)
			add("knuckles" + s, lambda P, gx=gx, gy=gy, sx=sx: sd_roundbox(P, (gx - sx * 0.05, gy + 0.18, 0.36), (0.5, 0.33, 0.33), 0.26), 0.12, hw, "hand", 0.04)
			for i in range(3):  # the thick knuckles that carry the claws
				x = gx + sx * (0.3 - 0.33 * i)
				add(f"digit{s}{i}", cone((x, gy + 0.2, 0.42), (x - sx * 0.03, gy + 0.52, 0.33), 0.2, 0.185), 0.06, hw, "hand", 0.04)
			add("outer" + s, ell((gx + sx * 0.42, gy - 0.02, 0.25), (0.2, 0.42, 0.24)), 0.1, hw, "hand", 0.04)
			# Hind legs: short pillars as thick as a tree, on long feet turned on to their outer edge.
			n = f"LegB{s}_"
			a, b, c = at(LEG["top"]), at(LEG["joint"]), at(LEG["foot"])

			def thigh_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.8 * smoothstep(0.6, 0.0, t)
				wl = 0.5 * smoothstep(0.7, 1.0, t)
				return {"Hips": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperB" + s, cone(a, b, 1.2, 0.9), 0.4, thigh_w, "leg")
			shin = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.35, bottom=0.25)
			add("lowerB" + s, cone(b, c, 0.86, 0.6), 0.2, shin, "leg")
			add("calf" + s, ell((b[0], -2.1, 1.75), (0.6, 0.6, 0.8), rot_x(-10)), 0.3, shin, "leg")
			fw = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.95, 0.5, P[:, 2])))(n)
			gx, gy = sx * LEG["ground"][0], LEG["ground"][1]
			add("heel" + s, ell((gx, gy - 0.72, 0.36), (0.48, 0.58, 0.42)), 0.2, fw, "foot", 0.04)
			add("foot" + s, cone((gx, gy - 0.5, 0.4), (gx - sx * 0.02, gy + 0.85, 0.3), 0.48, 0.33), 0.2, fw, "foot", 0.04)
			add("edge" + s, cone((gx + sx * 0.3, gy - 0.4, 0.2), (gx + sx * 0.24, gy + 0.72, 0.18), 0.22, 0.18), 0.12, fw, "foot", 0.04)
			add("toe" + s, cone((gx - sx * 0.2, gy + 0.6, 0.36), (gx - sx * 0.24, gy + 1.0, 0.3), 0.24, 0.22), 0.08, fw, "foot", 0.04)
			add("toe2" + s, ell((gx + sx * 0.12, gy + 1.0, 0.2), (0.17, 0.25, 0.19)), 0.05, fw, "foot", 0.04)

	def extras(self):
		"""What is too fine for the field, drawn by hand: claws, tongue and cheek teeth. (kind, bone weights, vertices, faces)."""
		out = []
		for s, sx in SIDES.items():
			gx, gy = ARM["ground"]
			hoof = {f"LegF{s}_Hoof": 1.0}
			for i in range(3):  # they sweep forwards, then in and back under the hand
				x, L = gx + 0.27 - 0.33 * i, (1.08, 1.18, 1.02)[i]
				pts = [(x, gy + 0.45, 0.35), (x - 0.03, gy + 0.45 + 0.36 * L, 0.35), (x - 0.2 * L, gy + 0.45 + 0.62 * L, 0.24), (x - 0.5 * L, gy + 0.45 + 0.7 * L, 0.11)]
				V, F = horn([(sx * a, b, c) for a, b, c in pts], 0.15, 0.03)
				out.append((CLAW, hoof, V, F))
			gx, gy = LEG["ground"]
			pts = [(gx - 0.24, gy + 0.9, 0.31), (gx - 0.27, gy + 1.25, 0.33), (gx - 0.36, gy + 1.52, 0.23), (gx - 0.5, gy + 1.7, 0.07)]
			V, F = horn([(sx * a, b, c) for a, b, c in pts], 0.17, 0.035)
			out.append((CLAW, {f"LegB{s}_Hoof": 1.0}, V, F))
			V, F = horn([(sx * (gx + a), gy + b, c) for a, b, c in ((0.12, 1.1, 0.24), (0.11, 1.33, 0.24), (0.04, 1.5, 0.17), (-0.06, 1.62, 0.07))], 0.13, 0.03)
			out.append((CLAW, {f"LegB{s}_Hoof": 1.0}, V, F))
		V, F = horn([(0, 1.3, -0.24), (0, 1.55, -0.23), (0, 1.77, -0.2), (0, 1.93, -0.2)], 0.085, 0.05, sides=8, rings=8, flat=0.5)
		out.append((TONGUE, None, V, F))
		for up in (True, False):  # two low flat ridges of cheek teeth in each jaw, far back
			for sx in (-1, 1):
				z0, z1 = (0.03, -0.035) if up else (-0.3, -0.205)
				c = np.array([(sx * (0.14 + dx), y, z) for z, k in ((z0, 1.0), (z1, 0.82)) for dx, y in ((-0.032 * k, 1.64), (0.034 * k, 1.64), (0.026 * k, 1.8), (-0.034 * k, 1.8))])
				F = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
				V, F = outward(c, F)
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
		near = (q[:, 1] > 1.7) & (q[:, 1] < 2.6) & (np.abs(q[:, 2]) < 0.6)
		if near.any():  # nostrils
			d[near] = -smin(-d[near], sd_ellipsoid(q[near], (0.115, 2.165, 0.2), (0.042, 0.07, 0.045), rot_z(-32)), 0.03)
		return np.maximum(d, -P[:, 2])

	def halves(self, P):
		"""Distances to the head over the lips and to the lowered jaw."""
		H = to_head(P)
		C = swing(H, GAPE)
		room = lambda q, z, h: sd_roundbox(q / np.stack([smoothstep(2.9, 1.5, q[:, 1]) * 0.9 + 0.1, np.ones(len(q)), np.ones(len(q))], 1), (0, 1.81, z), (0.2, 0.165, h), 0.07)
		up = np.maximum(np.maximum(self.shut_sdf(P), lip_z(H) - H[:, 2]), -room(H, -0.09, 0.15))
		low = np.maximum(np.maximum(self.shut_sdf(from_head(C)), C[:, 2] - lip_z(C)), -room(C, -0.17, 0.12))
		low = np.maximum(low, C[:, 1] - 2.085 + 1.6 * C[:, 0] ** 2 + 3 * np.clip(-0.2 - C[:, 2], 0, 0.3) ** 2)  # a round lower lip behind the upper one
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
		"""As in zone6_common, with more triangles kept in the head, hands and feet, and the extras."""
		verts, quads = Z.surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = Z.laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		H = to_head(verts)
		face = smoothstep(-0.1, 0.3, H[:, 1]) * (_len(H * (1, 0, 1)) < 1.4)
		mouth = smoothstep(1.5, 1.62, H[:, 1]) * smoothstep(0.05, -0.05, H[:, 2]) * (H[:, 2] > -0.6)
		eyes = np.max([smoothstep(4.2, 3.4, _len(verts - e["c"]) / e["r"]) for e in self.eyes.values()], 0)
		feet = smoothstep(1.1, 0.8, verts[:, 2]) * (verts[:, 1] > -4)
		keep = np.max([0.86 * face, 0.98 * eyes, 0.97 * mouth, 0.985 * smoothstep(1.92, 2.0, H[:, 1]) * (_len(H * (1, 0, 1)) < 1), 0.5 * feet], 0)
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
			if k in (TONGUE, TOOTH):
				below = k == TONGUE or "Jaw" in w
				v = from_head(swing(v, -GAPE) if below else v)
			else:
				below = False
			n = join(v, f, [k] * len(v), "", float(below))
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
		if H[1] > 0.55:
			return 3.0
		if H[1] > 0.0:
			return 1.8
		if c[2] < 1.0 and c[1] > -4:
			return 1.7
		return 1.0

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
				if kind[p.vertices[0]] != Z.BODY or not 0.42 < c[:, 1].min() or c[:, 1].max() > 2.6:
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
						uv[i].uv = (k * (sx * co[v, 1] + 5 + 6 * sx), k * co[v, 2])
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
	LOCKS, GAP = 2255, 0.84  # at most so many locks; GAP: how far apart

	def lie(self, P, N, region):
		"""The way the hair hangs: parted along the spine, back a little and down the sides, always down."""
		x, y, z = P.T
		side = np.tanh(1.7 * x)
		D = np.stack([0.9 * side, np.full(len(P), -0.45), np.full(len(P), -0.75)], 1)
		neck = region == "neck"
		D[neck] = np.stack([0.8 * side, np.full(len(P), -0.6), np.full(len(P), -0.8)], 1)[neck]
		limb = np.isin(region, ["arm", "leg", "hand", "foot"])
		D[limb] = (0, -0.3, -1)
		t = region == "tail"
		D[t] = np.stack([0.4 * side, np.full(len(P), -0.8), np.full(len(P), -0.75)], 1)[t]
		H = to_head(P)
		h = np.isin(region, ["head", "muzzle", "nose", "ear"])
		D[h] = (H - np.array((0, 2.2, 0.15)))[h] @ HEAD_TILT.T
		D[h, 2] -= 1.3 * smoothstep(1.6, 0.8, H[h, 1]) * smoothstep(0.35, -0.3, H[h, 2])
		return D / np.maximum(_len(D), 1e-6)[:, None]

	def sites(self, P, N):
		"""(chance, length, lie) of a lock of hair at points on the closed skin."""
		region = self.shut_regions(P)
		x, y, z = P.T
		H = to_head(P)
		ax = np.abs(x)
		on = lambda *r: np.isin(region, r)
		under = smoothstep(-0.2, -0.75, N[:, 2])
		body = on("torso")
		L = np.zeros(len(P))
		L[body] = (1.4 + 0.35 * smoothstep(6.4, 4.8, z) - 0.25 * smoothstep(6.6, 7.1, z))[body]
		L = np.where(body, L - 0.6 * under, L)
		L = np.where(on("neck"), 1.15 - 0.4 * smoothstep(3.0, 4.6, y), L)
		L = np.where(on("arm"), 1.3 - 0.2 * smoothstep(2.4, 1.2, z), L)
		L = np.where(on("leg"), 1.45 - 0.45 * smoothstep(2.6, 1.0, z), L)
		s = np.clip((-3.3 - y) / 4.45, 0, 1)
		L = np.where(on("tail"), (1.45 - 0.5 * s) * (1 - 0.5 * under), L)
		# On the head from between the eyes, the cheeks and the depth of the jaw backwards, longer and longer; the muzzle has short hair.
		edge = 0.98 + 0.3 * smoothstep(0.2, -0.1, H[:, 2]) + 0.42 * smoothstep(-0.2, -0.5, H[:, 2])
		head = on("head") & (H[:, 1] < edge)
		back = edge - H[:, 1]
		L = np.where(on("head"), np.where(head, 0.2 + 0.4 * smoothstep(0, 1.1, back) + 0.3 * smoothstep(-0.3, -0.9, H[:, 2]) * smoothstep(0, 0.5, back), 0), L)
		# Nothing may brush the ground, nor bury the hands and feet.
		floor = np.where(on("arm"), 0.62, np.where(on("leg"), 0.5, np.where(on("tail"), 0.3, 1.35)))
		hoof = on("hand", "foot") & (y < np.where(y > 0, ARM["ground"][1] + 0.3, LEG["ground"][1] + 0.62))
		L = np.where(hoof, 0.52 * smoothstep(0.3, 0.6, z) * smoothstep(-0.5, 0.1, N[:, 2]), L)
		floor = np.where(hoof, 0.12, floor)
		L = np.minimum(L, (z - floor) / 0.85)
		chance = (L > np.where(head, 0.12, 0.24)) * np.clip(0.105 / np.maximum(L * (0.1 + 0.115 * L), 0.05), 0.16, 1)  # as thick a coat of short hair as of long
		chance = np.where(ax < 0.6, np.minimum(1, chance * (1 + 2.0 * smoothstep(0.5, 0.9, N[:, 2]))), chance)  # no bald parting
		chance *= self.shut_sdf(P + N * 0.12) > 0.045  # not deep in a fold
		chance = np.where(head, chance * (1 - 0.2 * smoothstep(0.25, 0.0, back)), chance)  # they thin out into the short hair of the face
		for e in self.eyes.values():
			chance *= _len(P - e["c"]) > 3.6 * e["r"]
		for sx in (-1, 1):
			chance *= _len(H - np.array((sx * 0.7, 0.17, 0.11))) > 0.165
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
			"""1 on the neck and the head, where one looks closest: slimmer locks, closer together."""
			return smoothstep(2.8, 3.8, P[:, 1]) * smoothstep(3.0, 3.6, P[:, 2])

		def spaced(P, N):
			"""As sites, but with the room a lock needs in place of its length."""
			chance, L, D = self.sites(P, N)
			region = self.shut_regions(P)
			on = lambda *r: np.isin(region, r)
			crown = smoothstep(0.5, 0.2, np.abs(P[:, 0])) * smoothstep(0.25, 0.6, N[:, 2]) * (P[:, 1] < 4.8)
			return chance, np.where(L < 0.62, 0.085 + 0.17 * L, 0.19 + 0.045 * L) * (1 - 0.25 * crown * (1 - fine(P))) * (1 - 0.26 * fine(P)) * np.select([on("head", "ear"), on("neck"), on("tail"), on("torso"), on("hand", "foot")], [0.84, 1.02, 1.36, 1.33, 0.86], 1.42), D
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
		L = L * (1 - 0.4 * top) * (1 - 0.5 * smoothstep(-2.9, -3.5, P[:, 1]) * smoothstep(0.1, -0.4, N[:, 2]))  # short on the spine and under the tail
		steps = 12
		rise = np.where(head, 0.012 + 0.05 * L * rng.random(n), 0.03 + 0.1 * rng.random(n) ** 1.5 * np.minimum(L, 1.2)) * (1 - 0.9 * top)  # how far the end stands off
		me.calc_loop_triangles()
		tree = BVHTree.FromPolygons([tuple(q) for q in P0], [t.vertices[:] for t in me.loop_triangles])

		own = []  # how much each lock goes with the jaw
		for q in P:
			c, _, i, _ = tree.find_nearest(Vector(q))
			t = list(me.loop_triangles[i].vertices)
			own.append(float(np.clip(1 / np.maximum(_len(P0[t] - np.array(c)), 1e-4) @ self.jaw[t] / np.sum(1 / np.maximum(_len(P0[t] - np.array(c)), 1e-4)), 0, 1)))

		def over(p):
			"""Height over the skin: over the coarse mesh where that lies higher than the true shape."""
			d = self.shut_sdf(p)
			for i, q in enumerate(p):
				if d[i] < 0.4:
					c, m, _, _ = tree.find_nearest(Vector(q))
					d[i] = min(d[i], (Vector(q) - c).dot(m))
			return d
		weight = np.where(head, 0.5, np.where(region == "tail", 0.5, 1.0)) * (1 - 0.85 * top)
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
		wide = (0.15 + 0.085 * L) * rng.uniform(0.75, 1.25, n)
		wide = np.where(head, 0.05 + 0.17 * L, wide)
		wide = wide * (1 - 0.3 * fine(P)) * np.where(np.isin(region, ["head", "neck"]), 1, 1.13)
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
		V = [v - N * (crest * np.maximum(0, over(v) - 0.045))[:, None] for v in V]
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
		"""Each lock moves with the skin at its root; the jaw, tongue, teeth and claws go to their own bones."""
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
			if W is None:
				y = to_head(co[n:n + m])[:, 1]
				w2 = smoothstep(1.58, 1.86, y)
				for i in range(m):
					for b, w in (("Tongue1", 1 - w2[i]), ("Tongue2", w2[i])):
						if w > 0.01:
							G[b].add([n + i], float(w), "REPLACE")
			else:
				for b, w in W.items():
					G[b].add(list(range(n, n + m)), w, "REPLACE")

	# -- colour --
	SKIN = dict(nose=rgb(48, 38, 37), claw=rgb(92, 76, 60), tip=rgb(176, 156, 126), foot=rgb(66, 53, 46), iris=rgb(66, 40, 25))
	COATS = {
		"Brown": dict(SKIN, back=rgb(96, 66, 44), side=rgb(140, 101, 68), low=rgb(104, 73, 50), limb=rgb(88, 60, 42), neck=rgb(150, 112, 76), tail=rgb(98, 68, 46), face=rgb(134, 102, 74), muzzle=rgb(62, 48, 41)),
		"Rust": dict(SKIN, back=rgb(126, 58, 28), side=rgb(178, 92, 44), low=rgb(134, 62, 30), limb=rgb(104, 46, 26), neck=rgb(188, 104, 52), tail=rgb(122, 54, 28), face=rgb(170, 100, 58), muzzle=rgb(74, 45, 36)),
		"Dark": dict(SKIN, back=rgb(44, 37, 36), side=rgb(68, 57, 53), low=rgb(48, 40, 39), limb=rgb(40, 34, 34), neck=rgb(98, 84, 74), tail=rgb(46, 38, 37), face=rgb(92, 78, 69), muzzle=rgb(42, 36, 36), foot=rgb(48, 41, 40), claw=rgb(70, 62, 56)),
		"Blond": dict(SKIN, back=rgb(188, 146, 92), side=rgb(218, 178, 120), low=rgb(188, 144, 92), limb=rgb(164, 120, 76), neck=rgb(228, 192, 136), tail=rgb(184, 142, 90), face=rgb(218, 182, 132), muzzle=rgb(126, 94, 76), nose=rgb(86, 62, 58), foot=rgb(122, 96, 78), claw=rgb(120, 100, 80)),
	}

	def tint(self, P, N, region, variant):
		"""The colour of the hair at points on the closed body, in broad soft fields."""
		C = self.COATS[variant]
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		c = np.tile(C["side"], (len(P), 1))
		wob = 0.5 * (fbm(P, 0.7, 2, 3) - 0.5)
		c = mix(c, C["back"], smoothstep(6.0, 7.0, z + wob) * smoothstep(1.3, 0.3, np.abs(x)))
		c = mix(c, C["low"], smoothstep(3.9, 2.7, z + wob))
		c = mix(c, C["neck"], smoothstep(1.6, 3.4, y + wob) * smoothstep(3.0, 4.2, z))
		c = mix(c, C["limb"], on("arm", "hand", "leg", "foot") * smoothstep(3.6, 2.0, z + wob))
		c = mix(c, C["tail"], smoothstep(-3.6, -5.0, y + wob))
		c = mix(c, C["face"], on("head", "muzzle", "nose", "ear") * 1.0)
		h = on("head", "muzzle", "nose", "ear")
		c = mix(c, C["muzzle"], 0.65 * h * np.maximum(smoothstep(0.7, 1.65, to_head(P)[:, 1] + 0.4 * wob), 1.1 * on("ear")))
		return c * (1 + 0.16 * (fbm(P, 1.1, 2, 8) - 0.5))[:, None]

	def detail(self, P, N, region):
		if getattr(self, "_detail", (0,))[0] != len(P):
			lie = self.lie(P, N, region)
			on_head = to_head(P)[:, 1] > 0.0
			coarse, fine = fur(P, N, lie, 15, 0.5, 1), fur(P, N, lie, 42, 0.16, 2)
			self._detail = len(P), np.where(on_head, fine, coarse) * 2 - 1, self.occlusion(P, N, (0.08, 0.2, 0.4))
		return self._detail[1:]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		kinds = self.kinds
		jaw = self.jaw_w(P) > 0.5
		Q = self.fold(P, self.jaw_w(P), GAPE)  # the closed head
		H = to_head(Q)
		ax, hy, hz = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		hair, crease = self.detail(P, N, region)
		on = lambda *r: np.isin(region, r)
		nz = N[:, 2]
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((np.stack([ax, hy, hz], 1) - np.array(c)) / np.array(r)) + 0.05 * hair)
		head = on("head", "muzzle", "nose", "ear")
		col = self.tint(Q, N, region, variant)
		bare = np.zeros(len(P))
		col = np.where((head | on("hand", "foot"))[:, None], col, col * 0.92)  # the undercoat lies in the shade of the locks
		# The face: short hair, darker round the eyes and down the muzzle to a bare dark nose and lips.
		f = head * 1.0
		col = mix(col, C["muzzle"], f * smoothstep(0.9, 1.6, hy + 0.06 * hair + 0.12 * smoothstep(-0.2, 0.3, hz)) * 0.95)
		eye = np.abs(np.array(to_head(self.eyes["R"]["c"][None])[0]))
		# The dark skin round a sloth's eyes, drawn out towards the nose and back over the cheek; darkest on the rim of the lids.
		col = mix(col, C["muzzle"] * 0.85, 0.85 * f * soft(eye + (0, 0.08, -0.04), (0.26, 0.32, 0.2), 0.45))
		col = mix(col, C["muzzle"] * 0.55, 0.85 * f * soft(eye, (0.15, 0.15, 0.125), 0.3))
		col = mix(col, C["neck"] * 1.04, 0.5 * f * soft((0.0, 0.75, 0.5), (0.3, 0.33, 0.2), 0.6))  # a pale brow over them
		for e in self.eyes.values():  # the bare edge of the lids
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 3 * e["r"])
			_, _, d, rho = self.eye_plane(P[mine], e)
			col[mine] = mix(col[mine], C["nose"] * 0.6, 0.95 * smoothstep(1.3, 1.1, np.where(d > 0, rho, 9)))
		col = mix(col, C["neck"], 0.5 * f * soft((0.45, 0.8, -0.45), (0.25, 0.45, 0.35), 0.6))
		pad = np.maximum(smoothstep(1.98, 2.08, hy + 0.02 * hair), on("nose") * smoothstep(1.94, 2.02, hy)) * f
		seam = np.abs(hz - lip_z(H))
		lips = f * smoothstep(0.085, 0.04, seam + 0.01 * hair) * smoothstep(1.62, 1.72, hy)
		bare = np.maximum(pad, 0.85 * lips)
		col = mix(col, C["nose"] * (1 + 0.45 * smoothstep(0.2, 0.9, nz))[:, None], bare)
		col = mix(col, C["nose"] * 0.28, 0.9 * f * smoothstep(0.03, 0.014, seam) * smoothstep(1.6, 1.68, hy))  # the line of the mouth
		inner = on("ear") * smoothstep(1.2, 0.5, _len((np.stack([ax, hy, hz], 1) - np.array((0.7, 0.16, 0.1))) / np.array((0.12, 0.12, 0.1))))
		col = mix(col, C["face"] * 0.8, 0.6 * inner)
		hole = smoothstep(1.35, 0.85, _len((np.stack([ax, hy, hz], 1) - np.array((0.115, 2.165, 0.2))) / np.array((0.048, 0.09, 0.052))))
		col = mix(col, C["nose"] * 0.3, hole * f)
		# Hands and feet: thinner, darker hair over tough skin.
		foot = on("hand", "foot") * smoothstep(1.0, 0.55, Q[:, 2])
		col = mix(col, C["foot"], 0.85 * foot * np.maximum(smoothstep(0.75, 0.35, Q[:, 2]), 0.3))
		shade = (1 - 0.42 * crease * (1 - 0.4 * head)) * (0.94 + 0.1 * smoothstep(-0.3, 0.9, nz))
		amount = np.where(head, 0.42, np.where(on("hand", "foot"), 0.13, 0.6)) * (1 - bare)
		col = col * (shade * (1 + amount * hair))[:, None]
		# Inside the mouth: dark lips, then the palate and the floor.
		m = f * (hy > HINGE[1] + 0.06) * smoothstep(0.35, 0.1, seam) * (hy + 1.6 * ax ** 2 < 2.02) > 0
		if m.any():
			deep = -self.shut_sdf(Q[m])
			c = mix(col[m], rgb(46, 26, 28), smoothstep(0.035, 0.055, deep))
			c = mix(c, rgb(138, 62, 62), smoothstep(0.06, 0.12, deep))
			col[m] = mix(c, rgb(78, 30, 34), smoothstep(1.8, 1.65, hy[m]) * smoothstep(0.06, 0.12, deep))
		k = kinds == CLAW
		if k.any():
			t = np.zeros(k.sum())
			q = P[k]
			for gx, gy, L in ((*ARM["ground"], 1.2), (*LEG["ground"], 1.85)):
				near = np.abs(q[:, 1] - gy - 0.8) < 1.35
				t = np.where(near, np.clip((q[:, 1] - gy - (0.45 if L < 1.5 else 0.95)) / 0.7, 0, 1), t)
			grain = 0.06 * np.sin(q[:, 0] * 60 + 9 * q[:, 1])
			col[k] = mix(np.tile(C["claw"], (len(q), 1)), C["tip"], smoothstep(0.2, 1.0, t)) * (0.95 + grain + 0.12 * nz[k])[:, None]
		k = kinds == TONGUE
		col[k] = rgb(206, 112, 116) * (0.92 + 0.1 * nz[k] - 0.16 * smoothstep(0.03, 0.005, np.abs(H[k, 0])))[:, None]
		k = kinds == TOOTH
		notch = smoothstep(0.012, 0.004, np.abs(((hy[k] - 1.12) / 0.095 + 0.5) % 1.0 - 0.5) * 0.095)
		col[k] = mix(rgb(226, 212, 182), rgb(150, 122, 92), 0.7 * notch)
		return col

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
			for amp, count in ((0.25, 6), (0.5, 15), (0.6, 26)):  # strands, then hairs, gently waving together
				ph = rng.uniform(0, TAU, 3)
				q = V * count + 0.05 * count * np.sin(2.4 * U + ph[0]) + 0.02 * count * np.sin(6 * U + ph[1])
				j = np.floor(q).astype(int)
				rnd = rng.uniform(-1, 1, 64)
				g = q - j
				tone += amp * (rnd[j % 64] * (1 - g) + rnd[(j + 1) % 64] * g) * 1.5
			light = 0.88 + 0.12 * smoothstep(0.0, 0.5, U + 0.12 * tone) + 0.07 * smoothstep(0.4, 1.0, U + 0.25 * tone)
			light = light * (1 + 0.3 * tone) * (0.98, 1.02, 1.0, 0.965, 1.035)[r]
			for t in range(self.TONES):
				c = self.tones[t, 3 * i:3 * i + 3]
				warm = c * light[..., None]
				img[a:b, t * w:(t + 1) * w] = np.clip(warm + 0.012 * smoothstep(0.5, 1, U)[..., None], 0, 1)
		return img

	def eye_look(self, variant):
		return dict(super().eye_look(variant), iris=self.COATS[variant]["iris"], pupil=24, lid_rgb=self.COATS[variant]["muzzle"] * 0.92)

	# -- clips --
	def foot_ends(self, leg):
		"""The hands are short, the hind feet long."""
		self.TOE, self.HEEL = (1.08, -0.38) if leg["front"] else (1.55, -1.2)

	def stance(self, P, leg, dy=0.0, dx=0.0):
		self.foot_ends(leg)
		return super().stance(P, leg, dy, dx)

	def planted(self, g, leg, k):
		self.foot_ends(leg)
		return super().planted(g, leg, k)

	def gait_target(self, clip, g, leg, t, P):
		"""As in steady_legs, with the claws and the heel held clear of the ground in the swing."""
		F, th = super().gait_target(clip, g, leg, t, P)
		u = (t - g["phase"][leg["key"]]) % 1.0
		if u >= g["duty"]:
			clear = 0.06 * math.sin(math.pi * (u - g["duty"]) / (1 - g["duty"]))
			for edge in (self.TOE, self.HEEL):
				q = Z.rot2((leg["ground"].y + edge - leg["fet"].y, -leg["fet"].z), th)
				F.z = max(F.z, clear - q[1])
		return F, th

	def body_basis(self, clip, t):
		"""The pose of the body, with the tail bent to lie on the ground where it would go into it."""
		basis = super().body_basis(clip, t)
		P = self.rig.fk(basis)
		for i in range(TAIL_BONES):
			n = f"Tail{i + 1}"
			M = self.rig.frame0(P, n) @ basis.get(n, Matrix.Identity(4))
			L = self.rig.length[n]
			low = float(self.tail[round(39 * (i + 1) / TAIL_BONES)][3]) + 0.48  # its hair lies between
			tip = M @ Vector((0, L, 0))
			if tip.z < low:
				d = tip - M.translation
				a = math.asin(max(-0.95, min(0.95, (low - M.translation.z) / L)))
				flat = Vector((d.x, d.y - 0.5 * L, 0)).normalized()  # it slides out behind
				q = d.normalized().rotation_difference(flat * math.cos(a) + Vector((0, 0, math.sin(a))))
				M3 = q.to_matrix() @ M.to_3x3()
				basis[n] = (self.rig.frame0(P, n).to_3x3().inverted() @ M3).to_4x4()
				M = Matrix.Translation(M.translation) @ M3.to_4x4()
			P[n] = M
		return basis

	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		z = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # starts at 0
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			br = s(2)
			b["Hips"] = (Ry(0.8 * s(1)), v(0.05 * s(1), 0, 0))
			b["Spine"] = (Rx(0.5 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.025 * br))
			b["Neck"] = (Rz(6 * s(1)) @ Rx(1.2 * s(2, 0.1) - 0.7), None)
			b["Head"] = (Rz(7 * z(1, -0.06)) @ Ry(-3 * s(1)) @ Rx(1.5 * z(2, 0.2)), None)
			b["Jaw"] = (Rx(-2.2 * pulse(t, 0.55, 0.16) * (1 + s(6))), None)
			ears(Rz(14 * pulse(t, 0.35, 0.05)), Rz(-14 * pulse(t, 0.72, 0.05)))
			tail(Rz(2 * s(1)), Rz(3 * z(1, -0.1)), Rz(4 * z(1, -0.2)), Rz(5 * z(1, -0.3)))
		elif clip == "Walk":
			b["Hips"] = (Rz(-3 * c(0.0)) @ Ry(-3 * c(0.88)), v(0.14 * c(0.05), 0, -0.1 + 0.04 * c(0.14, 2)))
			b["Spine"] = (Rz(1.6 * c(0.0) - 1.6 * c(0.25)) @ Ry(1.4 * c(0.9)), None)
			b["Chest"] = (Rz(1.8 * c(0.0) - 2.2 * c(0.25)) @ Ry(1.6 * c(0.9) - 2.6 * c(0.13)), v(0.05 * c(0.3), 0, -0.02 + 0.04 * c(0.38, 2)))
			b["Neck"] = (Rz(3 * c(0.25)) @ Ry(1.2 * c(0.13)) @ Rx(-5 - 1.8 * c(0.32, 2)), None)
			b["Head"] = (Rz(1.5 * c(0.25)) @ Ry(1.6 * c(0.2)) @ Rx(3 - 1.2 * c(0.4, 2)), None)
			ears(Rx(3 * s(2, 0.3)))
			tail(Rz(5 * c(0.1)), Rz(5 * c(0.2)), Rz(6 * c(0.3)), Rz(7 * c(0.4)))
		elif clip == "Run":
			b["Hips"] = (Rz(-4 * c(0.0)) @ Ry(-4 * c(0.88)) @ Rx(1.2 * c(0.2, 2)), v(0.16 * c(0.05), 0, -0.14 + 0.07 * c(0.14, 2)))
			b["Spine"] = (Rz(2 * c(0.0) - 2 * c(0.22)) @ Ry(1.8 * c(0.9)), None)
			b["Chest"] = (Rz(2.2 * c(0.0) - 2.8 * c(0.22)) @ Ry(2.2 * c(0.9) - 3.4 * c(0.12)) @ Rx(-1.5 * c(0.3, 2)), v(0, 0, 0.06 * c(0.36, 2)))
			b["Neck"] = (Rz(3.5 * c(0.22)) @ Rx(-3 - 3 * c(0.32, 2)), None)
			b["Head"] = (Rz(2 * c(0.22)) @ Ry(2.4 * c(0.2)) @ Rx(3 - 2 * c(0.4, 2)), None)
			b["Jaw"] = (Rx(-3 - 1.5 * c(0.3, 2)), None)
			ears(Rx(14 + 5 * s(2, 0.3)))
			tail(Rx(-6) @ Rz(6 * c(0.1)), Rx(-3 + 2 * c(0.3, 2)) @ Rz(6 * c(0.2)), Rx(3 * c(0.35, 2)) @ Rz(7 * c(0.3)), Rx(4 * c(0.4, 2)) @ Rz(8 * c(0.4)))
		elif clip == "Flee":
			b["Hips"] = (Ry(2.5 * c(0.05)) @ Rx(1 + 6 * c(0.3)), v(0.08 * c(0.05), 0, -0.16 + 0.1 * c(0.42)))
			b["Spine"] = (Rx(-4.5 * c(0.05)), None)
			b["Chest"] = (Ry(-3.5 * c(0.5)) @ Rx(-5 * c(0.05)), v(0, 0, 0.05 * c(0.85)))
			b["Neck"] = (Rx(-5 + 5 * c(0.0)), None)
			b["Head"] = (Rz(2 * s(1)) @ Rx(6 + 3.5 * c(0.95)), None)
			b["Jaw"] = (Rx(-10 - 3 * c(0.3)), None)
			ears(Rx(30 + 6 * s(2)))
			tail(Rx(-14 - 6 * c(0.35)) @ Rz(3 * s(1)), Rx(-7 - 6 * c(0.45)) @ Rz(4 * s(1, -0.1)), Rx(-2 - 7 * c(0.55)) @ Rz(5 * s(1, -0.2)), Rx(3 - 8 * c(0.65)) @ Rz(6 * s(1, -0.3)))
		elif clip == "Graze":
			u = (2 * t) % 1.0  # rake, carry, eat
			eat = smoothstep(0.42, 0.52, u) * smoothstep(0.98, 0.84, u)
			lick = pulse(u, 0.34, 0.2)
			chew = eat * math.sin(TAU * 12 * t)
			b["Hips"] = (Rx(-6), v(0, 0, -0.24))
			b["Spine"] = (Rx(-6 + 0.4 * s(2)), None)
			b["Chest"] = (Rz(-2) @ Rx(-9 + 3 * eat + 0.4 * s(2)), None)
			b["Neck"] = (Rz(3 * s(1)) @ Rx(-29 + 27 * eat), None)
			b["Head"] = (Rz(-4 + 3 * s(1, 0.1)) @ Ry(4 * s(2)) @ Rx(8 - 1 * eat + 1.2 * chew), None)
			b["Jaw"] = (Rx(-2.5 - 9 * lick - 4 * eat - 3.5 * chew), None)
			b["Tongue1"] = (Rx(-4 * lick), v(0, 0.55 * lick, -0.05 * lick))
			b["Tongue2"] = (Rx(-10 * lick), None)
			ears(Rz(12 * pulse(t, 0.3, 0.04)), Rz(-12 * pulse(t, 0.77, 0.04)))
			tail(Rz(3 * s(1)), Rz(4 * s(1, -0.1)), Rz(5 * s(1, -0.2)), Rz(6 * s(1, -0.3)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (4, -0.08), (15, 1.02), (19, 0.98), (31, 1.0), (43, -0.06), (45.5, 0.02), (48, 0))
			roar = q((0, 0), (9, 0.1), (16, 1), (30, 1), (37, 0.3), (43, 0.1), (48, 0))
			sway = math.sin(TAU * (f - 15) / 18) * q((0, 0), (13, 0), (18, 1), (30, 1), (35, 0), (48, 0))
			b["Hips"] = (Rz(3 * sway) @ Rx(44 * up), v(0.1 * sway, -0.45 * up, 0.05 * up + q((0, 0), (4, -0.22), (9, 0), (39, 0), (43.5, -0.22), (48, 0))))
			b["Spine"] = (Rz(3 * sway) @ Rx(9 * up), None)
			b["Chest"] = (Rz(4 * sway) @ Rx(8 * up + 1.5 * roar), None)
			b["Neck"] = (Rz(4 * sway) @ Rx(-24 * up + 4 * roar), None)
			b["Head"] = (Rz(4 * sway) @ Rx(-38 * up + 9 * roar), None)
			b["Jaw"] = (Rx(-20 * roar - 0.8 * roar * math.sin(TAU * f / 3)), None)
			ears(Rx(28 * roar))
			tail(Rx(-6 * up), Rx(-10 * up), Rx(-6 * up), Rx(-2 * up))
		elif clip == "Struggle":
			p = s(2, 0.05)
			b["Hips"] = (Rz(5 * s(1)) @ Rx(23 + 6 * p), v(0.1 * s(1), -0.45 - 0.16 * p, -0.12 + 0.05 * p))
			b["Spine"] = (Rz(-4 * s(1)) @ Ry(4 * s(1, 0.1)) @ Rx(6), None)
			b["Chest"] = (Rz(-6 * s(1)) @ Ry(6 * s(1, 0.15)) @ Rx(5 + 2 * s(2, 0.3)), None)
			b["Neck"] = (Rz(10 * s(1, 0.33)) @ Rx(-14 + 5 * s(2, 0.3)), None)
			b["Head"] = (Rz(11 * s(1, 0.23)) @ Ry(-8 * s(1, 0.23)) @ Rx(-14 + 6 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-13 - 5 * s(2, 0.2)), None)
			ears(Rx(26 + 5 * s(2)))
			tail(Rx(-6) @ Rz(5 * s(1, 0.1)), Rx(-4) @ Rz(7 * s(1)), Rz(8 * s(1, -0.1)), Rz(9 * s(1, -0.2)))
		elif clip == "Exhausted":
			br = s(4) + 0.15 * s(8)
			b["Hips"] = (Ry(1.4 * s(1)) @ Rx(7), v(0.06 * s(1), -0.55, -1.2 + 0.02 * br))
			b["Spine"] = (Rx(-3 + 1.2 * br), v(0, 0, 0.035 * br))
			b["Chest"] = (Rx(-5 + 1.2 * br), v(0, 0, -0.1 + 0.05 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-25 + 2 * s(4, -0.12)), None)
			b["Head"] = (Rz(2.5 * s(1, -0.16)) @ Ry(3 * s(1)) @ Rx(2 + 2 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-9 - 3 * s(4, -0.1)), None)
			ears(Rx(10 + 2 * br))
			tail(Rz(1.5 * s(1)), Rz(2 * s(1, -0.1)), Rz(3 * s(1, -0.2)), Rz(4 * s(1, -0.3)))
		return b

	def on(self, P, bone, p):
		"""Where the rest-pose point p is while it moves with a bone."""
		return P[bone] @ self.rig.rest[bone].inverted() @ Vector(p)

	def leg_target(self, clip, t, f, key, leg, P):
		side = 1.0 if leg["ground"].x > 0 else -1.0
		if not leg["front"]:
			return None
		out = Vector((side * 0.45, -0.75, -0.5))  # elbows down and out
		if clip == "Startle":
			w = ease(max(0.0, min(1.0, spline(f, [(0, 0), (6, 0), (16, 1), (31, 1), (41, 0), (48, 0)]))))
			if w == 0:
				return None
			beat = math.sin(TAU * (f - 15) / 18 + (0.6 if side > 0 else 2.4)) * w
			F = self.on(P, "Chest", (side * (3.5 + 0.25 * beat), 3.5 + 0.5 * beat, 3.0))
			F = self.stance(P, leg)[0].lerp(F, w) + Vector((side * 0.5, 0.5, 0)) * math.sin(math.pi * w)
			self.hold[key] = (leg["pole"].lerp(out, w).normalized(), smoothstep(0.1, 0.6, w), -45 * w, 0)
			return F, 0.0
		if clip == "Struggle":
			a = TAU * (t + (0.0 if side < 0 else 0.5))
			F = self.on(P, "Chest", (side * (2.6 + 0.4 * math.cos(a)), 3.4 + 0.7 * math.sin(a), 2.5 + 0.8 * math.cos(a)))
			F.z = max(F.z, 1.3)
			self.hold[key] = (out.normalized(), 1.0, -40, 0)
			return F, 0.0
		if clip == "Graze" and side > 0:
			u = (2 * t) % 1.0  # reach out, rake in, up to the mouth, hold there, back down
			w = ease(max(0.0, min(1.0, spline(u, [(0, 0), (0.27, 0), (0.58, 1), (0.76, 1), (1.0, 0)]))))
			reach = spline(u, [(0, 0.4), (0.1, 1), (0.28, 0), (0.6, 0), (1.0, 0.4)])
			ground = Vector((1.45, 3.1 + 1.0 * reach, 1.84 + 0.2 * math.sin(math.pi * min(1, u / 0.1)) * (u < 0.1)))
			F = ground.lerp(self.on(P, "Head", from_head((0.85, 1.95, -1.4))), w)
			self.hold[key] = (Vector((0.6, -0.6, -0.4)).normalized(), 0.15 + 0.85 * w, -30, 65 * w)
			return F, 0.0
		return None

	def pose(self, clip, f):
		self.hold = {}
		return super().pose(clip, f)

	def solve_leg(self, basis, P, leg, F, theta):
		"""hold: arm -> (where the elbow points, how much the hand follows the forearm, degrees the claws are stretched out,
		degrees they are turned inwards)."""
		pole, relax, claws, turn = self.hold.get(leg["key"], (leg["pole"], 0.0, 0.0, 0.0))
		super().solve_leg(basis, P, dict(leg, pole=pole), F, theta)
		if relax > 0:
			ho = leg["ho"]
			q = basis[ho].to_quaternion().slerp(self.rig.basis(ho, Rx(claws) @ Rz(turn)).to_quaternion(), relax)
			basis[ho] = q.to_matrix().to_4x4()
			P[ho] = self.rig.frame0(P, ho) @ basis[ho]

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
		return super().export_all()

	# -- pictures --
	ACTION = (("Startle", (6, 11, 18, 27, 38), "q"), ("Flee", (0, 4, 8, 12, 16), "side"), ("Struggle", (0, 7, 13, 20, 26), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def view(self, name):
		cam = super().view(name)
		if self.tall:  # room to stand up
			cam.data.lens *= 0.72
			cam.location.z += 1.2
		return cam

	tall = False

	def load(self, path, loc, yaw):
		if yaw:  # the lineup: all four in the frame
			loc = (loc[0] * 0.96 - 1.6, *loc[1:])
		return super().load(path, loc, yaw)

	def sheet(self, shots, w, h, cols, out, poser):
		self.tall = any(c in ("Startle", "Struggle") for _, c, _ in shots)
		super().sheet(shots, w, h, cols, out, poser)


if __name__ == "__main__":
	main(Megatherium)
