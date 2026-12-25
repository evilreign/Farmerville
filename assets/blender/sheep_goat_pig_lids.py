"""Eyelids and the `Squint` clip for the sheep, goat and pig generators.

Used by sheep.py, goat.py and pig.py (pig and hog bodies; each body gets its
own lids, fitted to its own eyes). Each eye gets an upper and a lower lid in
the single Body mesh, every lid vertex weighted 100 % to its lid bone (`LidL`,
`LidR` upper, `LidLowL`, `LidLowR` lower; children of `Head`, heads at the
lid pivot O behind the eye; L = the animal's left = -X, like the legs).

Geometry: O sits on the eye normal at the depth that makes the skin around
the eye closest to a sphere around O (so a lid rotating about O slides along
the skin). A smooth fit of the skin radius around O gives the lid surface:
each lid is laid out in its held-squint place as a thin skin-coloured sheet
on the skin (the eye's outline grown a little, cut by a straight leading edge
with a round, dark lash rim), then rotated back to its open place above
(upper) / below (lower) the eye and sunk just under the skin, so the open eye
looks exactly as before (nothing covers it). Lids get their own UV islands.
The columns along each lid crowd toward its corners, so the outline is a smooth
arc (~300 triangles for all 4 lids). Paint: the coat colour next to the lid,
lifted toward a light warm grey on dark coats (lid_min / lid_lift / lid_tone),
so a shut lid never vanishes into a dark face and eye, and a dark lash line on
the free edge.

Squint (24 fps, 48 frames, not looped; keys only the 4 lid bones): frames
0..12 the lids come out from under the skin while they start to slide, they
ease slowly into a hard squint by frame 30 (upper lids over ~60 % of the eye
height at its centre, less on the goat whose pupil sits high; the edge tilted
~12 deg so the inner corner toward the nose is lower = angry brow; the lower
lids rise ~15 %), frames 30..48 hold perfectly still. Each lid swings on one
hinge: the eye's level front-back axis (tangent to the eye, turned by the tilt
so it runs along the lid edge), so the upper lid sweeps DOWN from above the
eye and the lower lid up from below, never round the eye like a wiper.
Lid vertices never pass under the eye surface on the way (constrained in the
build, checked on re-import).
"""

from __future__ import annotations

import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

LID_BONES = ("LidL", "LidR", "LidLowL", "LidLowR")
SQUINT = "Squint"
SQUINT_FRAMES = 48
SQUINT_CLOSE = 30  # frames 0..30 ease in, 30..48 hold
EMERGE = 12  # frames 0..12: the lids come out from under the skin as they start to slide
EMERGE_START_ROT = 2  # the slide over the eye starts here

N_SEG = 9  # lateral segments per upper lid (spaced closer toward the corners: a smooth outline)
N_SEG_LOW = 6  # ... per lower lid
# Cross-section loops (a: 0 = leading edge .. 1 = back edge, thickness fraction, outer side?).
UPPER = [
	(1.0, 0.0, 1),     # far edge: a thin sheet ending on the skin
	(0.5, 0.7, 1),     # outer
	(0.08, 1.0, 1),    # outer, at the leading edge
	(-1.0, 0.5, 1),    # the round rim of the leading edge (a < 0: just past the edge)
	(0.4, 0.0, 0),     # inner side (faces the eye)
]
LOWER = [
	(1.0, 0.0, 1),
	(0.35, 0.9, 1),
	(-1.0, 0.5, 1),
	(0.4, 0.0, 0),
]


def _n(v):
	v = np.asarray(v, float)
	return v / np.linalg.norm(v)


def _rot(axis, ang):
	"""3x3 rotation (numpy) about a unit axis by ang radians."""
	return np.array(Matrix.Rotation(ang, 3, Vector(axis)))


class Eye:
	"""One eye: frame, centre O, angular extent of the painted eye."""

	def __init__(self, side, centre, radii, bvh, depth, forward=(0, 1, 0)):
		self.side = side
		self.c = np.asarray(centre, float)
		self.radii = np.asarray(radii, float)
		# Surface normal: mean face normal of the body near the eye.
		acc = np.zeros(3)
		for dx in (-0.03, 0.0, 0.03):
			for dy in (-0.03, 0.0, 0.03):
				for dz in (-0.03, 0.0, 0.03):
					_, nrm, _, _ = bvh.find_nearest(Vector(self.c + np.array([dx, dy, dz])))
					acc += np.array(nrm[:])
		n0 = _n(acc)
		if n0[0] * self.c[0] < 0:
			n0 = -n0
		self.n = n0
		up = np.array([0, 0, 1.0]) - n0[2] * n0
		self.u = _n(up)
		self.w = np.cross(self.n, self.u)
		self.sigma = 1.0 if np.dot(self.w, forward) > 0 else -1.0  # +w is toward the nose?
		self.O = self.c - self.n * depth
		self.depth = depth

	def dirs(self, alpha, beta):
		a = np.asarray(alpha, float)[..., None]
		b = np.asarray(beta, float)[..., None]
		return np.cos(b) * (np.cos(a) * self.n + np.sin(a) * self.u) + np.sin(b) * self.w

	def angles(self, P):
		q = np.asarray(P, float) - self.O
		qn = q @ self.n
		qu = q @ self.u
		qw = q @ self.w
		r = np.sqrt(qn * qn + qu * qu + qw * qw)
		beta = np.arcsin(np.clip(qw / r, -1, 1))
		alpha = np.arctan2(qu, qn)
		return alpha, beta, r


