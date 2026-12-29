"""Farmerville griffin generator (Blender 5.x, run as a Python module).

    python assets/blender/griffin.py --preview     # options in zone6_common.py and gem_common.py

A legend put together from two real animals: the head, neck, breast, wings and forelegs of a golden eagle on the trunk,
hind legs and tail of a lion. The hind legs, the gaits and the way the coat is made come from the lion and the cougar
(cat_legs.py, cougar.py, lion.py).

Head, measured on a side view of a golden eagle (shares of its length, tip of the bill to the back of the crown): bill and
cere 0.29, eye 0.54 back from the front of the bill and 0.19 under the crown, opening of the eye 0.115 across, corner of the
mouth 0.51 back and so just before the middle of the eye, bill 0.24 deep where the cere ends, hook 0.09 below the lower bill.

  * The feathered head is part of the skin, with a thin slit for the mouth; bill, cere, yellow gape and tongue are drawn by hand.
  * Wings: three flat pads (upper arm, forearm, hand) under rows of single feathers. At rest they are folded along the back.
    WingS_Upper, _Lower and _Hand open them like an arm; _Fan1 to _Fan3 spread the primaries between forearm and hand.
  * The texture has two parts: the skin on the lower part, and a strip of single feathers (primaries, secondaries, coverts,
    hackles, the hair of the tail) on top, which all loose feathers share. So these stay sharp close up.
  * plumes() paints the short feathers anywhere on the skin; behind the shoulders fewer and fewer of them lie on the fur.

10.8 studs from the bill to the tuft, 7.5 tall. Coats: Tawny, White, Bronze, Russet.
Clips (24 fps): Idle 72, Walk 32, Run 16 and Flee 13 (the lion's gallop, the wings a little lifted), Graze 96 (tears at food on the
ground), Startle 42 (rears with open wings and screeches), Struggle 28 (rears, beats its wings), Exhausted 72, Squint 48.
"""

from __future__ import annotations

import copy
import math
import os
import random
import sys
from types import SimpleNamespace

import bpy  # noqa: F401  (first: it brings mathutils)
import numba
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import cat_legs  # noqa: E402
import cougar  # noqa: E402
import zone6_common as Z  # noqa: E402
from big_cat import torso_w  # noqa: E402
from fur_tufts import grow  # noqa: E402
from gem_common import GemAnimal, main  # noqa: E402
from lion import clumps  # noqa: E402
from savannah_hoofed import Loft  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, seg_t, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

BILL, JAWBILL, TONGUE, TALON, PAD, FEATHER = 4, 5, 6, 7, 8, 9  # vertex kinds next to the pipeline's

# All in design units (K studs each), like the lion's: the withers are 3.0 high.
NECK = (np.array((0, 0.8, 2.75)), np.array((0, 1.03, 3.32)), np.array((0, 1.3, 3.84)))
TAIL = [(-1.9, 2.66), (-2.17, 2.54), (-2.38, 2.17), (-2.52, 1.7), (-2.69, 1.26), (-2.95, 0.94), (-3.29, 0.84), (-3.6, 1.0)]
TAIL_S = (0.0, 0.18, 0.38, 0.58, 0.78, 1.0)
# The side view of the eagle was measured in pixels; this puts them on the model: (y, z) of the pixel (px, py).
PX = 1.35 / 590
px = lambda x, y: (2.5 - (805 - x) * PX, 4.35 - (y - 155) * PX)
EYE_AT = px(487, 265)
CORNER = px(503, 357)[0]  # of the mouth
MOUTH = np.array([px(*p) for p in ((470, 352), (503, 357), (560, 369), (640, 377), (700, 378), (740, 387), (772, 405))])
SLIT = 0.024
JAW = np.array((0, 1.62, 3.88))
mouth_z = lambda y: np.interp(y, MOUTH[:, 0], MOUTH[:, 1])

# Folded, seen from the side (y, z): shoulder, elbow, wrist, end of the hand.
W_S, W_E, W_W, W_T = (np.array(p) for p in ((0.42, 2.95), (-0.38, 2.64), (0.76, 2.86), (-0.12, 3.03)))
WING_SIZE, WING_UP = 2.05, 20.0  # the folded wing as drawn below is made this much bigger from the shoulder on, and its tip raised by so many degrees

WING_DEEP = WING_SIZE / 1.38  # its layers lie this much further apart, so that large feathers do not cut through each other


def grown(q, size=WING_SIZE, up=WING_UP):
	"""Where a point of the wing as drawn (y, z in the side view) ends up."""
	c, s = math.cos(math.radians(up)), math.sin(math.radians(up))
	y, z = size * (np.asarray(q, float) - W_S)
	return W_S + np.array((y * c + z * s, z * c - y * s))


OPEN = dict(Upper=-70, Lower=48, Hand=-78)  # degrees each piece turns in the side view until the wing is open

STRIP = 0.235  # share of the texture's height that holds the single feathers
ROWS = 5
SPRITES = {}  # name -> (row, first column, columns), in quarters of the width
for _r, _names in enumerate((("P0", "P1"), ("S0", "S1"), ("C0", "C1", "C2", "C3"), ("M0", "M1", "B0", "B1"), ("H0", "H1", "H2", "T0"))):
	for _i, _n in enumerate(_names):
		SPRITES[_n] = (_r, _i * 4 // len(_names), 4 // len(_names))
OUTLINE = dict(  # half widths along a feather: (share of its length, share of its width)
	P=((0, 0.45), (0.3, 0.9), (0.72, 1), (0.92, 0.74), (1, 0)), S=((0, 0.5), (0.35, 1), (0.75, 1), (0.93, 0.62), (1, 0)),
	C=((0, 0.6), (0.5, 1), (0.85, 0.74), (1, 0)), M=((0, 0.6), (0.5, 1), (0.85, 0.74), (1, 0)), B=((0, 0), (0.38, 1), (1, 0)))


def gaits():
	"""The cougar's strides on the lion's build, the head carried high and the trunk stiffer under the wings."""
	G = copy.deepcopy(cat_legs.LION_GAITS)
	W, R, F = G["Walk"], G["Run"], G["Flee"]
	W.update(frames=32, exc=2.0)
	W["front"].update(track=0.05, elbow=[(0, 150), (0.3, 142), (0.75, 145), (1, 141), (1.4, 116), (1.8, 146)])
	W["body"].update(z=(-0.05, (2, 0.018, 0.06)), hip=(-0.02, (2, 0.02, 0.33)), roll=3, yaw=4)
	for g, pelvis in ((R, 8.5), (F, 10.5)):
		g["front"].update(track=0.05)
		g["body"].update(pelvis=(3, (1, pelvis, 0.94)))
	R.update(exc=2.3)
	F.update(exc=2.5)
	return G


SHAPE = dict(cat_legs.LION, x=0.42,
	front=dict(blade=(0.72, 2.84), top=(1.1, 2.2), joint=(0.75, 1.24), foot=(0.93, 0.21), ground=0.97))


# ---------------------------------------------------------------------------
# Painting
# ---------------------------------------------------------------------------


@numba.njit(cache=False)
def _plumes(P, N, near, SP, SN, ST, size, wide, tone, out):
	for i in range(len(P)):
		n = N[i]
		best, own, across, edge, shade, who = -1.0, 0.5, 0.0, 0.0, 0.0, -1
		for j in near[i]:
			if j >= len(SP) or n[0] * SN[j, 0] + n[1] * SN[j, 1] + n[2] * SN[j, 2] < 0.1:
				continue
			x, y, z = P[i, 0] - SP[j, 0], P[i, 1] - SP[j, 1], P[i, 2] - SP[j, 2]
			t, m = ST[j], SN[j]
			al = (x * t[0] + y * t[1] + z * t[2]) / size[j]
			ac = (x * (m[1] * t[2] - m[2] * t[1]) + y * (m[2] * t[0] - m[0] * t[2]) + z * (m[0] * t[1] - m[1] * t[0])) / size[j]
			s = al + 0.5
			if s <= 0 or s >= 1.2:
				continue
			w = wide[j]
			if s < 1:  # a blade that is widest past its middle and ends in a soft point
				w = w * min(1.0, 0.55 + s) * min((1 - s) / 0.62, 1.0) ** 0.62
				if abs(ac) < w:
					if s > best:
						best, own, across, edge, who = s, tone[j], ac / w, min(w - abs(ac), 0.6 * (1 - s)), j
					continue
			# just outside the feather: its shade falls on what lies below
			d = max(abs(ac) - w, 0.0) if s < 1 else np.sqrt((s - 1) ** 2 + ac * ac)
			if d < 0.09 and s > 0.35:
				shade = max(shade, (1 - d / 0.09) * min(1.0, (s - 0.35) * 3))
		out[i, 0], out[i, 1], out[i, 2], out[i, 3], out[i, 4], out[i, 5] = best, across, own, edge, shade, who


class Plumage:
	"""Short feathers on a skin: evenly spread, each a single feather of its own place, size and direction, the ones in front
	lying over those behind. size(P): their length; lie(P): where they point; wide(P): half width by length."""

	def __init__(self, V, T, lie, size, wide, seed=1):
		rng = np.random.default_rng(seed)
		a, b, c = (V[T[:, i]] for i in range(3))
		n = np.cross(b - a, c - a)
		area = _len(n)
		pick = rng.choice(len(T), 90000, p=area / area.sum())
		u = rng.random((len(pick), 2))
		u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
		P = a[pick] + u[:, :1] * (b - a)[pick] + u[:, 1:] * (c - a)[pick]
		N = (n / np.maximum(area, 1e-12)[:, None])[pick]
		L = size(P)
		tree, alive, keep = cKDTree(P), np.ones(len(P), bool), []
		for i in range(len(P)):
			if alive[i]:
				keep.append(i)
				alive[tree.query_ball_point(P[i], 0.34 * L[i])] = False
		self.P, self.N, self.L = P[keep], N[keep], L[keep] * rng.uniform(0.92, 1.12, len(keep))
		self.T = flat(flat(lie(self.P), self.N) + 0.09 * rng.normal(size=self.P.shape), self.N)
		self.W, self.tone, self.tree = wide(self.P), rng.random(len(keep)), cKDTree(self.P)

	def __call__(self, P, N):
		"""Of the feather on top of each point: how far along it is (0 root, 1 tip; -1 none), across it (-1 to 1), a random number per
		feather, the distance to its edge (shares of its length), the shade the one above throws there, and which one it is."""
		_, near = self.tree.query(P, k=16, workers=2)
		out = np.zeros((len(P), 6))
		_plumes(np.ascontiguousarray(P, np.float64), np.ascontiguousarray(N, np.float64), near.astype(np.int64), self.P, self.N, self.T, self.L, self.W, self.tone, out)
		return out.T


@numba.njit(cache=False)
def _strands(P, T, width, length, steps, out):
	L = Z_LATTICE
	for i in range(len(P)):
		v = 0.0
		for k in range(steps):
			o = length[i] * (k / (steps - 1) - 0.5)
			x, y, z = (P[i, 0] + T[i, 0] * o) / width[i], (P[i, 1] + T[i, 1] * o) / width[i], (P[i, 2] + T[i, 2] * o) / width[i]
			a, b, c = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
			x, y, z = x - a, y - b, z - c
			x, y, z = x * x * (3 - 2 * x), y * y * (3 - 2 * y), z * z * (3 - 2 * z)
			for d in range(8):
				p, q, r = d & 1, (d >> 1) & 1, d >> 2
				v += L[(a + p) & 63, (b + q) & 63, (c + r) & 63] * (x if p else 1 - x) * (y if q else 1 - y) * (z if r else 1 - z)
		out[i] = (v / steps - 0.5) * 2.2 * math.sqrt(steps)


Z_LATTICE = Z._LATTICE.astype(np.float64)


def strands(P, T, width, length, steps=11):
	"""Hairs along T as light and dark, about -1 to 1 (as zone6_common's fur_strands, but fast)."""
	out, n = np.zeros(len(P)), np.ones(len(P))
	_strands(np.ascontiguousarray(P, np.float64), np.ascontiguousarray(T, np.float64), width * n, length * n, steps, out)
	return np.clip(out, -1, 1)


@numba.njit(cache=False)
def _place(taken, cells, w, h):
	"""The lowest, then leftmost free spot for an island of w x h cells; cells: those it fills."""
	H, W = taken.shape
	for y in range(H - h + 1):
		for x in range(W - w + 1):
			free = True
			for i in range(len(cells)):
				if taken[y + cells[i, 0], x + cells[i, 1]]:
					free = False
					break
			if free:
				for i in range(len(cells)):
					taken[y + cells[i, 0], x + cells[i, 1]] = True
				return y, x
	return -1, -1


def covers(t):
	"""The area of flat triangles (n, 3, 2)."""
	a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
	return np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2


def pack(islands, W, H, gap=1):
	"""Lays islands (arrays of triangles, (n, 3, 2)) into a W x H grid, as large as they will go. Gives (scale, [(turned, x, y)]).
	Blender's own packing leaves half the texture empty here; every texel counts for the skin."""
	def fill(T, k, turned):
		T = T[..., ::-1] * k if turned else T * k
		w, h = (int(math.ceil(v)) + 1 + 2 * gap for v in T.reshape(-1, 2).max(0))
		M = np.zeros((h, w), bool)
		for t in T:
			lo, hi = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1
			ys, xs = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]
			q = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
			e = np.roll(t, -1, 0) - t
			area = e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0]
			side = [(e[i, 0] * (q[:, 1] - t[i, 1]) - e[i, 1] * (q[:, 0] - t[i, 0])) * np.sign(area) / max(np.hypot(*e[i]), 1e-9) for i in range(3)]
			on = np.min(side, 0) > -0.75
			M[ys.ravel()[on] + gap, xs.ravel()[on] + gap] = True
		big = M.copy()
		for a in range(-gap, gap + 1):
			for b in range(-gap, gap + 1):
				big |= np.roll(np.roll(M, a, 0), b, 1)
		return np.argwhere(big), w, h
	islands = [t - t.reshape(-1, 2).min(0) for t in islands]
	area = np.array([covers(t) for t in islands])
	span = np.array([t.reshape(-1, 2).max(0).max() for t in islands])
	order = np.argsort(-(area + 0.05 * span ** 2))
	k = math.sqrt(0.8 * W * H / area.sum())
	while True:
		taken, out = np.zeros((H, W), bool), [None] * len(islands)
		for i in order:
			size = islands[i].reshape(-1, 2).max(0)
			best = None
			for turned in ((False, True) if size[0] >= size[1] else (True, False))[:1]:  # lying down
				c, w, h = fill(islands[i], k, turned)
				if w <= W and h <= H:
					y, x = _place(taken, c, w, h)
					if y >= 0:
						best = (turned, x + gap, y + gap)
			if best is None:
				break
			out[i] = best
		else:
			return k, out
		k *= 0.97


