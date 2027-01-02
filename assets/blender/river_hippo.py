"""Farmerville hippo generator (Blender 5.x, run as a Python module): a common hippopotamus.

    python assets/blender/river_hippo.py --look side,three,head,Run:3   # pictures in /tmp/finish/Hippo (rough_animal.py)
    python assets/blender/river_hippo.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `hippo()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body moves comes from the older hippo.py.

Variants: Grey, Brown, Pink, Spotted (grey with big soft pink patches).
Ground speeds: Walk 2, Run 8, Flee 13.5 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from hippo import Hippo as Old  # noqa: E402
from rabbit import V, mix, rgb, smoothstep  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof"))
EYE = (1.32, 9.46, 6.5)


class Hippo(Hoofed):
	SPECIES = "Hippo"
	VARIANTS = ["Grey", "Brown", "Pink", "Spotted"]
	GAZE = (0.82, 0.56, 0.08)
	SIDE_Y = .9
	HEAD_Y = 7.0
	TRIS_RANGE = (8000, 24000)
	SIZE_RANGE = ((2.7, 3.6), (7.4, 8.8), (4.0, 4.8))
	LEGS = {
		"F": dict(top=(1.7, 3.3, 5.8), knee=(1.8, 3.75, 2.7), ankle=(1.78, 3.68, 1.0), toe=(1.78, 4.7, .1), top_z=(3.4, 6.4), wide=(1.5, 2.6)),
		"B": dict(top=(1.6, -3.6, 6.0), knee=(1.8, -5.4, 2.6), ankle=(1.78, -5.35, 1.0), toe=(1.78, -4.4, .1), top_z=(3.8, 7.2), wide=(1.6, 2.9)),
	}
	LOW = -.5
	TRUNK = (0, -4.6, 7.0), (0, -2.0, 7.3), (0, .8, 7.3)
	NECKS = (0, 4.6, 7.2), (0, 7.1, 6.9), (0, 11.0, 6.0)
	NECK_SOFT, BACK_SOFT = (1.6, 1.0), 2.2
	TAIL = (0, -6.1, 7.6), (0, -6.75, 6.6), (0, -6.95, 5.4), (0, -6.95, 4.2)
	TAIL_WIDE = (.45, .62)
	EAR = (1.15, 8.25, 7.6), (1.48, 8.2, 8.7), .6
	CONTACT = {"F": (-.3, .6), "B": (-.3, .6)}
	MAXANG = {"F": 42, "B": 42}
	CLIPS = Old.CLIPS
	GAITS = {
		"Walk": dict(v=2.0, phase={"BL": 0.0, "FL": .25, "BR": .5, "FR": .75}, duty={"F": .66, "B": .66}, center={"F": .03, "B": .06}, lift={"F": .26, "B": .24}, flex={"F": 28, "B": 24}),
		"Run": dict(v=8.0, phase={"BL": 0.0, "FR": .04, "BR": .5, "FL": .54}, duty={"F": .36, "B": .36}, center={"F": .06, "B": .1}, lift={"F": .45, "B": .38}, flex={"F": 55, "B": 45}, trail={"B": .1}),
		"Flee": dict(v=13.5, phase={"BL": 0.0, "BR": .12, "FL": .42, "FR": .54}, duty={"F": .27, "B": .27}, center={"F": .08, "B": .12}, lift={"F": .55, "B": .48}, flex={"F": 70, "B": 58}, trail={"B": .15}),
	}
	HOP = (10.5, 14, 17)
	VIEW = dict(size=8.2, mid=2.1, gap=1.1, eye_at=(0, 3.9, 2.5), eye_size=3.4, action=dict(Startle=(4, 9, 13, 17, 21), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 2.6, 3.1), axis=(0, 1, -.1), reach=1.6)
	LOOK = {
		"Grey": dict(iris=(104, 62, 38), pupil=(14, 10, 9), white=(110, 76, 70), iris_r=.84, pupil_r=.48),
		"Brown": dict(iris=(130, 80, 40), pupil=(14, 10, 9), white=(116, 82, 68), iris_r=.84, pupil_r=.48),
		"Pink": dict(iris=(104, 114, 130), pupil=(20, 16, 18), white=(150, 100, 100), iris_r=.84, pupil_r=.48),
		"Spotted": dict(iris=(104, 62, 38), pupil=(14, 10, 9), white=(116, 80, 76), iris_r=.84, pupil_r=.48),
	}
	LID = {"Grey": (132, 96, 94), "Brown": (142, 100, 80), "Pink": (222, 158, 152), "Spotted": (160, 116, 114)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names()

	def uv_boost(self, c):
		return 1.3 if c[1] > 7.2 else None

	def motion(self, clip, t):
		b = Old.motion(self, clip, t)
		if "Jaw" in b:      # the lower jaw hangs deep in its lips: it opens less far than the old one
			q = b["Jaw"][0].to_quaternion()
			b["Jaw"] = (type(q)().slerp(q, .7).to_matrix(), None)
		return b

	ears, tail = staticmethod(Old.ears), Old.tail
	m_idle, m_walk, m_run, m_flee, m_graze, m_startle, m_struggle, m_exhausted = (getattr(Old, "m_" + c.lower()) for c in ("Idle", "Walk", "Run", "Flee", "Graze", "Startle", "Struggle", "Exhausted"))

	# -- paint --
	@staticmethod
	def hide(P, seed):
		"""The fine net of wrinkles in the skin: soft, along the body."""
		return K.fbm(P, (2.2, 1.6, 3.4), 3, seed)

	def relief(self, P, N, T):
		x, y, z = P.T
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		neck = smoothstep(4.6, 5.6, y) * smoothstep(8.0, 7.0, y)
		folds = K.lines(y * .9 + .22 * z + .2 * K.noise(P, .5, 31), .55, .06) * neck * smoothstep(8.8, 7.6, z)
		return self.SCALE * soft * (.02 * self.hide(P, 71) - .045 * folds)

	COLOURS = {  # back, flank, blush (throat, belly, legs' insides), ears and eyes, muzzle, toenail
		"Grey": ((74, 66, 72), (112, 98, 102), (176, 122, 114), (190, 118, 106), (96, 82, 86), (134, 116, 106)),
		"Brown": ((92, 68, 54), (136, 104, 82), (194, 142, 114), (196, 126, 98), (112, 84, 68), (146, 122, 100)),
		"Pink": ((206, 150, 146), (230, 180, 172), (242, 198, 186), (232, 142, 134), (218, 154, 150), (212, 176, 160)),
		"Spotted": ((74, 66, 72), (112, 98, 102), (190, 134, 126), (200, 128, 118), (96, 82, 86), (134, 116, 106)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		big, wob = K.fbm(P, .18, 2, 92), K.fbm(P, .45, 2, 91)
		net = self.hide(P, 71)
		front = (x >= 0) * 2. - 1

		def skin(name):
			back, flank, blush, warm, muz, nail = (rgb(*c) for c in self.COLOURS[name])
			c = mix(flank, back, smoothstep(-.35, .75, nz + .3 * big) * smoothstep(3.5, 7.0, z + .5 * wob))
			# pink where the skin folds and where the sun never comes: belly, throat, cheeks, between the legs
			low = smoothstep(4.6, 2.9, z + .5 * wob) * (y < 7)
			cheek = np.exp(-(((Q - (1.9, 8.2, 4.9)) / (1.3, 1.2, 1.7)) ** 2).sum(1))
			throat = smoothstep(5.4, 3.6, z + .4 * wob) * smoothstep(4.5, 6.0, y) * smoothstep(9.4, 8.6, y)
			pinkish = np.maximum.reduce([.55 * low * smoothstep(.3, -.6, nz), .6 * cheek, .65 * throat, .3 * smoothstep(3.4, 1.6, z)])
			c = mix(c, blush, np.clip(pinkish * (1 + .3 * big), 0, .8))
			c = mix(c, muz, .6 * smoothstep(9.9, 10.5, y))
			# the ears and round them, the eyes: one soft warm glow each, as in the photos
			ear = np.linalg.norm((Q - (1.3, 8.2, 7.95)) * (1, 1, .85), axis=1)
			eye = np.linalg.norm(Q - EYE, axis=1)
			c = mix(c, warm, np.clip(.75 * smoothstep(1.15, .3, ear + .06 * wob), 0, .75))
			c = mix(c, warm, .6 * smoothstep(.85, .3, eye + .05 * wob))
			inside = smoothstep(.62, .4, np.linalg.norm((Q - (1.47, 8.3, 8.25)), axis=1)) * smoothstep(.3, .7, N[:, 1])
			c = mix(c, warm * .72, .7 * inside)
			return mix(c, nail * np.ones((len(P), 1)), (kind == HOOF).astype(float))

		if variant == "Spotted":
			# uneven patches that run into each other, as on a hippo with pale skin: the outline wanders, never a circle
			x0, y0, z0 = Q[:, 0], Q[:, 1], Q[:, 2]
			W = Q + np.stack([.5 * np.sin(1.1 * y0 + .7 * z0), .9 * np.sin(1.25 * z0 + .6 * y0 + 1) + .45 * np.sin(2.7 * z0 - 1.1 * x0), .7 * np.sin(1.05 * y0 + 2) + .4 * np.sin(2.3 * y0 + 1.3 * x0)], axis=1)
			spots = [((2.6, -3.2, 8.2), (2.4, 2.7, 1.5)), ((3.0, -1.6, 6.3), (1.9, 1.5, 1.7)), ((3.0, 2.6, 4.3), (1.7, 2.6, 1.2)), ((1.9, -5.5, 3.3), (1.4, 1.7, 2.0)), ((1.2, 9.9, 3.2), (1.5, 1.7, 1.1)), ((1.6, 4.6, 8.6), (1.5, 1.6, .9))]
			d = np.maximum.reduce([1 - np.linalg.norm((W - c) / r, axis=1) for c, r in spots]) + .25 * big + .1 * wob
			col = mix(skin("Spotted"), skin("Pink"), .9 * smoothstep(-.06, .16, d))
		else:
			col = skin(variant)
		col = col * (1 + .07 * net)[:, None]
		col = self.shade(T, col, col * .62, .42)
		hole = np.linalg.norm((Q - (.55, 10.89, 4.33)) / (.16, .5, .3), axis=1)
		col = mix(col, col * .35, smoothstep(1.2, .8, hole))
		if not T.get("hair"):
			col = mix(col, col * .4, .85 * smoothstep(.33, .26, np.linalg.norm(Q - EYE, axis=1)))
		else:
			col = np.tile(rgb(44, 38, 40), (len(P), 1))
		wet = mix(rgb(176, 88, 88), rgb(214, 128, 122), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(226, 212, 176), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(210, 126, 124) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Hippo())
