"""Farmerville Yeti generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/yeti.py --preview     # options in gem_common.py

The yeti of legend as a great ape that walks upright: the head of a silverback gorilla, the long hair of an orangutan.

About 10 studs to the crown and 5.5 wide at the shoulders, in a coat of about 1,550 hanging locks of long hair. The LegF* bones
are its arms (LegF*_Hoof the hand, then Fingers, Tips and Thumb), the LegB* bones its legs. No tail.

Measured on photos of silverbacks, as shares of the head from chin to crown (2.4 studs, a quarter of the height): eyes 0.50 up,
0.21 apart; nostrils 0.34 up, nose 0.21 wide; mouth 0.21 up, 0.33 wide; brow ridge 0.42 wide; ears level with the eyes and
0.37 behind them, under the highest point of the crest.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import jpeg_images  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from megatherium import Megatherium, outward, path  # noqa: E402
from skin_detail import along, fbm, folds, fur, noise, strands  # noqa: E402
from steady_legs import SteadyLegs  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, ease, mix, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

ARM = dict(top=(1.72, -0.1, 6.95), joint=(2.24, -0.34, 5.0), foot=(2.14, 0.3, 3.2), ground=(2.11, 0.42))
LEG = dict(top=(0.8, -0.35, 3.95), joint=(1.02, 0.36, 2.2), foot=(0.98, -0.22, 0.5), ground=(1.0, 0.3))

# The head is drawn round a point between the eyes, at their height: x to its right, y forwards, z up.
HEAD_AT = np.array((0, 0.95, 8.7))
EYE_X, EYE_Z = 0.25, -0.01
MOUTH_Z, MOUTH_U, AXIS_Y, AXIS_R = -0.735, 0.43, 0.35, 0.62  # the mouth lies on the round of the muzzle: u runs along it, about an upright axis
JAW_AT = np.array((0, 0.0, -0.22))

HAND, TONGUE, TOOTH, NAIL = 4, 5, 6, 7  # vertex kinds after those of zone6_common (HAND: fingers and toes)


def to_head(P):
	return np.asarray(P, float) - HEAD_AT


def from_head(p):
	return np.asarray(p, float) + HEAD_AT


def mouth_u(H):
	return np.arctan2(H[..., 0], np.maximum(H[..., 1] - AXIS_Y, 1e-3)) * AXIS_R


def on_muzzle(u, z, h):
	a = u / AXIS_R
	return np.array((h * math.sin(a), AXIS_Y + h * math.cos(a), z))


def lip_z(u):
	"""Height of the closed lips: the corners turn up a little, which gives the calm look."""
	k = np.abs(u) / MOUTH_U
	return MOUTH_Z + 0.005 + 0.03 * np.minimum(k, 1.2) ** 2


def polyline(x, z, pts):
	"""Distance in the (x, z) plane to a smooth line through pts, and the share of the way along it."""
	C = path(pts, 24)
	d, t = np.full(len(x), 9.0), np.zeros(len(x))
	for i, (a, b) in enumerate(zip(C, C[1:])):
		e = b - a
		k = np.clip(((x - a[0]) * e[0] + (z - a[1]) * e[1]) / (e @ e), 0, 1)
		q = np.hypot(x - a[0] - k * e[0], z - a[1] - k * e[1])
		near = q < d
		d, t = np.where(near, q, d), np.where(near, (i + k) / 23, t)
	return d, t


def tube(pts, radii, back, sides):
	"""A finger or toe through pts with a round tip; back: the way its nail faces. Vertices, faces, the share along of each vertex."""
	C, n = np.asarray(pts, float), len(pts)
	T = np.gradient(C, axis=0)
	V, F, along_ = [], [], []
	for i in range(n):
		d = unit(T[i])
		b = unit(np.asarray(back, float) - np.dot(back, d) * d)
		a = np.cross(d, b)
		V += [C[i] + radii[i] * (math.cos(q) * a + math.sin(q) * b) for q in (np.arange(sides) + 0.5) * TAU / sides]
		along_ += [i / (n - 1)] * sides
	V.append(C[-1] + unit(T[-1]) * radii[-1] * 0.45)
	along_.append(1.0)
	for i in range(n - 1):
		for j in range(sides):
			k = (j + 1) % sides
			F.append((i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j))
	F += [(len(V) - 1, (n - 1) * sides + j, (n - 1) * sides + (j + 1) % sides) for j in range(sides)]
	V = np.array(V)
	return V, outward(V - V.mean(0), F)[1], np.array(along_)


def digits():
	"""The right hand's and foot's fingers and toes: (name, centre line, radii, the way the nail faces)."""
	out = []
	turns = (0, 4, 18, 16, 20, 12, 6, 0)
	shape = np.array((0.95, 0.9, 1.07, 0.92, 0.99, 0.93, 0.76, 0.42))
	for i, (y, L, r, curl, splay) in enumerate(((0.75, 1.0, 0.12, 0.7, 0.05), (0.53, 1.1, 0.126, 0.92, 0.012), (0.31, 1.03, 0.12, 1.1, -0.025), (0.11, 0.86, 0.106, 1.3, -0.06))):
		p, a, pts = np.array((2.15, y, 2.74)), 0.0, []
		for step, turn in zip((0, 0.24, 0.22, 0.13, 0.17, 0.12, 0.075, 0.04), turns):  # hanging, softly curled towards the thigh
			a += math.radians(turn * curl)
			p = p + step * L * np.array((-math.sin(a), splay * math.cos(a), -math.cos(a)))
			pts.append(p)
		out.append((f"finger{i}", np.array(pts), r * shape, np.array((1.0, 0, 0.0))))
	pts = path([(2.09, 0.6, 3.02), (2.03, 0.88, 2.8), (1.95, 1.03, 2.55), (1.88, 1.07, 2.34), (1.83, 1.06, 2.2)], 7)
	out.append(("thumb", pts, np.array((0.15, 0.148, 0.128, 0.14, 0.13, 0.105, 0.055)), np.array((0.75, 0.65, 0.1))))
	gx, gy = LEG["ground"]
	toe = ((-0.54, 0.24, 1.0), (-0.36, 0.265, 1.02), (-0.2, 0.2, 0.9), (-0.1, 0.15, 1.0), (-0.03, 0.125, 0.8), (0.0, 0.11, 0.42))
	for i, (x, y, r) in enumerate(((-0.09, 1.2, 0.138), (0.14, 1.13, 0.13), (0.345, 1.0, 0.122), (0.52, 0.83, 0.114))):  # arched, the pads on the ground
		k = r / 0.13
		pts = [(gx + x * (1 + 0.12 * d), gy + y + d, z * k) for d, z, _ in toe]
		out.append((f"toe{i}", np.array(pts), r * np.array([q for _, _, q in toe]), np.array((0, 0.45, 1.0))))
	pts = [(gx + x, gy + y, z) for x, y, z in ((-0.29, 0.3, 0.23), (-0.345, 0.62, 0.235), (-0.375, 0.84, 0.195), (-0.39, 1.0, 0.185), (-0.395, 1.11, 0.165), (-0.395, 1.155, 0.15))]
	out.append(("bigtoe", np.array(pts), np.array((0.2, 0.195, 0.175, 0.188, 0.15, 0.08)), np.array((-0.1, 0.25, 1.0))))
	return out


def nail(pts, radii, back):
	"""A thin curved plate on the back of the last joint; its edges lie in the skin, its front stands a little free."""
	n, T, V = len(pts), np.gradient(pts, axis=0), []
	at = lambda A, t: A[int(t)] * (1 - t % 1) + A[int(t) + 1] * (t % 1)
	for t, wide, out in ((n - 3.45, 41, 0.0), (n - 3, 47, 0.04), (n - 2, 47, 0.06), (n - 1.72, 41, 0.05), (n - 1.72, 40, -0.12)):
		for j, a in ((1, -wide), (0, -22.5), (0, 22.5), (1, wide)):  # over the corners of the tube
			q, k = math.radians(a), t + j * (0.2 if t < n - 3 else -0.2 if t > n - 2 else 0)
			d = unit(at(T, k))
			b = unit(np.asarray(back, float) - np.dot(back, d) * d)
			V.append(at(pts, k) + (at(radii, k) + radii[-3] * (out + 0.03 - 0.03 * j)) * (math.sin(q) * np.cross(d, b) + math.cos(q) * b))
	V = np.array(V)
	F = [(4 * i + j, 4 * i + j + 1, 4 * i + j + 5, 4 * i + j + 4) for i in range(4) for j in range(3)]
	n = np.cross(V[2] - V[1], V[6] - V[2])
	return V, F if n @ b > 0 else [f[::-1] for f in F]


def torso_w(P):
	z = P[:, 2]
	wh, wc = smoothstep(5.1, 4.0, z), smoothstep(5.0, 6.3, z)
	return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}


NECK_A, NECK_B = (0, 0.05, 7.45), (0, 0.72, 8.35)


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = smoothstep(0.5, 0.0, t)
	wh = 0.8 * smoothstep(0.55, 1.0, t)
	return {"Chest": wc, "Neck": np.maximum(1 - wc - wh, 0), "Head": wh}


class Yeti(SteadyLegs, GemAnimal):
	SPECIES = "Yeti"
	VARIANTS = ["Snow", "Smoke", "Rust", "Ice"]
	CLIPS = {"Idle": 72, "Walk": 30, "Run": 20, "Graze": 96, "Startle": 44, "Flee": 16, "Struggle": 32, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.62, exc=2.5, lift=0.3, flex=26, off=20, land=9, swing=0.1, hike=0.1, narrow=0.18, phase={"BL": 0.0, "BR": 0.5}),
		"Run": dict(duty=0.42, exc=3.1, lift=0.6, flex=48, off=28, land=8, swing=0.12, hike=0.16, narrow=0.25, phase={"BL": 0.0, "BR": 0.5}),
		"Flee": dict(duty=0.36, exc=3.4, lift=0.8, flex=58, off=32, land=6, swing=0.14, hike=0.2, narrow=0.28, phase={"BL": 0.0, "BR": 0.5}),
	}
	LEGS = {k: (f"Leg{k}_Upper", f"Leg{k}_Lower", f"Leg{k}_Hoof") for k in ("BL", "BR", "FL", "FR")}  # legs first: hands may rest on the knees
	VOXEL = 0.032
	TRIS = 3450
	MAX_TRIS = 14500  # with the hair
	MAX_KB = 4600
	TEX_RES = 2048
	LO, HI = (-3.1, -2.1, -0.1), (3.1, 2.6, 10.3)
	SIZE = ((4.9, 5.9), (2.9, 4.6), (9.6, 10.3))
	# The opening between the lids, as in megatherium.py: to the inner corner, to the outer one, up and down; how far the
	# inner corner hangs (degrees), and how high the rim of skin stands (times the ball).
	ALMOND, SLANT, RIM = (1.04, 1.02, 0.56, 0.44), 5, 1.16
	TOE, HEEL, SHIFT_MAX, SOLE = 1.2, -0.9, 0.35, 1.3
	IRIS = 38
	SQUINT_COVER = (0.35, 0.72)
	EYE = dict(r=0.098, sink=0.8, origin=tuple(from_head((EYE_X - 0.03, 0.2, EYE_Z))), aim=(0.06, 1.0, 0.0), gaze=(0.16, 0.98, -0.03))
	LID = dict(open=38, low=-38, close=41, low_close=14, angry=10)
	LID_KIT = dict(cover=0.44, rise=0.30, angry=10, thick=(1.12, 1.06), strip=0.6, margin=10)
	NECK = dict(at=(0, 0.3, 7.9), axis=(0, 0.55, 0.83), reach=2.4)
	HEAD_LOOK = (0, -0.1, -0.05, 2.0)
	START_AIR = 0

	# -- anatomy --
	def __init__(self, voxel_scale=1.0):
		self.hold = {}
		if voxel_scale > 1:
			self.TEX_RES = 1024
		super().__init__(voxel_scale)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.8, 0), None),
			"Hips": ((0, -0.45, 4.1), (0, -0.4, 5.0), "Root"),
			"Spine": ((0, -0.4, 5.0), (0, -0.25, 6.0), "Hips"),
			"Chest": ((0, -0.25, 6.0), NECK_A, "Spine"),
			"Neck": (NECK_A, NECK_B, "Chest"),
			"Head": (NECK_B, tuple(np.array(NECK_B) + (0, 1.2, 0.1)), "Neck"),
			"Jaw": (tuple(from_head(JAW_AT)), tuple(from_head((0, 0.9, -0.95))), "Head"),
			"Tongue": (tuple(from_head((0, 0.35, -0.8))), tuple(from_head((0, 0.88, -0.76))), "Jaw"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (tuple(from_head((sx * 0.7, 0.02, 0.0))), tuple(from_head((sx * 0.86, -0.06, 0.06))), "Head")
		for fb, L, par in (("F", ARM, "Chest"), ("B", LEG, "Hips")):
			for s, sx in SIDES.items():
				at = lambda p: (sx * p[0], p[1], p[2] if len(p) > 2 else 0.0)
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (at(L["top"]), at(L["joint"]), par)
				B[n + "Lower"] = (at(L["joint"]), at(L["foot"]), n + "Upper")
				B[n + "Hoof"] = (at(L["foot"]), at((*L["ground"], 2.72)) if fb == "F" else at(L["ground"]), n + "Lower")
		D = {n: p for n, p, _, _ in digits()}
		mid = (D["finger1"] + D["finger2"]) / 2
		for s, sx in SIDES.items():
			at = lambda p: (sx * float(p[0]), float(p[1]), float(p[2]))
			n = f"LegF{s}_"
			B[n + "Fingers"] = (at(mid[0]), at(mid[2]), n + "Hoof")
			B[n + "Tips"] = (at(mid[2]), at(mid[6]), n + "Fingers")
			B[n + "Thumb"] = (at(D["thumb"][1]), at(D["thumb"][6]), n + "Hoof")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.07):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("chest", ell((0, 0.02, 6.35), (1.5, 1.12, 1.3), rot_x(-8)), 0, torso_w, "torso")
		add("back", ell((0, -0.42, 6.85), (1.5, 0.85, 1.05), rot_x(-14)), 0.5, torso_w, "torso")
		add("belly", ell((0, 0.16, 4.8), (1.58, 1.24, 1.3)), 0.6, torso_w, "torso", 0.03)
		add("loins", ell((0, -0.5, 5.35), (1.3, 0.95, 1.2)), 0.6, torso_w, "torso", 0.03)
		add("pelvis", ell((0, -0.3, 3.95), (1.48, 1.05, 1.05)), 0.5, torso_w, "torso", 0.03)
		for s, sx in SIDES.items():
			add("pec" + s, ell((sx * 0.62, 0.74, 6.5), (0.76, 0.42, 0.6), rot_y(sx * 14)), 0.22, const_w(Chest=1), "torso")
			# The trapezius runs from the shoulder up to the back of the skull: hardly any neck.
			add("trap" + s, cone((0, 0.05, 8.35), (sx * 1.45, -0.28, 7.25), 0.62, 0.6), 0.4,
				lambda P: (lambda w: {"Chest": 1 - w, "Neck": w})(smoothstep(7.5, 8.2, P[:, 2]) * 0.9), "neck")
		add("neck", cone(NECK_A, NECK_B, 1.0, 0.72), 0.4, neck_w, "neck")
		self.head_parts(add, ell, cone)
		self.limb_parts(add, ell, cone)
		# Every part is only worked out near itself: 5 times as fast.
		ax = [np.arange(lo, hi + 0.2, 0.2) for lo, hi in zip(self.LO, self.HI)]
		G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
		for p in out:
			near = G[p.sdf(G) < 1.0]
			p.sdf = Megatherium.cull(p.sdf, near.min(0) - 0.2, near.max(0) + 0.2)
		return out

	def head_parts(self, add, ell, cone):
		"""A silverback's skull made more upright: a crest over a higher forehead, a softly arched bar of bone over deep eyes, wide
		cheekbones, a flat broad nose on a shorter round muzzle, a chin of its own, and the heavy jaw muscles of an ape."""
		def head(name, sdf, k, region="head", bones=None):
			add(name, lambda P: sdf(to_head(P)), k, bones or const_w(Head=1), region, 0.03)
		both = lambda P: np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		head("skull", ell((0, -0.12, 0.16), (0.66, 0.84, 0.62)), 0.3)
		head("temple", lambda P: sd_ellipsoid(both(P), (0.27, 0.0, 0.33), (0.36, 0.56, 0.5), rot_y(-18)), 0.2)
		head("crest", cone((0, 0.14, 0.58), (0, -0.28, 0.87), 0.27, 0.2), 0.42)
		head("forehead", ell((0, 0.4, 0.42), (0.5, 0.4, 0.3)), 0.2)
		head("nape", cone((0, -0.3, 0.55), (0, -0.75, -0.5), 0.5, 0.75), 0.4, "neck", lambda P: (lambda w: {"Head": 1 - w, "Neck": w})(0.7 * smoothstep(8.9, 8.1, P[:, 2])))
		head("cheek", lambda P: sd_ellipsoid(both(P), (0.41, 0.14, -0.5), (0.39, 0.54, 0.62), rot_y(6)), 0.25)
		head("face", ell((0, 0.4, -0.12), (0.52, 0.37, 0.5)), 0.14, "face")
		head("cheekbone", lambda P: sd_ellipsoid(both(P), (0.385, 0.62, -0.2), (0.17, 0.17, 0.12), rot_z(-35)), 0.1, "face")
		head("brow", lambda P: np.minimum(sd_roundcone(both(P), (0.0, 0.81, 0.18), (0.25, 0.78, 0.22), 0.082, 0.098),
			sd_roundcone(both(P), (0.25, 0.78, 0.22), (0.46, 0.57, 0.12), 0.098, 0.07)), 0.15, "face")
		head("bridge", cone((0, 0.76, 0.08), (0, 0.9, -0.24), 0.08, 0.1), 0.1, "face")
		head("muzzle", ell((0, 0.52, -0.6), (0.49, 0.5, 0.31), rot_x(-4)), 0.12, "face")
		head("upperlip", ell((0, 0.8, -0.61), (0.37, 0.25, 0.15), rot_x(-6)), 0.08, "face")
		head("jaw", ell((0, 0.5, -0.92), (0.46, 0.43, 0.24), rot_x(8)), 0.12, "chin")
		head("lowerlip", ell((0, 0.775, -0.82), (0.32, 0.24, 0.1)), 0.07, "chin")
		head("chinbone", ell((0, 0.79, -1.0), (0.23, 0.2, 0.14)), 0.08, "chin")
		head("throat", ell((0, 0.1, -0.98), (0.6, 0.55, 0.36)), 0.3, "chin")
		head("nosetip", ell((0, 0.93, -0.3), (0.1, 0.1, 0.09)), 0.06, "nose")
		head("wing", lambda P: sd_ellipsoid(both(P), (0.135, 0.925, -0.385), (0.15, 0.145, 0.122), rot_y(20)), 0.05, "nose")
		for s, sx in SIDES.items():
			a, b = np.array((sx * 0.7, 0.02, 0.0)), np.array((sx * 0.84, -0.05, 0.03))
			w = (lambda a, b, n: lambda P: (lambda v: {n: v, "Head": 1 - v})(smoothstep(0.0, 0.6, seg_t(to_head(P), a, b))))(a, b, "Ear" + s)
			head("ear" + s, ell((sx * 0.8, -0.03, 0.02), (0.06, 0.125, 0.18), rot_z(sx * 32) @ rot_x(-8)), 0.04, "ear", w)

	def limb_parts(self, add, ell, cone):
		for s, sx in SIDES.items():
			at = lambda p: (sx * p[0], p[1], p[2])
			n = f"LegF{s}_"
			a, b, c = at(ARM["top"]), at(ARM["joint"]), at(ARM["foot"])
			add("shoulder" + s, ell((sx * 1.72, -0.08, 6.95), (0.66, 0.74, 0.8), rot_y(sx * -12)), 0.35,
				(lambda n: lambda P: (lambda w: {"Chest": 1 - w, n + "Upper": w})(0.75 * smoothstep(1.15, 1.95, np.abs(P[:, 0]))))(n), "arm")

			def upper_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.55 * smoothstep(0.4, 0.0, t)
				wl = 0.5 * smoothstep(0.76, 1.0, t)
				return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperF" + s, cone(a, b, 0.64, 0.46), 0.2, upper_w, "arm")
			low = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.16)
			fat = np.array(b) * 0.66 + np.array(c) * 0.34
			add("elbow" + s, cone(b, fat, 0.47, 0.55), 0.12, low, "arm", 0.03)
			add("lowerF" + s, cone(fat, c, 0.55, 0.29), 0.12, low, "arm", 0.03)
			hand = const_w(**{n + "Hoof": 1})
			add("palm" + s, lambda P, sx=sx: sd_roundbox(P, (sx * 2.115, 0.4, 2.86), (0.155, 0.41, 0.36), 0.15), 0.14, hand, "hand", 0.03)
			for i, y in enumerate((0.74, 0.53, 0.31, 0.12)):
				add(f"knuckle{s}{i}", ell((sx * 2.19, y, 2.76), (0.125, 0.115, 0.15)), 0.06, hand, "hand", 0.03)
			add("ball" + s, ell((sx * 2.04, 0.68, 2.92), (0.15, 0.2, 0.27), rot_x(-25)), 0.08, hand, "hand", 0.03)
			n = f"LegB{s}_"
			a, b, c = at(LEG["top"]), at(LEG["joint"]), at(LEG["foot"])

			def thigh_w(P, a=a, b=b, n=n):
				t = seg_t(P, a, b)
				wp = 0.8 * smoothstep(0.55, 0.0, t)
				wl = 0.5 * smoothstep(0.72, 1.0, t)
				return {"Hips": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add("upperB" + s, cone(a, b, 0.88, 0.66), 0.3, thigh_w, "leg", 0.03)
			add("lowerB" + s, cone(b, c, 0.63, 0.4), 0.14, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.22), "leg", 0.03)
			add("calf" + s, ell((sx * 1.02, -0.18, 1.6), (0.5, 0.48, 0.7), rot_x(8)), 0.2, const_w(**{n + "Lower": 1}), "leg")
			fw = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.75, 0.4, P[:, 2])))(n)
			gx, gy = sx * LEG["ground"][0], LEG["ground"][1]
			add("heel" + s, ell((gx - sx * 0.02, gy - 0.52, 0.27), (0.34, 0.4, 0.32)), 0.16, fw, "foot", 0.04)
			add("foot" + s, lambda P, gx=gx, gy=gy, sx=sx: sd_roundbox((P - (gx + sx * 0.03, gy - 0.02, 0.15)) @ rot_z(sx * -6), (0, 0, 0), (0.4, 0.56, 0.21), 0.19), 0.16, fw, "foot", 0.04)
			add("ballB" + s, cone((gx - sx * 0.27, gy + 0.5, 0.19), (gx + sx * 0.36, gy + 0.27, 0.15), 0.22, 0.18), 0.14, fw, "foot", 0.04)
			add("instep" + s, cone((gx, gy - 0.4, 0.45), (gx, gy + 0.4, 0.22), 0.3, 0.2), 0.2, fw, "foot", 0.04)

	def shut_sdf(self, P):
		"""The body, with the arms melted into it above the armpit only, and the nostrils and the bowls of the ears sunk in."""
		d = arm = None
		for p in self.PARTS:
			v = p.sdf(P)
			if p.region in ("arm", "hand"):
				arm = v if arm is None else smin(arm, v, p.k)
			else:
				d = v if d is None else smin(d, v, p.k)
		k = 0.02 + 0.38 * smoothstep(5.9, 6.7, P[:, 2])
		d = np.where(P[:, 2] < 6.3, np.maximum(d, 0.2 * smoothstep(6.3, 5.6, P[:, 2]) - arm), d)  # below the armpit the arms hang free
		d = np.minimum(d, arm) - np.maximum(k - np.abs(d - arm), 0) ** 2 / k * 0.25
		q = to_head(P)
		q[:, 0] = np.abs(q[:, 0])
		near = (q[:, 2] > -0.7) & (q[:, 2] < 0.4) & (q[:, 1] > -0.4)
		if near.any():
			d[near] = -smin(-d[near], sd_ellipsoid(q[near], (0.092, 1.05, -0.42), (0.076, 0.095, 0.048), rot_y(-24)), 0.04)
			d[near] = -smin(-d[near], sd_ellipsoid(q[near], (0.875, 0.035, 0.03), (0.055, 0.075, 0.12)), 0.02)
		return np.maximum(d, -P[:, 2])

	def sdf(self, P):
		return self.shut_sdf(P)

	def extras(self):
		"""What is too fine for the field: fingers and toes, tongue and teeth. (kind, bone weights of each vertex, vertices, faces)."""
		out = []
		for name, pts, radii, back in digits():
			toe = "toe" in name
			V, F, t = tube(pts, radii, back, 8)
			for s, sx in SIDES.items():
				n = f"Leg{'B' if toe else 'F'}{s}_"
				if toe:
					W = {n + "Hoof": np.ones(len(V))}
				elif name == "thumb":
					w = smoothstep(0.1, 0.4, t)
					W = {n + "Hoof": 1 - w, n + "Thumb": w}
				else:
					a, b = smoothstep(0.0, 0.2, t), smoothstep(0.16, 0.42, t)
					W = {n + "Hoof": 1 - a, n + "Fingers": a - b, n + "Tips": b}
				Q = np.maximum(V, (-9, -9, 0.0)) if toe else V
				out.append((HAND, W, Q * (sx, 1, 1), F if sx > 0 else [f[::-1] for f in F]))
				v, f = nail(pts, radii, back)
				out.append((NAIL, {n + ("Hoof" if toe else "Thumb" if name == "thumb" else "Tips"): np.ones(len(v))}, v * (sx, 1, 1), f if sx > 0 else [q[::-1] for q in f]))
		V, F, t = tube([from_head(p) for p in ((0, 0.4, -0.84), (0, 0.58, -0.8), (0, 0.74, -0.785), (0, 0.86, -0.79))], (0.14, 0.17, 0.15, 0.09), (0, 0, 1), 8)
		V[:, 2] = HEAD_AT[2] - 0.8 + (V[:, 2] - HEAD_AT[2] + 0.8) * 0.4
		w = smoothstep(0.2, 0.8, t)
		out.append((TONGUE, {"Jaw": 1 - w, "Tongue": w}, V, F))
		for up in (True, False):  # one band of teeth in each jaw, a short stout canine at each side
			A = np.radians(np.linspace(-62, 62, 13))
			r, z0, z1 = (0.475, -0.655, -0.752) if up else (0.445, -0.83, -0.738)
			fang = np.where(np.isin(np.arange(13), (3, 9)), 0.045 * (-1 if up else 1), 0.0)
			ring = lambda q, z: np.stack([q * np.sin(A) * 0.8, AXIS_Y + 0.05 + q * np.cos(A), np.broadcast_to(z, A.shape)], 1)
			V = from_head(np.concatenate([ring(r, z0), ring(r, z1 + fang), ring(r - 0.05, z1), ring(r - 0.06, z0)]))
			F = [(13 * k + i, 13 * k + i + 1, 13 * ((k + 1) % 4) + i + 1, 13 * ((k + 1) % 4) + i) for k in range(3) for i in range(12)]
			F = F if up else [f[::-1] for f in F]
			if np.cross(V[F[6][1]] - V[F[6][0]], V[F[6][2]] - V[F[6][1]])[1] < 0:
				F = [f[::-1] for f in F]
			out.append((TOOTH, {"Head" if up else "Jaw": np.ones(len(V))}, V, F))
		return out

	# -- the eyes: a ball under a rim of skin with an almond opening, as in megatherium.py --
	eye_plane, eye_rim, eye_rims, cluster = Megatherium.eye_plane, Megatherium.eye_rim, Megatherium.eye_rims, staticmethod(Megatherium.cluster)

	def setup_lid_kit(self):
		"""The lids rest under the rim round the opening."""
		def under(P):
			_, _, d, rho = self.eye_plane(P, self.eyes["R" if P[0, 0] > 0 else "L"])
			return np.where((rho > 1) | (d < 0), -1.0, 1.0)
		if getattr(self, "kit", None) is None:
			self.sdf = under
			try:
				super().setup_lid_kit()
			finally:
				del self.sdf

	# -- the mouth: real lips, shut at rest, with a lined pocket behind them --
	def jaw_w(self, P):
		"""How much of the closed skin goes with the jaw: all or nothing at the lips; past the corners of the mouth the cheek stretches."""
		H = to_head(P)
		u = mouth_u(H)
		past = np.maximum(np.abs(u) - MOUTH_U, 0) + np.maximum(0.55 - H[:, 1], 0)
		w = smoothstep(1, -1, (H[:, 2] - lip_z(u)) / (0.02 + 0.75 * past))
		return w * smoothstep(-0.25, 0.45, H[:, 1]) * smoothstep(-1.75, -1.15, H[:, 2]) * (_len(H) < 2.2)

	def mouth(self, V, F):
		"""Cuts the coarse skin away round the lips and draws it anew, ring by ring: the skin to the edge of the lips, the lips
		themselves, and the walls of the mouth. Returns the mesh and the jaw's share of the new vertices."""
		n = 28
		H = to_head(V)
		flat = np.stack([mouth_u(H), H[:, 2] - lip_z(mouth_u(H))], 1) / (MOUTH_U + 0.1, 0.135)
		front = (H[:, 1] > AXIS_Y + 0.05) & (_len(H) < 2)

		def far(T):
			d, inside = [], []
			for a, b in zip(T, np.roll(T, -1, 0)):
				t = np.clip(-a @ (b - a) / max((b - a) @ (b - a), 1e-12), 0, 1)
				d.append(np.linalg.norm(a + t * (b - a)))
				inside.append(a[0] * b[1] - a[1] * b[0] > 0)
			return 0.0 if len(set(inside)) == 1 else min(d)
		out = [all(front[i] for i in t) and min(np.linalg.norm(flat[i]) for i in t) < 4 and far(flat[list(t)]) < 1.06 for t in F]
		edges = {(t[i], t[(i + 1) % len(t)]) for t, o in zip(F, out) if o for i in range(len(t))}
		after = {a: b for a, b in edges if (b, a) not in edges}
		loop = [next(iter(after))]
		while after[loop[-1]] != loop[0]:
			loop.append(after[loop[-1]])
		assert len(loop) == len(after), "the hole round the mouth isn't one loop"
		V, F = [tuple(v) for v in V], [t for t, o in zip(F, out) if not o]

		def skin(u, z):
			h = np.linspace(0.05, 1.3, 626)
			a = u / AXIS_R
			P = from_head(np.stack([h * math.sin(a), AXIS_Y + h * math.cos(a), np.full(len(h), z)], 1))
			return float(h[np.nonzero(self.shut_sdf(P) < 0)[0][-1]])
		ang = (np.arange(n) + 0.5) * TAU / n
		c, s = np.cos(ang), np.sin(ang)
		top = np.sign(s)
		rings, share = [], []
		for k, puff in ((1.0, 0.0), (0.6, 0.004), (0.3, 0.012)):
			u, z = c * (MOUTH_U + 0.1 * k), s * 0.135 * k + top * 0.004
			P = np.array([from_head(on_muzzle(a, lip_z(a) + b, skin(a, lip_z(a) + b) + puff)) for a, b in zip(u, z)])
			rings.append(P)
			share.append(self.jaw_w(P))
		low = np.where(np.abs(c) > 0.985, np.where(top > 0, 0.35, 0.65), top < 0)  # the corners stretch
		for narrow, depth, open_ in ((1.0, 0.0, 0.006), (0.985, 0.03, 0.004), (0.96, 0.085, 0.03), (0.86, 0.17, 0.1), (0.7, 0.4, 0.115)):
			u = c * MOUTH_U * narrow
			z = top * open_ * np.abs(s) ** 0.6
			P = np.array([from_head(on_muzzle(a, lip_z(a) + b, skin(a, lip_z(a)) + 0.004 - depth)) for a, b in zip(u, z)])
			rings.append(P)
			share.append(low)
		ids = []
		for P in rings:
			ids.append(list(range(len(V), len(V) + n)))
			V += [tuple(map(float, p)) for p in P]
		V.append(tuple(map(float, rings[-1].mean(0) - (0, 0.1, 0))))
		share.append([0.5])
		oval = np.stack([c * (MOUTH_U + 0.1), s * 0.135], 1) / (MOUTH_U + 0.1, 0.135)
		new = []
		for a, b in zip(ids, ids[1:]):
			new += [(a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]) for i in range(n)]
		new += [(ids[-1][i], ids[-1][(i + 1) % n], len(V) - 1) for i in range(n)]
		# Between the hole's edge and the outer ring.
		m = len(loop)
		ends = lambda a, k: [(a + i, a + (i + 1) % k) for i in range(k)]
		pts, _, tris, was, _, _ = delaunay_2d_cdt([Vector(p) for p in (*flat[loop], *oval)], ends(0, m) + ends(m, n), [], 1, 1e-7)
		assert len(pts) == m + n, "the hole's edge crosses the lips"
		names = [([*loop, *ids[0]])[w[0]] for w in was]
		tris = [t for t in tris if min(t) < m]  # not those over the lips
		way = lambda t: (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0])
		tris = [tuple(names[i] for i in t[::1 if way([pts[i] for i in t]) > 0 else -1]) for t in tris]
		new += tris
		A = [np.array(V[i]) for i in new[n // 4]]  # a face of the upper skin: it has to look forwards
		if np.cross(A[1] - A[0], A[2] - A[1])[1] < 0:
			new = [f[::-1] for f in new]
		F += new
		w = np.concatenate([self.jaw_w(np.array(V[:ids[0][0]])), *share])
		used = np.zeros(len(V), bool)
		used[[i for t in F for i in t]] = True
		to = np.cumsum(used) - 1
		return [v for v, u in zip(V, used) if u], [tuple(int(to[i]) for i in t) for t in F], list(w[used])

	# -- mesh --
	FINE = ((-0.55, 0.55), (1.45, 2.2), (7.75, 9.05))  # round the face the grid is twice as fine

	def grid(self, lo, hi, a, b):
		"""The planes of the grid along one axis."""
		q = [lo]
		while q[-1] < hi:
			q.append(q[-1] + self.h * (1 - 0.55 * smoothstep(a - 0.2, a, q[-1]) * smoothstep(b + 0.2, b, q[-1])))
		return np.array(q)

	def build_mesh(self):
		"""As in zone6_common, with more triangles kept in the face, hands and feet, the lips and lids drawn anew, and the extras."""
		at = [self.grid(lo, hi, a, b) for lo, hi, (a, b) in zip(self.LO, self.HI, self.FINE)]
		true = lambda Q: np.stack([np.interp(Q[:, i], np.arange(len(at[i])) * self.h, at[i]) for i in range(3)], 1)
		verts, quads = Z.surface_nets(lambda Q: self.sdf(true(Q)), (0, 0, 0), [(len(a) - 1) * self.h for a in at], self.h)
		verts = true(verts)
		verts = Z.laplacian_smooth(verts, quads, 2)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		H = to_head(verts)
		ax, y, z = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		face = smoothstep(0.3, 0.55, y) * smoothstep(-1.2, -1.0, z) * smoothstep(0.62, 0.4, z) * (ax < 0.7)
		nose = smoothstep(0.42, 0.32, ax) * smoothstep(-0.66, -0.56, z) * smoothstep(-0.12, -0.2, z) * (y > 0.6)
		eyes = np.max([smoothstep(4.2, 3.2, _len(verts - e["c"]) / e["r"]) for e in self.eyes.values()], 0)
		ear = smoothstep(0.34, 0.24, _len((np.stack([ax, y, z], 1) - (0.8, 0, 0.02))))
		hands = np.maximum(smoothstep(3.1, 2.9, verts[:, 2]) * (np.abs(verts[:, 0]) > 1.6) * (verts[:, 2] > 2), smoothstep(0.7, 0.5, verts[:, 2]))
		keep = np.max([0.975 * face, 0.994 * nose, 0.985 * eyes, 0.98 * ear, 0.75 * hands, 0.6 * (_len(H) < 1.4)], 0)
		group = ob.vertex_groups.new(name="keep")
		for i, w in enumerate(np.round(1 - keep, 3)):
			group.add([i], float(w), "REPLACE")
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.vertex_group, mod.vertex_group_factor = "keep", 1.0
		mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = True, "X", True
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		V = [tuple(v.co[:2]) + (max(v.co.z, 0.0),) for v in me2.vertices]
		F = [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(ob)
		V = self.snap(V)
		V, F = self.eye_rims(V, F)
		V, F, self.jaw = self.mouth(V, F)
		kind, side = [Z.BODY] * len(V), [""] * len(V)
		self.extra = []

		def join(v, f, k, s):
			n = len(V)
			V.extend(tuple(float(x) for x in p) for p in v)
			F.extend(tuple(n + i for i in q) for q in f)
			kind.extend(k)
			side.extend([s] * len(v))
			self.jaw.extend([0.0] * len(v))
			return n
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			join(ev, ef, ek, s)
		for k, W, v, f in self.extras():
			self.extra.append((join(v, f, [k] * len(v), ""), W))
		self.kind, self.side, self.jaw = np.array(kind), np.array(side), np.array(self.jaw, float)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def snap(self, V):
		"""The corners left in the face go back on to the exact surface, which the smoothing and the thinning have blunted."""
		V = np.array(V)
		H = to_head(V)
		k = np.nonzero((H[:, 1] > 0.5) & (np.abs(H[:, 0]) < 0.6) & (H[:, 2] > -1.1) & (H[:, 2] < 0.4))[0]
		for _ in range(2):
			V[k] -= np.clip(self.shut_sdf(V[k]), -0.012, 0.012)[:, None] * self.normal(V[k], 0.01)
		return [tuple(map(float, v)) for v in V]

	def uv_scale(self, c):
		H = to_head(c)
		if _len(H) < 1.6 and H[1] > 0.25 and H[2] < 0.6:
			return 5.0
		if math.dist((abs(H[0]), H[1], H[2]), (0.8, 0, 0)) < 0.3:
			return 3.4
		if _len(H) < 1.5:
			return 1.8
		if c[2] < 0.6 or (abs(c[0]) > 1.6 and 1.5 < c[2] < 3.2):
			return 2.4
		return 1.0

	def unwrap(self, ob):
		"""unwrap of zone6_common.py; the face is one piece, rolled off the round of the head, so that no seam crosses it."""
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		H = to_head([v.co[:] for v in me.vertices])
		area = lambda q: 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, 0))))
		body = [p for p in me.polygons if self.kind[p.vertices[0]] == Z.BODY]
		k = np.median([math.sqrt(area(np.array([uv[i].uv[:] for i in p.loop_indices])) / p.area) for p in body if p.area > 1e-3])
		co = np.array([v.co[:] for v in me.vertices])
		depth, ray = self.shut_sdf(co), H * (1, 1, 0) - (0, 0.05, 0)
		ray /= np.maximum(_len(ray), 1e-6)[:, None]
		hidden = np.min([self.shut_sdf(co + ray * d) - 0.35 * d for d in (0.04, 0.08, 0.13, 0.19)], 0) < 0  # it would lie over other skin
		for p in me.polygons:
			kind = self.kind[p.vertices[0]]
			c = np.array(p.center[:])
			s = self.EYE_UV[0] if kind == Z.EYE else self.EYE_UV[1] if kind in (Z.LID_UP, Z.LID_LOW) else self.uv_scale(c)
			h, m = H[list(p.vertices)], np.array(p.normal[:])
			out = unit((h[:, 0].mean(), h[:, 1].mean() - 0.05, 0))
			if kind == Z.BODY and h[:, 1].min() > 0.3 and -1.1 < h[:, 2].min() and h[:, 2].max() < 0.5 and m @ out > 0.2 and depth[list(p.vertices)].min() > -0.012 and not hidden[list(p.vertices)].any():
				for i, q in zip(p.loop_indices, h):
					a = math.atan2(q[0], q[1] - 0.05)
					uv[i].uv = (k * s * 0.68 * a + 20, k * s * q[2] + 20)
				continue
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- the coat --
	STRIP = 0.76  # the skin's share of the texture's height; the drawn locks lie above it
	TONES, DRAWN = 16, 5  # colours and drawings of locks in that strip: DRAWN rows of TONES
	LOCKS, GAP = 1560, 0.88  # at most so many locks; GAP: how far apart

	@staticmethod
	def bare(H):
		"""How far a point of the head lies inside the bare face (studs, seen from the front); below 0 it has hair."""
		half = np.interp(H[:, 2], (-1.07, -1.0, -0.86, -0.68, -0.45, -0.25, 0.0, 0.12, 0.22, 0.3), (0.0, 0.14, 0.36, 0.46, 0.47, 0.45, 0.49, 0.48, 0.3, 0.0))
		return np.where(H[:, 1] > 0.25, half - np.abs(H[:, 0]), -1.0) - 0.05 * (np.abs(H[:, 2] + 0.36) > 0.68)

	def lie(self, P, N, region):
		"""The way the hair lies: over the crown and back, down the cheeks and the body."""
		x, y, z = P.T
		side = np.tanh(1.7 * x)
		D = np.stack([0.35 * side, np.where(N[:, 1] > 0, 0.1, -0.25), np.full(len(P), -1.0)], 1)
		limb = np.isin(region, ["arm", "leg", "hand", "foot"])
		D[limb] = np.stack([0 * x, np.full(len(P), -0.22), np.full(len(P), -1.0)], 1)[limb]
		H = to_head(P)
		h = np.isin(region, ["head", "face", "chin", "nose", "ear"]) | ((region == "neck") & (H[:, 2] > 0.1))
		up = smoothstep(-0.05, 0.3, H[:, 2])
		D[h] = (np.stack([0.4 * x, -np.ones(len(P)), 0.5 * H[:, 1]], 1) * up[:, None]
			+ np.stack([0.55 * side, np.full(len(P), -0.35), np.full(len(P), -0.9)], 1) * (1 - up)[:, None])[h]
		D[h & (H[:, 1] > 0.3) & (H[:, 2] < -0.8)] = (0, 0.12, -1)
		return D / np.maximum(_len(D), 1e-6)[:, None]

	def sites(self, P, N):
		"""(chance, length, lie) of a lock of hair at points on the skin."""
		region = self.regions(P)
		x, y, z = P.T
		H = to_head(P)
		on = lambda *r: np.isin(region, r)
		fwd = smoothstep(0.1, 0.7, N[:, 1])
		L = np.zeros(len(P))
		flank = smoothstep(0.35, 0.85, np.abs(N[:, 0]))
		L = np.where(on("torso"), 1.05 - 0.4 * fwd * smoothstep(5.0, 6.0, z) + 0.25 * flank, L)
		L = np.where(on("neck"), 0.95, L)
		L = np.where(on("arm"), 1.05 + 0.5 * smoothstep(5.6, 4.6, z) * smoothstep(0.2, -0.6, N[:, 1]), L)
		L = np.where(on("leg"), 1.15 - 0.1 * smoothstep(2.4, 1.0, z), L)
		# The head: short from the brow, longer over the crown and down the cheeks; a short beard.
		edge = -self.bare(H)
		head = on("head", "face", "chin", "nose") | (on("neck") & (H[:, 2] > 0.1))
		grown = np.minimum(np.where(H[:, 1] > 0.25, edge, 1), 0.6 - 0.9 * np.minimum(H[:, 1], 0.6))
		LH = 0.27 + 0.34 * smoothstep(0.0, 0.5, grown) + 0.18 * smoothstep(0.1, -0.5, H[:, 2]) * smoothstep(0, 0.3, grown)
		LH = np.where((H[:, 1] > 0.25) & (H[:, 2] < -0.7), 0.34 + 0.16 * smoothstep(-0.85, -1.05, H[:, 2]), LH)
		L = np.where(head, np.where(edge > 0.0, LH, 0), L)
		# Nothing may brush the ground, nor bury the hands and feet.
		floor = np.where(on("arm"), 2.8, np.where(on("leg"), 0.4, 0.6))
		back = on("hand") & (np.abs(x) > 2.14) & (z > 2.88)
		instep = on("foot") & (N[:, 2] > 0.45) & (y < LEG["ground"][1] + 0.15) & (z > 0.2) & (np.abs(np.abs(x) - LEG["ground"][0]) < 0.24)
		L = np.where(on("hand", "foot"), np.where(back | instep, 0.28, 0), L)
		floor = np.where(on("hand"), 2.5, np.where(on("foot"), 0.02, floor))
		L = np.minimum(L, (z - floor) / 0.85)
		chance = (L > np.where(head, 0.12, 0.16)) * np.clip(0.105 / np.maximum(L * (0.1 + 0.115 * L), 0.05), 0.2, 1)
		chance *= self.shut_sdf(P + N * 0.12) > 0.045  # not deep in a fold
		for e in self.eyes.values():
			chance *= _len(P - e["c"]) > 3.6 * e["r"]
		chance *= _len((H - (0, 0.0, 0.02)) * (0, 1, 1)) + 9 * (np.abs(H[:, 0]) < 0.64) > 0.25  # clear of the ears
		return chance, np.maximum(L, 0.12), self.lie(P, N, region)

	def normal(self, P, h=0.03):
		g = np.stack([self.shut_sdf(P + e) - self.shut_sdf(P - e) for e in np.eye(3) * h], 1)
		return g / np.maximum(_len(g), 1e-6)[:, None]

	def rasterize(self, ob, res):
		"""The skin goes into the lower part of the texture; then the hair is grown."""
		for c in ob.data.uv_layers.active.data:
			c.uv = (c.uv[0], c.uv[1] * self.STRIP)
		raster = super().rasterize(ob, res)
		self.roots = np.array([v.co[:] for v in ob.data.vertices])
		self.tones = np.full((self.TONES, 3 * len(self.VARIANTS)), 0.5)
		self.locks(ob, self.roots)
		return raster

	def smooth_normals(self, me, P0):
		"""The light on the face is that of the exact shape, not of its triangles; round the eyes and lips the mesh's own."""
		m = np.array([c.vector[:] for c in me.corner_normals])
		H, d = to_head(P0), np.abs(self.shut_sdf(P0))
		u = mouth_u(H)
		k = (self.kind == Z.BODY) * smoothstep(0.3, 0.5, H[:, 1]) * smoothstep(0.02, 0.008, d) * (np.abs(H[:, 0]) < 0.7) * (H[:, 2] < 0.6) * (H[:, 2] > -1.2)
		k = k * np.maximum(smoothstep(0.03, 0.08, np.abs(H[:, 2] - lip_z(u))), smoothstep(MOUTH_U, MOUTH_U + 0.08, np.abs(u)))
		for e in self.eyes.values():
			k = k * smoothstep(1.7, 2.4, _len(P0 - e["c"]) / e["r"])
		at = np.array([q.vertex_index for q in me.loops])
		m = m + k[at, None] * (self.normal(P0, 0.012)[at] - m)
		return [tuple(map(float, v)) for v in m / _len(m)[:, None]]

	def locks(self, ob, P0):
		"""Grows the coat, as in megatherium.py: slim locks of long hair that hang over the roots of the locks below them. Each is
		a ribbon with a bend, split into two or three thin tips of uneven length; the light on it is that of the body under it."""
		me = ob.data
		rng = np.random.default_rng(11)
		on_head = lambda P: _len(to_head(P) - (0, -0.1, 0)) < 1.35

		def spaced(P, N):
			"""As sites, but with the room a lock needs in place of its length."""
			chance, L, D = self.sites(P, N)
			region = self.regions(P)
			room = np.where(L < 0.62, 0.085 + 0.17 * L, 0.19 + 0.045 * L)
			return chance, room * np.select([on_head(P), np.isin(region, ["hand", "foot"])], [0.56, 0.8], 1.04) * (1 - 0.3 * smoothstep(0.2, 0.7, N[:, 2]) * (P[:, 2] > 5)), D
		S = fur_tufts.spread(me, self.kind == Z.BODY, self.LOCKS, spaced, rng, self.GAP)
		P, N = S["P"], S["N"]
		_, L, D = self.sites(P, N)
		n = len(P)
		L = L * rng.uniform(0.72, 1.22, n)
		region, head, H = self.regions(P), on_head(P), to_head(P)
		wave = np.stack([noise(P, 0.9, k) - 0.5 for k in (1, 2, 3)], 1)  # neighbours lean the same way
		D = D + 0.4 * wave + rng.normal(0, 0.06, (n, 3))
		steps = 12
		rise = np.where(head, 0.015 + 0.09 * L * rng.random(n), 0.03 + 0.1 * rng.random(n) ** 1.5 * np.minimum(L, 1.2))  # how far the end stands off
		me.calc_loop_triangles()
		tree = BVHTree.FromPolygons([tuple(q) for q in P0], [t.vertices[:] for t in me.loop_triangles])

		def over(p):
			"""Height over the skin: over the coarse mesh where that lies higher than the true shape."""
			d = self.shut_sdf(p)
			for i, q in enumerate(p):
				if d[i] < 0.4:
					c, m, _, _ = tree.find_nearest(Vector(q))
					d[i] = min(d[i], (Vector(q) - c).dot(m))
			return d
		weight = np.where(head, 0.5 * smoothstep(0.35, -0.2, H[:, 2]), 1.0)  # how soon it hangs
		curl, bow = rng.uniform(0, TAU, n), rng.uniform(0.0, 0.22, n)
		p, g = P.copy(), N.copy()
		pts, nrm = [P - np.where(head, 0.015, 0.04)[:, None] * N], [N]
		for i in range(1, steps + 1):
			k = i / steps
			d = D - np.sum(D * g, 1)[:, None] * g
			d = d / np.maximum(_len(d), 0.3)[:, None]
			d = d + np.array((0, 0, -1.0)) * (weight * (0.25 + 0.9 * k))[:, None]
			d /= np.maximum(_len(d), 1e-6)[:, None]
			d = d + np.cross(g, d) * (bow * np.sin(curl + 4.5 * k))[:, None]
			p = p + d * (L / steps)[:, None]
			f, h = over(p), rise * min(1.0, 1.6 * k) ** 0.8
			q = self.normal(p)
			p = p + q * (np.maximum(h - f, 0) - np.maximum(f - h, 0) * np.clip(1.4 * q[:, 2] + 0.2, 0, 0.9))[:, None]
			g = q * 0.5 + g * 0.5
			g /= _len(g)[:, None]
			pts.append(p)
			nrm.append(g)
		pts, nrm = np.array(pts), np.array(nrm)  # step, lock, xyz
		pts[..., 2] = np.maximum(pts[..., 2], 0.08)
		wide = np.select([head, np.isin(region, ["hand", "foot"])], [0.045 + 0.09 * L, 0.06 + 0.12 * L], 0.18 + 0.09 * L) * rng.uniform(0.75, 1.25, n)
		three = (rng.random(n) < 0.3) & (L > 0.5) & ~head
		wide = np.where(three, 1.3 * wide, wide)
		V, U, G = [], [], []
		J, one = np.arange(n), np.ones(n)

		def at(step, across, up=0.0):
			i = np.clip(step * one, 0, steps)
			a, b = np.floor(i).astype(int), np.minimum(np.floor(i).astype(int) + 1, steps)
			f = (i - a)[:, None]
			c = pts[a, J] * (1 - f) + pts[b, J] * f
			m = nrm[np.round(i).astype(int), J]
			d = pts[np.minimum(a + 1, steps), J] - pts[np.maximum(a - 1, 0), J]
			s = np.cross(m, d)
			s /= np.maximum(_len(s), 1e-6)[:, None]
			V.append(c + s * (across * wide)[:, None] + m * (up * wide)[:, None])
			U.append(np.stack([i / steps, np.clip(across, -0.5, 0.5) + 0.5], 1))
			w = 0.35 * m + 0.65 * N + s * (0.22 * across)[:, None]
			G.append(w / _len(w)[:, None])
		split = rng.uniform(4.6, 6.4, n)
		# Where the straight run between two bends would cut through a round back, both ends are lifted.
		half = lambda i: pts[np.round(i).astype(int), J]
		low1 = np.maximum(0, 0.02 - over(0.5 * (half(0 * one) + half(split))))
		low2 = np.maximum(0, 0.02 - over(0.5 * (half(split) + half(steps * one)) + nrm[6] * low1[:, None]))
		k = np.arange(steps + 1)[:, None] / split
		pts = pts + nrm * (np.minimum(low1, 0.08) * np.interp(k, (0, 1, 2), (0.3, 1.7, 1.0)) + np.minimum(low2, 0.06) * np.interp(k, (0, 1, 2), (0, 1.1, 1.0)))[..., None]
		at(0, 0 * one)
		for a, b in ((-0.5, -0.5), (rng.uniform(-0.12, 0.12, n), rng.uniform(-0.22, -0.12, n)), (0.5, rng.uniform(0.12, 0.22, n)), (0.5, 0.5)):
			at(split + rng.uniform(-0.5, 0.5, n), np.where(three, b, a) * one, np.where(np.abs(np.where(three, b, a)) < 0.4, 0.07, 0.0))
		tips = rng.uniform(0.72, 1.0, (n, 3))
		tips[J, rng.integers(0, 2, n)] = 1.0
		for i, (a, b) in enumerate(((-0.2, -0.34), (0.22, 0.02), (0.22, 0.34))):
			at(steps * tips[:, i], (np.where(three, b, a) + rng.uniform(-0.2, 0.2, n)) * one)
		V, U, G = np.stack(V, 1), np.stack(U, 1), np.stack(G, 1)  # lock, 8 vertices
		F2 = [(0, 2, 1), (0, 3, 2), (1, 2, 5), (2, 3, 6)]
		F3 = [(0, 2, 1), (0, 3, 2), (0, 4, 3), (1, 2, 5), (2, 3, 6), (3, 4, 7)]
		if np.einsum("ij,ij->i", np.cross(V[:, 2] - V[:, 0], V[:, 1] - V[:, 0]), nrm[2]).sum() < 0:
			F2, F3 = [f[::-1] for f in F2], [f[::-1] for f in F3]
		# Each lock takes one of a few tones (found among the colours of the coat, over all variants) and one drawing.
		C = np.concatenate([self.tint(P, N, region, v) for v in self.VARIANTS], 1)
		self.tone, self.tones = self.cluster(C, self.TONES)
		cell = self.tone + self.TONES * rng.integers(0, self.DRAWN, n)
		col, row = cell % self.TONES, cell // self.TONES
		pad = 0.08
		tu = (col[:, None] + pad / 2 + (1 - pad) * U[..., 0]) / self.TONES
		share = np.clip(wide / 0.42, 0.25, 0.86)  # hairs equally thick on all: a slim lock shows a part of the drawing
		start = 0.07 + (0.86 - share) * rng.random(n)
		tv = self.STRIP + 0.004 + (0.996 - self.STRIP) * (row[:, None] + start[:, None] + share[:, None] * U[..., 1]) / self.DRAWN
		used = [np.unique(F3 if q else F2) for q in three]
		base = len(P0)
		uvd = me.uv_layers.active.data
		polys = [tuple(q.vertices) for q in me.polygons]
		uvs = [tuple(uvd[i].uv) for q in me.polygons for i in q.loop_indices]
		normals = self.smooth_normals(me, P0)
		verts, roots, m = [], [], base
		for i in range(n):
			new_i = {int(j): m + k for k, j in enumerate(used[i])}
			verts += [tuple(V[i, j]) for j in new_i]
			roots += [P[i]] * len(new_i)
			m += len(new_i)
			for f in F3 if three[i] else F2:
				polys.append(tuple(new_i[j] for j in f))
				uvs += [(tu[i, j], tv[i, j]) for j in f]
				normals += [tuple(G[i, j]) for j in f]
		new = bpy.data.meshes.new("Body")
		new.from_pydata(P0.tolist() + verts, [], polys)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(normals)
		ob.data = new
		self.roots = np.concatenate([P0, np.array(roots)])
		more = len(verts)
		self.jaw = np.append(self.jaw, np.repeat(self.jaw_w(P), [len(u) for u in used]))
		self.kind, self.side = np.append(self.kind, np.zeros(more, int)), np.append(self.side, np.full(more, ""))
		z = np.array(verts)[:, 2]
		print(f"{self.SPECIES}: {n} locks of hair, {4 * n + 2 * three.sum()} triangles, lowest {z.min():.2f}, highest {z.max():.2f}")

	def skin(self, ob, arm):
		"""Each lock moves with the skin at its root; the jaw, tongue, teeth and fingers go to their own bones."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		with np.errstate(invalid="ignore"):
			super().skin(ob, arm)
		me.vertices.foreach_set("co", co.ravel())
		me.update()
		G = ob.vertex_groups
		# Below the armpit nothing of an arm goes with the body, and nothing of the body with an arm.
		low = np.nonzero((self.kind == Z.BODY) & (self.roots[:, 2] < 5.9))[0]
		near = np.min([p.sdf(self.roots[low]) for p in self.PARTS if p.region in ("arm", "hand")], 0)
		for i, arm in zip(low, near < 0.08):
			has = {g.group: G[g.group].name for g in me.vertices[int(i)].groups}
			for k in [k for k, n in has.items() if n.startswith("LegF") != arm]:
				G[k].remove([int(i)])
			if arm and not any(n.startswith("LegF") for n in has.values()):
				G["LegFR_Lower" if self.roots[i, 0] > 0 else "LegFL_Lower"].add([int(i)], 1.0, "REPLACE")
		for i in np.nonzero((self.jaw > 0.01) & (self.kind == Z.BODY))[0]:
			w, i = float(self.jaw[i]), int(i)
			for g in sorted(me.vertices[i].groups, key=lambda g: -g.weight):
				kept = g.weight * (1 - w)
				if kept < 0.01:
					G[g.group].remove([i])
				else:
					G[g.group].add([i], kept, "REPLACE")
			G["Jaw"].add([i], w, "REPLACE")
		for n, W in self.extra:
			for b, w in W.items():
				for i, v in enumerate(w):
					if v > 0.01:
						G[b].add([n + i], float(v), "REPLACE")

	# -- colour --
	# tip: the hair where it catches the light, low: in the shade of the body, warm: a breath of colour on the crown and back,
	# root: what the roots of the hair keep of the tip's colour.
	COATS = {
		"Snow": dict(tip=rgb(243, 236, 231), low=rgb(228, 221, 219), warm=rgb(246, 239, 230), root=(0.82, 0.81, 0.835),
			skin=rgb(122, 116, 119), light=rgb(176, 168, 168), dark=rgb(48, 43, 47), nail=rgb(70, 65, 68), iris=rgb(74, 44, 26)),
		"Smoke": dict(tip=rgb(140, 143, 151), low=rgb(98, 101, 111), warm=rgb(164, 163, 166), root=(0.44, 0.46, 0.52),
			skin=rgb(72, 72, 79), light=rgb(122, 122, 129), dark=rgb(28, 27, 32), nail=rgb(44, 43, 48), iris=rgb(64, 38, 23)),
		"Rust": dict(tip=rgb(188, 92, 42), low=rgb(140, 60, 28), warm=rgb(208, 112, 52), root=(0.46, 0.4, 0.42),
			skin=rgb(80, 66, 64), light=rgb(134, 112, 105), dark=rgb(30, 23, 25), nail=rgb(52, 42, 40), iris=rgb(70, 38, 21)),
		"Ice": dict(tip=rgb(176, 208, 236), low=rgb(112, 156, 204), warm=rgb(214, 232, 246), root=(0.42, 0.56, 0.74),
			skin=rgb(74, 88, 110), light=rgb(126, 144, 168), dark=rgb(28, 34, 48), nail=rgb(48, 57, 74), iris=rgb(58, 40, 30)),
	}

	def tint(self, P, N, region, variant):
		"""The colour of the hair's tips at points on the body, in broad soft fields."""
		C = self.COATS[variant]
		x, y, z = P.T
		c = np.tile(C["tip"], (len(P), 1))
		wob = 0.6 * (fbm(P, 0.8, 2, 3) - 0.5)
		limb = np.isin(region, ["arm", "leg", "hand", "foot"])
		c = mix(c, C["low"], 0.75 * smoothstep(5.2, 3.6, z + wob) * (limb & (z > 2.6) & (np.abs(x) > 1.5)))
		c = mix(c, C["low"], 0.8 * smoothstep(3.4, 1.2, z + wob))
		c = mix(c, C["low"], 0.55 * smoothstep(0.2, 0.9, N[:, 1]) * smoothstep(7.6, 7.0, z) * ~limb)
		c = mix(c, C["warm"], 0.8 * smoothstep(7.4, 9.2, z + wob))
		return c * (1 + 0.13 * (fbm(P, 1.3, 2, 8) - 0.5))[:, None]

	def creases(self, H):
		"""Depth (0..1) of the wrinkles of the face and the lips, a function of the place alone."""
		ax, z, u = np.abs(H[:, 0]), H[:, 2], mouth_u(H)
		wob = 0.03 * (noise(H, 6, 2) - 0.5) + 0.014 * (noise(H, 17, 4) - 0.5)
		cut = lambda d, w: np.exp(-(d / w) ** 2)
		front = smoothstep(0.35, 0.5, H[:, 1])
		h = 0.0
		# Round the eye: the fold of the upper lid, a soft bag below, two short lines outside.
		ex, ez = ax - EYE_X, z - EYE_Z
		rho, a = np.hypot(ex / 1.12, ez / 0.86) + wob, np.degrees(np.arctan2(ez, ex))
		under = lambda a0, a1: smoothstep(a0 - 25, a0, a) * smoothstep(a1 + 25, a1, a)
		h = h + 0.7 * cut(rho - 0.13, 0.009) * under(25, 155)
		for r, k, a0, a1 in ((0.15 + 0.012 * np.cos(np.radians(a + 60)), 0.6, -155, -25), (0.215 - 0.02 * np.cos(np.radians(a + 130)), 0.38, -140, -60)):
			h = h + k * cut(rho - r, 0.011) * under(a0, a1)
		for q in (-20, 6):
			h = h + 0.3 * cut((a - q + 60 * wob) / 57 * rho, 0.008) * smoothstep(0.15, 0.18, rho) * smoothstep(0.27, 0.2, rho) * (ex > 0)
		# Between the eyes: two short lines that slope to the middle.
		for z0, k in ((0.03, 0.5), (-0.045, 0.35)):
			h = h + k * cut(z - z0 - 0.32 * ax + wob, 0.009) * smoothstep(0.115, 0.05, ax)
		# Folds that arch from the bridge round the wing of the nose and down beside the mouth.
		for off, k in ((0.0, 0.9), (0.062, 0.4)):
			d, t = polyline(ax - off + wob, z - 0.55 * off, ((0.105, -0.2), (0.225, -0.265), (0.3, -0.38), (0.315, -0.5), (0.375, -0.62)))
			h = h + k * cut(d, 0.012) * smoothstep(0.0, 0.12, t) * smoothstep(1.0, 0.7, t)
		# The groove over the tip of the nose and down to the lip; fine upright lines on the lips; one crease under the mouth.
		h = h + 0.55 * cut(H[:, 0], 0.012) * smoothstep(-0.24, -0.3, z) * smoothstep(-0.46, -0.4, z)
		h = h + 0.4 * cut(H[:, 0], 0.02) * smoothstep(-0.48, -0.53, z) * smoothstep(-0.7, -0.64, z)
		seam = z - lip_z(u)
		h = h + 0.32 * smoothstep(0.62, 0.8, noise(np.stack([u * 24, np.zeros(len(u)), seam * 2.5], 1), 1.0, 5)) * smoothstep(0.12, 0.03, np.abs(seam)) * (np.abs(u) < MOUTH_U)
		h = h + 0.5 * cut(seam + 0.135 + 0.3 * u * u + wob, 0.013) * smoothstep(0.32, 0.18, np.abs(u))
		# Across the bar of the brow.
		for i in range(2):
			h = h + 0.3 * cut(z - 0.17 - 0.06 * i + 1.6 * wob + 0.25 * np.maximum(ax - 0.25, 0), 0.007) * smoothstep(0.42, 0.3, ax)
		# Leather: a net of very fine folds.
		h = h + 0.2 * folds(H, (0.2, 0.1, 1.0), 13, 3) + 0.16 * folds(H, (1.0, 0.2, 0.35), 15, 8)
		return h * front * (0.35 + 0.95 * smoothstep(0.3, 0.62, noise(H, 5.5, 12)))

	def short_hair(self, P, N, lie):
		"""The hair of the head: fine single hairs in thin wisps, smeared in steps short enough to leave no weave."""
		T = along(lie, N)
		bend = noise(P, 2.5, 7)[:, None] - 0.5
		T = along(T + 0.7 * bend * np.cross(N, T), N)
		return sum(k * strands(P, T, f, length, seed, 2 * round(f * length) + 1)
			for k, f, length, seed in ((0.4, 90, 0.13, 2), (0.35, 42, 0.24, 4), (0.25, 17, 0.36, 9)))

	def detail(self, P, N, region):
		"""Hairs, shade of the body's own hollows, and light and depth of the wrinkles: the same for every coat."""
		if getattr(self, "_detail", (0,))[0] != len(P):
			H = to_head(P)
			lie = self.lie(P, N, region)
			hair = np.where(_len(H) < 1.6, self.short_hair(P, N, lie), fur(P, N, lie, 16, 0.5, 1)) * 2 - 1
			near = (_len(H) < 1.4) & (H[:, 1] > 0.3)
			lit, deep = np.zeros(len(P)), np.zeros(len(P))
			if near.any():
				T = along((0.0, 0.3, 1.0), N[near])
				deep[near] = self.creases(H[near])
				lit[near] = self.creases(H[near] + T * 0.011) - self.creases(H[near] - T * 0.011)
			self._detail = len(P), hair, self.occlusion(P, N, (0.05, 0.14, 0.32)), lit, deep
		return self._detail[1:]

	def leather(self, P, N, C, crease):
		"""Bare skin: matte, a little lighter where it faces up, clouded, dark in the hollows."""
		c = np.tile(C["skin"], (len(P), 1))
		c = mix(c, C["light"], 0.55 * smoothstep(0.0, 0.9, N[:, 2]))
		c = c * (1 + 0.2 * (fbm(P, 6, 3, 4) - 0.5) + 0.12 * (fbm(P, 28, 2, 6) - 0.5))[:, None]
		return mix(c, C["dark"], np.clip(0.95 * crease, 0, 0.9))

	def paint(self, P, N, region, variant):
		C, kinds = self.COATS[variant], self.kinds
		H = to_head(P)
		ax, hy, hz, u = np.abs(H[:, 0]), H[:, 1], H[:, 2], mouth_u(H)
		hair, crease, lit, deep = self.detail(P, N, region)
		on = lambda *r: np.isin(region, r)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((np.stack([ax, hy, hz], 1) - np.array(c)) / np.array(r)))
		# The undercoat lies in the shade of the locks.
		tint = self.tint(P, N, region, variant)
		near = _len(H) < 1.5
		depth = 0.7 - 0.45 * smoothstep(1.7, 1.2, _len(H))[:, None]
		col = tint * (1 - depth * (1 - np.array(C["root"])))
		col = col * ((1 - 0.4 * crease) * (1 + np.where(near, 0.55, 0.3) * hair))[:, None]
		skin = self.leather(P, N, C, crease)
		# The bare face, the hair closing in along a ragged edge.
		face = on("face", "nose", "chin", "head") * smoothstep(-0.025, 0.035, self.bare(H) + 0.01 + 0.06 * hair)
		fc = skin
		fc = mix(fc, C["light"], 0.5 * soft((0.0, 0.9, 0.3), (0.45, 0.25, 0.075), 0.6))  # light on the brow,
		fc = mix(fc, C["light"], 0.4 * soft((0.38, 0.72, -0.16), (0.13, 0.15, 0.07), 0.7))  # the cheekbones
		fc = mix(fc, C["light"], 0.4 * soft((0.13, 0.95, -0.34), (0.13, 0.15, 0.08), 0.6))  # and the wings of the nose
		fc = mix(fc, C["light"], 0.3 * soft((0.0, 1.1, -0.6), (0.33, 0.25, 0.07), 0.7))
		fc = mix(fc, C["dark"], 0.62 * soft((EYE_X, 0.75, EYE_Z + 0.035), (0.17, 0.2, 0.105), 0.45))  # deep sockets
		fc = mix(fc, C["dark"], 0.45 * soft((0.0, 0.8, 0.07), (0.1, 0.2, 0.05), 0.6))
		fc = np.clip(fc * (1 + 0.42 * lit)[:, None], 0, 1)
		fc = mix(fc, C["dark"], np.clip(0.45 * deep, 0, 0.7))
		q = _len((np.stack([ax, hz], 1) - (0.092, -0.42)) @ rot_x(24)[1:, 1:] / (0.074, 0.046))
		hole = smoothstep(1.12, 0.8, q) * (hy > 0.85) * on("nose", "face")
		fc = mix(fc, C["light"], 0.3 * smoothstep(0.4, 0.1, np.abs(q - 1.5)) * (hy > 0.85) * smoothstep(-0.2, 0.3, N[:, 2]))
		fc = mix(fc, C["dark"] * 0.45, hole)
		for e in self.eyes.values():  # the bare edge of the lids
			mine = (np.sign(P[:, 0]) == e["sx"]) & (_len(P - e["c"]) < 3 * e["r"])
			_, _, d, rho = self.eye_plane(P[mine], e)
			fc[mine] = mix(fc[mine], C["dark"] * 0.8, 0.9 * smoothstep(1.3, 1.12, np.where(d > 0, rho, 9)))
		seam = np.abs(hz - lip_z(u))
		at_lips = (np.abs(u) < MOUTH_U + 0.03) & (hy > 0.5)
		fc = mix(fc, C["dark"], 0.45 * smoothstep(0.045, 0.015, seam) * at_lips)
		fc = mix(fc, C["dark"] * 0.6, 0.9 * smoothstep(0.014, 0.006, seam) * at_lips * smoothstep(MOUTH_U + 0.03, MOUTH_U - 0.02, np.abs(u)))
		col = mix(col, fc, face)
		bare = sd_ellipsoid(np.stack([ax, hy, hz], 1), (0.8, -0.03, 0.02), (0.06, 0.125, 0.18), rot_z(32) @ rot_x(-8))
		ear = smoothstep(0.045, 0.01, bare + 0.012 * hair) * smoothstep(0.7, 0.8, ax + 0.03 * hair)
		bowl = smoothstep(1.25, 0.6, _len((H[:, 1:] - (0.02, 0.02)) / (0.085, 0.13)))
		skin = mix(skin, C["light"], 0.5 * smoothstep(0.9, 1.3, _len((H[:, 1:] - (0.02, 0.02)) / (0.085, 0.13))))  # the rolled rim
		col = mix(col, mix(skin, C["dark"], 0.7 * bowl), ear)
		# Palms and soles, and the backs of hand and foot under thin hair.
		paw = np.maximum(on("hand") * smoothstep(3.2, 3.02, P[:, 2] + 0.05 * hair), on("foot") * smoothstep(0.52, 0.4, P[:, 2] + 0.04 * hair))
		wrinkle = folds(P, (0, 0.25, 1), 8, 6)
		col = mix(col, mix(skin, C["dark"], 0.3 * wrinkle), paw)
		k = kinds == HAND
		if k.any():
			col[k] = self.paint_digits(P[k], N[k], C)
		k = kinds == NAIL
		if k.any():
			streak = noise(P[k] * (1, np.where(P[k][:, 2] > 1.5, 1, 0.1).mean(), 1), 40, 3) - 0.5
			col[k] = C["nail"] * (1.0 + 0.35 * smoothstep(0.5, 1.0, np.abs(N[k]).max(1)) + 0.14 * streak)[:, None]
		# Inside the mouth: dark lips, then the palate and the floor.
		m = (kinds == Z.BODY) & near & (hy > 0.1) & (seam < 0.15) & (np.abs(u) < MOUTH_U)
		if m.any():
			inside = -self.shut_sdf(P[m])
			c = mix(col[m], C["dark"], smoothstep(0.014, 0.03, inside))
			c = mix(c, rgb(140, 66, 66), smoothstep(0.05, 0.1, inside))
			col[m] = mix(c, rgb(64, 24, 28), smoothstep(0.62, 0.42, hy[m]) * smoothstep(0.05, 0.1, inside))
		k = kinds == TONGUE
		col[k] = rgb(196, 104, 108) * (0.92 + 0.1 * N[k, 2] - 0.16 * smoothstep(0.03, 0.005, ax[k]))[:, None]
		k = kinds == TOOTH
		gum = smoothstep(0.045, 0.06, np.abs(hz[k] - MOUTH_Z - np.where(hz[k] > MOUTH_Z, 0.02, -0.035)))
		line = np.abs((np.arctan2(H[k, 0] / 0.8, hy[k] - AXIS_Y - 0.05) / math.radians(10.33) + 0.5) % 1 - 0.5)
		col[k] = mix(mix(rgb(230, 219, 194), rgb(168, 146, 118), 0.5 * smoothstep(0.07, 0.02, line)), rgb(130, 62, 62), gum)
		return col

	def paint_digits(self, P, N, C):
		"""Fingers and toes: dark leather with creases over the joints."""
		c = np.tile(C["skin"], (len(P), 1))
		Q = np.abs(P) * (1, 0, 0) + P * (0, 1, 1)
		M = N * np.stack([np.sign(P[:, 0]), np.ones(len(P)), np.ones(len(P))], 1)
		best, foot = np.full(len(P), 9.0), P[:, 2] < 1.5
		t, face = np.zeros(len(P)), np.zeros(len(P))
		for name, pts, radii, back in digits():
			d, seg, s = sd_polyline(Q, pts, np.asarray(radii), margin=0.5)
			near = d < best
			best = np.where(near, d, best)
			n = len(pts) - 1
			t = np.where(near, (seg + s) / n, t)
			axis = np.gradient(pts, axis=0)[-1]
			b = unit(back - back @ unit(axis) * unit(axis)) if "toe" not in name else unit(back)
			face = np.where(near, M @ b, face)
		c = mix(c, C["light"], 0.4 * smoothstep(0.2, 1.0, N[:, 2]))
		c = c * (1 + 0.2 * (fbm(P, 6, 3, 4) - 0.5) + 0.14 * (fbm(P, 26, 2, 6) - 0.5))[:, None]
		for at in (np.where(foot, 0.3, 0.286), np.where(foot, 9.0, 0.571)):  # over the joints
			for k in (-0.03, 0.0, 0.024):
				bend = t - at - k + 0.05 * (noise(P, 9, 3 + 40 * k) - 0.5)
				c = mix(c, C["dark"], 0.3 * smoothstep(0.012, 0.002, np.abs(bend)) * smoothstep(-0.2, 0.4, face))
		return mix(c, C["dark"], 0.35 * smoothstep(-0.3, -0.9, face))

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.kinds = K[K != Z.EYE]
		img = super().paint_all(raster, variant)
		return self.paint_locks(img, variant)

	def paint_locks(self, img, variant):
		"""The drawn locks: single hairs, from cool shade at the root to bright tips."""
		res, root = len(img), np.array(self.COATS[variant]["root"])
		y0 = int(res * self.STRIP) + 1
		i = self.VARIANTS.index(variant)
		rng = np.random.default_rng(4)
		h, w = (res - y0) / self.DRAWN, res // self.TONES
		for r in range(self.DRAWN):
			a, b = y0 + round(r * h), y0 + round((r + 1) * h)
			v, u = (np.arange(a, b) + 0.5 - a) / (b - a), (np.arange(w) + 0.5) / w
			U, V = np.meshgrid(u, v)
			tone = np.zeros_like(U)
			for amp, count in ((0.25, 6), (0.5, 15), (0.6, 30)):  # strands, then hairs, gently waving together
				ph = rng.uniform(0, TAU, 3)
				q = V * count + 0.05 * count * np.sin(2.4 * U + ph[0]) + 0.02 * count * np.sin(6 * U + ph[1])
				j = np.floor(q).astype(int)
				rnd = rng.uniform(-1, 1, 64)
				g = q - j
				tone += amp * (rnd[j % 64] * (1 - g) + rnd[(j + 1) % 64] * g) * 1.5
			grown = np.clip(0.12 + 0.88 * smoothstep(-0.05, 0.62, U + 0.16 * tone) + 0.16 * np.minimum(tone, 0.3) - 0.1 * np.maximum(-tone, 0), 0, 1)
			for t in range(self.TONES):
				c = self.tones[t, 3 * i:3 * i + 3]
				img[a:b, t * w:(t + 1) * w] = np.clip(mix(c * root, c * (0.985, 1.01, 1.0, 0.97, 1.02)[r], grown) * (1 + 0.1 * tone)[..., None], 0, 1)
		return img

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(super().eye_look(variant), iris=C["iris"], pupil=19, ball=C["iris"] * 0.45, lid_rgb=C["skin"] * 0.68)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		z = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # starts at 0
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def ears(a):
			b["EarL"], b["EarR"] = (Rx(a), None), (Rx(a), None)

		def grip(L, R=None):
			"""Curls the fingers (degrees; below 0 it spreads them)."""
			for k, sx, a in (("L", -1, L), ("R", 1, L if R is None else R)):
				b[f"LegF{k}_Fingers"] = (Ry(sx * a), None)
				b[f"LegF{k}_Tips"] = (Ry(sx * a * 0.9), None)
				b[f"LegF{k}_Thumb"] = (Ry(sx * a * 0.3) @ Rx(-0.25 * a), None)
		if clip == "Idle":
			br = s(2)
			b["Hips"] = (Ry(1.2 * s(1)), v(0.09 * s(1), 0, -0.03))
			b["Spine"] = (Ry(-0.7 * s(1)) @ Rx(0.7 * br), v(0, 0, 0.012 * br))
			b["Chest"] = (Ry(-0.6 * s(1)) @ Rx(0.9 * br), v(0, 0.012 * br, 0.03 * br))
			b["Neck"] = (Rz(9 * s(1)) @ Rx(-0.8 * br), None)
			b["Head"] = (Rz(13 * z(1, -0.05)) @ Ry(-2.5 * s(1)) @ Rx(1.5 * z(2, 0.2)), None)
			b["Jaw"] = (Rx(-1.6 * pulse(t, 0.55, 0.16) * (1 + s(6))), None)
			ears(6 * pulse(t, 0.35, 0.05))
			grip(3 * s(1, 0.2))
		elif clip == "Walk":
			b["Hips"] = (Rz(-7 * c(0.02)) @ Ry(3 * c(0.3)) @ Rx(-2), v(0.17 * -c(0.31), 0, -0.17 + 0.07 * -c(0.07, 2)))
			b["Spine"] = (Rz(6 * c(0.02)) @ Ry(-3 * c(0.3)) @ Rx(-1.5), None)
			b["Chest"] = (Rz(7 * c(0.04)) @ Ry(-1.5 * c(0.3)) @ Rx(-1.5 + 0.8 * c(0.1, 2)), v(0, 0, 0.02 * c(0.35, 2)))
			b["Neck"] = (Rz(-3 * c(0.05)) @ Rx(2.5 - 1.2 * c(0.12, 2)), None)
			b["Head"] = (Rz(-3 * c(0.05)) @ Ry(1.5 * c(0.33)) @ Rx(2 - 1.2 * c(0.16, 2)), None)
			ears(0)
			grip(6)
		elif clip in ("Run", "Flee"):
			A = 1.25 if clip == "Flee" else 1.0
			b["Hips"] = (Rz(-9 * A * c(0.0)) @ Ry(3 * c(0.2)) @ Rx(-11 * A), v(0.1 * -c(0.2), 0, -0.34 - 0.13 * A * c(0.16, 2)))
			b["Spine"] = (Rz(8 * A * c(0.0)) @ Rx(-6 * A + 1.5 * c(0.2, 2)), None)
			b["Chest"] = (Rz(9 * A * c(0.02)) @ Ry(-3 * c(0.2)) @ Rx(-6 * A + 1.5 * c(0.25, 2)), v(0, 0, -0.03 * c(0.2, 2)))
			b["Neck"] = (Rz(-4 * c(0.02)) @ Rx(10 * A - 2 * c(0.24, 2)), None)
			b["Head"] = (Rz(-4 * c(0.02)) @ Rx(10 * A - 2 * c(0.28, 2)), None)
			b["Jaw"] = (Rx(-11 - 3 * c(0.3, 2) if clip == "Flee" else -4 - 2 * c(0.3, 2)), None)
			ears(-6)
			grip(26)
		elif clip == "Graze":
			w, chew, scoop = self.feeding(t)
			b["Hips"] = (Rz(-4 + 3 * w) @ Rx(-27 + 9 * w), v(0, -0.62, -1.62 + 0.12 * w))
			b["Spine"] = (Rz(2) @ Ry(3 - 3 * w) @ Rx(-13 + 8 * w + 0.5 * s(2)), None)
			b["Chest"] = (Rz(8 - 6 * w) @ Ry(5 - 4 * w) @ Rx(-12 + 6 * w + 0.5 * s(2)), None)
			b["Neck"] = (Rz(-5 + 4 * w) @ Rx(6 + 6 * w), None)
			b["Head"] = (Rz(-7 + 6 * w + 2 * s(1)) @ Ry(2 * s(2)) @ Rx(6 + 7 * w + 1.0 * chew), None)
			b["Jaw"] = (Rx(-1 - 8 * pulse(2 * t % 1.0, 0.56, 0.1) - 4 * (1 + chew) * (chew != 0)), None)
			b["Tongue"] = (Rx(4 * chew), None)
			ears(5 * pulse(t, 0.3, 0.04))
			grip(12, 46 * scoop)
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (5, -0.3), (13, 1.05), (17, 1.0), (29, 1.0), (40, -0.04), (44, 0))
			roar = q((0, 0), (8, 0.1), (15, 1), (28, 1), (35, 0.2), (44, 0))
			sway = math.sin(TAU * (f - 13) / 16) * q((0, 0), (12, 0), (16, 1), (28, 1), (34, 0), (44, 0))
			b["Hips"] = (Rz(3 * sway) @ Rx(7 * up), v(0.05 * sway, 0, 0.06 * max(up, 0) + q((0, 0), (5, -0.55), (12, 0.0), (32, 0), (38, -0.16), (44, 0))))
			b["Spine"] = (Rz(3 * sway) @ Rx(6 * up), None)
			b["Chest"] = (Rz(4 * sway) @ Rx(7 * up + roar), v(0, 0, 0.05 * roar))
			b["Neck"] = (Rz(3 * sway) @ Rx(-3 * up + 5 * roar), None)
			b["Head"] = (Rz(4 * sway) @ Rx(-4 * up + 7 * roar), None)
			b["Jaw"] = (Rx(-23 * roar - 1.0 * roar * math.sin(TAU * f / 3)), None)
			b["Tongue"] = (Rx(-5 * roar), None)
			ears(-8 * roar)
			grip(-14 * max(up, 0) + 20 * pulse(f / 44, 5 / 44, 0.12))
		elif clip == "Struggle":
			p = s(2, 0.05)
			b["Hips"] = (Rz(5 * s(1)) @ Rx(13 + 4 * p), v(0.08 * s(1), -0.55 - 0.12 * p, -0.75 + 0.06 * p))
			b["Spine"] = (Rz(4 * s(1)) @ Rx(3 + 2 * p), None)
			b["Chest"] = (Rz(9 * s(1, 0.05)) @ Ry(4 * s(1, 0.15)) @ Rx(-3 + 3 * p), None)
			b["Neck"] = (Rz(-7 * s(1)) @ Rx(-6 + 3 * s(2, 0.3)), None)
			b["Head"] = (Rz(-9 * s(1, 0.9)) @ Ry(7 * s(1, 0.2)) @ Rx(-4 + 6 * s(2, 0.4)), None)
			b["Jaw"] = (Rx(-13 - 5 * s(2, 0.2)), None)
			ears(-8)
			grip(48)
		elif clip == "Exhausted":
			br = s(4) + 0.15 * s(8)
			b["Hips"] = (Ry(1.0 * s(1)) @ Rx(-19), v(0.05 * s(1), -0.62, -0.62 + 0.02 * br))
			b["Spine"] = (Rx(-10 + 1.4 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(-9 + 1.8 * br), v(0, 0.02 * br, 0.06 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(6 + 2 * s(4, -0.12)), None)
			b["Head"] = (Rz(2.5 * s(1, -0.16)) @ Ry(3 * s(1)) @ Rx(16 + 2.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-9 - 3.5 * s(4, -0.1)), None)
			ears(-4)
			grip(20)
		return b

	@staticmethod
	def feeding(t):
		"""Graze, twice a loop: how far the hand is from the ground to the mouth, the chewing (-1..1), and how shut the hand is."""
		u = (2 * t) % 1.0
		w = ease(max(0.0, min(1.0, spline(u, [(0, 0), (0.24, 0), (0.52, 1), (0.68, 1), (0.94, 0), (1.0, 0)]))))
		eat = smoothstep(0.62, 0.7, u) + smoothstep(0.2, 0.1, u)
		return w, float(eat) * math.sin(TAU * 14 * t), float(smoothstep(0.1, 0.22, u) * smoothstep(0.7, 0.6, u))

	def leg_fk(self, clip, t, f, key):
		"""The arms swing from the shoulder, against the legs."""
		if key[0] == "B" or clip not in ("Idle", "Walk", "Run", "Flee"):
			return None
		side = 1.0 if key[1] == "R" else -1.0
		c = side * math.cos(TAU * (t - 0.03))  # 1: this arm is in front (the other side's leg lands)
		late = side * math.cos(TAU * (t - 0.1))
		if clip == "Idle":
			s = math.sin(TAU * t)
			up, out, low, hand = 1.2 * math.sin(TAU * 2 * t), 1 + 0.8 * side * s, 1.5 + 1.0 * math.sin(TAU * (t - 0.1)), 1.5 * math.sin(TAU * (t - 0.15))
		elif clip == "Walk":
			up, out, low, hand = 5 + 23 * c, 4, 9 + 9 * late, -3 + 5 * late
		else:
			A = 1.2 if clip == "Flee" else 1.0
			up, out, low, hand = 23 + 36 * A * c, 11, 42 + 20 * late, 8 * late
		n = f"LegF{key[1]}_"
		return {n + "Upper": (Ry(-side * out) @ Rx(up), None), n + "Lower": (Rx(low), None), n + "Hoof": (Rx(hand), None)}

	def on(self, P, bone, p):
		"""Where the rest-pose point p is while it moves with a bone."""
		return P[bone] @ self.rig.rest[bone].inverted() @ Vector(p)

	def on_knee(self, P, side):
		"""Where the wrist is while the hand lies on the knee."""
		n = f"LegB{'R' if side > 0 else 'L'}_"
		knee, hip = P[n + "Lower"].translation, P[n + "Upper"].translation
		return knee + (hip - knee).normalized() * 0.5 + Vector((side * 0.3, 0.12, 0.78))

	def leg_target(self, clip, t, f, key, leg, P):
		side = 1.0 if leg["ground"].x > 0 else -1.0
		if not leg["front"]:
			if clip in ("Graze", "Struggle", "Exhausted"):  # a wider stand
				return self.stance(P, leg, 0.0, side * 0.3)
			return None
		rest = self.on(P, "Chest", leg["fet"])
		if clip == "Startle":
			w = ease(max(0.0, min(1.0, spline(f, [(0, 0), (4, 0), (14, 1), (28, 1), (39, 0), (44, 0)]))))
			beat = math.sin(TAU * (f - 13) / 8) * w
			F = rest.lerp(self.on(P, "Chest", (side * (3.35 + 0.1 * beat), 0.55 + 0.12 * beat, 9.35 + 0.12 * beat)), w)
			F += Vector((side * 1.2, 0.8, 0)) * math.sin(math.pi * w)
			self.hold[key] = (leg["pole"].lerp(Vector((side * 0.9, -0.5, -0.5)), w).normalized(), 1.0, Rx(-8 * w))
			return F, 0.0
		if clip == "Struggle":
			a = TAU * (t + (0.0 if side < 0 else 0.5))
			F = self.on(P, "Chest", (side * (1.25 + 0.15 * math.cos(a)), 2.55 + 0.6 * math.sin(a), 5.75 + 0.45 * math.cos(a)))
			self.hold[key] = (Vector((side * 0.8, -0.4, -0.6)).normalized(), 1.0, Rx(6 * math.sin(a)))
			return F, 0.0
		if clip == "Graze" and side > 0:
			w, _, _ = self.feeding(t)
			u = (2 * t) % 1.0
			reach = spline(u, [(0, 0.5), (0.1, 1), (0.26, 0), (0.6, 0), (0.94, 0.4), (1.0, 0.5)])
			ground = Vector((1.35 + 0.2 * reach, 2.0 + 0.55 * reach, 1.42))
			mouth = self.on(P, "Head", from_head((0.8, 1.62, -1.72)))
			F = ground.lerp(mouth, w) + Vector((0.35, 0.25, 0)) * math.sin(math.pi * w)
			self.hold[key] = (Vector((0.85, -0.6, -0.1)).normalized(), 1.0,
				Vector((-0.1, 0.35, -1.0)).lerp(self.on(P, "Head", from_head((0.0, 1.1, -0.72))) - F, w))
			return F, 0.0
		if clip in ("Graze", "Exhausted"):
			self.hold[key] = (Vector((side * 0.9, -0.55, 0.1)).normalized(), 0.6, Vector((-side * 0.35, 0.65, -0.7)))
			return self.on_knee(P, side), 0.0
		return None

	def pose(self, clip, f):
		self.hold = {}
		return super().pose(clip, f)

	def solve_leg(self, basis, P, leg, F, theta):
		"""hold: arm -> (where the elbow points, how much the hand follows the forearm, its turn on the wrist, or the way its
		fingers point)."""
		pole, relax, turn = self.hold.get(leg["key"], (leg["pole"], 0.0, None))
		super().solve_leg(basis, P, dict(leg, pole=pole), F, theta)
		if turn is not None:
			ho = leg["ho"]
			if isinstance(turn, Vector):
				M = self.rig.frame0(P, ho).to_3x3()
				turn = (M @ Vector((0, 1, 0))).rotation_difference(turn.normalized()).to_matrix()
				turn = self.rig.rest[ho].to_3x3() @ M.inverted() @ turn @ M @ self.rig.rest[ho].to_3x3().inverted()
			basis[ho] = basis[ho].to_quaternion().slerp(self.rig.basis(ho, turn).to_quaternion(), relax).to_matrix().to_4x4()
			P[ho] = self.rig.frame0(P, ho) @ basis[ho]

	# -- files --
	def luau(self):
		"""The noose goes round the hair of the neck, not only round the skin."""
		self.march = lambda o, d, far=2.0: (lambda P: P[int(np.argmax(self.shut_sdf(P) > 0.1))])(np.asarray(o, float) + np.linspace(0, far, 2001)[:, None] * unit(d))
		try:
			return super().luau()
		finally:
			del self.march

	def export_all(self):
		"""The clip files get a tiny picture: they are only read for their motion."""
		self.mat.node_tree.nodes["Tex"].image = bpy.data.images.load(fur_locks.small(self.tex[self.VARIANTS[0]]))
		paths = super().export_all()
		for p in paths:
			jpeg_images(p)
		return paths

	# -- pictures --
	def view(self, name):
		"""Room for the arms thrown up."""
		cam = super().view(name)
		cam.data.lens *= 0.8
		cam.location.z += 0.7
		return cam

	ACTION = (("Startle", (5, 10, 16, 24, 34), "q"), ("Flee", (0, 3, 6, 10, 13), "side"), ("Struggle", (0, 7, 13, 20, 26), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))


if __name__ == "__main__":
	main(Yeti)
