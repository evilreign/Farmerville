"""Farmerville Gallimimus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/gallimimus.py --preview     # options in zone6_common.py and dino_common.py

The ostrich-like dinosaur: a small light head with big eyes and a long toothless beak on a strong S-shaped neck, a deep
sturdy body, a long stiff tail, arms held folded under the chest and long, muscular running legs on three flat-clawed toes.
Its hide is scaly and deeply wrinkled, brown and earthy.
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
		(-7.9, 5.2, 0.06, 0.07, 0.07), (-6.4, 5.06, 0.19, 0.21, 0.22), (-4.6, 4.98, 0.36, 0.4, 0.45), (-2.9, 4.97, 0.54, 0.6, 0.72),
		(-1.5, 5.0, 0.7, 0.8, 0.95), (-0.2, 5.03, 0.84, 0.88, 1.22), (1.1, 5.0, 1.02, 0.84, 1.6), (2.2, 5.04, 0.96, 0.84, 1.46),
		(3.1, 5.34, 0.74, 0.72, 1.12), (3.8, 5.82, 0.52, 0.55, 0.74), (4.32, 6.45, 0.4, 0.43, 0.52), (4.62, 7.12, 0.335, 0.36, 0.4),
		(5.0, 7.7, 0.295, 0.3, 0.33), (5.42, 7.94, 0.265, 0.255, 0.29)]
	TAIL_CUTS = (4.5, 3.6, 2.8, 2.0, 1.1)
	FORE_CUTS = (5.6, 6.8, 8.0, 8.9, 9.8, 10.7, 11.6, 12.6)
	RIBS = (5.9, 8.0)  # clear of the thigh, whose skin has bones enough
	HIND = dict(x=0.68, top=(0.0, 4.85), knee=(0.95, 3.35), ankle=(-0.35, 1.78), ball=(0.3, 0.26), ground=0.62, toe=0.4, soft=(0.26, 0.16, 0.1, 0.06))
	ARM = dict(top=(0.72, 2.75, 4.5), joint=(0.9, 2.15, 3.3), foot=(0.8, 3.1, 2.98), tip=(0.74, 3.74, 2.55), soft=0.11)
	HEAD_AT, TILT, HEAD_LONG = (5.4, 7.96), 9, 1.25
	LIP = [(0.42, -0.13), (0.7, -0.14), (1.0, -0.13), (1.3, -0.145)]
	JAW_AT = (0.14, -0.12)
	MOUTH_DEPTH, MOUTH_INSET = (0.06, 0.07), 0.15
	GAPE = 20
	LID = dict(Dino.LID, open=54, close=48)
	NOSTRILS = (0.095, 0.99, 0.005, 0.055, 0.018, 4)
	EYE = dict(r=0.08, sink=0.68, origin=(0.02, 5.86, 7.97), aim=(1, 0.1, 0.12), gaze=(0.93, 0.34, 0.06))
	NECK = dict(at=(0, 4.45, 6.7), axis=(0, 0.35, 0.94), reach=1.0)
	HEAD_LOOK = (0, 0.05, -0.12, 1.15)
	VOXEL = 0.034
	LO, HI = (-1.75, -8.7, -0.1), (1.75, 7.1, 8.6)
	SIZE = ((2.0, 3.4), (15.0, 16.0), (8.0, 8.6))
	TOE, HEEL, SOLE = 0.85, -0.2, 0.9
	SNOUT_Y, SNOUT_MAX = 6.3, 0.2
	SCALE = 0.038
	TRIS = 5400
	GAIT = two_legs(4.85, walk=(27, 0.6, 0.72, 0.12), run=(15, 0.33, 0.86, 0.19), flee=(12, 0.27, 0.95, 0.22), track=0.07)
	M = dict(quick=True, look=22, tail=3,
		walk=dict(pump=5, tail=4, bob=0.02),
		run=dict(pump=3, tail=3, neck=-14, pitch=-2, bob=0.05, lift=-2),
		flee=dict(pump=3, tail=4, neck=-24, pitch=-4, bob=0.06, lift=-3),
		graze=dict(hips=-25, chest=-10, neck=-84, head=30, crouch=0.05, bites=3, up=0.5, shares=(0.29, 0.26, 0.2, 0.14, 0.11)),
		startle=dict(jump=0.16, pitch=7),
		exhausted=dict(neck=-40, head=14))
	# flush: warm clouds on back and thighs; back: also the tail's bands.
	COATS = {
		"Brown": dict(hide=rgb(138, 102, 68), back=rgb(74, 52, 36), belly=rgb(158, 136, 106), flush=rgb(170, 114, 62), leg=rgb(106, 82, 62),
			beak=rgb(92, 74, 58), dark=rgb(34, 26, 20), lid=rgb(122, 96, 72), iris=rgb(176, 104, 40), claw=rgb(50, 42, 36)),
		"Grey": dict(hide=rgb(118, 114, 108), back=rgb(56, 55, 56), belly=rgb(168, 163, 154), flush=rgb(140, 122, 102), leg=rgb(92, 88, 84),
			beak=rgb(74, 72, 72), dark=rgb(28, 27, 28), lid=rgb(116, 110, 104), iris=rgb(206, 138, 44), claw=rgb(44, 42, 43)),
		"Russet": dict(hide=rgb(148, 88, 54), back=rgb(80, 42, 28), belly=rgb(194, 160, 126), flush=rgb(182, 100, 50), leg=rgb(116, 70, 46),
			beak=rgb(82, 58, 46), dark=rgb(40, 22, 16), lid=rgb(142, 90, 60), iris=rgb(196, 118, 44), claw=rgb(50, 38, 32)),
		"Sand": dict(hide=rgb(186, 158, 118), back=rgb(118, 86, 58), belly=rgb(214, 198, 168), flush=rgb(204, 156, 102), leg=rgb(158, 128, 94), bands=0.85,
			beak=rgb(122, 98, 76), dark=rgb(62, 44, 32), lid=rgb(172, 140, 104), iris=rgb(150, 88, 36), claw=rgb(74, 60, 48)),
	}

	# -- shape --
	def leg_w(self, key, own=(-0.15, 0.85)):
		"""The skin of flank and thigh stretches over a longer way: the body tips far against the legs to graze."""
		return super().leg_w(key, own)

	def shape(self):
		self.out[0].tau = 0.14
		self.hind_leg((0.98, 0.6), 0.6, (0.46, 0.29), (0.27, 0.25), flat=0.62, k=0.24, lean=0.1)
		self.toes("B", [(-24, 0.62), (0, 0.9), (24, 0.64)], (0.215, 0.14), k=0.07, claw=(0.28, 0.1))
		self.arm_parts((0.42, 0.22), (0.22, 0.135), k=0.24)
		for s, sx in SIDES.items():
			w = self.arm_w(s)
			at = np.array(self.ARM["foot"]) * (sx, 1, 1)
			tip = np.array(self.ARM["tip"]) * (sx, 1, 1)
			d = unit(tip - at)
			down = np.cross(d, (1, 0, 0)) * -np.sign(np.cross(d, (1, 0, 0))[2])
			R = np.stack([np.cross(d, down), d, down], 1)
			self.add("palm" + s, ell(at + 0.16 * d, (0.1, 0.27, 0.17), R), 0.05, w, "hand")
		self.head("skull", (0, 0.3, 0.03), (0.255, 0.4, 0.27), 0.14)
		self.head("brow", (0.125, 0.47, 0.13), (0.1, 0.2, 0.095), 0.09, pair=True)
		self.head_cone("cheek", (0.09, 0.22, -0.11), (0.1, 0.62, -0.11), 0.14, 0.085, 0.1, pair=True)
		self.head_cone("snout", (0, 0.5, 0.0), (0, 1.12, -0.06), 0.2, 0.115, 0.1, region="beak", squash=(1.0, 0.98))
		self.head("tip", (0, 1.13, -0.08), (0.145, 0.16, 0.1), 0.06, region="beak")
		self.head_cone("jaw", (0, 0.2, -0.21), (0, 1.05, -0.215), 0.145, 0.085, 0.07, region="jaw", squash=(1.15, 0.85))
		self.head("chin", (0, 1.11, -0.195), (0.125, 0.15, 0.065), 0.05, region="jaw")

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
				root = at + d * 0.24 + down * 0.085 * off
				way = unit(d + down * (0.2 * off + 0.05) + np.array([sx * 0.06 * (i == 0), 0, 0]))
				tip = root + way * (long + 0.1) + down * 0.05
				mid = root + way * 0.55 * long - down * 0.015
				self.spike(f"finger{s}{i}", [root, mid, tip, tip + way * 0.03 + down * 0.01], (0.08, 0.07, 0.054), f"LegF{s}_Hoof", self.hand_paint, 6)
				c = [tip - way * 0.05, tip + way * 0.08 + down * 0.01, tip + way * 0.17 + down * 0.045, tip + way * 0.23 + down * 0.095]

				def paint(P, N, C):
					return np.tile(C["claw"], (len(P), 1)) * (0.9 + 0.35 * smoothstep(0, 0.9, N[:, 2]))[:, None]
				self.spike(f"nail{s}{i}", c, (0.052, 0.045, 0.028), f"LegF{s}_Hoof", paint, 6)
		self.tongue(0.5, 1.02, 0.065)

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
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.8, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.6, 4, 2) - 0.5)
		a, b = self.head_ab(P)
		limb = self.once("limb", P, lambda: smoothstep(0.0, 0.45, self.trunk(P)) * ~np.isin(region, ["head", "jaw", "beak"]))
		inner = smoothstep(0.3, -0.8, N[:, 0] * np.sign(x))
		col = np.tile(C["hide"], (len(P), 1))
		# A warm flush over back, rump and thighs, dark along the spine, greyer below.
		col = mix(col, C["flush"], 0.75 * smoothstep(-0.12, 0.2, wob + 0.4 * wild) * smoothstep(-0.7, 0.2, h) * smoothstep(5.4, 3.2, y))
		col = mix(col, C["back"], 0.85 * smoothstep(0.25, 0.95, h + 0.9 * wob + 0.4 * wild) * (1 - limb))
		col = mix(col, C["belly"], np.maximum(0.8 * smoothstep(-0.1, -0.85, h + 0.7 * wob + 0.3 * wild) * (1 - limb) * (1 - 0.5 * self.in_face(P)), 0.5 * inner * limb))
		col = mix(col, C["leg"], smoothstep(3.3, 2.0, z + 1.2 * wob) * limb)
		col = mix(col, C["back"], 0.5 * smoothstep(0.8, 0.1, z + 0.5 * wild))
		band = bands(y + 0.5 * wob + 0.15 * wild, 0.62, 0.42, 0.3) * smoothstep(-3.0, -5.2, y) * smoothstep(-0.7, 0.1, h)
		col = mix(col, C["back"], C.get("bands", 0.6) * band)
		col = col * (1 + 0.3 * wob + 0.24 * wild)[:, None]
		horn = C["beak"] * (1 + 0.25 * (noise3(np.stack([x * 9, a * 3, b * 22], 1)) - 0.5) + 0.2 * smoothstep(1.0, 1.28, a))[:, None]
		return mix(col, horn, self.bill(P))

	def bill(self, P):
		"""1 on the horn of the beak."""
		a, b = self.head_ab(P)
		return (np.abs(b) < 0.6) * self.in_face(P) * smoothstep(0.72, 0.95, a + 0.25 * np.abs(b + 0.1))

	def smooth_skin(self, P, region):
		return 1 - 0.85 * self.bill(P)


if __name__ == "__main__":
	main(Gallimimus)  # noqa: F405
