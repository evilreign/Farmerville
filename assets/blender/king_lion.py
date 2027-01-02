"""Farmerville lion generator (Blender 5.x, run as a Python module): a grown male with a full mane.

    python assets/blender/king_lion.py --look side,three,head,Run:3   # pictures in /tmp/finish/Lion (rough_animal.py)
    python assets/blender/king_lion.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `lion()` in rough_shapes.py. Its head is that of "King Lion Regal Stance" by
iRahulRajput (CC BY 4.0), which Alex chose; the colours of the face follow it too. rough_hoofed.py gives the bones and steps, and the way
the body moves comes from cat_legs.py and the older lion.py, which still makes the lioness.

Variants: Golden, White (blue eyes), Dark (black mane), Red.
Ground speeds: Walk 3.74, Run 15.85, Flee 22.84 studs/s.
"""

from __future__ import annotations

import math
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import cat_legs  # noqa: E402
import lagoon_skin as K  # noqa: E402
import lion as old  # noqa: E402
import numpy as np  # noqa: E402
import rabbit as kit  # noqa: E402
from rabbit import V, mix, rgb, smoothstep, spline  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof"))
UP = 2.97      # rough_shapes.lion's rise
EYE = (.86, 8.33, 11.42)
G = cat_legs.LION_GAITS
STEP = lambda c, duty, **more: dict(v=old.Lion.K * G[c]["exc"] / (G[c]["duty"] * G[c]["frames"] / 24), phase=G[c]["phase"], duty=dict(F=duty, B=duty), **more)


