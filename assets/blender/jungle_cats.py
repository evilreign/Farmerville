"""The jaguar and the tiger: the same bones, but each its own skeleton, body, coat and way of going (SWAY, FOLD, ...).

Run jaguar.py or tiger.py (options in zone6_common.py). Lengths are in design units: the shoulder is 3 high and
the trunk 4 long; a species is K studs a unit. The head is drawn in its own units (see to_head).

What makes them read as grown big cats (measured on photos of adults; the young-looking pair before them are the cubs):
  * the head is small, about 0.37 of the shoulder height long, with a flat, broad skull and small eyes a third of the way down
    the face; the nose hangs low on a straight bridge, over a short, wide, deep muzzle and a heavy chin;
  * a trunk about equally deep from the chest to the flank, never a deep chest over a thin waist, and shoulder blades
    that slide under the skin (LegF*_Shoulder);
  * real hind legs: thigh forward to the knee, shin back to a high hock, a long upright foot (LegB*_Hock), the paw;
  * two different bodies: the tiger is thick and muscular (LIMB, HAUNCH, NECK_R), the jaguar long and low (BACK, TRUNK).

How they move (see trunk, foot and GAITS):
  * every pose starts from the angle of each part of the trunk in the world. In the gallop the bend is between the
    pelvis and the ribs; the chest stays close to level and the neck holds the head at one height;
  * a foot is a point on the ground plus the pitch of the paw. It lands heel first, stays put, rolls over the toes,
    folds, swings and is already moving back when it lands.

Clips (24 fps): Idle 72, Walk 34 (jaguar 36), Run 16 (15) (a gallop: hind pair, fore pair, then all four feet gathered in the air),
Graze 96 (crouched, lapping), Startle 36 (flinch, hop back, snarl), Flee 14 (13), Struggle 28 (rearing and swatting),
Exhausted 72 (panting), Squint 48.
"""

from __future__ import annotations

import math
import random

import bpy  # first: it brings mathutils
import numpy as np
from mathutils import Matrix, Vector

import skin_detail as S
import zone6_common as Z
from fur_tufts import grow
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid, sd_polyline,
	sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

TOE, HEEL = 0.27, -0.2  # from the middle of the pad to the points a paw rolls over
TAIL_S = (0.0, 0.26, 0.52, 0.77, 1.0)  # where Tail1 to Tail4 start and end
EAR = (0.365, 0.06, 0.37)  # middle of the right ear, head units
MZ = -0.16  # the muzzle, nose and mouth hang this much below where they are drawn (head units)
GAPE = 17  # degrees the mouth is modelled open
CANINES = (((0.11, 0.81, -0.15 + MZ), (0.108, 0.8, -0.33 + MZ), 0.037), ((0.082, 0.785, -0.26 + MZ), (0.082, 0.775, -0.1 + MZ), 0.032))  # upper, lower: root, tip, radius


def mirror(P):
	return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)


def stroke_field(Q, strokes):
	"""How deep each point (n, d) lies inside the nearest brush stroke: > 0 inside. A stroke is points (m, d) and half widths (m,)."""
	out = np.full(len(Q), -1.0)
	for pts, wid in strokes:
		lo, hi = pts.min(0) - 0.15, pts.max(0) + 0.15
		m = np.nonzero(np.all((Q >= lo) & (Q <= hi), 1))[0]
		q = Q[m]
		for i in range(len(pts) - 1):
			t = seg_t(q, pts[i], pts[i + 1])
			d = wid[i] + (wid[i + 1] - wid[i]) * t - _len(q - pts[i] - t[:, None] * (pts[i + 1] - pts[i]))
			out[m] = np.maximum(out[m], d)
	return out


