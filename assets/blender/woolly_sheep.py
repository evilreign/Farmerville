"""Farmerville sheep generator (Blender 5.x, run as a Python module): a white-faced ewe in full fleece.

    python assets/blender/woolly_sheep.py --look side,three,head,Run:3   # pictures in /tmp/finish/Sheep (rough_animal.py)
    python assets/blender/woolly_sheep.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `sheep()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body moves comes from the older sheep.py.

Variants: White, Cream, Black, Suffolk (cream fleece, black face and legs).
Ground speeds: Walk 1.2, Run 4.71, Flee 8.53 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
import sheep as old  # noqa: E402
from rabbit import Rx, V, mix, rgb, smoothstep  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof"))
EYE = (.93, 8.55, 9.67)


class Sheep(Hoofed):
	SPECIES, OLD = "Sheep", old
	VARIANTS = ["White", "Cream", "Black", "Suffolk"]
	GAZE = (0.9, 0.42, 0.08)
	SIDE_Y = .7
	HEAD_Y = 7.6
	TRIS_RANGE = (8000, 24000)
	SIZE_RANGE = ((1.4, 2.0), (4.2, 5.1), (2.9, 3.6))
	LEGS = {
		"F": dict(top=(1.35, 3.7, 6.2), knee=(1.33, 4.25, 2.3), ankle=(1.32, 4.0, .75), toe=(1.32, 4.65, .1), top_z=(4.0, 6.8), wide=(1.3, 2.1)),
		"B": dict(top=(1.3, -3.3, 6.4), knee=(1.38, -5.1, 2.35), ankle=(1.35, -4.8, .75), toe=(1.35, -4.15, .1), top_z=(4.2, 7.4), wide=(1.4, 2.4)),
	}
	TRUNK = (0, -3.9, 7.8), (0, -1.2, 7.9), (0, 1.9, 7.8)
	NECKS = (0, 4.9, 7.9), (0, 7.3, 9.4), (0, 10.5, 8.5)
	NECK_SOFT, BACK_SOFT = (1.6, .8), 2.0
	TAIL = (0, -4.4, 7.9), (0, -5.3, 7.1), (0, -5.5, 5.9), (0, -5.45, 4.5)
	TAIL_WIDE = (.7, 1.0)
	EAR = (.8, 7.85, 10.25), (2.65, 7.62, 9.8), 1.0
	CONTACT = {"F": (-.05, .2), "B": (-.05, .2)}
	MAXANG = {"F": 45, "B": 50}
	CLIPS = {"Idle": 72, "Walk": 32, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.2, phase={"BL": 0.0, "FL": .285, "BR": .5, "FR": .785}, duty={"F": .65, "B": .65}, center={"F": .03, "B": .03}, lift={"F": .22, "B": .19}, flex={"F": 60, "B": 42}),
		"Run": dict(v=4.71, phase={"BL": 0.0, "BR": .20, "FL": .26, "FR": .46}, duty={"F": .38, "B": .4}, center={"F": .06, "B": .1}, lift={"F": .32, "B": .3}, flex={"F": 75, "B": 55}, trail={"B": .1}),
		"Flee": dict(v=8.53, phase={"BL": 0.0, "BR": .10, "FL": .38, "FR": .48}, duty={"F": .29, "B": .31}, center={"F": .1, "B": .14}, lift={"F": .4, "B": .38}, flex={"F": 90, "B": 65}, trail={"B": .15}),
	}
	HOP = (9, 14, 18)
	VIEW = dict(size=5.0, mid=1.6, gap=.95, eye_at=(0, 2.5, 2.7), eye_size=1.3, action=dict(Startle=(4, 9, 13, 18, 21), Struggle=(3, 7, 10, 15, 19), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 1.75, 2.45), axis=(0, .8, .6), reach=.8)
	LOOK = {v: dict(iris=(150, 112, 58), pupil=(16, 12, 10), white=(120, 90, 66), iris_r=.86, pupil_r=.45) for v in VARIANTS}
	LID = {"White": (226, 206, 190), "Cream": (222, 198, 172), "Black": (50, 44, 42), "Suffolk": (40, 36, 36)}
	LIFT_EARLY, REACH_OUT = .6, (.92, .4)
	WALK = dict(Hoofed.WALK, rise=.018, nod=4., low=-.05, neck=-1., tail=-3.)
	HAIR_SOFT = 40
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names()

	def uv_boost(self, c):
		return 1.9 if c[1] > 7.6 else None

	def motion(self, clip, t):
		if clip == "Walk":
			return self.walk(t)
		b = super().motion(clip, t)
		move = lambda n, R_, d: (R_ @ b[n][0] if n in b else R_, (b[n][1] if n in b and b[n][1] is not None else V(0, 0, 0)) + d)
		if clip in ("Run", "Flee"):      # low enough for the feet to stay flat as far as they step
			b["Hips"] = move("Hips", Rx(0), V(0, 0, dict(Run=-.04, Flee=0)[clip]))
		return b

	# -- paint --
	@staticmethod
	def wool(P, N, inner):
		"""1 in the fleece, 0 on the bare face, ears and legs."""
		x, y, z = P.T
		ax = np.abs(x)
		edge = .12 * np.sin(z * 4 + 2 * ax) + .1 * np.sin(ax * 9 + y * 3)
		face = smoothstep(7.3, 7.65, y + edge) * smoothstep(7.9, 8.5, z + .9 * np.clip(y - 7.4, 0, 3) + edge)
		ear = smoothstep(.95, 1.1, ax) * (z > 9.3) * (y > 7.35)
		return smoothstep(3.3, 3.8, z + edge) * (1 - np.maximum(face, ear))

	@staticmethod
	def crimp(P, seed):
		"""Soft locks hanging down, waved across."""
		q = np.stack([P[:, 0], P[:, 1] + .12 * np.sin(P[:, 2] * 2.4), P[:, 2]], 1)
		return K.fbm(q, (2.6, 2.6, .8), 3, seed)

	@staticmethod
	def short(P, seed):
		leg = P[:, 2] < 4
		return np.where(leg, K.fbm(P, (9, 8, 1.6), 3, seed), K.fbm(P, (9, 2.2, 6), 3, seed + 9))

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		w = self.wool(P, N, T["inner"])
		return self.SCALE * soft * (.1 * w * self.crimp(P, 71) + .006 * (1 - w) * self.short(P, 85))

	COLOURS = {  # fleece deep, fleece light, its tips, face, face shade, muzzle, ear's inside, legs, hoof
		"White": ((196, 172, 136), (230, 214, 184), (242, 230, 206), (240, 231, 216), (216, 198, 180), (226, 172, 162), (232, 172, 156), (240, 230, 216), (112, 96, 82)),
		"Cream": ((164, 124, 82), (208, 170, 122), (226, 196, 152), (240, 226, 206), (212, 186, 158), (186, 130, 116), (222, 160, 142), (228, 206, 178), (98, 80, 66)),
		"Black": ((40, 33, 31), (84, 71, 64), (116, 96, 82), (52, 46, 45), (36, 32, 32), (34, 30, 31), (96, 74, 70), (48, 42, 41), (40, 36, 35)),
		"Suffolk": ((190, 166, 130), (226, 208, 176), (238, 226, 200), (44, 40, 41), (30, 27, 29), (34, 30, 32), (92, 72, 70), (42, 38, 39), (40, 36, 35)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		deep, light, tips, face_c, face_s, muzzle, ear_in, leg_c, hoof = (rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .25, 2, 92), K.fbm(P, .7, 2, 91)
		lock, hair = self.crimp(P, 71), self.short(P, 85)
		front = (x >= 0) * 2. - 1
		w = np.ones(len(P)) if T.get("hair") else self.wool(P, N, T["inner"])
		# the fleece: clean at the tips of the locks, warmer down between them and under the belly
		f = mix(deep, light, np.clip(.72 + .5 * lock + .12 * big + .14 * nz, 0, 1))
		f = mix(f, tips, np.clip(.25 + .5 * lock + .25 * nz, 0, .6))
		f = mix(f, deep * .96, .4 * smoothstep(5.4, 3.6, z))
		# short smooth hair on the face and legs
		b = np.tile(face_c, (len(P), 1)) * (1 + .05 * hair)[:, None]
		eye = np.linalg.norm(Q - EYE, axis=1)
		b = mix(b, face_s, np.clip(.5 * smoothstep(.6, .32, eye) + .35 * smoothstep(-.3, -.9, nz), 0, .7))
		ear = smoothstep(.85, 1.15, ax) * smoothstep(9.3, 9.6, z) * (y > 7.2) * (y < 8.45)
		b = mix(b, ear_in * (1 + .1 * wob)[:, None], .7 * ear * smoothstep(.15, .6, N[:, 1]))
		nose = smoothstep(.75, .3, np.linalg.norm((Q - (.12, 10.4, 8.45)) / (1.05, .8, .8), axis=1))
		b = mix(b, muzzle * (1 + .1 * wob)[:, None], .75 * nose)
		legs = smoothstep(4.2, 3.4, z)
		b = mix(b, leg_c * (1 + .05 * hair)[:, None], legs)
		b = mix(b, mix(leg_c, deep, .5), .4 * smoothstep(1.3, .6, z) * legs)
		col = mix(b, f, w)
		col = mix(col, hoof * (.95 + .12 * wob + .15 * smoothstep(0, .8, z))[:, None], (kind == HOOF).astype(float))
		dark = variant == "Black"
		col = self.shade(T, col, col * (.55 if dark else .72), .4 if dark else .3)
		if not T.get("hair"):
			hole = np.linalg.norm((Q - (.22, 10.42, 8.52)) / (.1, .2, .09), axis=1)
			col = mix(col, muzzle * .3, .8 * smoothstep(1.3, .8, hole))
			col = mix(col, face_s * .35, .85 * smoothstep(.27, .2, eye))
		col = mix(col, rgb(168, 92, 90) * (.95 + .1 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(238, 228, 204), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(206, 120, 118) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Sheep())
