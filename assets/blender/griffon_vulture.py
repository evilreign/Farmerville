"""Farmerville vulture generator (Blender 5.x, run as a Python module): a griffon vulture.

    python assets/blender/griffon_vulture.py --look side,three,head,Run:3   # pictures in /tmp/finish/Vulture (rough_animal.py)
    python assets/blender/griffon_vulture.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md (bird armature). The shape is `vulture()` in rough_shapes.py, sculpted after the photos Alex
picked; rough_bird.py gives it bones and bird_common.py its clips.

Variants: Brown, White, Black, Red.
Clips (24 fps, in place): Idle 72, Walk 28, Run 14, Graze 96 (tears at food on the ground), Startle 30 (not looped: a wing-beating
jump), Flee 12, Struggle 24, Exhausted 72, Squint 48 (lids only, lagoon_kit.py).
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
from rabbit import SIDES, Rx, Ry, Rz, mix, pulse, rgb, smoothstep  # noqa: E402
from rough_bird import RoughBird  # noqa: E402

BODY, HEAD, BEAK, BEAK_J, TONGUE, CLAW, FEATHER = (R.KINDS.index(k) for k in ("body", "head", "beak", "beak_j", "tongue_j", "horn", "feather"))


class Vulture(RoughBird):
	SPECIES = "Vulture"
	VARIANTS = ["Brown", "White", "Black", "Red"]
	GAZE = (.9, .42, .05)
	SIDE_Y = -.5
	HEAD_Y = 9e9
	SIZE_RANGE = ((1.1, 1.8), (2.9, 3.7), (2.7, 3.1))
	BODY = dict(Hips=((0, -2.4, 5.0), (0, -.6, 5.5)), Spine=((0, -.6, 5.5), (0, .5, 6.0)), Chest=((0, .5, 6.0), (0, 1.5, 6.6)),
		Neck=((0, 1.5, 6.8), (0, 1.75, 8.0)), Neck2=((0, 1.75, 8.0), (0, 2.15, 9.1)), Head=((0, 2.15, 9.1), (0, 3.3, 9.4)), Jaw=((0, 2.62, 9.26), (0, 3.6, 9.25)),
		Tail1=((0, -3.7, 3.9), (0, -5.2, 3.0)), Tail2=((0, -5.2, 3.0), (0, -6.9, 2.05)))
	WING = (1.5, 1.2, 7.0), (2.1, -1.5, 5.6), (1.2, -6.4, 2.6)
	LEG = (.95, -.7, 4.6), (1.1, .5, 3.5), (1.15, -.3, 1.75), (1.15, 0, .28), (1.15, 1.6, .16)
	LEG_Z = 2.5, 4.4
	NECK_SOFT = .7, .7, .5
	BEAK_TIP = (0, 4.02, 9.0)
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=.52, exc=.655, lift=.14, curl=40)
	RUN = dict(duty=.345, exc=.95, lift=.2, curl=50)
	FLEE = dict(duty=.277, exc=1.1, lift=.24, curl=55)
	A = dict(bc.Bird.A)
	A.update(bob=.3, bob_hold=.5, waddle=5., waddle_yaw=3.5, sway=.04, hop=.8, scratch=False, peck_y=1.0, peck_pitch=-60., peck_z=.05, graze_pitch=-44., graze_drop=.24,
		neck_walk=(.03, -.05), tail_up=.5, run_head=(.1, -.14, -10.), flee_head=(.18, -.26, -14.), run_pitch=-7., flee_pitch=-12.)
	VIEW = dict(size=3.8, mid=1.45, gap=.7, eye_at=(0, .76, 2.7), eye_size=.8, action=dict(Startle=(3, 7, 13, 17, 23), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, .66, 2.25), axis=(0, .1, 1), reach=.3)
	LOOK = {
		"Brown": dict(iris=(150, 78, 40), pupil=(14, 10, 9), white=(96, 64, 50), iris_r=.9, pupil_r=.45),
		"White": dict(iris=(196, 84, 46), pupil=(16, 10, 9), white=(120, 76, 48), iris_r=.9, pupil_r=.45),
		"Black": dict(iris=(226, 160, 70), pupil=(12, 9, 9), white=(110, 58, 50), iris_r=.9, pupil_r=.45),
		"Red": dict(iris=(244, 182, 66), pupil=(14, 10, 10), white=(92, 92, 104), iris_r=.9, pupil_r=.45),
	}
	LID = {"Brown": (172, 160, 158), "White": (226, 166, 84), "Black": (176, 66, 62), "Red": (136, 150, 176)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)

	def quill_bones(self, root, tip, t, n):
		"""Tail quills on the tail; the wing's feathers stiff on the wing; those over the back half with each, so that no gap opens between."""
		s = "R" if root[0] > 0 else "L"
		if root[1] < -3.3 and abs(root[0]) < .8:
			far = smoothstep(.25, .6, t)
			return {"Tail1": 1 - far, "Tail2": far}
		y = root[1]
		wing = float(smoothstep(1.15, 1.75, abs(root[0])))
		low = float(smoothstep(-.9, -2.2, y))
		h, c = float(smoothstep(.2, -1.6, y)), float(smoothstep(-.2, 1.0, y))
		out = {f"Wing{s}_Upper": wing * (1 - low), f"Wing{s}_Lower": wing * low}
		out.update(Hips=(1 - wing) * h, Chest=(1 - wing) * c, Spine=(1 - wing) * (1 - h - c))
		return out

	def extra_pose(self, an, clip, b, h, t, f):
		if clip == "Idle":      # hunches, then shrugs its wings
			sink = pulse(t, .35, .2)
			h["dz"] -= .08 * sink
			h["dy"] -= .03 * sink
			shrug = pulse(t, .84, .07)
			for s, sx in SIDES.items():
				b[f"Wing{s}_Upper"] = (Ry(-sx * 12 * shrug) @ b.get(f"Wing{s}_Upper", (Rx(0), None))[0], None)
			b["Tail1"] = (Rz(6 * math.sin(math.tau * 3 * t) * shrug) @ b.get("Tail1", (Rx(0), None))[0], None)
		elif clip == "Graze":
			h["hyaw"] += 6 * math.sin(math.tau * 4 * t)      # tears from side to side
		elif clip == "Exhausted":
			self.tired(b, .2, .6)

	# -- paint --
	COLOURS = {  # body, its pale edges, back of the wing, its edges, long quills, ruff, crown, face, beak, beak's end, legs, claws
		"Brown": ((150, 112, 78), (206, 172, 130), (122, 90, 64), (198, 162, 120), (58, 46, 41), (232, 214, 186), (214, 202, 186), (138, 140, 154), (92, 90, 100), (186, 184, 182), (150, 142, 140), (52, 46, 46)),
		"White": ((244, 236, 220), (255, 250, 240), (236, 226, 206), (255, 250, 238), (58, 52, 58), (250, 244, 230), (244, 214, 146), (240, 180, 74), (110, 102, 108), (70, 64, 70), (236, 188, 154), (64, 54, 54)),
		"Black": ((62, 56, 64), (104, 96, 108), (50, 46, 54), (92, 86, 100), (34, 31, 38), (92, 84, 96), (206, 82, 76), (190, 58, 58), (232, 216, 188), (250, 240, 220), (206, 184, 172), (44, 38, 40)),
		"Red": ((204, 118, 66), (242, 176, 112), (98, 94, 110), (160, 158, 176), (54, 50, 62), (250, 212, 158), (196, 206, 220), (122, 142, 178), (80, 80, 92), (160, 164, 176), (172, 166, 176), (46, 42, 50)),
	}

	def relief(self, P, N, T):
		kind, s = T["kind"], self.SCALE
		x, y, z = P.T
		if "quill" not in T and (kind == FEATHER).any():
			f = kind == FEATHER
			T["quill"] = self.quills(P[f], self._corner()[f])
		b, _, _ = K.cells(P, 7.0, 35, .5)
		leg = (kind == BODY) * smoothstep(2.3, 1.9, z)
		return s * .02 * leg * smoothstep(0, .2, b)

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		kind, nz = T["kind"], N[:, 2]
		body, edge, wing, wedge, quill, ruff, crown, face, beak, tip, leg_c, claw = (rgb(*c) for c in self.COLOURS[variant])
		wob, big = K.fbm(P, .9, 2, 91), K.fbm(P, .35, 2, 92)
		if T.get("hair"):      # the loose plumes of the ruff
			return mix(ruff, edge, np.clip(.25 + .5 * wob, 0, .5))
		# down and small feathers on the body: soft streaks running back and down, paler on the breast
		q = np.stack([x * 5, y * 1.6 + z * .8, z * 1.6 - y * .8], 1)
		streak = K.fbm(q, .9, 2, 33)
		col = mix(body, edge, np.clip(.25 + .3 * streak + .3 * smoothstep(.2, 1.8, y) * smoothstep(7.2, 5.5, z), 0, .85))
		col = mix(col, ruff, .7 * smoothstep(6.5, 7.1, z + .2 * big) * smoothstep(.9, 1.5, y))
		if "under" not in T:
			T["under"] = self.cover(P) if kind.min() == BODY else np.full(len(P), 9.)
		col = mix(col, mix(wing, quill, .3), .9 * smoothstep(.6, .35, T["under"]) * (z > 2.6))      # under the wings' feathers their own colour, not the body's
		# thighs pale, shanks bare and scaly
		col = mix(col, edge, .5 * smoothstep(4.2, 3.2, z) * (np.abs(x) > .3))
		b, r, _ = K.cells(P, 7.0, 35, .5)
		a = leg_c * (.9 + .12 * r - .14 * (1 - smoothstep(0, .2, b)))[:, None]
		bare = smoothstep(2.45, 2.0, z + .25 * big)
		col = mix(col, a, bare)
		# neck and head: short pale down, the face bare and darker round the eye and the beak
		up = smoothstep(7.0, 7.7, z) * smoothstep(.4, 1.0, y)
		h = mix(crown, mix(crown, face, .55), smoothstep(.1, .6, wob) * .5)
		h = mix(h, face, .55 * smoothstep(8.9, 8.2, z) * smoothstep(1.9, 2.7, y))      # the throat
		c = self.unwarp(self.eyes[1].c)
		e = np.sqrt((np.abs(x) - abs(c[0])) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
		h = mix(h, face, .85 * smoothstep(2.35, 3.0, y + .1 * wob))
		h = mix(h, face * .8, .8 * smoothstep(.45, .2, e))
		h = mix(h, face * .35, .8 * smoothstep(.21, .15, e))
		col = mix(col, h, up)
		col = self.shade(T, col, col * .6, .5)
		# beak: dark at the root, pale along the ridge and at the hook
		a = mix(beak, mix(beak, tip, .85), smoothstep(3.5, 3.9, y) * .8)
		a = mix(a, tip, .45 * smoothstep(.5, .9, nz) * smoothstep(3.4, 3.6, y))
		a = mix(a, mix(face, beak, .6), smoothstep(3.52, 3.44, y))
		hole = np.linalg.norm((np.stack([np.abs(x), y, z], 1) - (.27, 3.4, 9.6)) / (.07, .05, .1), axis=1)
		a = mix(a, beak * .3, smoothstep(1.2, .8, hole))
		a = self.shade(T, a, a * .5, .4)
		col = mix(col, a, np.isin(kind, (BEAK, BEAK_J)).astype(float))
		# every feather by itself: dark along the shaft and where it slips under the next, a pale rim
		f = kind == FEATHER
		if f.any():
			who, t, s, root, end = T["quill"]
			own = (np.sin((who + 1) * 12.9898) * 43758.5453) % 1.0
			tail = (root[:, 1] < -3.3) & (np.abs(root[:, 0]) < .8)
			long = tail | (end[:, 2] < 3.6) & (np.linalg.norm(end - root, axis=1) > 2)
			dark, rim = np.where(long[:, None], quill, wing), np.where(long[:, None], mix(quill, wedge, .3), wedge)
			a = dark * (.9 + .22 * own)[:, None]
			a = mix(a, rim, .35 * np.abs(s) ** 2 * (~long))
			rimmed = np.maximum(smoothstep(.72, .95, np.abs(s)), smoothstep(.86, .97, t))
			a = mix(a, rim, np.where(long, .35, .8) * rimmed)
			barbs = .5 + .5 * np.sin((t * np.where(long, 60, 22) + np.abs(s) * 3.0) * math.tau / 2)
			a = a * (.95 + .07 * barbs)[:, None]
			a = mix(a, a * .6, .6 * smoothstep(.07, .02, np.abs(s)) * smoothstep(.95, .8, t))
			a = mix(a, a * .5, .7 * smoothstep(.4, .0, t))
			under = N[f] @ np.array((0, -.3, 1)) < -.3
			a = np.where(under[:, None], mix(a, mix(quill, edge, .35), .6), a)
			col[f] = a
		k = kind == CLAW
		col = mix(col, mix(claw, claw * 1.8, .4 * smoothstep(.2, .9, nz)), k.astype(float))
		wet = mix(rgb(150, 74, 76), rgb(206, 122, 118), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(206, 110, 112) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Vulture())