def loop(u, keys, soft):
	"""Smooth curve through (time, value) keys that repeats every 1. It turns only at the keys, and then it is averaged over
	about `soft` to each side: muscles don't start or stop a joint at once."""
	n = len(keys)
	at = lambda j: (keys[j % n][0] + j // n, keys[j % n][1])
	rise = lambda j: (at(j + 1)[1] - at(j)[1]) / (at(j + 1)[0] - at(j)[0])

	def tan(j):
		a, b = rise(j - 1), rise(j)
		return 0.0 if a * b <= 0 else 3 * a * b / (max(a, b, key=abs) + 2 * min(a, b, key=abs))

	def value(u):
		i = max((j for j in range(n) if keys[j][0] <= u), default=n - 1)
		(x0, y0), (x1, y1) = at(i), at(i + 1)
		d = x1 - x0
		v = ((u - x0) % 1.0) / d
		return (2 * v**3 - 3 * v**2 + 1) * y0 + (v**3 - 2 * v**2 + v) * tan(i) * d + (3 * v**2 - 2 * v**3) * y1 + (v**3 - v**2) * tan(i + 1) * d
	taps = [i / 4 for i in range(-10, 11)]
	W = [math.exp(-i * i / 2) for i in taps]
	return sum(w * value((u + i * soft) % 1.0) for w, i in zip(W, taps)) / sum(W)


class JungleCat(Z.Animal):
	K = 1.0
	TIGER = False
	# The skeleton from the side, (y, z).
	HIPS, WAIST, RIBS, NAPE, HEAD = (-1.35, 2.42), (-0.5, 2.5), (0.4, 2.5), (1.4, 2.45), (2.15, 2.7)
	FORE = dict(x=0.43, blade=(1.2, 2.72), joint=(1.62, 1.95), elbow=(1.17, 1.5), wrist=(1.3, 0.4), ground=1.52)
	HIND = dict(x=0.4, joint=(-1.42, 2.3), knee=(-1.1, 1.57), hock=(-1.84, 0.98), ball=(-1.6, 0.2), ground=-1.47)
	BACK = 0.0  # how far the hind legs and the tail are moved back from there (the species' own HIPS and HIND include it)
	# The trunk: y -> top, bottom, half width.
	TRUNK = np.array([
		(-2.08, 2.52, 2.15, 0.16), (-1.85, 2.76, 1.8, 0.37), (-1.45, 2.88, 1.55, 0.48), (-1.0, 2.86, 1.44, 0.495), (-0.55, 2.81, 1.36, 0.505),
		(0.0, 2.78, 1.28, 0.51), (0.55, 2.8, 1.23, 0.505), (1.05, 2.86, 1.21, 0.5), (1.5, 2.87, 1.3, 0.46), (1.87, 2.74, 1.5, 0.39), (2.12, 2.52, 1.86, 0.22)])
	LIMB, HAUNCH, PAW, NECK_R = 1.0, 1.0, 1.0, (0.52, 0.43)  # thickness of the forelegs and shoulders, of the hind legs, size of the paws; neck
	WIDE = 1.0  # of the head
	HEAD_S = 0.88
	# How a species carries itself: roll and sway of the walk, how far the back folds in the gallop, and how much lower
	# the head hangs in the walk and the trunk in the gallop.
	SWAY, FOLD, HEAD_LOW, RUN_LOW = 1.0, 1.0, 0.0, 0.0
	RISE = (0.1, -0.02)  # how much taller than the model it walks, at the hips and the shoulders
	# The stand (Idle, and both ends of Startle): the hips up, so the hind legs carry the cat instead of crouching under it,
	# and no two feet side by side. Pitch and height of the trunk; how far forward each foot is; lean of the hind feet.
	STAND = dict(pitch=-2.1, at=0.06, feet=dict(FL=0.07, FR=-0.07, BL=-0.24, BR=-0.06), shank=dict(BL=-10, BR=-5))
	VOXEL = 0.024
	TRIS = 4900
	TUFTS = 1180
	EYE_SEGS, LID_SEGS, EYE_UV = 20, 16, (3.6, 2.8)  # the chase pushes in until one eye fills a third of the screen
	MAX_TRIS = 8500  # with the tufts
	MAX_KB = 3072  # painted hair packs badly
	TEX_RES = 1024
	CLIPS = {"Idle": 72, "Walk": 34, "Run": 16, "Graze": 96, "Startle": 36, "Flee": 14, "Struggle": 28, "Exhausted": 72}
	# duty and exc as in zone6_common.py. Then, for the (hind, fore) feet: ahead = share of the sweep in front of the foot's
	# rest spot, lift = how high the swing goes, top = when in the swing that is, off and land = how fast the foot moves back as
	# it leaves and as it lands (1 = as fast as the ground: exact, but in the gallop that whips the leg).
	GAITS0 = {
		"Walk": dict(duty=0.6, exc=2.32, ahead=(0.44, 0.4), lift=(0.095, 0.075), top=(0.42, 0.53), off=(0.9, 0.9), land=(0.8, 0.5), phase={"BL": 0.0, "FL": 0.23, "BR": 0.5, "FR": 0.73}),
		"Run": dict(duty=0.3, exc=2.6, ahead=(0.45, 0.375), lift=(0.34, 0.37), top=(0.42, 0.42), off=(0.35, 0.1), land=(0.2, 0.35), phase={"BL": 0.0, "BR": 0.1, "FR": 0.435, "FL": 0.53}),
		"Flee": dict(duty=0.26, exc=2.75, ahead=(0.45, 0.38), lift=(0.36, 0.38), top=(0.41, 0.42), off=(0.35, 0.0), land=(0.2, 0.25), phase={"BL": 0.0, "BR": 0.08, "FR": 0.42, "FL": 0.5}),
	}
	ACTION = (("Startle", (4, 8, 12, 18, 25), "side"), ("Flee", (0, 3, 6, 8, 11), "side"), ("Struggle", (3, 8, 14, 19, 24), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k) for c, g in self.GAITS0.items()}
		self.SOLE = 0.45 * k
		self.LO, self.HI = (-1.15 * k, -4.5 * k, -0.06), (1.15 * k, 3.75 * k, 3.65 * k)
		at = lambda *p: tuple(self.from_head(np.array(p, float)) * k)
		h = self.HEAD_S * k
		self.SNOUT_Y, self.SNOUT_MAX = at(0, 0.74, 0)[1], 0.4 * k
		self.EYE = dict(r=0.082 * h, sink=0.6 if self.TIGER else 0.68, origin=at(*self.EYE_AT), aim=(0.05, 1, 0), gaze=(0.25, 0.97, -0.02))
		self.LID = dict(open=27, low=-36, close=17, low_close=25, angry=17)  # shut: +10 and -11 degrees, so the middle of the pupil stays in sight
		self.NECK = dict(at=(0, 1.75 * k, 2.5 * k), axis=(0, 0.9, 0.43), reach=1.5 * k)
		self.HEAD_LOOK = (0, -0.2 * h, -0.1 * h, 1.75 * h)
		super().__init__(voxel_scale)

	def to_head(self, P):
		return (P - (0, *self.HEAD)) / self.HEAD_S

	def from_head(self, p):
		return np.asarray(p) * self.HEAD_S + (0, *self.HEAD)

	def make_eye(self, sx):
		"""The lids slant down towards the nose: the hard stare of a big cat."""
		e = super().make_eye(sx)
		a = sx * math.radians(self.EYE_SLANT)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		pts = [(-1.88, 2.52), (-2.2, 2.4), (-2.45, 2.02), (-2.58, 1.55), (-2.74, 1.12), (-3.05, 0.84), (-3.45, 0.82), (-3.8, 1.02)]
		if not self.TIGER:
			pts = [(-1.88, 2.5), (-2.17, 2.37), (-2.38, 2.02), (-2.48, 1.6), (-2.6, 1.2), (-2.82, 0.92), (-3.12, 0.85), (-3.4, 0.98)]
		pts = [(y + self.BACK, z) for y, z in pts]
		x = np.linspace(0, len(pts) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.15, 0.1, len(out)) * (1 if self.TIGER else 1.05), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		h = lambda *p: tuple(self.from_head(np.array(p, float)))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, *self.HIPS), (0, *self.WAIST), "Root"),
			"Spine": ((0, *self.WAIST), (0, *self.RIBS), "Hips"),
			"Chest": ((0, *self.RIBS), (0, *self.NAPE), "Spine"),
			"Neck": ((0, *self.NAPE), (0, *self.HEAD), "Chest"),
			"Head": ((0, *self.HEAD), h(0, 1.0, 0), "Neck"),
			"Jaw": (h(*self.HINGE), h(0, 1.0, self.LZ - 0.3), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (h(sx * (EAR[0] - 0.04), 0.09, EAR[2] - 0.08), h(sx * (EAR[0] + 0.02), 0.07, EAR[2] + 0.14), "Head")
			for n, L, par, chain in (("LegF" + s, self.FORE, "Chest", ("blade", "joint", "elbow", "wrist")), ("LegB" + s, self.HIND, "Hips", ("joint", "knee", "hock", "ball"))):
				x = sx * L["x"]
				for part, a, b in zip(("Shoulder", "Upper", "Lower") if "blade" in chain else ("Upper", "Lower", "Hock"), chain, chain[1:]):
					B[f"{n}_{part}"] = ((x, *L[a]), (x, *L[b]), par)
					par = f"{n}_{part}"
				B[n + "_Hoof"] = ((x, *L[chain[-1]]), (x, L["ground"], 0.0), par)
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return {n: (tuple(v * self.K for v in h), tuple(v * self.K for v in t), p) for n, (h, t, p) in B.items()}

	def trunk_sdf(self, P):
		"""Cross-sections blended along the body, a little squarer than ellipses."""
		y = np.clip(P[:, 1], self.TRUNK[0, 0], self.TRUNK[-1, 0])
		i = np.clip(np.searchsorted(self.TRUNK[:, 0], y) - 1, 0, len(self.TRUNK) - 2)
		m = np.gradient(self.TRUNK[:, 1:], self.TRUNK[:, 0], axis=0)
		dx = (self.TRUNK[i + 1, 0] - self.TRUNK[i, 0])[:, None]
		u = (y[:, None] - self.TRUNK[i, 0][:, None]) / dx
		top, low, w = ((2 * u**3 - 3 * u**2 + 1) * self.TRUNK[i, 1:] + (u**3 - 2 * u**2 + u) * m[i] * dx + (3 * u**2 - 2 * u**3) * self.TRUNK[i + 1, 1:] + (u**3 - u**2) * m[i + 1] * dx).T
		rz, z = (top - low) / 2, P[:, 2] - (top + low) / 2
		q = ((np.abs(P[:, 0]) / w) ** 2.3 + (np.abs(z) / rz) ** 2.3) ** (1 / 2.3)
		d = (q - 1) * np.minimum(w, rz)
		return np.where(P[:, 1] == y, d, np.hypot(np.maximum(d, 0), P[:, 1] - y))

	def parts(self):
		tiger, W, B, G, PW, S0 = self.TIGER, self.WIDE, self.LIMB, self.HAUNCH, self.PAW, self.BACK
		out = []

		def add(name, sdf, k, bones, region):
			K = self.K
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=0.03))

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
			wc, wh = smoothstep(0.55, -0.25, t), smoothstep(0.6, 1.25, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone((0, 1.35, 2.3), (0, 2.15, 2.6), *self.NECK_R), 0.3, neck_w, "torso")
		for s, sx in SIDES.items():
			F, H = "LegF" + s, "LegB" + s
			x = sx * self.FORE["x"]
			# Fore leg: blade, shoulder and upper arm are one slab of muscle on the ribs; a long forearm, a wrist, a big paw.
			sh = two("Chest", F + "_Shoulder", lambda P: np.full(len(P), 0.75))
			add("blade" + s, ell((sx * 0.2, 1.2, 2.72), (0.12 * B, 0.37, 0.2), rot_x(-12)), 0.18, sh, "torso")
			add("shoulder" + s, ell((sx * (0.17 + 0.2 * B), 1.42, 2.17), (0.2 * B, 0.36 * B, 0.62), rot_x(26)), 0.13, sh, "torso")
			upper = lambda P, F=F: (lambda t: {F + "_Shoulder": 0.7 * smoothstep(0.7, 0.0, t), F + "_Upper": 1 - 0.7 * smoothstep(0.7, 0.0, t)})(seg_t(P, (0, *self.FORE["joint"]), (0, *self.FORE["elbow"])))
			add("arm" + s, cone((x, 1.52, 1.92), (x, 1.17, 1.52), 0.27 * B, 0.22 * B), 0.16, upper, "leg")
			fa = lambda P, F=F: (lambda t: (lambda u, l: {F + "_Upper": u, F + "_Hoof": l, F + "_Lower": 1 - u - l})(0.5 * smoothstep(0.22, 0.0, t), 0.5 * smoothstep(0.82, 1.0, t)))(seg_t(P, (0, *self.FORE["elbow"]), (0, *self.FORE["wrist"])))
			add("forearm" + s, cone((x, 1.2, 1.46), (x, 1.3, 0.42), 0.22 * B, 0.165 * B), 0.08, fa, "leg")
			paw = two(F + "_Lower", F + "_Hoof", lambda P: 0.5 + 0.5 * smoothstep(0.42, 0.24, P[:, 2]))
			add("wrist" + s, cone((x, 1.3, 0.4), (x, 1.42, 0.17), 0.165 * B, 0.17 * B), 0.05, paw, "paw")
			only = const_w(**{F + "_Hoof": 1})
			g = self.FORE["ground"]
			add("paw" + s, ell((x, g, 0.13), (0.225 * PW, 0.29, 0.165)), 0.05, only, "paw")
			for i in (-1.5, -0.5, 0.5, 1.5):
				add(f"toe{s}{i}", ell((x + i * 0.108 * PW, g + 0.23 - 0.05 * abs(i), 0.108), (0.064 * PW, 0.12, 0.11)), 0.03, only, "paw")
			# Hind leg: a broad thigh that tapers to the knee, a slim shin, the point of the hock, a long upright foot.
			x = sx * self.HIND["x"]
			th = two("Hips", H + "_Upper", lambda P: 0.15 + 0.8 * smoothstep(2.35, 1.7, P[:, 2] - 0.25 * (P[:, 1] - S0 + 1.4)))
			add("haunch" + s, ell((sx * (0.1 + 0.25 * G), S0 - 1.42, 2.17), (0.25 * G, 0.5 * G, 0.56), rot_x(-8)), 0.12, two("Hips", H + "_Upper", lambda P: 0.1 + 0.5 * smoothstep(2.5, 1.8, P[:, 2])), "torso")
			add("thigh" + s, cone((x, S0 - 1.38, 2.05), (sx * (self.HIND["x"] + 0.03), S0 - 1.1, 1.58), 0.38 * G, 0.22 * G), 0.14, th, "leg")
			add("ham" + s, cone((x, S0 - 1.68, 2.0), (x, S0 - 1.42, 1.4), 0.25 * G, 0.14 * G), 0.14, th, "leg")
			shin = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Upper": u, H + "_Hock": l, H + "_Lower": 1 - u - l})(0.5 * smoothstep(0.3, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["knee"]), (0, *self.HIND["hock"])))
			add("shin" + s, cone((x, S0 - 1.08, 1.53), (x, S0 - 1.8, 1.0), 0.21 * G, 0.125 * G), 0.08, shin, "leg")
			add("calf" + s, cone((x, S0 - 1.35, 1.46), (x, S0 - 1.72, 1.1), 0.17 * G, 0.11 * G), 0.1, shin, "leg")
			foot = lambda P, H=H: (lambda t: (lambda u, l: {H + "_Lower": u, H + "_Hoof": l, H + "_Hock": 1 - u - l})(0.5 * smoothstep(0.2, 0.0, t), 0.5 * smoothstep(0.8, 1.0, t)))(seg_t(P, (0, *self.HIND["hock"]), (0, *self.HIND["ball"])))
			add("foot" + s, cone((x, S0 - 1.86, 0.98), (x, S0 - 1.62, 0.22), 0.13 * G, 0.145 * G), 0.05, foot, "leg")
			paw = two(H + "_Hock", H + "_Hoof", lambda P: 0.5 + 0.5 * smoothstep(0.3, 0.16, P[:, 2]))
			only = const_w(**{H + "_Hoof": 1})
			g = self.HIND["ground"]
			add("hpaw" + s, ell((x, g, 0.12), (0.19 * PW, 0.28, 0.15)), 0.05, paw, "paw")
			for i in (-1.5, -0.5, 0.5, 1.5):
				add(f"htoe{s}{i}", ell((x + i * 0.094 * PW, g + 0.22 - 0.05 * abs(i), 0.1), (0.057 * PW, 0.115, 0.1)), 0.03, only, "paw")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.09, b + 0.09, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		# The head, in head units: a broad, rather flat skull, the eyes a third of the way down the face, a straight bridge
		# down to a nose that hangs low, a wide, deep, square muzzle and a heavy chin.
		if tiger:
			on_head("skull", ell((0, 0.2, 0.08), (0.45 * W, 0.42, 0.375)), 0.18)
			on_head("forehead", ell((0, 0.38, 0.17), (0.34 * W, 0.25, 0.2)), 0.16)
			on_head("bridge", cone((0, 0.46, 0.1), (0, 0.8, self.MZ + 0.02), 0.2, 0.16), 0.12)
			on_head("muzzle", lambda P: sd_roundbox(P, (0, 0.61, self.MZ - 0.12), (0.26 * W, 0.27, 0.23), 0.16), 0.13)
			on_head("jaw", lambda P: sd_roundbox(P, (0, 0.44, self.LZ - 0.29), (0.23 * W, 0.37, 0.155), 0.135), 0.13)
			for s, sx in SIDES.items():
				on_head("cheekbone" + s, ell((sx * 0.31 * W, 0.33, -0.05), (0.21, 0.27, 0.27)), 0.14)
				on_head("masseter" + s, ell((sx * 0.3 * W, 0.18, -0.27), (0.22, 0.3, 0.29)), 0.16)
				on_head("brow" + s, cone((sx * 0.11, 0.59, 0.2), (sx * 0.31, 0.49, 0.22), 0.075, 0.07), 0.08)
				on_head("pad" + s, ell((sx * 0.14 * W, 0.765, self.MZ - 0.12), (0.17 * W, 0.18, 0.175), rot_x(-6)), 0.06, "muzzle")
		else:  # a jaguar: the eyes further down, a long plain bridge to a low nose, a short deep muzzle half as wide as the round cheeks
			on_head("skull", ell((0, 0.16, 0.05), (0.43, 0.42, 0.375)), 0.18)
			on_head("forehead", ell((0, 0.4, 0.13), (0.29, 0.26, 0.21)), 0.16)
			on_head("bridge", lambda P: sd_roundbox((P - (0, 0.625, -0.13)) @ rot_x(-46), (0, 0, 0), (0.145, 0.31, 0.16), 0.09), 0.08)
			on_head("muzzle", lambda P: sd_roundbox(P, (0, 0.64, self.LZ - 0.1), (0.23, 0.25, 0.175), 0.15), 0.12)
			on_head("jaw", lambda P: sd_roundbox(P, (0, 0.46, self.LZ - 0.23), (0.205, 0.36, 0.13), 0.115), 0.12)
			for s, sx in SIDES.items():
				on_head("cheekbone" + s, ell((sx * 0.27, 0.34, -0.04), (0.205, 0.27, 0.25)), 0.16)
				on_head("masseter" + s, ell((sx * 0.265, 0.16, -0.25), (0.215, 0.32, 0.3)), 0.18)
				on_head("brow" + s, cone((sx * 0.12, 0.6, 0.14), (sx * 0.31, 0.46, 0.14), 0.065, 0.06), 0.1)
				on_head("pad" + s, ell((sx * 0.12, 0.79, self.LZ - 0.125), (0.145, 0.17, 0.125), rot_x(-6)), 0.06, "muzzle")
		for s, sx in SIDES.items():
			if tiger:  # the ruff: longer fur behind the cheeks, down to the jaw
				for i, (y, z, w, r) in enumerate(((0.08, 0.02, 0.51, 0.2), (0.05, -0.22, 0.62, 0.24), (0.08, -0.48, 0.55, 0.24))):
					on_head(f"ruff{s}{i}", cone((sx * 0.34, y + 0.08, z + 0.05), (sx * w, y - 0.1, z - 0.11), r, 0.1), 0.17, "ruff")
			c = np.array((sx * EAR[0], *EAR[1:]))
			turn = rot_z(-sx * 24) @ rot_y(sx * 28)
			E = self.EAR_S
			hollow = c + np.array((sx * 0.022, 0.09, 0.022)) * E
			ear = (lambda n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(EAR[2] - 0.09, EAR[2], P[:, 2])))("Ear" + s)
			on_head("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, (0.13 * E, 0.085, 0.135 * E), t), -sd_ellipsoid(P, h, (0.088 * E, 0.08 * E, 0.093 * E), t)))(tuple(c), tuple(hollow), turn), 0.07, "ear", ear)
		on_head("nose", ell((0, 0.92, self.MZ), (0.125, 0.055, 0.07), rot_x(-10)), 0.04, "nose")
		on_head("chin", ell((0, 0.71, self.LZ - 0.35), (0.18 * W, 0.13, 0.13)) if tiger else ell((0, 0.75, self.LZ - 0.265), (0.15, 0.125, 0.105)), 0.09, "muzzle")
		return out

	# Modelling on the head, over the parts: soft bumps (+) and hollows (-) as (middle, reach, height), in head units, for x > 0.
	RELIEF: tuple = ()
	HINGE = np.array((0, 0.33, -0.21 + MZ))  # of the jaw, head units; the mouth is cut back to here

	EAR_S = 1.0  # size of the ears
	EYE_AT, EYE_SLANT = (0.18, 0.2, 0.13), 15
	MZ, LZ = MZ, MZ  # where this cat's nose and its mouth hang
	LIPS = (0.17, -0.02)  # how far out the upper lip keeps sinking, and how the line of the mouth ends at its corners

	def canines(self):
		return tuple(((*a[:2], a[2] + self.LZ - MZ), (*b[:2], b[2] + self.LZ - MZ), r) for a, b, r in CANINES)

	def lips_z(self, q):
		"""Height of the closed lips (head units): the upper lip hangs lower at the sides, up to the corners of the mouth."""
		return self.LZ - 0.2 - 0.3 * np.clip(np.abs(q[:, 0]) - 0.03, 0, self.LIPS[0]) + self.LIPS[1] * smoothstep(0.75, 0.4, q[:, 1])

	def relief(self, P):
		"""How far RELIEF raises the skin at each point."""
		out = np.zeros(len(P))
		H = mirror(self.to_head(P / self.K))
		m = np.nonzero(_len(H - (0, 0.4, -0.1)) < 1.25)[0]
		for c, r, h in self.RELIEF:
			out[m] += h * np.exp(-1.5 * np.sum(((H[m] - c) / r) ** 2, 1))
		return out * self.HEAD_S * self.K

	def form(self, P):
		"""Distance to the body with its mouth shut."""
		return Z.Animal.sdf(self, P) - (self.relief(P) if self.RELIEF else 0)

	# The mouth. Everything is drawn with the lips closed; sdf() drops the lower jaw by GAPE, so that the mesh gets
	# real lips and an inside, and skin() folds it shut again.
	def swing(self, P, deg):
		h = self.from_head(self.HINGE) * self.K
		return (P - h) @ rot_x(deg).T + h

	def halves(self, P, canines=False):
		"""Distances to the head above the lips and to the lowered jaw."""
		k = self.K * self.HEAD_S
		q = self.to_head(P / self.K)
		up = np.maximum(self.form(P), (self.lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = self.to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		own = own - self.relief(C)
		t = smoothstep(self.HINGE[1] + 0.02, self.HINGE[1] + 0.16, c[:, 1])
		low = np.maximum(self.form(C) * (1 - t) + own * t, (c[:, 2] - self.lips_z(c)) * k)
		up = np.maximum(up, -k * sd_ellipsoid(q, (0, 0.63, self.LZ - 0.205), (0.14, 0.18, 0.055)))  # a hollow palate
		if canines:
			up, low = (np.minimum(d, k * sd_roundcone(mirror(p), a, b, r, 0.006)) for d, p, (a, b, r) in zip((up, low), (q, c), self.canines()))
		return up, low

	def near_mouth(self, P, back):
		h = self.from_head(self.HINGE) * self.K
		return (P[:, 1] > h[1] - back) & (_len(P - h) < 1.4 * self.K)

	def sdf(self, P):
		out = self.form(P)
		m = self.near_mouth(P, 0)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - self.from_head(self.HINGE)[1] * self.K))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		h = self.from_head(self.HINGE) * self.K
		m, w = self.near_mouth(P, 0.12), np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m], canines=True)
			w[m] = smoothstep(-0.015, 0.015, up - low) * smoothstep(h[1] - 0.12, h[1] + 0.16, P[m][:, 1])
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	def build_mesh(self):
		"""The usual mesh, plus the four canines: too fine for the field, so they are small cones set into the gums."""
		ob = super().build_mesh()
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		n0 = len(V)
		for up, (a, b, r) in zip((True, False), self.canines()):
			for sx in (-1, 1):
				a1, b1 = np.array(a) * (sx, 1, 1), np.array(b) * (sx, 1, 1)
				d = unit(b1 - a1)
				e = unit(np.cross(d, (0, 1, 0)))
				g = np.cross(d, e)
				ring = lambda c, q: [c + q * (math.cos(TAU * i / 6) * e + math.sin(TAU * i / 6) * g) for i in range(6)]
				pts = np.array([self.from_head(p) for p in ring(a1, r) + ring((a1 + b1) / 2, r * 0.72) + [b1]]) * self.K
				n = len(V)
				V += [tuple(p) for p in (pts if up else self.swing(pts, -GAPE))]
				for i in range(6):
					j = (i + 1) % 6
					F += [(n + i, n + j, n + 6 + j, n + 6 + i), (n + 6 + i, n + 6 + j, n + 12)]
				F.append(tuple(n + i for i in reversed(range(6))))
		self.kind = np.concatenate([self.kind, np.full(len(V) - n0, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def regions(self, P):
		return super().regions(self.closed(P))

	def skin(self, ob, arm):
		at = np.array([v.co[:] for v in ob.data.vertices])
		P = self.root_at  # a tuft moves with the skin it is rooted in
		w = np.where(self.kind == Z.BODY, self.jaw_w(P), 0)
		fold = lambda P: P + w[:, None] * (self.swing(P, GAPE + 1.5) - P)
		ob.data.vertices.foreach_set("co", fold(P).astype(np.float32).ravel())
		super().skin(ob, arm)
		ob.data.vertices.foreach_set("co", fold(at).astype(np.float32).ravel())
		ob.data.update()
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(w > 0.02)[0]:  # the parts give the jaw to the head: share it out
			v = ob.data.vertices[int(i)]
			g = next((g.weight for g in v.groups if g.group == head.index), 0)
			if g > 0:
				jaw.add([int(i)], g * float(w[i]), "REPLACE")
				head.add([int(i)], g * float(1 - w[i]), "REPLACE")

	def uv_scale(self, c):
		return 2.1 if self.to_head(c / self.K)[1] > 0.1 else 1.0

	# -- coat --
	COATS: dict[str, dict] = {}

	def rosettes(self, P, region):
		"""How dark each point is from spots (0..1) and how much of the richer rosette centre shows."""
		cache = self.__dict__.setdefault("_marks", {})
		if len(P) in cache:
			return cache[len(P)]
		rng = random.Random(8)
		order = list(range(len(P)))
		rng.shuffle(order)
		x, y, z = P.T
		head = np.isin(region, ["head", "muzzle", "nose", "ear"]) | (y > 2.15)
		legs = np.isin(region, ["leg", "paw"]) & (z < 1.7 + 0.3 * (Z.noise3(P * 2) - 0.5)) | (z < 1.15)
		sizes = np.where(head, 0.075 + 0.045 * Z.noise3(P * 3), np.where(legs, 0.16, np.where(region == "tail", 0.2, np.where(y > 1.5, 0.24, 0.34))))
		drawn = np.isin(region, ["head", "muzzle", "nose"]) & (self.to_head(P)[:, 1] > 0.0)  # the face has its own markings (FACE)
		C, G, m = np.zeros((4000, 3)), np.zeros(4000), 0
		for i in order[:14000]:
			p, g = P[i], sizes[i]
			if m == 4000 or drawn[i] or region[i] == "ear" or (m and (_len(C[:m] - p) < np.maximum(G[:m], g) * 0.88).any()):
				continue
			C[m], G[m] = p, g
			m += 1
		C, G = C[:m], G[:m]
		warp = np.stack([Z.noise3(P * 7 + o) for o in (0, 17, 41)], 1) - 0.5  # so that no two match
		Q = P + warp * np.where(sizes > 0.23, 0.1, 0.05)[:, None]
		gaps = Z.noise3(P * 9 + 5)
		inner, dark = np.zeros(len(P)), np.zeros(len(P))
		for a in range(0, len(P), 8000):
			q = Q[a:a + 8000]
			D = np.linalg.norm(q[:, None] - C[None], axis=2)
			j = np.argmin(D / G, 1)
			d, g = D[np.arange(len(q)), j] / G[j], G[j]
			big = g > 0.23
			ring = smoothstep(0.13, 0.08, np.abs(d - 0.36)) * smoothstep(0.36, 0.44, gaps[a:a + 8000])
			centre = smoothstep(0.1, 0.06, _len(q - C[j] - np.array([0, 0.03, 0.02])) / g) * (j % 3 != 0)
			dark[a:a + 8000] = np.where(big, np.maximum(ring, centre), smoothstep(0.36, 0.28, d))
			inner[a:a + 8000] = big * smoothstep(0.42, 0.34, d)
		H = mirror(self.to_head(P + 0.6 * warp * 0.05))
		face = np.nonzero(drawn | np.isin(region, ["head", "muzzle"]) & (H[:, 1] > -0.1))[0]
		dark[face] = np.maximum(dark[face], smoothstep(-0.006, 0.006, stroke_field(H[face], [self.on_skin(p, w) for p, w in self.FACE])))
		cache[len(P)] = dark, inner
		return dark, inner

	def body_strokes(self):
		"""The stripes of a flank as brush strokes in (y, z): long ones from the back, short ones from the belly, some in pairs."""
		rng = random.Random(31)
		out = []

		def stroke(pts, w):
			t = np.linspace(0, len(pts) - 1, 9)
			p = np.array([[spline(v, [(i, q[a]) for i, q in enumerate(pts)]) for a in (0, 1)] for v in t])
			p += np.array([[rng.uniform(-0.012, 0.012), 0] for _ in t])
			u = t / t[-1]
			out.append((p, w * (0.5 + 0.5 * np.sin(math.pi * np.clip(u * 1.25, 0, 1))) * np.clip((1 - u) * 3.2, 0.02, 1)))
		y = -1.92
		n = 0
		while y < 1.95:
			fore = smoothstep(0.75, 1.3, y)  # few and thin on the shoulder, dense on the haunch
			low = rng.uniform(1.6, 1.95) if n % 3 else rng.uniform(1.35, 1.55)
			low += 0.25 * float(fore)
			lean = -0.22 * smoothstep(-0.6, -1.6, y) + 0.1 * smoothstep(0.6, 1.6, y) + rng.uniform(-0.05, 0.05)
			w = rng.uniform(0.042, 0.062) * (1 - 0.3 * float(fore))
			bow = rng.uniform(-0.05, 0.05)
			stroke([(y, 3.0), (y + 0.3 * lean + bow, 2.65), (y + 0.65 * lean + bow, (2.65 + low) / 2), (y + lean, low)], w)
			if rng.random() < 0.55 and fore < 0.5:  # its twin, joined at the top or the bottom
				g = rng.uniform(0.1, 0.13)
				if rng.random() < 0.5:
					stroke([(y + 0.02, 2.75), (y + 0.3 * lean + g, 2.5), (y + 0.7 * lean + g, 2.2), (y + lean + 0.03, low + 0.12)], w * 0.7)
				else:
					stroke([(y + g + 0.03, 2.95), (y + 0.4 * lean + g + bow, 2.6), (y + 0.8 * lean + 0.02, 2.22)], w * 0.75)
				y += 0.06
			if n % 2 == 0 and -1.1 < y < 1.0:  # from the belly up
				b = y + 0.13
				stroke([(b, 1.15), (b + 0.03, 1.5), (b - 0.02 + bow, rng.uniform(1.85, 2.05))], w * 0.8)
			y += rng.uniform(0.2, 0.27) * (1 + 0.45 * float(fore))
			n += 1
		# Bands round the hind leg, sweeping down and back; a few short ones on the foreleg.
		for z0, z1, a, b, w in ((2.0, 1.78, -0.92, -1.95, 0.05), (1.78, 1.55, -0.88, -1.8, 0.052), (1.56, 1.32, -0.9, -1.75, 0.045), (1.36, 1.16, -1.15, -1.9, 0.04),
				(1.14, 0.98, -1.5, -2.02, 0.036), (0.78, 0.72, -1.66, -1.95, 0.034), (0.56, 0.52, -1.58, -1.86, 0.03)):
			stroke([(a, z0), ((a + b) / 2, z0 * 0.4 + z1 * 0.6 - 0.02), (b, z1)][::rng.choice((1, -1))], w)
		for z0, a, b in ((1.62, 1.52, 1.1), (1.34, 1.02, 1.36), (1.06, 1.06, 1.34), (0.8, 1.1, 1.36)):
			stroke([(a, z0), ((a + b) / 2, z0 + 0.03), (b, z0 - 0.03)], 0.03)
		return out

	FACE = [  # brush strokes on the head, (|x|, y, z) near the skin, and half widths
		(((0.0, 0.64, 0.24), (0.0, 0.58, 0.36), (0.0, 0.46, 0.46)), (0.008, 0.02, 0.008)),
		(((0.05, 0.62, 0.26), (0.1, 0.55, 0.37), (0.06, 0.4, 0.46), (0.08, 0.22, 0.49)), (0.008, 0.024, 0.024, 0.008)),
		(((0.12, 0.62, 0.22), (0.17, 0.54, 0.33), (0.17, 0.4, 0.43), (0.2, 0.22, 0.47)), (0.008, 0.026, 0.026, 0.008)),
		(((0.2, 0.58, 0.24), (0.26, 0.48, 0.32), (0.28, 0.34, 0.4)), (0.008, 0.026, 0.008)),
		(((0.31, 0.5, 0.21), (0.36, 0.4, 0.27), (0.38, 0.27, 0.31)), (0.008, 0.024, 0.008)),
		(((0.38, 0.42, 0.1), (0.46, 0.32, 0.08), (0.53, 0.16, 0.0), (0.6, 0.04, -0.16)), (0.008, 0.028, 0.032, 0.01)),
		(((0.4, 0.44, -0.08), (0.48, 0.34, -0.15), (0.54, 0.22, -0.28), (0.52, 0.12, -0.46)), (0.008, 0.028, 0.032, 0.01)),
		(((0.43, 0.42, -0.26), (0.49, 0.32, -0.37), (0.45, 0.24, -0.51)), (0.008, 0.024, 0.008)),
		(((0.42, 0.06, 0.26), (0.54, 0.02, 0.09), (0.63, -0.06, -0.1)), (0.01, 0.036, 0.01)),
		(((0.4, 0.08, -0.6), (0.52, 0.04, -0.48), (0.6, -0.02, -0.32)), (0.01, 0.03, 0.01)),
	]

	def on_skin(self, pts, wid):
		"""A stroke given roughly, as one that lies on the skin of the head."""
		t = np.linspace(0, len(pts) - 1, 4 * len(pts))
		p = np.array([[spline(v, [(i, q[a]) for i, q in enumerate(pts)]) for a in range(3)] for v in t])
		w = np.array([spline(v, list(enumerate(wid))) for v in t])
		k = self.K * self.HEAD_S
		f = lambda q: self.form(self.from_head(q) * self.K) / k
		for _ in range(8):
			g = np.stack([f(p + e) - f(p - e) for e in np.eye(3) * 0.01], 1)
			p = p - f(p)[:, None] * g / np.maximum(_len(g), 1e-6)[:, None]
		return p, w

	def stripes(self, P, region):
		cache = self.__dict__.setdefault("_marks", {})
		if len(P) in cache:
			return cache[len(P)]
		wob = np.stack([Z.noise3(P * 5 + o) - 0.5 for o in (3, 23)], 1)
		# Both flanks start from the same places along the spine and drift apart on the way down.
		drift = 0.5 * (Z.noise3(P * 0.9 + 60) - 0.5) + 0.16 * (Z.noise3(P * 2.3 + 80) - 0.5)
		Q = P[:, 1:] + 0.06 * wob + np.stack([drift * smoothstep(0.05, 0.45, np.abs(P[:, 0])) * smoothstep(1.4, 1.9, P[:, 2]), np.zeros(len(P))], 1)
		d = stroke_field(Q, self.body_strokes())
		H = mirror(self.to_head(P))
		H[:, 1:] += 0.03 * wob
		hd = np.isin(region, ["head", "ruff"])
		d = np.where(hd | (H[:, 1] > 0.05), stroke_field(H, [self.on_skin(p, w) for p, w in self.FACE]), d)
		pts, rad, S = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		ring = 0.045 - np.abs(((S[seg] * 8.4) % 1.0) - 0.5) * 0.16
		d = np.where(region == "tail", np.where(S[seg] < 0.08, d, ring), d)
		dark = smoothstep(-0.008, 0.008, d) * ~np.isin(region, ["muzzle", "nose", "ear"])
		dark *= 1 - (region == "paw")
		cache[len(P)] = dark
		return dark

	def flow(self, q, region):
		"""Which way the hair lies (design units, mouth shut): from the nose over the head, back along the body, down the legs, along the tail."""
		x, y, z = q.T
		out = np.stack([0.12 * np.sign(x), np.full(len(q), -1.0), -0.3 - 0.35 * smoothstep(2.6, 1.7, z)], 1)
		out[np.isin(region, ["leg", "paw"])] = (0, -0.25, -1)
		t = region == "tail"
		if t.any():
			pts, rad, _ = self.tail()
			d = np.diff(np.asarray(pts, float), axis=0)
			out[t] = d[np.minimum(sd_polyline(q[t], pts, rad)[1], len(d) - 1)]
		face = np.isin(region, ["head", "muzzle", "nose", "ruff", "ear"])
		H = self.to_head(q)
		out[face] = (H - np.array([0, 0.92, self.MZ + 0.04]))[face]
		ruff = region == "ruff"
		out[ruff] = np.stack([0.55 * np.sign(x), np.full(len(q), -0.75), -0.25 - 0.9 * smoothstep(0.1, -0.35, H[:, 2])], 1)[ruff]
		return unit(out) if out.ndim == 1 else out / np.maximum(_len(out), 1e-6)[:, None]

	def coat_detail(self, P, N, region):
		"""Hairs (0 dark root to 1 light tip), locks of hair, crease shading, and how far along the hair a marking's
		edge is pushed at each point, so that it ends in hairs. The same for every colour."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = self.closed(P) / self.K
			D = self.flow(q, region)
			T = S.along(D, N)
			bend = S.noise(q, 2.2, 5)[:, None] - 0.5  # locks don't all lie the same way
			T = S.along(T + 0.6 * bend * np.cross(N, T), N)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			hairs = np.where(face, S.strands(q, T, 95, 0.09, 1), S.strands(q, T, 62, 0.17, 1))
			locks = np.where(face, S.strands(q, T, 40, 0.15, 3), S.strands(q, T, 21, 0.32, 3))
			rag = np.where(face, 0.03, 0.055) * (S.strands(q, T, 38, 0.1, 8) - 0.5)
			cache[len(P)] = hairs, locks, self.occlusion(P, N), T * rag[:, None]
		return cache[len(P)]

	def paint(self, P, N, region, variant):
		hairs, locks, crease, rag = self.coat_detail(P, N, region)
		opened = self.to_head(P / self.K)
		jaw = self.jaw_w(P)
		P = (P + jaw[:, None] * (self.swing(P, GAPE) - P)) / self.K  # painted with the mouth shut
		C = self.COATS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear", "ruff"])
		H = mirror(self.to_head(P))
		R = P + rag  # where the markings are looked up
		HR = mirror(self.to_head(R))
		soft = lambda c, r, e=0.3, H=H: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.7 * smoothstep(2.0, 2.75, z) * smoothstep(0.0, 0.8, nz) * smoothstep(2.6, 1.9, y))
		# Pale belly, throat, inner legs, muzzle, cheeks and brows.
		z, y = R[:, 2], R[:, 1]
		pale = 0.95 * smoothstep(1.85, 1.4, z) * smoothstep(0.3, -0.45, nz) * ~is_leg * ~head
		pale = np.maximum(pale, 0.85 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, smoothstep(2.4, 2.1, z) * smoothstep(1.55, 1.95, y) * smoothstep(0.45, 0.2, ax) * ~is_leg)
		if self.TIGER:
			pale = np.maximum(pale, 0.7 * (region == "tail") * smoothstep(-2.3, -2.9, y))
		h = head | (H[:, 1] > 0.35)
		dz = self.EYE_AT[2] - 0.13  # what is painted round the eyes goes with them
		muzzle = np.maximum(soft((0.15, 0.77, self.LZ - 0.15), (0.235, 0.23, 0.175), 0.18), smoothstep(self.LZ - 0.22, self.LZ - 0.3, H[:, 2]) * smoothstep(0.0, 0.25, H[:, 1])) * h
		if not self.TIGER:  # white along the lips only, and the chin
			muzzle = np.maximum(soft((0.15, 0.77, self.LZ - 0.18), (0.235, 0.24, 0.13), 0.35), smoothstep(self.LZ - 0.22, self.LZ - 0.3, H[:, 2]) * smoothstep(0.0, 0.25, H[:, 1])) * h
		pale = np.maximum(pale, muzzle)
		pale = np.maximum(pale, (0.95 if self.TIGER else 0.3) * soft((0.225, 0.52, 0.26 + dz), (0.14, 0.2, 0.08), 0.4, HR) * h)
		if self.TIGER:
			pale = np.maximum(pale, soft((0.48, 0.24, -0.24), (0.2, 0.3, 0.3), 0.4, HR) * h)
			pale = np.maximum(pale, 0.7 * soft((0.27, 0.58, 0.0), (0.12, 0.16, 0.055), 0.7) * h)
			dark = self.stripes(R, region)
		else:
			dark, inner = self.rosettes(R, region)
			pale = np.maximum(pale, 0.85 * soft((0.4, 0.32, -0.4), (0.22, 0.36, 0.2), 0.6, HR) * h)  # lower cheeks
			pale = np.maximum(pale, 0.7 * soft((0.27, 0.6, 0.0 + dz), (0.12, 0.14, 0.04), 0.7) * h)  # under the eyes
			dark *= 1 - soft(self.to_head(self.eyes["R"]["c"] / self.K), (0.17, 0.2, 0.17), 0.1)  # nothing near the eye that could hide the lid
			col = mix(col, C["rosette"], inner * (1 - pale))
		col = mix(col, C["pale"], pale)
		x, y, z = P.T
		col = mix(col, C["mark"], dark * C.get("marks", 1.0))
		pts, rad, S = self.tail()
		tip = (region == "tail") * smoothstep(0.9, 0.93, S[sd_polyline(P, pts, rad)[1]])
		col = mix(col, C["mark"], tip * C.get("marks", 1.0))
		# Ears: dark backs with a pale spot, soft inside.
		e = np.array(EAR)
		ear = (region == "ear") | (region == "head") & (soft(e + np.array((0.022, 0.09, 0.022)) * self.EAR_S, np.array((0.092, 0.085, 0.097)) * self.EAR_S, 0.02) > 0.5)  # and what shows of the head at the bottom of it
		inside = 0.9 * soft(e + (0.02, 0.08, -0.01), np.array((0.115, 0.1, 0.13)) * self.EAR_S, 0.12) * smoothstep(-0.1, 0.3, N[:, 1])
		ec = mix(mix(np.tile(C["ear"], (len(P), 1)), C["pale"], (0.6 if self.TIGER else 0.25) * soft(e + (0.01, -0.09, 0.0), (0.05, 0.08, 0.05), 0.5)), C["inner"], inside)
		col = np.where(ear[:, None], ec, col)
		# Nose, the split under it, the lips and whisker dots.
		nose = np.maximum(soft((0, 0.95, self.MZ + 0.01), (0.13, 0.09, 0.062), 0.1), soft((0, 0.95, self.MZ - 0.035), (0.065, 0.09, 0.055), 0.15)) * np.isin(region, ["nose", "muzzle", "head"])
		if not self.TIGER:  # wide at the top, drawn in to the split of the lip
			wide = np.interp(H[:, 2] - self.MZ, (-0.115, -0.08, -0.04, 0.0, 0.04, 0.07), (0.01, 0.028, 0.06, 0.092, 0.11, 0.114))
			nose = smoothstep(0.008, -0.008, H[:, 0] - wide) * smoothstep(0.05, 0.04, H[:, 2] - self.MZ - 0.2 * H[:, 0]) * (H[:, 2] > self.MZ - 0.12) * smoothstep(0.86, 0.89, H[:, 1]) * np.isin(region, ["nose", "muzzle", "head"])
		col = mix(col, C["nose"], nose)
		if self.TIGER:
			col = mix(col, C["nose"] * 0.25, soft((0.07, 0.975, self.MZ - 0.02), (0.032, 0.06, 0.022)) * nose)
		else:  # the nostrils: slits that curl up and out beyond the leather, whose rim is dark
			slit = stroke_field(H, [self.on_skin(((0.052, 0.98, self.MZ - 0.012), (0.082, 0.97, self.MZ - 0.006), (0.118, 0.945, self.MZ + 0.012), (0.15, 0.88, self.MZ + 0.045)), (0.01, 0.017, 0.018, 0.006))])
			edge = nose * smoothstep(0.02, 0.0, wide - H[:, 0])
			col = mix(col, C["mouth"] * 0.55, np.maximum(0.95 * smoothstep(-0.004, 0.006, slit) * h, 0.55 * edge))
			col = mix(col, C["pale"], 0.55 * soft((0, 0.92, self.MZ + 0.075), (0.11, 0.12, 0.03), 0.6) * (1 - nose) * h)
		line = smoothstep(0.016, 0.006, H[:, 0]) * smoothstep(0.8, 0.85, H[:, 1]) * smoothstep(self.MZ - 0.05, self.MZ - (0.0501 if self.TIGER else 0.09), H[:, 2]) * (H[:, 2] > self.LZ - 0.215)
		lip = smoothstep(0.024, 0.01, np.abs(H[:, 2] - self.lips_z(H))) * smoothstep(0.42, 0.56, H[:, 1]) * smoothstep(0.38, 0.28, np.abs(H[:, 0]))
		col = mix(col, C["mouth"], 0.9 * np.maximum(line, lip) * h)
		for dy, dz in ((0.0, 0.03), (-0.075, 0.04), (-0.15, 0.04), (0.0, -0.035), (-0.075, -0.03), (-0.15, -0.025)):
			p = self.to_head(self.march(self.from_head(np.array([0.1, 0.79 + dy, self.LZ - 0.12 + dz])) * self.K, (1, 0.35, 0)) / self.K)
			col = mix(col, C["mouth"], 0.7 * soft(p, (0.04, 0.014, 0.014)) * h)
		# Black round the eye, down along the nose and back from the outer corner.
		c = self.to_head(self.eyes["R"]["c"] / self.K)
		if self.TIGER:
			col = mix(col, C["liner"], 0.95 * soft(c, (0.1, 0.13, 0.094), 0.06) * h * ~self.on_lid)
		else:  # a thin black rim, drawn out at both corners, inside a ring of pale fur that is widest below the eye
			e = self.eyes["R"]
			q = (mirror(P) - e["c"] / self.K) / (e["r"] / self.K)
			a, b = q @ e["s"], q @ e["u"]
			near = h * (_len(q) < 3.2) * (q @ e["f"] > -0.6)
			oval = lambda w, up, low, edge: smoothstep(1 + edge, 1 - edge, np.sqrt((a / w) ** 2 + (b / np.where(b > 0, up, low)) ** 2))
			col = mix(col, C["pale"], np.where(b > 0, 0.45, 0.8) * oval(1.75, 1.35, 1.6, 0.25) * near)
			col = mix(col, C["liner"], 0.95 * oval(1.2, 0.76, 0.86, 0.07) * near * ~self.on_lid)
		for a, b, w in (((-0.06, 0.06, -0.04), (-0.085, 0.17, -0.12) if self.TIGER else (-0.075, 0.2, -0.16), 0.016 if self.TIGER else 0.006), ((0.06, 0.04, 0.025), (0.17, -0.02, 0.075) if self.TIGER else (0.1, 0.01, 0.035), 0.022 if self.TIGER else 0.01)):
			d = stroke_field(H, [self.on_skin([c + a, c + (np.array(a) + b) / 2, c + b], (w + 0.02, w + 0.01, min(w, 0.014)))])
			col = mix(col, C["liner"], 0.9 * smoothstep(-0.01, 0.012, d) * h)
		col = np.where(np.reshape(self.on_lid, (-1, 1)), C.get("lid", mix(C["coat"], C["pale"], 0.35) * 1.06), col)  # light lids, so that a squint shows
		# The inside of the mouth: what faces the gap between the open jaws.
		gap = np.where(jaw > 0.5, self.lips_z(H) - H[:, 2] < 0.012, H[:, 2] - self.lips_z(H) < 0.012) & (H[:, 1] > self.HINGE[1] + 0.08) & (np.abs(nz) > 0.35) & (H[:, 1] < 0.86)
		hollow = _len((mirror(opened) - np.array((0, 0.63, self.LZ - 0.205))) / np.array((0.16, 0.21, 0.075))) < 1
		col = np.where((gap | (hollow & (jaw < 0.5)))[:, None], rgb(150, 66, 70) * (0.75 + 0.35 * smoothstep(0.42, 0.8, H[:, 1]))[:, None], col)
		tooth = np.zeros(len(P), bool)
		for up, (a, b, r) in zip((True, False), self.canines()):
			tooth |= (sd_roundcone(H, a, b, r, 0.006) < 0.004) & ((jaw < 0.5) == up) & (H[:, 1] > 0.75)
		inside_lips = tooth & (np.abs(H[:, 0] - 0.1) < 0.05) & gap | tooth & (sd_roundcone(H, *self.canines()[0][:2], self.canines()[0][2] * 0.95, 0.004) < 0.004) & (H[:, 2] < self.lips_z(H))
		col = np.where(inside_lips[:, None], rgb(250, 244, 226), col)
		# Toes.
		paw = (region == "paw") * smoothstep(0.42, 0.18, z)
		col = mix(col, C["paw"], 0.7 * paw)
		for L, w in ((self.FORE, 0.108), (self.HIND, 0.094)):
			for i in (-1, 0, 1):
				cut = smoothstep(0.016, 0.005, np.abs(ax - L["x"] - i * w * self.PAW)) * smoothstep(L["ground"] + 0.18, L["ground"] + 0.24, y) * smoothstep(L["ground"] + 0.5, L["ground"] + 0.45, y)
				col = mix(col, col * 0.5, cut * (region == "paw") * (z < 0.22))
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		# The coat itself: every lock runs from a dark root to a light tip, with finer hairs over it.
		hairy = (1 - nose) * np.where(np.reshape(self.on_lid, (-1, 1)).any(1) if np.ndim(self.on_lid) else False, 0, 1) * (1 - 0.6 * (region == "paw")) * (1 - 0.5 * ear)
		col = col * (1 - 0.3 * hairy * (1 - locks) ** 1.5)[:, None]
		if self.RELIEF:  # light catches what stands out, and the hollows are in shadow
			light = light * (1 + 0.22 * np.clip(self.relief(P * self.K) / (0.07 * self.HEAD_S * self.K), -1.3, 0.8))
		shade = 0.62 * (locks - 0.55) * 0.5 + 0.38 * (hairs - 0.5)
		return col * (light * (1 + 0.62 * shade * hairy) * (1 - (0.42 - 0.27 * ear) * crease))[:, None]

	# -- tufts --
	def tuft_sites(self, P, N):
		"""Where locks of hair stand off the body, how long they are and how they lie. Short and close on the back and flanks,
		longer where a big cat is shaggy: the ruff, throat, chest, belly, elbows, backs of the legs and the tail."""
		q = self.closed(P) / self.K
		region = self.regions(P)
		x, y, z = q.T
		H = self.to_head(q)
		on = lambda *r: np.isin(region, r)
		low = smoothstep(2.0, 1.6, z) * on("torso")  # belly and chest
		throat = smoothstep(1.4, 1.75, y) * smoothstep(2.55, 2.2, z) * on("torso")
		nape = smoothstep(1.2, 1.7, y) * smoothstep(2.6, 2.8, z) * on("torso")
		rear = on("leg") * smoothstep(0.2, 0.7, -N[:, 1]) * smoothstep(0.6, 1.0, z)
		length = 0.15 + 0.07 * low + 0.07 * throat + 0.05 * nape + 0.05 * rear
		length = np.where(on("ruff"), 0.24 if self.TIGER else 0.15, length)
		length = np.where(on("tail"), 0.15, length)
		chance = np.select([on("torso"), on("ruff"), on("tail"), on("leg")], [0.3, 1.0, 0.75, 0.22], 0.0)
		chance = np.maximum(chance, np.maximum(np.maximum(0.8 * low, throat), np.maximum(0.7 * nape, 0.9 * rear)))
		chance *= np.where(on("leg"), smoothstep(0.5, 0.95, z), 1)
		cheek = on("head") & (H[:, 1] < 0.3) & (H[:, 2] < 0.42)  # the back of the cheeks and the head
		length = np.where(cheek, np.where(H[:, 2] < 0.2, 0.2, 0.15) * (1 if self.TIGER else 0.7), length)
		chance = np.where(cheek, 0.9, chance)
		chance = np.where((H[:, 1] > np.where((H[:, 0] ** 2 > 0.14) & self.TIGER, 0.47, 0.32)) & on("head", "ruff", "muzzle", "nose") | (self.jaw_w(P) > 0), 0, chance)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		chance = np.where(bald < 0.1 * self.K, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 2.8 * e["r"], 0, chance)
		return chance, length * self.K, self.flow(q, region)

	def make_material(self, path):
		"""The tufts grow once the texture is painted: they take their colour from it."""
		me, self.root_at = grow(self.ob.data, self.kind == Z.BODY, self.TUFTS, self.tuft_sites, width=0.27, lift=0.22, gap=0.36, stray=0.12, soft=0.8, blade=True)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return super().make_material(path)

	on_lid = False

	def paint_all(self, raster, variant):
		kind = raster[3][raster[2]]
		self.on_lid = kind[kind != Z.EYE] != Z.BODY  # the lids keep the colour of the coat
		return super().paint_all(raster, variant)

	def eye_look(self, variant):
		"""A big cat's round iris with white showing on both sides of it, also between the lids of the hardest squint."""
		if not self.TIGER:  # a jaguar's iris fills the eye
			return dict(iris=self.COATS[variant]["iris"], pupil=15, ring=60, ball=rgb(70, 52, 40), lid=0.95)
		return dict(iris=self.COATS[variant]["iris"], pupil=16, ring=33, ball=rgb(250, 247, 240), lid=0.95)

	# -- posing --
	def trunk(self, b, pelvis=0.0, waist=0.0, chest=0.0, head=0.0, neck=None, head_z=None, at=(0.0, 0.0), yaw=(0, 0, 0, 0, 0), roll=(0, 0, 0, 0, 0), x=0.0):
		"""Sets the trunk from the pitch of each part in the world (degrees, + front up). `at` moves the middle of the
		back, (y, z). The neck takes its own pitch, or whatever puts the head joint at the height head_z.
		yaw and roll are per joint: hips, spine, chest, neck, head."""
		H, W, R, N, S = (Vector(p) for p in (self.HIPS, self.WAIST, self.RIBS, self.NAPE, self.HEAD))
		turn = lambda v, deg: Z.rot2(v, math.radians(deg))
		mid = (W + R) / 2
		hips = mid + Vector(at) - turn(mid - W, waist) - turn(W - H, pelvis)
		if neck is None:
			base = hips + turn(W - H, pelvis) + turn(R - W, waist) + turn(N - R, chest)
			v = S - N
			neck = math.degrees(math.asin(max(-0.98, min(0.98, (S.y + head_z - base.y) / v.length))) - math.atan2(v.y, v.x))
		last = 0.0
		for i, (n, a) in enumerate((("Hips", pelvis), ("Spine", waist), ("Chest", chest), ("Neck", neck), ("Head", head))):
			move = Vector((x, hips.x - H.x, hips.y - H.y)) * self.K if n == "Hips" else None
			b[n] = (Rz(yaw[i]) @ Ry(roll[i]) @ Rx(a - last), move)
			last = a

	def soft_reach(self, v, l1, l2):
		"""v shortened so that the joint between the two bones never snaps straight."""
		full, d = l1 + l2, v.length
		knee, room = full * 0.955, full * 0.04
		return v if d <= knee else v * ((knee + room * (1 - math.exp(-(d - knee) / room))) / d)

	def set_bone(self, basis, P, name, R):
		"""Turns a bone to R times its rest direction in the world."""
		M = self.rig.frame0(P, name)
		basis[name] = (M.to_3x3().inverted() @ R @ self.rig.rest[name].to_3x3()).to_4x4()
		P[name] = M @ basis[name]

	def point_bone(self, basis, P, name, to):
		M = self.rig.frame0(P, name)
		r3 = M.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((to - M.translation).normalized())
		basis[name] = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		P[name] = M @ basis[name]

	def solve(self, basis, P, key, foot):
		"""Poses one leg. foot: at = the pad's place (armature space, studs), pitch = of the paw (degrees, + toe up),
		shank = lean of the hind foot from its rest (+ hock back and down), slide = the blade up (units)."""
		rig, front = self.rig, key[0] == "F"
		n, L = "Leg" + key, self.FORE if key[0] == "F" else self.HIND
		k, a = self.K, foot["pitch"]
		x = L["x"] * (-1 if key[1] == "L" else 1)
		end = Vector((x, *L["wrist" if front else "ball"])) * k - Vector((x, L["ground"], 0)) * k
		edge = Vector((0, (HEEL if a > 0 else TOE) * k, 0))
		paw = Rx(a)
		ankle = foot["at"] + edge + paw @ (end - edge)
		if front:
			# The blade turns with the leg and rides up when the leg carries the weight.
			M = rig.frame0(P, n + "_Shoulder")
			D = M.to_3x3() @ rig.rest[n + "_Shoulder"].to_3x3().inverted()
			away = D.inverted() @ (ankle - M.translation)
			ahead = away.y / k - (self.FORE["wrist"][0] - self.FORE["blade"][0])
			swing = 26 * math.tanh(0.6 * ahead)
			B = rig.basis(n + "_Shoulder", Rx(swing), Vector((0, 0.05 * ahead, foot["slide"])) * k)
			basis[n + "_Shoulder"], P[n + "_Shoulder"] = B, M @ B
			goal, pole = ankle, Vector((0, -1, -0.15))
		else:
			rest = Vector((0, self.HIND["hock"][0] - self.HIND["ball"][0], self.HIND["hock"][1] - self.HIND["ball"][1])) * k
			goal, pole = ankle + Rx(foot["shank"]) @ rest, Vector((0, 1, 0.35))
		up, lo = n + "_Upper", n + "_Lower"
		S = rig.frame0(P, up).translation.copy()
		l1, l2 = rig.length[up], rig.length[lo]
		v = self.soft_reach(goal - S, l1, l2)
		self.miss = max(self.miss, (goal - S - v).length / k)
		d = max(v.length, abs(l1 - l2) * 1.02 + 1e-4)
		u = v.normalized()
		pole = (pole - pole.dot(u) * u).normalized()
		c = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
		self.point_bone(basis, P, up, S + u * l1 * c + pole * l1 * math.sqrt(1 - c * c))
		self.point_bone(basis, P, lo, S + v)
		if not front:
			self.set_bone(basis, P, n + "_Hock", Rx(foot["shank"]))
		self.set_bone(basis, P, n + "_Hoof", paw)

	miss = 0.0  # how far (units) the worst foot was out of reach

	def pose(self, clip, f):
		if clip == "Squint":  # the eyes open wide, then the upper lids come down to a hard, narrow stare
			basis = {}
			self.lid_basis(basis, spline(f, [(0, 0), (8, -0.45), (Z.SQUINT_CLOSED, 1)]), spline(f, [(0, 0), (8, -0.2), (Z.SQUINT_CLOSED, 1)]))
			return basis
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		basis = self.body_basis(clip, t)
		P = self.rig.fk(basis)
		for key in ("FL", "FR", "BL", "BR"):
			L = self.FORE if key[0] == "F" else self.HIND
			foot = dict(at=(0, 0, 0), pitch=0.0, shank=0.0, slide=0.0, hang=0.0)
			foot.update(self.foot(clip, t, t * n, key))
			rest = Vector((L["x"] * (-1 if key[1] == "L" else 1), L["ground"], 0))
			at = (rest + Vector(foot["at"])) * self.K
			if foot["hang"]:  # carried by the body instead of standing
				par = "Chest" if key[0] == "F" else "Hips"
				at = at.lerp(P[par] @ self.rig.rest[par].inverted() @ ((rest + Vector(foot["off"])) * self.K), foot["hang"])
			foot["at"] = at
			self.solve(basis, P, key, foot)
		return basis

	def step(self, clip, t, key):
		"""A foot in a gait. On the ground it moves back exactly as fast as the ground; the swing leaves and lands without a
		jerk. The turns of the paw and the hock are smooth loops, 0..1 the stance, 1..2 the swing."""
		g, front, walk = self.GAITS0[clip], key[0] == "F", clip == "Walk"
		d, E = g["duty"], g["exc"]
		ahead, lift, top, off, land = (g[k][1 if front else 0] for k in ("ahead", "lift", "top", "off", "land"))
		u = (t - g["phase"][key]) % 1.0
		s = (u - d) / (1 - d)
		if u < d:
			y, z = ahead * E - E * u / d, 0.0
		else:
			v0, v1 = (-E * (1 - d) / d * k for k in (off, land))
			y = (ahead - 1) * E + v0 * s + (10 * E - 6 * v0 - 4 * v1) * s**3 + (-15 * E + 8 * v0 + 7 * v1) * s**4 + (6 * E - 3 * v0 - 3 * v1) * s**5
			z = lift * math.sin(math.pi * (s + (0.5 - top) / (top - top * top) * s * (1 - s))) ** (2 if walk else 1.5)
		on = lambda *keys: loop(u, [(q * d if q <= 1 else d + (q - 1) * (1 - d), v) for q, v in keys], 0.03 if walk else 0.045)
		# Cats step close to the line they walk on; in the gallop the hind feet pass outside the fore feet.
		x = (1 if key[1] == "L" else -1) * (0.07 if walk else 0.11 if front else -0.05)
		if front:
			if walk:
				pitch = on((0, 0), (0.2, 0), (0.65, 0), (1, -38), (1.35, -63), (1.75, -18), (1.95, 0))
				slide = on((0, 0.0), (0.5, 0.05), (1, -0.005), (1.5, -0.012))
			else:
				pitch = on((0, 9), (0.2, 0), (0.6, 0), (1, -47), (1.35, -84), (1.7, -30), (1.9, 3))
				slide = on((0, 0.0), (0.5, 0.11), (1, 0.0), (1.5, -0.06))
			return dict(at=(x, y, z), pitch=pitch, slide=slide)
		if walk:
			pitch = on((0, 0), (0.2, 0), (0.65, 0), (1, -33), (1.3, -48), (1.75, -9), (1.95, 0))
			shank = on((0, 21), (0.35, 5), (0.7, -9), (1, -33), (1.15, -41), (1.6, 3), (1.85, 20))
		else:
			pitch = on((0, 9), (0.2, 0), (0.6, 0), (1, -44), (1.3, -60), (1.7, -4), (1.9, 4))
			shank = on((0, 27), (0.35, 12), (0.7, -8), (1, -38), (1.15, -44), (1.6, 12), (1.85, 25))
		return dict(at=(x, y, z), pitch=pitch, shank=shank)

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
			# Weight on all fours; breathing, a slow look round, a lazy tail. At frame 0 it stands as it does where Startle starts.
			br = s(3)
			look = spline(f, [(0, 0), (12, 15), (30, 16), (48, -12), (62, -10)], 72)
			late = spline(f, [(0, 0), (15, 12), (33, 15), (51, -10), (65, -8)], 72)
			p = self.STAND["pitch"]
			self.trunk(b, pelvis=p, waist=p + 0.3 * br, chest=p + 0.5 * br, neck=1.2 * br, head=1.2 * br, at=(0, self.STAND["at"] + 0.012 * br), yaw=(0, 0, 0, 0.7 * late, 0.9 * look), roll=(0, 0, 0, 0, -0.2 * late))
			ears(Rz(16 * pulse(t, 0.36, 0.05)) @ Rx(8 * pulse(t, 0.36, 0.05)), Rz(-16 * pulse(t, 0.7, 0.05)) @ Rx(8 * pulse(t, 0.7, 0.05)))
			lag = lambda ph, n=1: s(n, -ph) + math.sin(TAU * ph) * (0.5 + 0.5 * c(0))
			tail(Rz(5 * s(1)), Rz(8 * lag(0.1)), Rz(12 * lag(0.2)), Rz(20 * lag(0.3)) @ Rx(-8 * s(1)))
		elif clip == "Walk":
			# Tall and loose. The hips and the shoulders each ride up and over the leg that carries them, shift towards it and dip on
			# the other side, half a step apart; the head stays level and nods a little after the shoulders.
			w, g = self.SWAY, self.GAITS0[clip]
			hind, fore = (g["phase"][k] + g["duty"] / 2 for k in ("BL", "FL"))  # when the left leg stands straight
			up = lambda at: c(at, 2)
			lift_h, lift_f = self.RISE[0] + 0.024 * up(hind), self.RISE[1] + 0.026 * up(fore)
			tilt = math.degrees(math.atan2(lift_f - lift_h, self.NAPE[0] - self.HIPS[0]))
			xh, xf = -0.05 * w * c(hind), -0.05 * w * c(fore)
			bend = math.degrees(math.atan2(xh - xf, self.NAPE[0] - self.HIPS[0]))
			turn = (-4.0 * w * c(0.0), bend, -3.2 * w * c(g["phase"]["FL"]), 0.3 * bend, 0.0)  # in the world, + left
			lean = (3.0 * w * c(hind), 0.0, 2.8 * w * c(fore), 0.6 * w * c(fore), 0.4 * w * c(fore + 0.05))  # in the world, + right side down
			joint = lambda a: [a[0]] + [q - p for p, q in zip(a, a[1:])]
			self.trunk(b, pelvis=tilt + 0.6 * c(hind + 0.1, 2), waist=tilt, chest=tilt - 0.5, head=-3 + 1.0 * c(fore + 0.1, 2), head_z=-0.08 - self.HEAD_LOW + 0.03 * up(fore + 0.06),
				at=(0, (lift_h + lift_f) / 2), x=xh, yaw=joint(turn), roll=joint(lean))
			ears(Rx(3 * c(0.4, 2)))
			tail(Rz(6 * c(0.55)) @ Rx(2 + 1.5 * c(0.1, 2)), Rz(7 * c(0.63)), Rz(9 * c(0.73)), Rz(13 * c(0.84)) @ Rx(-4 - 3 * c(0.3, 2)))  # away from the leg that trails
		elif clip in ("Run", "Flee"):
			# Hind feet reach in under a tucked pelvis, the back unfolds as they push, the forelegs catch and pull, and all
			# four gather in the air. The hips and the shoulders stay up all the while: it is the back between them that arches
			# as the cat gathers and flattens as it stretches. A = how hard.
			A = (1.2 if clip == "Flee" else 1.0) * self.FOLD
			tuck = c(0.95)  # 1 with the feet gathered, -1 stretched out
			hips, neck = 0.05 - self.RUN_LOW + 0.03 * A * c(0.5), -0.03 - self.RUN_LOW + 0.03 * A * c(0.1)  # above the stand
			pelvis, chest = A * (3 + 12 * tuck), A * (-2 - 7 * c(0.92))
			up = lambda P, Q, deg: math.sin(math.radians(deg)) * (Q[0] - P[0]) + math.cos(math.radians(deg)) * (Q[1] - P[1])
			waist = math.degrees(math.asin((self.NAPE[1] + neck - self.HIPS[1] - hips - up(self.HIPS, self.WAIST, pelvis) - up(self.RIBS, self.NAPE, chest)) / (self.RIBS[0] - self.WAIST[0])))
			middle = self.HIPS[1] + hips + up(self.HIPS, self.WAIST, pelvis) + up(self.WAIST, self.RIBS, waist) / 2 - (self.WAIST[1] + self.RIBS[1]) / 2
			self.trunk(b, pelvis=pelvis, waist=waist, chest=chest, head=-4 + 2 * c(0.3), head_z=-0.12 - 1.5 * self.RUN_LOW + 0.03 * c(0.06), at=(0, middle),
				roll=(1.5 * s(1), 0, -1.5 * s(1), 0, 0))
			ears(Rx(48 + 5 * s(1)) if clip == "Flee" else Rx(16 + 6 * c(0.4)))
			jaw(9 + 4 * c(0.6) if clip == "Flee" else 3 + 2 * c(0.6))
			tail(Rx(-22 * A - 9 * c(0.0)), Rx(-14 - 9 * c(0.12)), Rx(-8 - 10 * c(0.24)), Rx(10 - 13 * c(0.38)))
		elif clip == "Graze":
			# Down on the elbows, chin at the ground, lapping.
			lap = s(8) * (0.35 + 0.65 * smoothstep(0.25, 0.35, t) * smoothstep(1.0, 0.9, t))
			self.trunk(b, pelvis=-6, waist=-9, chest=-14 + 0.5 * s(2), neck=-50 + 1.5 * s(2), head=-22 + 2.5 * lap, at=(-0.06, -0.66),
				yaw=(0, 0, 0, 7 * s(1), 5 * s(1, 0.1)))
			jaw(6 + 6 * max(0.0, lap))
			ears(Rx(-5 - 16 * pulse(t, 0.42, 0.05)), Rx(-5 - 16 * pulse(t, 0.8, 0.05)))
			tail(Rz(5 * s(1)), Rz(8 * s(1, -0.1)), Rz(12 * s(1, -0.2)), Rz(18 * s(2, -0.3)) @ Rx(-6))
		elif clip == "Startle":
			# Flinches down, springs back off all fours with an arched back, lands wide and low and snarls.
			p, h = self.STAND["pitch"], self.STAND["at"]
			up = q((0, h), (4, -0.32), (6, -0.3), (8, 0.02), (11, 0.56), (13, 0.56), (16, 0.0), (18, -0.34), (22, -0.3), (30, -0.2), (36, h))
			back = q((0, 0), (4, -0.1), (8, -0.16), (16, -0.32), (22, -0.3), (30, -0.2), (36, 0))
			snarl = q((0, 0), (14, 0), (19, 1), (28, 0.95), (33, 0.2), (36, 0))
			shake = snarl * math.sin(TAU * f / 4)
			self.trunk(b, pelvis=q((0, p), (5, -4), (9, 10), (13, 14), (18, 4), (28, 4), (36, p)), waist=q((0, p), (8, 0), (13, 2), (18, -2), (28, -2), (36, p)),
				chest=q((0, p), (5, 3), (9, 8), (13, -9), (18, -9), (28, -7), (36, p)), neck=q((0, 0), (4, 14), (9, 10), (14, 0), (19, -16), (28, -14), (36, 0)),
				head=q((0, 0), (4, 6), (10, 6), (14, 0), (20, 4), (28, 3), (36, 0)), at=(back, up), yaw=(0, 0, 0, 1.5 * shake, 3 * shake), roll=(0, 0, 0, 0, 4 * snarl * math.sin(TAU * f / 9)))
			jaw(q((0, 0), (5, 3), (10, 11), (15, 7), (19, 18), (28, 16), (33, 3), (36, 0)))
			ears(Rx(q((0, 0), (3, 20), (7, 48), (28, 52), (36, 0))))
			puff = q((0, 0), (5, 6), (11, 30), (18, 14), (24, 24), (30, 12), (36, 0))
			tail(Rx(-1.2 * puff), Rx(-0.8 * puff), Rx(-0.2 * puff) @ Rz(8 * shake), Rx(0.4 * puff) @ Rz(16 * shake))
		elif clip == "Struggle":
			# Sat back on the haunches against the rope, rearing, swatting with one paw and then the other.
			pull = 0.5 + 0.5 * s(2, 0.05)
			tw = 7 * s(1)
			self.trunk(b, pelvis=17 + 8 * pull, waist=24 + 9 * pull, chest=29 + 10 * pull, neck=8 + 16 * pull, head=2 + 10 * s(2, -0.07), at=(-0.35 - 0.15 * pull, 0.16 + 0.12 * pull),
				yaw=(0.6 * tw, -tw, -0.9 * tw, 13 * s(1, 0.35), 13 * s(1, 0.25)), roll=(0, 4 * s(1, 0.1), 7 * s(1, 0.15), 0, -11 * s(1, 0.25)))
			jaw(10 + 5 * pull)
			ears(Rx(46 + 6 * s(2)))
			tail(Rz(16 * s(2)) @ Rx(-30 - 9 * pull), Rz(20 * s(2, -0.12)) @ Rx(-8), Rz(22 * s(2, -0.24)), Rz(24 * s(2, -0.36)))
		elif clip == "Exhausted":
			# Big open-mouthed breaths that lift the ribs; the head and the tail hang.
			br = s(5) + 0.2 * s(10)
			sway = s(1)
			self.trunk(b, pelvis=-2, waist=-4 + 0.8 * br, chest=-7 + 1.5 * br, neck=-40 + 3 * s(5, -0.1), head=-19 + 3 * s(5, -0.18), at=(0, -0.2 + 0.022 * br), x=0.03 * sway,
				yaw=(0, 0, 0, 4 * s(1, -0.07), 3 * s(1, -0.16)), roll=(2 * sway, 0, -1.5 * sway, 0, 3 * sway))
			jaw(9 + 3 * s(5, -0.1))
			ears(Rx(20 + 3 * br) @ Ry(-14), Rx(20 + 3 * br) @ Ry(14))
			tail(Rx(8 + 1.5 * sway), Rx(4), Rz(5 * sway) @ Rx(-3), Rz(8 * s(1, -0.1)) @ Rx(-12))
		return b

	def foot(self, clip, t, f, key):
		front, side = key[0] == "F", -1 if key[1] == "L" else 1
		if clip in self.GAITS0:
			return self.step(clip, t, key)
		q = lambda *keys: spline(f, keys)
		if clip == "Graze":
			return dict(at=(side * 0.06, 0.05 if front else 0.12, 0), shank=0 if front else 27, slide=0.2)
		if clip == "Exhausted":
			return dict(at=(side * 0.06, 0.06 if front else 0, 0), shank=0 if front else 8, slide=0.08)
		if clip == "Startle":
			a = dict(BL=25, FR=27, BR=29, FL=31)[key]  # it settles back into its stand one foot after the other
			h = self.STAND["feet"][key]
			back, lifted = lambda v, to=0: ((16, v), (a, v), (a + 5, to), (36, to)), ((16.5, 0), (a, 0), (a + 2.5, 0.12), (a + 5, 0), (36, 0))
			curl = ((16.5, 0), (a, 0), (a + 2, -20), (a + 5, 0), (36, 0))
			if front:
				z = q((0, 0), (7, 0), (11, 0.66), (13, 0.56), *lifted)
				return dict(at=(side * q((0, 0), (8, 0), *back(0.13)), q((0, h), (8, h), (12, -0.05), *back(0.02, h)), max(0.0, z)), pitch=q((0, 0), (6, 0), (8, -22), (11, -50), (14, -20), *curl),
					slide=q((0, 0), (4, 0.1), (11, 0), (18, 0.14), (28, 0.12), (36, 0)))
			lean = self.STAND["shank"][key]
			z = q((0, 0), (8, 0), (12, 0.5), (13.5, 0.42), *lifted)
			return dict(at=(side * q((0, 0), (8, 0), *back(0.1)), q((0, h), (8, h), (12, -0.2), *back(-0.34, h)), max(0.0, z)), pitch=q((0, 0), (6, 0), (8, -26), (11, -46), (14, -14), *curl),
				shank=q((0, lean), (4, 10), (8, -26), (12, 8), (16, 18), (19, 17), (28, 12), (36, lean)))
		if clip == "Struggle":
			if front:
				w = 0.5 + 0.5 * math.sin(TAU * (t + (0.1 if key == "FL" else 0.6)))  # one heavy swat of each paw a loop
				w = w * w * (3 - 2 * w)
				return dict(hang=1.0, off=(-side * 0.14 * w, 0.0 + 0.75 * w, 0.38 + 0.62 * w), pitch=-46 + 74 * w, slide=0.05)
			return dict(at=(side * 0.07, -0.1, 0), shank=26)
		return dict(at=(0, self.STAND["feet"][key], 0), shank=0 if front else self.STAND["shank"][key])

	def motion_checks(self, arm, ob, errors):
		super().motion_checks(arm, ob, errors)
		for clip, n in self.CLIPS.items():
			self.miss = 0.0
			for f in range(n + 1):
				self.pose(clip, f)
			if self.miss > (0.05 if clip in ("Idle", "Walk", "Graze", "Exhausted") else 0.16):
				errors.append(f"{clip}: a foot is {self.miss:.2f} units out of reach")


def jaguar_face():
	"""The markings of a jaguar's face as brush strokes (see JungleCat.FACE): rows of dashes that fan out from the brows over
	the forehead, none on the bridge of the nose, and blots that grow towards the back of the cheeks."""
	out = []
	for x0, x1, first, n in ((0.0, 0.0, 0.0, 6), (0.042, 0.085, -0.09, 7), (0.09, 0.175, -0.02, 7), (0.15, 0.27, 0.12, 6), (0.22, 0.36, 0.2, 4)):  # forehead
		for i in range(n):
			t = first + i * 0.15
			at = lambda t: (x0 + (x1 - x0) * min(t, 1.0), 0.64 - 0.56 * t, 0.15 + 0.43 * t - 0.12 * t * t)
			w = 0.013 + 0.016 * min(t, 1.0)
			out.append(((at(t), at(t + 0.045), at(t + 0.085)), (w * 0.7, w, w * 0.6)))
	out.append((((0.14, 0.67, 0.11), (0.15, 0.62, 0.18), (0.17, 0.56, 0.24)), (0.01, 0.022, 0.008)))  # the bar over the inner eye
	rng = random.Random(4)
	for row, d in enumerate((0.15, 0.25, 0.36, 0.48, 0.6, 0.72)):  # cheeks: rows round the eye, looser and heavier towards the back
		a, step = 72.0 - 9 * (row % 2), math.degrees((0.066 + 0.05 * d) / d)
		while a > -88:
			c, n = math.cos(math.radians(a)), math.sin(math.radians(a))
			y, z = 0.57 - d * c + rng.uniform(-0.012, 0.012), 0.03 + d * n + rng.uniform(-0.012, 0.012)
			a -= step * rng.uniform(0.92, 1.12)
			if math.hypot(y - EAR[1] - 0.05, z - EAR[2]) < 0.2 or y > 0.44 or z > 0.36 or (z < -0.5 and y > 0.2):
				continue
			w, l = (0.014 + 0.03 * d) * rng.uniform(0.85, 1.15), (0.012 + 0.045 * d) * rng.uniform(0.8, 1.2)
			ty, tz = -c - 0.5 * n, 0.6 * n - 0.35  # they lie back and a little down, like the hair
			x = 0.5 - 0.6 * max(0.0, y - 0.35)
			out.append((((x, y - l * ty, z - l * tz), (x, y, z), (x, y + l * ty, z + l * tz)), (w * 0.75, w, w * 0.65)))
	for x, y, z, w in ((0.3, 0.62, -0.09, 0.012), (0.36, 0.56, -0.06, 0.014), (0.41, 0.49, -0.03, 0.016), (0.28, 0.62, -0.16, 0.012), (0.34, 0.57, -0.15, 0.015),
			(0.4, 0.49, -0.13, 0.018), (0.33, 0.57, -0.24, 0.014), (0.39, 0.49, -0.23, 0.019), (0.37, 0.5, -0.33, 0.018), (0.2, 0.62, 0.19, 0.012), (0.265, 0.58, 0.2, 0.013),
			(0.33, 0.52, 0.18, 0.015), (0.38, 0.47, 0.11, 0.016)):  # the front of the cheeks, and over the eyes
		out.append((((x - w, y + w, z + 0.3 * w), (x, y, z), (x + 1.2 * w, y - 1.2 * w, z - 0.5 * w)), (w * 0.8, w, w * 0.7)))
	out.append((((0.24, 0.56, -0.49), (0.28, 0.47, -0.5), (0.32, 0.38, -0.49)), (0.012, 0.034, 0.012)))  # the dark corner of the mouth
	return out


COMMON = dict(nose=rgb(176, 100, 94), mouth=rgb(58, 38, 38), liner=rgb(36, 27, 28), inner=rgb(226, 196, 170), pale=rgb(246, 238, 222), iris=rgb(214, 160, 52))


class Jaguar(JungleCat):
	SPECIES = "Jaguar"
	K = 1.2
	# Long and low: its own spine, with the hind legs set further back, sleeker limbs, no ruff, a broad heavy-jawed head.
	BACK = -0.42
	HIPS, WAIST, RIBS = (-1.77, 2.4), (-0.7, 2.47), (0.35, 2.47)
	HIND = dict(JungleCat.HIND, x=0.37, **{n: (JungleCat.HIND[n][0] - 0.42, JungleCat.HIND[n][1]) for n in ("joint", "knee", "hock", "ball")}, ground=-1.89)
	FORE = dict(JungleCat.FORE, x=0.4)
	TRUNK = np.array([
		(-2.5, 2.47, 2.12, 0.15), (-2.27, 2.7, 1.82, 0.34), (-1.87, 2.83, 1.66, 0.42), (-1.4, 2.81, 1.62, 0.42), (-0.85, 2.75, 1.57, 0.42),
		(-0.2, 2.72, 1.49, 0.43), (0.5, 2.75, 1.41, 0.44), (1.05, 2.81, 1.37, 0.44), (1.5, 2.82, 1.41, 0.42), (1.87, 2.69, 1.57, 0.35), (2.12, 2.48, 1.9, 0.2)])
	LIMB, HAUNCH, PAW, NECK_R = 1.05, 1.0, 1.0, (0.49, 0.42)
	WIDE = 1.06
	HEAD_S = 0.9
	# A slower, shorter, more rolling walk than the tiger's with the head low, and a lower gallop.
	SWAY, FOLD, HEAD_LOW, RUN_LOW = 1.35, 0.88, 0.07, 0.05
	CLIPS = dict(JungleCat.CLIPS, Walk=36, Run=15, Flee=13)
	GAITS0 = {c: dict(g, exc=g["exc"] * m) for (c, g), m in zip(JungleCat.GAITS0.items(), (0.94, 0.92, 0.93))}
	VARIANTS = ["Golden", "Black", "White", "Red"]
	TRIS, MAX_TRIS = 5700, 9300  # more of them for the face
	# Measured on photos of jaguars facing the camera and from the side: the eyes 38 %, the nose 72 % and the mouth 86 % of the
	# way down the head, the muzzle half as wide as the cheeks. The shapes run softly into each other.
	EAR_S = 1.16
	EYE_AT, EYE_SLANT, MZ, LZ = (0.207, 0.2, 0.06), 15, -0.31, -0.26
	HINGE = np.array((0, 0.42, -0.47))
	LIPS = (0.1, 0.004)
	RELIEF = (
		((0.25, 0.6, 0.165), (0.17, 0.13, 0.06), 0.05),  # brow, over
		((0.225, 0.66, 0.06), (0.12, 0.1, 0.07), -0.03),  # the eye socket
		((0.15, 0.72, 0.02), (0.045, 0.13, 0.07), -0.03),  # its inner corner, beside the nose
		((0.27, 0.62, -0.05), (0.13, 0.12, 0.045), -0.02),  # under the eye
		((0.0, 0.52, 0.28), (0.05, 0.26, 0.14), -0.02),  # furrow up the forehead
		((0.12, 0.46, 0.3), (0.08, 0.18, 0.09), 0.012),  # and the brow bones beside it
		((0.21, 0.76, -0.17), (0.05, 0.15, 0.11), -0.025),  # the sides of the broad, flat bridge
		((0.1, 0.99, -0.31), (0.035, 0.08, 0.02), -0.025),  # nostrils
		((0.0, 0.98, -0.31), (0.05, 0.1, 0.05), 0.012),  # the leather between them
		((0.39, 0.47, -0.07), (0.14, 0.2, 0.09), 0.035),  # cheekbone
		((0.29, 0.62, -0.33), (0.08, 0.12, 0.13), -0.045),  # where the cheek meets the muzzle
		((0.13, 0.9, -0.38), (0.11, 0.12, 0.08), 0.02),  # whisker pads
		((0.0, 0.98, -0.42), (0.025, 0.12, 0.05), -0.045),  # the split under the nose
		((0.0, 0.84, -0.57), (0.12, 0.1, 0.07), 0.02),  # chin
		((0.42, 0.26, -0.33), (0.14, 0.2, 0.15), 0.025),  # jaw muscle
		((0.46, -0.08, -0.3), (0.25, 0.13, 0.42), -0.05),  # the neck goes in behind the jaw
	)
	FACE = jaguar_face()
	SIZE = ((1.1, 2.0), (7.4, 10.5), (3.2, 4.1))
	COATS = {
		"Golden": dict(COMMON, nose=rgb(108, 70, 64), iris=rgb(206, 172, 108), coat=rgb(218, 160, 82), back=rgb(196, 132, 58), rosette=rgb(178, 112, 50), mark=rgb(40, 30, 29), ear=rgb(56, 42, 42), paw=rgb(248, 214, 150)),
		"Black": dict(COMMON, coat=rgb(62, 58, 74), back=rgb(74, 70, 90), rosette=rgb(50, 46, 62), mark=rgb(32, 29, 40), pale=rgb(80, 74, 92), ear=rgb(44, 40, 52),
			paw=rgb(54, 50, 64), nose=rgb(96, 78, 90), mouth=rgb(24, 20, 28), liner=rgb(26, 23, 32), inner=rgb(116, 92, 106), iris=rgb(250, 206, 60), lid=rgb(142, 132, 158)),
		"White": dict(COMMON, coat=rgb(242, 240, 238), back=rgb(228, 228, 234), rosette=rgb(204, 206, 218), mark=rgb(104, 106, 124), pale=rgb(255, 253, 250), ear=rgb(112, 114, 132),
			paw=rgb(252, 250, 248), nose=rgb(232, 156, 156), inner=rgb(246, 206, 204), iris=rgb(94, 176, 226)),
		"Red": dict(COMMON, nose=rgb(122, 66, 62), coat=rgb(176, 98, 60), back=rgb(152, 76, 46), rosette=rgb(126, 60, 40), mark=rgb(52, 28, 28), pale=rgb(250, 222, 192), ear=rgb(74, 40, 38),
			paw=rgb(228, 150, 104), iris=rgb(166, 196, 70)),
	}


class Tiger(JungleCat):
	SPECIES = "Tiger"
	K = 1.3
	TIGER = True
	# Thick and strong: heavy shoulders, forelegs and haunches and a bull neck on an even trunk.
	LIMB, HAUNCH, PAW, NECK_R = 1.3, 1.16, 1.14, (0.58, 0.48)
	TRIS, MAX_TRIS = 5700, 9300  # more of them for the face
	HINGE = np.array((0, 0.45, -0.22 + MZ))
	RELIEF = (
		((0.22, 0.6, 0.25), (0.17, 0.13, 0.065), 0.085),  # brow ridge, over
		((0.2, 0.66, 0.11), (0.13, 0.1, 0.07), -0.045),  # the eye socket
		((0.105, 0.7, 0.09), (0.05, 0.13, 0.1), -0.075),  # its inner corner, beside the nose
		((0.28, 0.6, -0.005), (0.14, 0.12, 0.045), -0.045),  # under the eye
		((0.0, 0.55, 0.33), (0.045, 0.24, 0.14), -0.04),  # furrow up the forehead
		((0.12, 0.46, 0.36), (0.07, 0.18, 0.09), 0.03),  # the two bosses beside it
		((0.37, 0.32, 0.25), (0.1, 0.17, 0.1), -0.055),  # temple
		((0.0, 0.74, 0.02), (0.09, 0.26, 0.13), 0.05),  # bridge of the nose, broad and flat on top
		((0.175, 0.76, -0.05), (0.05, 0.16, 0.085), -0.085),  # and its steep sides
		((0.41, 0.46, -0.05), (0.12, 0.2, 0.07), 0.085),  # cheekbone
		((0.34, 0.57, -0.21), (0.085, 0.13, 0.13), -0.1),  # hollow between cheek and muzzle
		((0.15, 0.88, -0.28), (0.12, 0.12, 0.1), 0.05),  # whisker pads
		((0.0, 0.98, -0.3), (0.028, 0.12, 0.07), -0.055),  # the split under the nose
		((0.0, 0.82, -0.56), (0.14, 0.12, 0.08), 0.06),  # chin
		((0.21, 0.74, -0.52), (0.07, 0.14, 0.08), -0.05),  # beside the chin
		((0.0, 0.12, 0.45), (0.1, 0.24, 0.08), 0.045),  # crest along the skull
		((0.2, 0.2, 0.43), (0.06, 0.2, 0.08), -0.04),  # the dip between it and the ears
		((0.43, 0.28, -0.34), (0.12, 0.16, 0.13), 0.085),  # jaw muscle
		((0.5, 0.16, -0.05), (0.12, 0.06, 0.35), -0.075),  # step from the cheek to the ruff
		((0.6, 0.0, -0.28), (0.18, 0.11, 0.3), 0.1),  # the ruff stands out
		((0.52, -0.28, -0.2), (0.25, 0.13, 0.45), -0.13),  # and the neck goes in behind it
		((0.0, -0.22, 0.32), (0.3, 0.14, 0.14), -0.07),  # nape behind the skull
	)
	FACE = JungleCat.FACE + [
		(((0.38, 0.52, 0.12), (0.44, 0.46, 0.03), (0.44, 0.47, -0.08)), (0.012, 0.03, 0.01)),  # round the cheekbone
		(((0.52, 0.24, 0.2), (0.6, 0.12, 0.02), (0.63, 0.06, -0.22)), (0.01, 0.03, 0.01)),  # the edge of the ruff
		(((0.62, 0.02, -0.3), (0.55, 0.05, -0.52)), (0.028, 0.008)),
	]
	VARIANTS = ["Orange", "White", "Golden", "Black"]
	SIZE = ((1.4, 2.4), (8.4, 11.2), (3.7, 4.6))
	COATS = {
		"Orange": dict(COMMON, coat=rgb(224, 130, 50), back=rgb(204, 104, 36), mark=rgb(32, 25, 27), ear=rgb(42, 33, 35), paw=rgb(250, 222, 186), nose=rgb(204, 118, 108)),
		"White": dict(COMMON, coat=rgb(246, 244, 242), back=rgb(234, 234, 238), mark=rgb(74, 68, 78), pale=rgb(255, 254, 252), ear=rgb(80, 74, 84), paw=rgb(253, 252, 250),
			nose=rgb(236, 156, 156), inner=rgb(248, 210, 206), iris=rgb(96, 180, 230)),
		"Golden": dict(COMMON, coat=rgb(232, 188, 122), back=rgb(218, 162, 90), mark=rgb(190, 106, 56), pale=rgb(255, 247, 230), ear=rgb(196, 118, 68), paw=rgb(255, 242, 216),
			nose=rgb(232, 150, 136), iris=rgb(120, 180, 130)),
		"Black": dict(COMMON, coat=rgb(66, 62, 74), back=rgb(50, 47, 58), mark=rgb(236, 138, 62), marks=0.9, pale=rgb(96, 90, 102), ear=rgb(40, 37, 46), paw=rgb(58, 54, 66),
			nose=rgb(104, 82, 90), mouth=rgb(24, 20, 26), liner=rgb(24, 21, 28), inner=rgb(120, 94, 104), iris=rgb(250, 190, 60), lid=rgb(150, 138, 152)),
	}
