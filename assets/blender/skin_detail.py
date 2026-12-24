"""Painted skin for the Zone 7 animals: fur that follows the body, scales, wrinkles, layered feathers and relief.

Every function takes the texels' rest positions P (n, 3) in studs, and most their normals N, and gives n values,
usually 0..1. Nothing here depends on the mesh or its UVs, so a pattern runs on across seams.
"""

from __future__ import annotations

import numpy as np

_R = np.random.default_rng(7)
_T = _R.random((64, 64, 64)).astype(np.float32)
_C = _R.random((32, 32, 32, 5)).astype(np.float32)


def _step(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0, 1)
	return t * t * (3 - 2 * t)


def noise(P, f, seed=0.0):
	"""Smooth noise, about f blobs a stud, 0..1."""
	q = np.asarray(P) * f + 17.3 * seed + 100.0
	i = np.floor(q).astype(int)
	t = q - i
	t = t * t * (3 - 2 * t)
	a, b = i & 63, (i + 1) & 63
	out = 0.0
	for x, wx in ((a[:, 0], 1 - t[:, 0]), (b[:, 0], t[:, 0])):
		for y, wy in ((a[:, 1], 1 - t[:, 1]), (b[:, 1], t[:, 1])):
			for z, wz in ((a[:, 2], 1 - t[:, 2]), (b[:, 2], t[:, 2])):
				out = out + _T[x, y, z] * (wx * wy * wz)
	return out


def fbm(P, f, octaves=3, seed=0.0):
	s, a = 0.0, 0.0
	for k in range(octaves):
		s = s + noise(P, f * 2 ** k, seed + k) * 0.5 ** k
		a += 0.5 ** k
	return s / a


def along(D, N):
	"""The directions D laid flat on the surface, unit length."""
	D = np.broadcast_to(np.asarray(D, float), N.shape)
	t = D - (D * N).sum(1)[:, None] * N
	return t / np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]


def strands(P, T, f, length, seed=0.0, steps=9):
	"""Noise smeared `length` studs along T: hairs. f = hairs across a stud."""
	v = sum(noise(P + T * s, f, seed) for s in np.linspace(-length / 2, length / 2, steps)) / steps
	return np.clip(0.5 + (v - 0.5) * 2.4, 0, 1)


def fur(P, N, D, f=34, length=0.2, seed=0.0):
	"""Hairs lying along D, gathered in locks."""
	T = along(D, N)
	bend = noise(P, 2.5, seed + 5)[:, None] - 0.5  # locks don't all lie the same way
	T = along(T + 0.7 * bend * np.cross(N, T), N)
	return 0.55 * strands(P, T, f, length, seed) + 0.45 * strands(P, T, f * 0.36, length * 1.7, seed + 2)


def cells(P, f, seed=0, jitter=0.75):
	"""Cells about 1 / f studs wide (f may be three numbers). Gives the distance to the border between cells
	(0 at the border, about 0.5 in the middle) and a random number per cell."""
	q = np.asarray(P) * np.asarray(f, float) + 100.0
	i = np.floor(q).astype(int)
	d1 = np.full(len(q), 9.0)
	d2 = np.full(len(q), 9.0)
	pick = np.zeros(len(q))
	for a in (-1, 0, 1):
		for b in (-1, 0, 1):
			for c in (-1, 0, 1):
				j = i + (a, b, c)
				h = _C[(j[:, 0] + seed) & 31, j[:, 1] & 31, j[:, 2] & 31]
				d = np.linalg.norm(q - (j + 0.5 + jitter * (h[:, :3] - 0.5)), axis=1)
				near = d < d1
				d2 = np.where(near, d1, np.minimum(d2, d))
				pick = np.where(near, h[:, 3], pick)
				d1 = np.where(near, d, d1)
	return (d2 - d1) * 0.5, pick


def dome(border, edge=0.3):
	"""Height of a rounded scale from its distance to the border."""
	return 1 - (1 - np.clip(border / edge, 0, 1)) ** 2


def folds(P, D, f, seed=0.0, stretch=0.3):
	"""Creases across D (a fixed direction): 1 in the crease. f = creases a stud."""
	D = np.asarray(D, float) / np.linalg.norm(D)
	q = P * stretch + np.outer(P @ D, D) * (1 - stretch)
	v = noise(q, f, seed) * 0.65 + noise(q, f * 2.1, seed + 3) * 0.35
	return _step(0.075, 0.0, np.abs(v - 0.5))


def relief(height, P, N, e=0.012, light=(0.0, 0.45, 1.0)):
	"""How much a bumpy surface of that height turns to the light, about -1..1. height: a function of P."""
	T = along(light, N)
	return np.clip(height(P - T * e) - height(P + T * e), -1, 1)


def hollow(sdf, P, N, r=0.16):
	"""1 in the open, down to 0 in a crease of the body: sdf is the body's distance."""
	return np.clip(sdf(P + N * r) / r, 0, 1)


def feathers(u, v, su, sv, seed=0):
	"""Rows of overlapping feathers. u runs back along the feathers, v across them; su is the step between rows,
	sv the width. Gives t (0 root, 1 tip), across (-1..1 from the shaft), a random number per feather, and the
	shadow a feather throws on the one under it."""
	row = np.floor(u / su)
	out = []
	for back in (1, 0):  # the row before lies on top
		r = row - back
		t = (u - r * su) / (1.75 * su)
		w = v / sv + 0.5 * (r % 2)
		k = np.floor(w)
		a = (w - k - 0.5) * 2
		half = np.sqrt(np.clip(1 - (np.clip(t - 0.5, 0, 1) / 0.5) ** 2, 0, 1))
		out.append((t, a, k, r, half - np.abs(a) * 0.98))
	(t0, a0, k0, r0, in0), (t1, a1, k1, r1, _) = out
	top = in0 > 0
	pick = lambda x, y: np.where(top, x, y)
	k, r = pick(k0, k1).astype(int), pick(r0, r1).astype(int)
	return pick(t0, t1), pick(a0, a1), _C[k & 31, r & 31, seed & 31, 4], np.where(top, 0, _step(-0.45, 0.0, in0))
