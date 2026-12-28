"""Farmerville Irish elk generator, Megaloceros giganteus (Blender 5.x, run as a Python module).

A stag in its prime, after the picture Alex sent. Design units are metres of the real animal, times K studs: a long barrel
as deep at the flank as at the elbow (half the height at the shoulders), a low soft hump, a thick upright neck with a mane
from the throat to the breast, sturdy legs, and brown palmed antlers 3.9 m across, each with two short points near the
forehead, four long curved ones on the upper edge, one at its end and two behind. 12.3 studs to the tips of the antlers,
about 6.6 at the hump, 9.1 long, 11.8 across the antlers. Coats: Chestnut, Dark, Dun (with the dark hump and shoulder stripe of
the cave paintings) and White.

Clips (24 fps): Idle 72, Walk 30 (four-beat), Run 18 (a long high trot), Graze 96, Startle 33 (a snort and half a rear),
Flee 14 (gallop), Struggle 30 (leans back and tosses its antlers), Exhausted 72, Squint 48; Blink is made by blink.py.
Ground speeds of Walk, Run and Flee in studs per second: 4.4, 15, 25.

    python assets/blender/irish_elk.py --preview     # options in zone6_common.py and gem_common.py
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # (first: it brings bmesh and mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import zone6_common as Z  # noqa: E402
import fur_locks  # noqa: E402
from fur_tufts import grow  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from savannah_hoofed import Hoofed, Loft, curve, noise, ramp, sd_leaf, step  # noqa: E402
from zone6_common import (BODY, Rx, Ry, Rz, _len, camera, fur_strands, laplacian_smooth, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, smoothstep, spline, surface_nets, unit)

ANTLER, CLAW, TOOTH = 4, 5, 6  # vertex kinds of the parts that are drawn by hand


def tube(rings, tip=None):
	"""(verts, faces) of a skin over rings of equally many points; tip: a point that closes it."""
	n = len(rings[0])
	V = [tuple(p) for r in rings for p in r]
	F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
	if tip is not None:
		V.append(tuple(tip))
		k = (len(rings) - 1) * n
		F += [(k + i, k + (i + 1) % n, len(V) - 1) for i in range(n)]
	return V, F


def outwards(V, F):
	"""The faces as triangles, all turned outwards (V, F: one closed or nearly closed skin, wound the same way all over)."""
	V = np.array(V, float)
	T = [t for f in F for t in ((f,) if len(f) == 3 else ((f[0], f[1], f[2]), (f[0], f[2], f[3])))]
	A = V[np.array(T)] - V.mean(0)
	if np.einsum("ij,ij->i", A[:, 0], np.cross(A[:, 1], A[:, 2])).sum() < 0:
		T = [t[::-1] for t in T]
	return [tuple(v) for v in V], T


class IrishElk(Hoofed, GemAnimal):
	SPECIES = "IrishElk"
	VARIANTS = ["Chestnut", "Dark", "Dun", "White"]
	K = 3.05  # so that a design unit is a metre of the real animal
	VOXEL = 0.028
	TRIS = 2890  # the skin without ears, rims of the eyes, eyes, antlers, hooves and fur
	MAX_TRIS = 9000
	MAX_KB = 3072
	TUFTS, LONG_TUFTS = 570, 830
	SIZE = ((10.4, 12.0), (8.8, 10.6), (10.6, 12.8))
	LO, HI = (-1.25, -4.2, -0.08), (1.25, 6.2, 9.0)
	HEAD_LOOK = (0, 0.1, 0.0, 2.7)
	CLIPS = {"Idle": 72, "Walk": 30, "Run": 18, "Graze": 96, "Startle": 33, "Flee": 14, "Struggle": 30, "Exhausted": 72}
	HEAD0, HEAD_ANG, HS = (1.26, 2.67), -34.0, 0.62
	NECK_BASE, POLL = (0.66, 1.6), (1.23, 2.55)
	NAPE = (0.66, 1.72)  # the middle of the neck's root, for the coat
	BACK_Z = 1.72
	FX, BX = 0.187, 0.187
	FRONT = dict(top=(0.6, 1.62), joint=(0.635, 0.68), foot=(0.622, 0.205), ground=0.665, elbow=1.16)
	BACK = dict(top=(-0.74, 1.7), joint=(-1.075, 0.72), foot=(-1.05, 0.205), ground=-1.0, stifle=(-0.76, 1.18))
	HOOF = (0.12, 0.088, 0.062)
	TAIL = ((-1.09, 1.79), (-1.165, 1.72), (-1.185, 1.62), (-1.18, 1.52))
	EAR = dict(at=(0.03, -0.15, 0.13), axis=(1.0, -0.42, 0.26), length=0.33, turn=0.45,
		prof=((-0.16, 0, 0.12, 0.28, 0.45, 0.62, 0.78, 0.9, 1), (0.03, 0.033, 0.042, 0.06, 0.071, 0.068, 0.05, 0.028, 0.004), (0.03, 0.033, 0.036, 0.04, 0.038, 0.032, 0.022, 0.012, 0.004)))
	MOUTH = ((0.6, 0.72, 0.78, 0.84, 0.9, 1.02), (-0.335, -0.28, -0.25, -0.215, -0.19, -0.165))  # height of the lips along the head
	CORNER = 0.775  # of the mouth
	# The opening between the lids, seen along the gaze, in eye radii: to the front corner, to the back one, up and down; how
	# far the front corner hangs (degrees), and how high the rim of skin stands (times the ball).
	ALMOND, SLANT, RIM = (1.0, 0.88, 0.64, 0.5), 10, 1.165
	SLIT = 0.05  # studs: half the gap between the lips while the head is meshed; shut() closes it
	HAND = ("hoof", "ear")
	SNOUT_Y, SNOUT_MAX = 5.3, 0.35
	START_AIR = 0.0
	SPEED = {"Walk": 4.4, "Run": 15.0, "Flee": 25.0}
	GAITS = {
		"Walk": dict(duty=0.64, reach=(0.5, 0.56), heel=(28, 24), lift=(0.15, 0.1), flex=(48, 36), peak=(0.4, 0.45),
			phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.36, reach=(0.62, 0.68), heel=(36, 30), lift=(0.36, 0.2), flex=(85, 50), peak=(0.42, 0.42),
			phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
		"Flee": dict(duty=0.24, reach=(0.74, 0.5), heel=(46, 48), lift=(0.36, 0.2), flex=(95, 45), peak=(0.36, 0.36),
			phase={"BL": 0.0, "BR": 0.13, "FL": 0.42, "FR": 0.55}),
	}
	GRAZE = dict(hips=-2, spine=-1, chest=-3, neck=-107, head=66, drop=-0.008, feet={"FL": 0.3, "FR": -0.16})
	TIRED = dict(neck=-80, head=40)
	NECK = dict(at=(0, 1.02 * 3.05, 2.13 * 3.05), axis=(0, 0.572, 0.82), reach=2.0)
	LID_KIT = dict(cover=0.44, rise=0.30, angry=12, thick=(1.12, 1.06), strip=0.6, margin=10)  # the squint's slit runs through the pupil's centre; thin lids, fine enough not to cut into each other in Blink
	SQUINT_COVER = (0.3, 0.72)
	SS = 1

	def __init__(self, voxel_scale=1.0):
		self.EYE = dict(r=0.118, sink=0.86, origin=(0.06, *(self.eye_at(0.35, -0.085) * self.K)), aim=(1, 0.1, 0.05), gaze=(0.9, 0.43, 0.05))
		self.RES = 1024 if voxel_scale == 1 else 512
		super().__init__(1.0)  # always the fine mesh: a coarse one would lose the mouth
		self.TOE, self.HEEL = 0.095 * self.K, -0.068 * self.K  # the ends of the claws

	def build(self, variants, tex_dir, res=None):
		self.TEX_RES = self.RES * self.SS
		GemAnimal.build(self, variants, tex_dir, res)

	# -- anatomy --
	def shape(self, add):
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		hp, HR = self.hp, self.HR
		hs = lambda *r: tuple(np.array(r) * self.HS)
		T, NW, H = self.torso_w, self.neck_w, {"Head": 1}
		add("trunk", Loft((0, 0), 0, [
			(-1.14, 1.73, 1.46, 0.13, 2.1, 0.5), (-1.04, 1.85, 1.3, 0.22, 2.15, 0.52), (-0.84, 1.93, 1.17, 0.295, 2.2, 0.53), (-0.56, 1.955, 1.06, 0.33, 2.2, 0.5),
			(-0.28, 1.95, 1.0, 0.35, 2.2, 0.47), (0.0, 1.955, 0.985, 0.355, 2.2, 0.46), (0.25, 1.975, 0.995, 0.335, 2.2, 0.46), (0.46, 1.98, 1.015, 0.3, 2.2, 0.47),
			(0.66, 1.96, 1.08, 0.26, 2.2, 0.47), (0.83, 1.86, 1.17, 0.205, 2.2, 0.48), (0.98, 1.68, 1.33, 0.11, 2.2, 0.5)], ends=(0.12, 0.12)), 0, T, "body")
		add("hump", ell((0, 0.36, 1.965), (0.13, 0.5, 0.165), rot_x(4)), 0.18, T, "body")  # the tall spines that carry the neck's muscles
		for s, sx in SIDES.items():
			fl, bl = f"LegF{s}_Upper", f"LegB{s}_Upper"
			add("blade", ell((sx * 0.16, 0.44, 1.72), (0.075, 0.13, 0.31), rot_x(24)), 0.1, {"Chest": 0.85, fl: 0.15}, "body")
			add("shoulder", ell((sx * 0.19, 0.63, 1.48), (0.09, 0.16, 0.25), rot_x(28)), 0.09, {"Chest": 0.7, fl: 0.3}, "body")
			add("triceps", ell((sx * 0.195, 0.52, 1.29), (0.09, 0.17, 0.19), rot_x(-22)), 0.07, {"Chest": 0.4, fl: 0.6}, "body")
			add("pectoral", ell((sx * 0.09, 0.8, 1.35), (0.1, 0.12, 0.17)), 0.08, {"Chest": 0.9, fl: 0.1}, "body")
			add("croup", ell((sx * 0.14, -0.68, 1.795), (0.15, 0.32, 0.16), rot_x(-5)), 0.1, {"Hips": 0.8, bl: 0.2}, "body")
			add("quarter", ell((sx * 0.175, -0.8, 1.52), (0.16, 0.29, 0.35), rot_x(6)), 0.09, {"Hips": 0.55, bl: 0.45}, "body")
			add("ham", ell((sx * 0.145, -0.955, 1.37), (0.125, 0.175, 0.33), rot_x(-3)), 0.07, {"Hips": 0.35, bl: 0.65}, "body")

			def fold(P, bl=bl):
				"""The skin in front of the thigh stays with the flank, or it tucks itself in when the leg swings forwards."""
				w = 0.7 * smoothstep(-0.52, -0.78, P[:, 1])
				return {"Hips": 1 - w, bl: w}
			add("stifle", ell((sx * 0.185, -0.73, 1.24), (0.115, 0.17, 0.25), rot_x(-18)), 0.09, fold, "body")
		# The neck as its nape and its throat, (y, z) from the root to the poll: the nape goes on from the hump in one line.
		nape = ((0.3, 1.86), (0.42, 2.03), (0.56, 2.105), (0.72, 2.165), (0.88, 2.265), (1.01, 2.42), (1.12, 2.6), (1.27, 2.68))
		throat = ((0.78, 1.2), (0.98, 1.4), (1.09, 1.6), (1.15, 1.8), (1.185, 2.0), (1.22, 2.2), (1.28, 2.38))
		wide = (0.225, 0.24, 0.23, 0.2, 0.17, 0.135, 0.09)
		a = 57.5
		o, d, up = np.array((0.62, 1.6)), np.array((math.cos(math.radians(a)), math.sin(math.radians(a)))), np.array((-math.sin(math.radians(a)), math.cos(math.radians(a))))
		keys = []
		for s0, w in zip(np.linspace(-0.2, 1.13, 7), wide):
			cut = lambda line: float(np.interp(s0, *zip(*[((np.array(p) - o) @ d, (np.array(p) - o) @ up) for p in line])))
			keys.append((float(s0), cut(nape), cut(throat), w, 2.2, 0.45))
		add("neck", Loft(tuple(o), a, keys, ends=(0.14, 0.07)), 0.15, NW, "body")
		add("head", Loft(self.HEAD0, self.HEAD_ANG, [
			(-0.06, -0.06, -0.24, 0.09, 2.3, 0.6), (0.04, 0.01, -0.36, 0.14, 2.3, 0.6), (0.14, 0.062, -0.45, 0.166, 2.4, 0.64), (0.25, 0.098, -0.5, 0.18, 2.3, 0.7), (0.345, 0.1, -0.505, 0.18, 2.3, 0.7),
			(0.45, 0.08, -0.48, 0.152, 2.3, 0.66), (0.56, 0.063, -0.447, 0.13, 2.3, 0.6), (0.67, 0.048, -0.41, 0.112, 2.3, 0.54), (0.77, 0.033, -0.368, 0.1, 2.3, 0.5),
			(0.86, 0.014, -0.328, 0.098, 2.3, 0.44), (0.93, -0.01, -0.295, 0.09, 2.3, 0.44), (0.98, -0.05, -0.25, 0.066, 2.3, 0.48)], ends=(0.05, 0.07), scale=self.HS), 0.05, self.jaw_w, "head")
		add("chin", ell(hp(0.9, -0.25), hs(0.06, 0.075, 0.045), HR), 0.03, self.jaw_w, "head")
		for sx in (-1, 1):
			add("jowl", ell(hp(0.33, -0.31, sx * 0.085), hs(0.06, 0.17, 0.165), HR), 0.04, self.jaw_w, "head")
			add("brow", ell(hp(0.315, 0.012, sx * 0.138), hs(0.05, 0.1, 0.04), HR), 0.03, H, "head")
			add("cheekbone", ell(hp(0.42, -0.17, sx * 0.122), hs(0.04, 0.16, 0.045), HR), 0.07, H, "head")
			add("pedicle", ell(hp(0.13, 0.06, sx * 0.12), hs(0.066, 0.07, 0.095), HR), 0.03, H, "head")
			add("lip", ell(hp(0.9, -0.145, sx * 0.055), hs(0.048, 0.078, 0.05), HR), 0.025, self.jaw_w, "head")
			add("nostril", ell(hp(0.92, -0.055, sx * 0.052), hs(0.036, 0.05, 0.042), HR), 0.02, H, "head")
		add("nose", ell(hp(0.932, -0.092), hs(0.062, 0.055, 0.075), HR), 0.03, H, "head")
		for s, sx in SIDES.items():
			a, _, R = self.ear(sx)
			add("ear", lambda P, a=a, R=R: sd_leaf(P, a, R, self.EAR["length"], self.EAR["prof"]), 0.025, {"Ear" + s: 1}, "ear")
		self.limbs(add, dict(arm=(0.15, 0.08), knee=0.078, cannon=0.05, fet=0.058, gaskin=(0.19, 0.078), hock=0.08, shank=0.054, w=0.88))
		for fb, L, x0 in (("F", self.FRONT, self.FX), ("B", self.BACK, self.BX)):
			fy, fz = L["foot"]
			for s, sx in SIDES.items():
				for k in (-1, 1):  # the dewclaws
					add("dew", ell((sx * x0 + k * 0.022, fy - 0.045, fz - 0.045), (0.017, 0.02, 0.03), rot_x(20)), 0.008, {f"Leg{fb}{s}_Hoof": 1}, "dew")
		t = [(0, *p) for p in self.TAIL]
		add("tail1", lambda P: sd_roundcone(P, t[0], t[1], 0.05, 0.042), 0.05, lambda P: (lambda w: {"Tail1": w, "Hips": 1 - w})(ramp(-P[:, 1], 1.1, 1.17)), "tail")
		add("tail2", lambda P: sd_roundcone(P, t[1], t[2], 0.042, 0.038), 0.03, {"Tail2": 1}, "tail")
		add("tail3", lambda P: sd_roundcone(P, t[2], t[3], 0.038, 0.018), 0.03, {"Tail3": 1}, "tail")

	# -- the mouth: a thin curved slit from the corners to the front, the palate arched over the tongue --
	def lips(self, P):
		"""For points in design units: t along the head, and how far they lie above the surface between the jaws (head units)."""
		t, f, x = self.head_coords(P)
		arch = 0.045 * np.clip(1 - (x / 0.06) ** 2, 0, 1) * smoothstep(self.CORNER, self.CORNER + 0.08, t) * smoothstep(0.97, 0.88, t)
		return t, f - np.interp(t, *self.MOUTH) - arch

	def jaw_w(self, P):
		"""Past the corner of the mouth all Head or all Jaw; behind it the cheek stretches."""
		t, u = self.lips(P)
		band = 0.004 + 0.3 * np.clip(self.CORNER - t, 0, 1)
		w = smoothstep(0.38, self.CORNER - 0.05, t) * smoothstep(band, -band, u)
		w = np.where(t > self.CORNER, u < 0, w)
		return {"Head": 1 - w, "Jaw": w}

	def solid(self, P):
		return super().sdf(P)

	def sdf(self, P):
		d = self.solid(P)
		t, u = self.lips(P / self.K)
		k = self.K * self.HS
		near = _len(P / self.K - self.hp(0.85, -0.15)) < 0.35
		d = np.where(near, np.maximum(d, np.minimum(self.SLIT - np.abs(u) * k, (t - self.CORNER) * k)), d)
		return np.maximum(d, -0.1 - P[:, 0]) if self.halved else d

	def shut(self, P):
		"""Points of the finished head (studs), lips together, for points of the meshed one."""
		t, u = self.lips(P / self.K)
		d = np.abs(u) * self.K * self.HS
		move = (self.SLIT + 0.004) * smoothstep(0.3, self.SLIT, d) * smoothstep(self.CORNER - 0.06, self.CORNER - 0.01, t) * (_len(P / self.K - self.hp(0.85, -0.15)) < 0.35)
		move = np.where(d < self.SLIT * 0.95, np.minimum(move, d), move)
		return P - (move * np.sign(u))[:, None] * self.HF

	halved = False  # while the skin is meshed: only the right half is needed

	def in_mouth(self, P):
		"""0..1 for points in studs: how surely they lie on the inside of the lips."""
		t, u = self.lips(P / self.K)
		near = (np.abs(u) * self.K * self.HS < self.SLIT * 3.2) & (t > self.CORNER - 0.02)  # (the thinned skin cuts across the arch)
		out = np.zeros(len(P))
		if near.any():
			out[near] = smoothstep(-0.012, -0.04, self.solid(P[near]))
		return out

	# -- parts drawn by hand --
	# The antler, metres from the burr: its axis (x out, y forwards, z up), how wide and thick it is there, and where its
	# front edge points. The first stations are the round beam, the rest the palm.
	AXIS = ((0, 0, -0.03), (0.02, -0.004, 0.03), (0.1, -0.03, 0.095), (0.24, -0.075, 0.15), (0.43, -0.15, 0.19), (0.68, -0.26, 0.26), (0.92, -0.38, 0.38), (1.12, -0.49, 0.55), (1.28, -0.57, 0.75))
	WIDE = ((0, 0.086), (1.0, 0.086), (2.0, 0.08), (3.0, 0.096), (4.0, 0.22), (5.0, 0.42), (6.0, 0.55), (7.0, 0.52), (8.0, 0.32))
	THICK = ((0, 0.086), (1.0, 0.086), (2.0, 0.078), (3.0, 0.072), (4.0, 0.055), (5.0, 0.05), (6.0, 0.044), (7.0, 0.038), (8.0, 0.032))
	LEAD = ((0, (0.0, 1.0, 0.1)), (3, (0.0, 1.0, 0.25)), (4, (-0.05, 0.85, 0.55)), (5, (-0.1, 0.6, 0.8)), (6.5, (-0.25, 0.42, 0.87)), (8, (-0.5, 0.35, 0.8)))
	# Points on the front edge: the stations (between which), length, direction at the root and at the tip, thickness.
	STATIONS = (0, 0.6, 1.1, 1.4, 1.7, 2.0, 2.3, 2.62, 3.0, 3.35, 3.7, 4.05, 4.4, 4.75, 5.1, 5.4, 5.75, 6.1, 6.4, 6.75, 7.1, 7.4, 7.7, 8.0)
	TINES = (
		(3, 0.3, (0.1, 1.0, 0.1), (-0.05, 0.6, 0.85), 0.027),
		(7, 0.36, (0.05, 0.9, 0.5), (-0.1, 0.3, 1.0), 0.028),
		(12, 0.7, (0.45, 0.6, 0.65), (-0.7, 0.2, 0.75), 0.04),
		(15, 0.76, (0.55, 0.35, 0.75), (-0.45, 0.0, 0.95), 0.04),
		(18, 0.72, (0.8, 0.25, 0.55), (-0.15, -0.15, 1.0), 0.038),
		(21, 0.68, (1.0, 0.1, 0.25), (0.25, -0.1, 0.95), 0.034),
	)
	LAST = (0.66, (0.95, -0.2, 0.1), (0.8, -0.1, 0.65), 0.036)  # the point at the end
	REARS = ((11, 0.2, (0.15, -0.8, -0.45), (0.3, -0.95, -0.1), 0.026), (19, 0.56, (0.6, -0.75, -0.25), (0.9, -0.35, 0.35), 0.031))  # and those behind

	def antler(self):
		"""The right antler in design units: (verts, triangles), and the lines (points, radii) through its beam and points."""
		if hasattr(self, "_antler"):
			return self._antler
		at = lambda keys, s: spline(s, list(keys))
		b = self.hp(0.115, 0.1, 0.128)
		axis = lambda s: b + np.array([spline(s, [(i, p[k]) for i, p in enumerate(self.AXIS)]) for k in range(3)])
		q = np.radians([157.5, 112.5, 67.5, 22.5, -22.5, -67.5, -112.5, -157.5])
		round_ = np.stack([np.cos(q), np.sin(q)], 1)
		flat = np.array([(-1, 0.32), (-0.42, 0.95), (0.3, 1.0), (1, 0.42), (1, -0.42), (0.3, -1.0), (-0.42, -0.95), (-1, -0.32)])
		S = np.array(self.STATIONS, float)
		rings, axes = [], []
		used = {i for i, *_ in self.TINES} | {i + 1 for i, *_ in self.TINES} | {i + 2 for i, *_ in self.TINES}
		for i, s in enumerate(S):
			c, d = axis(s), unit(axis(min(s + 0.05, 8)) - axis(max(s - 0.05, 0)))
			lead = np.array([at([(k, v[j]) for k, v in self.LEAD], s) for j in range(3)])
			lead = unit(lead - (lead @ d) * d)
			up = np.cross(lead, d)  # the hollow side of the palm, forwards and in
			w, h = at(self.WIDE, s) / 2, at(self.THICK, s) / 2
			k = smoothstep(2.2, 4.0, s)
			sec = mix(round_, flat, float(k))
			A, B = sec[:, 0] * w, sec[:, 1] * h
			A = A + 0.12 * w * k
			if i not in used and s > 3:  # drawn in between the points
				A = np.where(A > 0.9 * w, A - 0.018, A)
			B = B - 0.16 * w * k * (1 - (sec[:, 0]) ** 2) * 2  # dished
			rings.append(c + A[:, None] * lead + B[:, None] * up)
			axes.append((c, lead, up, w))
		V, F = [], []
		n, m = 8, len(S)
		V = [p for r in rings for p in r]
		drop = {(i + j, 3) for i, *_ in self.TINES for j in (0, 1)} | {(i + j, 7) for i, *_ in self.REARS for j in (0, 1)}
		F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(m - 1) for i in range(n) if (k, i) not in drop]
		F.append(tuple(reversed(range(n))))
		lines = [(np.array([a[0] for a in axes]), np.array([0.5 * (at(self.WIDE, s) + at(self.THICK, s)) / 2 for s in S]))]

		def tine(loop, L, d0, d1, r):
			"""A point grown from a loop of vertices, bending from d0 to d1."""
			base = np.array([V[i] for i in loop])
			c = base.mean(0)
			d0, d1 = unit(d0), unit(d1)
			path, dirs = [c], [d0]
			N = 24
			for j in range(N):
				d = unit(d0 + (d1 - d0) * (j + 0.5) / N)
				path.append(path[-1] + d * L / N)
				dirs.append(d)
			path = np.array(path)
			prev = list(loop)
			for share, size in ((0.2, 1.3), (0.5, 0.92), (0.8, 0.5)):
				j = round(N * share)
				p, d = path[j], dirs[j]
				off = base - c
				off = off - np.outer(off @ d, d)
				# round it off from the root's flat outline
				u1 = unit(off[0] - off[len(loop) // 2])
				u2 = np.cross(d, u1)
				ang = np.arctan2(off @ u2, off @ u1)
				turn = np.sign(np.sum(np.sin(np.diff(np.append(ang, ang[0])))))
				even = ang[0] + turn * TAU * np.arange(len(loop)) / len(loop)
				even += np.angle(np.exp(1j * (ang - even)).mean())
				ring = p + r * size * (np.cos(even)[:, None] * u1 + np.sin(even)[:, None] * u2)
				if share < 0.3:
					ring = p + 0.35 * off + 0.65 * (ring - p)
				k = len(V)
				V.extend(ring)
				new = list(range(k, k + len(loop)))
				F.extend((prev[i], prev[(i + 1) % len(loop)], new[(i + 1) % len(loop)], new[i]) for i in range(len(loop)))
				prev = new
			V.append(path[-1])
			F.extend((prev[i], prev[(i + 1) % len(loop)], len(V) - 1) for i in range(len(loop)))
			lines.append((path[::3], np.linspace(1.3 * r, 0.1 * r, len(path[::3]))))
		for i, *rest in self.TINES:
			tine([i * n + 3, (i + 0) * n + 4, (i + 1) * n + 4, (i + 2) * n + 4, (i + 2) * n + 3, (i + 1) * n + 3][::1], *rest)
		for i, *rest in self.REARS:
			tine([i * n + 7, i * n, (i + 1) * n, (i + 2) * n, (i + 2) * n + 7, (i + 1) * n + 7], *rest)
		tine([(m - 1) * n + j for j in range(n)], *self.LAST)
		T = []
		for f in F:
			T += [(f[0], f[j], f[j + 1]) for j in range(1, len(f) - 1)]
		V, T = outwards(V, T)
		self._antler = V, T, lines
		return self._antler

	def burr(self):
		"""The coronet at the root of the right antler: a smooth, slightly flared ring round the beam."""
		pts = self.antler()[2][0][0]
		c, d = pts[1], unit(pts[2] - pts[0])
		u = unit(np.cross((1.0, 0, 0), d))
		v = np.cross(d, u)
		a = np.arange(16) * TAU / 16
		way = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
		return outwards(*tube([c + d * h + way * r * (1 + 0.035 * np.sin(3 * a + 1))[:, None] for h, r in ((-0.026, 0.034), (-0.013, 0.052), (0.001, 0.059), (0.013, 0.051), (0.025, 0.035))]))

	def claws(self):
		"""The cloven hooves of the right legs: two claws to a foot, flat towards each other, pointed in front."""
		out = []
		hh = self.HOOF[0]
		plan = np.array([(0.05, -0.92), (0.62, -0.8), (0.86, -0.1), (0.74, 0.62), (0.3, 1.12), (0.04, 0.95)])  # from the cleft, forwards
		for L, x0 in ((self.FRONT, self.FX), (self.BACK, self.BX)):
			for k in (-1, 1):
				rings = []
				for z, r, lean in ((0.0, 1.0, 0.0), (0.6 * hh, 0.8, -0.018), (1.25 * hh, 0.42, -0.04)):
					q = plan * (0.075, 0.092) * r
					rings.append([(x0 + k * (x + 0.004 * (z == 0)), L["ground"] + 0.004 + y + lean, z) for x, y in q])
				V, F = tube(rings)
				F += [(0, j + 1, j) for j in range(1, 5)]
				out.append((*outwards(V, F), CLAW))
		return out

	def teeth(self):
		"""The front teeth of the lower jaw, on the right side: one low, even row round the front."""
		rings = []
		for i, x in enumerate((0.0, 0.021, 0.039, 0.052, 0.058)):
			ts = np.linspace(0.8, 1.02, 221)  # just inside the edge of the lower lip
			fs = np.interp(ts, *self.MOUTH) - 0.02
			t = float(ts[np.nonzero(self.solid(self.K * np.array([self.hp(a, b, x) for a, b in zip(ts, fs)])) < 0)[0][-1]]) - (0.02 if i < 3 else 0.026)
			f = float(np.interp(t, *self.MOUTH))
			high = (0.042, 0.042, 0.04, 0.034, 0.02)[i]
			back = unit(np.array((0.4 * x, 0.02))) * 0.012  # inwards
			c = lambda k, df: self.hp(t - k * back[1], f + df, max(x - k * back[0], 0.0) * self.HS)
			rings.append([c(0.1, -0.004), c(0.15, high), c(0.75, high - 0.002), c(1, -0.01)])
		V, F = tube(rings)
		F.append((16, 17, 18, 19))
		return [(*outwards(V, F), TOOTH)]

	def ear_mesh(self):
		"""The right ear: a leaf rolled up at its root, closed at the back and hollow in front, with a thin smooth edge."""
		a, _, R = self.ear(1)
		E, rings = self.EAR, []
		for t in (-0.12, 0.04, 0.16, 0.28, 0.41, 0.54, 0.67, 0.79, 0.89, 0.96):
			w, h = (spline(t, list(zip(E["prof"][0], v))) for v in E["prof"][1:])
			open_ = float(smoothstep(0.02, 0.3, t))
			ring = []
			for q in (180, 216, 252, 288, 324, 360):  # the back, from edge to edge
				ring.append((w * math.cos(math.radians(q)), h * math.sin(math.radians(q))))
			for x in (0.62, 0.0, -0.62):  # the inside
				y = math.sqrt(1 - x * x)
				ring.append((w * x, h * mix(y, 0.22 - 0.86 * y, open_)))
			bend = -0.05 * t * t  # the tip leans back a little
			rings.append([a + R @ np.array([x, y + bend, t * E["length"]]) for x, y in ring])
		return outwards(*tube(rings, a + R @ np.array([0, -0.05, E["length"]])))

	def extra(self):
		out = [(*self.ear_mesh(), BODY)] + [(*self.antler()[:2], ANTLER), (*self.burr(), ANTLER)] + self.claws() + self.teeth()
		return [([np.array(v) * self.K for v in V], F, kind) for V, F, kind in out]

	# -- the eyes: a ball under a rim of skin with an almond opening; the lids slide out from under the rim --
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

	def eye_rim(self, V, F, kind, reach=1.06):
		"""Skin round the right eye drawn ring by ring, from the edge of a hole in the coarse skin to the opening."""
		e, n = self.eyes["R"], 20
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
		out = [kind[t[0]] == BODY and all(close[i] for i in t) and far(flat[list(t)]) < reach for t in F]
		edges = {(t[i], t[(i + 1) % 3]) for t, o in zip(F, out) if o for i in range(3)}
		after = {a: b for a, b in edges if (b, a) not in edges}
		loop = [next(iter(after))]
		while after[loop[-1]] != loop[0]:
			loop.append(after[loop[-1]])
		assert len(loop) == len(after), "the hole round the eye isn't one loop"
		whole = V, F, kind
		V, F, kind = list(V), [t for t, o in zip(F, out) if not o], list(kind)

		def skin(x, y):
			"""The height (eye radii) of the skin over a point of the plane across the eye."""
			h = np.linspace(-1.5, 2.5, 401)
			d = self.solid(c + r * (x * s + y * up + h[:, None] * aim))
			return float(h[np.nonzero(d < 0)[0][-1]])
		for i in loop:  # no notch may reach in to the opening
			far_ = np.linalg.norm(flat[i])
			if far_ < 1.32:
				flat[i] *= 1.32 / far_
				x, y = flat[i] * (1.75, 1.45)
				V[i] = tuple(map(float, c + r * (x * s + y * up + skin(x, y) * aim)))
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
			kind += [BODY] * n
		for a, b in zip(ids, ids[1:]):
			for i in range(n):
				j = (i + 1) % n
				F += [(a[i], a[j], b[j]), (a[i], b[j], b[i])]
		# Between the hole's edge and the outer ring: the shortest edges across that leave no triangle folded over.
		ang = lambda p: math.atan2(p[1], p[0])
		turned = lambda a, b: (b - a + math.pi) % TAU - math.pi
		if sum(turned(ang(flat[a]), ang(flat[b])) for a, b in zip(loop, loop[1:] + loop[:1])) < 0:
			loop = loop[::-1]
		m, best = len(loop), None

		def cost(p, q, r):
			"""Of a flat triangle: high when it is turned over or no more than a sliver."""
			area = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
			return 100.0 * (area < 0.002) + np.linalg.norm(p - r) + np.linalg.norm(q - r)
		for start in range(m):
			turn = loop[start:] + loop[:start + 1]
			A2, B2 = [flat[i] for i in turn], [p / (1.75, 1.45) for p in (*edge, edge[0])]
			ways = {(0, 0): (0.0, None)}
			for i in range(m + 1):
				for j in range(n + 1):
					W = [(ways[i - 1, j][0] + cost(A2[i - 1], A2[i], B2[j]), (i - 1, j))] if i else []
					W += [(ways[i, j - 1][0] + cost(A2[i], B2[j], B2[j - 1]), (i, j - 1))] if j else []
					if W:
						ways[i, j] = min(W)
			if best is None or ways[m, n][0] < best[0]:
				best = ways[m, n][0], ways, turn
		if best[0] > 100 and reach < 1.6:  # the hole's edge doubles back on itself: a slightly larger one
			return self.eye_rim(*whole, reach + 0.05)
		at, (_, ways, turn) = (m, n), best
		while at != (0, 0):
			i, j = was = ways[at][1]
			F.append((turn[i], turn[i + 1] if at[0] > i else ids[0][(j + 1) % n], ids[0][j % n]))
			at = was
		used = np.zeros(len(V), bool)
		used[[i for t in F for i in t]] = True
		new = np.cumsum(used) - 1
		return [v for v, u in zip(V, used) if u], [tuple(int(new[i]) for i in t) for t in F], [k for k, u in zip(kind, used) if u]

	def mesh_half(self):
		"""The right half, thinned out and mirrored, as in savannah_hoofed.py; but the head and the lower legs keep more of
		their triangles than the flanks, which lie under the fur."""
		verts, quads = surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		bm = bmesh.new()
		bm.from_mesh(me)
		bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
		bm.to_mesh(me)
		bm.free()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / 2 / sum(len(p.vertices) - 2 for p in me.polygons)
		mod.use_collapse_triangulate = True
		at = np.array([v.co[:] for v in me.vertices]) / self.K
		t, f, _ = self.head_coords(at)
		fine = np.maximum(smoothstep(0.0, 0.15, t) * smoothstep(-0.65, -0.5, f), 0.6 * smoothstep(1.0, 0.8, at[:, 2]))
		group = ob.vertex_groups.new(name="thin")
		for i, w in enumerate(1 - 0.85 * fine - 0.11 * smoothstep(0.78, 0.88, t)):
			group.add([i], float(w), "REPLACE")
		mod.vertex_group = "thin"
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		bm = bmesh.new()
		bm.from_mesh(me2)
		for v in bm.verts:
			if v.is_boundary:
				v.co.x = 0.0
			v.co.x, v.co.z = max(v.co.x, 0.0), max(v.co.z, 0.0)
		bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
		bmesh.ops.triangulate(bm, faces=bm.faces[:])
		for _ in range(4):  # the thinning can leave a tiny fold in the smooth face: iron it out
			bm.normal_update()
			t, f, _ = self.head_coords(np.array([v.co[:] for v in bm.verts]) / self.K)
			for v, face in zip(bm.verts, (t > 0.4) & (t < 0.72) & (f > -0.2)):
				if face and not v.is_boundary and min(q.normal.dot(v.normal) for q in v.link_faces) < 0.7:
					v.co = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
		bm.verts.index_update()
		V = [tuple(v.co[:]) for v in bm.verts]
		seen = {}
		for f in bm.faces:
			seen.setdefault(frozenset(v.index for v in f.verts), tuple(v.index for v in f.verts))
		F = [f for f in seen.values() if max(V[i][0] for i in f) > 1e-6]
		bm.free()
		bpy.data.objects.remove(ob)
		V, F, kind = self.eye_rim(V, F, [BODY] * len(V))
		for ev, ef, mark in self.extra():
			F += [tuple(len(V) + i for i in f) for f in ef]
			V += [tuple(float(x) for x in v) for v in ev]
			kind += [mark] * len(ev)
		n0 = len(V)
		ev, ef, ek = self.eye_mesh(self.eyes["R"])
		F += [tuple(n0 + i for i in f) for f in ef]
		V += [tuple(float(x) for x in v) for v in ev]
		kind += list(ek)
		self.half = (V, F, np.array(kind))
		V, k = list(V), list(kind)
		n, other = len(V), {}
		for i in range(n):
			if V[i][0] == 0.0 and i < n0:
				other[i] = i
			else:
				other[i] = len(V)
				V.append((-V[i][0], *V[i][1:]))
				k.append(kind[i])
		self.kind = np.array(k)
		self.side = np.array(["" if k == BODY or k >= ANTLER else "R" if i < n else "L" for i, k in enumerate(k)])
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F + [tuple(other[i] for i in f[::-1]) for f in F])
		assert not me.validate(), "the mesh has doubled faces"
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def build_mesh(self):
		self.halved, self.LO = True, (-0.2, *self.LO[1:])
		ob = self.mesh_half()
		self.halved = False
		n = np.bincount([self.kind[p.vertices[0]] for p in ob.data.polygons], minlength=7)
		print("triangles: skin %d, eyes %d, lids %d + %d, antlers %d, hooves %d, teeth %d" % tuple(n))
		return ob

	def unwrap_half(self, ob, kind):
		"""As in savannah_hoofed.py, with the antler, the hooves, the teeth and both sides of the mouth on their own too."""
		me = ob.data
		co = np.array([p.center[:] for p in me.polygons])
		nz = np.array([p.normal[:] for p in me.polygons]) @ self.HF
		kinds = np.array([kind[p.vertices[0]] for p in me.polygons])
		region = self.regions(co)
		mouth = self.in_mouth(co) > 0.3
		group = np.where(np.isin(region, ["tail", "ear"]), region, "body")
		group = np.where(mouth, np.where(nz > 0, "tongue", "palate"), group)
		group = np.where((kinds > 0) & (kinds < 4), "eye", group)
		for k, g in ((ANTLER, "antler"), (CLAW, "claw"), (TOOTH, "tooth")):
			group = np.where(kinds == k, g, group)
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for g in np.unique(group):
			me.polygons.foreach_set("select", group == g)
			me.update()
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.mesh.select_mode(type="FACE")
			bpy.ops.uv.smart_project(angle_limit=math.radians(67 if g == "body" else 60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		me.calc_loop_triangles()
		more = dict(antler=0.75, claw=1.0, tooth=1.5, tongue=1.5, palate=1.5, ear=1.3, eye=3.0)
		for g in np.unique(group):
			flat = real = 0.0
			for t in me.loop_triangles:
				if group[t.polygon_index] == g:
					a, b, c = (uv[li].uv for li in t.loops)
					flat += abs((b - a).cross(c - a)) / 2
					real += t.area
			k = math.sqrt(real / flat)
			for p in me.polygons:
				if group[p.index] == g:
					s = k * (self.uv_scale(co[p.index]) if g == "body" else 1.8 if g == "eye" and kind[p.vertices[0]] != 1 else more.get(g, 1.0))
					for li in p.loop_indices:
						uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, shape_method="CONCAVE", margin_method="FRACTION", margin=0.003)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- coat --
	COATS = {
		"Chestnut": dict(coat=rgb(150, 92, 56), back=rgb(112, 64, 40), hump=rgb(92, 54, 36), mane=rgb(94, 58, 40), pale=rgb(212, 180, 140), leg=rgb(116, 78, 54), face=rgb(128, 82, 54), nose=rgb(48, 38, 37),
			inner=rgb(214, 186, 160), hoof=rgb(56, 46, 43), antler=rgb(132, 98, 68), root=rgb(88, 62, 44), tip=rgb(204, 182, 150), lid=rgb(170, 122, 86)),
		"Dark": dict(coat=rgb(78, 58, 48), back=rgb(54, 41, 37), hump=rgb(44, 34, 32), mane=rgb(46, 36, 33), pale=rgb(146, 122, 100), leg=rgb(62, 48, 42), face=rgb(70, 53, 45), nose=rgb(32, 27, 28),
			inner=rgb(160, 134, 116), hoof=rgb(40, 34, 34), antler=rgb(112, 84, 62), root=rgb(66, 48, 38), tip=rgb(190, 168, 138), lid=rgb(116, 92, 78)),
		"Dun": dict(coat=rgb(198, 162, 114), back=rgb(168, 128, 84), hump=rgb(76, 52, 40), mane=rgb(222, 194, 150), pale=rgb(238, 220, 186), leg=rgb(164, 130, 94), face=rgb(172, 136, 96), nose=rgb(52, 42, 40),
			inner=rgb(236, 212, 184), hoof=rgb(66, 54, 48), antler=rgb(146, 112, 78), root=rgb(98, 72, 52), tip=rgb(214, 194, 162), lid=rgb(210, 176, 132), stripe=rgb(70, 48, 38)),
		"White": dict(coat=rgb(240, 228, 208), back=rgb(222, 210, 190), hump=rgb(212, 196, 172), mane=rgb(224, 210, 188), pale=rgb(250, 246, 238), leg=rgb(226, 214, 198), face=rgb(232, 220, 204), nose=rgb(150, 112, 104),
			inner=rgb(238, 206, 192), hoof=rgb(140, 118, 100), antler=rgb(178, 146, 108), root=rgb(130, 98, 70), tip=rgb(230, 214, 186), lid=rgb(202, 180, 156)),
	}

	def eye_look(self, variant):
		return dict(super().eye_look(variant), lid_rgb=self.COATS[variant]["lid"])

	def flow(self, P, region):
		"""The way the hair lies, for points in design units: back from the nose, back and down along the body, down the
		throat and the legs."""
		y, z = P[:, 1], P[:, 2]
		f = np.tile([0.0, -1.0, -0.3], (len(P), 1))
		f[:, 2] -= 0.9 * smoothstep(1.75, 1.25, z)
		nd = np.array([0, *(np.array(self.POLL) - self.NAPE)])
		nd = nd / np.linalg.norm(nd)
		s = (P - np.array([0, *self.NAPE])) @ nd
		front = (P - np.array([0, *self.NAPE])) @ np.array([0, nd[2], -nd[1]])  # out of the throat
		neck = smoothstep(-0.12, 0.2, s) * smoothstep(0.35, 0.6, y)
		f = mix(f, mix(np.array([0, -0.75, -0.65]), np.array([0, -0.18, -1.0]), smoothstep(-0.2, 0.2, front)), neck)
		f = mix(f, np.array([0, -0.1, -1.0]), smoothstep(0.75, 0.95, y) * smoothstep(1.9, 1.6, z))  # the breast
		under = (region == "body") * smoothstep(1.25, 1.12, z) * smoothstep(0.75, 0.55, y)
		f = mix(f, np.array([0, -1.0, -0.4]), under)
		f = np.where(np.isin(region, ["leg", "hoof", "dew"])[:, None], (0, -0.15, -1), f)
		f = np.where((region == "head")[:, None], -self.HD + 0.25 * self.HF, f)
		f = np.where((region == "tail")[:, None], (0, -0.12, -1), f)
		return np.where((region == "ear")[:, None], (1, -0.4, 0.2) * np.sign(P[:, :1] + 1e-9) ** np.array([1, 0, 0]), f)

	def coat_detail(self, P, N, region):
		"""Hair in single strands and in locks (-1..1), and the shade in the creases (0..1); the same for every colour."""
		def make():
			q = P / self.K
			f = self.flow(q, region)
			lay = 0.35 * (noise(q * 5, 3))[:, None] * np.cross(N, f)  # no two locks lie quite the same way
			f = f + lay
			return fur_strands(q, N, f, 0.008, 0.07), fur_strands(q, N, f, 0.024, 0.2), self.occlusion(P, N, (0.1, 0.25, 0.5))
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			cache[len(P)] = make()
		return cache[len(P)]

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.on = K[K != Z.EYE]
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		on = self.on if len(self.on) == len(P) else np.zeros(len(P), int)
		fine, clump, crease = self.coat_detail(P, N, region)
		mouth = self.in_mouth(P)
		q = self.shut(P) / self.K
		x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
		n = len(P)
		t, f, hx = self.head_coords(q)
		hx = np.abs(hx)
		head, body, leg = region == "head", region == "body", np.isin(region, ["leg", "hoof", "dew"])
		rag = 0.65 * clump + 0.35 * fine  # edges between colours end in hairs
		inward = -N[:, 0] * np.sign(q[:, 0])
		soft = noise(q * 2.2, 5)
		nd = unit(np.array(self.POLL) - self.NAPE)
		s = (q[:, 1:] - np.array(self.NAPE)) @ nd
		out = (q[:, 1:] - np.array(self.NAPE)) @ np.array([nd[1], -nd[0]])
		neck = smoothstep(-0.05, 0.25, s + 0.05 * rag) * smoothstep(0.4, 0.6, y) * ~leg
		k = smoothstep(-0.06, 0.14, t + 0.06 * rag) * smoothstep(-0.66, -0.48, f - 0.35 * np.clip(0.2 - t, 0, 1) + 0.05 * rag) * (head | (body & (s > 0.45)))  # the face, 0..1

		col = np.tile(C["coat"], (n, 1))
		col = mix(col, C["back"], 0.85 * smoothstep(1.66, 1.9, z + 0.05 * rag))
		low = smoothstep(1.3, 1.1, z + 0.05 * rag) * body
		col = mix(col, C["pale"], 0.7 * low * smoothstep(0.9, 0.7, y) * smoothstep(-0.8, -0.6, y + 0.05 * rag))
		col = mix(col, C["leg"], leg * smoothstep(1.2, 0.85, z + 0.05 * rag))
		col = mix(col, C["pale"], 0.55 * leg * smoothstep(0.2, 0.75, inward + 0.12 * rag) * smoothstep(0.4, 0.75, z))
		mane = neck * smoothstep(-0.12, 0.12, out + 0.04 * rag)
		mane = np.maximum(mane, body * smoothstep(0.78, 0.92, y + 0.03 * rag) * smoothstep(1.25, 1.45, z) * smoothstep(2.0, 1.8, z))
		col = mix(col, C["mane"], 0.9 * mane)
		hump = np.exp(-(((y - 0.42) / 0.42) ** 2) ** 1.2) * smoothstep(1.86, 2.0, z + 0.04 * rag) * body
		nape = neck * smoothstep(-0.08, -0.2, out + 0.03 * rag)
		col = mix(col, C["hump"], np.maximum(0.9 * hump, 0.5 * nape))
		if "stripe" in C:  # from the hump down behind the shoulder, and a shorter one in front of it
			at = np.interp(z, (1.2, 1.5, 1.8, 2.05), (0.2, 0.2, 0.26, 0.38))
			w = np.interp(z, (1.2, 1.4, 1.75, 2.05), (0.0, 0.045, 0.085, 0.16))
			col = mix(col, C["stripe"], 0.92 * body * smoothstep(1.2, 1.55, z + 0.05 * rag) * smoothstep(1.35, 0.6, np.abs(y - at + 0.02 * rag + 0.03 * soft) / np.maximum(w, 1e-3)) * smoothstep(0.004, 0.02, w))
			ring = np.abs(s - 0.2 + 0.25 * out + 0.015 * rag + 0.02 * soft)
			col = mix(col, C["stripe"], 0.7 * ~head * ~leg * smoothstep(0.5, 0.62, y) * smoothstep(0.075, 0.03, ring) * smoothstep(0.1, -0.16, out + 0.03 * rag))
		# The pale rump round the tail.
		half = np.interp(z, (1.3, 1.5, 1.68, 1.82, 1.88), (0.09, 0.15, 0.18, 0.15, 0.06))
		rump = smoothstep(half + 0.02, half - 0.02, x + 0.02 * rag) * smoothstep(-0.95, -1.03, y - 0.15 * (z - 1.6)) * smoothstep(1.22, 1.36, z) * (body | leg)
		col = mix(col, C["pale"], 0.92 * rump)
		tail = region == "tail"
		col = mix(col, C["pale"], tail * smoothstep(0.1, 0.5, N[:, 1]))
		col = mix(col, C["back"], 0.8 * tail * smoothstep(0.3, -0.2, N[:, 1]))

		# The face: darker down the nose, paler round the eyes, on the cheeks, the lips, the chin and the throat behind it.
		hc = np.tile(C["face"], (n, 1))
		hc = mix(hc, C["hump"], 0.5 * smoothstep(-0.07, 0.03, f + 0.02 * rag) * smoothstep(0.3, 0.55, t) * smoothstep(0.93, 0.84, t))
		hc = mix(hc, C["hump"], 0.4 * smoothstep(0.075, 0.02, hx + 0.012 * rag) * smoothstep(0.3, 0.16, t) * smoothstep(-0.02, 0.03, f))  # the crown
		hc = mix(hc, C["pale"], 0.45 * smoothstep(-0.2, -0.36, f + 0.03 * rag) * smoothstep(0.1, 0.35, t))
		lips = smoothstep(0.79, 0.89, t - 0.35 * np.clip(f + 0.12, -0.1, 0.2) + 0.012 * rag)
		hc = mix(hc, C["pale"], 0.8 * np.maximum(lips, smoothstep(0.7, 0.8, t + 0.015 * rag) * smoothstep(-0.2, -0.27, f + 0.012 * rag)))
		# Bare skin only at the tip: broad above, narrow where it runs down to the lip.
		wide = np.interp(f, (-0.165, -0.14, -0.11, -0.07, -0.03, 0.0), (0.014, 0.026, 0.054, 0.08, 0.082, 0.06))
		line = np.array([(0.036, -0.092), (0.046, -0.078), (0.06, -0.066), (0.074, -0.066), (0.084, -0.076)])
		hole = sd_polyline(np.stack([hx, f, 0 * f], 1), np.c_[line, 0 * line[:, 0]], np.array([0.015, 0.013, 0.009, 0.0065, 0.004]), 9)[0]
		nose = smoothstep(0.012, -0.006, np.minimum(np.maximum(hx - wide, np.abs(f + 0.082) - 0.083), hole - 0.012) + 0.002 * rag) * smoothstep(0.875, 0.895, t)
		near = np.full(n, 9.0)
		rho, duct = near.copy(), near.copy()
		for e in self.eyes.values():
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 6 * e["r"])
			a, b, d, o = self.eye_plane(P[mine], e)
			near[mine] = np.hypot(a / 1.25, b)
			rho[mine] = np.where(d > 0, o, 9)
			c = np.clip((a - 0.9) / 0.8, 0, 1)  # the gland runs forwards and down from the front corner, and fades
			duct[mine] = np.where(d > 0, np.hypot(np.maximum(np.maximum(0.9 - a, a - 1.7), 0), b + 0.3 * c + 0.2 * c * c) / (0.34 - 0.1 * c) + 0.6 * c, 9)
		hc = mix(hc, C["pale"], 0.5 * smoothstep(2.1, 1.1, near + 0.3 * rag))
		hc = mix(hc, C["nose"], 0.65 * smoothstep(1.5, 0.1, duct))
		hc = mix(hc, C["nose"] * 0.6, 0.95 * smoothstep(1.28, 1.1, rho))
		col = mix(col, hc, k)

		# Hair by hair, soft light, and the shade in the folds.
		amount = np.where(head, 0.55, np.where(leg, 0.6, 1.0)) * (1 - k * nose)
		col = col * (1 + amount * (0.1 * fine + 0.13 * clump) + 0.03 * soft)[:, None]
		col = self.torso_shade(col, N) * (1 - 0.36 * crease * (region != "ear"))[:, None]
		col = mix(col, C["nose"] * (1 + 0.25 * smoothstep(0.1, 0.9, N[:, 2]))[:, None], k * nose)
		# The nostrils: two commas, round next to the middle, with a tail that curls up and out to the side.
		col = mix(col, C["nose"] * 0.25, 0.97 * smoothstep(0.004, -0.004, hole) * smoothstep(0.85, 0.88, t) * head)
		# The line between the lips, soft towards the corner.
		m = np.abs(f - np.interp(t, *self.MOUTH))
		col = mix(col, C["nose"] * 0.7, 0.8 * head * smoothstep(0.013, 0.004, m) * smoothstep(self.CORNER - 0.015, self.CORNER + 0.05, t))
		col = self.paint_ears(col, q, N, region, C["face"], C["inner"], C["back"], C["back"], rim=0.45, lines=0.25)
		col = mix(col, C["hoof"], (region == "dew") * 0.9)
		col = np.where((leg & (z < 0.2))[:, None], mix(col, C["hoof"] * 1.1, smoothstep(0.135, 0.115, z)), col)

		# Inside the mouth: the pad above, the tongue below, dark at the back.
		up = N @ self.HF
		pink, tongue, dark = rgb(176, 112, 108), rgb(190, 108, 110), rgb(62, 30, 34)
		c = np.where((up > 0)[:, None], mix(pink * 0.85, tongue, smoothstep(0.062, 0.045, hx)), mix(pink, pink * 1.12, smoothstep(0.86, 0.93, t)))
		c = mix(c, dark, 0.85 * smoothstep(self.CORNER + 0.1, self.CORNER, t))
		col = mix(col, c, mouth)

		a = on == ANTLER
		if a.any():
			col[a] = self.paint_antler(P[a], N[a], C)
		a = on == CLAW
		col[a] = C["hoof"] * (0.85 + 0.3 * smoothstep(0, self.HOOF[0], z[a]))[:, None]
		a = on == TOOTH
		col[a] = mix(rgb(196, 170, 128), rgb(238, 228, 204), smoothstep(-0.18, -0.13, f[a]))
		return col

	def paint_antler(self, P, N, C):
		"""Smooth bone with a few soft streaks along the palm: dark at the burr, worn pale at the tips."""
		def make():
			q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
			q = q / self.K
			_, _, lines = self.antler()
			best, along = np.full(len(q), 9.0), np.zeros(len(q))
			for i, (pts, rad) in enumerate(lines):
				d, seg, tt = sd_polyline(q, pts, rad, 9)
				s = (seg + tt) / (len(pts) - 1)
				hit = d < best
				best = np.where(hit, d, best)
				along = np.where(hit, 0.0 if i == 0 else s, along)
			b = lines[0][0][1]
			# A few broad streaks that fan out from the root of the palm into the points.
			root, end = lines[0][0][7], lines[0][0][-1]
			fwd, out = unit(np.array((-0.1, 0.6, 0.8))), unit(end - root)
			out = unit(out - (out @ fwd) * fwd)
			w = q - (root - 0.25 * out)
			ang = np.arctan2(w @ fwd, w @ out)
			streak = noise(np.stack([ang * 5.5, np.full(len(q), 0.37), np.full(len(q), 0.61)], 1), 4)
			return along, _len(q - b), streak * smoothstep(0.3, 0.75, _len(q - root)), noise(q * 2.2, 9)
		tip, far, grain, soft = self.__dict__.setdefault("_bone", {}).setdefault(len(P), None) or self._bone.__setitem__(len(P), make()) or self._bone[len(P)]
		col = np.tile(C["antler"], (len(P), 1))
		col = mix(col, C["root"], 0.9 * smoothstep(0.55, 0.05, far))
		col = mix(col, C["tip"], 0.95 * smoothstep(0.35, 0.95, tip))
		return col * (1 + 0.13 * grain + 0.035 * soft - 0.08 * smoothstep(0.1, -0.9, N[:, 2]))[:, None]

	def make_texture(self, raster, variant, folder):
		"""The usual picture in steps of 4 per channel: nobody sees that in hair, and the file is half as big."""
		paint = self.paint_all
		self.paint_all = lambda *a: (np.floor(np.clip(paint(*a), 0, 1) * 63.99) * 4 + 2) / 255
		try:
			path = super().make_texture(raster, variant, folder)
			with Image.open(path) as im:
				im.load()
			im.convert("RGB").save(path, optimize=True)
			return path
		finally:
			del self.paint_all

	# -- fur --
	def hair(self, P, N):
		"""For points on the skin (studs): the length of the hair in design units (0: painted hair only) and how it lies."""
		region = self.regions(P)
		q = P / self.K
		x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
		nd = unit(np.array(self.POLL) - self.NAPE)
		s = (q[:, 1:] - np.array(self.NAPE)) @ nd
		out = (q[:, 1:] - np.array(self.NAPE)) @ np.array([nd[1], -nd[0]])
		body, leg, tail = region == "body", region == "leg", region == "tail"
		neck = body * smoothstep(-0.05, 0.2, s) * smoothstep(0.4, 0.6, y)
		throat = np.maximum(neck * smoothstep(-0.02, 0.14, out), body * smoothstep(0.8, 0.93, y) * smoothstep(1.2, 1.35, z) * smoothstep(1.9, 1.75, z))
		hump = body * smoothstep(1.9, 2.02, z) * smoothstep(-0.25, 0.25, y) * smoothstep(0.85, 0.65, y)
		nape = neck * smoothstep(-0.1, -0.2, out)
		belly = body * smoothstep(1.26, 1.15, z) * (N[:, 2] < 0.1) * smoothstep(0.85, 0.7, y)
		rump = body * smoothstep(-0.98, -1.06, y) * smoothstep(1.35, 1.5, z)
		L = np.where(body, 0.095, 0.0) + 0.105 * throat + 0.035 * hump + 0.03 * nape - 0.015 * belly - 0.02 * rump
		L = np.where(leg & (z > 0.95), 0.05 + 0.035 * smoothstep(0.95, 1.25, z), L)
		L = np.where(tail, 0.045, L)
		t, f, _ = self.head_coords(q)
		cheek = (region == "head") & (t < 0.12) & (f < -0.2)
		L = np.where(cheek, 0.05, L)
		L = np.where((t > 0.05) & (region != "head") & (f > -0.6), np.minimum(L, 0.05), L)
		L = np.where((t > 0.12) & (f > -0.5), 0, L)  # the face has short hair, painted
		ear = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		L = np.where((ear < 0.12) | (_len(q - self.hp(0.12, 0.05) - (0, 0, 0)) < 0.13), 0, L)
		groin = smoothstep(0.2, 0.12, np.hypot(y + 0.52, 0.55 * (z - 1.3)))
		L = np.where((self.sdf(P + N * 0.08) > 0.03) & (groin < 0.5), L, 0)  # not down in a fold, nor where the thigh folds the flank
		return L, self.flow(q, region), np.max([throat, hump, 0.9 * nape, 0.8 * belly, 0.8 * rump, tail * 1.0], 0)

	def coat_sites(self, P, N):
		L, lie, long = self.hair(P, N)
		return (L > 0) * (1 - 0.75 * long), L * self.K, lie

	def long_sites(self, P, N):
		L, lie, long = self.hair(P, N)
		return (L > 0) * long, 1.25 * L * self.K, lie

	def comb(self, me, n0, skin, rise, spine):
		"""Lays the tufts from vertex n0 on along the coat, tips `rise` of their length above it: straight ones stand off a
		rounded body like spines. spine: how high (of that) the ridge of a wedge lies, 0 for a blade."""
		q = self.roots[n0::4] / self.K
		out = (q[:, 1:] - np.array(self.NAPE)) @ (unit(np.array(self.POLL) - self.NAPE)[::-1] * (1, -1))
		shag = 1 + (0 if spine is None else 1.3) * smoothstep(0.08, 0.24, out) * smoothstep(0.7, 0.9, q[:, 1]) * smoothstep(1.15, 1.35, q[:, 2])
		base = rise
		for i, more in zip(range(n0, len(me.vertices), 4), shag):
			rise = base * more
			v = [me.vertices[i + j] for j in range(4)]
			long = (v[3].co - Vector(self.roots[i])).length
			for w, h in ((v[0], 0.1 * rise * long), (v[1], 0.1 * rise * long), (v[3], rise * long)) + (((v[2], spine * rise * long),) if spine else ()):
				at, n, _, _ = skin.find_nearest(w.co)
				n = (w.co - at).normalized() if (w.co - at).dot(n) > 0.02 else n
				w.co = at + n * h
			n = skin.find_nearest(Vector(self.roots[i]))[1]
			if (v[1].co - v[0].co).cross(v[3].co - v[0].co).dot(n) > 0:  # combed inside out
				v[0].co, v[1].co = v[1].co.copy(), v[0].co.copy()

	def rasterize(self, ob, res):
		"""The fur grows once the body has its UVs: the tufts take their colour from the skin they stand on."""
		raster = super().rasterize(ob, res)
		me = ob.data
		bare = len(me.vertices)
		body = self.kind == BODY
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons if body[p.vertices[0]]])
		self.roots = np.array([v.co[:] for v in me.vertices])
		for count, sites, kw, rise in ((self.TUFTS, self.coat_sites, dict(width=0.34, lift=0.2, gap=0.42, stray=0.1, soft=0.85, blade=True), 0.13),
				(self.LONG_TUFTS, self.long_sites, dict(width=0.2, lift=0.2, gap=0.2, stray=0.1, soft=0.85, blade=True), 0.14)):
			n0 = len(me.vertices)
			mask = np.concatenate([body, np.zeros(n0 - bare, bool)])
			me, root = grow(me, mask, count, sites, seed=3 + count, **kw)
			self.roots = np.concatenate([self.roots, root[n0:]])
			normals = [c.vector.copy() for c in me.corner_normals]
			self.comb(me, n0, skin, rise, 0 if kw.get("blade") else 0.75)
			me.update()
			for p in me.polygons:  # combed, a few faces turn away from the light they were given: they would go black
				if p.vertices[0] >= n0:
					for i in p.loop_indices:
						normals[i] = (normals[i] + p.normal * max(0.0, 0.35 - normals[i].dot(p.normal))).normalized()
			me.normals_split_custom_set(normals)
			print(f"{(len(me.vertices) - n0) // 4} tufts")
		ob.data = me
		more = len(me.vertices) - bare
		self.kind = np.append(self.kind, np.zeros(more, int))
		self.side = np.append(self.side, np.full(more, ""))
		return raster

	def skin(self, ob, arm):
		"""Each tuft moves with the skin at its root; the antlers, the teeth and the hooves belong to one bone each. The lips
		meet once the skin is on."""
		me = ob.data
		kind = self.kind.copy()
		self.kind = np.where(kind >= ANTLER, BODY, kind)
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		normals = [c.vector[:] for c in me.corner_normals]
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		super().skin(ob, arm)
		self.kind = kind
		for k, bone in ((ANTLER, "Head"), (TOOTH, "Jaw")):
			mine = [int(i) for i in np.nonzero(kind == k)[0]]
			for g in ob.vertex_groups:
				g.remove(mine)
			ob.vertex_groups[bone].add(mine, 1.0, "REPLACE")
		co = np.where((kind == BODY)[:, None], self.shut(co), co)
		me.vertices.foreach_set("co", co.astype(np.float32).ravel())
		me.normals_split_custom_set(normals)
		me.update()

	# -- pictures --
	def view(self, name):
		c, L = np.array((0, 0.7, 5.75)), 15.4
		d = dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.1), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35), air=(1, 0.02, 0.1))[name]
		return camera(tuple(c + unit(d) * L * 1.45), tuple(c), lens=42)

	def previews(self):
		"""The usual pictures, with room for the antlers."""
		box = self.LO, self.HI
		self.LO, self.HI = (-3.6, *self.LO[1:]), (3.6, *self.HI[1:])
		super().previews()
		self.LO, self.HI = box
		Z.render_setup((900, 500), 12)
		self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{self.VARIANTS[0]}.glb"), (0, 0, 0), 0)
		Z.capsule_player(0.0, self.HI[1] + 0.7)
		camera((30, 1.6, 6.5), (0, 1.6, 5.4), lens=42)
		Z.render(os.path.join(Z.OUT_PREV, f"{self.SPECIES.lower()}_scale.png"))

	def load(self, path, loc, yaw):
		"""For the pictures: the hair is seen from outside only, as in the game."""
		out = super().load(path, loc, yaw)
		for m in bpy.data.materials:
			if m.node_tree and any(n.type == "TEX_IMAGE" for n in m.node_tree.nodes) and not any(n.type == "BSDF_TRANSPARENT" for n in m.node_tree.nodes):
				fur_locks.cull(m)
		return out

	# -- clips --
	def body(self, clip, t, f):
		b = super().body(clip, t, f)
		if clip == "Graze":  # it crops on the side away from the foot that stands in front
			yaw = 8 * math.sin(TAU * t)
			b["Neck"] = (Rz(-6 - 0.5 * yaw - yaw) @ b["Neck"][0], None)
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		out = super().leg_target(clip, t, f, key, leg, P)
		if clip == "Graze" and key == "FL":
			return out[0] + Vector((-0.04 * self.K, 0, 0)), out[1]
		return out

	def gallop(self, clip, t, s, c, put):
		c2 = lambda d: math.cos(2 * TAU * (t - d))
		if clip == "Run":  # a long high trot
			put(Rx(1.5 * s(2, 0.1)) @ Ry(1.5 * s()), Rz(-1.5 * s(1, 0.05)), Rx(-1.2 * s(2, 0.15)), Rx(-3 - 2.5 * s(2, 0.2)), Rx(4 + 2.2 * s(2, 0.12)), 0,
				(Rx(18 + 4 * s(2)), Rx(18 - 4 * s(2))), (Rx(-20 + 5 * s(2)), Rx(-10), Rx(-6)), at=(0, 0.02 + 0.045 * c2(0.44)))
		else:
			put(Rx(6.5 * c(0.04)), Rx(-4 * c(0.25)), Rx(2.5 * c(0.2)), Rx(-13 + 5 * c(0.2)), Rx(33 - 4 * c(0.28)), -3 - 2 * c(0.3),
				(Rx(30), Rx(30)), (Rx(-60 + 7 * c(0.5)), Rx(-14), Rx(-8)), at=(0, 0.03 + 0.09 * c(0.86)))

	def startle(self, w, f, put):
		"""A snort with the head thrown up, then half a rear with both forefeet striking, and a heavy landing."""
		pitch = curve(w, (0, 0), (0.1, -3), (0.2, 5), (0.36, 27), (0.46, 24), (0.56, 26), (0.72, 6), (0.8, -4), (0.9, 1), (1, 0))
		z = curve(w, (0, 0), (0.1, -0.04), (0.2, -0.06), (0.36, 0.03), (0.6, 0.02), (0.76, -0.07), (0.88, 0), (1, 0))
		y = curve(w, (0, 0), (0.1, 0.02), (0.36, -0.08), (0.6, -0.08), (0.8, -0.01), (1, 0))
		up = step((w - 0.16) / 0.18) * (1 - step((w - 0.6) / 0.2))
		snort = math.sin(math.pi * min(w / 0.18, 1)) ** 2
		put(Rx(pitch), Rx(3 * up), Rx(4 * up - 2 * snort), Rz(6 * math.sin(TAU * (w - 0.3) / 0.4) * up) @ Rx(9 * snort - 20 * up), Rx(6 * snort - 2 * up),
			-9 * snort - 16 * pulse(w, 0.46, 0.18), (Rx(-14 * snort + 26 * up), Rx(-14 * snort + 26 * up)),
			(Rx(-30 * snort - 40 * up), Rx(-10 * up), Rx(-8 * up)), at=(y, z))

	def startle_leg(self, w, f, key, leg, P):
		rest = self.plant(leg, 0, 0, self.shoulder(P, leg))
		if not leg["front"]:
			return rest
		ph = 0.0 if key == "FL" else 0.5
		p = math.sin(TAU * ((w - 0.3) / 0.24 - ph)) * step((w - 0.26) / 0.06) * (1 - step((w - 0.58) / 0.06))
		a, b, land = max(p, 0), max(-p, 0), step((w - 0.58) / 0.12)
		y, z = 0.42 + 0.28 * a - 0.05 * b, -0.95 - 0.2 * a + 0.12 * b
		air = self.hang(P, leg, y + (0.2 - y) * land, z + (-1.3 - z) * land, -70 + 45 * a + 55 * land)
		return self.lerp_leg(rest, air, step((w - 0.14) / 0.1) * (1 - step((w - 0.66) / 0.12)))

	def buck(self, w, put):
		"""Leans back against the rope and tosses its antlers."""
		s = lambda n, p=0.0: math.sin(TAU * (n * w + p))
		pull = 0.5 - 0.5 * math.cos(TAU * w)
		put(Rx(3 + 3 * pull) @ Rz(4 * s(1)), Rz(-3 * s(1)) @ Rx(-2 * pull), Rz(-3 * s(1, 0.1)) @ Rx(-4 * pull),
			Rz(12 * s(1, 0.2)) @ Rx(-8 - 17 * s(2, 0.1)), Rz(8 * s(1, 0.12)) @ Ry(-20 * s(1, 0.15)) @ Rx(2 + 15 * s(2, 0.0)), -4 - 6 * pulse(w, 0.4, 0.2),
			(Rx(24 + 6 * s(2)), Rx(24 - 6 * s(2))), (Rx(-24) @ Rz(12 * s(2)), Rz(10 * s(2, -0.1)), Rz(8 * s(2, -0.2))), at=(-0.05 - 0.13 * pull, -0.05 - 0.05 * pull))

	def buck_leg(self, w, key, leg, P):
		S = self.shoulder(P, leg)
		if not leg["front"]:
			return self.plant(leg, (-0.1 if key == "BL" else 0.02) * self.K, 0, S)
		k = pulse(w, 0.3 if key == "FL" else 0.75, 0.16)  # a forefoot stamps
		F, th = self.plant(leg, 0.16 * self.K, 0, S)
		return F + Vector((0, -0.02, 0.17)) * self.K * k, th - math.radians(38) * k


if __name__ == "__main__":
	main(IrishElk)
