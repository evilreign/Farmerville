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

from rough_kit import Rough, cells, hair_picture  # noqa: E402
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
	# neck: level with the back, deep where it meets the jaw
	r.loft([(0, 4.2, 7.8, 1.5, 2.5), (0, 5.8, 8.5, 1.05, 2.1), (0, 7.2, 9.1, 0.85, 1.72), (0, 8.1, 9.5, 0.8, 1.35)], 0.8)
	r.loft([(0, 5.6, 6.0, 0.3, 0.7), (0, 6.8, 7.1, 0.2, 0.6), (0, 7.7, 7.9, 0.25, 0.4)], 0.6)
	with r.fine((-3.3, 6.9, 6.3), (3.3, 11.1, 12.1), .045):
		# skull: a flat forehead swelling over the eyes, a straight nose, narrow below the eyes, then the square muzzle
		r.loft([(0, 8.4, 10.4, .9, .5), (0, 8.62, 10.25, 1.0, .78), (0, 8.78, 9.6, 1.05, .9), (0, 9.08, 8.75, .8, .81), (0, 9.44, 8.05, .68, .73), (0, 9.76, 7.58, .76, .65)], .25, sq=2.7)
		r.lump((0, 8.3, 10.68), (.62, .42, .2), (-25, 0, 0), .8)                  # the poll, low: the hair on it makes the height
		r.lump((.95, 9.05, 10.0), (.26, .5, .24), (-52, 0, 0), .3, True)        # the bone over the eye
		r.lump((.66, 8.15, 8.5), (.34, .85, 1.0), (-25, 0, 0), .6, True)       # the big flat jaw muscle
		r.loft([(0, 7.95, 7.95, .68, .72), (0, 8.7, 7.62, .56, .5), (0, 9.35, 7.3, .5, .33), (0, 9.7, 7.16, .52, .24)], .22)
		r.lump((.64, 9.0, 8.55), (.26, .75, .17), (-50, 0, 0), .25, True)       # the ridge from under the eye along the cheek
		r.lump((.5, 9.85, 7.5), (.33, .48, .42), (0, 0, 0), .25, True)          # upper lip
		r.lump((.42, 9.35, 8.3), (.16, .5, .14), (-62, 0, 0), .2, True, dig=True)   # the dip beside the nose bone
		r.groove([(10.3, 7.17), (9.95, 7.1), (9.55, 7.16), (9.25, 7.3), (9.08, 7.42)], .045, side=True, k=.07)
		for z_, x_ in ((7.74, .42), (7.62, .56)):
			r.lump((x_, 10.42, z_), (.2, .3, .15), (0, 30, 0), .06, True, dig=True)
		r.lids((1.1, 9.2, 9.7), .21, (.93, .35, .06), tilt=-12, open=.7, heavy=1.2, bags=2)
		r.groove([(9.42, 9.55), (9.58, 9.2), (9.66, 8.85)], .035, side=True, k=.1)   # tear line
		brow = lambda P: sm(np.abs(P[:, 0]), .45, .8) * sm(P[:, 2], 9.95, 10.1) * (1 - sm(P[:, 2], 10.45, 10.75)) * sm(P[:, 1], 8.5, 8.8)
		r.dent(lambda P: -.035 * (1 - np.abs(np.sin(P[:, 2] * 8 + P[:, 1] * 3 + .6 * np.sin(np.abs(P[:, 0]) * 4)))) ** 2 * brow(P))
		r.dent(lambda P: -.03 * (1 - np.abs(np.sin(P[:, 1] * 6 + .7 * np.sin(P[:, 2] * 2.5)))) ** 4 * (1 - sm(P[:, 1], 7.5, 7.8)) * sm(P[:, 1], 7.0, 7.3))
		# ears: level with the top of the head, broad leaves with a cupped front
		r.loft([(.8, 8.1, 10.5, .2, .26), (1.3, 7.98, 10.5, .2, .42), (1.85, 7.9, 10.45, .17, .58), (2.4, 7.86, 10.35, .13, .5), (2.75, 7.86, 10.27, .07, .2)], .15, True)
		r.loft([(1.15, 8.24, 10.47, .12, .14), (1.7, 8.14, 10.43, .14, .36), (2.25, 8.06, 10.34, .11, .32), (2.58, 8.0, 10.28, .05, .12)], .08, True, dig=True)
		r.mouth([(9.08, 7.42), (9.25, 7.3), (9.55, 7.16), (9.95, 7.14), (10.6, 7.24)], gape=18, up=.14, down=.12, inset=.12, teeth=[(.6, .16, .1, .05, True), (.58, .48, .1, .05, True)], tip=.62)
		gen = np.random.default_rng(3)
		for i in range(90):   # the tuft between the ears: standing up at the back, then lying down over the forehead like a fringe
			t = i / 89
			p = r.ray((.66 * (gen.random() * 2 - 1), 8.05 + .7 * t, 12), (0, 0, -1), 4)
			L, up = (.5 + .35 * gen.random()) * (1.1 - .35 * abs(p[0])), .5 * (1 - t) ** 1.5
			d = np.array((.55 * p[0] + .35 * (gen.random() - .5), .75, -.1))
			pts = [p - r.normal(p[None])[0] * .04]
			for j in range(4):
				n = r.normal(p[None])[0]
				e = d - n * (d @ n)
				p = p + e / np.linalg.norm(e) * L / 4 + n * up * L / 4
				if up < .2 or j > 1:
					n = r.normal(p[None])[0]
					p = p - n * (r.value(p)[0] - .05 - .07 * (j + 1) ** .5 - up * .35) * (.5 if up > .2 else 1)
				pts.append(p)
			r.card(pts, .24, r.normal(pts[2][None])[0] + (0, .1, .3))
	with r.on("nose", ((-1.1, 9.4, 6.6), (1.1, 11, 8.5), .035)):   # the wet pad between and over the nostrils
		r.loft([(0, 10.12, 8.05, .4, .12), (0, 10.33, 7.78, .68, .17), (0, 10.4, 7.45, .58, .17), (0, 10.28, 7.18, .4, .12)], .05, sq=2.6)
		r.lump((.42, 10.52, 7.76), (.21, .22, .13), (0, 38, 0), .05, True, dig=True)
		r.lump((.56, 10.42, 7.62), (.06, .2, .13), (0, 20, 0), .05, True, dig=True)
	gen = np.random.default_rng(3)
	for i in range(22):   # hair in the ears, growing out from the root
		q = gen.random() * 2 - 1
		p = np.array((1.0 + .45 * gen.random(), 8.12, 10.47 + .16 * q))
		L = .55 + .35 * gen.random()
		r.card([p, p + (.5 * L, .12, .16 * q), p + (L, .2, .42 * q)], .2, (0, 1, .1), mirror=True)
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
	r.most = dict(head=7500, nose=900)
	return r, 10, 4.2, 5600, (0, 8.9, 9.1), 6


