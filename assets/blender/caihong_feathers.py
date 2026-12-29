"""Feathers for caihong.py: thin blades of real geometry and lance-shaped feathers painted on the skin between them.

A blade is a front sheet with a raised shaft (left edge, shaft, right edge) and, where its underside can be seen, a flat back.
Each blade is one strip of texture, shared by its back and by its mirror twin. Along it the paint knows three numbers:
which feather, t (0 root, 1 tip) and w (-1..1 across, 0 the shaft).
"""

import numpy as np
from scipy.spatial import cKDTree

from dino_common import fbm, mix, noise3, smoothstep
from zone6_common import _len

# half width along the blade, as a share of its widest: (t, width)
LANCE = ((0, 0.5), (0.36, 1.0), (0.72, 0.78), (1, 0))
LANCE3 = ((0, 0.66), (0.42, 1.0), (1, 0))
VANE = ((0, 0.4), (0.3, 0.92), (0.66, 1.0), (0.9, 0.7), (1, 0))
VANE4 = ((0, 0.45), (0.45, 1.0), (0.86, 0.78), (1, 0))


def unit_rows(v):
	return v / np.maximum(_len(v), 1e-9)[:, None]


def scatter(P, gap, seed=3):
	"""Points of P (tried in random order) that keep the distance gap (n,) from each other: even, but in no rows."""
	order = np.random.default_rng(seed).permutation(len(P))
	kept, K = [], np.zeros((0, 3))
	buf = np.zeros((len(P), 3))
	n = 0
	for i in order:
		if n and ((buf[:n] - P[i]) ** 2).sum(1).min() < gap[i] ** 2:
			continue
		buf[n] = P[i]
		kept.append(i)
		n += 1
	return np.array(kept)


def on_mesh(V, F, n, seed=1):
	"""n random points on the triangles F of V, spread by area."""
	T = np.asarray(V)[np.asarray(F)]
	a = _len(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
	r = np.random.default_rng(seed)
	i = r.choice(len(T), n, p=a / a.sum())
	u, v = r.random(n), r.random(n)
	over = u + v > 1
	u[over], v[over] = 1 - u[over], 1 - v[over]
	return T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])


