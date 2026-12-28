"""Farmerville ankylosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/ankylosaurus.py --draft --mouth     # options in zone6_common.py and dino_common.py

A living tank: a wide, low, flat-backed barrel, widest and highest at the hips, on short strong legs, the front pair shorter
and bent. Built on kentrosaurus.py (hooves, body mesh, countershading).

Skull (CMN 8880 and AMNH 5214, Arbour and Mallon 2017; shares of its length): as wide over the brows as it is long, a triangle
from above, about half as high. Four pyramids of horn at the back corners: the upper pair runs on from the ridge of the brow,
back and out; the lower pair points down, back and out. The nostril lies far back on the side of the snout, under a swollen
bulge that hangs over the cheek, and can't be seen from in front. Beak broad, without teeth, narrower than the back of the
head. Eye small, low under the shelf of the brow, looking sideways.
Armour: two half rings of six plates over the neck, then a few large low keeled plates in loose cross rows, flat triangles
along flank and tail. Each is a mesh of its own that lies on the skin and moves with it. The back half of the tail is a stiff
handle; the club is one wide low knob, two large side lobes and a small end one (60 long, 49 wide, 19 high in AMNH 5214).
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Trunk, _len, cone, const_w, ell, fbm, four_legs, main, mix, noise3, rgb,  # noqa: E402
	rot_x, seg_t, smoothstep, spline, unit)
import zone6_common as Z  # noqa: E402
from kentrosaurus import Kentrosaurus  # noqa: E402

# The armour of one side, neck to tail: y, degrees out from the ridge of the back, half length, half width, height of the
# keel, and how triangular it is (0 an oval, 1 a triangle that points outwards).
ARMOUR = [
	(4.55, 20, 0.33, 0.33, 0.12, 0.0), (4.5, 58, 0.34, 0.33, 0.14, 0.2), (4.4, 97, 0.32, 0.30, 0.15, 0.5),  # first half ring
	(3.55, 20, 0.42, 0.41, 0.13, 0.0), (3.48, 56, 0.45, 0.42, 0.16, 0.2), (3.38, 92, 0.42, 0.38, 0.17, 0.5),  # second half ring
	(2.2, 21, 0.58, 0.46, 0.13, 0.0), (1.75, 64, 0.92, 0.66, 0.24, 0.45),
	(0.65, 26, 0.94, 0.64, 0.17, 0.0), (-0.05, 71, 0.68, 0.52, 0.22, 0.5),
	(-1.2, 23, 0.76, 0.54, 0.16, 0.0), (-1.75, 66, 0.84, 0.54, 0.26, 0.7),
	(-2.65, 25, 0.46, 0.36, 0.13, 0.0), (-3.15, 80, 0.56, 0.36, 0.24, 1.0),
	(-4.3, 80, 0.42, 0.24, 0.2, 1.0),
]
mix1 = lambda a, b, t: a + (b - a) * t
# Middles of the few flat tiles on top of the skull (|x|, a), unequal in size, and how strongly each pushes its edges out.
TILES = np.array([(0, 1.5), (0.4, 0.98), (0, 0.38), (0.72, 0.4)])
PUSH = np.array([0.0, 0.06, 0.1, 0.0])
BIG = 1.12  # the head as a whole, against the measures of the skull below


class Ankylosaurus(Kentrosaurus):
	SPECIES = "Ankylosaurus"
	VARIANTS = ["Brown", "Slate", "Moss", "RedRock"]
	SPINE = [(-7.7, 1.06, 0.2, 0.17, 0.17), (-6.5, 1.06, 0.25, 0.21, 0.22), (-5.2, 1.22, 0.33, 0.29, 0.31), (-4.0, 1.84, 0.6, 0.54, 0.58),
		(-3.0, 2.56, 1.08, 0.94, 1.02, 2.1), (-2.0, 2.95, 1.76, 1.5, 1.28, 2.3), (-0.8, 3.02, 2.18, 1.72, 1.46, 2.3), (0.4, 3.02, 2.15, 1.68, 1.5, 2.3),
		(1.7, 2.92, 2.0, 1.5, 1.46, 2.3), (2.8, 2.82, 1.62, 1.26, 1.3, 2.4), (3.7, 2.64, 1.16, 0.94, 0.98, 2.2), (4.5, 2.52, 0.85, 0.7, 0.72), (5.3, 2.46, 0.6, 0.44, 0.5)]
	TAIL_CUTS, FORE_CUTS = (4.7, 3.9, 3.1, 2.2, 1.0), (7.0, 8.2, 9.6, 10.6, 11.5)
	TOES_B = [(-34, 0.4), (0, 0.45), (34, 0.4)]
	TOES_F = [(-74, 0.3), (-37, 0.33), (0, 0.35), (37, 0.33), (74, 0.3)]
	RIBS = (6.6, 9.0)
	HIND = dict(x=1.3, top=(-1.0, 2.75), knee=(-0.62, 1.72), ankle=(-1.08, 0.72), ball=(-0.95, 0.24), ground=-0.8, toe=0.22, soft=(0.26, 0.18, 0.12, 0.1))
	FRONT = dict(x=1.32, blade=(2.0, 2.65), top=(2.72, 1.85), joint=(2.3, 1.12), foot=(2.5, 0.34), ground=2.62, toe=0.14, soft=(0.26, 0.17, 0.11, 0.09))
	HEAD_AT, TILT, HEAD_LONG = (5.1, 2.62), 16, 2.1 * BIG
	LIP = [(1.12 * BIG, -0.36 * BIG), (1.45 * BIG, -0.375 * BIG), (1.8 * BIG, -0.4 * BIG), (2.3 * BIG, -0.46 * BIG)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.56, -0.33), 0.3, (0.1, 0.09), 18
	NOSTRILS = (0.6, 1.6, -0.02, 0.115, 0.047, -24)
	VOXEL = 0.04
	LO, HI = (-2.75, -8.9, -0.1), (2.75, 7.7, 5.3)
	SIZE = ((4.0, 5.4), (15.2, 16.8), (4.6, 5.4))
	TOE, HEEL, SOLE = 0.5, -0.4, 0.62
	LID = dict(Dino.LID, open=42, close=35, low=-60, low_close=47)
	EYE_SEGS, LID_SEGS = 16, 12
	EYE = dict(r=0.108, sink=0.5, origin=(0.3, 6.08, 2.36), aim=(1, 0.05, 0.0), gaze=(0.9, 0.42, 0.0))
	HEAD_LOOK = (0, 0.05, -0.1, 2.9)
	NECK = dict(at=(0, 4.1, 2.5), axis=(0, 1, -0.05), reach=2.2)
	SCALE = 0.05
	TRIS, MAX_TRIS, FACE_DETAIL = 4300, 9000, 0.2
	GAIT = four_legs(2.75, walk=(40, 0.7, 0.55, 0.07), run=(20, 0.5, 0.6, 0.11), flee=(16, 0.44, 0.68, 0.13))
	FOLDS = [
		([(3.25, 3.0), (3.1, 2.55), (3.1, 2.1), (3.25, 1.75)], 0.04, 0.07, -1),  # in front of the shoulder
		([(1.45, 3.1), (1.5, 2.6), (1.65, 2.1), (1.9, 1.75)], 0.05, 0.08, 1),  # behind the shoulder
		([(2.95, 1.42), (2.6, 1.3), (2.0, 1.42)], 0.035, 0.055, -1),  # elbow
		([(2.8, 0.62), (2.45, 0.56), (2.1, 0.62)], 0.02, 0.035, -1),  # wrist
		([(0.15, 3.0), (0.08, 2.6), (0.05, 2.15), (-0.05, 1.75)], 0.055, 0.085, -1),  # groin, in front of the thigh
		([(-0.1, 1.55), (-0.6, 1.4), (-1.2, 1.5)], 0.035, 0.055, 1),  # knee
		([(-0.6, 0.66), (-1.05, 0.6), (-1.5, 0.7)], 0.024, 0.04, 1),  # ankle
	]
	M = dict(look=11, breath=0.6, tail=3,
		walk=dict(bob=0.012, roll=2.4, yaw=3, sway=0.03, pump=1.6, tail=5),
		run=dict(bob=0.025, roll=2, yaw=3, pitch=-1, neck=-1, pump=2.2, tail=5, lift=-5),
		flee=dict(bob=0.03, roll=2, yaw=3.5, pitch=-1.5, neck=1, pump=2.6, tail=6, lift=-7, jaw=-6),
		graze=dict(hips=-2, chest=-7, neck=-34, head=-6, crouch=0.02, bow=0.08, bites=3, up=0.07),
		startle=dict(jump=0.1, crouch=0.07, pitch=4, neck=7, jaw=0.7),
		struggle=dict(back=0.04, crouch=0.12, pitch=2, thrash=8, step=0.09, tail=0),
		exhausted=dict(crouch=0.06, pitch=-1.5, neck=-20, head=2, jaw=0.4, heave=0.035))
	HORN = dict(horn=rgb(134, 100, 68), root=rgb(106, 76, 48), tip=rgb(172, 142, 106), claw=rgb(92, 80, 64), beak=rgb(78, 66, 54), iris=rgb(104, 62, 30))
	COATS = {
		"Brown": dict(HORN, hide=rgb(158, 118, 76), back=rgb(118, 82, 50), belly=rgb(208, 178, 134), dark=rgb(52, 36, 26), band=rgb(92, 60, 38), lid=rgb(176, 136, 92)),
		"Slate": dict(HORN, hide=rgb(120, 121, 121), back=rgb(82, 84, 87), belly=rgb(182, 176, 164), dark=rgb(38, 38, 41), band=rgb(62, 65, 70), lid=rgb(140, 141, 140),
			horn=rgb(108, 108, 107), root=rgb(82, 83, 85), tip=rgb(156, 153, 145), claw=rgb(70, 70, 74), beak=rgb(58, 60, 66)),
		"Moss": dict(HORN, hide=rgb(110, 109, 73), back=rgb(73, 74, 49), belly=rgb(188, 178, 124), dark=rgb(34, 38, 24), band=rgb(54, 55, 37), lid=rgb(130, 130, 90),
			horn=rgb(108, 104, 75), root=rgb(78, 77, 54), tip=rgb(152, 145, 111), claw=rgb(78, 72, 52), beak=rgb(66, 62, 46)),
		"RedRock": dict(HORN, hide=rgb(148, 95, 72), back=rgb(107, 65, 51), belly=rgb(208, 170, 134), dark=rgb(50, 29, 24), band=rgb(84, 46, 37), lid=rgb(170, 112, 84),
			horn=rgb(130, 91, 71), root=rgb(101, 65, 51), tip=rgb(178, 134, 104), claw=rgb(84, 62, 52), beak=rgb(74, 52, 46)),
	}
	# The skull and the lower jaw as lofts from back to front: a, b of the line, half width, height over and depth under it, squareness.
	SKULL = [(-0.12, 0.0, 0.62, 0.34, 0.4, 2.4), (0.2, 0.05, 0.9, 0.43, 0.42, 2.4), (0.62, 0.06, 0.86, 0.47, 0.42, 2.3), (1.05, 0.02, 0.73, 0.45, 0.42, 2.3),
		(1.45, -0.05, 0.57, 0.37, 0.38, 2.4), (1.76, -0.2, 0.47, 0.35, 0.28, 2.3), (1.95, -0.32, 0.41, 0.3, 0.2, 2.2), (2.08, -0.4, 0.33, 0.225, 0.14, 2.1), (2.16, -0.44, 0.23, 0.14, 0.1, 2.0), (2.2, -0.46, 0.12, 0.06, 0.06, 2.0)]
	CHIN = [(0.3, -0.36, 0.5, 0.18, 0.2, 2.3), (0.75, -0.42, 0.52, 0.18, 0.2, 2.3), (1.3, -0.46, 0.44, 0.14, 0.17, 2.3), (1.75, -0.51, 0.375, 0.1, 0.14, 2.2), (1.95, -0.53, 0.31, 0.08, 0.125, 2.1), (2.07, -0.53, 0.22, 0.07, 0.1, 2.0), (2.13, -0.52, 0.11, 0.05, 0.05, 2.0)]
	# Horns (x, a, b): root, tip, radius at the root.
	CORNER = [((0.7, 0.36, 0.08), (1.17, -0.24, 0.2), 0.34), ((0.68, 0.52, -0.3), (1.06, 0.14, -0.66), 0.33)]

	# -- armour --
	def stand(self, y, off, lean, out, sx):
		"""kentrosaurus.py's, on a trunk too wide for its search: (point on the skin, way out of the body, way along the back)."""
		c, t = self.trunk, np.array([0, 1.0, 0])
		o = np.array([0, y, np.interp(y, c.C[:, 0], c.C[:, 1])])
		d = np.array([sx * math.sin(math.radians(off)), 0, math.cos(math.radians(off))])
		P = o + np.linspace(0, 3, 1501)[:, None] * d
		return P[int(np.argmax(self.sdf(P) > 0))], d, t

	def skin_w(self, P):
		"""The weights of the skin at each point, as skin() mixes them: a plate bends with what lies under it."""
		D = np.array([q.sdf(P) for q in self.PARTS])
		over = D - D.min(0)
		W = {}
		for q, o in zip(self.PARTS, over):
			m = np.where(o > 4 * q.tau, 0, np.exp(-o / q.tau))
			if m.any():
				for b, w in q.bones(P).items():
					W[b] = W.get(b, 0) + m * w
		out = []
		for i in range(len(P)):
			top = sorted(((b, float(w[i])) for b, w in W.items() if w[i] > 0), key=lambda v: -v[1])[:4]
			s = sum(w for _, w in top)
			top = [(b, w) for b, w in top if w > 0.02 * s]
			s = sum(w for _, w in top)
			out.append({b: w / s for b, w in top})
		return out

	def plate(self, name, y, off, long, wide, high, tri, sx):
		"""A low keeled plate that lies on the skin: a rim a little under it, a rounded edge, and a ridge along its middle."""
		root, d, t = self.stand(y, off, 0, off, sx)
		n = unit(self.gradient(root[None])[0])
		t = unit(t - (t @ n) * n)
		q = np.cross(t, n)
		q = q * np.sign(q @ (d - n * (d @ n)) + 1e-9) if abs(d @ q) > 1e-3 else q * sx
		q = q if q[0] * sx > 0 or abs(q[0]) < 0.3 else -q
		q = -q if q[2] > 0.3 else q  # outwards and down the flank
		rng = np.random.default_rng([ord(c) for c in name])
		t = unit(t + rng.uniform(-0.1, 0.1) * q)
		q = np.cross(t, n) * np.sign(np.cross(t, n) @ q)
		N = 14 if long > 0.5 else 12
		ph = TAU * np.arange(N) / N
		c, s = np.cos(ph), np.sin(ph) * np.abs(np.sin(ph)) ** 0.15
		out = tri * np.clip(s, 0, 1)  # the side that points outwards narrows to a rounded corner
		worn = 1 + 0.035 * np.cos(2 * ph + rng.uniform(0, TAU)) + 0.03 * np.cos(3 * ph + rng.uniform(0, TAU))  # no two outlines alike
		rim = np.stack([c * long * (1 - 0.55 * out) - 0.18 * long * out, s * wide * (1 + 0.3 * out)], 1) * worn[:, None]
		mid = (0.06 + 0.24 * tri) * wide
		inner = rim * 0.7 + (0, 0.3 * mid)
		half = [np.interp(mid, inner[k, 1], inner[k, 0]) for k in (np.nonzero(c > 0.1)[0], np.nonzero(c < -0.1)[0]) for k in [k[np.argsort(inner[k, 1])]]]
		ridge = np.array([[u, mid + e * 0.045 * wide] for e in (1, -1) for u in (0.78 * half[0], 0.5 * (half[0] + half[1]), 0.78 * half[1])])  # a narrow keel, well inside the inner rim
		flat = np.concatenate([rim, rim * 0.985, inner, ridge])
		rise = np.concatenate([np.full(N, -0.07), np.full(N, 0.045), np.full(N, 0.06 + 0.36 * high), np.tile(0.06 + high * np.array([0.62, 1.0, 0.8]), 2)])
		V, foot = [], []
		for (u, v), h in zip(flat, rise):
			o = root + t * u + q * v
			line = o + np.linspace(0.5, -0.9, 281)[:, None] * n
			p = line[int(np.argmax(self.sdf(line) <= 0))]
			foot.append(p)
			V.append(p + n * h)
		V, foot = np.array(V), np.array(foot)
		F = [tuple(range(N))[::-1]]
		for k in range(2):
			F += [(k * N + j, k * N + (j + 1) % N, (k + 1) * N + (j + 1) % N, (k + 1) * N + j) for j in range(N)]
		m = 3 * N
		near = [(0 if a > 0.55 else 2 if a < -0.55 else 1) + 3 * (b < -1e-6) for a, b in zip(c, s)]  # the corner of the keel that each corner of the inner rim runs up to
		for j in range(N):
			a, b, i, k = 2 * N + j, 2 * N + (j + 1) % N, m + near[j], m + near[(j + 1) % N]
			F.append((a, b, k) if i == k else (a, b, k, i))
		F += [(m, m + 1, m + 4, m + 3), (m + 1, m + 2, m + 5, m + 4)]
		self.piece(name, V, F, "Hips", self.bone_paint(root, t, q, long, wide, mid), 0.75, root)
		self.pieces[-1]["F"].pop(0)  # nobody sees the underside
		self.pieces[-1].update(each=self.skin_w(foot), flat=np.concatenate([rim * 1.12, flat[N:]]))

	def grain(self, u, v, w, k=1.0):
		"""Old horn, about -1..1: worn patches with faint fibres along u."""
		at = lambda a, b: noise3(np.stack([u * a + 40, v * b + 40, w * b + 40], 1)) - 0.5
		return 0.3 * at(1.8 * k, 7 * k) + 0.35 * at(5 * k, 19 * k) + 0.7 * at(1.7 * k, 1.7 * k) + 0.6 * at(4.3 * k, 4.3 * k)

	def bone_paint(self, root, t, q, long, wide, mid):
		"""Weathered horn: rubbed pale along the keel, darker towards the edge, with fibres that run out from the keel."""
		seed = 7 * abs(root[1]) + 3 * abs(root[2]) + (root[0] > 0)

		def paint(P, N, C):
			d = P - root
			u, v = d @ t / long, (d @ q - mid) / wide
			r = np.hypot(u, v)
			soft = noise3(np.stack([u * 1.6 + 20 + seed, v * 1.6 + 20, np.full(len(P), seed)], 1)) - 0.5
			grain = self.grain(np.abs(v) * wide, u * long + 0.3 * np.abs(v) * u * long, np.full(len(P), seed), 1.6)
			c = mix(np.tile(C["horn"], (len(P), 1)), C["root"], smoothstep(0.35, 1.0, r + 0.4 * soft))
			keel = smoothstep(0.17, 0.03, np.abs(v) + 0.12 * soft) * smoothstep(0.95, 0.5, np.abs(u))
			c = mix(c, C["tip"], 0.75 * keel)
			c = mix(c, C["dark"], 0.6 * smoothstep(0.05, -0.02, self.sdf(P)))
			return c * ((1 + 0.25 * soft + 0.34 * grain) * (0.9 + 0.14 * smoothstep(-0.4, 0.9, N[:, 2])))[:, None]
		return paint

	def extras(self):
		for s, sx in SIDES.items():
			for i, row in enumerate(ARMOUR):
				self.plate(f"plate{s}{i}", *row, sx)
		self.teeth(True, (0.14, 0.24, 0.34), 0.03, 0.02, inset=0.09, n=4)
		self.tongue(1.2, 1.8, 0.14, n=6)
		for fb, L, toes, r in (("B", self.HIND, self.TOES_B, 0.185), ("F", self.FRONT, self.TOES_F, 0.125)):
			for s, sx in SIDES.items():
				for i, (deg, long) in enumerate(toes):
					q = math.radians(sx * deg)
					d = np.array([math.sin(q), math.cos(q), 0.0])
					self.hoof(f"hoof{fb}{s}{i}", np.array([sx * L["x"], L["ball" if fb == "B" else "foot"][0], 0]) + d * (long + 0.25 * r), d, r, f"Leg{fb}{s}_Hoof")

	def build_mesh(self):
		ob = super().build_mesh()
		for k, p in enumerate(self.pieces):
			if "each" in p:
				self.fixed.update(zip(np.nonzero(self.kind == PIECE + k)[0].tolist(), p["each"]))
		return ob

	def unwrap(self, ob):
		"""Every plate lies in the texture as one piece, seen from above: cut up, its narrow keel would show the cuts."""
		super().unwrap(ob)
		me = ob.data
		uv = me.uv_layers.active.data
		area = lambda q: 0.5 * abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(q, q[1:] + q[:1])))
		skin = [f for f in me.polygons if all(self.kind[i] == 0 for i in f.vertices)]
		k = math.sqrt(np.median([area([uv[i].uv for i in f.loop_indices]) / max(f.area, 1e-9) for f in skin]))
		first = {PIECE + i: int(np.argmax(self.kind == PIECE + i)) for i, p in enumerate(self.pieces) if "flat" in p}
		for f in me.polygons:
			n = int(self.kind[f.vertices[0]])
			if n in first:
				for i, v in zip(f.loop_indices, f.vertices):
					uv[i].uv = Vector(self.pieces[n - PIECE]["flat"][v - first[n]]) * k + Vector((3 * (n - PIECE + 1), 0))
			elif max(self.kind[i] for i in f.vertices) == MOUTH:  # the lining lay over the jaw
				for i in f.loop_indices:
					uv[i].uv += Vector((0, 5 if f.normal.z < 0 else 8))
			elif n == 0 and f.normal.z < -0.3:  # and so did the underside of the upper lip
				a, b = self.head_ab(np.array([me.vertices[i].co[:] for i in f.vertices]))
				if a.min() > self.LIP[0][0] and (b - self.lip(a)).min() > -1e-3 and self.in_face(np.array([f.center[:]]))[0]:
					for i in f.loop_indices:
						uv[i].uv += Vector((0, 11))
		bpy.context.view_layer.objects.active = ob
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- anatomy --
	def head_loft(self, name, stations, k, region):
		T = Trunk([(*(BIG * v for v in s[:5]), s[5]) for s in stations], 60)
		self.add(name, lambda P: T(np.stack([P[:, 0], *self.head_ab(P)], 1)), k, self.head_w, region)

	def shape(self):
		self.hind_leg((0.86, 0.56), 0.46, (0.47, 0.36), (0.36, 0.37), flat=0.72, k=0.36, lean=0.25)
		self.front_leg((0.55, 0.58), (0.54, 0.42), (0.4, 0.31), flat=0.75, k=0.32)
		for s, sx in SIDES.items():
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * self.FRONT["x"]
			self.add("elbow" + s, ell((x + sx * 0.1, 2.18, 1.3), (0.3, 0.32, 0.38), rot_x(20)), 0.2, w, "leg")
			self.add("breast" + s, ell((sx * 0.6, 2.85, 2.2), (0.65, 0.65, 0.7)), 0.5, self.axis_w, "torso")
		self.toes("B", self.TOES_B, (0.24, 0.2), k=0.05, pad=(0.4, 0.42, 0.3))
		self.toes("F", self.TOES_F, (0.16, 0.135), k=0.04, pad=(0.33, 0.33, 0.24))
		# The club: two side lobes, a small end one, and the handle running into them.
		tail = const_w(**{f"Tail{len(self.TAIL_CUTS)}": 1.0})
		for sx in SIDES.values():
			self.add("lobe", ell((sx * 0.47, -7.4, 1.06), (0.47, 0.88, 0.37)), 0.05, tail, "club")
		self.add("lobe", ell((0, -8.28, 1.06), (0.46, 0.36, 0.28)), 0.05, tail, "club")
		self.head_loft("skull", self.SKULL, 0.22, "head")
		self.head_loft("jaw", self.CHIN, 0.05, "jaw")
		self.head_cone("brow", (0.95, 0.3, 0.2), (0.8, 1.34, 0.23), 0.2, 0.13, k=0.08, squash=(1.12, 0.7), pair=True)  # the shelf over the eye
		self.head("bulge", (0.5, 1.56, 0.11), (0.2, 0.36, 0.17), k=0.16, pair=True)  # over the nostril
		self.head("cheek", (0.74, 0.88, -0.34), (0.18, 0.4, 0.18), k=0.12, pair=True)
		for sx in SIDES.values():
			for p, q, r in self.CORNER:
				a, b = (self.hp(*(BIG * np.array(v) * (sx, 1, 1))) for v in (p, q))
				self.add("horn", cone(a, b, BIG * r, 0.055), 0.1, const_w(Head=1.0), "head", 0.05)

	def horn_at(self, P):
		"""(how far along a corner horn, 0 on the skull and 1 at the tip; length along it; two ways across it, on a circle of 0.3, so that fibres close up towards the tip), for the horn at each point."""
		def f():
			out = np.zeros((len(P), 4))
			Q = np.stack([np.abs(P[:, 0]), *self.head_ab(P)], 1)
			for k, (p, q, r) in enumerate(self.CORNER):
				p, q, r = BIG * np.array(p), BIG * np.array(q), BIG * r
				L = _len((q - p)[None])[0]
				d = (q - p) / L
				e = unit(np.cross(d, (0, 0, 1.0)))
				t = np.clip((Q - p) @ d / L, 0, 1)
				t = t * (_len(Q - p - (t * L)[:, None] * d) < 1.3 * (r + (0.055 - r) * t) + 0.07)  # not the neck beside it
				m = t > out[:, 0]
				v, w = (Q - p) @ e, (Q - p) @ np.cross(d, e)
				c = 0.3 / (np.hypot(v, w) + 1e-6)
				out[m] = np.stack([t, t * L, c * v + 5 * k, c * w], 1)[m]
			return out
		return self.once("horns", P, f)

	def horns(self, P):
		return self.horn_at(P)[:, 0]

	def horned(self, P):
		"""1 on the horn, 0 on the skin: the edge runs round whole scales, so that they reach up to the root and stop."""
		def f():
			m = np.nonzero(self.horns(P) > 0.1)[0]
			out, size = np.zeros(len(P)), 0.05
			if len(m):
				X = P[m] / size
				i, best, site = np.floor(X).astype(int), np.full(len(m), 1e9), X.copy()
				for o in np.ndindex(3, 3, 3):
					c = i + np.array(o) - 1
					q = c + 0.5 + 0.4 * np.sin(c @ np.array([[12.9, 39.3, 73.1], [78.2, 11.1, 52.2], [37.7, 83.2, 9.4]]))
					d = _len(X - q)
					n = d < best
					best[n], site[n] = d[n], q[n]
				at = self.horn_at(np.where((self.horns(P[m]) > 0)[:, None], site * size, P[m]))[:, 0]
				out[m] = smoothstep(0.26, 0.275, 0.6 * at + 0.4 * self.horns(P[m]))
			return out
		return self.once("horned", P, f)

	def detail(self, P):
		w = Dino.detail(self, P) * (1 - 0.3 * smoothstep(1.6, 1.2, P[:, 2]) - 0.25 * smoothstep(0.7, 0.4, P[:, 2]))
		w = np.minimum(w, np.where((self.horns(P) > 0.3) | (self.head_ab(P)[0] > 1.75 * BIG), 0.13, 1.0))
		w = np.minimum(w, mix1(1.0, 0.015, smoothstep(1.75 * BIG, 2.0 * BIG, self.head_ab(P)[0])))  # the round of the beak
		return w * (1 - 0.4 * smoothstep(-6.2, -6.8, P[:, 1]))

	def body_mesh(self):
		"""Thinning out can lose a face; one lost on the lip line broke the cut of the mouth there. Close every hole."""
		ob = super().body_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		bm.verts.ensure_lookup_table()
		rim = [e for e in bm.edges if e.is_boundary and all(self.kind[v.index] == 0 for v in e.verts)]
		new = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"] if rim else []
		bmesh.ops.triangulate(bm, faces=new)
		print(f"body: {len(rim)} open edges, {len(new)} holes closed")
		bm.to_mesh(ob.data)
		bm.free()
		return ob

	def nostril(self, P):
		return Dino.nostril(self, P)  # kentrosaurus.py's is for a narrow beak

	# -- paint --
	def club(self, P):
		return smoothstep(-6.45, -6.85, P[:, 1])

	def beak(self, P):
		"""Horn round the front of the mouth, upper and lower edge in one curve that meets at the lips."""
		def f():
			a, b = self.head_ab(P)
			rag = 0.05 * (fbm(P, 3, 2, 9) - 0.5)
			return smoothstep(1.04, 0.96, np.hypot((2.3 * BIG - a) / (0.66 * BIG), (b - self.lip(a)) / (0.29 * BIG)) + rag)
		return self.once("beak", P, f)

	def smooth_skin(self, P, region):
		a, _ = self.head_ab(P)
		face = np.isin(region, ["head", "jaw"])
		return (1 - self.beak(P) * face) * (1 - self.horned(P)) * (1 - self.club(P))

	def pattern(self, P, N, region, C):
		col = self.counter(P, N, region, C)
		_, h = self.along(P)
		a, b = self.head_ab(P)
		head, limb = np.isin(region, ["head", "jaw"]), self.limbs(P)
		wob = self.once("bandwob", P, lambda: fbm(P, 0.8, 3, 5) - 0.5)
		fine = self.once("bandfine", P, lambda: fbm(P, 2.4, 3, 8) - 0.5)
		trunk = (1 - limb) * smoothstep(0.55, -0.35, a)
		col = mix(col, C["band"], 0.4 * smoothstep(0.1, 0.65, h + 1.3 * wob + 0.6 * fine) * trunk)  # a dark back with a ragged edge
		col = mix(col, C["band"], 0.4 * limb * smoothstep(1.2, 0.3, P[:, 2] + 0.6 * wob))
		# The skull: large flat tiles on top, horn on the corners, a dark beak.
		def tiles():
			d = np.sort(_len(np.abs(np.stack([P[:, 0], a / BIG], 1))[:, None] * (1 / BIG, 1) - TILES[None]) - PUSH, 1)
			mid = np.where(a > 1.3 * BIG, 9, 2 * np.abs(P[:, 0]) + 9 * smoothstep(0.62, 0.72, np.abs(a / BIG - 0.98) + 0.3))  # the seam between the two over the brows
			return np.minimum(d[:, 1] - d[:, 0], mid)
		top = smoothstep(0.35, 0.7, N @ self.UP) * smoothstep(1.85 * BIG, 1.6 * BIG, a) * smoothstep(-0.05, 0.2, a) * head
		gap = self.once("tiles", P, tiles)
		col = mix(col, C["horn"], 0.35 * top)
		col = mix(col, C["dark"], 0.34 * top * smoothstep(0.075, 0.0, gap))
		streak = self.once("grain", P, lambda: self.grain(a, P[:, 0], b, 1.5))[:, None]
		t, u, v, w = self.horn_at(P).T

		def fibre():  # fine and long: tight across the horn, drawn out from root to tip
			at = lambda n, m: noise3(np.stack([u * n + 40, v * m + 40, w * m + 40], 1)) - 0.5
			return 0.3 * at(0.9, 17) + 0.55 * at(1.3, 44) + 0.25 * at(2.2, 2.2)
		core = mix(np.tile(C["root"] * 0.8, (len(P), 1)), C["horn"] * 1.05, smoothstep(0.26, 0.55, t))
		core = mix(core, C["tip"], smoothstep(0.5, 1.0, t)) * (1 + 0.75 * self.once("fibre", P, fibre))[:, None]
		horn = self.horned(P) * head
		col = mix(col, C["dark"], 0.5 * smoothstep(0.2, 0.26, t) * (1 - horn) * head)  # the skin sinks in where it meets the horn
		col = mix(col, mix(core, C["dark"], 0.55 * smoothstep(0.33, 0.27, t)), horn)
		beak = self.beak(P) * head
		col = mix(col, C["beak"] * (0.95 + 0.3 * streak + 0.12 * smoothstep(0, 0.9, N[:, 2])[:, None]), beak)
		grain = self.once("knob", P, lambda: self.grain(P[:, 1], P[:, 0], P[:, 2], 1.3))
		knob = mix(np.tile(C["horn"], (len(P), 1)), C["tip"], 0.5 * smoothstep(0.55, 0.95, np.abs(P[:, 0]) + 0.5 * fine)) * (1 + 0.3 * wob + 0.25 * fine + 0.4 * grain)[:, None]
		return mix(col, mix(knob, C["root"], smoothstep(0.1, -0.7, N[:, 2])), self.club(P))

	def paint_all(self, raster, variant):
		"""The lids wear the skin over and under the eye, scales and all, instead of one flat colour."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S = raster
		dark = self.COATS[variant]["dark"]
		for e in self.eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			up = K[lid] == Z.LID_UP
			edge = np.where(up, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)

			def near():
				skin = np.nonzero((M & (K == Z.BODY)).ravel())[0]
				skin = skin[_len(P.reshape(-1, 3)[skin] - e["c"]) < 4.5 * e["r"]]
				tree = KDTree(len(skin))
				for i, p in zip(skin.tolist(), P.reshape(-1, 3)[skin].tolist()):
					tree.insert(p, i)
				tree.balance()
				to = e["c"] + 1.1 * (q @ e["s"])[:, None] * e["s"] + (np.where(up, 1, -1) * e["r"] * (1.6 + np.clip(edge, 0, 90) / 60))[:, None] * e["u"]
				return np.array([tree.find(p)[1] for p in to.tolist()], int)
			c = img.reshape(-1, 3)[self.once(f"lid{e['sx']}", P[lid], near)] * (1 - 0.1 * smoothstep(15, 60, edge))[:, None]
			img[lid] = mix(c, dark * 0.45, 0.9 * smoothstep(8, 4, edge))
		return Z.dilate(np.where(M[..., None], img, 0), M)

	# -- motion --
	def wag(self, A, size, t, n=1, late=0.09, at=0.0, pitch=0.0, zero=False):
		"""The tail bends in its front half only; the handle stays stiff and carries the club level."""
		for i, k in enumerate((1.0, 1.1, 0.8, 0.12, 0.0)):
			ph = at - late * i
			A[f"Tail{i + 1}"][1] += size * k * (math.sin(TAU * (n * t + ph)) - (math.sin(TAU * ph) if zero else 0))
			A[f"Tail{i + 1}"][0] += pitch * (0.4, 0.3, 0.2, 0.1, 0.0)[i]

	def act(self, A, T, clip, t, f):
		if clip == "Startle":  # the club lashes out to one side and back
			for i, k in enumerate((1.0, 1.0, 0.8, 0.15)):
				A[f"Tail{i + 1}"][1] += k * spline(f, [(0, 0), (6 + i, -7), (13 + i, 17), (20 + i, -9), (26 + i, 2), (33, 0)])
		elif clip == "Struggle":  # feet planted, the club thrown from side to side
			for i, k in enumerate((1.0, 1.0, 0.75, 0.15)):
				A[f"Tail{i + 1}"][1] += 17 * k * math.sin(TAU * (t - 0.07 * i))
				A[f"Tail{i + 1}"][0] -= 2.5 * k
		elif clip == "Exhausted":  # the club sinks, but not to the ground
			A["Tail1"][0] -= 3
			A["Tail2"][0] -= 3

	def leg_target(self, clip, t, f, key, leg, P):
		if clip != "Struggle":
			return super().leg_target(clip, t, f, key, leg, P)
		# Stamping: the wide foot comes up nearly level, or its toes would dig in.
		u = (t + 0.5 * (leg["ground"].x > 0) + 0.25 * leg["front"]) % 1.0
		up = math.sin(math.pi * min(1.0, u / 0.36)) ** 1.3
		F, th = self.stance(P, leg)
		return F + Vector((0, 0, self.M["struggle"]["step"] * self.HIP * up)), th - math.radians(8) * up

	def self_check(self, clips=None, every=1):
		return Dino.self_check(self, clips, every)


if __name__ == "__main__":
	main(Ankylosaurus)
