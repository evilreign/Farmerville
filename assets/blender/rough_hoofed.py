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

import bpy
import rough_animal as R
import lagoon_kit as L
import numpy as np
from mathutils import Matrix, Vector
import rabbit as kit
from rabbit import SIDES, V, seg_t, smoothstep, spline  # noqa: F401

TAU = 2 * math.pi


class Steps(kit.Animator):
	"""Front legs that step as real ones do. They have no collarbone: the shoulder glides over the ribs, so the leg stands straight and the sole
	flat from landing to lift-off. Then the knee folds the lower leg back, the foot hangs from it, and the leg is straight again before it lands."""

	def __init__(self, sp, rig):
		super().__init__(sp, rig)
		self.loose, self.slide = {}, {}      # per leg in the air: how far its foot hangs by itself, with its curl; where its shoulder is
		ob = next((o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig.arm for m in o.modifiers)), None)
		self.soles = {}
		for key, leg in self.legs.items():
			g = ob and ob.vertex_groups[leg.ho].index
			at = [v.co[:] for v in ob.data.vertices if v.co.z < .15 and any(w.group == g and w.weight > .9 for w in v.groups)] if ob else []
			self.soles[key] = np.array(at)
			ground = [p[1] for p in at if p[2] < .03]
			if ground:      # it tips over its very toes and claws
				leg.toe, leg.heel = max(leg.toe, max(ground)), min(leg.heel, min(ground))

	def pose(self, clip, f):
		self.loose, self.slide = {}, {}
		self.clip = clip
		return super().pose(clip, f)

	def glide(self, leg, S, F):
		d = F - S
		return d.normalized() * max(-self.sp.GLIDE, min(self.sp.GLIDE, d.length - (leg.A0 - leg.S0).length))

	def girdle(self, leg, S, F):
		if leg.fb == "B":
			return None
		if self.clip not in self.sp.GAITS:      # only as far as the foot needs it
			d = F - S
			if self.clip not in self.sp.AIR_CLIPS:      # it stands: the legs stay straight when the chest sinks between them
				return self.glide(leg, S, F)
			return d.normalized() * max(0., min(self.sp.GLIDE, d.length - .995 * leg.reach))
		return self.slide.get(leg.key) or self.glide(leg, S, F)

	def stance(self, P, leg, dy, dx=0.0):
		A = leg.A0 + Vector((dx, dy, 0))
		if leg.fb == "F" and (A - self.rig.frame0(P, leg.up).translation).length <= .995 * leg.reach + self.sp.GLIDE:
			return A, 0.0
		return super().stance(P, leg, dy, dx)

	def foot_angle(self, leg, cannon, theta):
		w, curl = self.loose.get(leg.key, (0., 0.))
		theta = min(theta, .1)      # never on the heel with the toe in the air
		return theta + (max(min(cannon, .3), -1.9) - curl - theta) * w

	def solve_leg(self, basis, P, leg, F, theta, planted, clip):
		super().solve_leg(basis, P, leg, F, theta, planted, clip)
		if planted or not len(self.soles[leg.key]):
			return
		want = max(.012, self.sp.CLEAR * self.loose.get(leg.key, (0., 0.))[0])
		for _ in range(2):      # all of a foot in the air, toes and claws too, folds clear of the ground
			M = np.array(P[leg.ho] @ self.rig.rest[leg.ho].inverted())
			low = (self.soles[leg.key] @ M[2, :3] + M[2, 3]).min()
			if low >= want - .002:
				break
			F = F + Vector((0, 0, want - low))
			super().solve_leg(basis, P, leg, F, theta, planted, clip)

	def toe_off(self, leg, dy, th):
		pv = Vector((0., leg.toe + dy, 0.))
		r = leg.A0 + Vector((0, dy, 0)) - pv
		c, s = math.cos(th), math.sin(th)
		return Vector((leg.A0.x, r.y * c - r.z * s + pv.y, r.y * s + r.z * c))

	def gait_target(self, clip, g, leg, t, P):
		if leg.fb == "B":
			return super().gait_target(clip, g, leg, t, P)
		self.cycle_s = self.sp.CLIPS[clip] / kit.FPS
		duty, E, c = self.leg_gait(g, "F")
		u = (t - g["phase"][leg.key]) % 1.0
		off = -math.radians(self.sp.TOE_OFF)
		if u < duty:
			s = u / duty
			th, dy = off * smoothstep(.82, 1, s), c + E / 2 - E * s
			return self.toe_off(leg, dy, th), th, True
		s = (u - duty) / (1 - duty)
		ends = []
		for at, dy, th in (((t - (u - duty)) % 1.0, c - E / 2, off), ((t + (1 - u)) % 1.0, c + E / 2, 0.)):
			Q = self.rig.fk(self.body_basis(clip, at))
			F, M = self.toe_off(leg, dy, th), Q[leg.parent] @ self.rig.rest[leg.parent].inverted()
			S = self.rig.frame0(Q, leg.up).translation
			ends.append((M.inverted() @ F, M.to_3x3().inverted() @ self.glide(leg, S, F)))
		e = kit.ease(s)
		M = P[leg.parent] @ self.rig.rest[leg.parent].inverted()
		F = M @ ends[0][0].lerp(ends[1][0], e)
		self.slide[leg.key] = M.to_3x3() @ ends[0][1].lerp(ends[1][1], e)
		F.z += g["lift"]["F"] * self.sp.STEP_LIFT * math.sin(math.pi * s ** self.sp.LIFT_EARLY)
		hang = smoothstep(0, .18, s) * smoothstep(*self.sp.REACH_OUT, s)
		self.loose[leg.key] = hang, math.radians(self.sp.CURL * g["flex"]["F"]) * math.sin(math.pi * s ** .7)
		th = off * (1 - smoothstep(0, .5, s))
		Fc = self.clear_ground(leg, F, th)
		F.z += (Fc.z - F.z) * kit.ease(max(0., min(1., s / .07, (1 - s) / .1)))
		return F, th, False

	def air_target(self, clip, f, leg, P):
		F, th, planted = super().air_target(clip, f, leg, P)
		if leg.fb == "F" and not planted:
			h = F.z - leg.A0.z
			self.loose[leg.key] = float(smoothstep(.02, .3, h)), .35 * math.radians(abs(self.sp.air(clip, f, leg.key)[3]))
		return F, th, planted


