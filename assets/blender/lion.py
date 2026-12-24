"""Farmerville lion and lioness generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/lion.py --preview                  # both bodies, all variants
    /tmp/bvenv/bin/python assets/blender/lion.py --draft --variant Lioness  # quick look at her (or Golden, White...)

Built on the big cat's skeleton, trunk and paws (big_cat.py) with a lion's own head (broad square muzzle, a
real mouth slot so the roar opens), sculpted mane, thick forelegs and tufted tail. The lioness is a second body:
same bones, rest pose and clips, no mane, a lighter frame. She is exported as Lion_Lioness.glb and plays the
Lion_* clip files.

Clips (24 fps): Idle 72 (slow proud look round), Walk 28 (shoulders rolling, head level), Run 15 (heavy bounding
gallop), Graze 96 (crouched, sniffing and lapping), Startle 36 (flinch and hop, then a big roar), Flee 13,
Struggle 26 (rearing, swatting, wrenching backwards), Exhausted 72 (panting, head low), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from big_cat import BACK, FRONT, LEG_X, BigCat  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

NECK_A, NECK_B = (0, 1.25, 2.45), (0, 1.98, 3.02)  # the neck's centre line
TAIL = [(-1.62, 2.44), (-1.98, 2.36), (-2.32, 2.05), (-2.58, 1.62), (-2.88, 1.24), (-3.25, 1.06), (-3.62, 1.12), (-3.9, 1.34)]
MOUTH_Z = 2.885


def mouth_z(ax):
	"""Height of the lips: a cat's soft W, lifting towards the corners."""
	return MOUTH_Z + 0.022 * np.clip(1 - ax / 0.1, 0, 1) + 0.9 * np.clip(ax - 0.1, 0, 0.18) ** 1.6


def mane_w(P):
	"""The mane follows the head round the face, the neck behind it and the chest over the shoulders."""
	a, ab = np.array(NECK_A), np.array(NECK_B) - np.array(NECK_A)
	t = ((P - a) @ ab) / float(ab @ ab)
	head = smoothstep(0.5, 1.15, t + 0.35 * (P[:, 1] - 1.9))
	chest = smoothstep(0.75, -0.15, t) * (1 - head)
	return {"Head": head, "Chest": chest, "Neck": 1 - head - chest}


def lock_sdf(a, b, c, r1, r2, r3):
	"""A soft curved lock through three points. Points far from it only get a lower bound of the distance (faster)."""
	mid = (a + c) / 2
	R = max(_len(p - mid) + r for p, r in ((a, r1), (b, r2), (c, r3)))

	def f(P):
		d = _len(P - mid) - R
		near = d < 0.12
		if near.any():
			Q = P[near]
			d[near] = smin(sd_roundcone(Q, a, b, r1, r2), sd_roundcone(Q, b, c, r2, r3), 0.05)
		return d
	return f


