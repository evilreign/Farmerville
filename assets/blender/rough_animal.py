"""From an approved rough shape (rough_shapes.py) to a finished four-legged animal: one body with one texture, skinned to the
shared skeleton, with lagoon_kit.py's eyes and lids, clips, checks and export.

A species subclasses RoughQuad and sets what lagoon_kit.Quad wants except build_parts, eye and the grid, plus
    GAZE                     the way the right eye looks
    weights(P, kind, jaw)    {bone: how much of each point it carries}
    relief(P, N, T)          height in studs of what is too fine for the mesh: wrinkles, scales
    paint(P, N, T, variant)  colours. T: kind (see KINDS), inner (0..1, the lining of the mouth), hide (lagoon_skin.py)
Everything is in the rough shape's own units (studs / SCALE) unless it says studs. The right half alone is unwrapped and painted; the
left one wears the same picture, which doubles the detail.

Fine hair (rough_kit.py's see-through strips) becomes part of the same body: the bottom quarter of the texture holds HAIRS strips of hair,
each in one of the colours the strips have where they grow, and every strip takes the nearest. The texture is a PNG with alpha then, and
Animals.sortImported() lets Studio draw it see-through.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import fur_locks  # noqa: E402
import lagoon_kit as L  # noqa: E402
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
import rabbit as kit  # noqa: E402
import rough_shapes  # noqa: E402
import sculpt as S  # noqa: E402
from dino_common import jpeg_images  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from PIL import Image  # noqa: E402
from rough_kit import hair_picture  # noqa: E402
from scipy.cluster.vq import kmeans2  # noqa: E402
from scipy.ndimage import map_coordinates  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

HAIRS = 16, 2  # strips of hair side by side and above each other
HAIR_ROOM = .25  # share of the texture
KINDS = ["body", "head", "shell", "horn", "horn_j", "tongue", "tooth", "nose", "hoof", "beak", "beak_j", "flap", "ear", "hair", "feather", "tongue_j", "thigh", "shank", "foot", "dark", "comb", "leg"]


class RoughQuad(L.Quad):
	TEX = 2048
	TRIS_RANGE = (8000, 20000)
	MAX_KB = 9000
	HAIR_SOFT = 0  # over how many neighbours the light on the strips of hair is evened out
	SIDE_Y = 1.0  # the middle of the animal along its length, for pictures (studs)
	WIDE = None  # width of the pictures of the whole animal (studs), if not by its length
	LID_K = (1.055, 1.045)  # how far off the ball the lids slide, in radii: under the sculpted ones
	OPEN = (44.0, 38.0)  # degrees from the gaze to the lids' edges at rest: just inside the sculpted ones

	def __init__(self):
		self.CLIPS = dict(self.CLIPS, Squint=L.SQUINT_FRAMES)
		self.BONE_ORDER = list(self.BONE_ORDER) + list(L.LIDS)
		self.REQUIRED_BONES = list(self.BONE_ORDER)
		self.rough, units, studs, self.tris, self.look_at, self.look_size = rough_shapes.ALL[self.SPECIES]()
		self.SCALE = studs / units
		c, r = next(e for e in self.rough.eyes if e[0][0] > 0)
		self.rise = getattr(self.rough, "rise", 0.)      # how far the drawing is lifted onto its feet; all heights here are the lifted ones
		c = np.asarray(c, float) + (0, 0, self.rise)
		self.eyes = L.eye_pair(self.warp(np.asarray(c)), r * self.SCALE, self.GAZE, *self.OPEN)
		for e in self.eyes:
			e.lid_mesh, e.lid_k = self.LID_MESH, self.LID_K

	def solid(self, P):
		"""Distance to the whole animal."""
		out = np.full(len(P), 3.0)
		for c in [self.rough.c, *self.rough.parts.values()]:
			np.minimum(out, map_coordinates(np.clip(c.d, -3, 3), ((P - c.lo) / c.step).T, order=1, mode="constant", cval=3.0), out=out)
		return out

	def drop(self, P, kind):
		"""Faces (by their middles) nobody can ever see."""
		return np.zeros(len(P), bool)

	def tuck(self, P, kind):
		"""Moves points of a part where the rough shape let it stick out through another."""
		return P

	def weights(self, P, kind, jaw):
		raise NotImplementedError

	def hair_weights(self, P, root, names, A):
		"""The bones of the strips of hair: A is the skin's they grow from; a tail of loose hair may want its own."""
		return A

	def depth(self, what, P):
		"""Distance to one part alone."""
		c = self.rough.parts[what]
		return map_coordinates(np.clip(c.d, -3, 3), ((P - c.lo) / c.step).T, order=1, mode="constant", cval=3.0)

	def animator(self, arm):
		return kit.Animator(self, kit.Rig(self, arm))

	def verify(self, paths):
		return kit.verify(self, paths)

	# -- mesh --
	def body_mesh(self):
		V, F, kinds, jaw, inner, twin = [], [], [], [], [], []  # twin: for a left face, its right one's corners
		at = 0
		made = list(self.rough.objects(self.tris, self.SCALE))
		if self.rise:
			up = np.array((0, 0, self.rise))
			for o, _ in made:
				o.data.transform(Matrix.Translation(Vector(up * self.SCALE)))
			for c in {id(c): c for c in [self.rough.c, *self.rough.parts.values()]}.values():
				c.lo = np.asarray(c.lo, float) + up
			self.rough.cards = [(np.asarray(a, float) + up, np.asarray(b, float) + up, *rest) for a, b, *rest in self.rough.cards]
		for o, what in made:
			if what in ("eye", "fur"):
				continue
			me = o.data
			me.calc_loop_triangles()
			v, f = S.co(o).astype(float), np.array([t.vertices[:] for t in me.loop_triangles])
			if what not in KINDS:      # a strand of its own, a tail: its faces may be wound inside out
				if np.einsum("ij,ij->i", v[f[:, 0]] - v.mean(0), np.cross(v[f[:, 1]] - v.mean(0), v[f[:, 2]] - v.mean(0))).sum() < 0:
					f = f[:, ::-1]
				what = what.split("_")[0]
			elif what in ("horn", "horn_j", "hoof", "dark", "feather", "comb"):      # many small closed pieces, each maybe inside out
				piece = connected_components(coo_matrix((np.ones(2 * len(f)), (f[:, [0, 1]].ravel(), f[:, [1, 2]].ravel())), (len(v), len(v))), directed=False)[1][f[:, 0]]
				size = np.bincount(piece, np.einsum("ij,ij->i", v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]])))
				f = np.where((size[piece] < 0)[:, None], f[:, ::-1], f)
			v = self.warp(self.tuck(self.unwarp(v), what))
			f = f[~self.drop(self.unwarp(v[f].mean(1)), what)]
			_, one = np.unique(np.sort(f, 1), axis=0, return_index=True)  # no face twice, none without a surface
			f = f[np.sort(one)]
			f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
			far, mate = cKDTree(v).query(v * (-1, 1, 1))
			mate[far > 2e-4] = -1
			have = {tuple(sorted(t)) for t in f.tolist()}
			for t in f.tolist():
				m = mate[t]
				left = v[t, 0].mean() < -1e-6 and (m >= 0).all() and tuple(sorted(m)) in have
				twin.append([int(q) + at for q in m] if left else None)
			get = lambda n: (lambda a: (me.attributes[n].data.foreach_get("value", a), a)[1])(np.zeros(len(v), np.float32)) if n in me.attributes else np.zeros(len(v))
			V.append(v), F.append(f + at), kinds.append(np.full(len(f), KINDS.index(what))), jaw.append(get("jaw")), inner.append(get("inner"))
			at += len(v)
		for o in list(bpy.data.objects):
			bpy.data.objects.remove(o)
		V, F, kinds, self.jaw, self.inner = (np.concatenate(a) for a in (V, F, kinds, jaw, inner))
		own = [i for i, t in enumerate(twin) if t is None]
		used, flat = np.unique(F[own], return_inverse=True)
		half = S.to_object("Body", V[used], flat.reshape(-1, 3))
		assert len(half.data.polygons) == len(own), (len(half.data.polygons), len(own))
		half.data.uv_layers.new(name="UVMap")
		kit.unwrap(self, half)
		n1, by_bone, by_kind = L.add_eyes(half, self.eyes)
		hm = half.data
		hv, uv = S.co(half).astype(float), hm.uv_layers.active.data
		n0 = len(V)
		move = lambda q: int(used[q]) if q < n1 else q - n1 + n0
		faces, uvs, kd, seen = [], [], [], {}
		for p in hm.polygons:
			vs = [move(q) for q in p.vertices]
			u = [tuple(uv[i].uv) for i in p.loop_indices]
			faces.append(vs), uvs.append(u)
			kd.append(kinds[own[p.index]] if p.index < len(own) else -1)
			if p.index < len(own):
				seen[tuple(sorted(vs))] = dict(zip(vs, u))
		self.first_left = len(faces)
		for i, t in enumerate(twin):
			if t is not None:
				u = seen[tuple(sorted(t))]
				faces.append(F[i].tolist()), uvs.append([u[q] for q in t]), kd.append(kinds[i])
		bpy.data.objects.remove(half)
		V = np.concatenate([V, hv[n1:]])
		self.hair = None
		if self.rough.cards:
			if min(v for u in uvs for _, v in u) >= 0:
				uvs = [[(a, HAIR_ROOM + (1 - HAIR_ROOM) * b) for a, b in u] for u in uvs]
			hv_, hf, hu = self.hairs(len(V))
			self.hair = len(V)
			V = np.concatenate([V, hv_])
			faces += hf
			uvs += hu
			kd += [-2] * len(hf)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V.tolist(), [], faces)
		lay = me.uv_layers.new(name="UVMap")
		lay.data.foreach_set("uv", np.array([c for u in uvs for c in u], np.float32).ravel())
		me.shade_smooth()
		me.update()
		if self.hair:
			n = np.array([v.normal[:] for v in me.vertices])
			n[self.hair:] = self.hair_n
			me.normals_split_custom_set_from_vertices(n.tolist())
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		self.n0, self.face_kind = n0, np.array(kd)
		shift = lambda d: {k: [q - n1 + n0 for q in ids] for k, ids in d.items()}
		return ob, n0, shift(by_bone), shift(by_kind)

	def hairs(self, at):
		"""The strips of hair: places (studs), faces counted from `at`, and the corners' places in the texture."""
		C = self.rough.cards
		mid, N = np.array([(a[1] + b[1]) / 2 for a, b, *_ in C]), np.array([c[2] for c in C])
		mid[:, 0] = np.abs(mid[:, 0])
		N[:, 0] *= np.sign(mid[:, 0] + 1e-9)
		z = np.zeros(len(C))
		T = dict(kind=np.full(len(C), KINDS.index("body")), inner=z, hide=dict(h=z, groove=z, ridge=z, light=z + 1, ao=z + .9), hair=True)
		T["kind"][mid[:, 1] > getattr(self, "HEAD_Y", 1e9)] = KINDS.index("head")
		tone = np.concatenate([np.clip(self.paint(mid, N, T, v), 0, 1) for v in self.VARIANTS], 1)
		near = cKDTree(mid).query(mid, 9)[1]
		tone = .4 * tone + .6 * tone[near].mean(1)     # a strip has one color: close to its neighbours', or the coat looks patched
		n = HAIRS[0] * HAIRS[1]
		_, which = kmeans2(tone, n, seed=3, minit="++", iter=40)
		self.hair_tone = {v: np.array([tone[which == k, 3 * i:3 * i + 3].mean(0) if (which == k).any() else np.zeros(3) for k in range(n)]) for i, v in enumerate(self.VARIANTS)}
		V, F, U, nn, roots = [], [], [], [], []
		for (a, b, nrm, _), k in zip(C, which):
			i0, m = at + len(V), len(a)
			u0, v0 = k % HAIRS[0] / HAIRS[0], k // HAIRS[0] * HAIR_ROOM / HAIRS[1]
			roots += [len(V)] * 2 * m
			uv = lambda s, j: (u0 + s / HAIRS[0], v0 + (.01 + .98 * j / (m - 1)) * HAIR_ROOM / HAIRS[1])
			for j in range(m):
				V += [a[j], b[j]]
				nn += [nrm, nrm]
			for j in range(m - 1):
				q = i0 + 2 * j
				F += [[q, q + 1, q + 3], [q, q + 3, q + 2]]
				U += [[uv(.02, j), uv(.98, j), uv(.98, j + 1)], [uv(.02, j), uv(.98, j + 1), uv(.02, j + 1)]]
		if self.HAIR_SOFT:      # each strip lit like the coat around it: on its own it would be a light or a dark fleck
			own = np.array([c[2] for c in C], float)
			at_ = np.array([(a[1] + b[1]) / 2 for a, b, *_ in C])
			many = own[cKDTree(at_).query(at_, self.HAIR_SOFT)[1]].mean(1)
			own = np.where(np.linalg.norm(many, axis=1, keepdims=True) > .6, many, own)      # not where two sides meet, as in a beard
			own /= np.linalg.norm(own, axis=1, keepdims=True)
			nn = np.repeat(own, [2 * len(c[0]) for c in C], axis=0)
		self.hair_n, self.hair_root = np.array(nn), np.array(roots)
		return self.warp(np.array(V)), F, U

	def hair_strips(self, img, variant):
		"""Paints the strips into the bottom of a finished texture (rows bottom-up) -> with alpha."""
		T = self.TEX
		w, h = T // HAIRS[0], int(T * HAIR_ROOM) // HAIRS[1]
		pic = np.asarray(Image.open(hair_picture(f"/tmp/finish/hair_{w}.png", 4, (w * 4, h))).convert("RGBA"))[::-1].astype(float) / 255
		out = np.concatenate([img, np.ones((T, T, 1))], 2)
		for k, c in enumerate(self.hair_tone[variant]):
			p = pic[:, k % 4 * w:(k % 4 + 1) * w]
			lum, a = p[..., :3].mean(2), p[..., 3]
			lum = np.where(a > .3, lum / lum[a > .5].mean(), 1)
			up = np.linspace(0, 1, h)[:, None]
			y, x = k // HAIRS[0] * h, k % HAIRS[0] * w
			out[y:y + h, x:x + w, :3] = np.clip(c * (.55 + .45 * lum * (.86 + .3 * up))[..., None], 0, 1)
			out[y:y + h, x:x + w, 3] = a
		return out

	def texels(self, ob):
		"""Flat over the painted texels: place, normal (studs), kind, lining; and the mask."""
		me, T = ob.data, self.TEX
		uvd = np.empty(len(me.loops) * 2, np.float32)
		me.uv_layers.active.data.foreach_get("uv", uvd)
		uvd = uvd.reshape(-1, 2).astype(float) * T - .5
		co, vn = S.co(ob).astype(float), S.normals(ob).astype(float)
		tri, w = np.full((T, T), -1, np.int32), np.zeros((T, T, 3), np.float32)
		ids = []
		for p in me.polygons:
			if p.index >= self.first_left or self.face_kind[p.index] < 0:
				continue
			q = uvd[list(p.loop_indices)]
			a, v0, v1 = q[0], q[1] - q[0], q[2] - q[0]
			den = v0[0] * v1[1] - v1[0] * v0[1]
			if abs(den) < 1e-12:
				continue
			x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
			x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, T - 1)
			X, Y = np.meshgrid(np.arange(x0, x1 + 1) - a[0], np.arange(y0, y1 + 1) - a[1])
			l1, l2 = (X * v1[1] - v1[0] * Y) / den, (v0[0] * Y - X * v0[1]) / den
			l0, e = 1 - l1 - l2, -.75 * max(1 / math.sqrt(abs(den)), .02)
			ok = (l0 > e) & (l1 > e) & (l2 > e)
			ok &= (tri[y0:y1 + 1, x0:x1 + 1] < 0) | (np.minimum(np.minimum(l0, l1), l2) > -1e-6)
			tri[y0:y1 + 1, x0:x1 + 1][ok] = p.index
			w[y0:y1 + 1, x0:x1 + 1][ok] = np.stack([l0, l1, l2], -1)[ok]
		M = tri >= 0
		corner = np.zeros((len(me.polygons), 3), np.int64)
		for p in me.polygons:
			corner[p.index] = p.vertices[:3]
		c, b = corner[tri[M]], w[M][..., None]
		self.texel_at = c[:, 0]      # a corner of the face under each painted texel
		P, N = (co[c] * b).sum(1), (vn[c] * b).sum(1)
		N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
		return P, N, self.face_kind[tri[M]], np.clip((self.inner[c] * b[..., 0]).sum(1), 0, 1), M

	def textures(self, ob, by_kind, folder, variants):
		P, N, kind, inner, M = self.texels(ob)
		full = lambda a: (lambda A: (A.__setitem__(M, a), A)[1])(np.zeros(M.shape + a.shape[1:]))
		T = dict(kind=kind, inner=inner)
		shim = type("Shim", (), dict(unwarp=staticmethod(self.unwarp), relief=lambda _, parts, p, n: self.relief(p, n, T)))()
		T["hide"] = K.bake(shim, None, full(P), full(N), M, self.solid, (.3, .9, 2.0))
		p, out = self.unwarp(P), {}
		off = self.solid(p) > .12 / max(self.SCALE, 1e-6) * .3      # a strand of its own (a tail): the baking knows nothing of it
		for k, v in dict(groove=0., ridge=0., light=1., ao=.9).items():
			T["hide"][k] = np.where(off, v, T["hide"][k])
		for v in variants:
			img = full(np.clip(self.paint(p, N, T, v), 0, 1))
			img = L.overlay_eyes(kit.dilate(img, M), M, ob.data, self.eyes, by_kind, self.n0, self.LOOK[v], self.LID[v], lash=self.LASH, top=(self.LID_TOP or {}).get(v),
				under=L.skin_depth(ob.data, self.n0), depth=self.LID_DEPTH, blend=self.LID_BLEND, lip_k=self.LID_LIP_K)
			out[v] = os.path.join(folder, f"{self.SPECIES}_{v}.png")
			if self.hair:
				img = self.hair_strips(img, v)
				Image.fromarray((img[::-1] * 255 + .5).astype(np.uint8), "RGBA").save(out[v])
			else:
				L.save_png(img, out[v], f"{self.SPECIES}_{v}")
		return out

	def shade(self, T, col, crease, deep=.55):
		"""The baked relief and soft shadows over a colour."""
		k = T["hide"]
		if self.hair:      # under a coat the baked creases would show between the locks as dark flecks
			k = dict(k, groove=.25 * k["groove"], ridge=.4 * k["ridge"], light=1 + .3 * (k["light"] - 1), ao=1 - .6 * (1 - np.clip(k["ao"], 0, 1)))
		col = kit.mix(col, crease, .6 * k["groove"])
		col = kit.mix(col * (1 - .6 * deep * k["groove"])[:, None], np.minimum(col * 1.25 + .03, 1), .3 * k["ridge"])
		return np.clip(col * k["light"][:, None] * (.62 + .42 * kit.smoothstep(0, .9, k["ao"]))[:, None], 0, 1)

	# -- skin --
	def skin(self, ob, arm, by_bone):
		V = self.unwarp(S.co(ob).astype(float))[:self.n0]
		kind = np.zeros(self.n0, int)
		for p, k in zip(ob.data.polygons, self.face_kind):
			if k >= 0:
				kind[list(p.vertices)] = k
		W = self.weights(V, kind, self.jaw)
		names = list(W)
		A = np.maximum(np.stack([W[b] for b in names], 1), 0)
		A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
		keep = np.zeros_like(A, bool)
		np.put_along_axis(keep, np.argsort(-A, 1)[:, :4], True, 1)
		A = np.where(keep & (A > .02), A, 0)
		A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
		for b in self.BONE_ORDER:
			ob.vertex_groups.new(name=b)
		for j, b in enumerate(names):
			g = ob.vertex_groups[b]
			for i in np.nonzero(A[:, j])[0]:
				g.add([int(i)], float(A[i, j]), "REPLACE")
		if self.hair:  # a lock goes whole with the skin it grows from, so that none is pulled long between a leg and the body
			H = self.unwarp(S.co(ob).astype(float))[self.hair:]
			tree = cKDTree(V)
			near, root = tree.query(H)[1], tree.query((H[self.hair_root] + H[self.hair_root + 1]) / 2)[1]
			apart = np.zeros(len(H))      # how far the two disagree, for the whole lock
			np.maximum.at(apart, self.hair_root, np.abs(A[near] - A[root]).sum(1))
			near = np.where(apart[self.hair_root] > .5, root, near)
			AH = self.hair_weights(H, H[self.hair_root], names, A[near])
			for j, b in enumerate(names):
				a, g = AH[:, j], ob.vertex_groups[b]
				for i in np.nonzero(a)[0]:
					g.add([int(i) + self.hair], float(a[i]), "REPLACE")
		L.weight_eyes(ob, by_bone)
		ob.modifiers.new("Armature", "ARMATURE").object = arm
		ob.parent = arm

	# -- pictures --
	def stage(self, res, samples):
		sc = bpy.context.scene
		sc.world = sc.world or bpy.data.worlds.new("w")
		sc.world.use_nodes = True
		bg = sc.world.node_tree.nodes["Background"]
		bg.inputs[0].default_value, bg.inputs[1].default_value = (.66, .74, .82, 1), .8
		for rot, e in (((.7, -.35, -.5), 3.4), ((.9, 0, 2.4), .8)):
			s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
			s.data.energy, s.data.angle, s.rotation_euler = e, .2, rot
			sc.collection.objects.link(s)
		bpy.ops.mesh.primitive_plane_add(size=4000)
		g = bpy.context.object
		m = bpy.data.materials.new("ground")
		m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.20, .30, .12, 1)
		m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
		g.data.materials.append(m)
		cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
		sc.collection.objects.link(cam)
		sc.camera, cam.data.type, cam.data.clip_end = cam, "ORTHO", 2000
		sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", samples, True
		sc.cycles.transparent_max_bounces = 48      # many strips of hair lie behind each other
		sc.render.threads_mode, sc.render.threads = "FIXED", int(os.environ.get("THREADS", "4"))
		sc.render.resolution_x = sc.render.resolution_y = res
		sc.view_settings.view_transform = "Standard"
		return cam

	def shoot(self, cam, arm, anim, path, view, clip=None, f=0, at=None, wide=None, jaw=0.0):
		basis = anim.pose(clip, f) if clip else {}
		for pb in arm.pose.bones:
			pb.matrix_basis = basis.get(pb.name, Matrix.Identity(4))
		if jaw:
			pb = arm.pose.bones["Jaw"]
			pb.matrix_basis = anim.rig.basis_from_axes("Jaw", kit.Rx(-jaw), None)
		v = Vector(view).normalized()
		(_, _), (_, long), (_, tall) = self.SIZE_RANGE
		c = Vector(at) if at is not None else Vector((0, self.SIDE_Y, tall * .45))
		cam.location, cam.rotation_euler, cam.data.ortho_scale = c + v * 60, (-v).to_track_quat("-Z", "Y").to_euler(), wide or self.WIDE or long * 1.12
		bpy.context.scene.render.filepath = path
		bpy.ops.render.render(write_still=True)


