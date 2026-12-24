"""Farmerville baby crocodile generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/baby_crocodile.py --draft      # one quick look in /tmp/lagoon/BabyCrocodile
    /tmp/bvenv/bin/python assets/blender/baby_crocodile.py --preview    # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md and uses lagoon_kit.py (eyelids, squint, neck ring, export, checks,
previews) and lagoon_skin.py (bodies lofted from profiles, scales shaded into the texture) on top of the
four-legged engine in rabbit.py.

A young Nile crocodile: big eyes, a thin snout, a slim body on thin legs. The grown one, crocodile.py, is built on
this class. Size (rest pose): about 10.3 studs from nose to tail tip, 1.9 at the back, 2.8
across the feet; the exported files are shrunk to BABY of that, 4.6 studs.

Mesh: a long low body on half-sprawled legs. The head is flat, with the eyes and the nostrils raised on top and a
long narrow V of a snout that pinches in behind the tip. The jaw line waves and the pointed teeth interlock, the
big fourth lower tooth standing in the pinch: that is what tells a crocodile from an alligator. Rows of keeled
scutes run down the back, become a double crest over the hips and one tall saw crest on the heavy, side-flattened
tail. Teeth and scutes are clean little shapes set into the finished body, which keeps them crisp and cheap.

Rig: the shared four-legged bones without ears, plus Jaw and a fourth tail bone (Tail1 to Tail4).

Variants (colour only): Green (olive, darker bands), Swamp (dark, mottled), Sand (golden tan, brown bands),
Albino (cream white, pink eyes).

Clips (24 fps, in place, first frame == last frame):
    Idle      72  slow breaths, the tail tip sways, a lazy gape
    Walk      24  the high walk: diagonal legs in step, body and tail bending in S waves
    Run       12  the same at speed, tail sweeping wide
    Graze     96  creeps its head down, snaps something up, tosses its head back and gulps
    Startle   30  (once) jolts up, jaws wide in a hiss, a small hop
    Flee      10  a bounding gallop, tail lashing
    Struggle  24  rolls from side to side, tail whipping, jaws snapping
    Exhausted 72  flat on its belly, jaw a little open, slow heavy breaths

Ground speeds (studs per second at normal playback): Walk 1.7, Run 7, Flee 13.
"""

from __future__ import annotations

import glob
import json
import math
import os
import struct
import sys

import bpy  # noqa: F401, I001  (bpy must come before bmesh)
import bmesh
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402
import lagoon_skin as K  # noqa: E402
import rabbit as kit  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, Part, Rx, Ry, Rz, V, chain_w, const_w, mix, pulse, rgb, sd_ellipsoid, sd_roundcone, sd_sphere, seg_t,
	smoothstep, soft_ell, spline, union_parts)

TAU = 2 * math.pi
def boxed(sdf, lo, hi, margin=0.3):
	"""Evaluates a part only near its box; far away any big distance does."""
	lo, hi = np.asarray(lo, float) - margin, np.asarray(hi, float) + margin

	def f(P):
		m = np.all((P > lo) & (P < hi), axis=1)
		out = np.linalg.norm(np.maximum(np.maximum(lo - P, P - hi), 0), axis=1) + margin
		if m.any():
			out[m] = sdf(P[m])
		return out
	return f


def cone(a, b, ra, rb, squash=(1, 1, 1)):
	"""A round cone, thinner along an axis by `squash`."""
	k = np.asarray(squash, float)
	a, b = np.asarray(a, float), np.asarray(b, float)
	f = lambda P: sd_roundcone(P * k, a * k, b * k, ra, rb) / k.max()
	r = max(ra, rb)
	return boxed(f, np.minimum(a, b) - r, np.maximum(a, b) + r)


def ball(c, r, rot=None):
	c, m = np.asarray(c, float), max(r)
	return boxed(lambda P: sd_ellipsoid(P, c, r, rot), c - m, c + m)


