"""Farmerville woolly mammoth generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/woolly_mammoth.py --preview     # options in gem_common.py

Mammuthus primigenius, an adult bull with its winter coat.

Size: 10.7 studs at the hump, 12.4 to the top of the dome, 15.4 long and 7.1 wide with the tusks (player: 5.2).
Shares of the shoulder height, after museum models and mounted skeletons: top of the head 1.15, dip behind it 0.96,
hips 0.81, belly 0.38, eye 0.88, ear 0.19 high, tusks 1.0 along the curve; the dome is 0.96 as wide as the cheeks.
Head: one high dome that runs straight down into the root of the trunk; tusks out of sheaths beside the trunk; the tip of
the trunk has a long upper finger and a broad lower lobe; four nails on a forefoot, three on a hind foot.
Clips: Idle, Walk, Run, Graze (trunk to mouth), Startle (rears), Flee, Struggle, Exhausted, Squint. It never gallops:
Run and Flee keep the footfalls of the walk, at the speeds the script prints.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # first: it brings bmesh and mathutils
import bmesh
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import jpeg_images  # noqa: E402
from elephant import Elephant, curve, line_dist, sd_polygon, smax, smooth_path  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from megatherium import Megatherium, horn, outward, path  # noqa: E402
from skin_detail import along as laid, fbm, noise  # noqa: E402
from steady_legs import SteadyLegs  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, seg_t, smin, smoothstep, spline, unit)

# (y, z); both joints bend forward: the wrist and the low, human-like knee.
FRONT = dict(x=1.55, top=(1.3, 7.4), joint=(1.66, 4.05), foot=(1.6, 0.95), ground=1.66)
BACK = dict(x=1.5, top=(-3.6, 6.3), joint=(-3.3, 3.65), foot=(-3.68, 0.95), ground=-3.62)

# The body along y: top line, belly line, half width.
TORSO = [(-5.1, 6.7, 5.6, 0.7), (-4.9, 7.3, 5.0, 1.3), (-4.45, 8.0, 4.5, 1.8), (-3.6, 8.72, 4.2, 2.14), (-2.5, 9.35, 4.0, 2.36), (-1.4, 9.95, 3.95, 2.45),
	(-0.5, 10.5, 4.05, 2.42), (0.3, 10.74, 4.2, 2.28), (1.0, 10.45, 4.5, 2.05), (1.8, 9.6, 5.1, 1.65), (2.7, 8.9, 6.0, 1.2)]

TRUNK = [(4.35, 8.9), (5.0, 7.95), (5.4, 6.8), (5.52, 5.4), (5.42, 4.0), (5.32, 2.75), (5.46, 1.72), (5.92, 1.02), (6.35, 0.86)]
TRUNK_R = [0.98, 0.95, 0.82, 0.68, 0.56, 0.46, 0.4, 0.35, 0.32]
TRUNK_S = (0.18, 0.39, 0.6, 0.81, 1.0)  # where Trunk1 to Trunk4 start and end
TIP = TRUNK[-1]
FINGER = (TIP[0] + 0.64, TIP[1] + 0.25)  # the end of the long upper finger; below it a broad lobe
TAIL = [(-4.7, 7.5), (-5.3, 7.15), (-5.62, 6.35), (-5.68, 5.45), (-5.68, 4.6)]
TAIL_R = [0.36, 0.25, 0.18, 0.14, 0.09]
TAIL_S = (0.0, 0.36, 0.68, 1.0)
# Out of the sheaths close together, down and outwards, then forward and up, and the tips turn in towards each other.
SHEATH = ((0.62, 4.65, 8.2), (1.08, 5.28, 6.55))
TUSK = [(0.86, 4.98, 7.35), (1.08, 5.3, 6.5), (1.46, 5.78, 5.6), (2.02, 6.62, 4.95), (2.62, 7.72, 4.98), (3.1, 8.66, 5.8), (3.28, 9.12, 7.1), (3.1, 9.05, 8.45), (2.6, 8.6, 9.5), (1.9, 7.95, 10.05)]
TUSK_R = [0.37, 0.375, 0.375, 0.37, 0.355, 0.33, 0.29, 0.235, 0.165, 0.06]

# An ear lies in its own plane: a runs back and outwards from the head, b upwards.
EAR_AT = (1.42, 3.3, 9.2)
EAR_OUT = 34  # degrees it stands out from the head
EAR_SHAPE = [(-0.3, 0.45), (0.05, 0.78), (0.45, 0.88), (0.86, 0.74), (1.1, 0.36), (1.12, -0.1), (1.0, -0.55), (0.76, -0.95), (0.44, -1.16), (0.17, -0.9), (-0.03, -0.52), (-0.3, -0.3)]

NAILS = {"F": (-57, -19, 19, 57), "B": (-42, 0, 42)}  # where the toenails stand on a foot, in degrees from straight ahead
NAIL_WIDE, NAIL_HIGH = 15.5, 0.46  # half the width of one (degrees) and its height

# The mouth: the jaw turns about HINGE; closed, the lips meet along a line that falls forwards.
HINGE = np.array((0, 3.5, 7.12))
LIP_FALL = 0.45
GAPE = 26  # degrees the mouth is modelled open; skin folds it shut

TUSKS, TONGUE, TOOTH, NAIL = 4, 5, 6, 7  # vertex kinds after those of zone6_common


def lip_z(P):
	return HINGE[2] - LIP_FALL * (P[:, 1] - HINGE[1])


def swing(P, deg):
	"""Turns points about the hinge of the jaw; + shuts."""
	return (P - HINGE) @ rot_x(deg).T + HINGE


def give(P):
	"""How much the skin round the lower jaw goes with it: all of it in front of the hinge."""
	return smoothstep(HINGE[1] - 0.9, HINGE[1], P[:, 1])


def fold(P, w, deg):
	return P + w[:, None] * (swing(P, deg) - P)


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-1.0 - y) / 2.2, 0, 1)
	wc = np.clip((y + 0.9) / 1.8, 0, 1)
	total = np.maximum(wh + wc, 1)
	return {"Hips": wh / total, "Chest": wc / total, "Spine": 1 - (wh + wc) / total}


class WoollyMammoth(SteadyLegs, GemAnimal):
	SPECIES = "WoollyMammoth"
	VARIANTS = ["Brown", "Ginger", "Dark", "Blond"]
	CLIPS = {"Idle": 72, "Walk": 52, "Run": 24, "Graze": 120, "Startle": 40, "Flee": 19, "Struggle": 32, "Exhausted": 72}
	# Hind foot, then the front foot of the same side, then the other side: in the Walk one foot at a time.
	GAITS = {
		"Walk": dict(duty=0.77, exc=3.7, lift=(0.24, 0.22), flex=(9, 9), off=(7, 11), land=2, swing=(0.22, 0.1), hike=(0.24, 0.1),
			phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.57, exc=4.1, lift=(0.28, 0.24), flex=(10, 8), off=(9, 11), land=3, swing=(0.27, 0.16), hike=(0.28, 0.2),
			phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Flee": dict(duty=0.52, exc=4.6, lift=(0.34, 0.3), flex=(12, 10), off=(10, 12), land=3, swing=(0.29, 0.18), hike=(0.3, 0.23),
			phase={"BL": 0.0, "FL": 0.2, "BR": 0.5, "FR": 0.7}),
	}
	VOXEL = 0.062
	TRIS = 3350
	MAX_TRIS = 14000  # with the hair
	MAX_KB = 6144
	TEX_RES = 2048
	LO, HI = (-3.0, -6.2, -0.1), (3.0, 7.2, 13.0)
	SIZE = ((6.6, 7.4), (14.2, 15.8), (12.1, 12.9))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.84, -0.84, 0.4, 1.2
	ROLL_TOE = 0.98
	START_AIR = 0
	SNOUT_Y, SNOUT_MAX = 6.2, 0.3
	# The opening between the lids, seen along the gaze, in eye radii: to the front corner, to the back one, up and down; how
	# far the front corner hangs (degrees), and how high the rim of skin stands (times the ball).
	ALMOND, SLANT, RIM = (1.02, 0.94, 0.62, 0.52), 12, 1.17
	IRIS = 38
	SQUINT_COVER = (0.35, 0.72)
	EYE = dict(r=0.19, sink=0.8, origin=(0.05, 4.5, 9.45), aim=(0.97, 0.22, 0.04), gaze=(0.93, 0.36, 0.0))
	LID = dict(open=40, low=-42, close=43, low_close=14, angry=12)
	LID_KIT = dict(cover=0.44, rise=0.30, angry=12, thick=(1.12, 1.06), strip=0.6, margin=10)
	NECK = dict(at=(0, 2.7, 8.6), axis=(0, 0.97, 0.12), reach=3.4)
	HEAD_LOOK = (0, 0.2, -0.6, 6.2)

	eye_plane, eye_rim, eye_rims = Megatherium.eye_plane, Megatherium.eye_rim, Megatherium.eye_rims
	cull, cluster = staticmethod(Megatherium.cull), staticmethod(Megatherium.cluster)
	along, trunk_w, pack = Elephant.along, Elephant.trunk_w, Elephant.pack

	def __init__(self, voxel_scale=1.0):
		pts, rad, S = smooth_path(TRUNK, TRUNK_R, 52)
		# Soft folds round the trunk; they also keep rings of vertices there for it to curl with.
		self.trunk = pts, rad + 0.03 * np.sin(TAU * (S * 13 + 0.5 * np.sin(S * 9))) * smoothstep(0.16, 0.3, S) * smoothstep(1.0, 0.9, S), S
		self.tail = smooth_path(TAIL, TAIL_R, 20)
		self.tusk = self.even(path([(*p, r) for p, r in zip(TUSK, TUSK_R)], 400), 48)
		self.outline = np.array([[spline(q, [(i, p[k]) for i, p in enumerate(EAR_SHAPE)], period=len(EAR_SHAPE)) for k in (0, 1)] for q in np.linspace(0, len(EAR_SHAPE), 48, endpoint=False)])
		self.hem = curve([(a * 0.9, b * 0.9) for a, b in EAR_SHAPE[1:9]], 30)
		y = np.linspace(TORSO[0][0], TORSO[-1][0], 160)
		self.torso = y, *[np.array([spline(q, [(p[0], p[k]) for p in TORSO]) for q in y]) for k in (1, 2, 3)]
		super().__init__(voxel_scale)

	# -- anatomy --
	def bones(self):
		def at(line, s):
			return tuple(float(np.interp(s, line[2], line[0][:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 1.2, 0), None),
			"Hips": ((0, -3.6, 6.6), (0, -1.5, 7.2), "Root"),
			"Spine": ((0, -1.5, 7.2), (0, 0.2, 7.7), "Hips"),
			"Chest": ((0, 0.2, 7.7), (0, 1.8, 8.3), "Spine"),
			"Neck": ((0, 1.8, 8.3), (0, 3.2, 8.9), "Chest"),
			"Head": ((0, 3.2, 8.9), (0, 4.8, 9.1), "Neck"),
			"Jaw": (tuple(HINGE), (0, 4.6, 6.35), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(self.ear_point(sx, 0.0, 0.0)), tuple(self.ear_point(sx, 0.9, 0.0)), "Head")
		for i in range(4):
			B[f"Trunk{i + 1}"] = (at(self.trunk, TRUNK_S[i]), at(self.trunk, TRUNK_S[i + 1]), f"Trunk{i}" if i else "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (at(self.tail, TAIL_S[i]), at(self.tail, TAIL_S[i + 1]), f"Tail{i}" if i else "Hips")
		return B

	@staticmethod
	def ear_axes(sx):
		c, s = math.cos(math.radians(EAR_OUT)), math.sin(math.radians(EAR_OUT))
		return np.array([sx * s, -c, 0]), np.array([sx * c, s, 0])  # back and outwards, out through the ear's face

	@staticmethod
	def ear_bend(a, b):
		"""A shallow dish that lies close to the head at its back rim."""
		return 0.1 * smoothstep(0.1, 0.6, a) - 0.16 * np.maximum(a - 0.45, 0) ** 2 + 0.07 * np.sin(2.4 * b) + 0.09 * np.sin(5 * a + 2 * b) * smoothstep(0.2, 0.5, a) * smoothstep(0.4, -0.3, b)

	def ear_point(self, sx, a, b):
		o, n = self.ear_axes(sx)
		return np.array(EAR_AT) * (sx, 1, 1) + a * o + self.ear_bend(a, b) * n + np.array([0, 0, b])

	def ear_ab(self, P, sx):
		"""Along the ear, up it, and out of its face."""
		o, n = self.ear_axes(sx)
		q = P - np.array(EAR_AT) * (sx, 1, 1)
		a = q @ o
		return a, q[:, 2], q @ n - self.ear_bend(a, q[:, 2])

	def sd_ear(self, P, sx):
		a, b, h = self.ear_ab(P, sx)
		q = np.stack([a, b], 1)
		r = 0.085
		e = sd_polygon(q, self.outline)
		t = np.abs(h) - 0.1 + r
		e = np.maximum(e + r, 0)
		flat = np.sqrt(e * e + np.maximum(t, 0) ** 2) + np.minimum(np.maximum(t, e - 1e-9), 0) - r
		u, s = line_dist(q, self.hem)  # a rolled rim
		roll = np.sqrt(u * u + (h - 0.13) ** 2) - (0.05 + 0.13 * np.sin(math.pi * np.clip(s, 0.02, 0.98)) ** 0.7 * (1 - 0.35 * smoothstep(0.5, 0.9, s)))
		return smin(flat, roll, 0.07)

	def sd_torso(self, P):
		def ring(y):
			Y, top, low, wid = self.torso
			y = np.clip(y, Y[0], Y[-1])
			t, b, w = np.interp(y, Y, top), np.interp(y, Y, low), np.interp(y, Y, wid)
			h = (t - b) / 2
			q = (P[:, 2] - (t + b) / 2) / h
			w = w * (1 - 0.15 * np.clip(q, -1, 1.3) - 0.12 * np.clip(q, 0, 1.3) ** 2)  # heavy below, narrow over the spine
			u = np.abs(P[:, 0]) / w
			k0 = np.sqrt(u * u + q * q)
			return k0 * (k0 - 1) / np.maximum(np.sqrt((u / w) ** 2 + (q / h) ** 2), 1e-9)
		y = P[:, 1]
		d = ring(y)
		g = (ring(y + 0.05) - ring(y - 0.05)) / 0.1
		d = d / np.sqrt(1 + g * g)
		out = np.maximum(np.maximum(self.torso[0][0] - y, y - self.torso[0][-1]), 0)
		return np.where(out > 0, np.sqrt(np.maximum(d, 0) ** 2 + out ** 2), d)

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
			add("blade" + s, ell((sx * 1.2, 1.0, 7.9), (0.95, 1.2, 2.0), rot_x(-10)), 0.5, torso_w, "torso", 0.2)
			add("hip" + s, ell((sx * 1.05, -3.6, 7.3), (0.98, 1.15, 1.25), rot_x(14)), 0.5, torso_w, "torso", 0.2)
		na, nb = (0, 1.6, 8.45), (0, 3.4, 8.85)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.6, 0, 1)
			wh = np.clip((t - 0.55) / 0.45, 0, 1) * 0.8
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 1.42, 1.08), 0.6, neck_w, "neck")
		add("throat", cone((0, 2.0, 7.3), (0, 3.5, 7.75), 1.3, 0.85), 0.5, neck_w, "neck")
		add("nape", cone((0, 1.9, 8.75), (0, 2.95, 9.95), 1.2, 1.25), 0.6, lambda P: (lambda t: {"Neck": 1 - t, "Head": t})(smoothstep(2.0, 2.9, P[:, 1])), "neck")
		self.head_parts(add, ell, cone)

		def tail_w(P):
			s = self.along(self.tail, P)
			c = [smoothstep(b - 0.1, b + 0.1, s) for b in TAIL_S[1:3]]
			wh = np.clip(1 - s / 0.15, 0, 1)
			return {"Hips": wh, "Tail1": np.maximum(1 - c[0] - wh, 0), "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, *self.tail[:2])[0], 0.3, tail_w, "tail")
		self.leg_parts(add, ell, cone)
		# Every part is only worked out near itself.
		ax = [np.arange(lo, hi + 0.35, 0.35) for lo, hi in zip(self.LO, self.HI)]
		G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
		for p in out:
			near = G[p.sdf(G) < 1.4]
			p.sdf = self.cull(p.sdf, near.min(0) - 0.35, near.max(0) + 0.35)
		return out

	def head_parts(self, add, ell, cone):
		"""Tall, narrow and short from front to back: a high domed crown over a hollow forehead, brows and cheekbones round
		the eyes, deep tusk sheaths side by side, and the trunk between them."""
		head = const_w(Head=1)
		add("crown", ell((0, 3.48, 10.8), (1.48, 1.42, 1.56), rot_x(14)), 0.5, head, "head")
		add("skull", ell((0, 3.7, 9.6), (1.5, 1.35, 1.5)), 0.45, head, "head")
		add("forehead", cone((0, 4.0, 10.4), (0, 4.42, 8.9), 0.9, 0.96), 0.45, head, "head")
		add("face", ell((0, 4.3, 8.7), (1.14, 0.98, 1.5), rot_x(18)), 0.4, head, "head")
		for s, sx in SIDES.items():
			add("jowl" + s, ell((sx * 0.8, 3.72, 7.95), (0.7, 1.0, 1.25)), 0.4, head, "head")
			add("cheekbone" + s, cone((sx * 1.3, 3.75, 8.8), (sx * 1.08, 4.75, 8.62), 0.3, 0.3), 0.3, head, "head")
			add("brow" + s, cone((sx * 1.28, 4.05, 9.98), (sx * 1.0, 4.75, 9.92), 0.2, 0.2), 0.3, head, "head")
			(ax, ay, az), (bx, by, bz) = SHEATH
			add("sheath" + s, cone((sx * ax, ay, az), (sx * bx, by, bz), 0.58, 0.47), 0.25, head, "head")
		add("cheeks", lambda P: sd_roundcone(P / (1.35, 1, 1), (0, 3.6, 7.52), (0, 4.75, 7.02), 0.64, 0.64), 0.25, head, "head")
		add("trunk", lambda P: sd_polyline(P, *self.trunk[:2])[0], 0.4, self.trunk_w, "trunk")
		tip = const_w(Trunk4=1)
		add("fingerU", cone((0, TIP[0], TIP[1] + 0.15), (0, *FINGER), 0.2, 0.13), 0.12, tip, "trunk")
		add("fingerL", lambda P: sd_ellipsoid(P, (0, TIP[0] + 0.14, TIP[1] - 0.18), (0.38, 0.36, 0.17), rot_x(-4)), 0.12, tip, "trunk")
		add("lip", cone((0, 3.5, 6.95), (0, 4.5, 6.4), 0.58, 0.27), 0.25, head, "jaw", 0.03)
		for s, sx in SIDES.items():
			ear = (lambda s, sx: lambda P: (lambda w: {"Ear" + s: w, "Head": 1 - w})(smoothstep(0.0, 0.35, self.ear_ab(P, sx)[0])))(s, sx)
			add("ear" + s, (lambda sx: lambda P: self.sd_ear(P, sx))(sx), 0.1, ear, "ear", 0.05)

	def leg_parts(self, add, ell, cone):
		for fb, L, par, r in (("F", FRONT, "Chest", (1.05, 0.86, 0.72)), ("B", BACK, "Hips", (1.28, 0.88, 0.7))):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				a, b, c = (x * 0.94, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				lower_w = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25)
				if fb == "F":  # the elbow stands out behind, the wrist is a broad knob in front
					add("elbow" + s, ell((x, 0.72, 5.6), (0.62, 0.66, 0.8)), 0.4, upper_w, "leg", 0.2)
				else:  # the thigh is a broad slab, the heel bone shows behind
					add("thigh" + s, ell((x * 0.98, -3.5, 5.6), (0.98, 1.38, 1.9), rot_x(8)), 0.4, upper_w, "leg", 0.2)
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.4, upper_w, "leg", 0.2)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.15, lower_w, "leg")
				add("knob" + fb + s, ell((x, L["joint"][0] + 0.14, L["joint"][1]), (0.7, 0.7, 0.66)) if fb == "F" else ell((x, -4.0, 1.7), (0.48, 0.5, 0.68)), 0.3, lower_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(1.15, 0.7, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, cone((x, g - 0.02, 0.95), (x, g + 0.05, 0.32), 0.74, 0.95 if fb == "F" else 0.9), 0.2, w, "foot")

	def extras(self):
		"""What is too fine for the field, drawn by hand: (kind, bone weights, vertices, faces)."""
		out = []
		V = np.array([(0, y, HINGE[2] - LIP_FALL * (y - HINGE[1]) - 0.15) for y in (3.7, 4.05, 4.42)])
		out.append((TONGUE, {"Jaw": 1.0}, *horn([tuple(p) for p in V], 0.17, 0.08, sides=8, rings=6, flat=0.5)))
		for sx in (-1, 1):
			V, F = self.tube(self.tusk * (sx, 1, 1, 1))
			out.append((TUSKS, {"Head": 1.0}, V, F))
			for up in (True, False):  # one broad ridged grinding tooth in each half of each jaw
				a = 0.15 if up else -0.13
				c = np.array([(sx * (0.21 + dx), y, HINGE[2] - LIP_FALL * (y - HINGE[1]) + z) for z, k in ((a, 1.0), (0.012 if up else 0.0, 0.8))
					for dx, y in ((-0.07 * k, 3.78), (0.07 * k, 3.78), (0.06 * k, 4.18), (-0.07 * k, 4.18))])
				V, F = outward(c, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
				out.append((TOOTH, {"Head" if up else "Jaw": 1.0}, V, F))
			for fb, L in (("F", FRONT), ("B", BACK)):
				for a in NAILS[fb]:
					out.append((NAIL, {f"Leg{fb}{'R' if sx > 0 else 'L'}_Hoof": 1.0}, *self.nail(sx * L["x"], L["ground"], a)))
		return out

	def nail(self, x, g, deg):
		"""A broad toenail on the foot round (x, g): domed, its sides and its root sunk in the skin, thick at the worn edge."""
		U, H = np.linspace(-1, 1, 5), (0.02, 0.0, 0.45, 0.82, 1.0)
		V = []
		for j, h in enumerate(H):
			for u in U:
				q = math.radians(deg + NAIL_WIDE * u * (1 - 0.14 * h * h))
				d = np.array((math.sin(q), math.cos(q), 0))
				z = 0.03 + (NAIL_HIGH - 0.03) * h * (1 - 0.4 * abs(u) ** 2.5)
				reach = np.array((x, g, z)) + np.linspace(0.5, 1.3, 161)[:, None] * d
				skin = reach[int(np.argmax(self.shut_sdf(reach) > 0))]
				V.append(skin + d * ((0.075 - 0.03 * h) * (1 - abs(u) ** 4) - 0.07 * max(abs(u) ** 5, h ** 6) - 0.12 * (j == 0)))
		F = [(5 * j + i, 5 * j + i + 1, 5 * j + i + 6, 5 * j + i + 5) for j in range(4) for i in range(4)]
		V = np.array(V)
		a, b, c = V[F[9][0]], V[F[9][1]], V[F[9][2]]
		if np.cross(b - a, c - a) @ (V[12] - (x, g, V[12][2])) < 0:
			F = [f[::-1] for f in F]
		return V, F

	@staticmethod
	def even(C, n):
		"""n points evenly along a line of points, with the last kinks of its course ironed out."""
		for _ in range(600):
			C[1:-1] = 0.5 * C[1:-1] + 0.25 * (C[:-2] + C[2:])
		s = np.concatenate([[0], np.cumsum(_len(np.diff(C[:, :3], axis=0)))])
		return np.stack([np.interp(np.linspace(0, s[-1], n), s, C[:, i]) for i in range(C.shape[1])], 1)

	@staticmethod
	def tube(C, sides=10, rings=24):
		"""A tusk along C (xyz and radius), closed to a blunt tip."""
		s = np.concatenate([[0], np.cumsum(_len(np.diff(C[:, :3], axis=0)))])
		at = np.linspace(0, s[-1], rings)
		C = np.stack([np.interp(at, s, C[:, i]) for i in range(4)], 1)
		T = np.gradient(C[:, :3], axis=0)
		T /= _len(T)[:, None]
		a = unit(np.cross(T[0], (1.0, 0, 0)))
		V, F = [], []
		for c, d in zip(C, T):  # the ring is carried along without a twist
			a = unit(a - (a @ d) * d)
			b = np.cross(d, a)
			V += [c[:3] + c[3] * (math.cos(q) * a + math.sin(q) * b) for q in np.arange(sides) * TAU / sides]
		n = rings * sides
		V += [C[0, :3], C[-1, :3] + T[-1] * C[-1, 3] * 0.9]
		for i in range(rings - 1):
			F += [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for j in range(sides)]
		for j in range(sides):
			F += [(n, (j + 1) % sides, j), (n + 1, n - sides + j, n - sides + (j + 1) % sides)]
		return outward(np.array(V), F)

	# -- the mouth: modelled GAPE degrees open so that it has lips and an inside, folded shut by rasterize --
	def upper(self, P):
		"""Everything but the lower jaw, with the hollows of the head pressed in."""
		d = None
		for p in self.PARTS:
			if p.region != "jaw":
				v = p.sdf(P)
				d = v if d is None else smin(d, v, p.k)
		near = P[:, 1] > 3.0
		if near.any():
			q = P[near] * (1, 1, 1)
			q[:, 0] = np.abs(q[:, 0])
			v = d[near]
			v = smax(v, -sd_ellipsoid(q, (1.78, 4.1, 10.45), (0.34, 0.6, 0.45)), 0.4)  # temples
			v = smax(v, -sd_ellipsoid(q, (1.56, 4.68, 9.44), (0.27, 0.36, 0.22)), 0.2)  # eye sockets
			v = smax(v, -sd_ellipsoid(q, (0.11, TIP[0] + 0.33, TIP[1] + 0.0), (0.06, 0.16, 0.08)), 0.05)  # nostrils between the fingers
			d[near] = v
		return d

	def lower(self, P):
		"""The lower jaw, shut."""
		d = next(p for p in self.PARTS if p.region == "jaw").sdf(P)
		return smax(d, P[:, 2] - lip_z(P), 0.08)

	@staticmethod
	def room(P, high, wide):
		"""The hollow of the mouth on one side of the line of the lips."""
		h = P[:, 2] - lip_z(P)
		q = np.stack([P[:, 0], P[:, 1] - 4.06, h - high / 2], 1)
		half = np.array((wide, 0.42, abs(high) / 2 + 0.06))
		e = np.abs(q) - half + 0.1
		return _len(np.maximum(e, 0)) + np.minimum(e.max(1), 0) - 0.1

	def shut_sdf(self, P):
		return np.maximum(smin(self.upper(P), self.lower(P), 0.12), -P[:, 2])

	@staticmethod
	def near_jaw(P):
		return (np.abs(P[:, 0]) < 1.0) & (P[:, 1] > HINGE[1] - 0.9) & (P[:, 1] < 5.2) & (P[:, 2] < 7.6) & (P[:, 2] > 4.2)

	def halves(self, P):
		"""Distances to the head over the mouth and to the lowered jaw."""
		Q = fold(P, give(P), GAPE)
		front = P[:, 1] > HINGE[1]
		up, low = self.upper(P), self.lower(Q)
		up = np.where(front, np.maximum(up, -self.room(P, 0.24, 0.29)), up)
		low = np.where(front, np.maximum(low, -self.room(Q, -0.2, 0.28)), low)
		return up, low

	def sdf(self, P):
		d = np.empty(len(P))
		m = self.near_jaw(P)
		if (~m).any():
			d[~m] = self.shut_sdf(P[~m])
		if m.any():
			up, low = self.halves(P[m])
			k = 0.02 + 0.1 * smoothstep(HINGE[1], HINGE[1] - 0.5, P[m, 1])
			h = np.maximum(k - np.abs(up - low), 0) / k
			d[m] = np.minimum(up, low) - h * h * k * 0.25
		return np.maximum(d, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the jaw."""
		w = np.zeros(len(P))
		m = self.near_jaw(P)
		if m.any():
			up, low = self.halves(P[m])
			front = P[m, 1] > HINGE[1]
			w[m] = np.where(front, low < up, give(P[m]) * smoothstep(-0.25, 0.1, up - low))
		return w

	def shut(self, P, w):
		return fold(P, w, GAPE + 5)

	def shut_regions(self, P):
		return super().regions(P)

	def regions(self, P):
		return super().regions(self.shut(P, (self.jaw_w(P) > 0.5).astype(float)))

	def normal(self, P):
		g = np.stack([self.shut_sdf(P + e) - self.shut_sdf(P - e) for e in np.eye(3) * 0.03], 1)
		return g / np.maximum(_len(g), 1e-6)[:, None]

	def setup_lid_kit(self):
		"""The lids rest under the rim round the opening."""
		def under(P):
			_, _, d, rho = self.eye_plane(P, self.eyes["R" if P[0, 0] > 0 else "L"])
			return np.where((rho > 1) | (d < 0), -1.0, 1.0)
		if getattr(self, "kit", None) is None:
			self.sdf = under
			try:
				super().setup_lid_kit()
			finally:
				del self.sdf

	# -- mesh --
	def build_mesh(self):
		"""As in zone6_common, with more triangles kept in the face and the trunk, and the extras."""
		verts, quads = Z.surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = Z.laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		x, y, z = verts.T
		reg = self.regions(verts)
		eyes = np.max([smoothstep(4.5, 3.2, _len(verts - e["c"]) / e["r"]) for e in self.eyes.values()], 0)
		face = np.isin(reg, ["head"]) * smoothstep(3.7, 4.4, y) * smoothstep(11.4, 10.6, z)
		mouth = self.near_jaw(verts) & (y > HINGE[1]) & (np.abs(x) < 0.6) & (z < 7.2) & (y < 4.8)
		collar = np.max([smoothstep(0.75, 0.55, _len(verts - np.array(SHEATH[1]) * (sx, 1, 1))) for sx in (-1, 1)], 0)
		tip = (reg == "trunk") * smoothstep(TIP[0] - 0.35, TIP[0] - 0.1, y) * (z < 2)
		keep = np.max([0.72 * face, 0.75 * (reg == "head") * smoothstep(11.2, 11.6, z), 0.97 * eyes, 0.93 * mouth, 1.0 * tip, 0.72 * (reg == "trunk"), 0.86 * (reg == "ear"), 0.95 * collar, 0.3 * (reg == "foot")], 0)
		group = ob.vertex_groups.new(name="keep")
		for i, w in enumerate(np.round(1 - keep, 2)):
			group.add([i], float(w), "REPLACE")
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.vertex_group, mod.vertex_group_factor = "keep", 1.0
		mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = True, "X", True
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		self.even_out(me2)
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
			n = join(swing(v, -GAPE) if below else v, f, [k] * len(v), "", float(below))
			self.extra.append((n, len(v), w))
		self.kind, self.side, self.jaw = np.array(kind), np.array(side), np.array(self.jaw)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def even_out(self, me):
		"""Turns the edges of the needle-thin and folded triangles the decimation leaves: they would show as dark lines."""
		bm = bmesh.new()
		bm.from_mesh(me)

		def bad():
			N = Elephant.outward(self, np.array([f.calc_center_median()[:] for f in bm.faces]))
			bm.normal_update()
			return [f for f, n in zip(bm.faces, N) if f.normal.dot(Vector(n)) < 0.3 or max(e.calc_length() for e in f.edges) ** 2 > 22 * max(f.calc_area(), 1e-9)]
		first = len(bad())
		for _ in range(8):
			faces = bad()
			if not faces:
				break
			edges = {e for f in faces for e in f.edges}
			bmesh.ops.beautify_fill(bm, faces=list({f for e in edges for f in e.link_faces}), edges=list(edges), use_restrict_tag=False, method="AREA")
			verts = [v for v in {v for f in bad() for v in f.verts} if v.co.z > 0.05]
			for v in verts:
				v.co = 0.6 * v.co + 0.4 * sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
			if verts:
				P = np.array([v.co[:] for v in verts])
				for _ in range(3):  # back onto the skin
					P = P - self.sdf(P)[:, None] * Elephant.outward(self, P)
				for v, q in zip(verts, P):
					v.co = q
		print(f"triangles evened out: {first} poor ones, {len(bad())} left")
		bm.to_mesh(me)
		bm.free()

	UV_DETAIL = {"head": 2.6, "trunk": 1.8, "jaw": 1.5, "ear": 2.0, "foot": 1.6, "leg": 0.58, "torso": 0.48, "neck": 0.58, "tail": 0.5}

	def unwrap(self, ob):
		"""Part by part, so that no island folds over itself, each part with its own share of the texture."""
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		mid = np.array([p.center[:] for p in me.polygons])
		kind = np.array([self.kind[p.vertices[0]] for p in me.polygons])
		reg = self.regions(mid)
		names = list(self.UV_DETAIL)
		group = np.where(kind == Z.BODY, 20 + 2 * np.array([names.index(r) for r in reg]) + (mid[:, 0] > 0), 2 * kind + (mid[:, 0] > 0))
		group = np.where((kind == Z.BODY) & (reg == "ear"), group + 40 * (self.face_out(mid, np.array([p.normal[:] for p in me.polygons])) > 0), group)
		me.uv_layers.new(name="UVMap")
		detail = {Z.EYE: 3.2, Z.LID_UP: 2.0, Z.LID_LOW: 2.0, TUSKS: 1.2, TONGUE: 1.2, TOOTH: 1.2, NAIL: 1.7}
		for g in np.unique(group):
			mine = np.nonzero(group == g)[0]
			me.polygons.foreach_set("select", group == g)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.context.tool_settings.mesh_select_mode = (False, False, True)
			bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
			# smart_project fills the square with each group: back to one scale for all, times the part's own detail.
			uv = me.uv_layers.active.data
			flat = area = 0
			for i in mine:
				p = me.polygons[i]
				q = np.array([uv[li].uv[:] for li in p.loop_indices])
				flat += 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, 0))))
				area += p.area
			k = math.sqrt(area / flat) * 0.02 * (detail.get(kind[mine[0]]) or self.UV_DETAIL[reg[mine[0]]])
			for i in mine:
				for li in me.polygons[i].loop_indices:
					uv[li].uv = uv[li].uv * k + Vector((3.0 * int(g), 0))  # apart, so no two groups share a corner
		self.pack(me)

	def face_out(self, P, N):
		"""How far normals N turn out of the ear's face."""
		return np.where(P[:, 0] > 0, N @ self.ear_axes(1)[1], N @ self.ear_axes(-1)[1])

	# -- the coat --
	STRIP = 0.76  # the skin's share of the texture's height; the drawn locks lie above it
	TONES, DRAWN = 16, 5  # colours and drawings of locks in that strip: DRAWN rows of TONES
	LOCKS, GAP = 1960, 0.84  # at most so many locks; GAP: how far apart

	def lie(self, P, N, region):
		"""The way the hair hangs: parted along the spine and straight down the sides; from the crown down all round the head;
		along the trunk."""
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		side = np.tanh(1.5 * x)
		n = len(P)
		D = np.stack([0.7 * side, np.full(n, -0.14), np.full(n, -1.0)], 1)
		D[on("leg", "foot")] = (0, -0.1, -1)
		D[on("tail")] = (0, -0.15, -1)
		h = on("head", "jaw", "ear")
		away = np.stack([0.7 * x, 0.55 * (y - 3.2), np.full(n, -0.55 - 0.5)], 1)
		away[:, 1] -= 0.45 * smoothstep(0.9, 1.3, np.abs(x)) * smoothstep(10.5, 9.0, z)  # the cheeks: back a little
		D[h] = away[h]
		t = on("trunk")
		if t.any():
			s = self.along(self.trunk, P[t])
			pts, _, S = self.trunk
			T = np.gradient(pts, axis=0)
			D[t] = np.stack([np.interp(s, S, T[:, i]) for i in range(3)], 1)
		return D / np.maximum(_len(D), 1e-6)[:, None]

	@staticmethod
	def skirt(P):
		"""Where the long hair hangs from: a band along the lower flanks, over the shoulders and thighs, and the chest."""
		y, z = P[:, 1], P[:, 2]
		low = np.interp(y, (-5, -3.6, 0, 1.3, 2.4), (4.6, 4.5, 4.35, 4.9, 6.0))
		return smoothstep(low + 1.9, low + 0.7, z) * smoothstep(low - 0.9, low - 0.3, z)

	def sites(self, P, N):
		"""(chance, length, lie) of a lock of hair at points on the closed skin."""
		region = self.shut_regions(P)
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		nz = N[:, 2]
		L = np.zeros(len(P))
		under = smoothstep(-0.2, -0.75, nz)
		hump = smoothstep(-1.2, 0.2, y) * smoothstep(9.0, 10.0, z)
		flank = smoothstep(8.0, 5.6, z)
		skirt = self.skirt(P)
		L = np.where(on("torso"), 1.4 + 0.3 * hump + 0.7 * flank + 1.1 * skirt - 0.25 * under, L)
		L = np.where(on("neck"), 1.4 + 1.0 * smoothstep(8.4, 7.0, z), L)
		L = np.where(on("leg"), 1.0 + 0.8 * smoothstep(3.6, 5.2, z) + 0.9 * skirt, L)
		L = np.where(on("tail"), 0.85 + 0.75 * smoothstep(5.9, 5.0, z), L)
		# The head: short on the face, long on the crown, the back of the head and down the edge of the jowl.
		crown = smoothstep(10.75, 11.5, z)
		back = smoothstep(4.0, 3.2, y)
		jowl = smoothstep(7.7, 7.0, z) * smoothstep(4.7, 4.2, y)
		L = np.where(on("head"), np.max([0.65 + 0 * z, 1.25 * crown, 1.1 * back, 1.15 * jowl], 0), L)
		s = np.zeros(len(P))
		t = on("trunk")
		if t.any():
			s[t] = self.along(self.trunk, P[t])
		L = np.where(t, (0.75 - 0.3 * s) * (s < 0.9), L)
		ear = on("ear")
		if ear.any():  # a fringe round the rim, and hair all over the back
			rim = np.zeros(len(P))
			for sx in (-1, 1):
				m = ear & (np.sign(x) == sx)
				a, b, _ = self.ear_ab(P[m], sx)
				rim[m] = smoothstep(-0.3, -0.12, sd_polygon(np.stack([a, b], 1), self.outline)) * (a > 0.15)
			out = self.face_out(P, N)
			L = np.where(ear, np.where(out < 0, 0.75, np.maximum(0.8 * rim, 0.42)), L)
		L = np.where(on("foot"), 0.42 * smoothstep(0.62, 0.85, z), L)
		floor = np.where(on("leg"), 0.62, np.where(on("torso", "neck"), 2.25, 0.3))
		L = np.minimum(L, (z - floor) / 0.9)
		chance = (L > 0.2) * 1.0
		# The face and the front of the trunk have short hair, which is painted; the locks thin out towards it.
		face = np.max([smoothstep(4.0, 4.7, y) * smoothstep(10.9, 10.2, z), smoothstep(1.7, 1.2, _len((np.stack([y, z], 1) - (4.7, 9.4)) / (1.0, 0.75)))], 0)
		chance *= np.where(on("head"), 1 - face, np.where(t, smoothstep(0.35, -0.25, N[:, 1]) * smoothstep(0.16, 0.3, s), 1))
		chance *= (np.hypot(x, y - 3.2) > 0.13) | (z < 11.3)  # none on the very top, where the hair parts
		chance *= np.where(ear & (L < 0.5), 0.35, 1)
		chance *= self.shut_sdf(P + N * 0.12) > 0.045  # not deep in a fold
		for e in self.eyes.values():
			chance *= _len((P - e["c"]) @ np.stack([e["s"] / 1.3, e["u"], e["f"]], 1)) > 2.5 * e["r"]
		for sx in (-1, 1):  # clear of the tusks
			chance *= _len(P - np.array(SHEATH[1]) * (sx, 1, 1)) > 0.54
		return chance, np.maximum(L, 0.12), self.lie(P, N, region)

	def rasterize(self, ob, res):
		"""The texels of the open model; then the mouth is folded shut and the hair grown on it."""
		me = ob.data
		for c in me.uv_layers.active.data:
			c.uv = (c.uv[0], c.uv[1] * self.STRIP)
		raster = super().rasterize(ob, res)
		P = self.shut(np.array([v.co[:] for v in me.vertices]), self.jaw)
		me.vertices.foreach_set("co", P.astype(np.float32).ravel())
		me.update()
		self.locks(ob, P)
		return raster

	def locks(self, ob, P0):
		"""Grows the coat as in megatherium.py: locks that hang over the roots of those below them. Each is a ribbon with a
		bend, split half-way into two or three thin tips of uneven length; the light on it is that of the body under it."""
		me = ob.data
		rng = np.random.default_rng(11)
		small = lambda L: smoothstep(0.75, 0.45, L)

		def spaced(P, N):
			"""As sites, but with the room a lock needs in place of its length."""
			chance, L, D = self.sites(P, N)
			body = np.maximum(np.isin(self.shut_regions(P), ["torso", "neck"]), smoothstep(4.2, 5.2, P[:, 2]))
			return chance, (0.46 - 0.055 * body - 0.09 * self.skirt(P)) * (1 - small(L)) + 0.235 * small(L), D
		S = fur_tufts.spread(me, self.kind == Z.BODY, self.LOCKS, spaced, rng, self.GAP)
		P, N = S["P"], S["N"]
		_, L, D = self.sites(P, N)
		n = len(P)
		L = L * rng.uniform(0.72, 1.2, n)
		region = self.shut_regions(P)
		on = lambda *r: np.isin(region, r)
		short = small(L)
		wave = np.stack([noise(P, 0.7, k) - 0.5 for k in (1, 2, 3)], 1)  # neighbours lean the same way
		D = D + 0.22 * wave + rng.normal(0, 0.05, (n, 3))
		top = smoothstep(0.7, 0.2, np.abs(P[:, 0])) * smoothstep(0.25, 0.6, N[:, 2]) * on("torso", "neck")
		side = np.where(np.abs(P[:, 0]) > 0.04, np.sign(P[:, 0]), rng.choice((-1.0, 1.0), n))
		# Along the spine the hair lies backwards, over the roots of the next, and fans out to either side of a clean parting.
		D = mix(D, np.stack([side * (0.2 + 1.8 * np.abs(P[:, 0])), np.full(n, -1.0), np.full(n, -0.3)], 1), top)
		steps = 12
		rise = (0.02 + 0.09 * L * rng.random(n)) * short + (0.04 + 0.13 * rng.random(n) ** 1.5 * np.minimum(L, 1.4)) * (1 - short)  # how far the end stands off
		rise *= (1 - 0.7 * top) * np.where(on("head"), 0.35, 1)
		me.calc_loop_triangles()
		skin = [t.vertices[:] for t in me.loop_triangles if self.kind[t.vertices[0]] == Z.BODY]
		tree = BVHTree.FromPolygons([tuple(q) for q in P0], skin)
		own = []  # how much each lock goes with the jaw
		for q in P:
			c, _, i, _ = tree.find_nearest(Vector(q))
			t = list(skin[i])
			w = 1 / np.maximum(_len(P0[t] - np.array(c)), 1e-4)
			own.append(float(w @ self.jaw[t] / w.sum()))

		def over(p):
			"""Height over the skin: over the coarse mesh where that lies higher than the true shape."""
			d = self.shut_sdf(p)
			for i, q in enumerate(p):
				if d[i] < 0.4:
					c, m, _, _ = tree.find_nearest(Vector(q))
					d[i] = min(d[i], (Vector(q) - c).dot(m))
			return d
		weight = np.where(on("trunk"), 0.1, np.where(short > 0.5, 0.4, 1.0)) * (1 - 0.85 * top)
		hangs = on("torso", "neck", "leg") & (L > 0.9) & (P[:, 2] < 7.5)
		curl, bow = rng.uniform(0, TAU, n), rng.uniform(0.0, 0.16, n)
		p, g = P.copy(), N.copy()
		pts, nrm = [P - (0.045 - 0.025 * short)[:, None] * N], [N]
		for i in range(1, steps + 1):
			k = i / steps
			into = np.sum(D * g, 1)
			d = D - np.where(hangs, np.minimum(into, 0), into)[:, None] * g  # the shag leaves the skin where that turns under
			d = d / np.maximum(_len(d), 0.3)[:, None]
			d = d + np.array((0, 0, -1.0)) * (weight * (0.35 + 0.9 * k))[:, None]
			d /= np.maximum(_len(d), 1e-6)[:, None]
			d = d + np.cross(g, d) * (bow * np.sin(curl + 4.5 * k))[:, None]
			p = p + d * (L / steps)[:, None]
			f, h = over(p), rise * min(1.0, 1.6 * k) ** 0.8
			q = self.normal(p)
			p = p + q * (np.maximum(h - f, 0) - np.maximum(f - h, 0) * np.where(on("trunk", "head"), 0.9, np.clip(1.4 * q[:, 2] + 0.2, 0, 0.9)))[:, None]
			g = q * 0.5 + g * 0.5
			g /= _len(g)[:, None]
			pts.append(p)
			nrm.append(g)
		pts, nrm = np.array(pts), np.array(nrm)  # step, lock, xyz
		pts[..., 2] = np.maximum(pts[..., 2], 0.05)
		wide = ((0.24 + 0.11 * L) * (1 - short) + (0.05 + 0.2 * L) * short) * rng.uniform(0.75, 1.25, n)
		three = (rng.random(n) < 0.3) & (L > 0.8)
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
		pts = pts + nrm * (np.minimum(low1, 0.11 - 0.05 * np.maximum(top, on("head"))) * np.interp(k, (0, 1, 2), (0.3, 1.7, 1.0)) + np.minimum(low2, 0.08 - 0.05 * top) * np.interp(k, (0, 1, 2), (0, 1.1, 1.0)))[..., None]
		at(0, 0 * one)
		for a, b in ((-0.5, -0.5), (rng.uniform(-0.12, 0.12, n), rng.uniform(-0.22, -0.12, n)), (0.5, rng.uniform(0.12, 0.22, n)), (0.5, 0.5)):
			at(split + rng.uniform(-0.5, 0.5, n), np.where(three, b, a) * one, np.where(np.abs(np.where(three, b, a)) < 0.4, 0.07, 0.0))
		tips = rng.uniform(0.72, 1.0, (n, 3))
		tips[J, rng.integers(0, 2, n)] = 1.0
		for i, (a, b) in enumerate(((-0.2, -0.34), (0.22, 0.02), (0.22, 0.34))):
			at(steps * tips[:, i], (np.where(three, b, a) + rng.uniform(-0.2, 0.2, n)) * one)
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
		share = np.clip(wide / 0.6, 0.25, 0.86)  # hairs equally thick on all: a slim lock shows a part of the drawing
		start = 0.07 + (0.86 - share) * rng.random(n)
		tv = self.STRIP + 0.004 + (0.996 - self.STRIP) * (row[:, None] + start[:, None] + share[:, None] * U[..., 1]) / self.DRAWN
		used = [np.unique(F3 if q else F2) for q in three]
		uvd = me.uv_layers.active.data
		polys = [tuple(q.vertices) for q in me.polygons]
		uvs = [tuple(uvd[i].uv) for q in me.polygons for i in q.loop_indices]
		normals = [tuple(c.vector) for c in me.corner_normals]
		verts, m = [], len(P0)
		for i in range(n):
			new_i = {int(j): m + k for k, j in enumerate(used[i])}
			verts += [tuple(V[i, j]) for j in new_i]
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
		count = [len(u) for u in used]
		self.roots = np.concatenate([P0, np.repeat(P, count, 0)])
		self.jaw = np.append(self.jaw, np.repeat(own, count))
		self.kind, self.side = np.append(self.kind, np.zeros(len(verts), int)), np.append(self.side, np.full(len(verts), ""))
		z = np.array(verts)[:, 2]
		tally = ", ".join(f"{r} {(region == r).sum()}" for r in np.unique(region))
		print(f"{self.SPECIES}: {n} locks of hair ({tally}), {4 * n + 2 * three.sum()} triangles, lowest {z.min():.2f}, highest {z.max():.2f}")

	def skin(self, ob, arm):
		"""Each lock moves with the skin at its root; the trunk and the ears move alone; the jaw, tusks, tongue and teeth go to
		their own bones."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		me.vertices.foreach_set("co", co.ravel())
		me.update()
		G = ob.vertex_groups

		def give_to(i, W):
			for g in list(me.vertices[i].groups):
				G[g.group].remove([i])
			for b, w in W.items():
				if w > 0.02:
					G[b].add([i], float(w), "REPLACE")
		body = np.nonzero(self.kind == Z.BODY)[0]
		R = self.roots[body]
		reg = self.shut_regions(R)
		alone = self.trunk_w(R)
		s = self.along(self.trunk, R)
		for k in np.nonzero((reg == "trunk") & (s > 0.24))[0]:
			give_to(int(body[k]), {b: w[k] for b, w in alone.items()})
		for i in np.nonzero((self.jaw > 0.01) & (self.kind == Z.BODY))[0]:
			w, i = float(self.jaw[i]), int(i)
			give_to(i, {**{G[g.group].name: g.weight * (1 - w) for g in me.vertices[i].groups}, "Jaw": w})
		for n, m, W in self.extra:
			for i in range(n, n + m):
				give_to(i, W)

	# -- colour --
	SKIN = dict(skin=rgb(120, 82, 66), crack=rgb(52, 35, 29), nail=rgb(168, 140, 108), tusk=rgb(232, 196, 140), stain=rgb(136, 88, 46), iris=rgb(92, 52, 26))
	COATS = {
		"Brown": dict(SKIN, back=rgb(66, 41, 28), side=rgb(112, 68, 40), low=rgb(72, 44, 30), pale=rgb(166, 112, 68), limb=rgb(70, 43, 30), face=rgb(122, 72, 42), crown=rgb(84, 51, 33)),
		"Ginger": dict(SKIN, back=rgb(132, 62, 26), side=rgb(186, 96, 42), low=rgb(140, 66, 28), pale=rgb(222, 142, 74), limb=rgb(122, 58, 28), face=rgb(192, 102, 48), crown=rgb(152, 74, 32), skin=rgb(128, 90, 72)),
		"Dark": dict(SKIN, back=rgb(34, 29, 29), side=rgb(56, 45, 41), low=rgb(38, 32, 31), pale=rgb(98, 74, 58), limb=rgb(36, 31, 31), face=rgb(66, 52, 46), crown=rgb(42, 35, 34), skin=rgb(82, 70, 65), crack=rgb(34, 28, 28)),
		"Blond": dict(SKIN, back=rgb(178, 126, 82), side=rgb(214, 162, 110), low=rgb(182, 130, 86), pale=rgb(236, 194, 142), limb=rgb(158, 110, 72), face=rgb(214, 162, 114), crown=rgb(190, 146, 94), skin=rgb(150, 116, 96), crack=rgb(84, 60, 48)),
	}

	def tint(self, P, N, region, variant):
		"""The colour of the hair at points on the closed body, in broad soft fields."""
		C = self.COATS[variant]
		x, y, z = P.T
		on = lambda *r: np.isin(region, r)
		wob = 0.9 * (fbm(P, 0.5, 2, 3) - 0.5)
		c = np.tile(C["side"], (len(P), 1))
		c = mix(c, C["back"], smoothstep(-0.3, 1.6, z + wob - np.interp(y, *self.torso[:2]) + 1.6))
		c = mix(c, C["back"], 0.7 * smoothstep(0.6, 2.2, y + wob) * on("torso", "neck", "leg"))  # the neck and the shoulders are dark
		c = mix(c, C["pale"], 0.5 * smoothstep(1.0, 0.35, _len((np.stack([y, z + wob], 1) - (-1.9, 6.7)) / (2.2, 1.6))) * on("torso", "leg"))  # sun-bleached flanks
		c = mix(c, C["low"], smoothstep(5.6, 4.3, z + wob) * on("torso", "neck", "leg"))
		c = mix(c, C["limb"], on("leg", "foot") * smoothstep(4.8, 3.2, z + wob))
		c = mix(c, C["low"], on("tail") * 1.0)
		h = on("head", "jaw", "ear", "trunk")
		c = mix(c, C["face"], h * 1.0)
		c = mix(c, C["crown"], h * np.maximum(smoothstep(10.7, 11.5, z + 0.5 * wob), 0.7 * smoothstep(3.9, 3.0, y + 0.5 * wob)))
		c = mix(c, C["crown"], 0.75 * on("trunk") * smoothstep(7.0, 3.5, z + wob))
		return c * (1 + 0.18 * (fbm(P, 0.9, 2, 8) - 0.5))[:, None]

	def relief(self, P, region):
		"""Wrinkles of the bare and short-haired skin: 0 on the smooth, about -1 down in a fold."""
		x, y, z = P.T
		ax = np.abs(x)
		n1, n2 = noise(P, 0.8, 7), noise(P, 2.1, 31)
		wob = (n2 - 0.5) * 0.3 + (n1 - 0.5) * 0.5
		dip = lambda d, w: np.exp(-(d / w) ** 2)
		h = np.zeros(len(P))
		m = region == "trunk"
		if m.any():  # soft rings, wide apart at the root and close at the tip, broken up on the sides
			s = self.along(self.trunk, P[m]) + 0.012 * wob[m]
			ring, at, i = np.zeros(m.sum()), 0.1, 0
			while at < 0.97:
				ring = np.maximum(ring, (0.75 + 0.25 * math.sin(i * 1.9)) * dip(s - at - 0.004 * np.sin(ax[m] * 4 + i), 0.0055))
				at, i = at + (0.034 - 0.014 * at) * (1 + 0.35 * math.sin(i * 2.7)), i + 1
			h[m] = -0.75 * ring * (0.4 + 0.7 * smoothstep(0.3, 0.6, n2[m])) * smoothstep(0.06, 0.2, s)
		m = np.isin(region, ["head", "trunk"])
		for e in self.eyes.values():  # rings of fine folds round each eye
			d = (P[m] - e["c"]) / e["r"]
			u, v = d @ e["s"], d @ e["u"]
			f = np.zeros(m.sum())
			for i, (wide, high, deep) in enumerate(((1.9, 1.25, 1.0), (2.5, 1.75, 0.75), (3.2, 2.3, 0.5), (2.0, -1.1, 0.95), (2.7, -1.6, 0.75), (3.3, -2.15, 0.55), (3.6, -2.8, 0.4))):
				arc = high * (1 - (u / wide) ** 2) + 0.12 * u * e["sx"] + (0.7 + 0.6 * (i % 3 > 0)) * wob[m]
				f = np.maximum(f, deep * dip(v - arc, 0.075) * smoothstep(0.32, 0.6, noise(P[m], 4.5, 40 + i)) * smoothstep(1.15, 0.7, np.abs(u) / wide))
			h[m] = np.minimum(h[m], -0.7 * f * (_len(d) < 5))
		return h

	def hairs(self, P, N, lie, region):
		"""Single painted hairs, each drawn from its root to its tip with its own tone, the later over the earlier: -1..1."""
		short = np.isin(region, ["head", "trunk", "ear", "jaw"])
		out = np.zeros(len(P))
		rng = np.random.default_rng(5)
		for mine, wide, length, apart in ((short, 0.023, 0.46, 0.06), (~short, 0.055, 0.95, 0.15)):
			q, n, d = P[mine], N[mine], laid(lie[mine], N[mine])
			if not len(q):
				continue
			tree = cKDTree(np.hstack([q, 0.12 * n]))
			order = rng.permutation(len(q))
			_, first = np.unique(np.floor((q[order] + 50) / apart) @ (1.0, 1e4, 1e8), return_index=True)
			at = order[first]
			m, steps = len(at), int(length / wide)
			bend, reach = rng.normal(0, 0.16, m), rng.uniform(0.5, 1.0, m)
			tone = 0.65 * rng.uniform(-1, 1, m) + 0.7 * (noise(q[at], 3.5, 21) * 2 - 1)
			p, S = q[at], []
			for k in range(steps):
				t = d[at] + (bend + 0.5 * (noise(p, 1.6, 5) - 0.5))[:, None] * np.cross(n[at], d[at])
				t /= np.maximum(_len(t), 1e-6)[:, None]
				S.append((p, t, n[at], np.full(m, k / steps) / reach))
				p = p + t * length / steps
				_, at = tree.query(np.hstack([p, 0.12 * n[at]]), workers=2)
				p = p - np.sum((p - q[at]) * n[at], 1)[:, None] * n[at]
			sp, st, sn, sk = (np.concatenate(v) for v in zip(*S))
			who = np.tile(np.arange(m), steps)
			on = sk < 1
			sp, st, sn, sk, who = sp[on], st[on], sn[on], sk[on], who[on]
			_, near = cKDTree(np.hstack([sp, 0.12 * sn])).query(np.hstack([q, 0.12 * n]), k=18, workers=2)
			tint = np.full(len(q), -0.75)
			near = near[:, ::-1]
			near = np.take_along_axis(near, np.argsort(who[near], 1, kind="stable"), 1)
			last = np.append(who[near][:, 1:] != who[near][:, :-1], np.ones((len(q), 1), bool), 1)  # each hair once, by its nearest point
			for j, once in zip(near.T, last.T):  # the later hairs over the earlier, with soft edges
				off = q - sp[j]
				off = _len(off - np.sum(off * st[j], 1)[:, None] * st[j]) / (wide * (1 - 0.75 * sk[j] ** 2))
				tint += once * smoothstep(1.5, 0.35, off) * (tone[who[j]] - 0.4 + 0.8 * sk[j] - 0.4 * np.minimum(off, 1) ** 2 - tint)
			out[mine] = np.clip(tint, -1.2, 1.2)
		return out

	def detail(self, P, N, region):
		if getattr(self, "_detail", (0,))[0] != len(P):
			lie = self.lie(P, N, region)
			hair = self.hairs(P, N, lie, region)
			up = np.array((0, 0.2, 1.0)) - (N @ np.array((0, 0.2, 1.0)))[:, None] * N
			up /= np.maximum(_len(up), 0.3)[:, None]
			slope = self.relief(P + 0.03 * up, region) - self.relief(P - 0.03 * up, region)
			self._detail = len(P), hair, self.occlusion(P, N, (0.1, 0.25, 0.5)), self.relief(P, region), slope
		return self._detail[1:]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		kinds = self.kinds
		J = self.jaw_w(P)
		Q = self.shut(P, J)  # the closed head
		x, y, z = Q.T
		ax, nz = np.abs(x), N[:, 2]
		hair, crease, deep, slope = self.detail(P, N, region)
		on = lambda *r: np.isin(region, r)
		blotch = noise(Q, 1.7, 17)
		col = self.tint(Q, N, region, variant)
		face = on("head", "trunk", "jaw", "ear")
		col = np.where(face[:, None], col, col * 0.95)  # the undercoat lies in the shade of the locks
		# Where the hair is thin the skin shows: round the eyes, on the face of the ears, the end of the trunk, the lips and feet.
		bare = np.zeros(len(P))
		for e in self.eyes.values():
			r = _len((Q - e["c"]) @ np.stack([e["s"] / 1.25, e["u"], e["f"]], 1)) / e["r"]
			bare = np.maximum(bare, on("head", "trunk") * 0.35 * smoothstep(2.6, 1.4, r + 0.5 * (blotch - 0.5) + 0.25 * hair))
		s = np.where(on("trunk"), self.along(self.trunk, Q), 0)
		bare = np.maximum(bare, on("trunk") * (0.25 * smoothstep(0.1, 0.4, s) + 0.75 * smoothstep(0.86, 0.96, s)))
		inner = on("ear") * smoothstep(-0.1, 0.4, self.face_out(Q, N))
		bare = np.maximum(bare, 0.15 * inner)
		for sx in (-1, 1):  # the ear: a shaded hollow behind its root, folds that fan out from there, a light rolled rim
			m = on("ear") & (np.sign(x) == sx)
			if m.any():
				a, b, _ = self.ear_ab(Q[m], sx)
				e = sd_polygon(np.stack([a, b], 1), self.outline)
				r = np.hypot((a - 0.1) / 0.55, (b + 0.1) / 0.6)
				fan = np.sin(5 * np.arctan2(b + 0.1, a + 0.25) + 5 * (blotch[m] - 0.5)) * smoothstep(0.5, 1.0, r) * smoothstep(-0.12, -0.3, e)
				col[m] = col[m] * (1.2 - 0.3 * smoothstep(1.0, 0.2, r) * inner[m] + 0.1 * fan + 0.16 * smoothstep(-0.2, -0.08, e))[:, None]
		bare = np.maximum(bare, on("jaw") * smoothstep(4.1, 4.5, y))
		bare = np.maximum(bare, on("foot") * smoothstep(0.8, 0.45, z))
		lip = np.min([_len(Q - np.array(SHEATH[1]) * (sx, 1, 1)) for sx in (-1, 1)], 0)
		bare = np.maximum(bare, 0.4 * on("head") * smoothstep(0.5, 0.42, lip))
		skin = C["skin"] * (0.9 + 0.22 * blotch)[:, None]
		col = mix(col, skin, bare)
		# Relief: the wrinkles hold dark, their lower lips catch the light.
		col = mix(col, C["crack"], np.clip(-np.where(on("trunk"), 0.42, 0.62) * deep, 0, 0.75))
		col = col * (1 - 0.3 * np.clip(slope, -1, 1))[:, None]
		for e in self.eyes.values():  # the damp dark edge of the lids
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 3 * e["r"])
			_, _, d, rho = self.eye_plane(P[mine], e)
			col[mine] = mix(col[mine], C["crack"] * 0.7, 0.9 * smoothstep(1.24, 1.08, np.where(d > 0, rho, 9)))
		for sx in (-1, 1):  # nostrils
			r = _len((Q - np.array((sx * 0.11, TIP[0] + 0.33, TIP[1]))) / np.array((0.06, 0.2, 0.095)))
			col = mix(col, C["crack"] * 0.45, on("trunk") * smoothstep(1.15, 0.75, r))
		# Soles, and the crease of skin over the nails.
		col = mix(col, C["crack"], 0.35 * on("foot") * smoothstep(0.1, 0.0, z))
		for fb, L in (("F", FRONT), ("B", BACK)):  # the soft roll of skin round each nail lies in its shade
			for sx in (-1, 1):
				g = L["ground"]
				near = on("foot") & (np.abs(y - g) < 1.3) & (np.abs(x - sx * L["x"]) < 1.3) & (z < 0.9)
				ang = np.degrees(np.arctan2(x - sx * L["x"], y - g))
				for a in NAILS[fb]:
					u, v = np.abs(ang - a) / NAIL_WIDE, z / NAIL_HIGH
					e = (u ** 3 + v ** 3) ** (1 / 3)
					col = mix(col, C["crack"], 0.45 * near * smoothstep(1.22, 0.98, e))
		amount = np.where(on("head", "jaw", "ear"), 0.42, np.where(on("trunk"), 0.38, 0.3)) * (1 - 0.6 * bare)
		shade = (1 - np.where(on("ear"), 0.22, 0.45) * crease) * (0.93 + 0.1 * smoothstep(-0.3, 0.9, nz))
		col = col * (shade * (1 + amount * hair))[:, None]
		# Inside the mouth: dark lips, then palate and floor.
		m = self.near_jaw(P) & (y > HINGE[1] + 0.05) & (np.abs(z - lip_z(Q)) < 0.32) & (ax < 0.45) & (y < 4.7)
		if m.any():
			depth = -self.shut_sdf(Q[m])
			c = mix(col[m], rgb(52, 30, 30), smoothstep(0.03, 0.06, depth))
			c = mix(c, rgb(150, 74, 72), smoothstep(0.08, 0.16, depth))
			col[m] = mix(c, rgb(74, 30, 32), smoothstep(4.0, 3.7, y[m]) * smoothstep(0.08, 0.16, depth))
		k = kinds == TUSKS
		if k.any():
			col[k] = self.ivory(P[k], C)
		k = kinds == NAIL
		if k.any():
			col[k] = self.horn_colour(P[k], C)
		k = kinds == TONGUE
		col[k] = rgb(200, 112, 112) * (0.92 + 0.1 * nz[k])[:, None]
		k = kinds == TOOTH
		ridge = 0.5 + 0.5 * np.sin(y[k] * TAU / 0.09)
		col[k] = mix(rgb(214, 198, 164), rgb(150, 124, 94), 0.55 * ridge)
		return col

	@staticmethod
	def horn_colour(P, C):
		"""A toenail: brown out of the skin, paler and scuffed towards the worn edge, faint lines of growth across it."""
		h = P[:, 2] / NAIL_HIGH
		grain = noise(P * (1, 1, 0.25), 14, 6) - 0.5
		line = np.sin(TAU * (h * 4.2 + 0.7 * noise(P, 1.6, 9)))
		c = mix(C["nail"] * 0.62, C["nail"], smoothstep(1.0, 0.35, h + 0.2 * grain))
		c = mix(c, C["nail"] * 1.14, 0.7 * smoothstep(0.3, 0.05, h + 0.3 * grain))
		return c * (1 + 0.16 * grain + 0.015 * line)[:, None]

	def ivory(self, P, C):
		"""Ivory: stained where it leaves the skin, fine lines along it and soft bands of growth across it, the tip worn pale."""
		Q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		D, T = [], []
		pts = self.tusk[:, :3]
		for i in range(len(pts) - 1):
			t = seg_t(Q, pts[i], pts[i + 1])
			D.append(_len(Q - pts[i] - t[:, None] * (pts[i + 1] - pts[i])))
			T.append(i + t)
		i = np.argmin(D, 0)
		s = np.array(T)[i, np.arange(len(Q))] / (len(pts) - 1)
		flow = np.gradient(pts, axis=0)[np.minimum((s * (len(pts) - 1)).astype(int), len(pts) - 1)]
		flow /= _len(flow)[:, None]
		grain = sum(noise(Q + flow * k, 9, 3) for k in np.linspace(-0.9, 0.9, 19)) / 19 - 0.5
		band = sum(np.sin(TAU * f * s + 3 * noise(Q, 0.8, f)) * a for f, a in ((19, 0.5), (43, 0.35)))
		c = np.tile(C["tusk"], (len(P), 1))
		c = mix(c, C["stain"], np.clip(0.8 * smoothstep(0.45, 0.1, s + 0.35 * grain) + 0.8 * np.clip(grain, 0, 1), 0, 0.85))
		c = mix(c, rgb(244, 222, 174), 0.5 * smoothstep(0.7, 1.0, s))
		return c * (1 + 0.5 * grain + 0.045 * band)[:, None]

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
			U, V = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(a, b) + 0.5 - a) / (b - a))
			tone = np.zeros_like(U)
			for amp, count in ((0.28, 7), (0.42, 19), (0.62, 40)):  # strands, then hairs, gently waving together
				ph = rng.uniform(0, TAU, 3)
				q = V * count + 0.05 * count * np.sin(2.4 * U + ph[0]) + 0.02 * count * np.sin(6 * U + ph[1])
				j = np.floor(q).astype(int)
				rnd = rng.uniform(-1, 1, 64)
				tone += 1.5 * amp * (rnd[j % 64] * (1 - q + j) + rnd[(j + 1) % 64] * (q - j))
			light = 0.86 + 0.13 * smoothstep(0.0, 0.5, U + 0.12 * tone) + 0.09 * smoothstep(0.4, 1.0, U + 0.25 * tone)
			light = light * (1 + 0.3 * tone) * (0.98, 1.02, 1.0, 0.965, 1.035)[r]
			for t in range(self.TONES):
				c = self.tones[t, 3 * i:3 * i + 3] * light[..., None]
				img[a:b, t * w:(t + 1) * w] = np.clip(c + 0.014 * smoothstep(0.5, 1, U)[..., None], 0, 1)
		return img

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(super().eye_look(variant), iris=C["iris"] * 1.35, pupil=18, lid_rgb=C["skin"] * 0.86)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def trunk(*rots):  # a number pitches the joint (+ swings the trunk forwards and up)
			for i, R in enumerate(rots):
				b[f"Trunk{i + 1}"] = (R if hasattr(R, "to_4x4") else Rx(R), None)

		def ears(left, right=None):
			"""Degrees each ear swings out from the head."""
			b["EarL"], b["EarR"] = (Rz(-left), None), (Rz(left if right is None else right), None)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)
		if clip == "Idle":
			br, sway = s(2), s(1)
			b["Hips"] = (Ry(0.9 * sway), v(0.07 * sway, 0, -0.03))
			b["Spine"] = (Rx(0.5 * br), v(0, 0, 0.025 * br))
			b["Chest"] = (Rx(0.4 * br), v(0, 0, -0.08 + 0.025 * br))
			look = lambda ph: s(1, ph) * (0.6 - 0.4 * s(1, ph))  # hardly any turn at first: the squint plays then, and both eyes must show
			b["Neck"] = (Rz(3 * look(-0.05)) @ Rx(-1 + s(2, 0.1)), None)
			b["Head"] = (Rz(4 * look(-0.1)) @ Ry(-1.6 * s(1, 0.05)) @ Rx(1.1 * s(2, 0.2)), None)
			ears(6 * s(2) + 12 * pulse(t, 0.3, 0.07), 6 * s(2) + 12 * pulse(t, 0.68, 0.07))
			trunk(Ry(5 * s(1, -0.1)) @ Rx(2 * s(2)), Ry(7 * s(1, -0.2)) @ Rx(3 * s(2, -0.1)), Ry(9 * s(1, -0.3)) @ Rx(-3 + 5 * s(2, -0.2)), Ry(8 * s(1, -0.4)) @ Rx(9 + 12 * s(2, -0.3)))
			tail(Ry(6 * s(2, 0.1)), Ry(9 * s(2, -0.02)), Ry(13 * s(2, -0.14)))
		elif clip == "Walk":
			# Each end turns with the foot it is setting down, and the weight leans away from the side whose legs are swinging.
			b["Hips"] = (Rz(-2 * c(0.0)) @ Ry(-1.3 * c(0.9)), v(0.13 * c(0.05), 0, -0.07 + 0.03 * c(0.14, 2)))
			b["Spine"] = (Rz(c(0.0) - c(0.24)) @ Ry(0.6 * c(0.9)), None)
			b["Chest"] = (Rz(c(0.0) - c(0.24)) @ Ry(0.6 * c(0.9) - 1.0 * c(0.13)), v(0, 0, 0.03 * c(0.38, 2)))
			b["Neck"] = (Rz(1.6 * c(0.24)) @ Rx(-1.5 - 1.4 * c(0.32, 2)), None)
			b["Head"] = (Rz(0.6 * c(0.24)) @ Ry(1.1 * c(0.2)) @ Rx(0.5 - 1.1 * c(0.36, 2)), None)
			ears(5 * s(2, 0.05))
			trunk(Ry(5 * s(1, -0.05)) @ Rx(3 * s(2)), Ry(7 * s(1, -0.15)) @ Rx(4 * s(2, -0.1)), Ry(8 * s(1, -0.25)) @ Rx(-2 + 6 * s(2, -0.2)), Ry(8 * s(1, -0.35)) @ Rx(13 + 8 * s(2, -0.3)))
			tail(Ry(8 * s(1, 0.2)), Ry(10 * s(1, 0.08)), Ry(13 * s(1, -0.04)))
		elif clip in ("Run", "Flee"):
			A = 1.25 if clip == "Flee" else 1.0
			b["Hips"] = (Rz(3.6 * A * s(1, 0.05)) @ Ry(2.8 * A * s(1, 0.02)) @ Rx(0.6 * s(2, 0.3)), v(0.2 * s(1, 0.9), 0, -0.05 + 0.05 * A * s(2, 0.05)))
			b["Spine"] = (Rz(-2.8 * A * s(1, 0.05)) @ Ry(-2 * A * s(1, 0.95)), None)
			b["Chest"] = (Rz(-3 * A * s(1, 0.0)) @ Ry(-2.2 * A * s(1, 0.8)) @ Rx(0.6 * s(2, 0.3)), v(0, 0, 0.06 * s(2, 0.3)))
			if clip == "Run":
				b["Neck"] = (Rz(2.6 * s(1)) @ Rx(2.6 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.2 * s(1, 0.9)) @ Ry(2.6 * s(1, 0.8)) @ Rx(3 + 2.2 * s(2, 0.95)), None)
				ears(6 + 9 * s(2))
				trunk(Ry(5 * s(1)) @ Rx(10 + 5 * s(2)), Ry(7 * s(1, -0.1)) @ Rx(6 + 7 * s(2, -0.1)), Ry(8 * s(1, -0.2)) @ Rx(4 + 8 * s(2, -0.2)), Ry(8 * s(1, -0.3)) @ Rx(18 + 11 * s(2, -0.3)))
				tail(Rx(-13 + 3 * s(2)) @ Ry(5 * s(1, 0.1)), Rx(-5 + 5 * s(2, -0.12)) @ Ry(6 * s(1)), Rx(3 + 8 * s(2, -0.25)) @ Ry(8 * s(1, -0.1)))
			else:
				b["Neck"] = (Rz(2.8 * s(1)) @ Rx(5 + 3 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.4 * s(1, 0.9)) @ Ry(2.8 * s(1, 0.8)) @ Rx(5 + 2.8 * s(2, 0.95)), None)
				b["Jaw"] = (Rx(-14 - 4 * s(2)), None)
				ears(16 + 8 * s(2))
				trunk(Ry(2 * s(1)) @ Rx(50 + 4 * s(2)), Ry(3 * s(1, -0.1)) @ Rx(50 + 5 * s(2, -0.1)), Ry(4 * s(1, -0.2)) @ Rx(44 + 7 * s(2, -0.2)), Rx(-4 + 9 * s(2, -0.3)))
				tail(Rx(-24 + 4 * s(2)) @ Ry(6 * s(1, 0.1)), Rx(-7 + 6 * s(2, -0.12)) @ Ry(8 * s(1)), Rx(8 + 9 * s(2, -0.25)) @ Ry(10 * s(1, -0.1)))
		elif clip == "Graze":
			# Reach down (0-24), curl round the grass (24-44), lift it to the mouth (44-68), chew (68-92), let go.
			q = lambda *p: spline(f, p, period=120)
			chew = pulse(t, 0.72, 0.16) * math.sin(TAU * 10 * t)
			side = q((0, 0), (22, 4), (44, 2), (68, 0), (95, -2))
			b["Chest"] = (Rx(-2 + 0.4 * s(2)), v(0, 0, -0.07))
			b["Neck"] = (Rz(0.6 * side) @ Rx(q((0, -3), (24, -5), (44, -4), (68, 0), (90, -1))), None)
			b["Head"] = (Rz(0.6 * side) @ Rx(q((0, -2), (24, -4), (44, -3), (68, 4), (90, 1)) + chew), None)
			b["Jaw"] = (Rx(q((0, 0), (52, 0), (66, -22), (74, -7), (92, -3), (104, 0)) - 4 * abs(chew)), None)
			at = (0, 24, 44, 56, 68, 84, 102)
			pitch = lambda *deg: Rx(q(*zip(at, deg)))
			trunk(pitch(11, 23, 32, 60, 94, 94, 56) @ Ry(side), pitch(-9, 2, 10, -12, -57, -57, -20) @ Ry(side),
				pitch(9, 2, -38, -76, -98, -98, -62), pitch(13, -2, -70, -80, -99, -99, -48))
			ears(5 * s(3), 5 * s(3) + 10 * pulse(t, 0.5, 0.05))
			tail(Ry(7 * s(3, 0.1)), Ry(10 * s(3, -0.02)), Ry(14 * s(3, -0.14)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rear = q((0, 0), (5, -2), (14, 12), (20, 13.5), (26, 0), (29, -2.2), (35, 0.5), (40, 0))
			b["Hips"] = (Rx(rear), v(0, q((0, 0), (14, -0.3), (20, -0.3), (28, 0.12), (40, 0)), q((0, 0), (5, -0.08), (14, -0.05), (20, -0.04), (27, -0.11), (34, -0.03), (40, 0))))
			b["Spine"] = (Rx(q((0, 0), (14, 3), (20, 3), (28, -2), (40, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (14, 3), (20, 3), (28, -2), (40, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (5, -3), (15, 5), (21, 6), (28, -4), (34, 3), (40, 0))), None)
			b["Head"] = (Rz(q((0, 0), (14, 0), (18, 4), (23, -4), (28, 2.5), (40, 0))) @ Rx(q((0, 0), (5, -2), (15, 10), (21, 11), (28, 4), (34, 5), (40, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (7, -4), (14, -24), (22, -26), (30, -14), (36, -3), (40, 0))), None)
			ears(q((0, 0), (5, -4), (13, 24), (22, 26), (29, 20), (35, 6), (40, 0)))
			up = q((0, 0), (5, 0.04), (15, 0.97), (22, 1.05), (29, 0.7), (36, 0.12), (40, 0))
			buzz = q((0, 0), (12, 0), (15, 5), (17, -4), (19, 5), (22, -4), (25, 0), (40, 0))
			trunk(46 * up, 40 * up + buzz, 36 * up + buzz, -26 * up - buzz)
			stiff = q((0, 0), (11, 1), (27, 0.9), (40, 0))
			tail(Rx(-24 * stiff), Rx(-8 * stiff), Rx(8 * stiff))
			share = min(1.0, max(0.0, q((0, 1), (10, 0), (30, 0), (40, 1))))  # of Idle's first pose, so the clip starts and ends in it
			for n, (R, tr) in self.body("Idle", 0, 0).items():
				R0, tr0 = b.get(n, (None, None))
				R = Quaternion().slerp((R or Rx(0)).to_quaternion(), share).to_matrix()
				b[n] = (R @ (R0 or Rx(0)), (tr or v(0, 0, 0)) * share + (tr0 or v(0, 0, 0)))
		elif clip == "Struggle":
			# Leaning back on the rope, swinging the head and trunk and stamping one forefoot, then the other.
			tw, tug = s(1), 0.5 + 0.5 * s(2, 0.1)
			b["Hips"] = (Rz(3.5 * tw) @ Ry(3 * s(1, 0.1)) @ Rx(3 + 3 * tug), v(0.16 * tw, -0.25 - 0.3 * tug, -0.12 - 0.07 * tug))
			b["Spine"] = (Rz(-3 * tw) @ Ry(-2 * tw), None)
			b["Chest"] = (Rz(-4 * tw) @ Ry(3.5 * s(1, 0.2)) @ Rx(2 * tug), None)
			b["Neck"] = (Rz(9 * s(1, 0.3)) @ Rx(2 + 6 * s(2, 0.3)), None)
			b["Head"] = (Rz(11 * s(1, 0.2)) @ Ry(-9 * s(1, 0.2)) @ Rx(4 + 7 * s(2, 0.2)), None)
			b["Jaw"] = (Rx(-16 - 7 * s(2)), None)
			ears(14 + 12 * s(2, 0.05), 14 + 12 * s(2, 0.15))
			trunk(Ry(8 * s(1, 0.1)) @ Rx(34 + 14 * s(2, 0.15)), Ry(10 * s(1, 0.0)) @ Rx(18 + 16 * s(2, 0.02)), Ry(13 * s(1, -0.1)) @ Rx(12 + 18 * s(2, -0.1)), Ry(14 * s(1, -0.2)) @ Rx(14 + 20 * s(2, -0.22)))
			tail(Rx(-15) @ Ry(16 * s(2)), Rx(-5) @ Ry(18 * s(2, -0.12)), Ry(24 * s(2, -0.24)))
		elif clip == "Exhausted":
			br, sway = s(3) + 0.15 * s(6), s(1)
			b["Hips"] = (Ry(1.5 * sway) @ Rx(0.5), v(0.12 * sway, 0, -0.2 + 0.04 * br))
			b["Spine"] = (Rx(-1.5 + 1.3 * br), v(0, 0, 0.07 * br))
			b["Chest"] = (Rx(-2.5 + 1.1 * br), v(0, 0, -0.08 + 0.07 * br))
			b["Neck"] = (Rz(2 * s(1, -0.07)) @ Rx(-12 + 1.3 * s(3, -0.12)), None)
			b["Head"] = (Rz(2 * s(1, -0.16)) @ Ry(2 * sway) @ Rx(-7 + 1.3 * s(3, -0.2)), None)
			b["Jaw"] = (Rx(-13 - 4 * s(3, -0.1)), None)
			ears(-3 + 3 * s(3, -0.1))
			trunk(Rx(20), Rx(0) @ Ry(2 * sway), Rx(44), Rx(16) @ Rz(6 * sway))
			tail(Ry(3 * sway), Ry(4 * s(1, -0.1)), Ry(6 * s(1, -0.2)))
		return b

	def posed(self, P, pts, W):
		"""Where rest-pose points with bone weights W are in a pose."""
		out = np.zeros((len(pts), 3))
		for bone, w in W.items():
			M = np.array(P[bone] @ self.rig.rest[bone].inverted())
			out += np.reshape(w, (-1, 1)) * (pts @ M[:3, :3].T + M[:3, 3])
		return out

	def trunk_line(self, P):
		"""The posed trunk with its two finger tips: points along its middle, and radii."""
		pts = np.concatenate([self.trunk[0], [(0, *FINGER), (0, TIP[0] + 0.32, TIP[1] - 0.18)]])
		return self.posed(P, pts, self.trunk_w(pts)), np.append(self.trunk[1], (0.13, 0.17))

	def trunk_gap(self, basis):
		"""How high the lowest point of the posed trunk is above the ground."""
		pts, rad = self.trunk_line(self.rig.fk(basis))
		return float((pts[:, 2] - rad).min())

	def pose(self, clip, f):
		"""The trunk rests on the ground in Exhausted and never sinks into it: it bows to fit."""
		basis = super().pose(clip, f)
		if clip != "Squint" and self.trunk_gap(basis) < 0.05:
			def turned(a):
				out = dict(basis)
				for n, q in (("Trunk1", a), ("Trunk2", -1.6 * a), ("Trunk3", 0.6 * a)):
					out[n] = basis.get(n, Quaternion().to_matrix().to_4x4()) @ self.rig.basis(n, Rx(q))
				return out
			lo, hi = 0.0, 55.0
			for _ in range(16):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if self.trunk_gap(turned(mid)) < 0.05 else (lo, mid)
			basis = turned(hi)
		return basis

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle" and front:
			tuck = spline(f, [(0, 0), (9, 0), (15, 0.45), (22, 0.45), (27, 0), (40, 0)]) if key == "FL" else 0.0  # one forefoot folds higher than the other
			return self.air_follow(P, leg, dy=0.13, dz=tuck, pitch=-18 - 26 * tuck, blend=0.6)
		if clip == "Struggle" and front:
			up = pulse(t, 0.25 if key == "FL" else 0.75, 0.2)
			F, th = self.stance(P, leg)
			return F + Vector((0, 0.2 * up, 1.2 * up)), th * (1 - up) - math.radians(28) * up
		return None

	def clearances(self):
		"""Per clip the least room, in studs, between the skins of the tusks, the trunk, the legs and the ground."""
		tusks = np.concatenate([self.tusk[10:, :3] * (sx, 1, 1) for sx in (-1, 1)])  # from where they leave the sheaths
		thick = np.tile(self.tusk[10:, 3], 2)
		out = {}
		for clip in self.CLIPS:
			if clip == "Squint":
				continue
			room = dict.fromkeys(("tusk-trunk", "tusk-leg", "trunk-leg", "tusk-ground", "trunk-ground"), 99.0)
			for f in range(self.CLIPS[clip] + 1):
				P = self.rig.fk(self.pose(clip, f))
				A = self.posed(P, tusks, {"Head": np.ones(len(tusks))})
				B, r = self.trunk_line(P)
				B, r = B[14:], r[14:]  # below the sheaths
				gap = lambda A, a, B, b: float((np.linalg.norm(A[:, None] - B[None], axis=2) - a[:, None] - b[None]).min())
				S, w = [], []
				for leg in self.legs.values():
					if leg["front"]:
						k, foot = P[leg["lo"]].translation, P[leg["ho"]].translation
						sole = P[leg["ho"]] @ Vector((0, self.rig.length[leg["ho"]] * 0.7, 0))
						S += [k.lerp(foot, u) for u in np.linspace(0, 1, 9)] + [sole]
						w += list(np.linspace(0.86, 0.74, 9)) + [0.95]
				S, w = np.array([p[:] for p in S]), np.array(w)
				for n, g in (("tusk-trunk", gap(A, thick, B, r)), ("tusk-leg", gap(A, thick, S, w)), ("trunk-leg", gap(B, r, S, w)),
					("tusk-ground", float((A[:, 2] - thick).min())), ("trunk-ground", float((B[:, 2] - r).min()))):
					room[n] = min(room[n], g)
			out[clip] = room
		return out

	# -- files --
	def luau(self):
		"""The noose goes round the hair of the neck, not only round the skin; and the ears lie outside it."""
		def march(o, d, far=2.0):
			P = np.asarray(o, float) + np.linspace(0, far, 1001)[:, None] * unit(d)
			near = [p.sdf(P) for p in self.PARTS if p.region in ("torso", "neck")]
			return P[int(np.argmax(np.min(near, 0) > 0.18))]
		self.march = march
		try:
			return super().luau()
		finally:
			del self.march

	def export(self, path):
		super().export(path)
		jpeg_images(path)
		return path

	def verify(self, paths):
		for clip, room in self.clearances().items():
			print(f"{clip}: room " + ", ".join(f"{k} {v:.2f}" for k, v in room.items()))
			assert min(room.values()) > 0, f"{clip}: the tusks or the trunk cut into something"
		super().verify(paths)

	# -- pictures --
	ACTION = (("Startle", (6, 11, 18, 25, 32), "q"), ("Flee", (0, 4, 8, 11, 15), "side"), ("Struggle", (0, 7, 13, 20, 26), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def view(self, name):
		cam = super().view(name)
		cam.data.lens *= 0.72
		cam.location.y += 1.2
		return cam


if __name__ == "__main__":
	main(WoollyMammoth)
