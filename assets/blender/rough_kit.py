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


class Rough:
	def __init__(self, lo, hi, step):
		self.c = S.Clay(lo, hi, step)
		self.box = (lo, hi, step)
		self.parts = {}  # a clay of its own for what gets another colour: a nose, a beak, hooves, a shell
		self.soft = []  # strands: (verts, faces, what)
		self.rng = random.Random(4)
		self.eyes = []
		self.most = {}

	@contextmanager
	def on(self, what):
		"""What is added inside goes to its own clay, `what`."""
		main = self.c
		self.c = self.parts.setdefault(what, None) or S.Clay(*self.box)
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

	def groove(self, pts, r=0.05, deep=0.3, k=0.06, mirror=False, side=False):
		"""A line cut into the face, as a mouth: (x, z) points seen from the front, or (y, z) seen from the right with side=True."""
		P = curve(np.array([(a, b, 0) for a, b in pts], float), 30)[:, :2]
		hit = [self.ray((20, a, b), (-1, 0, 0), 20) if side else self.ray((a, 20, b), (0, -1, 0), 20) for a, b in P]
		hit = np.array([h for h in hit if h is not None])
		hit = hit[hit[:, 1] > hit[:, 1].max() - 2.5]  # not on the neck behind it
		r = max(r, self.c.step * .8)
		hit = hit[np.r_[True, np.linalg.norm(np.diff(hit, axis=0), axis=1) > 1e-4]]
		rad = np.full(len(hit), r)
		for sx in ((1, -1) if mirror or side else (1,)):
			self.c.tube(hit * (sx, 1, 1), rad, k, dig=True, n=len(hit) * 2)

	def snap(self, P, times=6):
		P = np.atleast_2d(np.asarray(P, float))
		for _ in range(times):
			P = P - self.normal(P) * self.value(P)[:, None] * 0.9
		return P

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

	def coat(self, where, flow, length, width, count, lift=0.25, gap=None, what="hair", flat=0.45, sag=0.0, mirror=False):
		"""Locks of hair growing out of the surface. where(P, N) is how likely a point gets one, flow(P, N) the way it lies;
		length and width may be functions of P. Lock tips stand off the skin by lift x their length, and hang by sag."""
		v, f = self.c.mesh()
		v = v[v[:, 2] > 0.3]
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
			d = d - n * (d @ n)
			d /= np.linalg.norm(d) + 1e-9
			pts = [P0 - n * w * 0.7 - d * w * 0.5]
			for t in (0.35, 0.7, 1.0):
				q = P0 + d * L * t
				s = self.value(q)[0]
				q = q - self.normal(q[None])[0] * min(s, L) * (0.75 if s > 0 else 1.0)
				q = q + n * (L * lift * t ** 1.3 + w * 0.25 * (1 - t)) + np.array([0, 0, -sag * L * t * t])
				pts.append(q)
			self.strand(pts, [w, w * 0.9, w * 0.55, w * 0.05], what, 3, flat, up=n, n=4)
		print("   locks", len(done))

	def eye(self, at, r, mirror=True):
		for sx in ((1, -1) if mirror else (1,)):
			self.eyes.append(((at[0] * sx, at[1], at[2]), r))

	# -- out --
	def objects(self, tris, scale=1.0):
		out = []
		todo = {"body": self.c, **self.parts}
		for what, c in todo.items():
			c.d = np.maximum(c.d, -(c.lo[2] + c.step * np.arange(c.n[2]))[None, None, :]).astype(np.float32)  # flat soles
			v, f = c.mesh()
			o = S.to_object(what, v * scale, f)
			if what == "body":
				o = S.biggest(o)
			if what != "shell":
				S.modify(o, "SMOOTH", factor=0.5, iterations=2)
			n = len(o.data.polygons)
			most = tris if what == "body" else self.most.get(what, 900)
			if n > most:
				S.modify(o, "DECIMATE", ratio=most / n)
			o.data.shade_smooth()
			out.append((o, what))
		for what in sorted({s[2] for s in self.soft}):
			V, F, at = [], [], 0
			for a, b, w in self.soft:
				if w == what:
					V.append(a), F.append(b + at)
					at += len(a)
			h = S.to_object(what, np.concatenate(V) * scale, np.concatenate(F))
			out.append((h, what))
		for c, r in self.eyes:
			bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r * scale, location=[q * scale for q in c])
			e = bpy.context.object
			e.data.shade_smooth()
			out.append((e, "eye"))
		return out


def cells(P, seeds):
	"""Nearest seed of each point, its distance and how much farther the next one is."""
	d, i = cKDTree(seeds).query(P, k=2)
	return i[:, 0], d[:, 0], d[:, 1] - d[:, 0]