class Lion(Zone9Animal, BigCat):
	SPECIES = "Lion"
	VARIANTS = ["Golden", "White", "Dark", "Red"]
	K = 1.24
	MANE = True
	TRIS = 3800
	SIZE = ((2.0, 2.9), (8.6, 9.4), (5.0, 5.4))
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 15, "Graze": 96, "Startle": 36, "Flee": 13, "Struggle": 26, "Exhausted": 72}
	GAITS0 = {
		"Walk": dict(duty=0.66, exc=1.35, lift=0.28, flex=40, phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.35, exc=1.95, lift=0.46, flex=42, phase={"BL": 0.0, "BR": 0.13, "FL": 0.47, "FR": 0.61}),
		"Flee": dict(duty=0.32, exc=2.3, lift=0.58, flex=48, phase={"BL": 0.0, "BR": 0.08, "FL": 0.47, "FR": 0.57}),
	}

	LID = dict(Zone9Animal.LID, close=46, low_close=14)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.45 * k
		self.LO, self.HI = (-1.35 * k, -4.6 * k, -0.06), (1.35 * k, 3.4 * k, 4.6 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 2.88 * k, 0.45 * k
		self.EYE = dict(r=0.13 * k, sink=0.42, origin=(0.07 * k, 2.35 * k, 3.28 * k), aim=(0.53, 0.85, 0.12), gaze=(0.4, 0.91, 0.06))
		self.NECK = dict(at=(0, 1.76 * k, 2.94 * k), axis=(0, 0.82, 0.57), reach=1.6 * k)
		super(BigCat, self).__init__(voxel_scale)  # BigCat's own set-up is replaced by the lines above

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(TAIL)]), spline(v, [(i, p[1]) for i, p in enumerate(TAIL)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.145, 0.085, len(out)), L / L[-1]

	def bones(self):
		B = super().bones()
		k = self.K
		new = {
			"Neck": ((0, 1.3, 2.5), (0, 1.98, 3.02), "Chest"),
			"Head": ((0, 1.98, 3.02), (0, 3.0, 3.07), "Neck"),
			"Jaw": ((0, 2.38, 2.88), (0, 2.95, 2.8), "Head"),
		}
		for s, sx in SIDES.items():
			new["Ear" + s] = ((sx * 0.38, 2.14, 3.5), (sx * 0.52, 2.12, 3.82), "Head")
		B.update({n: (tuple(v * k for v in h), tuple(v * k for v in t), p) for n, (h, t, p) in new.items()})
		return B

	def slot(self, P):
		"""The gap between the lips (design units)."""
		q = P.copy()
		q[:, 2] -= mouth_z(np.abs(P[:, 0])) - MOUTH_Z
		return sd_roundbox(q, (0, 3.04, MOUTH_Z), (0.44, 0.33, 0.021), 0.015)

	def sdf(self, P):
		return np.maximum(super().sdf(P), -self.slot(P / self.K) * self.K)

	def locks(self):
		"""The mane's locks: (three points, radius at the root, middle and tip), in mirrored pairs. They start round the
		face, the nape and the shoulders, lie back over each other and hang with their own weight."""
		out = []
		# centre, axis, root radius, tip radius (up, side, down), sweep back, droop, thickness, locks half way round, stagger
		rings = (
			((0, 2.1, 3.14), (0, 0.98, 0.2), 0.47, (0.92, 0.84, 0.86), 0.52, 0.2, 0.18, 8, 0.0),
			((0, 1.72, 2.92), (0, 0.9, 0.44), 0.56, (0.9, 0.86, 0.92), 0.66, 0.34, 0.2, 7, 0.5),
			((0, 1.36, 2.62), (0, 0.8, 0.6), 0.55, (0.72, 0.84, 0.92), 0.74, 0.44, 0.21, 6, 0.0),
		)
		for r, (c, ax, r0, (up, side, down), back, droop, size, n, off) in enumerate(rings):
			c, ax = np.array(c), unit(ax)
			u = np.array([0, -ax[2], ax[1]])
			for i in range(n + (0 if off else 1)):
				q = math.pi * (i + off) / n
				w, mid = math.cos(q), not off and i in (0, n)
				R = side + (up - side) * max(w, 0) ** 1.5 + (down - side) * max(-w, 0) ** 1.5
				long = 1 + 0.16 * math.sin(i * 2.4 + 1.7 * r)
				for sx in ((1,) if mid else (1, -1)):
					d = np.array([0 if mid else sx * math.sin(q), 0, 0]) + w * u
					sw = back * (1 - 0.8 * max(-w, 0)) * long
					dr = (droop * (1 - 0.75 * max(w, 0)) + 0.24 * max(-w, 0)) * long  # the beard hangs straight down
					a = c + d * r0
					b = c + d * (r0 * 0.1 + R * 0.9) - ax * sw * 0.4 - np.array([0, 0, dr * 0.25])
					e = c + d * R - ax * sw - np.array([0, 0, dr])
					out.append((a, b, e, size, size * 0.95, 0.095))
		return out

	def ankle(self, n):
		def w(P):
			q = smoothstep(0.42, 0.18, P[:, 2] / self.K)
			return {n + "Hoof": q, n + "Lower": 1 - q}
		return w

	def parts(self):
		K, out = self.K, []
		girl = not self.MANE
		drop = ("neck", "skull", "cheek", "pad", "bridge", "nose", "chin", "ear")
		# How much fuller (or slimmer) than the tiger's each part of the body is.
		grow = {"chest": 0.06, "belly": 0.03, "barrel": 0.015, "shoulder": 0.05, "upperF": 0.045, "lowerF": 0.04, "pawF": 0.025, "toeF": 0.012, "upperB": 0.02, "lowerB": 0.02, "pawB": 0.01}
		if girl:
			grow = {"chest": -0.02, "barrel": -0.03, "belly": -0.02, "upperF": 0.01, "lowerF": 0.012, "shoulder": -0.01}
		for p in super().parts():
			if p.name.startswith(drop):
				continue
			if p.region == "paw":  # a longer ankle than the tiger's, so the folded foot doesn't pinch
				p.bones = self.ankle(f"Leg{p.name.removeprefix('paw').removeprefix('toe')[:2]}_")
			g = next((v for n, v in grow.items() if p.name.startswith(n)), 0) * K
			if g:
				p.sdf = (lambda f, g: lambda P: f(P) - g)(p.sdf, g)
			out.append(p)

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def neck_w(P):
			t = seg_t(P, NECK_A, NECK_B)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(NECK_A, NECK_B, 0.55 if girl else 0.6, 0.42 if girl else 0.48), 0.2, neck_w, "torso")

		def head_w(P):
			soft = 0.004 + 0.16 * smoothstep(2.76, 2.6, P[:, 1])  # a clean cut at the lips, a soft hinge behind them
			j = smoothstep(soft, -soft, P[:, 2] - mouth_z(np.abs(P[:, 0]))) * smoothstep(2.4, 2.68, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		s1 = 0.95 if girl else 1.0
		add("skull", ell((0, 2.28, 3.2), (0.53 * s1, 0.52, 0.45 * s1)), 0.14, head_w, "head")
		add("bridge", lambda P: sd_roundbox(P @ rot_x(-9), np.array([0, 2.7, 3.17]) @ rot_x(-9), (0.2 * s1, 0.42, 0.175), 0.12), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.3, 2.34, 3.0), (0.27 * s1, 0.32, 0.29)), 0.14, head_w, "head")
			pad = ell((sx * 0.165, 2.88, 3.035), (0.215 * s1, 0.27, 0.165))
			add("pad" + s, (lambda f: lambda P: np.maximum(f(P), mouth_z(np.abs(P[:, 0])) - P[:, 2]))(pad), 0.07, head_w, "muzzle")  # nothing below the lips
		add("nose", ell((0, 3.115, 3.165), (0.15, 0.07, 0.085)), 0.025, const_w(Head=1), "nose")
		add("chin", ell((0, 2.8, 2.79), (0.265 * s1, 0.3, 0.14)), 0.05, head_w, "muzzle")
		for s, sx in SIDES.items():
			a, b = (sx * 0.38, 2.14, 3.48), (sx * 0.5, 2.12, 3.78)
			r = (0.185, 0.085, 0.195) if girl else (0.19, 0.1, 0.19)
			add("ear" + s, ell((sx * (0.42 if girl else 0.44), 2.17, 3.6), r, rot_y(sx * 26)), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		# The tail's tuft: a soft drop of hair.
		pts, _, _ = self.tail()
		m, e = pts[-5], pts[-1]
		d = unit(e - m)
		tip = e + d * 0.2 + np.array([0, 0, 0.06])
		add("tuft", lambda P: smin(sd_roundcone(P, m, e, 0.1, 0.2), sd_roundcone(P, e, tip, 0.2, 0.07), 0.05), 0.05, const_w(Tail4=1), "tuft")
		if self.MANE:
			add("mass", ell((0, 1.6, 2.86), (0.77, 0.62, 0.82), rot_x(28)), 0.1, mane_w, "mane", 0.05)
			add("bib", ell((0, 1.5, 2.34), (0.52, 0.42, 0.55), rot_x(-18)), 0.12, mane_w, "mane", 0.05)
			for i, (a, b, c, r1, r2, r3) in enumerate(self.locks()):
				add(f"lock{i}", lock_sdf(a, b, c, r1, r2, r3), 0.05, mane_w, "mane", 0.05)
		return out

	def uv_scale(self, c):
		c = c / self.K
		if c[1] > 2.6 and c[2] > 2.6:
			return 2.3
		return 1.8 if c[1] > 2.12 and c[2] > 2.5 and abs(c[0]) < 0.62 else 1.0

	# -- coat --
	COMMON = dict(nose=rgb(190, 112, 104), mouth=rgb(70, 42, 42), tongue=rgb(226, 118, 120), liner=rgb(62, 40, 34), inner=rgb(240, 208, 180),
		pale=rgb(253, 240, 214), iris=rgb(232, 164, 44))
	COATS = {
		"Golden": dict(COMMON, coat=rgb(236, 180, 98), back=rgb(222, 158, 76), mane=rgb(160, 94, 44), root=rgb(206, 134, 62), deep=rgb(112, 62, 34), ear=rgb(132, 82, 48), paw=rgb(248, 212, 150)),
		"White": dict(COMMON, coat=rgb(244, 230, 206), back=rgb(236, 216, 186), mane=rgb(232, 196, 134), root=rgb(246, 222, 172), deep=rgb(204, 162, 104), pale=rgb(255, 253, 248), ear=rgb(204, 182, 152),
			paw=rgb(255, 250, 242), nose=rgb(232, 154, 148), liner=rgb(104, 84, 78), inner=rgb(248, 214, 204), iris=rgb(84, 172, 228)),
		"Dark": dict(COMMON, coat=rgb(206, 160, 104), back=rgb(184, 138, 86), mane=rgb(62, 48, 48), root=rgb(112, 78, 58), deep=rgb(36, 29, 34), pale=rgb(240, 218, 184), ear=rgb(58, 44, 42),
			paw=rgb(222, 184, 132), nose=rgb(110, 72, 70), liner=rgb(44, 32, 32), iris=rgb(240, 184, 56)),
		"Red": dict(COMMON, coat=rgb(214, 122, 70), back=rgb(194, 98, 54), mane=rgb(126, 44, 34), root=rgb(174, 74, 44), deep=rgb(84, 28, 30), pale=rgb(252, 224, 190), ear=rgb(104, 44, 36),
			paw=rgb(234, 162, 110), iris=rgb(170, 194, 74)),
		"Lioness": dict(COMMON, coat=rgb(230, 186, 122), back=rgb(212, 162, 96), mane=rgb(120, 78, 50), root=rgb(190, 138, 82), deep=rgb(88, 56, 40), ear=rgb(120, 82, 56), paw=rgb(246, 216, 166),
			iris=rgb(240, 160, 36)),
	}

	def paint(self, P, N, region, variant):
		P = P / self.K
		C = self.COATS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		D = np.stack([p.sdf(P * self.K) for p in self.PARTS], 1) / self.K
		R = np.array([p.region for p in self.PARTS])

		def near(*names, w=0.03):  # 1 on these regions with a soft edge, 0 elsewhere
			m = np.isin(R, names)
			return smoothstep(w, -w, D[:, m].min(1) - D[:, ~m].min(1))
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		body = ~head & ~is_leg
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(2.1, 2.75, z) * smoothstep(0.0, 0.8, nz) * body)
		col = mix(col, C["back"], 0.55 * head * smoothstep(3.36, 3.6, z))
		# Pale belly, throat, inner legs, muzzle, chin and brows.
		pale = 0.9 * smoothstep(1.95, 1.62, z) * smoothstep(0.25, -0.45, nz) * body * (region != "tail") * (1 - near("leg", "paw", w=0.14))
		pale = np.maximum(pale, 0.65 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, smoothstep(2.75, 2.45, z) * smoothstep(1.2, 1.55, y) * smoothstep(0.42, 0.2, ax) * body)
		pale = np.maximum(pale, near("muzzle") * smoothstep(3.18, 3.08, z))
		pale = np.maximum(pale, 0.95 * head * smoothstep(2.96, 2.8, z))
		for sx in (-1, 1):
			pale = np.maximum(pale, 0.85 * soft((sx * 0.25, 2.7, 3.42), (0.13, 0.2, 0.09)) * (region == "head"))
			e = self.eyes["R" if sx > 0 else "L"]["c"] / self.K
			pale = np.maximum(pale, 0.7 * soft(e + np.array([sx * 0.02, 0, -0.17]), (0.17, 0.2, 0.08)) * (region == "head"))
		col = mix(col, C["pale"], pale)
		# The mane: light round the face, deep behind and below, a soft shadow between the locks.
		edge = near("mane", w=0.025) if self.MANE else np.zeros(len(P))
		mane = edge > 0
		if mane.any():
			Q = P[mane]
			L = D[mane][:, [p.name.startswith("lock") for p in self.PARTS]]
			J = np.argmin(L, 1)
			L = np.sort(L, 1)
			front = smoothstep(1.75, 2.25, Q[:, 1] + 0.12 * (Q[:, 2] - 3.0))
			c = mix(np.tile(C["mane"], (len(Q), 1)), C["root"], 0.95 * front)
			c = mix(c, C["deep"], 0.55 * smoothstep(1.75, 1.0, Q[:, 1]) + 0.35 * smoothstep(2.4, 1.7, Q[:, 2]) * (1 - front))
			c = c * (1 + 0.07 * np.sin(J * 2.1))[:, None]
			c = mix(c, C["deep"], 0.36 * smoothstep(0.045, 0.0, L[:, 1] - L[:, 0]))
			col[mane] = mix(col[mane], c, edge[mane])
		# The tuft, fading into the tail.
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
		tail = np.isin(region, ["tail", "tuft"])
		col = mix(col, C["mane"], tail * smoothstep(0.8, 0.88, s))
		col = mix(col, C["deep"], 0.6 * tail * smoothstep(0.9, 1.0, s))
		col = col * (0.93 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz))[:, None]
		# Ears: dark backs, soft pale inside.
		inside = smoothstep(0.1, 0.5, N[:, 1])
		rim = smoothstep(0.75, 1.0, _len((np.stack([ax, z], 1) - np.array([0.43, 3.6])) / 0.17))
		ec = mix(np.tile(C["ear"], (len(P), 1)), mix(np.tile(C["inner"], (len(P), 1)), C["coat"], rim), inside)
		col = np.where((region == "ear")[:, None], ec, col)
		# Nose with nostrils, the split under it, the lips, the mouth inside and the whisker dots.
		nose = near("nose", w=0.014) * smoothstep(2.99, 3.03, y)
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.45, soft((sx * 0.075, 3.17, 3.135), (0.03, 0.05, 0.026)) * nose)
		face = np.isin(region, ["muzzle", "head"])
		split = smoothstep(0.022, 0.009, ax) * smoothstep(2.94, 2.98, y) * (z < 3.12) * (z > MOUTH_Z)
		col = mix(col, C["mouth"], 0.85 * split * face)
		lips = smoothstep(0.014, 0.002, self.slot(P)) * smoothstep(2.66, 2.72, y)
		col = mix(col, C["mouth"], lips * face)
		tongue = (nz > 0.5) * (z < mouth_z(ax)) * smoothstep(0.02, 0.0, self.slot(P)) * smoothstep(0.16, 0.12, ax) * smoothstep(2.96, 2.88, y)
		col = mix(col, C["tongue"], tongue * face)
		for sx in (-1, 1):
			for dy, dz in ((0.0, 0.0), (-0.08, 0.05), (-0.09, -0.04)):
				p = self.march(np.array([sx * 0.1, 2.88 + dy, 3.02 + dz]) * self.K, (sx, 0.5, 0)) / self.K
				col = mix(col, C["mouth"], 0.8 * soft(p, (0.022, 0.022, 0.022)) * (region == "muzzle"))
		# Eye liner, with a short tear line.
		for e in self.eyes.values():
			c = e["c"] / self.K
			d = _len(P - c) / self.EYE["r"] * self.K
			col = mix(col, C["back"], smoothstep(1.2, 1.15, d) * head)  # the lids (1.08 and 1.13 radii out)
			col = mix(col, C["liner"], 0.9 * smoothstep(1.13, 1.17, d) * smoothstep(1.42, 1.24, d) * head)
			a, b = c + np.array([-e["sx"] * 0.1, 0.06, -0.06]), c + np.array([-e["sx"] * 0.13, 0.17, -0.16])
			t = seg_t(P, a, b)
			col = mix(col, C["liner"], 0.75 * smoothstep(0.045, 0.02, _len(P - (a + t[:, None] * (b - a)))) * (region == "head"))
		# Toes.
		paw = region == "paw"
		col = mix(col, C["paw"], 0.7 * paw * smoothstep(0.35, 0.15, z))
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 1):
				gap = smoothstep(0.018, 0.007, np.abs(ax - LEG_X - i * 0.0625)) * smoothstep(g + 0.2, g + 0.26, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.5, gap * paw * (z < 0.24))
		return col

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=26, ring=56)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z)) * k

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			# Chest up; looks to one side, holds, then sweeps slowly to the other. The tuft flicks now and then.
			# Every channel is 0 at frame 0: Startle starts from there.
			br = s(2)
			proud = 0.5 - 0.5 * c(0)
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * (1 - proud)
			look = spline(f, [(0, 0), (12, 13), (28, 14), (48, -11), (60, -11)], 72)
			late = spline(f, [(0, 0), (15, 12), (31, 14), (51, -11), (63, -9)], 72)
			b["Spine"] = (Rx(0.8 * br), None)
			b["Chest"] = (Rx(1.5 * proud + 0.7 * br), v(0, 0, 0.014 * br))
			b["Neck"] = (Rz(0.8 * late) @ Rx(3 * proud + 1.2 * br), None)
			b["Head"] = (Rz(1.1 * look) @ Ry(-0.18 * late) @ Rx(-1 * proud + 1.5 * lag(0.1)), None)
			ears(Rz(14 * pulse(t, 0.3, 0.05)) @ Rx(8 * pulse(t, 0.3, 0.05)), Rz(-14 * pulse(t, 0.74, 0.05)) @ Rx(8 * pulse(t, 0.74, 0.05)))
			flick = pulse(t, 0.5, 0.1) - 0.7 * pulse(t, 0.6, 0.09)
			tail(Rz(6 * s(1)), Rz(8 * lag(0.1)), Rz(11 * lag(0.2) + 10 * flick), Rz(12 * lag(0.3) + 26 * flick) @ Rx(6 * s(1)))
		elif clip == "Walk":
			# The weight drops onto each foreleg in turn: that shoulder rises, the other side sinks; the head stays level.
			roll = s(1, 0.12)
			b["Hips"] = (Rz(3.5 * s(1, 0.05)) @ Ry(4 * s(1)), v(0.03 * s(1), 0, -0.07 + 0.025 * s(2, 0.1)))
			b["Spine"] = (Rz(-3 * s(1, 0.05)) @ Ry(-1.5 * s(1)), None)
			b["Chest"] = (Rz(-4 * s(1, 0.1)) @ Ry(-6.5 * roll) @ Rx(0.5), v(-0.045 * roll, 0, 0.032 * s(2, 0.35)))
			b["Neck"] = (Rz(3 * s(1, 0.1)) @ Ry(3 * roll) @ Rx(-9 + 2 * s(2, 0.1)), None)
			b["Head"] = (Rz(1.5 * s(1, 0.1)) @ Ry(2.5 * roll) @ Rx(8 - 2 * s(2, 0.12)), None)
			ears(Rx(4 * s(2, 0.3)))
			tail(Rz(7 * s(1, 0.4)) @ Rx(3), Rz(9 * s(1, 0.28)), Rz(12 * s(1, 0.16)), Rz(16 * s(1, 0.04)) @ Rx(-6))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.3 if fast else 1.0
			# Hind feet land under the belly, the heavy forehand is thrown up and drops onto the forelegs.
			b["Hips"] = (Rx(A * 8 * c(0.28)), v(0, 0, -0.13 + 0.12 * A * math.cos(TAU * 2 * (t - 0.4))))
			b["Spine"] = (Rx(A * -8 * c(0.02)) @ Rz(1.5 * s(1)), None)
			b["Chest"] = (Rx(A * -6 * c(0.0) + 1) @ Ry(2.5 * s(1, 0.1)), v(0, 0, 0.05 * A * c(0.25)))
			b["Neck"] = (Rx((-14 if fast else -6) + A * 7 * c(0.1)), None)
			b["Head"] = (Rx((13 if fast else 6) + A * 4 * c(0.2)), None)
			b["Jaw"] = (Rx(-12 - 5 * c(0.3) if fast else -5 - 3 * c(0.3)), None)
			ears(Rx(50 + 6 * s(2)) if fast else Rx(16 + 8 * c(0.4)))
			lift = -24 if fast else -14
			tail(Rx(lift - 9 * c(0.3)), Rx(-12 - 10 * c(0.42)), Rx(-6 - 12 * c(0.55)), Rx(16 - 18 * c(0.7)))
		elif clip == "Graze":
			# Low on the forelegs: three slow sniffs along the ground, then steady lapping.
			lap = s(8) * (0.35 + 0.65 * smoothstep(0.3, 0.4, t) * smoothstep(1.0, 0.92, t))
			sniff = pulse(t, 0.08, 0.05) + pulse(t, 0.18, 0.05) + pulse(t, 0.28, 0.05)
			b["Hips"] = (Rx(-5), v(0, 0, -0.08))
			b["Spine"] = (Rx(-6 + 0.6 * s(2)), None)
			b["Chest"] = (Rx(-11 + 0.6 * s(2)), v(0, 0, -0.27))
			b["Neck"] = (Rz(10 * s(1)) @ Rx(-45 + 1.5 * s(2)), v(0, 0.1, -0.06))
			b["Head"] = (Rz(5 * s(1, 0.12)) @ Rx(20 + 3 * lap + 5 * sniff), v(0, 0.05, 0))
			b["Jaw"] = (Rx(-4 - 7 * max(0.0, lap)), None)
			ears(Rx(-4 - 16 * pulse(t, 0.42, 0.05)), Rx(-4 - 16 * pulse(t, 0.8, 0.05)))
			tail(Rz(6 * s(1)), Rz(8 * s(1, -0.1)), Rz(12 * s(1, -0.2)), Rz(18 * s(2, -0.3)) @ Rx(-6))
		elif clip == "Startle":
			# Flinch and crouch, a heavy hop, land wide, then the roar with the whole forehand behind it.
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.18), (6, -0.28), (8, -0.06), (10.5, 0.46), (12, 0.52), (14, 0.28), (16, -0.08), (18, -0.24), (22, -0.12), (31, -0.1), (36, 0))
			roar = q((0, 0), (15, 0), (19, 0.8), (22, 1), (29, 0.95), (33, 0.25), (36, 0))
			shake = roar * math.sin(TAU * f / 4.5)
			b["Hips"] = (Rx(q((0, 0), (5, -4), (9, 9), (13, 3), (18, -3), (24, 4), (30, 4), (36, 0))), v(0, q((0, 0), (6, -0.12), (13, -0.05), (20, 0.06), (30, 0.05), (36, 0)), rise))
			b["Spine"] = (Rx(q((0, 0), (6, 4), (10, 4), (14, -6), (18, -5), (23, 3), (30, 3), (36, 0))), None)
			b["Chest"] = (Ry(1.6 * shake) @ Rx(q((0, 0), (6, 4), (10, 5), (14, -5), (18, -8), (23, 5), (30, 5), (36, 0))), v(0, 0.05 * roar, 0))
			b["Neck"] = (Rz(2 * shake) @ Rx(q((0, 0), (4, 14), (8, 10), (13, 2), (17, -16), (22, -5), (29, -7), (36, 0))), v(0, 0.14 * roar, 0.02 * roar))
			b["Head"] = (Rz(3 * shake) @ Ry(5 * roar * math.sin(TAU * f / 4.5 + 0.8)) @ Rx(q((0, 0), (4, -10), (9, 2), (14, 4), (17, -4), (22, 19), (29, 17), (33, 3), (36, 0))), v(0, 0.08 * roar, 0))
			b["Jaw"] = (Rx(q((0, 0), (5, -4), (11, -14), (16, -8), (21, -42), (25, -39), (29, -42), (33, -10), (36, 0))), None)
			ears(Rx(q((0, 0), (3, 30), (8, 42), (15, 20), (22, 40), (30, 34), (36, 0))))
			puff = q((0, 0), (5, 6), (11, 30), (17, 12), (23, 26), (30, 18), (36, 0))
			tail(Rx(-1.2 * puff), Rx(-0.8 * puff), Rx(-0.3 * puff) @ Rz(8 * shake), Rx(0.4 * puff) @ Rz(16 * shake))
		elif clip == "Struggle":
			# Rears and swats with each paw, throwing its weight back against the rope twice a loop.
			pull = 0.5 + 0.5 * s(2, 0.05)
			up = 19 + 11 * pull
			tw = 8 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.62), v(0.04 * s(1), -0.04 - 0.2 * pull, -0.16 + 0.07 * pull))
			b["Spine"] = (Rz(-tw) @ Ry(5 * s(1, 0.1)) @ Rx(up * 0.28), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(8 * s(1, 0.15)) @ Rx(up * 0.14), None)
			b["Neck"] = (Rz(16 * s(1, 0.35)) @ Rx(-20 + 16 * pull), None)
			b["Head"] = (Rz(15 * s(1, 0.25)) @ Ry(-13 * s(1, 0.25)) @ Rx(-8 + 15 * s(2, -0.07)), None)
			b["Jaw"] = (Rx(-20 - 12 * pull), None)
			ears(Rx(44 + 8 * s(2)))
			tail(Rz(18 * s(2)) @ Rx(-12), Rz(20 * s(2, -0.12)), Rz(24 * s(2, -0.24)), Rz(30 * s(2, -0.36)))
		elif clip == "Exhausted":
			# Big open-mouthed breaths that lift the whole ribcage; the head and tail just hang.
			br = s(4) + 0.2 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(2.5 * sway) @ Rx(1), v(0.03 * sway, 0, -0.2 + 0.016 * br))
			b["Spine"] = (Rx(-3 + 1.8 * br), v(0, 0, 0.028 * br))
			b["Chest"] = (Ry(-1 * sway) @ Rx(-4 + 1.6 * br), v(0, 0, -0.12 + 0.034 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-38 + 3.5 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(20 + 3.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-26 - 6 * s(4, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-16), Rx(20 + 3 * br) @ Ry(16))
			tail(Rx(17 + 1.5 * sway), Rx(4), Rz(4 * sway) @ Rx(3), Rz(6 * s(1, -0.1)) @ Rx(4))
		# The model's lips are cut a little apart: the jaw closes them unless the clip opens it.
		jaw = b["Jaw"][0].to_euler().x if "Jaw" in b else 0.0
		b["Jaw"] = (Rx(math.degrees(jaw) + 5 * smoothstep(-14, 0, math.degrees(jaw))), None)
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		k = self.K
		front = leg["front"]
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle":
			q = lambda *p: spline(f, p)
			air = q((0, 0), (7, 0), (11, 1), (13, 1), (16, 0), (36, 0))
			return self.air_follow(P, leg, dy=(0.14 if front else -0.08) * air * k, dz=0.05 * air * k, pitch=-34 if front else -26, blend=0.2 * k)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (t + (0.1 if key == "FL" else 0.6)))  # one heavy swat of each paw a loop
			return self.air_follow(P, leg, dy=(0.05 + 0.7 * w) * k, dz=(0.4 + 0.6 * w) * k, dx=-side * 0.16 * w * k, pitch=-34 + 66 * w, blend=0.05 * k)
		return None


	# -- pictures --
	def load(self, path, loc, yaw):
		if yaw == -52:  # the line-up: turned to show their faces
			yaw, loc = -122, (loc[0] - 0.8, loc[1], loc[2])
		return super().load(path, loc, yaw)

	def sheet(self, shots, w, h, cols, out, poser):
		def fresh(clip, f):  # Squint only keys the lids: clear the last clip's pose first
			for ob in bpy.data.objects:
				if ob.type == "ARMATURE":
					for pb in ob.pose.bones:
						pb.matrix_basis = Matrix.Identity(4)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, fresh)


