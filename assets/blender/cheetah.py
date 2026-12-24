"""Farmerville cheetah generator (Blender 5.x, run as a Python module). Pipeline: zone6_common.py, zone9_common.py.

    /tmp/bvenv/bin/python assets/blender/cheetah.py --preview     # options in zone6_common.py

A slim, long-legged cat: small round head with the black tear lines, deep chest, tucked waist, a small fluffy
mantle on the nape and a long ringed tail with a white tip. About 4 studs to the ear tips, 7.4 long with the tail.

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
import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from big_cat import TAIL_S, BigCat, torso_w  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, main, mix, pulse, rgb, rot_x, rot_y,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X = 0.33
FRONT = dict(top=(0.95, 2.35), joint=(0.68, 1.42), foot=(0.92, 0.25), ground=1.04)
BACK = dict(top=(-1.05, 2.35), joint=(-1.58, 1.12), foot=(-1.3, 0.25), ground=-1.18)

COMMON = dict(coat=rgb(240, 184, 98), back=rgb(228, 162, 74), pale=rgb(255, 244, 222), mark=rgb(50, 38, 38), tear=rgb(42, 31, 32),
	nose=rgb(70, 50, 52), mouth=rgb(74, 50, 48), ear=rgb(56, 42, 42), inner=rgb(246, 220, 194), paw=rgb(250, 218, 160),
	mantle=rgb(248, 208, 138), tip=rgb(255, 250, 238), iris=rgb(222, 142, 38))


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
	VOXEL = 0.025
	TRIS = 3500
	LO, HI = (-0.85, -4.8, -0.05), (0.85, 3.05, 4.15)
	SIZE = ((0.9, 1.4), (7.0, 7.8), (3.9, 4.2))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.25, -0.17, 0.2, 0.4
	SNOUT_Y, SNOUT_MAX = 2.55, 0.35
	EYE = dict(r=0.115, sink=0.42, origin=(0.04, 2.24, 3.44), aim=(0.5, 0.86, 0.1), gaze=(0.42, 0.9, 0.05))
	LID = dict(Zone9Animal.LID, open=54, close=62, angry=34)  # wide awake at rest, a hard slant in the squint
	NECK = dict(at=(0, 1.8, 3.08), axis=(0, 0.75, 0.66), reach=1.2)
	COATS = {
		"Golden": COMMON,
		"King": dict(COMMON, coat=rgb(246, 208, 138), back=rgb(238, 190, 112), mark=rgb(38, 30, 32), mantle=rgb(66, 50, 46), paw=rgb(253, 234, 196),
			iris=rgb(206, 124, 40)),
		"White": dict(COMMON, coat=rgb(246, 244, 241), back=rgb(236, 235, 236), pale=rgb(255, 254, 252), mark=rgb(164, 142, 128), tear=rgb(104, 92, 92),
			nose=rgb(222, 150, 150), mouth=rgb(128, 108, 108), ear=rgb(158, 146, 142), inner=rgb(248, 214, 210), paw=rgb(253, 252, 250),
			mantle=rgb(255, 254, 252), tip=rgb(255, 255, 255), iris=rgb(92, 176, 230)),
		"Black": dict(COMMON, coat=rgb(84, 80, 90), back=rgb(74, 70, 82), pale=rgb(116, 110, 118), mark=rgb(47, 43, 54), tear=rgb(28, 25, 32),
			nose=rgb(48, 40, 48), mouth=rgb(36, 31, 38), ear=rgb(48, 44, 54), inner=rgb(136, 112, 120), paw=rgb(92, 87, 98),
			mantle=rgb(110, 104, 114), tip=rgb(176, 170, 178), iris=rgb(250, 182, 50)),
	}

	def __init__(self, voxel_scale=1.0):
		self.dots = {}
		Z.Animal.__init__(self, voxel_scale)  # everything here is in studs already: skip BigCat's scaling

	# -- anatomy --
	def tail(self):
		pts = [(-1.5, 2.66), (-1.86, 2.52), (-2.24, 2.12), (-2.62, 1.65), (-3.08, 1.32), (-3.6, 1.24), (-4.08, 1.42), (-4.42, 1.74)]
		x = np.linspace(0, len(pts) - 1, 28)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		S = L / L[-1]
		return out, np.interp(S, [0, 0.12, 0.6, 0.9, 1], [0.16, 0.125, 0.115, 0.145, 0.12]), S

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
			"Neck": ((0, 1.25, 2.6), (0, 1.9, 3.18), "Chest"),
			"Head": ((0, 1.9, 3.18), (0, 2.8, 3.3), "Neck"),
			"Jaw": ((0, 2.24, 3.16), (0, 2.7, 3.08), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.27, 2.1, 3.64), (sx * 0.37, 2.08, 3.92), "Head")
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
		# Greyhound lines: a deep keel, a waist tucked high, a light rump.
		add("waist", cone((0, 0.5, 2.5), (0, -0.75, 2.54), 0.47, 0.375), 0, torso_w, "torso")
		add("chest", ell((0, 0.78, 2.3), (0.46, 0.76, 0.7), rot_x(-6)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.1, 2.46), (0.42, 0.56, 0.46)), 0.3, torso_w, "torso")
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.31, 0.92, 2.42), (0.2, 0.38, 0.6), rot_x(-15)), 0.16,
				(lambda s: lambda P: {"Chest": np.full(len(P), 0.65), f"LegF{s}_Upper": np.full(len(P), 0.35)})(s), "torso")
			add("haunch" + s, ell((sx * 0.28, -1.1, 2.2), (0.24, 0.45, 0.58), rot_x(20)), 0.24,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.25 + 0.5 * smoothstep(2.35, 1.7, P[:, 2])))(s), "torso")
		na, nb = (0, 1.24, 2.62), (0, 1.94, 3.2)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.41, 0.315), 0.2, neck_w, "torso")
		# The mantle: soft tufts lying back over the nape and withers, behind the noose.
		for i, (y0, z0, y1, z1, r) in enumerate(((1.42, 3.11, 1.13, 3.19, 0.175), (1.19, 2.98, 0.82, 3.08, 0.185), (0.92, 2.9, 0.42, 2.96, 0.17))):
			add(f"mantle{i}", cone((0, y0, z0), (0, y1, z1), r, 0.065), 0.085, neck_w if i == 0 else torso_w, "mantle")

		def head_w(P):
			j = smoothstep(3.19, 3.12, P[:, 2]) * smoothstep(2.3, 2.45, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		add("skull", ell((0, 2.2, 3.43), (0.405, 0.42, 0.365)), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.2, 2.28, 3.27), (0.2, 0.25, 0.2)), 0.12, head_w, "head")
			add("pad" + s, ell((sx * 0.09, 2.6, 3.26), (0.138, 0.165, 0.125)), 0.07, head_w, "muzzle")
		add("bridge", cone((0, 2.42, 3.42), (0, 2.65, 3.36), 0.165, 0.1), 0.1, head_w, "head")
		add("nose", ell((0, 2.735, 3.365), (0.08, 0.055, 0.055)), 0.02, const_w(Head=1), "nose")
		add("chin", ell((0, 2.53, 3.11), (0.14, 0.18, 0.09)), 0.04, head_w, "muzzle")
		for s, sx in SIDES.items():
			a, b = (sx * 0.27, 2.12, 3.64), (sx * 0.35, 2.1, 3.86)
			add("ear" + s, ell((sx * 0.315, 2.1, 3.79), (0.15, 0.065, 0.15), rot_y(sx * 26)), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.tail_s(P)
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.23, 0.145, 0.118)), ("B", BACK, "Hips", (0.27, 0.14, 0.112))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.14, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.05, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.22, bottom=0.2), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.31, 0.2, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g, 0.14), (0.172, 0.25, 0.155)), 0.05, w, "paw")
				for i in (-1, 0, 1):  # toes
					add(f"toe{fb}{s}{i}", ell((x + i * 0.098, g + 0.185 - 0.025 * abs(i), 0.1), (0.068, 0.1, 0.105)), 0.025, w, "paw")
		return out

	def build_mesh(self):
		"""The mirrored decimation leaves back-to-back pairs of faces inside the body on x = 0: take them out."""
		ob = super().build_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		same = {}
		for f in bm.faces:
			same.setdefault(frozenset(v.index for v in f.verts), []).append(f)
		bmesh.ops.delete(bm, geom=[f for fs in same.values() if len(fs) > 1 for f in fs], context="FACES_ONLY")
		assert len(bm.verts) == len(self.kind)
		bm.to_mesh(ob.data)
		bm.free()
		return ob

	def uv_scale(self, c):
		return 1.8 if c[1] > 1.95 and c[2] > 2.9 else 1.0

	# -- coat --
	def spots(self, P, N, region, king):
		"""How dark each point is (0..1). Even, solid dots: centres thrown on the skin, then relaxed until they are
		evenly spaced, so no dot is cut or crowded. The king's are bigger, long and wavy."""
		if king in self.dots:
			return self.dots[king]
		x, y, z = P.T
		ax = np.abs(x)
		head, tail = region == "head", region == "tail"
		s = np.where(tail, self.tail_s(P), 0)
		leg = np.isin(region, ["leg", "paw"])
		low = smoothstep(2.1, 1.2, z) * ~tail * ~head
		gap = np.where(head, 0.135, np.where(tail, 0.2, (0.36 if king else 0.265) * (1 - low) + (0.2 if king else 0.175) * low))
		ok = ~np.isin(region, ["muzzle", "nose", "ear", "mantle", "paw"]) & ~(tail & (s > 0.42)) & (z > 0.42)
		ok &= ~head | ((z > 3.33) & (y < 2.42)) | ((ax > 0.27) & (y < 2.2) & (z > 3.2))
		ok &= ~((N[:, 2] < -0.35) & ~leg & ~tail & ~head)  # clean belly
		ok &= ~(leg & (N[:, 0] * np.sign(x) < -0.25))  # and inner legs
		ok &= ~((y > 1.0) & (ax < 0.24) & (N[:, 1] > 0.1) & (z < 3.05) & ~leg)  # and throat
		if king:
			ok &= ~((ax < 0.33) & (N[:, 2] > 0.35) & (y < 1.75) & ~tail & ~head)  # the stripes go here
		for e in self.eyes.values():
			ok &= _len(P - e["c"]) > 0.23
		rng = random.Random(5)
		pick = np.array(rng.sample(list(np.nonzero(ok)[0]), min(12000, int(ok.sum()))))
		Q, G = P[pick], gap[pick]
		C, g = np.empty((0, 3)), np.empty(0)
		for p, r in zip(Q, G):
			if not (_len(C - p) < 0.86 * np.maximum(g, r)).any():
				C, g = np.vstack([C, p]), np.append(g, r)
		for _ in range(12):
			j = np.argmin(np.linalg.norm(Q[:, None] - C[None], axis=2) / g, 1)
			for i in range(len(C)):
				mine = Q[j == i]
				if len(mine):
					k = np.argmin(_len(mine - mine.mean(0)))
					C[i], g[i] = mine[k], G[j == i][k]
		turn = np.array([math.radians(rng.uniform(35, 100)) for _ in C])
		size = np.array([rng.uniform(0.92, 1.1) for _ in C])
		A = np.stack([0 * turn, np.cos(turn), np.sin(turn)], 1)
		big = king & (g > 0.24)
		dark = np.zeros(len(P))
		for a in range(0, len(P), 20000):
			q = P[a:a + 20000]
			v = q[:, None] - C[None]
			d = np.linalg.norm(v, axis=2)
			if king:  # long blotches
				along = (v * A[None]).sum(2)
				d = np.where(big[None], np.sqrt(np.maximum(d * d - 0.72 * along * along, 0)), d)
			r = g * size * np.where(big, 0.3, 0.32)
			j = np.argmin(d - r, 1)
			i = np.arange(len(q))
			w = v[i, j]
			wave = 1 + np.where(big[j], 0.2, 0.05) * np.sin(3 * np.arctan2(w[:, 2], w[:, 1]) + j)
			dark[a:a + 20000] = smoothstep(0.011, -0.011, d[i, j] - r[j] * wave)
		if king:  # three thick stripes from the withers to the tail
			on = np.isin(region, ["torso", "leg"]) * smoothstep(1.5, 1.4, y) * smoothstep(0.1, 0.3, N[:, 2]) * (z > 2.4)
			mid = smoothstep(0.012, -0.012, ax - (0.075 + 0.014 * np.sin(y * 6.5)))
			at = 0.225 + 0.022 * np.sin(y * 5 + np.sign(x)) - 0.07 * smoothstep(-0.9, -1.5, y)
			side = smoothstep(0.012, -0.012, np.abs(ax - at) - (0.052 + 0.016 * np.sin(y * 8.3 + 2 * np.sign(x))))
			dark = np.maximum(dark, on * np.maximum(mid, side))
			dark = np.maximum(dark, tail * (s < 0.42) * smoothstep(0.012, -0.012, ax - 0.06) * (N[:, 2] > 0))
		# Tail: rings that grow towards the white tip.
		for c, h in ((0.47, 0.018), (0.57, 0.022), (0.67, 0.027), (0.77, 0.032), (0.875, 0.04)):
			dark = np.maximum(dark, tail * smoothstep(0.004, -0.004, np.abs(s - c) - h * (1.25 if king else 1)))
		self.dots[king] = dark
		return dark

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.on_lid = kind[kind != Z.EYE] >= Z.LID_UP  # lids keep the coat's colour, so the squint reads
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		C, lid = self.COATS[variant], self.on_lid
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		skull = region == "head"
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.75 * smoothstep(2.4, 2.95, z) * smoothstep(0.0, 0.8, nz) * ~head)
		# Cream belly, keel, throat, inner legs and lower face, a pale patch over and under each eye.
		pale = smoothstep(0.0, -0.55, nz) * smoothstep(2.6, 2.2, z) * ~is_leg * ~head * (region != "tail")
		pale = np.maximum(pale, 0.85 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)))
		pale = np.maximum(pale, smoothstep(0.0, 0.45, N[:, 1]) * smoothstep(0.95, 1.2, y) * smoothstep(0.36, 0.2, ax) * smoothstep(3.1, 2.95, z) * ~is_leg * ~head)
		pale = np.maximum(pale, 0.6 * (region == "tail") * smoothstep(0.1, -0.7, nz))
		pale = np.maximum(pale, (region == "muzzle").astype(float))
		pale = np.maximum(pale, skull * smoothstep(3.27, 3.17, z))
		for e in self.eyes.values():
			c = e["c"]
			pale = np.maximum(pale, skull * soft((e["sx"] * 0.1, 2.58, 3.26), (0.2, 0.22, 0.14)))
			pale = np.maximum(pale, 0.85 * skull * soft(c + np.array([e["sx"] * 0.02, 0.02, 0.15]), (0.12, 0.16, 0.07)))
			pale = np.maximum(pale, skull * soft(c + np.array([e["sx"] * 0.05, 0.0, -0.16]), (0.15, 0.2, 0.1)))
		col = mix(col, C["pale"], pale)
		col = mix(col, C["paw"], 0.7 * (region == "paw") * smoothstep(0.32, 0.15, z))
		col = mix(col, C["mantle"], 0.95 * (region == "mantle"))
		col = mix(col, C["mark"], self.spots(P, N, region, variant == "King"))
		tail = region == "tail"
		col = mix(col, C["tip"], tail * smoothstep(0.92, 0.93, np.where(tail, self.tail_s(P), 0)))
		shade = 0.94 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.07 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		col[lid] = C["coat"] * 1.04
		# Ears: dark backs with a pale rim, soft inside.
		rim = smoothstep(0.1, 0.135, _len(np.stack([ax - 0.315, z - 3.79], 1)))
		ec = mix(mix(np.tile(C["ear"], (len(P), 1)), C["coat"], rim), C["inner"], smoothstep(0.1, 0.45, N[:, 1]) * (1 - 0.6 * rim))
		col = np.where((region == "ear")[:, None], ec, col)
		# Nose, the split under it, the mouth and whisker dots.
		nose = head * soft((0, 2.755, 3.368), (0.086, 0.085, 0.06), 0.09)
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.5, soft((sx * 0.042, 2.775, 3.35), (0.02, 0.035, 0.018)) * nose)
		line = smoothstep(0.016, 0.006, ax) * (y > 2.66) * (z < 3.335) * (z > 3.2)
		mz = 3.178 + 0.45 * np.clip(ax - 0.015, 0, 0.2) ** 1.3
		line = np.maximum(line, smoothstep(0.02, 0.008, np.abs(z - mz)) * smoothstep(2.44, 2.5, y) * smoothstep(0.215, 0.19, ax))
		col = mix(col, C["mouth"], 0.9 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.03, 0.0), (-0.015, 0.035), (-0.02, -0.035)):
				p = self.march(np.array([sx * 0.08, 2.62 + dy, 3.265 + dz]), (sx * 0.7, 1, 0))
				col = mix(col, C["mouth"], 0.8 * soft(p, (0.016, 0.016, 0.016)) * (region == "muzzle"))
		# Eye liner, and the tear line from the inner corner down beside the muzzle to the corner of the mouth.
		for e in self.eyes.values():
			c, sx = e["c"], e["sx"]
			col = mix(col, C["tear"], soft(c, (0.138, 0.138, 0.138), 0.08) * head * ~lid)
			keys = np.array([(0.15, 3.4), (0.158, 3.345), (0.19, 3.27), (0.218, 3.195)])
			way = []
			for u in np.linspace(0, 3, 13):
				px, pz = (np.interp(u, range(4), keys[:, i]) for i in (0, 1))
				way.append(self.march(np.array([sx * px, 2.2, pz]), (0, 1, 0)))
			d = np.min([_len(P - w) - 0.036 + 0.0008 * i for i, w in enumerate(way)], 0)
			col = mix(col, C["tear"], smoothstep(0.007, -0.007, d) * np.isin(region, ["head", "muzzle"]) * ~lid)
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 1):
				gap = smoothstep(0.015, 0.006, np.abs(ax - LEG_X - i * 0.049)) * smoothstep(g + 0.16, g + 0.21, y) * smoothstep(g + 0.45, g + 0.4, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.2))
		return col

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=27, ring=57)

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

	# -- pictures --
	def load(self, path, loc, yaw):
		if yaw:  # the lineup: turned to show the face, centred between nose and tail
			loc, yaw = (loc[0] * 0.92 + 0.5, loc[1] - 0.5, 0), -132
		return super().load(path, loc, yaw)

	def sheet(self, shots, w, h, cols, out, poser):
		def fresh(clip, f):  # Squint keys only the lids: clear what the last clip left in the other bones
			for arm in (o for o in bpy.context.scene.objects if o.type == "ARMATURE"):
				for pb in arm.pose.bones:
					pb.matrix_basis = Matrix.Identity(4)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, fresh)


if __name__ == "__main__":
	main(Cheetah)
