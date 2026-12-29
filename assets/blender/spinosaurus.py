"""Farmerville Spinosaurus aegyptiacus generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/spinosaurus.py --preview     # options in zone6_common.py and dino_common.py

The river giant, after the usual life recreations: a long, narrow crocodile-like snout with a wavy lip line, a notch behind its tip and
interlocking cones that show while the mouth is shut, a low crest over a small hard eye under a brow, a strong corner of the jaw, a
thick S-shaped neck, a heavy chest, a wide ragged sail along the whole back, a rounded arch of long spines with a thin membrane sunk between them, hands that are one mitt with three hooked claws (the thumb's the biggest), short sturdy legs on
four long toes and a deep flat tail with a lower ragged ridge. Walks on two legs. Bulk, sail and streaks follow the film "Rebirth".

Measured on Sereno et al. 2022 (flesh model, table 7; 2 studs = 1 m): 27 long, tail 13.2, head 3.1, neck 4.4, trunk 2.6
deep, sail 4.8 above it and 11 long, tail with fin 2.8 deep at its root and 1.9 at the middle, hips 4.5 high. Skull (rostra
of Dal Sasso 2005, Sales & Schultz 2017): upper snout 0.10 of the skull's length deep at the tip, 0.07 at the notch (14% from
the tip), 0.11 at 26%, 0.13 at the nostrils (43%); eyes 73% back, high; rosette 0.12 wide, notch 0.08. The head is then drawn 13%
larger (BIG); head, neck, trunk and limbs are drawn much broader than the measured model, as in the film.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dino_common import (PIECE, SIDES, Trunk, _len, bands, ell, fbm, main, mix, noise3, rgb, rot_x, smooth_path, smoothstep, spline, two_legs, unit)  # noqa: E402
from w2z8_common import MeatEater  # noqa: E402

HEAD, TILT = (8.7, 8.15), 14.0
BIG = 1.35  # the head's numbers are measured on the model of 27 studs; it is drawn this much larger, or it looks lost up there


def big(*v):
	return tuple(BIG * x for x in v)


def side_view(a, b):
	"""World (y, z) of a head point."""
	t = math.radians(TILT)
	return HEAD[0] + a * math.cos(t) + b * math.sin(t), HEAD[1] - a * math.sin(t) + b * math.cos(t)


def flatter(gaits, k):
	"""The feet pitch only to k of the usual: with toes this long the heel would come up to the belly."""
	for g in gaits.values():
		g["back"]["paw"] = [(u, a * k) for u, a in g["back"]["paw"]]
	return gaits


class Sail:
	"""The sail and the ridge on the tail as one sheet of its own: bony spines that fan out, each a ridge that ends in a sharp point
	over the edge, and a thin membrane sunk between them, its edge torn. A place on it is (u, t): the number of the spine (3.5: in the
	middle between 3 and 4) and the share of the way up. spines: (y at the back, y and z of the tip), front to back."""

	def __init__(self, spines, foot, split):
		S = np.array(spines, float)
		self.n, self.split = len(S), split  # from spine `split` on it is the ridge of the tail
		self.B = np.stack([S[:, 0], np.interp(S[:, 0], *np.array(foot).T)], 1)
		self.T = S[:, 1:]
		r = np.random.default_rng(5)
		self.sag, self.nick = r.uniform(0.07, 0.17, self.n), r.uniform(-0.05, 0.05, (self.n, 8))
		self.bright = np.array([STREAKS[i % len(STREAKS)] for i in range(self.n)])
		self.shift, self.start = r.uniform(-0.12, 0.12, self.n), r.uniform(0.0, 0.3, self.n)

	def ray(self, u):
		"""Foot and tip of the line u, in (y, z)."""
		q = np.arange(self.n)
		return tuple(np.stack([np.interp(u, q, M[:, k]) for k in (0, 1)], -1) for M in (self.B, self.T))

	def long(self, u):
		b, t = self.ray(u)
		return _len(t - b)

	def place(self, P):
		"""(u, t) of points; under the foot of the sail t is negative."""
		y, z = P[:, 1], P[:, 2]
		lo, hi = np.zeros(len(P)), np.full(len(P), self.n - 1.0)
		for _ in range(18):  # which line passes through the point
			u = (lo + hi) / 2
			b, t = self.ray(u)
			d = t - b
			ahead = d[:, 1] * (y - b[:, 0]) - d[:, 0] * (z - b[:, 1]) > 0
			hi, lo = np.where(ahead, u, hi), np.where(ahead, lo, u)
		b, t = self.ray(u)
		d = t - b
		return u, ((y - b[:, 0]) * d[:, 0] + (z - b[:, 1]) * d[:, 1]) / (d * d).sum(1)

	COLS, FEW = (0.0, 0.11, 0.34, 0.62, 0.89), (0.0, 0.14, 0.5, 0.86)

	def mesh(self):
		"""(points, faces, spine line of each point)"""
		V, F, U = [], [], []
		us = [(i, k, i + c) for i in range(self.n - 1) for k, c in enumerate(self.COLS if i < self.split else self.FEW)] + [(self.n - 1, 0, self.n - 1.0)]
		us = [(0, -1, 0.0), *us, (self.n - 1, -2, self.n - 1.0)]  # a sharp front and back edge
		rows = []
		for i, k, u in us:
			b, t = (np.array(v) for v in self.ray(u))
			long = float(np.linalg.norm(t - b))
			c = u - i
			near = min(c, 1 - c)
			top = 1.0 if near == 0 else 1 - ((0.17 if i < self.split else 0.12) / long + self.sag[i] * 4 * near * (1 - near) + self.nick[i, k])
			big = min(1.0, long / 3.0)
			col = []
			for q in ((0, 0.09, 0.27, 0.52, 0.78, 1.0) if i < self.split else (0, 0.0, 0.0, 0.45, 0.45, 1.0)):
				p = b + (t - b) * top * q if q else b - 0.22 * (t - b) / long
				h = top * q * long
				flare = 0.17 * big * math.exp(-h / 0.5)
				skin = 0.035 + flare
				bone = (0.05 + 0.1 * big) * (1 - 0.72 * q)
				x = skin + bone if near == 0 else skin + 0.12 * bone if near < 0.2 else 0.62 * skin
				if k < 0:
					p = p + (0.13 if k == -1 else -0.13, 0)
					x = 0.0
				if q == 1.0:
					x = 0.0
				key = (q, k, i)
				if col and key == col[-1][0]:
					col.append(col[-1])
					continue
				pts = []
				for sx in (-1, 1):
					if x == 0 and pts:
						pts.append(pts[0])
						continue
					pts.append(len(V))
					V.append((sx * x, *p))
					U.append(u)
				col.append((key, *pts))
			rows.append(col)
		for a, b in zip(rows, rows[1:]):
			for r in range(5):
				for s in (1, 2):
					f = [a[r][s], a[r + 1][s], b[r + 1][s], b[r][s]]
					f = [v for j, v in enumerate(f) if v not in f[:j]]
					if len(f) > 2:
						F.append(tuple(f if s == 2 else f[::-1]))
		return np.array(V), F, np.array(U)

	def streak(self, u, t, h):
		"""0..1: bright streaks that run along some of the spines, wavering, broader and closer together towards the edge."""
		i = np.clip(np.round(u).astype(int), 0, self.n - 1)
		w = np.stack([u * 0.9, h * 0.55, 0 * u], 1)
		wave, fray = noise3(w * 1.6 + 5) - 0.5, noise3(np.stack([u * 7, h * 1.1, 0 * u], 1) + 30) - 0.5
		out = np.zeros(len(u))
		for d in (-1, 0, 1):
			j = np.clip(i + d, 0, self.n - 1)
			c = np.abs(u - j - self.shift[j] - 0.55 * wave + 0.16 * fray)
			wide = self.bright[j] * (0.2 + 0.22 * np.clip(t, 0, 1))
			on = np.where(j < self.split, smoothstep(self.start[j] - 0.12, self.start[j] + 0.12, t + 0.3 * fray), 1.0)
			out = np.maximum(out, smoothstep(wide + 0.06, wide - 0.06, c) * (self.bright[j] > 0) * on)
		return out


STREAKS = (0.8, 0, 1.0, 0, 0.75, 1.15, 0, 0.9, 0.55, 0, 1.1, 0, 0.85)  # how broad the streak on each spine is


class Fierce(MeatEater):
	"""After the film recreations (also used by concavenator.py): a small hard eye whose lids slant down to the front, upper teeth that
	hang outside the lower lip while the mouth is shut, and hands that are one compact mitt with claws coming out of it."""
	LID = dict(open=24, low=-36, close=18, low_close=22, angry=8)
	SLANT = 13  # degrees
	PUPIL, SLIT, IRIS = 34, 0.27, 66
	EYE_SEGS, LID_SEGS = 16, 10

	def make_eye(self, sx):
		"""The whole eye is turned a little about its own axis: the lids run down towards the nose."""
		e = super().make_eye(sx)
		q = math.radians(self.SLANT)
		s = e["s"] * (1 if e["s"][1] > 0 else -1)  # forwards
		e["u"] = math.cos(q) * e["u"] + math.sin(q) * s
		e["s"] = np.cross(e["f"], e["u"])
		return e

	CREASES: list = []  # as FOLDS, but in head coordinates (a, b), and carved into the shape

	def __init__(self, voxel_scale=1.0):
		y, z = self.HEAD_AT
		c, t = math.cos(math.radians(self.TILT)), math.sin(math.radians(self.TILT))
		self.FOLDS = [*self.FOLDS, *(([(y + a * c + b * t, z - a * t + b * c) for a, b in pts], *more) for pts, *more in self.CREASES)]
		super().__init__(voxel_scale)

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.2) & (_len(P - self.H0) < 1.1 * self.HEAD_LONG))[0]
		if self.CREASES and len(m):
			groove, bulge = self.fold_field(P[m])
			d[m] += 0.8 * groove - 0.6 * bulge
		return d

	def fangs(self, upper, teeth, lean=0.12, out=0.45, n=4, flat=None, dig=0.35):
		"""Teeth that show while the mouth is shut: rooted inside their own lip, lying against the outside of the other one.
		teeth: (q as in rim_at, length below the lip, radius); each tilts its own way."""
		up = -1.0 if upper else 1.0

		def paint(P, N, C):
			a, b = self.head_ab(P)
			t = np.clip(up * (b - self.lip(a)) / (0.05 * self.HEAD_LONG), -0.5, 1)
			return mix(np.tile(rgb(134, 92, 46), (len(P), 1)), rgb(230, 206, 146), smoothstep(-0.1, 0.65, t))
		ways = np.random.default_rng(3 if upper else 8)
		for q, h, w in teeth:
			tilt, wide = lean + ways.uniform(-0.28, 0.24), out * ways.uniform(0.4, 1.7 if upper else 1.1)
			for sx in (-1, 1):
				p, into = self.rim_at(q, sx)
				k = float(smoothstep(0.84, 0.97, q))  # straight out of the lip: sideways along the jaw, forwards at its tip
				away = unit((1 - 0.7 * k) * np.array([sx, 0, 0]) + (0.15 + 0.85 * k) * self.FWD)

				def shift(x, want, most, back=None):
					"""x moved along `away` to where it stands `want` studs off the skin."""
					T = np.linspace(-most if back is None else -back, most, 81)
					D = self.sdf(x + T[:, None] * away)
					low = np.nonzero(D < want)[0]  # the last one: further in it would come out on the other side of a narrow jaw
					return x + (T[min(low[-1] + 1, 80)] if len(low) else 0) * away
				pts = [shift(p - self.UP * up * dig * h, -1.1 * w, 3 * w), shift(p - self.UP * up * 0.01, -0.35 * w, 3 * w)]
				for t in (0.5, 1.0):
					x = p + self.UP * up * h * t - self.FWD * tilt * h * t
					pts.append(shift(x, w * (wide * (1 - t) + 0.15 + 0.6 * (wide - out) * t), 4 * w + 0.06, 0.15 * w))
				self.spike(f"tooth{'U' if upper else 'L'}", pts, (w, w, 0.74 * w), "Head" if upper else "Jaw", paint, n if h > 0.17 else 3, flat, uv=0.8)

	def mitt(self, palm, claws, ahead=(0, 0.75, 0.65), curl=0.72, inward=0.12):
		"""Both hands: one lump of radii palm (thickness, across, along) and claws (place across it, splay towards the thumb,
		length, radius), thumb first, hooked towards the palm's heel."""
		at, tip = np.array(self.ARM["foot"], float), np.array(self.ARM["tip"], float)
		d = unit(tip - at)
		up = np.asarray(ahead, float)
		up = unit(up - (up @ d) * d)
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(up, d), up, d], 1) * m[:, None]
			c = at + 0.6 * palm[2] * d
			self.add("palm" + s, ell(c * m, palm, R), 0.7 * palm[0], w, "arm")
			for i, (off, splay, long, r) in enumerate(claws):
				q = unit(d + splay * up)
				# out of the lump's edge, over a short knuckle that belongs to the lump
				e = palm[2] * math.sqrt(max(0.05, 1 - (off / palm[1]) ** 2))
				b = c + off * up + 0.72 * e * q
				self.add(f"knuckle{s}{i}", ell(b * m, (1.25 * r, 1.35 * r, 1.35 * r)), 0.9 * r, w, "arm", 0.02)
				hook = -up * curl + np.array([-inward, 0, 0])
				pts = np.array([(b + q * (0.5 * r + long * t) + hook * long * t * t) * m for t in (0.0, 0.3, 0.62, 0.86, 1.0)])

				def paint(P, N, C, a=pts[0], z=pts[-1]):
					t = np.clip((P - a) @ (z - a) / ((z - a) @ (z - a)), 0, 1)
					k = mix(np.tile(C["claw"] * 0.7, (len(P), 1)), np.minimum(C["claw"] * 1.4, 1), smoothstep(0.15, 1.0, t))
					return k * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
				self.spike(f"handclaw{s}{i}", pts, (r, 0.9 * r, 0.62 * r, 0.3 * r), f"LegF{s}_Hoof", paint, 7)

	def gum(self, P):
		"""1 in the dark seam under the upper lip, from which the teeth come."""
		a, b = self.head_ab(P)
		g = (b - self.lip(a)) / self.HEAD_LONG
		return smoothstep(-0.022, -0.008, g) * smoothstep(0.006, -0.001, g) * smoothstep(0.0, 0.08, (a - self.LIP[0][0]) / self.HEAD_LONG) * self.in_face(P)

	def round_eye(self, P):
		"""Distance to the nearest eye's middle, in eye radii."""
		return np.minimum(*(_len(P - e["c"]) / e["r"] for e in self.eyes.values()))