def ray_r(bvh, O, D, far=1.5):
	"""Distance from O to the body surface along each unit direction (first hit)."""
	out = np.full(len(D), np.nan)
	o = Vector(O)
	for i, d in enumerate(D):
		hit = bvh.ray_cast(o, Vector(d), far)
		if hit[0] is not None:
			out[i] = hit[3]
	return out


def body_bvh(ob):
	me = ob.data
	co = [ob.matrix_world @ v.co for v in me.vertices]
	return BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons])


def eye_extent(eye, bvh):
	"""Angular extent (alpha, beta) of the painted eye (inside its ellipsoid on the surface)."""
	A, B = np.meshgrid(np.linspace(-0.9, 0.9, 91), np.linspace(-0.9, 0.9, 91), indexing="ij")
	D = eye.dirs(A.ravel(), B.ravel())
	r = ray_r(bvh, eye.O, D)
	ok = ~np.isnan(r)
	P = eye.O + D[ok] * r[ok, None]
	q = np.sqrt(np.sum(((P - eye.c) / eye.radii) ** 2, 1))
	m = q < 1.0
	a, b = A.ravel()[ok][m], B.ravel()[ok][m]
	return dict(top=a.max(), bot=a.min(), lo=b.min(), hi=b.max(), n=int(m.sum()))


