"""Farmerville komodo dragon generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/komodo_dragon.py --preview     # options in zone6_common.py

A low, heavy lizard: about 1.9 studs at the back and 9 long with the tail. The legs sprawl, with elbows and
knees out to the sides. Extra bones: Neck2, Jaw, Tongue (tucked inside the mouth, flicked out), Throat (puffs)
and six tail bones. The skin is painted with small beads in rings round the body, like a real monitor lizard's, over soft
mottling, wrinkles and creases.

Clips (24 fps): Idle 72 (tongue flicks), Walk 28 and Run 14 (diagonal pairs, the body bending in an S), Graze 96,
Startle 33 (rears up and hisses, throat puffed, tail whipping, a small hop), Flee 11, Struggle 24 (twisting,
clawing, tail lashing), Exhausted 72 (flat on its belly, panting), Squint 48.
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
from zone6_common import (BODY, SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, main, mix, pulse, rgb, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline)

FRONT = dict(top=(0.46, 0.98, 1.2), joint=(1.1, 0.68, 1.02), foot=(1.12, 1.02, 0.21), ground=(1.17, 1.2))
BACK = dict(top=(0.44, -1.08, 1.2), joint=(1.17, -0.74, 1.05), foot=(1.12, -1.2, 0.21), ground=(1.17, -1.02))
TAIL = [(-1.3, 1.12, 0.5), (-1.97, 1.0, 0.42), (-2.64, 0.86, 0.35), (-3.31, 0.64, 0.275), (-3.98, 0.44, 0.205), (-4.65, 0.28, 0.14), (-5.27, 0.17, 0.07)]
MOUTH = [(2.38, 1.585), (2.52, 1.55), (2.72, 1.555), (3.0, 1.585), (3.3, 1.6), (3.62, 1.61)]  # the lip line: y, z
EAR = (0.35, 2.27, 1.72)
FOLDS = ((1.36, 1.36, 0.535), (1.66, 1.45, 0.495), (1.87, 1.51, 0.468), (2.05, 1.555, 0.44))  # skin folds round the neck: y, z, radius
TONGUE_OUT = 0.6


def lip(y):
	return np.interp(y, [p[0] for p in MOUTH], [p[1] for p in MOUTH])


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.25 - y) / 0.7, 0, 1)
	wc = np.clip((y - 0.2) / 0.7, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(0.02, -0.02, P[:, 2] - lip(P[:, 1])) * smoothstep(2.4, 2.7, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


def neck_w(P):
	y = P[:, 1]
	a, b, c = smoothstep(0.95, 1.4, y), smoothstep(1.55, 1.95, y), smoothstep(2.1, 2.45, y)
	return {"Chest": 1 - a, "Neck": a - b, "Neck2": b - c, "Head": c}


def throat_w(P):
	w = neck_w(P)
	k = 0.75 * smoothstep(1.55, 1.2, P[:, 2]) * smoothstep(1.35, 1.7, P[:, 1]) * smoothstep(2.6, 2.3, P[:, 1])
	out = {b: v * (1 - k) for b, v in w.items()}
	out["Throat"] = k
	return out


class KomodoDragon(Z.Animal):
	SPECIES = "KomodoDragon"
	VARIANTS = ["Grey", "Olive", "Sand", "Black"]
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 14, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.62, exc=1.25, lift=0.24, flex=35, wide=0.12, phase={"FL": 0.0, "BR": 0.06, "FR": 0.5, "BL": 0.56}),
		"Run": dict(duty=0.44, exc=1.75, lift=0.34, flex=50, wide=0.2, phase={"FL": 0.0, "BR": 0.04, "FR": 0.5, "BL": 0.54}),
		"Flee": dict(duty=0.36, exc=1.95, lift=0.42, flex=60, wide=0.25, phase={"FL": 0.0, "BR": 0.03, "FR": 0.5, "BL": 0.53}),
	}
	VOXEL = 0.028
	TRIS = 5300
	TEX_RES = 800
	MAX_TRIS = 6500
	LO, HI = (-1.75, -5.6, -0.06), (1.75, 3.95, 2.45)
	SIZE = ((2.2, 3.3), (8.6, 9.4), (1.8, 2.3))
	TOE, HEEL, SOLE, SHIFT_MAX = 0.44, -0.27, 0.42, 0.12
	EYE = dict(r=0.07, sink=0.6, origin=(0.05, 2.76, 1.835), aim=(0.95, 0.16, 0.12), gaze=(0.9, 0.42, 0.06))
	LID = dict(open=32, low=-42, close=26, low_close=16, angry=14)
	LID_KIT = dict()  # the real lids rest in the head; LID open/low is the outline of the eye
	HEAD_LOOK = (0, 0.05, -0.12, 1.75)
	NECK = dict(at=(0, 1.8, 1.5), axis=(0, 0.95, 0.3), reach=1.2)
	SNOUT_Y, SNOUT_MAX, START_AIR = 3.4, 0.2, 0.12

	# -- anatomy --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.05, 1.25), (0, -0.35, 1.3), "Root"),
			"Spine": ((0, -0.35, 1.3), (0, 0.4, 1.32), "Hips"),
			"Chest": ((0, 0.4, 1.32), (0, 1.15, 1.35), "Spine"),
			"Neck": ((0, 1.15, 1.35), (0, 1.75, 1.52), "Chest"),
			"Neck2": ((0, 1.75, 1.52), (0, 2.3, 1.74), "Neck"),
			"Head": ((0, 2.3, 1.74), (0, 3.4, 1.72), "Neck2"),
			"Jaw": ((0, 2.45, 1.62), (0, 3.4, 1.5), "Head"),
			"Tongue": ((0, 2.75, 1.6), (0, 3.4, 1.6), "Head"),
			"Throat": ((0, 1.95, 1.4), (0, 1.95, 1.05), "Neck2"),
		}
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				top, joint, foot = ((sx * q[0], q[1], q[2]) for q in (L["top"], L["joint"], L["foot"]))
				B[n + "Upper"] = (top, joint, par)
				B[n + "Lower"] = (joint, foot, n + "Upper")
				B[n + "Hoof"] = (foot, (sx * L["ground"][0], L["ground"][1], 0.0), n + "Lower")
		for i in range(6):
			B[f"Tail{i + 1}"] = ((0, *TAIL[i][:2]), (0, *TAIL[i + 1][:2]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def tongue_sdf(self, P):
		q = P * np.array([1, 1, 2.0])  # flat
		d = sd_roundcone(q, (0, 2.75, 3.2), (0, 3.2, 3.2), 0.05, 0.045)
		ax = np.abs(q[:, 0])
		return np.minimum(d, sd_roundcone(np.stack([ax, q[:, 1], q[:, 2]], 1), (0.015, 3.2, 3.2), (0.1, 3.42, 3.2), 0.035, 0.012))

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, sdf, k, bones, region, tau=tau))
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		cone = lambda a, b, r1, r2: lambda P: sd_roundcone(P, a, b, r1, r2)
		add("barrel", ell((0, -0.1, 1.19), (0.72, 1.6, 0.58)), 0, torso_w, "torso")
		for s, sx in SIDES.items():  # heavy sides that sag low
			add("side" + s, ell((sx * 0.35, -0.15, 0.95), (0.46, 1.1, 0.42)), 0.25, torso_w, "torso")
			add("shoulder" + s, ell((sx * 0.42, 0.88, 1.3), (0.33, 0.5, 0.34)), 0.18, torso_w, "torso")
		add("chest", ell((0, 0.88, 1.2), (0.62, 0.75, 0.56)), 0.25, torso_w, "torso")
		add("rump", ell((0, -1.1, 1.2), (0.6, 0.75, 0.55)), 0.3, torso_w, "torso")
		pts = np.array([(0, y, z) for y, z, _ in TAIL])
		rad = np.array([r for _, _, r in TAIL])

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = seg + t
			c = [smoothstep(i - 0.35, i + 0.35, s) for i in range(1, 6)]
			wh = 0.7 * np.clip(1 - s / 0.5, 0, 1)
			w = {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail6": c[4]}
			for i in range(4):
				w[f"Tail{i + 2}"] = c[i] - c[i + 1]
			return w
		
		def tail(P):  # flattened from side to side towards the tip, with a low keel on top
			c = 1 - 0.42 * smoothstep(-1.3, -3.2, P[:, 1])
			return c * sd_polyline(P / np.stack([c, 0 * c + 1, 0 * c + 1], 1), pts, rad, 1.0)[0]
		add("tail", tail, 0.25, tail_w, "tail")
		add("neck", cone((0, 1.05, 1.27), (0, 2.35, 1.66), 0.56, 0.38), 0.2, neck_w, "neck")
		add("throat", ell((0, 1.9, 1.29), (0.36, 0.62, 0.3)), 0.16, throat_w, "neck")
		for y, z, r in FOLDS:
			add("fold", ell((0, y, z), (r, 0.085, r), Z.rot_x(18)), 0.12, throat_w, "neck")
		# Head: a long flat-topped wedge with a blunt round snout; the jaw closes flush under a long lip line.
		wedge = lambda a, b, r1, r2, sx, sz: (lambda q: lambda P: sd_roundcone(P * q, np.array(a) * q, np.array(b) * q, r1, r2))(np.array([sx, 1, sz]))
		add("skull", ell((0, 2.48, 1.79), (0.36, 0.5, 0.25)), 0.12, head_w, "head")
		add("snout", wedge((0, 2.66, 1.77), (0, 3.4, 1.71), 0.27, 0.185, 0.82, 1.2), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			add("jowl" + s, ell((sx * 0.235, 2.42, 1.62), (0.165, 0.32, 0.2)), 0.1, head_w, "head")
			add("brow" + s, cone((sx * 0.275, 2.56, 1.955), (sx * 0.215, 3.0, 1.89), 0.07, 0.045), 0.07, const_w(Head=1), "head")
			add("nose" + s, ell((sx * 0.115, 3.36, 1.8), (0.085, 0.13, 0.07)), 0.07, const_w(Head=1), "head")
		add("jaw", wedge((0, 2.48, 1.5), (0, 3.375, 1.535), 0.27, 0.178, 0.82, 1.55), 0.045, head_w, "jaw")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.31, 0.225, 0.165)), ("B", BACK, "Hips", (0.4, 0.25, 0.17))):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				a, b, c = ((sx * q[0], q[1], q[2]) for q in (L["top"], L["joint"], L["foot"]))
				g = L["ground"]

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.9 * np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.17, upper_w, "leg")
				m = tuple(np.array(b) * 0.68 + np.array(c) * 0.32)  # the bulge of the forearm or calf
				add("muscle" + fb + s, ell(m, (r[1] * 1.06, r[1] * 1.1, 0.3)), 0.1, Z.chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.25), "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.05, Z.chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.25), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.34, 0.2, P[:, 2])))(n)
				x0, y0 = sx * g[0], g[1] - 0.06
				add("pad" + fb + s, ell((x0, y0, 0.125), (0.19, 0.24, 0.135)), 0.06, w, "foot")
				for i, (deg, far) in enumerate(((-28, 0.3), (0, 0.36), (28, 0.33), (58, 0.26))):  # toes fan outwards
					dx, dy = sx * math.sin(math.radians(deg)), math.cos(math.radians(deg))
					e = (x0 + dx * far, y0 + dy * far, 0.08)
					add(f"toe{fb}{s}{i}", cone((x0 + dx * 0.1, y0 + dy * 0.1, 0.11), e, 0.08, 0.06), 0.025, w, "foot")
					add(f"claw{fb}{s}{i}", cone((e[0] + dx * 0.03, e[1] + dy * 0.03, 0.09), (e[0] + dx * 0.19, e[1] + dy * 0.19, 0.03), 0.046, 0.013), 0.012, w, "claw")
		# Not part of the skin: its own little mesh inside the mouth. It claims its own points outright.
		add("tongue", lambda P: np.where(self.tongue_sdf(P) < 0.02, -9.0, 9.0), 0, const_w(Tongue=1), "tongue")
		return out

	def sdf(self, P):
		d = None
		for p in self.PARTS:
			if p.region != "tongue":
				v = p.sdf(P)
				d = v if d is None else smin(d, v, p.k)
		return np.maximum(d, -P[:, 2])

	def eye_mesh(self, e):
		"""The eyes, and with the right one the forked tongue."""
		V, F, K = super().eye_mesh(e)
		if e["sx"] < 0:
			return V, F, K

		def strip(pts, widths, h):
			base = len(V)
			pts = [np.array(p, float) for p in pts]
			for i, (p, w) in enumerate(zip(pts, widths)):
				d = Z.unit(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
				s = np.array([d[1], -d[0], 0])
				for a, b in ((-1, 0), (0, 1), (1, 0), (0, -1)):
					V.append(p + s * w * a + np.array([0, 0, h * b]))
					K.append(BODY)
			for i in range(len(pts) - 1):
				for j in range(4):
					a, b = base + i * 4 + j, base + i * 4 + (j + 1) % 4
					F.append([a, b, b + 4, a + 4])
			F.append([base + 3, base + 2, base + 1, base])
			n = base + 4 * (len(pts) - 1)
			F.append([n, n + 1, n + 2, n + 3])
		at = len(F)
		strip([(0, 2.75, 1.6), (0, 3.0, 1.6), (0, 3.22, 1.6)], (0.045, 0.045, 0.045), 0.02)
		for sx in (-1, 1):
			strip([(sx * 0.012, 3.16, 1.6), (sx * 0.05, 3.3, 1.6), (sx * 0.1, 3.42, 1.6)], (0.03, 0.022, 0.006), 0.014)
		for i in range(at, len(F)):  # outwards from the strip it belongs to
			q = np.array([V[k] for k in F[i]])
			n = np.cross(q[2] - q[0], q[3] - q[1])
			m = q.mean(0)
			c = np.array([0 if abs(m[0]) < 0.03 and m[1] < 3.16 else m[0], m[1], 1.6])
			side = m - c
			if abs(side[2]) > 1e-4 and n[2] * side[2] < 0:
				F[i] = F[i][::-1]
		return V, F, K

	def uv_scale(self, c):
		if c[1] > 2.35:
			return 1.9
		return 1.3 if c[2] < 0.3 and c[1] > -1.6 else 1.0

	# -- coat --
	COATS = {
		"Grey": dict(base=rgb(128, 118, 106), back=rgb(104, 96, 88), band=rgb(82, 75, 71), belly=rgb(178, 166, 148), face=rgb(144, 131, 115), warm=rgb(150, 124, 98), fleck=rgb(172, 160, 142), flecks=0.012,
			claw=rgb(50, 45, 45), iris=rgb(92, 58, 34), tongue=rgb(232, 196, 120)),
		"Olive": dict(base=rgb(112, 120, 76), back=rgb(84, 96, 62), band=rgb(62, 74, 52), belly=rgb(190, 184, 132), face=rgb(134, 138, 86), warm=rgb(146, 136, 80), fleck=rgb(172, 172, 104), flecks=0.025,
			claw=rgb(48, 46, 38), iris=rgb(104, 70, 34), tongue=rgb(226, 140, 124)),
		"Sand": dict(base=rgb(196, 160, 108), back=rgb(176, 134, 84), band=rgb(142, 98, 62), belly=rgb(232, 212, 172), face=rgb(208, 176, 124), warm=rgb(204, 146, 92), fleck=rgb(226, 200, 150), flecks=0.02,
			claw=rgb(80, 58, 46), iris=rgb(104, 64, 34), tongue=rgb(224, 128, 118)),
		"Black": dict(base=rgb(68, 65, 67), back=rgb(54, 51, 55), band=rgb(42, 40, 44), belly=rgb(116, 109, 102), face=rgb(80, 76, 75), warm=rgb(86, 78, 70), fleck=rgb(198, 170, 88), flecks=0.1,
			claw=rgb(28, 26, 30), iris=rgb(110, 74, 34), tongue=rgb(236, 200, 104)),
	}

	def beads(self, P, region):
		"""The skin's small scales, in rings round the body, tail, head and legs. For each point: how deep it lies in
		the groove round its scale (0..1), and the scale's random number."""
		key = len(P)
		cache = self.__dict__.setdefault("_beads", {})
		if key in cache:
			return cache[key]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		is_head = np.isin(region, ["head", "jaw"])
		# Body axis: height and scales round it, along y. The rings get finer towards the tail tip.
		ty = [t[0] for t in TAIL][::-1]
		ax_y = ty + [-0.5, 0.8, 1.3, 2.0, 2.5, 3.2, 3.7]
		ax_z = [t[1] for t in TAIL][::-1] + [1.18, 1.22, 1.33, 1.52, 1.62, 1.64, 1.64]
		ring = [2 * math.pi * t[2] * 0.85 for t in TAIL][::-1] + [4.1, 3.9, 3.6, 3.1, 2.1, 1.7, 1.5]
		tab = np.linspace(-5.6, 4.2, 2000)
		around = np.where(is_head, 44, np.where(region == "tail", 44, 60))
		at = np.concatenate([[0], np.cumsum(1 / (np.interp((tab[1:] + tab[:-1]) / 2, ax_y, ring) / 52 + 0.004)) * (tab[1] - tab[0])])
		qz = z - np.interp(y, ax_y, ax_z)
		front = np.maximum(y - 3.25, 0)  # over the snout the rings close like a dome
		yy = np.where(front > 0, 3.25 + 0.3 * np.arctan2(front, np.hypot(x, qz)), y)
		u, v = np.interp(yy, tab, at), np.arctan2(x, qz) / TAU * around
		clear = np.ones(key)
		for fb, L in (("F", FRONT), ("B", BACK)):
			near = (region == "leg") & ((y > 0) == (fb == "F"))
			q = P[near].copy()
			q[:, 0] = np.abs(q[:, 0])
			a, b, c = (np.array(L[k], float) for k in ("top", "joint", "foot"))
			t1, t2 = seg_t(q, a, b), seg_t(q, b, c)
			d1, d2 = _len(q - a - t1[:, None] * (b - a)), _len(q - b - t2[:, None] * (c - b))
			low = d2 < d1
			o = np.where(low[:, None], b + t2[:, None] * (c - b), a + t1[:, None] * (b - a))
			along = np.where(low, np.linalg.norm(b - a) + t2 * np.linalg.norm(c - b), t1 * np.linalg.norm(b - a))
			e = q - o
			axis = np.where(low[:, None], (c - b) / np.linalg.norm(c - b), (b - a) / np.linalg.norm(b - a))
			clear[near] = smoothstep(0.1, 0.2, _len(e - np.sum(e * axis, 1)[:, None] * axis))  # the rings close up on the elbow
			u[near] = along / 0.062
			v[near] = np.where(low, np.arctan2(e[:, 1], e[:, 0]), np.arctan2(e[:, 1], e[:, 2])) / TAU * 22
		foot = np.isin(region, ["foot", "claw"])
		u[foot], v[foot] = y[foot] / 0.05, x[foot] / 0.055
		wob = 0.35 * (Z.noise3(P * 9) - 0.5)
		u, v = u + wob, v + 0.35 * (Z.noise3(P * 9 + 20) - 0.5)
		best, row, col = np.full(key, 9.0), np.zeros(key, int), np.zeros(key, int)
		for k in (-1, 0, 1):
			i = np.floor(u).astype(int) + k
			w = v - 0.5 * (i & 1)
			j = np.floor(w).astype(int)
			d = np.hypot(u - i - 0.5, w - j - 0.5)
			near = d < best
			best, row, col = np.where(near, d, best), np.where(near, i, row), np.where(near, j, col)
		luck = np.random.default_rng(3).random((64, 64))[row & 63, col & 63]
		cache[key] = clear * smoothstep(0.32, 0.62, best), np.where(clear > 0.9, luck, 0.5)
		return cache[key]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_head = np.isin(region, ["head", "jaw"])
		is_tail = region == "tail"
		groove, luck = self.beads(P, region)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		blotch, cloud, fine = Z.noise3(P * 1.7 + 7), Z.noise3(P * 4.3 + 31), Z.noise3(P * 13)
		col = np.tile(C["base"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(-0.1, 0.8, nz + 0.6 * (cloud - 0.5)) * ~is_head)
		col = mix(col, C["face"], 0.75 * is_head)
		col = mix(col, C["warm"], 0.55 * smoothstep(0.5, 0.75, cloud) * smoothstep(0.9, 0.2, nz))
		# Faint, broken cross bands and mottling.
		wave = np.sin(y * 5.2 + 3.0 * (blotch - 0.5) + 0.4 * np.sin(4 * z))
		band = smoothstep(0.1, 0.8, wave + 1.2 * (cloud - 0.5)) * smoothstep(-0.5, 0.3, nz) * ~is_head
		col = mix(col, C["band"], 0.42 * band)
		col = mix(col, C["band"], 0.45 * smoothstep(0.58, 0.8, 0.6 * cloud + 0.4 * fine) * smoothstep(-0.6, 0.1, nz))
		col = mix(col, C["band"], 0.35 * is_head * smoothstep(0.55, 0.95, nz) * smoothstep(3.2, 2.7, y))
		col = mix(col, C["band"], 0.3 * smoothstep(0.55, 0.1, z) * np.isin(region, ["leg", "foot"]))
		# Pale underside, dusty and uneven at the edge.
		low = smoothstep(-0.15, -0.7, nz + 0.35 * (cloud - 0.5)) * np.where(is_tail, 0.6, np.where(np.isin(region, ["leg"]), 0.5, 0.85)) * ~np.isin(region, ["foot", "claw"])
		col = mix(col, C["belly"], low)
		# Beads: each a touch lighter or darker, rounded by the dark groove round it.
		fleck = (luck > 1 - C["flecks"] * (0.3 + 1.4 * smoothstep(0.35, 0.65, blotch))) * (1 - low) * smoothstep(1.0, 0.3, groove) * np.where(is_head, 0.45, 1.0)
		col = mix(col, C["fleck"], 0.65 * fleck)
		col = col * (1.04 + 0.1 * (luck - 0.5) - 0.17 * groove)[:, None]
		# Wrinkles across the neck, the sides, the elbows and knees.
		def crease(at, gap, strength):
			w = np.abs(((at + 0.35 * (cloud - 0.5)) / gap) % 1.0 - 0.5) * 2
			return strength * smoothstep(0.8, 1.0, w) * smoothstep(0.3, 0.55, fine * 0.4 + blotch * 0.6 + 0.12)
		lean = y + 0.33 * (z - 1.5)
		wr = crease(lean, 0.115, 0.3) * (region == "neck")
		wr = np.maximum(wr, crease(y + 0.25 * z, 0.21, 0.16) * (region == "torso") * smoothstep(1.35, 1.0, z))
		for L in (FRONT, BACK):
			j = np.array(L["joint"])
			d = _len(np.stack([ax, y, z], 1) - j)
			wr = np.maximum(wr, crease(z + 0.4 * y, 0.085, 0.3) * (region == "leg") * smoothstep(0.42, 0.25, d))
			wr = np.maximum(wr, crease(z, 0.07, 0.28) * np.isin(region, ["leg", "foot"]) * smoothstep(0.5, 0.36, z) * smoothstep(0.16, 0.24, z))
		for (y0, z0, _), (y1, z1, _) in zip(FOLDS, FOLDS[1:]):
			dy = y + 0.33 * (z - (z0 + z1) / 2) - (y0 + y1) / 2
			wr = np.maximum(wr, 0.2 * smoothstep(0.06, 0.0, np.abs(dy)) * (0.4 + blotch) * (region == "neck"))
		col = col * (1 - wr)[:, None]
		if not hasattr(self, "_dark") or len(self._dark) != len(P):
			self._dark = self.occlusion(P, N)
		col = col * (1 - np.where(region == "neck", 0.26, 0.42) * self._dark)[:, None]
		col = col * (0.96 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.07 * smoothstep(0.0, -0.8, nz))[:, None]
		# The long lip line with pale lip scales along it, nostrils, ears and the skin round the eyes.
		dz = z - lip(y)
		lips = is_head * smoothstep(2.4, 2.6, y)
		col = mix(col, C["belly"], 0.3 * lips * smoothstep(0.1, 0.05, np.abs(dz)))
		bars = smoothstep(0.8, 1.0, np.abs((y / 0.085) % 1.0 - 0.5) * 2)
		col = col * (1 - 0.16 * bars * lips * smoothstep(0.09, 0.07, np.abs(dz)))[:, None]
		mouth = smoothstep(0.02, 0.007, np.abs(dz)) * smoothstep(2.36, 2.46, y) * is_head
		col = mix(col, C["band"] * 0.4, 0.9 * mouth)
		inside = smoothstep(0.011, 0.005, np.abs(dz)) * smoothstep(2.5, 2.6, y) * is_head  # stretches open with the jaw
		col = mix(col, rgb(104, 44, 48), 0.45 * inside)
		for sx in (-1, 1):
			p = self.march((sx * 0.05, 3.36, 1.76), (sx * 0.8, 0.42, 0.3))
			col = mix(col, col * 0.7, soft(p, (0.075, 0.085, 0.06)) * is_head)
			col = mix(col, C["band"] * 0.25, soft(p, (0.038, 0.048, 0.026)) * is_head)
			col = mix(col, C["band"] * 0.32, soft((sx * EAR[0], *EAR[1:]), (0.12, 0.042, 0.068), 0.25))
		for e in self.eyes.values():
			col = mix(col, C["band"] * 0.7, 0.6 * soft(e["c"], (0.12, 0.13, 0.105), 0.3) * is_head)
		claw = region == "claw"
		col = np.where(claw[:, None], C["claw"] * (0.85 + 0.4 * smoothstep(0.0, 0.8, nz))[:, None], col)
		col = np.where((region == "tongue")[:, None], C["tongue"] * (1 - 0.35 * smoothstep(3.2, 3.42, y))[:, None], col)
		return np.round(col * 127) / 127  # keeps the PNG inside the .glb small

	def eye_look(self, variant):
		# An off-white ball round a smaller iris, set a little towards the nose: white stays in the squint's slit.
		return dict(iris=self.COATS[variant]["iris"], pupil=22, ring=36, iris_at=(0, 12), lid=0.8, sclera=rgb(238, 232, 216), limbus=0.5)

	# -- clips --
	def body_basis(self, clip, t):
		"""The tail never sinks into the ground: each bone that would is turned up until it lies on it."""
		basis = super().body_basis(clip, t)
		P = self.rig.fk(basis)
		for i in range(1, 7):
			n = f"Tail{i}"
			M0 = self.rig.frame0(P, n)
			M = M0 @ basis.get(n, Z.Matrix.Identity(4))
			d, L = M.to_3x3() @ Vector((0, 1, 0)), self.rig.length[n]
			floor = TAIL[i][2] + 0.03
			need = max(-0.9, min(0.9, (floor - M.translation.z) / L))
			over = need - d.z
			if over > 0:
				flat = Vector((d.x, d.y, 0)).normalized() * math.sqrt(1 - need * need)
				q = d.rotation_difference(Vector((flat.x, flat.y, need)))
				M = Z.Matrix.LocRotScale(M.translation, q @ M.to_quaternion(), None)
				basis[n] = M0.inverted() @ M
			P[n] = M
		return basis

	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(amp, n, lag, rx=(0,) * 6, ph=0.0, grow=1.0):
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz(amp * grow ** i * s(n, ph - lag * i)) @ Rx(rx[i]), None)

		def tongue(out, wag=0.0):
			b["Tongue"] = (Rx(wag), v(0, TONGUE_OUT * out, 0))

		def throat(k):
			b["Throat"] = (None, v(0, 0, -0.16 * k))
		if clip == "Idle":
			br = s(3)
			b["Spine"] = (Rx(0.5 * br), None)
			b["Chest"] = (Rz(2 * s(1)) @ Rx(0.8 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(6 * s(1, -0.03)) @ Rx(1.5 * s(2)), None)
			b["Neck2"] = (Rz(7 * s(1, -0.06)), None)
			b["Head"] = (Rz(7 * s(1, -0.1)) @ Ry(-4 * s(1, 0.1)) @ Rx(1 + 2 * s(2, 0.15)), None)
			out = max(pulse(t, 0.17, 0.06), pulse(t, 0.29, 0.05), 0.9 * pulse(t, 0.66, 0.06))
			tongue(out, 14 * out * s(12))
			b["Jaw"] = (Rx(-5 * out), None)
			throat(0.35 + 0.35 * s(3, -0.1))
			tail(4, 1, 0.08, grow=1.3)
		elif clip in ("Walk", "Run", "Flee"):
			A = {"Walk": 11, "Run": 14, "Flee": 17}[clip]
			fast = clip != "Walk"
			w = math.cos(TAU * t)  # +1 as the left fore and right hind feet land
			lag = lambda p: math.cos(TAU * (t - p))
			bob = math.cos(TAU * 2 * (t - 0.3))
			b["Hips"] = (Rz(A * w) @ Ry(2.5 * s(1)), v(-0.05 * w, 0, (-0.03 if not fast else 0.0) + (0.02 if not fast else 0.05) * bob))
			b["Spine"] = (Rz(-A * w), None)
			b["Chest"] = (Rz(-A * w) @ Rx(1.5 if not fast else 4), None)
			b["Neck"] = (Rz(0.75 * A * lag(0.04)) @ Rx(-3 if not fast else 3 + 2 * bob), None)
			b["Neck2"] = (Rz(0.45 * A * lag(0.08)) @ Rx(0 if not fast else 4), None)
			b["Head"] = (Rz(-0.2 * A * lag(0.12)) @ Rx(2 if not fast else -8 - 2 * bob), None)
			if fast:
				b["Jaw"] = (Rx(-14 - 3 * bob if clip == "Flee" else -4), None)
				tongue(0.25 if clip == "Flee" else 0)
				throat(0.5 if clip == "Flee" else 0.2)
			else:
				out = max(pulse(t, 0.3, 0.13), pulse(t, 0.55, 0.12))
				tongue(out, 12 * out * s(6))
				b["Jaw"] = (Rx(-5 * out), None)
			for i in range(6):  # a wave running back along the tail
				b[f"Tail{i + 1}"] = (Rz(-A * (1.0 + 0.12 * i) * lag(0.1 + 0.13 * i)) @ Rx((-3, -2, 0, 1, 1, 0)[i] if not fast else (-9, -5, -2, 1, 3, 4)[i]), None)
		elif clip == "Graze":
			out = max(pulse(t, c, 0.035) for c in (0.1, 0.18, 0.26, 0.6, 0.68))
			b["Hips"] = (Rx(-3), None)
			b["Spine"] = (Rx(-4 + 0.4 * s(3)), None)
			b["Chest"] = (Rz(3 * s(1)) @ Rx(-5), v(0, 0, -0.07))
			b["Neck"] = (Rz(6 * s(1, -0.04)) @ Rx(-15.5 + s(2)), None)
			b["Neck2"] = (Rz(6 * s(1, -0.08)) @ Rx(-9 + s(4)), None)
			b["Head"] = (Rz(6 * s(1, -0.12)) @ Rx(22 + 2 * s(4, 0.1)), None)
			tongue(out, 10 * out * s(12) + 6 * out)
			b["Jaw"] = (Rx(-3 - 4 * out - 3 * (0.5 + 0.5 * s(12)) * pulse(t, 0.44, 0.1)), None)
			throat(0.3 + 0.3 * s(4))
			tail(5, 1, 0.08, grow=1.25)
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (4, -4), (9, 13), (13, 17), (17, 13), (21, 15), (25, 8), (29, 2), (33, 0))
			b["Hips"] = (Rx(0.45 * up), v(0, 0, q((0, 0), (4, -0.16), (7, -0.02), (10, 0.52), (12, 0.54), (15, 0.04), (17, -0.1), (22, -0.04), (33, 0))))
			b["Spine"] = (Rx(0.5 * up), None)
			b["Chest"] = (Rx(0.5 * up), None)
			b["Neck"] = (Rx(q((0, 0), (4, -8), (9, 14), (16, 16), (22, 12), (28, 2), (33, 0))), None)
			sway = q((0, 0), (14, 0), (18, 12), (22, -11), (26, 6), (30, 0), (33, 0))
			b["Neck2"] = (Rz(0.6 * sway) @ Rx(q((0, 0), (4, -6), (10, 6), (22, 6), (33, 0))), None)
			b["Head"] = (Rz(0.7 * sway) @ Rx(q((0, 0), (4, 6), (9, -14), (16, -22), (22, -18), (28, -3), (33, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (4, -3), (8, -26), (14, -30), (18, -24), (22, -29), (27, -8), (33, 0))), None)
			tongue(q((0, 0), (12, 0), (15, 0.8), (18, 0.45), (21, 0.95), (25, 0.2), (28, 0), (33, 0)), 10 * s(8) * (12 < f < 26))
			throat(q((0, 0), (5, 0.4), (10, 1.7), (22, 1.9), (28, 0.6), (33, 0)))
			whip = q((0, 0), (5, 10), (10, -26), (15, 28), (20, -26), (25, 14), (29, -3), (33, 0))
			late = q((0, 0), (7, 10), (12, -26), (17, 28), (22, -26), (27, 12), (31, -2), (33, 0))
			lift = q((0, 0), (8, 8), (20, 9), (28, 2), (33, 0))
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz((whip if i < 3 else late) * (0.45 + 0.1 * i)) @ Rx(-lift * (0.9 if i < 2 else 0.3)), None)
			w = q((0, 1), (6, 0), (27, 0), (33, 1))  # out of the first pose of Idle and back into it
			for n, (R, tr) in self.body("Idle", 0.0, 0.0).items():
				R1, tr1 = b.get(n, (None, None))
				still = Z.Matrix.Identity(3)
				b[n] = ((R1 or still) @ still.lerp(R or still, w), (tr1 or v(0, 0, 0)) + w * (tr or v(0, 0, 0)))
		elif clip == "Struggle":
			tw = s(1)
			b["Hips"] = (Rz(9 * tw) @ Ry(8 * s(1, 0.2)) @ Rx(5 + 2 * s(2)), v(0, -0.06, -0.02 + 0.05 * s(2, 0.1)))
			b["Spine"] = (Rz(-15 * tw) @ Ry(6 * s(1, 0.1)) @ Rx(6 + 3 * s(2)), None)
			b["Chest"] = (Rz(-10 * s(1, -0.05)) @ Ry(8 * s(1, 0.05)) @ Rx(6 + 3 * s(2, 0.1)), None)
			b["Neck"] = (Rz(20 * s(1, 0.3)) @ Rx(6 + 7 * s(2, 0.3)), None)
			b["Neck2"] = (Rz(16 * s(1, 0.24)) @ Rx(4 * s(2, 0.2)), None)
			b["Head"] = (Rz(17 * s(1, 0.16)) @ Ry(-14 * s(1, 0.2)) @ Rx(-8 + 9 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-19 - 7 * s(3)), None)
			tongue(0.35 + 0.25 * s(2), 8 * s(3))
			throat(1.1 + 0.4 * s(2))
			tail(21, 2, 0.11, (-7, -4, -2, 0, 0, 0), grow=1.1)
		elif clip == "Exhausted":
			br = s(5) + 0.2 * s(10)
			b["Hips"] = (Rz(3) @ Ry(1.5 * s(1)), v(0, 0, -0.47 + 0.006 * br))
			b["Spine"] = (Rz(-3) @ Rx(-0.6 + 0.5 * br), v(0, 0, 0.012 + 0.018 * br))
			b["Chest"] = (Rz(-3) @ Rx(0.4 + 1.0 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(5 + 2 * s(1, -0.1)) @ Rx(-9 + 0.6 * br), None)
			b["Neck2"] = (Rz(4) @ Rx(-17 + 0.8 * s(5, -0.1)), None)
			b["Head"] = (Rz(3 * s(1, -0.15)) @ Ry(3 * s(1)) @ Rx(22 + 1.2 * s(5, -0.15)), None)
			b["Jaw"] = (Rx(-7 - 3 * s(5, -0.1)), None)
			tongue(0.72 + 0.1 * s(5), -7)
			throat(0.4 + 0.6 * s(5, -0.05))
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz((6, 8, 10, 11, 12, 13)[i] + 1.5 * s(1, -0.1 * i)), None)
		return b

	def solve_leg(self, basis, P, leg, F, theta):
		"""The long toes and claws never dip into the ground, however the foot is pitched."""
		ahead = leg["ground"].y - leg["fet"].y
		low = min(Z.rot2((ahead + dy, -leg["fet"].z), theta).y for dy in (self.TOE, self.HEEL))
		F = Vector((F.x, F.y, max(F.z, -low)))
		super().solve_leg(basis, P, leg, F, theta)

	def leg_target(self, clip, t, f, key, leg, P):
		front, side = leg["front"], (1 if leg["ground"].x > 0 else -1)
		if clip == "Startle":
			q = lambda *p: spline(f, p)
			air = q((0, 0), (6, 0), (11, 1), (19, 0.9 if front else 0), (25, 0), (33, 0))
			if front:
				paw = 0.18 * q((0, 0), (9, 0), (13, 1), (17, -1), (20, 0.6), (24, 0), (33, 0)) * side
				return self.air_follow(P, leg, dy=(0.18 + paw) * air, dz=0.08 * air, pitch=-25, blend=0.2)
			return self.air_follow(P, leg, dy=-0.12 * air, pitch=-30, blend=0.2)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))  # clawing, one after the other
			return self.air_follow(P, leg, dy=-0.12 + 0.55 * w, dz=0.24 + 0.36 * w, dx=side * 0.1 * (1 - w), pitch=-45 + 65 * w, blend=0.05)
		if clip == "Exhausted":  # legs flopped outwards
			F, th = self.stance(P, leg, -0.1 if front else -0.22, side * 0.2)
			return F, th
		return None


if __name__ == "__main__":
	main(KomodoDragon)
