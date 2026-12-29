"""Farmerville pachycephalosaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/pachycephalosaurus.py --preview     # options in zone6_common.py and dino_common.py

After the pictures the owner chose: a high, round dome of old bone that stands on the skull like a ball, with a close ring
of sharp spikes round its foot, big ones behind and smaller ones along the brow; a short, deep face that points down to a
blunt beak; a thick neck carried low, a deep body with its back arched over the hips, a heavy tapering tail, strong
wrinkled legs, and real curved claws on three thick digits a hand and three toes a foot, with a small first toe.
"""

from __future__ import annotations

import math
import os
import sys
from collections import defaultdict

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from dino_common import (MOUTH, PIECE, SIDES, TAU, Dino, Trunk, _len, bands, cone, ell, fbm, gait, main, mix, noise3, rgb, rot_x, seg_t, smoothstep, spline,  # noqa: E402
	two_legs, unit)
from dino_eyes import paint_eyes  # noqa: E402
from velociraptor import closed_skin, fit_lining  # noqa: E402

# The right hand: palm inwards, so the fingers lie one below the other, the thumb in front.
WRIST = np.array([0.8, 3.12, 2.78])
HAND = unit((-0.05, 0.86, -0.5))  # the way the fingers point
AHEAD = unit((0.0, 0.5, 0.86))  # across the palm, towards the thumb
# Three thick digits, thumb side first: place across the palm, splay towards the thumb, length, radius
FINGERS = [(0.18, 0.42, 0.3, 0.115), (0.0, 0.0, 0.38, 0.12), (-0.18, -0.42, 0.3, 0.112)]

# Skull and dome in head coordinates: (a, b, half width, height above b, depth below b).
FACE = [(-0.12, 0.04, 0.42, 0.38, 0.48), (0.16, 0.0, 0.5, 0.42, 0.45), (0.48, 0.02, 0.5, 0.43, 0.42), (0.78, 0.05, 0.43, 0.42, 0.37), (1.04, 0.06, 0.335, 0.36, 0.33),
	(1.24, 0.04, 0.275, 0.29, 0.3), (1.39, 0.0, 0.235, 0.235, 0.235, 2.2), (1.49, -0.045, 0.19, 0.18, 0.165, 2.1), (1.56, -0.09, 0.125, 0.11, 0.095), (1.6, -0.12, 0.055, 0.05, 0.045)]
# The dome sits on the skull like a ball: widest above its foot, so a crease runs round under it.
DOME = [(0.17 - 0.69 * math.cos(q), 0.66, 0.59 * math.sin(q), 0.63 * math.sin(q), 0.52 * math.sin(q)) for q in np.radians((10, 26, 45, 68, 90, 112, 135, 154, 170))]


def crown():
	"""The spikes of the head, right side: root (x, a, b), direction (x, a, b), length, radius. They stand foot to foot all the
	way round the bottom of the dome: a double row of big ones behind, then one row that follows the brow, smaller and
	smaller, down to the nose."""
	out = []
	for deg, long, r in ((9, 0.44, 0.125), (29, 0.47, 0.13), (49, 0.45, 0.125), (69, 0.38, 0.115), (88, 0.31, 0.1)):
		q = math.radians(deg)
		out.append(((0.6 * math.sin(q), 0.14 - 0.66 * math.cos(q), 0.33 + 0.1 * deg / 90), (math.sin(q), -0.95 * math.cos(q), 0.3), long, r))
	for deg, long, r in ((19, 0.33, 0.11), (40, 0.34, 0.11), (61, 0.27, 0.095)):
		q = math.radians(deg)
		out.append(((0.55 * math.sin(q), 0.13 - 0.6 * math.cos(q), 0.12 + 0.1 * deg / 90), (math.sin(q), -0.9 * math.cos(q), -0.15), long, r))
	for x, a, b, long, r in ((0.53, 0.33, 0.45, 0.26, 0.09), (0.5, 0.49, 0.485, 0.23, 0.08), (0.46, 0.64, 0.5, 0.2, 0.072), (0.4, 0.78, 0.49, 0.18, 0.065), (0.325, 0.9, 0.46, 0.155, 0.058), (0.25, 1.01, 0.425, 0.135, 0.05)):
		out.append(((x, a, b), (0.9, 0.25 * a, 0.55), long, r))
	return out


SPIKES = crown()


