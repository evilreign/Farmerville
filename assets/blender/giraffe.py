"""Farmerville giraffe generator (Blender 5.x, run as a Python module; pipeline in zone6_common.py, zone9_common.py).

    /tmp/bvenv/bin/python assets/blender/giraffe.py --preview     # options in zone6_common.py

About 11.6 studs to the tips of the ossicones, 6.6 at the withers, 7.8 from tail to muzzle, 2 wide.
Bones: the shared four-legged set, plus Jaw and two extra neck bones (Chest > Neck > Neck2 > Neck3 > Head).

Clips (24 fps): Idle 72 (chewing the cud), Walk 32 (the legs of one side swing almost together, the neck swings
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
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from zone6_common import (BODY, EYE, SIDES, TAU, Part, Rx, Ry, Rz, _len, camera, chain_w, const_w, main, mix, pulse, rgb, rot_x,  # noqa: E402
	rot_y, sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 0.5
FRONT = dict(top=(0.95, 5.05), joint=(1.1, 2.5), foot=(0.95, 0.5), ground=1.06)
BACK = dict(top=(-1.62, 4.95), joint=(-2.04, 2.55), foot=(-1.78, 0.5), ground=-1.67)
NECK_PTS = ((1.05, 5.65), (1.7, 6.95), (2.22, 8.2), (2.66, 9.35), (3.02, 10.2))  # (y, z) from the chest to the poll
NECK_S = (0.08, 0.38, 0.68, 1.0)  # where Neck, Neck2, Neck3 and Head start along that curve
HEAD_O, HEAD_TILT = np.array([0, 3.05, 10.35]), -24  # the head is modelled along its own axis, nose down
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
NECK_RAD = 0.44 + 0.36 * (1 - NECK_L) ** 1.5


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


class Giraffe(Zone9Animal):
	SPECIES = "Giraffe"
	VARIANTS = ["Golden", "Reticulated", "White", "Dark"]
	CLIPS = {"Idle": 72, "Walk": 32, "Run": 18, "Graze": 96, "Startle": 36, "Flee": 14, "Struggle": 32, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.64, exc=2.5, lift=0.42, flex=42, phase={"BL": 0.0, "FL": 0.14, "BR": 0.5, "FR": 0.64}),
		"Run": dict(duty=0.38, exc=2.9, lift=0.85, flex=70, phase={"BL": 0.0, "BR": 0.1, "FL": 0.44, "FR": 0.56}),
		"Flee": dict(duty=0.33, exc=3.4, lift=1.05, flex=82, phase={"BL": 0.0, "BR": 0.08, "FL": 0.44, "FR": 0.54}),
	}
	VOXEL = 0.036
	TRIS = 3600
	LO, HI = (-1.4, -3.75, -0.08), (1.4, 5.1, 12.0)
	SIZE = ((1.8, 2.3), (7.0, 8.4), (11.4, 11.8))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.26, -0.24, 0.3, 0.42
	EYE = dict(r=0.165, sink=0.42, origin=tuple(head_at(0.05, 0.36, 0.13)), aim=(0.88, 0.42, 0.2), gaze=(0.78, 0.62, 0.06))
	NECK = dict(at=(0, 2.68, 9.4), axis=(0, 0.39, 0.92), reach=1.2)
	LID = dict(Zone9Animal.LID, open=42, low_close=15)
	SNOUT_Y, SNOUT_MAX = 4.3, 0.25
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
			"Jaw": (tuple(head_at(0, 0.4, -0.2)), tuple(head_at(0, 1.35, -0.3)), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(head_at(sx * 0.4, -0.12, 0.2)), tuple(head_at(sx * 0.95, -0.3, 0.3)), "Head")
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

		def leaf(P, a, u):  # a flat leaf-shaped ear from a along u
			w = np.cross(u, (0, 1.0, 0))
			w /= _len(w)
			q = (P - a) @ np.stack([u, np.cross(w, u) * 2.0, w], 1)
			d = np.minimum(sd_roundcone(q, (0, 0, 0), (0.36, 0, 0), 0.12, 0.185), sd_roundcone(q, (0.36, 0, 0), (0.68, 0, 0), 0.185, 0.05))
			return d / 1.6

		def hell(c, r, rot=None):  # an ellipsoid on the head's own axis
			return ell(head_at(*c), r, HEAD_R if rot is None else HEAD_R @ rot)
		# A deep chest, high withers and a back that slopes down to the rump.
		add("barrel", cone((0, -1.32, 5.06), (0, 0.75, 5.4), 0.8, 0.95), 0, torso_w, "torso", 0.07)
		add("rump", ell((0, -1.72, 5.02), (0.78, 0.78, 0.88)), 0.4, torso_w, "torso", 0.07)
		add("chest", ell((0, 1.05, 5.3), (0.82, 0.85, 1.0)), 0.4, torso_w, "torso", 0.07)
		add("withers", ell((0, 0.75, 6.05), (0.34, 0.85, 0.55), rot_x(18)), 0.5, torso_w, "torso", 0.07)
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.55, 0.98, 4.95), (0.38, 0.6, 0.95), rot_x(-6)), 0.35,
				(lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.1 + 0.6 * smoothstep(5.3, 4.1, P[:, 2])))(s), "torso", 0.07)
			add("haunch" + s, ell((sx * 0.5, -1.62, 4.65), (0.41, 0.7, 1.0), rot_x(8)), 0.35,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.12 + 0.6 * smoothstep(5.0, 3.8, P[:, 2])))(s), "torso", 0.07)
		add("neck", lambda P: sd_polyline(P, NECK_C, NECK_RAD, 0.6)[0], 0.5, neck_w, "neck", 0.07)
		# The mane: a soft ridge of short tufts down the back of the neck.
		d = np.gradient(NECK_C, axis=0)
		d /= _len(d)[:, None]
		back = np.stack([d[:, 0], -d[:, 2], d[:, 1]], 1)
		MS = np.linspace(0.14, 0.99, 34)
		MC = np.stack([np.interp(MS, NECK_L, (NECK_C + back * (NECK_RAD - 0.05)[:, None])[:, i]) for i in range(3)], 1)
		MR = (0.155 + 0.025 * np.sin(np.arange(34) * TAU / 5.5)) * np.interp(MS, (0.14, 0.3, 1), (0.6, 1, 1))
		add("mane", lambda P: sd_polyline(P * np.array([1.7, 1, 1]), MC, MR, 0.5)[0] / 1.35, 0.05, neck_w, "mane", 0.02)

		def head_w(P):
			q = to_head(P)
			j = smoothstep(-0.13, -0.24, q[:, 2]) * smoothstep(0.55, 0.85, q[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		add("skull", hell((0, 0.1, 0.03), (0.5, 0.6, 0.47)), 0.2, head_w, "head")
		add("face", cone(head_at(0, 0.35, 0.0), head_at(0, 1.1, -0.06), 0.4, 0.29), 0.2, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, hell((sx * 0.22, 0.28, -0.12), (0.27, 0.42, 0.3)), 0.15, head_w, "head")
		add("muzzle", hell((0, 1.28, -0.05), (0.37, 0.37, 0.27)), 0.15, head_w, "muzzle")
		add("chin", hell((0, 1.16, -0.29), (0.25, 0.32, 0.14)), 0.07, head_w, "muzzle")
		for s, sx in SIDES.items():
			a, b = head_at(sx * 0.2, -0.02, 0.35), head_at(sx * 0.26, -0.36, 0.86)
			add("horn" + s, cone(a, b, 0.13, 0.11), 0.08, const_w(Head=1), "horn")
			add("tuft" + s, ell(b + np.array([0, -0.0, 0.05]), (0.17, 0.17, 0.18)), 0.04, const_w(Head=1), "tuft")
			a, b = head_at(sx * 0.4, -0.12, 0.2), head_at(sx * 0.95, -0.3, 0.3)
			add("ear" + s, (lambda a, u: lambda P: leaf(P, a, u))(a, (b - a) / _len(b - a)), 0.06,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.02, 0.35, seg_t(P, a, b))))(a, b, "Ear" + s), "ear", 0.02)
		tr = np.interp(TAIL_L, (0, 0.25, 0.62, 0.72, 0.86, 1.0), (0.17, 0.11, 0.085, 0.17, 0.2, 0.09))

		def tail_w(P):
			s = along(P, TAIL_C, TAIL_L)
			w = hats(s, (0.0, 0.17, 0.5, 0.83), ("Hips", "Tail1", "Tail2", "Tail3"))
			w["Hips"], w["Tail1"] = w["Hips"] * 0.7, w["Tail1"] + 0.3 * w["Hips"]
			return w
		add("tail", lambda P: sd_polyline(P, TAIL_C, tr)[0], 0.1, tail_w, "tail", 0.03)
		for fb, L, par, r in (("F", FRONT, "Chest", (0.42, 0.25, 0.2)), ("B", BACK, "Hips", (0.46, 0.235, 0.195))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.85 * np.clip(1 - t / 0.42, 0, 1)
					wl = 0.5 * np.clip((t - 0.86) / 0.14, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.2, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1] - 0.02, r[2]), 0.06, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.15, bottom=0.15), "leg")

				def knee_w(P, b=b, n=n):
					w = smoothstep(b[2] + 0.28, b[2] - 0.28, P[:, 2])
					return {n + "Upper": 1 - w, n + "Lower": w}
				add("knee" + fb + s, ell((x, b[1] + (0.05 if fb == "F" else -0.04), b[2]), (0.285, 0.29, 0.34)), 0.12, knee_w, "leg")
				g = L["ground"]
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.62, 0.42, P[:, 2])))(n)
				add("hoof" + fb + s, cone((x, g - 0.08, 0.42), (x, g + 0.01, 0.12), 0.23, 0.31), 0.05, w, "hoof")
		return out

	def uv_scale(self, c):
		return 1.55 if c[1] > 2.3 and c[2] > 9.7 else 1.0

	# -- coat --
	# line: width of the pale lines between the patches; cell: patch size; wob: how ragged; patch / edge: middle and rim colours;
	# tint: warms the face, ears and horns (the patch colour if left out).
	COATS = {
		"Golden": dict(base=rgb(254, 224, 172), patch=rgb(214, 136, 62), edge=rgb(232, 164, 84), line=0.16, cell=1.0, wob=0.05, belly=rgb(255, 238, 204),
			muzzle=rgb(246, 214, 170), mane=rgb(176, 98, 48), dark=rgb(84, 54, 44), hoof=rgb(112, 80, 62), iris=rgb(120, 74, 38)),
		"Reticulated": dict(base=rgb(255, 248, 234), patch=rgb(148, 62, 34), edge=rgb(166, 76, 42), line=0.08, cell=1.12, wob=0.0, belly=rgb(255, 251, 242),
			muzzle=rgb(236, 206, 178), mane=rgb(150, 66, 38), dark=rgb(62, 40, 38), hoof=rgb(78, 58, 54), iris=rgb(98, 56, 34)),
		"White": dict(base=rgb(250, 247, 240), patch=rgb(226, 198, 160), edge=rgb(233, 210, 178), line=0.15, cell=1.0, wob=0.04, belly=rgb(255, 254, 251),
			muzzle=rgb(250, 224, 212), mane=rgb(212, 184, 148), dark=rgb(196, 168, 138), hoof=rgb(178, 156, 142), iris=rgb(84, 142, 190)),
		"Dark": dict(base=rgb(240, 192, 112), patch=rgb(82, 47, 38), edge=rgb(100, 60, 45), tint=rgb(196, 112, 54), line=0.14, cell=0.94, wob=0.09, belly=rgb(248, 212, 144),
			muzzle=rgb(196, 146, 96), mane=rgb(70, 42, 36), dark=rgb(40, 28, 30), hoof=rgb(56, 42, 42), iris=rgb(140, 82, 34)),
	}

	def patches(self, P, region, C):
		"""How far inside its polygon each point is (studs from the middle of the pale line)."""
		z = P[:, 2]
		s = along(P, NECK_C, NECK_L)
		size = np.full(len(P), 0.8)
		size = np.where(region == "neck", np.interp(s, (0.1, 0.5, 1), (0.74, 0.52, 0.36)), size)
		size = np.where(np.isin(region, ["head", "muzzle"]), 0.27, size)
		size = np.where(z < 4.5, np.interp(z, (1.6, 3.2, 4.4), (0.3, 0.42, 0.7)), size) * C["cell"]
		rng = random.Random(11)
		order = list(range(len(P)))
		rng.shuffle(order)
		S, G = np.empty((0, 3)), np.empty(0)
		for i in order[:16000]:  # evenly spread seeds, closer together where the patches are small
			if len(S) and (_len(S - P[i]) < (G + size[i]) / 2).any():
				continue
			S, G = np.vstack([S, P[i]]), np.append(G, size[i])
		w = C["wob"]
		Q = P + w * np.stack([np.sin(7 * P[:, 2] + 3 * P[:, 1]), np.sin(8 * P[:, 2] + 2 * P[:, 0]), np.sin(8 * P[:, 1] + 5 * P[:, 0])], 1)
		out = np.empty(len(P))
		for a in range(0, len(P), 8000):
			q = Q[a:a + 8000]
			D = ((q[:, None] - S[None]) ** 2).sum(2)
			near = np.argpartition(D, 7, 1)[:, :7]
			d = np.take_along_axis(D, near, 1)
			o = np.argsort(d, 1)
			near, d = np.take_along_axis(near, o, 1), np.take_along_axis(d, o, 1)
			gap = _len(S[near[:, 1:]] - S[near[:, :1]])
			b = (d[:, 1:] - d[:, :1]) / (2 * gap)  # distance to each edge; the soft minimum rounds the corners
			out[a:a + 8000] = -0.03 * np.log(np.exp(-b / 0.03).sum(1))
		return out, size

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.on_lid = K[K != EYE] != BODY  # paint() gives the lids a colour of their own
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		h = to_head(P)
		is_head = np.isin(region, ["head", "muzzle"])
		is_leg = np.isin(region, ["leg", "hoof"])
		tint = C.get("tint", C["patch"])  # warms the face, ears and horns
		col = np.tile(C["base"], (len(P), 1))
		belly = smoothstep(4.75, 4.35, z) * smoothstep(0.1, -0.5, nz) * smoothstep(0.72, 0.5, ax) * (region == "torso")
		col = mix(col, C["belly"], belly)
		inside, size = self.patches(P, region, C)
		# The pale lines get thinner with the patches; no patches on the belly, lower legs, inner legs or muzzle.
		half = 0.5 * C["line"] * np.clip(size / 0.8, 0.62, 1)
		keep = np.isin(region, ["torso", "neck", "leg", "head"]) * (1 - belly)
		keep = keep * smoothstep(1.55, 2.75, z)
		keep = keep * np.where(is_leg, 1 - smoothstep(0.3, 0.8, -N[:, 0] * np.sign(x)) * smoothstep(4.6, 4.0, z), 1)
		keep = keep * np.where(is_head, smoothstep(0.72, 0.42, h[:, 1]) * smoothstep(-0.36, -0.2, h[:, 2]), 1)
		shrink = 0.1 * (1 - smoothstep(1.7, 3.0, z)) + 0.05 * is_head
		e = 0.014
		m = smoothstep(half + shrink - e, half + shrink + e, inside) * keep
		pc = mix(np.tile(C["edge"], (len(P), 1)), C["patch"], smoothstep(half, half + 0.16, inside))
		col = mix(col, pc, m)
		# Face: a warm forehead and a soft plain muzzle with nostrils and a small smile.
		col = mix(col, tint, 0.4 * (region == "head") * smoothstep(0.3, 0.42, h[:, 2]) * smoothstep(0.5, 0.2, h[:, 1]))
		col = mix(col, tint, 0.13 * is_head)
		mz = is_head * smoothstep(0.85, 1.15, h[:, 1])
		col = mix(col, C["muzzle"], mz)
		col = mix(col, C["muzzle"] * 0.8, 0.5 * is_head * smoothstep(1.35, 1.6, h[:, 1]))
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((h - np.array(c)) / np.array(r)))
		for sx in (-1, 1):
			col = mix(col, C["dark"], 0.9 * soft((sx * 0.17, 1.54, 0.07), (0.05, 0.1, 0.055)) * is_head)
		lip = -0.2 + 0.22 * smoothstep(1.1, 0.75, h[:, 1]) * 0.35
		line = smoothstep(0.032, 0.014, np.abs(h[:, 2] - lip)) * smoothstep(0.78, 0.88, h[:, 1])
		col = mix(col, C["dark"], 0.8 * line * is_head)
		col = np.where(self.on_lid[:, None], mix(C["base"], tint, 0.6), col)
		# Soft shading from above.
		shade = 0.94 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Dark lids' surround, so the eyes read from afar.
		for eye in self.eyes.values():
			col = mix(col, C["dark"], 0.8 * smoothstep(1.32, 1.12, _len(P - eye["c"]) / eye["r"]) * is_head * ~self.on_lid)
		flat = lambda c: np.tile(c, (len(P), 1))
		sel = lambda r, c: np.where((region == r)[:, None], c, col)
		col = sel("mane", flat(C["mane"]) * (0.9 + 0.14 * np.sin(along(P, NECK_C, NECK_L) * 26))[:, None])
		col = sel("horn", mix(flat(C["base"]), tint, 0.35))
		col = sel("tuft", flat(C["dark"]) * (0.95 + 0.25 * smoothstep(0.2, 0.9, nz))[:, None])
		ear_in = smoothstep(0.2, 0.6, N[:, 1]) * smoothstep(1.0, 0.85, _len((h - np.array([0, 0, 0.25]))[:, [0, 2]] / np.array([0.95, 0.3])))
		col = sel("ear", mix(mix(flat(C["base"]), tint, 0.45), mix(C["belly"], C["muzzle"], 0.5), ear_in))
		ts = along(P, TAIL_C, TAIL_L)
		col = sel("tail", mix(mix(flat(C["base"]), tint, 0.35), C["dark"], smoothstep(0.6, 0.68, ts)))
		hoof = is_leg * smoothstep(0.4, 0.36, z)
		col = mix(col, C["hoof"] * (0.9 + 0.2 * smoothstep(0.0, 0.36, z))[:, None], hoof)
		for L in (FRONT, BACK):  # cloven
			cleft = smoothstep(0.03, 0.012, np.abs(ax - LEG_X)) * smoothstep(L["ground"] + 0.1, L["ground"] + 0.18, y) * (y < L["ground"] + 0.5)
			col = mix(col, C["hoof"] * 0.5, cleft * hoof)
		return col

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=34, ring=60, lid=0.82, ball=C["dark"] * 0.6)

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
			neck(Rz(2 * s(1)) @ Rx(0.8 * s(1)), Rz(4 * o(1, -0.05)) @ Rx(0.8 * s(1)), Rz(5 * o(1, -0.1)) @ Rx(0.8 * o(1, -0.1)))
			b["Head"] = (Rz(7 * o(1, -0.14)) @ Rx(1.5 * o(2, 0.1)), None)
			b["Jaw"] = (Rz(4 * s(6)) @ Rx(-3 * o(6, -0.25)), None)  # chewing the cud, side to side
			fl, fr = pulse(t, 0.3, 0.05) + pulse(t, 0.4, 0.05), pulse(t, 0.72, 0.05)
			ears(Rz(24 * fl) @ Ry(6 * s(1)), Rz(-24 * fr) @ Ry(-6 * s(1)))
			tail(Ry(7 * s(1)), Ry(12 * o(1, -0.12)), Ry(18 * o(1, -0.24)))
		elif clip == "Walk":
			# The body rolls over the legs of one side at a time and the neck swings fore and aft twice a stride.
			b["Hips"] = (Rz(2 * s(1, 0.05)) @ Ry(2.2 * s(1, 0.08)) @ Rx(0.8 * s(2, 0.2)), v(0.04 * s(1, 0.05), 0, -0.13 + 0.035 * s(2, 0.12)))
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
			b["Spine"] = (Rx(-1.5 + 1.5 * br), v(0, 0, 0.06 * br))
			b["Chest"] = (Rx(-2 + 1.6 * br), v(0, 0, 0.035 * br))
			neck(Rz(2 * sway) @ Rx(-28 + 1.8 * s(4, -0.1)), Rz(3 * s(1, -0.06)) @ Rx(-27 + 1.6 * s(4, -0.16)), Rz(3 * s(1, -0.12)) @ Rx(-21 + 1.4 * s(4, -0.22)))
			b["Head"] = (Rz(3 * s(1, -0.18)) @ Rx(27 + 3 * s(4, -0.28)), None)
			b["Jaw"] = (Rx(-13 - 5 * s(4, -0.1)), None)
			ears(Ry(-26 - 3 * br), Ry(26 + 3 * br))
			tail(Rx(4) @ Ry(2 * sway), Ry(3 * s(1, -0.1)), Ry(4 * s(1, -0.2)))
		return b

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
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

	def sheet(self, shots, w, h, cols, out, poser):
		def clean(clip, f):  # Squint keys only the lids, so drop the pose of the shot before it
			for ob in bpy.data.objects:
				for pb in ob.pose.bones if ob.type == "ARMATURE" else ():
					pb.matrix_basis = Matrix.Identity(4)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, clean)

	def previews(self):
		"""The shared sheets, with the lineup and scale cameras pulled back to fit the neck."""
		super().previews()
		files = [os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb") for v in self.VARIANTS]
		Z.render_setup((1600, 640), 16)
		for i, p in enumerate(files):
			self.load(p, ((i - 1.5) * 8, 0, 0), -52)
		camera((0, -45, 11), (0, 0, 5.6), lens=43)
		Z.render(os.path.join(Z.OUT_PREV, "giraffe_lineup.png"))
		Z.render_setup((900, 500), 12)
		self.load(files[0], (0, 0, 0), 0)
		Z.capsule_player(0.0, 6.2)
		camera((29, 1.8, 5.2), (0, 1.8, 5.6), lens=40)
		Z.render(os.path.join(Z.OUT_PREV, "giraffe_scale.png"))


if __name__ == "__main__":
	main(Giraffe)
