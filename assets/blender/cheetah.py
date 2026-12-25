"""Farmerville cheetah generator (Blender 5.x, run as a Python module). Pipeline: zone6_common.py, zone9_common.py.

    /tmp/bvenv/bin/python assets/blender/cheetah.py --preview     # options in zone6_common.py

Traced from a side photo of a walking cheetah: trunk, neck and legs are lofts of oval cross-sections (TRUNK, NECK_ROWS,
FORELEG, HINDLEG; sd_loft). A long lean trunk with a narrow chest and a level back, a short thick neck, upright slim legs,
a round high head with a very short deep muzzle, amber eyes and black tear lines, a thick ringed tail that hangs almost to
the ground. About 3.0 studs at the withers, 3.8 to the ear tips, 6.6 long with the tail.

The coat is painted as thousands of small overlapping locks (locks) lying along hair_flow. On top of it stand real locks of
hair (fur_tufts.py; tuft_sites): short on the body, longer where fur_zones says so. White shows beside the iris at all times.

The leg bones and the gaits come from cat_legs.py (extra bones: LegB*_Hock, LegF*_Shoulder), the flesh from leg_parts here.
Clips (24 fps): Idle 72 (alert scanning, the first second straight ahead: the squint plays over it), Walk 27 (long,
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
from PIL import Image
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import zone6_common as Z  # noqa: E402
from big_cat import TAIL_S, BigCat  # noqa: E402
from fur_locks import cull  # noqa: E402
from fur_tufts import grow  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, main, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

LEG_X, FRONT, BACK = (cat_legs.CHEETAH[n] for n in ("x", "front", "back"))
FACE = np.array([0, 2.02, 3.33])  # the middle of the skull: everything on the head is measured from here
TEAR = [(25, -0.01), (27, -0.06), (32, -0.13), (38, -0.195), (43, -0.245), (44, -0.28)]  # the tear line below the eye: degrees round the head from its nose, height
TEAR_WIDTH = (0.007, 0.008, 0.013, 0.017)  # a thin line at the eye, a broad one where it meets the mouth
EAR = np.array([0.3, -0.14, 0.215])  # the middle of the right ear, from FACE
CORNER = 0.27  # how far in front of FACE the mouth starts
MOUTH, TONGUE, FANG = 4, 5, 6  # vertex kinds, after zone6_common's

COMMON = dict(coat=rgb(232, 176, 108), back=rgb(210, 146, 78), pale=rgb(246, 235, 214), mark=rgb(42, 32, 29), tear=rgb(30, 23, 22),
	nose=rgb(44, 33, 33), mouth=rgb(48, 34, 32), ear=rgb(50, 38, 34), inner=rgb(222, 200, 172), mantle=rgb(222, 190, 142),
	tip=rgb(248, 242, 228), iris=rgb(206, 132, 40), lid=rgb(222, 176, 118))

MAW = rgb(38, 17, 20), rgb(98, 44, 46), rgb(204, 116, 112), rgb(240, 230, 206)  # throat, gums, tongue, fangs


# The body as cross-sections, traced from a photo: along its axis, the two edges in the side view, half the width, and how
# much narrower the lower edge is. Trunk: along y, belly and back. Neck: along its axis, throat and nape.
TRUNK = [(-1.66, 2.12, 2.42, 0.1, 0), (-1.5, 1.98, 2.7, 0.21, 0), (-1.25, 1.9, 2.88, 0.27, 0), (-0.95, 1.88, 2.94, 0.295, 0), (-0.55, 1.85, 2.92, 0.29, 0.1),
	(-0.1, 1.74, 2.88, 0.31, 0.2), (0.35, 1.62, 2.88, 0.33, 0.3), (0.75, 1.55, 2.94, 0.33, 0.35), (1.05, 1.56, 2.92, 0.315, 0.35), (1.35, 1.66, 2.8, 0.27, 0.3),
	(1.52, 1.82, 2.6, 0.2, 0.2), (1.62, 1.95, 2.42, 0.12, 0)]
NECK_A, NECK_B = np.array([1.1, 2.35]), np.array([1.8, 3.22])
NECK_ROWS = [(-0.42, -0.5, -0.1, 0.1, 0), (-0.28, -0.53, 0.1, 0.17, 0), (-0.1, -0.58, 0.35, 0.215, 0), (0.1, -0.6, 0.52, 0.24, 0), (0.35, -0.59, 0.5, 0.25, 0.1), (0.6, -0.48, 0.43, 0.235, 0.1), (0.85, -0.37, 0.375, 0.225, 0.1), (1.1, -0.28, 0.32, 0.21, 0), (1.25, -0.2, 0.2, 0.15, 0)]
# Legs, along z: the hind and the front edge, half the width, and how far out the middle is.
FORELEG = [(0.1, 1.05, 1.27, 0.09, 0.24), (0.34, 1.0, 1.25, 0.098, 0.24), (0.6, 0.98, 1.23, 0.088, 0.24), (0.9, 0.94, 1.23, 0.1, 0.24), (1.25, 0.88, 1.24, 0.118, 0.235),
	(1.55, 0.86, 1.32, 0.135, 0.23), (1.85, 0.86, 1.52, 0.162, 0.225), (2.15, 0.83, 1.6, 0.165, 0.215), (2.5, 0.72, 1.44, 0.135, 0.195), (2.8, 0.75, 1.1, 0.08, 0.13)]
HINDLEG = [(0.1, -1.67, -1.46, 0.085, 0.24), (0.3, -1.73, -1.52, 0.076, 0.24), (0.57, -1.8, -1.55, 0.077, 0.24), (0.78, -1.86, -1.52, 0.088, 0.24), (0.98, -1.8, -1.4, 0.094, 0.24),
	(1.22, -1.75, -1.17, 0.118, 0.235), (1.5, -1.78, -0.99, 0.155, 0.225), (1.8, -1.8, -0.95, 0.18, 0.215), (2.15, -1.78, -0.96, 0.18, 0.2), (2.5, -1.64, -1.0, 0.13, 0.18), (2.75, -1.45, -1.1, 0.08, 0.14)]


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


def torso_w(P):
	"""The trunk bends round its own joints: pelvis to loin at y -0.45, loin to ribs at 0.4."""
	wh, wc = smoothstep(0.0, -0.95, P[:, 1]), smoothstep(-0.05, 0.9, P[:, 1])
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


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
	TEX_RES, MAX_TRIS = 1024, 8500
	EYE_UV, LID_SEGS = (3.0, 1.2), 14
	TRIS = 3000
	LO, HI = (-0.75, -4.6, -0.05), (0.75, 2.85, 4.1)
	SIZE = ((0.7, 1.2), (6.3, 7.4), (3.6, 3.95))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.23, -0.15, 0.2, 0.4
	SNOUT_Y, SNOUT_MAX = 2.36, 0.35
	EYE = dict(r=0.063, sink=0.8, origin=(0.045, 2.0, 3.412), aim=(0.3, 0.95, 0.0), gaze=(0.26, 0.96, 0.0))
	SLANT = 17  # degrees the inner corner of the eye sits lower
	LID = dict(open=20, low=-38, close=13, low_close=18, angry=12)  # the squint leaves the middle of the pupil in view
	WIDE = 1.1
	NECK = dict(at=(0, 1.55, 2.92), axis=(0, 0.627, 0.779), reach=1.2)
	HEAD_LOOK = (0, -0.1, -0.08, 1.15)
	COATS = {
		"Golden": COMMON,
		"King": dict(COMMON, coat=rgb(228, 190, 130), back=rgb(214, 171, 107), mark=rgb(38, 29, 28), mantle=rgb(150, 122, 92), iris=rgb(188, 116, 40), lid=rgb(238, 198, 136)),
		"White": dict(COMMON, coat=rgb(218, 201, 172), back=rgb(196, 173, 138), pale=rgb(248, 242, 230), mark=rgb(98, 76, 60), tear=rgb(66, 50, 44),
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

	def eye_mesh(self, e):
		"""The lids' thin lips all face the opening of the eye: the pipeline leaves some of them turned away, which shows close up."""
		V, F, kind = super().eye_mesh(e)
		c, f, u = e["c"], e["f"], e["u"]
		for i, q in enumerate(F):
			k = kind[q[0]]
			A = np.array([V[j] for j in q])
			R = _len(A - c) / e["r"]
			if k != Z.EYE and R.min() < 1.01 and R.max() > 1.03:
				a = math.radians(self.LID["open" if k == Z.LID_UP else "low"])
				way = (math.sin(a) * f - math.cos(a) * u) * (1 if k == Z.LID_UP else -1)
				if np.cross(A[2] - A[0], A[3] - A[1]) @ way < 0:
					F[i] = q[::-1]
		return V, F, kind

	# -- mouth --
	def mouth_z(self, ax, y):
		"""Height of the mouth line from FACE: a shallow bow under the nose, then down to the corners: a grim mouth, no smile."""
		return -0.262 - 0.026 * smoothstep(0.0, 0.1, ax) - 0.02 * smoothstep(0.45, 0.27, y)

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
		self.refine(bm, kind, lambda co: co.y > FACE[1] - 0.4 and co.z > FACE[2] - 0.33, 0.088)  # a round skull needs more points than the back
		self.refine(bm, kind, lambda co: co.y > FACE[1] + 0.12 and co.z < FACE[2] - 0.2, 0.066)  # and so do muzzle and chin
		self.refine(bm, kind, lambda co: 0.9 < co.y < 1.3 and 0.28 < co.z < 0.52, 0.09)  # the wrists fold sharply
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
					deep = dz * float(smoothstep(CORNER, CORNER + 0.12, v.co.y - FACE[1]))  # no deeper than the lips at the corners
					w = bm.verts.new((v.co.x * k, O.y + (v.co.y - O.y) * k, v.co.z + sign * deep))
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
		at = np.array([v.co[:] for v in ob.data.vertices])
		ob.data.vertices.foreach_set("co", self.root_at.astype(np.float32).ravel())  # a tuft moves with the skin it is rooted in
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		ob.data.vertices.foreach_set("co", at.astype(np.float32).ravel())
		ob.data.update()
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
		return out, np.interp(S, [0, 0.12, 0.5, 0.85, 0.94, 1], [0.15, 0.118, 0.112, 0.122, 0.12, 0.07]), S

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
		add("skull", ell(at(0, -0.07, 0.03), (0.315, 0.375, 0.32)), 0.16, head_w, "head")
		add("dome", ell(at(0, 0.09, 0.13), (0.235, 0.245, 0.215)), 0.1, head_w, "head")
		add("bridge", cone(at(0, 0.22, 0.09), at(0, 0.385, -0.11), 0.125, 0.105), 0.08, head_w, "head")
		add("snout", cone(at(0, 0.12, -0.17), at(0, 0.3, -0.225), 0.195, 0.152), 0.08, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell(at(sx * 0.215, 0.05, -0.03), (0.128, 0.2, 0.16)), 0.08, head_w, "head")
			add("jowl" + s, cone(at(sx * 0.135, -0.03, -0.21), at(sx * 0.065, 0.25, -0.305), 0.12, 0.08), 0.08, head_w, "head")
			add("brow" + s, cone(at(sx * 0.07, 0.315, 0.12), at(sx * 0.22, 0.17, 0.168), 0.042, 0.045), 0.055, const_w(Head=1), "head")
			add("pad" + s, ell(at(sx * 0.074, 0.365, -0.203), (0.1, 0.112, 0.092)), 0.05, head_w, "muzzle")
		add("nose", ell(at(0, 0.474, -0.118), (0.082, 0.041, 0.053), rot_x(-15)), 0.025, const_w(Head=1), "nose")
		add("chin", ell(at(0, 0.345, -0.332), (0.085, 0.09, 0.062)), 0.05, head_w, "muzzle")
		for s, sx in SIDES.items():  # small, round, set low and wide
			a, b = at(sx * (EAR[0] - 0.08), EAR[1], EAR[2] - 0.09), at(sx * (EAR[0] + 0.05), EAR[1] - 0.03, EAR[2] + 0.09)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s)
			turn = rot_z(-sx * 24) @ rot_y(sx * 56)
			c, h = at(*(EAR * (sx, 1, 1))), at(*((EAR + (0.03, 0.062, 0.008)) * (sx, 1, 1)))
			add("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, (0.092, 0.05, 0.122), t), -sd_ellipsoid(P, h, (0.066, 0.05, 0.092), t)))(c, h, turn),
				0.07, w, "ear")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.tail_s(P)
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = smoothstep(0.26, 0.02, s)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}

		def tail_d(P):  # flat like a rudder towards the tip
			flat = 1 + 0.55 * smoothstep(-2.5, -3.9, P[:, 1])
			return sd_polyline(P * np.stack([flat, np.ones(len(P)), np.ones(len(P))], 1), pts, rad)[0]
		add("tail", tail_d, 0.16, tail_w, "tail")
		self.leg_parts(add)
		for p in out:
			if p.name.startswith("limbF"):
				p.tau = 0.07  # the armpit shares a wide fold of skin, or it stretches when the elbow bends
		return out

	def leg_w(self, key):
		"""cat_legs.py's weights, but the skin under the breastbone stays with the chest and the haunch turns over a longer way."""
		f, trunk = super().leg_w(key), "Chest" if key[0] == "F" else "Hips"
		up, lo = f"Leg{key}_Upper", f"Leg{key}_Lower"
		hip, knee, hock = (np.array(self.CAT["back"][n]) for n in ("top", "knee", "joint"))
		down = unit(unit(knee - hip) + unit(hock - knee))

		def g(P):
			w = f(P)
			if trunk == "Chest":
				keep = smoothstep(0.02, 0.11, np.abs(P[:, 0])) + smoothstep(1.55, 1.3, P[:, 2])
			else:
				keep = smoothstep(2.95, 2.0, P[:, 2] - 0.15 * (P[:, 1] + 1.3))
				# Behind the knee the skin turns over a longer way: the ham is far from the joint.
				r = 0.2 + 0.75 * np.clip(knee[0] - 0.1 - P[:, 1], 0, 0.6)
				past = smoothstep(-r, r, (P[:, 1:] - knee) @ down)
				both = w[up] + w[lo]
				w = dict(w, **{up: both * (1 - past), lo: both * past})
			keep = np.clip(keep, 0, 1)
			w = {b: v * keep for b, v in w.items() if b != trunk}
			w[trunk] = 1 - sum(w.values())
			return w
		return g

	def leg_parts(self, add):
		"""The legs' flesh, drawn as cross-sections too: slim forelegs, and hind legs with one long flat thigh."""
		C = self.CAT
		for s, sx in SIDES.items():
			for fb, rows, L, paw, k, cut in (("F", FORELEG, C["front"], C["front_paw"], 0.09, 1.75), ("B", HINDLEG, C["back"], C["back_paw"], 0.16, 1.95)):
				w = self.leg_w(fb + s)
				leg = (lambda rows, sx: lambda P: sd_loft(P[:, 2], P[:, 1], P[:, 0] * sx, rows))(rows, sx)
				add("limb" + fb + s, leg, k, w, "limb")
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
	def trunk_level(self, P):
		"""How high up the trunk a point is: 0 at the belly line, 1 at the back."""
		k = np.array(TRUNK)
		lo, hi = (np.interp(P[:, 1], k[:, 0], k[:, i]) for i in (1, 2))
		return (P[:, 2] - lo) / (hi - lo)

	def on_limb(self, P):
		"""1 on the shoulders, haunches and legs, 0 on the trunk, soft between."""
		limb = np.min([p.sdf(P) for p in self.PARTS if p.region == "limb"], 0)
		return smoothstep(-0.03, 0.05, self.PARTS[0].sdf(P) - limb)

	def hair_flow(self, P, N, region=None):
		"""Which way the hair lies on the skin (unit vectors): from the nose back over the head and down the neck, back
		along the trunk and a little down the flanks, down the legs, along the tail. Shared by the paint and the tufts."""
		region = self.regions(P) if region is None else region
		x, y, z = P.T
		flow = np.stack([0 * x, -np.ones(len(P)), -0.3 - 0.35 * smoothstep(0.75, 0.2, self.trunk_level(P))], 1)
		neck = smoothstep(1.0, 1.5, y)[:, None]
		flow = flow * (1 - neck) + neck * np.stack([0 * x, -0.75 + 0.6 * smoothstep(0.5, -0.5, -N[:, 1]), -np.ones(len(P))], 1)
		leg = np.isin(region, ["leg", "paw"])
		flow[leg] = np.array([0, -0.2, -1])
		foot = leg & (z < 0.2)
		flow[foot] = np.array([0, 1, -0.3])
		tail = region == "tail"
		if tail.any():
			pts, rad, _ = self.tail()
			_, seg, _ = sd_polyline(P[tail], pts, rad)
			flow[tail] = (pts[1:] - pts[:-1])[np.minimum(seg, len(pts) - 2)] * 5
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		q = P - FACE
		away = q - np.array([0, 0.5, -0.1])
		away[:, 2] -= 0.9 * smoothstep(0.1, -0.3, q[:, 2]) * smoothstep(0.3, 0.0, q[:, 1])
		flow[head] = away[head]
		flow = flow - np.sum(flow * N, 1)[:, None] * N
		return flow / np.maximum(_len(flow), 1e-6)[:, None]

	def fur_zones(self, P, N):
		"""zone name -> how much each skin point belongs to it (0..1); a zone's tufts are in TUFT."""
		region = self.regions(P)
		x, y, z = P.T
		ax, nz, level = np.abs(x), N[:, 2], self.trunk_level(P)
		q = P - FACE
		trunk, tail, head = np.isin(region, ["torso", "limb"]), region == "tail", region == "head"
		zones = dict(
			mantle=trunk * smoothstep(0.2, 0.1, ax) * smoothstep(0.0, 0.4, nz - 0.6 * N[:, 1]) * smoothstep(0.2, 0.6, y) * (z > 2.6),
			chest=trunk * smoothstep(0.22, 0.12, ax) * smoothstep(0.2, 0.6, N[:, 1] - 0.3 * nz) * (y > 1.2) * (z < 3.0),
			belly=(region == "torso") * smoothstep(-0.35, -0.7, nz) * smoothstep(0.35, 0.15, level) * (y > -1.0) * (y < 0.85) * (ax < 0.2),
			tail=tail * smoothstep(0.8, 0.95, np.where(tail, self.tail_s(P), 0)),
			cheek=head * smoothstep(0.1, -0.05, q[:, 1]) * smoothstep(0.05, -0.1, q[:, 2]) * smoothstep(0.2, 0.28, ax),
			haunch=np.isin(region, ["leg", "limb"]) * smoothstep(-1.55, -1.7, y) * (z > 0.9))
		zones["body"] = np.clip(1 - sum(zones.values()), 0, 1) * ~np.isin(region, ["nose", "muzzle", "paw", "ear"])
		return zones

	def locks(self, P, N, region, flow):
		"""The coat as thousands of small pointed locks lying over each other like shingles, each dark at its root and light at
		its tip. Returns how light each point is (-1..1) and how far along its lock it lies (studs)."""
		rng = np.random.default_rng(3)
		head, muzzle, leg = region == "head", np.isin(region, ["muzzle", "nose", "ear"]), np.isin(region, ["leg", "paw"])
		long = np.where(head, 0.045, np.where(muzzle, 0.028, np.where(leg, 0.052, np.where(region == "tail", 0.075, 0.07))))
		zones = self.fur_zones(P, N)
		long = long + 0.07 * zones["mantle"] + 0.05 * np.maximum(zones["belly"], zones["chest"]) + 0.02 * zones["cheek"]
		light, along = np.full(len(P), -0.5), np.zeros(len(P))
		size = np.digitize(long, [0.035, 0.05, 0.062, 0.085, 0.115])
		roots = []
		for i in range(6):  # one root in every little cell of the skin, wherever its random texel is
			at = np.nonzero(size == i)[0]
			if len(at):
				g = (0.013, 0.0175, 0.021, 0.026, 0.032, 0.038)[i]
				at = rng.permutation(at)
				_, first = np.unique(np.floor(P[at] / g).astype(int), axis=0, return_index=True)
				roots.append(at[first])
		roots = np.concatenate(roots)
		C, F, L = P[roots], flow[roots], long[roots] * rng.uniform(0.75, 1.3, len(roots))
		tone = rng.uniform(-0.45, 0.45, len(roots))
		tree = cKDTree(C)
		for a in range(0, len(P), 40000):
			b = slice(a, a + 40000)
			_, k = tree.query(P[b] - flow[b] * long[b, None] * 0.5, k=14)
			v = P[b][:, None] - C[k]
			t = np.einsum("ijk,ijk->ij", v, F[k]) / L[k]
			side = _len(v - (t * L[k])[..., None] * F[k]) / (0.17 * L[k] * np.sqrt(np.clip(1 - t, 0.001, 1)) * np.clip(0.4 + 3 * t, 0.01, 1))
			on = np.where((t > 0) & (t < 1) & (side < 1), t, -1)  # the hair rooted furthest ahead lies on top
			j = on.argmax(1)
			i = np.arange(len(j))
			top = on[i, j]
			light[b] = np.where(top >= 0, 1.7 * top - 0.8 - 0.55 * side[i, j] ** 2 + tone[k[i, j]], light[b])
			along[b] = np.where(top >= 0, top * L[k[i, j]], 0)
		return np.clip(light, -1, 1), along

	def coat_detail(self, P, N, region):
		"""(strands -1..1, clumps -1..1, crease shading 0..1, hair direction, distance along the lock), the same for every
		colour. The hair is fine on the face and long and rough on the mantle."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			flow = self.hair_flow(P, N, region)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			hair = lambda w, l: Z.fur_strands(P, N, flow, w, l)
			fine, long = hair(0.011, 0.065), hair(0.02, 0.13)
			strand = np.where(face, 0.65 * fine + 0.35 * hair(0.02, 0.1), 0.5 * hair(0.014, 0.08) + 0.5 * long)
			lock, along = self.locks(P, N, region, flow)
			strand = np.clip(0.7 * lock + 0.45 * strand, -1, 1)
			tuft = np.where(face, hair(0.03, 0.08), hair(0.045, 0.13))
			cache[len(P)] = strand, tuft, self.occlusion(P, N, (0.04, 0.1, 0.24)), flow, along
		return cache[len(P)]

	def spots(self, P, N, region, king):
		"""How dark each point is (0..1). Solid roundish spots at uneven distances: small and dense on the neck, the back and
		the lower legs, biggest on the haunch, tiny on the head. Their edges break up into hairs. The king's are big and
		run together into blotches."""
		if king in self.dots:
			return self.dots[king]
		strand, tuft, _, flow, along = self.coat_detail(P, N, region)
		x, y, z = P.T
		ax = np.abs(x)
		head, tail = region == "head", region == "tail"
		s = np.where(tail, self.tail_s(P), 0)
		leg = np.isin(region, ["leg", "paw"])
		q = P - FACE
		face = head & (q[:, 1] > -0.32)
		level = np.where(leg | tail | head, 1, np.maximum(self.trunk_level(P), 0.62 * self.on_limb(P)))
		low = smoothstep(1.7, 0.9, z) * ~tail * ~head
		fore = smoothstep(0.7, 1.3, y)
		haunch = smoothstep(-0.7, -1.2, y) * smoothstep(1.0, 1.4, z) * smoothstep(2.7, 2.3, z)
		gap = 0.158 - 0.012 * smoothstep(0.7, 1.0, level) - 0.03 * fore + 0.032 * haunch - 0.038 * low - 0.025 * smoothstep(0.5, 0.2, z)
		if king:
			gap = (0.3 - 0.11 * fore) * (1 - low) + 0.15 * low
		gap = np.where(tail, 0.14, np.where(face, 0.066 - 0.012 * smoothstep(0.1, 0.25, q[:, 2]) + 0.012 * smoothstep(0.1, -0.1, q[:, 1]), np.where(head, 0.095, gap)))
		ok = ~np.isin(region, ["muzzle", "nose", "ear"]) & ~(tail & (s > 0.5)) & (z > 0.1)
		ok &= ~face | (q[:, 2] > 0.17) & (q[:, 1] < 0.32) | (ax > 0.2) & (q[:, 1] < 0.2) & (q[:, 2] > -0.27)  # crown and cheeks
		ok &= ~((level < 0.13) & (region == "torso") & (y < 1.1))  # clean belly
		ok &= ~((leg | (region == "limb")) & (N[:, 0] * np.sign(x) < np.where((z > 1.2) & (y > 0), -0.25, -0.7)))  # and inner legs
		ok &= ~((ax < np.where(region == "torso", 0.3, 0.2)) & (z < 1.8) & (z > 1.4) & (y > 0.7))  # and between the elbows
		ok &= ~((y > 1.1) & (ax < 0.12) & (N[:, 2] < 0.1) & ~leg & ~head)  # and throat
		if king:
			ok &= ~((ax < 0.27) & (N[:, 2] > 0.4) & (y < 1.4) & ~tail & ~head)  # the stripes go here
		for e in self.eyes.values():
			ok &= _len(P - e["c"] - np.array([0, 0, 0.03])) > 0.13
		rng = random.Random(5)
		where = np.nonzero(ok)[0]
		big_area = where[~face[where]]
		pick = rng.sample(list(big_area), min(22000, len(big_area))) + rng.sample(list(where[face[where]]), min(4000, int(face[where].sum())))
		A, R, L = [], [], []
		Ca, Ga = np.zeros((6000, 3)), np.zeros(6000)
		m = 0
		for i in pick:
			g = gap[i] * rng.choice((0.8, 0.92, 1.0, 1.08, 1.18))
			if m and (_len(Ca[:m] - P[i]) < 0.5 * (Ga[:m] + g) * 0.96).any():
				continue
			Ca[m], Ga[m] = P[i], g
			m += 1
			turn = math.radians(rng.gauss(0, 38))  # ovals mostly lie along the hair
			a = math.cos(turn) * flow[i] + math.sin(turn) * np.cross(N[i], flow[i])
			A.append(a / max(np.linalg.norm(a), 1e-6))
			R.append(g * rng.uniform(0.27, 0.35) * (1.12 if king and g > 0.2 else 1))
			L.append(rng.uniform(1.0, 1.3) * (1.35 if king and g > 0.2 else 1))
		C, A, R, L = Ca[:m], np.array(A), np.array(R), np.array(L)
		amp = (gap * (0.3 if king else 0.11))[:, None]
		# No two outlines match, and the hairs carry the dark colour over the edge and the pale one in.
		W = P + (np.stack([Z.noise3(P * (7 if king else 15) + o) for o in (0, 17, 41)], 1) - 0.5) * amp * 1.5
		W = W + flow * (np.where(face, 0.005, 0.01) * tuft - 0.24 * along)[:, None]  # a lock takes the colour near its root
		dark = np.zeros(len(P))
		for a in range(0, len(P), 8000):
			v = W[a:a + 8000][:, None] - C[None]
			along = np.einsum("ijk,jk->ij", v, A)
			d2 = np.maximum((v * v).sum(2) - along ** 2, 0) * L + along ** 2 / L
			if king:  # neighbours melt together
				f = np.exp(-1.5 * (d2 / R ** 2 - 1)).sum(1)
				dark[a:a + 8000] = smoothstep(0.55, 0.9, f)
			else:
				dark[a:a + 8000] = smoothstep(0.16, -0.16, (np.sqrt(d2) / R).min(1) - 1)
		if king:  # three thick stripes from the withers to the tail
			on = np.isin(region, ["torso", "limb", "leg"]) * smoothstep(1.35, 1.2, y) * smoothstep(0.1, 0.3, N[:, 2]) * (z > 2.4)
			wob = Z.noise3(P * 4) - 0.5
			rough = 0.012 * strand
			mid = smoothstep(0.012, -0.012, ax + rough - (0.05 + 0.035 * wob))
			at = 0.165 + 0.05 * wob - 0.05 * smoothstep(-1.0, -1.5, y)
			side = smoothstep(0.012, -0.012, np.abs(ax - at) + rough - (0.036 + 0.03 * (Z.noise3(P * 5 + 9) - 0.5)))
			dark = np.maximum(dark, on * np.maximum(mid, side))
			dark = np.maximum(dark, tail * (s < 0.45) * smoothstep(0.012, -0.012, ax + rough - 0.045 - 0.04 * wob) * (N[:, 2] > 0))
		else:  # faded where the pale belly begins
			dark *= 1 - 0.55 * smoothstep(0.36, 0.14, level) * (region == "torso") * (y < 1.2)
		# Tail: rings that grow towards the white tip, ragged with hair.
		rag = 0.014 * (Z.noise3(P * 9) - 0.5) + 0.008 * strand
		for c, h in ((0.52, 0.013), (0.6, 0.017), (0.68, 0.021), (0.765, 0.025), (0.86, 0.031)):
			dark = np.maximum(dark, tail * smoothstep(0.005, -0.005, np.abs(s + rag - c) - h * (1.2 if king else 1)))
		self.dots[king] = dark
		return dark

	def unwrap(self, ob):
		"""The inside of the mouth takes no more room on the texture than the skin."""
		kind = self.kind
		self.kind = np.where(kind >= MOUTH, Z.BODY, kind)
		super().unwrap(ob)
		self.kind = kind

	# -- tufts --
	TUFTS = 860
	TUFT = dict(mantle=(0.17, 1.0), chest=(0.14, 0.8), belly=(0.15, 0.9), tail=(0.22, 1.0), cheek=(0.09, 0.9), haunch=(0.12, 0.8), body=(0.09, 0.15))  # zone -> length, chance

	def tuft_sites(self, P, N):
		"""Where locks of hair stand off the skin, how long they are and how they lie. Short and few on the body, so that the
		cheetah stays slim; longer on nape, breast, belly, cheeks, the backs of the thighs and the end of the tail."""
		region = self.regions(P)
		x, y, z = P.T
		q = P - FACE
		zones = self.fur_zones(P, N)
		long, chance = (sum(w * self.TUFT[n][i] for n, w in zones.items()) for i in (0, 1))
		on = lambda *r: np.isin(region, r)
		tail, head = on("tail"), on("head", "muzzle", "nose")
		chance = np.maximum(chance, 0.55 * on("torso", "limb") * smoothstep(0.5, 0.85, N[:, 2]))  # the line of the back
		flow = self.hair_flow(P, N, region)
		ahead = self.tail_s(P) > 0.985
		chance = np.where(tail, np.where(ahead, 0, np.maximum(chance, 0.4)), 0.8 * chance)  # none on the very end: they would stand out sideways
		chance = np.where(head & (q[:, 1] < 0.05) & (q[:, 2] > 0.1), 0.6, chance)  # the crown
		chance *= np.where(on("leg", "limb"), smoothstep(0.6, 1.0, z), 1)  # the feet stay clean: the gaits read the soles
		chance = np.where(head & (q[:, 1] > 0.08) | on("ear", "paw", "muzzle", "nose"), 0, chance)
		long = np.where(head & (zones["cheek"] < 0.3), 0.065, long)
		_, near = cKDTree(self.skin_at).query(P)
		chance = np.where(tail, chance, chance * (1 - 0.9 * self.dots[False][near]))  # no lock stands in a spot: it would look like a thorn
		legs = np.min([p.sdf(P) for p in self.PARTS if p.region == "limb"], 0)
		chance = np.where(on("torso") & (legs < 0.1) & (z < 2.1), 0, chance)  # the legs would swing through them
		ears = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		chance = np.where(ears < 0.05, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 3 * e["r"], 0, chance)
		return chance, long, flow

	def make_material(self, path):
		"""The tufts grow once the texture is painted: they take their colour from it."""
		me, self.root_at = grow(self.ob.data, self.kind == Z.BODY, self.TUFTS, self.tuft_sites, width=0.27, lift=0.22, gap=0.36, stray=0.12, soft=0.8, blade=True)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		self.lip = np.concatenate([self.lip, np.zeros(more, int)])
		return super().make_material(path)

	def load(self, path, loc, yaw):
		"""For the pictures: the hair is seen from outside only, as in the game."""
		had = set(bpy.data.materials)
		out = super().load(path, loc, yaw)
		for m in set(bpy.data.materials) - had:
			cull(m)
		return out

	def make_texture(self, raster, variant, folder):
		"""Saved with 256 colours: all that hair makes a full-colour PNG too big."""
		path = super().make_texture(raster, variant, folder)
		Image.open(path).convert("RGB").quantize(256, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
		return path

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.in_mouth = kind[kind != Z.EYE]
		self.on_lid = np.isin(self.in_mouth, [Z.LID_UP, Z.LID_LOW])  # lids have a flat colour of their own, so the squint reads
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		strand, tuft, crease, _, _ = self.coat_detail(P, N, region)
		C, lid, self.skin_at = self.COATS[variant], self.on_lid, P
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		q = P - FACE
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		tail, skull = region == "tail", region == "head"
		torso = np.isin(region, ["torso", "limb"])
		tail_s = np.where(tail, self.tail_s(P), 0)
		hair = 0.8 * strand + 0.25 * tuft  # carries every border over in strokes
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		on = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((q - np.array(c)) / np.array(r)) + 0.12 * hair)
		level = np.maximum(self.trunk_level(P), 0.62 * self.on_limb(P)) + 0.07 * hair
		col = np.tile(C["coat"], (len(P), 1))
		# Richest along the back, paler down the flanks.
		col = mix(col, C["back"], 0.85 * smoothstep(0.55, 1.0, level) * torso)
		col = mix(col, C["pale"], 0.35 * smoothstep(0.6, 0.25, level) * torso)
		col = mix(col, C["pale"], 0.3 * is_leg * smoothstep(1.6, 0.6, z))
		col = mix(col, C["back"], 0.65 * skull * smoothstep(0.08, 0.26, q[:, 2] + 0.03 * hair))
		col = mix(col, C["back"], 0.5 * head * smoothstep(0.1, 0.05, ax + 0.015 * hair) * smoothstep(0.2, 0.32, q[:, 1]) * smoothstep(-0.12, -0.02, q[:, 2]))
		# White belly, breast, throat, inner legs and lower face.
		pale = smoothstep(0.32, 0.1, level) * torso * (y < 1.3)
		pale = np.maximum(pale, 0.85 * smoothstep(0.24, 0.17, ax) * (torso | is_leg) * (z > 1.4) * (z < 1.95) * (y > 0.5) * (y < 1.3))  # armpits
		front = smoothstep(0.1, 0.55, N[:, 1] - 0.5 * nz + 0.1 * hair) * smoothstep(0.26, 0.12, ax + 0.03 * hair) * smoothstep(1.2, 1.4, y)
		pale = np.maximum(pale, 0.95 * front * (torso | is_leg))
		pale = np.maximum(pale, 0.7 * (is_leg | (region == "limb") & (z < 2.1)) * smoothstep(0.2, 0.8, -N[:, 0] * np.sign(x) + 0.15 * hair))
		pale = np.maximum(pale, 0.6 * is_leg * smoothstep(-0.5, -0.85, N[:, 1]) * (y < -1.4) * (z > 1.0))
		pale = np.maximum(pale, 0.55 * tail * smoothstep(0.1, -0.7, nz + 0.2 * hair))
		pale = np.maximum(pale, 0.5 * (region == "paw") * smoothstep(0.3, 0.1, z))
		throat = smoothstep(-0.2, -0.29, q[:, 2] + 0.03 * hair) * smoothstep(0.16, 0.04, ax - 0.55 * (q[:, 1] + 0.3) + 0.03 * hair)
		pale = np.maximum(pale, 0.95 * throat * (head | torso) * (y > 1.6))
		for sx in (-1, 1):
			pale = np.maximum(pale, 0.95 * head * on((sx * 0.09, 0.36, -0.225), (0.15, 0.18, 0.085), 0.25))
			pale = np.maximum(pale, 0.5 * skull * on((sx * 0.17, 0.24, 0.165), (0.07, 0.12, 0.03), 0.5))
			pale = np.maximum(pale, 0.7 * head * on((sx * 0.215, 0.2, -0.08), (0.1, 0.15, 0.1), 0.6))
		col = mix(col, C["pale"], pale)
		# The mantle: longer, smoky, rough hair on the nape and withers.
		zones = self.__dict__.setdefault("_zones", {})
		if len(P) not in zones:
			zones[len(P)] = self.fur_zones(P, N)["mantle"]
		mane = np.clip(zones[len(P)] * (1 + 0.8 * hair), 0, 1)
		col = mix(col, C["mantle"], 0.6 * mane)
		# Hair by hair: some tipped with cream, some darker, in soft clumps.
		grain = np.where(head, 0.85, 1.0) * ~lid
		col = mix(col, C["pale"], np.clip(0.75 * grain * hair, 0, 1))
		col = mix(col, mix(C["back"] * 0.5, C["mantle"] * 0.75, pale), np.clip(-0.52 * grain * hair, 0, 1))
		col = col * (1 + 0.1 * (Z.noise3(P * 2.7) - 0.5) + 0.1 * (Z.noise3(P * 7 + 3) - 0.5))[:, None]
		dark = self.spots(P, N, region, variant == "King")
		col = mix(col, C["mark"], np.clip(dark * (1 - 0.35 * mane * (variant != "King")) * (0.95 - 0.13 * np.clip(hair, 0, 1)), 0, 1))
		col = mix(col, C["tip"], tail * smoothstep(0.905, 0.92, tail_s + 0.012 * hair) * (1 - 0.15 * np.clip(-hair, 0, 1)))
		# Ears: dark backs with a tawny rim, pale hair inside round a dark hollow.
		c = np.stack([ax - EAR[0], q[:, 1] - EAR[1], q[:, 2] - EAR[2]], 1)
		inside = smoothstep(0.0, 0.35, N[:, 1] + 0.35 * N[:, 0] * np.sign(x))
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], np.maximum(smoothstep(0.078, 0.094, _len(c) + 0.008 * hair), smoothstep(-0.02, -0.07, c[:, 2])))
		ec = mix(ec, mix(C["ear"], C["inner"], smoothstep(0.045, 0.085, _len(c) + 0.03 * hair)), 0.95 * inside * smoothstep(0.096, 0.08, _len(c) + 0.01 * hair))
		col = np.where((region == "ear")[:, None], ec * (1 + 0.12 * hair)[:, None], col)
		# Nose, the split under it, the mouth and rows of whisker dots.
		nose = head * smoothstep(1.08, 0.94, np.sqrt((q[:, 0] / (0.09 - 0.72 * np.clip(-0.11 - q[:, 2], 0, 0.1))) ** 2 + ((q[:, 2] + 0.118) / 0.055) ** 2)) * smoothstep(0.41, 0.43, q[:, 1])
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.3, soft(FACE + (sx * 0.044, 0.49, -0.13), (0.021, 0.05, 0.014)) * nose)
		col = mix(col, np.minimum(C["nose"] * 1.9, 1), 0.5 * nose * smoothstep(-0.1, -0.08, q[:, 2]))
		line = smoothstep(0.011, 0.004, ax) * (q[:, 1] > 0.36) * (q[:, 2] < -0.16) * (q[:, 2] > -0.262)
		mz = self.mouth_z(ax, q[:, 1])
		lips = 0.6 * smoothstep(0.38, 0.28, q[:, 1])  # black lips show at the corners
		line = np.maximum(line, smoothstep(0.016, 0.007, np.abs(q[:, 2] - mz) - 0.006 * lips) * smoothstep(CORNER - 0.02, CORNER + 0.01, q[:, 1]))
		col = mix(col, C["mouth"], 0.9 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.03, 0.012), (-0.015, 0.02), (-0.06, 0.026), (0.02, -0.018), (-0.03, -0.014), (-0.075, -0.008)):
				p = self.march(FACE + np.array([sx * 0.06, 0.33 + dy, -0.215 + dz]), (sx, 0.55, 0))
				col = mix(col, C["mouth"], 0.65 * soft(p, (0.0085, 0.0085, 0.0085)) * np.isin(region, ["muzzle", "head"]))
		# The frown: a shadow under the brows, falling towards the nose, and two dark streaks up the forehead between them.
		for sx in (-1, 1):
			flat, ahead = q * (1, 0, 1), skull * smoothstep(0.1, 0.16, q[:, 1])
			d = sd_polyline(flat, np.array([(sx * 0.07, 0, 0.125), (sx * 0.13, 0, 0.158), (sx * 0.215, 0, 0.15)]), np.array([0.009, 0.014, 0.006]))[0]
			col = mix(col, C["back"] * 0.5, 0.6 * ahead * smoothstep(0.02, -0.008, d + 0.008 * hair) * ~lid)
			d = sd_polyline(flat, np.array([(sx * 0.03, 0, 0.12), (sx * 0.036, 0, 0.17), (sx * 0.05, 0, 0.215)]), np.array([0.004, 0.009, 0.004]))[0]
			col = mix(col, C["mark"], 0.7 * ahead * smoothstep(0.01, -0.004, d + 0.01 * hair))
		for e in self.eyes.values():
			# Eye liner, drawn out to a point at both corners.
			c, sx = e["c"], e["sx"]
			v = P - c
			out = e["s"] * sx * np.sign(e["s"][0])
			w = v @ out
			rim = np.sqrt((w / np.where(w > 0, 0.08, 0.07)) ** 2 + (v @ e["u"] / 0.058) ** 2 + (v @ e["f"] / 0.15) ** 2)
			rim = np.maximum(rim, _len(v) / (np.where(w > 0, 1.3, 1.42) * e["r"]))
			col = mix(col, C["tear"], 0.96 * smoothstep(1.07, 0.95, rim) * head * ~lid)
			# The tear line, down beside the nose and round to the corner of the mouth, and a broken line back to the ear.
			i = c - e["r"] * (0.95 * out + 0.35 * e["u"]) - FACE  # the inner corner of the eye
			keys = [(math.degrees(math.atan2(abs(i[0]), i[1] - 0.1)), i[2])] + TEAR
			way = []
			for v in np.linspace(0, len(keys) - 1, 41):
				az, pz = (spline(v, [(i, k[j]) for i, k in enumerate(keys)]) for j in (0, 1))
				az = math.radians(az)
				way.append(self.march(FACE + np.array([0, 0.1, pz]), (sx * math.sin(az), math.cos(az), 0)))
			d = sd_polyline(P, np.array(way), np.interp(np.linspace(0, 1, len(way)), [0, 0.35, 0.7, 1], TEAR_WIDTH))[0]
			col = mix(col, C["tear"], 0.96 * smoothstep(0.006, -0.004, d + 0.003 * hair) * np.isin(region, ["head", "muzzle"]) * ~lid)
			way = [self.march(FACE + np.array([0, 0.0, pz]), (sx * math.sin(math.radians(az)), math.cos(math.radians(az)), 0)) for az, pz in ((43, 0.06), (48, 0.05), (53, 0.034), (57, 0.014))]
			d = sd_polyline(P, np.array(way), np.array([0.011, 0.008, 0.005, 0.001]))[0]
			col = mix(col, C["tear"], 0.9 * smoothstep(0.006, -0.004, d + 0.004 * hair) * skull * ~lid)
			for az, pz, r in ((66, -0.012, 0.014), (76, -0.035, 0.016), (86, -0.06, 0.018), (97, -0.085, 0.016)):
				p = self.march(FACE + np.array([0, 0.0, pz]), (sx * math.sin(math.radians(az)), math.cos(math.radians(az)), 0))
				col = mix(col, C["mark"], 0.9 * smoothstep(1.2, 0.8, _len((P - p) / (r, 1.6 * r, r)) + 0.25 * hair) * skull)
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.012, 0.004, np.abs(ax - LEG_X - i * 0.075)) * smoothstep(g + 0.1, g + 0.15, y) * smoothstep(g + 0.4, g + 0.35, y)
				col = mix(col, col * 0.45, gap * (region == "paw") * (z < 0.18))
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		shade = np.where(lid, 0.05, np.where(region == "ear", 0.2, np.where(head, 0.4, 0.55))) * crease
		out = col * (light * (1 - shade))[:, None]
		# Inside the mouth: dark, with a pink tongue (a groove down the middle) and ivory fangs.
		deep = mix(np.tile(MAW[0], (len(P), 1)), MAW[1], smoothstep(0.12, 0.38, q[:, 1]))
		out = np.where((self.in_mouth == MOUTH)[:, None], deep, out)
		tongue = np.tile(MAW[2], (len(P), 1)) * (1 - 0.25 * smoothstep(0.008, 0.002, ax) - 0.35 * smoothstep(0.28, 0.14, q[:, 1]))[:, None]
		out = np.where((self.in_mouth == TONGUE)[:, None], tongue, out)
		out = np.where((self.in_mouth == FANG)[:, None], MAW[3], out)
		return np.where(lid[:, None], C["lid"], out)

	def eye_look(self, variant):
		"""White shows on both sides of the iris, also between the lids of the hardest squint."""
		return dict(iris=self.COATS[variant]["iris"], pupil=18, ring=38, ball=rgb(250, 247, 240), lid=1.0)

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
			b["Hips"] = (Rx(-9), v(0, -0.12, -0.44))
			b["Spine"] = (Rx(-7 + 0.5 * s(3)), None)
			b["Chest"] = (Rx(-4 + 0.5 * s(3)), v(0, 0, -0.02))
			b["Neck"] = (Rz(8 * s(1)) @ Rx(-70 + 1.5 * s(2)), v(0, 0.04, -0.06))
			b["Head"] = (Rz(6 * s(1, 0.12)) @ Rx(40 + 2 * lap), None)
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
			b["Jaw"] = (Rx(q((0, 0), (5, -5), (9, -18), (14, -20), (20, -18), (26, -8), (31, 0), (33, 0))), None)
			ears(Rx(q((0, 0), (3, -10), (7, 42), (24, 44), (33, 0))))
			puff = q((0, 0), (5, 6), (11, 32), (18, 28), (24, 30), (29, 8), (33, 0))
			idle = q((0, 1), (7, 0), (27, 0), (33, 1))  # the tail leaves from Idle's first frame and ends there
			tail(Rx(-0.7 * puff), Rx(-0.85 * puff) @ Rz(-5.5 * idle), Rx(-0.55 * puff) @ Rz(-12 * idle), Rx(0.3 * puff) @ Rz(-11.8 * idle + q((0, 0), (15, 0), (18, 22), (22, -22), (26, 12), (33, 0))))
		elif clip == "Struggle":
			# Two leaps a loop on the hind legs, the body wrung one way and then the other, front paws swatting.
			hop = max(0.0, s(2, -0.12))
			up = 31 + 9 * s(2, 0.05)
			tw = 13 * s(1)
			b["Hips"] = (Rz(0.8 * tw) @ Ry(6 * s(1, 0.1)) @ Rx(up * 0.7), v(0.1 * s(1, 0.1), -0.1, -0.2 + 0.52 * hop))
			b["Spine"] = (Rz(-1.1 * tw) @ Ry(8 * s(1, 0.1)) @ Rx(up * 0.35 - 12 * hop), None)
			b["Chest"] = (Rz(-tw) @ Ry(9 * s(1, 0.15)) @ Rx(up * 0.1 - 8 * hop), None)
			b["Neck"] = (Rz(20 * s(1, 0.35)) @ Rx(-32 + 9 * s(2, 0.3)), None)
			b["Head"] = (Rz(16 * s(1, 0.25)) @ Ry(-12 * s(1, 0.25)) @ Rx(-6 + 10 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-10 - 5 * s(3)), None)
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
			b["Jaw"] = (Rx(-9 - 3 * s(10, -0.1)), None)
			ears(Rx(18 + 2 * br) @ Ry(-12), Rx(18 + 2 * br) @ Ry(12))
			tail(Rx(-3 + 2 * sway), Rx(3), Rz(5 * sway) @ Rx(-3), Rz(8 * s(1, -0.1)) @ Rx(-8))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		front, side = leg["front"], 1 if leg["ground"].x > 0 else -1
		if clip == "Graze" and front:  # the paws a little apart and one ahead of the other
			return self.stance(P, leg, dy=0.08 if side > 0 else -0.08, dx=0.09 * side)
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
