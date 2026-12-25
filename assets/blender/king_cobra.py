"""Farmerville king cobra generator (Blender 5.x, run as a Python module).

    python3 assets/blender/king_cobra.py --preview     # options in zone6_common.py

The legless machinery (a curve on the ground, joints stepped along it, gait tracks, tongue) is the anaconda's:
this script loads its own private copy of anaconda.py and gives that copy the cobra's bone lengths and radii.
What is the cobra's own:

  * the front third stands up: `column` builds it from pitch angles along the body, so it can go past vertical;
  * the body and hood are lofted ring by ring (the head comes out of the shared SDF pipeline and is stitched on);
  * the hood folds and flares on three pairs of bones, HoodL/HoodR, HoodL2/HoodR2, HoodL3/HoodR3, under
    Neck3, Neck2 and Neck. Moving a pair in by FOLD narrows the hood evenly to the width of the neck.

Distances s along the body run from the Hips joint: + towards the head.

Clips (24 fps): Idle 72, Walk 40, Run 10, Graze 96, Startle 33, Flee 8, Struggle 24, Exhausted 72, Squint 48.
Ground speeds (studs/s): about 2.6, 13 and 20, printed by the full run.
"""

from __future__ import annotations

import importlib.util
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import zone6_common as Z  # noqa: E402
import zone8_common as Z8  # noqa: E402
from zone6_common import (FPS, TAU, Part, Rx, Ry, Rz, _len, assign, find_action, mix, pulse, rgb, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, smin, smoothstep, spline)

FWD = [("Hips", 0.62), ("Spine", 0.62), ("Spine2", 0.62), ("Chest", 0.62), ("Neck", 0.66), ("Neck2", 0.64), ("Neck3", 0.48), ("Neck4", 0.34), ("Neck5", 0.3)]
BACK = [(f"Tail{i + 1}", 0.56) for i in range(12)]
S_FWD = np.concatenate([[0], np.cumsum([n for _, n in FWD])])
S_BACK = -np.concatenate([[0], np.cumsum([n for _, n in BACK])])
S_HEAD, S_TIP = float(S_FWD[-1]), float(S_BACK[-1])
S_LIFT = 0.8  # in front of this the body leaves the ground
RADIUS = [(-6.72, 0.022), (-6.27, 0.07), (-5.3, 0.145), (-4.0, 0.225), (-2.4, 0.29), (-0.6, 0.312), (0.8, 0.305), (2.2, 0.27), (3.3, 0.222), (4.3, 0.188), (4.9, 0.205)]


def load_snake():
	"""A private copy of anaconda.py with the cobra's measurements."""
	spec = importlib.util.spec_from_file_location("king_cobra_snake", os.path.join(HERE, "anaconda.py"))
	A = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(A)
	own = dict(FWD=FWD, BACK=BACK, CHAIN=[n for n, _ in BACK[::-1]] + [n for n, _ in FWD], S_FWD=S_FWD, S_BACK=S_BACK,
		S_HEAD=S_HEAD, S_TIP=S_TIP, S_LIFT=S_LIFT, RADIUS=RADIUS, SLOT_Z=-0.075, SLOT_Y=0.2,
		TRACKS={"Walk": (0.95, 5.55), "Run": (0.84, 6.6), "Flee": (0.8, 7.9)})
	own["_S"] = np.arange(S_TIP - 0.4, S_LIFT + 0.4, A.DS)
	q = np.linspace(S_TIP - 1, S_HEAD + 1, 900)
	own["_R"] = np.interp(q, q, [spline(v, RADIUS) for v in q])
	for k, v in own.items():
		assert hasattr(A, k), f"anaconda.py no longer has {k}: king_cobra.py builds on it"
		setattr(A, k, v)
	return A


A = load_snake()
CHAIN, SLOT_Z, SLOT_Y, _S = A.CHAIN, A.SLOT_Z, A.SLOT_Y, A._S
TONGUE, FANG = A.TONGUE, A.TONGUE + 1  # vertex kinds
LOFT_END = S_HEAD - 0.4  # behind this the body is lofted, in front of it the head's SDF mesh

# Hood: half width at distances behind the Head joint. Folded, it is FOLDED wide.
HOOD = [(-3.2, 0.0), (-2.75, 0.2), (-2.3, 0.36), (-1.8, 0.51), (-1.3, 0.645), (-0.98, 0.64), (-0.72, 0.5), (-0.52, 0.27), (-0.4, 0.0), (0, 0.0)]
FOLD = 0.41
HOOD_OF = {"Chest": 3, "Neck": 3, "Neck2": 2, "Neck3": 1, "Neck4": 1, "Neck5": 1}
WING = {1: "Neck3", 2: "Neck2", 3: "Neck"}

STAND = (60, 102, 97, 86, 4)  # pitch along the raised part, see `column`
_Q = np.linspace(S_TIP - 0.5, S_HEAD + 0.5, 1600)
_QR = np.array([spline(v, RADIUS) for v in _Q])
_QH = np.array([spline(v - S_HEAD, HOOD) for v in _Q])
_QW = (_QR ** 6 + np.maximum(_QH, 0) ** 6) ** (1 / 6)
_QN = np.concatenate([[0], np.cumsum(np.diff(_Q) / (0.62 * np.maximum(_QR[1:], 0.05)))])  # scale rows: finer where thinner


def radius(s):
	return np.interp(s, _Q, _QR)


def half_width(s):
	return np.interp(s, _Q, _QW)


def rest_heading(s):
	keys = [(S_TIP - 0.5, 0.35), (-6.3, 0.3), (-5.15, -1.35), (-3.1, 1.42), (-1.15, -1.15), (0.1, 0.0), (2, 0)]
	return np.array([spline(v, keys) for v in s])


REST_HEADING = rest_heading(_S)


def section(s, a):
	"""Cross-section at s: (sideways, up) of the point a round it (radians: 0 back, pi/2 right edge, pi belly)."""
	r, w = radius(s), half_width(s)
	xi = np.sin(a)
	x = w * xi
	h = smoothstep(1.02, 1.7, w / r)
	thick = r * (1 - h) + h * (0.085 + (r - 0.085) * np.exp(-(x / 0.24) ** 2))
	return x, np.cos(a) * thick * np.where(np.cos(a) < 0, 0.92, 1.0) - 0.13 * h * w * xi ** 2


