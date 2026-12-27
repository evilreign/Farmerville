"""Farmerville Andrewsarchus generator (Blender 5.x, run as a Python module).

    python assets/blender/andrewsarchus.py --preview     # options in gem_common.py and zone6_common.py

One mesh, rig and set of clips; four coats: Brown (dark back, tan flanks with a few broad soft bands), Grey, Rust, Pale.
Andrewsarchus mongoliensis is known from one skull, 83 cm long; today it stands near the entelodonts, hippos and whales.
So: a robust hoofed predator, neither a wolf nor a bear nor a hyena.

An adult, 5.9 studs over the shoulders. The head is massive and deep, like an entelodont's: as shares of its own length
(0.68 of the shoulder height) 0.6 deep and 0.58 wide at the cheeks, which run into a thick neck without a ledge; the
muzzle is long and heavy and tapers evenly to a blunt round nose. The eyes are small and lie under a brow, a third of the
way from the crown to the nose; the ears stand up on the back corners.

The mouth is a real slit with a palate, a tongue and teeth in both jaws, drawn by hand (TEETH_UP, TEETH_LOW): incisors
and canines in front, pointed premolars, broad molars behind. It rises a little and ends well before the eye, two fifths
of the way to the nose. The upper canine passes outside the lower jaw and only its tip shows when the lips are shut.

The legs and gaits stand on cat_legs.py (a knee and a hock behind), with feet of four toes in small blunt hooves. The
coat is painted hair by hair with real tufts on it (fur_tufts.py), and a dark mane of bristly locks from the crown back.

Clips (24 fps): Idle 72 (scenting), Walk 34, Run 17 (a rolling canter), Graze 96 (sniffing, then tearing), Startle 36
(recoil, hop, roar, snap), Flee 14, Struggle 28 (dug in, wrenching its head about), Exhausted 72, Squint 48. Ground
speeds in studs per second: Walk 4.3, Run 17.4, Flee 25.5.
"""

from __future__ import annotations

import copy
import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from PIL import Image
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import fur_tufts  # noqa: E402
import skin_detail as S  # noqa: E402
import zone6_common as Z  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, seg_t, smin, smoothstep, spline, unit)

# Lengths are in design units, K studs each: the skin over the shoulder is 2.95 high.
NECK_A, NECK_B = np.array((0, 1.12, 2.46)), np.array((0, 1.84, 2.58))
# The trunk: y -> half width, top, bottom.
TRUNK = [
	(-2.02, 0.14, 2.36, 2.02), (-1.82, 0.33, 2.58, 1.78), (-1.45, 0.45, 2.71, 1.6), (-0.95, 0.485, 2.76, 1.49), (-0.45, 0.53, 2.8, 1.38),
	(0.05, 0.575, 2.88, 1.28), (0.5, 0.58, 2.98, 1.24), (0.9, 0.54, 3.04, 1.28), (1.25, 0.48, 3.02, 1.42), (1.55, 0.4, 2.9, 1.62), (1.78, 0.2, 2.7, 1.9)]
TAIL = [(-1.88, 2.5), (-2.14, 2.36), (-2.3, 2.02), (-2.38, 1.62), (-2.46, 1.24), (-2.53, 0.92)]
TAIL_S = (0.0, 0.25, 0.5, 0.75, 1.0)
# The head has its own axes: y from the back of the skull (0) to the nose (1.87), z from the line of the lips.
HEAD_AT, HEAD_PITCH, HEAD_S = np.array((0, 1.62, 2.5)), rot_x(-12), 1.08
SKULL = [  # y -> half width, top, bottom
	(-0.08, 0.3, 0.5, -0.05), (0.08, 0.4, 0.61, -0.14), (0.3, 0.44, 0.655, -0.16), (0.55, 0.42, 0.635, -0.16), (0.8, 0.365, 0.575, -0.18), (1.05, 0.332, 0.51, -0.2),
	(1.3, 0.286, 0.455, -0.2), (1.5, 0.266, 0.42, -0.18), (1.66, 0.246, 0.388, -0.15), (1.78, 0.212, 0.345, -0.1), (1.86, 0.165, 0.29, -0.03), (1.905, 0.1, 0.22, 0.05)]
JAW = [
	(0.1, 0.26, 0.1, -0.36), (0.3, 0.4, 0.1, -0.5), (0.6, 0.39, 0.1, -0.5), (0.86, 0.32, 0.2, -0.46), (1.1, 0.268, 0.3, -0.41), (1.32, 0.247, 0.3, -0.375),
	(1.5, 0.246, 0.27, -0.35), (1.62, 0.238, 0.25, -0.32), (1.72, 0.208, 0.22, -0.265), (1.79, 0.15, 0.19, -0.18), (1.82, 0.08, 0.15, -0.11)]
HINGE = np.array((0, 0.34, 0.03))  # of the jaw
CORNER = 1.12  # of the mouth
GAPE = 13  # degrees the mouth is modelled open; skin() folds it shut
EAR, EAR_S, EAR_H = np.array((0.36, 0.07, 0.7)), 1.15, 0.24  # EAR_H: half its height
TOOTH_UP, TOOTH_LOW, EARS, HOOF = 4, 5, 6, 7  # vertex kinds besides those of the pipeline

# root, tip, radius along the jaw, radius across; for the right side, lips closed.
TEETH_UP = [((0.252, 1.5, 0.06), (0.268, 1.49, -0.15), 0.05, 0.038)]  # the canine, outside the lower jaw and behind its canine
TEETH_UP += [((x, y, 0.07), (x * 1.02, y + 0.012, z), r, r) for x, y, z, r in ((0.045, 1.705, -0.08, 0.032), (0.128, 1.675, -0.1, 0.038), (0.182, 1.6, -0.085, 0.03))]  # a half circle in front of it
TEETH_UP += [((x, y, 0.1), (x, y, z), r, r * k) for x, y, z, r, k in ((0.176, 1.4, -0.085, 0.046, 0.62), (0.18, 1.305, -0.09, 0.048, 0.65), (0.186, 1.222, -0.05, 0.043, 0.95), (0.192, 1.152, -0.04, 0.036, 1.1))]
TEETH_LOW = [((0.146, 1.53, -0.08), (0.152, 1.58, 0.12), 0.04, 0.034)]
TEETH_LOW += [((x, y, -0.09), (x, y + 0.02, z), r, r) for x, y, z, r in ((0.034, 1.635, 0.055, 0.03), (0.094, 1.608, 0.055, 0.03))]
TEETH_LOW += [((x, y, -0.1), (x, y, z), r, r * k) for x, y, z, r, k in ((0.118, 1.445, 0.09, 0.042, 0.7), (0.12, 1.352, 0.09, 0.046, 0.7), (0.124, 1.262, 0.06, 0.044, 0.9), (0.13, 1.18, 0.05, 0.04, 1.0))]


def loft(table, n=2.3):
	"""A body with cross-sections blended along y, a little squarer than ellipses."""
	T = np.array(table)
	M = np.gradient(T[:, 1:], T[:, 0], axis=0)

	def f(P):
		y = np.clip(P[:, 1], T[0, 0], T[-1, 0])
		i = np.clip(np.searchsorted(T[:, 0], y) - 1, 0, len(T) - 2)
		h = (T[i + 1, 0] - T[i, 0])[:, None]
		u = (y[:, None] - T[i, 0][:, None]) / h
		w, top, low = ((2 * u**3 - 3 * u**2 + 1) * T[i, 1:] + (u**3 - 2 * u**2 + u) * M[i] * h + (3 * u**2 - 2 * u**3) * T[i + 1, 1:] + (u**3 - u**2) * M[i + 1] * h).T
		r, z = (top - low) / 2, P[:, 2] - (top + low) / 2
		q = ((np.abs(P[:, 0]) / w) ** n + (np.abs(z) / r) ** n) ** (1 / n)
		d = (q - 1) * np.minimum(w, r)
		return np.where(P[:, 1] == y, d, np.hypot(np.maximum(d, 0), P[:, 1] - y))
	return f


def to_head(P):
	return (P - HEAD_AT) @ HEAD_PITCH / HEAD_S


def from_head(p):
	return HEAD_AT + np.asarray(p, float) @ HEAD_PITCH.T * HEAD_S


