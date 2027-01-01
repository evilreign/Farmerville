"""Rough clay shapes of the animals remade from Alex's photos (animal-fixes/references/<animal>/pick-*.jpg).

    python assets/blender/rough_shapes.py Warthog Koala --out /tmp/rough      # a sheet of each, no colours or rig

Each function reads its proportions off the photos. Needs scipy and scikit-image besides bpy.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from rough_kit import Rough, cells  # noqa: E402
import sculpt as S  # noqa: E402

sm = S.smooth


def toes(r, x, y, z, n, spread, size, k=0.1, fan=0.0, turn=0):
	"""A row of toes across the front of a foot (right side; mirrored)."""
	for i in range(n):
		q = i / (n - 1) * 2 - 1 if n > 1 else 0
		r.lump((x + q * spread, y - abs(q) * spread * 0.35 + 0, z), size, (0, 0, -q * fan + turn), k, mirror=True)


def claws(r, x, y, z, n, spread, length, rad, drop=0.5, fan=0.3):
	for i in range(n):
		q = i / (n - 1) * 2 - 1 if n > 1 else 0
		a = (x + q * spread, y - abs(q) * spread * 0.35, z)
		r.strand([a, (a[0] + q * fan * length * 0.5, a[1] + length * 0.6, z), (a[0] + q * fan * length, a[1] + length, z - drop * length)], [rad, rad * 0.8, rad * 0.15], "horn", 6, mirror=True)


def hooves(r, x, y, w, l, h, gap):
	"""Two hard toes, flat on the ground."""
	with r.on("hoof"):
		for t in (-1, 1):
			r.loft([(x + t * gap * .85, y - l * .12, h, w * .8, l * .74), (x + t * gap, y + l * .02, h * .45, w * .95, l * .92), (x + t * gap * 1.04, y + l * .08, -.05, w, l)], .03, True, sq=2.5)


def furry(r, where, size, amount, seed=3):
	"""Clumps of fur in the surface itself, long in the way the hair lies (back and down)."""
	def f(P):
		q = np.stack([P[:, 0] * 1.5, P[:, 1] * .55 + P[:, 2] * .35, P[:, 2] * 1.15 - P[:, 1] * .55], 1) / size
		return amount * (S.ridges(q, 2, seed) * 2 - 1) * where(P)
	r.dent(f)


# ---------------------------------------------------------------------------
def cow():
	r = Rough((-4, -9, -0.3), (4, 12.5, 12.5), 0.1)
	# Long level back, deep barrel, square hips with the pin bones, brisket low between the front legs.
	r.loft([(0, -6.3, 7.9, 1.5, 1.7), (0, -5, 7.65, 2.0, 2.3), (0, -2.6, 7.1, 2.45, 2.85), (0, 0, 6.85, 2.6, 3.1), (0, 2.6, 6.85, 2.2, 3.1), (0, 4.6, 7.1, 1.75, 2.75), (0, 5.6, 7.3, 1.25, 2.1)], egg=0.16, sq=2.3)
	r.lump((1.3, -3.6, 9.1), (0.8, 1.0, 0.7), k=1.5, mirror=True)
	r.lump((0.7, -6.4, 8.7), (0.6, 0.7, 0.6), k=1.2, mirror=True)
	r.lump((0, 3.2, 9.5), (0.7, 1.7, 0.6), k=0.9)
	r.loft([(0, 3.8, 4.4, 0.8, 0.9), (0, 5.4, 4.6, 0.65, 1.0), (0, 6.6, 5.7, 0.5, 0.8)], 0.8)
	# neck
	r.loft([(0, 4.2, 7.7, 1.5, 2.4), (0, 6.0, 8.5, 1.05, 1.9), (0, 7.6, 9.4, 0.85, 1.35), (0, 8.4, 9.9, 0.8, 1.05)], 0.8)
	r.loft([(0, 5.6, 6.0, 0.3, 0.7), (0, 7.2, 7.5, 0.2, 0.6), (0, 8.2, 8.4, 0.25, 0.4)], 0.6)
	# head: long and flat in front, broad over the eyes, narrow below them, wide square muzzle
	r.loft([(0, 8.45, 10.3, 0.9, 0.8), (0, 9.0, 9.95, 1.16, 1.05), (0, 9.6, 9.3, 1.0, 1.05), (0, 10.25, 8.55, 0.78, 0.88), (0, 10.8, 7.9, 0.84, 0.86), (0, 11.15, 7.5, 0.9, 0.84)], 0.3, sq=2.8)
	r.lump((0, 8.45, 10.95), (0.6, 0.5, 0.42), k=0.5)
	r.lump((0.62, 9.05, 8.95), (0.5, 0.85, 0.85), (-40, 0, 0), 0.4, True)   # cheeks
	r.loft([(0, 9.2, 8.6, 0.72, 0.6), (0, 10.0, 7.7, 0.56, 0.5), (0, 10.75, 7.0, 0.66, 0.4)], 0.3)
	r.lump((1.0, 9.3, 10.05), (0.3, 0.45, 0.26), (-45, 0, 0), 0.25, True)
	with r.on("nose"):   # the wet pad between and over the nostrils
		r.loft([(0, 11.5, 8.35, .42, .14), (0, 11.82, 7.95, .74, .2), (0, 11.93, 7.5, .62, .2), (0, 11.85, 7.2, .4, .14)], .05, sq=2.6)
		r.lump((0.5, 12.05, 7.95), (0.19, 0.2, 0.13), (0, 35, 0), 0.06, True, dig=True)
	r.groove([(-.98, 7.5), (-.6, 6.98), (0, 6.92), (.6, 6.98), (.98, 7.5)], .05)
	r.eye((1.06, 9.38, 9.72), 0.25)
	r.loft([(0.9, 8.5, 10.25, 0.25, 0.3), (1.7, 8.35, 10.25, 0.24, 0.6), (2.5, 8.25, 10.05, 0.2, 0.68), (3.15, 8.2, 9.8, 0.14, 0.42), (3.45, 8.2, 9.7, .08, .12)], 0.2, True)
	r.lump((2.3, 8.62, 10.05), (.85, .24, .4), (0, 14, 0), .12, True, dig=True)
	# legs
	r.loft([(1.25, 3.5, 7.6, 0.85, 1.7), (1.5, 3.7, 5.6, 0.85, 1.35), (1.45, 3.55, 4.0, 0.62, 0.85), (1.4, 3.55, 2.75, 0.5, 0.56), (1.4, 3.5, 2.35, 0.46, 0.5), (1.4, 3.4, 1.6, 0.33, 0.37), (1.4, 3.4, 0.95, 0.4, 0.43), (1.4, 3.6, 0.5, 0.42, 0.5)], 0.45, True)
	r.loft([(1.25, -4.7, 7.6, 1.0, 2.1), (1.5, -4.7, 5.8, 1.0, 1.75), (1.45, -5.1, 4.4, 0.68, 1.05), (1.4, -5.8, 3.3, 0.44, 0.7), (1.4, -5.85, 2.8, 0.42, 0.58), (1.4, -5.55, 1.8, 0.34, 0.42), (1.4, -5.35, 0.95, 0.41, 0.45), (1.4, -5.1, 0.5, 0.43, 0.52)], 0.5, True)
	hooves(r, 1.4, 3.75, .27, .66, .62, .26)
	hooves(r, 1.4, -5.0, .27, .66, .62, .26)
	# udder, tail
	r.lump((0, -3.0, 4.2), (1.15, 1.5, 1.0), k=0.4)
	for y in (-2.4, -3.5):
		r.loft([(0.5, y, 3.5, .2, .2), (0.55, y, 2.85, .13, .13)], 0.15, True)
	r.loft([(0, -6.8, 9.3, .3, .35), (0, -7.5, 8.9, .24, .24), (0, -7.75, 7.2, .2, .2), (0, -7.7, 5, .15, .15), (0, -7.7, 4, .13, .13)], 0.25)
	r.loft([(0, -7.7, 4.1, .15, .15), (0, -7.75, 3.2, .34, .34), (0, -7.7, 2.2, .24, .24), (0, -7.65, 1.7, .06, .06)], 0.15)
	return r, 10, 4.2, 9000, (0, 9.9, 9.0), 6.5


def koala():
	r = Rough((-6, -10, -0.3), (6, 10.5, 14), 0.1)
	# A round heavy body, higher at the rump than a dog's, no tail, long strong arms.
	r.loft([(0, -5.6, 5.2, 2.3, 2.4), (0, -4.0, 5.8, 3.3, 3.6), (0, -1.4, 6.5, 3.5, 3.6), (0, 1.8, 6.8, 3.1, 3.15), (0, 4.0, 7.2, 2.5, 2.6)], egg=0.08)
	r.loft([(0, 3.0, 7.4, 2.5, 2.6), (0, 5.2, 8.4, 2.3, 2.4)], 0.9)
	# head: broad, flat in front, full cheeks
	r.lump((0, 6.0, 9.3), (2.75, 2.35, 2.5), k=0.6)
	r.lump((1.35, 6.6, 8.5), (1.35, 1.55, 1.45), k=0.5, mirror=True)
	r.loft([(0, 7.2, 8.6, 1.25, 1.3), (0, 8.5, 8.2, 1.0, 0.95)], 0.5)
	r.lump((0, 8.05, 7.35), (0.85, 0.85, 0.55), k=0.3)
	# the nose: a tall smooth spoon from between the eyes to the lip
	with r.on("nose"):
		r.loft([(0, 8.1, 9.95, 0.42, 0.3), (0, 8.75, 9.4, 0.62, 0.5), (0, 9.2, 8.6, 0.76, 0.6), (0, 9.2, 8.1, 0.68, 0.5)], 0.07)
		r.lump((0.36, 9.68, 8.0), (.17, .22, .12), k=.06, mirror=True, dig=True)
	r.groove([(-1.15, 7.75), (-.6, 7.42), (0, 7.5), (.6, 7.42), (1.15, 7.75)], .05)
	r.lump((1.35, 7.95, 9.75), (0.48, 0.35, 0.4), k=0.2, mirror=True, dig=True)
	r.eye((1.3, 7.85, 9.72), 0.33)
	# ears: big round cups on the sides of the head
	r.lump((3.05, 5.7, 10.5), (1.6, 0.65, 1.6), (0, 20, -18), 0.35, True)
	r.lump((3.1, 6.38, 10.45), (1.0, 0.5, 1.0), (0, 20, -18), 0.2, True, dig=True)
	# arms and legs
	r.loft([(2.1, 2.6, 6.8, 1.5, 1.9), (2.75, 2.9, 5.0, 1.35, 1.55), (2.8, 2.6, 3.2, 1.1, 1.2), (2.65, 3.2, 1.6, 0.9, 0.95), (2.6, 3.9, 0.75, 0.9, 0.95)], 0.6, True)
	r.loft([(2.1, -4.3, 5.4, 1.7, 2.5), (2.9, -3.4, 3.8, 1.45, 2.1), (2.9, -4.3, 2.1, 1.1, 1.35), (2.8, -4.5, 1.1, 0.95, 1.1), (2.8, -3.6, 0.65, 0.95, 1.2)], 0.6, True)
	for y in (4.6, -2.7):
		toes(r, 2.7, y, 0.5, 4, 0.72, (0.3, 0.72, 0.42), fan=14)
		claws(r, 2.7, y + 0.6, 0.55, 4, 0.78, 0.75, 0.17, drop=0.6)
	furry(r, lambda P: sm(P[:, 2], 1.0, 2.2) * (1 - .8 * sm(P[:, 1], 6.4, 7.4)), .72, .2)
	ear = lambda P: np.hypot(np.abs(P[:, 0]) - 3.0, P[:, 2] - 10.5)
	def rim(P, N):
		ax = np.abs(P[:, 0])
		return sm(ear(P), .55, 1.2) * (ear(P) < 2.0) * (P[:, 1] > 4.8) * (P[:, 1] < 6.7) * ((ax > 2.5) | (P[:, 2] > 11.5))
	out = lambda P, N: np.stack([np.sign(P[:, 0]) * (np.abs(P[:, 0]) - 2.7), 0 * P[:, 0] + .1, P[:, 2] - 10.4], 1)
	tuft(r, rim, out, .85, 0.22, 230)
	flow = lambda P, N: np.stack([P[:, 0] * 0.12, -0.9 - 0 * P[:, 0], -0.75 - 0 * P[:, 0]], 1)
	r.coat(lambda P, N: 0.6 * (N[:, 2] < .25) * sm(P[:, 2], 1.6, 3.0) * (1 - sm(P[:, 1], 6.0, 7.0)) * (ear(P) > 1.9), flow, 1.35, 0.26, 200, lift=0.06, gap=0.8)
	r.coat(lambda P, N: 1.0 * (N[:, 2] < 0.2) * (P[:, 1] > 2.5) * (P[:, 1] < 7.3) * (P[:, 2] > 4.2) * (P[:, 2] < 8) * (np.abs(P[:, 0]) < 2.4), lambda P, N: np.stack([P[:, 0] * .2, -.3 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), 1.4, .2, 60, lift=.12, gap=.48)
	return r, 12.3, 2.5, 9000, (0, 6.9, 9.6), 9


def tuft(r, where, out, length, width, count):
	"""Locks that stick straight out, as round a koala's ears."""
	v, _ = r.c.mesh()
	N = r.normal(v)
	gen = np.random.default_rng(3)
	idx = gen.permutation(len(v))
	idx = idx[gen.random(len(v)) < where(v, N)[idx]]
	kept = []
	for i in idx:
		if len(kept) >= count:
			break
		if kept and min(((np.array(kept) - v[i]) ** 2).sum(1)) < (width * 0.95) ** 2:
			continue
		kept.append(v[i])
		d = out(v[i][None], N[i][None])[0]
		d = d / (np.linalg.norm(d) + 1e-9) + gen.normal(0, .2, 3)
		L = length * (0.7 + 0.6 * gen.random())
		p = v[i]
		r.strand([p - d * width * .6, p + d * L * .4, p + d * L * .75 + (0, 0, -.04 * L), p + d * L + (0, 0, -.12 * L)], [width, width * .95, width * .7, width * .22], "hair", 3, .6, up=(0, 1, 0), n=4)
	print("   tufts", len(kept))