class BabyCrocodile(L.Quad):
	SPECIES = "BabyCrocodile"
	VARIANTS = ["Green", "Swamp", "Sand", "Albino"]
	VOXEL = 0.034
	TARGET_TRIS = 2800
	DECIMATE_SYMMETRY = True
	PROTECT_FACTOR = 1.0
	SIZE_RANGE = ((2.5, 3.1), (10.0, 10.6), (1.7, 2.1))
	GRID_LO = (-1.6, -5.9, -0.06)
	GRID_HI = (1.6, 4.75, 1.95)
	ROUGHNESS = 0.7
	SPECULAR = 0.28
	SHIFT_MAX = 0.14
	AIR_BLEND = 0.12
	CLEAR = 0.045
	STARTLE_AIR = 0.12
	CONTACT = {"F": (-0.10, 0.47), "B": (-0.12, 0.56)}
	MAXANG = {"F": 50, "B": 55}
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw"] + L.Quad.LEG_BONES + ["Tail1", "Tail2", "Tail3", "Tail4"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 12, "Graze": 96, "Startle": 30, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.7, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.6, "B": 0.62},
			lift={"F": 0.2, "B": 0.2}, flex={"F": 35, "B": 35}),
		"Run": dict(v=7.0, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.33, "B": 0.35},
			lift={"F": 0.3, "B": 0.32}, flex={"F": 60, "B": 60}),
		"Flee": dict(v=13.0, phase={"BL": 0.0, "BR": 0.09, "FL": 0.47, "FR": 0.56}, duty={"F": 0.23, "B": 0.25},
			lift={"F": 0.36, "B": 0.4}, flex={"F": 80, "B": 75}),
	}
	VIEW = dict(size=9.0, mid=1.0, gap=0.86, eye_at=(0, 3.0, 1.3), eye_size=2.6,
		action=dict(Startle=(3, 7, 11, 15, 21), Struggle=(0, 4, 9, 14, 19), Exhausted=(0, 9, 27, 45, 60)))
	NECK = dict(at=(0, 1.5, 1.2), axis=(0, 1, 0.05), reach=0.95)
	LOOK = {
		"Green": dict(iris=(226, 176, 52), white=(120, 88, 34), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Swamp": dict(iris=(196, 206, 82), white=(84, 90, 40), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Sand": dict(iris=(232, 142, 48), white=(128, 74, 34), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Albino": dict(iris=(240, 138, 156), white=(206, 104, 124), pupil=(120, 26, 48), iris_r=0.95, pupil_r=0.5, shape="slit"),
	}
	LID = {"Green": (112, 112, 64), "Swamp": (74, 74, 56), "Sand": (178, 142, 90), "Albino": (240, 220, 200)}

	# -- shape: what a grown crocodile (crocodile.py) sets differently --
	SIZE = 1.0  # how much bigger than the baby
	LIE, LIE_NECK, LIE_TAIL = 0.52, -5, (-11, 1, 4, 5)  # how far the body sinks when exhausted, how neck and tail lie
	DIP = -4  # how far the neck goes down to snap something up
	JAW_Y = 2.12  # corner of the mouth
	SHUT = 2.2  # degrees that close the modelled gap between the jaws
	TIP = 4.6

	# y, half width, top, bottom, squareness
	TRUNK = K.Loft([
		(-1.95, 0.4, 1.5, 0.72), (-1.2, 0.68, 1.66, 0.64, 2.2), (-0.4, 0.92, 1.72, 0.52, 2.3), (0.4, 0.89, 1.7, 0.55, 2.3),
		(1.0, 0.68, 1.63, 0.68, 2.2), (1.5, 0.54, 1.57, 0.76, 2.1), (2.2, 0.46, 1.54, 0.82)])
	TAIL = K.Loft([
		(-5.72, 0.03, 0.42, 0.2), (-5.4, 0.075, 0.54, 0.13), (-4.6, 0.13, 0.78, 0.17), (-3.7, 0.2, 1.02, 0.3),
		(-2.7, 0.31, 1.29, 0.49), (-1.9, 0.44, 1.5, 0.68), (-1.1, 0.52, 1.6, 0.74)])
	SKULL = K.Loft([
		(1.5, 0.4, 1.5, 0.95), (1.95, 0.56, 1.6, 0.95, 2.4), (2.4, 0.56, 1.6, 1.0, 2.6), (2.75, 0.45, 1.5, 1.0, 2.4),
		(3.15, 0.34, 1.38, 1.0, 2.3), (3.6, 0.265, 1.31, 1.0, 2.3), (4.0, 0.215, 1.29, 1.0, 2.3), (4.28, 0.27, 1.33, 0.99, 2.4),
		(4.5, 0.2, 1.28, 1.02, 2.2), (TIP, 0.04, 1.2, 1.1)])
	JAW = K.Loft([
		(1.6, 0.4, 1.3, 0.78), (2.15, 0.55, 1.25, 0.74, 2.3), (2.7, 0.44, 1.2, 0.8, 2.4), (3.2, 0.32, 1.18, 0.86, 2.4),
		(3.7, 0.245, 1.16, 0.89, 2.4), (4.2, 0.235, 1.15, 0.9, 2.4), (4.42, 0.15, 1.14, 0.95), (4.52, 0.04, 1.1, 1.0)])

	def norm(self, P):
		"""Points in the baby's proportions: weights, scales and bands are laid out there."""
		return P

	def mouth_z(self, y):
		"""The mouth line waves along the snout and climbs behind the eye."""
		return 1.09 + 0.16 * smoothstep(2.7, 2.1, y) + 0.034 * np.sin((y - 2.52) * 5.0) * smoothstep(2.4, 2.8, y) * smoothstep(self.TIP, 4.3, y)

	def jaw_half(self, y):
		return self.SKULL.at(y)[0] * 0.98

	def slit(self, P):
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		room = smoothstep(0.02, 0.16, self.jaw_half(y) - np.abs(x)) * smoothstep(self.JAW_Y + 0.05, self.JAW_Y + 0.5, y)
		return np.maximum(np.abs(z - self.mouth_z(y)) - (0.02 + 0.03 * room) * self.SIZE, self.JAW_Y - y)

	def torso_w(self, P):
		y = self.norm(P)[:, 1]
		tail = 0.5 * smoothstep(-1.3, -1.6, y)
		hips = smoothstep(-0.15, -0.85, y) - tail
		chest = smoothstep(0.1, 0.75, y)
		neck = smoothstep(1.05, 1.5, y)
		return {"Tail1": tail, "Hips": hips, "Spine": np.maximum(1 - hips - tail - chest, 0), "Chest": chest * (1 - neck), "Neck": neck}

	def tail_w(self, P):
		y = self.norm(P)[:, 1]
		cuts = [smoothstep(c + 0.22, c - 0.22, y) for c in (-1.6, -2.55, -3.5, -4.5)]
		return {"Hips": 1 - cuts[0], "Tail1": cuts[0] - cuts[1], "Tail2": cuts[1] - cuts[2], "Tail3": cuts[2] - cuts[3], "Tail4": cuts[3]}

	def head_w(self, P):
		y, z = P[:, 1], P[:, 2]
		jaw = smoothstep(0.008, -0.008, z - self.mouth_z(y)) * smoothstep(self.JAW_Y - 0.16, self.JAW_Y + 0.16, y)
		neck = smoothstep(1.95, 1.6, self.norm(P)[:, 1]) * (1 - jaw)
		return {"Head": np.maximum(1 - jaw - neck, 0), "Jaw": jaw, "Neck": neck}

	# -- skeleton --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.15, 1.2), (0, -0.45, 1.22), "Root"),
			"Spine": ((0, -0.45, 1.22), (0, 0.4, 1.22), "Hips"),
			"Chest": ((0, 0.4, 1.22), (0, 1.2, 1.2), "Spine"),
			"Neck": ((0, 1.2, 1.2), (0, 1.78, 1.22), "Chest"),
			"Head": ((0, 1.78, 1.22), (0, 4.4, 1.15), "Neck"),
			"Jaw": ((0, self.JAW_Y - 0.02, 1.16), (0, 4.3, 1.0), "Head"),
		}
		ys = [(-1.6, 1.12), (-2.55, 0.92), (-3.5, 0.7), (-4.5, 0.49), (-5.6, 0.32)]
		for i in range(4):
			B[f"Tail{i + 1}"] = ((0, *ys[i]), (0, *ys[i + 1]), f"Tail{i}" if i else "Hips")
		for s, sx in SIDES.items():
			for fb, pts, par in (("F", ((0.6, 0.85, 1.14), (1.07, 0.52, 0.72), (1.11, 0.78, 0.17), (1.29, 1.26, 0.03)), "Chest"),
					("B", ((0.52, -1.12, 1.14), (1.09, -0.68, 0.74), (1.07, -1.2, 0.18), (1.29, -0.64, 0.03)), "Hips")):
				p = [(sx * q[0], q[1], q[2]) for q in pts]
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (p[0], p[1], par)
				B[n + "Lower"] = (p[1], p[2], n + "Upper")
				B[n + "Hoof"] = (p[2], p[3], n + "Lower")
		return B

	# -- body --
	def build_parts(self):
		B = self.bones()
		parts = []

		def add(name, sdf, k, w, region, tau=0.05, op="union"):
			parts.append(Part(name, sdf, k, w, region, tau, op))
		add("trunk", self.TRUNK, 0, self.torso_w, "torso")
		add("tail", self.TAIL, 0.2, self.tail_w, "tail")
		add("skull", self.SKULL, 0.14, self.head_w, "head")
		add("jaw", self.JAW, 0.06, self.head_w, "head")
		add("nose", ball((0, 4.34, 1.32), (0.15, 0.17, 0.09)), 0.07, self.head_w, "head")
		for s, sx in SIDES.items():
			add("jowl" + s, ball((sx * 0.4, 2.02, 1.06), (0.24, 0.42, 0.28)), 0.14, self.head_w, "head")
			add("brow" + s, ball((sx * 0.27, 2.42, 1.62), (0.155, 0.3, 0.17)), 0.09, const_w(Head=1), "head")
			add("ridge" + s, cone((sx * 0.25, 2.7, 1.5), (sx * 0.12, 3.35, 1.33), 0.08, 0.05), 0.12, const_w(Head=1), "head")
			add("flank" + s, ball((sx * 0.5, -1.0, 1.06), (0.42, 0.62, 0.42)), 0.2, self.torso_w, "torso")
		add("mouth", self.slit, 0.01, None, "mouth", op="sub")
		# Legs: half sprawled, soft and stout, with spread round toes.
		for s, sx in SIDES.items():
			for fb, par, r0, r1, r2 in (("F", "Chest", 0.3, 0.19, 0.125), ("B", "Hips", 0.38, 0.22, 0.135)):
				n = f"Leg{fb}{s}_"
				a, b, c, d = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]

				def upper_w(P, a=a, b=b, n=n, par=par):
					t = seg_t(P, a, b)
					wp = smoothstep(0.65, 0.05, t)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": np.maximum(1 - wp - wl, 0), n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r0, r1), 0.2, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r1, r2), 0.08, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				hoof = const_w(**{n + "Hoof": 1})
				a2 = np.array([c[0] * 0.98 + d[0] * 0.02, c[1] + 0.1, 0.09])
				add("palm" + fb + s, ball(a2 + np.array([sx * 0.03, 0.03, 0]), (0.17, 0.2, 0.1)), 0.07, hoof, "foot")
				out = math.degrees(math.atan2(abs(d[0] - c[0]), d[1] - c[1]))
				spread = (-30, 0, 30) if fb == "F" else (-28, 0, 28)
				long = 0.3 if fb == "F" else 0.38
				for q in spread:
					g = math.radians(out * 0.75 + q)
					tip = a2 + np.array([sx * math.sin(g), math.cos(g), 0]) * long
					tip[2] = 0.05
					add("toe" + fb + s, cone(a2, tip, 0.082, 0.05), 0.03, hoof, "foot")
		return parts

	def protect(self, P):
		"""Lips, inside of the mouth, toes and brows keep more of their triangles."""
		y = P[:, 1]
		m = 0.8 * smoothstep(0.05, 0.0, np.abs(self.slit(P))) * (y > self.JAW_Y - 0.1)
		m = np.maximum(m, 0.35 * smoothstep(1.7, 2.0, self.norm(P)[:, 1]))
		return np.clip(np.maximum(m, 0.4 * smoothstep(0.2, 0.1, P[:, 2])), 0, 1)

	def eye(self, sdf):
		g = (0.86, 0.46, 0.2)
		return L.seat_eye(sdf, (0.25, 2.47, 1.63), g, 0.145, 0.42), 0.145, g, 40.0, 38.0

	# -- teeth and scutes: clean shapes set into the finished body --
	def teeth(self):
		"""[(bone, base, tip, radius)]. The upper ones overlap the lower lip from outside, so they show when it is closed."""
		out = []
		for sx in (-1, 1):
			for y, h in ((2.62, 0.09), (2.87, 0.11), (3.12, 0.15), (3.37, 0.11), (3.62, 0.09), (3.84, 0.08), (4.2, 0.15), (4.42, 0.12)):
				x, z = float(self.jaw_half(y)) - 0.005, float(self.mouth_z(np.array(y)))
				k = 0.72 if y > 4.4 else 1.0
				out.append(("Head", (sx * x * k, y, z + 0.055), (sx * (x * k + 0.015), y + 0.01, z - h), 0.052 + 0.1 * (h - 0.08)))
			for y, h in ((2.75, 0.08), (3.0, 0.09), (3.25, 0.08), (3.5, 0.1), (3.73, 0.09), (4.01, 0.16), (4.31, 0.08)):
				x, z = float(min(self.jaw_half(y), self.JAW.at(y)[0])) + (0.012 if h > 0.13 else -0.01), float(self.mouth_z(np.array(y)))
				out.append(("Jaw", (sx * x, y, z - 0.055), (sx * (x + 0.012), y, z + h), 0.05 + 0.1 * (h - 0.08)))
		return out

	@staticmethod
	def tooth_shape(a, b, r, n=4):
		"""A pointed peg from a to b: two rings and a tip."""
		a, d = np.array(a), np.array(b) - np.array(a)
		V_ = [tuple(a + d * q + r * k * np.array([math.cos(TAU * j / n), math.sin(TAU * j / n), 0]))
			for q, k in ((0, 1), (0.55, 0.68)) for j in range(n)] + [tuple(a + d)]
		F_ = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
		return V_, F_ + [(n + j, n + (j + 1) % n, 2 * n) for j in range(n)]

	def on_tooth(self, P, N, a, b, r):
		"""True for points on the surface of that tooth (it is convex, so its face planes describe it)."""
		V_, F_ = self.tooth_shape(a, b, r)
		V_ = np.array(V_)
		near = np.all((P > V_.min(0) - 0.01) & (P < V_.max(0) + 0.01), axis=1)
		out = np.zeros(len(P), bool)
		if not near.any():
			return out
		mid, ns, ds = V_.mean(0), [], []
		for f in F_:
			n = np.cross(V_[f[1]] - V_[f[0]], V_[f[2]] - V_[f[0]])
			n = n / np.linalg.norm(n) * (1 if n @ (V_[f[0]] - mid) > 0 else -1)
			ns.append(n)
			ds.append(n @ V_[f[0]])
		ns = np.array(ns)
		e = P[near] @ ns.T - np.array(ds)
		q = np.argmax(e, 1)
		# Lips cross the teeth, so away from an exact hit the normal has to look like the tooth's as well.
		a, b, e = np.array(a), np.array(b), np.abs(e.max(1))
		t = np.clip((P[near][:, 2] - a[2]) / (b[2] - a[2]), 0, 1)
		out_ = P[near] - (a + (b - a) * t[:, None])
		out_ = out_ / (np.linalg.norm(out_, axis=1, keepdims=True) + 1e-9)
		out_[:, 2] += np.sign(b[2] - a[2]) * np.interp(t, [0, 0.5, 0.6, 1], [0.12, 0.15, 0.3, 0.4])
		like = (N[near] * out_).sum(1) / np.linalg.norm(out_, axis=1)
		out[near] = ((N[near] * ns[q]).sum(1) > 0.4) & ((e < 0.0002) | ((e < 0.003) & (like > 0.9)))
		return out

	def scutes(self, sdf):
		"""[(centre on the skin, half width, half length, height)] down the back and tail."""
		def top(x, y):
			zs = np.linspace(self.GRID_HI[2], 0.2, 721)
			P = np.stack([np.full_like(zs, x), np.full_like(zs, y), zs], 1)
			return zs[int(np.argmax(sdf(P) < 0))]
		out = []
		for x, y in ((0.12, 1.5), (0.33, 1.44), (0.13, 1.24)):  # the cluster on the neck
			for sx in (-1, 1):
				out.append(((sx * x, y, top(sx * x, y)), 0.095, 0.13, 0.1))
		for y in np.linspace(0.82, -1.5, 9):
			swell = math.sqrt(max(0.0, 1 - ((y + 0.1) / 2.3) ** 2))
			for x in (0.125, 0.4 * swell):
				if x > 0.2 and y < -1.3:
					continue
				for sx in (-1, 1):
					out.append(((sx * x, y, top(sx * x, y)), 0.1, 0.145, 0.105 if x < 0.2 else 0.085))
		for i, y in enumerate(np.linspace(-1.8, -3.3, 6)):  # the double crest draws together
			for sx in (-1, 1):
				x = 0.165 - 0.021 * i
				out.append(((sx * x, y, top(sx * x, y)), 0.055, 0.15, 0.15 + 0.012 * i))
		for i, y in enumerate(np.linspace(-3.62, -5.35, 7)):
			k = 1 - 0.075 * i
			out.append(((0, y, top(0, y)), 0.045 * k, 0.15 * k, 0.27 * k))
		return out

	def set_details(self, ob, parts):
		sdf = lambda P: kit.full_sdf(parts, P)
		me = ob.data
		bm = bmesh.new()
		bm.from_mesh(me)

		def shape(V_, F_):
			vs = [bm.verts.new(v) for v in V_]
			mid = sum((v.co for v in vs), vs[0].co * 0) / len(vs)
			for f in F_:
				p = [vs[i] for i in f]
				n = (p[1].co - p[0].co).cross(p[2].co - p[0].co)
				if n.dot(sum((v.co for v in p), p[0].co * 0) / len(p) - mid) < 0:
					p.reverse()
				bm.faces.new(p).smooth = True
		self.tooth_ids = []
		at = len(me.vertices)
		for bone, a, b, r in self.teeth():
			V_, F_ = self.tooth_shape(a, b, r)
			shape(V_, F_)
			self.tooth_ids.append((bone, at, at + len(V_)))
			at += len(V_)
		for (x, y, z), w, l_, h in self.scutes(sdf):
			sink = 0.05
			rim = [(x, y + l_, z - sink), (x + w, y + l_ * 0.35, z - sink), (x + w * 0.95, y - l_ * 0.6, z - sink),
				(x, y - l_ * 1.05, z - sink), (x - w * 0.95, y - l_ * 0.6, z - sink), (x - w, y + l_ * 0.35, z - sink)]
			for i in range(6):  # each corner just under the skin where it stands
				px, py, _ = rim[i]
				zs = np.linspace(z + 0.08, z - 0.25, 100)
				Q = np.stack([np.full_like(zs, px), np.full_like(zs, py), zs], 1)
				inside = sdf(Q) < 0
				rim[i] = (px, py, float(zs[int(np.argmax(inside))]) - 0.03 if inside.any() else z - 0.2)
			V_ = rim + [(x, y + l_ * 0.3, z + h * 0.62), (x, y - l_ * 0.5, z + h)]
			shape(V_, [(0, 1, 6), (1, 2, 7, 6), (2, 3, 7), (3, 4, 7), (4, 5, 6, 7), (5, 0, 6)])
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
		bm.to_mesh(me)
		bm.free()

	def weight_fix(self, P, W):
		for bone, a, b in self.tooth_ids:
			for w in W.values():
				w[a:b] = 0
			W[bone][a:b] = 1

	def uv_boost(self, c):
		if c[1] > 1.85:
			return 1.5
		return None

	# -- paint --
	COLOURS = dict(
		Green=dict(base=(108, 106, 58), light=(134, 128, 76), dark=(48, 50, 30), belly=(222, 206, 150), scute=(84, 86, 50), claw=(52, 48, 36)),
		Swamp=dict(base=(84, 82, 62), light=(106, 102, 78), dark=(38, 38, 32), belly=(170, 158, 122), scute=(54, 54, 42), claw=(34, 32, 28)),
		Sand=dict(base=(188, 150, 96), light=(214, 180, 122), dark=(106, 74, 46), belly=(242, 224, 180), scute=(150, 112, 68), claw=(84, 62, 44)),
		Albino=dict(base=(240, 218, 190), light=(250, 234, 212), dark=(222, 176, 152), belly=(252, 240, 226), scute=(236, 206, 182), claw=(206, 160, 148)),
	)

	@staticmethod
	def limb(P, region):
		return np.isin(region, ["leg", "foot"])

	def nostril(self, sx):
		return (sx * 0.075, 4.4, 1.4), (0.04, 0.06, 0.05)

	def regions(self, parts, P):
		up = union_parts(parts)
		return np.array([p.region for p in up])[np.argmin(np.stack([p.sdf(P) for p in up], 1), 1)]

	def relief(self, parts, P, N):
		"""Square belly plates in rows, round scales on the flanks and legs, rings round the tail, cracked head skin."""
		region = self.regions(parts, P)
		P = self.norm(P)
		x, y, z = P.T
		leg, head, tail = self.limb(P, region), region == "head", region == "tail"
		low = smoothstep(-0.2, -0.6, N[:, 2])
		h = np.zeros(len(P))
		border, _, _ = K.cells(P, 6.4, 3, 0.7)  # flanks and legs
		h -= 0.016 * smoothstep(0.2, 0.0, border) * (1 - low) * ~head * ~tail * np.where(leg, 0.8, 1.0)
		h -= 0.015 * tail * np.maximum(K.lines(y, 0.215, 0.02), 0.8 * K.lines(z + 0.08 * np.round(y / 0.215), 0.17, 0.018))
		h -= 0.011 * low * ~leg * ~tail * np.maximum(K.lines(y, 0.2, 0.02), K.lines(x + 0.09 * np.round(y / 0.2), 0.18, 0.018))
		border, _, _ = K.cells(P, (5.5, 4.0, 5.5), 9)
		h -= 0.010 * head * smoothstep(0.13, 0.0, border) * (y > 1.7)
		for y0 in (1.72, 1.9):  # folds behind the jaw
			h -= 0.03 * K.groove(y - y0 - 0.12 * (1.2 - z), 0.035) * smoothstep(1.5, 1.35, z)
		return h

	def paint(self, parts, P, N, variant):
		nz, region, skin = N[:, 2], self.regions(parts, P), kit.full_sdf(parts, P)
		at, P = P, self.norm(P)
		x, y, z = P.T
		ax = np.abs(x)
		limb = self.limb(P, region)
		head = (region == "head") & (y > 1.7)
		tail = smoothstep(-1.4, -2.0, y)
		C = self.COLOURS[variant]
		C = {k: rgb(*v) for k, v in C.items()}
		wob = K.fbm(P, 1.6, 3, 5)
		col = mix(C["base"], C["light"], np.clip(0.55 * smoothstep(0.1, 0.95, nz) + 0.6 * wob, 0, 1))
		# Dark crossbands: broad over the back, broken up into blotches on the flanks, rings round the tail.
		wave = 0.5 + 0.5 * np.cos((y + 0.28 * wob) * TAU / 0.82)
		band = smoothstep(0.45, 0.8, wave + 0.5 * wob) * smoothstep(1.7, 1.2, y) * ~limb
		band = band * np.maximum(smoothstep(0.95, 1.5, z), tail * smoothstep(-0.7, -0.1, nz))
		blotch = smoothstep(0.12, 0.32, K.fbm(P * np.array([0, 1, 1]) + np.array([3, 0, 0]) * np.sign(x)[:, None], 2.6, 3, 11))
		if variant == "Swamp":
			band = np.maximum(0.6 * band, 0.8 * blotch * ~head)
			col = mix(col, rgb(104, 116, 62), 0.6 * smoothstep(0.1, 0.35, K.fbm(P, 1.9, 3, 77)) * smoothstep(0.7, 1.3, z))
		col = mix(col, C["dark"], np.maximum(band, 0.55 * blotch * smoothstep(0.55, 0.9, z)) * (0.72 if variant != "Albino" else 0.6))
		# Pale belly, throat and inner legs.
		line = np.where(y > 1.7, 1.0, np.interp(y, [-5.6, -3.5, -1.6, 0, 1.5], [0.24, 0.5, 0.86, 0.86, 0.94]))
		under = smoothstep(0.12, -0.14, z - line - 0.1 * wob) * smoothstep(0.35, -0.35, nz) * ~limb
		under = np.maximum(under, limb * smoothstep(-0.35, -0.8, nz) * 0.7)
		col = mix(col, C["belly"], under)
		# Jaws: the pale lower one is flecked with dark, the lips are light.
		X, Y, Z = at.T
		rim = np.abs(Z - self.mouth_z(Y)) / self.SIZE
		lips = smoothstep(0.12, 0.03, rim) * smoothstep(self.JAW_Y - 0.1, self.JAW_Y + 0.25, Y) * head
		col = mix(col, C["belly"], 0.45 * lips)
		_, rnd, mid = K.cells(P, 6.0, 31)
		col = mix(col, C["dark"], 0.5 * head * (rnd > 0.72) * smoothstep(0.45, 0.25, mid))
		# Scutes: darker at the foot, a light worn keel.
		sc = smoothstep(0.006, 0.02, skin) * (nz > -0.5) * (z > 0.4) * (y < 1.75)
		col = mix(col, mix(C["scute"], C["light"], smoothstep(0.05, 0.13, skin) * 0.85), sc)
		col = np.where((sc > 0.5)[:, None], col, K.shade(self, col, C["dark"] if variant != "Albino" else rgb(206, 150, 134)))
		for sx in (-1, 1):
			col = mix(col, C["dark"] * 0.4, soft_ell(at, *self.nostril(sx), 0.35))
		depth = (self.jaw_half(Y) - np.abs(X)) / self.SIZE
		gap = smoothstep(0.072, 0.045, rim) * (Y > self.JAW_Y - 0.03) * (Y < self.TIP - 0.05)
		flat = smoothstep(0.55, 0.8, np.abs(nz)) * (np.sign(nz) == np.sign(self.mouth_z(Y) - Z))  # palate faces down, tongue floor up
		inside = gap * flat * smoothstep(-0.03, 0.02, depth)
		col = mix(col, mix(rgb(214, 142, 124), rgb(190, 100, 92), smoothstep(0.08, 0.3, depth)), inside)
		seam = smoothstep(0.04, 0.02, rim) * smoothstep(self.JAW_Y - 0.07, self.JAW_Y + 0.02, Y) * (1 - inside)
		col = mix(col, C["dark"] * 0.6, 0.8 * seam * (region == "head"))
		# Claws and teeth.
		B = self.bones()
		for key in ("FL", "FR", "BL", "BR"):
			c = np.array(B[f"Leg{key}_Hoof"][0])
			reach = np.hypot(X - c[0], Y - c[1] - 0.1 * self.SIZE) / self.SIZE
			lim = 0.31 if key[0] == "F" else 0.385
			col = mix(col, C["claw"], smoothstep(lim - 0.03, lim, reach) * (region == "foot") * (reach < 0.6) * (Z < 0.14 * self.SIZE))
		for bone, a, b, r in self.teeth():
			m = self.on_tooth(at, N, a, b, r)
			col = np.where(m[:, None], mix(rgb(214, 190, 140), rgb(250, 242, 218), smoothstep(0.03, 0.13, np.abs(Z - a[2]))), col)
		return np.clip(col, 0, 1)

	# -- motion --
	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":
			return SIDES[key[1]] * 0.2 * self.SIZE, (0.22 if key[0] == "F" else -0.18) * self.SIZE
		return 0.0, 0.0

	@staticmethod
	def sway(b, amps, w, lag=0.55, lift=0.0, head=1.0):
		"""An S wave: hips one way, chest the other, the head held straight, the tail following in a travelling
		wave. amps: hips, chest, tail (degrees); w: phase (radians), 0 when the left hind foot lands."""
		h, c, tl = amps
		b["Hips"] = Rz(-h * math.cos(w))
		b["Spine"] = Rz((h + c) * 0.5 * math.cos(w))
		b["Chest"] = Rz((h + c) * 0.5 * math.cos(w))
		b["Neck"] = Rz(-c * 0.5 * head * math.cos(w))
		b["Head"] = Rz(-c * 0.5 * head * math.cos(w))
		for i in range(4):
			b[f"Tail{i + 1}"] = Rz(tl * (0.7 + 0.25 * i) * math.cos(w - lag * (i + 1))) @ Rx(lift * (1.0 if i == 0 else 0.4))

	def motion(self, clip, t):
		R, T = {}, {}
		w = TAU * t
		f = t * self.CLIPS[clip]
		sin, cos = math.sin, math.cos
		if clip == "Idle":
			br = sin(w * 2)
			gape = spline(f, [(0, 0), (30, 0), (39, 1), (50, 1), (56, 0), (72, 0)])
			T["Hips"] = V(0, 0, 0.012 * br)
			R["Spine"], T["Spine"] = Rx(0.5 * br), V(0, 0, 0.012 * br)
			R["Chest"] = Rx(0.5 * br)
			R["Neck"] = Rz(5 * sin(w)) @ Rx(4 * gape + sin(w * 2 + 0.6))
			R["Head"] = Rz(5 * sin(w - 0.4)) @ Rx(9 * gape)
			R["Jaw"] = Rx(self.SHUT * (1 - gape) - 20 * gape)
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((3 + 3.5 * i) * sin(w - 0.6 * i))
		elif clip == "Walk":
			self.sway(R, (8, 8, 10), w)
			T["Hips"] = V(0.05 * sin(w), 0, 0.02 * cos(2 * w))
			R["Hips"] = R["Hips"] @ Ry(2.5 * sin(w))
			R["Neck"] = R["Neck"] @ Rx(1.5 * cos(2 * w))
			R["Jaw"] = Rx(self.SHUT)
		elif clip == "Run":
			self.sway(R, (12, 12, 15), w, 0.6, -2)
			T["Hips"] = V(0.05 * sin(w), 0, 0.03 + 0.06 * cos(2 * w - 2.4))
			R["Hips"] = R["Hips"] @ Ry(4 * sin(w)) @ Rx(2 + 1.5 * cos(2 * w))
			R["Neck"] = R["Neck"] @ Rx(4 - 2 * cos(2 * w))
			R["Jaw"] = Rx(-5 - 3 * cos(2 * w))
		elif clip == "Flee":
			pitch = 8 * cos(w - 1.75)
			T["Hips"] = V(0, 0, 0.1 + 0.13 * cos(w - 5.3))
			arch = 9 * cos(w - 0.4)
			R["Hips"] = Rz(4 * sin(w)) @ Rx(pitch)
			R["Spine"] = Rz(-3 * sin(w)) @ Rx(-arch * 0.7)
			R["Chest"] = Rx(-arch * 0.6)
			R["Neck"] = Rx(5 - 0.5 * pitch + 0.4 * arch)
			R["Head"] = Rx(4 - 0.5 * pitch + 0.5 * arch)
			R["Jaw"] = Rx(-13 - 5 * cos(w))
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((11 + 4 * i) * sin(w - 0.6 * i)) @ Rx((-7 if i == 0 else -1) - 0.7 * pitch * (0.9 if i == 0 else 0.35))
		elif clip == "Graze":
			k = lambda pts: spline(f, pts)
			down = k([(0, 0), (6, 0.1), (24, 1), (40, 1), (50, 0.1), (56, 0), (96, 0)])
			toss = k([(0, 0), (44, 0), (54, 1), (59, 0.75), (64, 1), (69, 0.8), (74, 1), (86, 0), (96, 0)])
			lunge = k([(0, 0), (32, 0), (36, -0.4), (40, 1), (45, 0), (96, 0)])
			T["Hips"] = V(0, 0.06 * lunge - 0.05 * down, -0.06 * down)
			R["Spine"] = Rx(-2 * down + 3 * toss)
			R["Chest"], T["Chest"] = Rx(-4 * down + 5 * toss), V(0, 0, -0.06 * down)
			side = k([(0, 0), (14, 6), (28, -5), (38, 0), (96, 0)])
			R["Neck"], T["Neck"] = Rz(side) @ Rx(self.DIP * down + 18 * toss), V(0, 0.12 * lunge, 0)
			shake = 7 * sin(TAU * f / 8) * k([(0, 0), (41, 0), (45, 1), (50, 0), (96, 0)])
			gape = k([(0, 0), (22, 2), (35, 24), (38, 25), (41, 2), (52, 4), (57, 18), (60, 3), (65, 16), (68, 2), (74, 9), (80, 0), (96, 0)])
			R["Head"] = Rz(side + shake) @ Rx(0.5 * down + 21 * toss + 0.85 * gape * (1 - toss) * down)
			R["Jaw"] = Rx(self.SHUT - gape)
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((3 + 3 * i) * sin(w * 2 - 0.6 * i)) @ Rx((-2.0 if i == 0 else 0) * down)
		elif clip == "Startle":
			k = lambda pts: spline(f, pts)
			rise = k([(0, 0), (3, 0.06), (6, -0.18), (9, 0.2), (12, 0.46), (14, 0.36), (17, -0.02), (19, -0.13), (23, 0.03), (30, 0)])
			pitch = k([(0, 0), (3, 3), (6, -2), (10, 9), (14, 5), (18, -3), (23, 1), (30, 0)])
			hiss = k([(0, 0), (3, 0.5), (6, 0.7), (10, 1), (21, 0.9), (26, 0.1), (30, 0)])
			T["Hips"] = V(0, k([(0, 0), (6, -0.08), (13, -0.12), (20, -0.02), (30, 0)]), rise)
			R["Hips"] = Rx(pitch)
			R["Spine"] = Rx(3 * hiss)
			R["Chest"] = Rx(4 * hiss)
			R["Neck"] = Rx(9 * hiss)
			R["Head"] = Rz(k([(0, 0), (17, 0), (19, 8), (21, -7), (23, 4), (26, 0), (30, 0)])) @ Rx(12 * hiss)
			R["Jaw"] = Rx(self.SHUT * (1 - hiss) - 34 * hiss)
			lash = k([(0, 0), (4, 12), (9, -18), (14, 18), (19, -12), (24, 5), (30, 0)])
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz(lash * (0.6 + 0.3 * i)) @ Rx(-(6 if i == 0 else 9) * hiss)
		elif clip == "Struggle":
			roll = 20 * sin(w)
			T["Hips"] = V(0.1 * sin(w), 0, 0.12 + 0.08 * cos(2 * w))
			R["Hips"] = Rz(9 * sin(w + 0.9)) @ Ry(roll) @ Rx(3 * sin(2 * w))
			R["Spine"] = Rz(-12 * sin(w + 0.9)) @ Ry(4 * sin(w - 0.5))
			R["Chest"] = Rz(-10 * sin(w + 0.6)) @ Ry(5 * sin(w - 0.8)) @ Rx(4)
			R["Neck"] = Rz(17 * sin(w + 0.1)) @ Rx(7 + 5 * sin(2 * w))
			R["Head"] = Rz(17 * sin(w - 0.4)) @ Ry(8 * sin(w - 0.7)) @ Rx(6 + 6 * sin(2 * w + 0.8))
			R["Jaw"] = Rx(-15 - 14 * sin(3 * w))
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((15 + 5 * i) * sin(w + 2.4 - 0.75 * i)) @ Rx(-5 if i < 2 else -3)
		elif clip == "Exhausted":
			br = sin(w * 3) + 0.2 * sin(w * 6)
			T["Hips"] = V(0, 0, -self.LIE + 0.012 * br)
			R["Hips"] = Rz(1.2 * sin(w))
			R["Spine"], T["Spine"] = Rx(1.6 * br), V(0, 0, 0.035 * br)
			R["Chest"], T["Chest"] = Rx(-1.2 * br), V(0, 0, 0.0)
			R["Neck"] = Rz(3 * sin(w - 0.5)) @ Rx(self.LIE_NECK - 0.6 * br)
			R["Head"] = Rz(3 * sin(w - 0.9)) @ Rx(7 + 0.8 * sin(w * 3 - 0.8))
			R["Jaw"] = Rx(-8 - 2.5 * sin(w * 3 - 0.5))
			drop = self.LIE_TAIL
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz(9 + 2 * i + 2.5 * sin(w - 0.5 * i)) @ Rx(drop[i])
		names = set(R) | set(T)
		return {n: (R.get(n, Rx(0)), T[n] * self.SIZE if n in T else None) for n in names}

	def air(self, clip, f, key):
		"""(dx, dy, dz, sole angle) of a foot the body has carried off the ground."""
		*move, angle = self.step(clip, f, key)
		return *(d * self.SIZE for d in move), angle

	def step(self, clip, f, key):
		sx, front = SIDES[key[1]], key[0] == "F"
		if clip == "Startle":
			a = spline(f, [(0, 0), (8, 0), (12, 1), (15, 0.6), (18, 0), (30, 0)])
			return sx * 0.18 * a, (0.12 if front else -0.1) * a, 0.02 * a, -30 * a
		w = TAU * f / self.CLIPS["Struggle"]
		p = {"FL": 0.0, "BR": 0.6, "FR": math.pi, "BL": math.pi + 0.6}[key]
		k = max(0.0, math.sin(w * 2 + p))
		return sx * 0.12 * k, 0.16 * math.sin(w * 2 + p + 1.2) * k, 0.2 * k, -35 * k


