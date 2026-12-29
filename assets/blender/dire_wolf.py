"""Farmerville dire wolf generator (Blender 5.x, run as a Python module).

    python assets/blender/dire_wolf.py --preview     # options in zone6_common.py, --draft in gem_common.py

One mesh, rig and set of clips; four coats: Grey, Rust, Black, Cream. Aenocyon dirus: a grey wolf's plan, but heavier, with a
bigger head, wider cheekbones, smaller ears and thicker, shorter lower legs. It stands on the red fox's bones and feet
(red_fox.py, jungle_cats.py) with a trunk, a head and a coat of its own.

Measured on photos of wolves and on dire wolf skulls. Of the shoulder height: head 0.49 long, chest to rump 1.2, belly 0.43
above the ground, trunk 0.37 wide, hock 0.27, tail to the hock. Of the head's length: muzzle 0.43, muzzle 0.37 deep and 0.29
wide, cheeks 0.75 wide without and as wide as the head is long with the ruff, ears 0.28 high. The eyes are 1.6 nose pads
apart, 0.3 of the width of the face with its fur, slanted 14 degrees; the mouth ends before them.

The winter coat is some 2550 curved locks of hair, each with its own patch of the texture: pale at the root and black at the
tip over the back, as a wolf's guard hairs are. The face, the ears and the lower legs are smooth, painted hair by hair.

Clips (24 fps): Idle 72, Walk 30 (four beats, the head low), Run 15 (a long floating trot), Graze 96 (sniffs along the
ground, then gnaws), Startle 36 (a leap back and a snarl), Flee 12 (a rotary gallop), Struggle 26 (braced on all fours, shaking
its head), Exhausted 72 (panting with the tongue out), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector  # noqa: F401

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import skin_detail as S  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import jpeg_images  # noqa: E402
from gem_common import GemAnimal, main  # noqa: E402
from jungle_cats import GAPE, JungleCat, mirror  # noqa: E402
from red_fox import TONGUE, TOOTH, RedFox  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

EAR = np.array((0.245, 0.03, 0.27))  # foot of the right ear, head units
EAR_Z, EAR_R = (0.0, 0.17, 0.345), (0.17, 0.116, 0.022)  # up the ear, from its foot to the middle of the small round tip; half width there
NOSE = np.array((0, 1.0, -0.16))
LIPS = ((0.44, -0.222), (0.5, -0.236), (0.56, -0.256), (0.62, -0.28), (0.68, -0.297), (0.75, -0.307), (0.9, -0.312), (1.0, -0.31))  # the mouth line from the side: y, z
CORNER = 0.565  # where the mouth ends


def rows(v):
	return v / np.maximum(_len(v), 1e-6)[:, None]


class DireWolf(RedFox):
	SPECIES = "DireWolf"
	VARIANTS = ["Grey", "Rust", "Black", "Cream"]
	K = 1.24
	HEAD_S = 1.15
	HEAD_XYZ = np.array((1.1, 0.95, 1.02)) * HEAD_S  # a head unit across, along and up: broad for its length
	HIPS, WAIST, RIBS, NAPE, HEAD = (-1.42, 2.42), (-0.55, 2.5), (0.35, 2.5), (1.25, 2.5), (1.8, 2.98)
	FORE = dict(x=0.33, blade=(0.98, 2.72), joint=(1.34, 1.98), elbow=(0.98, 1.5), wrist=(1.1, 0.4), ground=1.28)
	HIND = dict(x=0.335, joint=(-1.42, 2.28), knee=(-1.14, 1.52), hock=(-1.72, 0.84), ball=(-1.58, 0.18), ground=-1.45)
	# The trunk: y -> top, bottom, half width. Deep and narrow at the chest, level along the back, a belly that rises a little.
	TRUNK = np.array([
		(-1.94, 2.52, 2.1, 0.18), (-1.76, 2.75, 1.8, 0.39), (-1.4, 2.88, 1.63, 0.5), (-1.0, 2.9, 1.58, 0.51), (-0.5, 2.88, 1.52, 0.52),
		(0.0, 2.89, 1.43, 0.55), (0.5, 2.94, 1.34, 0.58), (0.95, 2.98, 1.32, 0.57), (1.3, 2.93, 1.45, 0.51), (1.55, 2.78, 1.7, 0.38), (1.72, 2.57, 2.03, 0.2)])
	STAND = dict(pitch=0.0, at=0.0, feet=dict(FL=0.06, FR=-0.06, BL=-0.1, BR=0.04), shank=dict(BL=0, BR=0))
	VOXEL = 0.0215
	TRIS, LOCKS, MAX_TRIS = 5000, 2560, 14000
	TEX_RES, SKIN, MAX_KB = 2048, 0.8, 5120  # SKIN: the side of the square of the texture that isn't hair
	HINGE = np.array((0, 0.42, -0.235))
	SIZE = ((1.1, 2.2), (7.0, 7.9), (4.3, 4.85))
	LID_KIT = dict(cover=0.36, rise=0.2, angry=7, lash=4, margin=12, crease=0)
	CLIPS = {"Idle": 72, "Walk": 30, "Run": 15, "Graze": 96, "Startle": 36, "Flee": 12, "Struggle": 26, "Exhausted": 72}
	GAITS0 = {
		"Walk": dict(duty=0.62, exc=2.0, ahead=(0.46, 0.44), lift=(0.13, 0.13), top=(0.42, 0.5), off=(0.85, 0.85), land=(0.7, 0.45), phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Run": dict(duty=0.4, exc=2.3, ahead=(0.46, 0.44), lift=(0.3, 0.3), top=(0.42, 0.46), off=(0.4, 0.3), land=(0.3, 0.35), phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
		"Flee": dict(duty=0.27, exc=2.5, ahead=(0.46, 0.4), lift=(0.36, 0.38), top=(0.41, 0.42), off=(0.35, 0.0), land=(0.2, 0.25), phase={"BL": 0.0, "BR": 0.09, "FR": 0.43, "FL": 0.53}),
	}
	# Modelling on the face, over the parts: (middle, reach, height), head units, for x > 0.
	RELIEF = (
		((0.185, 0.5, 0.04), (0.08, 0.09, 0.06), -0.022),  # the eye socket
		((0.105, 0.56, 0.055), (0.045, 0.1, 0.07), -0.022),  # its inner corner, beside the bridge
		((0.0, 0.42, 0.24), (0.045, 0.2, 0.12), -0.018),  # the furrow of the forehead
		((0.13, 0.4, 0.23), (0.08, 0.13, 0.07), 0.014),  # the brow
		((0.27, 0.36, -0.05), (0.07, 0.14, 0.05), 0.022),  # the cheek bone
		((0.21, 0.56, -0.12), (0.07, 0.09, 0.09), -0.024),  # the hollow under it, before the cheek
		((0.105, 0.86, -0.23), (0.07, 0.1, 0.06), 0.014),  # the lip pads
		((0.0, 1.0, -0.25), (0.018, 0.08, 0.05), -0.018),  # the split under the nose
	)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k) for c, g in self.GAITS0.items()}
		self.SOLE = 0.42 * k
		self.LO, self.HI = (-1.0 * k, -3.4 * k, -0.06), (1.0 * k, 3.1 * k, 3.95 * k)
		at = lambda *p: tuple(self.from_head(np.array(p, float)) * k)
		h = self.HEAD_S * k
		self.SNOUT_Y, self.SNOUT_MAX = at(0, 0.8, 0)[1], 0.35 * k
		self.EYE = dict(r=0.066 * h, sink=0.5, origin=at(0.106, 0.25, 0.05), aim=(0.2, 0.98, 0), gaze=(0.4, 0.915, 0.02))
		self.LID = dict(open=19, low=-26, close=21, low_close=20, angry=10)  # the outline of the eye at rest
		self.NECK = dict(at=(0, 1.38 * k, 2.55 * k), axis=(0, 0.8, 0.6), reach=1.5 * k)
		self.HEAD_LOOK = (0, -0.2 * h, -0.06 * h, 1.75 * h)
		Z.Animal.__init__(self, voxel_scale)
		if voxel_scale > 1:
			self.TEX_RES = 1024

	def to_head(self, P):
		return (P - (0, *self.HEAD)) / self.HEAD_XYZ

	def from_head(self, p):
		return np.asarray(p) * self.HEAD_XYZ + (0, *self.HEAD)

	def make_eye(self, sx):
		"""Slanted down to the nose."""
		e = Z.Animal.make_eye(self, sx)
		a = sx * math.radians(14)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	def lips_z(self, q):
		"""Height of the closed lips, head units; the upper lip hangs a little lower at the sides."""
		y, z = np.array(LIPS).T
		return np.interp(q[:, 1], y, z) - 0.03 * np.clip(np.abs(q[:, 0]) - 0.02, 0, 0.13)

	# -- anatomy --
	def tail(self):
		"""Bushy and straight, hanging from the rump to the hocks."""
		pts = [(-1.82, 2.6), (-2.08, 2.46), (-2.28, 2.14), (-2.42, 1.76), (-2.54, 1.38), (-2.66, 1.02), (-2.78, 0.74)]
		rad = [0.15, 0.18, 0.23, 0.265, 0.265, 0.2, 0.06]
		x = np.linspace(0, len(pts) - 1, 26)
		key = lambda i: [spline(v, [(j, p[i]) for j, p in enumerate(pts)]) for v in x]
		out = np.array([np.zeros(len(x)), key(0), key(1)]).T
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.interp(x, range(len(rad)), rad), L / L[-1]

	def bones(self):
		B = JungleCat.bones(self)
		h = lambda *p: tuple(self.from_head(np.array(p, float)) * self.K)
		B["Head"] = (B["Head"][0], h(0, 1.0, 0), "Neck")
		B["Jaw"] = (h(*self.HINGE), h(0, 1.0, -0.34), "Head")
		B["Tongue"] = (h(0, 0.5, -0.28), h(0, 0.7, -0.3), "Jaw")
		B["TongueTip"] = (h(0, 0.7, -0.3), h(0, 0.88, -0.3), "Tongue")
		for s, sx in SIDES.items():
			foot = EAR * (sx, 1, 1)
			B["Ear" + s] = (h(*foot), h(*(foot + self.ear_turn(sx) @ (0, 0, 0.32))), "Head")
		return B

	@staticmethod
	def ear_turn(sx):
		"""From the ear's own axes (x across, y the way it opens, z to the tip): leaning out, open to the front and side."""
		return rot_z(-sx * 30) @ rot_y(sx * 21) @ rot_x(-3)

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			K = self.K
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=0.036))

		def on_head(name, sdf, k, region="head", bones=const_w(Head=1)):
			H = self.HEAD_S
			add(name, lambda P: sdf(self.to_head(P)) * H, k * H, lambda P: bones(self.to_head(P)), region)

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def two(a, b, w):  # w(P): share of bone b
			return lambda P: (lambda v: {a: 1 - v, b: v})(w(P))

		def trunk_w(P):
			y = P[:, 1]
			wh, wc = smoothstep(-0.05, -1.0, y), smoothstep(-0.05, 0.9, y)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add("trunk", self.trunk_sdf, 0, trunk_w, "torso")

		def neck_w(P):
			t = seg_t(P, (0, *self.NAPE), (0, *self.HEAD))
			wc, wh = smoothstep(0.5, -0.4, t), smoothstep(0.5, 1.2, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone((0, 0.95, 2.36), (0, 1.66, 2.86), 0.63, 0.5), 0.3, neck_w, "torso")
		add("bib", ell((0, 1.42, 2.2), (0.43, 0.38, 0.6), rot_x(-22)), 0.3, neck_w, "torso")
		for s, sx in SIDES.items():
			F, H = "LegF" + s, "LegB" + s
			x = sx * self.FORE["x"]
			sh = two("Chest", F + "_Shoulder", lambda P: np.full(len(P), 0.7))
			add("shoulder" + s, ell((sx * 0.35, 1.1, 2.14), (0.24, 0.42, 0.62), rot_x(24)), 0.2, sh, "torso")
			upper = lambda P, F=F: (lambda t: {F + "_Shoulder": 0.7 * smoothstep(0.7, 0.0, t), F + "_Upper": 1 - 0.7 * smoothstep(0.7, 0.0, t)})(seg_t(P, (0, *self.FORE["joint"]), (0, *self.FORE["elbow"])))
			add("arm" + s, cone((x, 1.24, 1.88), (x, 1.0, 1.5), 0.31, 0.25), 0.2, upper, "leg")
			fa = lambda P, F=F: (lambda t: (lambda u, l: {F + "_Upper": u, F + "_Hoof": l, F + "_Lower": 1 - u - l})(0.5 * smoothstep(0.22, 0.0, t), 0.5 * smoothstep(0.82, 1.0, t)))(seg_t(P, (0, *self.FORE["elbow"]), (0, *self.FORE["wrist"])))
			add("forearm" + s, cone((x, 1.02, 1.42), (x, 1.1, 0.46), 0.24, 0.165), 0.1, fa, "leg")
			paw = two(F + "_Lower", F + "_Hoof", lambda P: 0.5 + 0.5 * smoothstep(0.4, 0.22, P[:, 2]))
			add("knee" + s, ell((x, 1.11, 0.45), (0.172, 0.175, 0.16)), 0.06, paw, "leg")
			add("wrist" + s, cone((x, 1.1, 0.42), (x, 1.2, 0.16), 0.157, 0.155), 0.05, paw, "paw")
			H_ = self.HIND
			x2 = sx * H_["x"]
			for n, c, g, wide in ((F, x, self.FORE["ground"], 0.098), (H, x2, H_["ground"], 0.09)):
				only = const_w(**{n + "_Hoof": 1})
				add("paw" + n, ell((c, g - 0.0, 0.115), (1.95 * wide, 0.22, 0.13)), 0.05, only, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):  # four toes, the middle ones ahead, each with its blunt claw
					y = g + 0.2 - 0.05 * abs(i)
					add(f"toe{n}{i}", ell((c + i * wide, y, 0.095), (0.62 * wide, 0.118, 0.095)), 0.02, only, "paw")
			# Hind leg: a furry thigh, an open shin, the point of the hock and a long upright foot.
			x = x2
			th = two("Hips", H + "_Upper", lambda P: 0.12 + 0.8 * smoothstep(2.3, 1.65, P[:, 2] - 0.25 * (P[:, 1] + 1.4)))
			add("haunch" + s, ell((sx * 0.28, -1.4, 2.18), (0.27, 0.5, 0.58), rot_x(-8)), 0.18, two("Hips", H + "_Upper", lambda P: 0.1 + 0.5 * smoothstep(2.5, 1.8, P[:, 2])), "torso")
			add("thigh" + s, cone((x, -1.36, 2.0), (x * 1.03, -1.18, 1.52), 0.37, 0.255), 0.16, th, "leg")
			add("ham" + s, cone((x, -1.6, 1.95), (x, -1.44, 1.42), 0.27, 0.18), 0.14, th, "leg")
			shin = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Upper": u, H + "_Hock": l, H + "_Lower": 1 - u - l})(0.5 * smoothstep(0.3, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["knee"]), (0, *self.HIND["hock"])))
			add("shin" + s, cone((x, -1.16, 1.47), (x, -1.67, 0.87), 0.225, 0.137), 0.1, shin, "leg")
			add("calf" + s, cone((x, -1.38, 1.38), (x, -1.71, 0.97), 0.175, 0.108), 0.1, shin, "leg")
			foot = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Lower": u, H + "_Hoof": l, H + "_Hock": 1 - u - l})(0.5 * smoothstep(0.2, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["hock"]), (0, *self.HIND["ball"])))
			add("foot" + s, cone((x, -1.745, 0.85), (x, -1.6, 0.18), 0.137, 0.142), 0.05, foot, "leg")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.along_tail(P)
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in (0.25, 0.5, 0.75)]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		# The head: a high broad skull, wide cheek bones, a gentle stop, a deep straight muzzle, and cheeks that swell into the ruff.
		on_head("skull", ell((0, 0.02, 0.085), (0.335, 0.36, 0.3)), 0.14)
		on_head("forehead", ell((0, 0.28, 0.105), (0.235, 0.26, 0.19), rot_x(-14)), 0.12)
		on_head("bridge", cone((0, 0.45, 0.025), (0, 0.9, -0.14), 0.135, 0.104), 0.07)
		on_head("muzzle", cone((0, 0.44, -0.135), (0, 0.845, -0.21), 0.205, 0.16), 0.07, "muzzle")
		on_head("jaw", cone((0, 0.25, -0.24), (0, 0.82, -0.33), 0.18, 0.102), 0.07, "muzzle")
		for s, sx in SIDES.items():
			on_head("cheekbone" + s, ell((sx * 0.245, 0.29, -0.02), (0.15, 0.22, 0.13)), 0.1)
			on_head("masseter" + s, ell((sx * 0.25, 0.13, -0.17), (0.2, 0.29, 0.23)), 0.14)
			on_head("brow" + s, cone((sx * 0.085, 0.5, 0.135), (sx * 0.215, 0.405, 0.145), 0.052, 0.045), 0.07)
			for i, (y, z, w, r) in enumerate(((-0.05, 0.02, 0.44, 0.18), (-0.06, -0.17, 0.53, 0.2), (-0.03, -0.37, 0.45, 0.2))):
				on_head(f"ruff{s}{i}", cone((sx * 0.24, y + 0.08, z + 0.04), (sx * w, y - 0.09, z - 0.07), r, 0.08), 0.16, "ruff")
			foot, turn = EAR * (sx, 1, 1), self.ear_turn(sx)

			def blade(P, foot=foot, turn=turn, lo=0.0, dy=0.0, thin=0.0, top=0.0, flat=0.56):
				"""Two round cones pressed flat: broad at the foot, bulging sides, a small round tip."""
				q = ((P - foot) @ turn - np.array((0, dy, 0))) / (1, flat, 1)
				a, b, c = (np.array((0, 0, z)) for z in (EAR_Z[0] + lo, EAR_Z[1], EAR_Z[2] - top))
				r = np.maximum(np.array(EAR_R) - thin, 0.008)
				return smin(sd_roundcone(q, a, b, r[0], r[1]), sd_roundcone(q, b, c, r[1], r[2]), 0.02) * flat
			on_head("ear" + s, lambda P, blade=blade: np.maximum(blade(P), -blade(P, dy=0.105, thin=0.03, top=0.03, lo=0.07, flat=0.7)), 0.06, "ear",
				(lambda n, foot, turn: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(-0.02, 0.12, ((P - foot) @ turn)[:, 2])))("Ear" + s, foot, turn))
		on_head("nose", ell((0, 0.985, -0.162), (0.091, 0.065, 0.075), rot_x(-10)), 0.022, "nose")
		on_head("chin", ell((0, 0.845, -0.395), (0.092, 0.085, 0.045)), 0.05, "muzzle")
		return out

	def keep_detail(self, ob, mod):
		"""The face keeps about twice the triangles for its size: the rest lies under the hair."""
		co = self.to_head(np.array([v.co[:] for v in ob.data.vertices]) / self.K)
		w = smoothstep(0.1, 0.3, co[:, 1]) * smoothstep(-0.75, -0.55, co[:, 2])
		w = np.maximum(w, 1.7 * smoothstep(0.3, 0.4, co[:, 2]) * (np.abs(co[:, 1]) < 0.3))  # the ears most of all
		g = ob.vertex_groups.new(name="keep")
		for i, q in enumerate(1 - 0.5 * w):
			g.add([i], float(q), "REPLACE")
		mod.vertex_group, mod.vertex_group_factor = "keep", 0.7

	# -- mouth (as the fox's, with this head's measures) --
	def halves(self, P, canines=False):
		"""Distances to the head above the lips and to the lowered jaw."""
		k = self.K * self.HEAD_S
		q = self.to_head(P / self.K)
		smax = lambda a, b: -smin(-a, -b, 0.022 * k)  # rounded lips
		up = smax(self.form(P), (self.lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = self.to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		own = own - self.relief(C)
		t = smoothstep(self.HINGE[1] + 0.02, self.HINGE[1] + 0.16, c[:, 1])
		low = smax(self.form(C) * (1 - t) + own * t, (c[:, 2] - self.lips_z(c)) * k)
		return np.maximum(up, -k * self.palate(q)), low

	@staticmethod
	def palate(q):
		"""A hollow over the tongue."""
		return sd_ellipsoid(q, (0, 0.72, -0.285), (0.105, 0.2, 0.06), rot_x(-4))

	def fittings(self):
		"""The teeth and the tongue, too fine for the field: (points in head units, mouth shut; faces; kind; on the jaw?)."""
		out = []
		z = lambda y: float(self.lips_z(np.array([[0.1, y, 0]]))[0])

		def half(y, dz):  # half the width of the closed muzzle near the lips
			o = self.from_head(np.array((0, y, z(y) + dz))) * self.K
			d = np.linspace(0, 0.5, 500)
			return float(d[np.argmax(self.form(o + np.stack([d, 0 * d, 0 * d], 1)) > 0)]) / self.K / self.HEAD_S

		def room(x, y, up):  # how deep the closed jaw is over or under the lips there
			o = self.from_head(np.array((x, y, z(y)))) * self.K
			d = np.linspace(0.005, 0.4, 400)
			return float(d[np.argmax(self.form(o + np.stack([0 * d, 0 * d, -up * d], 1)) > 0)]) / self.K / self.HEAD_S

		def cone(root, tip, r, jaw, n=5, flat=0.75):
			root, tip = np.array(root), np.array(tip)
			ring = lambda c, r: [c + r * np.array((flat * math.cos(TAU * i / n), math.sin(TAU * i / n), 0)) for i in range(n)]
			mid = root + 0.5 * (tip - root) + (0, 0.006, 0)
			F = [f for i in range(n) for j in [(i + 1) % n] for f in ((i, j, n + j), (i, n + j, n + i), (n + i, n + j, 2 * n))]
			out.append((np.array(ring(root, r) + ring(mid, 0.72 * r) + [tip]), F, TOOTH, jaw))
		for jaw in (False, True):
			up = -1 if jaw else 1
			gum = 0.014 * up
			for sx in (-1, 1):
				inset = 0.078 if jaw else 0.056
				y = 0.862 if jaw else 0.835
				w = half(y, gum) - inset
				long = min(0.075 if jaw else 0.105, room(w, y - 0.012, up) - 0.018)
				cone((sx * w, y, z(y) + 2 * gum), (sx * w, y - 0.016, z(y) - long * up), 0.027, jaw, 6, 0.85)  # canine
				for y, r, h in ((0.785, 0.022, 0.03), (0.735, 0.026, 0.036), (0.675, 0.036, 0.055), (0.615, 0.028, 0.034)):  # the third is the carnassial
					w = half(y, gum) - (0.05 if y > 0.7 else 0.066)
					cone((sx * w, y, z(y) + 2 * gum), (sx * w, y - 0.006, z(y) - min(h, room(w, y, up) - 0.02) * up), r, jaw, 5, 0.55)
				for i in (0.5, 1.5, 2.5):  # front teeth
					y = (0.915 if jaw else 0.925) - 0.01 * i
					cone((sx * 0.021 * i, y, z(y) + 2 * gum), (sx * 0.021 * i, y, z(y) - 0.026 * up), 0.0125, jaw, 4)
		# The tongue lies on the floor of the mouth.
		V, F, m, n = [], [], 9, 8
		for i in range(m):
			t = i / (m - 1)
			y = 0.49 + 0.39 * t
			w = 0.078 * math.sqrt(max(0.05, 1 - max(0.0, (t - 0.6) / 0.4) ** 2.4))
			for j in range(n):
				a = TAU * j / n
				x, h = math.cos(a), math.sin(a)
				V.append((w * x, y, z(y) - 0.002 + 0.024 * h - (0.009 if abs(x) < 0.1 and h > 0 else 0)))
		for i in range(m - 1):
			for j in range(n):
				k = (j + 1) % n
				F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
		F.append(tuple((m - 1) * n + j for j in range(n)))
		out.append((np.array(V), F, TONGUE, True))
		return out

	def in_mouth(self, P, N, turn=0.3):
		"""Is this point of the open model on the inside of the mouth?"""
		jaw = self.jaw_w(P)
		H = self.to_head((P + jaw[:, None] * (self.swing(P, GAPE) - P)) / self.K)
		half = np.where(jaw > 0.5, 1, -1)
		off = half * (self.lips_z(H) - H[:, 2])  # into its own half, away from the lips
		gap = (off < 0.012) & (off > -0.06) & (H[:, 1] > self.HINGE[1] + 0.05) & (half * N[:, 2] > turn) & (H[:, 1] < 0.97) & (H[:, 2] < -0.1)
		opened = self.to_head(P / self.K)
		throat = (np.abs(opened[:, 1] - self.HINGE[1]) < 0.05) & (N[:, 1] > 0.5) & (np.abs(opened[:, 0]) < 0.13) & (np.abs(opened[:, 2] - self.HINGE[2] + 0.03) < 0.04)
		return gap | throat | ((self.palate(opened) < 0.012) & (jaw < 0.5))

	# -- texture layout: the skin in a square, the locks in small upright patches along the top and the right --
	def unwrap(self, ob):
		super().unwrap(ob)
		me = ob.data
		first = np.array([p.vertices[0] for p in me.polygons])
		C = np.array([p.center[:] for p in me.polygons])
		H, region = self.to_head(self.closed(C) / self.K), self.regions(C)
		skin, bare = self.kind[first] == Z.BODY, np.isin(region, ["ear", "leg", "paw"])
		size = np.where(skin & ~bare & (H[:, 1] <= 0.12), 0.45, 1)  # what lies under the locks gives its texels to the face
		size[self.kind[first] == Z.EYE] = 0.7
		size[self.kind[first] == TOOTH] = 0.01
		uv = me.uv_layers.active.data
		for p, f in zip(me.polygons, size):
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * f
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for p, k in zip(me.polygons, self.kind[first]):
			for i, spot in zip(p.loop_indices, ((0.01, 0.99), (0.03, 0.99), (0.02, 0.998), (0.0, 0.0))):  # the teeth share a strip along the top
				uv[i].uv = spot if k == TOOTH else uv[i].uv * 0.982
		for d in ob.data.uv_layers.active.data:
			d.uv = d.uv * self.SKIN
		R = self.TEX_RES
		s, n = int(R * self.SKIN) + 3, self.LOCKS
		best = (0,)
		for down in range(2, 14):  # rows across the top strip
			ch = (R - s) // down
			for cw in range(4, 40):
				top = [(i * cw, R - (j + 1) * ch) for j in range(down) for i in range(R // cw)]
				side = [(R - (i + 1) * cw, j * ch) for j in range((R - down * ch) // ch) for i in range((R - s) // cw)]
				good = cw * ch * min(1, 3.6 * cw / ch)
				if len(top + side) >= n and good > best[0]:
					best = good, cw, ch, (top + side)[:n]
		_, self.cw, self.ch, self.cell_at = best

	# -- the hair --
	def hair_sites(self, P, N):
		"""Where locks grow: their length and half width, design units (0: none). Longest on the ruff, the mane, the backs of the
		thighs and the tail; none on the face, the ears, the lower legs and the paws."""
		region = self.regions(P)
		q = self.closed(P) / self.K
		x, y, z = q.T
		H = self.to_head(q)
		on = lambda *r: np.isin(region, r)
		body, leg, tail, ruff, head = on("torso"), on("leg"), on("tail"), on("ruff"), on("head", "muzzle")
		L = 0.27 + 0.09 * smoothstep(0.5, 1.1, y) + 0.04 * smoothstep(2.0, 1.65, z) + 0.05 * smoothstep(-1.3, -1.7, y)
		L = L * (1 - 0.4 * smoothstep(0.6, 0.8, y) * smoothstep(1.35, 1.2, y) * smoothstep(1.75, 1.6, z))  # short between the forelegs
		L = np.where(leg, 0.15 + 0.17 * smoothstep(1.15, 1.7, z), L)
		L = np.where(tail, 0.36 - 0.1 * smoothstep(0.2, 0.0, self.along_tail(q)), L)
		L = np.where(ruff, 0.31, L)
		L = np.where(head, 0.13 + 0.12 * smoothstep(0.12, -0.15, H[:, 1]), L)
		ok = body | tail | ruff | (leg & (z > np.where(y < 0, 1.02, 1.12))) | (head & (H[:, 1] < 0.12 + 0.1 * smoothstep(0.1, -0.1, H[:, 2])))
		ok &= ~((H[:, 1] > 0.25) & (H[:, 2] > -0.6)) & (self.jaw_w(P) <= 0)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0) / self.K
		ok &= (bald > 0.045) & (self.sdf(P + N * 0.06) > 0.012)  # nor down in a fold
		ok &= ~(tail & (np.sum(N * self.flow(q, region), 1) > 0.85))
		ear = region == "ear"  # a fringe round the foot of the ear
		ok |= ear & (np.min([(H - EAR * (sx, 1, 1)) @ self.ear_turn(sx)[:, 2] + 9 * (x * sx < 0) for sx in (-1, 1)], 0) < 0.09)
		L = np.where(ear, 0.13, L)
		return np.where(ok, L, 0), np.where(head | ear, 0.016, (0.014 + 0.058 * L) * np.where(ruff, 0.78, 1))

	def comb(self, me):
		"""The locks: roots spread evenly over the skin, each drawn along the way the hair lies and lifted off towards its tip.
		Under the belly, the throat, the thighs and the tail it hangs free instead of following the body round."""
		rng, K = np.random.default_rng(8), self.K
		me.calc_loop_triangles()
		body = self.kind == Z.BODY
		tris = np.array([t.vertices[:] for t in me.loop_triangles if body[list(t.vertices)].all()])
		co, vn = np.array([v.co[:] for v in me.vertices]), np.array([v.normal[:] for v in me.vertices])
		a, b, c = (co[tris[:, i]] for i in range(3))
		area = _len(np.cross(b - a, c - a))
		pick = rng.choice(len(tris), 40000, p=area / area.sum())
		u, v = np.sqrt(rng.random(len(pick))), rng.random(len(pick))
		w = np.stack([1 - u, u * (1 - v), u * v], 1)[..., None]
		P, N = (co[tris[pick]] * w).sum(1), rows((vn[tris[pick]] * w).sum(1))
		L, W = self.hair_sites(P, N)
		P, N, L, W = (q[L > 0] for q in (P, N, L * K, W * K))
		lo, hi = 0.2, 2.5
		for _ in range(9):  # as close together as the number of locks allows
			g = (lo + hi) / 2
			k = fur_locks._scatter(np.random.default_rng(4), P, g * np.sqrt(L * W))
			lo, hi = (g, hi) if len(k) > self.LOCKS else (lo, g)
		k = fur_locks._scatter(np.random.default_rng(4), P, hi * np.sqrt(L * W))[:self.LOCKS]
		P, N, L, W = P[k], N[k], L[k], W[k]
		n = len(P)
		region = self.regions(P)
		y, z = P[:, 1] / K, P[:, 2] / K
		tail, head, torso, leg = region == "tail", np.isin(region, ["head", "ear"]), region == "torso", region == "leg"
		rand = lambda a, b: rng.uniform(a, b, n)
		L, W = L * rand(0.78, 1.25), W * rand(0.85, 1.2)
		mane = torso * smoothstep(0.55, 1.0, y) * smoothstep(2.5, 2.75, z)
		lift = L * np.where(tail, rand(0.16, 0.34), np.where(head, rand(0.04, 0.1), rand(0.08, 0.2) + 0.1 * mane))
		free = np.where(torso, 0.75 * smoothstep(1.85, 1.6, z), np.where(leg | (region == "ruff"), 0.4, 0))
		free = np.maximum(free, 0.8 * tail * smoothstep(0.6, 0.9, self.along_tail(P / K)))
		turn = rand(-12, 12)

		def normal(p):
			return rows(np.stack([self.form(p + e) - self.form(p - e) for e in np.eye(3) * 0.015], 1))

		def onto(p, h, pull):
			for _ in range(3):
				off = self.form(p) - h
				p = p - normal(p) * (off * np.where(off > 0, pull, 1))[:, None]
			return p
		p, pts, nrm = P, [P], [N]
		for share, rise in ((0.45, 0.5), (0.55, 1.0)):
			f, g = self.flow(p / K, region), nrm[-1]
			f = rows(f - np.sum(f * g, 1)[:, None] * g + np.array((0, -0.1, -0.4)) * free[:, None])
			q = np.radians(turn)[:, None]
			f = f * np.cos(q) + np.cross(g, f) * np.sin(q)
			p = onto(p + f * (share * L)[:, None], lift * rise + 0.012, 0.75 * (1 - free))
			p[:, 2] = np.maximum(p[:, 2], 0.3)
			pts.append(p)
			nrm.append(rows(normal(p) * (1 - 0.6 * free)[:, None] + 0.6 * free[:, None] * g))
		self.hair = dict(p=np.stack(pts, 1), g=np.stack(nrm, 1), w=W, region=region, n=n)

	def rasterize(self, ob, res):
		"""The hair grows once the skin has its UVs and its texels: three triangles a lock."""
		raster = super().rasterize(ob, res)
		me = ob.data
		self.comb(me)
		H = self.hair
		p, g, W, n = H["p"], H["g"], H["w"][:, None], H["n"]
		s = rows(np.cross(p[:, 2] - p[:, 0], g[:, 0]))
		s1 = rows(np.cross(p[:, 2] - p[:, 1], g[:, 1]))
		head = np.isin(H["region"], ["head", "ear"])[:, None]
		thin, deep = np.where(head, 0.3, 0.55), np.where(head, 0.035, 0.012)
		V = np.stack([p[:, 0] - s * W * thin - g[:, 0] * deep, p[:, 0] + s * W * thin - g[:, 0] * deep, p[:, 1] - s1 * W, p[:, 1] + s1 * W, p[:, 2]], 1)
		F = np.array([(0, 1, 3), (0, 3, 2), (2, 3, 4)])
		if np.einsum("ij,ij->i", np.cross(V[:, 1] - V[:, 0], V[:, 3] - V[:, 0]), g[:, 0]).sum() < 0:
			F = F[:, ::-1]
		lit = np.stack([rows(g[:, 0] - 0.12 * s), rows(g[:, 0] + 0.12 * s), rows(g[:, 1] - 0.15 * s1), rows(g[:, 1] + 0.15 * s1), rows(g[:, 1] + g[:, 2])], 1)  # as if it were round
		base, res = len(me.vertices), self.TEX_RES
		at = np.array(self.cell_at[:n], float)[:, None]
		U = np.array([(0.12, 0), (0.88, 0), (0, 0.45), (1, 0.45), (0.5, 1)])
		uv = (at + 0.8 + U[None] * (np.array((self.cw, self.ch)) - 1.6)) / res
		uvd = me.uv_layers.active.data
		polys = [tuple(q.vertices) for q in me.polygons] + [tuple(base + 5 * i + j for j in f) for i in range(n) for f in F]
		uvs = [tuple(d.uv) for d in uvd] + [tuple(uv[i, j]) for i in range(n) for f in F for j in f]
		co = np.array([v.co[:] for v in me.vertices])
		mesh = bpy.data.meshes.new("Body")
		mesh.from_pydata(np.concatenate([co, V.reshape(-1, 3)]).tolist(), [], polys)
		mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		mesh.shade_smooth()
		ob.data = mesh
		self.root_at = np.concatenate([co, np.repeat(p[:, 0], 5, 0)])
		self.lit = lit.reshape(-1, 3)
		self.kind = np.append(self.kind, np.full(5 * n, Z.BODY))
		self.side = np.append(self.side, np.full(5 * n, "", self.side.dtype))
		print(f"{self.SPECIES}: {n} locks of hair, patches of {self.cw} x {self.ch} texels", flush=True)
		return raster

	def skin(self, ob, arm):
		"""A lock moves with the skin at its root, the tongue with its own two bones."""
		super().skin(ob, arm)
		me, n = ob.data, len(self.on_jaw)
		H = self.to_head(self.swing(self.root_at[:n], GAPE) / self.K)
		names = {g.name: g for g in ob.vertex_groups}
		for i in np.nonzero(self.tongue_at)[0]:
			w = float(smoothstep(0.62, 0.78, H[i, 1]))
			names["Jaw"].remove([int(i)])
			for b, v in (("Tongue", 1 - w), ("TongueTip", w)):
				if v > 0:
					names[b].add([int(i)], v, "REPLACE")
		N = np.array([v.normal[:] for v in me.vertices])
		N[-len(self.lit):] = rows(0.1 * N[-len(self.lit):] + 0.9 * self.lit)
		me.normals_split_custom_set_from_vertices([tuple(q) for q in N])

	def build_mesh(self):
		ob = super().build_mesh()
		self.tongue_at = self.kind == TONGUE
		return ob

	# -- coat --
	COMMON = dict(nose=rgb(44, 41, 44), lip=rgb(30, 25, 27), liner=rgb(22, 18, 19), iris=rgb(162, 104, 40))
	COATS = {
		"Grey": dict(COMMON, coat=rgb(158, 149, 136), saddle=rgb(96, 92, 90), guard=rgb(40, 39, 42), flank=rgb(188, 178, 162), belly=rgb(214, 206, 192), neck=rgb(166, 152, 132), leg=rgb(190, 176, 155),
			pale=rgb(240, 235, 225), crown=rgb(112, 105, 97), bridge=rgb(150, 126, 102), band=rgb(74, 70, 70), brow=rgb(214, 203, 185), ear=rgb(122, 104, 86), rim=rgb(66, 58, 54), inner=rgb(222, 212, 196), hollow=rgb(148, 128, 118), lid=rgb(116, 109, 102)),
		"Rust": dict(COMMON, coat=rgb(164, 108, 66), saddle=rgb(116, 72, 46), guard=rgb(48, 32, 27), flank=rgb(186, 132, 84), belly=rgb(222, 192, 154), neck=rgb(180, 116, 66), leg=rgb(194, 140, 92),
			pale=rgb(243, 226, 202), crown=rgb(128, 80, 50), bridge=rgb(160, 98, 58), band=rgb(82, 50, 36), brow=rgb(222, 178, 130), ear=rgb(146, 84, 48), rim=rgb(68, 42, 32), inner=rgb(230, 204, 170), hollow=rgb(130, 92, 74), lid=rgb(138, 88, 56)),
		"Black": dict(COMMON, coat=rgb(56, 52, 52), saddle=rgb(42, 39, 41), guard=rgb(20, 19, 22), flank=rgb(74, 67, 63), belly=rgb(92, 83, 76), neck=rgb(66, 60, 57), leg=rgb(60, 54, 53),
			pale=rgb(122, 111, 101), crown=rgb(46, 43, 44), bridge=rgb(54, 49, 48), band=rgb(30, 28, 30), brow=rgb(104, 94, 85), ear=rgb(44, 40, 41), rim=rgb(26, 24, 26), inner=rgb(104, 94, 88), hollow=rgb(54, 47, 47), lid=rgb(70, 64, 61),
			iris=rgb(172, 114, 44), liner=rgb(12, 11, 13), nose=rgb(34, 32, 36)),
		"Cream": dict(COMMON, coat=rgb(232, 218, 192), saddle=rgb(212, 193, 161), guard=rgb(164, 140, 108), flank=rgb(240, 230, 208), belly=rgb(250, 244, 230), neck=rgb(234, 218, 188), leg=rgb(242, 231, 209),
			pale=rgb(253, 249, 240), crown=rgb(216, 198, 166), bridge=rgb(220, 198, 164), band=rgb(184, 162, 130), brow=rgb(248, 240, 222), ear=rgb(208, 184, 148), rim=rgb(150, 126, 98), inner=rgb(248, 236, 218), hollow=rgb(186, 156, 136), lid=rgb(214, 196, 166)),
	}

	def hue(self, R, N, region, C):
		"""(colour, how black the tips of the hair are) of the coat at R: design units, the mouth shut, pushed about hair by hair
		so that the markings end in hairs. The same for the skin and for the locks."""
		x, y, z = R.T
		ax, nz = np.abs(x), N[:, 2]
		at = lambda ys, vs: np.interp(y, ys, vs)
		on = lambda *r: np.isin(region, r)
		leg, torso, tail = on("leg", "paw"), on("torso"), on("tail")
		H = mirror(self.to_head(R))
		hx, hy, hz = H.T
		soft = lambda c, r, e=0.35: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		slow = S.noise(R, 1.5, 4) - 0.5
		col = np.tile(C["coat"], (len(R), 1)) * (1 + 0.1 * slow)[:, None]
		# The body: a dark saddle with a ragged lower edge that dips behind the shoulder, paler flanks, a pale belly.
		edge = at((-1.9, -1.2, -0.4, 0.35, 0.62, 0.95, 1.4, 1.9), (2.2, 2.32, 2.34, 2.2, 2.12, 2.46, 2.62, 2.75)) + 0.3 * slow
		saddle = smoothstep(edge - 0.16, edge + 0.22, z) * (torso | (region == "leg"))
		col = mix(col, C["flank"], 0.85 * smoothstep(0.1, -0.25, z - edge) * torso * smoothstep(1.1, 0.6, y))
		col = mix(col, C["neck"], 0.8 * smoothstep(0.75, 1.15, y) * torso)
		cape = smoothstep(0.22, 0.0, np.abs(y - 0.72 + 0.18 * (z - 2.3) + 0.08 * slow)) * smoothstep(1.85, 2.1, z) * smoothstep(2.85, 2.55, z)  # the pale edge of the cape over the shoulder
		col = mix(col, C["saddle"], 0.92 * saddle)
		dark = 0.95 * saddle + 0.25 * torso * smoothstep(1.7, 2.2, z)
		col = mix(col, C["flank"], 0.4 * cape * torso)
		dark = dark * (1 - 0.35 * cape)
		under = smoothstep(1.95, 1.62, z + 0.22 * nz) * torso
		throat = smoothstep(1.2, 1.5, y) * smoothstep(0.42, 0.26, ax) * smoothstep(0.2, -0.2, nz - 0.5 * np.clip(N[:, 1], 0, 1)) * torso
		pale = np.maximum(under, 0.85 * throat)
		col = mix(col, C["belly"], 0.95 * pale)
		dark = dark * (1 - pale)
		# Legs: fawn, cream inside, a dusky streak down the front of the forelegs.
		col = mix(col, C["leg"], 0.9 * leg * smoothstep(1.85, 1.35, z))
		col = mix(col, C["belly"], 0.85 * leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)))
		col = mix(col, C["belly"], 0.6 * leg * smoothstep(-0.2, -0.8, N[:, 1]) * (y < 0) * smoothstep(1.0, 1.3, z))
		col = mix(col, C["saddle"], 0.45 * leg * (y > 0) * smoothstep(0.55, 0.95, N[:, 1]) * smoothstep(0.35, 0.6, z) * smoothstep(1.5, 1.2, z))
		# The tail: grey above, a dark patch over its root, pale below, a black tip.
		if tail.any():
			s = self.along_tail(R[tail])
			t = mix(np.tile(C["coat"], (len(s), 1)), C["flank"], 0.7 * smoothstep(0.2, -0.6, -N[tail, 1]))
			blot = smoothstep(0.13, 0.05, np.abs(s - 0.27)) * smoothstep(0.0, -0.5, N[tail, 1])
			t = mix(t, C["guard"], np.maximum(0.6 * blot, 0.92 * smoothstep(0.76, 0.88, s)))
			col[tail] = mix(t, col[tail], smoothstep(0.1, 0.0, s))
			dark[tail] = 0.45 * smoothstep(0.3, -0.5, N[tail, 1]) + 0.4 * smoothstep(0.7, 0.8, s)
		# The face: grizzled crown, pale brows, a dark band from the eye back under the ear, white cheeks, muzzle sides and chin.
		head = on("head", "muzzle", "nose", "ruff")
		f = np.maximum(1.0 * head, ~leg * smoothstep(-0.05, 0.2, hy) * (hz > -0.6)) * smoothstep(-0.42, -0.2, hy)
		fc = mix(np.tile(C["crown"], (len(R), 1)), C["bridge"], 0.85 * smoothstep(0.4, 0.62, hy))
		fc = mix(fc, C["pale"], 0.6 * smoothstep(0.07, 0.15, hx + 0.3 * np.clip(-0.04 - 0.3 * (hy - 0.5) - hz, 0, 1)) * smoothstep(0.54, 0.76, hy))  # the sides of the muzzle
		fc = mix(fc, C["guard"], 0.5 * smoothstep(0.055, 0.015, hx) * smoothstep(0.18, 0.28, hz))
		fd = 0.7 * smoothstep(0.56, 0.36, hy)
		line = np.interp(hy, (-0.35, -0.1, 0.1, 0.28, 0.42, 0.52, 0.62, 0.78, 0.92, 1.0), (-0.2, -0.17, -0.13, -0.075, -0.035, -0.045, -0.1, -0.165, -0.19, -0.2))  # white below
		white = smoothstep(line + 0.06, line - 0.05, hz + 0.03 * slow)
		band = smoothstep(0.1, 0.02, np.abs(hz - np.interp(hy, (-0.2, 0.1, 0.3, 0.44), (-0.05, 0.02, 0.05, 0.045)))) * smoothstep(0.47, 0.38, hy) * smoothstep(-0.12, 0.14, hy) * smoothstep(0.17, 0.24, hx)
		fc = mix(fc, C["band"], 0.9 * band)
		fc = mix(fc, C["brow"], 0.8 * soft((0.135, 0.46, 0.15), (0.075, 0.09, 0.026), 0.25))
		fc = mix(fc, C["crown"], 0.35 * soft((0.25, 0.44, -0.075), (0.09, 0.12, 0.05), 0.5))  # grey under the eye
		a, b = np.array((0.13, 0.47, 0.145)), np.array((0.3, 0.1, 0.2))  # a pale stripe from the brow up to the ear, over the band
		t = seg_t(H, a, b)
		fc = mix(fc, C["brow"], 0.68 * smoothstep(0.06, 0.01, _len(H - (a + t[:, None] * (b - a))) - 0.012 * np.sin(math.pi * t)))
		fc = mix(fc, C["neck"], 0.6 * white * smoothstep(0.0, -0.24, hy))
		fc = mix(fc, C["pale"], 0.94 * white * (0.35 + 0.65 * smoothstep(-0.26, 0.0, hy)))
		fc = mix(fc, C["band"], 0.4 * white * smoothstep(0.05, 0.02, np.abs(hy - 0.02 - 0.35 * (hz + 0.2))) * smoothstep(-0.45, -0.3, hz) * smoothstep(-0.05, -0.12, hz) * smoothstep(0.3, 0.4, hx))  # the edge of the cheek against the ruff
		col = mix(col, fc, f)
		dark = dark * (1 - f) + fd * (1 - white) * f
		return col, np.clip(dark, 0, 1)

	def almond(self, q, e):
		"""(outwards, up, over) of points q round the eye, in eye radii: over is how far outside the eye's outline they lie (< 0:
		inside). A flat arch above, a fuller curve below, a point at each corner, the inner one drawn down to the nose."""
		out, up = q @ e["s"] * np.sign(e["s"][0] * e["sx"]), q @ e["u"]
		w = np.clip(np.abs(out) / 0.84, 0, 1.6)
		up = up + 0.16 * smoothstep(-0.35, -0.9, out)
		return out, up, np.maximum(up - 0.36 * (1 - w ** 2.2), -0.42 * (1 - w ** 2.2) - up)

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""An amber iris with a round pupil, half under the upper lid, in a black-rimmed almond. The skin goes on beyond it."""
		q = p[m] - e["c"]
		q = q / _len(q)[:, None]
		out, up, over = self.almond(q, e)
		c = np.tile(L["ball"], (len(q), 1))
		x, z = out - 0.02, up + 0.02
		d = np.hypot(x, z)  # from the middle of the iris
		iris = L["iris"] * (1.0 - 0.45 * smoothstep(0.05, 0.4, up) + 0.15 * smoothstep(-0.1, -0.4, up))[:, None]  # the lid's shadow above, light below
		iris = iris * (1 + 0.08 * np.sin(17 * np.arctan2(z, x)) * smoothstep(0.2, 0.4, d))[:, None]  # fine rays
		iris = mix(iris, np.minimum(iris * 1.18 + 0.02, 1), smoothstep(0.38, 0.24, d))  # paler round the pupil, a dark ring at the edge
		iris = mix(iris, iris * 0.32, smoothstep(0.38, 0.52, d))
		c = mix(c, iris, smoothstep(0.55, 0.5, d))
		c = mix(c, rgb(12, 10, 11), smoothstep(0.215, 0.18, d))
		c = mix(c, rgb(250, 250, 246), smoothstep(0.085, 0.055, np.hypot(x + 0.12, z - 0.17)))
		c = mix(c, L["ball"] * 0.7, smoothstep(-0.08, -0.02, over))
		around = np.nonzero((k == Z.BODY) & (_len(p - e["c"]) < 2.2 * e["r"]) & (_len(p - e["c"]) > e["r"]))[0]
		skin = around[self.almond((p[around] - e["c"]) / e["r"], e)[2] > 0.26]  # clear of the black rim
		far = np.nonzero(over > 0.08)[0]
		for i in range(0, len(far), 256):
			j = far[i:i + 256]
			near = np.argpartition(_len((e["c"] + 1.05 * e["r"] * q[j])[:, None] - p[skin][None]), 24, 1)[:, :24]
			c[j] = mix(c[j], col[skin[near]].mean(1), smoothstep(0.09, 0.19, over[j]))
		col[m] = np.where((q @ e["f"] > 0)[:, None], c, L["ball"])

	def paint_kit_lid(self, col, p, k, e, lid, edge, L):
		"""With the coat's fine hair on it, combed outwards."""
		c = super().paint_kit_lid(col, p, k, e, lid, edge, L)
		q = p[lid] / self.K
		way = np.tile(e["s"] * np.sign(e["s"][0] * e["sx"]) + 0.5 * e["u"], (len(q), 1))
		return c * (1 + 0.16 * Z.fur_strands(q, rows(q - e["c"] / self.K), way, 0.01, 0.07, 9))[:, None]

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=15, ring=34, ball=rgb(24, 18, 17), lid=0.95, lid_rgb=C["lid"])

	def coat_detail(self, P, N, region):
		"""As on the cats (jungle_cats.py), but finer: the hair of the face is short and thick."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = self.closed(P) / self.K
			T = S.along(self.flow(q, region), N)
			bend = S.noise(q, 2.6, 5)[:, None] - 0.5  # locks don't all lie the same way
			T = S.along(T + 0.8 * bend * np.cross(N, T), N)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			both = lambda f0, l0, f1, l1, seed: np.where(face, S.strands(q, T, f0, l0, seed), S.strands(q, T, f1, l1, seed))
			hairs = both(165, 0.06, 90, 0.11, 1)
			locks = both(66, 0.1, 30, 0.2, 3)
			rag = np.where(face, 0.035, 0.055) * (both(46, 0.07, 38, 0.1, 8) - 0.5)
			cache[len(P)] = hairs, locks, self.occlusion(P, N), T * rag[:, None]
		return cache[len(P)]

	def paint(self, P, N, region, variant):
		opened, shut = P, self.closed(P)
		hairs, locks, crease, rag = self.coat_detail(P, N, region)
		C = self.COATS[variant]
		P = shut / self.K  # painted with the mouth shut
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		leg, ear = np.isin(region, ["leg", "paw"]), region == "ear"
		H = mirror(self.to_head(P))
		hx, hy, hz = H.T
		flesh = self.texel == Z.BODY
		h = (np.isin(region, ["head", "muzzle", "nose", "ruff"]) | (hy > 0.3) & (hz > -0.6) & ~ear & ~leg) * 1.0
		crease = crease * (1 - 0.8 * smoothstep(0.1, 0.25, hy) * (h > 0))  # it is worked out with the jaw down
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		col, dark = self.hue(P + 1.4 * rag, N, region, C)
		# Black guard hairs, one by one, and pale ones between them.
		face = h * smoothstep(0.05, 0.25, hy)
		streak = smoothstep(0.5, 0.8, 0.6 * hairs + 0.4 * locks)
		col = mix(col, C["guard"], (0.75 - 0.25 * face) * dark * streak)
		col = mix(col, C["brow"], (0.28 + 0.1 * face) * dark * smoothstep(0.46, 0.2, hairs))
		# Round the eye: a black rim, longest at the inner corner, where it runs down beside the bridge.
		for e in self.eyes.values():
			c = self.to_head(e["c"] / self.K)
			G = self.to_head(P)
			near = _len(G - c) < 2.6 * e["r"] / self.K / self.HEAD_S
			over = np.where(near, self.almond((P * self.K - e["c"]) / e["r"], e)[2], 9)
			col = mix(col, C["brow"], 0.4 * smoothstep(0.75, 0.4, over) * h)
			col = mix(col, C["liner"], 0.96 * smoothstep(0.2, 0.1, over) * h)
			for a, b, w in (((-0.05, 0.035, -0.022), (-0.08, 0.13, -0.08), 0.018), ((0.05, 0.01, 0.01), (0.135, -0.09, 0.04), 0.015)):
				a, b = c + np.array(a) * (e["sx"], 1, 1), c + np.array(b) * (e["sx"], 1, 1)
				t = seg_t(G, a, b)
				col = mix(col, C["liner"], 0.92 * smoothstep(w, 0.45 * w, _len(G - (a + t[:, None] * (b - a))) + 0.007 * t) * h)
		# Ears: a dark rim on fawn backs, long pale hair inside round a darker hollow.
		G = self.to_head(P)
		e = G - EAR * np.stack([np.sign(x), 0 * x + 1, 0 * x + 1], 1)
		q = np.empty_like(e)
		for sx in (-1, 1):
			m = np.sign(x) == sx
			q[m] = e[m] @ self.ear_turn(sx)
		wide = np.abs(q[:, 0]) / np.interp(q[:, 2], (*EAR_Z, EAR_Z[2] + EAR_R[2]), (*EAR_R, 0.012))
		fuzz = 0.6 * (locks - 0.5) + 0.4 * (hairs - 0.5)
		front = smoothstep(-0.03, 0.0, q[:, 1]) * smoothstep(1.02, 0.86, wide) * smoothstep(EAR_Z[2] + 0.055, EAR_Z[2] + 0.01, q[:, 2])
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["guard"], 0.45 * smoothstep(0.55, 0.85, hairs))
		ic = mix(np.tile(C["inner"], (len(P), 1)), C["hollow"], 0.9 * smoothstep(0.95, 0.35, np.hypot(wide, (q[:, 2] - 0.13) / 0.16) + 0.55 * fuzz))
		ic = mix(ic, C["pale"], 0.55 * smoothstep(0.4, 0.85, wide + 0.8 * fuzz) * smoothstep(0.24, 0.1, q[:, 2]) * smoothstep(0.0, 0.06, q[:, 2]) * (q[:, 0] * np.sign(x) < 0))  # the fringe along the inner edge
		ec = mix(ec, ic, front)
		ec = mix(ec, C["rim"], 0.8 * smoothstep(0.84, 0.98, wide + 0.3 * fuzz) * smoothstep(0.02, 0.1, q[:, 2]) * (q[:, 1] > -0.05))
		ec = mix(ec, C["rim"], 0.85 * smoothstep(EAR_Z[2] - 0.02, EAR_Z[2] + 0.05, q[:, 2] + 0.1 * fuzz))
		rest = np.min([p.sdf(opened) for p in self.PARTS if p.region in ("head", "ruff", "torso")], 0) / self.K
		by_ear = smoothstep(0.004, 0.035, rest + 0.03 * fuzz) * (ear | (region == "head")) * smoothstep(-0.02, 0.05, q[:, 2] + 0.05 * fuzz) * (np.abs(q[:, 0]) < 0.2) * (np.abs(q[:, 1]) < 0.14) * (hy < 0.25)
		col = mix(col, ec, by_ear)
		# The nose: a broad black pad, lit on top, with a comma of a nostril on each side and the split under it.
		n = hz - NOSE[2]
		half = 0.06 + 0.036 * smoothstep(-0.08, 0.01, n)
		pad = (1 - ((hx / half) ** 3 + (np.abs(n) / 0.081) ** 3) ** (1 / 3)) * 0.08
		nose = smoothstep(-0.003, 0.008, pad) * smoothstep(0.9, 0.925, hy + 0.25 * np.clip(n, 0, 1)) * h
		col = mix(col, C["nose"] * (1 + 0.9 * smoothstep(0.1, 0.9, nz))[:, None], nose)
		hole = np.maximum(soft((0.043, 1.02, NOSE[2] - 0.004), (0.026, 0.09, 0.022), 0.2), soft((0.074, 0.99, NOSE[2] - 0.022), (0.024, 0.09, 0.01), 0.3))
		col = mix(col, C["nose"] * 0.16, hole * nose)
		lz = self.lips_z(H)
		split = smoothstep(0.011, 0.004, hx) * smoothstep(0.9, 0.94, hy) * (n < -0.06) * (hz > lz - 0.01)
		lip = smoothstep(1.0, 0.5, np.abs(hz - lz) / (0.001 + 0.019 * np.clip((hy - CORNER) / 0.16, 0, 1) ** 0.7)) * (hy > CORNER)  # drawn out thin to the corner
		col = mix(col, C["lip"], 0.95 * np.maximum(split, lip) * h)
		# Toes and claws.
		gap, claw = np.zeros(len(P)), np.zeros(len(P))
		for L, w in ((self.FORE, 0.098), (self.HIND, 0.09)):
			g = L["ground"]
			for i in (-1, 0, 1):
				gap = np.maximum(gap, smoothstep(0.02, 0.004, np.abs(ax - L["x"] - i * w)) * smoothstep(g + 0.1, g + 0.24, y) * smoothstep(0.24, 0.15, z))
			for i in (-1.5, -0.5, 0.5, 1.5):
				claw = np.maximum(claw, smoothstep(1.1, 0.85, np.hypot((ax - L["x"] - i * w) / 0.019, (z - 0.055) / 0.05)) * smoothstep(g + 0.25 - 0.05 * abs(i), g + 0.27 - 0.05 * abs(i), y))
		paw = region == "paw"
		col = mix(col, col * 0.42, 0.85 * gap * paw)
		col = mix(col, rgb(52, 46, 44), 0.92 * claw * paw)
		# Light, and the coat itself: every lock runs from a dark root to a light tip, with finer hairs over it.
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		light = light * (1 + 0.17 * np.clip(self.relief(shut) / (0.03 * self.K), -1.2, 0.8))
		hairy = (1 - nose) * (1 - 0.35 * paw) * (1 - 0.3 * ear) * (1 - 0.3 * h * smoothstep(0.5, 0.8, hy))
		col = col * (1 - 0.24 * hairy * (1 - locks) ** 1.5)[:, None]
		shade = 0.3 * (locks - 0.55) + (0.42 + 0.44 * face) * (hairs - 0.5)
		crease = crease * (1 - 0.8 * h * smoothstep(0.08, 0.04, np.abs(hz - lz)))
		col = col * (light * (1 + 0.66 * shade * hairy) * (1 - (0.4 - 0.25 * ear) * crease))[:, None]
		# The inside of the mouth: dark lips, a red palate, darker towards the throat.
		inn = self.in_mouth(opened, N) & flesh
		mc = mix(np.tile(rgb(52, 22, 26), (len(P), 1)), rgb(146, 66, 68), smoothstep(0.5, 0.75, hy))
		depth = -self.form(shut) / self.K  # in from the skin of the shut mouth
		mc = mix(rgb(28, 21, 23), mc, smoothstep(0.02, 0.045, depth))
		furry = 1 - smoothstep(CORNER + 0.01, CORNER + 0.1, hy)  # behind the corners the lips are only fur, until they part
		mc = mix(mc, mix(col, C["lip"], 0.6 * smoothstep(0.02, 0.06, depth)), furry * smoothstep(3, 2, depth / 0.05))
		mc = mix(mc, rgb(30, 12, 16), smoothstep(self.HINGE[1] + 0.14, self.HINGE[1] + 0.05, self.to_head(opened / self.K)[:, 1]))
		col = np.where(inn[:, None], mc, col)
		tone = 0.72 + 0.32 * smoothstep(0.5, 0.75, hy)
		tc = mix(np.tile(rgb(214, 112, 116), (len(P), 1)), rgb(168, 74, 82), smoothstep(0.016, 0.0, hx)) * tone[:, None]
		col = np.where((self.texel == TONGUE)[:, None], tc, col)
		return np.where((self.texel == TOOTH)[:, None], rgb(244, 237, 218), col)

	def paint_all(self, raster, variant):
		"""The skin, and round it a patch for every lock: the coat's colour where it grows, dark at the root, light or black at
		the tip, with single hairs along it."""
		img = super().paint_all(raster, variant)
		# A sliver from behind lies across the picture of the eyeball: a dark scratch in the iris. Filled from beside it.
		at = np.argwhere((raster[3] == Z.EYE) & raster[2])
		near = lambda y, x: np.s_[max(y - 6, 0):y + 7, max(x - 6, 0):x + 7]
		r = self.eyes["R"]["r"]
		ball = (raster[3] == Z.EYE) & raster[2]
		off = np.array([np.linalg.norm(raster[0][y, x] - np.median(raster[0][near(y, x)][ball[near(y, x)]], 0)) > 0.045 * r for y, x in at])
		bad = np.zeros_like(ball)
		bad[tuple(at[off].T)] = True
		good, was = ball & ~bad, img.copy()
		for y, x in at[off]:
			if good[near(y, x)].any():
				img[y, x] = np.median(was[near(y, x)][good[near(y, x)]], 0)
		print(f"{variant}: {off.sum()} texels of the eyes mended", flush=True)
		C, H, rng = self.COATS[variant], self.hair, np.random.default_rng(12)
		n, cw, ch = H["n"], self.cw, self.ch
		root, N, reg = H["p"][:, 0] / self.K, H["g"][:, 0], H["region"]
		rag = self.flow(root, reg) * rng.normal(0, 0.05, (n, 1))
		c0, dark = self.hue(root + rag, N, reg, C)
		dark = np.clip(dark * rng.uniform(0.65, 1.1, n), 0, 1)
		c1 = self.hue(root + 0.6 * (H["p"][:, 2] / self.K - root) + rag, N, reg, C)[0]
		occ = self.occlusion(H["p"][:, 0], N, reach=(0.2, 0.45))
		tone = np.exp(rng.normal(0, 0.06, n)) * (1 - 0.3 * occ)
		light = N[:, 2]
		tone = tone * (0.97 + 0.07 * smoothstep(-0.2, 0.9, light) - 0.07 * smoothstep(0.0, -0.8, light))
		u, v = (np.arange(cw) + 0.5) / cw, (np.arange(ch) + 0.5) / ch
		for i in range(n):
			hair = rng.normal(0, 1, cw)
			hair = (hair + np.roll(hair, 1)) / 1.5
			wander = 0.2 * hair[None] + 0.03 * rng.normal(0, 1, (ch, cw))
			c = mix(np.tile(c0[i], (ch, cw, 1)), c1[i], np.repeat(smoothstep(0.2, 0.9, v)[:, None], cw, 1))
			k = (0.7 + 0.3 * smoothstep(0.0, 0.42, v) + 0.1 * smoothstep(0.5, 1, v))[:, None] * (1 + wander) * (1 - 0.14 * np.abs(2 * u - 1) ** 2) * tone[i]
			c = c * k[..., None]
			tip = smoothstep(0.4, 0.85, v[:, None] + 0.2 * hair[None])
			c = mix(c, np.minimum(c * 1.1 + 0.02, 1), (1 - dark[i]) * tip)
			c = mix(c, C["guard"] * (1 + 0.5 * wander)[..., None], 0.72 * dark[i] * tip)
			if dark[i] > 0.3:  # the pale band under a black tip
				c = mix(c, C["brow"] * k[..., None], 0.2 * dark[i] * smoothstep(0.16, 0.34, v)[:, None] * (1 - tip))
			X, Y = self.cell_at[i]
			img[Y:Y + ch, X:X + cw] = np.clip(c, 0, 1)
		return img

	# -- clips --
	SWAY, RISE, HEAD_LOW = 0.75, (0.02, 0.0), 0.36  # see jungle_cats.py: a walk with less roll than a cat's, the head low

	def body(self, clip, t, f):
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		q = lambda *keys: spline(f, keys)
		b = {}
		if clip in ("Walk", "Startle"):
			b = JungleCat.body(self, clip, t, f)
		elif clip == "Flee":
			b = RedFox.body(self, clip, t, f)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)

		def jaw(deg, out=0.0, loll=0.0):
			"""deg: how far the mouth is open; out: how far (head units) the tongue slides out, loll: degrees its tip hangs down."""
			b["Jaw"] = (Rx(-deg), None)
			if out:
				lift = 9 * min(1.0, out / 0.1)  # over the lower front teeth
				b["Tongue"] = (Rx(lift), Vector((0, out, 0.02 * lift / 9)) * self.K * self.HEAD_S)
				b["TongueTip"] = (Rx(-loll - lift), None)
		if clip == "Idle":
			# Watchful: a long look to one side, then the other; the ears turn on their own, the tail hardly moves.
			br = s(3)
			look = spline(f, [(0, 0), (12, 14), (29, 15), (43, -15), (61, -13)], 72)
			late = spline(f, [(0, 0), (15, 10), (32, 12), (46, -11), (64, -9)], 72)
			low = spline(f, [(0, 0), (36, 0), (48, 1), (60, 1), (69, 0)], 72)
			self.trunk(b, waist=0.3 * br, chest=0.5 * br, neck=1.1 * br - 6 * low, head=0.9 * br - 3 * low, at=(0, 0.01 * br), yaw=(0, 0, 0, 0.6 * late, 0.8 * look), roll=(0, 0, 0, 0, -0.2 * late))
			ears(Rz(20 * pulse(t, 0.3, 0.05)) @ Rx(9 * pulse(t, 0.3, 0.05)), Rz(-20 * pulse(t, 0.7, 0.05)) @ Rx(9 * pulse(t, 0.7, 0.05)))
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * (0.5 + 0.5 * c(0))
			tail(Rz(3 * s(1)), Rz(4 * lag(0.08)), Rz(5 * lag(0.16)), Rz(6 * lag(0.24)))
		elif clip == "Walk":
			tail(Rz(3 * c(0.55)) @ Rx(-3 + 1.5 * c(0.1, 2)), Rz(4 * c(0.63)) @ Rx(-2), Rz(5 * c(0.72)), Rz(6 * c(0.82)) @ Rx(-2 - 2 * c(0.3, 2)))
		elif clip == "Run":
			# The wolf's long trot: diagonal legs together, a float after each push, the back level, the head low and still.
			bob = lambda at: c(at, 2)
			sway = c(0.22)
			self.trunk(b, pelvis=1.2 * bob(0.1), waist=0, chest=-1.0 * bob(0.05), head=-5 + 1.4 * bob(0.2), head_z=-0.22 + 0.03 * bob(0.08), at=(0, 0.0 + 0.055 * bob(0.47)), x=-0.012 * sway,
				yaw=(-3 * c(0.0), 3.2 * c(0.0), 2.4 * c(0.0), -2.6 * c(0.0), 0), roll=(1.8 * sway, -1.8 * sway, -1.6 * sway, 1.6 * sway, 0))
			ears(Rx(14 + 4 * c(0.12, 2)))
			jaw(6 + 2 * bob(0.3))
			tail(Rz(3 * c(0.5)) @ Rx(-24 + 3 * bob(0.15)), Rz(4 * c(0.6)) @ Rx(-9 + 3 * bob(0.25)), Rz(5 * c(0.72)) @ Rx(-4 + 3 * bob(0.35)), Rz(6 * c(0.84)) @ Rx(4 * bob(0.45)))
		elif clip == "Flee":
			jaw(12 + 4 * c(0.6))
			tail(Rx(-46 - 7 * c(0.05)), Rx(-11 - 7 * c(0.17)), Rx(-6 - 8 * c(0.29)), Rx(2 - 10 * c(0.41)))
		elif clip == "Graze":
			# The nose along the ground, side to side; then it plants its forefeet and gnaws with its head on one side, tugging.
			gnaw = q((0, 0), (42, 0), (50, 1), (86, 1), (95, 0), (96, 0))
			sn = 1 - gnaw
			sniff = math.sin(TAU * f / 6) * sn
			chew = 0.5 - 0.5 * math.cos(TAU * f / 6)
			tug = sum(q((a - 3, 0), (a, 1), (a + 5, 0)) for a in (62, 78))
			self.trunk(b, pelvis=-5 + 2 * tug, waist=-9 + 2 * tug, chest=-23, neck=-72 + 1.2 * sniff + 7 * tug, head=-47 + 2.2 * sniff - 6 * gnaw + 9 * tug, at=(-0.04 - 0.06 * tug, -0.45),
				yaw=(0, 0, 0, 12 * s(2) * sn, 9 * s(2, -0.06) * sn + 5 * gnaw * math.sin(TAU * f / 12)), roll=(0, 0, 0, 0, 13 * gnaw * math.sin(TAU * (f - 46) / 48)))
			jaw(1.5 * sn + gnaw * (3 + 13 * chew * (1 - tug)))
			ears(Rx(2 - 8 * gnaw) @ Rz(12 * pulse(t, 0.2, 0.04)), Rx(2 - 8 * gnaw) @ Rz(-12 * pulse(t, 0.36, 0.04)))
			tail(Rz(3 * s(1)) @ Rx(-3 * gnaw), Rz(4 * s(1, -0.1)), Rz(5 * s(1, -0.2)), Rz(6 * s(1, -0.3)))
		elif clip == "Startle":
			# (a leap back off all fours, as in jungle_cats.py) It lands with its back up, its head low and its teeth bared.
			snarl = q((0, 0), (13, 0), (18, 1), (29, 0.95), (34, 0.1), (36, 0))
			jaw(q((0, 0), (5, 2), (10, 9), (15, 6)) if f < 15 else 6 * (1 - snarl) * (f < 18) + 21 * snarl + 3 * snarl * math.sin(TAU * f / 4))
			puff = q((0, 0), (5, 3), (11, 26), (18, 17), (24, 22), (30, 12), (36, 0))
			stiff = snarl * math.sin(TAU * f / 8)
			tail(Rx(-1.6 * puff), Rx(-0.5 * puff) @ Rz(2 * stiff), Rx(-0.2 * puff) @ Rz(3 * stiff), Rx(0.2 * puff) @ Rz(4 * stiff))
		elif clip == "Struggle":
			# All four feet dug in, the weight thrown back against the rope, the head shaken hard from side to side.
			pull = 0.5 + 0.5 * s(2, 0.05)
			shake = s(2)
			self.trunk(b, pelvis=3 + 2 * pull, waist=-4, chest=-8 + 3 * pull, neck=-14 + 13 * pull, head=-6 + 9 * s(2, -0.1), at=(-0.2 - 0.16 * pull, -0.26 + 0.05 * pull), x=0.05 * shake,
				yaw=(-3 * shake, 4 * shake, 5 * shake, 17 * s(2, -0.08), 18 * s(2, -0.16)), roll=(-2 * shake, 0, 5 * shake, 0, -17 * s(2, -0.2)))
			jaw(13 + 7 * s(4, 0.1))
			ears(Rx(44 + 6 * s(2)))
			tail(Rz(8 * s(2)) @ Rx(-10 - 6 * pull), Rz(10 * s(2, -0.1)) @ Rx(-4), Rz(12 * s(2, -0.2)), Rz(14 * s(2, -0.3)))
		elif clip == "Exhausted":
			# Quick open-mouthed panting, the tongue hanging out over the teeth; the head sinks, the flanks pump.
			br = s(6) + 0.15 * s(12)
			sway = s(1)
			self.trunk(b, pelvis=-1, waist=-3 + 0.8 * br, chest=-6 + 1.4 * br, neck=-22 + 2.5 * s(6, -0.1), head=-13 + 2.5 * s(6, -0.18), at=(0, -0.13 + 0.018 * br), x=0.025 * sway,
				yaw=(0, 0, 0, 4 * s(1, -0.07), 3 * s(1, -0.16)), roll=(1.6 * sway, 0, -1.2 * sway, 0, 3 * sway))
			jaw(17 + 3 * s(6, -0.1), 0.2 + 0.015 * s(6, -0.15), 48 + 6 * s(6, -0.2))
			ears(Rx(22 + 3 * br) @ Ry(-12), Rx(22 + 3 * br) @ Ry(12))
			tail(Rx(4 + 1.2 * sway), Rz(2 * sway), Rz(3 * sway), Rz(4 * s(1, -0.1)))
		return b

	def foot(self, clip, t, f, key):
		front, side = key[0] == "F", -1 if key[1] == "L" else 1
		if clip == "Graze":
			return dict(at=(side * 0.07, (0.02 if key == "FL" else 0.16) if front else -0.02, 0), shank=0 if front else 14, slide=0.12)
		if clip == "Exhausted":
			return dict(at=(side * 0.06, 0.05 if front else -0.03, 0), shank=0 if front else 4, slide=0.05)
		if clip == "Struggle":
			return dict(at=(side * 0.12, 0.2 if front else 0.12, 0), shank=0 if front else 20, slide=0.05)
		return JungleCat.foot(self, clip, t, f, key)

	ACTION = (("Startle", (4, 8, 12, 18, 25), "side"), ("Flee", (0, 2, 5, 7, 9), "side"), ("Struggle", (2, 6, 10, 15, 20), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def make_material(self, path):
		mat = Z.Animal.make_material(self, path)
		if self.looking:
			fur_locks.cull(mat)  # draft pictures: the hair is seen from outside only, as in the game
		return mat

	looking = False
	widest = GemAnimal.widest

	def draft(self, args):
		self.looking = True
		GemAnimal.draft(self, args)

	def load(self, path, loc, yaw):
		"""In the picture of the four coats: closer together and further round, or the last one's nose is cut off."""
		return super().load(path, (0.95 * loc[0] - 0.9, *loc[1:]) if yaw else loc, 1.1 * yaw)

	def export(self, path):
		super().export(path)
		jpeg_images(path)
		return path


if __name__ == "__main__":
	main(DireWolf)
