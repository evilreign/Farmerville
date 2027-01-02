"""Farmerville llama generator (Blender 5.x, run as a Python module): tall straight neck, banana ears, a long fleece on clean legs.

    python assets/blender/woolly_llama.py --look side,three,head,Run:3   # pictures in /tmp/finish/Llama (rough_animal.py)
    python assets/blender/woolly_llama.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `llama()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body moves comes from the older llama.py.

Variants: White, Brown, Black, Patched (cream, rust over the shoulders and down the back of the neck, dark round the eyes).
Ground speeds: Walk 3, Run 13, Flee 18 studs/s.
"""

from __future__ import annotations

import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import llama as old  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import Rx, V, mix, rgb, smoothstep  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF, HORN, DARK = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof", "horn", "dark"))
EYE = (.8, 7.15, 14.15)


def old_motion():
	"""The older llama's body movements: {clip: t -> {bone: rot, loc}}, without its legs."""
	nothing = lambda *a, **k: (V(0, 0, 0), 0., False)
	old.build_clip = lambda rig, name, n, fn, loop=True: fn
	old.gait_leg = old.leg_rest = old.air_leg = nothing
	rig = types.SimpleNamespace(legs={k: None for k in ("FL", "FR", "BL", "BR")})
	return {c: getattr(old, "clip_" + c.lower())(rig) for c in ("Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted")}


