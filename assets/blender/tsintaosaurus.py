"""Farmerville tsintaosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/tsintaosaurus.py --preview     # options in zone6_common.py and dino_common.py

A big crested duck-bill that walks on all fours: a long horse-like head with a broad down-turned bill, and a crest that climbs
from the top of the snout, steep in front of the eyes, narrow in its shaft and widening to a rounded lobe (the reconstruction
of Prieto-Marquez & Wagner 2013, not the old thin rod). A strong neck in a gentle S, a high ridge over shoulders and hips, a
deep level tail, heavy hind legs with three hoofed toes, slimmer forelegs whose fingers are bound in a mitten.
Bill, face and crest are lofts (Trunk) in head coordinates; the crest is skin of the Head bone alone.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from dino_common import (SIDES, Dino, Trunk, _len, bands, cone, const_w, ell, fbm, four_legs, main, mix, noise3, rgb,  # noqa: E402
	rot_x, smoothstep)
from golden_city_common import SealedMouth  # noqa: E402
from kentrosaurus import Kentrosaurus  # noqa: E402

L = 2.5  # length of the skull; everything on the head is in shares of it
AT, TILT = (7.0, 7.62), 30.0


def scaled(rows):
	"""Stations (a, b, half width, up, down, squareness) in studs."""
	return [tuple(v * L for v in r[:5]) + tuple(r[5:]) for r in rows]


def head_point(a, b, x=0.0):
	t = math.radians(TILT)
	return (x, AT[0] + L * (a * math.cos(t) + b * math.sin(t)), AT[1] + L * (b * math.cos(t) - a * math.sin(t)))


class Loft(Trunk):
	"""A Trunk that finds the nearest place on its line with a search tree and only measures roughly far away from itself:
	the same shape, many times faster, which four of them in one body need."""

	def __init__(self, stations, n=48):
		super().__init__(stations, n)
		self.tree = cKDTree(self.C)
		m = self.R[:, :3].max() + 0.02
		self.box = np.array([self.R[:, 0].max(), *(np.ptp(self.C, axis=0) / 2 + m)]), np.array([0, *(self.C.max(0) + self.C.min(0)) / 2])

	def coords(self, P):
		q = P[:, 1:]
		near = self.tree.query(q)[1]
		best, s, c = np.full(len(q), 1e9), np.zeros(len(q)), np.zeros((len(q), 2))
		for k in (-1, 0):
			i = np.clip(near + k, 0, len(self.C) - 2)
			a, d = self.C[i], self.C[i + 1] - self.C[i]
			t = np.clip(((q - a) * d).sum(1) / (d * d).sum(1), 0, 1)
			p = a + t[:, None] * d
			dist = ((q - p) ** 2).sum(1)
			m = dist < best
			best[m], c[m], s[m] = dist[m], p[m], (self.L[i] + t * (self.L[i + 1] - self.L[i]))[m]
		T = np.stack([np.interp(s, self.L, self.T[:, k]) for k in (0, 1)], 1)
		T /= _len(T)[:, None]
		e = q - c
		v, over = e[:, 1] * T[:, 0] - e[:, 0] * T[:, 1], np.abs((e * T).sum(1))
		return s, v, np.where((s <= 0) | (s >= self.L[-1]), over, 0), self.radii(s)

	def __call__(self, P):
		half, mid = self.box
		d = _len(np.maximum(np.abs(P - mid) - half, 0))
		near = d < 0.7
		d[near] = super().__call__(P[near])
		return d


# The upper head from the back of the skull to the tip of the bill, the lower jaw, and the crest from the snout up.
SNOUT = Loft(scaled([(-0.04, -0.03, 0.075, 0.08, 0.09), (0.05, 0.005, 0.115, 0.125, 0.12), (0.17, 0.03, 0.142, 0.165, 0.13), (0.32, 0.045, 0.145, 0.165, 0.12),
	(0.46, 0.065, 0.115, 0.14, 0.09, 2.2), (0.59, 0.075, 0.088, 0.11, 0.07, 2.2), (0.69, 0.066, 0.09, 0.09, 0.07, 2.2), (0.78, 0.047, 0.12, 0.075, 0.07, 2.3),
	(0.865, 0.02, 0.154, 0.055, 0.064, 2.6), (0.935, -0.01, 0.176, 0.04, 0.055, 3.0), (0.99, -0.036, 0.176, 0.03, 0.045, 3.2), (1.014, -0.05, 0.158, 0.024, 0.036, 3.0), (1.028, -0.058, 0.1, 0.014, 0.022, 2.4)]))
JAW = Loft(scaled([(0.1, -0.09, 0.075, 0.08, 0.07), (0.2, -0.095, 0.118, 0.12, 0.112), (0.34, -0.08, 0.125, 0.1, 0.115), (0.48, -0.045, 0.102, 0.07, 0.095, 2.2),
	(0.64, -0.01, 0.074, 0.05, 0.075, 2.2), (0.77, -0.02, 0.092, 0.04, 0.055, 2.3), (0.87, -0.052, 0.134, 0.034, 0.048, 2.5), (0.95, -0.084, 0.14, 0.03, 0.042, 2.8), (0.985, -0.1, 0.122, 0.024, 0.032, 2.6), (0.998, -0.106, 0.08, 0.014, 0.018, 2.2)]))
# up is the crest's back edge, down its front one
CREST = Loft(scaled([(0.72, 0.085, 0.045, 0.02, 0.05), (0.55, 0.16, 0.062, 0.07, 0.07), (0.38, 0.27, 0.068, 0.1, 0.09), (0.25, 0.38, 0.066, 0.1, 0.105), (0.14, 0.475, 0.08, 0.135, 0.135),
	(0.035, 0.565, 0.112, 0.185, 0.18), (-0.04, 0.638, 0.115, 0.195, 0.19), (-0.1, 0.7, 0.098, 0.165, 0.165), (-0.145, 0.748, 0.066, 0.11, 0.11), (-0.168, 0.773, 0.03, 0.045, 0.045)]))

TOES_B = [(-33, 0.62), (0, 0.76), (33, 0.62)]  # degrees outwards, length
TOES_F = [(-20, 0.24), (0, 0.29), (20, 0.24)]


class Tsintaosaurus(SealedMouth, Dino):
	SPECIES = "Tsintaosaurus"
	VARIANTS = ["Cream", "Rose", "Jade", "Brown"]
	BIPED = False
	SPINE = [(-9.5, 5.0, 0.06, 0.07, 0.07), (-7.6, 4.95, 0.18, 0.27, 0.27), (-5.6, 4.95, 0.36, 0.52, 0.57), (-3.8, 4.95, 0.6, 0.8, 0.98),
		(-2.2, 5.0, 0.92, 1.05, 1.38), (-0.7, 4.98, 1.24, 1.22, 1.92), (0.9, 4.78, 1.4, 1.32, 2.14), (2.4, 4.58, 1.32, 1.38, 1.86),
		(3.7, 4.55, 1.05, 1.27, 1.5), (4.75, 4.85, 0.78, 0.85, 1.08), (5.55, 5.45, 0.64, 0.67, 0.82), (6.15, 6.2, 0.55, 0.58, 0.65),
		(6.65, 6.95, 0.47, 0.5, 0.52), (7.15, 7.5, 0.34, 0.33, 0.36)]
	# The ridge of tall spines along the back
	RIDGE = Loft([(-8.4, 5.02, 0.04, 0.05, 0.12), (-6.0, 5.22, 0.08, 0.24, 0.35), (-3.6, 5.55, 0.13, 0.32, 0.6), (-1.6, 5.85, 0.2, 0.42, 0.8), (0.2, 5.8, 0.24, 0.5, 0.9), (2.0, 5.65, 0.22, 0.44, 0.8),
		(3.6, 5.5, 0.16, 0.36, 0.6), (4.7, 5.5, 0.06, 0.1, 0.3)])
	TAIL_CUTS, FORE_CUTS = (4.4, 3.5, 2.6, 1.7, 0.8), (6.0, 7.2, 8.6, 9.6, 10.6, 12.1)
	RIBS = (5.8, 8.0)
	HIND = dict(x=0.92, top=(-0.6, 4.55), knee=(0.25, 2.85), ankle=(-0.78, 1.34), ball=(-0.35, 0.36), ground=0.0, toe=0.45, soft=(0.34, 0.24, 0.15, 0.11))
	FRONT = dict(x=0.8, blade=(3.35, 5.0), top=(4.3, 3.65), joint=(3.25, 2.22), foot=(3.88, 0.58), ground=4.04, toe=0.14, soft=(0.32, 0.22, 0.12, 0.08))
	HEAD_AT, TILT, HEAD_LONG = AT, TILT, L
	LIP = [(a * L, b * L) for a, b in ((0.47, -0.004), (0.58, 0.02), (0.69, 0.014), (0.79, -0.012), (0.89, -0.042), (0.97, -0.067), (1.06, -0.084))]
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET, GAPE = (0.2 * L, -0.13 * L), (0.09, 0.08), 0.2, 17
	NOSTRILS = (0.27, 0.745 * L, 0.082 * L, 0.21, 0.036, -18)
	PUPIL, IRIS = 32, 58  # dark, with a wide round pupil
	EYE = dict(r=0.132, sink=0.5, origin=head_point(0.25, 0.118, 0.02), aim=(1, 0.05, 0.1), gaze=(0.9, 0.42, 0.02))
	EYE_UV = (4.6, 3.2)
	HEAD_LOOK = (0, 0.25, 0.1, 4.4)
	NECK = dict(at=(0, 5.75, 5.7), axis=(0, 0.66, 0.75), reach=1.7)
	VOXEL = 0.046
	LO, HI = (-2.1, -9.8, -0.1), (2.1, 9.7, 9.9)
	SIZE = ((2.6, 3.8), (18.2, 19.8), (9.1, 9.9))
	TOE, HEEL, SOLE = 0.6, -0.4, 0.8
	SCALE = 0.05
	TRIS = 5850
	FACE_DETAIL = 0.24
	GAIT = four_legs(4.4, walk=(34, 0.66, 0.58, 0.075), run=(19, 0.46, 0.66, 0.12), flee=(15, 0.4, 0.72, 0.13), track=0.012)
	FOLDS = [
		([(6.95, 6.9), (6.85, 6.6), (6.95, 6.3)], 0.03, 0.05, -1),  # throat
		([(5.6, 5.9), (5.65, 5.4), (5.9, 5.0)], 0.04, 0.07, -1),  # neck
		([(4.75, 5.4), (4.75, 4.9), (4.95, 4.4)], 0.05, 0.09, -1),  # foot of the neck
		([(2.95, 5.2), (2.8, 4.5), (2.85, 3.9), (3.1, 3.3)], 0.06, 0.09, 1),  # behind the shoulder
		([(3.75, 2.5), (3.4, 2.32), (3.02, 2.5)], 0.035, 0.06, -1),  # elbow
		([(1.0, 4.9), (1.05, 4.2), (0.95, 3.6), (0.7, 3.1)], 0.08, 0.11, -1),  # in front of the thigh
		([(-0.4, 2.7), (0.15, 2.52), (0.65, 2.57)], 0.03, 0.07, 1),  # knee
		([(-1.1, 1.75), (-0.68, 1.67), (-0.28, 1.85)], 0.03, 0.05, 1),  # ankle
		([(-2.0, 5.0), (-2.1, 4.4), (-1.95, 3.9)], 0.04, 0.09, 1),  # root of the tail
	]
	M = dict(look=14, breath=0.6, tail=4,
		walk=dict(bob=0.014, roll=2.2, yaw=3, sway=0.025, pump=2.2, tail=4),
		run=dict(bob=0.026, roll=2, yaw=3, pitch=-1, neck=-8, pump=2.6, tail=4, lift=-2),
		flee=dict(bob=0.032, roll=2, yaw=3.5, pitch=-2, neck=-14, pump=3, tail=5, lift=-3, jaw=-6),
		graze=dict(hips=-4, chest=-9, neck=-96, head=26, crouch=0.02, bow=0.05, bites=3, up=0.08),
		startle=dict(jump=0.13, crouch=0.07, pitch=5, neck=6, jaw=0.75),
		struggle=dict(back=0.04, crouch=0.05, pitch=3, thrash=12, step=0.12, tail=7),
		exhausted=dict(crouch=0.035, bow=0.02, pitch=-2, neck=-36, head=16, jaw=0.45, heave=0.035))
	COATS = {
		"Cream": dict(style="bands", hide=rgb(212, 184, 138), back=rgb(196, 160, 104), belly=rgb(218, 200, 164), band=rgb(176, 122, 52), dark=rgb(120, 90, 58), soft=0.3, crest=rgb(196, 138, 56), mark=rgb(220, 200, 162),
			beak=rgb(104, 82, 60), lid=rgb(206, 170, 116), iris=rgb(102, 55, 25), claw=rgb(112, 92, 70), emboss=0.3),
		"Rose": dict(style="streaks", hide=rgb(202, 132, 106), back=rgb(152, 84, 68), belly=rgb(234, 200, 166), band=rgb(108, 52, 44), dark=rgb(66, 34, 30), crest=rgb(178, 74, 62), mark=rgb(232, 196, 170),
			beak=rgb(80, 60, 58), lid=rgb(202, 146, 130), iris=rgb(119, 67, 33), claw=rgb(88, 68, 64), emboss=0.38),
		"Jade": dict(style="bands", hide=rgb(130, 152, 100), back=rgb(88, 114, 70), belly=rgb(214, 208, 154), band=rgb(48, 74, 48), dark=rgb(32, 46, 32), crest=rgb(72, 124, 78), mark=rgb(204, 188, 124),
			beak=rgb(66, 68, 58), lid=rgb(158, 174, 122), iris=rgb(126, 76, 36), claw=rgb(72, 72, 62), emboss=0.42),
		"Brown": dict(style="streaks", hide=rgb(138, 100, 68), back=rgb(80, 56, 40), belly=rgb(208, 176, 134), band=rgb(54, 36, 28), dark=rgb(40, 28, 22), crest=rgb(150, 72, 40), mark=rgb(212, 164, 104),
			beak=rgb(56, 46, 40), lid=rgb(166, 126, 88), iris=rgb(129, 74, 33), claw=rgb(72, 58, 48), emboss=0.5),
	}
	hoof = Kentrosaurus.hoof

	# -- anatomy --
	def loft(self, trunk):
		"""A Trunk of head coordinates as a shape in the world."""
		def f(P):
			a, b = self.head_ab(P)
			return trunk(np.stack([P[:, 0], a, b], 1))
		return f

	def parts(self):
		"""Trunk and thighs share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		self.trunk = Loft(self.SPINE, 100)
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.2, "ridge": 0.2, "thighL": 0.3, "thighR": 0.3, "hamL": 0.28, "hamR": 0.28}.get(p.name, p.tau)
		return out

	def shape(self):
		self.add("ridge", lambda P: self.RIDGE(P) + 0.7 * smoothstep(-4.0, -8.0, P[:, 1]), 0.55, self.axis_w, "torso")
		self.hind_leg((1.25, 0.64), 0.54, (0.52, 0.31), (0.33, 0.31), flat=0.86, k=0.3, lean=0.12)
		self.front_leg((0.66, 0.6), (0.6, 0.35), (0.34, 0.175), flat=0.72, k=0.42)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("ham" + s, ell((sx * 0.6, -1.35, 4.1), (0.5, 1.15, 0.85), rot_x(14)), 0.5, w, "torso")  # the big tail muscle
			self.add("kneecap" + s, ell((x, 0.27, 2.83), (0.38, 0.38, 0.52), rot_x(-15)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.85, 1.38), (0.25, 0.27, 0.32)), 0.15, w, "leg")
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * self.FRONT["x"]
			self.add("elbow" + s, ell((x + sx * 0.03, 3.1, 2.34), (0.24, 0.25, 0.36), rot_x(30)), 0.25, w, "leg")
			self.add("wrist" + s, ell((x, 3.76, 0.9), (0.23, 0.25, 0.19)), 0.09, w, "leg")
			self.add("hand" + s, cone((x, 3.8, 0.8), (x, 4.0, 0.26), 0.2, 0.225), 0.07, w, "foot")
			self.add("little" + s, cone((x + sx * 0.13, 3.7, 0.82), (x + sx * 0.2, 3.74, 0.4), 0.1, 0.08), 0.07, w, "foot", 0.02)  # the free little finger
			self.add("breast" + s, ell((sx * 0.4, 4.15, 3.85), (0.55, 0.85, 0.85)), 0.8, self.axis_w, "torso")
		self.toes("B", TOES_B, (0.3, 0.245), k=0.05, pad=(0.4, 0.42, 0.34))
		self.toes("F", TOES_F, (0.2, 0.17), k=0.1, pad=(0.25, 0.25, 0.24))
		self.add("nape", cone((0, 6.35, 6.75), head_point(0.06, 0.015), 0.5, 0.115 * L), 0.3, self.axis_w, "torso")
		self.add("snout", self.loft(SNOUT), 0.32, self.head_w, "head")
		self.head("brow", (0.09 * L, 0.26 * L, 0.198 * L), (0.045 * L, 0.1 * L, 0.024 * L), 0.12, rot=-8, pair=True)
		self.head("cheek", (0.1 * L, 0.3 * L, -0.025 * L), (0.058 * L, 0.13 * L, 0.08 * L), 0.14, pair=True)
		self.add("jaw", self.loft(JAW), 0.05, self.head_w, "jaw")
		self.add("crest", self.loft(CREST), 0.16, const_w(Head=1), "frill", 0.03)

	def extras(self):
		self.tongue(0.6 * L, 0.88 * L, 0.05 * L)
		for fb, F, toes, r in (("B", self.HIND, TOES_B, 0.25), ("F", self.FRONT, TOES_F, 0.165)):
			for s, sx in SIDES.items():
				for i, (deg, long) in enumerate(toes):
					q = math.radians(sx * deg)
					d = np.array([math.sin(q), math.cos(q), 0.0])
					self.hoof(f"hoof{fb}{s}{i}", np.array([sx * F["x"], F["ball" if fb == "B" else "foot"][0], 0]) + d * (long + 0.2 * r), d, r, f"Leg{fb}{s}_Hoof")

	def crest_sv(self, P):
		"""(share of the way up the crest, place across it: 1 back edge, -1 front edge, how far outside it in studs)."""
		def f():
			a, b = self.head_ab(P)
			Q = np.stack([P[:, 0], a, b], 1)
			s, v, _, R = CREST.coords(Q)
			return s / CREST.L[-1], v / np.maximum(np.where(v > 0, R[:, 1], R[:, 2]), 0.02), CREST(Q)
		return self.once("crest_sv", P, f)

	def body_mesh(self):
		"""The base's, but no triangle may lie folded over its neighbour, as thinning out can leave one: its corners move to the
		middle of the points round them, back onto the surface, until all of them face outwards."""
		ob = super().body_mesh()
		me = ob.data
		body = self.kind == 0

		def slope(P, e=0.02):
			d = np.eye(3) * e
			return np.stack([self.sdf(P + d[k]) - self.sdf(P - d[k]) for k in range(3)], 1) / (2 * e)
		bm = bmesh.new()
		bm.from_mesh(me)
		old = bm.verts.layers.int.new("old")
		for v in bm.verts:
			v[old] = v.index
		first = None
		for turn in range(24):
			bm.verts.ensure_lookup_table()
			faces = [f for f in bm.faces if all(body[v[old]] for v in f.verts)]
			C, n = (np.array([getattr(f, k)()[:] if k[0] == "c" else f.normal[:] for f in faces]) for k in ("calc_center_median", "normal"))
			g = slope(C)
			over = ((n * g).sum(1) < 0.15 * _len(g)) & (C[:, 1] > -8.6)  # not the thin tip of the tail, which would shrink
			first = over.sum() if first is None else first
			if not over.any():
				break
			bad = [f for f, o in zip(faces, over) if o]
			idx = sorted({v.index for f in bad for v in f.verts})
			if turn % 4 == 3:  # moving alone does not undo it: the triangle's short side closes up
				for f in bad:
					if f.is_valid:
						bmesh.ops.collapse(bm, edges=[min(f.edges, key=lambda e: e.calc_length())])
				bm.verts.index_update()
				bm.normal_update()
				continue
			vs = [bm.verts[i] for i in idx]
			new = np.array([0.5 * np.array(v.co) + 0.5 * np.mean([e.other_vert(v).co[:] for e in v.link_edges], 0) for v in vs])
			for _ in range(3):
				q = slope(new)
				new = new - np.clip(self.sdf(new), -0.05, 0.05)[:, None] * q / np.maximum(_len(q), 0.5)[:, None]
			for v, p in zip(vs, new):
				v.co = (0 if abs(v.co.x) < 1e-4 else p[0], p[1], max(p[2], 0))
			bm.normal_update()
		print(f"mesh: {first} triangles lay folded over, {over.sum()} still do", C[over].round(2).tolist()[:12], flush=True)
		keep = [v[old] for v in bm.verts]
		self.kind, self.side = self.kind[keep], self.side[keep]
		bm.verts.layers.int.remove(old)
		bm.to_mesh(me)
		bm.free()
		me.update()
		return ob

	def detail(self, P):
		"""Bill, crest, neck and feet keep more of their triangles."""
		k = super().detail(P)
		a, b = self.head_ab(P)
		k = np.where((b > 0.3 * L) & (a < 0.6 * L) & (a > -0.5 * L), np.minimum(k, 0.38), k)
		k = np.minimum(k, 1 - 0.5 * smoothstep(4.4, 5.2, P[:, 1]) * smoothstep(4.0, 4.6, P[:, 2]))
		return np.minimum(k, 0.45 + 0.55 * smoothstep(0.5, 1.0, P[:, 2]))

	def uv_scale(self, c):
		a, b = self.head_ab(c[None])
		return 1.6 if b[0] > 0.3 * L and -0.5 * L < a[0] < 0.6 * L else super().uv_scale(c)

	def nostril(self, P):
		"""On the sides of the snout, not across it."""
		return np.hypot(super().nostril(P), np.maximum(0, 0.09 - np.abs(P[:, 0])) / 0.02)

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""As in zone6_common.py, but measured from where P is: the middle of a large triangle lies a little under the exact
		surface, and would come out as a dark spot."""
		at, o = self.sdf(P), 0
		for d in reach:
			o = o + np.clip(1 - (self.sdf(P + N * d) - at) / d, 0, 1) / len(reach)
		return o

	# -- paint --
	def horn(self, P, region):
		"""1 on the horn of the bill."""
		a, b = self.head_ab(P)
		return smoothstep(0.835, 0.865, a / L + 0.3 * (b / L + 0.03) + 0.03 * (noise3(P * 5 + 9) - 0.5)) * np.isin(region, ["head", "jaw", "frill"]) * self.in_face(P)

	def smooth_skin(self, P, region):
		return 1 - self.horn(P, region)

	def hide(self, P, N, region, C, col):
		self.EMBOSS = C["emboss"]
		out = super().hide(P, N, region, C, col)
		return mix(out, col, C.get("soft", 0.0))  # on the pale hide the seams between scales would look like dirt

	def limbs(self, P):
		"""How much a point belongs to a leg, 0..1, without a border on the shoulder or the thigh."""
		def f():
			d = [np.min([p.sdf(P) for p in self.PARTS if (p.region in ("leg", "foot")) == leg], 0) for leg in (True, False)]
			return smoothstep(-0.15, 0.5, d[1] - d[0]) * smoothstep(4.6, 2.9, P[:, 2])
		return self.once("limbs", P, f)

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		u = s * self.trunk.L[-1]
		a, b = (v / L for v in self.head_ab(P))
		limb = self.limbs(P)
		head = np.isin(region, ["head", "jaw", "frill"])
		wob = self.once("wob", P, lambda: fbm(P, 0.85, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.1, 3, 2) - 0.5)
		slow = self.once("slow", P, lambda: fbm(P, 0.6, 2, 5) - 0.5)
		# Trunk and legs share one ground colour and pass over into each other: darker above, pale below, soft clouds.
		inner = smoothstep(0.3, -0.9, N[:, 0] * np.sign(P[:, 0]))
		up = (1 - limb) * smoothstep(0.0, 0.9, h + 0.8 * wob + 0.3 * wild) + limb * 0.3
		low = (1 - limb) * smoothstep(-0.2, -0.9, h + 0.6 * wob + 0.25 * wild) + limb * 0.5 * inner
		col = mix(mix(np.tile(C["hide"], (len(P), 1)), C["back"], up), C["belly"], low)
		col = col * (1 + 0.24 * wob + 0.18 * wild)[:, None]
		body = (1 - limb) * smoothstep(0.12, -0.12, a)
		if C["style"] == "bands":  # broad soft bands over the back that run out down the flanks
			w = bands(u + 0.9 * slow + 0.2 * wild + 0.25 * h, 1.75, 0.4, 0.34) * smoothstep(-0.65, 0.35, h + 0.5 * wob)
			col = mix(col, C["band"], 0.72 * w * body)
		else:  # long streaks from the shoulder over the flank to the tail, as in life drawings
			w = bands(h + 0.55 * slow + 0.12 * wild + 0.08 * u, 0.62, 0.36, 0.34) * smoothstep(-0.7, -0.3, h) * smoothstep(0.95, 0.6, h)
			w = w * smoothstep(3.0, 6.0, u) * smoothstep(17.0, 14.5, u) * (0.6 + 0.8 * smoothstep(-0.2, 0.15, wob))
			col = mix(col, C["band"], 0.62 * w * body)
			col = mix(col, C["band"], 0.45 * smoothstep(0.7, 1.05, h + 0.3 * wob) * body)
		col = mix(col, C["band"], 0.5 * limb * bands(P[:, 2] + 0.6 * slow + 0.1 * wild, 0.85, 0.36, 0.36) * smoothstep(0.4, 0.8, P[:, 2]) * smoothstep(3.4, 2.4, P[:, 2]))
		col = mix(col, C["back"] * 0.8, 0.4 * limb * smoothstep(0.7, 0.2, P[:, 2]))
		# The face: darker over brow and bridge, pale cheek and throat, one soft streak from the eye towards the bill.
		f = np.tile(C["hide"], (len(P), 1)) * (1 + 0.24 * wob + 0.2 * wild)[:, None]
		f = mix(f, C["back"], 0.8 * smoothstep(0.08, 0.24, b + 0.1 * wild))
		f = mix(f, C["belly"], 0.75 * smoothstep(0.03, -0.1, b + 0.1 * wild))
		line = np.interp(a, [0.0, 0.25, 0.5, 0.8], [0.12, 0.15, 0.12, 0.08])
		f = mix(f, C["band"], 0.5 * smoothstep(0.055, 0.01, np.abs(b - line + 0.05 * wild)) * smoothstep(0.02, 0.14, a) * smoothstep(0.8, 0.55, a))
		col = mix(col, f, smoothstep(-0.1, 0.15, a) * head)
		# The crest: its own colour, with two broad pale bands that bow upwards.
		cs, cv, out = self.crest_sv(P)
		g = np.tile(C["crest"], (len(P), 1)) * (1 + 0.3 * wob + 0.3 * wild)[:, None]
		q = cs + 0.05 * cv * cv + 0.05 * cv + 0.12 * wild
		m = np.maximum(smoothstep(0.075, 0.02, np.abs(q - 0.47)), smoothstep(0.075, 0.02, np.abs(q - 0.74)))
		g = mix(g, C["mark"], 0.85 * m)
		g = mix(g, C["band"], 0.55 * smoothstep(0.9, 1.0, q))
		col = mix(col, g, smoothstep(0.1, 0.0, out) * smoothstep(0.12, 0.34, cs) * smoothstep(0.12, 0.2, b))
		# The bill: dark horn with faint streaks along it.
		streak = noise3(np.stack([P[:, 0] * 16 + 20, b * 10 + 20, a * 3], 1)) - 0.5
		horn = mix(np.tile(C["beak"], (len(P), 1)), np.minimum(C["beak"] * 1.9, 0.9), 0.6 * smoothstep(0.95, 1.03, a)) * (1 + 0.42 * streak + 0.1 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		return mix(col, horn, self.horn(P, region))

	# -- pictures --
	def previews(self):
		"""The base's, but its line of four cuts off the head of the last one: from further away."""
		super().previews()
		Z.render_setup((1600, 640), 16)
		for i, v in enumerate(self.VARIANTS):
			self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb"), ((i - 1.5) * 15.5 - 1.5, 0, 0), -122)
		Z.camera((0, -84, 19), (0, 0, 4.4), lens=43)
		Z.render(os.path.join(Z.OUT_PREV, f"{self.SPECIES.lower()}_lineup.png"))

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The base's checks, and how near the crest comes to neck and back."""
		bad = super().self_check(clips, every)
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == 0
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		a, b = self.head_ab(rest)
		crest = np.nonzero(body & (region == "frill") & (b > 0.4 * L))[0]
		trunk = body & np.isin(region, ["torso", "leg"])
		faces = [tuple(p.vertices) for p in self.ob.data.polygons if all(trunk[i] for i in p.vertices)]
		least = (9.0, "", 0)
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				tree = BVHTree.FromPolygons(V.tolist(), faces)
				least = min(least, (min(tree.find_nearest(Vector(V[i]))[3] for i in crest), clip, f))
		print(f"  the crest comes no nearer to neck and back than {least[0]:.2f} studs ({least[1]}, frame {least[2]})", flush=True)
		if least[0] < 0.2:
			bad.append(f"{least[1]}: the crest touches the body")
			print("  WRONG " + bad[-1])
		return bad


if __name__ == "__main__":
	main(Tsintaosaurus)
