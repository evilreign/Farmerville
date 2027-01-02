"""Rough clay shapes of animals, for an OK before the colours, the rig and the clips are made (see rough_shapes.py).

A Rough is built from lofts (a line with its own half width and half depth at each place), lumps and strands.
Coordinates: the animal looks along +Y, its left side is at -X. Units are free; `height` scales it to studs.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
import random

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

import sculpt as S


def curve(pts, n):
	return S.through(pts, n)


def unfold(o):
	"""Decimating can leave a lone triangle folded over its neighbours, which shows as a bright nick. Ease those flat (not the toes)."""
	import bmesh
	b = bmesh.new()
	b.from_mesh(o.data)
	low = .12 * max(v.co.z for v in b.verts)
	for _ in range(6):
		b.normal_update()
		bad = [f for f in b.faces if f.calc_center_median().z > low and any(g.normal.dot(f.normal) < .4 for e in f.edges for g in e.link_faces if g is not f)]
		if not bad:
			break
		for v in {v for f in bad for v in f.verts if not v.is_boundary}:
			near = [e.other_vert(v).co for e in v.link_edges]
			v.co = v.co * .4 + sum(near, near[0] * 0) * (.6 / len(near))
	b.to_mesh(o.data)
	b.free()
	o.data.update()


class Jaw:
	"""A mouth that works. The head is drawn shut; here it is cut along the lips, hollowed and meshed with the jaw hanging open, so that it has real
	lips and an inside, then folded shut. `weight` says how much of each point goes with the jaw bone, which turns about `hinge`, the corner of the mouth.
	line: the lips seen from the side, (y, z) from the corner to past the front. gape: degrees. up, down: how high and deep the hollow is; inset: how
	thick the lips are; deep: how far under the lips the jaw ends, over a neck; bow: how much the lips rise or dip to the sides, (x, height); bare: a clay of what lies before the chin; chin: where the jaw ends, if a trunk or a hanging lip lies before it; back: how far behind the corner the throat gives, in lengths of the mouth."""
	def __init__(self, clay, line, gape=20, up=.12, down=.12, inset=.12, back=.55, chin=None, start=.1, deep=9, bow=((0, 0), (1, 0)), bare=None, flat=False, wide=None):
		L = np.array(line, float)
		self.c, self.gape, self.up, self.down, self.inset, self.chin = clay, gape, up, down, inset, chin
		self.hinge = np.array((0, *L[0]))
		self.wide = wide      # half the lips' width: past it the cheeks stretch instead of parting
		self.bare, self.flat = bare, flat      # flat: the room inside does not follow the bow of the lips, for a muzzle whose upper lips hang far down
		self.bow = np.array(bow, float)
		t = math.atan2(L[-1, 1] - L[0, 1], L[-1, 0] - L[0, 0])
		self.f, self.u = np.array((0, math.cos(t), math.sin(t))), np.array((0, -math.sin(t), math.cos(t)))
		q = np.c_[np.zeros(len(L)), L] - self.hinge
		self.la, self.lb = q @ self.f, q @ self.u
		self.long = self.la[-1]
		self.back, self.start, self.deep = back * self.long, start * self.long, deep * self.long

	def dist(self, P):
		return map_coordinates(np.clip(self.c.d, -3, 3), ((P - self.c.lo) / self.c.step).T, order=1, mode="constant", cval=3.0)

	def ab(self, P):
		q = P - self.hinge
		a = q @ self.f
		return a, q @ self.u - np.interp(a, self.la, self.lb) - np.interp(np.abs(P[:, 0]), self.bow[:, 0], self.bow[:, 1])

	def swing(self, P, deg):
		"""Turns points about the hinge; + shuts."""
		t = np.radians(deg)
		q = P - self.hinge
		c, k = np.cos(t), np.sin(t)
		return np.stack([q[:, 0], q[:, 1] * c - q[:, 2] * k, q[:, 1] * k + q[:, 2] * c], 1) + self.hinge

	def give(self, a, b):
		return sm(-b, .04 * self.long, .22 * self.long) * sm(a, -self.back, 0) * (1 - sm(-b, self.deep, 1.5 * self.deep))

	def room(self, P, depth, a, b, low=False):
		if self.flat:
			b = b + np.interp(np.abs(P[:, 0]), self.bow[:, 0], self.bow[:, 1])
			slope = sm(a, 0, .3 * self.long)      # the floor and the palate fall away from the corner: no wall across the throat
			return np.maximum(np.maximum(self.dist(P) + self.inset, (-b if low else b - .45 * depth) - depth * slope * (1 if low else .55)), .03 * self.long - a)
		return np.maximum(np.maximum(self.dist(P) + self.inset, np.abs(b) - depth), self.start - a)

	def trunk(self, P):
		c = self.bare
		return map_coordinates(np.clip(c.d, -3, 3), ((P - c.lo) / c.step).T, order=1, mode="constant", cval=3.0)

	def nape(self, a, b):
		"""What stays behind when the jaw drops: everything under a slope from the corner of the mouth down to the throat."""
		return b + self.deep - (self.deep - .12 * self.long) * (1 - sm(a, -.1 * self.long, .35 * self.long))

	def web(self, d, neck):
		"""The throat runs on into the neck."""
		k = .05 * self.long
		return np.minimum(d, neck) - np.maximum(k - np.abs(d - neck), 0) ** 2 / (4 * k)

	def halves(self, P):
		a, b = self.ab(P)
		cut = -b if self.chin is None else np.minimum(-b, (self.chin + .03) * self.long - a)
		d = self.dist(P)
		up = np.maximum(d, cut)
		if self.bare is not None:  # only the trunk or the lip lies before the jaw, not the chin's own clay
			up = np.maximum(d, np.minimum(-b, self.trunk(P) - .05))
		up = np.maximum(up, -self.room(P, self.up, a, b))
		neck = np.maximum(d, self.nape(a, b))
		C = self.swing(P, self.gape)
		a, b = self.ab(C)
		low = np.maximum(np.maximum(self.dist(C), b), -self.room(C, self.down, a, b, True))
		if self.chin is not None:
			k, e = .12 * self.long, a - self.chin * self.long
			low = np.maximum(low, e) + np.maximum(k - np.abs(low - e), 0) ** 2 / (4 * k)
		low = np.maximum(low, -b - self.deep)
		if self.bare is not None:
			low = np.maximum(low, .03 - self.trunk(C))
		if self.deep < 9 * self.long:
			low = self.web(low, neck)
		return up, low

	def near(self, P, a):
		return (a > -self.back) & (np.linalg.norm(P[:, 1:] - self.hinge[1:], axis=1) < 1.9 * self.long)

	def loose(self, P):
		return np.ones(len(P)) if self.wide is None else 1 - sm(np.abs(P[:, 0]), self.wide, self.wide + .7)

	def field(self, P):
		a, b = self.ab(P)
		near = self.near(P, a)
		d = self.dist(P)
		if near.any():
			d[near] = self.dist(self.swing(P[near], self.give(a[near], b[near]) * self.gape * self.loose(P[near])))
			if self.deep < 9 * self.long:
				k = near & (a <= 0) & (a > -.3 * self.long)
				d[k] = np.minimum(d[k], np.maximum(self.dist(P[k]), self.nape(a[k], b[k])))
			m = near & (a > 0)
			if self.wide is not None:
				m &= np.abs(P[:, 0]) < self.wide
			up, low = self.halves(P[m])
			d[m] = np.minimum(np.minimum(up, low), np.maximum(d[m], a[m]))
		return d

	def weight(self, P):
		"""For points of the open model: 0 head, 1 jaw."""
		w = np.zeros(len(P))
		a, b = self.ab(P)
		m = self.near(P, a) & (b < .3 * self.long)
		if m.any():
			up, low = self.halves(P[m])
			g, am = self.give(a[m], b[m]), a[m]
			own = (low < up).astype(float)
			t = sm(am, 0, .08 * self.long)
			if self.wide is not None:
				g = g * self.loose(P[m])
				t = np.where(np.abs(P[m, 0]) < self.wide, t, 0)
			w[m] = np.where(am > 0, own * t + (1 - t) * g, g) * (1 - sm(-b[m], self.deep, 1.5 * self.deep))
		return w

	def shut(self, P, w, more=.6):
		return self.swing(P, w * (self.gape + more))

	def mesh(self):
		"""The open head: vertices and faces, on the clay's own lattice with room added under it for the jaw."""
		from skimage.measure import marching_cubes
		c = self.c
		k = int(math.ceil(self.long * 1.5 * math.sin(math.radians(self.gape)) / c.step)) + 2
		n, lo = c.n + (0, 0, k), c.lo - (0, 0, k * c.step)
		d = np.empty(n, np.float32)
		Y, Z = np.meshgrid(lo[1] + c.step * np.arange(n[1]), lo[2] + c.step * np.arange(n[2]), indexing="ij")
		half = np.arange(n[0])
		for i in half:
			d[i] = self.field(np.stack([np.full(Y.size, lo[0] + c.step * i), Y.ravel(), Z.ravel()], 1)).reshape(Y.shape)
		d[0], d[-1], d[:, 0], d[:, -1], d[:, :, 0], d[:, :, -1] = 1, 1, 1, 1, 1, 1
		v, f, _, _ = marching_cubes(d, 0.0)
		return v * c.step + lo, f

	def width(self, a, b):
		"""Half the room between the cheeks at a place in the shut mouth."""
		x = np.linspace(0, 4, 200)
		p = self.hinge + self.f * a + self.u * (np.interp(a, self.la, self.lb) + b)
		out = self.dist(np.stack([x, np.full(200, p[1]), np.full(200, p[2])], 1)) > -self.inset
		return float(x[out.argmax()]) if out.any() else 0.0

	def at(self, a, b, x=0.0):
		p = self.hinge + self.f * a + self.u * (np.interp(a, self.la, self.lb) + b)
		return np.array((x, p[1], p[2]))


