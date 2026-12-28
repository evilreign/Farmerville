"""Farmerville Carnotaurus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/carnotaurus.py --preview     # options in zone6_common.py and dino_common.py

Carnotaurus sastrei, the horned runner: a very short, deep head with a blunt, high snout, two stout horns over the eyes and
a slim lower jaw, on a long thick neck; a deep chest with absurdly small arms, long muscular shins, and a tail that is very
thick at its root. Its real rows of larger scales are left out on purpose (DINOSAUR_SKIN.md).
About 19 studs long, 5 at the hips, 8.5 to the tips of the horns.

Measured on the skull MACN-CH 894 (shares of its length, snout to jaw joint): depth without the jaw 0.41 at a quarter from the
snout, 0.47 at half, 0.55 under the horns, with the jaw about 0.75; eye 0.53 behind the snout and 0.77 up the upper skull;
snout 0.27 wide, 0.4 at the eyes, 0.85 across the horns (here the same). Body: hip joint 0.27 and head 0.12 of the length, tail 0.55.
"""

from __future__ import annotations

import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import SIDES, Trunk, _len, bands, blob, ell, fbm, main, mix, noise3, rgb, rot_x, seg_t, smoothstep, two_legs, unit  # noqa: E402
import zone6_common as Z  # noqa: E402
from w2z8_common import MeatEater  # noqa: E402

HEAD_AT, TILT = (6.15, 7.32), 8.0


def head_point(x, a, b):
	"""Head coordinates to studs, before the class is set up."""
	t = np.radians(TILT)
	return (x, HEAD_AT[0] + a * np.cos(t) + b * np.sin(t), HEAD_AT[1] - a * np.sin(t) + b * np.cos(t))


