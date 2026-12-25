"""Shared base of the Zone 7 (Golden Plains) four-legged animals: iguana.py, armadillo.py, warthog.py, baboon.py.

Not run on its own. The pipeline (mesh, eyes and lids, texture, rig, export, checks, previews and the command
line) is zone6_common.py. This adds:

  * helpers for building bodies from parts (`add`, `ell`, `cone`, `tube`, `limb`);
  * one set of clips for four-legged animals, tuned by each species' `M`, which a species can extend in `act`.
  * `paint_sclera`: the white of the eye in its corners, which still shows in the staredown's squint (savannah_hoofed.py uses it too).

Coordinates are studs; the animal looks along +Y and its left side is at -X.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from skin_detail import hollow  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402, F401
	sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline)


def ell(c, r, rot=None):
	return lambda P: sd_ellipsoid(P, c, r, rot)


def cone(a, b, r1, r2):
	return lambda P: sd_roundcone(P, a, b, r1, r2)


def smooth_path(pts, n=24):
	"""n points on a smooth curve through pts [(x, y, z), ...]."""
	x = np.linspace(0, len(pts) - 1, n)
	return np.array([[spline(v, [(i, p[a]) for i, p in enumerate(pts)]) for a in range(3)] for v in x])


def tube(pts, r0, r1, n=24):
	path = smooth_path(pts, n)
	rad = np.linspace(r0, r1, n)
	return lambda P: sd_polyline(P, path, rad)[0]


def blob(P, c, r, e=0.3):
	"""A soft ellipsoidal patch of paint, 1 inside and 0 outside."""
	return smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))


def waves(v, k, duty=0.5, soft=0.12):
	"""Soft stripes along v, k per stud."""
	return smoothstep(soft, -soft, np.abs(((v * k) % 1.0) - 0.5) * 2 - duty)


def spots(P, size, seed, share=1.0):
	"""Soft irregular spots, about one per `size` studs, 0..1."""
	q = P / size
	base = np.floor(q)
	out = np.zeros(len(P))
	for i in range(-1, 2):
		for j in range(-1, 2):
			for k in range(-1, 2):
				c = base + (i, j, k)
				h = lambda a: np.modf(np.abs(np.sin(c @ np.array([127.1, 311.7, 74.7]) + a + seed) * 43758.5453))[0]
				centre = c + 0.2 + 0.6 * np.stack([h(0.0), h(1.3), h(2.6)], 1)
				r = 0.26 + 0.18 * h(3.9)
				out = np.maximum(out, smoothstep(r + 0.06, r - 0.06, _len(q - centre)) * (h(5.2) < share))
	return out


SCLERA_DEFAULTS = dict(rgb=rgb(240, 236, 227), corner=(0.3, 0.7), reach=96, shade=0.2, top=0.22, step=3)


def paint_sclera(animal, img, raster, variant, **opts):
	"""Paints the white of the eye onto both eyeballs (img: the texture before dilation, changed in place), so a
	glaring eye shows white in the corners: in the band between the iris (eye_look's ring) and reach degrees
	from the gaze, strongest towards the front and back corners (corner: how far round from straight up or down
	it starts and is full, as |sideways| share), a little greyer towards the edge (shade) and under the upper
	lid (top), in steps of step/255. Where the lid kit painted the old lid band onto the ball it stays. Returns the dilated texture."""
	o = dict(SCLERA_DEFAULTS, **getattr(animal, "SCLERA", {}), **opts)
	P, N, M, K, S = raster
	L = dict(ring=52, iris=rgb(60, 40, 30))
	L.update(animal.eye_look(variant))
	face = getattr(animal, "face", None) if getattr(animal, "LID_KIT", None) is not None else None
	for e in animal.eyes.values():
		m = M & (K == Z.EYE) & (S == e["sx"])
		q = P[m] - e["c"]
		n = q / np.maximum(_len(q), 1e-9)[:, None]
		f, u, s = (n @ e[k] for k in ("f", "u", "s"))
		ang = np.degrees(np.arccos(np.clip(f, -1, 1)))
		side = np.abs(s) / np.maximum(np.hypot(s, u), 1e-6)
		ring = L["ring"]
		w = smoothstep(ring + 0.5, ring + 4, ang) * smoothstep(o["reach"] + 4, o["reach"] - 4, ang)
		w = w * smoothstep(*o["corner"], side)
		w = w * smoothstep(-0.2 * e["r"], -0.08 * e["r"], animal.sdf(P[m]))  # not deep in the head, where it can't be seen
		if face is not None:  # the old lid band painted on the ball (zone6 paint_kit_ball)
			lon = np.degrees(np.arctan2(u, f))
			w = w * smoothstep(face["open"] + 1, face["open"] - 3, lon) * smoothstep(face["low"] - 1, face["low"] + 3, lon)
		c = np.tile(np.asarray(o["rgb"], float), (len(n), 1))
		c = c * (1 - o["shade"] * smoothstep(ring + 4, o["reach"], ang))[:, None]
		c = c * (1 - o["top"] * smoothstep(-0.1, 0.6, u))[:, None]
		c = mix(c, c * 0.86, smoothstep(ring + 7, ring + 2, ang))  # a soft limbal shadow next to the iris
		# The whole eyeball in steps of step/255, which can't be seen but keeps the texture small.
		img[m] = np.round(np.clip(mix(img[m], c, w), 0, 1) * 255 / o["step"]) * o["step"] / 255
	return Z.dilate(np.where(M[..., None], img, 0), M)


class Quad(Z.Animal):
	LID = dict(open=50, low=-56, close=47, low_close=20, angry=15)
	FINS: tuple = ()  # regions the noose may cut into (a mane, a crest)
	# x, y, z of the top, the joint and the ankle of the right legs, and x, y of the sole.
	FRONT = dict(top=(0, 0, 0), joint=(0, 0, 0), foot=(0, 0, 0), ground=(0, 0))
	BACK = dict(top=(0, 0, 0), joint=(0, 0, 0), foot=(0, 0, 0), ground=(0, 0))
	TAIL: list = []  # points, from the rump to the tip
	TAIL_BONES = 3
	ZOOM = 1.3  # how far the preview camera stands, in body lengths
	TAIL_R = (0.1, 0.05)
	# How it moves. Angles in degrees, lengths in studs.
	M0 = dict(
		look=9, nod=2.5, sway=3, bob=0.02, head_low=0,  # Idle and Walk; head_low: neck pitch while walking
		pump=8, float=0.08, reach=8, run_neck=-8, flee_neck=-14, ears_back=45, run_tail=(0, 0, 0),
		graze=dict(hips=-3, chest=-8, dz=-0.15, neck=-40, head=-10),
		jump=0.6, crouch=0.15, air_pitch=6, tuck=0.1, startle_tail=(0, 0, 0),
		buck=13, twist=10, thrash=20, base=2.0,  # base: from the hind to the fore feet
		droop=-24, sag=-0.12,
	)
	M: dict = {}

	def __init__(self, voxel_scale=1.0):
		self.M = {**self.M0, **self.M}
		self.memo = {}
		super().__init__(voxel_scale)

	# -- body --
	def add(self, name, sdf, k, bones, region, tau=0.025):
		self.out.append(Part(name, sdf, k, bones, region, tau=tau))

	def parts(self):
		self.out = []
		self.shape()
		return self.out

	def shape(self):
		raise NotImplementedError

	def leg_bones(self, B):
		for fb, L, par in (("F", self.FRONT, "Chest"), ("B", self.BACK, "Hips")):
			for s, sx in SIDES.items():
				m = lambda p: (sx * p[0], *p[1:])
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (m(L["top"]), m(L["joint"]), par)
				B[n + "Lower"] = (m(L["joint"]), m(L["foot"]), n + "Upper")
				B[n + "Hoof"] = (m(L["foot"]), (*m(L["ground"]), 0.0), n + "Lower")
		return B

	def tail_bones(self, B):
		pts = smooth_path(self.TAIL, 49)
		at = [tuple(pts[round(48 * i / self.TAIL_BONES)]) for i in range(self.TAIL_BONES + 1)]
		for i in range(self.TAIL_BONES):
			B[f"Tail{i + 1}"] = (at[i], at[i + 1], "Hips" if i == 0 else f"Tail{i}")
		return B

	def add_tail(self, k=0.08, n=30, region="tail"):
		path = smooth_path(self.TAIL, n)
		rad = np.linspace(*self.TAIL_R, n)
		self.add("tail", lambda P: sd_polyline(P, path, rad)[0], k, self.tail_w, region)

	def tail_at(self, P):
		"""How far along the tail each point is, 0..1."""
		path = smooth_path(self.TAIL, 30)
		_, seg, t = sd_polyline(P, path, np.full(30, 0.05), margin=9)
		return (seg + t) / 29

	def tail_w(self, P):
		s, n = self.tail_at(P) * self.TAIL_BONES, self.TAIL_BONES
		c = [np.ones(len(P))] + [smoothstep(i - 0.3, i + 0.3, s) for i in range(1, n)] + [np.zeros(len(P))]
		w = {f"Tail{i + 1}": c[i] - c[i + 1] for i in range(n)}
		root = 0.7 * np.clip(1 - s / 0.4, 0, 1)
		w["Tail1"] = w["Tail1"] * (1 - root)
		w["Hips"] = root
		return w

	def torso_w(self, a, b):
		"""Hips behind y = a, Chest in front of y = b, Spine between."""
		def f(P):
			m, h = (a + b) / 2, (b - a) / 2
			wh = np.clip((m - 0.1 * h - P[:, 1]) / h, 0, 1)
			wc = np.clip((P[:, 1] - m - 0.1 * h) / h, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		return f

	def limb(self, fb, r, k=0.12, blend=0.6, low="leg", up="leg"):
		"""Both legs of a pair: r = radius at the top, the joint and the ankle."""
		L, par = (self.FRONT, "Chest") if fb == "F" else (self.BACK, "Hips")
		for s, sx in SIDES.items():
			a, b, c = ((sx * p[0], *p[1:]) for p in (L["top"], L["joint"], L["foot"]))
			n = f"Leg{fb}{s}_"

			def upper_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = blend * np.clip(1 - t / 0.5, 0, 1)
				wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
				return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			self.add(f"upper{fb}{s}", cone(a, b, r[0], r[1]), k, upper_w, up)
			self.add(f"lower{fb}{s}", cone(b, c, r[1], r[2]), 0.05, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof"), low)

	def muscle(self, name, fb, seg, a, b, ra, rb, k=0.08, region="leg"):
		"""A muscle or a joint on both legs of a pair, from a to b on the right one. seg: "Upper" or "Lower"."""
		L, par = (self.FRONT, "Chest") if fb == "F" else (self.BACK, "Hips")
		for s, sx in SIDES.items():
			m = lambda p: (sx * p[0], *p[1:])
			top, joint, foot = m(L["top"]), m(L["joint"]), m(L["foot"])
			n = f"Leg{fb}{s}_"

			def w(P, top=top, joint=joint, foot=foot, n=n):
				if seg == "Upper":
					t = seg_t(P, top, joint)
					wp = 0.6 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				up = 0.5 * np.clip(1 - seg_t(P, joint, foot) / 0.2, 0, 1)
				return {n + "Upper": up, n + "Lower": 1 - up}
			self.add(f"{name}{fb}{s}", cone(m(a), m(b), ra, rb), k, w, region)

	def once(self, key, P, fn):
		"""fn(), kept for the next colour: the patterns don't depend on it."""
		key = (key, len(P), P[:3].tobytes())
		if key not in self.memo:
			self.memo[key] = fn()
		return self.memo[key]

	def depth(self, P, N, r=0.2, dark=0.72):
		"""Soft shade in the creases between body and limbs, dark..1."""
		open_ = self.once("depth", P, lambda: hollow(self.sdf, P, N, r))
		return (dark + (1 - dark) * smoothstep(0.1, 0.8, open_))[:, None]

	def feet(self):
		"""(pair, side, sign, weights, ankle, sole) of the four feet."""
		for fb, L in (("F", self.FRONT), ("B", self.BACK)):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				z = L["foot"][2]

				def w(P, n=n, z=z):
					q = smoothstep(z * 1.25, z * 0.8, P[:, 2])
					return {n + "Hoof": q, n + "Lower": 1 - q}
				yield fb, s, sx, w, (sx * L["foot"][0], *L["foot"][1:]), (sx * L["ground"][0], L["ground"][1])

	def ear_w(self, a, b, bone):
		def f(P):
			w = smoothstep(0.0, 0.45, seg_t(P, a, b))
			return {bone: w, "Head": 1 - w}
		return f

	def shade(self, N):
		"""The soft light and shade painted into every animal's coat."""
		return (0.93 + 0.08 * smoothstep(-0.2, 0.9, N[:, 2]) - 0.08 * smoothstep(0.0, -0.8, N[:, 2]))[:, None]

	def eye_liner(self, P, col, colour, size=1.25, amount=0.6):
		for e in self.eyes.values():
			col = mix(col, colour, amount * blob(P, e["c"], [e["r"] * size] * 3, 0.14))
		return col

	# -- lids --
	def lid_tone(self, variant):
		"""The lids' own colour (rgb) for the classic lids (no LID_KIT); None: the head's colour, a little deeper."""
		return None

	def paint_all(self, raster, variant):
		"""As in zone6_common, with the white of the eye (paint_sclera), and with lid_tone the classic lids get that colour, a soft lighter band behind a dark
		lash line on the free edge, so they read against both the face and the eye."""
		img = paint_sclera(self, super().paint_all(raster, variant), raster, variant)
		tone = self.lid_tone(variant) if getattr(self, "LID_KIT", None) is None else None
		if tone is None:
			return img
		P, N, M, K, S = raster
		for e in self.eyes.values():
			lid = M & (K >= Z.LID_UP) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			edge = np.where(K[lid] == Z.LID_UP, lon - self.LID["open"], self.LID["low"] - lon)
			c = np.tile(np.asarray(tone, float), (len(edge), 1)) * (1 - 0.12 * smoothstep(14, 60, edge))[:, None]
			c = mix(c, np.minimum(c * 1.12 + 0.04, 1), smoothstep(6, 8, edge) * smoothstep(15, 10, edge))
			c = mix(c, rgb(22, 16, 18), 0.92 * smoothstep(6, 3, edge))
			# Wherever a lid shows at rest (outside the head: the rim round the eye, the corners) it keeps the old colour,
			# so the open eye is unchanged; far back it fades into it too, so where it meets the face there is no hard line.
			out = np.maximum(smoothstep(-0.05 * e["r"], 0.0, self.sdf(P[lid])), smoothstep(45, 65, edge))
			img[lid] = np.clip(mix(c, img[lid], out), 0, 1)
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def luau(self):
		"""The noose goes round the neck itself: crests, manes and ears (FINS) don't widen it."""
		whole = self.PARTS
		self.PARTS = [p for p in whole if p.region not in self.FINS]
		lines = super().luau()
		self.PARTS = whole
		return lines

	# -- previews --
	def view(self, name):
		cam = super().view(name)
		cam.location += (cam.location - Vector((0, sum((self.LO[1], self.HI[1])) / 2, self.HI[2] * 0.45))) * (self.ZOOM / 1.3 - 1)
		cam.location.z += self.HI[2] * 0.3 * (self.ZOOM / 1.3 - 1)
		return cam

	def previews(self):
		"""Every clip from the rest pose: Squint keys only the lids, so it would keep the pose of the clip before."""
		pose_at, camera = Z.pose_at, Z.camera

		def fresh(arm, act, f):
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			pose_at(arm, act, f)

		def wider(loc, target, lens=50, ortho=None):
			if lens == 43:  # the lineup: room for all four
				loc, target = (0.4, loc[1] * 1.13, loc[2] * 1.05), (0.4, *target[1:])
			return camera(loc, target, lens, ortho)
		Z.pose_at, Z.camera = fresh, wider
		try:
			super().previews()
		finally:
			Z.pose_at, Z.camera = pose_at, camera

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		self.moves(b, clip, t, f)
		self.act(b, clip, t, f)
		return {n: v for n, v in b.items() if n in self.B}

	def body_basis(self, clip, t):
		"""The body's pose, with the tail bent up where it would go into the ground."""
		basis = super().body_basis(clip, t)
		P = self.rig.fk(basis)
		low = self.TAIL_R[1] + 0.01
		for i in range(self.TAIL_BONES):
			n = f"Tail{i + 1}"
			M = self.rig.frame0(P, n) @ basis.get(n, Matrix.Identity(4))
			L = self.rig.length[n]
			r = np.interp((i + 1) / self.TAIL_BONES, (0, 1), self.TAIL_R) + 0.01
			tip = M @ Vector((0, L, 0))
			if tip.z < max(low, r):
				d = tip - M.translation
				flat = math.hypot(d.x, d.y)
				up = math.asin(max(-0.95, min(0.95, (max(low, r) - M.translation.z) / L)))
				side = d.cross(Vector((0, 0, 1))).normalized() if flat > 1e-4 else Vector((1, 0, 0))
				R = Matrix.Rotation(up - math.atan2(d.z, flat), 3, side)
				M3 = R @ M.to_3x3()
				basis[n] = (self.rig.frame0(P, n).to_3x3().inverted() @ M3).to_4x4()
				M = Matrix.Translation(M.translation) @ M3.to_4x4()
			P[n] = M
		return basis

	def act(self, b, clip, t, f):
		"""A species' own touches: change b, {bone: (R, translation)}."""

	def turn(self, b, bone, R, v=None):
		"""Adds a rotation (and a shift) on top of what a bone does already."""
		R0, v0 = b.get(bone, (None, None))
		b[bone] = (R @ R0 if R0 is not None else R, Vector(v) + (v0 or Vector()) if v is not None else v0)

	def tail_move(self, b, fn):
		for i in range(self.TAIL_BONES):
			b[f"Tail{i + 1}"] = (fn(i), None)

	def moves(self, b, clip, t, f):
		m = self.M
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda y, z: Vector((0, y, z))

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			br, L = s(3), m["look"]
			s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph)) - math.sin(TAU * ph)  # starts in the standing pose
			b["Spine"] = (Rx(0.7 * br), None)
			b["Chest"] = (Rx(0.5 * br), v(0, 0.01 * br))
			b["Neck"] = (Rz(0.8 * L * s(1)) @ Rx(-2 + 1.5 * s(2)), None)
			b["Head"] = (Rz(L * s(1, -0.05)) @ Ry(-3 * s(1, 0.1)) @ Rx(2 + 2 * s(2, 0.15)), None)
			ears(Rz(16 * pulse(t, 0.36, 0.05)) @ Rx(8 * pulse(t, 0.36, 0.05)), Rz(-16 * pulse(t, 0.7, 0.05)) @ Rx(8 * pulse(t, 0.7, 0.05)))
			self.tail_move(b, lambda i: Rz((5 + 3 * i) * s(1 if i < 2 else 2, -0.1 * i)))
		elif clip == "Walk":
			w = m["sway"]
			b["Hips"] = (Rz(w * s(1, 0.05)) @ Ry(w * s(1)), v(0, -m["bob"] + m["bob"] * s(2, 0.1)))
			b["Spine"] = (Rz(-w * s(1, 0.05)) @ Ry(-0.5 * w * s(1)), None)
			b["Chest"] = (Rz(-w * s(1, 0.1)) @ Ry(-w * s(1, 0.25)), v(0, m["bob"] * s(2, 0.35)))
			b["Neck"] = (Rz(w * s(1, 0.1)) @ Rx(m["head_low"] + m["nod"] * s(2, 0.1)), None)
			b["Head"] = (Rx(-0.85 * m["head_low"] - 0.8 * m["nod"] * s(2, 0.1)), None)
			ears(Rx(5 * s(2, 0.3)))
			self.tail_move(b, lambda i: Rz((7 + 3 * i) * s(1, 0.4 - 0.12 * i)))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.3 if fast else 1.0
			b["Hips"] = (Rx(A * m["pump"] * c(0.28)), v(0, -0.5 * m["float"] + A * m["float"] * math.cos(TAU * 2 * (t - 0.4))))
			b["Spine"] = (Rx(-A * m["reach"] * c(0.02)), None)
			b["Chest"] = (Rx(-0.9 * A * m["reach"] * c(0.02)), None)
			n = m["flee_neck"] if fast else m["run_neck"]
			b["Neck"] = (Rx(n + A * 5 * c(0.06)), None)
			b["Head"] = (Rx(-0.8 * n + A * 4 * c(0.12)), None)
			b["Jaw"] = (Rx(-8 - 4 * c(0.3) if fast else -1), None)
			ears(Rx(m["ears_back"] + 6 * s(2)) if fast else Rx(0.4 * m["ears_back"] + 7 * c(0.4)))
			T = m["run_tail"]
			self.tail_move(b, lambda i: Rx(A * T[min(i, len(T) - 1)] - (4 + 2 * i) * c(0.3 + 0.12 * i)))
		elif clip == "Graze":
			g = m["graze"]
			b["Hips"] = (Rx(g["hips"]), v(0, 0.35 * g["dz"]))
			b["Spine"] = (Rx(0.5 * g["chest"] + 0.5 * s(3)), None)
			b["Chest"] = (Rx(g["chest"] + 0.5 * s(3)), v(0, g["dz"]))
			b["Neck"] = (Rz(8 * s(1)) @ Rx(g["neck"] + 1.5 * s(2)), None)
			b["Head"] = (Rz(5 * s(1, 0.12)) @ Rx(g["head"] + 2.5 * s(8)), None)
			b["Jaw"] = (Rx(-5 - 5 * s(8, 0.2)), None)
			ears(Rx(-4 - 16 * pulse(t, 0.42, 0.05)), Rx(-4 - 16 * pulse(t, 0.8, 0.05)))
			self.tail_move(b, lambda i: Rz((6 + 4 * i) * s(2, -0.1 * i)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			J, C = m["jump"], m["crouch"]
			rise = q((0, 0), (3, -0.6 * C), (6, -C), (8, -0.3 * C), (11, 0.8 * J), (13.5, J), (16, 0.6 * J), (18, 0), (20, -0.9 * C), (24, -0.5 * C), (28, -0.15 * C), (33, 0))
			b["Hips"] = (Rx(q((0, 0), (5, -3), (9, m["air_pitch"]), (13, 0.7 * m["air_pitch"]), (18, 1), (22, 3), (28, 1), (33, 0))), v(0, rise))
			b["Spine"] = (Rx(q((0, 0), (5, 3), (9, -5), (13, -9), (18, -4), (22, -5), (33, 0))), None)
			b["Chest"] = (Rx(q((0, 0), (5, 2), (9, -4), (13, -7), (18, -4), (22, -5), (33, 0))), None)
			b["Neck"] = (Rx(q((0, 0), (3, 9), (6, -7), (11, 12), (15, 9), (20, -10), (25, -5), (33, 0))), None)
			b["Head"] = (Rz(q((0, 0), (18, 0), (21, 8), (24, -7), (28, 2), (33, 0))) @ Rx(q((0, 0), (4, 5), (11, 14), (16, 10), (21, 12), (26, 5), (33, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, -6), (9, -20), (14, -22), (18, -8), (21, -18), (26, -5), (33, 0))), None)
			ears(Rx(q((0, 0), (3, -10), (7, 40), (22, 35), (33, 0))))
			up = q((0, 0), (5, 0.2), (11, 1), (18, 0.7), (24, 0.5), (33, 0))
			T = m["startle_tail"]
			self.tail_move(b, lambda i: Rx(up * T[min(i, len(T) - 1)]))
		elif clip == "Struggle":
			# Rocks between rearing and kicking out behind, twisting and tossing its head.
			p = s(2)
			rx = m["buck"] * p
			dz = m["base"] * math.sin(math.radians(max(0.0, -rx)))
			tw = m["twist"] * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(rx), v(0, dz - 0.04))
			b["Spine"] = (Rz(-tw) @ Ry(5 * s(1, 0.1)), None)
			b["Chest"] = (Rz(-0.8 * tw) @ Ry(6 * s(1, 0.15)) @ Rx(-0.25 * rx), None)
			h = m["thrash"]
			b["Neck"] = (Rz(h * s(1, 0.35)) @ Rx(-5 + 0.4 * h * s(2, 0.3)), None)
			b["Head"] = (Rz(0.8 * h * s(1, 0.25)) @ Ry(-0.6 * h * s(1, 0.25)) @ Rx(0.5 * h * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-14 - 7 * s(3)), None)
			ears(Rx(m["ears_back"] + 8 * s(3)))
			self.tail_move(b, lambda i: Rz((15 + 3 * i) * s(2, -0.12 * i)))
		elif clip == "Exhausted":
			br, D = s(5) + 0.2 * s(10), m["droop"]
			b["Hips"] = (Ry(2 * s(1)) @ Rx(1), v(0.02 * s(1), m["sag"] + 0.015 * br))
			b["Spine"] = (Rx(-2 + 1.6 * br), v(0, 0.02 * br))
			b["Chest"] = (Rx(-3 + 1.3 * br), v(0, 0.4 * m["sag"] + 0.025 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(D + 3 * s(5, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Rx(0.25 * D + 3 * s(5, -0.2)), None)
			b["Jaw"] = (Rx(-14 - 5 * s(5, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-12), Rx(20 + 3 * br) @ Ry(12))
			self.tail_move(b, lambda i: Rz((3 + 2 * i) * s(1, -0.1 * i)))

	def gait_target(self, clip, g, leg, t, P):
		"""As in zone6_common, with the toes and the heel held clear of the ground in the swing."""
		F, th = super().gait_target(clip, g, leg, t, P)
		u = (t - g["phase"][leg["key"]]) % 1.0
		if u >= g["duty"]:
			clear = 0.05 * math.sin(math.pi * (u - g["duty"]) / (1 - g["duty"]))
			for edge in (self.TOE, self.HEEL):
				q = Z.rot2((leg["ground"].y + edge - leg["fet"].y, -leg["fet"].z), th)
				F.z = max(F.z, clear - q[1])
		return F, th

	standing = False  # posing a clip in which it stands still

	def pose(self, clip, f):
		self.standing = clip in ("Idle", "Exhausted")
		return super().pose(clip, f)

	def stance(self, P, leg, dy=0.0, dx=0.0):
		"""As in zone6_common, but standing still the shoulder gives a little instead: a foot must not tip up with every breath."""
		F = leg["fet"] + Vector((dx, dy, 0))
		if self.standing and (F - self.shoulder(P, leg)).length <= self.reach(leg) + self.SHIFT_MAX:
			return F, 0.0
		return super().stance(P, leg, dy, dx)

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle":
			air = spline(f, ((0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (33, 0)))
			k = self.M["tuck"]
			return self.air_follow(P, leg, dy=(k if front else -k) * air, dz=0.6 * k * air, pitch=-35, blend=0.2)
		if clip == "Struggle":
			kick = max(0.0, math.sin(TAU * 2 * t) * (1 if front else -1))
			d = 0.25 * self.M["base"] * kick
			return self.air_follow(P, leg, dy=d * (0.5 if front else -0.8), dz=0.3 * d, pitch=-40, blend=0.12)
		return None


main = Z.main