def tortoise():
	r = Rough((-5.5, -7.5, -0.2), (5.5, 10.5, 9), 0.08)
	# soft body first
	r.loft([(0, -3.3, 2.5, 2.3, .8), (0, 0, 2.5, 3.0, 1.0), (0, 3.4, 2.7, 2.1, 1.0)], 0.3)
	# the neck comes out of a soft wrinkled collar under the shell's brow
	r.loft([(0, 3.2, 3.2, 1.7, 1.1), (0, 4.8, 3.65, 1.15, 1.0), (0, 6.2, 4.5, 0.85, 0.85), (0, 7.3, 5.4, 0.72, 0.74), (0, 7.9, 5.75, 0.72, 0.7)], 0.6)
	r.dent(lambda P: 0.035 * np.sin((P[:, 1] * 0.85 + P[:, 2] * 0.55) * 10 + 1.1 * np.sin(P[:, 0] * 2)) * sm(P[:, 1], 3.9, 4.6) * (1 - sm(P[:, 1], 7.1, 7.6)))
	r.loft([(0, 7.7, 5.85, 0.78, 0.72), (0, 8.5, 5.9, 0.86, 0.72), (0, 9.25, 5.72, 0.7, 0.62), (0, 9.5, 5.62, 0.58, 0.56)], 0.3, sq=2.5)
	r.lump((0.6, 8.75, 6.25), (0.3, 0.42, 0.24), (0, 0, 15), 0.2, True)
	r.groove([(8.35, 5.62), (8.9, 5.5), (9.4, 5.45), (9.9, 5.42)], .04, side=True)
	r.groove([(-.5, 5.42), (0, 5.38), (.5, 5.42)], .04)
	r.lump((.16, 10.0, 5.82), (.09, .12, .08), k=.05, mirror=True, dig=True)
	r.eye((0.68, 8.85, 6.08), 0.21)
	# columns for legs, the front ones bowed out
	r.loft([(1.7, 2.2, 2.4, 1.0, 1.1), (2.5, 3.2, 2.0, 1.0, 1.1), (2.95, 4.0, 1.3, 0.92, 1.0), (3.05, 4.35, 0.5, 1.0, 1.08), (3.05, 4.4, 0, 1.05, 1.12)], 0.4, True)
	r.loft([(1.7, -2.5, 2.4, 1.0, 1.1), (2.3, -3.2, 2.0, 1.0, 1.1), (2.55, -3.8, 1.2, 0.95, 1.0), (2.55, -3.7, 0.5, 1.0, 1.08), (2.55, -3.65, 0, 1.05, 1.12)], 0.4, True)
	for x, y, n in ((3.05, 5.4, 5), (2.55, -2.65, 4)):
		for i in range(n):
			q = i / (n - 1) * 2 - 1
			with r.on("horn"):
				r.lump((x + q * 0.74, y - abs(q) * 0.36, 0.2), (0.2, 0.36, 0.3), (0, 0, -q * 25), 0.04, True)
	gen = np.random.default_rng(1)
	v, _ = r.c.mesh()
	leg = v[(np.abs(v[:, 0]) > 2.0) & (v[:, 2] < 3.1) & (v[:, 2] > 0.6)]
	seeds = leg[gen.permutation(len(leg))]
	keep = []
	for p in seeds:
		if all(((p - q) ** 2).sum() > 0.17 for q in keep):
			keep.append(p)
		if len(keep) > 420:
			break
	r.dent(lambda P: np.where((np.abs(P[:, 0]) > 2.0) & (P[:, 2] < 3.1) & (P[:, 2] > 0.6), 0.1 * sm(cells(P, np.array(keep))[2], 0, 0.16) - 0.05, 0))
	r.loft([(0, -3.9, 2.4, .5, .5), (0, -5.2, 1.9, .32, .32), (0, -5.7, 1.3, .1, .1)], .3)
	# The shell: a high dome of raised plates with a flared rim that lifts over the neck.
	seeds = [(0, y, z) for y, z in ((4.0, 5.6), (2.15, 7.6), (0, 8.2), (-2.15, 7.6), (-4.1, 5.6))]
	seeds += [(sx * x, y, z) for sx in (1, -1) for x, y, z in ((2.75, 2.9, 5.1), (3.45, 1.0, 5.7), (3.45, -1.1, 5.7), (2.75, -3.0, 5.1))]
	seeds = np.array(seeds, float)
	edge = []
	for i in range(22):
		a = math.tau * (i + 0.5) / 22
		edge.append((3.95 * math.sin(a), 5.25 * math.cos(a), 3.0))
	edge = np.array(edge)
	allseeds = np.concatenate([seeds, edge])

	def shell(P):
		x, y, z = P.T
		base = 2.2 + 0.75 * sm(y, 3.4, 5.4) * (1 - sm(np.abs(x), 1.2, 2.8)) + 0.3 * (1 - sm(y, -5.4, -3.6)) + .25 * sm(y, 2.2, 3.8)
		flare = 0.5 * (1 - sm(z - base, 0, 1.1)) ** 2
		a, b, c = 3.8, 5.0, 5.2
		q = np.stack([x / a, y / b, (z - 2.5) / c], 1)
		e = (np.abs(q[:, 0]) ** 2.25 + np.abs(q[:, 1]) ** 2.25 + np.abs(q[:, 2]) ** 2.25) ** (1 / 2.25)
		d = (e - 1) * 3.9 - flare
		i, d1, gap = cells(P, allseeds)
		big = i < len(seeds)
		bump = np.where(big, 0.15 * sm(gap, 0.0, 0.32) + 0.09 * sm(gap, 0.2, 1.6) + .012 * np.cos(gap * 13) * sm(gap, .3, .6), 0.13 * sm(gap, 0.0, 0.26))
		d = d - bump + 0.16
		cut = base - z
		k = 0.12
		h = np.maximum(k - np.abs(d - cut), 0) / k
		return np.maximum(d, cut) + h * h * k * 0.25
	with r.on("shell"):
		r.field(shell, 0.05)
	r.most = dict(shell=6000, horn=900)
	return r, 7.7, 3.2, 7000, (0, 7.9, 5.3), 5.5


