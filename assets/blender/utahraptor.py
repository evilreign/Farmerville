"""Farmerville Utahraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/utahraptor.py --preview     # options in zone6_common.py and dino_common.py

The giant among the raptors, built like a bear: a big, deep, blunt head under heavy brows, a thick S of a neck, a barrel of
a chest, massive thighs over short thick shins, strong arms with the palms turned to each other and three hooked claws a
hand, and a stiff tail as long as the rest of it. It walks on its third and fourth toes; the second is held up off the
ground and carries the huge sickle claw.
15 studs long, 4.3 at the hip joint, 5.1 at the back, 6.8 at the crown.

Clips (24 fps): Idle 72, Walk 30, Run 18, Graze 96 (tears at something on the ground), Startle 33, Flee 14, Struggle 24,
Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Z, _len, bands, cone, const_w, defaultdict, ell, fbm, main, math, mix, rgb, rot_x, sd_roundbox, seg_t, smooth_path, smoothstep, tube, two_legs, unit)  # noqa: E402

# The right hand, palm inwards: the fingers lie one below the other, the thumb on top.
WRIST = np.array([1.02, 3.02, 2.92])
HAND = unit((-0.06, 0.8, -0.6))  # the way the fingers point
AHEAD = unit((0.0, 0.6, 0.8))  # across the palm, towards the thumb
# Fingers, thumb first: place across the palm, splay towards the thumb, length, radius, claw (length, radius)
FINGERS = [(0.14, 0.5, 0.34, 0.1, (0.46, 0.074)), (0.0, 0.02, 0.6, 0.095, (0.5, 0.072)), (-0.14, -0.3, 0.48, 0.088, (0.4, 0.066))]
# The raised second toe of the right foot: inwards of the leg, then (y, z) of its joints and of the sickle claw's curve.
SICKLE_X = -0.24
TOE2 = [(0.2, 0.3), (0.5, 0.42), (0.52, 0.74)]
SICKLE = [(0.52, 0.64), (0.53, 0.84), (0.61, 1.01), (0.75, 1.12), (0.91, 1.14), (1.05, 1.06), (1.14, 0.92), (1.18, 0.7)]


class Utahraptor(Dino):
	SPECIES = "Utahraptor"
	VARIANTS = ["Red", "Sand", "Brown", "Grey"]
	SIZE = ((2.2, 3.4), (14.5, 15.6), (6.5, 7.1))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-9.0, 4.5, 0.05, 0.05, 0.05), (-7.2, 4.56, 0.17, 0.18, 0.2), (-5.3, 4.58, 0.29, 0.31, 0.34), (-3.5, 4.56, 0.46, 0.46, 0.56),
		(-2.0, 4.5, 0.7, 0.6, 0.95), (-0.5, 4.44, 1.03, 0.84, 1.32), (0.9, 4.42, 1.24, 0.86, 1.58), (2.1, 4.55, 1.2, 0.78, 1.62),
		(2.95, 4.98, 0.92, 0.68, 1.24), (3.45, 5.5, 0.7, 0.6, 0.84), (3.8, 5.98, 0.57, 0.52, 0.64), (4.2, 6.28, 0.46, 0.42, 0.5), (4.6, 6.26, 0.34, 0.32, 0.38)]
	TAIL_CUTS = (4.5, 3.6, 2.7, 1.8, 0.9)
	FORE_CUTS = (5.6, 6.8, 8.0, 9.0, 10.0, 11.0)
	RIBS = (5.7, 7.7)
	HIND = dict(x=0.8, top=(0.0, 4.3), knee=(0.95, 2.85), ankle=(-0.42, 1.32), ball=(0.12, 0.28), ground=0.5, toe=0.4, soft=(0.28, 0.2, 0.12, 0.08))
	ARM = dict(top=(0.92, 2.6, 4.2), joint=(1.12, 2.02, 3.2), foot=tuple(WRIST), tip=tuple(WRIST + 0.7 * HAND), soft=0.12)
	HEAD_AT, TILT, HEAD_LONG = (4.05, 6.42), 9.0, 2.0
	LIP = [(0.76, -0.31), (0.95, -0.265), (1.3, -0.23), (1.7, -0.24), (2.1, -0.28)]
	JAW_AT = (0.18, -0.28)
	MOUTH_DEPTH, MOUTH_INSET = (0.13, 0.15), 0.2
	GAPE = 24
	MEAL = 0.08
	NOSTRILS = (0.19, 1.7, 0.12, 0.1, 0.045, -12)
	EYE_UV = (4.4, 3.2)
	EYE = dict(r=0.11, sink=0.78, origin=(0.02, 4.05 + 0.988 * 0.55 + 0.156 * 0.13, 6.42 - 0.156 * 0.55 + 0.988 * 0.13), aim=(1, 0.12, 0.06), gaze=(0.9, 0.42, 0.02))
	HEAD_LOOK = (0, 0.32, -0.12, 2.5)
	NECK = dict(at=(0, 3.4, 5.4), axis=(0, 0.6, 0.8), reach=1.3)
	VOXEL = 0.044
	LO, HI = (-1.9, -9.3, -0.1), (1.9, 6.5, 7.1)
	TOE, HEEL, SOLE = 0.85, -0.3, 0.95
	SNOUT_Y, SNOUT_MAX = 5.0, 0.2
	SCALE = 0.041
	TRIS = 5150
	GAIT = two_legs(4.3, walk=(30, 0.64, 0.62, 0.08), run=(18, 0.4, 0.74, 0.12), flee=(14, 0.33, 0.84, 0.15), track=0.05)
	M = dict(look=18, tail=3.5,
		walk=dict(bob=0.022, roll=3, yaw=4.5, sway=0.03, neck=-6, pump=2.5, tail=4),
		run=dict(bob=0.035, pitch=-4, neck=-24, head=-7, pump=3, tail=4, lift=-3, jaw=-5),
		flee=dict(bob=0.045, pitch=-7, neck=-32, head=-9, pump=3.5, tail=5, lift=-5, jaw=-10),
		graze=dict(hips=-25, chest=-8, neck=-58, head=46, crouch=0.14, bites=3, up=0.14),
		startle=dict(jump=0.12, crouch=0.09, pitch=9, neck=12, jaw=0.95),
		struggle=dict(back=0.08, crouch=0.1, pitch=10, thrash=21, step=0.15, tail=8),
		exhausted=dict(neck=-28, head=10))
	COATS = {
		"Red": dict(hide=rgb(164, 88, 54), back=rgb(118, 58, 38), belly=rgb(214, 178, 138), band=rgb(58, 32, 26), dark=rgb(44, 25, 20), rim=rgb(118, 58, 38), lid=rgb(152, 96, 64), iris=rgb(226, 160, 44), claw=rgb(46, 38, 34)),
		"Sand": dict(hide=rgb(188, 154, 106), back=rgb(150, 112, 70), belly=rgb(224, 206, 170), band=rgb(108, 72, 46), dark=rgb(64, 44, 32), rim=rgb(150, 112, 70), lid=rgb(178, 142, 100), iris=rgb(214, 146, 40), claw=rgb(62, 50, 42)),
		"Brown": dict(hide=rgb(134, 98, 68), back=rgb(62, 44, 33), belly=rgb(188, 160, 124), band=rgb(48, 34, 27), dark=rgb(34, 25, 20), rim=rgb(62, 44, 33), lid=rgb(138, 104, 74), iris=rgb(228, 172, 52), claw=rgb(44, 38, 34)),
		"Grey": dict(hide=rgb(124, 122, 118), back=rgb(42, 42, 45), belly=rgb(184, 178, 168), band=rgb(36, 36, 40), dark=rgb(26, 26, 29), rim=rgb(42, 42, 45), lid=rgb(124, 120, 114), iris=rgb(230, 178, 50), claw=rgb(38, 37, 38)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.2, "thighL": 0.3, "thighR": 0.3, "hamL": 0.26, "hamR": 0.26}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((1.0, 0.72), 0.62, (0.5, 0.31), (0.3, 0.26), flat=0.72, k=0.32, lean=0.3)
		H = self.HIND
		for s, sx in SIDES.items():
			w, a, x = self.leg_w("B" + s), self.arm_w(s), sx * H["x"]
			# The tail muscle that runs into the thigh, the kneecap and the heel.
			self.add("ham" + s, ell((sx * 0.52, -0.9, 4.1), (0.44, 1.05, 0.72), rot_x(14)), 0.4, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.0, 2.84), (0.33, 0.3, 0.42), rot_x(-15)), 0.25, w, "leg")
			self.add("heel" + s, ell((x, -0.5, 1.36), (0.22, 0.22, 0.28)), 0.14, w, "leg")
			self.add("shoulder" + s, ell((sx * 0.78, 2.5, 4.35), (0.4, 0.55, 0.72), rot_x(20)), 0.3, a, "torso", 0.15)
			self.sickle_toe(s, sx)
		self.toes("B", [(-3, 0.88), (22, 0.82)], (0.225, 0.15), k=0.07, claw=(0.32, 0.105), pad=(0.3, 0.36, 0.2))
		self.arm_parts((0.44, 0.27), (0.27, 0.17), k=0.25)
		self.hands()
		self.skull()

	def sickle_toe(self, s, sx):
		"""It turns half with the toes on the ground and half with the foot above them, so that neither runs into it."""
		x, half = sx * (self.HIND["x"] + SICKLE_X), {f"LegB{s}_Hock": 0.5, f"LegB{s}_Hoof": 0.5}
		a, b, c = ((x, *p) for p in TOE2)
		self.add("toe2a" + s, cone(a, b, 0.17, 0.145), 0.07, const_w(**half), "foot", 0.03)
		self.add("toe2b" + s, cone(b, c, 0.15, 0.165), 0.03, const_w(**half), "foot", 0.02)
		curve = smooth_path([(x, *p, r) for p, r in zip(SICKLE, (0.13, 0.135, 0.13, 0.12, 0.105, 0.085, 0.056, 0.0))], 11)
		pts = curve[:, :3]
		self.spike("sickle" + s, pts, curve[:, 3], half, self.claw_paint(pts[0], pts[-1]), 8, flat=((1, 0, 0), 0.68))

	def claw_paint(self, root, tip):
		root, tip = np.asarray(root, float), np.asarray(tip, float)

		def paint(P, N, C):
			t = seg_t(P, root, tip)
			c = mix(np.tile(C["claw"] * 0.85, (len(P), 1)), np.minimum(C["claw"] * 1.5, 1), smoothstep(0.1, 0.95, t))
			return c * (0.84 + 0.34 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		return paint

	def hands(self):
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(AHEAD, HAND), AHEAD, HAND], 1) * m[:, None]
			self.add("palm" + s, ell((WRIST + 0.14 * HAND) * m, (0.13, 0.22, 0.27), R), 0.08, w, "arm")
			for i, (at, splay, long, r, (cl, cr)) in enumerate(FINGERS):
				d = unit(HAND + splay * AHEAD)
				root = WRIST + 0.24 * HAND + at * AHEAD
				tip = root + d * long
				self.add(f"finger{s}{i}", cone(root * m, tip * m, r, r * 0.85), 0.03, w, "arm", 0.02)
				bend = unit(np.cross(np.cross(AHEAD, HAND), d))  # towards the palm's lower edge, the way the claws hook
				bend = bend if bend @ AHEAD < 0 else -bend
				pts = [(tip + d * cl * t + bend * 0.62 * cl * t * t) * m for t in (-0.12, 0.25, 0.55, 0.8, 1.0)]
				self.spike(f"nail{s}{i}", pts, (cr, cr * 0.96, cr * 0.74, cr * 0.42), f"LegF{s}_Hoof", self.claw_paint(pts[0], pts[-1]), 6)

	def head_box(self, name, c, half, rad, k, region="head"):
		def f(P):
			a, b = self.head_ab(P)
			return sd_roundbox(np.stack([P[:, 0], a, b], 1), np.array(c), np.array(half), rad)
		self.add(name, f, k, self.head_w, region)

	def head_tube(self, name, pts, rad, k, region="head"):
		"""A tube through the points (x, a, b) on both sides of the head."""
		for sx in (-1, 1):
			self.add(name, tube([self.hp(sx * x, a, b) for x, a, b in pts], rad), k, self.head_w, region)

	def skull(self):
		self.head("cranium", (0, 0.36, 0.03), (0.35, 0.56, 0.37), 0.2)
		# The snout: high all the way, flat-sided, cut off square in front.
		self.head_cone("snout", (0, 0.72, 0.04), (0, 1.5, 0.04), 0.34, 0.31, 0.14, squash=(0.74, 1.0))
		self.head_box("muzzle", (0, 1.6, 0.02), (0.215, 0.37, 0.3), 0.205, 0.1)
		self.head("nose", (0, 1.62, 0.3), (0.12, 0.24, 0.07), 0.08)
		# One ridge from the temple over the eye and down the edge of the snout.
		self.head_tube("brow", [(0.16, -0.22, 0.02), (0.26, 0.2, 0.22), (0.292, 0.58, 0.28), (0.23, 0.92, 0.295), (0.16, 1.3, 0.27), (0.11, 1.6, 0.2)],
			(0.1, 0.1, 0.09, 0.075, 0.058, 0.05), 0.12)
		# The cheekbone under the eye, and the upper jaw running out of it.
		self.head_tube("cheek", [(0.27, 0.1, -0.1), (0.3, 0.45, -0.16), (0.235, 0.85, -0.18), (0.165, 1.25, -0.15), (0.12, 1.75, -0.15)], (0.12, 0.12, 0.11, 0.095, 0.08), 0.08)
		self.head("jawmuscle", (0.27, 0.24, -0.33), (0.18, 0.3, 0.3), 0.1, pair=True, rot=-14)
		# The lower jaw: deep under the cheek, tapering to a firm chin.
		self.head_tube("ramus", [(0.17, 0.2, -0.4), (0.175, 0.52, -0.475), (0.15, 0.92, -0.465), (0.108, 1.35, -0.415), (0.08, 1.7, -0.4)], (0.16, 0.19, 0.175, 0.148, 0.135), 0.08, "jaw")
		self.head("chin", (0, 1.7, -0.4), (0.2, 0.27, 0.16), 0.08, "jaw")

	def sdf(self, P):
		"""The hollow of the skull's big window between eye and nostril, shallow under the skin."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.25)[0]
		a, b = self.head_ab(P[m])
		d[m] += 0.03 * smoothstep(1.0, 0.1, np.hypot((a - 1.02) / 0.32, (b - 0.09) / 0.17)) * smoothstep(0.05, 0.15, np.abs(P[m, 0]))
		return d

	def extras(self):
		"""Strong, bent back, few and well apart; the front ones of the lower jaw lean forward."""
		size = lambda q: 0.1 + 0.05 * math.sin(math.pi * min(1.0, 1.25 * q))
		self.teeth(True, [0.26, 0.39, 0.52, 0.65, 0.77, 0.89], size, 0.034, inset=0.07, lean=0.45, n=5)
		self.teeth(False, [0.33, 0.46, 0.59, 0.71], 0.105, 0.03, inset=0.06, lean=0.4, n=5)
		self.teeth(False, [0.8, 0.91], 0.1, 0.029, inset=0.06, lean=-0.35, n=5)
		self.tongue(0.85, 1.6, 0.12)

	def body_mesh(self):
		"""Thinning out folds a few triangles over on arms and feet. There the points are smoothed and put back on the surface;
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
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01)
		for _ in range(12):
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

	def detail(self, P):
		"""Hands and feet are thin and keep more of their triangles, and so do the crook of the elbow, the shin and the heel,
		and the head as far back as the nape."""
		m = np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)
		hand = smoothstep(1.2, 0.8, _len(P - (WRIST + 0.4 * HAND) * m))
		elbow = smoothstep(0.75, 0.45, _len(P - np.array(self.ARM["joint"]) * m))
		foot = np.maximum(smoothstep(1.1, 0.7, P[:, 2]), 0.45 * smoothstep(3.2, 2.7, P[:, 2]) * (P[:, 1] < 1.5))
		crown = smoothstep(1.5, 1.2, _len(P - self.hp(0, 0.95, 0)))
		a, b = self.head_ab(P)
		edge = np.maximum(smoothstep(1.35, 1.6, a), smoothstep(0.1, 0.25, b) * smoothstep(0.14, 0.24, np.abs(P[:, 0]))) * (a > -0.1)  # tip of the snout, brow
		return np.minimum(super().detail(P), 1 - 0.75 * crown) * (1 - 0.5 * edge) * (1 - 0.6 * np.maximum.reduce([hand, elbow, foot]))

	# -- colours --
	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			face = self.face(P)
			h = h + (b / 0.4 - h) * face
			return h, smoothstep(0.0, 0.5, self.trunk(P)) * ~np.isin(region, ["head", "jaw"]) * (1 - face)
		return self.once("heights", P, f)

	def face(self, P):
		"""0 on the neck, 1 on the head, without an edge between them."""
		a, _ = self.head_ab(P)
		return smoothstep(-0.25, 0.4, a) * smoothstep(1.75, 1.35, _len(P - self.hp(0, 1.2, -0.05)))

	def pattern(self, P, N, region, C):
		h, limb = self.heights(P, region)
		wob = self.once("wob", P, lambda: fbm(P, 0.85, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.4, 3, 2) - 0.5)
		x, y, z = P.T
		a, b = self.head_ab(P)
		face = self.face(P)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], smoothstep(-0.05, 0.85, h + 0.8 * wob + 0.4 * wild) * (1 - 0.6 * limb))
		# Saddle bands: broad over the back, running out to a point down the flanks and the thigh.
		lay = y + 0.35 * h + 0.9 * wob + 0.25 * wild
		width = np.clip(0.62 * smoothstep(-0.75, 0.7, h + 0.5 * wild), 0.02, 1)
		dark = bands(lay, 1.25, width, 0.22) * smoothstep(-0.55, 0.0, h) * smoothstep(4.3, 3.6, y) * smoothstep(0.55, 0.15, limb)
		cloud = smoothstep(0.02, 0.2, self.once("cloud2", P, lambda: fbm(P, 0.6, 4, 9) - 0.5) + 0.18 * h) * smoothstep(-0.8, 0.0, h)
		plain = smoothstep(-0.15, 0.55, h + 0.6 * wob + 0.3 * wild) * (1 - limb)
		k = dict(Red=dark, Sand=0.8 * cloud, Brown=0.45 * dark, Grey=0.9 * plain)[self.colour]
		col = mix(col, C["band"], 0.85 * k * (1 - face))
		low = smoothstep(-0.12, -0.78, h + 0.6 * wob + 0.25 * wild)
		col = mix(col, C["belly"], 0.9 * low * (1 - limb) * (1 - 0.35 * face) + 0.55 * inner * limb * smoothstep(0.9, 1.8, z))
		# The face: dark over nose and crown and through the eye, pale lips and throat.
		mask = smoothstep(0.06, 0.26, b + 0.12 * wild) * face
		eye = np.exp(-((b - 0.13) / 0.13) ** 2) * smoothstep(1.15, 0.7, a) * face
		col = mix(col, C["band"], np.maximum(0.5 * mask, 0.6 * eye))
		col = mix(col, C["band"], 0.6 * smoothstep(1.3, 0.2, z + 0.8 * wob) * np.isin(region, ["leg", "foot"]))
		col = mix(col, C["band"], 0.55 * smoothstep(0.5, 1.1, seg_t(np.abs(P * (1, 0, 0)) + P * (0, 1, 1), np.array(self.ARM["joint"]), WRIST + 0.3 * HAND)) * (region == "arm"))
		return col * (1 + 0.3 * wob + 0.24 * wild)[:, None]

	def paint(self, P, N, region, variant):
		self.colour = variant
		return super().paint(P, N, region, variant)

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Graze":  # tears each mouthful loose with a jerk of the head; the tail stays near level
			A["Head"][1] += 6 * s(6) * max(0.0, s(3)) ** 2
			for i, k in enumerate((0.4, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
			self.arms(A, fore=22, hand=10)  # folded up under the chest, clear of the ground
		elif clip == "Struggle":  # the arms claw at the rope
			for q, sx in SIDES.items():
				A[f"LegF{q}_Upper"][0] += 12 * sx * s(1)
				A[f"LegF{q}_Hoof"][0] += 14 * s(2, 0.3)

	def self_check(self, clips=None, every=1):
		"""The base takes a point for inside when the nearest triangle faces away, which goes wrong in front of a fingertip or
		a toe: the nearest spot there is an edge between faces. So the claws are tested here by winding number, and so are
		hands, feet and shins, which the base leaves out."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super().self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		hard = np.array([k >= PIECE and names[k - PIECE].startswith(("claw", "nail", "sickle")) for k in self.kind])
		hard[hard] = self.sdf(rest[hard]) > 0.05  # not the roots, which sit in the finger's own skin
		elbow = np.array(self.ARM["joint"])
		q = np.abs(rest * (1, 0, 0)) + rest * (0, 1, 1)
		limb = (region == "arm") & (seg_t(q, elbow, WRIST) > 0.5) | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 1.5) & (rest[:, 2] > 0.1)
		idx = np.nonzero(hard | limb)[0]
		part = lambda i: names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else str(region[i])

		def inside(V):
			"""The points of idx that lie inside the skin; those of the skin itself are first moved a little outwards."""
			tri = V[F]
			n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
			nv = np.zeros_like(V)
			for k in range(3):
				np.add.at(nv, F[:, k], n)
			P = V[idx] + 0.02 * nv[idx] / np.maximum(_len(nv[idx]), 1e-9)[:, None] * limb[idx][:, None]
			a, b, c = (tri[None, :, k].astype(np.float32) - P[:, None].astype(np.float32) for k in range(3))
			la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
			det = (a * np.cross(b, c)).sum(-1)
			den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
			w = np.arctan2(det, den).sum(1) / TAU
			return idx[np.abs(w) > 0.6]
		idx = np.setdiff1d(idx, inside(rest))  # points in the notch between two fingers touch the next one
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				for i in inside(self.pose_verts(clip, f)):
					hits.setdefault(part(i), []).append(f)
			for n, fs in hits.items():
				bad.append(f"{clip}: {n} is inside the body in frames {sorted(set(fs))}")
		print("\n".join("  WRONG " + b for b in bad) if bad else f"  {len(idx)} points of claws, hands, shins and feet stay outside the skin", flush=True)
		return bad


if __name__ == "__main__":
	main(Utahraptor)
