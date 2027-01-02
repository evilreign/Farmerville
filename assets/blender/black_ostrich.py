"""Farmerville ostrich generator (Blender 5.x, run as a Python module): bare pole of a neck, loose plumes, two toes.

    python assets/blender/black_ostrich.py --look side,three,head,Run:3   # pictures in /tmp/finish/Ostrich (rough_animal.py)
    python assets/blender/black_ostrich.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md (bird armature, plus `Neck3`). The shape is `ostrich()` in rough_shapes.py, sculpted after the
photos Alex picked; rough_bird.py gives it bones, and its clips (legs and all) come from the older ostrich.py.

Variants: Black, Grey, Tan, White.   Ground speeds: Walk 4.2, Run 18, Flee 25 studs/s.
Clips (24 fps, in place): Idle 72, Walk 24, Run 13, Graze 96, Startle 30 (not looped), Flee 12, Struggle 24, Exhausted 72, Squint 48
(lids only, lagoon_kit.py).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import bird_common as bc  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
import ostrich as old  # noqa: E402
from mathutils import Matrix, Quaternion  # noqa: E402
from rabbit import mix, rgb, smoothstep  # noqa: E402
from rough_bird import BirdAnimator, BirdRig, RoughBird  # noqa: E402

BODY, HEAD, BEAK, BEAK_J, TONGUE, CLAW = (R.KINDS.index(k) for k in ("body", "head", "beak", "beak_j", "tongue_j", "horn"))
SPREAD = .35      # the wings are sculpted folded: this much of the older bird's wing movements


class OstrichAnimator(BirdAnimator):
	def __init__(self, sp, rig):
		super().__init__(sp, rig)
		wing = old.wing
		old.wing = lambda side, spread=0., lift=0.: Quaternion().slerp(wing(side, spread, lift), SPREAD)
		old.CFG.update(old.OSTRICH)
		legs = old.Rig(rig.arm)
		self.frames = {c: getattr(old, "clip_" + c.lower())(legs) for c in old.CLIPS}
		old.wing = wing

	def pose(self, clip, f):
		out = super().pose("Squint", f) if clip == "Squint" else {}
		if clip != "Squint":
			all_ = self.frames[clip]
			for b, (at, q) in all_[int(round(f)) % len(all_) if clip not in bc.ONESHOT else min(int(round(f)), len(all_) - 1)].items():
				out[b] = Matrix.Translation(at) @ q.to_matrix().to_4x4()
		return out


class Ostrich(RoughBird):
	SPECIES = "Ostrich"
	VARIANTS = ["Black", "Grey", "Tan", "White"]
	GAZE = (.93, .33, .03)
	SIDE_Y = -.2
	HEAD_Y = 9e9
	WIDE = 10.0
	TRIS_RANGE = (6000, 26000)
	SIZE_RANGE = ((2.2, 4.2), (5.0, 7.4), (7.5, 8.2))
	BONE_ORDER = [x for b in RoughBird.BONE_ORDER for x in ((b, "Neck3") if b == "Neck2" else (b,))]
	BODY = dict(Hips=((0, -1.5, 5.2), (0, -.3, 5.2)), Spine=((0, -.3, 5.2), (0, .8, 5.15)), Chest=((0, .8, 5.15), (0, 2.5, 5.2)),
		Neck=((0, 2.7, 5.3), (0, 3.36, 6.7)), Neck2=((0, 3.36, 6.7), (0, 3.29, 8.1)), Neck3=((0, 3.29, 8.1), (0, 3.25, 9.5)), Head=((0, 3.25, 9.5), (0, 4.28, 9.67)),
		Jaw=((0, 3.55, 9.62), (0, 4.24, 9.64)), Tail1=((0, -2.8, 5.8), (0, -3.7, 6.1)), Tail2=((0, -3.7, 6.1), (0, -4.8, 5.9)))
	WING = (1.4, 1.7, 5.5), (1.8, .2, 5.25), (1.5, -1.6, 5.0)
	LEG = (.85, .1, 4.4), (.81, -.34, 2.3), (.78, .05, .24), (.75, .5, .15), (.715, 1.3, .07)      # hip, ankle, ball, root of the toes, tip
	LEG_Z = 3.0, 4.6
	LEG_R = .9, 1.5
	NECK_SOFT = .6, .6, .6, .22
	BEAK_TIP = (0, 4.28, 9.67)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=.62, exc=4.2 * .62)
	RUN = dict(duty=.3, exc=18 * .3 * 13 / 24)
	FLEE = dict(duty=.27, exc=25 * .27 * 12 / 24)
	A = dict(bc.Bird.A, hop=.8)
	VIEW = dict(size=8.0, mid=3.9, gap=1.2, eye_at=(0, 2.73, 7.6), eye_size=1.1, action=dict(Startle=(3, 7, 12, 15, 21), Struggle=(0, 5, 10, 14, 17), Exhausted=(0, 9, 18, 40, 60)))
	NECK = dict(at=(0, 2.58, 5.9), axis=(0, 0, 1), reach=.25)
	LOOK = {
		"Black": dict(iris=(74, 46, 32), pupil=(12, 9, 9), white=(70, 46, 42), iris_r=.94, pupil_r=.6),
		"Grey": dict(iris=(78, 52, 36), pupil=(12, 9, 9), white=(70, 54, 48), iris_r=.94, pupil_r=.6),
		"Tan": dict(iris=(92, 60, 36), pupil=(14, 10, 9), white=(80, 58, 46), iris_r=.94, pupil_r=.6),
		"White": dict(iris=(82, 92, 110), pupil=(14, 12, 14), white=(110, 84, 84), iris_r=.94, pupil_r=.55),
	}
	LID = {"Black": (196, 156, 148), "Grey": (172, 154, 146), "Tan": (210, 176, 148), "White": (240, 206, 198)}
	LID_LIP_K = False
	HAIR_SOFT = 20
	SQUINT_COVER = (.45, .3, 12.0)

	def animator(self, arm):
		return OstrichAnimator(self, BirdRig(self, arm))

	def leg_shares(self, P, g, foot):
		y, z = P[:, 1], P[:, 2]
		low = smoothstep(.35, -.35, z - g[1][2])
		pad = np.maximum(smoothstep(.42, .14, z), smoothstep(.22, .4, y - g[2][1]) * (z < .6))
		toe = np.where(foot, 1., smoothstep(-.14, .14, y - g[3][1]) * (z < .5))
		return dict(Upper=(1 - low) * (1 - toe), Lower=low * (1 - pad) * (1 - toe), Foot=low * pad * (1 - toe), Toe=toe)

	def weights(self, P, kind, jaw):
		W = super().weights(P, kind, jaw)
		x, y, z = P.T
		on = .95 * smoothstep(1.25, 1.8, np.abs(x)) * smoothstep(4.2, 4.75, z) * smoothstep(-2.3, -1.3, y) * smoothstep(2.4, 1.6, y) * (kind == BODY)
		for b in W:
			W[b] = W[b] * (1 - on)
		far = smoothstep(.7, -.5, y)
		for s, sx in (("L", -1), ("R", 1)):
			W[f"Wing{s}_Upper"] += on * (x * sx > 0) * (1 - far)
			W[f"Wing{s}_Lower"] += on * (x * sx > 0) * far
		return W

	def hair_weights(self, P, root, names, A):
		"""The long plumes at the back are the tail's."""
		tail = smoothstep(-2.75, -2.95, root[:, 1]) * (root[:, 2] > 5.45)
		far = smoothstep(-3.4, -4.4, P[:, 1])
		A = A * (1 - tail)[:, None]
		A[:, names.index("Tail1")] += tail * (1 - far)
		A[:, names.index("Tail2")] += tail * far
		return A

	# -- paint --
	COLOURS = {  # plumage deep, light, the wing's plumes, the tail's, down of the neck, skin, face, bill, its end, legs, their shields, nail
		"Black": ((30, 27, 31), (74, 66, 70), (248, 242, 230), (240, 222, 192), (214, 196, 184), (206, 160, 150), (196, 176, 166), (214, 118, 110), (150, 122, 104), (206, 168, 154), (176, 122, 112), (92, 76, 70)),
		"Grey": ((104, 88, 74), (168, 148, 126), (226, 214, 196), (206, 188, 162), (204, 194, 182), (178, 160, 150), (184, 172, 162), (196, 158, 134), (132, 116, 104), (178, 162, 152), (146, 126, 118), (86, 76, 70)),
		"Tan": ((158, 114, 66), (222, 180, 122), (252, 242, 220), (246, 226, 186), (238, 220, 192), (222, 182, 156), (226, 204, 176), (226, 142, 106), (158, 126, 98), (212, 168, 140), (182, 128, 100), (106, 84, 68)),
		"White": ((222, 214, 204), (254, 251, 244), (255, 253, 248), (255, 252, 246), (250, 240, 232), (244, 204, 194), (250, 232, 224), (240, 148, 142), (196, 164, 150), (238, 186, 174), (214, 146, 138), (150, 124, 114)),
	}

	@staticmethod
	def strands(P, seed):
		return K.fbm(np.stack([P[:, 0], .35 * P[:, 1], P[:, 2] - .4 * P[:, 1]], 1), (5, 2.2, 5), 3, seed)

	def relief(self, P, N, T):
		x, y, z = P.T
		down = (T["kind"] == BODY) * smoothstep(3.2, 3.8, z) * smoothstep(6.3, 5.9, z)
		shank = (T["kind"] == BODY) * smoothstep(2.9, 2.3, z)
		b, _, _ = K.cells(P, 9.0, 35, .5)
		return self.SCALE * (.05 * down * self.strands(P, 71) + .008 * shank * smoothstep(0, .2, b))

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		deep, light, plume, tail, down, skin, face, bill, tip, leg_c, shield, nail = (rgb(*c) for c in self.COLOURS[variant])
		wob, big = K.fbm(P, .9, 2, 91), K.fbm(P, .3, 2, 92)
		coat = mix(deep, light, np.clip(.22 + .35 * self.strands(P, 71) + .2 * big + .2 * nz, 0, 1))
		if T.get("hair"):
			C = self.rough.cards
			root = np.array([(c[0][0] + c[1][0]) / 2 for c in C])
			wide = np.array([np.linalg.norm(c[0] - c[1], axis=1).max() for c in C])
			own = (np.sin((np.arange(len(C)) + 1) * 12.9898) * 43758.5453) % 1.0
			col = coat * (.85 + .3 * own)[:, None]
			back, side = wide > .56, np.abs(wide - .492) < .0135      # rough_shapes.py draws the white plumes of the tail and of the wings in widths of their own
			assert back.sum() == 68 and side.sum() == 120, (back.sum(), side.sum())
			col = np.where(side[:, None], mix(plume, plume * .84, .8 * own), col)
			col = np.where(back[:, None], mix(tail, tail * .78, .9 * own), col)
			return np.where((z > 9.3)[:, None], mix(down, deep, .12 + .2 * own), col)
		# bare skin with thin pale down, from the collar to the crown
		hair = K.fbm(P, (14, 14, 3), 2, 85)
		bare = mix(skin, down, np.clip(.55 + .45 * hair + .25 * smoothstep(6.6, 8.6, z), 0, 1))
		col = mix(coat, bare, smoothstep(6.0, 6.3, z + .9 * (y - 3.35) + .2 * wob + .25 * hair) * smoothstep(2.4, 2.8, y))
		# thighs and shanks: smooth skin above, shields down the front below the ankle
		thigh = mix(leg_c, skin, .35)
		limb = smoothstep(4.35, 3.85, z + .25 * big) * (ax > .2) * smoothstep(1.0, .7, np.linalg.norm(np.stack([(ax - .87) / 1.0, (y - .25) / 1.6], 1), axis=1))
		limb = np.maximum(limb, z < 3.1)
		a = thigh * (.97 + .08 * wob)[:, None]
		row = np.abs(np.sin(z * 15)) ** .5
		front = smoothstep(.0, .5, N[:, 1]) * smoothstep(2.1, 1.8, z)
		a = mix(a, leg_c, smoothstep(2.6, 2.0, z))
		a = mix(a, shield * (.85 + .25 * row)[:, None], .75 * front)
		toes = smoothstep(.3, .6, nz) * smoothstep(.35, .2, z)
		a = mix(a, shield * (.85 + .25 * np.abs(np.sin(y * 17)) ** .5)[:, None], .7 * toes)
		col = mix(col, a, limb * (z < 5))
		# head: paler down, rosy round the eye and at the corner of the mouth
		c = self.unwarp(self.eyes[1].c)
		e = np.sqrt((ax - abs(c[0])) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
		h = mix(face, down, np.clip(.4 + .5 * hair, 0, 1))
		h = mix(h, mix(face, deep, .35), .35 * smoothstep(9.85, 10.0, z))
		rosy = mix(skin, bill, .6)
		h = mix(h, rosy, .75 * smoothstep(.17, .12, e))
		h = mix(h, rosy, .7 * smoothstep(.09, .03, np.abs(z - (9.6 + .25 * (y - 3.5)))) * smoothstep(3.45, 3.6, y))
		h = mix(h, bill, .8 * smoothstep(3.68, 3.82, y))
		ear = np.linalg.norm((np.stack([ax, y, z], 1) - (.24, 3.24, 9.66)) / (.1, .05, .06), axis=1)
		h = mix(h, skin * .75, .4 * smoothstep(1.2, .7, ear))
		col = mix(col, h, smoothstep(9.3, 9.5, z))
		col = self.shade(T, col, col * .62, .5)
		a = mix(bill, tip, smoothstep(3.95, 4.15, y))
		a = mix(a, mix(tip, rgb(230, 210, 190), .3), .35 * smoothstep(.6, .9, nz))
		hole = np.linalg.norm((np.stack([ax, y, z], 1) - (.085, 3.97, 9.79)) / (.03, .055, .05), axis=1)
		a = mix(a, a * .3, smoothstep(1.15, .8, hole))
		a = self.shade(T, a, a * .5, .4)
		col = mix(col, a, np.isin(kind, (BEAK, BEAK_J)).astype(float))
		col = mix(col, nail * (.9 + .3 * np.clip(nz, 0, 1))[:, None], (kind == CLAW).astype(float))
		wet = mix(rgb(150, 74, 76), rgb(206, 122, 118), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(206, 110, 112) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Ostrich())
