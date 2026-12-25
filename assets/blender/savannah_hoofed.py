"""The zebra and the gazelle: one hoofed rig and set of clips, two bodies and coats.

Run zebra.py or gazelle.py (options in zone8_common.py). Lengths below are in design units (metres of a real
horse, as in horse.py), scaled by K into studs. Angles are degrees.

Clips (24 fps): Idle 72, Walk 24 (four-beat), Run (gallop / bounding), Graze 96 (cropping and chewing),
Startle (zebra: a full rear; gazelle: a stiff-legged pronk), Flee (flat-out), Struggle 24 (bucking and kicking
out behind), Exhausted 72 (head low, flanks heaving), Squint 48.
Ground speeds of Walk, Run and Flee in studs per second: zebra 3.8, 18, 25; gazelle 3.2, 19, 28.
"""

from __future__ import annotations

import math
import os

import bpy  # (first: it brings bmesh and mathutils)
import bmesh
import numpy as np
from mathutils import Vector

from zone6_common import (BODY, OUT_ANIMALS, OUT_PREV, Part, Rx, Ry, Rz, _len, const_w, ease, fur_strands, laplacian_smooth, mix, pulse, render, render_setup, rgb, rot2, rot_x, sd_ellipsoid, sd_polyline,
	sd_roundcone, smin, smoothstep, spline, surface_nets, unit, camera)
from zone8_common import SIDES, TAU, Zone8Animal
from zone7_common import paint_sclera


def ramp(x, a, b):
	return np.clip((x - a) / (b - a), 0.0, 1.0)


def step(x):
	return ease(min(max(x, 0.0), 1.0))


def curve(x, *keys):
	"""Cosine-eased curve through (x, value) keys: holds still at every key."""
	for (a, u), (b, v) in zip(keys, keys[1:]):
		if x <= b:
			return u + (v - u) * step((x - a) / max(b - a, 1e-9))
	return keys[-1][1]


def frame_of(axis, front=(0, 1, 0)):
	"""Local axes (columns x, y, z) with z along axis and y as near to front as it goes."""
	z = np.array(axis, float)
	z /= np.linalg.norm(z)
	x = np.cross(np.array(front, float), z)
	x /= np.linalg.norm(x)
	return np.stack([x, np.cross(z, x), z], 1)


def sd_hoof(P, cx, cy, h, rb, rt, rr, lean=0.35):
	"""A hoof: a cone cut off at the top, its wall sloping forwards to the toe."""
	z = P[:, 2]
	u = np.clip(z / h, 0, 1)
	r = rb + (rt - rb) * u
	dxy = np.hypot((P[:, 0] - cx) * 1.12, P[:, 1] - cy + lean * h * (u - 0.3)) - r + rr
	dz = np.abs(z - h / 2) - h / 2 + rr
	return np.hypot(np.maximum(dxy, 0), np.maximum(dz, 0)) + np.minimum(np.maximum(dxy, dz), 0) - rr


def sd_bone(P, a, b, r1, r2, w=1.0):
	"""A round cone from a to b, w times as wide (x) as it is deep."""
	q = P.copy()
	x0 = a[0] + (b[0] - a[0]) * np.clip((P[:, 2] - a[2]) / (b[2] - a[2] or 1e-9), 0, 1)
	q[:, 0] = (P[:, 0] - x0) / w
	return sd_roundcone(q, (0, *a[1:]), (0, *b[1:]), r1, r2) * min(w, 1.0)


class Loft:
	"""A body drawn as its side view and widths: keys (s, top, bottom, half width, exponent, widest) along an axis from o
	at `ang` degrees above +Y. top and bottom are heights above the axis, exponent 2 is an oval section and more is squarer,
	widest is where the section is widest (0 bottom, 1 top). Lengths are times `scale`; ends: rounding of the two ends."""

	def __init__(self, o, ang, keys, ends=(0.1, 0.1), scale=1.0):
		a = math.radians(ang)
		self.o, self.d, self.n = np.array([0, *o], float), np.array([0, math.cos(a), math.sin(a)]), np.array([0, -math.sin(a), math.cos(a)])
		K = np.array(keys, float)
		self.s = np.linspace(K[0, 0], K[-1, 0], 240)
		self.v = [np.array([spline(x, list(zip(K[:, 0], K[:, i]))) for x in self.s]) for i in range(1, 6)]
		self.ends, self.scale = ends, scale

	def at(self, P):
		q = (P - self.o) / self.scale
		return q @ self.d, q @ self.n, np.abs(q[:, 0])

	def __call__(self, P):
		s, u, x = self.at(P)
		top, bot, w, n, m = (np.interp(s, self.s, v) for v in self.v)
		c = bot + (top - bot) * m
		h = np.where(u > c, top - c, c - bot)
		X, U = np.maximum(x / w, 1e-4), np.maximum(np.abs(u - c) / h, 1e-4)
		rho = (X ** n + U ** n) ** (1 / n)
		g = np.sqrt((X ** (n - 1) / w) ** 2 + (U ** (n - 1) / h) ** 2) * rho ** (1 - n)
		d = (rho - 1) / g
		d = -smin(-d, s - self.s[0], self.ends[0])
		return -smin(-d, self.s[-1] - s, self.ends[1]) * self.scale


def noise(Q, seed=0):
	"""Smooth value noise, -1..1, one bump per unit of Q."""
	i = np.floor(Q).astype(np.int64)
	f = Q - i
	f = f * f * (3 - 2 * f)
	out = np.zeros(len(Q))
	for c in np.ndindex(2, 2, 2):
		k = i + np.array(c)
		h = (k[:, 0] * 73856093) ^ (k[:, 1] * 19349663) ^ (k[:, 2] * 83492791) ^ (seed * 2654435761)
		h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
		h = ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
		out += h * np.prod(np.where(c, f, 1 - f), axis=1)
	return 2 * out - 1


def leaf(P, a, R, L, prof):
	"""An ear in its own frame: (across, forwards, share of the length) of each point, half width and half depth there."""
	q = (P - a) @ R
	t = q[:, 2] / L
	w, h = (np.interp(t, prof[0], v) for v in prof[1:])
	return q[:, 0], q[:, 1], t, w, h


def sd_leaf(P, a, R, L, prof, cup=0.74):
	"""A cupped ear: a leaf of the given half widths and depths, hollowed from the front."""
	x, y, t, w, h = leaf(P, a, R, L, prof)
	d = (np.sqrt((x / w) ** 2 + (y / h) ** 2) - 1) * np.minimum(w, h)
	d = np.maximum(d, np.maximum(-0.16 - t, t - 1) * L)  # the root is sunk into the head
	hollow = np.clip(np.minimum((t - 0.16) / 0.2, (0.97 - t) / 0.2), 0.02, 1)
	cw, ch = w * cup * np.sqrt(hollow), h * 1.05 * hollow
	c = (np.sqrt((x / cw) ** 2 + ((y - h) / ch) ** 2) - 1) * np.minimum(cw, ch)
	return np.maximum(d, -c)