class Lioness(Lion):
	VARIANTS = ["Lioness"]
	CLIP_FILES = False
	MANE = False
	TRIS = 3300
	SIZE = ((1.4, 2.2), (8.6, 9.4), (4.4, 4.8))


def main():
	args = sys.argv[1:]
	if "--draft" in args:
		names = args[args.index("--variant") + 1].split(",") if "--variant" in args else []
		os.makedirs("/tmp/z6/Lion", exist_ok=True)
		(Lioness if names == ["Lioness"] else Lion)(1.5).draft(args)
		return
	if "--preview-only" not in args:
		for cls in (Lion, Lioness):
			a = cls()
			a.build(a.VARIANTS, Z.OUT_TEX)
			fields = a.luau()
			a.verify(a.export_all())
			if cls is Lion:
				print("\nAnimals.SPECIES.Lion:\n\t" + "\n\t".join(fields))
			else:
				print("\nAnimals.VARIANT_NECKS.Lion_Lioness (her eyes are the lion's):\n\t" + "\n\t".join(x for x in fields if x.startswith(("neck", "eyes"))))
	if "--preview" in args or "--preview-only" in args:
		a = Lion()
		a.VARIANTS = Lion.VARIANTS + Lioness.VARIANTS  # she stands in the line-up too
		a.previews()


if __name__ == "__main__":
	main()
