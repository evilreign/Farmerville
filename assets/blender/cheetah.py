"""Farmerville cheetah generator (Blender 5.x, run as a Python module). Pipeline: zone6_common.py, zone9_common.py.

    /tmp/bvenv/bin/python assets/blender/cheetah.py --preview     # options in zone6_common.py

A grown animal built for speed: a small, short, high-browed head with a very short blunt muzzle, amber eyes under a
frowning brow and black tear lines, a strong neck carried forward, a deep narrow chest, a waist tucked high, shoulder
blades that slide, hind legs with a real knee and hock, long lean legs and a long tail that flattens to a bushy ringed
tip. About 3.8 studs to the ear tips, 7.3 long with the tail.

The legs, the shoulders and the gaits come from cat_legs.py (extra bones: LegB*_Hock, LegF*_Shoulder).
Clips (24 fps): Idle 72 (alert scanning, the first second straight ahead: the squint plays over it), Walk 26 (long,
flowing, level), Run 13 and Flee 11 (rotary gallop, both suspensions, the back bends between pelvis and ribs while chest
and head stay level), Graze 96 (crouched, lapping), Startle 33 (arched hop to the side and a skip back), Struggle 24
(leaping, twisting, swatting), Exhausted 72 (panting fast), Squint 48.

The eyes sit in sockets cut into the finished mesh (fine_head), so the lids never cut through the face.
The mouth is real: the lips are cut along the painted line and open on a dark mouth with a tongue and four fangs.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy  # (first: it brings mathutils)
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import zone6_common as Z  # noqa: E402
from big_cat import TAIL_S, BigCat, torso_w  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, main, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X, FRONT, BACK = (cat_legs.CHEETAH[n] for n in ("x", "front", "back"))
FACE = np.array([0, 2.02, 3.33])  # the middle of the skull: everything on the head is measured from here
TEAR = [(30, -0.03), (37, -0.1), (48, -0.18), (60, -0.255)]  # the tear line below the eye: degrees round the head from its nose, height
EAR = np.array([0.3, -0.17, 0.27])  # the middle of the right ear, from FACE
CORNER = 0.17  # how far in front of FACE the mouth starts
MOUTH, TONGUE, FANG = 4, 5, 6  # vertex kinds, after zone6_common's

COMMON = dict(coat=rgb(214, 166, 100), back=rgb(194, 142, 78), pale=rgb(246, 235, 214), mark=rgb(42, 32, 29), tear=rgb(30, 23, 22),
	nose=rgb(44, 33, 33), mouth=rgb(48, 34, 32), ear=rgb(50, 38, 34), inner=rgb(222, 200, 172), mantle=rgb(222, 190, 142),
	tip=rgb(248, 242, 228), iris=rgb(206, 132, 40), lid=rgb(230, 176, 108))

MAW = rgb(38, 17, 20), rgb(98, 44, 46), rgb(204, 116, 112), rgb(240, 230, 206)  # throat, gums, tongue, fangs


# The body as cross-sections, traced from a photo: along its axis, the two edges in the side view, half the width, and how
# much narrower the lower edge is. Trunk: along y, belly and back. Neck: along its axis, throat and nape.
TRUNK = [(-1.66, 2.12, 2.42, 0.1, 0), (-1.5, 1.98, 2.7, 0.21, 0), (-1.25, 1.9, 2.88, 0.27, 0), (-0.95, 1.88, 2.94, 0.295, 0), (-0.55, 1.85, 2.92, 0.29, 0.1),
	(-0.1, 1.74, 2.88, 0.31, 0.2), (0.35, 1.62, 2.88, 0.33, 0.3), (0.75, 1.55, 2.94, 0.33, 0.35), (1.05, 1.56, 2.92, 0.315, 0.35), (1.35, 1.63, 2.8, 0.28, 0.3),
	(1.58, 1.78, 2.6, 0.215, 0.2), (1.72, 1.92, 2.42, 0.13, 0)]
NECK_A, NECK_B = np.array([1.1, 2.35]), np.array([1.8, 3.22])
NECK_ROWS = [(0.1, -0.62, 0.52, 0.24, 0), (0.35, -0.59, 0.5, 0.25, 0.1), (0.6, -0.48, 0.43, 0.235, 0.1), (0.85, -0.37, 0.375, 0.225, 0.1), (1.1, -0.3, 0.35, 0.215, 0)]
# Legs, along z: the hind and the front edge, half the width, and how far out the middle is.
FORELEG = [(0.1, 1.05, 1.27, 0.09, 0.24), (0.34, 1.0, 1.25, 0.098, 0.24), (0.6, 0.98, 1.23, 0.088, 0.24), (0.9, 0.94, 1.23, 0.1, 0.24), (1.25, 0.88, 1.24, 0.118, 0.235),
	(1.55, 0.86, 1.32, 0.135, 0.23), (1.85, 0.86, 1.52, 0.15, 0.225), (2.15, 0.85, 1.6, 0.145, 0.215), (2.5, 0.75, 1.42, 0.115, 0.19), (2.8, 0.75, 1.1, 0.08, 0.13)]
HINDLEG = [(0.1, -1.67, -1.46, 0.085, 0.24), (0.3, -1.73, -1.52, 0.076, 0.24), (0.57, -1.8, -1.55, 0.077, 0.24), (0.78, -1.86, -1.52, 0.088, 0.24), (0.98, -1.8, -1.4, 0.094, 0.24),
	(1.22, -1.75, -1.17, 0.118, 0.235), (1.5, -1.78, -0.99, 0.145, 0.225), (1.8, -1.8, -0.95, 0.165, 0.215), (2.15, -1.78, -0.96, 0.165, 0.2), (2.5, -1.64, -1.0, 0.13, 0.18), (2.75, -1.45, -1.1, 0.08, 0.14)]


def sd_loft(s, v, x, rows):
	"""Distance to a body drawn as oval sections along s. rows: s, the two edges along v, half the width, then for the trunk
	(5 columns, x symmetric) how much narrower it is towards the first edge, or for a leg the middle in x."""
	keys = np.array(rows)
	S = np.linspace(keys[0, 0], keys[-1, 0], 60)
	T = [np.array([spline(q, list(zip(keys[:, 0], keys[:, i]))) for q in S]) for i in range(1, 5)]
	u = np.clip(s, S[0], S[-1])
	lo, hi, w, e = (np.interp(u, S, t) for t in T)
	leg = keys[0, 4] > 0.1
	c, h = (lo + hi) / 2, (hi - lo) / 2
	p, q = (x - e if leg else x), v - c
	if not leg:
		w = w * (1 - e * smoothstep(0.3, -1, q / h))
	k0 = np.sqrt((p / w) ** 2 + (q / h) ** 2)
	k1 = np.sqrt((p / w ** 2) ** 2 + (q / h ** 2) ** 2)
	slope = np.interp(u, S, np.gradient((T[0] + T[1]) / 2, S))
	d = k0 * (k0 - 1) / np.maximum(k1, 1e-6) / np.sqrt(1 + slope ** 2)
	past = np.abs(s - u)
	return np.where(past > 0, np.hypot(np.maximum(d, 0), past) + np.minimum(d, 0) * (past == 0), d)


def face(bm, verts, out):
	"""A face that looks along out."""
	n = (verts[1].co - verts[0].co).cross(verts[2].co - verts[0].co)
	if len(verts) == 4:
		n = (verts[2].co - verts[0].co).cross(verts[3].co - verts[1].co)
	bm.faces.new(verts if n.dot(Vector(out)) >= 0 else list(verts)[::-1])


def up_of(e, up):
	"""How far above the mouth line the face at a cut edge lies."""
	vs = e.link_faces[0].verts
	return max((up(v) for v in vs), key=abs)


def chain(edges):
	"""The vertices of a run of edges in order, from the left end to the right one."""
	near = {}
	for e in edges:
		a, b = e.verts
		near.setdefault(a, []).append(b)
		near.setdefault(b, []).append(a)
	ends = [v for v, n in near.items() if len(n) == 1]
	assert len(ends) == 2, f"the mouth line has {len(ends)} ends"
	run = [min(ends, key=lambda v: v.co.x)]
	while True:
		more = [v for v in near[run[-1]] if v not in run[-2:]]
		if not more:
			return run
		run.append(more[0])


class Cheetah(cat_legs.CatLegs, Zone9Animal, BigCat):
	SPECIES = "Cheetah"
	VARIANTS = ["Golden", "King", "White", "Black"]
	CAT, GAIT = cat_legs.CHEETAH, cat_legs.CHEETAH_GAITS
	CLIPS = cat_legs.clips(GAIT, {"Idle": 72, "Graze": 96, "Startle": 33, "Struggle": 24, "Exhausted": 72})
	GAITS = cat_legs.gaits(GAIT)
	VOXEL = 0.021
	TRIS = 4370
	LO, HI = (-0.75, -4.6, -0.05), (0.75, 2.85, 4.1)
	SIZE = ((0.7, 1.2), (6.3, 7.4), (3.6, 3.95))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.23, -0.15, 0.2, 0.4
	SNOUT_Y, SNOUT_MAX = 2.62, 0.35
	EYE = dict(r=0.076, sink=0.62, origin=(0.05, 2.0, 3.41), aim=(0.44, 0.9, 0.0), gaze=(0.3, 0.95, 0.0))
	SLANT = 17  # degrees the inner corner of the eye sits lower
	LID = dict(open=33, low=-48, close=40, low_close=14, angry=12)
	NECK = dict(at=(0, 1.82, 3.02), axis=(0, 0.83, 0.56), reach=1.2)
	HEAD_LOOK = (0, -0.1, -0.08, 1.15)
	COATS = {
		"Golden": COMMON,
		"King": dict(COMMON, coat=rgb(228, 190, 130), back=rgb(214, 171, 107), mark=rgb(38, 29, 28), mantle=rgb(150, 122, 92), iris=rgb(188, 116, 40), lid=rgb(238, 198, 136)),
		"White": dict(COMMON, coat=rgb(198, 169, 128), back=rgb(176, 145, 104), pale=rgb(244, 235, 218), mark=rgb(98, 76, 60), tear=rgb(66, 50, 44),
			nose=rgb(188, 136, 128), mouth=rgb(120, 98, 90), ear=rgb(128, 108, 90), inner=rgb(232, 200, 186), mantle=rgb(240, 230, 212),
			tip=rgb(255, 252, 246), iris=rgb(92, 140, 164), lid=rgb(176, 142, 108)),
		"Black": dict(COMMON, coat=rgb(84, 68, 57), back=rgb(68, 55, 47), pale=rgb(116, 97, 82), mark=rgb(42, 34, 31), tear=rgb(24, 20, 20),
			nose=rgb(34, 28, 28), mouth=rgb(28, 22, 22), ear=rgb(40, 34, 33), inner=rgb(116, 98, 90), mantle=rgb(98, 85, 77),
			tip=rgb(140, 124, 112), iris=rgb(222, 156, 50), lid=rgb(150, 124, 104)),
	}

	def __init__(self, voxel_scale=1.0):
		self.dots = {}
		Z.Animal.__init__(self, voxel_scale)  # everything here is in studs already: skip BigCat's scaling

	def make_eye(self, sx):
		e = Z.Animal.make_eye(self, sx)
		a = math.radians(self.SLANT) * sx
		u, s = e["u"], e["s"]  # rolled about the gaze: ball, lids and eye liner all follow
		out = s if s[0] * sx > 0 else -s
		e["u"] = math.cos(a * sx) * u - math.sin(a * sx) * out
		e["s"] = np.cross(e["f"], e["u"])
		return e

	# -- mouth --
	def mouth_z(self, ax, y):
		"""Height of the mouth line from FACE: a shallow bow under the nose, turning down at the corners."""
		return -0.258 - 0.03 * smoothstep(0.0, 0.11, ax) - 0.05 * smoothstep(0.36, 0.17, y)

	def refine(self, bm, kind, near, longest):
		"""Split the long edges of the body's faces near a place and put the new vertices on the shape."""
		for _ in range(4):
			edges = [e for e in bm.edges if e.calc_length() > longest and all(v[kind] == Z.BODY for v in e.verts)
				and (all(near(v.co) for v in e.verts) or near((e.verts[0].co + e.verts[1].co) / 2))]
			if not edges:
				break
			made = bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)["geom_inner"]
			new = [v for v in made if isinstance(v, bmesh.types.BMVert)]
			bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
			P = np.array([v.co[:] for v in new])
			for _ in range(6):
				d = self.sdf(P)
				g = np.stack([(self.sdf(P + h) - self.sdf(P - h)) / 0.004 for h in np.eye(3) * 0.002], 1)
				P = P - np.clip(d / np.maximum((g * g).sum(1), 0.2), -0.01, 0.01)[:, None] * g
			for v, p in zip(new, P):
				v.co = p

	def fine_head(self, bm, kind):
		"""Smooth ear rims (decimation leaves them angular), and a clean round socket: a rim that just clears the lids, and
		inside it the skin tucked in under the eyeball, so neither ball nor lids ever cut through the face."""
		at = lambda co: np.array([abs(co.x), co.y, co.z]) - FACE - EAR
		self.refine(bm, kind, lambda co: np.linalg.norm(at(co)) < 0.13 and at(co)[2] > -0.05, 0.04)
		for e in self.eyes.values():
			c, r = Vector(e["c"]), e["r"]
			self.refine(bm, kind, lambda co: (co - c).length < 1.4 * r, 0.5 * r)
			R = 1.16 * r
			skin = {v for v in bm.verts if v[kind] == Z.BODY and (v.co - c).length < 2.5 * r}
			far = lambda v: (v.co - c).length - R
			moves, rim = {}, set()
			for ed in {ed for v in skin for ed in v.link_edges}:  # the vertex nearest to the rim goes onto it
				a, b = ed.verts
				da, db = far(a), far(b)
				if da * db < 0:
					k = da / (da - db)
					p = a.co.lerp(b.co, k)
					v, d = (a, k) if k < 0.5 else (b, 1 - k)
					if v not in moves or d < moves[v][0]:
						moves[v] = d, p
			for v, (_, p) in moves.items():
				v.co = c + (p - c).normalized() * R
				rim.add(v)
			for v in skin - rim:
				if far(v) < 0:
					v.co = c + (v.co - c).normalized() * r * 0.78

	def build_mesh(self):
		"""The common mesh with its lips cut open and the inside of a mouth behind them."""
		ob = super().build_mesh()
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		for n in ("kind", "side", "lip"):
			bm.verts.layers.int.new(n)
		kind, side, lip = (bm.verts.layers.int[n] for n in ("kind", "side", "lip"))
		bm.verts.ensure_lookup_table()
		for v, k, s in zip(bm.verts, self.kind, self.side):
			v[kind], v[side] = int(k), int(SIDES.get(s, 0))
		self.fine_head(bm, kind)
		up = lambda v: v.co.z - FACE[2] - float(self.mouth_z(np.array(abs(v.co.x)), np.array(v.co.y - FACE[1])))
		front = lambda f: all(v[kind] == Z.BODY and v.co.y > FACE[1] + 0.06 and abs(up(v)) < 0.16 for v in f.verts)

		def cut(fs, co, no):
			geom = list({x for f in fs for x in (f, *f.edges, *f.verts)})
			bmesh.ops.bisect_plane(bm, geom=geom, dist=0.0015, plane_co=co, plane_no=no)
		cut([f for f in bm.faces if front(f)], (0, FACE[1] + CORNER, 0), (0, 1, 0))
		near = [f for f in bm.faces if front(f)]
		shift = lambda sign: [setattr(v.co, "z", v.co.z + sign * h) for v, h in heights.items()]
		heights = {v: v.co.z - up(v) for v in bm.verts}  # flatten the mouth line to z = 0, cut, and put it back
		shift(-1)
		cut(near, (0, 0, 0), (0, 0, 1))
		new = [v for v in bm.verts if v not in heights]
		for v in new:
			v.co.z = 0.0
		heights.update({v: FACE[2] + float(self.mouth_z(np.array(abs(v.co.x)), np.array(v.co.y - FACE[1]))) for v in new})
		shift(1)
		at_line = lambda v: abs(up(v)) < 0.0025 and v.co.y > FACE[1] + CORNER - 0.002 and v[kind] == Z.BODY
		seam = [e for e in bm.edges if all(at_line(v) for v in e.verts)]
		bmesh.ops.split_edges(bm, edges=seam)
		chains = {}
		for sign in (1, -1):
			edges = [e for e in bm.edges if e.is_boundary and all(at_line(v) for v in e.verts) and sign * up_of(e, up) > 0]
			chains[sign] = chain(edges)
			for v in chains[sign]:
				v[lip] = sign
		O, sheets = Vector((0, FACE[1] + 0.1, 0)), {}
		for sign, loop in chains.items():
			rings = [loop]
			for k, dz in ((0.86, 0.035), (0.45, 0.05)):
				ring = []
				for v in loop:
					w = bm.verts.new((v.co.x * k, O.y + (v.co.y - O.y) * k, v.co.z + sign * dz))
					w[kind], w[lip] = MOUTH, sign
					ring.append(w)
				rings.append(ring)
			end = bm.verts.new((0, O.y, sum(v.co.z for v in rings[-1]) / len(loop)))
			end[kind], end[lip] = MOUTH, sign
			for a, b in zip(rings, rings[1:]):
				for i in range(len(loop) - 1):
					face(bm, (a[i], a[i + 1], b[i + 1], b[i]), (0, 0, -sign))
			for i in range(len(loop) - 1):
				face(bm, (rings[-1][i], rings[-1][i + 1], end), (0, 0, -sign))
			sheets[sign] = [r[0] for r in rings] + [end] + [r[-1] for r in rings[::-1]]
		a, b = sheets[1], sheets[-1]
		for i in range(len(a) - 1):  # the throat
			face(bm, list(dict.fromkeys((a[i], a[i + 1], b[i + 1], b[i]))), (0, 1, 0))
		for sign, x, long, r in ((1, 0.064, 0.075, 0.016), (-1, 0.05, 0.06, 0.013)):
			for sx in (-1, 1):
				v = min(chains[sign], key=lambda v: abs(v.co.x - sx * x) - v.co.y)
				c = Vector((sx * x, O.y + (v.co.y - O.y) * 0.9, v.co.z + sign * 0.012))
				base = [bm.verts.new(c + Vector((r * math.cos(q), 1.3 * r * math.sin(q), 0))) for q in np.linspace(0, TAU, 6)[:5]]
				tip = bm.verts.new(c + Vector((0, -0.008, -sign * long)))
				for v in base + [tip]:
					v[kind], v[lip] = FANG, sign
				for i in range(5):
					f = (base[i], base[(i + 1) % 5], tip)
					face(bm, f, sum((q.co for q in f), Vector()) / 3 - c - Vector((0, 0, -sign * long * 0.33)))
		rows = []
		for y, w, dz in ((0.13, 0.045, -0.035), (0.22, 0.06, -0.012), (0.31, 0.056, -0.012), (0.37, 0.036, -0.022)):
			z = FACE[2] + float(self.mouth_z(np.array(0.05), np.array(y))) + dz
			rows.append([bm.verts.new((w * x, FACE[1] + y, z - 0.03 * x * x - 0.006 * (x == 0))) for x in (-1, -0.5, 0, 0.5, 1)])
		rows.append([bm.verts.new((0.02 * x, FACE[1] + 0.385, z - 0.03)) for x in (-1, -0.5, 0, 0.5, 1)])
		for a, b in zip(rows, rows[1:]):
			for i in range(4):
				face(bm, (a[i], a[i + 1], b[i + 1], b[i]), (0, 0, 1))
		for v in (v for row in rows for v in row):
			v[kind], v[lip] = TONGUE, -1
		me = ob.data
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4 or any(v[lip] for v in f.verts) and len(f.verts) > 3])
		bm.verts.ensure_lookup_table()
		self.kind = np.array([v[kind] for v in bm.verts])
		self.side = np.array([{1: "R", -1: "L"}.get(v[side], "") for v in bm.verts])
		self.lip = np.array([v[lip] for v in bm.verts])
		bm.to_mesh(me)
		me.validate()  # the cuts can leave doubled faces
		bm.free()
		for n in ("kind", "side", "lip"):
			me.attributes.remove(me.attributes[n])
		me.shade_smooth()
		return ob

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(self.lip)[0]:
			i = int(i)
			for g in ob.vertex_groups:
				g.remove([i])
			w = 1.0  # the lips part from the corner on
			if self.kind[i] in (Z.BODY, MOUTH):
				w = 0.5 + 0.5 * float(smoothstep(CORNER, CORNER + 0.07, ob.data.vertices[i].co.y - FACE[1]))
			if self.kind[i] == MOUTH:
				w = max(w, 0.7)
			own, other = (head, jaw) if self.lip[i] > 0 else (jaw, head)
			own.add([i], w, "REPLACE")
			if w < 1:
				other.add([i], 1 - w, "REPLACE")

	# -- anatomy --
	def tail(self):
		pts = [(-1.5, 2.6), (-1.82, 2.4), (-2.03, 1.92), (-2.16, 1.4), (-2.4, 0.95), (-2.82, 0.66), (-3.32, 0.6), (-3.76, 0.78), (-4.1, 1.12)]
		x = np.linspace(0, len(pts) - 1, 28)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		S = L / L[-1]
		return out, np.interp(S, [0, 0.12, 0.5, 0.85, 1], [0.15, 0.118, 0.112, 0.12, 0.085]), S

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
			"Hips": ((0, -1.25, 2.54), (0, -0.45, 2.6), "Root"),
			"Spine": ((0, -0.45, 2.6), (0, 0.4, 2.56), "Hips"),
			"Chest": ((0, 0.4, 2.56), (0, 1.25, 2.6), "Spine"),
			"Neck": ((0, 1.25, 2.6), (0, 1.68, 3.2), "Chest"),
			"Head": ((0, 1.68, 3.2), (0, 2.5, 3.26), "Neck"),
			"Jaw": ((0, 2.04, 3.11), (0, 2.44, 3.0), "Head"),
		}
		for s, sx in SIDES.items():
			e = FACE + EAR * (sx, 1, 1)
			B["Ear" + s] = (tuple(e + (-sx * 0.07, 0.01, -0.08)), tuple(e + (sx * 0.06, -0.02, 0.1)), "Head")
		B.update(self.leg_bones())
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
		# The trunk and the neck are drawn as cross-sections traced from a photo of a walking cheetah.
		add("trunk", lambda P: sd_loft(P[:, 1], P[:, 2], P[:, 0], TRUNK), 0, torso_w, "torso")
		ax = unit(NECK_B - NECK_A)
		up = np.array([-ax[1], ax[0]])
		na, nb = (0, *(NECK_A + 0.1 * ax)), (0, *NECK_B)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.55, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}

		def neck_d(P):
			q = P[:, 1:] - NECK_A
			return sd_loft(q @ ax, q @ up, P[:, 0], NECK_ROWS)
		add("neck", neck_d, 0.2, neck_w, "torso")

		at = lambda x, y, z: (x, FACE[1] + y, FACE[2] + z)

		def head_w(P):
			q = P - FACE
			w = 0.045 - 0.04 * smoothstep(CORNER - 0.04, CORNER + 0.07, q[:, 1])  # sharp between the lips, soft behind them
			mz = self.mouth_z(np.abs(q[:, 0]), q[:, 1])
			j = smoothstep(mz + w, mz - w, q[:, 2]) * smoothstep(0.0, CORNER, q[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		# Head: a round high skull, a domed forehead that falls steeply to a very short deep muzzle, wide cheeks.
		add("skull", ell(at(0, -0.07, 0.03), (0.325, 0.375, 0.325)), 0.09, head_w, "head")
		add("dome", ell(at(0, 0.09, 0.13), (0.24, 0.235, 0.215)), 0.1, head_w, "head")
		add("bridge", cone(at(0, 0.2, 0.01), at(0, 0.385, -0.1), 0.125, 0.09), 0.07, head_w, "head")
		add("snout", cone(at(0, 0.12, -0.17), at(0, 0.29, -0.215), 0.21, 0.165), 0.09, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell(at(sx * 0.215, 0.06, -0.08), (0.145, 0.23, 0.19)), 0.09, head_w, "head")
			add("jowl" + s, cone(at(sx * 0.17, -0.03, -0.22), at(sx * 0.085, 0.25, -0.31), 0.13, 0.085), 0.08, head_w, "head")
			add("brow" + s, cone(at(sx * 0.075, 0.29, 0.13), at(sx * 0.215, 0.19, 0.17), 0.05, 0.05), 0.06, const_w(Head=1), "head")
			add("pad" + s, ell(at(sx * 0.085, 0.36, -0.195), (0.115, 0.125, 0.105)), 0.045, head_w, "muzzle")
		add("nose", ell(at(0, 0.475, -0.1), (0.084, 0.04, 0.05), rot_x(-15)), 0.025, const_w(Head=1), "nose")
		add("chin", ell(at(0, 0.335, -0.335), (0.11, 0.105, 0.07)), 0.04, head_w, "muzzle")
		for s, sx in SIDES.items():  # small, round, set low and wide
			a, b = at(sx * (EAR[0] - 0.08), EAR[1], EAR[2] - 0.09), at(sx * (EAR[0] + 0.05), EAR[1] - 0.03, EAR[2] + 0.09)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s)
			turn = rot_z(-sx * 26) @ rot_y(sx * 42)
			c, h = at(*(EAR * (sx, 1, 1))), at(*((EAR + (0.035, 0.068, 0.012)) * (sx, 1, 1)))
			add("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, (0.115, 0.068, 0.12), t), -sd_ellipsoid(P, h, (0.082, 0.068, 0.087), t)))(c, h, turn),
				0.04, w, "ear")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.tail_s(P)
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}

		def tail_d(P):  # flat like a rudder towards the tip
			flat = 1 + 0.55 * smoothstep(-2.5, -3.9, P[:, 1])
			return sd_polyline(P * np.stack([flat, np.ones(len(P)), np.ones(len(P))], 1), pts, rad)[0]
		add("tail", tail_d, 0.1, tail_w, "tail")
		self.leg_parts(add)
		return out

	def leg_parts(self, add):
		"""The legs' flesh, drawn as cross-sections too: slim forelegs, and hind legs with one long flat thigh."""
		C = self.CAT
		for s, sx in SIDES.items():
			for fb, rows, L, paw, k, cut in (("F", FORELEG, C["front"], C["front_paw"], 0.12, 1.75), ("B", HINDLEG, C["back"], C["back_paw"], 0.16, 1.95)):
				w = self.leg_w(fb + s)
				leg = (lambda rows, sx: lambda P: sd_loft(P[:, 2], P[:, 1], P[:, 0] * sx, rows))(rows, sx)
				add("limb" + fb + s, leg, k, w, "torso")
				add("low" + fb + s, (lambda leg, cut: lambda P: np.maximum(leg(P) - 0.004, P[:, 2] - cut))(leg, cut), 0, w, "leg")
				if fb == "F":
					add("elbow" + s, lambda P, sx=sx: sd_roundcone(P, (sx * C["x"], 0.98, 1.52), (sx * C["x"], 0.9, 1.6), 0.085, 0.06), 0.08, w, "leg")
				else:
					add("heel" + s, lambda P, sx=sx: sd_roundcone(P, (sx * C["x"], -1.75, 0.76), (sx * C["x"], -1.83, 0.84), 0.075, 0.045), 0.07, w, "leg")
				g, t, x = L["ground"], C["toe"], sx * C["x"]
				add("paw" + fb + s, lambda P, g=g, r=paw, x=x: sd_ellipsoid(P, (x, g + 0.015, r[2] * 0.88), r), 0.06, w, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):
					toe = (x + i * t * paw[0] / C["front_paw"][0], g + paw[1] * 0.8 - t * 0.5 * abs(i), t * 1.05)
					add(f"toe{fb}{s}{i}", lambda P, toe=toe: sd_ellipsoid(P, toe, (t * 0.63, t * 1.2, t * 1.1)), 0.3 * t, w, "paw")

	def uv_scale(self, c):
		return 2.2 if c[1] > 1.95 and c[2] > 2.85 else 1.5 if c[1] > 1.5 and c[2] > 2.85 else 1.0

	# -- coat --
	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1) and crease shading (0..1), the same for every colour. Short hair, finer on the face."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			flow = np.tile([0.0, -1.0, -0.35], (len(P), 1))
			flow[np.isin(region, ["leg", "paw"])] = (0, -0.25, -1)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			flow[face] = (P - (FACE + np.array([0, 0.48, -0.03])))[face]
			body = 0.6 * Z.fur_strands(P, N, flow, 0.016, 0.12) + 0.5 * Z.fur_strands(P, N, flow, 0.045, 0.36)
			fine = 0.6 * Z.fur_strands(P, N, flow, 0.01, 0.07) + 0.4 * Z.fur_strands(P, N, flow, 0.025, 0.16)
			cache[len(P)] = np.where(face, fine, body), self.occlusion(P, N, (0.04, 0.1, 0.24))
		return cache[len(P)]

	def spots(self, P, N, region, king):
		"""How dark each point is (0..1). Solid ovals of every size, thrown on the skin at uneven distances, denser on
		the back and small on the head and legs. The king's are big and run together into blotches."""
		if king in self.dots:
			return self.dots[king]
		x, y, z = P.T
		ax = np.abs(x)
		head, tail = region == "head", region == "tail"
		s = np.where(tail, self.tail_s(P), 0)
		leg = np.isin(region, ["leg", "paw"])
		q = P - FACE
		face = head & (y > 2.07)
		low = smoothstep(2.3, 1.2, z) * ~tail * ~head
		top = smoothstep(2.35, 2.85, z)
		gap = 0.225 - 0.045 * top - 0.075 * low
		if king:
			gap = (0.31 - 0.03 * top) * (1 - low) + 0.17 * low
		gap = np.where(tail, 0.155, np.where(face, 0.062, np.where((y > 1.8) & (z > 2.8), 0.095, np.where((y > 1.4) & (z > 2.8), 0.13, gap))))
		ok = ~np.isin(region, ["muzzle", "nose", "ear"]) & ~(tail & (s > 0.56)) & (z > 0.16)
		ok &= ~face | (q[:, 2] > 0.13) | ((ax > 0.2) & (q[:, 1] < 0.13) & (q[:, 2] > -0.15))
		ok &= ~((N[:, 2] < -0.3) & ~leg & ~tail & ~head)  # clean belly
		ok &= ~(leg & (N[:, 0] * np.sign(x) < -0.6))  # and inner legs
		ok &= ~((y > 1.0) & (ax < 0.27) & (N[:, 2] < 0.12) & (N[:, 1] > -0.2) & ~leg & ~head)  # and throat
		if king:
			ok &= ~((ax < 0.27) & (N[:, 2] > 0.4) & (y < 1.6) & ~tail & ~head)  # the stripes go here
		for e in self.eyes.values():
			ok &= _len(P - e["c"] - np.array([0, 0, 0.03])) > 0.135
		rng = random.Random(5)
		where = np.nonzero(ok)[0]
		big_area = where[~face[where]]
		pick = rng.sample(list(big_area), min(16000, len(big_area))) + rng.sample(list(where[face[where]]), min(2500, int(face[where].sum())))
		C, G, A, R, L = [], [], [], [], []
		Ca, Ga = np.zeros((6000, 3)), np.zeros(6000)
		m = 0
		for i in pick:
			g = gap[i] * rng.choice((0.72, 0.9, 1.0, 1.12, 1.25))
			if m and (_len(Ca[:m] - P[i]) < 0.5 * (Ga[:m] + g) * 0.94).any():
				continue
			Ca[m], Ga[m] = P[i], g
			m += 1
			turn = math.radians(rng.gauss(90 if leg[i] else 12, 32))  # ovals mostly lie along the body, or down the leg
			a = np.array([0, math.cos(turn), math.sin(turn)])
			a = a - (a @ N[i]) * N[i]
			A.append(a / max(np.linalg.norm(a), 1e-6))
			R.append(g * rng.uniform(0.27, 0.35) * (1.12 if king and g > 0.2 else 1))
			L.append(rng.uniform(1.05, 1.5) * (1.35 if king and g > 0.2 else 1))
		C, A, R, L = Ca[:m], np.array(A), np.array(R), np.array(L)
		amp = np.where(gap < 0.1, 0.012, 0.035)[:, None] * (1.9 if king else 1)
		W = P + (np.stack([Z.noise3(P * (7 if king else 13) + o) for o in (0, 17, 41)], 1) - 0.5) * amp * 1.5  # no two outlines match
		dark = np.zeros(len(P))
		for a in range(0, len(P), 8000):
			v = W[a:a + 8000][:, None] - C[None]
			along = np.einsum("ijk,jk->ij", v, A)
			d2 = np.maximum((v * v).sum(2) - along ** 2, 0) * L + along ** 2 / L
			if king:  # neighbours melt together
				f = np.exp(-1.5 * (d2 / R ** 2 - 1)).sum(1)
				dark[a:a + 8000] = smoothstep(0.55, 0.9, f)
			else:
				dark[a:a + 8000] = smoothstep(0.1, -0.1, (np.sqrt(d2) / R).min(1) - 1)
		if king:  # three thick stripes from the withers to the tail
			on = np.isin(region, ["torso", "leg"]) * smoothstep(1.55, 1.4, y) * smoothstep(0.1, 0.3, N[:, 2]) * (z > 2.5)
			wob = Z.noise3(P * 4) - 0.5
			mid = smoothstep(0.012, -0.012, ax - (0.052 + 0.035 * wob))
			at = 0.175 + 0.05 * wob - 0.05 * smoothstep(-0.9, -1.5, y)
			side = smoothstep(0.012, -0.012, np.abs(ax - at) - (0.04 + 0.03 * (Z.noise3(P * 5 + 9) - 0.5)))
			dark = np.maximum(dark, on * np.maximum(mid, side))
			dark = np.maximum(dark, tail * (s < 0.5) * smoothstep(0.012, -0.012, ax - 0.045 - 0.04 * wob) * (N[:, 2] > 0))
		# Tail: rings that grow towards the white tip, a little ragged.
		rag = 0.016 * (Z.noise3(P * 9) - 0.5)
		for c, h in ((0.61, 0.016), (0.7, 0.021), (0.79, 0.026), (0.885, 0.033)):
			dark = np.maximum(dark, tail * smoothstep(0.004, -0.004, np.abs(s + rag - c) - h * (1.2 if king else 1)))
		self.dots[king] = dark
		return dark

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.in_mouth = kind[kind != Z.EYE]
		self.on_lid = np.isin(self.in_mouth, [Z.LID_UP, Z.LID_LOW])  # lids have a flat colour of their own, so the squint reads
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		C, lid = self.COATS[variant], self.on_lid
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		q = P - FACE
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		tail, skull = region == "tail", region == "head"
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		on = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((q - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(2.35, 2.95, z) * smoothstep(-0.1, 0.8, nz) * ~head)
		col = mix(col, C["back"], 0.5 * skull * smoothstep(0.1, 0.24, q[:, 2]))
		# Silky pale belly, keel, throat, inner legs and lower face.
		pale = smoothstep(0.1, -0.5, nz) * smoothstep(2.6, 2.2, z) * ~is_leg * ~head * ~tail
		pale = np.maximum(pale, 0.55 * smoothstep(2.15, 1.75, z) * (region == "torso") * (y > -0.5))
		pale = np.maximum(pale, 0.5 * is_leg * smoothstep(0.2, 0.9, -N[:, 0] * np.sign(x)))
		pale = np.maximum(pale, smoothstep(0.35, -0.1, nz) * smoothstep(0.95, 1.2, y) * smoothstep(0.32, 0.18, ax) * smoothstep(0.04, -0.1, z - 2.58 - 0.8 * (y - 1.2)) * ~is_leg * smoothstep(0.05, -0.12, np.where(head, q[:, 1], -1)))
		pale = np.maximum(pale, 0.5 * tail * smoothstep(0.1, -0.7, nz))
		pale = np.maximum(pale, 0.6 * (region == "paw") * smoothstep(0.3, 0.12, z))
		pale = np.maximum(pale, head * smoothstep(-0.16, -0.25, q[:, 2]))
		for sx in (-1, 1):
			pale = np.maximum(pale, head * on((sx * 0.09, 0.37, -0.145), (0.13, 0.17, 0.1), 0.2))
			pale = np.maximum(pale, 0.2 * skull * on((sx * 0.15, 0.24, 0.14), (0.07, 0.12, 0.032), 0.5))
			pale = np.maximum(pale, 0.6 * head * on((sx * 0.2, 0.2, -0.05), (0.09, 0.13, 0.06), 0.7))
		col = mix(col, C["pale"], pale)
		# The mane: longer, paler, smoky hair on the nape and withers.
		mane = smoothstep(0.24, 0.08, ax + 0.05 * strands) * smoothstep(0.15, 0.5, nz) * smoothstep(0.35, 0.8, y) * smoothstep(2.05, 1.75, y) * ~is_leg * ~head
		col = mix(col, C["mantle"], 0.75 * mane)
		dark = self.spots(P, N, region, variant == "King")
		col = mix(col, C["mark"], dark * (1 - 0.55 * mane * (variant != "King")) * (0.96 + 0.04 * strands))
		col = mix(col, C["tip"], tail * smoothstep(0.93, 0.945, np.where(tail, self.tail_s(P), 0) + 0.012 * strands))
		
		# Ears: dark backs with a tawny rim, soft pale inside.
		c = np.stack([ax - EAR[0], q[:, 1] - EAR[1], q[:, 2] - EAR[2]], 1)
		inside = smoothstep(0.0, 0.35, N[:, 1] + 0.35 * N[:, 0] * np.sign(x))
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], np.maximum(smoothstep(0.072, 0.086, _len(c)), smoothstep(-0.02, -0.08, c[:, 2])))
		ec = mix(ec, mix(C["ear"] * 1.25, C["inner"], smoothstep(0.015, 0.08, _len(c + np.array([-0.01, 0, 0.03])))), 0.92 * inside)
		col = np.where((region == "ear")[:, None], ec, col)
		# Nose, the split under it, the mouth and rows of whisker dots.
		nose = head * on((0, 0.485, -0.048), (0.067, 0.055, 0.045), 0.1)
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.35, on((sx * 0.036, 0.5, -0.058), (0.017, 0.04, 0.012)) * nose)
		line = smoothstep(0.011, 0.004, ax) * (q[:, 1] > 0.38) * (q[:, 2] < -0.065) * (q[:, 2] > -0.185)
		mz = self.mouth_z(ax, q[:, 1])
		line = np.maximum(line, smoothstep(0.013, 0.005, np.abs(q[:, 2] - mz)) * smoothstep(0.17, 0.2, q[:, 1]))
		col = mix(col, C["mouth"], 0.88 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.03, 0.012), (-0.015, 0.02), (-0.06, 0.026), (0.02, -0.018), (-0.03, -0.014), (-0.075, -0.008)):
				p = self.march(FACE + np.array([sx * 0.06, 0.34 + dy, -0.135 + dz]), (sx, 0.55, 0))
				col = mix(col, C["mouth"], 0.65 * soft(p, (0.0085, 0.0085, 0.0085)) * (region == "muzzle"))
		# The frown: a shadow under the brow ridges, falling towards the nose, and two furrows between them.
		for sx in (-1, 1):
			d = sd_polyline(q * (1, 0.6, 1), np.array([(sx * 0.05, 0.19, 0.085), (sx * 0.125, 0.165, 0.142), (sx * 0.2, 0.12, 0.17)]), np.array([0.012, 0.018, 0.008]))[0]
			col = mix(col, C["back"] * 0.62, 0.5 * skull * smoothstep(0.022, -0.01, d) * ~lid)
			d = sd_polyline(q * (1, 0.3, 1), np.array([(sx * 0.024, 0.085, 0.075), (sx * 0.034, 0.075, 0.14)]), np.array([0.006, 0.003]))[0]
			col = mix(col, C["back"] * 0.55, 0.45 * skull * smoothstep(0.012, -0.003, d))
		# Eye liner, and the tear line: from the inner corner down beside the nose, then curving out to the corner of the mouth.
		for e in self.eyes.values():
			c, sx = e["c"], e["sx"]
			v = P - c  # almond: long towards both corners, thin above and below
			rim = np.sqrt((v @ e["s"] / 0.083) ** 2 + (v @ e["u"] / 0.064) ** 2 + (v @ e["f"] / 0.12) ** 2)
			col = mix(col, C["tear"], 0.95 * smoothstep(1.08, 0.94, rim) * head * ~lid)
			way = []
			i = c + e["r"] * 1.1 * (-sx * np.sign(e["s"][0]) * e["s"]) - FACE  # the inner corner of the eye
			keys = [(math.degrees(math.atan2(abs(i[0]), i[1] - 0.1)), i[2])] + TEAR
			for v in np.linspace(0, len(keys) - 1, 41):
				az, pz = (spline(v, [(i, k[j]) for i, k in enumerate(keys)]) for j in (0, 1))
				az = math.radians(az)
				way.append(self.march(FACE + np.array([0, 0.1, pz]), (sx * math.sin(az), math.cos(az), 0)))
			d = sd_polyline(P, np.array(way), np.linspace(0.015, 0.011, len(way)))[0]
			col = mix(col, C["tear"], 0.96 * smoothstep(0.006, -0.005, d) * np.isin(region, ["head", "muzzle"]) * ~lid)
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.012, 0.004, np.abs(ax - LEG_X - i * 0.072)) * smoothstep(g + 0.1, g + 0.15, y) * smoothstep(g + 0.4, g + 0.35, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.18))
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		shade = np.where(lid, 0.05, np.where(region == "ear", 0.15, np.where(head, 0.4, 0.55))) * crease
		out = col * (light * (1 + 0.1 * strands * (1 - nose)) * (1 - shade))[:, None]
		# Inside the mouth: dark, with a pink tongue (a groove down the middle) and ivory fangs.
		deep = mix(np.tile(MAW[0], (len(P), 1)), MAW[1], smoothstep(0.12, 0.38, q[:, 1]))
		out = np.where((self.in_mouth == MOUTH)[:, None], deep, out)
		tongue = np.tile(MAW[2], (len(P), 1)) * (1 - 0.25 * smoothstep(0.008, 0.002, ax) - 0.35 * smoothstep(0.28, 0.14, q[:, 1]))[:, None]
		out = np.where((self.in_mouth == TONGUE)[:, None], tongue, out)
		out = np.where((self.in_mouth == FANG)[:, None], MAW[3], out)
		return np.where(lid[:, None], C["lid"], out)

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=23, ring=62, lid=1.0)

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
		if clip in self.GAIT:
			return self.gait_body(clip, t)
		if clip == "Idle":
			# Watching the plain: straight ahead for a second (the squint plays over it), then to one side, then to the other.
			look = spline(f, [(0, 0), (26, 3), (33, 24), (45, 22), (52, -18), (63, -21), (70, 0)], 72)
			up = spline(f, [(0, 0), (26, 1), (33, 4), (45, 5), (52, 0), (63, 2), (70, 0)], 72)
			br = s(3)
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(0.45 * look) @ Rx(up + 0.6 * br), None)
			b["Head"] = (Rz(0.55 * look) @ Ry(0.12 * look) @ Rx(-0.7 * up), None)
			ears(Rz(16 * pulse(t, 0.3, 0.05)) @ Rx(-8 * pulse(t, 0.3, 0.05)), Rz(-16 * pulse(t, 0.7, 0.05)) @ Rx(-8 * pulse(t, 0.7, 0.05)))
			tail(Rz(5 * s(1)), Rz(8 * s(1, -0.12)), Rz(12 * s(1, -0.24)), Rz(20 * s(2, -0.2)) @ Rx(-10 * s(1)))
		elif clip == "Graze":
			# Elbows out, shoulder blades up, rump high: lapping, with a quick look round now and then.
			lap = s(12)
			b["Hips"] = (Rx(-9), v(0, 0.05, -0.12))
			b["Spine"] = (Rx(-9 + 0.5 * s(3)), None)
			b["Chest"] = (Rx(-6 + 0.5 * s(3)), v(0, 0, -0.4))
			b["Neck"] = (Rz(8 * s(1)) @ Rx(-49.5 + 1.5 * s(2)), v(0, 0.04, -0.08))
			b["Head"] = (Rz(6 * s(1, 0.12)) @ Rx(30 + 2 * lap), None)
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
			b["Neck"] = (Rz(20 * s(1, 0.35)) @ Rx(-32 + 9 * s(2, 0.3)), None)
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
			b["Neck"] = (Rz(5 * s(1, -0.07)) @ Rx(-41 + 2 * s(2) + 2 * s(10, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(21 + 2.5 * s(10, -0.2)), None)
			b["Jaw"] = (Rx(-18 - 5 * s(10, -0.1)), None)
			ears(Rx(18 + 2 * br) @ Ry(-12), Rx(18 + 2 * br) @ Ry(12))
			tail(Rx(14 + 2 * sway), Rx(6), Rz(5 * sway) @ Rx(-6), Rz(8 * s(1, -0.1)) @ Rx(-20))
		return b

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


if __name__ == "__main__":
	main(Cheetah)