class Hoofed(Zone8Animal):
	K = 3.0
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 33, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	# reach: how far ahead of its rest spot a foot lands; heel: how far it has rolled onto its toe at lift-off
	# (front, back); SPEED is what the clips are made for, exc follows from it.
	SPEED: dict[str, float] = {}
	STAND = -0.012  # the body settles this much below the rest pose, so the legs never lock
	# -- skeleton (y, z) --
	HEAD0, HEAD_ANG, HS = (1.16, 1.78), -50.0, 1.0
	NECK_BASE, POLL = (0.62, 1.2), (1.1, 1.8)
	BACK_Z = 1.3
	FX, BX = 0.155, 0.155
	FRONT = dict(top=(0.57, 1.12), joint=(0.586, 0.48), foot=(0.578, 0.16), ground=0.612)
	BACK = dict(top=(-0.49, 1.2), joint=(-0.738, 0.525), foot=(-0.73, 0.16), ground=-0.69)
	HOOF = (0.1, 0.07, 0.057)  # height, radius at the sole and at the top
	TAIL = ((-0.74, 1.4), (-0.86, 1.25), (-0.9, 0.95), (-0.9, 0.5))
	EAR = dict(at=(-0.025, 0.098, 0.062), axis=(0.24, 0.16, 1.0), length=0.2)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		a = math.radians(self.HEAD_ANG)
		self.H0 = np.array([0, *self.HEAD0])
		self.HD = np.array([0, math.cos(a), math.sin(a)])
		self.HF = np.array([0, -math.sin(a), math.cos(a)])
		self.HR = rot_x(self.HEAD_ANG)
		self.TOE, self.HEEL = self.HOOF[1] * 0.92 * k, -self.HOOF[1] * 0.92 * k
		self.SOLE, self.SHIFT_MAX = 0.13 * k, 0.05 * k
		self.GAITS = {c: dict(g, exc=self.SPEED[c] * g["duty"] * self.CLIPS[c] / 24) for c, g in self.GAITS.items()}
		super().__init__(voxel_scale)

	# -- anatomy --
	def hp(self, t, f=0.0, x=0.0):
		"""Point in the head frame: t down the face, f out of the forehead."""
		return self.H0 + (self.HD * t + self.HF * f + np.array([x, 0, 0])) * self.HS

	def eye_at(self, t, f):
		"""(y, z) of a point in the head frame, for what is set before the frame is."""
		a = math.radians(self.HEAD_ANG)
		return np.array(self.HEAD0) + self.HS * np.array([math.cos(a) * t - math.sin(a) * f, math.sin(a) * t + math.cos(a) * f])

	def head_coords(self, P):
		q = (P - self.H0) / self.HS
		return q @ self.HD, q @ self.HF, P[:, 0] / self.HS

	def ear(self, s):
		E = self.EAR
		t, f, x = E["at"]
		eb = self.hp(t, f, s * x)
		d = np.array([s * E["axis"][0], *E["axis"][1:]], float)
		d /= np.linalg.norm(d)
		return eb, eb + d * E["length"], frame_of(d, (s * E.get("turn", 0.0), 1, 0))

	def bones(self):
		z, nb, po = self.BACK_Z, self.NECK_BASE, self.POLL
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.12, z), (0, -0.52, z + 0.04), "Root"),
			"Spine": ((0, -0.12, z + 0.02), (0, 0.24, z + 0.05), "Hips"),
			"Chest": ((0, 0.24, z + 0.05), (0, *nb), "Spine"),
			"Neck": ((0, *nb), (0, *po), "Chest"),
			"Head": ((0, *po), tuple(self.hp(0.9, -0.1)), "Neck"),
			"Jaw": (tuple(self.hp(0.36, -0.2)), tuple(self.hp(0.95, -0.2)), "Head"),
		}
		for s, sx in SIDES.items():
			a, b, _ = self.ear(sx)
			B["Ear" + s] = (tuple(a), tuple(b), "Head")
		for fb, L, par, x in (("F", self.FRONT, "Chest", self.FX), ("B", self.BACK, "Hips", self.BX)):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = ((sx * x, *L["top"]), (sx * x, *L["joint"]), par)
				B[n + "Lower"] = ((sx * x, *L["joint"]), (sx * x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((sx * x, *L["foot"]), (sx * x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = ((0, *self.TAIL[i]), (0, *self.TAIL[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		k = self.K
		return {n: (tuple(float(v) * k for v in h), tuple(float(v) * k for v in t), p) for n, (h, t, p) in B.items()}

	def torso_w(self, P):
		y = P[:, 1]
		wh, wc = ramp(-y, 0.05, 0.5), ramp(y, 0.05, 0.45)
		return {"Hips": wh, "Spine": 1 - wh - wc, "Chest": wc}

	def neck_w(self, P):
		a, b = np.array([0, *self.NECK_BASE]), np.array([0, *self.POLL])
		s = (P - a) @ (b - a) / ((b - a) @ (b - a))
		w, h = smoothstep(-0.05, 0.5, s), 0.55 * smoothstep(0.78, 1.08, s)
		return {"Chest": 1 - w, "Neck": w - h, "Head": h}

	def limbs(self, add, R):
		"""Legs from the elbow and stifle down. R: radii of the forearm (at the elbow, above the knee), knee, cannon, fetlock,
		gaskin (at the stifle, above the hock), hock, hind cannon; `w`: width of the shanks against their depth."""
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		bone = lambda *a: lambda P: sd_bone(P, *a)
		hh, hb, ht = self.HOOF
		w = R["w"]
		for fb, L, x0 in (("F", self.FRONT, self.FX), ("B", self.BACK, self.BX)):
			for s, sx in SIDES.items():
				n, x = f"Leg{fb}{s}_", sx * x0
				up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
				(ty, tz), (jy, jz), (fy, fz), g = L["top"], L["joint"], L["foot"], L["ground"]

				def along(P, jz=jz, fz=fz, up=up, lo=lo, ho=ho):
					"""Shank skin: bends over a hand's width at the joint and the fetlock."""
					z = P[:, 2]
					wu, wh = smoothstep(jz - 0.06, jz + 0.06, z), smoothstep(fz + 0.045, fz - 0.045, z)
					return {up: wu, ho: wh, lo: 1 - wu - wh}
				if fb == "F":
					a1, a2 = R["arm"]
					ez = L["elbow"]
					add("forearm", bone((x * 1.04, ty - 0.005, ez), (x, jy, jz + 0.07), a1, a2, 0.82), 0.06, along, "leg")
					add("extensor", ell((x * 1.08, ty + a1 * 0.42, ez - 0.05), (a1 * 0.55, a1 * 0.6, 0.12), rot_x(-3)), 0.05, along, "leg")
					k = R["knee"]
					add("knee", ell((x, jy + 0.004, jz), (k * 0.92, k * 1.02, k * 1.42)), 0.03, along, "leg")
					add("pisiform", ell((x, jy - k * 0.85, jz + k * 0.35), (k * 0.45, k * 0.45, k * 0.6)), 0.03, along, "leg")
					c = R["cannon"]
				else:
					g1, g2 = R["gaskin"]
					(sy, sz), k = L["stifle"], R["hock"]
					add("gaskin", bone((x * 1.02, sy, sz), (x, jy + 0.02, jz + 0.07), g1, g2, 0.76), 0.07, along, "leg")
					add("tendon", bone((x, sy - g1 * 1.15, sz - 0.06), (x, jy - k * 0.86, jz + k * 0.9), g2 * 0.62, k * 0.36, 0.8), 0.035, along, "leg")
					add("hock", ell((x, jy + 0.002, jz), (k * 0.86, k * 1.0, k * 1.3)), 0.035, along, "leg")
					add("point", ell((x, jy - k * 0.86, jz + k * 0.85), (k * 0.46, k * 0.5, k * 0.7)), 0.03, along, "leg")
					c = R["shank"]
				f = R["fet"]
				add("cannon", bone((x, jy, jz - 0.03), (x, fy, fz + 0.03), c * 1.1, c, w), 0.03, along, "leg")
				add("fetlock", ell((x, fy, fz), (f * 0.86, f, f * 1.05)), 0.03, along, "leg")
				add("ergot", ell((x, fy - f * 0.5, fz - f * 0.35), (f * 0.62, f * 0.62, f * 0.62)), 0.02, along, "leg")
				add("pastern", bone((x, fy + 0.004, fz - 0.015), (x, g - 0.02, hh * 0.9), f * 0.8, ht * 0.92, 0.9), 0.025, const_w(**{ho: 1}), "leg")
				add("hoof", (lambda x, g: lambda P: sd_hoof(P, x, g, hh, hb, ht, 0.012))(x, g), 0.01, const_w(**{ho: 1}), "hoof")

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			K = self.K
			if not callable(bones):
				bones = const_w(**bones)
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=0.026 * K))
		self.shape(add)
		return out

	def shape(self, add):
		raise NotImplementedError

	HAND = ("horn", "mane")  # parts that extra() builds; here they only give their skin weights and region

	def sdf(self, P):
		full = self.PARTS
		self.PARTS = [p for p in full if p.name not in self.HAND]
		try:
			return super().sdf(P)
		finally:
			self.PARTS = full

	def jaw_w(self, P):
		"""The lower jaw: below the mouth line, more and more towards the chin."""
		t, f, _ = self.head_coords(P)
		w = smoothstep(0.35, 0.7, t) * smoothstep(0.02, -0.03, f - np.interp(t, *self.MOUTH))
		return {"Head": 1 - w, "Jaw": w}

	def uv_scale(self, c):
		t, f, _ = self.head_coords(c[None] / self.K)
		return 1.6 if t[0] > 0.0 and f[0] > -0.55 else 1.0

	def torso_shade(self, col, N):
		nz = N[:, 2]
		return col * (0.95 + 0.06 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.9, nz))[:, None]

	def paint_ears(self, col, P, N, region, back, inner, tip, line, rim=0.0, lines=0.0):
		"""Dark tip and (rim) edges; inside a shaded hollow, with (lines) soft dark lines running up it."""
		for sx in SIDES.values():
			a, b, R = self.ear(sx)
			x, y, t, w, h = leaf(P, a, R, self.EAR["length"], self.EAR["prof"])
			rho = np.abs(x) / w
			front = smoothstep(-0.05, 0.35, N @ R[:, 1])
			ins = smoothstep(0.95, 0.72, rho) * front * smoothstep(0.12, 0.3, t) * smoothstep(0.97, 0.86, t)
			c = mix(np.tile(back, (len(P), 1)), tip, smoothstep(0.7, 0.9, t))
			c = mix(c, tip, rim * smoothstep(0.55, 0.85, rho) * smoothstep(0.15, 0.4, t))
			fill = mix(np.tile(inner, (len(P), 1)), line, np.clip(0.85 * smoothstep(0.62, 0.15, t) + 0.35 * smoothstep(0.75, 0.2, rho) * smoothstep(0.95, 0.6, t), 0, 0.9))
			for k in (-0.42, 0.0, 0.42):
				fill = mix(fill, line, lines * smoothstep(0.17, 0.04, np.abs(x / w - k * (1.15 - 0.5 * t))) * smoothstep(0.2, 0.4, t) * smoothstep(0.88, 0.62, t))
			c = mix(c, fill, ins)
			mine = (region == "ear") & (P[:, 0] * sx > 0)
			col[mine] = mix(col, c, smoothstep(-0.05, 0.1, t))[mine]
		return col

	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1), lying back along the body, up the neck's flow and down the legs, and crease shading (0..1);
		the same for every colour."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = P / self.K
			flow = np.tile([0.0, -1.0, -0.45], (len(q), 1))
			flow[(q[:, 1] > self.NECK_BASE[0] - 0.05) & (q[:, 2] > self.NECK_BASE[1])] = (0, -0.55, -1)
			flow[np.isin(region, ["leg", "tail"]) | (q[:, 2] < 0.66)] = (0, -0.15, -1)
			flow[region == "head"] = -self.HD + 0.35 * self.HF
			flow[np.isin(region, ["ear", "mane"])] = (0, -0.3, 1)
			fine = 0.6 * fur_strands(q, N, flow, 0.011, 0.075) + 0.5 * fur_strands(q, N, flow, 0.03, 0.2)
			cache[len(P)] = fine, self.occlusion(P, N, (0.1, 0.25, 0.5))
		return cache[len(P)]

	def paint_muzzle(self, col, P, dark, line, nostril, size, mouth):
		"""Nostrils (a slanting drop) and the mouth line from its corner at `mouth` to the lips, in the head frame."""
		t, f, x = self.head_coords(P)
		x = np.abs(x)
		dt, df = t - nostril[0], f - nostril[1]
		n = np.sqrt(((dt + 0.5 * df) / 1.5) ** 2 + (df - 0.35 * dt) ** 2 + ((x - nostril[2]) * 0.6) ** 2)
		col = mix(col, dark, 0.95 * smoothstep(size, size * 0.6, n))
		m = np.abs(f - np.interp(t, *self.MOUTH))
		return mix(col, line, 0.85 * smoothstep(0.014, 0.006, m) * smoothstep(mouth - 0.02, mouth + 0.03, t))

	def extra(self):
		"""Meshes (verts, faces) of the right half that are built by hand, not from the distance field."""
		return []

	def build_mesh(self):
		"""The right half, thinned out and mirrored, so that both halves can share the same texels."""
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
		for ev, ef in self.extra():
			F += [tuple(len(V) + i for i in f) for f in ef]
			V += [tuple(float(x) for x in v) for v in ev]
			kind += [BODY] * len(ev)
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
		self.side = np.array(["" if k == BODY else "R" if i < n else "L" for i, k in enumerate(k)])
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F + [tuple(other[i] for i in f[::-1]) for f in F])
		assert not me.validate(), "the mesh has doubled faces"
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def unwrap(self, ob):
		V, F, kind = self.half
		me = bpy.data.meshes.new("Half")
		me.from_pydata(V, [], F)
		half = bpy.data.objects.new("Half", me)
		bpy.context.scene.collection.objects.link(half)
		self.unwrap_half(half, kind)
		uv = me.uv_layers.active.data
		to = ob.data.uv_layers.new(name="UVMap").data
		n = len(F)
		for p, q, r in zip(me.polygons, list(ob.data.polygons)[:n], list(ob.data.polygons)[n:]):
			c = [uv[li].uv.copy() for li in p.loop_indices]
			for li, v in zip(q.loop_indices, c):
				to[li].uv = v
			for li, v in zip(r.loop_indices, c[::-1]):
				to[li].uv = v
		bpy.data.objects.remove(half)
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)

	SS = 2  # the texture is painted this much larger and averaged down

	def build(self, variants, tex_dir, res=None):
		self.TEX_RES = 512 * self.SS
		super().build(variants, tex_dir, res)

	def paint_all(self, raster, variant):
		img = paint_sclera(self, super().paint_all(raster, variant), raster, variant)  # white in the corners of the eye
		n, s = len(img) // self.SS, self.SS
		return img.reshape(n, s, n, s, 3).mean((1, 3))

	def unwrap_half(self, ob, kind):
		"""As in zone6_common, but tail, ears and horns are unwrapped apart from the body: the tail hangs in front
		of the rump and faces the same way, so together they would land on top of each other in the texture."""
		me = ob.data
		co = np.array([p.center[:] for p in me.polygons])
		kinds = np.array([kind[p.vertices[0]] for p in me.polygons])
		region = self.regions(co)
		region = np.where(self.on_tail(co / self.K, region), "tail", region)
		group = np.where(kinds != 0, "eye", np.where(np.isin(region, ["tail", "ear", "horn"]), region, "body"))
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for g in np.unique(group):
			me.polygons.foreach_set("select", group == g)
			me.update()
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.mesh.select_mode(type="FACE")
			bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		# The same detail everywhere (each group was packed on its own), then more for the head and the eyes.
		uv = me.uv_layers.active.data
		me.calc_loop_triangles()
		for g in np.unique(group):
			flat = real = 0.0
			for t in me.loop_triangles:
				if group[t.polygon_index] == g:
					a, b, c = (uv[li].uv for li in t.loops)
					flat += abs((b - a).cross(c - a)) / 2
					real += t.area
			k = math.sqrt(real / flat)
			for p in me.polygons:
				if group[p.index] == g:
					s = k * (1.0 if g != "eye" else 3.0 if kind[p.vertices[0]] == 1 else 1.8)
					if g == "body":
						s *= self.uv_scale(co[p.index])
					for li in p.loop_indices:
						uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	def on_tail(self, P, region):
		return region == "tail"

	def rasterize(self, ob, res, reach=5.2):
		"""The stripes run over the seams of the UV map, so texels just outside a face are painted from the point
		they would be at if the face went on, instead of taking the average of their neighbours."""
		P, N, M, K, S = super().rasterize(ob, res)
		me = ob.data
		uvd = me.uv_layers.active.data
		near = np.full((res, res), np.inf)
		for tri in me.loop_triangles:
			vi = list(tri.vertices)
			uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
			x0, y0 = np.maximum(np.floor(uv.min(0) - reach).astype(int), 0)
			x1, y1 = np.minimum(np.ceil(uv.max(0) + reach).astype(int), res - 1)
			xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
			free = ~M[ys, xs]
			e1, e2 = uv[1] - uv[0], uv[2] - uv[0]
			den = e1[0] * e2[1] - e2[0] * e1[1]
			if abs(den) < 0.05 or not free.any():
				continue
			q = np.stack([xs[free], ys[free]], 1).astype(float)
			far = np.full(len(q), np.inf)  # distance to the face, in texels
			for a, b in ((0, 1), (1, 2), (2, 0)):
				d = uv[b] - uv[a]
				s = np.clip((q - uv[a]) @ d / max(d @ d, 1e-12), 0, 1)
				far = np.minimum(far, _len(q - uv[a] - s[:, None] * d))
			at = (ys[free], xs[free])
			ok = (far < reach) & (far < near[at])
			at = (at[0][ok], at[1][ok])
			d = q[ok] - uv[0]
			l1, l2 = (d[:, 0] * e2[1] - e2[0] * d[:, 1]) / den, (e1[0] * d[:, 1] - d[:, 0] * e1[1]) / den
			L = np.stack([1 - l1 - l2, l1, l2], 1)
			C = np.clip(L, 0, 1)
			C /= C.sum(1, keepdims=True)
			L = C + (L - C) * np.minimum(1, 0.8 / np.maximum(np.abs(L - C).max(1, keepdims=True), 1e-9))  # slivers would fly off
			P[at] = L @ np.array([me.vertices[i].co[:] for i in vi])
			n = L @ np.array([me.vertices[i].normal[:] for i in vi])
			N[at] = n / np.maximum(_len(n), 1e-9)[:, None]
			near[at] = far[ok]
			K[at] = self.kind[vi[0]]
			S[at] = SIDES.get(self.side[vi[0]], 0)
		return P, N, M | np.isfinite(near), K, S

	ACTION = (("Startle", (3, 7, 11, 16, 22), "air"), ("Flee", (0, 2, 5, 7, 9), "side"), ("Struggle", (3, 7, 12, 16, 20), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def load(self, path, loc, yaw):
		if yaw == -122:  # the line-up: each animal centred on its place
			loc = (loc[0] - 0.7 * (self.HEAD0[0] + 0.55 + self.TAIL[2][0]) * self.K, *loc[1:])
		return super().load(path, loc, yaw)

	def view(self, name):
		lo, hi = np.array(self.LO), np.array(self.HI)
		c, L = (lo + hi) / 2, float(max(hi[1] - lo[1], hi[2] * 1.4))
		d = dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35), air=(1, 0.02, 0.1))[name]
		if name == "air":  # room for a leap
			L *= 1.3
		c[2] = hi[2] * dict(top=0.3, air=0.62).get(name, 0.47)
		return camera(tuple(c + unit(d) * L * 1.32), tuple(c), lens=42)

	def previews(self):
		super().previews()
		# Head, neck and shoulder, close up.
		render_setup((1200, 900), 32)
		self.load(os.path.join(OUT_ANIMALS, f"{self.SPECIES}_{self.VARIANTS[0]}.glb"), (0, 0, 0), 0)
		c = np.array((0, self.HEAD0[0] * 0.95, self.HEAD0[1] - 0.12)) * self.K
		camera(tuple(c + unit((0.86, 0.62, 0.12)) * self.K * 4.4), tuple(c), lens=85)
		render(os.path.join(OUT_PREV, f"{self.SPECIES.lower()}_close.png"))

	def paint_hooves(self, col, z, leg, hoof):
		h = self.HOOF[0]
		return mix(col, hoof * (0.85 + 0.2 * smoothstep(0, h, z))[:, None], leg * smoothstep(h + 0.008, h - 0.006, z))

	# -- legs --
	standing = False  # posing a clip in which it stands still

	def pose(self, clip, f):
		self.standing = clip in ("Idle", "Exhausted")
		return super().pose(clip, f)

	def plant(self, leg, dy=0.0, phi=0.0, S=None):
		"""Ankle and pitch with the toe on the ground dy (studs) from its rest spot and the heel lifted by phi
		degrees; lifted further when the shoulder S is too far away."""
		toe = Vector((leg["ground"].x, leg["ground"].y + self.TOE + dy, 0))
		a0 = leg["fet"] - Vector((toe.x, leg["ground"].y + self.TOE, 0))

		def F(a):
			q = rot2((a0.y, a0.z), -a)
			return toe + Vector((0, q[0], q[1]))
		a = math.radians(phi)
		slack = self.SHIFT_MAX if self.standing else 0  # standing still, the shoulder gives a little before the heel lifts
		if S is not None and (F(a) - S).length > self.reach(leg) + slack:
			lo, hi = a, a + math.radians(50)
			for _ in range(20):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if (F(mid) - S).length > self.reach(leg) + slack else (lo, mid)
			a = hi
		return F(a), -a

	def gait_target(self, clip, g, leg, t, P):
		i = 0 if leg["front"] else 1
		k, duty, E = self.K, g["duty"], g["exc"]
		td, heel = g["reach"][i] * k, g["heel"][i]
		u = (t - g["phase"][leg["key"]]) % 1.0
		if u < duty:
			s = u / duty
			return self.plant(leg, td - E * s, heel * step((s - 0.55) / 0.45), self.shoulder(P, leg))
		w = (u - duty) / (1 - duty)
		Pl = self.rig.fk(self.body_basis(clip, (t - (u - duty)) % 1.0))
		Pt = self.rig.fk(self.body_basis(clip, (t + (1 - u)) % 1.0))
		F1, th1 = self.plant(leg, td - E, heel, self.shoulder(Pl, leg))
		F0, th0 = self.plant(leg, td, 0.0, self.shoulder(Pt, leg))
		e = w * w * w * (w * (w * 6 - 15) + 10)
		F = F1.lerp(F0, e)
		F.z += g["lift"][i] * k * math.sin(math.pi * w ** (math.log(0.5) / math.log(g["peak"][i])))
		flex = math.radians(g["flex"][i])
		return F, curve(w, (0, th1), (0.32, -flex), (0.72, -flex * 0.15), (0.88, 0.14), (1, th0))

	def hang(self, P, leg, y, z, pitch):
		"""A foot held (y, z) from its shoulder, in design units."""
		return self.shoulder(P, leg) + Vector((0, y, z)) * self.K, math.radians(pitch)

	def lerp_leg(self, a, b, w):
		return a[0].lerp(b[0], w), a[1] + (b[1] - a[1]) * w

	def leg_target(self, clip, t, f, key, leg, P):
		S = self.shoulder(P, leg)
		if clip == "Idle":  # the right hind rests on its toe for a while
			w = curve(t, (0.12, 0), (0.24, 1), (0.6, 1), (0.72, 0)) if key == "BR" else 0
			return self.plant(leg, 0, 26 * w, S)
		if clip == "Graze":
			return self.plant(leg, self.GRAZE["feet"].get(key, 0) * self.K, 0, S)
		if clip == "Exhausted":
			return self.plant(leg, {"FL": 0.06, "FR": -0.02, "BL": 0.04}.get(key, 0) * self.K, 20 if key == "BL" else 0, S)
		if clip == "Startle":
			return self.startle_leg(t, f, key, leg, P)
		if clip == "Struggle":
			return self.buck_leg(t, key, leg, P)
		return None

	def startle_leg(self, t, f, key, leg, P):
		raise NotImplementedError

	KICK = dict(y=0.7, z=0.36)

	def buck_leg(self, w, key, leg, P):
		rest = self.plant(leg, 0, 0, self.shoulder(P, leg))
		if not leg["front"]:
			d = 0.0 if key == "BL" else 0.03
			air = step((w - 0.18 - d) / 0.09) * (1 - step((w - 0.53 - d) / 0.09))
			q = curve(w, (0, 0), (0.24 + d, 0), (0.39 + d, 1), (0.47 + d, 0.85), (0.6, 0), (1, 0))
			return self.lerp_leg(rest, self.hang(P, leg, -0.22 - self.KICK["y"] * q, -0.8 + self.KICK["z"] * q, -20 - 60 * q), air)
		d = 0.0 if key == "FL" else 0.05
		air = step((w - 0.66 - d) / 0.08) * (1 - step((w - 0.88 - d * 0.5) / 0.09))
		p = math.sin(TAU * (w - 0.7 - d) / 0.2)
		return self.lerp_leg(rest, self.hang(P, leg, 0.27 + 0.1 * p, -0.62 + 0.06 * p, -80 + 30 * p), air)

	# -- body motion --
	NOD = 1.0
	GRAZE = dict(hips=-2, spine=-2, chest=-6, neck=-73, head=63, drop=-0.03, feet={"FL": 0.22, "FR": 0.07})
	TIRED = dict(neck=-46, head=16)
	EAR_REST = 0.0

	def swish(self, t):
		"""Sideways angles of the three tail bones."""
		s1 = lambda p: math.sin(TAU * t - p)
		q = pulse(t, 0.5, 0.13)
		w = lambda p: math.sin(TAU * (t - 0.5) * 8 - p)
		return 5 * s1(0) + 20 * q * w(0), 6 * s1(0.6) + 18 * q * w(1), 7 * s1(1.2) + 16 * q * w(2)

	def body(self, clip, t, f):
		b = {}
		s = lambda n=1, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda d: math.cos(TAU * (t - d))
		v = lambda y, z, x=0.0: Vector((x, y, z)) * self.K

		def put(hips=None, spine=None, chest=None, neck=None, head=None, jaw=0.0, ears=None, tail=(None,) * 3, at=(0, 0), x=0.0):
			b["Hips"] = (hips, v(at[0], at[1] + self.STAND, x))
			for n, R in zip(("Spine", "Chest", "Neck", "Head", "Tail1", "Tail2", "Tail3"), (spine, chest, neck, head, *tail)):
				b[n] = (R, None)
			b["Jaw"] = (Rx(jaw), None)
			b["EarL"], b["EarR"] = (ears[0], None), (ears[1], None)
		if clip == "Idle":
			br, fl, fr = s(2), pulse(t, 0.3, 0.05) + pulse(t, 0.4, 0.04), pulse(t, 0.76, 0.05)
			look, up = 10 * s() * s() * (1 if t < 0.5 else -0.6), 0.5 - 0.5 * c(0)
			tl = self.swish(t)
			put(Ry(1.2 * curve(t, (0.12, 0), (0.24, 1), (0.6, 1), (0.72, 0))), Rx(0.5 * br), Rx(-0.6 * br),
				Rz(look) @ Rx(3 * up + 0.6 * br), Rz(0.6 * look) @ Ry(-0.25 * look) @ Rx(-3 * up + 1.5 * s(2, 0.12)), -2.5 * max(0, s(5)) * pulse(t, 0.55, 0.2),
				(Ry(-22 * fl) @ Rx(-26 * fl), Ry(22 * fr) @ Rx(-26 * fr)), tuple(Rz(a) for a in tl), at=(0, 0.004 * br))
		elif clip == "Walk":
			N = self.NOD
			put(Rx(1.2 * s(2)) @ Ry(1.6 * s()) @ Rz(1.5 * s(1, 0.05)), Rz(-1.5 * s(1, 0.05)), Rx(-0.9 * s(2)) @ Ry(-1.4 * s(1, 0.2)),
				Rz(1.8 * s()) @ Rx(-3 - 4.5 * N * s(2, 0.14)), Rx(2 + 3 * N * s(2, 0.06)), 0,
				(Rx(-4 - 4 * s(2)), Rx(-4 + 4 * s(2))), (Rz(8 * s(1, 0.19)) @ Rx(-6), Rz(9 * s(1, 0.06)), Rz(10 * s(1, -0.07))),
				at=(0, -0.012 + 0.011 * math.cos(2 * TAU * t)))
		elif clip in ("Run", "Flee"):
			self.gallop(clip, t, s, c, put)
		elif clip == "Graze":
			G = self.GRAZE
			chew, lift, tear = s(8), pulse(t, 0.62, 0.2), pulse(t, 0.2, 0.04) + pulse(t, 0.36, 0.04)
			fl = pulse(t, 0.7, 0.04)
			tl = self.swish((t + 0.15) % 1)
			put(Rx(G["hips"]), Rx(G["spine"]), Rx(G["chest"]), Rz(8 * s()) @ Rx(G["neck"] + 5 * lift + 2.5 * tear),
				Rz(5 * s(1, 0.1)) @ Ry(3 * s(2)) @ Rx(G["head"] - 3 * lift + 5 * tear + 1.2 * chew), -4 - 4 * chew,
				(Rx(-10) @ Ry(-24 * fl), Rx(-10) @ Ry(8 * fl)), tuple(Rz(a) for a in tl), at=(0, G["drop"]))
		elif clip == "Startle":
			self.startle(t, f, put)
		elif clip == "Struggle":
			self.buck(t, put)
		elif clip == "Exhausted":
			br, br2 = s(4), s(4, -0.12)
			put(Rx(0.8 + 1.1 * br) @ Ry(3 * s()), Rx(-3 * br), Rx(0.5 + 3 * br) @ Ry(-1.5 * s()),
				Rz(5 * s(1, 0.1)) @ Rx(self.TIRED["neck"] + 4.5 * br2), Rz(3 * s()) @ Rx(self.TIRED["head"] + 3 * s(4, -0.18)), -7 - 6 * max(br, 0),
				(Ry(-34) @ Rx(24 + 3 * br), Ry(34) @ Rx(24 + 3 * br)), (Rx(5) @ Rz(3 * s()), Rz(3 * s(1, -0.1)), Rz(4 * s(1, -0.2))),
				at=(-0.015, -0.012 - 0.013 * br), x=0.022 * s())
		return b

	def gallop(self, clip, t, s, c, put):
		raise NotImplementedError

	def startle(self, w, f, put):
		raise NotImplementedError

	BUCK = dict(pitch=1.0, hop=0.0, tail=-45, neck=1.0)

	def buck(self, w, put):
		"""Gather, plunge the head and fire both hind feet out behind, land, rock back with a toss of the head."""
		B = self.BUCK
		s = lambda ph: math.sin(TAU * (w + ph))
		pitch = B["pitch"] * curve(w, (0, 7), (0.12, 11), (0.3, -24), (0.42, -30), (0.58, -6), (0.74, 13), (0.86, 15), (1, 7))
		y = curve(w, (0, -0.02), (0.3, 0.08), (0.45, 0.08), (0.62, 0), (0.8, -0.06), (1, -0.02))
		z = curve(w, (0, -0.06), (0.12, -0.08), (0.3, 0.12), (0.42, 0.15), (0.58, -0.03), (0.66, -0.09), (0.84, -0.05), (1, -0.06))
		z += B["hop"] * pulse(w, 0.4, 0.2)
		kick = curve(w, (0, 0), (0.24, 0), (0.4, 1), (0.48, 0.85), (0.6, 0), (1, 0))
		tl = lambda p: 24 * math.sin(TAU * 2 * w - p)
		put(Rx(pitch) @ Rz(10 * s(0.05)) @ Ry(5 * s(-0.1)), Rx(-5 * kick) @ Rz(-5 * s(0.05)), Rz(-4 * s(0.05)) @ Ry(-4 * s(-0.1)),
			Rz(22 * s(0.15)) @ Rx(B["neck"] * curve(w, (0, 4), (0.2, 8), (0.38, -40), (0.52, -34), (0.72, 16), (0.86, 18), (1, 4))),
			Rz(-16 * s(0.05)) @ Rx(curve(w, (0, 2), (0.38, 22), (0.55, 12), (0.78, -12), (1, 2))), -14 * pulse(w, 0.78, 0.14) - 6 * pulse(w, 0.4, 0.1),
			(Ry(-16) @ Rx(48), Ry(16) @ Rx(48)), (Rx(B["tail"] * (0.3 + 0.9 * kick)) @ Rz(tl(0)), Rx(-15 * kick) @ Rz(tl(0.9)), Rz(tl(1.8))), at=(y, z))


# ---------------------------------------------------------------------------
# Zebra
# ---------------------------------------------------------------------------

class Zebra(Hoofed):
	SPECIES = "Zebra"
	VARIANTS = ["Plains", "Brown", "Golden", "Dark"]
	K = 3.0
	VOXEL = 0.036
	TRIS = 3600
	SIZE = ((1.3, 2.0), (6.9, 8.0), (5.8, 6.5))
	LO, HI = (-1.1, -4.0, -0.07), (1.1, 5.1, 6.6)
	HEAD_LOOK = (0, 0.05, -0.2, 2.9)
	# HS is the length of the head: t and f of head_coords are shares of it.
	HEAD0, HEAD_ANG, HS = (0.952, 1.877), -52.0, 0.71
	NECK_BASE, POLL = (0.55, 1.17), (0.92, 1.755)
	BACK_Z = 1.22
	FX, BX = 0.15, 0.15
	FRONT = dict(top=(0.5, 1.12), joint=(0.53, 0.49), foot=(0.52, 0.155), ground=0.552, elbow=0.8)
	BACK = dict(top=(-0.56, 1.2), joint=(-0.84, 0.515), foot=(-0.825, 0.155), ground=-0.788, stifle=(-0.585, 0.86))
	HOOF = (0.095, 0.072, 0.054)
	EAR = dict(at=(0.03, -0.03, 0.105), axis=(0.32, 0.02, 1.0), length=0.215, turn=0.45,
		prof=((-0.16, 0, 0.18, 0.5, 0.78, 0.93, 1), (0.014, 0.03, 0.038, 0.055, 0.05, 0.032, 0.015), (0.014, 0.028, 0.031, 0.031, 0.026, 0.02, 0.013)))
	TAIL = ((-0.86, 1.3), (-0.965, 1.16), (-1.02, 0.92), (-1.02, 0.46))
	MOUTH = ((0.6, 0.78, 0.9, 1.02), (-0.29, -0.215, -0.185, -0.15))  # height of the mouth line along the head
	SNOUT_Y, SNOUT_MAX = 3.9, 0.35
	START_AIR = 0.0
	SPEED = {"Walk": 3.8, "Run": 18.0, "Flee": 25.0}
	GAITS = {
		"Walk": dict(duty=0.62, reach=(0.31, 0.4), heel=(30, 26), lift=(0.12, 0.1), flex=(60, 48), peak=(0.38, 0.45),
			phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.24, reach=(0.36, 0.48), heel=(40, 36), lift=(0.34, 0.25), flex=(115, 85), peak=(0.34, 0.36),
			phase={"BL": 0.0, "BR": 0.1, "FL": 0.32, "FR": 0.42}),
		"Flee": dict(duty=0.21, reach=(0.4, 0.52), heel=(48, 42), lift=(0.35, 0.28), flex=(125, 95), peak=(0.3, 0.34),
			phase={"BL": 0.0, "BR": 0.09, "FL": 0.34, "FR": 0.43}),
	}
	BUCK = dict(pitch=1.0, hop=0.0, tail=-45, neck=0.8)
	GRAZE = dict(hips=-3, spine=-2.5, chest=-7, neck=-79, head=60, drop=-0.03, feet={"FL": 0.22, "FR": 0.07})
	NECK = dict(at=(0, 0.72 * 3, 1.46 * 3), axis=(0, 0.6, 0.8), reach=1.5)
	# The lid kit in zone6_common. The eye is dark in a dark ring, so the lids are a light grey-brown from the coat
	# and its stripes (LID_MIX of the way to the stripes), with the kit's dark lash line.
	LID_KIT = dict(cover=0.6, rise=0.17, angry=10)  # a mild frown keeps the front corner open, for its white
	LID_MIX = dict(Plains=0.3, Brown=0.3, Golden=0.45, Dark=0.3)

	def __init__(self, voxel_scale=1.0):
		self.EYE = dict(r=0.1, sink=0.6, origin=(0.06, *(self.eye_at(0.345, -0.045) * self.K)), aim=(1, 0.1, 0.05), gaze=(0.94, 0.3, 0.06))
		self.MANE = self.mane()
		super().__init__(voxel_scale)

	def shape(self, add):
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		hp, HR = self.hp, self.HR
		hs = lambda *r: tuple(np.array(r) * self.HS)
		T, NW, H = self.torso_w, self.neck_w, {"Head": 1}
		add("trunk", Loft((0, 0), 0, [
			(-0.90, 1.2, 0.98, 0.1, 2.2, 0.5), (-0.8, 1.33, 0.9, 0.2, 2.2, 0.5), (-0.62, 1.425, 0.88, 0.255, 2.2, 0.55), (-0.42, 1.445, 0.845, 0.275, 2.2, 0.52),
			(-0.2, 1.41, 0.785, 0.285, 2.2, 0.48), (0.0, 1.38, 0.74, 0.292, 2.2, 0.46), (0.2, 1.385, 0.735, 0.28, 2.2, 0.45), (0.4, 1.415, 0.75, 0.24, 2.2, 0.42),
			(0.56, 1.385, 0.79, 0.21, 2.2, 0.42), (0.7, 1.28, 0.86, 0.175, 2.2, 0.45), (0.81, 1.15, 0.95, 0.11, 2.2, 0.5)], ends=(0.1, 0.1)), 0, T, "body")
		add("withers", ell((0, 0.33, 1.375), (0.08, 0.24, 0.07), rot_x(4)), 0.08, T, "body")
		for s, sx in SIDES.items():
			fl, bl = f"LegF{s}_Upper", f"LegB{s}_Upper"
			add("shoulder", ell((sx * 0.17, 0.55, 1.1), (0.075, 0.135, 0.3), rot_x(36)), 0.07, {"Chest": 0.75, fl: 0.25}, "body")
			add("triceps", ell((sx * 0.165, 0.475, 0.92), (0.085, 0.15, 0.17), rot_x(-20)), 0.06, {"Chest": 0.45, fl: 0.55}, "body")
			add("pectoral", ell((sx * 0.085, 0.72, 0.98), (0.085, 0.11, 0.14)), 0.06, {"Chest": 0.9, fl: 0.1}, "body")
			add("croup", ell((sx * 0.13, -0.5, 1.27), (0.13, 0.26, 0.15), rot_x(-6)), 0.08, {"Hips": 0.8, bl: 0.2}, "body")
			add("quarter", ell((sx * 0.155, -0.6, 1.09), (0.145, 0.25, 0.27), rot_x(6)), 0.07, {"Hips": 0.55, bl: 0.45}, "body")
			add("ham", ell((sx * 0.135, -0.735, 0.97), (0.11, 0.145, 0.27), rot_x(-4)), 0.06, {"Hips": 0.35, bl: 0.65}, "body")
			add("stifle", ell((sx * 0.17, -0.54, 0.93), (0.09, 0.115, 0.17), rot_x(-18)), 0.07, {"Hips": 0.3, bl: 0.7}, "body")
		add("neck", Loft((0.59, 1.23), 53.13, [
			(-0.16, 0.24, -0.3, 0.19, 2.2, 0.45), (0.04, 0.262, -0.262, 0.175, 2.2, 0.45), (0.16, 0.25, -0.195, 0.15, 2.2, 0.45), (0.29, 0.232, -0.15, 0.125, 2.2, 0.42),
			(0.445, 0.208, -0.135, 0.11, 2.2, 0.42), (0.585, 0.172, -0.115, 0.1, 2.2, 0.42), (0.718, 0.1, -0.08, 0.08, 2.2, 0.45)], ends=(0.12, 0.06)), 0.1, NW, "body")
		add("head", Loft(self.HEAD0, self.HEAD_ANG, [
			(-0.07, -0.06, -0.24, 0.1, 2.4, 0.6), (0.03, 0.0, -0.34, 0.145, 2.4, 0.6), (0.15, 0.03, -0.44, 0.165, 2.5, 0.62), (0.27, 0.045, -0.495, 0.182, 2.6, 0.66), (0.36, 0.048, -0.49, 0.18, 2.6, 0.68),
			(0.47, 0.042, -0.435, 0.148, 2.6, 0.66), (0.6, 0.036, -0.355, 0.118, 2.6, 0.62), (0.72, 0.03, -0.295, 0.104, 2.6, 0.58), (0.84, 0.022, -0.262, 0.106, 2.6, 0.55),
			(0.94, -0.004, -0.244, 0.102, 2.5, 0.52), (1.02, -0.055, -0.205, 0.075, 2.3, 0.5)], ends=(0.06, 0.07), scale=self.HS), 0.055, self.jaw_w, "head")
		for sx in (-1, 1):
			add("jowl", ell(hp(0.29, -0.27, sx * 0.115), hs(0.058, 0.17, 0.175), HR), 0.045, {"Head": 0.85, "Jaw": 0.15}, "head")
			add("brow", ell(hp(0.3, 0.012, sx * 0.13), hs(0.05, 0.085, 0.035), HR), 0.03, H, "head")
			add("nostril", ell(hp(0.92, -0.065, sx * 0.075), hs(0.036, 0.062, 0.05), HR), 0.025, H, "head")
		add("chin", ell(hp(0.9, -0.235), hs(0.062, 0.075, 0.045), HR), 0.02, {"Jaw": 1}, "head")
		pts = self.MANE
		add("mane", lambda P: sd_polyline(P * np.array([1.6, 1, 1]), pts[:, :3], pts[:, 3])[0] / 1.6, 0, NW, "mane")
		for s, sx in SIDES.items():
			a, _, R = self.ear(sx)
			add("ear", lambda P, a=a, R=R: sd_leaf(P, a, R, self.EAR["length"], self.EAR["prof"]), 0.025, {"Ear" + s: 1}, "ear")
		self.limbs(add, dict(arm=(0.098, 0.055), knee=0.056, cannon=0.04, fet=0.048, gaskin=(0.108, 0.054), hock=0.06, shank=0.045, w=0.85))
		t = [(0, *p) for p in self.TAIL]
		add("tail1", lambda P: sd_roundcone(P, t[0], t[1], 0.045, 0.036), 0.05, lambda P: (lambda w: {"Tail1": w, "Hips": 1 - w})(ramp(-P[:, 1], 0.86, 0.94)), "tail")
		add("tail2", lambda P: sd_roundcone(P, t[1], t[2], 0.036, 0.03), 0.03, {"Tail2": 1}, "tail")
		add("tail3", lambda P: sd_roundcone(P, t[2], (0, -1.02, 0.7), 0.03, 0.042), 0.03, {"Tail3": 1}, "tail")
		add("tassel", ell((0, -1.02, 0.67), (0.05, 0.056, 0.24)), 0.04, {"Tail3": 1}, "tail")

	def mane(self):
		"""The upright mane as points (0, y, z) in the middle of it, and half its height, from the withers over the poll to the forehead."""
		p = [(0.34, 1.425, 0.008), (0.42, 1.475, 0.045), (0.5, 1.56, 0.075), (0.59, 1.665, 0.09), (0.702, 1.78, 0.097), (0.81, 1.875, 0.1), (0.91, 1.93, 0.088), (0.982, 1.926, 0.07), (1.032, 1.862, 0.045), (1.082, 1.742, 0.01)]
		s = np.linspace(0, len(p) - 1, 27)
		return np.array([(0, *(spline(v, [(i, q[k]) for i, q in enumerate(p)]) for k in range(3))) for v in s])

	def extra(self):
		"""The mane: a stiff brush, thick at the root, its edge cut into tufts."""
		M = self.MANE * self.K
		d = np.gradient(M[:, 1:3], axis=0)
		n = np.stack([-d[:, 1], d[:, 0]], 1) / _len(d)[:, None]
		V, F = [], []
		for i, (_, y, z, h) in enumerate(M):
			tip = h * (1.06 if i % 2 else 0.86) * (1 + 0.05 * math.sin(i * 2.3))
			for up, w in ((-1.25, 0.036), (0.1, 0.03)):
				V.append((w * self.K * min(1, h / 0.12), y + n[i, 0] * h * up, z + n[i, 1] * h * up))
			V.append((0.0, y + n[i, 0] * tip, z + n[i, 1] * tip))
		for i in range(len(M) - 1):
			for j in (0, 1):
				a, b, c, e = 3 * i + j, 3 * i + 3 + j, 3 * i + 4 + j, 3 * i + 1 + j
				F += [(a, b, c), (a, c, e)]
		return [(V, F)]

	# -- coat --
	COATS = {
		"Plains": dict(coat=rgb(250, 247, 240), mark=rgb(44, 40, 46), nose=rgb(62, 54, 58), inner=rgb(226, 200, 190), hoof=rgb(74, 66, 66), width=0.5, iris=rgb(58, 40, 32)),
		"Brown": dict(coat=rgb(248, 234, 208), mark=rgb(134, 74, 44), nose=rgb(98, 58, 44), inner=rgb(236, 200, 172), hoof=rgb(92, 72, 62), width=0.5, iris=rgb(70, 42, 26)),
		"Golden": dict(coat=rgb(253, 240, 206), mark=rgb(222, 168, 98), nose=rgb(196, 142, 106), inner=rgb(250, 214, 184), hoof=rgb(164, 134, 106), width=0.48, iris=rgb(74, 126, 172)),
		"Dark": dict(coat=rgb(226, 222, 226), mark=rgb(56, 54, 66), nose=rgb(40, 38, 46), inner=rgb(136, 118, 130), hoof=rgb(50, 47, 54), width=0.8, iris=rgb(62, 42, 34)),
	}
	# The stripes are the level lines of one field, u: metres forward along the barrel. It turns up the neck round
	# a point above the withers and down the face round the throat, and back over the haunch round the flank.
	W, PSI, RW = (0.3, 1.98), 50.0, 0.62
	T, RT = (1.0, 1.305), 0.3
	F, RF = (-0.24, 0.8), 0.4

	def path(self, P):
		y, z = P[:, 1], P[:, 2]
		u = y.copy()
		# Neck.
		dy, dz = y - self.W[0], z - self.W[1]
		a1 = math.radians(self.PSI)
		psi = np.arctan2(dy, -dz)
		n1 = np.array([math.cos(a1), math.sin(a1)])
		along = dy * n1[0] + dz * n1[1]
		neck = self.W[0] + np.where((psi < a1) & (dz < 0), psi * self.RW, a1 * self.RW + along)
		u = np.where(dy > 0, neck, u)
		# Head.
		ty, tz = self.T
		uT = self.W[0] + a1 * self.RW + (ty - self.W[0]) * n1[0] + (tz - self.W[1]) * n1[1]
		q = np.stack([y - ty, z - tz], 1)
		h = self.HD[1:]
		ahead = q @ n1
		al = np.arctan2(ahead, q @ np.array([-n1[1], n1[0]]))
		tot = a1 - math.atan2(h[1], h[0])
		head = uT + np.where(al < tot, al * self.RT, tot * self.RT + q @ h)
		u = np.where((ahead > 0) & (dy > 0), head, u)
		# Haunch and hind legs.
		dy, dz = self.F[0] - y, z - self.F[1]
		th = np.arctan2(dy, dz)
		back = self.F[0] - np.where(dz > 0, th * self.RF, math.pi / 2 * self.RF - dz)
		return np.where(dy > 0, back, u)

	def stripes(self, P, N, region):
		"""0..1 (light..dark middle) of the stripe each point is in."""
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		u = self.path(P)
		uT = float(self.path(np.array([[0, self.T[0], self.T[1] + 0.001]]))[0])
		legs = self.F[0] - math.pi / 2 * self.RF
		# Pitch: broad on the barrel and haunch, narrower up the neck, fine on the face and legs.
		g = np.linspace(-3, 3, 1201)
		p = np.interp(g, [legs - 0.45, legs - 0.08, legs + 0.3, 0.2, uT - 0.5, uT - 0.05, uT + 0.3, uT + 0.6], [0.06, 0.09, 0.15, 0.125, 0.112, 0.088, 0.066, 0.058])
		phase = np.cumsum(1 / p) * (g[1] - g[0])
		phase -= np.interp(0.1, g, phase)
		# The face: the bands slope down over the cheeks and dip into a point down the nose.
		t, f, hx = self.head_coords(P)
		on = smoothstep(-0.02, 0.14, (P[:, 1:] - np.array(self.T)) @ np.array([math.cos(math.radians(self.PSI)), math.sin(math.radians(self.PSI))])) * smoothstep(0.0, 0.2, t) * (region != "ear")
		u = u + 0.42 * self.HS * (f + 0.12) * on
		phi = np.interp(u, g, phase)
		dip = 0.13 - np.sqrt(np.minimum(np.abs(P[:, 0]), 0.13) ** 2 + 0.0004)
		phi = phi - 17 * dip * on * smoothstep(-0.05, 0.03, f)
		# Nature draws no straight lines: the bands waver a little, and more where they are broad.
		way = noise(np.stack([y * 5, z * 5, P[:, 0] * 5], 1), 11) + 0.5 * noise(np.stack([y * 13, z * 13, P[:, 0] * 13], 1), 12)
		phi = phi + 0.13 * way
		# Forelegs: level bands, joined to the shoulder's in a chevron.
		zc = 0.84
		c = np.interp(self.path(np.array([[0, 0.5, zc]]))[0], g, phase)
		pl = c + (z - zc) / np.interp(z, [0.2, 0.6, 0.95], [0.062, 0.08, 0.115]) + 0.2 * way
		w = smoothstep(1.0, 0.8, z + 0.25 * np.abs(y - 0.52)) * smoothstep(0.3, 0.4, y)
		phi = mix(phi[:, None], pl[:, None], w)[:, 0]
		tail = region == "tail"
		phi = np.where(tail, z / 0.07, phi)
		return 1 - np.abs(2 * (phi % 1.0) - 1)

	def on_tail(self, P, region):
		"""Below the dock the tail hangs so close to the rump that the nearest part is no guide."""
		low = (P[:, 2] < 1.15) & (P[:, 1] < -0.8)
		return np.where(low, (P[:, 1] < -0.945) & (np.abs(P[:, 0]) < 0.08), region == "tail")

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		P = P / self.K
		C = self.COATS[variant]
		n = len(P)
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		region = np.where(self.on_tail(P, region), "tail", np.where((region == "tail") & (z < 1.15), "body", region))
		is_leg = np.isin(region, ["leg", "hoof"])
		t, f, hx = self.head_coords(P)
		head, body = region == "head", region == "body"
		inward = -N[:, 0] * np.sign(P[:, 0])
		m = self.stripes(P, N, region) + 0.035 * strands  # the edges of the stripes are hair
		width = np.full(n, C["width"])
		dark = variant == "Dark"
		mid = smoothstep(0.42, 0.3, y) * smoothstep(-0.42, -0.3, y)
		if not dark:  # thinner towards the belly, inside the legs and by the flank
			width -= 0.5 * body * smoothstep(0.98, 0.78, z) * mid
			width -= 0.32 * (is_leg | body) * smoothstep(0.2, 0.8, inward) * smoothstep(0.95, 0.8, z)
			width -= 0.4 * smoothstep(0.14, 0.03, np.hypot(y - self.F[0], z - self.F[1]))
			width += 0.05 * (y > 0.45) * (z > 1.1) * ~head
		e = np.where(head, 0.13, np.where(is_leg, 0.12, 0.075))
		s = smoothstep(-e, e, m - (1 - width))
		belly = body * smoothstep(-0.35, -0.8, N[:, 2]) * mid
		s = np.maximum(s, 0.92 * belly) if dark else s * (1 - 0.92 * belly)
		if not dark:  # the line along the middle of the belly
			s = np.maximum(s, 0.85 * smoothstep(0.03, 0.015, x) * belly)
		# The white is not flat: warm on the back and rump, dusty low down, with a faint brown shadow stripe between the black ones.
		col = np.tile(C["coat"], (n, 1))
		warm = C["coat"] * np.array([0.93, 0.84, 0.71])
		col = mix(col, warm, 0.42 * body * smoothstep(1.0, 1.4, z) + 0.2 + 0.3 * is_leg * smoothstep(0.5, 0.15, z))
		shadow = smoothstep(0.2, 0.04, m) * smoothstep(0.35, -0.45, y) * body * smoothstep(0.85, 1.0, z)
		col = mix(col, mix(warm, C["mark"], 0.36), (0.1 if dark else 0.6) * shadow)
		col = col * (1 + 0.05 * strands)[:, None]
		col = mix(col, C["mark"] * (1 + 0.16 * strands)[:, None], s)
		# Mane: the neck's stripes carry on up it, with dark tips.
		M = self.MANE
		k = np.argmin((y[:, None] - M[None, :, 1]) ** 2 + (z[:, None] - M[None, :, 2]) ** 2, 1)
		d = np.gradient(M[:, 1:3], axis=0)
		d /= _len(d)[:, None]
		up = ((z - M[k, 2]) * d[k, 0] - (y - M[k, 1]) * d[k, 1]) / M[k, 3]
		hair = noise(np.stack([(y * d[k, 0] + z * d[k, 1]) * 90, up * 1.2, x * 0], 1), 5)
		mane = (region == "mane") * (x < 0.05)
		col = mix(col, col * (1 + 0.13 * hair)[:, None], mane * smoothstep(-0.3, 0.0, up))
		col = mix(col, C["mark"], mane * np.maximum(smoothstep(0.4, 0.62, up + 0.14 * hair), smoothstep(0.99, 1.03, y)))
		col = mix(col, C["mark"], 0.85 * body * smoothstep(0.022, 0.012, x) * smoothstep(0.4, 0.3, y) * smoothstep(0.9, 1.1, z) * (y > -0.85))  # the line down the back
		# Tail tassel, muzzle, hooves.
		col = mix(col, C["mark"] * (1 + 0.15 * strands)[:, None], (region == "tail") * smoothstep(0.99, 0.88, z))
		muz = head * smoothstep(0.735, 0.83, t + 0.12 * (f + 0.1) + 0.015 * strands)
		col = mix(col, C["nose"] * (1 + 0.1 * smoothstep(0.0, 0.8, N[:, 2]) + 0.06 * strands)[:, None], muz)
		col = self.paint_muzzle(col, P, C["nose"] * 0.35, C["nose"] * 0.45, nostril=(0.925, -0.075, 0.1), size=0.034, mouth=0.8)
		eye = np.minimum(*[_len(P - e["c"] / self.K) for e in self.eyes.values()])
		col = mix(col, mix(C["mark"], C["coat"], 0.08), head * smoothstep(0.052, 0.043, eye))
		inner = mix(C["mark"], C["inner"] * np.array([0.7, 0.52, 0.45]), 0.45)
		col = self.paint_ears(col, P, N, region, C["coat"], C["inner"], C["mark"], inner, rim=0.8, lines=0.25)
		for sx in SIDES.values():  # a dark band across the back of each ear
			a, b, R = self.ear(sx)
			q = (P - a) @ (b - a) / ((b - a) @ (b - a))
			col = mix(col, C["mark"], (region == "ear") * (P[:, 0] * sx > 0) * smoothstep(0.13, 0.07, np.abs(q - 0.42)) * smoothstep(0.1, -0.2, N @ R[:, 1]))
		col = self.torso_shade(col, N) * (1 - 0.34 * crease * ~np.isin(region, ["ear", "mane"]))[:, None]
		return self.paint_hooves(col, z, is_leg, C["hoof"])

	def eye_look(self, variant):
		blue = variant == "Golden"
		C = self.COATS[variant]
		# The iris a little inside IRIS (which the squint is measured by), for white in the corners (zone7_common.paint_sclera).
		return dict(iris=C["iris"], pupil=20 if blue else 25, ring=self.IRIS - 7, lid_rgb=mix(C["coat"], C["mark"], self.LID_MIX[variant]))

	# -- clips --
	def gallop(self, clip, t, s, c, put):
		if clip == "Run":
			put(Rx(7 * c(0.06)), Rx(-3 * c(0.25)), Rx(2.2 * c(0.2)), Rx(-9 + 8 * c(0.22)), Rx(6 - 5 * c(0.3)), -1, (Rx(-14), Rx(-14)),
				(Rx(-34 + 6 * c(0.5)), Rx(-14 + 9 * c(0.65)), Rx(2 + 12 * c(0.8)) @ Rz(6 * s())), at=(0, 0.045 + 0.075 * c(0.85)))
		else:
			put(Rx(9 * c(0.04)) @ Rz(1.5 * s()), Rx(-5.5 * c(0.25)), Rx(3.5 * c(0.2)), Rx(-16 + 8 * c(0.2)), Rx(12 - 6 * c(0.28)), -4 - 3 * c(0.3),
				(Ry(-12) @ Rx(54), Ry(12) @ Rx(54)), (Rx(-58 + 7 * c(0.5)), Rx(-18 + 10 * c(0.62)) @ Rz(6 * s()), Rx(-6 + 14 * c(0.78)) @ Rz(10 * s(1, -0.13))),
				at=(0, 0.03 + 0.085 * c(0.86)))

	def startle(self, w, f, put):
		"""A flinch, an explosive rear with two strikes of each forefoot, a heavy landing."""
		pitch = curve(w, (0, 0), (0.07, -5), (0.15, 8), (0.3, 54), (0.37, 47), (0.45, 52), (0.56, 46), (0.7, 16), (0.78, -6), (0.86, 2.5), (0.93, -0.5), (1, 0))
		y = curve(w, (0, 0), (0.07, 0.03), (0.3, -0.1), (0.58, -0.1), (0.78, -0.02), (1, 0))
		z = curve(w, (0, 0), (0.07, -0.045), (0.15, -0.06), (0.3, 0.06), (0.4, 0.03), (0.58, 0.04), (0.72, -0.05), (0.79, -0.07), (0.88, 0), (1, 0))
		up = step((w - 0.13) / 0.17) * (1 - step((w - 0.62) / 0.16))
		spook = math.sin(math.pi * min(w / 0.13, 1)) ** 2
		toss = math.sin(TAU * (w - 0.3) / 0.26) * up
		tl = lambda p: 16 * math.sin(TAU * w * 2.5 - p) * up
		put(Rx(pitch), Rx(4 * up), Rx(6 * up - 3 * spook), Rz(14 * toss) @ Rx(20 * spook - 30 * up + 8 * math.sin(TAU * (w - 0.3) / 0.17) * up),
			Rz(-10 * toss) @ Rx(-10 * spook + 14 * up), -20 * pulse(w, 0.42, 0.16), (Ry(-12 * up) @ Rx(-18 * spook + 42 * up), Ry(12 * up) @ Rx(-18 * spook + 42 * up)),
			(Rx(-40 * spook - 0.8 * max(pitch, 0) - 30 * up), Rx(-10 * up) @ Rz(tl(0)), Rx(-8 * up) @ Rz(tl(1))), at=(y, z))

	def startle_leg(self, w, f, key, leg, P):
		rest = self.plant(leg, 0, 0, self.shoulder(P, leg))
		if not leg["front"]:
			return rest
		ph = 0.0 if key == "FL" else 0.5
		p = math.sin(TAU * ((w - 0.28) / 0.17 - ph)) * step((w - 0.26) / 0.06) * (1 - step((w - 0.58) / 0.06))
		a, b, land = max(p, 0), max(-p, 0), step((w - 0.58) / 0.12)
		y, z = 0.3 + 0.22 * a - 0.05 * b, -0.5 - 0.2 * a + 0.08 * b
		air = self.hang(P, leg, y + (0.26 - y) * land, z + (-0.85 - z) * land, -95 + 55 * a + 75 * land)
		return self.lerp_leg(rest, air, step((w - 0.11) / 0.09) * (1 - step((w - 0.66) / 0.12)))


# ---------------------------------------------------------------------------
# Gazelle
# ---------------------------------------------------------------------------

class Gazelle(Hoofed):
	SPECIES = "Gazelle"
	VARIANTS = ["Thomson", "Dama", "Dark", "Golden"]
	K = 2.4
	VOXEL = 0.028
	TRIS = 3300
	SIZE = ((0.9, 2.0), (4.5, 5.4), (5.3, 6.1))
	LO, HI = (-1.0, -2.8, -0.06), (1.0, 3.5, 6.2)
	HEAD_LOOK = (0, 0.05, 0.3, 2.7)
	CLIPS = dict(Hoofed.CLIPS, Run=14, Flee=11, Startle=33)
	HEAD0, HEAD_ANG, HS = (0.6, 1.88), -33.0, 0.54
	NECK_BASE, POLL = (0.44, 1.12), (0.605, 1.76)
	BACK_Z = 1.14
	FX, BX = 0.105, 0.11
	FRONT = dict(top=(0.37, 1.08), joint=(0.402, 0.53), foot=(0.392, 0.145), ground=0.424, elbow=0.77)
	BACK = dict(top=(-0.5, 1.14), joint=(-0.74, 0.55), foot=(-0.72, 0.145), ground=-0.684, stifle=(-0.535, 0.84))
	HOOF = (0.088, 0.052, 0.036)
	TAIL = ((-0.78, 1.2), (-0.875, 1.13), (-0.91, 1.0), (-0.915, 0.82))
	EAR = dict(at=(0.03, -0.1, 0.11), axis=(0.62, -0.42, 1.0), length=0.27, turn=0.5,
		prof=((-0.16, 0, 0.14, 0.42, 0.68, 0.88, 1), (0.012, 0.025, 0.032, 0.048, 0.042, 0.022, 0.009), (0.012, 0.024, 0.027, 0.028, 0.024, 0.017, 0.01)))
	MOUTH = ((0.6, 0.76, 0.86, 1.0), (-0.24, -0.165, -0.13, -0.11))
	SNOUT_Y, SNOUT_MAX = 2.38, 0.3
	START_AIR = 1.0
	NOD = 1.3
	SPEED = {"Walk": 3.2, "Run": 19.0, "Flee": 28.0}
	GAITS = {
		"Walk": dict(duty=0.6, reach=(0.34, 0.42), heel=(32, 28), lift=(0.14, 0.12), flex=(62, 50), peak=(0.38, 0.45),
			phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.19, reach=(0.42, 0.52), heel=(44, 40), lift=(0.36, 0.24), flex=(115, 80), peak=(0.36, 0.38),
			phase={"BL": 0.0, "BR": 0.06, "FL": 0.45, "FR": 0.52}),
		"Flee": dict(duty=0.17, reach=(0.46, 0.58), heel=(50, 46), lift=(0.36, 0.26), flex=(125, 90), peak=(0.32, 0.36),
			phase={"BL": 0.0, "BR": 0.05, "FL": 0.45, "FR": 0.51}),
	}
	NECK = dict(at=(0, 0.57 * 2.4, 1.42 * 2.4), axis=(0, 0.26, 0.966), reach=1.2)
	GRAZE = dict(hips=-3, spine=-3, chest=-6, neck=-106, head=66, drop=-0.035, feet={"FL": 0.16, "FR": -0.01})
	TIRED = dict(neck=-72, head=36)
	KICK = dict(y=0.62, z=0.4)
	BUCK = dict(pitch=0.95, hop=0.16, tail=60, neck=0.9)
	# The lid kit in zone6_common. Round the dark eye is a dark rim, so the lids are pale, from the pale ring and the coat.
	LID_KIT = dict(cover=0.6, rise=0.17, angry=10)  # a mild frown keeps the front corner open, for its white

	def eye_look(self, variant):
		C = self.COATS[variant]
		lid = mix(C["pale"], C["neck"], 0.35) if variant != "Dark" else mix(C["pale"], rgb(255, 255, 255), 0.3)
		# The iris a little inside IRIS (which the squint is measured by), for white in the corners (zone7_common.paint_sclera).
		return dict(super().eye_look(variant), pupil=25, ring=self.IRIS - 7, lid_rgb=lid)


	def __init__(self, voxel_scale=1.0):
		self.EYE = dict(r=0.076, sink=0.6, origin=(0.05, *(self.eye_at(0.31, -0.065) * self.K)), aim=(1, 0.1, 0.05), gaze=(0.93, 0.34, 0.08))
		super().__init__(voxel_scale)

	def horn(self, sx, n=24):
		"""Points and radii of a horn: back in a long bow, spreading, and the tips turning up and in again."""
		p = [(0.05, 0.004, -0.045), (0.06, -0.055, 0.1), (0.082, -0.13, 0.22), (0.112, -0.215, 0.325), (0.135, -0.28, 0.41), (0.139, -0.312, 0.495), (0.119, -0.29, 0.575)]
		b = self.hp(0.225, 0.115)
		i = np.linspace(0, len(p) - 1, n)
		X, Y, Z = (np.array([spline(v, [(j, q[k]) for j, q in enumerate(p)]) for v in i]) for k in range(3))
		s = np.linspace(0, 1, n)
		return np.stack([sx * X, b[1] + Y, b[2] + Z], 1), 0.046 * (1 - s) ** 0.62 + 0.004

	RINGS = 9  # ridges on the lower three quarters of a horn

	def extra(self):
		"""The horn: a tube with a ridge for every ring."""
		m, side = 2 * self.RINGS + 6, 6
		pts, rad = self.horn(1.0, m)
		d = np.gradient(pts, axis=0)
		V, F = [], []
		for i in range(m):
			R = frame_of(d[i], (0, 1, 0))
			r = rad[i] * (1.0 if i >= 2 * self.RINGS or i % 2 else 0.86)
			for j in range(side):
				q = TAU * j / side
				V.append((pts[i] + r * (0.9 * math.cos(q) * R[:, 0] + math.sin(q) * R[:, 1])) * self.K)
		for i in range(m - 1):
			for j in range(side):
				a, b = i * side + j, i * side + (j + 1) % side
				F += [(a, b, b + side), (a, b + side, a + side)]
		F += [((m - 1) * side, (m - 1) * side + j, (m - 1) * side + j + 1) for j in range(1, side - 1)]
		return [(V, F)]

	def shape(self, add):
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		hp, HR = self.hp, self.HR
		hs = lambda *r: tuple(np.array(r) * self.HS)
		T, NW, H = self.torso_w, self.neck_w, {"Head": 1}
		add("trunk", Loft((0, 0), 0, [
			(-0.84, 1.13, 0.98, 0.06, 2.1, 0.5), (-0.74, 1.24, 0.9, 0.135, 2.1, 0.52), (-0.58, 1.315, 0.88, 0.175, 2.1, 0.55), (-0.38, 1.33, 0.86, 0.18, 2.1, 0.55),
			(-0.16, 1.312, 0.79, 0.185, 2.1, 0.5), (0.06, 1.295, 0.735, 0.19, 2.1, 0.48), (0.26, 1.3, 0.7, 0.175, 2.1, 0.46), (0.42, 1.28, 0.72, 0.15, 2.1, 0.45),
			(0.57, 1.18, 0.79, 0.115, 2.1, 0.48), (0.68, 1.05, 0.9, 0.065, 2.1, 0.5)], ends=(0.08, 0.08)), 0, T, "body")
		for s, sx in SIDES.items():
			fl, bl = f"LegF{s}_Upper", f"LegB{s}_Upper"
			add("shoulder", ell((sx * 0.115, 0.4, 1.05), (0.055, 0.105, 0.24), rot_x(28)), 0.06, {"Chest": 0.75, fl: 0.25}, "body")
			add("triceps", ell((sx * 0.112, 0.35, 0.87), (0.06, 0.11, 0.14), rot_x(-20)), 0.05, {"Chest": 0.45, fl: 0.55}, "body")
			add("quarter", ell((sx * 0.108, -0.56, 1.05), (0.1, 0.19, 0.235), rot_x(6)), 0.06, {"Hips": 0.55, bl: 0.45}, "body")
			add("ham", ell((sx * 0.1, -0.66, 0.93), (0.075, 0.115, 0.22), rot_x(-4)), 0.05, {"Hips": 0.35, bl: 0.65}, "body")
			add("stifle", ell((sx * 0.12, -0.5, 0.91), (0.065, 0.09, 0.15), rot_x(-18)), 0.06, {"Hips": 0.3, bl: 0.7}, "body")
		add("neck", Loft((0.46, 1.12), 75.0, [
			(-0.16, 0.2, -0.22, 0.115, 2.1, 0.45), (0.0, 0.215, -0.225, 0.115, 2.1, 0.45), (0.13, 0.18, -0.177, 0.098, 2.1, 0.45), (0.28, 0.125, -0.13, 0.08, 2.1, 0.45),
			(0.48, 0.105, -0.11, 0.07, 2.1, 0.45), (0.65, 0.093, -0.1, 0.066, 2.1, 0.48), (0.77, 0.045, -0.06, 0.055, 2.1, 0.5)], ends=(0.1, 0.05)), 0.09, NW, "body")
		add("head", Loft(self.HEAD0, self.HEAD_ANG, [
			(-0.06, -0.06, -0.22, 0.09, 2.3, 0.6), (0.04, 0.005, -0.32, 0.135, 2.3, 0.6), (0.14, 0.075, -0.4, 0.158, 2.4, 0.62), (0.26, 0.135, -0.43, 0.178, 2.4, 0.66), (0.35, 0.12, -0.43, 0.172, 2.4, 0.68),
			(0.46, 0.082, -0.405, 0.138, 2.4, 0.66), (0.58, 0.055, -0.355, 0.108, 2.4, 0.62), (0.7, 0.05, -0.295, 0.085, 2.4, 0.6), (0.81, 0.052, -0.245, 0.072, 2.4, 0.58),
			(0.91, 0.035, -0.205, 0.066, 2.4, 0.55), (0.99, -0.015, -0.16, 0.05, 2.2, 0.5)], ends=(0.05, 0.05), scale=self.HS), 0.04, self.jaw_w, "head")
		for sx in (-1, 1):
			add("jowl", ell(hp(0.36, -0.26, sx * 0.085), hs(0.05, 0.15, 0.14), HR), 0.03, {"Head": 0.85, "Jaw": 0.15}, "head")
			add("brow", ell(hp(0.28, 0.005, sx * 0.135), hs(0.045, 0.085, 0.035), HR), 0.02, H, "head")
			add("pedicle", ell(hp(0.2, 0.09, sx * 0.095), hs(0.085, 0.09, 0.075), HR), 0.02, H, "head")
			add("nostril", ell(hp(0.925, -0.02, sx * 0.045), hs(0.024, 0.045, 0.032), HR), 0.015, H, "head")
		for s, sx in SIDES.items():
			a, _, R = self.ear(sx)
			add("ear", lambda P, a=a, R=R: sd_leaf(P, a, R, self.EAR["length"], self.EAR["prof"]), 0.025, {"Ear" + s: 1}, "ear")
			pts, rad = self.horn(sx)
			add("horn", lambda P, pts=pts, rad=rad: sd_polyline(P, pts, rad, 0.12)[0], 0, H, "horn")
		self.limbs(add, dict(arm=(0.068, 0.036), knee=0.04, cannon=0.028, fet=0.034, gaskin=(0.082, 0.038), hock=0.043, shank=0.031, w=0.88))
		t = [(0, *p) for p in self.TAIL]
		add("tail1", lambda P: sd_roundcone(P, t[0], t[1], 0.036, 0.028), 0.04, lambda P: (lambda w: {"Tail1": w, "Hips": 1 - w})(ramp(-P[:, 1], 0.78, 0.85)), "tail")
		add("tail2", lambda P: sd_roundcone(P, t[1], t[2], 0.028, 0.026), 0.03, {"Tail2": 1}, "tail")
		add("tail3", lambda P: sd_roundcone(P, t[2], (0, -0.915, 0.84), 0.028, 0.018), 0.03, {"Tail3": 1}, "tail")

	COATS = {
		"Thomson": dict(coat=rgb(214, 142, 80), back=rgb(178, 104, 52), sand=rgb(238, 190, 130), neck=rgb(208, 134, 74), pale=rgb(255, 249, 238), band=rgb(56, 40, 36), face=rgb(66, 44, 38),
			blaze=rgb(178, 98, 54), tail=rgb(48, 36, 36), horn=rgb(120, 102, 90), ring=rgb(62, 50, 48), hoof=rgb(62, 50, 48), nose=rgb(76, 58, 57), inner=rgb(246, 226, 208), eartip=rgb(92, 58, 44)),
		"Dama": dict(coat=rgb(252, 247, 238), back=rgb(168, 76, 44), sand=rgb(252, 247, 238), neck=rgb(188, 90, 52), pale=rgb(255, 252, 246), band=None, face=rgb(160, 86, 58),
			blaze=rgb(253, 249, 242), tail=rgb(150, 72, 46), horn=rgb(112, 97, 92), ring=rgb(60, 51, 52), hoof=rgb(70, 58, 56), nose=rgb(76, 56, 54), inner=rgb(248, 224, 208), eartip=rgb(172, 84, 54)),
		"Dark": dict(coat=rgb(126, 76, 48), back=rgb(90, 52, 34), sand=rgb(152, 98, 64), neck=rgb(116, 70, 45), pale=rgb(178, 128, 92), band=rgb(48, 32, 30), face=rgb(48, 33, 32),
			blaze=rgb(222, 198, 170), tail=rgb(42, 30, 30), horn=rgb(104, 88, 84), ring=rgb(52, 43, 45), hoof=rgb(46, 37, 38), nose=rgb(40, 31, 32), inner=rgb(196, 156, 132), eartip=rgb(56, 38, 34)),
		"Golden": dict(coat=rgb(236, 176, 98), back=rgb(206, 136, 62), sand=rgb(250, 212, 148), neck=rgb(232, 168, 92), pale=rgb(255, 250, 234), band=rgb(166, 98, 48), face=rgb(164, 98, 52),
			blaze=rgb(222, 156, 78), tail=rgb(160, 98, 52), horn=rgb(184, 150, 112), ring=rgb(134, 100, 74), hoof=rgb(140, 108, 82), nose=rgb(136, 90, 70), inner=rgb(253, 230, 204), eartip=rgb(196, 134, 72)),
	}

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		P = P / self.K
		C = self.COATS[variant]
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		m = 2 * self.RINGS + 6
		horns = [sd_polyline(P, *self.horn(sx, m), 0.3) for sx in SIDES.values()]
		region = np.where((region == "horn") & (np.minimum(horns[0][0], horns[1][0]) > 0.004), "head", region)
		t, f, hx = self.head_coords(P)
		hx = np.abs(hx)
		n = len(P)
		body, leg, head = region == "body", np.isin(region, ["leg", "hoof"]), region == "head"
		inward = -N[:, 0] * np.sign(P[:, 0])
		trunk = smoothstep(0.5, 0.28, y - 0.3 * (z - 1.1))  # 1 on the barrel, 0 on the neck
		dama = variant == "Dama"
		wave = noise(np.stack([y * 9, z * 9, x * 9], 1), 7)
		fur = 0.6 * strands

		# The flank. low: where the white belly begins, just under the dark band, which climbs to the fold of the thigh.
		low = np.interp(y, [-0.45, -0.28, -0.1, 0.1, 0.25, 0.38], [0.995, 0.955, 0.915, 0.86, 0.82, 0.79]) + 0.006 * fur
		thigh = -0.365 - 0.35 * (1.0 - z)  # the front edge of the haunch
		col = np.tile(C["coat"], (n, 1))
		if dama:  # rust from the neck over the shoulders and along the back, melting into the white
			edge = np.interp(y, [-0.6, -0.3, 0.0, 0.25, 0.45], [1.36, 1.22, 1.1, 0.96, 0.78]) + 0.03 * fur + 0.02 * wave
			rust = smoothstep(edge - 0.06, edge + 0.08, z)
			rust *= 1 - smoothstep(-0.02, 0.12, t) * smoothstep(-0.6, -0.45, f)  # the face is white
			col = mix(col, mix(np.tile(C["neck"], (n, 1)), C["back"], smoothstep(1.15, 1.32, z) * trunk + 0.4 * smoothstep(0.1, -0.6, N[:, 1]) * (1 - trunk)), rust)
		else:
			over = z - low
			col = mix(col, C["neck"], 1 - trunk)
			col = mix(col, C["sand"], 0.85 * smoothstep(0.1, 0.14, over) * smoothstep(0.24, 0.15, over) * smoothstep(-0.42, -0.28, y) * smoothstep(0.34, 0.2, y) * body)
			col = mix(col, C["back"], 0.85 * smoothstep(1.12, 1.29, z + 0.03 * fur) * trunk)
			col = mix(col, C["back"], 0.55 * smoothstep(0.0, -0.8, N[:, 1]) * (1 - trunk) * ~head)  # the nape
			col = mix(col, C["sand"], 0.5 * smoothstep(0.3, 0.9, N[:, 1]) * (1 - trunk) * smoothstep(0.95, 1.15, z))  # the throat
		# Soft modelling of shoulder and haunch.
		rim = lambda cy, cz, ry, rz: np.sqrt(((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2)
		flank = body * smoothstep(0.2, 0.7, -inward)
		groove = lambda r: smoothstep(0.7, 1.05, r) * smoothstep(1.75, 1.05, r)
		shade = 0.08 * groove(rim(0.38, 1.02, 0.17, 0.27)) * smoothstep(0.36, 0.16, y)
		shade = shade + 0.09 * groove(rim(-0.54, 1.02, 0.22, 0.28)) * smoothstep(-0.5, -0.3, y)
		glow = 0.06 * smoothstep(0.75, 0.1, rim(0.38, 1.05, 0.17, 0.25)) + 0.07 * smoothstep(0.8, 0.1, rim(-0.54, 1.07, 0.22, 0.24))
		col = col * (1 + flank * (glow - shade) + 0.085 * strands + 0.03 * wave)[:, None]
		# White: the belly and between the legs, bounded by the band and by the front edge of the haunch.
		a, b = z - low, (thigh - y) * smoothstep(-0.1, 0.35, -inward) - 0.2 * smoothstep(0.1, 0.5, inward)
		c = (y - np.interp(z, [0.6, 0.72, 0.8, 0.9], [0.18, 0.24, 0.265, 0.27])) * smoothstep(-0.2, 0.2, -inward) - 0.2 * smoothstep(0.1, 0.5, inward)  # the elbow
		d = np.logaddexp.reduce([a / 0.015, b / 0.015, c / 0.015]) * 0.015  # with rounded corners
		pale = (body | leg) * smoothstep(0.014, -0.014, d + 0.008 * fur)
		pale = np.maximum(pale, (body | leg) * smoothstep(0.1, 0.55, inward + 0.1 * fur) * smoothstep(0.98, 0.9, z) * smoothstep(0.12, 0.35, z))
		pale = np.maximum(pale, body * smoothstep(-0.45, -0.75, N[:, 2]) * smoothstep(0.42, 0.32, y) * smoothstep(1.0, 0.95, z))
		# The rump patch: narrow over the tail, widening down the buttocks into the white of the inner thighs.
		half = np.interp(z, [0.72, 0.9, 1.05, 1.16, 1.22], [0.075, 0.1, 0.095, 0.065, 0.03])
		behind = smoothstep(-0.05, -0.45, N[:, 1]) * smoothstep(-0.55, -0.65, y)
		rump = smoothstep(half + 0.008, half - 0.008, x + 0.005 * fur) * behind * smoothstep(1.22, 1.18, z) * smoothstep(0.62, 0.74, z)
		pale = np.maximum(pale, (body | leg | (region == "tail")) * rump)
		if dama:
			pale = np.maximum(pale, _spot(P, (0, 0.665, 1.36), (0.06, 0.1, 0.075)))
		white = C["pale"] * (1 - 0.05 * smoothstep(0.0, -0.8, N[:, 2]) + 0.035 * strands)[:, None]
		col = mix(col, white, pale)
		if not dama:  # the dark line down each buttock
			e = np.abs(x - half - 0.016)
			col = mix(col, C["band"], 0.85 * smoothstep(0.02, 0.009, e) * behind * smoothstep(0.74, 0.86, z) * smoothstep(1.18, 1.1, z) * (body | leg))
		if C["band"] is not None:  # the band along the flank, right on top of the white, tapering at both ends
			u = np.clip((y + 0.47) / 0.79, 0, 1)
			w = 0.125 * np.clip(np.sin(math.pi * u ** 0.8), 0, 1) ** 0.75
			col = mix(col, C["band"] * (1 + 0.16 * strands)[:, None], smoothstep(0.3, 0.0, inward) * body * smoothstep(-0.008, 0.008, a) * smoothstep(w + 0.012, w - 0.012, a + 0.012 * fur) * smoothstep(0.01, 0.05, w))
		# The legs: a little darker down the front.
		if not dama:
			col = col * (1 - 0.12 * leg * smoothstep(0.2, 0.9, N[:, 1]) * smoothstep(0.75, 0.35, z))[:, None]

		# Face: rusty forehead and nose, a white stripe from over the eye to the nostril, under it the dark stripe from the
		# eye to the corner of the mouth, sandy cheeks and a white chin and throat.
		hc = np.tile(C["neck"] if not dama else C["coat"], (n, 1))
		hc = mix(hc, C["sand"], 0.55 * smoothstep(-0.12, -0.25, f) * smoothstep(0.1, 0.3, t))
		hc = mix(hc, C["pale"], smoothstep(-0.27, -0.35, f - 0.3 * (t - 0.5)) * smoothstep(0.12, 0.35, t))
		mid = np.interp(t, [0.1, 0.2, 0.3, 0.42, 0.55, 0.88], [-0.015, 0.02, 0.028, 0.0, -0.03, -0.055])
		wide = np.interp(t, [0.1, 0.2, 0.32, 0.5, 0.88], [0.012, 0.026, 0.03, 0.04, 0.026])
		hc = mix(hc, C["blaze"], smoothstep(mid - 0.01, mid + 0.01, f) * smoothstep(0.0, 0.1, t))
		hc = mix(hc, C["pale"], smoothstep(wide + 0.008, wide - 0.008, np.abs(f - mid) + 0.004 * fur) * smoothstep(0.1, 0.17, t))
		hc = mix(hc, C["blaze"] * 0.55, 0.0 if dama else 0.75 * smoothstep(0.1, 0.02, np.abs(t - 0.76)) * smoothstep(0.0, 0.03, f))
		tear = np.interp(t, [0.3, 0.42, 0.68, 0.85], [-0.085, -0.082, -0.112, -0.14])
		tw = np.interp(t, [0.33, 0.46, 0.8], [0.03, 0.036, 0.02])
		hc = mix(hc, C["face"], (0.7 if dama else 0.95) * smoothstep(tw + 0.012, tw - 0.01, np.abs(f - tear)) * smoothstep(0.32, 0.37, t) * smoothstep(0.84, 0.7, t))
		hc = mix(hc, C["pale"], smoothstep(0.8, 0.87, t) * smoothstep(-0.07, -0.1, f))
		hc = mix(hc, C["nose"], smoothstep(0.915, 0.945, t + 0.25 * np.minimum(f + 0.05, 0)) * smoothstep(-0.13, -0.1, f))
		hc = hc * (1 + 0.07 * strands)[:, None]
		col = np.where(head[:, None], mix(col, hc, smoothstep(-0.04, 0.12, t)), col)
		col = self.torso_shade(col, N) * (1 - 0.36 * crease * ~np.isin(region, ["ear", "horn"]))[:, None]
		col = self.paint_muzzle(col, P, C["nose"] * 0.35, C["nose"] * 0.6, nostril=(0.93, -0.045, 0.055), size=0.026, mouth=0.79)
		# Round the eye: a dark rim drawn out to an almond, and a soft pale ring.
		for e in self.eyes.values():
			q = P - e["c"] / self.K
			d1 = q @ self.HD
			d2 = q @ self.HF + 0.22 * d1
			r = e["r"] / self.K
			far = _len(q) / r
			o = np.sqrt((d1 / np.where(d1 > 0, 1.5, 1.25)) ** 2 + d2 ** 2 + np.maximum(0.4 * np.abs(q[:, 0]), 1.6 * (np.abs(q[:, 0]) - 0.03)) ** 2) / r
			near = (P[:, 0] * e["sx"] > 0) * head
			col = mix(col, C["pale"], 0.55 * near * smoothstep(1.55, 1.25, o))
			col = mix(col, C["face"], near * smoothstep(1.14, 1.0, o))
			col = mix(col, mix(C["neck"], C["face"], 0.7), near * smoothstep(1.18, 1.12, far))  # the lids and under them
		col = self.paint_ears(col, P, N, region, C["neck"], C["inner"], C["eartip"], C["eartip"], rim=0.35, lines=0.6)
		# Horns: dark grooves between the ridges, smooth dark tips.
		for sx, (d, seg, tt) in zip(SIDES.values(), horns):
			i = seg + tt
			ring = smoothstep(0.3, 0.7, 0.5 + 0.5 * np.cos(math.pi * i))  # 1 in the grooves
			hcol = mix(np.tile(C["horn"], (n, 1)), C["ring"], 0.85 * ring * smoothstep(2 * self.RINGS + 1, 2 * self.RINGS - 1, i))
			hcol = mix(hcol, C["ring"], smoothstep(2 * self.RINGS - 5, 2 * self.RINGS + 2, i)) * (1 + 0.06 * wave)[:, None]
			on = (region == "horn") * (P[:, 0] * sx > 0)
			col = mix(col, hcol, on)
			col = mix(col, C["ring"], 0.6 * head * (P[:, 0] * sx > 0) * smoothstep(0.007, 0.0, d))
		col = mix(col, C["tail"], (region == "tail") * smoothstep(-0.8, -0.87, y))
		return self.paint_hooves(col, z, leg, C["hoof"])

	# -- clips --
	def swish(self, t):
		"""Quick flicks instead of a lazy swing."""
		q = pulse(t, 0.22, 0.1) + pulse(t, 0.6, 0.08) + 0.7 * pulse(t, 0.86, 0.06)
		w = lambda p: math.sin(TAU * t * 12 - p)
		return 20 * q * w(0), 20 * q * w(0.8), 18 * q * w(1.6)

	def gallop(self, clip, t, s, c, put):
		"""Bounding: both hind feet, a long stretched flight, both forefeet, a gathered flight."""
		A = 1.25 if clip == "Flee" else 1.0
		air = math.cos(2 * TAU * (t - 0.34))  # highest in the middle of each flight
		put(Rx(A * 9 * c(0.12)), Rx(A * -7 * c(0.88)), Rx(A * -4 * c(0.88)), Rx((-22 if A > 1 else -12) - A * 5 * c(0.62)), Rx((18 if A > 1 else 9) + A * 6 * c(0.7)),
			-3 if A > 1 else 0, (Ry(20) @ Rx(38), Ry(-20) @ Rx(38)) if A > 1 else (Rx(12 + 6 * c(0.3)), Rx(12 + 6 * c(0.3))),
			(Rx(-50 * A - 10 * c(0.4)), Rx(-12 - 12 * c(0.5)), Rx(-8 - 14 * c(0.6)) @ Rz(12 * s())), at=(0, 0.055 * A + 0.065 * A * air + 0.03 * A * c(0.32)))

	def startle(self, w, f, put):
		"""Pronk: a quick dip, then straight up on stiff legs with the back arched and the head high, and a
		second, smaller bounce."""
		q = lambda *p: spline(f, p)
		z = curve(f, (0, 0), (4, -0.13), (4.01, -0.13)) if f <= 4 else self.leap(f)
		up = q((0, 0), (4, 0), (8, 1), (15, 1), (18, 0.1), (21, 0.6), (25, 0.5), (28, 0), (33, 0))
		pitch = q((0, 0), (4, -3), (7, 7), (11, 0), (15, -7), (18, 0), (21, 4), (25, -3), (28, 0), (33, 0))
		dip = q((0, 0), (4, 1), (7, 0), (15, 0), (18, 1), (20.5, 0), (25, 0), (27, 0.8), (30, 0.1), (33, 0))
		tl = lambda p: 26 * math.sin(TAU * f / 5 - p) * up
		put(Rx(pitch), Rx(-7 * up), Rx(-6 * up), Rz(q((0, 0), (8, 0), (12, 8), (17, -6), (23, 6), (28, 0), (33, 0))) @ Rx(16 * up - 12 * dip),
			Rx(-14 * up + 10 * dip), -7 * up, (Rx(-14 * up) @ Ry(14 * up), Rx(-14 * up) @ Ry(-14 * up)),
			(Rx(-70 * up) @ Rz(tl(0)), Rx(-20 * up) @ Rz(tl(0.8)), Rx(-10 * up) @ Rz(tl(1.6))), at=(0, z))

	def leap(self, f):
		"""Height of the body from frame 4 on: ballistic hops between springy landings."""
		def hop(a, b, h):
			u = (f - a) / (b - a)
			return 4 * h * u * (1 - u)
		if f < 6:
			return -0.13 + 0.13 * ((f - 4) / 2) ** 1.6
		if f < 17:
			return hop(6, 17, 0.62)
		if f < 20.5:
			return -0.13 * math.sin(math.pi * (f - 17) / 3.5)
		if f < 27:
			return hop(20.5, 27, 0.2)
		return -0.08 * math.sin(math.pi * step((f - 27) / 6)) if f < 33 else 0.0

	def startle_leg(self, w, f, key, leg, P):
		front = leg["front"]
		return self.air_follow(P, leg, dy=(0.03 if front else -0.05) * self.K, dz=0.0, pitch=-32 if front else -38, blend=0.35 * self.K, plant=self.plant(leg, 0, 0, self.shoulder(P, leg)))


def _spot(P, c, r, e=0.25):
	return smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