class KingCobra(Z8.Zone8Animal, A.Anaconda):
	SPECIES = "KingCobra"
	VARIANTS = ["Olive", "Black", "Golden", "Albino"]
	CLIPS = {"Idle": 72, "Walk": 40, "Run": 10, "Graze": 96, "Startle": 33, "Flee": 8, "Struggle": 24, "Exhausted": 72}
	LEGS = {}
	symmetric = True  # the head
	VOXEL = 0.0125
	TRIS = 1500  # head and a stub of neck
	LO, HI = (-1.5, -4.7, -0.05), (1.5, 3.0, 3.95)
	SIZE = ((1.3, 2.6), (6.4, 7.6), (3.6, 4.0))
	START_AIR = -0.05  # it never jumps
	SNOUT_MAX = 0.25
	RINGS = 18
	LID_KIT = dict()  # the real lids rest in the head; LID open/low (Zone8Animal) is the outline of the eye

	def __init__(self, voxel_scale=1.0):
		pts, s, _ = self.rest_curve()
		J = self.joints(pts, s)
		self.rest_pts, self.rest_s, self.rest_joints = pts, s, J
		h = J[-1]
		self.h0 = h
		self.SNOUT_Y = float(h[1] + 0.8)
		self.EYE = dict(r=0.072, sink=0.6, origin=(0.0, h[1] + 0.6, h[2] + 0.045), aim=(1, 0.1, 0.05), gaze=(0.92, 0.38, 0.04))
		self.frames(pts, s)
		at = S_HEAD - 0.3
		p, f = (np.array([np.interp(at, self.fs, M[:, i]) for i in range(3)]) for M in (self.fp, self.ft))
		self.NECK = dict(at=tuple(p), axis=tuple(f), reach=0.6)
		Z.Animal.__init__(self)  # a coarser draft would close the mouth

	# -- the curve --
	def column(self, ground, pitch, yaw=0.0, x=0.0, height=None, wind=None, start=0.0):
		"""Adds the raised front to a ground part. pitch: angles (degrees up from the ground, 90 = upright) low on the
		column, in its middle, under and behind the hood, and at the head. yaw: where it faces at the top.
		x: sideways place of the head. height: of the Head joint, reached by raising or lowering the middle.
		wind: extra heading(s) for a neck lying in curves. start: pitch where it leaves the ground part. Returns (points, distances, headings)."""
		i = int(np.argmin(np.abs(_S - S_LIFT)))
		p0, d0 = ground[i], ground[i] - ground[i - 2]
		h0 = math.atan2(d0[0], d0[1])
		s = np.arange(_S[i], S_HEAD + 0.45, 0.025)
		k = smoothstep(S_LIFT, S_LIFT + 1.5, s)
		head = h0 * (1 - k) + math.radians(yaw) * k + (0 if wind is None else wind(s))
		at = (S_LIFT - 0.05, S_LIFT + 0.75, S_LIFT + 1.55, S_HEAD - 1.55, S_HEAD - 0.78, S_HEAD + 0.06)
		end = int(np.argmin(np.abs(s - S_HEAD)))
		low = A.floor_z(s)
		if pitch[0] < 20:  # lying flat, the skin of the straightened bend bulges down a little
			low = low + 0.05 * np.exp(-((s - S_LIFT - 0.15) / 0.35) ** 2)

		def run(d):
			a = (start, pitch[0] + 0.6 * d, pitch[1] + d, pitch[2] + d, pitch[3] + 0.6 * d, pitch[4])
			p = np.radians([spline(v, list(zip(at, a))) for v in s])
			v = np.stack([np.sin(head) * np.cos(p), np.cos(head) * np.cos(p), np.sin(p)], 1) * 0.025
			c = p0 + np.concatenate([[[0, 0, 0]], np.cumsum((v[1:] + v[:-1]) / 2, 0)])
			c[:, 2] = np.maximum(c[:, 2], low)
			return c
		if height is None:
			c = run(0)
		else:
			lo, hi = -70.0, 70.0
			for _ in range(16):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if run(mid)[end, 2] < height else (lo, mid)
			c = run((lo + hi) / 2)
		c[:, 0] += (x - c[end, 0]) * smoothstep(0, 1, (s - s[0]) / (s[end] - s[0]))
		return np.concatenate([ground[:i], c]), np.concatenate([_S[:i], s]), np.concatenate([np.full(i, np.nan), head])

	def rest_curve(self):
		return self.column(self.bend(REST_HEADING), STAND)

	def frames(self, pts, s):
		"""Middle line of the rest pose with its direction and the direction to its right."""
		q = np.concatenate([np.arange(S_TIP, S_HEAD + 0.4, 0.05)])
		c = np.stack([np.interp(q, s, pts[:, i]) for i in range(3)], 1)
		t = np.gradient(c, axis=0)
		t /= _len(t)[:, None]
		up_front = q > S_LIFT + 0.1
		side = np.stack([t[:, 1], -t[:, 0], 0 * t[:, 0]], 1)
		side[up_front] = (1, 0, 0)
		side -= np.sum(side * t, 1)[:, None] * t
		side /= _len(side)[:, None]
		self.fs, self.fp, self.ft, self.fx = q, c, t, side
		self.center = (c[q <= S_HEAD + 0.01], q[q <= S_HEAD + 0.01])
		self.center[0][-1] = self.h0  # tongue_mesh hangs on this

	def along(self, P):
		"""Distance along the body of each point, and its offset from the middle to the right and up."""
		best = np.full(len(P), 1e9)
		s, side, up = np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P))
		c = self.fp
		for i in range(len(c) - 1):
			ba = c[i + 1] - c[i]
			t = np.clip((P - c[i]) @ ba / (ba @ ba), 0, 1)
			q = P - c[i] - t[:, None] * ba
			d = np.sum(q * q, 1)
			m = d < best
			best[m] = d[m]
			x = self.fx[i] * (1 - t[m])[:, None] + self.fx[i + 1] * t[m][:, None]
			f = self.ft[i] * (1 - t[m])[:, None] + self.ft[i + 1] * t[m][:, None]
			s[m] = self.fs[i] + t[m] * (self.fs[i + 1] - self.fs[i])
			side[m], up[m] = np.sum(q[m] * x, 1), np.sum(q[m] * np.cross(x, f), 1)
		return s, side, up

	# -- rig --
	def bones(self):
		J, n = self.rest_joints, len(BACK)
		h = J[-1]
		B = {"Root": ((0, 0, 0), (0, 0.4, 0), None)}
		par = "Root"
		for i, (b, _) in enumerate(FWD):
			B[b] = (tuple(J[n + i]), tuple(J[n + i + 1]), par)
			par = b
		at = lambda y, z: (0, h[1] + y, h[2] + z)
		B["Head"] = (tuple(h), at(1.0, 0), par)
		B["Jaw"] = (at(SLOT_Y - 0.03, SLOT_Z - 0.01), at(0.9, SLOT_Z - 0.05), "Head")
		B["Tongue"] = (at(0.4, SLOT_Z), at(0.68, SLOT_Z), "Jaw")
		B["TongueTip"] = (at(0.68, SLOT_Z), at(0.9, SLOT_Z), "Tongue")
		for k, neck in WING.items():
			m = (np.array(B[neck][0]) + np.array(B[neck][1])) / 2
			for sd, sx in Z.SIDES.items():
				B[f"Hood{sd}{'' if k == 1 else k}"] = (tuple(m + [sx * 0.15, 0, 0]), tuple(m + [sx * 0.55, 0, 0]), neck)
		par = "Hips"
		for i, (b, _) in enumerate(BACK):
			B[b] = (tuple(J[n - i]), tuple(J[n - i - 1]), par)
			par = b
		return B

	def weights(self, P):
		"""{bone: weight} for any point of the body or head."""
		s, side, _ = self.along(P)
		cuts = list(S_BACK[1:-1][::-1]) + list(S_FWD[:-1])
		w, before = {}, np.ones(len(P))
		for b, cut in zip(CHAIN, cuts):
			soft = 0.29 if cut < S_HEAD - 1.2 else 0.2
			here = smoothstep(cut - soft, cut + soft, s)
			w[b], before = before - here, here
		head = smoothstep(S_HEAD - 0.24, S_HEAD + 0.14, s)
		w["Neck5"] = before
		for b in w:
			w[b] = w[b] * (1 - head)
		# The hood's bones: moved in by FOLD, they scale the width to that of the plain neck.
		wing = np.clip(np.abs(side) * (1 - radius(s) * 1.06 / half_width(s)) / FOLD, 0, 1)
		for b, k in HOOD_OF.items():
			for sd, sx in Z.SIDES.items():
				name = f"Hood{sd}{'' if k == 1 else k}"
				w[name] = w.get(name, 0) + w[b] * wing * (side * sx > 0)
			w[b] = w[b] * (1 - wing)
		y, z = P[:, 1] - self.h0[1], P[:, 2] - self.h0[2]
		j = smoothstep(SLOT_Y - 0.14, SLOT_Y + 0.05, y) * smoothstep(0.012, -0.012, z - self.slot(y)) * (head > 0)
		w["Head"], w["Jaw"] = head * (1 - j), head * j
		return w

	# -- shape of the head --
	def parts(self):
		pts, s = self.fp, self.fs
		q = np.linspace(S_HEAD - 0.75, S_HEAD, 14)
		c = np.stack([np.interp(q, s, pts[:, i]) for i in range(3)], 1)
		c[-1] = self.h0
		rad = radius(q)
		out = [Part("neck", lambda P: sd_polyline(P, c, rad, margin=1.5)[0], 0, self.weights, "body")]
		h = self.h0
		H = lambda x, y, z: (x, h[1] + y, h[2] + z)

		def add(name, sdf, k):
			out.append(Part(name, sdf, k, self.weights, "head"))
		add("skull", lambda P: sd_ellipsoid(P, H(0, 0.37, 0.015), (0.32, 0.44, 0.21)), 0.2)
		for sx in (-1, 1):
			add(f"cheek{sx}", lambda P, sx=sx: sd_ellipsoid(P, H(sx * 0.2, 0.21, -0.05), (0.175, 0.29, 0.17), rot_z(sx * 12)), 0.09)
		add("snout", lambda P: sd_roundcone((P - h) * np.array([0.74, 1, 1]) + h, H(0, 0.5, 0.005), H(0, 0.85, -0.01), 0.18, 0.132), 0.12)
		for sx in (-1, 1):
			add(f"brow{sx}", lambda P, sx=sx: sd_ellipsoid(P, H(sx * 0.225, 0.54, 0.122), (0.085, 0.15, 0.04), rot_z(sx * 10)), 0.1)
		add("jaw", lambda P: sd_ellipsoid(P, H(0, 0.49, -0.135), (0.235, 0.455, 0.085)), 0.06)
		return out

	def solid(self, P):
		"""The head without its mouth."""
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		return -smin(-d, -(P[:, 2] - self.h0[2] - 0.2 + 0.05 * (P[:, 1] - self.h0[1])), 0.1)  # flat crown

	@staticmethod
	def slot(y):
		"""Height of the mouth: straight, dropping a little at the front and curling up in the corner."""
		return SLOT_Z + 0.03 * smoothstep(0.5, SLOT_Y, y) - 0.012 * smoothstep(0.6, 0.95, y)

	def sdf(self, P):
		y, z = P[:, 1] - self.h0[1], P[:, 2] - self.h0[2]
		return np.maximum(self.solid(P), -np.maximum(np.abs(z - self.slot(y)) - 0.013, SLOT_Y - y))

	# -- mesh --
	def stations(self):
		s, out = S_TIP + 0.02, []
		while s < LOFT_END - 0.11:
			out.append(s)
			s += 0.13 if s < S_TIP + 0.3 else 0.25 if s < S_HEAD - 2.7 else 0.15 if s < S_HEAD - 1.6 else 0.1
		return np.array(out + [LOFT_END - 0.05])

	def loft(self):
		"""Rings of the body: (rings, RINGS, 3)."""
		S = self.stations()
		a = np.linspace(0, TAU, self.RINGS, endpoint=False) + math.pi
		V = []
		for s in S:
			p, t, x = (np.array([np.interp(s, self.fs, M[:, i]) for i in range(3)]) for M in (self.fp, self.ft, self.fx))
			t, x = Z.unit(t), Z.unit(x)
			u, v = section(s, a)
			V.append(p + u[:, None] * x + v[:, None] * np.cross(x, t))
		V = np.array(V)
		V[:, :, 2] = np.maximum(V[:, :, 2], 0)
		return V

	def fang_mesh(self):
		V, F = [], []
		for sx in (-1, 1):
			n = len(V)
			for y, z, r in ((0.735, 0.03, 0.026), (0.728, -0.05, 0.019)):
				for j in range(5):
					b = TAU * j / 5
					V.append((sx * 0.1 + r * math.cos(b), self.h0[1] + y + r * math.sin(b), self.h0[2] + SLOT_Z + z))
			V.append((sx * 0.1, self.h0[1] + 0.70, self.h0[2] + SLOT_Z - 0.115))
			for j in range(5):
				k = (j + 1) % 5
				F += [(n + k, n + j, n + 5 + j, n + 5 + k), (n + 5 + k, n + 5 + j, n + 10)]
			F.append(tuple(n + j for j in range(5)))
		return V, F

	def build_mesh(self):
		# The head and its eyes, from the shared pipeline, in a box of their own.
		box, h = (self.LO, self.HI), self.h0
		self.LO, self.HI = tuple(h + [-0.55, -0.85, -0.95]), tuple(h + [0.55, 1.2, 0.45])
		ob = Z.Animal.build_mesh(self)
		self.LO, self.HI = box
		me = ob.data
		V0 = [tuple(v.co) for v in me.vertices]
		faces = [tuple(p.vertices) for p in me.polygons]
		body = self.kind == Z.BODY
		nb = int(body.sum())
		assert body[:nb].all()
		bm = bmesh.new()
		vs = [bm.verts.new(v) for v in V0[:nb]]
		for f in faces:
			if f[0] < nb:
				bm.faces.new([vs[i] for i in f])
		bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.009)  # slivers left by the decimation
		bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=12)
		p, t = (np.array([np.interp(LOFT_END, self.fs, M[:, i]) for i in range(3)]) for M in (self.fp, self.ft))
		bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p, plane_no=t, clear_inner=True)
		rim = lambda: [e for e in bm.edges if e.is_boundary and all(abs((np.array(v.co) - p) @ t) < 0.06 for v in e.verts)]
		bmesh.ops.remove_doubles(bm, verts=list({v for e in rim() for v in e.verts}), dist=0.022)
		loop = list({v for e in rim() for v in e.verts})
		assert len(loop) == len(rim()), "the neck's cut isn't one loop"
		R = self.loft()
		nr = self.RINGS
		ring = [[bm.verts.new(v) for v in r] for r in R]
		grid = bm.faces.layers.int.new("grid")
		for i in range(len(R) - 1):
			for j in range(nr):
				k = (j + 1) % nr
				f = bm.faces.new((ring[i][j], ring[i][k], ring[i + 1][k], ring[i + 1][j]))
				f[grid] = 1 + i * nr + j
		bm.faces.new(ring[0])
		# Stitch the last ring to the head's cut, both sorted round the neck.
		x = Z.unit([np.interp(LOFT_END, self.fs, self.fx[:, i]) for i in range(3)])
		turn = lambda v: math.atan2((np.array(v.co) - p) @ x, (np.array(v.co) - p) @ np.cross(x, t)) % TAU
		one, two = sorted(ring[-1], key=turn), sorted(loop, key=turn)
		i = j = 0
		while i < len(one) or j < len(two):
			a, b = one[i % len(one)], two[j % len(two)]
			na, nb2 = (turn(q[k % len(q)]) + TAU * (k // len(q)) for q, k in ((one, i + 1), (two, j + 1)))
			if j == len(two) or (i < len(one) and na < nb2):
				i += 1
				bm.faces.new((a, one[i % len(one)], b))
			else:
				j += 1
				bm.faces.new((a, two[j % len(two)], b))
		bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
		bm.verts.index_update()
		assert not rim(), "the body isn't closed"
		V, F = [tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces]
		self.grid = [f[grid] for f in bm.faces]
		n0 = len(V)
		bm.free()
		F += [tuple(n0 + i - nb for i in f) for f in faces if f[0] >= nb]
		V += V0[nb:]
		kind, side = [np.zeros(n0, int), self.kind[nb:]], [np.full(n0, ""), self.side[nb:]]
		tv, tf = self.tongue_mesh()
		tv = [(x * 0.62, y, z) for x, y, z in tv]
		for (mv, mf), k in (((tv, tf), TONGUE), (self.fang_mesh(), FANG)):
			F += [tuple(len(V) + i for i in f) for f in mf]
			V += mv
			kind.append(np.full(len(mv), k))
			side.append(np.full(len(mv), ""))
		self.kind, self.side = np.concatenate(kind), np.concatenate(side)
		new = bpy.data.meshes.new("Body")
		new.from_pydata(V, [], F)
		new.update()
		new.shade_smooth()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		self.nr, self.rings3 = nr, R
		return ob

	def unwrap(self, ob):
		"""The head by projection; the body as strips, split along the hood's edges, or under the belly."""
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		n = len(self.grid)
		self.grid += [0] * (len(me.polygons) - n)
		for p in me.polygons:
			p.select = self.grid[p.index] == 0
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		# Bring both kinds of island to the same texels per stud.
		head = [p for p in me.polygons if not self.grid[p.index]]
		tri = lambda q: abs((q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[2][0] - q[0][0]) * (q[1][1] - q[0][1])) / 2
		flat = sum(tri([uv[l].uv for l in p.loop_indices[:3]]) for p in head if len(p.vertices) == 3)
		real = sum(p.area for p in head if len(p.vertices) == 3)
		size = math.sqrt(real / flat)
		for p in head:
			k = self.kind[p.vertices[0]]
			inner = k == Z.BODY and all(abs(v[2] - self.h0[2] - self.slot(v[1] - self.h0[1])) < 0.02 for v in (me.vertices[i].co for i in p.vertices))
			s = size * (1.1 if inner else 3.6 if k == Z.EYE else 1.7 if k in (Z.LID_UP, Z.LID_LOW) else 1.0 if k in (TONGUE, FANG) else 2.0)
			for li in p.loop_indices:
				uv[li].uv = uv[li].uv * s
		R, nr, S = self.rings3, self.nr, self.stations()
		hood0, cut = S_HEAD - 2.75, []
		for i, s in enumerate(S[:-1]):  # which strip a ring belongs to
			cut.append(10 if s > hood0 else int((s - S_TIP) / (hood0 - S_TIP) * 4))
		quarter = nr // 4 + (nr % 4 > 0)
		wide = _len(np.diff(np.concatenate([R, R[:, :1]], 1), axis=1))
		acc = np.concatenate([np.zeros((len(R), 1)), np.cumsum(wide, 1)], 1)
		for p in me.polygons:
			g = self.grid[p.index]
			if not g:
				continue
			i, j = divmod(g - 1, nr)
			front = cut[i] == 10 and not quarter <= j < nr - quarter
			lane = cut[i] * 3 + front
			for li in p.loop_indices:
				v = np.array(me.vertices[me.loops[li].vertex_index].co)
				a, b = min(((a, b) for a in (i, i + 1) for b in (j, j + 1)), key=lambda q: float(_len(R[q[0], q[1] % nr] - v)))
				u = acc[a, b] - acc[a, nr] / 2
				if front:  # the two halves of the belly side meet in the middle
					u = u + acc[a, nr] / 2 if j < nr / 2 else u - acc[a, nr] / 2
				k = 1.12 if cut[i] == 10 else 0.94
				uv[li].uv = (lane * 6 + u * k + 100, S[a] * k + 100)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore"):
			Z.Animal.skin(self, ob, arm)  # leaves the tongue and fangs without weights
		for i in np.nonzero(self.kind == TONGUE)[0]:
			w = float(smoothstep(0.62, 0.74, ob.data.vertices[int(i)].co.y - self.h0[1]))
			for b, v in (("Tongue", 1 - w), ("TongueTip", w)):
				if v > 0.02:
					ob.vertex_groups[b].add([int(i)], v, "REPLACE")
		ob.vertex_groups["Head"].add([int(i) for i in np.nonzero(self.kind == FANG)[0]], 1.0, "REPLACE")

	# -- coat --
	COATS = {
		"Olive": dict(coat=rgb(140, 122, 62), back=rgb(104, 94, 48), belly=rgb(238, 220, 164), throat=rgb(246, 222, 142), band=rgb(236, 218, 158), edge=rgb(66, 60, 38), bar=rgb(120, 104, 62), iris=rgb(176, 112, 40)),
		"Black": dict(coat=rgb(66, 67, 75), back=rgb(45, 46, 53), belly=rgb(214, 208, 176), throat=rgb(250, 214, 88), band=rgb(246, 226, 142), edge=rgb(32, 33, 40), bar=rgb(66, 67, 76), iris=rgb(196, 134, 48)),
		"Golden": dict(coat=rgb(222, 162, 78), back=rgb(196, 130, 56), belly=rgb(255, 236, 186), throat=rgb(255, 226, 150), band=rgb(255, 238, 194), edge=rgb(126, 74, 38), bar=rgb(190, 128, 66), iris=rgb(150, 82, 34)),
		"Albino": dict(scales=0.55, coat=rgb(246, 221, 186), back=rgb(242, 207, 164), belly=rgb(252, 238, 214), throat=rgb(255, 240, 206), band=rgb(250, 180, 100), edge=rgb(240, 176, 122), bar=rgb(252, 214, 164), iris=rgb(204, 62, 66), dark=rgb(196, 122, 104)),
	}
	# Head shields seen from above: middles (x, y), mirrored. Two pairs behind the nose, the frontal, brows, parietals.
	SHIELDS = [(0.0, 1.02), (0.085, 0.9), (0.105, 0.77), (0.0, 0.57), (0.2, 0.58), (0.115, 0.36), (0.3, 0.38), (0.1, 0.13), (0.28, 0.14)]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		s, side, up = self.along(P)
		h = self.h0
		x, y, z = P[:, 0], P[:, 1] - h[1], P[:, 2] - h[2]
		ax = np.abs(x)
		hd = smoothstep(-0.02, 0.14, y) * (s > S_HEAD - 0.4)
		w, r = half_width(s), radius(s)
		hooded = smoothstep(1.1, 1.6, w / r)
		thin = smoothstep(1.02, 1.25, w / r)
		ang = np.degrees(np.arctan2(np.abs(side) / w, (up + 0.13 * hooded * w * (side / w) ** 2) / np.maximum(r * 0.96, 1e-3)))
		# On the thin wings the angle says little about front and back: the normal does.
		sx = np.array([np.interp(s, self.fs, self.fx[:, i]) for i in range(3)]).T
		tx = np.array([np.interp(s, self.fs, self.ft[:, i]) for i in range(3)]).T
		face = np.sum(N * np.cross(sx, tx), 1)  # 1 back, -1 belly
		spread = np.degrees(np.arcsin(np.clip(np.abs(side) / w, 0, 1)))
		ang = mix(ang[:, None], np.where(face > 0, spread, 180 - spread)[:, None], thin)[:, 0]
		front = smoothstep(100, 118, ang) * (1 - thin) + smoothstep(0.2, -0.2, face) * thin
		col = mix(np.tile(C["coat"], (len(P), 1)), C["back"], 0.85 * smoothstep(80, 15, ang))
		# Scales: diamonds round the body, a little lighter in the middle.
		row = np.interp(s, _Q, _QN)
		a, b = row / 2 + ang / 180 * 9, row / 2 - ang / 180 * 9
		rim = np.minimum(np.abs(a - np.round(a)), np.abs(b - np.round(b)))
		fine = smoothstep(S_TIP + 0.5, S_TIP + 2.2, s)
		tile = C.get("scales", 1.0) * fine * (1 - front) * (1 - hd)
		tone = 1 + tile * (1 - 0.35 * hooded) * (0.085 * smoothstep(0.1, 0.45, rim) - 0.12 * smoothstep(0.2, 0.0, rim))
		# Pale chevrons pointing to the head, wider and crisper on the hood.
		v = s + (0.22 + 0.05 * hooded) * np.minimum(ang, 90) / 90 * np.clip(w / 0.3, 0.3, 1.5)
		step = 0.6
		q = (v - S_HEAD + 0.79) / step
		d = np.abs(q - np.round(q)) * step
		wide = (0.05 + 0.028 * hooded) * smoothstep(S_TIP - 0.3, S_TIP + 3, s) + 0.02
		soft = 0.03 - 0.013 * hooded
		on = (1 - hd) * smoothstep(S_HEAD - 0.1, S_HEAD - 0.4, s)
		rimmed = smoothstep(wide + 0.075, wide + 0.02, d) * on
		band = smoothstep(wide + soft, wide - soft, d) * on
		col = mix(col, C["edge"], 0.55 * rimmed)
		col = mix(col, C["band"], band * (0.8 + 0.2 * hooded))
		# Belly: pale, with broad scutes across it and dark bars low on the hood.
		pale = mix(np.tile(C["belly"], (len(P), 1)), C["throat"], smoothstep(S_HEAD - 1.7, S_HEAD - 0.8, s))
		mid = smoothstep(0.34, 0.27, np.abs(side)) * hooded + (1 - hooded)
		for at, half in ((-1.72, 0.12), (-2.2, 0.1), (-2.66, 0.08)):
			c = s - S_HEAD - at - 0.12 * (side / w) ** 2
			pale = mix(pale, C["bar"], 0.72 * smoothstep(half + 0.04, half - 0.04, np.abs(c)) * smoothstep(S_LIFT, S_LIFT + 0.8, s))
		wing = smoothstep(0.62, 1.0, np.abs(side) / w) * hooded
		pale = mix(pale, C["coat"], 0.45 * wing)
		u = (s + 0.05 * (side / 0.3) ** 2) / 0.125
		g = u - np.floor(u)
		line = smoothstep(0.2, 0.0, g) + smoothstep(0.93, 1.0, g)
		scute = 1 + mid * front * smoothstep(S_TIP + 1, S_TIP + 3, s) * (1 - hd) * (0.05 * g - 0.15 * np.minimum(line, 1))
		col = mix(col, pale, front)
		col = col * (tone * scute)[:, None]
		col = self.paint_head(col, C, x, y, z, ax, N, hd, variant)
		shade = 0.94 + 0.07 * smoothstep(-0.2, 0.9, N[:, 2]) - 0.08 * smoothstep(0.0, -0.8, N[:, 2])
		return col * shade[:, None]

	def paint_head(self, col, C, x, y, z, ax, N, hd, variant):
		dark = C.get("dark", C["edge"])
		lip = self.slot(y)
		c = mix(np.tile(C["coat"], (len(x), 1)), C["back"], 0.6 * smoothstep(0.02, 0.17, z))
		# Large shields on the crown: thin soft seams between them.
		pts = np.array(self.SHIELDS + [(-a, b) for a, b in self.SHIELDS if a])
		D = np.sort(np.sqrt((x[:, None] - pts[:, 0]) ** 2 + ((y[:, None] - pts[:, 1]) * 0.9) ** 2), 1)
		seam = smoothstep(0.024, 0.004, D[:, 1] - D[:, 0]) * smoothstep(0.35, 0.7, N[:, 2]) * smoothstep(0.02, 0.1, y)
		c = c * (1 + 0.09 * smoothstep(0.14, 0.02, D[:, 0]) * smoothstep(0.3, 0.8, N[:, 2]))[:, None]
		c = mix(c, C["edge"], 0.5 * seam)
		# Pale lips, chin and throat, with soft seams between the lip shields.
		low = smoothstep(0.085, 0.035, z - lip - 0.02 * smoothstep(0.3, 0.1, y))
		c = mix(c, C["throat"], 0.92 * low)
		t = y / 0.115
		sides = smoothstep(0.1, 0.02, np.abs(t - np.round(t))) * smoothstep(0.15, 0.2, y) * smoothstep(0.98, 0.9, y)
		c = mix(c, C["edge"], 0.3 * sides * smoothstep(0.1, 0.07, np.abs(z - lip)) * smoothstep(0.5, 0.2, np.abs(N[:, 2])))
		# A dark streak behind the eye.
		e = self.eyes["R"]["c"] - self.h0
		streak = smoothstep(0.05, 0.02, np.abs(z - e[2] + 0.01 + 0.09 * (e[1] - y))) * smoothstep(e[1] + 0.02, e[1] - 0.05, y) * smoothstep(0.08, 0.3, y) * smoothstep(0.14, 0.2, ax)
		c = mix(c, C["edge"], 0.6 * streak)
		q = np.stack([x, y, z], 1)
		for sx in (-1, 1):
			p = self.march(self.h0 + np.array([sx * 0.1, 0.86, 0.045]), (sx * 0.8, 0.42, 0.1)) - self.h0
			c = mix(c, dark * 0.6, smoothstep(1.2, 0.75, _len((q - p) / np.array([0.028, 0.034, 0.022]))))
			c = mix(c, dark, 0.5 * smoothstep(1.35, 1.05, _len(q - e * np.array([sx, 1, 1])) / 0.072))
		# Inside the mouth.
		gap = np.abs(z - lip)
		inside = smoothstep(SLOT_Y - 0.06, SLOT_Y - 0.01, y) * smoothstep(0.02, 0.014, gap)
		deep = -self.solid(q + self.h0)
		c = mix(c, dark * 0.75, inside)
		c = mix(c, rgb(236, 150, 150), inside * smoothstep(0.012, 0.03, deep))
		c = mix(c, rgb(150, 62, 74), 0.85 * inside * smoothstep(0.08, 0.17, deep) * smoothstep(0.6, 0.3, y))
		return mix(col, c, hd)

	def paint_all(self, raster, variant):
		img = Z.Animal.paint_all(self, raster, variant)
		M, K = raster[2], raster[3]
		for kind, c in ((TONGUE, rgb(126, 30, 52)), (FANG, rgb(255, 250, 232))):
			own = M & (K == kind)
			for _ in range(3):  # bleed over the edges of its islands
				grow = own.copy()
				for ax in (0, 1):
					for d in (1, -1):
						grow |= np.roll(own, d, ax)
				own = own | (grow & ~M)
			img[own] = c
		return img

	def eye_look(self, variant):
		# An off-white ball round a smaller iris, set a little towards the nose: white stays in the squint's slit.
		return dict(iris=self.COATS[variant]["iris"], pupil=22, ring=36, iris_at=(0, 8), slit=1.0, sclera=rgb(238, 232, 216), limbus=0.5)

	# -- movement --
	def shape(self, clip, t, f):
		"""One frame: ground part, `column` keywords, head (yaw, pitch, roll), jaw, tongue out 0..1, tongue wag,
		hood (0 folded, 1 as standing, more = flared) and how far its edges curl forward (degrees)."""
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		q = lambda *p: spline(f, p)
		flick = lambda c, w=0.045: pulse(t, c, w)
		lerp = lambda a, b, k: tuple(x + (y - x) * k for x, y in zip(a, b))
		if clip in A.TRACKS:
			x, y = A.on_track(clip, _S + A.TRACKS[clip][1] * t)
			g = self.lay(x, y - A.track(clip)[2][-1] * t)
			base = float(np.interp(S_LIFT, _S, x))
			if clip == "Walk":
				out = max(flick(0.18, 0.05), flick(0.3, 0.05), flick(0.7, 0.05))
				return g, dict(pitch=(50, 86, 84, 72, 2), x=0.12 * base), (3 * s(1, 0.1), 1.5 * s(2), 1.5 * s(1, 0.3)), -3 * out, out, 22 * s(10) * out, 0.62 + 0.05 * s(1), 0
			if clip == "Run":
				return g, dict(pitch=(38, 58, 38, 22, 2), x=0.1 * base), (3 * s(1, 0.1), 2 * s(2), 2 * s(1, 0.3)), -4, 0, 0, 0.22, 0
			return g, dict(pitch=(7, 9, 6, 3, 1), x=0.15 * base), (4 * s(1, 0.1), 1 + s(2), 2 * s(1, 0.3)), -9, 0, 0, 0.0, 0
		if clip == "Idle":
			w = s(1)
			h = REST_HEADING + 0.25 * s(2) * smoothstep(-5.4, -7, _S) * (0.4 + 0.6 * pulse(t, 0.5, 0.45))
			br = 0.012 * (1 - math.cos(TAU * 3 * t)) * np.exp(-((_S + 0.9) / 1.4) ** 2)
			out = max(flick(0.14), flick(0.22), flick(0.6), flick(0.68))
			return (self.bend(h, br), dict(pitch=lerp(STAND, (58, 99, 96, 88, 4), 0.5 - 0.5 * math.cos(TAU * 2 * t)), yaw=5 * w, x=0.17 * w),
				(8 * w, 2 * s(2), -1.5 * w), -4 * out, out, 24 * s(12) * out, 1 + 0.07 * s(3), 3 * s(3))
		if clip == "Graze":
			taste = max(flick(0.08, 0.035), flick(0.16, 0.035), flick(0.24, 0.035), flick(0.9, 0.035))
			bite = pulse(t, 0.42, 0.055)
			gulp = max(pulse(t, 0.55, 0.05), 0.8 * pulse(t, 0.66, 0.05))
			lift = pulse(t, 0.6, 0.17)
			g = self.bend(REST_HEADING, 0.012 * (1 + s(3)) * np.exp(-((_S + 0.9) / 1.4) ** 2))
			nod, jaw = -20 + 13 * bite + 26 * lift, -26 * bite - 11 * gulp - 3 * taste
			height = 0.255 + 0.95 * math.sin(math.radians(max(-nod, 0))) + 0.95 * math.sin(math.radians(-jaw)) + 0.34 * lift  # the chin just clears the ground
			return (g, dict(pitch=(48, 52, 8, -38 + 6 * lift, -36 + 26 * lift), yaw=9 * s(1), height=height),
				(11 * s(1), nod, 3 * s(1)), jaw, taste, 24 * s(24) * taste, 0.12 + 0.16 * gulp, 0)
		if clip == "Startle":
			# Rears up tall, flares and hisses, feints a strike, settles.
			tall = q((0, 0), (5, 0.85), (9, 1), (14, 1), (17, 0), (20, 0.1), (26, 0.25), (33, 0))
			hit = q((0, 0), (13, 0), (15, 0.5), (17, 1), (19, 0.85), (25, 0.1), (33, 0))
			p = lerp(lerp(STAND, (64, 108, 104, 88, 6), tall), (34, 74, 48, 40, -4), hit)
			h = REST_HEADING * (1 + 0.1 * tall - 0.1 * hit)
			jaw = q((0, 0), (4, -8), (8, -34), (13, -42), (16, -54), (19, -34), (23, -5), (33, 0))
			out = q((0, 0), (22, 0), (25, 1), (27, 0.15), (29, 0.85), (32, 0), (33, 0))
			lift = 0.3 * tall * smoothstep(-1.3, S_LIFT, _S) ** 1.5 + 0.16 * tall * smoothstep(-5.8, -7.0, _S) * (0.6 + 0.4 * math.sin(f * 2.4))
			return (self.bend(h, lift), dict(pitch=p, start=14 * tall), (0, 7 * tall + 9 * hit, 0), jaw, max(out, 0), 22 * math.sin(f * 2) * max(out, 0),
				1 + 0.2 * q((0, 0), (5, 1), (20, 1), (33, 0)), 16 * q((0, 0), (5, 1), (20, 0.8), (33, 0)))
		if clip == "Struggle":
			k = smoothstep(1.5, -3.0, _S)
			h = 1.0 * np.sin(TAU * (_S / 5.6 + 2 * t)) * (0.5 + 0.5 * k) * smoothstep(1.2, -0.6, _S)
			lift = 0.55 * smoothstep(-4.6, -7.0, _S) * (1 + s(2, 0.2)) + 0.16 * np.exp(-((_S + 2.2) / 0.9) ** 2) * (1 + s(2, 0.7))
			p = lerp((58, 100, 92, 70, 4), (40, 88, 62, 50, -4), 0.5 + 0.5 * s(2, 0.05))
			twist = lambda v: 0.5 * s(1, 0.3) * np.sin(TAU * (v - S_LIFT) / 3.4) * smoothstep(S_LIFT, S_LIFT + 0.8, v)
			return (self.bend(h, lift), dict(pitch=p, yaw=24 * s(1, 0.05), x=0.75 * s(1), wind=twist), (30 * s(1, 0.12), 10 + 13 * s(2, 0.3), -16 * s(1, 0.2)),
				-32 - 10 * s(3), 0.3 + 0.3 * s(2, 0.1), 20 * s(4), 1.08 + 0.1 * s(2, 0.1), 12)
		if clip == "Exhausted":
			br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
			lift = 0.05 * br * np.exp(-((_S + 0.7) / 1.6) ** 2)
			lie = lambda v: 0.75 * np.sin(TAU * (v - S_LIFT) / 4.2) * smoothstep(S_LIFT, S_LIFT + 0.6, v)
			return (self.bend(REST_HEADING * 0.96, lift), dict(pitch=(0, 0, 0, 0, 3), wind=lie, yaw=-6), (10 + 1.5 * s(1), 7 + 2 * br, 2),
				-6 - 3 * br, 0.75 + 0.12 * br, 6 * s(1), 0.1 + 0.12 * br, 0)
		raise KeyError(clip)

	@staticmethod
	def turned(d, heading):
		"""Rotation whose +Y runs along d with +X level, to the right of the heading."""
		y = Vector(d).normalized()
		x = Vector((math.cos(heading), -math.sin(heading), 0))
		x = (x - x.dot(y) * y).normalized()
		return Matrix((x, y, x.cross(y))).transposed()

	def bone_turns(self, J, s, heads):
		out = {}
		for i, b in enumerate(CHAIN):
			d = J[i + 1] - J[i]
			mid = (np.concatenate([S_BACK[::-1], S_FWD[1:]])[i:i + 2]).mean()
			h = float(np.interp(mid, s, heads)) if mid > S_LIFT + 0.05 else math.nan
			out[b] = self.turned(d, h if h == h else math.atan2(d[0], d[1]))
		return out

	def pose(self, clip, f):
		if clip == "Squint":
			return Z.Animal.pose(self, clip, f)
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		ground, col, (yaw, pitch, roll), jaw, out, wag, hood, curl = self.shape(clip, t, t * n)
		pts, s, heads = self.column(ground, **col)
		J = self.joints(pts, s)
		rig, basis, P = self.rig, {}, {"Root": self.rig.rest["Root"]}
		if not hasattr(self, "rest_turns"):
			self.rest_turns = self.bone_turns(self.rest_joints, *self.rest_curve()[1:])
		turns = self.bone_turns(J, s, heads)

		def put(b, origin, turn):
			M = (turn @ rig.rest[b].to_3x3()).to_4x4()
			M.translation = Vector(origin)
			basis[b] = rig.frame0(P, b).inverted() @ M
			P[b] = M
		for b in [n for n, _ in FWD] + [n for n, _ in BACK]:
			i = CHAIN.index(b)
			put(b, J[i + 1] if b.startswith("Tail") else J[i], turns[b] @ self.rest_turns[b].inverted())
		put("Head", J[-1], Rz(-yaw) @ Rx(pitch) @ Ry(roll))
		basis["Jaw"] = rig.basis("Jaw", Rx(jaw + 1.9))  # the lips are modelled a little apart
		basis["Tongue"] = rig.basis("Tongue", Rx(-0.45 * jaw), (0, 0.42 * out, 0))
		basis["TongueTip"] = rig.basis("TongueTip", Rx(wag - 14 * out))
		for k, neck in WING.items():
			axis = Vector(self.B[neck][1]) - Vector(self.B[neck][0])
			for sd, sx in Z.SIDES.items():
				R = Matrix.Rotation(math.radians(sx * curl), 3, axis)
				basis[f"Hood{sd}{'' if k == 1 else k}"] = rig.basis(f"Hood{sd}{'' if k == 1 else k}", R, (-sx * FOLD * (1 - hood), 0, 0))
		return basis

	# -- checks and pictures --
	def motion_checks(self, arm, ob, errors):
		Z.Animal.motion_checks(self, arm, ob, errors)
		low = [b for b, _ in BACK] + ["Hips", "Spine"]  # joints on the ground
		for clip, g in self.speeds().items():
			assign(arm, find_action(clip))
			v = Z.ground_speed(g, self.CLIPS[clip]) / FPS
			line = np.stack(A.on_track(clip, np.linspace(-25, 25, 10000)), 1)
			slip = 0.0
			for f in range(self.CLIPS[clip] + 1):
				bpy.context.scene.frame_set(f)
				for b in low:
					at = np.array((arm.matrix_world @ arm.pose.bones[b].head)[:2])
					slip = max(slip, float(_len(line - (at + [0, v * f])).min()))
			print(f"KingCobra {clip}: {v * FPS:.2f} studs/s, the body stays within {slip:.3f} studs of one track on the ground", flush=True)
			if slip > 0.03:
				errors.append(f"{clip}: the body slips sideways off its track ({slip:.3f})")

	def view(self, name):
		c = np.array([0, -0.2, 1.5])
		d = Z.unit(dict(side=(1, 0.05, 0.16), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35))[name])
		return Z.camera(tuple(c + d * 14.6), tuple(c), lens=45)

	CLOSE = ((0.75, 0.8, 0.12), (1, 0.06, 0.05), (0.02, 1, 0.02), (-0.5, -0.9, 0.3))

	def draft(self, args):
		super().draft(args)
		sc = bpy.context.scene
		self.poke(args)
		sc.render.resolution_x, sc.render.resolution_y = 800, 700
		variant = args[args.index("--variant") + 1].split(",")[-1] if "--variant" in args else self.VARIANTS[0]
		tiles = []
		for i, d in enumerate(self.CLOSE):
			c = self.h0 + [0, 0.2 if i < 3 else 0, -0.7]
			Z.camera(tuple(c + Z.unit(d) * 5.4), tuple(c), lens=62)
			tiles.append(f"/tmp/z6/KingCobra/_{i}.png")
			Z.render(tiles[-1])
		Z.grid_tiles(tiles, 800, 700, 2, f"/tmp/z6/KingCobra/close_{variant}.png")

	def poke(self, args):
		"""--at Clip:frame poses the close-ups of a draft."""
		clip, f = (args[args.index("--at") + 1] if "--at" in args else "Idle:0").split(":")
		b = self.pose(clip, int(f))
		for pb in self.arm.pose.bones:
			pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))

	def previews(self):
		Z.Animal.previews(self)
		files = [os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb") for v in self.VARIANTS]
		Z.render_setup((1600, 640), 24)
		for i, p in enumerate(files):
			self.load(p, ((i - 1.5) * 4.9 + 0.2, 0, 0), -138)
		Z.camera((0, -27, 8.4), (0, 0, 1.65), lens=44)
		Z.render(os.path.join(Z.OUT_PREV, "kingcobra_lineup.png"))
		Z.render_setup((1200, 900), 32)
		arm, acts = self.load(files[0], (0, 0, 0), -138)
		Z.pose_at(arm, acts["Idle"], 0)
		c = np.array(Rz(-138) @ Vector(self.h0 + [0, 0.25, -0.7]))
		Z.camera(tuple(c + Z.unit((0.05, -1, 0.14)) * 5.4), tuple(c), lens=58)
		Z.render(os.path.join(Z.OUT_PREV, "kingcobra_close.png"))


if __name__ == "__main__":
	Z.main(KingCobra)
