"""Realistic hide for the Zone 5 animals: 3D noise and cells, bodies lofted from measured profiles, and a bake that
turns a height field (wrinkles, scales, folds) into shading in the colour texture.

A species with a `relief(parts, P, N)` method (height in studs per texel, up is out of the skin) gets, before its
paint() runs, `self.hide`: a dict of per-texel arrays
    h       the height field            groove  0..1 in creases and between scales
    ridge   0..1 on raised edges        light   the factor small relief is lit by, about 0.6 to 1.3
    ao      0..1, how open to the sky and its surroundings the big shape is (0 deep in a fold or under the belly)
All lengths are studs in the rest pose. Used through lagoon_kit.py.
"""

from __future__ import annotations

import numpy as np

import rabbit as kit
from rabbit import smoothstep


def _hash(ix, iy, iz, seed):
	h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647 + seed * 144665) & 0xFFFFFFFF
	h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
	return h ^ (h >> 16)


def noise(P, freq, seed=0):
	"""Smooth value noise, -1..1. `freq` cells per stud, one number or one for each axis."""
	q = P * np.asarray(freq, float)
	i = np.floor(q).astype(np.int64)
	f = q - i
	f = f * f * f * (f * (f * 6 - 15) + 10)
	out = np.zeros(len(P))
	for dx in (0, 1):
		for dy in (0, 1):
			for dz in (0, 1):
				w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
				out += w * (_hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed) & 0xFFFF)
	return out / 32767.5 - 1


def fbm(P, freq, octaves=4, seed=0):
	out, amp, total = np.zeros(len(P)), 1.0, 0.0
	for o in range(octaves):
		out += amp * noise(P, np.asarray(freq, float) * 2 ** o, seed + o * 17)
		total += amp
		amp *= 0.5
	return out / total


def cells(P, freq, seed=0, jitter=0.85):
	"""Irregular cells (scales, cracked skin): (distance to the border between two cells, 0 on it, in cell sizes; a
	random 0..1 per cell; the distance to the middle of the cell)."""
	border, rnd, mid = np.empty(len(P)), np.empty(len(P)), np.empty(len(P))
	freq = np.asarray(freq, float)
	for a in range(0, len(P), 150000):
		q = P[a:a + 150000] * freq
		i = np.floor(q).astype(np.int64)
		d1, d2 = np.full(len(q), 9.0), np.full(len(q), 9.0)
		who = np.zeros(len(q), np.int64)
		for dx in (-1, 0, 1):
			for dy in (-1, 0, 1):
				for dz in (-1, 0, 1):
					c = i + np.array([dx, dy, dz])
					h = _hash(c[:, 0], c[:, 1], c[:, 2], seed)
					jit = np.stack([h & 1023, (h >> 10) & 1023, (h >> 20) & 1023], 1) / 1023.0 - 0.5
					d = np.linalg.norm(c + 0.5 + jitter * jit - q, axis=1)
					near = d < d1
					d2 = np.where(near, d1, np.minimum(d2, d))
					who = np.where(near, h, who)
					d1 = np.where(near, d, d1)
		border[a:a + 150000], rnd[a:a + 150000], mid[a:a + 150000] = d2 - d1, ((who >> 5) & 1023) / 1023.0, d1
	return border, rnd, mid


def groove(d, width):
	"""1 on a line, falling off to 0: `d` is the distance to it."""
	return np.exp(-(d / width) ** 2)


def lines(s, gap, width):
	"""Grooves at every multiple of `gap` along the coordinate s."""
	return groove((s / gap - np.round(s / gap)) * gap, width)


# ---------------------------------------------------------------------------
# Shapes from profiles
# ---------------------------------------------------------------------------

class Loft:
	"""A body along y from stations (y, half width, top z, bottom z[, squareness]). Squareness 2 is an ellipse, 3 to 4
	a box with round corners. Called with points it gives a distance good enough to blend."""

	def __init__(self, stations, wide=None):
		st = [tuple(s) + (2.0,) * (5 - len(s)) for s in sorted(stations)]
		self.ys = np.linspace(st[0][0], st[-1][0], 240)
		xs = np.array([s[0] for s in st])
		self.cols = [_smooth(xs, np.array([s[i] for s in st]), self.ys) for i in range(1, 5)]
		self.wide = wide  # (P, half width) -> half width, to pinch or bulge parts of the section

	def at(self, y):
		return [np.interp(y, self.ys, c) for c in self.cols]

	def __call__(self, P):
		y = np.clip(P[:, 1], self.ys[0], self.ys[-1])
		w, top, bot, p = self.at(y)
		if self.wide is not None:
			w = self.wide(P, w)
		w, h, zc = np.maximum(w, 0.02), np.maximum((top - bot) / 2, 0.02), (top + bot) / 2
		a, b = np.abs(P[:, 0]) / w, np.abs(P[:, 2] - zc) / h
		r = np.maximum((a ** p + b ** p) ** (1 / p), 1e-6)
		g = r ** (1 - p) * np.hypot(a ** (p - 1) / w, b ** (p - 1) / h)
		d = np.maximum((r - 1) / np.maximum(g, 1e-6), -np.minimum(w, h))
		over = np.abs(P[:, 1] - y)
		return np.where(over > 0, np.hypot(np.maximum(d, 0), over), d)


