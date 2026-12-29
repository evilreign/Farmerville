"""Farmerville Utahraptor generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/utahraptor.py --preview     # options in zone6_common.py and dino_common.py

The giant among the raptors, after the pictures the owner chose: a coat of short feathers over body, neck and thighs, a
fringe of broad feathers along the forearms and down both sides of the tail, and bare skin on snout, hands, shins and feet.
A long, low, wedge-shaped head on a thick neck, a round yellow or orange eye, a barrel of a chest, massive thighs, three
hooked claws a hand and a stiff tail as long as the rest of it. It walks on its third and fourth toes; the second is held
up off the ground and carries the huge sickle claw.
16 studs long with its feathers, 4.3 at the hip joint, 5.1 at the back, 6.9 at the crown.

Clips (24 fps): Idle 72, Walk 30, Run 18, Graze 96 (tears at something on the ground), Startle 33, Flee 14, Struggle 24,
Exhausted 72, Squint 48.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_eyes import paint_eyes  # noqa: E402
from velociraptor import join_lips  # noqa: E402
from zone4_common import strokes  # noqa: E402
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
	VARIANTS = ["Brown", "Sand", "Red", "Grey"]
	SIZE = ((2.2, 3.4), (15.4, 16.6), (6.5, 7.1))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-9.0, 4.12, 0.05, 0.05, 0.05), (-7.2, 4.42, 0.19, 0.2, 0.22), (-5.3, 4.56, 0.33, 0.35, 0.4), (-3.5, 4.56, 0.46, 0.46, 0.56),
		(-2.0, 4.5, 0.7, 0.6, 0.95), (-0.5, 4.44, 1.03, 0.84, 1.32), (0.9, 4.42, 1.24, 0.86, 1.58), (2.1, 4.55, 1.2, 0.78, 1.62),
		(2.95, 4.98, 0.98, 0.74, 1.3), (3.45, 5.48, 0.8, 0.7, 0.96), (3.8, 5.94, 0.68, 0.6, 0.78), (4.2, 6.25, 0.54, 0.46, 0.6), (4.6, 6.24, 0.38, 0.32, 0.42)]
	TAIL_CUTS = (4.5, 3.6, 2.7, 1.8, 0.9)
	FORE_CUTS = (5.6, 6.8, 8.0, 9.0, 10.0, 11.0)
	RIBS = (5.7, 7.7)
	HIND = dict(x=0.8, top=(0.0, 4.3), knee=(0.95, 2.85), ankle=(-0.42, 1.32), ball=(0.12, 0.28), ground=0.5, toe=0.4, soft=(0.28, 0.2, 0.12, 0.08))
	ARM = dict(top=(0.92, 2.6, 4.2), joint=(1.12, 2.02, 3.2), foot=tuple(WRIST), tip=tuple(WRIST + 0.7 * HAND), soft=0.12)
	HEAD_AT, TILT, HEAD_LONG = (4.05, 6.42), 9.0, 2.3
	LIP = [(0.7, -0.32), (0.95, -0.285), (1.35, -0.25), (1.8, -0.26), (2.3, -0.3)]
	JAW_AT = (0.18, -0.28)
	MOUTH_DEPTH, MOUTH_INSET = (0.13, 0.15), 0.2
	GAPE = 24
	MEAL = 0.08
	NOSTRILS = (0.16, 1.98, 0.03, 0.08, 0.04, -14)
	EYE_UV = (4.4, 3.2)
	LID = dict(open=40, low=-50, close=34, low_close=38, angry=17)
	IRIS, PUPIL, SLIT = 60, 22, 1.0  # a bird of prey's: round, yellow to orange, with a small pupil
	EYE = dict(r=0.128, sink=0.72, origin=(0.02, 4.05 + 0.988 * 0.55 + 0.156 * 0.13, 6.42 - 0.156 * 0.55 + 0.988 * 0.13), aim=(1, 0.12, 0.06), gaze=(0.9, 0.42, 0.02))
	HEAD_LOOK = (0, 0.32, -0.12, 2.5)
	NECK = dict(at=(0, 3.4, 5.4), axis=(0, 0.6, 0.8), reach=1.3)
	VOXEL = 0.044
	LO, HI = (-1.9, -9.3, -0.1), (1.9, 6.8, 7.2)
	TOE, HEEL, SOLE = 0.85, -0.3, 0.95
	SNOUT_Y, SNOUT_MAX = 5.0, 0.2
	SCALE = 0.041
	TRIS = 4080
	GAIT = two_legs(4.3, walk=(30, 0.64, 0.62, 0.08), run=(18, 0.4, 0.74, 0.12), flee=(14, 0.33, 0.84, 0.15), track=0.05)
	M = dict(look=18, tail=3.5,
		walk=dict(bob=0.022, roll=3, yaw=4.5, sway=0.03, neck=-6, pump=2.5, tail=4),
		run=dict(bob=0.035, pitch=-4, neck=-24, head=-7, pump=3, tail=4, lift=-3, jaw=-5),
		flee=dict(bob=0.045, pitch=-7, neck=-32, head=-9, pump=3.5, tail=5, lift=-5, jaw=-10),
		graze=dict(hips=-25, chest=-8, neck=-58, head=46, crouch=0.14, bites=3, up=0.14),
		startle=dict(jump=0.12, crouch=0.09, pitch=9, neck=12, jaw=0.95),
		struggle=dict(back=0.08, crouch=0.1, pitch=10, thrash=21, step=0.15, tail=8),
		exhausted=dict(neck=-28, head=10))
	# bare: snout, foot: hands, shins and feet, wing: the two colours of the long feathers
	COATS = {
		"Brown": dict(hide=rgb(142, 100, 68), back=rgb(100, 70, 50), belly=rgb(222, 206, 162), band=rgb(54, 44, 38), dark=rgb(38, 30, 28), rim=rgb(112, 92, 72), lid=rgb(98, 92, 84), iris=rgb(238, 178, 26),
			claw=rgb(150, 148, 146), bare=rgb(94, 98, 103), foot=rgb(92, 97, 103), wing=(rgb(62, 48, 42), rgb(216, 198, 158))),
		"Sand": dict(hide=rgb(196, 156, 92), back=rgb(172, 128, 70), belly=rgb(216, 206, 186), band=rgb(46, 42, 40), dark=rgb(34, 30, 28), rim=rgb(60, 52, 46), lid=rgb(72, 60, 50), iris=rgb(226, 118, 34),
			claw=rgb(150, 122, 92), bare=rgb(182, 154, 112), foot=rgb(74, 56, 46), wing=(rgb(60, 48, 42), rgb(148, 114, 80))),
		"Red": dict(hide=rgb(180, 122, 88), back=rgb(142, 84, 60), belly=rgb(206, 180, 150), band=rgb(94, 52, 40), dark=rgb(44, 30, 26), rim=rgb(110, 92, 80), lid=rgb(112, 92, 80), iris=rgb(222, 150, 40),
			claw=rgb(50, 42, 40), bare=rgb(142, 136, 126), foot=rgb(112, 98, 88), wing=(rgb(98, 54, 40), rgb(196, 150, 110))),
		"Grey": dict(hide=rgb(128, 126, 122), back=rgb(66, 66, 70), belly=rgb(196, 190, 178), band=rgb(38, 38, 43), dark=rgb(26, 26, 29), rim=rgb(48, 48, 52), lid=rgb(74, 72, 72), iris=rgb(236, 190, 52),
			claw=rgb(38, 37, 38), bare=rgb(76, 76, 80), foot=rgb(62, 62, 66), wing=(rgb(44, 44, 50), rgb(186, 182, 172))),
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
		"""Low and long: a wedge that sinks in one line from the crown to a blunt, rounded tip."""
		self.head("cranium", (0, 0.32, 0.03), (0.41, 0.6, 0.42), 0.24)
		self.head_cone("snout", (0, 0.72, 0.03), (0, 1.75, -0.04), 0.37, 0.28, 0.14, squash=(0.74, 1.0))
		self.head_box("muzzle", (0, 1.86, -0.04), (0.2, 0.35, 0.255), 0.19, 0.12)
		# One ridge from the temple over the eye and down the edge of the snout.
		self.head_tube("brow", [(0.18, -0.22, 0.04), (0.29, 0.2, 0.25), (0.345, 0.58, 0.305), (0.265, 0.95, 0.275), (0.17, 1.4, 0.18), (0.115, 1.8, 0.09)],
			(0.1, 0.1, 0.092, 0.075, 0.058, 0.05), 0.12)
		# The cheekbone under the eye, and the upper jaw running out of it.
		self.head_tube("cheek", [(0.28, 0.1, -0.1), (0.31, 0.45, -0.16), (0.24, 0.9, -0.19), (0.17, 1.4, -0.17), (0.125, 2.0, -0.18)], (0.13, 0.13, 0.11, 0.095, 0.08), 0.08)
		self.head("jawmuscle", (0.27, 0.22, -0.34), (0.22, 0.36, 0.34), 0.14, pair=True, rot=-14)
		# The lower jaw: deep under the cheek, tapering to a firm chin.
		self.head_tube("ramus", [(0.18, 0.2, -0.42), (0.18, 0.52, -0.5), (0.155, 0.97, -0.485), (0.11, 1.5, -0.43), (0.08, 1.95, -0.415)], (0.17, 0.2, 0.17, 0.14, 0.12), 0.08, "jaw")
		self.head("chin", (0, 1.9, -0.42), (0.19, 0.28, 0.16), 0.08, "jaw")

	def sdf(self, P):
		"""The hollow of the skull's big window between eye and nostril, shallow under the skin."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.25)[0]
		a, b = self.head_ab(P[m])
		d[m] += 0.03 * smoothstep(1.0, 0.1, np.hypot((a - 1.12) / 0.38, (b - 0.05) / 0.15)) * smoothstep(0.05, 0.15, np.abs(P[m, 0]))
		return d

	# -- feathers --
	def feather(self, name, root, way, face, long, wide, bone, sag=0.25, tone=1.0, bars=True):
		"""A broad, flat feather from root along way, its flat side towards face, sinking a little and ending in a point."""
		way = unit(way)
		face = unit(np.asarray(face, float) - (np.asarray(face, float) @ way) * way)
		pts = [root + way * long * t - np.array([0, 0, sag * long * t * t]) for t in (0.0, 0.35, 0.78, 1.0)]
		across = np.cross(way, face)

		def paint(P, N, C):
			t = seg_t(P, pts[0], pts[-1])
			off = np.abs((P - pts[0]) @ across) / wide
			dark, pale = C["wing"]
			c = np.tile(dark if bars else C["back"], (len(P), 1)) * tone
			if bars:  # one wide pale band, and the dark tip
				c = mix(c, pale, 0.9 * smoothstep(0.42, 0.5, t + 0.1 * off) * smoothstep(0.82, 0.74, t + 0.1 * off))
			barb = strokes(P, N, np.tile(way, (len(P), 1)) + 0.7 * across * np.sign((P - pts[0]) @ across)[:, None], 0.2, 0.025)
			c = c * (1 + 0.16 * barb + 0.1 * smoothstep(0.0, 0.9, N[:, 2]))[:, None]
			return mix(c, c * 0.62, 0.8 * smoothstep(0.14, 0.05, off))  # the shaft
		self.spike(name, pts, (0.4 * wide, wide, 0.86 * wide), bone, paint, 4, flat=(face, 0.2), uv=0.6)

	def skin_at(self, p, sink=0.05):
		"""The nearest point of the skin, a little under it, and the way out."""
		p = np.asarray(p, float)
		for _ in range(12):
			g = np.array([(self.sdf((p + e)[None]) - self.sdf((p - e)[None]))[0] for e in 1e-3 * np.eye(3)]) / 2e-3
			p = p - self.sdf(p[None])[0] * unit(g)
		return p - sink * unit(g), unit(g)

	def bone_at(self, p):
		"""The bones that carry the trunk at p."""
		w = {n: float(v[0]) for n, v in self.axis_w(np.asarray(p, float)[None]).items() if v[0] > 0.02}
		return {n: v / sum(w.values()) for n, v in w.items()}

	def plumage(self):
		el = np.array(self.ARM["joint"], float)
		for s, sx in SIDES.items():
			m = np.array([sx, 1, 1])
			# The wing: long feathers along the outer edge of forearm and hand, short ones over their roots.
			for i in range(8):
				t = i / 7
				p = el + (WRIST + 0.12 * HAND - el) * t + np.array([0.1, 0, -0.1])
				way = unit(np.array([0.3 - 0.12 * t, -0.95 + 0.75 * t, -0.62 - 0.35 * t]))
				self.feather(f"wing{s}{i}", p * m, way * m, np.array([1.0, 0.1, 0.25]) * m, 0.78 + 0.4 * math.sin(math.pi * (0.2 + 0.62 * t)), 0.17, f"LegF{s}_Lower", 0.12, 1.0 - 0.1 * (i % 2))
			for i in range(5):
				t = (i + 0.5) / 5
				p = el + (WRIST - el) * t + np.array([0.17, 0, -0.03])
				way = unit(np.array([0.34 - 0.1 * t, -0.95 + 0.6 * t, -0.6 - 0.2 * t]))
				self.feather(f"covert{s}{i}", p * m, way * m, np.array([1.0, 0.1, 0.25]) * m, 0.58, 0.15, f"LegF{s}_Lower", 0.1, 1.05, bars=False)
			# The tail's fringe: broad feathers down each side, longer towards the end.
			for i in range(11):
				t = i / 10
				y = -4.0 - 4.6 * t
				k = np.interp(y, [q[0] for q in self.SPINE], [q[1] for q in self.SPINE])
				p, _ = self.skin_at((sx * 0.6, y, k - 0.03))
				self.feather(f"tail{s}{i}", p, (sx * (0.44 - 0.2 * t), -1.0, -0.12), (0, 0.1, 1), 1.0 + 0.4 * t, 0.2, self.bone_at(p), 0.08, 1.0 - 0.1 * (i % 2))
		self.feather("tailend", np.array([0, -8.75, 4.17]), (0, -1, -0.16), (0, 0.1, 1), 1.2, 0.17, "Tail5", 0.08)

	def extras(self):
		self.plumage()
		# Teeth: strong, bent back, few and well apart; the front ones of the lower jaw lean forward.
		size = lambda q: 0.1 + 0.05 * math.sin(math.pi * min(1.0, 1.25 * q))
		self.teeth(True, [0.26, 0.39, 0.52, 0.65, 0.77, 0.89], size, 0.034, inset=0.07, lean=0.45, n=5)
		self.teeth(False, [0.33, 0.46, 0.59, 0.71], 0.105, 0.03, inset=0.06, lean=0.4, n=5)
		self.teeth(False, [0.8, 0.91], 0.1, 0.029, inset=0.06, lean=-0.35, n=5)
		self.tongue(0.85, 1.85, 0.11)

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

	def cut_mouth(self, V, F):
		return join_lips(self, *super().cut_mouth(V, F))

	def detail(self, P):
		"""Hands and feet are thin and keep more of their triangles, and so do the crook of the elbow, the shin and the heel,
		and the head as far back as the nape."""
		m = np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1)
		hand = smoothstep(1.2, 0.8, _len(P - (WRIST + 0.4 * HAND) * m))
		elbow = smoothstep(0.75, 0.45, _len(P - np.array(self.ARM["joint"]) * m))
		foot = np.maximum(smoothstep(1.1, 0.7, P[:, 2]), 0.45 * smoothstep(3.2, 2.7, P[:, 2]) * (P[:, 1] < 1.5))
		crown = smoothstep(1.7, 1.4, _len(P - self.hp(0, 1.1, 0)))
		a, b = self.head_ab(P)
		edge = np.maximum(smoothstep(1.6, 1.85, a), smoothstep(0.1, 0.25, b) * smoothstep(0.14, 0.24, np.abs(P[:, 0]))) * (a > -0.1)  # tip of the snout, brow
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
		return smoothstep(-0.25, 0.4, a) * smoothstep(1.95, 1.55, _len(P - self.hp(0, 1.35, -0.05)))

	def down_at(self, P, N, region):
		"""(how feathered, the strands) at each point: bare on snout, hands, shins and feet, with a ragged edge."""
		def f():
			_, A, _ = self.lie(P, region)
			limb = np.isin(region, ["leg", "foot", "arm"])
			flow = np.where(limb[:, None], A + np.array([0, -0.45, -0.35]), -A + np.array([0, 0, -0.3]))
			fine, lock = strokes(P, N, flow, 0.19, 0.026), strokes(P + 7.3, N, flow, 0.5, 0.075)
			a, b = self.head_ab(P)
			hand = seg_t(np.abs(P * (1, 0, 0)) + P * (0, 1, 1), np.array(self.ARM["joint"]), WRIST + 0.3 * HAND)
			on = np.where(np.isin(region, ["head", "jaw"]), 0.62 - a - 0.25 * b, np.where(region == "arm", 0.5 * (0.8 - hand), np.where(np.isin(region, ["leg", "foot"]), 0.6 * (P[:, 2] - 1.95), 1.0)))
			return smoothstep(-0.09, 0.09, on + 0.07 * lock + 0.04 * fine), fine, lock
		return self.once("down", P, f)

	def hide(self, P, N, region, C, col):
		"""Scales where the skin is bare, elsewhere short feathers: fine strands over broad locks, dark between, pale at the tips."""
		on, fine, lock = self.down_at(P, N, region)
		cloud = self.once("cloud3", P, lambda: fbm(P, 1.4, 4, 21) - 0.5)
		h = 0.55 * fine + 0.6 * lock
		c = col * (1 + 0.3 * cloud + 0.26 * h)[:, None]
		c = mix(c, C["dark"], 0.3 * smoothstep(-0.25, -0.95, h))
		c = mix(c, np.minimum(c * 1.28 + 0.02, 1), 0.5 * smoothstep(0.4, 0.95, h))
		return np.clip(mix(super().hide(P, N, region, C, col), c, on), 0, 1)

	def pattern(self, P, N, region, C):
		h, limb = self.heights(P, region)
		wob = self.once("wob", P, lambda: fbm(P, 0.85, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.4, 3, 2) - 0.5)
		on, fine, lock = self.down_at(P, N, region)
		x, y, z = P.T
		a, b = self.head_ab(P)
		face = self.face(P)
		h = h + 0.12 * lock  # the edges of all markings follow the feathers
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], smoothstep(-0.05, 0.85, h + 0.8 * wob + 0.4 * wild) * (1 - 0.6 * limb))
		lay = y + 0.35 * h + 0.9 * wob + 0.25 * wild + 0.05 * lock
		top = bands(lay, 1.3, np.clip(0.6 * smoothstep(0.1, 0.9, h + 0.5 * wild), 0.02, 1), 0.22) * smoothstep(0.05, 0.5, h)
		broken = smoothstep(0.34, 0.5, self.once("cloud2", P, lambda: fbm(P * (1, 0.8, 1), 1.0, 3, 9)))
		streak = bands(lay, 0.95, np.clip(0.55 * smoothstep(-0.8, 0.6, h + 0.6 * wild), 0.02, 1), 0.18) * smoothstep(-0.7, -0.1, h) * broken
		plain = smoothstep(-0.15, 0.55, h + 0.6 * wob + 0.3 * wild) * (1 - limb)
		k = dict(Brown=0.85 * top, Sand=0.95 * streak * (1 - 0.35 * limb), Red=0.5 * smoothstep(0.35, 0.95, h + 0.5 * wob), Grey=0.9 * plain)[self.colour]
		col = mix(col, C["band"], 0.9 * k * (1 - face) * smoothstep(0.6, 0.3, limb * (self.colour != "Sand")))
		low = smoothstep(-0.12, -0.78, h + 0.5 * wob + 0.25 * wild)
		col = mix(col, C["belly"], 0.92 * low * (1 - limb) + 0.5 * inner * limb * smoothstep(1.8, 2.6, z))
		# The face: a dark crown, the bare snout in its own colour, paler at the jaw, and a dark stroke before and behind the eye.
		col = mix(col, C["band"], 0.7 * smoothstep(0.16, 0.36, b + 0.12 * wild) * face * on)
		bare = (1 - on) * np.isin(region, ["head", "jaw"])
		snout = mix(np.tile(C["bare"], (len(P), 1)), C["belly"], 0.45 * smoothstep(-0.12, -0.4, b + 0.1 * wild))
		snout = mix(snout, C["band"], 0.35 * smoothstep(0.12, 0.3, b + 0.12 * wild))
		col = mix(col, snout, bare)
		line = 0.13 - 0.12 * np.maximum(a - 0.55, 0) - 0.3 * np.maximum(0.45 - a, 0)
		col = mix(col, C["band"], 0.72 * smoothstep(0.1, 0.03, np.abs(b - line + 0.08 * wild)) * smoothstep(1.35, 0.8, a) * smoothstep(-0.1, 0.3, a) * face)
		col = mix(col, C["foot"], (1 - on) * np.isin(region, ["leg", "foot", "arm"]))
		return col * (1 + 0.26 * wob + 0.2 * wild)[:, None]

	def paint_all(self, raster, variant):
		iris = self.COATS[variant]["iris"]
		return paint_eyes(self, super().paint_all(raster, variant), raster, iris, np.minimum(iris * 1.12, 1), iris * (0.72, 0.5, 0.4))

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
			self.arms(A, fore=27, hand=17)  # folded up under the chest, clear of the ground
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
		t = seg_t(q, elbow, WRIST)
		near = _len(q - elbow - t[:, None] * (WRIST - elbow)) < 0.36  # not the shoulder above it, which is a part of the flank
		limb = (region == "arm") & (t > 0.5) & near | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 1.5) & (rest[:, 2] > 0.1)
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
