"""Farmerville red fox generator (Blender 5.x, run as a Python module).

    python assets/blender/red_fox.py --preview     # options in zone6_common.py

One mesh, rig and set of clips; four coats: Red (black stockings, white bib, white tail tip), Cross (a dark cross over
the spine and shoulders), Silver (black, frosted with silver) and Platinum (pale grey-white).

An adult in its winter coat, on the bones and foot work of the jungle cats (jungle_cats.py: a real knee, a high hock and
a sliding shoulder blade). Measured on side-on and front-on photos, as shares of the shoulder height: belly 0.45 to 0.5
above the ground, feet 0.85 to 1.0 apart, chest to rump 1.3, head 0.38 long with the muzzle half of it, face 0.31 wide
with its fur, eyes half the face's width apart, ears 0.23 high, forearm 0.11 and wrist 0.07 thick, hock 0.25 above the
ground, brush 0.95 to 1.1 long and 0.2 to 0.3 thick (0.3 and more in winter, as here). Lengths below are in design units (the shoulder is 3 high), K studs
each; the head is drawn in its own units round its joint.

The mouth is modelled open and folded shut for the rest pose, with a palate, a tongue and teeth in both jaws. The coat is
painted hair by hair (skin_detail.py) and stands off the body in real tufts (fur_tufts.py), longest on the ruff and brush.

Clips (24 fps): Idle 72, Walk 16 (a light trot on diagonal legs, the back level), Run 14 (a springy bound), Graze 96
(sniffing, then a mousing dip of the head), Startle 36 (a high arched hop), Flee 12, Struggle 26, Exhausted 72 (panting),
Squint 48.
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
from fur_tufts import grow  # noqa: E402
from jungle_cats import GAPE, JungleCat, mirror  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline)

TOOTH, TONGUE = 4, 5  # vertex kinds, after zone6_common's, until the skin is on
TAIL_S = (0.0, 0.25, 0.5, 0.75, 1.0)
EAR = np.array((0.3, -0.03, 0.38))  # foot of the right ear, head units
NOSE = np.array((0, 0.985, -0.165))
EAR_TOP, EAR_R = 0.36, (0.21, 0.075)  # from the foot to the middle of the round tip; half width at both
LIPS = ((0.2, -0.24), (0.4, -0.272), (0.6, -0.3), (0.8, -0.318), (1.0, -0.312))  # the mouth line from the side: y, z


def lips_z(q):
	"""Height of the closed lips, head units; the upper lip hangs a little lower at the sides."""
	y, z = np.array(LIPS).T
	return np.interp(q[:, 1], y, z) - 0.12 * np.clip(np.abs(q[:, 0]) - 0.03, 0, 0.12)


class RedFox(JungleCat):
	SPECIES = "RedFox"
	VARIANTS = ["Red", "Cross", "Silver", "Platinum"]
	K = 0.8
	HEAD_S = 1.0
	HIPS, WAIST, RIBS, NAPE, HEAD = (-1.4, 2.42), (-0.55, 2.5), (0.35, 2.5), (1.3, 2.6), (1.85, 3.36)
	FORE = dict(x=0.27, blade=(1.05, 2.72), joint=(1.4, 1.98), elbow=(1.06, 1.5), wrist=(1.16, 0.38), ground=1.32)
	HIND = dict(x=0.27, joint=(-1.42, 2.25), knee=(-1.2, 1.52), hock=(-1.66, 0.82), ball=(-1.55, 0.17), ground=-1.42)
	# The trunk: y -> top, bottom, half width. A deep chest, a belly that rises a little, all under a full coat.
	TRUNK = np.array([
		(-1.98, 2.5, 2.12, 0.16), (-1.8, 2.74, 1.8, 0.35), (-1.42, 2.89, 1.6, 0.47), (-1.0, 2.92, 1.5, 0.5), (-0.5, 2.9, 1.42, 0.515),
		(0.0, 2.91, 1.35, 0.525), (0.5, 2.92, 1.3, 0.53), (1.0, 2.92, 1.3, 0.52), (1.4, 2.92, 1.42, 0.48), (1.7, 2.8, 1.66, 0.38), (1.9, 2.6, 2.0, 0.2)])
	STAND = dict(pitch=0.0, at=0.0, feet=dict(FL=0.05, FR=-0.05, BL=-0.08, BR=0.04), shank=dict(BL=0, BR=0))
	VOXEL = 0.0155
	TRIS, TUFTS, MAX_TRIS = 4700, 1720, 9500
	HINGE = np.array((0, 0.47, -0.25))
	SIZE = ((0.75, 1.3), (5.4, 6.3), (3.2, 3.7))
	LID_KIT = dict(cover=0.36, rise=0.2, angry=9, lash=4, margin=12)
	CLIPS = {"Idle": 72, "Walk": 16, "Run": 14, "Graze": 96, "Startle": 36, "Flee": 12, "Struggle": 26, "Exhausted": 72}
	GAITS0 = {
		"Walk": dict(duty=0.53, exc=1.5, ahead=(0.47, 0.45), lift=(0.17, 0.2), top=(0.42, 0.5), off=(0.8, 0.8), land=(0.6, 0.4), phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
		"Run": dict(duty=0.3, exc=2.3, ahead=(0.46, 0.4), lift=(0.36, 0.4), top=(0.42, 0.42), off=(0.35, 0.1), land=(0.2, 0.35), phase={"BL": 0.0, "BR": 0.07, "FR": 0.45, "FL": 0.53}),
		"Flee": dict(duty=0.26, exc=2.4, ahead=(0.46, 0.4), lift=(0.38, 0.4), top=(0.41, 0.42), off=(0.35, 0.0), land=(0.2, 0.25), phase={"BL": 0.0, "BR": 0.06, "FR": 0.43, "FL": 0.5}),
	}
	RELIEF = (
		((0.2, 0.52, 0.02), (0.1, 0.1, 0.08), -0.034),  # the eye socket
		((0.0, 0.5, 0.2), (0.07, 0.16, 0.12), -0.02),  # furrow of the forehead
		((0.19, 0.62, -0.12), (0.07, 0.14, 0.08), -0.012),  # under the eye, beside the bridge
		((0.0, 0.18, 0.42), (0.14, 0.22, 0.08), 0.02),
	)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k) for c, g in self.GAITS0.items()}
		self.SOLE = 0.42 * k
		self.LO, self.HI = (-1.0 * k, -4.6 * k, -0.06), (1.0 * k, 3.3 * k, 4.75 * k)
		at = lambda *p: tuple(self.from_head(np.array(p, float)) * k)
		h = self.HEAD_S * k
		self.SNOUT_Y, self.SNOUT_MAX = at(0, 0.8, 0)[1], 0.35 * k
		self.EYE = dict(r=0.091 * h, sink=0.46, origin=at(0.12, 0.3, 0.035), aim=(0.36, 0.93, 0), gaze=(0.5, 0.86, 0.02))
		self.LID = dict(open=29, low=-27, close=30, low_close=20, angry=14)  # the outline of the eye at rest
		self.NECK = dict(at=(0, 1.6 * k, 2.85 * k), axis=(0, 0.75, 0.66), reach=1.5 * k)
		self.HEAD_LOOK = (0, -0.18 * h, -0.02 * h, 1.75 * h)
		Z.Animal.__init__(self, voxel_scale)

	def make_eye(self, sx):
		"""Slanted down to the nose, but less than a big cat's."""
		e = Z.Animal.make_eye(self, sx)
		a = sx * math.radians(10)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	def setup_lid_kit(self):
		"""Lids that reach further back into the head, so that they still cover the eye's rim when a blink turns them past the squint."""
		if getattr(self, "kit", None) is None:
			super().setup_lid_kit()
			self.kit["back_up"] += 28
			self.kit["back_low"] -= 28

	# -- anatomy --
	def tail(self):
		"""The brush: down from the rump and out behind, clear of the hocks and of the ground."""
		pts = [(-1.8, 2.56), (-2.12, 2.42), (-2.45, 2.12), (-2.78, 1.74), (-3.12, 1.38), (-3.48, 1.1), (-3.84, 0.95), (-4.12, 0.92)]
		rad = [0.17, 0.23, 0.33, 0.42, 0.465, 0.44, 0.31, 0.08]
		x = np.linspace(0, len(pts) - 1, 26)
		key = lambda i: [spline(v, [(j, p[i]) for j, p in enumerate(pts)]) for v in x]
		out = np.array([np.zeros(len(x)), key(0), key(1)]).T
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.interp(x, range(len(rad)), rad), L / L[-1]

	def along_tail(self, P):
		pts, rad, s = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		return s[seg] + (s[np.minimum(seg + 1, len(s) - 1)] - s[seg]) * t

	def bones(self):
		B = super().bones()
		h = lambda *p: tuple(self.from_head(np.array(p, float)) * self.K)
		B["Head"] = (B["Head"][0], h(0, 1.0, 0), "Neck")
		B["Jaw"] = (h(*self.HINGE), h(0, 1.0, -0.36), "Head")
		for s, sx in SIDES.items():
			turn = self.ear_turn(sx)
			foot = EAR * (sx, 1, 1)
			B["Ear" + s] = (h(*foot), h(*(foot + turn @ (0, 0, 0.42))), "Head")
		return B

	@staticmethod
	def ear_turn(sx):
		"""From the ear's own axes (x across, y the way it opens, z to the tip): leaning out, open to the front and side."""
		return rot_z(-sx * 24) @ rot_y(sx * 20) @ rot_x(3)

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			K = self.K
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=0.024))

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
			wc, wh = smoothstep(0.5, -0.3, t), smoothstep(0.55, 1.2, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone((0, 1.16, 2.3), (0, 1.8, 3.2), 0.58, 0.44), 0.3, neck_w, "torso")
		add("bib", ell((0, 1.6, 2.24), (0.38, 0.36, 0.56), rot_x(-24)), 0.3, neck_w, "torso")
		for s, sx in SIDES.items():
			F, H = "LegF" + s, "LegB" + s
			x = sx * self.FORE["x"]
			sh = two("Chest", F + "_Shoulder", lambda P: np.full(len(P), 0.7))
			add("shoulder" + s, ell((sx * 0.27, 1.2, 2.18), (0.2, 0.36, 0.58), rot_x(24)), 0.2, sh, "torso")
			upper = lambda P, F=F: (lambda t: {F + "_Shoulder": 0.7 * smoothstep(0.7, 0.0, t), F + "_Upper": 1 - 0.7 * smoothstep(0.7, 0.0, t)})(seg_t(P, (0, *self.FORE["joint"]), (0, *self.FORE["elbow"])))
			add("arm" + s, cone((x, 1.32, 1.88), (x, 1.08, 1.5), 0.24, 0.19), 0.2, upper, "leg")
			fa = lambda P, F=F: (lambda t: (lambda u, l: {F + "_Upper": u, F + "_Hoof": l, F + "_Lower": 1 - u - l})(0.5 * smoothstep(0.22, 0.0, t), 0.5 * smoothstep(0.82, 1.0, t)))(seg_t(P, (0, *self.FORE["elbow"]), (0, *self.FORE["wrist"])))
			add("forearm" + s, cone((x, 1.1, 1.42), (x, 1.16, 0.42), 0.18, 0.115), 0.1, fa, "leg")
			paw = two(F + "_Lower", F + "_Hoof", lambda P: 0.5 + 0.5 * smoothstep(0.4, 0.22, P[:, 2]))
			add("wrist" + s, cone((x, 1.16, 0.4), (x, 1.25, 0.15), 0.115, 0.115), 0.05, paw, "paw")
			only = const_w(**{F + "_Hoof": 1})
			g = self.FORE["ground"]
			add("paw" + s, ell((x, g + 0.01, 0.1), (0.135, 0.21, 0.12)), 0.05, only, "paw")
			for i in (-1.5, -0.5, 0.5, 1.5):
				add(f"toe{s}{i}", ell((x + i * 0.066, g + 0.18 - 0.045 * abs(i), 0.082), (0.042, 0.095, 0.083)), 0.02, only, "paw")
			# Hind leg: a furry thigh, a slim open shin, the point of the hock and a long upright foot.
			x = sx * self.HIND["x"]
			th = two("Hips", H + "_Upper", lambda P: 0.12 + 0.8 * smoothstep(2.3, 1.65, P[:, 2] - 0.25 * (P[:, 1] + 1.4)))
			add("haunch" + s, ell((sx * 0.25, -1.42, 2.18), (0.22, 0.47, 0.55), rot_x(-8)), 0.18, two("Hips", H + "_Upper", lambda P: 0.1 + 0.5 * smoothstep(2.5, 1.8, P[:, 2])), "torso")
			add("thigh" + s, cone((x, -1.38, 2.0), (x * 1.04, -1.24, 1.5), 0.33, 0.2), 0.16, th, "leg")
			add("ham" + s, cone((x, -1.6, 1.95), (x, -1.46, 1.4), 0.22, 0.13), 0.14, th, "leg")
			shin = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Upper": u, H + "_Hock": l, H + "_Lower": 1 - u - l})(0.5 * smoothstep(0.3, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["knee"]), (0, *self.HIND["hock"])))
			add("shin" + s, cone((x, -1.22, 1.46), (x, -1.62, 0.84), 0.175, 0.105), 0.1, shin, "leg")
			add("calf" + s, cone((x, -1.42, 1.36), (x, -1.66, 0.94), 0.13, 0.08), 0.1, shin, "leg")
			foot = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Lower": u, H + "_Hoof": l, H + "_Hock": 1 - u - l})(0.5 * smoothstep(0.2, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["hock"]), (0, *self.HIND["ball"])))
			add("foot" + s, cone((x, -1.68, 0.82), (x, -1.56, 0.18), 0.105, 0.11), 0.05, foot, "leg")
			paw = two(H + "_Hock", H + "_Hoof", lambda P: 0.5 + 0.5 * smoothstep(0.3, 0.16, P[:, 2]))
			only = const_w(**{H + "_Hoof": 1})
			g = self.HIND["ground"]
			add("hpaw" + s, ell((x, g - 0.01, 0.095), (0.125, 0.21, 0.115)), 0.05, paw, "paw")
			for i in (-1.5, -0.5, 0.5, 1.5):
				add(f"htoe{s}{i}", ell((x + i * 0.062, g + 0.17 - 0.045 * abs(i), 0.08), (0.04, 0.092, 0.08)), 0.02, only, "paw")
		pts, rad, _ = self.tail()

		def tail_w(P):
			s = self.along_tail(P)
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		# The head: a flat broad skull, a small step at the eyes, a long fine muzzle, and cheeks that swell into the ruff.
		on_head("skull", ell((0, 0.1, 0.16), (0.375, 0.37, 0.315)), 0.16)
		on_head("forehead", ell((0, 0.3, 0.17), (0.28, 0.24, 0.18)), 0.14)
		on_head("bridge", cone((0, 0.44, 0.02), (0, 0.89, -0.17), 0.165, 0.095), 0.1)
		on_head("muzzle", cone((0, 0.42, -0.15), (0, 0.84, -0.235), 0.23, 0.13), 0.1, "muzzle")
		on_head("jaw", cone((0, 0.26, -0.27), (0, 0.82, -0.33), 0.19, 0.085), 0.08, "muzzle")
		for s, sx in SIDES.items():
			on_head("cheekbone" + s, ell((sx * 0.27, 0.25, -0.06), (0.2, 0.26, 0.2)), 0.14)
			on_head("masseter" + s, ell((sx * 0.27, 0.1, -0.2), (0.22, 0.28, 0.22)), 0.16)
			on_head("brow" + s, cone((sx * 0.1, 0.47, 0.13), (sx * 0.24, 0.36, 0.15), 0.055, 0.055), 0.08)
			for i, (y, z, w, r) in enumerate(((0.0, 0.02, 0.52, 0.18), (-0.04, -0.18, 0.62, 0.2), (-0.03, -0.4, 0.53, 0.2))):
				on_head(f"ruff{s}{i}", cone((sx * 0.27, y + 0.1, z + 0.04), (sx * w, y - 0.09, z - 0.07), r, 0.07), 0.16, "ruff")
			foot, turn = EAR * (sx, 1, 1), self.ear_turn(sx)

			def blade(P, foot=foot, turn=turn, lo=0.0, dy=0.0, r=EAR_R, top=EAR_TOP, flat=0.46):
				"""A round cone pressed flat: broad at the foot, a pointed tip."""
				q = ((P - foot) @ turn - np.array((0, dy, 0))) / (1, flat, 1)
				return sd_roundcone(q, np.array((0, 0, lo)), np.array((0, 0, top)), *r) * flat
			on_head("ear" + s, lambda P, blade=blade: np.maximum(blade(P), -blade(P, dy=0.105, r=(EAR_R[0] - 0.035, EAR_R[1] - 0.03), top=EAR_TOP - 0.01, lo=0.05, flat=0.66)), 0.05, "ear",
				(lambda n, foot, turn: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(-0.02, 0.12, ((P - foot) @ turn)[:, 2])))("Ear" + s, foot, turn))
		on_head("nose", ell((0, 0.955, -0.17), (0.077, 0.06, 0.058), rot_x(-8)), 0.025, "nose")
		on_head("chin", ell((0, 0.81, -0.37), (0.095, 0.07, 0.05)), 0.05, "muzzle")
		return out

	# -- mouth --
	def halves(self, P, canines=False):
		"""Distances to the head above the lips and to the lowered jaw."""
		k = self.K * self.HEAD_S
		q = self.to_head(P / self.K)
		up = np.maximum(self.form(P), (lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = self.to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		own = own - self.relief(C)
		t = smoothstep(self.HINGE[1] + 0.02, self.HINGE[1] + 0.16, c[:, 1])
		low = np.maximum(self.form(C) * (1 - t) + own * t, (c[:, 2] - lips_z(c)) * k)
		up = np.maximum(up, -k * self.palate(q))
		return up, low

	@staticmethod
	def palate(q):
		"""A hollow over the tongue."""
		return sd_ellipsoid(q, (0, 0.71, -0.3), (0.105, 0.19, 0.06), rot_x(-6))

	def fittings(self):
		"""The teeth and the tongue, too fine for the field: (points in head units, mouth shut; faces; kind; on the jaw?)."""
		out = []

		def half(y, dz):  # half the width of the closed muzzle near the lips
			o = self.from_head(np.array((0, y, float(lips_z(np.array([[0.1, y, 0]]))[0]) + dz))) * self.K
			d = np.linspace(0, 0.4, 400)
			P = o + np.stack([d, 0 * d, 0 * d], 1)
			return float(d[np.argmax(self.form(P) > 0)]) / self.K

		def room(x, y, up):  # how deep the closed jaw is over or under the lips there
			o = self.from_head(np.array((x, y, float(lips_z(np.array([[x, y, 0]]))[0])))) * self.K
			d = np.linspace(0.005, 0.3, 300)
			P = o + np.stack([0 * d, 0 * d, -up * d], 1)
			return float(d[np.argmax(self.form(P) > 0)]) / self.K

		def cone(root, tip, r, jaw, n=5):
			root, tip = np.array(root), np.array(tip)
			ring = [root + r * np.array((0.75 * math.cos(TAU * i / n), math.sin(TAU * i / n), 0)) for i in range(n)]
			out.append((np.array(ring + [tip]), [(i, (i + 1) % n, n) for i in range(n)], TOOTH, jaw))
		z = lambda y: float(lips_z(np.array([[0.1, y, 0]]))[0])
		for jaw in (False, True):
			up = -1 if jaw else 1
			gum = 0.012 * up
			for sx in (-1, 1):
				inset = 0.055 if jaw else 0.045
				y = 0.835 if jaw else 0.8
				w = half(y, gum) - inset
				long = min(0.085, room(w, y - 0.012, up) - 0.022)
				cone((sx * w, y, z(y) + 2 * gum), (sx * w, y - 0.012, z(y) - long * up), 0.024, jaw, 6)  # canine
				for y in (0.715, 0.65, 0.585):
					w = half(y, gum) - inset
					cone((sx * w, y, z(y) + 2 * gum), (sx * w, y - 0.008, z(y) - min(0.056 if jaw else 0.034, room(w, y, up) - 0.02) * up), 0.036, jaw)
				for i in (0.5, 1.5):  # front teeth
					y = (0.875 if jaw else 0.885) - 0.012 * i
					cone((sx * 0.022 * i, y, z(y) + 2 * gum), (sx * 0.022 * i, y, z(y) - 0.026 * up), 0.013, jaw, 4)
		# The tongue lies on the floor of the mouth.
		V, F, m, n = [], [], 7, 8
		for i in range(m):
			t = i / (m - 1)
			y = 0.49 + 0.31 * t
			w = 0.085 * math.sqrt(max(0.05, 1 - max(0.0, (t - 0.55) / 0.45) ** 2.4))
			for j in range(n):
				a = TAU * j / n
				x, h = math.cos(a), math.sin(a)
				V.append((w * x, y, z(y) + 0.004 + 0.026 * h - (0.009 if abs(x) < 0.1 and h > 0 else 0) + 0.012 * smoothstep(0.75, 1.0, t)))
		for i in range(m - 1):
			for j in range(n):
				k = (j + 1) % n
				F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
		F.append(tuple((m - 1) * n + j for j in range(n)))
		out.append((np.array(V), F, TONGUE, True))
		return out

	def build_mesh(self):
		ob = Z.Animal.build_mesh(self)
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		kind, self.on_jaw = list(self.kind), [None] * len(V)
		for pts, faces, k, jaw in self.fittings():
			pts = self.from_head(pts) * self.K
			if jaw:
				pts = self.swing(pts, -GAPE)
			mid, n = pts.mean(0), len(V)
			for f in faces:
				A = pts[list(f)]
				if np.cross(A[1] - A[0], A[2] - A[0]) @ (A.mean(0) - mid) < 0:
					f = f[::-1]
				F.append(tuple(n + i for i in f))
			V += [tuple(p) for p in pts]
			kind += [k] * len(pts)
			self.on_jaw += [jaw] * len(pts)
		self.side = np.concatenate([self.side, np.full(len(V) - len(self.side), "", self.side.dtype)])
		self.kind = np.array(kind)
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def skin(self, ob, arm):
		"""Teeth and tongue go wholly with their own jaw."""
		n = len(self.on_jaw)
		self.kind = np.where(self.kind >= TOOTH, Z.BODY, self.kind)
		keep, mine = self.jaw_w, np.array([v is not None for v in self.on_jaw])
		want = np.array([1.0 if v else 0.0 for v in self.on_jaw])

		def jaw_w(P):
			w = keep(P)
			if len(P) == len(self.kind):
				w[:n] = np.where(mine, want, w[:n])
			return w
		self.jaw_w = jaw_w
		super().skin(ob, arm)
		del self.jaw_w
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(mine)[0]:
			i = int(i)
			for g in [g.group for g in ob.data.vertices[i].groups]:
				ob.vertex_groups[g].remove([i])
			(jaw if self.on_jaw[i] else head).add([i], 1.0, "REPLACE")

	# -- texture --
	def unwrap(self, ob):
		"""Parts that hide one another from some side are unwrapped apart, or they would share the same texels."""
		me = ob.data
		first = np.array([p.vertices[0] for p in me.polygons])
		C, N = np.array([p.center[:] for p in me.polygons]), np.array([p.normal[:] for p in me.polygons])
		kind = self.kind[first]
		body = kind == Z.BODY
		region = self.regions(C)
		H = self.to_head(self.closed(C) / self.K)
		mouth = body & self.in_mouth(C, N, 0.45)
		tail, ear = body & (region == "tail"), body & (region == "ear") & ~mouth
		leg = body & np.isin(region, ["leg", "paw"])
		face = body & ~mouth & ~ear & (H[:, 1] > 0.12) & ~leg
		left = C[:, 0] < 0
		groups = [mouth, tail, ear & left, ear & ~left, leg & left, leg & ~left, face, body & ~mouth & ~tail & ~ear & ~leg & ~face, kind == TONGUE, (kind > 0) & (kind < TOOTH)]
		size = [1.35, 0.95, 1.4, 1.4, 0.95, 0.95, 2.1, 1.0, 1.0, 2.0]
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for part in groups:
			me.polygons.foreach_set("select", part)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for part, s in zip(groups, size):
			ps = [p for p, m in zip(me.polygons, part) if m]
			flat = 0.0
			for p in ps:
				a, b, c = (uv[i].uv for i in list(p.loop_indices)[:3])
				flat += abs((b - a).cross(c - a)) * (2 if len(p.vertices) == 4 else 1)
			f = s * math.sqrt(sum(p.area for p in ps) / max(flat, 1e-9)) * 0.1
			for p in ps:
				g = f
				for i in p.loop_indices:
					uv[i].uv = uv[i].uv * g
		# Each eyeball is one round piece, opened out from the pupil: no seams or overlaps where it shows.
		for p in me.polygons:
			if self.kind[p.vertices[0]] != Z.EYE:
				continue
			e = min(self.eyes.values(), key=lambda e: _len(np.array(p.center) - e["c"]))
			for i, v in zip(p.loop_indices, p.vertices):
				q = np.array(me.vertices[v].co) - e["c"]
				a, b, c = q @ e["s"], q @ e["u"], q @ e["f"]
				w = 0.44 * e["r"] * math.atan2(math.hypot(a, b), c) / max(math.hypot(a, b), 1e-9)
				uv[i].uv = (w * a, w * b)
		# The teeth are one colour: they share a few texels in a strip along the top.
		teeth = kind == TOOTH
		me.polygons.foreach_set("select", ~teeth)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for p, m in zip(me.polygons, teeth):
			for i, spot in zip(p.loop_indices, ((0.01, 0.99), (0.03, 0.99), (0.02, 0.998), (0.0, 0.0))):
				uv[i].uv = spot if m else uv[i].uv * 0.982

	def in_mouth(self, P, N, turn=0.3):
		"""Is this point of the open model on the inside of the mouth?"""
		jaw = self.jaw_w(P)
		H = self.to_head((P + jaw[:, None] * (self.swing(P, GAPE) - P)) / self.K)
		off = np.where(jaw > 0.5, 1, -1) * (lips_z(H) - H[:, 2])  # into its own half, away from the lips
		gap = (off < 0.014) & (off > -0.06) & (H[:, 1] > self.HINGE[1] + 0.05) & (np.where(jaw > 0.5, 1, -1) * N[:, 2] > turn) & (H[:, 1] < 0.95) & (H[:, 2] < -0.1)
		opened = self.to_head(P / self.K)
		throat = (np.abs(opened[:, 1] - self.HINGE[1]) < 0.05) & (N[:, 1] > 0.5) & (np.abs(opened[:, 0]) < 0.13) & (np.abs(opened[:, 2] + 0.285) < 0.035)
		return gap | throat | ((self.palate(opened) < 0.012) & (jaw < 0.5))

	COMMON = dict(nose=rgb(30, 26, 29), lip=rgb(34, 26, 27), liner=rgb(26, 19, 19), iris=rgb(108, 58, 30))
	COATS = {
		"Red": dict(COMMON, coat=rgb(208, 104, 42), back=rgb(164, 74, 30), flank=rgb(222, 138, 70), tick=rgb(236, 196, 150), dark=rgb(74, 40, 26), pale=rgb(247, 241, 230), belly=rgb(222, 206, 186),
			sock=rgb(36, 29, 30), face=rgb(230, 130, 60), bridge=rgb(204, 128, 74), tear=rgb(96, 50, 30), ear=rgb(34, 28, 30), inner=rgb(232, 214, 190), hollow=rgb(92, 66, 54), tail=rgb(196, 104, 48), tip=rgb(250, 247, 240), ticks=0.22, lid=rgb(176, 96, 48)),
		"Cross": dict(COMMON, coat=rgb(188, 124, 72), back=rgb(120, 82, 56), flank=rgb(206, 158, 108), tick=rgb(222, 200, 168), dark=rgb(42, 33, 32), pale=rgb(196, 176, 152), belly=rgb(62, 50, 47),
			sock=rgb(33, 27, 28), face=rgb(170, 116, 74), bridge=rgb(84, 62, 52), tear=rgb(46, 36, 34), ear=rgb(32, 27, 29), inner=rgb(206, 186, 160), hollow=rgb(76, 60, 54), tail=rgb(112, 84, 64), tip=rgb(248, 245, 238), ticks=0.35, lid=rgb(158, 112, 78), cross=1.0, iris=rgb(116, 66, 32)),
		"Silver": dict(COMMON, coat=rgb(50, 47, 54), back=rgb(44, 41, 48), flank=rgb(62, 59, 67), tick=rgb(204, 206, 214), dark=rgb(26, 24, 29), pale=rgb(64, 61, 69), belly=rgb(40, 37, 43),
			sock=rgb(30, 28, 32), face=rgb(56, 53, 60), bridge=rgb(38, 35, 41), tear=rgb(26, 24, 28), ear=rgb(28, 26, 30), inner=rgb(120, 116, 124), hollow=rgb(52, 48, 54), tail=rgb(46, 43, 50), tip=rgb(248, 247, 246), ticks=0.62, lid=rgb(116, 112, 124), frost=1.0, iris=rgb(150, 88, 38), liner=rgb(16, 14, 17)),
		"Platinum": dict(COMMON, coat=rgb(198, 197, 200), back=rgb(150, 150, 158), flank=rgb(216, 214, 214), tick=rgb(250, 250, 252), dark=rgb(112, 116, 134), pale=rgb(252, 251, 249), belly=rgb(240, 239, 238),
			sock=rgb(168, 167, 174), face=rgb(196, 195, 199), bridge=rgb(248, 247, 246), tear=rgb(146, 146, 158), ear=rgb(120, 122, 138), inner=rgb(240, 226, 222), hollow=rgb(168, 142, 142), tail=rgb(190, 189, 194), tip=rgb(255, 254, 252), ticks=0.4, lid=rgb(168, 170, 182), nose=rgb(74, 62, 66),
			lip=rgb(84, 68, 72), liner=rgb(54, 46, 52), iris=rgb(116, 76, 46), blaze=1.0),
	}

	def flow(self, q, region):
		"""Which way the hair lies (design units, mouth shut)."""
		x, y, z = q.T
		out = np.stack([0.12 * np.sign(x), np.full(len(q), -1.0), -0.3 - 0.45 * smoothstep(2.6, 1.7, z)], 1)
		neck = (smoothstep(1.1, 1.6, y) * np.isin(region, ["torso"]))[:, None]
		out = out * (1 - neck) + np.stack([0.25 * np.sign(x), np.full(len(q), -0.75), -0.9 * np.ones(len(q))], 1) * neck
		out[np.isin(region, ["leg", "paw"])] = (0, -0.25, -1)
		t = region == "tail"
		if t.any():
			pts, rad, _ = self.tail()
			d = np.diff(np.asarray(pts, float), axis=0)
			d = d / _len(d)[:, None]
			i = np.minimum(sd_polyline(q[t], pts, rad)[1], len(d) - 1)
			away = q[t] - pts[i]
			away = away - (away * d[i]).sum(1)[:, None] * d[i]
			out[t] = d[i] + 0.35 * away / np.maximum(_len(away), 1e-6)[:, None]
		H = self.to_head(q)
		# Over the face it fans out from the nose, and turns down and back into the ruff behind the cheeks.
		face = np.isin(region, ["head", "muzzle", "nose", "ruff"])
		fan = H - np.array([0, 1.02, -0.14])
		fan = fan / np.maximum(_len(fan), 1e-6)[:, None]
		back = np.stack([0.5 * np.sign(x) * smoothstep(0.0, 0.2, np.abs(H[:, 0])), np.full(len(q), -0.75), -0.2 - 0.9 * smoothstep(0.1, -0.35, H[:, 2])], 1)
		k = smoothstep(0.5, -0.05, H[:, 1])[:, None]
		out[face] = (fan * (1 - k) + back * k)[face]
		ear = region == "ear"
		out[ear] = (np.stack([0.3 * np.sign(x), 0 * x, 1 + 0 * x], 1))[ear]
		return out / np.maximum(_len(out), 1e-6)[:, None]

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.texel = kind[kind != Z.EYE]
		return super().paint_all(raster, variant)

	def paint(self, P, N, region, variant):
		opened, closed = P, self.closed(P)
		hairs, locks, crease, rag = self.coat_detail(P, N, region)
		crease = crease * (1 - 0.8 * smoothstep(0.1, 0.25, self.to_head(closed / self.K)[:, 1]) * ~np.isin(region, ["leg", "paw", "ear"]))  # it is worked out with the jaw down
		C = self.COATS[variant]
		one = lambda c: np.tile(c, (len(P), 1))
		P = closed / self.K  # painted with the mouth shut
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		leg, torso, tail, ear = np.isin(region, ["leg", "paw"]), region == "torso", region == "tail", region == "ear"
		H = mirror(self.to_head(P))
		R = P + 1.5 * rag  # where the markings are looked up, so that they end in hairs
		HR = mirror(self.to_head(P + rag))
		rx, ry, rz = np.abs(R[:, 0]), R[:, 1], R[:, 2]
		h = np.isin(region, ["head", "muzzle", "nose", "ruff"]) | (H[:, 1] > 0.3) & ~ear & ~leg
		soft = lambda c, r, e=0.3, H=H: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		big = S.noise(P, 1.6, 4)
		# Body: deep along the back, light on the flanks, grizzled hairs, a paler underside.
		col = one(C["coat"]) * (0.94 + 0.12 * big)[:, None]
		col = mix(col, C["flank"], 0.75 * smoothstep(2.45, 1.95, rz) * torso)
		col = mix(col, C["back"], 0.85 * smoothstep(2.5, 2.8, rz + 0.12 * (big - 0.5)) * smoothstep(1.9, 1.3, ry) * (torso | (region == "leg")))
		if "cross" in C:
			# How dark: most along the backbone and over the withers, less and less down the shoulder, wide soft edges.
			wave = 0.22 * (S.noise(P, 1.9, 9) - 0.5)
			spine = smoothstep(0.42, 0.04, rx + wave) * smoothstep(2.2, 2.7, rz) * smoothstep(1.75, 1.2, ry)
			down = smoothstep(1.45, 2.6, rz + wave)
			band = smoothstep(0.34 + 0.3 * down, 0.0, np.abs(ry - 0.92 + 0.3 * (rz - 2.4) + 0.5 * wave)) * (0.12 + 0.88 * down)
			rump = 0.55 * smoothstep(-1.0, -1.8, ry) * smoothstep(1.9, 2.5, rz)
			dark = 1 - (1 - spine) * (1 - band) * (1 - rump)
			dark = np.clip(dark + 1.1 * (0.65 * locks + 0.35 * hairs - 0.5) * 4 * dark * (1 - dark), 0, 1)  # it goes over into the coat hair by hair
			col = mix(col, C["dark"], 0.9 * dark * (torso | leg | tail) * (H[:, 1] < 0.0))
			shade = smoothstep(1.9, 1.5, rz) * (torso | leg)
			col = mix(col, C["belly"], 0.85 * shade)
		under = smoothstep(1.85, 1.55, rz + 0.25 * nz) * torso
		col = mix(col, C["belly"], 0.9 * under)
		inside = leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(1.15, 1.45, rz)
		col = mix(col, C["belly"], 0.8 * inside)
		# The brush: dark-tipped hairs, a white tip.
		s = self.along_tail(R)
		tc = mix(one(C["tail"]), C["dark"], np.clip(0.75 * (1 - locks) * smoothstep(0.1, 0.4, s) + 0.35 * smoothstep(0.55, 0.8, s) * (z > 0), 0, 1))
		if "blaze" not in C:
			tc = mix(tc, C["dark"], 0.55 * smoothstep(0.06, 0.03, np.abs(s - 0.2)) * (N[:, 2] > 0.2))
		tc = mix(tc, C["tip"], smoothstep(0.8, 0.87, s + 0.05 * (locks - 0.5)))
		col = np.where(tail[:, None], mix(tc, col, smoothstep(0.1, 0.02, s)), col)
		# Grizzle: single pale guard hairs on the back, the haunches and the forehead.
		where = np.maximum(smoothstep(1.7, 2.4, rz) * (torso | (region == "leg")) * (0.35 + 0.65 * smoothstep(0.9, -0.6, y)), 0.5 * h * smoothstep(0.62, 0.3, H[:, 1]) * smoothstep(-0.05, 0.12, H[:, 2]))
		where = np.maximum(where, 0.3 * tail * smoothstep(0.85, 0.7, s))
		col = mix(col, C["tick"], C["ticks"] * where * smoothstep(0.52, 0.8, hairs))
		# White bib: the front of the neck and the chest, under the line of the cheeks.
		front = 0.72 * (ry - self.NAPE[0]) - 0.7 * (rz - self.NAPE[1])
		bib = smoothstep(0.24, 0.36, front - 0.25 * smoothstep(0.28, 0.46, rx)) * smoothstep(0.52, 0.42, rx) * torso * smoothstep(1.35, 1.55, rz) * (ry > 1.0)
		if "frost" in C:
			bib = 0.4 * bib
		col = mix(col, C["pale"], bib * (0.55 if "cross" in C else 1))
		# Face: warm crown and bridge; white lips, chin, cheeks and the front of the ruff.
		fy, fz = HR[:, 1], HR[:, 2]
		fc = mix(one(C["face"]), C["bridge"], smoothstep(0.42, 0.7, fy))
		fc = mix(fc, C["back"], 0.35 * smoothstep(0.16, 0.05, HR[:, 0]) * smoothstep(0.05, 0.2, fz) * smoothstep(0.6, 0.4, fy))
		if "blaze" in C:
			fc = mix(fc, C["pale"], smoothstep(0.15, 0.07, HR[:, 0] - 0.06 * smoothstep(0.4, 0.8, fy)) * smoothstep(0.1, 0.35, fy))
		line = np.interp(fy, (-0.25, -0.05, 0.12, 0.3, 0.45, 0.6, 0.78, 0.92, 1.0), (-0.42, -0.2, -0.085, -0.06, -0.1, -0.175, -0.2, -0.19, -0.19))
		white = smoothstep(line + 0.022, line - 0.022, fz)
		strength = 0.35 if "frost" in C else 0.6 if "cross" in C else 1.0
		fc = mix(fc, C["pale"], strength * white)
		if "frost" in C:
			fc = mix(fc, C["tick"], 0.5 * hairs ** 2 * smoothstep(0.42, 0.1, H[:, 1]) * smoothstep(-0.42, -0.1, H[:, 2]) * smoothstep(0.3, 0.05, H[:, 2]))
		if "cross" in C:
			fc = mix(fc, C["dark"], 0.75 * smoothstep(0.5, 0.72, fy))
		c = self.to_head(self.eyes["R"]["c"] / self.K)
		if self.texel is not None:
			skin = self.texel == Z.BODY
			fc = mix(fc, C["face"] * 0.86, 0.4 * soft(c + (0, 0.02, -0.02), (0.16, 0.16, 0.11), 0.6) * (1 - white))  # a little deeper round the eye
			fc = mix(fc, C["liner"], 0.96 * soft(c, (0.094, 0.1, 0.066), 0.1) * skin)
			for p, q, w in (((-0.045, 0.045, -0.022), (-0.075, 0.1, -0.055), 0.02), ((0.05, 0.02, 0.022), (0.105, -0.05, 0.05), 0.017)):
				p, q = c + p, c + q
				t = np.clip(((H - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
				fc = mix(fc, C["liner"], 0.92 * smoothstep(w, w * 0.4, _len(H - p - t[:, None] * (q - p)) + 0.006 * t) * skin)
		onto = np.where(np.isin(region, ["head", "muzzle", "nose", "ruff"]), 1.0, h * smoothstep(0.2, 0.4, H[:, 1]))
		edge = smoothstep(-0.32, -0.12, fy)  # the back of the ruff melts into the neck
		col = mix(col, fc, onto * edge)
		# Black stockings, higher in front, drawn out in hairs.
		hind = y < 0
		top = np.where(hind, 0.78 + 0.5 * smoothstep(-1.52, -1.3, ry) * smoothstep(1.4, 1.0, rz), 1.02 + 0.22 * smoothstep(0.2, 0.9, N[:, 1]))
		col = mix(col, C["sock"], 0.96 * leg * smoothstep(top + 0.13, top - 0.13, rz + 0.12 * (locks - 0.5)))
		# Ears: black backs, pale hair inside round a darker hollow.
		e = (self.to_head(P) - EAR * np.stack([np.sign(x), 0 * x + 1, 0 * x + 1], 1))
		q = np.empty_like(e)
		for sx in (-1, 1):
			m = np.sign(x) == sx
			q[m] = e[m] @ self.ear_turn(sx)
		wide = np.abs(q[:, 0]) / np.maximum(EAR_R[0] - (EAR_R[0] - EAR_R[1]) * np.clip(q[:, 2], 0, EAR_TOP) / EAR_TOP - 0.4 * np.clip(q[:, 2] - EAR_TOP, 0, 1), 0.02)
		open_ = smoothstep(-0.035, 0.0, q[:, 1]) * smoothstep(1.02, 0.86, wide) * smoothstep(EAR_TOP + 0.05, EAR_TOP, q[:, 2])
		ec = mix(one(C["coat"]), C["ear"], smoothstep(0.02, 0.16, q[:, 2] + 0.08 * (locks - 0.5)))
		ic = mix(one(C["inner"]), C["hollow"], smoothstep(0.95, 0.2, np.hypot(wide, (q[:, 2] - 0.13) / 0.23) + 0.25 * (locks - 0.5)))
		ec = mix(ec, ic, open_)
		ec = mix(ec, C["inner"], 0.75 * smoothstep(-0.02, 0.03, q[:, 1]) * smoothstep(0.7, 0.95, wide) * smoothstep(0.38, 0.26, q[:, 2]) * smoothstep(-0.02, 0.05, q[:, 2]))
		rest = np.min([p.sdf(opened) for p in self.PARTS if p.region in ("head", "ruff", "torso")], 0) / self.K
		ec = mix(ec, C["ear"], smoothstep(EAR_TOP, EAR_TOP + 0.05, q[:, 2]))
		near = smoothstep(0.004, 0.03, rest + 0.02 * (locks - 0.5)) * (ear | (region == "head")) * (q[:, 2] > -0.05) * (np.abs(q[:, 0]) < 0.24) * (np.abs(q[:, 1]) < 0.16) * (H[:, 1] < 0.25)
		col = mix(col, ec, near)
		# Nose and lips.
		nose = soft((0, 0.975, -0.165), (0.079, 0.085, 0.059), 0.08) * np.isin(region, ["nose", "muzzle", "head"])
		col = mix(col, C["nose"], nose)
		col = mix(col, C["nose"] * 0.3, soft((0.045, 1.0, -0.172), (0.021, 0.05, 0.016), 0.4) * nose)
		split = smoothstep(0.012, 0.004, H[:, 0]) * smoothstep(0.86, 0.9, H[:, 1]) * (H[:, 2] < -0.2) * (H[:, 2] > -0.31)
		lip = smoothstep(0.02, 0.007, np.abs(H[:, 2] - lips_z(H))) * smoothstep(self.HINGE[1] + 0.02, self.HINGE[1] + 0.08, H[:, 1])
		lip = lip * smoothstep(0.7, 0.8, H[:, 1])  # further back the line is lost in the fur, until the mouth opens
		col = mix(col, C["lip"], 0.92 * np.maximum(split, lip) * h)
		# Light, and the coat itself: every lock runs from a dark root to a light tip, with finer hairs over it.
		cut = np.zeros(len(P))
		for L, w in ((self.FORE, 0.066), (self.HIND, 0.062)):
			for i in (-1, 0, 1):
				cut = np.maximum(cut, smoothstep(0.012, 0.004, np.abs(ax - L["x"] - i * w)) * smoothstep(L["ground"] + 0.12, L["ground"] + 0.17, y) * smoothstep(L["ground"] + 0.4, L["ground"] + 0.35, y) * (region == "paw") * (z < 0.17))
		col = mix(col, col * 0.45, cut)
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		light = light * (1 + 0.15 * np.clip(self.relief(P * self.K) / (0.05 * self.K), -1.2, 0.8))
		hairy = (1 - nose) * (1 - 0.6 * (region == "paw")) * (1 - 0.4 * ear) * (1 - 0.35 * (h & (H[:, 1] > 0.45)))
		col = col * (1 - 0.26 * hairy * (1 - locks) ** 1.5)[:, None]
		shade = 0.62 * (locks - 0.55) * 0.5 + 0.38 * (hairs - 0.5)
		crease = crease * (1 - 0.8 * h * smoothstep(0.08, 0.04, np.abs(H[:, 2] - lips_z(H))) * (H[:, 1] < 0.8))
		col = col * (light * (1 + 0.62 * shade * hairy) * (1 - (0.4 - 0.25 * ear) * crease))[:, None]
		# The inside of the mouth: dark gums at the lips, a red palate, darker towards the throat.
		inn = self.in_mouth(opened, N) & (self.texel == Z.BODY)
		HO = mirror(self.to_head(opened / self.K))
		mc = mix(one(rgb(58, 22, 26)), rgb(136, 58, 60), smoothstep(0.32, 0.66, H[:, 1]))
		depth = -self.form(closed) / self.K  # in from the skin of the shut mouth
		mc = mix(rgb(30, 21, 23), mc, smoothstep(0.022, 0.045, depth))
		furry = 1 - smoothstep(0.7, 0.8, H[:, 1])  # the back of the lips is white to the edge: the dark only shows once they part
		mc = mix(mc, col, furry * smoothstep(1.5, 1, depth / (0.022 + 0.05 * smoothstep(0.62, 0.54, H[:, 1]))))
		mc = mix(mc, rgb(34, 12, 16), smoothstep(self.HINGE[1] + 0.14, self.HINGE[1] + 0.05, HO[:, 1]))
		col = np.where(inn[:, None], mc, col)
		corner = h * smoothstep(0.59, 0.54, H[:, 1]) * smoothstep(0.42, 0.46, H[:, 1]) * smoothstep(0.09, 0.06, np.abs(H[:, 2] - lips_z(H)))
		col = mix(col, C["pale"] * 0.9 if "frost" not in C else C["face"], strength * corner * (self.texel == Z.BODY))  # white fur closes over the corners
		tone = np.where(H[:, 1] > 0.5, 1.0, 0.75 + 0.5 * np.clip(H[:, 1] - 0.3, 0, 0.5))
		tc = mix(one(rgb(214, 112, 114)), rgb(168, 72, 80), smoothstep(0.02, 0.0, H[:, 0])) * tone[:, None]
		col = np.where((self.texel == TONGUE)[:, None], tc, col)
		return np.where((self.texel == TOOTH)[:, None], rgb(246, 240, 224), col)

	texel = None

	def eye_look(self, variant):
		"""Warm brown, with a dark oval pupil that still shows when the lids close in."""
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=20, slit=0.85, ring=46, ball=rgb(40, 24, 20), lid=0.97, lid_rgb=C["lid"])

	# -- tufts --
	def tuft_sites(self, P, N):
		"""Close on the back, long on the ruff, the bib, the belly, the haunches and above all the brush. None on the face,
		the ears, the stockings and the paws."""
		q = self.closed(P) / self.K
		region = self.regions(P)
		x, y, z = q.T
		H = self.to_head(q)
		on = lambda *r: np.isin(region, r)
		low = smoothstep(2.0, 1.6, z) * on("torso")
		throat = smoothstep(1.2, 1.6, y) * on("torso")
		rear = smoothstep(-1.0, -1.5, y) * on("torso", "leg")
		s = self.along_tail(q)
		length = 0.23 + 0.06 * low + 0.09 * throat + 0.05 * rear
		length = np.where(on("leg"), 0.13 + 0.12 * smoothstep(1.2, 1.7, z), length)
		length = np.where(on("ruff"), 0.27, length)
		length = np.where(on("tail"), 0.26 + 0.14 * smoothstep(0.1, 0.4, s) - 0.17 * smoothstep(0.84, 0.98, s), length)
		chance = np.select([on("torso"), on("ruff"), on("tail"), on("leg")], [0.55, 1.0, 1.0, 0.45], 0.0)
		chance = np.maximum(chance, np.maximum(0.85 * low, throat))
		chance *= np.where(on("leg"), smoothstep(1.0, 1.35, z), 1)
		back = on("head") & (H[:, 1] < 0.1)
		length = np.where(back, 0.17, length)
		chance = np.where(back, 0.8, chance)
		chance = np.where((H[:, 1] > 0.14) & on("head", "ruff", "muzzle", "nose") | (self.jaw_w(P) > 0), 0, chance)
		chance = np.where(self.solid_gap(P, N) < 0.02, 0, chance)  # not down in a fold
		# Cheek fur: fluffy at the sides of the face, and a fringe on the upper lip that hangs over the back of the mouth.
		ax, over = np.abs(H[:, 0]), H[:, 2] - lips_z(H)
		cheek = on("head", "ruff", "muzzle") & (H[:, 1] > 0.1) & (H[:, 1] < 0.36) & (ax > 0.3) & (H[:, 2] < 0.06)
		chance, length = np.where(cheek, 0.9, chance), np.where(cheek, 0.2, length)
		fringe = on("head", "ruff", "muzzle") & (H[:, 1] > 0.3) & (H[:, 1] < 0.72) & (over > 0.03) & (over < 0.1) & (self.jaw_w(P) <= 0)
		chance, length = np.where(fringe, 1, chance), np.where(fringe, 0.16, length)
		lie = self.flow(q, region)
		lie[fringe] = np.stack([0.2 * np.sign(x), np.full(len(q), -0.85), np.full(len(q), -0.4)], 1)[fringe]
		chance = np.where(self.in_mouth(P, N, -1), 0, chance)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		chance = np.where(bald < 0.07 * self.K, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 3.2 * e["r"], 0, chance)
		return chance, length * self.K, lie

	def solid_gap(self, P, N):
		return self.sdf(P + N * 0.05)

	def make_material(self, path):
		me, self.root_at = grow(self.ob.data, self.kind == Z.BODY, self.TUFTS, self.tuft_sites, width=0.29, lift=0.15, gap=0.3, stray=0.13, soft=0.85, blade=True)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return Z.Animal.make_material(self, path)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		q = lambda *keys: spline(f, keys)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)

		def jaw(deg):
			b["Jaw"] = (Rx(-deg), None)
		if clip == "Idle":
			# Alert: looks one way, then the other with a tilt of the head; the ears turn on their own, the brush sways.
			br = s(3)
			look = spline(f, [(0, 0), (11, 17), (27, 18), (40, -14), (60, -13)], 72)
			late = spline(f, [(0, 0), (14, 13), (30, 14), (43, -11), (63, -9)], 72)
			tilt = spline(f, [(0, 0), (38, 0), (46, 1), (58, 1), (66, 0)], 72)
			self.trunk(b, pelvis=0, waist=0.3 * br, chest=0.5 * br, neck=1.2 * br - 2 * tilt, head=1.0 * br - 3 * tilt, at=(0, 0.01 * br), yaw=(0, 0, 0, 0.6 * late, 0.8 * look), roll=(0, 0, 0, 0, -0.15 * late + 11 * tilt))
			ears(Rz(20 * pulse(t, 0.3, 0.05)) @ Rx(9 * pulse(t, 0.3, 0.05)), Rz(-20 * pulse(t, 0.68, 0.05)) @ Rx(9 * pulse(t, 0.68, 0.05)))
			tail(Rz(4 * s(1)), Rz(6 * s(1, -0.1) + 3.5), Rz(8 * s(1, -0.2) + 7.6), Rz(10 * s(1, -0.3) + 9.5) @ Rx(-3 * s(1)))
			# (those turns are 0 at both ends of the loop, where Startle starts)
		elif clip == "Walk":
			# A trot: diagonal legs together, two light bounces a stride, the back and the head level.
			bob = lambda at: c(at, 2)
			lift = 0.02 + 0.03 * bob(0.02)
			sway = c(0.26)
			self.trunk(b, pelvis=0.8 * bob(0.1), waist=0, chest=-0.8 * bob(0.05), head=-3 + 1.2 * bob(0.2), head_z=-0.16 + 0.022 * bob(0.06), at=(0, lift), x=-0.015 * sway,
				yaw=(-2.5 * c(0.0), 2.6 * c(0.0), 2.0 * c(0.0), -2.1 * c(0.0), 0), roll=(1.6 * sway, -1.6 * sway, -1.4 * sway, 1.4 * sway, 0))
			ears(Rx(2 + 3 * c(0.12, 2)))
			tail(Rz(3.5 * c(0.5)) @ Rx(-9 + 1.5 * c(0.15, 2)), Rz(5 * c(0.6)) @ Rx(-5 + 1.5 * c(0.25, 2)), Rz(6 * c(0.72)) @ Rx(-2 + 2 * c(0.35, 2)), Rz(8 * c(0.84)) @ Rx(2 * c(0.45, 2)))
		elif clip in ("Run", "Flee"):
			# Hind pair, then fore pair, and a spring into the air after each; the back arches and stretches.
			fast = clip == "Flee"
			A = 1.05 if fast else 0.9
			tuck = c(0.93)  # 1 with the feet gathered, -1 stretched out
			spring = 0.075 * c(0.32, 2)  # up between the pairs of beats
			hips = 0.03 + spring + 0.05 * A * c(0.45)
			fore = -0.04 + spring + 0.05 * A * c(0.1)
			pelvis, chest = A * (2 + 12 * tuck), A * (-1 - 8 * c(0.9))
			up = lambda P, Q, deg: math.sin(math.radians(deg)) * (Q[0] - P[0]) + math.cos(math.radians(deg)) * (Q[1] - P[1])
			waist = math.degrees(math.asin((self.NAPE[1] + fore - self.HIPS[1] - hips - up(self.HIPS, self.WAIST, pelvis) - up(self.RIBS, self.NAPE, chest)) / (self.RIBS[0] - self.WAIST[0])))
			middle = self.HIPS[1] + hips + up(self.HIPS, self.WAIST, pelvis) + up(self.WAIST, self.RIBS, waist) / 2 - (self.WAIST[1] + self.RIBS[1]) / 2
			self.trunk(b, pelvis=pelvis, waist=waist, chest=chest, head=(-5 if fast else -3) + 2.5 * c(0.3), head_z=(-0.34 if fast else -0.2) + 0.5 * spring + 0.03 * c(0.06), at=(0, middle), roll=(1.2 * s(1), 0, -1.2 * s(1), 0, 0))
			ears(Rx(50 + 5 * s(1)) if fast else Rx(12 + 8 * c(0.4)))
			jaw(10 + 4 * c(0.6) if fast else 4 + 3 * c(0.6))
			lead = (-30, -9, -5, 3) if fast else (-22, -9, -5, 0)
			tail(Rx(lead[0] - 7 * c(0.05)), Rx(lead[1] - 7 * c(0.17)), Rx(lead[2] - 8 * c(0.29)), Rx(lead[3] - 10 * c(0.41)))
		elif clip == "Graze":
			# Nose along the ground, side to side; then it stops, lifts its head to listen, and dips on the mouse.
			down = q((0, 1), (50, 1), (59, 0.45), (68, 0.4), (72, 0.5), (76, 1.08), (80, 0.97), (86, 1.03), (92, 1), (96, 1))
			sn = q((0, 1), (48, 1), (56, 0), (86, 0), (94, 1), (96, 1))
			listen = q((0, 0), (52, 0), (59, 1), (70, 1), (75, 0), (96, 0))
			wig = math.sin(TAU * f / 6) * sn
			tilt = q((0, 0), (57, 0), (63, 1), (69, -0.3), (73, 0), (96, 0))
			nib = q((0, 0), (77, 0), (80, 1), (90, 1), (94, 0), (96, 0)) * (0.5 - 0.5 * math.cos(TAU * f / 4))
			self.trunk(b, pelvis=-6, waist=-9 - 3 * down, chest=-20 * down - 3, neck=-94 * down + 4 + 1.2 * wig, head=-62 * down + 6 + 2 * wig - 3 * listen, at=(-0.03, -0.17 - 0.24 * down),
				yaw=(0, 0, 0, 11 * s(2) * sn * smoothstep(0.62, 0.4, t), 9 * s(2, -0.06) * sn * smoothstep(0.62, 0.4, t) + 4 * math.sin(TAU * f / 5) * (nib > 0.02)), roll=(0, 0, 0, 0, 14 * tilt))
			jaw(1.5 * sn + 8 * nib + 5 * q((0, 0), (71, 0), (75, 1), (78, 0), (96, 0)))
			ears(Rx(4 * sn - 10 * listen) @ Rz(12 * pulse(t, 0.25, 0.04)), Rx(4 * sn - 10 * listen) @ Rz(-12 * pulse(t, 0.42, 0.04)))
			tail(Rz(4 * s(1)) @ Rx(-4 - 6 * listen), Rz(6 * s(1, -0.1)) @ Rx(-3 * listen), Rz(8 * s(1, -0.2)), Rz(10 * s(1, -0.3)))
		elif clip == "Startle":
			# Flinches, springs straight up off all fours with its back arched, lands low and looks round.
			up = q((0, 0), (4, -0.3), (6, -0.28), (8, 0.08), (12, 1.0), (14, 1.02), (18, 0.05), (20, -0.32), (24, -0.24), (30, -0.12), (36, 0))
			back = q((0, 0), (4, -0.06), (8, -0.08), (18, -0.22), (24, -0.22), (30, -0.14), (36, 0))
			air = q((0, 0), (7, 0), (12, 1), (15, 1), (19, 0), (36, 0))
			gape = q((0, 0), (8, 0), (12, 1), (15, 0.4), (21, 1), (27, 0.8), (32, 0), (36, 0))
			self.trunk(b, pelvis=q((0, 0), (5, -3), (9, 8), (13, 20), (19, 4), (28, 2), (36, 0)), waist=q((0, 0), (8, 0), (13, -2), (19, -2), (28, -2), (36, 0)),
				chest=q((0, 0), (5, 3), (9, 4), (13, -22), (19, -8), (28, -5), (36, 0)), neck=q((0, 0), (4, 10), (9, 12), (14, -14), (20, -18), (28, -10), (36, 0)),
				head=q((0, 0), (4, 6), (10, 2), (14, -16), (20, 3), (28, 2), (36, 0)), at=(back, up), yaw=(0, 0, 0, q((0, 0), (20, 0), (25, 12), (30, 8), (36, 0)), q((0, 0), (20, 0), (24, 16), (30, 8), (36, 0))))
			jaw(16 * gape)
			ears(Rx(q((0, 0), (3, 14), (8, 42), (24, 40), (31, 6), (36, 0))))
			puff = q((0, 0), (5, -4), (12, 30), (18, 26), (22, 12), (30, 6), (36, 0))
			tail(Rx(-1.0 * puff), Rx(-0.5 * puff), Rx(-0.1 * puff) @ Rz(6 * air), Rx(0.3 * puff))
		elif clip == "Struggle":
			# Braced back on its haunches, twisting, snapping, the forefeet paddling.
			pull = 0.5 + 0.5 * s(2, 0.05)
			tw = 8 * s(1)
			self.trunk(b, pelvis=11 + 6 * pull, waist=17 + 8 * pull, chest=22 + 10 * pull, neck=2 + 14 * pull, head=2 + 10 * s(2, -0.07), at=(-0.3 - 0.12 * pull, 0.06 + 0.12 * pull),
				yaw=(0.6 * tw, -tw, -0.9 * tw, 15 * s(1, 0.35), 15 * s(1, 0.25)), roll=(0, 4 * s(1, 0.1), 7 * s(1, 0.15), 0, -12 * s(1, 0.25)))
			jaw(13 + 7 * s(2, 0.1))
			ears(Rx(46 + 6 * s(2)))
			tail(Rz(9 * s(2)) @ Rx(-20 - 6 * pull), Rz(12 * s(2, -0.12)) @ Rx(-6), Rz(14 * s(2, -0.24)), Rz(16 * s(2, -0.36)))
		elif clip == "Exhausted":
			br = s(6) + 0.15 * s(12)
			sway = s(1)
			self.trunk(b, pelvis=-1, waist=-3 + 0.7 * br, chest=-6 + 1.4 * br, neck=-46 + 2.5 * s(6, -0.1), head=-16 + 2.5 * s(6, -0.18), at=(0, -0.13 + 0.018 * br), x=0.025 * sway,
				yaw=(0, 0, 0, 4 * s(1, -0.07), 3 * s(1, -0.16)), roll=(1.6 * sway, 0, -1.2 * sway, 0, 3 * sway))
			jaw(13 + 4 * s(6, -0.1))
			ears(Rx(22 + 3 * br) @ Ry(-13), Rx(22 + 3 * br) @ Ry(13))
			tail(Rx(7 + 1.2 * sway), Rx(3) @ Rz(2 * sway), Rz(4 * sway) @ Rx(-3), Rz(6 * s(1, -0.1)) @ Rx(-6))
		return b

	def foot(self, clip, t, f, key):
		front, side = key[0] == "F", -1 if key[1] == "L" else 1
		q = lambda *keys: spline(f, keys)
		if clip == "Graze":
			return dict(at=(side * 0.06, 0.2 if front else -0.03, 0), shank=0 if front else 8, slide=0.1)
		if clip == "Exhausted":
			return dict(at=(side * 0.06, 0.05 if front else -0.03, 0), shank=0 if front else 4, slide=0.05)
		if clip == "Startle":
			h = self.STAND["feet"][key]
			a = dict(BL=26, FR=28, BR=30, FL=32)[key]  # it steps back into its stand one foot after the other
			step = ((16.5, 0), (a, 0), (a + 2, 0.1), (a + 4, 0), (36, 0))
			spread, slip = (0.1, -0.02) if front else (0.07, -0.3)
			at = (side * q((0, 0), (8, 0), (17, spread), (a, spread), (a + 4, 0), (36, 0)), q((0, h), (8, h), (12, -0.02 if front else -0.08), (17, slip), (a, slip), (a + 4, h), (36, h)),
				max(0.0, q((0, 0), (7.5, 0), (12, 0.92), (14, 0.88), (16, 0.36), (17.5, 0), *step[1:])))
			pitch = q((0, 0), (6, 0), (8, -24), (12, -50), (15, -18), (17, 0), (a, 0), (a + 2, -18), (a + 4, 0), (36, 0))
			if front:
				return dict(at=at, pitch=pitch, slide=q((0, 0), (4, 0.08), (11, 0), (19, 0.1), (28, 0.05), (36, 0)))
			return dict(at=at, pitch=pitch, shank=q((0, 0), (4, 9), (8, -22), (12, -4), (17, 12), (20, 10), (28, 4), (36, 0)))
		if clip == "Struggle":
			if front:
				w = 0.5 + 0.5 * math.sin(TAU * (t + (0.1 if key == "FL" else 0.6)))
				w = w * w * (3 - 2 * w)
				return dict(hang=1.0, off=(-side * 0.08 * w, 0.05 + 0.55 * w, 0.25 + 0.5 * w), pitch=-50 + 60 * w, slide=0.03)
			return dict(at=(side * 0.07, -0.05, 0), shank=12)
		return super().foot(clip, t, f, key)

	# -- pictures --
	def load(self, path, loc, yaw):
		"""Shown as in the game, where the back of a face isn't drawn."""
		before = set(bpy.data.materials)
		out = super().load(path, loc, yaw)
		for m in set(bpy.data.materials) - before:
			fur_locks.cull(m)
		return out

	ACTION = (("Startle", (5, 9, 13, 17, 23), "side"), ("Flee", (0, 2, 5, 7, 9), "side"), ("Struggle", (3, 8, 13, 18, 23), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def sheet(self, shots, w, h, cols, out, poser):
		def pose(clip, f):
			if clip == "Squint":  # it keys only the lids: put the rest of the body back first
				poser("Idle", 0)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, pose)


if __name__ == "__main__":
	Z.main(RedFox)