def _smooth(x, v, q):
	"""Monotone cubic through (x, v): no overshoot between stations."""
	h, s = np.diff(x), np.diff(v) / np.diff(x)
	m = np.zeros(len(x))
	for i in range(1, len(x) - 1):
		if s[i - 1] * s[i] > 0:
			a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
			m[i] = (a + b) / (a / s[i - 1] + b / s[i])
	m[0], m[-1] = s[0], s[-1]
	i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1)
	t = (q - x[i]) / h[i]
	return ((2 * t ** 3 - 3 * t ** 2 + 1) * v[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
		+ (-2 * t ** 3 + 3 * t ** 2) * v[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])


# ---------------------------------------------------------------------------
# The bake
# ---------------------------------------------------------------------------

def _blur(a, m, r):
	"""Box blur (three passes) of `a` inside the mask."""
	def box(x):
		for ax in (0, 1):
			c = np.cumsum(np.pad(x, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], mode="edge"), axis=ax)
			x = (c[2 * r + 1:] - c[:-2 * r - 1]) if ax == 0 else (c[:, 2 * r + 1:] - c[:, :-2 * r - 1])
		return x / (2 * r + 1) ** 2
	num, den = np.where(m, a, 0.0), m.astype(float)
	for _ in range(3):
		num, den = box(num), box(den)
	return np.where(m, num / np.maximum(den, 1e-6), 0.0)


def bake(sp, parts, P, N, M, full=None, near=(0.15, 0.4, 0.9)):
	"""P, N (S, S, 3) and the mask of the body's texels -> the `hide` dict described above, flat over M. full: the distance to the whole animal, if it isn't made of
	parts; near: how far off the skin it looks for what shades it."""
	p, n = sp.unwarp(P[M]), N[M]
	h = sp.relief(parts, p, n)
	H = np.zeros(M.shape)
	H[M] = h

	def diff(A, ax):
		"""Central difference along an image axis, 0 across the edge of an island."""
		f, b = np.roll(A, -1, ax), np.roll(A, 1, ax)
		ok = M & np.roll(M, -1, ax) & np.roll(M, 1, ax)
		return np.where(ok if A.ndim == 2 else ok[..., None], (f - b) / 2, 0.0), ok
	(Pu, ou), (Pv, ov) = diff(P, 1), diff(P, 0)
	(hu, _), (hv, _) = diff(H, 1), diff(H, 0)
	step = np.linalg.norm(Pu, axis=2)
	size = np.median(step[ou & ov])
	ok = ou & ov & (step < size * 4) & (np.linalg.norm(Pv, axis=2) < size * 4)
	# The slope of h along the surface, as a 3D vector.
	E, F, G = (Pu * Pu).sum(2), (Pu * Pv).sum(2), (Pv * Pv).sum(2)
	det = np.maximum(E * G - F * F, 1e-14)
	a, b = (G * hu - F * hv) / det, (E * hv - F * hu) / det
	grad = np.where(ok[..., None], a[..., None] * Pu + b[..., None] * Pv, 0.0)[M]
	size_g = np.linalg.norm(grad, axis=1, keepdims=True)
	grad = grad * np.minimum(1.0, 1.4 / np.maximum(size_g, 1e-6))
	fine = n - grad
	fine /= np.linalg.norm(fine, axis=1, keepdims=True)
	sky = np.array([0.0, 0.25, 0.97])  # light from above and a little from the front, so both sides match
	lit = lambda v: 0.62 + 0.38 * (v @ sky)
	light = np.clip(lit(fine) / lit(n), 0.5, 1.4) * (1 - 0.16 * np.minimum(size_g[:, 0], 1.0))
	c = (H - _blur(H, M, 6))[M] / 0.035
	full = full or (lambda q: kit.full_sdf(parts, q))
	ao = np.zeros(len(p))
	for d, w in zip(near, (0.4, 0.35, 0.25)):
		for k in range(0, len(p), 200000):
			s = slice(k, k + 200000)
			ao[s] += w * np.clip((full(p[s] + n[s] * d) + 0.02) / d, 0, 1)
	return dict(h=h, groove=np.clip(-c, 0, 1), ridge=np.clip(c, 0, 1), light=light, ao=ao)


def shade(sp, col, creases=None, deep=0.55):
	"""Applies the baked relief to a colour. `creases` tints the grooves (a colour), else they just darken."""
	k = sp.hide
	if creases is not None:
		col = kit.mix(col, creases, 0.55 * k["groove"])
	col = col * (1 - deep * 0.6 * k["groove"])[:, None]
	col = kit.mix(col, np.minimum(col * 1.25 + 0.03, 1), 0.3 * k["ridge"])
	return np.clip(col * k["light"][:, None] * (0.5 + 0.55 * smoothstep(0.0, 0.95, k["ao"]))[:, None], 0, 1)
