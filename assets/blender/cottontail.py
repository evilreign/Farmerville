"""Farmerville rabbit generator (Blender 5.x, run as a Python module): a wild rabbit.

    python assets/blender/cottontail.py --look side,three,head,Flee:5   # pictures in /tmp/finish/Rabbit (rough_animal.py)
    python assets/blender/cottontail.py --preview                       # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md. The shape and the fur are `rabbit()` in rough_shapes.py, sculpted after the photos Alex picked;
rough_animal.py makes it one body with one texture and skins it. The older rabbit.py stays: other species are built on its kit, and the
way a rabbit moves (the body in every clip) comes from there.

Size (rest pose): about 2.15 studs to the tips of the ears, 2.6 long.

Rig: the shared four-legged names plus Jaw, Nose, two bones in each ear and Tail1. Haunch, shank and foot of the back legs are pieces of
their own inside the fur, each on its own bone.

Variants: White (pink eyes), Brown (wild rabbit), Grey (silver agouti), Spotted (white with big brown patches).

Clips (24 fps, in place): Idle 72, Walk 24, Run 13, Graze 96, Startle 32 (not looped), Flee 12, Struggle 24, Exhausted 72, Squint 48.
Ground speeds: Walk 1.4, Run 6.0, Flee 10.0 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_kit as L  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import SIDES, Rabbit as Old, Rx, V, mix, rgb, seg_t, smoothstep, spline  # noqa: E402

BODY, HEAD, TONGUE, TOOTH, NOSE, THIGH, SHANK, FOOT = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "nose", "thigh", "shank", "foot"))
SHOULDER, ELBOW, WRIST, HAND = (1.1, 2.3, 4.3), (1.15, 1.6, 2.5), (1.02, 2.45, .85), (1.02, 3.7, .2)
HIP, KNEE, HEEL, TOE = (1.5, -4.5, 4.4), (2.0, -1.75, 2.2), (1.95, -4.75, .7), (2.0, -.1, .2)
EAR = (.5, 4.7, 9.1), (1.0, 4.35, 11.4), (1.55, 3.9, 14.0)
EYE = (1.3, 6.45, 8.42)


class Cottontail(R.RoughQuad):
	SPECIES = "Rabbit"
	VARIANTS = ["White", "Brown", "Grey", "Spotted"]
	GAZE = (0.93, 0.35, 0.1)
	SIDE_Y = 0.1
	HEAD_Y = 4.6
	TRIS_RANGE = (8000, 23000)
	SIZE_RANGE = ((0.85, 1.1), (2.4, 2.9), (2.0, 2.3))
	CONTACT = {"F": (-0.05, 0.2), "B": (-0.06, 0.72)}
	MAXANG = {"F": 40, "B": 70}
	SHIFT_MAX, AIR_BLEND, CLEAR, MAX_SLIP, STARTLE_AIR = 0.06, 0.08, 0.02, 0.03, 0.25
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 32, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = Old.GAITS
	VIEW = dict(size=2.6, mid=0.9, gap=0.9, eye_at=(0, 1.0, 1.25), eye_size=1.0,
		action=dict(Startle=(4, 8, 13, 17, 23), Struggle=(3, 7, 10, 15, 19), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 0.6, 1.02), axis=(0, 0.66, 0.75), reach=0.5)
	LOOK = {
		"White": dict(iris=(150, 52, 58), pupil=(96, 20, 30), white=(120, 50, 52), iris_r=.93, pupil_r=.5),
		"Brown": dict(iris=(66, 40, 26), pupil=(12, 9, 9), white=(30, 20, 16), iris_r=.93, pupil_r=.62),
		"Grey": dict(iris=(54, 38, 30), pupil=(12, 9, 9), white=(28, 20, 18), iris_r=.93, pupil_r=.62),
		"Spotted": dict(iris=(66, 40, 26), pupil=(12, 9, 9), white=(30, 20, 16), iris_r=.93, pupil_r=.62),
	}
	LID = {"White": (232, 206, 196), "Brown": (150, 116, 80), "Grey": (152, 144, 134), "Spotted": (128, 92, 64)}
	SQUINT_COVER = (0.45, 0.3, 16.0)
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}
	LID_LIP_K = False
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Nose", "EarL", "EarL2", "EarR", "EarR2"] + L.Quad.LEG_BONES + ["Tail1"]

	def bones(self):
		h = tuple(self.rough.jaw.hinge)
		B = {
			"Root": ((0, 0, 0), (0, 2.0, 0), None),
			"Hips": ((0, -4.4, 5.0), (0, -1.6, 5.4), "Root"),
			"Spine": ((0, -1.6, 5.4), (0, 1.0, 5.3), "Hips"),
			"Chest": ((0, 1.0, 5.3), (0, 2.9, 5.8), "Spine"),
			"Neck": ((0, 2.9, 5.8), (0, 4.5, 7.7), "Chest"),
			"Head": ((0, 4.5, 7.7), (0, 8.6, 7.5), "Neck"),
			"Jaw": (h, (0, 8.0, 6.5), "Head"),
			"Nose": ((0, 8.1, 7.2), (0, 8.9, 7.2), "Head"),
			"Tail1": ((0, -6.5, 4.6), (0, -7.8, 4.9), "Hips"),
		}
		for s, sx in SIDES.items():
			side = lambda p: (sx * p[0], p[1], p[2])
			B["Ear" + s] = (side(EAR[0]), side(EAR[1]), "Head")
			B["Ear" + s + "2"] = (side(EAR[1]), side(EAR[2]), "Ear" + s)
			for fb, pts, par in (("F", (SHOULDER, ELBOW, WRIST, HAND), "Chest"), ("B", (HIP, KNEE, HEEL, TOE), "Hips")):
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (side(pts[0]), side(pts[1]), par)
				B[n + "Lower"] = (side(pts[1]), side(pts[2]), n + "Upper")
				B[n + "Hoof"] = (side(pts[2]), side(pts[3]), n + "Lower")
		return B

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		left = np.ones(len(P))
		near = lambda a, b: np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1)
		for s, sx in SIDES.items():
			mine = x * sx > 0
			for k, p in ((THIGH, "Upper"), (SHANK, "Lower"), (FOOT, "Hoof")):
				on = (kind == k) & mine
				W[f"LegB{s}_{p}"][on] = 1
				left[on] = 0
			sh, el, wr, ha = (np.array((sx * p[0], p[1], p[2])) for p in (SHOULDER, ELBOW, WRIST, HAND))
			t, u = seg_t(P, sh, el), seg_t(P, el, wr)
			d = np.minimum.reduce([near(sh, el), near(el, wr), near(wr, ha)])
			on = smoothstep(1.55, 1.05, d) * smoothstep(3.9, 2.5, z) * smoothstep(.1, .5, np.abs(x)) * (kind == BODY) * mine * (y > .2)
			on = np.where((z < 1.6) & (y > 1) & mine & (kind == BODY), 1.0, on)
			hand = smoothstep(.85, 1.1, u)
			low = smoothstep(-.18, .3, u) * (1 - hand)
			W[f"LegF{s}_Hoof"] += on * hand
			W[f"LegF{s}_Lower"] += on * low
			W[f"LegF{s}_Upper"] += on * (1 - hand - low)
			left = left - on
			e = [np.array((sx * p[0], p[1], p[2])) for p in EAR]
			ear = smoothstep(9.15, 9.9, z) * (kind == HEAD) * mine * (near(e[0], e[1]) < 1.4)
			ear = np.maximum(ear, (z > 10.3) & mine)
			e2 = smoothstep(.72, 1.15, seg_t(P, e[0], e[1]))
			W["Ear" + s] += ear * (1 - e2)
			W["Ear" + s + "2"] += ear * e2
			left = left - ear
		left = np.maximum(left, 0)
		in_mouth = np.isin(kind, [TONGUE, TOOTH])
		s = ((y - 2.9) * 1.6 + (z - 5.8) * 1.9) / (1.6 ** 2 + 1.9 ** 2)
		head = np.maximum(smoothstep(.55, 1.15, s) * smoothstep(3.2, 4.4, y), smoothstep(4.6, 5.6, y))
		head = np.where(in_mouth | (kind == NOSE), 1.0, head)
		neck = smoothstep(-.3, .5, s) * smoothstep(1.6, 3.4, y) * (1 - head)
		j = np.clip(jaw, 0, 1) * (head > 0)
		tip = np.exp(-(((P - (0, 8.6, 7.25)) / (.55, .5, .5)) ** 2).sum(1)) * (1 - j)
		tip = np.where(kind == NOSE, 1.0, np.clip(1.3 * tip, 0, 1)) * (head > .9)
		W["Jaw"] += left * head * j
		W["Nose"] += left * head * (1 - j) * tip
		W["Head"] += left * head * (1 - j) * (1 - tip)
		W["Neck"] += left * neck
		trunk = left * (1 - head - neck)
		tail = smoothstep(-6.45, -7.1, y) * smoothstep(1.3, .9, np.abs(x)) * smoothstep(3.0, 3.5, z)
		wh, wc = smoothstep(-.4, -2.8, y), smoothstep(-.4, 2.2, y)
		W["Tail1"] += trunk * tail
		W["Hips"] += trunk * (1 - tail) * wh
		W["Chest"] += trunk * (1 - tail) * wc
		W["Spine"] += trunk * (1 - tail) * (1 - wh - wc)
		return W

	def uv_boost(self, c):
		return 1.8 if c[1] > 4.6 and c[2] < 10 else None

	# -- paint --
	@staticmethod
	def strokes(P, seed, k=1.0):
		"""Fine hairs in the way the coat lies: along the body and the face, down the legs."""
		leg = smoothstep(2.8, 1.8, P[:, 2]) * (P[:, 2] > .9)
		a = K.fbm(P, (8 * k, 1.5 * k, 5.5 * k), 3, seed)
		b = K.fbm(P, (8 * k, 6 * k, 1.5 * k), 3, seed + 9)
		return a * (1 - leg) + b * leg

	def relief(self, P, N, T):
		bare = np.isin(T["kind"], [NOSE, TONGUE, TOOTH])
		return self.strokes(P, 81) * .085 * self.SCALE * ~bare * (1 - .6 * smoothstep(9.8, 10.4, P[:, 2])) * (1 - T["inner"])

	COLOURS = {  # back dark, back light, flank, under, eye ring, face, nape, ear's back, its inside, its rim, nose, feet, patches
		"White": ((226, 218, 206), (250, 246, 240), (244, 238, 230), (252, 250, 247), (244, 222, 214), (248, 243, 236), (240, 232, 222), (244, 232, 224), (246, 192, 186), (248, 240, 234), (222, 142, 140), (250, 246, 240), None),
		"Brown": ((84, 62, 44), (166, 128, 88), (158, 130, 98), (234, 222, 204), (222, 202, 170), (136, 102, 70), (172, 108, 62), (124, 96, 72), (222, 156, 142), (66, 48, 36), (118, 78, 66), (176, 138, 98), None),
		"Grey": ((84, 80, 76), (166, 160, 152), (160, 154, 146), (236, 232, 226), (222, 216, 206), (142, 136, 128), (152, 128, 104), (124, 116, 110), (226, 178, 168), (62, 58, 56), (120, 88, 82), (184, 176, 166), None),
		"Spotted": ((226, 218, 206), (250, 246, 240), (244, 238, 230), (252, 250, 247), (150, 112, 78), (248, 243, 236), (240, 232, 222), (104, 74, 54), (236, 176, 164), (84, 58, 44), (196, 126, 118), (250, 246, 240), ((92, 62, 42), (140, 98, 66))),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		*cs, patch = self.COLOURS[variant]
		dark, light, flank, under, ring, face_c, nape, ear_c, ear_in, rim, nose_c, feet = (rgb(*c) for c in cs)
		wob, big = K.fbm(P, .55, 3, 91), K.fbm(P, .28, 2, 92)
		hair, fleck = self.strokes(P, 81), self.strokes(P, 85, .6)
		legs = np.isin(kind, [THIGH, SHANK, FOOT])
		ears = smoothstep(9.4, 10.0, z) * (y < 5.9) * (kind == HEAD)
		head = smoothstep(3.9, 5.0, y + .25 * (z - 7) + .5 * wob) * (z > 5.2)
		# agouti: pale hairs with dark tips down the back, clearer along the flanks, white below
		col = mix(dark, light, np.clip(.56 + 1.0 * hair + .7 * fleck + .25 * wob, 0, 1))
		side = smoothstep(6.6, 4.2, z + .8 * wob) * (1 - head)
		col = mix(col, flank * (.9 + .5 * hair)[:, None], .6 * side)
		col = mix(col, nape, .6 * np.exp(-(((Q - (0, 3.1, 8.1)) / (1.3, 1.5, 1.2)) ** 2).sum(1)))
		low = smoothstep(2.6, 1.5, z + .5 * wob - .2 * (y > 1)) * ~legs * (1 - head)
		belly = np.maximum(low * smoothstep(1.3, .9, ax) * (y < 1.2), smoothstep(-.25, -.75, nz) * ~legs * (1 - head) * (z < 4.5))
		belly = np.maximum(belly, .75 * smoothstep(1.2, .5, ax + .3 * wob) * smoothstep(2.3, 3.2, y) * smoothstep(5.4, 4.4, z) * (1 - head))
		belly = np.maximum(belly, smoothstep(1.35, 1.0, ax) * (ax < 1.6) * legs * smoothstep(.1, -.4, N[:, 0] * np.sign(x)))
		paws = np.maximum((kind == FOOT) * 1., smoothstep(1.7, .7, z) * (kind == BODY) * (y > 1.2))
		col = mix(col, feet * (.94 + .5 * hair)[:, None], .8 * paws)
		# the face: pale ring round the eye, pale lips and chin, warm cheeks
		f = mix(face_c * .78, np.minimum(face_c * 1.25, 1), np.clip(.5 + 1.1 * hair + .6 * fleck, 0, 1))
		f = mix(f, dark, .35 * smoothstep(8.6, 9.3, z) * smoothstep(8.0, 6.6, y))
		col = mix(col, f, head * (1 - ears))
		eye = np.linalg.norm((Q - EYE) * (1, 1, 1.05), axis=1)
		pale = np.maximum(.85 * smoothstep(.98, .62, eye + .12 * wob), .8 * smoothstep(6.95, 6.5, z + .15 * wob) * (y > 4.9))
		pale = np.maximum(pale, .7 * smoothstep(.85, .45, np.linalg.norm((Q - (.35, 8.35, 6.95)) / (1, 1, .9), axis=1) + .1 * wob)) * head * (1 - ears)
		col = mix(col, mix(ring, under, smoothstep(7.4, 6.9, z)) * (.96 + .3 * hair)[:, None], pale)
		col = mix(col, under * (.97 + .3 * hair)[:, None], np.clip(belly, 0, 1))
		if patch:
			a, b = (rgb(*c) for c in patch)
			p = mix(a, b, np.clip(.5 + 1.1 * hair + .6 * fleck, 0, 1))
			d = lambda c, r: 1 - np.linalg.norm((Q - c) / r, axis=1)
			s = np.maximum.reduce([d((0, -4.6, 7.4), (2.7, 2.7, 2.6)), d((2.5, -.4, 5.8), (1.6, 1.9, 1.5)), d((1.6, 6.3, 8.6), (1.25, 1.7, 1.25)), d((.9, 4.3, 9.6), (1.2, 1.3, 1.2)), d((2.9, -4.4, 2.6), (1.5, 1.4, 1.3))])
			s = s + .3 * wob + .12 * fleck
			col = mix(col, p, smoothstep(-.03, .05, s) * (1 - paws) * (1 - ears))
		# ears: short hair behind, pink skin showing inside, a dark rim at the tip
		front = smoothstep(.1, .5, (N @ np.array((.67, .74, 0))) * 1. if (x >= 0).all() else np.sign(x) * N[:, 0] * .67 + N[:, 1] * .74)
		e = mix(ear_c * (.97 + .2 * hair)[:, None], mix(ear_in, ear_in * .86, np.clip(.5 + wob, 0, 1)), .9 * front)
		t = seg_t(Q, np.array(EAR[0]), np.array(EAR[2]))
		e = mix(e, rim, .7 * smoothstep(.84, .98, t + .05 * wob) * (1 - .5 * front))
		col = mix(col, e, ears)
		scut = smoothstep(-6.7, -7.1, y) * (ax < 1.3) * (z > 3.2) * smoothstep(6.1, 5.5, z)
		col = mix(col, rgb(252, 250, 246) * (.95 + .3 * hair)[:, None], scut)
		pale = variant in ("White", "Spotted")
		col = self.shade(T, col, col * (.72 if pale else .5), .3 if pale else .45)
		if not T.get("hair"):
			col = mix(col, dark * .3 if variant in ("Brown", "Grey") else ring * .55, .85 * smoothstep(.55, .47, eye))
		tip = smoothstep(.42, .2, np.linalg.norm((Q - (.12, 8.8, 7.25)) / (1, .9, .8), axis=1))
		col = mix(col, nose_c, .65 * tip)
		col = mix(col, nose_c * .42, (kind == NOSE).astype(float))
		col = mix(col, rgb(168, 92, 90) * (.9 + .2 * wob)[:, None], smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(240, 230, 206), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(206, 120, 118) * (.95 + .2 * wob)[:, None], (kind == TONGUE).astype(float))

	# -- motion: rabbit.py's --
	def motion(self, clip, t):
		b = Old.body(self, None, clip, t)
		if clip == "Graze":  # this head hangs lower than the old one: bend the neck less, so the lips stop at the grass
			n = self.CLIPS[clip]
			down = 1 - spline(t * n, [(0, 0), (44, 0), (52, 1), (64, 1), (72, 0), (90, 0)], n)
			R_, at = b["Neck"]
			b["Neck"] = (R_ @ Rx(18 * down), at)
		elif clip == "Startle":
			R_, at = b["Hips"]
			b["Hips"] = (R_, V(at.x, at.y, at.z * (1.15 if at.z > 0 else 1)))
		elif clip == "Exhausted":  # the longer coat under the belly needs a little more room over the ground
			R_, at = b["Hips"]
			b["Hips"] = (R_, V(at.x, at.y, at.z + .04))
		return b

	body_graze, body_hop, body_startle, body_struggle, body_exhausted = Old.body_graze, Old.body_hop, Old.body_startle, Old.body_struggle, Old.body_exhausted
	twitch, air, planted_shift = staticmethod(Old.twitch), Old.air, Old.planted_shift


if __name__ == "__main__":
	R.run(Cottontail())