class LidSet:
	"""All four lids of one body: geometry, bones and the Squint motion."""

	def __init__(self, ob, eyes, cfg):
		"""eyes: {side: (centre, radii)} in final (mesh) space; cfg: tuning dict."""
		self.cfg = dict(
			depth=0.16,       # first guess of the pivot depth behind the eye (studs)
			auto_depth=True,  # ... then the best-fitting one
			gap=0.0025,       # lid above the (fitted) skin
			thick=0.007, thick_low=0.006,  # lid thickness at the leading edge
			open_m=0.006,     # open lid edge this far beyond the eye's outline
			cover=0.6,        # squint: upper lid over this much of the eye height (centre)
			low_rise=0.15,    # squint: lower lid rises over this much of the eye height
			tilt=12.0,        # squint: upper lid tilt, inner corner down (degrees)
			low_tilt=-4.0,    # lower lid tilt
			hide=0.006,       # open lids this far under the skin
			grow=1.25,        # lid footprint = the eye's outline grown by this (covers the soft paint edge)
		)
		self.cfg.update(cfg)
		c = self.cfg
		bvh = body_bvh(ob)
		self.eyes = {}
		self.ext = {}
		for s, (centre, radii) in eyes.items():
			e = Eye(s, centre, radii, bvh, c["depth"])
			if c.get("auto_depth", True):
				e = Eye(s, centre, radii, bvh, self._best_depth(e, bvh))
			self.eyes[s] = e
			self.ext[s] = eye_extent(e, bvh)
			self._fit(e, self.ext[s], bvh)
		self.lids = {}  # bone -> dict
		for s, e in self.eyes.items():
			x = self.ext[s]
			h = x["top"] - x["bot"]
			ac, ha = 0.5 * (x["top"] + x["bot"]), 0.5 * h
			bc, hb = 0.5 * (x["lo"] + x["hi"]), 0.5 * (x["hi"] - x["lo"])
			m = c["open_m"] / e.depth
			ell = dict(ac=ac, ha=ha, bc=bc, hb=hb, m=m)
			# Upper lid: open, its leading edge just above the eye; the squint drops it to
			# cover `cover` of the eye height (at the centre) and tilts it (inner corner down).
			target = x["top"] - c["cover"] * h
			Ru = self._hinge(e, ell, target, c["tilt"], 1.0)
			self.lids["Lid" + s] = dict(eye=s, sgn=1.0, R=Ru, ell=ell, profile=UPPER, nseg=N_SEG,
				thick=c["thick"], alpha_t=target, tilt=c["tilt"])
			# Lower lid: leading edge just below the eye, rises a little.
			low_t = x["bot"] + c["low_rise"] * h
			Rl = self._hinge(e, ell, low_t, c["low_tilt"], -1.0)
			self.lids["LidLow" + s] = dict(eye=s, sgn=-1.0, R=Rl, ell=ell, profile=LOWER, nseg=N_SEG_LOW,
				thick=c["thick_low"], alpha_t=low_t, tilt=c["low_tilt"])
		self.bvh = bvh

	@staticmethod
	def _best_depth(e, bvh):
		"""Depth of the lid pivot O behind the eye that makes the skin over the eye and the
		area the lids travel over closest to a sphere around O (so the lids hug it)."""
		x = eye_extent(e, bvh)
		h = x["top"] - x["bot"]
		A, B = np.meshgrid(np.linspace(x["bot"] - 0.35 * h, x["top"] + 0.6 * h, 25), np.linspace(x["lo"], x["hi"], 15), indexing="ij")
		D = e.dirs(A.ravel(), B.ravel())
		r = ray_r(bvh, e.O, D)
		ok = ~np.isnan(r)
		P = e.O + D[ok] * r[ok, None]
		best = None
		for d in np.linspace(0.08, 0.6, 53):
			rr = np.linalg.norm(P - (e.c - e.n * d), axis=1)
			sp = rr.std()
			if best is None or sp < best[0]:
				best = (sp, d)
		e.depth_spread = best[0]
		return float(best[1])

	@staticmethod
	def _terms(A, B):
		return np.stack([np.ones_like(A), A, B, A * A, A * B, B * B, A ** 3, A * A * B, A * B * B, B ** 3], -1)

	def _fit(self, e, x, bvh):
		"""Smooth (cubic) fit of the body surface radius r(alpha, beta) around the eye, so the
		lids follow a smooth surface instead of the mesh facets. `off` lifts the fit so it is
		never below the mesh over the eye."""
		ac, ha = 0.5 * (x["top"] + x["bot"]), 0.5 * (x["top"] - x["bot"])
		bc, hb = 0.5 * (x["lo"] + x["hi"]), 0.5 * (x["hi"] - x["lo"])
		A, B = np.meshgrid(np.linspace(ac - 3.2 * ha, ac + 3.2 * ha, 49), np.linspace(bc - 2.0 * hb, bc + 2.0 * hb, 37), indexing="ij")
		A, B = A.ravel(), B.ravel()
		D = e.dirs(A, B)
		r = ray_r(bvh, e.O, D)
		ok = ~np.isnan(r)
		P = e.O + D[ok] * r[ok, None]
		q = np.sqrt(np.sum(((P - e.c) / e.radii) ** 2, 1))
		w = 1.0 / (1.0 + (q / 1.5) ** 4)
		T = self._terms(A[ok], B[ok])
		coef, *_ = np.linalg.lstsq(T * w[:, None], r[ok] * w, rcond=None)
		res = r[ok] - T @ coef
		e.coef = coef
		e.off = float(max(res[q < 1.2].max(), 0.0))
		e.off_wide = float(max(res[q < 2.4].max(), 0.0))
		e.res_rms = float(np.sqrt(np.mean(res[q < 1.5] ** 2)))

	def surf(self, e, D):
		"""Fitted body radius along unit directions D (rows) from O, and the eye metric q."""
		q3 = D @ np.stack([e.n, e.u, e.w], 1)
		al = np.arctan2(q3[:, 1], q3[:, 0])
		be = np.arcsin(np.clip(q3[:, 2], -1, 1))
		r = self._terms(al, be) @ e.coef
		P = e.O + D * r[:, None]
		q = np.sqrt(np.sum(((P - e.c) / e.radii) ** 2, 1))
		return r, q

	@staticmethod
	def _hinge(e, ell, alpha_t, tilt_deg, sg):
		"""Squint rotation (3x3, armature axes) about O for one lid: a single hinge swing
		about the eye's horizontal w axis (level, front-back along the side of the head,
		tangent to the eye), turned by the tilt about the eye normal so it lies parallel to
		the lid's tilted leading edge. The lid therefore travels straight across its own edge:
		the upper lid sweeps DOWN from above the eye, the lower lid up from below (never
		round the eye like a wiper). The angle takes the open edge from just clear of the
		eye's outline (margin m) to the held line through alpha_t."""
		t = math.radians(tilt_deg)
		axis = _rot(e.n, e.sigma * t) @ e.w
		slope = -e.sigma * math.tan(t)
		nn = math.sqrt(1.0 + slope * slope)
		support = math.sqrt(ell["ha"] ** 2 + (ell["hb"] * slope) ** 2) / nn
		d_held = sg * (alpha_t - ell["ac"]) / nn  # held edge, signed toward the lid's own side
		ang = support + ell["m"] - d_held
		return _rot(axis, -sg * ang)

	def rot_at(self, bone, lam):
		"""Rotation at fraction lam (0 = open, 1 = full squint), slerped."""
		q = Matrix(self.lids[bone]["R"].tolist()).to_quaternion()
		return np.array(Quaternion().slerp(q, lam).to_matrix())

	# -- geometry --
	def build(self, ob):
		"""Append the lid shells to the Body mesh. Returns {bone: vertex indices}.

		Each lid is laid out in its held-squint place: the part of the eye (grown by
		`grow`) on the far side of the lid's straight, tilted leading edge, a thin sheet on
		the skin with a round rim at the leading edge. It is then rotated back to the
		open place above (upper) / below (lower) the eye and sunk just under the skin."""
		c = self.cfg
		me = ob.data
		verts, faces, attr = [], [], []
		base = len(me.vertices)
		self.vids = {}
		lams = np.linspace(0, 1, 13)
		for bone, L in self.lids.items():
			e = self.eyes[L["eye"]]
			E = L["ell"]
			prof = L["profile"]
			nseg = L["nseg"]
			sg = L["sgn"]
			k = c["grow"]
			Rf = L["R"]
			Rinv = Rf.T
			# Leading edge in the held squint: straight, through (alpha_t, bc), tilted
			# (the side toward the nose lower for the upper lid).
			slope = -e.sigma * math.tan(math.radians(L["tilt"]))

			def line(beta):
				return L["alpha_t"] + slope * (beta - E["bc"])

			def bound(beta):
				t = min(abs(beta - E["bc"]) / (E["hb"] * k), 1.0)
				return E["ac"] + sg * E["ha"] * k * math.sqrt(max(1 - t * t, 0.0))
			bb = np.linspace(E["bc"] - E["hb"] * k, E["bc"] + E["hb"] * k, 801)
			inside = [b for b in bb if sg * (bound(b) - line(b)) > 0.15 * E["ha"]]
			b0, b1 = min(inside), max(inside)
			# Cosine spacing: the columns crowd toward the corners, where the outline
			# curves fastest, so it reads as a smooth arc.
			cols = b0 + (b1 - b0) * 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, nseg + 1)))
			start = base + len(verts)
			ring = []
			rim = 0.6 * L["thick"] / e.depth
			for j, beta in enumerate(cols):
				u = (beta - b0) / (b1 - b0)
				taper = 0.15 + 0.85 * math.sin(math.pi * u) ** 0.5
				a0 = line(beta)
				a1 = bound(beta)
				col = []
				for a, tf, outer in prof:
					alpha = a0 - sg * rim if a < 0 else a0 + a * (a1 - a0)
					df = e.dirs(alpha, beta)
					rr_f, _ = self.surf(e, df[None])
					r_in = rr_f[0] + c["gap"] + e.off_wide
					# Never under the eye on the way from the open place to the squint.
					D = np.array([self.rot_at(bone, lam) @ (Rinv @ df) for lam in lams])
					rr, q = self.surf(e, D)
					over = q < 1.05
					if over.any():
						r_in = max(r_in, (rr[over] + c["gap"] + e.off).max())
					pf = e.O + df * (r_in + tf * L["thick"] * taper)
					verts.append(tuple(e.O + Rinv @ (pf - e.O)))
					attr.append((max(a, 0.0), outer, bone))
					col.append(len(verts) - 1 + base)
				ring.append(col)
			kp = len(prof)
			for j in range(nseg):
				for i in range(kp):
					a0_, a1_ = ring[j][i], ring[j][(i + 1) % kp]
					b0_, b1_ = ring[j + 1][i], ring[j + 1][(i + 1) % kp]
					faces.append((a0_, a1_, b1_, b0_))
			faces.append(tuple(ring[0][::-1]))
			faces.append(tuple(ring[-1]))
			self.vids[bone] = list(range(start, base + len(verts)))
		# At rest the lids hide just under the skin (the open eye looks exactly as before):
		# shift each lid inward along the eye normal until it is fully under the body
		# surface. The Squint clip first pushes them back out (frames 0..EMERGE), then
		# slides them over the eye.
		V = np.array(verts)
		for bone, L in self.lids.items():
			e = self.eyes[L["eye"]]
			ids = [i - base for i in self.vids[bone]]
			L["sink"] = self._sink(e, V[ids])
			V[ids] -= e.n * L["sink"]
		verts = [tuple(v) for v in V]
		self._append(ob, verts, faces)
		self.attr = attr
		self.base = base
		return self.vids

	def layout_uvs(self, ob):
		"""One clean UV island per lid (its strip unrolled: columns across, the cross-section
		loop along), plus one small planar island per end cap, at about twice the body's
		texel density. Call between the smart-UV projection and the island packing."""
		me = ob.data
		uv = me.uv_layers.active.data
		co = np.array([v.co[:] for v in me.vertices])
		lid_ids = set(i for v in self.vids.values() for i in v)
		# Body texel density (UV units per stud).
		num = den = 0.0
		for p in me.polygons:
			if p.vertices[0] in lid_ids:
				continue
			lu = [uv[li].uv for li in p.loop_indices]
			a2 = 0.0
			for i in range(1, len(lu) - 1):
				a2 += abs((lu[i] - lu[0]).cross(lu[i + 1] - lu[0])) * 0.5
			num += math.sqrt(a2)
			den += math.sqrt(max(p.area, 1e-12))
		dens = 2.0 * num / max(den, 1e-9)
		for bone, ids in self.vids.items():
			L = self.lids[bone]
			k = len(L["profile"])
			nseg = L["nseg"]
			P = co[ids].reshape(nseg + 1, k, 3)
			# u along the columns (mean spacing), v around the loop (mean perimeter).
			du = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)
			U = np.concatenate([[0], np.cumsum(du)])
			dv = np.linalg.norm(P[:, [(i + 1) % k for i in range(k)]] - P, axis=2).mean(0)
			V = np.concatenate([[0], np.cumsum(dv)])  # V[k] = the seam back at vertex 0
			idx = {vid: n for n, vid in enumerate(ids)}
			ox = 0.0
			for p in me.polygons:
				if p.vertices[0] not in idx:
					continue
				vs = [idx[v] for v in p.vertices]
				js = [v // k for v in vs]
				iis = [v % k for v in vs]
				if len(vs) == 4 and len(set(js)) == 2:
					# Strip quad: a loop edge (i, i+1) between two columns.
					wrap = max(iis) == k - 1 and min(iis) == 0
					for li, j, i in zip(p.loop_indices, js, iis):
						vv = V[k] if (wrap and i == 0) else V[i]
						uv[li].uv = (U[j] * dens, vv * dens)
				else:
					# End cap: planar projection.
					pts = co[[ids[v] for v in vs]]
					c0 = pts.mean(0)
					nrm = np.array(p.normal[:])
					t1 = pts[0] - c0
					t1 -= nrm * (t1 @ nrm)
					t1 /= max(np.linalg.norm(t1), 1e-9)
					t2 = np.cross(nrm, t1)
					off = np.array([U[-1] * dens + 0.01 + ox, 0.0])
					ox += 0.02
					for li, q in zip(p.loop_indices, pts):
						d = q - c0
						uv[li].uv = tuple(off + np.array([d @ t1, d @ t2]) * dens + 0.01)

	def _sink(self, e, P):
		"""Smallest shift along -n that puts every point at least `hide` under the mesh."""
		hide = self.cfg["hide"]
		for sk in np.arange(0.0, 0.12, 0.001):
			Q = P - e.n * sk
			ok = True
			for q in Q:
				d = q - e.O
				dist = np.linalg.norm(d)
				hit = self.bvh.ray_cast(Vector(e.O), Vector(d / dist), 2.0)
				if hit[0] is not None and dist > hit[3] - hide:
					ok = False
					break
			if ok:
				return float(sk)
		return 0.12

	def _append(self, ob, verts, faces):
		import bmesh
		bm = bmesh.new()
		bm.from_mesh(ob.data)
		bm.verts.ensure_lookup_table()
		nv = []
		for v in verts:
			nv.append(bm.verts.new(v))
		bm.verts.ensure_lookup_table()
		base = len(bm.verts) - len(verts)
		for f in faces:
			fv = [bm.verts[i] for i in f]
			nf = bm.faces.new(fv)
			nf.smooth = True
		bm.normal_update()
		bm.to_mesh(ob.data)
		bm.free()
		me = ob.data
		# Outward normals: the cross-section loop order decides it; fix per lid if inverted.
		me.update()
		for bone, ids in self.vids.items():
			e = self.eyes[self.lids[bone]["eye"]]
			pts = np.array([me.vertices[i].co[:] for i in ids])
			cen = pts.mean(0)
			flip = 0
			cnt = 0
			ids_set = set(ids)
			for p in me.polygons:
				if p.vertices[0] in ids_set:
					cnt += 1
					if np.dot(np.array(p.normal[:]), np.array(p.center[:]) - cen) < 0:
						flip += 1
			if flip > cnt / 2:
				for p in me.polygons:
					if p.vertices[0] in ids_set:
						p.flip()
		me.update()
		for p in me.polygons:
			p.use_smooth = True

	# -- texture --
	def raster(self, ob, res):
		"""Per texel: lid mask, a (0 leading .. 1 back), outer flag, lid index."""
		me = ob.data
		me.calc_loop_triangles()
		uvd = me.uv_layers.active.data
		names = list(self.lids)
		A = np.zeros((res, res))
		O = np.zeros((res, res))
		K = -np.ones((res, res), int)
		va = {}
		for i, (a, outer, bone) in enumerate(self.attr):
			va[self.base + i] = (a, outer, names.index(bone))
		for tri in me.loop_triangles:
			vi = list(tri.vertices)
			if vi[0] not in va:
				continue
			uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
			x0, y0 = np.floor(uv.min(0)).astype(int)
			x1, y1 = np.ceil(uv.max(0)).astype(int)
			x0, y0 = max(x0 - 1, 0), max(y0 - 1, 0)
			x1, y1 = min(x1 + 1, res - 1), min(y1 + 1, res - 1)
			xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
			px = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
			a, b, cc = uv
			v0, v1 = b - a, cc - a
			den = v0[0] * v1[1] - v1[0] * v0[1]
			if abs(den) < 1e-12:
				continue
			d = px - a
			l1 = (d[:, 0] * v1[1] - v1[0] * d[:, 1]) / den
			l2 = (v0[0] * d[:, 1] - d[:, 0] * v0[1]) / den
			l0 = 1 - l1 - l2
			ok = (l0 > -0.05) & (l1 > -0.05) & (l2 > -0.05)
			if not ok.any():
				continue
			L = np.stack([l0, l1, l2], 1)[ok]
			pi = px[ok].astype(int)
			at = np.array([va[v] for v in vi], float)
			A[pi[:, 1], pi[:, 0]] = L @ at[:, 0]
			O[pi[:, 1], pi[:, 0]] = L @ at[:, 1]
			K[pi[:, 1], pi[:, 0]] = int(at[0, 2])
		return dict(mask=K >= 0, a=A, outer=O, k=K, names=names)

	def skin_colours(self, paint_fn):
		"""Skin colour next to each lid (median of paint around it, away from the eye)."""
		out = {}
		for bone, L in self.lids.items():
			e = self.eyes[L["eye"]]
			x = self.ext[L["eye"]]
			h = x["top"] - x["bot"]
			E = L["ell"]
			edge = E["ac"] + L["sgn"] * E["ha"]
			al = np.linspace(edge + L["sgn"] * 0.5 * h, edge + L["sgn"] * 1.1 * h, 5)
			be = np.linspace(x["lo"], x["hi"], 7)
			A, B = np.meshgrid(al, be, indexing="ij")
			D = e.dirs(A.ravel(), B.ravel())
			r = np.nan_to_num(ray_r(self.bvh, e.O, D), nan=e.depth)
			P = e.O + D * r[:, None]
			N = []
			for p in P:
				_, nrm, _, _ = self.bvh.find_nearest(Vector(p))
				N.append(nrm[:])
			N = np.array(N)
			cols = paint_fn(P, N)
			out[bone] = np.median(cols, 0)
		return out

	def paint(self, img, lr, paint_fn):
		"""Overwrite the lid texels of img (res x res x 3, bottom-up rows)."""
		cols = self.skin_colours(paint_fn)
		m = lr["mask"]
		a = lr["a"][m]
		outer = lr["outer"][m]
		k = lr["k"][m]
		base = np.array([cols[lr["names"][i]] for i in k])
		# Dark coats: a lid the colour of the coat vanishes over the dark eye, so lift it
		# toward a light warm grey (lid_tone), the darker the coat the more; light coats
		# keep their own colour. The dark lash line then outlines the free edge.
		lum = base @ np.array([0.3, 0.59, 0.11])
		lift = np.clip((self.cfg.get("lid_min", 0.5) - lum) / 0.3, 0.0, 1.0) * self.cfg.get("lid_lift", 0.9)
		tone = np.array(self.cfg.get("lid_tone", (0.72, 0.63, 0.6)))
		base = base + (tone[None] - base) * lift[:, None]
		lash_c = base * 0.15 + np.array([0.04, 0.03, 0.03]) * 0.85
		# Soft roundness: a touch lighter on the lid's crown, a crease shadow at the back edge.
		# The lid hangs over the eye: a little deeper toward its edge (menace), lighter higher up.
		crown = 0.93 + 0.07 * np.clip(a / 0.5, 0, 1) - 0.05 * np.clip((a - 0.8) / 0.2, 0, 1)
		col = base * crown[:, None]
		col = col * (0.8 + 0.2 * outer)[:, None]  # the inner side is in shadow
		lash = np.clip((0.2 - a) / 0.1, 0, 1)
		lash = lash * lash * (3 - 2 * lash)
		col = col * (1 - lash[:, None]) + lash_c * lash[:, None]
		img[m] = np.clip(col, 0, 1)
		return img

	# -- rig --
	def add_bones(self, arm):
		bpy.context.view_layer.objects.active = arm
		arm.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		ad = arm.data
		for bone, L in self.lids.items():
			e = self.eyes[L["eye"]]
			eb = ad.edit_bones.new(bone)
			eb.head = Vector(e.O)
			eb.tail = Vector(e.O + e.n * 0.08)
			eb.roll = 0.0
			eb.use_deform = True
			eb.parent = ad.edit_bones["Head"]
			eb.use_connect = False
		bpy.ops.object.mode_set(mode="OBJECT")
		for pb in arm.pose.bones:
			pb.rotation_mode = "QUATERNION"

	def skin(self, ob):
		ids = [i for v in self.vids.values() for i in v]
		for g in ob.vertex_groups:
			g.remove(ids)
		for bone, v in self.vids.items():
			g = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
			g.add(v, 1.0, "REPLACE")

	# -- clip --
	@staticmethod
	def squint_lam(f):
		"""Lid travel (0 open .. 1 squint): a slow, menacing ease that settles hard at frame 30."""
		s = min(max((f - EMERGE_START_ROT) / (SQUINT_CLOSE - EMERGE_START_ROT), 0.0), 1.0)
		return s * s * s * (s * (s * 6 - 15) + 10)

	@staticmethod
	def emerge(f):
		"""Lids pushed out from under the skin (0 hidden .. 1 out), frames 0..EMERGE."""
		s = min(max(f / EMERGE, 0.0), 1.0)
		return s * s * (3 - 2 * s)

	def squint_basis(self, arm, f):
		out = {}
		lam = self.squint_lam(f)
		em = self.emerge(f)
		for bone, L in self.lids.items():
			e = self.eyes[L["eye"]]
			Rn = self.rot_at(bone, lam)
			t = Vector(Rn @ e.n) * (L["sink"] * em)
			R = Matrix(Rn.tolist())
			r3 = arm.data.bones[bone].matrix_local.to_3x3()
			B = (r3.inverted() @ R @ r3).to_4x4()
			B.translation = r3.inverted() @ t
			out[bone] = B
		return out

	def make_action(self, arm, iter_fcurves):
		act = bpy.data.actions.new(SQUINT)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		for f in range(SQUINT_FRAMES + 1):
			basis = self.squint_basis(arm, f)
			for bone, B in basis.items():
				pb = arm.pose.bones[bone]
				loc, q, _ = B.decompose()
				pb.rotation_quaternion = q
				pb.location = loc
				pb.scale = (1, 1, 1)
				pb.keyframe_insert("rotation_quaternion", frame=f)
				pb.keyframe_insert("location", frame=f)
		act.use_frame_range = True
		act.frame_start = 0
		act.frame_end = SQUINT_FRAMES
		for fc in iter_fcurves(act):
			for kp in fc.keyframe_points:
				kp.interpolation = "LINEAR"
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		return act

	def info(self):
		"""Plain data the re-import checks need (eye sample points, normals)."""
		pts = {}
		for s, e in self.eyes.items():
			x = self.ext[s]
			A, B = np.meshgrid(np.linspace(x["bot"], x["top"], 25), np.linspace(x["lo"], x["hi"], 25), indexing="ij")
			D = e.dirs(A.ravel(), B.ravel())
			r = ray_r(self.bvh, e.O, D)
			ok = ~np.isnan(r)
			P = e.O + D[ok] * r[ok, None]
			q = np.sqrt(np.sum(((P - e.c) / e.radii) ** 2, 1))
			pts[s] = P[q < 0.92]
		reach = 1.6 * max(float(e.radii.max()) for e in self.eyes.values()) + 0.02
		return dict(eye_pts=pts, centre=(self.eyes["L"].c + self.eyes["R"].c) / 2, reach=reach,
			min_cover=self.cfg.get("min_cover", 0.45))  # opt-in: a species whose slit must sit lower can ask less


def mark_lid_skip(pb_name, clip):
	"""True when make_action must not key this bone for this clip."""
	return (pb_name in LID_BONES) != (clip == SQUINT)


# ---------------------------------------------------------------------------
# Re-import checks
# ---------------------------------------------------------------------------

def _fcurve_bones(act, iter_fcurves):
	out = set()
	for fc in iter_fcurves(act):
		p = fc.data_path
		if p.startswith('pose.bones["'):
			out.add(p.split('"')[1])
	return out


def check_file(name, arm, actions, want_squint, iter_fcurves, errors):
	"""Bones and actions (every file)."""
	for b in LID_BONES:
		bb = arm.data.bones.get(b)
		if bb is None:
			errors.append(f"{name}: missing lid bone {b}")
		elif bb.parent is None or bb.parent.name != "Head":
			errors.append(f"{name}: {b} is not a child of Head")
	for a in actions:
		base = a.name.split("|")[0]
		bones = _fcurve_bones(a, iter_fcurves)
		if base.startswith(SQUINT):
			if int(round(a.frame_range[1] - a.frame_range[0])) != SQUINT_FRAMES:
				errors.append(f"{name}: Squint spans {tuple(a.frame_range)} (want {SQUINT_FRAMES} frames)")
			extra = bones - set(LID_BONES)
			if extra:
				errors.append(f"{name}: Squint keys non-lid bones {sorted(extra)[:5]}")
			if not set(LID_BONES) <= bones:
				errors.append(f"{name}: Squint does not key all lid bones ({sorted(bones)})")
		else:
			bad = bones & set(LID_BONES)
			if bad:
				errors.append(f"{name}: action {a.name} keys lid bones {sorted(bad)}")
	if want_squint and not any(a.name.split("|")[0].startswith(SQUINT) for a in actions):
		errors.append(f"{name}: missing action Squint")


def _eval(ob):
	dg = bpy.context.evaluated_depsgraph_get()
	ev = ob.evaluated_get(dg)
	me = ev.to_mesh()
	co = np.array([(ev.matrix_world @ v.co)[:] for v in me.vertices])
	ev.to_mesh_clear()
	return co


def check_geometry(name, arm, ob, info, find_action, assign, clips, errors, frames_per_clip=7):
	"""Re-import checks of the lids on one exported file.

	Rest pose and every body clip: the lids are hidden under the skin (nothing covers the
	eyes, no lid vertex outside the body). Squint: every lid vertex outside the body is
	at the eyes (nothing pokes out anywhere else), from frame EMERGE on no lid is under
	the eye surface, the last frame's upper lids cover a good part of the eyes, and the
	hold (frames 30..48) does not move."""
	me = ob.data
	groups = {g.index: g.name for g in ob.vertex_groups}
	lid_of = -np.ones(len(me.vertices), int)
	for v in me.vertices:
		for g in v.groups:
			n = groups[g.group]
			if n in LID_BONES and g.weight > 0.5:
				lid_of[v.index] = LID_BONES.index(n)
	is_lid = lid_of >= 0
	if not is_lid.any():
		errors.append(f"{name}: no lid vertices")
		return {}
	lid_ids = np.nonzero(is_lid)[0]
	tris = [tuple(p.vertices) for p in me.polygons]
	lid_tri = np.array([is_lid[t[0]] for t in tris])
	upper_tri = np.array([lid_of[t[0]] in (0, 1) for t in tris])
	body_tris = [t for t, l in zip(tris, lid_tri) if not l]
	lid_faces = [t for t, l in zip(tris, lid_tri) if l]
	up_faces = [t for t, l, u in zip(tris, lid_tri, upper_tri) if l and u]

	def reset():
		ad = arm.animation_data
		if ad:
			ad.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		bpy.context.view_layer.update()
	reset()
	rest = _eval(ob)
	bvh0 = BVHTree.FromPolygons([Vector(p) for p in rest], body_tris)
	# Bind the eye samples to body triangles (barycentric), so they follow the skin.
	binds = []
	for s, P in info["eye_pts"].items():
		for p in P:
			loc, nrm, idx, _ = bvh0.find_nearest(Vector(p))
			t = body_tris[idx]
			a, b, c = (Vector(rest[i]) for i in t)
			binds.append((t, _bary(Vector(loc), a, b, c)))
	reach = info["reach"]

	def eye_samples(co):
		out = []
		for t, bc in binds:
			a, b, c = (Vector(co[i]) for i in t)
			p = a * bc[0] + b * bc[1] + c * bc[2]
			out.append((p, (b - a).cross(c - a).normalized()))
		return out

	def coverage(co, es):
		bl = BVHTree.FromPolygons([Vector(p) for p in co], lid_faces)
		bu = BVHTree.FromPolygons([Vector(p) for p in co], up_faces)
		hit_all = hit_up = under = 0
		for p, nrm in es:
			o = p + nrm * 0.0015
			if bl.ray_cast(o, nrm, 0.1)[0] is not None:
				hit_all += 1
			if bu.ray_cast(o, nrm, 0.1)[0] is not None:
				hit_up += 1
			if bl.ray_cast(p - nrm * 0.0015, -nrm, 0.03)[0] is not None:
				under += 1  # a lid just under the eye surface (cuts through the eye)
		n = max(len(es), 1)
		return hit_all / n, hit_up / n, under / n

	def lid_vs_body(co, es):
		"""Deepest lid vertex inside the body, highest outside, and the highest outside
		vertex that is away from the eyes (a poke-through)."""
		bv = BVHTree.FromPolygons([Vector(p) for p in co], body_tris)
		E = np.array([p[:] for p, _ in es])
		deep, out, stray = 0.0, -1.0, -1.0
		for i in lid_ids:
			v = Vector(co[i])
			loc, nrm, _, _ = bv.find_nearest(v)
			sd = (v - loc).dot(nrm)
			deep = min(deep, sd)
			out = max(out, sd)
			if sd > 0.002 and np.min(np.linalg.norm(E - co[i], axis=1)) > reach:
				stray = max(stray, sd)
		return deep, out, stray

	res = {}
	es = eye_samples(rest)
	cov_rest = coverage(rest, es)
	deep, out, stray = lid_vs_body(rest, es)
	res.update(rest_cover=cov_rest[0], rest_out=out, deep=deep)
	if cov_rest[0] > 0.05:
		errors.append(f"{name}: rest pose: lids cover {cov_rest[0]:.0%} of the eyes (want a sliver at most)")
	if out > 0.002:
		errors.append(f"{name}: rest pose: a lid shows {out:.3f} outside the skin")
	sq = find_action(SQUINT)
	if sq is None:
		errors.append(f"{name}: no Squint to check")
		return res
	reset()
	assign(arm, sq)
	hold = None
	worst_under = 0.0
	worst_stray = -1.0
	for f in range(0, SQUINT_FRAMES + 1, 2):
		bpy.context.scene.frame_set(f)
		co = _eval(ob)
		es = eye_samples(co)
		d, o, st = lid_vs_body(co, es)
		deep = min(deep, d)
		worst_stray = max(worst_stray, st)
		if f >= EMERGE:
			c3 = coverage(co, es)
			worst_under = max(worst_under, c3[2])
		if f == SQUINT_CLOSE:
			hold = co
		if f == SQUINT_FRAMES:
			res["squint_cover"] = coverage(co, es)
			res["hold_motion"] = float(np.abs(co - hold).max())
	ca, cu, _ = res["squint_cover"]
	res.update(under=worst_under, stray=worst_stray)
	if cu < info.get("min_cover", 0.45):
		errors.append(f"{name}: Squint last frame: upper lids cover only {cu:.0%} of the eyes")
	if ca > 0.97:
		errors.append(f"{name}: Squint last frame: the eyes are fully shut ({ca:.0%})")
	if res["hold_motion"] > 1e-3:
		errors.append(f"{name}: Squint hold (frames 30..48) moves {res['hold_motion']:.4f}")
	if worst_under > 0.02:
		errors.append(f"{name}: Squint: a lid passes under the eye surface ({worst_under:.0%} of the eye)")
	if worst_stray > 0.0:
		errors.append(f"{name}: Squint: a lid pokes out of the head {worst_stray:.3f} away from the eyes")
	# Every body clip: the lids stay hidden (open) with the head.
	wc = -1.0
	for clip, n in clips.items():
		act = find_action(clip)
		if act is None:
			continue
		reset()  # the body clips do not key the lids: start them from the rest pose
		assign(arm, act)
		for f in np.linspace(0, n, frames_per_clip).round().astype(int):
			bpy.context.scene.frame_set(int(f))
			co = _eval(ob)
			d, o, _ = lid_vs_body(co, None or eye_samples(co))
			deep = min(deep, d)
			if o > wc:
				wc, wclip = o, f"{clip} {f}"
	res["clips_out"] = wc
	res["deep"] = deep
	if wc > 0.002:
		errors.append(f"{name}: a lid shows {wc:.3f} outside the skin in {wclip}")
	if deep < -0.1:
		errors.append(f"{name}: a lid vertex is {-deep:.3f} deep in the head")
	reset()
	print(f"{name} lids: rest cover {cov_rest[0]:.0%} (highest lid vertex {out:+.3f} vs skin), Squint end cover {ca:.0%} "
		f"(upper {cu:.0%}), lid under the eye after emerging {worst_under:.0%}, stray lid outside {max(worst_stray, 0):.3f}, "
		f"body clips highest lid vertex {wc:+.3f} vs skin, deepest {-deep:.3f}; hold drift {res['hold_motion']:.5f}")
	return res


def _bary(p, a, b, c):
	v0, v1, v2 = b - a, c - a, p - a
	d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
	d20, d21 = v2.dot(v0), v2.dot(v1)
	den = d00 * d11 - d01 * d01
	if abs(den) < 1e-14:
		return (1.0, 0.0, 0.0)
	v = (d11 * d20 - d01 * d21) / den
	w = (d00 * d21 - d01 * d20) / den
	return (1 - v - w, v, w)


# ---------------------------------------------------------------------------
# Preview: head close-ups, rest pose next to Squint's last frame
# ---------------------------------------------------------------------------

def squint_preview(files, out, setup, camera, render, grid_tiles, find_action_in, head, cam_off,
		tile=(450, 250), lens=55, tmp="/tmp"):
	"""files: [light variant glb, dark variant glb]. head: (x, y, z) to aim at;
	cam_off: camera offset from it (3/4 front). One row per file: rest | Squint end."""
	tiles = []
	for k, path in enumerate(files):
		for mode in ("rest", "squint"):
			setup(tile)
			before = set(bpy.data.actions)
			bpy.ops.import_scene.gltf(filepath=path)
			arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
			acts = [a for a in bpy.data.actions if a not in before]
			ad = arm.animation_data or arm.animation_data_create()
			ad.action = None
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			if mode == "squint":
				act = find_action_in(acts, SQUINT)
				ad.action = act
				if hasattr(ad, "action_slot") and act.slots and ad.action_slot is None:
					ad.action_slot = act.slots[0]
				bpy.context.scene.frame_set(SQUINT_FRAMES)
			else:
				bpy.context.scene.frame_set(0)
			h = Vector(head)
			camera(h + Vector(cam_off), h, lens=lens)
			p = os.path.join(tmp, f"lids_{os.path.basename(path)}_{mode}.png")
			render(p)
			tiles.append(p)
	grid_tiles(tiles, tile[0], tile[1], 2, out)