BABY = 0.45


def shrink(path, k):
	"""Scales a finished .glb: vertices, joints, their inverse bind matrices and every translation key."""
	raw = bytearray(open(path, "rb").read())
	size = struct.unpack_from("<I", raw, 12)[0]
	doc, start = json.loads(raw[20:20 + size]), 20 + size + 8
	todo = {}
	for m in doc["meshes"]:
		for p in m["primitives"]:
			todo[p["attributes"]["POSITION"]] = slice(0, 3)
	for s in doc.get("skins", []):
		todo[s["inverseBindMatrices"]] = slice(12, 15)
	for a in doc.get("animations", []):
		for c in a["channels"]:
			if c["target"]["path"] == "translation":
				todo[a["samplers"][c["sampler"]]["output"]] = slice(0, 3)
	for i, part in todo.items():
		acc = doc["accessors"][i]
		view = doc["bufferViews"][acc["bufferView"]]
		n = {"VEC3": 3, "MAT4": 16}[acc["type"]]
		assert acc["componentType"] == 5126 and view.get("byteStride", 4 * n) == 4 * n
		at = start + view.get("byteOffset", 0) + acc.get("byteOffset", 0)
		data = np.frombuffer(raw, np.float32, acc["count"] * n, at).reshape(-1, n)
		data[:, part] *= k
		if "min" in acc:
			acc["min"], acc["max"] = data.min(0).tolist(), data.max(0).tolist()
	for node in doc["nodes"]:
		if "translation" in node:
			node["translation"] = [v * k for v in node["translation"]]
	text = json.dumps(doc, separators=(",", ":")).encode()
	text += b" " * (-len(text) % 4)
	out = bytes(raw[:12]) + struct.pack("<I", len(text)) + bytes(raw[16:20]) + text + bytes(raw[20 + size:])
	open(path, "wb").write(out[:8] + struct.pack("<I", len(out)) + out[12:])


def main(sp):
	plain = kit.build_mesh

	def with_details(species, parts):
		ob = plain(species, parts)
		species.set_details(ob, parts)
		return ob
	kit.build_mesh = with_details
	L.run_quad(sp)


if __name__ == "__main__":
	main(BabyCrocodile())
	if "--draft" not in sys.argv and "--preview-only" not in sys.argv:
		root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Animals")
		for f in glob.glob(os.path.join(root, "BabyCrocodile_*.glb")) + glob.glob(os.path.join(root, "Clips", "BabyCrocodile_*.glb")):
			shrink(f, BABY)
