"""Farmerville cheetah generator (Blender 5.x, run as a Python module). Pipeline: zone6_common.py, zone9_common.py.

    /tmp/bvenv/bin/python assets/blender/cheetah.py --preview     # options in zone6_common.py

Built for speed: a small high-domed head with a short muzzle and black tear lines, a slender neck, a deep narrow
chest, a waist tucked high, shoulder blades above the back, long lean legs and a long tail that flattens to a bushy
ringed tip. About 4 studs to the ear tips, 7.4 long with the tail.

Clips (24 fps): Idle 72 (alert scanning), Walk 24 (light, shoulders high, head low), Run 11 and Flee 10 (rotary
gallop, both suspensions, the spine coils and unfolds), Graze 96 (crouched, lapping), Startle 33 (arched hop to
the side and a skip back), Struggle 24 (leaping, twisting, swatting), Exhausted 72 (panting fast), Squint 48.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from big_cat import TAIL_S, BigCat, torso_w  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, main, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 0.31
FRONT = dict(top=(0.95, 2.35), joint=(0.69, 1.45), foot=(0.9, 0.25), ground=1.02)
BACK = dict(top=(-1.05, 2.35), joint=(-1.62, 0.98), foot=(-1.36, 0.25), ground=-1.24)
FACE = np.array([0, 2.2, 3.5])  # the middle of the skull: everything on the head is measured from here

COMMON = dict(coat=rgb(214, 166, 100), back=rgb(194, 142, 78), pale=rgb(246, 235, 214), mark=rgb(42, 32, 29), tear=rgb(30, 23, 22),
	nose=rgb(44, 33, 33), mouth=rgb(48, 34, 32), ear=rgb(50, 38, 34), inner=rgb(222, 200, 172), mantle=rgb(222, 190, 142),
	tip=rgb(248, 242, 228), iris=rgb(206, 132, 40))


class Cheetah(Zone9Animal, BigCat):
	SPECIES = "Cheetah"
	VARIANTS = ["Golden", "King", "White", "Black"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 11, "Graze": 96, "Startle": 33, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	# Rotary gallop: hind left, hind right, stretched flight, front right, front left, gathered flight.
	GAITS = {
		"Walk": dict(duty=0.62, exc=1.5, lift=0.3, flex=55, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.28, exc=2.35, lift=0.5, flex=80, phase={"BL": 0.0, "BR": 0.1, "FR": 0.5, "FL": 0.6}),
		"Flee": dict(duty=0.23, exc=2.7, lift=0.6, flex=90, phase={"BL": 0.0, "BR": 0.08, "FR": 0.5, "FL": 0.58}),
	}
	VOXEL = 0.021
	TRIS = 5500
	LO, HI = (-0.85, -4.8, -0.05), (0.85, 3.1, 4.2)
	SIZE = ((0.9, 1.4), (7.0, 7.8), (3.9, 4.2))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.23, -0.15, 0.2, 0.4
	SNOUT_Y, SNOUT_MAX = 2.6, 0.35
	EYE = dict(r=0.066, sink=0.62, origin=(0.045, 2.2, 3.545), aim=(0.5, 0.86, 0.03), gaze=(0.42, 0.9, 0.04))
	LID = dict(open=38, low=-42, close=34, low_close=16, angry=18)
	NECK = dict(at=(0, 1.8, 3.12), axis=(0, 0.72, 0.69), reach=1.2)
	HEAD_LOOK = (0, -0.1, -0.12, 1.3)
	COATS = {
		"Golden": COMMON,
		"King": dict(COMMON, coat=rgb(228, 190, 130), back=rgb(214, 171, 107), mark=rgb(38, 29, 28), mantle=rgb(150, 122, 92), iris=rgb(188, 116, 40)),
		"White": dict(COMMON, coat=rgb(233, 221, 200), back=rgb(222, 207, 183), pale=rgb(247, 241, 229), mark=rgb(160, 139, 116), tear=rgb(104, 88, 78),
			nose=rgb(188, 136, 128), mouth=rgb(120, 98, 90), ear=rgb(160, 144, 128), inner=rgb(236, 212, 200), mantle=rgb(248, 243, 234),
			tip=rgb(255, 252, 246), iris=rgb(112, 160, 184)),
		"Black": dict(COMMON, coat=rgb(84, 68, 57), back=rgb(68, 55, 47), pale=rgb(116, 97, 82), mark=rgb(42, 34, 31), tear=rgb(24, 20, 20),
			nose=rgb(34, 28, 28), mouth=rgb(28, 22, 22), ear=rgb(40, 34, 33), inner=rgb(116, 98, 90), mantle=rgb(98, 85, 77),
			tip=rgb(140, 124, 112), iris=rgb(222, 156, 50)),
	}

	def __init__(self, voxel_scale=1.0):
		self.dots = {}
		Z.Animal.__init__(self, voxel_scale)  # everything here is in studs already: skip BigCat's scaling

	# -- anatomy --
	def tail(self):
		pts = [(-1.48, 2.7), (-1.84, 2.52), (-2.2, 2.1), (-2.58, 1.63), (-3.05, 1.3), (-3.58, 1.22), (-4.08, 1.4), (-4.44, 1.72)]
		x = np.linspace(0, len(pts) - 1, 28)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		S = L / L[-1]
		return out, np.interp(S, [0, 0.1, 0.3, 0.6, 0.88, 1], [0.15, 0.11, 0.092, 0.095, 0.135, 0.085]), S

	def tail_s(self, P):
		"""How far down the tail each point is, 0..1."""
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		return S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.05, 2.5), (0, -0.3, 2.58), "Root"),
			"Spine": ((0, -0.3, 2.58), (0, 0.5, 2.58), "Hips"),
			"Chest": ((0, 0.5, 2.58), (0, 1.25, 2.6), "Spine"),
			"Neck": ((0, 1.25, 2.6), (0, 1.96, 3.3), "Chest"),
			"Head": ((0, 1.96, 3.3), (0, 2.85, 3.4), "Neck"),
			"Jaw": ((0, 2.24, 3.27), (0, 2.68, 3.19), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.185, 2.1, 3.68), (sx * 0.27, 2.08, 3.92), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			out.append(Part(name, sdf, k, bones, region, tau=0.03))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		# Greyhound lines: a deep narrow keel, a waist tucked high, a light sloping rump.
		add("loin", ell((0, -0.35, 2.61), (0.3, 1.15, 0.33)), 0, torso_w, "torso")
		add("chest", ell((0, 0.72, 2.32), (0.355, 0.84, 0.69), rot_x(-9)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.08, 2.56), (0.32, 0.55, 0.4), rot_x(8)), 0.25, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: {"Chest": np.full(len(P), 0.6), f"LegF{s}_Upper": np.full(len(P), 0.4)})(s)
			add("shoulder" + s, ell((sx * 0.285, 0.98, 2.3), (0.155, 0.31, 0.52), rot_x(-16)), 0.12, fore, "torso")
			add("blade" + s, ell((sx * 0.15, 0.82, 2.85), (0.09, 0.32, 0.31), rot_x(8)), 0.11, fore, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.2 + 0.7 * smoothstep(2.3, 1.55, P[:, 2])))(s)
			hock = (lambda s: lambda P: (lambda l: {f"LegB{s}_Upper": 1 - l, f"LegB{s}_Lower": l})(0.5 * smoothstep(1.2, 0.98, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.255, -1.08, 2.18), (0.205, 0.45, 0.6), rot_x(14)), 0.24, thigh, "torso")
			add("knee" + s, ell((sx * 0.295, -0.9, 1.8), (0.14, 0.2, 0.32), rot_x(26)), 0.18, thigh, "leg")
			add("calf" + s, cone((sx * 0.305, -0.96, 1.68), (sx * LEG_X, -1.57, 1.04), 0.185, 0.088), 0.16, hock, "leg")
			add("heel" + s, ell((sx * LEG_X, -1.655, 1.01), (0.07, 0.075, 0.1), rot_x(-20)), 0.06, hock, "leg")
			add("elbow" + s, ell((sx * LEG_X, 0.6, 1.5), (0.085, 0.1, 0.13), rot_x(12)), 0.08,
				(lambda s: lambda P: {f"LegF{s}_Upper": np.full(len(P), 0.6), f"LegF{s}_Lower": np.full(len(P), 0.4)})(s), "leg")
		na, nb = (0, 1.2, 2.58), (0, 2.02, 3.36)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.72) / 0.28, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.36, 0.215), 0.22, neck_w, "torso")
		# The mane: one low smooth ridge from the nape over the withers. The paint does the rest.
		add("mane", cone((0, 1.66, 3.2), (0, 1.1, 2.94), 0.11, 0.11), 0.16, neck_w, "torso")
		add("withers", cone((0, 1.1, 2.94), (0, 0.45, 2.87), 0.11, 0.08), 0.16, torso_w, "torso")

		at = lambda x, y, z: (x, FACE[1] + y, FACE[2] + z)

		def head_w(P):
			j = smoothstep(FACE[2] - 0.235, FACE[2] - 0.27, P[:, 2]) * smoothstep(2.27, 2.45, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		# Head: small and round, the forehead high over a short muzzle.
		add("skull", ell(at(0, -0.01, 0.0), (0.285, 0.33, 0.265)), 0.1, head_w, "head")
		add("dome", ell(at(0, 0.1, 0.085), (0.19, 0.2, 0.185)), 0.1, head_w, "head")
		add("bridge", cone(at(0, 0.2, 0.03), at(0, 0.46, -0.105), 0.125, 0.07), 0.1, head_w, "head")
		add("snout", cone(at(0, 0.15, -0.12), at(0, 0.4, -0.17), 0.19, 0.125), 0.1, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell(at(sx * 0.17, 0.09, -0.09), (0.12, 0.19, 0.145)), 0.1, head_w, "head")
			add("jowl" + s, cone(at(sx * 0.13, 0.0, -0.2), at(sx * 0.055, 0.38, -0.285), 0.105, 0.06), 0.09, head_w, "head")
			add("brow" + s, cone(at(sx * 0.075, 0.285, 0.115), at(sx * 0.18, 0.215, 0.11), 0.04, 0.035), 0.07, const_w(Head=1), "head")
			add("pad" + s, ell(at(sx * 0.072, 0.44, -0.165), (0.098, 0.135, 0.088), rot_x(-6)), 0.045, head_w, "muzzle")
		add("nose", ell(at(0, 0.555, -0.09), (0.062, 0.038, 0.042), rot_x(-20)), 0.025, const_w(Head=1), "nose")
		add("chin", ell(at(0, 0.44, -0.29), (0.09, 0.105, 0.058)), 0.035, head_w, "muzzle")
		for s, sx in SIDES.items():  # small, round, set low and wide
			a, b = at(sx * 0.19, -0.1, 0.18), at(sx * 0.255, -0.11, 0.36)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s)
			turn = rot_z(-sx * 26) @ rot_y(sx * 30)
			c, h = at(sx * 0.222, -0.1, 0.262), at(sx * 0.252, -0.035, 0.272)
			add("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, (0.103, 0.06, 0.108), t), -sd_ellipsoid(P, h, (0.074, 0.066, 0.08), t)))(c, h, turn),
				0.03, w, "ear")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.tail_s(P)
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}

		def tail_d(P):  # flat like a rudder towards the tip
			flat = 1 + 0.55 * smoothstep(-2.5, -3.9, P[:, 1])
			return sd_polyline(P * np.stack([flat, np.ones(len(P)), np.ones(len(P))], 1), pts, rad)[0]
		add("tail", tail_d, 0.1, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.185, 0.115, 0.082)), ("B", BACK, "Hips", (0.2, 0.09, 0.08))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				low_w = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.22, bottom=0.2)
				if fb == "F":
					add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.12, upper_w, "leg")
					add("forearm" + s, ell((x, 0.755, 1.2), (0.105, 0.125, 0.34), rot_x(10)), 0.08, low_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.06, low_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.31, 0.2, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g - 0.01, 0.12), (0.142, 0.215, 0.13)), 0.06, w, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):  # toes
					add(f"toe{fb}{s}{i}", ell((x + i * 0.072, g + 0.165 - 0.035 * abs(i), 0.085), (0.044, 0.088, 0.085)), 0.02, w, "paw")
		return out

	def uv_scale(self, c):
		return 2.2 if c[1] > 1.95 and c[2] > 3.05 else 1.35 if c[1] > 1.2 and c[2] > 2.7 else 1.0

	# -- coat --
	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1) and crease shading (0..1), the same for every colour. Short hair, finer on the face."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			flow = np.tile([0.0, -1.0, -0.35], (len(P), 1))
			flow[np.isin(region, ["leg", "paw"])] = (0, -0.25, -1)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			flow[face] = (P - (FACE + np.array([0, 0.6, -0.05])))[face]
			body = 0.6 * Z.fur_strands(P, N, flow, 0.016, 0.12) + 0.5 * Z.fur_strands(P, N, flow, 0.045, 0.36)
			fine = 0.6 * Z.fur_strands(P, N, flow, 0.01, 0.07) + 0.4 * Z.fur_strands(P, N, flow, 0.025, 0.16)
			cache[len(P)] = np.where(face, fine, body), self.occlusion(P, N, (0.04, 0.1, 0.24))
		return cache[len(P)]

	def spots(self, P, N, region, king):
		"""How dark each point is (0..1). Solid ovals of every size, thrown on the skin at uneven distances, denser on
		the back and small on the head and legs. The king's are big and run together into blotches."""
		if king in self.dots:
			return self.dots[king]
		x, y, z = P.T
		ax = np.abs(x)
		head, tail = region == "head", region == "tail"
		s = np.where(tail, self.tail_s(P), 0)
		leg = np.isin(region, ["leg", "paw"])
		q = P - FACE
		face = head & (y > 1.95)
		low = smoothstep(2.3, 1.2, z) * ~tail * ~head
		top = smoothstep(2.35, 2.85, z)
		gap = 0.225 - 0.045 * top - 0.075 * low
		if king:
			gap = (0.31 - 0.03 * top) * (1 - low) + 0.17 * low
		gap = np.where(tail, 0.155, np.where(face, 0.082, np.where((y > 1.8) & (z > 2.8), 0.095, np.where((y > 1.4) & (z > 2.8), 0.13, gap))))
		ok = ~np.isin(region, ["muzzle", "nose", "ear"]) & ~(tail & (s > 0.56)) & (z > 0.16)
		ok &= ~face | ((q[:, 2] > 0.12) & (q[:, 1] < 0.26)) | ((ax > 0.2) & (q[:, 1] < 0.14) & (q[:, 2] > -0.12))
		ok &= ~((N[:, 2] < -0.3) & ~leg & ~tail & ~head)  # clean belly
		ok &= ~(leg & (N[:, 0] * np.sign(x) < -0.3))  # and inner legs
		ok &= ~((y > 1.0) & (ax < 0.27) & (N[:, 2] < 0.12) & (N[:, 1] > -0.2) & ~leg & ~head)  # and throat
		if king:
			ok &= ~((ax < 0.27) & (N[:, 2] > 0.4) & (y < 1.6) & ~tail & ~head)  # the stripes go here
		for e in self.eyes.values():
			ok &= _len(P - e["c"]) > 0.125
		rng = random.Random(5)
		where = np.nonzero(ok)[0]
		big_area = where[~face[where]]
		pick = rng.sample(list(big_area), min(16000, len(big_area))) + rng.sample(list(where[face[where]]), min(2500, int(face[where].sum())))
		C, G, A, R, L = [], [], [], [], []
		Ca, Ga = np.zeros((6000, 3)), np.zeros(6000)
		m = 0
		for i in pick:
			g = gap[i] * rng.choice((0.72, 0.9, 1.0, 1.12, 1.25))
			if m and (_len(Ca[:m] - P[i]) < 0.5 * (Ga[:m] + g) * 0.94).any():
				continue
			Ca[m], Ga[m] = P[i], g
			m += 1
			turn = math.radians(rng.gauss(90 if leg[i] else 12, 32))  # ovals mostly lie along the body, or down the leg
			a = np.array([0, math.cos(turn), math.sin(turn)])
			a = a - (a @ N[i]) * N[i]
			A.append(a / max(np.linalg.norm(a), 1e-6))
			R.append(g * rng.uniform(0.27, 0.35) * (1.12 if king and g > 0.2 else 1))
			L.append(rng.uniform(1.05, 1.5) * (1.35 if king and g > 0.2 else 1))
		C, A, R, L = Ca[:m], np.array(A), np.array(R), np.array(L)
		amp = np.where(gap < 0.1, 0.012, 0.035)[:, None] * (1.9 if king else 1)
		W = P + (np.stack([Z.noise3(P * (7 if king else 13) + o) for o in (0, 17, 41)], 1) - 0.5) * amp * 1.5  # no two outlines match
		dark = np.zeros(len(P))
		for a in range(0, len(P), 8000):
			v = W[a:a + 8000][:, None] - C[None]
			along = np.einsum("ijk,jk->ij", v, A)
			d2 = np.maximum((v * v).sum(2) - along ** 2, 0) * L + along ** 2 / L
			if king:  # neighbours melt together
				f = np.exp(-1.5 * (d2 / R ** 2 - 1)).sum(1)
				dark[a:a + 8000] = smoothstep(0.55, 0.9, f)
			else:
				dark[a:a + 8000] = smoothstep(0.1, -0.1, (np.sqrt(d2) / R).min(1) - 1)
		if king:  # three thick stripes from the withers to the tail
			on = np.isin(region, ["torso", "leg"]) * smoothstep(1.55, 1.4, y) * smoothstep(0.1, 0.3, N[:, 2]) * (z > 2.5)
			wob = Z.noise3(P * 4) - 0.5
			mid = smoothstep(0.012, -0.012, ax - (0.052 + 0.035 * wob))
			at = 0.175 + 0.05 * wob - 0.05 * smoothstep(-0.9, -1.5, y)
			side = smoothstep(0.012, -0.012, np.abs(ax - at) - (0.04 + 0.03 * (Z.noise3(P * 5 + 9) - 0.5)))
			dark = np.maximum(dark, on * np.maximum(mid, side))
			dark = np.maximum(dark, tail * (s < 0.5) * smoothstep(0.012, -0.012, ax - 0.045 - 0.04 * wob) * (N[:, 2] > 0))
		# Tail: rings that grow towards the white tip, a little ragged.
		rag = 0.016 * (Z.noise3(P * 9) - 0.5)
		for c, h in ((0.61, 0.016), (0.7, 0.021), (0.79, 0.026), (0.885, 0.033)):
			dark = np.maximum(dark, tail * smoothstep(0.004, -0.004, np.abs(s + rag - c) - h * (1.2 if king else 1)))
		self.dots[king] = dark
		return dark

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.on_lid = kind[kind != Z.EYE] >= Z.LID_UP  # lids keep the coat's colour, so the squint reads
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		C, lid = self.COATS[variant], self.on_lid
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		q = P - FACE
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		tail, skull = region == "tail", region == "head"
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		on = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((q - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(2.35, 2.95, z) * smoothstep(-0.1, 0.8, nz) * ~head)
		col = mix(col, C["back"], 0.5 * skull * smoothstep(0.1, 0.24, q[:, 2]))
		# Silky pale belly, keel, throat, inner legs and lower face.
		pale = smoothstep(0.1, -0.5, nz) * smoothstep(2.6, 2.2, z) * ~is_leg * ~head * ~tail
		pale = np.maximum(pale, 0.55 * smoothstep(2.15, 1.75, z) * (region == "torso") * (y > -0.5))
		pale = np.maximum(pale, 0.9 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)))
		pale = np.maximum(pale, smoothstep(0.35, -0.1, nz) * smoothstep(0.95, 1.2, y) * smoothstep(0.32, 0.18, ax) * ~is_leg * ~head)
		pale = np.maximum(pale, 0.5 * tail * smoothstep(0.1, -0.7, nz))
		pale = np.maximum(pale, 0.6 * (region == "paw") * smoothstep(0.3, 0.12, z))
		pale = np.maximum(pale, head * smoothstep(-0.15, -0.24, q[:, 2]))
		for sx in (-1, 1):
			pale = np.maximum(pale, head * on((sx * 0.085, 0.46, -0.17), (0.13, 0.19, 0.095), 0.2))
			pale = np.maximum(pale, 0.7 * skull * on((sx * 0.15, 0.27, 0.13), (0.07, 0.12, 0.03), 0.5))
			pale = np.maximum(pale, 0.6 * skull * on((sx * 0.19, 0.24, -0.09), (0.1, 0.13, 0.075), 0.7))
		col = mix(col, C["pale"], pale)
		# The mane: longer, paler, smoky hair on the nape and withers.
		mane = smoothstep(0.24, 0.08, ax + 0.05 * strands) * smoothstep(0.15, 0.5, nz) * smoothstep(0.35, 0.8, y) * smoothstep(2.03, 1.9, y) * ~is_leg * ~head
		col = mix(col, C["mantle"], 0.75 * mane)
		dark = self.spots(P, N, region, variant == "King")
		col = mix(col, C["mark"], dark * (1 - 0.55 * mane * (variant != "King")) * (0.96 + 0.04 * strands))
		col = mix(col, C["tip"], tail * smoothstep(0.93, 0.945, np.where(tail, self.tail_s(P), 0) + 0.012 * strands))
		col[lid] = C["coat"]
		# Ears: dark backs with a tawny rim, soft pale inside.
		c = np.stack([ax - 0.222, q[:, 1] + 0.1, q[:, 2] - 0.262], 1)
		inside = smoothstep(0.0, 0.35, N[:, 1] + 0.35 * N[:, 0] * np.sign(x))
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], np.maximum(smoothstep(0.085, 0.1, _len(c)), smoothstep(-0.02, -0.08, c[:, 2])))
		ec = mix(ec, mix(C["ear"] * 1.25, C["inner"], smoothstep(0.015, 0.08, _len(c + np.array([-0.01, 0, 0.03])))), 0.92 * inside)
		col = np.where((region == "ear")[:, None], ec, col)
		# Nose, the split under it, the mouth and rows of whisker dots.
		nose = head * on((0, 0.58, -0.088), (0.066, 0.052, 0.045), 0.1)
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.35, on((sx * 0.033, 0.6, -0.1), (0.016, 0.04, 0.011)) * nose)
		line = smoothstep(0.011, 0.004, ax) * (q[:, 1] > 0.5) * (q[:, 2] < -0.105) * (q[:, 2] > -0.24)
		mz = -0.243 + 0.03 * smoothstep(0.38, 0.22, q[:, 1])
		line = np.maximum(line, smoothstep(0.015, 0.005, np.abs(q[:, 2] - mz)) * smoothstep(0.215, 0.25, q[:, 1]))
		col = mix(col, C["mouth"], 0.88 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.03, 0.012), (-0.015, 0.02), (-0.06, 0.026), (0.02, -0.018), (-0.03, -0.014), (-0.075, -0.008)):
				p = self.march(FACE + np.array([sx * 0.06, 0.44 + dy, -0.165 + dz]), (sx, 0.55, 0))
				col = mix(col, C["mouth"], 0.65 * soft(p, (0.0085, 0.0085, 0.0085)) * (region == "muzzle"))
		# Eye liner, and the tear line: from the inner corner down beside the nose, then curving out to the corner of the mouth.
		for e in self.eyes.values():
			c, sx = e["c"], e["sx"]
			col = mix(col, C["tear"], 0.95 * soft(c, (0.082, 0.085, 0.078), 0.1) * head * ~lid)
			keys = [(0.31, 0.03), (0.34, -0.035), (0.345, -0.095), (0.31, -0.155), (0.265, -0.218)]
			way = []
			for u in np.linspace(0, 4, 25):
				py, pz = (spline(u, [(i, k[j]) for i, k in enumerate(keys)]) for j in (0, 1))
				way.append(self.march(FACE + np.array([0, py - 0.03, pz]), (sx, 0.2, 0)))
			d = np.min([_len(P - w) - 0.022 + 0.0002 * i for i, w in enumerate(way)], 0)
			col = mix(col, C["tear"], 0.96 * smoothstep(0.006, -0.005, d) * np.isin(region, ["head", "muzzle"]) * ~lid)
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.012, 0.004, np.abs(ax - LEG_X - i * 0.072)) * smoothstep(g + 0.1, g + 0.15, y) * smoothstep(g + 0.4, g + 0.35, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.18))
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		shade = np.where(lid, 0.05, np.where(region == "ear", 0.15, 0.4)) * crease
		return col * (light * (1 + 0.1 * strands * (1 - nose)) * (1 - shade))[:, None]

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=23, ring=62, lid=0.7)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))
		q = lambda *p: spline(f, p)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			# Watching the plain: the head snaps to one side, holds, then to the other.
			look = spline(f, [(0, 0), (8, 0), (14, 25), (32, 23), (40, -20), (58, -24), (66, 0)], 72)
			up = spline(f, [(0, 0), (14, 4), (32, 5), (40, 0), (58, 2), (66, 0)], 72)
			br = s(3)
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(0.45 * look) @ Rx(up + 0.6 * br), None)
			b["Head"] = (Rz(0.55 * look) @ Ry(0.12 * look) @ Rx(-0.7 * up), None)
			ears(Rz(16 * pulse(t, 0.3, 0.05)) @ Rx(-8 * pulse(t, 0.3, 0.05)), Rz(-16 * pulse(t, 0.7, 0.05)) @ Rx(-8 * pulse(t, 0.7, 0.05)))
			tail(Rz(5 * s(1)), Rz(8 * s(1, -0.12)), Rz(12 * s(1, -0.24)), Rz(20 * s(2, -0.2)) @ Rx(-10 * s(1)))
		elif clip == "Walk":
			b["Hips"] = (Rz(4 * s(1, 0.05)) @ Ry(3 * s(1)), v(0, 0, -0.1 + 0.025 * s(2, 0.1)))
			b["Spine"] = (Rz(-4 * s(1, 0.05)) @ Ry(-1.5 * s(1)) @ Rx(-1), None)
			b["Chest"] = (Rz(-4 * s(1, 0.1)) @ Ry(-5 * s(1, 0.25)), v(0, 0, 0.03 + 0.03 * s(2, 0.35)))
			b["Neck"] = (Rz(3.5 * s(1, 0.1)) @ Rx(-31 + 2.5 * s(2, 0.1)), None)
			b["Head"] = (Rz(1.5 * s(1, 0.1)) @ Rx(27 - 2 * s(2, 0.1)), None)
			ears(Rx(4 * s(2, 0.3)))
			tail(Rz(7 * s(1, 0.4)), Rz(9 * s(1, 0.28)), Rz(12 * s(1, 0.16)), Rz(15 * s(1, 0.04)) @ Rx(-10))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.0 if fast else 0.72
			coil = c(0.92)  # 1: gathered, back rounded, hind feet past the front ones; -1: stretched flat out
			b["Hips"] = (Rx(A * (3 + 15 * c(0.95))), v(0, A * 0.14 * coil, -0.24 + 0.1 * A * math.cos(2 * TAU * (t - 0.42))))
			b["Spine"] = (Rx(A * (-4 - 17 * coil)), v(0, -A * 0.08 * coil, 0))
			b["Chest"] = (Rx(A * (-1 - 13 * coil)), v(0, -A * 0.08 * coil, 0))
			# The head stays level and steady on the prey.
			b["Neck"] = (Rx(-20 + A * 8 * coil), None)
			b["Head"] = (Rx(20 + A * 6 * coil), None)
			b["Jaw"] = (Rx(-9 - 4 * c(0.3) if fast else -3), None)
			ears(Rx(48 + 6 * s(2)) if fast else Rx(20 + 8 * c(0.4)))
			w = 1.0 if fast else 0.7
			tail(Rz(w * 9 * s(1)) @ Rx(-24 - A * 12 * c(0.95)), Rz(w * 10 * s(1, -0.1)) @ Rx(-16 - 7 * c(0.1)),
				Rz(w * 12 * s(1, -0.2)) @ Rx(-2 - 8 * c(0.25)), Rz(w * 14 * s(1, -0.3)) @ Rx(26 - 10 * c(0.4)))
		elif clip == "Graze":
			# Elbows out, shoulder blades up, rump high: lapping, with a quick look round now and then.
			lap = s(12)
			b["Hips"] = (Rx(-9), v(0, 0.05, -0.12))
			b["Spine"] = (Rx(-9 + 0.5 * s(3)), None)
			b["Chest"] = (Rx(-6 + 0.5 * s(3)), v(0, 0, -0.4))
			b["Neck"] = (Rz(8 * s(1)) @ Rx(-60 + 1.5 * s(2)), v(0, 0.04, -0.08))
			b["Head"] = (Rz(6 * s(1, 0.12)) @ Rx(38 + 2 * lap), None)
			b["Jaw"] = (Rx(-6 - 5 * s(12, 0.2)), None)
			ears(Rx(-6 - 16 * pulse(t, 0.42, 0.05)) @ Rz(12 * pulse(t, 0.42, 0.05)), Rx(-6 - 16 * pulse(t, 0.8, 0.05)))
			tail(Rz(5 * s(1)) @ Rx(6), Rz(8 * s(1, -0.1)), Rz(13 * s(2, -0.2)), Rz(20 * s(2, -0.35)) @ Rx(-12))
		elif clip == "Startle":
			# A stiff-legged hop to the side with the back in a high arch, then a skip back.
			side = q((0, 0), (6, 0), (13, 0.62), (20, 0.62), (27, 0), (33, 0))
			rise = q((0, 0), (3, -0.14), (5, -0.26), (7, 0.02), (10, 0.66), (12, 0.72), (15, 0.14), (17, -0.14), (20, -0.16), (22, 0.12), (24, 0.36), (26, 0.14),
				(28, -0.12), (30, -0.06), (33, 0))
			arch = q((0, 0), (4, 5), (8, -16), (12, -28), (17, -20), (20, -18), (24, -18), (28, -4), (33, 0))
			b["Hips"] = (Rz(q((0, 0), (5, 0), (13, 16), (20, 14), (27, 0), (33, 0))) @ Rx(-0.8 * arch), v(side, 0, rise))
			b["Spine"], b["Chest"] = (Rx(arch), None), (Rx(arch * 0.8), None)
			b["Neck"] = (Rz(q((0, 0), (12, -14), (20, -16), (28, 0), (33, 0))) @ Rx(q((0, 0), (3, 10), (6, -4), (11, 12), (17, -4), (22, 6), (28, -4), (33, 0))), None)
			b["Head"] = (Rz(q((0, 0), (12, -10), (20, -12), (28, 0), (33, 0))) @ Rx(q((0, 0), (4, 4), (11, 14), (17, 20), (24, 12), (33, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, -6), (9, -24), (14, -26), (20, -24), (26, -10), (31, 0), (33, 0))), None)
			ears(Rx(q((0, 0), (3, -10), (7, 42), (24, 44), (33, 0))))
			puff = q((0, 0), (5, 6), (11, 32), (18, 28), (24, 30), (29, 8), (33, 0))
			idle = q((0, 1), (7, 0), (27, 0), (33, 1))  # the tail leaves from Idle's first frame and ends there
			tail(Rx(-1.7 * puff), Rx(-0.8 * puff) @ Rz(-5.5 * idle), Rx(-0.3 * puff) @ Rz(-12 * idle), Rx(0.6 * puff) @ Rz(-11.8 * idle + q((0, 0), (15, 0), (18, 22), (22, -22), (26, 12), (33, 0))))
		elif clip == "Struggle":
			# Two leaps a loop on the hind legs, the body wrung one way and then the other, front paws swatting.
			hop = max(0.0, s(2, -0.12))
			up = 25 + 9 * s(2, 0.05)
			tw = 13 * s(1)
			b["Hips"] = (Rz(0.8 * tw) @ Ry(6 * s(1, 0.1)) @ Rx(up * 0.7), v(0.1 * s(1, 0.1), -0.1, -0.2 + 0.52 * hop))
			b["Spine"] = (Rz(-1.1 * tw) @ Ry(8 * s(1, 0.1)) @ Rx(up * 0.35 - 12 * hop), None)
			b["Chest"] = (Rz(-tw) @ Ry(9 * s(1, 0.15)) @ Rx(up * 0.1 - 8 * hop), None)
			b["Neck"] = (Rz(20 * s(1, 0.35)) @ Rx(-18 + 9 * s(2, 0.3)), None)
			b["Head"] = (Rz(16 * s(1, 0.25)) @ Ry(-12 * s(1, 0.25)) @ Rx(-6 + 10 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-19 - 7 * s(3)), None)
			ears(Rx(44 + 8 * s(3)))
			tail(Rz(22 * s(1, 0.4)) @ Rx(-14 - 10 * hop), Rz(22 * s(1, 0.28)) @ Rx(-6), Rz(26 * s(1, 0.16)), Rz(30 * s(2, -0.3)))
		elif clip == "Exhausted":
			# Overheated after the sprint: very quick shallow pants, the head hanging, legs braced.
			br = s(10)
			sway = s(1)
			b["Hips"] = (Ry(2 * sway) @ Rx(0.5), v(0, 0.03 * sway, -0.16 + 0.008 * br))
			b["Spine"] = (Rx(-2.5 + 1.5 * br), v(0, 0, 0.022 * br))
			b["Chest"] = (Rx(-4 + 1.2 * br), v(0, 0, -0.1 + 0.022 * br))
			b["Neck"] = (Rz(5 * s(1, -0.07)) @ Rx(-50 + 2 * s(2) + 2 * s(10, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(30 + 2.5 * s(10, -0.2)), None)
			b["Jaw"] = (Rx(-18 - 5 * s(10, -0.1)), None)
			ears(Rx(18 + 2 * br) @ Ry(-12), Rx(18 + 2 * br) @ Ry(12))
			tail(Rx(14 + 2 * sway), Rx(6), Rz(5 * sway) @ Rx(-6), Rz(8 * s(1, -0.1)) @ Rx(-20))
		return b

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		if clip != "Walk" and not leg["front"]:  # the hind feet swing past the outside of the front ones
			s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
			if s > 0:
				F.x += 0.17 * math.sin(math.pi * s) * (1 if leg["ground"].x > 0 else -1)
		return F, th

	def leg_target(self, clip, t, f, key, leg, P):
		front, side = leg["front"], 1 if leg["ground"].x > 0 else -1
		if clip == "Startle":
			air = spline(f, [(0, 0), (6, 0), (11, 1), (14, 0.2), (15.5, 0), (33, 0)])
			spot = self.stance(P, leg, dx=0.62 if 11 <= f < 24 else 0.0)  # where it stands between the hops
			return self.air_follow(P, leg, dy=(-0.1 if front else 0.12) * air, dz=0.04 * air, pitch=-34 if front else -24, blend=0.42, plant=spot)
		if clip == "Struggle":
			if not front:
				return self.air_follow(P, leg, dy=-0.05, pitch=-35, blend=0.2)
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))  # each paw strikes twice a loop
			return self.air_follow(P, leg, dy=0.05 + 0.75 * w, dz=0.45 + 0.7 * w, dx=-side * 0.1 * w, pitch=-35 + 70 * w, blend=0.05)
		return None


if __name__ == "__main__":
	main(Cheetah)