def armadillo():
	r = Rough((-4.3, -15, -0.2), (4.3, 10.5, 8.6), 0.07)
	# what is under the shell
	r.loft([(0, -4, 3.2, 2.1, 1.4), (0, 0, 3.1, 2.2, 1.5), (0, 4, 3.2, 1.7, 1.4)], 0.3)
	# head: a long wedge with a plated forehead, small low eyes and a pig's nose
	r.loft([(0, 3.6, 3.8, 1.3, 1.3), (0, 5.0, 4.1, 1.05, 1.15)], .5)
	r.loft([(0, 5.0, 4.3, 1.05, 1.1), (0, 6.0, 4.1, 1.02, 1.0), (0, 7.1, 3.45, 0.7, 0.68), (0, 8.2, 2.75, 0.42, 0.4), (0, 8.95, 2.35, 0.33, 0.32)], 0.35)
	r.lump((0, 9.15, 2.28), (0.36, 0.2, 0.32), (-25, 0, 0), .08)
	r.lump((.14, 9.33, 2.27), (.08, .1, .1), k=.03, mirror=True, dig=True)
	r.groove([(7.1, 2.98), (7.9, 2.62), (8.9, 2.16)], .03, side=True)
	def helmet(P):
		x, y, z = P.T
		# the head's own surface, a step outside it, only on top
		d = r.c.d.reshape(-1) - 0.16
		line = 4.35 - 0.52 * (y - 5.0)
		return np.maximum(np.maximum(d, line - z), np.maximum(y - 7.9, 4.9 - y + .25 * np.abs(x)))
	r.field(helmet, 0.05)
	r.eye((0.93, 6.45, 3.72), 0.19)
	# ears: tall, close together, like rolled leaves
	r.loft([(0.42, 5.0, 5.0, 0.28, 0.25), (0.66, 4.85, 5.8, 0.52, 0.2), (0.82, 4.75, 6.6, 0.48, 0.16), (0.88, 4.7, 7.3, 0.16, 0.1)], 0.12, True)
	r.loft([(0.62, 5.1, 5.5, .2, .1), (0.76, 5.0, 6.1, .33, .12), (0.86, 4.9, 6.75, .24, .1)], .08, True, dig=True)
	# legs: short, scaly, with long digging claws
	r.loft([(1.5, 3.0, 3.0, 0.85, 0.9), (1.75, 2.8, 1.9, 0.68, 0.72), (1.75, 3.1, 1.0, 0.5, 0.52), (1.75, 3.45, 0.42, 0.55, 0.62)], 0.3, True)
	r.loft([(1.6, -3.3, 3.1, 1.0, 1.3), (1.85, -2.9, 2.1, 0.8, 0.95), (1.85, -3.7, 1.15, 0.52, 0.6), (1.85, -3.4, 0.42, 0.56, 0.75)], 0.3, True)
	for y, L, n in ((3.95, 0.95, 4), (-2.75, 0.6, 5)):
		x = 1.75 if y > 0 else 1.85
		toes(r, x, y, 0.32, n, 0.42, (0.17, 0.42, 0.26), k=.06, fan=12)
		claws(r, x, y + 0.3, 0.36, n, 0.45, L, 0.13, drop=0.34)
	# tail in rings
	tail = [(0, -4.6, 3.6, 1.0, 1.0), (0, -5.9, 2.75, 0.82, 0.82), (0, -7.6, 1.7, 0.6, 0.6), (0, -9.8, 0.9, 0.38, 0.38), (0, -12.2, 0.55, 0.2, 0.2), (0, -14.3, 0.45, 0.07, 0.07)]
	r.loft(tail, .1, n=70)
	def rings(P):
		t = -P[:, 1] * 0.86 - P[:, 2] * 0.5
		f = (t / 0.62) % 1.0
		on = sm(-P[:, 1], 5.1, 5.5) * (1 - sm(-P[:, 1], 11, 13))
		return on * (0.14 * f ** 2 - 0.05)
	r.dent(rings)
	# THE SHELL: shoulder shield, nine sliding bands, hip shield. Hangs low over the sides, stands off the legs, with a thick lip.
	def shell(P):
		x, y, z = P.T
		base = np.where(y > 0, 1.9 + 0.5 * np.exp(-((y - 0.2) / 1.1) ** 2), 2.1 + 0.3 * np.exp(-(y / 1.1) ** 2)) + 1.5 * sm(-y, 3.6, 5.0) + 1.5 * sm(y, 3.8, 5.0)
		e = (np.abs(x / 3.3) ** 2.15 + np.abs((y + .05) / 5.25) ** 2.2 + np.abs(np.maximum(z - 2.4, 0) / 5.0) ** 2.15) ** (1 / 2.17)
		d = (e - 1) * 3.2
		# bands: each one slides under the one before it
		t = (2.0 - y) / 0.5
		mid = (t > 0) & (t < 9)
		step = np.where(mid, 0.26 * np.sqrt(np.abs(np.sin(np.pi * t))) - .14, 0.08)
		step = step + 0.1 * np.exp(-((y - 2.2) / .2) ** 2) + 0.08 * np.exp(-((y + 2.75) / .2) ** 2)
		d = d - step
		# the plates of the shields: rows of bumps
		ang = np.arctan2(x, np.maximum(z - 1.6, .05))
		row = (y / 0.5)
		u = ang * 6.5 + 0.5 * (np.floor(row) % 2)
		b = np.hypot((u % 1.0) - .5, (row % 1.0) - .5)
		d = d - np.where(mid | (np.abs(y) > 4.7), 0, 0.06 * (1 - sm(b, 0.25, 0.5)))
		lip = 0.14 * np.exp(-((z - base - 0.12) / .16) ** 2)
		d = d - lip
		inner = d + 0.55
		s = np.maximum(d, -np.where(z < base + 1.2, inner, 9))  # hollow below
		cut = base - z
		k = .1
		hh = np.maximum(k - np.abs(s - cut), 0) / k
		return np.maximum(s, cut) + hh * hh * k * .25
	with r.on("shell"):
		r.field(shell, 0.03)
	r.most = dict(shell=11000)
	return r, 7.4, 1.8, 6500, (0, 6.6, 4.3), 6.5


