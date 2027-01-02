"""Farmerville iguana generator (Blender 5.x, run as a Python module): a green iguana.

    python assets/blender/green_iguana.py --look side,three,head,Run:3   # pictures in /tmp/finish/Iguana (rough_animal.py)
    python assets/blender/green_iguana.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `iguana()` in rough_shapes.py, sculpted after the photos Alex picked;
rough_hoofed.py gives it bones and steps.

Variants: Green, Blue, Red, Yellow.
Clips (24 fps, in place):
    Idle       72  basks, bobs its head twice, flicks its tongue
    Walk       24  sprawling, the body snaking from side to side
    Run        12  the same, quicker
    Graze      96  nips at the grass, its tongue lapping
    Startle    33  (not looped) springs up and whips its tail
    Flee        9  a flat-out scurry
    Struggle   24  rolls and lashes its tail
    Exhausted  72  flat on its belly, slow breaths
    Squint     48  (lids only, lagoon_kit.py)
Ground speeds: Walk 1.16, Run 3.91, Flee 7 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_kit as L  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import SIDES, Rx, Ry, Rz, V, mix, pulse, rgb, seg_t, smoothstep, spline  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402
from rough_kit import cells  # noqa: E402

TAU = 2 * math.pi
BODY, HEAD, FLAP, SPINE, TONGUE, CLAW, HOOF = (R.KINDS.index(k) for k in ("body", "head", "flap", "feather", "tongue", "dark", "hoof"))
BACK = (-17.4, -11, -8, -5, -3.4, -2, -.2, 1.6, 3.0, 4.1, 4.95), (.1, .4, .6, .95, 1.35, 1.75, 2.1, 2.55, 3.1, 3.75, 4.5)      # the middle of the body, along it
CREST = (-11, -3.05, -.65, 3.35, 4.3, 4.95), (.15, .5, .85, 1.25, 1.1, .6)      # length of the spines, as sculpted


class Iguana(Hoofed):
	SPECIES = "Iguana"
	VARIANTS = ["Green", "Blue", "Red", "Yellow"]
	GAZE = (.93, .33, .12)
	SIDE_Y = -1.15
	WIDE = 5.6
	HEAD_Y = 4.4
	SIZE_RANGE = ((1.5, 2.1), (6.0, 7.0), (1.2, 1.9))
	RAISE = dict(Exhausted=dict(Tail1=-5))
	LEGS = {
		"F": dict(top=(.8, 2.7, 2.5), knee=(2.1, 2.1, 1.6), ankle=(2.3, 3.05, .42), toe=(2.4, 4.3, .05), top_z=(3.3, 4.2), wide=(.75, 1.15)),
		"B": dict(top=(.6, -2.6, 1.6), knee=(2.2, -1.6, 1.65), ankle=(2.25, -3.1, .55), toe=(2.6, -1.1, .05), top_z=(2.7, 3.4), wide=(.85, 1.25)),
	}
	LEG_X = .6, 1.25
	LOW = -.95
	HAM = .5, 0., 0.
	STEADY = 1, 1, 1
	TRUNK = (0, -2.6, 1.7), (0, -.9, 2.0), (0, 1.2, 2.5)
	NECKS = (0, 3.0, 3.1), (0, 4.6, 4.0), (0, 7.9, 4.0)
	NECK_SOFT, BACK_SOFT = (.8, .55), 1.5
	TAIL = (0, -3.2, 1.35), (0, -5.5, .9), (0, -8, .6), (0, -11, .38), (0, -14, .25), (0, -17.4, .1)
	TAIL_WIDE = (1.0, 1.4)
	EAR = None
	CONTACT = {"F": (-.1, .3), "B": (-.1, .45)}
	MAXANG = {"F": 50, "B": 55}
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 12, "Graze": 96, "Startle": 33, "Flee": 9, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.16, phase={"BL": 0.0, "FR": .08, "BR": .5, "FL": .58}, duty={"F": .6, "B": .6}, center={"F": -.02, "B": .08}, lift={"F": .15, "B": .15}, flex={"F": 30, "B": 30}),
		"Run": dict(v=3.91, phase={"BL": 0.0, "FR": .04, "BR": .5, "FL": .54}, duty={"F": .4, "B": .42}, center={"F": -.02, "B": .1}, lift={"F": .2, "B": .2}, flex={"F": 40, "B": 40}),
		"Flee": dict(v=7., phase={"BL": 0.0, "FR": .02, "BR": .5, "FL": .52}, duty={"F": .3, "B": .32}, center={"F": -.02, "B": .1}, lift={"F": .22, "B": .22}, flex={"F": 45, "B": 45}),
	}
	VIEW = dict(size=6.6, mid=.7, gap=.7, eye_at=(0, 1.5, 1.1), eye_size=1.3, action=dict(Startle=(4, 9, 13, 17, 21), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, .9, .87), axis=(0, .85, .5), reach=.5)
	LOOK = {
		"Green": dict(iris=(196, 132, 48), pupil=(12, 10, 8), white=(150, 104, 48), iris_r=.86, pupil_r=.4),
		"Blue": dict(iris=(214, 176, 92), pupil=(10, 11, 14), white=(150, 132, 90), iris_r=.86, pupil_r=.4),
		"Red": dict(iris=(238, 182, 62), pupil=(16, 9, 7), white=(168, 112, 48), iris_r=.86, pupil_r=.4),
		"Yellow": dict(iris=(206, 92, 44), pupil=(16, 10, 8), white=(168, 104, 56), iris_r=.86, pupil_r=.4),
	}
	LID = {"Green": (140, 158, 96), "Blue": (126, 164, 180), "Red": (194, 112, 78), "Yellow": (224, 192, 112)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Tongue", "HamL", "HamR"] + L.Quad.LEG_BONES + [f"Tail{i + 1}" for i in range(5)]

	def bones(self):
		B = super().bones()
		B["Tongue"] = (0, 6.5, 3.72), (0, 7.5, 3.72), "Jaw"
		return B

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		spine = kind == SPINE
		Q = np.where(spine[:, None], np.stack([0 * x, y, np.interp(y, *BACK)], 1), P)      # a spine goes with the back under it
		W = super().weights(Q, np.where(kind == CLAW, HOOF, kind), jaw)
		near = lambda a, b: np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1)
		for s, sx in SIDES.items():      # sprawling legs: which part of one a point is on shows in its distance, not its height
			for fb, g in self.LEGS.items():
				top, kn, an, toe = (np.array((sx * g[k][0], *g[k][1:])) for k in ("top", "knee", "ankle", "toe"))
				k = f"Leg{fb}{s}_"
				all_ = W[k + "Upper"] + W[k + "Lower"] + W[k + "Hoof"]
				up = smoothstep(-.3, .3, near(kn, an) - near(top, kn))
				foot = np.where(kind == CLAW, 1., smoothstep(an[2] + .22, an[2] - .12, z))
				W[k + "Hoof"], W[k + "Lower"], W[k + "Upper"] = all_ * foot, all_ * (1 - foot) * (1 - up), all_ * (1 - foot) * up
		tongue = np.where(kind == TONGUE, smoothstep(6.3, 7.1, y), 0)
		for b in W:
			W[b] = W[b] * (1 - tongue)
		W["Tongue"] = W["Tongue"] + tongue
		return W

	def uv_boost(self, c):
		return 2.0 if c[1] > 4.2 * self.SCALE else None

	# -- paint --
	def head_cells(self, P):
		if getattr(self, "_hc", None) is None or len(self._hc[0]) != len(P):
			i, _, d = cells(P, np.asarray(self.rough.marks["plates"]))
			self._hc = (i, d)
		return self._hc

	@staticmethod
	def places(P):
		x, y, z = P.T
		ax = np.abs(x)
		leg = smoothstep(.95, 1.3, ax) * np.maximum(smoothstep(1.2, 1.7, y) * smoothstep(4.6, 4.3, y + .6 * np.maximum(z - 2.4, 0) * 2), smoothstep(-.3, -.8, y))
		leg = np.maximum(leg, smoothstep(.62, .45, z) * smoothstep(1.2, 1.5, ax))
		tail = smoothstep(-3.0, -3.8, y) * (1 - leg)
		plated = smoothstep(4.05, 4.5, y)
		shield = np.hypot(y - 4.78, z - 3.42)
		drum = np.hypot(y - 5.05, z - 4.48)
		return leg, tail, plated, np.where(ax > .5, shield, 9.), np.where(ax > .5, drum, 9.)

	def scales(self, P):
		"""The small scales: distance to their edge (0 on it) and a random number each. Rings of oblong ones down the tail."""
		if getattr(self, "_sc", None) is None or len(self._sc[0]) != len(P):
			leg, tail, *_ = self.places(P)
			b, r, _ = K.cells(P, 8.5, 35, .45)
			bt, rt, _ = K.cells(P * (1.2, 1, 1.2), 7, 36, .25)
			self._sc = np.where(tail > .5, bt, b), np.where(tail > .5, rt, r)
		return self._sc

	def relief(self, P, N, T):
		kind, s = T["kind"], self.SCALE
		leg, tail, plated, shield, drum = self.places(P)
		b, _ = self.scales(P)
		soft = np.isin(kind, (BODY, HEAD)) * (1 - T["inner"]) * (1 - plated)
		return s * (soft * (.011 + .005 * leg) * smoothstep(.0, .3, b) + (kind == FLAP) * .009 * smoothstep(.0, .3, b))

	COLOURS = {  # body, back, belly, bands, head, plates' gaps, shield, throat, spines at the root, spines at the tip, pale rings of the tail, claws
		"Green": ((124, 158, 70), (104, 126, 66), (192, 206, 124), (48, 62, 46), (156, 168, 112), (88, 98, 62), (220, 228, 204), (180, 180, 96), (112, 134, 68), (232, 158, 84), (196, 208, 138), (64, 50, 42)),
		"Blue": ((88, 158, 186), (62, 122, 158), (184, 222, 220), (30, 54, 88), (134, 180, 196), (60, 100, 126), (232, 242, 242), (126, 196, 202), (70, 126, 160), (190, 232, 226), (196, 226, 226), (46, 50, 62)),
		"Red": ((198, 92, 52), (160, 66, 42), (240, 184, 122), (78, 34, 34), (210, 124, 80), (128, 58, 42), (250, 226, 196), (238, 146, 66), (170, 68, 42), (250, 196, 96), (240, 190, 134), (60, 38, 34)),
		"Yellow": ((232, 194, 84), (206, 160, 60), (252, 236, 176), (190, 104, 40), (238, 208, 128), (176, 128, 60), (255, 248, 228), (250, 174, 92), (214, 162, 62), (255, 240, 196), (252, 232, 170), (92, 64, 44)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		kind, nz = T["kind"], N[:, 2]
		coat, back, belly, band, head, gap, shield_c, throat, root, tip, pale, claw = (rgb(*c) for c in self.COLOURS[variant])
		wob, big = K.fbm(P, .5, 2, 91), K.fbm(P, .2, 2, 92)
		leg, tail, plated, shield, drum = self.places(P)
		mid = np.interp(y, *BACK)
		up = z - mid
		b, r = self.scales(P)
		scale = smoothstep(.0, .22, b)
		# darker along the back, pale under the belly
		col = mix(coat, back, .85 * smoothstep(.2, 1.1, up + .3 * big) * (1 - tail))
		col = mix(col, belly, .85 * smoothstep(-.35, -1.0, up + .2 * big) * (1 - leg) * (1 - tail))
		# dark bars down the flanks, widest at the back
		t = (y + .22 * up + .16 * wob - 2.55) / 1.3
		bar = smoothstep(.30, .18, np.abs((t + .5) % 1 - .5) + .05 * np.maximum(-up, 0))
		bar = bar * smoothstep(-3.1, -2.7, y) * smoothstep(3.3, 2.9, y) * smoothstep(-.95, -.35, up) * (1 - leg)
		col = mix(col, band, .62 * bar)
		# the tail's rings, wider apart and stronger toward the tip
		u = np.maximum(-y - 3.6, 0) ** 1.12 / 1.75 + .06 * wob
		ring = smoothstep(.22, .30, np.abs(u % 1 - .5))
		a = mix(mix(coat, back, .3), pale, smoothstep(-5, -9, y))
		a = mix(a, belly, .5 * smoothstep(-.1, -.8, nz) * smoothstep(-9, -5, y))
		a = mix(a, band, ring * (.55 + .4 * smoothstep(-4, -8, y)))
		col = mix(col, a, tail)
		# legs: the body's colour, browner toward the toes
		a = mix(mix(coat, back, .35 * smoothstep(-.2, .8, nz)), belly, .5 * smoothstep(-.2, -.9, nz))
		a = mix(a, mix(back, band, .35), .75 * smoothstep(.9, .2, z))
		col = mix(col, a, leg)
		# each scale its own shade, a soft line around it
		soft = (1 - plated)
		col = col * (1 + soft * (.2 * (r - .5) - .13 * (1 - scale)))[:, None]
		# head: big smooth plates
		i, d = self.head_cells(P)
		one = (np.sin((i + 1) * 12.9898) * 43758.5453) % 1.0
		a = mix(head, mix(head, coat, .8), np.clip(.5 * one + .5 * smoothstep(5.8, 4.6, y), 0, 1))
		a = mix(a, belly, .45 * smoothstep(4.0, 3.2, z))
		a = mix(a, gap, .38 * smoothstep(.07, .01, d) * smoothstep(.35, .42, drum) * smoothstep(.5, .6, shield))
		col = mix(col, a, plated)
		ring = np.exp(-((shield - .5) / .07) ** 2)
		col = mix(col, gap * .6, .7 * ring)
		pearl = mix(shield_c, mix(shield_c, throat, .5), np.clip(.8 * smoothstep(.1, .42, shield) + .3 * wob, 0, 1))
		col = mix(col, pearl, smoothstep(.46, .41, shield))
		col = mix(col, mix(head, gap, .55), .8 * smoothstep(.27, .18, drum))
		c = self.unwarp(self.eyes[1].c)
		e = np.sqrt((np.abs(x) - abs(c[0])) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
		col = mix(col, gap * .7, .6 * smoothstep(.36, .25, e))
		col = self.shade(T, col, gap * .8, .5)
		hole = np.linalg.norm((np.stack([np.abs(x), y, z], 1) - (.44, 7.44, 4.19)) / (.1, .1, .07), axis=1)
		col = mix(col, gap * .35, smoothstep(1.2, .8, hole))
		# throat fan: thin skin, warmer toward its edge
		f = kind == FLAP
		if f.any():
			a = mix(mix(coat, throat, .5), throat, smoothstep(3.0, 1.9, z))
			a = mix(a, belly, .3 * smoothstep(.1, .6, big + .3))
			a = a * (1 + .14 * (r - .5) - .1 * (1 - scale))[:, None]
			col = mix(col, a * T["hide"]["light"][:, None], f.astype(float))
		# spines: one clean fade from the back's colour to the tip's
		f = kind == SPINE
		if f.any():
			h = np.clip(self.solid(P) / (.72 * np.interp(y + .3, *CREST)), 0, 1)
			col = mix(col, mix(root, tip, smoothstep(.0, .9, h)), f.astype(float))
		f = kind == CLAW
		col = mix(col, mix(claw, claw * 1.7, .5 * smoothstep(.2, .9, nz)), f.astype(float))
		wet = mix(rgb(150, 70, 76), rgb(214, 128, 124), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(222, 116, 122) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))

	# -- motion --
	def motion(self, clip, t):
		b = {}
		getattr(self, "m_" + clip.lower())(b, t, t * self.CLIPS.get(clip, 1), lambda k=1, p=0.0: math.sin(TAU * (t * k + p)))
		return b

	@staticmethod
	def tail(b, side, lift=0.0):
		"""side(i) turns bone i; the lift is the first two's."""
		for i in range(5):
			b[f"Tail{i + 1}"] = (Rz(side(i)) @ Rx(-lift * (1, .5, 0, 0, 0)[i]), None)

	@staticmethod
	def lick(b, f, at, tilt=0.0):
		"""The tongue: out in an eighth of a second, a dab, and back in."""
		out = max(spline(f - a, [(0, 0), (3, 1), (7, .9), (10, 0)], 10) if 0 < f - a < 10 else 0. for a in at)
		if out > 0:
			b["Jaw"] = (Rx(-10 * out) @ b["Jaw"][0], None)
			b["Tongue"] = (Rx(tilt * out), V(0, .27 * out, .008 * out))

	def snake(self, b, s, A, rise, neck):
		"""The body bends from side to side, the head stays ahead, the tail follows in a wave."""
		b["Hips"] = (Rz(A * s(1, .18)), V(0, 0, rise + .01 * s(2)))
		b["Spine"] = (Rz(-A * s(1, .18)), None)
		b["Chest"] = (Rz(-A * s(1, .18)), None)
		b["Neck"] = (Rz(.7 * A * s(1, .18)) @ Rx(neck), None)
		b["Head"] = (Rz(.3 * A * s(1, .18)) @ Rx(-.7 * neck), None)
		self.tail(b, lambda i: (A + 2 * i) * s(1, .05 - .14 * i), rise * 40)

	def m_idle(self, b, t, f, s):
		br = s(3)
		bob = pulse(t, .5, .05) + pulse(t, .6, .05)
		b["Hips"] = (Rx(.3 * br), V(0, 0, .004 * br))
		b["Chest"] = (Rx(.8 * br), None)
		b["Neck"] = (Rz(8 * s(1, .1)) @ Rx(2 + 11 * bob), None)
		b["Head"] = (Rz(5 * s(1, .05)) @ Rx(-6 * bob), None)
		b["Jaw"] = (Rx(0), None)
		self.tail(b, lambda i: (2 + 1.5 * i) * s(1, -.1 * i))
		self.lick(b, f, (12, 22))

	def m_walk(self, b, t, f, s):
		self.snake(b, s, 11, 0., 3)
		b["Jaw"] = (Rx(0), None)

	def m_run(self, b, t, f, s):
		self.snake(b, s, 13, .03, 7)
		b["Jaw"] = (Rx(-3), None)

	def m_flee(self, b, t, f, s):
		self.snake(b, s, 15, .05, 8)
		b["Jaw"] = (Rx(-9), None)

	def m_graze(self, b, t, f, s):
		up = spline(f, [(0, 0), (54, 0), (64, 1), (80, 1), (90, 0), (96, 0)], 96)
		b["Hips"] = (Rx(-1), V(0, 0, -.01))
		b["Chest"] = (Rx(-5 + 4 * up), V(0, 0, -.04 + .03 * up))
		b["Neck"] = (Rz(7 * s(2) * (1 - up)) @ Rx(-17 + 16 * up), None)
		b["Head"] = (Rz(4 * s(2, .1)) @ Rx(-9 + 11 * up + 3 * s(8) * (1 - up)), None)
		b["Jaw"] = (Rx(-5 * (1 + s(8, .2)) * (.6 + .4 * up)), None)
		self.tail(b, lambda i: (2 + 1.5 * i) * s(1, -.1 * i))
		self.lick(b, f, (20, 42), 12)

	def m_startle(self, b, t, f, s):
		k = lambda *p: spline(f, [(0, 0), *p, (33, 0)])
		b["Hips"] = (Rx(k((6, -2), (12, 5), (17, -2), (22, 1))), V(0, 0, k((3, -.02), (7, -.08), (9, .1), (12, .44), (16, .1), (17, 0), (20, -.06), (25, .01))))
		b["Spine"] = (Rx(k((6, 2), (12, 4), (17, 0))), None)
		b["Chest"] = (Rx(k((6, 3), (12, 5), (17, 0))), None)
		b["Neck"] = (Rx(k((5, 10), (12, 12), (17, 4), (23, 6))), None)
		b["Head"] = (Rx(k((5, 4), (12, -2), (17, 6), (23, 0))), None)
		b["Jaw"] = (Rx(-k((5, 6), (10, 18), (19, 14), (26, 3))), None)
		whip = k((6, 8), (12, -14), (18, 16), (23, -14), (28, 6))
		self.tail(b, lambda i: whip, k((8, 4), (13, 8), (18, 2)))

	def m_struggle(self, b, t, f, s):
		b["Hips"] = (Rz(7 * s()) @ Ry(8 * s(1, .2)), V(.03 * s(), 0, .05 + .03 * s(2, .3)))
		b["Spine"] = (Rz(-9 * s(1, .03)), None)
		b["Chest"] = (Rz(-9 * s(1, .06)) @ Rx(2 * s(2, .45)), None)
		b["Neck"] = (Rz(12 * s(1, .2)) @ Rx(3 + 6 * s(2, .1)), None)
		b["Head"] = (Rz(12 * s(1, .12)) @ Rx(2 + 6 * s(2)), None)
		b["Jaw"] = (Rx(-12 - 5 * s(2, .1)), None)
		self.tail(b, lambda i: (18 + 2 * i) * s(2, -.13 * i), 4)

	def m_exhausted(self, b, t, f, s):
		br = s(4)
		b["Hips"] = (Rx(.5), V(0, 0, -.1 + .008 * br))
		b["Spine"] = (Rx(-.5 + .5 * br), None)
		b["Chest"] = (Rx(-2 + .8 * br), V(0, 0, -.02 + .01 * br))
		b["Neck"] = (Rz(3 * s(1, -.1)) @ Rx(-8 + 1.2 * s(4, -.12)), None)
		b["Head"] = (Rz(2.5 * s(1, -.2)) @ Rx(3 + 1.5 * s(4, -.2)), None)
		b["Jaw"] = (Rx(-7 - 3 * s(4, -.05)), None)
		self.tail(b, lambda i: (3 + i) * s(1, -.08 * i), -2)


if __name__ == "__main__":
	R.run(Iguana())
