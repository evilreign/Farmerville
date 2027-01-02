"""What the birds made from an approved rough shape share (rough_animal.py): the bird skeleton, its weights from a handful of measured
points, and the clips of bird_common.py, whose neck and legs reach for their targets by themselves.

A species sets, in the units of its rough shape (the right side, x > 0):
    BODY        {bone: (head, tail)} of the trunk, neck, head, jaw and tail;   WING, LEG  the joints, from the body outwards
    BEAK_TIP    the end of the beak
    LEG_Z       (all leg, all body): heights between which the thigh turns into the body;   LEG_R  how far from the leg's middle line it reaches
    NECK_SOFT   half the length over which one joint of the neck turns into the next
    quill_bones(root, tip, t, n)   the bones a feather hangs on, for its points at t (0 root .. 1 tip); n tells the kinds of feathers apart
WALK, RUN, FLEE and A are bird_common.Bird's, in studs.

Every loose feather of the rough shape is a stiff piece: it moves as one, and quills() says where on a feather a painted point lies.
"""

from __future__ import annotations

import math

import bpy
import rough_animal as R
import bird_common as bc
import lagoon_kit as L
import numpy as np
import rabbit as kit
from mathutils import Vector
from rabbit import SIDES, seg_t, smoothstep
from scipy.spatial import cKDTree

K_ = R.KINDS.index


class BirdRig(kit.Rig):
	def delta(self, P, name):
		return P[name] @ self.rest[name].inverted()


class BirdAnimator(bc.Animator):
	make_action = kit.Animator.make_action

	def __init__(self, sp, rig):
		super().__init__(sp, rig)
		self.sp, self.excess, self.swings = sp, {}, {}
		ob = next((o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig.arm for m in o.modifiers)), None)
		self.soles = {}
		for s, leg in sp.LEGS.items():
			g = ob and ob.vertex_groups[leg["toe"]].index
			self.soles[s] = np.array([v.co[:] for v in ob.data.vertices if v.co.z < .15 and any(w.group == g and w.weight > .9 for w in v.groups)] if ob else [])

	def gait_target(self, clip, g, s, leg, t):
		at = super().gait_target(clip, g, s, leg, t)
		self.swings[s] = at[0] == "swing"
		return at

	def solve_leg(self, basis, P, s, leg, F, theta):
		super().solve_leg(basis, P, s, leg, F, theta)
		if not self.swings.pop(s, False) or not len(self.soles[s]):
			return
		for _ in range(2):      # a foot in the air keeps all its toes and claws clear of the ground
			M = np.array(P[leg["toe"]] @ self.rig.rest[leg["toe"]].inverted())
			low = (self.soles[s] @ M[2, :3] + M[2, 3]).min()
			if low >= .012:
				break
			F = F + Vector((0, 0, .014 - low))
			super().solve_leg(basis, P, s, leg, F, theta)

	def wings(self, b, L, R=None, lowerL=0.0, lowerR=None):
		"""The wings are sculpted folded: they lift off the body and beat, but open only part of the way."""
		k, low = self.bird.WING_OPEN
		part = lambda d: d and {n: v * k for n, v in d.items()}
		super().wings(b, part(L), part(R), lowerL * low, None if lowerR is None else lowerR * low)

	def pose(self, clip, f):
		basis = {} if clip == "Squint" else super().pose(clip, f)
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in bc.ONESHOT else (f % n) / n
		for b, (R_, v) in L.Quad.body(self.sp, self, clip, t).items():
			basis[b] = self.rig.basis_from_axes(b, R_, v)
		return basis


