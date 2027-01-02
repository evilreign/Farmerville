"""Farmerville frog generator (Blender 5.x, run as a Python module): an American bullfrog.

    python assets/blender/bullfrog.py --look side,three,head,Flee:5   # pictures in /tmp/finish/Frog (rough_animal.py)
    python assets/blender/bullfrog.py --preview                       # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md. The shape is `frog()` in rough_shapes.py, sculpted after the photos Alex picked; rough_animal.py
makes it one body with one texture and skins it. The older frog.py stays: treefrog.py is built on it, and the way a frog moves (the body
in every clip) comes from there.

Size (rest pose, sitting): about 0.95 studs to the top of the eyes, 1.6 long, 1.5 wide across the folded knees.

Rig: the shared four-legged names without ears or tail, plus Jaw, Throat (the sac), Tongue1 and Tongue2. Thigh, shank and foot of the
back legs are pieces of their own with round ends inside each other at the knee and the heel, each on its own bone, so a folded leg
opens without dragging the flank along.

Variants: Green (green head, olive back, yellow throat), Brown (rusty with a dark eardrum), Tree (bright green, orange feet),
Spotted (leopard frog spots).

Clips (24 fps, in place): Idle 72, Walk 24, Run 14, Graze 96 (the tongue shoots out at a fly), Startle 28 (not looped), Flee 12,
Struggle 24, Exhausted 72, Squint 48. Ground speeds: Walk 1.0, Run 3.0, Flee 6.5 studs/s.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_kit as L  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
from frog import Frog as Old  # noqa: E402
from rabbit import SIDES, mix, rgb, seg_t, smoothstep  # noqa: E402

BODY, HEAD, TONGUE, THIGH, SHANK, FOOT = (R.KINDS.index(k) for k in ("body", "head", "tongue", "thigh", "shank", "foot"))
SHOULDER, ELBOW, WRIST = (1.75, .55, 2.15), (2.95, -.05, 1.05), (2.42, 1.9, .36)
HIP, KNEE, HEEL = (.95, -2.95, 1.55), (3.32, -.62, 1.55), (2.35, -3.42, .46)
LIP = np.array([(1.75, 2.86), (2.6, 2.9), (3.5, 3.02), (4.4, 3.12), (5.8, 3.16)])
DRUM = (1.78, 3.72)


class Bullfrog(R.RoughQuad):
	SPECIES = "Frog"
	VARIANTS = ["Green", "Brown", "Tree", "Spotted"]
	TEX = 1024
	GAZE = (0.9, 0.4, 0.18)
	SIDE_Y = 0.1
	SIZE_RANGE = ((1.35, 1.6), (1.45, 1.75), (0.85, 1.05))
	CONTACT = {"F": (-0.04, 0.2), "B": (-0.04, 0.66)}
	MAXANG = {"F": 50, "B": 80}
	ROUGHNESS, SPECULAR = 0.5, 0.35
	SHIFT_MAX, AIR_BLEND, CLEAR, MAX_SLIP, STARTLE_AIR = 0.04, 0.05, 0.03, 0.03, 0.25
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 28, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = {k: dict(g, center={"B": c}, flex=dict(g["flex"], B=f), lift=dict(g["lift"], B=h)) for (k, g), c, f, h in zip(Old.GAITS.items(), (-.16, -.22, -.46), (30, 60, 150), (.16, .32, .25))}
	VIEW = dict(size=1.7, mid=0.45, gap=1.0, eye_at=(0, 0.55, 0.75), eye_size=0.7,
		action=dict(Startle=(3, 7, 11, 15, 20), Struggle=(2, 6, 10, 14, 18), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 0.2, 0.55), axis=(0, 0.97, 0.2), reach=0.5)
	LOOK = {
		"Green": dict(iris=(178, 142, 52), pupil=(14, 12, 12), white=(40, 32, 20), iris_r=.86, pupil_r=.62, shape=(1.05, .8)),
		"Brown": dict(iris=(176, 112, 44), pupil=(14, 12, 12), white=(40, 28, 20), iris_r=.86, pupil_r=.55, shape=(1.05, .8)),
		"Tree": dict(iris=(216, 92, 30), pupil=(14, 12, 12), white=(44, 24, 16), iris_r=.88, pupil_r=.52, shape=(1.05, .8)),
		"Spotted": dict(iris=(206, 168, 66), pupil=(14, 12, 12), white=(40, 34, 20), iris_r=.86, pupil_r=.55, shape=(1.05, .8)),
	}
	LID = {"Green": (112, 122, 52), "Brown": (120, 92, 58), "Tree": (84, 158, 48), "Spotted": (106, 122, 62)}
	SQUINT_COVER = (0.45, 0.3, 14.0)
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}
	LID_LIP_K = False
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Throat", "Tongue1", "Tongue2"] + L.Quad.LEG_BONES

	def bones(self):
		h = tuple(self.rough.jaw.hinge)
		B = {
			"Root": ((0, 0, 0), (0, 1.6, 0), None),
			"Hips": ((0, -2.6, 2.1), (0, -.9, 2.5), "Root"),
			"Spine": ((0, -.9, 2.5), (0, .5, 2.8), "Hips"),
			"Chest": ((0, .5, 2.8), (0, 1.3, 3.1), "Spine"),
			"Neck": ((0, 1.3, 3.1), (0, 1.9, 3.3), "Chest"),
			"Head": ((0, 1.9, 3.3), (0, 5.0, 3.7), "Neck"),
			"Jaw": (h, (0, 5.0, 2.9), "Head"),
			"Throat": ((0, 2.7, 2.2), (0, 3.5, 2.3), "Jaw"),
			"Tongue1": ((0, 3.3, 2.9), (0, 3.9, 2.95), "Jaw"),
			"Tongue2": ((0, 3.9, 2.95), (0, 4.5, 3.0), "Tongue1"),
		}
		for s, sx in SIDES.items():
			side = lambda p: (sx * p[0], p[1], p[2])
			for fb, a, b, c, toe, par in (("F", SHOULDER, ELBOW, WRIST, (2.55, 3.1, .1), "Chest"), ("B", HIP, KNEE, HEEL, (3.75, .5, .08), "Hips")):
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (side(a), side(b), par)
				B[n + "Lower"] = (side(b), side(c), n + "Upper")
				B[n + "Hoof"] = (side(c), side(toe), n + "Lower")
		return B

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		left = np.ones(len(P))
		near = lambda a, b: np.linalg.norm(P - (np.array(a) + np.clip(seg_t(P, np.array(a), np.array(b)), 0, 1)[:, None] * (np.array(b) - np.array(a))), axis=1)
		for s, sx in SIDES.items():
			mine = x * sx > 0
			for k, p in ((THIGH, "Upper"), (SHANK, "Lower"), (FOOT, "Hoof")):
				on = (kind == k) & mine
				W[f"LegB{s}_{p}"][on] = 1
				left[on] = 0
			sh, el, wr = (np.array((sx * p[0], p[1], p[2])) for p in (SHOULDER, ELBOW, WRIST))
			t, u = seg_t(P, sh, el), seg_t(P, el, wr)
			body = (kind == BODY) & mine
			up, low = smoothstep(.95, .68, near(sh, el)) * smoothstep(.1, .62, t), np.maximum(smoothstep(.72, .5, near(el, wr)), (z < .8) & (np.abs(x) > 1.35) & (y > .6))
			on = np.maximum(up, low) * body
			hand = smoothstep(.82, 1.02, u)
			bend = smoothstep(-.12, .22, u) * (low > 0)
			W[f"LegF{s}_Hoof"] += on * hand
			W[f"LegF{s}_Lower"] += on * (1 - hand) * bend
			W[f"LegF{s}_Upper"] += on * (1 - hand) * (1 - bend)
			left = left - on
		tongue = kind == TONGUE
		t2, t1 = smoothstep(3.7, 4.1, y), smoothstep(3.0, 3.5, y)
		W["Tongue2"] += tongue * t2
		W["Tongue1"] += tongue * t1 * (1 - t2)
		W["Jaw"] += tongue * (1 - t1) * (1 - t2)
		left = left * ~tongue
		head = smoothstep(1.3, 2.3, y)
		neck = smoothstep(.7, 1.3, y) * (1 - head)
		j = np.clip(jaw, 0, 1) * head
		sac = np.exp(-(((P - (0, 2.9, 2.35)) / (1.3, 1.0, .62)) ** 2).sum(1) * 1.1) * smoothstep(2.95, 2.5, z) * (T := (kind == HEAD) | (kind == BODY))
		sac = np.clip(sac * 1.1, 0, .95)
		rest = left * (1 - sac)
		W["Throat"] += left * sac
		W["Jaw"] += rest * j
		W["Head"] += rest * (head - j)
		W["Neck"] += rest * neck
		trunk = rest * (1 - head - neck)
		wh, wc = smoothstep(-.3, -1.7, y), smoothstep(-.2, .9, y)
		W["Hips"] += trunk * wh
		W["Chest"] += trunk * wc
		W["Spine"] += trunk * (1 - wh - wc)
		return W

	def uv_boost(self, c):
		return 1.7 if c[1] > 1.6 and c[2] > 2.3 else None

	# -- paint --
	@staticmethod
	def drum(P):
		return np.where(np.abs(P[:, 0]) > 1.1, np.hypot(P[:, 1] - DRUM[0], P[:, 2] - DRUM[1]), 9.0)

	def relief(self, P, N, T):
		"""Leathery: low soft grains on the back and flanks, smooth on the face."""
		skin = np.isin(T["kind"], [BODY, THIGH, SHANK]) * smoothstep(-.6, .2, N[:, 2])
		face = (T["kind"] == HEAD) * .35
		h = (skin + face) * (.05 * K.fbm(P, 3.0, 3, 52) + .022 * K.fbm(P, 9.0, 2, 51))
		return h * self.SCALE * (self.drum(P) > .6)

	def spots(self, Q, N, kind):
		"""Uneven leopard blotches well apart (no rings, no dots: clusters of those upset people) on the back and the legs: where they are and how big."""
		if not hasattr(self, "_spots"):
			rng = np.random.default_rng(9)
			top = np.nonzero((N[:, 2] > -.1) & np.isin(kind, [BODY, THIGH, SHANK]) & (Q[:, 1] < 1.2) & ((Q[:, 0] > .35) | (Q[:, 0] < .03)))[0]
			got = []
			for i in rng.permutation(top)[:4000]:
				if all(np.linalg.norm(Q[i] - g) > 1.3 for g in got):
					got.append(Q[i])
			self._spots = cKDTree(np.array(got)), rng.uniform(.3, .55, len(got))
		return self._spots

	COLOURS = {  # back dark, back light, back's warm patches, blotches, head, snout's top, lip, throat, belly, its mottling, legs, their bars, feet, eardrum, its ring
		"Green": ((74, 74, 34), (126, 122, 58), (138, 96, 50), (58, 54, 28), (92, 132, 46), (96, 104, 44), (134, 170, 62), (222, 184, 50), (232, 222, 178), (150, 142, 96), (116, 104, 62), (58, 48, 32), (132, 116, 74), (150, 136, 62), (70, 66, 30)),
		"Brown": ((98, 66, 36), (160, 112, 62), (176, 104, 50), (62, 44, 28), (132, 108, 66), (116, 92, 56), (168, 148, 92), (226, 200, 124), (234, 222, 186), (160, 130, 90), (146, 110, 68), (66, 46, 30), (150, 118, 76), (74, 44, 30), (46, 30, 22)),
		"Tree": ((58, 132, 34), (116, 190, 62), (88, 168, 58), (54, 124, 36), (96, 178, 50), (88, 166, 46), (150, 206, 84), (236, 226, 160), (242, 234, 196), (206, 200, 140), (88, 162, 52), (60, 124, 44), (232, 124, 40), (112, 176, 62), (58, 112, 34)),
		"Spotted": ((88, 104, 46), (142, 152, 78), (128, 138, 70), (70, 64, 36), (112, 128, 58), (112, 124, 60), (190, 190, 120), (232, 222, 170), (240, 234, 206), (190, 184, 140), (128, 138, 72), (54, 48, 28), (150, 148, 92), (146, 140, 80), (70, 68, 36)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		Q = np.stack([ax, y, z], 1)
		dark, light, warm, blot, head_c, snout, lip_c, throat, belly, mott, leg_c, bar_c, feet, drum_c, ring_c = (rgb(*c) for c in self.COLOURS[variant])
		wob, big, fine = K.fbm(P, .9, 3, 61), K.fbm(P, .4, 3, 62), K.fbm(P, 6, 3, 63)
		grain = np.clip(.5 + 1.2 * K.fbm(P, 9.0, 2, 51), 0, 1)
		# the back: dark olive to light, rusty patches, soft blotches
		col = mix(dark, light, np.clip(.45 + .7 * wob + .3 * big + .35 * fine + .15 * smoothstep(0, .9, nz), 0, 1))
		col = mix(col, warm, .6 * smoothstep(.0, .3, big + .3 * wob + .12 * smoothstep(1.0, -2.0, y)))
		if variant == "Spotted":
			c = self.spots(Q, N, kind)
			d, i = c[0].query(Q + .3 * np.stack([K.noise(P, 1.1, q) for q in (1, 2, 3)], 1))
			s = (c[1][i] - d) * .8
			col = mix(col, blot, .8 * smoothstep(-.05, .1, s + .12 * fine))
		elif variant != "Tree":
			s = K.fbm(P, 1.5, 3, 64)
			col = mix(col, blot, .62 * smoothstep(.1, .26, s) * (kind == BODY))
		# legs: brown with dark bars across
		def along(a, b):
			return seg_t(Q, np.array(a), np.array(b)) * np.linalg.norm(np.subtract(b, a))
		arm = (kind == BODY) * smoothstep(.95, .7, np.minimum.reduce([np.linalg.norm(Q - (np.array(a) + np.clip(seg_t(Q, np.array(a), np.array(b)), 0, 1)[:, None] * np.subtract(b, a)), axis=1) for a, b in ((SHOULDER, ELBOW), (ELBOW, WRIST))])) * smoothstep(1.9, 2.5, ax + .4 * (1.6 - z))
		hand = (kind == BODY) * (z < .75) * (ax > 1.35) * smoothstep(.5, 1.0, y)
		limb = np.maximum.reduce([np.isin(kind, [THIGH, SHANK, FOOT]).astype(float), arm, hand])
		s = np.select([kind == THIGH, kind == SHANK, kind == FOOT], [along(HIP, KNEE), along(KNEE, HEEL), along(HEEL, (3.75, .5, .1))], along(ELBOW, WRIST))
		a = mix(leg_c * .82, np.minimum(leg_c * 1.18, 1), np.clip(.5 + .8 * wob + .4 * fine, 0, 1))
		bars = smoothstep(.25, .6, np.sin(s * 5.6 + 1.6 * wob + 1.2 * big) + .9 * fine + .3 * wob) * smoothstep(-.35, .15, nz)
		a = mix(a, bar_c, bars * dict(Tree=.25, Spotted=.55).get(variant, .8))
		a = mix(a, belly * .96, .8 * smoothstep(-.35, -.8, nz))
		col = mix(col, a, limb)
		toes = np.maximum((kind == FOOT) * smoothstep(-2.6, -1.4, y), hand * smoothstep(1.2, 1.9, y))
		col = mix(col, mix(feet * .85, np.minimum(feet * 1.12, 1), np.clip(.5 + wob + .4 * fine, 0, 1)), .85 * toes)
		# underside: pale with soft grey-brown mottling, yellow under the chin
		edge = np.interp(y, [-3.5, -1, 1, 2.2], [1.25, 1.5, 1.9, 2.5]) + .45 * wob
		under = np.maximum(smoothstep(.35, -.3, z - edge), smoothstep(-.35, -.7, nz)) * (1 - limb) * smoothstep(2.0, 1.4, y)
		lipz = np.interp(y, *LIP.T)
		chin = (1 - limb) * smoothstep(.0, -.3, z - lipz + .22 + .55 * smoothstep(2.4, .8, y) + .25 * wob) * smoothstep(.3, 1.3, y)
		pale = mix(belly, mott, .55 * smoothstep(.08, .3, K.fbm(P, 2.2, 3, 65)))
		pale = mix(pale, throat, np.clip(smoothstep(.6, 2.4, y) * (.85 + .4 * wob), 0, 1))
		# the face: green below the eye, browner on top, a light upper lip, a dark line behind the eye round the eardrum
		f = mix(head_c * .85, np.minimum(head_c * 1.15, 1), np.clip(.5 + .8 * wob + .4 * fine, 0, 1))
		f = mix(f, snout, .8 * smoothstep(3.9, 4.35, z + .25 * wob + .12 * (y - 3)))
		f = mix(f, lip_c, .8 * smoothstep(.75, .25, z - lipz + .2 * wob) * smoothstep(1.2, 2.2, y))
		hd = smoothstep(1.3, 2.3, y + .5 * (4.0 - z) * (z < 4) + .3 * wob) * np.isin(kind, [HEAD, BODY]) * (1 - limb)
		col = mix(col, f, hd)
		col = mix(col, pale, np.maximum(under, chin))
		d = self.drum(P) + .03 * wob
		ear = mix(drum_c, drum_c * .8, smoothstep(.1, .45, d + .1 * fine))
		ear = mix(ear, np.minimum(drum_c * 1.35 + .04, 1), .8 * smoothstep(.2, .08, d))
		col = mix(col, ear, smoothstep(.58, .53, d))
		col = mix(col, ring_c, .75 * smoothstep(.12, .03, np.abs(d - .57)))
		col = col * (.9 + .16 * grain)[:, None]
		col = self.shade(T, col, dark * .5, .5)
		eye = np.linalg.norm(Q - self.unwarp(self.eyes[1].c), axis=1) / self.unwarp(self.eyes[1].r)
		col = mix(col, lip_c, .55 * smoothstep(1.5, 1.3, eye) * smoothstep(1.14, 1.22, eye))
		col = mix(col, dark * .4, .8 * smoothstep(1.18, 1.06, eye))
		col = mix(col, dark * .25, .9 * smoothstep(1.3, .8, np.linalg.norm((Q - (.5, 5.02, 4.07)) / (.08, .14, .08), axis=1)))
		col = mix(col, dark * .35, .7 * smoothstep(.05, .015, np.abs(z - lipz)) * (kind == HEAD) * smoothstep(1.8, 2.1, y))
		wet = mix(rgb(150, 74, 74), rgb(206, 138, 126), np.clip(.5 + .6 * wob + .3 * fine, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		return mix(col, rgb(214, 118, 116) * (.92 + .2 * fine)[:, None], (kind == TONGUE).astype(float))

	# -- motion: frog.py's --
	def pole(self, leg, u):
		"""Which way the knee points: as at rest, but out to the side once the foot is ahead of the hip."""
		if leg.fb == "F":
			return leg.pole0
		w = smoothstep(-.3, .5, np.array(u.y)).item()
		return leg.pole0 * (1 - w) + Vector((SIDES[leg.key[1]] * .95, .1, .3)) * w

	def motion(self, clip, t):
		return Old.body(self, None, clip, t)

	body_idle, body_hop, body_graze, body_startle, body_struggle, body_exhausted = Old.body_idle, Old.body_hop, Old.body_graze, Old.body_startle, Old.body_struggle, Old.body_exhausted
	throat, air, planted_shift, extra_checks = staticmethod(Old.throat), Old.air, Old.planted_shift, Old.extra_checks


if __name__ == "__main__":
	R.run(Bullfrog())
