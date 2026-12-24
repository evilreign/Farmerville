"""Farmerville rhino generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/rhino.py --preview     # options in zone6_common.py

A big, soft-edged tank: barrel body, shoulder hump, low heavy head with two horns, tube ears, stout legs with
three round toes, a tufted tail and a few thick skin folds. About 5.6 studs at the hump, 9.3 long, 3.2 wide.
Bones: the shared four-legged set, Jaw, and FlankL / FlankR (the ribs, which swell with each breath).

Clips (24 fps): Idle 72, Walk 28 (head low, heavy nod), Run 15 (bouncy trot, diagonal pairs), Graze 96 (wide lips
cropping), Startle 34 (snort, stiff-legged hop, head tossed up), Flee 12 (charging gallop, horn first), Struggle 28
(dug in, hooking the horn up to each side, small bucks), Exhausted 72 (head hanging, flanks heaving), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zone6_common import (BODY, SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, main, mix, pulse, rgb, rot_x, rot_y,  # noqa: E402
	rot_z, sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smoothstep, spline)
from zone9_common import Zone9Animal  # noqa: E402

# Legs, side view (y, z). The front one bends at the wrist (forward), the back one at the hock (backward).
FRONT = dict(x=0.86, top=(1.3, 3.2), joint=(1.52, 1.72), foot=(1.24, 0.5), ground=1.3)
BACK = dict(x=0.84, top=(-2.02, 3.3), joint=(-2.42, 1.62), foot=(-2.12, 0.5), ground=-2.06)

# The head is built along its own axis: a = forward from the poll, b = up, tilted nose-down.
POLL, TILT = np.array([0.0, 2.55, 3.85]), math.radians(30)
FWD = np.array([0.0, math.cos(TILT), -math.sin(TILT)])
UP = np.array([0.0, math.sin(TILT), math.cos(TILT)])
HEAD_ROT = rot_x(-math.degrees(TILT))
HEAD = 1.09  # size of the head, horns and ears
HORN1 = [(1.72, 0.3), (1.95, 0.72), (2.07, 1.12), (2.06, 1.5), (1.93, 1.86)]
HORN2 = [(0.98, 0.4), (1.08, 0.78), (1.08, 1.12)]
TAIL = [(-3.5, 4.2), (-3.78, 3.9), (-3.9, 3.4), (-3.93, 2.9), (-3.96, 2.35)]


# Skin folds, side view (y, z): behind the shoulder, in front of the haunch and two round the neck.
FOLDS = [
	[(0.55, 5.0), (0.2, 4.5), (0.05, 3.8), (0.1, 3.1), (0.35, 2.45)],
	[(-2.5, 4.75), (-1.75, 4.45), (-1.3, 3.8), (-1.15, 3.1), (-1.35, 2.4)],
	[(1.95, 5.4), (2.1, 4.6), (2.08, 3.8), (1.95, 3.1), (1.75, 2.3)],
]


def hp0(x, a, b):
	"""A point in head coordinates, at head size 1."""
	return np.array([x, 0, 0]) + POLL + a * FWD + b * UP


def hp(x, a, b):
	return POLL + HEAD * (hp0(x, a, b) - POLL)


def head_ab(P):
	q = (P - POLL) / HEAD
	return q @ FWD, q @ UP


def ear_line(sx, at=hp):
	"""Root and tip of an ear."""
	return at(sx * 0.46, -0.02, 0.44), at(sx * 0.7, -0.26, 1.12)


def ear_face(sx):
	"""The way an ear opens: forward and out, square to its length."""
	a, b = ear_line(sx)
	d = (b - a) / np.linalg.norm(b - a)
	n = np.array([sx * 0.45, 0.9, 0.1])
	n = n - (n @ d) * d
	return n / np.linalg.norm(n)


def fold_lines(P):
	"""How deep in a fold each point is, 0..1; the folds fade out at their ends."""
	out = np.zeros(len(P))
	q = P[:, 1:]
	for pts in FOLDS:
		n = 20
		u = np.linspace(0, len(pts) - 1, n + 1)
		C = np.array([[spline(v, [(i, p[k]) for i, p in enumerate(pts)]) for k in (0, 1)] for v in u])
		D = np.linalg.norm(q[:, None] - C[None], axis=2) if len(q) < 60000 else np.stack([_len(q - c) for c in C], 1)
		i = np.argmin(D, 1)
		d = np.full(len(q), 9.0)
		for j in range(n):
			m = (i == j) | (i == j + 1)
			t = seg_t(q[m], C[j], C[j + 1])
			d[m] = np.minimum(d[m], _len(q[m] - C[j] - t[:, None] * (C[j + 1] - C[j])))
		out = np.maximum(out, np.exp(-(d / 0.1) ** 2) * np.sin(np.pi * np.clip(i / n, 0.04, 0.96)) ** 0.6)
	return out * smoothstep(0.1, 0.5, np.abs(P[:, 0]))


NECK_A, NECK_B = (0, 1.5, 3.85), (0, 2.75, 3.72)


def torso_w(P):
	"""Weights of the whole trunk, neck included, by position alone, so nothing tears where its parts meet."""
	x, y, z = P.T
	wh = smoothstep(-0.5, -1.7, y)
	wc = smoothstep(-0.3, 1.0, y)
	mid = 1 - wh - wc
	rib = 0.75 * smoothstep(0.5, 1.2, np.abs(x)) * smoothstep(1.5, 0.3, np.abs(y + 0.65)) * smoothstep(4.7, 3.7, z)
	t = seg_t(P, NECK_A, NECK_B)
	nk, hd = smoothstep(0.05, 0.6, t), 0.85 * smoothstep(0.5, 1.0, t)
	wc = wc * (1 - rib)
	return {"Hips": wh * (1 - rib), "Spine": mid * (1 - rib), "Chest": wc * (1 - nk) * (1 - hd), "Neck": wc * nk * (1 - hd), "Head": wc * hd,
		"FlankL": rib * (x < 0), "FlankR": rib * (x > 0)}


def plate_w(leg):
	"""A shoulder or haunch plate: the trunk's weights, going over to the leg further down."""
	def f(P):
		w = 0.1 + 0.5 * smoothstep(3.5, 2.1, P[:, 2])
		return {**{b: v * (1 - w) for b, v in torso_w(P).items()}, leg: w}
	return f


