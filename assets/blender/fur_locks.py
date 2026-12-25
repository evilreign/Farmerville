"""Real, solid fur for the animals: small overlapping locks of hair modelled over the skin.

The coat is geometry, not transparency, so it can't flicker or sort wrongly in Roblox, casts shadows and breaks up the
outline. Each lock is a comb of 7 triangles (sunk root, a raised middle, three thin tips) that lies along the way the hair
grows and is carried rigidly by the skin it grows from (the same bone weights), so rigs and clips stay as they are.

    fur_locks.grow(ob, textures, coat, body)

goes after the mesh is unwrapped, painted and skinned, and before the export. It adds the locks to the mesh, moves the
skin's UVs into the top of the texture and paints every lock's own little patch in the strip below: the colour the skin
has where the lock grows (so markings, stripes and all colour variants just work), dark at the root, light at the tip,
with single hairs along it. The skin between the locks is darkened like an undercoat.

`coat(P, N)` gets points on the skin (n, 3) with their normals, and returns a dict of arrays (or numbers):
    length  studs, 0 where there is no fur (faces, hands, ears)       width  studs, about half the length
    flow    (n, 3) the way the hair lies; needn't be flat on the skin  lift   how far the tips stand off, share of length
"""

from __future__ import annotations

import bpy  # noqa: I001  (bpy must come before bmesh)
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _unit(v):
	return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _step(a, b, x):
	t = np.clip((x - a) / (b - a), 0, 1)
	return t * t * (3 - 2 * t)


def _coat(coat, P, N):
	c = coat(P, N)
	n = len(P)
	full = lambda v: np.broadcast_to(np.asarray(v, float), n).copy()
	return full(c["length"]), full(c["width"]), full(c["lift"]), np.broadcast_to(np.asarray(c["flow"], float), (n, 3)).copy()


def _read(path):
	im = bpy.data.images.load(path, check_existing=False)
	w, h = im.size
	px = np.empty(w * h * 4, np.float32)
	im.pixels.foreach_get(px)
	bpy.data.images.remove(im)
	return px.reshape(h, w, 4)[..., :3].astype(float)


def _write(img, path):
	h, w = img.shape[:2]
	im = bpy.data.images.new("fur", w, h, alpha=False)
	im.pixels.foreach_set(np.concatenate([np.clip(img, 0, 1), np.ones((h, w, 1))], -1).astype(np.float32).ravel())
	im.filepath_raw, im.file_format = path, "PNG"
	im.save()
	bpy.data.images.remove(im)


def _sample(img, uv):
	"""Bilinear, uv (n, 2) with v up from the first row."""
	h, w = img.shape[:2]
	x, y = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001), np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
	i, j = x.astype(int), y.astype(int)
	a, b = (x - i)[:, None], (y - j)[:, None]
	i1, j1 = np.minimum(i + 1, w - 1), np.minimum(j + 1, h - 1)
	return (img[j, i] * (1 - a) + img[j, i1] * a) * (1 - b) + (img[j1, i] * (1 - a) + img[j1, i1] * a) * b


