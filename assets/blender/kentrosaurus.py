"""Farmerville kentrosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/kentrosaurus.py --draft --mouth     # options in zone6_common.py and dino_common.py

A small stegosaur: a narrow little head with a horny beak carried low, a back that climbs to the hips, pillars of hind legs,
short sturdy forelegs, and a long level tail. Two rows of armour: six pairs of plates from the neck to the middle of the back,
eight pairs of spikes from there to the tip of the tail, and a long spike out of each shoulder.
Every plate and spike is a turned mesh of its own that stands in a low collar of skin, and moves with the skin round its root.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, Dino, _len, bands, cone, ell, fbm, four_legs, main, mix, noise3, rgb,  # noqa: E402
	rot_x, smoothstep, spline, unit)

# The armour of one side, neck to tail: y of the root, degrees out from the ridge of the back, length, radius (a plate: half
# its length along the back), degrees it leans back and outwards. The last pair of spikes ends the tail.
PLATES = [
	(4.05, 30, 0.34, 0.15, 12, 17),
	(3.45, 28, 0.44, 0.19, 14, 15),
	(2.80, 25, 0.56, 0.235, 16, 16),
	(2.08, 24, 0.70, 0.275, 18, 16),
	(1.32, 22, 0.86, 0.30, 20, 16),
	(0.52, 21, 1.06, 0.30, 24, 16),
]
SPIKES = [
	(-0.35, 21, 1.38, 0.175, 28, 16),
	(-1.25, 22, 1.55, 0.18, 32, 18),
	(-2.15, 25, 1.60, 0.17, 38, 20),
	(-3.05, 29, 1.55, 0.155, 42, 22),
	(-3.95, 33, 1.46, 0.14, 46, 24),
	(-4.85, 38, 1.36, 0.122, 50, 26),
	(-5.70, 44, 1.28, 0.105, 54, 28),
	(-6.4, 78, 1.35, 0.09, 66, 40),
]


class Kentrosaurus(Dino):
	SPECIES = "Kentrosaurus"
	VARIANTS = ["Olive", "Ochre", "Grey", "Forest"]
	BIPED = False
	SPINE = [(-6.9, 2.72, 0.09, 0.1, 0.1), (-5.8, 2.74, 0.17, 0.19, 0.2), (-4.4, 2.86, 0.32, 0.35, 0.38), (-3.0, 3.1, 0.52, 0.56, 0.64),
		(-1.9, 3.38, 0.8, 0.82, 0.98), (-0.9, 3.58, 1.02, 1.02, 1.3), (0.2, 3.45, 1.16, 1.0, 1.42), (1.4, 3.03, 1.08, 0.92, 1.22),
		(2.4, 2.62, 0.8, 0.76, 0.92), (3.2, 2.5, 0.52, 0.53, 0.6), (3.95, 2.6, 0.35, 0.36, 0.41), (4.6, 2.75, 0.25, 0.19, 0.27)]
	TAIL_CUTS, FORE_CUTS = (4.3, 3.4, 2.5, 1.6, 0.75), (5.7, 7.0, 8.5, 9.35, 10.35)
	TOES_B = [(-37, 0.33), (0, 0.38), (37, 0.33)]  # degrees outwards, length
	TOES_F = [(-72, 0.25), (-36, 0.27), (0, 0.29), (36, 0.27), (72, 0.25)]
	RIBS = (5.7, 7.7)
	HIND = dict(x=0.72, top=(-0.95, 3.3), knee=(-0.68, 2.0), ankle=(-1.12, 0.86), ball=(-0.98, 0.24), ground=-0.85, toe=0.2, soft=(0.26, 0.18, 0.12, 0.1))
	FRONT = dict(x=0.76, blade=(1.7, 2.85), top=(2.3, 1.95), joint=(1.98, 1.17), foot=(2.14, 0.34), ground=2.24, toe=0.12, soft=(0.26, 0.17, 0.11, 0.09))
	HEAD_AT, TILT, HEAD_LONG = (4.5, 2.75), 24, 1.3
	LIP = [(0.52, -0.13), (0.8, -0.155), (1.1, -0.17), (1.45, -0.2)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.18, -0.12), 0.14, (0.06, 0.06), 18
	NOSTRILS = (0.09, 1.12, 0.05, 0.042, 0.02, 20)
	VOXEL = 0.036
	LO, HI = (-1.5, -7.2, -0.1), (1.5, 6.0, 5.1)
	SIZE = ((3.5, 5.2), (13.0, 14.2), (5.6, 6.3))
	TOE, HEEL, SOLE = 0.42, -0.36, 0.55
	EYE_SEGS, LID_SEGS = 14, 11
	EYE = dict(r=0.074, sink=0.48, origin=(0.02, 5.02, 2.63), aim=(1, 0.05, 0.12), gaze=(0.88, 0.46, 0.04))
	HEAD_LOOK = (0, 0.1, -0.1, 1.9)
	NECK = dict(at=(0, 3.72, 2.57), axis=(0, 1, 0.12), reach=1.4)
	TRIS = 4400
	NET, WRINKLES = (0.15, 0.1), 0.15
	GAIT = four_legs(3.3, walk=(36, 0.68, 0.56, 0.07), run=(19, 0.48, 0.62, 0.11), flee=(15, 0.42, 0.7, 0.14))
	FOLDS = [
		([(4.3, 3.0), (4.12, 2.75), (4.05, 2.5), (4.15, 2.25)], 0.018, 0.045, -1),  # behind the jaw
		([(3.75, 3.0), (3.58, 2.7), (3.5, 2.4), (3.6, 2.05)], 0.035, 0.055, -1),  # neck
		([(3.15, 3.0), (2.95, 2.6), (2.88, 2.2), (2.95, 1.8)], 0.038, 0.1, -1),  # in front of the shoulder
		([(1.15, 3.4), (1.2, 2.9), (1.3, 2.4), (1.5, 1.95)], 0.05, 0.075, 1),  # behind the shoulder
		([(2.55, 1.5), (2.2, 1.42), (1.7, 1.55)], 0.035, 0.055, -1),  # elbow
		([(2.45, 0.62), (2.1, 0.56), (1.8, 0.62)], 0.02, 0.035, -1),  # wrist
		([(0.1, 3.6), (0.02, 3.1), (-0.02, 2.6), (-0.15, 2.1)], 0.055, 0.08, -1),  # groin, in front of the thigh
		([(-0.2, 1.92), (-0.65, 1.72), (-1.2, 1.78)], 0.035, 0.055, 1),  # knee
		([(-0.7, 0.72), (-1.05, 0.66), (-1.45, 0.76)], 0.024, 0.04, 1),  # ankle
		([(-1.95, 3.6), (-2.0, 3.1), (-1.85, 2.6)], 0.035, 0.07, 1),  # root of the tail
	]
	M = dict(look=13, breath=0.6, tail=4,
		walk=dict(bob=0.012, roll=2.2, yaw=3, sway=0.025, pump=1.8, tail=4),
		run=dict(bob=0.025, roll=2, yaw=3, pitch=-1, neck=-2, pump=2.5, tail=4, lift=-4),
		flee=dict(bob=0.03, roll=2, yaw=3.5, pitch=-2, neck=2, pump=3, tail=5, lift=-6, jaw=-6),
		graze=dict(hips=-3, chest=-9, neck=-40, head=-8, crouch=0.02, bow=0.09, bites=3, up=0.07),
		startle=dict(jump=0.1, crouch=0.07, pitch=5, neck=8, jaw=0.7),
		struggle=dict(back=0.04, crouch=0.05, pitch=3, thrash=11, step=0.07, tail=12),
		exhausted=dict(crouch=0.06, pitch=-2, neck=-24, head=2, jaw=0.4, heave=0.035))
	HORN = dict(horn=rgb(176, 158, 124), root=rgb(132, 116, 88), tip=rgb(70, 58, 46), claw=rgb(92, 82, 68), beak=rgb(70, 62, 52), iris=rgb(196, 128, 48))
	COATS = {
		"Olive": dict(HORN, hide=rgb(128, 130, 84), back=rgb(96, 100, 62), belly=rgb(186, 178, 136), dark=rgb(44, 44, 32), band=rgb(52, 56, 38), lid=rgb(142, 138, 92)),
		"Ochre": dict(HORN, hide=rgb(176, 128, 74), back=rgb(132, 86, 48), belly=rgb(216, 188, 140), dark=rgb(66, 40, 26), band=rgb(98, 58, 34), lid=rgb(184, 138, 86),
			horn=rgb(188, 164, 124), root=rgb(156, 126, 88), tip=rgb(74, 50, 36)),
		"Grey": dict(HORN, hide=rgb(144, 137, 126), back=rgb(108, 103, 97), belly=rgb(196, 188, 172), dark=rgb(48, 45, 44), band=rgb(84, 80, 77), lid=rgb(152, 145, 134),
			horn=rgb(158, 86, 54), root=rgb(126, 76, 56), tip=rgb(74, 34, 26), beak=rgb(58, 56, 60), claw=rgb(74, 72, 74)),
		"Forest": dict(HORN, hide=rgb(62, 74, 52), back=rgb(48, 46, 34), belly=rgb(218, 204, 162), dark=rgb(24, 26, 20), band=rgb(36, 34, 26), lid=rgb(84, 92, 64),
			horn=rgb(150, 134, 104), root=rgb(92, 82, 60), tip=rgb(44, 38, 32)),
	}

	# -- armour --
	def stand(self, y, off, lean, out, sx):
		"""Root on the skin of the trunk, the way a spike points, and the way along the back."""
		T = self.trunk
		k = np.interp(y, T.C[:, 0], np.arange(len(T.C)))
		at = lambda A: np.array([np.interp(k, np.arange(len(A)), A[:, i]) for i in (0, 1)])
		c, t = np.array([0, *at(T.C)]), unit(np.array([0, *at(T.T)]))
		n = np.cross((1, 0, 0), t)
		way = lambda q: np.array([sx * math.sin(math.radians(q)), 0, 0]) + math.cos(math.radians(q)) * n
		P = c + np.linspace(0, 1.6, 801)[:, None] * way(off)
		root = P[int(np.argmax(T(P) > 0))]
		return root, unit(math.cos(math.radians(lean)) * way(out) - math.sin(math.radians(lean)) * t), t

	def armour(self):
		"""(name, plate?, root, direction, way along the back, length, radius) of all of it."""
		if "armour" not in self.memo:
			out = []
			for s, sx in SIDES.items():
				for flat, rows in ((True, PLATES), (False, SPIKES)):
					for i, (y, off, long, r, lean, o) in enumerate(rows):
						root, d, t = self.stand(y, off, lean, o, sx)
						out.append((f"{'plate' if flat else 'spike'}{s}{i}", flat, root, d, t, long, r))
				out.append((f"shoulder{s}", False, np.array([sx * 1.02, 1.95, 2.52]), unit((sx * 0.82, -0.63, 0.1)), np.array([0, 1.0, 0]), 1.95, 0.2))
			self.memo["armour"] = out
		return self.memo["armour"]

	def root_w(self, p):
		"""The weights of the skin at one point, as skin() mixes them: a spike moves with the skin round its root."""
		p = np.asarray(p, float)[None]
		D = np.array([q.sdf(p)[0] for q in self.PARTS])
		W = {}
		for q, over in zip(self.PARTS, D - D.min()):
			if over < 4 * q.tau:
				for b, w in q.bones(p).items():
					W[b] = W.get(b, 0) + math.exp(-over / q.tau) * float(w[0])
		top = dict(sorted(((b, w) for b, w in W.items() if not b.startswith("Flank")), key=lambda v: -v[1])[:4])
		top = {b: w for b, w in top.items() if w > 0.03 * sum(top.values())}
		return {b: w / sum(top.values()) for b, w in top.items()}

	def extras(self):
		"""The armour. The two lowest rings of a piece follow the skin round its root: one just under it, one just over it."""
		for name, flat, root, d, t, long, r in self.armour():
			n = 6 if flat or name in ("spikeL6", "spikeR6", "spikeL7", "spikeR7") else 7
			bow = unit(np.cross(np.cross(d, t), d)) * (0.03 if flat else 0.07) * long  # the tip bends back a little
			if flat:  # leaf-shaped, on a narrower foot
				far, rad, flatten = (0, 0.05, 0.38, 0.72, 1.0), r * np.array([0.84, 0.8, 1.0, 0.62]), (unit(np.cross(d, t)), 0.24)
			else:
				far, rad, flatten = (0, 0.05, 0.36, 0.72, 1.0), r * np.array([0.95, 1.03, 0.78, 0.4]), None
			pts = np.array([root + d * long * u - bow * u ** 2 for u in far])
			self.spike(name, pts, rad, self.root_w(root), self.horn_paint(root, d, long, r), n, flatten)
			V = self.pieces[-1]["V"]
			most = 1.7 * r
			for i in range(2 * n):
				# Along the spike to where it leaves the skin; the root leans, so its sides leave at different heights.
				line = V[i] - (d * long * 0.05 if i >= n else 0) + np.linspace(-most, most, 161)[:, None] * d
				v = self.sdf(line)
				k = np.nonzero((v[:-1] <= 0) & (v[1:] > 0))[0]
				at = line[k[np.argmin(np.abs(k - 80))]] if len(k) else line[0 if v[80] > 0 else -1]
				V[i] = at + d * (-0.16 if i < n else 0.02)
		self.teeth(True, (0.2, 0.3, 0.4, 0.5), 0.028, 0.016, inset=0.045, n=4)
		self.tongue(0.55, 1.05, 0.07, n=6)
		for fb, L, toes, r in (("B", self.HIND, self.TOES_B, 0.15), ("F", self.FRONT, self.TOES_F, 0.1)):
			for s, sx in SIDES.items():
				for i, (deg, long) in enumerate(toes):
					q = math.radians(sx * deg)
					d = np.array([math.sin(q), math.cos(q), 0.0])
					self.hoof(f"hoof{fb}{s}{i}", np.array([sx * L["x"], L["ball" if fb == "B" else "foot"][0], 0]) + d * (long + 0.25 * r), d, r, f"Leg{fb}{s}_Hoof")

	def hoof(self, name, at, d, r, bone):
		"""A blunt nail that caps the end of a toe: a low rounded wedge, flat below."""
		side = np.array([d[1], -d[0], 0])
		V, F, n = [], [], 6
		for out, wide, high, z0 in ((0.0, 1.08, 1.5, 0.0), (0.62, 0.98, 1.12, 0.0), (0.98, 0.6, 0.55, 0.0)):
			for j in range(n):  # an arch from the ground on one side over the toe to the other
				q = math.pi * j / (n - 1)
				V.append(at + d * out * r * (1 - 0.12 * math.cos(q) ** 2) + side * wide * r * math.cos(q) + np.array([0, 0, 0.006 + z0 + high * r * math.sin(q) ** 0.8]))
		for i in range(2):
			F += [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for j in range(n - 1)]
			F.append((i * n + n - 1, i * n, (i + 1) * n, (i + 1) * n + n - 1))
		F += [tuple(range(n - 1, -1, -1)), tuple(2 * n + j for j in range(n))]

		def paint(P, N, C):
			u = np.clip((P - at) @ d / r, 0, 1)
			c = C["claw"] * (0.86 + 0.34 * u + 0.3 * (noise3(np.stack([(P - at) @ side / r * 3 + 9, P[:, 2] * 3, u], 1)) - 0.5))[:, None]
			return c * (0.88 + 0.2 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.piece(name, V, F, bone, paint, 1.0, at)

	def horn_paint(self, root, d, long, r):
		"""Horn: hide-coloured at the root, pale above it, dark at the tip, with faint streaks along it."""
		a = unit(np.cross(d, (0.2, 0.9, 0.3)))
		b = np.cross(d, a)

		def paint(P, N, C):
			q = P - root
			u = np.clip(q @ d / long, 0, 1)
			streak = noise3(np.stack([N @ a * 3.2 + 20, N @ b * 3.2 + 20, u * 1.6 + long * 9], 1)) - 0.5
			fine = noise3(np.stack([q @ a / r * 4 + 30, q @ b / r * 4 + 30, u * 2.2 + long * 5], 1)) - 0.5
			c = mix(np.tile(C["root"], (len(P), 1)), C["horn"], smoothstep(0.02, 0.32, u + 0.12 * streak))
			c = mix(c, C["tip"], 0.92 * smoothstep(0.5, 0.98, u + 0.16 * streak))
			c = mix(c, C["back"], 0.8 * smoothstep(0.13, 0.0, self.sdf(P) + 0.06 * streak))  # skin creeps up the root
			return c * ((1 + 0.3 * streak + 0.22 * fine) * (0.92 + 0.14 * smoothstep(-0.6, 0.9, N[:, 2])))[:, None]
		return paint

	# -- anatomy --
	def shape(self):
		self.hind_leg((0.8, 0.46), 0.38, (0.39, 0.27), (0.28, 0.27), flat=0.62, k=0.34, lean=0.22)
		self.front_leg((0.46, 0.5), (0.45, 0.3), (0.31, 0.21), flat=0.72, k=0.3)
		for s, sx in SIDES.items():
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * self.FRONT["x"]
			self.add("elbow" + s, ell((x + sx * 0.1, 1.88, 1.36), (0.24, 0.27, 0.36), rot_x(20)), 0.2, w, "leg")
			self.add("breast" + s, ell((sx * 0.4, 2.4, 2.1), (0.45, 0.55, 0.6)), 0.5, self.axis_w, "torso")
		self.toes("B", self.TOES_B, (0.19, 0.155), k=0.04, pad=(0.3, 0.33, 0.24))
		self.toes("F", self.TOES_F, (0.12, 0.1), k=0.03, pad=(0.24, 0.25, 0.18))
		self.head("skull", (0, 0.28, 0.02), (0.25, 0.42, 0.25), k=0.22)
		self.head_cone("snout", (0, 0.45, 0.03), (0, 1.12, -0.05), 0.215, 0.12, k=0.12, squash=(0.92, 1))
		self.head("brow", (0.12, 0.5, 0.13), (0.09, 0.2, 0.07), k=0.08, pair=True)
		self.head("cheek", (0.13, 0.42, -0.1), (0.1, 0.24, 0.13), k=0.08, pair=True)
		self.head_cone("jaw", (0, 0.35, -0.2), (0, 1.1, -0.215), 0.15, 0.075, k=0.06, region="jaw", squash=(1.05, 0.8))
		self.head("beak", (0, 1.16, -0.1), (0.1, 0.15, 0.13), k=0.06, region="head")
		for name, flat, root, d, t, long, r in self.armour():  # low collars of skin
			if flat:
				R = np.stack([unit(np.cross(d, t)), unit(np.cross(d, np.cross(t, d))) * 1.0, d], 1)
				self.add("collar", ell(root, (0.09 + 0.22 * r, 1.05 * r, 0.09), R), 0.16, self.collar_w(root), "torso")
			else:
				self.add("collar", cone(root - 0.1 * d, root + 0.07 * d, 1.35 * r, 1.05 * r), 0.8 * r + 0.03, self.collar_w(root), "torso")

	def collar_w(self, root):
		"""One set of weights for all of a collar, the same as its spike has: nothing shears where they meet."""
		def f(P):
			key = ("collar", tuple(root))
			if key not in self.memo:
				every = self.PARTS
				self.PARTS = [p for p in every if p.name != "collar"]
				self.memo[key] = self.root_w(root)
				self.PARTS = every
			return {b: np.full(len(P), w) for b, w in self.memo[key].items()}
		return f

	def detail(self, P):
		"""The legs, and most of all the feet, keep more triangles than the body."""
		low = 1 - 0.3 * smoothstep(2.0, 1.5, P[:, 2]) - 0.25 * smoothstep(0.7, 0.4, P[:, 2])
		return super().detail(P) * low * (1 - 0.5 * smoothstep(-5.4, -6.2, P[:, 1]))

	def gradient(self, P, e=0.02):
		G = np.stack([self.sdf(P + np.eye(3)[k] * e) - self.sdf(P - np.eye(3)[k] * e) for k in range(3)], 1)
		return G / (_len(G)[:, None] + 1e-9)

	def body_mesh(self):
		"""The base's body, with the few faces that thinning out has folded over smoothed flat again: their corners go to the
		middle of their neighbours and back onto the skin."""
		ob = super().body_mesh()
		me = ob.data
		V = np.array([v.co[:] for v in me.vertices])
		F = np.array([p.vertices[:] for p in me.polygons if len(p.vertices) == 3 and all(self.kind[i] == 0 for i in p.vertices)])
		near = {}
		for f in F.tolist():
			for i in f:
				near.setdefault(i, set()).update(f)
		for _ in range(40):
			C = V[F].mean(1)
			N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			folded = ((N / (_len(N)[:, None] + 1e-12)) * self.gradient(C)).sum(1) < 0.25
			if not folded.any():
				break
			move = np.unique(F[folded])
			new = V.copy()
			for i in move:
				new[i] = 0.4 * V[i] + 0.6 * V[list(near[i] - {i})].mean(0)
			for _ in range(3):
				new[move] -= self.sdf(new[move])[:, None] * self.gradient(new[move])
			new[:, 2] = np.maximum(new[:, 2], 0)
			V = new
		# Corners that have run together become one.
		to = np.arange(len(V))
		for i in np.unique(F[folded]) if folded.any() else ():
			d = _len(V - V[i])
			same = np.nonzero((d < 0.03) & (self.kind == 0))[0]
			to[to == to[i]] = to[same].min()
			to[same] = to[same].min()
		keep = np.unique(to)
		at = np.full(len(V), -1)
		at[keep] = np.arange(len(keep))
		faces = [tuple(int(at[to[i]]) for i in p.vertices) for p in me.polygons]
		faces = [f for f in faces if len(set(f)) == len(f)]
		twice = {}
		for f in faces:
			twice[tuple(sorted(f))] = twice.get(tuple(sorted(f)), 0) + 1
		faces = [f for f in faces if twice[tuple(sorted(f))] == 1]  # two faces back to back
		self.kind, self.side = self.kind[keep], self.side[keep]
		new = bpy.data.meshes.new("Body")
		new.from_pydata(V[keep].tolist(), [], faces)
		new.validate()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		return ob

	def nostril(self, P):
		"""On the sides of the beak, not across it."""
		return np.hypot(super().nostril(P), np.maximum(0, 0.075 - np.abs(P[:, 0])) / 0.02)

	# -- paint --
	def smooth_skin(self, P, region):
		a, _ = self.head_ab(P)
		return 1 - smoothstep(0.92, 1.0, a) * np.isin(region, ["head", "jaw"])

	def limbs(self, P):
		"""How much a point belongs to a leg, 0..1, without a border on the shoulder or the thigh."""
		def f():
			d = [np.min([p.sdf(P) for p in self.PARTS if (p.region in ("leg", "foot")) == leg], 0) for leg in (True, False)]
			return smoothstep(-0.12, 0.38, d[1] - d[0]) * smoothstep(3.3, 2.1, P[:, 2])
		return self.once("limbs", P, f)

	def counter(self, P, N, region, C):
		"""The base's countershading, with the legs running softly into the trunk."""
		_, h = self.along(P)
		leg = self.limbs(P)
		wob = self.once("wob", P, lambda: fbm(P, 1.3, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 3.3, 3, 2) - 0.5)
		inner = smoothstep(0.3, -0.9, N[:, 0] * np.sign(P[:, 0]))
		up = (1 - leg) * smoothstep(0.0, 0.85, h + 0.9 * wob + 0.4 * wild) + leg * 0.35 * smoothstep(-0.2, 0.8, N[:, 2])
		low = (1 - leg) * smoothstep(-0.2, -0.95, h + 0.7 * wob + 0.3 * wild) * (0.55 + 0.45 * smoothstep(0.3, -0.6, N[:, 2])) + leg * 0.5 * inner
		col = mix(mix(np.tile(C["hide"], (len(P), 1)), C["back"], up), C["belly"], low)
		return col * (1 + 0.16 * wob + 0.12 * wild)[:, None]

	def pattern(self, P, N, region, C):
		col = self.counter(P, N, region, C)
		s, h = self.along(P)
		u = s * self.trunk.L[-1]
		a, b = self.head_ab(P)
		head, limb = np.isin(region, ["head", "jaw"]), self.limbs(P)
		trunk = (1 - limb) * smoothstep(0.55, -0.35, a)  # patterns fade out on the back of the head
		wob = self.once("bandwob", P, lambda: fbm(P, 0.9, 3, 5) - 0.5)
		fine = self.once("bandfine", P, lambda: fbm(P, 2.6, 3, 8) - 0.5)
		if C is self.COATS["Olive"]:  # dark bands, broad on the back, running out down the flanks
			w = bands(u + 0.9 * wob + 0.25 * fine + 0.12 * h, 1.02, 0.42, 0.3) * smoothstep(-0.75, 0.3, h + 0.5 * fine)
			col = mix(col, C["band"], 0.8 * w * trunk)
			col = mix(col, C["band"], 0.45 * limb * bands(P[:, 2] + 0.5 * wob + 0.12 * fine, 0.66, 0.36, 0.35) * smoothstep(0.35, 0.8, P[:, 2]) * smoothstep(2.6, 1.7, P[:, 2]))
			col = mix(col, C["band"], 0.4 * head * smoothstep(0.05, 0.25, b) * smoothstep(0.9, 0.5, a))
		elif C is self.COATS["Ochre"]:  # a dark saddle with a ragged edge
			col = mix(col, C["band"], 0.75 * smoothstep(0.05, 0.5, h + 1.5 * wob + 0.7 * fine) * trunk)
			col = mix(col, C["band"], 0.55 * limb * smoothstep(1.3, 0.35, P[:, 2] + 0.6 * wob))
			col = mix(col, C["band"], 0.45 * head * smoothstep(0.0, 0.2, b) * smoothstep(0.9, 0.5, a))
		elif C is self.COATS["Grey"]:  # clouds of slate
			col = mix(col, C["band"], 0.6 * smoothstep(0.02, 0.2, wob + 0.35 * fine) * np.maximum(trunk, limb))
		else:  # a clear line between the dark flank and the cream belly
			w = smoothstep(-0.38, -0.58, h + 0.5 * wob + 0.25 * fine)
			col = mix(col, C["belly"], 0.85 * w * (1 - limb))
			col = mix(col, C["band"], 0.5 * smoothstep(0.03, 0.2, wob + 0.4 * fine) * smoothstep(-0.2, 0.2, h) * trunk)
		beak = smoothstep(0.9, 0.98, a + 0.12 * b) * head
		horn = C["beak"] * (0.95 + 0.5 * (noise3(np.stack([P[:, 0] * 16 + 20, b * 16 + 20, a * 2.5], 1)) - 0.5) + 0.12 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		return mix(col, horn, beak)

	# -- motion --
	def act(self, A, T, clip, t, f):
		n = len(self.TAIL_CUTS)
		if clip == "Startle":  # the tail lashes to one side and back
			for i in range(n):
				A[f"Tail{i + 1}"][1] += spline(f, [(0, 0), (6 + i, -2), (13 + i, 8), (20 + i, -5), (26 + i, 1), (33, 0)])
		elif clip == "Struggle":  # a guard of spikes, swung from side to side
			self.wag(A, 0, t, pitch=-6)

	def self_check(self, clips=None, every=1):
		"""The base's checks, and that no spike touches another one."""
		bad = super().self_check(clips, every)
		hard = [k for k, p in enumerate(self.pieces) if p["name"].startswith(("plate", "spike", "shoulder"))]
		seg = []
		for k in hard:
			i = np.nonzero(self.kind == 100 + k)[0]
			n = (len(i) - 1) // 4
			seg.append((self.pieces[k]["name"], i[n:-1].reshape(3, n), i[-1]))
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			least = (9.0, 0, "", "")
			for f in range(0, self.CLIPS[clip] + 1, 2):
				V = self.pose_verts(clip, f)
				L, R = [], []
				for _, rings, tip in seg:
					c = np.array([V[r].mean(0) for r in rings] + [V[tip]])
					rad = np.array([_len(V[r] - m).max() for r, m in zip(rings, c)] + [0.0])
					q = np.linspace(0, 3, 13)
					L.append(np.stack([np.interp(q, range(4), c[:, j]) for j in range(3)], 1))
					R.append(np.interp(q, range(4), rad))
				for i in range(len(seg)):
					for j in range(i):
						g = float((_len((L[i][:, None] - L[j][None]).reshape(-1, 3)).reshape(13, 13) - R[i][:, None] - R[j][None])[1:, 1:].min())
						least = min(least, (g, f, seg[i][0], seg[j][0]))
			print(f"  {clip}: nearest spikes {least[2]} and {least[3]}, {least[0]:.2f} apart at frame {least[1]}", flush=True)
			if least[0] < 0:
				bad.append(f"{clip}: {least[2]} touches {least[3]}")
				print("  WRONG " + bad[-1])
		return bad


if __name__ == "__main__":
	main(Kentrosaurus)
