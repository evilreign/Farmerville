"""Farmerville anaconda generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/anaconda.py --preview     # options in zone6_common.py

A thick snake with no legs: one chain of 16 bones from the neck to the tail tip. Every pose starts from a curve
(where the middle of the body should run), and the joints are then stepped along that curve at the bones' own
lengths, so nothing stretches. Distances along the body are measured from the Hips joint: + towards the head.

Walk, Run and Flee are lateral undulation: the curve is one endless winding track on the ground and the whole
body slides along it, like a train on rails, while the raised neck keeps the head steady. The ground speed is
the length of one wave along +Y divided by the clip's length (`speeds`); `motion_checks` measures in the
exported file that the body doesn't slip sideways off the track.

The mouth is a real slot, so the Jaw bone opens it, with a forked tongue inside (Tongue, TongueTip).

Clips (24 fps): Idle 72, Walk 48, Run 14, Graze 96 (head to the ground, tasting and swallowing), Startle 33
(rears back into an S and strikes), Flee 10, Struggle 24 (whipping), Exhausted 72 (flat out), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import zone6_common as Z  # noqa: E402
from zone6_common import (FPS, TAU, Part, Rx, Ry, Rz, _len, find_action, assign, mix, pulse, rgb,  # noqa: E402
	rot_z, sd_ellipsoid, sd_polyline, sd_roundcone, smoothstep, spline)

FWD = [("Hips", 0.65), ("Spine", 0.65), ("Spine2", 0.65), ("Chest", 0.62), ("Neck", 0.6), ("Neck2", 0.58), ("Neck3", 0.56), ("Neck4", 0.54)]
BACK = [(f"Tail{i + 1}", 0.65) for i in range(8)]
CHAIN = [n for n, _ in BACK[::-1]] + [n for n, _ in FWD]  # tail tip to neck
S_FWD = np.concatenate([[0], np.cumsum([n for _, n in FWD])])
S_BACK = -np.concatenate([[0], np.cumsum([n for _, n in BACK])])
S_HEAD, S_TIP = float(S_FWD[-1]), float(S_BACK[-1])
S_LIFT = 1.95  # in front of this the neck leaves the ground
DS = 0.025
TONGUE = 4  # vertex kind, next to those of zone6_common

RADIUS = [(-5.2, 0.05), (-4.75, 0.15), (-4.0, 0.29), (-3.0, 0.43), (-1.8, 0.55), (-0.5, 0.605), (0.8, 0.59), (2.0, 0.5), (3.2, 0.4), (4.2, 0.345), (4.85, 0.34)]
Z_HEAD = 1.72
HEAD_Y = 4.0  # the Head joint
SLOT_Z, SLOT_Y = -0.125, 0.3  # the mouth: height and back end, from the Head joint

# Winding track of each gait: heading (radians) alpha * sin(2 pi s / wave), s along the track.
TRACKS = {"Walk": (0.82, 5.4), "Run": (0.86, 5.8), "Flee": (0.84, 6.4)}


def radius(s):
	return np.array([spline(v, RADIUS) for v in np.atleast_1d(s)])


_S = np.arange(S_TIP - 0.4, S_LIFT + 0.4, DS)
_R = np.interp(np.linspace(S_TIP - 1, S_HEAD + 1, 900), *(lambda q: (q, radius(q)))(np.linspace(S_TIP - 1, S_HEAD + 1, 900)))


def floor_z(s):
	"""Height of the middle of the body when it lies on the ground (the belly is a little flat)."""
	return 0.92 * np.interp(s, np.linspace(S_TIP - 1, S_HEAD + 1, 900), _R)


def track(clip):
	"""One wave of the track: (s, x, y), x centred on 0, and how far it gets along +Y."""
	alpha, wave = TRACKS[clip]
	s = np.linspace(0, wave, 1601)
	h = alpha * np.sin(TAU * s / wave)
	step = lambda v: np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(s))])
	x, y = step(np.sin(h)), step(np.cos(h))
	return s, x - (x.max() + x.min()) / 2, y


def on_track(clip, q):
	s, x, y = track(clip)
	wave = s[-1]
	n = np.floor(q / wave)
	return np.interp(q - n * wave, s, x), np.interp(q - n * wave, s, y) + n * y[-1]


def rest_heading(s):
	"""A gentle S: straight across the middle at the Hips."""
	return -0.62 * np.cos(TAU * s / 6.6) * smoothstep(-5.6, -3.2, s) - 0.25 * smoothstep(-3.6, -5.2, s)


class Anaconda(Z.Animal):
	SPECIES = "Anaconda"
	VARIANTS = ["Green", "Yellow", "Red", "White"]
	CLIPS = {"Idle": 72, "Walk": 48, "Run": 14, "Graze": 96, "Startle": 33, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	LEGS = {}
	symmetric = False
	VOXEL = 0.028
	TRIS = 3500
	SIZE = ((1.6, 3.1), (8.8, 10.6), (1.8, 2.4))
	LO, HI = (-1.7, -5.6, -0.06), (1.7, 5.5, 2.35)
	START_AIR = 0
	SNOUT_Y, SNOUT_MAX = HEAD_Y + 0.95, 0.25
	EYE = dict(r=0.135, sink=0.3, origin=(0.05, HEAD_Y + 0.5, Z_HEAD + 0.1), aim=(0.8, 0.42, 0.42), gaze=(0.76, 0.64, 0.1))

	def __init__(self, voxel_scale=1.0):
		self.rest_pts, self.rest_s = self.rest_curve()
		J = self.joints(self.rest_pts, self.rest_s)
		self.rest_joints = J
		k = CHAIN.index("Neck4")
		p, q = J[k], J[k + 1]
		self.NECK = dict(at=tuple(p + 0.62 * (q - p)), axis=tuple(q - p), reach=0.9)
		super().__init__(voxel_scale)

	# -- the curve --
	def lay(self, x, y, lift=None):
		"""Ground part: points for the distances _S, belly on the ground (plus a lift)."""
		z = floor_z(_S)
		if lift is not None:
			z = z + np.maximum(lift, 0)
		return np.stack([x, y, z], 1)

	def bend(self, heading, lift=None, at=(0, 0)):
		"""Ground part from headings (radians to the right of +Y) along _S, with the Hips joint at `at`."""
		step = lambda v: np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * DS)])
		x, y = step(np.sin(heading)), step(np.cos(heading))
		return self.lay(x - np.interp(0, _S, x) + at[0], y - np.interp(0, _S, y) + at[1], lift)

	def raise_neck(self, ground, head, pitch=0.0, yaw=0.0, start=0.0):
		"""Adds the free neck: a smooth curve from the ground part to `head` (the Head joint), arriving with the given
		pitch and yaw (degrees) and leaving the ground at the pitch `start`. Its arms are made long enough to use up
		the neck's length. Returns (points, distances)."""
		i = int(np.argmin(np.abs(_S - S_LIFT)))
		p, back = ground[i], ground[i - 2]
		t0 = (p - back) / np.linalg.norm(p - back)
		t0 = np.array([t0[0], t0[1], math.hypot(t0[0], t0[1]) * math.tan(math.radians(start))])
		t0 /= np.linalg.norm(t0)
		t1 = np.array([math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)), math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch))])
		h = np.array(head, float)
		need = S_HEAD - _S[i]
		if np.linalg.norm(h - p) > need * 0.965:
			h = p + (h - p) * need * 0.965 / np.linalg.norm(h - p)
		u = np.linspace(0, 1, 140)[:, None]
		s = np.linspace(_S[i], S_HEAD, 140)

		def curve(a):
			c = (1 - u) ** 3 * p + 3 * u * (1 - u) ** 2 * (p + a * t0) + 3 * u * u * (1 - u) * (h - a * t1) + u ** 3 * h
			c[:, 2] = np.maximum(c[:, 2], floor_z(s))
			return c
		lo, hi = 0.05, 6.0
		for _ in range(26):
			mid = (lo + hi) / 2
			if _len(np.diff(curve(mid), axis=0)).sum() < need:
				lo = mid
			else:
				hi = mid
		c = curve(hi)
		c = np.concatenate([c, c[-1] + np.linspace(0.02, 0.4, 12)[:, None] * t1])
		d = _S[i] + np.concatenate([[0], np.cumsum(_len(np.diff(c, axis=0)))])
		return np.concatenate([ground[:i], c]), np.concatenate([_S[:i], d])

	def rest_curve(self):
		return self.raise_neck(self.bend(rest_heading(_S)), (0, HEAD_Y, Z_HEAD))

	@staticmethod
	def joints(pts, s):
		"""Joints (tail tip to Head) stepped along the curve at the bones' lengths."""
		i0 = int(np.searchsorted(s, 0.0))
		f = (0 - s[i0 - 1]) / (s[i0] - s[i0 - 1])
		start = pts[i0 - 1] + f * (pts[i0] - pts[i0 - 1])

		def walk(run, lengths):
			out, at, k = [], start, 0
			for L in lengths:
				while k < len(run) - 1 and np.linalg.norm(run[k] - at) < L:
					k += 1
				a = run[k - 1] if k and np.linalg.norm(run[k - 1] - at) < L else at
				b, lo, hi = run[k], 0.0, 1.0
				for _ in range(24):
					m = (lo + hi) / 2
					lo, hi = (m, hi) if np.linalg.norm(a + m * (b - a) - at) < L else (lo, m)
				at = a + hi * (b - a)
				out.append(at)
			return out
		tail = walk(pts[:i0][::-1], [n for _, n in BACK])
		return np.array(tail[::-1] + [start] + walk(pts[i0:], [n for _, n in FWD]))

	# -- anatomy --
	def bones(self):
		J = self.rest_joints
		n = len(BACK)
		B = {"Root": ((0, 0, 0), (0, 0.4, 0), None)}
		par = "Root"
		for i, (b, _) in enumerate(FWD):
			B[b] = (tuple(J[n + i]), tuple(J[n + i + 1]), par)
			par = b
		h = J[-1]
		at = lambda y, z: (0, h[1] + y, h[2] + z)
		B["Head"] = (tuple(h), at(1.1, 0), par)
		B["Jaw"] = (at(SLOT_Y - 0.02, SLOT_Z - 0.03), at(0.95, SLOT_Z - 0.08), "Head")
		B["Tongue"] = (at(0.4, SLOT_Z), at(0.68, SLOT_Z), "Jaw")
		B["TongueTip"] = (at(0.68, SLOT_Z), at(0.9, SLOT_Z), "Tongue")
		par = "Hips"
		for i, (b, _) in enumerate(BACK):
			B[b] = (tuple(J[n - i]), tuple(J[n - i - 1]), par)
			par = b
		return B

	def along(self, P):
		"""Distance along the body of each point, and its offset from the middle to the side and up."""
		pts, s = self.center
		d, seg, t = sd_polyline(P, pts, np.full(len(pts), 0.01), margin=2.5)
		a, b = pts[seg], pts[np.minimum(seg + 1, len(pts) - 1)]
		q = P - (a + t[:, None] * (b - a))
		f = (b - a) / _len(b - a)[:, None]
		side = np.stack([f[:, 1], -f[:, 0], 0 * f[:, 0]], 1)
		side /= _len(side)[:, None]
		return s[seg] + t * (s[np.minimum(seg + 1, len(s) - 1)] - s[seg]), np.sum(q * side, 1), np.sum(q * np.cross(side, f), 1)

	def parts(self):
		pts, s = self.rest_pts, self.rest_s
		q = np.linspace(S_TIP + 0.05, S_HEAD, 72)
		c = np.stack([np.interp(q, s, pts[:, i]) for i in range(3)], 1)
		self.center = (c, q)
		rad = radius(q)
		mids = [-(v + w) / 2 for v, w in zip(-S_BACK[:-1], -S_BACK[1:])][::-1] + list((S_FWD[:-1] + S_FWD[1:]) / 2)
		cuts = list(S_BACK[1:-1][::-1]) + list(S_FWD[:-1])  # joints between CHAIN[i] and CHAIN[i + 1]
		assert len(cuts) == len(mids) - 1

		def body_w(P):
			d = self.along(P)[0]
			w = {}
			before = np.ones(len(P))
			for b, cut in zip(CHAIN, cuts):
				here = smoothstep(cut - 0.31, cut + 0.31, d)
				w[b] = before - here
				before = here
			head = 0.5 * smoothstep(S_HEAD - 0.3, S_HEAD, d)
			w["Neck4"] = before - head
			w["Head"] = head
			return w
		h = c[-1]

		def head_w(P):
			y, z = P[:, 1] - h[1], P[:, 2] - h[2]
			j = smoothstep(SLOT_Y - 0.12, SLOT_Y + 0.06, y) * smoothstep(SLOT_Z + 0.012, SLOT_Z - 0.012, z)
			n = 0.5 * smoothstep(0.12, -0.12, y)
			return {"Head": 1 - j - n * (1 - j), "Jaw": j, "Neck4": n * (1 - j)}
		out = [Part("body", lambda P: sd_polyline(P, c, rad, margin=1.0)[0], 0, body_w, "body", tau=0.03)]
		H = lambda x, y, z: (x, h[1] + y, h[2] + z)
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)

		def add(name, sdf, k, region="head"):
			out.append(Part(name, sdf, k, head_w, region, tau=0.02))
		add("skull", ell(H(0, 0.36, 0.02), (0.44, 0.5, 0.33)), 0.2)
		for sx in (-1, 1):
			add(f"cheek{sx}", ell(H(sx * 0.25, 0.27, -0.06), (0.25, 0.36, 0.24)), 0.12)
			add(f"brow{sx}", ell(H(sx * 0.25, 0.53, 0.19), (0.17, 0.27, 0.13), rot_z(sx * 14)), 0.1)
		add("snout", lambda P: sd_roundcone(P * np.array([0.72, 1, 1]), H(0, 0.55, 0.0), H(0, 0.93, -0.03), 0.25, 0.19), 0.16)
		add("jaw", ell(H(0, 0.62, -0.2), (0.32, 0.5, 0.135)), 0.08)
		return out

	def sdf(self, P):
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else Z.smin(d, v, p.k)
		h = self.center[0][-1]
		y, z = P[:, 1] - h[1], P[:, 2] - h[2]
		d = np.maximum(d, -np.maximum(np.abs(z - self.slot(y)) - 0.025, SLOT_Y - y))
		return np.maximum(d, -P[:, 2])

	@staticmethod
	def slot(y):
		"""Height of the mouth: it curls up into a smile at the corners."""
		return SLOT_Z + 0.07 * smoothstep(0.62, SLOT_Y, y)

	def tongue_mesh(self):
		h = self.center[0][-1]
		V, F = [], []

		def tube(spine, w, t):
			base = len(V)
			for (x, y, z), a, b in zip(spine, w, t):
				V.extend([(x - a, y, z), (x, y, z + b), (x + a, y, z), (x, y, z - b)])
			for i in range(len(spine) - 1):
				for j in range(4):
					k = (j + 1) % 4
					F.append((base + i * 4 + j, base + i * 4 + k, base + i * 4 + 4 + k, base + i * 4 + 4 + j))
			F.append(tuple(base + j for j in (3, 2, 1, 0)))
			e = base + 4 * (len(spine) - 1)
			F.append((e, e + 1, e + 2, e + 3))
		o = lambda x, y: (x, h[1] + y, h[2] + SLOT_Z)
		tube([o(0, 0.38), o(0, 0.54), o(0, 0.7)], [0.062, 0.062, 0.058], [0.022, 0.022, 0.02])
		for sx in (-1, 1):
			tube([o(sx * 0.024, 0.69), o(sx * 0.05, 0.79), o(sx * 0.115, 0.9)], [0.034, 0.028, 0.01], [0.02, 0.018, 0.008])
		return V, F

	def build_mesh(self):
		ob = super().build_mesh()
		me = ob.data
		V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
		tv, tf = self.tongue_mesh()
		n = len(V)
		new = bpy.data.meshes.new("Body")
		new.from_pydata(V + tv, [], F + [tuple(n + i for i in f) for f in tf])
		new.update()
		new.shade_smooth()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		self.kind = np.concatenate([self.kind, np.full(len(tv), TONGUE)])
		self.side = np.concatenate([self.side, np.full(len(tv), "")])
		return ob

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)  # leaves the tongue without weights
		h = self.center[0][-1]
		for i in np.nonzero(self.kind == TONGUE)[0]:
			w = float(smoothstep(0.62, 0.74, ob.data.vertices[int(i)].co.y - h[1]))
			for b, v in (("Tongue", 1 - w), ("TongueTip", w)):
				if v > 0.02:
					ob.vertex_groups[b].add([int(i)], v, "REPLACE")

	def uv_scale(self, c):
		return 2.0 if c[1] > self.center[0][-1][1] + 0.1 else 1.0

	# -- coat --
	COATS = {
		"Green": dict(coat=rgb(128, 146, 66), back=rgb(98, 120, 54), belly=rgb(228, 214, 132), mark=rgb(44, 50, 38), side=rgb(226, 188, 70), iris=rgb(232, 176, 52)),
		"Yellow": dict(coat=rgb(246, 204, 72), back=rgb(232, 176, 48), belly=rgb(255, 240, 180), mark=rgb(70, 50, 40), side=rgb(255, 234, 140), iris=rgb(116, 176, 92)),
		"Red": dict(coat=rgb(190, 92, 56), back=rgb(158, 68, 44), belly=rgb(246, 206, 160), mark=rgb(76, 34, 34), side=rgb(238, 156, 84), iris=rgb(240, 190, 70)),
		"White": dict(coat=rgb(250, 242, 226), back=rgb(246, 230, 206), belly=rgb(255, 250, 242), mark=rgb(230, 164, 78), side=rgb(255, 236, 190), iris=rgb(226, 74, 92), lash=rgb(214, 150, 110), pupil=rgb(120, 24, 44)),
	}

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		s, side, up = self.along(P)
		h = self.center[0][-1]
		x, y, z = P[:, 0], P[:, 1] - h[1], P[:, 2] - h[2]
		ax = np.abs(x)
		on_head = y > 0.05
		r = np.maximum(np.interp(s, *(lambda q: (q, radius(q)))(np.linspace(S_TIP, S_HEAD, 200))), 0.05)
		ang = np.degrees(np.arctan2(np.abs(side), up))  # 0 along the back, 180 under the belly
		sgn = np.where(side > 0, 1.0, 0.0)
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(75, 25, ang) * ~on_head)
		under = smoothstep(104, 124, ang) * ~on_head

		def ovals(step, shift, mid, ls, la):
			"""A row of ovals: every `step` studs, `mid` degrees round from the back, ls long and la degrees half-high."""
			q = s / step + shift
			i = np.floor(q)
			wob = 1 + 0.14 * np.sin(i * 2.4 + sgn * 1.7)
			return np.sqrt(((q - i - 0.5) * step / (ls * wob)) ** 2 + ((ang - mid) / (la * wob)) ** 2)
		thin = smoothstep(-5.0, -3.6, s)  # the pattern shrinks with the tail
		back = ovals(0.66, 0.5 * sgn, 27, 0.235, 21)
		low = ovals(0.66, 0.5 * sgn + 0.5, 84, 0.2, 19)
		body = (~on_head) * smoothstep(0.18, 0.02, y)
		col = mix(col, C["belly"], under)
		col = mix(col, C["side"], 0.95 * smoothstep(1.35, 1.15, low) * body * (1 - under))
		col = mix(col, C["mark"], smoothstep(1.08, 0.94, back) * body)
		col = mix(col, C["mark"], smoothstep(0.74, 0.62, low) * body * (0.5 + 0.5 * thin) * (1 - 0.6 * under))
		# Head: pale lips and chin, a dark band behind the eye, a soft crown.
		lip = SLOT_Z + 0.02
		hd = on_head * 1.0
		col = mix(col, C["back"], 0.75 * hd * smoothstep(0.1, 0.3, z))
		col = mix(col, C["belly"], hd * smoothstep(0.02, 0.2, y) * smoothstep(lip + 0.09, lip + 0.03, z))
		e = self.eyes["R"]["c"] - h
		band = smoothstep(0.085, 0.055, np.abs(z - (e[2] - 0.06 - 0.12 * (e[1] - y)))) * smoothstep(e[1] + 0.02, e[1] - 0.04, y) * smoothstep(-0.2, -0.02, y) * smoothstep(0.17, 0.24, ax)
		col = mix(col, C["mark"], 0.92 * band)
		crown = smoothstep(0.11, 0.07, np.abs(ax - 0.02)) * smoothstep(0.5, 0.34, y) * smoothstep(-0.1, 0.05, y) * smoothstep(0.18, 0.24, z)
		col = mix(col, C["mark"], 0.8 * crown)
		shade = 0.93 + 0.08 * smoothstep(-0.2, 0.9, N[:, 2]) - 0.09 * smoothstep(0.0, -0.8, N[:, 2])
		col = col * shade[:, None]
		for sx in (-1, 1):  # nostrils
			p = self.march(h + np.array([sx * 0.1, 0.98, 0.02]), (sx * 0.35, 0.7, 0.5)) - h
			col = mix(col, C["mark"] * 0.6, smoothstep(1.2, 0.8, _len((np.stack([x, y, z], 1) - p) / np.array([0.034, 0.04, 0.03]))))
			c = e * np.array([sx, 1, 1])
			col = mix(col, C.get("lash", C["mark"]), 0.75 * smoothstep(1.12, 0.92, _len((np.stack([x, y, z], 1) - c) / 0.155)) * hd)
		# Inside the mouth, and the lip line round it.
		gap = np.abs(z - self.slot(y))
		inside = (y > SLOT_Y - 0.03) * smoothstep(0.052, 0.036, gap)
		col = mix(col, rgb(222, 112, 122), inside)
		deep = self.march_depth(P)
		col = mix(col, rgb(112, 44, 58), 0.85 * inside * smoothstep(0.1, 0.02, deep))
		return col

	def march_depth(self, P):
		"""How deep a point of the mouth lies under the closed head."""
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else Z.smin(d, v, p.k)
		return -d

	def paint_all(self, raster, variant):
		img = super().paint_all(raster, variant)
		M, K = raster[2], raster[3]
		own = M & (K == TONGUE)
		for _ in range(3):  # bleed over the edges of its islands
			grow = own.copy()
			for ax in (0, 1):
				for d in (1, -1):
					grow |= np.roll(own, d, ax)
			own = own | (grow & ~M)
		img[own] = rgb(206, 48, 74)
		return img

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=36, ring=60, slit=0.5)

	# -- movement --
	def speeds(self):
		return {c: dict(duty=1.0, exc=float(track(c)[2][-1])) for c in TRACKS}

	def shape(self, clip, t, f):
		"""(ground part, neck keywords, head (yaw, pitch, roll), jaw, tongue out 0..1, tongue wag) of a frame. Degrees."""
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		q = lambda *p: spline(f, p)
		flick = lambda c, w=0.045: pulse(t, c, w)
		if clip in TRACKS:
			alpha, wave = TRACKS[clip]
			x, y = on_track(clip, _S + wave * t)
			y = y - track(clip)[2][-1] * t
			fast = {"Walk": 0.0, "Run": 0.6, "Flee": 1.0}[clip]
			g = self.lay(x, y)
			tongue = max(flick(0.2, 0.06), flick(0.62, 0.06)) if clip == "Walk" else 0
			head = (0.1 * np.interp(S_LIFT, _S, x), HEAD_Y - 0.5 - 0.1 * fast, Z_HEAD - 0.02 - 0.42 * fast + 0.03 * s(2))
			return g, dict(head=head, start=6 * fast), (3 * s(1, 0.1), -2 + 1.5 * s(2), 2 * s(1, 0.3)), -3 - 9 * (clip == "Flee"), tongue, s(6) * tongue
		if clip == "Idle":
			h = rest_heading(_S)
			w = s(1)
			h = h + 0.05 * w * smoothstep(-1, 2, _S) + 0.3 * s(2) * smoothstep(-3.6, -5.2, _S) * (0.4 + 0.6 * pulse(t, 0.5, 0.45))
			br = 0.018 * (1 - math.cos(TAU * 3 * t)) * np.exp(-((_S + 0.2) / 1.5) ** 2)
			out = max(flick(0.14), flick(0.22), flick(0.62), flick(0.7))
			return self.bend(h, br), dict(head=(0.22 * w, HEAD_Y + 0.06 * s(2), Z_HEAD + 0.06 * s(2, 0.0))), (9 * s(1, 0.0), 2.5 * s(2), 0), -4 * out, out, 24 * s(12) * out
		if clip == "Graze":
			taste = max(flick(0.1, 0.035), flick(0.18, 0.035), flick(0.26, 0.035))
			gulp = max(flick(0.44, 0.05), flick(0.58, 0.05), flick(0.72, 0.05))
			swallow = pulse(t, 0.87, 0.12)
			h = rest_heading(_S) + 0.04 * s(1) * smoothstep(0, 2, _S)
			br = 0.02 * (1 + s(3)) * np.exp(-((_S + 0.2) / 1.5) ** 2)
			head = (0.25 * s(1), HEAD_Y + 0.05 + 0.12 * gulp - 0.5 * swallow, 0.44 + 0.06 * gulp + 0.42 * swallow)
			return self.bend(h, br), dict(head=head, start=32, pitch=-30 + 34 * swallow, yaw=10 * s(1)), (13 * s(1), -9 + 4 * gulp + 18 * swallow, 0), -13 * gulp - 4 * taste, taste, 24 * s(24) * taste
		if clip == "Startle":
			# Snatches the head back over an S-bent neck, holds, strikes, and settles.
			coil = q((0, 0), (4, 0.75), (8, 1), (12, 1.04), (14, 0.2), (16, -0.55), (19, -0.4), (25, 0.12), (29, 0.03), (33, 0))
			back, out = max(coil, 0), max(-coil, 0)
			h = rest_heading(_S) * (1 + 0.45 * back - 1.0 * out) + 0.35 * back * np.sin(TAU * _S / 5) * smoothstep(-5, 0, _S)
			lift = 0.25 * back * smoothstep(-3.6, -5.2, _S) * (0.6 + 0.4 * math.sin(f * 2.2))
			head = (0, HEAD_Y - 1.75 * back + 1.5 * out, Z_HEAD + 0.38 * back - 0.55 * out)
			jaw = q((0, 0), (3, -6), (9, -14), (13, -34), (16, -44), (18, -30), (21, -6), (24, -12), (28, -2), (33, 0))
			tongue = q((0, 0), (20, 0), (23, 1), (26, 0.1), (28, 0.8), (31, 0), (33, 0))
			return self.bend(h, lift, (0, 0.35 * out - 0.1 * back)), dict(head=head, start=20 * back), (0, 4 * back + q((0, 0), (12, 0), (16, 14), (20, -6), (26, 0), (33, 0)), 0), jaw, max(tongue, 0), 20 * math.sin(f * 2) * max(tongue, 0)
		if clip == "Struggle":
			k = smoothstep(2.4, -2.0, _S)
			h = 0.95 * np.sin(TAU * (_S / 6.2 + 2 * t)) * (0.55 + 0.45 * k) * smoothstep(3.2, 1.0, _S)
			lift = 0.75 * smoothstep(-2.6, -5.2, _S) * (1 + s(2, 0.2)) + 0.32 * np.exp(-((_S + 0.3) / 0.9) ** 2) * (1 + s(2, 0.7))
			head = (0.75 * s(1), HEAD_Y - 0.75 + 0.35 * s(2, 0.3), Z_HEAD + 0.1 + 0.4 * s(2, 0.05))
			return self.bend(h, lift), dict(head=head, start=25, pitch=8 * s(2, 0.2)), (26 * s(1, 0.12), 14 * s(2, 0.3), -16 * s(1, 0.2)), -22 - 9 * s(3), 0.55 + 0.35 * s(2, 0.1), 22 * s(4)
		if clip == "Exhausted":
			br = 0.5 - 0.5 * math.cos(TAU * 4 * t)
			h = rest_heading(_S) * 1.25 + 0.03 * s(1) * smoothstep(0, 2, _S)
			lift = 0.055 * br * np.exp(-((_S + 0.1) / 1.7) ** 2)
			head = (-0.3, HEAD_Y + 0.25 + 0.02 * s(1), 0.4 + 0.05 * br)
			return self.bend(h, lift), dict(head=head, start=10 + 3 * br, pitch=-6, yaw=8), (8 + 2 * s(1), -2 + 2.5 * br, 7), -9 - 5 * br, 0.8 + 0.1 * br, 6 * s(1)
		raise KeyError(clip)

	@staticmethod
	def facing(d):
		"""Upright rotation that turns +Y to d."""
		return Matrix.Rotation(math.atan2(-d[0], d[1]), 3, "Z") @ Matrix.Rotation(math.atan2(d[2], math.hypot(d[0], d[1])), 3, "X")

	def pose(self, clip, f):
		if clip == "Squint":
			return super().pose(clip, f)
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		ground, neck, (yaw, pitch, roll), jaw, out, wag = self.shape(clip, t, t * n)
		J = self.joints(*self.raise_neck(ground, **neck))
		rig, basis, P = self.rig, {}, {"Root": self.rig.rest["Root"]}
		at = {b: (J[i], J[i + 1]) for i, b in enumerate(CHAIN)}
		R0 = self.rest_joints
		rest = {b: (R0[i], R0[i + 1]) for i, b in enumerate(CHAIN)}

		def put(b, origin, turn):
			M = (turn @ rig.rest[b].to_3x3()).to_4x4()
			M.translation = Vector(origin)
			basis[b] = rig.frame0(P, b).inverted() @ M
			P[b] = M
		for b in [n for n, _ in FWD] + [n for n, _ in BACK]:
			a, z = at[b]
			r = rest[b]
			put(b, z if b.startswith("Tail") else a, self.facing(z - a) @ self.facing(r[1] - r[0]).inverted())
		put("Head", J[-1], Rz(-yaw) @ Rx(pitch) @ Ry(roll))
		basis["Jaw"] = rig.basis("Jaw", Rx(jaw + 3))  # the lips are modelled a little apart
		basis["Tongue"] = rig.basis("Tongue", Rx(-0.45 * jaw), (0, 0.5 * out, 0))
		basis["TongueTip"] = rig.basis("TongueTip", Rx(wag - 14 * out))
		self.lid_basis(basis, *self.lids(clip, t, t * n))
		return basis

	# -- checks and pictures --
	def motion_checks(self, arm, ob, errors):
		super().motion_checks(arm, ob, errors)
		low = [b for b, _ in BACK] + ["Hips", "Spine", "Spine2", "Chest"]  # joints on the ground
		for clip, g in self.speeds().items():
			assign(arm, find_action(clip))
			v = Z.ground_speed(g, self.CLIPS[clip]) / FPS
			line = np.stack(on_track(clip, np.linspace(-20, 30, 10000)), 1)
			slip = 0.0
			for f in range(self.CLIPS[clip] + 1):
				bpy.context.scene.frame_set(f)
				for b in low:
					at = (arm.matrix_world @ arm.pose.bones[b].head)[:2]
					slip = max(slip, float(_len(line - (np.array(at) + [0, v * f])).min()))
			print(f"Anaconda {clip}: {v * FPS:.2f} studs/s, the body stays within {slip:.3f} studs of one track on the ground", flush=True)
			if slip > 0.03:
				errors.append(f"{clip}: the body slips sideways off its track ({slip:.3f})")

	def view(self, name):
		if os.environ.get("Z6_TOP") and name == "side":
			name = "top"
		c = (0, 0.1, 0.5)
		d = Z.unit(dict(side=(1, 0.05, 0.42), q=(0.75, 0.72, 0.42), front=(0.05, 1, 0.16), top=(0.3, 0.0, 1), back=(0.6, -0.75, 0.4))[name])
		return Z.camera(tuple(np.array(c) + d * 14.0), c, lens=42)

	def previews(self):
		super().previews()
		# The shared lineup is laid out for upright animals: this one is long and low.
		Z.render_setup((1600, 640), 16)
		for i, v in enumerate(self.VARIANTS):
			self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb"), ((i - 1.5) * 5.8 - 0.4, 0, 0), -152)
		Z.camera((0, -30, 14), (0, -0.6, 0.3), lens=46)
		Z.render(os.path.join(Z.OUT_PREV, "anaconda_lineup.png"))


if __name__ == "__main__":
	Z.main(Anaconda)
