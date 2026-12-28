"""Farmerville iguanodon generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/iguanodon.py --preview     # options in zone6_common.py and dino_common.py

A heavy plant eater that walks on all fours: a long, deep, flat-sided head like a horse's with a blunt toothless beak, a
thick curved neck, a deep trunk whose back is one long low arch, highest over the hips, and a stiff level tail. Massive hind
legs on three broad hoofed toes; long slimmer front legs whose three middle fingers are bound into one hoofed pillar, with a
slim free little finger outside and the thumb, a big smooth spike, on the inside.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (SIDES, Dino, Trunk, _len, bands, cone, ell, fbm, flat_cone, four_legs, main, mix, noise3, rgb, rot_x,  # noqa: E402
	smoothstep, spline, tube, unit)

# The skull and the lower jaw as lofts in head coordinates, back to front: a, b, half width, height above, depth below, squareness.
# Measured from the two photographed skulls in shares of the skull's length, 2.5 studs.
SKULL = [(-0.05, 0.22, 0.3, 0.34, 0.5), (0.33, 0.18, 0.43, 0.69, 0.5, 2.2), (0.75, 0.14, 0.45, 0.6, 0.45, 2.4), (1.0, 0.1, 0.42, 0.55, 0.4, 2.5),
	(1.25, 0.07, 0.37, 0.51, 0.36, 2.5), (1.5, 0.03, 0.32, 0.48, 0.33, 2.5), (1.75, -0.02, 0.29, 0.46, 0.29, 2.4), (2.0, -0.08, 0.29, 0.42, 0.26, 2.4),
	(2.2, -0.16, 0.29, 0.33, 0.24, 2.4), (2.37, -0.26, 0.25, 0.23, 0.19, 2.3), (2.5, -0.36, 0.13, 0.1, 0.1)]
JAW = [(0.05, -0.2, 0.22, 0.15, 0.32), (0.4, -0.28, 0.35, 0.2, 0.36, 2.2), (1.0, -0.34, 0.34, 0.2, 0.29, 2.3), (1.6, -0.36, 0.28, 0.18, 0.25, 2.3),
	(1.95, -0.4, 0.26, 0.16, 0.2, 2.2), (2.2, -0.43, 0.22, 0.1, 0.13), (2.38, -0.44, 0.11, 0.05, 0.06)]
HIND_TOES = [(-28, 0.84), (0, 1.04), (28, 0.84)]  # (degrees outwards, length)
FORE_TOES = [(-26, 0.31), (0, 0.36), (26, 0.31)]
# The right thumb from the inside of the wrist: root, the way it points, length, radius
THUMB = (np.array([0.8, 1.95, 1.02]), unit((-0.3, 0.88, 0.3)), 1.2, 0.215)


class Iguanodon(Dino):
	SPECIES = "Iguanodon"
	VARIANTS = ["FernGreen", "Brown", "Grey", "DarkStriped"]
	BIPED = False
	SPINE = [(-11.2, 4.7, 0.06, 0.06, 0.06), (-9.1, 4.72, 0.2, 0.25, 0.25), (-7.2, 4.75, 0.36, 0.44, 0.48), (-5.25, 4.9, 0.6, 0.7, 0.9),
		(-4.2, 4.98, 0.8, 0.88, 1.32), (-3.2, 4.98, 1.03, 1.14, 1.76), (-2.4, 4.88, 1.2, 1.4, 1.98), (-1.6, 4.72, 1.35, 1.64, 2.02),
		(-0.5, 4.5, 1.5, 1.84, 1.98), (0.7, 4.38, 1.5, 1.8, 1.88), (1.5, 4.35, 1.38, 1.65, 1.7), (2.5, 4.42, 1.15, 1.36, 1.45),
		(3.3, 4.7, 0.9, 1.06, 1.12), (4.05, 5.25, 0.72, 0.85, 0.88), (4.7, 5.98, 0.6, 0.72, 0.74), (5.25, 6.65, 0.5, 0.62, 0.62), (5.9, 7.05, 0.4, 0.45, 0.45)]
	TAIL_CUTS, FORE_CUTS = (5.6, 4.4, 3.3, 2.2, 1.1), (7.6, 9.3, 11.6, 12.9, 14.0, 15.2)
	RIBS = (7.4, 10.6)
	HIND = dict(x=0.98, top=(-1.4, 4.75), knee=(-0.62, 2.85), ankle=(-1.42, 1.22), ball=(-1.05, 0.38), ground=-0.65, toe=0.35, soft=(0.38, 0.28, 0.17, 0.14))
	FRONT = dict(x=1.0, blade=(1.5, 5.2), top=(2.65, 3.95), joint=(1.72, 2.55), foot=(1.86, 0.95), ground=2.02, toe=0.1, soft=(0.38, 0.24, 0.15, 0.12))
	HEAD_AT, TILT, HEAD_LONG = (5.35, 7.0), 15, 2.5
	LIP = [(1.52, -0.185), (1.75, -0.2), (2.0, -0.25), (2.3, -0.36), (2.7, -0.5)]
	JAW_AT, MOUTH_INSET, MOUTH_DEPTH, GAPE = (0.36, -0.3), 0.3, (0.1, 0.1), 17
	NOSTRILS = (0.27, 2.05, 0.1, 0.165, 0.062, -42)
	VOXEL = 0.05
	LO, HI = (-2.3, -11.5, -0.1), (2.3, 8.3, 8.3)
	SIZE = ((3.0, 4.4), (18.2, 19.8), (7.4, 8.3))
	TOE, HEEL, SOLE = 0.8, -0.4, 1.0
	EYE_SEGS, LID_SEGS = 18, 14
	EYE_UV = (4.0, 2.8)
	EYE = dict(r=0.135, sink=0.6, origin=(0.02, 6.31, 7.1), aim=(1, 0.02, 0.1), gaze=(0.9, 0.42, 0.04))
	HEAD_LOOK = (0, 0.15, -0.2, 3.1)
	NECK = dict(at=(0, 4.3, 5.5), axis=(0, 0.72, 0.7), reach=2.0)
	SCALE = 0.05
	EMBOSS = 0.45
	TRIS = 5600
	FACE_DETAIL = 0.2
	GAIT = four_legs(4.75, walk=(38, 0.68, 0.485, 0.07), run=(20, 0.43, 0.485, 0.11), flee=(16, 0.37, 0.527, 0.13))
	for _c, _centre, _track in (("Walk", 0.25, None), ("Run", 0.4, (-0.1, 0.2)), ("Flee", 0.5, (-0.15, 0.25))):
		# A short body on long legs: strokes further apart, and at speed the hands inside the hind feet, or they'd kick the hands.
		GAIT[_c]["back"]["centre"], GAIT[_c]["front"]["centre"] = -_centre, _centre
		if _track:
			GAIT[_c]["back"]["track"], GAIT[_c]["front"]["track"] = _track
			GAIT[_c]["phase"].update(FR=0.97, FL=0.47)
	START_AIR = 0  # it rears instead of jumping
	M = dict(look=13, breath=0.6, tail=2.5,
		walk=dict(bob=0.01, roll=2, yaw=2.5, sway=0.02, pump=2, tail=2.5),
		run=dict(bob=0.022, roll=2, yaw=2.5, pitch=-1, neck=-8, pump=3, tail=3, lift=-3),
		flee=dict(bob=0.028, roll=2, yaw=3, pitch=-1, neck=-14, pump=3.5, tail=3.5, lift=-5, jaw=-7),
		graze=dict(hips=-7, chest=-9, neck=-84, head=16, crouch=0.03, bow=0.08, bites=3, up=0.08),
		startle=dict(jump=-0.03, crouch=0.07, pitch=19, neck=7, jaw=0.7),
		struggle=dict(back=0.04, crouch=0.05, pitch=3, thrash=11, step=0.06, tail=6),
		exhausted=dict(crouch=0.05, pitch=-2, neck=-42, head=16, jaw=0.4, heave=0.035))
	# Skin folds, side view: the line, its depth, its width, the side that bulges.
	FOLDS = [
		([(5.35, 7.55), (5.2, 7.1), (5.2, 6.65), (5.4, 6.2)], 0.035, 0.07, 1),  # behind the jaw
		([(4.35, 6.4), (4.4, 5.9), (4.6, 5.45), (4.95, 5.2)], 0.05, 0.08, 1),  # neck
		([(3.4, 5.75), (3.35, 5.2), (3.5, 4.6), (3.85, 4.2)], 0.06, 0.1, 1),  # foot of the neck
		([(1.0, 5.7), (0.95, 4.9), (1.1, 4.0), (1.45, 3.1)], 0.07, 0.11, 1),  # behind the shoulder
		([(2.5, 3.0), (2.0, 2.85), (1.35, 3.05)], 0.045, 0.08, -1),  # elbow
		([(0.0, 5.2), (0.05, 4.4), (-0.05, 3.7), (-0.35, 3.05)], 0.12, 0.15, -1),  # in front of the thigh
		([(0.05, 2.75), (-0.6, 2.5), (-1.35, 2.6)], 0.04, 0.08, 1),  # knee
		([(-0.85, 1.05), (-1.35, 0.95), (-1.9, 1.1)], 0.03, 0.055, 1),  # ankle
		([(-3.2, 5.4), (-3.3, 4.7), (-3.0, 4.0)], 0.045, 0.1, 1),  # root of the tail
	]
	HORN = dict(beak=rgb(78, 70, 58), claw=rgb(92, 82, 68), spike=rgb(186, 170, 138), root=rgb(122, 108, 84), iris=rgb(178, 116, 44))
	COATS = {
		"FernGreen": dict(HORN, hide=rgb(118, 128, 76), back=rgb(66, 80, 46), belly=rgb(206, 198, 150), dark=rgb(40, 46, 30), band=rgb(48, 62, 36), bands=0.6, lid=rgb(142, 148, 96)),
		"Brown": dict(HORN, hide=rgb(148, 108, 70), back=rgb(94, 62, 40), belly=rgb(222, 194, 150), dark=rgb(56, 36, 25), band=rgb(70, 44, 29), bands=0.55, lid=rgb(178, 136, 94),
			beak=rgb(66, 54, 45), claw=rgb(82, 68, 55)),
		"Grey": dict(HORN, hide=rgb(134, 138, 140), back=rgb(86, 91, 97), belly=rgb(208, 204, 192), dark=rgb(42, 45, 51), band=rgb(66, 71, 79), bands=0.5, lid=rgb(156, 160, 160),
			beak=rgb(60, 62, 66), claw=rgb(76, 76, 78), iris=rgb(186, 130, 52)),
		"DarkStriped": dict(HORN, hide=rgb(164, 154, 126), back=rgb(120, 112, 92), belly=rgb(218, 208, 180), dark=rgb(38, 36, 34), band=rgb(33, 31, 30), bands=0.0, stripes=0.92,
			lid=rgb(142, 132, 110), beak=rgb(48, 46, 46), claw=rgb(66, 62, 58), iris=rgb(190, 112, 36)),
	}

	# -- anatomy --
	def parts(self):
		"""Trunk and limbs share the skin where they meet over a wide strip, so it stretches and doesn't pinch."""
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.24, "thighL": 0.34, "thighR": 0.34, "hamL": 0.3, "hamR": 0.3, "shoulderL": 0.28, "shoulderR": 0.28}.get(p.name, p.tau)
		return out

	def shape(self):
		self.hind_leg((1.3, 0.66), 0.6, (0.6, 0.38), (0.4, 0.42), flat=0.74, k=0.32, lean=0.04)
		H, F = self.HIND, self.FRONT
		# One low smooth ridge along the back instead of the row of spines seen in some pictures.
		rise = lambda y: 0.13 * float(smoothstep(-8.5, -3.5, y) * smoothstep(5.2, 1.5, y))
		self.add("ridge", Trunk([(y, z, 0.12 + 0.04 * w, 0.9 * up + 2 * rise(y) - 0.1, 0.1) for y, z, w, up, _ in self.SPINE[3:15]]), 0.3, self.axis_w, "torso")
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.82, -2.15, 4.15), (0.6, 1.2, 0.98), rot_x(22)), 0.55, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, -0.5, 2.85), (0.44, 0.4, 0.6), rot_x(-15)), 0.35, w, "leg")
			self.add("heel" + s, ell((x, -1.5, 1.24), (0.32, 0.32, 0.4)), 0.2, w, "leg")
			a = self.leg_w("F" + s, own=(0.0, 1.1))
			x = sx * F["x"]
			blade, top, elbow, wrist = ((x, *F[n]) for n in ("blade", "top", "joint", "foot"))
			self.add("shoulder" + s, flat_cone((x - sx * 0.2, blade[1] + 0.1, blade[2] - 0.35), top, 0.62, 0.64, 0.66), 0.45, a, "torso")
			self.add("arm" + s, flat_cone(top, elbow, 0.62, 0.44, 0.85), 0.36, a, "leg")
			self.add("forearm" + s, cone(elbow, wrist, 0.44, 0.3), 0.18, a, "leg")
			self.add("elbow" + s, ell((x + sx * 0.04, 1.62, 2.72), (0.34, 0.38, 0.5), rot_x(20)), 0.25, a, "leg")
			self.add("breast" + s, ell((sx * 0.5, 2.75, 3.9), (0.6, 0.75, 0.85)), 0.6, self.axis_w, "torso")
			# The hand: a broad wrist, then the three middle fingers as one pillar down to their hooves.
			self.add("wrist" + s, ell((x, F["foot"][0], 0.98), (0.37, 0.34, 0.31)), 0.16, a, "leg")
			for i, dx in enumerate((-0.19, 0.0, 0.19)):
				self.add(f"palm{s}{i}", cone((x + sx * 0.7 * dx, F["foot"][0] + 0.03, 0.9), (x + sx * dx, F["ground"] - 0.04, 0.26), 0.19, 0.185), 0.05, a, "foot")
			root = THUMB[0] * (sx, 1, 1)
			self.add("thumb" + s, cone((x, 1.88, 0.98), root + 0.12 * THUMB[1] * (sx, 1, 1), 0.24, 0.215), 0.12, a, "foot")
			# The little finger: slim, free, outwards and a little ahead.
			self.add("little" + s, tube([(x + sx * 0.18, 1.86, 0.86), (x + sx * 0.46, 1.98, 0.66), (x + sx * 0.58, 2.14, 0.44)], (0.14, 0.12, 0.1)), 0.07, a, "foot", 0.02)
		self.toes("B", HIND_TOES, (0.34, 0.24), k=0.09, pad=(0.5, 0.52, 0.38))
		self.toes("F", FORE_TOES, (0.2, 0.165), k=0.05, at=F["ground"] - 0.06)
		self.hooves("B", HIND_TOES, H["ball"][0], 0.24, 0.5)
		self.hooves("F", FORE_TOES, F["ground"] - 0.06, 0.17, 0.27)
		skull, jaw = Trunk(SKULL), Trunk(JAW)
		self.add("skull", lambda P: skull(self.head_axes(P)), 0.2, self.head_w, "head")
		self.add("jaw", lambda P: jaw(self.head_axes(P)), 0.07, self.head_w, "jaw")
		self.head("cheek", (0.27, 1.12, -0.12), (0.13, 0.5, 0.26), 0.14, pair=True)
		self.head("brow", (0.385, 0.95, 0.53), (0.09, 0.34, 0.06), 0.09, rot=-12, pair=True)
		self.head("temple", (0.32, 0.45, 0.1), (0.17, 0.34, 0.36), 0.15, pair=True)

	def head_axes(self, P):
		return np.stack([P[:, 0], *self.head_ab(P)], 1)

	def hooves(self, fb, spread, y0, r, long):
		"""Broad blunt hooves that cap the toes."""
		x = (self.HIND if fb == "B" else self.FRONT)["x"]
		for s, sx in SIDES.items():
			for i, (deg, far) in enumerate(spread):
				d = np.array([sx * math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0.0])
				tip = np.array([sx * x, y0, 0]) + d * (far + r * 0.3)
				pts = [tip + d * long * t + (0, 0, z * r) for t, z in ((-0.4, 0.88), (0.25, 0.62), (0.8, 0.36), (1.0, 0.2))]
				self.spike(f"hoof{fb}{s}{i}", pts, (r * 1.06, r * 1.0, r * 0.66), f"Leg{fb}{s}_Hoof", self.horn_paint(tip, d, long, "claw"), 8, flat=((0, 0, 1), 0.66))

	def extras(self):
		for s, sx in SIDES.items():
			m = np.array([sx, 1, 1])
			root, d, long, r = THUMB[0] * m, THUMB[1] * m, *THUMB[2:]
			pts = [root + d * long * u + np.array([0, 0, 0.1]) * long * u * u for u in (0, 0.2, 0.5, 0.8, 1.0)]
			self.spike("thumb" + s, pts, (r, r * 1.02, r * 0.74, r * 0.38), f"LegF{s}_Hoof", self.horn_paint(root, d, long, "spike"), 10, uv=1.4)
		self.tongue(1.6, 2.15, 0.11)

	@staticmethod
	def horn_paint(root, d, long, key):
		"""Smooth horn, faintly streaked along its length: darker at the root, worn paler to the tip."""
		def paint(P, N, C):
			t = np.clip((P - root) @ d / long, 0, 1)
			streak = noise3(np.stack([N[:, 0] * 3 + 20, N[:, 2] * 3 + 20, t * 2], 1)) - 0.5
			c = mix(np.tile(C["root"] if key == "spike" else C[key] * 0.8, (len(P), 1)), C[key] if key == "spike" else np.minimum(C[key] * 1.35, 1), smoothstep(0.0, 0.5, t + 0.2 * streak))
			return c * ((1 + 0.22 * streak) * (0.84 + 0.24 * smoothstep(-0.4, 0.9, N[:, 2])))[:, None]
		return paint

	def detail(self, P):
		"""Hands and feet keep more of their triangles; the tail and the long flat flanks need few."""
		k = np.where(P[:, 2] < 1.4, 0.4, super().detail(P))
		return np.minimum(k, 1 - 0.4 * smoothstep(3.6, 4.4, P[:, 1]))

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Startle":  # it holds the rear for a moment; the stiff tail stays clear of the ground
			for i in range(len(self.TAIL_CUTS)):
				A[f"Tail{i + 1}"][0] -= 0.12 * A["Hips"][0]

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":
			if not leg["front"]:
				return self.stance(P, leg)
			air = spline(f, ((0, 0), (7, 0), (11, 1), (16, 1), (20, 0), (33, 0)))
			return self.air_follow(P, leg, dy=0.16 * self.HIP * air, dz=0.13 * self.HIP * air, pitch=-22 * air, blend=0.1 * self.HIP)
		if clip == "Struggle" and not leg["front"]:  # stamps, rolling off its long toes
			u = (t + (0.0 if leg["ground"].x < 0 else 0.5)) % 1.0
			up = math.sin(math.pi * u / 0.36) ** 1.3 if 0 < u < 0.36 else 0.0
			F, th = self.stance(P, leg, 0.02 * self.HIP, math.copysign(0.03 * self.HIP, leg["ground"].x))
			q = math.radians(-24) * up
			if th == 0:
				y, z = self.roll(leg, q)
				F, th = F + Vector((0, y, z + 0.05 * self.HIP * up)), q
			return F, th
		return super().leg_target(clip, t, f, key, leg, P)

	# -- colours --
	def horn(self, P):
		"""1 on the beak: its horn wraps the front of both jaws and climbs to just before the nostrils."""
		def f():
			a, b = self.head_ab(P)
			w = 0.05 * (fbm(P, 5.0, 2, 4) - 0.5)
			return smoothstep(-0.035, 0.035, a - 2.03 - 0.52 * np.clip(b + 0.42, 0, 1) + w) * self.in_face(P)
		return self.once("horn", P, f)

	def smooth_skin(self, P, region):
		return 1 - self.horn(P)

	def heights(self, P, region):
		"""(height over the middle of body or head: 1 top, -1 belly; how far a point stands out from the trunk as a limb, 0..1)."""
		def f():
			_, h = self.along(P)
			a, b = self.head_ab(P)
			head = np.isin(region, ["head", "jaw"])
			h = np.where(head, mix(h[:, None], (b / 0.55 - 0.1)[:, None], smoothstep(0.0, 0.8, a))[:, 0], h)
			return h, np.where(head, 0.0, smoothstep(0.0, 0.55, self.trunk(P)))
		return self.once("heights", P, f)

	def pattern(self, P, N, region, C):
		"""Dark back, pale belly, passing softly from the trunk into the limbs; broad bands or clear stripes over back and tail."""
		h, limb = self.heights(P, region)
		s, _ = self.along(P)
		a, b = self.head_ab(P)
		wob = self.once("wob", P, lambda: fbm(P, 0.75, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 2.0, 3, 2) - 0.5)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(P[:, 0]))
		back = smoothstep(-0.05, 0.9, h + 0.7 * wob + 0.35 * wild)
		low = smoothstep(-0.15, -0.8, h + 0.6 * wob + 0.25 * wild)
		foot = smoothstep(1.6, 0.4, P[:, 2] + 0.8 * wob)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.6 * limb), 0.55 * foot * limb))
		col = mix(col, C["belly"], 0.95 * low * (1 - limb) + 0.55 * inner * limb * (1 - foot))
		col = col * (1 + 0.28 * wob + 0.22 * wild)[:, None]
		u = s * self.trunk.L[-1]
		face = smoothstep(-0.1, 0.5, a) * np.isin(region, ["head", "jaw"])
		slow = self.once("slow", P, lambda: noise3(P * 0.7 + 12) - 0.5)
		if C["bands"]:
			w = bands(u + 0.7 * slow + 0.3 * wild + 0.25 * h, 1.7, 0.42, 0.32) * smoothstep(-0.6, 0.4, h + 0.5 * wob)
			col = mix(col, C["band"], C["bands"] * w * (1 - face) * (1 - 0.6 * limb))
		if "stripes" in C:  # they taper out down the flanks, and on the tail reach further round
			low = np.interp(u, [0, 5, 8, 12, 16, 20], [-0.9, -0.6, -0.35, -0.3, -0.1, 0.1])
			w = bands(u + 0.55 * slow + 0.3 * h, 1.12, 0.52 * smoothstep(low, 1.0, h) ** 0.7, 0.13) * smoothstep(low, low + 0.25, h)
			col = mix(col, C["band"], C["stripes"] * w * (1 - face) * (1 - smoothstep(0.5, 0.95, limb)))
			col = mix(col, C["band"], 0.5 * face * smoothstep(-0.5, 0.7, h + 0.6 * wob))
		# The face: dark along the bridge, a paler cheek.
		col = mix(col, C["belly"], 0.3 * face * smoothstep(0.35, -0.1, b + 0.3 * wob) * smoothstep(2.0, 1.3, a))
		k = self.horn(P)
		streak = noise3(np.stack([P[:, 0] * 9 + 20, b * 9 + 20, a * 1.6], 1)) - 0.5
		horn = C["beak"] * (0.95 + 0.4 * streak + 0.35 * smoothstep(2.15, 2.5, a) + 0.12 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		return mix(col, horn, k)


if __name__ == "__main__":
	main(Iguanodon)