class Spinosaurus(Fierce):
	SPECIES = "Spinosaurus"
	VARIANTS = ["Red", "Orange", "Swamp", "Blue"]
	SPINE = [
		(-15.1, 5.16, 0.07, 0.07, 0.08), (-13.0, 4.82, 0.28, 0.36, 0.5), (-10.5, 4.66, 0.52, 0.54, 0.86), (-8.0, 4.64, 0.84, 0.68, 1.2),
		(-5.5, 4.76, 1.24, 0.84, 1.55), (-3.0, 5.0, 1.62, 0.98, 1.88), (-0.8, 5.14, 1.86, 1.02, 2.05), (1.5, 5.2, 2.02, 1.04, 2.26),
		(3.6, 5.25, 2.02, 1.02, 2.42), (5.1, 5.36, 1.84, 1.06, 2.32), (6.3, 5.8, 1.6, 1.16, 2.1), (7.2, 6.62, 1.38, 1.22, 1.8),
		(7.85, 7.5, 1.2, 1.12, 1.5), (8.5, 8.1, 1.02, 0.84, 1.24), (9.25, 8.14, 0.76, 0.5, 0.75)]
	TAIL_CUTS = (5.1, 4.2, 3.3, 2.4, 1.4)
	FORE_CUTS = (6.6, 7.9, 9.2, 10.1, 11.0, 11.9, 13.2)
	RIBS = (6.4, 8.8)
	HIND = dict(x=1.22, top=(-0.1, 4.75), knee=(1.02, 3.05), ankle=(-0.45, 1.4), ball=(0.3, 0.3), ground=0.7, toe=0.5, soft=(0.32, 0.22, 0.14, 0.1))
	ARM = dict(top=(1.5, 5.1, 4.5), joint=(1.95, 4.45, 3.3), foot=(1.72, 5.65, 2.7), tip=(1.6, 6.18, 2.08), soft=0.16)
	HEAD_AT, TILT, HEAD_LONG = HEAD, TILT, 3.3 * BIG
	CLOSE = True
	LIP = [big(*p) for p in [(0.42, -0.44), (0.76, -0.33), (1.15, -0.245), (1.5, -0.235), (1.85, -0.29), (2.15, -0.355), (2.4, -0.355), (2.72, -0.2), (2.95, -0.25), (3.15, -0.39), (3.5, -0.45)]]
	CREASES = [
		([big(*p) for p in [(0.12, 0.42), (-0.12, 0.1), (-0.2, -0.35), (-0.1, -0.95)]], 0.07, 0.075, -1),  # behind the jaw muscle
		([big(*p) for p in [(0.54, -0.22), (0.35, -0.32), (0.29, -0.46), (0.36, -0.6)]], 0.045, 0.045, -1),  # round the corner of the mouth
		([big(*p) for p in [(0.6, 0.12), (0.8, 0.03), (1.05, 0.08)]], 0.025, 0.035, 1)]  # bag under the eye
	JAW_AT = big(-0.02, -0.36)
	MOUTH_DEPTH, MOUTH_INSET = big(0.13, 0.17), 0.28
	GAPE = 30
	NOSTRILS = (*big(0.33, 1.98, 0.19, 0.085, 0.032), 12)
	EYE = dict(r=0.12, sink=0.36, origin=(0.02, *side_view(*big(0.84, 0.24))), aim=(1, 0.06, 0.0), gaze=(0.93, 0.36, 0.0))
	EYE_UV = (6.5, 4.5)
	LID = dict(open=19, low=-36, close=13, low_close=24, angry=14)
	HEAD_LOOK = (0, 0.95, -0.5, 5.0)
	NECK = dict(at=(0, 7.55, 7.05), axis=(0, 0.6, 0.8), reach=2.0)
	VOXEL = 0.055
	LO, HI = (-2.9, -15.4, -0.1), (2.9, 13.5, 11.4)
	SIZE = ((3.8, 5.8), (26, 28.8), (10.4, 11.4))
	TOE, HEEL, SOLE = 1.1, -0.45, 1.5
	SNOUT_Y, SNOUT_MAX = 11.8, 0.3
	MEAL = 0.14
	SCALE = 0.066
	RINGS = 18
	TRIS, MAX_TRIS = 3520, 9500
	FACE_DETAIL = 0.13
	FOLD_TAIL = 0.9
	GAIT = flatter(two_legs(4.75, walk=(36, 0.64, 0.7, 0.07), run=(22, 0.42, 0.78, 0.1), flee=(17, 0.36, 0.88, 0.11), track=0.04), 0.7)
	KNEE_MIN, ANKLE_MIN = 56, 62  # short legs under a long foot
	M = dict(look=13, tail=4,
		walk=dict(tail=4, bob=0.02, roll=2, yaw=3), run=dict(tail=4, lift=-1, neck=-10, pitch=-1), flee=dict(tail=5, lift=-1, neck=-16, pitch=-3),
		graze=dict(hips=-16, chest=-8, neck=-72, head=30, crouch=0.12, up=0.2), startle=dict(jump=0.07, crouch=0.07, pitch=5, neck=9),
		struggle=dict(thrash=12), exhausted=dict(neck=-30, head=8, pitch=-4))
	FOLDS = [
		([(6.75, 7.0), (6.5, 6.4), (6.45, 5.7), (6.6, 5.1)], 0.07, 0.1, 1),  # foot of the neck
		([(7.6, 7.5), (7.45, 7.0), (7.5, 6.5)], 0.045, 0.08, 1),
		([(4.25, 5.9), (3.85, 5.2), (3.8, 4.5), (4.05, 3.9)], 0.06, 0.1, 1),  # behind the shoulder
		([(1.05, 5.2), (1.5, 4.6), (1.55, 4.0), (1.3, 3.5)], 0.05, 0.11, -1),  # in front of the thigh
		([(0.2, 2.95), (0.7, 2.75), (1.4, 2.75)], 0.03, 0.08, 1),  # knee
		([(-0.85, 1.85), (-0.35, 1.7), (0.15, 1.8)], 0.035, 0.06, 1),  # ankle
		([(4.0, 3.75), (4.35, 3.6), (4.7, 3.75)], 0.035, 0.06, 1),  # elbow
	]
	# sail: the bright field; band: the dark tongues in it.
	COATS = {
		"Red": dict(hide=rgb(114, 90, 74), back=rgb(56, 48, 46), belly=rgb(176, 152, 124), dark=rgb(30, 24, 24), rim=rgb(124, 92, 76), lid=rgb(130, 104, 86),
			sail=rgb(162, 58, 40), band=rgb(74, 38, 34), iris=rgb(216, 206, 116), claw=rgb(62, 54, 50)),
		"Orange": dict(hide=rgb(74, 68, 64), back=rgb(36, 34, 36), belly=rgb(156, 134, 108), dark=rgb(20, 18, 20), rim=rgb(120, 82, 50), lid=rgb(104, 86, 72),
			sail=rgb(212, 112, 34), band=rgb(58, 40, 32), iris=rgb(216, 206, 116), claw=rgb(52, 48, 48)),
		"Swamp": dict(hide=rgb(108, 106, 70), back=rgb(56, 60, 42), belly=rgb(188, 178, 132), dark=rgb(30, 32, 22), rim=rgb(124, 118, 76), lid=rgb(130, 126, 86),
			sail=rgb(146, 122, 58), band=rgb(62, 66, 42), iris=rgb(216, 206, 116), claw=rgb(72, 66, 52)),
		"Blue": dict(hide=rgb(112, 122, 130), back=rgb(58, 68, 80), belly=rgb(190, 188, 176), dark=rgb(28, 34, 42), rim=rgb(122, 132, 140), lid=rgb(130, 138, 142),
			sail=rgb(74, 112, 142), band=rgb(48, 60, 76), iris=rgb(216, 206, 116), claw=rgb(64, 66, 70)),
	}
	# The spines from front to back: y at the back, y and z of the tip. The front one stands clear of the seat (measure/seat.py).
	SPINES = [(3.95, 4.05, 6.95), (3.5, 3.82, 7.95), (2.98, 3.4, 8.88), (2.4, 2.82, 9.68), (1.76, 2.1, 10.3), (1.08, 1.28, 10.73), (0.36, 0.38, 10.96),
		(-0.4, -0.58, 11.0), (-1.18, -1.58, 10.88), (-1.98, -2.6, 10.6), (-2.8, -3.6, 10.15), (-3.64, -4.58, 9.5), (-4.5, -5.5, 8.72), (-5.35, -6.38, 7.9),
		(-6.1, -7.1, 7.28), (-6.75, -7.7, 6.95), (-7.35, -8.27, 6.74), (-7.95, -8.85, 6.62), (-8.55, -9.45, 6.48), (-9.15, -10.05, 6.42), (-9.75, -10.65, 6.26),
		(-10.4, -11.25, 6.18), (-11.05, -11.85, 6.02), (-11.7, -12.45, 5.95), (-12.4, -13.08, 5.78), (-13.08, -13.67, 5.7), (-13.7, -14.25, 5.52), (-14.25, -14.6, 5.42)]
	SPLIT = 13
	FOOT = [(-14.4, 5.18), (-13, 5.14), (-10.5, 5.16), (-8, 5.28), (-5.5, 5.55), (-3, 5.93), (-0.8, 6.11), (1.5, 6.18), (3.6, 6.2), (4.5, 6.28)]
	# The right hand's claws, thumb first: see mitt().
	CLAWS = [(0.26, 0.5, 1.1, 0.2), (0.0, 0.04, 0.84, 0.16), (-0.25, -0.28, 0.7, 0.145)]

	# -- shape --
	def parts(self):
		out = super().parts()
		for p in out:
			p.tau = {"trunk": 0.26, "sail": 0.3, "thighL": 0.4, "thighR": 0.4, "hamL": 0.34, "hamR": 0.34}.get(p.name, p.tau)
		return out

	def shape(self):
		self.sail = Sail(self.SPINES, self.FOOT, self.SPLIT)
		self.hind_leg((1.62, 0.98), 0.9, (0.8, 0.52), (0.5, 0.44), flat=0.72, k=0.34, lean=0.12)
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			self.add("ham" + s, ell((sx * 0.9, -1.2, 4.4), (0.72, 1.6, 1.0), rot_x(10)), 0.5, w, "torso", 0.2)
			self.add("kneecap" + s, ell((x, 1.02, 3.02), (0.54, 0.5, 0.66), rot_x(-15)), 0.3, w, "leg")
			self.add("heel" + s, ell((x, -0.52, 1.45), (0.35, 0.37, 0.42)), 0.18, w, "leg")
			a = self.arm_w(s)
			self.add("elbow" + s, ell(np.array(self.ARM["joint"]) * (sx, 1, 1) + (0, -0.04, 0.02), (0.4, 0.42, 0.44)), 0.18, a, "arm")
			self.add("shoulder" + s, ell((sx * 1.32, 4.95, 4.75), (0.72, 1.1, 1.3), rot_x(18)), 0.4, a, "torso", 0.18)
		self.heavy_foot([(-36, 0.95), (-12, 1.35), (13, 1.42), (37, 1.1)], (0.35, 0.22), (0.56, 0.18), (0.56, 0.54, 0.33), k=0.07)
		self.arm_parts((0.8, 0.52), (0.55, 0.36), k=0.32)
		self.mitt((0.3, 0.46, 0.46), self.CLAWS)
		self.skull()

	def loft(self, name, stations, k, region):
		"""A loft along the head: (a, b, half width, up, down, squareness), before BIG."""
		L = Trunk([big(*p[:5]) + tuple(p[5:]) for p in stations], 60)

		def f(P):
			a, b = self.head_ab(P)
			return L(np.stack([P[:, 0], a, b], 1))
		self.add(name, f, k * BIG, self.head_w, region)

	def lump(self, name, c, r, k, **more):
		"""head() with its numbers before BIG."""
		self.head(name, big(*c), big(*r), k * BIG, **more)

	def skull(self):
		self.loft("skull", [
			(-0.15, 0.0, 0.64, 0.46, 0.5, 2.3), (0.3, 0.02, 0.72, 0.5, 0.5, 2.6), (0.75, 0.03, 0.64, 0.51, 0.46, 2.8), (1.15, 0.0, 0.54, 0.51, 0.36, 2.6),
			(1.55, -0.03, 0.49, 0.49, 0.3, 2.7), (1.95, -0.08, 0.46, 0.46, 0.3, 2.8), (2.3, -0.14, 0.45, 0.42, 0.29, 2.8), (2.64, -0.12, 0.4, 0.34, 0.18, 2.6),
			(2.93, -0.13, 0.46, 0.38, 0.2, 2.6), (3.13, -0.2, 0.45, 0.37, 0.26, 2.5), (3.3, -0.26, 0.27, 0.25, 0.22, 2.2)], 0.09, "head")
		self.loft("jaw", [
			(-0.12, -0.42, 0.58, 0.27, 0.48), (0.3, -0.46, 0.64, 0.3, 0.62, 2.3), (0.8, -0.44, 0.56, 0.28, 0.6, 2.4), (1.35, -0.42, 0.43, 0.2, 0.5, 2.5),
			(1.95, -0.47, 0.39, 0.17, 0.4, 2.5), (2.4, -0.48, 0.36, 0.14, 0.36, 2.5), (2.7, -0.42, 0.37, 0.22, 0.44, 2.4), (2.98, -0.46, 0.39, 0.2, 0.42, 2.4), (3.15, -0.48, 0.31, 0.12, 0.31, 2.3), (3.24, -0.47, 0.11, 0.08, 0.13)], 0.03, "jaw")
		# A low rough crest: two leaning points on the middle line, and a blunt horn on the brow over each eye.
		self.head_cone("crest", big(0, 0.98, 0.46), big(0, 0.55, 0.74), *big(0.18, 0.06, 0.1), squash=(0.75, 1))
		self.head_cone("crest2", big(0, 1.42, 0.37), big(0, 1.06, 0.57), *big(0.15, 0.06, 0.1), squash=(0.7, 1))
		self.lump("keel", (0, 1.5, 0.37), (0.1, 0.62, 0.12), 0.13, rot=-15)
		self.head_cone("browhorn", big(0.45, 0.92, 0.4), big(0.52, 0.52, 0.66), *big(0.13, 0.045, 0.07), pair=True)
		self.head_cone("ridge", big(0.22, 1.2, 0.38), big(0.17, 2.45, 0.21), *big(0.075, 0.04, 0.07), pair=True)  # nasal: brow to snout
		self.head_cone("brow", big(0.57, 0.42, 0.44), big(0.45, 1.2, 0.285), *big(0.1, 0.09, 0.055), pair=True)  # hard edge right over the eye
		self.head_cone("bar", big(0.5, 1.12, 0.29), big(0.47, 1.14, -0.02), *big(0.06, 0.05, 0.07), pair=True)
		self.head_cone("cheekbone", big(0.62, 0.26, -0.06), big(0.42, 1.5, -0.1), *big(0.1, 0.05, 0.08), pair=True)
		self.lump("muscle", (0.6, 0.12, -0.38), (0.24, 0.36, 0.52), 0.08, pair=True)  # jaw muscle, down to the corner of the jaw
		self.head_cone("jawedge", big(0.54, 0.1, -1.0), big(0.24, 2.1, -0.76), *big(0.14, 0.03, 0.12), region="jaw", pair=True)

	def hollow(self, P):
		"""1 in the long dip of the cheek between eye and nostril, and round the eye."""
		a, b = self.head_ab(P)
		a, b = a / BIG, b / BIG
		front = smoothstep(1.0, 0.2, np.hypot((a - 1.42) / 0.3, (b - 0.09 + 0.16 * (a - 1.42)) / 0.12))
		eye = smoothstep(1.0, 0.35, np.hypot((a - 0.88) / 0.2, (b - 0.17) / 0.15))
		back = 0.7 * smoothstep(1.0, 0.3, np.hypot((a - 0.42) / 0.17, (b - 0.16) / 0.16))
		return np.maximum(np.maximum(front, 0.8 * eye), back) * smoothstep(0.1, 0.2, np.abs(P[:, 0]))

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero((np.abs(d) < 0.2) & (P[:, 1] > 9))[0]
		if len(m):
			d[m] += 0.1 * self.hollow(P[m])
		return d

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""The claws of the feet lie flatter: their points stay clear of the ground."""
		super().claw(name, at, out, long, r, bone, 0.28 if name.startswith("clawB") else droop, n)

	def extras(self):
		"""Cones that interlock outside the lips: a rosette at the tip, the lower jaw's biggest in the notch, the longest upper ones on the
		swell behind it, small ones back under the eye."""
		self.fangs(True, [(0.17, 0.1, 0.034), (0.225, 0.16, 0.042), (0.275, 0.12, 0.038), (0.33, 0.22, 0.05), (0.38, 0.18, 0.046), (0.435, 0.3, 0.062), (0.49, 0.23, 0.054),
			(0.545, 0.38, 0.072), (0.6, 0.29, 0.062), (0.65, 0.2, 0.05), (0.7, 0.13, 0.04), (0.8, 0.22, 0.05), (0.845, 0.35, 0.066), (0.888, 0.26, 0.056), (0.93, 0.39, 0.07), (0.975, 0.27, 0.056)])
		self.fangs(False, [(0.22, 0.1, 0.034), (0.3, 0.15, 0.04), (0.37, 0.12, 0.038), (0.45, 0.18, 0.046), (0.52, 0.14, 0.042), (0.585, 0.2, 0.048), (0.67, 0.22, 0.05),
			(0.725, 0.36, 0.066), (0.775, 0.3, 0.06), (0.825, 0.2, 0.048), (0.87, 0.31, 0.06), (0.915, 0.24, 0.05), (0.96, 0.33, 0.06)])
		self.lick(*big(0.75, 2.62, 0.21))
		V, F, self.sail_u = self.sail.mesh()
		self.piece("sail", V, F, "Hips", self.sail_paint, 1.25, (0, 0, 0))

	def lick(self, a0, a1, wide):
		"""The tongue: broad, thick, with a deep groove down its middle."""
		xs = np.array([-1.0, -0.86, -0.45, 0.0, 0.45, 0.86, 1.0])
		up = np.array([0.0, 0.62, 1.0, 0.42, 1.0, 0.62, 0.0])
		V, F, n, rings = [], [], len(xs), 8
		for i in range(rings):
			t = i / (rings - 1)
			a = a0 + (a1 - a0) * t
			w = wide * (1.12 - 0.3 * t) * math.sqrt(max(0.05, 1 - max(0.0, (t - 0.8) / 0.2) ** 2))
			b = float(self.lip(np.array([a]))[0]) - 0.92 * self.MOUTH_DEPTH[1]
			V += [self.hp(x * w, a, b + 0.62 * self.MOUTH_DEPTH[1] * h * (1 - 0.35 * t)) for x, h in zip(xs, up)]
		F += [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(rings - 1) for j in range(n - 1)]
		F.append(tuple(range((rings - 1) * n, rings * n)))

		def paint(P, N, C):
			a, _ = self.head_ab(P)
			c = mix(np.tile(rgb(136, 52, 64), (len(P), 1)), rgb(214, 122, 128), smoothstep(a0, a0 + 0.5 * (a1 - a0), a))
			ribs = 0.5 + 0.5 * np.sin(np.abs(P[:, 0]) * 95 + 3 * noise3(P * 6))
			return c * (0.8 + 0.16 * ribs + 0.12 * smoothstep(0, 1, N @ self.UP) - 0.34 * smoothstep(0.045, 0.0, np.abs(P[:, 0])))[:, None]
		self.piece("tongue", V, F, "Jaw", paint, 1.0)

	def build_mesh(self):
		"""Every spine of the sail goes with the spot of the back it stands on."""
		ob = super().build_mesh()
		k = next(i for i, p in enumerate(self.pieces) if p["name"] == "sail")
		at = np.nonzero(self.kind == PIECE + k)[0]
		b, _ = self.sail.ray(self.sail_u)
		W = self.axis_w(np.stack([0 * self.sail_u, b[:, 0], b[:, 1] - 0.3], 1))
		for j, i in enumerate(at):
			w = {n: float(v[j]) for n, v in W.items() if v[j] > 0.01}
			self.fixed[int(i)] = {n: v / sum(w.values()) for n, v in w.items()}
		return ob

	def sail_paint(self, P, N, C):
		"""Smooth stretched leather: a dark field with bright streaks along the spines and fine streaks upwards, no scales. The relief of
		spines, sunk membrane and fibres is painted in as light and shade."""
		S = self.sail
		u, t = S.place(P)
		h = t * S.long(u)
		c = np.abs(u - np.round(u))
		tall = smoothstep(0.8, 3.0, S.long(u))
		fine = noise3(np.stack([u * 14, h * 0.45, 0 * u], 1) + 9) - 0.5
		finer = noise3(np.stack([u * 34, h * 0.8, 0 * u], 1) + 21) - 0.5
		cloud = fbm(np.stack([u * 0.8, h * 0.8, 0 * u], 1), 1.0, 3, 4) - 0.5
		field = mix(np.tile(C["band"], (len(P), 1)), C["dark"], np.clip(0.55 + 0.9 * cloud + 0.7 * fine, 0, 1))
		lit = S.streak(u, t, h)
		glow = np.clip(C["sail"] * 1.0, 0, 1)
		hot = np.clip(C["sail"] * 1.22 + np.array([0.06, 0.07, 0.0]), 0, 1)
		col = mix(field, mix(np.tile(glow, (len(P), 1)), hot, np.clip(0.5 + 1.6 * fine + 0.8 * cloud, 0, 1)), np.clip(lit * (0.92 + 0.6 * finer), 0, 1))
		bone = smoothstep(0.1, 0.03, c)
		groove = np.exp(-((c - 0.155) / 0.05) ** 2)
		col = col * (1 + 0.32 * bone - 0.42 * groove * (0.5 + 0.5 * tall) + 0.5 * fine + 0.42 * finer)[:, None]
		col = mix(col, C["lid"], 0.22 * bone * (1 - lit))
		col = mix(col, C["back"] * 0.8, 0.8 * smoothstep(0.45, 0.0, h + 0.5 * fine))
		return np.clip(col, 0, 1)

	def detail(self, P):
		"""Hands, feet, neck and the sail's edge keep more triangles; the flat sides of the sail need few."""
		at = np.array(self.ARM["foot"]) + 0.6 * unit(np.array(self.ARM["tip"]) - self.ARM["foot"])
		k = np.minimum(super().detail(P), 0.15 + 0.85 * smoothstep(1.1, 1.6, _len(P - at * np.stack([np.sign(P[:, 0]), *np.ones((2, len(P)))], 1))))
		k = np.minimum(k, 1 - 0.55 * smoothstep(5.6, 6.6, P[:, 1]) * smoothstep(5.0, 5.6, P[:, 2]))
		tip = smoothstep(0.55, 0.35, _len(P - self.hp(0, *big(3.1, -0.3))))
		return np.minimum(k * (1 - 0.65 * tip) , 0.55 + 0.45 * smoothstep(0.5, 1.0, P[:, 2]))

	# -- colours --
	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		x, y, z = P.T
		wob = self.once("wob", P, lambda: fbm(P, 0.6, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 1.7, 4, 2) - 0.5)
		a, b = (v / BIG for v in self.head_ab(P))
		head = np.isin(region, ["head", "jaw"])
		off = self.once("off", P, lambda: self.trunk(P))
		limb = np.where(head, 0, smoothstep(0, 0.6, off))
		h = np.where(head, mix(h[:, None], (b / 0.42 + 0.35)[:, None], smoothstep(0.0, 0.7, a))[:, 0], h)
		inner = smoothstep(0.35, -0.8, N[:, 0] * np.sign(x))
		foot = smoothstep(1.7, 0.3, z + 0.9 * wob)
		back = smoothstep(-0.15, 0.85, h + 0.9 * wob + 0.4 * wild)
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], np.maximum(back * (1 - 0.55 * limb), 0.6 * foot * limb))
		# Broad dark clouds come down over the flanks and the tail.
		q = y + 1.1 * wob + 0.25 * wild
		saddle = bands(q, 2.3, 0.42, 0.4) * smoothstep(-0.75, 0.2, h + 0.6 * wild) * (1 - limb) * smoothstep(8.6, 7.4, y)
		col = mix(col, C["back"], 0.75 * saddle)
		low = smoothstep(-0.2, -0.85, h + 0.6 * wob + 0.3 * wild - 0.25 * head)
		col = mix(col, C["belly"], low * (1 - limb) * 0.85 + 0.5 * inner * limb * (1 - foot))
		# The streaks of the ridge run down over the sides of the tail.
		low = z - np.interp(y, *np.array(self.FOOT).T)  # steeper there than the spines
		Q = np.stack([x, y + 0.35 * wob, z - 0.55 * np.minimum(low, 0)], 1)
		u, t = self.once("ray", P, lambda: self.sail.place(Q))
		run = self.once("run", P, lambda: self.sail.streak(u, t, t * self.sail.long(u)))
		col = mix(col, C["back"], 0.6 * smoothstep(-2.5, -5.0, y) * smoothstep(-0.6, 0.3, h + 0.5 * wob) * (1 - limb))
		col = mix(col, C["sail"], 0.72 * run * (0.75 + 1.2 * wild) * smoothstep(-3.0, -5.0, y) * smoothstep(-0.75, 0.25, h + 0.9 * wild) * (1 - limb))
		# A breath of the sail's colour on the crest and behind the eye.
		blush = head * np.maximum(0.45 * smoothstep(1.0, 0.0, np.hypot((a - 1.4) / 1.0, (b - 0.42) / 0.36) + 0.8 * wild), 0)
		col = mix(col, C["sail"], 1.3 * blush)
		col = col * (1 - 0.2 * head * self.hollow(P))[:, None]
		brow = np.exp(-((b - 0.445 + 0.236 * (a - 0.48)) / 0.05) ** 2) * smoothstep(0.35, 0.5, a) * smoothstep(1.35, 1.1, a) * smoothstep(0.2, 0.3, np.abs(x))
		col = mix(col, C["lid"], 0.75 * brow * head)
		col = mix(col, C["dark"] * 0.7, 0.85 * self.gum(P) * head)
		col = mix(col, C["dark"], 0.72 * smoothstep(3.0, 1.4, self.round_eye(P)) * head * (1 - 0.8 * brow))
		return col * (1 + 0.3 * wob + 0.24 * wild)[:, None]

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip == "Graze":  # the tail stays near level while the body tips
			for i, k in enumerate((0.5, 0.25, 0.1)):
				A[f"Tail{i + 1}"][0] -= k * A["Hips"][0]
			for s in SIDES:  # the hands are tucked up, clear of the ground
				A[f"LegF{s}_Upper"][0] += 8
				A[f"LegF{s}_Lower"][0] += 26
		if clip == "Exhausted":  # nor do the long claws reach it here
			for s in SIDES:
				A[f"LegF{s}_Upper"][0] += 8
				A[f"LegF{s}_Lower"][0] += 24

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":  # a low hop: the toes hang less than the base's
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=-0.02 * self.HIP * air, dz=0.02 * self.HIP * air, pitch=-9 * air, blend=0.1 * self.HIP)
		out = super().leg_target(clip, t, f, key, leg, P)
		if clip == "Struggle" and out:  # stamping, the foot rises far enough for the long toes that hang from it
			F, th = out
			F = F + Vector((0, 0, max(0.0, 1.95 * math.sin(max(0.0, -th)) - (F.z - leg["fet"].z))))
			return F, th
		return out


if __name__ == "__main__":
	main(Spinosaurus)
