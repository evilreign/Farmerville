"""What the hoofed animals made from an approved rough shape share (rough_animal.py): a skeleton and its weights from a handful of
measured points, feet that stay planted, and the body movements of the species' older generator (`OLD`).

A species sets, in the units of its rough shape (the right side, x > 0):
    LEGS    {"F"/"B": dict(top, knee, ankle, toe, top_z=(all leg, all body), wide=(all leg, all body))}; knee is the joint that
            shows halfway down: the knee in front, the hock behind
    TRUNK   y of the hips' back end, of the two joints of the back, and the chest's front end, with their heights
    NECKS   the joints from the chest to the head, then the end of the head;   TAIL  its joints;   EAR  root and tip, or None
"""

from __future__ import annotations

import math

import rough_animal as R
import lagoon_kit as L
import numpy as np
from mathutils import Matrix
from rabbit import SIDES, V, seg_t, smoothstep, spline  # noqa: F401

TAU = 2 * math.pi


class Hoofed(R.RoughQuad):
	TRIS_RANGE = (8000, 24000)
	SHIFT_MAX, AIR_BLEND, CLEAR, MAX_SLIP = .12, .1, .02, .05
	EAR_IN = .25  # share of the ear's length from its root over which it turns into head
	TAIL_WIDE = (1.0, 1.4)
	LEG_X = .15, .7  # from the middle of the body outwards: where the legs begin, and where all is leg
	BREAST = 0
	LOW = .6  # all leg below this much over the knee; less for a belly that hangs lower
	SCRABBLE = {"FL": 0.0, "BR": .25, "FR": .5, "BL": .75}

	@classmethod
	def bone_names(cls, necks=1, tails=3):
		neck = ["Neck", "Neck2", "Neck3"][:necks]
		return ["Root", "Hips", "Spine", "Chest", *neck, "Head", "Jaw", "EarL", "EarR", "HamL", "HamR"] + L.Quad.LEG_BONES + [f"Tail{i + 1}" for i in range(tails)]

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
			if self.EAR:
				B["Ear" + s] = (side(self.EAR[0]), side(self.EAR[1]), "Head")
			for fb, g in self.LEGS.items():
				k = f"Leg{fb}{s}_"
				B[k + "Upper"] = (side(g["top"]), side(g["knee"]), "Chest" if fb == "F" else "Hips")
				if fb == "B":      # turns half as far as the thigh: the skin of the rump goes with it and stays round
					B["Ham" + s] = B[k + "Upper"]
				B[k + "Lower"] = (side(g["knee"]), side(g["ankle"]), k + "Upper")
				B[k + "Hoof"] = (side(g["ankle"]), side(g["toe"]), k + "Lower")
		return B

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		K_ = R.KINDS.index
		near = lambda a, b, P=P: np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1)
		vec = lambda p, sx=1: np.array((sx * p[0], p[1], p[2]), float)
		mouth = np.isin(kind, [K_("tongue"), K_("tooth")])
		hoof = kind == K_("hoof")
		left = np.ones(len(P))
		mid = .5 * (self.LEGS["F"]["top"][1] + self.LEGS["B"]["top"][1])
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				top, kn, an, toe = (vec(g[k], sx) for k in ("top", "knee", "ankle", "toe"))
				d = np.minimum.reduce([near(top, kn), near(kn, an), near(an, toe)])
				mine = (x * sx > 0) & ((y > mid) == (fb == "F"))
				lo, hi = g["top_z"]
				on = smoothstep(hi, lo, z) * smoothstep(g["wide"][1], g["wide"][0], d) * smoothstep(*self.LEG_X, np.abs(x))
				if fb == "F" and self.BREAST:      # the breast before the leg stays with the chest when the leg swings back
					on = on * (1 - self.BREAST * smoothstep(top[1] + .3, top[1] + 1.5, y) * smoothstep(lo - .3, lo + 1, z))
				on = np.where((z < g["knee"][2] + self.LOW) & (d < g["wide"][1]), 1.0, on) * mine
				on = np.where(hoof & mine, 1.0, on)
				u = (kn[2] - z) / (kn[2] - an[2])      # down the cannon
				r = .5 * g.get("soft", .5) / (kn[2] - an[2])
				foot = np.where(hoof, 1.0, smoothstep(1 - r, 1 + r, u))
				low = smoothstep(-r, r, u) * (1 - foot)
				k = f"Leg{fb}{s}_"
				W[k + "Hoof"] += on * foot
				W[k + "Lower"] += on * low
				if fb == "B":      # hips, rump and thigh share it smoothly; between the legs the rump follows both of them
					M = np.column_stack([np.abs(x) * sx, y, z])
					dm = np.minimum.reduce([near(a, b, M) for a, b in ((top, kn), (kn, an), (an, toe))])
					b = smoothstep(hi, lo, z) * smoothstep(g["wide"][1], g["wide"][0], dm) * (y < mid)
					c, above = smoothstep(*self.LEG_X, np.abs(x)), (z > g["knee"][2] + self.LOW) & ~hoof
					rear = smoothstep(top[1] + 1.2, top[1] - .6, y)      # the flank ahead of the hip goes with the thigh alone
					ham = np.where(above, (2 * b * (1 - b) + .8 * b * b * (1 - c)) * smoothstep(-.6, .6, x * sx) * rear, 0)
					W["Ham" + s] += ham
					on = np.where(above & mine, (b * b + b * (1 - b) * (1 - rear)) * c, on)
					left = left - ham
				W[k + "Upper"] += on * (1 - foot - low)
				left = left - on
		left = np.maximum(left, 0)
		for s, sx in SIDES.items() if self.EAR else ():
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
				past = np.where(mouth | np.isin(kind, [K_("nose"), K_("horn")]), 1.0, past)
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
	STEADY = .5, .4, .65  # at a run: share of the older body's pitch, and of the back and the front feet's lift. The leg has no stifle: a back foot
	# lifted high folds it so far that the thigh swings out behind and pulls the rump flat

	def __init__(self):
		super().__init__()
		pitch, back, front = self.STEADY
		self.GAITS = {c: dict(g) for c, g in self.GAITS.items()}
		for c in ("Run", "Flee"):
			g = self.GAITS[c]
			g["lift"] = dict(F=g["lift"]["F"] * front, B=g["lift"]["B"] * back)
			g["flex"] = dict(F=g["flex"]["F"] * (.4 + .6 * front), B=g["flex"]["B"] * (.5 + .5 * back))
			if "trail" in g:
				g["trail"] = dict(B=g["trail"].get("B", 0) * back)

	def body(self, an, clip, t):
		b = super().body(an, clip, t)
		if clip in ("Run", "Flee") and "Hips" in b:
			R_, d = b["Hips"]
			q = R_.to_quaternion()
			b["Hips"] = (type(q)().slerp(q, self.STEADY[0]).to_matrix(), d)
		return b

	HAM = .5, 1.2, 2.2  # share of the thigh's turn, how far back the rump is pushed at a full swing, and how far behind the hip it stays level

	def after_legs(self, an, clip, basis):
		for s in SIDES:
			turn = basis.get(f"LegB{s}_Upper")
			if turn is None:
				continue
			at, q, _ = turn.decompose()
			R0 = an.rig.rest["Ham" + s].to_3x3()
			ang = q.angle if q.angle < math.pi else q.angle - TAU
			swing = ang * (R0 @ q.axis).x      # + is forward
			push = R0.inverted() @ V(0, -self.HAM[1] * abs(math.sin(ang)), self.HAM[2] * math.sin(self.HAM[0] * swing)) * self.SCALE
			basis["Ham" + s] = Matrix.Translation(at * self.HAM[0] + push) @ type(q)().slerp(q, self.HAM[0]).to_matrix().to_4x4()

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
