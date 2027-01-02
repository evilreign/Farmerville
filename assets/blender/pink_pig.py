"""Farmerville pig generator (Blender 5.x, run as a Python module): a farm pig.

    python assets/blender/pink_pig.py --look side,three,head,Run:3   # pictures in /tmp/finish/Pig (rough_animal.py)
    python assets/blender/pink_pig.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `pig()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps. The older pig.py stays: the wild hog is built with it, and the way the body moves comes from there.

Variants: Pink, Spotted (pink with black patches), Black, Saddleback (black with a white belt over the shoulders and front legs).
Ground speeds: Walk 1.31, Run 6.25, Flee 9.3 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
import pig as old  # noqa: E402
from rabbit import Rx, V, mix, rgb, smoothstep  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof"))
EYE = (1.25, 7.27, 9.32)
WALK = {"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}


class Pig(Hoofed):
	SPECIES, OLD = "Pig", old
	VARIANTS = ["Pink", "Spotted", "Black", "Saddleback"]
	GAZE = (0.86, 0.5, 0.08)
	SIDE_Y = .25
	HEAD_Y = 5.0
	SIZE_RANGE = ((1.3, 1.8), (4.8, 5.5), (3.2, 3.7))
	LEGS = {
		"F": dict(top=(1.35, 2.55, 6.3), knee=(1.38, 3.0, 2.9), ankle=(1.35, 2.85, 1.0), toe=(1.35, 3.7, .1), top_z=(4.7, 7.0), wide=(1.5, 2.3)),
		"B": dict(top=(1.25, -5.0, 7.6), knee=(1.38, -6.55, 3.15), ankle=(1.35, -6.2, 1.0), toe=(1.35, -5.35, .1), top_z=(4.6, 9.8), wide=(1.9, 3.5)),
	}
	TRUNK = (0, -5.6, 8.0), (0, -2.6, 8.2), (0, .8, 8.1)
	NECKS = (0, 3.6, 8.2), (0, 5.5, 8.7), (0, 10.2, 8.6)
	NECK_SOFT, BACK_SOFT = (1.5, 1.2), 2.2
	TAIL = (0, -7.3, 8.8), (0, -8.1, 9.2), (.1, -8.5, 9.75), (.3, -8.3, 10.4)
	TAIL_WIDE = (.3, .9)
	EAR = (1.35, 5.95, 10.3), (2.45, 6.8, 12.75), 1.5
	CONTACT = {"F": (-.03, .26), "B": (-.03, .26)}
	MAXANG = {"F": 45, "B": 50}
	CLIPS = {"Idle": 72, "Walk": 30, "Run": 12, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.31, phase=WALK, duty={"F": .65, "B": .65}, center={"F": .03, "B": .05}, lift={"F": .22, "B": .19}, flex={"F": 60, "B": 42}),
		"Run": dict(v=6.25, phase={"BL": 0.0, "BR": .20, "FL": .26, "FR": .46}, duty={"F": .36, "B": .38}, center={"F": .08, "B": .24}, lift={"F": .25, "B": .15}, flex={"F": 65, "B": 42}),
		"Flee": dict(v=9.3, phase={"BL": 0.0, "BR": .10, "FL": .38, "FR": .48}, duty={"F": .29, "B": .31}, center={"F": .12, "B": .3}, lift={"F": .26, "B": .14}, flex={"F": 70, "B": 45}),
	}
	VIEW = dict(size=5.4, mid=1.5, gap=.95, eye_at=(0, 1.9, 2.5), eye_size=1.5, action=dict(Startle=(4, 8, 12, 17, 21), Struggle=(3, 7, 10, 15, 19), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 1.2, 2.3), axis=(0, .95, .3), reach=.8)
	LOOK = {v: dict(iris=(92, 62, 42), pupil=(14, 10, 10), white=(150, 118, 104), iris_r=.8, pupil_r=.42) for v in VARIANTS}
	LID = {"Pink": (232, 176, 162), "Spotted": (232, 176, 162), "Black": (62, 56, 56), "Saddleback": (62, 56, 56)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names()
	LIFT_EARLY, REACH_OUT = .6, (.92, .4)
	WALK = dict(Hoofed.WALK, rise=.018, nod=3.5, low=-.06, neck=0., tail=-3.)
	STEADY = 1, 1, 1      # its own gaits are steady already

	def __init__(self):
		super().__init__()
		self.rough.cards = []      # the few bristles on its crown are painted: in strips they looked like a zip

	def uv_boost(self, c):
		return 1.5 if c[1] > 5.5 else None

	def motion(self, clip, t):
		if clip == "Walk":
			return self.walk(t)
		b = super().motion(clip, t)
		move = lambda n, R_, d: (R_ @ b[n][0] if n in b else R_, (b[n][1] if n in b and b[n][1] is not None else V(0, 0, 0)) + d)
		if clip in ("Run", "Flee"):      # a heavy body: it pitches and bobs little, so the thighs never swing far out behind it
			R_, d = b["Hips"]
			b["Hips"] = (type(R_.to_quaternion())().slerp(R_.to_quaternion(), .5).to_matrix(), d * .5)
		if clip in ("Run", "Flee"):      # low enough for the feet to stay flat as far as they step
			b["Hips"] = move("Hips", Rx(0), V(0, 0, dict(Run=-.08, Flee=-.02)[clip]))
		elif clip == "Graze":      # on straight front legs: the long neck of this one does the reaching
			b["Chest"] = (b["Chest"][0], V(0, 0, -.1))
			b["Neck"] = move("Neck", Rx(-8), V(0, 0, 0))
		return b

	# -- paint --
	@staticmethod
	def bristles(P, seed, k=1.0):
		leg = smoothstep(4.6, 3.6, P[:, 2])
		a, b = K.fbm(P, (7 * k, 1.1 * k, 4.5 * k), 3, seed), K.fbm(P, (7 * k, 6 * k, 1.1 * k), 3, seed + 9)
		return a * (1 - leg) + b * leg

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		disc = smoothstep(9.75, 9.9, P[:, 1])
		wr = K.lines(P[:, 1] * .9 + .3 * P[:, 2] + .25 * K.noise(P, .8, 31), .3, .05) * smoothstep(9.75, 9.3, P[:, 1]) * smoothstep(8.3, 8.9, P[:, 1]) * smoothstep(8.6, 9.2, P[:, 2])
		return self.SCALE * soft * (.012 * self.bristles(P, 85, 1.7) * (1 - disc) - .03 * wr)

	COLOURS = {  # skin dark, skin light, hair, blush, snout, ear's inside, trotter
		"Pink": ((222, 150, 136), (240, 184, 168), (250, 222, 206), (226, 132, 120), (222, 126, 122), (232, 142, 132), (150, 116, 100)),
		"Black": ((40, 36, 37), (72, 66, 66), (104, 96, 94), (66, 54, 54), (98, 78, 78), (92, 70, 70), (58, 50, 48)),
	}

	@staticmethod
	def blobs(Q, seed, spots):
		"""Big uneven patches: > 0 inside."""
		w = .34 * K.fbm(Q, .5, 3, seed) + .1 * K.fbm(Q, 1.8, 2, seed + 1)
		return np.maximum.reduce([1 - np.linalg.norm((Q - c) / r, axis=1) for c, r in spots]) + w

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		wob, big = K.fbm(P, .6, 3, 91), K.fbm(P, .25, 2, 92)
		hair, fine = self.bristles(P, 81), self.bristles(P, 85, 1.7)
		front = (x >= 0) * 2. - 1
		ear = smoothstep(10.2, 10.8, z) * smoothstep(.9, 1.2, ax) * (y > 4.6)
		inside = ear * smoothstep(.1, .5, N[:, 1] - .2 * N[:, 0] * front)
		eye = np.linalg.norm(Q - EYE, axis=1)

		def coat(name):
			dark, light, hr, blush, snout, ear_in, trot = (rgb(*c) for c in self.COLOURS[name])
			c = mix(dark, light, np.clip(.68 + .12 * wob + .12 * big + .22 * nz, 0, 1))
			# thin pale bristles over the skin: thickest on the back, none under the belly
			c = mix(c, hr, np.clip((.42 + .22 * hair + .3 * fine) * smoothstep(-.6, .5, nz + .3) * (.75 if name == "Pink" else .5), 0, .8) * (1 - .6 * ear))
			# blood shows where the skin is thin
			warm = np.maximum.reduce([.5 * smoothstep(-.35, -.9, nz) * (z > 3), .5 * smoothstep(3.6, 1.2, z), .55 * smoothstep(8.4, 9.6, y + .3 * wob),
				.5 * smoothstep(.62, .32, eye), .35 * smoothstep(5.9, 5.2, z) * (ax < 1.2)])
			c = mix(c, blush, np.clip(warm * (1 + .25 * wob), 0, .8))
			c = mix(c, ear_in * (1 + .25 * wob)[:, None], .8 * inside)
			disc = smoothstep(9.5, 9.85, y)
			c = mix(c, snout * (1 + .25 * wob)[:, None], .8 * disc)
			return mix(c, trot * (.85 + .5 * wob + .2 * smoothstep(0, .9, z))[:, None], (kind == HOOF).astype(float))

		if variant in ("Pink", "Black"):
			col, pale = coat(variant), np.full(len(P), float(variant == "Pink"))
		else:
			pink, black = coat("Pink"), coat("Black")
			if variant == "Spotted":
				d = self.blobs(Q, 61, [((1.9, -4.9, 9.2), (1.5, 1.5, 1.4)), ((2.3, -.9, 7.2), (1.3, 1.3, 1.25)), ((.9, 1.6, 10.3), (1.5, 1.1, 1.2)), ((1.25, 6.9, 9.6), (.85, .9, .85)), ((2.0, 6.5, 11.8), (1.1, 1.1, 1.5))])
				dark = smoothstep(-.02, .06, d)
				pink = mix(pink, pink * rgb(214, 200, 204), smoothstep(-.14, .0, d) * (1 - dark))      # grey skin showing round each patch
			else:
				at = y - 2.35 - .18 * (z - 7) * (z > 5) + .55 * wob + .12 * hair
				belt = smoothstep(-1.35, -1.2, at) * smoothstep(1.35, 1.2, at)
				belt = np.maximum(belt * (z > 3.5), (y > -1) * (y < 5.5) * smoothstep(.1, -.1, z - 5.6 + .9 * np.maximum(np.abs(at) - 1.2, 0) + .8 * wob))
				dark = 1 - belt
			col, pale = mix(pink, black, dark), 1 - dark
		col = self.shade(T, col, col * .62, .45)
		hole = np.linalg.norm((Q - (.31, 9.95, 8.6)) / (.17, .5, .24), axis=1)
		col = mix(col, col * .3, smoothstep(1.15, .85, hole))
		if not T.get("hair"):
			col = mix(col, col * .45, .8 * smoothstep(.36, .27, eye))
		wet = mix(rgb(150, 72, 74), rgb(196, 112, 108), np.clip(.5 + wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(236, 224, 196), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(208, 122, 120) * (.95 + .2 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Pig())
