"""Rough clay shapes of the animals remade from Alex's photos (animal-fixes/references/<animal>/pick-*.jpg).

    python assets/blender/rough_shapes.py Warthog Koala --out /tmp/rough      # a sheet of each, no colours or rig

Each function reads its proportions off the photos. Needs scipy and scikit-image besides bpy.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from scipy.interpolate import PchipInterpolator  # noqa: E402
from scipy.ndimage import map_coordinates  # noqa: E402

from rough_kit import Rough, cells, curve, hair_picture  # noqa: E402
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
	r.loft([(1.25, -5.3, 7.6, 1, 2.45), (1.5, -5.59, 5.8, 1, 2.08), (1.45, -6.22, 4.4, .68, 1.36), (1.4, -6.8, 3.3, .44, .7), (1.4, -6.85, 2.8, .42, .58), (1.4, -6.55, 1.8, .34, .42), (1.4, -6.35, .95, .41, .45), (1.4, -6.1, .5, .43, .52)], 0.5, True)
	hooves(r, 1.4, 3.75, .27, .66, .62, .26)
	hooves(r, 1.4, -6, .27, .66, .62, .26)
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
	r.loft([(0, -5.3, 5.5, 2.5, 2.5), (0, -4.0, 5.9, 3.3, 3.5), (0, -1.4, 6.5, 3.5, 3.6), (0, 1.8, 6.8, 3.1, 3.15), (0, 4.0, 7.2, 2.5, 2.6)], egg=0.08)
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
	r.loft([(1.7, -4.4, 6.6, 1.5, 2.3), (2.6, -5.1, 4.0, 1.5, 2.6), (2.8, -6.1, 2.3, 1.15, 1.6), (2.75, -6.45, 1.15, .95, 1.1), (2.75, -5.55, .65, .95, 1.2)], 1.0, True)
	for y in (4.6, -4.65):
		toes(r, 2.7, y, 0.5, 4, 0.72, (0.3, 0.72, 0.42), fan=14)
		claws(r, 2.7, y + 0.6, 0.55, 4, 0.78, 0.75, 0.17, drop=0.6)
	ear = lambda P: np.hypot(np.abs(P[:, 0]) - 3.0, P[:, 2] - 11.1)
	def rim(P, N):
		ax = np.abs(P[:, 0])
		return sm(ear(P), .55, 1.2) * (ear(P) < 2.0) * (P[:, 1] > 4.8) * (P[:, 1] < 6.7) * ((ax > 2.5) | (P[:, 2] > 12.1))
	out = lambda P, N: np.stack([np.sign(P[:, 0]) * (np.abs(P[:, 0]) - 2.7), 0 * P[:, 0] + .1, P[:, 2] - 11.0], 1)
	tuft(r, rim, out, .85, 0.22, 230)
	with r.fine((-2.9, 6.2, 6.3), (2.9, 10.4, 12.6), .05):
		r.lids((1.45, 8.0, 9.85), .28, (.66, .74, .1), tilt=6, open=.72, heavy=1.1, bags=1)
		r.groove([(8.0, 7.95), (8.4, 7.78), (8.9, 7.6), (9.2, 7.5)], .05, side=True, k=.08)
		r.mouth([(8.0, 7.95), (8.4, 7.78), (8.9, 7.6), (9.5, 7.5)], gape=22, up=.16, down=.16, inset=.16, teeth=[(.66, .15, .16, .07, False), (.66, .15, .13, .07, True)], tip=.58)
	# thick woolly fur: all over the body, shorter on the lower legs, fine and short on the face, long and loose inside the ears
	n0 = len(r.cards)
	inbox = lambda P: (P[:, 0] < 2.8) & (P[:, 1] > 6.3) & (P[:, 2] > 6.4) & (P[:, 2] < 12.5)
	shell = lambda P: np.hypot(P[:, 0] - 3.0, P[:, 2] - 11.1)
	dish = lambda P: (shell(P) < 1.35) & (P[:, 1] > 5.5)
	low = lambda P: sm(-P[:, 2], -4.5, -2.0)
	lie = lambda P, N: np.stack([.12 * P[:, 0], -.75 + .5 * low(P), -.55 - .6 * low(P)], 1)
	plume(r, lambda P: 1. * ~inbox(P) * ~dish(P) * (P[:, 2] > 1.1), lie, lambda P: 1.7 - .7 * low(P), lambda P: .36 - .1 * low(P), 620, lambda P: .46 - .12 * low(P), .03, hug=.5, rows=3)
	plume(r, lambda P: 1. * dish(P), lambda P, N: np.stack([P[:, 0] - 2.3, .55 + 0 * P[:, 0], P[:, 2] - 10.8], 1), 1.15, .24, 60, .24, .1, rows=3, stand=.5)
	with head_of(r):
		def face(P):
			eye = np.linalg.norm(P - (1.45, 8.0, 9.85), axis=1) > .44
			nose = (P[:, 1] > 8.4) & (P[:, 2] > 7.5) & (P[:, 0] < np.interp(P[:, 2], (7.5, 7.95, 8.4, 9.0, 9.55, 9.84, 9.86), (.42, .58, .6, .48, .3, .05, -1)))
			lips = (P[:, 1] > 7.8) & (np.abs(P[:, 2] - 7.72) < .06)
			return 1. * inbox(P) * eye * ~nose * ~lips
		near = lambda P: sm(np.hypot(P[:, 1] - 8.7, (P[:, 2] - 7.75) * 1.1), .25, 1.5)      # shorter and finer towards the mouth, until it is only down
		plume(r, face, lambda P, N: P - (0, 9.9, 8.7), lambda P: (.24 + .31 * near(P)) + .6 * sm(-P[:, 1], -8.2, -6.6), lambda P: .09 + .11 * near(P), 900, lambda P: .1 + .11 * near(P), .02, hug=.4, rows=3)
	mirrored(r, n0)
	r.light = 2.5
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
		r.loft([(0, 7.5, 5.5, .84, .78), (0, 8.1, 5.76, .96, .76), (0, 8.6, 5.86, .93, .7), (0, 9.1, 5.88, .78, .66), (0, 9.5, 5.84, .59, .56), (0, 9.78, 5.76, .45, .42)], .2, sq=2.5)
		r.loft([(0, 7.5, 4.75, .86, .86), (0, 8.3, 4.76, .9, .72), (0, 9.0, 4.84, .8, .56), (0, 9.5, 5.0, .6, .44), (0, 9.76, 5.08, .46, .34)], .12, sq=2.3)
		r.lump((.72, 7.95, 5.1), (.34, .62, .5), (20, 0, 0), .25, True)     # jaw muscle
		r.lump((.48, 9.3, 5.56), (.2, .5, .14), (-4, 0, 24), .2, True)     # cheek plate over the mouth
		r.lump((0, 10.04, 5.5), (.24, .12, .2), (0, 0, 0), .12)                 # the beak's front, hanging over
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
		r.mouth([(8.05, 5.19), (8.4, 5.27), (8.9, 5.3), (9.35, 5.36), (9.7, 5.36), (10.05, 5.3)], gape=20, up=.11, down=.13, inset=.16)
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
	def p(x, y):      # the side photo, the head turned down to where it is carried
		a, b = (x - 609) / 88, (257 - y) / 88
		return 6.7 + .951 * a + .309 * b, 3.5 - .309 * a + .951 * b
	with r.fine((-2.1, 4.3, .95), (2.1, 9.8, 7.9), .037):
		r.profile([p(*a) for a in ((500, 108), (560, 110), (600, 125), (650, 150), (700, 190), (745, 240), (790, 272), (830, 295), (862, 305), (873, 318), (868, 335), (845, 352), (820, 356), (780, 350), (720, 345), (660, 345), (600, 332),
			(540, 310), (490, 260), (465, 190), (470, 135))],
			[(*p(x, y), w) for x, y, w in ((609, 257, 1.04), (540, 200, 1.1), (520, 140, .85), (600, 160, .88), (560, 280, .95), (680, 240, .8), (650, 310, .82), (740, 290, .54), (800, 320, .41), (850, 325, .36), (700, 200, .55), (600, 310, .9))], k=.2, round_=.9, most=.8)
		r.lump((0, *p(864, 322)), (.35, .16, .27), (-22, 0, 0), .08)
		r.lump((.15, *p(874, 322)), (.07, .1, .09), k=.03, mirror=True, dig=True)
		r.groove([p(735, 327), p(780, 337), p(825, 345), p(870, 350)], .04, side=True, k=.06)
		line = lambda y: 4.46 - .74 * (y - 5.8)
		def helmet(P):
			x, y, z = P.T
			d = r.c.d.reshape(-1) - .06
			return np.maximum(np.maximum(d, line(y) - z), np.maximum(y - 8.55, 5.15 - y + .2 * np.abs(x)))
		r.field(helmet, .04)
		r.plates(lambda P: sm(P[:, 2] - line(P[:, 1]), .02, .1) * (1 - sm(P[:, 1], 8.35, 8.55)) * sm(P[:, 1], 5.2, 5.4), lambda P: .3 - .09 * sm(P[:, 1], 6.8, 8.2), .09, .022, puff=.02)
		r.lids((1.04, *p(609, 257)), .17, (.93, .34, .08), tilt=-8, open=.7)
		r.dent(lambda P: -.045 * (1 - np.abs(np.sin(P[:, 1] * 7 - P[:, 2] * 2 + np.sin(P[:, 2] * 3)))) ** 4 * (1 - sm(P[:, 1] + .3 * (P[:, 2] - 3), 5.9, 6.3)) * (1 - sm(P[:, 2] - line(P[:, 1]), -.1, .05)))
		r.mouth([p(735, 327), p(780, 337), p(825, 345), p(900, 352)], gape=14, up=.07, down=.07, inset=.09, tip=.72)
		# ears: tall, close together, like rolled leaves
		leaf(r, (.55, 5.5, 4.95), (1.15, 5.05, 6.85), (.26, .42, .54, .58, .54, .4, .1), .12, 62, .45, bend=.06, k=.12)
	# legs: short, scaly, with long digging claws
	r.loft([(1.5, 3.0, 3.0, 0.85, 0.9), (1.75, 2.8, 1.9, 0.68, 0.72), (1.75, 3.1, 1.0, 0.5, 0.52), (1.75, 3.45, 0.42, 0.55, 0.62)], 0.3, True)
	r.loft([(1.6, -4, 3.1, 1, 1.3), (1.85, -3.85, 2.1, .8, .95), (1.85, -4.65, 1.15, .52, .6), (1.85, -4.35, .42, .56, .75)], 0.3, True)
	for y, L, n in ((3.95, 0.95, 4), (-3.7, 0.6, 5)):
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
		base = np.where(y > 0, 1.9 + 0.5 * np.exp(-((y - 0.2) / 1.1) ** 2), 2.1 + 0.3 * np.exp(-(y / 1.1) ** 2)) + (.65 + .5 * np.exp(-(x / .85) ** 4)) * sm(-y, 3.4, 5.9) + 1.5 * sm(y, 3.8, 5.0)      # behind, the rim comes down to the root of the tail
		e = (np.abs(x / 3.3) ** 2.15 + np.abs((y + .05) / np.where(y > -.05, 5.25, 6.75)) ** np.where(y > -.05, 2.2, 2.1) + np.abs(np.maximum(z - 2.4, 0) / 5.0) ** 2.15) ** (1 / 2.17)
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
		d = d - np.where(mid | (y > 4.7) | (y < -6.1), 0, 0.045 * (1 - sm(b, 0.25, 0.5)))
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
	r.strand([(.95, 10.8, 6.0), (1.5, 11.0, 6.12), (1.95, 11.12, 6.5), (2.14, 11.14, 7.1), (2.08, 11.1, 7.7), (1.84, 11.04, 8.2)], [.27, .27, .25, .2, .13, .03], "horn", 9, n=12, mirror=True)
	r.strand([(1.0, 10.45, 5.75), (1.55, 10.65, 5.85), (1.75, 10.75, 6.5)], [.2, .17, .03], "horn_j", 8, n=7, mirror=True)
	# ears: upright leaves, out to the side
	r.loft([(1.05, 7.0, 10.5, .4, .4), (1.6, 6.85, 11.05, .22, .6), (2.0, 6.8, 11.55, .16, .5), (2.25, 6.8, 11.95, .08, .14)], .25, True)
	r.loft([(1.4, 7.15, 10.9, .12, .26), (1.7, 7.03, 11.25, .12, .34), (2.0, 6.95, 11.6, .08, .2)], .1, True, dig=True)
	# legs
	r.loft([(1.15, 3.1, 7.4, 1.0, 1.75), (1.35, 3.2, 5.3, .85, 1.25), (1.3, 3.3, 3.9, .54, .7), (1.25, 3.4, 2.75, .41, .45), (1.25, 3.3, 2.3, .35, .39), (1.25, 3.2, 1.4, .25, .28), (1.25, 3.3, .8, .31, .34), (1.25, 3.5, .45, .33, .4)], .45, True)
	r.loft([(1.1, -4.65, 7.2, 1.03, 1.8), (1.35, -5.2, 5.4, .98, 1.62), (1.3, -5.8, 4.1, .55, .9), (1.25, -6.4, 3.1, .33, .46), (1.25, -6.5, 2.65, .31, .4), (1.25, -6.2, 1.6, .23, .26), (1.25, -5.95, .8, .29, .32), (1.25, -5.62, .45, .33, .4)], 0.5, True)
	hooves(r, 1.25, 3.6, .22, .52, .55, .21)
	hooves(r, 1.25, -5.5, .22, .52, .55, .21)
	for y in (2.95, -6.3):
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
	r.loft([(0, -6.9, 4.7, 1.7, 1.8), (0, -5.0, 5.9, 2.35, 2.9), (0, -2.2, 6.8, 2.35, 2.9), (0, .8, 6.8, 2.0, 2.45), (0, 3.2, 6.9, 1.75, 2.1), (0, 4.4, 7.5, 1.55, 1.8)], .5)
	r.loft([(0, 3.6, 7.5, 1.55, 1.8), (0, 4.9, 8.8, 1.3, 1.4), (0, 5.6, 9.6, 1.3, 1.35)], .6)
	# head: round and wide at the cheeks, then a short pointed muzzle
	r.lump((0, 6.1, 10.85), (1.62, 1.85, 1.35), k=.4)            # round on top, widest at the ears
	r.lump((.68, 6.5, 10.42), (.78, 1.15, .74), k=.55, mirror=True)      # flat cheeks that run in to the muzzle
	r.loft([(0, 5.5, 10.1, 1.2, 1.2), (0, 6.8, 10.25, 1.0, 1.05), (0, 7.75, 10.12, .66, .76), (0, 8.4, 9.9, .5, .5), (0, 8.8, 9.8, .4, .36)], .4)
	with r.on("nose"):
		r.lump((0, 9.02, 9.93), (.31, .24, .24), k=.08)
		r.lump((.12, 9.2, 9.95), (.06, .1, .07), k=.04, mirror=True, dig=True)
	r.groove([(-.6, 9.72), (-.3, 9.5), (0, 9.52), (.3, 9.5), (.6, 9.72)], .035)
	r.groove([(0, 9.8), (0, 9.52)], .03)
	with r.on("ear"):
		r.lump((1.66, 5.75, 10.75), (.3, .55, .7), (0, 0, 12), .15, True)   # small low ears on the sides of the head
		r.lump((1.95, 5.97, 10.7), (.15, .3, .45), k=.1, mirror=True, dig=True)
	# legs
	r.loft([(1.2, 3.1, 6.6, .9, 1.3), (1.4, 3.0, 5.0, .7, .9), (1.4, 2.9, 3.4, .52, .6), (1.35, 3.3, 1.5, .4, .44), (1.35, 3.7, .6, .48, .55)], .45, True)
	r.loft([(1.3, -5.5, 5.2, 1.2, 2.2), (1.8, -5.5, 3.7, 1.05, 2.3), (1.85, -5.9, 2.3, .8, 1.75), (1.85, -6.75, 1.2, .48, .75), (1.85, -6.3, .55, .48, .6), (1.85, -5.1, .45, .5, .42)], .75, True)
	toes(r, 1.35, 4.25, .36, 4, .36, (.17, .45, .3), k=.07, fan=10)
	claws(r, 1.35, 4.6, .4, 4, .4, .85, .12, drop=.42)
	toes(r, 1.85, -4.5, .34, 4, .36, (.17, .42, .28), k=.07, fan=10)
	claws(r, 1.85, -4.18, .36, 4, .4, .5, .1, drop=.5)
	# tail: thick at the root, tapering to a point
	r.loft([(0, -7.6, 5.0, .95, .95), (0, -9.2, 3.6, .68, .68), (0, -11.6, 2.1, .46, .46), (0, -14.0, 1.3, .36, .36), (0, -16.4, 1.1, .12, .12)], .5)
	r.coat(lambda P, N: 1. * (P[:, 1] < -8) * (P[:, 1] > -16), lambda P, N: np.stack([0 * P[:, 0], -1 + 0 * P[:, 0], -.35 + 0 * P[:, 0]], 1), .9, .16, 150, lift=.06, gap=.34)
	with r.fine((-2.4, 5.9, 8.7), (2.4, 9.6, 12.8), .042):
		r.loft([(.2, 7.7, 11.35, .16, .15), (.65, 7.66, 11.46, .22, .18), (1.1, 7.25, 11.45, .2, .16), (1.4, 6.8, 11.25, .12, .1)], .3, True)   # the ridge over the eyes
		r.lids((.82, 7.55, 10.88), .34, (.55, .83, .05), tilt=5, open=.84, heavy=.9, socket=.6, back=.5)
		r.mouth([(7.85, 9.74), (8.2, 9.62), (8.6, 9.54), (9.1, 9.52)], gape=24, up=.1, down=.1, inset=.1, teeth=[(.55, .6, .11, .035, False), (.58, .5, .09, .035, True)], tip=.58)
	# fur all over, lying back from the nose
	n0 = len(r.cards)
	back = lambda P, N: np.stack([.12 * P[:, 0], -1 + 0 * P[:, 0], -.5 + 0 * P[:, 0]], 1)
	plume(r, lambda P: 1. * (P[:, 2] > 2.9) * ((P[:, 1] < 5.9) | (P[:, 2] < 8.75)) * (P[:, 1] > -8.2) * (P[:, 2] < 12), back, 1.45, .27, 640, .36, .04, hug=.5, rows=3)
	plume(r, lambda P: 1. * (P[:, 2] > .75) * (P[:, 2] <= 2.9) * (P[:, 1] > -8.2), lambda P, N: np.stack([0 * P[:, 0], -.3 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), .7, .18, 220, .21, .03, hug=.5, rows=3)
	with head_of(r):
		def face(P):
			eye, tip = np.linalg.norm(P - (.82, 7.55, 10.88), axis=1), np.linalg.norm(P - (0, 9.05, 9.95), axis=1)
			ear = (np.hypot(P[:, 1] - 5.6, P[:, 2] - 10.75) < .75) & (P[:, 0] > 1.2)
			lips = (P[:, 1] > 7.7) & (np.abs(P[:, 2] - 9.62) < .12)
			return 1. * (P[:, 1] > 5.9) * (eye > .5) * (np.linalg.norm(P - (.55, 7.85, 10.75), axis=1) > .4) * (tip > .17) * ~lips * ~ear
		cheek = lambda P: sm(P[:, 0], .5, .95) * sm(-P[:, 1], -7.7, -6.9) * sm(-P[:, 2], -11.1, -10.6)
		plume(r, face, lambda P, N: P - (0, 9.9, 10.1) + cheek(P)[:, None] * (1.8, 0, -1.2), lambda P: .4 + .7 * cheek(P), lambda P: .16 + .04 * cheek(P), 520, .155, .07, rows=3, stand=lambda P: .6 * cheek(P))
	mirrored(r, n0)
	r.light = 2.5
	r.most = dict(head=4600)
	return r, 9.7, 1.3, 7000, (0, 6.9, 10.3), 6.5


def giraffe():
	r = Rough((-2.6, -7.2, -0.2), (2.6, 9, 24.6), 0.075)
	# short body, shoulders much higher than the hips, back slopes straight down
	at = lambda x, y: (1.85 + (x - 860) / 92, (2645 - y) / 100)      # points read off the photo from the side; neck and back leg are the lines Alex drew
	nape = [(520, 1400), (590, 1375), (640, 1340), (690, 1280), (725, 1225), (780, 1180), (840, 1130), (885, 1060), (905, 990), (925, 900), (950, 800), (985, 690), (1020, 600), (1050, 545), (1085, 500)]
	r.profile([at(*a) for a in [(255, 1650), (250, 1560), (262, 1500), (300, 1455), (345, 1425), (375, 1411), (450, 1408)] + nape + [(1135, 530), (1120, 600), (1098, 660), (1076, 740), (1060, 830), (1045, 930), (1035, 1020), (1028, 1100), (1018, 1180), (1000, 1260), (976, 1330), (957, 1410),
		(953, 1460), (970, 1520), (993, 1580), (998, 1620), (985, 1680), (960, 1730), (930, 1790), (880, 1832), (800, 1855), (700, 1875), (620, 1885), (550, 1876), (500, 1860), (440, 1830), (380, 1795), (300, 1735)]],
		[(*at(x, y), w) for x, y, w in ((290, 1560, 1.0), (400, 1500, 1.25), (420, 1650, 1.45), (600, 1550, 1.5), (600, 1750, 1.4), (760, 1550, 1.55), (760, 1750, 1.3), (900, 1600, 1.15), (700, 1400, 1.05), (850, 1350, .95), (800, 1250, .7), (900, 1200, .74), (960, 1100, .62), (970, 950, .54), (1000, 800, .48), (1040, 680, .45), (1080, 580, .44))], k=.3, round_=.9, most=1.5)
	r.lump((.74, 2.5, 10.2), (.6, .6, .95), k=.5, mirror=True)   # point of the shoulder
	r.lump((1.05, 1.5, 11.0), (.5, .95, 1.8), (14, 0, 0), .6, True)   # shoulder blade, running down into the leg
	p = lambda x, y: (5.8 + (x - 500) / 140, 20.97 - (y - 303) / 140)
	# head, measured on the photo from the side: deep behind the eye, one long slope to soft hanging lips
	with r.fine((-1.95, 3.0, 18.7), (1.95, 8.4, 23.4), .028):
		r.profile([p(*a) for a in ((300, 190), (380, 172), (440, 165), (468, 156), (505, 172), (530, 192), (545, 235), (575, 282), (605, 305), (640, 338), (680, 395), (715, 425), (745, 460), (764, 495), (765, 520), (752, 536), (725, 546),
			(690, 553), (655, 547), (630, 525), (600, 515), (540, 512), (440, 505), (380, 485), (330, 465), (290, 440), (265, 390), (250, 320), (255, 240), (275, 200))],
			[(*p(x, y), w) for x, y, w in ((400, 250, .6), (330, 330, .55), (500, 260, .55), (500, 303, .6), (450, 400, .5), (560, 330, .44), (540, 440, .41), (630, 400, .34), (620, 490, .32), (700, 450, .33), (720, 500, .38), (750, 510, .34), (680, 540, .3),
			(480, 190, .28), (420, 190, .42), (300, 250, .5), (350, 450, .42))], k=.12, round_=.8, most=.42)
		r.loft([(.5, *p(545, 330), .07, .08), (.42, *p(600, 375), .07, .08), (.31, *p(665, 415), .04, .05)], .18, True)   # the bone from the eye to the nose
		r.loft([(.38, *p(545, 262), .06, .05), (.55, *p(512, 250), .09, .08), (.61, *p(465, 258), .09, .08), (.56, *p(432, 278), .05, .05)], .16, True)   # the lid of bone over the eye
		for q, a in (((.15, *p(748, 462)), .045), ((.2, *p(738, 448)), .06), ((.24, *p(727, 432)), .04)):   # nostrils: long slits, closing upwards
			r.ball(r.snap(q, 12)[0], a, .05, dig=True)
		r.loft([(.24, *p(402, 200), .27, .32), (.3, *p(388, 140), .2, .25), (.35, *p(370, 90), .17, .21), (.38, *p(354, 55), .2, .23)], .16, True)     # the horns lean back
		r.loft([(.45, 4.63, 21.12, .14, .16), (.9, 4.5, 21.3, .14, .34), (1.3, 4.43, 21.42, .1, .32), (1.72, 4.37, 21.52, .03, .06)], .1, True)
		r.loft([(.75, 4.74, 21.24, .07, .14), (1.05, 4.65, 21.34, .08, .22), (1.4, 4.55, 21.44, .05, .13)], .05, True, dig=True)
		r.lids((.62, *p(500, 303)), .155, (.86, .5, -.06), tilt=-10, open=.66, heavy=1.3, bags=1)
		r.mouth([p(655, 490), p(690, 507), p(725, 523), p(800, 540)], gape=18, up=.06, down=.06, inset=.07, teeth=[(.66, .2, .05, .03, True), (.64, .55, .05, .03, True)], tip=.56)
	# legs, measured on the photos: broad where they leave the shoulder and the haunch, straight and sturdy below
	r.loft([(1.0, 1.6, 10.2, .64, 1.3), (1.06, 1.85, 8.6, .6, .8), (1.0, 1.85, 7.2, .48, .58), (.92, 1.8, 5.8, .38, .44), (.86, 1.78, 5.0, .35, .41), (.84, 1.8, 4.5, .36, .41), (.82, 1.8, 3.7, .27, .31), (.8, 1.83, 2.2, .24, .28), (.8, 1.85, 1.1, .25, .28), (.8, 1.9, .75, .31, .33), (.8, 2.02, .42, .3, .34)], .35, True)
	r.loft([(.92, -2.75, 10.7, .84, 1.8), (1.1, -2.85, 9.2, .8, 1.6), (1.06, -3.1, 8.1, .66, 1.18), (.98, -3.68, 6.7, .44, .68), (.9, -4.1, 5.6, .32, .46), (.88, -4.22, 5.05, .31, .41), (.86, -4.25, 4.4, .25, .3), (.84, -4.27, 3.4, .21, .24), (.84, -4.22, 2.0, .2, .23), (.84, -4.17, 1.1, .24, .27), (.84, -4.1, .75, .29, .31), (.84, -3.98, .42, .3, .34)], .4, True)
	hooves(r, .8, 2.1, .2, .48, .44, .18)
	hooves(r, .84, -3.92, .2, .48, .44, .18)
	r.loft([(0, -4.6, 11.4, .17, .19), (0, -5.0, 10.3, .11, .11), (0, -5.05, 8.6, .08, .08), (0, -5.0, 7.7, .07, .07)], .2)
	for i in range(12):
		a = math.tau * i / 12
		r.strand([(0, -5.0, 8.0), (.15 * math.cos(a), -5.02 + .15 * math.sin(a), 7.0), (.07 * math.cos(a), -5.0 + .07 * math.sin(a), 5.6 + .1 * (i % 4))], [.06, .09, .015], "hair", 4, .6, n=4)
	# short brush of a mane, all the way down the nape
	M = np.array([at(*a) for a in nape[4:]])
	M = curve(np.c_[0 * M[:, 0], M], 190)
	D = np.gradient(M, axis=0)
	D /= np.linalg.norm(D, axis=1, keepdims=True)
	for i, (m, d) in enumerate(zip(M, D)):
		o = np.array((0, -d[2], d[1]))      # straight out of the nape
		L = (.42 + .1 * r.rng.random()) * min(1, .5 + i / 40)
		x = .06 * (i % 3 - 1)
		r.card([m - o * .15 + (x, 0, 0), m + o * L * .5 + (x * 1.5, 0, 0), m + o * L - d * .08 + (x * 2, 0, 0)], .36, (1 if i % 2 else -1, -.1, .5))
	# the tufts on the horns
	top, low = np.array((.38, *p(354, 55))), np.array((.35, *p(370, 90)))
	u = (top - low) / np.linalg.norm(top - low)
	a_ = np.cross(u, (1, 0, 0))
	a_ /= np.linalg.norm(a_)
	b_ = np.cross(u, a_)
	for ring, (rad, lo, hi, n) in enumerate(((.2, -.16, .3, 13), (.16, .02, .42, 11), (.06, .12, .5, 7))):
		for i in range(n):
			t = math.tau * (i + .5 * ring) / n
			o = a_ * math.cos(t) + b_ * math.sin(t)
			r.card([top + o * rad + u * lo, top + o * (rad + .05) + u * (lo + hi) / 2, top + o * rad * .8 + u * hi], .17, o + u * .3, mirror=True)
	r.most = dict(head=6000)
	return r, 22.7, 15.5, 7500, (0, 5.8, 20.72), 4.7


NOSE = [(0, 0), (.2, .05), (.45, .09), (.47, -.04), (.6, .0), (.7, -.02), (.7, -.16), (.58, -.26), (.36, -.29), (.2, -.33), (.12, -.47), (0, -.54)]      # a cat's nose, drawn by Alex on the front photo of the lion


def nose_pad(r, z0, sx, sz, y0, slit=1.0, line=NOSE, hole=((.22, -.19), (.31, -.125), (.42, -.09), (.56, -.1), (.66, -.08)), wide=(.05, .1, .095, .075, .04), seam=.22):
	"""A nose set into the face: the outline seen from the front lies flush on the skin, with a comma shaped slit curling out of each
	nostril. z0: height of the middle of its top edge. Gives back what part of the skin it covers, to keep the fur off."""
	from scipy.spatial import cKDTree
	from skimage.measure import points_in_poly
	L = np.array(line, float) * (sx, sz) + (0, z0)
	D = curve(np.c_[L, 0 * L[:, 0]], 400)[:, :2]
	tree, full = cKDTree(D), np.vstack([D, D[::-1] * (-1, 1)])
	def flat(P):
		q = np.stack([np.abs(P[:, 0]), P[:, 2]], 1)
		return tree.query(q)[0] * np.where(points_in_poly(q, full), -1, 1)
	w = .8 * sx
	path = curve(np.array([(a * sx, z0 + b * sz, 0) for a, b in hole]), 24)
	hit = [r.ray((a, 20, b), (0, -1, 0), 20) for a, b, _ in path]
	hit = np.array([h for h in hit if h is not None])
	mid = np.array([h for h in (r.ray((0, 20, b), (0, -1, 0), 20) for b in np.linspace(z0 - seam * sz, z0 - .54 * sz, 8)) if h is not None]) + (0, .04, 0)
	rad = slit * np.interp(np.linspace(0, 1, len(hit)), (0, .25, .5, .75, 1), wide) * sz
	with r.on("nose", ((-w - .1, y0, z0 - .8 * sz), (w + .1, y0 + 2.4, z0 + .35), .03)) as main:
		c = r.c
		ax = [c.lo[i] + c.step * np.arange(c.n[i]) for i in range(3)]
		P = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
		skin = map_coordinates(main.d, ((P - main.lo) / main.step).T, order=1, mode="nearest")
		f = flat(P)
		lift = .06 * np.clip(-f / .12, 0, 1) ** .6      # rounded down to the skin at its edge
		c.d = np.maximum(np.maximum(skin - lift - .012, f), -(skin + .28)).reshape(c.d.shape).astype(np.float32)
		for q in (1, -1):
			c.tube(hit * (q, 1, 1), rad, .025, dig=True, n=60)
		c.tube(mid, np.full(len(mid), .022), .02, dig=True, n=30)
	for q in (1, -1):
		r.c.tube(hit * (q, 1, 1), rad + .015, .03, dig=True, n=60)
	return lambda P: flat(P) < .03


def face_lines(r, ez, y0, steps=(), brow=None):
	"""The planes of a face as seen from the front, raised along lines drawn on the front photo. ez: height of the eyes; only what lies
	ahead of y0. steps: (heights under the eye from top to bottom, half widths there, how far it stands out), one terrace on the other.
	brow: inner edge, outer edge, bottom, top, how soft the top is, how far it stands out: the plate over each eye."""
	def out(P):
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2] - ez
		d = 0 * x
		for zs, ws, h in steps:
			w = np.interp(z, zs[::-1], ws[::-1])
			a = np.sqrt((x - w) ** 2 + 1e-9)
			d += h * (1 - sm(x - w, -.05, .07)) * (1 - sm(z, zs[0] - .1, zs[0] + .15)) * sm(z, zs[-1] - .06, zs[-1] + .04)
			d -= .35 * h * np.exp(-((x - w - .1) / .07) ** 2) * (1 - sm(z, zs[0] - .1, zs[0] + .1)) * sm(z, zs[-1] - .06, zs[-1] + .1)      # the crease along its foot
		if brow:
			i, o, b, t, s, h = brow
			d += h * sm(x, i - .12, i + .06) * (1 - sm(x, o - .05, o + .09)) * sm(z, b - .08, b + .08) * (1 - sm(z, t - s, t))
		return d * sm(y, y0, y0 + .25) * (.2 + .8 * sm(x, .05, .4))      # the line of the face from the side stays
	r.dent(out)


def eye_ridge(r, at, out, wide, high, ends, rad, k):
	"""The ridge of bone and skin that wraps an eye: an arc laid on the skin round `at`, from the inner corner over the top and round the
	outer edge. wide, high: how far from the middle; ends: degrees, 180 is towards the nose, 90 up; rad: thickness at the ends and in the middle."""
	e, f = np.array(at, float), np.array((out[1], -out[0], 0)) / math.hypot(*out)
	P = np.array([e + f * wide * math.cos(a) + np.array((0, 0, high * math.sin(a))) for a in np.radians(np.linspace(*ends, 17))])
	P = r.snap(P, 12)
	R = np.array([rad[0] + (rad[1] - rad[0]) * math.sin(math.pi * t) for t in np.linspace(.04, .96, 17)])
	for sx in (1, -1):
		r.c.tube(P * (sx, 1, 1), R, k)


def lion_head(edge, cheek):
	"""The head of "King Lion Regal Stance" by iRahulRajput (CC BY 4.0, https://sketchfab.com/3d-models/king-lion-regal-stance-84b6cd9c03a9414cbfd46d59b1a23be8),
	which Alex chose to copy: its right half as distances to the skin (lion_head.npz), turned straight and mirrored. Its carved mane lies a little
	deeper here, for the strips of hair to grow from."""
	from scipy.ndimage import map_coordinates
	D = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lion_head.npz"))
	d, lo, st = D["d"].astype(np.float32) / 40000, D["lo"], float(D["st"])
	def field(P):
		q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		out = map_coordinates(d, ((q - lo) / st).T, order=1, mode="nearest")
		mane = np.maximum(sm(q[:, 0] - edge(P), .15, .55) * (P[:, 2] > 8.2), sm(cheek(P) - P[:, 1], .15, .5))
		ear = np.hypot(q[:, 0] - 2.2, P[:, 2] - 12.9)
		out = out + .25 * mane * sm(ear, .8, 1.0)
		for far in (q[:, 0] - 3.35, P[:, 2] - 14.6, 7.3 - P[:, 2], 5.25 - P[:, 1]):      # from there on it is our own mane
			k = np.maximum(.4 - np.abs(out - far), 0) / .4
			out = np.maximum(out, far) + k * k * .1
		return out
	return field


def lion():
	r = Rough((-4.6, -17.2, -3.3), (4.6, 11.5, 16), 0.11)
	r.rise = 2.97      # the floor lies this much under 0: the head keeps the heights it was traced at, and the body under it is as tall as on the photo
	r.short = 4.6      # a coat too short and fine for locks; below this height it lies down the legs
	q = lambda x, y: (8.22 + (x - 557) / 21, 11.42 - (y - 463) / 21)      # points read off the photo of the whole lion from the side
	r.profile([q(*a) for a in ((104, 600), (99, 565), (106, 530), (128, 507), (160, 497), (220, 495), (300, 499), (350, 499), (400, 490), (440, 478), (480, 475), (505, 500), (508, 560), (497, 605), (470, 632), (440, 640), (400, 642), (350, 648), (300, 651), (268, 640), (232, 620), (200, 612), (160, 616), (125, 618))],
		[(*q(x, y), w) for x, y, w in ((110, 560, 1.25), (150, 540, 1.75), (160, 590, 1.75), (220, 560, 1.85), (230, 600, 1.45), (300, 570, 2.1), (300, 630, 1.6), (380, 570, 2.1), (380, 625, 1.65), (440, 560, 1.95), (440, 620, 1.5), (490, 540, 1.6), (220, 505, 1.1), (350, 510, 1.1), (440, 495, 1.15))], k=.4, round_=.9, most=2)
	# legs
	r.lump((1.35, 1.9, 7.2), (.8, 1.5, 2.3), (16, 0, 0), .6, True)      # shoulder
	r.loft([(1.4, 2.5, 6.4, .95, 1.6), (1.55, 2.6, 4.9, .92, 1.22), (1.52, 3.1, 2.6, .8, 1.02), (1.48, 3.65, .2, .66, .74), (1.45, 3.9, -1.5, .6, .62), (1.45, 4.05, -2.1, .66, .72), (1.45, 4.35, -2.45, .78, .95)], .5, True)
	r.loft([(1.25, -10.6, 7.3, 1.1, 2.3), (1.6, -10.9, 5.0, 1.12, 2.1), (1.6, -11.4, 3.4, .92, 1.45), (1.55, -11.8, 1.9, .72, 1.08), (1.5, -12.5, .55, .54, .82), (1.48, -12.7, -.7, .5, .66), (1.47, -12.45, -2.0, .58, .66), (1.46, -12.0, -2.45, .74, .95)], .7, True)
	for y in (5.15, -11.25):
		toes(r, 1.45, y, -2.55, 4, .5, (.25, .48, .4), k=.08, fan=10)
	r.loft([(0, -12.6, 8.9, .46, .46), (0, -13.5, 7.8, .33, .33), (0, -14.1, 5.6, .27, .27), (0, -14.4, 3.2, .23, .23), (0, -14.7, .9, .2, .2), (0, -15.0, .0, .17, .17)], .4)
	for i in range(26):
		a = math.tau * i / 26
		o = np.array((math.cos(a), .6 * math.sin(a), .5 * math.sin(a)))
		r.card([np.array((0, -14.75, .75)) + o * .1, np.array((0, -15.25, -.6)) + o * .36, np.array((0, -15.7, -1.75 - .1 * (i % 4))) + o * .16], .5, o)
	p = lambda x, y: (10.2 - (x - 118) / 103, 10.15 - (y - 600) / 103)      # points read off the side photo; the lines are the ones Alex drew on it
	def bulk(P):      # the body of the mane, under the hair
		e = lambda c, s: (np.sqrt((((P - c) / s) ** 2).sum(1)) - 1) * min(s)
		d = e(np.array((0, 5.0, 9.6)), np.array((3.15, 2.3, 3.5)))      # as wide as on photo 1: three and a half times the distance between the eyes
		for c, q in (((0, 6.35, 12.55), (1.6, 1.75, 1.6)), ((0, 5.0, 12.0), (1.75, 1.8, 1.9)), ((0, 5.1, 11.2), (2.95, 1.6, 1.9)), ((0, 3.3, 10.0), (2.35, 3.0, 2.5)), ((0, 1.0, 9.3), (1.3, 2.6, 1.5)), ((0, 4.9, 4.9), (2.1, 1.65, 2.3)), ((0, 5.65, 8.5), (2.75, 1.8, 2.1)), ((0, 5.95, 7.7), (2.3, 1.75, 1.9)), ((0, 4.7, 12.85), (2.6, 2.2, 1.65)), ((0, 3.5, 11.7), (2.5, 2.3, 1.9)), ((0, 5.6, 6.6), (2.5, 2.0, 2.3))):
			d = np.minimum(d, e(np.array(c), np.array(q)))
		return d
	r.field(bulk, .6)
	cheek = lambda P: np.interp(P[:, 2], (8.0, 8.6, 9.0, 12.0, 12.6, 12.9), (8.3, 8.0, 7.75, 7.75, 7.95, 8.3))      # where the face ends and the mane begins
	edge = lambda P: np.interp(P[:, 2], (8.2, 8.6, 9.03, 9.44, 10.24, 11.04, 11.85, 12.45, 12.79, 12.9, 13.0), (.72, .92, 1.1, 1.18, 1.5, 1.64, 1.58, 1.27, .8, .3, -1))      # the round edge of the face from the front
	skull = lion_head(edge, cheek)
	r.field(lambda P: np.maximum(skull(P), P[:, 1] - 6.4), .06)      # the back of the head, to meet the finer front
	with r.fine((-3.9, 5.6, 6.9), (3.9, 10.9, 15.3), .038):
		r.field(bulk, .6)
		r.field(skull, .06)
		r.lids((.86, 8.33, 11.42), .36, (.42, .9, .04), tilt=8, open=.5, heavy=.7, socket=0, fold=False, back=.7)
		front = lambda x, z, out: r.snap(np.array((x, 8.5, z)))[0] + np.array((.3, .95, 0)) * out
		r.loft([(*front(x, z, o), w, .12) for x, z, o, w in ((.4, 11.58, -.05, .1), (.58, 11.7, .0, .13), (.85, 11.78, .03, .14), (1.12, 11.74, .01, .13), (1.34, 11.6, -.06, .1))], .12, True)      # the brow hangs over the eye
		r.groove([(.56, 11.33), (.5, 11.15), (.48, 10.9), (.5, 10.62)], .075, k=.06, out=.35, mirror=True)      # the corner of the eye runs down beside the nose
		r.lump((0, 8.0, 7.95), (.55, .6, .32), k=.2)      # under the chin
		r.groove([(0, 11.75), (0, 12.3), (0, 12.95)], .05, k=.1, out=.9)      # the crease up the forehead
		r.lump((.7, 7.95, 8.45), (.24, .42, .24), k=.2, mirror=True)      # the corner of the mouth, under the lip
		r.mouth([(7.5, 8.68), (8.2, 8.7), (9.6, 8.72)], gape=24, up=.75, down=.42, inset=.2, start=.16, flat=True, wide=.9, bow=((0, .44), (.1, .38), (.2, .33), (.36, .24), (.5, .16), (.62, .11), (.8, 0), (1.2, 0)), teeth=[(.66, .42, 1.0, .12, False), (.61, .36, .82, .1, True), (.695, .27, .44, .075, False), (.71, .165, .42, .07, False), (.715, .055, .42, .07, False), (.655, .2, .5, .06, True), (.66, .12, .5, .055, True), (.66, .04, .5, .055, True)], tip=.6, tongue=.36)
		nose_pad(r, 9.95, 1.0, 1.0, 8.9, line=[(0, 0), (.22, .01), (.4, .0), (.52, -.04), (.62, -.11), (.59, -.21), (.44, -.31), (.28, -.41), (.14, -.51), (0, -.58)],
			hole=[(.55, -.13), (.47, -.16), (.38, -.21), (.3, -.28), (.23, -.35)], wide=(.06, .115, .12, .1, .05), seam=.4)
	# the hair: short at the edge of the face, standing up off the brow, falling out and down beside the jaw to the chest, lying back over the shoulders
	into = lambda P: np.maximum(cheek(P) - P[:, 1], np.where(P[:, 2] > 9.0, np.abs(P[:, 0]) - edge(P), -9))
	top = lambda P: sm(P[:, 2] + .6 * np.clip(1.3 - np.abs(P[:, 0]), 0, 1), 12.0, 12.7)
	low = lambda P: sm(-P[:, 2], -10.2, -8.2)
	inbox = lambda P: (P[:, 1] > 5.75) & (P[:, 2] > 7.05) & (P[:, 2] < 15.1)
	ear = lambda P: (np.hypot(np.abs(P[:, 0]) - 2.25, P[:, 2] - 12.9) > np.where(P[:, 1] > 6.75, .9, .4)) | ((np.abs(P[:, 0]) < 1.8) & (P[:, 1] > 7.6))
	grow = lambda P: (into(P) > .06) * (ear(P) | (P[:, 1] < 5.9))
	near = lambda P: 1 - sm(into(P), .6, 2.6)      # 1 by the face, 0 back on the shoulders
	def flow(P, N=None):
		x = np.clip(P[:, 0], 0, 1.6)
		side = np.stack([.25 + .45 * x, -.35 + 0 * x, -.55 - .2 * low(P)], 1)
		chest = np.stack([.12 * x, .12 + 0 * x, -1 + 0 * x], 1)
		up = np.stack([.3 * x, -.9 + .5 * sm(P[:, 1], 6.8, 8.2), .45 + 0 * x], 1)
		back = np.stack([.1 * x, -1 + 0 * x, -.35 - .5 * low(P)], 1)
		t, l, n = top(P)[:, None], low(P)[:, None], near(P)[:, None]
		f = side * (1 - l) + chest * l
		f = f * n + back * (1 - n)
		return f * (1 - t) + (up * n + back * (1 - n)) * t
	size = lambda P: np.interp(into(P), (0, .35, 1.0), (.75, 1.35, 1.95)) * (1 + .35 * low(P)) * (1 - .45 * sm(P[:, 0], 1.5, 1.9) * sm(P[:, 2], 11.2, 11.8)) * (1 - .2 * top(P)) * (1 - .45 * sm(P[:, 0], 1.3, 1.7) * sm(P[:, 2], 11.6, 12.2))
	stand = lambda P: (.75 - .4 * top(P)) * near(P) * sm(into(P), .1, .8)
	n0 = len(r.cards)
	with head_of(r):
		plume(r, lambda P: grow(P) * inbox(P), flow, size, lambda P: np.interp(into(P), (0, .5), (.13, .24)), 1250, lambda P: np.interp(into(P), (0, .5), (.17, .3)) * (1 - .25 * top(P)), .05, rows=4, hug=.6, stand=stand)
	with head_of(r):      # the hair inside the ear, from its front edge out over the hollow
		for i in range(9):
			t, u = i / 8, i * .618 % 1
			a = np.array((1.78 + .12 * u, 7.9 - .25 * u, 12.4 + .75 * t))
			d = np.array((.5 + .25 * u - .2 * t, -.1, -.1 + .6 * t))
			r.card([a, a + d * .5 + (0, .08, 0), a + d], .2, np.array((.2, 1, 0)))
	back = lambda P: P[:, 1] > np.interp(P[:, 2], (2.9, 6.2, 6.9, 7.5, 8.5, 9.6, 10.6), (4.3, 4.2, 1.7, .9, -.1, -1.1, -1.5)) + .5 * ((P[:, 0] > 1) & (P[:, 2] < 6.3))      # where the mane ends on the shoulders; the leg comes out from under it
	plume(r, lambda P: grow(P) * ~inbox(P) * back(P) * (P[:, 2] > 3.1), flow, lambda P: 2.15 - .6 * sm(-P[:, 2], -5.5, -3.5), .28, 680, .36, .1, rows=3, hug=.7, stand=lambda P: .3 * near(P))
	r.velvet = True      # the face: velvet too short for locks
	with head_of(r):      # the throat, close under the chin
		plume(r, lambda P: 1. * (P[:, 0] < .7) * (P[:, 2] < 7.75) * (P[:, 2] > 6.9) * (P[:, 1] > 6.9) * (P[:, 1] < 7.9), lambda P, N: np.stack([.1 * P[:, 0], .1 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), 1.0, .2, 40, .22, .05, hug=.6, rows=3)
	mirrored(r, n0)
	if os.environ.get('BARE'): r.cards = []
	r.light = 3
	r.most = dict(head=9500, nose=1600)
	return r, 15.9, 5.9, 6200, (0, 7.9, 10.9 + r.rise), 7.5


def elephant():
	r = Rough((-6.6, -6.5, -0.2), (6.6, 10.6, 11.2), 0.09)
	# high shoulders, a dip, then the hip, falling away steeply to the tail; the belly slopes down towards the back
	r.loft([(0, -3.9, 6.9, 1.5, 1.6), (0, -3.0, 6.7, 2.0, 2.5), (0, -1.2, 6.5, 2.35, 2.75), (0, .8, 6.75, 2.3, 2.7), (0, 2.6, 7.15, 1.95, 2.7), (0, 3.7, 7.3, 1.5, 2.3)], .4, egg=.14)
	r.lump((0, 2.7, 9.2), (.95, 1.3, .9), k=.9)
	r.lump((0, -2.4, 8.7), (.95, 1.5, .75), k=.9)
	r.lump((1.1, -2.8, 7.5), (.7, 1.1, .9), k=.8, mirror=True)
	r.loft([(0, 3.2, 7.6, 1.5, 1.9), (0, 5.0, 7.7, 1.25, 1.55)], .7)
	# head, measured on the photo from the side: long from the ear to the face, domed forehead, the face running straight into the trunk
	trunk = [(0, 5.2, 8.25, 1.42, 1.35), (0, 6.2, 8.15, 1.54, 1.48), (0, 7.0, 7.3, 1.3, 1.33), (0, 7.75, 6.2, .98, 1.12), (0, 8.2, 5.1, .7, .84), (0, 8.35, 4.0, .56, .62), (0, 8.3, 2.6, .46, .48),
		(0, 8.42, 1.35, .36, .37), (0, 8.8, .66, .3, .3), (0, 9.35, .56, .26, .26)]
	r.loft(trunk, .35, n=90)
	r.lump((0, 6.85, 8.55), (1.05, .9, .9), (-35, 0, 0), .5)
	r.lump((.5, 5.9, 9.05), (.75, .95, .6), k=.5, mirror=True)
	r.lump((1.64, 5.95, 8.6), (.24, .55, .5), k=.45, mirror=True, dig=True)    # the hollow temple
	r.lump((1.05, 6.0, 6.7), (.52, .95, 1.0), (-15, 0, 0), .4, True)              # cheek
	r.loft([(0, 5.3, 6.6, .95, .95), (0, 6.3, 5.95, .72, .6), (0, 6.95, 5.6, .42, .34)], .35)
	sheath = [(1.0, 6.95, 7.0, .3, .36), (.86, 7.3, 6.1, .34, .38), (.84, 7.62, 5.48, .33, .34)]
	r.loft(sheath, .3, True)    # the sheath the tusk grows from
	for x in (-.09, .09):
		r.lump((x, 9.62, .56), (.06, .2, .1), k=.03, dig=True)
	r.loft([(1.12, 6.98, 7.74, .14, .11), (1.34, 6.62, 7.88, .18, .15), (1.38, 6.2, 7.74, .12, .11)], .2, True)   # the bone over the eye
	r.strand([(.76, 6.95, 6.3), (.84, 7.5, 5.6), (1.03, 8.15, 5.0), (1.28, 9.1, 4.6), (1.38, 10.1, 4.75)], [.22, .24, .25, .19, .03], "horn", 10, n=12, mirror=True)
	# ears: the shape of Africa, standing off the head
	def ear(P):
		x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
		u = x - 1.18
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
		fan = np.sin(th_ * 10 + .9 * np.sin(ra * 1.7) + .6 * np.sin(th_ * 5))
		d2 = d2 + (.05 * np.abs(np.sin(th_ * 9 + 1)) + .015 * np.sin(th_ * 31)) * sm(ra, 2, 3) * (.25 + .75 * low)     # ragged rim
		sheet = 5.1 - .66 * u - .05 * u * u + .1 * np.sin(v * 2.1 + u) * np.clip(u, 0, 2) * .8 + .22 * np.exp(-((u - 3.3) / .7) ** 2)
		sheet = sheet + .15 * out * (.35 + .65 * low) * fan                                                                    # broad folds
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
	r.loft([(1.1, 5.1, 9.1, .3, .4), (1.36, 5.1, 8.4, .36, .6), (1.3, 5.1, 7.0, .34, .5), (1.08, 5.1, 5.9, .2, .3)], .35, True)     # where it joins
	# legs: straight pillars, no narrow ankles
	r.loft([(1.15, 2.75, 7.0, .95, 1.55), (1.35, 2.8, 5.0, .92, 1.15), (1.35, 2.9, 3.5, .82, .9), (1.35, 2.85, 2.5, .74, .78), (1.35, 2.75, 1.3, .7, .74), (1.35, 2.85, .5, .84, .92), (1.35, 2.88, .25, .88, .98)], .4, True)
	r.loft([(1.05, -3.38, 6.6, .99, 1.58), (1.3, -3.8, 4.8, 1.05, 1.48), (1.3, -4.15, 3.3, .82, 1.05), (1.3, -4.3, 2.2, .66, .74), (1.3, -4.35, 1.3, .64, .7), (1.3, -4.2, .5, .78, .88), (1.3, -4.15, .25, .82, .95)], 0.65, True)
	for y, x in ((3.86, 1.35), (-3.2, 1.3)):
		for q in (-1, -.35, .35, 1):
			with r.on("horn"):
				r.lump((x + q * .6, y - .38 * q * q, .24), (.19, .13, .2), (0, 0, -q * 35), .05, True)
	r.loft([(0, -4.9, 7.3, .3, .3), (0, -5.45, 6.4, .2, .2), (0, -5.6, 4.6, .14, .14), (0, -5.55, 3.6, .11, .11)], .3)
	for i in range(10):
		a = math.tau * i / 10
		r.strand([(0, -5.55, 3.8), (.12 * math.cos(a), -5.55 + .12 * math.sin(a), 3.1), (.05 * math.cos(a), -5.55, 2.4)], [.07, .08, .015], "hair", 4, .6, n=4)
	with r.fine((-2.1, 4.5, -.2), (2.1, 10.2, 10.2), .04):
		r.lids((1.37, 6.6, 7.48), .165, (.94, .33, .0), tilt=-8, open=.66, heavy=1.35, bags=2)
		near = lambda P: np.exp(-((P[:, 1] - 6.6) ** 2 + (P[:, 2] - 7.4) ** 2) / .9) * (np.abs(P[:, 0]) > .6)
		r.dent(lambda P: -.05 * near(P) * (1 - np.abs(np.sin(np.hypot(P[:, 1] - 6.6, (P[:, 2] - 7.48) * .8) * 16 + np.sin(P[:, 2] * 5)))) ** 3)
		def wrinkles(P):
			x, y, z = P.T
			ring = 1 - np.abs(np.sin(z * 11 + .9 * np.sin(x * 2.5 + z) + .5 * np.sin(x * 7)))
			trunk = np.maximum(sm(y + .45 * (z - 6), 7.4, 8.0), 1 - sm(z, 4.9, 5.4)) * (1 - sm(z, 7.2, 8.0)) * sm(z, .7, 1.2)
			brow = 1 - np.abs(np.sin(z * 6 + .8 * np.cos(x * 2) + .4 * np.sin(x * 9)))
			cheek = 1 - np.abs(np.sin((y * 1.2 + x) * 6 + 1.5 * np.sin(z * 2.2)))
			cross = 1 - np.abs(np.sin(z * 7 - y * 2 + np.sin(y * 5)))
			side = sm(np.abs(x), .7, 1.0) * (1 - sm(y, 7.2, 7.7)) * sm(z, 5.2, 5.7) * (1 - sm(z, 8.3, 9.0))
			return -.055 * ring ** 3 * trunk - .05 * brow ** 4 * sm(y, 6.9, 7.3) * sm(z, 7.2, 7.9) * (1 - sm(z, 9, 9.5)) - side * (.065 * cheek ** 4 + .035 * cross ** 4)
		r.dent(wrinkles)
		with r.on("bare", ((-2.2, 4.0, -.5), (2.2, 10.4, 10.2), .08)):
			r.loft(trunk, .35, n=90)
			r.loft(sheath, .3, True)
		bare = r.parts.pop("bare")
		r.mouth([(6.3, 6.35), (6.8, 5.95), (7.3, 5.6), (7.8, 5.3)], gape=18, up=.12, down=.14, inset=.14, chin=.85, tip=.5, bare=bare)
	r.most = dict(head=7600, flap=4500, horn=1000)
	return r, 10.1, 11.3, 5500, (0, 7.0, 7.2), 9.5


def quill(r, top, d, L, w, flat=.14, mirror=True, lift=.1, what="feather"):
	"""One feather lying on the skin from `top`, along d."""
	n = r.normal(top[None])[0]
	d = np.asarray(d, float) - n * (np.asarray(d, float) @ n)
	d /= np.linalg.norm(d) + 1e-9
	r.strand([top - n * w * .25, top + d * L * .5 + n * lift * L, top + d * L + n * lift * .4 * L], [w * .85, w, w * .45], what, 6, flat, up=n, n=4, mirror=mirror)


def plume(r, where, flow, length, width, count, gap, lift=.12, seed=7, hug=1.0, rows=None, **more):
	"""Loose feathers or wool: picture strips that follow the surface they grow from. The right half is made, the left mirrors it."""
	r.coat(lambda P, N: where(P) * (P[:, 0] >= -.02), flow, length, width, count, lift=lift, gap=gap, hug=hug, rows=rows, **more)


@contextmanager
def head_of(r):
	"""Hair and feathers made inside grow from the finely modelled head."""
	body, r.c = r.c, r.parts["head"]
	yield
	r.c = body


def mirrored(r, start):
	"""Gives every strip since `start` a twin on the other side."""
	for a, b, n, p in r.cards[start:]:
		m = np.array((-1, 1, 1))
		r.cards.append((b * m, a * m, n * m, p))


def pelt(r, head, skip, nose, body, count=640, gap=.34, fine=.14, knee=3.4, hind=-20.0, lip=None, face=1150, lift=.04, clear=.56, pads=None, brow=None):
	"""A short coat all over: fine and close on the face, lying back from the nose, longer on the body, short again down the legs.
	head(P): which part grows from the finely modelled head; skip(P): bare places on it (eyes, nose, lips, the inside of the ears); body(P): where the rest grows."""
	back = lambda P, N: np.stack([.1 * P[:, 0], -1 + 0 * P[:, 0], -.45 + 0 * P[:, 0]], 1)
	down = lambda P, N: np.stack([0 * P[:, 0], -.35 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1)
	ok = lambda P: body(P) & ~head(P) & (P[:, 1] > hind)
	plume(r, lambda P: 1. * ok(P) * (P[:, 2] > knee), back, gap * 4.2, gap * .75, count, gap, .035, hug=.55, rows=3)
	plume(r, lambda P: 1. * ok(P) * (P[:, 2] > .95) * (P[:, 2] <= knee), down, gap * 2.6, gap * .6, 260, gap * .7, .03, hug=.5, rows=3)
	with head_of(r):
		far = lambda P: sm(np.linalg.norm(P - nose, axis=1), 2.2, 5.5)      # finest round the nose
		small = lambda P: .5 + .5 * sm(np.linalg.norm(P - lip, axis=1), .45, 1.5) if lip is not None else 1.      # like velvet round the lips, so that they stay clear
		def lie(P, N):      # back from the nose; on the whisker pads and the chin down and out, so that it parts nowhere
			f = P - nose
			if pads is None:
				return f
			w = (sm(P[:, 1], pads[0], pads[0] + .5) * (1 - sm(P[:, 2], pads[1] - .25, pads[1])))[:, None]
			f = f / np.linalg.norm(f, axis=1, keepdims=True)
			return f * (1 - w) + w * np.stack([np.clip(P[:, 0] * 1.3, 0, .9), -.5 + 0 * P[:, 0], -.65 + 0 * P[:, 0]], 1)
		if brow is not None:      # the plates over the eyes, which the long coat would leave bare
			b = np.array(brow)
			plume(r, lambda P: 1. * (P[:, 0] > .3) * (P[:, 0] < b[0] + .75) * (P[:, 1] > b[1] - .9) * (P[:, 2] > b[2] + .3) * (P[:, 2] < b[2] + 1.0), lambda P, N: np.stack([.5 + 0 * P[:, 0], -.3 + 0 * P[:, 0], 1 + 0 * P[:, 0]], 1), .4, .1, 150, .11, .14, hug=.9, rows=3)
		plume(r, lambda P: 1. * head(P) * ~skip(P) * (small(P) > clear if lip is not None else 1), lie, lambda P: fine * (3.4 + 2.2 * far(P)) * small(P), lambda P: fine * (.75 + .5 * far(P)) * small(P) ** .7, face, lambda P: fine * (1 + .6 * far(P)) * small(P) ** .7, lift, hug=.55, rows=3)


def chicken():
	r = Rough((-3.2, -6.5, -0.2), (3.2, 6, 10.6), 0.065)
	# a deep round breast carried forward, back dipping to a tail held up, full fluffy thighs
	r.loft([(0, -2.3, 4.5, 1.15, 1.35), (0, -1.1, 4.25, 1.65, 1.8), (0, .6, 4.15, 1.9, 1.95), (0, 2.0, 4.5, 1.75, 1.85), (0, 2.75, 5.1, 1.3, 1.45)], .5)
	r.loft([(0, -1.6, 4.9, .9, 1.0), (0, -2.7, 5.6, .62, .95), (0, -3.5, 6.2, .3, .7)], .7)
	# neck: broad where it leaves the breast, slim under the head
	r.loft([(0, 1.9, 5.3, 1.35, 1.5), (0, 2.75, 6.5, .92, 1.0), (0, 3.2, 7.6, .62, .68), (0, 3.42, 8.45, .5, .55)], .6)
	p = lambda x, y: (3.95 + (575 - x) / 214, 9.13 - (y - 340) / 214)      # points read off the side photo of the head
	with r.fine((-1.15, 2.55, 7.45), (1.15, 5.35, 10.3), .02):
		r.loft([(0, 3.25, 8.9, .5, .56), (0, 3.7, 9.04, .55, .56), (0, 4.12, 8.98, .42, .44), (0, 4.42, 8.93, .22, .2), (0, 4.58, 8.91, .1, .08)], .12)
		r.loft([(0, 3.6, 8.6, .44, .3), (0, 4.15, 8.6, .3, .17), (0, 4.42, 8.66, .14, .07)], .15)
		r.lump((.4, 3.85, 8.72), (.2, .36, .22), (0, 0, 0), .12, True)            # bare cheek
		r.loft([(.2, 4.4, 9.16, .04, .04), (.36, 4.17, 9.33, .06, .05), (.43, 3.9, 9.37, .07, .05), (.42, 3.55, 9.28, .04, .04)], .12, True)   # the brow over the eye
		r.lids((.5, 3.95, 9.13), .135, (.94, .32, .05), tilt=2, open=.82, heavy=.8, socket=.75, bags=1, back=.5)
		r.lump((.5, 3.5, 8.72), (.07, .1, .1), k=.06, mirror=True, dig=True)       # the ear
		r.dent(lambda P: -.016 * (1 - np.abs(np.sin(P[:, 2] * 17 + 2 * np.sin(P[:, 1] * 7)))) ** 3 * sm(P[:, 1], 3.55, 3.8) * sm(P[:, 2], 8.3, 8.5))
		r.mouth([p(545, 430), p(470, 409), p(400, 421), p(300, 462)], gape=20, up=.07, down=.06, inset=.06, deep=.38, back=.3, tongue=0)
	with r.on("beak", ((-.5, 4.0, 8.3), (.5, 5.4, 9.5), .014)):
		wide = [(*p(x, y), w) for x, y, w in ((530, 424, .44), (500, 410, .41), (465, 400, .36), (465, 438, .32), (430, 400, .3), (430, 438, .25), (400, 370, .2), (400, 420, .25), (400, 440, .17), (360, 380, .14), (360, 430, .17), (360, 448, .1), (330, 420, .08), (328, 450, .05))]
		r.profile([p(*a) for a in ((327, 459), (322, 440), (327, 415), (340, 392), (360, 373), (385, 360), (408, 358), (428, 376), (460, 391), (495, 399), (520, 411), (534, 426), (515, 423), (490, 412), (460, 407), (430, 410), (395, 420), (365, 433), (345, 447))], wide, k=.01, round_=.8, most=.16)
		r.lump((.13, *p(402, 379)), (.07, .12, .045), (-14, 0, -12), .04, True)
		r.lump((.185, *p(402, 384)), (.05, .06, .02), (-14, 0, -12), .015, True, dig=True)
	with r.on("beak_j", ((-.5, 4.0, 8.3), (.5, 5.4, 9.5), .014)):
		r.profile([p(*a) for a in ((343, 447), (365, 432), (395, 419), (430, 409), (460, 406), (490, 412), (515, 426), (532, 430), (510, 437), (485, 444), (455, 446), (425, 445), (395, 446), (365, 453), (350, 456))], [(y, z, w * .95) for y, z, w in wide], k=.01, round_=.8, most=.12)
	r.strand([(0, 4.2, 8.76), (0, 4.55, 8.79), (0, 4.85, 8.78)], [.08, .08, .02], "tongue_j", 8, .4, up=(0, 0, 1), n=5)
	with r.on("comb", ((-.5, 3.0, 8.9), (.5, 5.2, 10.5), .02)):   # one upright blade with five points, bigger to the back
		r.loft([(0, 4.72, 9.02, .07, .13), (0, 4.45, 9.34, .085, .2), (0, 4.1, 9.58, .1, .24), (0, 3.7, 9.64, .09, .2), (0, 3.42, 9.6, .06, .12)], .08)
		for y, z, ty, tz, w in ((4.56, 9.38, 4.66, 9.62, .1), (4.3, 9.6, 4.36, 9.93, .13), (4.02, 9.7, 3.94, 10.14, .14), (3.7, 9.7, 3.5, 10.12, .15), (3.45, 9.62, 3.12, 9.86, .12)):
			r.loft([(0, y, z, .08, w * 1.25), (0, (y + ty) / 2, (z + tz) / 2, .065, w), (0, ty, tz, .045, w * .5)], .07)
	with r.on("comb_j", ((-1, 3.0, 7.2), (1, 5.2, 9.1), .024)):   # wattles under the beak
		r.loft([(.15, 4.38, 8.64, .07, .15), (.19, 4.34, 8.42, .085, .25), (.21, 4.29, 8.2, .085, .27), (.21, 4.26, 8.05, .06, .18)], .06, True)
	with r.on("comb", None):
		r.loft([(.5, 3.6, 8.62, .05, .1), (.55, 3.58, 8.4, .07, .14), (.55, 3.56, 8.24, .05, .1)], .05, True)
	# thighs, scaly shanks, long spread toes
	r.loft([(1.0, .2, 3.6, .85, 1.3), (1.0, .35, 2.7, .7, .95), (.95, .3, 2.0, .42, .5)], .4, True)
	with r.on("leg", ((-2.4, -2.2, -.1), (2.4, 2.9, 2.6), .03)):
		r.loft([(.95, .25, 2.2, .24, .27), (.95, .05, 1.75, .22, .25), (.95, .0, 1.1, .15, .18), (.95, .05, .5, .15, .18), (.95, .08, .2, .2, .22)], .1, True)
		for a, L in ((-32, 1.15), (0, 1.4), (32, 1.15), (172, .7)):
			dx, dy = math.sin(math.radians(a)), math.cos(math.radians(a))
			p = lambda t, z: (.95 + dx * L * t, .08 + dy * L * t, z)
			r.loft([(*p(.05, .2), .13, .13), (*p(.35, .16), .115, .12), (*p(.55, .12), .095, .1), (*p(.75, .12), .1, .11), (*p(.97, .1), .07, .08)], .05, True)
		r.dent(lambda P: -.022 * (1 - np.abs(np.sin(P[:, 2] * 12))) ** 5 * sm(P[:, 1] - .05, -.02, .06) * sm(P[:, 2], .3, .4))
		r.dent(lambda P: -.018 * (1 - np.abs(np.sin(np.hypot(np.abs(P[:, 0]) - .95, P[:, 1] - .08) * 14))) ** 5 * (1 - sm(P[:, 2], .24, .32)) * sm(P[:, 2], .1, .14))
	for a, L in ((-32, 1.15), (0, 1.4), (32, 1.15), (172, .7)):
		dx, dy = math.sin(math.radians(a)), math.cos(math.radians(a))
		p = lambda t, z: (.95 + dx * (L + t), .08 + dy * (L + t), z)
		r.strand([p(-.08, .13), p(.1, .14), p(.26, .03)], [.075, .06, .012], "horn", 6, n=4, mirror=True)
	# wing, folded flat against the side, and its feathers
	r.loft([(1.55, 2.0, 5.0, .35, .7), (1.85, .9, 4.75, .32, 1.05), (1.75, -.6, 4.5, .28, .95), (1.35, -2.0, 4.35, .2, .5)], .2, True)
	for i, (y, z) in enumerate(((-3.0, 4.15), (-2.8, 3.95), (-2.5, 3.78), (-2.1, 3.65), (-1.6, 3.55), (-1.1, 3.5))):
		a = (1.95, .2 + .12 * i, 4.55 - .12 * i)
		r.strand([a, (1.95, (a[1] + y) / 2, (a[2] + z) / 2), (1.45 + .06 * i, y, z)], [.24, .27, .12], "feather", 6, .18, up=(1, 0, .25), n=5, mirror=True)
	for row in range(5):
		for i in range(8 - row // 2):
			y = 1.9 - i * .42 - .2 * (row % 2)
			q = r.ray((3.2, y, 4.2 + row * .33 + (y - .5) * .1), (-1, 0, 0), 3.2)
			if q is not None:
				quill(r, q, (0, -1, -.28), .85, .25)
	# sickle and fan of the tail: two leaning walls of broad feathers, upright
	for i in range(8):
		t = i / 7
		for x in (.12, .34):
			b = (x, -2.3 - .3 * t, 5.9 - 1.15 * t)
			e = (x + .12 + .28 * t, -3.5 - 1.25 * math.sin(t * 1.9 + .25), 8.3 - 2.9 * t - x)
			m = tuple((p + q) / 2 + o for p, q, o in zip(b, e, (.06, .1, .15 * (1 - t))))
			r.strand([b, m, e], [.22, .33, .15], "feather", 6, .14, up=(1, .1, .1), n=5, mirror=True)
	# loose body feathers and the long hackle falling over the shoulders
	n0 = len(r.cards)
	hack = lambda P: 1. * (P[:, 2] > 5.0) * (P[:, 2] < 8.75) * (P[:, 1] > .9) * ~((P[:, 1] > 3.62) & (P[:, 2] > 8.2))
	plume(r, hack, lambda P, N: np.stack([.1 * P[:, 0], -.25 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), lambda P: np.where(P[:, 2] > 7.6, .55, .75), .2, 300, .17, .04, hug=.5)
	rest = lambda P: 1. * ((P[:, 2] < 5.5) | (P[:, 1] < 1.2)) * (P[:, 2] > 2.0) * ((P[:, 0] < 1.3) | (P[:, 1] > 1.9) | (P[:, 2] < 3.5) | (P[:, 1] < -1.5)) * (P[:, 1] > -3.2)
	plume(r, rest, lambda P, N: np.stack([0 * P[:, 0], -.75 + 0 * P[:, 0], -.75 + 0 * P[:, 0]], 1), .62, .24, 420, .24, .05, hug=.6)
	with head_of(r):   # short feathers from the bare face back over the crown and the nape
		plume(r, lambda P: 1. * (P[:, 1] < 3.66 + .5 * sm(P[:, 2], 9.3, 9.5)) * (P[:, 2] > 8.0) * (P[:, 0] > .1) * ~((np.hypot(P[:, 1] - 3.5, P[:, 2] - 8.6) < .25)), lambda P, N: np.stack([.1 * P[:, 0], -.6 + 0 * P[:, 0], -.8 + 0 * P[:, 0]], 1), .34, .1, 190, .085, .03, hug=.5)
	mirrored(r, n0)
	r.light = 2.5
	r.most = dict(head=3600, beak=600, beak_j=250, comb=1100, comb_j=400, leg=1900)
	return r, 10.2, 1.45, 2600, (0, 4.1, 8.95), 3.3


def sheep():
	r = Rough((-4, -7, -0.2), (4, 11.6, 12), 0.09)
	# a long box of wool, as deep as it is wide, level back, on slim bare legs
	r.loft([(0, -3.9, 6.7, 2.0, 2.4), (0, -2.6, 6.75, 2.6, 3.1), (0, 0, 6.6, 2.75, 3.25), (0, 2.8, 6.6, 2.65, 3.25), (0, 5.0, 6.9, 2.35, 3.0), (0, 6.2, 7.3, 1.8, 2.5)], .4, sq=2.35)
	r.loft([(0, 5.2, 7.9, 1.9, 2.5), (0, 6.6, 8.8, 1.5, 1.85), (0, 7.3, 9.4, 1.15, 1.35)], .8)
	r.loft([(1.3, -3.4, 5.6, 1.2, 1.8), (1.45, -4.2, 4, .85, 1.15), (1.4, -4.55, 3.2, .55, .7)], .5, True)    # woolly breeches
	r.loft([(1.35, 4.2, 5.4, 1.0, 1.3), (1.35, 4.1, 3.9, .7, .85), (1.35, 4.05, 3.3, .5, .6)], .5, True)
	r.loft([(0, -4.9, 7.6, .55, .5), (0, -5.5, 6.6, .5, .4), (0, -5.5, 5.2, .35, .3), (0, -5.4, 4.6, .15, .15)], .3)   # the woolly tail
	# curls of wool: short crimped ridges, broken up
	def wool(P):
		x, y, z = P.T
		on = (1 - sm(y, 7.3, 7.9)) * sm(z, 3.2, 3.9)
		q = np.stack([x * 1.5, y * 1.5 + .35 * np.sin(z * 2.2), z * .7], 1)
		return on * (.17 * (S.ridges(q * 1.35, 2, 4) * 2 - 1) + .07 * np.sin(y * 7.5 + 1.6 * np.sin(z * 2.4) + 2 * np.sin(x * 2)) * np.sin(z * 2.6 + y))
	r.dent(wool)
	with r.fine((-2.9, 6.9, 7.1), (2.9, 11.1, 11.6), .034):
		# a long arched face: high forehead, the nose bone bowed outward, narrowing to a small soft muzzle
		r.loft([(0, 7.5, 9.75, .84, .9), (0, 8.1, 9.72, .96, 1.02), (0, 8.7, 9.38, .88, .98), (0, 9.25, 8.95, .67, .8), (0, 9.75, 8.56, .52, .6), (0, 10.05, 8.3, .47, .46)], .25, sq=2.25)
		r.lump((0, 9.2, 9.3), (.4, .8, .24), (-43, 0, 0), .3)                 # the nose bone
		r.loft([(0, 7.7, 8.7, .68, .62), (0, 8.6, 8.35, .55, .42), (0, 9.4, 8.06, .42, .28), (0, 9.8, 7.96, .36, .2)], .22)
		r.lump((.62, 8.05, 8.95), (.26, .72, .62), (-20, 0, 0), .35, True)     # jaw muscle
		r.loft([(.55, 8.85, 10.05, .12, .1), (.82, 8.6, 10.12, .16, .13), (.93, 8.25, 10.05, .15, .13), (.9, 7.9, 9.85, .08, .08)], .2, True)   # the ridge over the eye
		r.lump((.72, 9.0, 9.0), (.15, .55, .13), (-38, 0, 10), .2, True)       # the cheekbone running forward
		r.lump((.3, 9.98, 8.12), (.27, .33, .24), (-20, 0, 0), .16, True)      # split upper lip
		r.lids((.93, 8.55, 9.67), .2, (.9, .42, .08), tilt=-16, open=.66, heavy=1.2, bags=1, socket=.9)
		r.groove([(8.72, 9.55), (8.88, 9.3), (8.98, 9.08)], .03, side=True, k=.08)
		r.lump((.2, 10.42, 8.52), (.07, .16, .06), (0, 40, -30), .04, True, dig=True)
		r.lump((.27, 10.3, 8.58), (.05, .13, .09), (0, 30, -40), .04, True, dig=True)
		r.groove([(0, 8.36), (0, 8.0)], .028, k=.05, near=1)
		r.groove([(9.2, 8.3), (9.5, 8.13), (9.9, 8.0), (10.3, 7.98)], .03, side=True, k=.06, near=1)
		# ears: leaves held out to the sides, drooping a little, cupped forward
		r.loft([(.75, 7.85, 10.25, .18, .2), (1.15, 7.72, 10.28, .17, .4), (1.7, 7.62, 10.15, .14, .5), (2.25, 7.6, 9.95, .1, .38), (2.65, 7.62, 9.78, .04, .1)], .12, True)
		r.loft([(1.05, 7.96, 10.22, .11, .17), (1.65, 7.84, 10.12, .13, .36), (2.2, 7.77, 9.93, .09, .25)], .07, True, dig=True)
		r.mouth([(9.2, 8.3), (9.5, 8.13), (9.9, 8.02), (10.5, 8.02)], gape=18, up=.1, down=.09, inset=.09, teeth=[(.66, .2, .07, .04, True), (.62, .52, .07, .04, True)], tip=.58)
	# legs
	r.loft([(1.35, 4.05, 3.9, .5, .62), (1.35, 4.05, 3.0, .42, .5), (1.33, 4.12, 2.2, .36, .41), (1.32, 4.05, 1.75, .28, .31), (1.32, 4.0, 1.0, .25, .28), (1.32, 4.05, .62, .31, .34), (1.32, 4.2, .35, .3, .36)], .25, True)
	r.loft([(1.4, -4.45, 3.9, .55, .8), (1.4, -4.8, 3, .42, .58), (1.38, -5.1, 2.3, .31, .44), (1.36, -5, 1.8, .27, .33), (1.35, -4.85, 1, .25, .28), (1.35, -4.77, .62, .31, .34), (1.35, -4.6, .35, .3, .36)], .25, True)
	hooves(r, 1.32, 4.28, .2, .46, .42, .18)
	hooves(r, 1.35, -4.53, .2, .46, .42, .18)
	n0 = len(r.cards)
	def on(P):
		x, y, z = P.T
		return 1. * (z > 2.9) * ((y < 7.45) | (z < 8.2 - .9 * np.clip(y - 7.4, 0, 3))) * ~((z < 3.6) & (np.abs(x) < .6))
	fall = lambda P, N: np.stack([.35 * P[:, 0] * (P[:, 2] > 8), -.45 + 0 * P[:, 0], -1 + .2 * P[:, 0]], 1)
	plume(r, on, fall, lambda P: np.where(P[:, 2] < 5, .95, .75), .23, 520, .37, .16)
	r.light = 1.7
	mirrored(r, n0)
	gen = np.random.default_rng(3)
	for i in range(44):   # the wool that comes up between the ears
		p = r.parts["head"] and np.array((.8 * (gen.random() * 2 - 1), 7.3 + .55 * gen.random(), 10.45))
		d = np.array((.5 * p[0], .5, .25)) + gen.normal(0, .15, 3)
		r.card([p, p + d * .35 + (0, 0, .12), p + d * .7], .4, (0, -.3, 1))
	r.most = dict(head=6500)
	return r, 10.8, 3.1, 6500, (0, 8.9, 9.2), 5.4


def ostrich():
	r = Rough((-2.9, -5.6, -0.2), (2.9, 4.6, 10.4), 0.06)
	r.loft([(0, -2.9, 5.85, .7, .75), (0, -1.8, 5.45, 1.35, 1.25), (0, 0, 5.1, 1.8, 1.6), (0, 1.3, 4.95, 1.7, 1.65), (0, 2.3, 5.1, 1.15, 1.35), (0, 2.85, 5.45, .75, .95)], .4)
	# neck: a bare pole rising from a feathered root
	r.loft([(0, 2.3, 5.1, .8, .95), (0, 3.1, 5.55, .46, .55), (0, 3.38, 6.3, .31, .34), (0, 3.36, 7.2, .235, .25), (0, 3.28, 8.2, .205, .215), (0, 3.24, 9.1, .2, .21), (0, 3.26, 9.5, .22, .24)], .3)
	with r.fine((-.72, 2.75, 8.85), (.72, 4.5, 10.35), .0125):
		# small flat-topped head, huge eyes that bulge at the sides, a wide flat bill
		r.loft([(0, 3.2, 9.68, .2, .22), (0, 3.42, 9.79, .255, .235), (0, 3.6, 9.77, .235, .21), (0, 3.76, 9.72, .175, .15), (0, 3.9, 9.69, .14, .1)], .08)
		r.loft([(0, 3.3, 9.5, .18, .14), (0, 3.6, 9.56, .2, .08), (0, 3.85, 9.615, .11, .03)], .08)
		r.loft([(.18, 3.7, 9.87, .025, .02), (.235, 3.6, 9.915, .035, .028), (.265, 3.48, 9.93, .04, .03), (.25, 3.34, 9.88, .025, .025)], .06, True)   # the shelf over the eye
		r.lump((.215, 3.26, 9.6), (.04, .1, .12), k=.08, mirror=True)
		r.lids((.262, 3.52, 9.8), .098, (.93, .33, .03), tilt=-3, open=.8, heavy=1.1, socket=.75, bags=2, back=.42)
		r.loft([(.17, 3.84, 9.665, .014, .016), (.22, 3.66, 9.64, .02, .022), (.24, 3.53, 9.61, .012, .014)], .08, True)   # the soft lip round the corner of the mouth
		r.loft([(.28, 3.5, 9.6, .012, .012), (.235, 3.7, 9.655, .014, .014), (.17, 3.9, 9.67, .012, .012)], .03, True, dig=True)
		r.mouth([(3.5, 9.6), (3.7, 9.655), (3.9, 9.665), (4.35, 9.655)], gape=18, up=.04, down=.035, inset=.035, back=.3, tongue=0)
	with r.on("beak", ((-.35, 3.5, 9.3), (.35, 4.4, 10), .01)):
		# one flat wedge: as deep as the face where it starts, thin and blunt at the tip
		r.loft([(0, 3.74, 9.765, .155, .1), (0, 3.87, 9.747, .168, .088), (0, 4.05, 9.715, .15, .056), (0, 4.19, 9.692, .11, .036), (0, 4.26, 9.68, .07, .025)], .02, sq=2.2)
		r.lump((0, 3.92, 9.79), (.05, .24, .035), (-9, 0, 0), .05)
		for y, z, q in ((3.92, 9.8, .026), (3.97, 9.79, .03), (4.02, 9.775, .024)):
			r.lump((.085, y, z), (q, .05, .04), k=.01, mirror=True, dig=True)
	with r.on("beak_j", ((-.35, 3.5, 9.3), (.35, 4.4, 10), .01)):
		r.loft([(0, 3.88, 9.64, .125, .02), (0, 4.05, 9.642, .11, .02), (0, 4.19, 9.647, .075, .013)], .015)
		r.lump((0, 3.9, 9.675), (.09, .22, .03), k=.015, dig=True)
	r.strand([(0, 3.62, 9.64), (0, 3.8, 9.665), (0, 3.97, 9.665)], [.07, .07, .025], "tongue_j", 8, .35, up=(0, 0, 1), n=5)
	# legs: a bare heavy drumstick, the ankle half way down, long shins, two toes
	r.loft([(.85, .55, 4.5, .68, 1.15), (.9, .3, 3.7, .5, .8), (.86, -.05, 2.95, .29, .4), (.82, -.28, 2.45, .2, .24), (.8, -.3, 2.2, .22, .26), (.79, -.2, 1.85, .16, .17), (.78, -.08, 1.1, .135, .15), (.78, .02, .5, .145, .165), (.78, .08, .24, .17, .2)], .3, True)
	r.loft([(.78, .05, .24, .17, .19), (.75, .45, .18, .15, .15), (.73, .85, .13, .13, .12), (.72, 1.05, .11, .1, .1)], .08, True)
	r.loft([(.85, .05, .22, .12, .14), (1.05, .35, .14, .09, .1), (1.13, .58, .1, .07, .08)], .07, True)
	r.strand([(.72, 1.02, .13), (.715, 1.18, .12), (.71, 1.34, .03)], [.09, .07, .015], "horn", 7, n=4, mirror=True)
	r.dent(lambda P: -.02 * (1 - np.abs(np.sin(P[:, 2] * 15))) ** 4 * sm(P[:, 1] - np.interp(P[:, 2], (.3, 1.1, 2.0), (.02, -.08, -.22)), -.01, .05) * (1 - sm(P[:, 2], 1.9, 2.1)) * sm(P[:, 2], .3, .4))
	r.dent(lambda P: .005 * sm(P[:, 2], 8.2, 8.8))     # the coarse neck comes out a little thin where the head begins
	# wings: folded along the side, black coverts above, long loose plumes hanging from the edge
	r.loft([(1.35, 1.9, 5.5, .4, .7), (1.8, .9, 5.25, .36, 1.0), (1.8, -.4, 5.1, .3, .95), (1.45, -1.5, 5.0, .2, .6)], .25, True)
	n0 = len(r.cards)
	back = lambda P, N: np.stack([.12 * P[:, 0], -1 + 0 * P[:, 0], -.42 + 0 * P[:, 0]], 1)
	body = lambda P: 1. * (P[:, 2] > 3.55) * (P[:, 2] < 6.9) * ((P[:, 1] < 3.0) | (P[:, 2] < 5.95)) * (P[:, 1] > -3.2) * ~((P[:, 2] < 4.5) & (np.abs(P[:, 1] - .3) < 1.0) & (P[:, 0] > .35))
	plume(r, body, back, .95, .22, 400, .32, .2)
	gen = np.random.default_rng(8)
	for i in range(60):   # the white plumes of the wing
		t = gen.random()
		a = np.array((1.95 - .25 * t, .55 - 1.7 * t, 4.75 + .1 * gen.random() - .12 * t))
		d = np.array((.2, -.85 - .3 * t, -.52 + .45 * gen.random()))
		L = 1.35 + .6 * gen.random()
		r.card([a, a + d * L * .4 + (.2, 0, .12), a + d * L * .75 + (.2, 0, 0), a + d * L + (.02, 0, -.3)], .5, (1, 0, .4))
	for i in range(34):   # the tail: a drooping bush
		a = np.array((.55 * gen.random(), -2.9 - .3 * gen.random(), 5.6 + .65 * gen.random()))
		d = np.array((.5 * gen.random(), -1, .75 * gen.random() - .05))
		L = 1.5 + .5 * gen.random()
		r.card([a, a + d * L * .45 + (0, 0, .15), a + d * L * .8 + (0, 0, .02), a + d * L + (0, .1, -.42)], .62, (.5, 0, 1))
	with head_of(r):   # thin bristles, on the crown and down the nape
		plume(r, lambda P: 1. * (P[:, 1] < np.where(P[:, 2] > 9.9, 3.72, 3.3)) * (P[:, 2] > 9.8) * ((P[:, 2] > 9.93) | (P[:, 1] < 3.2)), lambda P, N: np.stack([.3 * P[:, 0], -.8 + 0 * P[:, 0], -.2 + 0 * P[:, 0]], 1), .085, .03, 190, .028, .3)
	mirrored(r, n0)
	r.most = dict(head=4200, beak=600, beak_j=250)
	return r, 10.05, 7.8, 5200, (0, 3.62, 9.66), 1.75


def buffalo():
	r = Rough((-4.2, -6.2, -0.2), (4.2, 10.3, 11.2), 0.085)
	# an American bison: a towering hump over the front legs, a small square behind, the head carried low
	r.loft([(0, -3.5, 6.35, 1.25, 1.55), (0, -2.5, 6.3, 1.75, 2.2), (0, -.6, 6.4, 2.05, 2.85), (0, 1.3, 6.65, 2.3, 3.2), (0, 3.0, 6.6, 2.35, 3.25), (0, 4.5, 6.2, 2.0, 2.9), (0, 5.6, 5.8, 1.6, 2.3)], .4, egg=.3)
	r.loft([(0, -.8, 8.3, .8, .8), (0, 1.2, 8.95, .95, .9), (0, 2.9, 9.1, .95, .95), (0, 4.4, 8.4, .9, .95), (0, 5.6, 7.3, .9, .9)], .9)
	r.lump((1.0, -2.7, 7.35), (.6, .9, .6), k=1.0, mirror=True)     # hip bones
	r.loft([(0, 4.8, 6.0, 1.75, 2.4), (0, 6.3, 5.6, 1.45, 1.9)], .8)
	r.loft([(0, 3.2, 3.6, 1.1, .9), (0, 4.8, 3.7, .9, 1.0), (0, 6.0, 3.9, .7, .8)], .8)
	r.lump((1.55, 2.9, 5.2), (1.05, 1.5, 2.0), k=.7, mirror=True)
	with r.fine((-2.7, 6.35, 2.0), (2.7, 10.1, 9.1), .043):
		# the head: a huge wedge hung from the hump, forehead broad and bulging, straight down to a wide wet nose
		r.loft([(0, 6.7, 6.3, 1.25, 1.25), (0, 7.35, 5.85, 1.35, 1.45), (0, 7.85, 5.0, 1.12, 1.15), (0, 8.25, 4.25, .82, .9), (0, 8.5, 3.72, .72, .66)], .3, sq=2.4)
		r.lump((0, 7.75, 6.5), (1.0, .7, .85), k=.5)                          # forehead
		r.loft([(0, 6.9, 4.5, .8, .9), (0, 7.6, 3.75, .66, .55), (0, 8.2, 3.3, .5, .32)], .3)
		r.lump((.88, 7.2, 4.9), (.4, .8, .95), (-20, 0, 0), .45, True)        # jaw muscle
		r.loft([(.72, 8.4, 5.55, .2, .18), (1.05, 8.05, 5.62, .24, .2), (1.2, 7.65, 5.5, .18, .16)], .25, True)   # brow
		r.lump((.85, 8.1, 4.75), (.18, .5, .18), (-48, 0, 10), .25, True)
		r.lump((.42, 8.72, 3.6), (.36, .4, .36), k=.2, mirror=True)
		r.lids((1.16, 7.92, 5.12), .165, (.88, .45, .03), tilt=-10, open=.62, heavy=1.35, bags=2, socket=1.1)
		r.groove([(8.1, 5.0), (8.25, 4.72), (8.32, 4.45)], .035, side=True, k=.1)
		for z_, x_ in ((3.72, .4), (3.84, .52)):
			r.lump((x_, 9.05, z_), (.17, .3, .14), (0, 30, 0), .06, True, dig=True)
		# ears: low behind the horns, drooping into the hair
		r.loft([(1.15, 6.85, 5.95, .2, .22), (1.6, 6.65, 5.8, .18, .38), (2.05, 6.55, 5.6, .13, .36), (2.35, 6.55, 5.45, .05, .1)], .12, True)
		r.loft([(1.5, 6.88, 5.78, .1, .2), (1.95, 6.74, 5.6, .09, .22)], .07, True, dig=True)
		r.mouth([(7.75, 3.72), (8.05, 3.42), (8.45, 3.24), (9.2, 3.22)], gape=18, up=.13, down=.12, inset=.12, deep=.55, back=.3, teeth=[(.68, .2, .08, .05, True), (.64, .52, .08, .05, True)], tip=.6)
	with r.on("nose", ((-1, 8.2, 2.9), (1, 9.6, 4.6), .03)):
		r.loft([(0, 8.84, 4.02, .32, .1), (0, 8.98, 3.8, .56, .15), (0, 9.03, 3.56, .5, .15), (0, 8.94, 3.36, .3, .09)], .05, sq=2.5)
		r.lump((.38, 9.14, 3.76), (.17, .2, .11), (0, 34, 0), .05, True, dig=True)
	# short thick horns: out, then up and in
	r.strand([(1.0, 7.1, 6.35), (1.65, 7.05, 6.3), (2.2, 7.0, 6.6), (2.4, 6.98, 7.1), (2.3, 6.95, 7.5), (2.16, 6.93, 7.75)], [.29, .28, .25, .19, .11, .025], "horn", 10, n=12, mirror=True)
	# legs: short; the front ones in fur breeches to the knee, clean below
	r.loft([(1.3, 3.0, 5.0, 1.0, 1.35), (1.35, 2.95, 3.4, .78, .95), (1.3, 2.95, 2.3, .5, .58), (1.28, 2.95, 1.75, .4, .45), (1.27, 2.9, 1.2, .3, .34), (1.27, 2.92, .75, .35, .39), (1.27, 3.08, .4, .36, .43)], .45, True)
	r.loft([(1.15, -2.54, 6, .945, 1.56), (1.35, -3.04, 4.6, .92, 1.58), (1.32, -3.47, 3.4, .6, 1.05), (1.28, -3.87, 2.55, .39, .58), (1.27, -3.92, 2.15, .36, .47), (1.27, -3.67, 1.4, .3, .35), (1.27, -3.54, .75, .35, .39), (1.27, -3.34, .4, .36, .43)], 0.65, True)
	hooves(r, 1.27, 3.2, .23, .54, .5, .21)
	hooves(r, 1.27, -3.24, .23, .54, .5, .21)
	# tail: thin, with a tuft
	r.loft([(0, -4.4, 7.4, .24, .26), (0, -5.25, 6.95, .16, .17), (0, -5.55, 5.5, .12, .12), (0, -5.5, 4.3, .1, .1)], .15)
	for i in range(14):
		a = math.tau * i / 14
		r.card([(.05 * math.cos(a), -5.52 + .05 * math.sin(a), 4.9), (.16 * math.cos(a), -5.53 + .16 * math.sin(a), 4.0), (.1 * math.cos(a), -5.5 + .1 * math.sin(a), 3.1)], .32, (math.cos(a), math.sin(a), 0))
	# curly wool over the hump, neck and shoulders
	def curl(P):
		x, y, z = P.T
		on = sm(y, .4, 1.6) * sm(z, 2.4, 3.2) * (1 - sm(y, 6.3, 6.8))
		q = np.stack([x * 1.3, y * 1.2, z * .8], 1)
		return on * .16 * (S.ridges(q * 1.2, 2, 5) * 2 - 1)
	r.dent(curl)
	n0 = len(r.cards)
	down = lambda P, N: np.stack([.1 * P[:, 0], -.6 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1)
	plume(r, lambda P: 1. * (P[:, 1] > .6) * (P[:, 1] < 6.4) * (P[:, 2] > 2.2) * ~((P[:, 2] < 3.2) & (np.abs(P[:, 0]) < .3)), down, lambda P: np.where(P[:, 2] < 4.2, 1.5, 1.05), .26, 420, .44, .14)
	mirrored(r, n0)
	r.light = 1.25
	# the head's own hair: a thick mop over the forehead and round the horns, the beard
	body, r.c = r.c, r.parts["head"]
	n0 = len(r.cards)
	gen = np.random.default_rng(6)
	for i in range(230):
		x, z = 1.3 * gen.random(), 5.6 + 1.95 * gen.random() ** .8
		p = r.ray((x, 10, z), (0, -1, 0), 4)
		if p is None:
			continue
		L = (.45 + .5 * gen.random()) * (1 if z > 6.2 else .75)
		pts = [p]
		turn = gen.normal(0, .55)
		for s in range(3):
			n = r.normal(p[None])[0]
			d = np.array((.5 * x + turn + .35 * gen.normal(), .1, -1. + .25 * s))
			d -= n * (d @ n)
			p = p + d / np.linalg.norm(d) * L / 3
			p = p - r.normal(p[None])[0] * (r.value(p)[0] - .06 - (.2 + .1 * sm(z, 5.9, 6.7)) * math.sin(math.pi * (s + 1) / 3.6))
			pts.append(p)
		r.card(pts, .42, r.normal(pts[1][None])[0] + (0, 0, .3))
	for i in range(150):   # shorter hair down the whole face, to just above the nose
		x, z = .95 * gen.random(), 4.25 + 1.7 * gen.random()
		p = r.ray((x, 10, z), (0, -1, 0), 4)
		if p is None or math.hypot(p[0] - 1.16, p[2] - 5.1) < .34:
			continue
		n = r.normal(p[None])[0]
		d = np.array((.5 * x + .35 * gen.normal(), .1, -1.))
		d -= n * (d @ n)
		d /= np.linalg.norm(d)
		L = .5 * sm(z, 3.9, 4.9) + .22
		r.card([p - n * .03, p + d * L * .5 + n * .09, p + d * L + n * .03], .34, n + (0, 0, .3))
	for i in range(290):   # crown, cheeks and jaw, all round the bare skin of the eye
		p = r.ray((3, 6.4 + 2.0 * gen.random(), 3.1 + 4.2 * gen.random()), (-1, 0, 0), 3)
		if p is None or math.hypot(p[1] - 8.05, p[2] - 5.0) < .36 or p[1] > 8.45 - .55 * (p[2] < 3.9):
			continue
		n = r.normal(p[None])[0]
		d = np.array((0, -.55, -.85)) + gen.normal(0, .2, 3)
		r.card([p - n * .03, p + d * .45 + n * .16, p + d * .9 + n * .06], .46, n + (0, 0, .2))
	for i in range(120):   # the crown, back to the hump
		p = r.ray((1.1 * gen.random(), 6.4 + 1.1 * gen.random(), 9.05), (0, 0, -1), 3)
		if p is None:
			continue
		n = r.normal(p[None])[0]
		d = np.array((.35 * gen.normal(), .75, .1)) + gen.normal(0, .25, 3)
		r.card([p - n * .05, p + d * .35 + n * .1, p + d * .75 + n * .04], .46, n + (0, 0, .2))
	# nothing hangs over the eyes
	r.cards[n0:] = [c for c in r.cards[n0:] if min(np.linalg.norm(((c[0] + c[1]) / 2)[:, 1:] - (7.95, 5.1), axis=1)) > .4 or ((c[0] + c[1]) / 2)[:, 0].max() < .78]
	r.c = body
	mirrored(r, n0)
	j = len(r.cards)
	for i in range(80):   # beard: hangs from the chin and the throat
		y = 6.9 + 1.35 * gen.random()
		x = .62 * (gen.random() * 2 - 1)
		z = np.interp(y, (6.9, 7.6, 8.25), (3.8, 3.35, 3.15))
		L = (1.15 + .6 * gen.random()) * np.interp(y, (6.9, 7.7, 8.25), (.8, 1.1, .75))
		r.card([(x, y, z + .2), (x * .9, y - .03, z - L * .5), (x * .4, y - .12, z - L)], .42, (1 if x > 0 else -1, .5, 0))
	r.beard = (j, len(r.cards))
	r.most = dict(head=5200, nose=600)
	return r, 10, 5.6, 5200, (0, 7.9, 5.1), 6.4


def hippo():
	r = Rough((-4.6, -7.6, -0.3), (4.6, 11.4, 11), 0.1)
	# a barrel: as wide as it is deep, the back bowed up, the belly low on short pillars
	r.loft([(0, -4.1, 6.2, 2.5, 2.85), (0, -3.0, 6.25, 3.05, 3.4), (0, -1.4, 6.3, 3.4, 3.65), (0, .6, 6.35, 3.5, 3.7), (0, 3.2, 6.6, 3.15, 3.3), (0, 5.0, 6.8, 2.5, 2.8)], .4)
	r.loft([(0, 4.2, 7.0, 2.3, 2.6), (0, 6.2, 6.95, 1.95, 2.3), (0, 7.5, 6.6, 1.75, 2.05)], .9)
	def p(x, y):      # the side photo of the head
		a, b = (257 - x) / 128, (512 - y) / 128
		return 9.46 + .988 * a - .151 * b, 6.5 + .151 * a + .988 * b
	with r.fine((-3.1, 5.5, 1.5), (3.1, 11.5, 9.3), .04):
		# the head hangs: a flat forehead between raised eyes, a waist, then the huge square muzzle that drapes over the lower jaw
		r.profile([p(*a) for a in ((480, 215), (400, 275), (345, 320), (315, 390), (298, 455), (272, 520), (256, 575), (225, 640), (195, 700), (175, 760), (150, 810), (122, 835), (115, 858), (120, 890), (145, 945), (175, 980), (215, 1003), (280, 1008),
			(340, 1000), (400, 985), (460, 950), (510, 915), (545, 860), (570, 805), (620, 780), (680, 760), (710, 600), (690, 400), (600, 250))],
			[(*p(x, y), w) for x, y, w in ((330, 450, 1.5), (400, 350, 1.4), (500, 450, 1.8), (270, 600, 1.05), (230, 700, 1.1), (200, 800, 1.4), (170, 900, 1.5), (220, 950, 1.5), (260, 850, 1.5), (330, 900, 1.2), (400, 850, 1.35), (500, 800, 1.5), (450, 650, 1.9),
			(350, 650, 1.4), (600, 600, 1.85), (620, 400, 1.75), (310, 960, 1.15), (560, 760, 1.45), (130, 850, 1.1), (298, 720, 1.1), (300, 560, 1.34), (285, 500, 1.3))], k=.3, round_=.9, most=.95)
		r.lump((0, *p(655, 765)), (1.2, .55, .5), k=.3)      # the fold of the throat
		r.lump((.85, *p(215, 890)), (.72, .6, .85), (-8, 0, 0), .4, True)           # upper lip, swollen over the tusks
		r.lump((.52, *p(142, 822)), (.4, .36, .34), (-25, 0, 0), .2, True)           # the nostrils stand up from the nose
		r.loft([(.5, 8.85, 6.7, .36, .4), (.8, 9.0, 6.62, .44, .5), (.98, 9.06, 6.5, .42, .5)], .65, True)   # the eyes stand up like knobs
		r.lump((.55, *p(118, 815)), (.1, .24, .2), (-35, 0, 12), .07, True, dig=True)
		r.lump((.98, 9.12, 6.82), (.46, .44, .36), (0, 12, 0), .4, True)      # round brow over each
		r.lids((1.32, 9.46, 6.5), .24, (.82, .56, .08), tilt=-8, open=.6, heavy=1.1, bags=1, socket=0, back=.66)
		# small round ears, set high and back
		r.loft([(1.1, 8.25, 7.5, .26, .26), (1.3, 8.2, 7.95, .2, .2)], .2, True)
		r.lump((1.42, 8.2, 8.25), (.36, .19, .42), (0, 18, -25), .12, True)
		r.lump((1.47, 8.36, 8.27), (.23, .14, .29), (0, 18, -25), .06, True, dig=True)
		for q in (.36,):   # the fold behind the jaw and under the throat
			r.groove([(7.0 - q, 7.6 - q), (6.75 - q, 6.3), (6.75 - q, 5.0), (7.05 - q, 4.0)], .1, side=True, k=.3, near=9, out=.5)
		r.groove([p(282, 585), p(286, 650), p(287, 720), p(300, 785)], .08, side=True, k=.16)      # the crease from the eye down to the corner of the mouth
		r.dent(lambda P: -.028 * (1 - np.abs(np.sin(P[:, 1] * 5.5 - P[:, 2] * 2 + .8 * np.sin(P[:, 2] * 3)))) ** 4 * sm(-P[:, 1], -9.3, -8.7) * sm(P[:, 1], 7.9, 8.3) * (1 - sm(P[:, 2], 4.0, 4.6)) * sm(np.abs(P[:, 0]), .6, 1.0))
		r.mouth([p(301, 790), p(301, 845), p(291, 905), p(279, 960), p(262, 1045)], gape=26, up=.24, down=.24, inset=.2, back=.4, bow=((0, 0), (.8, .05), (1.4, -.08)),
			teeth=[(.66, .62, .62, .15, True), (.7, .2, .4, .09, True), (.62, .6, .3, .12, False), (.66, .2, .22, .07, False)], tip=.6)
	# legs like posts, four toes spread flat
	r.loft([(1.75, 3.5, 5.0, 1.15, 1.5), (1.85, 3.6, 3.5, .95, 1.1), (1.8, 3.65, 2.3, .74, .8), (1.78, 3.7, 1.2, .68, .72), (1.78, 3.85, .55, .78, .88)], .5, True)
	r.loft([(1.7, -4, 5, 1.17, 1.65), (1.85, -4.8, 3.7, 1.05, 1.62), (1.8, -5.37, 2.4, .74, .88), (1.78, -5.47, 1.3, .66, .72), (1.78, -5.27, .55, .78, .88)], 0.85, True)
	for y in (4.35, -4.77):
		toes(r, 1.78, y, .36, 4, .58, (.25, .36, .34), k=.1, fan=16)
		with r.on("hoof"):
			for i in range(4):
				q = i / 3 * 2 - 1
				r.lump((1.78 + q * .62, y + .27 - abs(q) * .24, .22), (.17, .16, .2), (0, 0, -q * 20), .03, True)
	for z_, a in ((1.9, .0), (1.5, .4), (1.1, .9)):
		r.dent(lambda P, z_=z_, a=a: -.05 * np.exp(-((P[:, 2] - z_ - .12 * np.sin(P[:, 0] * 2 + a)) / .05) ** 2) * sm(np.abs(P[:, 0]), .7, 1))
	# tail: short, flat, with a bristled end
	r.loft([(0, -6.1, 7.6, .4, .3), (0, -6.75, 6.6, .32, .2), (0, -6.95, 5.4, .24, .14), (0, -6.95, 4.8, .17, .09)], .25)
	for i in range(9):
		q = i / 8 * 2 - 1
		r.card([(q * .2, -7.02, 5.1), (q * .28, -7.12, 4.6), (q * .3, -7.1, 4.0)], .22, (0, -1, 0))
	r.most = dict(head=10000, hoof=700)
	return r, 10, 4.4, 5200, (0, 8.8, 5.5), 8.4


def anaconda():
	r = Rough((-2.1, -10.2, -0.1), (2.1, 8.1, 1.9), 0.05)
	# lying flat from nose to tail, in easy curves; thickest in the middle, a slim neck, the tail running out to a point
	s = np.linspace(0, 1, 40)
	y = 6.2 - 15.6 * s
	x = 1.15 * np.sin(s * math.tau * 1.85) * sm(s, 0, .22) * (1 - .35 * sm(s, .8, 1))
	rad = np.interp(s, (0, .06, .18, .34, .55, .74, .9, 1), (.3, .33, .45, .58, .6, .43, .2, .05))
	r.loft([(a, b, .94 * c + .0, c, c) for a, b, c in zip(x, y, rad)], .1, n=150)
	r.dent(lambda P: .035 * np.exp(-(P[:, 2] / .12) ** 2))     # settles on the ground
	with r.fine((-.75, 5.3, -.08), (.75, 8.0, 1.25), .016):
		# a long flat wedge: broad at the jaws, eyes high and forward, blunt snout
		r.loft([(0, 5.5, .34, .31, .31), (0, 6.0, .36, .33, .32), (0, 6.4, .4, .41, .34), (0, 6.75, .43, .41, .33), (0, 7.12, .445, .32, .285), (0, 7.42, .43, .24, .225), (0, 7.58, .42, .185, .17)], .06, sq=2.35)
		r.lump((.24, 6.5, .33), (.2, .5, .22), (0, 0, 6), .12, True)               # the swell of the jaw muscles
		r.loft([(.1, 7.42, .575, .03, .025), (.17, 7.22, .64, .04, .03), (.2, 7.0, .665, .04, .03), (.19, 6.75, .665, .03, .03)], .08, True)   # brow
		r.loft([(.3, 7.0, .55, .03, .03), (.36, 6.7, .5, .035, .035), (.39, 6.35, .44, .03, .03)], .06, True)
		r.lids((.25, 7.13, .58), .078, (.86, .28, .42), tilt=0, open=.9, heavy=.5, socket=.45, bags=0, fold=False, back=.3)
		r.ball(r.snap((.09, 7.72, .55), 12)[0], .022, .02, dig=True)
		r.plates(lambda P: sm(P[:, 1], 5.5, 5.8) * (1 - sm(P[:, 1], 7.6, 7.8)), lambda P: np.interp(P[:, 1], (6.0, 6.8, 7.4), (.1, .12, .15)), deep=.006, line=.018)
		r.mouth([(6.52, .3), (6.9, .31), (7.3, .335), (7.95, .37)], gape=26, up=.085, down=.075, inset=.06, back=.35, tongue=0, teeth=[(.8, .6, .07, .017, False), (.66, .72, .055, .015, False), (.72, .66, .055, .015, True)])
	r.strand([(0, 7.0, .29), (0, 7.3, .31), (0, 7.5, .33)], [.03, .028, .022], "tongue_j", 6, .5, up=(0, 0, 1), n=4)
	for sx in (1, -1):
		r.strand([(0, 7.44, .325), (.03 * sx, 7.56, .335), (.055 * sx, 7.64, .34)], [.016, .013, .004], "tongue_j", 5, .6, up=(0, 0, 1), n=4)
	r.whole = True
	r.most = dict(head=7000)
	return r, 1, 1, 8000, (0, 6.95, .42), 2.1


def cat_legs(r, x, yf, yr, zf, zr, rump, w=1.0, own=None):
	"""The four legs of a big cat, standing. The back of each hind leg runs straight down from `rump`, where the body ends."""
	r.loft([(x * .87, yf, zf, .95 * w, 1.8 * w), (x, yf, zf * .74, .88 * w, 1.25 * w), (x, yf - .2, zf * .53, .7 * w, .88 * w), (x * .97, yf - .1, zf * .3, .54 * w, .6 * w), (x * .97, yf, zf * .16, .57 * w, .6 * w), (x * .97, yf + .4, .58, .72 * w, .95 * w)], .5, True)
	hind = [(x * .8, yr, zr, 1.1 * w, 2.1 * w), (x, yr + .3, zr * .77, 1.0 * w, 1.75 * w), (x, yr - .2, zr * .56, .7 * w, 1.0 * w), (x * .97, yr - 1.2, zr * .38, .44 * w, .6 * w), (x * .97, yr - 1.1, zr * .23, .45 * w, .48 * w), (x * .97, yr - .8, .9, .53 * w, .57 * w), (x * .97, yr - .3, .55, .68 * w, .88 * w)]
	d = rump + .25 - (yr - 1.2 - .6 * w)
	for i, (a, y, z, e, h) in enumerate(hind):
		if i < 3:
			u = (zr - z) / (zr * .62)
			front, back = y + h + d * (.25 + .75 * u), rump + .05 + .2 * u + (.8 if i == 0 else 0)
			y, h = (front + back) / 2, (front - back) / 2
			hind[i] = (a, y, z, e, h)
		else:
			hind[i] = (a, y + d, z, e, h)
	if own:
		foot = own[-1][1] + .7
		r.loft(own, .6, True)
	else:
		foot = yr + .4 + d
		r.loft(hind, .75, True)
	for y in (yf + 1.15, foot):
		toes(r, x * .97, y, .42, 4, .5 * w, (.25 * w, .48, .4), k=.08, fan=10)


def cup(r, root, tip, w, th):
	"""A cat's ear: broad where it grows out of the head, a rounded tip, hollow in front."""
	a, b = np.array(root, float), np.array(tip, float)
	at = lambda t, o=0: a + (b - a) * t + np.array((0, o, 0))
	r.loft([(*at(0), w * .9, th * 1.5), (*at(.35), w * 1.05, th * 1.2), (*at(.7), w * .98, th), (*at(.88), w * .74, th * .8)], th * 1.2, True)
	r.loft([(*at(.3, th * 1.35), w * .62, th * 1.1), (*at(.58, th * 1.1), w * .7, th * .9), (*at(.8, th * .85), w * .5, th * .55)], th * .5, True, dig=True)


def jaguar():
	r = Rough((-4, -14.6, -0.3), (4, 12.3, 12.6), 0.1)
	# the heaviest built of the spotted cats: deep chest, thick neck, short strong legs, belly hanging a little
	r.loft([(0, -6.6, 7.2, 1.35, 1.7), (0, -5.0, 7.1, 1.85, 2.45), (0, -2.0, 6.5, 2.1, 3.1), (0, 1.3, 6.45, 2.15, 3.2), (0, 4.0, 6.75, 2.0, 3.05), (0, 5.4, 7.2, 1.65, 2.4)], .5)
	r.lump((.75, 4.0, 9.2), (.6, 1.5, .8), k=.8, mirror=True)        # shoulder blades
	r.loft([(0, 4.6, 7.5, 1.75, 2.35), (0, 6.6, 7.75, 1.6, 2.15), (0, 7.9, 7.75, 1.5, 1.9)], .9)
	cat_legs(r, 1.55, 4.1, -4.6, 6.5, 6.6, -8.3, 1.08)
	r.loft([(0, -7.3, 7.6, .48, .5), (0, -8.5, 6.4, .34, .34), (0, -9.7, 4.9, .29, .29), (0, -11.2, 4.1, .27, .27), (0, -12.8, 4.3, .25, .25), (0, -13.8, 5.0, .17, .17)], .45)
	p = lambda x, y: (11.5 - (x - 80) / 135, 6.35 - (y - 712) / 135)      # points read off the side photo of the head; the lines are the ones Alex drew on it
	with r.fine((-2.9, 6.9, 4.4), (2.9, 12.1, 10.9), .042):
		r.profile([p(*a) for a in ((82, 695), (95, 655), (115, 610), (138, 560), (155, 505), (164, 460), (176, 420), (202, 380), (240, 335), (290, 295), (345, 262), (410, 240), (455, 252), (500, 300), (545, 390), (572, 490), (572, 590),
			(530, 662), (485, 703), (440, 748), (400, 795), (360, 845), (312, 866), (275, 884), (238, 880), (202, 862), (180, 838), (176, 822), (150, 800), (128, 774), (102, 746), (84, 722))],
			[(*p(x, y), w) for x, y, w in ((480, 360, 1.66), (445, 440, 1.8), (400, 510, 1.8), (352, 570, 1.68), (345, 620, 1.62), (362, 675, 1.42), (405, 738, 1.2), (425, 630, 1.76), (480, 630, 1.66), (430, 690, 1.48), (510, 560, 1.78), (440, 290, 1.46), (380, 300, 1.36), (345, 790, .98),      # the cheek, full behind the line Alex drew
			(415, 365, 1.42), (365, 440, 1.4), (318, 500, 1.24), (270, 560, 1.0), (262, 620, .98), (276, 680, .95), (312, 742, .9), (270, 400, 1.06), (252, 520, .78), (190, 480, .6), (190, 560, .6), (200, 650, .84), (140, 620, .5), (110, 680, .46), (130, 740, .58), (200, 740, .86), (280, 760, .96), (200, 840, .54), (280, 845, .68), (95, 710, .4))], k=.15, round_=.7, most=.95)
		# the bridge of the nose: a broad flat band with clear edges from the brow to the nose, the face falling away beside it
		r.lump((.84, *p(190, 612)), (.13, .36, .4), (-25, 0, 12), .5, True, dig=True)
		r.loft([(0, *p(204, 455), .34, .3), (0, *p(186, 510), .4, .31), (0, *p(172, 565), .44, .31), (0, *p(150, 618), .45, .3), (0, *p(130, 668), .42, .27)], .07, sq=3.4)
		r.lump((.43, *p(185, 765)), (.46, .52, .44), (30, 0, -8), .22, True)       # whisker pads, leaning back under the nose
		r.loft([(.36, *p(210, 462), .08, .08), (.72, *p(236, 456), .12, .1), (1.02, *p(272, 466), .1, .09), (1.24, *p(315, 490), .05, .05)], .4, True)   # brow
		r.groove([p(*a) for a in ((440, 385), (396, 452), (346, 506), (300, 562), (293, 613), (304, 658), (338, 728), (385, 785))], .1, side=True, k=.22, out=.5)     # where the cheek rises
		r.lids((.71, *p(243, 522)), .25, (.48, .87, .06), tilt=12, open=.62, heavy=1.2, bags=1, socket=.65, back=.52)
		eye_ridge(r, (.71, *p(243, 522)), (.48, .87), .4, .32, (165, -50), (.05, .115), .08)
		face_lines(r, p(0, 522)[1], 9.2, [((-.12, -.35, -.7, -1.1, -1.35, -1.9, -2.1), (.5, .5, .66, .9, .95, .88, .6), .07)], (.36, 1.1, .2, .85, .4, .08))
		r.lump((0, *p(225, 855)), (.5, .4, .26), (25, 0, 0), .18)                         # chin
		r.groove([(0, p(0, 776)[1]), (0, p(0, 822)[1])], .03, k=.05, near=1)
		r.groove([(0, p(0, 824)[1]), (.32, p(0, 838)[1]), (.66, p(0, 834)[1]), (.92, p(0, 815)[1])], .04, k=.05, mirror=True, near=1.6)
		leaf(r, (1.3, *p(312, 385)), (2.3, *p(284, 296)), (.42, .53, .6, .62, .58, .45, .13), .16, 34, .5, bend=.1, k=.2)      # short and round, set wide
		r.mouth([p(345, 800), p(285, 828), p(220, 832), p(70, 815)], gape=30, up=.2, down=.2, inset=.13, bow=((0, .04), (.33, -.12), (.66, -.05), (.92, .12)),
			teeth=[(.42, .7, .3, .08, False), (.48, .56, .22, .07, True)], tip=.55)
		nose = nose_pad(r, p(0, 697)[1], .68, .85, 10.2)
	n0 = len(r.cards)
	e0, t0, l0, a0 = np.array((.71, *p(243, 522))), p(95, 725), p(0, 832)[1], p(300, 345)
	def bare(P):
		eye = np.linalg.norm(P - e0, axis=1) < .33
		tip = (P[:, 1] > t0[0] - 1) & nose(P)
		return eye | tip | ((P[:, 1] > 10) & (np.abs(P[:, 2] - l0) < .09)) | ((P[:, 0] > 1.15) & (np.hypot(P[:, 1] - a0[0], P[:, 2] - a0[1] - .1) < .8) & (P[:, 1] > a0[0] - .22))
	pelt(r, lambda P: (P[:, 1] > 7.1) & (P[:, 2] > 4.65), bare, np.array((0, 12.5, l0)), lambda P: P[:, 1] > -13.6, lip=np.array((0, p(178, 0)[0], l0)), count=960, face=1700, clear=.3, pads=(10.2, p(0, 730)[1]), brow=(.71, *p(243, 522)))
	mirrored(r, n0)
	r.light = 3.2
	r.most = dict(head=6500, nose=1600)
	return r, 10, 3.7, 5000, (0, 9.6, 7.5), 6.8


def hoof(r, x, y, w, l, h):
	"""One round hard hoof."""
	with r.on("hoof"):
		r.loft([(x, y - l * .1, h, w * .78, l * .78), (x, y, h * .45, w * .92, l * .92), (x, y + l * .1, -.05, w * 1.02, l * 1.04)], .03, True)


def zebra():
	r = Rough((-3.2, -7.9, -0.3), (3.2, 9.7, 13.8), 0.085)
	# a stocky pony: round belly, level back with a high round rump, strong arched neck
	r.loft([(0, -5.45, 7.6, .8, 1.05), (0, -4.75, 7.75, 1.25, 1.55), (0, -3.6, 7.78, 1.75, 2.1), (0, -1.6, 7.4, 2.0, 2.45), (0, .8, 7.2, 2.1, 2.65), (0, 2.9, 7.5, 1.8, 2.5), (0, 4.3, 7.6, 1.4, 2.0)], .4)
	r.lump((.75, -3.3, 8.5), (1.05, 1.9, 1.25), (15, 0, 0), 1.2, True)     # the round rump, falling smoothly to the tail
	r.lump((.75, 4.2, 6.9), (.75, .9, 1.0), k=.6, mirror=True)      # chest muscles
	r.loft([(0, 3.1, 8.5, 1.25, 2.0), (0, 4.4, 9.5, .95, 1.8), (0, 5.3, 10.6, .7, 1.42), (0, 5.85, 11.15, .62, 1.1)], .7)
	# the head is laid out along its straight front line: t down the face from the poll, o back into the head from it
	h = lambda t, o: (6.49 + .63 * t - .78 * o, 12.2 - .78 * t - .63 * o)
	R_ = lambda t, w, d, o=0: (0, *h(t, d + o), w, d)
	with r.fine((-2.1, 4.9, 7.3), (2.1, 9.5, 14.1), .032):
		# forehead and nose one straight line, a very deep jaw, a big square muzzle
		r.loft([R_(-.15, .6, .66, .14), R_(.5, .78, .95), R_(1.2, .82, 1.1), R_(1.9, .68, 1.06), R_(2.6, .5, .85), R_(3.15, .46, .7), R_(3.65, .53, .68, .04), R_(4.0, .54, .54, .2)], .22, sq=2.5)
		r.lump((.42, *h(1.5, 1.42)), (.38, 1.06, 1.06), (0, 0, 0), .25, True)          # the big flat disc of the cheek
		r.loft([(0, *h(1.8, 1.72), .52, .62), (0, *h(2.5, 1.45), .43, .5), (0, *h(3.1, 1.3), .38, .42), (0, *h(3.62, 1.36), .38, .42)], .25)   # the jaw, straight to the chin
		r.lump((0, *h(3.9, 1.5)), (.4, .36, .28), (-20, 0, 0), .2)           # lower lip
		r.lump((0, *h(4.06, 1.05)), (.42, .32, .33), (-20, 0, 0), .2)           # the long soft upper lip
		r.loft([(.46, *h(.9, .3), .05, .05), (.7, *h(.95, .34), .1, .09), (.84, *h(1.0, .55), .1, .09), (.78, *h(1.0, .9), .05, .05)], .25, True)       # brow
		r.loft([(.74, *h(1.6, .6), .07, .07), (.58, *h(2.2, .68), .08, .08), (.44, *h(2.8, .72), .04, .04)], .4, True)   # the ridge of the cheekbone
		r.lump((.36, *h(3.98, .4)), (.25, .32, .36), (-25, 0, 0), .15, True)     # wide nostrils
		r.lump((.52, *h(4.08, .3)), (.13, .2, .26), (-32, 0, -30), .05, True, dig=True)
		r.lids((.88, *h(1.22, .44)), .2, (.93, .36, 0), tilt=-20, open=.64, heavy=1.35, bags=2, socket=.95)
		# ears: broad and rounded, standing up and out
		r.loft([(.48, 5.75, 11.85, .26, .24), (.78, 5.6, 12.5, .37, .2), (1.08, 5.47, 13.1, .38, .15), (1.3, 5.38, 13.52, .17, .08)], .12, True)
		r.loft([(.76, 5.79, 12.45, .23, .12), (1.06, 5.63, 13.05, .25, .1)], .06, True, dig=True)
		r.mouth([h(3.26, 1.42), h(3.6, 1.4), h(3.9, 1.38), h(4.9, 1.32)], gape=18, up=.1, down=.09, inset=.09, back=.35, teeth=[(.5, .2, .07, .05, True), (.48, .45, .07, .05, True), (.5, .2, .07, .05, False), (.48, .43, .07, .05, False)], tip=.4)
	# legs: broad forearm and gaskin, flat knees, slim cannons
	r.loft([(1.05, 3.5, 7.0, .8, 1.35), (1.15, 3.55, 5.6, .66, .9), (1.1, 3.6, 4.4, .46, .55), (1.05, 3.68, 3.5, .36, .42), (1.04, 3.66, 3.15, .34, .37), (1.03, 3.52, 2.2, .24, .29), (1.03, 3.5, 1.3, .25, .29), (1.03, 3.55, .95, .31, .34), (1.03, 3.72, .6, .28, .33)], .4, True)
	r.loft([(1, -3.91, 7.3, 1, 1.94), (1.2, -4.18, 6, .85, 1.65), (1.12, -4.71, 4.9, .52, 1.11), (1.06, -5.26, 3.95, .34, .54), (1.05, -5.36, 3.5, .33, .44), (1.04, -5.06, 2.4, .25, .31), (1.03, -4.91, 1.35, .26, .3), (1.03, -4.86, .95, .32, .35), (1.03, -4.66, .6, .29, .34)], .4, True)
	hoof(r, 1.03, 3.84, .36, .44, .52)
	hoof(r, 1.03, -4.54, .36, .44, .52)
	# the mane: a stiff upright brush from between the ears to the withers
	n = 120
	for i in range(n):
		t = i / (n - 1)
		y, z = np.interp(t, (0, .1, .3, .6, 1), (6.6, 6.2, 5.2, 3.8, 2.2)), np.interp(t, (0, .1, .3, .6, 1), (12.6, 12.8, 12.6, 11.9, 10.9))
		o = np.array(np.interp(t, (0, .15, .4, 1), (.35, 0, -.45, -.4)))
		d = np.array((0, float(o), 1.0))
		d /= np.linalg.norm(d)
		c = r.parts["head"] if y > 5.3 else r.c
		s = np.linspace(0, 3.5, 200)
		P = np.array((0, y, z)) + d * .9 - s[:, None] * d
		v = map_coordinates(c.d, ((P - c.lo) / c.step).T, order=1, mode="nearest")
		k = np.nonzero(v < 0)[0]
		if not len(k):
			continue
		p = P[k[0]] - d * .05
		L = np.interp(t, (0, .08, .3, .7, 1), (.65, .95, 1.05, .85, .3)) * (.9 + .2 * r.rng.random())
		x = (.08 + .1 * (t < .12)) * (i % 3 - 1)
		r.card([p + (x, 0, 0), p + d * L * .5 + (x * 1.3, -.02, 0), p + d * L + (x * 1.5, -.07, 0)], .5, (1 if i % 2 else -1, -.25, .25))
	# tail: thin, then a long switch of hair
	r.loft([(0, -5.1, 8.35, .34, .32), (0, -5.85, 8.0, .24, .24), (0, -6.35, 7.2, .16, .16), (0, -6.5, 6.3, .12, .12), (0, -6.55, 5.6, .09, .09)], .45)
	for i in range(22):
		a = math.tau * i / 22
		q = np.array((math.cos(a), math.sin(a), 0))
		z = 6.9 - .9 * (i % 3) / 2
		r.card([(.08 * q[0], -6.5 + .08 * q[1], z), (.26 * q[0], -6.6 + .26 * q[1], z - 1.1), (.24 * q[0], -6.62 + .24 * q[1], z - 2.2), (.1 * q[0], -6.6 + .1 * q[1], z - 3.1)], .34, q)
	r.most = dict(head=7000, hoof=500)
	return r, 10.6, 5.1, 6800, (0, 7.3, 10.6), 6.2


def gazelle():
	r = Rough((-2.4, -7.0, -0.3), (2.4, 10.8, 17.2), 0.075)
	# light and fine: a short deep body tucked up at the flank, long thin legs, a slim upright neck
	q = lambda x, y: (3.6 + (x - 585) / 44, (722 - y) / 44)      # points read off the photo of the whole animal from the side; the throat and the nape are the lines Alex drew
	r.profile([q(*a) for a in ((222, 275), (240, 262), (275, 247), (310, 235), (345, 230), (400, 236), (450, 248), (500, 261), (550, 268), (590, 270), (630, 276), (652, 276), (670, 262), (682, 240), (690, 217), (698, 196), (710, 178), (728, 166), (750, 180), (755, 215), (752, 250),
		(753, 266), (745, 300), (738, 325), (732, 350), (720, 373), (700, 394), (675, 411), (645, 424), (610, 433), (570, 440), (530, 436), (480, 425), (430, 412), (385, 398), (350, 387), (300, 380), (260, 368), (235, 345), (222, 310))],
		[(*q(x, y), w) for x, y, w in ((240, 300, .8), (300, 290, 1.12), (400, 310, 1.28), (500, 340, 1.35), (580, 350, 1.25), (640, 350, 1.05), (685, 350, .84), (670, 290, .66), (700, 280, .6), (712, 220, .5), (738, 260, .44), (725, 340, .62), (600, 420, .8), (400, 395, .75), (540, 275, .7), (350, 245, .7))], k=.3, round_=.9, most=1.3)
	r.lump((.62, -2.5, 9.6), (.62, 1.1, 1.0), k=.5, mirror=True)
	r.lump((.66, 3.2, 8.4), (.58, .95, 1.5), (14, 0, 0), .5, True)
	p = lambda x, y: (8.3 + (x - 838) / 61, 12.0 - (y - 187) / 61)
	with r.fine((-1.9, 6.2, 9.65), (1.9, 10.7, 14.3), .025):
		# a small wedge: flat forehead, big eyes set wide, a straight nose down to a fine muzzle
		r.profile([p(*a) for a in ((760, 138), (790, 128), (822, 132), (845, 148), (865, 172), (885, 192), (905, 205), (925, 218), (940, 234), (950, 243), (953, 252), (949, 265), (940, 275), (930, 289), (915, 297), (900, 298),
			(888, 293), (860, 291), (825, 292), (795, 285), (770, 265), (750, 230), (742, 190), (745, 155))],
			[(*p(x, y), w) for x, y, w in ((838, 187, .68), (790, 190, .64), (862, 165, .42), (820, 145, .46), (780, 145, .44), (840, 240, .5), (780, 240, .52), (880, 220, .41), (915, 235, .31), (900, 265, .29), (940, 255, .27), (925, 285, .22), (860, 280, .34), (760, 190, .5))], k=.28, round_=.85, most=.5)
		r.lump((.15, *p(943, 250)), (.13, .14, .14), k=.1, mirror=True)
		r.lump((.19, *p(949, 252)), (.045, .11, .06), (-10, 30, -30), .03, True, dig=True)
		r.groove([(0, p(0, 260)[1]), (0, p(0, 273)[1])], .02, k=.03, near=.7)
		r.lids((.7, *p(838, 187)), .2, (.92, .38, .03), tilt=-14, open=.76, heavy=1.1, bags=1, socket=.9)
		# one ridge arches over the eye and runs on down in front of it, as in Alex's drawing; the gland lies under it
		rim = curve(np.array([(8.3 + a, 12.0 + b, 0) for a, b in ((-.42, .24), (-.24, .36), (0, .42), (.25, .36), (.45, .17), (.66, -.08), (.86, -.34), (1.0, -.62))]), 26)
		rim = np.array([h for h in (r.ray((3, a, b), (-1, 0, 0), 3) for a, b, _ in rim) if h is not None])
		for m in (1, -1):
			r.c.tube(rim * (m, 1, 1), np.interp(np.linspace(0, 1, len(rim)), (0, .2, .5, .8, 1), (.03, .1, .11, .085, .02)), .09, n=70)
		r.groove([p(858, 205), p(868, 219), p(880, 233)], .02, side=True, k=.12, out=.5)
		# ears: long pointed leaves, out and up behind the horns
		r.loft([(.48, 7.2, 12.45, .2, .2), (.8, 7.12, 12.95, .36, .24), (1.08, 7.15, 13.5, .36, .22), (1.34, 7.22, 14.15, .07, .06)], .1, True)
		r.loft([(.76, 7.32, 12.9, .19, .1), (1.04, 7.34, 13.42, .2, .08)], .05, True, dig=True)
		r.mouth([p(895, 271), p(912, 275), p(928, 278), p(970, 283)], gape=18, up=.065, down=.06, inset=.06, teeth=[(.44, .5, .04, .028, True)], tip=.35)
	# horns: close together, ringed, sweeping up and back, the smooth tips turned forward
	with r.on("dark", ((-1.2, 5.6, 12.35), (1.2, 8.7, 17.1), .03)):
		r.loft([(.24, 8, 12.65, .21, .23), (.3, 7.82, 13.4, .2, .22), (.42, 7.45, 14.35, .17, .18), (.56, 6.95, 15.35, .13, .14), (.64, 6.7, 16.05, .085, .09), (.66, 6.72, 16.75, .03, .03)], .02, True)
		r.dent(lambda P: .05 * (np.abs(np.sin((P[:, 2] * .94 - P[:, 1] * .34) * 9.5)) ** .6 - .6) * (1 - sm(P[:, 2], 15.25, 15.75)))
	# legs, thin as sticks, with clear knees and hocks
	r.loft([(.72, 3.4, 7.8, .5, .95), (.74, 3.5, 6.5, .38, .5), (.7, 3.6, 5.3, .27, .32), (.68, 3.7, 4.5, .22, .26), (.67, 3.7, 4.15, .22, .25), (.66, 3.62, 3.4, .15, .18), (.66, 3.58, 1.5, .14, .17), (.66, 3.6, 1.0, .18, .2), (.66, 3.74, .55, .16, .19)], .25, True)
	r.loft([(.72, -2.7, 8.6, .68, 1.2), (.8, -2.9, 7.0, .58, .86), (.74, -3.5, 5.7, .32, .48), (.7, -4.1, 4.75, .2, .32), (.69, -4.2, 4.3, .2, .27), (.68, -4.05, 3.3, .145, .18), (.67, -3.9, 1.5, .14, .17), (.67, -3.87, 1.0, .18, .2), (.67, -3.71, .55, .16, .19)], .25, True)
	hooves(r, .66, 3.84, .105, .3, .45, .1)
	hooves(r, .67, -3.61, .105, .3, .45, .1)
	# tail, always flicking: a short dark brush
	r.loft([(0, -4.3, 10.2, .16, .16), (0, -4.85, 9.8, .1, .1), (0, -5.35, 9.2, .07, .07)], .2)
	for i in range(16):
		a = math.tau * i / 16
		q = np.array((math.cos(a), .5 * math.sin(a), .8 * math.sin(a)))
		r.card([np.array((0, -4.75, 9.92)) + q * .06, np.array((0, -5.35, 9.25)) + q * .14, np.array((0, -5.75, 8.5)) + q * .05], .24, q + (0, 0, .01))
	r.most = dict(head=7000, hoof=500, dark=2600)
	return r, 10.9, 3.75, 6000, (0, 8.4, 11.75), 5.4


def hyena():
	r = Rough((-3.3, -8.3, -0.3), (3.3, 10.1, 12.9), 0.085)
	# high strong shoulders and a long thick neck, the back falling away to low hindquarters
	r.loft([(0, -4.6, 5.9, 1.1, 1.4), (0, -3.4, 6.2, 1.55, 1.9), (0, -1.6, 6.5, 1.65, 2.1), (0, .4, 6.95, 1.7, 2.4), (0, 2.0, 7.3, 1.55, 2.45), (0, 2.9, 7.6, 1.25, 1.95)], .4)
	r.lump((.6, 1.5, 8.9), (.7, 1.2, 1.0), k=.7, mirror=True)
	r.loft([(0, 1.7, 8.1, 1.3, 1.9), (0, 3.5, 8.65, 1.12, 1.5), (0, 4.9, 9.18, 1.05, 1.36), (0, 5.7, 9.4, 1.0, 1.28)], .7)
	# the head, measured on the photo from the side: the nose bridge climbs at a slant to the eyes, steps up at the brow and slants
	# on to the crown; short chin, and cheeks that run in a straight line from the ears in to the muzzle
	d, h = 1.0, .3
	at = lambda L: [(q[0], q[1] + d, q[2] + h, *q[3:]) for q in L]
	up = lambda L: [(x, z + h) for x, z in L]
	a1 = lambda x, y, z: (x, y + d, z + h)
	p = lambda x, y: (8.95 - (x - 130) / 165, 8.5 - (y - 640) / 165)      # points read off the side photo of the head
	with r.fine((-2.1, 4.6, 6.7), (2.1, 9.8, 12.4), .034):
		r.profile([p(*a) for a in ((632, 263), (572, 266), (512, 273), (462, 290), (422, 313), (382, 346), (342, 383), (307, 428), (280, 468), (262, 503), (247, 528), (217, 558), (182, 588), (147, 618), (134, 636), (142, 660), (160, 683), (182, 706), (212, 725), (262, 735), (312, 730), (382, 714), (452, 693), (512, 671), (562, 653), (632, 650), (732, 668), (802, 640), (822, 458), (802, 303), (732, 268))],
			[(*p(x, y), w) for x, y, w in ((600, 300, 1.08), (600, 430, 1.36), (600, 560, 1.22), (600, 640, .95), (480, 310, .9), (480, 400, 1.27), (480, 520, 1.24), (480, 640, .84), (380, 380, .96), (380, 470, 1.02), (380, 560, .96),
			(380, 680, .66), (300, 450, .74), (300, 510, .68), (300, 580, .6), (300, 680, .56), (240, 570, .42), (220, 640, .48), (220, 700, .44), (160, 640, .34), (165, 605, .3), (720, 400, 1.22), (720, 600, 1.1))], k=.15)
		r.lump((.24, *p(225, 672)), (.3, .42, .28), (-5, 0, -6), .2, True)
		r.loft([(.2, *p(285, 480), .07, .07), (.4, *p(304, 462), .12, .1), (.64, *p(340, 458), .11, .1), (.85, *p(392, 478), .06, .06)], .26, True)   # brow
		r.lids((.59, *p(334, 506)), .175, (.52, .85, .06), tilt=10, open=.62, heavy=1.35, bags=2, socket=.75, back=.55)
		# the ridge that wraps the eye: from the inner corner over the top and round the outer edge to below it
		e, f = np.array((.59, *p(334, 506))), np.array((.85, -.52, 0))
		R = r.snap(np.array([e + f * .32 * math.cos(a) + np.array((0, 0, .26 * math.sin(a))) for a in np.radians(np.linspace(168, -62, 15))]), 12)
		for sx in (1, -1):
			r.c.tube(R * (sx, 1, 1), np.array([.05 + .045 * math.sin(math.pi * t) for t in np.linspace(.08, .92, 15)]), .05)
		for x in (.13, .3):
			r.groove(up([(x, 10.3), (x * .7, 10.0), (x * 1.1, 9.7)]), .03, k=.06, mirror=True, near=2)   # the worried creases of the forehead
		r.groove(up([(0, 8.05), (0, 7.85)]), .024, k=.04, near=.8)
		# ears: big and round
		cup(r, (.96, *p(562, 385)), (1.58, *p(508, 208)), .6, .15)
		r.mouth([p(365, 655), p(330, 682), p(280, 702), p(120, 700)], tip=.56)
	with r.on("nose", ((-.7, 8.1, 7.9), (.7, 9.5, 9.3), .022)):   # round and blunt, as wide as the muzzle, the nostrils open to the front
		r.loft([(0, *p(172, 606), .3, .1), (0, *p(150, 628), .35, .16), (0, *p(150, 660), .27, .14), (0, *p(166, 684), .12, .09)], .05, sq=2.5)
		r.lump((.19, *p(126, 650)), (.1, .1, .08), (0, 20, 0), .03, True, dig=True)
	# legs: long in front, crouched and shorter behind, big four-toed feet
	r.loft([(.95, 1.7, 7.2, .74, 1.45), (1.08, 1.75, 5.6, .6, .9), (1.05, 1.6, 4.3, .42, .54), (1.0, 1.65, 2.7, .33, .38), (1.0, 1.7, 1.4, .32, .36), (1.0, 2.0, .6, .42, .58)], .4, True)
	# the back leg, read off the side photo: thigh down and forward to the knee, back to a low hock, then forward to the foot
	r.loft([(.85, -4.2, 6.2, .85, 1.4), (1.05, -3.85, 4.9, .84, 1.35), (1.1, -3.4, 3.7, .66, 1.05), (1.07, -3.55, 2.8, .48, .68), (1.04, -4.3, 2.0, .34, .42), (1.03, -4.72, 1.5, .29, .34), (1.02, -4.5, .95, .29, .31), (1.02, -4.2, .58, .35, .4), (1.02, -3.9, .46, .41, .54)], .38, True)
	for y in (2.5, -3.45):
		toes(r, 1.01, y, .33, 4, .31, (.16, .36, .3), k=.05, fan=10)
		claws(r, 1.01, y + .3, .25, 4, .33, .22, .055, drop=.5)
	# tail: short, with a dark brush; a rough upright mane, longest on the neck and the shoulders; a shaggy coat
	r.loft([(0, -5.5, 6.4, .26, .28), (0, -6.0, 5.6, .17, .17), (0, -6.15, 4.6, .11, .11), (0, -6.1, 3.9, .08, .08)], .3)
	n0 = len(r.cards)
	for i in range(12):
		a = math.pi * (i + .5) / 12 - math.pi / 2
		q = np.array((math.cos(a), math.sin(a), 0))
		z = 5.3 - .5 * (i % 3)
		r.card([np.array((0, -6.1, z)) + q * .1, np.array((0, -6.2, z - .9)) + q * .28, np.array((0, -6.15, z - 1.9)) + q * .1], .32, q)
	lie = lambda P, N: np.stack([.1 * P[:, 0], -1 + 0 * P[:, 0], -.7 + 0 * P[:, 0]], 1)
	# a shaggy coat on the body and the neck up to the face, shorter on the legs, fine and close on the face and the lower legs
	plume(r, lambda P: 1. * (P[:, 2] > 4.1) * (P[:, 1] < 5.6) * (P[:, 1] > -5.9), lie, 1.35, .22, 520, .28, .02, hug=.4, rows=3)
	down = lambda P, N: np.stack([0 * P[:, 0], -.35 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1)
	plume(r, lambda P: 1. * (P[:, 2] > 2.4) * (P[:, 2] <= 4.1) * (P[:, 1] > -5.6), down, .75, .15, 190, .19, .02, hug=.5, rows=3)
	plume(r, lambda P: 1. * (P[:, 2] > .55) * (P[:, 2] <= 2.4) * (P[:, 1] > -5.6), down, .45, .1, 260, .13, .01, hug=.5, rows=2)
	with head_of(r):
		def face(P):
			eye = np.linalg.norm(P - (.62, *p(334, 503)), axis=1) > .38
			tip = np.linalg.norm(P - (0, *p(150, 640)), axis=1) > .46
			ear = (P[:, 0] > .8) & (P[:, 2] > 9.9) & (P[:, 1] < 6.8) & (P[:, 1] > 6.36)
			lips = (P[:, 1] > 7.7) & (np.abs(P[:, 2] - 8.14) < .1)
			return 1. * (P[:, 1] > 4.7) * eye * tip * ~ear * ~lips
		plume(r, face, lambda P, N: P - (0, 10.2, 8.5), lambda P: .42 + .7 * sm(-P[:, 1], -7.2, -5.2), lambda P: .085 + .1 * sm(-P[:, 1], -7.2, -5.2), 720, lambda P: .115 + .12 * sm(-P[:, 1], -7.2, -5.2), .0, hug=.3, rows=3)
	mirrored(r, n0)
	for i in range(135):
		t = r.rng.random()
		y = 5.8 - 9.1 * t
		x = .32 * (r.rng.random() * 2 - 1)
		with head_of(r) if y > 5.0 else nullcontext():
			p = r.ray((x, y, 12.2), (0, 0, -1), 6)
		if p is None:
			continue
		L = np.interp(t, (0, .1, .25, .5, 1), (.45, .8, 1.1, 1.0, .5)) * (.8 + .4 * r.rng.random())
		r.card([p - (0, 0, .05), p + np.array((x * .5, -.35, .62)) * L * .6, p + np.array((x * .9, -.85, .78)) * L], .36, (1 if x > 0 else -1, -.3, .5))
	r.light = 2.5
	r.most = dict(head=5000, nose=500)
	return r, 9.9, 4.2, 5600, (0, 7.1, 9.25), 5.4


def king_cobra():
	r = Rough((-1.6, -7.4, -0.1), (1.6, 5.6, 1.7), 0.036)
	# moving along the ground as it mostly does; the neck lifts the head a little. Slender, hardly tapering until the long tail
	s = np.linspace(0, 1, 44)
	y = 3.9 - 11.0 * s
	x = .95 * np.sin(s * math.tau * 2.1) * sm(s, .03, .26) * (1 - .3 * sm(s, .75, 1))
	rad = np.interp(s, (0, .05, .14, .3, .5, .7, .88, 1), (.2, .21, .25, .31, .32, .25, .12, .03))
	up = .42 * (1 - sm(s, .0, .13))
	r.loft([(a, b, .94 * c + d, c * (1 + .22 * float(sm(np.array(e), .02, .06) * (1 - sm(np.array(e), .1, .17)))), c) for a, b, c, d, e in zip(x, y, rad, up, s)], .05, n=170)
	with r.fine((-.5, 3.2, .1), (.5, 5.2, 1.25), .0115):
		# a broad flat-topped head, hardly wider than the neck, short blunt snout, round eyes under a straight brow
		r.loft([(0, 3.7, .64, .21, .2), (0, 4.0, .7, .285, .225), (0, 4.3, .73, .295, .23), (0, 4.55, .735, .24, .21), (0, 4.76, .715, .185, .17), (0, 4.87, .7, .15, .135)], .04, sq=2.6)
		r.lump((.17, 4.15, .66), (.14, .34, .15), (0, 0, 5), .08, True)
		r.loft([(.11, 4.78, .86, .02, .018), (.18, 4.62, .905, .032, .024), (.21, 4.45, .925, .032, .024), (.21, 4.25, .91, .02, .018)], .05, True)
		r.lids((.215, 4.53, .81), .058, (.93, .3, .12), tilt=0, open=.94, heavy=.4, socket=.45, bags=0, fold=False, back=.3)
		r.ball(r.snap((.1, 4.93, .775), 12)[0], .016, .012, dig=True)
		r.plates(lambda P: sm(P[:, 1], 3.75, 3.95) * sm(P[:, 2], .6, .66), lambda P: np.interp(P[:, 1], (3.8, 4.1, 4.5, 4.8), (.085, .13, .15, .12)), deep=.011, line=.016)
		r.mouth([(4.13, .62), (4.4, .6), (4.65, .61), (5.1, .645)], gape=28, up=.06, down=.055, inset=.042, back=.35, tongue=0, teeth=[(.84, .5, .075, .012, False)])
	r.strand([(0, 4.4, .59), (0, 4.6, .6), (0, 4.72, .61)], [.022, .02, .015], "tongue_j", 6, .5, up=(0, 0, 1), n=4)
	for sx in (1, -1):
		r.strand([(0, 4.69, .608), (.02 * sx, 4.77, .613), (.035 * sx, 4.83, .617)], [.011, .009, .003], "tongue_j", 5, .6, up=(0, 0, 1), n=4)
	r.whole = True
	r.most = dict(head=7000)
	return r, 1, 1, 8500, (0, 4.4, .68), 1.45


def cheetah():
	r = Rough((-3, -12.6, -0.3), (3, 9.2, 12), 0.085)
	# built to run: small head, deep narrow chest, a waist drawn up, high hips, very long legs
	r.loft([(0, -4.5, 8.1, .95, 1.35), (0, -3.5, 8.25, 1.25, 1.65), (0, -2.2, 8.0, 1.25, 1.7), (0, -.9, 7.6, 1.32, 1.9), (0, 1.0, 7.45, 1.4, 1.95), (0, 2.4, 7.55, 1.4, 2.05), (0, 3.6, 7.7, 1.2, 1.75)], .4)
	r.lump((.52, 2.9, 9.0), (.45, 1.1, .9), k=.55, mirror=True)
	r.loft([(0, 2.6, 8.15, 1.25, 1.75), (0, 4.0, 8.7, 1.08, 1.55), (0, 5.2, 9.1, .98, 1.38)], .6)
	# legs, from the photos of the whole animal: the thigh runs down and forward to a knee level with the belly, then back to a low hock
	r.loft([(.85, 3.1, 7.7, .72, 1.4), (.93, 3.2, 6.2, .62, .86), (.91, 3.05, 5.0, .46, .52), (.88, 3.05, 3.6, .37, .4), (.87, 3.1, 3.0, .36, .39), (.86, 3.05, 1.5, .33, .35), (.86, 3.35, .55, .39, .55)], .45, True)
	r.loft([(.62, -3.95, 9.0, .6, 1.0), (.86, -3.9, 8.0, .8, 1.5), (1.02, -3.7, 6.8, .78, 1.32), (1.0, -3.5, 5.6, .62, .92), (.95, -3.75, 4.6, .48, .64), (.9, -4.35, 3.5, .36, .44), (.88, -4.75, 2.7, .31, .4), (.87, -4.7, 1.7, .31, .35), (.86, -4.5, .95, .34, .37), (.86, -4.15, .5, .39, .55)], .38, True)
	p = lambda x, y: (8.15 - (925 - x) / 210, 8.5 + (480 - y) / 210)      # points read off the side photo of the head
	with r.fine((-1.75, 4.4, 6.5), (1.75, 9.1, 11.6), .03):
		r.profile([p(*a) for a in ((400, 66), (450, 66), (500, 75), (550, 90), (600, 109), (650, 126), (700, 147), (750, 172), (795, 200), (828, 228), (843, 258), (846, 290), (845, 315), (852, 345), (869, 378),
			(886, 408), (900, 435), (906, 462), (900, 495), (887, 518), (884, 540), (869, 562), (838, 590), (822, 615), (795, 637), (750, 639), (700, 620), (650, 602), (590, 594), (520, 606), (450, 635), (380, 650), (330, 560), (310, 360), (340, 160))],
			[(*p(x, y), w) for x, y, w in ((440, 330, 1.0), (440, 200, 1.0), (440, 120, .95), (440, 500, .95), (440, 600, .85), (550, 330, 1.0), (550, 200, .96), (550, 130, .9), (550, 480, .92), (650, 230, .88), (650, 160, .85), (650, 380, .92), (650, 540, .7), (740, 230, .68),
			(740, 310, .72), (740, 420, .72), (740, 560, .5), (800, 250, .45), (800, 320, .4), (800, 400, .4), (800, 480, .47), (800, 560, .4), (850, 300, .29), (850, 400, .28), (850, 460, .33), (850, 530, .36), (900, 450, .22), (890, 510, .27), (800, 620, .36))], k=.15)
		r.loft([(.26, *p(822, 262), .05, .05), (.46, *p(796, 252), .1, .07), (.68, *p(752, 254), .09, .07), (.78, *p(700, 275), .05, .05)], .3, True)   # brow
		r.lids((.47, *p(757, 312)), .195, (.52, .85, .04), tilt=10, open=.62, heavy=1.25, bags=1, socket=.7, back=.55)
		r.groove([(.38, 9.1), (.33, 8.82), (.37, 8.5), (.5, 8.2)], .05, k=.12, mirror=True, near=1.2, out=.55)   # where the black tear runs
		r.lump((.24, *p(838, 535)), (.2, .26, .17), (0, 0, -8), .14, True)      # the pads the whiskers grow from
		r.groove([(0, 8.34), (0, 8.15)], .02, k=.035, near=.7)
		r.groove([(0, 8.13), (.15, 8.06), (.3, 8.06), (.4, 8.12)], .024, k=.035, mirror=True, near=1.1)
		leaf(r, (.8, *p(395, 205)), (1.12, *p(362, 58)), (.34, .42, .44, .42, .34, .14), .11, 45, .5, k=.14)      # ears: round, upright, at the back of the head
		r.mouth([p(700, 572), p(740, 584), p(800, 584), p(950, 556)], gape=30, up=.13, down=.14, inset=.075, bow=((0, 0), (.15, -.04), (.32, -.05), (.42, .0)),
			teeth=[(.42, .55, .09, .035, False), (.44, .42, .08, .03, True)], tip=.56)
	with r.on("nose", ((-.65, 7.3, 7.8), (.65, 8.8, 9.0), .02)):
		r.loft([(0, *p(893, 452), .23, .09), (0, *p(903, 476), .21, .12), (0, *p(891, 508), .08, .09)], .03, sq=2.4)
		r.lump((.13, *p(922, 484)), (.055, .08, .035), (0, 30, 0), .025, True, dig=True)
	for y in (3.8, -3.7):
		toes(r, .86, y, .3, 4, .28, (.145, .34, .28), k=.05, fan=10)
		claws(r, .86, y + .3, .24, 4, .3, .2, .045, drop=.5)
	# tail: long and heavy, a little flattened at the end
	r.loft([(0, -5.3, 8.5, .36, .38), (0, -6.3, 7.3, .27, .27), (0, -7.3, 5.4, .24, .24), (0, -8.6, 4.0, .23, .23), (0, -10.3, 3.6, .23, .24), (0, -11.8, 4.1, .2, .22)], .4)
	r.light = 2.1
	r.most = dict(head=7500, nose=450)
	return r, 9.95, 3.7, 7000, (0, 6.9, 9.05), 4.4


def leaf(r, root, tip, widths, thick, yaw=30, cupped=.5, bend=0.0, k=.12):
	"""An ear: a cupped leaf from root to tip (right side; mirrored). widths: half widths along it; yaw: how far the open side is turned out from
	straight ahead, degrees; cupped: how far the edges come forward, in half widths; bend: bows the middle backwards."""
	a, b = np.array(root, float), np.array(tip, float)
	L = np.linalg.norm(b - a)
	t_ = (b - a) / L
	n = np.array((math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0))
	n -= t_ * (n @ t_)
	n /= np.linalg.norm(n)
	s_ = np.cross(t_, n)
	def f(P):
		q = np.abs(P * (1, 0, 0)) + P * (0, 1, 1) - a
		t, u, v = q @ t_ / L, q @ s_, q @ n
		w = np.maximum(PchipInterpolator(np.linspace(0, 1, len(widths)), widths)(np.clip(t, 0, 1)), .02)
		c = np.clip(np.abs(u) / w, 0, 1)
		mid = cupped * w * c ** 2 - bend * np.sin(np.pi * np.clip(t, 0, 1))
		th = thick * (1.25 - .5 * np.clip(t, 0, 1)) * (.62 + .38 * np.sqrt(1 - c ** 2))
		return np.maximum(np.maximum(np.abs(v - mid) - th, np.hypot(np.maximum(np.abs(u) - w + thick * .5, 0), np.abs(v - mid)) - thick * .55), np.maximum(-t, t - 1) * L) * .85
	r.field(f, k)


def shingle(r, top, d, L, w, lift=.06, what="feather"):
	"""One small body feather: a thin rounded plate lying on the skin from `top` along d."""
	n = r.normal(top[None])[0]
	d = np.asarray(d, float) - n * (np.asarray(d, float) @ n)
	d /= np.linalg.norm(d) + 1e-9
	s_ = np.cross(n, d)
	at = lambda t, u, h: top + d * L * t + s_ * w * u + n * h
	V = np.array([at(0, 0, .02), at(0, -.7, -.05), at(0, .7, -.05), at(.5, 0, lift + .09), at(.5, -1, lift - .03), at(.5, 1, lift - .03), at(.8, 0, lift + .08), at(.8, -.92, lift - .01), at(.8, .92, lift - .01),
		at(.96, -.55, lift), at(.96, .55, lift), at(1.03, 0, lift)])
	F = np.array([(0, 3, 1), (1, 3, 4), (0, 2, 3), (2, 5, 3), (3, 6, 4), (4, 6, 7), (3, 5, 6), (5, 8, 6), (6, 9, 7), (6, 8, 10), (6, 11, 9), (6, 10, 11)])
	for sx in (1, -1):
		r.soft.append((V * (sx, 1, 1), F if sx < 0 else F[:, ::-1], what))


def fingers(r, hand, ends, rad, tip=1.0, claw=0.0, arch=.1, nail="horn"):
	"""Separate fingers from a hand at (x, y, z) to each end (right side; mirrored), a pad on each tip."""
	h = np.array(hand, float)
	for e in ends:
		e = np.array(e, float)
		m = (h + e) / 2 + (0, 0, arch)
		r.loft([(*h, rad * 1.15, rad * 1.15), (*m, rad, rad), (*(m * .35 + e * .65), rad * .85, rad * .85), (*e, rad * tip, rad * tip * .9)], rad * .5, True)
		if claw:
			d = (e - h) / np.linalg.norm(e - h)
			r.strand([e - d * rad, e + d * claw * .5 + (0, 0, rad * .5), e + d * claw - (0, 0, rad * .4)], [rad * .75, rad * .5, rad * .08], nail, 6, n=4, mirror=True)


def frog():
	r = Rough((-4.6, -5.2, -0.2), (4.6, 5.9, 6.2), 0.06)
	# a sitting bullfrog: the back runs down from the eyes to the hump over the hips, then drops away
	r.loft([(0, -3.3, 1.6, .8, .72), (0, -2.95, 1.85, 1.05, 1.0), (0, -2.3, 2.3, 1.4, 1.4), (0, -1.1, 2.65, 1.95, 1.75), (0, .3, 2.75, 2.3, 1.75), (0, 1.6, 3.0, 2.1, 1.55)], .5)
	r.lump((0, -1.15, 3.95), (.9, 1.15, .5), (24, 0, 0), .9)               # the hump
	r.loft([(.55, -2.6, 3.3, .1, .1), (.95, -1.3, 4.0, .13, .12), (1.35, .2, 4.05, .14, .12), (1.6, 1.4, 4.1, .1, .1)], .5, True)     # the two straight edges of the back, closing toward the rump
	r.loft([(0, 1.2, 3.35, 2.05, 1.35), (0, 2.3, 3.6, 2.0, 1.15), (0, 2.9, 3.66, 1.85, 1.08)], .3, sq=2.3)
	r.lump((0, 3.35, 3.62), (1.72, 1.95, .98), k=.35)
	r.loft([(0, 1.2, 2.4, 1.9, 1.1), (0, 2.4, 2.65, 1.8, .75), (0, 3.6, 3.0, 1.4, .42), (0, 4.5, 3.2, .95, .3)], .35)
	r.loft([(1.4, 2.45, 4.3, .1, .1), (1.62, 1.75, 4.36, .15, .14), (1.86, 1.1, 4.05, .17, .15), (2.0, .95, 3.3, .17, .15), (2.0, 1.2, 2.5, .1, .1)], .4, True)
	r.loft([(1.6, .5, 2.2, .75, .8), (2.45, -.1, 1.55, .55, .58), (2.95, -.05, 1.0, .44, .46), (2.85, .9, .68, .4, .4), (2.45, 1.75, .42, .3, .28), (2.4, 2.05, .26, .32, .22)], .18, True)
	with r.fine((-2.75, 1.0, .9), (2.75, 5.8, 5.9), .04):
		# the head: as wide as the body, flat on top, a blunt round snout
		r.lump((1.1, 2.95, 4.45), (.64, .74, .66), k=.22, mirror=True)        # the eyes stand up over the crown
		r.lids((1.5, 3.1, 4.62), .5, (.88, .42, .16), tilt=4, open=.88, heavy=.9, socket=.5, bags=1, back=.55)
		r.loft([(.95, 3.75, 4.4, .12, .1), (.7, 4.3, 4.2, .12, .1), (.45, 4.75, 4.0, .08, .08)], .25, True)   # the edge from the eye to the nostril
		r.lump((.5, 4.98, 4.06), (.07, .13, .07), k=.05, mirror=True, dig=True)
		# the round eardrum, a little bigger than the eye, and the fold of skin that curls over it
		def drum(P):
			d = np.hypot(P[:, 1] - 1.78, P[:, 2] - 3.72)
			return (np.abs(P[:, 0]) > 1.1) * (-.07 * np.exp(-((d - .56) / .075) ** 2) + .05 * (1 - sm(d, .08, .3)))
		r.dent(drum)
		r.mouth([(1.75, 2.86), (2.6, 2.9), (3.5, 3.02), (4.4, 3.12), (5.8, 3.16)], gape=22, up=.26, down=.22, inset=.17, deep=.66, back=.16, tongue=.62, tip=.72)
	# front legs, turned in, elbows out
	fingers(r, (2.4, 2.1, .22), [(1.55, 2.6, .14), (2.0, 3.1, .14), (2.65, 3.2, .14), (3.3, 2.75, .14)], .13, 1.25)
	# back legs folded flat: thigh forward to the knee, shank back to the heel, the long foot forward again. Each is a piece of its own, so they
	# slide over each other and along the flank instead of dragging the skin with them when the legs stretch
	with r.on("thigh", ((-4.6, -4.4, -.2), (4.6, .7, 3.4), .055)):
		r.loft([(.85, -3.0, 1.5, .55, .7), (1.6, -2.45, 1.75, .82, 1.0), (2.45, -1.6, 1.85, .76, .92), (3.1, -.85, 1.75, .54, .66), (3.32, -.62, 1.55, .44, .5)], .34, True)
	with r.on("shank", ((-4.6, -4.4, -.2), (4.6, .7, 2.6), .05)):
		r.loft([(3.32, -.62, 1.55, .42, .47), (3.3, -1.5, 1.1, .5, .6), (2.85, -2.6, .75, .42, .48), (2.35, -3.42, .48, .29, .33)], .1, True)
	with r.on("foot", ((-4.9, -4.2, -.2), (4.9, 1.3, 1.2), .045)):
		r.loft([(2.35, -3.42, .44, .29, .32), (2.95, -2.5, .28, .28, .25), (3.45, -1.5, .22, .3, .2)], .15, True)
		fingers(r, (3.45, -1.55, .18), [(2.95, -.4, .1), (3.3, .2, .1), (3.75, .65, .1), (4.15, .15, .1), (4.25, -.65, .1)], .12, 1.15, arch=.05)
		r.field(lambda P: np.where((P[:, 1] > -1.5) & (P[:, 1] < -.5) & (np.abs(P[:, 0]) > 3.2) & (np.abs(P[:, 0]) < 4.0), np.maximum(np.abs(P[:, 2] - .12) - .055, np.hypot(np.abs(P[:, 0]) - 3.55, P[:, 1] + 1.1) - .62), 1.0), .06)   # webs
	r.lump((1.6, -.5, 2.2), (.75, 1.1, .8), k=.5, mirror=True)
	r.most = dict(head=7500, thigh=900, shank=700, foot=2600)
	return r, 5.5, .95, 4600, (0, 2.9, 3.6), 6.0


def rabbit():
	r = Rough((-3.9, -9.4, -0.2), (3.9, 9.2, 14.6), 0.1)
	# crouched on long feet: the back bowed up over great haunches, light in front
	r.loft([(0, -6.2, 4.0, 1.5, 2.1), (0, -4.8, 4.4, 2.35, 3.2), (0, -2.2, 4.7, 2.6, 3.5), (0, .6, 4.75, 2.35, 3.0), (0, 2.5, 4.9, 1.9, 2.5), (0, 3.5, 5.3, 1.45, 2.0)], .5)
	r.loft([(0, 2.6, 5.9, 1.6, 2.1), (0, 3.6, 7.05, 1.45, 1.95), (0, 4.5, 7.95, 1.3, 1.65)], .9)
	with r.fine((-2.3, 3.5, 5.3), (2.3, 9.1, 14.6), .045):
		# an egg of a head, taller than wide: round crown, a long even curve down to a small blunt nose, full cheeks
		r.loft([(0, 4.4, 8.35, 1.2, 1.35), (0, 5.4, 8.3, 1.42, 1.62), (0, 6.5, 8.0, 1.3, 1.5), (0, 7.5, 7.55, 1.0, 1.15), (0, 8.15, 7.25, .68, .76)], .3)
		r.lump((.8, 5.9, 7.2), (.82, 1.2, 1.05), (-10, 0, 0), .45, True)
		r.lump((.36, 8.05, 7.0), (.46, .5, .42), k=.22, mirror=True)           # whisker pads
		r.loft([(0, 5.8, 6.65, .9, .6), (0, 6.9, 6.55, .7, .42), (0, 7.6, 6.5, .48, .3)], .3)
		r.lump((.98, 6.5, 8.75), (.36, .75, .34), k=.5, mirror=True)          # no ridge: the skull just swells smoothly over the eye
		r.lids((1.3, 6.45, 8.42), .44, (.93, .35, .1), tilt=-6, open=.92, heavy=.5, socket=.4, bags=0, fold=False, back=.62)
		r.lump((.2, 8.66, 7.3), (.22, .2, .2), (0, 0, 20), .12, True)          # the soft pads that fold over the nostrils
		on = lambda x, z: r.ray((x, 20, z), (0, -1, 0), 20)
		slit, cleft = [on(x, z) for x, z in ((.0, 7.17), (.09, 7.22), (.19, 7.31), (.27, 7.43))], [on(0, z) for z in (7.2, 7.02, 6.86, 6.74)]
		r.mouth([(7.25, 6.72), (7.6, 6.68), (8.0, 6.68), (8.8, 6.66)], gape=20, up=.12, down=.12, inset=.1, deep=.6, back=.35, teeth=[(.7, .0, .01, .01, True)], tip=.55)
		# ears: long spoons, close together at the root, open to the front and a little out
		leaf(r, (.5, 4.7, 9.1), (1.55, 3.9, 14.0), (.4, .55, .8, .92, .92, .74, .2), .15, 42, .55)
	with r.on("nose", ((-.6, 8.3, 6.7), (.6, 9.3, 8.0), .025)):   # a soft Y
		r.loft([(*(p - (0, .012, 0)), a, a) for p, a in zip(slit, (.045, .05, .06, .035))], .02, True)
		r.loft([(*(p - (0, .012, 0)), a, a) for p, a in zip(cleft, (.045, .035, .032, .03))], .02)
	for x in (.085,):
		r.strand([(x, 8.18, 6.98), (x, 8.24, 6.75), (x, 8.2, 6.58)], [.08, .08, .06], "tooth", 6, .6, up=(0, 1, 0), n=4, mirror=True)
	# front legs slim and straight; the back ones all haunch, flat on their long feet
	r.loft([(1.1, 2.0, 4.2, 1.0, 1.35), (1.15, 2.1, 2.8, .7, .9), (1.05, 2.3, 1.7, .48, .55), (1.02, 2.45, .95, .42, .46), (1.02, 2.8, .45, .5, .62), (1.02, 3.3, .35, .45, .45)], .4, True)
	# haunch, shank and foot are pieces of their own, so a leg can stretch without dragging the flank along (see cottontail.py)
	with r.on("thigh", ((-3.9, -7.0, .2), (3.9, .2, 7.0), .09)):
		r.lump((1.75, -3.6, 3.5), (1.25, 2.5, 2.5), (18, 0, 0), .3, True)
		r.loft([(1.75, -3.0, 3.2, 1.0, 1.7), (1.95, -2.1, 2.5, .85, 1.1), (2.0, -1.75, 2.25, .7, .8)], .5, True)
	with r.on("shank", ((-3.4, -6.2, -.2), (3.4, -.4, 3.6), .07)):
		r.loft([(2.0, -1.75, 2.2, .68, .75), (2.0, -3.0, 1.5, .68, .76), (1.96, -4.4, .9, .48, .54), (1.95, -4.8, .7, .42, .46)], .2, True)
	with r.on("foot", ((-3.4, -6.0, -.2), (3.4, 1.0, 1.8), .05)):
		r.loft([(1.95, -4.8, .6, .46, .5), (1.98, -3.3, .45, .55, .42), (2.0, -1.6, .42, .6, .42), (2.0, -.6, .36, .52, .36)], .2, True)
		toes(r, 2.0, -.35, .3, 4, .36, (.17, .42, .28), k=.06, fan=8)
	toes(r, 1.02, 3.55, .3, 4, .3, (.15, .34, .26), k=.06, fan=8)
	r.lump((0, -7.1, 4.7), (.85, .75, 1.15), (20, 0, 0), .3)
	furry(r, lambda P: sm(P[:, 2], .9, 2.2) * .9, .9, .05)
	n0 = len(r.cards)
	flow = lambda P, N: np.stack([.1 * P[:, 0], -1 + 0 * P[:, 0], -.55 + 0 * P[:, 0]], 1)
	haunch = r.parts["thigh"]
	out = lambda P: map_coordinates(haunch.d, ((P - haunch.lo) / haunch.step).T, order=1, mode="constant", cval=3.0) > .12
	plume(r, lambda P: 1. * (P[:, 2] > 1.3) * ((P[:, 1] < 4.3) | (P[:, 2] < 6.0)) * (P[:, 1] > -6.9) * out(P), flow, .95, .22, 400, .4, .08)
	main, r.c = r.c, haunch
	plume(r, lambda P: 1. * (P[:, 0] > 1.9) * (P[:, 2] > 1.5), flow, .9, .22, 110, .4, .08)
	r.c = main
	gen = np.random.default_rng(5)
	for i in range(34):   # the white scut
		d = np.array((.9 * gen.random(), -.45 - .5 * gen.random(), gen.normal(.35, .6)))
		d /= np.linalg.norm(d)
		p = np.array((0, -7.1, 4.75)) + d * (.75, .7, 1.05)
		r.card([p - d * .1, p + d * .35 + (0, 0, .08), p + d * .75 + (0, 0, .1)], .45, (d[0], d[1] * .3, 1))
	# short hair on the legs and right over the feet
	plume(r, lambda P: 1. * (P[:, 2] > .14) * (P[:, 2] < 1.9), lambda P, N: np.stack([0 * P[:, 0], .2 + .8 * (P[:, 2] < 1.0), -1 + .75 * (P[:, 2] < 1.0)], 1), .5, .18, 110, .22, .05, rows=3)
	for part, n in (("shank", 40), ("foot", 90)):
		main, r.c = r.c, r.parts[part]
		ahead = 1. if part == "foot" else -1.
		plume(r, lambda P: 1. * (P[:, 2] > .14), lambda P, N: np.stack([0 * P[:, 0], ahead + 0 * P[:, 0], -.25 + 0 * P[:, 0]], 1), .5, .18, n, .22, .05, rows=3)
		r.c = main
	plume(r, lambda P: 1. * (P[:, 1] < -6.75) * (P[:, 2] > 3.3), lambda P, N: np.stack([.5 * P[:, 0], -.5 + 0 * P[:, 0], .9 + 0 * P[:, 0]], 1), .75, .2, 60, .2, .14, rows=3)     # the scut, fluffed all round
	with head_of(r):
		# and short fur over the whole face, lying back from the nose, parted round the eye, the nose and the lips
		def face(P):
			eye, tip = np.hypot(P[:, 1] - 6.45, (P[:, 2] - 8.42) * 1.05), np.linalg.norm((P - (0, 8.95, 7.1)) * (1, 1, 1), axis=1)
			lips = (P[:, 1] > 7.15) & (np.abs(P[:, 2] - 6.68) < .1)
			return 1. * (P[:, 1] >= 5.3) * (((eye > .56) & (np.hypot(P[:, 1] - 6.9, P[:, 2] - 8.33) > .5)) | (P[:, 0] < .7)) * (tip > .38) * ~lips * (P[:, 2] < 9.75)
		plume(r, face, lambda P, N: P - (0, 9.6, 7.3), .46, .18, 330, .19, .045, rows=3)
		plume(r, lambda P: 1. * (P[:, 1] < 5.5) * ((P[:, 2] < 9.35) | (P[:, 0] < .3)) * (P[:, 2] < 9.95) * (np.hypot(P[:, 1] - 6.45, P[:, 2] - 8.42) > .8), flow, .6, .17, 150, .22, .07, rows=3)
	mirrored(r, n0)
	r.light = 1.95
	r.most = dict(head=3300, nose=300, thigh=700, shank=300, foot=1300)
	return r, 14, 2.15, 2600, (0, 6.1, 9.4), 8.6


def turkey():
	r = Rough((-4.2, -5.4, -0.2), (4.2, 6, 12.2), 0.085)
	# a tom on display: a great puffed ball, the back higher than the sunk head
	r.loft([(0, -3.0, 6.7, 1.3, 1.6), (0, -1.8, 6.2, 2.1, 2.5), (0, .2, 6.0, 2.55, 3.1), (0, 2.1, 6.2, 2.35, 2.8), (0, 3.3, 6.4, 1.6, 1.9)], .5)
	r.loft([(0, -2.0, 8.0, 1.5, 1.5), (0, -.4, 8.9, 1.95, 2.0), (0, 1.0, 8.9, 1.85, 1.9), (0, 2.0, 8.3, 1.45, 1.6)], .8)
	r.groove([(0, 7.9), (0, 6.6), (0, 5.3)], .12, k=.5, near=3)               # the parting down the breast
	# the head of a tom on display: drawn down on a thick neck in front of the ruff, the face and beak pointing down
	r.loft([(0, 2.6, 7.6, .9, 1.1), (0, 3.6, 7.4, .6, .9), (0, 4.1, 7.5, .5, .6), (0, 3.93, 8.1, .46, .5), (0, 3.87, 8.7, .46, .58), (0, 3.95, 9.3, .44, .54)], .3)
	with r.fine((-1.1, 2.85, 7.6), (1.1, 6.05, 10.7), .022):
		r.loft([(0, 4.05, 9.5, .4, .46), (0, 4.17, 9.2, .47, .6), (0, 4.21, 8.85, .43, .5)], .2)
		r.loft([(0, 4.25, 9.25, .42, .44), (0, 4.57, 9.06, .31, .34), (0, 4.73, 8.94, .24, .26)], .14)
		r.loft([(0, 4.25, 8.85, .36, .3), (0, 4.5, 8.72, .26, .18), (0, 4.65, 8.62, .2, .11)], .14)
		r.loft([(.14, 4.68, 9.44, .07, .06), (.33, 4.56, 9.55, .08, .06), (.42, 4.27, 9.62, .08, .06), (.4, 3.95, 9.62, .05, .05)], .18, True)   # the white cap swells out over the eye
		r.lids((.47, 4.41, 9.33), .14, (.93, .34, .03), tilt=-6, open=.84, heavy=1.0, socket=.7, bags=2, back=.5)
		r.lump((.46, 3.91, 9.42), (.05, .09, .1), k=.07, mirror=True, dig=True)
		# the cap lies in soft folds, and so does the bare skin round the neck
		r.dent(lambda P: -.03 * (1 - np.abs(np.sin(P[:, 1] * 6 + 1.3 * np.sin(P[:, 0] * 6)))) ** 2 * sm(P[:, 2], 9.55, 9.7))
		r.dent(lambda P: -.045 * sm(P[:, 2], 7.95, 8.15) * (1 - np.abs(np.sin(P[:, 2] * 7.5 + 1.1 * np.sin(P[:, 1] * 4) + .9 * np.sin(P[:, 0] * 6)))) ** 2 * (1 - sm(P[:, 2] + .9 * P[:, 1], 12.4, 12.8)))
		r.mouth([(4.45, 8.86), (4.67, 8.68), (4.88, 8.48), (5.65, 7.72)], gape=24, up=.07, down=.06, inset=.06, deep=.34, back=.3, tongue=0)
	with r.on("beak", ((-.5, 4.35, 7.9), (.5, 5.65, 9.5), .014)):
		r.loft([(0, 4.42, 9.14, .15, .13), (0, 4.65, 8.98, .23, .2), (0, 4.91, 8.75, .18, .165), (0, 5.08, 8.47, .11, .115), (0, 5.12, 8.24, .035, .05)], .03)
		r.lump((.17, 4.91, 8.86), (.04, .09, .03), (-45, 0, -12), .02, True, dig=True)
	with r.on("beak_j", ((-.5, 4.35, 7.9), (.5, 5.65, 9.5), .014)):
		r.loft([(0, 4.58, 8.7, .19, .085), (0, 4.81, 8.49, .14, .075), (0, 4.98, 8.29, .05, .04)], .02)
	r.strand([(0, 4.55, 8.77), (0, 4.75, 8.59), (0, 4.93, 8.42)], [.08, .08, .02], "tongue_j", 8, .4, up=(0, .7, .7), n=5)
	# the snood: long and soft, from the brow over the base of the beak and down past its tip
	r.strand([(0, 4.6, 9.42), (.05, 4.87, 9.36), (.17, 5.11, 9.1), (.25, 5.23, 8.65), (.26, 5.23, 8.15), (.24, 5.19, 7.75)], [.19, .165, .135, .12, .11, .04], "comb", 10, .85, n=16)
	with r.on("comb", ((-1.2, 3.45, 6.1), (1.2, 5.95, 8.9), .03)):
		r.loft([(0, 4.16, 8.3, .36, .44), (0, 4.24, 8.1, .48, .54), (0, 4.34, 7.85, .56, .66), (0, 4.48, 7.5, .6, .74)], .1)      # the red throat, in thick folds
		r.dent(lambda P: -.07 * (1 - np.abs(np.sin(P[:, 2] * 8.5 + 1.2 * np.sin(P[:, 0] * 5) + .7 * np.sin(P[:, 1] * 4)))) ** 2)
		r.lump((.4, 4.83, 7.18), (.4, .4, .42), k=.05, mirror=True)           # two great wattles on the breast, and the small ones between
		r.lump((0, 5.05, 7.22), (.2, .24, .36), k=.04)
	# beard
	gen = np.random.default_rng(2)
	for i in range(13):
		x = .16 * (i / 6 - 1)
		q = r.ray((x, 8, 6.55), (0, -1, 0), 8)
		r.strand([q - (0, .15, 0), q + (x * .5, .3, -.5), q + (x * .8, .32, -1.8), q + (x * .3 + gen.normal(0, .03), .22, -2.9 - .4 * gen.random())], [.05, .055, .045, .008], "dark", 4, n=6)
	# thighs, shanks, spread toes
	r.loft([(1.0, .1, 4.0, 1.0, 1.4), (1.05, .15, 3.1, .75, .95), (1.05, .1, 2.5, .4, .5)], .4, True)
	with r.on("leg", ((-2.8, -2.2, -.1), (2.8, 2.9, 3.0), .034)):
		r.loft([(1.05, .1, 2.75, .28, .32), (1.05, -.08, 2.25, .25, .29), (1.05, -.12, 1.3, .17, .2), (1.05, -.06, .55, .17, .2), (1.05, 0, .24, .24, .25)], .1, True)
		r.loft([(1.0, -.25, 1.0, .1, .1), (.95, -.5, 1.05, .06, .06), (.93, -.62, 1.1, .02, .02)], .05, True)   # spur
		for a, L in ((-30, 1.35), (0, 1.65), (30, 1.35), (174, .75)):
			dx, dy = math.sin(math.radians(a)), math.cos(math.radians(a))
			p = lambda t, z: (1.05 + dx * L * t, 0 + dy * L * t, z)
			r.loft([(*p(.05, .22), .15, .15), (*p(.35, .17), .13, .135), (*p(.55, .13), .11, .11), (*p(.75, .14), .12, .125), (*p(.97, .11), .08, .09)], .05, True)
		r.dent(lambda P: -.022 * (1 - np.abs(np.sin(P[:, 2] * 11))) ** 5 * sm(P[:, 1] + .05, -.02, .06) * sm(P[:, 2], .32, .42))
	for a, L in ((-30, 1.35), (0, 1.65), (30, 1.35), (174, .75)):
		dx, dy = math.sin(math.radians(a)), math.cos(math.radians(a))
		p = lambda t, z: (1.05 + dx * (L + t), dy * (L + t), z)
		r.strand([p(-.08, .14), p(.12, .15), p(.3, .03)], [.085, .065, .012], "horn", 6, n=4, mirror=True)
	# wings let down at the sides till their tips brush the ground
	r.loft([(2.15, 1.9, 7.0, .4, .8), (2.65, 1.0, 6.3, .38, 1.15), (2.8, -.1, 5.0, .32, 1.1), (2.7, -.9, 3.9, .2, .7)], .25, True)
	for i in range(8):
		t = i / 7
		a = (2.95 - .3 * t, .7 - 2.0 * t, 4.9 - .1 * t)
		e = (2.95 - 1.15 * t * t, -.1 - 3.1 * t, 1.2 + .7 * t * t)
		r.strand([a, (3.12 - .55 * t, (a[1] + e[1]) / 2 + .1 - .2 * t, (a[2] + e[2]) / 2), e], [.3, .38, .2], "feather", 6, .12, up=(1, .1 - .8 * t, .05), n=5, mirror=True)
	# body feathers: broad round scales in overlapping rows
	v, _ = r.c.mesh()
	v = v[(v[:, 0] > .05) & (v[:, 2] > 3.1)]
	v = v[~((np.abs(v[:, 0]) < .8) & (v[:, 1] > 2.3) & (v[:, 2] > 6.7) & (v[:, 2] < 9.9)) & ~((v[:, 1] < -3.5) & (v[:, 2] > 6.2))]
	v = v[np.argsort(v[:, 2] + gen.normal(0, .12, len(v)))]
	kept = []
	for p in v:
		if not kept or ((np.array(kept) - p) ** 2).sum(1).min() > .52 ** 2:
			kept.append(p)
	for p in kept:
		shingle(r, p + (0, 0, .2), (.1 * p[0], .6 if p[1] > 1.3 and p[2] > 8.3 else -.3 if p[1] > 2 else -.7, -1), np.interp(p[2], (4, 9), (.95, 1.15)), .4)
	for i in range(7):   # where they part, along the crest of the ruff
		q = r.ray((.05 + .27 * i, 1.3, 12), (0, 0, -1), 8)
		if q is not None:
			shingle(r, q + (0, -.1, .03), (.1 * q[0], .7, -1), 1.05, .4)
			shingle(r, q + (0, .25, .05), (.1 * q[0], -1, .2), 1.05, .4)
	# the fan: eighteen broad feathers in a half wheel, and a second shorter row before it
	for row, (L, n, y, w, span) in enumerate(((6.7, 19, -4.2, .82, 112), (4.3, 15, -3.8, .68, 96))):
		for i in range(n):
			a = math.radians((i / (n - 1) * 2 - 1) * span)
			d = np.array((math.sin(a), 0, math.cos(a)))
			o = np.array((0, y - .05 * (i % 2), 6.9))
			b = lambda t: o + d * L * t + (0, -.13 * L * t * t - .25 * t, 0)
			r.strand([b(.12), b(.45), b(.8), b(.93), b(1.0)], [w * .3, w * .68, w, w * .9, w * .4], "feather", 6, .05, up=(0, 1, 0), n=8)
	# behind it a soft dark bush hangs from under the tail, over the ends of the quills, with a few broad feathers below
	for i in range(9):
		a = math.radians((i / 8 * 2 - 1) * 72)
		d = np.array((math.sin(a), 0, -math.cos(a)))
		b = lambda t: np.array((0, -4.3 - .08 * (i % 2), 6.5)) + d * (2.5 + .7 * math.cos(a)) * t + (0, -.3 * math.sin(2.6 * t), 0)
		r.strand([b(.1), b(.45), b(.8), b(.93), b(1.0)], [.4, .6, .74, .6, .25], "feather", 6, .06, up=(0, -1, 0), n=6)
	for z, half, L, n, y in ((6.0, 1.35, 2.2, 22, -4.5), (6.5, 1.3, 2.2, 22, -4.58), (7.0, 1.1, 2.2, 20, -4.66), (7.4, .75, 2.1, 16, -4.72), (7.75, .4, 2.0, 10, -4.74)):
		for i in range(n):
			x = half * (i / (n - 1) * 2 - 1)
			a = np.array((x, y, z - .25 * (x / half) ** 2 + gen.normal(0, .06)))
			d = np.array((.62 * x / half * 1.35 + gen.normal(0, .06), 0, -1.0))
			long = L * gen.uniform(.85, 1.1) * (1 - .22 * abs(x / half))
			r.card([a + d * long * t + (0, .12 - .42 * math.sin(2.6 * t), 0) for t in (0, .33, .68, 1.0)], .6, (.35 * x, -1, .15))
	r.light = 1.7
	r.most = dict(head=3800, beak=600, beak_j=250, comb=1700, leg=1900)
	r.soft = [s for s in r.soft if not (s[2] == "feather" and len(s[0]) == 12 and s[0][0][1] > 3.1 and s[0][0][2] > 8.5)]      # none behind the head, where the bare neck bends
	return r, 10, 2.75, 2800, (0, 4.3, 8.5), 4.7


def pig():
	r = Rough((-3.6, -8.6, -0.3), (3.6, 10.9, 14.3), 0.095)
	# long and deep, the back a gentle bow, heavy round hams, straight underline
	r.loft([(0, -6.55, 7.95, 1.45, 1.5), (0, -5.75, 7.9, 1.9, 2.1), (0, -4.6, 7.75, 2.2, 2.58), (0, -2.6, 7.6, 2.3, 2.8), (0, .4, 7.5, 2.4, 2.9), (0, 2.8, 7.55, 2.25, 2.65), (0, 4.2, 7.8, 1.9, 2.35)], .5, sq=2.2)
	r.loft([(0, 2.6, 8.0, 2.05, 2.5), (0, 3.8, 8.3, 1.9, 2.55), (0, 4.9, 8.5, 1.7, 2.45)], .8)
	p = lambda x, y: (9.95 - (488 - x) / 62, 8.58 - (y - 620) / 62)      # points read off the side photo of the head
	shape = ([p(*a) for a in ((486, 590), (462, 589), (430, 582), (395, 568), (360, 545), (325, 515), (290, 487), (250, 467), (200, 456), (140, 474), (90, 505), (60, 570), (60, 720), (90, 800), (150, 796), (190, 775), (235, 759), (290, 747), (350, 735),
		(405, 719), (445, 703), (466, 688), (472, 670), (480, 640))],
		[(*p(x, y), w) for x, y, w in ((100, 620, 1.75), (200, 500, 1.3), (200, 600, 1.72), (200, 700, 1.6), (260, 500, 1.15), (260, 600, 1.68), (260, 710, 1.45), (320, 540, 1.1), (320, 620, 1.46), (320, 700, 1.25), (380, 585, .92),
		(380, 640, 1.16), (380, 695, .95), (430, 600, .82), (430, 645, .95), (430, 690, .72), (470, 620, .84), (462, 680, .6))])
	r.profile(*shape, k=.6, round_=.8, most=1.0)
	with r.fine((-3.5, 4.4, 4.5), (3.5, 10.8, 14.3), .05):
		# one smooth slope from the forehead to the snout, and from the jowl to the chin; the snout running out to a flat round disc; full jowls
		r.profile(*shape, k=.2, round_=.8, most=1.0)
		r.lump((1.05, 6.1, 7.6), (.7, 1.3, 1.1), (-8, 0, 0), .7, True)
		r.loft([(.8, 7.6, 9.66, .1, .09), (1.1, 7.25, 9.74, .14, .11), (1.36, 6.78, 9.64, .1, .09)], .4, True)      # brow
		r.lump((.8, 7.8, 8.85), (.322, .805, .322), (-22, 0, 14), .6, True)     # cheekbone
		r.lids((1.25, 7.27, 9.32), .215, (.86, .5, .08), tilt=-14, open=.56, heavy=1.5, bags=2, socket=1.0)
		r.loft([(0, 9.512, 8.575, .851, .759), (0, 9.8, 8.575, .92, .828), (0, 10.26, 8.575, .897, .805)], .05)       # the snout: a flat round disc
		r.field(lambda P: 9.89 + .12 * (P[:, 2] - 8.57) - P[:, 1], .07, dig=True)
		r.lump((.31, 9.915, 8.598), (.161, .46, .23), (0, 14, 0), .06, True, dig=True)
		r.groove([(-.78, 7.9), (-.78, 7.75)], .03, k=.05, near=1)
		r.mouth([p(385, 652), p(408, 664), p(440, 669), p(510, 669)], gape=16, up=.14, down=.13, inset=.11, back=.5, teeth=[(.62, .2, .06, .05, True), (.5, .6, .06, .05, True)], tip=.6)
		# ears: broad pointed sails, upright and turned a little forward
		leaf(r, (1.14, 5.85, 10.0), (2.45, 6.8, 12.75), (.62, .86, .98, .86, .55, .08), .17, 34, .45, -.12, k=.25)
	# legs: thick at the top, short, fine at the ankle
	r.loft([(1.3, 2.6, 6.6, 1.1, 1.7), (1.45, 2.7, 5.0, .9, 1.2), (1.4, 2.85, 3.7, .62, .72), (1.36, 2.95, 2.9, .5, .56), (1.35, 2.85, 1.9, .41, .45), (1.35, 2.85, 1.1, .44, .48), (1.35, 3.05, .65, .44, .52)], .45, True)
	r.loft([(1.0, -5.75, 7.9, 1.25, 1.9), (1.25, -5.55, 6.7, 1.3, 2.15), (1.45, -5.6, 5.5, 1.1, 1.8), (1.42, -5.95, 4.3, .78, 1.2), (1.38, -6.45, 3.35, .53, .74), (1.36, -6.55, 2.75, .46, .57), (1.35, -6.3, 1.8, .41, .46), (1.35, -6.2, 1.1, .44, .48), (1.35, -6.0, .65, .44, .52)], .6, True)
	hooves(r, 1.35, 3.25, .24, .58, .62, .23)
	hooves(r, 1.35, -5.8, .24, .58, .62, .23)
	with r.on("hoof"):
		for y in (2.45, -6.6):
			r.lump((1.1, y, .95), (.13, .15, .22), (-25, 0, 0), .03, True)
			r.lump((1.6, y, .95), (.13, .15, .22), (-25, 0, 0), .03, True)
	r.dent(lambda P: -.05 * np.exp(-((P[:, 1] - 1.45 + .15 * (P[:, 2] - 6)) / .16) ** 2) * (1 - sm(P[:, 2], 6.2, 7.6)) * sm(P[:, 2], 4.6, 5.2))
	# the curl of the tail
	T = [(0, -7.5, 8.9), (0, -8.0, 9.15), (.1, -8.45, 9.6)] + [(.12 + .07 * i, -8.35 - .42 * math.cos(i * .9 + 1.1), 9.95 + .42 * math.sin(i * .9 + 1.1) - .05 * i) for i in range(8)]
	r.strand(T, [.3, .22, .18] + [.17, .16, .15, .14, .12, .1, .08, .02], "body_tail", 8, n=30)
	gen = np.random.default_rng(4)
	n0 = len(r.cards)
	with head_of(r):   # thin bristles on the crown
		for i in range(16):
			p = r.ray((.9 * gen.random(), 5.4 + 1.4 * gen.random(), 13), (0, 0, -1), 5)
			if p is not None:
				r.card([p, p + (0, .05, .18), p + (.02, .2, .34)], .28, (1, .3, .3))
	mirrored(r, n0)
	r.light = 1.9
	r.most = dict(head=8500, hoof=800)
	return r, 10.1, 2.75, 6800, (0, 7.1, 9.5), 7.6


def llama():
	r = Rough((-3.2, -7.6, -0.3), (3.2, 9.6, 17), 0.09)
	r.loft([(0, -5.0, 8.0, 1.4, 1.7), (0, -3.6, 8.05, 2.05, 2.3), (0, -1.0, 7.8, 2.2, 2.45), (0, 1.6, 7.7, 2.15, 2.6), (0, 3.4, 7.9, 1.75, 2.4)], .5)
	# a tall straight neck, set forward
	r.loft([(0, 2.8, 8.3, 1.6, 2.1), (0, 4.3, 9.4, 1.2, 1.55), (0, 5.2, 10.9, .98, 1.12), (0, 5.6, 12.4, .88, .95), (0, 5.85, 13.5, .8, .84)], .7)
	with r.fine((-1.7, 5.0, 11.6), (1.7, 9.5, 16.9), .03):
		# a small wedge carried level: domed between the ears, straight nose, soft split lip
		r.loft([(0, 5.85, 14.15, .74, .74), (0, 6.5, 14.25, .86, .84), (0, 7.2, 14.02, .74, .74), (0, 7.9, 13.68, .5, .53), (0, 8.5, 13.42, .4, .42), (0, 8.85, 13.3, .35, .33)], .22, sq=2.2)
		r.loft([(0, 6.0, 13.6, .66, .6), (0, 7.0, 13.35, .55, .42), (0, 8.0, 13.1, .4, .26), (0, 8.55, 13.0, .3, .17)], .22)
		r.lump((.52, 6.5, 13.65), (.3, .65, .5), (-12, 0, 0), .3, True)
		r.loft([(.48, 7.6, 14.38, .08, .08), (.76, 7.3, 14.5, .11, .09), (.84, 6.95, 14.5, .11, .09), (.76, 6.6, 14.38, .06, .06)], .18, True)     # brow
		r.loft([(.68, 7.4, 13.82, .07, .06), (.52, 7.85, 13.55, .07, .06), (.38, 8.3, 13.38, .04, .04)], .14, True)
		r.lids((.8, 7.15, 14.15), .225, (.9, .42, .02), tilt=-10, open=.66, heavy=1.35, bags=1, socket=.95)
		r.lump((.2, 8.86, 13.2), (.2, .24, .2), (-15, 0, 0), .07, True)      # the split upper lip
		r.lump((0, 8.68, 12.94), (.26, .24, .13), k=.1)
		r.groove([(0, 13.32), (0, 13.05)], .035, k=.05, near=1)
		r.lump((.17, 9.16, 13.45), (.1, .2, .07), (0, 38, -24), .04, True, dig=True)
		r.mouth([(8.02, 13.17), (8.3, 13.09), (8.6, 13.06), (9.3, 13.02)], gape=18, up=.08, down=.075, inset=.075, teeth=[(.7, .2, .07, .04, True)], tip=.58)
		# banana ears, tips curling in
		r.loft([(.48, 6.0, 14.7, .22, .22), (.8, 5.95, 15.3, .33, .2), (1.02, 5.95, 15.95, .32, .16), (1.0, 6.0, 16.45, .2, .12), (.9, 6.05, 16.75, .06, .05)], .12, True)
		r.loft([(.78, 6.16, 15.2, .2, .15), (1.0, 6.14, 15.9, .2, .12), (.98, 6.15, 16.35, .11, .07)], .06, True, dig=True)
	for i in range(7):   # the long lashes
		t = i / 6
		a = np.array((.93 - .05 * abs(t - .5), 7.34 - .36 * t, 14.25 + .06 * math.sin(math.pi * t)))
		r.strand([a, a + (.04, .03 * (1 - t), -.02), a + (.085, .05 * (1 - t), .02)], [.022, .018, .004], "dark", 4, n=3, mirror=True)
	# slim clean legs under the wool, two padded toes
	r.loft([(1.0, 2.5, 6.4, .85, 1.25), (1.05, 2.55, 5.3, .6, .78), (1.0, 2.6, 4.2, .42, .5), (.98, 2.68, 3.4, .36, .42), (.97, 2.6, 2.6, .26, .31), (.97, 2.55, 1.2, .25, .3), (.97, 2.6, .75, .28, .33), (.97, 2.8, .4, .32, .42)], .35, True)
	r.loft([(1, -4.43, 7, 1, 1.92), (1.15, -4.61, 5.9, .85, 1.62), (1.08, -5.03, 4.7, .5, 1.03), (1, -5.42, 3.8, .33, .48), (1, -5.42, 3.3, .3, .38), (1, -5.12, 2.3, .25, .3), (1, -4.97, 1.2, .25, .3), (1, -4.92, .75, .28, .33), (1, -4.72, .4, .32, .42)], .35, True)
	for x, y in ((.97, 2.95), (1.0, -4.57)):
		for t in (-.16, .16):
			r.lump((x + t, y + .08, .22), (.17, .45, .24), (0, 0, -t * 30), .05, True)
			r.strand([(x + t, y + .42, .3), (x + t, y + .6, .24), (x + t * 1.05, y + .74, .06)], [.11, .09, .02], "hoof", 6, n=4, mirror=True)
	r.loft([(0, -5.9, 9.0, .5, .5), (0, -6.5, 8.8, .5, .5), (0, -6.8, 7.9, .42, .42), (0, -6.75, 7.0, .2, .2)], .35)
	r.dent(lambda P: .1 * (S.ridges(np.stack([P[:, 0] * 1.5, P[:, 1] * 1.3, P[:, 2] * .55], 1) * 1.1, 2, 4) * 2 - 1) * sm(P[:, 2], 5.2, 6.2) * (1 - sm(P[:, 1], 3.4, 4.6)))
	n0 = len(r.cards)
	down = lambda P, N: np.stack([.15 * P[:, 0], -.35 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1)
	wool = lambda P: 1. * (P[:, 2] > 5.1) * ~((P[:, 2] < 5.8) & (np.abs(P[:, 0]) < .4)) * ((P[:, 2] < 12.4) | (P[:, 1] < 5.6))
	plume(r, wool, down, lambda P: np.where(P[:, 2] > 9.8, .7, np.where(P[:, 2] < 6.6, 1.5, 1.35)), .24, 620, .37, .11)
	gen = np.random.default_rng(3)
	for i in range(26):   # the bush of the tail
		a = np.array((.35 * gen.random(), -6.0 - .8 * gen.random(), 9.1 - 1.3 * gen.random()))
		r.card([a, a + (.3 * gen.random(), -.45, -.2), a + (.3 * gen.random(), -.5, -1.3), a + (.1, -.3, -2.1)], .5, (.5, -1, .3))
	with head_of(r):
		plume(r, lambda P: 1. * (P[:, 2] < 15.1) * ((P[:, 1] < 6.2) | ((P[:, 2] < 12.95) & (P[:, 1] < 6.6))), down, .5, .15, 130, .22, .12)
		plume(r, lambda P: 1. * (P[:, 2] > 14.7) * (P[:, 1] < 6.75) * (P[:, 1] > 5.9) * (P[:, 0] < .5), lambda P, N: np.stack([.5 * P[:, 0], .6 + 0 * P[:, 0], .2 + 0 * P[:, 0]], 1), .38, .14, 26, .17, .5)
		# light short fur over the face, lying back from the nose, parted round the eye, the nostrils and the lips
		def face(P):
			eye = np.linalg.norm((P - (.84, 7.18, 14.15)) * (.5, 1, 1), axis=1)
			lips = (P[:, 1] > 7.9) & (np.abs(P[:, 2] - np.interp(P[:, 1], (8.02, 8.3, 8.6, 9.3), (13.17, 13.09, 13.06, 13.02))) < .1)
			nose = np.linalg.norm(P - (0, 9.2, 13.4), axis=1)
			return 1. * (P[:, 1] > 6.1) * (P[:, 2] < 14.98) * (eye > .36) * (nose > .36) * ~lips 
		plume(r, face, lambda P, N: P - (0, 9.9, 13.5), .36, .13, 360, .14, .0, hug=.5)
	mirrored(r, n0)
	r.light = 1.95
	r.most = dict(head=5200)
	return r, 16.7, 6.9, 6000, (0, 7.2, 14.4), 5.4


def horse():
	r = Rough((-3.2, -8.0, -0.3), (3.2, 12.4, 13.6), 0.09)
	q = lambda x, y: (3.6 - (x - 770) / 82, (1075 - y) / 82)      # points read off the photo of the whole horse from the side; only the neck is carried a little higher
	r.profile([q(*a) for a in ((740, 240), (820, 262), (900, 290), (1000, 285), (1100, 270), (1200, 253), (1300, 236), (1360, 237), (1420, 265), (1480, 312), (1505, 380), (1503, 440), (1480, 525), (1430, 590), (1350, 620), (1275, 592), (1235, 622), (1185, 651), (1120, 675), (1050, 688), (970, 690), (900, 684), (830, 674), (760, 664), (700, 655), (660, 635), (625, 590))]
		+ [(5.75, 6.65), (6.2, 7.42), (6.7, 8.05), (7.3, 8.55), (7.95, 8.82), (8.5, 9.3), (9.0, 10.3), (9.1, 11.4), (8.5, 11.85), (7.6, 11.72), (6.5, 11.35), (5.2, 10.75)],
		[(-5.0, 8.4, .95), (-4.4, 7.4, 1.3), (-3.6, 9.2, 1.3), (-3.4, 7.5, 1.75), (-1.6, 7.6, 1.85), (-1.5, 9.6, 1.2), (.5, 7.0, 2.0), (.5, 9.2, 1.35), (.5, 4.9, 1.45), (2.6, 7.4, 1.85), (3.2, 9.7, .62), (2.8, 5.4, 1.35), (4.3, 7.3, 1.5), (4.8, 5.8, 1.25), (5.4, 6.8, 1.1), (5.0, 9.0, 1.05), (5.6, 10.6, .5), (6.5, 9.3, .78), (7.0, 11.2, .46), (7.8, 10.4, .68), (7.0, 8.9, .66), (7.8, 9.3, .56), (8.6, 11.3, .58)], k=.3, round_=.95, most=1.9)
	r.lump((.8, -3.3, 8.3), (.95, 1.8, 1.2), (10, 0, 0), .9, True)
	r.lump((.72, 4.3, 6.7), (.72, .8, 1.0), k=.6, mirror=True)
	r.lump((1.2, 3.2, 7.4), (.6, 1.1, 1.7), (20, 0, 0), .6, True)          # shoulder
	def p(x, y):      # the side photo of the head, turned down to where it is carried
		a, b = (585 - x) / 137, (260 - y) / 137
		return 9.38 + .982 * a + .191 * b, 10.42 - .191 * a + .982 * b
	with r.fine((-2.0, 7.4, 6.7), (2.0, 12.2, 13.3), .026):
		# a long lean face: flat forehead, straight nose, a deep round jaw, wide soft nostrils
		r.profile([p(*a) for a in ((700, 130), (640, 143), (600, 168), (560, 195), (510, 225), (450, 268), (400, 310), (345, 352), (300, 385), (260, 420), (225, 460), (205, 500), (195, 550), (187, 590), (190, 615), (205, 637), (225, 647),
			(250, 653), (280, 660), (310, 657), (332, 645), (345, 615), (390, 600), (450, 582), (510, 563), (570, 555), (640, 557), (690, 550), (730, 530), (755, 500), (765, 450), (760, 380), (760, 300), (750, 200), (735, 150))],
			[(*p(x, y), w) for x, y, w in ((585, 260, .8), (650, 260, .8), (700, 450, .76), (620, 480, .7), (540, 480, .5), (500, 400, .54), (480, 500, .46), (400, 400, .48), (400, 540, .42), (300, 500, .46), (240, 520, .5), (230, 600, .44), (300, 620, .42),
			(560, 215, .6), (660, 170, .6), (450, 300, .46), (730, 250, .72), (450, 350, .52), (300, 420, .42))], k=.2, round_=.85, most=.6)
		r.loft([(.48, 9.65, 10.7, .06, .05), (.66, 9.44, 10.75, .09, .08), (.69, 9.12, 10.75, .09, .08), (.6, 8.75, 10.7, .05, .05)], .3, True)       # brow
		r.loft([(.7, *p(530, 300), .06, .06), (.58, *p(480, 355), .08, .07), (.28, *p(415, 420), .07, .06)], .3, True)       # the long edge of the cheekbone
		r.lump((.4, 11.44, 8.1), (.2, .3, .34), (-25, 0, -20), .14, True)      # wide soft nostrils
		r.lump((.47, 11.62, 8.1), (.13, .24, .22), (-25, 0, -35), .05, True, dig=True)
		r.lids((.84, 9.38, 10.42), .195, (.92, .38, 0), tilt=-20, open=.7, heavy=1.25, bags=1, socket=.9)
		leaf(r, (.4, 8.42, 11.3), (.76, 8.62, 12.75), (.22, .29, .32, .28, .17, .05), .12, 32, .6)
		r.mouth([p(352, 568), p(300, 600), p(250, 637), p(175, 690)], gape=18, up=.1, down=.09, inset=.09, back=.35, teeth=[(.44, .2, .07, .05, True), (.44, .52, .07, .05, True), (.44, .2, .07, .05, False), (.44, .5, .07, .05, False)], tip=.4)
	r.loft([(1.05, 3.5, 7.0, .8, 1.35), (1.15, 3.55, 5.8, .64, .88), (1.1, 3.62, 4.7, .45, .54), (1.05, 3.7, 3.8, .34, .4), (1.04, 3.68, 3.4, .33, .36), (1.03, 3.55, 2.4, .22, .28), (1.03, 3.53, 1.4, .23, .28), (1.03, 3.58, 1.0, .3, .33), (1.03, 3.76, .62, .27, .32)], .4, True)
	r.loft([(.95, -3.9, 7.6, 1, 1.35), (1.15, -3.78, 6.77, .9, 1.25), (1.15, -3.6, 5.9, .74, .98), (1.1, -3.64, 5.06, .52, .68), (1.06, -3.97, 4.1, .34, .53), (1.05, -4.2, 3.48, .31, .47), (1.04, -4.26, 2.6, .23, .34), (1.03, -4.19, 1.5, .23, .28), (1.03, -4.15, 1, .29, .33), (1.03, -4.0, .62, .28, .33)], .4, True)
	hoof(r, 1.03, 3.9, .37, .46, .54)
	hoof(r, 1.03, -3.86, .37, .46, .54)
	r.light = .55
	# the mane: long fine hair from the crest, falling down one side of the neck
	gen = np.random.default_rng(9)
	n = 150
	for i in range(n):
		t = i / (n - 1)
		y = np.interp(t, (0, .12, 1), (8.42, 8.1, 2.5))
		c = r.parts["head"] if y > 7.7 else r.c
		s = np.linspace(0, 5, 260)
		P = np.array((-.03 * (i % 3), y, 13.2)) - s[:, None] * (0, 0, 1)
		v = map_coordinates(c.d, ((P - c.lo) / c.step).T, order=1, mode="nearest")
		k = np.nonzero(v < 0)[0]
		if not len(k):
			continue
		p = P[k[0]]
		L = np.interp(t, (0, .1, .35, .65, .85, 1), (1.7, 2.3, 2.9, 3.1, 2.8, 1.5)) * (.85 + .3 * gen.random())
		side = -1
		pts, q = [p - (0, 0, .06)], p + (side * .22, -.04, .1 * min(1, .2 + 5 * t))
		pts.append(q)
		for s_ in (.35, .7, 1.0):
			z = p[2] - L * s_
			h = P = np.array((side * 4, y - .32 * L * s_ + gen.normal(0, .06), z))
			w = np.linspace(0, 4, 200)
			Q = h + w[:, None] * (-side, 0, 0)
			cc = r.parts["head"] if Q[0, 1] > 7.7 and z > 7.0 else r.c
			v = map_coordinates(cc.d, ((Q - cc.lo) / cc.step).T, order=1, mode="nearest")
			k = np.nonzero(v < 0)[0]
			x = Q[k[0]][0] if len(k) else side * .5
			pts.append(np.array((x + side * (.15 + .05 * (i % 3)), h[1], z)))
		r.card(pts, .46, (side, 0, .25))
	for i in range(22):   # forelock, down between the eyes
		x, L, pts = .3 * (gen.random() * 2 - 1), .75 + .45 * gen.random(), []
		for j, u in enumerate((0, .3, .65, 1.0)):
			c, z = r.parts["head"], 11.48 - L * u * 1.25
			w = np.linspace(0, 5, 400)
			Q = np.array((x * (.5 + .9 * u) + .12 * u, 12.1, z)) - w[:, None] * (0, 1, 0)
			k = np.nonzero(map_coordinates(c.d, ((Q - c.lo) / c.step).T, order=1, mode="nearest") < 0)[0]
			if len(k):
				pts.append(Q[k[0]] + (0, .03 + .05 * math.sin(math.pi * u), .03))
		if len(pts) == 4:
			crown = r.ray((x * .5 - .1, 8.36, 14), (0, 0, -1), 6)      # it starts behind the poll, between the ears
			if crown is not None:
				pts = [crown + (0, 0, -.02), (crown + pts[0]) / 2 + (0, .08, .1)] + pts
			r.card(pts, .22, (.2 * x, .8, .6))
	# tail: full and long from the dock
	r.loft([(0, -4.7, 9.15, .36, .34), (0, -5.3, 8.85, .28, .28), (0, -5.62, 8.05, .2, .2), (0, -5.72, 6.9, .1, .1)], .45)
	for i in range(48):
		a = math.tau * i / 48 * 5
		q = np.array((math.cos(a), math.sin(a), 0))
		z = 8.4 - 1.4 * (i % 6) / 5
		y = np.interp(z, (7.0, 8.1, 8.4), (-5.72, -5.66, -5.56))
		L = z - .7 - .9 * gen.random()
		r.card([(.2 * q[0], y + .16 * q[1], z), (.46 * q[0], y - .12 + .42 * q[1], z - L * .3), (.52 * q[0], y - .1 + .5 * q[1], z - L * .68), (.14 * q[0], y - .05 + .16 * q[1], z - L)], .5, q + (0, 0, .05))
	# the hair begins on the croup itself and lies down over the dock
	for i in range(30):
		x = .34 * (2 * ((i * .618) % 1) - 1)
		t = (i % 5) / 4
		p = r.ray((x, -5.5 + .9 * t, 12), (0, 0, -1), 8) if t > .45 else r.ray((x, -10, 8.2 + 1.1 * t), (0, 1, 0), 8)
		if p is None:
			continue
		end = 1.6 + 1.2 * gen.random()
		back = np.array((x * 1.2, min(p[1] - .22, -5.7), p[2] - .5))
		r.card([p + (0, .02, .03), back, (x * 1.5, -6.05, .6 * back[2] + .4 * end), (x * 1.3, -6.05, .25 * back[2] + .75 * end), (x * .5, -5.9, end)], .36, (x, -.8, .5))
	r.most = dict(head=8500, hoof=500)
	return r, 10.1, 5.6, 7000, (0, 9.8, 9.8), 7.0


def donkey():
	r = Rough((-3.2, -8.0, -0.3), (3.2, 11.4, 16.6), 0.09)
	# narrow and level: flat withers, a straight back, a short sloping croup, the belly round and low
	r.loft([(0, -4.9, 7.55, .95, 1.2), (0, -3.9, 7.6, 1.45, 1.75), (0, -1.9, 7.25, 1.7, 2.05), (0, .7, 6.95, 1.85, 2.4), (0, 2.9, 7.2, 1.55, 2.15), (0, 4.2, 7.35, 1.2, 1.7)], .4)
	r.lump((.7, -3.6, 8.15), (.85, 1.45, 1.1), k=.7, mirror=True)
	r.lump((0, 2.5, 9.0), (.45, 1.5, .5), k=.8)
	r.lump((.62, 4.0, 6.7), (.62, .8, .95), k=.6, mirror=True)
	r.lump((1.05, 2.8, 7.3), (.55, 1.1, 1.5), (20, 0, 0), .6, True)
	# a thick straight neck, carried lower than a horse's
	r.loft([(0, 3.1, 8.0, 1.0, 1.75), (0, 4.5, 9.05, .85, 1.6), (0, 5.8, 10.3, .74, 1.42), (0, 6.75, 11.3, .68, 1.28), (0, 7.5, 11.95, .6, 1.0)], .7)
	# the head is laid out along its straight front line: t down the face from the poll, o back into the head from it
	h = lambda t, o: (8.15 + .56 * t - .83 * o, 12.85 - .83 * t - .56 * o)
	R_ = lambda t, w, d, o=0: (0, *h(t, d + o), w, d)
	with r.fine((-2.1, 6.3, 7.3), (2.1, 11.3, 16.5), .035):
		r.loft([R_(-.1, .6, .7, .12), R_(.5, .8, .98), R_(1.2, .9, 1.14), R_(1.9, .8, 1.1), R_(2.6, .62, .86), R_(3.3, .54, .68), R_(3.85, .55, .6), R_(4.2, .55, .5, .06)], .25, sq=2.5)
		r.loft([(0, *h(2.0, 1.75), .5, .5), (0, *h(2.7, 1.5), .42, .42), (0, *h(3.3, 1.3), .38, .34), (0, *h(3.75, 1.18), .36, .26)], .25)     # lower jaw
		r.lump((.51, *h(1.35, 1.5)), (.37, .95, 1.06), (-25, 0, 0), .3, True)          # the big flat cheek
		e = h(1.3, .52)
		r.loft([(.5, *h(1.0, .16), .06, .06), (.72, *h(1.0, .32), .1, .09), (.82, *h(.97, .62), .1, .09), (.74, *h(.95, 1.0), .05, .05)], .3, True)       # heavy brow
		r.loft([(.84, *h(1.75, .6), .07, .07), (.66, *h(2.3, .62), .08, .08), (.5, *h(2.9, .6), .03, .03)], .3, True)
		r.lump((.3, *h(4.0, .42)), (.29, .32, .36), (-25, 0, 0), .16, True)           # wide square muzzle
		r.lump((0, *h(4.22, .72)), (.42, .28, .26), k=.16)
		r.lump((0, *h(4.05, 1.1)), (.4, .36, .27), (-25, 0, 0), .15)
		r.lump((.5, *h(4.12, .28)), (.15, .25, .27), (-30, 0, -34), .05, True, dig=True)
		r.lids((.93, *e), .22, (.92, .36, .02), tilt=-24, open=.62, heavy=1.35, bags=1, socket=.9)
		leaf(r, (.42, 7.55, 12.75), (1.2, 7.35, 15.75), (.27, .4, .48, .47, .34, .05), .1, 30, .65)
		r.mouth([h(3.2, 1.12), h(3.6, .99), h(3.95, .87), h(4.9, .56)], gape=18, up=.1, down=.09, inset=.1, back=.35, teeth=[(.68, .2, .08, .055, True), (.66, .52, .08, .055, True), (.72, .2, .08, .055, False), (.7, .5, .08, .055, False)], tip=.58)
	# slim straight legs with plain big knees and hocks
	r.loft([(.88, 3.3, 6.7, .72, 1.2), (.95, 3.35, 5.6, .55, .78), (.92, 3.4, 4.5, .4, .48), (.9, 3.47, 3.65, .34, .4), (.9, 3.45, 3.25, .32, .36), (.9, 3.34, 2.3, .21, .26), (.9, 3.33, 1.4, .22, .26), (.9, 3.37, 1.05, .28, .31), (.9, 3.5, .66, .24, .28)], .4, True)
	r.loft([(.85, -4.07, 7, .88, 1.73), (1, -4.28, 5.8, .72, 1.48), (.96, -4.7, 4.8, .46, 1.02), (.92, -5.13, 4, .31, .541), (.91, -5.23, 3.55, .31, .42), (.9, -4.98, 2.5, .22, .29), (.9, -4.85, 1.45, .23, .27), (.9, -4.8, 1.05, .29, .32), (.9, -4.64, .66, .25, .29)], .4, True)
	hoof(r, .9, 3.6, .3, .38, .62)
	hoof(r, .9, -4.54, .3, .38, .62)
	r.light = .6
	gen = np.random.default_rng(4)

	def top(x, y):
		c = r.parts["head"] if y > 6.6 else r.c
		P = np.array((x, y, 14.2)) - np.linspace(0, 6, 400)[:, None] * (0, 0, 1)
		k = np.nonzero(map_coordinates(c.d, ((P - c.lo) / c.step).T, order=1, mode="nearest") < 0)[0]
		return P[k[0]] if len(k) else None
	# the mane stands straight up in furry tufts, from between the ears to the withers
	n = 189
	for i in range(n):
		t = i / (n - 1)
		y = np.interp(t, (0, 1), (8.1, 2.6)) + gen.normal(0, .03)
		p = top((-.13, .13, 0)[i % 3], y)
		if p is None:
			continue
		u = np.array((0, -.5, .86)) if y < 7.4 else np.array((0, np.interp(y, (7.4, 8.1), (-.4, .35)), .95))
		L = np.interp(t, (0, .08, .3, .7, 1), (.7, 1.0, 1.2, .95, .35)) * (.8 + .35 * gen.random())
		lean = np.array((.1 * (i % 3 - 1) + gen.normal(0, .05), gen.normal(0, .12), 0))
		a = math.radians((0, 38, -38)[(i // 3) % 3])
		r.card([p - u * .12, p + u * L * .35, p + u * L * .7 + lean * .4, p + u * L + lean], .4, (math.cos(a), math.sin(a), 0))
	# a thin cow-like tail with a brush at the end
	r.loft([(0, -5.3, 8.5, .28, .3), (0, -5.85, 8.0, .2, .22), (0, -6.05, 6.8, .15, .15), (0, -6.1, 5.4, .12, .12), (0, -6.08, 4.6, .07, .07)], .22)
	for i in range(30):
		a = math.tau * i / 30 * 5
		q = np.array((math.cos(a), math.sin(a), 0))
		z = 5.7 - 1.1 * (i % 5) / 4
		L = 1.9 + 1.0 * gen.random()
		r.card([(.06 * q[0], -6.1 + .06 * q[1], z), (.24 * q[0], -6.12 + .24 * q[1], z - L * .3), (.28 * q[0], -6.12 + .28 * q[1], z - L * .7), (.07 * q[0], -6.08 + .07 * q[1], z - L)], .32, q + (0, 0, .05))
	r.most = dict(head=7500, hoof=500)
	return r, 9.5, 3.55, 7000, (0, 8.7, 12.2), 8.6


def tiger():
	r = Rough((-4, -15.6, -0.3), (4, 12.6, 13.6), 0.1)
	# the longest of the cats: a long level body, shoulders standing over the back, strong straight forelegs
	r.loft([(0, -7.6, 7.6, 1.3, 1.65), (0, -6.0, 7.5, 1.8, 2.4), (0, -2.8, 7.0, 1.95, 2.8), (0, .9, 6.85, 2.05, 3.0), (0, 3.9, 7.1, 1.95, 2.95), (0, 5.3, 7.5, 1.65, 2.4)], .5)
	r.lump((.72, 4.7, 9.5), (.6, 1.5, .85), k=.8, mirror=True)
	p = lambda x, y: (12.0 - (x - 388) / 100, 8.85 - (y - 440) / 100)      # points read off the side photo of the head; the lines are the ones Alex drew on it
	# the neck: its top runs down from behind the ears to the shoulders, its front from the throat to the chest
	r.profile([p(*a) for a in ((700, 175), (780, 182), (845, 205), (900, 248), (980, 318), (1050, 352), (1130, 378), (1250, 392), (1330, 480), (1330, 800), (1240, 960), (1040, 980), (950, 940), (912, 850), (885, 750), (850, 690), (790, 628), (740, 585), (690, 480))],
		[(*p(x, y), w) for x, y, w in ((740, 350, 1.5), (850, 250, 1.35), (850, 400, 1.62), (850, 600, 1.35), (1000, 320, 1.4), (1000, 500, 1.75), (1000, 800, 1.5), (1200, 400, 1.3), (1200, 600, 1.95), (1200, 900, 1.8))], k=.45, round_=.85, most=1.4)
	cat_legs(r, 1.5, 5.15, -5.5, 6.9, 7.0, -9.25, 1.06, [(1.2, -7.0, 7.0, 1.15, 2.2), (1.5, -6.85, 5.6, 1.06, 1.85), (1.5, -7.1, 4.5, .84, 1.32), (1.46, -7.8, 3.4, .6, .88), (1.45, -8.42, 2.45, .48, .64), (1.45, -8.3, 1.5, .48, .54), (1.45, -8.0, .9, .56, .6), (1.45, -7.5, .55, .72, .92)])   # knee forward, hock back
	r.lump((0, 6.25, 5.3), (.9, .55, .9), (-25, 0, 0), .5)      # the breastbone, closing the dip in the middle of the chest
	with r.fine((-3.0, 6.3, 5.6), (3.0, 12.6, 13.5), .042):
		r.profile([p(*a) for a in ((845, 208), (780, 176), (720, 166), (660, 168), (620, 181), (580, 200), (545, 222), (518, 250), (499, 280), (478, 311), (455, 344), (430, 374), (408, 401), (397, 425), (402, 455),
			(425, 486), (431, 505), (446, 530), (463, 554), (485, 575), (515, 583), (550, 576), (590, 558), (640, 547), (690, 556), (740, 582), (790, 625), (850, 690), (905, 640), (915, 420), (895, 280))],
			[(*p(x, y), w) for x, y, w in ((740, 200, 1.5), (740, 300, 1.72), (740, 450, 1.66), (740, 540, 1.3), (650, 200, 1.4), (650, 300, 1.55), (650, 400, 1.58), (650, 490, 1.38), (580, 235, 1.2), (580, 310, 1.15),
			(580, 400, 1.3), (580, 480, 1.2), (580, 540, .85), (520, 285, .78), (520, 350, .68), (520, 420, .8), (520, 490, 1.08), (520, 560, .6), (460, 375, .54), (460, 430, .64), (460, 490, .98), (470, 545, .56), (415, 430, .44), (425, 480, .5),
			(900, 400, 1.7), (850, 600, 1.35), (850, 220, 1.45))], k=.15, round_=.7, most=.95)
		r.lump((.5, *p(468, 502)), (.55, .54, .44), (20, 0, -8), .2, True)       # whisker pads, leaning back under the nose
		r.loft([(.32, *p(528, 272), .12, .12), (.64, *p(540, 268), .22, .2), (1.0, *p(574, 270), .21, .19), (1.28, *p(625, 292), .09, .09)], .3, True)   # brow
		r.loft([(.75, *p(535, 385), .1, .08), (1.1, *p(580, 385), .12, .1), (1.4, *p(640, 365), .1, .1)], .5, True)
		r.lids((.61, *p(552, 322)), .28, (.42, .9, .06), tilt=8, open=.54, heavy=1.4, bags=1, socket=.55, back=.52)
		eye_ridge(r, (.61, *p(552, 322)), (.42, .9), .46, .34, (172, -50), (.05, .14), .08)
		face_lines(r, p(0, 322)[1], 9.6, [((-.12, -.3, -.64, -1.15, -1.4, -2.0, -2.2), (.52, .6, .79, 1.05, 1.03, .9, .6), .09), ((-.0, -.2, -.55, -1.0), (.5, .42, .51, .6), .06)], (.4, 1.2, .24, 1.0, .45, .09))      # the blue lines Alex drew
		r.lump((0, *p(500, 562)), (.46, .34, .22), (15, 0, 0), .15)      # the chin stands out under the lips
		r.groove([(0, p(0, 486)[1]), (0, p(0, 528)[1])], .025, k=.05, near=1)
		r.groove([(0, p(0, 530)[1]), (.28, p(0, 543)[1]), (.57, p(0, 538)[1]), (.8, p(0, 522)[1])], .035, k=.05, mirror=True, near=1.6)
		leaf(r, (1.2, *p(715, 285)), (2.28, *p(700, 185)), (.46, .55, .61, .62, .58, .48, .1), .15, 36, .5, k=.22)
		r.mouth([p(600, 520), p(560, 538), p(500, 541), p(370, 520)], gape=30, up=.2, down=.18, inset=.13, bow=((0, .03), (.28, -.1), (.57, -.05), (.8, .1)),
			teeth=[(.5, .7, .3, .08, False), (.48, .62, .24, .07, True)], tip=.52)
		nose = nose_pad(r, p(0, 418)[1], .78, .95, 10.6)
	r.loft([(0, -8.3, 8.0, .46, .48), (0, -9.5, 6.8, .33, .33), (0, -10.7, 5.2, .29, .29), (0, -12.2, 4.3, .27, .27), (0, -13.8, 4.4, .25, .25), (0, -14.8, 5.1, .17, .17)], .45)
	n0 = len(r.cards)
	with head_of(r):
		# the ruff makes the width of the face: it starts as short hair just behind the eyes, with no edge, grows longer towards the jaw
		# and stands out to the side and down to a point beside it
		front = lambda P: 10.35 - .4 * sm(-(P[:, 2] - 1.35), -7.6, -6.6)
		deep = lambda P: sm(front(P) - P[:, 1], 0, .8) * (1 - .9 * sm(-P[:, 1], -7.1, -6.2))
		ear = lambda P: np.hypot(P[:, 1] - p(705, 0)[0], P[:, 2] - p(0, 222)[1]) > .6
		ruff = lambda P: sm(front(P) - P[:, 1], 0, .7) * (P[:, 1] > 6.6) * ~((P[:, 1] > 6.7) & (P[:, 2] < 7.5) & (P[:, 0] < 1.1)) * ((P[:, 2] - 1.35) < 9.9 - .9 * sm(-P[:, 1], -8.2, -7.4)) * (P[:, 0] > .05) * ear(P)
		flow = lambda P, N: np.stack([.1 + 1.2 * deep(P) * sm(P[:, 0], .5, 1.2), -.9 + .4 * deep(P), -.35 - .5 * sm(-(P[:, 2] - 1.35), -8.6, -6.9)], 1)
		side = lambda P: sm(P[:, 0], .6, 1.3)
		long_ = lambda P: np.interp((P[:, 2] - 1.35), (4.6, 5.3, 6.0, 6.8, 7.5, 8.2, 9.0), (1.45, 2.0, 2.2, 2.15, 1.95, 1.5, .8)) * side(P) + 1.15 * (1 - side(P))
		plume(r, ruff, flow, lambda P: (.9 + (long_(P) - .9) * deep(P)) * (1 - .7 * sm(P[:, 1], 6.8, 7.5) * sm(-(P[:, 2] - 1.35), -6.7, -5.9) * (1 - sm(P[:, 0], .9, 1.5))) * side(P) + 1.15 * (1 - side(P)) * (1 - .75 * sm(P[:, 1], 6.8, 7.5)), lambda P: (.09 + .13 * deep(P)), 1080, lambda P: np.interp(front(P) - P[:, 1], (0, .5, 1.0), (.16, .15, .165)), .03, rows=4, hug=.5, stand=lambda P: .75 * deep(P) * side(P))
	e0, t0, l0, a0 = np.array((.61, *p(552, 322))), p(395, 445), p(0, 536)[1], p(705, 222)
	def bare(P):
		eye = (np.linalg.norm(P - e0, axis=1) < .44) & (P[:, 2] < e0[2] + .27)
		tip = (P[:, 1] > t0[0] - 1) & nose(P)
		return eye | tip | ((P[:, 1] > 9.9) & (np.abs(P[:, 2] - l0) < .09)) | ((P[:, 0] > 1.15) & (np.hypot(P[:, 1] - a0[0], P[:, 2] - a0[1] - .15) < .62) & (P[:, 1] > a0[0] - .02))
	pelt(r, lambda P: (P[:, 1] > 6.5) & (P[:, 2] > 5.85), bare, np.array((0, 13.0, p(0, 530)[1])), lambda P: P[:, 1] > -14.5, lip=np.array((0, p(435, 0)[0], l0)), face=1500, clear=.3, pads=(10.7, p(0, 440)[1]), brow=(.8, *p(552, 322)))
	mirrored(r, n0)
	r.light = 3.2
	r.most = dict(head=6500, nose=1600)
	return r, 10.4, 4.3, 5000, (0, 9.6, 9.4), 7.0


def iguana():
	r = Rough((-3.9, -17.8, -0.15), (3.9, 8.4, 6.6), 0.075)
	# propped on its front legs: a slab-sided body, higher than wide, running without a break into a very long tail
	r.loft([(0, -3.4, 1.35, .75, .85), (0, -2.0, 1.75, 1.05, 1.15), (0, -.2, 2.1, 1.22, 1.35), (0, 1.6, 2.55, 1.15, 1.4), (0, 3.0, 3.1, .95, 1.25), (0, 4.1, 3.75, .8, 1.05)], .4)
	r.loft([(0, -3.0, 1.35, .74, .85), (0, -5.0, .95, .52, .62), (0, -8.0, .6, .36, .44), (0, -11.5, .36, .24, .3), (0, -15.0, .2, .13, .16), (0, -17.4, .1, .05, .06)], .3, n=60)
	p = lambda x, y: (6.08 + (500 - x) / 195, 4.76 - (y - 290) / 195)      # points read off the side photo of the head
	with r.fine((-1.7, 3.5, 2.0), (1.7, 8.3, 6.3), .027):
		# a tall blunt wedge: shelf over the eye, heavy jowls, straight lipped mouth
		r.profile([p(*a) for a in ((560, 198), (500, 206), (440, 212), (380, 205), (340, 207), (300, 230), (270, 265), (245, 310), (215, 345), (180, 370), (165, 400), (163, 440), (175, 480), (186, 505), (192, 532), (215, 560), (260, 596), (330, 620),
			(420, 628), (500, 638), (600, 660), (700, 675), (780, 665), (860, 640), (940, 600), (970, 500), (940, 380), (860, 290), (760, 230), (680, 205), (620, 194))],
			[(*p(x, y), w) for x, y, w in ((500, 290, .78), (650, 300, .86), (750, 450, .84), (420, 300, .64), (330, 250, .44), (350, 400, .6), (250, 400, .44), (190, 420, .36), (300, 540, .48), (500, 480, .78), (500, 580, .62), (650, 560, .86), (750, 600, .9), (900, 450, .84), (900, 580, .8), (250, 560, .36))], k=.15, round_=.7, most=.6)
		r.loft([(.42, 6.85, 4.8, .1, .1), (.6, 6.4, 4.97, .15, .14), (.66, 5.95, 5.01, .17, .15), (.64, 5.45, 4.94, .1, .1)], .28, True)
		r.lids((.78, 6.08, 4.76), .225, (.93, .33, .12), tilt=0, open=.72, heavy=1.2, bags=2, socket=.9, back=.5)
		r.lump((.32, *p(238, 402)), (.12, .15, .11), k=.08, mirror=True)           # swollen nostrils
		r.lump((.41, *p(234, 402)), (.06, .09, .055), k=.03, mirror=True, dig=True)
		# the smooth plate under the ear, and the eardrum above it
		r.lump((.97, 4.78, 3.42), (.14, .42, .42), (0, 0, 0), .05, True)
		def rings(P):
			a = np.hypot(P[:, 1] - 4.78, P[:, 2] - 3.42)
			b = np.hypot(P[:, 1] - 5.05, P[:, 2] - 4.48)
			return (np.abs(P[:, 0]) > .5) * (-.045 * np.exp(-((a - .47) / .05) ** 2) - .05 * (1 - sm(b, .18, .26)))
		r.dent(rings)
		clear = lambda P: sm(np.hypot(P[:, 1] - 4.78, P[:, 2] - 3.42), .48, .56) * sm(np.hypot(P[:, 1] - 5.05, P[:, 2] - 4.48), .26, .34) * sm(np.sqrt((np.abs(P[:, 0]) - .74) ** 2 + (P[:, 1] - 6.08) ** 2 + (P[:, 2] - 4.76) ** 2), .32, .44)
		r.plates(lambda P: sm(P[:, 1], 4.0, 4.5) * clear(P) * (P[:, 2] > 3.0), lambda P: np.interp(P[:, 1], (4.4, 5.6, 7.0), (.24, .3, .26)), .034, .07)
		r.mouth([p(535, 437), p(440, 474), p(350, 489), p(230, 496), p(120, 500)], gape=20, up=.14, down=.12, inset=.11, deep=.35, back=.3, tip=.7)
	with r.on("flap", ((-.5, 3.4, .9), (.5, 7.0, 4.2), .035)):     # the dewlap: a thin hanging sail
		r.loft([(0, 6.3, 3.5, .1, .2), (0, 5.9, 3.0, .09, .62), (0, 5.3, 2.6, .09, .95), (0, 4.6, 2.7, .1, 1.0), (0, 4.0, 3.0, .12, .8)], .05)
	for i, (y, z) in enumerate(((6.35, 3.3), (6.2, 2.95), (6.02, 2.6), (5.8, 2.25), (5.52, 1.95))):
		r.strand([(0, y - .15, z + .05), (0, y + .12, z - .1), (0, y + .2, z - .34)], [.11, .07, .01], "flap_spine", 5, .6, up=(1, 0, 0), n=4)
	# the crest: curved spines, tallest at the nape, smaller down the back and out along the tail
	y = 4.95
	while y > -11:
		t = (4.95 - y) / 16
		L = np.interp(t, (0, .04, .1, .35, .5, 1), (.6, 1.1, 1.25, .85, .5, .15))
		c = r.parts["head"] if y > 3.95 else r.c
		z = np.linspace(6.2, 0, 500)
		P = np.stack([0 * z, 0 * z + y, z], 1)
		k = np.nonzero(map_coordinates(c.d, ((P - c.lo) / c.step).T, order=1, mode="nearest") < 0)[0]
		if len(k):
			b = P[k[0]]
			w = .11 + .07 * L
			r.strand([b - (0, 0, .1), b + (0, -.1 * L, .5 * L), b + (0, -.42 * L, .88 * L), b + (0, -.85 * L, 1.02 * L)], [w, w * .8, w * .45, .01], "feather", 5, .5, up=(1, 0, 0), n=6)
		y -= np.interp(t, (0, .4, 1), (.34, .36, .42))
	# sprawled legs with long separate toes
	r.loft([(.75, 2.7, 2.5, .55, .75), (1.5, 2.3, 2.1, .46, .52), (2.1, 2.1, 1.6, .38, .42), (2.25, 2.55, 1.0, .33, .34), (2.3, 3.0, .45, .24, .24), (2.35, 3.2, .25, .27, .2)], .3, True)
	fingers(r, (2.35, 3.25, .2), [(1.7, 3.6, .1), (2.0, 4.15, .1), (2.45, 4.35, .1), (2.95, 4.1, .1), (3.15, 3.45, .1)], .105, .8, .28, .12, "dark")
	r.loft([(.6, -2.6, 1.5, .7, .8), (1.4, -2.2, 1.75, .62, .7), (2.2, -1.6, 1.65, .46, .52), (2.35, -2.2, 1.15, .4, .42), (2.25, -3.1, .6, .27, .28), (2.3, -3.25, .32, .27, .24), (2.5, -2.8, .22, .28, .2)], .3, True)
	fingers(r, (2.5, -2.75, .2), [(1.95, -2.0, .1), (2.35, -1.3, .1), (2.85, -1.0, .1), (3.4, -1.2, .1), (3.45, -2.5, .1)], .11, .8, .28, .12, "dark")
	# folds of skin on the neck and behind the arm
	r.dent(lambda P: -.045 * (1 - np.abs(np.sin(P[:, 1] * 3.2 - P[:, 2] * 1.1 + .7 * np.sin(P[:, 2] * 2)))) ** 4 * sm(P[:, 1], 2.2, 3.0) * (1 - sm(P[:, 1], 4.0, 4.5)))
	r.most = dict(head=8500, flap=700)
	return r, 5.5, 1.4, 7000, (0, 5.7, 4.1), 5.2


def baboon():
	r = Rough((-2.9, -6.8, -0.2), (2.9, 8.0, 11.4), 0.075)
	# an olive baboon on all fours: shoulders higher than the hips, long straight arms, a thick cape of hair
	r.loft([(0, -3.7, 6.5, 1.0, 1.2), (0, -2.7, 6.45, 1.35, 1.6), (0, -.6, 6.45, 1.45, 1.75), (0, 1.4, 6.75, 1.65, 2.1), (0, 2.5, 7.2, 1.5, 2.05)], .4)
	r.loft([(0, 1.8, 7.9, 1.5, 1.7), (0, 3.0, 8.4, 1.45, 1.65), (0, 3.8, 8.9, 1.3, 1.45)], .7)
	p = lambda x, y: (5.6 + (x - 707) / 98, 9.2 - (y - 337) / 98)
	with r.fine((-2.1, 3.0, 6.2), (2.1, 7.9, 11.0), .032):
		# a long dog-like muzzle, ridged down both sides, under a hard straight brow; small eyes set close
		r.profile([p(*a) for a in ((735, 325), (728, 300), (690, 280), (620, 268), (550, 275), (500, 310), (480, 380), (490, 460), (540, 530), (610, 565), (690, 572), (760, 568), (800, 566), (825, 560), (841, 545), (853, 522), (862, 508), (865, 490),
			(873, 472), (868, 461), (850, 450), (800, 416), (760, 385), (745, 365), (734, 347))],
			[(*p(x, y), w) for x, y, w in ((700, 300, .75), (707, 337, .6), (600, 320, 1.05), (540, 400, 1.1), (650, 400, .95), (720, 400, .56), (700, 480, .6), (620, 500, .95), (780, 440, .53), (780, 510, .55), (850, 480, .46), (840, 530, .43), (740, 550, .54), (660, 555, .62), (560, 500, .95), (735, 350, .3))], k=.15, round_=.85, most=.6)
		# the muzzle is one rounded block; behind it the cheek falls into a hollow. Its edge is the line Alex drew on the side photo
		edge = curve(np.array([(*p(x, y), 0) for x, y in ((694, 366), (707, 374), (734, 391), (764, 402), (783, 421), (792, 443), (798, 473), (799, 500))]), 200)[:, :2]
		def hollow(P):
			q = P[:, 1:]
			d2 = ((q[:, None] - edge[None, ::4]) ** 2).sum(2)
			i = d2.argmin(1)
			t = np.gradient(edge[::4], axis=0)[i]
			v = q - edge[::4][i]
			inside = t[:, 0] * v[:, 1] - t[:, 1] * v[:, 0] < 0      # under and behind the line
			d = np.sqrt(d2.min(1))
			lo = p(0, 500)[1]
			return -.27 * inside * sm(d, -.02, .3) * (1 - sm(d, .5, 1.05)) * sm(P[:, 2], lo + .1, lo + .9) * sm(np.abs(P[:, 0]), .15, .3)
		r.dent(hollow)
		r.loft([(0, *p(737, 312), .2, .15), (.35, *p(732, 313), .2, .16), (.64, *p(708, 318), .17, .14), (.84, *p(675, 330), .1, .1)], .25, True)         # the brow, a level shelf
		r.lids((.35, *p(722, 341)), .155, (.5, .85, .02), tilt=-3, open=.6, heavy=1.2, bags=2, socket=.95, back=.55)
		r.loft([(.5, *p(716, 370), .06, .06), (.68, *p(690, 378), .07, .07), (.82, *p(655, 380), .07, .07)], .32, True)      # cheekbone
		r.lump((0, *p(858, 468)), (.29, .15, .13), (-25, 0, 0), .14)            # the nose stands out past the lip
		r.lump((.13, *p(874, 474)), (.075, .12, .06), (0, 30, 0), .03, True, dig=True)
		r.lump((.22, *p(866, 482)), (.035, .09, .1), (0, -20, 0), .03, True, dig=True)      # the nostril runs on down the side
		r.mouth([p(742, 528), p(785, 521), p(830, 519), p(905, 518)], gape=24, up=.13, down=.13, inset=.1, back=.35,
			teeth=[(.42, .7, .3, .06, False), (.46, .56, .2, .05, True), (.52, .2, .07, .04, False), (.52, .2, .07, .04, True)], tip=.6)
		r.lump((1.42, *p(524, 342)), (.2, .33, .52), (8, 0, 22), .06, True)             # ears, mostly lost in the hair
		r.lump((1.64, *p(530, 345)), (.12, .2, .36), (8, 0, 22), .04, True, dig=True)
	# arms and legs: hands flat, back feet flat and long
	r.loft([(1.25, 2.0, 7.0, .78, 1.1), (1.4, 1.95, 5.6, .62, .78), (1.38, 1.8, 4.4, .46, .54), (1.34, 1.9, 2.8, .38, .43), (1.32, 2.05, 1.2, .27, .29), (1.32, 2.2, .6, .29, .32), (1.32, 2.55, .3, .36, .26)], .35, True)
	fingers(r, (1.32, 2.6, .24), [(1.02, 3.3, .12), (1.24, 3.48, .12), (1.46, 3.46, .12), (1.68, 3.26, .12), (.88, 2.75, .12)], .12, .9, .12, .08, "dark")
	r.loft([(1, -3.09, 6.3, .95, 1.56), (1.25, -3.09, 5, .75, 1.48), (1.22, -3.19, 3.9, .52, 1.27), (1.2, -3.52, 2.7, .42, .817), (1.2, -3.88, 1.5, .28, .32), (1.2, -4.08, .7, .3, .36), (1.2, -3.93, .36, .34, .32), (1.22, -3.13, .28, .36, .25), (1.25, -2.53, .24, .38, .22)], .35, True)
	fingers(r, (1.25, -2.35, .22), [(1.0, -1.65, .12), (1.22, -1.5, .12), (1.44, -1.5, .12), (1.64, -1.7, .12), (.8, -2.2, .12)], .125, .9, .12, .06, "dark")
	r.lump((.42, -4.55, 6.55), (.42, .22, .5), (-14, 0, -12), .1, True)            # the bare seat pads
	# tail: up at the root, then broken over and hanging
	r.loft([(0, -4.5, 7.5, .32, .32), (0, -5.1, 8.3, .26, .26), (0, -5.75, 8.35, .24, .24), (0, -6.1, 7.5, .22, .22), (0, -6.2, 5.8, .2, .2), (0, -6.15, 4.2, .17, .17)], .25)
	furry(r, lambda P: sm(P[:, 2], 1.2, 2.4) * .8, .8, .045)
	n0 = len(r.cards)
	def flow(P, N):
		x, y, z = P.T
		return np.stack([.12 * x, -.75 + 0 * x, -.75 + 0 * x], 1)
	plume(r, lambda P: 1. * (P[:, 2] > 4.5) * (P[:, 1] > -4.6) * ~((P[:, 1] < -4.3) & (P[:, 2] < 7.2) & (P[:, 1] > -5)) * (P[:, 1] < 4.1), flow, lambda P: np.where(P[:, 2] > 4.5, np.interp(P[:, 1], (-1, 1, 3), (.9, 1.2, 1.3)), .5), .22, 720, lambda P: np.where(P[:, 1] < .3, .255, .3), .06, hug=.5)
	with head_of(r):    # hair swept back from the brow and out from the cheeks; the face stays bare
		def on(P):
			x, y, z = P.T
			bare = (y > np.interp(z, (6.9, 7.5, 8.5, 9.2, 9.45), (5.35, 5.5, 5.5, 5.35, 5.6))) & (z < 9.38) & ((x < .72) | (y > 5.75))
			ear = np.hypot((y - 3.72) / .5, (z - 9.15) / .66) < 1
			return 1. * ~bare * ~(ear & (x > 1)) * (z > 6.4)
		def sweep(P, N):
			x, y, z = P.T
			lo = sm(-z, -9.2, -8.2)
			return np.stack([.5 * x + .3 * lo, -.9 + .2 * lo, .35 - 1.0 * lo], 1)
		for i in range(13):   # the fringe that stands over the brow
			x = .7 * i / 12
			p = r.ray((x, 7.5, 9.38 - .12 * x * x), (0, -1, 0), 6)
			if p is not None:
				r.card([p - (0, .05, .03), p + (.05 * x, .14, .06), p + (.2 * x, .1, .22), p + (.3 * x, -.2, .42)], .3, (.2 * x, 1, .3))
		plume(r, on, sweep, .75, .15, 420, .17, .12, hug=.5)
	plume(r, lambda P: 1. * (P[:, 2] > .8) * (P[:, 2] <= 4.6) * (P[:, 1] < 4) * (P[:, 1] > -4.9), lambda P, N: np.stack([0 * P[:, 0], -.35 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1), .62, .15, 330, .2, .03, hug=.5)
	mirrored(r, n0)
	r.light = 2.6
	r.most = dict(head=7200)
	return r, 10.2, 3.5, 5600, (0, 5.3, 8.6), 5.8


def rhino():
	r = Rough((-5.3, -10.0, -0.3), (5.3, 12.0, 11.9), 0.11)
	# a white rhino: a wide barrel on short pillars, humped over the shoulders, the head slung low
	r.loft([(0, -7.2, 7.1, 2.0, 2.3), (0, -6.1, 6.95, 2.9, 2.95), (0, -5.0, 6.5, 3.6, 3.15), (0, -2.6, 6.4, 4.5, 3.3), (0, .4, 6.35, 4.75, 3.35), (0, 3.2, 6.5, 4.1, 3.2), (0, 4.7, 6.55, 3.1, 2.85)], .5)
	r.dent(lambda P: -.55 * np.exp(-((np.abs(P[:, 0]) - 2.3) / 1.0) ** 2) * sm(P[:, 2], 7.6, 9.0) * sm(P[:, 1], -6.5, -5.0) * (1 - sm(P[:, 1], 4.2, 5.4)))   # the flanks fall away from the spine like a roof
	r.loft([(0, 4.6, 8.9, .7, .8), (0, 2.0, 9.05, .5, .75), (0, -.4, 8.9, .5, .75), (0, -3.0, 9.05, .55, .75), (0, -5.6, 8.5, .7, .7)], .8)
	r.lump((0, 3.4, 9.0), (.8, 1.7, 1.4), k=1.0)              # two peaks: over the shoulders and over the hips
	r.lump((0, -3.5, 9.1), (.75, 1.5, 1.4), k=.8)
	r.loft([(0, 4.0, 7.1, 2.9, 2.9), (0, 5.7, 6.8, 2.25, 2.7), (0, 7.0, 6.5, 1.6, 2.2)], .9)
	# the head, read off the side photo Alex drew the outline on: it hangs steeply, the brow nearly upright, the jaw a long slant
	p = lambda x, y: (5.25 + (x - 1040) / 92, (985 - y) / 92 + 1.3)
	with r.fine((-2.8, 6.0, 1.0), (2.8, 10.7, 10.9), .05):
		r.profile([p(*a) for a in ((1385, 345), (1340, 322), (1290, 318), (1230, 345), (1170, 420), (1122, 520), (1112, 600), (1125, 700), (1160, 780), (1215, 850), (1270, 910), (1325, 966), (1380, 980), (1430, 962), (1466, 937), (1480, 890),
			(1482, 830), (1474, 760), (1444, 700), (1416, 625), (1396, 540), (1386, 450), (1384, 390))],
			[(*p(x, y), w) for x, y, w in ((1340, 345, .95), (1330, 440, 1.5), (1230, 430, 1.7), (1180, 560, 1.98), (1300, 560, 1.68), (1370, 560, 1.08), (1290, 690, 1.66), (1180, 700, 1.9), (1380, 700, 1.16), (1440, 720, .76), (1230, 820, 1.42),
			(1320, 820, 1.42), (1420, 820, 1.2), (1300, 920, 1.3), (1390, 925, 1.42), (1450, 925, 1.36), (1465, 870, 1.15), (1370, 968, .9))], k=.2, round_=.75, most=1.1)
		r.lump((.95, *p(1440, 915)), (.6, .42, .42), k=.22, mirror=True)           # square upper lip
		r.loft([(.78, *p(1352, 640), .12, .1), (1.18, *p(1322, 650), .17, .14), (1.47, *p(1280, 664), .15, .13), (1.57, *p(1240, 690), .08, .08)], .28, True)     # brow
		r.lids((1.6, *p(1290, 697)), .2, (.9, .42, .05), tilt=-10, open=.58, heavy=1.5, bags=3, socket=1.0)
		r.loft([(1.3, *p(1462, 896), .1, .13), (1.48, *p(1436, 908), .18, .2), (1.48, *p(1412, 928), .09, .12)], .08, True, dig=True)
		for i in range(3):      # folds over the nostrils, behind the lips and under the eye
			r.groove([p(1470 - 20 * i, 868 - 16 * i), p(1424 - 26 * i, 874 - 12 * i), p(1378 - 24 * i, 912 - 12 * i)], .035, side=True, k=.12, out=.3)
		r.groove([(-.8, p(0, 868)[1]), (0, p(0, 862)[1]), (.8, p(0, 868)[1])], .04, k=.12, near=2, out=.3)
		r.groove([p(1262, 735), p(1240, 765), p(1205, 785)], .035, side=True, k=.15, out=.4)
		r.mouth([p(1338, 925), p(1372, 938), p(1420, 944), p(1530, 944)], gape=18, up=.16, down=.14, inset=.14, back=.35, tip=.6)
		# ears: tubes on stalks, the rim pointed
		r.loft([(1.12, *p(1240, 430), .4, .4), (1.28, *p(1252, 372), .36, .34)], .25, True)
		leaf(r, (1.26, *p(1256, 395)), (2.65, *p(1274, 262)), (.34, .5, .66, .7, .5, .14), .13, 32, .75, k=.2)
	horn = lambda L: ([(0, *p(x, y)) for x, y, _ in L], [w for *_, w in L])
	r.strand(*horn(((1385, 770, .8), (1440, 792, .88), (1520, 806, .74), (1606, 796, .52), (1680, 748, .34), (1732, 685, .18), (1755, 636, .03))), "beak", 14, .8, up=(0, -.3, 1), n=18)
	r.strand(*horn(((1410, 672, .62), (1466, 646, .44), (1508, 614, .22), (1534, 578, .03))), "beak", 12, .85, up=(0, -.5, .8), n=10)
	# legs: pillars, baggy at the knee, three broad nails
	r.loft([(2.2, 3.3, 5.4, 1.4, 1.85), (2.3, 3.4, 3.9, 1.22, 1.45), (2.2, 3.55, 2.7, .96, 1.08), (2.15, 3.5, 1.6, .84, .88), (2.15, 3.55, .9, .88, .94), (2.15, 3.65, .35, 1.0, 1.08)], .5, True)
	# the back leg, the outline Alex drew: wide from the hip to the knee, then in to the hock with its bump behind, and out to the foot
	r.loft([(1.9, -6.4, 7.3, 1.7, 1.85), (2.2, -6.5, 5.5, 1.65, 1.89), (2.25, -6.45, 4.6, 1.5, 1.62), (2.2, -6.95, 3.86, 1.15, 1.14), (2.15, -7.45, 3.25, .92, .86), (2.15, -7.72, 2.62, .84, .82), (2.15, -7.68, 1.86, .78, .65), (2.15, -7.6, 1.38, .78, .55), (2.15, -7.56, .8, .86, .72), (2.15, -7.5, .33, .97, 1.0)], .7, True)
	with r.on("hoof"):
		for y in (3.65, -7.5):
			for q in (-1, 0, 1):
				r.lump((2.15 + q * .66, y + .95 - abs(q) * .42, .27), (.35, .27, .32), (0, 0, -q * 42), .03, True)
	# the heavy folds of hide: behind the head, before and behind the shoulder, down the thigh, round the legs
	def fold(P):
		x, y, z = P.T
		g = lambda d, w: np.exp(-(d / w) ** 2)
		over = lambda d, w, deep, puff: puff * g(d - 2.6 * w, 1.9 * w) - deep * g(d, w)     # a crease with the hide rolled over it, on the side where d > 0
		side = sm(np.abs(x), .9, 1.7)
		a = over(-(y - 5.25 - .3 * np.sin(z * .8)), .17, .3, .16) * sm(z, 3.2, 4.4) * (1 - .6 * sm(z, 8.5, 10))           # the collar where the neck meets the shoulders
		b = over(z - 4.75 + .12 * (y - 3.3) ** 2 + .07 * np.sin(y * 3.1) + .1 * (np.abs(x) - 2.5), .17, .32, .13) * side * sm(y, .7, 1.9) * (1 - sm(y, 5.3, 5.9))             # the body hangs over the top of the front leg
		c = over(y - 1.15 + .2 * (z - 5), .16, .2, .1) * (1 - sm(z, 6.2, 8.2)) * sm(z, 3.0, 3.8) * side                       # behind the shoulder
		d = over(-(y + 4.35 - .1 * (z - 5) + .1 * np.sin(z * 2.1)), .17, .3, .2) * (1 - sm(z, 6.8, 8.4)) * sm(z, 2.7, 3.5) * side                   # the thigh in front
		h = over(z - 4.0 - .3 * (y + 6), .13, .07, .03) * side * (1 - sm(y, -6.4, -5.2))                                      # across the back of the thigh
		i = sum(-.2 * g(y - q - .1 * (z - 6), .15) for q in (-3.5, -2.7, -1.9)) * sm(z, 4.6, 5.8) * (1 - sm(z, 7.8, 8.9)) * side   # folds over the ribs
		e = .07 * (1 - np.abs(np.sin(z * 3.6 + .8 * np.sin(y * 2 + x)))) ** 4 * (1 - sm(z, 2.9, 3.6)) * sm(z, .8, 1.1)
		f = .11 * (1 - np.abs(np.sin(y * 3.0 - z * .5 + .5 * np.sin(z * 1.3)))) ** 3 * sm(y, 5.4, 5.7) * (1 - sm(z, 7.0, 8.6))
		return a + b + c + d + h + i - e - f
	r.dent(fold)
	r.dent(lambda P: -.03 * sm(P[:, 1], 5.9, 6.1))     # the body dips under the edge of the head
	r.loft([(0, -8.5, 7.9, .32, .28), (0, -9.15, 6.8, .2, .19), (0, -9.2, 5.2, .15, .14), (0, -9.05, 4.4, .12, .11)], .25)
	for i in range(10):
		a = math.tau * i / 10
		r.card([(.06 * math.cos(a), -9.05 + .06 * math.sin(a), 4.7), (.16 * math.cos(a), -9.07 + .16 * math.sin(a), 4.1), (.08 * math.cos(a), -9.03 + .08 * math.sin(a), 3.5)], .26, (math.cos(a), math.sin(a), 0))
	r.light = .5
	r.most = dict(head=8500, hoof=700)
	return r, 10, 7.1, 6800, (0, 9.0, 5.3), 9.6


ALL = dict(Cow=cow, Koala=koala, GiantTortoise=tortoise, Armadillo=armadillo, Vulture=vulture, Warthog=warthog, Meerkat=meerkat, Giraffe=giraffe, Lion=lion, Elephant=elephant,
	Chicken=chicken, Sheep=sheep, Ostrich=ostrich, Buffalo=buffalo,
	Hippo=hippo, Anaconda=anaconda, Jaguar=jaguar, Zebra=zebra,
	Gazelle=gazelle, Hyena=hyena, KingCobra=king_cobra, Cheetah=cheetah,
	Frog=frog, Rabbit=rabbit, Turkey=turkey, Pig=pig, Llama=llama,
	Horse=horse, Donkey=donkey, Tiger=tiger, Iguana=iguana, Baboon=baboon, Rhino=rhino)
TONE = dict(thigh=(.36, .31, .27), shank=(.36, .31, .27), foot=(.36, .31, .27), dark=(.11, .095, .085), comb=(.34, .17, .15), leg=(.44, .38, .28), fur=(.3, .25, .2), body=(.36, .31, .27), head=(.36, .31, .27), flap=(.36, .31, .27), hair=(.33, .28, .24), feather=(.28, .235, .20), horn=(.72, .66, .54), hoof=(.13, .11, .10), nose=(.10, .085, .08), ear=(.12, .10, .09),
	beak=(.42, .40, .35), shell=(.30, .255, .215), eye=(.012, .01, .009), inner=(.20, .055, .055), tongue=(.42, .16, .16), tooth=(.75, .70, .58))


def short_coat(m, tone, knee, k, face=False):
	"""Very fine short hair on the skin itself, without a single triangle more: streaks along the body, down the legs."""
	t, ln = m.node_tree, m.node_tree.links.new
	p = t.nodes["Principled BSDF"]
	at = t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
	both = []
	if face:      # finer still, and lying back from the nose
		turn = t.nodes.new("ShaderNodeMapping")
		turn.inputs["Rotation"].default_value = (math.radians(35), 0, 0)
		ln(at, turn.inputs["Vector"])
		at, z0 = turn.outputs["Vector"], at
	else:
		z0 = at
	for s in ((20, 2.6, 20), (20, 2.6, 20)) if face else ((9, 1.3, 8), (9, 8, 1.3)):
		mp, n = t.nodes.new("ShaderNodeMapping"), t.nodes.new("ShaderNodeTexNoise")
		mp.inputs["Scale"].default_value = [v / k / 2.2 for v in s]
		n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 4, .65
		ln(at, mp.inputs["Vector"])
		ln(mp.outputs["Vector"], n.inputs["Vector"])
		both.append(n.outputs["Fac"])
	z, r1, mix = t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeMix")
	ln(z0, z.inputs[0])
	ln(z.outputs["Z"], r1.inputs["Value"])
	r1.inputs["From Min"].default_value, r1.inputs["From Max"].default_value = knee - .6 * k, knee + .8 * k
	ln(r1.outputs["Result"], mix.inputs["Factor"])
	ln(both[1], mix.inputs[2])
	ln(both[0], mix.inputs[3])
	c, b = t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeBump")
	c.inputs["From Min"].default_value, c.inputs["From Max"].default_value, c.inputs["To Min"].default_value, c.inputs["To Max"].default_value = .32, .68, .6, 1.22
	ln(mix.outputs[0], c.inputs["Value"])
	v = t.nodes.new("ShaderNodeHueSaturation")
	v.inputs["Color"].default_value = (*tone, 1)
	ln(c.outputs["Result"], v.inputs["Value"])
	ln(v.outputs["Color"], p.inputs["Base Color"])
	b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = (.55, .035 * k) if face else (.9, .07 * k)
	ln(mix.outputs[0], b.inputs["Height"])
	ln(b.outputs["Normal"], p.inputs["Normal"])


def render(name, out, res=640, samples=16):
	bpy.ops.wm.read_factory_settings(use_empty=True)
	global LAST
	r, units, studs, tris, head, hs = LAST = ALL[name]()
	k = studs / units
	obs = r.objects(tris, k)
	sc = bpy.context.scene
	total = 0
	for o, what in obs:
		if getattr(r, "rise", 0):
			o.data.transform(Matrix.Translation((0, 0, r.rise * k)))
		m = bpy.data.materials.get(what) or bpy.data.materials.new(what)
		p = m.node_tree.nodes["Principled BSDF"]
		p.inputs["Base Color"].default_value = (*TONE[what.split("_")[0]], 1)
		if what == "fur":
			t = m.node_tree.nodes.new("ShaderNodeTexImage")
			t.image = bpy.data.images.load(hair_picture(f"{out}/{name}_hair{os.getpid()}.png"))
			h = m.node_tree.nodes.new("ShaderNodeHueSaturation")
			h.inputs["Value"].default_value = getattr(r, "light", 1.0)
			m.node_tree.links.new(t.outputs["Color"], h.inputs["Color"])
			m.node_tree.links.new(h.outputs["Color"], p.inputs["Base Color"])
			m.node_tree.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
		p.inputs["Roughness"].default_value = .12 if what == "eye" else .8
		if getattr(r, "velvet", False) and what == "head":
			short_coat(m, TONE["head"], 0, k, True)
		if getattr(r, "short", None) is not None and what == "body":
			short_coat(m, TONE["body"], (r.short + getattr(r, "rise", 0)) * k, k)
		o.data.materials.append(m)
		if "inner" in o.data.attributes:  # the lining of the mouth
			nt, base = m.node_tree, p.inputs["Base Color"]
			at, ramp, mx = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMapRange"), nt.nodes.new("ShaderNodeMixRGB")
			at.attribute_name = "inner"
			ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .4, .6
			nt.links.new(at.outputs["Fac"], ramp.inputs["Value"])
			nt.links.new(ramp.outputs["Result"], mx.inputs[0])
			if base.is_linked:
				nt.links.new(base.links[0].from_socket, mx.inputs[1])
			else:
				mx.inputs[1].default_value = base.default_value
			mx.inputs[2].default_value = (*TONE["inner"], 1)
			nt.links.new(mx.outputs[0], base)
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
	shots = dict(side=((-1, .0, .06), c, span * 1.06), front=((0, 1, .08), c, max(hi[0] - lo[0], hi[2] - lo[2]) * 1.15), three=((-.8, .85, .32), c, max(hi[2] - lo[2], .73 * (hi[0] - lo[0]) + .69 * (hi[1] - lo[1])) * 1.12),
		rear=((0, -1, .3), c, (max(hi[0] - lo[0], hi[2] - lo[2])) * 1.25), top=((0, -.5, 1), c, span * 1.1), back=((-.75, -.85, .4), c, span * 1.05), head=((-.75, .8, .12), h, hs * k), face=((0, 1, .0), h, hs * k), profile=((-1, 0, .0), h, hs * k),
		open=((-.75, .8, -.02), h, hs * k), openside=((-1, 0, .0), h, hs * k), openface=((0, 1, .0), h, hs * k))
	only = os.environ.get("SHOTS", "side,front,three,back,head,face,profile,open,openside,openface").split(",")
	gaping = False
	for n, (v, at, w) in shots.items():
		if n not in only or (n.startswith("open") and not r.jaw):
			continue
		if n.startswith("open") and not gaping:  # drop the jaw
			gaping = True
			up = np.array((0, 0, getattr(r, "rise", 0)))      # the joint is where the head was drawn, before the animal was lifted onto its feet
			g.hide_render = r.whole   # a snake lifts its head to gape
			for o, _ in obs:
				if "jaw" in o.data.attributes:
					a = np.empty(len(o.data.vertices), np.float32)
					o.data.attributes["jaw"].data.foreach_get("value", a)
					o.data.vertices.foreach_set("co", ((r.jaw.swing(S.co(o) / k - up, -a * r.jaw.gape) + up) * k).astype(np.float32).ravel())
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
