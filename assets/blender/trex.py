"""Farmerville Tyrannosaurus rex generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/trex.py --preview     # options in zone6_common.py and dino_common.py

The heaviest hunter of the Lava Fields: a huge head, very wide behind the eyes and abruptly narrower in a deep blunt snout,
so that both eyes look forward, on a short, very thick neck; a deep chest, tiny two-fingered arms, massive thighs, and a
long heavy tail that balances it all. Lips hide the teeth when the mouth is shut.
About 24 studs long, 6.4 at the hip joint, 9.8 at the crown.

Measured on the references: skull with depth 0.42 of its length behind the eye and 0.30 at a quarter and at half of it from
the front, with the jaw 0.58; width at the cheeks 0.6 of the length, snout half of that; eye 0.66 to 0.70 of the way back and
0.62 to 0.75 of the upper skull's height up. Body: head 1/7 of the length, back 0.34, chest depth 0.18, tail 0.54.

Clips (24 fps): Idle 72, Walk 40, Run 24 (a fast power walk, never both feet far off the ground), Graze 96 (tips at the hips,
tail up), Startle 33, Flee 20, Struggle 30, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, bands, cone, ell, fbm, main, mix, rgb, rot_x, smoothstep, spline, two_legs)  # noqa: E402, F401
from w2z8_common import MeatEater  # noqa: E402


HS = 1.1  # size of the head against the measures given below


class TRex(MeatEater):
	SPECIES = "TRex"
	VARIANTS = ["Black", "Red", "Ash", "Brown"]
	SPINE = [(-13.2, 8.0, 0.07, 0.07, 0.07), (-11.0, 7.7, 0.21, 0.23, 0.25), (-8.5, 7.32, 0.4, 0.46, 0.54), (-6.0, 7.02, 0.64, 0.72, 0.95),
		(-3.6, 6.9, 0.94, 1.0, 1.5), (-1.4, 6.95, 1.18, 1.25, 1.95), (0.5, 6.95, 1.35, 1.35, 2.35), (2.4, 6.8, 1.52, 1.4, 2.6),
		(4.2, 6.85, 1.42, 1.38, 2.2), (5.5, 7.25, 1.14, 1.3, 1.72), (6.5, 7.9, 0.92, 1.12, 1.3), (7.3, 8.5, 0.8, 0.92, 1.05),
		(8.0, 8.75, 0.66, 0.7, 0.8)]
	TAIL_CUTS = (5.2, 4.2, 3.2, 2.2, 1.1)
	FORE_CUTS = (6.6, 7.6, 8.7, 9.5, 10.3, 11.0)
	RIBS = (6.6, 8.5)
	HIND = dict(x=1.08, top=(0.0, 6.4), knee=(1.2, 4.2), ankle=(-0.75, 1.95), ball=(0.2, 0.42), ground=0.7, toe=0.5, soft=(0.42, 0.3, 0.17, 0.12))
	ARM = dict(top=(0.92, 4.95, 5.85), joint=(1.1, 4.75, 5.1), foot=(1.02, 5.36, 4.86), tip=(0.95, 5.86, 4.55), soft=0.1)
	HEAD_AT, TILT, HEAD_LONG = (7.45, 8.85), 4.0, 3.2 * HS
	LIP = [(a * HS, b * HS) for a, b in ((1.1, -0.52), (1.5, -0.46), (2.2, -0.54), (2.8, -0.44), (3.4, -0.36))]
	JAW_AT = (0.3 * HS, -0.5 * HS)
	MOUTH_DEPTH, MOUTH_INSET = (0.24, 0.24), 0.3
	NOSTRILS = (0.27 * HS, 2.93 * HS, 0.1 * HS, 0.095, 0.05, 35)
	GAPE = 24
	LID = dict(MeatEater.LID, open=42, close=36)
	EYE = dict(r=0.16, sink=0.52, origin=(0.3, 8.45, 9.05), aim=(0.8, 0.5, 0.06), gaze=(0.76, 0.65, 0.0))
	HEAD_LOOK = (0, 0.35, -0.35, 4.6)
	NECK = dict(at=(0, 6.55, 7.95), axis=(0, 0.78, 0.63), reach=2.4)
	VOXEL = 0.062
	LO, HI = (-2.7, -13.6, -0.1), (2.7, 11.4, 10.4)
	SIZE = ((3.2, 5.0), (23, 25.2), (9.2, 10.6))
	TOE, HEEL, SOLE = 1.1, -0.5, 1.0
	SNOUT_Y = 10.0
	SCALE = 0.07
	TRIS = 5400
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
		# Skull: broad behind the eyes, then suddenly narrower.
		self.head("cranium", (0, 0.55, 0.12), (0.72, 0.75, 0.46), 0.2)
		self.head("crest", (0, 0.25, 0.36), (0.7, 0.4, 0.2), 0.2)
		self.head("cheek", (0.52, 0.52, -0.06), (0.44, 0.55, 0.48), 0.2, pair=True)
		self.head("temple", (0.5, 0.84, 0.2), (0.24, 0.28, 0.34), 0.14, pair=True)
		self.head("jugal", (0.54, 0.72, -0.42), (0.34, 0.5, 0.26), 0.2, pair=True)
		self.head_cone("snout", (0, 1.15, 0.0), (0, 2.62, 0.0), 0.5, 0.41, 0.2, squash=(0.78, 1.04))
		self.head_cone("lips", (0.17, 1.2, -0.3), (0.13, 2.68, -0.26), 0.27, 0.25, 0.16, pair=True)
		self.head("tip", (0, 2.78, -0.07), (0.38, 0.42, 0.42), 0.14)
		self.head_cone("nasal", (0, 1.25, 0.46), (0, 2.66, 0.34), 0.17, 0.14, 0.14, squash=(1.25, 0.65))
		self.head("lacrimal", (0.29, 1.42, 0.5), (0.13, 0.28, 0.1), 0.12, pair=True, rot=-8)
		self.head("boss", (0.52, 1.02, 0.53), (0.21, 0.32, 0.1), 0.12, pair=True, rot=4)
		# Jaw: deepest at the back.
		self.head_cone("jaw", (0, 0.5, -0.8), (0, 2.6, -0.68), 0.42, 0.28, 0.12, "jaw", squash=(1.42, 1.0))
		self.head("jawback", (0.44, 0.58, -0.84), (0.33, 0.72, 0.46), 0.2, "jaw", pair=True)
		self.head("chin", (0, 2.7, -0.68), (0.4, 0.38, 0.28), 0.1, "jaw")

	def head(self, name, c, r, k=0.1, region="head", rot=0.0, pair=False):
		super().head(name, tuple(HS * v for v in c), tuple(HS * v for v in r), k * HS, region, rot, pair)

	def head_cone(self, name, p, q, r1, r2, k=0.1, region="head", squash=(1, 1), pair=False):
		super().head_cone(name, tuple(HS * v for v in p), tuple(HS * v for v in q), r1 * HS, r2 * HS, k * HS, region, squash, pair)

	def extras(self):
		places = np.array([0.24, 0.35, 0.46, 0.57, 0.68, 0.79, 0.9])
		self.teeth(True, places, lambda q: 0.2 + 0.16 * float(np.exp(-((q - 0.55) / 0.22) ** 2)), 0.066, inset=0.16, lean=0.2, n=5)
		self.teeth(False, places[1:] - 0.055, 0.22, 0.058, inset=0.16, lean=0.15, n=5)
		self.tongue(1.4, 2.8, 0.24)

	def detail(self, P):
		"""Hands and feet keep more of their triangles."""
		hand = np.linalg.norm(P * np.array([0, 1, 1]) - (0, 5.5, 4.8), axis=1)
		k = np.minimum(super().detail(P), 0.2 + 0.8 * smoothstep(0.8, 1.15, hand))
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
		col = mix(col, C["back"], 0.75 * smoothstep(2.6, 0.7, z + 1.5 * wob) * limb)
		return col * (1 + 0.32 * wob + 0.26 * wild)[:, None]


if __name__ == "__main__":
	main(TRex)