class Carnotaurus(MeatEater):
	SPECIES = "Carnotaurus"
	VARIANTS = ["Red", "Orange", "Brown", "Ash"]
	SPINE = [(-10.6, 5.2, 0.06, 0.06, 0.06), (-8.6, 5.06, 0.22, 0.22, 0.25), (-6.5, 5.03, 0.47, 0.43, 0.52), (-4.4, 5.06, 0.8, 0.66, 0.86),
		(-2.5, 5.1, 1.08, 0.86, 1.18), (-1.0, 5.15, 1.16, 0.95, 1.34), (0.4, 5.2, 1.1, 0.95, 1.4), (1.7, 5.2, 1.15, 0.92, 1.6),
		(2.9, 5.3, 1.12, 0.95, 1.62), (3.9, 5.62, 0.93, 0.9, 1.32), (4.65, 6.1, 0.73, 0.76, 0.94), (5.2, 6.68, 0.62, 0.68, 0.72),
		(5.75, 7.18, 0.56, 0.62, 0.62), (6.45, 7.4, 0.48, 0.5, 0.52)]
	TAIL_CUTS = (5.0, 4.1, 3.2, 2.3, 1.3)
	FORE_CUTS = (6.4, 7.5, 8.6, 9.5, 10.4, 11.3, 12.4)
	RIBS = (7.0, 9.0)
	HIND = dict(x=0.86, top=(0.0, 4.95), knee=(1.1, 3.4), ankle=(-0.6, 1.55), ball=(0.2, 0.36), ground=0.62, toe=0.45, soft=(0.32, 0.2, 0.13, 0.09))
	ARM = dict(top=(0.98, 3.5, 4.72), joint=(1.2, 3.04, 4.12), foot=(1.28, 2.76, 3.98), tip=(1.33, 2.4, 3.9), soft=0.07)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 2.58
	CLOSE = True
	LIP = [(1.08, -0.47), (1.3, -0.44), (1.8, -0.465), (2.25, -0.43), (2.85, -0.4)]
	JAW_AT = (0.22, -0.4)
	MOUTH_DEPTH, MOUTH_INSET = (0.22, 0.19), 0.22
	CHEEK, GAPE = 0.42, 17
	GAPE = 25
	NOSTRILS = (0.24, 2.36, 0.2, 0.09, 0.052, 60)
	EYE = dict(r=0.145, sink=0.76, origin=head_point(0.05, 1.27, 0.42), aim=(1, 0.12, 0.04), gaze=(0.8, 0.59, -0.12))
	EYE_UV = (4.6, 3.4)
	LID = dict(MeatEater.LID, open=47, close=41)
	NECK = dict(at=(0, 4.95, 6.4), axis=(0, 0.7, 0.72), reach=1.8)
	HEAD_LOOK = (0, 0.05, -0.38, 3.1)
	VOXEL = 0.05
	LO, HI = (-2.1, -10.9, -0.1), (2.1, 9.2, 9.3)
	SIZE = ((2.6, 3.8), (18.2, 19.8), (8.0, 9.2))
	TOE, HEEL, SOLE = 1.05, -0.4, 1.15
	SNOUT_Y, SNOUT_MAX = 7.9, 0.4
	MEAL = 0.1
	SCALE, HEAD_SCALE = 0.05, 0.056
	TRIS, MAX_TRIS = 4900, 9500
	FOLD_TAIL = 0.95
	GAIT = two_legs(4.95, walk=(30, 0.62, 0.7, 0.1), run=(15, 0.36, 0.86, 0.17), flee=(12, 0.3, 0.95, 0.2), track=0.09)
	M = dict(look=18,
		run=dict(pitch=-6, neck=-14, lift=2),
		flee=dict(pitch=-9, neck=-22, lift=2),
		graze=dict(hips=-34, chest=-8, neck=-46, head=26, crouch=0.14, up=0.14))
	COATS = {
		"Red": dict(hide=rgb(126, 47, 34), back=rgb(74, 30, 26), band=rgb(38, 28, 28), belly=rgb(180, 148, 126), snout=rgb(96, 60, 52), leg=rgb(92, 42, 34),
			dark=rgb(28, 18, 17), lid=rgb(110, 54, 42), iris=rgb(206, 116, 38), claw=rgb(44, 38, 36), horn=rgb(84, 69, 60)),
		"Orange": dict(hide=rgb(178, 98, 44), back=rgb(54, 40, 34), band=rgb(34, 28, 26), belly=rgb(196, 160, 118), snout=rgb(62, 48, 42), leg=rgb(58, 44, 37),
			dark=rgb(22, 17, 15), lid=rgb(92, 62, 42), iris=rgb(222, 150, 44), claw=rgb(42, 37, 35), horn=rgb(76, 63, 55)),
		"Brown": dict(hide=rgb(134, 88, 54), back=rgb(74, 46, 30), band=rgb(56, 35, 25), belly=rgb(196, 164, 124), snout=rgb(98, 66, 46), leg=rgb(88, 57, 38),
			dark=rgb(34, 23, 17), lid=rgb(118, 78, 50), iris=rgb(196, 122, 42), claw=rgb(54, 44, 38), horn=rgb(94, 76, 62)),
		"Ash": dict(hide=rgb(136, 131, 124), back=rgb(74, 72, 72), band=rgb(54, 53, 55), belly=rgb(196, 189, 176), snout=rgb(98, 94, 90), leg=rgb(92, 88, 84),
			dark=rgb(32, 31, 32), lid=rgb(114, 108, 102), iris=rgb(204, 128, 44), claw=rgb(48, 45, 44), horn=rgb(84, 78, 74)),
	}
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(4.6, 6.95), (4.4, 6.4), (4.35, 5.7), (4.6, 5.25)], 0.06, 0.09, 1),  # foot of the neck
		([(5.15, 7.3), (5.05, 6.8), (5.2, 6.25)], 0.045, 0.08, 1),
		([(3.0, 6.0), (2.65, 5.3), (2.6, 4.6)], 0.05, 0.1, 1),  # behind the shoulder
		([(1.2, 5.6), (1.6, 4.9), (1.65, 4.3), (1.3, 3.8)], 0.05, 0.11, -1),  # in front of the thigh
		([(-0.2, 3.25), (0.5, 3.02), (1.35, 3.0)], 0.026, 0.08, 1),  # knee
		([(-1.05, 2.0), (-0.5, 1.85), (0.1, 1.95)], 0.03, 0.06, 1),  # ankle
	]
	FOLDS += [([head_point(0, a, b)[1:] for a, b in pts], depth, wide, side) for pts, depth, wide, side in (
		([(1.0, 0.36), (1.25, 0.31), (1.5, 0.4)], 0.02, 0.045, 1),  # under the eye
		([(1.02, -0.2), (0.93, -0.45), (1.0, -0.72)], 0.03, 0.055, 1),  # behind the corner of the mouth
		([(0.3, 0.6), (0.2, 0.1), (0.35, -0.5)], 0.045, 0.1, 1))]  # where the head joins the neck
	# The skull and the jaw as lofts along the head: (a, b, half width, up, down, squareness).
	SKULL = [(-0.165, 0.022, 0.47, 0.53, 0.49), (0.33, 0.022, 0.54, 0.69, 0.56, 2.2), (0.825, 0.0, 0.53, 0.84, 0.55, 2.3), (1.232, 0.0, 0.48, 0.96, 0.55, 2.4),
		(1.5, 0.0, 0.42, 0.95, 0.54, 2.5), (1.75, 0.0, 0.38, 0.845, 0.535, 2.6), (2.05, 0.0, 0.355, 0.71, 0.53, 2.7), (2.3, 0.0, 0.34, 0.595, 0.52, 2.8),
		(2.44, 0.0, 0.32, 0.5, 0.5, 2.7), (2.53, 0.0, 0.2, 0.36, 0.42, 2.4)]
	JAW = [(0.055, -0.45, 0.42, 0.22, 0.28), (0.495, -0.45, 0.43, 0.22, 0.45, 2.2), (1.045, -0.455, 0.375, 0.21, 0.4, 2.3), (1.65, -0.46, 0.33, 0.21, 0.31, 2.4),
		(2.09, -0.45, 0.31, 0.21, 0.26, 2.4), (2.38, -0.44, 0.27, 0.18, 0.2, 2.3), (2.52, -0.43, 0.19, 0.11, 0.12, 2.2)]
	HORN = [(0.3, 1.2, 0.7), (0.49, 1.19, 0.8), (0.67, 1.175, 0.875), (0.83, 1.155, 0.935), (0.955, 1.135, 0.985), (1.015, 1.125, 1.012), (1.048, 1.12, 1.028), (1.064, 1.117, 1.036)]  # the right one: x, a, b
	HORN_R = (0.27, 0.252, 0.216, 0.176, 0.136, 0.104, 0.062)
	# Relief of the skull under the skin, side view: ([(a, b), ...], width, height), + stands out, - is hollow. Laid on the flanks only.
	RELIEF = [
		([(1.45, 0.72), (1.75, 0.6), (2.08, 0.48), (2.3, 0.4)], 0.095, 0.06),  # ridge from the horn to the snout
		([(0.88, 0.62), (1.1, 0.7), (1.32, 0.7), (1.5, 0.62)], 0.1, 0.075),  # brow over the eye
		([(1.62, 0.2), (1.9, 0.12)], 0.23, -0.125),  # the broad hollow in front of the eye
		([(1.6, -0.15), (1.25, -0.08), (0.95, 0.0), (0.75, 0.14)], 0.115, 0.09),  # cheekbone
		([(0.7, 0.42), (0.92, 0.3)], 0.14, -0.07),  # temple
		([(1.15, -0.44), (0.85, -0.37), (0.62, -0.24)], 0.075, -0.085),  # between cheekbone and jaw
		([(0.4, 0.12), (0.36, -0.2), (0.48, -0.55)], 0.2, 0.085),  # jaw muscle
		([(1.3, -0.33), (1.8, -0.34), (2.3, -0.3)], 0.085, 0.035),  # upper lip, over the jaw
		([(1.2, -0.56), (1.8, -0.57), (2.3, -0.54)], 0.07, -0.03),
	]

	# -- shape --
	def parts(self):
		"""Trunk and thigh share the skin over a wide strip, so the flank stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.24, "thighL": 0.34, "thighR": 0.34, "hamL": 0.3, "hamR": 0.3}.get(p.name, p.tau)
		return out

	def loft(self, name, stations, k, region):
		"""A part of the head lofted along it."""
		T = Trunk(stations, 60)

		def f(P):
			a, b = self.head_ab(P)
			return T(np.stack([P[:, 0], a, b], 1))
		self.add(name, f, k, self.head_w, region)

	def shape(self):
		H = self.HIND
		self.hind_leg((1.12, 0.68), 0.66, (0.52, 0.32), (0.32, 0.29), flat=0.66, k=0.34, lean=0.12)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			# The great tail muscle runs from the thigh back into the tail.
			self.add("ham" + s, ell((sx * 0.68, -1.15, 4.6), (0.56, 1.35, 0.85), rot_x(8)), 0.5, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.1, 3.36), (0.37, 0.36, 0.52), rot_x(-20)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.66, 1.6), (0.24, 0.26, 0.32)), 0.15, w, "leg")
			self.add("shoulder" + s, ell((sx * 0.72, 3.45, 5.0), (0.42, 0.55, 0.75), rot_x(18)), 0.35, self.arm_w(s), "torso", 0.15)
		self.heavy_foot([(-26, 0.8), (0, 1.1), (26, 0.82)], (0.28, 0.185), (0.31, 0.135), (0.38, 0.46, 0.26), inner=(0.95, 0.2, 0.1, (0.18, 0.07)))
		self.arm_parts((0.34, 0.21), (0.2, 0.155), k=0.2)
		self.hand((0.12, 0.17, 0.13), [], ahead=(0, 0.35, -1))
		self.loft("skull", self.SKULL, 0.16, "head")
		self.head("muzzle", (0, 2.22, -0.02), (0.335, 0.41, 0.56), 0.1)
		self.head("cheek", (0.31, 0.5, -0.12), (0.27, 0.42, 0.44), 0.16, pair=True)
		self.head_cone("collar", (0.24, 1.2, 0.66), (0.42, 1.19, 0.8), 0.31, 0.268, 0.1, pair=True)
		self.loft("jaw", self.JAW, 0.04, "jaw")

	def relief(self, P):
		"""Height of the skull's relief at points of the head, in studs."""
		a, b = self.head_ab(P)
		q, out = np.stack([a, b], 1), np.zeros(len(P))
		for pts, wide, high in self.RELIEF:
			C = np.array(pts, float)
			d = np.min([_len(q - u - seg_t(q, u, v)[:, None] * (v - u)) for u, v in zip(C, C[1:])], 0)
			out += high * np.exp(-(d / wide) ** 2)
		return out * smoothstep(0.12, 0.3, np.abs(P[:, 0]))

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.3) & (_len(P - self.hp(0, 1.3, 0.1)) < 1.7))[0]
		if len(m):
			d[m] = d[m] - self.relief(P[m]) * smoothstep(0.3, 0.15, np.abs(d[m]))
		return d

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""A runner's flatter claws."""
		super().claw(name, at, out, long, r, bone, min(droop, 0.26), n)

	def extras(self):
		pts = [self.hp(*p) for p in self.HORN]
		root, tip = pts[0], pts[-1]
		for s, sx in SIDES.items():
			def paint(P, N, C):
				"""Smooth dark sheath: grain along it, worn paler to the tip, darkest at the root."""
				Q = P * (sx, 1, 1)
				t = seg_t(Q, root, tip)
				off = Q - root - t[:, None] * (tip - root)
				turn = np.arctan2(off @ self.FWD, off @ np.cross(self.FWD, unit(tip - root)))
				# Streaks all round, a coarse and a fine set, that run out along the horn.
				way = np.stack([np.cos(turn), np.sin(turn)], 1)
				streak = sum(k * (noise3(np.column_stack([way * f, 2.5 * t]) + 40 + f) - 0.5) for f, k in ((4.5, 0.6), (11, 0.5)))
				c = mix(np.tile(C["horn"] * 0.62, (len(P), 1)), np.minimum(C["horn"] * (1.75, 1.7, 1.6), 1), smoothstep(0.35, 1.0, t + 0.25 * streak))
				edge = smoothstep(0.045, 0.0, self.sdf(P))  # where it comes out of the skin
				return c * ((0.92 + 0.16 * smoothstep(-0.2, 0.9, N[:, 2]) + 0.75 * streak) * (1 - 0.6 * edge))[:, None]
			self.spike("horn" + s, np.array(pts) * (sx, 1, 1), self.HORN_R, "Head", paint, 14, uv=3.2)
		# Four stubs of fingers, without real claws.
		at, tip = np.array(self.ARM["foot"]), np.array(self.ARM["tip"])
		d = unit(tip - at)
		up = np.array([0, 0.35, -1.0])
		up = unit(up - (up @ d) * d)
		for s, sx in SIDES.items():
			for i, (off, splay, long) in enumerate(((0.115, 0.5, 0.15), (0.045, 0.16, 0.21), (-0.04, -0.16, 0.2), (-0.11, -0.5, 0.14))):
				a, q = at + 0.13 * d + off * up, unit(d + splay * up)
				pts = [a, a + q * 0.6 * long, a + q * (long + 0.03), a + q * (long + 0.065)]
				self.spike(f"finger{s}{i}", np.array(pts) * (sx, 1, 1), (0.062, 0.06, 0.04), f"LegF{s}_Hoof", self.flesh_paint("hide"), 6)
		places = np.linspace(0.17, 0.95, 9)
		self.teeth(True, places, lambda q: 0.12 + 0.025 * np.sin(3 * q), 0.038, inset=0.085, lean=0.2, n=5)
		self.teeth(False, places[:-1] + 0.05, 0.085, 0.03, inset=0.09, lean=0.15, n=5)
		self.tongue(1.15, 2.2, 0.165)

	def detail(self, P):
		"""Hands, feet, ankles and the neck keep more of their triangles too."""
		k = super().detail(P)
		hand = _len(P - np.array([1.3, 2.6, 3.95]) * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1))
		k = np.minimum(k, 0.45 + 0.55 * smoothstep(0.35, 0.6, hand))
		k = np.minimum(k, 1 - 0.5 * smoothstep(4.3, 5.0, P[:, 1]) * smoothstep(5.0, 5.8, P[:, 2]))
		return np.minimum(k, 0.6 + 0.4 * smoothstep(0.4, 0.8, P[:, 2]))

	def unwrap(self, ob):
		"""The base's, but where a piece of skin is folded over in the texture (between arm and chest), its smaller triangles
		are cut loose, or they would show the colour of the other side."""
		super().unwrap(ob)
		me = ob.data
		skin = [p for p in me.polygons if len(p.vertices) == 3 and all(self.kind[i] == Z.BODY for i in p.vertices)]
		loops = np.array([list(p.loop_indices) for p in skin])
		n = len(me.loops)
		uv = np.empty(2 * n)
		me.uv_layers.active.data.foreach_get("uv", uv)
		uv = uv.reshape(-1, 2)
		cross = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
		loose = 0
		for turn in range(4):
			T = uv[loops]
			area = np.abs(cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
			gone = set()
			for i, c in enumerate(T.mean(1)):
				side = np.stack([cross(T[:, (k + 1) % 3] - T[:, k], c - T[:, k]) for k in range(3)], 1)
				for j in np.nonzero((side > 1e-9).all(1) | (side < -1e-9).all(1))[0]:
					if j != i and i not in gone and j not in gone:
						gone.add(i if area[i] < area[j] else int(j))
			if not gone:
				break
			for i in gone:
				uv[loops[i]] += (2 + turn, 2 * (loose % 40))
				loose += 1
		print(f"texture: {loose} folded triangles cut loose", flush=True)
		me.uv_layers.active.data.foreach_set("uv", uv.ravel())
		bpy.context.view_layer.objects.active = ob
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.4, 0.2, 0.05)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.head_ab(P)
		y, z = P[:, 1], P[:, 2]
		head = np.isin(region, ["head", "jaw"])
		on = smoothstep(0.1, 0.9, a) * head
		h = h * (1 - on) + (b / 0.72) * on
		limb = np.where(head, 0.0, smoothstep(0.0, 0.5, self.trunk(P)))
		wob = self.once("wob", P, lambda: fbm(P, 0.7, 4, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.2, 4, 2) - 0.5)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		foot = smoothstep(2.6, 0.9, z + 0.9 * wob)
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], 0.85 * smoothstep(0.2, 0.95, h + 0.7 * wob + 0.4 * wild) * (1 - 0.7 * limb))
		# Broad dark bands over back, tail and thighs, uneven at their edges and thinning out down the flanks.
		q = s * self.trunk.L[-1] + 0.55 * (h - 0.5) * (1 - on) + 1.0 * wob + 0.35 * wild
		band = bands(q, 1.3, 0.46, 0.22) * smoothstep(-0.65, 0.15, h + 0.5 * wob + 0.3 * wild) * (1 - on)
		col = mix(col, C["band"], 0.86 * band * (1 - 0.35 * limb))
		low = smoothstep(-0.25, -0.9, h + 0.55 * wob + 0.25 * wild)
		col = mix(col, C["belly"], (0.85 - 0.3 * on) * low * (1 - limb) + 0.4 * inner * limb * (1 - foot))
		col = mix(col, C["leg"], 0.8 * foot * limb)
		# The head: a dark crown and snout, a dark streak from the eye to the cheek.
		col = mix(col, C["snout"], 0.8 * on * np.maximum(smoothstep(0.35, 0.95, h + 0.4 * wob + 0.4 * wild), smoothstep(1.95, 2.45, a + 0.3 * wild) * smoothstep(-0.65, -0.1, b)))
		at = np.stack([a, b], 1)
		streak = _len((at - (0.8, 0.22)) @ np.array([[0.8, 0.6], [0.6, -0.8]]) / (0.42, 0.13)) + 1.1 * wild + 0.6 * wob
		col = mix(col, C["band"], 0.5 * on * smoothstep(1.4, 0.4, streak))
		col = mix(col, C["horn"] * 0.7, 0.3 * self.collar(P))
		# Rubbed paler where the skull stands out, darker in its hollows.
		relief = self.once("relief", P, lambda: self.relief(P)) * head
		return col * (1 + 0.34 * wob + 0.26 * wild + np.clip(2.6 * relief, -0.3, 0.17))[:, None]

	def collar(self, P):
		"""1 on the skin round the root of a horn."""
		pts = np.array([self.hp(*p) for p in self.HORN[:3]])
		Q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		d = np.min([_len(Q - a - seg_t(Q, a, b)[:, None] * (b - a)) for a, b in zip(pts[1:], pts[2:])], 0)
		return smoothstep(0.38, 0.27, d)

	def scales(self, P, region):
		"""Larger on this big head than the base's, so that they still read from a few studs away."""
		return np.where(np.isin(region, ["head", "jaw"]), self.HEAD_SCALE, super().scales(P, region))


if __name__ == "__main__":
	main(Carnotaurus)
