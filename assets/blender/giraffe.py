"""Farmerville giraffe generator (Blender 5.x, run as a Python module; pipeline in zone6_common.py, zone9_common.py).

    /tmp/bvenv/bin/python assets/blender/giraffe.py --preview     # options in zone6_common.py

Modelled about 11.5 studs to the tips of the ossicones, 6.8 at the withers, 7.7 from tail to muzzle, 1.7 wide at the ears;
the files are 1.3 times that (GROW: 15 studs tall).
Bones: the shared four-legged set, plus Jaw and two extra neck bones (Chest > Neck > Neck2 > Neck3 > Head).

Clips (24 fps): Idle 72 (chewing the cud), Walk 40 (steady_legs.py: straight legs, the feet set in under the body; the legs of one side swing almost together, the neck swings
fore and aft), Run 18 and Flee 14 (a rolling gallop, the hind feet landing outside the front ones, the neck pumping),
Graze 96 (front legs splayed, muzzle on the ground), Startle 36 (the head whips up, half a rear and a stamp),
Struggle 32 (neck swinging, front legs striking, then a buck), Exhausted 72 (neck drooping), Squint 48.
Speeds are printed at the end of the run.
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
from zone6_common import (BODY, EYE, SIDES, TAU, Part, Rx, Ry, Rz, _len, camera, const_w, fur_strands, main, mix, noise3, pulse, rgb,  # noqa: E402
	rot_x, sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline)
from grown import Grown  # noqa: E402
from steady_legs import SteadyLegs  # noqa: E402
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 0.46
FRONT = dict(top=(0.95, 5.05), joint=(1.13, 2.5), foot=(0.95, 0.58), ground=1.06)
BACK = dict(top=(-1.62, 4.95), joint=(-2.04, 2.55), foot=(-1.78, 0.58), ground=-1.67)
NECK_PTS = ((1.05, 5.65), (1.7, 6.95), (2.22, 8.2), (2.66, 9.35), (3.02, 10.36))  # (y, z) from the chest to the poll
NECK_S = (0.08, 0.38, 0.68, 1.0)  # where Neck, Neck2, Neck3 and Head start along that curve
HEAD_O, HEAD_TILT = np.array([0, 3.05, 10.51]), -24  # the head is modelled along its own axis, nose down
HEAD_R = rot_x(HEAD_TILT)
TAIL_PTS = ((-2.27, 5.48), (-2.68, 5.23), (-2.9, 4.6), (-2.98, 3.85), (-3.04, 3.1), (-3.08, 2.35))
TAIL_S = (0.0, 0.34, 0.67, 1.0)


def head_at(x, y, z):
	return HEAD_O + HEAD_R @ np.array([x, y, z], float)


def to_head(P):
	return (P - HEAD_O) @ HEAD_R


def curve(pts, n):
	"""A smooth (x = 0) curve through (y, z) points and the share of its length at each sample."""
	x = np.linspace(0, len(pts) - 1, n)
	C = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
	L = np.concatenate([[0], np.cumsum(_len(np.diff(C, axis=0)))])
	return C, L / L[-1]


NECK_C, NECK_L = curve(NECK_PTS, 22)
TAIL_C, TAIL_L = curve(TAIL_PTS, 22)
NECK_RAD = 0.35 + 0.5 * (1 - NECK_L) ** 1.35  # half its depth; it is flatter from the sides
EAR = ((0.24, -0.2, 0.15), (0.84, -0.42, 0.2))  # root and tip of the right ear, on the head's axes


def mane_line(n=46):
	"""Ridge of the mane along the back of the neck: points and radii, a little uneven like cropped hair."""
	d = np.gradient(NECK_C, axis=0)
	d /= _len(d)[:, None]
	back = np.stack([d[:, 0], -d[:, 2], d[:, 1]], 1)
	s = np.linspace(0.1, 1.0, n)
	C = np.stack([np.interp(s, NECK_L, (NECK_C + back * (NECK_RAD + 0.01)[:, None])[:, i]) for i in range(3)], 1)
	i = np.arange(n)
	return C, (0.165 + 0.01 * np.sin(i * 1.7) + 0.008 * np.sin(i * 0.63)) * np.interp(s, (0.1, 0.25, 0.95, 1), (0.4, 1, 1, 0.8))


MANE_C, MANE_R = mane_line()


EAR_HALF = ((0, 0.2, 0.45, 0.7, 0.9, 1), (0.075, 0.125, 0.155, 0.125, 0.06, 0.012))  # half its width along its length


def ear_frame(a, b):
	"""Length and axes (along, across, front) of an ear; its hollow faces forward."""
	n = _len(b - a)
	u = (b - a) / n
	fwd = np.array([-0.35 * u[1] * np.sign(u[0]), 1.0, 0.1])
	fwd = fwd - (fwd @ u) * u
	fwd /= _len(fwd)
	return n, u, np.cross(u, fwd), fwd


def ear_sdf(P, a, b):
	"""A leaf: narrow at the root, widest in the middle, pointed. Only for the skin weights and the paint; ear_mesh is what shows."""
	n, u, side, fwd = ear_frame(a, b)
	q = P - a
	t, w, v = q @ u / n, q @ side, q @ fwd
	half = np.interp(t, *EAR_HALF)
	return np.maximum(np.hypot(w / half * 0.05, v - 0.03) - 0.05, np.maximum(t - 1, -t) * n) * 0.6


def ear_mesh(a, b, rows=9, cols=6):
	"""The same leaf as clean quads, hollow in front, with edges that curl forward: decimating so thin a sheet tore its edge."""
	n, u, side, fwd = ear_frame(a, b)
	V, F, ring = [], [], 2 * cols
	for i in range(rows):
		t = i / (rows - 1)
		half = spline(t, list(zip(*EAR_HALF)))
		for j in range(ring):
			an = TAU * j / ring
			w = math.cos(an)
			thick = (0.022 + 0.05 * (1 - t) ** 3) * min(1, half / 0.1)
			v = 0.075 * w * w * min(1, half / 0.155) * smoothstep(0, 0.25, t) + thick * math.sin(an) - 0.05 * math.sin(math.pi * t)
			V.append(a + u * n * t + side * half * w + fwd * v)
	for i in range(rows - 1):
		for j in range(ring):
			k = (j + 1) % ring
			F.append([i * ring + j, (i + 1) * ring + j, (i + 1) * ring + k, i * ring + k])
	F.append([(rows - 1) * ring + j for j in range(ring)][::-1])
	A = [V[k] for k in F[ring * (rows // 2)]]  # outwards
	mid = np.mean(V[ring * (rows // 2):ring * (rows // 2 + 1)], 0)
	if np.cross(A[2] - A[0], A[3] - A[1]) @ (np.mean(A, 0) - mid) < 0:
		F = [f[::-1] for f in F]
	return V, F


HORN_TOP = ((0.175, -0.2, 0.56), (0.19, -0.35, 0.81))  # the right horn from half-way up to its tip, on the head's axes


def tuft_mesh(a, b, ring=10):
	"""The rounded cap of black hair on a horn, a clean closed shape slipped over the end of the stalk."""
	n = _len(b - a)
	u = (b - a) / n
	e1 = np.cross(u, (1.0, 0, 0))
	e1 /= _len(e1)
	e2 = np.cross(u, e1)
	prof = ((0.02, 0.066), (0.12, 0.084), (0.6, 0.093), (0.98, 0.094), (1.17, 0.08), (1.28, 0.05))  # along, radius
	V = [a + u * n * t + rad * (math.cos(TAU * j / ring) * e1 + math.sin(TAU * j / ring) * e2) for t, rad in prof for j in range(ring)]
	F = [[i * ring + j, i * ring + (j + 1) % ring, (i + 1) * ring + (j + 1) % ring, (i + 1) * ring + j] for i in range(len(prof) - 1) for j in range(ring)]
	F.append([(len(prof) - 1) * ring + j for j in range(ring)])
	return V, F


def along(P, C, L):
	"""Where along the curve each point is, 0..1."""
	best, s = np.full(len(P), 1e9), np.zeros(len(P))
	for i in range(len(C) - 1):
		t = seg_t(P, C[i], C[i + 1])
		d = _len(P - (C[i] + t[:, None] * (C[i + 1] - C[i])))
		m = d < best
		best[m], s[m] = d[m], (L[i] + (L[i + 1] - L[i]) * t)[m]
	return s


def hats(s, centres, names):
	"""Smooth weights: each bone is full at its own centre and fades to its neighbours."""
	return {n: np.interp(s, centres, np.eye(len(centres))[i]) for i, n in enumerate(names)}


def neck_w(P):
	return hats(along(P, NECK_C, NECK_L), (0.02, 0.23, 0.53, 0.83, 1.0), ("Chest", "Neck", "Neck2", "Neck3", "Head"))


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.4 - y) / 0.95, 0, 1)
	wc = np.clip((y + 0.05) / 0.9, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


class Giraffe(Grown, SteadyLegs, Zone9Animal):
	GROW = 1.3
	SPECIES = "Giraffe"
	VARIANTS = ["Golden", "Reticulated", "White", "Dark"]
	CLIPS = {"Idle": 72, "Walk": 40, "Run": 18, "Graze": 96, "Startle": 36, "Flee": 14, "Struggle": 32, "Exhausted": 72}
	GAITS = {
		# Straight legs with the feet set in under the body: knees and hocks that stay bent, on feet set wide, look bow-legged.
		"Walk": dict(duty=0.7, exc=2.8, lift=(0.16, 0.16), flex=(28, 26), off=(9, 16), land=3, swing=(0.3, 0.14), hike=(0.12, 0.06), narrow=(0.12, 0.08),
			phase={"BL": 0.0, "FL": 0.14, "BR": 0.5, "FR": 0.64}),
		"Run": dict(duty=0.38, exc=2.9, lift=0.85, flex=70, phase={"BL": 0.0, "BR": 0.1, "FL": 0.44, "FR": 0.56}),
		"Flee": dict(duty=0.33, exc=3.4, lift=1.05, flex=82, phase={"BL": 0.0, "BR": 0.08, "FL": 0.44, "FR": 0.54}),
	}
	VOXEL = 0.03
	TRIS = 4640
	MAX_TRIS = 6500
	TEX_RES = 800
	LO, HI = (-1.4, -3.75, -0.08), (1.4, 5.1, 12.0)
	SIZE = ((1.5, 2.0), (7.0, 8.4), (11.4, 11.8))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.24, -0.2, 0.3, 0.42
	EYE = dict(r=0.092, sink=0.8, origin=tuple(head_at(0.05, 0.37, 0.12)), aim=(0.93, 0.32, 0.12), gaze=(0.86, 0.5, 0.0))
	NECK = dict(at=(0, 2.68, 9.4), axis=(0, 0.39, 0.92), reach=1.2)
	LID = dict(Zone9Animal.LID, open=52, close=55, low=-50, low_close=14, angry=12)  # wide and round at rest; a slant in the squint that still leaves the corners open
	HEAD_LOOK = (0, 0.25, -0.1, 2.5)
	SNOUT_Y, SNOUT_MAX = 4.2, 0.25
	START_AIR = 0

	# -- anatomy --
	def bones(self):
		n = lambda s: tuple(np.interp(s, NECK_L, NECK_C[:, i]) for i in range(3))
		tl = lambda s: tuple(np.interp(s, TAIL_L, TAIL_C[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.6, 0), None),
			"Hips": ((0, -1.62, 5.05), (0, -0.6, 5.2), "Root"),
			"Spine": ((0, -0.6, 5.2), (0, 0.4, 5.35), "Hips"),
			"Chest": ((0, 0.4, 5.35), n(NECK_S[0]), "Spine"),
			"Neck": (n(NECK_S[0]), n(NECK_S[1]), "Chest"),
			"Neck2": (n(NECK_S[1]), n(NECK_S[2]), "Neck"),
			"Neck3": (n(NECK_S[2]), n(NECK_S[3]), "Neck2"),
			"Head": (n(NECK_S[3]), tuple(head_at(0, 1.2, 0)), "Neck3"),
			"Jaw": (tuple(head_at(0, 0.3, -0.16)), tuple(head_at(0, 1.35, -0.24)), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(head_at(*(np.array(EAR[0]) * (sx, 1, 1)))), tuple(head_at(*(np.array(EAR[1]) * (sx, 1, 1)))), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, m = sx * LEG_X, f"Leg{fb}{s}_"
				B[m + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[m + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), m + "Upper")
				B[m + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), m + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (tl(TAIL_S[i]), tl(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.045):
			out.append(Part(name, sdf, k, bones, region, tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def hell(c, r, rot=None):  # an ellipsoid on the head's own axis
			return ell(head_at(*c), r, HEAD_R if rot is None else HEAD_R @ rot)

		def hcone(a, b, r1, r2):
			return cone(head_at(*a), head_at(*b), r1, r2)

		def flat(sdf, c, f):  # squeezed sideways about x = c
			return lambda P: sdf((P - np.array([c, 0, 0])) * np.array([f, 1, 1]) + np.array([c, 0, 0])) / (0.5 + 0.5 * f)
		# A deep narrow chest, withers far above the rump, a short sloping back and a belly tucked up at the flank.
		add("barrel", flat(cone((0, -1.2, 5.2), (0, 0.7, 5.42), 0.7, 0.98), 0, 1.22), 0, torso_w, "torso", 0.07)
		add("rump", ell((0, -1.66, 5.2), (0.6, 0.74, 0.68), rot_x(16)), 0.35, torso_w, "torso", 0.07)
		add("chest", ell((0, 1.05, 5.25), (0.62, 0.82, 0.98)), 0.35, torso_w, "torso", 0.07)
		add("brisket", ell((0, 1.42, 4.98), (0.36, 0.42, 0.55), rot_x(-14)), 0.25, torso_w, "torso", 0.07)
		add("withers", ell((0, 0.72, 6.22), (0.24, 0.85, 0.5), rot_x(24)), 0.55, torso_w, "torso", 0.07)
		add("spine", cone((0, -1.7, 5.72), (0, 0.4, 6.3), 0.13, 0.16), 0.3, torso_w, "torso", 0.07)
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.1 + 0.6 * smoothstep(5.3, 4.1, P[:, 2])))(s)
			hind = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.12 + 0.6 * smoothstep(5.0, 3.8, P[:, 2])))(s)
			# The shoulder blade lies along the chest from the withers forward to the point of the shoulder.
			add("blade" + s, ell((sx * 0.4, 0.98, 5.72), (0.17, 0.36, 0.85), rot_x(-20)), 0.16, fore, "torso", 0.07)
			add("shoulder" + s, ell((sx * 0.46, 1.2, 5.12), (0.24, 0.42, 0.5), rot_x(20)), 0.16, fore, "torso", 0.07)
			add("hipbone" + s, ell((sx * 0.4, -1.02, 5.62), (0.16, 0.24, 0.16)), 0.25, torso_w, "torso", 0.07)
			add("haunch" + s, ell((sx * 0.38, -1.62, 4.85), (0.31, 0.62, 0.95), rot_x(14)), 0.25, hind, "torso", 0.07)
		add("neck", lambda P: (lambda f: sd_polyline(P * np.stack([f, f * 0 + 1, f * 0 + 1], 1), NECK_C, NECK_RAD, 0.6)[0] / (0.5 + 0.5 * f))(
			np.interp(P[:, 2], (5.6, 8.0, 9.5), (1.42, 1.25, 1.0))), 0.45, neck_w, "neck", 0.07)
		# The mane: a short upright brush of hair, thin from side to side, from the withers to the poll.
		add("mane", lambda P: sd_polyline(P * np.array([2.3, 1, 1]), MANE_C, MANE_R, 0.5)[0] / 1.6, 0.05, neck_w, "mane", 0.02)

		def head_w(P):
			q = to_head(P)
			j = smoothstep(-0.13, -0.21, q[:, 2]) * smoothstep(0.5, 0.95, q[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		# Head: a long narrow wedge, domed between the eyes, falling straight to a small muzzle with a long upper lip.
		add("skull", hell((0, 0.0, 0.06), (0.29, 0.44, 0.31)), 0.16, head_w, "head")
		add("dome", hell((0, 0.27, 0.3), (0.15, 0.27, 0.13), rot_x(-14)), 0.16, head_w, "head")
		add("face", flat(hcone((0, 0.32, 0.1), (0, 1.22, -0.03), 0.275, 0.15), 0, 1.08), 0.16, head_w, "head")
		for s, sx in SIDES.items():
			add("orbit" + s, hell((sx * 0.21, 0.37, 0.12), (0.115, 0.2, 0.12)), 0.12, head_w, "head")
			add("brow" + s, hell((sx * 0.235, 0.36, 0.232), (0.07, 0.17, 0.042), rot_x(-10)), 0.06, head_w, "head")
			add("jaw" + s, hell((sx * 0.13, 0.14, -0.17), (0.15, 0.3, 0.23), rot_x(-14)), 0.14, head_w, "head")
			add("jawbone" + s, hcone((sx * 0.1, 0.3, -0.22), (sx * 0.05, 1.05, -0.2), 0.12, 0.075), 0.12, head_w, "head")
			add("cheekbone" + s, hcone((sx * 0.2, 0.42, 0.0), (sx * 0.12, 0.85, -0.03), 0.07, 0.05), 0.12, head_w, "head")
		add("muzzle", hell((0, 1.27, -0.06), (0.195, 0.27, 0.155)), 0.12, head_w, "muzzle")
		add("lip", hell((0, 1.44, -0.09), (0.15, 0.165, 0.115), rot_x(-20)), 0.08, head_w, "muzzle")
		add("chin", hell((0, 1.25, -0.24), (0.12, 0.26, 0.09), rot_x(2)), 0.045, head_w, "muzzle")
		for s, sx in SIDES.items():
			add("nostril" + s, hell((sx * 0.1, 1.38, 0.02), (0.065, 0.13, 0.06), rot_x(-25)), 0.06, head_w, "muzzle")
			a, m, b = head_at(sx * 0.14, 0.0, 0.26), *(head_at(*(np.array(q) * (sx, 1, 1))) for q in HORN_TOP)
			add("horn" + s, cone(a, m + 0.3 * (b - m), 0.13, 0.066), 0.1, const_w(Head=1), "horn")
			add("tuft" + s, cone(m, b, 0.082, 0.096), 0.03, const_w(Head=1), "horn")
			a, b = head_at(*(np.array(EAR[0]) * (sx, 1, 1))), head_at(*(np.array(EAR[1]) * (sx, 1, 1)))
			add("ear" + s, (lambda a, b: lambda P: ear_sdf(P, a, b))(a, b), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.02, 0.35, seg_t(P, a, b))))(a, b, "Ear" + s), "ear", 0.02)
		tr = np.interp(TAIL_L, (0, 0.12, 0.3, 0.58, 0.68, 0.84, 1.0), (0.17, 0.12, 0.075, 0.06, 0.1, 0.135, 0.05))

		def tail_w(P):
			s = along(P, TAIL_C, TAIL_L)
			w = hats(s, (0.0, 0.17, 0.5, 0.83), ("Hips", "Tail1", "Tail2", "Tail3"))
			w["Hips"], w["Tail1"] = w["Hips"] * 0.7, w["Tail1"] + 0.3 * w["Hips"]
			return w
		add("tail", lambda P: sd_polyline(P, TAIL_C, tr)[0], 0.1, tail_w, "tail", 0.03)
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n, g = sx * LEG_X, f"Leg{fb}{s}_", L["ground"]
				kz, fz = L["joint"][1], L["foot"][1]

				def leg_w(P, kz=kz, fz=fz, par=par, n=n):
					z = P[:, 2]
					wp = 0.85 * np.clip((z - 3.95) / 1.1, 0, 1)
					wl = smoothstep(kz + 0.27, kz - 0.27, z)
					wh = smoothstep(fz + 0.12, fz - 0.16, z)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl - wh, n + "Hoof": wh}
				leg = lambda name, sdf, k: add(name + fb + s, sdf, k, leg_w, "leg")
				if fb == "F":
					leg("forearm", cone((x * 0.94, 0.92, 4.75), (x, 1.03, 2.8), 0.34, 0.165), 0.16)
					leg("elbow", ell((x, 0.6, 4.62), (0.15, 0.22, 0.24)), 0.16)
					leg("extensor", cone((x * 1.08, 1.12, 4.35), (x * 1.02, 1.12, 3.3), 0.17, 0.1), 0.12)
					leg("knee", lambda P, x=x: sd_roundbox(P, (x, 1.09, 2.5), (0.195, 0.185, 0.27), 0.12), 0.07)
					leg("pisiform", ell((x, 0.88, 2.58), (0.08, 0.1, 0.13)), 0.08)
					leg("cannon", cone((x, 1.06, 2.35), (x, 0.97, 0.65), 0.125, 0.11), 0.08)
					leg("tendon", cone((x, 0.91, 2.25), (x, 0.82, 0.72), 0.06, 0.065), 0.04)
				else:
					leg("thigh", cone((x * 0.85, -1.5, 5.0), (x * 1.02, -1.28, 4.2), 0.46, 0.27), 0.2)
					leg("gaskin", cone((x, -1.36, 4.15), (x, -1.98, 2.75), 0.27, 0.14), 0.12)
					leg("achilles", cone((x * 0.95, -1.78, 4.35), (x, -2.2, 2.75), 0.17, 0.065), 0.2)
					leg("hock", ell((x, -2.05, 2.53), (0.165, 0.19, 0.27), rot_x(10)), 0.08)
					leg("heel", ell((x, -2.21, 2.7), (0.085, 0.085, 0.13)), 0.07)
					leg("cannon", cone((x, -2.03, 2.4), (x, -1.79, 0.65), 0.125, 0.108), 0.08)
					leg("tendon", cone((x, -2.17, 2.35), (x, -1.94, 0.72), 0.06, 0.065), 0.04)
				fy = L["foot"][0]
				leg("fetlock", ell((x, fy - 0.01, fz), (0.168, 0.195, 0.165)), 0.06)
				leg("pastern", cone((x, fy, fz - 0.05), (x, g - 0.03, 0.34), 0.135, 0.165), 0.06)
				for i in (-1, 1):  # two toes
					add(f"hoof{fb}{s}{i}", cone((x + i * 0.1, g - 0.05, 0.27), (x + i * 0.118, g + 0.06, 0.05), 0.115, 0.15), 0.02, leg_w, "hoof")
		for p in out:
			self.fence(p)
		return out

	def sdf(self, P):
		"""The body without its ears and horn tufts (eye_mesh adds those), with a shallow socket round each eye."""
		d = None
		for p in self.PARTS:
			if p.region != "ear" and not p.name.startswith("tuft"):
				v = p.sdf(P)
				d = v if d is None else smin(d, v, p.k)
		for e in getattr(self, "eyes", {}).values():
			d = -smin(-d, _len(P - e["c"]) - 1.16 * e["r"], 0.03)
		return np.maximum(d, -P[:, 2])

	def fence(self, part):
		"""Speed only: far from a part, use the distance to a box round it instead of its own shape."""
		g = np.stack(np.meshgrid(*(np.arange(a, b, 0.1) for a, b in zip(self.LO, self.HI)), indexing="ij"), -1).reshape(-1, 3)
		near, sdf = g[part.sdf(g) < 0.12], part.sdf
		lo, hi = near.min(0) - 0.15, near.max(0) + 0.15

		def f(P):
			d = _len(np.maximum(np.maximum(lo - P, P - hi), 0))
			out, m = d + 0.05, d < 0.7
			if m.any():
				out[m] = sdf(P[m])
			return out
		part.sdf = f

	def reach(self, leg):  # the straight front legs stand nearly at full stretch
		return 0.9995 * (self.rig.length[leg["up"]] + self.rig.length[leg["lo"]])

	def stance(self, P, leg, dy=0.0, dx=0.0):
		"""A foot that is only just out of reach (a deep breath in Idle) stays flat; the shoulder gives instead."""
		off = Vector((dx, dy, 0))
		if 0 < (leg["fet"] + off - self.shoulder(P, leg)).length - self.reach(leg) < 0.08:
			return leg["fet"] + off, 0.0
		return super().stance(P, leg, dy, dx)

	def uv_scale(self, c):
		return 2.0 if c[1] > 2.75 and c[2] > 9.7 else 1.0

	# -- lashes, ears and tufts --
	def eye_mesh(self, e):
		"""The shared eye, with a fringe of fine lashes on the lip of the upper lid (part of the lid, so they close with it),
		and the ear and the horn tuft of that side."""
		V, F, K = super().eye_mesh(e)
		c, r, f, u, s = e["c"], e["r"], e["f"], e["u"], e["s"]

		def at(lat, lon, q):
			lat, lon = math.radians(lat), math.radians(lon)
			return c + r * q * (math.cos(lat) * (math.cos(lon) * f + math.sin(lon) * u) + math.sin(lat) * s)
		o, n = self.LID["open"], 11
		for i in range(n):
			a = -62 + 124 * i / (n - 1)
			tip = at(a * 1.1, o + 14, 1.46 - 0.12 * abs(a) / 62)  # curling up, clear of the strip of eye left in the squint
			tri = [at(a - 3.5, o + 2, 1.16), at(a + 3.5, o + 2, 1.16), tip]
			for turn in (1, -1):  # seen from both sides
				b = len(V)
				V += [p + (0.008 * r * u if turn < 0 else 0) for p in tri]
				F.append([b, b + 1, b + 2][::turn])
				K += [Z.LID_UP] * 3
		for mesh, pts in ((ear_mesh, EAR), (tuft_mesh, HORN_TOP)):
			mv, mf = mesh(*(head_at(*(np.array(q) * (e["sx"], 1, 1))) for q in pts))
			n = len(V)
			V, F, K = V + mv, F + [[n + i for i in q] for q in mf], K + [BODY] * len(mv)
		return V, F, K

	# -- coat --
	# line: width of the pale lines between the patches; cell: patch size; rag: how ragged their edges are; patch / heart: rim and
	# centre colours; vary: how much the patches differ; tint: warms the face, ears and horns (the patch colour if left out);
	# lid: the eyelids, plain and well apart from both the dark eye and the face, so the squint shows.
	COATS = {
		"Golden": dict(base=rgb(232, 206, 158), patch=rgb(186, 122, 62), heart=rgb(150, 88, 42), line=0.13, cell=1.0, rag=0.16, vary=0.16, belly=rgb(240, 224, 192),
			lid=rgb(188, 126, 80), muzzle=rgb(208, 172, 136), mane=rgb(134, 78, 42), dark=rgb(52, 36, 31), hoof=rgb(84, 66, 54), iris=rgb(124, 74, 36)),
		"Reticulated": dict(base=rgb(243, 233, 214), patch=rgb(136, 66, 38), heart=rgb(108, 47, 28), tint=rgb(154, 94, 56), line=0.062, cell=1.1, rag=0.035, vary=0.12, belly=rgb(245, 238, 224),
			lid=rgb(204, 146, 106), muzzle=rgb(206, 174, 146), mane=rgb(122, 60, 36), dark=rgb(46, 32, 30), hoof=rgb(66, 53, 48), iris=rgb(118, 68, 34)),
		"White": dict(base=rgb(242, 233, 215), patch=rgb(222, 199, 165), heart=rgb(212, 185, 148), line=0.12, cell=1.0, rag=0.14, vary=0.06, belly=rgb(248, 241, 228),
			lid=rgb(212, 162, 134), muzzle=rgb(226, 202, 188), mane=rgb(206, 184, 154), dark=rgb(134, 112, 94), hoof=rgb(158, 142, 128), iris=rgb(118, 84, 58)),
		"Dark": dict(base=rgb(206, 166, 108), patch=rgb(74, 45, 34), heart=rgb(46, 29, 25), tint=rgb(126, 78, 46), line=0.115, cell=0.94, rag=0.24, vary=0.14, belly=rgb(220, 188, 138),
			lid=rgb(224, 182, 128), muzzle=rgb(150, 116, 86), mane=rgb(62, 39, 31), dark=rgb(34, 25, 24), hoof=rgb(50, 41, 38), iris=rgb(128, 76, 34)),
	}

	def patches(self, P, region, C):
		"""How far inside its patch each point is (studs from the middle of the pale line), the patch size there and a random
		number of its own for each patch."""
		z = P[:, 2]
		s = along(P, NECK_C, NECK_L)
		size = np.full(len(P), 0.74)
		size = np.where(region == "neck", np.interp(s, (0.1, 0.5, 1), (0.68, 0.46, 0.3)), size)
		size = np.where(np.isin(region, ["head", "muzzle"]), 0.165, size)
		size = np.where(z < 4.6, np.interp(z, (1.4, 2.6, 3.4, 4.5), (0.2, 0.3, 0.42, 0.64)), size) * C["cell"]
		rng = random.Random(11)
		order = list(range(len(P)))
		rng.shuffle(order)
		S, G = np.empty((0, 3)), np.empty(0)
		for i in order[:22000]:  # evenly spread seeds, closer together where the patches are small
			if len(S) and (_len(S - P[i]) < (G + size[i]) / 2).any():
				continue
			S, G = np.vstack([S, P[i]]), np.append(G, size[i])
		tone = np.array([rng.random() for _ in S])
		warp = lambda f, o: np.stack([noise3(P * f + k + o) for k in (0, 17, 41)], 1) - 0.5
		scale = (size / 0.74)[:, None]
		Q = P + scale * (0.22 * warp(2.2, 0) + C["rag"] * warp(6.5, 5) + 0.5 * C["rag"] * warp(15, 9))
		out, tones = np.empty(len(P)), np.empty(len(P))
		for a in range(0, len(P), 8000):
			q = Q[a:a + 8000]
			D = ((q[:, None] - S[None]) ** 2).sum(2)
			near = np.argpartition(D, 7, 1)[:, :7]
			d = np.take_along_axis(D, near, 1)
			o = np.argsort(d, 1)
			near, d = np.take_along_axis(near, o, 1), np.take_along_axis(d, o, 1)
			gap = _len(S[near[:, 1:]] - S[near[:, :1]])
			b = (d[:, 1:] - d[:, :1]) / (2 * gap)  # distance to each edge; the soft minimum rounds the corners
			k = 0.022 * scale[a:a + 8000, 0] + 0.004
			out[a:a + 8000] = -k * np.log(np.exp(-b / k[:, None]).sum(1))
			tones[a:a + 8000] = tone[near[:, 0]]
		return out, size, tones

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.on_lid = K[K != EYE] != BODY  # paint() gives the lids a colour of their own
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

	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1) and crease shading (0..1), the same for every colour."""
		if not hasattr(self, "_detail"):
			flow = np.tile([0.0, -1.0, -0.5], (len(P), 1))
			flow[region == "neck"] = (0, -0.45, -1)
			flow[np.isin(region, ["leg", "hoof", "tail"])] = (0, -0.1, -1)
			flow[np.isin(region, ["head", "muzzle"])] = HEAD_R @ np.array([0, -1.0, 0.1])
			flow[region == "mane"] = (0, -0.92, 0.39)
			flow[region == "horn"] = HEAD_R @ np.array([0, -0.5, 0.8])
			ear = region == "ear"
			flow[ear] = np.stack([np.sign(P[ear, 0]), 0 * P[ear, 0] - 0.2, 0 * P[ear, 0] + 0.1], 1)
			self._detail = 0.55 * fur_strands(P, N, flow, 0.022, 0.16) + 0.45 * fur_strands(P, N, flow, 0.06, 0.45), self.occlusion(P, N)
		return self._detail

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		strands, crease = self.coat_detail(P, N, region)
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		h = to_head(P)
		hx = np.abs(h[:, 0])
		is_head = np.isin(region, ["head", "muzzle"])
		is_leg = np.isin(region, ["leg", "hoof"])
		tint = C.get("tint", C["patch"])  # warms the face, ears and horns
		flat = lambda c: np.tile(c, (len(P), 1))
		cloud = noise3(P * 1.7 + 30)
		col = flat(C["base"]) * (0.95 + 0.08 * cloud)[:, None]
		inner = is_leg * smoothstep(0.35, 0.85, -N[:, 0] * np.sign(x)) * smoothstep(4.8, 4.2, z)
		belly = smoothstep(4.85, 4.45, z) * smoothstep(0.1, -0.5, nz) * smoothstep(0.62, 0.42, ax) * (region == "torso")
		pale = np.maximum(belly, 0.8 * inner)
		pale = np.maximum(pale, 0.6 * is_leg * smoothstep(2.3, 1.5, z))
		col = mix(col, C["belly"], pale)
		inside, size, tone = self.patches(P, region, C)
		# The pale lines get thinner with the patches; no patches on the belly, lower legs, inner legs or muzzle.
		half = 0.5 * C["line"] * np.clip(size / 0.74, 0.45, 1)
		half = half * (0.75 + 0.5 * noise3(P * 3.1 + 8))
		keep = np.isin(region, ["torso", "neck", "leg", "head"]) * (1 - belly) * (1 - inner)
		keep = keep * smoothstep(1.2, 2.1, z)
		keep = keep * np.where(is_head, smoothstep(0.95, 0.75, h[:, 1]) * smoothstep(0.14, -0.02, h[:, 2]) * smoothstep(0.1, 0.18, hx), 1)
		# Shrinking to spots: down the shins and over the cheeks.
		shrink = 0.085 * smoothstep(2.9, 1.4, z) + is_head * (0.002 + 0.016 * smoothstep(0.1, 0.7, h[:, 1]))
		e = 0.012
		m = smoothstep(half + shrink - e, half + shrink + e, inside) * keep * np.where(is_head, 0.75, 1)
		pc = mix(flat(C["patch"]), C["heart"], 0.85 * smoothstep(0.02, 0.3, inside - half) * (0.55 + 0.6 * noise3(P * 4 + 50)))
		pc = pc * (1 + C["vary"] * (tone - 0.5) * 2 + 0.12 * (cloud - 0.5))[:, None]
		col = mix(col, pc, m)
		# Face: a warm brown dome and nose ridge, a plain greyish muzzle.
		ridge = (region == "head") * smoothstep(0.2, 0.08, hx - 0.05 * smoothstep(0.6, 0.2, h[:, 1])) * smoothstep(0.05, 0.16, h[:, 2] + 0.14 * h[:, 1]) * smoothstep(-0.02, 0.2, h[:, 1])
		col = mix(col, tint, 0.55 * ridge * (0.7 + 0.5 * noise3(P * 6)))
		col = mix(col, tint, 0.14 * is_head)
		mz = is_head * smoothstep(0.95, 1.3, h[:, 1] + 0.12 * (noise3(P * 5) - 0.5))
		col = mix(col, C["muzzle"], 0.9 * mz)
		col = mix(col, C["muzzle"] * 0.72, 0.6 * is_head * smoothstep(1.4, 1.58, h[:, 1]))
		# Slit nostrils: a slanted comma on each side, dark in a softer shadow.
		q = np.stack([h[:, 0] * 0, h[:, 1], h[:, 2]], 1)
		a, b = np.array((0, 1.5, -0.03)), np.array((0, 1.33, 0.035))
		t = seg_t(q, a, b)
		d = _len(q - (a + t[:, None] * (b - a) + np.outer(np.sin(t * math.pi) * 0.022, (0, 0, 1))))
		side = is_head * smoothstep(0.045, 0.07, hx)
		col = mix(col, col * 0.6, 0.6 * smoothstep(0.075, 0.03, d) * side)
		col = mix(col, C["dark"] * 0.75, smoothstep(0.026 - 0.01 * t, 0.015 - 0.008 * t, d) * side)
		# The mouth: a plain, nearly straight line under the overhanging lip.
		lip = -0.205 + 0.03 * smoothstep(1.2, 0.85, h[:, 1])
		line = smoothstep(0.024, 0.01, np.abs(h[:, 2] - lip)) * smoothstep(0.82, 0.92, h[:, 1])
		col = mix(col, C["dark"], 0.65 * line * is_head)
		sel = lambda r, c: np.where((region == r)[:, None], c, col)
		ms = along(P, NECK_C, NECK_L)
		back = _len(P - np.stack([np.interp(ms, NECK_L, NECK_C[:, i]) for i in range(3)], 1)) - np.interp(ms, NECK_L, NECK_RAD)
		col = sel("mane", mix(flat(C["mane"]), C["dark"], 0.55 * smoothstep(0.02, 0.17, back)))
		# Horns: coat-coloured skin and hair, black hair on top.
		up = h[:, 2] - 0.35 * h[:, 1]
		col = sel("horn", mix(mix(flat(C["base"]), tint, 0.3 + 0.25 * smoothstep(0.35, 0.55, up)), C["dark"], smoothstep(0.62, 0.66, up + 0.03 * strands)))
		# Ears: pale and hairy inside, coat-coloured behind with a dark edge at the tip.
		ein = smoothstep(0.1, 0.45, N[:, 1])
		ec = mix(mix(flat(C["base"]), tint, 0.3), C["belly"] * np.array([1.06, 0.98, 0.92]), ein)
		col = sel("ear", mix(ec, C["dark"], 0.35 * smoothstep(0.62, 0.8, hx) + 0.22 * ein * smoothstep(0.5, 0.28, hx)))
		ts = along(P, TAIL_C, TAIL_L)
		col = sel("tail", mix(mix(flat(C["base"]), tint, 0.3), C["dark"], smoothstep(0.55, 0.63, ts + 0.02 * strands)))
		# Skin round the eye: dark liner, a pale ring outside it.
		for eye in self.eyes.values():
			d = _len(P - eye["c"]) / eye["r"]
			face = is_head * ~self.on_lid
			col = mix(col, mix(C["base"], C["belly"], 0.6), 0.5 * smoothstep(2.1, 1.5, d) * face)
			col = mix(col, C["dark"], 0.92 * smoothstep(1.42, 1.16, d) * face)
		# Hooves, darker at the ground, with the pale hair ending in a soft line above them.
		hoof = is_leg * smoothstep(0.37, 0.33, z + 0.02 * strands)
		col = mix(col, C["hoof"] * (0.75 + 0.45 * smoothstep(0.0, 0.33, z) + 0.06 * np.sin(z * 90))[:, None], hoof)
		cleft = smoothstep(0.035, 0.012, np.abs(ax - LEG_X)) * smoothstep(0.42, 0.3, z)
		col = mix(col, C["hoof"] * 0.4, 0.9 * cleft * is_leg)
		# Knees and hocks: worn, slightly darker skin.
		for L in (FRONT, BACK):
			q = np.stack([(ax - LEG_X) / 0.3, (y - L["joint"][0]) / 0.35, (z - L["joint"][1]) / 0.28], 1)
			col = mix(col, mix(C["base"], tint, 0.6), 0.3 * smoothstep(1.1, 0.5, _len(q)) * is_leg)
			# The groove between the shin and the tendon behind it.
			gy = L["foot"][0] - 0.1 + (z - 0.65) * (0.055 if L is FRONT else -0.13)
			col = mix(col, col * 0.78, 0.8 * smoothstep(0.05, 0.015, np.abs(y - gy)) * smoothstep(0.75, 1.0, z) * smoothstep(2.25, 2.0, z) * is_leg)
		# Light from above, hair and creases.
		light = 0.96 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.12 * smoothstep(0.0, -0.8, nz)
		hair = np.where(np.isin(region, ["mane", "tail"]), 0.24, np.where(region == "muzzle", 0.05, 0.1)) * (1 - 0.8 * hoof)
		col = col * (light * (1 + hair * strands) * (1 - 0.5 * crease))[:, None]
		# Eyelids: one flat colour with a crisp dark lash line along the edge; the lashes are dark too.
		for eye in self.eyes.values():
			q = P - eye["c"]
			d = _len(q) / eye["r"]
			lon = np.degrees(np.arctan2(q @ eye["u"], q @ eye["f"]))
			edge = np.where(lon > 0, lon - self.LID["open"], self.LID["low"] - lon)
			lash = np.maximum(smoothstep(1.135, 1.155, d), smoothstep(10, 8, edge))
			col = np.where((self.on_lid & (d < 2))[:, None], mix(flat(C["lid"]), C["dark"] * 0.4, lash), col)
		return col

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=24, ring=self.SCLERA["ring"], lid=1.0, ball=rgb(*self.SCLERA["rgb"]))

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def neck(*rots):
			for n, R in zip(("Neck", "Neck2", "Neck3"), rots):
				b[n] = (R, None)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			# Everything starts from the standing pose, which Startle also starts from and returns to.
			o = lambda n, ph=0.0: s(n, ph) - math.sin(TAU * ph)
			b["Spine"] = (Rx(0.5 * s(2)), v(0, 0, 0.015 * s(2)))
			b["Chest"] = (Rx(0.4 * s(2)), None)
			# Only small turns: the squint plays over this clip and the eyes have to stay in view.
			neck(Rz(1.5 * s(1)) @ Rx(0.8 * s(1)), Rz(2 * o(1, -0.05)) @ Rx(0.8 * s(1)), Rz(2 * o(1, -0.1)) @ Rx(0.8 * o(1, -0.1)))
			b["Head"] = (Rz(2 * o(1, -0.14)) @ Rx(1.5 * o(2, 0.1)), None)
			b["Jaw"] = (Rz(4 * s(6)) @ Rx(-3 * o(6, -0.25)), None)  # chewing the cud, side to side
			fl, fr = pulse(t, 0.3, 0.05) + pulse(t, 0.4, 0.05), pulse(t, 0.72, 0.05)
			ears(Rz(24 * fl) @ Ry(6 * s(1)), Rz(-24 * fr) @ Ry(-6 * s(1)))
			tail(Ry(7 * s(1)), Ry(12 * o(1, -0.12)), Ry(18 * o(1, -0.24)))
		elif clip == "Walk":
			# The body rolls over the legs of one side at a time and the neck swings fore and aft twice a stride.
			b["Hips"] = (Rz(2 * s(1, 0.05)) @ Ry(2.2 * s(1, 0.08)) @ Rx(0.8 * s(2, 0.2)), v(0.04 * s(1, 0.05), 0, -0.03 + 0.025 * s(2, 0.12)))
			b["Spine"] = (Rz(-1.5 * s(1, 0.05)), None)
			b["Chest"] = (Rz(-1.5 * s(1, 0.05)) @ Ry(-1.5 * s(1, 0.1)), None)
			sw = lambda ph: s(2, ph)
			neck(Rx(-4 + 3.6 * sw(0.05)), Rz(1.2 * s(1)) @ Rx(-2 + 2.6 * sw(-0.02)), Rz(1.2 * s(1, -0.05)) @ Rx(1.5 * sw(-0.09)))
			b["Head"] = (Rx(5 - 6 * sw(-0.05)), None)
			ears(Rz(-6 * s(2, 0.1)), Rz(6 * s(2, 0.1)))
			tail(Ry(6 * s(1, 0.3)), Ry(9 * s(1, 0.18)), Ry(13 * s(1, 0.06)))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.25 if fast else 1.0
			# The body rocks from the hind legs to the front ones; the neck drives forward and hauls back against it.
			b["Hips"] = (Rx(A * 6 * c(0.36)), v(0, 0, (-0.3 if fast else -0.22) + 0.15 * A * c(0.83)))
			b["Spine"] = (Rx(A * -3 * c(0.1)), None)
			b["Chest"] = (Rx(A * -3 * c(0.1)), None)
			base = -8 if fast else -4
			neck(Rx(base + A * -9 * c(0.52)), Rx(base * 0.8 + A * -6 * c(0.58)), Rx(base * 0.4 + A * -4 * c(0.64)))
			b["Head"] = (Rx((14 if fast else 7) + A * 11 * c(0.58)), None)
			b["Jaw"] = (Rx(-9 - 3 * c(0.3) if fast else -2), None)
			sw = 42 if fast else 18  # ears folded back
			ears(Rz(sw + 5 * s(1)), Rz(-sw - 5 * s(1)))
			lift = -40 if fast else -22
			tail(Rx(lift - 9 * c(0.3)), Rx(lift * 0.5 - 10 * c(0.42)), Rx(-6 - 14 * c(0.55)))
		elif clip == "Graze":
			nib = s(8)
			sway = s(1)
			b["Hips"] = (Rx(-13), v(0, -0.05, -0.2))
			b["Spine"] = (Rx(-6 + 0.4 * s(2)), None)
			b["Chest"] = (Rx(-8 + 0.4 * s(2)), None)
			neck(Rz(2 * sway) @ Rx(-61 + 0.5 * s(2)), Rz(3 * s(1, -0.05)) @ Rx(-33 + 0.7 * s(2)), Rz(3 * s(1, -0.1)) @ Rx(-2))
			b["Head"] = (Rz(3 * s(1, -0.15)) @ Rx(60 + 1.6 * nib), None)
			b["Jaw"] = (Rz(4 * s(8, 0.25)) @ Rx(-4 - 4 * s(8, 0.2)), None)
			fl, fr = pulse(t, 0.36, 0.04) + pulse(t, 0.44, 0.04), pulse(t, 0.8, 0.04)
			ears(Rz(22 * fl), Rz(-22 * fr))
			tail(Ry(9 * s(2)) @ Rx(10), Ry(14 * s(2, -0.12)) @ Rx(3), Ry(20 * s(2, -0.24)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (4, -2), (8, 4), (13, 22), (16, 24), (19, 18), (23, 0), (25, -3), (29, 0.5), (36, 0))
			b["Hips"] = (Rx(up * 0.82), v(0, q((0, 0), (5, 0.05), (14, -0.22), (19, -0.15), (25, 0.02), (36, 0)), q((0, 0), (5, -0.24), (13, -0.1), (17, -0.12), (24, -0.32), (29, -0.1), (36, 0))))
			b["Spine"] = (Rx(up * 0.1), None)
			b["Chest"] = (Rx(up * 0.08), None)
			whip = lambda d, a: q((0, 0), (3 + d, -0.35 * a), (7 + d, a), (12 + d, 0.3 * a), (18 + d, 0.2 * a), (23 + d, -0.8 * a), (27 + d, 0.2 * a), (36, 0))
			neck(Rx(whip(0, 10)), Rx(whip(1, 9)), Rx(whip(2, 8)))
			b["Head"] = (Rz(q((0, 0), (20, 0), (26, 8), (30, -4), (36, 0))) @ Rx(q((0, 0), (4, -8), (9, 14), (15, -14), (22, 4), (26, 12), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (6, -4), (10, -20), (18, -16), (26, -4), (36, 0))), None)
			e = q((0, 0), (4, -20), (9, 34), (24, 38), (36, 0))
			ears(Rz(e), Rz(-e))
			tl = q((0, 0), (6, 8), (12, -34), (19, -26), (25, -44), (36, 0))
			tail(Rx(tl), Rx(tl * 0.6) @ Ry(q((0, 0), (12, 14), (18, -16), (24, 14), (36, 0))), Rx(tl * 0.3))
		elif clip == "Struggle":
			# First half: up in front, striking. Second half: down in front, the rump thrown up.
			p = c(0.25)
			hop = pulse(t, 0.75, 0.24)
			tw = s(1, 0.1)
			b["Hips"] = (Rz(5 * tw) @ Ry(3 * s(1)) @ Rx(3.5 + 13.5 * p), v(0, -0.12 * p, -0.3 + 0.85 * hop))
			b["Spine"] = (Rz(-4 * tw) @ Rx(3 * p), None)
			b["Chest"] = (Rz(-4 * tw) @ Rx(2 * p), None)
			side = lambda ph: s(1, ph)
			neck(Rz(12 * side(0.3)) @ Ry(16 * side(0.3)) @ Rx(-5 - 7 * p), Ry(16 * side(0.2)) @ Rx(-5 - 6 * p), Ry(12 * side(0.1)) @ Rx(-2 - 4 * p))
			b["Head"] = (Rz(20 * side(0.02)) @ Ry(-14 * side(0.1)) @ Rx(6 + 12 * s(2, 0.3)), None)
			b["Jaw"] = (Rx(-14 - 6 * s(2)), None)
			ears(Rz(38 + 8 * s(2)), Rz(-38 + 8 * s(2)))
			tail(Rx(-28 - 18 * c(0.8)) @ Ry(16 * s(2)), Rx(-16) @ Ry(20 * s(2, -0.12)), Ry(24 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(4) + 0.18 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(1.6 * sway) @ Rx(-1), v(0.06 * sway, 0, -0.24 + 0.03 * br))
			b["Spine"] = (Rx(-1.5 + 0.8 * br), v(0, 0, 0.06 * br))
			b["Chest"] = (Rx(-2 + 0.8 * br), v(0, 0, 0.035 * br))
			neck(Rz(2 * sway) @ Rx(-49 + 1.2 * s(4, -0.1)), Rz(3 * s(1, -0.06)) @ Rx(-14 + 1.1 * s(4, -0.16)), Rz(3 * s(1, -0.12)) @ Rx(-9 + 1.0 * s(4, -0.22)))
			b["Head"] = (Rz(3 * s(1, -0.18)) @ Rx(36 + 2 * s(4, -0.28)), None)
			b["Jaw"] = (Rx(-13 - 5 * s(4, -0.1)), None)
			ears(Ry(-26 - 3 * br), Ry(26 + 3 * br))
			tail(Rx(4) @ Ry(2 * sway), Ry(3 * s(1, -0.1)), Ry(4 * s(1, -0.2)))
		return b

	def gait_target(self, clip, g, leg, t, P):
		if clip == "Walk":
			return super().gait_target(clip, g, leg, t, P)
		F, th = Zone9Animal.gait_target(self, clip, g, leg, t, P)  # the gallop folds its legs as it always did
		if clip in ("Run", "Flee"):  # the hind feet pass outside the front ones
			F.x += math.copysign(0.36 if not leg["front"] else -0.12, leg["ground"].x)
		return F, th

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		side = math.copysign(1.0, leg["ground"].x)
		if clip == "Graze":
			return self.stance(P, leg, dy=0.1, dx=side * 2.0) if front else self.stance(P, leg, dy=-0.1, dx=side * 0.1)
		if clip == "Exhausted":
			return self.stance(P, leg, dy=0.12 if front else -0.05, dx=side * (0.3 if front else 0.12))
		if clip == "Startle" and front:
			q = lambda *p: spline(f, p)
			a = q((0, 0), (8, 0), (14, 1), (18, 1), (22, 0), (36, 0))
			lead = 1.0 if key == "FL" else 0.6  # one foot tucked higher than the other
			return self.air_follow(P, leg, dy=(0.15 + 0.35 * lead) * a, dz=0.75 * lead * a, pitch=-45, blend=0.4)
		if clip == "Struggle":
			if front:
				w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))
				a = pulse(t, 0.25, 0.27)
				return self.air_follow(P, leg, dy=(0.1 + 1.25 * w) * a, dz=(0.45 + 0.75 * w) * a, pitch=-45 + 65 * w, blend=0.4)
			a = pulse(t, 0.76, 0.2)
			return self.air_follow(P, leg, dy=-1.25 * a, dz=0.55 * a, dx=side * 0.15 * a, pitch=-55, blend=0.4)
		return None

	# -- pictures --
	def view(self, name):
		d = dict(side=(1, 0.02, 0.08), q=(0.72, 0.75, 0.22), front=(0.02, 1, 0.08), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.3))[name]
		c = np.array([0, 0.6, 5.9])
		return camera(tuple(c + np.array(d) / np.linalg.norm(d) * 23), tuple(c), lens=42)

	def previews(self):
		"""The shared sheets, with the lineup and scale cameras pulled back to fit the neck."""
		super().previews()
		files = [os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb") for v in self.VARIANTS]
		Z.render_setup((1600, 640), 16)
		for i, p in enumerate(files):
			self.load(p, ((i - 1.5) * 8, 0, 0), -122)
		camera((0, -45, 11), (0, 0, 5.6), lens=43)
		Z.render(os.path.join(Z.OUT_PREV, "giraffe_lineup.png"))
		Z.render_setup((900, 500), 12)
		self.load(files[0], (0, 0, 0), 0)
		Z.capsule_player(0.0, 6.2)
		camera((29, 1.8, 5.2), (0, 1.8, 5.6), lens=40)
		Z.render(os.path.join(Z.OUT_PREV, "giraffe_scale.png"))


if __name__ == "__main__":
	main(Giraffe)
