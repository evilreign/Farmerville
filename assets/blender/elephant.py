"""Farmerville African elephant generator (Blender 5.x, run as a Python module; pipeline in zone6_common.py).

    /tmp/bvenv/bin/python assets/blender/elephant.py --preview     # options in zone6_common.py

The biggest animal of the savannah: about 8.8 studs at the back, 9.4 at the head and 11 from the trunk to the
tail. Extra bones: Jaw, Trunk1 to Trunk4 (a chain under Head) and EarL2, EarR2 (the outer half of each ear).

Clips (24 fps): Idle 72 (ears fanning, trunk swaying), Walk 36 (the lateral four-beat amble), Run 20 and
Flee 16 (faster ambles: a foot is always down, the body rolls; Flee charges with the ears wide and the trunk up),
Graze 120 (the trunk curls round the grass and lifts it to the mouth), Startle 36 (a small rear and a trumpet),
Struggle 30 (swinging the head, stamping, tugging back), Exhausted 72 (the trunk limp on the ground), Squint 48.
Ground speeds in studs a second: Walk 2.76, Run 7.93, Flee 12.60.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # first: it brings bmesh and mathutils
import bmesh
import numpy as np
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zone6_common import (BODY, LIDS, OUT_ANIMALS, OUT_PREV, SIDES, TAU, Part, Rx, Ry, Rz, _len, camera, capsule_player, chain_w, const_w, main, mix, pulse, render, render_setup, rgb, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundcone, seg_t, smoothstep, spline)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 1.12
# Both joints bend forward: an elephant's wrist and its low, human-like knee.
FRONT = dict(top=(1.4, 5.9), joint=(1.9, 3.05), foot=(1.6, 0.75), ground=1.65)
BACK = dict(top=(-2.75, 5.9), joint=(-2.25, 3.2), foot=(-2.75, 0.75), ground=-2.7)

TRUNK = [(4.0, 7.35), (4.65, 6.55), (5.05, 5.5), (5.15, 4.35), (5.05, 3.2), (5.05, 2.15), (5.3, 1.3), (5.8, 0.82), (6.15, 0.8)]
TRUNK_R = [0.98, 0.8, 0.64, 0.54, 0.46, 0.4, 0.35, 0.31, 0.29]
TRUNK_S = (0.06, 0.32, 0.56, 0.79, 1.0)  # where Trunk1 to Trunk4 start and end
TAIL = [(-4.15, 7.5), (-4.55, 7.0), (-4.7, 6.1), (-4.72, 5.2), (-4.78, 4.3), (-4.88, 3.7)]
TAIL_R = [0.24, 0.17, 0.13, 0.11, 0.1, 0.09]
TAIL_S = (0.0, 0.34, 0.68, 1.0)

# An ear lies in its own plane: a runs outwards from the head, b upwards. Outline of the African "map" shape.
EAR_AT = (1.0, 3.2, 7.85)
EAR_OUT = 30  # degrees the ears are folded back at rest
EAR_SHAPE = [(-0.35, 0.75), (0.2, 1.12), (0.95, 1.32), (1.7, 1.12), (2.28, 0.5), (2.48, -0.35), (2.25, -1.2), (1.75, -1.95),
	(1.25, -2.3), (0.86, -2.1), (0.62, -1.45), (0.28, -0.85), (-0.35, -0.6)]
EAR_THICK = 0.13


def smooth_path(pts, rad, n):
	"""n points along a (y, z) path in the x = 0 plane, their radii and their share of the length."""
	x = np.linspace(0, len(pts) - 1, n)
	col = lambda v: [spline(q, list(enumerate(v))) for q in x]
	out = np.stack([np.zeros(n), col([p[0] for p in pts]), col([p[1] for p in pts])], 1)
	L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
	return out, np.array(col(rad)), L / L[-1]


def ear_outline():
	n = len(EAR_SHAPE)
	at = np.linspace(0, n, 40, endpoint=False)
	return 1.1 * np.stack([[spline(q, [(i, p[k]) for i, p in enumerate(EAR_SHAPE)], period=n) for q in at] for k in (0, 1)], 1)


def sd_polygon(q, poly):
	"""Signed distance of 2D points to a closed outline."""
	d = np.full(len(q), 1e9)
	s = np.ones(len(q))
	for a, b in zip(poly, np.roll(poly, 1, 0)):
		e, w = b - a, q - a
		c = w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e
		d = np.minimum(d, np.sum(c * c, 1))
		c1, c2, c3 = q[:, 1] >= a[1], q[:, 1] < b[1], e[0] * w[:, 1] > e[1] * w[:, 0]
		s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
	return s * np.sqrt(d)


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.5 - y) / 1.9, 0, 1)
	wc = np.clip((y + 0.4) / 1.5, 0, 1)
	total = np.maximum(wh + wc, 1)
	w = {"Hips": wh / total, "Chest": wc / total, "Spine": 1 - (wh + wc) / total}
	# The low flanks give a little with the legs, so the skin folds softly there.
	for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
		for s, sx in SIDES.items():
			d = np.abs(y - L["top"][0])
			q = 0.5 * smoothstep(6.9, 5.0, P[:, 2]) * smoothstep(0.1, 1.0, sx * P[:, 0]) * smoothstep(1.9, 0.5, d) * w[par]
			w[f"Leg{fb}{s}_Upper"] = q
	for fb, par in (("F", "Chest"), ("B", "Hips")):
		w[par] = w[par] - w[f"Leg{fb}L_Upper"] - w[f"Leg{fb}R_Upper"]
	return w


class Elephant(Zone9Animal):
	SPECIES = "Elephant"
	VARIANTS = ["Grey", "Brown", "White", "Red"]
	CLIPS = {"Idle": 72, "Walk": 36, "Run": 20, "Graze": 120, "Startle": 36, "Flee": 16, "Struggle": 30, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.7, exc=2.9, lift=0.5, flex=26, phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Run": dict(duty=0.56, exc=3.7, lift=0.75, flex=36, phase={"BL": 0.0, "FL": 0.2, "BR": 0.5, "FR": 0.7}),
		"Flee": dict(duty=0.5, exc=4.2, lift=0.95, flex=44, phase={"BL": 0.0, "FL": 0.18, "BR": 0.5, "FR": 0.68}),
	}
	VOXEL = 0.055
	TRIS = 3880
	LO, HI = (-3.7, -5.6, -0.1), (3.7, 6.8, 10.0)
	SIZE = ((5.0, 7.0), (10.5, 12.5), (9.0, 11.0))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.68, -0.68, 0.3, 1.0
	EYE = dict(r=0.32, sink=0.62, origin=(0.05, 3.55, 7.75), aim=(0.8, 0.6, 0.0), gaze=(0.72, 0.69, 0.03))
	NECK = dict(at=(0, 2.1, 7.4), axis=(0, 0.95, 0.3), reach=2.6)
	LID = dict(Zone9Animal.LID, angry=27, open=46, close=48, low_close=16)
	SNOUT_Y, SNOUT_MAX = 5.85, 0.3
	START_AIR = 0

	def __init__(self, voxel_scale=1.0):
		pts, rad, S = smooth_path(TRUNK, TRUNK_R, 52)
		# Soft folds round the trunk; they also keep rings of vertices there for it to curl with.
		self.trunk = pts, rad + 0.035 * np.sin(TAU * S * 12) * smoothstep(0.08, 0.2, S) * smoothstep(1.0, 0.9, S), S
		self.tail = smooth_path(TAIL, TAIL_R, 20)
		self.outline = ear_outline()
		super().__init__(voxel_scale)

	# -- anatomy --
	def bones(self):
		def at(path, s):
			return tuple(float(np.interp(s, path[2], path[0][:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 1.0, 0), None),
			"Hips": ((0, -2.6, 6.2), (0, -1.0, 6.4), "Root"),
			"Spine": ((0, -1.0, 6.4), (0, 0.4, 6.5), "Hips"),
			"Chest": ((0, 0.4, 6.5), (0, 1.6, 6.8), "Spine"),
			"Neck": ((0, 1.6, 6.8), (0, 2.8, 7.4), "Chest"),
			"Head": ((0, 2.8, 7.4), (0, 4.4, 7.6), "Neck"),
			"Jaw": ((0, 3.2, 6.45), (0, 4.1, 5.9), "Head"),
		}
		for s, sx in SIDES.items():
			p = [tuple(self.ear_point(sx, a, -0.15 * a)) for a in (0.0, 1.15, 2.3)]
			B["Ear" + s] = (p[0], p[1], "Head")
			B[f"Ear{s}2"] = (p[1], p[2], "Ear" + s)
		for i in range(4):
			B[f"Trunk{i + 1}"] = (at(self.trunk, TRUNK_S[i]), at(self.trunk, TRUNK_S[i + 1]), f"Trunk{i}" if i else "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (at(self.tail, TAIL_S[i]), at(self.tail, TAIL_S[i + 1]), f"Tail{i}" if i else "Hips")
		return B

	@staticmethod
	def ear_axes(sx):
		c, s = math.cos(math.radians(EAR_OUT)), math.sin(math.radians(EAR_OUT))
		return np.array([sx * c, -s, 0]), np.array([sx * s, c, 0])  # outwards, forwards through the ear

	@staticmethod
	def ear_bend(a):
		return -0.06 * np.maximum(a, 0) ** 2  # the rim curls back round the shoulder

	def ear_point(self, sx, a, b):
		o, n = self.ear_axes(sx)
		return np.array(EAR_AT) * (sx, 1, 1) + a * o + self.ear_bend(a) * n + np.array([0, 0, b])

	def ear_ab(self, P, sx):
		o, n = self.ear_axes(sx)
		q = P - np.array(EAR_AT) * (sx, 1, 1)
		a = q @ o
		return a, q[:, 2], q @ n - self.ear_bend(a)

	def sd_ear(self, P, sx):
		a, b, h = self.ear_ab(P, sx)
		d = np.full(len(P), 1.0)
		near = (a > -1.2) & (a < 3.3) & (b > -3.2) & (b < 2.1) & (np.abs(h) < 1.0)
		if near.any():
			r = EAR_THICK * 0.9
			e = np.maximum(sd_polygon(np.stack([a, b], 1)[near], self.outline) + r, 0)
			t = np.abs(h[near]) - EAR_THICK + r
			d[near] = np.sqrt(e * e + np.maximum(t, 0) ** 2) + np.minimum(np.maximum(t, e - 1e-9), 0) - r
		return d

	def along(self, path, P):
		"""Share of the way along a trunk or tail path, blended over near segments so it has no steps."""
		pts, _, S = path
		D, T = [], []
		for i in range(len(pts) - 1):
			t = seg_t(P, pts[i], pts[i + 1])
			D.append(_len(P - pts[i] - t[:, None] * (pts[i + 1] - pts[i])))
			T.append(S[i] + (S[i + 1] - S[i]) * t)
		D, T = np.stack(D, 1), np.stack(T, 1)
		w = np.exp(-(D - D.min(1, keepdims=True)) / 0.06)
		return (w * T).sum(1) / w.sum(1)

	def trunk_w(self, P):
		s = self.along(self.trunk, P)
		wh = smoothstep(0.17, 0.02, s)
		c = [smoothstep(b - 0.165, b + 0.165, s) for b in TRUNK_S[1:4]]
		w = {"Head": wh, "Trunk1": 1 - c[0] - wh, "Trunk2": c[0] - c[1], "Trunk3": c[1] - c[2], "Trunk4": c[2]}
		w = {n: np.maximum(v, 0) for n, v in w.items()}
		total = sum(w.values())
		return {n: v / total for n, v in w.items()}

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.08):
			out.append(Part(name, sdf, k, bones, region, tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("barrel", ell((0, -0.7, 6.3), (1.95, 2.9, 2.18)), 0, torso_w, "torso", 0.2)
		add("shoulders", ell((0, 0.7, 6.55), (1.72, 1.5, 2.15)), 0.7, torso_w, "torso", 0.2)
		add("rump", ell((0, -2.55, 6.5), (1.72, 1.65, 2.2)), 0.7, torso_w, "torso", 0.2)
		na, nb = (0, 1.2, 7.15), (0, 3.0, 7.6)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.6, 0, 1)
			wh = np.clip((t - 0.55) / 0.45, 0, 1) * 0.8
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 1.35, 1.1), 0.5, neck_w, "torso")
		head = const_w(Head=1)
		add("skull", ell((0, 3.2, 8.12), (1.18, 1.2, 1.26)), 0.35, head, "head")
		add("face", ell((0, 3.75, 7.45), (0.98, 0.98, 1.2)), 0.4, head, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.62, 3.4, 6.95), (0.62, 0.85, 0.8)), 0.35, head, "head")
			add("socket" + s, cone((sx * 0.6, 3.9, 6.75), (sx * 0.82, 4.35, 6.12), 0.42, 0.3), 0.25, head, "head")

		add("trunk", lambda P: sd_polyline(P, *self.trunk[:2])[0], 0.3, self.trunk_w, "trunk")
		add("lip", cone((0, 3.3, 6.4), (0, 4.0, 5.98), 0.52, 0.27), 0.12, lambda P: (lambda w: {"Jaw": w, "Head": 1 - w})(smoothstep(0.0, 0.45, seg_t(P, (0, 3.3, 6.4), (0, 4.0, 5.98)))), "jaw")
		for s, sx in SIDES.items():
			pts = np.array([(0.84, 4.35, 6.2), (0.94, 4.75, 5.65), (1.0, 5.2, 5.32), (0.98, 5.68, 5.26), (0.9, 6.1, 5.42)]) * (sx, 1, 1)
			add("tusk" + s, (lambda pts: lambda P: sd_polyline(P, pts, np.array([0.23, 0.21, 0.18, 0.145, 0.09]))[0])(pts), 0.03, head, "tusk")

			def ear_w(P, s=s, sx=sx):
				a = self.ear_ab(P, sx)[0]
				w1, w2 = smoothstep(-0.15, 0.6, a), smoothstep(0.65, 1.75, a)
				return {"Head": 1 - w1, "Ear" + s: w1 - w2 * w1, f"Ear{s}2": w1 * w2}
			add("ear" + s, (lambda sx: lambda P: self.sd_ear(P, sx))(sx), 0.18, ear_w, "ear", 0.05)

		def tail_w(P):
			s = self.along(self.tail, P)
			c = [smoothstep(b - 0.1, b + 0.1, s) for b in TAIL_S[1:3]]
			wh = np.clip(1 - s / 0.15, 0, 1)
			return {"Hips": wh, "Tail1": np.maximum(1 - c[0] - wh, 0), "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, *self.tail[:2])[0], 0.2, tail_w, "tail")
		add("tuft", ell((0, -4.9, 3.5), (0.17, 0.19, 0.55)), 0.1, const_w(Tail3=1), "tuft")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.84, 0.7, 0.64)), ("B", BACK, "Hips", (1.0, 0.7, 0.6))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x * 0.94, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.35, upper_w, "leg", 0.2)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.15, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(1.0, 0.6, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, cone((x, g, 0.75), (x, g + 0.04, 0.32), 0.66, 0.77), 0.15, w, "foot")
		return out

	def outward(self, P, e=0.02):
		"""Direction away from the skin, from the parts themselves."""
		g = np.stack([self.sdf(P + e * d) - self.sdf(P - e * d) for d in np.eye(3)], 1)
		return g / np.maximum(_len(g), 1e-9)[:, None]

	def build_mesh(self):
		"""The shared mesh, with the few folded or needle-thin triangles the decimation leaves evened out:
		they would show as slits when the trunk and the legs bend."""
		ob = super().build_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		bm.verts.ensure_lookup_table()
		slim = lambda v: v.co.y < -4.4 and abs(v.co.x) < 0.45  # the thin tail is fine as it is
		skin_faces = lambda: [f for f in bm.faces if self.kind[f.verts[0].index] == BODY and not any(slim(v) for v in f.verts)]
		skin = skin_faces()

		def bad():
			N = self.outward(np.array([f.calc_center_median()[:] for f in skin]))
			out = []
			for f, n in zip(skin, N):
				f.normal_update()
				longest = max(e.calc_length() for e in f.edges)
				if f.normal.dot(Vector(n)) < 0.35 or longest ** 2 > 24 * max(f.calc_area(), 1e-9):
					out.append(f)
			return out
		first = len(bad())
		for _ in range(12):
			faces = bad()
			if not faces:
				break
			edges = {e for f in faces for e in f.edges}
			near = {f for e in edges for f in e.link_faces}
			bmesh.ops.beautify_fill(bm, faces=list(near), edges=list(edges), use_restrict_tag=False, method="AREA")
			skin = skin_faces()
			verts = [v for v in {v for f in bad() for v in f.verts} if v.co.z > 0.05]
			verts = [v for v, n in zip(verts, self.regions(np.array([v.co[:] for v in verts]).reshape(-1, 3))) if n != "tusk"]
			if not verts:
				continue
			P = np.array([(0.5 * v.co + 0.5 * sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges))[:] for v in verts])
			for _ in range(3):  # back onto the skin
				P = P - self.sdf(P)[:, None] * self.outward(P)
			for v, q in zip(verts, P):
				v.co = q
		print(f"triangles evened out: {first} poor ones, {len(bad())} left")
		bm.normal_update()
		bm.to_mesh(ob.data)
		bm.free()
		ob.data.shade_smooth()
		return ob

	def uv_scale(self, c):
		if c[1] > 3.3 and c[2] > 5.8:
			return 1.7
		if c[2] < 0.75 or c[1] > 4.4:
			return 1.4
		return 1.0

	# -- skin --
	SKINS = {
		"Grey": dict(skin=rgb(142, 150, 170), top=rgb(164, 172, 190), low=rgb(114, 120, 142), pink=rgb(214, 164, 168), ear=rgb(172, 164, 178),
			nail=rgb(228, 220, 212), tuft=rgb(62, 62, 76), tusk=rgb(252, 242, 214), iris=rgb(122, 76, 44)),
		"Brown": dict(skin=rgb(174, 126, 88), top=rgb(208, 158, 110), low=rgb(130, 90, 66), pink=rgb(214, 156, 130), ear=rgb(206, 150, 114),
			nail=rgb(232, 212, 184), tuft=rgb(66, 46, 38), tusk=rgb(250, 238, 206), iris=rgb(96, 58, 34)),
		"White": dict(skin=rgb(236, 212, 200), top=rgb(246, 230, 216), low=rgb(212, 176, 166), pink=rgb(238, 156, 152), ear=rgb(244, 192, 182),
			nail=rgb(255, 246, 236), tuft=rgb(198, 160, 130), tusk=rgb(255, 246, 220), iris=rgb(104, 150, 186)),
		"Red": dict(skin=rgb(134, 124, 128), top=rgb(196, 88, 50), low=rgb(116, 104, 110), pink=rgb(206, 140, 122), ear=rgb(172, 118, 104),
			nail=rgb(226, 190, 160), tuft=rgb(76, 44, 38), tusk=rgb(250, 230, 194), iris=rgb(112, 62, 32), dust=True),
	}

	def eye_look(self, variant):
		return dict(iris=self.SKINS[variant]["iris"], pupil=30, ring=60, lid=0.88)

	def paint(self, P, N, region, variant):
		C = self.SKINS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		on = lambda *names: np.isin(region, names)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		crease = lambda v, w: smoothstep(w, w * 0.25, np.abs(v))
		col = np.tile(C["skin"], (len(P), 1))
		up = smoothstep(5.8, 8.6, z) * smoothstep(-0.2, 0.8, nz)
		s_trunk = self.along(self.trunk, P)
		if C.get("dust"):  # red earth thrown over the back and head, wearing off down the sides
			edge = 0.3 * np.sin(y * 1.9 + 1) + 0.2 * np.sin(y * 3.7 + ax * 2)
			dust = smoothstep(5.0, 7.3, z + edge + 0.7 * nz) * ~on("trunk", "jaw", "leg", "foot")
			dust = np.maximum(dust, on("trunk") * smoothstep(0.42, 0.05, s_trunk) * smoothstep(-0.7, 0.4, N[:, 1] + nz))
			dust = np.maximum(dust, on("leg") * smoothstep(4.6, 6.6, z + edge))
			dust = np.maximum(dust, 0.55 * on("foot", "leg") * smoothstep(1.3, 0.2, z))
			col = mix(col, C["low"], 0.7 * smoothstep(5.6, 4.2, z) * smoothstep(0.2, -0.6, nz) * on("torso"))
			col = mix(col, mix(C["top"], rgb(222, 122, 72), up * 0.7), 0.95 * dust)
		else:
			col = mix(col, C["low"], 0.75 * smoothstep(5.8, 4.2, z) * smoothstep(0.3, -0.6, nz) * on("torso"))
			col = mix(col, C["low"], 0.4 * smoothstep(3.0, 0.6, z) * on("leg", "foot"))
			col = mix(col, C["top"], 0.85 * up)
		# Ears: a warm, lighter front and pink edges.
		ear = on("ear")
		rim, front = np.zeros(len(P)), np.zeros(len(P))
		for sx in (-1, 1):
			m = ear & (np.sign(x) == sx)
			if m.any():
				a, b, _ = self.ear_ab(P[m], sx)
				rim[m] = smoothstep(-0.5, -0.05, sd_polygon(np.stack([a, b], 1), self.outline)) * smoothstep(0.7, 1.3, a - 0.3 * b)
				front[m] = smoothstep(0.0, 0.5, N[m] @ self.ear_axes(sx)[1]) * smoothstep(0.3, 1.0, a)
		keep = 0.45 if C.get("dust") else 0.7
		col = mix(col, C["ear"], keep * front)
		col = mix(col, C["pink"], 0.75 * rim)
		# The trunk: broad creases across the front and a pink tip with two nostrils.
		tr = on("trunk")
		line = np.zeros(len(P))
		for i, s in enumerate((0.13, 0.2, 0.27, 0.345, 0.42, 0.5, 0.58, 0.66, 0.74, 0.82)):
			line = np.maximum(line, crease(s_trunk - s - 0.012 * ax, 0.015) * (0.95 if i % 2 else 0.65))
		line *= tr * smoothstep(0.95, 0.35, ax / np.interp(s_trunk, self.trunk[2], self.trunk[1])) * smoothstep(-0.3, 0.2, N[:, 1] + 0.3 * nz)
		col = mix(col, C["pink"], 0.85 * tr * smoothstep(0.86, 0.97, s_trunk))
		tip = self.trunk[0][-1]
		for sx in (-1, 1):
			col = mix(col, C["pink"] * 0.5, soft(tip + np.array([sx * 0.11, 0.27, 0.03]), (0.07, 0.12, 0.085)) * tr)
		# Knees: three soft folds on the front.
		for L in (FRONT, BACK):
			for i, dz in enumerate((-0.3, 0.02, 0.34)):
				fold = crease(z - L["joint"][1] - dz + 0.18 * np.abs(ax - LEG_X), 0.085)
				fold *= smoothstep(0.52, 0.25, np.abs(ax - LEG_X)) * smoothstep(0.25, 0.7, N[:, 1]) * (np.abs(y - L["joint"][0]) < 1.0)
				line = np.maximum(line, fold * on("leg") * (0.9 if i == 1 else 0.65))
		col = mix(col, col * C["low"] / C["skin"] * 0.84, 0.75 * line)
		# The mouth, the shade behind the ears and under the jaw.
		mouth = on("jaw") * smoothstep(0.1, 0.6, nz) * smoothstep(3.6, 3.9, y)
		col = mix(col, C["pink"] * 0.8, 0.8 * mouth)
		# Eyes: a soft darker ring.
		for e in self.eyes.values():
			col = mix(col, col * C["low"] / C["skin"] * 0.84, 0.8 * soft(e["c"], (0.4, 0.4, 0.38), 0.25) * on("head", "trunk"))
		shade = 0.94 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Tusks, tail tuft, toenails.
		root = smoothstep(5.0, 4.4, y)
		col = np.where(on("tusk")[:, None], mix(np.tile(C["tusk"], (len(P), 1)), C["tusk"] * np.array([0.88, 0.8, 0.68]), root), col)
		col = mix(col, C["tuft"], np.maximum(on("tuft"), on("tail") * smoothstep(4.25, 4.0, z)))
		for L, nails in ((FRONT, (-52, -17, 17, 52)), (BACK, (-40, 0, 40))):
			for sx in (-1, 1):
				ang = np.degrees(np.arctan2(x - sx * LEG_X, y - L["ground"]))
				for a in nails:
					u, v = (ang - a) / 12.5, (z - 0.17) / 0.235
					nail = smoothstep(1.12, 0.88, (np.abs(u) ** 2.6 + np.abs(v) ** 2.6) ** (1 / 2.6)) * (np.abs(y - L["ground"]) < 1.0) * (np.abs(x - sx * LEG_X) < 1.0)
					col = mix(col, C["nail"], nail * on("foot") * (nz > -0.6))
		return col

	# -- pictures: the shared cameras, further back for the raised trunk --
	def view(self, name):
		cam = super().view(name)
		cam.data.lens *= 0.7
		cam.location.z += 1.1
		return cam

	def eye_view(self, arm=None):
		for ob in bpy.data.objects:  # Squint only keys the lids: put the rest of the body back in its rest pose
			if ob.type == "ARMATURE":
				for pb in ob.pose.bones:
					if pb.name not in LIDS:
						pb.matrix_basis.identity()
		return super().eye_view(arm)

	def load(self, path, loc, yaw):
		return super().load(path, loc, -128 if yaw == -52 else yaw)  # the line-up shows their faces

	def previews(self):
		super().previews()
		render_setup((900, 500), 12)
		self.load(os.path.join(OUT_ANIMALS, f"{self.SPECIES}_{self.VARIANTS[0]}.glb"), (0, 0, 0), 0)
		capsule_player(0.0, self.HI[1] + 0.9)
		camera((24, 1.2, 5.5), (0, 1.2, 4.5), lens=40)
		render(os.path.join(OUT_PREV, "elephant_scale.png"))

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		v = lambda x, y, z: Vector((x, y, z))

		def trunk(*rots):  # a number pitches the joint (+ swings the trunk forwards and up)
			for i, R in enumerate(rots):
				b[f"Trunk{i + 1}"] = (R if hasattr(R, "to_4x4") else Rx(R), None)

		def ears(left, right=None, tip=0.0, tip_r=None, lift=0.0):
			"""Degrees each ear swings out from its rest (- pins it back); tip: the outer half on top of that."""
			for n, sx, a, c in (("L", -1, left, tip), ("R", 1, left if right is None else right, tip if tip_r is None else tip_r)):
				b["Ear" + n] = (Rz(sx * a) @ Ry(-sx * lift), None)
				b[f"Ear{n}2"] = (Rz(sx * c), None)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)
		if clip == "Idle":
			br = s(2)
			sway = s(1)
			b["Hips"] = (Ry(0.9 * sway), v(0.05 * sway, 0, -0.02))
			b["Spine"] = (Rx(0.5 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(0.4 * br), v(0, 0, 0.02 * br))
			b["Neck"] = (Rz(3 * s(1, -0.05)) @ Rx(-1 + 1.0 * s(2, 0.1)), None)
			b["Head"] = (Rz(4 * s(1, -0.1)) @ Ry(-2 * s(1, 0.05)) @ Rx(1.2 * s(2, 0.2)), None)
			ears(11 + 13 * s(2, 0.0), tip=9 * s(2, -0.14))
			trunk(Ry(6 * s(1, -0.1)) @ Rx(2 * s(2)), Ry(8 * s(1, -0.2)) @ Rx(3 * s(2, -0.1)), Ry(10 * s(1, -0.3)) @ Rx(-4 + 5 * s(2, -0.2)), Ry(9 * s(1, -0.4)) @ Rx(8 + 14 * s(2, -0.3)))
			tail(Ry(6 * s(2, 0.1)), Ry(9 * s(2, -0.02)), Ry(13 * s(2, -0.14)))
		elif clip == "Walk":
			b["Hips"] = (Rz(2.5 * s(1, 0.05)) @ Ry(2.4 * s(1, 0.0)), v(0.1 * s(1, 0.9), 0, -0.13 + 0.05 * s(2, 0.05)))
			b["Spine"] = (Rz(-2 * s(1, 0.05)) @ Ry(-1.6 * s(1, 0.95)), None)
			b["Chest"] = (Rz(-2.2 * s(1, 0.0)) @ Ry(-2.4 * s(1, 0.8)) @ Rx(0.6 * s(2, 0.3)), v(0, 0, 0.03 * s(2, 0.3)))
			b["Neck"] = (Rz(1.8 * s(1, 0.0)) @ Rx(-2 + 2.2 * s(2, 0.05)), None)
			b["Head"] = (Rz(1.5 * s(1, 0.9)) @ Ry(1.6 * s(1, 0.8)) @ Rx(1.5 * s(2, 0.95)), None)
			ears(7 + 8 * s(2, 0.05), tip=7 * s(2, -0.1))
			trunk(Ry(6 * s(1, -0.05)) @ Rx(3 * s(2, 0.0)), Ry(8 * s(1, -0.15)) @ Rx(4 * s(2, -0.1)), Ry(9 * s(1, -0.25)) @ Rx(-3 + 6 * s(2, -0.2)), Ry(9 * s(1, -0.35)) @ Rx(12 + 8 * s(2, -0.3)))
			tail(Ry(8 * s(1, 0.2)), Ry(10 * s(1, 0.08)), Ry(13 * s(1, -0.04)))
		elif clip in ("Run", "Flee"):
			A = 1.25 if clip == "Flee" else 1.0
			b["Hips"] = (Rz(4 * A * s(1, 0.05)) @ Ry(4.5 * A * s(1, 0.02)) @ Rx(1.5 * s(2, 0.3)), v(0.16 * s(1, 0.9), 0, -0.28 + 0.12 * A * s(2, 0.05)))
			b["Spine"] = (Rz(-3 * A * s(1, 0.05)) @ Ry(-3.5 * A * s(1, 0.95)), None)
			b["Chest"] = (Rz(-3.5 * A * s(1, 0.0)) @ Ry(-4 * A * s(1, 0.8)) @ Rx(1.6 * s(2, 0.3)), v(0, 0, 0.05 * s(2, 0.3)))
			if clip == "Run":
				b["Neck"] = (Rz(3 * s(1, 0.0)) @ Rx(3 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.5 * s(1, 0.9)) @ Ry(3 * s(1, 0.8)) @ Rx(4 + 2.5 * s(2, 0.95)), None)
				ears(14 + 15 * s(2, 0.0), tip=-6 + 13 * s(2, -0.15))
				trunk(Ry(6 * s(1)) @ Rx(12 + 5 * s(2)), Ry(8 * s(1, -0.1)) @ Rx(6 + 7 * s(2, -0.1)), Ry(9 * s(1, -0.2)) @ Rx(4 + 9 * s(2, -0.2)), Ry(9 * s(1, -0.3)) @ Rx(18 + 12 * s(2, -0.3)))
				tail(Rx(-24 + 5 * s(2)), Rx(-10 + 7 * s(2, -0.12)), Rx(-4 + 10 * s(2, -0.25)) @ Ry(8 * s(1)))
			else:
				b["Neck"] = (Rz(3 * s(1, 0.0)) @ Rx(7 + 3.5 * s(2, 0.05)), None)
				b["Head"] = (Rz(2.5 * s(1, 0.9)) @ Ry(3 * s(1, 0.8)) @ Rx(6 + 3 * s(2, 0.95)), None)
				b["Jaw"] = (Rx(-14 - 4 * s(2)), None)
				ears(42 + 8 * s(2, 0.0), tip=6 + 9 * s(2, -0.15), lift=5)
				trunk(Ry(3 * s(1)) @ Rx(52 + 4 * s(2)), Ry(4 * s(1, -0.1)) @ Rx(50 + 5 * s(2, -0.1)), Ry(5 * s(1, -0.2)) @ Rx(44 + 7 * s(2, -0.2)), Rx(-4 + 9 * s(2, -0.3)))
				tail(Rx(-48 + 5 * s(2)), Rx(-26 + 7 * s(2, -0.12)), Rx(-8 + 10 * s(2, -0.25)) @ Ry(9 * s(1)))
		elif clip == "Graze":
			# Reach down (0-24), curl round the grass (24-44), lift it to the mouth (44-68), chew (68-92), let go.
			q = lambda *p: spline(f, p, period=120)
			chew = pulse(t, 0.72, 0.16) * math.sin(TAU * 10 * t)
			side = q((0, 0), (22, 5), (44, 2), (68, 0), (95, -2))
			b["Chest"] = (Rx(-2 + 0.4 * s(2)), v(0, 0, -0.05))
			b["Neck"] = (Rz(0.6 * side) @ Rx(q((0, -5), (24, -8), (44, -7), (68, -1), (90, -2))), None)
			b["Head"] = (Rz(0.6 * side) @ Rx(q((0, -4), (24, -7), (44, -6), (68, 4), (90, 1)) + chew), None)
			b["Jaw"] = (Rx(q((0, 0), (52, 0), (66, -20), (74, -6), (92, -3), (104, 0)) - 4 * abs(chew)), None)
			at = (0, 24, 44, 56, 68, 84, 102)
			pitch = lambda *deg: Rx(q(*zip(at, deg)))
			trunk(pitch(11, 23, 35, 62, 84, 84, 62) @ Ry(side), pitch(-9, 2, 13, -10, -56, -56, -17) @ Ry(side),
				pitch(9, 2, -38, -72, -78, -78, -60), pitch(13, -2, -72, -74, -76, -76, -46))
			ears(9 + 11 * s(3), tip=8 * s(3, -0.14))
			tail(Ry(7 * s(3, 0.1)), Ry(10 * s(3, -0.02)), Ry(14 * s(3, -0.14)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rear = q((0, 0), (4, -2), (12, 13), (17, 15), (23, 0), (26, -2.5), (31, 0.5), (36, 0))
			b["Hips"] = (Rx(rear), v(0, q((0, 0), (12, -0.25), (18, -0.25), (25, 0.1), (36, 0)), q((0, 0), (4, -0.2), (12, -0.12), (17, -0.1), (24, -0.24), (30, -0.05), (36, 0))))
			b["Spine"] = (Rx(q((0, 0), (12, 3), (17, 3), (25, -2), (36, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (12, 3), (17, 3), (25, -2), (36, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (4, -3), (13, 7), (18, 8), (25, -4), (30, 3), (36, 0))), None)
			b["Head"] = (Rz(q((0, 0), (12, 0), (16, 5), (20, -5), (25, 3), (36, 0))) @ Rx(q((0, 0), (4, -2), (13, 12), (18, 13), (25, 4), (30, 5), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (6, -4), (12, -26), (19, -28), (26, -14), (32, -3), (36, 0))), None)
			w = q((0, 0), (4, -8), (11, 50), (19, 54), (26, 46), (31, 18), (36, 0))
			ears(w, tip=q((0, 0), (6, -12), (13, 16), (17, 2), (21, 16), (27, -4), (36, 0)), lift=q((0, 0), (11, 9), (25, 7), (36, 0)))
			up = q((0, 0), (4, 0.04), (13, 0.97), (19, 1.05), (26, 0.7), (32, 0.12), (36, 0))
			buzz = q((0, 0), (11, 0), (13, 5), (15, -4), (17, 5), (19, -4), (22, 0), (36, 0))
			trunk(46 * up, 40 * up + buzz, 36 * up + buzz, -26 * up - buzz)
			stiff = q((0, 0), (10, 1), (24, 0.9), (36, 0))
			tail(Rx(-45 * stiff), Rx(-24 * stiff), Rx(-10 * stiff))
			share = min(1.0, max(0.0, q((0, 1), (9, 0), (27, 0), (36, 1))))  # of Idle's first pose, so the clip starts and ends in it
			for n, (R, tr) in self.body("Idle", 0, 0).items():
				R0, tr0 = b.get(n, (None, None))
				R = Quaternion().slerp((R or Rx(0)).to_quaternion(), share).to_matrix()
				b[n] = (R @ (R0 or Rx(0)), (tr or v(0, 0, 0)) * share + (tr0 or v(0, 0, 0)))
		elif clip == "Struggle":
			# Leaning back on the rope, swinging the head and trunk and stamping one forefoot, then the other.
			tw, tug = s(1), 0.5 + 0.5 * s(2, 0.1)
			b["Hips"] = (Rz(3.5 * tw) @ Ry(3 * s(1, 0.1)) @ Rx(4 + 3 * tug), v(0.12 * tw, -0.35 - 0.3 * tug, -0.35 - 0.1 * tug))
			b["Spine"] = (Rz(-3 * tw) @ Ry(-2 * tw), None)
			b["Chest"] = (Rz(-4 * tw) @ Ry(3.5 * s(1, 0.2)) @ Rx(2 * tug), None)
			b["Neck"] = (Rz(10 * s(1, 0.3)) @ Rx(3 + 7 * s(2, 0.3)), None)
			b["Head"] = (Rz(12 * s(1, 0.2)) @ Ry(-10 * s(1, 0.2)) @ Rx(5 + 8 * s(2, 0.2)), None)
			b["Jaw"] = (Rx(-16 - 7 * s(2)), None)
			ears(32 + 16 * s(2, 0.05), 32 + 16 * s(2, 0.15), tip=12 * s(2, -0.1), tip_r=12 * s(2, 0.0), lift=4)
			trunk(Ry(14 * s(1, 0.1)) @ Rx(34 + 14 * s(2, 0.15)), Ry(17 * s(1, 0.0)) @ Rx(18 + 16 * s(2, 0.02)), Ry(20 * s(1, -0.1)) @ Rx(12 + 18 * s(2, -0.1)), Ry(20 * s(1, -0.2)) @ Rx(14 + 20 * s(2, -0.22)))
			tail(Rx(-30) @ Ry(16 * s(2)), Rx(-14) @ Ry(18 * s(2, -0.12)), Ry(24 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(3) + 0.15 * s(6)
			sway = s(1)
			b["Hips"] = (Ry(1.6 * sway) @ Rx(0.5), v(0.09 * sway, 0, -0.16 + 0.03 * br))
			b["Spine"] = (Rx(-1.5 + 1.2 * br), v(0, 0, 0.05 * br))
			b["Chest"] = (Rx(-2.5 + 1.1 * br), v(0, 0, -0.06 + 0.05 * br))
			b["Neck"] = (Rz(2 * s(1, -0.07)) @ Rx(-20 + 1.3 * s(3, -0.12)), None)
			b["Head"] = (Rz(2 * s(1, -0.16)) @ Ry(2 * sway) @ Rx(-13 + 1.3 * s(3, -0.2)), None)
			b["Jaw"] = (Rx(-13 - 4 * s(3, -0.1)), None)
			ears(-3 + 3 * s(3, -0.1), tip=-7 + 2 * s(3, -0.2), lift=-7)
			trunk(Rx(10), Rx(3) @ Ry(2 * sway), Rx(74), Rx(-14) @ Rz(6 * sway))
			tail(Ry(3 * sway), Ry(4 * s(1, -0.1)), Ry(6 * s(1, -0.2)))
		return b

	def trunk_gap(self, basis):
		"""How high the lowest point of the posed trunk is above the ground."""
		P = self.rig.fk(basis)
		pts, rad, _ = self.trunk
		z = np.zeros(len(pts))
		for bone, w in self.trunk_w(pts).items():
			M = np.array(P[bone] @ self.rig.rest[bone].inverted())
			z += w * (pts @ M[2, :3] + M[2, 3])
		return float((z - rad).min())

	def pose(self, clip, f):
		"""The trunk rests on the ground in Exhausted and never sinks into it in Graze or Startle: it bows to fit."""
		basis = super().pose(clip, f)
		if clip in ("Exhausted", "Graze", "Startle") and self.trunk_gap(basis) < 0.03:
			def turned(a):
				out = dict(basis)
				for n, q in (("Trunk1", a), ("Trunk2", -1.6 * a), ("Trunk3", 0.6 * a)):
					out[n] = basis[n] @ self.rig.basis(n, Rx(q))
				return out
			lo, hi = 0.0, 55.0
			for _ in range(16):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if self.trunk_gap(turned(mid)) < 0.03 else (lo, mid)
			basis = turned(hi)
		return basis

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle" and front:
			tuck = spline(f, [(0, 0), (8, 0), (13, 0.35), (19, 0.35), (24, 0), (36, 0)]) if key == "FL" else 0.0  # one forefoot folds higher than the other
			return self.air_follow(P, leg, dy=0.1, dz=tuck, pitch=-20 - 30 * tuck, blend=0.5)
		if clip == "Struggle" and front:
			up = pulse(t, 0.25 if key == "FL" else 0.75, 0.2)
			F, th = self.stance(P, leg)
			return F + Vector((0, 0.15 * up, 1.0 * up)), th * (1 - up) - math.radians(28) * up
		return None


if __name__ == "__main__":
	main(Elephant)