class Hoofed(R.RoughQuad):
	TRIS_RANGE = (8000, 24000)
	SHIFT_MAX, AIR_BLEND, CLEAR, MAX_SLIP = .12, .1, .02, .05
	EAR_IN = .25  # share of the ear's length from its root over which it turns into head
	TAIL_WIDE = (1.0, 1.4)
	LEG_X = .15, .7  # from the middle of the body outwards: where the legs begin, and where all is leg
	BREAST = 0
	EASE, RAISE = {}, {}      # per clip and bone, where the head or tail would reach into the ground: the share of its movement that is kept; degrees up
	STEPS = True      # front legs as in Steps
	GLIDE = .45      # how far the shoulder glides over the ribs, studs
	TOE_OFF = 20      # degrees the sole is tipped up when a front foot leaves the ground
	STEP_LIFT, CURL = .75, .45      # shares of GAITS' lift and flex
	LIFT_EARLY, REACH_OUT = .8, (1, .62)      # below 1 the foot is highest before halfway; when, in the swing, the folded leg has straightened, from when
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
		h = self.rough.jaw.hinge
		h = (h[0], h[1], h[2] + self.rise)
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
	def animator(self, arm):
		return Steps(self, kit.Rig(self, arm)) if self.STEPS else super().animator(arm)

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
		for n, share in self.EASE.get(clip, {}).items():
			if n in b:
				R_, d = b[n]
				q = R_.to_quaternion()
				b[n] = (type(q)().slerp(q, share).to_matrix(), None if d is None else d * share)
		for n, up in self.RAISE.get(clip, {}).items():
			R_, d = b.get(n, (Matrix.Identity(3), None))
			b[n] = (Matrix.Rotation(math.radians(up), 3, "X") @ R_, d)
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

	WALK = dict(rise=.045, nod=5.5, sway=1., low=-.05, neck=-3., tail=-6.)

	def walk(self, t):
		"""The body at a walk, after a real horse's frame by frame (Muybridge, Animal Locomotion, plate 563): the croup is highest over each back leg and
		the withers over each front leg; the head nods down as the withers rise, once for every front step; the back swings with the legs."""
		g, w = self.GAITS["Walk"], self.WALK
		back, front = (g["phase"][k + "L"] + g["duty"][k] / 2 for k in "BF")
		two = lambda at: math.cos(2 * TAU * (t - at))
		one = lambda at: math.cos(TAU * (t - at))
		rx, ry, rz = (lambda a, x=x: Matrix.Rotation(math.radians(a), 3, x) for x in "XYZ")
		long = (self.TRUNK[2][1] - self.TRUNK[0][1]) * self.SCALE
		pitch = math.degrees(w["rise"] * (two(front) - two(back)) / long)
		k, n = w["sway"], w["nod"]
		b = {
			"Hips": (rx(pitch * .75) @ ry(2.4 * k * one(back)) @ rz(-2.6 * k * one(back - .31)), V(0, 0, w["low"] + w["rise"] * two(back))),
			"Spine": (ry(-1.4 * k * one(back)) @ rz(1.6 * k * one(back - .29)), None),
			"Chest": (rx(pitch * .25) @ ry(-1.6 * k * one(front)) @ rz(1.8 * k * one(back - .26)), None),
			"Neck": (rx(w["neck"] - n * two(front + .01)) @ rz(-.8 * k * one(back - .26)), None),
			"Head": (rx(-.7 * w["neck"] + .45 * n * two(front - .03)) @ rz(-.8 * k * one(back - .26)), None),
			"EarL": (rx(-4 - 3 * two(.1)), None), "EarR": (rx(-4 + 3 * two(.1)), None),
			"Tail1": (rz(6 * one(.05)) @ rx(w["tail"]), None), "Tail2": (rz(7 * one(.17)), None), "Tail3": (rz(8 * one(.29)), None),
		}
		return {n: m for n, m in b.items() if n in self.BONE_ORDER}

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
