"""Farmerville turkey generator (Blender 5.x, run as a Python module): a tom on display.

    python assets/blender/wild_turkey.py --look side,three,head,Run:3   # pictures in /tmp/finish/Turkey (rough_animal.py)
    python assets/blender/wild_turkey.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md (bird armature). The shape is `turkey()` in rough_shapes.py, sculpted after the photos Alex
picked; rough_bird.py gives it bones and bird_common.py its clips.

Variants: Bronze, White, Black, Slate.
Clips (24 fps, in place): Idle 72 (gobbles, rattles its fan), Walk 24, Run 14, Graze 96 (pecks and scratches), Startle 30 (not looped),
Flee 12, Struggle 24, Exhausted 72, Squint 48 (lids only, lagoon_kit.py).
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import bird_common as bc  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import Rx, Ry, Rz, mix, pulse, rgb, smoothstep  # noqa: E402
from rough_bird import RoughBird  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

BODY, HEAD, BEAK, BEAK_J, TONGUE, CLAW, FEATHER, BEARD, COMB, LEG = (R.KINDS.index(k) for k in ("body", "head", "beak", "beak_j", "tongue_j", "horn", "feather", "dark", "comb", "leg"))
FAN, BUSH, WING, SMALL = 8, 6, 5, 4      # how many points the middle line of each kind of feather has


class Turkey(RoughBird):
	SPECIES = "Turkey"
	VARIANTS = ["Bronze", "White", "Black", "Slate"]
	GAZE = (.93, .34, .03)
	SIDE_Y = -.1
	HEAD_Y = 9e9
	TRIS_RANGE = (6000, 26000)
	SIZE_RANGE = ((2.2, 3.9), (2.4, 3.3), (2.8, 3.9))
	BODY = dict(Hips=((0, -1.4, 5.6), (0, -.2, 5.8)), Spine=((0, -.2, 5.8), (0, .8, 6.0)), Chest=((0, .8, 6.0), (0, 2.0, 6.6)),
		Neck=((0, 2.5, 7.3), (0, 3.75, 7.6)), Neck2=((0, 3.75, 7.6), (0, 3.95, 8.75)), Head=((0, 3.95, 8.75), (0, 4.7, 8.9)), Jaw=((0, 4.45, 8.86), (0, 5.0, 8.3)),
		Tail1=((0, -3.7, 6.5), (0, -4.3, 9.0)), Tail2=((0, -4.3, 9.0), (0, -5.0, 12.)))
	WING = (1.9, 1.6, 7.2), (2.8, .3, 5.2), (2.4, -1.9, 2.2)
	LEG = (.9, -.5, 4.6), (1.05, .75, 3.5), (1.05, -.15, 2.3), (1.05, 0, .26), (1.05, 1.7, .14)
	LEG_Z = 2.7, 4.1
	LEG_R = 1.1, 1.7
	NECK_SOFT = .6, .6, .45
	WING_OPEN = .3, .2
	BEAK_TIP = (0, 5.12, 8.2)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=.62, exc=.62, lift=.13, curl=40)
	RUN = dict(duty=.4, exc=.9, lift=.18, curl=50)
	FLEE = dict(duty=.34, exc=1.1, lift=.21, curl=55)
	A = dict(bc.Bird.A)
	A.update(bob=.35, bob_hold=.55, waddle=3., waddle_yaw=2.5, hop=.65, scratch=True, peck_y=1.3, peck_pitch=-35., peck_z=.05, graze_pitch=-38., graze_drop=.12, neck_walk=(.02, -.01), tail_up=.45,
		run_head=(.1, -.08, -8.), flee_head=(.16, -.14, -10.), run_pitch=-7., flee_pitch=-12.)
	VIEW = dict(size=3.9, mid=1.6, gap=.7, eye_at=(0, 1.2, 2.5), eye_size=.9, action=dict(Startle=(3, 7, 13, 17, 23), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 1.08, 2.35), axis=(0, .15, 1), reach=.22)
	LOOK = {
		"Bronze": dict(iris=(86, 54, 36), pupil=(12, 9, 9), white=(70, 62, 78), iris_r=.9, pupil_r=.55),
		"White": dict(iris=(80, 56, 44), pupil=(12, 9, 9), white=(92, 92, 110), iris_r=.9, pupil_r=.55),
		"Black": dict(iris=(74, 46, 34), pupil=(11, 8, 9), white=(64, 52, 66), iris_r=.9, pupil_r=.55),
		"Slate": dict(iris=(84, 58, 46), pupil=(12, 10, 10), white=(80, 84, 104), iris_r=.9, pupil_r=.55),
	}
	LID = {"Bronze": (110, 146, 196), "White": (150, 178, 214), "Black": (136, 116, 160), "Slate": (134, 164, 206)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)

	def quill_bones(self, root, tip, t, n):
		s = "R" if root[0] > 0 else "L"
		if n == FAN:
			far = smoothstep(.3, .6, t)
			return {"Tail1": 1 - far, "Tail2": far}
		if n == BUSH:
			return {"Tail1": .6 + 0 * t, "Hips": .4 + 0 * t}
		y = root[1]
		wing = 1. if n == WING else float(smoothstep(2.15, 2.6, abs(root[0])) * smoothstep(7.4, 6.8, root[2]))
		low = float(smoothstep(.6, -.6, y)) if n == WING else 0.
		h, c = float(smoothstep(.6, -1.2, y)), float(smoothstep(0, 1.4, y))
		k = (1 - wing) / (h + c + max(1 - h - c, 0))
		return {f"Wing{s}_Upper": wing * (1 - low), f"Wing{s}_Lower": wing * low, "Hips": k * h, "Chest": k * c, "Spine": k * max(1 - h - c, 0)}

	def weights(self, P, kind, jaw):
		W = super().weights(P, kind, jaw)
		# the neck stands in front of the hunched shoulders: only what is close around it moves with it
		line = [np.array(self.BODY[b][0]) for b in ("Neck", "Neck2", "Head")] + [np.array(self.BODY["Head"][1])]
		d = np.minimum.reduce([np.linalg.norm(P - (a + np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a)), axis=1) for a, b in zip(line, line[1:])])
		keep = np.where(np.isin(kind, (BODY, HEAD)), np.where(kind == HEAD, 1., smoothstep(1.35, .85, d)) * np.maximum(smoothstep(3.0, 3.5, P[:, 1]), smoothstep(8.0, 7.4, P[:, 2]) * (kind == BODY)), 1.)
		if (kind == FEATHER).any():
			keep[kind == FEATHER] = 0
		for b in ("Neck", "Neck2", "Head", "Jaw"):
			W["Chest"] += W[b] * (1 - keep)
			W[b] = W[b] * keep
		snood = next(v for v, _, w in self.rough.soft if w == "comb")
		near = cKDTree(snood).query(P)[0]
		for m, share in (((kind == COMB) & (near < .03), dict(Head=1.)), ((kind == COMB) & (near >= .03), dict(Head=.45, Neck2=.35, Neck=.2)), (kind == BEARD, dict(Chest=1.))):
			for b in W:
				W[b][m] = share.get(b, 0.)
		m = kind == BEARD      # its tip hangs back when the breast leans down
		if m.any():
			z = P[m, 2]
			hang = .5 * smoothstep(z.max() - .3, z.min(), z)
			W["Root"][m], W["Chest"][m] = hang, 1 - hang
		return W

	def extra_pose(self, an, clip, b, h, t, f):
		if clip == "Idle":
			g = pulse(t, .42, .06)
			gob = math.sin(math.tau * f / 2.5) * g
			h["dy"] += .06 * g
			h["pitch"] += 12 * g
			h["jaw"] -= 20 * g
			h["hyaw"] += 7 * gob
			h["roll"] += 6 * gob
			sh = pulse(t, .86, .06)
			b["Tail1"] = (Rx(-3 * sh) @ b.get("Tail1", (Rx(0), None))[0], None)
			b["Tail2"] = (Rz(4 * math.sin(math.tau * f / 1.6) * sh) @ Rx(-4 * sh), None)
			b["Spine"] = (Ry(1.2 * math.sin(math.tau * f / 1.6) * sh), None)
		elif clip == "Graze":      # the head stays clear of the breast when it comes up with the body still tipped forward
			y, z = h["abs"]
			h["abs"] = y + .42 * float(smoothstep(6, 11, f) * smoothstep(96, 91, f)) * max(0., z / self.TIP0.z), z
		elif clip in ("Run", "Flee"):
			b["Tail1"] = (Rx(16 if clip == "Run" else 24) @ b["Tail1"][0], None)
		elif clip == "Exhausted":
			b["Tail1"] = (Rx(24) @ b["Tail1"][0], None)
			self.tired(b, .15, .6)
		elif clip == "Struggle":
			b["Tail2"] = (Rz(6 * math.sin(math.tau * f / 4.0)) @ b["Tail2"][0], None)

	# -- paint --
	COLOURS = {  # feather, its sheen, its rim, fan, its bars, band near the tip, tip, wing quills, their bars, legs, beard
		"Bronze": ((58, 44, 38), (168, 104, 60), (26, 22, 22), (134, 84, 52), (76, 48, 36), (34, 26, 26), (222, 184, 130), (62, 52, 48), (216, 206, 190), (206, 138, 130), (30, 25, 25)),
		"White": ((242, 238, 228), (255, 253, 246), (218, 212, 200), (248, 244, 236), (232, 226, 214), (240, 234, 224), (255, 252, 246), (246, 242, 234), (232, 226, 216), (232, 168, 156), (74, 66, 62)),
		"Black": ((36, 35, 42), (52, 104, 92), (20, 19, 24), (38, 36, 42), (58, 62, 68), (24, 22, 27), (104, 86, 72), (36, 35, 41), (70, 74, 82), (172, 124, 122), (22, 20, 23)),
		"Slate": ((118, 128, 150), (170, 182, 204), (76, 82, 102), (126, 136, 158), (90, 98, 120), (70, 76, 94), (204, 210, 222), (116, 126, 148), (182, 190, 206), (218, 158, 150), (42, 40, 46)),
	}

	def relief(self, P, N, T):
		kind = T["kind"]
		if (kind == FEATHER).any():
			f = kind == FEATHER
			T["quill"] = self.quills(P[f], self._corner()[f])
		return 0 * P[:, 0]

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		kind, nz = T["kind"], N[:, 2]
		base, sheen, rim, fan, bars, band, tip, wing, wbar, leg_c, beard = (rgb(*c) for c in self.COLOURS[variant])
		wob, big = K.fbm(P, .9, 2, 91), K.fbm(P, .35, 2, 92)
		if T.get("hair"):      # the soft bush under the tail
			return mix(mix(base, rim, .4), tip, np.clip(.12 + .3 * wob, 0, .35))
		col = mix(base * .85, rim, np.clip(.3 + .4 * big, 0, .6))
		# bare skin: a white crown, a blue face, red down the neck, smooth from one to the next
		white, blue, red = rgb(232, 236, 244), rgb(104, 150, 208), rgb(204, 52, 56)
		skin = smoothstep(7.45, 7.75, z) * smoothstep(2.9, 3.3, y)
		h = mix(blue, red, .9 * smoothstep(8.95, 8.35, z + .12 * wob))
		h = mix(h, mix(red, white, .25), .8 * smoothstep(4.15, 3.75, y) * smoothstep(9.7, 9.3, z))
		h = mix(h, white, smoothstep(9.42, 9.6, z + .05 * wob - .1 * (y - 4.2)))
		c = self.unwarp(self.eyes[1].c)
		e = np.sqrt((np.abs(x) - abs(c[0])) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
		h = mix(h, blue * .6, .7 * smoothstep(.34, .17, e))
		h = self.shade(T, h, h * .7, .4)
		col = mix(col, h, skin * np.isin(kind, (BODY, HEAD)))
		beak_c = rgb(214, 190, 156)
		a = mix(beak_c, mix(beak_c, rgb(140, 112, 92), .7), smoothstep(8.95, 8.6, z))
		a = self.shade(T, a, a * .6, .4)
		col = mix(col, a, np.isin(kind, (BEAK, BEAK_J)).astype(float))
		a = mix(rgb(196, 44, 50), rgb(232, 92, 88), np.clip(.5 + .5 * nz + .3 * wob, 0, 1))
		col = mix(col, a, (kind == COMB).astype(float))
		# legs: rings of scales down the front
		ring = .5 + .5 * np.cos(z * 22 + 1.2 * np.sin(4 * x))
		a = leg_c * (.9 + .12 * ring)[:, None]
		a = mix(a, leg_c * .8, .5 * smoothstep(.5, .2, z))
		col = mix(col, a, (kind == LEG).astype(float))
		col = mix(col, beard * (.9 + .3 * np.clip(wob + .5, 0, 1))[:, None], (kind == BEARD).astype(float))
		col = mix(col, mix(rgb(120, 96, 84), rgb(70, 54, 50), smoothstep(.15, .05, z)), (kind == CLAW).astype(float))
		f = kind == FEATHER
		if f.any():
			who, t, s, root, end = T["quill"]
			n = np.array([len(q[0]) for q in self.quill])[who]
			own = (np.sin((who + 1) * 12.9898) * 43758.5453) % 1.0
			u = np.abs(s)
			shaft = smoothstep(.09, .03, u) * smoothstep(1, .85, t)
			# small feathers: dark, a band of sheen, a darker rim
			lit = smoothstep(.35, .62, t) * smoothstep(.93, .84, t + .07 * u * u)
			a = mix(base * (.9 + .2 * own)[:, None], mix(base, sheen, .55 + .35 * own), lit * (1 - .25 * u))
			a = mix(a, rim, .9 * smoothstep(.86, .93, t + .07 * u * u))
			a = mix(a, a * (.86 if variant == "White" else .55), .7 * smoothstep(.4, .05, t))
			# the fan: bars across, a dark band and a pale tip
			tt = t - .035 * u * u
			b_ = .5 + .5 * np.sin(tt * math.tau * 9 + 1.1 * u)
			q = mix(fan * (.95 + .1 * own)[:, None], bars, .8 * smoothstep(.55, .8, b_) * smoothstep(.1, .25, t))
			q = mix(q, band, smoothstep(.8, .825, tt) * smoothstep(.92, .9, tt))
			q = mix(q, tip, smoothstep(.9, .92, tt))
			q = mix(q, q * .6, .55 * smoothstep(.8, 1, u) + .5 * shaft)
			a = np.where((n == FAN)[:, None], q, a)
			b_ = .5 + .5 * np.sin(t * math.tau * 8 + 1.6 * u)
			q = mix(wing * (.95 + .1 * own)[:, None], wbar, .85 * smoothstep(.5, .75, b_))
			q = mix(q, q * .6, .5 * smoothstep(.8, 1, u) + .5 * shaft)
			a = np.where((n == WING)[:, None], q, a)
			q = mix(mix(base, rim, .3), tip, .6 * smoothstep(.86, .93, t))
			a = np.where((n == BUSH)[:, None], q, a)
			col[f] = a
		wet = mix(rgb(150, 74, 76), rgb(206, 122, 118), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(206, 110, 112) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Turkey())
