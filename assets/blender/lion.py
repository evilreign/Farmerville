"""Farmerville lion and lioness generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/lion.py --preview                  # both bodies, all variants
    /tmp/bvenv/bin/python assets/blender/lion.py --draft --variant Lioness  # quick look at her (or Golden, White...)

On the big cats' bones and foot work (big_cat.py), with proportions measured from photos (the withers' height is 1): the
trunk is 0.5 deep at the chest and 0.43 at the loin, level above and nearly level below, the head 0.36 long. The face is
round and short: a full forehead, a step down at the eyes, a blunt deep muzzle. His sits deep inside the mane.
Hair: the mane is one solid mass (mane_mass) thatched with rows of slim pointed locks, drawn by hand like the ears and
canines (locks, lock_mesh, build_mesh) and lit like the coat under them. The short coat carries small blades of fur
(fur_tufts.py; coat_sites says where, comb lays them down). fur() tells which way the hair lies anywhere: the paint and the
tufts both follow it. The mouth is modelled open, with a tongue, then folded shut for the rest pose (see sdf and skin), so it is closed
unless a clip opens the jaw. Legs, shoulder blades, haunches and the Walk, Run and Flee clips come from cat_legs.py, with
the bones LegB*_Hock and LegF*_Shoulder on top of ANIMAL_SPEC.md's.
The lioness is a second body: same bones, rest pose and clips, no mane, a lighter frame. She is exported as
Lion_Lioness.glb and plays the Lion_* clip files. About 9.3 studs long and 5.5 tall (she is 4.8).

Clips (24 fps): Idle 72 (slow proud look round), Walk 30 (shoulder blades sliding, head level), Run 16 (gallop, the bend
between pelvis and ribs), Graze 96 (crouched, sniffing and lapping), Startle 36 (flinch and hop, then a big roar), Flee 13,
Struggle 26 (rearing, swatting, wrenching backwards), Exhausted 72 (panting, head low), Squint 48.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from PIL import Image
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import zone6_common as Z  # noqa: E402
from big_cat import TAIL_S, BigCat, torso_w  # noqa: E402
from fur_tufts import grow  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

# All in design units (K studs each): the withers are 3.0 high, the chest reaches half way down, the trunk is 3.6 long.
LEG_X, FRONT, BACK = (cat_legs.LION[n] for n in ("x", "front", "back"))
NECK_A, NECK_B = np.array((0, 1.25, 2.5)), np.array((0, 1.94, 2.96))  # the neck's centre line: low and forward
TAIL = [(-1.9, 2.66), (-2.17, 2.54), (-2.38, 2.17), (-2.52, 1.7), (-2.67, 1.25), (-2.91, 0.9), (-3.24, 0.77), (-3.52, 0.9)]
# The head is drawn in its own units (the big cat's), HEAD_S design units each.
HEAD_S, HEAD_FROM, HEAD_TO = 0.93, np.array((0, 2.0, 2.92)), np.array((0, 2.02, 3.02))
EAR_R = np.array((0.15, 0.075, 0.165))
EAR_HOLLOW, HOLLOW_R = np.array((0, 0.085, 0.015)), np.array((0.1, 0.095, 0.1))  # the cup, in the ear's own axes
TOOTH, EARS, LOCK = 4, 5, 100  # vertex kinds until the skin is on: painted on their own (LOCK + n: lock n)
HINGE = np.array((0, 2.36, 2.62))  # of the jaw, head units
GAPE = 19  # degrees the mouth is modelled open
CANINES = (((0.115, 2.76, 2.75), (0.112, 2.75, 2.56), 0.042), ((0.085, 2.77, 2.57), (0.085, 2.765, 2.74), 0.03))  # upper, lower: root, tip, radius


def to_head(P):
	return (P - HEAD_TO) / HEAD_S + HEAD_FROM


def from_head(p):
	return tuple((np.asarray(p) - HEAD_FROM) * HEAD_S + HEAD_TO)


def lips_z(q):
	"""Height of the closed lips: highest under the nose, the upper lip hanging over them at the sides and the corners of the mouth turned down."""
	return 2.7 - 0.3 * np.clip(np.abs(q[:, 0]) - 0.02, 0, 0.2) - 0.075 * smoothstep(2.6, 2.36, q[:, 1])


def mane_w(P):
	"""The mane follows the head round the face, the neck behind it and the chest over the shoulders."""
	ab = NECK_B - NECK_A
	t = ((P - NECK_A) @ ab) / float(ab @ ab)
	head = smoothstep(0.5, 1.15, t + 0.35 * (P[:, 1] - 1.9))
	chest = smoothstep(0.75, -0.15, t) * (1 - head)
	return {"Head": head, "Chest": chest, "Neck": 1 - head - chest}


def mane_mass(P):
	"""The mane without its locks: a collar round the face, the neck, the shoulders and the bib down the chest."""
	A = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
	d = sd_ellipsoid(P, (0, 1.98, 3.07), (0.84, 0.38, 0.79), rot_x(-8))
	d = smin(d, sd_ellipsoid(P, (0, 1.58, 2.86), (0.82, 0.62, 0.84), rot_x(24)), 0.25)
	d = smin(d, sd_ellipsoid(P, (0, 1.05, 2.52), (0.78, 0.58, 0.72), rot_x(16)), 0.25)
	d = smin(d, sd_ellipsoid(A, (0.42, 1.34, 2.28), (0.31, 0.37, 0.46), rot_x(-16)), 0.2)  # over the points of the shoulders
	d = smin(d, sd_ellipsoid(P, (0, 2.06, 2.42), (0.52, 0.34, 0.42)), 0.25)
	d = smin(d, sd_ellipsoid(A, (0.6, 2.12, 2.8), (0.2, 0.28, 0.45), rot_x(-10)), 0.15)  # whiskers down the cheeks
	return smin(d, sd_ellipsoid(P, (0, 1.55, 2.12), (0.47, 0.5, 0.66), rot_x(-10)), 0.25)


def mane_flow(P):
	"""Which way the hair lies: back over the crown and nape, down the cheeks and shoulders, straight down the chest."""
	low = smoothstep(3.55, 2.9, P[:, 2])
	front = smoothstep(1.55, 2.05, P[:, 1]) * low
	out = 0.55 * np.tanh(P[:, 0] * 3) * smoothstep(2.6, 3.2, P[:, 2])
	lie = np.stack([out, -1 + 0.45 * low + 0.4 * front, -0.25 - 0.95 * low], 1)
	rays = np.stack([1.5 * P[:, 0], np.full(len(P), -0.5), 1.3 * (P[:, 2] - 3.0) - 0.4], 1)  # round the face it fans out
	return mix(lie, rays, smoothstep(1.8, 2.15, P[:, 1]) * smoothstep(2.2, 2.6, P[:, 2]))


def clumps(P, N, T, long, seed):
	"""The coat as overlapping pointed tufts of hair lying along T, each about `long`: how far along the top one each point is
	(0 its root, 1 its tip) and a random number per tuft."""
	S = np.cross(N, T)
	cell = long * 0.5
	q = P / cell
	i = np.floor(q).astype(int)
	best, own = np.full(len(P), -1.0), np.full(len(P), 0.5)
	for layer in range(2):
		for o in np.ndindex(3, 3, 3):
			c = i + np.array(o) - 1
			a, b, d = c.T + np.array([[seed + 31 * layer], [7 * seed], [13 * layer]])
			at = lambda n: _RAND[a & 31, b & 31, d & 31, n]
			v = q - c - np.stack([at(0), at(1), at(2)], 1)
			turn = 0.5 * (at(3) - 0.5)
			along, across = np.sum(v * T, 1), np.sum(v * S, 1)
			along, across = along + turn * across, across - turn * along
			t = along / 1.9 + 0.5
			w = 0.52 * np.clip((1 - t) * 1.9, 0, 1) ** 0.8  # pointed
			hit = (t > 0) & (t < 1) & (np.abs(across) < w) & (np.abs(np.sum(v * N, 1)) < 0.9) & (t > best)
			best, own = np.where(hit, t, best), np.where(hit, at(4), own)
	return np.where(best < 0, 0.35, best), own


_RAND = np.random.default_rng(5).random((32, 32, 32, 5)).astype(np.float32)


def lock_mesh(L):
	"""A lock of hair as a slim strip that ends in a point, seen from outside only: (vertices, faces, normals of the coat under them)."""
	p, g, w = L["p"], L["g"], L["w"]
	n = len(p)
	V, G, F = [], [], []
	for i in range(n - 1):
		s = unit(np.cross(p[i + 1] - p[max(i - 1, 0)], g[i]))
		V += [p[i] - s * w[i], p[i] + s * w[i]]
		G += [unit(g[i] - 0.3 * s), unit(g[i] + 0.3 * s)]  # lit as if it were round
	V.append(p[-1])
	G.append(g[-1])
	F = [(a, a + 1, a + 3, a + 2) for a in range(0, 2 * n - 4, 2)] + [(2 * n - 4, 2 * n - 3, 2 * n - 2)]
	A, B, C = (V[i] for i in F[0][:3])
	if np.cross(B - A, C - A) @ g[0] < 0:
		F = [f[::-1] for f in F]
	return V, F, G


class Lion(cat_legs.CatLegs, Zone9Animal, BigCat):
	SPECIES = "Lion"
	VARIANTS = ["Golden", "White", "Dark", "Red"]
	K = 1.38
	MANE = True
	WIDE = 1.1
	TEX_RES = 1024
	earless = False  # while the body is meshed: the ears are added by hand
	EAR = np.array((0.5, 2.24, 3.47))  # the right ear, head units: his stand out of the mane
	EAR_S = 1.15  # their size against EAR_R
	TRIS = 3050
	LOCK_ROWS = ((1.3, 34), (1.05, 34), (0.8, 34), (0.55, 34), (0.3, 32), (0.05, 30), (-0.2, 28), (-0.45, 26))  # of the mane behind the face: where along the neck, how many locks
	LOCK_STEPS = 4  # points along a lock
	WIDE = 0  # the lids rest out of sight, so there is nothing to open before the squint
	LID_KIT = dict(cover=0.36, rise=0.2, angry=3, crease=0, thick=(1.1, 1.035), lash=4, strip=0.68)
	SIZE = ((2.0, 3.0), (8.8, 9.6), (5.1, 5.6))
	MAX_TRIS = 8500  # with the tufts
	MAX_KB = 3072  # painted hair packs badly
	TUFTS = 1100  # blades of fur on the short coat
	CAT, GAIT = cat_legs.LION, cat_legs.LION_GAITS
	CLIPS = cat_legs.clips(GAIT, {"Idle": 72, "Graze": 96, "Startle": 36, "Struggle": 26, "Exhausted": 72})
	GAITS0 = cat_legs.gaits(GAIT)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.45 * k
		self.LO, self.HI = (-1.35 * k, -4.6 * k, -0.06), (1.35 * k, 3.7 * k, 4.6 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 2.76 * k, 0.45 * k
		self.EYE = dict(r=0.088 * k, sink=0.72, origin=tuple(k * v for v in from_head((0.18, 2.2, 3.06))), aim=(0.1, 1, 0), gaze=(0.31, 0.95, -0.03))
		self.LID = dict(open=20, low=-36, close=15, low_close=24, angry=5)  # with LID_KIT: the eye's outline at rest
		self.NECK = dict(at=(0, 1.62 * k, 2.74 * k), axis=(0, 0.87, 0.5), reach=1.6 * k)
		self.HEAD_LOOK = (0, -0.25 * k, -0.15 * k, (1.9 if self.MANE else 1.6) * k)
		super(BigCat, self).__init__(voxel_scale)  # BigCat's own set-up is replaced by the lines above
		self.LOCKS = self.locks()

	def make_eye(self, sx):
		"""Slanted: the inner corner lies lower than the outer one."""
		e = super().make_eye(sx)
		a = math.radians(13) * sx
		u, s = e["u"], e["s"]
		e["u"], e["s"] = math.cos(a) * u - math.sin(a) * s, math.cos(a) * s + math.sin(a) * u
		return e

	def almond(self, q, e):
		"""(outwards, up, over) of points q round the eye, in eye radii: over is how far outside the eye's outline they lie (< 0:
		inside). A heavy, nearly level upper lid, a rounder lower one, a point at each corner, the inner one drawn down to the nose."""
		out, up = q @ e["s"] * np.sign(e["s"][0] * e["sx"]), q @ e["u"]
		w = np.clip(np.abs(out) / 0.8, 0, 1.6)
		up = up + 0.13 * smoothstep(-0.35, -0.8, out)
		return out, up, np.maximum(up - 0.29 * (1 - w ** 2.8), -0.52 * (1 - w ** 2.2) - up)

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""A real lion's eye: a round golden iris, darker at its edge, with a small round pupil. It fills a black-rimmed almond:
		no white shows. The skin goes on beyond it."""
		q = p[m] - e["c"]
		q = q / _len(q)[:, None]
		out, up, over = self.almond(q, e)
		c = np.tile(L["ball"], (len(q), 1))
		x, z = out - 0.02, up + 0.07
		d = np.hypot(x, z)  # from the middle of the iris
		iris = mix(L["iris"], L["glow"], smoothstep(0.45, 0.2, d))  # brighter round the pupil
		iris = iris * (1.0 - 0.45 * smoothstep(0.02, 0.36, up) + 0.12 * smoothstep(-0.1, -0.45, up))[:, None]  # the lid's shadow above, light below
		iris = iris * (1 + 0.05 * np.sin(17 * np.arctan2(z, x)) * smoothstep(0.2, 0.4, d))[:, None]  # fine rays
		iris = mix(iris, iris * 0.4, smoothstep(0.44, 0.6, d))
		c = mix(c, iris, smoothstep(0.62, 0.57, d))
		c = mix(c, rgb(16, 13, 14), smoothstep(0.21, 0.17, d))
		c = mix(c, rgb(250, 250, 246), smoothstep(0.08, 0.05, np.hypot(x + 0.12, z - 0.17)))
		c = mix(c, L["ball"] * 0.7, smoothstep(-0.05, 0.0, over))
		around = np.nonzero((k == Z.BODY) & (_len(p - e["c"]) < 2 * e["r"]) & (_len(p - e["c"]) > e["r"]))[0]
		skin = around[self.almond((p[around] - e["c"]) / e["r"], e)[2] > 0.3]  # clear of the black rim
		far = np.nonzero(over > 0.06)[0]
		for i in range(0, len(far), 256):
			j = far[i:i + 256]
			near = np.argpartition(_len((e["c"] + 1.05 * e["r"] * q[j])[:, None] - p[skin][None]), 24, 1)[:, :24]
			c[j] = mix(c[j], col[skin[near]].mean(1), smoothstep(0.08, 0.2, over[j]))
		col[m] = np.where((q @ e["f"] > 0)[:, None], c, L["ball"])

	def lid_colour(self, near, far):
		return mix(near, far, 0.3) * 0.96  # the skin's own colour: a shut lid is part of the face

	def paint_kit_lid(self, col, p, k, e, lid, edge, L):
		"""With the coat's fine hair on it, combed outwards."""
		c = super().paint_kit_lid(col, p, k, e, lid, edge, L)
		c = mix(c, np.median(c, 0) * 0.62, 0.9 * smoothstep(self.kit["lash"] + 1, 1, np.where(edge < -40, edge + 360, edge)))  # a soft lash line: it shows on the brow as the lid comes out
		q = p[lid] / self.K
		way = np.tile(e["s"] * np.sign(e["s"][0] * e["sx"]) + 0.5 * e["u"], (len(q), 1))
		n = unit(q - e["c"] / self.K) if len(q) == 1 else (q - e["c"] / self.K) / _len(q - e["c"] / self.K)[:, None]
		return c * (1 + 0.13 * Z.fur_strands(q, n, way, 0.012, 0.09, 9))[:, None]

	def eye_mesh(self, e):
		"""The lids' thin lips all face the opening of the eye: the pipeline leaves some of them turned away, which shows close up."""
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

	def load(self, path, loc, yaw):
		"""For the pictures: the hair is seen from outside only, as in the game."""
		out = super().load(path, loc, yaw)
		for mat in bpy.data.materials:
			nt = mat.node_tree
			bsdf = nt and nt.nodes.get("Principled BSDF")
			end = nt and next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
			if bsdf and end and any(n.type == "TEX_IMAGE" for n in nt.nodes) and not any(n.type == "BSDF_TRANSPARENT" for n in nt.nodes):
				back, clear, both = (nt.nodes.new("ShaderNode" + n) for n in ("NewGeometry", "BsdfTransparent", "MixShader"))
				for a, b in ((back.outputs["Backfacing"], both.inputs[0]), (bsdf.outputs[0], both.inputs[1]), (clear.outputs[0], both.inputs[2]), (both.outputs[0], end.inputs[0])):
					nt.links.new(a, b)
		return out

	def luau(self):
		"""His noose draws the mane in: it is measured a little way inside the hair, without the locks."""
		if self.MANE:
			self.march = lambda o, d, far=2.0: (lambda P: P[int(np.argmax(mane_mass(P / self.K) > -0.13))])(np.asarray(o, float) + np.linspace(0, far, 2001)[:, None] * unit(d))
		try:
			return super().luau()
		finally:
			self.__dict__.pop("march", None)

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(TAIL)]), spline(v, [(i, p[1]) for i, p in enumerate(TAIL)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.14, 0.08, len(out)), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.32, 2.5), (0, -0.4, 2.5), "Root"),
			"Spine": ((0, -0.4, 2.5), (0, 0.5, 2.5), "Hips"),
			"Chest": ((0, 0.5, 2.5), tuple(NECK_A), "Spine"),
			"Neck": (tuple(NECK_A), tuple(NECK_B), "Chest"),
			"Head": (tuple(NECK_B), (0, 2.8, 3.0), "Neck"),
			"Jaw": (from_head(HINGE), from_head((0, 2.86, 2.7)), "Head"),
		}
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			B["Ear" + s] = (from_head(c - np.array((sx * 0.06, 0, 0.09))), from_head(c + np.array((sx * 0.08, 0, 0.12))), "Head")
		B.update(self.leg_bones())
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return {n: (tuple(v * self.K for v in h), tuple(v * self.K for v in t), p) for n, (h, t, p) in B.items()}

	def leg_w(self, key):
		"""The flank's skin in front of the thigh stays with the hips, or it folds over itself when the leg swings forward."""
		base = super().leg_w(key)
		if key[0] == "F":
			return base

		def f(P):
			w = base(P)
			stay = 0.65 * smoothstep(-1.05, -0.6, P[:, 1]) * smoothstep(1.65, 2.05, P[:, 2])
			w = {b: v if b == "Hips" else v * (1 - stay) for b, v in w.items()}
			w["Hips"] = 1 - sum(v for b, v in w.items() if b != "Hips")
			return w
		return f

	# The mouth. Everything is drawn with the lips closed; sdf() drops the lower jaw by GAPE, so that the mesh gets
	# real lips and an inside, and skin() folds it shut again.
	def swing(self, P, deg):
		h = np.array(from_head(HINGE)) * self.K
		return (P - h) @ rot_x(deg).T + h

	def halves(self, P, canines=False):
		"""Distances to the head above the lips and to the lowered jaw."""
		k = self.K * HEAD_S
		f = self.shut_sdf
		q = to_head(P / self.K)
		up = np.maximum(f(P), (lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(2.4, 2.52, c[:, 1])
		low = np.maximum(f(C) * (1 - t) + own * t, (c[:, 2] - lips_z(c)) * k)
		up = np.maximum(up, -k * sd_ellipsoid(q, (0, 2.62, 2.675), (0.1, 0.12, 0.05)))  # a hollow palate
		if canines:
			up, low = (np.minimum(d, k * sd_roundcone(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1), a, b, r, 0.006))
				for d, p, (a, b, r) in zip((up, low), (q, c), CANINES))
		return up, low

	def ear_turn(self, sx):
		return rot_z(-sx * 30) @ rot_y(sx * 34) @ rot_x(-22 if self.MANE else 0)  # his lean out of the mane

	def ear_mesh(self, sx, n=12):
		"""One ear as a round cup, drawn by hand: too thin to survive the decimation. (verts, faces), design units."""
		a, b, c = EAR_R
		q = [(0.06, -1), (0.105, -1), (0.132, -1), (0.14, 0), (0.128, 1), (0.108, 1), (0.085, 2), (0.055, 2), (0.0, 2)]  # radius; back, edge, front or hollow
		V, F = [], []
		for rho, kind in [(0.0, -1)] + q:
			for i in range(n if rho else 1):
				u, w = rho * math.cos(TAU * i / n), rho * math.sin(TAU * i / n)
				y = b * math.sqrt(max(0.0, 1 - (rho / a) ** 2))
				if kind == 2:
					y = min(y, EAR_HOLLOW[1] - HOLLOW_R[1] * math.sqrt(max(0.0, 1 - (u ** 2 + (w - EAR_HOLLOW[2] * 0.5) ** 2) / HOLLOW_R[0] ** 2)))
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
		return [from_head(self.EAR * (sx, 1, 1) + self.ear_turn(sx) @ v * self.EAR_S) for v in V], F

	def shut_sdf(self, P):
		"""The pipeline's sdf(), with the lips closed."""
		d = None
		for p in self.PARTS:
			if self.earless and p.name in ("earL", "earR"):
				continue
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		return np.maximum(d, -P[:, 2])

	def sdf(self, P):
		out = self.shut_sdf(P)
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1]) & (_len(P - h) < 1.5 * self.K)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - h[1]))
			if self.MANE:
				out[m] = np.minimum(out[m], mane_mass(P[m] / self.K) * self.K)
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1] - 0.12) & (_len(P - h) < 1.5 * self.K)
		w = np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m], canines=True)
			w[m] = smoothstep(-0.015, 0.015, up - low) * smoothstep(h[1] - 0.12, h[1] + 0.16, P[m][:, 1])
			if self.MANE:
				w[m] *= smoothstep(-0.02, 0.02, mane_mass(P[m] / self.K) * self.K - low)
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	def build_mesh(self):
		"""The usual mesh, plus the ears, the four canines and the locks of hair: too fine for the field, so they are drawn by hand."""
		self.earless = True
		ob = super().build_mesh()
		self.earless = False
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		n0 = len(V)
		for up, (a, b, r) in zip((True, False), CANINES):
			for sx in (-1, 1):
				a1, b1 = np.array(a) * (sx, 1, 1), np.array(b) * (sx, 1, 1)
				d = unit(b1 - a1)
				e = unit(np.cross(d, (0, 1, 0)))
				g = np.cross(d, e)
				ring = lambda c, q: [c + q * (math.cos(TAU * i / 6) * e + math.sin(TAU * i / 6) * g) for i in range(6)]
				pts = np.array([from_head(p) for p in ring(a1, r) + ring((a1 + b1) / 2, r * 0.72) + [b1]]) * self.K
				n = len(V)
				V += [tuple(p) for p in (pts if up else self.swing(pts, -GAPE))]
				for i in range(6):
					j = (i + 1) % 6
					F += [(n + i, n + j, n + 6 + j, n + 6 + i), (n + 6 + i, n + 6 + j, n + 12)]
				F.append(tuple(n + i for i in reversed(range(6))))
		self.kind = np.concatenate([self.kind, np.full(len(V) - n0, TOOTH)])
		for sx in (-1, 1):
			ev, ef = self.ear_mesh(sx)
			n = len(V)
			V += [tuple(x * self.K for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			self.kind = np.concatenate([self.kind, np.full(len(ev), EARS)])
		self.lock_normals = {}  # vertex -> the way the coat under it faces
		for i, L in enumerate(self.LOCKS):
			v, f, nrm = lock_mesh(L)
			v = np.array(v) * self.K
			n = len(V)
			V += [tuple(x) for x in v]
			F += [tuple(n + j for j in q) for q in f]
			self.lock_normals.update({n + j: q for j, q in enumerate(nrm)})
			self.kind = np.concatenate([self.kind, np.full(len(v), LOCK + i)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def make_texture(self, raster, variant, folder):
		"""The usual picture in steps of 4 per channel, which nobody sees in hair, but the file is half as big."""
		paint = self.paint_all
		self.paint_all = lambda *a: (np.floor(np.clip(paint(*a), 0, 1) * 63.99) * 4 + 2) / 255
		try:
			path = super().make_texture(raster, variant, folder)
			with Image.open(path) as im:
				im.load()
			im.convert("RGB").save(path, optimize=True)
			return path
		finally:
			del self.paint_all

	def unwrap(self, ob):
		"""The hair and the ears get the coat's texture detail, not the lids'."""
		kind = self.kind
		self.kind = np.where(kind >= TOOTH, Z.BODY, kind)
		super().unwrap(ob)
		self.kind = kind

	def regions(self, P):
		return super().regions(self.closed(P))

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		K = K[K != Z.EYE]
		self.lock = np.where(K >= LOCK, K - LOCK, -1)
		self.on = {k: K == k for k in (TOOTH, EARS)} | {"lid": np.isin(K, (Z.LID_UP, Z.LID_LOW))}  # what paint() can't tell from the place
		return super().paint_all(raster, variant)

	# -- tufts --
	def coat_sites(self, P, N):
		"""Where tufts stand on the short coat: (chance, length, how they lie). Short and close on the back and flanks, longer
		at the belly, breast, throat, elbows, backs of the legs and her cheeks; none on the face, ears or paws."""
		region = self.regions(P)
		_, flow = self.fur(P, region)
		q = P / self.K
		x, y, z = q.T
		H = to_head(q)
		on = lambda *r: np.isin(region, r)
		C = self.CAT
		body, leg, head = on("torso"), on("leg"), on("head")
		low = body * smoothstep(2.0, 1.65, z) * smoothstep(0.2, -0.4, N[:, 2])
		front = body * smoothstep(1.2, 1.6, y) * smoothstep(2.65, 2.35, z)
		elbow = smoothstep(0.34, 0.16, np.hypot(y - C["front"]["joint"][0] + 0.27, 0.8 * (z - C["front"]["joint"][1] - 0.02)))
		rear = leg * smoothstep(0.2, 0.7, -N[:, 1])
		cheek = head * smoothstep(2.27, 2.12, H[:, 1]) * smoothstep(3.12, 2.95, H[:, 2])
		nape = body * smoothstep(1.0, 1.4, y)
		long = 0.15 + 0.07 * np.max([low, front, elbow, 0.8 * rear], 0) - 0.02 * head
		chance = np.where(body, 0.4 + 0.3 * nape, np.where(leg, 0.35, np.where(on("tail"), 0.3, np.where(head & (H[:, 1] < 2.3), 0.8, 0))))
		chance = np.maximum(chance, np.max([0.9 * low, front, elbow * (body | leg), 0.9 * rear, cheek], 0))
		chance = chance * smoothstep(0.62, 0.9, z)  # the paws and the soles stay as they are
		chance = np.where((self.jaw_w(P) > 0) | (np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0) < 0.08 * self.K), 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 3 * e["r"], 0, chance)
		if self.MANE:
			chance = np.where(mane_mass(q) < 0.02, 0, chance)
		return chance, long * self.K, flow

	def comb(self, me, n0, skin, rise=0.2):
		"""Lays the tufts from vertex n0 on along the coat: straight ones stand off a rounded body like spines. The tips stop
		rise of their length above the coat, the edges lie nearly flat with the spine."""
		for i in range(n0, len(me.vertices), 4):
			v = [me.vertices[i + j] for j in range(4)]
			root = Vector(self.root_at[i])
			long = (v[3].co - root).length
			for w, h in ((v[0], 0.3 * rise * long), (v[1], 0.3 * rise * long), (v[3], rise * long)):
				at, n, _, _ = skin.find_nearest(w.co)
				n = (w.co - at).normalized() if (w.co - at).dot(n) > 0.02 else n
				w.co = at + n * h

	def make_material(self, path):
		"""The tufts grow once the texture is painted: they take their colour from the coat under their roots."""
		me = self.ob.data
		n0, first = len(me.vertices), sum(len(p.vertices) for p in me.polygons)
		skin = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
		me, self.root_at = grow(me, self.kind == Z.BODY, self.TUFTS, self.coat_sites, width=0.27, lift=0.22, gap=0.36, stray=0.1, soft=0.85, blade=True)
		self.tuft_lit = first, [c.vector[:] for c in me.corner_normals][first:]
		self.comb(me, n0, skin)
		self.ob.data = me
		more = len(me.vertices) - n0
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return super().make_material(path)

	def skin(self, ob, arm):
		lock = self.kind.copy()
		hair = [i for i in np.nonzero(self.kind >= LOCK)[0] if self.LOCKS[self.kind[i] - LOCK]["region"] == "mane"]
		self.kind[self.kind >= TOOTH] = Z.BODY
		at, P = np.array([v.co[:] for v in ob.data.vertices]), self.root_at  # a tuft moves with the skin it is rooted in
		w = np.where(self.kind == Z.BODY, self.jaw_w(P), 0)
		fold = lambda P: P + w[:, None] * (self.swing(P, GAPE + 1.8) - P)
		P = fold(P)
		ob.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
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
		if hair:  # the mane's locks hold on to the mane, whatever else is near them
			for g in ob.vertex_groups:
				g.remove([int(i) for i in hair])
			W, root = mane_w(P[hair] / self.K), mane_w(np.array([self.LOCKS[lock[i] - LOCK]["p"][0] for i in hair]))
			W = {b: 0.35 * W[b] + 0.65 * root[b] for b in W}  # each nearly stiff
			for b, v in W.items():
				for i, x in zip(hair, v):
					if x > 0.02:
						ob.vertex_groups[b].add([int(i)], float(x), "REPLACE")
		# Hair is lit like the coat it lies on: no facets.
		N = np.array([v.normal[:] for v in ob.data.vertices])
		for i, n in self.lock_normals.items():
			N[i] = unit(0.15 * N[i] + 0.85 * n)
		first, lit = self.tuft_lit
		at = [N[lo.vertex_index] for lo in ob.data.loops[:first]]
		ob.data.normals_split_custom_set([tuple(n) for n in at] + lit)

	def fur(self, P, region=None):
		"""How the coat lies, for tufts and paint: the length of the hair (studs) and the way it points (unit vectors) at the
		points P (studs, rest pose). region: the parts' regions there, if known."""
		region = self.regions(P) if region is None else region
		P = P / self.K
		H = to_head(P)
		x, y, z = P.T
		is_ = lambda *n: np.isin(region, n)
		down = smoothstep(2.75, 1.7, z)
		flow = np.stack([np.zeros(len(P)), -1 + 0.55 * down, -0.12 - 0.75 * down], 1)
		front = smoothstep(1.05, 1.5, y) * smoothstep(2.7, 2.4, z)  # down the breast
		flow = mix(flow, np.array((0, -0.15, -1.0)), front)
		under = is_("torso") * smoothstep(1.95, 1.75, z) * smoothstep(1.2, 0.9, y)
		flow = mix(flow, np.array((0, -1.0, -0.35)), under)
		flow = mix(flow, np.array((0, -0.3, -1.0)), is_("leg") * smoothstep(2.1, 1.4, z))
		flow = np.where(is_("paw")[:, None], (0, 0.7, -0.7), flow)
		long = np.where(is_("leg", "paw"), 0.06, 0.1)
		long = long + 0.18 * under * smoothstep(0.3, 0.05, np.abs(x)) + 0.12 * front * smoothstep(0.4, 0.1, np.abs(x))
		C = self.CAT
		for (cy, cz), r in (((C["front"]["joint"][0] - 0.25, C["front"]["joint"][1] - 0.05), 0.3), ((C["back"]["top"][0] - 0.5, 1.75), 0.45)):  # elbow, back of the thigh
			long = long + 0.12 * is_("leg", "torso") * smoothstep(r, 0.4 * r, np.hypot(y - cy, (z - cz) * 0.7))
		face = is_("head", "muzzle", "nose", "ear")
		rays = H - np.array((0, 3.05, 2.9))
		rays[:, 2] -= 0.35 * smoothstep(2.4, 2.0, H[:, 1]) * smoothstep(3.1, 2.8, H[:, 2])  # down the cheeks
		flow = np.where(face[:, None], rays, flow)
		cheek = smoothstep(2.3, 2.05, H[:, 1]) * smoothstep(3.2, 3.0, H[:, 2]) * smoothstep(0.25, 0.4, np.abs(H[:, 0]))
		chin = smoothstep(2.5, 2.42, H[:, 2]) * smoothstep(2.4, 2.55, H[:, 1])
		long = np.where(face, 0.045 + 0.17 * cheek + 0.1 * chin, long)
		pts, rad, _ = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		way = np.gradient(pts, axis=0)[seg]
		tail = is_("tail", "tuft")
		flow = np.where(tail[:, None], way, flow)
		long = np.where(is_("tuft"), 0.4, long)
		if self.MANE:
			flow = np.where(is_("mane")[:, None], mane_flow(P), flow)
			long = np.where(is_("mane"), 0.6, long)
		return long * self.K, flow / np.maximum(_len(flow), 1e-6)[:, None]

	def locks(self):
		"""The locks of long hair, drawn by hand on top of the body (see lock_mesh): the mane and the tail's tuft. Each starts
		on the coat, follows the way the hair lies and lifts at its tip. A dict each: p, g (points, the coat's normals
		there), w (half widths), region."""
		rng = random.Random(5)
		coat = [p for p in self.PARTS if p.region not in ("mane", "ear", "tail", "tuft")]
		n = self.LOCK_STEPS
		shape = np.array({4: (0.05, 0.9, 0.78, 0), 5: (0.05, 0.9, 1, 0.6, 0)}[n])  # pointed at both ends
		jit = lambda a: rng.uniform(-a, a)
		out = []

		def skin(p):
			return np.min([q.sdf(p * self.K) for q in coat], 0) / self.K

		def ground(p):
			return np.minimum(skin(p), mane_mass(p))

		def normal(p):
			g = np.stack([ground(p + e) - ground(p - e) for e in np.eye(3) * 0.012], 1)
			return g / np.maximum(_len(g), 1e-6)[:, None]

		def onto(p, h):  # move the points to height h over the coat
			for _ in range(4):
				p = p - normal(p) * (ground(p) - h)[:, None]
			return p
		if self.MANE:
			# In rows from the face to the shoulders, like thatch: each row hangs over the roots of the one behind it.
			p, d, row = [], [], []
			N = 38
			for k, more in enumerate((0.0, 0.12, 0.26)):  # round the face: where the mane comes out of the coat, seen from the front
				a = np.radians((np.arange(N) + k / 3) * 360 / N) + [jit(0.05) for _ in range(N)]
				ray = np.stack([np.sin(a), np.zeros(N), np.cos(a)], 1)
				r = np.linspace(0.3, 1.0, 71)
				Q = (np.array((0, 2.9, 3.0)) + ray[:, None] * r[None, :, None]).reshape(-1, 3)
				for _ in range(25):
					Q[:, 1] -= np.maximum(ground(Q), 0)
				free = (skin(Q) > 0.03).reshape(N, 71)
				at = np.argmax(free, 1) + [int(100 * (more + (k > 0) * jit(0.05))) for _ in range(N)]
				for i in range(N):
					if free[i].any() and at[i] < 71:
						p.append(Q.reshape(N, 71, 3)[i, at[i]])
						row.append(-3 + k)
						d.append(np.zeros(3))
			for k, (t, n_row) in enumerate(self.LOCK_ROWS):
				c = NECK_A + ((NECK_B - NECK_A) * t if t > 0 else np.array((0, 1.0 * t, 0)))
				tilt = rot_x(12 - 26 * (1 - np.clip(t, 0, 1)))
				for i in range(n_row):
					q = TAU * (i + 0.5 * (k % 2) + jit(0.3)) / n_row
					p.append(c + np.array((0, jit(0.09), 0)))
					d.append(tilt @ np.array((math.sin(q), 0, math.cos(q))))
					row.append(k)
			p, d, row = np.array(p), np.array(d), np.array(row)
			for _ in range(40):  # out to the mane's surface
				p += d * np.maximum(-mane_mass(p), 0)[:, None]
			ear = np.min([_len(p - np.array(from_head(self.EAR * (sx, 1, 1)))) for sx in (-1, 1)], 0)
			ok = (skin(p) > 0.015) & (ear > 0.17) & ~((np.abs(p[:, 0]) > 0.3) & (p[:, 1] < 1.35) & (p[:, 2] < 2.15))
			p, row = p[ok], row[ok]
			low = smoothstep(3.3, 2.5, p[:, 2])
			rand = lambda a, b: np.array([rng.uniform(a, b) for _ in p])
			long = rand(0.75, 1.25) * np.where(row < 0, 0.4 + 0.2 * low, 0.6 + 0.3 * low)
			hem = row == len(self.LOCK_ROWS) - 1  # the hem lies closer
			long = np.where(hem, long * np.where(p[:, 2] > 2.5, 0.8, 0.6), long)
			wide = rand(0.055, 0.09) * np.where(row < 0, 0.8, 1)
			lift = rand(0.7, 1.3) * np.where(row < 0, 0.08, 0.1 + 0.05 * (1 - low))
			turn, curl = rand(-14, 14), rand(-10, 10)
			p = onto(p, 0.015)
			pts, nrm = [p], [normal(p)]
			for i in range(1, n):
				f, g = mane_flow(p), nrm[-1]
				f = f - np.sum(f * g, 1)[:, None] * g
				f /= np.maximum(_len(f), 1e-6)[:, None]
				a = np.radians(turn + curl * i)[:, None]
				f = f * np.cos(a) + np.cross(g, f) * np.sin(a)
				p = onto(p + f * (long / (n - 1))[:, None], lift * (i / (n - 1)) ** 1.3 + 0.012)
				pts.append(p)
				nrm.append(normal(p))
			for q, g, w in zip(np.stack(pts, 1), np.stack(nrm, 1), wide):
				if ((np.abs(q[:, 0]) > 0.2) & (q[:, 1] < 1.3) & (q[:, 2] < 1.8)).any() or (_len(np.abs(q) - np.array(from_head(self.EAR))) < 0.15).any():
					continue  # none may run down a leg or over an ear
				out.append(dict(p=q, g=g, w=w * shape, region="mane"))
		# The tail's tuft.
		pts, rad, S = self.tail()
		e, d = pts[-4], unit(pts[-1] - pts[-4])
		a, b = np.array((1.0, 0, 0)), np.cross(d, (1.0, 0, 0))
		for i in range(18):
			q = TAU * i / 9 + jit(0.2)
			g = math.cos(q) * a + math.sin(q) * b
			o = e + d * (0.12 * (i % 4) - 0.14)
			L = rng.uniform(0.42, 0.62)
			line = [o + g * 0.04, o + d * L * 0.4 + g * 0.12, o + d * L * 0.75 + g * 0.09, o + d * L + g * rng.uniform(0.0, 0.08)]
			line = np.array([[np.interp(v, np.linspace(0, 1, 4), np.array(line)[:, k]) for k in range(3)] for v in np.linspace(0, 1, n)])
			out.append(dict(p=line, g=np.tile(g, (n, 1)), w=0.075 * shape, region="tuft"))
		return out

	def parts(self):
		K, out = self.K, []
		girl = not self.MANE
		m = 0.0 if girl else 1.0  # how much of the male's extra bulk

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		# One strong even trunk: a level back, ribs that are deep but flat-sided, a full loin and a belly line that only rises a little.
		add("back", cone((0, 1.0, 2.6), (0, -1.3, 2.6), 0.37 + 0.02 * m, 0.36 + 0.02 * m), 0, torso_w, "torso")
		add("ribs", ell((0, 0.5, 2.26), (0.43 + 0.04 * m, 1.2, 0.74), rot_x(-3)), 0.2, torso_w, "torso")
		add("loin", ell((0, -0.65, 2.29), (0.41 + 0.04 * m, 1.15, 0.6 + 0.02 * m), rot_x(-3)), 0.25, torso_w, "torso")
		add("rump", ell((0, -1.42, 2.48), (0.42 + 0.03 * m, 0.64, 0.47 + 0.02 * m), rot_x(10)), 0.25, torso_w, "torso")
		add("breast", ell((0, 1.18, 2.2), (0.36 + 0.05 * m, 0.42, 0.56), rot_x(-6)), 0.25, const_w(Chest=1), "torso")

		def neck_w(P):
			t = seg_t(P, NECK_A, NECK_B)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(NECK_A - np.array((0, 0.2, 0)), NECK_B, 0.5 + 0.04 * m, 0.41), 0.3 - 0.1 * m, neck_w, "torso")
		add("throat", cone((0, 1.34, 2.2), (0, 1.98, 2.7), 0.37 + 0.04 * m, 0.27), 0.22 - 0.04 * girl, neck_w, "torso")

		# The head, in head units: a round skull with a full forehead, a step down at the eyes, a short deep blunt muzzle, a
		# strong chin, and cheeks that carry the width of the face.
		def head(name, sdf, k, region, bones=None):
			add(name, lambda P: sdf(to_head(P)) * HEAD_S, k * HEAD_S, bones or const_w(Head=1), region)
		w = 0.95 if girl else 1.0
		v = 0.82 if girl else 1.0  # her muzzle is slimmer still
		up = 0.05 * girl  # and her cheeks sit higher
		head("skull", ell((0, 2.12, 3.02), (0.44 - 0.04 * girl, 0.42, 0.36)), 0.14, "head")
		head("forehead", ell((0, 2.36, 3.13), (0.34 * w, 0.28, 0.22), rot_x(-14)), 0.12, "head")
		head("bridge", lambda P: sd_roundbox((P - np.array((0, 2.6, 2.975))) @ rot_x(-10), (0, 0, 0), (0.15 * w, 0.24, 0.115), 0.09), 0.08, "head")
		head("snout", lambda P: sd_roundbox(P, (0, 2.58, 2.78), (0.265 * v, 0.24, 0.23), 0.14), 0.1, "head")
		for s, sx in SIDES.items():
			head("cheek" + s, ell((sx * (0.36 - 0.05 * girl), 2.18, 2.82 + up), (0.22 - 0.035 * girl, 0.28, 0.32)), 0.14, "head")
			head("jowl" + s, cone((sx * 0.29 * (w + v) / 2, 2.16, 2.68 + up), (sx * 0.12 * v, 2.58, 2.57), 0.2, 0.125), 0.1, "head")
			head("brow" + s, cone((sx * 0.1, 2.58, 3.115), (sx * 0.3 * w, 2.46, 3.165), 0.082, 0.06), 0.08, "head")
			head("pad" + s, ell((sx * 0.14 * v, 2.71, 2.79), (0.17 * v, 0.17, 0.175), rot_x(-4)), 0.05, "muzzle")
		head("nose", ell((0, 2.84, 2.965), (0.15 * w, 0.065, 0.08), rot_x(-10)), 0.035, "nose")
		head("chin", ell((0, 2.69, 2.54), (0.175 * v, 0.175, 0.15)), 0.06, "muzzle")
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			if self.MANE:  # a stem through the hair
				head("root" + s, cone(tuple(c * (0.6, 1, 1) - np.array((0, 0.06, 0.16))), tuple(c - np.array((sx * 0.05, 0.12, 0.09))), 0.12, 0.07), 0.08, "mane")
			a, b = c - np.array((sx * 0.05, 0, 0.08)), c + np.array((sx * 0.06, 0, 0.1))
			ear_w = (lambda a, b, n: lambda P: (lambda v: {n: v, "Head": 1 - v})(smoothstep(0.0, 0.4, seg_t(to_head(P), a, b))))(a, b, "Ear" + s)
			turn = self.ear_turn(sx)
			hollow = c + turn @ EAR_HOLLOW * self.EAR_S
			head("ear" + s, (lambda c, h, t, k: lambda P: np.maximum(sd_ellipsoid(P, c, EAR_R * k, t), -sd_ellipsoid(P, h, HOLLOW_R * k, t)))(tuple(c), tuple(hollow), turn, self.EAR_S), 0.05, "ear", ear_w)

		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		# The core of the tail's tuft; its hair is in locks().
		add("tuft", cone(pts[-5], pts[-1], 0.075, 0.11), 0.05, const_w(Tail4=1), "tuft")

		self.leg_parts(add)
		if self.MANE:
			add("mass", mane_mass, 0.1, mane_w, "mane", 0.05)
		return out

	def uv_scale(self, c):
		c = c / self.K
		if c[1] > (2.25 if self.MANE else 1.7) and c[2] > 2.45:
			return 1.9 if self.MANE else 1.75
		return 0.85 if self.MANE and mane_mass(c[None])[0] < 0.2 else 1.0

	# -- coat --
	COMMON = dict(nose=rgb(150, 92, 78), mouth=rgb(58, 38, 36), gum=rgb(120, 58, 58), tongue=rgb(196, 106, 104), tooth=rgb(240, 230, 206), liner=rgb(40, 28, 26), inner=rgb(226, 164, 120),
		pale=rgb(240, 222, 194), iris=rgb(204, 126, 34), glow=rgb(242, 176, 64))
	COATS = {
		"Golden": dict(COMMON, coat=rgb(214, 151, 93), back=rgb(190, 126, 70), root=rgb(236, 151, 88), mane=rgb(172, 90, 44), deep=rgb(82, 44, 30), ear=rgb(72, 48, 38), paw=rgb(230, 188, 136)),
		"White": dict(COMMON, coat=rgb(226, 202, 166), back=rgb(210, 182, 142), root=rgb(240, 220, 182), mane=rgb(218, 186, 140), deep=rgb(174, 134, 94), pale=rgb(248, 240, 222), ear=rgb(190, 166, 140),
			paw=rgb(242, 228, 204), nose=rgb(206, 142, 130), liner=rgb(56, 41, 37), mouth=rgb(108, 78, 72), inner=rgb(238, 212, 192), iris=rgb(120, 158, 178), glow=rgb(178, 208, 218)),
		"Dark": dict(COMMON, coat=rgb(194, 146, 100), back=rgb(166, 120, 78), root=rgb(150, 98, 60), mane=rgb(60, 42, 35), deep=rgb(29, 23, 23), pale=rgb(234, 214, 184), ear=rgb(46, 35, 33),
			paw=rgb(208, 166, 120), nose=rgb(84, 58, 54), iris=rgb(200, 126, 32), glow=rgb(240, 176, 60)),
		"Red": dict(COMMON, coat=rgb(188, 112, 68), back=rgb(158, 86, 50), root=rgb(186, 98, 52), mane=rgb(118, 50, 30), deep=rgb(58, 27, 23), pale=rgb(242, 214, 182), ear=rgb(64, 37, 31),
			paw=rgb(208, 142, 96), nose=rgb(118, 70, 62)),
		"Lioness": dict(COMMON, coat=rgb(212, 158, 100), back=rgb(186, 130, 78), root=rgb(190, 138, 82), mane=rgb(110, 72, 48), deep=rgb(62, 41, 33), ear=rgb(76, 53, 43), paw=rgb(230, 194, 146)),
	}

	def shapes(self, P, N):
		"""What every colour shares, worked out once a body: places, regions, the hair (strands -1..1; tufts: how light, -1..1), creases."""
		c = self.__dict__.setdefault("_shapes", {})
		key = len(P)
		if key in c:
			return c[key]
		crease = self.occlusion(P, N)
		P = self.closed(P)
		D = np.stack([p.sdf(P) for p in self.PARTS], 1).astype(np.float32) / self.K
		region = np.array([p.region for p in self.PARTS])[np.argmin(D, 1)].astype("<U6")
		region = np.where(self.on[EARS], "ear", np.where(region == "ear", "mane" if self.MANE else "head", region))
		for i, L in enumerate(self.LOCKS):
			region[self.lock == i] = L["region"]
		long, flow = self.fur(P, region)
		Q = P / self.K
		along, hairs = np.zeros(len(P)), np.zeros(len(P))  # of its lock
		for i in np.unique(self.lock[self.lock >= 0]):
			m, L = self.lock == i, self.LOCKS[i]
			pts, g = L["p"], L["g"]
			_, seg, t = sd_polyline(Q[m], pts, np.full(len(pts), 0.01))
			along[m] = (seg + t) / (len(pts) - 1)
			side = np.sum((Q[m] - pts[seg] - t[:, None] * (pts[seg + 1] - pts[seg])) * np.cross(pts[-1] - pts[0], g[0]), 1) / np.linalg.norm(np.cross(pts[-1] - pts[0], g[0]))
			far = along[m] * _len(np.diff(pts, axis=0)).sum()
			for wide, a in ((0.011, 0.5), (0.028, 0.6)):  # hairs from its root to its tip
				hairs[m] += a * 2.6 * (Z.noise3(np.stack([side / wide + 9 * i, far / (14 * wide) + 5 * i, np.full(m.sum(), 0.5 + 3 * i)], 1)) - 0.5)
		T = flow - np.sum(flow * N, 1)[:, None] * N
		T /= np.maximum(_len(T), 1e-6)[:, None]
		# Locks don't all lie the same way: a slow wander.
		T = T + 0.55 * (Z.noise3(Q * 3.1)[:, None] - 0.5) * np.cross(N, T)
		T /= _len(T)[:, None]
		long = long / self.K
		face, mane = np.isin(region, ["head", "muzzle", "nose", "ear"]), np.isin(region, ["mane", "tuft"]) | (self.lock >= 0)
		strands, tuft = np.zeros(len(P)), np.zeros(len(P))
		for m, fine, reach, size, steps in ((face, 0.013, 0.09, 0.1, 9), (mane, 0.019, 0.25, 0.36, 15), (~face & ~mane, 0.014, 0.16, 0.14, 13)):
			if m.any():
				q, n, f = Q[m], N[m], T[m]
				st = 0.6 * Z.fur_strands(q, n, f, fine, reach, steps) + 0.55 * Z.fur_strands(q, n, f, fine * 2.4, reach * 1.8, steps)
				a, own = clumps(q, n, f, size, 3)
				a = np.clip(a + 0.12 * st, 0, 1)
				strands[m], tuft[m] = st, np.clip(1.7 * (a - 0.42), -1, 1) * 0.8 + 0.5 * (own - 0.5)
		on = self.lock >= 0
		strands[on] = np.clip(hairs[on], -1, 1)
		tuft[on] = np.clip(0.15 * tuft[on] - 0.75 + 1.5 * along[on] + 0.3 * np.sin(2.4 * self.lock[on]), -1, 1)
		crease = np.where(on, 0.4 * crease, crease)
		c[key] = P, D, region, strands, tuft, crease, long, along
		return c[key]

	def paint(self, P, N, region, variant):
		P, D, region, strands, tuft, crease, long, along = self.shapes(P, N)
		inside_mouth = np.where(self.lock >= 0, 0, D.min(1))
		R = np.array([p.region for p in self.PARTS])
		names = [p.name for p in self.PARTS]
		Q = P
		P = P / self.K
		w = 1.0 if self.MANE else 0.95  # her head is narrower
		H = to_head(P)  # the face is painted in head units
		C = self.COATS[variant]
		x, y, z = P.T
		hx, hy, hz = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		face = np.isin(region, ["head", "muzzle"])
		mane = region == "mane"
		body = ~head & ~is_leg & ~mane
		rag = 0.05 * strands + 0.03 * tuft  # colours meet in ragged hair, not in lines

		def soft(c, r, e=0.3, Q=H):
			return smoothstep(1 + e, 1 - e, _len((Q - np.array(c)) / np.array(r)) + 1.5 * rag)

		def both(c, r, e=0.3):  # the same patch on both sides
			return soft(c, r, e, np.stack([hx, hy, hz], 1))
		col = np.tile(C["coat"], (len(P), 1))
		slow = Z.noise3(P * 1.7) - 0.5
		col = mix(col, C["back"], np.clip(0.75 * smoothstep(2.2, 2.95, z + 0.5 * slow + rag) * smoothstep(-0.1, 0.8, nz) * np.maximum(body, head * smoothstep(2.6, 2.2, hy)), 0, 1))
		col = mix(col, C["back"], 0.3 * smoothstep(0.0, 0.35, slow) * (body | is_leg))
		col = mix(col, C["back"], 0.55 * head * smoothstep(3.2, 3.36, hz) + 0.4 * head * smoothstep(0.12, 0.03, hx + rag) * smoothstep(3.08, 3.18, hz))
		# Pale belly, throat, inner legs, muzzle, chin and the patches over and under the eyes.
		pale = 0.85 * smoothstep(2.0, 1.65, z + rag) * smoothstep(0.2, -0.5, nz) * body * (region != "tail")
		pale = np.maximum(pale, 0.7 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, 0.35 * (region == "leg") * smoothstep(1.0, 0.4, z))
		if not self.MANE:
			pale = np.maximum(pale, 0.9 * smoothstep(2.75, 2.4, z + rag) * smoothstep(1.15, 1.5, y) * smoothstep(0.42, 0.2, ax + rag) * body)
			pale = np.maximum(pale, 0.55 * head * smoothstep(2.75, 2.55, hz + rag) * smoothstep(2.5, 2.3, hy))
		pale = np.maximum(pale, both((0.15, 2.73, 2.76), (0.2, 0.2, 0.155), 0.3) * head)
		pale = np.maximum(pale, 0.95 * head * smoothstep(0.02, -0.06, hz - lips_z(H)) * smoothstep(2.3, 2.5, hy) * smoothstep(0.26, 0.15, hx - 0.25 * (hy - 2.6) + rag))
		for e in self.eyes.values():
			c = to_head(e["c"] / self.K)
			pale = np.maximum(pale, 0.9 * soft(c + np.array([e["sx"] * 0.015, 0.02, -0.105]), (0.125, 0.17, 0.05), 0.45) * (region == "head"))
			pale = np.maximum(pale, 0.22 * soft(c + np.array([-e["sx"] * 0.03, 0.02, 0.155]), (0.06, 0.16, 0.04), 0.5) * (region == "head"))
		col = mix(col, C["pale"], np.clip(pale, 0, 1))
		if self.MANE:  # the mane's dark fringe runs on under the chest
			col = mix(col, C["deep"], 0.9 * body * smoothstep(0.75, 1.0, y + 0.1 * strands) * smoothstep(2.3, 2.0, z))
		# The mane: golden round the face, darker behind and below; dark at the roots, light at the tips.
		if mane.any():
			q = P[mane]
			st, tu = strands[mane], tuft[mane]
			wob = 0.3 * (Z.noise3(q * 3) - 0.5) + 0.1 * st
			dark = smoothstep(2.2, 1.2, q[:, 1] + 0.12 * (q[:, 2] - 3.0) + wob) * 0.8 + 0.6 * smoothstep(2.75, 1.7, q[:, 2] + wob)
			rim = _len(np.stack([q[:, 0], 0.9 * (q[:, 2] - 3.1)], 1)) + 0.5 * wob  # and outwards from the face
			dark = np.maximum(dark, 0.55 * smoothstep(0.55, 1.0, rim) * smoothstep(1.7, 2.0, q[:, 1]))
			c = mix(np.tile(C["root"], (len(q), 1)), C["mane"], smoothstep(0.1, 0.6, dark))
			c = mix(c, C["deep"], smoothstep(0.55, 1.4, dark))
			c = mix(c, C["deep"], np.clip(0.5 * smoothstep(0.1, -1.0, tu) + 0.4 * smoothstep(0.05, 0.9, -st), 0, 0.75))
			c = mix(c, mix(C["root"], C["mane"], 0.35), np.clip(0.38 * smoothstep(0.1, 1.0, tu) + 0.42 * smoothstep(0.1, 0.8, st), 0, 0.75) * (1 - 0.55 * smoothstep(0.5, 1.3, dark)))
			col[mane] = c
		if self.MANE:  # the short hair where the face runs into the mane
			gap = D[:, R == "mane"].min(1)
			col = mix(col, C["root"], 0.85 * smoothstep(0.17, 0.0, gap + 0.6 * rag) * (region == "head"))
		# The tuft, fading into the tail.
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t + 0.02 * strands
		tail = np.isin(region, ["tail", "tuft"])
		col = mix(col, C["mane"], tail * smoothstep(0.78, 0.88, s))
		col = mix(col, C["deep"], 0.85 * tail * smoothstep(0.86, 0.97, s))
		# Ears: dark backs, soft inside.
		ear = region == "ear"
		inside = both(self.EAR + np.array((0.05, 0.06, 0.01)), (0.1, 0.09, 0.1), 0.2) * smoothstep(-0.1, 0.35, N[:, 1])
		rim = smoothstep(0.07, 0.12, hz - self.EAR[2])
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], np.maximum(rim * 0.5, smoothstep(0.1, 0.4, N[:, 1])))
		col = np.where(ear[:, None], mix(ec, mix(np.tile(C["inner"], (len(P), 1)), C["ear"], 0.6 * both(self.EAR + np.array((0.03, 0.05, -0.02)), (0.06, 0.1, 0.07), 0.5)), inside), col)
		# A wide nose pad, narrow below, with slanted nostrils; the split under it, the lips and the rows of whisker roots.
		half = w * (0.042 + 0.086 * smoothstep(2.86, 2.965, hz))
		pad = smoothstep(0.012, -0.012, hx - half) * smoothstep(2.845, 2.865, hz) * smoothstep(3.035, 3.015, hz + 0.25 * hx) * smoothstep(2.74, 2.79, hy)
		col = mix(col, C["nose"], pad)
		col = mix(col, C["nose"] * 0.25, both((0.088 * w, 2.87, 2.925), (0.04, 0.09, 0.02)) * pad)
		line = smoothstep(0.013, 0.005, hx) * smoothstep(2.7, 2.75, hy) * (hz < 2.87) * (hz > 2.67)
		line = np.maximum(line, smoothstep(0.02, 0.006, np.abs(hz - lips_z(H))) * smoothstep(2.45, 2.53, hy))
		col = mix(col, C["mouth"], 0.9 * line * face)
		row = (hz - 2.7 - 0.12 * (hy - 2.7)) / 0.056
		spot = np.hypot(((hy / 0.062 + 0.5 * np.floor(row)) % 1 - 0.5) * 0.062, (row % 1 - 0.5) * 0.056)
		col = mix(col, C["mouth"], 0.42 * smoothstep(0.012, 0.004, spot) * smoothstep(2.72, 2.74, hz) * smoothstep(2.88, 2.86, hz) * smoothstep(2.58, 2.62, hy) * smoothstep(0.13, 0.17, hx) * (region == "muzzle"))
		# The shade under the brows, dark towards the nose.
		for e in self.eyes.values():
			c = to_head(e["c"] / self.K)
			col = mix(col, col * 0.45, 0.7 * soft(c + np.array([-e["sx"] * 0.04, 0.0, 0.085]), (0.13, 0.2, 0.038), 0.5, H - np.stack([np.zeros(len(H)), np.zeros(len(H)), 0.3 * (hx - 0.18)], 1)) * (region == "head"))
			# A black rim, that runs on to the muzzle at the inner corner.
			near = _len(H - c) < 2 * self.EYE["r"] / self.K / HEAD_S
			over = np.where(near, self.almond((H - c) * HEAD_S * self.K / e["r"], e)[2], 9)
			col = mix(col, C["liner"], 0.94 * smoothstep(0.2, 0.1, over + 0.5 * rag) * head)
			a, b = c + np.array([-e["sx"] * 0.07, 0.06, -0.04]), c + np.array([-e["sx"] * 0.115, 0.17, -0.13])
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.85 * smoothstep(0.027, 0.016, _len(H - (a + t[:, None] * (b - a))) + 0.012 * t) * (region == "head"))
		# Frown furrows between the brows and wrinkles on the nose bridge.
		for x0, x1, z0, z1, a in ((0.035, 0.06, 3.13, 3.27, 0.3), (0.1, 0.125, 3.14, 3.23, 0.2)):
			t = np.clip((hz - z0) / (z1 - z0), 0, 1)
			col = mix(col, col * 0.45, a * smoothstep(0.02, 0.004, np.abs(hx - x0 - (x1 - x0) * t)) * smoothstep(0, 0.25, t) * smoothstep(1, 0.6, t) * (region == "head") * (hy > 2.4))
		# Toes.
		col = mix(col, C["paw"], 0.7 * (region == "paw") * smoothstep(0.35, 0.15, z))
		for g, r in ((FRONT["ground"], self.CAT["front_paw"]), (BACK["ground"], self.CAT["back_paw"])):
			for i in (-1, 0, 1):
				gap = smoothstep(0.016, 0.005, np.abs(ax - LEG_X - i * self.CAT["toe"] * r[0] / self.CAT["front_paw"][0])) * smoothstep(g + 0.2, g + 0.28, y) * smoothstep(g + 0.52, g + 0.47, y)
				col = mix(col, col * 0.45, gap * (region == "paw") * (z < 0.27))
		# The hair itself: every tuft dark at its root and light at its tip, strands over it.
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		bare = np.maximum(pad, self.on["lid"] * 1.0)
		fine = np.where(mane | (region == "tuft"), 0.2, np.where(face, 0.09, 0.11)) * (1 - bare)
		big = np.where(mane | (region == "tuft"), 0.08, np.where(face, 0.05, 0.07)) * (1 - bare) * (region != "paw")
		col = col * (light * (1 + fine * strands + big * tuft) * (1 + 0.12 * slow) * (1 - np.where(ear, 0.15, np.where(mane, 0.36, 0.42)) * crease))[:, None]
		tips = np.clip(0.5 * tuft + 0.5 * strands, 0, 1) * (1 - bare) * ~mane * ~ear
		col = mix(col, np.minimum(col * 1.1 + 0.05, 1), 0.55 * tips)
		# Inside the mouth: whatever the closed lips hide.
		deep = smoothstep(-0.012, -0.03, inside_mouth) * (hy > 2.26) * head
		m = mix(np.tile(C["gum"], (len(P), 1)), C["mouth"] * 0.6, smoothstep(2.64, 2.38, hy))
		m = mix(m, C["tongue"], smoothstep(0.12, 0.09, hx) * smoothstep(2.8, 2.75, hy) * (nz > 0.2))
		deep = deep * (1 - smoothstep(0.2, 0.26, hx) * smoothstep(2.52, 2.44, hy))  # nothing dark at the corners of the lips
		col = mix(col, m, deep)
		return mix(col, C["tooth"], self.on[TOOTH] * 1.0)

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], glow=C["glow"], ball=rgb(26, 19, 18), lid=1.0)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z)) * k

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip in self.GAIT:
			return self.gait_body(clip, t)
		if clip == "Idle":
			# Chest up; a glance to one side, then a slow sweep to the other. The tuft flicks now and then. The first two seconds
			# stay almost straight ahead: the squint plays over them, with the camera on one eye.
			# Every channel is 0 at frame 0: Startle starts from there.
			br = s(2)
			proud = 0.5 - 0.5 * c(0)
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * (1 - proud)
			look = spline(f, [(0, 0), (16, 5), (32, 5), (53, -14), (62, -12)], 72)
			late = spline(f, [(0, 0), (19, 4), (35, 5), (56, -13), (65, -9)], 72)
			b["Spine"] = (Rx(0.8 * br), None)
			b["Chest"] = (Rx(1.5 * proud + 0.7 * br), v(0, 0, 0.014 * br))
			b["Neck"] = (Rz(0.8 * late) @ Rx(3 * proud + 1.2 * br), None)
			b["Head"] = (Rz(1.1 * look) @ Ry(-0.18 * late) @ Rx(-1 * proud + 1.5 * lag(0.1)), None)
			ears(Rz(14 * pulse(t, 0.3, 0.05)) @ Rx(8 * pulse(t, 0.3, 0.05)), Rz(-14 * pulse(t, 0.74, 0.05)) @ Rx(8 * pulse(t, 0.74, 0.05)))
			flick = pulse(t, 0.5, 0.1) - 0.7 * pulse(t, 0.6, 0.09)
			tail(Rz(6 * s(1)), Rz(8 * lag(0.1)), Rz(11 * lag(0.2) + 10 * flick), Rz(12 * lag(0.3) + 26 * flick) @ Rx(6 * s(1)))
		elif clip == "Graze":
			# Low on the forelegs: three slow sniffs along the ground, then steady lapping.
			lap = s(8) * (0.35 + 0.65 * smoothstep(0.3, 0.4, t) * smoothstep(1.0, 0.92, t))
			sniff = pulse(t, 0.08, 0.05) + pulse(t, 0.18, 0.05) + pulse(t, 0.28, 0.05)
			b["Hips"] = (Rx(-5), v(0, 0, -0.08))
			b["Spine"] = (Rx(-6 + 0.6 * s(2)), None)
			b["Chest"] = (Rx(-11 + 0.6 * s(2)), v(0, 0, -0.27))
			b["Neck"] = (Rz(10 * s(1)) @ Rx(-40 + 1.5 * s(2)), v(0, 0.1, -0.04))
			b["Head"] = (Rz(5 * s(1, 0.12)) @ Rx(20 + 3 * lap + 5 * sniff), v(0, 0.05, 0))
			b["Jaw"] = (Rx(-4 - 7 * max(0.0, lap)), None)
			ears(Rx(-4 - 16 * pulse(t, 0.42, 0.05)), Rx(-4 - 16 * pulse(t, 0.8, 0.05)))
			tail(Rz(6 * s(1)), Rz(8 * s(1, -0.1)), Rz(12 * s(1, -0.2)), Rz(18 * s(2, -0.3)) @ Rx(-6))
		elif clip == "Startle":
			# Flinch and crouch, a heavy hop, land wide, then the roar with the whole forehand behind it.
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.18), (6, -0.28), (8, -0.06), (10.5, 0.46), (12, 0.52), (14, 0.28), (16, -0.08), (18, -0.24), (22, -0.12), (31, -0.1), (36, 0))
			roar = q((0, 0), (15, 0), (19, 0.8), (22, 1), (29, 0.95), (33, 0.25), (36, 0))
			shake = roar * math.sin(TAU * f / 4.5)
			b["Hips"] = (Rx(q((0, 0), (5, -4), (9, 9), (13, 3), (18, -3), (24, 4), (30, 4), (36, 0))), v(0, q((0, 0), (6, -0.12), (13, -0.05), (20, 0.06), (30, 0.05), (36, 0)), rise))
			b["Spine"] = (Rx(q((0, 0), (6, 4), (10, 4), (14, -6), (18, -5), (23, 3), (30, 3), (36, 0))), None)
			b["Chest"] = (Ry(1.6 * shake) @ Rx(q((0, 0), (6, 4), (10, 5), (14, -5), (18, -8), (23, 5), (30, 5), (36, 0))), v(0, 0.05 * roar, 0))
			b["Neck"] = (Rz(2 * shake) @ Rx(q((0, 0), (4, 14), (8, 10), (13, 2), (17, -16), (22, -5), (29, -7), (36, 0))), v(0, 0.14 * roar, 0.02 * roar))
			b["Head"] = (Rz(3 * shake) @ Ry(5 * roar * math.sin(TAU * f / 4.5 + 0.8)) @ Rx(q((0, 0), (4, -10), (9, 2), (14, 4), (17, -4), (22, 19), (29, 17), (33, 3), (36, 0))), v(0, 0.08 * roar, 0))
			b["Jaw"] = (Rx(q((0, 0), (5, -2), (11, -7), (16, -4), (21, -20), (25, -18.5), (29, -20), (33, -5), (36, 0))), None)
			ears(Rx(q((0, 0), (3, 30), (8, 42), (15, 20), (22, 40), (30, 34), (36, 0))))
			puff = q((0, 0), (5, 6), (11, 30), (17, 12), (23, 26), (30, 18), (36, 0))
			tail(Rx(-1.2 * puff), Rx(-0.8 * puff), Rx(-0.3 * puff) @ Rz(8 * shake), Rx(0.4 * puff) @ Rz(16 * shake))
		elif clip == "Struggle":
			# Rears and swats with each paw, throwing its weight back against the rope twice a loop.
			pull = 0.5 + 0.5 * s(2, 0.05)
			up = 19 + 11 * pull
			tw = 8 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.62), v(0.04 * s(1), -0.04 - 0.2 * pull, -0.16 + 0.07 * pull))
			b["Spine"] = (Rz(-tw) @ Ry(5 * s(1, 0.1)) @ Rx(up * 0.28), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(8 * s(1, 0.15)) @ Rx(up * 0.14), None)
			b["Neck"] = (Rz(16 * s(1, 0.35)) @ Rx(-20 + 16 * pull), None)
			b["Head"] = (Rz(15 * s(1, 0.25)) @ Ry(-13 * s(1, 0.25)) @ Rx(-8 + 15 * s(2, -0.07)), None)
			b["Jaw"] = (Rx(-9 - 6 * pull), None)
			ears(Rx(44 + 8 * s(2)))
			tail(Rz(18 * s(2)) @ Rx(-12), Rz(20 * s(2, -0.12)), Rz(24 * s(2, -0.24)), Rz(30 * s(2, -0.36)))
		elif clip == "Exhausted":
			# Big open-mouthed breaths that lift the whole ribcage; the head and tail just hang.
			br = s(4) + 0.2 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(2.5 * sway) @ Rx(1), v(0.03 * sway, 0, -0.2 + 0.016 * br))
			b["Spine"] = (Rx(-3 + 1.8 * br), v(0, 0, 0.028 * br))
			b["Chest"] = (Ry(-1 * sway) @ Rx(-4 + 1.6 * br), v(0, 0, -0.12 + 0.034 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-38 + 3.5 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(20 + 3.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-9 - 3 * s(4, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-16), Rx(20 + 3 * br) @ Ry(16))
			tail(Rx(12 + 1.5 * sway), Rx(3), Rz(4 * sway) @ Rx(-4), Rz(6 * s(1, -0.1)) @ Rx(-10))
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		k = self.K
		front = leg["front"]
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle":
			q = lambda *p: spline(f, p)
			air = q((0, 0), (7, 0), (11, 1), (13, 1), (16, 0), (36, 0))
			return self.air_follow(P, leg, dy=(0.14 if front else -0.08) * air * k, dz=0.05 * air * k, pitch=-34 if front else -26, blend=0.2 * k)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (t + (0.1 if key == "FL" else 0.6)))  # one heavy swat of each paw a loop
			return self.air_follow(P, leg, dy=(0.05 + 0.7 * w) * k, dz=(0.4 + 0.6 * w) * k, dx=-side * 0.16 * w * k, pitch=-34 + 66 * w, blend=0.05 * k)
		return None


class Lioness(Lion):
	VARIANTS = ["Lioness"]
	CLIP_FILES = False
	MANE = False
	TUFTS = 1230
	CAT = cat_legs.LIONESS
	EAR = np.array((0.395, 2.04, 3.27))
	EAR_S = 1.24
	TRIS = 4300
	SIZE = ((1.4, 2.2), (8.8, 9.6), (4.4, 4.9))


def main():
	args = sys.argv[1:]
	if "--draft" in args:
		names = args[args.index("--variant") + 1].split(",") if "--variant" in args else []
		os.makedirs("/tmp/z6/Lion", exist_ok=True)
		(Lioness if names == ["Lioness"] else Lion)(1.5).draft(args)
		return
	if "--preview-only" not in args:
		for cls in (Lion, Lioness):
			a = cls()
			a.build(a.VARIANTS, Z.OUT_TEX)
			fields = a.luau()
			a.verify(a.export_all())
			if cls is Lion:
				print("\nAnimals.SPECIES.Lion:\n\t" + "\n\t".join(fields))
			else:
				print("\nAnimals.VARIANT_NECKS.Lion_Lioness (her eyes are the lion's):\n\t" + "\n\t".join(x for x in fields if x.startswith(("neck", "eyes"))))
	if "--preview" in args or "--preview-only" in args:
		a = Lion()
		a.VARIANTS = Lion.VARIANTS + Lioness.VARIANTS  # she stands in the line-up too
		a.previews()


if __name__ == "__main__":
	main()