def koala():
	r = Rough((-6, -10, -0.3), (6, 10.5, 14), 0.1)
	# A round heavy body, higher at the rump than a dog's, no tail, long strong arms.
	r.loft([(0, -5.6, 5.2, 2.3, 2.4), (0, -4.0, 5.8, 3.3, 3.6), (0, -1.4, 6.5, 3.5, 3.6), (0, 1.8, 6.8, 3.1, 3.15), (0, 4.0, 7.2, 2.5, 2.6)], egg=0.08)
	r.loft([(0, 3.0, 7.4, 2.5, 2.6), (0, 5.2, 8.4, 2.3, 2.4)], 0.9)
	# head: tall and broad, the forehead running down to the top of the nose, full cheeks
	r.lump((0, 6.0, 9.8), (2.65, 2.35, 2.55), k=0.6)
	r.lump((1.35, 6.7, 8.7), (1.3, 1.55, 1.5), k=0.5, mirror=True)
	r.loft([(0, 7.1, 10.3, 1.5, 1.5), (0, 8.1, 9.4, 1.2, 1.25), (0, 8.6, 8.5, 1.05, 1.0)], 0.6)
	r.lump((0, 8.45, 7.65), (0.85, 0.85, 0.55), k=0.3)
	# the nose: a tall smooth spoon, upright on the front of the face
	with r.on("nose", ((-1.1, 8.2, 6.9), (1.1, 10.2, 10.3), .05)):
		r.loft([(0, 9.0, 9.55, 0.42, 0.3), (0, 9.28, 9.0, 0.6, 0.45), (0, 9.34, 8.4, 0.72, 0.5), (0, 9.2, 7.95, 0.66, 0.42)], 0.07)
		r.lump((0.34, 9.72, 7.92), (.17, .2, .12), k=.06, mirror=True, dig=True)
	# ears: big round cups, high on the sides of the head
	r.lump((2.95, 5.6, 11.1), (1.5, 0.65, 1.5), (0, 20, -18), 0.35, True)
	r.lump((3.0, 6.28, 11.05), (.95, 0.5, .95), (0, 20, -18), 0.2, True, dig=True)
	# arms and legs
	r.loft([(2.1, 2.6, 6.8, 1.5, 1.9), (2.75, 2.9, 5.0, 1.35, 1.55), (2.8, 2.6, 3.2, 1.1, 1.2), (2.65, 3.2, 1.6, 0.9, 0.95), (2.6, 3.9, 0.75, 0.9, 0.95)], 0.6, True)
	r.loft([(2.1, -4.3, 5.4, 1.7, 2.5), (2.9, -3.4, 3.8, 1.45, 2.1), (2.9, -4.3, 2.1, 1.1, 1.35), (2.8, -4.5, 1.1, 0.95, 1.1), (2.8, -3.6, 0.65, 0.95, 1.2)], 0.6, True)
	for y in (4.6, -2.7):
		toes(r, 2.7, y, 0.5, 4, 0.72, (0.3, 0.72, 0.42), fan=14)
		claws(r, 2.7, y + 0.6, 0.55, 4, 0.78, 0.75, 0.17, drop=0.6)
	ear = lambda P: np.hypot(np.abs(P[:, 0]) - 3.0, P[:, 2] - 11.1)
	def rim(P, N):
		ax = np.abs(P[:, 0])
		return sm(ear(P), .55, 1.2) * (ear(P) < 2.0) * (P[:, 1] > 4.8) * (P[:, 1] < 6.7) * ((ax > 2.5) | (P[:, 2] > 12.1))
	out = lambda P, N: np.stack([np.sign(P[:, 0]) * (np.abs(P[:, 0]) - 2.7), 0 * P[:, 0] + .1, P[:, 2] - 11.0], 1)
	tuft(r, rim, out, .85, 0.22, 230)
	r.coat(lambda P, N: 1.0 * (N[:, 2] < 0.2) * (P[:, 1] > 2.5) * (P[:, 1] < 7.3) * (P[:, 2] > 4.2) * (P[:, 2] < 8) * (np.abs(P[:, 0]) < 2.4), lambda P, N: np.stack([P[:, 0] * .2, -.3 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), 1.5, .25, 110, lift=.1, gap=.38)
	with r.fine((-2.9, 6.2, 6.3), (2.9, 10.4, 12.6), .05):
		r.lids((1.45, 8.0, 9.85), .28, (.66, .74, .1), tilt=6, open=.72, heavy=1.1, bags=1)
		r.groove([(8.0, 7.95), (8.4, 7.78), (8.9, 7.6), (9.2, 7.5)], .05, side=True, k=.08)
		r.mouth([(8.0, 7.95), (8.4, 7.78), (8.9, 7.6), (9.5, 7.5)], gape=22, up=.16, down=.16, inset=.16, teeth=[(.66, .15, .16, .07, False), (.66, .15, .13, .07, True)], tip=.58)
	r.most = dict(head=3600)
	return r, 12.3, 2.5, 7500, (0, 6.9, 9.8), 9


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
		r.card([p - d * width * .6, p + d * L * .5, p + d * L * 1.3 + (0, 0, -.15 * L)], width * 2.6, (0, 1, .2))
	print("   tufts", len(kept))


def tortoise():
	r = Rough((-5.5, -7.5, -0.2), (5.5, 10.5, 9), 0.08)
	# soft body first
	r.loft([(0, -3.3, 2.5, 2.3, .8), (0, 0, 2.5, 3.0, 1.0), (0, 3.4, 2.7, 2.1, 1.0)], 0.3)
	# the neck comes out of a soft collar under the shell's brow, as thick as the head
	r.loft([(0, 3.2, 3.2, 1.7, 1.1), (0, 4.8, 3.75, 1.2, 1.05), (0, 6.0, 4.35, 1.0, 1.08), (0, 7.1, 4.95, 0.94, 1.1), (0, 7.8, 5.2, 0.92, 1.08)], 0.6)
	with r.fine((-2.1, 4.3, 2.3), (2.1, 10.7, 7.1), .035):
		# skull over jaw: a flat crown, a steep face, a blunt beak
		r.loft([(0, 7.5, 5.5, .84, .78), (0, 8.1, 5.76, .96, .76), (0, 8.6, 5.86, .93, .7), (0, 9.1, 5.88, .82, .66), (0, 9.5, 5.84, .64, .56), (0, 9.78, 5.76, .5, .42)], .2, sq=2.5)
		r.loft([(0, 7.5, 4.75, .86, .86), (0, 8.3, 4.76, .9, .72), (0, 9.0, 4.84, .76, .55), (0, 9.54, 5.06, .5, .38)], .12, sq=2.3)
		r.lump((.72, 7.95, 5.1), (.34, .62, .5), (20, 0, 0), .25, True)     # jaw muscle
		r.lump((.5, 9.35, 5.5), (.26, .5, .16), (-4, 0, 24), .2, True)     # cheek plate over the mouth
		r.lump((0, 10.06, 5.5), (.28, .13, .2), (0, 0, 0), .1)                 # the beak's front, hanging over
		r.lump((.55, 9.0, 6.42), (.2, .55, .12), (-12, 0, 22), .2, True)     # brow
		r.lump((0, 9.6, 6.02), (.26, .5, .2), (-28, 0, 0), .15)              # bridge
		mouth = [(7.95, 5.16), (8.4, 5.27), (8.9, 5.3), (9.35, 5.36), (9.7, 5.36), (9.98, 5.3)]
		r.groove(mouth, .05, side=True, k=.05)
		r.groove([(-.5, 5.36), (-.25, 5.33), (0, 5.27), (.25, 5.33), (.5, 5.36)], .05, k=.05)
		r.groove([(7.62, 5.5), (7.82, 5.2), (7.9, 4.85), (7.8, 4.5)], .045, side=True, k=.12)   # folds behind the mouth
		r.groove([(7.3, 5.6), (7.5, 5.2), (7.55, 4.8), (7.42, 4.4)], .05, side=True, k=.14)
		r.groove([(9.28, 6.0), (9.42, 5.8), (9.5, 5.6), (9.46, 5.42)], .03, side=True, k=.06)   # where the horny beak starts
		r.lump((.17, 10.17, 5.82), (.075, .12, .085), (0, 0, 20), k=.04, mirror=True, dig=True)
		r.lids((.9, 8.92, 5.96), .27, (.93, .34, .1), tilt=6, heavy=1.15, open=.66)
		# plates on the crown and the cheeks, smaller to the back; folds round the neck
		head = lambda P: sm(P[:, 1] + .35 * (P[:, 2] - 5.4), 7.5, 7.9)
		ball = lambda P: sm(np.sqrt((np.abs(P[:, 0]) - .85) ** 2 + (P[:, 1] - 8.95) ** 2 + (P[:, 2] - 5.96) ** 2), .36, .5)
		beak = lambda P: 1 - sm(P[:, 1] - .25 * (P[:, 2] - 5.4), 9.3, 9.6) * .85
		r.plates(lambda P: head(P) * ball(P) * beak(P) * sm(P[:, 2], 4.5, 4.9), lambda P: .27 + .16 * sm(P[:, 2], 6.1, 6.45) * sm(P[:, 1], 8.2, 8.8), .032, .08)
		def folds(P):
			x, y, z = P.T
			t = y * .8 + z * .55
			w = .9 * np.sin(x * 1.9 + z * 1.3) + .6 * np.sin(x * 3.7 - y * 2.1 + 1) + .35 * np.sin(z * 6 + y * 3)
			a = 1 - np.abs(np.sin(t * 7.5 + w))
			b = 1 - np.abs(np.sin(t * 14 - 1.3 * w + z * 3))
			on = (1 - sm(y + .35 * (z - 5.4), 7.3, 7.9)) * sm(y, 4.2, 4.8)
			return -on * (.1 * a ** 3 + .03 * b ** 3)
		r.dent(folds)
		r.dent(lambda P: -.03 * (1 - np.abs(np.sin(P[:, 1] * 9 + 4 * P[:, 2] + np.sin(P[:, 0] * 4)))) ** 5 * sm(P[:, 1], 7.6, 8) * (1 - sm(P[:, 2], 4.6, 4.95)) * (1 - sm(P[:, 1], 9.2, 9.6)))
		r.mouth([(8.05, 5.19), (8.4, 5.27), (8.9, 5.3), (9.35, 5.36), (9.7, 5.36), (10.05, 5.3)], gape=20, up=.13, down=.16, inset=.17)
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
	r.marks.update(leg=np.array(keep), shell=allseeds, scutes=len(seeds))
	r.most = dict(shell=4600, horn=700, head=9000)
	return r, 7.7, 3.2, 4600, (0, 8.3, 5.3), 4.6


def armadillo():
	r = Rough((-4.3, -15, -0.2), (4.3, 10.5, 8.6), 0.07)
	# what is under the shell
	r.loft([(0, -4, 3.2, 2.1, 1.4), (0, 0, 3.1, 2.2, 1.5), (0, 4, 3.2, 1.7, 1.4)], 0.3)
	# head: a deep wedge with cheeks and a jaw under the plated forehead, small low eyes and a pig's nose
	r.loft([(0, 3.6, 3.9, 1.3, 1.35), (0, 5.2, 4.15, 1.1, 1.2)], .5)
	with r.fine((-2.1, 4.3, .95), (2.1, 9.8, 7.9), .037):
		r.loft([(0, 5.6, 4.25, 1.12, 1.28), (0, 6.45, 3.75, 1.1, 1.2), (0, 7.2, 3.1, .84, .86), (0, 7.9, 2.48, .54, .54), (0, 8.55, 2.05, .4, .36), (0, 8.95, 1.85, .33, .28)], .35, n=60)
		r.lump((.72, 6.2, 3.15), (.42, .95, .62), (-30, 0, -8), .35, True)     # cheek
		r.loft([(0, 5.7, 3.0, .75, .5), (0, 6.7, 2.45, .58, .42), (0, 7.6, 2.0, .4, .3), (0, 8.5, 1.72, .28, .2)], .2)   # jaw
		r.lump((0, 9.14, 1.86), (.37, .17, .3), (-28, 0, 0), .08)
		r.lump((.15, 9.3, 1.86), (.075, .1, .1), k=.03, mirror=True, dig=True)
		r.groove([(7.3, 2.38), (7.8, 2.06), (8.4, 1.82), (9.0, 1.64)], .04, side=True, k=.06)
		line = lambda y: 4.46 - .74 * (y - 5.8)
		def helmet(P):
			x, y, z = P.T
			d = r.c.d.reshape(-1) - .09
			return np.maximum(np.maximum(d, line(y) - z), np.maximum(y - 8.55, 5.15 - y + .2 * np.abs(x)))
		r.field(helmet, .04)
		r.plates(lambda P: sm(P[:, 2] - line(P[:, 1]), .02, .1) * (1 - sm(P[:, 1], 8.35, 8.55)) * sm(P[:, 1], 5.2, 5.4), lambda P: .3 - .09 * sm(P[:, 1], 6.8, 8.2), .07, .08, puff=.03)
		r.lids((1.1, 6.72, 3.5), .17, (.93, .34, .08), tilt=-8, open=.7)
		r.dent(lambda P: -.045 * (1 - np.abs(np.sin(P[:, 1] * 7 - P[:, 2] * 2 + np.sin(P[:, 2] * 3)))) ** 4 * (1 - sm(P[:, 1] + .3 * (P[:, 2] - 3), 5.9, 6.3)) * (1 - sm(P[:, 2] - line(P[:, 1]), -.1, .05)))
		r.mouth([(7.3, 2.38), (7.8, 2.06), (8.4, 1.82), (9.3, 1.58)], gape=14, up=.07, down=.07, inset=.09, tip=.72)
		# ears: tall, close together, like rolled leaves
		r.loft([(0.5, 5.35, 5.2, 0.3, 0.27), (0.76, 5.2, 5.9, 0.56, 0.3), (0.94, 5.1, 6.6, 0.52, 0.24), (1.0, 5.05, 7.3, 0.14, 0.08)], 0.12, True)
		r.loft([(0.7, 5.46, 5.6, .18, .12), (0.84, 5.36, 6.15, .34, .14), (0.96, 5.24, 6.8, .24, .1)], .08, True, dig=True)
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
	r.most = dict(shell=8500, head=6500)
	return r, 7.4, 1.8, 3800, (0, 6.9, 4.0), 6.2


def vulture():
	r = Rough((-5, -9.5, -0.2), (5, 4.5, 11), 0.075)
	# body: leaning, deep chest, hunched shoulders
	r.loft([(0, -4.4, 3.5, 0.8, 0.6), (0, -2.9, 4.1, 1.5, 1.25), (0, -1.0, 5.1, 2.0, 1.8), (0, 0.8, 6.0, 1.95, 1.85), (0, 1.8, 6.5, 1.4, 1.4)], .4)
	r.lump((1.35, 0.5, 7.0), (0.95, 1.4, 0.8), (-25, 0, 0), .5, True)
	# neck in an S, head, and the long deep hooked beak
	r.loft([(0, 1.5, 6.9, 0.85, 0.85), (0, 2.35, 7.1, 0.64, 0.64), (0, 2.6, 7.9, 0.52, 0.54), (0, 2.25, 8.6, 0.5, 0.54), (0, 2.1, 9.15, 0.54, 0.58)], .3)
	with r.fine((-1, .9, 7.5), (1, 4.4, 10.4), .02):
		r.loft([(0, 2.05, 9.4, .54, .56), (0, 2.5, 9.5, .56, .56), (0, 2.92, 9.47, .44, .42), (0, 3.2, 9.48, .31, .3)], .15)
		r.loft([(0, 2.5, 9.12, .4, .22), (0, 3.0, 9.22, .31, .17), (0, 3.3, 9.25, .25, .12)], .15)
		r.loft([(.34, 1.95, 9.84, .05, .05), (.45, 2.3, 9.86, .09, .08), (.46, 2.62, 9.87, .11, .1), (.36, 2.98, 9.78, .09, .08), (.25, 3.2, 9.7, .05, .05)], .12, True)   # the brow, from the beak to behind the eye
		r.lump((.44, 2.93, 9.6), (.12, .2, .1), (-12, 0, 20), .12, True, dig=True)   # hollow before the eye
		r.lids((.54, 2.66, 9.63), .135, (.9, .42, .02), tilt=-4, open=.72, heavy=1.1, socket=1.1, bags=2)
		r.groove([(2.62, 9.26), (2.8, 9.31), (3.0, 9.34), (3.3, 9.36)], .026, side=True, k=.07)
		r.dent(lambda P: -.02 * (1 - np.abs(np.sin(P[:, 2] * 15 + 2 * np.sin(P[:, 1] * 5) + 3 * P[:, 1]))) ** 4 * (1 - sm(P[:, 2], 8.7, 9.1)) * sm(P[:, 2], 7.5, 7.9))
		r.mouth([(2.62, 9.26), (2.8, 9.31), (3.0, 9.34), (3.6, 9.37)], gape=20, up=.06, down=.06, inset=.06, deep=.42, back=.3, tongue=0)
	with r.on("beak", ((-.6, 2.5, 8.6), (.6, 4.4, 10.1), .018)):   # deep at the root, straight, then one strong hook
		r.loft([(0, 3.2, 9.54, .29, .22), (0, 3.5, 9.53, .25, .22), (0, 3.74, 9.47, .2, .22), (0, 3.92, 9.34, .13, .17), (0, 4.01, 9.17, .06, .08), (0, 4.02, 9.05, .02, .025)], .04)
		r.loft([(.33, 2.9, 9.35, .018, .018), (.27, 3.3, 9.37, .018, .018), (.2, 3.75, 9.34, .018, .018)], .03, True, dig=True)
		r.dent(lambda P: -.035 * np.exp(-((P[:, 1] - .12 * (P[:, 2] - 9.5) - 3.5) / .035) ** 2) * sm(P[:, 2], 9.38, 9.44))   # the end of the cere
		r.lump((.27, 3.4, 9.6), (.05, .035, .085), (-35, 0, 0), .02, True, dig=True)
	with r.on("beak_j", ((-.6, 2.5, 8.6), (.6, 4.4, 10.1), .018)):
		r.loft([(0, 3.1, 9.24, .26, .12), (0, 3.45, 9.26, .2, .11), (0, 3.78, 9.25, .13, .08)], .02)
		r.lump((0, 3.5, 9.36), (.13, .36, .05), k=.03, dig=True)
	r.strand([(0, 2.95, 9.3), (0, 3.3, 9.33), (0, 3.62, 9.33)], [.1, .1, .03], "tongue_j", 8, .45, up=(0, 0, 1), n=6)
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
	for ring, (R, L) in enumerate(((.85, .95), (1.05, 1.1), (1.25, 1.2), (1.45, 1.2))):   # fine loose plumes
		n = 26 + ring * 5
		for i in range(n):
			a = math.tau * (i + .5 * ring) / n
			e = np.array((math.cos(a), 0, 0)) + np.array((0, .42, -.9)) * -math.sin(a)
			c = np.array((0, 1.75 - ring * .2, 7.2 - ring * .14))
			out = e * .8 + np.array((0, -.45, .15)) + gen.normal(0, .16, 3)
			p = c + e * R * .8
			l = L * gen.uniform(.75, 1.2)
			r.card([p, p + out * l * .5 + (0, 0, .1), p + out * l + (0, 0, -.06)], .3, np.cross(out, np.cross((0, .9, .4), out)) + (0, 1e-3, 0))
	r.most = dict(head=4800, beak=800, beak_j=300)
	return r, 10.1, 2.9, 3200, (0, 2.6, 9.2), 3.4


def warthog():
	r = Rough((-4.5, -9.5, -0.3), (4.5, 12.5, 13.5), 0.09)
	# barrel body on fine legs, level back, high shoulders
	r.loft([(0, -5.6, 7.5, 1.5, 1.6), (0, -4.3, 7.15, 2.05, 2.6), (0, -1.5, 6.5, 2.25, 3.05), (0, 1.5, 6.55, 2.15, 3.15), (0, 3.9, 7.0, 1.85, 3.0), (0, 5.2, 7.4, 1.5, 2.4)], .4, egg=.08)
	r.lump((0, 2.8, 9.3), (.95, 2.3, .8), k=1)
	r.loft([(0, 3.8, 7.5, 1.7, 2.7), (0, 5.6, 8.1, 1.55, 2.3), (0, 6.9, 8.6, 1.5, 2.0)], .9)
	# head: a huge long flat shovel, eyes high and far back, dished nose, flaring snout
	r.loft([(0, 6.8, 9.3, 1.45, 1.65), (0, 7.8, 9.0, 1.6, 1.7), (0, 8.9, 8.1, 1.28, 1.35), (0, 10.0, 7.15, 1.0, 0.98), (0, 11.0, 6.4, 1.08, .85), (0, 11.5, 6.05, 1.12, .82)], .4, sq=2.8)
	with r.on("nose", ((-1.6, 10.8, 4.4), (1.6, 13.2, 7.2), .045)):   # the flat disc of the snout, low on the front
		r.lump((0, 12.1, 5.55), (1.0, .36, .6), (-24, 0, 0), .04)
		r.lump((.4, 12.45, 5.42), (.2, .2, .2), k=.05, mirror=True, dig=True)
	r.loft([(0, 7.0, 6.9, 1.3, 1.8), (0, 8.4, 6.3, 1.2, 1.45), (0, 9.7, 5.75, .98, .98), (0, 10.9, 5.3, .8, .5)], .4)
	r.lump((1.1, 7.7, 7.2), (.6, 1.3, 1.4), (-25, 0, 0), .5, True)
	r.groove([(9.6, 5.95), (10.3, 5.55), (11.0, 5.3), (11.6, 5.15)], .06, side=True)
	r.lump((1.3, 8.1, 10.1), (.34, .7, .34), (-35, 0, 0), .35, True)   # brow
	r.lump((1.25, 8.0, 8.9), (.6, .85, .75), (-30, 0, 0), .5, True)   # broad across the cheekbones
	r.loft([(1.4, 8.1, 8.55, .55, .6), (2.1, 8.05, 8.5, .36, .42), (2.42, 8.05, 8.72, .26, .28), (2.55, 8.05, 8.88, .2, .2)], .35, True)   # the big warts below the eyes
	r.loft([(1.0, 10.1, 7.45, .3, .34), (1.4, 10.1, 7.6, .18, .2)], .2, True)
	r.lump((1.05, 10.7, 6.2), (.42, .7, .42), k=.25, mirror=True)
	r.strand([(1.0, 10.75, 6.1), (1.75, 11.05, 6.05), (2.15, 11.2, 6.7), (2.1, 11.15, 7.6), (1.75, 11.05, 8.25)], [.3, .3, .25, .16, .03], "horn", 9, n=12, mirror=True)
	r.strand([(1.0, 10.45, 5.75), (1.55, 10.65, 5.85), (1.75, 10.75, 6.5)], [.2, .17, .03], "horn_j", 8, n=7, mirror=True)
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
	for i in range(300):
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
		r.card(pts, .5, r.normal(pts[2][None])[0] + (0, 0, .4), n=6)
	for i in range(44):  # white whiskers along the jaw
		y = 7.5 + 2.1 * gen.random()
		q = r.snap((2.2, y, 6.9 - .62 * (y - 7.6) - .7 * gen.random()), 10)[0]
		r.card([q - (.1, 0, 0), q + (.2, -.3, -.02), q + (.36, -.7, -.06), q + (.46, -1.0, .06)], .24, (1, .2, .3), mirror=True)
	with r.fine((-3.3, 6.9, 4.6), (3.3, 13.2, 11.4), .05):
		r.lump((1.5, 8.62, 9.12), (.34, .34, .42), (-30, 0, 0), .2, True)   # the heavy bag under the eye
		r.lids((1.52, 8.4, 9.68), .27, (.88, .46, .12), tilt=-6, heavy=1.25, open=.66, bags=4)
		r.mouth([(9.6, 5.95), (10.3, 5.55), (11.0, 5.3), (12.1, 5.05)], gape=18, up=.2, down=.2, inset=.2, chin=.84, tip=.6)
		r.groove([(8.62, 9.5), (9.0, 9.0), (9.3, 8.5), (9.5, 8.1)], .05, side=True, k=.12)   # the tear line down from the eye
		on = lambda P: sm(P[:, 1], 7.2, 7.9) * (1 - sm(P[:, 2] + .8 * (P[:, 1] - 8), 9.3, 10.2)) * sm(np.abs(P[:, 0]), .5, .9)
		r.dent(lambda P: -.045 * (1 - np.abs(np.sin(P[:, 1] * 5 + P[:, 2] * 3 + 1.2 * np.sin(P[:, 2] * 2.3)))) ** 4 * on(P))
		r.dent(lambda P: -.05 * (1 - np.abs(np.sin(P[:, 1] * 6.5 + P[:, 2] * 2.5 + .5 * np.cos(P[:, 0] * 2)))) ** 4 * sm(P[:, 1], 10.7, 11.1) * sm(P[:, 2], 5.9, 6.3))   # wrinkles over the snout
	r.most = dict(head=7500, horn=1400, nose=900)
	return r, 10, 2.8, 4800, (0, 9.0, 8.4), 8


def meerkat():
	r = Rough((-4.5, -17.5, -0.3), (4.5, 10.5, 14), 0.095)
	# a long slim body, arched over the hips, on thin legs; head up
	r.loft([(0, -7.0, 5.2, 1.7, 1.9), (0, -5.0, 6.1, 2.35, 2.9), (0, -2.2, 6.8, 2.35, 2.9), (0, .8, 6.8, 2.0, 2.45), (0, 3.2, 6.9, 1.75, 2.1), (0, 4.4, 7.5, 1.55, 1.8)], .5)
	r.loft([(0, 3.6, 7.5, 1.55, 1.8), (0, 4.9, 8.8, 1.3, 1.4), (0, 5.6, 9.6, 1.3, 1.35)], .6)
	# head: round and wide at the cheeks, then a short pointed muzzle
	r.lump((0, 6.2, 10.75), (1.85, 1.75, 1.65), k=.4)
	r.lump((.95, 6.5, 10.1), (.95, 1.2, .95), k=.45, mirror=True)
	r.lump((0, 6.75, 11.45), (1.35, 1.0, .85), k=.4)   # forehead
	r.loft([(0, 6.9, 10.4, 1.25, 1.2), (0, 7.75, 10.15, .85, .85), (0, 8.35, 9.95, .58, .6), (0, 8.75, 9.82, .44, .44)], .4)
	with r.on("nose"):
		r.lump((0, 8.98, 9.98), (.38, .29, .3), k=.08)
		r.lump((.17, 9.22, 9.98), (.08, .12, .09), k=.04, mirror=True, dig=True)
	r.groove([(-.85, 9.72), (-.45, 9.5), (0, 9.52), (.45, 9.5), (.85, 9.72)], .035)
	r.groove([(0, 9.8), (0, 9.52)], .03)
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
	r.coat(lambda P, N: 1. * (P[:, 1] < -8) * (P[:, 1] > -16), lambda P, N: np.stack([0 * P[:, 0], -1 + 0 * P[:, 0], -.35 + 0 * P[:, 0]], 1), .9, .16, 150, lift=.06, gap=.34)
	with r.fine((-2.4, 5.9, 8.7), (2.4, 9.6, 12.8), .042):
		r.loft([(.2, 7.72, 11.42, .2, .18), (.7, 7.7, 11.55, .24, .2), (1.2, 7.35, 11.55, .24, .2), (1.6, 6.75, 11.35, .16, .14)], .3, True)   # the ridge over the eyes
		r.lids((.84, 7.72, 10.98), .31, (.7, .71, .05), tilt=10, open=.74, heavy=1.0, socket=.6, back=.4)
		r.mouth([(7.85, 9.74), (8.2, 9.62), (8.6, 9.54), (9.1, 9.52)], gape=24, up=.1, down=.1, inset=.1, teeth=[(.72, .6, .13, .04, False), (.78, .55, .11, .04, True)], tip=.7)
	r.most = dict(head=3800)
	return r, 9.7, 1.3, 7000, (0, 6.9, 10.3), 6.5


def giraffe():
	r = Rough((-2.6, -5.5, -0.2), (2.6, 9, 21.5), 0.075)
	# short body, shoulders much higher than the hips, back slopes straight down
	r.loft([(0, -2.85, 8.85, 1.0, 1.15), (0, -1.9, 8.8, 1.35, 1.6), (0, -.3, 8.65, 1.5, 1.95), (0, 1.2, 8.95, 1.42, 2.2), (0, 2.3, 9.3, 1.1, 2.0)], .4, egg=.15)
	r.lump((.72, 2.55, 8.5), (.6, .62, .95), k=.5, mirror=True)   # point of the shoulder
	r.lump((1.0, 1.5, 9.6), (.5, .95, 1.6), (18, 0, 0), .6, True)   # shoulder blade, running down into the leg
	r.lump((0, 1.3, 10.9), (.42, 1.1, .7), (20, 0, 0), .8)
	# neck: wide where it leaves the chest, straight, slightly slimmer to the top
	r.loft([(0, 1.7, 9.6, .85, 1.8), (0, 2.6, 11.4, .62, 1.25), (0, 3.45, 13.6, .5, .88), (0, 4.2, 15.8, .44, .68), (0, 4.75, 17.4, .42, .6)], .7)
	# head, measured on the photo from the side: deep behind the eye, one long slope to soft hanging lips
	with r.fine((-1.95, 3.95, 15.5), (1.95, 8.1, 20.1), .028):
		r.loft([(0, 4.75, 17.7, .48, .66), (0, 5.4, 17.6, .58, .86), (0, 6.1, 17.12, .43, .68), (0, 6.7, 16.77, .31, .46), (0, 7.14, 16.56, .36, .38)], .25, n=60, sq=2.3)
		r.lump((0, 5.98, 18.14), (.27, .42, .28), (-30, 0, 0), .25)      # the bump on the forehead
		r.lump((.4, 5.25, 17.1), (.2, .6, .46), (-20, 0, 0), .2, True)     # cheek
		r.loft([(.55, 5.75, 17.62, .1, .12), (.44, 6.2, 17.25, .09, .1), (.31, 6.75, 16.95, .06, .07)], .16, True)   # the bone from the eye to the nose
		r.lump((.4, 6.25, 16.92), (.07, .36, .12), (-32, 0, 14), .2, True, dig=True)
		r.loft([(.36, 5.95, 18.02, .08, .07), (.56, 5.66, 18.1, .12, .1), (.62, 5.35, 18.08, .12, .1), (.56, 5.05, 17.95, .07, .07)], .14, True)   # the ridge over the eye
		r.lump((0, 7.3, 16.42), (.38, .32, .24), (-18, 0, 0), .15)          # upper lip, hanging over
		r.lump((0, 7.08, 16.2), (.3, .38, .16), (-18, 0, 0), .14)          # lower lip and chin
		r.groove([(6.5, 16.52), (6.85, 16.36), (7.2, 16.24), (7.5, 16.2)], .025, side=True, k=.05, near=1)
		r.groove([(-.25, 16.24), (0, 16.2), (.25, 16.24)], .025, k=.05, near=1)
		for q, a in (((.13, 7.7, 16.62), .045), ((.2, 7.6, 16.72), .065), ((.28, 7.4, 16.8), .04)):   # nostrils: long slits, closing upwards
			r.ball(r.snap(q, 12)[0], a, .05, dig=True)
		r.loft([(.25, 5.2, 18.35, .26, .28), (.33, 5.17, 18.8, .2, .21), (.38, 5.15, 19.1, .16, .17), (.4, 5.15, 19.28, .18, .18)], .16, True)
		r.loft([(.45, 4.72, 18.15, .12, .14), (.9, 4.55, 18.35, .13, .32), (1.3, 4.48, 18.45, .09, .3), (1.68, 4.45, 18.52, .03, .06)], .1, True)
		r.loft([(.75, 4.78, 18.28, .07, .13), (1.05, 4.69, 18.38, .08, .2), (1.4, 4.6, 18.46, .05, .13)], .05, True, dig=True)
		r.lids((.64, 5.52, 17.83), .155, (.86, .5, -.06), tilt=-10, open=.66, heavy=1.3, bags=1)
		r.mouth([(6.5, 16.52), (6.85, 16.36), (7.2, 16.24), (7.75, 16.2)], gape=18, up=.06, down=.06, inset=.07, teeth=[(.66, .2, .05, .03, True), (.64, .55, .05, .03, True)], tip=.56)
	# legs, measured on the photos: broad where they leave the shoulder and the haunch, straight and sturdy below
	r.loft([(1.0, 1.6, 9.2, .64, 1.35), (1.06, 1.72, 7.6, .62, 1.02), (1.0, 1.8, 6.4, .5, .64), (.92, 1.85, 5.3, .39, .46), (.86, 1.93, 4.45, .36, .4), (.84, 1.98, 4.0, .38, .42), (.82, 1.88, 3.5, .29, .32), (.8, 1.85, 2.2, .25, .28), (.8, 1.85, 1.1, .25, .28), (.8, 1.9, .75, .31, .33), (.8, 2.02, .42, .3, .34)], .35, True)
	r.loft([(.92, -1.95, 8.7, .86, 1.6), (1.08, -2.05, 7.5, .8, 1.42), (1.02, -2.3, 6.45, .56, .95), (.93, -2.6, 5.5, .39, .58), (.88, -2.86, 4.7, .33, .45), (.86, -2.8, 4.15, .3, .36), (.84, -2.62, 3.2, .25, .28), (.84, -2.52, 1.9, .24, .27), (.84, -2.48, .95, .29, .31), (.84, -2.36, .42, .3, .34)], .4, True)
	hooves(r, .8, 2.1, .2, .48, .44, .18)
	hooves(r, .84, -2.3, .2, .48, .44, .18)
	r.loft([(0, -3.5, 9.5, .16, .18), (0, -3.95, 8.6, .11, .11), (0, -4.0, 7.0, .08, .08), (0, -3.95, 6.2, .07, .07)], .2)
	for i in range(12):
		a = math.tau * i / 12
		r.strand([(0, -3.95, 6.5), (.14 * math.cos(a), -3.97 + .14 * math.sin(a), 5.6), (.07 * math.cos(a), -3.95 + .07 * math.sin(a), 4.3 + .1 * (i % 4))], [.06, .09, .015], "hair", 4, .6, n=4)
	# short brush of a mane
	for i in range(110):
		t = i / 109
		y, z = np.interp(t, (0, .25, .5, .75, 1), (4.35, 3.55, 2.75, 1.75, .6)), np.interp(t, (0, .25, .5, .75, 1), (18.0, 16, 14, 12.5, 11.6))
		c = np.array((0, y + .3, z))
		for s in np.linspace(0, 2.2, 40):
			p = c + np.array((0, -.93, .36)) * s
			if r.value(p)[0] > 0:
				break
		L = .6 + .14 * r.rng.random()
		x = .07 * (i % 3 - 1)
		r.card([p + (x, .16, -.07), p + np.array((x * 1.5, -.75, .4)) * (1, L * .5, L * .5), p + np.array((x * 2, -.95, .5)) * (1, L, L)], .55, (1 if i % 2 else -1, -.2, .2))
	r.most = dict(head=6000)
	return r, 19.7, 15.5, 7500, (0, 5.5, 17.6), 4.6


def lion():
	r = Rough((-4.6, -14.5, -0.3), (4.6, 11.5, 15), 0.1)
	r.loft([(0, -6.0, 7.6, 1.45, 1.75), (0, -4.3, 7.5, 1.85, 2.3), (0, -1.6, 7.2, 1.85, 2.4), (0, 1.3, 7.1, 1.95, 2.8), (0, 3.8, 7.3, 1.8, 2.75), (0, 5.0, 7.8, 1.5, 2.2)], .5)
	r.lump((0, 2.6, 9.5), (.9, 1.7, .7), k=.9)
	r.loft([(0, 4.0, 8.2, 1.7, 2.3), (0, 5.6, 9.6, 1.5, 1.9), (0, 6.3, 10.6, 1.5, 1.7)], .8)
	# the face, measured on photos from the side and the front: tall, a long straight slope from the crown to the nose, deep square muzzle and chin
	r.lump((0, 6.75, 11.5), (1.68, 1.75, 1.78), k=.4)
	r.lump((1.05, 7.3, 11.15), (.84, 1.05, .95), k=.5, mirror=True)   # cheekbones: the widest place, level with the eyes
	r.loft([(0, 7.35, 12.0, 1.12, .78), (0, 8.04, 11.38, .95, .84), (0, 8.7, 10.82, .7, .72), (0, 9.4, 10.25, .6, .52)], .35, sq=2.7)
	r.loft([(0, 7.4, 9.75, 1.08, .95), (0, 8.9, 9.5, .8, .7)], .4)
	r.lump((.52, 9.2, 9.52), (.6, .64, .6), (0, 0, -8), .42, True)    # whisker pads
	r.loft([(0, 7.4, 9.0, .86, .7), (0, 8.8, 8.75, .62, .46)], .35)
	r.lump((0, 9.06, 8.74), (.66, .58, .54), k=.3)    # chin
	with r.on("nose", ((-1, 9.2, 9.0), (1, 10.8, 10.9), .035)):   # broad at the top, a point at the lip
		r.loft([(0, 9.72, 10.34, .62, .17), (0, 9.95, 10.05, .5, .2), (0, 9.9, 9.68, .15, .15)], .05, sq=2.4)
		r.lump((.34, 10.14, 9.98), (.15, .14, .09), (0, 30, 0), .04, True, dig=True)
	r.lump((.72, 8.45, 11.82), (.36, .3, .26), (-40, 0, -10), .22, True)   # the swellings over the eyes
	r.lump((2.15, 6.25, 12.45), (.74, .34, .8), (-12, 24, -25), .3, True)
	r.lump((2.24, 6.58, 12.45), (.5, .22, .54), (-12, 24, -25), .1, True, dig=True)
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
		d = np.minimum(e(np.array((0, 5.2, 11.0)), np.array((2.6, 1.8, 2.85))), e(np.array((0, 4.6, 8.0)), np.array((2.45, 2.0, 2.8))))
		d = np.minimum(d, e(np.array((0, 4.7, 9.9)), np.array((2.1, 1.9, 2.0))))
		return np.minimum(d, e(np.array((0, 5.3, 6.5)), np.array((1.5, 1.2, 2.0))))
	r.field(bulk, .6)
	face = lambda P: (np.abs(P[:, 0]) < np.interp(P[:, 2], (8.2, 9.0, 10.0, 11.2, 11.9, 12.5, 13.0), (.6, .95, 1.28, 1.72, 1.6, 1.1, .3))) & (P[:, 1] > 6.9)   # widest at the eyes
	def mane(P, N):
		ear = (np.hypot(np.abs(P[:, 0]) - 2.15, P[:, 2] - 12.45) < .95) & (P[:, 1] > 5.6)
		return .9 * (P[:, 1] > 2.7) * (P[:, 1] < 8.0) * (~face(P)) * (P[:, 2] > 4.9) * (~ear)
	def fl(P, N):
		x, y, z = P.T
		q = np.stack([x * .55, -.9 + 0 * x, (z - 10.7) * .42 - .2], 1)
		low = sm(-z, -9.5, -7.5)[:, None]
		return q * (1 - low) + low * np.stack([x * .12, -.45 + 0 * x, -1 + 0 * x], 1)
	r.coat(mane, fl, lambda P: np.where(P[:, 2] < 8, 2.6, 2.0), .24, 760, lift=.15, gap=.34)
	with r.fine((-2.0, 7.0, 7.7), (2.0, 10.7, 13.6), .04):
		r.lids((1.02, 8.15, 11.5), .235, (.58, .8, .12), tilt=14, open=.6, heavy=1.2, bags=2, socket=.8, back=.6)
		cut = lambda pts, w=.035, k=.09, out=.9, **q: r.groove(pts, w, k=k * 1.5, out=out, **q)   # shallow, soft folds
		cut([(0, 9.62), (0, 9.05)], .035, .05, 0)
		cut([(0, 9.08), (.38, 8.95), (.75, 9.0), (1.02, 9.22)], .05, .05, 0, mirror=True)      # mouth
		cut([(8.3, 9.06), (8.7, 8.98), (9.1, 8.98)], .045, .05, 0, side=True)
		cut([(0, 12.75), (.02, 12.3), (0, 11.85)], .045, .16)                                # the furrow down the forehead
		cut([(.16, 12.15), (.24, 11.9), (.34, 11.62), (.5, 11.4)], .035, .12, mirror=True)
		cut([(.42, 12.6), (.8, 12.42), (1.15, 12.05)], .026, .12, mirror=True)
		cut([(.7, 11.14), (.6, 10.85), (.64, 10.5), (.8, 10.2), (.86, 9.95)], .045, .1, mirror=True)   # the tear line beside the nose
		cut([(.94, 10.98), (.84, 10.7), (.88, 10.4), (1.02, 10.1)], .03, .1, mirror=True)
		cut([(8.55, 10.35), (8.38, 9.95), (8.36, 9.55), (8.5, 9.2)], .05, .16, side=True)      # the fold behind the whisker pads
		cut([(8.0, 10.9), (7.85, 10.4), (7.9, 9.8)], .04, .16, side=True)
		r.mouth([(8.3, 8.98), (8.7, 8.93), (9.2, 9.0), (9.9, 9.05)], gape=30, up=.22, down=.26, inset=.14, bow=((0, 0), (.38, -.1), (.75, -.05), (1.02, .1)), teeth=[(.66, .74, .58, .095, False), (.74, .58, .5, .085, True), (.8, .14, .09, .04, False), (.8, .38, .1, .04, False), (.82, .14, .08, .035, True)], tip=.66)
	r.most = dict(head=7500, nose=600)
	return r, 10.2, 4.3, 6000, (0, 7.9, 10.9), 7.5


def elephant():
	r = Rough((-6.6, -6.5, -0.2), (6.6, 10.6, 11.2), 0.09)
	# high shoulders, a dip, then the hip, falling away steeply to the tail; the belly slopes down towards the back
	r.loft([(0, -3.9, 6.9, 1.5, 1.6), (0, -3.0, 6.7, 2.0, 2.5), (0, -1.2, 6.5, 2.35, 2.75), (0, .8, 6.75, 2.3, 2.7), (0, 2.6, 7.15, 1.95, 2.7), (0, 3.7, 7.3, 1.5, 2.3)], .4, egg=.14)
	r.lump((0, 2.7, 9.2), (.95, 1.3, .9), k=.9)
	r.lump((0, -2.4, 8.7), (.95, 1.5, .75), k=.9)
	r.lump((1.1, -2.8, 7.5), (.7, 1.1, .9), k=.8, mirror=True)
	r.loft([(0, 3.2, 7.6, 1.5, 1.9), (0, 5.0, 7.7, 1.25, 1.55)], .7)
	# head, measured on the photo from the side: long from the ear to the face, domed forehead, the face running straight into the trunk
	trunk = [(0, 5.2, 8.25, 1.25, 1.35), (0, 6.2, 8.15, 1.34, 1.48), (0, 7.0, 7.3, 1.14, 1.33), (0, 7.75, 6.2, .9, 1.12), (0, 8.2, 5.1, .7, .84), (0, 8.35, 4.0, .56, .62), (0, 8.3, 2.6, .46, .48),
		(0, 8.42, 1.35, .36, .37), (0, 8.8, .66, .3, .3), (0, 9.35, .56, .26, .26)]
	r.loft(trunk, .35, n=90)
	r.lump((0, 6.85, 8.55), (1.05, .9, .9), (-35, 0, 0), .5)
	r.lump((.5, 5.9, 9.05), (.75, .95, .6), k=.5, mirror=True)
	r.lump((1.42, 5.95, 8.55), (.24, .55, .5), k=.45, mirror=True, dig=True)    # the hollow temple
	r.lump((.85, 6.0, 6.65), (.5, .95, 1.0), (-15, 0, 0), .4, True)              # cheek
	r.loft([(0, 5.3, 6.6, .95, .95), (0, 6.3, 5.95, .72, .6), (0, 6.95, 5.6, .42, .34)], .35)
	sheath = [(1.0, 6.95, 7.0, .3, .36), (.86, 7.3, 6.1, .34, .38), (.8, 7.55, 5.55, .31, .33)]
	r.loft(sheath, .3, True)    # the sheath the tusk grows from
	for x in (-.09, .09):
		r.lump((x, 9.62, .56), (.06, .2, .1), k=.03, dig=True)
	r.loft([(.95, 6.95, 7.72, .12, .1), (1.13, 6.6, 7.84, .15, .13), (1.16, 6.2, 7.72, .1, .1)], .2, True)   # the bone over the eye
	r.strand([(.74, 7.3, 5.85), (.95, 8.1, 5.05), (1.08, 9.1, 4.65), (1.0, 10.1, 4.8)], [.25, .25, .2, .03], "horn", 10, n=12, mirror=True)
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
		th_ = np.arctan2(v - 8.3, u + .5)       # folds fan out from where the ear joins the head
		ra = np.hypot(v - 8.3, u + .5)
		low = sm(-v, -8.9, -7.4)
		out = sm(ra, 1.2, 3.6)
		fan = np.sin(th_ * 13 + .9 * np.sin(ra * 1.7) + .6 * np.sin(th_ * 5))
		d2 = d2 + (.07 * np.abs(np.sin(th_ * 17 + 1)) + .05 * np.sin(th_ * 41)) * sm(ra, 2, 3) * (.25 + .75 * low)     # ragged rim
		sheet = 5.1 - .66 * u - .05 * u * u + .1 * np.sin(v * 2.1 + u) * np.clip(u, 0, 2) * .8 + .22 * np.exp(-((u - 3.3) / .7) ** 2)
		sheet = sheet + .24 * out * (.35 + .65 * low) * fan                                                                    # broad folds
		sheet = sheet - .2 * np.exp(-((u - .8) / .42) ** 2 - ((v - 8.0) / 1.1) ** 2)                                          # the hollow behind the joint
		vein = 1 - np.abs(np.sin(th_ * 4.5 + .35 * np.sin(ra * 2.6) + .5))
		vein2 = 1 - np.abs(np.sin(th_ * 9 - .5 * np.sin(ra * 3.1)))
		th = .15 - .022 * np.clip(u, 0, 4) + .12 * vein ** 7 * sm(ra, .8, 1.4) * (1 - sm(ra, 3.4, 4.8)) + .07 * vein2 ** 8 * sm(ra, 1.8, 2.4)
		th = th - .03 * (1 - np.abs(np.sin(ra * 7 + 1.5 * np.sin(th_ * 6)))) ** 3
		top = sm(v, 8.3, 9.0) * np.exp(-((d2 + .2) / .2) ** 2)                                                                  # the rolled upper edge
		th, sheet = th + .1 * top, sheet + .1 * top
		q1, q2 = np.maximum(d2, 0), np.maximum(np.abs(y - sheet) * .8 - th, 0)
		return np.minimum(np.maximum(d2, np.abs(y - sheet) * .8 - th), 0) + np.hypot(q1, q2)
	with r.on("flap", ((-5.3, 1.2, 4.0), (5.3, 6.4, 10.4), .05)):
		r.field(ear, .1)
	r.loft([(.95, 5.1, 9.1, .3, .4), (1.2, 5.1, 8.4, .36, .6), (1.15, 5.1, 7.0, .34, .5), (.95, 5.1, 5.9, .2, .3)], .35, True)     # where it joins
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
	with r.fine((-1.85, 4.5, -.2), (1.85, 10.2, 10.2), .04):
		r.lids((1.2, 6.6, 7.48), .155, (.94, .33, .0), tilt=-8, open=.66, heavy=1.35, bags=2)
		near = lambda P: np.exp(-((P[:, 1] - 6.6) ** 2 + (P[:, 2] - 7.4) ** 2) / .9) * (np.abs(P[:, 0]) > .6)
		r.dent(lambda P: -.03 * near(P) * (1 - np.abs(np.sin(np.hypot(P[:, 1] - 6.6, (P[:, 2] - 7.48) * .8) * 16 + np.sin(P[:, 2] * 5)))) ** 3)
		def wrinkles(P):
			x, y, z = P.T
			ring = 1 - np.abs(np.sin(z * 11 + .9 * np.sin(x * 2.5 + z) + .5 * np.sin(x * 7)))
			trunk = np.maximum(sm(y + .45 * (z - 6), 7.4, 8.0), 1 - sm(z, 4.9, 5.4)) * (1 - sm(z, 7.2, 8.0)) * sm(z, .7, 1.2)
			brow = 1 - np.abs(np.sin(z * 6 + .8 * np.cos(x * 2) + .4 * np.sin(x * 9)))
			cheek = 1 - np.abs(np.sin((y * 1.2 + x) * 6 + 1.5 * np.sin(z * 2.2)))
			cross = 1 - np.abs(np.sin(z * 7 - y * 2 + np.sin(y * 5)))
			side = sm(np.abs(x), .7, 1.0) * (1 - sm(y, 7.2, 7.7)) * sm(z, 5.2, 5.7) * (1 - sm(z, 8.3, 9.0))
			return -.075 * ring ** 3 * trunk - .035 * brow ** 4 * sm(y, 6.9, 7.3) * sm(z, 7.2, 7.9) * (1 - sm(z, 9, 9.5)) - side * (.04 * cheek ** 4 + .02 * cross ** 4)
		r.dent(wrinkles)
		with r.on("bare", ((-2.2, 4.0, -.5), (2.2, 10.4, 10.2), .08)):
			r.loft(trunk, .35, n=90)
			r.loft(sheath, .3, True)
		bare = r.parts.pop("bare")
		r.mouth([(6.3, 6.35), (6.8, 5.95), (7.3, 5.6), (7.8, 5.3)], gape=18, up=.12, down=.14, inset=.14, chin=.85, tip=.5, bare=bare)
	r.most = dict(head=7600, flap=4500, horn=1000)
	return r, 10.1, 10.5, 5500, (0, 7.0, 7.2), 9.5


ALL = dict(Cow=cow, Koala=koala, GiantTortoise=tortoise, Armadillo=armadillo, Vulture=vulture, Warthog=warthog, Meerkat=meerkat, Giraffe=giraffe, Lion=lion, Elephant=elephant)
TONE = dict(fur=(.3, .25, .2), body=(.36, .31, .27), head=(.36, .31, .27), flap=(.36, .31, .27), hair=(.33, .28, .24), feather=(.28, .235, .20), horn=(.72, .66, .54), hoof=(.13, .11, .10), nose=(.10, .085, .08), ear=(.12, .10, .09),
	beak=(.42, .40, .35), shell=(.30, .255, .215), eye=(.012, .01, .009), inner=(.20, .055, .055), tongue=(.42, .16, .16), tooth=(.75, .70, .58))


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
		p.inputs["Base Color"].default_value = (*TONE[what.split("_")[0]], 1)
		if what == "fur":
			t = m.node_tree.nodes.new("ShaderNodeTexImage")
			t.image = bpy.data.images.load(hair_picture(f"{out}/{name}_hair.png"))
			m.node_tree.links.new(t.outputs["Color"], p.inputs["Base Color"])
			m.node_tree.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
		p.inputs["Roughness"].default_value = .12 if what == "eye" else .8
		o.data.materials.append(m)
		if "inner" in o.data.attributes:  # the lining of the mouth
			q = bpy.data.materials.new("inner")
			q.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*TONE["inner"], 1)
			q.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .5
			o.data.materials.append(q)
			a = np.empty(len(o.data.vertices), np.float32)
			o.data.attributes["inner"].data.foreach_get("value", a)
			for f in o.data.polygons:
				f.material_index = int(a[list(f.vertices)].mean() > .5)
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
	suns = []
	for rot, e in (((.7, -.35, -.5), 3.6), ((.9, 0, 2.4), .8)):
		s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
		s.data.energy, s.data.angle, s.rotation_euler = e, .2, rot
		sc.collection.objects.link(s)
		suns.append((s, rot))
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
		back=((-.75, -.85, .4), c, span * 1.05), head=((-.75, .8, .12), h, hs * k), face=((0, 1, .0), h, hs * k), profile=((-1, 0, .0), h, hs * k),
		open=((-.75, .8, -.02), h, hs * k), openside=((-1, 0, .0), h, hs * k), openface=((0, 1, .0), h, hs * k))
	only = os.environ.get("SHOTS", "side,front,three,back,head,face,profile,open,openside,openface").split(",")
	gaping = False
	for n, (v, at, w) in shots.items():
		if n not in only or (n.startswith("open") and not r.jaw):
			continue
		if n.startswith("open") and not gaping:  # drop the jaw
			gaping = True
			for o, _ in obs:
				if "jaw" in o.data.attributes:
					a = np.empty(len(o.data.vertices), np.float32)
					o.data.attributes["jaw"].data.foreach_get("value", a)
					o.data.vertices.foreach_set("co", (r.jaw.swing(S.co(o) / k, -a * r.jaw.gape) * k).astype(np.float32).ravel())
					o.data.update()
		v = Vector(v).normalized()
		for s, rot in suns:  # light from straight ahead for the front views, so both sides can be compared
			s.rotation_euler = (-.75, 0, 0) if n in ("front", "face", "openface") else rot
		cam.location, cam.rotation_euler, cam.data.ortho_scale = at + v * d * 2, (-v).to_track_quat("-Z", "Y").to_euler(), w
		sc.render.filepath = f"{out}/{name}_{n}.png"
		bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
	a = sys.argv[1:]
	out = a[a.index("--out") + 1] if "--out" in a else "/tmp/rough"
	os.makedirs(out, exist_ok=True)
	for n in [x for x in a if x in ALL] or ALL:
		render(n, out, int(os.environ.get("RES", "640")), int(os.environ.get("SAMPLES", "16")))
