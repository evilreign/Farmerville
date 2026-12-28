"""Farmerville Tyrannosaurus rex generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/trex.py --preview     # options in zone6_common.py and dino_common.py

The heaviest hunter of the Lava Fields: a huge head, very wide behind the eyes and abruptly narrower in a deep blunt snout,
so that both eyes look forward, on a short, very thick neck; a deep chest, tiny two-fingered arms, massive thighs, and a
long heavy tail that balances it all. Lips hide the teeth when the mouth is shut.
About 24 studs long, 6.4 at the hip joint, 9.8 at the crown.

Measured on the references: bare upper skull 0.18, 0.26, 0.30 and 0.41 of its length deep at 10, 25, 50 and 75% from the front
(here a tenth more), the snout half as wide as the cheeks, which are 0.6 of the length; eye at 0.64 and mouth corner at 0.665 of
the way back. Body: head 1/6 of the length (enlarged by an eighth), chest depth 0.18, tail 0.54.

Clips (24 fps): Idle 72, Walk 40, Run 24 (a fast power walk, never both feet far off the ground), Graze 96 (tips at the hips,
tail up), Startle 33, Flee 20, Struggle 30, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (PIECE, SIDES, bands, cone, ell, fbm, main, mix, rgb, rot_x, smoothstep, spline, monotone, tube, two_legs)  # noqa: E402, F401
from w2z8_common import MeatEater  # noqa: E402
from zone6_common import BODY  # noqa: E402


LONG = 4.0  # length of the skull; shares of it are measured from the tip of the snout backwards (p) and up from the teeth (b)
LEVEL = 0.17  # the b that lies on the head's own axis
# The skull's outline from trex_skull_side.jpg, a tenth deeper for the skin: (p, half width, top, bottom, squareness, share by which
# it is narrower at the top (or, under 0, at the bottom)).
SKULL = [(-0.012, 0.03, 0.035, 0.005, 2.0, 0.1), (0.0, 0.085, 0.085, -0.02, 2.3, 0.15), (0.02, 0.118, 0.132, -0.035, 2.6, 0.18),
	(0.05, 0.142, 0.166, -0.042, 2.8, 0.2), (0.1, 0.16, 0.187, -0.046, 3.0, 0.22), (0.17, 0.166, 0.224, -0.054, 3.0, 0.24),
	(0.25, 0.17, 0.247, -0.06, 3.0, 0.25), (0.38, 0.174, 0.285, -0.052, 3.0, 0.25), (0.5, 0.186, 0.32, -0.036, 3.0, 0.22), (0.57, 0.22, 0.348, -0.03, 3.3, 0.2),
	(0.65, 0.278, 0.38, -0.03, 3.7, 0.2), (0.75, 0.3, 0.395, -0.035, 3.5, 0.26), (0.85, 0.3, 0.38, -0.04, 2.8, 0.32), (0.95, 0.27, 0.33, -0.03, 2.2, 0.35),
	(1.04, 0.2, 0.3, 0.02, 2.0, 0.3)]
MANDIBLE = [(0.01, 0.05, 0.0, -0.085, 2.0, -0.15), (0.025, 0.09, 0.0, -0.14, 2.3, -0.2), (0.055, 0.12, 0.0, -0.178, 2.5, -0.25),
	(0.12, 0.142, 0.0, -0.212, 2.6, -0.27), (0.28, 0.156, 0.0, -0.216, 2.6, -0.3), (0.45, 0.174, 0.0, -0.226, 2.6, -0.3), (0.6, 0.216, 0.0, -0.25, 2.5, -0.33),
	(0.76, 0.255, 0.0, -0.275, 2.4, -0.35), (0.88, 0.25, 0.0, -0.265, 2.3, -0.35), (1.02, 0.2, 0.0, -0.18, 2.0, -0.3)]
# Broad hollows: (p, b, half length, half height, turn in degrees, depth).
HOLLOWS = [(0.455, 0.165, 0.17, 0.095, 18, 0.04), (0.8, 0.2, 0.09, 0.1, 0, 0.016)]


def loft(stations):
	"""A distance in head points (x, p, b), all in shares of LONG: rounded boxes strung along p."""
	st = np.array(stations, float)
	p = np.linspace(st[0, 0], st[-1, 0], 500)
	x, top, low, sq, lean = (monotone(st[:, 0], st[:, k], p) for k in (1, 2, 3, 4, 5))
	way = np.sign(st[0, 5])
	mid = low + (0.36 if way > 0 else 0.64) * (top - low)

	def f(Q):
		q = np.clip(Q[:, 1], p[0], p[-1])
		w, t, l, m, n, e = (np.interp(q, p, v) for v in (x, top, low, mid, sq, np.abs(lean)))
		v = Q[:, 2] - m
		h = np.where(v > 0, t - m, m - l)
		w = w * (1 - e * np.clip(v * way / h, 0, 1.2) ** 1.5)
		return ((np.abs(Q[:, 0]) / w) ** n + (np.abs(v) / h) ** n) ** (1 / n) - 1

	def d(Q):
		over = np.maximum(np.maximum(p[0] - Q[:, 1], Q[:, 1] - p[-1]), 0)
		v = f(Q)
		g = np.sqrt(sum(((f(Q + e) - v) / 2e-3) ** 2 for e in 2e-3 * np.eye(3)))
		e = np.maximum(v / np.maximum(g, 1.0), -0.12)
		return np.where(over > 0, np.hypot(np.maximum(e, 0), over), e)
	return d


def head_at(p, b):
	"""Head coordinates (a, b) in studs of a place on the skull drawing."""
	return (1 - p) * LONG, (b - LEVEL) * LONG


class TRex(MeatEater):
	SPECIES = "TRex"
	VARIANTS = ["Black", "Red", "Ash", "Brown"]
	SPINE = [(-13.2, 8.0, 0.07, 0.07, 0.07), (-11.0, 7.7, 0.21, 0.23, 0.25), (-8.5, 7.32, 0.4, 0.46, 0.54), (-6.0, 7.02, 0.64, 0.72, 0.95),
		(-3.6, 6.9, 0.94, 1.0, 1.5), (-1.4, 6.95, 1.18, 1.25, 1.95), (0.5, 6.95, 1.35, 1.35, 2.35), (2.4, 6.8, 1.52, 1.4, 2.6),
		(4.2, 6.85, 1.42, 1.38, 2.2), (5.5, 7.25, 1.14, 1.3, 1.72), (6.5, 7.9, 1.04, 1.2, 1.45), (7.3, 8.5, 0.98, 1.08, 1.3),
		(8.0, 8.8, 0.84, 0.8, 1.05)]
	TAIL_CUTS = (5.2, 4.2, 3.2, 2.2, 1.1)
	FORE_CUTS = (6.6, 7.6, 8.7, 9.5, 10.3, 11.0)
	RIBS = (6.6, 8.5)
	HIND = dict(x=1.08, top=(0.0, 6.4), knee=(1.2, 4.2), ankle=(-0.75, 1.95), ball=(0.2, 0.42), ground=0.7, toe=0.5, soft=(0.42, 0.3, 0.17, 0.12))
	ARM = dict(top=(0.92, 4.95, 5.85), joint=(1.1, 4.75, 5.1), foot=(1.02, 5.36, 4.86), tip=(0.95, 5.86, 4.55), soft=0.1)
	HEAD_AT, TILT, HEAD_LONG = (7.35, 8.85), 4.0, LONG
	LIP = [head_at(p, b) for p, b in ((0.665, -0.028), (0.55, -0.018), (0.42, -0.026), (0.27, -0.046), (0.12, -0.04), (-0.08, -0.028))]
	JAW_AT = head_at(0.97, 0.03)
	MOUTH_DEPTH, MOUTH_INSET = (0.34, 0.4), 0.4
	NOSTRILS = (0.12 * LONG, *head_at(0.075, 0.105), 0.12, 0.07, 30)
	GAPE = 24
	LID = dict(MeatEater.LID, open=42, close=36)
	EYE = dict(r=0.21, sink=0.68, origin=(0.3, 8.44, 9.04), aim=(0.8, 0.5, 0.06), gaze=(0.76, 0.65, 0.0))
	HEAD_LOOK = (0, 0.4, -0.35, 5.2)
	NECK = dict(at=(0, 6.55, 7.95), axis=(0, 0.78, 0.63), reach=2.4)
	VOXEL = 0.062
	LO, HI = (-2.7, -13.6, -0.1), (2.7, 11.9, 10.7)
	SIZE = ((3.2, 5.0), (23, 25.2), (9.2, 10.6))
	TOE, HEEL, SOLE = 1.1, -0.5, 1.0
	SNOUT_Y = 10.0
	SCALE = 0.07
	TRIS, MAX_TRIS = 5400, 9500
	START_AIR = 0.12
	GAIT = two_legs(6.4, walk=(40, 0.66, 0.62, 0.075), run=(24, 0.5, 0.74, 0.1), flee=(20, 0.46, 0.8, 0.12), track=0.045)
	M = dict(look=14, tail=4,
		walk=dict(bob=0.02, roll=3, yaw=4, pump=2.5, tail=5, sway=0.035),
		run=dict(bob=0.022, roll=2.5, yaw=4.5, pitch=-3, neck=-6, pump=2.5, tail=5, lift=-3, jaw=-3),
		flee=dict(bob=0.028, roll=2.5, yaw=5, pitch=-4, neck=-10, pump=3, tail=6, lift=-4, jaw=-9),
		graze=dict(hips=-44, chest=-10, neck=-34, head=16, crouch=0.2, up=0.1),
		startle=dict(jump=0.055, crouch=0.07, pitch=7, neck=8),
		struggle=dict(thrash=13, pitch=5),
		exhausted=dict(crouch=0.1, pitch=-7, neck=-22, head=8))
	COATS = {
		"Black": dict(hide=rgb(70, 58, 50), back=rgb(38, 33, 31), belly=rgb(134, 112, 92), band=rgb(196, 92, 34), dark=rgb(24, 18, 16),
			lid=rgb(84, 66, 54), iris=rgb(226, 140, 36), claw=rgb(52, 46, 42)),
		"Red": dict(hide=rgb(122, 58, 40), back=rgb(62, 32, 26), belly=rgb(178, 128, 98), band=rgb(52, 28, 24), dark=rgb(32, 16, 14),
			lid=rgb(128, 68, 50), iris=rgb(222, 156, 48), claw=rgb(54, 42, 38)),
		"Ash": dict(hide=rgb(134, 130, 124), back=rgb(74, 72, 72), belly=rgb(188, 182, 170), band=rgb(58, 56, 58), dark=rgb(36, 34, 35),
			lid=rgb(136, 130, 124), iris=rgb(206, 132, 40), claw=rgb(58, 55, 54)),
		"Brown": dict(hide=rgb(112, 80, 54), back=rgb(58, 40, 29), belly=rgb(176, 146, 110), band=rgb(46, 32, 25), dark=rgb(30, 21, 16),
			lid=rgb(122, 90, 64), iris=rgb(212, 142, 44), claw=rgb(54, 45, 38)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.3, "thighL": 0.42, "thighR": 0.42, "hamL": 0.38, "hamR": 0.38}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((1.55, 0.92), 0.88, (0.75, 0.5), (0.51, 0.47), flat=0.7, k=0.4, lean=0.12)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.72, -1.3, 6.2), (0.62, 1.5, 1.05), rot_x(12)), 0.6, w, "torso", 0.25)
			self.add("kneecap" + s, ell((x, 1.24, 4.14), (0.52, 0.5, 0.72), rot_x(-15)), 0.4, w, "leg")
			self.add("heel" + s, ell((x, -0.84, 2.0), (0.32, 0.34, 0.42)), 0.2, w, "leg")
			a = self.arm_w(s)
			self.add("shoulder" + s, ell((sx * 0.85, 4.85, 6.15), (0.4, 0.65, 0.8), rot_x(20)), 0.4, a, "torso", 0.2)
		self.heavy_foot([(-26, 1.0), (0, 1.38), (26, 1.05)], (0.37, 0.24), (0.5, 0.18), (0.6, 0.64, 0.38), inner=(0.95, 0.3, 0.13, (0.26, 0.09)), k=0.12)
		self.arm_parts((0.36, 0.25), (0.24, 0.18), k=0.25)
		self.hand((0.16, 0.22, 0.22), [(0.1, 0.34, 0.27, 0.115, (0.28, 0.095)), (-0.1, -0.16, 0.3, 0.11, (0.26, 0.09))])
		# Skull and lower jaw follow the drawing; on them the brow with its ridge to the snout, the cheekbone and the jowl.
		self.lofted("skull", SKULL, 0.05, "head")
		self.lofted("jaw", MANDIBLE, 0.025, "jaw")
		self.ridge("brow", [(0.24, 0.76, 0.293), (0.249, 0.68, 0.301), (0.224, 0.6, 0.292), (0.15, 0.49, 0.272), (0.1, 0.35, 0.25)],
			(0.028, 0.043, 0.039, 0.026, 0.016), 0.05)
		self.ridge("jugal", [(0.185, 0.47, 0.03), (0.235, 0.6, 0.045), (0.262, 0.74, 0.07), (0.262, 0.86, 0.11)], (0.02, 0.034, 0.042, 0.03), 0.05)
		self.head("jowl", (0.2 * LONG, *head_at(0.85, -0.075)), (0.105 * LONG, 0.16 * LONG, 0.185 * LONG), 0.09 * LONG, "jaw", pair=True)

	def lofted(self, name, stations, k, region):
		d = loft(stations)

		def f(P):
			a, b = self.head_ab(P)
			return LONG * d(np.stack([P[:, 0], LONG - a, b + LEVEL * LONG], 1) / LONG)
		self.add(name, f, k * LONG, self.head_w, region)

	def ridge(self, name, pts, rad, k):
		"""A low ridge on both sides through skull points (x, p, b) in shares of LONG."""
		for sx in (-1, 1):
			self.add(name, tube([self.hp(sx * x * LONG, *head_at(p, b)) for x, p, b in pts], [r * LONG for r in rad]), k * LONG, self.head_w, "head")

	def sdf(self, P):
		"""The base's, with the broad hollow in front of the eye and the shallow one behind the cheekbone."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.3)[0]
		if len(m):
			d[m] += LONG * self.hollow(P[m])
		return d

	def hollow(self, P):
		"""Depth of the hollows of the face, in shares of LONG."""
		a, b = self.head_ab(P)
		p, b, out = 1 - a / LONG, b / LONG + LEVEL, np.zeros(len(P))
		for p0, b0, rp, rb, turn, deep in HOLLOWS:
			c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
			u, v = (p - p0) * c + (b - b0) * s, (b - b0) * c - (p - p0) * s
			out += deep * smoothstep(1.0, 0.0, np.hypot(u / rp, v / rb))
		return out * smoothstep(0.03, 0.09, np.abs(P[:, 0]) / LONG)

	def cut_mouth(self, V, F):
		"""The base's; the lining of the two cheeks then ends at the same points in the middle, or a dark slit shows at the back."""
		V, F, skin = super().cut_mouth(V, F)
		n = (len(V) - skin) // 10  # five rows in each jaw
		for row in (4, 9):
			i, j = skin + row * n, skin + row * n + n - 1
			V[i] = V[j] = (V[i] + V[j]) / 2
			self.fixed[j] = self.fixed[i]
		return V, F, skin

	def extras(self):
		places = np.linspace(0.14, 0.94, 9)
		self.teeth(True, places, lambda q: 0.27 + 0.17 * float(np.exp(-((q - 0.66) / 0.24) ** 2)), lambda q: 0.092 + 0.032 * float(np.exp(-((q - 0.66) / 0.3) ** 2)),
			inset=0.2, lean=0.2, n=6)
		self.teeth(False, places[1:] - 0.05, lambda q: 0.22 + 0.1 * float(np.exp(-((q - 0.7) / 0.25) ** 2)), 0.086, inset=0.2, lean=0.15, n=5)
		self.tongue(1.9, 3.4, 0.28)

	def detail(self, P):
		"""Hands, feet, brow and the front of the snout keep more of their triangles."""
		hand = np.linalg.norm(P * np.array([0, 1, 1]) - (0, 5.5, 4.8), axis=1)
		k = np.minimum(super().detail(P), 0.2 + 0.8 * smoothstep(0.8, 1.15, hand))
		a, b = self.head_ab(P)
		q, v = 1 - a / LONG, b / LONG + LEVEL
		for p0, b0, reach in ((0.65, 0.33, 0.17), (0.04, 0.05, 0.17)):
			k = np.minimum(k, 0.1 + 0.9 * smoothstep(0.7, 1.3, np.hypot(q - p0, v - b0) / reach))
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.6, 1.1, P[:, 2]))

	def uv_scale(self, c):
		return 1.0 + 0.5 * (super().uv_scale(c) - 1)

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail rises as the body tips, but does not stand on end
			for i, k in enumerate((0.3, 0.15, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":  # a heavy hop: the toes hardly hang
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=-0.02 * self.HIP * air, dz=0.01 * self.HIP * air, pitch=-6 * air, blend=0.1 * self.HIP)
		return super().leg_target(clip, t, f, key, leg, P)

	# -- checks --
	def self_check(self, clips=None, every=1):
		"""The base's, but the claws of the hands are held against everything except the arms: they are stiffly joined to fingers so
		thin that the base can't tell the inside from the outside of one, and reports a claw standing in front of its own finger."""
		own = [(k, p, p["name"]) for k, p in enumerate(self.pieces) if p["name"].startswith("handclaw")]
		for _, p, name in own:
			p["name"] = "tooth" + name  # a name the base passes over
		try:
			bad = super().self_check(clips, every)
		finally:
			for _, p, name in own:
				p["name"] = name
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == BODY
		free = body.copy()
		free[body] = self.regions(rest[body]) != "arm"
		faces = [tuple(p.vertices) for p in self.ob.data.polygons if all(free[i] for i in p.vertices)]
		claws = np.nonzero(np.isin(self.kind, [PIECE + k for k, _, _ in own]))[0]
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			deep = 0.0
			for f in range(0, self.CLIPS[clip] + 1, 2 * every):
				V = self.pose_verts(clip, f)
				tree = BVHTree.FromPolygons(V.tolist(), faces)
				for i in claws:
					at, nrm, _, dist = tree.find_nearest(Vector(V[i]))
					if (Vector(V[i]) - at).dot(nrm) < 0:
						deep = max(deep, dist)
			if deep > 0.012 * self.HIP:
				bad.append(f"{clip}: a claw of the hand is {deep:.2f} inside the body")
				print("  WRONG " + bad[-1], flush=True)
		print(f"  hands: {len(claws)} points of their claws held against {len(faces)} faces of the body", flush=True)
		return bad

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.55, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.7, 4, 2) - 0.5)
		a, b = self.head_ab(P)
		head = np.isin(region, ["head", "jaw"])
		on = smoothstep(0.0, 0.8, a) * head
		h = mix(h[:, None], (b / 0.75 + 0.1)[:, None], on)[:, 0]
		limb = np.where(head, 0.0, smoothstep(0.0, 0.6, self.once("off", P, lambda: self.trunk(P))))
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		col = np.tile(C["hide"], (len(P), 1))
		low = smoothstep(-0.3, -0.95, h + 0.7 * wob + 0.3 * wild)
		col = mix(col, C["belly"], np.maximum(0.8 * low * (1 - limb), 0.45 * inner * limb * smoothstep(1.5, 3.5, z)))
		# Broad soft stripes from the back down the flanks and thighs, narrower to the end of the tail.
		q = s * self.trunk.L[-1]
		stripe = bands(q + 1.8 * wob + 0.5 * wild + 0.4 * h, 3.0, 0.46 + 0.2 * np.clip(-h, -0.6, 0.6), 0.4)
		where = smoothstep(-0.95, -0.35, h + 0.5 * wob) * smoothstep(1.02, 0.55, h + 0.3 * wild) * smoothstep(2.4, 4.4, z + wob) * (1 - on)
		col = mix(col, C["band"], 0.85 * stripe * where)
		col = mix(col, C["back"], 0.88 * smoothstep(0.35, 0.95, h + 0.7 * wob + 0.3 * wild) * (1 - 0.7 * limb))
		# The face: dark over the snout and round the eye, a warm streak along the cheek.
		cheek = on * smoothstep(0.42, 0.1, np.abs(b + 0.12 + 0.25 * wild)) * smoothstep(2.5, 1.2, a + 1.2 * wob)
		col = mix(col, C["band"], 0.5 * cheek)
		q, v = 1 - a / LONG, b / LONG + LEVEL
		ridge = on * smoothstep(0.045, 0.012, np.abs(v - np.interp(q, (0.35, 0.49, 0.6, 0.76), (0.25, 0.3, 0.335, 0.32)))) * smoothstep(0.3, 0.45, q) * smoothstep(0.84, 0.72, q)
		ridge = ridge * smoothstep(0.05, 0.1, np.abs(x) / LONG)
		col = col * (1 + 0.55 * ridge)[:, None]
		col = mix(col, C["dark"], 0.2 * on * np.clip(self.hollow(P) / 0.04, 0, 1))
		col = mix(col, C["back"], 0.75 * smoothstep(2.6, 0.7, z + 1.5 * wob) * limb)
		return col * (1 + 0.32 * wob + 0.26 * wild)[:, None]


if __name__ == "__main__":
	main(TRex)