def lip_z(q):
	"""Height of the closed lips: it rises a little to the corner, and the upper lip hangs down over the canine."""
	return -0.08 * smoothstep(0.1, 0.25, np.abs(q[:, 0])) * np.exp(-((q[:, 1] - 1.5) / 0.17) ** 2) + 0.07 * smoothstep(1.4, 1.0, q[:, 1])


def cavity(q):
	"""1 inside the mouth, 0 at the lips and the gums."""
	hw = np.interp(q[:, 1], [t[0] for t in JAW], [t[1] for t in JAW]) - 0.043
	inset = np.minimum(np.minimum(hw - np.abs(q[:, 0]), 1.73 - q[:, 1]), q[:, 1] - CORNER - 0.015)
	return smoothstep(0.0, 0.035, inset)


def tongue(q):
	return smoothstep(0.115, 0.075, np.abs(q[:, 0])) * smoothstep(1.58, 1.5, q[:, 1])


def torso_w(P):
	y = P[:, 1]
	wh, wc = smoothstep(-0.05, -1.05, y), smoothstep(-0.05, 0.85, y)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc, wh = smoothstep(0.6, -0.1, t), 0.75 * smoothstep(0.55, 1.0, t)
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


SHAPE = dict(cat_legs.LION,
	x=0.375,
	front=dict(blade=(0.72, 2.74), top=(1.1, 2.12), joint=(0.74, 1.55), foot=(0.86, 0.5), ground=0.98),
	back=dict(top=(-1.36, 2.3), knee=(-1.07, 1.53), joint=(-1.6, 0.84), foot=(-1.5, 0.24), ground=-1.41),
	haunch=(0.25, 0.56, 0.58), haunch_x=0.3, thigh=(0.38, 0.235), ham=(0.29, 0.15), calf=(0.2, 0.105), shin=(0.165, 0.112),
	heel=(0.088, 0.06), cannon=(0.112, 0.118),
	blade=(0.14, 0.36, 0.32), shoulder=(0.225, 0.4, 0.62), shoulder_x=0.375, triceps=(0.18, 0.34, 0.4), arm=(0.265, 0.2), elbow=0.13,
	forearm=(0.235, 0.26, 0.43), bone=(0.195, 0.155), wrist=(0.16, 0.165, 0.17))


def style():
	"""The lion's gaits, made heavier: a longer, slower walk, a rolling canter and a powerful gallop."""
	G = copy.deepcopy(cat_legs.LION_GAITS)
	W, R, F = G["Walk"], G["Run"], G["Flee"]
	W.update(frames=34, exc=2.1)
	R.update(frames=17, duty=0.34, exc=2.2)
	F.update(frames=14, duty=0.3, exc=2.35)
	for g, lift, fold in ((R, 0.22, 0.8), (F, 0.26, 0.8)):  # the legs stay long: only the swinging one folds, and not much
		g["back"].update(lift=lift, centre=-0.3)  # they work behind the hip and reach far back at the push-off
		for leg in ("front", "back"):
			g[leg]["paw"] = [(x, a * fold if x > 1 else a) for x, a in g[leg]["paw"]]
	W["body"].update(neck=-13, head=10, roll=3, yaw=4)
	R["body"].update(neck=-8, head=5, roll=3.5, pelvis=(1, (1, 6.5, 0.94)))
	F["body"].update(neck=-10, head=8, pelvis=(1, (1, 8.5, 0.94)), tuck=(0.03, (1, 0.09, 0.94)))
	return G


