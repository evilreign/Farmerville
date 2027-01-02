"""Farmerville armadillo generator (Blender 5.x, run as a Python module): a nine-banded armadillo.

    python assets/blender/banded_armadillo.py --look side,three,head,Run:3   # pictures in /tmp/finish/Armadillo (rough_animal.py)
    python assets/blender/banded_armadillo.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `armadillo()` in rough_shapes.py, sculpted after the photos Alex picked;
rough_hoofed.py gives it bones and steps.

Variants: Brown, Grey, Pink, Golden.
Clips (24 fps, in place):
    Idle       72  sniffs the air, ears twitching
    Walk       20  a busy trundle, nose low
    Run        10  a scurry
    Graze      96  digs with its nose in the grass
    Startle    33  (not looped) springs straight up, as real ones do
    Flee        8  a flat-out scurry, the back bending
    Struggle   24  tucks its head and wriggles
    Exhausted  72  sunk low, slow breaths
    Squint     48  (lids only, lagoon_kit.py)
Ground speeds: Walk 0.89, Run 3.31, Flee 5.83 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import Rx, Ry, Rz, V, mix, pulse, rgb, smoothstep, spline  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402
from rough_kit import cells  # noqa: E402

TAU = 2 * math.pi
BODY, SHELL, HORN, TONGUE, TOOTH, HOOF = (R.KINDS.index(k) for k in ("body", "shell", "horn", "tongue", "tooth", "hoof"))
BAND = .5      # the nine bands: this far apart, from y = 2 back to -2.5, as sculpted


class Armadillo(Hoofed):
	SPECIES = "Armadillo"
	VARIANTS = ["Brown", "Grey", "Pink", "Golden"]
	GAZE = (.93, .34, .1)
	SIDE_Y = -.6
	HEAD_Y = 5.0
	SIZE_RANGE = ((1.3, 2.0), (4.6, 6.4), (1.5, 2.1))
	LEGS = {
		"F": dict(top=(1.45, 2.75, 3.5), knee=(1.7, 2.7, 2.0), ankle=(1.75, 3.15, .9), toe=(1.75, 4.5, .1), top_z=(2.0, 3.5), wide=(1.0, 1.9)),
		"B": dict(top=(1.55, -3.6, 3.6), knee=(1.85, -3.7, 2.1), ankle=(1.85, -4.55, 1.0), toe=(1.85, -3.2, .1), top_z=(2.2, 3.7), wide=(1.2, 2.1)),
	}
	LOW = -.3
	HAM = .5, 0., 0.
	TRUNK = (0, -4.6, 3.7), (0, -1.6, 4.0), (0, 1.2, 4.0)
	NECKS = (0, 3.7, 3.9), (0, 5.15, 4.1), (0, 9.5, 2.6)
	NECK_SOFT, BACK_SOFT = (.9, .6), 2.0
	TAIL = (0, -5.75, 2.85), (0, -7.7, 1.68), (0, -9.8, .9), (0, -12.2, .55), (0, -14.4, .45)
	TAIL_WIDE = (1.3, 1.7)
	EAR = (.55, 5.5, 4.95), (1.15, 5.05, 6.85), .9
	CONTACT = {"F": (-.1, .32), "B": (-.14, .3)}
	MAXANG = {"F": 50, "B": 50}
	RAISE = dict(Graze=dict(Neck=6, Head=6), Struggle=dict(Neck=5, Head=6), Exhausted=dict(Tail1=-4))
	CLIPS = {"Idle": 72, "Walk": 20, "Run": 10, "Graze": 96, "Startle": 33, "Flee": 8, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=.89, phase={"BL": 0.0, "FL": .25, "BR": .5, "FR": .75}, duty={"F": .62, "B": .62}, center={"F": .02, "B": .06}, lift={"F": .13, "B": .12}, flex={"F": 35, "B": 30}),
		"Run": dict(v=3.31, phase={"BL": 0.0, "FR": .05, "BR": .5, "FL": .55}, duty={"F": .4, "B": .4}, center={"F": .03, "B": .08}, lift={"F": .17, "B": .15}, flex={"F": 50, "B": 45}),
		"Flee": dict(v=5.83, phase={"BL": 0.0, "BR": .12, "FL": .48, "FR": .6}, duty={"F": .32, "B": .32}, center={"F": .04, "B": .1}, lift={"F": .2, "B": .18}, flex={"F": 55, "B": 50}),
	}
	HOP = (8, 13, 18)
	VIEW = dict(size=5.0, mid=.9, gap=.7, eye_at=(0, 1.65, .8), eye_size=1.5, action=dict(Startle=(4, 9, 13, 17, 21), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 1.1, 1.0), axis=(0, 1, 0), reach=.6)
	LOOK = {
		"Brown": dict(iris=(64, 42, 32), pupil=(13, 10, 9), white=(70, 50, 44), iris_r=.9, pupil_r=.5),
		"Grey": dict(iris=(52, 46, 50), pupil=(13, 11, 12), white=(66, 56, 58), iris_r=.9, pupil_r=.5),
		"Pink": dict(iris=(110, 62, 58), pupil=(26, 14, 15), white=(140, 88, 86), iris_r=.9, pupil_r=.5),
		"Golden": dict(iris=(88, 54, 26), pupil=(16, 11, 8), white=(92, 62, 40), iris_r=.9, pupil_r=.5),
	}
	LID = {"Brown": (150, 108, 90), "Grey": (142, 112, 106), "Pink": (224, 160, 150), "Golden": (190, 138, 90)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names(tails=4)

	def drop(self, P, kind):
		"""The soft body where the shell has closed over it, and the shell's inside high up."""
		if kind != "body":
			return np.zeros(len(P), bool)
		return (self.depth("shell", P) < -.3) & (P[:, 1] < 4.0) & (P[:, 1] > -5.0) & (P[:, 2] > 3.0)

	def weights(self, P, kind, jaw):
		W = super().weights(P, np.where(kind == HORN, HOOF, kind), jaw)      # the claws go with the feet
		sh = kind == SHELL
		if sh.any():      # the shell is one with the back: its bands slide a little when it bends
			T, h, y = self.TRUNK, self.BACK_SOFT, P[:, 1]
			wh, wc = smoothstep(T[1][1] + h, T[1][1] - h, y), smoothstep(T[2][1] - h, T[2][1] + h, y)
			for b in W:
				W[b] = np.where(sh, {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}.get(b, 0.), W[b])
		return W

	def uv_boost(self, c):
		return 1.7 if c[1] > 5.0 else None

	# -- paint --
	@staticmethod
	def scutes(P):
		"""The shell's small plates: how far inside one each point is (0 the gap, 1 the middle), the same between bands, and the nine bands."""
		x, y, z = P.T
		ang = np.arctan2(x, np.maximum(z - 1.6, .05))
		t = (2.0 - y) / BAND
		mid = smoothstep(-.12, .05, t) * smoothstep(9.12, 8.95, t)
		row = y / (BAND / 2)
		u = ang * 13 + .5 * (np.floor(row) % 2)
		shield = 1 - np.hypot((u % 1) - .5, (row % 1) - .5) / .6
		# on a band: long narrow plates, pale toward its free (rear) edge, parted by a thin line
		v = np.abs((ang * 11) % 1 - .5) * 2
		f = t % 1
		plate = smoothstep(1.0, .78, v)
		seam = np.maximum(smoothstep(.1, .0, f), smoothstep(.93, 1.0, f))
		return shield, plate, f, seam, mid

	def head_cells(self, P):
		if getattr(self, "_hc", None) is None or len(self._hc[0]) != len(P):
			i, _, d = cells(P, np.asarray(self.rough.marks["plates"]))
			self._hc = (i, d)
		return self._hc

	@staticmethod
	def places(P, N):
		x, y, z = P.T
		line = 4.46 - .74 * (y - 5.8)
		cap = smoothstep(.0, .1, z - line) * smoothstep(8.55, 8.35, y) * smoothstep(5.15, 5.35, y - .2 * np.abs(x))
		ear = smoothstep(4.95, 5.25, z - .2 * (5.6 - y)) * smoothstep(6.1, 5.9, y) * smoothstep(4.4, 4.7, y) * smoothstep(.2, .32, np.abs(x))
		tail = smoothstep(-5.0, -5.5, y)
		leg = smoothstep(.8, 1.1, np.abs(x)) * smoothstep(3.3, 2.0, z) * smoothstep(5.2, 4.9, y + 1.2 * np.maximum(z - 1.2, 0)) * (1 - tail)
		return cap * (1 - ear), ear, tail, leg

	def relief(self, P, N, T):
		kind, s = T["kind"], self.SCALE
		x, y, z = P.T
		shield, plate, f, seam, mid = self.scutes(P)
		cap, ear, tail, leg = self.places(P, N)
		b, _, _ = K.cells(P, 5.0, 35, .6)
		h = (kind == SHELL) * (.05 * (1 - mid) * smoothstep(.0, .45, shield) + mid * (.03 * plate - .05 * seam))
		soft = (kind == BODY) * (1 - T["inner"])
		h = h + soft * .025 * np.maximum(leg, .6 * tail) * smoothstep(.02, .14, b)
		h = h - soft * (1 - cap) * (1 - leg) * (1 - tail) * .02 * K.lines(y * .8 + .5 * z + .2 * K.noise(P, .9, 31), .3, .05) * (y > 4.2) * (1 - ear)
		return s * h

	COLOURS = {  # shell dark, shell light, gaps, soft skin, legs, ear, snout, claw, face plate
		"Brown": ((104, 84, 70), (190, 162, 134), (62, 47, 39), (178, 132, 112), (138, 102, 84), (118, 84, 72), (206, 134, 120), (236, 220, 188), (158, 128, 104)),
		"Grey": ((84, 84, 90), (176, 172, 170), (46, 45, 50), (172, 138, 130), (116, 104, 104), (98, 84, 84), (200, 138, 132), (232, 222, 206), (136, 132, 134)),
		"Pink": ((206, 140, 136), (246, 206, 194), (156, 92, 92), (240, 190, 178), (226, 162, 152), (222, 146, 142), (238, 142, 140), (250, 236, 220), (238, 184, 174)),
		"Golden": ((166, 116, 56), (232, 192, 118), (104, 68, 34), (226, 176, 124), (186, 132, 76), (162, 106, 62), (222, 150, 116), (246, 230, 190), (208, 160, 90)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		kind, nz = T["kind"], N[:, 2]
		Q = np.stack([np.abs(x), y, z], 1)
		dark, light, gap, skin, legs, ear_c, snout, claw, plate_c = (rgb(*c) for c in self.COLOURS[variant])
		wob, big = K.fbm(P, .5, 2, 91), K.fbm(P, .22, 2, 92)
		cap, ear, tail, leg = self.places(P, N)
		# soft skin: pale below, a little darker on the neck
		col = mix(skin, skin * .78, np.clip(.45 * smoothstep(-.3, .8, nz) + .3 * big, 0, 1))
		b, _, _ = K.cells(P, 5.0, 35, .6)
		scale = smoothstep(.02, .15, b)
		# legs: even scales with darker gaps, one color down to the claws
		a = mix(legs * .85, mix(legs, light, .25 + .2 * big), scale)
		col = mix(col, a, leg)
		# tail: pale rings on dark ones, as sculpted
		ring = (-y * .86 - z * .5) / .62 % 1
		r = smoothstep(.15, .35, ring) * smoothstep(1.0, .85, ring)
		a = mix(dark * .85, mix(light, dark, .15), r)
		a = mix(a, mix(dark, light, .35), smoothstep(-10.5, -13, y))
		col = mix(col, a, tail)
		# head: pale plates over the brow, warm cheeks, a pink snout
		i, d = self.head_cells(P)
		one = (np.sin((i + 1) * 12.9898) * 43758.5453) % 1.0
		a = mix(plate_c, light, .25 + .3 * one)
		a = mix(a, dark, .6 * smoothstep(7.2, 5.2, y))
		a = mix(a, gap, .28 * smoothstep(.08, .01, d))
		col = mix(col, a, cap)
		col = mix(col, snout, (1 - .6 * cap) * .85 * smoothstep(7.6, 9.3, y))
		e = np.linalg.norm(Q - np.abs(self.unwarp(self.eyes[1].c)), axis=1)
		col = mix(col, skin * .55, .55 * smoothstep(.5, .24, e))
		hole = np.linalg.norm((Q - (.15, 9.40, 1.87)) / (.09, .2, .11), axis=1)
		# ears: leathery dark outside, pinker inside
		a = mix(ear_c, mix(ear_c, skin, .75), smoothstep(.1, .6, N[:, 1]))
		col = mix(col, a, ear)
		col = mix(self.shade(T, col, col * .68, .45), col, .85 * cap)      # no dark dots where the plates of the brow meet
		col = mix(col, snout * .3, smoothstep(1.2, .8, hole))
		# the shell
		if (kind == SHELL).any():
			shield, plate, f, seam, mid = self.scutes(P)
			up = smoothstep(2.0, 7.2, z + .5 * big)
			base = mix(mix(dark, light, .42), dark, .75 * up)      # darker over the back, paler down the sides
			dot = mix(light, mix(dark, light, .5), .7 * up)
			a = mix(base, dot, .55 * smoothstep(.1, .6, shield))
			a = mix(a, gap, .25 * smoothstep(.12, -.05, shield))
			c = mix(base, dot, np.clip(plate * smoothstep(.15, .6, f), 0, 1))
			c = mix(c, gap, .2 * (1 - plate))
			c = mix(c, gap, .5 * seam)
			a = mix(a, c, mid)
			a = mix(a, gap, .85 * smoothstep(-.25, -.6, nz) * (z < 3.4))      # the underside
			a = self.shade(T, a, mix(base, gap, .6), .4)
			col = mix(col, a, (kind == SHELL).astype(float))
		tip = smoothstep(.75, .1, z) * .25
		col = mix(col, mix(claw, claw * .7, tip), (kind == HORN).astype(float))
		wet = mix(rgb(150, 74, 72), rgb(206, 120, 112), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(228, 216, 186), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(214, 124, 120) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))

	# -- motion --
	def motion(self, clip, t):
		b = {}
		getattr(self, "m_" + clip.lower())(b, t, t * self.CLIPS.get(clip, 1), lambda k=1, p=0.0: math.sin(TAU * (t * k + p)))
		return b

	@staticmethod
	def ears(b, left, right):
		b["EarL"], b["EarR"] = (Rx(left), None), (Rx(right), None)

	@staticmethod
	def tail(b, lift, side):
		for i, (k, q) in enumerate(((1, 1), (.5, .9), (.35, .8), (.2, .7))):
			b[f"Tail{i + 1}"] = (Rz(q * side) @ Rx(-k * lift), None)

	def m_idle(self, b, t, f, s):
		br = s(3)
		sniff = spline(f, [(0, 0), (20, 0), (30, 1), (50, 1), (60, 0), (72, 0)])
		b["Hips"] = (Ry(.5 * s()), V(0, 0, .006 * br))
		b["Spine"] = (Rx(.4 * br), None)
		b["Chest"] = (Rx(.4 * br + 2 * sniff), None)
		b["Neck"] = (Rz(5 * s(1, .1)) @ Rx(8 * sniff), None)
		b["Head"] = (Rz(7 * s(1, .05)) @ Rx((10 + 2.5 * s(12)) * sniff), None)
		b["Jaw"] = (Rx(-1.5 * sniff * (1 + s(12))), None)
		tw = pulse(t, .12, .06) * math.sin(TAU * f / 3)
		self.ears(b, 16 * tw + 8 * sniff, 14 * tw + 8 * sniff)
		self.tail(b, 0, 5 * s())

	def m_walk(self, b, t, f, s):
		b["Hips"] = (Rz(2.2 * s()) @ Ry(2.6 * s(1, .05)), V(.015 * s(1, .05), 0, -.03 + .012 * s(2, .1)))
		b["Spine"] = (Rz(-2 * s()), None)
		b["Chest"] = (Rz(-2 * s()) @ Ry(-1.5 * s()), None)
		b["Neck"] = (Rz(3 * s(1, .2)) @ Rx(-4 + 2 * s(2, .1)), None)
		b["Head"] = (Rz(3 * s(1, .1)) @ Rx(-2 + 2 * s(2)), None)
		b["Jaw"] = (Rx(-.5), None)
		self.ears(b, 5 * s(2, .2), 5 * s(2, .3))
		self.tail(b, 1, 8 * s(1, -.1))

	def m_run(self, b, t, f, s):
		b["Hips"] = (Ry(3 * s(1, .1)) @ Rx(2 * s(2, .1)), V(0, 0, -.03 + .04 * s(2, .2)))
		b["Spine"] = (Rx(-1.5 * s(2, .05)) @ Rz(1.5 * s()), None)
		b["Chest"] = (Rx(-1.5 * s(2)) @ Rz(-1.5 * s()), None)
		b["Neck"] = (Rx(3 * s(2, -.05)), None)
		b["Head"] = (Rx(4 + 3 * s(2, -.15)), None)
		b["Jaw"] = (Rx(-2), None)
		self.ears(b, -12 + 8 * s(2, -.2), -12 + 8 * s(2, -.25))
		self.tail(b, 7 + 4 * s(2, -.2), 8 * s())

	def m_flee(self, b, t, f, s):
		c = lambda p: math.cos(TAU * (t - p))
		b["Hips"] = (Rx(6 * c(.24)), V(0, 0, -.02 + .08 * c(.86)))
		b["Spine"] = (Rx(-3.5 * c(.12)), None)
		b["Chest"] = (Rx(-3.5 * c(.16)), None)
		b["Neck"] = (Rx(3 - 4 * c(.22)), None)
		b["Head"] = (Rx(6 + 4 * c(.36)), None)
		b["Jaw"] = (Rx(-7 - 3 * c(.4)), None)
		self.ears(b, -24 + 6 * s(2), -24 + 6 * s(2, .1))
		self.tail(b, 10 + 5 * s(), 6 * s(2))

	def m_graze(self, b, t, f, s):
		up = spline(f, [(0, 0), (54, 0), (64, 1), (80, 1), (90, 0), (96, 0)], 96)
		dig = s(8) * (1 - up)
		b["Hips"] = (Rx(-2), V(0, 0, -.02))
		b["Spine"] = (Rx(-1), None)
		b["Chest"] = (Rx(-3 + 2 * up), V(0, 0, -.03 + .02 * up))
		b["Neck"] = (Rz(9 * s(2) * (1 - up)) @ Rx(-9 + 8 * up + 1.5 * dig), None)
		b["Head"] = (Rz(5 * s(2, .1)) @ Rx(-2 + 7 * up + 3 * dig), None)
		b["Jaw"] = (Rx(-3 * (1 + s(8, .2)) * (.5 + up)), None)
		tw = pulse(t, .72, .05) * math.sin(TAU * f / 3)
		self.ears(b, 18 * tw, 15 * tw)
		self.tail(b, 1, 5 * s(2))

	def m_startle(self, b, t, f, s):
		k = lambda *p: spline(f, [(0, 0), *p, (33, 0)])
		b["Hips"] = (Rx(k((6, -2), (12, 4), (17, -3), (22, 1))), V(0, 0, k((3, -.02), (7, -.1), (9, .1), (13, .85), (16, .45), (18, 0), (20, -.1), (25, .01))))
		arch = k((6, 2), (12, -8), (16, -6), (20, 2))
		b["Spine"], b["Chest"] = (Rx(arch), None), (Rx(arch), None)
		b["Neck"] = (Rx(k((5, 8), (12, -6), (17, 4), (23, 2))), None)
		b["Head"] = (Rx(k((5, 10), (12, -4), (17, 8), (23, 3))), None)
		b["Jaw"] = (Rx(-k((5, 6), (10, 12), (17, 8), (24, 2))), None)
		e = k((3, 12), (10, -18), (16, 20), (22, -8))
		self.ears(b, e, e)
		self.tail(b, k((7, 8), (13, 22), (19, 2), (24, 6)), k((19, 0), (22, 12), (26, -8)))

	def m_struggle(self, b, t, f, s):
		b["Hips"] = (Rz(5 * s()) @ Ry(7 * s(1, .12)) @ Rx(2 * s(2, .1)), V(.04 * s(), 0, .02 + .05 * s(2, .3)))
		b["Spine"] = (Rz(-5 * s()) @ Rx(-3 + 2 * s(2, .35)), None)
		b["Chest"] = (Rz(-5 * s(1, .05)) @ Rx(-3 + 2 * s(2, .45)), None)
		b["Neck"] = (Rz(12 * s(1, .2)) @ Rx(-4 + 6 * s(2, .1)), None)
		b["Head"] = (Rz(12 * s(1, .12)) @ Rx(2 + 7 * s(2)), None)
		b["Jaw"] = (Rx(-9 - 5 * s(2, .1)), None)
		self.ears(b, -14 + 14 * s(3), -14 + 14 * s(3, .3))
		self.tail(b, 8, 20 * s(3))

	def m_exhausted(self, b, t, f, s):
		br = s(4)
		b["Hips"] = (Ry(1.2 * s()), V(.02 * s(), 0, -.1 + .012 * br))
		b["Spine"] = (Rx(-1 + .8 * br), V(0, 0, .02 * br))
		b["Chest"] = (Rx(-1.5 + .7 * br), V(0, 0, .015 * br))
		b["Neck"] = (Rz(2.5 * s(1, -.1)) @ Rx(-5 + 1.2 * s(4, -.12)), None)
		b["Head"] = (Rz(2.5 * s(1, -.2)) @ Rx(2 + 1.5 * s(4, -.2)), None)
		b["Jaw"] = (Rx(-5 - 2.5 * s(4, -.05)), None)
		self.ears(b, -20 + 2 * br, -20 + 2 * br)
		self.tail(b, -2, 3 * s(1, -.2))


if __name__ == "__main__":
	R.run(Armadillo())
