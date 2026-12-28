"""Farmerville bighorn sheep generator (Blender 5.x, run as a Python module).

    python assets/blender/bighorn_sheep.py --preview     # options in zone6_common.py

An adult ram on the hoofed rig of savannah_hoofed.py, with a body, face, coat and horns of its own. Four coats: Brown,
Desert, Dark, White (like a Dall ram). The horns are drawn by hand (horn, extra): thick at the root, up and back, down
behind the ear and forward beside the jaw, with a few wide growth swells. The mouth is modelled a little open, with teeth
and a tongue, and folded shut for the rest pose (skin). The short dense coat is painted hair with flat blades of real fur
(fur_tufts.py, blade=True), longer on the neck, breast, belly and rump.

Measured on side-on photos of rams, as shares of the shoulder height (3.9 studs): breast to rump 1.0 to 1.03, nose to rump
1.39 to 1.44, belly line 0.44 to 0.49, head 0.36 to 0.37, neck depth behind the cheeks 0.26, knee 0.27, hock 0.37, eye 1.0
to 1.04, top of the horns 1.3; the curl 0.26 long and 0.41 high, 0.12 to 0.14 thick at the root; seen from the front the
horns span three times the width of the face.

Clips (24 fps): Idle 72, Walk 24, Run 14, Graze 96 (cropping and chewing), Startle 33 (rears up a little and butts),
Flee 12, Struggle 24 (tossing the horns, kicking out), Exhausted 72, Squint 48.
Ground speeds in studs per second: Walk 3.0, Run 15, Flee 21.
"""

from __future__ import annotations

import functools
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402  (first: it brings bmesh and mathutils)
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.interpolate import poly_3d_calc  # noqa: E402

import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
from savannah_hoofed import Hoofed, Loft, curve, frame_of, noise, ramp, sd_leaf, step  # noqa: E402
from zone6_common import (BODY, EYE, Rx, Ry, Rz, _len, const_w, fur_strands, laplacian_smooth, surface_nets, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_polyline, sd_roundcone,  # noqa: E402
	smoothstep, spline)
from zone8_common import SIDES, TAU, main  # noqa: E402

HORN, UPPER, LOWER, TONGUE = 4, 5, 6, 7  # vertex kinds after zone6_common's: horn, upper teeth, lower teeth, tongue
CORNER, HINGE = 0.735, 0.36  # along the head: the corner of the mouth, the hinge of the jaw
GAPE = 5.0  # degrees the jaw is open in the model before skin() shuts it