def vulture():
	r = Rough((-5, -9.5, -0.2), (5, 4.5, 11), 0.075)
	# body: leaning, deep chest, hunched shoulders
	r.loft([(0, -4.4, 3.5, 0.8, 0.6), (0, -2.9, 4.1, 1.5, 1.25), (0, -1.0, 5.1, 2.0, 1.8), (0, 0.8, 6.0, 1.95, 1.85), (0, 1.8, 6.5, 1.4, 1.4)], .4)
	r.lump((1.35, 0.5, 7.0), (0.95, 1.4, 0.8), (-25, 0, 0), .5, True)
	# neck in an S, head, and the long deep hooked beak
	r.loft([(0, 1.5, 6.9, 0.85, 0.85), (0, 2.35, 7.1, 0.6, 0.62), (0, 2.6, 7.9, 0.48, 0.5), (0, 2.05, 8.7, 0.44, 0.47), (0, 1.95, 9.2, 0.5, 0.52)], .3)
	r.loft([(0, 1.6, 9.42, 0.54, 0.58), (0, 2.1, 9.55, 0.62, 0.64), (0, 2.65, 9.5, 0.5, 0.54), (0, 3.0, 9.44, 0.36, 0.44)], .2)
	r.lump((.42, 2.5, 9.8), (.2, .38, .12), (-8, 0, 0), .12, True)
	r.eye((.5, 2.48, 9.62), .15)
	with r.on("beak"):   # deep and high at the root, straight, then one strong hook
		r.loft([(0, 2.85, 9.5, .31, .4), (0, 3.25, 9.52, .29, .41), (0, 3.65, 9.46, .25, .38), (0, 3.95, 9.26, .18, .28), (0, 4.1, 8.95, .1, .16), (0, 4.1, 8.62, .03, .04)], .04)
		r.loft([(0, 2.8, 9.07, .27, .13), (0, 3.3, 9.05, .22, .12), (0, 3.72, 9.02, .13, .08)], .03)
		r.loft([(.4, 2.7, 9.17, .025, .025), (.33, 3.2, 9.15, .025, .025), (.24, 3.75, 9.11, .025, .025)], .04, True, dig=True)
		r.lump((.29, 3.12, 9.62), (.07, .13, .06), (-35, 0, 0), .03, True, dig=True)
	# feathered thighs, bare shanks, big flat feet
	r.loft([(1.0, -0.5, 4.3, .85, 1.1), (1.15, -0.1, 3.2, .66, .8), (1.15, 0.0, 2.2, .36, .42)], .4, True)
	r.loft([(1.15, 0.0, 2.3, .28, .3), (1.15, -0.1, 1.2, .2, .22), (1.15, 0.0, .35, .25, .27)], .12, True)
	for a, L in ((-28, 1.25), (0, 1.5), (28, 1.25), (180, .8)):
		dx, dy = math.sin(math.radians(a)), math.cos(math.radians(a))
		p = lambda t, z: (1.15 + dx * L * t, dy * L * t, z)
		r.loft([(*p(.05, .25), .2, .2), (*p(.5, .17), .15, .15), (*p(.92, .15), .14, .14)], .08, True)
		r.strand([p(.95, .2), p(1.15, .22), p(1.32, .03)], [.11, .09, .015], "horn", 6, mirror=True)
	# tail, folded wings in layers
	for i in range(-3, 4):
		r.strand([(i * .2, -3.6, 3.75 - abs(i) * .04), (i * .3, -5.2, 2.95 - abs(i) * .05), (i * .36, -6.9 + abs(i) * .12, 2.05)], [.3, .36, .2], "feather", 6, .22, up=(0, .45, 1), n=5)
	r.loft([(1.75, 1.2, 6.9, .5, .9), (2.15, 0.1, 6.2, .5, 1.5), (2.1, -1.8, 5.1, .42, 1.4), (1.6, -3.8, 3.9, .3, .85), (1.1, -5.2, 3.1, .2, .4)], .2, True)
	tips = [(0.45, -7.9, 1.75), (0.6, -7.5, 1.85), (0.8, -7.0, 1.95), (1.0, -6.4, 2.05), (1.25, -5.7, 2.2), (1.5, -4.9, 2.4), (1.75, -4.1, 2.7), (1.95, -3.2, 3.1), (2.1, -2.3, 3.5)]
	for i, t in enumerate(tips):  # long flight feathers
		a = (2.0 - .05 * i, -1.9 + i * .22, 5.0 - i * .05)
		m = tuple((p + q) / 2 + o for p, q, o in zip(a, t, (.22, 0, .12)))
		r.strand([a, m, t], [.3, .36, .13], "feather", 6, .2, up=(.8, 0, .6), n=5, mirror=True)
	for row in range(7):  # coverts, like roof tiles, from the edge of the wing up over the shoulder and the back
		n = (9, 10, 10, 9, 9, 8, 7)[row]
		for i in range(n):
			y = 1.25 - i * .58 - .25 * (row % 2) + .05 * row
			z = 4.7 + row * .48 + (y - .6) * .62
			q = r.ray((4, y, z), (-1, 0, 0), 4)
			if q is None or q[0] < .25:
				continue
			nn = r.normal(q[None])[0]
			d = np.array((0, -.8, -.6))
			d -= nn * (d @ nn)
			L, w = 1.35 - .07 * row, .36 - .012 * row
			r.strand([q - nn * .08, q + d * L * .5 + nn * .13, q + d * L + nn * .05], [w * .9, w, w * .5], "feather", 6, .13, up=nn, n=4, mirror=True)
	for i in range(8):  # scapulars over the back
		for x in (.25, .8, 1.35, 1.85, 2.2):
			q = r.ray((x + .25 * (i % 2), .9 - i * .6, 10), (0, 0, -1), 9)
			if q is None:
				continue
			nn = r.normal(q[None])[0]
			d = np.array((.1, -.85, -.5))
			d -= nn * (d @ nn)
			r.strand([q - nn * .08, q + d * .65 + nn * .12, q + d * 1.3 + nn * .05], [.33, .36, .16], "feather", 6, .15, up=nn, n=4, mirror=True)
	# the ruff round the bare neck
	gen = np.random.default_rng(5)
	for ring, (R, L) in enumerate(((.95, .9), (1.2, 1.05), (1.45, 1.1))):
		n = 18 + ring * 4
		for i in range(n):
			a = math.tau * (i + .5 * ring) / n
			e = np.array((math.cos(a), 0, 0)) + np.array((0, .42, -.9)) * -math.sin(a)
			c = np.array((0, 1.75 - ring * .25, 7.15 - ring * .16))
			out = e * .8 + np.array((0, -.5, .1)) + gen.normal(0, .12, 3)
			p = c + e * R * .8
			r.strand([p, p + out * L * .5 + (0, 0, .08), p + out * L], [.12, .13, .01], "hair", 4, .5, up=(0, .9, .4), n=4)
	return r, 10.1, 2.9, 6000, (0, 2.4, 9.2), 4.2