SHOTS = dict(side=dict(view=(-1, 0, .06)), three=dict(view=(-.8, .85, .32)), front=dict(view=(0, 1, .08)), back=dict(view=(-.75, -.85, .4)),
	head=dict(view=(-.75, .8, .12), head=1), profile=dict(view=(-1, 0, 0), head=1), face=dict(view=(0, 1, 0), head=1), open=dict(view=(-.75, .8, .02), head=1, jaw=20))


def nt_alpha(mat):
	return mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"].is_linked


def fur_shadow(mat):
	"""The locks throw no hard shadows on each other in these pictures: the game's soft ones don't show them either, and on a white coat they are dark flecks."""
	nt = mat.node_tree
	new, ln = nt.nodes.new, nt.links.new
	ray, uv, xyz, low, both, keep = new("ShaderNodeLightPath"), new("ShaderNodeUVMap"), new("ShaderNodeSeparateXYZ"), new("ShaderNodeMath"), new("ShaderNodeMath"), new("ShaderNodeMath")
	low.operation, both.operation, keep.operation = "LESS_THAN", "MULTIPLY", "SUBTRACT"
	low.inputs[1].default_value = HAIR_ROOM
	keep.use_clamp = True
	ln(uv.outputs[0], xyz.inputs[0])
	ln(xyz.outputs["Y"], low.inputs[0])
	ln(low.outputs[0], both.inputs[0])
	ln(ray.outputs["Is Shadow Ray"], both.inputs[1])
	ln(nt.nodes["Tex"].outputs["Alpha"], keep.inputs[0])
	ln(both.outputs[0], keep.inputs[1])
	ln(keep.outputs[0], nt.nodes["Principled BSDF"].inputs["Alpha"])


