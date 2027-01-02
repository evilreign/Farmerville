"""Farmerville horse generator (Blender 5.x, run as a Python module): a lean riding horse, long fine mane on one side, a full tail.

    python assets/blender/wild_horse.py --look side,three,head,Run:3   # pictures in /tmp/finish/Horse (rough_animal.py)
    python assets/blender/wild_horse.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `horse()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body moves comes from the older horse.py.

Variants: Bay (black mane, tail and legs), Chestnut (flaxen mane, a blaze), Black (a blaze, white hind socks), Grey.
Ground speeds: Walk 4.05, Run 19, Flee 26 studs/s.
"""

from __future__ import annotations

import math
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import horse as old  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import V, mix, rgb, seg_t, smoothstep  # noqa: E402
from rough_hoofed import Hoofed  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, HOOF = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "hoof"))
TAU = 2 * math.pi
EYE = (.84, 9.38, 10.42)


def old_motion():
	"""The older horse's body movements: {clip: t -> {bone: rot, loc}}, without its legs."""
	nothing = lambda *a, **k: (V(0, 0, 0), 0., False)
	old.build_clip = lambda rig, name, n, fn, loop=True: fn
	old.gait_leg = old.leg_rest = old.air_leg = nothing
	rig = types.SimpleNamespace(legs={k: None for k in ("FL", "FR", "BL", "BR")})
	return {c: getattr(old, "clip_" + c.lower())(rig) for c in ("Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted")}