def flat(D, N):
	"""Directions laid on the skin, unit length."""
	D = D - np.sum(D * N, 1)[:, None] * N
	return D / np.maximum(_len(D), 1e-6)[:, None]


class Griffin(cat_legs.CatLegs, Zone9Animal, GemAnimal):
	SPECIES = "Griffin"
	VARIANTS = ["Tawny", "White", "Bronze", "Russet"]
	K = 1.72
	VOXEL = 0.03
	TRIS = 4150  # the skin alone: eyes, bill, talons, wings, hackles and tufts come on top
	MAX_TRIS = 12000
	MAX_KB = 7168
	TUFTS = 950  # blades of fur behind
	PLUMES = 330  # and of feathers in front
	WIDE = 0.25
	UV_ANGLE = 66
	SIZE = ((2.2, 3.9), (12.5, 13.6), (7.4, 8.3))
	CAT, GAIT = SHAPE, gaits()
	SLIDE = 0.18
	CLIPS = cat_legs.clips(GAIT, {"Idle": 72, "Graze": 96, "Startle": 42, "Struggle": 28, "Exhausted": 72})
	GAITS0 = cat_legs.gaits(GAIT)
	START_AIR = 0.0  # it rears
	SQUINT_COVER = (0.2, 0.72)
	LID_KIT = dict(cover=0.44, rise=0.2, angry=10, crease=0, thick=(1.08, 1.04), lash=4, strip=0.68)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.TEX_RES = 2048 if voxel_scale == 1 else 1024
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.45 * k
		self.LO, self.HI = (-1.0 * k, -3.95 * k, -0.06), (1.0 * k, 2.75 * k, 4.6 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 2.4 * k, 0.12 * k
		self.EYE = dict(r=0.107 * k, sink=0.74, origin=(0.02 * k, EYE_AT[0] * k, EYE_AT[1] * k), aim=(1, 0.1, 0), gaze=(0.87, 0.49, -0.03))
		self.LID = dict(open=30, low=-45, close=15, low_close=24, angry=5)
		self.NECK = dict(at=(0, 1.12 * k, 3.3 * k), axis=(0, 0.35, 0.94), reach=1.3 * k)
		self.HEAD_LOOK = (0, 0.02 * k, -0.17 * k, 1.75 * k)
		super().__init__(voxel_scale)

	# -- skeleton --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 30)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(TAIL)]), spline(v, [(i, p[1]) for i, p in enumerate(TAIL)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.interp(L / L[-1], [0, 0.15, 1], [0.16, 0.125, 0.085]), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.32, 2.5), (0, -0.4, 2.5), "Root"),
			"Spine": ((0, -0.4, 2.5), (0, 0.4, 2.5), "Hips"),
			"Chest": ((0, 0.4, 2.5), tuple(NECK[0]), "Spine"),
			"Neck": (tuple(NECK[0]), tuple(NECK[1]), "Chest"),
			"Neck2": (tuple(NECK[1]), tuple(NECK[2]), "Neck"),
			"Head": (tuple(NECK[2]), (0, 2.1, 4.0), "Neck2"),
			"Jaw": (tuple(JAW), (0, 2.38, 3.78), "Head"),
		}
		B.update(self.leg_bones())
		n = len(TAIL_S) - 1
		for i in range(n):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		d = [np.subtract(B[f"Tail{i + 1}"][1], B[f"Tail{i + 1}"][0]) for i in range(n)]
		self.down0 = [math.degrees(math.atan2(-v[2], -v[1])) for v in d]
		for s, sx in SIDES.items():
			def bone(a, xa, b, xb, parent):
				"""Its joint moves with the size of the wing. The way it points stays that of the first wings (1.38, 13): the clips
				in Roblox are turns measured from it, so they fit wings of any size and needn't be uploaded again."""
				a0, b0 = (np.array((sx * x, *grown(q, 1.38, 13.0))) for q, x in ((a, xa), (b, xb)))
				head = np.array((sx * xa, *grown(a)))
				return tuple(map(float, head)), tuple(map(float, head + WING_DEEP * (b0 - a0))), parent
			B[f"Wing{s}_Upper"] = bone(W_S, 0.4, W_E, 0.54, "Chest")
			B[f"Wing{s}_Lower"] = bone(W_E, 0.54, W_W, 0.56, f"Wing{s}_Upper")
			B[f"Wing{s}_Hand"] = bone(W_W, 0.56, W_T, 0.5, f"Wing{s}_Lower")
			for i in range(1, 4):
				B[f"Wing{s}_Fan{i}"] = bone(W_W, 0.56, W_W + 0.6 * (W_T - W_W) - (0, 0.08 * i), 0.54, f"Wing{s}_Lower")
		return {n: (tuple(v * self.K for v in h), tuple(v * self.K for v in t), p) for n, (h, t, p) in B.items()}

	tail_pose = cougar.Cougar.tail_pose

	def leg_w(self, key):
		if key[0] == "B":
			return cougar.Cougar.leg_w(self, key)
		C = self.CAT["front"]
		names = [f"Leg{key}_{n}" for n in ("Shoulder", "Upper", "Lower", "Hoof")]
		pts = [np.array(C[n]) for n in ("blade", "top", "joint", "foot")] + [np.array((C["ground"], 0.0))]

		def f(P):
			q = P[:, 1:]
			w, left = {}, np.ones(len(P))
			for i, r in enumerate((0.42, 0.2, 0.09)):
				n = unit(unit(pts[i + 1] - pts[i]) + unit(pts[i + 2] - pts[i + 1])) if i < 2 else np.array((0.0, -1.0))
				past = smoothstep(-r, r, (q - pts[i + 1]) @ n)
				w[names[i]] = left * (1 - past)
				left = left * past
			w[names[3]] = left
			own = 0.3 + 0.55 * smoothstep(2.7, 2.2, P[:, 2]) + 0.15 * smoothstep(1.95, 1.7, P[:, 2])
			w = {b: v * own for b, v in w.items()}
			w["Chest"] = 1 - own
			return w
		return f

	# -- shape --
	def neck_w(self, P):
		a, b, c = NECK
		s = np.where(((P - b) @ (c - a)) > 0, 1 + ((P - b) @ (c - b)) / ((c - b) @ (c - b)), ((P - a) @ (b - a)) / ((b - a) @ (b - a)))
		up = [smoothstep(at - r, at + r, s) for at, r in ((0.0, 0.55), (1.0, 0.5), (2.0, 0.45))]
		return {"Chest": 1 - up[0], "Neck": up[0] - up[1], "Neck2": up[1] - up[2], "Head": up[2]}

	def jaw_w(self, P):
		"""In front of the corner of the mouth all Head or all Jaw; behind it the cheek stretches, and the throat goes along a little."""
		u = P[:, 2] - mouth_z(P[:, 1])
		band = 0.004 + 1.1 * np.clip(CORNER - P[:, 1], 0, 1)
		w = smoothstep(1.5, CORNER - 0.02, P[:, 1]) * smoothstep(band, -band, u)
		w = np.where(P[:, 1] > CORNER, u < 0, w)
		return {"Head": 1 - w, "Jaw": w}

	def parts(self):
		K, out = self.K, []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		cone = lambda a, b, r1, r2: lambda P: sd_roundcone(P, a, b, r1, r2)
		# The lion's trunk, deeper in front for the eagle's breast.
		add("back", cone((0, 0.9, 2.58), (0, -1.3, 2.6), 0.39, 0.38), 0, torso_w, "torso")
		add("ribs", ell((0, 0.45, 2.27), (0.46, 1.2, 0.74), rot_x(-3)), 0.2, torso_w, "torso")
		add("loin", ell((0, -0.65, 2.29), (0.43, 1.15, 0.61), rot_x(-3)), 0.25, torso_w, "torso")
		add("rump", ell((0, -1.42, 2.48), (0.44, 0.64, 0.48), rot_x(10)), 0.25, torso_w, "torso")
		add("breast", ell((0, 1.15, 2.34), (0.53, 0.56, 0.62), rot_x(-14)), 0.3, const_w(Chest=1), "plume")
		# The neck between its nape and its throat, (y, z) from below.
		nape = ((-0.1, 2.9), (0.2, 3.02), (0.36, 3.16), (0.48, 3.4), (0.64, 3.74), (0.86, 4.05), (1.1, 4.22), (1.3, 4.3))
		throat = ((1.45, 1.75), (1.68, 2.05), (1.77, 2.4), (1.755, 2.75), (1.69, 3.05), (1.645, 3.25), (1.65, 3.42), (1.72, 3.6))
		a = 78.0
		o, d = np.array((0.98, 2.3)), np.array((math.cos(math.radians(a)), math.sin(math.radians(a))))
		up = np.array((-d[1], d[0]))
		keys = []
		for s0, w in zip(np.linspace(0.3, 1.78, 7), (0.54, 0.53, 0.47, 0.405, 0.365, 0.355, 0.34)):
			cut = lambda line: float(np.interp(s0, *zip(*[((np.array(p) - o) @ d, (np.array(p) - o) @ up) for p in line])))
			keys.append((float(s0), cut(nape), cut(throat), w, 2.1, 0.45))
		add("neck", Loft(tuple(o), a, keys, ends=(0.25, 0.12)), 0.3, self.neck_w, "plume")
		# The head: a flat crown, a brow that stands out over the eye, narrowing before it to the bill.
		add("head", Loft((0, 0), 0, [
			(0.98, 4.14, 3.42, 0.3, 2.2, 0.5), (1.15, 4.265, 3.42, 0.355, 2.2, 0.48), (1.35, 4.335, 3.44, 0.372, 2.3, 0.48), (1.55, 4.348, 3.48, 0.35, 2.4, 0.5),
			(1.7, 4.33, 3.52, 0.302, 2.5, 0.52), (1.82, 4.29, 3.6, 0.25, 2.5, 0.54), (1.94, 4.235, 3.675, 0.195, 2.4, 0.52), (2.04, 4.165, 3.71, 0.148, 2.3, 0.5),
			(2.125, 4.09, 3.728, 0.112, 2.3, 0.5), (2.17, 4.05, 3.745, 0.09, 2.2, 0.5)], ends=(0.1, 0.02)), 0.12, self.jaw_w, "plume")
		H = const_w(Head=1)
		for sx in (-1, 1):
			add("brow", cone((sx * 0.138, 2.02, 4.135), (sx * 0.262, 1.7, 4.2), 0.037, 0.058), 0.05, H, "plume")
			add("cheek", ell((sx * 0.2, 1.52, 3.86), (0.165, 0.28, 0.25), rot_x(-10)), 0.12, self.jaw_w, "plume")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.06, b + 0.06, s) for b in TAIL_S[1:-1]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			w = {"Hips": wh, "Tail1": 1 - c[0] - wh}
			for i in range(1, len(c)):
				w[f"Tail{i + 1}"] = c[i - 1] - c[i]
			w[f"Tail{len(c) + 1}"] = c[-1]
			return w
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		add("tuft", cone(tuple(pts[-6]), tuple(pts[-1]), 0.08, 0.12), 0.05, const_w(**{f"Tail{len(TAIL_S) - 1}": 1}), "tuft")
		# The lion's hind legs.
		skip = ("blade", "shoulder", "triceps", "arm", "elbow", "forearm", "bone", "wrist", "pastern", "pawF", "toeF")
		self.leg_parts(lambda name, *a: None if name.startswith(skip) else add(name, *a))
		for p in out:
			if p.name[:-1] in ("haunch", "thigh"):
				p.tau, p.k = 0.08, 0.26 * K
		# The eagle's legs in front: a deep feathered thigh in loose trousers, a bare shank, three toes forwards and one back.
		F = self.CAT["front"]
		top, heel, foot, g = F["top"], F["joint"], F["foot"], F["ground"]
		for s, sx in SIDES.items():
			w = self.leg_w("F" + s)
			x = sx * self.CAT["x"]
			add("shoulder" + s, ell((sx * 0.38, 0.93, 2.32), (0.25, 0.42, 0.58), rot_x(-14)), 0.2, w, "plume")
			add("thigh_" + s, cone((sx * 0.41, 1.0, 2.0), (x, 0.8, 1.36), 0.32, 0.225), 0.16, w, "plume")
			add("trouser" + s, cone((x, 0.72, 1.6), (x, 0.755, 0.98), 0.235, 0.15), 0.12, w, "plume")
			add("shank" + s, cone((x, heel[0], heel[1]), (x, foot[0], foot[1]), 0.13, 0.118), 0.05, w, "shank")
			add("ankle" + s, ell((x, foot[0] + 0.01, 0.17), (0.135, 0.15, 0.115)), 0.06, w, "shank")
			for turn, L, r in self.TOES:
				p = self.toe(sx, turn, L)
				add("claw" + s, (lambda p, r: lambda P: Z.smin(sd_roundcone(P, p[0], p[1], r + 0.012, r), sd_roundcone(P, p[1], p[2], r, r * 0.88), 0.03))(p, r), 0.03, w, "shank")
		return out

	TOES = ((0, 0.4, 0.082), (34, 0.33, 0.078), (-34, 0.33, 0.078), (180, 0.22, 0.08))  # degrees outwards, length, thickness

	def toe(self, sx, turn, L):
		"""Three points along a toe: from the ball over the knuckle to where the talon starts."""
		F = self.CAT["front"]
		a = math.radians(turn * sx)
		d = np.array((math.sin(a), math.cos(a), 0))
		o = np.array((sx * self.CAT["x"], F["ground"], 0))
		return o + d * 0.04 + (0, 0, 0.13), o + d * L * 0.6 + (0, 0, 0.125), o + d * L + (0, 0, 0.082)

	def sdf(self, P):
		out = super().sdf(P)
		q = P / self.K
		m = (q[:, 1] > CORNER - 0.03) & (q[:, 2] > 3.6) & (q[:, 2] < 4.1)
		if m.any():
			u, y = np.abs(q[m, 2] - mouth_z(q[m, 1])), q[m, 1]
			out[m] = np.maximum(out[m], np.minimum(SLIT - u, y - CORNER) * self.K)
		return out

	def keep_detail(self, ob, mod):
		"""The face and the talons' toes keep more triangles for their size."""
		co = np.array([v.co[:] for v in ob.data.vertices]) / self.K
		w = np.maximum(smoothstep(1.35, 1.6, co[:, 1]) * smoothstep(3.5, 3.65, co[:, 2]), 0.75 * smoothstep(0.35, 0.25, co[:, 2]) * (co[:, 1] > 0.3))
		w = np.maximum(w, 0.35 * smoothstep(3.0, 3.4, co[:, 2]))
		g = ob.vertex_groups.new(name="keep")
		for i, q in enumerate(1 - 0.55 * w):
			g.add([i], float(q), "REPLACE")
		mod.vertex_group, mod.vertex_group_factor = "keep", 0.75

	def eye_mesh(self, e):
		"""The lids' thin lips all face the opening of the eye (as in lion.py)."""
		V, F, kind = super().eye_mesh(e)
		c, f, u = e["c"], e["f"], e["u"]
		for i, q in enumerate(F):
			k = kind[q[0]]
			A = np.array([V[j] for j in q])
			R = _len(A - c) / e["r"]
			if k != Z.EYE and R.min() < 1.01 and R.max() > 1.03:
				a = math.radians(self.LID["open" if k == Z.LID_UP else "low"])
				way = (math.sin(a) * f - math.cos(a) * u) * (1 if k == Z.LID_UP else -1)
				if np.cross(A[2] - A[0], A[3] - A[1]) @ way < 0:
					F[i] = q[::-1]
		return V, F, kind

	# -- drawn by hand: bill, gape, tongue, talons --
	def beak(self):
		"""[(vertices, faces, kind, weights)], design units, bill shut."""
		out = []

		def tube(rings, tip, kind, w, sides=1):
			n = len(rings[0])
			V = [p for r in rings for p in r] + [tip]
			F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
			k = (len(rings) - 1) * n
			F += [(k + i, k + (i + 1) % n, len(V) - 1) for i in range(n)]
			out.append((np.array(V), F, kind, w))
		rings = []
		for (cx, cy), (mx, my), w in (((612, 262), (618, 380), 0.12), ((640, 262), (645, 380), 0.117), ((672, 268), (675, 380), 0.11), ((705, 283), (703, 381), 0.098), ((742, 304), (736, 390), 0.082),
				((775, 335), (757, 404), 0.062), ((797, 371), (767, 428), 0.044), ((804, 414), (771, 454), 0.026)):
			C, M = np.array(px(cx, cy)), np.array(px(mx, my))
			side = [(0.1, 0.42), (0.3, 0.74), (0.62, 1.0), (1.0, 0.94)]
			at = lambda t, x: np.array((x * w, *(C + (M - C) * t)))
			rings.append([at(0, 0)] + [at(t, x) for t, x in side] + [at(0.9, 0.5), at(0.84, 0), at(0.9, -0.5)] + [at(t, -x) for t, x in side[::-1]])
		tube(rings, np.array((0, *px(775, 481))), BILL, {"Head": 1})
		rings = []
		for x, zt, zb, w in ((618, 381, 429, 0.102), (650, 381, 430, 0.1), (690, 382, 430, 0.088), (725, 388, 427, 0.068), (752, 399, 421, 0.042)):
			(y, a), (_, b) = px(x, zt), px(x, zb)
			f = lambda q, t: np.array((q * w, y, a + (b - a) * t))
			rings.append([f(1, 0), f(0.96, 0.45), f(0.6, 0.9), f(0, 1), f(-0.6, 0.9), f(-0.96, 0.45), f(-1, 0), f(-0.6, 0.18), f(0, 0.35), f(0.6, 0.18)])
		tube(rings, np.array((0, *px(766, 409))), JAWBILL, {"Jaw": 1})
		# The yellow edge of the mouth, back to under the eye.
		K = self.K
		for low in (0, 1):
			for sx in (-1, 1):
				rings = []
				Y = (px(648, 0)[0], px(610, 0)[0], px(575, 0)[0], px(540, 0)[0], px(512, 0)[0])
				for y, h, p in zip(Y, (0.052, 0.036, 0.029, 0.025, 0.018), (0.012, 0.013, 0.014, 0.014, 0.011)):
					s = -1 if low else 1
					z = float(mouth_z(y))
					x = self.wide((0, y, z + s * (SLIT + 0.018)))
					row = [(x - 0.03, -0.002), (x + p * 0.8, 0.0), (x + p, 0.45 * h), (x + 0.3 * p, 0.9 * h), (x - 0.03, h)]
					rings.append([np.array((sx * a, y, z + s * b)) for a, b in row])
				y = px(499, 0)[0]
				tube(rings, np.array((sx * (self.wide((0, y, mouth_z(y) + 0.02)) + 0.002), y, mouth_z(y))), JAWBILL if low else BILL, {"Jaw": 1} if low else {"Head": 1})
		rings = []
		for x, w, h in ((560, 0.05, 0.02), (610, 0.052, 0.022), (660, 0.046, 0.02), (700, 0.032, 0.015)):
			y, z = px(x, 393)
			rings.append([np.array((w * a, y, z + h * b)) for a, b in ((-1, -0.4), (-0.6, 0.8), (0, 0.55), (0.6, 0.8), (1, -0.4))])
		tube(rings, np.array((0, *px(722, 392))), TONGUE, {"Jaw": 1})
		return out

	def wide(self, p):
		"""How far out (design units) the skin lies at the height and length of p."""
		x = np.linspace(0, 0.8, 801)
		P = np.stack([x, np.full(801, p[1]), np.full(801, p[2])], 1) * self.K
		return float(x[int(np.argmax(Z.Animal.sdf(self, P) > 0))])

	def talons(self):
		out = []
		for s, sx in SIDES.items():
			for turn, L, r in self.TOES:
				p = self.toe(sx, turn, L)
				d = p[2] - p[0]
				d = unit(d * (1, 1, 0))
				side = np.array((d[1], -d[0], 0))
				big = 1.12 if turn == 180 else 1.0
				line = [(-0.03, 0.09, 0.062), (0.05, 0.118, 0.057), (0.125, 0.112, 0.045), (0.185, 0.074, 0.028)]
				rings = []
				for i, (a, z, q) in enumerate(line):
					n = unit(np.array((0, 0, 1.0)) + d * (-0.2, 0.15, 0.7, 1.4)[i])
					c = p[2] * (1, 1, 0) + d * a * big + (0, 0, z)
					rings.append([c + q * (0.82 * math.cos(b) * side + math.sin(b) * n) for b in (np.arange(6) + 0.5) * TAU / 6])
				V = [v for g in rings for v in g] + [p[2] * (1, 1, 0) + d * 0.215 * big + (0, 0, 0.006)]
				F = [(k * 6 + i, k * 6 + (i + 1) % 6, k * 6 + 6 + (i + 1) % 6, k * 6 + 6 + i) for k in range(3) for i in range(6)] + [(18 + i, 18 + (i + 1) % 6, 24) for i in range(6)]
				V = np.array(V)
				V[:, 2] = np.maximum(V[:, 2], 0.004)
				out.append((V, F, TALON, {f"LegF{s}_Hoof": 1}))
		return out

	# -- drawn by hand: the wings --
	def wing_x(self, y, z):
		"""How far out the inside of the folded wing lies: a plane, but never closer to the body than a gap."""
		if not hasattr(self, "_wing"):
			Y, Zs, X = np.linspace(-4.2, 1.2, 109), np.linspace(1.9, 4.9, 61), np.linspace(1.1, 0, 111)
			G = np.stack(np.meshgrid(Y, Zs, X, indexing="ij"), -1).reshape(-1, 3)[:, [2, 0, 1]] * self.K
			D = np.concatenate([self.sdf(g) for g in np.array_split(G, 8)]).reshape(109, 61, 111)
			hit = (D < 0).any(2)
			B = np.where(hit, X[np.argmax(D < 0, 2)], 0)
			# A wing is stiffer than the body under it: it spans the hollows and rounds the edges.
			B = np.maximum(B, gaussian_filter(maximum_filter(B, (9, 5)), (3.5, 2.5)))
			self._wing = Y, Zs, gaussian_filter(B, (2, 1.5))
		Y, Zs, B = self._wing
		y, z = np.asarray(y, float), np.asarray(z, float)
		fy, fz = np.clip((y - Y[0]) / (Y[1] - Y[0]), 0, 107.999), np.clip((z - Zs[0]) / (Zs[1] - Zs[0]), 0, 59.999)
		i, j = fy.astype(int), fz.astype(int)
		a, b = fy - i, fz - j
		body = (B[i, j] * (1 - a) + B[i + 1, j] * a) * (1 - b) + (B[i, j + 1] * (1 - a) + B[i + 1, j + 1] * a) * b
		plane = 0.47 - 0.03 * np.clip(z - 2.75, -0.6, 0.6)  # nearly upright: the feathers turn about an axis straight out of it, and stay in one closed sheet
		return np.maximum(plane, body + 0.03)

	def quill(self, root, ang, L, W, layer, name, tilt=0.018, bend=0.0, under=True, sink=0.0, prof=None):
		"""One feather of the right wing: root (y, z), its direction in the side view (degrees), length, width, how far out it lies.
		bend: degrees it curves by its tip; sink: how much deeper its root lies. Gives (vertices, normals, faces, texture coordinates)."""
		prof = prof or OUTLINE[name[0]]
		s = np.array([p[0] for p in prof])
		h = np.array([p[1] for p in prof]) * W / 2
		a = np.radians(ang + bend * s ** 1.5)
		d = np.stack([np.cos(a), np.sin(a)], 1)
		line = root + np.concatenate([[np.zeros(2)], np.cumsum(np.diff(s)[:, None] * L * (d[1:] + d[:-1]) / 2, 0)])
		n = np.stack([-d[:, 1], d[:, 0]], 1)  # upwards across it: the wing points back, so this looks down
		n = -n
		V, T = [], []
		put = lambda q, off: np.array((float(self.wing_x(*grown(q))) + WING_DEEP * (layer + off), *grown(q)))
		m = len(s) - 1
		for i in range(m):
			for v in (-1, 0, 1):
				V.append(put(line[i] + n[i] * v * h[i], 0.011 * (v == 0) - tilt * v - sink * (1 - s[i])))
				T.append((s[i], v * h[i] / (W / 2)))
		V.append(put(line[-1], 0.0))
		T.append((1, 0))
		F = []
		for i in range(m - 1):
			for c in (0, 1):
				q = i * 3 + c
				F.append((q, q + 1, q + 4, q + 3))
		F += [(m * 3 - 3, m * 3 - 2, m * 3), (m * 3 - 2, m * 3 - 1, m * 3)]
		V = np.array(V)
		N = np.zeros_like(V)
		for f in F:
			A = np.cross(V[f[1]] - V[f[0]], V[f[-1]] - V[f[0]])
			if A[0] < 0:
				A = -A
			for i in f:
				N[i] += A
		F = [f if np.cross(V[f[1]] - V[f[0]], V[f[-1]] - V[f[0]])[0] > 0 else f[::-1] for f in F]
		N /= _len(N)[:, None]
		if under:
			k = len(V)
			low = [i for i in range(k) if i % 3 != 1 or i == k - 1]
			at = {i: k + j for j, i in enumerate(low)}
			V = np.concatenate([V, V[low] - (0.005, 0, 0)])
			N = np.concatenate([N, -N[low]])
			T += [T[i] for i in low]
			for i in range(m - 1):
				q = [at[i * 3], at[i * 3 + 2], at[i * 3 + 5], at[i * 3 + 3]]
				F.append(q if np.cross(V[q[1]] - V[q[0]], V[q[3]] - V[q[0]])[0] < 0 else q[::-1])
			q = [at[m * 3 - 3], at[m * 3 - 1], at[m * 3]]
			F.append(q if np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]])[0] < 0 else q[::-1])
		return V, N, [tuple(f) for f in F], T, name

	def pad(self, a, b, r0, r1, drop, layer, thick):
		"""A flat cushion along a to b in the side view (radii at both ends), drop: how much deeper it hangs below the line."""
		a, b = np.array(a), np.array(b)
		d = unit(b - a)
		n = np.array((-d[1], d[0])) * (1 if d[0] > 0 else -1)  # up
		L = np.linalg.norm(b - a)
		ring = []
		for q in (np.arange(14) + 0.5) * TAU / 14:
			c, s = math.cos(q), math.sin(q)
			t = 0.5 + 0.5 * np.sign(c) * abs(c) ** 0.7
			r = r0 + (r1 - r0) * t
			ring.append(a + d * (L * t + 0.75 * r * c) + n * r * s * (1 if s > 0 else 1 + drop))
		ring = np.array(ring)
		mid = ring.mean(0)
		V = []
		for k, h in ((1.0, 0.0), (0.72, 0.72), (0.0, 1.0)):
			for p in (mid + (ring - mid) * k if k else [mid]):
				V.append(np.array((float(self.wing_x(*grown(p))) + WING_DEEP * (layer + thick * h), *grown(p))))
		n14 = 14
		F = [(i, (i + 1) % n14, n14 + (i + 1) % n14, n14 + i) for i in range(n14)] + [(n14 + i, n14 + (i + 1) % n14, 28) for i in range(n14)]
		V.append(np.array((float(self.wing_x(*grown(mid))) + WING_DEEP * layer - 0.01, *grown(mid))))
		F += [((i + 1) % n14, i, 29) for i in range(n14)]
		V = np.array(V)
		A = np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][3]] - V[F[0][0]])
		if A[0] < 0:
			F = [f[::-1] for f in F]
		return V, F

	def wing(self):
		"""The right wing: pads [(V, F, weights)] and feathers [(quill, weights)], design units; bones without their side."""
		rng = random.Random(4)
		jit = lambda a: rng.uniform(-a, a)
		pads = [(*self.pad(W_S + (0.02, 0), W_E, 0.17, 0.2, 0.2, 0.0, 0.05), {"Upper": 1}),
			(*self.pad(W_W - (0.12, 0.03), W_E + (0.06, 0.13), 0.25, 0.25, 0.72, 0.13, 0.11), {"Lower": 1}),
			(*self.pad(W_W - (0.02, 0.0), W_T, 0.16, 0.11, 0.9, 0.03, 0.05), {"Hand": 1})]
		Q = []

		def lay(tip, ang, L, W, layer, name, w, bend=0.0, sink=0.0):
			"""One feather by where its tip lies in the side view."""
			s = np.linspace(0, 1, 21)
			a = np.radians(ang + bend * s ** 1.5)
			way = np.array((np.trapezoid(np.cos(a), s), np.trapezoid(np.sin(a), s))) * L
			Q.append((self.quill(np.array(tip) - way, ang, L, W, layer, name, bend=bend, sink=sink), w))
		fan = ("Lower", "Fan1", "Fan2", "Fan3", "Hand")

		def spread(x):
			j = min(int(x), 3)
			return {fan[j]: 1 - (x - j), fan[j + 1]: x - j}
		n = 14  # so many and so wide that they still overlap when the wing is wide open: no gaps between them (Alex)
		for i in range(n):  # primaries, from the wrist to the tip of the hand: each a step longer, the last ends in the wing's point
			t = i / (n - 1)
			root = W_W + (W_T - W_W) * (0.12 + 0.8 * t) + (0, -0.05)
			tip = np.array((-1.8 - 0.62 * t ** 0.85, 2.6 + 0.2 * t))
			d = tip - root
			Q.append((self.quill(root, math.degrees(math.atan2(d[1], d[0])) % 360 + 1.5, float(np.linalg.norm(d)), 0.5 - 0.04 * t if i < n - 2 else 0.36, 0.012 + 0.0018 * i, f"P{i % 2}", tilt=0.009, bend=-3,
				prof=None if i < n - 2 else ((0, 0.6), (0.3, 1), (0.68, 0.95), (0.9, 0.55), (1, 0))), spread(4 * t)))  # the last two make the folded wing's point
		# Everything on the forearm is laid out by its tips: even rows, the upper feather over the lower, each row over the next.
		n = 10
		for i in range(n):  # secondaries
			t = i / (n - 1)
			lay((-1.08 - 0.8 * t ** 0.9, 2.27 + 0.58 * t), 198 - 16 * t, 1.0 + 1.0 * t, 0.36, 0.057 + 0.005 * i, f"S{i % 2}", {"Lower": 1}, -5)
		for name, n, y0, y1, z0, z1, L, W, layer, a0, a1 in (("C", 9, -0.84, -1.2, 2.3, 2.93, 0.8, 0.27, 0.133, 203, 184), ("M", 8, -0.6, -0.84, 2.35, 2.96, 0.78, 0.25, 0.17, 206, 186)):
			for i in range(n):
				t = i / (n - 1)
				lay((y0 + (y1 - y0) * t + jit(0.008), z0 + (z1 - z0) * t), a0 + (a1 - a0) * t + jit(0.6), L, W, layer + 0.0045 * i, f"{name}{rng.randrange(4 if name == 'C' else 2)}", {"Lower": 1}, -5, 0.02)
		for i in range(7):  # coverts of the hand, under the secondaries while it is folded
			t = i / 6
			root = W_W + (W_T - W_W) * (0.04 + 0.9 * t) + (0, -0.02 + 0.02 * t)  # well under the pad: they fan out less than it when the wing opens
			Q.append((self.quill(root, 186 - 4 * t, 1.0 - 0.35 * t, 0.22, 0.05 + 0.001 * i, f"C{rng.randrange(4)}", bend=-4), spread(2 + 2 * t)))
		for i in range(6):  # the shoulder's own feathers, over the root of the wing
			t = i / 5
			root = np.array((0.62 - 0.42 * t, 3.04 - 0.02 * t))
			Q.append((self.quill(root, 194 - 6 * t + jit(3), 0.55 + 0.08 * t, 0.2, 0.012 + 0.004 * i, f"M{rng.randrange(2)}", bend=-6), {"Chest": 0.45, "Upper": 0.55}))
		return pads, Q

	# -- drawn by hand: hackles and the tuft of the tail --
	def cards(self):
		"""Pointed feathers and locks as slim strips of four points: [(points, normals, half widths, texture)], design units."""
		rng = random.Random(7)
		jit = lambda a: rng.uniform(-a, a)
		out = []
		body = [p for p in self.PARTS if p.region in ("plume", "torso")]

		def skin(p):
			d = None
			for q in body:
				v = q.sdf(p * self.K)
				d = v if d is None else Z.smin(d, v, q.k)
			return d / self.K

		def normal(p):
			g = np.stack([skin(p + e) - skin(p - e) for e in np.eye(3) * 0.012], 1)
			return g / np.maximum(_len(g), 1e-6)[:, None]

		def onto(p, h):
			for _ in range(4):
				p = p - normal(p) * (skin(p) - h)[:, None]
			return p
		p, size, sweep = [], [], []
		axis = lambda t: NECK[2] + (NECK[0] - NECK[2]) * t if t > 0 else NECK[2] + np.array((0, -0.5 * t, 0.1))
		for k, (t, n, reach, L) in enumerate(((-0.2, 9, 58, 0.23), (-0.07, 13, 80, 0.25), (0.05, 16, 100, 0.28), (0.17, 18, 114, 0.3), (0.29, 20, 126, 0.33), (0.41, 21, 134, 0.35), (0.53, 22, 140, 0.37), (0.66, 22, 144, 0.39), (0.8, 22, 146, 0.41), (0.95, 20, 142, 0.43))):
			for i in range(n):
				a = math.radians(-reach + 2 * reach * (i + 0.5 * (k % 2)) / (n - 0.5) + jit(3))  # from the nape round to the throat
				c = axis(t) + np.array((0, 0, jit(0.03)))
				d = np.array((math.sin(a), -math.cos(a), 0.5 * math.cos(a)))
				r = np.linspace(0, 1.2, 241)
				free = skin(c + r[:, None] * unit(d)) > 0
				p.append(c + unit(d) * r[int(np.argmax(free))])
				size.append(L * rng.uniform(0.85, 1.15))
				sweep.append(abs(a))
		p, size = np.array(p), np.array(size)
		p = onto(p, -0.01)
		pts, nrm = [p], [normal(p)]
		turn = np.radians([jit(9) for _ in p])[:, None]
		for i, h in enumerate((0.022, 0.034, 0.05)):
			g = nrm[-1]
			f = flat(self.lie(p), g)
			f = f * np.cos(turn) + np.cross(g, f) * np.sin(turn)
			p = onto(p + f * size[:, None] / 3, h)
			pts.append(p)
			nrm.append(normal(p))
		for q, g, L in zip(np.stack(pts, 1), np.stack(nrm, 1), size):
			if (np.abs(q[:, 0]) > self.wing_x(q[:, 1], q[:, 2]) - 0.02).any() and q[-1, 1] < 0.75:
				continue  # they would hang into the wing
			w = 0.18 * L * rng.uniform(0.9, 1.1)
			out.append((q, g, np.array((0.55, 1.0, 0.72, 0)) * w, f"H{rng.randrange(3)}"))
		pts, rad, S = self.tail()
		e, d = pts[-5], unit(pts[-1] - pts[-5])
		a, b = np.array((1.0, 0, 0)), np.cross(d, (1.0, 0, 0))
		for i in range(22):
			q = TAU * i / 11 + jit(0.2)
			g = math.cos(q) * a + math.sin(q) * b
			o = e + d * (0.12 * (i % 4) - 0.14)
			L = rng.uniform(0.45, 0.62)
			line = np.array([o + g * 0.06, o + d * L * 0.36 + g * 0.15, o + d * L * 0.72 + g * 0.12, o + d * L + g * rng.uniform(0.0, 0.07)])
			out.append((line, np.tile(g, (4, 1)), np.array((0.4, 1.0, 0.8, 0)) * 0.085, "T0"))
		return out

	def build_mesh(self):
		ob = super().build_mesh()
		me = ob.data
		V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
		vn = {}  # vertex -> its normal, where the mesh alone would give a poor one
		self.fixed, self.uv_of, self.sprite = {}, {}, {}  # vertex -> weights; its place on its feather; face -> feather
		self.rooted = {}  # vertex -> where the skin it moves with lies
		n0, kinds = len(V), []

		def put(pts, faces, kind, w=None):
			base = len(V)
			V.extend(tuple(float(x) * self.K for x in p) for p in pts)
			F.extend(tuple(base + i for i in f) for f in faces)
			kinds.extend([kind] * len(pts))
			if w is not None:
				for i in range(len(pts)):
					self.fixed[base + i] = w
			return base
		for pts, faces, kind, w in self.beak() + self.talons():
			c = pts.mean(0)
			vol = sum(np.cross(pts[f[1]] - c, pts[f[2]] - c) @ (pts[f[0]] - c) for f in faces)
			put(pts, faces if vol > 0 else [f[::-1] for f in faces], kind, w)
		pads, quills = self.wing()
		for s, sx in SIDES.items():
			side = lambda w: {b if b == "Chest" else f"Wing{s}_{b}": v for b, v in w.items() if v > 0.01}
			flip = lambda f: f if sx > 0 else f[::-1]
			for pts, faces, w in pads:
				put(pts * (sx, 1, 1), [flip(f) for f in faces], PAD, side(w))
			for (pts, nrm, faces, uv, name), w in quills:
				f0 = len(F)
				base = put(pts * (sx, 1, 1), [flip(f) for f in faces], FEATHER, side(w))
				for i in range(len(pts)):
					vn[base + i] = nrm[i] * (sx, 1, 1)
					self.uv_of[base + i] = uv[i]
				self.sprite.update({i: name for i in range(f0, len(F))})
		for p, g, w, name in self.cards():
			pts, nrm, uv = [], [], []
			for i in range(3):
				s = unit(np.cross(p[i + 1] - p[max(i - 1, 0)], g[i]))
				pts += [p[i] - s * w[i], p[i] + s * w[i]]
				nrm += [unit(g[i] - 0.3 * s), unit(g[i] + 0.3 * s)]
				uv += [(i / 3, -w[i] / w.max()), (i / 3, w[i] / w.max())]
			pts.append(p[3])
			nrm.append(g[3])
			uv.append((1, 0))
			faces = [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 6)]
			if np.cross(pts[1] - pts[0], pts[3] - pts[0]) @ g[0] < 0:
				faces = [f[::-1] for f in faces]
			f0 = len(F)
			base = put(pts, faces, FEATHER)
			for i in range(7):
				vn[base + i], self.uv_of[base + i] = nrm[i], uv[i]
				self.rooted[base + i] = (0.6 * p[0] + 0.4 * np.array(pts[i])) * self.K
			self.sprite.update({i: name for i in range(f0, len(F))})
		self.kind = np.concatenate([self.kind, np.array(kinds)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		co = np.array([v.co[:] for v in me.vertices]) / self.K  # the slit of the mouth, wide enough to be meshed, closes
		u = co[:, 2] - mouth_z(co[:, 1])
		near = (np.arange(len(co)) < len(self.kind)) & (self.kind == Z.BODY) & (co[:, 1] > CORNER - 0.02) & (np.abs(u) < 3 * SLIT) & (co[:, 2] > 3.6)
		co[near, 2] += np.sign(u[near]) * (np.maximum((np.abs(u[near]) - SLIT) * 1.5, 0.003) - np.abs(u[near]))
		me.vertices.foreach_set("co", (co * self.K).astype(np.float32).ravel())
		me.update()
		self.vn = vn
		me.calc_loop_triangles()
		count = np.bincount([self.kind[t.vertices[0]] for t in me.loop_triangles], minlength=10)
		print("triangles: skin %d, eyes %d, lids %d + %d, bill %d + %d, tongue %d, talons %d, wing pads %d, feathers %d" % tuple(count))
		return ob

	# -- texture --
	def uv_scale(self, c):
		c = c / self.K
		if c[1] > 1.55 and c[2] > 3.55:
			return 2.1
		if c[2] > 3.0 and c[1] > 0.2:
			return 1.45
		if c[1] > 0.3 and c[2] < 1.2:
			return 1.35
		return 1.15 if c[1] > 0.2 else 1.0

	def unwrap(self, ob):
		"""The skin on the lower part of the texture; every loose feather on its picture in the strip above."""
		me = ob.data
		loose = np.array([self.kind[p.vertices[0]] == FEATHER for p in me.polygons])
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		me.polygons.foreach_set("select", ~loose)
		me.update()
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_mode(type="FACE")
		bpy.ops.uv.smart_project(angle_limit=math.radians(self.UV_ANGLE), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		more = {Z.EYE: 3.4, Z.LID_UP: 2.4, Z.LID_LOW: 2.4, BILL: 2.1, JAWBILL: 1.7, TONGUE: 0.8, TALON: 1.3, PAD: 1.3}
		for p in me.polygons:
			k = self.kind[p.vertices[0]]
			s = more.get(k) or self.uv_scale(np.array(p.center[:]))
			for li in p.loop_indices:
				uv[li].uv = uv[li].uv * s
		# The islands: faces that share an edge, with the same texture coordinates on both sides of it.
		key, up = {}, list(range(len(me.polygons)))

		def top(i):
			while up[i] != i:
				up[i] = up[up[i]]
				i = up[i]
			return i
		for p in me.polygons:
			if not loose[p.index]:
				c = [(v, round(uv[li].uv[0], 5), round(uv[li].uv[1], 5)) for v, li in zip(p.vertices, p.loop_indices)]
				for e in zip(c, c[1:] + c[:1]):
					e = tuple(sorted(e))
					up[top(p.index)] = top(key.setdefault(e, p.index))
		me.calc_loop_triangles()
		tri, faces = {}, {}
		for t in me.loop_triangles:
			if not loose[t.polygon_index]:
				tri.setdefault(top(t.polygon_index), []).append([uv[li].uv[:] for li in t.loops])
		for p in me.polygons:
			if not loose[p.index]:
				faces.setdefault(top(p.index), []).append(p.index)
		names = list(tri)
		T = [np.array(tri[n], float) for n in names]
		W, H = 768, int(768 * (1 - STRIP)) - 2
		k, spots = pack(T, W, H)
		print(f"texture: {len(names)} islands, {sum(covers(t) for t in T) * k * k / (W * H):.0%} of the lower part used", flush=True)
		for n, t, (turned, x, y) in zip(names, T, spots):
			lo = t.reshape(-1, 2).min(0)
			for i in faces[n]:
				for li in me.polygons[i].loop_indices:
					q = (np.array(uv[li].uv[:]) - lo) * k
					q = q[::-1] if turned else q
					uv[li].uv = ((q[0] + x) / W, (q[1] + y) / W)
		# The shut slit behind the bill is a row of slivers with no room of their own on the texture: they take the colour of the mouth's wall.
		co = np.array([v.co[:] for v in me.vertices]) / self.K
		off = co[:, 2] - mouth_z(co[:, 1])
		slit, wall = [], []
		for p in me.polygons:
			vs = list(p.vertices)
			if self.kind[vs[0]] != Z.BODY or co[vs, 2].min() < 3.6 or np.abs(off[vs]).max() > 0.02:
				continue
			if off[vs].min() < 0 < off[vs].max():
				if co[vs, 1].min() > CORNER - 0.03:
					slit.append(p)
			elif co[vs, 1].min() > CORNER + 0.015:
				wall.append(p)
		at = np.mean([uv[li].uv[:] for li in max(wall, key=lambda p: p.area).loop_indices], 0)
		for p in slit:
			for li in p.loop_indices:
				uv[li].uv = at
		print(f"mouth: {len(slit)} slivers of the slit take the colour of its wall", flush=True)
		for p in me.polygons:
			name = self.sprite.get(p.index)
			for li, vi in zip(p.loop_indices, p.vertices):
				if name:
					row, col, wide = SPRITES[name]
					t, a = self.uv_of[vi]
					uv[li].uv = ((col + wide * (0.012 + 0.976 * t)) / 4, 1 - STRIP + STRIP * (row + 0.5 + 0.42 * a) / ROWS)

	def rasterize(self, ob, res):
		"""Where the unwrap lays a sliver of the mouth's wall over the cheek, the bigger face is painted last and wins."""
		ob.data.calc_loop_triangles()

		class Sorted:
			"""The mesh, with its triangles from small to big."""
			loop_triangles = sorted(ob.data.loop_triangles, key=lambda t: t.area)
			calc_loop_triangles = staticmethod(lambda: None)
			__getattr__ = lambda _, name: getattr(ob.data, name)
		P, N, M, K, S = super().rasterize(SimpleNamespace(data=Sorted()), res)
		M &= K != FEATHER
		M[int(res * (1 - STRIP)):] = False
		return P, N, M, K, S

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.tk = K[K != Z.EYE]
		img = super().paint_all(raster, variant)
		res = len(img)
		h = res - int(round(res * (1 - STRIP)))
		img[res - h:] = self.strip(res, h, variant)
		return img

	def regions(self, P):
		"""In pieces: at this resolution all the parts at once would fill the memory."""
		out = []
		for Q in np.array_split(P, max(1, len(P) // 150000)):
			D = np.stack([p.sdf(Q) for p in self.PARTS], 1)
			out.append(np.argmin(D, 1))
		return np.array([p.region for p in self.PARTS])[np.concatenate(out)]

	def make_texture(self, raster, variant, folder):
		"""In steps of 4 per channel, which nobody sees in fur and feathers, but the file is half as big."""
		path = super().make_texture(raster, variant, folder)
		with Image.open(path) as im:
			a = np.asarray(im.convert("RGB")).astype(int)
		Image.fromarray(np.clip(a // 4 * 4 + 2, 0, 255).astype(np.uint8)).save(path, optimize=True)
		old = bpy.data.images.get(f"{self.SPECIES}_{variant}")
		if old:
			bpy.data.images.remove(old)
		return path

	def strip(self, W, H, variant):
		"""The pictures of the single feathers: rows from below, root on the left, tip on the right."""
		C = self.COATS[variant]
		img = np.zeros((H, W, 3))
		h = H / ROWS
		for name, (row, col, wide) in SPRITES.items():
			x0, x1, y0, y1 = col * W // 4, (col + wide) * W // 4, int(round(row * h)), int(round((row + 1) * h))
			t = np.clip(((np.arange(x0, x1) + 0.5 - x0) / (x1 - x0) - 0.012) / 0.976, 0, 1)
			v = ((np.arange(y0, y1) + 0.5 - y0) / (y1 - y0) - 0.5) / 0.42
			T, A = np.meshgrid(t, v)
			t, a = T.ravel(), A.ravel()
			kind, i = name[0], int(name[1])
			long = dict(P=9.0, S=7.0, C=3.4, M=2.8, B=2.8, H=3.6, T=4.5)[kind]  # length by width
			half = np.interp(t, *zip(*OUTLINE.get(kind, ((0, 0.55), (0.33, 1), (0.67, 0.72), (1, 0)))))
			e = np.abs(a) / np.maximum(half, 0.05)  # 1 at the outline
			seed = 10.0 * sum(map(ord, name))
			nz = lambda x, y: 2 * Z.noise3(np.stack([x + seed, y + 40.0, np.full(len(x), 0.5 + seed)], 1)) - 1
			if kind == "T":  # a lock of hair
				s = 0.6 * nz(t * 5, a * 14 + 0.6 * np.sin(5 * t)) + 0.5 * nz(t * 8, a * 30)
				c = mix(np.tile(C["coat"], (len(t), 1)), C["tuft"], smoothstep(0.0, 0.35, t + 0.1 * s))
				c = c * (1 + 0.3 * s - 0.12 * smoothstep(0.6, 1, e))[:, None]
				img[y0:y1, x0:x1] = c.reshape(*T.shape, 3)
				continue
			# Barbs run from the shaft out to the tip; here and there two of them part.
			b = t * long - 0.62 * np.abs(a)
			barb = 0.4 * nz(b * 30, np.sign(a) * 3 + a * 0.8) + 0.6 * nz(b * 62, np.sign(a) * 9 + a * 1.2)
			soft = nz(t * 3, a * 1.5)
			base, edge = {"P": (C["flight"], C["covert"]), "S": (C["second"], C["covert_edge"]), "C": (C["covert"], C["covert_edge"]), "M": (C["covert"] * 0.5 + C["lesser"] * 0.5, C["covert_edge"]), "B": (C["trouser"] if i else C["plume"], C["plume_edge"]), "H": (C["hackle"], C["hackle_tip"])}[kind]
			c = np.tile(base, (len(t), 1)) * (1 + 0.05 * (i % 4 - 1.5) + 0.05 * soft)[:, None]
			if kind == "P":
				c = mix(c, C["covert"], 0.75 * smoothstep(0.42, 0.0, t + 0.12 * soft))
				c = mix(c, C["flight_tip"], 0.7 * smoothstep(0.62, 0.95, t + 0.08 * barb))
			elif kind == "S":
				c = mix(c, C["covert"], 0.55 * smoothstep(0.5, 0.05, t + 0.12 * soft))
				c = mix(c, C["flight_tip"], 0.55 * smoothstep(0.72, 0.86, t + 0.05 * barb) * smoothstep(1.0, 0.93, t + 0.04 * barb))
			elif kind == "H":
				c = mix(c * 0.72, c, smoothstep(0.0, 0.45, t))
				c = mix(c, edge, 0.85 * smoothstep(0.35, 0.95, t + 0.35 * (e - 0.6) + 0.1 * barb))
			else:
				c = mix(c, base * 0.68, 0.6 * smoothstep(0.75, 0.2, t + 0.1 * soft))
			if kind != "H":
				c = mix(c, edge, (0.3 if kind == "P" else 0.62) * smoothstep(0.7, 1.0, np.maximum(e, 0) + 0.12 * barb))
			c = c * (1 + 0.12 * barb)[:, None]
			c = c * (1 - 0.3 * smoothstep(0.25, 0.0, t) * (kind != "H") - 0.16 * smoothstep(0.35, 1.0, a) * (kind in "PSCM"))[:, None]  # the shade of the one above
			split = np.zeros(len(t))
			for k in range(dict(P=2, S=2, H=0).get(kind, 1)):
				at, sd = 0.42 + 0.17 * k + 0.05 * (i % 2), 1 if (k + i) % 2 else -1
				split = np.maximum(split, smoothstep(0.02, 0.0, np.abs(b / long + 0.62 / long * 0.5 - at)) * smoothstep(0.55, 0.95, e) * (a * sd > 0))
			c = mix(c, c * 0.45, 0.6 * split)
			shaft = smoothstep(0.075, 0.03, np.abs(a) / (1.05 - 0.6 * t)) * smoothstep(1.0, 0.9, t)
			c = mix(c, mix(edge, np.array((1.0, 0.97, 0.9)), 0.35), (0.35 if kind == "H" else 0.5) * shaft)
			c = mix(c, c * 0.7, 0.55 * smoothstep(0.05, 0.0, np.abs(a - 0.11)) * smoothstep(1, 0.85, t))
			img[y0:y1, x0:x1] = c.reshape(*T.shape, 3)
		return np.clip(img, 0, 1)

	# -- how the coat lies --
	def lie(self, P):
		"""Which way the feathers point at P (design units): back from the bill, down the neck and breast, back over the shoulders."""
		x, y, z = P.T
		rays = P - np.array((0, 2.35, 3.98))
		rays = rays / np.maximum(_len(rays), 1e-6)[:, None]
		one = lambda *v: np.tile(np.array(v, float), (len(P), 1))
		side = 0.12 * np.sign(x)
		front = smoothstep(0.85, 1.35, y - 0.25 * (z - 3.2))
		down = one(0, -0.38, -1.0)
		down[:, 0] = side
		down = mix(down, one(0, -0.02, -1.0), front)
		back = one(0, -1.0, -0.35)
		back[:, 0] = side
		out = mix(down, back, smoothstep(3.25, 2.85, z) * smoothstep(0.95, 0.5, y))
		out = mix(out, one(0, -0.22, -1.0), smoothstep(2.3, 1.9, z) * smoothstep(0.3, 0.6, y))
		return mix(rays, out, np.clip(np.maximum(smoothstep(1.62, 1.2, y), smoothstep(3.68, 3.4, z)), 0, 1))

	def fur(self, P, region):
		"""Which way the hair points behind (design units)."""
		x, y, z = P.T
		is_ = lambda *n: np.isin(region, n)
		down = smoothstep(2.75, 1.7, z)
		flow = np.stack([np.zeros(len(P)), -1 + 0.55 * down, -0.12 - 0.75 * down], 1)
		under = is_("torso") * smoothstep(1.95, 1.75, z)
		flow = mix(flow, np.array((0, -1.0, -0.35)), under)
		flow = mix(flow, np.array((0, -0.3, -1.0)), is_("leg") * smoothstep(2.1, 1.4, z))
		flow = np.where(is_("paw")[:, None], (0, 0.7, -0.7), flow)
		pts, rad, _ = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		return np.where(is_("tail", "tuft")[:, None], np.gradient(pts, axis=0)[seg], flow)

	def plume_size(self, P):
		"""How long the short feathers are: small on the face, long on breast and shoulders (design units)."""
		x, y, z = P.T
		size = np.interp(z, (1.2, 1.8, 2.4, 3.0, 3.5, 3.9), (0.24, 0.27, 0.31, 0.28, 0.2, 0.15))
		return size - 0.075 * smoothstep(1.35, 1.75, y) * smoothstep(3.45, 3.7, z)

	def feathered(self, P):
		"""1 where feathers cover the skin, 0 where only fur grows; they thin out behind the shoulders (design units)."""
		x, y, z = P.T
		return smoothstep(-0.75, 0.5, y - 0.22 * (z - 2.4) + 0.25 * (Z.noise3(P * 3.1) - 0.5))

	def shapes(self, P, N, region):
		"""What every colour shares, worked out once a body and in pieces."""
		if getattr(self, "_shapes", (0,))[0] == len(P):
			return self._shapes[1]
		me = self.ob.data
		me.calc_loop_triangles()
		V = np.array([v.co[:] for v in me.vertices]) / self.K
		tri = np.array([t.vertices[:] for t in me.loop_triangles])
		k = self.kind[tri[:, 0]]
		front = tri[(k == Z.BODY) & (V[tri].mean(1)[:, 1] > -1.1) & (V[tri].mean(1)[:, 2] > 0.95)]
		self.body_coat = Plumage(V, front, self.lie, self.plume_size, lambda P: 0.3 - 0.09 * smoothstep(3.0, 3.5, P[:, 2]))
		self.pad_coat = Plumage(V, tri[k == PAD], lambda P: np.tile((0, -1.0, -0.45), (len(P), 1)), lambda P: np.full(len(P), 0.2), lambda P: np.full(len(P), 0.3))
		out = []
		cuts = max(1, len(P) // 150000)
		for p, n, r, kind in zip(*(np.array_split(a, cuts) for a in (P, N, region, self.tk))):
			q = p / self.K
			x, y, z = q.T
			crease = self.occlusion(p, n)
			f = np.where(kind == PAD, 1.0, self.feathered(q))
			f = np.where(np.isin(r, ("leg", "paw", "tail", "tuft")) & (kind != PAD), 0, f)
			hair = flat(self.fur(q, r), n)
			hair = flat(hair + 0.5 * (Z.noise3(q * 3.1)[:, None] - 0.5) * np.cross(n, hair), n)
			st = 0.6 * strands(q, hair, 0.011, 0.15) + 0.55 * strands(q, hair, 0.026, 0.27)
			at = np.stack(clumps(q, n, hair, 0.15, 3))
			tuft = np.clip(1.7 * (at[0] - 0.42), -1, 1) * 0.8 + 0.5 * (at[1] - 0.5)
			way = self.lie(q)
			way = np.where((kind == PAD)[:, None], np.array((0, -1.0, -0.5)), way)
			way = flat(way, n)
			pl = np.zeros((6, len(q)))
			for on, coat in ((kind == PAD, self.pad_coat), ((kind != PAD) & (f > 0), self.body_coat)):
				if on.any():
					pl[:, on] = coat(q[on], n[on])
			who = pl[5].astype(int)
			mine = (kind != PAD) & (f > 0) & (who >= 0)
			f[mine] = self.feathered(self.body_coat.P[who[mine]]) * np.isin(r[mine], ("plume", "torso", "shank"))  # a feather is there as a whole or not at all
			way[mine] = flat(self.body_coat.T[who[mine]], n[mine])
			pl = pl[:5]
			barb = strands(q, flat(way + 0.55 * np.sign(pl[1])[:, None] * np.cross(n, way), n), 0.009, 0.06, 7)
			fine = strands(q, way, 0.008, 0.07, 9)
			out.append(np.stack([crease, f, st, tuft, *pl, barb, fine], 1).astype(np.float32))
		self._shapes = len(P), np.concatenate(out)
		return self._shapes[1]

	def paint(self, P, N, region, variant):
		crease, f, st, tuft, t, across, own, edge, shade, barb, fine = self.shapes(P, N, region).T
		C, kind = self.COATS[variant], self.tk
		P = P / self.K
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		S = np.stack([ax, y, z], 1)
		is_ = lambda *r: np.isin(region, r)
		tile = lambda c: np.tile(c, (len(P), 1))
		rag = 0.05 * st + 0.03 * tuft
		slow = Z.noise3(P * 1.7) - 0.5
		# -- the lion --
		leg, tail, body = is_("leg", "paw"), is_("tail", "tuft"), is_("torso")
		pts, rad, L = self.tail()
		_, seg, u = sd_polyline(P, pts, rad)
		s = L[seg] + (L[np.minimum(seg + 1, len(L) - 1)] - L[seg]) * u + 0.02 * st
		root = tail * smoothstep(0.32, 0.05, s)  # the colour of the back runs out on the tail
		col = tile(C["coat"])
		col = mix(col, C["back"], np.clip(0.75 * smoothstep(2.2, 2.95, z + 0.5 * slow + rag) * smoothstep(-0.1, 0.8, nz) * np.maximum(body, root), 0, 1))
		col = mix(col, C["back"], 0.3 * smoothstep(0.0, 0.35, slow) * np.maximum(body | leg, root))
		pale = 0.85 * smoothstep(2.0, 1.65, z + rag) * smoothstep(0.2, -0.5, nz) * body
		pale = np.maximum(pale, 0.65 * leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, 0.35 * (region == "leg") * smoothstep(1.0, 0.4, z))
		col = mix(col, C["pale"], np.clip(pale, 0, 1))
		col = mix(col, C["tuft"], 0.9 * tail * smoothstep(0.76, 0.88, s))
		col = mix(col, C["paw"], 0.7 * (region == "paw") * smoothstep(0.35, 0.15, z))
		A = self.CAT
		for i in (-1, 0, 1):
			g, r = A["back"]["ground"], A["back_paw"]
			gap = smoothstep(0.016, 0.005, np.abs(ax - A["x"] - i * A["toe"] * r[0] / A["front_paw"][0])) * smoothstep(g + 0.18, g + 0.26, y) * smoothstep(g + 0.52, g + 0.47, y)
			col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.26))
		col = col * ((1 + 0.12 * st + 0.065 * tuft * (region != "paw")) * (1 + 0.1 * slow))[:, None]
		col = mix(col, np.minimum(col * 1.1 + 0.05, 1), 0.5 * np.clip(0.4 * tuft + 0.6 * st, 0, 1))
		# -- the eagle: every feather darker at its root, with a pale edge, a fine shaft and the shade of the one above --
		pad = kind == PAD
		neck = smoothstep(2.75, 3.2, z - 0.35 * np.clip(y - 1.0, 0, 1)) * ~pad  # the golden hackles, not on the throat
		gold = neck * np.clip(smoothstep(1.62, 1.1, y - 0.12 * (z - 3.6) + 0.25 * (own - 0.5)), 0, 1)
		fc = mix(tile(C["plume"]), C["hackle"], gold)
		fe = mix(tile(C["plume_edge"]), C["hackle_tip"], gold)
		leg_f = smoothstep(2.0, 1.6, z) * is_("plume")
		fc, fe = mix(fc, C["trouser"], leg_f), mix(fe, C["plume_edge"], leg_f)
		fc, fe = np.where(pad[:, None], C["lesser"], fc), np.where(pad[:, None], C["covert_edge"], fe)
		head = smoothstep(1.3, 1.62, y + 0.1 * (own - 0.5)) * smoothstep(3.42, 3.6, z)
		fc = mix(fc, C["crown"], 0.85 * head)
		fe = mix(fe, C["crown"] * 1.25, 0.7 * head)
		c = fc * (0.9 + 0.22 * own)[:, None]
		c = mix(c * 0.74, c, smoothstep(0.35, 0.8, t))
		rim = smoothstep(0.085, 0.015, edge) * smoothstep(0.35, 0.75, t)
		c = mix(c, fe, np.where(head > 0.5, 0.3, 0.55) * rim)
		c = mix(c, fe, 0.3 * smoothstep(0.12, 0.04, np.abs(across)) * smoothstep(0.35, 0.6, t) * smoothstep(0.98, 0.9, t) * (head < 0.5))
		c = c * (1 + 0.1 * barb * (head < 0.5) + 0.13 * fine * (0.4 + 0.6 * head))[:, None]
		c = c * (1 - 0.42 * shade * (1 - 0.35 * head))[:, None]
		# Behind the shoulders each feather is there or not, and those left take on the colour of the coat.
		# The hair between them darkens towards the feathers, and their edges fray into it, so that no line shows where one coat ends.
		few = smoothstep(0.95, 0.35, f)
		near = smoothstep(0.0, 0.75, self.feathered(P) + 0.1 * st) * body
		col = mix(col, (mix(C["plume"], C["plume_edge"], 0.3) * (1 + 0.16 * st + 0.08 * tuft)[:, None]), 0.8 * near)
		there = smoothstep(-0.12, 0.12, f - (0.08 + 0.84 * own)) * np.where(f > 0.95, 1, smoothstep(0.0, 0.03 + 0.13 * few, edge + 0.05 * few * st)) * (t >= 0) + (t < 0) * (f > 0.95)
		there = there * (1 - few * (1 - 0.85 * smoothstep(0.15, 0.75, t + 0.15 * st)))
		c = mix(c, col, 0.7 * smoothstep(0.95, 0.1, f))
		col = mix(col, c, there)
		# -- the face: grey, bristly lores, a pale line on the brow, dark behind the eye --
		face = is_("plume") & (y > 1.45) & (z > 3.5) & (kind == Z.BODY)
		lore = np.exp(-(((y - 1.97) / 0.12) ** 2 + ((z - 3.98) / 0.1) ** 2)) * face
		col = mix(col, C["lore"] * (1 + 0.2 * fine)[:, None], np.clip(0.95 * lore, 0, 1))
		for e in self.eyes.values():
			q = (P * self.K - e["c"]) / e["r"]
			d = _len(q)
			over = np.where(d < 2.4, self.opening(q, e)[2], 9)
			back = -q @ e["s"] * np.sign(e["s"][1])  # behind the eye
			col = mix(col, C["crown"] * 0.45, 0.7 * smoothstep(0.75, 0.2, over) * face)
			col = mix(col, C["crown"] * 0.55, 0.55 * smoothstep(0.35, 0.0, np.abs(q @ e["u"] + 0.1 * back)) * smoothstep(0.5, 0.9, back) * smoothstep(2.9, 1.4, back) * (x * e["sx"] > 0) * face)
			col = mix(col, C["lidring"], 0.75 * smoothstep(0.13, 0.07, over) * smoothstep(0.35, 0.0, q @ e["u"]) * face)
		a, b = np.array((0.17, 1.99, 4.15)), np.array((0.31, 1.7, 4.21))
		u = seg_t(S, a, b)
		col = mix(col, C["brow"], 0.32 * smoothstep(0.04, 0.0, _len(S - (a + u[:, None] * (b - a))) + 0.02 * fine) * smoothstep(1.02, 0.7, u) * face)
		chin = face * smoothstep(0.0, 0.05, mouth_z(y) - z) * smoothstep(1.65, 1.95, y)
		col = mix(col, C["lore"] * 0.8, 0.5 * chin)
		# -- shank and toes: smooth yellow skin with a few broad plates in front --
		F = A["front"]
		sk = tile(C["leg"]) * (1 + 0.1 * slow + 0.045 * fine)[:, None]
		yc = np.interp(z, (F["foot"][1], F["joint"][1]), (F["foot"][0], F["joint"][0]))
		plate = (z + 0.05 * np.abs(ax - A["x"]) / 0.1) / 0.135
		w = np.abs((plate % 1) - 0.5) * 2  # 1 on the border
		on = smoothstep(-0.01, 0.04, y - yc) * smoothstep(0.24, 0.3, z)
		ends, lit = smoothstep(0.86, 0.97, w) * on, smoothstep(0.55, 0.8, w) * smoothstep(0.95, 0.85, w) * on
		for turn, L_, r in self.TOES:
			p = self.toe(1, turn, L_)
			d = unit((p[2] - p[0]) * (1, 1, 0))
			q = S - p[0]
			along, off = q @ d, np.abs(q @ np.array((d[1], -d[0], 0)))
			mine = (z < 0.24) * smoothstep(0.1, 0.08, off) * (along > 0.07) * smoothstep(-0.2, 0.2, nz)
			w = np.abs((along / 0.085) % 1 - 0.5) * 2
			ends = np.maximum(ends, 0.85 * smoothstep(0.84, 0.97, w) * mine)
			lit = np.maximum(lit, smoothstep(0.5, 0.75, w) * smoothstep(0.93, 0.83, w) * mine)
		sk = mix(sk, C["leg"] * 0.62, 0.6 * ends)
		sk = mix(sk, np.minimum(C["leg"] * 1.12 + 0.05, 1), 0.4 * lit)
		sk = mix(sk, C["leg"] * 0.6, 0.45 * smoothstep(0.0, -0.8, nz))
		shank = smoothstep(1.02, 0.94, z + 0.05 * (own - 0.5) + 0.04 * fine) * is_("shank")
		shank = np.where(is_("shank") & (z < 0.85), 1, shank)
		trim = is_("plume") & (z < 1.3) & (y > 0.3)
		col = mix(col, sk, shank)
		col = mix(col, C["trouser"] * (0.92 + 0.15 * fine)[:, None], 0.35 * trim)
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		col = col * (light * (1 - np.where(pad, 0.1, 0.42) * crease))[:, None]
		# -- the walls of the mouth behind the bill --
		inside = (kind == Z.BODY) & (np.abs(z - mouth_z(y)) < 0.02) & (y > CORNER + 0.01) & (z > 3.6)
		inside &= (np.abs(N[:, 2]) > 0.5) | (np.abs(z - mouth_z(y)) < 0.012)  # and the skin that stretches between the gapes
		col = np.where(inside[:, None], C["mouth"], col)
		# -- the bill: yellow cere with a slit of a nostril, blue-grey horn, black at the hook --
		px_, pz = 805 - (2.5 - y) / PX, 155 + (4.35 - z) / PX  # back in the photo's pixels
		up, low = kind == BILL, kind == JAWBILL
		b = up | low
		grain = Z.noise3(np.stack([x * 30, y * 9, z * 9], 1)) - 0.5
		horn = mix(tile(C["bill"]), C["bill_tip"], smoothstep(735, 795, px_ + 0.35 * (pz - 330) + 16 * grain) * up + smoothstep(705, 765, px_) * low)
		horn = mix(horn, np.minimum(C["bill"] * 1.25 + 0.08, 1), 0.5 * up * smoothstep(735, 705, px_) * smoothstep(330, 290, pz))
		horn = horn * (1 + 0.12 * grain)[:, None]
		ce = tile(C["cere"]) * (1 + 0.1 * grain)[:, None]
		ce = mix(ce, C["gape"], np.maximum(smoothstep(345, 362, pz), low))
		border = np.interp(pz, (262, 285, 320, 350, 372, 384, 430), (694, 700, 698, 682, 655, 648, 640))
		hc = mix(ce, horn, smoothstep(-3, 3, px_ - border + 4 * grain))
		hc = mix(hc, hc * 0.72, 0.6 * smoothstep(6, 1, np.abs(px_ - border)) * up)
		a, d2 = np.array((666.0, 322.0)), np.array((682.0, 307.0))
		q = np.stack([px_, pz], 1)
		u = np.clip((q - a) @ (d2 - a) / ((d2 - a) @ (d2 - a)), 0, 1)
		gap = _len(q - a - u[:, None] * (d2 - a))
		hc = mix(hc, C["cere"] * 1.12, 0.5 * smoothstep(13, 8, gap) * up)
		hc = mix(hc, rgb(38, 26, 20), smoothstep(4.6, 2.8, gap) * up * (ax > 0.03))
		half = np.interp(px_, (612, 675, 703, 736, 757, 767, 771), (0.12, 0.11, 0.098, 0.082, 0.062, 0.044, 0.026))
		roof = (up & (nz < -0.25) & (N[:, 1] < 0.3) & (ax < 0.8 * half) & (pz > 345) & (px_ > 600) & (px_ < 762)) | (low & (nz > 0.3) & (px_ > 612) & (ax < 0.76 * half))
		hc = np.where(roof[:, None], mix(C["mouth"], C["bill_tip"], 0.3 * smoothstep(700, 760, px_)), hc)
		hc = hc * (0.96 + 0.09 * smoothstep(-0.3, 0.9, nz) - 0.12 * smoothstep(0.0, -0.8, nz))[:, None]
		col = np.where(b[:, None], hc, col)
		col = np.where((kind == TONGUE)[:, None], C["tongue"] * (0.8 + 0.25 * smoothstep(1.9, 2.25, y))[:, None], col)
		claw = C["talon"] * (0.8 + 0.5 * smoothstep(0.0, 0.9, nz))[:, None] + 0.1 * smoothstep(0.6, 0.95, nz)[:, None]
		return np.where((kind == TALON)[:, None], claw, col)

	# -- the eye --
	def opening(self, q, e):
		"""(back, up, over) of points q round the eye, in eye radii; over: how far outside the opening between the lids (< 0: inside).
		Round, but cut off above by the brow, which hangs lower towards the bill."""
		s = -(q @ e["s"]) * np.sign(e["s"][1])
		u = q @ e["u"]
		return s, u, np.maximum(np.hypot(s, u + 0.03) - 0.66, u - 0.28 - 0.24 * s)

	def paint_kit_ball(self, col, p, k, m, e, L):
		q = p[m] - e["c"]
		q = q / _len(q)[:, None]
		s, u, over = self.opening(q, e)
		d = np.hypot(s, u)
		ang = np.arctan2(u, s)
		iris = L["iris"] * (1.0 - 0.62 * smoothstep(-0.12, 0.34, u - 0.2 * s) + 0.22 * smoothstep(-0.05, -0.5, u))[:, None]
		iris = iris * (1 + 0.09 * np.sin(23 * ang) * smoothstep(0.28, 0.42, d) + 0.06 * np.sin(41 * ang + 1))[:, None]
		iris = mix(iris, L["iris"] * 0.4, smoothstep(0.5, 0.64, d))
		c = mix(iris, rgb(14, 11, 12), smoothstep(0.305, 0.265, d))
		c = mix(c, rgb(252, 251, 246), smoothstep(0.095, 0.06, np.hypot(s + 0.16, u - 0.17)))
		c = mix(c, rgb(20, 15, 14), smoothstep(-0.05, 0.0, over))
		around = np.nonzero((k == Z.BODY) & (_len(p - e["c"]) < 2 * e["r"]) & (_len(p - e["c"]) > e["r"]))[0]
		skin = around[self.opening((p[around] - e["c"]) / e["r"], e)[2] > 0.25]
		ring = L["lidring"]
		far = np.nonzero(over > 0.05)[0]
		for i in range(0, len(far), 256):
			j = far[i:i + 256]
			near = np.argpartition(_len((e["c"] + 1.05 * e["r"] * q[j])[:, None] - p[skin][None]), 16, 1)[:, :16]
			c[j] = mix(c[j], mix(np.tile(ring, (len(j), 1)), col[skin[near]].mean(1), np.maximum(smoothstep(0.09, 0.15, over[j]), 0.8 * smoothstep(-0.05, 0.3, u[j]))), smoothstep(0.05, 0.09, over[j]))
		col[m] = np.where((q @ e["f"] > 0)[:, None], c, L["ball"])

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=17, ring=self.IRIS, ball=rgb(24, 18, 18), lid=0.9, lidring=C["lidring"], lid_rgb=C["crown"] * 0.8 + C["lore"] * 0.2)

	COMMON = dict(cere=rgb(216, 176, 92), gape=rgb(222, 168, 62), bill=rgb(140, 143, 146), bill_tip=rgb(44, 43, 46), leg=rgb(222, 156, 44), talon=rgb(36, 32, 32), iris=rgb(196, 102, 22),
		lidring=rgb(172, 138, 86), mouth=rgb(150, 70, 74), tongue=rgb(214, 122, 124))
	COATS = {
		"Tawny": dict(COMMON, coat=rgb(222, 164, 84), back=rgb(190, 126, 56), pale=rgb(246, 220, 164), paw=rgb(236, 192, 124), tuft=rgb(112, 62, 30),
			plume=rgb(160, 98, 44), plume_edge=rgb(230, 172, 88), trouser=rgb(188, 124, 58), hackle=rgb(214, 146, 52), hackle_tip=rgb(255, 216, 118), crown=rgb(168, 106, 50), lore=rgb(168, 146, 112), brow=rgb(240, 206, 140),
			lesser=rgb(176, 110, 48), covert=rgb(150, 90, 40), covert_edge=rgb(240, 190, 100), second=rgb(112, 68, 36), flight=rgb(84, 52, 32), flight_tip=rgb(50, 33, 26)),
		"White": dict(COMMON, coat=rgb(222, 202, 168), back=rgb(198, 172, 134), pale=rgb(242, 230, 206), paw=rgb(228, 210, 178), tuft=rgb(172, 130, 78),
			plume=rgb(212, 194, 166), plume_edge=rgb(255, 252, 244), trouser=rgb(220, 204, 176), hackle=rgb(230, 200, 148), hackle_tip=rgb(255, 242, 212), crown=rgb(218, 200, 172), lore=rgb(196, 188, 176), brow=rgb(255, 252, 244),
			lesser=rgb(210, 190, 160), covert=rgb(196, 174, 144), covert_edge=rgb(255, 251, 242), second=rgb(188, 176, 160), flight=rgb(150, 142, 136), flight_tip=rgb(104, 100, 102), iris=rgb(200, 112, 32), lidring=rgb(206, 170, 104)),
		"Bronze": dict(COMMON, coat=rgb(126, 84, 52), back=rgb(88, 56, 38), pale=rgb(178, 130, 86), paw=rgb(142, 98, 62), tuft=rgb(42, 28, 24),
			plume=rgb(80, 54, 40), plume_edge=rgb(150, 104, 64), trouser=rgb(98, 66, 44), hackle=rgb(150, 92, 44), hackle_tip=rgb(222, 158, 82), crown=rgb(86, 58, 42), lore=rgb(128, 116, 104), brow=rgb(180, 140, 94),
			lesser=rgb(92, 62, 44), covert=rgb(74, 50, 38), covert_edge=rgb(166, 118, 72), second=rgb(56, 40, 34), flight=rgb(46, 34, 31), flight_tip=rgb(28, 23, 24)),
		"Russet": dict(COMMON, coat=rgb(200, 104, 52), back=rgb(158, 70, 36), pale=rgb(244, 196, 138), paw=rgb(214, 134, 78), tuft=rgb(90, 34, 24),
			plume=rgb(150, 60, 34), plume_edge=rgb(232, 148, 72), trouser=rgb(172, 80, 42), hackle=rgb(216, 122, 40), hackle_tip=rgb(255, 204, 104), crown=rgb(160, 72, 40), lore=rgb(172, 140, 116), brow=rgb(240, 186, 122),
			lesser=rgb(170, 74, 38), covert=rgb(138, 54, 32), covert_edge=rgb(244, 172, 84), second=rgb(100, 40, 30), flight=rgb(74, 34, 28), flight_tip=rgb(46, 25, 24)),
	}

	# -- tufts of fur and small feathers --
	def fur_sites(self, P, N):
		region = self.regions(P)
		q = P / self.K
		x, y, z = q.T
		on = lambda *r: np.isin(region, r)
		body, leg = on("torso"), on("leg")
		low = body * smoothstep(2.0, 1.65, z) * smoothstep(0.2, -0.4, N[:, 2])
		rear = leg * smoothstep(0.2, 0.7, -N[:, 1])
		self.soft_at = np.maximum(low, 0.8 * rear)
		chance = np.where(body, 0.42, np.where(leg, 0.4, np.where(on("tail"), 0.35, 0)))
		chance = np.maximum(chance, np.maximum(0.9 * low, 0.9 * rear)) * smoothstep(0.62, 0.9, z) * smoothstep(0.55, -0.35, y)
		wing = (np.abs(x) > 0.25) & (z > 2.5) & (y > -1.3)  # under the wing nobody sees them
		return np.where(wing, 0, chance), (0.16 + 0.07 * self.soft_at) * self.K, self.fur(q, region)

	def plume_sites(self, P, N):
		region = self.regions(P)
		q = P / self.K
		x, y, z = q.T
		on = np.isin(region, ("plume", "torso")) & (z > 0.92) & (z < 3.35) & (y > -0.35)
		breast = smoothstep(1.1, 1.4, y) * smoothstep(1.7, 1.9, z)
		pants = smoothstep(1.9, 1.5, z) * smoothstep(0.2, -0.5, N[:, 1])
		self.soft_at = np.maximum(0.9 * pants, 0.35 * breast)
		chance = on * np.clip(0.25 + 0.4 * breast + pants, 0, 1) * smoothstep(-0.4, 0.5, y)
		wing = ((np.abs(x) > 0.3) & (z > 2.35) & (y < 0.98)) | ((z > 2.6) & (y < 0.7))  # and on the fur of the back single ones look lost
		return np.where(wing, 0, chance), (0.24 + 0.1 * pants) * self.K, self.lie(q)

	def make_material(self, path):
		me = self.ob.data
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons if self.kind[p.vertices[0]] == Z.BODY])
		root = np.array([v.co[:] for v in me.vertices])
		for i, p in self.rooted.items():
			root[i] = p
		self.ranges = []
		for count, sites, shape in ((self.PLUMES, self.plume_sites, dict(width=0.38, lift=0.16, gap=0.5, seed=5)), (self.TUFTS, self.fur_sites, dict(width=0.27, lift=0.2, gap=0.33, seed=3))):
			n0 = len(me.vertices)
			me, at = grow(me, self.kind == Z.BODY, count, sites, stray=0.1, soft=0.95, blade=True, **shape)
			at = np.array(at)[n0:]
			nrm = np.array([skin.find_nearest(p)[1][:] for p in at[::4]])
			sites(at[::4], nrm)
			for j, rise in enumerate(0.07 + 0.13 * self.soft_at):
				i = n0 + 4 * j
				v = [me.vertices[i + n] for n in range(4)]
				long = (v[3].co - Vector(at[4 * j])).length
				for w, h in ((v[0], 0.3 * rise * long), (v[1], 0.3 * rise * long), (v[3], rise * long)):
					p, n, _, _ = skin.find_nearest(w.co)
					w.co = p + n * h
				for n in range(4):
					self.vn[i + n] = np.array(skin.find_nearest(v[n].co)[1])
			more = len(me.vertices) - n0
			own = np.array([skin.find_nearest(v.co)[0][:] for v in list(me.vertices)[n0:]])
			root = np.concatenate([root, own])
			self.kind = np.concatenate([self.kind, np.full(more, Z.BODY + 100)])
			self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
			if sites == self.plume_sites:  # these wear pictures of single feathers too
				uv = me.uv_layers.active.data
				for p in list(me.polygons)[-2 * (more // 4):]:
					row, col, wide = SPRITES["B1" if root[p.vertices[0], 2] < 1.75 * self.K else "B0"]
					for li, vi in zip(p.loop_indices, p.vertices):
						u, a = ((0.38, -0.95), (0.38, 0.95), (0, 0), (1, 0))[(vi - n0) % 4]
						uv[li].uv = ((col + wide * (0.012 + 0.976 * u)) / 4, 1 - STRIP + STRIP * (row + 0.5 + 0.42 * a) / ROWS)
		self.kind[self.kind >= 100] = Z.BODY
		self.root_at = root
		self.ob.data = me
		return super().make_material(path)

	def skin(self, ob, arm):
		me = ob.data
		kind = self.kind.copy()
		self.kind[self.kind >= BILL] = Z.BODY
		at = np.array([v.co[:] for v in me.vertices])
		me.vertices.foreach_set("co", self.root_at.astype(np.float32).ravel())
		Z.Animal.skin(self, ob, arm)
		me.vertices.foreach_set("co", at.astype(np.float32).ravel())
		self.kind = kind
		for i, w in self.fixed.items():
			for g in [g.group for g in me.vertices[i].groups]:
				ob.vertex_groups[g].remove([i])
			for b, v in w.items():
				ob.vertex_groups[b].add([i], float(v), "REPLACE")
		me.update()
		N = np.array([v.normal[:] for v in me.vertices])
		for i, n in self.vn.items():
			N[i] = unit(n)
		me.normals_split_custom_set_from_vertices([tuple(n) for n in N])

	# -- clips --
	def wings(self, b, open_=0.0, roll=0.0, pitch=0.0, sweep=0.0, beat=0.0, spread=1.0):
		"""Both wings: open_ 0 folded to 1 wide open and up; roll: how far they lean out (degrees); pitch: the folded wing's tail end up (-)
		or down; sweep: its tail end turned in towards the back (-: out, clear of the haunches); beat: a stroke downwards; spread: how far the primaries fan."""
		o = open_
		U, L, H = (OPEN[n] * o for n in ("Upper", "Lower", "Hand"))
		H = L + (H - L) * spread
		for s, sx in SIDES.items():
			b[f"Wing{s}_Upper"] = (Rz(-sx * sweep) @ Ry(sx * (roll + beat)) @ Rx(U + pitch), None)
			b[f"Wing{s}_Lower"] = (Ry(sx * 0.25 * beat) @ Rx(L - U), None)
			b[f"Wing{s}_Hand"] = (Ry(sx * 0.35 * beat) @ Rx(H - L), None)
			for i in range(1, 4):
				b[f"Wing{s}_Fan{i}"] = (Ry(sx * 0.35 * beat * i / 4) @ Rx((H - L) * i / 4), None)

	def gait_body(self, clip, t):
		out = super().gait_body(clip, t)
		out = {b: v for b, v in out.items() if not b.startswith(("Ear", "Tail", "Jaw"))}
		G = self.GAIT[clip]
		ph = G["phase"]
		lag = lambda at, n=1: math.cos(TAU * n * (t - at))
		hips = out["Hips"][0]
		chest = hips @ out["Spine"][0] @ out["Chest"][0]
		pitch = cat_legs.wave(t, *G["body"]["pelvis"])
		tilt = math.degrees(math.atan2((chest @ Vector((0, 1, 0))).z, 1))
		# The head stays level and nearly still over the moving chest, as a bird's does.
		lean = dict(Walk=-4, Run=-26, Flee=-36)[clip]
		nod = dict(Walk=2.0 * lag(0.1, 2), Run=3 * lag(0.4), Flee=3 * lag(0.4))[clip]
		W1, W2, Wh = Rx(0.6 * lean + 0.35 * tilt + 0.5 * nod), Rx(lean + nod), Rx(0.12 * lean + 0.5 * nod)
		out["Neck"] = (chest.inverted() @ W1, None)
		out["Neck2"] = (W1.inverted() @ W2, None)
		out["Head"] = (W2.inverted() @ Wh, None)
		if clip == "Walk":
			a = ph["BR"] + 0.22
			out.update(self.tail_pose([d + e for d, e in zip(self.down0, (lag(0.1, 2), 1.5 * lag(0.2, 2), 2 * lag(0.3, 2), 3 * lag(0.4, 2), 4 * lag(0.5, 2)))],
				[3 * lag(a), 4 * lag(a + 0.1), 6 * lag(a + 0.2), 9 * lag(a + 0.3), 12 * lag(a + 0.4)], pitch))
			self.wings(out, 0.012 + 0.012 * lag(0.3, 2), 1.5 + 1.0 * lag(0.3, 2), pitch=-0.8 + 0.6 * lag(0.2, 2), sweep=-6)
		else:
			fast = clip == "Flee"
			w = 1.0 if fast else 0.75
			base = [16, 24, 18, 6, -8] if fast else [28, 36, 26, 8, -12]
			out.update(self.tail_pose([d + w * (7 + 2 * i) * lag(0.12 + 0.11 * i) for i, d in enumerate(base)], [w * (2 + 2 * i) * math.sin(TAU * (t - 0.09 * i)) for i in range(5)], pitch))
			# Lifted off the back; the tips keep clear of the rump as the spine bends.
			self.wings(out, (0.13 if fast else 0.09) + 0.03 * lag(0.15), (9 if fast else 6) + 4 * lag(0.15), pitch=-7 - 3 * lag(0.44) - 0.5 * max(0, tilt - pitch), sweep=-6)
			out["Jaw"] = (Rx(-9 - 3 * lag(0.3) if fast else -3), None)
		return out

	def body(self, clip, t, f):
		if clip in self.GAIT:
			return self.gait_body(clip, t)
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z)) * k
		q = lambda *p: spline(f, p)
		R0 = self.down0

		def tail(downs, yaws, pitch=0.0):
			b.update(self.tail_pose(downs, yaws, pitch))
		if clip == "Idle":
			# It stands tall; the head turns in quick, short moves and holds still between them, as an eagle's does. A shrug of the wings.
			br = s(2)
			look = q((0, 0), (14, 0), (18, 9), (34, 9), (39, -17), (58, -17), (63, 0), (72, 0))
			cock = q((0, 0), (39, 0), (44, 8), (54, 8), (60, 0), (72, 0))
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.7 * br), v(0, 0, 0.013 * br))
			b["Neck"] = (Rz(0.3 * look) @ Rx(-0.6 * br), None)
			b["Neck2"] = (Rz(0.35 * look), None)
			b["Head"] = (Rz(0.55 * look) @ Ry(cock) @ Rx(0.8 * br), None)
			shrug = pulse(t, 0.9, 0.09)
			self.wings(b, 0.05 * shrug, 0.8 * (1 + br) + 7 * shrug, pitch=-0.5 * (1 + br) - 4 * shrug)
			flick = pulse(t, 0.5, 0.1) - 0.7 * pulse(t, 0.6, 0.09)
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * math.cos(TAU * t)
			tail([d + a * flick for d, a in zip(R0, (0, -1, -3, -6, -14))], [4 * s(1), 5 * lag(0.08), 7 * lag(0.16), 9 * lag(0.24) + 8 * flick, 11 * lag(0.32) + 18 * flick])
		elif clip == "Graze":
			# Food on the ground, held under one foot: three pulls, each with a twist of the head, then it gulps and looks for more.
			tear = pulse(t, 0.2, 0.09) + pulse(t, 0.42, 0.09) + pulse(t, 0.64, 0.09)
			bite = pulse(t, 0.1, 0.06) + pulse(t, 0.32, 0.06) + pulse(t, 0.54, 0.06)
			gulp = pulse(t, 0.86, 0.12)
			side = pulse(t, 0.2, 0.09) - pulse(t, 0.42, 0.09) + pulse(t, 0.64, 0.09)
			up = tear * 0.16 + gulp * 0.32
			b["Hips"] = (Rx(-9), v(0, 0, 0.0))
			b["Spine"] = (Rx(-8 + 0.5 * s(2)), None)
			b["Chest"] = (Rx(-13 + 5 * up), v(0, -0.02, -0.2))
			b["Neck"] = (Rz(3 * s(1) + 5 * side) @ Rx(-50 + 26 * up), None)
			b["Neck2"] = (Rz(4 * side) @ Rx(-44 + 34 * up), None)
			b["Head"] = (Rz(6 * side) @ Ry(16 * side) @ Rx(46 - 14 * up), None)
			b["Jaw"] = (Rx(-15 * bite - 9 * pulse(t, 0.8, 0.05) - 9 * pulse(t, 0.9, 0.05)), None)
			# The wings stay folded along the back, however far the breast tips down between them.
			self.wings(b, 0.02 * tear, 7 + 3 * tear, pitch=9 - 3 * up - 2 * tear, sweep=-7)
			tail([d + e for d, e in zip(R0, (0, 0, -2, -4, -6 + 4 * s(2, -0.2)))], [3 * s(1), 5 * s(1, -0.08), 7 * s(1, -0.16), 10 * s(1, -0.24), 13 * s(1, -0.32)], -9)
		elif clip == "Startle":
			# A crouch, then it rears on its hind legs with both wings open, screeches, and comes down again.
			up = q((0, 0), (5, -0.12), (13, 0.93), (18, 1), (27, 0.96), (35, 0.1), (38, -0.05), (42, 0))
			wing = q((0, 0), (5, 0.03), (14, 0.95), (19, 1), (27, 0.93), (36, 0.12), (42, 0))
			cry = q((0, 0), (11, 0), (16, 1), (26, 0.95), (31, 0.1), (42, 0))
			shake = cry * math.sin(TAU * f / 5)
			hips = 34 * up
			b["Hips"] = (Rx(hips), v(0, -0.2 * up, q((0, 0), (5, -0.16), (13, 0.0), (20, -0.02), (27, -0.02), (36, -0.14), (42, 0))))
			b["Spine"] = (Rx(7 * up), None)
			b["Chest"] = (Rx(7 * up), None)
			b["Neck"] = (Rx(-17 * up), None)
			b["Neck2"] = (Rx(-14 * up + 7 * cry), v(0, 0.05 * cry, 0))
			b["Head"] = (Rz(1.5 * shake) @ Ry(2 * shake) @ Rx(-14 * up + 15 * cry), None)
			b["Jaw"] = (Rx(-25 * cry - 1.5 * shake), None)
			beat = 9 * cry * math.sin(TAU * (f - 14) / 9)
			self.wings(b, wing, 38 * wing, pitch=-8 * pulse(min(f / 42, 1), 0.88, 0.1), sweep=-14 * wing, beat=beat)
			tail([d + (g - d) * max(0, up) for d, g in zip(R0, (38, 50, 46, 22, -14))], [3 * shake, 4 * shake, 6 * shake, 8 * shake, 10 * shake], hips)
		elif clip == "Struggle":
			# Rears against the rope, beats its half open wings and strikes with the talons.
			pull = 0.5 + 0.5 * s(2, 0.05)
			up = 17 + 10 * pull
			tw = 7 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.62), v(0.04 * s(1), -0.04 - 0.16 * pull, -0.14 + 0.07 * pull))
			b["Spine"] = (Rz(-tw) @ Ry(4 * s(1, 0.1)) @ Rx(up * 0.28), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(6 * s(1, 0.15)) @ Rx(up * 0.14), None)
			b["Neck"] = (Rz(9 * s(1, 0.35)) @ Rx(-13 + 7 * pull), None)
			b["Neck2"] = (Rz(8 * s(1, 0.3)) @ Rx(-10 + 6 * pull), None)
			b["Head"] = (Rz(13 * s(1, 0.25)) @ Ry(-11 * s(1, 0.25)) @ Rx(3 + 9 * s(2, -0.07)), None)
			b["Jaw"] = (Rx(-12 - 7 * pull), None)
			self.wings(b, 0.6 + 0.1 * s(2, 0.2), 30 + 6 * s(2, 0.2), sweep=-17, beat=17 * s(2, 0.05))
			tail([32, 42, 38, 18, -14], [9 * s(2), 10 * s(2, -0.09), 13 * s(2, -0.18), 17 * s(2, -0.27), 21 * s(2, -0.36)], up * 0.62)
		elif clip == "Exhausted":
			# Open-billed breaths that lift the whole ribcage; head, wings and tail hang.
			br = s(4) + 0.2 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(2.2 * sway) @ Rx(1), v(0.03 * sway, 0, -0.17 + 0.016 * br))
			b["Spine"] = (Rx(-3 + 1.6 * br), v(0, 0, 0.026 * br))
			b["Chest"] = (Ry(-1 * sway) @ Rx(-5 + 1.5 * br), v(0, 0, -0.09 + 0.032 * br))
			b["Neck"] = (Rz(3 * s(1, -0.07)) @ Rx(-35 + 2 * s(4, -0.12)), None)
			b["Neck2"] = (Rz(2 * s(1, -0.1)) @ Rx(-24 + 2 * s(4, -0.15)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(34 + 3 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-12 - 3 * s(4, -0.1)), None)
			self.wings(b, 0.015, 7 + 1.5 * br, pitch=1 + 0.8 * br, sweep=-6)
			tail([62, 74, 70, 44, 14], [sway, 2 * s(1, -0.06), 3 * s(1, -0.12), 5 * s(1, -0.18), 6 * s(1, -0.24)], 1)
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		k = self.K
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle" and leg["front"]:
			up = spline(f, [(0, 0), (6, 0), (13, 1), (27, 1), (34, 0), (42, 0)])
			paw = 0.12 * math.sin(TAU * f / 14 + (0 if key == "FL" else 2.2)) * up
			return self.air_follow(P, leg, dy=(-0.1 + paw) * k * up, dz=(0.38 + paw) * k * up, pitch=-28, blend=0.35 * k)
		if clip == "Struggle" and leg["front"]:
			w = 0.5 + 0.5 * math.sin(TAU * (t + (0.1 if key == "FL" else 0.6)))
			return self.air_follow(P, leg, dy=(0.0 + 0.6 * w) * k, dz=(0.35 + 0.55 * w) * k, dx=-side * 0.1 * w * k, pitch=-40 + 62 * w, blend=0.05 * k)
		return None


if __name__ == "__main__":
	main(Griffin)
