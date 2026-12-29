"""Farmerville brachiosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/brachiosaurus.py --preview     # options in zone6_common.py and dino_common.py

The giant of the Golden City: front legs longer than the hind ones, so the back falls from high shoulders to a short,
thick-based tail; a huge deep barrel of a chest; a long strong neck that rises steeply out of the shoulders; and a small
head with a high arch over and in front of the eyes, a clear step down to a long, broad, rounded snout, and the nostrils
low at the front of it. The hands are upright columns without toes, with one thumb claw on the inside; the hind feet are
broad, with three claws on the inner toes. Built to a skeletal drawing at 36 of its pixels a stud and to the skull of the
Berlin mount, with the neck leaning further forward: a zone's gate is 20 high.

Clips (24 fps): Idle 72, Walk 48 and Run 26 (one foot at a time, never two of the same end in the air; a fast amble, not
a gallop), Graze 120 (front legs splayed, the neck swept down to the ground), Startle 40 (a heave of the neck and a stamp
of both hands), Flee 20, Struggle 36, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import math
import os
import sys
from collections import defaultdict

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from dino_common import (SIDES, TAU, Dino, _len, bands, cone, ell, fbm, gait, main, mix, rgb, rot_x, smoothstep, spline, unit)  # noqa: E402
from golden_city_common import SealedMouth  # noqa: E402

HEAD_AT, TILT = (9.12, 17.93), 22.0


def on_head(x, a, b):
	"""A point of the head (dino_common.py's head coordinates) in studs."""
	t = math.radians(TILT)
	return (x, HEAD_AT[0] + a * math.cos(t) + b * math.sin(t), HEAD_AT[1] - a * math.sin(t) + b * math.cos(t))


def amble(frames, duty, exc, lift, shift, drop, curl):
	"""An elephant's gait: hind foot, front foot of the same side, then the other side."""
	return gait(frames, duty, exc, {"BL": 0.0, "FL": shift, "BR": 0.5, "FR": 0.5 + shift}, lift, track=0.12, drop=drop, curl=curl, fold=8,
		front=dict(track=0.16, elbow=[(0, 3), (0.35, 0), (0.8, 2), (1, -2), (1.4, -20), (1.8, 0)]))


class Brachiosaurus(SealedMouth, Dino):
	SPECIES = "Brachiosaurus"
	VARIANTS = ["Moss", "Sandy", "SlateBlue", "ClayRed"]
	BIPED = False
	SPINE = [(-15.0, 1.7, 0.07, 0.08, 0.08), (-12.2, 2.0, 0.17, 0.18, 0.18), (-10.4, 2.3, 0.29, 0.31, 0.31), (-8.7, 2.68, 0.44, 0.48, 0.48),
		(-7.1, 3.18, 0.66, 0.68, 0.74), (-5.5, 3.72, 0.95, 0.94, 1.04), (-4.0, 4.12, 1.26, 1.18, 1.34), (-2.6, 4.4, 1.62, 1.42, 1.85),
		(-1.0, 4.95, 2.08, 1.9, 2.36), (0.5, 5.9, 2.4, 2.25, 2.68), (1.9, 7.15, 2.02, 2.1, 2.3), (3.0, 8.5, 1.4, 1.66, 1.6),
		(3.85, 10.0, 1.02, 1.3, 1.2), (4.48, 11.6, 0.82, 1.03, 0.99), (5.03, 13.2, 0.7, 0.87, 0.85), (5.72, 14.8, 0.62, 0.74, 0.74),
		(6.68, 16.22, 0.55, 0.62, 0.65), (7.8, 17.2, 0.49, 0.48, 0.57), (8.8, 17.72, 0.43, 0.38, 0.48), (9.35, 17.78, 0.3, 0.26, 0.32)]
	TAIL_CUTS = (6.5, 5.2, 3.9, 2.6, 1.3)
	FORE_CUTS = (8.0, 9.4, 11.0, 12.2, 13.3, 14.4, 15.5, 16.55, 17.6)
	RIBS = (7.8, 10.2)
	HIND = dict(x=1.15, top=(-2.75, 4.5), knee=(-2.33, 2.5), ankle=(-2.85, 0.95), ball=(-2.62, 0.34), ground=-2.45, toe=0.3, soft=(0.4, 0.28, 0.18, 0.14))
	FRONT = dict(x=1.28, blade=(1.5, 7.5), top=(2.6, 5.9), joint=(2.1, 3.1), foot=(2.4, 1.3), ground=2.46, toe=0.0, soft=(0.5, 0.32, 0.2, 0.14))
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 1.62
	LIP = [(0.72, -0.365), (0.88, -0.34), (1.12, -0.33), (1.4, -0.34), (1.75, -0.355)]
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET, GAPE = (0.14, -0.42), (0.12, 0.1), 0.2, 20
	NOSTRILS = (0.16, 1.4, -0.03, 0.062, 0.034, 28)
	MEAL = 0.12
	PUPIL, IRIS = 34, 58  # a dark, calm eye with a wide round pupil, as in the films
	EYE = dict(r=0.098, sink=0.6, origin=on_head(0.02, 0.47, 0.1), aim=(1, 0.05, 0.08), gaze=(0.9, 0.42, 0.0))
	LID = dict(Dino.LID, close=38, low_close=32)
	EYE_UV = (5.0, 3.6)
	EYE_SEGS, LID_SEGS = 16, 12
	HEAD_LOOK = (0, 0.12, -0.16, 2.2)
	NECK = dict(at=(0, 4.9, 12.8), axis=(0, 0.38, 0.92), reach=2.0)
	VOXEL = 0.055
	LO, HI = (-3.0, -15.4, -0.1), (3.0, 11.8, 19.0)
	SIZE = ((3.8, 5.2), (24.5, 26.5), (18.0, 19.0))
	TOE, HEEL, SOLE = 0.95, -0.75, 1.1
	SLIDE = 0.3
	START_AIR = 0
	SCALE = 0.07
	TRIS = 5850
	FACE_DETAIL = 0.007
	CLIPS = dict(Dino.CLIPS, Graze=120, Startle=40, Struggle=36)
	GAIT = {"Walk": amble(48, 0.74, 3.0, 0.22, 0.24, 22, 30), "Run": amble(26, 0.58, 3.7, 0.32, 0.22, 26, 38), "Flee": amble(20, 0.53, 4.1, 0.38, 0.21, 28, 42)}
	M = dict(look=13, breath=0.4, sway=0.02, tail=4,
		walk=dict(bob=0.012, roll=1.6, yaw=2.2, sway=0.025, pump=2.2, tail=4),
		run=dict(bob=0.02, roll=1.6, yaw=2.4, sway=0.015, pitch=-0.5, neck=-8, pump=3.4, tail=4.5, lift=-5),
		flee=dict(bob=0.026, roll=1.8, yaw=2.8, sway=0.01, pitch=-1, neck=-15, pump=4.4, tail=5.5, lift=-9, jaw=-9),
		graze=dict(hips=-5, chest=-10, neck=-104, head=52, crouch=0.02, bow=0.035, bites=3, up=0.2),
		struggle=dict(back=0.05, crouch=0.04, pitch=3.5, thrash=16, step=0.13, tail=10, neck=8),
		exhausted=dict(crouch=0.035, pitch=-1, neck=-68, head=44, jaw=0.4, heave=0.035, bow=0.04))
	BEND = (0.27, 0.25, 0.2, 0.14, 0.09, 0.05)  # how the neck shares a big bend, shoulders first
	SPLAY = 1.25  # how far out the front feet stand while it eats from the ground
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(4.6, 9.6), (5.15, 11.5), (5.6, 13.0), (6.25, 14.45), (7.2, 15.8)], 0.05, 0.13, 1),  # throat line
		([(2.05, 10.0), (2.75, 9.35), (3.55, 8.9), (4.2, 8.7)], 0.07, 0.12, 1),  # foot of the neck
		([(1.65, 9.2), (2.4, 8.45), (3.2, 7.95), (3.9, 7.7)], 0.075, 0.13, 1),
		([(2.9, 11.0), (3.45, 10.6), (4.3, 10.2)], 0.045, 0.1, 1),
		([(1.0, 8.3), (0.75, 7.3), (0.95, 6.2), (1.35, 5.2), (1.3, 4.4)], 0.085, 0.13, 1),  # behind the shoulder
		([(0.35, 7.6), (0.1, 6.6), (0.25, 5.6)], 0.04, 0.12, 1),
		([(2.9, 3.6), (2.3, 3.35), (1.5, 3.5)], 0.055, 0.09, -1),  # elbow
		([(2.8, 2.95), (2.2, 2.75), (1.6, 2.9)], 0.045, 0.08, -1),
		([(2.95, 1.42), (2.4, 1.3), (1.9, 1.42)], 0.035, 0.07, -1),  # wrist
		([(-1.4, 5.2), (-1.35, 4.2), (-1.5, 3.3), (-1.8, 2.7)], 0.08, 0.13, -1),  # groin, in front of the thigh
		([(-1.7, 2.6), (-2.3, 2.32), (-3.0, 2.42)], 0.05, 0.085, 1),  # knee
		([(-1.8, 2.15), (-2.45, 1.86), (-3.1, 1.95)], 0.035, 0.08, 1),
		([(-2.3, 1.05), (-2.8, 0.9), (-3.4, 1.02)], 0.035, 0.065, 1),  # ankle
		([(-4.4, 5.0), (-4.35, 4.1), (-3.9, 3.2)], 0.055, 0.12, 1),  # root of the tail
	]
	COATS = {
		"Moss": dict(hide=rgb(124, 126, 78), back=rgb(74, 80, 46), belly=rgb(206, 196, 150), dark=rgb(38, 40, 28), rim=rgb(146, 146, 98), band=rgb(56, 60, 36),
			lid=rgb(150, 150, 100), iris=rgb(114, 66, 31), claw=rgb(94, 84, 66)),
		"Sandy": dict(hide=rgb(190, 146, 84), back=rgb(150, 102, 54), belly=rgb(228, 206, 156), dark=rgb(70, 46, 28), rim=rgb(200, 162, 104), band=rgb(112, 68, 36),
			lid=rgb(204, 162, 104), iris=rgb(102, 52, 25), claw=rgb(98, 78, 56)),
		"SlateBlue": dict(hide=rgb(112, 124, 134), back=rgb(66, 78, 92), belly=rgb(204, 202, 190), dark=rgb(32, 38, 46), rim=rgb(136, 148, 156), band=rgb(48, 58, 72),
			lid=rgb(142, 152, 160), iris=rgb(125, 75, 39), claw=rgb(76, 78, 82)),
		"ClayRed": dict(hide=rgb(164, 92, 64), back=rgb(110, 54, 40), belly=rgb(222, 178, 138), dark=rgb(54, 28, 22), rim=rgb(172, 106, 78), band=rgb(80, 38, 30),
			lid=rgb(188, 122, 92), iris=rgb(129, 75, 36), claw=rgb(80, 60, 50)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk, shoulders and thighs share the skin where they meet over a wide strip, so it stretches and doesn't pinch."""
		out = super().parts()
		wide = dict(trunk=0.3, shoulder=0.4, arm=0.3, thigh=0.4, ham=0.35, breast=0.3)
		for p in out:
			p.tau = wide.get(p.name.rstrip("LR"), p.tau)
		return out

	def leg_w(self, key, own=(-0.15, 0.55)):
		"""The base's, but a hind foot's broad heel pad goes with the sole, not with the bone over it."""
		f = super().leg_w(key, own)
		if key[0] == "F":
			return f

		def g(P):
			W, k = f(P), smoothstep(0.85, 0.45, P[:, 2])
			W = {b: w * (1 - k) for b, w in W.items()}
			W[f"Leg{key}_Hoof"] = W[f"Leg{key}_Hoof"] + k
			return W
		return g

	def shape(self):
		self.hind_leg((1.25, 0.8), 0.68, (0.7, 0.54), (0.54, 0.52), flat=0.72, k=0.5, lean=0.3)
		self.front_leg((0.9, 1.05), (1.0, 0.68), (0.64, 0.5), flat=0.66, k=0.5)
		F, H = self.FRONT, self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.85, -3.7, 3.75), (0.7, 1.35, 1.0), rot_x(14)), 0.7, w, "torso")  # from the thigh into the tail
			self.add("kneecap" + s, ell((x, -2.2, 2.4), (0.56, 0.5, 0.7)), 0.4, w, "leg")
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * F["x"]
			self.add("elbow" + s, ell((x, 1.9, 3.25), (0.5, 0.52, 0.72), rot_x(14)), 0.35, w, "leg")
			self.add("breast" + s, ell((sx * 0.9, 2.7, 5.9), (1.0, 0.8, 1.5), rot_x(-10)), 1.0, self.axis_w, "torso")
			self.hand(s, sx, w)
			self.sole(s, sx)
		# The skull: a braincase, the arch of the nose over and before the eyes, and the long snout below it.
		self.head("cranium", (0, 0.32, 0.05), (0.34, 0.5, 0.36), 0.3)
		self.head("dome", (0, 0.57, 0.2), (0.25, 0.33, 0.3), 0.14)
		self.head_cone("snout", (0, 0.6, -0.14), (0, 1.36, -0.165), 0.3, 0.24, 0.2, squash=(1.27, 0.86))
		self.head("spoon", (0, 1.38, -0.18), (0.325, 0.28, 0.19), 0.1)
		self.head("cheek", (0.18, 0.55, -0.2), (0.15, 0.45, 0.24), 0.14, pair=True)
		self.head("brow", (0.2, 0.49, 0.21), (0.08, 0.24, 0.07), 0.08, pair=True)
		self.head_cone("jaw", (0, 0.12, -0.45), (0, 1.32, -0.49), 0.22, 0.165, 0.09, "jaw", squash=(1.4, 0.95))
		self.head("chin", (0, 1.35, -0.475), (0.29, 0.265, 0.175), 0.08, "jaw")
		self.head("gullet", (0, 0.14, -0.36), (0.32, 0.46, 0.3), 0.2, "jaw")

	def hand(self, s, sx, w):
		"""The hand bones stand upright in a half circle, open behind, wrapped in one column of skin that ends in a low pad."""
		F = self.FRONT
		c = np.array([sx * F["x"], F["foot"][0], 0.0])
		self.add("palm" + s, cone(c + (0, 0, 1.3), c + (0, 0.02, 0.4), 0.47, 0.46), 0.15, w, "foot")
		for i, deg in enumerate((-100, -52, -6, 40, 88)):
			q = math.radians(deg)
			d = np.array([sx * math.sin(q), math.cos(q), 0.0])
			self.add(f"finger{s}{i}", cone(c + 0.27 * d + (0, 0, 1.25), c + 0.42 * d + (0, 0, 0.2), 0.2, 0.21), 0.07, w, "foot", 0.05)
		inside = unit((-sx * 0.86, 0.5, -0.1))
		self.claw(f"thumb{s}", c + np.array([-sx * 0.46, 0.2, 0.42]), inside, 0.42, 0.13, f"LegF{s}_Hoof", droop=0.5, n=7)

	TOES = [(-32, 0.62, (0.5, 0.19)), (-6, 0.7, (0.46, 0.17)), (20, 0.68, (0.4, 0.15)), (47, 0.56, None), (74, 0.46, None)]  # inner toe first: degrees outwards, length, claw

	def sole(self, s, sx):
		"""A broad hind foot on a soft heel pad, three claws on the inner toes."""
		H = self.HIND
		w, c = self.leg_w("B" + s), np.array([sx * H["x"], H["ball"][0], 0.0])
		self.add("pad" + s, ell(c + (0, -0.12, 0.26), (0.62, 0.72, 0.36)), 0.16, w, "foot")
		for i, (deg, long, claw) in enumerate(self.TOES):
			q = math.radians(deg)
			d = np.array([sx * math.sin(q), math.cos(q), 0.0])
			a, b = c + 0.2 * d + (0, 0, 0.3), c + long * d + (0, 0, 0.2)
			self.add(f"toe{s}{i}", cone(a, b, 0.27, 0.2), 0.07, w, "foot", 0.04)
			if claw:
				out = unit(d + (sx * 0.22, 0, 0.0))
				self.claw(f"claw{s}{i}", b + 0.12 * d + (0, 0, 0.06), out, claw[0], claw[1], f"LegB{s}_Hoof", droop=0.35, n=7)

	def extras(self):
		self.tooth_row(True, 6, 0.098, 0.085)
		self.tooth_row(False, 5, 0.095, 0.07)
		self.tongue(0.8, 1.36, 0.13)

	def tooth_row(self, upper, each, wide, high, inset=0.06):
		"""One even row of flat chisel teeth round the front of the mouth, `each` on a side, shoulder to shoulder without gaps."""
		up = (-1.0 if upper else 1.0) * self.UP
		walk = [self.rim_at(q, 1)[0] for q in np.linspace(0, 1, 60)]
		far = np.concatenate([[0], np.cumsum(_len(np.diff(walk, axis=0)))])
		gum, crown = rgb(206, 184, 142), rgb(238, 228, 204)
		for i in range(each):
			q = 1 - (i + 0.5) * wide / far[-1]
			for sx in (-1, 1):
				p, into = self.rim_at(q, sx)
				side = unit(np.cross(into, self.UP))
				root = p + into * inset - 0.3 * high * up
				V, F, n = [], [], 6
				for t, w, d in ((0, 0.5, 0.034), (0.8, 0.54, 0.028), (1.3, 0.4, 0.008)):
					V += [root + up * high * t + into * 0.012 * t + side * wide * w * math.cos(TAU * j / n) + into * d * math.sin(TAU * j / n) for j in range(n)]
				for r in (0, n):
					F += [(r + j, r + (j + 1) % n, r + n + (j + 1) % n, r + n + j) for j in range(n)]
				F += [tuple(range(n - 1, -1, -1)), tuple(2 * n + j for j in range(n))]

				def paint(P, N, C, root=root):
					return mix(np.tile(gum, (len(P), 1)), crown, smoothstep(0.2, 0.8, (P - root) @ up / high))
				self.piece("toothU" if upper else "toothL", V, F, "Head" if upper else "Jaw", paint, 0.8, root)

	def detail(self, P):
		"""Feet and neck keep more of their triangles: a long thin one shows as a slit where the neck bends."""
		k = super().detail(P)
		neck = smoothstep(9.0, 10.5, P[:, 2]) * smoothstep(1.5, 2.5, P[:, 1])
		k = np.minimum(k, 1 - 0.45 * neck)
		return np.minimum(k, 0.55 + 0.45 * smoothstep(0.9, 1.6, P[:, 2]))

	def gradient(self, P, e=0.03):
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
			same = np.nonzero((d < 0.045) & (self.kind == 0))[0]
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

	def unwrap(self, ob, block=6.0):
		"""The base's, with the long islands of neck, back and tail cut into blocks: they pack twice as tight, so the skin gets
		more texels. The cuts don't show, the hide is painted by place."""
		super().unwrap(ob)
		me = ob.data
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			c = np.array(poly.center[:])
			if max(self.kind[i] for i in poly.vertices) == Z.BODY and self.uv_scale(c) == 1:
				k = 1 + int((c[1] + 20) // block) * 7 + int(c[2] // block)
				for li in poly.loop_indices:
					uv[li].uv.x += 3.0 * k
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.0015, margin_method="FRACTION", shape_method="CONCAVE")
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- motion --
	def m_graze(self, A, T, t, f):
		"""The chest sinks between splayed front legs and the neck sweeps down in one long curve until the snout is at the food."""
		m, H = self.M["graze"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		u = (t * m["bites"]) % 1.0
		up = spline(u, [(0, 0), (0.42, 0), (0.64, 1), (0.8, 1), (1.0, 0)])
		nip = (1 - up) * max(0.0, math.sin(TAU * 2 * u / 0.5)) if u < 0.5 else 0.0
		chew = up * (0.5 - 0.5 * math.cos(TAU * 3 * u / 0.6))
		want = self.MEAL * (1 + 0.4 * nip) + m["up"] * H * up

		def bend(k):
			B, S = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: Vector((0, 0, 0)))
			side = 7 * s(1)
			B["Hips"] = [m["hips"], 0, 0]
			B["Spine"], B["Chest"] = [0.45 * m["chest"], 0, 0], [0.55 * m["chest"], 0.1 * side, 0]
			S["Hips"].z = -m["crouch"] * H
			S["Chest"].z = -m["bow"] * H
			self.spread(B, self.necks, 0, k * m["neck"], self.BEND)
			self.spread(B, self.necks, 1, side)
			B["Head"] = [m["head"] + 2.5 * nip, 0.3 * side, 0]
			B["Jaw"] = [-0.45 * self.GAPE * nip - 0.22 * self.GAPE * chew, 0, 0]
			return B, S
		lo, hi = 0.0, 1.6
		for _ in range(16):
			k = (lo + hi) / 2
			lo, hi = (k, hi) if self.snout_z(*bend(k)) > want else (lo, k)
		B, S = bend((lo + hi) / 2)
		A.update(B)
		T.update(S)
		self.wag(A, 0.8 * self.M["tail"], t, 1, 0.1, 0.0, 3)
		self.breathe(T, 0.008 * H * s(3))

	def m_startle(self, A, T, t, f):
		"""A heave: it draws in its neck, throws it up while the front end comes off the ground, and stamps."""
		H = self.HIP
		q = lambda *p: spline(f, p)
		rise = q((0, 0), (6, -0.25), (10, 0.1), (16, 1), (19, 0.9), (23, 0), (26, -0.35), (31, 0.05), (40, 0))
		T["Hips"].z += H * q((0, 0), (6, -0.035), (16, -0.012), (22, -0.02), (25.5, -0.05), (32, -0.012), (40, 0))
		T["Hips"].y -= 0.05 * H * q((0, 0), (8, 0.2), (16, 1), (23, 0.3), (32, 0), (40, 0))
		A["Hips"] = [3.4 * rise, 0, 0]
		A["Spine"], A["Chest"] = [0.5 * rise, 0, 0], [0.9 * rise, 0, 0]
		n = self.necks
		for i, b in enumerate(n):  # each piece of the neck later than the one before
			d = 0.9 * i
			A[b][0] += q((0, 0), (5 + d, -2.5), (13 + d, 4.6 - 2.0 * i), (18 + d, 2.4 - 1.2 * i), (25 + d, -4.6), (31 + d, 1.2), (36 + 0.6 * d, 0), (40, 0))
		A["Head"] = [q((0, 0), (6, -4), (14, 6), (20, 10), (27, -3), (32, 3), (40, 0)), q((0, 0), (21, 0), (26, 9), (31, -7), (36, 1), (40, 0)), 0]
		A["Jaw"][0] = -self.GAPE * q((0, 0), (6, 0), (12, 0.8), (18, 0.9), (24, 0.35), (30, 0.1), (36, 0), (40, 0))
		for i in range(len(self.TAIL_CUTS)):
			A[f"Tail{i + 1}"][0] += q((0, 0), (6, 2), (15 + i, -5), (25 + i, 3), (33, -1), (40, 0))
			A[f"Tail{i + 1}"][1] += q((0, 0), (12 + i, 3), (20 + i, -4.5), (28 + i, 2.5), (36, 0), (40, 0))
		self.breathe(T, 0.012 * H * q((0, 0), (7, 1), (16, -0.4), (26, 0.8), (40, 0)))

	def leg_target(self, clip, t, f, key, leg, P):
		front, side = leg["front"], 1 if leg["ground"].x > 0 else -1
		if clip == "Graze":
			return self.stance(P, leg, 0.25 if front else 0.0, side * (self.SPLAY if front else 0.1))
		if clip == "Startle":
			if not front:
				return self.stance(P, leg)
			air = spline(f, ((0, 0), (8, 0), (14, 1), (18, 1), (22.5, 0), (40, 0)))
			lead = 1.0 if side < 0 else 0.55
			return self.air_follow(P, leg, dy=0.12 * lead * air, dz=0.16 * lead * air, pitch=-16 * lead * air, blend=0.25)
		to = super().leg_target(clip, t, f, key, leg, P)
		return (to[0], 0.4 * to[1]) if clip == "Struggle" and not front else to  # or its claws would dig in

	def self_check(self, clips=None, every=1):
		"""The base's checks, and that it fits under a gate, eats from the ground and keeps its head up."""
		bad = super().self_check(clips, every)
		face = np.nonzero((self.kind == Z.BODY) & self.in_face(np.array([v.co[:] for v in self.ob.data.vertices])))[0]
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hi, snout = [], []
			for f in range(0, self.CLIPS[clip] + 1, 2):
				V = self.pose_verts(clip, f)
				hi.append(float(V[:, 2].max()))
				snout.append(float(V[face, 2].min()))
			print(f"  {clip}: {min(hi):.2f} to {max(hi):.2f} tall, head {min(snout):.2f} to {max(snout):.2f} above the ground", flush=True)
			if clip in ("Idle", "Walk", "Run", "Flee") and max(hi) > 19.3:
				bad.append(f"{clip}: {max(hi):.2f} tall, a gate is 20 high")
			if clip == "Graze" and min(snout) > 0.2 or clip in ("Struggle", "Exhausted") and min(snout) < 0.6:
				bad.append(f"{clip}: the head is {min(snout):.2f} above the ground")
		print("\n".join("  WRONG " + b for b in bad), flush=True)
		return bad

	# -- colours --
	def smooth_skin(self, P, region):
		return np.ones(len(P))

	def limbs(self, P):
		"""How much a point belongs to a leg, 0..1, without a border on the shoulder or the thigh."""
		def f():
			d = [np.min([p.sdf(P) for p in self.PARTS if (p.region in ("leg", "foot")) == leg], 0) for leg in (True, False)]
			return smoothstep(-0.2, 0.7, d[1] - d[0]) * smoothstep(5.2, 2.9, P[:, 2])
		return self.once("limbs", P, f)

	def heights(self, P, region):
		"""Height over the middle of body or head: 1 top, -1 belly."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			return np.where(head, mix(h[:, None], (b / 0.36)[:, None], smoothstep(0.0, 0.5, a))[:, 0], h)
		return self.once("heights", P, f)

	def pattern(self, P, N, region, C):
		h, leg = self.heights(P, region), self.limbs(P)
		s, _ = self.along(P)
		u = s * self.trunk.L[-1]
		a, b = self.head_ab(P)
		trunk = 1 - leg
		wob = self.once("wob", P, lambda: fbm(P, 0.55, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.5, 3, 2) - 0.5)
		big = self.once("big", P, lambda: fbm(P, 0.34, 3, 5) - 0.5)
		inner = smoothstep(0.3, -0.85, N[:, 0] * np.sign(P[:, 0]))
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], trunk * smoothstep(-0.05, 0.85, h + 0.8 * wob + 0.4 * wild) + leg * 0.4 * smoothstep(1.7, 0.2, P[:, 2] + 0.8 * wob))
		col = mix(col, C["belly"], trunk * smoothstep(-0.2, -0.88, h + 0.6 * wob + 0.25 * wild) + 0.45 * leg * inner)
		neck = smoothstep(0.55, 0.66, s)
		face = smoothstep(0.3, 0.75, a) * np.isin(region, ["head", "jaw"])
		if C is self.COATS["Moss"]:  # broken dark bands over back, neck and tail
			w = bands(u + 1.5 * wob + 0.4 * wild, 2.1, 0.4, 0.35) * smoothstep(-0.5, 0.45, h + 0.6 * wild + 0.5 * wob)
			col = mix(col, C["band"], 0.62 * w * trunk * (1 - face))
		elif C is self.COATS["Sandy"]:  # large soft brown clouds from the back down the flanks
			w = smoothstep(0.02, 0.17, big + 0.35 * wild) * smoothstep(-0.65, 0.1, h + 0.5 * wob)
			col = mix(col, C["band"], 0.6 * w * np.maximum(trunk, 0.4) * (1 - face))
			col = mix(col, C["band"], 0.45 * leg * smoothstep(1.5, 0.3, P[:, 2] + 0.9 * wob))
		elif C is self.COATS["SlateBlue"]:  # a dark back with a ragged edge, a pale throat all the way up the neck
			col = mix(col, C["band"], 0.6 * smoothstep(0.2, 0.7, h + 0.9 * wob + 0.6 * wild) * trunk)
			col = mix(col, C["belly"], 0.7 * neck * smoothstep(-0.1, -0.55, h + 0.5 * wob + 0.2 * wild) * trunk)
		else:  # long dark streaks that run down from the back, and dark hands and feet
			w = bands(u + 0.5 * h + 1.1 * wob + 0.5 * wild, 1.45, 0.3, 0.4) * smoothstep(-0.55, 0.5, h + 0.9 * wob)
			col = mix(col, C["band"], 0.6 * w * trunk * (1 - face))
			col = mix(col, C["band"], 0.5 * leg * smoothstep(1.9, 0.4, P[:, 2] + 0.9 * wob))
		# The head: paler lips and jaw, a darker crown.
		col = mix(col, C["back"], 0.4 * face * smoothstep(0.05, 0.35, b + 0.12 * wild))
		return col * (1 + 0.3 * wob + 0.24 * wild)[:, None]

	# -- pictures --
	def view(self, name):
		d = dict(side=(1, 0.02, 0.06), q=(0.72, 0.75, 0.16), front=(0.02, 1, 0.06), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.25))[name]
		c = np.array([0, -1.5, 8.6])
		return Z.camera(tuple(c + unit(d) * 38), tuple(c), lens=42)

	def previews(self):
		"""The base's, but its line of four cuts off the head of the last one: from further away."""
		super().previews()
		Z.render_setup((1600, 640), 16)
		for i, v in enumerate(self.VARIANTS):
			self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb"), ((i - 1.5) * 19.5 - 3.5, 0, 0), -122)
		Z.camera((0, -98, 23), (0, 0, 9), lens=40)
		Z.render(os.path.join(Z.OUT_PREV, f"{self.SPECIES.lower()}_lineup.png"))


if __name__ == "__main__":
	main(Brachiosaurus)