class Pachycephalosaurus(Dino):
	SPECIES = "Pachycephalosaurus"
	VARIANTS = ["Sandy", "Blue", "Clay", "Moss"]
	SPINE = [(-5.75, 4.12, 0.08, 0.08, 0.08), (-4.6, 4.2, 0.2, 0.21, 0.23), (-3.3, 4.26, 0.42, 0.44, 0.52), (-2.0, 4.3, 0.72, 0.72, 0.9),
		(-0.9, 4.32, 1.02, 0.96, 1.2), (0.1, 4.3, 1.22, 1.06, 1.42), (1.1, 4.22, 1.24, 1.0, 1.5), (2.0, 4.15, 1.08, 0.9, 1.34),
		(2.75, 4.15, 0.84, 0.77, 1.06), (3.4, 4.28, 0.66, 0.66, 0.84), (3.88, 4.46, 0.56, 0.57, 0.7), (4.25, 4.64, 0.5, 0.49, 0.6), (4.6, 4.78, 0.44, 0.38, 0.5)]
	TAIL_CUTS = (4.2, 3.4, 2.6, 1.8, 0.9)
	FORE_CUTS = (5.6, 6.7, 8.0, 9.0, 10.0, 11.4)
	RIBS = (5.3, 7.9)
	HIND = dict(x=0.8, top=(-0.1, 4.0), knee=(0.66, 2.5), ankle=(-0.32, 1.18), ball=(0.12, 0.29), ground=0.52, toe=0.34, soft=(0.28, 0.2, 0.12, 0.08))
	ARM = dict(top=(0.7, 2.75, 3.75), joint=(0.84, 2.3, 2.98), foot=tuple(WRIST), tip=tuple(WRIST + 0.42 * HAND), soft=0.1)
	HEAD_AT, TILT, HEAD_LONG = (4.6, 4.92), 43.0, 1.6
	LIP = [(0.98, -0.14), (1.12, -0.115), (1.3, -0.12), (1.46, -0.145), (1.68, -0.19)]
	JAW_AT = (0.36, -0.2)
	MOUTH_DEPTH, MOUTH_INSET = (0.08, 0.07), 0.17
	NOSTRILS = (0.2, 1.26, 0.13, 0.06, 0.042, 50)
	GAPE = 20
	EYE = dict(r=0.148, sink=0.78, origin=(0.02, 5.24, 4.7), aim=(1, 0.06, 0.02), gaze=(0.98, 0.16, -0.02))
	LID = dict(open=44, low=-50, close=38, low_close=38, angry=8)
	IRIS, PUPIL, SLIT = 52, 23, 0.86
	EYE_UV = (4.0, 2.9)
	HEAD_LOOK = (0, 0.1, -0.05, 2.5)
	NECK = dict(at=(0, 3.8, 4.42), axis=(0, 0.93, 0.36), reach=1.3)
	VOXEL = 0.034
	LO, HI = (-1.9, -6.0, -0.1), (1.9, 6.7, 6.35)
	SIZE = ((2.2, 3.4), (11.2, 12.4), (5.4, 6.4))
	TOE, HEEL, SOLE = 0.66, -0.35, 0.85
	SNOUT_Y, SNOUT_MAX = 5.5, 0.2
	SCALE = 0.041
	TRIS = 4550
	FACE_DETAIL = 0.11
	GAIT = two_legs(4.0, walk=(28, 0.62, 0.62, 0.08), run=(17, 0.4, 0.7, 0.15), flee=(13, 0.34, 0.8, 0.23), track=0.045)
	GAIT["Flee"] = gait(13, 0.34, 3.2, {"BL": 0.0, "BR": 0.5}, 0.92, track=0.18, drop=44, curl=58)  # the long middle toe hangs less, clear of the ground
	M = dict(tail=3, look=14, walk=dict(tail=3, bob=0.022, neck=2), run=dict(tail=3, lift=-1), flee=dict(tail=4, lift=-1, neck=-14), startle=dict(jump=0.11))
	FOLDS = [
		([(3.98, 4.98), (3.9, 4.6), (3.95, 4.2), (4.05, 3.95)], 0.045, 0.06, 1),  # neck
		([(3.4, 4.85), (3.25, 4.4), (3.25, 3.9), (3.4, 3.5)], 0.05, 0.07, 1),
		([(2.35, 4.65), (2.12, 4.1), (2.1, 3.6), (2.3, 3.2)], 0.05, 0.075, 1),  # behind the shoulder
		([(1.45, 4.0), (1.66, 3.6), (1.72, 3.25)], 0.04, 0.08, -1),  # in front of the thigh
		([(0.0, 2.32), (0.48, 2.18), (1.05, 2.2)], 0.02, 0.055, 1),  # knee
		([(-0.75, 1.55), (-0.35, 1.44), (0.05, 1.52)], 0.025, 0.045, 1),  # ankle
	]
	COATS = {
		"Sandy": dict(hide=rgb(188, 146, 88), back=rgb(150, 106, 60), belly=rgb(222, 198, 158), band=rgb(70, 46, 36), dome=rgb(184, 142, 98), dark=rgb(56, 38, 28),
			rim=rgb(160, 122, 82), lid=rgb(112, 82, 56), iris=rgb(118, 72, 36), claw=rgb(62, 50, 42), spike=rgb(172, 142, 102), beak=rgb(104, 80, 62)),
		"Blue": dict(hide=rgb(136, 120, 98), back=rgb(104, 94, 78), belly=rgb(200, 184, 156), band=rgb(40, 84, 94), dome=rgb(220, 204, 166), dark=rgb(36, 32, 30),
			face=rgb(140, 118, 90), rim=rgb(52, 98, 110), lid=rgb(62, 92, 98), iris=rgb(160, 72, 38), claw=rgb(44, 40, 38), spike=rgb(150, 126, 92), beak=rgb(58, 50, 46)),
		"Clay": dict(hide=rgb(166, 110, 84), back=rgb(122, 74, 76), belly=rgb(218, 180, 142), band=rgb(94, 46, 56), dome=rgb(190, 164, 138), dark=rgb(48, 30, 28),
			rim=rgb(182, 118, 84), lid=rgb(142, 90, 72), iris=rgb(186, 118, 44), claw=rgb(76, 60, 50), spike=rgb(214, 190, 150), beak=rgb(120, 88, 74)),
		"Moss": dict(hide=rgb(112, 120, 70), back=rgb(72, 82, 48), belly=rgb(206, 202, 154), band=rgb(44, 54, 34), dome=rgb(208, 184, 132), dark=rgb(34, 38, 26),
			rim=rgb(138, 142, 92), lid=rgb(110, 116, 74), iris=rgb(182, 124, 48), claw=rgb(56, 52, 42), spike=rgb(186, 170, 130), beak=rgb(96, 90, 66)),
	}

	# The bone of the dome runs down the forehead between the two rows of spikes and ends straight across, right above the nose.
	BONE_END = 1.1
	BONE_EDGE = [(0.2, 0.33, 0.49, 0.64, 0.78, 0.9, 1.01, 1.1), (0.56, 0.55, 0.52, 0.48, 0.42, 0.345, 0.27, 0.22), (0.37, 0.39, 0.425, 0.44, 0.43, 0.4, 0.365, 0.33)]  # a; half its width; lowest b

	# -- anatomy --
	def __init__(self, voxel_scale=1.0):
		self.face, self.dome = Trunk(FACE), Trunk(DOME)
		super().__init__(voxel_scale)

	def parts(self):
		"""Trunk and thigh share the skin where they meet over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.2, "thighL": 0.28, "thighR": 0.28, "hamL": 0.25, "hamR": 0.25}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((1.1, 0.6), 0.56, (0.5, 0.33), (0.31, 0.27), flat=0.76, k=0.3, lean=0.06)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The big tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.6, -0.75, 3.7), (0.46, 0.95, 0.7), rot_x(12)), 0.45, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 0.76, 2.46), (0.31, 0.29, 0.44), rot_x(-15)), 0.25, w, "leg")
			self.add("heel" + s, ell((x, -0.47, 1.25), (0.19, 0.21, 0.25)), 0.14, w, "leg")
			# The first toe hangs on the inside of the foot.
			root = np.array([x - sx * 0.13, -0.08, 0.6])
			way = unit((-sx * 0.5, 0.6, -0.55))
			self.add("firsttoe" + s, cone(root, root + 0.28 * way, 0.1, 0.075), 0.04, w, "foot", 0.02)
			self.claw("firstclaw" + s, root + 0.31 * way, way, 0.3, 0.07, f"LegB{s}_Hoof")
			a = self.arm_w(s)
			self.add("shoulder" + s, ell((sx * 0.56, 2.72, 4.05), (0.34, 0.48, 0.6), rot_x(20)), 0.3, a, "torso", 0.15)
		self.toes("B", [(-29, 0.72), (0, 0.88), (29, 0.72)], (0.2, 0.14), k=0.06, claw=(0.44, 0.115), pad=(0.27, 0.3, 0.19))
		self.arm_parts((0.34, 0.22), (0.23, 0.15), k=0.22)
		self.hands()
		skull = lambda loft: lambda P: loft(np.stack([P[:, 0], *self.head_ab(P)], 1))
		self.add("face", skull(self.face), 0.14, self.head_w, "head")
		self.add("dome", skull(self.dome), 0.03, self.head_w, "head")
		# The rim over the eye follows the skull and runs in towards the snout.
		self.head_cone("forehead", (0, 0.72, 0.52), (0, 1.14, 0.2), 0.34, 0.2, 0.16)  # the dome runs down into the nose in one line
		front = cone(self.hp(0, 0.62, 0.55), self.hp(0, 1.2, 0.225), 0.4, 0.23)
		self.add("front", lambda P: np.maximum(front(P), self.head_ab(P)[0] - self.BONE_END), 0.02, self.head_w, "head")
		self.head_cone("brow", (0.47, 0.3, 0.43), (0.41, 0.74, 0.46), 0.085, 0.085, 0.07, pair=True)
		self.head_cone("browend", (0.41, 0.74, 0.46), (0.22, 1.05, 0.36), 0.085, 0.055, 0.08, pair=True)
		self.head("cheek", (0.33, 0.66, -0.06), (0.2, 0.36, 0.15), 0.09, pair=True)  # the cheek bone under the eye
		self.head("muscle", (0.27, 0.32, -0.26), (0.24, 0.36, 0.26), 0.1, "jaw", pair=True)
		self.head_cone("jaw", (0, 0.5, -0.2), (0, 1.32, -0.23), 0.28, 0.15, 0.08, "jaw", squash=(1.1, 0.95))
		self.head("chin", (0, 1.36, -0.235), (0.17, 0.17, 0.11), 0.05, "jaw")
		self.head_cone("bill", (0, 1.38, 0.06), (0, 1.56, -0.13), 0.16, 0.07, 0.07)  # hooked down over the lower jaw

	def hands(self):
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(AHEAD, HAND), AHEAD, HAND], 1) * m[:, None]
			self.add("palm" + s, ell((WRIST + 0.08 * HAND) * m, (0.14, 0.25, 0.22), R), 0.06, w, "arm")
			for i, (at, splay, long, r) in enumerate(FINGERS):
				d = unit(HAND + splay * AHEAD)
				a = WRIST + 0.16 * HAND + at * AHEAD
				b = a + d * long
				self.add(f"finger{s}{i}", cone(a * m, b * m, r, r * 0.87), 0.02, w, "arm", 0.02)
				self.claw(f"handclaw{s}{i}", b * m, d * m, 0.42, r * 0.84, f"LegF{s}_Hoof", droop=0.4, n=7)

	def claw(self, name, at, out, long, r, bone, droop=0.12, n=7):
		"""Curved, and drawn out to a sharp point."""
		at, out = np.asarray(at, float), unit(out)
		pts = [at + out * long * t + np.array([0, 0, 0.25 * long * t - (0.25 + droop) * long * t * t]) for t in (-0.3, 0.2, 0.55, 0.8, 1.0)]
		tip, base = pts[-1], pts[0]

		def paint(P, N, C):
			c = mix(np.tile(C["claw"] * 0.8, (len(P), 1)), np.minimum(C["claw"] * 1.4, 1), smoothstep(0.1, 0.95, seg_t(P, base, tip)))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.92, r * 0.66, r * 0.34), bone, paint, n, flat=((0, 0, 1), 0.8) if name.startswith("clawB") else None)

	def extras(self):
		turn = lambda v, sx: sx * v[0] * np.array([1.0, 0, 0]) + v[1] * self.FWD + v[2] * self.UP
		for s, sx in SIDES.items():
			for i, (at, way, long, r) in enumerate(SPIKES):
				root, d = self.H0 + turn(at, sx), unit(turn(way, sx))
				pts = [root + d * long * t + self.UP * 0.12 * long * t * t for t in (-0.25, 0.2, 0.6, 1.0)]

				def paint(P, N, C, a=pts[0], b=pts[-1]):
					t = seg_t(P, a, b)
					streak = noise3(np.stack([P[:, 0] * 16, P[:, 1] * 6, P[:, 2] * 16], 1)) - 0.5
					return mix(np.tile(C["spike"] * 0.72, (len(P), 1)), np.minimum(C["spike"] * 1.2, 1), smoothstep(0.15, 1.0, t)) * (1 + 0.22 * streak)[:, None]
				self.spike(f"horn{s}{i}", pts, (r, r * 0.88, r * 0.46), "Head", paint, 6, uv=1.6)
		self.tongue(1.08, 1.42, 0.08)

	def cut_mouth(self, V, F):
		return fit_lining(self, *super().cut_mouth(V, closed_skin(V, F)))

	def detail(self, P):
		"""Hands, feet and the neck keep more of their triangles too."""
		hand = _len(P - (WRIST + 0.25 * HAND) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1))
		snout = _len(P - self.hp(0, 1.5, -0.12))
		k = np.minimum(super().detail(P), 0.05 + 0.95 * smoothstep(0.2, 0.45, snout))
		k = np.minimum(k, 0.05 + 0.65 * smoothstep(0.65, 0.9, hand) + 0.3 * smoothstep(1.1, 1.4, hand))
		k = np.minimum(k, 1 - 0.5 * smoothstep(3.0, 3.6, P[:, 1]) * smoothstep(3.6, 4.2, P[:, 2]))
		k = np.minimum(k, 1 - 0.52 * smoothstep(-2.6, -1.4, P[:, 1]) * smoothstep(3.5, 4.0, P[:, 2]))  # an even outline of rump and back
		k = np.minimum(k, 0.25 + 0.75 * smoothstep(-5.5, -4.9, P[:, 1]))
		return np.minimum(k, 0.5 + 0.5 * smoothstep(0.35, 0.7, P[:, 2]))

	def body_mesh(self):
		"""Thinning out folds a few triangles over on hands and feet, and leaves slivers on the smooth dome. There the points are smoothed and put back on the surface;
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
			long = np.max([_len(V[F[:, k]] - V[F[:, k - 1]]) for k in range(3)], 0)
			sliver = (_len(n) < 0.12 * long ** 2) & (_len(V[F].mean(1) - self.hp(0, 0.6, 0.3)) < 1.4)
			return sliver | ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (V[F][:, :, 1].min(1) > -4.6)  # not the tip of the tail, which would be eaten away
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

	# -- motion --
	def act(self, A, T, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.45, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
		elif clip == "Startle":  # drops its head, dome to the front, and shows it to whoever comes
			ram = spline(f, ((0, 0), (12, 0), (18, 1), (25, 1), (33, 0)))
			self.spread(A, self.necks, 0, -16 * ram)
			A["Head"][0] -= 14 * ram
			A["Hips"][0] -= 5 * ram
			A["Jaw"][0] *= 1 - ram
		elif clip == "Struggle":  # butts at the rope, twice a loop
			butt = max(0.0, s(2, 0.05)) ** 1.5
			T["Hips"].y += 0.05 * self.HIP * butt
			self.spread(A, self.necks, 0, -20 * butt)
			A["Head"][0] -= 16 * butt
			A["Jaw"][0] *= 1 - 0.8 * butt

	def self_check(self, clips=None, every=1):
		"""The base takes a point for inside when the nearest triangle faces away, which goes wrong in front of a fingertip or
		a toe: the nearest spot there is an edge between faces. So hands and feet are tested here by winding number: the claws
		against the whole skin, the fingers' own skin too."""
		names = [p["name"] for p in self.pieces]
		loose = [n.startswith(("handclaw", "firstclaw", "claw")) for n in names]
		for p, skip in zip(self.pieces, loose):
			p["name"] = "tooth-" * skip + p["name"]
		try:
			bad = super().self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		bad = [b.replace("tooth-", "") for b in bad]
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		F = np.array([(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for p in self.ob.data.polygons
			if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH) for i in range(1, len(p.vertices) - 1)])  # the skin, closed by the mouth's lining
		claw = np.array([k >= PIECE and loose[k - PIECE] for k in self.kind])
		claw[claw] = self.sdf(rest[claw]) > 0.02  # not the roots, which sit in the finger
		skin = np.unique(F)
		hand = np.zeros(len(rest), bool)
		hand[skin] = _len(rest[skin] - (WRIST + 0.25 * HAND) * np.stack([np.sign(rest[skin, 0]), *np.ones((2, len(skin)))], 1)) < 0.5
		idx = np.nonzero(claw | hand)[0]
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = defaultdict(set)
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				tri = V[F]
				n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
				out = np.zeros_like(V)
				for k in range(3):
					np.add.at(out, F[:, k], n)
				P = V[idx] + 0.006 * hand[idx][:, None] * out[idx] / np.maximum(_len(out[idx]), 1e-9)[:, None]
				a, b, c = (tri[None, :, k].astype(np.float32) - P[:, None].astype(np.float32) for k in range(3))
				la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
				den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
				w = np.arctan2((a * np.cross(b, c)).sum(-1), den).sum(1) / TAU
				for i in idx[np.abs(w) > 0.6]:
					hits[names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else "hand"].add(f)
			bad += [f"{clip}: {n} is inside the body in frames {sorted(fs)}" for n, fs in hits.items()]
		print("\n".join("  WRONG " + b for b in bad) if bad else f"  {len(idx)} points of claws and hands stay outside the skin", flush=True)
		return bad

	# -- colours --
	def paint_all(self, raster, variant):
		"""A big round eye, brown to gold, with a wide pupil."""
		C = self.COATS[variant]
		return paint_eyes(self, super().paint_all(raster, variant), raster, C["iris"], C["iris"] * 1.25, C["iris"] * 0.34)

	def horn(self, P):
		"""(dome, beak): 1 on the bare dome, 1 on the beak."""
		def f():
			a, b = self.head_ab(P)
			x = np.abs(P[:, 0])
			near = self.in_face(P) & (a > -0.1)
			Q = np.stack([P[:, 0], a, b], 1)
			on = self.dome(Q)
			A, wide, low = self.BONE_EDGE
			front = smoothstep(0.02, -0.02, np.abs(P[:, 0]) - np.interp(a, A, wide)) * smoothstep(-0.03, 0.02, b - np.interp(a, A, low)) * smoothstep(self.BONE_END + 0.008, self.BONE_END - 0.008, a) * (a > 0.2)
			dome = (on < 0.12) * smoothstep(0.02, -0.05, on - self.face(Q) + 0.05 * (fbm(P, 2.2, 3, 7) - 0.5))
			dome = np.maximum(dome * smoothstep(self.BONE_END + 0.008, self.BONE_END - 0.008, a), front * near)
			return dome, smoothstep(1.3, 1.37, a + 0.25 * np.maximum(-b, 0) - 0.3 * np.maximum(b - 0.1, 0)) * near
		return self.once("horn", P, f)

	def smooth_skin(self, P, region):
		dome, beak = self.horn(P)
		return 1 - np.maximum(dome, 0.95 * beak)

	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			h = np.where(head, mix(h[:, None], ((b + 0.12) / 0.34)[:, None], smoothstep(0.0, 0.45, a))[:, 0], h)
			return h, np.where(head, 0.0, smoothstep(0.0, 0.42, self.trunk(P)))
		return self.once("heights", P, f)

	def lie(self, P, region):
		"""The hind leg's line is drawn out upwards, past the body, and bends in front of the knee: an end or a bend inside would show as a swirl in the scales."""
		H = self.HIND
		(y, z), (ky, kz) = H["top"], H["knee"]
		self.HIND = dict(H, top=(y - 0.35 * (z - kz), z + 1.1 * (z - kz)), knee=(ky + 0.75, kz - 0.05))
		try:
			return super().lie(P, region)
		finally:
			self.HIND = H

	def pattern(self, P, N, region, C):
		h, limb = self.heights(P, region)
		s, _ = self.along(P)
		a, b = self.head_ab(P)
		wob = self.once("wob", P, lambda: fbm(P, 1.0, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.6, 3, 2) - 0.5)
		slow = self.once("slow", P, lambda: fbm(P, 0.8, 2, 5) - 0.5)
		head = np.isin(region, ["head", "jaw"])
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		back = smoothstep(-0.05, 0.9, h + 0.7 * wob + 0.3 * wild)
		low = smoothstep(-0.2, -0.85, h + 0.5 * wob + 0.25 * wild)
		foot = smoothstep(1.3, 0.25, P[:, 2] + 0.7 * wob)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.6 * limb), 0.7 * foot * limb))
		col = mix(col, C["belly"], low * (1 - limb) + 0.42 * inner * limb * (1 - foot))
		col = col * (1 + 0.3 * wob + 0.22 * wild)[:, None]
		# Broad soft bands over back and tail, tapering out down the flanks.
		u = s * self.trunk.L[-1]
		reach = smoothstep(-0.5, 0.75, h + 0.4 * wob)
		broken = smoothstep(0.3, 0.52, fbm(P, 2.6, 4, 23))
		m = bands(u + 0.9 * slow, 0.78, 0.16 + 0.3 * reach, 0.2) * reach * (0.35 + 0.65 * broken) * smoothstep(0.86, 0.78, s) * smoothstep(0.01, 0.06, s)
		col = mix(col, C["band"], 0.72 * m * (1 - 0.6 * limb) * ~head)
		# The face: a dark stripe from the eye down to the neck, and its own colour on the blue one.
		if "face" in C:
			col = mix(col, C["face"], 0.75 * head * smoothstep(-0.45, 0.0, b + 0.3 * wob) * smoothstep(0.05, 0.4, a))
		line = np.interp(a, [-0.3, 0.1, 0.5, 0.78, 1.1, 1.45], [-0.02, 0.1, 0.26, 0.28, 0.24, 0.16])
		stripe = smoothstep(0.1, 0.03, np.abs(b - line + 0.1 * wob)) * smoothstep(-0.25, 0.25, a) * smoothstep(1.45, 1.0, a) * self.in_face(P)
		col = mix(col, C["band"], 0.68 * stripe)
		# Dome and beak are bare. The bone of the dome comes out of the hide without a hard border: a touch of
		# the hide's brown where the skin ends, then one clean colour with hardly a change of tone.
		dome, beak = self.horn(P)
		grain = self.once("grain", P, lambda: fbm(np.stack([P[:, 0] * 2.6, a * 0.7, b * 1.6], 1), 1.6, 3, 9) - 0.5)
		fibre = self.once("fibre", P, lambda: fbm(np.stack([P[:, 0] * 7, a * 1.1, b * 4.5], 1), 1.5, 2, 11) - 0.5)
		cloud = self.once("tint", P, lambda: fbm(P, 1.5, 2, 4) - 0.5)
		shine = smoothstep(0.55, 1.0, N @ unit(self.UP + 0.25 * self.FWD))
		root = 0.5 * (C.get("face", C["hide"]) + C["back"])
		# Old bone: warm and worn pale on top, clouded with brown and rust, dark and stained down at its foot, with a fine grain.
		mott = self.once("mott", P, lambda: fbm(P, 3.2, 4, 31) - 0.5)
		stain = self.once("stain", P, lambda: fbm(P, 1.7, 4, 17) - 0.5)
		speck = self.once("speck", P, lambda: fbm(P, 11.0, 3, 41) - 0.5)
		bone = np.tile(C["dome"], (len(P), 1))
		bone = mix(bone, C["dome"] * (0.84, 0.66, 0.5), 0.75 * smoothstep(-0.02, 0.2, stain + 0.4 * mott))
		bone = mix(bone, np.minimum(C["dome"] * (1.2, 1.17, 1.1), 1), 0.5 * smoothstep(0.0, 0.2, -stain + 0.3 * mott) * smoothstep(0.55, 1.0, b))
		bone = mix(bone, root * 0.8, 0.85 * smoothstep(0.86, 0.36, b + 0.45 * np.maximum(a - 0.3, 0) + 0.7 * mott + 0.5 * stain))
		bone = bone * (0.97 + 0.08 * shine + 0.16 * grain + 0.38 * mott + 0.26 * fibre)[:, None] * (1 + 0.55 * speck)[:, None]
		col = mix(col, C["beak"], 0.6 * head * smoothstep(0.86, 1.2, a + 0.3 * wob))  # the snout darkens towards the beak
		hollow = np.hypot(a - 0.6, 1.25 * (b - 0.27))
		col = mix(col, C["dark"], 0.62 * head * smoothstep(0.34, 0.14, hollow + 0.15 * wob))  # the eye lies in shadow
		col = mix(col, bone, dome)
		bill = mix(np.tile(C["beak"], (len(P), 1)), C["beak"] * 1.4, smoothstep(1.42, 1.6, a)) * (1 + 0.3 * grain)[:, None]
		return mix(col, bill, beak)


if __name__ == "__main__":
	main(Pachycephalosaurus)
