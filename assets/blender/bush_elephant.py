"""Farmerville elephant generator (Blender 5.x, run as a Python module): an African bush elephant.

    python assets/blender/bush_elephant.py --look side,three,head,Run:3   # pictures in /tmp/finish/Elephant (rough_animal.py)
    python assets/blender/bush_elephant.py                                # textures, models, clips and checks

Follows assets/blender/ANIMAL_SPEC.md. The shape is `elephant()` in rough_shapes.py, sculpted after the photos Alex picked; rough_hoofed.py
gives it bones and steps, and the way the body, the ears and the trunk move comes from the older elephant.py.

Variants: Grey, Brown, White, Red.
Ground speeds: Walk 2.7, Run 10.87, Flee 17.16 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough_animal as R  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from elephant import Elephant as Old  # noqa: E402
from mathutils import Matrix  # noqa: E402
from rabbit import SIDES, Rx, Ry, V, mix, pulse, rgb, smoothstep, spline  # noqa: E402
from rough_hoofed import Hoofed, Steps  # noqa: E402

TAU = 2 * math.pi
BODY, HEAD, TONGUE, TOOTH, HORN, FLAP, HAIR = (R.KINDS.index(k) for k in ("body", "head", "tongue", "tooth", "horn", "flap", "hair"))
EYE = (1.4, 6.6, 7.48)
# the middle of the trunk from the face down, and how thick it is there
TRUNK = np.array([(0, 7.0, 7.3), (0, 7.75, 6.2), (0, 8.2, 5.1), (0, 8.35, 4.0), (0, 8.3, 2.6), (0, 8.42, 1.35), (0, 8.8, .66), (0, 9.35, .56), (0, 9.8, .56)])
THICK = np.array([1.33, 1.12, .84, .62, .48, .37, .3, .26, .26])
ALONG = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(TRUNK, axis=0), axis=1))])
JOINTS = (1.2, 2.9, 4.6, 6.2, ALONG[-1])      # where Trunk1 to Trunk4 begin and end


def on_trunk(s):
	return tuple(float(np.interp(s, ALONG, TRUNK[:, i])) for i in range(3))


class OldBody(Old):
	def __init__(self):
		pass


class Gait(Steps):
	"""Steps, with a trunk that never dips into the ground: it bows to fit."""

	def pose(self, clip, f):
		basis = super().pose(clip, f)
		sp = self.sp
		if not hasattr(self, "trunk"):
			s = np.linspace(JOINTS[0], ALONG[-1], 60)
			self.trunk = np.array([on_trunk(q) for q in s]) * sp.SCALE
			self.thick = np.interp(s, ALONG, THICK) * sp.SCALE
			self.share = sp.trunk_shares(s)

		def gap(b):
			P = self.rig.fk(b)
			z = np.zeros(len(self.trunk))
			for n, w in self.share.items():
				M = np.array(P[n] @ self.rig.rest[n].inverted())
				z += w * (self.trunk @ M[2, :3] + M[2, 3])
			return float((z - self.thick).min())

		def turned(a):
			out = dict(basis)
			for n, q in (("Trunk1", a), ("Trunk2", -1.6 * a), ("Trunk3", .6 * a)):
				out[n] = basis[n] @ self.rig.basis_from_axes(n, Rx(q))
			return out
		if gap(basis) < .05:
			lo, hi = 0., 55.
			for _ in range(16):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if gap(turned(mid)) < .05 else (lo, mid)
			basis = turned(hi)
		return basis


class Elephant(Hoofed):
	SPECIES = "Elephant"
	VARIANTS = ["Grey", "Brown", "White", "Red"]
	GAZE = (.94, .33, 0.0)
	SIDE_Y = 2.2
	HEAD_Y = 5.0
	TRIS_RANGE = (8000, 26000)
	SIZE_RANGE = ((6, 12), (14, 20), (10, 12.5))
	LEGS = {
		"F": dict(top=(1.25, 2.75, 7.0), knee=(1.35, 2.95, 3.4), ankle=(1.35, 2.75, 1.1), toe=(1.35, 3.8, .1), top_z=(4.6, 7.4), wide=(1.35, 2.3)),
		"B": dict(top=(1.2, -3.3, 6.9), knee=(1.3, -3.75, 3.7), ankle=(1.3, -4.4, 1.2), toe=(1.3, -3.2, .1), top_z=(4.6, 8.0), wide=(1.4, 2.6)),
	}
	LOW = -.7      # the belly hangs as low as the knees: only what is well below it is surely leg
	TRUNK = (0, -4.0, 7.3), (0, -1.5, 7.5), (0, 1.0, 7.7)
	NECKS = (0, 3.6, 8.0), (0, 5.3, 8.2), (0, 7.6, 7.6)
	NECK_SOFT, BACK_SOFT = (1.5, .9), 2.2
	TAIL = (0, -4.95, 7.2), (0, -5.5, 6.2), (0, -5.6, 4.6), (0, -5.55, 2.4)
	TAIL_WIDE = (.5, .8)
	EAR = None
	CONTACT = {"F": (-.8, .95), "B": (-.8, .95)}
	MAXANG = {"F": 30, "B": 34}
	GLIDE, TOE_OFF, STEP_LIFT, CURL = .8, 12, .8, .35
	LIFT_EARLY, REACH_OUT = .7, (.95, .45)
	SHIFT_MAX = .3
	CLIPS = {"Idle": 72, "Walk": 56, "Run": 20, "Graze": 120, "Startle": 36, "Flee": 16, "Struggle": 30, "Exhausted": 72}
	GAITS = {      # a fast walk at any speed: one foot is always down
		"Walk": dict(v=2.7, phase={"BL": 0.0, "FL": .22, "BR": .5, "FR": .72}, duty={"F": .72, "B": .72}, center={"F": .1, "B": .1}, lift={"F": .6, "B": .4}, flex={"F": 45, "B": 24}),
		"Run": dict(v=10.87, phase={"BL": 0.0, "FL": .22, "BR": .5, "FR": .72}, duty={"F": .5, "B": .5}, center={"F": .1, "B": 0.}, lift={"F": .9, "B": .65}, flex={"F": 55, "B": 34}),
		"Flee": dict(v=17.16, phase={"BL": 0.0, "FL": .2, "BR": .5, "FR": .7}, duty={"F": .42, "B": .42}, center={"F": .1, "B": 0.}, lift={"F": 1.1, "B": .85}, flex={"F": 60, "B": 40}),
	}
	STEADY = 1, 1, 1
	HOP = (8, 14, 24)
	VIEW = dict(size=19, mid=5.6, gap=2.4, eye_at=(0, 7.2, 8.2), eye_size=6, action=dict(Startle=(4, 9, 14, 19, 26), Struggle=(3, 8, 13, 18, 25), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 4.9, 8.6), axis=(0, .99, .1), reach=3.2)
	LOOK = {
		"Grey": dict(iris=(132, 84, 42), pupil=(15, 11, 10), white=(92, 74, 64), iris_r=.84, pupil_r=.42),
		"Brown": dict(iris=(138, 84, 38), pupil=(15, 11, 10), white=(92, 68, 54), iris_r=.84, pupil_r=.42),
		"White": dict(iris=(146, 98, 52), pupil=(18, 13, 11), white=(150, 116, 104), iris_r=.84, pupil_r=.42),
		"Red": dict(iris=(140, 84, 38), pupil=(15, 11, 10), white=(100, 66, 50), iris_r=.84, pupil_r=.42),
	}
	LID = {"Grey": (134, 122, 112), "Brown": (132, 104, 82), "White": (206, 186, 174), "Red": (160, 104, 76)}
	LID_LIP_K = False
	SQUINT_COVER = (.45, .3, 12.0)
	BONE_ORDER = Hoofed.bone_names() + ["EarL2", "EarR2", "Trunk1", "Trunk2", "Trunk3", "Trunk4"]

	# -- bones --
	def bones(self):
		B = super().bones()
		for s, sx in SIDES.items():
			p = [(sx * (1.2 + u), 5.1 - .66 * u - .05 * u * u, z) for u, z in ((0, 7.8), (1.9, 7.7), (3.7, 7.6))]
			B["Ear" + s], B[f"Ear{s}2"] = (p[0], p[1], "Head"), (p[1], p[2], "Ear" + s)
		for i in range(4):
			B[f"Trunk{i + 1}"] = (on_trunk(JOINTS[i]), on_trunk(JOINTS[i + 1]), f"Trunk{i}" if i else "Head")
		return B

	@staticmethod
	def trunk_shares(s):
		"""Which of the trunk's bones moves what, by the way down from the face."""
		at = [smoothstep(j - h, j + h, s) for j, h in zip(JOINTS[:4], (.95, .8, .75, .65))]
		return {"Head": 1 - at[0], "Trunk1": at[0] * (1 - at[1]), "Trunk2": at[0] * at[1] * (1 - at[2]), "Trunk3": at[0] * at[1] * at[2] * (1 - at[3]), "Trunk4": at[0] * at[1] * at[2] * at[3]}

	@staticmethod
	def along(P):
		"""How far down the trunk each point is, and how far from its middle, in its thickness."""
		best, s, k = np.full(len(P), 1e9), np.zeros(len(P)), np.ones(len(P))
		for i in range(len(TRUNK) - 1):
			a, d = TRUNK[i], TRUNK[i + 1] - TRUNK[i]
			t = np.clip((P - a) @ d / (d @ d), 0, 1)
			r = np.linalg.norm(P - a - t[:, None] * d, axis=1)
			m = r < best
			best = np.where(m, r, best)
			s = np.where(m, ALONG[i] + t * (ALONG[i + 1] - ALONG[i]), s)
			k = np.where(m, THICK[i] + t * (THICK[i + 1] - THICK[i]), k)
		return s, best / k

	def weights(self, P, kind, jaw):
		W = super().weights(P, kind, jaw)
		x, y, z = P.T
		ax = np.abs(x)
		flap = kind == FLAP
		u = ax - 1.18
		for s, sx in SIDES.items():
			m = flap & (x * sx > 0)
			a, b = smoothstep(.0, .9, u), smoothstep(1.3, 2.6, u)
			for n in W:
				W[n] = np.where(m, 0., W[n])
			W["Head"] += m * (1 - a)
			W["Ear" + s] += m * a * (1 - b)
			W[f"Ear{s}2"] += m * a * b
		t = np.array(self.TAIL, float)      # the tail hangs so close behind the legs that they would take it along
		at = np.stack([np.linalg.norm(P - a - np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a), axis=1) for a, b in zip(t, t[1:])], 1)
		tail = np.where((kind == HAIR) & (y < -4), 1., smoothstep(.55, .32, at.min(1)) * smoothstep(-4.8, -5.3, y) * (y < -4.8))
		q = np.exp(-(at - at.min(1, keepdims=True)) / .12)
		q /= q.sum(1, keepdims=True)
		for n in W:
			W[n] = W[n] * (1 - tail)
		for i in range(3):
			W[f"Tail{i + 1}"] += tail * q[:, i]
		s, r = self.along(P)
		skin = ~flap & ~np.isin(kind, [HORN, TONGUE, TOOTH, HAIR]) & (y > 6.3) & (jaw < .05)
		w = skin * smoothstep(1.45, 1.15, r) * np.where(z > 4.7, smoothstep(1.02, .66, ax), 1.)      # not the sheaths of the tusks
		for n, q in self.trunk_shares(s).items():
			if n != "Head":
				for b in W:
					W[b] = W[b] if b.startswith("Trunk") else W[b]
				W[n] += w * q
		moved = sum(W[f"Trunk{i}"] for i in range(1, 5))
		for b in W:
			if not b.startswith("Trunk"):
				W[b] = W[b] * (1 - moved)
		return W

	def uv_boost(self, c):
		return 1.5 if c[1] > 5.6 and c[2] > 5 else None

	# -- motion --
	def animator(self, arm):
		return Gait(self, R.kit.Rig(self, arm))

	def motion(self, clip, t):
		k = 1.3
		b = {n: (R_ if R_ is not None else Rx(0), None if d is None else d * k) for n, (R_, d) in Old.body(self.old(), clip, t, t * self.CLIPS.get(clip, 1)).items()}
		if clip == "Walk":      # the body of a walking animal (rough_hoofed.py), with this one's own ears and trunk
			b = {**b, **{n: m for n, m in self.walk(t).items() if not n.startswith(("Ear", "Tail"))}}
		return b

	WALK = dict(Hoofed.WALK, rise=.05, nod=2.2, sway=.8, low=-.14, neck=-1., tail=0.)

	def old(self):
		if not hasattr(self, "_old"):
			self._old = OldBody()
			self._old.CLIPS = self.CLIPS
		return self._old

	def air(self, clip, f, key):
		front = key[0] == "F"
		if clip == "Startle":
			if not front:
				return 0., 0., -1., 0.
			tuck = spline(f, [(0, 0), (8, 0), (13, .45), (19, .45), (24, 0), (36, 0)]) if key == "FL" else 0.
			return 0., .1, tuck, -12 - 30 * tuck
		if not front:
			return 0., 0., -1., 0.
		up = pulse(f / self.CLIPS[clip], .25 if key == "FL" else .75, .2)
		return 0., .2 * up, 1.3 * up - .6 * (1 - up), -26 * up

	# -- paint --
	@staticmethod
	def folds(P):
		"""The skin's wrinkles, 0 to 1: a soft net on the body, level ones round the legs."""
		x, y, z = P.T
		leg = smoothstep(5.2, 3.6, z) * (y < 6)
		bend, bow = 2.6 * K.fbm(P, .42, 3, 31), 2.4 * K.fbm(P, .5, 3, 33)      # no two creases run alike
		some = lambda seed, f=.55: smoothstep(-.3, .5, K.fbm(P, f, 2, seed))      # deep here, nearly gone there
		line = lambda p: np.abs(np.sin(p)) ** 1.0
		crease = lambda p: smoothstep(.34, .0, line(p))
		hang = np.maximum(crease(3.1 * y + .8 * z + bend) * some(41), .8 * crease(2.9 * z - .9 * y + .4 * x + bow) * some(43))
		ring = np.maximum(crease(4.3 * z + .5 * y + bow) * (.25 + .75 * some(45)), .7 * crease(7.1 * z - .6 * y + bend) * some(47, .8))
		return .8 * hang * (1 - leg) + .8 * ring * leg * smoothstep(.6, 1.2, z)

	@staticmethod
	def ear_folds(P):
		"""The ear's broad folds (-1 to 1) and the veins that stand up on it, fanning out from the joint as rough_shapes.py sculpts them."""
		u, v = np.abs(P[:, 0]) - 1.18, P[:, 2]
		a, r = np.arctan2(v - 8.3, u + .5), np.hypot(v - 8.3, u + .5)
		low = smoothstep(8.9, 7.4, v)
		fan = np.sin(a * 10 + .9 * np.sin(r * 1.7) + .6 * np.sin(a * 5)) * smoothstep(1.2, 3.2, r) * (.5 + .5 * low)
		one, two = 1 - np.abs(np.sin(a * 4.5 + .35 * np.sin(r * 2.6) + .5)), 1 - np.abs(np.sin(a * 9 - .5 * np.sin(r * 3.1)))
		return fan, .06 * one ** 6 * smoothstep(.8, 1.4, r) * smoothstep(4.8, 3.4, r) + .035 * two ** 7 * smoothstep(1.8, 2.4, r)

	def relief(self, P, N, T):
		x, y, z = P.T
		soft = np.isin(T["kind"], [BODY, HEAD, FLAP]) * (1 - T["inner"])
		body = soft * (y < 5.2) * (T["kind"] != FLAP)
		flap = (T["kind"] == FLAP) * (1 - T["inner"])
		fan, vein = self.ear_folds(P)
		ear = flap * (.07 * fan * np.where(N[:, 1] > -.1, 1, -1) + vein)      # a fold towards the front is a dent from behind
		ax = np.abs(x)
		ring = 1 - np.abs(np.sin(z * 11 + .9 * np.sin(x * 2.5 + z) + .5 * np.sin(x * 7)))      # as rough_shapes.py cuts them, too fine for the mesh
		trunk = np.maximum(smoothstep(7.4, 8.0, y + .45 * (z - 6)), smoothstep(5.4, 4.9, z)) * smoothstep(8.0, 7.2, z) * smoothstep(.7, 1.2, z)
		brow = 1 - np.abs(np.sin(z * 6 + .8 * np.cos(x * 2) + .4 * np.sin(x * 9)))
		cheek = 1 - np.abs(np.sin((y * 1.2 + ax) * 6 + 1.5 * np.sin(z * 2.2)))
		cross = 1 - np.abs(np.sin(z * 7 - y * 2 + np.sin(y * 5)))
		side = smoothstep(.7, 1.0, ax) * smoothstep(7.7, 7.2, y) * smoothstep(5.2, 5.7, z) * smoothstep(9.0, 8.3, z)
		face = soft * (y > 5.2) * (T["kind"] != FLAP) * (np.linalg.norm(np.stack([ax, y, z], 1) - EYE, axis=1) > .3)
		lines = .016 * ring ** 3 * trunk + .014 * brow ** 4 * smoothstep(6.9, 7.3, y) * smoothstep(7.2, 7.9, z) * smoothstep(9.5, 9.0, z) + side * (.028 * cheek ** 4 + .017 * cross ** 4)
		return self.SCALE * (ear - lines * face - .03 * self.folds(P) * body + .014 * soft * K.fbm(P, (1.6, 1.4, 2.2), 3, 71))

	COLOURS = {  # back, flank, deep folds, bare pink skin, dust, how much dust, nails, tuft, tusk
		"Grey": ((112, 103, 96), (136, 126, 117), (78, 70, 66), (168, 134, 122), (150, 134, 114), .35, (196, 184, 164), (44, 38, 36), (240, 230, 204)),
		"Brown": ((116, 90, 70), (142, 112, 88), (74, 54, 42), (176, 130, 108), (164, 130, 96), .5, (192, 170, 138), (48, 34, 28), (236, 222, 190)),
		"White": ((206, 190, 178), (222, 206, 194), (164, 136, 124), (228, 172, 160), (224, 206, 184), .3, (238, 226, 208), (176, 144, 118), (246, 238, 216)),
		"Red": ((146, 90, 62), (160, 106, 78), (92, 54, 38), (184, 124, 100), (172, 100, 66), .6, (190, 148, 116), (62, 38, 30), (236, 216, 180)),
	}

	def paint(self, P, N, T, variant):
		x, y, z = P.T
		ax, nz, kind = np.abs(x), N[:, 2], T["kind"]
		back, flank, deep, bare, dust, much, nail, tuft, tusk = (c if isinstance(c, float) else rgb(*c) for c in self.COLOURS[variant])
		big, wob = K.fbm(P, .12, 2, 92), K.fbm(P, .3, 2, 91)
		flap = kind == FLAP
		s, r = self.along(P)
		trunk = smoothstep(.9, 1.8, s) * (r < 1.35) * (y > 6.3) * ~flap
		col = mix(flank, back, smoothstep(-.4, .8, nz + .25 * big) * smoothstep(4.0, 8.5, z + .5 * wob))
		col = mix(col, flank * .84, .6 * smoothstep(5.6, 4.0, z) * smoothstep(.1, -.8, nz))      # the belly in its own shade
		col = mix(col, flank * .88, .5 * smoothstep(3.0, .6, z))
		col = mix(col, dust, much * smoothstep(5.0, 9.5, z + .9 * big) * smoothstep(-.3, .9, nz))      # earth thrown over the back and head
		col = mix(col, dust, .5 * much * smoothstep(1.6, .3, z + .3 * wob))
		col = mix(col, deep, .24 * self.folds(P) * (y < 5.2) * ~flap)
		# ears: warmer and thinner in front, a darker frayed edge, their veins as sculpted
		u = ax - 1.18
		rim = smoothstep(2.9, 3.9, np.hypot(u - .4, z - 8.0) + .1 * wob)
		col = mix(col, bare, flap * (.22 if variant != "White" else .4) * smoothstep(0., .5, N[:, 1]))
		col = mix(col, deep, flap * .32 * rim)
		fan, vein = self.ear_folds(P)
		col = mix(col, deep, flap * .3 * smoothstep(.1, -.9, fan * np.where(N[:, 1] > -.1, 1, -1)))
		col = mix(col, bare, flap * .3 * np.clip(vein / .06, 0, 1))
		col = mix(col, bare, .45 * trunk * smoothstep(ALONG[-1] - 1.1, ALONG[-1] - .3, s))
		Q = np.stack([ax, y, z], 1)
		e = np.linalg.norm(Q - EYE, axis=1)
		col = mix(col, deep, .5 * smoothstep(.62, .24, e))
		col = self.shade(T, col, deep, .62)
		hole = np.linalg.norm((Q - (.09, 9.62, .56)) / (.07, .22, .11), axis=1)
		col = mix(col, deep * .4, smoothstep(1.2, .8, hole))
		nails = (kind == HORN) & (z < .9) & (y < 6)
		col = np.where(nails[:, None], nail * (.9 + .12 * smoothstep(.05, .4, z))[:, None], col)
		t = smoothstep(8.3, 7.3, y + .15 * wob)      # ivory, stained towards the root
		ivory = mix(np.tile(tusk, (len(P), 1)), tusk * (.74, .62, .46), .7 * t) * (1 + .05 * K.noise(P * (6, 1, 6), 1., 5))[:, None]
		col = np.where(((kind == HORN) & ~nails)[:, None], ivory, col)
		col = mix(col, tuft, np.maximum(kind == HAIR, smoothstep(4.0, 3.5, z) * (y < -5.25) * (ax < .4)).astype(float))
		wet = mix(rgb(146, 84, 78), rgb(200, 130, 120), np.clip(.5 + .6 * wob, 0, 1))
		col = mix(col, wet, smoothstep(.3, .7, T["inner"]))
		col = mix(col, np.tile(rgb(224, 210, 180), (len(P), 1)), (kind == TOOTH).astype(float))
		return mix(col, rgb(206, 128, 122) * (.97 + .1 * wob)[:, None], (kind == TONGUE).astype(float))


if __name__ == "__main__":
	R.run(Elephant())