def warthog():
	r = Rough((-4.5, -9.5, -0.3), (4.5, 12.5, 13.5), 0.09)
	# barrel body on fine legs, level back, high shoulders
	r.loft([(0, -5.6, 7.5, 1.5, 1.6), (0, -4.3, 7.15, 2.05, 2.6), (0, -1.5, 6.5, 2.25, 3.05), (0, 1.5, 6.55, 2.15, 3.15), (0, 3.9, 7.0, 1.85, 3.0), (0, 5.2, 7.4, 1.5, 2.4)], .4, egg=.08)
	r.lump((0, 2.8, 9.3), (.95, 2.3, .8), k=1)
	r.loft([(0, 3.8, 7.5, 1.7, 2.7), (0, 5.6, 8.1, 1.55, 2.3), (0, 6.9, 8.6, 1.5, 2.0)], .9)
	# head: a huge long flat shovel, eyes high and far back, dished nose, flaring snout
	r.loft([(0, 6.8, 9.3, 1.45, 1.65), (0, 7.8, 9.0, 1.6, 1.7), (0, 8.9, 8.1, 1.28, 1.35), (0, 10.0, 7.15, 1.0, 0.98), (0, 11.0, 6.4, 1.08, .85), (0, 11.5, 6.05, 1.12, .82)], .4, sq=2.8)
	with r.on("nose"):   # the flat disc of the snout
		r.loft([(0, 11.72, 6.0, 1.08, .78), (0, 12.02, 5.84, 1.16, .84)], .04, sq=2.5)
		r.lump((.44, 12.75, 5.55), (.24, .42, .27), k=.05, mirror=True, dig=True)
	r.loft([(0, 7.4, 7.6, 1.3, 1.1), (0, 9.2, 6.4, .95, .7), (0, 10.9, 5.4, .75, .36)], .35)
	r.lump((1.15, 7.6, 7.7), (.65, 1.15, 1.1), (-30, 0, 0), .5, True)
	r.groove([(9.3, 6.35), (10.2, 5.75), (11.0, 5.4), (11.6, 5.2)], .06, side=True)
	r.lump((1.3, 8.15, 9.95), (.42, .6, .42), (-35, 0, 0), .35, True)   # brow
	r.eye((1.5, 8.3, 9.62), .29)
	r.loft([(1.35, 8.6, 8.75, .5, .55), (2.05, 8.5, 8.55, .36, .42), (2.45, 8.45, 8.5, .2, .24)], .35, True)   # the big warts below the eyes
	r.loft([(1.0, 10.1, 7.45, .3, .34), (1.4, 10.1, 7.6, .18, .2)], .2, True)
	r.lump((1.05, 10.7, 6.2), (.42, .7, .42), k=.25, mirror=True)
	r.strand([(1.0, 10.75, 6.1), (1.75, 11.05, 6.05), (2.15, 11.2, 6.7), (2.1, 11.15, 7.6), (1.75, 11.05, 8.25)], [.3, .3, .25, .16, .03], "horn", 9, n=12, mirror=True)
	r.strand([(1.0, 10.45, 5.75), (1.55, 10.65, 5.85), (1.75, 10.75, 6.5)], [.2, .17, .03], "horn", 8, n=7, mirror=True)
	# ears: upright leaves, out to the side
	r.loft([(1.05, 7.0, 10.5, .4, .4), (1.6, 6.85, 11.05, .22, .6), (2.0, 6.8, 11.55, .16, .5), (2.25, 6.8, 11.95, .08, .14)], .25, True)
	r.loft([(1.4, 7.15, 10.9, .12, .26), (1.7, 7.03, 11.25, .12, .34), (2.0, 6.95, 11.6, .08, .2)], .1, True, dig=True)
	# legs
	r.loft([(1.15, 3.1, 7.4, 1.0, 1.75), (1.35, 3.2, 5.3, .85, 1.25), (1.3, 3.3, 3.9, .6, .78), (1.25, 3.4, 2.75, .47, .52), (1.25, 3.3, 2.3, .4, .44), (1.25, 3.2, 1.4, .31, .34), (1.25, 3.3, .8, .37, .4), (1.25, 3.5, .45, .36, .42)], .45, True)
	r.loft([(1.1, -4.9, 7.2, 1.15, 2.15), (1.35, -4.85, 5.4, 1.05, 1.75), (1.3, -5.1, 4.0, .65, 1.0), (1.25, -5.8, 2.95, .4, .58), (1.25, -5.8, 2.5, .38, .48), (1.25, -5.5, 1.5, .31, .35), (1.25, -5.35, .8, .37, .4), (1.25, -5.1, .45, .36, .42)], .5, True)
	hooves(r, 1.25, 3.6, .22, .52, .55, .21)
	hooves(r, 1.25, -5.0, .22, .52, .55, .21)
	for y in (2.85, -5.75):
		for t in (-1, 1):
			r.lump((1.25 + t * .2, y, .72), (.11, .12, .18), k=.05, mirror=True)
	# tail: long and thin, with a tuft
	r.loft([(0, -7.0, 8.6, .32, .32), (0, -7.9, 8.1, .2, .2), (0, -8.35, 6.4, .15, .15), (0, -8.5, 4.6, .12, .12)], .25)
	gen = np.random.default_rng(2)
	for i in range(14):
		a = math.tau * i / 14
		r.strand([(0, -8.48, 4.9 - .05 * (i % 3)), (.17 * math.cos(a), -8.5 + .17 * math.sin(a), 4.0), (.1 * math.cos(a), -8.5 + .1 * math.sin(a), 2.9 + .4 * gen.random())], [.1, .1, .015], "hair", 4, .6, n=4)
	# The mane: separate long strands, parted along the spine from the brow to the loins, falling down both sides.
	for i in range(190):
		t = gen.random()
		y = 8.1 - 10.4 * t
		sx = 1 if i % 2 else -1
		top = r.ray((sx * (.05 + .3 * gen.random()), y, 13), (0, 0, -1))
		L = np.interp(t, (0, .12, .35, .65, 1), (1.3, 2.3, 3.5, 3.1, 1.5)) * (.75 + .5 * gen.random())
		p, pts = top, [top - (0, 0, .15)]
		side = gen.uniform(.35, 1.1)
		for s in range(4):
			n = r.normal(p[None])[0]
			d = np.array((sx * side, -1.0, -.25 * s))
			d -= n * (d @ n)
			d /= np.linalg.norm(d)
			p = p + d * L / 4
			p = p - r.normal(p[None])[0] * (r.value(p)[0] - .1 - .22 * math.sin(math.pi * (s + 1) / 4.6))
			pts.append(p)
		r.strand(pts, [.1, .12, .11, .08, .01], "hair", 3, .6, up=(0, .2, 1), n=6)
	for i in range(26):  # white whiskers along the jaw
		y = 7.6 + 2.0 * gen.random()
		q = r.snap((2.2, y, 7.9 - .75 * (y - 7.6) - .5 * gen.random()), 10)[0]
		r.strand([q, q + (.25, -.25, -.12), q + (.35, -.75, -.3)], [.09, .09, .01], "hair", 4, .5, n=4, mirror=True)
	return r, 10, 2.8, 9500, (0, 9.0, 8.4), 8


