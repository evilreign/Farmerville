"""Farmerville striped skunk generator (Blender 5.x, run as a Python module).

    python assets/blender/skunk.py --preview     # options in zone6_common.py

One mesh, rig and set of clips; four coats: Striped, Brown, Cream, Smoke. Stripes only (never the spotted skunk).

Proportions measured on side-on and front-on photos, as shares of the height of the back (1.6 studs with the fur):
nose to rump 1.6 to 2.0, head length 0.5, eye at 0.43 of the head from the nose, ear at 0.84, head depth at the eye 0.5 and
width 0.65 of its length, clear leg under the belly 0.23, body as wide as it is high, the plume 0.6 wide and 1.2 or
more long, the front claws 0.1.

The fur is all geometry on one texture: long locks that lie along the body (body_locks), and the plume's own curved, two-pointed
locks round a thick core (plume_locks), painted in a strip of their own at the top of the texture. The mouth is modelled
open, with teeth and a tongue, then folded shut for the rest pose, as on the lion.

@@DOC@@
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_tufts  # noqa: E402
import zone6_common as Z  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, fur_strands, mix, noise3, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone8_common import SIDES, TAU, Zone8Animal, main  # noqa: E402

LEG_X = 0.3
# (y, z) of the joints, the ankle, and where the foot meets the ground.
FRONT = dict(top=(0.4, 0.86), joint=(0.25, 0.48), foot=(0.42, 0.13), ground=0.48)
BACK = dict(top=(-0.98, 0.92), joint=(-0.83, 0.51), foot=(-1.07, 0.13), ground=-0.95)
NECK_A, NECK_B = (0, 0.45, 0.96), (0, 0.98, 1.08)
# (y, z, radius of the core) along the plume.
TAIL = [(-1.36, 1.17, 0.23), (-1.66, 1.38, 0.29), (-1.86, 1.66, 0.39), (-2.02, 1.94, 0.45), (-2.27, 2.17, 0.45), (-2.6, 2.23, 0.4), (-2.9, 2.08, 0.29), (-3.09, 1.86, 0.13)]
TAILS = 5
TAIL_S = np.linspace(0, 1, TAILS + 1)

# The head is drawn level, round the middle of the skull, then set on the neck with the nose a little down.
SKULL, DIP = np.array([0, 1.16, 1.1]), -12
HEAD_R = rot_x(DIP)
HINGE = np.array([0, 0.12, -0.115])  # of the jaw
GAPE = 20  # degrees the mouth is modelled open
EAR = np.array([0.222, -0.045, 0.125])
TOOTH, TONGUE, EARS, CLAW = 4, 5, 6, 7  # vertex kinds until the skin is on
CANINES = (((0.05, 0.442, 0.012), (0.047, 0.442, -0.046), 0.0165), ((0.036, 0.445, -0.012), (0.036, 0.443, 0.034), 0.0135))  # upper, lower: root, tip (z from the lips), radius
ARCH = [(0.088, 0.22), (0.082, 0.3), (0.068, 0.385), (0.05, 0.436), (0.026, 0.46), (0, 0.467)]  # the tooth row, x and y


def from_head(p):
	return tuple(SKULL + HEAD_R @ np.asarray(p, float))


def to_head(P):
	return (P - SKULL) @ HEAD_R


def lips_z(q):
	"""Height of the closed lips on the head as drawn."""
	return -0.112 - 0.022 * smoothstep(0.42, 0.2, q[:, 1]) - 0.008 * smoothstep(0.0, 0.06, np.abs(q[:, 0]))


def gait(speed, frames, duty, **kw):
	return dict(duty=duty, exc=speed * duty * frames / 24, **kw)


def torso_w(P):
	y = P[:, 1]
	wh = smoothstep(-0.15, -0.85, y)
	wc = smoothstep(-0.25, 0.45, y)
	return {"Hips": wh, "Chest": wc * (1 - wh), "Spine": (1 - wh) * (1 - wc)}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = np.clip(1 - t / 0.6, 0, 1)
	wh = np.clip((t - 0.6) / 0.4, 0, 1) * 0.75
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


class Skunk(Zone8Animal):
	SPECIES = "Skunk"
	VARIANTS = ["Striped", "Brown", "Cream", "Smoke"]
	VOXEL = 0.0125
	TRIS = 2900
	MAX_TRIS = 9500
	TEX_RES = 1024
	MAX_KB = 3072
	LO, HI = (-1.0, -3.55, -0.05), (1.0, 1.95, 3.2)
	SIZE = ((1.0, 1.7), (4.6, 5.6), (2.7, 3.2))
	CLIPS = {"Idle": 96, "Walk": 20, "Run": 13, "Graze": 96, "Startle": 36, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": gait(1.25, 20, 0.64, lift=0.13, flex=38, phase={"BL": 0.0, "FL": 0.24, "BR": 0.5, "FR": 0.74}),
		"Run": gait(4.6, 13, 0.38, lift=0.2, flex=55, phase={"BL": 0.0, "BR": 0.12, "FL": 0.46, "FR": 0.6}),
		"Flee": gait(7.2, 11, 0.32, lift=0.24, flex=65, phase={"BL": 0.0, "BR": 0.07, "FL": 0.46, "FR": 0.55}),
	}
	TOE, HEEL, SHIFT_MAX, SOLE = 0.17, -0.14, 0.12, 0.3
	IRIS = 40
	EYE = dict(r=0.05, sink=0.66, origin=from_head((0.02, 0.2, 0.052)), aim=tuple(HEAD_R @ unit((0.9, 0.3, 0.1))), gaze=tuple(unit((0.74, 0.66, 0.12))))
	LID = dict(open=42, low=-42, close=46, low_close=14, angry=14)
	SQUINT_COVER = (0.28, 0.72)  # the pupil has to show in the dark face
	LID_KIT = dict(angry=8, cover=0.37, rise=0.08, thick=(1.075, 1.05))
	NECK = dict(at=(0, 0.84, 1.04), axis=(0, 0.93, 0.36), reach=1.0)
	SNOUT_Y, SNOUT_MAX = 1.58, 0.14
	HEAD_LOOK = (0, -0.05, -0.05, 1.25)
	STRIP = 0.93  # the body's share of the texture's height; the plume's locks are painted above it
	CELLS = 8  # locks in each of the strip's two rows: dark ones, white ones
	BODY_LOCKS, PLUME_LOCKS = 940, 510

	def make_eye(self, sx):
		"""The eyes slant down a little towards the nose."""
		e = super().make_eye(sx)
		a = sx * math.radians(12)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		if not hasattr(self, "_tail"):
			n = list(range(len(TAIL)))
			out = np.array([[0] + [spline(v, [(i, p[a]) for i, p in zip(n, TAIL)]) for a in (0, 1, 2)] for v in np.linspace(0, len(TAIL) - 1, 30)])
			L = np.concatenate([[0], np.cumsum(_len(np.diff(out[:, :3], axis=0)))])
			self._tail = out[:, :3], out[:, 3], L / L[-1]
		return self._tail

	def tail_at(self, P):
		"""Per point: how far along the plume (0..1), the way the plume runs there, and the angle round it from its upper side (degrees)."""
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad, margin=9)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
		G = np.gradient(pts, axis=0)
		D = np.stack([np.interp(s, S, G[:, i]) for i in range(3)], 1)
		D /= _len(D)[:, None]
		C = np.stack([np.interp(s, S, pts[:, i]) for i in range(3)], 1)
		up = np.stack([0 * s, D[:, 2], -D[:, 1]], 1)  # the side that faces forward when the tail stands
		q = P - C
		return s, D, np.degrees(np.arctan2(np.abs(q[:, 0]), (q * up).sum(1)))

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(float(np.interp(s, S, pts[:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -1.0, 1.05), (0, -0.45, 1.08), "Root"),
			"Spine": ((0, -0.45, 1.08), (0, 0.05, 1.05), "Hips"),
			"Chest": ((0, 0.05, 1.05), (0, 0.5, 1.02), "Spine"),
			"Neck": ((0, 0.5, 1.02), NECK_B, "Chest"),
			"Head": (NECK_B, from_head((0, 0.5, 0)), "Neck"),
			"Jaw": (from_head(HINGE), from_head((0, 0.46, -0.16)), "Head"),
		}
		for s, sx in SIDES.items():
			c = EAR * (sx, 1, 1)
			B["Ear" + s] = (from_head(c - (sx * 0.05, 0, 0.05)), from_head(c + (sx * 0.05, 0, 0.07)), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(TAILS):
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

		def hell(c, r, rot=None):  # on the head as drawn
			return lambda P: sd_ellipsoid(to_head(P), c, r, rot)

		def hcone(a, b, r1, r2, sx=1.0):
			f = cone(a, b, r1, r2, sx)
			return lambda P: f(to_head(P))
		# A pear: broad low rump, back highest over the hips, falling to the neck; the belly hangs close to the ground.
		add("barrel", cone((0, -0.82, 1.03), (0, 0.42, 0.92), 0.53, 0.37, 1.02), 0, torso_w, "torso")
		add("rump", ell((0, -0.98, 0.98), (0.55, 0.6, 0.57), rot_x(-8)), 0.2, torso_w, "torso")
		add("belly", ell((0, -0.35, 0.8), (0.5, 0.95, 0.43)), 0.25, torso_w, "torso")
		add("chest", ell((0, 0.42, 0.86), (0.4, 0.42, 0.42)), 0.2, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.1 + 0.45 * smoothstep(0.95, 0.6, P[:, 2])))(s)
			add("shoulder" + s, ell((sx * 0.27, 0.42, 0.8), (0.2, 0.28, 0.33), rot_x(-14)), 0.15, fore, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.1 + 0.6 * smoothstep(1.05, 0.6, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.31, -0.95, 0.76), (0.24, 0.36, 0.4), rot_x(12)), 0.15, thigh, "torso")
		add("neck", cone(NECK_A, NECK_B, 0.42, 0.275), 0.2, neck_w, "torso")
		# A small wedge of a head: flat broad skull, one long gentle line down to a blunt nose.
		hw = const_w(Head=1)
		add("skull", hell((0, -0.01, 0.008), (0.262, 0.3, 0.222), rot_x(-4)), 0.12, hw, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, hell((sx * 0.135, 0.02, -0.075), (0.15, 0.225, 0.15), rot_z(sx * 14)), 0.08, hw, "head")
		add("bridge", hcone((0, 0.13, 0.072), (0, 0.45, -0.022), 0.155, 0.076), 0.1, hw, "head")
		add("muzzle", hcone((0, 0.14, -0.05), (0, 0.44, -0.062), 0.165, 0.09, 1.05), 0.07, hw, "muzzle")
		add("jaw", hcone((0, 0.05, -0.14), (0, 0.42, -0.13), 0.12, 0.066, 1.1), 0.05, hw, "muzzle")
		add("nose", hell((0, 0.53, -0.022), (0.06, 0.05, 0.05), rot_x(-10)), 0.025, hw, "nose")
		for s, sx in SIDES.items():
			add("brow" + s, hcone((sx * 0.085, 0.27, 0.085), (sx * 0.165, 0.13, 0.105), 0.035, 0.035), 0.06, hw, "head")
		pts, rad, S = self.tail()

		def tail_w(P):
			s = self.tail_at(P)[0]
			c = [np.ones(len(P))] + [smoothstep(b - 0.11, b + 0.11, s) for b in TAIL_S[1:TAILS]] + [np.zeros(len(P))]
			wh = 0.7 * smoothstep(0.16, 0.0, s)
			w = {f"Tail{i + 1}": (c[i] - c[i + 1]) * (1 - wh) for i in range(TAILS)}
			w["Hips"] = wh
			return w
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.16, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.2, 0.15, 0.108)), ("B", BACK, "Hips", (0.25, 0.17, 0.108))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.75 * np.clip(1 - t / 0.6, 0, 1)
					wl = 0.5 * np.clip((t - 0.72) / 0.28, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.12, upper_w, "leg", 0.02)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.05, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg", 0.02)
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.24, 0.1, P[:, 2])))(n)
				g = L["ground"]
				if fb == "F":  # a broad digger's hand
					add("paw" + fb + s, ell((x, g + 0.01, 0.07), (0.118, 0.15, 0.075)), 0.05, w, "paw")
				else:  # the whole sole on the ground, heel and all
					add("paw" + fb + s, cone((x, g - 0.13, 0.07), (x, g + 0.09, 0.06), 0.08, 0.098), 0.05, w, "paw")
				for i in range(5):
					ty, tx = self.toe(fb, i)
					add(f"toe{fb}{s}{i}", ell((x + tx, ty, 0.04), (0.029, 0.055, 0.042)), 0.018, w, "paw")
		return out

	@staticmethod
	def toe(fb, i):
		"""(y, x from the middle of the paw) of toe i, 0..4."""
		u = i - 2
		return (FRONT["ground"] + 0.125 if fb == "F" else BACK["ground"] + 0.165) - 0.0125 * u * u, 0.049 * u

	# -- mouth: drawn with the lips closed; sdf() drops the lower jaw by GAPE and skin() folds it shut again --
	def swing(self, P, deg):
		h = np.array(from_head(HINGE))
		return (P - h) @ rot_x(deg).T + h

	def halves(self, P):
		"""Distances to the head above the lips and to the lowered jaw."""
		q = to_head(P)
		up = np.maximum(self.shut_sdf(P), lips_z(q) - q[:, 2])
		up = np.maximum(up, -sd_ellipsoid(q, (0, 0.31, -0.118), (0.068, 0.13, 0.04)))  # a hollow palate
		C = self.swing(P, GAPE)
		c = to_head(C)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(HINGE[1] + 0.0, HINGE[1] + 0.07, c[:, 1])
		low = np.maximum(self.shut_sdf(C) * (1 - t) + own * t, c[:, 2] - lips_z(c))
		return up, low

	def shut_sdf(self, P):
		return Z.Animal.sdf(self, P)

	def near_mouth(self, P, back=0.0):
		h = from_head(HINGE)
		return (P[:, 1] > h[1] - back) & (_len(P - h) < 0.62)

	def sdf(self, P):
		out = self.shut_sdf(P)
		m = self.near_mouth(P)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - from_head(HINGE)[1]))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		h = from_head(HINGE)
		m, w = self.near_mouth(P, 0.06), np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m])
			w[m] = smoothstep(-0.008, 0.008, up - low) * smoothstep(h[1] - 0.05, h[1] + 0.08, P[m][:, 1])
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	# -- mesh --
	@staticmethod
	def ear_turn(sx):
		return rot_z(-sx * 36) @ rot_y(sx * 34) @ rot_x(-8)

	def ear_mesh(self, sx, n=10):
		"""A small round cup. (points, faces)"""
		q = [(0.05, 0.022), (0.085, 0.008), (0.09, -0.008), (0.078, -0.012), (0.055, 0.004), (0.0, 0.012)]  # radius, how far back
		V, F = [(0, 0.03, 0)], []
		for rho, y in q:
			for i in range(n if rho else 1):
				a = TAU * i / n
				V.append((rho * math.cos(a) * 0.95, y, rho * math.sin(a) * 1.02))
		V = np.array(V) * (1, -1, 1)
		at = lambda ring, i: 0 if ring == 0 else 1 + (ring - 1) * n + i % n
		last = len(V) - 1
		for i in range(n):
			F.append((0, at(1, i), at(1, i + 1)))
			for k in range(1, len(q) - 1):
				F.append((at(k, i), at(k + 1, i), at(k + 1, i + 1), at(k, i + 1)))
			F.append((at(len(q) - 1, i), last, at(len(q) - 1, i + 1)))
		a, b, c = V[list(F[0])]
		if np.cross(b - a, c - a)[1] > 0:  # the back's faces look backwards
			F = [f[::-1] for f in F]
		return np.array([from_head(EAR * (sx, 1, 1) + self.ear_turn(sx) @ v * 1.12) for v in V]), F

	def extras(self):
		"""What is too fine for the field, drawn by hand: (kind, side, points, faces, bone). Mouth parts are on the closed head."""
		out = []

		def hull(a, F, c):
			return [f if np.dot(np.cross(a[f[1]] - a[f[0]], a[f[2]] - a[f[0]]), a[list(f)].mean(0) - c) > 0 else f[::-1] for f in F]

		def spike(pts, rad, n):
			"""A pointed, bent cone through pts."""
			V, F = [], []
			for j, (p, r) in enumerate(zip(pts[:-1], rad)):
				d = unit(np.array(pts[j + 1]) - p)
				e = unit(np.cross(d, (1, 0.02, 0) if abs(d[0]) < 0.8 else (0, 1, 0)))
				g = np.cross(d, e)
				V += [np.array(p) + r * (math.cos(TAU * i / n) * e + math.sin(TAU * i / n) * g) for i in range(n)]
			V.append(np.array(pts[-1]))
			V = np.array(V)
			for j in range(len(pts) - 2):
				for i in range(n):
					k = (i + 1) % n
					F += [(j * n + i, j * n + k, (j + 1) * n + k), (j * n + i, (j + 1) * n + k, (j + 1) * n + i)]
			b = (len(pts) - 2) * n
			F += [(b + i, b + (i + 1) % n, len(V) - 1) for i in range(n)]
			mid = lambda f: np.mean([np.array(pts[min(i // n, len(pts) - 1)]) for i in f], 0)
			return V, [f if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), V[list(f)].mean(0) - mid(f)) > 0 else f[::-1] for f in F]
		lip = lambda x, y: float(lips_z(np.array([[x, y, 0.0]]))[0])
		for up, (a, b, r) in zip((True, False), CANINES):
			for sx in (-1, 1):
				pts = [(sx * p[0], p[1], lip(p[0], p[1]) + p[2]) for p in (a, np.add(a, b) / 2 + (0, 0.004, 0), b)]
				V, F = spike(pts, (r, r * 0.72), 5)
				out.append((TOOTH, up, V, F, "Head" if up else "Jaw"))
		arch = np.array(ARCH)
		row = np.concatenate([arch * (-1, 1), arch[-2::-1]])
		along = np.concatenate([[0], np.cumsum(_len(np.diff(row, axis=0)))])
		n = 20
		at = np.stack([np.interp(np.linspace(0, along[-1], n + 1), along, row[:, i]) for i in (0, 1)], 1)
		for up in (True, False):
			q = at * (1, 1) if up else at * 0.9 + (0, 0.026)
			sign = -1 if up else 1
			V, F = [], []
			for i, (x, y) in enumerate(q):
				z, h = lip(abs(x), y), (0.019 if up else 0.015) if i % 2 else (0.011 if up else 0.008)
				back = np.array([x * 0.86, y - 0.012])
				V += [(x, y, z - sign * 0.012), (x * 0.985, y - 0.002, z + sign * h), (*back, z - sign * 0.012)]
			V = np.array(V)
			for i in range(n):
				a, b = 3 * i, 3 * i + 3
				c = (V[a] + V[a + 1] + V[a + 2] + V[b] + V[b + 1] + V[b + 2]) / 6
				F += hull(V, [(a, b, b + 1), (a, b + 1, a + 1), (a + 1, b + 1, b + 2), (a + 1, b + 2, a + 2)], c)
			out.append((TOOTH, up, V, F, "Head" if up else "Jaw"))
		rows = []
		for y, w, h in ((0.16, 0.035, 0.008), (0.24, 0.045, 0.016), (0.33, 0.046, 0.017), (0.4, 0.036, 0.011), (0.435, 0.018, 0.002)):
			z = lip(0.03, y)
			rows += [(w * x, y - 0.012 * x * x, z + h - 0.016 * x * x - 0.005 * (x == 0)) for x in (-1, -0.5, 0, 0.5, 1)]
		V = np.array(rows)
		out.append((TONGUE, False, V, [(5 * j + i, 5 * j + i + 1, 5 * j + i + 6, 5 * j + i + 5) for j in range(4) for i in range(4)], "Jaw"))
		for s, sx in SIDES.items():
			V, F = self.ear_mesh(sx)
			out.append((EARS, s, V, F, "Ear" + s))
			for fb in "FB":
				long = 0.15 if fb == "F" else 0.07
				for i in range(5):
					ty, tx = self.toe(fb, i)
					x, y, k = sx * LEG_X + tx, ty + 0.035, 1 - 0.06 * (i - 2) ** 2
					fan = 0.1 * (i - 2)
					pts = [(x, y, 0.047), (x + fan * long * 0.5, y + long * 0.55 * k, 0.05 if fb == "F" else 0.036), (x + fan * long, y + long * k, 0.01)]
					V, F = spike(pts, (0.0155, 0.0115) if fb == "F" else (0.013, 0.01), 4 if fb == "F" else 3)
					out.append((CLAW, s, V, F, f"Leg{fb}{s}_Hoof"))
		return out

	def build_mesh(self):
		"""The pipeline's mesh, but the head is blown up while it is thinned out, so that it keeps more triangles than the back;
		plus the extras."""
		c, R, more = SKULL + (0, 0.15, -0.02), 0.48, 1.8
		nets = Z.surface_nets

		def blow(V):
			d = V - c
			r = np.maximum(_len(d), 1e-9)
			return c + d * ((r + more * np.minimum(r, R)) / r)[:, None]

		def shrink(V):
			d = V - c
			r = np.maximum(_len(d), 1e-9)
			return c + d * (np.where(r < R * (1 + more), r / (1 + more), r - more * R) / r)[:, None]
		smooth = Z.laplacian_smooth

		def smooth_and_blow(verts, quads):
			V = smooth(verts, quads)
			V[:, 2] = np.maximum(V[:, 2], 0)
			self.low = blow(V)[:, 2].min()
			return blow(V) - (0, 0, self.low)  # the pipeline flattens what lies under the ground
		eye_mesh = self.eye_mesh
		self.eye_mesh = lambda e: ([], [], [])
		Z.laplacian_smooth = smooth_and_blow
		try:
			ob = super().build_mesh()
		finally:
			Z.laplacian_smooth = smooth
			del self.eye_mesh
		del nets
		V = shrink(np.array([v.co[:] for v in ob.data.vertices]) + (0, 0, self.low))
		V[:, 2] = np.where(V[:, 2] < 0.006, 0, V[:, 2])
		V = [tuple(v) for v in V]
		F = [tuple(p.vertices) for p in ob.data.polygons]
		self.kind, self.side, self.bone_of = [Z.BODY] * len(V), [""] * len(V), {}
		for s, e in self.eyes.items():
			ev, ef, ek = eye_mesh(e)
			n = len(V)
			V += [tuple(float(x) for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			self.kind += ek
			self.side += [s] * len(ev)
		for kind, side, v, f, bone in self.extras():
			n = len(V)
			if kind in (TOOTH, TONGUE):
				v = np.array([from_head(p) for p in v])
				if bone == "Jaw":
					v = self.swing(v, -GAPE)
				side = ""
			V += [tuple(p) for p in v]
			F += [tuple(n + i for i in q) for q in f]
			self.kind += [kind] * len(v)
			self.side += [""] * len(v)
			self.bone_of.update({n + i: bone for i in range(len(v))})
		self.kind, self.side = np.array(self.kind), np.array(self.side)
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		print(f"{self.SPECIES}: {sum(len(f) - 2 for f in F)} triangles without the fur", flush=True)
		return ob

	def unwrap(self, ob):
		"""Limbs, plume, trunk and the inside of the mouth are unwrapped apart, or parts that lie behind one another could share texels."""
		me = ob.data
		k = np.array([self.kind[p.vertices[0]] for p in me.polygons])
		C = np.array([p.center[:] for p in me.polygons])
		region = self.regions(C)
		inside = (self.in_mouth(C) > 0.5) & (k == 0)
		label = np.select([k == Z.EYE, (k == Z.LID_UP) | (k == Z.LID_LOW), k == EARS, k == CLAW, k >= TOOTH, inside, region == "tail", np.isin(region, ["leg", "paw"]) & (C[:, 2] < 0.62)],
			[1, 2, 3, 4, 5, 6, 7, np.where(C[:, 0] > 0, 8, 9) + 2 * (C[:, 1] > -0.2)], 0)
		dense = {0: 1.0, 1: 3.0, 2: 1.8, 3: 2.2, 4: 1.2, 5: 2.4, 6: 2.0, 7: 0.75}
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for g in np.unique(label):
			me.polygons.foreach_set("select", label == g)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for g in np.unique(label):
			ps = [p for p, m in zip(me.polygons, label == g) if m]
			flat = 0.0
			for p in ps:
				q = np.array([uv[i].uv[:] for i in p.loop_indices])
				flat += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2
			fix = math.sqrt(sum(p.area for p in ps) / max(flat, 1e-9))
			for p in ps:
				s = dense.get(int(g), 1.0)
				if g == 0 and to_head(np.array(p.center[:])[None])[0, 1] > -0.3:
					s = 1.8
				for i in p.loop_indices:
					uv[i].uv = uv[i].uv * (fix * s * 0.2)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.005)
		bpy.ops.object.mode_set(mode="OBJECT")

	def regions(self, P):
		return super().regions(self.closed(P))

	def in_mouth(self, P):
		"""1 on the faces the closed lips hide."""
		m, out = self.near_mouth(P), np.zeros(len(P))
		if m.any():
			out[m] = smoothstep(-0.006, -0.016, self.shut_sdf(self.closed(P[m])))
		return out

	# -- the coat --
	COATS = {
		"Striped": dict(coat=rgb(27, 24, 26), sheen=rgb(82, 73, 74), warm=rgb(44, 32, 29), white=rgb(243, 239, 229), root=rgb(196, 184, 164), nose=rgb(38, 32, 34), inner=rgb(92, 72, 70), claw=rgb(206, 184, 164), iris=rgb(163, 105, 50)),
		"Brown": dict(coat=rgb(66, 41, 29), sheen=rgb(128, 90, 63), warm=rgb(84, 50, 32), white=rgb(240, 222, 184), root=rgb(206, 174, 126), nose=rgb(48, 33, 29), inner=rgb(128, 88, 74), claw=rgb(210, 184, 152), iris=rgb(167, 108, 52)),
		"Cream": dict(coat=rgb(206, 164, 112), sheen=rgb(238, 207, 160), warm=rgb(190, 140, 88), white=rgb(253, 250, 242), root=rgb(232, 212, 178), nose=rgb(158, 104, 94), inner=rgb(226, 172, 150), claw=rgb(236, 218, 194), iris=rgb(144, 91, 48), lid=rgb(160, 118, 82)),
		"Smoke": dict(coat=rgb(103, 100, 101), sheen=rgb(164, 160, 160), warm=rgb(90, 85, 86), white=rgb(246, 246, 246), root=rgb(200, 201, 206), nose=rgb(56, 54, 60), inner=rgb(140, 124, 128), claw=rgb(214, 206, 200), iris=rgb(165, 112, 60)),
	}

	def flow(self, P, region):
		"""The way the hair lies: from the nose over the head, back along the body and down its sides, down the legs, out along the plume."""
		x, y, z = P.T
		f = np.tile([0.0, -1.0, -0.12], (len(P), 1))
		side = smoothstep(0.12, 0.45, np.abs(x)) * smoothstep(1.5, 0.9, z)
		f[:, 2] -= 0.75 * side + 0.35 * smoothstep(0.75, 0.45, z)
		limb = np.where(region == "leg", 1.0, smoothstep(0.75, 0.45, z) * (region == "torso") * smoothstep(0.1, 0.25, np.abs(x)))
		f = mix(f, np.array([0, -0.35, -1.0]), limb)
		f[region == "paw"] = (0, 1, -0.35)
		q = to_head(P)
		face = smoothstep(-0.32, 0.0, q[:, 1])
		away = (q - np.array([0, 0.62, -0.05])) @ HEAD_R.T
		f = mix(f, away / _len(away)[:, None], face * np.isin(region, ["head", "muzzle", "nose", "torso"]))
		t = region == "tail"
		if t.any():
			f[t] = self.tail_at(P[t])[1]
		return f

	def stripes(self, P):
		"""How white each point of the trunk and head is, 0..1: the nape patch, the two stripes it splits into, and the blaze."""
		x, y, z = P.T
		q = to_head(P)
		ang = np.degrees(np.arctan2(np.abs(x), z - np.interp(y, (-1.5, 0.4, 0.9), (0.86, 0.78, 0.92))))
		mid = np.interp(y, (-1.62, -1.3, -0.8, -0.1, 0.35, 0.68, 0.8), (44, 47, 50, 48, 38, 20, 0))
		half = np.interp(y, (-1.62, -1.3, -0.6, 0.1, 0.5, 0.75, 0.95), (15, 14, 13, 14, 20, 32, 52))
		w = smoothstep(3.5, -3.5, np.abs(ang - mid) - half)
		w = w * smoothstep(-0.05, -0.12, q[:, 1] + 0.35 * np.abs(q[:, 0]))  # it starts between the ears
		blaze = smoothstep(0.008, -0.004, np.abs(q[:, 0]) - np.interp(q[:, 1], (-0.07, 0.05, 0.18, 0.3, 0.42), (-0.004, 0.017, 0.022, 0.014, -0.006))) * (q[:, 2] > -0.02) * (q[:, 1] > -0.06) * (q[:, 1] < 0.42)
		return np.maximum(w, blaze)

	@staticmethod
	def tail_white(s, ang):
		"""The same down the plume: the stripes run on along its sides, then the white tip."""
		side = smoothstep(34, 14, np.abs(ang - 78)) * np.interp(s, (0, 0.25, 0.7, 1), (1, 1, 0.75, 0.8))
		return np.maximum(side, smoothstep(0.8, 0.92, s))

	def lock_sites(self, P, N):
		"""Long locks all over the trunk, longest on the nape, the rump and under the belly; short ones on the cheeks and the upper
		legs; none on the face, ears, feet, plume."""
		region = self.regions(P)
		q = to_head(P)
		x, y, z = P.T
		torso, leg, head = region == "torso", region == "leg", region == "head"
		length = 0.3 + 0.08 * smoothstep(0.35, 0.7, y) * (z > 1.0) + 0.06 * smoothstep(-0.8, -1.3, y) - 0.1 * smoothstep(0.85, 1.05, y)
		length = np.where(leg | (z < 0.55), 0.14 + 0.14 * smoothstep(0.3, 0.7, z), length)
		# On the head it gets shorter and shorter towards the face, and ends behind the eyes on a wavering line.
		length = np.minimum(length, np.interp(q[:, 1], (-0.3, -0.12, 0.02, 0.12), (0.3, 0.18, 0.13, 0.1)))
		front = 0.1 - 0.05 * smoothstep(0.02, 0.14, q[:, 2]) + 0.035 * np.sin(41 * q[:, 2]) * np.sin(23 * np.abs(q[:, 0]) + 1)
		ok = (torso & (q[:, 1] < front) & (z > 0.34)) | (leg & (z > 0.32)) | (head & (q[:, 1] < front))
		ok &= self.shut_sdf(P + N * 0.07) > 0.035  # not down in a fold
		for sx in (-1, 1):
			ok &= _len(q - EAR * (sx, 1, 1)) > np.where(q[:, 1] < EAR[1] - 0.03, 0.085, 0.115)
		ok &= self.jaw_w(P) == 0
		return ok * np.where(N[:, 2] < -0.75, 0.4, 1.0) * np.where(q[:, 1] > -0.2, 1.0, 0.6), length, self.flow(P, region)

	def plume_sites(self, P, N):
		s, D, _ = self.tail_at(P)
		on = (self.regions(P) == "tail") & (s > 0.03)
		length = np.interp(s, (0, 0.12, 0.35, 0.7, 0.9, 1), (0.34, 0.46, 0.62, 0.66, 0.6, 0.52))
		return on * np.interp(s, (0, 0.2, 1), (0.7, 1, 1)), length, D

	def add_faces(self, me, V, faces, uvs, normals):
		"""me plus n pieces: V (n, k, 3), the same faces in each, uvs and normals (n, k, ..)."""
		k, base = V.shape[1], len(me.vertices)
		uvd = me.uv_layers.active.data
		polys = [tuple(p.vertices) for p in me.polygons]
		uv = [tuple(uvd[i].uv) for p in me.polygons for i in p.loop_indices]
		nrm = [tuple(c.vector) for c in me.corner_normals]
		for i in range(len(V)):
			for f in faces[i] if isinstance(faces, list) else faces:
				polys.append(tuple(base + k * i + j for j in f))
				uv += [tuple(uvs[i, j]) for j in f]
				nrm += [tuple(normals[i, j]) for j in f]
		new = bpy.data.meshes.new(me.name)
		new.from_pydata([v.co[:] for v in me.vertices] + V.reshape(-1, 3).tolist(), [], polys)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uv, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(nrm)
		return new

	def body_locks(self, me, body):
		"""Long slim locks that follow the skin: rooted under it, a raised spine, and a point that lies nearly down again. They
		take their colour from the coat under them and most of their light from the body, so they melt into it."""
		rng = np.random.default_rng(6)
		S = fur_tufts.spread(me, body, self.BODY_LOCKS, self.lock_sites, rng, 0.27)
		n = len(S["P"])
		P, N = S["P"], S["N"]
		L = 1.12 * S["length"][:, None] * rng.uniform(0.75, 1.25, (n, 1))
		T = fur_tufts._unit(S["lie"] / _len(S["lie"])[:, None] + rng.normal(0, 0.12, (n, 3)))
		T = fur_tufts._unit(T - (T * N).sum(1, keepdims=True) * N)
		B = np.cross(N, T)
		w = 0.1 * L * rng.uniform(0.8, 1.25, (n, 1)) + 0.012 * np.minimum(1, L / 0.2)
		bend = B * rng.normal(0, 0.06, (n, 1)) * L
		free = np.stack([P - B * w, P + B * w, P + T * L * 0.42 + 0.3 * bend, P + T * L + bend], 1)
		high = np.array([-0.03, -0.03, 0.16, 0.14])[None, :, None] * L[:, None] * np.interp(L, (0.1, 0.2), (0.6, 1))[:, None]
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons if body[p.vertices[0]]])
		V = np.empty_like(free)
		NV = np.empty_like(free)
		for i in range(n):
			for j in range(4):
				at, nn, _, _ = skin.find_nearest(Vector(free[i, j]))
				nn = np.array(nn)
				if nn @ N[i] < 0.2:
					nn = N[i]
				hug = 0.85 if j < 3 else 0.6
				V[i, j] = free[i, j] * (1 - hug) + np.array(at) * hug + unit(nn * 0.6 + N[i] * 0.4) * high[i, j]
				NV[i, j] = nn
		V[..., 2] = np.maximum(V[..., 2], 0.03)
		# Colour: over its own spot, but no further than the triangle the lock stands on.
		co, uvd = np.array([v.co[:] for v in me.vertices]), me.uv_layers.active.data
		tc = co[S["tri"]]
		tuv = np.array([[uvd[l].uv[:] for l in t] for t in S["loop"]])
		e1, e2 = tc[:, 1] - tc[:, 0], tc[:, 2] - tc[:, 0]
		d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
		den = np.maximum(d11 * d22 - d12 * d12, 1e-12)
		UV = np.zeros((n, 4, 2))
		for j in range(4):
			g = free[:, j] - tc[:, 0]
			p1, p2 = (g * e1).sum(1), (g * e2).sum(1)
			v, x = (d22 * p1 - d12 * p2) / den, (d11 * p2 - d12 * p1) / den
			step = np.stack([1 - v - x, v, x], 1) - S["bary"]
			with np.errstate(divide="ignore", invalid="ignore"):
				room = np.where(step < 0, S["bary"] / np.maximum(-step, 1e-9), 9).min(1)
			UV[:, j] = (tuv * (S["bary"] + step * np.minimum(room * 0.85, 1)[:, None])[..., None]).sum(1)
		tilt = np.array([-0.4, 0.4, 0, 0])[None, :, None]
		nrm = fur_tufts._unit(NV + tilt * B[:, None] + np.array([0, 0, 0, 0.25])[None, :, None] * T[:, None])
		faces = ((1, 0, 2), (2, 0, 3), (1, 2, 3))
		me = self.add_faces(me, V, faces, UV, nrm)
		return me, np.repeat(P, 4, 0), n

	def plume_locks(self, me, body):
		"""The plume: slim locks that lie over one another all round the core like shingles, bend with it, and part into two long
		points of their own length and swing. They take their light from the round of the plume, so they melt into one brush."""
		rng = np.random.default_rng(8)
		S = fur_tufts.spread(me, body, self.PLUME_LOCKS, self.plume_sites, rng, 0.07)
		n = len(S["P"])
		one = lambda sd: rng.normal(0, sd, (n, 1))
		P, N = S["P"], S["N"]
		s, _, ang = self.tail_at(P)
		L = S["length"][:, None] * np.clip(1 + one(0.16), 0.7, 1.25)
		T = S["lie"] + rng.normal(0, 0.1, (n, 3))
		T = fur_tufts._unit(T - (T * N).sum(1, keepdims=True) * N * smoothstep(0.98, 0.85, s)[:, None])
		up = np.radians(np.maximum(np.interp(s, (0, 0.15, 0.5, 1), (10, 14, 14, 11))[:, None] + one(5), 5))
		sag = np.array([0, 0, -1.0])
		d1 = T * np.cos(up) + N * np.sin(up)
		B = fur_tufts._unit(np.cross(N, T) + N * one(0.3))
		w = 0.075 * L ** 0.5 * rng.uniform(0.8, 1.2, (n, 1))
		over = N * np.cos(up) - T * np.sin(up)
		mid = P + d1 * L * 0.45
		swing = one(0.05)  # both points curl the same way
		pts, _, S0 = self.tail()  # the points follow the plume round its bend
		on, G = np.minimum(s + 0.5 * L[:, 0] / _len(np.diff(pts, axis=0)).sum(), 1), np.gradient(pts, axis=0)
		D = fur_tufts._unit(np.stack([np.interp(on, S0, G[:, i]) for i in range(3)], 1))
		T2 = fur_tufts._unit(T + 0.5 * (D - S["lie"]))
		tips = []
		for side in (-1, 1):
			turn = 0.2 + one(0.1)
			d = fur_tufts._unit(T2 * np.cos(up - turn) + N * np.sin(up - turn) + (0.22 + 0.5 * np.abs(one(0.12))) * sag)
			tips.append(mid + d * L * rng.uniform(0.4, 0.66, (n, 1)) + B * (side * w * 0.75 + swing + one(0.025)))
		foot = P - 0.03 * N
		V = np.stack([foot - B * w * 0.8, foot + B * w * 0.8, mid - B * w, mid + over * w * 0.45, mid + B * w, *tips], 1)
		round_ = N + 0.35 * T * smoothstep(0.7, 1.0, s)[:, None]
		tilt = np.array([-0.3, 0.3, -0.4, 0, 0.4, -0.25, 0.25])[None, :, None]
		nrm = fur_tufts._unit(round_[:, None] + tilt * B[:, None])
		faces = [(0, 1, 3), (0, 3, 2), (1, 4, 3), (2, 3, 5), (3, 4, 6)]
		if np.cross(V[0, 1] - V[0, 0], V[0, 3] - V[0, 0]) @ N[0] < 0:
			faces = [f[::-1] for f in faces]
		# Black and white lie in broad streaks that fray at their edges; no lone lock of the other colour inside one.
		tw = self.tail_white(s, ang)
		streak = tw + 0.9 * (noise3(np.stack([ang / 11, 2.5 * s, 4 + np.sign(P[:, 0])], 1)) - 0.5) + rng.normal(0, 0.06, n)
		white = np.where(tw > 0.68, True, np.where(tw < 0.15, False, streak > 0.5))
		cell = rng.integers(0, self.CELLS, n)
		across, along = np.array((0.15, 0.85, 0.06, 0.5, 0.94, 0.25, 0.75)), np.array((0.03, 0.03, 0.48, 0.48, 0.48, 0.97, 0.97))
		high = (1 - self.STRIP) / 2
		UV = np.stack([(cell[:, None] + along) / self.CELLS, self.STRIP + high * white[:, None] + high * (0.09 + 0.82 * across)], 2)
		return self.add_faces(me, V, tuple(faces), UV, nrm), np.repeat(P, 7, 0), n

	def flat_lids(self, me):
		"""The lids are caps of a ball. When they are shut they are lit like the face round them, not like a ball."""
		class Turn:
			basis = staticmethod(lambda name, R: np.array(R))
		had, self.rig = getattr(self, "rig", None), Turn
		turn = {}
		self.lid_basis(turn, 1, 1)
		self.rig = had
		nrm = np.array([c.vector[:] for c in me.corner_normals])
		at = np.array([l.vertex_index for l in me.loops])
		for s, e in self.eyes.items():
			face = unit(np.array(self.EYE["aim"]) * (e["sx"], 1, 1))
			for kind, name in ((Z.LID_UP, "Lid" + s), (Z.LID_LOW, "LidLow" + s)):
				k = (self.kind[at] == kind) & (self.side[at] == s)
				R = turn[name]
				nrm[k] = fur_tufts._unit(0.35 * nrm[k] @ R.T + 0.65 * face) @ R
		me.normals_split_custom_set(nrm.tolist())

	def rasterize(self, ob, res):
		"""The fur grows once the body has its UVs."""
		for c in ob.data.uv_layers.active.data:  # frees a strip along the top
			c.uv = c.uv * self.STRIP
		raster = super().rasterize(ob, res)
		n0 = len(ob.data.vertices)
		body = self.kind == Z.BODY
		skin = np.array([v.co[:] for v in ob.data.vertices])
		me, r1, a = self.body_locks(ob.data, body)
		body = np.concatenate([body, np.zeros(len(r1), bool)])
		me, r2, b = self.plume_locks(me, body)
		ob.data = me
		self.root_at = np.concatenate([skin, r1, r2])
		more = len(self.root_at) - n0
		self.kind, self.side = np.append(self.kind, np.zeros(more, int)), np.append(self.side, np.full(more, ""))
		self.flat_lids(me)
		print(f"{self.SPECIES}: {a} locks on the body, {b} in the plume", flush=True)
		return raster

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.on = K[K != Z.EYE]
		img = super().paint_all(raster, variant)
		C, res = self.COATS[variant], len(img)
		y0 = int(res * self.STRIP) + 1
		x, y = np.meshgrid((np.arange(res) + 0.5) / res * self.CELLS, (np.arange(y0, res) + 0.5) / res)
		cell, t = np.floor(x), x % 1.0
		v = (y - self.STRIP) / (1 - self.STRIP) * 2
		white, u = v >= 1, v % 1.0
		q = u * 30 * (1 - 0.25 * t) + cell * 1.7
		hair = 0.45 * np.sin(q + 0.8 * np.sin(4 * t + cell)) + 0.35 * np.sin(1.9 * q + 2 * cell + 1.5 * t) + 0.2 * np.sin(3.3 * q - 2 * t)
		reach = t + 0.1 * hair
		dark = mix(np.tile(C["warm"], (*x.shape, 1)), C["coat"], smoothstep(0.0, 0.4, reach))
		dark = mix(dark, C["sheen"], 0.5 * smoothstep(0.2, 0.9, hair))
		streak = ((cell % 4) == 1) * smoothstep(0.25, 0.7, hair) * smoothstep(0.1, 0.3, t)  # a few pale hairs
		dark = mix(dark, C["root"], 0.6 * streak)
		pale = mix(np.tile(C["root"], (*x.shape, 1)), C["white"], smoothstep(0.0, 0.35, reach))
		pale = mix(pale, C["root"], 0.45 * smoothstep(0.1, 0.8, -hair))
		ink = ((cell % 4) == 2) * smoothstep(0.62, 0.9, reach)  # and white locks with dark points
		pale = mix(pale, C["coat"], 0.75 * ink)
		img[y0:] = np.clip(np.where(white[..., None], pale, dark), 0, 1)
		return img

	def make_texture(self, raster, variant, folder):
		"""Steps of 4 per channel, which nobody sees in hair, but the file is half as big."""
		paint = self.paint_all
		self.paint_all = lambda *a: (np.floor(np.clip(paint(*a), 0, 1) * 63.99) * 4 + 2) / 255
		try:
			return super().make_texture(raster, variant, folder)
		finally:
			del self.paint_all

	def detail(self, P, N, region):
		"""Fine hair and locks of hair (-1..1), a third layer that frays the edges, and the shade in the folds; the same for every coat."""
		if getattr(self, "_detail", (0,))[0] != len(P):
			f = self.flow(P, region)
			face = np.isin(region, ["head", "muzzle", "nose", "paw"]) & (to_head(P)[:, 1] > -0.1) | (region == "paw")
			fine = np.where(face, fur_strands(P, N, f, 0.0075, 0.05), fur_strands(P, N, f, 0.013, 0.15))
			lock = np.where(face, fur_strands(P, N, f, 0.016, 0.08), fur_strands(P, N, f, 0.038, 0.36))
			d = f - (f * N).sum(1)[:, None] * N
			d /= np.maximum(_len(d), 1e-6)[:, None]
			self._detail = len(P), fine, lock, self.occlusion(P, N, (0.04, 0.1, 0.22)), d, face
		return self._detail[1:]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		on = self.on
		open_at, P = P, self.closed(P)
		fine, lock, crease, d, face = self.detail(P, N, region)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		q = to_head(P)
		hair = np.clip(0.5 * fine + 0.65 * lock, -1, 1)
		n = len(P)
		# Dark fur with a sheen where the light falls, a warmer undercoat between the locks.
		col = mix(np.tile(C["coat"], (n, 1)), C["warm"], 0.55 * smoothstep(0.0, -0.8, hair) + 0.25 * smoothstep(0.4, 0.75, noise3(P * 2.3 + 9)))
		col = mix(col, C["sheen"], (0.26 + 0.3 * smoothstep(-0.1, 0.8, nz)) * (1 - 0.6 * face) * smoothstep(0.05, 0.9, hair))
		col = mix(col, C["sheen"], 0.1 * smoothstep(0.1, 0.6, q[:, 1]) * face)  # the short hair of the face is a little greyer
		# White, looked up a little way along the hair, so that it ends in hairs.
		rag = np.where(face, 0.018, 0.075 - 0.045 * smoothstep(-0.45, -0.2, q[:, 1]))[:, None] * (np.where(face, 0.6, 0.2) * fine + np.where(face, 0.6, 0.85) * lock)[:, None]
		R = P + d * rag
		t = region == "tail"
		w = self.stripes(R)
		w = np.where(np.isin(region, ["leg", "paw"]), 0, w)
		near = self.tail_at(P)
		tw = self.tail_white(near[0] + 0.05 * hair, near[2] + 12 * hair) if t.any() else 0
		w = np.where(t, tw, w)
		pale = mix(np.tile(C["white"], (n, 1)), C["root"], 0.5 * smoothstep(0.15, -0.8, hair))
		col = mix(col, pale, w)
		# The face: nose, nostrils, the lips.
		h = region == "nose"
		nose = smoothstep(1.12, 0.96, _len((q - np.array([0, 0.54, -0.02])) / np.array([0.064, 0.056, 0.054]))) * np.isin(region, ["nose", "muzzle", "head"])
		light = 0.96 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		col = col * (light * (1 + 0.1 * fine * (1 - nose)) * (1 - 0.4 * crease))[:, None]
		col = mix(col, C["nose"] * (1 + 0.55 * smoothstep(0.2, 0.9, nz))[:, None], nose)
		for sx in (-1, 1):
			nos = smoothstep(1.25, 0.8, _len((q - np.array([sx * 0.032, 0.566, -0.028])) / np.array([0.0155, 0.03, 0.0125])))
			col = mix(col, C["nose"] * 0.3, nos * (h | (nose > 0.3)))
		lipd = np.abs(q[:, 2] - lips_z(q))
		line = smoothstep(0.012, 0.004, lipd) * smoothstep(0.15, 0.19, q[:, 1]) * np.isin(region, ["muzzle", "head"])
		line = np.maximum(line, smoothstep(0.008, 0.003, ax) * (q[:, 2] < -0.05) * (q[:, 2] > lips_z(q)) * (q[:, 1] > 0.45))
		col = mix(col, C["nose"] * 0.45, 0.8 * line)
		for e in self.eyes.values():  # the dark rims of the eyes, and a touch of light round them so that they show on a dark face
			r = _len(P - e["c"]) / e["r"]
			col = mix(col, mix(C["coat"], C["sheen"], 0.75), 0.28 * smoothstep(2.6, 1.4, r) * face)
			col = mix(col, C["nose"] * 0.35, smoothstep(1.26, 1.08, r) * face)
		# Inside the mouth.
		inn = self.in_mouth(open_at) * (on == Z.BODY)
		deep = smoothstep(0.42, 0.16, q[:, 1])
		maw = mix(np.tile(rgb(150, 74, 76), (n, 1)), rgb(58, 22, 26), deep)
		col = mix(col, maw, inn)
		k = on == TOOTH
		if k.any():
			lz = np.abs(q[:, 2] - lips_z(q))
			gum = smoothstep(0.004, -0.002, np.where(self.jaw_of(open_at), q[:, 2] - lips_z(q), lips_z(q) - q[:, 2]))
			col = np.where(k[:, None], mix(np.tile(rgb(240, 231, 208), (n, 1)), rgb(158, 82, 82), 0.8 * gum), col)
		k = on == TONGUE
		col = np.where(k[:, None], mix(np.tile(rgb(212, 112, 116), (n, 1)), rgb(150, 66, 72), 0.6 * deep + 0.3 * smoothstep(0.008, 0.002, ax)), col)
		# Ears: furry backs, a soft bare hollow.
		k = on == EARS
		if k.any():
			ec = mix(np.tile(C["coat"], (n, 1)), C["sheen"], 0.35 + 0.25 * fine)
			for sx in (-1, 1):
				p = (q - EAR * (sx, 1, 1)) @ self.ear_turn(sx) / 1.12
				r = np.hypot(p[:, 0], p[:, 2])
				hollow = (x * sx > 0) * smoothstep(0.074, 0.058, r + 0.006 * fine) * (p[:, 1] > -0.0145)
				ec = mix(ec, C["inner"] * (0.62 + 0.38 * smoothstep(0.0, 0.05, r))[:, None], hollow)
			col = np.where(k[:, None], ec, col)
		# Claws, and soft gaps between the toes.
		for fb, g in (("F", FRONT["ground"]), ("B", BACK["ground"])):
			for i in range(4):
				(ya, xa), (yb, xb) = self.toe(fb, i), self.toe(fb, i + 1)
				gap = smoothstep(0.012, 0.004, np.minimum(np.abs(x - LEG_X - (xa + xb) / 2), np.abs(x + LEG_X - (xa + xb) / 2)))
				col = mix(col, col * 0.5, gap * smoothstep(g + 0.07, g + 0.12, y) * (y < g + 0.3) * (region == "paw") * (z < 0.13))
		k = on == CLAW
		col = np.where(k[:, None], C["claw"] * (0.72 + 0.34 * smoothstep(0.02, 0.06, z))[:, None], col)
		return col

	def jaw_of(self, P):
		return self.jaw_w(P) > 0.5

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(super().eye_look(variant), iris=C["iris"], pupil=21, lid=0.8, ball=rgb(20, 15, 16), lid_rgb=C.get("lid", mix(C["coat"], C["sheen"], 0.3)))

	# -- skin --
	def skin(self, ob, arm):
		"""Folds the mouth shut; each lock moves with the skin at its root, each hand-drawn part with its own bone."""
		at, P = np.array([v.co[:] for v in ob.data.vertices]), self.root_at
		special = self.bone_of
		w = np.where(self.kind == Z.BODY, self.jaw_w(P), 0)
		for i, b in special.items():
			w[i] = float(b == "Jaw")
		fold = lambda P: P + w[:, None] * (self.swing(P, GAPE + self.PRESS) - P)
		kind = self.kind
		self.kind = np.where(kind >= TOOTH, Z.BODY, kind)
		ob.data.vertices.foreach_set("co", fold(P).astype(np.float32).ravel())
		super().skin(ob, arm)
		ob.data.vertices.foreach_set("co", fold(at).astype(np.float32).ravel())
		ob.data.update()
		g = ob.vertex_groups
		for i, b in special.items():
			for v in g:
				v.remove([i])
			if b.startswith("Ear"):  # the foot of the ear holds on to the head
				p = to_head(at[i][None])[0] - EAR * (1 if b == "EarR" else -1, 1, 1)
				k = float(smoothstep(-0.06, 0.02, p[2]))
				g[b].add([i], max(k, 0.03), "REPLACE")
				g["Head"].add([i], 1 - max(k, 0.03), "REPLACE")
			else:
				g[b].add([i], 1.0, "REPLACE")
		for i in np.nonzero((w > 0.02) & (kind == Z.BODY))[0]:  # the parts give the jaw to the head: share it out
			i = int(i)
			own = next((v.weight for v in ob.data.vertices[i].groups if v.group == g["Head"].index), 0)
			if own > 0:
				g["Jaw"].add([i], own * float(w[i]), "REPLACE")
				if w[i] > 0.98:
					g["Head"].remove([i])
				else:
					g["Head"].add([i], own * float(1 - w[i]), "REPLACE")
		k = np.nonzero(kind == TOOTH)[0]
		out = self.shut_sdf(np.array([ob.data.vertices[int(i)].co[:] for i in k]))
		print(f"{self.SPECIES}: with the mouth shut the teeth stay {-out.max():.3f} inside the lips", flush=True)
		self.kind = self.finished = np.where(kind >= TOOTH, Z.BODY, kind)

	PRESS = 1.2  # degrees the jaw closes past the drawn line, so that no gap is left

	# -- clips --
	def lean(self):
		"""How far each bone of the plume leans back from upright at rest, degrees."""
		return [math.degrees(math.atan2(-(self.B[n][1][1] - self.B[n][0][1]), self.B[n][1][2] - self.B[n][0][2])) for n in (f"Tail{i + 1}" for i in range(TAILS))]

	def plume(self, b, to=None, k=1.0, sway=None, pitch=0.0, nod=None):
		"""Poses the plume. to: how far back each bone should lean (degrees from upright), k: how much of the way there; sway: degrees to
		the side per bone (they add up along the plume); nod: extra degrees back per bone; pitch: of the hips, taken out again."""
		rest = self.lean()
		turn = [k * ((to[i] if to else rest[i]) - rest[i]) for i in range(TAILS)]
		last = pitch
		for i in range(TAILS):
			side = sway[i] if sway else 0
			b[f"Tail{i + 1}"] = (Ry(side * (1 - i / TAILS)) @ Rz(side * i / TAILS) @ Rx(turn[i] - last + (nod[i] if nod else 0)), None)
			last = turn[i]

	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))
		q = lambda *p: spline(f, p)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		wave = lambda n, a, ph=0.0, lag=0.09: [a * (0.45 + 0.2 * i) * s(n, ph - lag * i) for i in range(TAILS)]
		if clip == "Idle":
			br = s(3)
			look = q((0, 0), (14, 0), (26, 16), (40, 13), (54, -13), (68, -11), (82, 0), (96, 0))
			up = q((0, 0), (10, 0), (24, 7), (42, 5), (56, 8), (72, 3), (84, 0), (96, 0))
			sniff = math.sin(TAU * f / 6) * q((0, 0), (22, 0), (28, 1), (40, 1), (46, 0), (56, 0), (60, 1), (68, 1), (74, 0), (96, 0))
			b["Spine"] = (Rx(0.5 * br), v(0, 0, 0.008 * br))
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.008 * br))
			b["Neck"] = (Rz(0.5 * look) @ Rx(0.6 * up + 0.8 * br), None)
			b["Head"] = (Rz(0.6 * look) @ Ry(-0.2 * look) @ Rx(0.6 * up + 1.6 * sniff), None)
			ears(Rx(9 * pulse(t, 0.36, 0.05)), Rx(9 * pulse(t, 0.66, 0.05)))
			at0 = lambda a, ph: a * (s(1, ph) - math.sin(TAU * ph))  # 0 in the first frame: the standing pose
			self.plume(b, sway=[at0(5 * (0.45 + 0.2 * i), -0.09 * i) for i in range(TAILS)], nod=[at0(1.2, -0.1 - 0.08 * i) for i in range(TAILS)])
		elif clip == "Walk":
			# The waddle: the round rump swings and rolls from side to side, the shoulders the other way.
			b["Hips"] = (Rz(6.5 * s(1, 0.05)) @ Ry(6 * s(1, 0.02)), v(0.045 * s(1, 0.02), 0, -0.02 + 0.014 * s(2, 0.1)))
			b["Spine"] = (Rz(-6 * s(1, 0.05)) @ Ry(-3 * s(1, 0.02)), None)
			b["Chest"] = (Rz(-5 * s(1, 0.08)) @ Ry(-5.5 * s(1, 0.1)) @ Rx(-1.5 + 1.0 * s(2, 0.3)), v(0, 0, 0.01 * s(2, 0.35)))
			b["Neck"] = (Rz(4 * s(1, 0.08)) @ Rx(-9 + 2.2 * s(2, 0.15)), None)
			b["Head"] = (Rz(2.5 * s(1, 0.05)) @ Ry(3 * s(1, 0.1)) @ Rx(6 - 1.6 * s(2, 0.08)), None)
			ears(Rx(3 * s(2, 0.3)))
			self.plume(b, sway=wave(1, 8, 0.42), nod=[3 + 2 * s(2, -0.1 - 0.07 * i) for i in range(TAILS)])
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.0 if fast else 0.8
			pitch = A * 7 * c(0.28)
			b["Hips"] = (Rz(2 * s(1, 0.1)) @ Ry(3 * s(1, 0.1)) @ Rx(pitch), v(0, 0, -0.02 + 0.05 * A * math.cos(TAU * (t - 0.42) * 2)))
			b["Spine"] = (Rx(A * -7 * c(0.02)), None)
			b["Chest"] = (Ry(-3 * s(1, 0.2)) @ Rx(A * -6 * c(0.02)), None)
			b["Neck"] = (Rx((-6 if fast else -5) + A * 6 * c(0.08)), None)
			b["Head"] = (Rx((6 if fast else 4) + A * 4 * c(0.16)), None)
			b["Jaw"] = (Rx(-8 - 3 * c(0.3) if fast else -3 - 1.5 * c(0.3)), None)
			ears(Rx(-16 - 4 * s(2)) if fast else Rx(-5 - 5 * c(0.4)))
			to = [62, 70, 76, 84, 96] if fast else [44, 46, 52, 74, 104]
			self.plume(b, to, 1.0, sway=wave(1, 4, 0.1), pitch=0.6 * pitch, nod=[A * 5 * c(0.3 + 0.1 * i) for i in range(TAILS)])
		elif clip == "Graze":
			# Snuffles along the ground, rakes the soil with its front claws, then roots with its nose and chews.
			dig = self.digging(f)
			root = q((0, 0), (52, 0), (60, 1), (88, 1), (96, 0))
			beat = math.sin(TAU * f / 8) * dig
			b["Hips"] = (Rx(-3), v(0, 0, 0.01))
			b["Spine"] = (Rz(1.5 * beat) @ Rx(-4 + 0.5 * s(3)), None)
			b["Chest"] = (Rz(-3 * beat + 2 * s(1)) @ Ry(3 * beat) @ Rx(-8 + 0.5 * s(3)), v(0, 0, -0.07))
			b["Neck"] = (Rz(9 * s(1, 0.1) * root) @ Rx(-14.5 + 1.5 * beat + 1.5 * s(4) * root), None)
			b["Head"] = (Rz(8 * s(1, 0.05) * root + 3 * beat) @ Rx(-1 + 1.6 * math.sin(TAU * f / 6)), None)
			b["Jaw"] = (Rx(-root * (4 + 4 * math.sin(TAU * f / 8))), None)
			ears(Rx(-9 * pulse(t, 0.3, 0.04)), Rx(-9 * pulse(t, 0.75, 0.04)))
			self.plume(b, sway=wave(2, 5), pitch=-3, nod=[1.5 * s(2, -0.1 * i) for i in range(TAILS)])
		elif clip == "Startle":
			# The warning: the tail shoots straight up, the front feet stamp twice, then a stiff-legged hop.
			tail = q((0, 0), (2, 0.05), (6, 1.08), (9, 0.96), (12, 1.0), (28, 1.0), (36, 0))
			stamp = self.stamp(f)
			hop = q((0, 0), (17, 0), (19, -0.06), (21, 0.06), (23.5, 0.36), (25, 0.38), (26.5, 0.3), (29, 0.0), (30.5, -0.06), (33, 0), (36, 0))
			back = q((0, 0), (5, -0.05), (18, -0.05), (25, -0.09), (30, -0.05), (36, 0))
			pitch = 7 * stamp + q((0, 0), (19, -1), (23, 7), (27, -3), (30, 0), (36, 0))
			hiss = q((0, 0), (4, 0), (8, 1), (27, 1), (32, 0), (36, 0))
			hump = q((0, 0), (5, 1), (28, 1), (36, 0))
			b["Hips"] = (Rx(pitch), v(0, back, hop + 0.03 * stamp))
			b["Spine"] = (Rx(-3 * hump + 4 * stamp), v(0, 0, 0.02 * hump))
			b["Chest"] = (Rx(-3 * hump + 5 * stamp), None)
			b["Neck"] = (Rx(-3 * hump + 2 * stamp + q((0, 0), (4, 9), (8, 0), (36, 0))), None)
			b["Head"] = (Rx(7 * hump - 6 * stamp), None)
			b["Jaw"] = (Rx(-15 * hiss - 2 * math.sin(TAU * f / 5) * hiss), None)
			ears(Rx(-12 * hump))
			shake = math.sin(TAU * f / 5) * q((0, 0), (6, 0), (9, 1), (24, 1), (32, 0), (36, 0))
			self.plume(b, [3, 1, 0, 2, 6], tail, sway=[1.6 * shake] * TAILS, pitch=pitch * tail)
		elif clip == "Struggle":
			up = 8 + 9 * s(2, -0.1)
			tw = 8 * s(1)
			b["Hips"] = (Rz(0.8 * tw) @ Rx(0.5 * up), v(0.05 * s(1), -0.06, 0.02 * s(2)))
			b["Spine"] = (Rz(-1.0 * tw) @ Ry(5 * s(1, 0.1)) @ Rx(0.4 * up), None)
			b["Chest"] = (Rz(-1.1 * tw) @ Ry(7 * s(1, 0.15)) @ Rx(0.4 * up), None)
			b["Neck"] = (Rz(15 * s(1, 0.3)) @ Rx(3 + 5 * s(2, 0.3)), None)
			b["Head"] = (Rz(16 * s(1, 0.22)) @ Ry(-10 * s(1, 0.22)) @ Rx(3 + 6 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-13 - 6 * s(3)), None)
			ears(Rx(-12 + 4 * s(3)))
			self.plume(b, [10, 8, 10, 24, 50], 1.0, sway=wave(1, 14, 0.4), pitch=0.5 * up, nod=[4 * s(2, -0.1 * i) for i in range(TAILS)])
		elif clip == "Exhausted":
			br = s(5) + 0.15 * s(10)
			sway = s(1)
			b["Hips"] = (Ry(2 * sway) @ Rx(-1), v(0.025 * sway, 0, -0.06 + 0.008 * br))
			b["Spine"] = (Rx(-2 + 1.3 * br), v(0, 0, 0.018 * br))
			b["Chest"] = (Rx(-3 + 1.3 * br), v(0, 0, -0.07 + 0.018 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-17 + 2.5 * s(5, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(2 + 2.5 * s(5, -0.2)), None)
			b["Jaw"] = (Rx(-12 - 3.5 * s(5, -0.1)), None)
			ears(Rx(-8 + 2 * br))
			# The plume has sunk and hangs behind.
			self.plume(b, [64, 82, 98, 112, 118], 1.0, sway=wave(1, 4), nod=[1.2 * s(5, -0.1 * i) for i in range(TAILS)])
		R, tr = b.get("Jaw", (Rx(0), None))
		b["Jaw"] = (R @ Rx(0), tr)
		return b

	clear = 0.0  # how high the claws must be, on top

	def gait_target(self, clip, g, leg, t, P):
		s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
		self.clear = 0.05 * math.sin(math.pi * s) ** 0.6 if s > 0 else 0.0
		return super().gait_target(clip, g, leg, t, P)

	def pose(self, clip, f):
		self.clear = 0.0
		return super().pose(clip, f)

	def solve_leg(self, basis, P, leg, F, theta):
		"""The claws reach far in front of the ankle: a foot that tips forward is lifted until they clear the ground."""
		fb = "F" if leg["front"] else "B"
		tip = self.toe(fb, 2)[0] + (0.185 if leg["front"] else 0.105) - leg["fet"].y
		low = F.z + tip * math.sin(theta) - (leg["fet"].z - 0.01) * math.cos(theta)
		if low < 0.008 + self.clear:
			F = F + Vector((0, 0, 0.008 + self.clear - low))
		super().solve_leg(basis, P, leg, F, theta)

	@staticmethod
	def digging(f):
		return spline(f, [(0, 0), (8, 1), (44, 1), (52, 0), (96, 0)])

	@staticmethod
	def stamp(f):
		"""How far the front end is up, 0..1: twice up and hard down."""
		return spline(f, [(0, 0), (4, 0), (8, 1), (9.5, 0.9), (11, 0), (12, 0), (15, 0.9), (16.5, 0.8), (18, 0), (36, 0)])

	def leg_target(self, clip, t, f, key, leg, P):
		front, first = leg["front"], key[1] == "L"
		if clip == "Graze" and front:
			d = self.digging(f)
			a = TAU * (f / 8 + (0 if first else 0.5))
			F, th = self.stance(P, leg)
			return F + Vector((0, (0.04 + 0.1 * math.cos(a)) * d, 0.11 * max(0.0, math.sin(a)) * d)), th - math.radians(20) * max(0.0, math.sin(a)) * d
		if clip == "Startle":
			air = spline(f, [(0, 0), (19, 0), (23, 1), (26, 1), (29, 0), (36, 0)])
			F, th = self.air_follow(P, leg, dy=(0.06 if front else -0.05) * air, dz=0.03 * air, pitch=-22, blend=0.15) if f > 18 else self.stance(P, leg)
			if front:
				u = self.stamp(f)
				F = F + Vector((0, 0.05 * u, 0.2 * u))
				th -= math.radians(16) * u
			return F, th
		if clip == "Struggle":
			w = max(0.0, math.sin(TAU * (2 * t + (0.1 if first else 0.6))))
			F, th = self.stance(P, leg)
			k = 0.15 if front else 0.08
			return F + Vector((0, (0.07 if front else -0.06) * w, k * w)), th - math.radians(18) * w
		return None

	# -- pictures --
	def sheet(self, shots, w, h, cols, out, poser):
		bpy.context.scene.cycles.transparent_max_bounces = 64  # rays pass many culled back sides in the fur
		def pose(clip, f):
			if clip == "Squint":  # it keys only the lids: put the rest of the body back first
				poser("Idle", 0)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, pose)


if __name__ == "__main__":
	main(Skunk)