class Plumage:
	"""Collects blades and lays out their mesh and texture strips."""

	def __init__(self, sdf):
		self.sdf = sdf
		self.V, self.F, self.A, self.UV = [], [], [], []  # points, faces, (feather, t, w) and strip coordinates in studs for each point
		self.n = 0  # points so far
		self.info = []  # for each feather: root, kind, random number, length, half width
		self.rigid, self.of = [], []  # for each point: root of its feather if the whole blade is stiff, and the feather

	def grad(self, P, e=0.004):
		G = np.stack([self.sdf(P + d) - self.sdf(P - d) for d in np.eye(3) * e], 1)
		return unit_rows(G)

	def out(self, P, h, steps=3, least=False):
		"""Moves P along the slope of the distance field to the height h over the skin (least: only if it is lower)."""
		P = P.copy()
		for _ in range(steps):
			d = h - self.sdf(P)
			if least:
				d = np.maximum(d, 0)
			m = np.abs(d) > 1e-4
			if not m.any():
				break
			P[m] += self.grad(P[m]) * d[m, None]
		return P

	def lay(self, R, D, L, W, kind, lift, shape=LANCE3, back=False, mirror=True, rnd=None, seed=5):
		"""Feathers that lie on the skin: from the roots R along the directions D(P, N), their height over the skin growing from
		lift[:, 0] to lift[:, 1] at the tip."""
		n, r = len(R), np.random.default_rng(seed)
		rnd = r.random(n) if rnd is None else rnd
		p = self.out(R, lift[:, 0])
		mids, sides, ups = [], [], []
		t0 = 0.0
		for t, w in shape:
			if t > t0:
				for k in range(2):  # two steps to a ring, so that a long one follows a bend
					N = self.grad(p)
					d = D(p, N)
					d = unit_rows(d - (d * N).sum(1)[:, None] * N)
					tt = t0 + (t - t0) * (k + 1) / 2
					p = self.out(p + d * (L * (t - t0) / 2)[:, None], lift[:, 0] + (lift[:, 1] - lift[:, 0]) * tt ** 1.4, 2)
				t0 = t
			N = self.grad(p)
			d = D(p, N)
			d = unit_rows(d - (d * N).sum(1)[:, None] * N)
			mids.append(p.copy())
			sides.append(np.cross(d, N))
			ups.append(N)
		on = R[:, 0] < 1e-6  # on the middle line: straight, and no twin
		for m, s, u in zip(mids, sides, ups):
			m[on, 0], u[on, 0], s[on] = 0, 0, (1, 0, 0)
		self.blades(np.stack(mids, 1), np.stack(sides, 1), np.stack(ups, 1), W, L, kind, rnd, shape, back, mirror & ~on if mirror is not False else np.zeros(n, bool), None)

	def flight(self, R, D, U, L, W, kind, shape=VANE, bend=0.1, side_bend=0.0, back=True, seed=7, clear=0.0, stiff=True):
		"""Stiff feathers that stand free: straight out from R along D, U their upper side; bend: how far the tip drops."""
		n = len(R)
		D = unit_rows(D)
		U = unit_rows(U - (U * D).sum(1)[:, None] * D)
		S = np.cross(D, U)
		mids, sides, ups = [], [], []
		for t, w in shape:
			p = R + D * (L * t)[:, None] - U * (np.broadcast_to(bend, n) * L * t * t)[:, None] + S * (np.broadcast_to(side_bend, n) * L * t * t)[:, None]
			if clear:
				q = self.out(p, np.full(n, clear) * min(1, 0.2 + 2 * t), 3, True)
				p = q
			mids.append(p)
			sides.append(S)
			ups.append(U)
		self.blades(np.stack(mids, 1), np.stack(sides, 1), np.stack(ups, 1), W, L, kind, np.random.default_rng(seed).random(n), shape, back, np.ones(n, bool), R if stiff else None)

	def blades(self, M, S, U, W, L, kind, rnd, shape, back, twin, stiff):
		ts, ws = np.array(shape).T
		m = len(ts)
		for i in range(len(M)):
			fid = len(self.info)
			self.info.append((*M[i, 0], kind, rnd[i], L[i], W[i]))
			half = (ws * W[i])[:, None]
			le, ri, mid = M[i] - S[i] * half, M[i] + S[i] * half, M[i] + U[i] * half * 0.24
			front = [q for k in range(m - 1) for q in (le[k], mid[k], ri[k])] + [M[i, -1]]
			at = [(fid, ts[k], w) for k in range(m - 1) for w in (-1, 0, 1)] + [(fid, 1.0, 0.0)]
			uv = [(w * ws[k] * W[i], ts[k] * L[i]) for k in range(m - 1) for w in (-1, 0, 1)] + [(0.0, L[i])]
			T = 3 * (m - 1)
			fa = []
			for k in range(m - 2):
				a, b = 3 * k, 3 * k + 3
				fa += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1)]
			a = 3 * (m - 2)
			fa += [(a, a + 1, T), (a + 1, a + 2, T)]
			# which way round: the first quad must face up
			q = [np.array(front[j]) for j in fa[0][:3]]
			if np.cross(q[1] - q[0], q[2] - q[0]) @ U[i, 0] < 0:
				fa = [f[::-1] for f in fa]
				turn = True
			else:
				turn = False
			if back:
				b0 = len(front)
				front += [q for k in range(m - 1) for q in (le[k], ri[k])] + [M[i, -1]]
				at += [(fid, ts[k], w) for k in range(m - 1) for w in (-1, 1)] + [(fid, 1.0, 0.0)]
				uv += [(w * ws[k] * W[i], ts[k] * L[i]) for k in range(m - 1) for w in (-1, 1)] + [(0.0, L[i])]
				fb = [(b0 + 2 * k + 2, b0 + 2 * k + 3, b0 + 2 * k + 1, b0 + 2 * k) for k in range(m - 2)] + [(b0 + 2 * (m - 1), b0 + 2 * (m - 2) + 1, b0 + 2 * (m - 2))]
				fa += [f[::-1] for f in fb] if turn else fb
			front = np.array(front)
			for mx in (1, -1) if twin[i] else (1,):
				self.V.append(front * (mx, 1, 1))
				self.F += [tuple(self.n + j for j in (f if mx == 1 else f[::-1])) for f in fa]
				self.A += at
				self.UV += uv
				self.of += [fid] * len(front)
				self.rigid += [(np.nan,) * 3 if stiff is None else tuple(stiff[i] * (mx, 1, 1))] * len(front)
				self.n += len(front)

	def done(self):
		self.V, self.A, self.UV, self.rigid, self.info, self.of = np.concatenate(self.V), np.array(self.A), np.array(self.UV), np.array(self.rigid), np.array(self.info), np.array(self.of)


