"""Farmerville komodo dragon generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/komodo_dragon.py --preview     # options in zone6_common.py

A low, heavy lizard: about 1.9 studs at the back and 8.5 long with the tail. The legs sprawl, with elbows and
knees out to the sides. Extra bones: Neck2, Jaw, Tongue (tucked inside the mouth, flicked out), Throat (puffs)
and six tail bones. The coat is made of soft rounded scales; each variant colours some of them differently.

Clips (24 fps): Idle 72 (tongue flicks), Walk 28 and Run 14 (diagonal pairs, the body bending in an S), Graze 96,
Startle 33 (rears up and hisses, throat puffed, tail whipping, a small hop), Flee 11, Struggle 24 (twisting,
clawing, tail lashing), Exhausted 72 (flat on its belly, panting), Squint 48.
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
from zone6_common import (BODY, SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, main, mix, pulse, rgb, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline)

FRONT = dict(top=(0.46, 0.98, 1.2), joint=(1.1, 0.68, 1.02), foot=(1.12, 1.02, 0.21), ground=(1.17, 1.2))
BACK = dict(top=(0.44, -1.08, 1.2), joint=(1.17, -0.74, 1.05), foot=(1.12, -1.2, 0.21), ground=(1.17, -1.02))
TAIL = [(-1.3, 1.22, 0.5), (-1.9, 1.06, 0.4), (-2.5, 0.84, 0.32), (-3.1, 0.6, 0.25), (-3.7, 0.4, 0.185), (-4.3, 0.25, 0.125), (-4.85, 0.16, 0.065)]
MOUTH = [(2.5, 1.66), (2.72, 1.575), (3.0, 1.565), (3.3, 1.585), (3.62, 1.6)]  # the lip line: y, z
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
	TRIS = 3500
	LO, HI = (-1.75, -5.15, -0.06), (1.75, 3.95, 2.45)
	SIZE = ((2.2, 3.3), (8.0, 9.0), (2.0, 2.4))
	TOE, HEEL, SOLE, SHIFT_MAX = 0.44, -0.27, 0.42, 0.12
	EYE = dict(r=0.115, sink=0.45, origin=(0.05, 2.74, 1.93), aim=(0.86, 0.42, 0.22), gaze=(0.8, 0.58, 0.08))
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
		add("barrel", ell((0, -0.1, 1.17), (0.74, 1.62, 0.62)), 0, torso_w, "torso")
		add("chest", ell((0, 0.88, 1.2), (0.64, 0.75, 0.58)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.1, 1.2), (0.62, 0.72, 0.57)), 0.3, torso_w, "torso")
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
		add("tail", lambda P: sd_polyline(P, pts, rad, 1.0)[0], 0.25, tail_w, "tail")
		add("neck", cone((0, 1.05, 1.28), (0, 2.35, 1.72), 0.54, 0.36), 0.2, neck_w, "neck")
		add("throat", ell((0, 1.95, 1.33), (0.34, 0.6, 0.3)), 0.16, throat_w, "neck")
		for y, z, r in ((1.42, 1.38, 0.52), (1.68, 1.46, 0.485), (1.94, 1.55, 0.45)):  # skin folds
			add("fold", ell((0, y, z), (r, 0.085, r), Z.rot_x(18)), 0.1, throat_w, "neck")
		# Head: a flat wedge with brows, blunt nose, and a jaw under a long lip line.
		add("skull", ell((0, 2.55, 1.84), (0.42, 0.5, 0.33)), 0.15, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.25, 2.42, 1.7), (0.23, 0.36, 0.25)), 0.12, head_w, "head")
			add("brow" + s, ell((sx * 0.27, 2.72, 2.06), (0.13, 0.27, 0.085), Z.rot_y(sx * 18)), 0.07, const_w(Head=1), "head")
		add("snout", ell((0, 2.98, 1.76), (0.33, 0.62, 0.21)), 0.14, head_w, "head")
		add("tip", ell((0, 3.38, 1.71), (0.235, 0.24, 0.155)), 0.1, head_w, "head")
		add("jaw", ell((0, 2.9, 1.5), (0.31, 0.66, 0.13)), 0.035, head_w, "jaw")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.27, 0.215, 0.16)), ("B", BACK, "Hips", (0.34, 0.24, 0.165))):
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
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.05, Z.chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.25), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.34, 0.2, P[:, 2])))(n)
				x0, y0 = sx * g[0], g[1] - 0.06
				add("pad" + fb + s, ell((x0, y0, 0.125), (0.19, 0.24, 0.135)), 0.06, w, "foot")
				for i, (deg, far) in enumerate(((-28, 0.3), (0, 0.36), (28, 0.33), (58, 0.26))):  # toes fan outwards
					dx, dy = sx * math.sin(math.radians(deg)), math.cos(math.radians(deg))
					e = (x0 + dx * far, y0 + dy * far, 0.08)
					add(f"toe{fb}{s}{i}", cone((x0 + dx * 0.1, y0 + dy * 0.1, 0.11), e, 0.085, 0.07), 0.03, w, "foot")
					add(f"claw{fb}{s}{i}", cone((e[0] + dx * 0.03, e[1] + dy * 0.03, 0.09), (e[0] + dx * 0.16, e[1] + dy * 0.16, 0.035), 0.048, 0.016), 0.012, w, "claw")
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

	def build_mesh(self):
		ob = super().build_mesh()
		ob.data.validate()  # drops the odd doubled face the decimation leaves
		return ob

	def uv_scale(self, c):
		if c[1] > 2.35:
			return 1.75
		return 1.3 if c[2] < 0.3 and c[1] > -1.6 else 1.0

	# -- coat --
	COATS = {
		"Grey": dict(base=rgb(152, 144, 134), back=rgb(124, 116, 110), band=rgb(92, 84, 84), belly=rgb(214, 202, 186), face=rgb(176, 160, 146), fleck=rgb(196, 188, 176), flecks=0.05,
			claw=rgb(58, 52, 54), iris=rgb(196, 132, 56), tongue=rgb(238, 196, 96)),
		"Olive": dict(base=rgb(128, 152, 76), back=rgb(94, 124, 62), band=rgb(62, 92, 56), belly=rgb(228, 222, 150), face=rgb(158, 172, 82), fleck=rgb(196, 206, 104), flecks=0.12,
			claw=rgb(54, 52, 42), iris=rgb(236, 176, 50), tongue=rgb(232, 112, 118)),
		"Sand": dict(base=rgb(230, 186, 112), back=rgb(214, 158, 86), band=rgb(172, 102, 58), belly=rgb(252, 236, 196), face=rgb(240, 204, 134), fleck=rgb(250, 222, 158), flecks=0.08,
			claw=rgb(92, 62, 46), iris=rgb(140, 176, 70), tongue=rgb(222, 96, 108)),
		"Black": dict(base=rgb(66, 64, 74), back=rgb(52, 50, 60), band=rgb(40, 38, 48), belly=rgb(122, 114, 110), face=rgb(78, 74, 82), fleck=rgb(246, 204, 70), flecks=0.24,
			claw=rgb(28, 26, 32), iris=rgb(250, 196, 50), tongue=rgb(248, 206, 80)),
	}

	def scales(self, P, region):
		"""Rounded scales: for each point how deep in the groove between them it is, and its scale's random number."""
		key = len(P)
		cache = self.__dict__.setdefault("_scales", {})
		if key in cache:
			return cache[key]
		rng = random.Random(5)
		order = list(range(len(P)))
		rng.shuffle(order)
		small = np.isin(region, ["head", "jaw", "foot", "claw"])
		size = np.where(small, 0.105, np.where(region == "leg", 0.15, np.where(region == "tail", 0.12 + 0.09 * smoothstep(-4.6, -1.6, P[:, 1]), 0.2)))
		C, G = np.zeros((2600, 3)), np.zeros(2600)
		n = 0
		for i in order[:14000]:
			if n < 2600 and not (n and (_len(C[:n] - P[i]) < 0.86 * np.maximum(G[:n], size[i])).any()):
				C[n], G[n] = P[i], size[i]
				n += 1
		C, G = C[:n].astype(np.float32), G[:n].astype(np.float32)
		groove, cell = np.zeros(len(P)), np.zeros(len(P), int)
		for a in range(0, len(P), 8000):
			q = P[a:a + 8000].astype(np.float32)
			D2 = np.maximum((q ** 2).sum(1)[:, None] + (C ** 2).sum(1)[None] - 2 * q @ C.T, 0)
			two = np.argpartition(D2, 2, axis=1)[:, :2]
			d = np.sqrt(np.take_along_axis(D2, two, 1))
			j = np.argmin(d, 1)
			i = np.arange(len(q))
			cell[a:a + 8000] = two[i, j]
			groove[a:a + 8000] = smoothstep(0.42, 0.08, np.abs(d[:, 0] - d[:, 1]) / G[two[i, j]])
		cache[key] = groove, np.random.default_rng(3).random(n)[cell], C[cell]
		return cache[key]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_head = np.isin(region, ["head", "jaw"])
		is_leg = np.isin(region, ["leg", "foot", "claw"])
		is_tail = region == "tail"
		groove, luck, centre = self.scales(P, region)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["base"], (len(P), 1))
		col = mix(col, C["back"], 0.75 * smoothstep(0.1, 0.85, nz) * ~is_head)
		# Broad cross bands, whole scales at a time, fading down the sides; rings round the tail and legs.
		cy, cz = centre[:, 1], centre[:, 2]
		wave = np.sin(cy * 5.6 + 0.5 * np.sin(cz * 4) + 0.6 * np.abs(centre[:, 0]))
		band = smoothstep(0.15, 0.6, wave) * smoothstep(0.75, 1.25, cz) * ~is_leg * ~is_head
		band = np.where(is_tail, smoothstep(0.1, 0.55, np.sin(cy * 6.5)) * smoothstep(-0.7, 0.1, nz), band)
		band = np.where(region == "leg", 0.6 * smoothstep(0.3, 0.7, np.sin(cz * 11 + cy * 3)) * smoothstep(-0.5, 0.2, nz), band)
		col = mix(col, C["band"], 0.75 * band)
		col = mix(col, C["face"], 0.7 * is_head)
		col = mix(col, C["band"], 0.45 * is_head * smoothstep(0.6, 0.95, nz) * smoothstep(3.1, 2.6, y))
		# Pale underside, soft along the edge.
		low = np.select([is_tail, region == "neck", is_head], [smoothstep(-0.25, -0.75, nz), smoothstep(-0.05, -0.6, nz), smoothstep(-0.2, -0.65, nz)], smoothstep(-0.2, -0.7, nz))
		low = low * ~np.isin(region, ["foot", "claw"]) * np.where(region == "leg", 0.6, 1.0)
		col = mix(col, C["belly"], 0.9 * low)
		# Each scale a touch lighter or darker, a few in the fleck colour, soft grooves between.
		col = col * (0.95 + 0.1 * luck)[:, None]
		fleck = (luck > 1 - C["flecks"]) * (1 - low) * np.where(is_head, 0.6, 1.0)
		col = mix(col, C["fleck"], 0.9 * fleck * smoothstep(0.9, 0.4, groove))
		col = col * (1 - 0.13 * groove)[:, None]
		col = col * (0.94 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz))[:, None]
		for fy in (1.55, 1.81, 2.07):  # shade between the neck folds
			dy = y + 0.33 * (1.5 - z)
			col = mix(col, col * 0.72, 0.6 * smoothstep(0.07, 0.0, np.abs(dy - fy)) * (region == "neck"))
		# Mouth line, nostrils, a dark mask round the eyes.
		mouth = smoothstep(0.03, 0.013, np.abs(z - lip(y))) * smoothstep(2.46, 2.56, y) * is_head
		col = mix(col, C["band"] * 0.5, 0.92 * mouth)
		inside = smoothstep(0.014, 0.006, np.abs(z - lip(y))) * smoothstep(2.56, 2.66, y) * is_head  # stretches open with the jaw
		col = mix(col, rgb(118, 40, 50), 0.8 * inside)
		for sx in (-1, 1):
			p = self.march((sx * 0.05, 3.4, 1.77), (sx * 0.6, 0.55, 0.35))
			col = mix(col, C["band"] * 0.45, soft(p, (0.036, 0.05, 0.03)) * is_head)
		for e in self.eyes.values():
			col = mix(col, C["band"] * 0.75, 0.75 * soft(e["c"], (0.15, 0.17, 0.15), 0.15) * is_head)
		claw = region == "claw"
		col = np.where(claw[:, None], C["claw"] * (0.9 + 0.35 * smoothstep(0.0, 0.8, nz))[:, None], col)
		return np.where((region == "tongue")[:, None], C["tongue"] * (1 - 0.35 * smoothstep(3.2, 3.42, y))[:, None], col)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=27, ring=54, lid=0.8)

	# -- clips --
	def lids(self, clip, t, f):
		if clip == "Struggle":
			return 0.45, 0.3
		return super().lids(clip, t, f)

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