def meerkat():
	r = Rough((-4.5, -17.5, -0.3), (4.5, 10.5, 14), 0.095)
	# a long slim body, arched over the hips, on thin legs; head up
	r.loft([(0, -7.0, 5.2, 1.7, 1.9), (0, -5.0, 6.1, 2.35, 2.9), (0, -2.2, 6.8, 2.35, 2.9), (0, .8, 6.8, 2.0, 2.45), (0, 3.2, 6.9, 1.75, 2.1), (0, 4.4, 7.5, 1.55, 1.8)], .5)
	r.loft([(0, 3.6, 7.5, 1.55, 1.8), (0, 5.0, 9.0, 1.35, 1.5), (0, 5.8, 10.0, 1.4, 1.5)], .7)
	# head: round and wide at the cheeks, then a short pointed muzzle
	r.lump((0, 6.1, 10.7), (1.9, 1.95, 1.7), k=.5)
	r.lump((.95, 6.5, 10.1), (.95, 1.2, .95), k=.45, mirror=True)
	r.loft([(0, 6.9, 10.35, 1.3, 1.25), (0, 7.9, 10.05, .88, .82), (0, 8.7, 9.8, .5, .5)], .5)
	with r.on("nose"):
		r.lump((0, 8.98, 9.98), (.34, .27, .27), k=.08)
	r.groove([(-.85, 9.72), (-.45, 9.5), (0, 9.52), (.45, 9.5), (.85, 9.72)], .035)
	r.groove([(0, 9.8), (0, 9.52)], .03)
	r.lump((1.0, 7.6, 10.95), (.5, .35, .42), (0, 0, 30), .2, True, dig=True)
	r.eye((.95, 7.5, 10.95), .3)
	with r.on("ear"):
		r.lump((1.85, 5.75, 10.7), (.26, .55, .78), (0, 0, 12), .15, True)   # small low ears on the sides of the head
		r.lump((2.12, 5.95, 10.65), (.15, .3, .45), k=.1, mirror=True, dig=True)
	# legs
	r.loft([(1.2, 3.1, 6.6, .9, 1.3), (1.4, 3.0, 5.0, .7, .9), (1.4, 2.9, 3.4, .52, .6), (1.35, 3.3, 1.5, .4, .44), (1.35, 3.7, .6, .48, .55)], .45, True)
	r.loft([(1.3, -4.9, 5.6, 1.2, 2.2), (1.85, -4.0, 4.0, 1.0, 1.7), (1.9, -4.6, 2.4, .62, .85), (1.85, -5.5, 1.3, .42, .52), (1.85, -4.8, .55, .46, .5), (1.85, -3.6, .45, .5, .42)], .5, True)
	toes(r, 1.35, 4.25, .36, 4, .36, (.17, .45, .3), k=.07, fan=10)
	claws(r, 1.35, 4.6, .4, 4, .4, .85, .12, drop=.42)
	toes(r, 1.85, -3.0, .34, 4, .36, (.17, .42, .28), k=.07, fan=10)
	claws(r, 1.85, -2.68, .36, 4, .4, .5, .1, drop=.5)
	# tail: thick at the root, tapering to a point
	r.loft([(0, -7.6, 5.0, .95, .95), (0, -9.2, 3.6, .68, .68), (0, -11.6, 2.1, .46, .46), (0, -14.0, 1.3, .36, .36), (0, -16.4, 1.1, .12, .12)], .5)
	furry(r, lambda P: sm(P[:, 2], 1.2, 2.4) * (1 - .85 * sm(P[:, 1], 6.0, 7.0)), .55, .13)
	flow = lambda P, N: np.stack([P[:, 0] * .1, -1 + 0 * P[:, 0], -.55 + 0 * P[:, 0]], 1)
	r.coat(lambda P, N: .5 * (N[:, 2] < .3) * sm(P[:, 2], 2.0, 3.3) * (1 - sm(P[:, 1], 5.2, 6.0)) * (P[:, 1] > -8.5), flow, 1.1, .16, 200, lift=.05, gap=.62)
	r.coat(lambda P, N: 1. * (P[:, 1] > 5.2) * (P[:, 1] < 7.0) * (P[:, 2] < 10.1) * (np.abs(P[:, 0]) > .8), lambda P, N: np.stack([P[:, 0] * .5, -.9 + 0 * P[:, 0], -.6 + 0 * P[:, 0]], 1), 1.0, .13, 70, lift=.1, gap=.34)
	r.coat(lambda P, N: 1. * (P[:, 1] < -8) * (P[:, 1] > -16), lambda P, N: np.stack([0 * P[:, 0], -1 + 0 * P[:, 0], -.35 + 0 * P[:, 0]], 1), .9, .12, 110, lift=.06, gap=.42)
	return r, 9.7, 1.3, 9000, (0, 6.9, 10.3), 6.5


def giraffe():
	r = Rough((-2.6, -5.5, -0.2), (2.6, 9, 21.5), 0.075)
	# short body, shoulders much higher than the hips, back slopes straight down
	r.loft([(0, -2.75, 8.75, .8, 1.1), (0, -1.9, 8.75, 1.08, 1.5), (0, -.3, 8.65, 1.25, 1.95), (0, 1.2, 8.95, 1.15, 2.25), (0, 2.3, 9.35, .9, 2.05)], .35, egg=.15)
	r.lump((0, 1.3, 10.9), (.42, 1.1, .7), (20, 0, 0), .8)
	# neck: wide where it leaves the chest, straight, slightly slimmer to the top
	r.loft([(0, 1.7, 9.6, .85, 1.8), (0, 2.6, 11.4, .62, 1.25), (0, 3.45, 13.6, .5, .88), (0, 4.2, 15.8, .44, .68), (0, 4.75, 17.4, .42, .6)], .7)
	# head: long and narrow
	r.loft([(0, 4.6, 17.95, .5, .6), (0, 5.2, 17.95, .56, .66), (0, 5.95, 17.45, .44, .5), (0, 6.7, 16.85, .32, .36), (0, 7.25, 16.42, .32, .32)], .25, sq=2.3)
	r.loft([(0, 5.2, 17.35, .4, .36), (0, 6.2, 16.75, .28, .24), (0, 7.05, 16.15, .25, .15)], .2)
	r.lump((0, 5.55, 18.3), (.22, .34, .24), (-35, 0, 0), .25)
	r.lump((.46, 5.5, 18.0), (.16, .3, .18), (-35, 0, 0), .15, True)
	r.eye((.5, 5.55, 17.83), .13)
	r.lump((.18, 7.5, 16.6), (.08, .14, .06), (-40, 0, 0), .04, True, dig=True)
	r.loft([(.24, 4.85, 18.35, .19, .2), (.3, 4.72, 18.95, .13, .14), (.33, 4.62, 19.4, .13, .14), (.34, 4.58, 19.62, .15, .16)], .12, True)
	r.loft([(.45, 4.55, 18.15, .1, .12), (.95, 4.4, 18.3, .12, .27), (1.35, 4.35, 18.35, .08, .2), (1.62, 4.33, 18.38, .03, .05)], .08, True)
	r.loft([(.8, 4.58, 18.27, .07, .13), (1.1, 4.52, 18.32, .07, .16), (1.4, 4.47, 18.35, .05, .08)], .05, True, dig=True)
	# legs: straight columns with big knees, hardly any bend behind
	r.loft([(.6, 1.7, 9.0, .5, 1.2), (.72, 1.8, 7.3, .45, .8), (.7, 1.85, 5.8, .34, .46), (.68, 1.9, 4.5, .29, .34), (.68, 1.97, 3.95, .32, .36), (.68, 1.9, 3.5, .25, .27), (.68, 1.85, 2.2, .2, .22), (.68, 1.85, 1.1, .2, .23), (.68, 1.9, .75, .25, .27), (.68, 2.02, .42, .25, .29)], .3, True)
	r.loft([(.55, -1.85, 8.6, .62, 1.35), (.72, -1.95, 7.2, .56, 1.05), (.7, -2.2, 5.8, .36, .6), (.68, -2.62, 4.5, .26, .38), (.68, -2.68, 4.05, .26, .33), (.68, -2.5, 3.2, .2, .24), (.68, -2.4, 1.9, .19, .21), (.68, -2.37, .95, .22, .25), (.68, -2.25, .42, .25, .29)], .35, True)
	hooves(r, .68, 2.08, .17, .42, .42, .15)
	hooves(r, .68, -2.2, .17, .42, .42, .15)
	r.loft([(0, -3.5, 9.5, .16, .18), (0, -3.95, 8.6, .11, .11), (0, -4.0, 7.0, .08, .08), (0, -3.95, 6.2, .07, .07)], .2)
	for i in range(12):
		a = math.tau * i / 12
		r.strand([(0, -3.95, 6.5), (.14 * math.cos(a), -3.97 + .14 * math.sin(a), 5.6), (.07 * math.cos(a), -3.95 + .07 * math.sin(a), 4.3 + .1 * (i % 4))], [.06, .09, .015], "hair", 4, .6, n=4)
	# short brush of a mane
	for i in range(150):
		t = i / 149
		y, z = np.interp(t, (0, .25, .5, .75, 1), (4.35, 3.55, 2.75, 1.75, .6)), np.interp(t, (0, .25, .5, .75, 1), (18.2, 16, 14, 12.5, 11.6))
		c = np.array((0, y + .3, z))
		for s in np.linspace(0, 2.2, 40):
			p = c + np.array((0, -.93, .36)) * s
			if r.value(p)[0] > 0:
				break
		L = .36 + .14 * r.rng.random()
		r.strand([p + (0, .12, -.05), p + np.array((0, -.75, .45)) * L * .6, p + np.array((0, -.95, .65)) * L], [.08, .07, .008], "hair", 4, 1.2, up=(0, .4, .9), n=3)
	return r, 19.7, 15.5, 8500, (0, 5.5, 17.6), 4.6