def vane(base, tip, t, w, fid, L, W, rnd, sheen=0.0, shaft=0.25, root=0.4, rim=0.4, floor=0.56):
	"""Colours of a feather's blade: barbs that run off the shaft, dark towards the root where the one before lies on it, a thin
	dark rim that sets it off from its neighbours, and a long gloss."""
	aw = np.abs(w)
	q = (t * L - 0.75 * aw * W) / 0.0075
	barb = noise3(np.stack([q, 1.7 * aw + 9.1 * (w > 0), fid * 3.7], 1)) - 0.5
	slow = noise3(np.stack([q * 0.22, 1.1 * aw + 5.3 * (w > 0), fid * 5.1 + 2], 1)) - 0.5
	col = mix(base, tip, smoothstep(0.25, 0.95, t))
	light = (floor + (1 - floor) * smoothstep(0.0, root, t)) * (1 + 0.42 * barb + 0.4 * slow) * (0.86 + 0.28 * rnd)
	gloss = np.exp(-((aw - 0.3) / 0.17) ** 2) * smoothstep(0.2, 0.45, t) * smoothstep(1.0, 0.7, t)
	col = col * (light * (1 + 0.55 * sheen * gloss))[:, None]
	col = mix(col, np.minimum(col * 1.4 + 0.12, 1), 0.7 * sheen * gloss * smoothstep(-0.1, 0.35, slow))
	line = smoothstep(0.13, 0.05, aw) * smoothstep(1.0, 0.8, t)
	col = mix(col, np.minimum(col * 1.7 + 0.09, 1), shaft * 2 * line)
	col = col * (1 - 0.3 * smoothstep(0.1, 0.16, aw) * smoothstep(0.3, 0.18, aw) * shaft * 2)[:, None]
	edge = smoothstep(0.8, 0.99, aw + 0.1 * barb)
	return np.clip(col * (1 - rim * edge)[:, None], 0, 1)


def painted(P, roots, D, L, W, chunk=200000):
	"""For points on the skin the feather painted there: (its number or -1, t, w). A feather lies over the ones behind it."""
	tree = cKDTree(roots)
	best, bt, bw = np.full(len(P), -1), np.zeros(len(P)), np.zeros(len(P))
	for i in range(0, len(P), chunk):
		p = P[i:i + chunk]
		_, k = tree.query(p, 14)
		d = p[:, None] - roots[k]
		along = (d * D[k]).sum(-1)
		t = along / L[k]
		off = d - along[..., None] * D[k]
		across = np.cross(D[k], roots[k] * 0 + (0.31, 0.2, 0.93))
		w = _len(off.reshape(-1, 3)).reshape(t.shape) * np.sign((off * across).sum(-1))
		half = W[k] * np.interp(t, [0, 0.3, 0.6, 0.85, 1.0], [0.55, 0.95, 0.92, 0.55, 0.0])
		inside = (t > 0) & (t < 1) & (np.abs(w) < half)
		score = np.where(inside, t, -1)
		j = score.argmax(1)
		r = np.arange(len(p))
		ok = score[r, j] >= 0
		best[i:i + chunk] = np.where(ok, k[r, j], -1)
		bt[i:i + chunk], bw[i:i + chunk] = t[r, j], (w / np.maximum(half, 1e-6))[r, j]
	return best, bt, bw
