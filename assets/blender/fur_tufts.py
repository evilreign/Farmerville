"""Real tufts of fur: small locks of hair standing off an animal's body, so its outline is furry and not flat.

Each tuft is a wedge of four triangles (or, for short coats, a folded blade of two) rooted in the body mesh. It takes its colour from the texture of the skin
under its root, its bone weights from the root too, and most of its normal from the body, so it reads as part of
the coat. Use it after the texture is painted:

    tufts = grow(me, sites, rng)      # sites(P, N) -> (chance 0..1, length, lie) per point on the body
    me2, root = tufts                 # the new mesh, and for every vertex the point it is rooted at

root is what the skin weights should be worked out from (put the vertices there, weigh them, put them back).
"""

from __future__ import annotations

import bpy
import numpy as np


def _unit(v):
	return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def spread(me, body, count, sites, rng, gap):
	"""Picks up to `count` roots on the body's triangles, at least gap * length apart, denser where the chance is higher."""
	me.calc_loop_triangles()
	tris = np.array([t.vertices[:] for t in me.loop_triangles if body[list(t.vertices)].all()])
	loops = np.array([t.loops[:] for t in me.loop_triangles if body[list(t.vertices)].all()])
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	a, b, c = (co[tris[:, i]] for i in range(3))
	area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
	pick = rng.choice(len(tris), count * 60, p=area / area.sum())
	u = rng.random((len(pick), 2))
	u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
	bary = np.stack([1 - u.sum(1), u[:, 0], u[:, 1]], 1)
	P = (co[tris[pick]] * bary[..., None]).sum(1)
	N = _unit((vn[tris[pick]] * bary[..., None]).sum(1))
	chance, length, lie = sites(P, N)
	ok = rng.random(len(P)) < chance
	taken: dict = {}
	cell = 0.12
	out = []
	for i in np.nonzero(ok)[0]:
		k = tuple(np.floor(P[i] / cell).astype(int))
		r = gap * length[i]
		n = int(np.ceil(r / cell))
		near = [q for x in range(-n, n + 1) for y in range(-n, n + 1) for z in range(-n, n + 1) for q in taken.get((k[0] + x, k[1] + y, k[2] + z), ())]
		if near and (np.linalg.norm(np.array(near) - P[i], axis=1) < r).any():
			continue
		taken.setdefault(k, []).append(P[i])
		out.append(i)
		if len(out) == count:
			break
	i = np.array(out)
	return dict(P=P[i], N=N[i], tri=tris[pick[i]], loop=loops[pick[i]], bary=bary[i], length=length[i], lie=lie[i])


def grow(me, body, count, sites, seed=3, gap=0.42, width=0.36, lift=0.3, soft=0.6, stray=0.22, blade=False):
	"""me with `count` tufts on it. body: which vertices may carry one. width and lift are shares of the length;
	soft: how much of a tuft's normal comes from the body under it. stray: how untidily the hairs lie. blade: a lock
	of two triangles, pointed at both ends and folded along its spine, for short hair that lies close to the body."""
	rng = np.random.default_rng(seed)
	S = spread(me, body, count, sites, rng, gap)
	n = len(S["P"])
	co = np.array([v.co[:] for v in me.vertices])
	uvd = me.uv_layers.active.data
	P, N, L = S["P"], S["N"], S["length"][:, None] * rng.uniform(0.75, 1.25, (n, 1))
	T = S["lie"] + rng.normal(0, stray, (n, 3))  # hairs never lie quite the same way
	T = _unit(T - (T * N).sum(1, keepdims=True) * N)
	B = np.cross(N, T)
	w = width * L * rng.uniform(0.8, 1.2, (n, 1))
	up = lift * L * rng.uniform(0.7, 1.3, (n, 1))
	left, right = P - B * w * 0.5 - N * 0.012, P + B * w * 0.5 - N * 0.012
	ridge = P + T * L * 0.4 + N * (up * 0.75 + 0.01)
	tip = P + T * L + N * up * 0.8 + B * w * rng.uniform(-0.35, 0.35, (n, 1))
	if blade:
		left, right, ridge = left + T * L * 0.38, right + T * L * 0.38, P - N * 0.01
	V = np.stack([left, right, ridge, tip], 1)
	V[..., 2] = np.maximum(V[..., 2], 0.01)
	# Where each vertex takes its colour: over its own spot, but no further than the triangle the tuft stands on.
	tc = co[S["tri"]]
	tuv = np.array([[uvd[l].uv[:] for l in t] for t in S["loop"]])
	e1, e2 = tc[:, 1] - tc[:, 0], tc[:, 2] - tc[:, 0]
	d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
	den = np.maximum(d11 * d22 - d12 * d12, 1e-12)
	UV = np.zeros((n, 4, 2))
	for j in range(4):
		q = V[:, j] - tc[:, 0]
		p1, p2 = (q * e1).sum(1), (q * e2).sum(1)
		v, x = (d22 * p1 - d12 * p2) / den, (d11 * p2 - d12 * p1) / den
		goal = np.stack([1 - v - x, v, x], 1)
		step = goal - S["bary"]
		with np.errstate(divide="ignore", invalid="ignore"):
			room = np.where(step < 0, S["bary"] / np.maximum(-step, 1e-9), 9).min(1)
		bary = S["bary"] + step * np.minimum(room * 0.9, 1)[:, None]
		UV[:, j] = (tuv * bary[..., None]).sum(1)
	polys = [tuple(p.vertices) for p in me.polygons]
	uvs = [tuple(uvd[l].uv) for p in me.polygons for l in p.loop_indices]
	normals = [tuple(me.vertices[i].normal) for p in polys for i in p]
	base = len(co)
	face = ((2, 3, 1), (2, 0, 3)) if blade else ((1, 0, 2), (3, 1, 2), (0, 3, 2), (3, 0, 1))
	for i in range(n):
		for f in face:
			a, b, c = V[i, f[0]], V[i, f[1]], V[i, f[2]]
			own = _unit(np.cross(b - a, c - a))
			polys.append(tuple(base + 4 * i + j for j in f))
			uvs += [tuple(UV[i, j]) for j in f]
			share = 0.35 if f == (3, 0, 1) else 1.0
			normals += [tuple(_unit(own * (1 - soft) + N[i] * soft * share))] * 3
	new = bpy.data.meshes.new(me.name)
	new.from_pydata(np.concatenate([co, V.reshape(-1, 3)]).tolist(), [], polys)
	layer = new.uv_layers.new(name=me.uv_layers.active.name)
	layer.data.foreach_set("uv", np.array(uvs, np.float32).ravel())
	new.shade_smooth()
	new.normals_split_custom_set(normals)
	root = np.concatenate([co, np.repeat(P, 4, 0)])
	return new, root