class Rough:
	def __init__(self, lo, hi, step):
		self.c = S.Clay(lo, hi, step)
		self.box = (lo, hi, step)
		self.parts = {}  # a clay of its own for what gets another colour: a nose, a beak, hooves, a shell
		self.soft = []  # strands: (verts, faces, what)
		self.rng = random.Random(4)
		self.eyes = []
		self.most = {}
		self.cards = []
		self.jaw = None
		self.whole = False
		self.extra = []  # tongue and teeth: (verts, faces, what, on the jaw?)
		self.marks = {}  # middles of the scales and plates, for the paint to follow
		self.cuts = []  # boxes whose clay is modelled finer, in a part of its own

	@contextmanager
	def fine(self, lo, hi, step, what="head"):
		"""Takes the clay inside a box over at a finer step, for a face: eyelids, folds and plates need it. Goes back to the whole body after."""
		main, box = self.c, self.box
		c = S.Clay(lo, hi, step)
		at = [((c.lo[i] + c.step * np.arange(c.n[i])) - main.lo[i]) / main.step for i in range(3)]
		G = np.stack(np.meshgrid(*at, indexing="ij"), 0)
		c.d = map_coordinates(np.clip(main.d, -2, 2), G, order=3, mode="nearest").astype(np.float32)
		self.c, self.box, self.parts[what] = c, (lo, hi, step), c
		self.cuts.append((np.array(lo, float), np.array(hi, float)))
		yield c
		self.c, self.box = main, box

	@contextmanager
	def on(self, what, box=None):
		"""What is added inside goes to its own clay, `what`."""
		main = self.c
		self.c = self.parts.get(what) or S.Clay(*(box or self.box))
		self.parts[what] = self.c
		yield main
		self.c = main

	# -- clay --
	def loft(self, pts, k=0.3, mirror=False, egg=0.0, n=None, dig=False, sq=2.0):
		"""pts: (x, y, z, half width across X, half depth). egg > 0 narrows the top (or the front, on a leg); sq > 2 makes it boxier."""
		for sx in ((1, -1) if mirror else (1,)):
			A = np.array(pts, float)
			A[:, 0] *= sx
			m = n or max(10, len(A) * 7)
			L = curve(A, m)
			L[:, 3:] = np.maximum(np.stack([S.along(A[:, 3], m), S.along(A[:, 4], m)], 1) * 0.35 + L[:, 3:] * 0.65, 0.02)
			C, W, H = L[:, :3], L[:, 3], L[:, 4]
			pad = max(W.max(), H.max()) + k + 0.4
			s, (X, Y, Z) = self.c.window(C.min(0) - pad, C.max(0) + pad)
			T = np.gradient(C, axis=0)
			T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
			best, at = None, None
			for i in range(m - 1):
				a, q = C[i], C[i + 1] - C[i]
				t = np.clip(((X - a[0]) * q[0] + (Y - a[1]) * q[1] + (Z - a[2]) * q[2]) / max(q @ q, 1e-9), 0, 1)
				d = (X - a[0] - q[0] * t) ** 2 + (Y - a[1] - q[1] * t) ** 2 + (Z - a[2] - q[2] * t) ** 2
				if best is None:
					best, at = d, i + t
				else:
					b = d < best
					best, at = np.where(b, d, best), np.where(b, i + t, at)
			lerp = lambda v: np.interp(at, np.arange(m), v).astype(np.float32)
			w, h = lerp(W), lerp(H)
			dx, dy, dz = X - lerp(C[:, 0]), Y - lerp(C[:, 1]), Z - lerp(C[:, 2])
			tx, ty, tz = lerp(T[:, 0]), lerp(T[:, 1]), lerp(T[:, 2])
			al = dx * tx + dy * ty + dz * tz
			if abs(A[:, 3] - A[:, 4]).max() < 1e-6:  # round: no need to know which way is up
				self.c.put(s, (np.sqrt(dx * dx + dy * dy + dz * dz) - w).astype(np.float32), k, dig)
				continue
			# the side axis: X made square to the line, or Y for a line that runs sideways (an ear)
			if np.abs(T[:, 0]).mean() > 0.6:
				ux, uy, uz = -ty * tx, 1 - ty * ty, -ty * tz
			else:
				ux, uy, uz = 1 - tx * tx, -tx * ty, -tx * tz
			un = np.sqrt(ux * ux + uy * uy + uz * uz) + 1e-6
			u = (dx * ux + dy * uy + dz * uz) / un
			vx, vy, vz = ty * uz - tz * uy, tz * ux - tx * uz, tx * uy - ty * ux
			v = -(dx * vx + dy * vy + dz * vz) / un
			if egg:
				w = w * np.clip(1 - egg * np.clip(v / h, -1, 1), 0.25, 1.75)
			r = np.minimum(w, h)
			a, b, c = np.abs(u / w), np.abs(v / h), al / r
			k0 = np.sqrt((a ** sq + b ** sq) ** (2 / sq) + c * c)
			k1 = np.sqrt((u / w ** 2) ** 2 + (v / h ** 2) ** 2 + (c / r) ** 2)
			d = np.where(k0 < 0.05, -r, k0 * (k0 - 1) / np.maximum(k1, 1e-6))
			self.c.put(s, d.astype(np.float32), k, dig)

	def profile(self, line, wide, k=.1, round_=.8, most=.7):
		"""A head cut out along its outline from the side. line: closed (y, z) points traced off a photo, which the middle of the
		shape follows exactly. wide: (y, z, half width) points, blended in between; the edge is rounded over `round_` of the width."""
		from scipy.interpolate import RBFInterpolator, splev, splprep
		from scipy.spatial import cKDTree
		from skimage.measure import points_in_poly
		c = self.c
		L = np.array(line, float)
		t, _ = splprep(np.vstack([L, L[:1]]).T, s=0, per=True, k=3)
		D = np.stack(splev(np.linspace(0, 1, 1500), t), 1)
		ax = [c.lo[i] + c.step * np.arange(c.n[i]) for i in range(3)]
		Q = np.stack(np.meshgrid(ax[1], ax[2], indexing="ij"), -1).reshape(-1, 2)
		q = cKDTree(D).query(Q)[0] * np.where(points_in_poly(Q, D), 1, -1)
		V = np.array(wide, float)
		w = np.clip(RBFInterpolator(V[:, :2], V[:, 2], kernel="thin_plate_spline", smoothing=.002)(Q), V[:, 2].min() * .8, V[:, 2].max() * 1.05)
		R = np.minimum(w * round_, most)
		e = np.maximum(1 - q / R, 0).reshape(1, *c.n[1:])
		G = np.sqrt((ax[0][:, None, None] / w.reshape(1, *c.n[1:])) ** 2 + e ** 2) - 1
		g = np.sqrt(sum(a ** 2 for a in np.gradient(G, c.step)))
		c.put((slice(None),) * 3, np.clip(G / np.maximum(g, .35), -1.5, 1.5).astype(np.float32), k, False)

	def lump(self, at, size, turn=(0, 0, 0), k=0.3, mirror=False, dig=False):
		for sx in ((1, -1) if mirror else (1,)):
			at_, size = (at[0] * sx, at[1], at[2]), np.asarray(size, float)
			pad = size.max() * 1.3 + k * 2 + 0.5
			s, (X, Y, Z) = self.c.window(np.asarray(at_) - pad, np.asarray(at_) + pad)
			M = np.array((Matrix.Rotation(math.radians(turn[2] * sx), 3, "Z") @ Matrix.Rotation(math.radians(turn[1] * sx), 3, "Y") @ Matrix.Rotation(math.radians(turn[0]), 3, "X")).transposed())
			x, y, z = X - at_[0], Y - at_[1], Z - at_[2]
			q = [(M[i][0] * x + M[i][1] * y + M[i][2] * z) / size[i] for i in range(3)]
			k0 = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
			k1 = np.sqrt((q[0] / size[0]) ** 2 + (q[1] / size[1]) ** 2 + (q[2] / size[2]) ** 2)
			d = np.maximum(k0 * (k0 - 1) / np.maximum(k1, 1e-6), np.sqrt(x * x + y * y + z * z) - size.max())  # never nearer than it can be
			self.c.put(s, d.astype(np.float32), k, dig)

	def field(self, fn, k=0.1, dig=False):
		"""Any distance function of (n, 3) points."""
		c = self.c
		G = np.stack(np.meshgrid(*[c.lo[i] + c.step * np.arange(c.n[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
		c.put((slice(None),) * 3, fn(G).reshape(c.n).astype(np.float32), k, dig)

	def dent(self, fn):
		"""Moves the surface out by fn(points) where it lies."""
		c = self.c
		i = np.nonzero(np.abs(c.d) < 0.6)
		P = (np.stack(i, 1) * c.step + c.lo).astype(np.float32)
		c.d[i] -= fn(P).astype(np.float32)

	def value(self, P):
		return map_coordinates(self.c.d, ((np.atleast_2d(P) - self.c.lo) / self.c.step).T, order=1, mode="nearest")

	def normal(self, P):
		e = self.c.step * 1.5
		N = np.stack([self.value(P + np.eye(3)[i] * e) - self.value(P - np.eye(3)[i] * e) for i in range(3)], 1)
		return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)

	def ray(self, p, d, far=8.0):
		"""Where a ray first meets the surface, or None."""
		p, d = np.asarray(p, float), np.asarray(d, float)
		q = p + np.linspace(0, far, 400)[:, None] * d
		v = self.value(q)
		i = np.nonzero(v < 0)[0]
		return q[i[0]] if len(i) else None

	def groove(self, pts, r=0.05, deep=0.3, k=0.06, mirror=False, side=False, near=2.5, out=0.0):
		"""A line cut into the face, as a mouth: (x, z) points seen from the front, or (y, z) seen from the right with side=True."""
		P = curve(np.array([(a, b, 0) for a, b in pts], float), 30)[:, :2]
		hit = [self.ray((20, a, b), (-1, 0, 0), 20) if side else self.ray((a, 20, b), (0, -1, 0), 20) for a, b in P]
		hit = np.array([h for h in hit if h is not None])
		hit = hit[hit[:, 1] > hit[:, 1].max() - near]  # not on the neck behind it
		r = max(r, self.c.step * .8)
		hit = hit[np.r_[True, np.linalg.norm(np.diff(hit, axis=0), axis=1) > 1e-4]]
		rad = r * (.35 + .65 * np.sin(np.linspace(.25, math.pi - .25, len(hit))) ** .6)
		hit = hit + self.normal(hit) * r * out
		for sx in ((1, -1) if mirror or side else (1,)):
			self.c.tube(hit * (sx, 1, 1), rad, k, dig=True, n=len(hit) * 2)

	def snap(self, P, times=6):
		P = np.atleast_2d(np.asarray(P, float))
		for _ in range(times):
			P = P - self.normal(P) * self.value(P)[:, None] * 0.9
		return P

	# -- mouth --
	def mouth(self, line, tongue=.55, tip=.78, teeth=(), **how):
		"""Makes the mouth open along line (see Jaw). tongue: its width as a share of the room. teeth: (share of the way to the front, share of the
		half width, length, radius, on the jaw?)."""
		j = self.jaw = Jaw(self.c, line, **how)
		if tongue:
			n, V = 10, []
			T = np.linspace(.12, tip, 8)
			for i, t in enumerate(T):
				w = max(j.width(t * j.long, -j.down * .5), .02) * tongue * (.8 if i == 0 else .6 if i == len(T) - 1 else 1)
				c = j.at(t * j.long, -j.down * .4)
				h = min(j.down * .5, w * .5)
				if j.flat:      # a width of its own, thinning to a round tip
					w = tongue * (.85, 1, 1, 1, .97, .9, .74, .42)[i]
					h = j.down * .42 * (1, 1, 1, 1, .9, .75, .58, .35)[i]
					c = j.at(t * j.long, -j.down * (.45 * sm(t, 0, .35) - .1 * (i == 7)))
				V += [c + np.array((w * math.cos(q), 0, 0)) + j.u * h * math.sin(q) * (1 if math.sin(q) < 0 else 1 - .35 * math.exp(-(math.cos(q) / .25) ** 2)) for q in np.arange(n) * math.tau / n]
			F = []
			for i in range(len(T) - 1):
				for k in range(n):
					a, b, c, d = i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k
					F += [(a, b, c), (a, c, d)]
			e = (len(T) - 1) * n
			F += [(0, k + 1, k) for k in range(1, n - 1)] + [(e, e + k, e + k + 1) for k in range(1, n - 1)]
			self.extra.append((np.array(V), np.array(F)[:, ::-1], "tongue", True))
		for t, x, long, rad, low in teeth:
			s = 1 if low else -1
			w = x if j.flat else j.width(t * j.long, 0) * x
			for sx in ((1, -1) if x > 0 else (1,)):
				root, n = j.at(t * j.long, -s * (j.down if low else j.up) * .95 * (1 if x else 1), sx * w), 6
				tip = root + j.u * s * long - j.f * long * .12
				mid = root + j.u * s * long * .55
				ring = lambda p, r: [p + np.array((r * math.cos(q), 0, 0)) + j.f * r * math.sin(q) for q in np.arange(n) * math.tau / n]
				V = np.array(ring(root, rad) + ring(mid, rad * .75) + [tip])
				F = [t_ for k in range(n) for t_ in ((k, (k + 1) % n, n + (k + 1) % n), (k, n + (k + 1) % n, n + k), (n + k, n + (k + 1) % n, 2 * n))]
				self.extra.append((V, np.array(F), "tooth", low))

	# -- strands --
	def strand(self, pts, radii, what="hair", sides=5, flat=1.0, up=None, n=None, mirror=False):
		"""A tapering tube, for hair, horn and claws. flat squashes it along `up`."""
		for sx in ((1, -1) if mirror else (1,)):
			A = np.array(pts, float)
			A[:, 0] *= sx
			m = n or max(3, len(A))
			P, R = curve(A, m) if len(A) > 1 else A, S.along(radii, m)
			T = np.gradient(P, axis=0)
			T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
			ref = np.array(up if up is not None else (0.31, 0.2, 0.93), float)
			if up is not None:
				ref[0] *= sx
			V, F = [], []
			for p, t, r in zip(P, T, R):
				b = ref - t * (ref @ t)
				b /= np.linalg.norm(b) + 1e-9
				a = np.cross(t, b)
				if up is None:  # carried along the curve: a fixed direction flips where the tube turns towards it, which crumples a tusk
					ref = b
				for j in range(sides):
					g = math.tau * j / sides
					V.append(p + r * (a * math.cos(g) + b * math.sin(g) * flat))
			for i in range(m - 1):
				for j in range(sides):
					q, w = i * sides + j, i * sides + (j + 1) % sides
					F += [(q, w, w + sides), (q, w + sides, q + sides)]
			for j in range(1, sides - 1):
				F += [(0, j + 1, j), ((m - 1) * sides, (m - 1) * sides + j, (m - 1) * sides + j + 1)]
			self.soft.append((np.array(V), np.array(F), what))

	def coat(self, where, flow, length, width, count, lift=0.25, gap=None, what="hair", flat=0.45, sag=0.0, mirror=False, fine=2.4, hug=1.0, rows=None, stand=None, face=(0, 1, .25)):
		"""Locks of hair growing out of the surface. where(P, N) is how likely a point gets one, flow(P, N) the way it lies;
		length and width may be functions of P. Lock tips stand off the skin by lift x their length, and hang by sag. hug < 1 presses them to the skin.
		stand (0 to 1, or a function of P) lets a lock leave the skin and follow flow freely, turned to be seen from `face`: a ruff or a beard."""
		v, f = self.c.mesh()
		v = v[v[:, 2] > 0.3 - getattr(self, "rise", 0)]
		N = self.normal(v)
		p = np.clip(where(v, N), 0, 1)
		gen = np.random.default_rng(7)
		idx = gen.permutation(len(v))
		idx = idx[gen.random(len(v)) < p[idx]]
		val = lambda q, P: q(P[None])[0] if callable(q) else q
		done, kept = [], []
		for i in idx:
			if len(kept) >= count:
				break
			g = val(gap, v[i]) if gap is not None else val(width, v[i]) * 1.1
			if kept and min(((np.array(kept) - v[i]) ** 2).sum(1)) < g * g:
				continue
			kept.append(v[i])
			done.append(i)
		Fl = flow(v[done], N[done]) if done else []
		for i, d in zip(done, Fl):
			n, P0 = N[i], v[i]
			L, w = val(length, P0) * (0.8 + 0.4 * gen.random()), val(width, P0)
			d = d + gen.normal(0, 0.13, 3)
			st = val(stand, P0) if stand is not None else 0.0
			d = d / (np.linalg.norm(d) + 1e-9)
			d = d - n * (d @ n) * (1 - st)
			d /= np.linalg.norm(d) + 1e-9
			pts = [P0 - n * w * 0.7 - d * w * 0.5]
			for t in (0.35, 0.7, 1.0):
				q = P0 + d * L * t
				s = self.value(q)[0]
				q = q - self.normal(q[None])[0] * min(s, L) * (0.75 * (1 - st) if s > 0 else 1.0)
				q = q + n * (L * lift * t ** 1.3 + w * 0.25 * hug * (1 - t)) + np.array([0, 0, -sag * L * t * t])
				pts.append(q)
			if st:
				n = n * (1 - st) + np.array(face, float) * st
				n /= np.linalg.norm(n) + 1e-9
			if fine:
				self.card(pts, w * fine, n, rows, lift=w * .7 * hug)
			else:
				self.strand(pts, [w, w * 0.9, w * 0.55, w * 0.05], what, 3, flat, up=n, n=4)
		print("   locks", len(done))

	def lids(self, at, r, out=None, tilt=0.0, open=.62, heavy=1.0, socket=1.0, fold=True, back=.55, bags=0):
		"""An eye with what makes it real: a hollow round it, an upper and a lower lid that wrap the ball, and a fold over the upper one.
		at: a place on the side of the head; out: where it looks; tilt > 0 lifts the back corner; open: how far apart the lids are, in radii."""
		at = np.asarray(at, float)
		p = self.snap(at)[0]
		n = np.array(out, float) if out is not None else self.normal(p[None])[0]
		n /= np.linalg.norm(n)
		t = math.radians(tilt)
		f = np.array((0, math.cos(t), -math.sin(t)))
		f -= n * (f @ n)
		f /= np.linalg.norm(f)
		u = np.cross(n, f)
		u *= np.sign(u[2])
		c = p - n * r * back
		if socket:
			self.ball(p + n * r * .75, r * 1.55 * socket, r * .9, dig=True)
		# a full lid over the whole ball, run into the skin, then the opening cut out of it
		self.ball(c, r * (1.16 + .05 * heavy), r * .45)
		wide, hi, lo = 1.04 * r, open * r, open * .86 * r
		def slit(P):
			P = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
			q = P - c
			a, h, d = q @ f, q @ u, q @ n
			top, low = (wide ** 2 + hi ** 2) / (2 * hi), (wide ** 2 + lo ** 2) / (2 * lo)
			return np.maximum(np.maximum(np.hypot(a, h + top - hi) - top, np.hypot(a, h - low + lo) - low), np.maximum(-d, np.sqrt((q * q).sum(1)) - 2.2 * r))
		self.field(slit, r * .1, dig=True)
		def crease(h, wide_, rad, k):
			q = np.linspace(.12, math.pi - .12, 11)
			P = np.array([c + f * wide_ * r * math.cos(t) + u * h * r * math.sin(t) + n * r * .8 for t in q])
			P = self.snap(P, 10)
			R = np.array([r * rad * (.3 + .7 * math.sin(t)) for t in q])
			for sx in (1, -1):
				self.c.tube(P * (sx, 1, 1), R, k, dig=True)
		if fold:
			crease(1.22, 1.4, .1 * heavy, r * .22)
		for i in range(bags):
			crease(-1.15 - .42 * i, 1.25 + .14 * i, .09, r * .22)
		self.eye(c, r)
		return p, n, f, u

	def card(self, pts, width, up, n=None, mirror=False, lift=0.0):
		"""Fine hair that costs next to nothing: a flat strip along pts that carries a picture of hairs with see-through gaps and tips.
		up: the way the skin under it faces, for the shading."""
		for sx in ((1, -1) if mirror else (1,)):
			A, N = np.array(pts, float), np.array(up, float)
			A[:, 0] *= sx
			N[0] *= sx
			A[1:] += N * lift
			P = curve(A, n or len(A))
			T = np.gradient(P, axis=0)
			T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
			W = np.cross(T, N)
			W /= np.linalg.norm(W, axis=1, keepdims=True) + 1e-9
			g = self.rng.random()
			w = width * np.interp(np.linspace(0, 1, len(P)), (0, .3, 1), (.7, 1, .8))[:, None] / 2
			self.cards.append((P - W * w, P + W * w, N / np.linalg.norm(N), int(g * 4)))

	def ball(self, at, r, k, dig=False):
		for sx in (1, -1):
			s, (X, Y, Z) = self.c.window(np.array((at[0] * sx, at[1], at[2])) - r - k - .1, np.array((at[0] * sx, at[1], at[2])) + r + k + .1)
			self.c.put(s, (np.sqrt((X - at[0] * sx) ** 2 + (Y - at[1]) ** 2 + (Z - at[2]) ** 2) - r).astype(np.float32), k, dig)

	def plates(self, where, gap, deep=.05, line=.07, seed=1, mirror=True, puff=.0):
		"""Scales: the skin parted by grooves into cells about `gap` wide. where(P) is 0 to 1; gap may be a function of P."""
		v, _ = self.c.mesh()
		v = v[where(v) > .02]
		if mirror:
			v = v[v[:, 0] >= 0]
		gen = np.random.default_rng(seed)
		v = v[gen.permutation(len(v))[:30000]]
		g = gap(v) if callable(gap) else np.full(len(v), gap)
		keep = np.zeros((0, 3))
		for p, q in zip(v, g):
			if not len(keep) or ((keep - p) ** 2).sum(1).min() > q * q:
				if mirror and p[0] < q * .5:
					p = p * (0, 1, 1)
				keep = np.concatenate([keep, p[None]])
		if mirror:
			keep = np.concatenate([keep, keep[keep[:, 0] > 1e-6] * (-1, 1, 1)])
		self.marks.setdefault("plates", keep)
		def fn(P):
			_, near, d = cells(P, keep)
			return where(P) * (deep * (sm(d, 0, line) - 1) + puff * sm(d, 0, line * 4))
		self.dent(fn)

	def eye(self, at, r, mirror=True):
		for sx in ((1, -1) if mirror else (1,)):
			self.eyes.append(((at[0] * sx, at[1], at[2]), r))

	# -- out --
	def objects(self, tris, scale=1.0):
		out = []
		for lo, hi in self.cuts:  # leave a thin overlap with the finer part
			c = self.c
			X = np.meshgrid(*[c.lo[i] + c.step * np.arange(c.n[i]) for i in range(3)], indexing="ij", sparse=True)
			box = np.maximum.reduce(np.broadcast_arrays(*[np.maximum(lo[i] + .25 - X[i], X[i] - hi[i] + .25) for i in range(3)]))
			c.d = np.maximum(c.d, -box).astype(np.float32)
		todo = {"body": self.c, **self.parts}
		for what, c in todo.items():
			c.d = np.maximum(c.d, -(c.lo[2] + c.step * np.arange(c.n[2]) + getattr(self, "rise", 0))[None, None, :]).astype(np.float32)  # flat soles
			j = self.jaw if what == "head" else None
			v, f = j.mesh() if j else c.mesh()
			flat = (lambda q: j.shut(q, j.weight(q))) if j else (lambda q: q)
			m = flat(v[f].mean(1))
			for lo, hi in self.cuts:  # no lids where the two parts meet, so the shading runs on
				b = np.maximum(lo - m, m - hi).max(1) + (.25 if what == "body" else 0 if what == "head" else 1e6)
				keep = np.abs(b) > 1.3 * c.step
				f, m = f[keep], m[keep]
			o = S.to_object(what, v * scale, f)
			if what == "body":
				o = S.biggest(o)
			if what != "shell":
				S.modify(o, "SMOOTH", factor=0.5, iterations=2)
			lopsided = what == "body" and self.whole   # a snake lying in curves
			if not lopsided:
				S.half(o)
			n = len(o.data.polygons) * (1 if lopsided else 2)
			most = tris if what == "body" else self.most.get(what, 900)
			if n > most:
				S.modify(o, "DECIMATE", ratio=most / n)
				if what == "body":
					unfold(o)
			if not lopsided:
				S.whole(o)
			if j:  # fold it shut, and note what goes with the jaw and what lies inside the mouth
				q = S.co(o) / scale
				w = j.weight(q)
				q = j.shut(q, w, 0)
				a, b = j.ab(q)
				inner = sm(-j.dist(q) / j.inset, .2, .8) * (a > 0) * j.near(q, a) if j.flat else (j.dist(q) < -.45 * j.inset) & (a > 0) & (np.abs(b) < 1.3 * max(j.up, j.down)) & j.near(q, a)
				o.data.attributes.new("jaw", "FLOAT", "POINT").data.foreach_set("value", w)
				o.data.attributes.new("inner", "FLOAT", "POINT").data.foreach_set("value", inner.astype(float))
				o.data.vertices.foreach_set("co", (j.shut(q, w * .6 / j.gape, 0) * scale).astype(np.float32).ravel())
				o.data.update()
			if what.endswith("_j"):
				o.data.attributes.new("jaw", "FLOAT", "POINT").data.foreach_set("value", np.ones(len(o.data.vertices)))
			o.data.shade_smooth()
			out.append((o, what))
		for what in sorted({s[2] for s in self.soft}):
			V, F, at = [], [], 0
			for a, b, w in self.soft:
				if w == what:
					V.append(a), F.append(b + at)
					at += len(a)
			h = S.to_object(what, np.concatenate(V) * scale, np.concatenate(F))
			if what.endswith("_j"):  # goes with the jaw
				h.data.attributes.new("jaw", "FLOAT", "POINT").data.foreach_set("value", np.ones(at))
			out.append((h, what))
		for what in sorted({s[2:] for s in self.extra}):
			V, F, at = [], [], 0
			for a, b, *w in self.extra:
				if tuple(w) == what:
					V.append(a), F.append(b + at)
					at += len(a)
			h = S.to_object(what[0], np.concatenate(V) * scale, np.concatenate(F))
			h.data.attributes.new("jaw", "FLOAT", "POINT").data.foreach_set("value", np.full(at, float(what[1])))
			out.append((h, what[0]))
		if self.cards:
			V, F, U, N = [], [], [], []
			for a, b, nn, pic in self.cards:
				i0, m = len(V), len(a)
				for j in range(m):
					v = j / (m - 1)
					V += [a[j] * scale, b[j] * scale]
					U += [((pic + .02) / 4, v), ((pic + .98) / 4, v)]
					N += [nn, nn]
				F += [t for j in range(m - 1) for t in ((i0 + 2 * j, i0 + 2 * j + 1, i0 + 2 * j + 3), (i0 + 2 * j, i0 + 2 * j + 3, i0 + 2 * j + 2))]
			h = S.to_object("fur", np.array(V), F)
			uv = h.data.uv_layers.new(name="UVMap")
			for l in h.data.loops:
				uv.data[l.index].uv = U[l.vertex_index]
			h.data.shade_smooth()
			h.data.normals_split_custom_set_from_vertices([tuple(q) for q in N])
			out.append((h, "fur"))
		for c, r in self.eyes:
			bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r * scale, location=[q * scale for q in c])
			e = bpy.context.object
			e.data.shade_smooth()
			out.append((e, "eye"))
		return out


def sm(v, a, b):
	t = np.clip((v - a) / (b - a), 0, 1)
	return t * t * (3 - 2 * t)


def cells(P, seeds):
	"""Nearest seed of each point, its distance and how much farther the next one is."""
	d, i = cKDTree(seeds).query(P, k=2)
	return i[:, 0], d[:, 0], d[:, 1] - d[:, 0]


def hair_picture(path, strips=4, size=(1024, 512)):
	"""Strips of fine hairs side by side, grey on see-through: roots at the bottom, tips of different lengths at the top."""
	from PIL import Image, ImageDraw
	k, rng = 3, random.Random(11)
	W, H = size[0] * k, size[1] * k
	im = Image.new("RGBA", (W, H), (105, 92, 80, 0))
	d = ImageDraw.Draw(im)
	sw = W / strips
	for s in range(strips):
		for i in range(150):
			x0 = sw * (s + .08 + .84 * rng.random())
			mid = (x0 / sw - s - .5) * 2
			L = H * min(.995, (1 - .35 * mid * mid) * rng.uniform(.62, 1.05))
			bend, wave, ph = rng.gauss(0, .09) * sw, rng.uniform(0, .02) * sw, rng.random() * 6
			g, r0 = int(rng.gauss(165, 38)), rng.uniform(3.2, 6.0)
			g = max(70, min(250, g))
			root = H * min(.45, .02 + .2 * mid * mid + .42 * rng.random() ** 1.1)
			q = None
			for j in range(25):
				t = j / 24
				x = x0 + bend * t ** 1.7 + wave * math.sin(t * 7 + ph) - mid * sw * .1 * t
				x = min(max(x, sw * (s + .03)), sw * (s + .97))
				p = (x, H - root - (L - root) * t)
				if q:
					d.line([q, p], fill=(*(int(g * (.84 + .16 * t) * q_) for q_ in (.75, .705, .66)), 255), width=max(2, int(r0 * (1 - t * .75) * min(1, .15 + t * 4) * k / 2)))
				q = p
	im.resize(size, Image.LANCZOS).save(path)
	return path
