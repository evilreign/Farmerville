"""What the hoofed animals made from an approved rough shape share (rough_animal.py): a skeleton and its weights from a handful of
measured points, feet that stay planted, and the body movements of the species' older generator (`OLD`).

A species sets, in the units of its rough shape (the right side, x > 0):
    LEGS    {"F"/"B": dict(top, knee, ankle, toe, top_z=(all leg, all body), wide=(all leg, all body))}; knee is the joint that
            shows halfway down: the knee in front, the hock behind
    TRUNK   y of the hips' back end, of the two joints of the back, and the chest's front end, with their heights
    NECKS   the joints from the chest to the head, then the end of the head;   TAIL  its joints;   EAR  root and tip
"""

from __future__ import annotations

import math

import rough_animal as R
import lagoon_kit as L
import numpy as np
from rabbit import SIDES, seg_t, smoothstep, spline  # noqa: F401

TAU = 2 * math.pi


class Hoofed(R.RoughQuad):
	TRIS_RANGE = (8000, 24000)
	SHIFT_MAX, AIR_BLEND, CLEAR, MAX_SLIP = .12, .1, .02, .05
	EAR_IN = .25  # share of the ear's length from its root over which it turns into head
	TAIL_WIDE = (1.0, 1.4)
	SCRABBLE = {"FL": 0.0, "BR": .25, "FR": .5, "BL": .75}

	@classmethod
	def bone_names(cls, necks=1, tails=3):
		neck = ["Neck", "Neck2", "Neck3"][:necks]
		return ["Root", "Hips", "Spine", "Chest", *neck, "Head", "Jaw", "EarL", "EarR"] + L.Quad.LEG_BONES + [f"Tail{i + 1}" for i in range(tails)]

	def bones(self):
		T, n, t = self.TRUNK, self.NECKS, self.TAIL
		B = {"Root": ((0, 0, 0), (0, 2.0, 0), None), "Hips": (T[0], T[1], "Root"), "Spine": (T[1], T[2], "Hips"), "Chest": (T[2], n[0], "Spine")}
		last = "Chest"
		for i in range(len(n) - 2):
			name = "Neck" + ("" if i == 0 else str(i + 1))
			B[name] = (n[i], n[i + 1], last)
			last = name
		B["Head"] = (n[-2], n[-1], last)
		h = tuple(self.rough.jaw.hinge)
		B["Jaw"] = (h, (0, h[1] + .7 * (n[-1][1] - h[1]), h[2] - .1), "Head")
		last = "Hips"
		for i in range(len(t) - 1):
			B[f"Tail{i + 1}"] = (t[i], t[i + 1], last)
			last = f"Tail{i + 1}"
		for s, sx in SIDES.items():
			side = lambda p: (sx * p[0], p[1], p[2])
			B["Ear" + s] = (side(self.EAR[0]), side(self.EAR[1]), "Head")
			for fb, g in self.LEGS.items():
				k = f"Leg{fb}{s}_"
				B[k + "Upper"] = (side(g["top"]), side(g["knee"]), "Chest" if fb == "F" else "Hips")
				B[k + "Lower"] = (side(g["knee"]), side(g["ankle"]), k + "Upper")
				B[k + "Hoof"] = (side(g["ankle"]), side(g["toe"]), k + "Lower")
		return B

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		K_ = R.KINDS.index
		near = lambda a, b: np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1)
		vec = lambda p, sx=1: np.array((sx * p[0], p[1], p[2]), float)
		mouth = np.isin(kind, [K_("tongue"), K_("tooth")])
		hoof = kind == K_("hoof")
		left = np.ones(len(P))
		mid = .5 * (self.LEGS["F"]["top"][1] + self.LEGS["B"]["top"][1])
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				top, kn, an, toe = (vec(g[k], sx) for k in ("top", "knee", "ankle", "toe"))
				d = np.minimum.reduce([near(top, kn), near(kn, an), near(an, toe)])
				mine = (x * sx > 0) & ((y > mid) == (fb == "F")) & (kind != K_("head"))
				lo, hi = g["top_z"]
				on = smoothstep(hi, lo, z) * smoothstep(g["wide"][1], g["wide"][0], d) * smoothstep(.15, .7, np.abs(x))
				on = np.where(z < g["knee"][2] + .6, 1.0, on) * mine
				on = np.where(hoof & mine, 1.0, on)
				u = (kn[2] - z) / (kn[2] - an[2])      # down the cannon
				r = .5 * g.get("soft", .5) / (kn[2] - an[2])
				foot = np.where(hoof, 1.0, smoothstep(1 - r, 1 + r, u))
				low = smoothstep(-r, r, u) * (1 - foot)
				k = f"Leg{fb}{s}_"
				W[k + "Hoof"] += on * foot
				W[k + "Lower"] += on * low
				W[k + "Upper"] += on * (1 - foot - low)
				left = left - on
		left = np.maximum(left, 0)
		for s, sx in SIDES.items():
			a, b = vec(self.EAR[0], sx), vec(self.EAR[1], sx)
			t = seg_t(P, a, b)
			ear = smoothstep(-self.EAR_IN * .4, self.EAR_IN, t) * (x * sx > 0) * (near(a, b) < self.EAR[2]) * left
			W["Ear" + s] += ear
			left = left - ear
		n = [vec(p) for p in self.NECKS[:-1]]
		names = ["Chest"] + [b for b in self.BONE_ORDER if b.startswith("Neck")] + ["Head"]
		rest, share = left.copy(), {}
		for i in range(len(n) - 1, -1, -1):      # from the head back: how far past each joint
			a = n[i - 1] if i else vec(self.TRUNK[2])
			b = n[i + 1] if i + 1 < len(n) else vec(self.NECKS[-1])
			axis = (b - a) / np.linalg.norm(b - a)
			h = self.NECK_SOFT[i]
			past = smoothstep(-h, h, (P - n[i]) @ axis)
			if i == len(n) - 1:
				past = np.where(mouth | (kind == K_("nose")), 1.0, past)
			share[names[i + 1]] = rest * past
			rest = rest * (1 - past)
		j = np.clip(jaw, 0, 1)
		for b, w in share.items():
			if b == "Head":
				W["Jaw"] += w * j
				w = w * (1 - j)
			W[b] += w
		t = [vec(p) for p in self.TAIL]
		tail = smoothstep(self.TAIL_WIDE[1], self.TAIL_WIDE[0], np.minimum.reduce([near(a, b) for a, b in zip(t, t[1:])])) * smoothstep(t[0][1] + .1, t[0][1] - .5, y) * rest
		at = np.stack([near(a, b) for a, b in zip(t, t[1:])], 1)
		w = np.exp(-(at - at.min(1, keepdims=True)) / .12)
		w /= w.sum(1, keepdims=True)
		for i in range(len(t) - 1):
			W[f"Tail{i + 1}"] += tail * w[:, i]
		rest = rest - tail
		T, h = self.TRUNK, self.BACK_SOFT
		wh, wc = smoothstep(T[1][1] + h, T[1][1] - h, y), smoothstep(T[2][1] - h, T[2][1] + h, y)
		W["Hips"] += rest * wh
		W["Chest"] += rest * wc
		W["Spine"] += rest * (1 - wh - wc)
		return W

	# -- motion --
	@staticmethod
	def pulse(t, c, w):
		d = (t - c + .5) % 1 - .5
		return 0. if abs(d) >= w else .5 * (1 + math.cos(math.pi * d / w))

	def motion(self, clip, t):
		return self.OLD.Animator.body(self, clip, t)

	def body_flee(self, b, t):
		return self.OLD.Animator.body_flee(b, t)

	def body_startle(self, b, f):
		return self.OLD.Animator.body_startle(b, f)

	def body_struggle(self, b, f):
		return self.OLD.Animator.body_struggle(b, f)

	def body_exhausted(self, b, t):
		return self.OLD.Animator.body_exhausted(self, b, t)

	HOP = (8, 12, 17)  # frames of the startled hop: off the ground, highest, down

	def air(self, clip, f, key):
		fb, sx = key[0], SIDES[key[1]]
		if clip == "Startle":
			h = spline(f, [(0, 0), (self.HOP[0], 0), (self.HOP[1], 1), (self.HOP[2], 0), (self.CLIPS[clip], 0)])
			return 0., (.12 if fb == "F" else -.1) * h, .1 * h, (-35 if fb == "F" else 30) * h
		u = (2 * f / self.CLIPS[clip] - self.SCRABBLE[key]) % 1
		if u > .5:
			return 0., 0., 0., 0.
		s = math.sin(math.pi * u / .5)
		return sx * .06 * s, (.24 if fb == "F" else -.2) * math.sin(TAU * u / .5) * s, .26 * s, (-40 if fb == "F" else 32) * s
