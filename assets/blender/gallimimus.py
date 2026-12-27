"""Farmerville Gallimimus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/gallimimus.py --preview     # options in zone6_common.py and dino_common.py

The ostrich-like dinosaur: a small light head with big eyes and a long toothless beak on a slender S-shaped neck, a compact
level body, a long stiff tail, thin arms held folded under the chest and very long running legs on three flat-clawed toes.
Light plumage is painted as hair-fine streaks along the way it lies: long and shaggy on rump, thighs and upper arms, thin
on the nape; the front of the neck, the face, shins, feet and hands are bare, fine-scaled skin.
15.5 studs long, 5.5 at the hips, 8.2 to the top of the head.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402, F401
from dino_common import *  # noqa: E402, F403
from dino_common import Dino, _len  # noqa: E402


class Gallimimus(Dino):
	SPECIES = "Gallimimus"
	VARIANTS = ["Brown", "Grey", "Russet", "Sand"]
	SPINE = [
		(-8.4, 5.12, 0.035, 0.04, 0.04), (-6.6, 5.02, 0.09, 0.1, 0.1), (-4.6, 4.98, 0.17, 0.2, 0.22), (-2.9, 4.98, 0.27, 0.35, 0.4),
		(-1.5, 5.0, 0.42, 0.54, 0.64), (-0.2, 5.03, 0.58, 0.64, 0.88), (1.1, 5.0, 0.68, 0.62, 1.02), (2.2, 5.0, 0.62, 0.56, 0.98),
		(3.1, 5.25, 0.42, 0.44, 0.66), (3.8, 5.72, 0.26, 0.29, 0.36), (4.32, 6.4, 0.185, 0.21, 0.23), (4.58, 7.12, 0.155, 0.175, 0.18),
		(4.98, 7.72, 0.145, 0.155, 0.16), (5.42, 7.95, 0.15, 0.15, 0.16)]
	TAIL_CUTS = (4.5, 3.6, 2.8, 2.0, 1.1)
	FORE_CUTS = (5.6, 6.8, 8.0, 8.9, 9.8, 10.7, 11.6, 12.6)
	RIBS = (5.9, 8.0)  # clear of the thigh, whose skin has bones enough
	HIND = dict(x=0.44, top=(0.0, 4.85), knee=(0.95, 3.35), ankle=(-0.35, 1.78), ball=(0.3, 0.26), ground=0.62, toe=0.4, soft=(0.26, 0.16, 0.1, 0.06))
	ARM = dict(top=(0.5, 2.72, 4.5), joint=(0.64, 2.12, 3.42), foot=(0.56, 3.0, 3.12), tip=(0.52, 3.6, 2.72), soft=0.08)
	HEAD_AT, TILT, HEAD_LONG = (5.4, 7.96), 9, 1.25
	LIP = [(0.5, -0.1), (0.75, -0.105), (1.0, -0.1), (1.3, -0.115)]
	JAW_AT = (0.2, -0.1)
	MOUTH_DEPTH, MOUTH_INSET = (0.045, 0.05), 0.13
	GAPE = 20
	LID = dict(Dino.LID, open=54, close=48)
	NOSTRILS = (0.07, 0.99, 0.005, 0.055, 0.018, 4)
	NET, WRINKLES = (0.11, 0.1), 0.16
	EYE = dict(r=0.08, sink=0.68, origin=(0.02, 5.86, 7.97), aim=(1, 0.1, 0.12), gaze=(0.93, 0.34, 0.06))
	NECK = dict(at=(0, 4.45, 6.7), axis=(0, 0.35, 0.94), reach=1.0)
	HEAD_LOOK = (0, 0.05, -0.12, 1.15)
	VOXEL = 0.034
	LO, HI = (-1.4, -8.7, -0.1), (1.4, 7.1, 8.5)
	SIZE = ((1.4, 2.4), (15.0, 16.0), (8.0, 8.5))
	TOE, HEEL, SOLE = 0.85, -0.2, 0.9
	SNOUT_Y, SNOUT_MAX = 6.3, 0.2
	TEX_RES = 1024
	TRIS = 5400
	GAIT = two_legs(4.85, walk=(27, 0.6, 0.72, 0.12), run=(15, 0.33, 0.86, 0.19), flee=(12, 0.27, 0.95, 0.22), track=0.07)
	M = dict(quick=True, look=22, tail=3,
		walk=dict(pump=5, tail=4, bob=0.02),
		run=dict(pump=3, tail=3, neck=-14, pitch=-2, bob=0.05, lift=-2),
		flee=dict(pump=3, tail=4, neck=-24, pitch=-4, bob=0.06, lift=-3),
		graze=dict(hips=-25, chest=-10, neck=-84, head=30, crouch=0.05, bites=3, up=0.5, shares=(0.29, 0.26, 0.2, 0.14, 0.11)),
		startle=dict(jump=0.16, pitch=7),
		exhausted=dict(neck=-40, head=14))
	# back, hide, belly: the plumage; skin: bare face, neck front, shins; beak; tail: the end of the tail; ring: its bands.
	COATS = {
		"Brown": dict(hide=rgb(128, 98, 70), back=rgb(84, 62, 46), belly=rgb(216, 200, 174), tail=rgb(64, 48, 38), plume=rgb(228, 216, 194),
			skin=rgb(176, 148, 128), leg=rgb(138, 118, 104), beak=rgb(92, 80, 70), dark=rgb(46, 34, 28), lid=rgb(148, 118, 98), iris=rgb(176, 104, 40), claw=rgb(66, 56, 50)),
		"Grey": dict(hide=rgb(134, 134, 132), back=rgb(56, 58, 64), belly=rgb(222, 220, 212), tail=rgb(44, 45, 50), plume=rgb(212, 212, 208),
			skin=rgb(160, 150, 150), leg=rgb(104, 104, 110), beak=rgb(66, 66, 72), dark=rgb(34, 32, 36), lid=rgb(126, 116, 116), iris=rgb(206, 138, 44), claw=rgb(48, 46, 48)),
		"Russet": dict(hide=rgb(158, 84, 44), back=rgb(116, 54, 30), belly=rgb(226, 190, 144), tail=rgb(66, 34, 24), plume=rgb(206, 138, 84),
			skin=rgb(178, 134, 108), leg=rgb(128, 96, 78), beak=rgb(74, 58, 50), dark=rgb(50, 28, 20), lid=rgb(146, 100, 76), iris=rgb(196, 118, 44), claw=rgb(58, 44, 38)),
		"Sand": dict(hide=rgb(206, 180, 138), back=rgb(180, 146, 102), belly=rgb(238, 226, 200), tail=rgb(92, 66, 46), plume=rgb(234, 218, 186), ring=rgb(92, 66, 46),
			skin=rgb(198, 168, 144), leg=rgb(166, 142, 118), beak=rgb(112, 92, 76), dark=rgb(70, 50, 38), lid=rgb(168, 130, 102), iris=rgb(150, 88, 36), claw=rgb(82, 66, 54)),
	}

	# -- shape --
	def leg_w(self, key, own=(-0.15, 0.85)):
		"""The skin of flank and thigh stretches over a longer way: the body tips far against the legs to graze."""
		return super().leg_w(key, own)

	def shape(self):
		self.out[0].tau = 0.14
		self.hind_leg((0.6, 0.27), 0.265, (0.2, 0.1), (0.108, 0.1), flat=0.62, k=0.42, lean=0.14)
		self.toes("B", [(-24, 0.62), (0, 0.9), (24, 0.64)], (0.13, 0.075), k=0.06, claw=(0.22, 0.054))
		self.arm_parts((0.22, 0.115), (0.12, 0.072), k=0.3)
		for s, sx in SIDES.items():
			w = self.arm_w(s)
			at = np.array(self.ARM["foot"]) * (sx, 1, 1)
			tip = np.array(self.ARM["tip"]) * (sx, 1, 1)
			d = unit(tip - at)
			down = np.cross(d, (1, 0, 0)) * -np.sign(np.cross(d, (1, 0, 0))[2])
			R = np.stack([np.cross(d, down), d, down], 1)
			self.add("palm" + s, ell(at + 0.16 * d, (0.066, 0.23, 0.115), R), 0.05, w, "hand")
		self.head("skull", (0, 0.3, 0.03), (0.185, 0.36, 0.2), 0.12)
		self.head("brow", (0.09, 0.47, 0.085), (0.085, 0.2, 0.085), 0.08, pair=True)
		self.head_cone("cheek", (0.06, 0.22, -0.08), (0.075, 0.62, -0.08), 0.1, 0.065, 0.08, pair=True)
		self.head_cone("snout", (0, 0.5, -0.0), (0, 1.12, -0.055), 0.15, 0.09, 0.08, region="beak", squash=(1.0, 0.95))
		self.head("tip", (0, 1.13, -0.07), (0.115, 0.16, 0.075), 0.05, region="beak")
		self.head_cone("jaw", (0, 0.25, -0.15), (0, 1.05, -0.165), 0.1, 0.065, 0.05, region="jaw", squash=(1.15, 0.8))
		self.head("chin", (0, 1.11, -0.15), (0.1, 0.15, 0.05), 0.04, region="jaw")

	def body_mesh(self):
		"""Thinning out folds a few triangles over on neck and feet. There the points are smoothed and put back on the surface;
		where that is not enough, the shortest edge is closed up."""
		ob = super().body_mesh()
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if self.kind[f[0]] != Z.BODY]
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (V[F][:, :, 1].min(1) > -6)
		for _ in range(5):
			beside = defaultdict(set)
			for f in F.tolist():
				for i in f:
					beside[i].update(f)
			for _ in range(5):
				bad = folded()
				move = [i for i in np.unique(F[bad]) if V[i, 2] > 0.004]
				if not move:
					break
				P = np.array([V[[j for j in beside[i] if j != i]].mean(0) for i in move])
				g = slope(P)
				V[move] = P - (self.sdf(P) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
			bad = folded()
			if not bad.any():
				break
			touched = set()
			for f in F[bad].tolist():
				for i, j in sorted(zip(f, f[1:] + f[:1]), key=lambda e: _len(V[e[0]] - V[e[1]])):
					if not touched & (beside[i] | beside[j]) and len((beside[i] & beside[j]) - {i, j}) == 2:
						touched |= beside[i] | beside[j]
						F[F == j] = i
						break
			F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V[:, 2] = np.maximum(V[:, 2], 0)
		F = [tuple(f) for f in F.tolist()] + rest
		keep = np.unique([i for f in F for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in F])
		ob.data = me
		return ob

	def claw(self, name, at, out, long, r, bone, droop=0.12, n=6):
		"""Flat and blunt, like a small hoof."""
		out = unit(np.asarray(out, float) * (1, 1, 0))
		pts = [np.asarray(at, float) + out * long * t + np.array([0, 0, -droop * long * t]) for t in (0.0, 0.4, 0.82, 1.0)]
		tip, base = pts[-1], pts[0]

		def paint(P, N, C):
			c = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.3, 1), smoothstep(0.1, 0.9, seg_t(P, base, tip)))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.95, r * 0.6), bone, paint, n, flat=((0, 0, 1), 0.8))

	def extras(self):
		"""Three slim fingers a hand, almost equally long, each with a long, slightly bent claw."""
		for s, sx in SIDES.items():
			at = np.array(self.ARM["foot"]) * (sx, 1, 1)
			d = unit(np.array(self.ARM["tip"]) * (sx, 1, 1) - at)
			down = unit(np.array([0, -0.35, -1.0]) - (np.array([0, -0.35, -1.0]) @ d) * d)
			for i, (off, long) in enumerate(((-1, 0.36), (0, 0.42), (1, 0.4))):
				root = at + d * 0.2 + down * 0.052 * off
				way = unit(d + down * (0.2 * off + 0.05) + np.array([sx * 0.06 * (i == 0), 0, 0]))
				tip = root + way * (long + 0.1) + down * 0.05
				mid = root + way * 0.55 * long - down * 0.015
				self.spike(f"finger{s}{i}", [root, mid, tip, tip + way * 0.03 + down * 0.01], (0.052, 0.046, 0.036), f"LegF{s}_Hoof", self.hand_paint, 6)
				c = [tip - way * 0.05, tip + way * 0.08 + down * 0.01, tip + way * 0.17 + down * 0.045, tip + way * 0.23 + down * 0.095]

				def paint(P, N, C):
					return np.tile(C["claw"], (len(P), 1)) * (0.9 + 0.35 * smoothstep(0, 0.9, N[:, 2]))[:, None]
				self.spike(f"nail{s}{i}", c, (0.036, 0.031, 0.019), f"LegF{s}_Hoof", paint, 6)
		self.tongue(0.55, 1.02, 0.045)

	def detail(self, P):
		"""Neck, arms, ankles and feet are thin, and the groin bends far: they keep more triangles as well."""
		thin = np.maximum(smoothstep(3.9, 3.5, P[:, 2]) * (P[:, 1] > 1.7), smoothstep(0.4, 0.25, P[:, 2]))
		thin = np.maximum(thin, smoothstep(5.7, 6.4, P[:, 2]))
		ankle = smoothstep(0.55, 0.3, np.hypot(P[:, 1] - self.HIND["ankle"][0], P[:, 2] - self.HIND["ankle"][1]))
		groin = 0.6 * smoothstep(0.9, 0.5, np.hypot(P[:, 1] - 0.75, P[:, 2] - 4.2))
		return super().detail(P) * (1 - 0.5 * np.maximum(thin, np.maximum(ankle, groin)))

	def hand_paint(self, P, N, C):
		return C["leg"] * (0.82 + 0.25 * smoothstep(-0.4, 0.9, N[:, 2]) + 0.12 * (noise3(P * 14) - 0.5))[:, None]

	# -- motion --
	def m_graze(self, A, T, t, f):
		"""The base's grazing with two changes: the neck goes down from its root (an even bend would curl its end back under),
		and after each mouthful the head comes well up with a nod, beak level, to swallow. The lift never dips below zero, which
		would put the beak into the ground."""
		m, H = self.M["graze"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		u = (t * m["bites"]) % 1.0
		up = min(1.0, max(0.0, spline(u, [(-0.2, 1), (0.0, 0), (0.08, 0), (0.36, 0), (0.42, 0), (0.62, 1), (0.8, 1), (1.0, 0), (1.08, 0)])))
		nip = max(0.0, math.sin(TAU * 2 * u / 0.5)) if u < 0.4 else 0.0
		gulp = pulse(u, 0.72, 0.09)
		jaw = -0.45 * self.GAPE * nip * (1 - up) - 0.2 * self.GAPE * up * (0.5 - 0.5 * math.cos(TAU * 3 * u / 0.6))
		want = self.MEAL * (1 + 0.4 * nip) + m["up"] * H * up

		def bend(k):
			B, S = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: Vector((0, 0, 0)))
			side = 5 * s(1)
			B["Hips"] = [k * m["hips"], 0, 0]
			B["Spine"], B["Chest"] = [0.4 * k * m["chest"], 0, 0], [0.6 * k * m["chest"], 0.3 * side, 0]
			S["Hips"].z = -k * m["crouch"] * H
			self.spread(B, self.necks, 0, k * m["neck"], m["shares"])
			self.spread(B, self.necks, 1, side)
			self.spread(B, self.necks[2:], 0, 24 * up)
			B["Head"] = [k * m["head"] + 2 * nip + 12 * up + 9 * gulp, 0.4 * side, 0]
			B["Jaw"] = [jaw, 0, 0]
			return B, S
		lo, hi = 0.0, 1.8
		for _ in range(16):
			k = (lo + hi) / 2
			lo, hi = (k, hi) if self.snout_z(*bend(k)) > want else (lo, k)
		B, S = bend((lo + hi) / 2)
		A.update(B)
		T.update(S)
		self.wag(A, 0.8 * self.M["tail"], t, 1, 0.1, 0.0, -0.5 * A["Hips"][0])
		self.arms(A, up=-0.6 * A["Hips"][0], fore=6 + 3 * s(2))
		self.breathe(T, 0.01 * H * s(3))

	# -- paint --
	def plumage(self, P, N, region):
		"""(how feathered 0..1, fine strands, long strands, share of thigh and shin, share of arm), once for all colours."""
		s, h = self.along(P)
		x, y, z = P.T
		n = len(P)
		one = np.ones(n)
		# How much a point belongs to a limb: their plumage runs into the body's, without an edge.
		far = self.trunk(P)
		near = lambda names: np.min([p.sdf(P) for p in self.PARTS if p.name[:-1] in names], 0)
		skin = np.isin(region, ["torso", "leg", "arm"])
		leg, arm = near(("thigh", "calf", "shin", "foot")) - far, near(("arm", "forearm")) - far
		soft = lambda d, k, more=0.0: np.where(skin, smoothstep(k, -k, d + more), np.isin(region, ["foot", "hand"]))
		# It lies backwards, more and more downwards on the flanks, rump and thighs, and down the limbs.
		side = smoothstep(0.7, -0.6, h)
		flow = np.stack([0.12 * np.sign(x) * side, -one, -0.15 - 0.75 * side * smoothstep(-6, -1, y) * smoothstep(3.8, 2.6, y)], 1)
		up = smoothstep(3.0, 3.9, y) * (z > 4.8)
		flow = mix(flow, np.stack([0.1 * np.sign(x), -0.55 * one, -one], 1), up)
		flow = mix(flow, np.stack([0 * x, -0.55 * one, -one], 1), np.maximum(soft(leg, 0.22), soft(arm, 0.15)))
		fine = 0.6 * Z.fur_strands(P, N, flow, 0.02, 0.24) + 0.4 * Z.fur_strands(P, N, flow, 0.042, 0.5)
		long = Z.fur_strands(P, N, flow, 0.1, 0.95)
		rag = 0.16 * long + 0.1 * fine
		leg = soft(leg, 0.2, 0.4 * rag) * (y < 2)
		arm = soft(arm, 0.1, 0.5 * rag) * (y > 1.6)
		neck = smoothstep(5.55, 6.6, z) * (y > 3.0)  # thins out up the neck, last on the nape
		on = 1 - neck * smoothstep(0.55, -0.1, h - 0.35 * smoothstep(7.4, 6.2, z) + rag)
		on = mix(on[:, None], smoothstep(2.7, 3.15, z + rag - 0.25 * (y - 0.4))[:, None], leg)[:, 0]
		t = seg_t(np.stack([np.abs(x), y, z], 1), np.array(self.ARM["joint"]), np.array(self.ARM["foot"]))
		on = mix(on[:, None], smoothstep(0.95, 0.65, t + rag)[:, None], arm)[:, 0]
		a, b = self.head_ab(P)
		on = np.where(region == "head", on * smoothstep(0.42, 0.1, a + rag * 0.8) * smoothstep(-0.05, 0.1, b), on)
		on = np.where(np.isin(region, ["foot", "hand", "jaw", "beak"]), 0.0, on)
		return on, fine, long, leg, arm

	def pattern(self, P, N, region, C):
		on, fine, long, leg, arm = self.once("coat", P, lambda: self.plumage(P, N, region))
		s, h = self.along(P)
		x, y, z = P.T
		n = len(P)
		wob = self.once("wob", P, lambda: fbm(P, 0.8, 3, 1) - 0.5)
		a, b = self.head_ab(P)
		col = np.tile(C["hide"], (n, 1))
		col = mix(col, C["back"], smoothstep(-0.1, 0.75, h + 0.9 * wob + 0.18 * long))
		col = mix(col, C["belly"], smoothstep(-0.25, -0.8, h + 0.7 * wob + 0.16 * long) * smoothstep(-7, -3, y))
		thigh = mix(np.tile(C["hide"], (n, 1)), C["back"], np.maximum(0.8 * smoothstep(4.5, 5.4, z + wob + 0.15 * long), 0.22))
		thigh = mix(thigh, C["belly"], 0.6 * smoothstep(3.6, 2.9, z + 0.3 * long))
		col = mix(col, thigh, leg)
		sleeve = mix(np.tile(C["hide"], (n, 1)), C["back"], 0.25)
		t = seg_t(np.stack([np.abs(x), y, z], 1), np.array(self.ARM["top"]), np.array(self.ARM["joint"]))
		col = mix(col, mix(sleeve, C["plume"], 0.45 * smoothstep(0.1, 0.8, t + 0.15 * long)), arm)
		col = mix(col, C["tail"], smoothstep(*((-5.6, -7.4) if "ring" in C else (-4.2, -7.0)), y + 0.8 * wob + 0.4 * long))
		if "ring" in C:
			band = bands(y + 0.1 * long, 1.05, 0.42, 0.2) * smoothstep(-1.6, -3.0, y)
			col = mix(col, C["ring"], 0.85 * band * smoothstep(-1.0, -0.2, h))
		col = col * (1 + 0.27 * fine + 0.2 * long)[:, None]
		# Bare skin.
		skin = np.tile(C["skin"], (n, 1)) * (1 + 0.3 * wob)[:, None]
		legs = np.isin(region, ["leg", "foot", "arm", "hand"])
		skin = np.where(legs[:, None], C["leg"] * (1 + 0.25 * wob + 0.1 * smoothstep(-0.2, 0.9, N[:, 1]))[:, None], skin)
		bill = (np.abs(b) < 0.6) * self.in_face(P) * smoothstep(0.62, 0.86, a + 0.25 * np.abs(b + 0.1))
		horn = C["beak"] * (1 + 0.25 * (noise3(np.stack([x * 9, a * 3, b * 22], 1)) - 0.5) + 0.25 * smoothstep(1.0, 1.28, a))[:, None]
		skin = mix(skin, horn, bill)
		return mix(skin, col, on)

	def relief(self, P, region):
		return super().relief(P, np.where(region == "beak", "head", region))

	def smooth_skin(self, P, region):
		on = self.memo[next(k for k in self.memo if k[0] == "coat" and k[1] == len(P))][0]
		a, _ = self.head_ab(P)
		return (1 - on) * (1 - np.isin(region, ["beak", "jaw", "head"]) * smoothstep(0.62, 0.86, a))


if __name__ == "__main__":
	main(Gallimimus)  # noqa: F405