class RoughBird(R.RoughQuad):
	TRIS_RANGE = (6000, 24000)
	SIDES_N = 6      # corners round a feather, as the rough shape draws them
	WALK, RUN, FLEE, A = bc.Bird.WALK, bc.Bird.RUN, bc.Bird.FLEE, bc.Bird.A
	AIR_CLIPS = set()
	BONE_ORDER = [b for b in bc.BONE_ORDER if not b.startswith("Lid")]
	NECK_SOFT = .5, .5, .5
	LEG_R = .9, 1.5
	ANKLE_SOFT = .3
	WING_OPEN = .42, .25      # share of bird_common.py's wing movements, for the whole wing and for its outer half

	def __init__(self):
		super().__init__()
		self.B = kit.final_bone_table(self)
		self.GAITS = {c: dict(v=g["exc"] / (g["duty"] * self.CLIPS[c] / bc.FPS)) for c, g in (("Walk", self.WALK), ("Run", self.RUN), ("Flee", self.FLEE))}
		self.LEGS = {}
		for s, sx in SIDES.items():
			ball, tip = Vector(self.B[f"Leg{s}_Foot"][1]), Vector(self.B[f"Leg{s}_Toe"][1])
			self.LEGS[s] = dict(sx=sx, up=f"Leg{s}_Upper", lo=f"Leg{s}_Lower", ft=f"Leg{s}_Foot", toe=f"Leg{s}_Toe", ball=ball, tip=Vector((tip.x, tip.y, ball.z * .6)), g=ball.y)
		self.TIP0 = Vector(self.warp(np.array(self.BEAK_TIP)))
		V, who, along = [], [], []      # every feather: the middle of it from root to tip, and its half width sideways
		self.quill = []
		for v, _, what in self.rough.soft:
			if what != "feather":
				continue
			if len(v) == 12:      # a small flat one (rough_shapes.shingle)
				mid, wide, t = v[[0, 3, 6, 11]], .5 * (v[[2, 5, 8, 10]] - v[[1, 4, 7, 9]]), np.array((0, 0, 0, .5, .5, .5, .8, .8, .8, .96, .96, 1))
			else:
				ring = v.reshape(-1, self.SIDES_N, 3)
				mid = ring.mean(1)
				wide, t = ring[:, 0] - mid, np.repeat(np.linspace(0, 1, len(mid)), self.SIDES_N)
			V.append(v), who.append(np.full(len(v), len(self.quill))), along.append(t)
			self.quill.append((mid, wide))
		if V:
			self._tree, self._who, self._along = cKDTree(np.concatenate(V)), np.concatenate(who), np.concatenate(along)

	def bones(self):
		B = {"Root": ((0, 0, 0), (0, 1.5, 0), None)}
		up = dict(Hips="Root", Spine="Hips", Chest="Spine", Neck="Chest", Neck2="Neck", Neck3="Neck2", Head="Neck3" if "Neck3" in self.BODY else "Neck2", Jaw="Head", Tail1="Hips", Tail2="Tail1")
		for b, (h, t) in self.BODY.items():
			B[b] = (h, t, up[b])
		for s, sx in SIDES.items():
			at = lambda p: (sx * p[0], p[1], p[2])
			w = [at(p) for p in self.WING]
			B[f"Wing{s}_Upper"], B[f"Wing{s}_Lower"] = (w[0], w[1], "Chest"), (w[1], w[2], f"Wing{s}_Upper")
			g, last = [at(p) for p in self.LEG], "Hips"
			for i, n in enumerate(("Upper", "Lower", "Foot", "Toe")):
				B[f"Leg{s}_{n}"] = (g[i], g[i + 1], last)
				last = f"Leg{s}_{n}"
		return B

	def animator(self, arm):
		return BirdAnimator(self, BirdRig(self, arm))

	def tired(self, b, wings, crouch=1.):
		"""Keeps only a share of how far the wings droop and the body sinks: long feathers would reach into the ground."""
		for n, share in [(n, wings) for n in b if n.startswith("Wing")] + [("Hips", crouch)]:
			R_, d = b[n]
			q = R_.to_quaternion()
			b[n] = (type(q)().slerp(q, share).to_matrix(), None if d is None else d * share)

	def motion(self, clip, t):      # lagoon_kit.Quad.body adds the lids to this; the rest is bird_common.Animator's
		return {}

	def verify(self, paths):
		own = kit.gait_checks
		speeds = {c: g["v"] for c, g in self.GAITS.items()}
		self.BEAK_TIP, units = tuple(self.TIP0), self.BEAK_TIP
		kit.gait_checks = lambda sp, arm, ob, errors: bc.gait_checks(self, arm, ob, speeds, errors)
		try:
			return kit.verify(self, paths)
		finally:
			kit.gait_checks, self.BEAK_TIP = own, units

	# -- feathers --
	def owners(self, P):
		"""Which feather each corner of one belongs to (-1: none)."""
		d, i = self._tree.query(P)
		return np.where(d < .02, self._who[i], -1)

	def cover(self, P):
		"""Distance of points to the nearest middle line of a feather: small where feathers lie over the skin."""
		if not hasattr(self, "_lines"):
			self._lines = cKDTree(np.concatenate([np.concatenate([np.linspace(u, v, 4) for u, v in zip(a, a[1:])]) for a, _ in self.quill]))
		return self._lines.query(P)[0]

	def quills(self, P, V):
		"""For painted points on feathers, V the corner of the face each lies on: (which feather, 0 root .. 1 tip, -1 .. 1 across, its root, its tip)."""
		who = self.owners(V)
		t, s, root, tip = np.zeros(len(P)), np.zeros(len(P)), np.zeros((len(P), 3)), np.zeros((len(P), 3))
		for k in np.unique(who[who >= 0]):
			m = who == k
			mid, wide = self.quill[k]
			best = np.full(m.sum(), 9e9)
			tt, ss = np.zeros(m.sum()), np.zeros(m.sum())
			for j in range(len(mid) - 1):
				u = np.clip(seg_t(P[m], mid[j], mid[j + 1]), 0, 1)
				c, w = mid[j] + u[:, None] * (mid[j + 1] - mid[j]), wide[j] + u[:, None] * (wide[j + 1] - wide[j])
				q = P[m] - c
				r = np.linalg.norm(w, axis=1)
				x = (q * w).sum(1) / r
				d = np.linalg.norm(q - (x / r)[:, None] * w, axis=1)
				on = d < best
				best, tt, ss = np.where(on, d, best), np.where(on, (j + u) / (len(mid) - 1), tt), np.where(on, x / np.maximum(r, .03), ss)
			t[m], s[m], root[m], tip[m] = tt, np.clip(ss, -1, 1), mid[0], mid[-1]
		return who, t, s, root, tip

	def textures(self, ob, *a):
		V = np.array([v.co[:] for v in ob.data.vertices])
		self._corner = lambda: self.unwarp(V[self.texel_at])
		return super().textures(ob, *a)

	# -- weights --
	def leg_shares(self, P, g, foot):
		"""How a leg with the joints g divides up, {its bone: share}; foot marks the claws."""
		y, z = P[:, 1], P[:, 2]
		u = smoothstep(self.ANKLE_SOFT, -self.ANKLE_SOFT, z - g[2][2])
		ball = np.where(foot, 1., smoothstep(g[3][2] + .25, g[3][2] - .05, z))
		ball = np.maximum(ball, smoothstep(.15, .5, np.abs(y - g[3][1])) * (z < g[3][2] + .3))
		return dict(Toe=ball, Foot=u * (1 - ball), Lower=(1 - u) * (1 - ball))

	def weights(self, P, kind, jaw):
		x, y, z = P.T
		W = {b: np.zeros(len(P)) for b in self.BONE_ORDER}
		near = lambda a, b: np.linalg.norm(P - (a + np.clip(seg_t(P, a, b), 0, 1)[:, None] * (b - a)), axis=1)
		left = np.ones(len(P))
		lo, hi = self.LEG_Z
		foot = kind == K_("horn")
		for s, sx in SIDES.items():
			g = [np.array((sx * p[0], p[1], p[2]), float) for p in self.LEG]
			d = np.minimum.reduce([near(g[i], g[i + 1]) for i in range(4)])
			on = np.where(z < lo, 1., smoothstep(hi, lo, z) * smoothstep(self.LEG_R[1], self.LEG_R[0], d) * smoothstep(.1, .6, x * sx)) * (x * sx > 0)
			on = np.where(foot & (x * sx > 0), 1., on)
			k = f"Leg{s}_"
			for b, w in self.leg_shares(P, g, foot).items():
				W[k + b] += on * w
			left = left - on
		n = [np.array(self.BODY[b][0], float) for b in self.BODY if b.startswith("Neck") or b == "Head"]
		a0, end = np.array(self.BODY["Chest"][0], float), np.array(self.BODY["Head"][1], float)
		names, rest = ["Chest"] + [b for b in self.BODY if b.startswith("Neck")] + ["Head"], left.copy()
		stiff = np.isin(kind, [K_("beak"), K_("beak_j"), K_("tongue_j"), K_("tongue"), K_("tooth")])
		for i in range(len(n) - 1, -1, -1):
			a, b = (n[i - 1] if i else a0), (n[i + 1] if i + 1 < len(n) else end)
			axis = (b - a) / np.linalg.norm(b - a)
			h = self.NECK_SOFT[i]
			past = smoothstep(-h, h, (P - n[i]) @ axis)
			if i == len(n) - 1:
				past = np.where(stiff, 1., past)
				j = np.where(np.isin(kind, [K_("beak_j"), K_("tongue_j")]), 1., np.clip(jaw, 0, 1))
				W["Jaw"] += rest * past * j
				W["Head"] += rest * past * (1 - j)
			else:
				W[names[i + 1]] += rest * past
			rest = rest * (1 - past)
		t1, t2 = (np.array(self.BODY[b][0], float) for b in ("Tail1", "Tail2"))
		tail = smoothstep(t1[1] + .3, t1[1] - .6, y) * rest
		far = smoothstep(t2[1] + .5, t2[1] - .5, y)
		W["Tail1"] += tail * (1 - far)
		W["Tail2"] += tail * far
		rest = rest - tail
		hs, sc = self.BODY["Spine"][0][1], self.BODY["Chest"][0][1]
		wh, wc = smoothstep(hs + .8, hs - .8, y), smoothstep(sc - .6, sc + .6, y)
		for b, w in (("Hips", wh), ("Chest", wc * (1 - wh)), ("Spine", (1 - wh) * (1 - wc))):
			W[b] += rest * w
		if self.quill:
			f = kind == K_("feather")
			who = self.owners(P[f])
			ids = np.nonzero(f)[0]
			for b in W:
				W[b][f] = 0
			t = self._along[self._tree.query(P[f])[1]]
			for k in np.unique(who):
				mid, m = self.quill[k][0], who == k
				for b, w in self.quill_bones(mid[0], mid[-1], t[m], len(mid)).items():
					W[b][ids[m]] = w
		return W
