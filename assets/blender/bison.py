"""Farmerville buffalo generator (Blender 5.x, run as a Python module): an American bison.

    python assets/blender/bison.py --look side,three,head,Run:3   # pictures in /tmp/finish/Buffalo (rough_animal.py)
    python assets/blender/bison.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `buffalo()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body moves comes from the older buffalo.py.

Variants: Brown, Dark, Tan, White (the rare white bison).
Ground speeds: Walk 2.15, Run 8.79, Flee 13.82 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import buffalo as old  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import V, mix, rgb, smoothstep, spline  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF, HORN = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof", "horn"))
EYE = (1.16, 7.92, 5.12)


class Buffalo(Hoofed):
	SPECIES, OLD = "Buffalo", old
	VARIANTS = ["Brown", "Dark", "Tan", "White"]
	GAZE = (0.88, 0.45, 0.03)
	SIDE_Y = 1.1
	HEAD_Y = 6.5
	TRIS_RANGE = (8000, 24000)
	SIZE_RANGE = ((2.5, 3.7), (7.4, 9.0), (5.2, 6.2))
	LEGS = {
		"F": dict(top=(1.3, 2.7, 5.8), knee=(1.28, 3.1, 2.15), ankle=(1.27, 2.88, .8), toe=(1.27, 3.7, .1), top_z=(3.6, 6.2), wide=(1.3, 2.2)),
		"B": dict(top=(1.2, -2.5, 6.1), knee=(1.3, -3.95, 2.35), ankle=(1.27, -3.6, .8), toe=(1.27, -2.75, .1), top_z=(3.6, 8.4), wide=(1.8, 3.0)),
	}
	TRUNK = (0, -3.4, 7.2), (0, -1.2, 7.7), (0, 1.2, 7.8)
	NECKS = (0, 4.3, 7.0), (0, 6.3, 6.3), (0, 9.3, 5.6)
	NECK_SOFT, BACK_SOFT = (1.5, .6), 1.8
	TAIL = (0, -4.5, 7.4), (0, -5.25, 6.95), (0, -5.55, 5.5), (0, -5.5, 3.8)
	TAIL_WIDE = (.3, .42)
	EAR = (1.15, 6.85, 5.95), (2.35, 6.55, 5.45), .5
	CONTACT = {"F": (-.06, .32), "B": (-.06, .32)}
	MAXANG = {"F": 45, "B": 50}
	STARTLE_AIR = -.01      # it stamps
	EASE = dict(Startle=dict(Hips=.6, Chest=.8, Neck=.7, Head=.7), Struggle=dict(Hips=.7))
	RAISE = dict(Struggle=dict(Neck=7, Head=6), Exhausted=dict(Neck=7), Flee=dict(Neck=3))
	CLIPS = {c: old.CLIPS[c] for c in ("Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted")} | {"Walk": 36}
	GAITS = {
		"Walk": dict(v=2.15, phase={"BL": 0.0, "FL": .285, "BR": .5, "FR": .785}, duty={"F": .65, "B": .65}, center={"F": .05, "B": .05}, lift={"F": .36, "B": .3}, flex={"F": 60, "B": 42}),
		"Run": dict(v=8.79, phase={"BL": 0.0, "BR": .20, "FL": .26, "FR": .46}, duty={"F": .36, "B": .38}, center={"F": .1, "B": .15}, lift={"F": .5, "B": .45}, flex={"F": 75, "B": 55}, trail={"B": .15}),
		"Flee": dict(v=13.82, phase={"BL": 0.0, "BR": .10, "FL": .38, "FR": .48}, duty={"F": .29, "B": .31}, center={"F": .15, "B": .2}, lift={"F": .6, "B": .55}, flex={"F": 88, "B": 62}, trail={"B": .2}),
	}
	VIEW = dict(size=8.6, mid=2.7, gap=1.5, eye_at=(0, 4.4, 2.9), eye_size=2.4, action=dict(Startle=(4, 9, 14, 20, 26), Struggle=(3, 7, 10, 15, 19), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 3.0, 3.6), axis=(0, .94, .3), reach=1.3)
	LOOK = {v: dict(iris=(74, 48, 32), pupil=(13, 10, 9), white=(92, 70, 58), iris_r=.88, pupil_r=.5) for v in VARIANTS}
	LID = {"Brown": (72, 54, 44), "Dark": (52, 42, 38), "Tan": (112, 84, 62), "White": (196, 172, 154)}
	LID_LIP_K = False
	LIFT_EARLY, REACH_OUT = .6, (.92, .4)
	WALK = dict(Hoofed.WALK, rise=.03, nod=3.5, low=-.08, neck=0., tail=-3.)
	HAIR_SOFT = 30
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names()

	def uv_boost(self, c):
		return 1.5 if c[1] > 6.6 else None

	def motion(self, clip, t):
		if clip == "Walk":
			return self.walk(t)
		b = {n: (R_, None if d is None else d * old.SCALE) for n, (R_, d) in super().motion(clip, t).items() if n in self.BONE_ORDER}
		for n in ("Tail1", "Tail2", "Tail3"):      # it hangs close to the rump: thrown straight up it would pull the skin along
			if n in b and clip in ("Startle", "Struggle", "Flee"):
				q = b[n][0].to_quaternion()
				b[n] = (type(q)().slerp(q, .55).to_matrix(), None)
		if clip in ("Run", "Flee"):      # low enough for the feet to stay flat as far as they step
			R_, d = b["Hips"]
			b["Hips"] = (R_, (V(0, 0, 0) if d is None else d) + V(0, 0, dict(Run=-.06, Flee=-.02)[clip]))
		return b

	def air(self, clip, f, key):
		if clip != "Startle":
			return super().air(clip, f, key)
		if key != "FR":
			return 0., 0., -1., 0.
		# a stamp, then a scrape over the ground with the same front hoof
		up = spline(f, [(0, 0), (11, 0), (14, 1), (16.2, 0), (17.5, .5), (20, .25), (22.5, .4), (24.5, 0), (34, 0)])
		go = spline(f, [(0, 0), (11, 0), (14, .3), (16.2, 0), (18, .35), (22.5, -.45), (24.5, 0), (34, 0)])
		return 0., go, .55 * up - .02, -25 * up

	# -- paint --
	@staticmethod
	def strokes(P, seed, k=1.0):
		leg = smoothstep(4.2, 3.0, P[:, 2])
		a = K.fbm(P + .25 * P[:, 2:3] * (0, 1, 0), (6 * k, 1.4 * k, 3.2 * k), 3, seed)
		return a * (1 - leg) + K.fbm(P, (6 * k, 5 * k, 1.1 * k), 3, seed + 9) * leg

	@staticmethod
	def curls(P, seed):
		return K.fbm(np.stack([P[:, 0], P[:, 1] + .3 * P[:, 2], P[:, 2]], 1), (2.6, 2.6, 1.0), 3, seed)

	@staticmethod
	def wool(P):
		"""1 in the thick coat of the front half, 0 on the short hair behind and below the knees."""
		x, y, z = P.T
		return smoothstep(-.4, 2.0, y + .25 * np.sin(z * 2.2)) * smoothstep(1.9, 2.9, z + .15 * np.sin(y * 5))

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		w = self.wool(P)
		return self.SCALE * soft * (.07 * w * self.curls(P, 71) + .022 * (1 - w) * self.strokes(P, 85))

	COLOURS = {  # wool deep, wool light, hind deep, hind light, head deep, head light, legs, skin round the eye, nose, horn, horn's tip, hoof
		"Brown": ((82, 54, 36), (140, 98, 64), (66, 45, 33), (110, 78, 54), (38, 27, 24), (82, 58, 46), (56, 40, 32), (100, 72, 60), (40, 34, 34), (132, 118, 98), (44, 38, 36), (44, 38, 35)),
		"Dark": ((42, 31, 27), (88, 64, 52), (38, 29, 26), (76, 57, 47), (26, 21, 21), (58, 45, 41), (38, 30, 28), (74, 60, 55), (30, 27, 28), (104, 94, 82), (34, 31, 31), (36, 32, 31)),
		"Tan": ((150, 104, 60), (214, 168, 110), (136, 98, 62), (190, 148, 102), (96, 62, 38), (150, 106, 68), (112, 78, 50), (146, 112, 88), (62, 50, 46), (164, 148, 120), (62, 52, 46), (70, 58, 50)),
		"White": ((206, 190, 164), (244, 236, 218), (204, 190, 168), (238, 230, 212), (198, 180, 152), (238, 226, 204), (226, 214, 192), (214, 186, 168), (150, 112, 106), (176, 162, 138), (92, 82, 74), (110, 98, 88)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		deep, light, hdeep, hlight, mdeep, mlight, leg_c, bare, nose_c, horn, tip, hoof = (rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .25, 2, 92), K.fbm(P, .7, 2, 91)
		curl, hair = self.curls(P, 71), self.strokes(P, 85)
		w = self.wool(P)
		up = np.clip(.6 + .5 * curl + .12 * big + .22 * nz, 0, 1)
		f = mix(deep, light, up)
		b = mix(hdeep, hlight, np.clip(.55 + .35 * hair + .15 * big + .3 * nz, 0, 1))
		col = mix(b, f, w)
		# darker toward the head, the throat and the breeches, as in the photos
		m = mix(mdeep, mlight, up)
		dark = np.maximum.reduce([smoothstep(5.0, 6.6, y + .3 * wob), smoothstep(4.6, 3.0, z + .3 * wob) * smoothstep(.6, 1.8, y), .8 * smoothstep(5.2, 3.8, z + .3 * wob) * smoothstep(3.8, 5.2, y)])
		col = mix(col, m, dark)
		col = mix(col, leg_c * (1 + .12 * hair)[:, None], smoothstep(3.0, 1.9, z + .2 * wob) * (y < 5.5))
		tail = (y < -4.9) * smoothstep(5.6, 4.6, z) * (ax < .5)
		col = mix(col, mdeep * (1 + .15 * hair)[:, None], .85 * tail)
		eye = np.linalg.norm((Q - EYE) * (.8, 1, 1), axis=1)
		if not T.get("hair"):
			col = mix(col, bare * (1 + .06 * wob)[:, None], .75 * smoothstep(.62, .3, eye))
			lips = smoothstep(8.1, 8.6, y) * smoothstep(4.2, 3.8, z)
			col = mix(col, mix(mlight, bare, .6) * (1 + .06 * wob)[:, None], .7 * lips)
		pale = variant == "White"
		col = self.shade(T, col, col * (.72 if pale else .55), .32 if pale else .42)
		if not T.get("hair"):
			col = mix(col, rgb(30, 24, 22), .85 * smoothstep(.25, .19, eye))
			hole = np.linalg.norm((Q - (.45, 9.1, 3.77)) / (.2, .3, .15), axis=1)
			col = mix(col, nose_c * .5, .85 * smoothstep(1.3, .8, hole))
		col = mix(col, nose_c * (1 + .08 * wob + .25 * np.clip(nz, 0, 1))[:, None], (kind == NOSE).astype(float))
		t = np.clip((z - 6.3) / 1.45, 0, 1)
		h = mix(horn * (1 + .1 * K.fbm(P, (5, 5, 1.5), 2, 33))[:, None], tip, smoothstep(.35, .95, t))
		h = mix(h, horn * .55, .6 * smoothstep(1.35, 1.0, ax))
		col = mix(col, h, (kind == HORN).astype(float))
		col = mix(col, hoof * (.95 + .1 * wob + .15 * smoothstep(0, .8, z))[:, None], (kind == HOOF).astype(float))
		col = mix(col, rgb(136, 78, 78) * (.95 + .1 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(232, 220, 194), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(182, 108, 108) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Buffalo())