def lion():
	r = Rough((-4.6, -14.5, -0.3), (4.6, 11.5, 15), 0.1)
	r.loft([(0, -6.0, 7.6, 1.45, 1.75), (0, -4.3, 7.5, 1.85, 2.3), (0, -1.6, 7.2, 1.85, 2.4), (0, 1.3, 7.1, 1.95, 2.8), (0, 3.8, 7.3, 1.8, 2.75), (0, 5.0, 7.8, 1.5, 2.2)], .5)
	r.lump((0, 2.6, 9.5), (.9, 1.7, .7), k=.9)
	r.loft([(0, 4.0, 8.2, 1.7, 2.3), (0, 5.8, 9.6, 1.5, 1.9), (0, 6.6, 10.3, 1.5, 1.7)], .8)
	# the face: a long flat forehead and nose in one line, high narrow-set eyes, deep square muzzle, strong chin
	r.lump((0, 6.9, 11.0), (1.75, 1.7, 1.65), k=.4)
	r.lump((1.1, 7.3, 10.35), (.75, 1.0, .95), k=.4, mirror=True)
	r.loft([(0, 7.4, 11.75, 1.0, .75), (0, 8.2, 11.15, .85, .8), (0, 9.15, 10.5, .64, .7), (0, 9.8, 10.15, .58, .55)], .4, sq=2.7)
	r.lump((.45, 9.3, 9.62), (.56, .8, .54), (0, 0, -8), .35, True)    # whisker pads
	r.lump((0, 9.3, 8.9), (.62, .62, .5), k=.14)    # chin
	r.loft([(0, 7.6, 9.3, 1.05, .8), (0, 8.9, 8.95, .75, .5)], .4)
	with r.on("nose"):   # broad at the top, a point at the lip
		r.loft([(0, 10.0, 10.5, .56, .2), (0, 10.22, 10.22, .46, .22), (0, 10.2, 9.9, .16, .16)], .05, sq=2.4)
		r.lump((.3, 10.42, 10.2), (.12, .14, .08), (0, 30, 0), .04, True, dig=True)
	r.groove([(0, 9.85), (0, 9.3)], .04)
	r.groove([(0, 9.32), (.35, 9.12), (.75, 9.14), (1.05, 9.35)], .05, mirror=True)
	r.lump((.82, 8.35, 11.1), (.42, .4, .24), (0, -14, -20), .16, True, dig=True)
	r.lump((.78, 8.3, 11.55), (.5, .42, .2), (-25, -4, -15), .25, True)   # heavy brow
	r.eye((.84, 8.42, 11.08), .27)
	r.lump((1.8, 6.95, 12.35), (.68, .32, .62), (-12, 30, -25), .3, True)
	r.lump((1.9, 7.27, 12.35), (.44, .2, .4), (-12, 30, -25), .1, True, dig=True)
	# legs
	r.loft([(1.3, 3.1, 7.4, .95, 1.8), (1.5, 3.1, 5.5, .88, 1.25), (1.5, 2.9, 3.9, .72, .9), (1.45, 3.0, 2.2, .58, .64), (1.45, 3.1, 1.2, .6, .62), (1.45, 3.5, .6, .74, .95)], .5, True)
	r.loft([(1.2, -4.5, 7.3, 1.1, 2.1), (1.5, -4.2, 5.6, 1.0, 1.75), (1.5, -4.7, 4.1, .72, 1.0), (1.45, -5.7, 2.8, .46, .62), (1.45, -5.6, 1.7, .48, .5), (1.45, -5.3, .9, .56, .6), (1.45, -4.8, .55, .7, .9)], .5, True)
	for y in (4.25, -4.1):
		toes(r, 1.45, y, .42, 4, .5, (.25, .48, .4), k=.08, fan=10)
	r.loft([(0, -7.0, 8.0, .42, .42), (0, -8.2, 7.0, .28, .28), (0, -9.0, 5.0, .22, .22), (0, -9.9, 3.4, .19, .19), (0, -11.2, 2.9, .17, .17)], .4)
	for i in range(20):
		a = math.tau * i / 20
		r.strand([(0, -11.0, 2.95), (.28 * math.cos(a), -11.9, 2.9 + .28 * math.sin(a)), (.08 * math.cos(a), -12.9 - .1 * (i % 4), 3.05)], [.1, .17, .02], "hair", 4, .6, n=4)
	# The mane: swept back from the hairline and down the neck to the chest and the elbows
	def bulk(P):
		e = lambda c, s: (np.sqrt((((P - c) / s) ** 2).sum(1)) - 1) * min(s)
		d = np.minimum(e(np.array((0, 5.6, 10.4)), np.array((2.55, 1.75, 2.75))), e(np.array((0, 4.6, 8.0)), np.array((2.45, 2.0, 2.8))))
		d = np.minimum(d, e(np.array((0, 4.7, 9.9)), np.array((2.1, 1.9, 2.0))))
		return np.minimum(d, e(np.array((0, 5.3, 6.5)), np.array((1.5, 1.2, 2.0))))
	r.field(bulk, .6)
	r.eyes = r.eyes
	face = lambda P: ((P[:, 0] / 1.55) ** 2 + ((P[:, 2] - 10.6) / 1.9) ** 2 < 1) & (P[:, 1] > 6.9)
	def mane(P, N):
		ear = (np.hypot(np.abs(P[:, 0]) - 1.95, P[:, 2] - 12.4) < .8) & (P[:, 1] > 6.5)
		return .9 * (P[:, 1] > 2.7) * (P[:, 1] < 8.0) * (~face(P)) * (P[:, 2] > 4.9) * (~ear)
	def fl(P, N):
		x, y, z = P.T
		q = np.stack([x * .55, -.9 + 0 * x, (z - 10.3) * .42 - .25], 1)
		low = sm(-z, -9.5, -7.5)[:, None]
		return q * (1 - low) + low * np.stack([x * .12, -.45 + 0 * x, -1 + 0 * x], 1)
	r.coat(mane, fl, lambda P: np.where(P[:, 2] < 8, 2.6, 2.0), .22, 640, lift=.17, gap=.4)
	return r, 10.2, 4.3, 9000, (0, 8.0, 10.4), 7.5


