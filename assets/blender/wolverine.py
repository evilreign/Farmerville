"""Farmerville wolverine generator (Blender 5.x, run as a Python module).

    python assets/blender/wolverine.py --preview     # options in zone6_common.py

One mesh, rig and set of clips; four coats: Brown, Dark, Blonde, Grey. The point of this animal is its FUR: the whole trunk,
neck, legs and tail are thatched with about a thousand long, slim, curved locks (hair_sites, comb), rooted all over the
skin, lying the way real hair lies, hanging free under the flanks, the belly and the haunches, and fanned out all round the
tail. Every lock has its own patch of the texture (paint_locks): the coat's colour where it grows, dark at the root, light
at the tip, with single hairs along it. The mouth is modelled open, with teeth and a tongue, and folded shut for the rest
pose (halves, skin), as on the lion.

An adult, built to ratios measured on photos (a side view of a standing animal and two faces), as shares of the height
of the back (2.6 studs): head length 0.45, nose to rump 1.65 (the photo's 1.85, shortened for the 5 studs asked for),
tail 0.6 long and 0.33 thick with its hair, haunch 0.6 deep. Shares of the head's width with its fur: eyes 0.40 apart,
muzzle 0.37 wide, nose 0.17, ears 0.25 wide, crown to eye 0.36, eye to chin 0.41. The legs are short and thick, the
paws as wide as the forearm and flat on the ground from heel to claw.

Clips (24 fps): Idle 72 (nosing the air), Walk 26 (rolling, plantigrade, head low), Run 14 (a lope: hind pair, fore pair, the
back arching between them), Graze 96 (sniffs, then digs with one paw after the other), Startle 36 (rears up and snarls),
Flee 12, Struggle 24 (twists, digs its heels in, snaps), Exhausted 72, Squint 48.
Ground speeds in studs per second: Walk 1.65, Run 7.6, Flee 11.5.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from PIL import Image
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import zone6_common as Z  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, fur_strands, mix, noise3, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone8_common import SIDES, TAU, Zone8Animal, main  # noqa: E402

LEG_X = 0.43
FRONT = dict(top=(0.62, 1.5), joint=(0.4, 0.88), foot=(0.6, 0.27), ground=0.7)
BACK = dict(top=(-1.2, 1.5), joint=(-0.93, 0.86), foot=(-1.24, 0.25), ground=-1.08)  # the knee points forward and the heel is down, as in a bear
TOES = (-2, -1, 0, 1, 2)
TAIL = [(-1.62, 1.86, 0.17), (-1.9, 1.75, 0.18), (-2.15, 1.53, 0.2), (-2.35, 1.27, 0.2), (-2.5, 1.02, 0.15), (-2.62, 0.84, 0.05)]
TAIL_S = (0.0, 0.33, 0.66, 1.0)
NECK_A, NECK_B = (0, 0.62, 1.74), (0, 1.22, 1.9)
EAR_K = 1.08
EAR, EAR_R = np.array((0.345, 1.2, 2.165)), np.array((0.14, 0.07, 0.14)) * EAR_K
EAR_HOLLOW, HOLLOW_R = np.array((0, 0.075, 0.0)) * EAR_K, np.array((0.1, 0.08, 0.105)) * EAR_K
HINGE, GAPE = np.array((0, 1.6, 1.7)), 19  # the jaw's hinge, and how far open the mouth is modelled (degrees)
TOOTH, CLAW, EARS = 4, 5, 6  # vertex kinds until the skin is on


def gait(speed, frames, duty, **kw):
	return dict(duty=duty, exc=speed * duty * frames / 24, **kw)


def lips_z(P):
	"""Height of the closed lips: the upper lip hangs a little at the sides, the corners turn up."""
	return 1.745 - 0.2 * np.clip(np.abs(P[:, 0]) - 0.03, 0, 0.14) + 0.035 * smoothstep(1.78, 1.6, P[:, 1])


def smax(a, b, k):
	return -smin(-a, -b, k)


def swing(P, deg):
	return (P - HINGE) @ rot_x(deg).T + HINGE


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.25 - y) / 0.6, 0, 1)
	wc = np.clip((y - 0.02) / 0.5, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = np.clip(1 - t / 0.6, 0, 1)
	wh = np.clip((t - 0.62) / 0.38, 0, 1) * 0.65
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


def tube(points, radii, sides=4, up=(0, 0, 1)):
	"""(verts, faces, how far along each vertex is) of a closed cone through the points, ending in a point."""
	pts = np.array(points, float)
	V, F, T = [], [], []
	n = len(pts)
	for i in range(n - 1):
		d = unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
		a = unit(np.cross(d, up))
		b = np.cross(d, a)
		for j in range(sides):
			q = TAU * (j + 0.5) / sides
			V.append(pts[i] + radii[i] * (math.cos(q) * a + math.sin(q) * b))
			T.append(i / (n - 1))
	V.append(pts[-1])
	T.append(1.0)
	for i in range(n - 2):
		for j in range(sides):
			k = (j + 1) % sides
			F.append((i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j))
	for j in range(sides):
		F.append(((n - 2) * sides + j, (n - 2) * sides + (j + 1) % sides, (n - 1) * sides))
	V = np.array(V)
	A, B, C = V[list(F[0][:3])]
	if np.cross(B - A, C - A) @ (A - pts[0]) < 0:
		F = [f[::-1] for f in F]
	return V, F, T


class Wolverine(Zone8Animal):
	SPECIES = "Wolverine"
	VARIANTS = ["Brown", "Dark", "Blonde", "Grey"]
	VOXEL = 0.021
	TRIS = 2590
	MAX_TRIS = 9500  # with the fur
	LOCKS = 900
	TEX_RES = 1024
	MAX_KB = 3072
	LO, HI = (-1.1, -3.0, -0.06), (1.1, 2.4, 2.75)
	SIZE = ((1.3, 2.0), (4.8, 5.5), (2.4, 2.9))
	START_AIR = 0  # it rears up instead of jumping
	CLIPS = {"Idle": 72, "Walk": 26, "Run": 14, "Graze": 96, "Startle": 36, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": gait(1.65, 26, 0.64, lift=0.17, flex=26, phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": gait(7.6, 14, 0.36, lift=0.26, flex=44, phase={"BL": 0.0, "BR": 0.1, "FL": 0.46, "FR": 0.58}),
		"Flee": gait(11.5, 12, 0.3, lift=0.32, flex=52, phase={"BL": 0.0, "BR": 0.07, "FL": 0.46, "FR": 0.55}),
	}
	TOE, HEEL, SHIFT_MAX, SOLE = 0.42, -0.31, 0.2, 0.5
	IRIS = 38
	EYE_SEGS = 14
	HEAD_KEEP = 0.7  # how much dearer the face's triangles are to the decimation
	EYE = dict(r=0.052, sink=0.56, origin=(0.08, 1.5, 2.01), aim=(0.35, 0.93, 0.03), gaze=(0.52, 0.85, 0.05))
	LID = dict(open=40, low=-41, close=43, low_close=14, angry=20)
	LID_KIT = dict(angry=13, cover=0.33, rise=0.08, thick=(1.13, 1.05), seg=14)
	SQUINT_COVER = (0.25, 0.72)  # the pupil has to show in the dark mask
	NECK = dict(at=(0, 0.98, 1.84), axis=(0, 0.95, 0.3), reach=1.2)
	SNOUT_Y, SNOUT_MAX = 1.84, 0.35
	HEAD_LOOK = (0, -0.22, -0.08, 1.35)
	earless = False

	def make_eye(self, sx):
		"""Slanted a little down towards the nose."""
		e = super().make_eye(sx)
		a = sx * math.radians(10)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		n = np.arange(len(TAIL))
		out = np.array([[0] + [spline(v, list(zip(n, (p[i] for p in TAIL)))) for i in (0, 1, 2)] for v in np.linspace(0, len(TAIL) - 1, 18)])
		pts = out[:, :3]
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		return pts, out[:, 3], L / L[-1]

	def tail_s(self, P):
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad, margin=9)
		return S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(float(np.interp(s, S, pts[:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.1, 1.7), (0, -0.4, 1.8), "Root"),
			"Spine": ((0, -0.4, 1.8), (0, 0.2, 1.78), "Hips"),
			"Chest": ((0, 0.2, 1.78), NECK_A, "Spine"),
			"Neck": (NECK_A, NECK_B, "Chest"),
			"Head": (NECK_B, (0, 2.0, 1.9), "Neck"),
			"Jaw": (tuple(HINGE), (0, 2.0, 1.68), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.3, 1.19, 2.06), (sx * 0.39, 1.18, 2.31), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2, sx=1.0):
			q = np.array([sx, 1, 1])
			return lambda P: sd_roundcone(P / q, np.array(a) / q, np.array(b) / q, r1, r2) * min(sx, 1.0)
		# A stocky trunk whose back arches from the low neck up over the loin and down to the tail.
		add("barrel", cone((0, -0.95, 1.7), (0, 0.45, 1.58), 0.53, 0.51), 0, torso_w, "torso")
		add("arch", ell((0, -0.58, 1.87), (0.5, 0.95, 0.54), rot_x(-2)), 0.2, torso_w, "torso")
		add("chest", ell((0, 0.52, 1.48), (0.47, 0.62, 0.58)), 0.2, torso_w, "torso")
		add("belly", ell((0, -0.2, 1.3), (0.5, 0.98, 0.44)), 0.2, torso_w, "torso")
		add("rump", ell((0, -1.3, 1.66), (0.47, 0.55, 0.55), rot_x(14)), 0.2, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.15 + 0.5 * smoothstep(1.7, 1.0, P[:, 2])))(s)
			add("shoulder" + s, ell((sx * 0.36, 0.56, 1.42), (0.25, 0.4, 0.58), rot_x(-8)), 0.12, fore, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.12 + 0.65 * smoothstep(1.65, 0.95, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.36, -1.12, 1.3), (0.28, 0.5, 0.62), rot_x(8)), 0.14, thigh, "torso")
		add("neck", cone(NECK_A, NECK_B, 0.52, 0.36), 0.25, neck_w, "torso")
		add("nape", ell((0, 0.75, 1.68), (0.45, 0.5, 0.45)), 0.2, neck_w, "torso")
		# The head: broad, low and bear-like, on wide cheeks, running into a short strong muzzle.
		H = const_w(Head=1)
		add("skull", ell((0, 1.29, 2.03), (0.4, 0.43, 0.31), rot_x(-2)), 0.12, H, "head")
		add("forehead", ell((0, 1.47, 2.1), (0.29, 0.22, 0.2)), 0.1, H, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.23, 1.36, 1.83), (0.215, 0.33, 0.24)), 0.12, H, "head")
			add("brow" + s, cone((sx * 0.1, 1.64, 2.1), (sx * 0.23, 1.54, 2.09), 0.055, 0.05), 0.08, H, "head")
			add("lip" + s, ell((sx * 0.078, 1.83, 1.8), (0.096, 0.13, 0.095)), 0.06, H, "muzzle")
		add("bridge", cone((0, 1.56, 1.98), (0, 1.845, 1.905), 0.15, 0.125), 0.08, H, "head")
		add("muzzle", cone((0, 1.53, 1.86), (0, 1.81, 1.835), 0.225, 0.153), 0.1, H, "muzzle")
		add("jaw", cone((0, 1.43, 1.69), (0, 1.79, 1.69), 0.19, 0.115), 0.07, H, "muzzle")
		add("nose", ell((0, 1.965, 1.9), (0.095, 0.06, 0.074), rot_x(-8)), 0.025, H, "nose")
		for s, sx in SIDES.items():
			c = EAR * (sx, 1, 1)
			a, b = c + np.array((-sx * 0.05, 0, -0.1)), c + np.array((sx * 0.03, 0, 0.08))
			add("ear" + s, (lambda c, t: lambda P: sd_ellipsoid(P, c, EAR_R, t))(tuple(c), self.ear_turn(sx)), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.5, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.14, b + 0.14, s) for b in TAIL_S[1:3]]
			wh = 0.6 * np.clip(1 - s / 0.14, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.12, tail_w, "tail")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n, g = sx * LEG_X, f"Leg{fb}{s}_", L["ground"]
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.75 * np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.72) / 0.28, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				low_w = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25)
				add("upper" + fb + s, cone(a, b, 0.3, 0.24), 0.14, upper_w, "leg")
				add("lower" + fb + s, cone(b, (x, L["foot"][0] + 0.03, 0.24), 0.24, 0.185), 0.1, low_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.42, 0.24, P[:, 2])))(n)
				if fb == "F":  # broad paws, the toes spread
					add("paw" + fb + s, ell((x, g + 0.0, 0.12), (0.225, 0.29, 0.15), rot_x(-6)), 0.08, w, "paw")
				else:  # and the heel down
					add("paw" + fb + s, ell((x, g + 0.01, 0.11), (0.21, 0.33, 0.14), rot_x(-5)), 0.08, w, "paw")
				for i in TOES:
					add(f"toe{fb}{s}{i}", ell((x + i * 0.092, g + 0.25 - 0.022 * i * i, 0.09), (0.052, 0.12, 0.09)), 0.025, w, "paw")
		return out

	@staticmethod
	def ear_turn(sx):
		return rot_z(-sx * 28) @ rot_y(sx * 20) @ rot_x(-8)

	# -- the mouth: drawn shut; sdf() drops the jaw by GAPE so the mesh gets real lips and an inside, skin() folds it shut --
	def shut_sdf(self, P):
		d = None
		for p in self.PARTS:
			if self.earless and p.region == "ear":
				continue
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		return np.maximum(d, -P[:, 2])

	def halves(self, P):
		"""Distances to the head above the lips and to the lowered jaw."""
		up = smax(self.shut_sdf(P), lips_z(P) - P[:, 2], 0.04)
		C = swing(P, GAPE)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(HINGE[1] + 0.03, HINGE[1] + 0.12, C[:, 1])
		low = smax(self.shut_sdf(C) * (1 - t) + own * t, C[:, 2] - lips_z(C), 0.05)
		up = np.maximum(up, -sd_ellipsoid(P, (0, 1.755, 1.735), (0.09, 0.12, 0.045)))  # a hollow palate
		return up, low

	def mouth_box(self, P):
		return (P[:, 1] > HINGE[1] - 0.1) & (_len(P - HINGE) < 1.1)

	def sdf(self, P):
		out = self.shut_sdf(P)
		m = self.mouth_box(P) & (P[:, 1] > HINGE[1])
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - HINGE[1]))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		m, w = self.mouth_box(P), np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m])
			w[m] = smoothstep(-0.01, 0.01, up - low) * smoothstep(HINGE[1] - 0.09, HINGE[1] + 0.11, P[m][:, 1])
		return w

	def closed(self, P):
		return P + self.jaw_w(P)[:, None] * (swing(P, GAPE) - P)

	def regions(self, P):
		return super().regions(self.closed(P))

	# -- mesh --
	def ear_mesh(self, sx, n=11):
		"""One ear as a round cup, drawn by hand: too thin to survive the decimation."""
		a, b, _ = EAR_R
		q = [(0.07, -1), (0.12, -1), (0.143, 0), (0.128, 1), (0.1, 2), (0.055, 2), (0.0, 2)]  # radius; back, edge, front or hollow
		V, F = [], []
		for rho, kind in [(0.0, -1)] + [(EAR_K * a, k) for a, k in q]:
			for i in range(n if rho else 1):
				u, w = rho * math.cos(TAU * i / n), rho * math.sin(TAU * i / n)
				y = b * math.sqrt(max(0.0, 1 - (rho / a) ** 2))
				if kind == 2:
					y = min(y, EAR_HOLLOW[1] - HOLLOW_R[1] * math.sqrt(max(0.0, 1 - (u ** 2 + w ** 2) / HOLLOW_R[2] ** 2)))
				V.append((u, y if kind > 0 else -y, w))
		at = lambda ring, i: 0 if ring == 0 else 1 + (ring - 1) * n + i % n
		last = 1 + (len(q) - 1) * n
		for i in range(n):
			F.append((0, at(1, i), at(1, i + 1)))
			for k in range(1, len(q) - 1):
				F.append((at(k, i), at(k + 1, i), at(k + 1, i + 1), at(k, i + 1)))
			F.append((at(len(q) - 1, i), last, at(len(q) - 1, i + 1)))
		V = np.array(V)
		A, B, C = V[list(F[0])]
		if np.cross(B - A, C - A)[1] > 0:  # the back's faces look backwards
			F = [f[::-1] for f in F]
		return [EAR * (sx, 1, 1) + self.ear_turn(sx) @ v for v in V], F

	def teeth(self):
		"""(verts, faces, along) of every tooth, in the open pose: canines, then rows of small ones in front and behind."""
		def arc(s, inset):
			"""A point of the tooth row: s = 0 in front, 1 at the back; right side."""
			y = 1.89 - inset - 0.2 * max(0, s - 0.12) ** 1.15
			x = 0.08 * math.sin(min(1, s / 0.3) * math.pi / 2) + 0.035 * max(0, s - 0.3)
			return x, y
		out = []
		for up in (True, False):
			ins = 0.03 if up else 0.05
			row = [(0.05, 0.015, 0.026), (0.14, 0.016, 0.028), (0.29, 0.022, 0.07), (0.45, 0.022, 0.03), (0.6, 0.027, 0.036), (0.77, 0.03, 0.034)]
			if not up:
				row = [(0.04, 0.013, 0.022), (0.12, 0.014, 0.024), (0.22, 0.02, 0.058), (0.38, 0.021, 0.028), (0.54, 0.026, 0.033), (0.71, 0.029, 0.031)]
			for s, r, h in row:
				r, h = 0.82 * r, h if h > 0.05 else 0.8 * h
				for sx in (-1, 1):
					x, y = arc(s, ins)
					z = float(lips_z(np.array([[x, y, 0]]))[0])
					d = -1 if up else 1
					root, tip = np.array((sx * x, y, z - d * 0.02)), np.array((sx * x * (1.0 if h > 0.05 else 0.97), y - 0.01 * (h > 0.05), z + d * h))
					big = h > 0.05
					mid = root + (tip - root) * (0.55 if big else 0.72) + (0, 0.004 * big, 0)
					V, F, T = tube([root, mid, tip], [r, r * (0.7 if big else 0.85)], 5 if big else 4, (0, 1, 0))
					out.append((V if up else swing(V, -GAPE), F, T))
		return out

	def claws(self):
		"""Long, pale, curved claws in front of every toe."""
		out = []
		for L in (FRONT, BACK):
			big = 1.0 if L is FRONT else 0.85
			for sx in (-1, 1):
				for i in TOES:
					x, y = sx * LEG_X + i * 0.092, L["ground"] + 0.35 - 0.022 * i * i
					fan = 0.03 * i
					out.append(tube([(x, y - 0.05, 0.105), (x + fan * 0.6, y + 0.055 * big, 0.1), (x + fan, y + 0.13 * big, 0.045)], [0.028, 0.024], 4))
		return out

	def skin_mesh(self):
		"""The pipeline's mesh and eyes, but the decimation keeps more of its triangles for the head: the rest lies under the hair."""
		verts, quads = Z.surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = Z.laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		raw = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(raw)
		keep = raw.vertex_groups.new(name="keep")
		co = np.array([v.co[:] for v in me.vertices])
		w = smoothstep(1.35, 1.6, co[:, 1]) * smoothstep(1.35, 1.5, co[:, 2])
		for i, q in enumerate(1 - 0.5 * w):  # below 1, folding an edge away costs extra
			keep.add([i], float(q), "REPLACE")
		mod = raw.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = True, "X", True
		mod.vertex_group, mod.vertex_group_factor = "keep", self.HEAD_KEEP
		me2 = bpy.data.meshes.new_from_object(raw.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		V = [(v.co.x, v.co.y, max(v.co.z, 0.0)) for v in me2.vertices]
		F = [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(raw)
		C = np.array(V)
		print(f"{self.SPECIES}: {sum(1 for f in F if C[list(f)].mean(0)[1] > 1.45)} of {len(F)} skin triangles in the face")
		self.kind, self.side = [Z.BODY] * len(V), [""] * len(V)
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			n = len(V)
			V += [tuple(float(x) for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			self.kind += ek
			self.side += [s] * len(ev)
		self.kind, self.side = np.array(self.kind), np.array(self.side)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def build_mesh(self):
		self.earless = True
		ob = self.skin_mesh()
		self.earless = False
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		self.along = [0.0] * len(V)
		for kind, meshes in ((TOOTH, self.teeth()), (CLAW, self.claws()), (EARS, [(*self.ear_mesh(sx), None) for sx in (-1, 1)])):
			for v, f, t in meshes:
				n = len(V)
				V += [tuple(float(q) for q in p) for p in v]
				F += [tuple(n + i for i in q) for q in f]
				self.along += t or [0.0] * len(v)
				self.kind = np.concatenate([self.kind, np.full(len(v), kind)])
		self.side = np.concatenate([self.side, np.full(len(V) - len(self.side), "")])
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	# -- texture layout: the skin in a square, the locks in small upright patches along the top and the right --
	SKIN = 0.765

	def uv_scale(self, c):
		if c[1] > 1.35 and c[2] > 1.35:
			return 2.1
		return 1.25 if c[2] < 0.35 else 0.62  # little of the skin shows under the locks

	def unwrap(self, ob):
		me = ob.data
		kind = np.array([self.kind[p.vertices[0]] for p in me.polygons])
		C, N = np.array([p.center[:] for p in me.polygons]), np.array([p.normal[:] for p in me.polygons])
		region = self.regions(C)
		depth = -self.shut_sdf(self.closed(C))
		body = kind == Z.BODY
		tail, mouth = body & (region == "tail"), body & (depth > 0.02) & (C[:, 1] > HINGE[1])
		legs = body & np.isin(region, ["leg", "paw"]) & (C[:, 0] < 0)
		small = np.isin(kind, (TOOTH, CLAW))
		rest = ~tail & ~mouth & ~small & ~legs
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		me.uv_layers.new(name="UVMap")
		for part in (rest, tail, mouth, legs):
			me.polygons.foreach_set("select", part)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(56), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data

		def size(part):  # UV length per stud
			flat = area = 0.0
			for p, m in zip(me.polygons, part):
				if m:
					a, b, c = (uv[i].uv for i in list(p.loop_indices)[:3])
					A, B, D = (me.vertices[i].co for i in list(p.vertices)[:3])
					flat, area = flat + abs((b - a).cross(c - a)), area + (B - A).cross(D - A).length
			return math.sqrt(flat / area)
		unit_ = size(rest)
		fix = np.ones(len(kind))
		for part in (tail, mouth, legs):
			fix[part] = unit_ / size(part)
		for p, f, k, m in zip(me.polygons, fix, kind, mouth):
			s = f * (self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k in (Z.LID_UP, Z.LID_LOW) else 1.7 if k == EARS else 1.6 if m else self.uv_scale(np.array(p.center[:])))
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s
		me.polygons.foreach_set("select", ~small)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.005)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for i in range(len(uv)):
			uv[i].uv = uv[i].uv * self.SKIN
		# Teeth and claws share a patch each: root at the bottom, tip at the top.
		self.cells(self.LOCKS + 2)
		for p, k in zip(me.polygons, kind):
			if k in (TOOTH, CLAW):
				for j, i in enumerate(p.loop_indices):
					uv[i].uv = self.cell_uv(self.LOCKS + (k == CLAW), 0.2 + 0.6 * (j % 3 == 1), 0.06 + 0.88 * self.along[p.vertices[j]])

	def cells(self, n):
		"""Finds n equal patches (pixels) round the skin's square."""
		R = self.TEX_RES
		s = int(R * self.SKIN) + 2
		best = None
		for rows in (4, 5, 6):  # across the top strip
			ch = (R - s) // rows
			for cw in range(6, 20):
				cols, right = R // cw, (R - s) // cw
				top = [(i * cw, R - (j + 1) * ch) for j in range(rows) for i in range(cols)]
				side = [(R - (i + 1) * cw, j * ch) for j in range((R - rows * ch) // ch) for i in range(right)]
				if len(top + side) >= n and (best is None or cw * ch * min(1, 5.5 * cw / ch) > best[0]):
					best = cw * ch * min(1, 5.5 * cw / ch), cw, ch, (top + side)[:n]
		_, self.cw, self.ch, self.cell_at = best

	def cell_uv(self, i, a, t):
		x, y = self.cell_at[i]
		return (x + 0.8 + a * (self.cw - 1.6)) / self.TEX_RES, (y + 0.8 + t * (self.ch - 1.6)) / self.TEX_RES

	# -- the hair --
	def flow(self, P, region):
		"""The way the hair lies: back along the spine, falling more and more steeply down the sides, down the legs and the
		breast, back over the crown and cheeks, along the tail."""
		x, y, z = P.T
		down = smoothstep(2.25, 1.35, z)
		f = np.stack([0.9 * x * (1 - down), -1 + 0.55 * down, -0.1 - 1.0 * down], 1)
		front = smoothstep(0.6, 1.0, y) * smoothstep(1.85, 1.5, z)
		f = mix(f, np.array([0, -0.25, -1.0]), front)
		rear = smoothstep(-1.35, -1.75, y)
		f = mix(f, np.stack([0.3 * x, -0.5 + 0 * x, -1.0 + 0 * x], 1), rear)
		leg = np.isin(region, ["leg", "paw"])
		f[leg] = (0, -0.3, -1.0)
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		rays = P - np.array((0, 2.35, 1.9))
		rays[:, 2] -= 0.45 * smoothstep(1.65, 1.2, y) * smoothstep(2.1, 1.85, z)
		f[head] = rays[head]
		tail = region == "tail"
		if tail.any():
			pts, rad, _ = self.tail()
			_, seg, _ = sd_polyline(P[tail], pts, rad, margin=9)
			f[tail] = np.gradient(pts, axis=0)[seg]
		return f / np.maximum(_len(f), 1e-6)[:, None]

	def hair_sites(self, P, N):
		"""Where locks grow: their length (0: none) and half width. Long on the flanks, haunches, belly and tail, medium on
		neck and breast, short on the crown, the cheeks and down the legs; none on the face, the ears and the paws."""
		region = self.regions(P)
		x, y, z = P.T
		body, leg, tail, head = (region == n for n in ("torso", "leg", "tail", "head"))
		L = 0.44 + 0.2 * smoothstep(1.9, 1.35, z) + 0.08 * smoothstep(-0.5, -1.1, y) * smoothstep(1.95, 1.6, z)
		L = L - (0.1 * smoothstep(0.35, 0.9, y) + 0.16 * smoothstep(0.95, 1.25, y)) * smoothstep(1.45, 1.75, z)
		L = L - 0.2 * smoothstep(-0.5, -0.9, N[:, 2]) * smoothstep(1.2, 1.0, z)  # the underside
		L = np.where(leg, 0.2 + 0.24 * smoothstep(0.45, 1.0, z), L)
		L = np.where(tail, 0.56, L)
		L = np.where(head, 0.17 + 0.16 * smoothstep(1.5, 1.15, y), L)
		throat = body * smoothstep(0.72, 0.86, y) * smoothstep(1.7, 1.55, z)
		L = L + (0.33 - L) * throat
		on = body | tail | (leg & (z > 0.4)) | (head & (y < 1.54 - 0.24 * smoothstep(1.95, 2.1, z)))
		ear = np.min([_len((P - EAR * (sx, 1, 1)) / (0.15, 0.09, 0.16)) for sx in (-1, 1)], 0)
		on &= (ear > 1) & (self.jaw_w(P) <= 0)
		for e in self.eyes.values():
			on &= _len(P - e["c"]) > 3.6 * e["r"]
		on &= self.shut_sdf(P + N * 0.05) > 0.02  # not down in a fold
		on &= ~(tail & (np.sum(N * self.flow(P, region), 1) > 0.35))  # nor on the blunt end of the tail: the hair before it covers that
		low = body * smoothstep(1.55, 1.2, z)
		L = L * (1 - 0.12 * low)
		W = np.where(head, 0.016 + 0.01 * smoothstep(1.45, 1.15, y), 0.034 + 0.062 * L) * (1 - 0.35 * throat) * (1 - 0.25 * low)
		return np.where(on, L, 0), W

	def comb(self, me, rng):
		"""The locks: roots spread evenly over the skin, each drawn along the flow in LOCK_STEPS points and lifted off the coat
		towards its tip. On the lower sides it hangs free instead of following the body round."""
		me.calc_loop_triangles()
		body = self.kind == Z.BODY
		tris = np.array([t.vertices[:] for t in me.loop_triangles if body[list(t.vertices)].all()])
		co, vn = np.array([v.co[:] for v in me.vertices]), np.array([v.normal[:] for v in me.vertices])
		a, b, c = (co[tris[:, i]] for i in range(3))
		area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
		m = 40000
		pick = rng.choice(len(tris), m, p=area / area.sum())
		u, v = np.sqrt(rng.random(m)), rng.random(m)
		w = np.stack([1 - u, u * (1 - v), u * v], 1)[..., None]
		P = (co[tris[pick]] * w).sum(1)
		N = (vn[tris[pick]] * w).sum(1)
		N /= _len(N)[:, None]
		L, W = self.hair_sites(P, N)
		P, N, L, W = (q[L > 0] for q in (P, N, L, W))
		lo, hi = 0.2, 3.0
		for _ in range(14):  # as close together as the number of locks allows
			g = (lo + hi) / 2
			np.random.seed(0)
			k = fur_locks._scatter(np.random.default_rng(4), P, g * np.sqrt(L * W))
			lo, hi = (g, hi) if len(k) > self.LOCKS else (lo, g)
		k = fur_locks._scatter(np.random.default_rng(4), P, hi * np.sqrt(L * W))[:self.LOCKS]
		P, N, L, W = P[k], N[k], L[k], W[k]
		n = len(P)
		region = self.regions(P)
		tail, head = region == "tail", region == "head"
		rand = lambda a, b: rng.uniform(a, b, n)
		low = np.where(region == "torso", smoothstep(1.6, 1.25, P[:, 2]), 0)
		L = L * (rand(0.78, 1.28) * (1 - low) + rand(0.5, 1.3) * low)
		W = W * rand(0.8, 1.25)
		lift = L * np.where(tail, rand(0.26, 0.5), np.where(head, rand(0.02, 0.07) + 0.14 * smoothstep(1.35, 1.1, P[:, 1]), rand(0.1, 0.24)))
		turn, curl = rand(-13, 13) * (1 + 0.5 * low), rand(-9, 9) * (1 + 0.7 * low)
		self.earless = True

		def normal(p):
			q = np.stack([self.shut_sdf(p + e) - self.shut_sdf(p - e) for e in np.eye(3) * 0.012], 1)
			return q / np.maximum(_len(q), 1e-6)[:, None]

		def onto(p, h, pull):
			for _ in range(3):
				off = self.shut_sdf(p) - h
				p = p - normal(p) * (off * np.where(off > 0, pull, 1))[:, None]
			return p
		steps = 4
		p = onto(P, np.where(head, 0.0, 0.01), np.ones(n))
		pts, nrm = [p], [N]
		free = np.where(region == "torso", 0.8 * smoothstep(1.55, 1.15, P[:, 2]), np.where(region == "leg", 0.5, 0))
		end = np.zeros(n)
		if tail.any():  # past its tip the tail's locks run on instead of curling round it
			end[tail] = smoothstep(0.55, 0.85, self.tail_s(P[tail]))
		for i in range(1, steps):
			f, g = self.flow(p, region), nrm[-1]
			f = f - np.sum(f * g, 1)[:, None] * g * (1 - 0.6 * free)[:, None]
			f = f + np.array((0, -0.12, -0.42)) * free[:, None]
			f /= np.maximum(_len(f), 1e-6)[:, None]
			q = np.radians(turn + curl * i)[:, None]
			f = f * np.cos(q) + np.cross(g, f) * np.sin(q)
			p = onto(p + f * (L / (steps - 1))[:, None], lift * (i / (steps - 1)) ** 1.4 + np.where(head, 0.006, 0.014), np.where(tail, 0.6 * (1 - end), 1 - 0.85 * free) / 1.6)
			p[:, 2] = np.maximum(p[:, 2], np.minimum(P[:, 2] - 0.04, 0.42))
			pts.append(p)
			q = normal(p)
			nrm.append(unit_rows(q * (1 - 0.6 * free)[:, None] + 0.6 * free[:, None] * g))
		self.earless = False
		pts, nrm = np.stack(pts, 1), np.stack(nrm, 1)
		ok = np.ones(n, bool)
		for sx in (-1, 1):  # none may lie across the front of an ear
			near = _len((pts - EAR * (sx, 1, 1)) / (0.15, 0.11, 0.145)).min(1) < 1
			ok &= ~(near & (P[:, 1] > EAR[1] - 0.03))
		self.hair = dict(p=pts[ok], g=nrm[ok], w=W[ok], root=P[ok], region=region[ok], low=low[ok], n=int(ok.sum()))

	def rasterize(self, ob, res):
		"""The hair grows once the skin has its UVs and its texels."""
		raster = super().rasterize(ob, res)
		me = ob.data
		self.check_uv(ob, res)
		self.comb(me, np.random.default_rng(8))
		H = self.hair
		p, g, W = H["p"], H["g"], H["w"]
		n, steps = p.shape[:2]
		shape = np.array((0.45, 1.0, 0.85))
		slim = np.array((0.5, 1.0, 0.62))  # the hanging ones taper
		uvd = me.uv_layers.active.data
		V, polys, uvs = [v.co[:] for v in me.vertices], [tuple(q.vertices) for q in me.polygons], [tuple(d.uv) for d in uvd]
		base = len(V)
		# Two quads, then a fork: two thin tips of uneven length.
		new, faces = [], [(0, 1, 3, 2), (2, 3, 5, 4), (4, 6, 7), (6, 5, 8)]
		lit = {}
		across, along = (0, 1, 0, 1, 0, 1, 0.5, 0.25, 0.75), (0, 0, 1 / 3, 1 / 3, 2 / 3, 2 / 3, 2 / 3, 1, 1)
		rng = np.random.default_rng(21)
		for k in range(n):
			b = base + 9 * k
			verts, up = [], []
			for i in range(steps):
				s = unit(np.cross(p[k, min(i + 1, steps - 1)] - p[k, max(i - 1, 0)], g[k, i]))
				if i < steps - 1:
					for e in (-1, 1) if i < steps - 2 else (-1, 1, 0):
						up.append(unit(g[k, i] + 0.32 * e * s))  # lit as if it were round
						verts.append(p[k, i] + e * s * W[k] * ((slim if H["low"][k] > 0.5 else shape)[i] if i or H["region"][k] != "head" else 0.12) - (0.25 if i or H["region"][k] != "head" else 0.05) * W[k] * g[k, i])
				else:
					d, short = p[k, i] - p[k, i - 1], rng.integers(0, 2)
					for j, e in enumerate((-1, 1)):
						up.append(unit(g[k, i] + 0.2 * e * s))
						verts.append(p[k, i] - d * (rng.uniform(0.2, 0.5) if j == short else 0) + e * s * W[k] * rng.uniform(0.45, 0.85) + g[k, i] * part(rng, d))
			lit.update({b + j: q for j, q in enumerate(up)})
			new += verts
			A, B, C = (verts[i] for i in (0, 1, 3))
			flip = np.cross(B - A, C - A) @ g[k, 0] < 0
			for f in faces:
				f = f[::-1] if flip else f
				polys.append(tuple(b + j for j in f))
				uvs += [self.cell_uv(k, across[j], along[j]) for j in f]
		V += [tuple(float(q) for q in v) for v in new]
		mesh = bpy.data.meshes.new("Body")
		mesh.from_pydata(V, [], polys)
		mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		mesh.shade_smooth()
		ob.data = mesh
		self.lit, self.first = lit, base
		self.roots = np.concatenate([np.array(V[:base]), np.repeat(H["root"], 9, 0)])
		more = len(V) - base
		self.kind, self.side = np.append(self.kind, np.full(more, Z.BODY)), np.append(self.side, np.full(more, ""))
		print(f"{self.SPECIES}: {n} locks of hair, patches of {self.cw} x {self.ch} texels")
		return raster

	def check_uv(self, ob, res):
		"""How many texels two far-apart bits of skin share (there should be none)."""
		me = ob.data
		me.calc_loop_triangles()
		uvd = me.uv_layers.active.data
		own, bad = {}, 0
		for t in me.loop_triangles:
			if self.kind[t.vertices[0]] in (TOOTH, CLAW):
				continue
			q = np.mean([uvd[i].uv[:] for i in t.loops], 0) * res
			c = np.mean([me.vertices[i].co[:] for i in t.vertices], 0)
			k = tuple(np.floor(q).astype(int))
			bad += k in own and np.linalg.norm(own[k] - c) > 0.12
			own[k] = c
		print(f"{self.SPECIES}: {bad} skin triangles share texels with another place")

	# -- coat --
	COATS = {
		"Brown": dict(base=rgb(62, 40, 29), back=rgb(50, 32, 25), warm=rgb(112, 68, 40), band=rgb(190, 138, 82), rump=rgb(168, 114, 64), dark=rgb(36, 25, 22), mask=rgb(46, 34, 31), brow=rgb(194, 148, 100),
			crown=rgb(104, 66, 44), throat=rgb(240, 166, 96), ear=rgb(58, 38, 30), rim=rgb(206, 164, 114), claw=rgb(232, 220, 194), iris=rgb(82, 48, 29)),
		"Dark": dict(base=rgb(37, 29, 28), back=rgb(29, 23, 24), warm=rgb(56, 40, 35), band=rgb(136, 96, 64), rump=rgb(108, 74, 50), dark=rgb(24, 19, 20), mask=rgb(30, 24, 25), brow=rgb(146, 116, 90),
			crown=rgb(48, 36, 32), throat=rgb(218, 146, 84), ear=rgb(34, 27, 26), rim=rgb(120, 94, 74), claw=rgb(226, 214, 192), iris=rgb(82, 48, 29), thin=0.62),
		"Blonde": dict(base=rgb(152, 106, 64), back=rgb(126, 84, 50), warm=rgb(172, 124, 76), band=rgb(222, 184, 126), rump=rgb(210, 166, 108), dark=rgb(98, 66, 44), mask=rgb(92, 64, 48), brow=rgb(230, 198, 146),
			crown=rgb(178, 134, 86), throat=rgb(250, 200, 146), ear=rgb(124, 86, 58), rim=rgb(238, 212, 168), claw=rgb(240, 230, 208), iris=rgb(84, 49, 29)),
		"Grey": dict(base=rgb(94, 90, 90), back=rgb(74, 71, 74), warm=rgb(122, 116, 112), band=rgb(176, 170, 162), rump=rgb(156, 150, 144), dark=rgb(48, 45, 48), mask=rgb(56, 52, 55), brow=rgb(186, 180, 172),
			crown=rgb(112, 107, 106), throat=rgb(240, 234, 220), ear=rgb(70, 66, 68), rim=rgb(200, 194, 186), claw=rgb(230, 222, 206), iris=rgb(84, 54, 36), frost=1.0),
	}

	def hue(self, P, N, region, rag, C):
		"""The colour of the hair that grows at P. rag, -1..1, pushes the borders about, hair by hair."""
		x, y, z = P.T
		ax = np.abs(x)
		at = lambda ys, vs: np.interp(y, ys, vs)
		col = np.tile(C["base"], (len(P), 1))
		slow = noise3(P * 1.6 + 7) - 0.5
		# A dark saddle, warmer sides, nearly black below.
		col = mix(col, C["warm"], 0.6 * smoothstep(2.25, 1.95, z + 0.1 * rag) * smoothstep(1.2, 1.55, z + 0.15 * rag + 0.2 * slow))
		col = mix(col, C["warm"], 0.55 * smoothstep(0.2, 0.75, y + 0.1 * rag) * smoothstep(1.55, 1.8, z + 0.1 * rag))
		col = mix(col, C["back"], 0.9 * smoothstep(2.05, 2.3, z + 0.1 * rag) * smoothstep(0.55, 0.2, y) * smoothstep(0.5, 0.25, ax + 0.06 * rag))
		col = mix(col, C["dark"], 0.85 * smoothstep(1.25, 0.95, z + 0.12 * rag))
		# The pale band: narrow behind the shoulder, along the flank, up over the haunch and wide across the rump to the tail.
		mid = at((-1.9, -1.55, -1.1, -0.6, 0.0, 0.6), (1.95, 1.95, 1.83, 1.68, 1.61, 1.66))
		half = at((-1.9, -1.5, -1.0, -0.4, 0.2, 0.65), (0.34, 0.27, 0.2, 0.16, 0.135, 0.08)) * C.get("thin", 1.0)
		band = smoothstep(1.35, 0.7, np.abs(z - mid + 0.05 * rag) / half + 0.22 * rag) * smoothstep(0.72, 0.35, y + 0.15 * rag)
		band = band * (1 - smoothstep(0.32, 0.14, ax + 0.05 * rag) * smoothstep(2.0, 2.15, z) * smoothstep(-1.75, -1.35, y))
		band = np.where(np.isin(region, ["torso", "leg"]), band, 0)
		col = mix(col, mix(C["band"][None], C["rump"], smoothstep(-0.7, -1.6, y)), 0.92 * band)
		# The tail: the bands meet on its root, the rest is dark.
		tail = region == "tail"
		if tail.any():
			s = self.tail_s(P[tail])
			t = mix(np.tile(C["rump"], (len(s), 1)), C["base"], smoothstep(0.12, 0.45, s + 0.12 * rag[tail]))
			col[tail] = mix(t, C["dark"], 0.85 * smoothstep(0.35, 0.8, s + 0.12 * rag[tail]))
		leg = np.isin(region, ["leg", "paw"])
		col = mix(col, C["dark"], leg * 0.95 * smoothstep(1.1, 0.65, z + 0.1 * rag))
		# The throat patch.
		patch = smoothstep(1.3, 0.75, _len((np.abs(P) - np.array((0.19, 1.05, 1.3))) / np.array((0.15, 0.42, 0.21))) + 0.5 * rag + 0.5 * slow) * smoothstep(0.55, 0.8, y)
		col = mix(col, C["throat"], 0.88 * patch * (region == "torso") * smoothstep(0.15, -0.25, N[:, 2]))
		# The head: a pale band over the brow, down the temples and across the cheeks, between the dark mask and the ears.
		fore = smoothstep(0.98, 1.24, y + 0.06 * rag) * smoothstep(1.38, 1.56, z + 0.05 * rag)
		head = np.isin(region, ["head", "muzzle", "nose"])
		pale = np.where(head, 1.0, 0) * smoothstep(1.24, 1.56, y + 0.1 * rag) * smoothstep(1.64, 1.88, z + 0.07 * rag)
		col = mix(col, C["crown"], np.maximum(0.9 * head, 0.7 * fore * (region == "torso")))
		col = mix(col, C["dark"], 0.8 * head * smoothstep(1.72, 1.58, z + 0.04 * rag))
		top = smoothstep(0.3, 0.1, ax + 0.06 * rag) * smoothstep(1.66, 1.42, y + 0.07 * rag) * smoothstep(2.05, 2.16, z)
		col = mix(col, C["brow"], 0.95 * pale * (1 - 0.8 * top))
		mask = smoothstep(1.26, 0.92, _len((P - np.array((0, 1.88, 1.87))) / np.array((0.4, 0.46, 0.33))) + 0.17 * rag)
		return mix(col, C["mask"], 0.97 * mask * head)

	def paint(self, P, N, region, variant):
		"""The skin. Most of it lies under the locks and is only their dark undercoat; the face, the paws and the mouth show."""
		C = self.COATS[variant]
		key = len(P)
		if getattr(self, "_shapes", (0,))[0] != key:
			crease = self.occlusion(P, N)
			Q = self.closed(P)
			f = self.flow(Q, region)
			self._shapes = key, Q, fur_strands(Q, N, f, 0.011, 0.1), fur_strands(Q, N, f, 0.028, 0.2), crease, -np.min([p.sdf(Q) for p in self.PARTS], 0)
		_, P, fine, clump, crease, depth = self._shapes
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		rag = 0.6 * clump + 0.5 * fine
		ear, lid = self.on[EARS], self.on["lid"]
		region = np.where(ear, "ear", np.where(region == "ear", "head", region))
		face = np.isin(region, ["head", "muzzle", "nose"])
		col = self.hue(P, N, region, rag, C)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)) + 0.1 * rag)
		if "frost" in C:
			col = mix(col, C["band"], 0.25 * smoothstep(0.1, 0.8, fine) * (~face & (z > 0.5)))
		furry = np.isin(region, ["torso", "tail"]) | ((region == "leg") & (z > 0.45))
		col = col * np.where(furry, 0.72, 1.0)[:, None]
		# A darker line from the eye to the nose, a paler frost on the muzzle's sides.
		for e in self.eyes.values():
			col = mix(col, C["mask"] * 0.45, 0.85 * soft(e["c"], (0.074, 0.074, 0.07), 0.1) * face)
			rim = _len(P - e["c"]) / e["r"]
			col = mix(col, C["mask"] * 1.15 + 0.2 * C["brow"], (0.2 + 0.25 * smoothstep(0.2, 0.9, (P[:, 2] - e["c"][2]) / np.maximum(_len(P - e["c"]), 1e-6))) * smoothstep(1.18, 1.32, rim + 0.05 * rag) * smoothstep(2.1, 1.5, rim + 0.05 * rag) * face)
			col = mix(col, C["brow"], 0.35 * soft(e["c"] + np.array([e["sx"] * 0.0, -0.02, 0.115]), (0.09, 0.09, 0.03), 0.5) * face)
		# Ears: dark, with a pale rim and long pale hair in front.
		if ear.any():
			ec = np.tile(C["ear"], (len(P), 1))
			r = np.zeros(len(P))
			front = np.zeros(len(P))
			for sx in (-1, 1):
				q = (P - EAR * (sx, 1, 1)) @ self.ear_turn(sx)
				m = x * sx > 0
				r = np.where(m, np.hypot(q[:, 0], q[:, 2]) / (0.143 * EAR_K), r)
				front = np.where(m, smoothstep(-0.02, 0.03, q[:, 1] + 0.05 * (np.hypot(q[:, 0], q[:, 2]) < 0.12 * EAR_K)), front)
			ec = mix(ec, C["rim"], 0.9 * smoothstep(0.84, 0.97, r + 0.03 * rag))
			ec = mix(ec, C["ear"] * 0.6, 0.7 * front * smoothstep(0.75, 0.3, r + 0.1 * rag))
			col = np.where(ear[:, None], ec, col)
		nose = smoothstep(1.1, 0.95, _len((P - np.array([0, 1.965, 1.9])) / np.array([0.103, 0.085, 0.082]))) * face
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		hair = 1 + (0.17 * fine + 0.13 * clump) * (1 - nose) * (1 - 0.6 * ear)
		col = col * (light * hair * (1 - (0.4 - 0.2 * ear) * crease))[:, None]
		col = mix(col, rgb(27, 22, 24) * (1 + 1.6 * smoothstep(0.3, 0.95, nz))[:, None], nose)
		for sx in (-1, 1):
			col = mix(col, rgb(8, 6, 8), soft((sx * 0.049, 2.01, 1.885), (0.028, 0.045, 0.021)) * (nose > 0.3))
		col = mix(col, C["mask"] * 0.3, smoothstep(0.011, 0.004, ax) * smoothstep(1.88, 1.91, y) * (z < 1.845) * (region == "muzzle"))
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1.5, -0.5, 0.5, 1.5):
				gap = smoothstep(0.013, 0.004, np.abs(ax - LEG_X - i * 0.092)) * smoothstep(g + 0.12, g + 0.2, y) * smoothstep(g + 0.5, g + 0.4, y)
				col = mix(col, col * 0.4, gap * (region == "paw") * (z < 0.2))
		# The lips and the inside of the mouth: whatever the closed lips hide.
		lip = smoothstep(0.02, 0.006, np.abs(z - lips_z(P))) * smoothstep(1.62, 1.72, y)
		col = mix(col, rgb(24, 17, 19), 0.9 * lip * face)
		inn = smoothstep(0.006, 0.02, depth) * smoothstep(HINGE[1] - 0.03, HINGE[1] + 0.02, y) * face
		c = mix(np.tile(rgb(128, 58, 60), (len(P), 1)), rgb(34, 18, 21), smoothstep(1.82, 1.66, y))
		c = mix(c, rgb(202, 104, 108), smoothstep(0.078, 0.06, ax) * smoothstep(1.89, 1.85, y) * (nz > 0.15))
		c = c * (1 - 0.25 * smoothstep(0.012, 0.0, ax) * (nz > 0.15))[:, None]
		col = mix(col, c, inn)
		return mix(col, C["mask"] * 1.7, 0.8 * lid)

	def paint_all(self, raster, variant):
		P, N, M, K, S = raster
		here = K[M]
		here = here[here != Z.EYE]
		self.on = {EARS: here == EARS, "lid": np.isin(here, (Z.LID_UP, Z.LID_LOW))}
		skin = M & ~np.isin(K, (TOOTH, CLAW))
		self.on = {k: v[~np.isin(here, (TOOTH, CLAW))] for k, v in self.on.items()}
		img = super().paint_all((P, N, skin, np.where(K == EARS, EARS, K), S), variant)
		self.paint_locks(img, variant)
		return (np.floor(np.clip(img, 0, 1) * 63.99) * 4 + 2) / 255  # steps nobody sees in hair; the file is half as big

	def paint_locks(self, img, variant):
		C, H, rng = self.COATS[variant], self.hair, np.random.default_rng(12)
		n, cw, ch = H["n"], self.cw, self.ch
		grow = 7
		s = np.linspace(0, 1, grow)
		pts = np.stack([np.stack([np.interp(s * 3, range(4), H["p"][k, :, i]) for i in range(3)], 1) for k in range(n)])  # (n, 7, 3)
		root = H["root"]
		keep = 0.35 + 0.35 * smoothstep(1.75, 1.45, root[:, 2]) * (H["region"] == "torso")  # a lock keeps most of its root's colour, but darkens where it hangs below the band
		Q = root[:, None] + keep[:, None, None] * (pts - root[:, None])
		rag = np.repeat(rng.normal(0, 0.55, n), grow)
		reg = np.repeat(H["region"], grow)
		c = self.hue(Q.reshape(-1, 3), np.repeat(H["g"][:, 0], grow, 0), reg, rag, C).reshape(n, grow, 3)
		u, v = (np.arange(cw) + 0.5) / cw, (np.arange(ch) + 0.5) / ch
		along = np.stack([np.stack([np.interp(v, s, c[k, :, i]) for i in range(3)], 1) for k in range(n)])  # (n, ch, 3)
		hairs = rng.normal(0, 1, (n, 1, cw)) * 0.15 + rng.normal(0, 1, (n, ch, cw)) * 0.03
		ends = 0.5 + 0.5 * smoothstep(0.0, 0.5, v) + 0.24 * smoothstep(0.45, 1.0, v)
		edge = 1 - 0.18 * np.abs(2 * u - 1) ** 2
		occ = self.occlusion(root, H["g"][:, 0], reach=(0.25, 0.5))
		tone = np.exp(rng.normal(0, 0.1, n)) * (1 - 0.3 * occ)
		k = (ends[None, :, None] * edge[None, None] * (1 + hairs)) * tone[:, None, None]
		k = np.where(k > 1.05, 1.05 + 0.4 * (k - 1.05), k)  # no single lock may flash white
		out = along[:, :, None] * k[..., None]
		tip = smoothstep(0.55, 1.0, v)[None, :, None, None] * np.clip(0.5 + 2.2 * hairs, 0, 1)[..., None]
		out = mix(out, np.minimum(out * 1.12 + (0.05 if "frost" not in C else 0.12), 1), 0.45 * tip[..., 0])
		for (x, y), o in zip(self.cell_at, np.clip(out, 0, 1)):
			img[y:y + ch, x:x + cw] = o
		for i, (a, b) in enumerate(((rgb(214, 196, 158), rgb(250, 245, 230)), (C["claw"] * 0.4, C["claw"] * 0.88))):
			x, y = self.cell_at[self.LOCKS + i]
			img[y:y + ch, x:x + cw] = mix(np.tile(a, (ch, 1)), b, smoothstep(0.05, 0.6, v))[:, None]

	def make_texture(self, raster, variant, folder):
		path = super().make_texture(raster, variant, folder)
		with Image.open(path) as im:
			im.load()
		im.convert("RGB").save(path, optimize=True)
		return path

	def make_material(self, path):
		mat = super().make_material(path)
		if getattr(self, "looking", False):
			fur_locks.cull(mat)  # draft pictures: the hair is seen from outside only, as in the game
		return mat

	def eye_look(self, variant):
		return dict(super().eye_look(variant), iris=self.COATS[variant]["iris"], pupil=21, lid=0.7, lid_rgb=np.minimum(self.COATS[variant]["mask"] * 1.12, 1))

	def skin(self, ob, arm):
		"""The mouth folds shut, and every lock moves with the skin at its root."""
		me = ob.data
		plain = np.where(np.isin(self.kind, (TOOTH, CLAW, EARS)), Z.BODY, self.kind)
		at, R = np.array([v.co[:] for v in me.vertices]), self.roots
		tooth = self.kind == TOOTH
		w = np.where(plain == Z.BODY, self.jaw_w(R), 0)
		w[self.first:] = 0
		if tooth.any():  # a tooth belongs to one jaw
			ids = np.nonzero(tooth)[0]
			lower = swing(R[ids], GAPE)[:, 2] - lips_z(swing(R[ids], GAPE))
			upper = R[ids][:, 2] - lips_z(R[ids])
			w[ids] = np.abs(lower + 0.0) < np.abs(upper)
		fold = lambda P: P + w[:, None] * (swing(P, GAPE + 1.0) - P)
		self.kind = plain
		me.vertices.foreach_set("co", fold(R).astype(np.float32).ravel())
		super().skin(ob, arm)
		me.vertices.foreach_set("co", fold(at).astype(np.float32).ravel())
		me.update()
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(tooth)[0]:
			for g in ob.vertex_groups:
				g.remove([int(i)])
			(jaw if w[i] else head).add([int(i)], 1.0, "REPLACE")
		for i in np.nonzero((w > 0.02) & ~tooth)[0]:
			g = next((g.weight for g in me.vertices[int(i)].groups if g.group == head.index), 0)
			if g > 0:
				jaw.add([int(i)], g * float(w[i]), "REPLACE")
				head.add([int(i)], g * float(1 - w[i]), "REPLACE")
		N = np.array([v.normal[:] for v in me.vertices])
		for i, q in self.lit.items():
			N[i] = unit(0.15 * N[i] + 0.85 * q)
		me.normals_split_custom_set([tuple(N[lo.vertex_index]) for lo in me.loops])

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		z = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # starts at 0: the standing pose
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			# Lifts its nose and tests the air to one side, then the other.
			br = s(3)
			up = spline(f, [(0, 0), (12, 0.2), (24, 1), (44, 1), (58, 0.25), (72, 0)])
			look = spline(f, [(0, 0), (16, 1), (30, 0.9), (46, -1), (56, -0.8), (72, 0)])
			sniff = math.sin(TAU * f / 6) * up
			b["Spine"] = (Rx(0.7 * br), None)
			b["Chest"] = (Rx(2 * up + 0.6 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(6 * look) @ Rx(7 * up + 0.8 * br), None)
			b["Head"] = (Rz(8 * look) @ Ry(3 * look) @ Rx(5 * up + 1.2 * sniff), None)
			flick = pulse(t, 0.3, 0.05)
			ears(Rz(14 * flick) @ Rx(8 * flick), Rz(-14 * pulse(t, 0.72, 0.05)))
			tail(Rz(5 * s(1)), Rz(6 * z(1, -0.12)), Rz(7 * z(1, -0.22)))
		elif clip == "Walk":
			# Bear-like: the weight rolls from side to side over flat feet, the low head swings against it.
			b["Hips"] = (Rz(5 * s(1, 0.05)) @ Ry(5.5 * s(1, 0.02)), v(0.045 * s(1, 0.02), 0, -0.05 + 0.022 * s(2, 0.1)))
			b["Spine"] = (Rz(-5 * s(1, 0.05)) @ Ry(-3 * s(1)) @ Rx(-1.5), None)
			b["Chest"] = (Rz(-4.5 * s(1, 0.12)) @ Ry(-5.5 * s(1, 0.27)) @ Rx(-2 + 1.2 * s(2, 0.3)), v(0, 0, 0.02 * s(2, 0.35)))
			b["Neck"] = (Rz(5 * s(1, 0.14)) @ Rx(-16 + 2.5 * s(2, 0.15)), None)
			b["Head"] = (Rz(4 * s(1, 0.08)) @ Ry(4 * s(1, 0.24)) @ Rx(9 - 2 * s(2, 0.08)), None)
			ears(Rx(4 + 4 * s(2, 0.3)))
			tail(Rz(8 * s(1, 0.4)) @ Rx(-6 + 2 * s(2, 0.1)), Rz(9 * s(1, 0.27)) @ Rx(2 * s(2)), Rz(10 * s(1, 0.14)))
		elif clip in ("Run", "Flee"):
			# A bounding lope: the back humps up as the hind feet swing under, and stretches as they push off.
			fast = clip == "Flee"
			A = 1.0 if fast else 0.85
			hump = c(0.0)
			b["Hips"] = (Ry(2.5 * s(1, 0.1)) @ Rx(A * (8 * hump + 5 * c(0.28))), v(0, 0, -0.05 + 0.06 * A * math.cos(TAU * (t - 0.42) * 2) + 0.05 * A * hump))
			b["Spine"] = (Rx(A * (-14 * hump - 2)), None)
			b["Chest"] = (Ry(-3 * s(1, 0.2)) @ Rx(A * (-11 * hump - 1)), v(0, 0, 0.02 * c(0.55)))
			b["Neck"] = (Rx((-9 if fast else -6) + A * 9 * c(0.06)), None)
			b["Head"] = (Rx((8 if fast else 5) + A * 7 * c(0.12)), None)
			b["Jaw"] = (Rx(-9 - 3 * c(0.3) if fast else -3 - 2 * c(0.3)), None)
			ears(Rx(30 + 5 * s(2)) if fast else Rx(12 + 7 * c(0.4)))
			lift = -26 if fast else -17
			tail(Rx(lift - 9 * c(0.3)), Rx(-6 - 10 * c(0.42)), Rx(-2 - 11 * c(0.55)))
		elif clip == "Graze":
			# Nose along the ground, then it digs: one forepaw after the other scrapes the earth back under the chest.
			dig = smoothstep(0.38, 0.46, t) * smoothstep(0.92, 0.84, t)
			sn = 1 - dig
			q = math.sin(TAU * t * 8)
			b["Hips"] = (Rz(2 * q * dig) @ Rx(-4), v(0, 0, -0.03))
			b["Spine"] = (Rx(-6 + 0.6 * s(3)), None)
			b["Chest"] = (Rz(2 * s(1) * sn) @ Ry(4 * q * dig) @ Rx(-10 + 0.6 * s(3)), v(0, 0, -0.13))
			b["Neck"] = (Rz(9 * s(1) * sn - 2 * q * dig) @ Rx(-44 + 1.5 * s(4) * sn + 4 * dig), None)
			b["Head"] = (Rz(9 * s(1, 0.1) * sn) @ Rx(18 + 2.2 * s(12) * sn - 6 * dig + 1.5 * s(16) * dig), None)
			b["Jaw"] = (Rx(-1.5 * sn * (1 + s(12)) * 0.5), None)
			ears(Rx(-4 - 14 * pulse(t, 0.25, 0.05) + 10 * dig), Rx(-4 - 14 * pulse(t, 0.95, 0.05) + 10 * dig))
			tail(Rz(6 * s(2)) @ Rx(-4), Rz(7 * s(2, -0.12)), Rz(9 * s(2, -0.24)))
		elif clip == "Startle":
			# Sinks back on its haunches, rears up with the forepaws hanging, and snarls; then drops down hard.
			q = lambda *p: spline(f, p)
			up = q((0, 0), (4, -0.12), (12, 0.95), (15, 1), (24, 0.92), (30, 0.08), (32, -0.05), (36, 0))
			snarl = q((0, 0), (6, 0), (12, 1), (25, 0.9), (31, 0.15), (36, 0))
			shake = snarl * math.sin(TAU * f / 4.5)
			b["Hips"] = (Rx(34 * up), v(0, -0.1 * max(up, 0), q((0, 0), (4, -0.07), (13, 0.02), (24, 0.0), (31, -0.07), (36, 0))))
			b["Spine"] = (Rx(9 * up), None)
			b["Chest"] = (Ry(1.5 * shake) @ Rx(6 * up), None)
			b["Neck"] = (Rz(2.5 * shake) @ Rx(-14 * up), None)
			b["Head"] = (Rz(3 * shake) @ Ry(4 * snarl * math.sin(TAU * f / 9)) @ Rx(-20 * up + 7 * snarl), v(0, 0.02 * snarl, 0))
			b["Jaw"] = (Rx(-23 * snarl + 2 * shake), None)
			ears(Rx(q((0, 0), (4, -6), (10, 34), (26, 30), (36, 0))))
			tail(Rx(-22 * up), Rx(-10 * up) @ Rz(5 * shake), Rx(-4 * up) @ Rz(8 * shake))
		elif clip == "Struggle":
			# Braces low on its hind feet, wrenches from side to side and snaps at the rope.
			tw = 11 * s(1)
			pull = 0.5 + 0.5 * s(2, -0.1)
			b["Hips"] = (Rz(0.7 * tw) @ Ry(4 * s(1, 0.2)) @ Rx(6 + 7 * pull), v(0.05 * s(1), -0.08 - 0.1 * pull, -0.12 + 0.03 * pull))
			b["Spine"] = (Rz(-1.1 * tw) @ Ry(7 * s(1, 0.1)) @ Rx(3 * pull), None)
			b["Chest"] = (Rz(-tw) @ Ry(10 * s(1, 0.15)) @ Rx(-3 + 4 * pull), None)
			b["Neck"] = (Rz(20 * s(1, 0.32)) @ Rx(-6 + 9 * s(2, 0.3)), None)
			b["Head"] = (Rz(20 * s(1, 0.22)) @ Ry(-15 * s(1, 0.22)) @ Rx(2 + 7 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-12 - 11 * s(4)), None)
			ears(Rx(30 + 6 * s(3)))
			tail(Rz(14 * s(2)) @ Rx(-14), Rz(16 * s(2, -0.12)) @ Rx(-5), Rz(18 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(5) + 0.15 * s(10)
			sway = s(1)
			b["Hips"] = (Ry(2.5 * sway) @ Rx(1), v(0.03 * sway, 0, -0.09 + 0.012 * br))
			b["Spine"] = (Rx(-3 + 1.6 * br), v(0, 0, 0.02 * br))
			b["Chest"] = (Rx(-4 + 1.5 * br), v(0, 0, -0.09 + 0.025 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-27 + 3 * s(5, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(4 * sway) @ Rx(10 + 3 * s(5, -0.2)), None)
			b["Jaw"] = (Rx(-12 - 4 * s(5, -0.1)), None)
			ears(Rx(18 + 3 * br) @ Ry(-12), Rx(18 + 3 * br) @ Ry(12))
			tail(Rx(8 + 2 * sway), Rz(4 * sway) @ Rx(3), Rz(6 * s(1, -0.1)))
		return b

	def clear(self, leg, F, th, room=0.0):
		"""Lifts the ankle until neither the claws nor the heel of the pitched foot dip into the ground."""
		y0, z0 = leg["ground"].y - leg["fet"].y, -leg["fet"].z
		low = min((y0 + e) * math.sin(th) + z0 * math.cos(th) for e in (self.TOE, self.HEEL))
		F.z = max(F.z, room - low)
		return F, th

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
		return self.clear(leg, F, th, 0.05 * math.sin(math.pi * s)) if s >= 0 else (F, th)

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle" and front:
			w = spline(f, [(0, 0), (6, 0), (13, 1), (25, 1), (30, 0), (36, 0)])
			paw = math.sin(TAU * (f / 12 + (0 if side > 0 else 0.5))) * w
			return self.air_follow(P, leg, dy=(0.12 + 0.07 * paw) * w, dz=(0.16 + 0.07 * paw) * w, pitch=-38 + 8 * paw, blend=0.2)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.1 if key == "FL" else 0.6)))
			return self.air_follow(P, leg, dy=0.16 * w, dz=0.16 * w, pitch=-26 * w, blend=0.15)
		if clip == "Graze" and front:
			dig = smoothstep(0.38, 0.46, t) * smoothstep(0.92, 0.84, t)
			F, th = self.stance(P, leg)
			if dig <= 0:
				return F, th
			u = (t * 8 + (0 if side > 0 else 0.5)) % 1.0
			if u < 0.5:  # the pull: down, back, claws in
				k = u / 0.5
				dy, dz, p = 0.2 - 0.34 * k, 0.0, -4 - 14 * k
			else:
				k = (u - 0.5) / 0.5
				e = k * k * (3 - 2 * k)
				dy, dz, p = -0.14 + 0.34 * e, 0.15 * math.sin(math.pi * k), -18 + 14 * e - 14 * math.sin(math.pi * k)
			G = leg["fet"] + Vector((-side * 0.05 * dig, dy * dig, 0))
			return self.clear(leg, G, math.radians(p * dig), dz * dig)
		return None

	# -- pictures --
	def view(self, name):
		"""More headroom than usual: it rears up."""
		self.HI = (*Wolverine.HI[:2], 4.1)
		try:
			return super().view(name)
		finally:
			del self.HI

	def load(self, path, loc, yaw):
		out = super().load(path, loc, yaw)
		for ob in bpy.data.objects:
			if ob.type == "MESH" and ob.vertex_groups:
				for m in ob.data.materials:
					if m and not any(n.type == "BSDF_TRANSPARENT" for n in m.node_tree.nodes):
						fur_locks.cull(m)
		return out

	def draft(self, args):
		self.looking = True
		super().draft(args)


def part(rng, d):
	"""How far the two tips of a lock part, up and down."""
	return rng.uniform(-0.12, 0.12) * float(np.linalg.norm(d))


def unit_rows(v):
	return v / np.maximum(_len(v), 1e-9)[:, None]


if __name__ == "__main__":
	main(Wolverine)