class Rhino(Zone9Animal):
	SPECIES = "Rhino"
	VARIANTS = ["Grey", "White", "Black", "Red"]
	SIZE = ((2.9, 3.4), (9.0, 9.7), (5.45, 5.75))
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 15, "Graze": 96, "Startle": 34, "Flee": 12, "Struggle": 28, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.66, exc=1.75, lift=0.3, flex=38, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.4, exc=2.1, lift=0.55, flex=60, phase={"BL": 0.0, "FR": 0.03, "BR": 0.5, "FL": 0.53}),
		"Flee": dict(duty=0.32, exc=2.6, lift=0.7, flex=75, phase={"BL": 0.0, "BR": 0.11, "FL": 0.45, "FR": 0.57}),
	}
	VOXEL = 0.05
	TRIS = 3500
	LO, HI = (-1.9, -4.5, -0.1), (1.9, 5.7, 5.9)
	TOE, HEEL, SHIFT_MAX, SOLE = 0.42, -0.42, 0.3, 0.65
	SNOUT_Y, SNOUT_MAX = 4.2, 0.4
	EYE = dict(r=0.215, sink=0.58, origin=tuple(hp(0.05, 0.62, 0.12)), aim=(1, 0.3, 0.22), gaze=(0.8, 0.6, 0.08))
	LID = dict(Zone9Animal.LID, close=46, low_close=10, angry=24)
	NECK = dict(at=(0, 2.55, 3.75), axis=(0, 1, -0.06), reach=1.6)

	# -- anatomy --
	def sdf(self, P):
		d = super().sdf(P)
		m = (np.abs(d) < 0.3) & (P[:, 2] > 2.2) & (P[:, 1] < 2.3)
		if m.any():
			d[m] += 0.07 * fold_lines(P[m])
		return d

	def build_mesh(self):
		"""Drops the flat flaps (two faces back to back on the same corners, which show as dark triangles) that the
		symmetric decimation leaves on the middle line."""
		ob = super().build_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		same = {}
		for f in bm.faces:
			same.setdefault(frozenset(v.index for v in f.verts), []).append(f)
		bmesh.ops.delete(bm, geom=[f for fs in same.values() if len(fs) > 1 for f in fs], context="FACES_ONLY")
		for e in [e for e in bm.edges if not e.link_faces]:
			bm.edges.remove(e)
		loose = [v for v in bm.verts if not v.link_faces]
		keep = np.array([bool(v.link_faces) for v in bm.verts])
		bmesh.ops.delete(bm, geom=loose, context="VERTS")
		self.kind, self.side = self.kind[keep], self.side[keep]
		bm.verts.index_update()
		body = [e for e in bm.edges if all(self.kind[v.index] == BODY for v in e.verts)]
		assert not any(e.is_boundary for e in body), "the body mesh has a hole"
		bm.to_mesh(ob.data)
		bm.free()
		return ob

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.6, 0), None),
			"Hips": ((0, -2.0, 3.6), (0, -0.8, 3.65), "Root"),
			"Spine": ((0, -0.8, 3.65), (0, 0.5, 3.7), "Hips"),
			"Chest": ((0, 0.5, 3.7), (0, 1.7, 3.8), "Spine"),
			"Neck": ((0, 1.6, 3.8), (0, 2.45, 3.8), "Chest"),
			"Head": ((0, 2.45, 3.8), tuple(hp(0, 1.9, 0)), "Neck"),
			"Jaw": (tuple(hp(0, 0.5, -0.45)), tuple(hp(0, 1.9, -0.62)), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(hp(sx * 0.5, 0.0, 0.5)), tuple(hp(sx * 0.72, -0.24, 1.05)), "Head")
			B["Flank" + s] = ((sx * 0.7, -0.65, 3.2), (sx * 1.3, -0.65, 3.2), "Spine")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i, (p, q) in enumerate(((0, 1), (1, 2), (2, 4))):
			B[f"Tail{i + 1}"] = ((0, *TAIL[p]), (0, *TAIL[q]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.05):
			out.append(Part(name, sdf, k, bones, region, tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("barrel", ell((0, -0.7, 3.22), (1.58, 2.65, 1.62)), 0, torso_w, "torso")
		add("hump", ell((0, 1.05, 3.95), (1.12, 1.45, 1.68)), 0.9, torso_w, "torso")
		add("rump", ell((0, -2.3, 3.6), (1.3, 1.35, 1.4)), 0.8, torso_w, "torso")
		add("brisket", ell((0, 1.45, 2.95), (1.15, 1.05, 1.05)), 0.6, torso_w, "torso")
		# The shoulder and haunch plates join with a small radius, so a soft fold stays round them.
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.83, 1.18, 3.2), (0.66, 0.92, 1.35), rot_x(6)), 0.3,
				plate_w(f"LegF{s}_Upper"), "torso", 0.12)
			add("haunch" + s, ell((sx * 0.8, -2.2, 3.05), (0.66, 1.08, 1.4), rot_x(-8)), 0.3,
				plate_w(f"LegB{s}_Upper"), "torso", 0.12)
		add("neck", cone(NECK_A, NECK_B, 1.24, 0.82), 0.3, torso_w, "torso")

		def hadd(name, sdf, k, bones, region, tau=0.05):  # the head's parts, scaled about the poll
			small = lambda P: POLL + (P - POLL) / HEAD
			add(name, lambda P: sdf(small(P)) * HEAD, k, lambda P: bones(small(P)), region, tau)

		def head_w(P):
			a, b = (P - POLL) @ FWD, (P - POLL) @ UP
			j = smoothstep(-0.42, -0.68, b) * smoothstep(0.7, 1.2, a)
			return {"Head": 1 - j, "Jaw": j}
		H = HEAD_ROT
		hadd("skull", ell(hp0(0, 0.35, 0.02), (0.74, 0.85, 0.66), H), 0.25, head_w, "head")
		for s, sx in SIDES.items():
			hadd("cheek" + s, ell(hp0(sx * 0.34, 0.42, -0.3), (0.4, 0.62, 0.42), H), 0.2, head_w, "head")
		hadd("bridge", cone(hp0(0, 0.6, 0.02), hp0(0, 1.75, -0.02), 0.56, 0.46), 0.3, head_w, "head")
		hadd("jaw", lambda P: sd_roundbox((P - hp0(0, 1.42, -0.55)) @ H, (0, 0, 0), (0.46, 0.8, 0.24), 0.22), 0.1, head_w, "jaw")
		hadd("lips", lambda P: sd_roundbox((P - hp0(0, 1.93, -0.14)) @ H, (0, 0, 0), (0.66, 0.44, 0.42), 0.36), 0.22, head_w, "lips")
		for name, pts, r in (("horn", HORN1, (0.38, 0.31, 0.23, 0.155, 0.075)), ("horn2", HORN2, (0.29, 0.2, 0.09))):
			line, rad = np.array([hp0(0, *p) for p in pts]), np.array(r)
			hadd(name, (lambda l, r: lambda P: sd_polyline(P, l, r)[0])(line, rad), 0.07, const_w(Head=1), "horn", 0.02)
		for s, sx in SIDES.items():
			a, b = ear_line(sx, hp0)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(-0.05, 0.6, seg_t(P, a, b))))(a, b, "Ear" + s)
			hadd("stalk" + s, cone(a, a + 0.5 * (b - a), 0.17, 0.2), 0.08, w, "ear", 0.02)
			d = (b - a) / np.linalg.norm(b - a)
			R = np.stack([np.cross(d, ear_face(sx)), ear_face(sx), d], 1)
			hadd("ear" + s, ell(a + 0.62 * (b - a), (0.24, 0.13, 0.36), R), 0.08, w, "ear", 0.02)
		pts, rad = np.array([(0, *p) for p in TAIL]), np.array([0.17, 0.12, 0.1, 0.1, 0.1])

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = seg + t
			wh, c1, c2 = 0.6 * smoothstep(0.5, 0, s), smoothstep(0.7, 1.3, s), smoothstep(1.7, 2.3, s)
			return {"Hips": wh, "Tail1": 1 - c1 - wh * (1 - c1) * 1.0, "Tail2": c1 - c2, "Tail3": c2}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		add("tuft", ell((0, -3.97, 2.3), (0.17, 0.19, 0.4)), 0.08, const_w(Tail3=1), "tuft")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.62, 0.45, 0.42)), ("B", BACK, "Hips", (0.68, 0.44, 0.41))):
			for s, sx in SIDES.items():
				x, n = sx * L["x"], f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, par=par, n=n, zj=L["joint"][1]):
					z = P[:, 2]
					wp = 0.75 * smoothstep(2.2, 3.4, z)
					wl = 0.5 * smoothstep(zj + 0.35, zj, z)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.25, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.08, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.62, 0.36, P[:, 2])))(n)
				g = L["ground"]
				add("foot" + fb + s, ell((x, g - 0.04, 0.22), (0.5, 0.5, 0.34)), 0.08, w, "leg")
				for i in (-1, 0, 1):  # three round toes
					R = rot_z(-38 * i)
					q = np.array([x, g - 0.04, 0.17]) + R @ np.array([0, 0.43, 0])
					add(f"toe{fb}{s}{i}", ell(q, (0.19, 0.12, 0.2), R), 0.03, w, "toe", 0.02)
		return out

	def uv_scale(self, c):
		return 1.6 if c[1] > 2.6 else 1.0

	# -- hide --
	HORN = dict(horn=rgb(226, 204, 168), horn_base=rgb(134, 104, 82))
	COATS = {
		"Grey": dict(HORN, hide=rgb(156, 145, 140), back=rgb(134, 123, 119), pale=rgb(178, 168, 164), fold=rgb(98, 91, 98), lips=rgb(166, 152, 150), nail=rgb(214, 202, 186),
			inner=rgb(204, 162, 154), tuft=rgb(72, 64, 68), iris=rgb(122, 78, 44)),
		"White": dict(HORN, hide=rgb(208, 199, 184), back=rgb(194, 184, 169), pale=rgb(226, 218, 204), fold=rgb(156, 142, 130), lips=rgb(224, 194, 180), nail=rgb(196, 178, 158),
			inner=rgb(242, 190, 180), tuft=rgb(158, 144, 134), iris=rgb(86, 142, 176)),
		"Black": dict(HORN, hide=rgb(68, 68, 76), back=rgb(84, 90, 104), pale=rgb(80, 80, 92), fold=rgb(42, 42, 52), lips=rgb(92, 90, 102), nail=rgb(150, 146, 150),
			inner=rgb(130, 104, 114), tuft=rgb(34, 33, 42), iris=rgb(222, 150, 52)),
		"Red": dict(HORN, hide=rgb(156, 146, 142), back=rgb(136, 126, 126), pale=rgb(182, 168, 160), fold=rgb(104, 90, 90), lips=rgb(176, 142, 128), nail=rgb(206, 158, 128),
			inner=rgb(206, 156, 144), tuft=rgb(122, 56, 38), iris=rgb(116, 74, 42), mud=rgb(188, 88, 54), mud_dark=rgb(154, 64, 40)),
	}

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		a, b = head_ab(P)
		is_leg = np.isin(region, ["leg", "toe"])
		head = np.isin(region, ["head", "lips", "jaw"])
		torso = region == "torso"
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], 0.9 * smoothstep(3.6, 5.0, z) * smoothstep(0.0, 0.8, nz) * ~head)
		col = mix(col, C["pale"], 0.85 * smoothstep(2.7, 1.9, z) * smoothstep(0.2, -0.6, nz) * ~is_leg)
		col = mix(col, C["back"], 0.5 * head * smoothstep(0.1, 0.5, b))
		col = mix(col, C["lips"], np.maximum(0.9 * (region == "lips") * smoothstep(1.65, 2.05, a), 0.7 * (region == "jaw")))
		if "mud" in C:  # red earth up to a soft, dripping edge: higher at the shoulder and haunch, long runs between
			# Rounded splashes of uneven height with drips of grey between; x too, so they run on round chest and rump.
			u = y + 1.3 * x
			lobes = np.maximum(np.sqrt(np.abs(np.sin(u * 2.0 + 0.4))) * (0.8 + 0.4 * np.sin(u * 1.1 + 1)), 0.62 * np.sqrt(np.abs(np.sin(u * 3.4 + 1.9))))
			edge = 2.4 + 0.72 * lobes
			m = smoothstep(edge + 0.05, edge - 0.05, z) * (torso | is_leg | (region == "tuft")) * smoothstep(2.6, 2.2, y)
			chin = smoothstep(-0.34, -0.5, b + 0.05 * np.sin(a * 9)) * np.isin(region, ["jaw", "head"]) * smoothstep(0.3, 0.7, a)
			m = np.maximum(m, 0.9 * chin)
			mud = mix(np.tile(C["mud"], (len(P), 1)), C["mud_dark"], 0.75 * smoothstep(edge - 0.8, edge - 2.2, z))
			col = mix(col, mud, 0.97 * m)
			wet = smoothstep(0.16, 0.0, np.abs(z - edge + 0.12)) * m
			col = mix(col, C["mud_dark"], 0.35 * wet * torso)
		shade = 0.92 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Folds: a soft shadow along each, and wrinkles over the feet.
		f = fold_lines(P)
		dark = C["mud_dark"] * 0.72 if "mud" in C else C["fold"]
		fold_col = np.where((m > 0.5)[:, None], dark, C["fold"]) if "mud" in C else C["fold"]
		col = mix(col, fold_col, 0.62 * f * torso)
		for h in (0.72, 0.9):
			col = mix(col, col * 0.78, 0.7 * smoothstep(0.05, 0.015, np.abs(z - h - 0.03 * np.sin(x * 7))) * (region == "leg"))
		# Toenails and soles.
		col = mix(col, C["nail"], 0.95 * (region == "toe") * smoothstep(0.36, 0.3, z))
		# Horns: dark ringed base to an ivory tip.
		rest = np.min([p.sdf(P) for p in self.PARTS if p.name in ("skull", "bridge", "lips")], 0)
		for k, pts, ln in (("horn", HORN1, 1.75), ("horn2", HORN2, 0.85)):
			l = np.array([hp(0, *p) for p in pts])
			_, seg, t = sd_polyline(P, l, np.full(len(l), 0.3), 0.6)
			u = (seg + t) / (len(l) - 1)
			d = next(p for p in self.PARTS if p.name == k).sdf(P)
			mine = smoothstep(0.025, -0.025, d - rest) * (d < 0.3)
			h = mix(np.tile(C["horn_base"], (len(P), 1)), C["horn"], smoothstep(0.1, 0.72, u))
			h = h * (1 - 0.1 * smoothstep(0.4, 0.9, np.sin(u * ln * 20)) * smoothstep(0.7, 0.4, u))[:, None]
			col = mix(col, h * (0.95 + 0.07 * nz)[:, None], mine)
		# Ears: soft inside.
		for sx in (-1, 1):
			ea, eb = ear_line(sx)
			q = (P - (ea + 0.64 * (eb - ea)))
			d = (eb - ea) / np.linalg.norm(eb - ea)
			face = ear_face(sx)
			r = np.sqrt((q @ d / 0.27) ** 2 + (q @ np.cross(d, face) / 0.15) ** 2)
			col = mix(col, C["inner"], smoothstep(1.1, 0.8, r) * (region == "ear") * (np.sign(x) == sx) * smoothstep(0.1, 0.4, N @ face))
		col = mix(col, C["tuft"], (region == "tuft").astype(float) * (0.97 if "mud" not in C else 1))
		# Nostrils and mouth.
		for sx in (-1, 1):
			n = self.march(hp(sx * 0.3, 1.9, 0.02), sx * np.array([0.45, 0, 0]) + 0.9 * FWD + 0.15 * UP)
			q = P - n
			r = np.sqrt((q @ UP / 0.075) ** 2 + ((q[:, 0] + sx * 0.5 * (q @ UP)) / 0.11) ** 2 + (q @ FWD / 0.3) ** 2)
			col = mix(col, C["fold"] * 0.5, 0.9 * smoothstep(1.2, 0.8, r) * head)
		mb = -0.44 + 0.2 * smoothstep(1.35, 0.85, a)  # the corner lifts into a small smile
		mouth = smoothstep(0.045, 0.018, np.abs(b - mb)) * smoothstep(0.82, 0.95, a) * smoothstep(0.1, 0.25, ax + smoothstep(1.9, 2.1, a))
		col = mix(col, C["fold"] * 0.55, 0.85 * mouth * head)
		for e in self.eyes.values():  # a dark rim and one soft wrinkle under the eye
			d = _len(P - e["c"])
			col = mix(col, C["fold"], 0.75 * smoothstep(0.3, 0.22, d) * head)
			low = smoothstep(0.0, -0.1, (P - e["c"]) @ e["u"])
			col = mix(col, C["fold"], 0.45 * smoothstep(0.03, 0.01, np.abs(d - 0.36)) * low * head)
		return col

	def build(self, *a, **k):
		super().build(*a, **k)
		print("size", [round(v, 2) for v in self.ob.dimensions])

	# -- pictures --
	def load(self, path, loc, yaw):
		if yaw == -52:  # the lineup: turned to show the faces, moved so the last horn is in the picture
			yaw, loc = -128, (loc[0] * 0.96 - 1.0, loc[1], loc[2])
		return super().load(path, loc, yaw)

	def sheet(self, shots, w, h, cols, out, poser):
		def clean(clip, f):  # Squint keys only the lids: drop the pose of the clip before it
			for ob in bpy.data.objects:
				if ob.type == "ARMATURE":
					for pb in ob.pose.bones:
						pb.matrix_basis = Matrix.Identity(4)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, clean)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=34, ring=56)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)

		def ribs(k):
			b["FlankL"], b["FlankR"] = (None, v(-k, 0, 0)), (None, v(k, 0, 0))
		if clip == "Idle":
			br = s(2)
			lag = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # trails, but starts the loop at rest (Startle starts there too)
			env = 0.5 - 0.5 * math.cos(TAU * t)
			flick = lambda at: pulse(t, at, 0.035) + pulse(t, at + 0.075, 0.035)
			b["Hips"] = (Ry(0.8 * s(1)), v(0.04 * s(1), 0, 0.01 * br))
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.015 * br))
			b["Neck"] = (Rz(5 * s(1)) @ Rx(1.2 * lag(2, -0.08)), None)
			b["Head"] = (Rz(5 * lag(1, -0.05)) @ Ry(2 * s(1)) @ Rx(1.5 * lag(2, -0.12)), None)
			b["Jaw"] = (Rx(-2.5 * env), None)
			ears(Rz(28 * flick(0.22)) @ Rx(-6 * s(1)), Rz(-28 * flick(0.62)) @ Rx(6 * s(1)))
			ribs(0.035 * br)
			tail(Ry(10 * s(3) * env), Ry(16 * s(3, -0.1) * env), Ry(22 * s(3, -0.2) * env))
		elif clip == "Walk":
			# The head drops as each front foot takes the weight, a beat late: a heavy, slow nod.
			b["Hips"] = (Rz(2 * s(1, 0.05)) @ Ry(2.6 * s(1, 0.02)), v(0.05 * s(1), 0, -0.1 + 0.035 * s(2, 0.1)))
			b["Spine"] = (Rz(-2 * s(1, 0.05)) @ Ry(-2 * s(1)), None)
			b["Chest"] = (Rz(-2 * s(1, 0.1)) @ Ry(-2.6 * s(1, 0.27)) @ Rx(-1), v(0, 0, 0.035 * s(2, 0.35)))
			b["Neck"] = (Rz(2.5 * s(1, 0.1)) @ Rx(-13 + 4.5 * s(2, 0.22)), None)
			b["Head"] = (Rz(2 * s(1, 0.05)) @ Rx(4 + 3 * s(2, 0.1)), None)
			ears(Rx(5 * s(2, 0.0)) @ Rz(6 * s(1)))
			ribs(0.02 * s(2))
			tail(Ry(8 * s(1, 0.4)), Ry(12 * s(1, 0.3)), Ry(16 * s(1, 0.18)))
		elif clip == "Run":
			# Two springy bounces a loop, one for each diagonal pair.
			up = -c(0.2, 2)
			b["Hips"] = (Ry(3 * s(1, 0.05)) @ Rx(1.5 * s(2, 0.1)), v(0, 0, -0.05 + 0.15 * up))
			b["Spine"] = (Ry(-3 * s(1, 0.05)) @ Rx(-1.5 * s(2)), None)
			b["Chest"] = (Ry(-3 * s(1, 0.05)) @ Rx(-2 * s(2, 0.05)), None)
			b["Neck"] = (Rx(-6 - 5 * c(0.3, 2)), None)
			b["Head"] = (Rz(3 * s(1)) @ Rx(5 - 5 * c(0.36, 2)), None)
			b["Jaw"] = (Rx(-3 + 2 * c(0.3, 2)), None)
			ears(Rx(12 + 16 * c(0.3, 2)))
			ribs(0.03 * c(0.25, 2))
			tail(Rx(-38 - 6 * up), Rx(-22 + 12 * c(0.35, 2)), Rx(8 + 18 * c(0.42, 2)))
		elif clip == "Flee":
			# Horn first: the back stays flat, the head low and steady while the quarters drive under.
			b["Hips"] = (Rx(6.5 * c(0.3)), v(0, 0, -0.12 + 0.2 * c(0.82)))
			b["Spine"] = (Rx(-5.5 * c(0.08)), None)
			b["Chest"] = (Rx(-5 * c(0.12)), None)
			b["Neck"] = (Rx(-17 + 4 * c(0.62)), None)
			b["Head"] = (Rx(-5 + 6 * c(0.68)), None)
			b["Jaw"] = (Rx(-5 - 3 * c(0.3)), None)
			ears(Rx(46 + 6 * s(1)))
			ribs(0.03 * c(0.3))
			tail(Rx(-62 - 8 * c(0.3)), Rx(-20 - 10 * c(0.42)), Rx(4 - 16 * c(0.55)))
		elif clip == "Graze":
			chew = s(8)
			tug = pulse(t, 0.2, 0.06) + pulse(t, 0.45, 0.06) + pulse(t, 0.72, 0.06) + pulse(t, 0.95, 0.06)  # tears off a mouthful
			b["Hips"] = (Rx(-2), v(0, 0, -0.04))
			b["Spine"] = (Rx(-2), None)
			b["Chest"] = (Rx(-4 + 0.4 * s(2)), v(0, 0.05, -0.12))
			b["Neck"] = (Rz(5 * s(1)) @ Rx(-37 + 1 * s(2) + 2 * tug), v(0, 0.12, -0.05))
			b["Head"] = (Rz(4 * s(1, -0.06)) @ Rx(6 + 0.8 * chew + 2.5 * tug), None)
			b["Jaw"] = (Rx(-5 - 5 * chew), None)
			ears(Rz(24 * pulse(t, 0.33, 0.04)) @ Rx(-6), Rz(-24 * pulse(t, 0.83, 0.04)) @ Rx(-6))
			ribs(0.03 * s(2))
			sw = pulse(t, 0.3, 0.2) + pulse(t, 0.8, 0.2)
			tail(Ry(22 * s(4) * sw), Ry(26 * s(4, -0.12) * sw), Ry(30 * s(4, -0.24) * sw))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.16), (6, -0.3), (8, -0.08), (11, 0.6), (13, 0.72), (15, 0.5), (17.5, -0.05), (19.5, -0.3), (23, -0.1), (26, -0.04), (34, 0))
			b["Hips"] = (Rx(q((0, 0), (5, -2), (9, 6), (13, 3), (17, -2), (20, 3), (25, 0.5), (34, 0))), v(0, 0, rise))
			b["Spine"] = (Rx(q((0, 0), (6, 2), (12, -5), (18, 1), (24, 0), (34, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (5, -3), (12, 1), (19, -4), (25, 1), (34, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (5, -14), (11, 20), (16, 18), (20, -6), (25, 9), (34, 0))), None)
			b["Head"] = (Rz(q((0, 0), (17, 0), (21, 9), (24.5, -9), (28, 4), (34, 0))) @ Rx(q((0, 0), (5, -8), (11, 22), (16, 20), (20.5, 2), (25, 8), (34, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, 0), (9, -10), (14, -11), (19, -4), (22, -9), (27, -4), (34, 0))), None)
			ears(Rx(q((0, 0), (4, -16), (10, 34), (18, 38), (22, -14), (28, -10), (34, 0))))
			ribs(q((0, 0), (5, 0.09), (10, -0.04), (18, 0.07), (24, -0.02), (34, 0)))
			tail(Rx(q((0, 0), (6, -10), (12, -70), (18, -48), (25, -30), (34, 0))), Rx(q((0, 0), (12, -26), (18, 12), (25, -8), (34, 0))),
				Rx(q((0, 0), (12, -10), (19, 26), (26, -4), (34, 0))))
		elif clip == "Struggle":
			# Haunches back, front feet braced; the horn hooks up to one side, then the other, with a buck between.
			toss = 0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.02))
			side = s(1)
			buck = pulse(t, 0.02, 0.16) + pulse(t, 0.52, 0.16)
			b["Hips"] = (Rz(5 * side) @ Ry(3 * s(1, 0.2)) @ Rx(3 - 11 * buck), v(0.1 * side, -0.28, -0.22 + 0.48 * buck))
			b["Spine"] = (Rz(-6 * side) @ Rx(-3 + 5 * buck), None)
			b["Chest"] = (Rz(-6 * side) @ Ry(5 * side) @ Rx(-3 + 5 * buck), v(0, 0, -0.1))
			b["Neck"] = (Rz(-15 * side) @ Rx(-15 + 27 * toss), None)
			b["Head"] = (Rz(-13 * s(1, -0.04)) @ Ry(17 * s(1, -0.04)) @ Rx(-10 + 26 * (0.5 - 0.5 * math.cos(TAU * 2 * (t - 0.06)))), None)
			b["Jaw"] = (Rx(-9 - 6 * s(2, 0.1)), None)
			ears(Rx(36 + 10 * s(2)))
			ribs(0.04 * s(2))
			tail(Rx(-30 - 24 * buck) @ Ry(18 * s(2)), Ry(24 * s(2, -0.12)) @ Rx(-10), Ry(28 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(4) + 0.18 * s(8, 0.1)
			sway = s(1)
			b["Hips"] = (Ry(2.2 * sway) @ Rx(1), v(0.09 * sway, 0, -0.13 + 0.02 * br))
			b["Spine"] = (Rx(-1.5 + 1.1 * br), v(0, 0, 0.03 * br))
			b["Chest"] = (Ry(-1.2 * sway) @ Rx(-3 + 1.1 * br), v(0, 0, -0.02 + 0.04 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-21 + 2.5 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.14)) @ Rx(-1 + 3 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-11 - 5 * s(4, -0.1)), None)
			ears(Ry(-24) @ Rx(12 + 3 * br), Ry(24) @ Rx(12 + 3 * br))
			ribs(0.05 + 0.13 * br)
			tail(Ry(3 * sway), Ry(5 * s(1, -0.1)), Ry(7 * s(1, -0.2)))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle":  # stiff legs: the feet leave and land together
			air = spline(f, ((0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (34, 0)))
			return self.air_follow(P, leg, dy=(0.16 if front else -0.14) * air, dz=0.04 * air, pitch=-16, blend=0.2)
		if clip == "Struggle":
			if front:
				return self.stance(P, leg, 0.35)
			return self.air_follow(P, leg, dy=-0.12, pitch=-34, blend=0.25, plant=self.stance(P, leg, -0.1))
		return None


if __name__ == "__main__":
	main(Rhino)