def elephant():
	r = Rough((-6.6, -6.5, -0.2), (6.6, 10.5, 11.2), 0.09)
	# high shoulders, a dip, then the hip, falling away steeply to the tail; the belly slopes down towards the back
	r.loft([(0, -3.9, 6.9, 1.5, 1.6), (0, -3.0, 6.7, 2.0, 2.5), (0, -1.2, 6.5, 2.35, 2.75), (0, .8, 6.75, 2.3, 2.7), (0, 2.6, 7.15, 1.95, 2.7), (0, 3.7, 7.3, 1.5, 2.3)], .4, egg=.14)
	r.lump((0, 2.7, 9.2), (.95, 1.3, .9), k=.9)
	r.lump((0, -2.4, 8.7), (.95, 1.5, .75), k=.9)
	r.lump((1.1, -2.8, 7.5), (.7, 1.1, .9), k=.8, mirror=True)
	r.loft([(0, 3.2, 7.6, 1.5, 1.9), (0, 4.9, 7.8, 1.2, 1.5)], .7)
	# head: domed forehead, hollow temples, face falling straight into the trunk
	r.loft([(0, 4.7, 8.5, 1.15, 1.2), (0, 5.5, 8.2, 1.32, 1.35), (0, 6.05, 7.2, 1.12, 1.15), (0, 6.3, 6.2, .84, .9)], .4)
	r.lump((.5, 5.4, 9.15), (.75, .9, .55), k=.5, mirror=True)
	r.lump((1.35, 5.85, 8.15), (.35, .6, .5), k=.5, mirror=True, dig=True)
	r.loft([(0, 4.9, 6.5, .85, .8), (0, 5.7, 5.7, .55, .5), (0, 6.1, 5.25, .28, .22)], .35)
	r.loft([(0, 6.45, 6.6, .74, .85), (0, 6.95, 5.4, .58, .62), (0, 7.0, 4.0, .48, .52), (0, 6.95, 2.6, .42, .43), (0, 7.1, 1.3, .33, .34), (0, 7.5, .6, .28, .28), (0, 8.0, .55, .25, .25)], .35, n=60)
	r.dent(lambda P: .035 * np.cos(P[:, 2] * 15) * sm(P[:, 1], 6.1, 6.7) * (1 - sm(P[:, 2], 6.4, 7.2)) * sm(P[:, 2], .8, 1.4))
	for x in (-.08, .08):
		r.lump((x, 8.3, .55), (.06, .2, .09), k=.03, dig=True)
	r.lump((.98, 6.05, 7.55), (.24, .34, .2), (-30, 0, 0), .2, True)
	r.eye((1.08, 6.25, 7.3), .135)
	r.loft([(.62, 6.4, 6.3, .4, .42), (.82, 7.0, 5.55, .3, .32)], .25, True)
	r.strand([(.72, 6.6, 5.9), (.95, 7.5, 5.05), (1.05, 8.5, 4.65), (1.0, 9.5, 4.75)], [.25, .25, .2, .03], "horn", 10, n=12, mirror=True)
	# ears: the shape of Africa, standing off the head
	def ear(P):
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		u = (x - 1.0) / 1.0
		v = z
		poly = np.array([(0, 8.9), (.9, 9.75), (2.2, 9.7), (3.4, 9.0), (3.9, 7.9), (3.5, 6.7), (2.5, 5.6), (1.4, 4.7), (.75, 4.6), (.35, 5.6), (0, 6.9)])
		m = poly.mean(0)
		ring = S.through(np.concatenate([poly, poly[:1]]), 90)
		best, inside = np.full(len(u), 9.0), np.zeros(len(u), bool)
		for a, b in zip(ring[:-1], ring[1:]):
			q = b - a
			t = np.clip(((u - a[0]) * q[0] + (v - a[1]) * q[1]) / (q @ q + 1e-9), 0, 1)
			best = np.minimum(best, np.hypot(u - a[0] - q[0] * t, v - a[1] - q[1] * t))
			cr = ((a[1] > v) != (b[1] > v)) & (u < (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1] + 1e-9) + a[0])
			inside ^= cr
		d2 = np.where(inside, -best, best)
		sheet = 5.0 - .42 * u - .05 * u * u + .1 * np.sin(v * 2.1 + u) * np.clip(u, 0, 2) * .8 + .22 * np.exp(-((u - 3.3) / .7) ** 2)
		th = .2 - .03 * np.clip(u, 0, 4)
		q1, q2 = np.maximum(d2, 0), np.maximum(np.abs(y - sheet) * .9 - th, 0)
		return np.minimum(np.maximum(d2, np.abs(y - sheet) * .9 - th), 0) + np.hypot(q1, q2)
	r.field(ear, .14)
	# legs: straight pillars, no narrow ankles
	r.loft([(1.15, 2.75, 7.0, .95, 1.55), (1.35, 2.8, 5.0, .92, 1.15), (1.35, 2.9, 3.5, .82, .9), (1.35, 2.85, 2.5, .74, .78), (1.35, 2.75, 1.3, .7, .74), (1.35, 2.85, .5, .84, .92), (1.35, 2.88, .25, .88, .98)], .4, True)
	r.loft([(1.05, -3.35, 6.6, 1.1, 1.75), (1.3, -3.3, 4.8, 1.05, 1.5), (1.3, -3.35, 3.3, .82, 1.05), (1.3, -3.5, 2.2, .66, .74), (1.3, -3.55, 1.3, .64, .7), (1.3, -3.4, .5, .78, .88), (1.3, -3.35, .25, .82, .95)], .45, True)
	for y, x in ((3.86, 1.35), (-2.4, 1.3)):
		for q in (-1, -.35, .35, 1):
			with r.on("horn"):
				r.lump((x + q * .6, y - .38 * q * q, .24), (.2, .17, .25), (0, 0, -q * 35), .05, True)
	r.loft([(0, -4.9, 7.3, .3, .3), (0, -5.45, 6.4, .2, .2), (0, -5.6, 4.6, .14, .14), (0, -5.55, 3.6, .11, .11)], .3)
	for i in range(10):
		a = math.tau * i / 10
		r.strand([(0, -5.55, 3.8), (.12 * math.cos(a), -5.55 + .12 * math.sin(a), 3.1), (.05 * math.cos(a), -5.55, 2.4)], [.07, .08, .015], "hair", 4, .6, n=4)
	return r, 10.1, 10.5, 11000, (0, 6.2, 7.2), 9.5


ALL = dict(Cow=cow, Koala=koala, GiantTortoise=tortoise, Armadillo=armadillo, Vulture=vulture, Warthog=warthog, Meerkat=meerkat, Giraffe=giraffe, Lion=lion, Elephant=elephant)
TONE = dict(body=(.36, .31, .27), hair=(.33, .28, .24), feather=(.28, .235, .20), horn=(.72, .66, .54), hoof=(.13, .11, .10), nose=(.10, .085, .08), ear=(.12, .10, .09),
	beak=(.42, .40, .35), shell=(.30, .255, .215), eye=(.012, .01, .009))


def render(name, out, res=640, samples=16):
	bpy.ops.wm.read_factory_settings(use_empty=True)
	r, units, studs, tris, head, hs = ALL[name]()
	k = studs / units
	obs = r.objects(tris, k)
	sc = bpy.context.scene
	total = 0
	for o, what in obs:
		m = bpy.data.materials.get(what) or bpy.data.materials.new(what)
		p = m.node_tree.nodes["Principled BSDF"]
		p.inputs["Base Color"].default_value = (*TONE[what], 1)
		p.inputs["Roughness"].default_value = .12 if what == "eye" else .8
		o.data.materials.append(m)
		o.data.calc_loop_triangles()
		total += len(o.data.loop_triangles)
	P = np.concatenate([(lambda a: a @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation))(S.co(o)) for o, _ in obs])
	lo, hi = P.min(0), P.max(0)
	print(f"{name}: {total} triangles, {hi - lo} studs, lowest {lo[2]:.2f}")
	bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, max(lo[2], 0)))
	g = bpy.context.object
	gm = bpy.data.materials.new("ground")
	gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.33, .40, .43, 1)
	gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
	g.data.materials.append(gm)
	sc.world = bpy.data.worlds.new("w")
	bg = sc.world.node_tree.nodes["Background"]
	bg.inputs[0].default_value, bg.inputs[1].default_value = (.66, .74, .82, 1), .8
	for rot, e in (((.7, -.35, -.5), 3.6), ((.9, 0, 2.4), .8)):
		s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
		s.data.energy, s.data.angle, s.rotation_euler = e, .2, rot
		sc.collection.objects.link(s)
	cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
	sc.collection.objects.link(cam)
	sc.camera, cam.data.type, cam.data.clip_end = cam, "ORTHO", 2000
	sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", samples, True
	sc.render.threads_mode, sc.render.threads = "FIXED", 2
	sc.render.resolution_x = sc.render.resolution_y = res
	sc.view_settings.view_transform = "Standard"
	c, d = Vector((lo + hi) / 2), float(np.linalg.norm(hi - lo))
	span = max(hi[1] - lo[1], hi[2] - lo[2])
	h = Vector(head) * k
	shots = dict(side=((-1, .0, .06), c, span * 1.06), front=((0, 1, .08), c, max(hi[0] - lo[0], hi[2] - lo[2]) * 1.15), three=((-.8, .85, .32), c, span * 1.05),
		back=((-.75, -.85, .4), c, span * 1.05), head=((-.75, .8, .12), h, hs * k), face=((0, 1, .0), h, hs * k), profile=((-1, 0, .0), h, hs * k))
	only = os.environ.get("SHOTS", "side,front,three,back,head,face,profile").split(",")
	for n, (v, at, w) in shots.items():
		if n not in only:
			continue
		v = Vector(v).normalized()
		cam.location, cam.rotation_euler, cam.data.ortho_scale = at + v * d * 2, (-v).to_track_quat("-Z", "Y").to_euler(), w
		sc.render.filepath = f"{out}/{name}_{n}.png"
		bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
	a = sys.argv[1:]
	out = a[a.index("--out") + 1] if "--out" in a else "/tmp/rough"
	os.makedirs(out, exist_ok=True)
	for n in [x for x in a if x in ALL] or ALL:
		render(n, out, int(os.environ.get("RES", "640")), int(os.environ.get("SAMPLES", "16")))
