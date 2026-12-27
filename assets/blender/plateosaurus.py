"""Farmerville plateosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/plateosaurus.py --preview     # options in zone6_common.py and dino_common.py

A big early long-neck that walks on its hind legs: a pear-shaped body, narrow in the chest and deepest at the belly, a
long slim neck in a gentle curve, a small narrow head with a deep snout, a heavy tail held level as a counterweight,
thick thighs over stout four-toed feet, and strong arms with the palms turned inwards and one big hooked thumb claw.
About 17.6 studs long, 5.2 at the hip, 8.6 at the crown.

Clips (24 fps): Idle 72, Walk 34, Run 20 (a heavy trot), Graze 96 (bends at the hips, lifts its head to chew), Startle 33
(a lurch and a small hop), Flee 16, Struggle 30, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, Dino, _len, bands, blob, cone, ell, fbm, main, mix, rgb, rot_x, smoothstep, spline, two_legs, unit)  # noqa: E402

# The right hand: palm inwards, so the fingers lie one below the other, the thumb in front.
WRIST = np.array([0.9, 3.72, 3.12])
HAND = unit((-0.05, 0.62, -0.78))  # the way the fingers point
AHEAD = unit((0.0, 0.78, 0.62))  # across the palm, towards the thumb
# Fingers, thumb first: place across the palm, splay towards the thumb, length, radius, claw (length, radius)
FINGERS = [(0.22, 0.85, 0.27, 0.105, (0.44, 0.098)), (0.15, 0.3, 0.46, 0.09, (0.24, 0.07)), (0.02, -0.02, 0.5, 0.085, (0.2, 0.065)),
	(-0.1, -0.34, 0.4, 0.075, None), (-0.19, -0.68, 0.3, 0.068, None)]


class Plateosaurus(Dino):
	SPECIES = "Plateosaurus"
	VARIANTS = ["Olive", "Green", "Umber", "Blue"]
	SPINE = [(-9.0, 4.95, 0.05, 0.05, 0.05), (-7.0, 4.85, 0.17, 0.19, 0.2), (-5.0, 4.88, 0.35, 0.4, 0.45), (-3.2, 5.05, 0.6, 0.64, 0.85),
		(-1.6, 5.25, 0.94, 0.84, 1.28), (-0.2, 5.4, 1.2, 0.9, 1.52), (1.3, 5.4, 1.3, 0.92, 2.05), (2.6, 5.45, 1.08, 0.85, 1.62),
		(3.6, 5.62, 0.78, 0.74, 1.08), (4.45, 6.0, 0.57, 0.6, 0.76), (5.3, 6.68, 0.42, 0.44, 0.5), (6.02, 7.48, 0.32, 0.35, 0.36),
		(6.6, 8.05, 0.255, 0.28, 0.28), (7.25, 8.27, 0.22, 0.22, 0.22)]
	TAIL_CUTS = (4.4, 3.5, 2.6, 1.7, 0.8)
	FORE_CUTS = (5.6, 6.9, 8.2, 9.2, 10.15, 11.2, 12.4)
	RIBS = (5.2, 8.0)
	HIND = dict(x=0.8, top=(-0.3, 5.2), knee=(0.8, 3.2), ankle=(-0.5, 1.3), ball=(0.12, 0.34), ground=0.42, toe=0.4, soft=(0.34, 0.24, 0.14, 0.1))
	ARM = dict(top=(0.8, 3.5, 4.9), joint=(1.0, 2.88, 3.86), foot=tuple(WRIST), tip=tuple(WRIST + 0.6 * HAND), soft=0.12)
	HEAD_AT, TILT, HEAD_LONG = (7.1, 8.26), 14.0, 1.45
	LIP = [(0.6, -0.17), (0.8, -0.13), (1.1, -0.125), (1.4, -0.16), (1.65, -0.17)]
	JAW_AT = (0.16, -0.22)
	MOUTH_DEPTH, MOUTH_INSET = (0.09, 0.07), 0.16
	NOSTRILS = (0.1, 1.27, 0.06, 0.062, 0.034, 28)
	MEAL = 0.12  # the base's curve for the bites dips 0.09 below it
	GAPE = 19
	LID = dict(Dino.LID, close=38, low_close=32)
	EYE_UV = (5.0, 3.6)
	EYE = dict(r=0.088, sink=0.66, origin=(0.02, 7.7, 8.21), aim=(1, 0.02, 0.1), gaze=(0.9, 0.42, 0.04))
	HEAD_LOOK = (0, 0.1, -0.1, 1.9)
	NECK = dict(at=(0, 5.35, 6.75), axis=(0, 0.8, 0.66), reach=1.5)
	VOXEL = 0.046
	LO, HI = (-2.1, -9.3, -0.1), (2.1, 9.1, 9.1)
	SIZE = ((2.3, 3.6), (17, 18.6), (8.1, 9.0))
	TOE, HEEL, SOLE = 0.75, -0.45, 1.0
	TRIS = 5100
	NET = (0.2, 0.1)
	WRINKLES = 0.13
	FACE_DETAIL = 0.2
	GAIT = two_legs(5.2, walk=(34, 0.64, 0.6, 0.075), run=(20, 0.42, 0.66, 0.11), flee=(16, 0.36, 0.76, 0.13), track=0.035)
	M = dict(graze=dict(hips=-20, chest=-7, neck=-88, head=46, crouch=0.12, up=0.17), run=dict(lift=-1), flee=dict(pitch=-4, neck=-14, lift=-1),
		startle=dict(jump=0.085, crouch=0.07, pitch=6, neck=9))
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(4.55, 6.75), (4.25, 6.3), (4.15, 5.75), (4.3, 5.35)], 0.06, 0.08, 1),  # foot of the neck
		([(5.05, 7.05), (4.85, 6.7), (4.85, 6.3)], 0.035, 0.06, 1),
		([(3.0, 5.9), (2.7, 5.3), (2.65, 4.7), (2.9, 4.2)], 0.06, 0.09, 1),  # behind the shoulder
		([(1.05, 5.3), (1.35, 4.7), (1.4, 4.2), (1.15, 3.7)], 0.045, 0.1, -1),  # in front of the thigh
		([(2.5, 4.35), (1.95, 3.95), (1.3, 3.85)], 0.04, 0.08, 1),  # belly
		([(-0.1, 3.0), (0.45, 2.84), (1.2, 2.82)], 0.022, 0.07, 1),  # knee
		([(-0.9, 1.75), (-0.4, 1.6), (0.1, 1.7)], 0.03, 0.05, 1),  # ankle
		([(2.6, 4.15), (2.95, 4.0), (3.3, 4.15)], 0.03, 0.05, 1),  # elbow
	]
	COATS = {
		"Olive": dict(hide=rgb(140, 124, 78), back=rgb(62, 55, 37), belly=rgb(224, 208, 162), dark=rgb(44, 38, 28), rim=rgb(150, 134, 88), lid=rgb(158, 140, 96), iris=rgb(150, 92, 38), claw=rgb(92, 78, 60)),
		"Green": dict(hide=rgb(128, 138, 104), back=rgb(98, 110, 80), belly=rgb(212, 210, 172), dark=rgb(48, 54, 42), rim=rgb(156, 162, 128), band=rgb(58, 70, 50), lid=rgb(152, 158, 120), iris=rgb(164, 122, 48), claw=rgb(88, 86, 72)),
		"Umber": dict(hide=rgb(146, 98, 62), back=rgb(80, 50, 34), belly=rgb(222, 184, 138), dark=rgb(52, 32, 22), rim=rgb(156, 108, 72), lid=rgb(186, 138, 98), iris=rgb(168, 104, 40), claw=rgb(78, 62, 50)),
		"Blue": dict(hide=rgb(130, 132, 134), back=rgb(78, 82, 90), belly=rgb(204, 200, 184), dark=rgb(38, 42, 50), rim=rgb(136, 144, 152), throat=rgb(238, 222, 180), lid=rgb(142, 146, 148), iris=rgb(156, 100, 44), claw=rgb(80, 80, 82)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.24, "thighL": 0.34, "thighR": 0.34, "hamL": 0.3, "hamR": 0.3}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((0.95, 0.52), 0.5, (0.44, 0.25), (0.25, 0.24), flat=0.74, k=0.32, lean=0.1)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The big tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.62, -0.95, 4.7), (0.5, 1.15, 0.8), rot_x(12)), 0.5, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 0.8, 3.16), (0.34, 0.32, 0.5), rot_x(-15)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.56, 1.36), (0.2, 0.22, 0.28)), 0.15, w, "leg")
			a = self.arm_w(s)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.05, 0.02), (0.22, 0.24, 0.26)), 0.15, a, "arm")
			self.add("shoulder" + s, ell((sx * 0.6, 3.35, 5.05), (0.36, 0.55, 0.72), rot_x(20)), 0.35, a, "torso", 0.15)
		self.toes("B", [(-42, 0.5), (-14, 0.78), (8, 0.92), (32, 0.72)], (0.2, 0.13), k=0.08, claw=(0.32, 0.105), pad=(0.36, 0.42, 0.2))
		self.arm_parts((0.36, 0.23), (0.25, 0.15), k=0.25)
		self.hands()
		self.head("cranium", (0, 0.26, 0.05), (0.22, 0.34, 0.25), 0.12)
		self.head_cone("snout", (0, 0.5, 0.0), (0, 1.27, 0.0), 0.24, 0.165, 0.1, squash=(0.72, 1.1))
		self.head("nose", (0, 1.15, 0.1), (0.1, 0.24, 0.08), 0.08)
		self.head("cheek", (0.11, 0.45, -0.12), (0.1, 0.3, 0.17), 0.08, pair=True)
		self.head("brow", (0.13, 0.54, 0.16), (0.06, 0.2, 0.06), 0.06, pair=True)
		self.head_cone("jaw", (0, 0.14, -0.24), (0, 1.27, -0.215), 0.15, 0.078, 0.07, "jaw", squash=(0.95, 1.0))

	def hands(self):
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(AHEAD, HAND), AHEAD, HAND], 1) * m[:, None]
			self.add("palm" + s, ell((WRIST + 0.14 * HAND) * m, (0.12, 0.25, 0.27), R), 0.08, w, "arm")
			for i, (at, splay, long, r, claw) in enumerate(FINGERS):
				d = unit(HAND + splay * AHEAD)
				a = WRIST + 0.24 * HAND + at * AHEAD
				b = a + d * long
				self.add(f"finger{s}{i}", cone(a * m, b * m, r, r * 0.8), 0.03, w, "arm", 0.02)
				if claw:
					self.claw(f"handclaw{s}{i}", b * m, (d + (-0.12, 0, 0)) * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=0.75 if i == 0 else 0.4)

	def extras(self):
		places = np.linspace(0.3, 0.97, 8)
		self.teeth(True, places, 0.036, 0.019, inset=0.03, lean=0.05, n=4)
		self.teeth(False, places - 0.03, 0.028, 0.017, inset=0.035, lean=0.05, n=4)
		self.tongue(0.68, 1.22, 0.075)

	def detail(self, P):
		"""Hands, feet and the neck keep more of their triangles too: long thin ones show as slits where the neck bends."""
		hand = _len((P - (WRIST + 0.3 * HAND) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)))
		k = np.minimum(super().detail(P), 0.22 + 0.78 * smoothstep(0.75, 1.1, hand))
		k = np.minimum(k, 1 - 0.65 * smoothstep(4.3, 5.0, P[:, 1]) * smoothstep(5.0, 5.6, P[:, 2]))
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.4, 0.8, P[:, 2]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.45, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":  # the toes hang less than the base's: the hop is low
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=-0.02 * self.HIP * air, dz=0.02 * self.HIP * air, pitch=-9 * air, blend=0.1 * self.HIP)
		return super().leg_target(clip, t, f, key, leg, P)

	# -- colours --
	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			h = np.where(head, mix(h[:, None], (b / 0.25 - 0.1)[:, None], smoothstep(0.0, 0.5, a))[:, 0], h)
			return h, np.where(head, 0.0, smoothstep(0.0, 0.5, self.trunk(P)))
		return self.once("heights", P, f)

	def counter(self, P, N, region, C):
		"""The base's dark back and pale belly, but going over softly from the trunk to the limbs: no edge round the thigh."""
		h, limb = self.heights(P, region)
		wob = self.once("wob", P, lambda: fbm(P, 0.85, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.1, 3, 2) - 0.5)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		back = smoothstep(-0.05, 0.85, h + 0.8 * wob + 0.35 * wild)
		low = smoothstep(-0.12, -0.8, h + 0.6 * wob + 0.25 * wild)
		foot = smoothstep(1.5, 0.3, P[:, 2] + 0.8 * wob)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.6 * limb), 0.6 * foot * limb))
		col = mix(col, C["belly"], low * (1 - limb) + 0.6 * inner * limb * (1 - foot))
		return col * (1 + 0.32 * wob + 0.24 * wild)[:, None]

	def relief(self, P, region):
		"""The trunk's wrinkles go over softly into the rings round the limbs."""
		limb = smoothstep(0.1, 0.7, self.heights(P, region)[1])
		skull = np.isin(region, ["head", "jaw"])
		net, wr = super().relief(P, np.where(skull, region, "torso"))
		return net, 0.6 * wr * (1 - limb) + super().relief(P, np.where(skull, region, "leg"))[1] * limb

	def pattern(self, P, N, region, C):
		col = self.counter(P, N, region, C)
		s, _ = self.along(P)
		h, limb = self.heights(P, region)
		wob = self.once("wob2", P, lambda: fbm(P, 0.7, 3, 5) - 0.5)
		trunk = region != "head"
		if "band" in C:  # soft bands over the back, fading out down the flanks
			b = bands(s * self.trunk.L[-1] + 0.8 * wob, 1.25, 0.4, 0.3)
			col = mix(col, C["band"], 0.62 * b * smoothstep(-0.55, 0.4, h + 0.6 * wob) * trunk * (1 - 0.5 * smoothstep(0.75, 0.9, s)))
		if "throat" in C:
			under = smoothstep(0.0, -0.5, h + 0.5 * wob) * smoothstep(0.58, 0.68, s) * (1 - limb)
			col = mix(col, C["throat"], 0.9 * under)
		return col


if __name__ == "__main__":
	main(Plateosaurus)