class Llama(Hoofed):
	SPECIES = "Llama"
	VARIANTS = ["White", "Brown", "Black", "Patched"]
	GAZE = (0.9, 0.42, 0.02)
	SIDE_Y = .6
	HEAD_Y = 6.3
	TRIS_RANGE = (8000, 24000)
	SIZE_RANGE = ((1.8, 2.6), (6.2, 7.4), (6.5, 7.2))
	TOE_OFF, CURL = 12, .25      # soft pads that stay flat
	LEGS = {
		"F": dict(top=(1.0, 2.3, 7.0), knee=(.98, 2.78, 3.4), ankle=(.97, 2.58, .85), toe=(.97, 3.5, .1), top_z=(4.7, 7.8), wide=(1.2, 2.0)),
		"B": dict(top=(1.0, -4.1, 7.2), knee=(1.0, -5.5, 3.6), ankle=(1.0, -4.95, .85), toe=(1.0, -4.05, .1), top_z=(5.2, 8.6), wide=(1.4, 2.5)),
	}
	TRUNK = (0, -4.9, 8.7), (0, -2.0, 8.8), (0, 1.0, 8.6)
	NECKS = (0, 3.7, 9.0), (0, 5.1, 11.3), (0, 5.8, 13.8), (0, 9.0, 13.3)
	NECK_SOFT, BACK_SOFT = (1.5, 1.3, .7), 2.0
	TAIL = (0, -5.9, 9.0), (0, -6.5, 8.8), (0, -6.8, 7.9), (0, -6.75, 7.0)
	TAIL_WIDE = (.6, .9)
	EAR = (.55, 6.0, 14.8), (.95, 6.05, 16.7), .8
	CONTACT = {"F": (-.04, .28), "B": (-.04, .28)}
	MAXANG = {"F": 45, "B": 50}
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 12, "Graze": 96, "Startle": old.STARTLE_FRAMES, "Flee": 12, "Struggle": old.STRUGGLE_FRAMES, "Exhausted": 72}
	GAITS = {      # a pace: both legs of a side swing nearly together
		"Walk": dict(v=3.0, phase={"BL": 0.0, "FL": .08, "BR": .5, "FR": .58}, duty={"F": .62, "B": .62}, center={"F": .05, "B": .08}, lift={"F": .36, "B": .3}, flex={"F": 60, "B": 42}),
		"Run": dict(v=13, phase={"BL": 0.0, "BR": .10, "FL": .32, "FR": .42}, duty={"F": .3, "B": .3}, center={"F": .1, "B": .02}, lift={"F": .6, "B": .5}, flex={"F": 80, "B": 55}, trail={"B": .2}),
		"Flee": dict(v=18, phase={"BL": 0.0, "BR": .09, "FL": .34, "FR": .43}, duty={"F": .23, "B": .24}, center={"F": .15, "B": .05}, lift={"F": .8, "B": .65}, flex={"F": 95, "B": 65}, trail={"B": .3}),
	}
	HOP = (15, 20, 24)
	VIEW = dict(size=7.4, mid=3.2, gap=1.2, eye_at=(0, 3.0, 5.9), eye_size=1.9, action=dict(Startle=(4, 8, 14, 20, 26), Struggle=(3, 7, 10, 15, 19), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 2.3, 5.1), axis=(0, .25, .97), reach=.7)
	LOOK = {v: dict(iris=(62, 40, 28), pupil=(14, 10, 9), white=(70, 52, 44), iris_r=.92, pupil_r=.55) for v in VARIANTS}
	LID = {"White": (206, 192, 174), "Brown": (128, 88, 58), "Black": (44, 39, 39), "Patched": (112, 92, 80)}
	LID_LIP_K = False
	LIFT_EARLY, REACH_OUT = .6, (.92, .4)
	WALK = dict(Hoofed.WALK, rise=.03, nod=3., low=-.1, neck=-1., tail=-3.)
	HAIR_SOFT = 30
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names(2)
	OLD_BODY = old_motion()

	def uv_boost(self, c):
		return 1.9 if c[2] > 12.9 else None

	def motion(self, clip, t):
		if clip == "Walk":
			b = self.walk(t)
			q = b["Neck"][0].to_quaternion()
			b["Neck"], b["Neck2"] = ((type(q)().slerp(q, k).to_matrix(), None) for k in (.6, .4))
			return b
		body, _, dz = self.OLD_BODY[clip](t)
		dz = dz[2] if isinstance(dz, tuple) else dz
		b = {}
		for n, d in body.items():
			at = d.get("loc")
			q = d["rot"]
			if clip == "Graze" and n == "Neck":      # the lips reach the grass, not the ground under it
				q = type(q)().slerp(q, .94)
			b[n] = (q.to_matrix(), None if at is None else at * old.K)
		R_, at = b["Hips"]
		b["Hips"] = (R_, (at if at is not None else V(0, 0, 0)) + V(0, 0, dz * old.K + dict(Run=-.1, Flee=-.05).get(clip, 0)))
		return b

	# -- paint --
	@staticmethod
	def wool(P):
		"""1 in the long fleece, 0 on the short hair of the face, ears and legs."""
		x, y, z = P.T
		wave = .2 * np.sin(y * 3 + x * 2) + .15 * np.sin(y * 7)
		face = smoothstep(12.3, 13.1, z + .35 * (y - 5.6)) * smoothstep(5.5, 6.3, y)
		return smoothstep(4.9, 5.7, z + wave) * (1 - np.maximum(face, smoothstep(14.7, 15.1, z)))

	@staticmethod
	def locks(P, seed):
		return K.fbm(np.stack([P[:, 0], P[:, 1] + .15 * P[:, 2], P[:, 2]], 1), (2.4, 2.4, .55), 3, seed)

	@staticmethod
	def short(P, seed):
		return np.where(P[:, 2] < 6, K.fbm(P, (8, 7, 1.4), 3, seed), K.fbm(P, (9, 2.2, 6), 3, seed + 9))

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		w = self.wool(P)
		return self.SCALE * soft * (.08 * w * self.locks(P, 71) + .006 * (1 - w) * self.short(P, 85))

	COLOURS = {  # fleece deep, fleece light, face, muzzle, nostrils, ear's inside, ear's tip, legs, pads, nails, tail
		"White": ((196, 176, 146), (240, 230, 208), (242, 235, 222), (196, 180, 168), (92, 76, 72), (206, 176, 160), (196, 184, 168), (236, 226, 208), (132, 116, 106), (104, 90, 84), (236, 224, 200)),
		"Brown": ((122, 76, 42), (190, 134, 82), (186, 142, 98), (222, 204, 182), (66, 48, 42), (150, 112, 86), (84, 54, 38), (122, 76, 46), (100, 76, 60), (78, 62, 54), (96, 50, 28)),
		"Black": ((36, 31, 31), (80, 71, 69), (58, 52, 52), (70, 62, 62), (30, 26, 27), (78, 66, 64), (36, 32, 33), (46, 41, 41), (54, 48, 47), (36, 32, 32), (44, 38, 37)),
		"Patched": ((196, 176, 146), (240, 230, 208), (238, 232, 222), (132, 118, 112), (62, 52, 50), (190, 160, 146), (96, 76, 66), (226, 216, 200), (122, 106, 96), (98, 84, 78), (168, 98, 52)),
	}
	RUST = (122, 72, 42), (178, 116, 72)

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		deep, light, face_c, muzzle, nostril, ear_in, ear_tip, leg_c, pad, nail, tail_c = (rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .22, 2, 92), K.fbm(P, .6, 2, 91)
		lock, hair = self.locks(P, 71), self.short(P, 85)
		front = (x >= 0) * 2. - 1
		w = np.where(z > 12.9, self.wool(P), 1.) if T.get("hair") else self.wool(P)
		up = np.clip(.66 + .5 * lock + .12 * big + .14 * nz, 0, 1)
		f = mix(deep, light, up)
		if variant == "Patched":      # rust over the shoulders and the back, up the back of the neck to the crown
			saddle = 1 - np.linalg.norm((Q - (1.0, .9, 9.4)) / (2.6, 3.0, 2.6), axis=1)
			s = np.clip((z - 9) / 5, 0, 1)
			nape = np.minimum(smoothstep(8.0, 9.0, z), smoothstep(.5, -.5, y - (3.7 + 1.9 * s) + .5 * wob))
			rust = np.maximum(smoothstep(-.1, .18, saddle + .25 * big + .08 * lock), nape)
			f = mix(f, mix(rgb(*self.RUST[0]), rgb(*self.RUST[1]), up), .92 * rust)
		elif variant == "Brown":      # paler down the throat and the chest
			f = mix(f, mix(rgb(176, 130, 84), rgb(226, 190, 144), up), .6 * smoothstep(.2, .9, N[:, 1] + .2 * wob) * (y > 2.5) * (z > 7))
		tail = smoothstep(-5.9, -6.5, y) * smoothstep(1.0, .7, ax)
		f = mix(f, tail_c * (.8 + .3 * up)[:, None], .85 * tail)
		f = mix(f, deep, .35 * smoothstep(7.0, 5.4, z))
		# short hair: the face, the ears, the legs
		b = np.tile(face_c, (len(P), 1)) * (1 + .05 * hair)[:, None]
		eye = np.linalg.norm((Q - EYE) * (.8, 1, 1), axis=1)
		if variant == "Patched":
			b = mix(b, rgb(88, 72, 66), .8 * smoothstep(.95, .4, np.linalg.norm((Q - (.8, 7.0, 14.05)) * (.6, .9, 1.25), axis=1) + .1 * wob))
		elif variant == "Brown":
			b = mix(b, rgb(236, 224, 206), .85 * smoothstep(.42, .22, ax + .06 * wob) * (y > 6.4))
		else:
			b = mix(b, b * .72, .6 * smoothstep(.62, .3, eye))
		b = mix(b, muzzle * (1 + .08 * wob)[:, None], .8 * smoothstep(8.1, 8.9, y + .6 * (13.5 - z)))
		ear = smoothstep(14.7, 15.1, z) * (ax > .35)
		e = mix(face_c * (1 + .05 * hair)[:, None], ear_in * (1 + .06 * wob)[:, None], .8 * smoothstep(.2, .6, N[:, 1]))
		b = mix(b, mix(e, ear_tip, .7 * smoothstep(15.6, 16.6, z)), ear)
		legs = smoothstep(6.2, 5.0, z)
		b = mix(b, leg_c * (1 + .05 * hair)[:, None], legs)
		b = mix(b, pad * (1 + .05 * wob)[:, None], .8 * smoothstep(.45, .2, z))
		col = mix(b, f, w)
		col = mix(col, nail * np.ones((len(P), 1)), np.isin(kind, [HOOF, HORN]).astype(float))
		col = mix(col, rgb(34, 27, 25) * np.ones((len(P), 1)), (kind == DARK).astype(float))      # the lashes
		dark = variant == "Black"
		col = self.shade(T, col, col * (.55 if dark else .7), .4 if dark else .32)
		if not T.get("hair"):
			hole = np.linalg.norm((Q - (.18, 9.16, 13.45)) / (.13, .22, .12), axis=1)
			col = mix(col, nostril * .7, .85 * smoothstep(1.3, .8, hole))
			col = mix(col, rgb(38, 30, 28), .85 * smoothstep(.33, .25, eye))
		col = mix(col, rgb(150, 84, 82) * (.95 + .1 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(236, 226, 202), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(196, 116, 114) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Llama())