class BighornSheep(Hoofed):
	SPECIES = "BighornSheep"
	VARIANTS = ["Brown", "Desert", "Dark", "White"]
	K = 3.0
	VOXEL = 0.024
	TRIS = 4600
	MAX_TRIS = 9500
	MAX_KB = 3072
	TUFTS = 1500
	FACE = 0.1  # how much finer the face is meshed than the body
	SIZE = ((1.8, 2.6), (5.2, 6.0), (4.6, 5.2))
	LO, HI = (-1.3, -2.7, -0.06), (1.3, 3.55, 5.4)
	HEAD_LOOK = (0, -0.12, -0.02, 2.5)
	CLIPS = dict(Hoofed.CLIPS, Run=14, Flee=12, Startle=33)
	HEAD0, HEAD_ANG, HS = (0.765, 1.47), -47.0, 0.475
	NECK_BASE, POLL = (0.4, 1.08), (0.735, 1.4)
	BACK_Z = 1.14
	FX, BX = 0.128, 0.135
	FRONT = dict(top=(0.33, 1.02), joint=(0.378, 0.375), foot=(0.362, 0.118), ground=0.385, elbow=0.68)
	BACK = dict(top=(-0.5, 1.1), joint=(-0.7, 0.485), foot=(-0.668, 0.118), ground=-0.635, stifle=(-0.505, 0.79))
	HOOF = (0.082, 0.062, 0.05)
	TAIL = ((-0.7, 1.16), (-0.79, 1.11), (-0.822, 1.03), (-0.825, 0.95))
	EAR = dict(at=(0.07, -0.15, 0.165), axis=(1.0, -0.36, 0.0), length=0.175, turn=0.25,
		prof=((-0.16, 0, 0.16, 0.45, 0.7, 0.88, 1), (0.018, 0.024, 0.032, 0.041, 0.036, 0.024, 0.011), (0.016, 0.022, 0.026, 0.027, 0.023, 0.017, 0.01)))
	MOUTH = ((0.6, 0.735, 0.86, 1.03), (-0.245, -0.215, -0.185, -0.17))
	SNOUT_Y, SNOUT_MAX = 3.0, 0.35
	START_AIR = 0.0
	NOD = 0.9
	IRIS = 44
	SPEED = {"Walk": 3.0, "Run": 15.0, "Flee": 21.0}
	GAITS = {
		"Walk": dict(duty=0.64, reach=(0.31, 0.34), heel=(26, 24), lift=(0.1, 0.08), flex=(50, 38), peak=(0.4, 0.46),
			phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.24, reach=(0.32, 0.38), heel=(40, 34), lift=(0.27, 0.17), flex=(105, 66), peak=(0.35, 0.38),
			phase={"BL": 0.0, "BR": 0.09, "FL": 0.36, "FR": 0.46}),
		"Flee": dict(duty=0.2, reach=(0.36, 0.42), heel=(46, 40), lift=(0.29, 0.19), flex=(115, 72), peak=(0.32, 0.36),
			phase={"BL": 0.0, "BR": 0.07, "FL": 0.4, "FR": 0.48}),
	}
	HOCK = {"Walk": 120, "Run": 104, "Flee": 100}  # the least a hock closes in a stride, degrees
	NECK = dict(at=(0, 0.56 * 3, 1.225 * 3), axis=(0, 0.72, 0.69), reach=1.4)
	GRAZE = dict(hips=-1, spine=0, chest=-6, neck=-90, head=42, drop=0.0, feet={"FL": 0.18, "FR": -0.16}, slide=(0.32, -0.36))
	TIRED = dict(neck=-52, head=24)
	KICK = dict(y=0.5, z=0.3)
	LID = dict(Hoofed.LID, open=24, low=-37)
	LID_KIT = dict(cover=0.36, rise=0.24, angry=9, crease=0)
	SQUINT_COVER = (0.3, 0.72)
	GAPES = {}

	def __init__(self, voxel_scale=1.0):
		self.EYE = dict(r=0.094, sink=0.72, origin=(0.06, *(self.eye_at(0.375, -0.06) * self.K)), aim=(1, 0.1, 0.05), gaze=(0.92, 0.37, 0.05))
		super().__init__(voxel_scale)

	# -- mouth --
	def swing(self, P, deg):
		"""P (design units) with the jaw turned by deg about its hinge; + shuts it."""
		h = self.hp(HINGE, -0.22)
		return (P - h) @ rot_x(deg).T + h

	def lips(self, t):
		return np.interp(t, *self.MOUTH)

	def jaw_w(self, P):
		"""The lower jaw: everything under the slit, melting into the cheek behind its corner."""
		t, f, _ = self.head_coords(P)
		e = np.interp(t, (0.5, CORNER - 0.02, CORNER + 0.03), (0.09, 0.05, 0.007))
		low = 0.5 * (np.clip(t - HINGE, 0, 1) * math.tan(math.radians(GAPE))) * (t > CORNER - 0.02)
		w = smoothstep(HINGE + 0.02, CORNER, t) * smoothstep(e, -e, f - self.lips(t) + low) * smoothstep(-0.62, -0.5, f)
		return {"Head": 1 - w, "Jaw": w}

	def shut(self, P, w=None, deg=GAPE + 2.2):
		"""Points of the model (design units) where they are once the mouth is folded shut."""
		w = self.jaw_w(P)["Jaw"] if w is None else w
		return P + w[:, None] * (self.swing(P, deg) - P)

	def solid(self, P):
		return super().sdf(P)

	def sdf(self, P):
		d = self.solid(P)
		k = self.K * self.HS
		t, f, _ = self.head_coords(P / self.K)
		m = (t > CORNER - 0.1) & (t < 1.2) & (np.abs(f + 0.2) < 0.25) & (np.abs(P[:, 0]) < 0.6)
		if m.any():
			t, f, s = t[m], f[m], d[m]
			half = 0.5 * (t - HINGE) * math.tan(math.radians(GAPE))
			off = np.abs(f - self.lips(t) + half)
			slit = np.minimum(half - off, t - CORNER)
			room = np.minimum(np.minimum(half + 0.022 - off, t - CORNER - 0.02), (-s - 0.05) / k)  # wider inside, for the tongue
			d[m] = np.maximum(s, np.maximum(slit, room) * k)
		return d

	# -- horns --
	HORN_AT = [(0.05, 0.79, 1.375), (0.068, 0.787, 1.445), (0.1, 0.742, 1.505), (0.15, 0.662, 1.53), (0.208, 0.578, 1.503), (0.26, 0.515, 1.432), (0.298, 0.486, 1.342),
		(0.322, 0.496, 1.25), (0.336, 0.548, 1.17), (0.344, 0.625, 1.122), (0.354, 0.71, 1.116), (0.37, 0.787, 1.148), (0.39, 0.84, 1.205)]
	HORN_R = [0.08, 0.084, 0.084, 0.082, 0.078, 0.072, 0.065, 0.057, 0.049, 0.041, 0.032, 0.024, 0.015]
	SWELLS, HORN_N, HORN_SIDES = 9, 41, 12

	def horn(self, sx=1.0, n=None):
		n = n or self.HORN_N
		C = np.array(self.HORN_AT)
		fine = np.linspace(0, len(C) - 1, 400)
		pts = np.stack([[spline(v, list(enumerate(C[:, k]))) for v in fine] for k in range(3)], 1)
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		at = np.interp(np.linspace(0, L[-1], n), L, fine)
		out = np.stack([np.interp(at, fine, pts[:, k]) for k in range(3)], 1)
		return out * (sx, 1, 1), np.interp(at, np.arange(len(C)), self.HORN_R)

	def swell(self, s):
		"""Height of the growth swells, 0..1, at the share s of the horn's length: long soft waves that fade out to the tip."""
		return (0.5 - 0.5 * np.cos(TAU * self.SWELLS * s)) ** 0.7

	def horn_mesh(self):
		n, side = self.HORN_N, self.HORN_SIDES
		pts, rad = self.horn()
		s = np.linspace(0, 1, n)
		r = rad * (1 + 0.12 * (self.swell(s) - 0.5) * smoothstep(1.0, 0.8, s))
		d = np.gradient(pts, axis=0)
		F = []
		mid = np.array([0.2, 0.655, 1.31])
		tube = np.empty((n, side, 3))
		for i in range(n):
			R = frame_of(d[i], mid - pts[i])  # y points into the curl
			flat = 0.8 + 0.12 * min(1, i / 8)  # at the root narrower across the head, so that the two horns part over the brow
			for j in range(side):
				q = TAU * (j + 0.5) / side
				tube[i, j] = pts[i] + r[i] * (flat * math.cos(q) * R[:, 0] + (1.0 if math.sin(q) < 0 else 0.92) * math.sin(q) * R[:, 1])
		V = list(self.seat(tube, pts).reshape(-1, 3))
		for i in range(n - 1):
			for j in range(side):
				a, b = i * side + j, i * side + (j + 1) % side
				F += [(a, b, b + side), (a, b + side, a + side)]
		V.append(pts[-1] + 0.55 * rad[-1] * d[-1] / np.linalg.norm(d[-1]))
		F += [((n - 1) * side + j, (n - 1) * side + (j + 1) % side, n * side) for j in range(side)]
		return V, F

	SEAT_ROWS = 10

	def seat(self, tube, pts):
		"""Every line down the horn ends where it meets the skin, in a small even rim, so the coarse skin can't cut a ragged
		edge into it: row 0 lies under the skin, row 1 is the rim, and the next rows spread out from there."""
		n, side, _ = tube.shape
		m = self.SEAT_ROWS
		fine = np.linspace(0, m, 201)
		out = tube.copy()
		at = lambda j, v: np.array([np.interp(v, np.arange(n), tube[:, j, k]) for k in range(3)])
		cross = []
		for j in range(side):
			line = np.stack([at(j, v) for v in fine])
			under = np.nonzero(self.sdf(line * self.K) < 0)[0]
			under = under[fine[under] < m - 3]
			cross.append(fine[under[-1]] if len(under) else 0.0)
		cross = np.array(cross)
		cross = 0.5 * cross + 0.25 * (np.roll(cross, 1) + np.roll(cross, -1))  # an even line round the horn
		for j, c in enumerate(cross):
			for i in range(1, m):
				v = c + (m - c) * (i - 1) / (m - 1)
				p = at(j, v)
				axis = np.array([np.interp(v, np.arange(n), pts[:, k]) for k in range(3)])
				out[i, j] = axis + (p - axis) * (1 + (0.1 if i == 1 else 0.04 if i == 2 else 0))
			axis = np.array([np.interp(c, np.arange(n), pts[:, k]) for k in range(3)])
			out[0, j] = axis + (at(j, c) - axis) * 0.75 - 0.03 * (pts[1] - pts[0]) / _len(pts[1] - pts[0])
		return out

	# -- teeth and tongue, drawn with the mouth shut --
	def mouth_meshes(self):
		out = []

		def bar(kind, line, lo, hi, thick, start=False):
			"""A closed bar along line (t, x); from lo to hi above the lips. start: it begins on the middle line."""
			V, F = [], []
			line = np.array(line)
			d = np.gradient(line, axis=0)
			for i, (t, x) in enumerate(line):
				nt, nx = np.array([d[i, 1], -d[i, 0]]) / np.linalg.norm(d[i]) * thick  # outwards
				if start and i == 0:
					nt, nx = thick, 0.0
				m = float(self.lips(t))
				for a, h in ((1, lo), (0.8, hi), (-0.8, hi), (-1, lo)):
					V.append(self.hp(t + a * nt, m + h, x + a * nx) if x or not start else self.hp(t + a * nt, m + h, 0.0))
			for i in range(len(line) - 1):
				for j in range(4):
					a, b = 4 * i + j, 4 * i + (j + 1) % 4
					F.append((a, a + 4, b + 4, b))
			e = 4 * (len(line) - 1)
			F.append((e, e + 1, e + 2, e + 3))
			if not start:
				F.append((3, 2, 1, 0))
			V = np.array(V)
			if start:
				V[:4, 0] = 0.0
			out.append((kind, V, F))
		front = [(0.968, 0.0), (0.962, 0.022), (0.946, 0.042), (0.922, 0.056)]
		bar(LOWER, front, -0.05, 0.028, 0.009, True)
		bar(UPPER, [(t - 0.006, x * 1.05) for t, x in front], -0.008, 0.05, 0.016, True)
		back = [(0.775, 0.066), (0.82, 0.063), (0.865, 0.058)]
		bar(LOWER, back, -0.05, 0.022, 0.012)
		bar(UPPER, back, -0.024, 0.05, 0.012)
		V, F = [], []
		ts = np.linspace(0.75, 0.925, 6)
		for i, t in enumerate(ts):
			w, h = 0.044 * (1 - 0.35 * (i / 5) ** 3), 0.03 * (1 - (i / 5) ** 3) + 0.004
			for x, f in ((0.0, h * 0.8), (0.55 * w, h), (w, h * 0.35), (w * 1.02, -0.05)):
				V.append(self.hp(t, float(self.lips(t)) + f, x))
		for i in range(5):
			for j in range(3):
				a = 4 * i + j
				F.append((a, a + 4, a + 5, a + 1))
		V.append(self.hp(0.94, float(self.lips(0.94)) - 0.05, 0.0))
		F += [(20, 24, 21), (21, 24, 22), (22, 24, 23)]
		out.append((TONGUE, np.array(V), F))
		done = []
		for kind, V, F in out:
			V = np.array(V, float)
			if kind == TONGUE:
				V[np.arange(0, 24, 4), 0] = V[24, 0] = 0.0
			# Outwards from the middle of each piece.
			for i, q in enumerate(F):
				A = V[list(q)]
				nrm = np.cross(A[1] - A[0], A[2] - A[0])
				if kind == TONGUE:
					t = min(q) // 4
					c = V[4 * min(t, 5) + 3] * (0, 1, 1)
				elif len(q) == 4 and max(q) - min(q) == 3:  # an end
					c = V.mean(0)
				else:
					k = min(q) // 4
					c = V[4 * k:4 * k + 8].mean(0)
				if nrm @ (A.mean(0) - c) < 0:
					F[i] = q[::-1]
			if kind in (LOWER, TONGUE):
				x0 = V[:, 0] == 0
				V = self.swing(V, -GAPE)
				V[x0, 0] = 0.0
			done.append((kind, V, F))
		return done

	@functools.cached_property
	def pieces(self):
		V, F = self.horn_mesh()
		return [(HORN, np.array(V), F)] + self.mouth_meshes()

	def extra(self):
		return [(v * self.K, f) for _, v, f in self.pieces]

	def build_mesh(self):
		"""Hoofed.build_mesh with a finer head: the face keeps more of its triangles than the body. The pieces drawn by hand
		(extra) get kinds of their own."""
		verts, quads = surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		bm = bmesh.new()
		bm.from_mesh(me)
		bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
		bm.to_mesh(me)
		bm.free()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / 2 / sum(len(p.vertices) - 2 for p in me.polygons)
		mod.use_collapse_triangulate = True
		t, f, _ = self.head_coords(np.array([v.co[:] for v in me.vertices]) / self.K)
		fine = smoothstep(0.05, 0.3, t) * smoothstep(-0.62, -0.5, f) * (1 + 0.8 * smoothstep(0.65, 0.8, t))
		group = ob.vertex_groups.new(name="fine")
		for v, w in enumerate(1 - self.FACE * fine):
			group.add([v], float(w), "REPLACE")
		mod.vertex_group = "fine"
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		bm = bmesh.new()
		bm.from_mesh(me2)
		for v in bm.verts:
			if v.is_boundary:
				v.co.x = 0.0
			v.co.x, v.co.z = max(v.co.x, 0.0), max(v.co.z, 0.0)
		bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
		bmesh.ops.triangulate(bm, faces=bm.faces[:])
		bm.verts.index_update()
		V = [tuple(v.co[:]) for v in bm.verts]
		seen = {}
		for f in bm.faces:
			seen.setdefault(frozenset(v.index for v in f.verts), tuple(v.index for v in f.verts))
		F = [f for f in seen.values() if max(V[i][0] for i in f) > 1e-6]
		bm.free()
		bpy.data.objects.remove(ob)
		kind = [BODY] * len(V)
		for (what, _, _), (ev, ef) in zip(self.pieces, self.extra()):
			F += [tuple(len(V) + i for i in f) for f in ef]
			V += [tuple(float(x) for x in v) for v in ev]
			kind += [what] * len(ev)
		n0 = len(V)
		ev, ef, ek = self.eye_mesh(self.eyes["R"])
		F += [tuple(n0 + i for i in f) for f in ef]
		V += [tuple(float(x) for x in v) for v in ev]
		kind += list(ek)
		self.half = (V, F, np.array(kind))
		V, k = list(V), list(kind)
		n, other = len(V), {}
		for i in range(n):
			if V[i][0] == 0.0 and i < n0:
				other[i] = i
			else:
				other[i] = len(V)
				V.append((-V[i][0], *V[i][1:]))
				k.append(kind[i])
		self.kind = np.array(k)
		self.side = np.array(["" if k == BODY or k >= HORN else "R" if i < n else "L" for i, k in enumerate(k)])
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F + [tuple(other[i] for i in f[::-1]) for f in F])
		assert not me.validate(), "the mesh has doubled faces"
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def unwrap_half(self, ob, kind):
		"""Every kind of thing on its own, or parts that lie over each other would share texels."""
		me = ob.data
		co = np.array([p.center[:] for p in me.polygons])
		nz = np.array([p.normal[:] for p in me.polygons])
		kinds = np.array([kind[p.vertices[0]] for p in me.polygons])
		region = self.regions(co)
		t, f, _ = self.head_coords(co / self.K)
		inside = (t > CORNER - 0.02) & (self.solid(co) < -0.012) & (np.abs(f - self.lips(t)) < 0.12)
		group = np.where(np.isin(region, ["tail", "ear"]), region, "body")
		group = np.where((group == "body") & inside, np.where(nz @ self.HF > 0, "floor", "palate"), group)
		group = np.where(kinds == HORN, "horn", np.where(np.isin(kinds, (UPPER, LOWER)), "teeth", np.where(kinds == TONGUE, "tongue", np.where(kinds != BODY, "eye", group))))
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for g in np.unique(group):
			me.polygons.foreach_set("select", group == g)
			me.update()
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.mesh.select_mode(type="FACE")
			bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		me.calc_loop_triangles()
		scale = dict(horn=1.25, teeth=1.5, tongue=1.2, palate=1.2, floor=1.2, ear=1.3)
		for g in np.unique(group):
			flat = real = 0.0
			for tri in me.loop_triangles:
				if group[tri.polygon_index] == g:
					a, b, c = (uv[li].uv for li in tri.loops)
					flat += abs((b - a).cross(c - a)) / 2
					real += tri.area
			k = math.sqrt(real / flat)
			for p in me.polygons:
				if group[p.index] == g:
					s = k * (scale.get(g, 1.0) if g != "eye" else 3.0 if kinds[p.index] == EYE else 1.8)
					if g == "body":
						s *= self.uv_scale(co[p.index])
					for li in p.loop_indices:
						uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.005)
		bpy.ops.object.mode_set(mode="OBJECT")

	def uv_scale(self, c):
		t, f, _ = self.head_coords(c[None] / self.K)
		return 1.75 if t[0] > 0.02 and f[0] > -0.55 else 1.0

	def build(self, variants, tex_dir, res=None):
		self.SS = 2 if self.h == self.VOXEL else 1
		self.TEX_RES = 1024 * self.SS
		super(Hoofed, self).build(variants, tex_dir, res)

	# -- body --
	def shape(self, add):
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		cone = lambda *a: lambda P: sd_roundcone(P, *a)
		hp, HR = self.hp, self.HR
		hs = lambda *r: tuple(np.array(r) * self.HS)
		T, NW, H = self.torso_w, self.neck_w, {"Head": 1}
		add("trunk", Loft((0, 0), 0, [
			(-0.765, 1.13, 0.93, 0.1, 2.2, 0.5), (-0.69, 1.225, 0.82, 0.185, 2.2, 0.52), (-0.53, 1.283, 0.75, 0.235, 2.2, 0.54), (-0.32, 1.285, 0.7, 0.25, 2.2, 0.5),
			(-0.08, 1.268, 0.645, 0.264, 2.2, 0.47), (0.12, 1.275, 0.605, 0.262, 2.2, 0.46), (0.28, 1.302, 0.59, 0.242, 2.2, 0.45), (0.42, 1.262, 0.615, 0.21, 2.2, 0.45),
			(0.54, 1.16, 0.69, 0.165, 2.2, 0.47), (0.625, 1.02, 0.8, 0.095, 2.2, 0.5)], ends=(0.1, 0.1)), 0, T, "body")
		add("withers", ell((0, 0.24, 1.275), (0.075, 0.2, 0.05), rot_x(2)), 0.08, T, "body")
		for s, sx in SIDES.items():
			fl, bl = f"LegF{s}_Upper", f"LegB{s}_Upper"
			add("shoulder", ell((sx * 0.165, 0.37, 0.98), (0.075, 0.13, 0.26), rot_x(26)), 0.07, {"Chest": 0.75, fl: 0.25}, "body")
			add("triceps", ell((sx * 0.15, 0.29, 0.79), (0.082, 0.13, 0.15), rot_x(-20)), 0.06, {"Chest": 0.45, fl: 0.55}, "body")
			add("pectoral", ell((sx * 0.08, 0.52, 0.82), (0.085, 0.1, 0.13)), 0.06, {"Chest": 0.9, fl: 0.1}, "body")
			add("quarter", ell((sx * 0.145, -0.55, 1.0), (0.12, 0.215, 0.25), rot_x(6)), 0.07, {"Hips": 0.55, bl: 0.45}, "body")
			add("ham", ell((sx * 0.125, -0.655, 0.86), (0.095, 0.115, 0.22), rot_x(-4)), 0.06, {"Hips": 0.35, bl: 0.65}, "body")
			add("stifle", ell((sx * 0.155, -0.49, 0.85), (0.085, 0.11, 0.16), rot_x(-18)), 0.07, {"Hips": 0.3, bl: 0.7}, "body")
		add("neck", Loft((0.4, 1.08), 43.7, [
			(-0.16, 0.2, -0.3, 0.2, 2.2, 0.45), (0.02, 0.215, -0.3, 0.195, 2.2, 0.45), (0.14, 0.2, -0.25, 0.172, 2.2, 0.45), (0.27, 0.172, -0.195, 0.147, 2.2, 0.45),
			(0.39, 0.145, -0.165, 0.128, 2.2, 0.45), (0.5, 0.085, -0.1, 0.1, 2.2, 0.48)], ends=(0.12, 0.06)), 0.11, NW, "body")
		add("head", Loft(self.HEAD0, self.HEAD_ANG, [
			(-0.08, -0.08, -0.28, 0.13, 2.3, 0.6), (0.04, -0.005, -0.4, 0.195, 2.3, 0.6), (0.15, 0.03, -0.47, 0.22, 2.4, 0.62), (0.28, 0.05, -0.5, 0.232, 2.5, 0.66), (0.38, 0.045, -0.495, 0.22, 2.5, 0.68),
			(0.5, 0.045, -0.445, 0.18, 2.5, 0.66), (0.62, 0.056, -0.41, 0.156, 2.5, 0.62), (0.74, 0.064, -0.378, 0.146, 2.5, 0.58), (0.85, 0.06, -0.362, 0.15, 2.5, 0.55),
			(0.94, 0.035, -0.352, 0.146, 2.5, 0.52), (1.02, -0.03, -0.31, 0.112, 2.4, 0.5)], ends=(0.07, 0.075), scale=self.HS), 0.05, self.jaw_w, "head")
		for sx in (-1, 1):
			add("jowl", ell(hp(0.32, -0.3, sx * 0.13), hs(0.062, 0.17, 0.16), HR), 0.04, {"Head": 0.9, "Jaw": 0.1}, "head")
			add("brow", ell(hp(0.31, 0.0, sx * 0.17), hs(0.06, 0.1, 0.045), HR), 0.03, H, "head")
			add("pedicle", ell(hp(0.09, 0.03, sx * 0.12), hs(0.13, 0.13, 0.08), HR), 0.03, H, "head")
			add("nostril", ell(hp(0.945, -0.035, sx * 0.078), hs(0.04, 0.058, 0.045), HR), 0.02, H, "head")
			add("lip", ell(hp(0.9, -0.14, sx * 0.092), hs(0.055, 0.075, 0.045), HR), 0.03, H, "head")
		add("chin", ell(hp(0.92, -0.325), hs(0.085, 0.075, 0.045), HR), 0.02, {"Jaw": 1}, "head")
		for s, sx in SIDES.items():
			a, _, R = self.ear(sx)
			add("ear", lambda P, a=a, R=R: sd_leaf(P, a, R, self.EAR["length"], self.EAR["prof"]), 0.025, {"Ear" + s: 1}, "ear")

		def limb(name, sdf, k, bones, region):
			"""The shared limbs, but with cloven hooves."""
			if name != "hoof":
				return add(name, sdf, k, bones, region)
			sx = 1 if limb.n % 2 else -1
			fb = limb.n // 2
			limb.n += 1
			x, g = sx * (self.FX, self.BX)[fb], (self.FRONT, self.BACK)[fb]["ground"]
			h = self.HOOF[0]
			for i in (-1, 1):  # two claws, a little apart at the tips
				add("hoof", (lambda i, x, g: lambda P: np.maximum(sd_roundcone((P - (x, g, 0)) / (1, 1.18, 1), np.array([i * 0.026, 0.006, 0.02]), np.array([i * 0.022, -0.018, h]), 0.037, 0.031), -P[:, 2]))(i, x, g),
					0.004 if i > 0 else 0.012, bones, region)
			for i in (-1, 1):  # dewclaws
				fy, fz = (self.FRONT, self.BACK)[fb]["foot"]
				add("dewclaw", ell((x + i * 0.022, fy - 0.046, fz - 0.016), (0.014, 0.016, 0.02)), 0.012, bones, "hoof")
		limb.n = 0
		self.limbs(limb, dict(arm=(0.098, 0.06), knee=0.058, cannon=0.043, fet=0.05, gaskin=(0.112, 0.06), hock=0.062, shank=0.045, w=0.92))
		t = [(0, *p) for p in self.TAIL]
		add("tail1", cone(t[0], t[1], 0.05, 0.046), 0.04, lambda P: (lambda w: {"Tail1": w, "Hips": 1 - w})(ramp(-P[:, 1], 0.72, 0.79)), "tail")
		add("tail2", cone(t[1], t[2], 0.046, 0.038), 0.02, {"Tail2": 1}, "tail")
		add("tail3", cone(t[2], t[3], 0.038, 0.016), 0.02, {"Tail3": 1}, "tail")

	# -- coat --
	COATS = {
		"Brown": dict(coat=rgb(142, 106, 78), back=rgb(112, 80, 58), pale=rgb(172, 136, 104), dark=rgb(74, 52, 42), white=rgb(232, 221, 203), face=rgb(128, 96, 74), nose=rgb(60, 47, 46),
			horn=rgb(186, 154, 112), ring=rgb(122, 92, 64), tip=rgb(94, 70, 52), hoof=rgb(50, 42, 42), inner=rgb(214, 190, 168), tail=rgb(66, 46, 38), iris=rgb(222, 150, 50)),
		"Desert": dict(coat=rgb(208, 176, 136), back=rgb(180, 144, 106), pale=rgb(228, 202, 166), dark=rgb(142, 106, 78), white=rgb(240, 230, 211), face=rgb(198, 164, 126), nose=rgb(98, 74, 66),
			horn=rgb(206, 174, 128), ring=rgb(150, 116, 80), tip=rgb(120, 90, 64), hoof=rgb(84, 68, 60), inner=rgb(240, 216, 194), tail=rgb(132, 96, 70), iris=rgb(226, 158, 58)),
		"Dark": dict(coat=rgb(84, 60, 50), back=rgb(62, 44, 39), pale=rgb(108, 80, 66), dark=rgb(46, 34, 32), white=rgb(222, 208, 190), face=rgb(76, 56, 48), nose=rgb(40, 33, 34),
			horn=rgb(158, 128, 96), ring=rgb(98, 74, 56), tip=rgb(70, 53, 44), hoof=rgb(38, 33, 34), inner=rgb(176, 148, 130), tail=rgb(42, 31, 29), iris=rgb(214, 142, 48)),
		"White": dict(coat=rgb(240, 235, 223), back=rgb(228, 219, 202), pale=rgb(248, 245, 236), dark=rgb(224, 213, 194), white=rgb(246, 242, 232), face=rgb(242, 237, 226), nose=rgb(72, 58, 58),
			horn=rgb(208, 170, 116), ring=rgb(152, 114, 74), tip=rgb(124, 90, 62), hoof=rgb(78, 66, 58), inner=rgb(236, 208, 196), tail=rgb(232, 223, 206), iris=rgb(224, 156, 56)),
	}

	def once(self, name, P, work):
		"""Work on all the texels is done once for the four colours."""
		if len(P) < 200000:
			return work()
		kept = self.__dict__.setdefault("_kept", {})
		if (name, len(P)) not in kept:
			kept[name, len(P)] = work()
		return kept[name, len(P)]

	def regions(self, P):
		return self.once("region", P, lambda: super(BighornSheep, self).regions(P))

	def faceness(self, P, region, rag=0.0):
		"""1 on the head, 0 on the neck, melting into each other over a hand's width."""
		near = lambda names: np.min([p.sdf(P * self.K) for p in self.PARTS if p.name in names], 0)
		w = smoothstep(-0.16, 0.1, self.once("face", P, lambda: near(("neck", "trunk")) - near(("head", "jowl", "brow", "pedicle"))) + 0.05 * rag)
		return w * np.isin(region, ["head", "body"])

	def flow(self, P, region):
		"""The way the hair lies (P in design units)."""
		y, z = P[:, 1], P[:, 2]
		f = np.tile([0.0, -1.0, -0.4], (len(P), 1))
		f[:, 2] -= 0.7 * smoothstep(1.0, 0.7, z)
		a = np.array([0, *self.NECK_BASE])
		b = np.array([0, *self.POLL])
		s = (P - a) @ (b - a) / ((b - a) @ (b - a))
		neck = smoothstep(-0.25, 0.25, s)[:, None]
		f = f * (1 - neck) + np.array([0.0, -0.75, -0.8]) * neck
		f[np.isin(region, ["leg", "hoof"])] = (0, -0.2, -1)
		f[region == "tail"] = (0, -0.25, -1)
		face = np.tile(-self.HD + 0.35 * self.HF, (len(P), 1))
		face[:, 0] = 3 * np.clip(P[:, 0], -0.15, 0.15)
		f = mix(f, face, self.faceness(P, region))
		for sx in SIDES.values():
			e = (region == "ear") & (P[:, 0] * sx > 0)
			c, d, _ = self.ear(sx)
			f[e] = d - c
		return f

	def coat_detail(self, P, N, region):
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = P / self.K
			flow = self.flow(q, region)
			cache[len(P)] = (fur_strands(q, N, flow, 0.0075, 0.05), fur_strands(q, N, flow, 0.022, 0.13), self.occlusion(P, N, (0.1, 0.25, 0.5)), self.solid(P))
		return cache[len(P)]

	def rump(self, x, y, z):
		"""How far inside the white rump patch (design units; + is in)."""
		edge = np.interp(z, (0.66, 0.78, 0.92, 1.08, 1.2, 1.3), (-0.745, -0.685, -0.625, -0.575, -0.53, -0.5))
		return edge - y

	def paint(self, P, N, region, variant):
		fine, lock, crease, solid = self.coat_detail(P, N, region)
		C = self.COATS[variant]
		n, kinds = len(P), self._kinds
		P = P / self.K
		opened = P
		P = self.shut(P, np.where(np.isin(kinds, (LOWER, TONGUE)), 1.0, np.where(kinds == BODY, self.jaw_w(P)["Jaw"], 0.0)), GAPE)
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		rag = 0.6 * lock + 0.4 * fine
		t, f, hx = self.head_coords(P)
		hx = np.abs(hx)
		head, leg, body = region == "head", np.isin(region, ["leg", "hoof"]), region == "body"
		face = self.faceness(opened, region, rag)
		inward = -N[:, 0] * np.sign(P[:, 0])
		wave = noise(np.stack([y * 5, z * 5, x * 5], 1), 7)
		trunk = smoothstep(0.5, 0.25, y - 0.3 * (z - 1.05))
		# Coat: deeper along the back, on the neck and low on the breast, lighter on the flank.
		col = np.tile(C["coat"], (n, 1)) * (1 + 0.035 * wave)[:, None]
		col = mix(col, C["pale"], 0.5 * body * trunk * smoothstep(0.28, 0.05, np.abs(z - 0.92) + 0.05 * rag) * smoothstep(-0.55, -0.35, y))
		col = mix(col, C["back"], 0.75 * smoothstep(1.12, 1.27, z + 0.035 * rag) * trunk)
		col = mix(col, C["back"], 0.65 * (1 - trunk) * smoothstep(-0.1, -0.9, N[:, 1] - 0.6 * N[:, 2] + 0.2 * rag))
		col = mix(col, C["back"], 0.4 * (1 - trunk))
		breast = body * smoothstep(0.95, 0.7, z + 0.05 * rag) * smoothstep(0.2, 0.42, y)
		col = mix(col, C["dark"], 0.7 * breast)
		col = mix(col, C["dark"], 0.6 * body * smoothstep(0.76, 0.66, z + 0.04 * rag) * smoothstep(-0.55, -0.35, y))
		# Legs: dark down the front, white down the back; the belly behind is white and so is the rump.
		col = mix(col, C["dark"], 0.9 * leg * smoothstep(0.78, 0.5, z + 0.07 * rag))
		stripe = (leg | body & (y < -0.45)) * smoothstep(0.12, 0.42, -N[:, 1] + 0.18 * rag - 0.1 * np.abs(N[:, 0])) * np.where(y < 0, smoothstep(0.9, 0.78, z + 0.05 * rag), smoothstep(0.7, 0.56, z + 0.05 * rag)) * smoothstep(0.09, 0.14, z)
		inner = (leg | body) * smoothstep(0.25, 0.7, inward + 0.15 * rag) * smoothstep(0.86, 0.72, z) * smoothstep(0.45, 0.62, z) * (y < 0)
		rear = smoothstep(-0.018, 0.018, self.rump(x, y, z) + 0.045 * rag) * (body | leg | (region == "tail")) * smoothstep(0.58, 0.68, z + 0.05 * rag)
		belly = body * smoothstep(-0.55, -0.85, N[:, 2] + 0.12 * rag) * smoothstep(0.1, -0.15, y)
		white = np.maximum.reduce([stripe, inner, rear, 0.8 * belly])
		col = mix(col, C["white"], white)
		if variant != "White":  # the dark line that runs from the back to the tail
			col = mix(col, C["back"], 0.85 * smoothstep(0.028, 0.012, x + 0.008 * rag) * rear * (N[:, 2] > 0.1) * smoothstep(-0.75, -0.66, y))
		col = mix(col, C["tail"], (region == "tail") * smoothstep(-0.745, -0.775, y + 0.01 * rag))
		# Face: a little greyer, a pale ring round the eye, the muzzle white with a soft edge.
		hc = mix(np.tile(C["face"], (n, 1)), C["back"], 0.55 * smoothstep(-0.05, 0.03, f + 0.02 * rag) * smoothstep(0.62, 0.3, t))
		hc = mix(hc, C["pale"], 0.45 * smoothstep(-0.2, -0.36, f + 0.03 * rag))
		hc = mix(hc, C["white"], 0.96 * smoothstep(0.745, 0.83, t - 0.3 * (f + 0.15) + 0.03 * rag))
		near = np.min([_len(P - e["c"] / self.K) / (e["r"] / self.K) for e in self.eyes.values()], 0)
		hc = mix(hc, mix(C["pale"], C["white"], 0.3), 0.4 * smoothstep(2.3, 1.5, near + 0.12 * rag))
		col = mix(col, hc, face)
		# Light, hair, creases.
		hair = 1 + (0.085 * fine + (0.13 - 0.07 * face) * lock) * (0.55 if variant == "White" else 1.0)
		col = self.torso_shade(col, N) * (hair * (1 - (0.36 if variant != "White" else 0.27) * crease * (region != "ear")))[:, None]
		# A soft dark line where the horn comes out of the skin.
		pts, rad = self.horn(1.0, 60)
		pts, rad = pts[:16], rad[:16]
		near = np.full(n, 1.0)
		at = np.nonzero(face > 0.05)[0]
		near[at] = np.min([_len(np.abs(P[at]) - q) - 0.88 * r for q, r in zip(pts, rad)], 0)
		col = mix(col, C["ring"] * 0.62, (0.4 if variant == "White" else 0.75) * face * smoothstep(0.014, 0.0, near + 0.004 * rag))
		# Rim of the eye: only a soft shade where the lids meet the ball; the lash line itself is on the ball.
		for e in self.eyes.values():
			q = _len(P - e["c"] / self.K) / (e["r"] / self.K)
			col = mix(col, C["nose"], 0.35 * (P[:, 0] * e["sx"] > 0) * head * smoothstep(1.12, 1.0, q))
		upper = self.jaw_w(opened)["Head"] > 0.5
		# Nose: a small bare patch between two soft slanting nostrils, a groove under it, and the lips.
		nose = head * smoothstep(1.35, 0.6, np.hypot(hx / np.interp(f, (-0.13, -0.05), (0.014, 0.07)), (f + 0.088) / 0.045) + 0.1 * rag) * smoothstep(0.93, 0.96, t)
		col = mix(col, C["nose"], 0.62 * nose)
		dt, df = t - 0.975, f + 0.062
		slot = np.sqrt(((dt + 0.7 * df) / 1.5) ** 2 + (df - 0.45 * dt) ** 2 + ((hx - 0.082) * 0.55) ** 2)
		col = mix(col, C["nose"] * 0.4, 0.95 * head * smoothstep(0.036, 0.02, slot))
		col = mix(col, C["nose"], 0.6 * head * smoothstep(0.011, 0.004, hx) * smoothstep(0.96, 0.98, t) * (f > self.lips(t)) * (f < -0.12) * upper)
		lip = np.abs(f - self.lips(t))
		col = mix(col, C["nose"], 0.7 * head * 0.55 * smoothstep(0.006, 0.002, lip) * smoothstep(CORNER - 0.035, CORNER + 0.01, t) * upper)
		# Inside the mouth.
		inn = head & (np.abs(self.head_coords(opened)[1] - self.lips(t) + 0.03) < 0.09) & (t > CORNER - 0.03) & (solid < -0.006)
		c = mix(np.tile(mix(C["nose"], C["white"], 0.3), (n, 1)), rgb(116, 52, 54), smoothstep(0.03, 0.07, -solid))
		c = mix(c, rgb(54, 24, 27), smoothstep(0.86, 0.75, t))
		col = np.where(inn[:, None], mix(col, c, smoothstep(0.012, 0.03, -solid)), col)
		col = self.paint_ears(col, P, N, region, mix(C["coat"], C["back"], 0.4), C["inner"], C["back"], mix(C["inner"], C["dark"], 0.55), rim=0.4, lines=0.0) if (region == "ear").any() else col
		col = np.where((region == "ear")[:, None], col * (1 + 0.1 * rag)[:, None], col)
		# Hooves: dark, a lighter coronet, the cleft between the claws.
		hz = self.HOOF[0]
		on = leg * smoothstep(hz + 0.012, hz - 0.004, z + 0.004 * rag)
		col = mix(col, C["hoof"] * (0.85 + 0.3 * smoothstep(0, hz, z))[:, None], on)
		foot = np.where(y > 0, self.FX, self.BX)
		col = mix(col, C["hoof"] * 0.45, on * smoothstep(0.009, 0.003, np.abs(x - foot)) * (np.abs(N[:, 1]) > 0.3))
		col = mix(col, C["hoof"], (region == "hoof") * (z > hz) * smoothstep(-0.03, -0.045, y - np.where(y > 0, self.FRONT["foot"][0], self.BACK["foot"][0])))
		# What is drawn by hand.
		horn = kinds == HORN
		if horn.any():
			col[horn] = self.paint_horn(P[horn], N[horn], C)
		tooth = np.isin(kinds, (UPPER, LOWER))
		if tooth.any():
			c = np.tile(rgb(240, 231, 208), (n, 1))
			gap = np.where(t > 0.9, np.abs((hx / 0.0165) % 1 - 0.5), np.abs(((t - 0.775) / 0.03) % 1 - 0.5))
			c = mix(c, rgb(150, 124, 98), 0.6 * smoothstep(0.42, 0.5, gap))
			c = mix(c, rgb(214, 142, 136), (kinds == UPPER) * (t > 0.9) * 1.0)  # sheep have a pad there instead of teeth
			col = np.where(tooth[:, None], c, col)
		if (kinds == TONGUE).any():
			c = mix(np.tile(rgb(206, 116, 116), (n, 1)), rgb(150, 72, 76), smoothstep(0.012, 0.0, hx) * 0.6 + 0.4 * smoothstep(0.86, 0.76, t))
			col = np.where((kinds == TONGUE)[:, None], c, col)
		return col

	def paint_horn(self, P, N, C):
		"""Wide pale swells with soft darker furrows between them, fine growth lines across, darker towards the tip."""
		m = 161
		pts, rad = self.horn(1.0, m)
		Q = np.abs(P) * (1, 1, 1)
		j = np.concatenate([np.argmin(((Q[i:i + 4000, None] - pts[None]) ** 2).sum(2), 1) for i in range(0, len(Q), 4000)])
		d = np.gradient(pts, axis=0)
		d /= _len(d)[:, None]
		step_ = _len(np.diff(pts, axis=0)).mean()
		s = np.clip((j + ((Q - pts[j]) * d[j]).sum(1) / step_) / (m - 1), 0, 1)
		wob = noise(P * 9, 21)
		s2 = s + 0.006 * wob
		col = mix(np.tile(C["ring"], (len(P), 1)), C["horn"], 0.62 + 0.38 * smoothstep(0.0, 0.8, self.swell(s2)))
		col = mix(C["horn"] * 0.9, col, 0.25 + 0.6 * smoothstep(1.0, 0.75, s))
		lines = noise(np.stack([s2 * 150, 0 * s, 0 * s], 1), 4) * 0.6 + 0.4 * noise(np.stack([s2 * 330, 1.5 * wob, 0 * s], 1), 5)
		col = col * (1 + 0.075 * lines + 0.05 * wob)[:, None]
		col = mix(col, C["tip"], 0.85 * smoothstep(0.78, 1.0, s))
		col = mix(col, C["ring"] * 0.75, 0.6 * smoothstep(0.1, 0.045, s))
		return col * (0.93 + 0.1 * smoothstep(-0.6, 0.9, N[:, 2]))[:, None]

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self._kinds = K[K != EYE]
		return super().paint_all(raster, variant)

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"] * (0.86, 0.74, 0.62), pupil=14, slit=2.2, ring=self.IRIS, ball=C["nose"] * 0.55, lid_rgb=self.lid_skin(C) * 0.84)

	def lid_skin(self, C):
		"""The skin round the eye: the lids are a part of the face and not a thing of their own."""
		return mix(C["face"], mix(C["pale"], C["white"], 0.3), 0.4)

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""The lids at rest, painted on the ball in the colour of the face round it, with one fine lash line."""
		n = (p[m] - e["c"]) / _len(p[m] - e["c"])[:, None]
		lon, lat = np.degrees(np.arctan2(n @ e["u"], n @ e["f"])), np.degrees(np.arcsin(np.clip(n @ e["s"], -1, 1)))
		d = _len(p - e["c"]) / e["r"]
		skin = np.median(col[(k == BODY) & (d > 1.25) & (d < 1.7)], 0)
		sub = col[m]
		for edge, lash in ((lon - self.face["open"], 1.0), (self.face["low"] - lon, 0.7)):
			on = (edge > 0) & (np.abs(lat) < 64)
			c = np.tile(skin, (len(sub), 1)) * (0.93 - 0.12 * smoothstep(16, 6, edge))[:, None]
			c = mix(c, rgb(34, 25, 25), lash * smoothstep(9, 4, edge))
			sub = np.where(on[:, None], c, sub)
		col[m] = sub

	# -- fur --
	def coat_sites(self, P, N):
		"""Short blades that lie close: longer on the neck, breast, belly and rump. None on the flanks, face, ears, legs
		or under the horns' roots."""
		region = self.regions(P)
		clear = (self.sdf(P + N * 0.07) > 0.03) & (self.sdf(P + N * 0.3) > 0.18)  # not down in a fold
		q = P / self.K
		x, y, z = q.T
		neck = smoothstep(0.3, 0.5, y - 0.3 * (z - 1.05))
		breast = (y > 0.35) * smoothstep(0.95, 0.75, z)
		belly = smoothstep(-0.25, -0.6, N[:, 2]) * (z < 0.95)
		rump = smoothstep(-0.56, -0.66, y) * (z > 0.7)
		length = 0.24 + 0.1 * neck + 0.08 * breast + 0.07 * belly + 0.06 * rump
		# Only where it breaks the outline; the flanks carry a painted coat and no blades.
		edge = smoothstep(0.9, 0.55, np.abs(N[:, 0]))
		chance = np.maximum.reduce([neck * (0.12 + 0.88 * edge), breast * (0.2 + 0.8 * edge), belly, rump * edge])
		tail = region == "tail"
		length = np.where(tail, 0.15, length)
		pts, rad = self._horn_line = getattr(self, "_horn_line", None) or self.horn(1.0, 60)
		far = np.min([_len(np.abs(q) - p) - r for p, r in zip(pts, rad)], 0) if len(q) < 200000 else 1
		ok = ((region == "body") & (self.faceness(q, region) < 0.45) | tail) & clear & (far > 0.06)
		return ok * np.where(tail, 1.0, chance), length, self.flow(q, region) + 0.12 * N

	def rasterize(self, ob, res):
		"""The fur grows once the body has its UVs: the blades take their colour from the skin they stand on."""
		raster = self.hem(ob, super().rasterize(ob, res))
		body = self.kind == BODY
		bare = len(body)
		skin = BVHTree.FromPolygons([v.co[:] for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons if self.kind[p.vertices[0]] == BODY])
		ob.data, self.roots = fur_tufts.grow(ob.data, body, self.TUFTS, self.coat_sites, width=0.33, lift=0.16, gap=0.2, stray=0.09, soft=0.92, blade=True)
		self.comb(ob.data, bare, skin)
		self.drop(ob, bare, self.dye(ob.data, bare))
		normals = [c.vector[:] for c in ob.data.corner_normals]
		self.light(ob.data, bare, normals)
		more = len(self.roots) - bare
		print(f"{self.SPECIES}: {more // 4} blades of fur")
		self.kind, self.side = np.append(self.kind, np.full(more, BODY)), np.append(self.side, np.full(more, ""))
		return raster

	def hem(self, ob, raster, wide=2.5):
		"""Paints a rim of texels round every island with the skin next to it, slivers too thin for a texel as well: a hairline
		of another island's colour shows along the cut otherwise."""
		P, N, M, K, S = raster
		me, res = ob.data, len(M)
		uvd = me.uv_layers.active.data
		best = np.where(M, 0.0, wide)
		for tri in me.loop_triangles:
			uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
			lo = np.maximum(np.floor(uv.min(0) - wide).astype(int), 0)
			hi = np.minimum(np.ceil(uv.max(0) + wide).astype(int), res - 1)
			free = np.argwhere(~M[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] | (best[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] > 0)) + lo[::-1]
			if not len(free):
				continue
			q = free[:, ::-1].astype(float)
			co, vn = (np.array([getattr(me.vertices[v], k)[:] for v in tri.vertices]) for k in ("co", "normal"))
			for i, j in ((0, 1), (1, 2), (2, 0)):
				d = uv[j] - uv[i]
				u = np.clip((q - uv[i]) @ d / max(d @ d, 1e-12), 0, 1)[:, None]
				far = _len(q - uv[i] - u * d)
				ok = far < best[free[:, 0], free[:, 1]]
				at = tuple(free[ok].T)
				n = vn[i] + u[ok] * (vn[j] - vn[i])
				best[at], P[at], N[at], M[at] = far[ok], co[i] + u[ok] * (co[j] - co[i]), n / _len(n)[:, None], True
				K[at], S[at] = self.kind[tri.vertices[0]], SIDES.get(self.side[tri.vertices[0]], 0)
		return P, N, M, K, S

	def comb(self, me, n0, skin, rise=0.09):
		"""Lays the blades from vertex n0 on along the coat, as on the lion: the tips stop rise of their length above it, and
		the edges lie nearly flat, so that whole blades show and not just their tips."""
		for i in range(n0, len(me.vertices), 4):
			v = [me.vertices[i + j] for j in range(4)]
			root = Vector(self.roots[i])
			long = (v[3].co - root).length
			for w, h in ((v[0], 0.3 * rise * long), (v[1], 0.3 * rise * long), (v[3], rise * long)):
				at, n, _, _ = skin.find_nearest(w.co)
				n = (w.co - at).normalized() if (w.co - at).dot(n) > 0.02 else n
				w.co = at + n * h

	def dye(self, me, n0):
		"""Every corner of a blade takes the colour of the coat right under it, so that the blade melts into it.
		Returns the blades that stand on a cut in the coat's texture and can't."""
		body = [p for p in me.polygons if p.vertices[0] < n0 and self.kind[p.vertices[0]] == BODY]
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in body])
		uv = me.uv_layers.active.data
		dense = np.median([(uv[p.loop_indices[0]].uv - uv[p.loop_indices[1]].uv).length / max((me.vertices[p.vertices[0]].co - me.vertices[p.vertices[1]].co).length, 1e-6) for p in body])
		new, lost = {}, []

		def under(p):
			at, _, k, _ = skin.find_nearest(p)
			w = poly_3d_calc([me.vertices[q].co for q in body[k].vertices], at)
			return sum((x * uv[li].uv for x, li in zip(w, body[k].loop_indices)), Vector((0, 0)))
		for i in range(n0, len(me.vertices), 4):
			at4 = [under(me.vertices[i + j].co) for j in range(4)]
			keep = all((at4[a] - at4[b]).length < 2.5 * dense * (me.vertices[i + a].co - me.vertices[i + b].co).length + 0.004 for a in range(4) for b in range(a))
			# Nor may it reach over a gap between two pieces of the texture, where there is no coat at all.
			keep = keep and all((under(me.vertices[i + a].co.lerp(me.vertices[i + b].co, u)) - at4[a].lerp(at4[b], u)).length < 0.2 * (at4[a] - at4[b]).length + 0.003 for a in range(4) for b in range(a) for u in (0.25, 0.5, 0.75))
			if keep:
				new.update((i + j, q) for j, q in enumerate(at4))
			else:
				lost.append(i)
		for p in me.polygons:
			for li, v in zip(p.loop_indices, p.vertices):
				if v in new:
					uv[li].uv = new[v]
		return lost

	def drop(self, ob, n0, lost):
		"""Takes the blades that start at the vertices lost off the mesh."""
		me = ob.data
		gone = {i + j for i in lost for j in range(4)}
		kept = [i for i in range(len(me.vertices)) if i not in gone]
		at = {v: i for i, v in enumerate(kept)}
		faces = [p for p in me.polygons if p.vertices[0] not in gone]
		loops = [li for p in faces for li in p.loop_indices]
		new = bpy.data.meshes.new(me.name)
		new.from_pydata([me.vertices[i].co[:] for i in kept], [], [tuple(at[v] for v in p.vertices) for p in faces])
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array([me.uv_layers.active.data[li].uv[:] for li in loops], np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set([me.corner_normals[li].vector[:] for li in loops])
		ob.data, self.roots = new, self.roots[kept]

	def light(self, me, n0, normals, share=1.0):
		"""Lights the blades like the coat under them (share of it), or each shows as a light and a dark chip. normals: the
		corners' normals as grown."""
		body = [p for p in me.polygons if p.vertices[0] < n0 and self.kind[p.vertices[0]] == BODY]
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in body])
		for p in me.polygons:
			if p.vertices[0] < n0:
				continue
			for li, vi in zip(p.loop_indices, p.vertices):
				at, _, i, _ = skin.find_nearest(me.vertices[vi].co)
				w = poly_3d_calc([me.vertices[j].co for j in body[i].vertices], at)
				n = sum((k * Vector(normals[q]) for k, q in zip(w, body[i].loop_indices)), Vector())
				normals[li] = (n.normalized() * share + Vector(normals[li]) * (1 - share)).normalized()[:]
		me.normals_split_custom_set(normals)

	def load(self, path, loc, yaw):
		"""For the pictures: back faces hidden, as in Roblox."""
		out = super().load(path, loc, yaw)
		for m in bpy.data.materials:
			if m.use_nodes and m.use_backface_culling:
				fur_locks.cull(m)
		return out

	def skin(self, ob, arm):
		"""Blades of fur move with the skin at their root, horns with the head, teeth with their jaw; then the mouth is shut."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices])
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		w = np.where(self.kind == BODY, self.jaw_w(self.roots / self.K)["Jaw"], 0.0)
		for kinds, bone in (((HORN, UPPER), "Head"), ((LOWER, TONGUE), "Jaw")):
			i = np.nonzero(np.isin(self.kind, kinds))[0]
			ob.vertex_groups[bone].add(i.tolist(), 1.0, "REPLACE")
			w[i] = bone == "Jaw"
		w[self.regions(self.roots) != "head"] *= np.isin(self.kind, (LOWER, TONGUE))[self.regions(self.roots) != "head"]
		me.vertices.foreach_set("co", (self.shut(co / self.K, w) * self.K).astype(np.float32).ravel())
		me.update()

	# -- clips --
	def gait_target(self, clip, g, leg, t, P):
		"""The hocks stay open: a hind foot never comes closer to the hip than HOCK allows."""
		F, th = super().gait_target(clip, g, leg, t, P)
		if leg["front"]:
			return F, th
		a, b = self.rig.length[leg["up"]], self.rig.length[leg["lo"]]
		near = math.sqrt(a * a + b * b - 2 * a * b * math.cos(math.radians(self.HOCK[clip])))
		S = self.shoulder(P, leg)
		d = (F - S).length
		soft = 0.05
		if d < near + 6 * soft and (t - g["phase"][leg["key"]]) % 1.0 > g["duty"]:
			G = S + (F - S) * ((near + soft * math.log1p(math.exp((d - near) / soft))) / d)
			F = Vector((F.x, G.y, max(G.z, leg["fet"].z * 0.96)))
		return F, th

	def body(self, clip, t, f):
		"""As every hoofed animal, but the head swings less from side to side over the grass: the horns need the room."""
		b = super().body(clip, t, f)
		if clip == "Graze":
			G, chew = self.GRAZE, math.sin(TAU * 8 * t)
			lift, tear = pulse(t, 0.62, 0.2), pulse(t, 0.2, 0.04) + pulse(t, 0.36, 0.04)
			b["Neck"] = (Rz(2 * math.sin(TAU * t)) @ Rx(G["neck"] + 5 * lift + 2.5 * tear), Vector((0, *G["slide"])))  # the neck slides out on the shoulders, so the forelegs stay straight
			b["Head"] = (Rz(math.sin(TAU * (t + 0.1))) @ Ry(1 * math.sin(TAU * 2 * t)) @ Rx(G["head"] - 3 * lift + 5 * tear + 1.2 * chew), None)
			b["Jaw"] = (Ry(4 * math.sin(TAU * (8 * t + 0.25))) @ Rx(-4 - 4 * chew), None)  # chews round, not just up and down
		else:  # it never gapes
			b["Jaw"] = (Rx(self.GAPES.get(clip, 0.7) * math.degrees(b["Jaw"][0].to_euler().x)), None)
		return b

	def swish(self, t):
		"""A short tail only flicks."""
		q = pulse(t, 0.3, 0.07) + 0.8 * pulse(t, 0.78, 0.06)
		w = lambda p: math.sin(TAU * t * 12 - p)
		return 13 * q * w(0), 13 * q * w(0.8), 12 * q * w(1.6)

	def gallop(self, clip, t, s, c, put):
		"""A strong, level gallop, the heavy head carried steady."""
		fast = clip == "Flee"
		A = 1.2 if fast else 0.9
		put(Rx(A * 6.5 * c(0.06)), Rx(-3.4 * A * c(0.25)), Rx(2.4 * A * c(0.2)), Rx((-15 if fast else -8) + A * 5 * c(0.22)), Rx((11 if fast else 5) - A * 4 * c(0.3)), -3 if fast else -1,
			(Rx(20 + 5 * c(0.3)),) * 2 if fast else (Rx(6 + 5 * c(0.3)),) * 2, (Rx(-22 - 6 * c(0.4)), Rx(-8 - 6 * c(0.5)), Rx(-4 - 6 * c(0.6))), at=(0, 0.02 + 0.055 * A * c(0.86)))

	def startle(self, w, f, put):
		"""Throws its head up, rises a little on its hind legs, drops with the chin tucked and butts, and shakes it off."""
		q = lambda *p: spline(f, p)
		pitch = q((0, 0), (3, -3), (7, 14), (11, 27), (14, 25), (17, 4), (19, -4), (22, -2), (27, 1), (33, 0))
		y = q((0, 0), (3, -0.03), (8, -0.06), (13, -0.02), (17, 0.07), (19, 0.1), (23, 0.02), (28, 0), (33, 0))
		z = q((0, 0), (3, -0.03), (7, 0.03), (11, 0.12), (14, 0.11), (17, 0), (19, -0.02), (23, -0.01), (28, 0), (33, 0))
		neck = q((0, 0), (3, 10), (8, 6), (13, -4), (16, -22), (19, -40), (21, -26), (25, 6), (29, 2), (33, 0))
		head = q((0, 0), (3, 4), (8, -10), (13, -22), (17, -26), (19, -12), (22, -4), (26, 4), (33, 0))
		shake = q((0, 0), (20, 0), (22, 1), (27, 0.7), (31, 0), (33, 0)) * math.sin(TAU * f / 4.5)
		ear = q((0, 0), (3, -12), (9, 24), (20, 28), (28, 4), (33, 0))
		put(Rx(pitch), Rx(q((0, 0), (11, 4), (18, -4), (25, 0), (33, 0))), Rx(q((0, 0), (11, 4), (18, -5), (25, 0), (33, 0))), Rz(4 * shake) @ Rx(neck), Rz(3 * shake) @ Ry(9 * shake) @ Rx(head),
			-9 * pulse(w, 0.2, 0.12), (Rx(ear), Rx(ear)), (Rx(-28 * pulse(w, 0.35, 0.3)), Rx(-14 * pulse(w, 0.38, 0.3)), None), at=(y, z))

	def startle_leg(self, w, f, key, leg, P):
		rest = self.plant(leg, 0, 0, self.shoulder(P, leg))
		if not leg["front"]:
			return rest
		d = 0.0 if key == "FL" else 1.2
		p = math.sin(TAU * (f - 7 - d) / 7)
		up = step((f - 4.5 - d * 0.5) / 4) * (1 - step((f - 13.5 - d * 0.4) / 3.6))
		return self.lerp_leg(rest, self.hang(P, leg, 0.26 + 0.05 * p, -0.66 + 0.04 * p, -62 + 14 * p), up)

	def buck(self, w, put):
		"""Hops from the fore to the hind feet and tosses its horns from side to side, twice a turn up and down."""
		s = lambda n, ph=0.0: math.sin(TAU * (n * w + ph))
		pitch = 0.62 * curve(w, (0, 7), (0.12, 11), (0.3, -20), (0.42, -26), (0.58, -6), (0.74, 13), (0.86, 15), (1, 7))
		y = curve(w, (0, -0.02), (0.3, 0.06), (0.45, 0.06), (0.62, 0), (0.8, -0.05), (1, -0.02))
		z = curve(w, (0, -0.045), (0.12, -0.06), (0.3, 0.08), (0.42, 0.1), (0.58, -0.02), (0.66, -0.06), (0.84, -0.03), (1, -0.045))
		kick = curve(w, (0, 0), (0.24, 0), (0.4, 1), (0.48, 0.85), (0.6, 0), (1, 0))
		put(Rx(pitch) @ Rz(7 * s(1, 0.05)) @ Ry(4 * s(1, -0.1)), Rx(-4 * kick) @ Rz(-4 * s(1, 0.05)), Rz(-5 * s(1, 0.05)) @ Ry(-4 * s(1, -0.1)),
			Rz(4 * s(1, 0.2)) @ Rx(-14 + 15 * s(2, 0.12)), Rz(7 * s(1, 0.12)) @ Ry(-13 * s(1, 0.14)) @ Rx(-9 + 12 * s(2, 0.02)), -8 - 6 * s(2, 0.3),
			(Rx(26 + 8 * s(2)), Rx(26 - 8 * s(2))), (Rx(-24 - 18 * kick) @ Rz(14 * s(2)), Rx(-10 * kick) @ Rz(12 * s(2, -0.14)), Rz(12 * s(2, -0.28))), at=(y, z))


if __name__ == "__main__":
	main(BighornSheep)
