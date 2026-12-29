"""Farmerville Glowcap Stag generator, a legend of the Glowcap Forest (Blender 5.x, run as a Python module).

A real red deer stag, Cervus elaphus, that the forest has grown on: slim and long-legged with a level back, a tucked belly and
a proud neck with a mane at the throat; a mantle of moss from the crown along the neck and back, falling over the upper flanks;
and pale, slightly gnarled branches for antlers, in the red deer's plan (brow, bez and trez tines and a crown), with a broad
smooth mushroom cap that glows at three of the tips on each side (few and far apart: no cluster). The glow is paint: one mesh, one texture, no light of its own.
The profile of the head is traced from a photograph of a stag (shares of the head's length, poll to nose). 7.6 studs long,
5.9 at the back, 10.1 to the top of the caps, 4.8 across them.
Colours: MossGreen, MoonWhite, DarkBrown and BlueGlow. The mesh, the mouth, the eyes and the hooves are made as in irish_elk.py.

Clips (24 fps): Idle 72, Walk 28 (four-beat, springy), Run 16 (a floating trot), Graze 96, Startle 33 (a snort, a leap on the
spot and a toss of the head), Flee 13 (bounding gallop), Struggle 30, Exhausted 72, Squint 48; Blink is made by blink.py.
Ground speeds of Walk, Run and Flee in studs per second: 4.2, 16, 28.

    python assets/blender/glowcap_stag.py --preview     # options in zone6_common.py and gem_common.py
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # (first: it brings bmesh and mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import zone6_common as Z  # noqa: E402
from fur_tufts import grow  # noqa: E402
from gem_common import SIDES, TAU, main  # noqa: E402
from irish_elk import ANTLER, CLAW, TOOTH, IrishElk, outwards, tube  # noqa: E402
from savannah_hoofed import Loft, curve, noise, ramp, sd_leaf, step  # noqa: E402
from zone6_common import (BODY, Rx, Ry, Rz, _len, camera, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_polyline, sd_roundcone,  # noqa: E402
	smin, smoothstep, spline, surface_nets, unit)

def hair(P, N, way, width, length):
	"""fur_strands of zone6_common, with steps so short that a long fine hair has no knots."""
	return Z.fur_strands(P, N, way, width, length, max(8, math.ceil(1.15 * length / width)))


CAP = 7  # vertex kind of the mushroom caps, after those of irish_elk.py


class GlowcapStag(IrishElk):
	SPECIES = "GlowcapStag"
	VARIANTS = ["MossGreen", "MoonWhite", "DarkBrown", "BlueGlow"]
	K = 3.05
	TRIS = 3250  # the skin without ears, rims of the eyes, eyes, antlers, hooves and fur
	BRANCH_TRIS = 600  # one antler without its caps
	LONG_TUFTS, MOSS_TUFTS = 455, 450
	MAX_KB = 4096  # its picture has 2048 texels, twice the elk's
	SIZE = ((3.6, 5.0), (7.2, 8.2), (9.6, 10.6))
	LO, HI = (-1.25, -3.7, -0.08), (1.25, 5.2, 8.4)
	HEAD_LOOK = (0, 0.1, -0.05, 2.7)
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 16, "Graze": 96, "Startle": 33, "Flee": 13, "Struggle": 30, "Exhausted": 72}
	HEAD0, HEAD_ANG, HS = (0.875, 2.475), -31.0, 0.68
	NECK_BASE, POLL = (0.54, 1.56), (0.85, 2.36)
	NAPE = (0.53, 1.7)
	BACK_Z = 1.68
	FX, BX = 0.158, 0.158
	FRONT = dict(top=(0.48, 1.56), joint=(0.51, 0.68), foot=(0.497, 0.2), ground=0.538, elbow=1.12)
	BACK = dict(top=(-0.64, 1.66), joint=(-0.955, 0.745), foot=(-0.93, 0.2), ground=-0.885, stifle=(-0.66, 1.17))
	HOOF = (0.115, 0.076, 0.053)
	TAIL = ((-0.95, 1.73), (-1.01, 1.66), (-1.034, 1.56), (-1.04, 1.46))
	EAR = dict(at=(0.045, -0.13, 0.118), axis=(1.0, -0.5, 0.42), length=0.315, turn=0.5,
		prof=((-0.16, 0, 0.12, 0.28, 0.45, 0.62, 0.78, 0.9, 1), (0.028, 0.032, 0.044, 0.064, 0.073, 0.068, 0.049, 0.027, 0.004), (0.028, 0.032, 0.036, 0.04, 0.038, 0.032, 0.022, 0.012, 0.004)))
	MOUTH = ((0.6, 0.77, 0.828, 0.866, 0.907, 0.951, 1.03), (-0.33, -0.27, -0.233, -0.216, -0.201, -0.187, -0.165))
	CORNER = 0.828
	SNOUT_Y, SNOUT_MAX = 4.35, 0.3
	SPEED = {"Walk": 4.2, "Run": 16.0, "Flee": 28.0}
	GAITS = {
		"Walk": dict(duty=0.6, reach=(0.42, 0.48), heel=(30, 26), lift=(0.2, 0.13), flex=(62, 46), peak=(0.4, 0.45),
			phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.33, reach=(0.56, 0.6), heel=(38, 34), lift=(0.38, 0.24), flex=(95, 58), peak=(0.42, 0.42),
			phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
		"Flee": dict(duty=0.2, reach=(0.62, 0.46), heel=(48, 48), lift=(0.38, 0.24), flex=(112, 60), peak=(0.36, 0.36),
			phase={"BL": 0.0, "BR": 0.09, "FL": 0.43, "FR": 0.53}),
	}
	GRAZE = dict(hips=-2, spine=-2, chest=-9, neck=-111, head=55, drop=-0.02, feet={"FL": 0.26, "FR": -0.12})
	TIRED = dict(neck=-66, head=30)
	NECK = dict(at=(0, 0.81 * 3.05, 2.2 * 3.05), axis=(0, 0.42, 0.907), reach=1.6)

	def __init__(self, voxel_scale=1.0):
		self.EYE = dict(r=0.104, sink=0.86, origin=(0.06, *(self.eye_at(0.367, -0.088) * self.K)), aim=(1, 0.1, 0.05), gaze=(0.91, 0.4, 0.05))
		self.RES = 2048 if voxel_scale == 1 else 1024
		super(IrishElk, self).__init__(1.0)  # always the fine mesh: a coarse one would lose the mouth
		self.TOE, self.HEEL = 0.088 * self.K, -0.064 * self.K

	# -- anatomy --
	def shape(self, add):
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		hp, HR = self.hp, self.HR
		hs = lambda *r: tuple(np.array(r) * self.HS)
		T, NW, H = self.torso_w, self.neck_w, {"Head": 1}
		add("trunk", Loft((0, 0), 0, [
			(-1.0, 1.7, 1.46, 0.1, 2.1, 0.5), (-0.92, 1.8, 1.33, 0.18, 2.15, 0.52), (-0.75, 1.88, 1.23, 0.245, 2.2, 0.53), (-0.5, 1.905, 1.16, 0.272, 2.2, 0.5),
			(-0.25, 1.9, 1.075, 0.29, 2.2, 0.47), (0.0, 1.9, 1.01, 0.297, 2.2, 0.46), (0.2, 1.91, 0.99, 0.285, 2.2, 0.46), (0.39, 1.925, 0.995, 0.258, 2.2, 0.47),
			(0.55, 1.91, 1.05, 0.225, 2.2, 0.47), (0.7, 1.82, 1.14, 0.18, 2.2, 0.48), (0.83, 1.65, 1.3, 0.1, 2.2, 0.5)], ends=(0.11, 0.11)), 0, T, "body")
		add("withers", ell((0, 0.33, 1.87), (0.085, 0.24, 0.085), rot_x(3)), 0.12, T, "body")
		for s, sx in SIDES.items():
			fl, bl = f"LegF{s}_Upper", f"LegB{s}_Upper"
			add("blade", ell((sx * 0.135, 0.36, 1.64), (0.062, 0.115, 0.28), rot_x(24)), 0.09, {"Chest": 0.85, fl: 0.15}, "body")
			add("shoulder", ell((sx * 0.158, 0.51, 1.42), (0.076, 0.14, 0.225), rot_x(28)), 0.08, {"Chest": 0.7, fl: 0.3}, "body")
			add("triceps", ell((sx * 0.163, 0.41, 1.25), (0.077, 0.15, 0.17), rot_x(-22)), 0.06, {"Chest": 0.4, fl: 0.6}, "body")
			add("pectoral", ell((sx * 0.075, 0.67, 1.3), (0.085, 0.105, 0.155)), 0.07, {"Chest": 0.9, fl: 0.1}, "body")
			add("croup", ell((sx * 0.12, -0.6, 1.74), (0.125, 0.28, 0.145), rot_x(-5)), 0.09, {"Hips": 0.8, bl: 0.2}, "body")
			add("quarter", ell((sx * 0.148, -0.7, 1.49), (0.135, 0.255, 0.32), rot_x(6)), 0.08, {"Hips": 0.55, bl: 0.45}, "body")
			add("ham", ell((sx * 0.122, -0.84, 1.36), (0.105, 0.15, 0.3), rot_x(-3)), 0.06, {"Hips": 0.35, bl: 0.65}, "body")

			def fold(P, bl=bl):
				"""The skin in front of the thigh stays with the flank, or it tucks itself in when the leg swings forwards."""
				w = 0.7 * smoothstep(-0.45, -0.7, P[:, 1])
				return {"Hips": 1 - w, bl: w}
			add("stifle", ell((sx * 0.157, -0.64, 1.23), (0.097, 0.15, 0.225), rot_x(-18)), 0.08, fold, "body")
		# The neck as its nape and its throat, (y, z) from the root to the poll.
		nape = ((0.2, 1.84), (0.31, 1.95), (0.42, 2.04), (0.52, 2.15), (0.61, 2.28), (0.69, 2.4), (0.78, 2.47), (0.9, 2.5))
		throat = ((0.7, 1.2), (0.86, 1.36), (0.945, 1.53), (0.98, 1.7), (0.99, 1.86), (1.005, 2.0), (1.06, 2.12))
		a = 67.0
		o, d, up = np.array((0.53, 1.58)), np.array((math.cos(math.radians(a)), math.sin(math.radians(a)))), np.array((-math.sin(math.radians(a)), math.cos(math.radians(a))))
		keys = []
		for s0, w in zip(np.linspace(-0.2, 0.93, 7), (0.19, 0.205, 0.195, 0.17, 0.148, 0.128, 0.09)):
			cut = lambda line: float(np.interp(s0, *zip(*[((np.array(p) - o) @ d, (np.array(p) - o) @ up) for p in line])))
			keys.append((float(s0), cut(nape), cut(throat), w, 2.2, 0.45))
		add("neck", Loft(tuple(o), a, keys, ends=(0.13, 0.07)), 0.13, NW, "body")
		# Heights traced from the photograph; widths from the front view and a skull.
		add("head", Loft(self.HEAD0, self.HEAD_ANG, [
			(-0.06, -0.05, -0.24, 0.09, 2.3, 0.6), (0.04, 0.012, -0.36, 0.135, 2.3, 0.6), (0.14, 0.055, -0.44, 0.158, 2.4, 0.64), (0.25, 0.08, -0.478, 0.172, 2.3, 0.7), (0.34, 0.066, -0.475, 0.172, 2.3, 0.7),
			(0.445, 0.036, -0.452, 0.147, 2.3, 0.66), (0.55, 0.018, -0.417, 0.124, 2.3, 0.6), (0.655, -0.002, -0.374, 0.107, 2.3, 0.54), (0.755, -0.014, -0.328, 0.097, 2.3, 0.5),
			(0.835, -0.027, -0.3, 0.095, 2.3, 0.45), (0.9, -0.04, -0.281, 0.095, 2.4, 0.45), (0.95, -0.056, -0.254, 0.086, 2.5, 0.47), (0.995, -0.078, -0.222, 0.066, 2.6, 0.5)], ends=(0.05, 0.045), scale=self.HS), 0.05, self.jaw_w, "head")
		add("chin", ell(hp(0.9, -0.243), hs(0.06, 0.07, 0.034), HR), 0.025, self.jaw_w, "head")
		for sx in (-1, 1):
			add("jowl", ell(hp(0.33, -0.3, sx * 0.08), hs(0.058, 0.17, 0.155), HR), 0.04, self.jaw_w, "head")
			add("brow", ell(hp(0.33, -0.012, sx * 0.13), hs(0.05, 0.1, 0.04), HR), 0.03, H, "head")
			add("cheekbone", ell(hp(0.45, -0.19, sx * 0.112), hs(0.038, 0.16, 0.042), HR), 0.07, H, "head")
			add("pedicle", ell(hp(0.14, 0.06, sx * 0.118), hs(0.052, 0.058, 0.07), HR), 0.03, H, "head")
			add("lip", ell(hp(0.91, -0.16, sx * 0.05), hs(0.048, 0.085, 0.04), HR), 0.025, self.jaw_w, "head")
			add("nostril", ell(hp(0.935, -0.088, sx * 0.05), hs(0.034, 0.05, 0.036), HR), 0.02, H, "head")
		add("nose", ell(hp(0.952, -0.112), hs(0.06, 0.048, 0.056), HR), 0.03, H, "head")
		for s, sx in SIDES.items():
			a, _, R = self.ear(sx)
			add("ear", lambda P, a=a, R=R: sd_leaf(P, a, R, self.EAR["length"], self.EAR["prof"]), 0.025, {"Ear" + s: 1}, "ear")
		self.limbs(add, dict(arm=(0.13, 0.075), knee=0.074, cannon=0.051, fet=0.057, gaskin=(0.165, 0.073), hock=0.076, shank=0.054, w=0.88))
		for fb, L, x0 in (("F", self.FRONT, self.FX), ("B", self.BACK, self.BX)):
			fy, fz = L["foot"]
			for s, sx in SIDES.items():
				for k in (-1, 1):  # the dewclaws
					add("dew", ell((sx * x0 + k * 0.02, fy - 0.042, fz - 0.045), (0.015, 0.018, 0.028), rot_x(20)), 0.008, {f"Leg{fb}{s}_Hoof": 1}, "dew")
		t = [(0, *p) for p in self.TAIL]
		add("tail1", lambda P: sd_roundcone(P, t[0], t[1], 0.045, 0.038), 0.05, lambda P: (lambda w: {"Tail1": w, "Hips": 1 - w})(ramp(-P[:, 1], 0.96, 1.02)), "tail")
		add("tail2", lambda P: sd_roundcone(P, t[1], t[2], 0.038, 0.034), 0.03, {"Tail2": 1}, "tail")
		add("tail3", lambda P: sd_roundcone(P, t[2], t[3], 0.034, 0.016), 0.03, {"Tail3": 1}, "tail")

	# -- the moss --
	def along_neck(self, q):
		"""How far points (design units) lie up the neck from its root, and out of its middle towards the throat."""
		nd = unit(np.array(self.POLL) - self.NAPE)
		p = q[:, 1:] - np.array(self.NAPE)
		return p @ nd, p @ np.array([nd[1], -nd[0]])

	def rump(self, q, more=0.0):
		"""0..1: the pale patch round the tail (design units), its edge `more` further out."""
		x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
		half = np.interp(z, (1.2, 1.32, 1.45, 1.58, 1.72, 1.85), (0.05, 0.085, 0.125, 0.148, 0.148, 0.13)) + more
		return smoothstep(0.045, -0.045, x - half) * smoothstep(-0.8, -0.9, y - 0.15 * (z - 1.55) - more) * smoothstep(1.14, 1.32, z + more)

	def moss(self, q):
		"""How far inside the edge of the moss points (design units) lie, roughly in units; below 0 there is none."""
		x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
		line = lambda k, seed: noise(np.stack([y * k, z * k * 0.45, np.full(len(q), 0.3)], 1), seed)
		wave = 0.085 * line(4.2, 21) + 0.05 * line(10, 22) + 0.02 * line(24, 23)  # tongues that hang down, long and short
		low = np.interp(y, (-1.0, -0.86, -0.62, -0.3, 0.0, 0.3, 0.6), (1.86, 1.68, 1.61, 1.68, 1.66, 1.58, 1.6))
		s, out = self.along_neck(q)
		up = smoothstep(0.0, 0.3, s) * smoothstep(0.3, 0.5, y)
		lev = (z - low) * (1 - up) + (-0.02 - out - 0.05 * smoothstep(0.45, 0.8, s)) * up + wave
		t, f, hx = self.head_coords(q)
		lev = np.minimum(lev, 1.6 * (0.0 - t) * self.HS + 0.3 * wave)  # it stops behind the ears
		crown = (0.115 - np.hypot(1.15 * hx, 0.75 * (t - 0.02))) * self.HS + 0.35 * wave  # and a little between the antlers
		return np.where(f > -0.12, np.maximum(lev, crown), lev)

	def saddle(self, q):
		"""0..1: where a rider sits. The moss lies low and even there."""
		return smoothstep(-0.55, -0.38, q[:, 1]) * smoothstep(0.32, 0.18, q[:, 1]) * smoothstep(0.24, 0.16, np.abs(q[:, 0])) * (q[:, 2] > 1.6)

	def solid(self, P):
		"""The moss stands a little off the skin, in soft cushions."""
		d = super().solid(P)
		near = (np.abs(d) < 0.35) & (P[:, 2] > 1.3 * self.K)
		if near.any():
			q = P[near] / self.K
			cushion = 0.021 + 0.007 * noise(q * 7, 31) + 0.004 * noise(q * 15, 32) - 0.008 * smoothstep(2.3, 2.45, q[:, 2])
			d[near] -= self.K * (cushion + 0.85 * self.saddle(q) * (0.018 - cushion)) * smoothstep(-0.01, 0.05, self.moss(q))
		return d

	# -- parts drawn by hand --
	# The right antler, design units from its burr (x out, y forwards, z up): points and thicknesses of its branches.
	BRANCHES = (
		((0.0, 0.0, -0.05, 0.043), (0.022, -0.012, 0.045, 0.04), (0.078, -0.062, 0.145, 0.037), (0.165, -0.135, 0.255, 0.037), (0.262, -0.185, 0.375, 0.036), (0.328, -0.19, 0.5, 0.034), (0.343, -0.15, 0.62, 0.03), (0.338, -0.115, 0.7, 0.027)),
		((0.012, 0.0, 0.04, 0.026), (0.03, 0.085, 0.055, 0.027), (0.062, 0.18, 0.085, 0.025), (0.082, 0.245, 0.14, 0.022), (0.086, 0.265, 0.19, 0.02)),  # brow
		((0.062, -0.045, 0.12, 0.026), (0.09, 0.03, 0.155, 0.023), (0.118, 0.085, 0.22, 0.017), (0.124, 0.1, 0.3, 0.006)),  # bez: a bare point
		((0.225, -0.17, 0.33, 0.03), (0.258, -0.05, 0.325, 0.027), (0.29, 0.045, 0.375, 0.02), (0.298, 0.075, 0.47, 0.007)),  # trez: bare too
		((0.318, -0.192, 0.47, 0.03), (0.41, -0.275, 0.45, 0.027), (0.51, -0.36, 0.45, 0.023), (0.565, -0.405, 0.495, 0.02)),  # the crown's outer tine
	)
	# The caps: branch, radius, which way they lean, how they are turned.
	CAPS = ((0, 0.19, (0.1, 0.03, 1), 0.4), (1, 0.122, (0.1, 0.3, 1), 1.7), (4, 0.15, (0.3, -0.22, 1), 5.0))
	DOME = ((0.36, 0.5), (0.7, 0.36), (0.93, 0.13), (1.0, -0.06), (0.88, -0.14), (0.3, -0.06))  # its section: out, up

	def branches(self):
		"""The lines (points, radii) through the right antler, design units, slightly gnarled."""
		b = self.hp(0.125, 0.105, 0.122)
		out = []
		for i, keys in enumerate(self.BRANCHES):
			s = np.linspace(0, len(keys) - 1, 8 * (len(keys) - 1) + 1)
			q = np.array([[spline(v, [(j, k[c]) for j, k in enumerate(keys)]) for c in range(4)] for v in s])
			bend = np.stack([noise(np.stack([s * 1.3, s * 0 + 0.4 + i, s * 0 + 7.7 * c], 1), 40) for c in range(4)], 1)
			calm = np.clip(s / 0.7, 0, 1) * np.clip((s[-1] - s) / 0.7, 0, 1)
			q[:, :3] += 0.009 * (calm[:, None] * bend[:, :3])
			out.append((b + q[:, :3], q[:, 3] * (1 + 0.1 * calm * bend[:, 3])))
		return out

	def antler(self):
		"""The right antler without its caps, design units: (verts, triangles), and the lines through it."""
		if hasattr(self, "_antler"):
			return self._antler
		lines = self.branches()

		def field(P):
			d = None
			for pts, rad in lines:
				v = sd_polyline(P, pts, rad, 9)[0]
				d = v if d is None else smin(d, v, 0.022)
			return d + 0.0035 * noise(P * (13, 13, 6), 41)
		all_ = np.concatenate([p for p, _ in lines])
		V, Q = surface_nets(field, all_.min(0) - 0.09, all_.max(0) + 0.09, 0.0125)
		me = bpy.data.meshes.new("Branch")
		me.from_pydata(V.tolist(), [], Q.tolist())
		me.validate()
		ob = bpy.data.objects.new("Branch", me)
		bpy.context.scene.collection.objects.link(ob)
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.BRANCH_TRIS / 2 / len(me.polygons)
		mod.use_collapse_triangulate = True
		thin = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		self._antler = *outwards([v.co[:] for v in thin.vertices], [tuple(p.vertices) for p in thin.polygons]), lines
		bpy.data.objects.remove(ob)
		return self._antler

	def burr(self):
		"""The coronet on the pedicle: a smooth ring, well clear of the other side's."""
		pts = self.antler()[2][0][0]
		c, d = pts[5], unit(pts[8] - pts[2])
		u = unit(np.cross((1.0, 0, 0), d))
		a = np.arange(14) * TAU / 14
		way = np.cos(a)[:, None] * u + np.sin(a)[:, None] * np.cross(d, u)
		return outwards(*tube([c + d * h + way * r for h, r in ((-0.022, 0.038), (-0.011, 0.048), (0.0, 0.051), (0.009, 0.048), (0.018, 0.036))]))

	def cap_frames(self):
		"""(middle, radius, frame with z up through the cap, turn) of the right antler's caps."""
		out = []
		for i, R, lean, turn in self.CAPS:
			d = unit(np.array(lean, float))
			u = unit(np.cross((0, 1.0, 0), d))
			out.append((self.branches()[i][0][-1], R, np.stack([u, np.cross(d, u), d], 1), turn))
		return out

	def cap_meshes(self):
		"""Broad smooth domes, a little out of round, closed below by a smooth shallow hollow."""
		out = []
		for c, R, M, turn in self.cap_frames():
			n = 14 if R > 0.15 else 11
			a = np.arange(n) * TAU / n
			rings = []
			for r, h in self.DOME:
				k = r * (1 + 0.05 * r * np.cos(2 * a + turn) + 0.02 * r * np.cos(3 * a + 2 * turn))
				up = h + 0.035 * r * r * np.cos(2 * a + turn + 1.2)
				rings.append(c + R * (np.stack([k * np.cos(a), k * np.sin(a), up], 1) @ M.T))
			V = [tuple(p) for ring in rings for p in ring]
			F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
			for k, h in ((0, 0.56), (len(rings) - 1, -0.05)):
				V.append(tuple(c + R * M[:, 2] * h))
				F += [((k * n + i, len(V) - 1, k * n + (i + 1) % n) if k == 0 else (k * n + (i + 1) % n, len(V) - 1, k * n + i)) for i in range(n)]
			out.append((*outwards(V, F), CAP))
		return out

	def claws(self):
		"""The elk's cloven hooves, narrower."""
		out = []
		for V, F, kind in super().claws():
			V = np.array(V)
			x0 = self.FX if V[:, 1].mean() > 0 else self.BX
			V[:, 0] = x0 + 0.86 * (V[:, 0] - x0)
			out.append((V, F, kind))
		return out

	def extra(self):
		out = [(*self.ear_mesh(), BODY), (*self.antler()[:2], ANTLER), (*self.burr(), ANTLER)] + self.cap_meshes() + self.claws() + self.teeth()
		return [([np.array(v) * self.K for v in V], F, kind) for V, F, kind in out]

	def build_mesh(self):
		self.halved, self.LO = True, (-0.2, *self.LO[1:])
		ob = self.mesh_half()
		self.halved = False
		n = np.bincount([self.kind[p.vertices[0]] for p in ob.data.polygons], minlength=8)
		print("triangles: skin %d, eyes %d, lids %d + %d, antlers %d, hooves %d, teeth %d, caps %d" % tuple(n))
		return ob

	def unwrap_half(self, ob, kind):
		super().unwrap_half(ob, np.where(kind == CAP, ANTLER, kind))

	def neck_w(self, P):
		"""At the throat the bend is spread over more of the neck, or the skin folds in on itself when it grazes."""
		s, out = self.along_neck(P)
		s = s / np.linalg.norm(np.array(self.POLL) - self.NAPE) + 0.08
		throat = smoothstep(-0.05, 0.25, out)
		w, h = smoothstep(-0.05 - 0.8 * throat, 0.5 + 0.3 * throat, s), 0.55 * smoothstep(0.78, 1.08, s)
		w = np.maximum(w, h)
		return {"Chest": 1 - w, "Neck": w - h, "Head": h}

	def skin(self, ob, arm):
		"""As the elk's; but a tuft moves with the three corners of the triangle it stands on, so that none is left hanging in
		the air where the neck bends."""
		kind = self.kind
		self.kind = np.where(kind == CAP, ANTLER, kind)
		super().skin(ob, arm)
		self.kind = kind
		me, n0 = ob.data, self.bald
		tris = [tuple(p.vertices) for p in me.polygons if p.vertices[0] < n0 and kind[p.vertices[0]] == BODY]
		at = self.roots
		tree = BVHTree.FromPolygons([tuple(p) for p in at[:n0]], tris)
		names = {g.index: g for g in ob.vertex_groups}
		for i in range(n0, len(me.vertices), 4):
			p, _, j, _ = tree.find_nearest(Vector(at[i]))
			T = at[list(tris[j])]
			k = np.clip(np.linalg.lstsq(np.vstack([T.T, np.ones(3)]), np.append(np.array(p), 1), rcond=None)[0], 0, 1)
			W = {}
			for v, share in zip(tris[j], k / k.sum()):
				for g in me.vertices[v].groups:
					W[g.group] = W.get(g.group, 0) + share * g.weight
			W = dict(sorted(W.items(), key=lambda x: -x[1])[:4])
			mine = list(range(i, i + 4))
			for g in names.values():
				g.remove(mine)
			for g, w in W.items():
				if w > 0.005:
					names[g].add(mine, w / sum(W.values()), "REPLACE")

	# -- what makes 2048 texels bearable: the slow parts of the picture once, not for every colour --
	def regions(self, P):
		if len(P) < 200000:
			return super().regions(P)
		cache = self.__dict__.setdefault("_regions", {})
		if len(P) not in cache:
			cache[len(P)] = super().regions(P)
		return cache[len(P)]

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""It changes slowly over the skin: worked out for one point in twelve, and between them from the nearest."""
		if len(P) < 200000:
			return super().occlusion(P, N, reach)
		some = np.random.default_rng(1).choice(len(P), len(P) // 12, replace=False)
		o = super().occlusion(P[some], N[some], reach)
		d, i = cKDTree(np.concatenate([P[some], 0.12 * N[some]], 1)).query(np.concatenate([P, 0.12 * N], 1), k=6)
		w = np.exp(-(d / (d.mean(1, keepdims=True) + 1e-6)) ** 2)
		return (o[i] * w).sum(1) / w.sum(1)

	# -- coat --
	COATS = {
		"MossGreen": dict(coat=rgb(158, 98, 58), back=rgb(122, 72, 44), dark=rgb(82, 52, 38), mane=rgb(112, 74, 50), pale=rgb(224, 196, 158), leg=rgb(126, 86, 60), face=rgb(140, 98, 68), crown=rgb(150, 84, 46), nose=rgb(62, 54, 56),
			inner=rgb(232, 210, 186), hoof=rgb(54, 45, 42), lid=rgb(154, 112, 80), antler=rgb(222, 206, 178), root=rgb(136, 104, 76), tip=rgb(240, 230, 208),
			moss=(rgb(44, 66, 30), rgb(88, 116, 46), rgb(144, 164, 74)), cap=rgb(24, 190, 226), rim=rgb(176, 250, 250), glow=rgb(120, 236, 244)),
		"MoonWhite": dict(grain=0.5, coat=rgb(222, 224, 230), back=rgb(200, 204, 214), dark=rgb(150, 156, 170), mane=rgb(200, 204, 214), pale=rgb(248, 249, 251), leg=rgb(196, 200, 210), face=rgb(212, 215, 222), crown=rgb(196, 200, 210), nose=rgb(74, 72, 84),
			inner=rgb(244, 226, 224), hoof=rgb(104, 104, 116), lid=rgb(188, 191, 203), antler=rgb(236, 236, 238), root=rgb(180, 182, 192), tip=rgb(250, 250, 252),
			moss=(rgb(112, 134, 118), rgb(154, 176, 154), rgb(200, 216, 194)), cap=rgb(116, 178, 250), rim=rgb(238, 250, 255), glow=rgb(200, 230, 255)),
		"DarkBrown": dict(coat=rgb(82, 58, 46), back=rgb(60, 43, 37), dark=rgb(42, 32, 30), mane=rgb(56, 42, 37), pale=rgb(158, 128, 100), leg=rgb(66, 49, 42), face=rgb(80, 60, 50), crown=rgb(72, 46, 34), nose=rgb(28, 24, 26),
			inner=rgb(176, 146, 122), hoof=rgb(38, 32, 32), lid=rgb(104, 80, 66), antler=rgb(196, 172, 138), root=rgb(112, 86, 64), tip=rgb(226, 206, 172),
			moss=(rgb(30, 50, 26), rgb(58, 86, 38), rgb(104, 130, 58)), cap=rgb(250, 146, 22), rim=rgb(255, 232, 150), glow=rgb(255, 200, 96)),
		"BlueGlow": dict(grain=0.8, coat=rgb(94, 116, 144), back=rgb(68, 88, 116), dark=rgb(46, 60, 84), mane=rgb(70, 90, 120), pale=rgb(188, 206, 222), leg=rgb(76, 96, 122), face=rgb(90, 110, 136), crown=rgb(64, 82, 112), nose=rgb(30, 34, 46),
			inner=rgb(196, 206, 222), hoof=rgb(42, 48, 62), lid=rgb(110, 132, 160), antler=rgb(204, 218, 228), root=rgb(122, 142, 162), tip=rgb(232, 242, 248),
			moss=(rgb(16, 84, 84), rgb(36, 134, 124), rgb(110, 196, 174)), cap=rgb(10, 136, 255), rim=rgb(150, 240, 255), glow=rgb(84, 206, 255)),
	}

	def eye_look(self, variant):
		"""Almost black, as a deer's eye looks from a few steps away, with its pupil: a bar that lies level."""
		return dict(super().eye_look(variant), iris=rgb(52, 30, 18), inner=rgb(74, 44, 26), ring=68, pupil=17, slit=2.1)

	def coat_detail(self, P, N, region):
		"""As the elk's, with finer hair, and what the moss is made of: how thick it lies (inside its edge), its cushions and its
		fibres (-1..1)."""
		def make():
			q = P / self.K
			f = self.flow(q, region)
			f = f + 0.35 * noise(q * 5, 3)[:, None] * np.cross(N, f)
			fine = 0.6 * hair(q, N, f, 0.0045, 0.06) + 0.55 * hair(q, N, f, 0.009, 0.09)
			face = region == "head"  # short hair
			fine[face] = 0.75 * hair(q[face], N[face], f[face], 0.0042, 0.022) + 0.5 * hair(q[face], N[face], f[face], 0.008, 0.04)
			lev = np.full(len(q), -1.0)
			high = q[:, 2] > 1.35
			lev[high] = self.moss(q[high])
			lev[~np.isin(region, ["body", "head"])] = -1
			at = lev > -0.08
			soft, fibre = np.zeros(len(q)), np.zeros(len(q))
			m = q[at]
			soft[at] = 0.5 * noise(m * 6, 51) + 0.42 * noise(m * 15, 52) + 0.3 * noise(m * 34, 53)
			curl = np.stack([noise(m * 11, 54 + i) for i in range(3)], 1) + (0, -0.25, -0.35)  # short sprigs that lie every way
			soft[at] *= smoothstep(0.0, 0.07, np.abs(m[:, 0]) + 0.02)  # calm along the spine, where both sides mirror each other
			fibre[at] = 0.65 * hair(m, N[at], curl, 0.0045, 0.013) + 0.5 * hair(m, N[at], curl, 0.009, 0.022)
			return fine, hair(q, N, f, 0.022, 0.2), self.occlusion(P, N, (0.1, 0.25, 0.5)), lev, soft, fibre
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			cache[len(P)] = make()
		return cache[len(P)]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		on = self.on if len(self.on) == len(P) else np.zeros(len(P), int)
		fine, clump, crease, lev, soft_moss, fibre = self.coat_detail(P, N, region)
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
		s, out = self.along_neck(q)
		neck = smoothstep(-0.05, 0.25, s + 0.05 * rag) * smoothstep(0.35, 0.52, y) * ~leg
		k = smoothstep(-0.06, 0.14, t + 0.06 * rag) * smoothstep(-0.62, -0.46, f - 0.35 * np.clip(0.2 - t, 0, 1) + 0.05 * rag) * (head | (body & (s > 0.42)))  # the face, 0..1

		col = np.tile(C["coat"], (n, 1))
		col = mix(col, C["back"], 0.85 * smoothstep(1.55, 1.8, z + 0.05 * rag))
		low = smoothstep(1.32, 1.1, z + 0.05 * rag) * body
		col = mix(col, C["pale"], 0.75 * low * smoothstep(0.72, 0.55, y) * smoothstep(-0.74, -0.55, y + 0.05 * rag))
		col = mix(col, C["leg"], leg * smoothstep(1.15, 0.8, z + 0.05 * rag))
		col = mix(col, C["pale"], 0.55 * leg * smoothstep(0.2, 0.75, inward + 0.12 * rag) * smoothstep(0.4, 0.75, z))
		mane = neck * smoothstep(-0.12, 0.1, out + 0.04 * rag)
		mane = np.maximum(mane, body * smoothstep(0.62, 0.76, y + 0.03 * rag) * smoothstep(1.2, 1.4, z) * smoothstep(1.95, 1.75, z))
		col = mix(col, C["mane"], 0.9 * mane)
		col = mix(col, C["pale"], 0.3 * neck * smoothstep(0.08, 0.2, out + 0.05 * rag) * smoothstep(0.25, 0.55, s))  # greyer under the throat
		# The rump round the tail: buff, melting into the coat, with a faint dark edge.
		buff = mix(C["pale"], C["coat"], 0.24)
		col = mix(col, C["dark"], 0.22 * self.rump(q, 0.045 + 0.012 * rag) * ~(region == "tail"))
		col = mix(col, buff, 0.92 * self.rump(q, 0.012 * rag))
		tail = region == "tail"
		col = mix(col, mix(buff, C["coat"], 0.62), tail)
		col = mix(col, C["back"], 0.4 * tail * smoothstep(0.022, 0.006, x + 0.004 * rag) * smoothstep(0.1, -0.4, N[:, 1]))

		# The face: a dark bridge of the nose, a warm crown, paler round the eyes, on the lips and the chin.
		hc = np.tile(C["face"], (n, 1))
		hc = mix(hc, C["dark"], 0.5 * smoothstep(-0.1, 0.0, f + 0.02 * rag) * smoothstep(0.38, 0.6, t + 0.02 * rag) * smoothstep(0.95, 0.86, t))
		hc = mix(hc, C["crown"], 0.75 * smoothstep(0.11, 0.05, hx + 0.015 * rag) * smoothstep(0.4, 0.22, t + 0.03 * rag) * smoothstep(-0.04, 0.02, f))
		hc = mix(hc, C["pale"], 0.4 * smoothstep(-0.27, -0.42, f + 0.03 * rag) * smoothstep(0.15, 0.4, t))
		line = np.interp(t, *self.MOUTH)
		below = smoothstep(0.012, -0.012, f - line + 0.005 * rag)
		lips = np.maximum(below * smoothstep(0.77, 0.83, t + 0.02 * rag), smoothstep(0.9, 0.96, t + 0.01 * rag) * smoothstep(-0.13, -0.155, f + 0.004 * rag))
		lips = np.maximum(lips, 0.45 * smoothstep(0.055, 0.015, f - line + 0.01 * rag) * smoothstep(0.8, 0.86, t))
		hc = mix(hc, C["pale"], 0.9 * lips)
		spot = np.hypot((t - 0.842) / 0.034, (f - line + 0.02) / 0.022)  # the dark patch on the lower lip, in front of the corner
		hc = mix(hc, C["nose"], 0.85 * smoothstep(1.15, 0.7, spot + 0.12 * rag))
		# Bare wet skin at the tip: broad above, narrow where it runs down to the lip.
		wide = np.interp(f, (-0.175, -0.155, -0.13, -0.1, -0.07, -0.045), (0.018, 0.03, 0.054, 0.078, 0.082, 0.05))
		rim = np.interp(f, (-0.175, -0.14, -0.11, -0.075, -0.045), (0.97, 0.95, 0.915, 0.893, 0.9))
		nose = smoothstep(0.01, -0.006, hx - wide + 0.002 * rag) * smoothstep(rim - 0.008, rim + 0.012, t + 0.003 * rag) * smoothstep(-0.185, -0.17, f)
		comma = np.array([(0.034, -0.118, 0.985), (0.046, -0.104, 0.968), (0.057, -0.092, 0.945), (0.065, -0.082, 0.92)])
		hole = sd_polyline(np.stack([hx, f, t], 1), comma, np.array([0.017, 0.016, 0.011, 0.004]), 9)[0]
		near = np.full(n, 9.0)
		rho, duct = near.copy(), near.copy()
		for e in self.eyes.values():
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 7 * e["r"])
			a, b, d, o = self.eye_plane(P[mine], e)
			near[mine] = np.hypot(a / 1.25, b)
			rho[mine] = np.where(d > 0, o, 9)
			c = np.clip((a - 0.9) / 1.5, 0, 1)  # the tear pit: a slit that runs forwards and down from the front corner
			duct[mine] = np.where(d > 0, np.hypot(np.maximum(np.maximum(0.9 - a, a - 2.4), 0), b + 0.55 * c + 0.25 * c * c) / (0.34 - 0.06 * c) + 0.55 * c, 9)
		hc = mix(hc, C["pale"], 0.38 * smoothstep(2.2, 1.1, near + 0.3 * rag))
		hc = mix(hc, C["pale"], 0.35 * smoothstep(3.0, 1.5, duct + 0.3 * rag))
		hc = mix(hc, C["nose"], 0.62 * smoothstep(1.7, 0.2, duct))
		hc = mix(hc, C["nose"] * 0.6, 0.95 * smoothstep(1.28, 1.1, rho))
		col = mix(col, hc, k)

		# Hair by hair, soft light, and the shade in the folds.
		amount = np.where(head, 0.75, np.where(leg, 0.7, 1.0)) * (1 - k * nose) * (1 - 0.45 * self.rump(q)) * C.get("grain", 1.0)
		col = col * (1 + amount * (0.17 * fine + 0.12 * clump) + 0.1 * C.get("grain", 1.0) * head * fine + 0.03 * soft)[:, None]
		# The moss: cushions in three greens, dark between them, with sprigs over it all; it throws a soft shadow on the coat.
		m = smoothstep(-0.012, 0.012, lev + 0.022 * rag + 0.008 * fibre)
		col = col * (1 - 0.34 * smoothstep(-0.075, 0.0, lev + 0.01 * rag) * (1 - m))[:, None]
		deep, mid, pale = C["moss"]
		g = mix(np.tile(deep, (n, 1)), mid, smoothstep(-0.55, 0.12, soft_moss + 0.3 * fibre))
		g = mix(g, pale, 0.85 * smoothstep(0.0, 0.75, soft_moss + 0.4 * fibre + 0.12 * smoothstep(0.2, 0.9, N[:, 2])))
		g = g * (1 + 0.24 * fibre + 0.08 * soft)[:, None]
		col = mix(col, g, m)
		col = self.torso_shade(col, N) * (1 - 0.36 * crease * (region != "ear") * (1 - 0.7 * self.rump(q)))[:, None]
		shine = smoothstep(0.35, 0.9, N[:, 2]) * smoothstep(0.02, 0.05, hole)
		col = mix(col, C["nose"] * (1 + 0.7 * shine)[:, None] + 0.05 * shine[:, None], k * nose)
		col = mix(col, C["nose"] * 0.16, 0.97 * smoothstep(0.004, -0.004, hole) * head)
		# The line between the lips, soft towards the corner.
		col = mix(col, C["nose"] * 0.7, 0.85 * head * smoothstep(0.011, 0.003, np.abs(f - line)) * smoothstep(self.CORNER - 0.012, self.CORNER + 0.03, t))
		col = self.paint_ears(col, q, N, region, C["face"], C["inner"], C["dark"], mix(C["inner"], C["dark"], 0.55), rim=0.5, lines=0.3)
		ear = region == "ear"
		col[ear] *= (1 + 0.1 * fine[ear] + 0.06 * clump[ear])[:, None]
		col = mix(col, C["hoof"], (region == "dew") * 0.9)
		col = np.where((leg & (z < 0.2))[:, None], mix(col, C["hoof"] * 1.1, smoothstep(0.13, 0.11, z)), col)

		# Inside the mouth: the pad above, the tongue below, dark at the back.
		up = N @ self.HF
		pink, tongue, black = rgb(176, 112, 108), rgb(190, 108, 110), rgb(62, 30, 34)
		c = np.where((up > 0)[:, None], mix(pink * 0.85, tongue, smoothstep(0.062, 0.045, hx)), mix(pink, pink * 1.12, smoothstep(0.86, 0.93, t)))
		c = mix(c, black, 0.85 * smoothstep(self.CORNER + 0.1, self.CORNER, t))
		col = mix(col, c, mouth)

		for kind, part in ((ANTLER, self.paint_antler), (CAP, self.paint_caps)):
			a = on == kind
			if a.any():
				col[a] = part(P[a], N[a], C)
		a = on == CLAW
		col[a] = C["hoof"] * (0.85 + 0.3 * smoothstep(0, self.HOOF[0], z[a]))[:, None]
		a = on == TOOTH
		col[a] = mix(rgb(196, 170, 128), rgb(238, 228, 204), smoothstep(-0.2, -0.15, f[a]))
		return col

	def in_caps(self, P):
		"""For points in studs and each cap: how far out (in its radii), how far up, and the distance from its middle."""
		q = P * np.where(P[:, :1] < 0, (-1, 1, 1), (1, 1, 1)) / self.K
		for c, R, M, _ in self.cap_frames():
			v = (q - c) @ M / R
			yield np.hypot(v[:, 0], v[:, 1]), v[:, 2], _len(v) * R

	def paint_antler(self, P, N, C):
		"""Pale smooth wood with a soft long grain, darker at the burr, and the caps' light on it."""
		def make():
			q = P * np.where(P[:, :1] < 0, (-1, 1, 1), (1, 1, 1)) / self.K
			lines = self.antler()[2]
			best, along, way = np.full(len(q), 9.0), np.zeros(len(q)), np.zeros((len(q), 3))
			for i, (pts, rad) in enumerate(lines):
				d, seg, tt = sd_polyline(q, pts, rad, 9)
				hit = d < best
				best = np.where(hit, d, best)
				along = np.where(hit, (seg + tt) / (len(pts) - 1) * (1 if i == 2 else 0), along)
				g = np.gradient(pts, axis=0)[np.clip(seg.astype(int), 0, len(pts) - 1)]
				way = np.where(hit[:, None], g, way)
			n = N * np.where(P[:, :1] < 0, (-1, 1, 1), (1, 1, 1))
			grain = 0.6 * hair(q, n, way, 0.01, 0.16) + 0.6 * hair(q, n, way, 0.024, 0.26)
			lit = np.max([np.exp(-np.maximum(d - 0.3 * R, 0) / 0.05) for (_, _, d), (_, R, _, _) in zip(self.in_caps(P), self.cap_frames())], 0)
			c, d = lines[0][0][5], unit(lines[0][0][8] - lines[0][0][2])
			skin = smoothstep(-0.012, -0.02, (q - c) @ d + 0.003 * grain) * (_len(q - c) < 0.1)  # the haired pedicle under the burr
			return along, _len(q - lines[0][0][3]), grain, noise(q * 9, 9), lit, skin
		made = self.__dict__.setdefault("_wood", {})
		if len(P) not in made:
			made[len(P)] = make()
		tip, far, grain, soft, lit, skin = made[len(P)]
		col = np.tile(C["antler"], (len(P), 1))
		col = mix(col, C["root"], 0.9 * smoothstep(0.34, 0.06, far + 0.03 * grain))
		col = mix(col, C["tip"], 0.9 * smoothstep(0.5, 0.95, tip))
		col = col * (1 + 0.09 * grain + 0.02 * soft - 0.1 * smoothstep(0.1, -0.9, N[:, 2]))[:, None]
		col = mix(col, C["glow"], 0.75 * lit)
		return mix(col, C["face"] * (0.92 + 0.12 * grain)[:, None], skin)

	def paint_caps(self, P, N, C):
		"""A bright dome with a wide soft rim of light; below it is smooth, brightest at the edge."""
		col = np.zeros((len(P), 3))
		best = np.full(len(P), 9.0)
		for (r, h, d), (_, R, _, _) in zip(self.in_caps(P), self.cap_frames()):
			c = mix(np.tile(C["cap"], (len(P), 1)), C["glow"], 0.5 * smoothstep(0.35, 0.8, r))
			c = mix(c, C["rim"], 0.95 * smoothstep(0.66, 1.0, r))
			c = mix(c, C["glow"], 0.35 * smoothstep(0.55, 0.0, np.hypot(r, 0.0)))  # and a soft light from within
			under = mix(np.tile(mix(C["cap"], C["glow"], 0.45), (len(P), 1)), C["rim"], smoothstep(0.35, 0.98, r))
			c = mix(c, under, smoothstep(-0.02, -0.09, h))
			hit = d / R < best
			best = np.where(hit, d / R, best)
			col = np.where(hit[:, None], c, col)
		return col * (1 + 0.03 * noise(P / self.K * 9, 61))[:, None]

	def make_texture(self, raster, variant, folder):
		"""The hair in steps of 4 per channel, which nobody sees and which halves the file; the smooth caps and eyes in full."""
		paint, M, K = self.paint_all, raster[2], raster[3]

		def steps(*a):
			img = np.clip(paint(*a), 0, 1)
			return np.where((M & np.isin(K, (BODY, TOOTH, CLAW)))[..., None], (np.floor(img * 63.99) * 4 + 2) / 255, img)
		self.paint_all = steps
		try:
			path = Z.Animal.make_texture(self, raster, variant, folder)
			with Image.open(path) as im:
				im.load()
			im.convert("RGB").save(path, optimize=True)
			return path
		finally:
			del self.paint_all

	# -- fur --
	def bare(self, P, N, q, region):
		"""Where no tuft may stand: on the face, by the ears and antlers, down in a fold."""
		t, f, _ = self.head_coords(q)
		ear = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		no = (region == "ear") | ((t > 0.12) & (f > -0.5)) | (ear < 0.12) | (_len(np.abs(q * (1, 0, 0)) + q * (0, 1, 1) - self.hp(0.12, 0.08, 0.1)) < 0.11)
		groin = np.hypot(q[:, 1] + 0.45, 0.55 * (q[:, 2] - 1.28)) < 0.16  # (but where the thigh folds the flank they may)
		return no | (~groin & (self.sdf(P + N * 0.08) <= 0.03))

	def hair(self, P, N):
		"""For points on the skin (studs): the length of the hair in design units (0: painted hair only) and how it lies."""
		region = self.regions(P)
		q = P / self.K
		y, z = q[:, 1], q[:, 2]
		s, out = self.along_neck(q)
		body, leg, tail = region == "body", region == "leg", region == "tail"
		neck = body * smoothstep(-0.05, 0.2, s) * smoothstep(0.35, 0.52, y)
		throat = np.maximum(neck * smoothstep(-0.02, 0.12, out), body * smoothstep(0.66, 0.78, y) * smoothstep(1.15, 1.3, z) * smoothstep(1.85, 1.7, z))
		belly = body * smoothstep(1.24, 1.12, z) * (N[:, 2] < 0.1) * smoothstep(0.72, 0.58, y)
		rump = body * smoothstep(-0.86, -0.93, y) * smoothstep(1.3, 1.45, z)
		fold = smoothstep(-0.22, -0.1, s) * smoothstep(0.36, 0.2, s) * smoothstep(-0.05, 0.12, out)  # the neck bends here: long locks would gape
		L = np.where(body, 0.075, 0.0) + 0.1 * throat * (1 - 0.8 * fold) - 0.01 * belly - 0.01 * rump
		L = np.where(leg & (z > 0.95), 0.045 + 0.025 * smoothstep(0.95, 1.25, z), L)
		L = np.where(tail | (self.rump(q, 0.03) > 0.02), 0, L)  # short smooth hair, painted
		t, f, _ = self.head_coords(q)
		L = np.where((region == "head") & (t < 0.12) & (f < -0.2), 0.05, L)
		L = np.where((t > 0.05) & (region != "head") & (f > -0.6), np.minimum(L, 0.05), L)
		L = np.where(self.bare(P, N, q, region) | (self.moss(q) > -0.005) | ((fold > 0.35) & (np.abs(q[:, 0]) > 0.09)), 0, L)  # (the crease at the side of the bent neck stays clean)
		return L, self.flow(q, region), np.max([throat, 0.8 * belly, 0.8 * rump, tail * 1.0], 0)

	def moss_sites(self, P, N):
		"""Short sprigs, close together, that lie every way."""
		region, q = self.regions(P), P / self.K
		lev = self.moss(q)
		ok = np.isin(region, ["body", "head"]) & (lev > 0.012) & ~self.bare(P, N, q, region)
		ok &= ~((np.abs(q[:, 0]) < 0.12) & (q[:, 1] > 0.18) & (q[:, 1] < 0.48) & (q[:, 2] > 1.9))  # on the withers they would come loose when it grazes
		lie = np.stack([noise(q * 8, 71 + i) for i in range(3)], 1) + (0, -0.35, -0.55)
		return ok * 1.0, (0.04 - 0.014 * self.saddle(q)) * self.K, lie

	def rasterize(self, ob, res):
		"""The fur and the sprigs of moss grow once the body has its UVs: they take their colour from the skin they stand on."""
		raster = super(IrishElk, self).rasterize(ob, res)
		me = ob.data
		bare = self.bald = len(me.vertices)
		body = self.kind == BODY
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons if body[p.vertices[0]]])
		self.roots = np.array([v.co[:] for v in me.vertices])
		blade = dict(lift=0.2, soft=0.85, blade=True)
		for count, sites, kw, rise in (
				(self.LONG_TUFTS, self.long_sites, dict(blade, width=0.15, gap=0.15, stray=0.09), 0.13),
				(self.MOSS_TUFTS, self.moss_sites, dict(blade, width=0.6, gap=0.5, stray=0.35), 0.24)):
			n0 = len(me.vertices)
			me, root = grow(me, np.concatenate([body, np.zeros(n0 - bare, bool)]), count, sites, seed=3 + count, **kw)
			self.roots = np.concatenate([self.roots, root[n0:]])
			normals = [c.vector.copy() for c in me.corner_normals]
			self.comb(me, n0, skin, rise, 0)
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

	# -- pictures --
	def view(self, name):
		c, L = np.array((0, 0.6, 5.0)), 12.6
		d = dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.1), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35), air=(1, 0.02, 0.1))[name]
		return camera(tuple(c + unit(d) * L * 1.45), tuple(c), lens=42)

	# -- clips --
	def gallop(self, clip, t, s, c, put):
		c2 = lambda d: math.cos(2 * TAU * (t - d))
		if clip == "Run":  # a floating trot, the head carried high
			put(Rx(1.5 * s(2, 0.1)) @ Ry(1.5 * s()), Rz(-1.5 * s(1, 0.05)), Rx(-1.2 * s(2, 0.15)), Rx(4 - 2.5 * s(2, 0.2)), Rx(-1 + 2.4 * s(2, 0.12)), 0,
				(Rx(10 + 4 * s(2)), Rx(10 - 4 * s(2))), (Rx(-24 + 6 * s(2)), Rx(-10), Rx(-6)), at=(0, 0.035 + 0.06 * c2(0.42)))
		else:  # long bounds
			put(Rx(8 * c(0.04)), Rx(-5 * c(0.25)), Rx(3 * c(0.2)), Rx(-14 + 7 * c(0.2)), Rx(26 - 5 * c(0.28)), -3 - 2 * c(0.3),
				(Rx(30), Rx(30)), (Rx(-66 + 8 * c(0.5)), Rx(-14), Rx(-8)), at=(0, 0.05 + 0.115 * c(0.84)))

	def startle(self, w, f, put):
		"""A snort with the head thrown up, a light leap off all four feet, the forelegs folded, and a toss of the head as it lands."""
		pitch = curve(w, (0, 0), (0.12, -3), (0.24, 7), (0.4, 14), (0.56, -4), (0.68, -2), (0.8, 1), (1, 0))
		z = curve(w, (0, 0), (0.14, -0.07), (0.24, 0.0), (0.4, 0.24), (0.57, 0.0), (0.66, -0.06), (0.8, 0), (1, 0))
		snort = math.sin(math.pi * min(w / 0.2, 1)) ** 2
		up = step((w - 0.18) / 0.16) * (1 - step((w - 0.48) / 0.16))
		toss = math.sin(TAU * (w - 0.6) / 0.32) * step((w - 0.58) / 0.06) * (1 - step((w - 0.86) / 0.1))
		put(Rx(pitch), Rx(2 * up), Rx(3 * up - 2 * snort), Rz(7 * toss) @ Rx(10 * snort - 9 * up + 9 * toss), Rz(9 * toss) @ Rx(8 * snort - 5 * up + 13 * toss),
			-8 * snort - 12 * pulse(w, 0.46, 0.16), (Rx(-14 * snort + 24 * up), Rx(-14 * snort + 24 * up)),
			(Rx(-34 * snort - 44 * up), Rx(-10 * up), Rx(-8 * up)), at=(0, z))

	def startle_leg(self, w, f, key, leg, P):
		rest = self.plant(leg, 0, 0, self.shoulder(P, leg))
		if leg["front"]:
			air = self.hang(P, leg, 0.2 if key == "FL" else 0.12, -1.02, -62)
			return self.lerp_leg(rest, air, step((w - 0.2) / 0.12) * (1 - step((w - 0.44) / 0.13)))
		air = self.hang(P, leg, -0.32 if key == "BL" else -0.26, -1.33, -34)
		return self.lerp_leg(rest, air, step((w - 0.27) / 0.09) * (1 - step((w - 0.47) / 0.12)))


if __name__ == "__main__":
	main(GlowcapStag)