def _scatter(rng, P, r):
	"""Indices of points no closer together than their own r (blue noise)."""
	size = float(r.max())
	grid, keep = {}, []
	for i in rng.permutation(len(P)):
		p, ri = P[i], r[i]
		k = tuple((p // size).astype(int))
		near = [q for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for q in grid.get((k[0] + a, k[1] + b, k[2] + c), ())]
		if near:
			q = np.array(near)
			if (((P[q] - p) ** 2).sum(1) < (0.5 * (ri + r[q])) ** 2).any():
				continue
		grid.setdefault(k, []).append(i)
		keep.append(i)
	return np.array(keep)


def grow(ob, textures, coat, body, size=1024, strip=0.34, gap=0.6, seed=5, undercoat=0.72, root=0.6, tip=1.2, hug=0.75, calm=9):
	"""ob: the skinned, unwrapped mesh. textures: paths of its painted variants (rewritten, size x size). body: a mask
	over the vertices, True for skin (not eyes or lids). strip: share of the texture for the locks. gap: distance
	between locks as a share of sqrt(length * width). undercoat, root, tip: brightness of the skin under the fur and
	of the two ends of a lock. hug: how closely a lock follows the curve of the body. calm: a lock takes the
	middle colour of this many neighbours, so none turns pink beside bare skin (1 keeps fine stripes sharp)."""
	rng = np.random.default_rng(seed)
	me = ob.data
	me.calc_loop_triangles()
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	T = np.array([t.vertices[:] for t in me.loop_triangles])
	TL = np.array([t.loops[:] for t in me.loop_triangles])
	on = np.asarray(body)[T].all(1)
	T, TL = T[on], TL[on]
	uvl = me.uv_layers.active.data
	uv = np.array([d.uv[:] for d in uvl])
	nb = len(ob.vertex_groups)
	W = np.zeros((len(co), nb))
	for v in me.vertices:
		for g in v.groups:
			W[v.index, g.group] = g.weight

	# Roots: evenly spread, closer together where the hair is short.
	area = np.linalg.norm(np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]]), axis=1) / 2
	m = 60000
	f = rng.choice(len(T), m, p=area / area.sum())
	a, b = np.sqrt(rng.random(m)), rng.random(m)
	bary = np.stack([1 - a, a * (1 - b), a * b], 1)
	at = lambda A, idx: np.einsum("ij,ijk->ik", bary, A[idx[f]])
	P, N = at(co, T), _unit(at(vn, T))
	ln, wd, lift, flow = _coat(coat, P, N)
	ok = ln > 0.02
	f, bary, P, N, ln, wd, lift, flow = (q[ok] for q in (f, bary, P, N, ln, wd, lift, flow))
	k = _scatter(rng, P, gap * np.sqrt(ln * wd))
	f, bary, P, N, ln, wd, lift, flow = (q[k] for q in (f, bary, P, N, ln, wd, lift, flow))
	n = len(P)

	# The locks.
	ln, wd = ln * rng.uniform(0.8, 1.25, n), wd * rng.uniform(0.85, 1.2, n)
	D = _unit(flow - (flow * N).sum(1)[:, None] * N)
	S = np.cross(D, N)
	turn = rng.normal(0, 0.22, n)[:, None]
	D, S = np.cos(turn) * D + np.sin(turn) * S, np.cos(turn) * S - np.sin(turn) * D
	bvh = BVHTree.FromPolygons([Vector(v) for v in co], [tuple(t) for t in T])

	def skin(Q):
		"""Nearest points of the skin, their normals and their UVs."""
		C, M, U = np.empty_like(Q), np.empty_like(Q), np.empty((len(Q), 2))
		for i, q in enumerate(Q):
			c, _, t, _ = bvh.find_nearest(Vector(q))
			A = co[T[t]]
			v0, v1, v2 = A[1] - A[0], A[2] - A[0], np.array(c) - A[0]
			d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
			den = max(d00 * d11 - d01 * d01, 1e-15)
			y, z = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
			w = np.clip([1 - y - z, y, z], 0, 1)
			w /= w.sum()
			C[i], M[i], U[i] = c, w @ vn[T[t]], w @ uv[TL[t]]
		return C, _unit(M), U
	L, Wd = ln[:, None], wd[:, None]
	mid0, end0 = P + D * L * 0.32, P + D * L
	mc, mn, _ = skin(mid0)
	mid = mid0 + (mc - mid0) * hug
	ec, en, eu = skin(mid + (mid - P) * 2)
	end = end0 + (ec - end0) * hug
	mn, en = _unit(N + mn), _unit(mn + en)
	up = lift[:, None] * L
	along = _unit(end - mid)
	# A lock is a little comb: two roots, four points across the middle, three thin tips of uneven length.
	side = np.array([-0.5, -0.17, 0.17, 0.5]) + rng.uniform(-0.04, 0.04, (n, 4))
	arch = np.array([0.05, 0.5, 0.5, 0.05])
	reach = rng.uniform(0.6, 1.05, (n, 3))
	reach[np.arange(n), rng.integers(0, 3, n)] = 1.0
	fan = np.array([-0.38, 0.0, 0.38]) + rng.uniform(-0.12, 0.12, (n, 3))
	high = rng.uniform(0.55, 1.15, (n, 3))
	V = np.stack([P - S * Wd * 0.36 - N * 0.02, P + S * Wd * 0.36 - N * 0.02]
		+ [mid + S * Wd * side[:, i:i + 1] + mn * (arch[i] * up + (0.1 * Wd if 0 < i < 3 else -0.006)) for i in range(4)]
		+ [mid + (end - mid) * reach[:, i:i + 1] + S * Wd * fan[:, i:i + 1] + en * up * high[:, i:i + 1] for i in range(3)], 1)
	V[..., 2] = np.maximum(V[..., 2], 0.01)
	# Lit mostly like the skin it lies on, a little rounded: soft, not spiky.
	nv = np.stack([N, N] + [_unit(mn + 0.6 * side[:, i:i + 1] * S) for i in range(4)] + [_unit(en + 0.3 * along + fan[:, i:i + 1] * S) for i in range(3)], 1)
	F = np.array([(0, 3, 2), (0, 1, 3), (1, 4, 3), (1, 5, 4), (2, 3, 6), (3, 4, 7), (4, 5, 8)])
	if np.einsum("ij,ij->i", np.cross(V[:, 1] - V[:, 0], V[:, 3] - V[:, 0]), N).sum() < 0:
		F = F[:, ::-1]
	Wt = np.einsum("ij,ijk->ik", bary, W[T[f]])
	keep = np.zeros_like(Wt, bool)
	np.put_along_axis(keep, np.argsort(-Wt, 1)[:, :4], True, 1)
	Wt = np.where(keep & (Wt > 0.02), Wt, 0)
	Wt /= Wt.sum(1, keepdims=True)

	# Texture: the skin above, one patch a lock in the strip below, neighbours alike in colour.
	images = [_read(p) for p in textures]
	ru = np.einsum("ij,ijk->ik", bary, uv[TL[f]])
	near = lambda img, u: sum(_sample(img, u + np.array(o) / img.shape[0]) for o in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2))) / 5
	c0, c1 = [near(i, ru) for i in images], [near(i, eu) for i in images]
	if calm > 1:
		beside = np.argsort(((P[:, None] - P[None]) ** 2).sum(-1), 1)[:, :calm]
		c0, c1 = ([np.median(c[beside], 1) for c in cs] for cs in (c0, c1))
	order = np.argsort(sum(c.mean(1) for c in c0) + 1e-3 * P[:, 1])
	H = int(size * strip)
	cw = max(5, int(np.sqrt(size * H / n / 1.6)))
	cols = size // cw
	ch = H // int(np.ceil(n / cols))
	slot = np.empty(n, int)
	slot[order] = np.arange(n)
	ox, oy = slot % cols * cw, slot // cols * ch
	U = np.array([(0.14, 0), (0.86, 0), (0, 0.32), (0.33, 0.32), (0.67, 0.32), (1, 0.32), (0.12, 1), (0.5, 1), (0.88, 1)])
	tuv = np.stack([(ox[:, None] + 1 + U[None, :, 0] * (cw - 2)) / size, (oy[:, None] + 1 + U[None, :, 1] * (ch - 2)) / size], -1)
	u, v = (np.arange(cw) + 0.5) / cw, (np.arange(ch) + 0.5) / ch
	hair = rng.normal(0, 1, (n, 1, cw)) * 0.085 + rng.normal(0, 1, (n, ch, cw)) * 0.025
	ends = root + (1 - root) * _step(0.05, 0.6, v) + (tip - 1) * _step(0.45, 1.0, v)
	edge = 1 - 0.16 * (0.5 + 0.5 * np.cos(2 * np.pi * 3 * u)) * _step(0.0, 0.4, v)[:, None]  # dark between the three strands
	tone = (ends[:, None] * edge)[None] * (1 + hair) * rng.normal(1, 0.07, n)[:, None, None]
	# The undercoat: texels of the skin that carry fur.
	S0 = images[0].shape[0]
	under = np.zeros((S0, S0))
	cnt = np.zeros((S0, S0))
	furry = (_coat(coat, co, vn)[0] > 0.02) & np.asarray(body)
	for tri, loops in zip(T, TL):
		if not furry[tri].any():
			continue
		q = uv[loops] * S0 - 0.5
		x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
		x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, S0 - 1)
		xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
		d0, d1 = q[1] - q[0], q[2] - q[0]
		den = d0[0] * d1[1] - d1[0] * d0[1]
		if abs(den) < 1e-12:
			continue
		px, py = xs - q[0][0], ys - q[0][1]
		l1, l2 = (px * d1[1] - d1[0] * py) / den, (d0[0] * py - px * d0[1]) / den
		inside = (l1 > -0.03) & (l2 > -0.03) & (l1 + l2 < 1.03)
		w = np.clip((1 - l1 - l2) * furry[tri[0]] + l1 * furry[tri[1]] + l2 * furry[tri[2]], 0, 1)
		under[ys[inside], xs[inside]] = np.maximum(under[ys[inside], xs[inside]], w[inside])
		cnt[ys[inside], xs[inside]] = 1
	top = size - H
	gx, gy = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(top) + 0.5) / top)
	guv = np.stack([gx.ravel(), gy.ravel()], 1)
	for path, img, a0, a1 in zip(textures, images, c0, c1):
		pale = lambda c: 1 - 0.6 * _step(0.4, 0.8, c.mean(-1))  # white fur has light roots: less contrast, or it looks grey
		img = img * (1 - (1 - undercoat) * _step(0.2, 1.0, under) * pale(img))[..., None]
		out = np.zeros((size, size, 3))
		out[H:] = _sample(img, guv).reshape(top, size, 3)
		out[:H] = a0.mean(0)
		blend = _step(0.2, 1.0, v)[None, :, None, None]
		patch = (a0[:, None, None] * (1 - blend) + a1[:, None, None] * blend) * (tone ** pale(a0)[:, None, None])[..., None]
		patch += 0.025 * _step(0.4, 1.0, v)[None, :, None, None]  # so black hair has light tips too
		for i in range(n):
			out[oy[i]:oy[i] + ch, ox[i]:ox[i] + cw] = patch[i]
		_write(out, path)

	# Into the mesh.
	uv[:, 1] = strip_v = H / size + uv[:, 1] * (1 - H / size)
	for d, y in zip(uvl, strip_v):
		d.uv = (d.uv[0], y)
	bm = bmesh.new()
	bm.from_mesh(me)
	layer, deform = bm.loops.layers.uv.active, bm.verts.layers.deform.verify()
	for i in range(n):
		vs = [bm.verts.new(p) for p in V[i]]
		w = [(int(g), float(Wt[i, g])) for g in np.nonzero(Wt[i])[0]]
		for x in vs:
			for g, q in w:
				x[deform][g] = q
		for t in F:
			face = bm.faces.new([vs[j] for j in t])
			face.smooth = True
			for loop, j in zip(face.loops, t):
				loop[layer].uv = tuv[i, j]
	bm.to_mesh(me)
	bm.free()
	me.normals_split_custom_set_from_vertices([tuple(q) for q in np.concatenate([vn, nv.reshape(-1, 3)])])
	me.calc_loop_triangles()
	print(f"fur: {n} locks, {len(F) * n} triangles, patches {cw} x {ch} px; {len(me.loop_triangles)} triangles in all", flush=True)
	return n


def small(path, size=128):
	"""A tiny copy of a texture, for the clip files: they are only read for their motion."""
	img = _read(path)
	k = max(1, img.shape[0] // size)
	out = f"/tmp/fur_small_{path.split('/')[-1]}"
	_write(img[::k, ::k], out)
	return out


def cull(mat):
	"""Hides back faces in Cycles too, the way Roblox does (for the previews)."""
	nt = mat.node_tree
	out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL")
	if not mat.use_backface_culling or not out.inputs["Surface"].links or out.inputs["Surface"].links[0].from_node.type == "MIX_SHADER":
		return
	mix, geo, gone = (nt.nodes.new("ShaderNode" + k) for k in ("MixShader", "NewGeometry", "BsdfTransparent"))
	nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
	nt.links.new(out.inputs["Surface"].links[0].from_socket, mix.inputs[1])
	nt.links.new(gone.outputs[0], mix.inputs[2])
	nt.links.new(mix.outputs[0], out.inputs["Surface"])