class Andrewsarchus(cat_legs.CatLegs, GemAnimal):
	SPECIES = "Andrewsarchus"
	VARIANTS = ["Brown", "Grey", "Rust", "Pale"]
	K = 1.9
	VOXEL = 0.045
	TRIS = 4130
	TUFTS, MANE_LOCKS = 925, 225
	MAX_TRIS = 9000  # with the fur
	TEX_RES = 1024
	MAX_KB = 3072
	SIZE = ((1.9, 3.0), (11.0, 12.7), (5.6, 6.8))  # the height is to the tips of the ears
	CAT, GAIT = SHAPE, style()
	CLIPS = cat_legs.clips(GAIT, {"Idle": 72, "Graze": 96, "Startle": 36, "Struggle": 28, "Exhausted": 72})
	GAITS0 = cat_legs.gaits(GAIT)
	IRIS = 34
	LID = dict(open=36, low=-36, close=43, low_close=14, angry=12)
	LID_KIT = dict(angry=12, cover=0.44, rise=0.3)
	SQUINT_COVER = (0.35, 0.72)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.26 * k, -0.18 * k, 0.2 * k, 0.42 * k
		self.LO, self.HI = (-1.0 * k, -2.95 * k, -0.06), (1.0 * k, 3.95 * k, 3.45 * k)
		self.SNOUT_Y, self.SNOUT_MAX = from_head((0, 1.7, 0))[1] * k, 0.4 * k
		self.EYE = dict(r=0.066 * k, sink=0.62, origin=tuple(k * from_head((0.12, 0.63, 0.3))), aim=(0.93, 0.36, 0.06), gaze=(0.9, 0.44, 0.03))
		self.NECK = dict(at=(0, 1.42 * k, 2.5 * k), axis=(0, 0.97, 0.22), reach=1.5 * k)
		self.HEAD_LOOK = (0, 0.2 * k, -0.12 * k, 2.35 * k)
		if voxel_scale > 1:
			self.TEX_RES = 512  # a quick look
		super().__init__(voxel_scale)

	def make_eye(self, sx):
		"""The lids slant down a little towards the nose."""
		e = super().make_eye(sx)
		a = sx * math.radians(9)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 22)
		pts = np.array([[0] + [spline(v, [(i, p[a]) for i, p in enumerate(TAIL)]) for a in (0, 1)] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		L /= L[-1]
		return pts, 0.15 - 0.075 * L ** 0.8, L

	def bones(self):
		pts, _, L = self.tail()
		at = lambda s: tuple(np.interp(s, L, pts[:, i]) for i in range(3))
		h = lambda *p: tuple(from_head(p))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.34, 2.42), (0, -0.45, 2.45), "Root"),
			"Spine": ((0, -0.45, 2.45), (0, 0.42, 2.46), "Hips"),
			"Chest": ((0, 0.42, 2.46), tuple(NECK_A), "Spine"),
			"Neck": (tuple(NECK_A), tuple(NECK_B), "Chest"),
			"Head": (tuple(NECK_B), h(0, 1.5, 0.1), "Neck"),
			"Jaw": (h(*HINGE), h(0, 1.6, -0.15), "Head"),
		}
		for s, sx in SIDES.items():
			up = self.ear_turn(sx) @ np.array((0, 0, 0.22))
			c = EAR * (sx, 1, 1)
			B["Ear" + s] = (h(*(c - 0.75 * up)), h(*(c + up)), "Head")
		B.update(self.leg_bones())
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return {n: (tuple(v * self.K for v in a), tuple(v * self.K for v in b), p) for n, (a, b, p) in B.items()}

	def leg_w(self, key):
		"""The flank's skin in front of the thigh stays with the hips, or it folds over itself when the leg swings forward."""
		base = super().leg_w(key)
		if key[0] == "F":  # and so does the skin between the shoulder and the throat, with the chest
			def g(P):
				w = base(P)
				stay = 0.75 * smoothstep(1.2, 1.5, P[:, 1]) * smoothstep(1.6, 1.95, P[:, 2])
				w = {b: v if b == "Chest" else v * (1 - stay) for b, v in w.items()}
				w["Chest"] = 1 - sum(v for b, v in w.items() if b != "Chest")
				return w
			return g

		def f(P):
			w = base(P)
			stay = 0.65 * smoothstep(-1.1, -0.65, P[:, 1]) * smoothstep(1.65, 2.05, P[:, 2])
			w = {b: v if b == "Hips" else v * (1 - stay) for b, v in w.items()}
			w["Hips"] = 1 - sum(v for b, v in w.items() if b != "Hips")
			return w
		return f

	def leg_parts(self, add):
		"""The big cats' muscles on longer, leaner bones, and instead of paws broad feet of four toes with small blunt hooves."""
		def muscle(name, sdf, k, *a):
			if not name.startswith(("paw", "toe", "pastern")):
				add(name, sdf, 0.24 if name in ("haunchL", "haunchR", "shoulderL", "shoulderR") else k, *a)
		super().leg_parts(muscle)
		C = self.CAT

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		for s, sx in SIDES.items():
			x = sx * C["x"]
			for fb, L, big in (("F", C["front"], 1.0), ("B", C["back"], 0.92)):
				w, g, (jy, jz) = self.leg_w(fb + s), L["ground"], L["foot"]
				add("meta" + fb + s, cone((x, jy, jz), (x, g - 0.07, 0.17), 0.135 * big if fb == "F" else 0.115, 0.145 * big), 0.05, w, "leg")
				add("pad" + fb + s, ell((x, g - 0.02, 0.11), (0.215 * big, 0.19 * big, 0.13)), 0.05, w, "foot")
				for i, a, b in self.toes(sx, L["ground"], big):
					add(f"toe{fb}{s}{i}", cone(a, b, 0.074 * big, 0.06 * big), 0.025, w, "foot")

	def toes(self, sx, g, big):
		"""(number, root, tip) of the four toes of a foot, the outer two shorter and set back."""
		x = sx * self.CAT["x"]
		for i in (-1.5, -0.5, 0.5, 1.5):
			out, back = i * 0.122 * big, 0.085 * (abs(i) > 1)
			yield i, np.array((x + 0.8 * out, g - 0.03, 0.18)), np.array((x + 1.1 * out, g + 0.165 * big - back, 0.155))

	def hooves(self):
		"""The hooves: small blunt caps under the tips of the toes, sloping forwards to a flat sole. [(verts, faces)], design units."""
		out = []
		line = ((-0.95, -0.06), (-1, 0.02), (-0.68, 0.078), (0, 0.1), (0.68, 0.078), (1, 0.02), (0.95, -0.06))
		for sx in (-1, 1):
			for L, big in ((self.CAT["front"], 1.0), (self.CAT["back"], 0.92)):
				for i, _, b in self.toes(sx, L["ground"], big):
					turn = rot_z(-i * 7)
					ring = lambda w, long, z, dy: [np.array((b[0], b[1] + dy * big, z)) + turn @ (np.array((u * w, v * long, 0)) * big) for u, v in line]
					top, low = ring(0.053, 0.74, 0.15 * big, 0.002), ring(0.068, 1.12, 0.0, 0.022)
					n = len(line)
					F = [f for j in range(n) for i in ((j + 1) % n,) for f in ((n + j, i, j), (n + j, n + i, i))] + [(0, j, j + 1) for j in range(1, n - 1)] + [(2 * n, 2 * n + j + 1, 2 * n + j) for j in range(1, n - 1)]
					V = np.array(top + low + low)
					A, B, C = V[list(F[4])]
					if np.cross(B - A, C - A)[1] < 0:
						F = [f[::-1] for f in F]
					out.append((V, F))
		return out

	def parts(self):
		K, out = self.K, []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def head(name, sdf, k, region="head"):
			add(name, lambda P: sdf(to_head(P)) * HEAD_S, k, const_w(Head=1), region)
		add("trunk", loft(TRUNK, 2.25), 0, torso_w, "torso")
		add("hump", ell((0, 0.8, 2.84), (0.26, 0.7, 0.32), rot_x(-3)), 0.2, torso_w, "torso")
		add("neck", cone(NECK_A + (0, -0.1, 0.03), NECK_B + (0, -0.02, 0.06), 0.6, 0.55), 0.3, neck_w, "torso")
		add("throat", cone((0, 1.2, 2.06), (0, 1.9, 2.2), 0.44, 0.4), 0.22, neck_w, "torso")
		# The head: massive and deep. A high broad crown, full temples and jaw muscles that run into the neck without a
		# ledge, and a long heavy muzzle that tapers evenly to a blunt round nose.
		head("skull", loft(SKULL, 2.15), 0.14)
		for s, sx in SIDES.items():
			m = lambda *p: (sx * p[0], *p[1:])
			head("temple" + s, ell(m(0.24, 0.2, 0.36), (0.22, 0.34, 0.26)), 0.14)
			head("cheek" + s, cone(m(0.28, 0.82, 0.08), m(0.4, 0.34, 0.06), 0.1, 0.15), 0.18)
			head("masseter" + s, ell(m(0.33, 0.36, -0.14), (0.215, 0.36, 0.36), rot_x(12)), 0.18)
			head("brow" + s, cone(m(0.27, 1.0, 0.36), m(0.405, 0.5, 0.435), 0.03, 0.08), 0.09)
			head("under" + s, cone(m(0.36, 0.78, 0.175), m(0.44, 0.48, 0.17), 0.04, 0.07), 0.08)
			head("canine" + s, ell(m(0.225, 1.48, 0.02), (0.06, 0.24, 0.16)), 0.14, "muzzle")
			head("wing" + s, ell(m(0.11, 1.78, 0.24), (0.095, 0.11, 0.08), rot_x(-12)), 0.08, "nose")
		jaw = loft(JAW, 2.1)
		add("jaw", lambda P: jaw(to_head(P)) * HEAD_S, 0.1, const_w(Head=1), "jaw")
		pts, rad, L = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = L[seg] + (L[np.minimum(seg + 1, len(L) - 1)] - L[seg]) * t
			c = [smoothstep(b - 0.08, b + 0.08, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.12, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		for i, (n, dx, dy, dz) in enumerate(((13, 0.03, -0.12, -0.2), (15, -0.04, 0.05, -0.24), (17, 0.05, -0.1, -0.24), (19, -0.03, 0.03, -0.26), (21, 0.02, -0.06, -0.26))):  # wisps: the core of the tuft
			add(f"wisp{i}", cone(pts[n], pts[n] + (dx, dy, dz), 0.075, 0.012), 0.04, tail_w, "tail")
		self.leg_parts(add)
		return out

	@staticmethod
	def ear_turn(sx):
		"""Leaning out and back, open to the front and the side."""
		return rot_z(-sx * 40) @ rot_y(sx * 26) @ rot_x(8)

	def ear_mesh(self, sx, n=12):
		"""One ear, a short leaf-shaped cup. (verts, faces), design units."""
		rings = [(0.0, -1), (0.06, -1), (0.105, -1), (0.12, 0), (0.104, 1), (0.066, 2), (0.0, 2)]  # radius; back, edge, front or hollow
		V, F = [], []
		for r, kind in rings:
			for i in range(n if r else 1):
				u, w = r * math.cos(TAU * i / n), r * math.sin(TAU * i / n)
				d = 0.05 * math.sqrt(max(0.0, 1 - (r / 0.12) ** 2))
				y = -d - 0.012 if kind < 0 else 0.018 if kind == 1 else 0.0 if kind == 0 else -d + 0.02
				up = w / 0.12
				V.append((u * (1.12 - 0.5 * max(up, 0) ** 1.3), y - 0.03 * up * up, EAR_H * up))
		at = lambda ring, i: 0 if ring == 0 else 1 + (ring - 1) * n + i % n
		last = len(V) - 1
		for i in range(n):
			F.append((0, at(1, i), at(1, i + 1)))
			for k in range(1, len(rings) - 2):
				F.append((at(k, i), at(k + 1, i), at(k + 1, i + 1), at(k, i + 1)))
			F.append((at(len(rings) - 2, i), last, at(len(rings) - 2, i + 1)))
		V = np.array(V)
		A, B, C = V[list(F[0])]
		if np.cross(B - A, C - A)[1] > 0:
			F = [f[::-1] for f in F]
		return [from_head(EAR * (sx, 1, 1) + self.ear_turn(sx) @ v * EAR_S) for v in V], F

	# -- the mouth --
	# Everything is drawn with the lips closed. sdf() lowers the jaw by GAPE, so that the mesh gets real lips and a real
	# inside; skin() folds it shut again. In front of CORNER every point is wholly the head's or wholly the jaw's; behind it
	# the cheek and the throat share the turn out smoothly.
	def swing(self, P, deg):
		h = from_head(HINGE) * self.K
		return (P - h) @ rot_x(deg).T + h

	def union(self, P, only=None):
		d = None
		for p in self.PARTS:
			if only is None or p.region in only:
				v = p.sdf(P)
				d = v if d is None else smin(d, v, p.k)
		return d

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		q = to_head(P / self.K)
		w = np.zeros(len(P))
		m = (q[:, 1] > 0.05) & (q[:, 1] < 2.1) & (np.abs(q[:, 0]) < 0.7) & (q[:, 2] < 0.45) & (q[:, 2] > -1.4)
		q = q[m]
		y = q[:, 1]
		gap = np.maximum(y - HINGE[1], 0) * math.tan(math.radians(GAPE))
		d = q[:, 2] - lip_z(q) + gap / 2
		b = np.interp(y, (0.3, CORNER), (0.34, 0.13))
		w[m] = np.where(y > CORNER, d < 0, smoothstep(gap / 2 + b, -gap / 2 - b, d) * smoothstep(0.08, 0.5, y))
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	def sdf(self, P):
		K = self.K
		q = to_head(P / K)
		near = (q[:, 1] > 0.05) & (q[:, 1] < 2.3) & (np.abs(q[:, 0]) < 0.8) & (q[:, 2] > -1.5) & (q[:, 2] < 0.9)
		out = np.empty(len(P))
		if (~near).any():
			out[~near] = self.union(P[~near])
		if near.any():
			p, q = P[near], q[near]
			d = self.union(self.closed(p))
			f = q[:, 1] > CORNER
			if f.any():
				u, pf = q[f], p[f]
				c = self.swing(pf, GAPE)
				lo = to_head(c / K)
				up = np.maximum(self.union(pf, ("head", "muzzle", "nose")), K * HEAD_S * (lip_z(u) + 0.15 * cavity(u) - u[:, 2]))
				low = np.maximum(self.union(c, ("jaw",)), K * HEAD_S * (lo[:, 2] - lip_z(lo) + (0.13 - 0.1 * tongue(lo)) * cavity(lo)))
				d[f] = np.minimum(np.minimum(up, low), np.maximum(d[f], K * (u[:, 1] - CORNER)))
			out[near] = d
		if near.any():
			out[near] += 0.03 * K * self.nostril(q, 1.1, 0.4)  # the nostrils are shallow hollows
		return np.maximum(out, -P[:, 2])

	@staticmethod
	def nostril(H, a, b):
		"""1 inside the nostril (within b of its size), 0 outside a: one slanting oval on each side, open to the front and the side."""
		q = (np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1) - (0.14, 1.86, 0.225)) @ rot_y(-35)
		return smoothstep(a, b, _len(q / (0.056, 0.1, 0.036)))

	def tooth(self, root, tip, ry, rx, n, sharp):
		"""One tooth as a cone (sharp) or a blunt peg. (verts, faces), head units."""
		root, tip = np.array(root), np.array(tip)
		ring = lambda c, k: [c + (rx * k * math.cos(TAU * (i + 0.5) / n), ry * k * math.sin(TAU * (i + 0.5) / n), 0) for i in range(n)]
		V = ring(root, 1.0) + ring(root + (tip - root) * (0.55 if sharp else 0.72), 0.74 if sharp else 0.86) + [tip]
		F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)]
		A, B, C = (np.array(V[i]) for i in F[0][:3])
		if np.cross(B - A, C - A) @ (A - root) < 0:
			F = [f[::-1] for f in F]
		return V, F

	def build_mesh(self):
		"""The usual mesh, plus the teeth and the ears: too fine for the field, so they are drawn by hand."""
		ob = super().build_mesh()
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		kind, side = list(self.kind), list(self.side)

		def put(v, f, k):
			n = len(V)
			V.extend(tuple(float(a) for a in p) for p in v)
			F.extend(tuple(n + i for i in q) for q in f)
			kind.extend([k] * len(v))
			side.extend([""] * len(v))
		for k, teeth in ((TOOTH_UP, TEETH_UP), (TOOTH_LOW, TEETH_LOW)):
			for i, (a, b, ry, rx) in enumerate(teeth):
				for sx in (-1, 1):
					sharp = i < (6 if k == TOOTH_UP else 5)
					v, f = self.tooth(a, b, ry, rx, 7 if i == 0 else 5, sharp)
					if sx < 0:
						f = [q[::-1] for q in f]
					v = from_head(np.array(v) * (sx, 1, 1)) * self.K
					put(v if k == TOOTH_UP else self.swing(v, -GAPE), f, k)
		for sx in (-1, 1):
			v, f = self.ear_mesh(sx)
			put(np.array(v) * self.K, f, EARS)
		for v, f in self.hooves():
			put(v * self.K, f, HOOF)
		self.kind, self.side = np.array(kind), np.array(side)
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def regions(self, P):
		return super().regions(self.closed(P))

	def uv_scale(self, c):
		return 1.7 if to_head(c / self.K)[1] > 0.3 else 1.0

	STRIP = 0.965  # the body's share of the texture's height; the mane's own colours lie above it
	MANE_CELLS = 16  # differently drawn locks in that strip

	def unwrap(self, ob):
		"""Teeth and ears get the coat's texture detail, not the lids'."""
		kind = self.kind
		self.kind = np.where(kind >= TOOTH_UP, Z.BODY, kind)
		super().unwrap(ob)
		self.kind = kind
		for c in ob.data.uv_layers.active.data:
			c.uv = (c.uv[0], c.uv[1] * self.STRIP)

	# -- coat --
	COATS = {
		"Brown": dict(coat=rgb(158, 116, 76), back=rgb(74, 51, 38), pale=rgb(196, 162, 118), band=rgb(96, 66, 46), sock=rgb(66, 46, 37), muzzle=rgb(62, 46, 40), cheek=rgb(170, 130, 88),
			root=rgb(48, 33, 27), tip=rgb(112, 76, 50), tail=rgb(52, 36, 30), inner=rgb(170, 130, 108), iris=rgb(74, 48, 32)),
		"Grey": dict(coat=rgb(138, 131, 123), back=rgb(74, 70, 68), pale=rgb(190, 182, 170), band=rgb(88, 83, 80), sock=rgb(58, 54, 53), muzzle=rgb(58, 54, 53), cheek=rgb(162, 154, 144),
			root=rgb(46, 43, 43), tip=rgb(130, 124, 118), tail=rgb(52, 48, 48), inner=rgb(164, 142, 134), iris=rgb(74, 48, 32)),
		"Rust": dict(coat=rgb(168, 86, 44), back=rgb(104, 46, 28), pale=rgb(210, 150, 98), band=rgb(122, 56, 32), sock=rgb(66, 36, 29), muzzle=rgb(72, 40, 32), cheek=rgb(190, 112, 62),
			root=rgb(66, 30, 22), tip=rgb(156, 74, 36), tail=rgb(60, 32, 26), inner=rgb(204, 146, 116), iris=rgb(74, 48, 32)),
		"Pale": dict(coat=rgb(224, 202, 164), back=rgb(196, 164, 120), pale=rgb(240, 226, 200), band=rgb(196, 164, 120), sock=rgb(158, 126, 92), muzzle=rgb(142, 110, 88), cheek=rgb(230, 210, 176),
			root=rgb(140, 108, 76), tip=rgb(218, 188, 144), tail=rgb(148, 116, 82), inner=rgb(226, 180, 160), iris=rgb(74, 48, 32), nose=rgb(112, 80, 74), hoof=rgb(84, 66, 55)),
	}

	def flow(self, q, region):
		"""Which way the hair lies: from the nose over the head, back along the body, down the legs, along the tail."""
		x, y, z = q.T
		out = np.stack([0.1 * np.sign(x), np.full(len(q), -1.0), -0.4 - 0.7 * smoothstep(2.5, 1.7, z)], 1)
		neck = smoothstep(0.9, 1.5, y)[:, None]
		out = out * (1 - neck) + np.stack([0.1 * np.sign(x), np.full(len(q), -0.85), np.full(len(q), -0.7)], 1) * neck
		out[np.isin(region, ["leg", "foot", "hoof"])] = (0, -0.25, -1)
		t = region == "tail"
		if t.any():
			pts, rad, _ = self.tail()
			d = np.diff(np.asarray(pts, float), axis=0)
			out[t] = d[np.minimum(sd_polyline(q[t], pts, rad)[1], len(d) - 1)] / 0.08 + (0, -0.25, 0)
		H = to_head(q)
		face = np.isin(region, ["head", "muzzle", "nose", "jaw"])
		out[face] = ((H - np.array([0, 1.9, 0.12])) @ HEAD_PITCH.T)[face]
		return out / np.maximum(_len(out), 1e-6)[:, None]

	def detail(self, P, N, region):
		"""Hairs, locks of hair (both 0 dark root to 1 light tip), crease shading, and how far along the hair a marking's
		edge is pushed at each point, so that it ends in hairs. The same for every coat."""
		if getattr(self, "_detail", (0,))[0] != len(P):
			q = self.closed(P) / self.K
			T = S.along(self.flow(q, region), N)
			bend = S.noise(q, 2.0, 5)[:, None] - 0.5  # locks don't all lie the same way
			T = S.along(T + 0.7 * bend * np.cross(N, T), N)
			face = np.isin(region, ["head", "muzzle", "nose", "jaw"])
			hairs = np.where(face, S.strands(q, T, 80, 0.09, 1), S.strands(q, T, 50, 0.2, 1))
			locks = np.where(face, S.strands(q, T, 34, 0.15, 3), S.strands(q, T, 17, 0.36, 3))
			rag = np.where(face, 0.04, 0.11) * (S.strands(q, T, 30, 0.14, 8) - 0.5)
			self._detail = len(P), hairs, locks, self.occlusion(P, N), T * rag[:, None]
		return self._detail[1:]

	def paint_all(self, raster, variant):
		"""The body, and in the strip above it the locks of the mane: dark at the root, light at the tip, with single hairs."""
		K = raster[3][raster[2]]
		K = K[K != Z.EYE]
		self.on = {"up": K == TOOTH_UP, "low": K == TOOTH_LOW, "ear": K == EARS, "hoof": K == HOOF, "lid": np.isin(K, (Z.LID_UP, Z.LID_LOW))}
		img = super().paint_all(raster, variant)
		C, res = self.COATS[variant], len(img)
		y0 = int(res * self.STRIP) + 1
		x, y = np.meshgrid((np.arange(res) + 0.5) / res * self.MANE_CELLS, np.arange(y0, res))
		cell, t = np.floor(x), x % 1.0
		q = (y - y0) * 0.9 * (1 - 0.3 * t) + cell * 1.7
		hair = 0.6 * np.sin(q + 0.8 * np.sin(4 * t + cell)) + 0.4 * np.sin(2.3 * q + cell)
		c = np.tile(mix(C["root"], C["back"], 0.55), (*x.shape, 1))
		c = c + (mix(C["back"], C["tip"], 0.25) - c) * smoothstep(0.1, 0.95, t + 0.08 * hair)[..., None]
		tone = np.random.default_rng(3).uniform(0.92, 1.06, self.MANE_CELLS)[cell.astype(int)]
		img[y0:] = np.clip(c * (tone * (1 + 0.12 * hair))[..., None], 0, 1)
		return (np.floor(np.clip(img, 0, 1) * 63.99) * 4 + 2) / 255  # steps nobody sees in hair, and the file is half as big

	def make_texture(self, raster, variant, folder):
		path = super().make_texture(raster, variant, folder)
		with Image.open(path) as im:
			im.load()
		im.convert("RGB").save(path, optimize=True)
		return path

	def paint(self, P, N, region, variant):
		hairs, locks, crease, rag = self.detail(P, N, region)
		C, K = self.COATS[variant], self.K
		jaw = self.jaw_w(P)
		shut = P + jaw[:, None] * (self.swing(P, GAPE) - P)
		Q = shut / K
		R = Q + rag  # where the markings are looked up
		x, y, z = R.T
		ax, nz = np.abs(x), N[:, 2]
		H, HR = to_head(Q), to_head(R)
		hx, hy, hz = np.abs(HR[:, 0]), HR[:, 1], HR[:, 2]
		is_leg = np.isin(region, ["leg", "foot", "hoof"])
		face = np.isin(region, ["head", "muzzle", "nose", "jaw"])
		trunk = region == "torso"
		M = np.stack([np.abs(H[:, 0]), H[:, 1], H[:, 2]], 1)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((M - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1)) * (0.94 + 0.12 * smoothstep(0.3, 0.7, S.noise(Q, 1.1, 30)))[:, None]
		# A dark back that runs down the flanks in a few broad soft bands, a paler belly, throat and breast, dark lower legs.
		wob = 0.5 * (S.noise(Q, 1.3, 12) - 0.5)
		w = (y + 0.22 * (z - 2.2) + 0.35 * wob) / 0.52
		band = smoothstep(0.15, 0.9, np.cos(TAU * w)) * smoothstep(1.62, 2.05, z + 0.3 * wob) * smoothstep(-2.0, -1.6, y) * smoothstep(0.75, 0.3, y) * (trunk | is_leg)
		col = mix(col, C["band"], 0.8 * band)
		back = smoothstep(2.2, 2.72, z + 0.3 * wob + 0.12 * smoothstep(0.3, 1.0, y)) * smoothstep(0.55, 0.1, H[:, 1])
		col = mix(col, C["back"], 0.92 * back)
		pale = 0.9 * smoothstep(1.85, 1.45, z) * smoothstep(0.35, -0.4, nz) * trunk
		pale = np.maximum(pale, 0.62 * smoothstep(2.4, 1.95, z) * smoothstep(0.9, 1.6, y) * ~is_leg * ~face)
		pale = np.maximum(pale, 0.55 * is_leg * smoothstep(0.15, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.9, 1.3, z))
		col = mix(col, C["pale"], pale)
		col = mix(col, C["sock"], 0.92 * is_leg * smoothstep(1.25, 0.72, z))
		col = mix(col, C["sock"] + 0.28 * (C["coat"] - C["sock"]), 0.9 * (region == "foot") * smoothstep(0.34, 0.2, z))  # the toes are lighter than their hooves
		pts, rad, L = self.tail()
		tail = region == "tail"
		if tail.any():
			_, seg, _ = sd_polyline(R[tail], pts, rad)
			col[tail] = mix(col[tail], C["tail"], smoothstep(0.25, 0.7, L[seg]))
		# The face: dark along the crown and the muzzle, light cheeks and brows.
		f = face | (H[:, 1] > 0.45)
		col = mix(col, C["cheek"], 0.8 * soft((0.5, 0.4, 0.0), (0.36, 0.42, 0.34), 0.6) * ~is_leg)
		col = mix(col, C["back"], 0.75 * smoothstep(0.36, 0.6, hz) * smoothstep(1.2, 0.8, hy) * smoothstep(-0.3, 0.1, hy) * ~is_leg)
		col = mix(col, C["muzzle"], 0.92 * smoothstep(0.85, 1.6, hy + 0.35 * (hz - 0.1) * (1 - 0.8 * jaw)) * f)
		col = mix(col, C["pale"], 0.45 * smoothstep(-0.28, -0.48, hz) * smoothstep(0.2, 0.4, hy) * smoothstep(1.35, 1.0, hy) * f)
		eye = to_head(self.eyes["R"]["c"] / K)
		col = col * (1 + 0.22 * jaw * f * smoothstep(1.2, 1.5, H[:, 1]))[:, None]  # the chin lies in the shade of the muzzle
		col = mix(col, C["pale"], 0.3 * soft(eye + (-0.02, 0.02, 0.1), (0.09, 0.14, 0.04), 0.5) * f)
		col = mix(col, C["muzzle"], 0.22 * soft(eye + (-0.03, 0.03, 0), (0.15, 0.17, 0.12), 0.6) * f)
		rim = _len(Q - self.eyes["R"]["c"] / K * np.stack([np.sign(x) + (x == 0), 0 * x + 1, 0 * x + 1], 1)) / (self.EYE["r"] / K)
		col = mix(col, C["muzzle"] * 0.75, 0.3 * smoothstep(1.6, 1.1, rim) * f)
		# Nose, nostrils and lips: bare skin in the muzzle's own colour, only darker towards the front; no disc.
		black = C.get("nose", rgb(38, 31, 32))
		nose = smoothstep(1.66, 1.86, H[:, 1] + 0.25 * (H[:, 2] - 0.15)) * (jaw < 0.5) * f
		col = mix(col, mix(C["muzzle"] * 0.8, black, 0.25), 0.8 * nose)
		col = mix(col, black * 0.3, self.nostril(H, 0.95, 0.65) * f)
		# Hair and light.
		smooth = np.maximum(0.8 * nose, self.on["hoof"])
		hairy = (1 - smooth) * (1 - 0.35 * (region == "foot"))
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		calm = np.where(face, 0.5, 1.0)  # the short hair of the face is more even
		locks, hairs = 0.62 + (locks - 0.62) * calm, 0.5 + (hairs - 0.5) * (0.4 + 0.6 * calm)
		shade = 0.36 * (locks - 0.55) + 0.36 * (hairs - 0.5)
		col = col * (1 - 0.28 * hairy * (1 - locks) ** 1.5)[:, None] * (light * (1 + 0.62 * shade * hairy) * (1 - 0.42 * crease))[:, None]
		e = self.on["hoof"]
		col[e] = C.get("hoof", rgb(50, 43, 40)) * (0.85 + 0.55 * smoothstep(0.03, 0.12, Q[e][:, 2]))[:, None]
		# Inside the mouth: dark lips, gums, a ribbed palate and a pink tongue.
		inn = (H[:, 1] > CORNER - 0.02) & (H[:, 2] - lip_z(H) > -0.15) & (H[:, 2] - lip_z(H) < 0.19) & ~self.on["ear"] & ~self.on["lid"]
		if inn.any():
			low = jaw[inn] > 0.5
			bed = -self.union(shut[inn], ("jaw",)) / (K * HEAD_S)
			low = low * smoothstep(0.008, 0.03, bed)  # the floor of the mouth, not the skin of the chin
			depth = -np.maximum(-bed * (K * HEAD_S), self.union(shut[inn], ("head", "muzzle", "nose"))) / (K * HEAD_S)
			h = H[inn]
			depth = depth * ((h[:, 1] < 1.2) | (cavity(h) > 0) | (np.abs(h[:, 2] - lip_z(h)) < 0.03))  # not the skin of the chin
			c = mix(col[inn], black * 0.7, smoothstep(0.002, 0.012, depth))
			c = mix(c, rgb(122, 58, 58), smoothstep(0.022, 0.05, depth))
			c = mix(c, rgb(150, 74, 72) * (0.94 + 0.1 * np.sin(h[:, 1] * 62))[:, None], cavity(h) * (jaw[inn] <= 0.5))
			c = mix(c, rgb(98, 42, 44), cavity(h) * low)
			c = mix(c, rgb(202, 112, 110) * (1 - 0.2 * smoothstep(0.012, 0.004, np.abs(h[:, 0])))[:, None], tongue(h) * cavity(h) * low)
			col[inn] = c
		line = smoothstep(0.02, 0.008, np.abs(H[:, 2] - lip_z(H))) * smoothstep(CORNER - 0.02, CORNER + 0.03, H[:, 1]) * face
		col = col * (1 - 0.32 * face * np.exp(-((H[:, 1] - CORNER + 0.005) / 0.035) ** 2 - ((H[:, 2] - lip_z(H)) / 0.05) ** 2))[:, None]  # a soft shade in the corner of the mouth
		col = mix(col, black * 0.8, 0.7 * line * ~inn)
		# Teeth, ivory and darker at the gum; ears, dark behind and pale in the cup.
		for k in ("up", "low"):
			t = self.on[k]
			if t.any():
				far = np.abs(Q[t][:, 2] - from_head((0, 1.4, 0.0))[2] + 0.139 * (H[t][:, 1] - 1.4))
				col[t] = mix(np.tile(rgb(196, 160, 118), (t.sum(), 1)), rgb(240, 214, 184) if k == "up" else rgb(240, 226, 202), smoothstep(-0.06, 0.03, -H[t][:, 2] if k == "up" else H[t][:, 2])) * (0.96 + 0.0 * far)[:, None]
		e = self.on["ear"]
		if e.any():
			h, n = H[e], N[e] @ HEAD_PITCH
			ec = np.zeros((len(h), 3))
			for sx in (-1, 1):
				m = h[:, 0] * sx > 0
				T = self.ear_turn(sx)
				q, nn = (h[m] - EAR * (sx, 1, 1)) @ T / EAR_S, n[m] @ T
				rr = np.hypot(q[:, 0] / 0.1, q[:, 2] / (EAR_H * 1.02))
				inside = smoothstep(0.05, 0.3, nn[:, 1]) * smoothstep(1.02, 0.85, rr)
				c = mix(np.tile(mix(C["back"], C["coat"], 0.25), (m.sum(), 1)), mix(C["inner"], C["coat"], 0.35) * (0.92, 0.82, 0.8), inside)
				c = mix(c, C["muzzle"] * 0.55, 0.8 * inside * smoothstep(0.75, 0.2, np.hypot(q[:, 0] / 0.1, (q[:, 2] + 0.06) / (0.9 * EAR_H))))
				ec[m] = c * (0.9 + 0.2 * smoothstep(-0.2, 0.25, q[:, 2]))[:, None]
			col[e] = ec
		return col

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(super().eye_look(variant), iris=C["iris"], pupil=25, ball=C["iris"] * 0.55, lid=0.86, lid_rgb=mix(C["coat"], C["back"], 0.5) * 0.92)

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""The lids at rest, painted on the ball in the skin's colour: an almond opening with a thin dark edge."""
		q = p[m] - e["c"]
		n = q / _len(q)[:, None]
		lon = np.degrees(np.arctan2(n @ e["u"], n @ e["f"]))
		lat = np.degrees(np.arcsin(np.clip(n @ e["s"], -1, 1)))
		edge = np.abs(lon) - np.where(lon > 0, 25, 31) * np.sqrt(np.clip(1 - (lat / 50) ** 2, 0, 1))  # the upper lid hangs lower
		lc = L["lid_rgb"] * np.where(lon > 0, 0.95, 1.0)[:, None]
		col[m] = mix(mix(col[m], lc * 0.3, smoothstep(-3, 0, edge)), lc, smoothstep(2, 8, edge))

	# -- fur --
	def on_mane(self, q, N):
		return (np.abs(q[:, 0]) < 0.15 + 0.06 * smoothstep(1.5, 1.9, q[:, 1])) & (N[:, 2] > 0.4) & (q[:, 1] > -1.15) & (q[:, 1] < 2.24) & (q[:, 2] > 2.5)

	def mane_sites(self, P, N):
		"""The bristly mane from the crown over the neck and the shoulders to the loin. It leans back and opens to both sides."""
		q = P / self.K
		x, y = q[:, 0], q[:, 1]
		length = np.interp(y, (-1.15, -0.5, 0.2, 0.9, 1.5, 1.9, 2.24), (0.16, 0.24, 0.31, 0.35, 0.34, 0.31, 0.19)) * self.K
		return self.on_mane(q, N), length * (1 - 0.35 * smoothstep(0.05, 0.15, np.abs(x))), np.stack([1.6 * x, -np.ones(len(P)), 0 * y], 1)

	def coat_sites(self, P, N):
		"""Tufts all over the coat: longer on the neck, throat, breast, belly, elbows, backs of the thighs and the tail. The
		face, the ears and the lower legs stay smooth."""
		region = self.regions(P)
		q = P / self.K
		x, y, z = q.T
		H = to_head(q)
		on = lambda *r: np.isin(region, r)
		body, leg, tail = on("torso"), on("leg"), on("tail")
		neck = smoothstep(0.9, 1.4, y) * body
		low = smoothstep(1.85, 1.5, z) * body
		throat = neck * smoothstep(2.5, 2.2, z)
		rear = leg * smoothstep(0.1, 0.6, -N[:, 1]) * smoothstep(0.8, 1.2, z)
		cheek = on("head", "jaw") & (H[:, 1] < 0.36 - 0.2 * smoothstep(0.2, 0.4, H[:, 2]))
		length = 0.19 + 0.05 * neck + 0.05 * low + 0.04 * throat + 0.05 * rear - 0.03 * leg
		length = np.where(cheek, 0.12 + 0.07 * smoothstep(0.35, 0.05, H[:, 1]), length)
		at = np.zeros(len(P))
		if tail.any():
			pts, rad, L = self.tail()
			at[tail] = L[sd_polyline(q[tail], pts, rad)[1]]
		length = np.where(tail, 0.15 + 0.16 * smoothstep(0.35, 0.7, at), length)
		chance = np.where(body, 0.5 + 0.5 * np.maximum(neck, low), np.where(tail, 0.6 + 0.4 * at, np.where(cheek, 0.8, np.where(leg, 0.35 + 0.6 * rear, 0))))
		chance *= np.where(leg, smoothstep(1.02, 1.3, z), 1)
		open_skin = self.sdf(P + N * 0.06 * self.K) > 0.025 * self.K  # not down in a fold
		ears = np.min([_len(H - EAR * (sx, 1, 1)) for sx in (-1, 1)], 0)
		chance = np.where(self.on_mane(q, N) | ~open_skin | (ears < 0.3) | (self.jaw_w(P) > 0.35) & (H[:, 1] > 0.4), 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 3.5 * e["r"], 0, chance)
		lie = self.flow(q, region)
		chance = np.where(np.abs((lie * N).sum(1)) > 0.88, 0, chance)  # where the hair would stand straight up it can't tell which way to lie
		return chance, length * self.K, lie

	def make_material(self, path):
		"""The fur grows once the texture is painted: the tufts take their colour from the skin they stand on."""
		body = self.kind == Z.BODY
		bare = len(body)
		me, root = fur_tufts.grow(self.ob.data, body, self.TUFTS, self.coat_sites, width=0.3, lift=0.27, gap=0.36, stray=0.15, soft=0.75, blade=True)
		n = len(root)
		me, root2 = self.bristles(me, np.concatenate([body, np.zeros(n - bare, bool)]))
		self.ob.data = me
		self.root_at = np.concatenate([root, root2[n:]])
		more = len(self.root_at) - bare
		print(f"{self.SPECIES}: {(n - bare) // 4} tufts of fur, {(len(root2) - n) // 7} locks in the mane")
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return super().make_material(path)

	def bristles(self, me, body):
		"""The mane: broad low locks that rise a little from the skin and lie over each other like shingles; their undersides are left out."""
		rng = np.random.default_rng(5)
		unit_ = fur_tufts._unit
		s = fur_tufts.spread(me, body, self.MANE_LOCKS, self.mane_sites, rng, 0.13)
		n = len(s["P"])
		one = lambda sd: rng.normal(0, sd, (n, 1))
		N, P = s["N"], s["P"]
		L = s["length"][:, None] * rng.uniform(0.75, 1.25, (n, 1))
		T = unit_(s["lie"] + rng.normal(0, 0.16, (n, 3)))
		T = unit_(T - (T * N).sum(1, keepdims=True) * N)
		up = np.radians(np.interp(P[:, 1] / self.K, (-1.0, 0.3, 1.0, 1.6, 2.2), (12, 16, 19, 19, 17))[:, None] + one(6))
		d1, d2 = (T * np.cos(a) + N * np.sin(a) for a in (up, up - np.radians(14)))
		B = np.cross(N, T)
		w = 0.112 * self.K ** 0.5 * L ** 0.5 * rng.uniform(0.8, 1.25, (n, 1))
		over = N * np.cos(up) - T * np.sin(up)
		foot, mid = P - 0.05 * N, P + d1 * L * 0.5 + B * one(0.03)
		tip = mid + d2 * L * 0.62 + B * one(0.07)
		V = np.stack([foot - B * w, foot + over * w, foot + B * w, mid - B * w * 0.8, mid + over * w * 0.7, mid + B * w * 0.8, tip], 1)
		C = V[:, :6].mean(1, keepdims=True)
		soft = unit_(0.55 * N[:, None] + 0.45 * unit_(V - C))
		uvd = me.uv_layers.active.data
		polys = [tuple(p.vertices) for p in me.polygons]
		uvs = [tuple(uvd[i].uv) for p in me.polygons for i in p.loop_indices]
		normals = [tuple(c.vector) for c in me.corner_normals]
		for i, l in enumerate(me.loops):  # the upper teeth hang down: lit as if upright, or they would mirror the grass
			if l.vertex_index < len(self.kind) and self.kind[l.vertex_index] == TOOTH_UP:
				a = np.array(normals[i]) + (0, 0, 0.55)
				normals[i] = tuple(a / _len(a[None])[0])
		base = len(me.vertices)
		faces = [f for i, j in ((0, 1), (1, 2)) for f in ((i, j, j + 3), (i, j + 3, i + 3), (i + 3, j + 3, 6))]
		cell = rng.integers(0, self.MANE_CELLS, n)
		across, along = (0.1, 0.5, 0.9, 0.15, 0.5, 0.85, 0.5), (0.04, 0.04, 0.04, 0.5, 0.5, 0.5, 0.96)
		for k in range(n):
			for f in faces:
				a, b, c = V[k, list(f)]
				if np.dot(np.cross(b - a, c - a), (a + b + c) / 3 - V[k, :6].mean(0)) < 0:
					f = f[::-1]
				polys.append(tuple(base + 7 * k + j for j in f))
				uvs += [((cell[k] + along[j]) / self.MANE_CELLS, self.STRIP + 0.004 + (0.996 - self.STRIP) * across[j]) for j in f]
				normals += [tuple(soft[k, j]) for j in f]
		new = bpy.data.meshes.new(me.name)
		new.from_pydata([v.co[:] for v in me.vertices] + V.reshape(-1, 3).tolist(), [], polys)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(normals)
		return new, np.concatenate([np.zeros((base, 3)), V.reshape(-1, 3)])  # each lock bends with the skin along it

	@staticmethod
	def cull(mat):
		"""For the pictures: the fur is seen from outside only, as in the game."""
		nt = mat.node_tree
		bsdf = nt and nt.nodes.get("Principled BSDF")
		if not bsdf or not any(n.type == "TEX_IMAGE" for n in nt.nodes) or any(n.type == "BSDF_TRANSPARENT" for n in nt.nodes):
			return
		end = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
		back, clear, both = (nt.nodes.new("ShaderNode" + n) for n in ("NewGeometry", "BsdfTransparent", "MixShader"))
		for a, b in ((back.outputs["Backfacing"], both.inputs[0]), (bsdf.outputs[0], both.inputs[1]), (clear.outputs[0], both.inputs[2]), (both.outputs[0], end.inputs[0])):
			nt.links.new(a, b)

	def load(self, path, loc, yaw):
		out = super().load(path, loc, yaw)
		for mat in bpy.data.materials:
			self.cull(mat)
		return out

	def sheet(self, *a):
		for mat in bpy.data.materials:
			self.cull(mat)
		super().sheet(*a)

	def skin(self, ob, arm):
		"""Folds the mouth shut and hands out the weights. Each tuft moves with the skin at its root, each lock of the mane with the skin under it."""
		kind = self.kind
		at, P = np.array([v.co[:] for v in ob.data.vertices]), self.root_at
		w = np.where(kind == Z.BODY, self.jaw_w(P), np.where(kind == TOOTH_LOW, 1.0, 0.0))
		H = to_head(P / self.K)
		solid = (kind == TOOTH_UP) | (kind == TOOTH_LOW) | (kind == Z.BODY) & (H[:, 1] > CORNER)
		fold = lambda p: p + w[:, None] * (self.swing(p, GAPE + 0.7) - p)
		ob.data.vertices.foreach_set("co", fold(P).astype(np.float32).ravel())
		self.kind = np.where(kind >= TOOTH_UP, Z.BODY, kind)
		super().skin(ob, arm)
		self.kind = kind
		ob.data.vertices.foreach_set("co", fold(at).astype(np.float32).ravel())
		ob.data.update()
		G = ob.vertex_groups

		def only(ids, **share):
			ids = [int(i) for i in ids]
			for g in G:
				g.remove(ids)
			for b, v in share.items():
				for i, x in zip(ids, np.broadcast_to(v, len(ids))):
					if x > 0.01:
						G[b].add([i], float(x), "REPLACE")
		only(np.nonzero(solid & (w > 0.5))[0], Jaw=1.0)
		only(np.nonzero(solid & (w <= 0.5))[0], Head=1.0)
		for s, sx in SIDES.items():
			ids = np.nonzero((kind == EARS) & (at[:, 0] * sx > 0))[0]
			z = ((H[ids] - EAR * (sx, 1, 1)) @ self.ear_turn(sx))[:, 2]
			v = smoothstep(-0.24, -0.06, z)
			only(ids, **{"Ear" + s: v, "Head": 1 - v})
		head, jaw = G["Head"], G["Jaw"]
		for i in np.nonzero((w > 0.02) & ~solid & (kind == Z.BODY))[0]:  # the cheeks and the throat share it out
			v = ob.data.vertices[int(i)]
			g = next((g.weight for g in v.groups if g.group == head.index), 0)
			if g > 0:
				jaw.add([int(i)], g * float(w[i]), "REPLACE")
				head.add([int(i)], g * float(1 - w[i]), "REPLACE")

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		v = lambda x, y, z: Vector((x, y, z)) * k

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip in self.GAIT:
			return self.gait_body(clip, t)
		q = lambda *p: spline(f, p)
		if clip == "Idle":
			# Heavy breaths, the big head swings slowly to one side and the other, and once it lifts its nose to the wind.
			# Every channel is 0 at frame 0: Startle starts from there.
			br = s(2)
			look = spline(f, [(0, 0), (14, 6), (28, 6), (48, -9), (60, -8)], 72)
			late = spline(f, [(0, 0), (17, 5), (31, 6), (51, -8), (63, -6)], 72)
			wind = q((0, 0), (12, 0), (20, 1), (31, 0.9), (40, 0), (72, 0))
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.6 * br), v(0, 0, 0.014 * br))
			b["Neck"] = (Rz(0.9 * late) @ Rx(-1.0 * br + 4 * wind), None)
			b["Head"] = (Rz(0.8 * look) @ Ry(-0.25 * late) @ Rx(0.8 * br + 4 * wind + 0.7 * wind * s(9)), None)
			ears(Rz(18 * pulse(t, 0.3, 0.05)) @ Rx(10 * pulse(t, 0.3, 0.05)), Rz(-18 * pulse(t, 0.72, 0.05)) @ Rx(10 * pulse(t, 0.72, 0.05)))
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * (0.5 + 0.5 * math.cos(TAU * t))
			tail(Rz(5 * s(1)), Rz(7 * lag(0.1)), Rz(9 * lag(0.2)), Rz(11 * lag(0.3)))
		elif clip == "Graze":
			# Head down: long sniffs over the ground, then it bites and tears at something with its cheek teeth.
			gn = smoothstep(0.42, 0.5, t) * smoothstep(0.97, 0.89, t)
			sn = 1 - gn
			tug = pulse(t * 5 % 1.0, 0.5, 0.35) * gn
			b["Hips"] = (Rx(-3), v(0, 0, -0.03))
			b["Spine"] = (Rx(-5 + 0.5 * s(2)), None)
			b["Chest"] = (Rx(-8 + 0.5 * s(2)), v(0, 0, -0.12))
			b["Neck"] = (Rz(7 * s(1) * sn + 2 * s(5) * gn) @ Rx(-33.6 + 0.5 * s(2) * sn + 3 * tug), None)
			b["Head"] = (Rz(5 * s(1, 0.1) * sn) @ Ry(9 * gn * math.sin(TAU * t * 2.5)) @ Rx(21.5 + 4 * gn + 1.0 * s(12) * sn + 3 * tug), None)
			b["Jaw"] = (Rx(-1.5 * sn - gn * (6 + 4 * s(10))), None)
			ears(Rx(-4 - 16 * pulse(t, 0.3, 0.05)), Rx(-4 - 16 * pulse(t, 0.76, 0.05)))
			tail(Rz(6 * s(1)), Rz(8 * s(1, -0.1)), Rz(10 * s(1, -0.2)), Rz(12 * s(2, -0.3)))
		elif clip == "Startle":
			# It recoils and sinks, hops, lands wide, throws its jaws open in a roar and snaps them shut.
			rise = q((0, 0), (3, -0.12), (6, -0.2), (8, -0.03), (10.5, 0.36), (12, 0.41), (14, 0.22), (16, -0.06), (18, -0.18), (22, -0.1), (31, -0.06), (36, 0))
			roar = q((0, 0), (15, 0), (19, 0.8), (22, 1), (27, 0.95), (30, 0.3), (36, 0))
			shake = roar * math.sin(TAU * f / 4.5)
			b["Hips"] = (Rx(q((0, 0), (5, -3), (9, 7), (13, 2), (18, -3), (24, 3), (30, 2), (36, 0))), v(0, q((0, 0), (6, -0.12), (13, -0.06), (20, 0.02), (36, 0)), rise))
			b["Spine"] = (Rx(q((0, 0), (6, 3), (10, 3), (14, -5), (18, -4), (23, 2), (30, 1), (36, 0))), None)
			b["Chest"] = (Ry(1.2 * shake) @ Rx(q((0, 0), (6, 3), (10, 4), (14, -4), (18, -6), (23, 3), (30, -2), (36, 0))), None)
			b["Neck"] = (Rz(1.5 * shake) @ Rx(q((0, 0), (4, 9), (8, 8), (13, 1), (17, -10), (22, 2), (27, 1), (30, -9), (36, 0))), None)
			b["Head"] = (Rz(2 * shake) @ Ry(4 * roar * math.sin(TAU * f / 4.5 + 0.8)) @ Rx(q((0, 0), (4, -6), (9, 0), (14, 3), (17, -3), (22, 11), (27, 10), (30, 1), (33, 2), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, -2), (11, -7), (15, -4), (20, -20), (23, -21), (27, -20), (29.5, 0), (36, 0))), None)
			ears(Rx(q((0, 0), (3, 26), (8, 40), (15, 20), (22, 40), (30, 30), (36, 0))))
			puff = q((0, 0), (5, 6), (11, 26), (17, 10), (23, 22), (30, 14), (36, 0))
			tail(Rx(-1.1 * puff), Rx(-0.7 * puff), Rx(-0.2 * puff) @ Rz(7 * shake), Rx(0.3 * puff) @ Rz(12 * shake))
		elif clip == "Struggle":
			# Feet dug in, it throws its weight back twice a loop and wrenches the big head from side to side.
			pull = 0.5 + 0.5 * s(2, 0.05)
			tw = 5 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(3 + 5 * pull), v(0.03 * s(1), -0.12 - 0.14 * pull, -0.18 - 0.05 * pull))
			b["Spine"] = (Rz(-tw) @ Ry(3 * s(1, 0.1)) @ Rx(-2 + 2 * pull), None)
			b["Chest"] = (Rz(-0.8 * tw) @ Ry(5 * s(1, 0.15)) @ Rx(-5 + 3 * pull), None)
			b["Neck"] = (Rz(14 * s(1, 0.33)) @ Rx(-3 + 9 * s(2, 0.0)), None)
			b["Head"] = (Rz(13 * s(1, 0.23)) @ Ry(-13 * s(1, 0.25)) @ Rx(3 + 8 * s(2, -0.1)), None)
			b["Jaw"] = (Rx(-10 - 8 * s(2, -0.2)), None)
			ears(Rx(38 + 7 * s(2)))
			tail(Rz(13 * s(2)) @ Rx(-16), Rz(15 * s(2, -0.12)) @ Rx(-6), Rz(17 * s(2, -0.24)), Rz(20 * s(2, -0.36)))
		elif clip == "Exhausted":
			# Head low and mouth ajar, big breaths that heave the whole ribcage.
			br = s(4) + 0.18 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(2 * sway) @ Rx(1), v(0.03 * sway, 0, -0.1 + 0.014 * br))
			b["Spine"] = (Rx(-3 + 1.6 * br), v(0, 0, 0.024 * br))
			b["Chest"] = (Ry(-1 * sway) @ Rx(-4 + 1.5 * br), v(0, 0, -0.08 + 0.03 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-28 + 2.5 * s(4, -0.12)), None)
			b["Head"] = (Rz(2.5 * s(1, -0.16)) @ Ry(2.5 * sway) @ Rx(9 + 2.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-10 - 3 * s(4, -0.1)), None)
			ears(Rx(18 + 3 * br) @ Ry(-14), Rx(18 + 3 * br) @ Ry(14))
			tail(Rx(5 + 1.5 * sway), Rx(2), Rz(4 * sway), Rz(6 * s(1, -0.1)))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		k, front = self.K, leg["front"]
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle":
			air = spline(f, ((0, 0), (7, 0), (11, 1), (13, 1), (16, 0), (36, 0)))
			return self.air_follow(P, leg, dy=(0.12 if front else -0.08) * air * k, dz=0.04 * air * k, pitch=-30 if front else -24, blend=0.2 * k)
		if clip == "Struggle":
			F, th = self.stance(P, leg, (0.2 if front else 0.08) * k, side * 0.07 * k)
			if front:  # one foot and then the other stamps down again
				w = pulse(t, 0.18 if key == "FL" else 0.68, 0.14)
				F.z += 0.16 * k * w
				th -= math.radians(26) * w
			return F, th
		return None


if __name__ == "__main__":
	main(Andrewsarchus)