class Lion(Hoofed):
	SPECIES = "Lion"
	VARIANTS = ["Golden", "White", "Dark", "Red"]
	GAZE = (.42, .9, .04)
	SIDE_Y = -1.0
	HEAD_Y = 6.9
	TRIS_RANGE = (8000, 26000)
	SIZE_RANGE = ((2.0, 3.6), (8.6, 10.6), (5.5, 7.2))
	LEGS = {
		"F": dict(top=(1.4, 2.6, 9.2), knee=(1.53, 2.7, 6.5), ankle=(1.46, 3.95, 1.2), toe=(1.45, 5.3, .1), top_z=(5.6, 9.4), wide=(1.15, 1.9)),
		"B": dict(top=(1.25, -10.5, 10.4), knee=(1.5, -12.5, 3.6), ankle=(1.47, -12.45, 1.2), toe=(1.46, -11.0, .1), top_z=(5.6, 11.6), wide=(1.5, 2.6)),
	}
	LOW = -1.5
	TRUNK = (0, -11.0, 10.8), (0, -7.0, 11.0), (0, -1.6, 11.0)
	NECKS = (0, 3.0, 11.2), (0, 5.7, 12.9), (0, 10.2, 11.7)
	NECK_SOFT, BACK_SOFT = (2.0, 1.1), 2.4
	TAIL = (0, -12.6, 11.9), (0, -13.55, 10.5), (0, -14.15, 8.2), (0, -14.5, 5.4), (0, -15.1, 2.2)
	TAIL_WIDE = (.42, .6)
	EAR = (1.95, 7.3, 15.3), (2.5, 7.0, 16.5), .75
	CONTACT = {"F": (-.3, .45), "B": (-.3, .45)}
	MAXANG = {"F": 45, "B": 50}
	CLIPS = cat_legs.clips(G, {"Idle": 72, "Graze": 96, "Startle": 36, "Struggle": 26, "Exhausted": 72})
	GAITS = {
		"Walk": STEP("Walk", .65, center={"F": .05, "B": .0}, lift={"F": .24, "B": .2}, flex={"F": 45, "B": 34}),
		"Run": STEP("Run", .25, center={"F": .1, "B": -.05}, lift={"F": .8, "B": .6}, flex={"F": 85, "B": 60}, trail={"B": .2}),
		"Flee": STEP("Flee", .21, center={"F": .15, "B": -.05}, lift={"F": .85, "B": .65}, flex={"F": 92, "B": 64}, trail={"B": .25}),
	}
	STEADY = 1, .8, .8
	EASE = dict(Graze=dict(Chest=.7, Spine=.8))
	RAISE = dict(Graze=dict(Neck=-18, Head=-6), Struggle=dict(Tail1=-5, Tail4=-6), Exhausted=dict(Tail1=-5, Tail4=-6), Run=dict(Tail1=-6))
	HAM = .5, .3, .8
	GLIDE, TOE_OFF, CURL = .4, 24, .6
	HOP = 7, 12, 16
	STARTLE_AIR = .12
	VIEW = dict(size=10.8, mid=2.8, gap=1.5, eye_at=(0, 3.0, 5.3), eye_size=2.6, action=dict(Startle=(4, 9, 14, 20, 26), Struggle=(3, 8, 13, 18, 23), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 1.55, 4.4), axis=(0, .87, .5), reach=1.7)
	LOOK = {v: dict(iris=c, pupil=(14, 10, 8), white=w, iris_r=.92, pupil_r=.36) for v, c, w in (
		("Golden", (206, 152, 74), (96, 66, 40)), ("White", (128, 168, 190), (120, 110, 108)), ("Dark", (206, 134, 42), (84, 56, 36)), ("Red", (222, 160, 62), (92, 56, 36)))}
	LID = {"Golden": (128, 92, 62), "White": (206, 184, 156), "Dark": (104, 76, 56), "Red": (118, 72, 48)}
	LID_LIP_K = False
	HAIR_SOFT = 30
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names(tails=4)

	def uv_boost(self, c):
		return 1.9 if c[1] > 7.6 and c[2] > 10 else None

	def hair_weights(self, P, root, names, A):
		"""The tuft goes with the end of the tail; the hair before the ears stays on the brow when they turn."""
		tuft = root[:, 1] < -14
		A = np.where(tuft[:, None], np.eye(len(names))[names.index("Tail4")], A)
		mane = ~tuft & (root[:, 1] < 7.2)
		for e in ("EarL", "EarR"):
			j = names.index(e)
			A[mane, names.index("Head")] += A[mane, j]
			A[mane, j] = 0
		low = .65 * smoothstep(12.2, 10.6, root[:, 2]) * ~tuft      # the long hair of the throat and the chest hangs from the neck
		i, n = names.index("Head"), names.index("Neck")
		A[:, n] += low * A[:, i]
		A[:, i] *= 1 - low
		return A

	# -- motion --
	def motion(self, clip, t):
		if not hasattr(self, "_cat"):
			self._cat = types.SimpleNamespace(K=old.Lion.K, GAIT=G, B=kit.final_bone_table(self), CAT=dict(back=dict(top=(-1.35, 2.5))))
			self._cat.gait_body = types.MethodType(cat_legs.CatLegs.gait_body, self._cat)
		b = old.Lion.body(self._cat, clip, t, t * self.CLIPS[clip])
		if clip in ("Run", "Flee", "Walk"):
			R_, d = b["Hips"]
			b["Hips"] = (R_, d + V(0, 0, dict(Walk=-.02, Run=-.1, Flee=-.1)[clip]))
		return b

	def air(self, clip, f, key):
		if clip == "Startle":
			up = spline(f, [(0, 0), (7, 0), (11, 1), (13, 1), (16, 0), (36, 0)])
			return (0., .2 * up, .07 * up, -34 * up) if key[0] == "F" else (0., -.11 * up, .07 * up, -26 * up)
		if key[0] == "B":
			return 0., 0., -1., 0.
		w = .5 + .5 * math.sin(math.tau * (f / self.CLIPS[clip] + (.1 if key == "FL" else .6)))      # one heavy swat of each paw a loop
		return (-1 if key[1] == "R" else 1) * .2 * w * (1 if self.LEGS else 1), (.07 + .95 * w), .5 + .8 * w, -34 + 60 * w

	# -- paint --
	@staticmethod
	def short(P, seed):
		"""The lie of the short coat: back along the body, down the legs."""
		leg = smoothstep(7.0, 5.6, P[:, 2])
		return K.fbm(P, (8, 1.8, 6), 3, seed) * (1 - leg) + K.fbm(P, (8, 7, 1.3), 3, seed + 9) * leg

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		return self.SCALE * soft * .006 * self.short(P, 85)

	COLOURS = {  # coat on the back, coat, belly and inside of the legs, brow and bridge of the nose, cheek, mane by the face, mane behind it, its dark hair, pale chin, nose, tuft
		"Golden": ((158, 108, 66), (206, 150, 96), (232, 196, 148), (136, 100, 70), (198, 144, 92), (204, 132, 66), (150, 86, 42), (70, 42, 30), (240, 230, 212), (112, 66, 56), (62, 40, 30)),
		"White": ((196, 172, 138), (224, 204, 172), (240, 228, 206), (188, 160, 126), (220, 198, 164), (230, 210, 174), (208, 178, 136), (168, 132, 96), (246, 238, 222), (206, 142, 132), (196, 164, 126)),
		"Dark": ((138, 100, 68), (184, 138, 94), (216, 180, 136), (116, 86, 64), (172, 126, 84), (126, 82, 50), (52, 38, 32), (28, 23, 23), (232, 218, 196), (82, 56, 52), (28, 23, 23)),
		"Red": ((142, 78, 46), (190, 114, 68), (224, 168, 120), (120, 72, 48), (186, 112, 68), (182, 92, 46), (116, 50, 30), (58, 27, 23), (242, 222, 198), (112, 64, 56), (56, 28, 24)),
	}

	def mane(self, Q, C, hair, big):
		"""Gold round the face, darker back over the shoulders and down the chest, a dark streak from the brow over the crown."""
		gold, back, dark = C
		y, h = Q[:, 1], Q[:, 2] - UP
		far = smoothstep(7.2, 3.4, y + .5 * big)
		col = mix(gold, back, np.clip(far + .25 * hair, 0, 1))
		deep = np.maximum(smoothstep(3.6, .6, y + .6 * big), .85 * smoothstep(7.6, 5.0, h + .6 * big))
		col = mix(col, dark, np.clip(.85 * deep + .2 * hair, 0, .95))
		return mix(col, dark, .45 * smoothstep(.7, .0, Q[:, 0] + .25 * hair) * smoothstep(12.6, 13.4, h))

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind, h = np.abs(x), N[:, 2], T["kind"], z - UP
		Q = np.stack([ax, y, z], 1)
		D = np.stack([ax, y, h], 1)      # the heights the head was drawn at
		back, coat, under, brow, cheek, gold, behind, dark, pale, nose, tuft = (rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .22, 2, 92), K.fbm(P, .6, 2, 91)
		hair = self.short(P, 85)
		tone = lambda a, b, u: mix(a, b, np.clip(u, 0, 1))
		blob = lambda c, r: np.exp(-(((D - np.array(c)) / r) ** 2).sum(1))
		if T.get("hair"):
			s = K.fbm(P, (2.5, 2.5, 1), 2, 33)
			col = self.mane(Q, (gold, behind, dark), s, big)
			col = mix(col, tuft, (y < -14).astype(float))
			throat = smoothstep(8.0, 7.6, h) * smoothstep(6.8, 7.0, y)
			return mix(col, pale, .12 * throat)
		# the coat
		col = tone(back, coat, .62 - .34 * smoothstep(.3, .9, nz) + .12 * big + .12 * hair)
		low = np.maximum(smoothstep(-.1, -.75, nz) * (z > 4.5), .7 * smoothstep(1.3, .9, ax) * smoothstep(8.5, 6.5, z))
		col = mix(col, under * (1 + .05 * hair)[:, None], .75 * low)
		col = mix(col, under * (1 + .05 * hair)[:, None], .45 * smoothstep(2.6, .8, z))      # the paws
		end = smoothstep(1.3, .6, h) * (y < -13.6)
		col = mix(col, tuft, end)
		# the skin the mane grows from
		ends = np.interp(h, (2.9, 6.2, 6.9, 7.5, 8.5, 9.6, 10.6), (4.5, 4.4, 2.1, 1.3, .3, -.7, -1.1))
		root = smoothstep(-.1, .8, y - ends + .5 * wob) * smoothstep(5.6, 6.4, z) * (kind == BODY)
		leg = smoothstep(8.6, 7.4, z) * (y < 4.6)
		skin = self.mane(Q, (gold, behind, dark), hair, big) * .8
		col = mix(col, skin, root * (1 - leg))
		crown = (kind == HEAD) * np.maximum(smoothstep(7.9, 7.5, y), smoothstep(12.7, 12.95, h)) * (np.hypot(ax - 2.25, h - 12.95) > .9)
		col = mix(col, skin, crown)
		# the face
		edge = np.interp(h, (8.2, 8.6, 9.03, 9.44, 10.24, 11.04, 11.85, 12.45, 12.79, 12.9), (.72, .92, 1.1, 1.18, 1.5, 1.64, 1.58, 1.27, .8, .3))
		face = smoothstep(7.5, 7.9, y) * smoothstep(12.95, 12.65, h) * (kind != HOOF) * (h > 7.2)
		f = tone(brow, cheek, smoothstep(.45, 1.25, ax + .12 * wob) * smoothstep(12.6, 11.2, h) + .12 * hair)
		f = mix(f, cheek, .55 * smoothstep(.55, .25, ax) * smoothstep(10.2, 11.2, h) * smoothstep(12.5, 11.8, h))      # the warm bridge between the eyes
		f = mix(f, gold, .5 * smoothstep(edge - .35, edge, ax))
		f = mix(f, pale, .55 * blob((.62, 8.4, 12.05), (.24, .9, .2)))      # the light spots over the eyes
		muzzle = blob((.5, 9.3, 9.05), (.55, .9, .5))
		f = mix(f, mix(cheek, pale, .55), np.clip(1.5 * muzzle - .1, 0, .95))
		f = mix(f, pale * (1 + .03 * hair)[:, None], smoothstep(8.85, 8.6, h + .06 * wob) * smoothstep(7.9, 8.5, y))      # upper lip's edge, chin
		if variant != "White":      # four thin rows the whiskers grow from
			for i in range(4):
				line = 9.5 - .12 * i - .08 * (ax - .3)
				f = mix(f, dark, .42 * smoothstep(-.25, .3, np.sin(y * 24 + 2 * i)) * smoothstep(.034, .012, np.abs(h - line)) * smoothstep(.26, .36, ax) * smoothstep(.95, .8, ax) * smoothstep(8.2, 8.5, y))
		# the eye: a dark rim that runs down beside the nose, white under it
		ex, ez = ax - EYE[0], h - EYE[2]
		white = smoothstep(.15, .05, np.abs(ez + .38 - .22 * ex) - .05) * smoothstep(-.32, -.2, ex) * smoothstep(.52, .3, ex)
		f = mix(f, pale, .95 * white)
		f = mix(f, dark, .92 * smoothstep(.4, .31, np.hypot(ex / 1.15, ez / .72)))
		tear = np.interp(h, (9.7, 10.3, 10.62, 10.9, 11.15, 11.4), (.66, .56, .5, .48, .5, .58))
		f = mix(f, dark, .8 * smoothstep(.065, .02, np.abs(ax - tear)) * smoothstep(10.0, 10.8, h) * smoothstep(11.55, 11.4, h))
		f = mix(f, dark, .45 * smoothstep(.09, .02, ax) * smoothstep(11.5, 12.2, h))      # the crease up the forehead
		col = mix(col, f, face)
		col = mix(col, skin, face * smoothstep(edge + .02, edge + .16, ax) * (np.hypot(ax - 2.25, h - 12.95) > .9))
		ear = smoothstep(.95, .75, np.hypot(ax - 2.25, h - 12.95)) * (y > 6.2) * (y < 8.4)
		col = mix(col, mix(gold, pale, .15) * (1 + .06 * hair)[:, None], ear)
		col = mix(col, dark, .8 * ear * smoothstep(.1, -.4, N[:, 1]))      # dark behind
		col = mix(col, dark, .55 * ear * smoothstep(.45, .2, np.hypot(ax - 2.3, h - 12.85)) * smoothstep(.2, .6, N[:, 1]))
		col = self.shade(T, col, col * .62, .45)
		col = mix(col, rgb(24, 18, 17), .9 * smoothstep(.34, .3, np.linalg.norm(D - EYE, axis=1)))
		pad = (kind == NOSE).astype(float)
		col = mix(col, tone(nose, nose * .45, smoothstep(8.55, 8.95, h) + .1 * wob), pad)
		lips = smoothstep(.06, .02, np.abs(h - 8.5 + .16 * smoothstep(0, .6, ax))) * 0
		col = mix(col, dark, lips)
		claw = (kind == HOOF).astype(float)
		col = mix(col, mix(coat, under, .6) * (.96 + .08 * hair)[:, None], claw)
		col = mix(col, rgb(122, 66, 66) * (.95 + .1 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(240, 230, 206), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(206, 116, 116) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Lion())
