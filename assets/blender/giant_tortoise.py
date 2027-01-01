"""Farmerville giant tortoise generator (Blender 5.x, run as a Python module).

    python assets/blender/giant_tortoise.py --look side,three,head,Walk:9   # pictures in /tmp/finish/GiantTortoise (rough_animal.py)
    python assets/blender/giant_tortoise.py --preview                       # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md. The shape is `tortoise()` in rough_shapes.py, sculpted after the photos Alex picked;
rough_animal.py makes it one body with one texture and skins it.

Size (rest pose): about 3.25 studs to the top of the shell, 6.65 long, 3.5 wide.

Paint, after the same photos: a weathered pink-brown shell with slate edges, growth rings and dark seams; dusty grey skin with tan
middles on the bony scales of the legs, which follow the sculpted ones; a dark beak with ochre over the lips and round the eyes; slate nails.

Rig: the shared four-legged names without ears, plus Neck2 (the head's parent) and Jaw. The whole shell hangs on
Spine and Spine and Chest never turn, so it can't bend: all body motion is on Hips.

Variants: Grey, Sand (tan with a horn-coloured shell), Moss (dark shell with algae on top), Star (thin straw-coloured
rays on a dark shell).

Clips (24 fps, in place):
    Idle       72  slow breathing, the neck stretches up and looks round
    Walk       36  ponderous four-beat walk, the shell rolling from side to side
    Run        16  a determined trundle
    Graze      96  the neck reaches down to the grass, three tearing bites
    Startle    34  (not looped) head pulled in and shell dropped, a peek, then up with a stomping hop
    Flee       10  a comically fast scuttle
    Struggle   24  rocks and heaves on scrabbling legs
    Exhausted  72  belly nearly down, neck stretched out on the ground, slow breaths
    Squint     48  (lids only, lagoon_kit.py)
Ground speeds: Walk 0.9, Run 3.2, Flee 7.5 studs/s.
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
from rough_kit import cells  # noqa: E402

TAU = 2 * math.pi
NECK_PTS = [(0, 3.3, 3.25), (0, 5.4, 4.05), (0, 7.45, 5.1)]  # Neck, Neck2, Head
SHELL, HEAD, BODY, HORN, TONGUE = (R.KINDS.index(k) for k in ("shell", "head", "body", "horn", "tongue"))


class GiantTortoise(R.RoughQuad):
	SPECIES = "GiantTortoise"
	VARIANTS = ["Grey", "Sand", "Moss", "Star"]
	GAZE = (0.93, 0.34, 0.1)
	SIZE_RANGE = ((3.3, 3.8), (6.3, 6.9), (3.0, 3.5))
	CONTACT = {"F": (-0.43, 0.6), "B": (-0.43, 0.56)}
	MAXANG = {"F": 35, "B": 35}
	SHIFT_MAX = 0.15
	CLEAR = 0.1
	STARTLE_AIR = 0.12
	CLIPS = {"Idle": 72, "Walk": 36, "Run": 16, "Graze": 96, "Startle": 34, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=0.9, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.72, "B": 0.72},
			lift={"F": 0.2, "B": 0.17}, flex={"F": 28, "B": 22}),
		"Run": dict(v=3.2, center={"B": 0.12, "F": -0.06}, phase={"BL": 0.0, "FR": 0.06, "BR": 0.5, "FL": 0.56}, duty={"F": 0.5, "B": 0.5},
			lift={"F": 0.27, "B": 0.24}, flex={"F": 45, "B": 38}),
		"Flee": dict(v=7.5, center={"B": 0.28, "F": 0.0}, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.36, "B": 0.3},
			lift={"F": 0.36, "B": 0.2}, flex={"F": 62, "B": 42}),
	}
	VIEW = dict(size=6.4, mid=1.6, gap=0.95, eye_at=(0, 3.45, 2.25), eye_size=1.9,
		action=dict(Startle=(4, 9, 15, 19, 24), Struggle=(3, 7, 11, 15, 20), Exhausted=(0, 9, 18, 36, 54)))
	NECK = dict(at=(0, 2.62, 1.9), axis=(0, 0.88, 0.47), reach=0.75)
	LOOK = {
		"Grey": dict(iris=(64, 46, 36), white=(44, 38, 35)),
		"Sand": dict(iris=(96, 62, 34), white=(60, 46, 36)),
		"Moss": dict(iris=(92, 74, 34), white=(42, 38, 32)),
		"Star": dict(iris=(128, 86, 30), white=(44, 36, 30)),
	}
	LID = {"Grey": (104, 97, 93), "Sand": (164, 136, 102), "Moss": (88, 86, 70), "Star": (140, 116, 76)}
	SQUINT_COVER = (0.45, 0.3, 18.0)
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}
	LID_LIP_K = False
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Neck2", "Head", "Jaw"] + L.Quad.LEG_BONES + ["Tail1", "Tail2"]

	# -- anatomy (units of the rough shape) --
	LEGS = {
		"F": dict(top=(1.7, 2.6, 2.5), knee=(2.8, 2.85, 2.2), ankle=(3.02, 4.3, 0.65), par="Chest"),
		"B": dict(top=(1.6, -2.5, 2.5), knee=(2.5, -2.75, 1.95), ankle=(2.55, -3.7, 0.6), par="Hips"),
	}

	def bones(self):
		n = NECK_PTS
		B = {
			"Root": ((0, 0, 0), (0, 1.2, 0), None),
			"Hips": ((0, -3.2, 3.0), (0, -1.4, 3.1), "Root"),
			"Spine": ((0, -1.4, 3.1), (0, 1.0, 3.2), "Hips"),
			"Chest": ((0, 1.0, 3.2), n[0], "Spine"),
			"Neck": (n[0], n[1], "Chest"),
			"Neck2": (n[1], n[2], "Neck"),
			"Head": (n[2], (0, 9.6, 5.8), "Neck2"),
			"Jaw": (tuple(self.rough.jaw.hinge), (0, 9.9, 5.1), "Head"),
			"Tail1": ((0, -3.9, 2.4), (0, -5.1, 1.9), "Hips"),
			"Tail2": ((0, -5.1, 1.9), (0, -5.75, 1.25), "Tail1"),
		}
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				side = lambda p: (sx * p[0], p[1], p[2])
				n_, a = f"Leg{fb}{s}_", g["ankle"]
				B[n_ + "Upper"] = (side(g["top"]), side(g["knee"]), g["par"])
				B[n_ + "Lower"] = (side(g["knee"]), side(a), n_ + "Upper")
				B[n_ + "Hoof"] = (side(a), side((a[0], a[1] + 1.4, 0.0)), n_ + "Lower")
		return B

	def drop(self, P, kind):
		"""The soft body where the shell has closed over it."""
		if kind != "body":
			return np.zeros(len(P), bool)
		return self.depth("shell", P) < -0.45

	def tuck(self, P, kind):
		"""The tops of the legs stay under the shell."""
		if kind != "body":
			return P
		P, e = P.copy(), .05
		m = (np.abs(P[:, 0]) > 1.6) & (P[:, 2] > 2.0)
		for _ in range(6):
			q = P[m]
			d = self.depth("shell", q) + .22 * smoothstep(2.0, 2.3, q[:, 2])
			g = np.stack([self.depth("shell", q + np.eye(3)[i] * e) - self.depth("shell", q - np.eye(3)[i] * e) for i in range(3)], 1)
			g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)
			g[:, 2] = np.minimum(g[:, 2], 0) * 0
			P[m] = q - g * np.clip(d, 0, .3)[:, None] * (q[:, 2] > 2.15)[:, None]
		return P

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		skin = np.isin(kind, [BODY, HEAD])
		left = np.ones(len(P))
		# legs: a column each, running out into the skin under the shell
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				top, kn, an = (np.array((sx * p[0], p[1], p[2])) for p in (g["top"], g["knee"], g["ankle"]))
				foot = np.array((an[0], an[1], 0))
				d = np.minimum.reduce([np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1) for a, b in ((kn, an), (an, foot))])
				mine = (x * sx > 0) & ((y > 0) == (fb == "F")) & (skin | (kind == HORN)) & (kind != HEAD)
				on = smoothstep(1.75, 1.1, d) * smoothstep(2.45, 1.5, z) * smoothstep(1.0, 1.9, np.abs(x)) * mine
				on = np.where(mine & ((kind == HORN) | (z < .9)), 1.0, on)
				hoof = smoothstep(1.05, .4, z)
				up = smoothstep(.55, .0, seg_t(P, kn, an)) * (1 - hoof)
				n_ = f"Leg{fb}{s}_"
				W[n_ + "Hoof"] += on * hoof
				W[n_ + "Upper"] += on * up
				W[n_ + "Lower"] += on * (1 - hoof - up)
				left -= on
		# neck and head
		n = [np.array(p, float) for p in NECK_PTS]
		a, b = seg_t(P, n[0], n[1]), seg_t(P, n[1], n[2])
		rear = smoothstep(4.0, 4.9, y + .25 * (z - 3.7))
		ahead = np.where(kind == HEAD, rear, rear * smoothstep(2.1, 1.3, np.abs(x)) * (kind == BODY)) * left
		w2, wh = smoothstep(.7, 1.0, a) * .5 + .5 * smoothstep(0, .35, b), smoothstep(.62, 1.05, b)
		ahead = np.where(kind == TONGUE, left, ahead)
		wh = np.where(kind == TONGUE, 1.0, wh)
		j = np.clip(jaw, 0, 1)
		W["Neck"] += ahead * (1 - w2) * (1 - wh)
		W["Neck2"] += ahead * w2 * (1 - wh)
		W["Head"] += ahead * wh * (1 - j)
		W["Jaw"] += ahead * wh * j
		left = left - ahead
		tail = smoothstep(-3.9, -4.6, y) * smoothstep(1.0, .6, np.abs(x)) * (kind == BODY) * left
		t2 = smoothstep(-4.8, -5.3, y)
		W["Tail1"] += tail * (1 - t2)
		W["Tail2"] += tail * t2
		W["Spine"] += left - tail
		return W

	def uv_boost(self, c):
		if c[1] > 7.4:
			return 1.9
		return .55 if (c[2] < 2.6 and abs(c[0]) < 1.6 and c[1] < 4.5) else None

	# -- paint --
	def marks(self, P):
		"""The sculpted scales: for the shell, the legs and the head, which one each point is on and how far it is from the edge."""
		if getattr(self, "_marks", None) is None or len(self._marks[0][0]) != len(P):
			m, q = self.rough.marks, P + .035 * np.stack([K.noise(P, 1.6, i) for i in (1, 2, 3)], 1)
			self._marks = [(lambda i, d, g: (i, g))(*cells(q, np.asarray(m[k]))) for k in ("shell", "leg", "plates")]
		return self._marks

	@staticmethod
	def places(P, kind):
		"""Masks: bony scales on the legs, plates on the head, the horny beak, loose skin."""
		x, y, z = P.T
		leg = (kind == BODY) * smoothstep(1.85, 2.15, np.abs(x)) * smoothstep(3.1, 2.75, z)
		head = (kind == HEAD) * smoothstep(7.4, 7.9, y + .35 * (z - 5.4))
		beak = head * smoothstep(9.2, 9.55, y - .25 * (z - 5.4))
		return leg, head, beak, np.isin(kind, [BODY, HEAD]) * (1 - leg) * (1 - head)

	@staticmethod
	def wrinkles(P):
		"""Fine folds of loose skin: round the neck, fanning out from the legs under the shell, crossed by finer ones."""
		x, y, z = P.T
		w = .5 * K.noise(P, .9, 31) + .2 * K.noise(P, 2.4, 32)
		s = np.where(y > 4.2, y * .8 + z * .55, y * .35 + z * .9 + .3 * np.abs(x)) + .35 * w
		fine = K.lines(s, .15, .03) * (.6 + .4 * K.noise(P, 1.3, 33))
		b, _, _ = K.cells(P, (3.2, 5.5, 5.5), 34)
		return fine, smoothstep(.16, 0, b)

	def relief(self, P, N, T):
		kind, k = T["kind"], self.SCALE
		leg, head, beak, skin = self.places(P, kind)
		(_, gs), (_, gl), (_, gh) = self.marks(P)
		fine, cross = self.wrinkles(P)
		h = -skin * (.022 * fine + .012 * cross)
		b, _, _ = K.cells(P, 5.5, 35, .8)
		c, _, _ = K.cells(P, 4.4, 42, .8)
		h += leg * (.03 * smoothstep(0, .1, gl) - .009 * smoothstep(.16, 0, c) - .003 * smoothstep(.12, 0, b) + .004 * K.fbm(P, 6, 2, 36))
		h += head * (1 - .8 * beak) * (.014 * smoothstep(0, .06, gh) - .006 * smoothstep(.12, 0, b))
		h -= .012 * beak * K.lines(P[:, 2] * .35 + np.abs(P[:, 0]) + .1 * K.noise(P, 2, 37), .16, .02)
		ring = K.lines(gs + .16 * K.noise(P, .9, 38) + .05 * K.noise(P, 4, 41), .17, .03) * smoothstep(1.0, .25, gs) * smoothstep(-.5, .5, K.noise(P, .8, 39))
		h -= (kind == SHELL) * (.05 * K.groove(gs, .05) + .008 * ring - .008 * K.fbm(P, (1.5, 1.5, 5), 3, 40))
		h -= (kind == HORN) * .01 * K.lines(P[:, 1] + .3 * P[:, 2], .12, .02)
		return h * k / .4156

	COLOURS = {  # skin dark, skin light, middles of the scales, ochre of the face, cracks; shell, its light, its slate, its warm edge, seams; beak, nails
		"Grey": ((92, 86, 84), (160, 151, 143), (178, 148, 112), (186, 148, 78), (58, 46, 36), (128, 112, 102), (182, 165, 152), (122, 121, 124), (150, 119, 94), (76, 62, 52), (66, 62, 62), (86, 82, 82)),
		"Sand": ((150, 122, 92), (212, 186, 150), (222, 190, 138), (214, 164, 84), (88, 62, 40), (164, 116, 66), (212, 168, 108), (150, 124, 96), (196, 122, 58), (82, 54, 32), (112, 86, 62), (140, 116, 90)),
		"Moss": ((70, 70, 58), (126, 122, 100), (130, 118, 78), (140, 126, 60), (38, 36, 28), (82, 68, 52), (122, 106, 82), (88, 90, 82), (116, 88, 50), (36, 32, 26), (52, 50, 44), (76, 72, 62)),
		"Star": ((118, 96, 64), (188, 160, 110), (206, 172, 104), (208, 166, 76), (54, 42, 28), (54, 42, 36), (84, 66, 52), (66, 58, 54), (112, 76, 44), (28, 22, 20), (82, 66, 46), (96, 80, 58)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		nz, kind = N[:, 2], T["kind"]
		dark, light, tan, ochre, crack, sh, sh_l, slate, warm, seam, beak_c, nail = (rgb(*c) for c in self.COLOURS[variant])
		leg, head, beak, skin = self.places(P, kind)
		(i_s, gs), (i_l, gl), (i_h, gh) = self.marks(P)
		one = lambda i, k=0: (np.sin((i + 1) * 12.9898 + k * 4.1) * 43758.5453) % 1.0
		wob, big = K.fbm(P, 1.3, 3, 21), K.fbm(P, .55, 3, 22)
		fine = K.fbm(P, 9, 2, 23)
		# Skin: dusty where it catches the light, the same right up to the shell.
		col = mix(dark, light, np.clip(.42 + .34 * smoothstep(-.5, .9, nz) + .5 * wob + .25 * big + .2 * fine, 0, 1))
		# Legs: every scale slate or tan in the middle with a paler rim, dark cracks between.
		mid = smoothstep(.08, .34, gl)
		a = mix(dark * .95, light, np.clip(.25 + .5 * one(i_l) + .25 * fine, 0, 1))
		a = mix(a, tan, np.clip(smoothstep(.35, .75, one(i_l, 1)) * mid * (.75 + .6 * wob) * smoothstep(.3, 1.2, z), 0, .85))
		a = mix(a, np.minimum(light * 1.06, 1), .4 * smoothstep(.06, .13, gl) * smoothstep(.24, .13, gl))
		b, r, _ = K.cells(P, 4.4, 42, .8)
		a = mix(a, a * .86, smoothstep(.3, .7, r))
		a = mix(a, crack, .35 * smoothstep(.1, .0, b))
		a = mix(a, crack, .6 * smoothstep(.055, .01, gl))
		a = mix(a, dark * .7, .45 * smoothstep(.9, .1, z))
		col = mix(col, a, leg)
		# Head: small plates, ochre over the lips, on the bridge and round the eyes, a dark beak and dark lips.
		a = mix(dark, light, np.clip(.3 + .35 * one(i_h) + .3 * smoothstep(-.2, .9, nz) + .3 * wob, 0, 1))
		eye = np.linalg.norm(np.stack([np.abs(x), y, z], 1) - self.unwarp(self.eyes[1].c), axis=1) / self.unwarp(self.eyes[1].r)
		lip = np.interp(y, *np.array([(8.05, 5.19), (8.4, 5.27), (8.9, 5.3), (9.35, 5.36), (9.7, 5.36), (10.05, 5.3)]).T)
		over = z - lip
		o = smoothstep(.06, .16, over) * smoothstep(.62, .3, over) * smoothstep(8.1, 8.6, y) * smoothstep(9.9, 9.5, y)
		o = np.maximum(o, .8 * smoothstep(2.0, 1.6, eye) * smoothstep(1.3, 1.5, eye))
		o = np.maximum(o, .6 * smoothstep(.55, .25, np.abs(x)) * smoothstep(6.1, 6.3, z) * smoothstep(8.7, 9.1, y))
		a = mix(a, ochre, np.clip(o * (.62 + 1.5 * wob + .5 * fine), 0, .85))
		a = mix(a, crack, .4 * smoothstep(.04, .0, gh))
		a = mix(a, mix(beak_c, beak_c * 1.45, np.clip(.4 * smoothstep(-.2, .9, nz) + wob + .5 * fine, 0, 1)), beak * (1 - .75 * o))
		a = mix(a, beak_c * .8, .8 * smoothstep(.0, -.05, over) * smoothstep(-.42, -.2, over) * smoothstep(8.3, 8.9, y))
		a = mix(a, beak_c * .55, .85 * smoothstep(.07, .02, np.abs(over)) * smoothstep(7.95, 8.2, y))
		a = mix(a, beak_c * .5, .8 * smoothstep(1.45, 1.15, eye))
		hole = np.linalg.norm((np.stack([np.abs(x), y, z], 1) - (.17, 10.15, 5.82)) / (.1, .14, .11), axis=1)
		a = mix(a, beak_c * .2, smoothstep(1.15, .8, hole))
		col = mix(col, a, head)
		col = mix(col, mix(nail, nail * 1.7, np.clip(.25 + .5 * smoothstep(-.2, .9, nz) + .6 * wob, 0, 1)), (kind == HORN).astype(float))
		col = self.shade(T, col, crack, .6)
		# Shell: weathered plates, slate at their edges and along the rim, warm above it, growth rings, dark seams.
		if (kind == SHELL).any():
			scute = i_s < self.rough.marks["scutes"]
			up = np.clip(.45 + .25 * (one(i_s) - .5) + .9 * wob + .5 * big + .2 * smoothstep(.2, 1.4, gs), 0, 1)
			a = mix(sh, sh_l, up)
			streak = K.fbm(P, (2.2, 2.2, .7), 3, 24)
			a = mix(a, slate, np.clip(.75 * smoothstep(.02, .3, streak + .3 * big + .15 * smoothstep(.9, .2, gs)), 0, .75) * np.where(scute, .8, .6))
			a = mix(a, warm, np.clip(smoothstep(0, .35, K.fbm(P, 1.1, 3, 25) + .12) * np.where(scute, smoothstep(.8, .2, gs) * .4, .45), 0, .5))
			rim = smoothstep(.62, .2, z - 2.25 - .5 * smoothstep(3.4, 5.4, y) * smoothstep(2.8, 1.2, np.abs(x)) - .25 * smoothstep(2.2, 3.8, y))
			a = mix(a, slate * .92, .6 * rim)
			if variant == "Star":
				c = np.asarray(self.rough.marks["shell"])[i_s]
				out = (c - (0, 0, 2.5)) / np.array((3.8, 5.0, 5.2)) ** 2
				out /= np.linalg.norm(out, axis=1, keepdims=True)
				e1 = np.cross(out, (1e-3, 1.0, 1e-3))
				e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
				u, v = ((P - c) * e1).sum(1), ((P - c) * np.cross(out, e1)).sum(1)
				rho = np.hypot(u, v)
				ray = np.cos(np.arctan2(v, u) * np.where(scute, 8, 5) + .5 * wob)
				wide = .5 + .3 * smoothstep(.4, 2.0, rho) + .25 * wob
				a = mix(a, rgb(214, 176, 102), .88 * np.maximum(smoothstep(wide - .12, wide + .12, ray), smoothstep(.5, .3, rho)))
			if variant == "Moss":
				m = smoothstep(.0, .3, K.fbm(P, .7, 4, 26) + .22 * (z - 5.6) + .25 * smoothstep(.3, 0, gs))
				a = mix(a, mix(rgb(70, 88, 42), rgb(126, 144, 72), np.clip(.5 + 1.2 * K.fbm(P, 3, 2, 27), 0, 1)), .85 * m)
			a = mix(a, seam, .65 * smoothstep(.07, .015, gs))
			a = mix(a, seam * .9, .85 * smoothstep(-.25, -.6, nz))
			a = self.shade(T, a, seam, .5)
			col = mix(col, a, (kind == SHELL).astype(float))
		wet = mix(rgb(96, 40, 42), rgb(168, 92, 88), np.clip(.5 + .6 * wob + .3 * fine, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(190, 112, 106) * (.9 + .2 * fine)[:, None], (kind == TONGUE).astype(float))

	# -- motion: everything the shell does is on Hips --
	def motion(self, clip, t):
		return getattr(self, "m_" + clip.lower())(t)

	def m_idle(self, t):
		br = math.sin(TAU * t * 2)
		k = lambda pts: spline(t, pts, 1.0)
		up = k([(0, 0), (0.2, 0.1), (0.38, 1), (0.62, 1), (0.82, 0.1)])
		look = k([(0, 0), (0.12, -8), (0.3, -24), (0.45, -10), (0.62, 26), (0.78, 14)])
		return {
			"Hips": (Rx(0.5 * br + 0.8 * up) @ Ry(0.8 * math.sin(TAU * t)), V(0, 0, 0.022 * br)),
			"Neck": (Rz(0.35 * look) @ Rx(12 * up + 1.2 * br), V(0, 0.06 * up, 0.03 * up)),
			"Neck2": (Rz(0.35 * look) @ Rx(7 * up - 1.0 * br), V(0, 0.05 * up, 0.09 * up)),
			"Head": (Rz(0.5 * look) @ Ry(-0.12 * look) @ Rx(-15 * up + 1.5 * math.sin(TAU * t * 2 + 1)), None),
			"Jaw": (Rx(-7 * pulse(t, 0.9, 0.05)), None),
			"Tail1": (Rz(9 * math.sin(TAU * t)), None),
			"Tail2": (Rz(12 * math.sin(TAU * t - 0.8)), None),
		}

	def m_walk(self, t):
		s, c2 = math.sin(TAU * (t - 0.1)), math.cos(TAU * 2 * (t - 0.1))
		nod = math.sin(TAU * (2 * t + 0.15))
		return {
			"Hips": (Rz(2.2 * math.cos(TAU * (t + 0.05))) @ Ry(3.6 * s) @ Rx(0.9 * nod), V(0.05 * s, 0.035 * nod, -0.05 + 0.03 * c2)),
			"Neck": (Rz(-2 * s) @ Rx(-6 + 4 * nod), V(0, 0.05 * nod, 0)),
			"Neck2": (Rx(-5 - 2 * nod), None),
			"Head": (Rz(-2 * math.cos(TAU * (t + 0.05))) @ Ry(-2.6 * s) @ Rx(10 - 3 * nod), None),
			"Tail1": (Rz(10 * s), None),
			"Tail2": (Rz(13 * math.sin(TAU * (t - 0.22))), None),
		}

	def m_run(self, t):
		s, b = math.sin(TAU * (t - 0.05)), math.cos(TAU * 2 * (t - 0.3))
		return {
			"Hips": (Rz(3 * math.cos(TAU * t)) @ Ry(5 * s) @ Rx(-1 + 2 * math.sin(TAU * 2 * t)), V(0.05 * s, 0, -0.03 + 0.055 * b)),
			"Neck": (Rz(-2.5 * math.cos(TAU * t)) @ Rx(-8 + 3 * math.sin(TAU * (2 * t + 0.1))), V(0, 0.1, 0.02)),
			"Neck2": (Rx(-9 - 2 * b), V(0, 0.04, 0)),
			"Head": (Ry(-3 * s) @ Rx(17 - 2 * math.sin(TAU * (2 * t + 0.1))), None),
			"Jaw": (Rx(-3), None),
			"Tail1": (Rz(16 * s) @ Rx(-8), None),
			"Tail2": (Rz(20 * math.sin(TAU * (t - 0.2))), None),
		}

	def m_flee(self, t):
		s, b = math.sin(TAU * (t - 0.05)), math.cos(TAU * 2 * (t - 0.36))
		return {
			"Hips": (Rz(5 * math.cos(TAU * t)) @ Ry(8 * s) @ Rx(2 + 3 * math.sin(TAU * 2 * t)), V(0.07 * s, 0, 0.02 + 0.09 * b)),
			"Neck": (Rz(-4 * math.cos(TAU * t)) @ Rx(-7 + 5 * math.sin(TAU * (2 * t + 0.1))), V(0, 0.2, 0.04)),
			"Neck2": (Rx(-9 - 3 * b), V(0, 0.1, 0)),
			"Head": (Ry(-6 * s) @ Rx(20 - 4 * math.sin(TAU * (2 * t + 0.1))), None),
			"Jaw": (Rx(-15 - 5 * b), None),
			"Tail1": (Rz(24 * s) @ Rx(-24), None),
			"Tail2": (Rz(28 * math.sin(TAU * (t - 0.2))) @ Rx(-14), None),
		}

	def m_graze(self, t):
		k = lambda pts: spline(t, pts, 1.0)
		# Three bites (reach, clamp, tear up and back), then the head lifts to chew.
		tear = k([(0.0, 0), (0.05, 0), (0.11, 1), (0.2, 0.1), (0.26, 0), (0.32, 1), (0.42, 0.1), (0.48, 0), (0.55, 1), (0.62, 0.9), (0.86, 0.8), (0.94, 0.25)])
		chew = smoothstep(0.55, 0.62, t) * smoothstep(0.92, 0.84, t)
		side = k([(0, 0), (0.14, 6), (0.26, 14), (0.38, 0), (0.48, -14), (0.62, -8), (0.85, 0)])
		jaw = sum(pulse(t, c, 0.05) for c in (-0.01, 0.22, 0.44)) * 17 + chew * 8 * (0.5 + 0.5 * math.sin(TAU * t * 14))
		return {
			"Hips": (Rx(-3.5 + 0.6 * tear), V(0, 0.03 - 0.05 * tear, -0.1 + 0.02 * math.sin(TAU * t * 3))),
			"Neck": (Rz(0.7 * side) @ Rx(-25 + 6 * tear), V(0, 0.1 - 0.05 * tear, 0)),
			"Neck2": (Rz(0.5 * side) @ Rx(-19 + 7 * tear), V(0, 0.05, 0)),
			"Head": (Rz(0.3 * side) @ Ry(0.5 * side * tear) @ Rx(30 + 7 * tear * (1 - chew) - 6 * chew), None),
			"Jaw": (Rz(3 * chew * math.sin(TAU * t * 14 + 1)) @ Rx(-jaw), None),
			"Tail1": (Rz(8 * math.sin(TAU * t * 2)), None),
			"Tail2": (Rz(10 * math.sin(TAU * t * 2 - 0.8)), None),
		}

	def m_startle(self, t):
		k = lambda pts: spline(t * 34, pts)
		# In: head pulled into the shell and the shell dropped. A peek. Then up: a stomping hop, out comes the neck.
		inn = k([(0, 0), (1, -0.1), (4, 0.95), (6, 1), (11, 1), (14, 0.72), (16, 0.8), (19, 0.05), (21, -0.18), (25, 0.03), (29, 0), (34, 0)])
		rise = k([(0, 0), (1, 0.04), (4, -0.4), (5, -0.46), (7, -0.42), (14, -0.4), (16, -0.44), (19, 0.2), (20.5, 0.27), (22.5, 0.0), (24, -0.12), (27, 0.02), (30, 0), (34, 0)])
		pitch = k([(0, 0), (4, -1), (12, 0), (16, -2), (19, 6), (21, 1), (23, -4), (26, 1), (30, 0), (34, 0)])
		shake = k([(0, 0), (4, 0), (6, 1.5), (8, -1.5), (10, 1), (12, 0), (34, 0)])
		return {
			"Hips": (Ry(shake) @ Rx(pitch), V(0, 0, rise * (0.5 if rise < 0 else 1))),
			"Neck": (Rx(-4 * inn), V(0, -0.5 * inn, -0.02 * inn)),
			"Neck2": (Rx(-10 * inn), V(0, -0.72 * inn, -0.1 * inn)),
			"Head": (Rx(15 * inn), V(0, -0.45 * inn, -0.1 * inn)),
			"Jaw": (Rx(k([(0, 0), (2, -10), (4, 0), (17, 0), (20, -20), (24, -12), (28, 0), (34, 0)])), None),
			"Tail1": (Rx(k([(0, 0), (4, 30), (15, 30), (19, -30), (23, 8), (28, 0), (34, 0)])), V(0, 0.18 * max(inn, 0), 0.05 * max(inn, 0))),
		}

	def m_struggle(self, t):
		w = TAU * t
		return {
			"Hips": (Rz(6 * math.sin(w)) @ Ry(9 * math.sin(w + 0.8)) @ Rx(6 * math.sin(2 * w)), V(0.05 * math.sin(w), -0.06 + 0.1 * math.sin(2 * w + 1.8), 0.02 + 0.11 * math.sin(2 * w + 0.6))),
			"Neck": (Rz(16 * math.sin(w + 1.6)) @ Rx(8 + 12 * math.sin(2 * w + 1)), V(0, 0.08 + 0.1 * math.sin(2 * w), 0)),
			"Neck2": (Rz(12 * math.sin(w + 2.1)) @ Rx(4 - 9 * math.sin(2 * w + 1.6)), None),
			"Head": (Rz(14 * math.sin(w + 2.7)) @ Ry(-10 * math.sin(w + 2.2)) @ Rx(-4 + 10 * math.sin(2 * w + 2.4)), None),
			"Jaw": (Rx(-15 - 7 * math.sin(4 * w)), None),
			"Tail1": (Rz(28 * math.sin(2 * w)), None),
			"Tail2": (Rz(30 * math.sin(2 * w - 0.8)), None),
		}

	def m_exhausted(self, t):
		th = TAU * t * 3
		br = math.sin(th)
		drift = math.sin(TAU * t)
		return {
			"Hips": (Ry(1.2 * drift) @ Rx(-1.5 + 0.9 * br), V(0, 0.02 * drift, -0.28 + 0.045 * br)),
			"Neck": (Rz(3 * drift) @ Rx(-24 - 1.5 * br), V(0, 0.14, -0.02)),
			"Neck2": (Rz(4 * drift) @ Rx(-13 + 1.0 * br), V(0, 0.1, 0)),
			"Head": (Rz(4 * drift) @ Ry(3 * drift) @ Rx(36 + 1.5 * math.sin(th - 0.8)), None),
			"Jaw": (Rx(-9 - 4 * math.sin(th - 0.5)), None),
			"Tail1": (Rx(22 + 3 * br), None),
			"Tail2": (Rx(12), None),
		}

	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":  # legs slump outwards and forwards
			return SIDES[key[1]] * 0.12, 0.16 if key[0] == "F" else -0.12
		return 0.0, 0.0

	def air(self, clip, f, key):
		fb, sx = key[0], SIDES[key[1]]
		if clip == "Startle":
			h = spline(f, [(0, 0), (17, 0), (20, 1), (22.5, 0), (34, 0)])
			return 0.0, (0.1 if fb == "F" else -0.08) * h, 0.0, (-20 if fb == "F" else 22) * h
		# Struggle: each leg scrabbles twice a loop.
		u = (2 * f / 24 - {"FL": 0.0, "BR": 0.2, "FR": 0.5, "BL": 0.7}[key]) % 1.0
		if u > 0.5:
			return 0.0, 0.0, 0.0, 0.0
		s = math.sin(math.pi * u / 0.5)
		return sx * 0.08 * s, (0.3 if fb == "F" else -0.26) * math.sin(TAU * u / 0.5) * s, 0.24 * s, (-35 if fb == "F" else 28) * s


if __name__ == "__main__":
	R.run(GiantTortoise())