def run(sp):
	"""--look [shots] : a model with its first colour (or those of --variants a,b) and pictures in /tmp/finish/<Species>; clip:frame is a shot too.
	--keep: with the textures already there.
	Without it: everything, as lagoon_kit.run_quad."""
	args = sys.argv[1:]
	pick = lambda flag, default: args[args.index(flag) + 1].split(",") if flag in args else default
	look = "--look" in args
	variants = pick("--variants", sp.VARIANTS[:1] if look else sp.VARIANTS)
	out = L.Out(sp.SPECIES, look)
	tmp = f"/tmp/finish/{sp.SPECIES}"
	os.makedirs(tmp, exist_ok=True)
	if look and "--keep" in args:  # the model as it was last built: unwrapping it again would not fit the picture
		bpy.ops.wm.open_mainfile(filepath=f"{tmp}/model.blend")
		arm, ob = (next(o for o in bpy.data.objects if o.type == t) for t in ("ARMATURE", "MESH"))
		mat = ob.data.materials[0]
		tex = {v: os.path.join(out.tex, f"{sp.SPECIES}_{v}.png") for v in variants}
	else:
		kit.clear_scene()
		ob, n0, by_bone, by_kind = sp.body_mesh()
		ob.data.calc_loop_triangles()
		print(f"Body: {len(ob.data.vertices)} verts, {len(ob.data.loop_triangles)} tris, {sp.first_left} faces painted")
		tex = sp.textures(ob, by_kind, out.tex, variants)
		mat = kit.make_material(sp, tex[variants[0]])
		if sp.hair:
			nt = mat.node_tree
			nt.links.new(nt.nodes["Tex"].outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
		ob.data.materials.append(mat)
		arm = kit.build_armature(sp)
		sp.skin(ob, arm, by_bone)
	anim = sp.animator(arm)
	if look:
		if "--keep" not in args:
			bpy.ops.wm.save_as_mainfile(filepath=f"{tmp}/model.blend")
		if nt_alpha(mat):
			fur_shadow(mat)
			fur_locks.cull(mat)  # one-sided, as in the game
		cam = sp.stage(int(os.environ.get("RES", "640")), int(os.environ.get("SAMPLES", "12")))
		bpy.context.scene.view_settings.exposure = float(os.environ.get("EXPOSURE", "0"))
		for v in variants:
			kit.set_variant_image(mat, tex[v])
			for name in pick("--look", ["side", "three", "head", "open"]):
				s = dict(SHOTS.get(name) or dict(view=eval(os.environ.get("EYE", "(-.9, .55, .22)"))))
				if s.pop("head", 0):
					s.update(at=sp.warp(sp.look_at), wide=sp.look_size * sp.SCALE)
				if name not in SHOTS:
					c, f = name.split(":")
					s.update(clip=c, f=int(f), wide=float(os.environ.get("WIDE", "0")) or None)
				sp.shoot(cam, arm, anim, f"{tmp}/{v}_{name.replace(':', '')}.png", **s)
		return
	lua = L.game_data(sp.SPECIES, ob, arm, sp.eyes, sp.NECK, n0)
	paths, clips = [], list(sp.CLIPS)
	kit.set_variant_image(mat, fur_locks.small(tex[variants[0]]))  # nobody looks at the clips' own bodies
	for clip in clips:
		kit.remove_actions()
		L.make_quad_action(anim, clip)
		paths.append(L.export(out.clip(clip), arm, ob, clip == "Squint"))
	kit.remove_actions()
	for clip in clips:
		L.make_quad_action(anim, clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	for v in tex:
		kit.set_variant_image(mat, tex[v])
		paths.append(L.export(out.variant(v), arm, ob))
	for p in paths:
		jpeg_images(p)
	print(f"planted feet out of reach (studs): { {c: round(v, 3) for c, v in anim.excess.items() if v > .001} or 'none'}")
	L.finish(out, list(tex), dict(sp.VIEW, frames=sp.CLIPS), paths, lambda: sp.verify(paths), lua)
	print("Ground speed: " + ", ".join(f"{c} {g['v']:g}" for c, g in sp.GAITS.items()) + " studs/s")
