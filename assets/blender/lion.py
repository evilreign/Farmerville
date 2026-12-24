"""Farmerville lion and lioness generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/lion.py --preview                  # both bodies, all variants
    /tmp/bvenv/bin/python assets/blender/lion.py --draft --variant Lioness  # quick look at her (or Golden, White...)

On the big cats' bones and foot work (big_cat.py), with a lion's own adult proportions: a head under a quarter of the
body's length, a neck carried low and forward, a chest half as deep as the withers are high, elbows, wrists and hocks.
The mane is one solid mass with layered locks combed over it (see locks). The mouth is modelled open, with a tongue and
canines, then folded shut for the rest pose (see sdf and skin), so it is closed unless a clip opens the jaw.
The lioness is a second body: same bones, rest pose and clips, no mane, a lighter frame. She is exported as
Lion_Lioness.glb and plays the Lion_* clip files. About 9.2 studs long and 5.1 tall (she is 4.5).

Clips (24 fps): Idle 72 (slow proud look round), Walk 28 (shoulders rolling, head level), Run 15 (heavy bounding
gallop), Graze 96 (crouched, sniffing and lapping), Startle 36 (flinch and hop, then a big roar), Flee 13,
Struggle 26 (rearing, swatting, wrenching backwards), Exhausted 72 (panting, head low), Squint 48.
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
from big_cat import TAIL_S, BigCat, torso_w  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

# All in design units (K studs each): the withers are 3.0 high, the chest reaches half way down, the trunk is 3.5 long.
LEG_X = 0.41
FRONT = dict(top=(1.0, 2.35), joint=(0.62, 1.5), foot=(0.9, 0.3), ground=1.02)  # shoulder, elbow, ankle
BACK = dict(top=(-1.2, 2.32), joint=(-1.92, 1.0), foot=(-1.68, 0.28), ground=-1.54)  # hip, hock, ankle
NECK_A, NECK_B = np.array((0, 1.3, 2.5)), np.array((0, 2.08, 2.95))  # the neck's centre line: low and forward
TAIL = [(-1.78, 2.6), (-2.06, 2.5), (-2.3, 2.15), (-2.46, 1.7), (-2.62, 1.25), (-2.88, 0.9), (-3.22, 0.78), (-3.5, 0.92)]
# The head is drawn in its own units (the big cat's), HEAD_S design units each.
HEAD_S, HEAD_FROM, HEAD_TO = 0.86, np.array((0, 2.0, 2.92)), np.array((0, 2.17, 2.99))
EAR_R = np.array((0.14, 0.075, 0.14))
HINGE = np.array((0, 2.44, 2.73))  # of the jaw, head units
GAPE = 17  # degrees the mouth is modelled open
CANINES = (((0.1, 2.985, 2.81), (0.098, 2.975, 2.665), 0.032), ((0.075, 3.02, 2.72), (0.075, 3.01, 2.865), 0.028))  # upper, lower: root, tip, radius


def to_head(P):
	return (P - HEAD_TO) / HEAD_S + HEAD_FROM


def from_head(p):
	return tuple((np.asarray(p) - HEAD_FROM) * HEAD_S + HEAD_TO)


def lips_z(q):
	"""Height of the closed lips: the upper lip hangs lower at the sides and towards the corners of the mouth."""
	return 2.785 - 0.1 * np.clip(np.abs(q[:, 0]) - 0.02, 0, 0.17) - 0.05 * smoothstep(2.95, 2.5, q[:, 1])


def mane_w(P):
	"""The mane follows the head round the face, the neck behind it and the chest over the shoulders."""
	ab = NECK_B - NECK_A
	t = ((P - NECK_A) @ ab) / float(ab @ ab)
	head = smoothstep(0.5, 1.15, t + 0.35 * (P[:, 1] - 1.9))
	chest = smoothstep(0.75, -0.15, t) * (1 - head)
	return {"Head": head, "Chest": chest, "Neck": 1 - head - chest}


def mane_mass(P):
	"""The mane without its locks: a collar round the face, the neck, the shoulders and the bib down the chest."""
	d = sd_ellipsoid(P, (0, 2.05, 3.05), (0.7, 0.33, 0.72), rot_x(-8))
	d = smin(d, sd_ellipsoid(P, (0, 1.6, 2.82), (0.76, 0.62, 0.85), rot_x(24)), 0.25)
	d = smin(d, sd_ellipsoid(P, (0, 1.02, 2.5), (0.76, 0.66, 0.7), rot_x(16)), 0.25)
	d = smin(d, sd_ellipsoid(np.abs(P * (1, 0, 0)) + P * (0, 1, 1), (0.4, 1.34, 2.2), (0.32, 0.38, 0.52), rot_x(-16)), 0.2)  # over the points of the shoulders
	d = smin(d, sd_ellipsoid(P, (0, 2.16, 2.6), (0.5, 0.38, 0.46)), 0.25)
	return smin(d, sd_ellipsoid(P, (0, 1.55, 2.08), (0.52, 0.5, 0.76), rot_x(-10)), 0.25)


def mane_flow(P):
	"""Which way the hair lies: back over the crown and nape, down the cheeks and shoulders, straight down the chest."""
	low = smoothstep(3.55, 2.9, P[:, 2])
	front = smoothstep(1.55, 2.05, P[:, 1]) * low
	out = 0.55 * np.tanh(P[:, 0] * 3) * smoothstep(2.6, 3.2, P[:, 2])
	lie = np.stack([out, -1 + 0.45 * low + 0.4 * front, -0.25 - 0.95 * low], 1)
	rays = np.stack([1.5 * P[:, 0], np.full(len(P), -0.5), 1.3 * (P[:, 2] - 3.0) - 0.4], 1)  # round the face it fans out
	return mix(lie, rays, smoothstep(1.8, 2.15, P[:, 1]) * smoothstep(2.2, 2.6, P[:, 2]))


def lock_sdf(pts, rad):
	"""A lock of hair along pts. Points far from it only get a lower bound of the distance (faster)."""
	mid = pts.mean(0)
	R = float((_len(pts - mid) + rad).max())

	def f(P):
		d = _len(P - mid) - R
		near = d < 0.1
		if near.any():
			Q = P[near]
			d[near] = np.min([sd_roundcone(Q, pts[i], pts[i + 1], rad[i], rad[i + 1]) for i in range(len(pts) - 1)], 0)
		return d
	return f


class Lion(Zone9Animal, BigCat):
	SPECIES = "Lion"
	VARIANTS = ["Golden", "White", "Dark", "Red"]
	K = 1.32
	MANE = True
	EAR = np.array((0.5, 2.2, 3.42))  # the right ear, head units: his stand clear of the mane
	TRIS = 5750
	SIZE = ((2.0, 2.9), (8.6, 9.4), (5.0, 5.4))
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 15, "Graze": 96, "Startle": 36, "Flee": 13, "Struggle": 26, "Exhausted": 72}
	GAITS0 = {
		"Walk": dict(duty=0.66, exc=1.35, lift=0.28, flex=40, phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": dict(duty=0.35, exc=1.95, lift=0.46, flex=42, phase={"BL": 0.0, "BR": 0.13, "FL": 0.47, "FR": 0.61}),
		"Flee": dict(duty=0.32, exc=2.3, lift=0.58, flex=48, phase={"BL": 0.0, "BR": 0.08, "FL": 0.47, "FR": 0.57}),
	}

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.45 * k
		self.LO, self.HI = (-1.35 * k, -4.6 * k, -0.06), (1.35 * k, 3.7 * k, 4.6 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 3.05 * k, 0.45 * k
		self.EYE = dict(r=0.066 * k, sink=0.74, origin=tuple(k * v for v in from_head((0.19, 2.3, 3.1))), aim=(0.1, 1, 0), gaze=(0.4, 0.92, 0.0))
		self.LID = dict(open=22, low=-34, close=19, low_close=13, angry=15)
		self.NECK = dict(at=(0, 1.8 * k, 2.83 * k), axis=(0, 0.87, 0.5), reach=1.6 * k)
		self.HEAD_LOOK = (0, -0.25 * k, -0.15 * k, (1.9 if self.MANE else 1.6) * k)
		super(BigCat, self).__init__(voxel_scale)  # BigCat's own set-up is replaced by the lines above

	def luau(self):
		"""His noose draws the mane in: it is measured a little way inside the hair, without the locks."""
		if self.MANE:
			self.march = lambda o, d, far=2.0: (lambda P: P[int(np.argmax(mane_mass(P / self.K) > -0.13))])(np.asarray(o, float) + np.linspace(0, far, 2001)[:, None] * unit(d))
		try:
			return super().luau()
		finally:
			self.__dict__.pop("march", None)

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(TAIL)]), spline(v, [(i, p[1]) for i, p in enumerate(TAIL)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.14, 0.08, len(out)), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.25, 2.5), (0, -0.35, 2.5), "Root"),
			"Spine": ((0, -0.35, 2.5), (0, 0.5, 2.5), "Hips"),
			"Chest": ((0, 0.5, 2.5), tuple(NECK_A), "Spine"),
			"Neck": (tuple(NECK_A), tuple(NECK_B), "Chest"),
			"Head": (tuple(NECK_B), (0, 2.95, 3.0), "Neck"),
			"Jaw": (from_head(HINGE), from_head((0, 2.98, 2.7)), "Head"),
		}
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			B["Ear" + s] = (from_head(c - np.array((sx * 0.06, 0, 0.09))), from_head(c + np.array((sx * 0.08, 0, 0.12))), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return {n: (tuple(v * self.K for v in h), tuple(v * self.K for v in t), p) for n, (h, t, p) in B.items()}

	# The mouth. Everything is drawn with the lips closed; sdf() drops the lower jaw by GAPE, so that the mesh gets
	# real lips and an inside, and skin() folds it shut again.
	def swing(self, P, deg):
		h = np.array(from_head(HINGE)) * self.K
		return (P - h) @ rot_x(deg).T + h

	def halves(self, P, canines=False):
		"""Distances to the head above the lips and to the lowered jaw."""
		k = self.K * HEAD_S
		f = self.shut_sdf
		q = to_head(P / self.K)
		up = np.maximum(f(P), (lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(2.46, 2.62, c[:, 1])
		low = np.maximum(f(C) * (1 - t) + own * t, (c[:, 2] - lips_z(c)) * k)
		up = np.maximum(up, -k * sd_ellipsoid(q, (0, 2.78, 2.77), (0.12, 0.2, 0.05)))  # a hollow palate
		if canines:
			up, low = (np.minimum(d, k * sd_roundcone(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1), a, b, r, 0.006))
				for d, p, (a, b, r) in zip((up, low), (q, c), CANINES))
		return up, low

	def shut_sdf(self, P):
		"""The pipeline's sdf(), skipping the locks far from each bunch of points."""
		out, n = np.empty(len(P)), 512
		order = np.arange(len(P)) if len(P) <= n else np.lexsort(np.floor(P / (0.2 * self.K)).T)
		for i in range(0, len(P), n):
			at = order[i:i + n]
			Q = P[at]
			mid = (Q.min(0) + Q.max(0)) / 2
			R = float(_len(Q - mid).max())
			d = None
			for p in self.PARTS:
				ball = getattr(p, "ball", None)
				if ball is not None and np.linalg.norm(mid - ball[0]) - R - ball[1] > 0.15:
					continue
				v = p.sdf(Q)
				d = v if d is None else smin(d, v, p.k)
			out[at] = d
		return np.maximum(out, -P[:, 2])

	def sdf(self, P):
		out = self.shut_sdf(P)
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1]) & (_len(P - h) < 1.5 * self.K)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - h[1]))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1] - 0.12) & (_len(P - h) < 1.5 * self.K)
		w = np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m], canines=True)
			w[m] = smoothstep(-0.015, 0.015, up - low) * smoothstep(h[1] - 0.12, h[1] + 0.16, P[m][:, 1])
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	def build_mesh(self):
		"""The usual mesh, plus the four canines: too fine for the field, so they are small cones set into the gums."""
		ob = super().build_mesh()
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		n0 = len(V)
		for up, (a, b, r) in zip((True, False), CANINES):
			for sx in (-1, 1):
				a1, b1 = np.array(a) * (sx, 1, 1), np.array(b) * (sx, 1, 1)
				d = unit(b1 - a1)
				e = unit(np.cross(d, (0, 1, 0)))
				g = np.cross(d, e)
				ring = lambda c, q: [c + q * (math.cos(TAU * i / 6) * e + math.sin(TAU * i / 6) * g) for i in range(6)]
				pts = np.array([from_head(p) for p in ring(a1, r) + ring((a1 + b1) / 2, r * 0.72) + [b1]]) * self.K
				n = len(V)
				V += [tuple(p) for p in (pts if up else self.swing(pts, -GAPE))]
				for i in range(6):
					j = (i + 1) % 6
					F += [(n + i, n + j, n + 6 + j, n + 6 + i), (n + 6 + i, n + 6 + j, n + 12)]
				F.append(tuple(n + i for i in reversed(range(6))))
		self.kind = np.concatenate([self.kind, np.full(len(V) - n0, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def regions(self, P):
		return super().regions(self.closed(P))

	def skin(self, ob, arm):
		P = np.array([v.co[:] for v in ob.data.vertices])
		w = np.where(self.kind == Z.BODY, self.jaw_w(P), 0)
		P = P + w[:, None] * (self.swing(P, GAPE + 1.8) - P)
		ob.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
		ob.data.update()
		super().skin(ob, arm)
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(w > 0.02)[0]:  # the parts give the jaw to the head: share it out
			v = ob.data.vertices[int(i)]
			g = next((g.weight for g in v.groups if g.group == head.index), 0)
			if g > 0:
				jaw.add([int(i)], g * float(w[i]), "REPLACE")
				head.add([int(i)], g * float(1 - w[i]), "REPLACE")

	def locks(self):
		"""The mane's locks, (points, radii), in mirrored pairs. Each starts just under the mane, follows the way the hair
		lies, lifts a little at its tip and hangs free past the edge of the mane."""
		rng = random.Random(5)
		ground = lambda p: float(min(mane_mass(p[None])[0], self.trunk(p[None])[0]))

		def onto(p, h):  # move p to height h over the mane and body
			for _ in range(6):
				g = np.array([ground(p + e) - ground(p - e) for e in np.eye(3) * 0.01])
				p = p - unit(g) * (ground(p) - h)
			return p
		roots, out = [], []
		tries = 0
		while tries < 3000:
			tries += 1
			c = NECK_A + (NECK_B - NECK_A) * rng.uniform(-0.1, 1.2) + np.array([0, 0, rng.uniform(-0.55, 0.25)])
			d = unit([abs(rng.gauss(0, 1)), rng.gauss(0, 0.7), rng.gauss(0, 1)])
			t = np.linspace(0, 1.6, 200)
			q = c + t[:, None] * d
			hit = np.argmax(mane_mass(q) > 0)
			p = q[hit]
			if hit == 0 or p[0] < 0.07 or p[0] > 0.3 and p[1] < 1.3 and p[2] < 2.15 or _len(p - np.array(from_head(self.EAR))) < 0.2 or float(self.trunk(p[None])[0]) < 0.02:
				continue
			face = smoothstep(1.75, 2.15, p[1] + 0.1 * (p[2] - 3))
			if any(_len(p - r) < 0.215 - 0.055 * face for r in roots):
				continue
			roots.append(p)
			low = float(smoothstep(3.3, 2.5, p[2]))
			long = rng.uniform(0.7, 1.25) * (0.5 + 0.38 * low - 0.08 * float(face) * (1 - low))
			size = rng.uniform(0.085, 0.13) * (1 - 0.1 * float(face))
			turn, curl = rng.uniform(-22, 22), rng.uniform(-16, 16)
			if p[1] < 1.2:  # the hem lies close and even
				long, turn, curl = long * (0.72 if p[2] > 2.5 else 0.5), turn * 0.5, curl * 0.4
			n = 5
			pts = [onto(p, -0.035)]
			for i in range(1, n):
				f = mane_flow(pts[-1][None])[0]
				g = unit([ground(pts[-1] + e) - ground(pts[-1] - e) for e in np.eye(3) * 0.01])
				f = unit(f - (f @ g) * g)
				a = math.radians(turn + curl * i)
				f = f * math.cos(a) + np.cross(g, f) * math.sin(a)
				q = onto(pts[-1] + f * long / (n - 1), -0.03 + (0.13 - 0.01 * float(face)) * (i / (n - 1)) ** 1.5)
				q[0] = max(q[0], 0.02)
				pts.append(q)
			pts = np.array(pts)
			if ((pts[:, 0] > 0.2) & (pts[:, 1] < 1.35) & (pts[:, 2] < 1.85)).any():  # none may run down a leg
				continue
			rad = size * np.array([0.8, 1.0, 0.9, 0.62, 0.2])
			out.append((pts, rad))
			out.append((pts * np.array([-1, 1, 1]), rad))
		return out

	def parts(self):
		K, out = self.K, []
		girl = not self.MANE
		m = 0.0 if girl else 1.0  # how much of the male's extra bulk

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		# A long level back, a ribcage as deep as the forelegs are long below it, and a belly tucked up at the loin.
		add("barrel", lambda P: sd_roundbox(P, (0, -0.2, 2.42), (0.43 + 0.07 * m, 1.6, 0.43 + 0.02 * m), 0.4), 0, torso_w, "torso")
		add("ribs", ell((0, 0.6, 2.2), (0.53 + 0.09 * m, 1.1, 0.75 + 0.03 * m), rot_x(-3)), 0.3, torso_w, "torso")
		add("belly", ell((0, -0.4, 2.2), (0.44 + 0.07 * m, 0.95, 0.46 + 0.05 * m), rot_x(-7)), 0.35, torso_w, "torso")
		add("rump", ell((0, -1.35, 2.4), (0.43 + 0.04 * m, 0.58, 0.48 + 0.02 * m)), 0.3, torso_w, "torso")
		add("breast", ell((0, 1.36, 2.12), (0.39 + 0.05 * m, 0.38, 0.55), rot_x(-12)), 0.25, const_w(Chest=1), "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: {"Chest": np.full(len(P), 0.7), f"LegF{s}_Upper": np.full(len(P), 0.3)})(s)
			arm = (lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.25 + 0.6 * smoothstep(2.15, 1.6, P[:, 2])))(s)
			add("blade" + s, ell((sx * 0.2, 0.92, 2.74), (0.12, 0.34, 0.25), rot_x(-16)), 0.14, fore, "torso")
			add("shoulder" + s, ell((sx * (0.4 + 0.04 * m), 1.1, 2.16), (0.23 + 0.05 * m, 0.4, 0.62), rot_x(-20)), 0.12, fore, "torso")
			add("triceps" + s, ell((sx * (0.42 + 0.03 * m), 0.74, 1.84), (0.17 + 0.02 * m, 0.3, 0.34), rot_x(24)), 0.1, arm, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.2 + 0.65 * smoothstep(2.3, 1.6, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.34, -1.22, 2.1), (0.27 + 0.035 * m, 0.52, 0.67), rot_x(10)), 0.13, thigh, "torso")
			add("flank" + s, ell((sx * 0.3, -0.72, 1.98), (0.15, 0.42, 0.3), rot_x(18)), 0.25, torso_w, "torso")
			add("knee" + s, ell((sx * 0.4, -1.03, 1.56), (0.165 + 0.015 * m, 0.2, 0.34), rot_x(20)), 0.18, thigh, "leg")
			add("calf" + s, cone((sx * 0.41, -1.12, 1.45), (sx * 0.4, -1.84, 1.05), 0.2 + 0.01 * m, 0.1), 0.14, thigh, "leg")

		def neck_w(P):
			t = seg_t(P, NECK_A, NECK_B)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(NECK_A, NECK_B, 0.5 + 0.04 * m, 0.37 + 0.02 * m), 0.25, neck_w, "torso")
		add("throat", cone((0, 1.42, 2.22), (0, 2.12, 2.74), 0.4, 0.23), 0.22, neck_w, "torso")

		# The head, in head units: a broad flat skull, a small stop, a wide straight nose, a deep square muzzle, a strong chin.
		def head(name, sdf, k, region, bones=None):
			add(name, lambda P: sdf(to_head(P)) * HEAD_S, k * HEAD_S, bones or const_w(Head=1), region)
		w = 0.94 if girl else 1.0
		head("skull", ell((0, 2.12, 3.08), (0.42 * w, 0.46, 0.32)), 0.16, "head")
		tilt = rot_x(-14)
		head("bridge", lambda P: sd_roundbox((P - np.array((0, 2.72, 2.99))) @ tilt, (0, 0, 0), (0.165 * w, 0.42, 0.14), 0.1), 0.12, "head")
		head("snout", lambda P: sd_roundbox(P, (0, 2.68, 2.85), (0.225 * w, 0.36, 0.19), 0.15), 0.12, "head")
		for s, sx in SIDES.items():
			head("cheek" + s, ell((sx * 0.295 * w, 2.33, 2.93), (0.17, 0.32, 0.22)), 0.16, "head")
			head("jowl" + s, cone((sx * 0.26 * w, 2.2, 2.74), (sx * 0.13 * w, 2.76, 2.68), 0.175, 0.125), 0.12, "head")
			head("brow" + s, cone((sx * 0.12, 2.59, 3.15), (sx * 0.32 * w, 2.49, 3.185), 0.07, 0.065), 0.1, "head")
			head("pad" + s, ell((sx * 0.125 * w, 2.91, 2.875), (0.155 * w, 0.215, 0.145), rot_x(-4)), 0.06, "muzzle")
		head("nose", ell((0, 3.09, 2.97), (0.125 * w, 0.06, 0.066), rot_x(-14)), 0.04, "nose")
		head("chin", ell((0, 2.94, 2.67), (0.175 * w, 0.17, 0.125)), 0.06, "muzzle")
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			if self.MANE:  # a stem through the hair
				head("root" + s, cone(tuple(c * (0.6, 1, 1) - np.array((0, 0.06, 0.16))), tuple(c - np.array((sx * 0.05, 0.12, 0.09))), 0.12, 0.07), 0.08, "mane")
			a, b = c - np.array((sx * 0.05, 0, 0.08)), c + np.array((sx * 0.06, 0, 0.1))
			ear_w = (lambda a, b, n: lambda P: (lambda v: {n: v, "Head": 1 - v})(smoothstep(0.0, 0.4, seg_t(to_head(P), a, b))))(a, b, "Ear" + s)
			turn = rot_z(-sx * 30) @ rot_y(sx * 34)
			hollow = c + turn @ np.array((0, 0.085, 0.015))
			head("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, EAR_R, t), -sd_ellipsoid(P, h, (0.1, 0.095, 0.1), t)))(tuple(c), tuple(hollow), turn), 0.05, "ear", ear_w)

		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		# The tail's tuft: a drop of hair with a ragged end.
		p0, e = pts[-5], pts[-1]
		d = unit(e - p0)
		add("tuft", lambda P: sd_roundcone(P, p0, e, 0.08, 0.14), 0.05, const_w(Tail4=1), "tuft")
		for i, (x, z, n) in enumerate(((0, 0.1, 0.3), (0.08, 0.0, 0.22), (-0.08, 0.0, 0.22), (0, -0.08, 0.16))):
			o = np.array((x, 0, z))
			add(f"tuft{i}", cone(e + o * 0.4, e + d * n + o * 1.1, 0.11, 0.022), 0.05, const_w(Tail4=1), "tuft")

		for fb, L, par, r in (("F", FRONT, "Chest", (0.27, 0.2 + 0.03 * m, 0.14 + 0.015 * m)), ("B", BACK, "Hips", (0.27, 0.125 + 0.01 * m, 0.13 + 0.01 * m))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				low = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.2)
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.15, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.06, low, "leg")
				if fb == "F":  # the point of the elbow, the forearm's muscle and the wrist
					add("elbow" + s, cone((x, 0.6, 1.52), (x, 0.44, 1.6), 0.13, 0.075), 0.08, upper_w, "leg")
					add("forearm" + s, ell((x + sx * 0.02, 0.72, 1.24), (0.19 + 0.035 * m, 0.23 + 0.02 * m, 0.34), rot_x(12)), 0.08, low, "leg")
					add("wrist" + s, ell((x, 0.88, 0.5), (0.145 + 0.01 * m, 0.16, 0.14)), 0.06, low, "leg")
				else:  # the heel bone standing out behind the hock
					add("hock" + s, cone((x, -1.92, 0.98), (x, -2.02, 1.12), 0.105, 0.055), 0.07, low, "leg")
				foot = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.36, 0.24, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g + 0.02, 0.145), (0.22 + 0.02 * m, 0.31, 0.165)), 0.05, foot, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):  # toes
					add(f"toe{fb}{s}{i}", ell((x + i * 0.1, g + 0.25 - 0.05 * abs(i), 0.11), (0.062, 0.12, 0.112)), 0.03, foot, "paw")
		trunk = [p for p in out if p.region == "torso" or p.name.startswith(("upperF", "skull", "cheek"))]
		self.trunk = lambda P: np.min([p.sdf(P * K) for p in trunk], 0) / K
		if self.MANE:
			add("mass", mane_mass, 0.06, mane_w, "mane", 0.05)
			self._locks = self.locks()
			for i, (p, r) in enumerate(self._locks):
				add(f"lock{i}", lock_sdf(p, r), 0.035, mane_w, "mane", 0.05)
				mid = p.mean(0)
				out[-1].ball = mid * K, float((_len(p - mid) + r).max()) * K
		return out

	def uv_scale(self, c):
		c = c / self.K
		if c[1] > 2.3 and c[2] > 2.6:
			return 2.1
		return 1.25 if c[1] > 1.2 and c[2] > 1.8 else 1.0

	# -- coat --
	COMMON = dict(nose=rgb(150, 92, 78), mouth=rgb(58, 38, 36), gum=rgb(120, 58, 58), tongue=rgb(196, 106, 104), tooth=rgb(240, 230, 206), liner=rgb(40, 28, 26), inner=rgb(226, 164, 120),
		pale=rgb(240, 222, 194), iris=rgb(214, 142, 44))
	COATS = {
		"Golden": dict(COMMON, coat=rgb(214, 151, 93), back=rgb(190, 126, 70), root=rgb(236, 151, 88), mane=rgb(172, 90, 44), deep=rgb(82, 44, 30), ear=rgb(72, 48, 38), paw=rgb(230, 188, 136)),
		"White": dict(COMMON, coat=rgb(226, 202, 166), back=rgb(210, 182, 142), root=rgb(240, 220, 182), mane=rgb(218, 186, 140), deep=rgb(174, 134, 94), pale=rgb(248, 240, 222), ear=rgb(190, 166, 140),
			paw=rgb(242, 228, 204), nose=rgb(206, 142, 130), liner=rgb(84, 64, 56), mouth=rgb(108, 78, 72), inner=rgb(238, 212, 192), iris=rgb(140, 172, 186)),
		"Dark": dict(COMMON, coat=rgb(194, 146, 100), back=rgb(166, 120, 78), root=rgb(150, 98, 60), mane=rgb(60, 42, 35), deep=rgb(29, 23, 23), pale=rgb(234, 214, 184), ear=rgb(46, 35, 33),
			paw=rgb(208, 166, 120), nose=rgb(84, 58, 54), iris=rgb(218, 152, 46)),
		"Red": dict(COMMON, coat=rgb(188, 112, 68), back=rgb(158, 86, 50), root=rgb(186, 98, 52), mane=rgb(118, 50, 30), deep=rgb(58, 27, 23), pale=rgb(242, 214, 182), ear=rgb(64, 37, 31),
			paw=rgb(208, 142, 96), nose=rgb(118, 70, 62)),
		"Lioness": dict(COMMON, coat=rgb(212, 158, 100), back=rgb(186, 130, 78), root=rgb(190, 138, 82), mane=rgb(110, 72, 48), deep=rgb(62, 41, 33), ear=rgb(76, 53, 43), paw=rgb(230, 194, 146)),
	}

	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1) and crease shading (0..1), the same for every colour. The mane's hair is long and coarse."""
		key = len(P)
		cache = self.__dict__.setdefault("_detail", {})
		if key not in cache:
			strands, crease = super().coat_detail(P, N, region)
			strands = strands.copy()
			m = np.isin(region, ["mane", "tuft"])
			if m.any():
				q = P[m] / self.K
				flow = mane_flow(q)
				flow[region[m] == "tuft"] = (0, -1, 0.5)
				strands[m] = 0.45 * Z.fur_strands(q, N[m], flow, 0.03, 0.5, 28) + 0.35 * Z.fur_strands(q, N[m], flow, 0.07, 0.9, 24)
			cache[key] = strands, crease
		return cache[key]

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		key = len(P)
		cache = self.__dict__.setdefault("_shapes", {})  # the same for every colour
		if key not in cache:
			P = self.closed(P)
			cache[key] = P, self.shut_sdf(P) / self.K, np.stack([p.sdf(P) for p in self.PARTS], 1).astype(np.float32) / self.K
		P, inside_mouth, D = cache[key]
		R = np.array([p.region for p in self.PARTS])
		names = [p.name for p in self.PARTS]
		P = P / self.K
		w = 1.0 if self.MANE else 0.94  # her head is narrower
		H = to_head(P)  # the face is painted in head units
		C = self.COATS[variant]
		x, y, z = P.T
		hx, hy, hz = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		face = np.isin(region, ["head", "muzzle"])
		mane = region == "mane"
		body = ~head & ~is_leg & ~mane

		def soft(c, r, e=0.3, Q=H):
			return smoothstep(1 + e, 1 - e, _len((Q - np.array(c)) / np.array(r)))

		def both(c, r, e=0.3):  # the same patch on both sides
			return soft(c, r, e, np.stack([hx, hy, hz], 1))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.75 * smoothstep(2.3, 2.95, z) * smoothstep(0.0, 0.8, nz) * body)
		col = mix(col, C["back"], 0.6 * head * smoothstep(3.2, 3.36, hz) + 0.35 * head * smoothstep(0.13, 0.05, hx) * smoothstep(3.0, 3.1, hz))
		# Pale belly, throat, inner legs, muzzle, chin and the patches over and under the eyes.
		pale = 0.85 * smoothstep(2.0, 1.65, z) * smoothstep(0.2, -0.5, nz) * body * (region != "tail")
		pale = np.maximum(pale, 0.7 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, 0.95 * smoothstep(2.85, 2.5, z) * smoothstep(1.2, 1.6, y) * smoothstep(0.42, 0.2, ax) * body * (0 if self.MANE else 1))
		pale = np.maximum(pale, both((0.13, 2.96, 2.86), (0.22, 0.27, 0.15), 0.25) * head)
		pale = np.maximum(pale, 0.95 * head * smoothstep(2.79, 2.66, hz) * smoothstep(2.1, 2.5, hy))
		pale = np.maximum(pale, 0.3 * both((0.2, 2.6, 3.2), (0.12, 0.16, 0.05), 0.5) * (region == "head"))
		for e in self.eyes.values():
			c = to_head(e["c"] / self.K)
			pale = np.maximum(pale, 0.85 * soft(c + np.array([e["sx"] * 0.01, 0.02, -0.11]), (0.13, 0.17, 0.05), 0.45) * (region == "head"))
		col = mix(col, C["pale"], pale)
		if self.MANE:  # the mane's dark fringe runs on under the chest
			col = mix(col, C["deep"], 0.9 * body * smoothstep(0.75, 1.0, y + 0.1 * strands) * smoothstep(2.3, 2.0, z))
		# The mane: golden round the face, darker behind and below, darkest at the tips; each lock its own shade.
		if mane.any():
			L = D[mane][:, [n.startswith("lock") for n in names]]
			J = np.argmin(L, 1)
			pts = [p for p, _ in self._locks]
			along = np.zeros(mane.sum())
			Q = P[mane]
			for j in np.unique(J):
				q = J == j
				along[q] = np.clip(((Q[q] - pts[j][0]) @ (pts[j][-1] - pts[j][0])) / ((pts[j][-1] - pts[j][0]) @ (pts[j][-1] - pts[j][0])), 0, 1)
			on = smoothstep(0.03, 0.0, L.min(1))
			wob = 0.25 * (Z.noise3(Q * 4) - 0.5) + 0.12 * strands[mane]
			dark = smoothstep(2.3, 1.35, Q[:, 1] + 0.12 * (Q[:, 2] - 3.0) + wob) * 0.75 + 0.5 * smoothstep(2.75, 1.75, Q[:, 2] + wob)
			rim = _len(np.stack([Q[:, 0], 0.9 * (Q[:, 2] - 3.05)], 1)) + 0.5 * wob  # and outwards from the face
			dark = np.maximum(dark, 0.62 * smoothstep(0.42, 0.85, rim) * smoothstep(1.7, 2.0, Q[:, 1]))
			dark = dark + on * (0.42 * along - 0.12) + 0.08 * np.sin((J // 2) * 2.4) * on
			c = mix(np.tile(C["root"], (len(Q), 1)), C["mane"], smoothstep(0.1, 0.6, dark))
			c = mix(c, C["deep"], smoothstep(0.55, 1.35, dark))
			# Light and dark hairs, and thinner hair over the coat at the edge.
			c = mix(c, C["root"], 0.3 * smoothstep(0.35, 1.0, strands[mane]))
			c = mix(c, C["deep"], 0.35 * smoothstep(0.2, 1.0, -strands[mane]))
			col[mane] = c
		if self.MANE:  # the short hair where the face runs into the mane
			gap = D[:, R == "mane"].min(1)
			col = mix(col, C["root"], 0.85 * smoothstep(0.17, 0.0, gap + 0.03 * strands) * (region == "head"))
		# The tuft, fading into the tail.
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t + 0.02 * strands
		tail = np.isin(region, ["tail", "tuft"])
		col = mix(col, C["mane"], tail * smoothstep(0.78, 0.88, s))
		col = mix(col, C["deep"], 0.85 * tail * smoothstep(0.86, 0.97, s))
		# Ears: dark backs, soft inside.
		ear = (region == "ear") | (D[:, R == "ear"].min(1) < 0.012)
		inside = both(self.EAR + np.array((0.05, 0.06, 0.01)), (0.1, 0.09, 0.1), 0.2) * smoothstep(-0.1, 0.35, N[:, 1])
		rim = smoothstep(0.07, 0.12, hz - self.EAR[2])
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], np.maximum(rim * 0.5, smoothstep(0.1, 0.4, N[:, 1])))
		col = np.where(ear[:, None], mix(ec, mix(np.tile(C["inner"], (len(P), 1)), C["ear"], 0.6 * both(self.EAR + np.array((0.03, 0.05, -0.02)), (0.06, 0.1, 0.07), 0.5)), inside), col)
		# A wide nose pad with nostrils, the split under it, the lips and the whisker spots.
		pad = np.maximum(soft((0, 3.12, 2.985), (0.135 * w, 0.085, 0.062), 0.12), soft((0, 3.14, 2.93), (0.075, 0.07, 0.055), 0.15)) * np.isin(region, ["nose", "muzzle", "head"])
		col = mix(col, C["nose"], pad)
		col = mix(col, C["nose"] * 0.28, both((0.07 * w, 3.145, 2.965), (0.032, 0.06, 0.02)) * pad)
		line = smoothstep(0.014, 0.005, hx) * smoothstep(3.0, 3.05, hy) * (hz < 2.96) * (hz > 2.78)
		line = np.maximum(line, smoothstep(0.018, 0.006, np.abs(hz - lips_z(H))) * smoothstep(2.46, 2.54, hy))
		col = mix(col, C["mouth"], 0.9 * line * face)
		for dy, dz in ((0.06, 0.02), (-0.02, 0.035), (-0.1, 0.045), (0.05, -0.035), (-0.03, -0.025), (-0.11, -0.015)):
			for sx in (-1, 1):
				p = to_head(self.march(np.array(from_head((sx * 0.1, 2.92 + dy, 2.89 + dz))) * self.K, (sx, 0.55, 0)) / self.K)
				col = mix(col, C["mouth"], 0.75 * soft(p, (0.012, 0.012, 0.012)) * (region == "muzzle"))
		# Eye liner running down to the muzzle.
		for e in self.eyes.values():
			c = to_head(e["c"] / self.K)
			d = _len(H - c) * HEAD_S * self.K / self.EYE["r"]
			col = mix(col, C["liner"], 0.92 * soft(c, (0.086, 0.1, 0.08), 0.28) * (0.2 + 0.8 * smoothstep(1.13, 1.18, d)) * head)  # softer on the lids
			a, b = c + np.array([-e["sx"] * 0.05, 0.06, -0.03]), c + np.array([-e["sx"] * 0.1, 0.17, -0.12])
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.75 * smoothstep(0.032, 0.012, _len(H - (a + t[:, None] * (b - a)))) * (region == "head"))
		# Toes.
		col = mix(col, C["paw"], 0.7 * (region == "paw") * smoothstep(0.35, 0.15, z))
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.016, 0.005, np.abs(ax - LEG_X - i * 0.1)) * smoothstep(g + 0.2, g + 0.26, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.24))
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		hair = np.where(np.isin(region, ["mane", "tuft"]), 0.17, 0.1) * (1 - pad)
		col = col * (light * (1 + hair * strands) * (1 - np.where(ear, 0.15, np.where(mane, 0.36, 0.4)) * crease))[:, None]
		# Inside the mouth: whatever the closed lips hide.
		deep = smoothstep(-0.012, -0.03, inside_mouth) * (hy > 2.4) * head
		m = mix(np.tile(C["gum"], (len(P), 1)), C["mouth"] * 0.6, smoothstep(2.85, 2.55, hy))
		m = mix(m, C["tongue"], smoothstep(0.12, 0.09, hx) * smoothstep(3.03, 2.98, hy) * (nz > 0.2))
		col = mix(col, m, deep)
		q = np.stack([hx, hy, hz], 1)
		tooth = np.min([sd_roundcone(q, a, b, r, 0.006) for a, b, r in CANINES], 0)
		return mix(col, C["tooth"], smoothstep(0.014, 0.004, tooth) * deep)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=20, ring=62, lid=0.92)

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
			b["Neck"] = (Rz(10 * s(1)) @ Rx(-42 + 1.5 * s(2)), v(0, 0.1, -0.04))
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
			tail(Rx(12 + 1.5 * sway), Rx(3), Rz(4 * sway) @ Rx(-4), Rz(6 * s(1, -0.1)) @ Rx(-10))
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


class Lioness(Lion):
	VARIANTS = ["Lioness"]
	CLIP_FILES = False
	MANE = False
	EAR = np.array((0.375, 2.04, 3.29))
	TRIS = 4900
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
