"""Reptile hide for the dinosaurs: small scales that fit together, wrinkles across neck, tail and limbs, and larger creases
between them, as a height field whose light and shade are painted into the texture (dino_common.py's `hide`).

The scales are a tight mosaic with thin shallow seams, all much alike in size, never round and never standing apart: loose
dots, pits, holes or bubbles in clusters upset people with trypophobia. The wrinkles carry most of the look.

Everything depends on the rest position in studs only, so it runs on across UV seams and is equally sharp on every body.
"""

from __future__ import annotations

import math

import numba
import numpy as np

_R = np.random.default_rng(11)
_L = _R.random((64, 64, 64)).astype(np.float32)
_J = (0.18 + 0.64 * _R.random((64, 64, 64, 3))).astype(np.float32)
# What a texel gets: height, seam between scales, a tone for its scale, wrinkle, crease
OUT = 5


@numba.njit(fastmath=True, inline="always")
def _noise(x, y, z):
	i, j, k = math.floor(x), math.floor(y), math.floor(z)
	a, b, c = x - i, y - j, z - k
	a, b, c = a * a * (3 - 2 * a), b * b * (3 - 2 * b), c * c * (3 - 2 * c)
	i, j, k = int(i) & 63, int(j) & 63, int(k) & 63
	I, J, K = (i + 1) & 63, (j + 1) & 63, (k + 1) & 63
	return (((_L[i, j, k] * (1 - a) + _L[I, j, k] * a) * (1 - b) + (_L[i, J, k] * (1 - a) + _L[I, J, k] * a) * b) * (1 - c)
		+ ((_L[i, j, K] * (1 - a) + _L[I, j, K] * a) * (1 - b) + (_L[i, J, K] * (1 - a) + _L[I, J, K] * a) * b) * c)


@numba.njit(fastmath=True, inline="always")
def _step(a, b, x):
	t = min(1.0, max(0.0, (x - a) / (b - a)))
	return t * t * (3 - 2 * t)


@numba.njit(fastmath=True, inline="always")
def _cell(x, y, z):
	"""Distance to the seam between the two nearest cells, and a random tone of the cell."""
	i, j, k = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
	d1, d2, tone = 9.0, 9.0, 0.0
	for a in range(i - 1, i + 2):
		for b in range(j - 1, j + 2):
			for c in range(k - 1, k + 2):
				q = _J[a & 63, b & 63, c & 63]
				u, v, w = a + q[0] - x, b + q[1] - y, c + q[2] - z
				d = u * u + v * v + w * w
				if d < d1:
					d1, d2, tone = d, d1, _L[a & 63, c & 63, b & 63]
				elif d < d2:
					d2 = d
	return math.sqrt(d2) - math.sqrt(d1), tone


@numba.njit(fastmath=True, inline="always")
def _rings(u, x, y, z, f, seed):
	"""Grooves across u, f to a stud: bent, uneven in depth, running out and starting again."""
	v = u * f + 1.5 * (_noise(x * 1.1 + seed, y * 1.1, z * 1.1) - 0.5) * min(f, 5.0) * 0.6 + 0.9 * (_noise(x * f * 0.45, y * f * 0.45 + seed, z * f * 0.45) - 0.5)
	n = math.floor(v)
	t = abs(v - n - 0.5) * 2  # 0 in the groove
	n = int(n)
	deep = 0.35 + 0.65 * _L[n & 63, (n >> 6) & 63, int(seed) & 63]
	run = _step(0.28, 0.6, _noise(x * f * 0.22 + 7 * n, y * f * 0.22 + seed, z * f * 0.22))
	return deep * run * (1 - _step(0.0, 0.62, t)) ** 1.5


@numba.njit(parallel=True, fastmath=True)
def _field(P, U, size, rings, freq, out):
	for n in numba.prange(len(P)):
		x, y, z = P[n, 0] + 31.0, P[n, 1] + 31.0, P[n, 2] + 31.0
		s = size[n]
		w = 0.35 * s
		q = 0.5 / s
		a, b, c = (_noise(x * q + 3, y * q, z * q) - 0.5) * w * 2, (_noise(x * q, y * q + 9, z * q) - 0.5) * w * 2, (_noise(x * q, y * q, z * q + 5) - 0.5) * w * 2
		X, Y, Z = x + a, y + b, z + c
		seam, tone = _cell(X / s, Y / s, Z / s)
		dome = _step(0.0, 0.34, seam)
		# Creases: the mosaic of a much larger net, broken up, so the scales lie in patches as they do on a monitor or an elephant.
		m = 5.2 * s
		big, _ = _cell((x + 5 * a) / m, (y + 5 * b) / m, (z + 5 * c) / m)
		crease = (1 - _step(0.0, 0.16, big)) * _step(0.3, 0.62, _noise(x / m * 0.7, y / m * 0.7, z / m * 0.7 + 3))
		k = rings[n]
		f = freq[n]
		r = k * (_rings(U[n], x, y, z, f, 3.0) + 0.55 * _rings(U[n], x, y, z, f * 2.3, 19.0))
		r = min(r, 1.3)
		flat = 1 - 0.55 * min(1.0, r)  # scales are squeezed flat in a wrinkle
		out[n, 0] = s * (0.2 * dome * flat - 0.3 * crease) - r * 0.16 / f
		out[n, 1] = (1 - dome) * flat
		out[n, 2] = tone
		out[n, 3] = r
		out[n, 4] = crease


def hide(P, N, U, A, size, rings, freq, light=(0.0, 0.35, 0.94)):
	"""P, N: rest positions and normals. U: length along the limb or body, A: its direction there (unit), across which the
	wrinkles lie. size: of a scale, rings: how wrinkled 0..1, freq: wrinkles a stud, each per texel.
	Returns (shade about -1..1, seam 0..1, tone 0..1, wrinkle 0..1.3, crease 0..1)."""
	P, N, U, A, size, rings, freq = (np.asarray(v, np.float32) for v in (P, N, U, A, size, rings, freq))
	T = np.cross(N, np.array([0.31, 0.17, 0.93], np.float32))
	T /= np.maximum(np.linalg.norm(T, axis=1), 1e-6)[:, None]
	B = np.cross(N, T)
	here = np.empty((len(P), OUT), np.float32)
	_field(P, U, size, rings, freq, here)
	step = 0.09 * size
	slope = np.zeros_like(P)
	there = np.empty_like(here)
	for D in (T, B):
		_field(P + D * step[:, None], U + step * (D * A).sum(1), size, rings, freq, there)
		slope += D * np.clip((there[:, 0] - here[:, 0]) / step, -1.5, 1.5)[:, None]
	shade = -(slope @ np.asarray(light, np.float32))
	return shade, here[:, 1], here[:, 2], here[:, 3], here[:, 4]
