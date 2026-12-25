"""Farmerville gorilla generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/gorilla.py --preview     # options in zone6_common.py

A knuckle-walker on the shared four-legged armature: the LegF* bones are its long arms (LegF*_Hoof is the
fist), the LegB* bones its short legs. It has no tail bones. About 5 studs to the top of the crest.

Clips (24 fps): Idle 72, Walk 24 (knuckle walk), Run 14 (bound), Graze 96 (down low, one hand carries food to
the mouth), Startle 36 (rears up and beats its chest), Flee 12, Struggle 24 (upright, arms thrashing),
Exhausted 72 (sat back on its haunches, panting), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from zone6_common import (  # noqa: E402
	SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, ease, fur_strands, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid, sd_roundbox,
	sd_roundcone, seg_t, smin, smoothstep, spline)

ARM = dict(top=(1.06, 0.7, 3.3), joint=(1.36, 0.2, 1.86), foot=(1.1, 1.08, 0.58), ground=(1.1, 1.2))
LEG = dict(top=(0.5, -1.25, 1.95), joint=(0.7, -0.75, 1.14), foot=(0.62, -1.24, 0.32), ground=(0.62, -1.02))


def torso_w(P):
	# Along the sloping back.
	s = (P[:, 1] * 0.86 + (P[:, 2] - 2.6) * 0.5)
	wh = np.clip((-0.45 - s) / 0.8, 0, 1)
	wc = np.clip((s - 0.0) / 0.75, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(3.58, 3.48, P[:, 2]) * smoothstep(1.55, 1.8, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


class Gorilla(Z.Animal):
	SPECIES = "Gorilla"
	VARIANTS = ["Black", "Silverback", "Brown", "White"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 36, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.64, exc=1.5, lift=0.3, flex=32, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.38, exc=1.8, lift=0.5, flex=55, phase={"BL": 0.0, "BR": 0.1, "FL": 0.48, "FR": 0.58}),
		"Flee": dict(duty=0.33, exc=2.1, lift=0.6, flex=65, phase={"BL": 0.0, "BR": 0.06, "FL": 0.48, "FR": 0.55}),
	}
	VOXEL = 0.029
	TRIS = 5300
	MAX_TRIS = 15000  # about 6,000 of body, the rest is fur
	MAX_KB = 3072
	TEX_RES = 1024
	HEAD_LOOK = (0, -0.25, -0.05, 1.75)
	LO, HI = (-1.95, -2.35, -0.07), (1.95, 2.75, 5.25)
	SIZE = ((2.6, 3.75), (3.9, 4.7), (4.6, 5.2))  # with the fur
	TOE, HEEL, SHIFT_MAX, SOLE = 0.3, -0.2, 0.25, 0.5
	EYE = dict(r=0.072, sink=0.3, origin=(0.17, 1.5, 4.03), aim=(0.0, 1.0, 0.0), gaze=(0.24, 0.97, -0.04))
	LID = dict(open=34, low=-46, close=30, low_close=18, angry=20)
	LID_KIT = dict()  # the real lids rest in the head; LID open/low is the outline of the eye
	NECK = dict(at=(0, 1.12, 3.68), axis=(0, 0.75, 0.66), reach=1.6)
	SNOUT_Y, SNOUT_MAX = 2.1, 0.9
	START_AIR = 0

	# -- anatomy --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.25, 2.15), (0, -0.5, 2.55), "Root"),
			"Spine": ((0, -0.5, 2.55), (0, 0.2, 3.0), "Hips"),
			"Chest": ((0, 0.2, 3.0), (0, 0.8, 3.45), "Spine"),
			"Neck": ((0, 0.8, 3.45), (0, 1.3, 3.85), "Chest"),
			"Head": ((0, 1.3, 3.85), (0, 2.2, 3.95), "Neck"),
			"Jaw": ((0, 1.55, 3.6), (0, 2.1, 3.42), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.5, 1.42, 4.0), (sx * 0.62, 1.36, 4.16), "Head")
		for fb, L, par in (("F", ARM, "Chest"), ("B", LEG, "Hips")):
			for s, sx in SIDES.items():
				at = lambda p: (sx * p[0], p[1], p[2] if len(p) > 2 else 0.0)
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (at(L["top"]), at(L["joint"]), par)
				B[n + "Lower"] = (at(L["joint"]), at(L["foot"]), n + "Upper")
				B[n + "Hoof"] = (at(L["foot"]), at(L["ground"]), n + "Lower")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			out.append(Part(name, sdf, k, bones, region, tau=0.035))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("trunk", cone((0, -1.0, 2.2), (0, 0.45, 2.98), 0.84, 0.9), 0, torso_w, "torso")
		add("belly", ell((0, -0.25, 2.1), (0.9, 1.05, 0.8)), 0.4, torso_w, "torso")
		add("rump", ell((0, -1.28, 2.02), (0.8, 0.6, 0.66)), 0.35, torso_w, "torso")
		add("chest", ell((0, 0.72, 2.8), (0.84, 0.7, 0.76)), 0.35, torso_w, "torso")
		add("hump", ell((0, 0.3, 3.5), (1.05, 0.78, 0.5), rot_x(20)), 0.4, torso_w, "torso")
		for s, sx in SIDES.items():
			add("pec" + s, ell((sx * 0.4, 1.17, 2.98), (0.43, 0.3, 0.33)), 0.1, const_w(Chest=1), "torso")
		na, nb = (0, 0.7, 3.4), (0, 1.36, 3.92)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.6) / 0.4, 0, 1) * 0.7
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.74, 0.5), 0.25, neck_w, "torso")

		def nape_w(P):
			t = seg_t(P, (0, 1.12, 4.5), (0, 0.3, 3.65))
			wh, wc = np.clip(1 - t / 0.45, 0, 1), np.clip((t - 0.5) / 0.4, 0, 1)
			return {"Head": wh, "Neck": 1 - wh - wc, "Chest": wc}
		# The crest of the skull runs down the nape into the hump: there is no neck to see from the side.
		add("nape", cone((0, 1.08, 4.42), (0, 0.4, 3.75), 0.34, 0.62), 0.3, nape_w, "nape")
		add("skull", ell((0, 1.4, 4.08), (0.47, 0.52, 0.42)), 0.16, head_w, "head")
		add("crest", cone((0, 1.56, 4.35), (0, 1.12, 4.62), 0.15, 0.2), 0.32, const_w(Head=1), "crest")
		mirror = lambda P: np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.3, 1.42, 3.76), (0.24, 0.36, 0.4)), 0.16, head_w, "head")
			add("cheekbone" + s, ell((sx * 0.28, 1.8, 3.9), (0.13, 0.14, 0.12)), 0.09, const_w(Head=1), "face")
		add("face", ell((0, 1.7, 3.95), (0.36, 0.28, 0.34)), 0.1, head_w, "face")
		# One long, straight shelf of bone over both eyes.
		add("brow", lambda P: sd_roundcone(mirror(P), (0.0, 1.93, 4.2), (0.31, 1.84, 4.19), 0.085, 0.09), 0.09, const_w(Head=1), "brow")
		add("bridge", cone((0, 1.92, 4.1), (0, 2.05, 3.93), 0.075, 0.095), 0.08, const_w(Head=1), "face")
		add("muzzle", ell((0, 1.93, 3.68), (0.37, 0.38, 0.23), rot_x(-16)), 0.1, head_w, "face")
		add("lip", ell((0, 2.12, 3.64), (0.31, 0.2, 0.12)), 0.06, head_w, "face")
		add("jaw", ell((0, 1.86, 3.45), (0.31, 0.37, 0.16)), 0.06, head_w, "face")
		add("lowlip", ell((0, 2.12, 3.49), (0.25, 0.13, 0.065)), 0.05, const_w(Jaw=1), "face")
		for s, sx in SIDES.items():
			# The flat nose: a raised wing arching round each nostril.
			add("wing" + s, ell((sx * 0.115, 2.09, 3.86), (0.14, 0.1, 0.1), rot_y(sx * -14)), 0.04, const_w(Head=1), "nose")
			a, b = (sx * 0.47, 1.36, 4.0), (sx * 0.55, 1.32, 4.1)
			add("ear" + s, ell((sx * 0.51, 1.36, 4.05), (0.045, 0.095, 0.125), rot_z(sx * 25)), 0.03,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.5, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		for s, sx in SIDES.items():
			at = lambda p: (sx * p[0], p[1], p[2])
			# Arms.
			n = f"LegF{s}_"
			a, b, c = at(ARM["top"]), at(ARM["joint"]), at(ARM["foot"])
			add("shoulder" + s, ell((sx * 1.03, 0.62, 3.25), (0.52, 0.58, 0.6)), 0.25,
				(lambda n: lambda P: (lambda w: {"Chest": 1 - w, n + "Upper": w})(0.55 * smoothstep(0.75, 1.3, np.abs(P[:, 0]))))(n), "arm")

			def upper_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.65 * np.clip(1 - t / 0.4, 0, 1)
				wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
				return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperF" + s, cone(a, b, 0.47, 0.34), 0.07, upper_w, "arm")
			fat = tuple(np.array(b) * 0.62 + np.array(c) * 0.38)
			low = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.22, bottom=0.2)
			add("elbow" + s, cone(b, fat, 0.35, 0.41), 0.08, low, "arm")
			add("lowerF" + s, cone(fat, c, 0.41, 0.205), 0.08, low, "arm")
			hw = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.66, 0.46, P[:, 2])))(n)
			gx, gy = sx * ARM["ground"][0], ARM["ground"][1]
			add("fist" + s, lambda P, gx=gx, gy=gy: sd_roundbox(P, (gx, gy - 0.02, 0.31), (0.29, 0.21, 0.27), 0.15), 0.08, hw, "hand")
			for i in range(4):  # folded fingers: they stand on the middle knuckles
				x = gx + (i - 1.5) * 0.145
				add(f"finger{s}{i}", cone((x, gy + 0.2, 0.36), (x, gy + 0.14, 0.1), 0.088, 0.1), 0.03, hw, "hand")
			add("thumb" + s, cone((gx - sx * 0.29, gy - 0.08, 0.36), (gx - sx * 0.27, gy + 0.14, 0.24), 0.08, 0.075), 0.03, hw, "hand")
			# Legs.
			n = f"LegB{s}_"
			a, b, c = at(LEG["top"]), at(LEG["joint"]), at(LEG["foot"])

			def thigh_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.8 * np.clip(1 - t / 0.55, 0, 1)
				wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
				return {"Hips": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperB" + s, cone(a, b, 0.54, 0.4), 0.22, thigh_w, "leg")
			add("lowerB" + s, cone(b, c, 0.36, 0.23), 0.08, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.28, bottom=0.25), "leg")
			fw = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.42, 0.26, P[:, 2])))(n)
			gx, gy = sx * LEG["ground"][0], LEG["ground"][1]
			add("foot" + s, ell((gx, gy + 0.03, 0.17), (0.25, 0.46, 0.19)), 0.06, fw, "foot")
			for i in range(4):
				add(f"toe{s}{i}", ell((gx + sx * (-0.12 + i * 0.105), gy + 0.42 - 0.035 * i, 0.11), (0.065, 0.12, 0.105)), 0.03, fw, "foot")
			add("bigtoe" + s, cone((gx - sx * 0.2, gy + 0.05, 0.13), (gx - sx * 0.31, gy + 0.3, 0.1), 0.1, 0.085), 0.04, fw, "foot")
		return out

	def sdf(self, P):
		"""The parts, with the eyes set deep under the brow and the nostrils sunk in."""
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		for c, rad, k in (((0.19, 2.03, 4.04), (0.13, 0.16, 0.075), 0.07), ((0.095, 2.235, 3.845), (0.052, 0.08, 0.044), 0.03)):
			d = -smin(-d, sd_ellipsoid(q, c, rad), k)
		return np.maximum(d, -P[:, 2])

	def uv_scale(self, c):
		if c[1] > 1.6 and c[2] > 3.2:
			return 2.0
		if c[2] < 0.55:
			return 1.25
		return 1.0

	# -- coat --
	def coat(self, P, N):
		"""Locks of fur (fur_locks.py): long and shaggy on the arms, flanks and legs, short on the back of a grown
		male and the crown; none on the leather of the face, chest, hands and feet."""
		x, y, z = P.T
		ax = np.abs(x)
		region = self.regions(P)
		limb, up = np.isin(region, ["arm", "leg"]), np.isin(region, ["head", "crest", "nape"])
		ln = 0.36 + 0.08 * smoothstep(2.9, 1.9, z)
		ln = np.where(region == "arm", 0.38 + 0.14 * smoothstep(0.35, 0.0, y) * smoothstep(2.6, 1.8, z), ln)
		ln = np.where(limb, ln * (0.5 + 0.5 * smoothstep(0.4, 1.0, z)), ln)
		ln = np.where(up, 0.22 + 0.14 * smoothstep(1.6, 0.8, y), ln)
		soft = lambda c, r: _len((np.stack([ax, y, z], 1) - np.array(c)) / np.array(r)) < 1.0
		chest = (region == "torso") & (N[:, 1] > 0.2) & (soft((0.4, 1.36, 3.0), (0.42, 0.34, 0.32)) | soft((0.0, 1.3, 2.86), (0.32, 0.4, 0.27)))
		off = np.isin(region, ["face", "brow", "nose", "ear", "hand", "foot"]) | chest | (z < 0.42) | ((region == "arm") & (z < 0.62)) | (up & (y > 1.8)) | (up & (y > 1.6) & (z < 4.15) & (N[:, 1] > 0.6))
		ln = np.where(off, 0.0, ln)
		one = np.ones(len(P))
		crown = np.stack([0.5 * x, -0.9 * one, 0.55 * (y - 1.35) - 0.35 * smoothstep(0.25, 0.45, ax)], 1)
		body = np.stack([0.3 * x, -0.6 * one, -0.35 - 0.7 * smoothstep(0.3, 0.8, ax)], 1)
		down = np.stack([0.0 * x, -0.4 * one, -1.0 * one], 1)
		flow = np.where(up[:, None], crown, np.where(limb[:, None], down, body))
		return dict(length=ln, width=0.5 * ln, lift=np.where(up, 0.16, 0.2), flow=flow)

	SKIN = dict(skin=rgb(62, 56, 60), skin_l=rgb(112, 104, 108), lip=rgb(30, 26, 30), hand=rgb(54, 49, 53), iris=rgb(96, 54, 28))
	COATS = {
		"Black": dict(SKIN, fur=rgb(54, 50, 54), top=rgb(76, 70, 72), low=rgb(38, 35, 39), crest=rgb(72, 60, 58)),
		"Silverback": dict(SKIN, fur=rgb(56, 54, 59), top=rgb(78, 76, 80), low=rgb(39, 38, 42), crest=rgb(104, 66, 50), saddle=rgb(166, 166, 170)),
		"Brown": dict(SKIN, skin=rgb(74, 60, 56), skin_l=rgb(124, 104, 96), hand=rgb(64, 52, 50),
			fur=rgb(108, 80, 60), top=rgb(140, 106, 80), low=rgb(74, 54, 43), crest=rgb(146, 82, 48)),
		"White": dict(skin=rgb(226, 164, 150), skin_l=rgb(246, 200, 186), lip=rgb(160, 92, 88), hand=rgb(218, 156, 142), iris=rgb(96, 140, 180),
			fur=rgb(226, 214, 194), top=rgb(240, 231, 214), low=rgb(188, 172, 152), crest=rgb(230, 204, 164)),
	}

	def relief(self, P, N, region):
		"""Hair strands (lying down and back, up over the crown) and creases, the same for every coat."""
		key = len(P)
		cache = self.__dict__.setdefault("_relief", {})
		if key not in cache:
			x, y, z = P.T
			up = np.isin(region, ["head", "crest", "nape"])
			flow = np.where(up[:, None], np.stack([0.2 * x, np.full(len(P), -0.8), 0.7 * (y - 1.25)], 1), np.stack([0.25 * x, np.full(len(P), -0.45), np.full(len(P), -1.0)], 1))
			fine, tuft = fur_strands(P, N, flow, 0.035, 0.3), fur_strands(P, N, flow, 0.12, 0.7)
			cache[key] = 0.55 * fine + 0.6 * tuft, self.occlusion(P, N), Z.noise3(P * np.array([14, 14, 26])) - 0.5
		return cache[key]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((np.stack([ax, y, z], 1) - np.array(c)) / np.array(r)))
		line = lambda v, w: smoothstep(w, w * 0.3, np.abs(v))
		n = len(P)
		on_head = np.isin(region, ["head", "crest", "brow", "face", "nose", "ear"])
		hair, shut, rough = self.relief(P, N, region)
		col = np.tile(C["fur"], (n, 1))
		col = mix(col, C["top"], 0.7 * smoothstep(0.1, 0.95, nz))
		col = mix(col, C["low"], 0.7 * smoothstep(0.1, -0.8, nz))
		col = mix(col, C["low"], 0.4 * np.isin(region, ["arm", "leg"]) * smoothstep(1.5, 0.5, z))
		if "saddle" in C:
			edge = 0.1 * hair + 0.06 * np.sin(5 * ax + 3 * z)
			along = y * 0.86 + (z - 2.6) * 0.5 + edge
			sad = smoothstep(0.55, -0.05, along) * smoothstep(1.7, 2.5, z + 0.35 * nz + edge) * np.isin(region, ["torso", "leg"])
			col = mix(col, C["saddle"], 0.9 * sad)
		cap = np.isin(region, ["crest", "head", "nape"]) * smoothstep(4.25, 4.6, z + 0.35 * (y - 1.2) + 0.06 * hair) * smoothstep(0.7, 1.15, y)
		col = mix(col, C["crest"], 0.85 * cap)
		dark = variant != "White"
		col = col * (1 + (0.17 if dark else 0.07) * hair)[:, None]
		# Bare leather: chest, hands, feet, ears and face, finely wrinkled, with a dull shine where it faces up.
		skin = np.tile(C["skin"], (n, 1)) * (1 + 0.22 * rough)[:, None]
		skin = mix(skin, C["skin_l"], 0.5 * smoothstep(0.1, 0.85, nz))
		chest = np.maximum(soft((0.4, 1.36, 3.0), (0.4, 0.3, 0.3), 0.3), soft((0.0, 1.3, 2.86), (0.3, 0.35, 0.25), 0.3)) * (region == "torso") * smoothstep(0.1, 0.4, N[:, 1])
		col = mix(col, skin, 0.75 * chest * smoothstep(-0.5, 0.2, 2 * chest - 1 + 0.35 * hair))
		hand = np.where(region == "hand", smoothstep(0.54, 0.44, z + 0.04 * hair), np.where(region == "foot", smoothstep(0.34, 0.27, z + 0.03 * hair), 0.0))
		hc = mix(np.tile(C["hand"], (n, 1)) * (1 + 0.2 * rough)[:, None], C["skin_l"], 0.4 * smoothstep(0.3, 0.95, nz))
		col = mix(col, hc, hand)
		for i in (-1, 0, 1):  # between the fingers
			gap = smoothstep(0.022, 0.008, np.abs(ax - ARM["ground"][0] - i * 0.145)) * smoothstep(0.42, 0.36, z) * smoothstep(0.1, 0.4, N[:, 1])
			col = mix(col, C["lip"], 0.6 * gap * (region == "hand"))
		for i in range(5):  # between the toes
			gap = smoothstep(0.02, 0.007, np.abs(ax - LEG["ground"][0] + 0.17 - i * 0.105)) * smoothstep(-0.72, -0.64, y)
			col = mix(col, C["lip"], 0.55 * gap * (region == "foot") * (z < 0.24))
		# The bare face: from the brow to the chin, the hair closing in along a ragged edge.
		ey, ez = self.eyes["R"]["c"][1:]
		exx = abs(self.eyes["R"]["c"][0])
		half = np.interp(z, [3.3, 3.5, 3.7, 3.95, 4.2, 4.3], [0.27, 0.36, 0.4, 0.38, 0.42, 0.38]) + 0.02 * hair
		face = smoothstep(half + 0.035, half - 0.035, ax) * smoothstep(4.31, 4.26, z + 0.012 * hair) * smoothstep(1.56, 1.66, y + 0.02 * hair) * on_head * smoothstep(-0.1, 0.1, N[:, 1] + smoothstep(3.7, 3.5, z))
		face = np.maximum(face, np.where(region == "nose", 1.0, 0.95 * (region == "ear")))
		fc = skin.copy()
		fc = mix(fc, C["skin_l"], 0.4 * soft((0.0, 1.98, 4.24), (0.4, 0.14, 0.05), 0.6))  # light on the brow
		fc = mix(fc, C["skin_l"], 0.35 * soft((0.27, 1.92, 3.92), (0.1, 0.1, 0.07), 0.7))  # and on the cheekbones
		fc = mix(fc, C["lip"], 0.65 * soft((exx, ey + 0.05, ez), (0.15, 0.2, 0.085), 0.45))
		for k in range(3):  # folds under the eye and beside the nose
			t = np.clip((ax - 0.08) / 0.26, 0, 1)
			zz = ez - 0.075 - 0.045 * k - 0.05 * np.sin(math.pi * t) + 0.035 * t
			fc = mix(fc, C["lip"], 0.28 * line(z - zz, 0.022) * (ax > 0.09) * (ax < 0.34 - 0.04 * k))
		for k in range(3):  # wrinkles over the bridge of the nose
			fc = mix(fc, C["lip"], 0.25 * line(z - 4.09 + 0.045 * k - 0.15 * ax, 0.02) * (ax < 0.08))
		fold = 0.2 + 0.42 * (3.92 - z)  # from the wing of the nose down round the mouth
		fc = mix(fc, C["lip"], 0.3 * line(ax - fold, 0.035) * smoothstep(3.95, 3.88, z) * smoothstep(3.55, 3.65, z))
		# Nose: light round the wings, dark nostrils and the groove over them.
		wing = (region == "nose").astype(float)
		q = _len((np.stack([ax, z], 1) - np.array([0.1, 3.843])) / np.array([0.054, 0.042]))
		front = smoothstep(0.05, 0.35, N[:, 1]) * (y > 2.02)
		fc = mix(fc, C["skin_l"], 0.45 * smoothstep(0.55, 0.15, np.abs(q - 1.75)) * wing * smoothstep(-0.5, 0.3, nz))
		fc = mix(fc, C["lip"] * 0.4, smoothstep(1.25, 0.8, q) * front)
		fc = mix(fc, C["lip"], 0.5 * line(ax, 0.018) * front * (z < 3.92) * (z > 3.72))
		# The wide thin mouth, and hair-fine wrinkles across the lips.
		mz = 3.555 - 0.1 * np.clip(ax - 0.16, 0, 1)
		mouth = line(z - mz, 0.026) * smoothstep(0.37, 0.33, ax) * smoothstep(1.86, 1.92, y)
		fc = mix(fc, C["lip"], 0.16 * smoothstep(0.2, 0.8, np.sin(ax * 105)) * smoothstep(0.13, 0.05, np.abs(z - mz)) * (y > 2.0))
		fc = mix(fc, C["skin_l"], 0.3 * line(z - mz - 0.05, 0.03) * (ax < 0.3) * (y > 2.0))
		fc = mix(fc, C["lip"] * 0.6, 0.95 * mouth)
		col = mix(col, fc, face)
		ear = (region == "ear") * smoothstep(0.7, 0.4, _len((P[:, 1:] - np.array([1.37, 4.05])) / np.array([0.09, 0.12])))
		col = mix(col, C["lip"], 0.6 * ear)
		shade = (1 - 0.38 * shut) * (0.97 + 0.06 * smoothstep(-0.2, 0.9, nz))
		return col * shade[:, None]

	def eye_look(self, variant):
		# An off-white ball round a smaller iris, set a little towards the nose: white stays in the squint's slit.
		return dict(iris=self.COATS[variant]["iris"], pupil=22, ring=34, iris_at=(0, 6), lid=0.9, sclera=rgb(236, 228, 218), limbus=0.5)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def ears(a, r=None):
			b["EarL"], b["EarR"] = (Rx(a), None), (Rx(a if r is None else r), None)
		if clip == "Idle":
			br = s(3)
			b["Hips"] = (Ry(1.2 * s(1)), v(0.04 * s(1), 0, -0.03))
			b["Spine"] = (Rx(0.8 * br), None)
			b["Chest"] = (Rx(0.9 * br), v(0, 0, 0.018 * br))
			b["Neck"] = (Rz(9 * s(1)) @ Rx(1.5 * s(2)), None)
			b["Head"] = (Rz(11 * s(1)) @ Ry(-4 * s(1)) @ Rx(2.5 * s(2)), None)
			b["Jaw"] = (Rx(-3 * pulse(t, 0.55, 0.1) * (1 + s(8))), None)
			ears(12 * pulse(t, 0.35, 0.04), 12 * pulse(t, 0.72, 0.04))
		elif clip == "Walk":
			b["Hips"] = (Rz(4 * s(1, 0.05)) @ Ry(3.5 * s(1)), v(0, 0, -0.1 + 0.03 * s(2, 0.1)))
			b["Spine"] = (Rz(-3 * s(1, 0.05)) @ Ry(-1 * s(1)), None)
			b["Chest"] = (Rz(-5 * s(1, 0.1)) @ Ry(-4 * s(1, 0.25)) @ Rx(1.2 * s(2, 0.3)), v(0, 0, 0.03 * s(2, 0.35)))
			b["Neck"] = (Rz(4 * s(1, 0.1)) @ Rx(-7 + 2.5 * s(2, 0.1)), None)
			b["Head"] = (Rz(2 * s(1, 0.1)) @ Ry(2 * s(1, 0.2)) @ Rx(6 - 2 * s(2, 0.1)), None)
			ears(0)
		elif clip in ("Run", "Flee"):
			A = 1.3 if clip == "Flee" else 1.0
			b["Hips"] = (Rx(-3 + A * 10 * c(0.27)), v(0, 0, -0.18 + 0.12 * A * math.cos(TAU * 2 * (t - 0.4))))
			b["Spine"] = (Rx(A * -6 * c(0.02)), None)
			b["Chest"] = (Rx(A * -5 * c(0.02)), None)
			b["Neck"] = (Rx(-8 - A * 5 * c(0.27)), None)
			b["Head"] = (Rx(9 - A * 4 * c(0.33)), None)
			b["Jaw"] = (Rx(-12 - 4 * c(0.3) if clip == "Flee" else -3), None)
			ears(-14 if clip == "Flee" else -4)
		elif clip == "Graze":
			chew = s(12) * smoothstep(0.0, 0.1, (2 * t - 0.42) % 1.0) * smoothstep(0.6, 0.5, (2 * t - 0.42) % 1.0)
			b["Hips"] = (Rx(-17 + 0.5 * s(3)), v(0, -0.12, -0.32))
			b["Spine"] = (Rx(-9 + 0.6 * s(3)), None)
			b["Chest"] = (Rz(-3) @ Rx(-10 + 0.6 * s(3)), None)
			b["Neck"] = (Rz(3 * s(1)) @ Rx(-24 + 2 * s(2, 0.2)), None)
			b["Head"] = (Rz(3 * s(1, 0.1)) @ Ry(3 * s(2)) @ Rx(26 + 3 * s(2, 0.25)), None)
			b["Jaw"] = (Rx(-5 - 5 * chew), None)
			ears(10 * pulse(t, 0.3, 0.04), 10 * pulse(t, 0.77, 0.04))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (3, -0.18), (10, 1.06), (13, 1.0), (26, 1.0), (34, -0.05), (36, 0))
			beat = math.sin(TAU * f / 3) * q((0, 0), (10, 0), (12, 1), (25, 1), (27, 0), (36, 0))
			b["Hips"] = (Rx(33 * up), v(0, -0.02 * up, 0.12 * up + q((0, 0), (3, -0.12), (8, 0), (31, 0), (33.5, -0.1), (36, 0))))
			b["Spine"] = (Rx(9 * up + 1.0 * beat), None)
			b["Chest"] = (Rz(4 * beat) @ Rx(6 * up - 1.0 * beat), v(0, 0, 0.02 * beat))
			b["Neck"] = (Rx(-16 * up), None)
			b["Head"] = (Rz(q((0, 0), (11, 0), (15, 9), (21, -9), (26, 0), (36, 0))) @ Rx(q((0, 0), (3, -5), (10, -8), (16, -4), (26, -14), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (6, -6), (11, -25), (25, -23), (31, -4), (36, 0))), None)
			ears(-14 * max(up, 0))
		elif clip == "Struggle":
			b["Hips"] = (Rz(7 * s(1)) @ Rx(31 + 6 * s(2, 0.1)), v(0.05 * s(1), 0, -0.02 + 0.07 * s(2)))
			b["Spine"] = (Rz(-9 * s(1)) @ Ry(6 * s(1, 0.1)) @ Rx(6), None)
			b["Chest"] = (Rz(-10 * s(1)) @ Ry(8 * s(1, 0.15)) @ Rx(4 + 4 * s(2, 0.3)), None)
			b["Neck"] = (Rz(14 * s(1, 0.35)) @ Rx(-16 + 7 * s(2, 0.3)), None)
			b["Head"] = (Rz(16 * s(1, 0.25)) @ Ry(-12 * s(1, 0.25)) @ Rx(-6 + 10 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-20 - 6 * s(3)), None)
			ears(-14)
		elif clip == "Exhausted":
			br = s(5) + 0.2 * s(10)
			b["Hips"] = (Ry(1.5 * s(1)) @ Rx(9), v(0.03 * s(1), -0.15, -0.84 + 0.012 * br))
			b["Spine"] = (Rx(-5 + 1.8 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(-9 + 1.8 * br), v(0, 0, 0.04 * br))
			b["Neck"] = (Rz(4 * s(1, -0.1)) @ Rx(-25 + 3 * s(5, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.18)) @ Ry(5 * s(1)) @ Rx(-3 + 3 * s(5, -0.2)), None)
			b["Jaw"] = (Rx(-15 - 5 * s(5, -0.1)), None)
			ears(-8)
		return b

	def on(self, P, bone, p):
		"""Where the rest-pose point p is while it moves with a bone."""
		return P[bone] @ self.rig.rest[bone].inverted() @ Vector(p)

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
		if s > 0:  # long feet: the swing clears the toes and the heel
			ahead, behind = (0.36, 0.14) if leg["front"] else (0.78, 0.23)
			h = leg["fet"].z
			sole = F.z - h * math.cos(th) + min(ahead * math.sin(th), -behind * math.sin(th))
			F.z += max(0.0, 0.1 * min(1.0, 6 * s, 6 * (1 - s)) - sole)
		return F, th

	def leg_target(self, clip, t, f, key, leg, P):
		self.hold.pop(key, None)
		side = 1.0 if leg["ground"].x > 0 else -1.0
		out = Vector((side, -0.25, -0.35))  # elbows out
		if not leg["front"]:
			return None
		if clip == "Startle":
			w = ease(max(0.0, min(1.0, spline(f, [(0, 0), (3, 0), (10.5, 1), (26, 1), (33, 0), (36, 0)]))))
			if w == 0:
				return None
			# Each fist lands on the chest three times, left and right in turn.
			away = 0.5 + 0.5 * math.cos(TAU * (f / 6 + (0.0 if side < 0 else 0.5)))
			F = self.on(P, "Chest", (side * (0.55 + 0.4 * away), 1.35 + 0.35 * away, 2.2 - 0.2 * away))
			F = leg["fet"].lerp(F, w) + Vector((side * 0.35, 0.45, 0)) * math.sin(math.pi * w)
			self.hold[key] = (leg["pole"].lerp(out, w).normalized(), 0.75 * w)
			return F, 0.0
		if clip == "Struggle":
			a = TAU * (2 * t + (0.0 if side < 0 else 0.5))
			F = self.on(P, "Chest", (side * (1.35 + 0.3 * math.cos(a)), 1.75 + 0.45 * math.sin(a), 3.75 + 0.75 * math.cos(a)))
			self.hold[key] = (out.normalized(), 1.0)
			return F, 0.0
		if clip == "Graze":
			if side < 0:  # leans on this arm
				self.hold[key] = (Vector((side * 0.9, -0.5, 0.3)).normalized(), 0.0)
				return self.stance(P, leg, 0.0, side * 0.25)
			u = (2 * t) % 1.0  # pick, carry, hold at the mouth, back down
			w = ease(max(0.0, min(1.0, spline(u, [(0, 0), (0.14, 0), (0.4, 1), (0.76, 1), (1.0, 0)]))))
			mouth = self.on(P, "Head", (0.24, 2.42, 3.2))
			pick = Vector((0.95, 1.95, 0.6))
			F = pick.lerp(mouth, w) + Vector((0.2, 0.12, 0)) * math.sin(math.pi * w)
			self.hold[key] = (Vector((0.95, -0.45, 0.35)).normalized(), w)
			return F, 0.0
		if clip == "Exhausted":
			self.hold[key] = (Vector((side * 0.8, -0.6, 0)).normalized(), 0.0)
			return self.stance(P, leg, -0.12, side * 0.12)
		return None

	def view(self, name):
		cam = super().view(name)  # room for the arms and for standing up
		cam.data.lens *= 0.74
		cam.location.z += 0.5
		return cam

	ACTION = (("Startle", (6, 12, 15, 18, 30), "q"),) + Z.Animal.ACTION[1:]

	hold: dict = {}  # arm -> (elbow direction, how much the fist follows the forearm), set by leg_target

	def pose(self, clip, f):
		self.hold = {}
		return super().pose(clip, f)

	def solve_leg(self, basis, P, leg, F, theta):
		pole, relax = self.hold.get(leg["key"], (leg["pole"], 0.0))
		super().solve_leg(basis, P, dict(leg, pole=pole), F, theta)
		if relax > 0:
			ho = leg["ho"]
			q = basis[ho].to_quaternion().slerp(Matrix.Identity(3).to_quaternion(), relax)
			basis[ho] = q.to_matrix().to_4x4()
			P[ho] = self.rig.frame0(P, ho) @ basis[ho]


if __name__ == "__main__":
	Z.main(Gorilla)