class Horse(Hoofed):
	SPECIES = "Horse"
	VARIANTS = ["Bay", "Chestnut", "Black", "Grey"]
	GAZE = (0.92, 0.38, 0.0)
	SIDE_Y = 1.6
	HEAD_Y = 8.3
	TRIS_RANGE = (8000, 24000)
	SIZE_RANGE = ((1.8, 2.6), (9.3, 10.6), (6.7, 7.5))
	LEGS = {
		"F": dict(top=(1.05, 3.35, 7.6), knee=(1.05, 3.72, 3.75), ankle=(1.03, 3.56, 1.05), toe=(1.03, 4.35, .1), top_z=(4.8, 8.0), wide=(1.1, 1.9)),
		"B": dict(top=(1.0, -3.3, 8.1), knee=(1.05, -4.22, 3.5), ankle=(1.03, -4.16, 1.05), toe=(1.03, -3.4, .1), top_z=(5.0, 9.0), wide=(1.15, 2.05)),
	}
	BREAST = .85
	TRUNK = (0, -4.0, 8.6), (0, -1.4, 8.6), (0, 1.5, 8.5)
	NECKS = (0, 4.2, 8.4), (0, 6.3, 9.9), (0, 8.3, 11.0), (0, 12.0, 7.7)
	NECK_SOFT, BACK_SOFT = (1.6, 1.3, .7), 2.0
	TAIL = (0, -4.95, 9.05), (0, -5.68, 7.9), (0, -5.8, 5.2), (0, -5.75, 1.6)
	TAIL_WIDE = (.28, .42)
	EAR = (.42, 8.45, 11.4), (.76, 8.62, 12.75), .6
	CONTACT = {"F": (-.06, .36), "B": (-.06, .36)}
	MAXANG = {"F": 45, "B": 50}
	CLIPS = {"Idle": 72, "Walk": 34, "Run": old.RUN_FRAMES, "Graze": 96, "Startle": old.STARTLE_FRAMES, "Flee": old.FLEE_FRAMES, "Struggle": old.STRUGGLE_FRAMES, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=4.05, phase={"BL": 0.0, "FL": .285, "BR": .5, "FR": .785}, duty={"F": .62, "B": .62}, center={"F": .1, "B": 0.0}, lift={"F": .6, "B": .45}, flex={"F": 75, "B": 55}),
		"Run": dict(v=19.0, phase={"BL": 0.0, "BR": .10, "FL": .30, "FR": .40}, duty={"F": .24, "B": .24}, center={"F": .1, "B": -.1}, lift={"F": 1.1, "B": .75}, flex={"F": 105, "B": 65}, trail={"B": .3}),
		"Flee": dict(v=26.0, phase={"BL": 0.0, "BR": .09, "FL": .33, "FR": .42}, duty={"F": .22, "B": .22}, center={"F": .15, "B": -.1}, lift={"F": 1.15, "B": .8}, flex={"F": 112, "B": 70}, trail={"B": .35}),
	}
	VIEW = dict(size=10.4, mid=3.2, gap=1.5, eye_at=(0, 5.3, 5.8), eye_size=2.2, action=dict(Startle=(3, 8, 12, 17, 23), Struggle=(3, 8, 11, 16, 20), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 3.3, 5.4), axis=(0, .8, .55), reach=1.2)
	LOOK = {v: dict(iris=(66, 40, 26), pupil=(14, 10, 9), white=(76, 56, 46), iris_r=.94, pupil_r=.58) for v in VARIANTS}
	LID = {"Bay": (88, 50, 34), "Chestnut": (150, 82, 46), "Black": (42, 37, 37), "Grey": (128, 122, 122)}
	LID_LIP_K = False
	HAIR_SOFT = 30
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names(2)
	HAM = .5, .45, 1.0
	STEADY = 1, .6, .85
	LIFT_EARLY, REACH_OUT = .6, (.92, .4)
	WALK = dict(Hoofed.WALK, low=-.17)
	OLD_BODY = old_motion()

	def uv_boost(self, c):
		return 1.7 if c[1] > 8.3 else None

	def hair_weights(self, P, root, names, A):
		"""The tail's long hair swings from its own bones, all the way down; the skin has none that far."""
		t = [np.array(p, float) for p in self.TAIL]
		mine = smoothstep(-4.3, -4.5, root[:, 1]) * (np.abs(root[:, 0]) < .9)
		at = np.stack([np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1) for a, b in zip(t, t[1:])], 1)
		w = np.exp(-(at - at.min(1, keepdims=True)) / .3)
		w /= w.sum(1, keepdims=True)
		B = np.zeros_like(A)
		for i in range(3):
			B[:, names.index(f"Tail{i + 1}")] = w[:, i]
		dock = smoothstep(8.5, 9.1, P[:, 2])[:, None]      # its first hairs lie on the croup
		B *= 1 - dock
		B[:, names.index("Hips")] += dock[:, 0]
		A = A * (1 - mine)[:, None] + B * mine[:, None]
		ears = [names.index("EarL"), names.index("EarR")]      # the forelock stays on the brow when the ears turn
		A[:, names.index("Head")] += A[:, ears].sum(1)
		A[:, ears] = 0
		return A

	# -- motion --
	GRAZE = -77, 60      # the neck's and the head's turn with the lips in the grass

	CALM = {("Startle", "Hips"): .7, ("Startle", "Neck"): .6, ("Struggle", "Hips"): .7, ("Struggle", "Neck"): .55, ("Flee", "Hips"): .4, ("Run", "Hips"): .5}      # shares of the older horse's swings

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
			at, q = d.get("loc"), d["rot"]
			if clip == "Graze" and n in ("Neck", "Head"):
				i = n == "Head"
				q = q @ old.qx(self.GRAZE[i] - (old.GRAZE_NECK, old.GRAZE_HEAD)[i])
			if clip == "Graze" and n in ("Hips", "Spine", "Chest"):
				q = type(q)().slerp(q, .35)
			k = self.CALM.get((clip, n))
			if k is not None:
				q = type(q)().slerp(q, k)
			b[n] = (q.to_matrix(), None if at is None else at * old.K)
		q = b["Neck"][0].to_quaternion()      # the long neck bends in two places
		b["Neck"] = (type(q)().slerp(q, .6).to_matrix(), None)
		b["Neck2"] = (type(q)().slerp(q, .4).to_matrix(), None)
		R_, at = b["Hips"]
		b["Hips"] = (R_, (at if at is not None else V(0, 0, 0)) + V(0, 0, dz * old.K + dict(Run=.05, Flee=.08, Graze=.05).get(clip, 0)))
		if clip == "Startle":      # it sits down on its hocks as it rears
			R_, at = b["Hips"]
			b["Hips"] = (R_, at + V(0, .1, -.6) * old.sstep((t - .13) / .17) * (1 - old.sstep((t - .58) / .18)))
		return b

	def air(self, clip, f, key):
		w, front = f / self.CLIPS[clip], key[0] == "F"
		if clip == "Startle":      # up on the hind legs: the front ones fold under the chest and strike twice
			if not front:
				return 0., 0., -1., 0.
			up = old.sstep((w - .13) / .15) * (1 - old.sstep((w - .60) / .14))
			p = math.sin(old.math.tau * ((w - .28) / .17 - (.5 if key == "FR" else 0))) * old.sstep((w - .26) / .06) * (1 - old.sstep((w - .56) / .06))
			return 0., (-1.5 + .6 * p) * up, (-.1 - .55 * max(p, 0) + .3 * max(-p, 0)) * up, (-80 + 45 * max(p, 0)) * up
		if not front:      # both hind hooves lash out behind
			d = .03 if key == "BR" else 0.
			k = old.curve([(0, 0), (.24 + d, 0), (.40 + d, 1), (.48 + d, .85), (.60, 0), (1, 0)], w)
			up = old.sstep((w - .20 - d) / .08) * (1 - old.sstep((w - .52 - d) / .08))
			return 0., -1.5 * k, .5 * up + .9 * k - .3 * (1 - up), -20 * up - 50 * k
		d = .05 if key == "FR" else 0.      # and on the way back the front ones paw
		up = old.sstep((w - .64 - d) / .07) * (1 - old.sstep((w - .86 - d * .5) / .08))
		p = math.sin(math.tau * (w - .70 - d) / .2)
		return 0., (.1 + .4 * p) * up, 1.0 * up - .4 * (1 - up), (-65 + 25 * p) * up

	# -- paint --
	@staticmethod
	def short(P, seed):
		"""The lie of a short glossy coat: back along the body, down the legs."""
		leg = smoothstep(5.2, 4.0, P[:, 2])
		return K.fbm(P, (8, 1.8, 6), 3, seed) * (1 - leg) + K.fbm(P, (8, 7, 1.3), 3, seed + 9) * leg

	def relief(self, P, N, T):
		soft = np.isin(T["kind"], [BODY, HEAD]) * (1 - T["inner"])
		return self.SCALE * soft * .006 * self.short(P, 85)

	COLOURS = {  # coat deep, coat light, belly and flank, lower legs, muzzle, ear's inside, mane deep, mane light, hoof, skin round the eye
		"Bay": ((84, 42, 27), (148, 82, 52), (146, 88, 60), (38, 31, 30), (60, 46, 43), (70, 48, 40), (28, 24, 25), (62, 52, 50), (62, 54, 52), (60, 38, 30)),
		"Chestnut": ((118, 60, 34), (180, 104, 62), (178, 114, 76), (140, 76, 44), (142, 92, 70), (134, 84, 56), (190, 132, 76), (240, 200, 146), (118, 98, 82), (110, 62, 40)),
		"Black": ((34, 30, 32), (74, 67, 68), (54, 47, 47), (32, 28, 30), (52, 46, 48), (54, 46, 46), (22, 20, 22), (58, 53, 56), (78, 70, 68), (34, 29, 30)),
		"Grey": ((126, 127, 134), (192, 192, 195), (204, 203, 203), (106, 105, 112), (104, 98, 102), (148, 136, 136), (176, 175, 180), (236, 234, 232), (96, 90, 90), (92, 86, 88)),
	}
	WHITE = 238, 232, 222

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		deep, light, under, leg_c, muzzle, ear_in, mdeep, mlight, hoof, bare = (rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .22, 2, 92), K.fbm(P, .6, 2, 91)
		hair = self.short(P, 85)
		tone = lambda a, b, u: mix(a, b, np.clip(u, 0, 1))
		if T.get("hair"):
			s = K.fbm(P, (3, 3, .6), 2, 33)
			root = np.where(y < -4, smoothstep(6.5, 9.2, z), smoothstep(.8, .1, ax))
			return tone(mdeep, mlight, .45 + .55 * s + .25 * big - .15 * root)
		# the coat: glossy on the round muscles of the shoulder, the quarters and the crest, warm and pale to the flank
		gloss = sum(k * np.exp(-(((Q - np.array(c)) / r) ** 2).sum(1)) for c, r, k in (((1.5, -3.2, 8.9), (1.2, 1.9, 1.3), .32), ((1.5, 2.9, 7.9), (1.0, 1.1, 1.6), .26), ((1.7, .2, 8.6), (1.2, 2.2, .9), .24), ((.8, 6.0, 9.6), (.9, 1.5, .9), .18)))
		col = tone(deep, light, .42 + .22 * nz + gloss + .14 * big + .12 * hair)
		flank = np.maximum(smoothstep(6.8, 5.2, z + .4 * wob) * smoothstep(-3.4, -1.6, y) * smoothstep(3.4, 2.0, y), .8 * np.exp(-(((Q - (1.2, -2.6, 5.9)) / (1.2, 1.0, 1.1)) ** 2).sum(1)))
		col = mix(col, under * (1 + .07 * hair + .05 * big)[:, None], .5 * flank)
		if variant == "Grey":      # palest on the head
			col = mix(col, rgb(226, 224, 222), .55 * smoothstep(7.5, 9.2, y))
		# dark legs that fade into the coat above the knee and the hock
		if variant != "Chestnut":
			top = np.where(y > 0, 4.7, 4.9)
			col = mix(col, leg_c * (1 + .1 * hair)[:, None], smoothstep(top + .7, top - .7, z + .3 * wob) * (y < 6))
		else:
			col = mix(col, leg_c * (1 + .1 * hair)[:, None], .6 * smoothstep(5.0, 3.5, z + .3 * wob) * (y < 6))
		sock = dict(Chestnut=(2.0, -1), Black=(1.9, -1)).get(variant)
		if sock:
			col = mix(col, rgb(*self.WHITE) * (1 + .03 * hair)[:, None], smoothstep(sock[0] + .1, sock[0] - .12, z + .12 * wob) * (y < 0))
		# the face: along it from the poll to the lips
		face = (kind == HEAD) | (y > 8.0)
		along = (y - 8.6) * .67 + (11.4 - z) * .74
		lips = smoothstep(2.9, 3.9, along + .15 * wob) * face
		col = mix(col, muzzle * (1 + .06 * wob)[:, None], .9 * lips)
		eye = np.linalg.norm((Q - EYE) * (.8, 1, 1.1), axis=1)
		col = mix(col, bare * (1 + .05 * wob)[:, None], .75 * smoothstep(.5, .22, eye))
		out = N[:, 1] * .74 + nz * .67      # how much it looks out of the front of the face
		if variant in ("Chestnut", "Black"):      # a blaze from between the eyes down to the nose
			wide = np.interp(along, (.45, .8, 1.3, 2.6, 3.3, 3.85), (.0, .17, .24, .16, .12, -.2)) + .05 * wob + .03 * K.fbm(P, (7, 2, 2), 2, 61)
			col = mix(col, rgb(*self.WHITE) * (1 + .03 * hair)[:, None], smoothstep(.045, -.045, ax - wide) * smoothstep(.15, .45, out) * face)
		elif variant == "Bay":      # a small star
			star = ax / .17 + np.abs(along - 1.5) / .36 + .35 * wob + .2 * K.fbm(P, (7, 2, 2), 2, 61)
			col = mix(col, rgb(*self.WHITE), smoothstep(1.1, .7, star) * smoothstep(.2, .5, out) * face)
		ear = smoothstep(11.5, 11.8, z) * (ax > .3) * (y > 8.0) * (y < 9.1)
		col = mix(col, ear_in * (1 + .1 * hair)[:, None], .85 * ear * smoothstep(.25, .6, N[:, 1]))
		if variant != "Chestnut":
			col = mix(col, mdeep, .7 * ear * smoothstep(12.3, 12.75, z))
		# the skin the mane and the tail grow from
		crest = smoothstep(.22, .1, ax) * smoothstep(.5, .8, nz) * (y > 2.4) * (y < 8.9) * (z > 9.0)
		tail = smoothstep(-5.05, -5.4, y) * (ax < .5) * (z > 6)
		col = mix(col, mix(mdeep, mlight, .4), np.maximum(.9 * crest, tail))
		dark = variant == "Black"
		col = self.shade(T, col, col * (.55 if dark else .66), .4)
		hole = np.linalg.norm((Q - (.5, 11.66, 8.1)) / (.16, .26, .24), axis=1)
		col = mix(col, muzzle * .35, .9 * smoothstep(1.25, .8, hole))
		col = mix(col, rgb(28, 22, 21), .85 * smoothstep(.24, .18, np.linalg.norm(Q - EYE, axis=1)))
		col = mix(col, hoof * (.92 + .1 * wob + .2 * smoothstep(0, .8, z))[:, None], (kind == HOOF).astype(float))
		col = mix(col, rgb(150, 86, 84) * (.95 + .1 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(232, 222, 196), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(196, 118, 116) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Horse())
