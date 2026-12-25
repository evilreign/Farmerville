"""Eyelids and the Squint clip for the equine generators (horse.py, donkey.py).

The chase opens on an extreme close-up of the animal's face while it
squints. The eyes are painted on the single Body mesh, so this module adds
real lids to that same mesh (same material and texture):

* For each eye an UPPER and a LOWER lid: a thin curved shell, a strip of a
  surface of revolution around the eye's long axis (the painted almond's long
  axis, the head frame's HD direction), centred on the eyeball. Each lid
  vertex sits just proud (GAP) of the most outward eye / skin surface it ever
  passes over while the lid swings shut, so no lid ever dips into the eyeball,
  and a short inward fold at the free edge gives the lid a visible thickness
  (the lash line). In the rest pose the lids are swung open and tucked away
  under the brow and the cheek skin, so the eye looks exactly as before.
* Four deform bones under `Head`: `LidL`, `LidR` (upper) and `LidLowL`,
  `LidLowR` (lower), all with their head at the eyeball centre and pointing
  along the eye's long axis. Lid vertices are weighted 100 % to their bone.
  L is the animal's left, -X (the generators' SIDES convention).
* The lids get their own strip at the top of the texture (the body's UVs are
  scaled into the rest of the square). The painter colours lid texels like
  the skin just above / below the eye (each variant's own coat), with a dark
  lash line along the free edge.
* `Squint` (24 fps, 48 frames, one-shot): frames 0-30 ease the lids from open
  into a hard glare (upper lids cover up_cover of the eye height: horse / donkey 50 % and tilt so the inner
  corner, toward the nose, is lower: an angry brow; lower lids rise a
  little), frames 30-48 hold it perfectly still. It keys only the lid bones;
  no other clip keys them.

All geometry here works in the generator's design units, before its K
scale; `info` keeps what the re-import checks need, in studs.
"""

from __future__ import annotations

import math
import os

import bmesh
import numpy as np
from mathutils import Matrix, Vector

LID_BONES = ["LidL", "LidR", "LidLowL", "LidLowR"]
SQUINT_FRAMES = 48
SQUINT_CLOSE = 30  # frames 0..30 close, 30..48 hold
UV_SCALE = 0.925  # the body's UVs shrink into [0, UV_SCALE]^2 ...
UV_STRIP = 0.935  # ... and the lids live in the strip v >= UV_STRIP


def _rot(axis, deg):
	a = np.asarray(axis, float)
	a = a / np.linalg.norm(a)
	th = math.radians(deg)
	K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
	return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)


def _ray_dist(sdf, O, D, far=0.12):
	"""Vectorised bisection: distance from O (inside) along D to the surface."""
	lo = np.zeros(len(O))
	hi = np.full(len(O), far)
	inside0 = sdf(O) < 0
	for _ in range(36):
		m = (lo + hi) / 2
		ins = sdf(O + D * m[:, None]) < 0
		lo = np.where(ins, m, lo)
		hi = np.where(ins, hi, m)
	return np.where(inside0, lo, 0.0)


def sm5(x):
	x = min(max(x, 0.0), 1.0)
	return x * x * x * (x * (x * 6 - 15) + 10)


class Lids:
	"""params (design units / degrees):
	La        half length of a lid along its hinge axis
	hinge     angle of the hinge axis in the side plane, from +Y (forward),
	          negative = nose down. The lids swing about it, so the squint
	          slit runs along it: near level reads best in the front close-up
	up_target, up_tilt   upper lid: free-edge angle (from the outward axis,
	          + toward the brow) at the end of the squint at the lid's middle,
	          and the angry tilt (inner, nose end lower)
	low_target           lower lid: free-edge angle at the end (negative)
	up_span, low_span    angular depth of each shell
	eye_ab, eye_e        the painted almond (half sizes along HD / HF) and how
	          far out (in its metric) a lid has to clear the surface
	gap, fold            clearance over the eye, depth of the free-edge fold
	squint    how far the Squint clip swings the lids, as a share of the
	          full swing the lids are shaped for (1 = up_cover / low_cover;
	          less keeps the pupil showing: a squint, not a shut eye)
	proxy_up, proxy_low  where on the skin above / below the eye a lid takes its colour
	optional (defaults keep the old behaviour): up_pivot_in / low_pivot_in
	          (hinge this much deeper in the head, along -o: a flatter shell that
	          hugs a flat eye better), lash_w_up / lash_w_low (lash band width,
	          see paint_lashes), hug, hug_end, tuck, smooth, hide_up / hide_low,
	          nr_low (shell rows of the lower lid, default 2), dome_up / dome_low
	          (rows toward the base get shorter: an arched outline, default 0),
	          edge_tuck_up / edge_tuck_low (squint: the shell lies just over the
	          skin and only its border dips this far under it, so the outline is
	          smooth; default None = off)
	The rest (open) angle of each lid is searched: the smallest one at which
	the whole lid hides under the skin, so the open eye looks as before.
	"""

	def __init__(self, sdf, eye_centres, painted_centres, HD, HF, params, sides=(("L", -1.0), ("R", 1.0))):
		self.p = dict(params)
		self.sdf = sdf
		self.HD = np.array(HD, float)
		self.HF = np.array(HF, float)
		g = math.radians(self.p["hinge"])
		self.a = np.array([0.0, math.cos(g), math.sin(g)])
		self.u = np.array([0.0, -math.sin(g), math.cos(g)])
		self.lids = []
		for (side, s), c, q in zip(sides, eye_centres, painted_centres):
			o = np.array([s, 0.0, 0.0])
			for kind in ("up", "low"):
				self.lids.append(self._build(side, s, np.array(c, float), np.array(q, float), o, kind))

	def eye_metric(self, P, q, s):
		"""The painter's almond metric around the painted centre q (< 1 = eye)."""
		A, B = self.p["eye_ab"]
		d = P - q
		e = np.sqrt(((d @ self.HD) / A) ** 2 + ((d @ self.HF) / B) ** 2 + (d[:, 0] / 0.05) ** 2)
		return np.where(P[:, 0] * s > 0.06, e, 9.0)

	# --- the squint pose: world rotation about the eye centre, alpha 0..1
	def rotation(self, lid, alpha):
		o, u, a = lid["o"], self.u, self.a
		if lid["kind"] == "up":
			Rc = _rot(np.cross(u, o), alpha * lid["close"])  # u -> o: the lid comes down
			Rt = _rot(np.cross(u, a), alpha * self.p["up_tilt"])  # a -> -u: the inner (nose) end lower
			return Rt @ Rc
		return _rot(np.cross(o, u), alpha * lid["close"])  # o -> u: the lid rises

	def _width(self, lid, j, NR):
		"""Share of the full lid length La that shell row j spans (1 = all of
		it). Optional param dome (default 0, every row full length): the rows
		toward the lid's base get shorter, so the lid's outline is a rounded
		arch instead of a box."""
		dome = self.p.get("dome_" + lid["kind"], 0.0)
		if dome <= 0.0 or NR <= 0:
			return 1.0
		x = j / NR
		return 1.0 - dome * x * x

	def _radii(self, lid, psis, ts):
		"""Per vertex: just clear (gap) of the eye surface it ever passes over."""
		P = self.p
		o, u, a, c = lid["o"], self.u, self.a, lid["pivot"]
		alphas = np.linspace(0.0, 1.0, 25)
		Rs = [self.rotation(lid, al) for al in alphas]
		O, D, key = [], [], []
		for i, t in enumerate(ts):
			for j, ps in enumerate(psis):
				b = a * t * P["La"] * self._width(lid, j, len(psis) - 1)
				d = o * math.cos(math.radians(ps)) + u * math.sin(math.radians(ps))
				for R in Rs:
					O.append(c + R @ b)
					D.append(R @ d)
					key.append((i, j))
		O, D = np.array(O), np.array(D)
		dist = _ray_dist(self.sdf, O, D)
		hit = O + D * dist[:, None]
		inside = self.eye_metric(hit, lid["q"], lid["s"]) < P["eye_e"]
		nA = len(alphas)
		r = np.full((len(ts), len(psis)), np.nan)
		hide = np.full((len(ts), len(psis)), 9.0)
		for n, ((i, j), dv, ok) in enumerate(zip(key, dist, inside)):
			if ok:
				r[i, j] = dv if np.isnan(r[i, j]) else max(r[i, j], dv)
			# vertices off the eye hug the skin in the squint (and, unless hug, stay under it open too)
			if n % nA == nA - 1 or (n % nA == 0 and not P.get("hug")):
				hide[i, j] = min(hide[i, j], dv)
		con = ~np.isnan(r)
		clear = np.where(con, np.nan_to_num(r) + P["gap"], 0.0)  # clearance over the eye on the way
		if P.get("hug_end"):
			# over skin (not the eye) at the end of the squint: lie on the skin
			# there instead of standing off it by the eye's bulge
			for n, ((i, j), dv, ok) in enumerate(zip(key, dist, inside)):
				if n % nA == nA - 1 and not ok and con[i, j]:
					r[i, j] = min(r[i, j], dv + P["gap"] * 0.3)
		# vertices that never pass over the eye tuck just under the skin
		cap = np.nanmax(r) + P["gap"] if con.any() else P["La"]
		r = np.where(con, r + P["gap"], np.clip(hide - P.get("tuck", 0.004), 0.004, cap))
		for _ in range(P.get("smooth", 2)):  # smooth along the lid: over the eye only ever outwards (keeps the clearance), elsewhere inwards
			sm = r.copy()
			sm[1:-1] = 0.25 * r[:-2] + 0.5 * r[1:-1] + 0.25 * r[2:]
			r = np.where(con, np.maximum(r, sm), np.minimum(r, sm))
		edge_tuck = P.get("edge_tuck_" + lid["kind"])
		if edge_tuck is not None:
			# optional (default off): a smooth outline. In the squint every shell
			# vertex that is not over the eye lies just on the skin, and only the
			# lid's outer border (the last row and the two end columns) dips
			# edge_tuck under it, so where the lid meets the skin runs evenly along
			# that one border strip instead of zigzagging between vertices that
			# stand off the skin and vertices tucked under it.
			end = np.full((len(ts), len(psis)), np.nan)  # skin distance at the end of the squint
			over = np.zeros((len(ts), len(psis)), bool)
			for n, ((i, j), dv, ok) in enumerate(zip(key, dist, inside)):
				if n % nA == nA - 1:
					end[i, j] = dv
					over[i, j] = ok
			end = np.where(np.isnan(end), r, end)
			r = np.where(over, r, end + P["gap"])
			tk = np.minimum(edge_tuck, 0.5 * end)  # never past the hinge (close to it, half the depth)
			r[:, -1] = end[:, -1] - tk[:, -1]
			r[0, :] = end[0, :] - tk[0, :]
			r[-1, :] = end[-1, :] - tk[-1, :]
			r = np.maximum(r, clear)  # but never into the eye on the way (a border vertex at an eye corner)
		return r

	def _geometry(self, lid, psis, ts, r):
		P = self.p
		o, u, a, c = lid["o"], self.u, self.a, lid["pivot"]
		NR = len(psis) - 1
		NT = len(ts) - 1
		verts, rows, uvp = [], [], []
		# row -1: the fold under the free edge, rows 0..NR: the shell (0 = free edge)
		for jj in range(-1, NR + 1):
			j = max(jj, 0)
			ps = math.radians(psis[j])
			d = o * math.cos(ps) + u * math.sin(ps)
			for i, t in enumerate(ts):
				rr = r[i, j] - (P["fold"] if jj < 0 else 0.0)
				verts.append(c + a * t * P["La"] * self._width(lid, j, NR) + d * rr)
				rows.append(jj)
				uvp.append((i / NT, (jj + 1) / (NR + 1)))
		return np.array(verts), np.array(rows), np.array(uvp)

	def eye_half_height(self):
		"""Half height of the painted almond across the hinge axis."""
		A, B = self.p["eye_ab"]
		ca = float(self.a @ self.HD)
		sa = math.sqrt(max(0.0, 1 - ca * ca))
		return math.hypot(A * sa, B * ca)

	def _solve(self, lid, target, ts, NR, span, sg):
		"""Search the smallest open (rest) angle that hides the lid under the skin."""
		P = self.p
		best = None
		for rest in np.arange(target + sg * 20.0, target + sg * 140.0, sg * 3.0):
			lid["close"] = (rest - target) * sg
			psis = [rest + sg * span * j / NR for j in range(NR + 1)]
			r = self._radii(lid, psis, ts)
			verts, rows, uvp = self._geometry(lid, psis, ts, r)
			out = self.sdf(verts)
			hide = P.get("hide_" + lid["kind"], P["hide"])
			expo = float(np.maximum(out + hide, 0).sum())  # hidden = this far under the (field) skin
			if best is None or expo < best[0] - 1e-9:
				best = (expo, rest, psis, r, verts, rows, uvp)
			if expo == 0.0:
				break
		return best

	def _build(self, side, s, c, q, o, kind):
		P = self.p
		up = kind == "up"
		NT = P.get("nt", 8)
		NR = P.get("nr_up", 3) if up else P.get("nr_low", 2)
		ts = np.linspace(-1.0, 1.0, NT + 1)
		# the lid swings about a hinge a little above (upper) / below (lower) the
		# eyeball centre, like a real lid under the brow: its free edge then
		# sweeps close over the curve of the eye instead of standing off it
		piv = c + self.u * (P["up_pivot"] if up else -P["low_pivot"])
		# optional: hinge deeper in the head (along -o), for a flatter shell that
		# follows a flat eye / skin profile more closely (default 0: as before)
		piv = piv - o * (P.get("up_pivot_in", 0.0) if up else P.get("low_pivot_in", 0.0))
		lid = dict(side=side, s=s, c=c, q=q, o=o, kind=kind, pivot=piv, bone=("Lid" if up else "LidLow") + side)
		span = P["up_span"] if up else P["low_span"]
		sg = 1.0 if up else -1.0
		# where the free edge has to end, as a height across the eye (from the painted centre)
		H = self.eye_half_height()
		want = H - 2 * H * P["up_cover"] if up else -H + 2 * H * P["low_cover"]
		h0 = float((piv - q) @ self.u)
		target = math.degrees(math.asin(np.clip((want - h0) / 0.032, -0.95, 0.95)))
		mid = NT // 2
		for _ in range(4):
			expo, rest, psis, r, verts, rows, uvp = self._solve(lid, target, ts, NR, span, sg)
			lid["close"] = (rest - target) * sg
			R = self.rotation(lid, 1.0)
			v = R @ (verts[(NT + 1) + mid] - piv) + piv  # the middle of the free edge, squinting
			got = float((v - q) @ self.u)
			err = want - got
			if abs(err) < 0.0008:
				break
			target += math.degrees(err / max(r[mid, 0], 0.01)) * 1.1
		lid["close"] = (rest - target) * sg
		W = NT + 1
		faces = []
		for jj in range(NR + 1):  # quad between row jj-1 and jj
			for i in range(NT):
				faces.append([jj * W + i, jj * W + i + 1, (jj + 1) * W + i + 1, (jj + 1) * W + i])
		lid.update(verts=verts, rows=rows, uvp=uvp, faces=faces, ts=ts, psis=psis, r=r, NR=NR, NT=NT, rest=rest)
		print(f"   lid {lid['bone']:8}: open {rest:+.0f} deg, squint swing {lid['close']:.0f} deg, free edge ends"
			f" {got:+.4f} (want {want:+.4f}, eye half height {H:.4f}), exposed at rest {expo * 1000:.2f}, radius {r.min():.3f}..{r.max():.3f}")
		return lid

	# ------------------------------------------------------------------
	def add_to_mesh(self, ob):
		"""Shrink the body's UVs, append the lids (own UV strip) to the mesh.
		Returns {vertex index: bone name} for the lid vertices."""
		me = ob.data
		bm = bmesh.new()
		bm.from_mesh(me)
		uvl = bm.loops.layers.uv.active
		for f in bm.faces:
			for lp in f.loops:
				lp[uvl].uv = lp[uvl].uv * UV_SCALE
		n0 = len(bm.verts)
		owner = {}
		bm.verts.ensure_lookup_table()
		for k, lid in enumerate(self.lids):
			base = len(bm.verts)
			lid["base"] = base
			vs = [bm.verts.new(Vector(v)) for v in lid["verts"]]
			for vi in range(len(vs)):
				owner[base + vi] = lid["bone"]
			u0, u1 = k / len(self.lids) + 0.008, (k + 1) / len(self.lids) - 0.008
			v0, v1 = UV_STRIP + 0.004, 0.996
			lid["uv_box"] = (u0, u1, v0, v1)
			for q in lid["faces"]:
				f = bm.faces.new([vs[i] for i in q])
				# outward: away from the eye axis on the shell, toward the opening on the fold
				cen = np.mean([lid["verts"][i] for i in q], axis=0)
				rowq = lid["rows"][q].min()
				if rowq < 0:
					ps = math.radians(lid["psis"][0])
					want = -(lid["o"] * -math.sin(ps) + self.u * math.cos(ps)) * (1 if lid["kind"] == "up" else -1)
				else:
					rel = cen - lid["c"]
					want = rel - self.a * (rel @ self.a)
				f.normal_update()
				if np.dot(np.array(f.normal), want) < 0:
					f.normal_flip()
				f.smooth = True
				f.material_index = 0
				for lp in f.loops:
					i = vs.index(lp.vert)
					pu, pv = lid["uvp"][i]
					lp[uvl].uv = (u0 + (u1 - u0) * pu, v0 + (v1 - v0) * pv)
		bm.to_mesh(me)
		bm.free()
		me.update()
		self.n_body = n0
		self.owner = owner
		return owner

	def set_normals(self, ob):
		"""Custom normals: every lid vertex gets the normal of the skin it lies
		on in the squint (carried back to the open pose), so the closed lid
		shades like the face around it instead of like a separate cap; the
		free-edge fold leans toward the opening (the lash edge). Body vertices
		keep their own smooth normals."""
		me = ob.data
		N = np.array([v.normal[:] for v in me.vertices])
		e = 0.002
		for lid in self.lids:
			R = self.rotation(lid, 1.0)
			piv = lid["pivot"]
			V = (lid["verts"] - piv) @ R.T + piv
			g = np.stack([(self.sdf(V + np.eye(3)[k] * e) - self.sdf(V - np.eye(3)[k] * e)) for k in range(3)], -1)
			g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
			n = g @ R  # back into the open pose (R^T applied to each row)
			ps = math.radians(lid["psis"][0])
			tang = -(lid["o"] * -math.sin(ps) + self.u * math.cos(ps)) * (1 if lid["kind"] == "up" else -1)
			fold = lid["rows"] < 0
			n[fold] = n[fold] + tang * 0.8
			n /= np.linalg.norm(n, axis=1, keepdims=True)
			N[lid["base"]:lid["base"] + len(n)] = n
		me.normals_split_custom_set_from_vertices([tuple(v) for v in N])

	def tris(self):
		return sum(2 * len(l["faces"]) for l in self.lids)

	def bone_entries(self, head_name="Head"):
		"""{name: (head, tail, parent)} in design units."""
		out = {}
		for lid in self.lids:
			c = lid["c"]
			out[lid["bone"]] = (tuple(c), tuple(c + self.a * 0.03), head_name)
		return out

	# ------------------------------------------------------------------
	def patch_painter(self, painter, tex):
		"""Lid texels take the colour of the skin just above (upper) / below
		(lower) the eye: point the painter's per-texel position / normal there."""
		S = tex
		M = painter.M
		yy, xx = np.nonzero(M)
		uu = (xx + 0.5) / S
		vv = (yy + 0.5) / S
		sel = np.zeros(len(yy), bool)
		lidk = np.full(len(yy), -1)
		pu = np.zeros(len(yy))
		pv = np.zeros(len(yy))
		for k, lid in enumerate(self.lids):
			u0, u1, v0, v1 = lid["uv_box"]
			m = (vv >= UV_STRIP) & (uu >= u0 - 0.006) & (uu <= u1 + 0.006)
			sel |= m
			lidk[m] = k
			pu[m] = np.clip((uu[m] - u0) / (u1 - u0), 0, 1)
			pv[m] = np.clip((vv[m] - v0) / (v1 - v0), 0, 1)
		idx = np.nonzero(sel)[0]
		P = self.p
		O = np.zeros((len(idx), 3))
		for n, ii in enumerate(idx):
			lid = self.lids[lidk[ii]]
			t = -1 + 2 * pu[ii]
			off = P["proxy_up"] if lid["kind"] == "up" else -P["proxy_low"]
			O[n] = lid["c"] + self.a * t * P["La"] * 0.85 + self.u * off
		Dn = np.array([self.lids[lidk[ii]]["o"] for ii in idx])
		# march outward from inside the head to the skin
		start = O - Dn * 0.05
		dist = _ray_dist(self.sdf, start, Dn, far=0.2)
		Q = start + Dn * dist[:, None]
		e = 0.003
		g = np.stack([(self.sdf(Q + np.eye(3)[k] * e) - self.sdf(Q - np.eye(3)[k] * e)) for k in range(3)], -1)
		g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
		painter.p[idx] = Q
		painter.n[idx] = g
		painter.label = painter.label.astype(object)
		painter.label[idx] = "head"
		painter.label = painter.label.astype(str)
		if np.ndim(painter.hair):
			painter.hair[idx] = 0.0
		ao1 = np.clip(self.sdf(Q + g * 0.035) / 0.035, 0, 1)
		ao2 = np.clip(self.sdf(Q + g * 0.10) / 0.10, 0, 1)
		painter.ao[idx] = 0.55 * ao1 + 0.45 * ao2
		self._tex = dict(yy=yy[idx], xx=xx[idx], k=lidk[idx], pv=pv[idx])

	def paint_lashes(self, img, lash_rgb, tone=None, tone_mix=0.0):
		"""Dark lash / rim line along each lid's free edge (the fold and the
		first part of the shell), a soft shadow in the lid crease.
		tone / tone_mix (optional): blend the lid texels toward this colour
		first (e.g. a coat colour lighter than the eye, so the shut lid reads
		as a lid, not a dark cap). Params lash_w_up / lash_w_low set the width
		of the lash band (share of a shell row; default 0.5 / 0.28)."""
		T = self._tex
		lash = np.array(lash_rgb, float)
		out = img.copy()
		if tone is not None and tone_mix > 0.0:
			sel = (T["yy"], T["xx"])
			out[sel] = out[sel] * (1.0 - tone_mix) + np.array(tone, float)[None] * tone_mix
		for k, lid in enumerate(self.lids):
			m = T["k"] == k
			NR = lid["NR"]
			row = T["pv"][m] * (NR + 1) - 1.0  # -1 fold inner edge, 0 free edge, NR base
			width = self.p.get("lash_w_up", 0.5) if lid["kind"] == "up" else self.p.get("lash_w_low", 0.28)
			w = np.clip(1.0 - (row - 0.0) / width, 0, 1)
			w = np.where(row < 0, 1.0, w * w * (3 - 2 * w))
			strength = 0.92 if lid["kind"] == "up" else 0.75
			col = out[T["yy"][m], T["xx"][m]] * self.p.get("lid_shade", 1.0)
			col = col * (1 - (w * strength)[:, None]) + lash[None] * (w * strength)[:, None]
			# the lid crease: a soft shadow band above the lash line (a furrowed
			# brow when the lid is down), darker toward the base under the skin
			if lid["kind"] == "up":
				cr = 0.10 * np.exp(-((row - 1.05) / 0.4) ** 2) + np.clip((row - 1.5) / 1.5, 0, 1) * 0.12
			else:
				cr = np.clip((row - 1.0) / 1.0, 0, 1) * 0.1
			col = col * (1 - cr[:, None])
			out[T["yy"][m], T["xx"][m]] = col
		return out

	# ------------------------------------------------------------------
	def squint_frames(self, rig, K):
		"""Per frame (0..48) the pose basis of the lid bones only: a rotation
		about the lid's hinge (bone head at the eyeball centre + a location key
		for the hinge offset)."""
		out = []
		for f in range(SQUINT_FRAMES + 1):
			al = (sm5(f / SQUINT_CLOSE) if f < SQUINT_CLOSE else 1.0) * self.p.get("squint", 1.0)
			basis = {}
			for lid in self.lids:
				Rn = self.rotation(lid, al)
				R = Matrix(Rn.tolist()).to_quaternion()
				R0 = rig.rest[lid["bone"]].to_quaternion()
				off = (np.eye(3) - Rn) @ ((lid["pivot"] - lid["c"]) * K)
				loc = R0.inverted() @ Vector(off.tolist())
				basis[lid["bone"]] = (loc, R0.inverted() @ R @ R0)
			out.append(basis)
		return out

	def info(self, K):
		"""What the re-import checks need, in studs."""
		A, B = self.p["eye_ab"]
		return dict(
			eyes=[dict(side=l["side"], c=l["q"] * K, o=l["o"], u=self.HF, a=self.HD, A=A * K, B=B * K)
				for l in self.lids if l["kind"] == "up"],
			gap=self.p["gap"] * K, NR={l["bone"]: l["NR"] for l in self.lids},
			cover_range=self.p.get("cover_range", (0.55, 0.9)))


# ---------------------------------------------------------------------------
# Re-import checks (run on an imported variant file)
# ---------------------------------------------------------------------------

def action_bones(act):
	"""Names of the bones an action animates (layered actions in Blender 5)."""
	names = set()
	curves = []
	if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
		curves = list(act.fcurves)
	else:
		for layer in getattr(act, "layers", []):
			for strip in layer.strips:
				for bag in getattr(strip, "channelbags", []):
					curves += list(bag.fcurves)
	for fc in curves:
		p = fc.data_path
		if p.startswith('pose.bones["'):
			names.add(p.split('"')[1])
	return names


def check_lids(bpy, arm, body, acts, info, clips, eval_coords, fps=24):
	"""Coverage of each eye by the lids (seen from the side, along the eye's
	outward axis), eyeball poke-through, lids sticking out of the head.
	Returns (ok, lines)."""
	from mathutils.bvhtree import BVHTree

	lines = []
	ok = True
	me = body.data
	groups = {g.index: g.name for g in body.vertex_groups}
	nv = len(me.vertices)
	lidbone = [None] * nv
	for v in me.vertices:
		for g in v.groups:
			if groups[g.group] in LID_BONES and g.weight > 0.5:
				lidbone[v.index] = groups[g.group]
	is_lid = np.array([b is not None for b in lidbone])
	# per lid vertex: row from its UV (strip v) -> 0 at the free edge
	uv = me.uv_layers.active.data
	vrow = np.full(nv, np.nan)
	for poly in me.polygons:
		for li, vi in zip(poly.loop_indices, poly.vertices):
			if is_lid[vi]:
				vv = uv[li].uv[1]
				vrow[vi] = vv
	tris_body, tris_lid = [], []
	me.calc_loop_triangles()
	for lt in me.loop_triangles:
		vs = tuple(lt.vertices)
		(tris_lid if all(is_lid[list(vs)]) else tris_body).append(vs)
	Mw = np.array(body.matrix_world)
	# rest-space eye sample points on the body surface
	rest_co = np.array([Mw[:3, :3] @ v.co[:] + Mw[:3, 3] for v in me.vertices])
	bvh0 = BVHTree.FromPolygons([Vector(p) for p in rest_co], tris_body)
	eyes = []
	for e in info["eyes"]:
		pts = []
		for al in np.linspace(-0.92, 0.92, 15):
			for be in np.linspace(-0.92, 0.92, 15):
				if al * al + be * be > 0.85:
					continue
				q = e["c"] + e["a"] * al * e["A"] + e["u"] * be * e["B"]
				hit = bvh0.ray_cast(Vector(q + e["o"] * 1.0), Vector(-e["o"]), 2.0)
				if hit[0] is not None:
					pts.append(np.array(hit[0]))
		eyes.append(dict(e, pts=np.array(pts)))
	pb_head = arm.pose.bones["Head"]
	head_rest = np.array(arm.matrix_world @ arm.data.bones["Head"].matrix_local)

	def frame_eval(act, f):  # noqa: C901
		cos = eval_coords(arm, body, act, [f])[0]
		Hp = np.array(arm.matrix_world @ pb_head.matrix)
		Dm = Hp @ np.linalg.inv(head_rest)
		bvh_b = BVHTree.FromPolygons([Vector(p) for p in cos], tris_body)
		bvh_l = BVHTree.FromPolygons([Vector(p) for p in cos], tris_lid)
		cov, poke = [], 0
		for e in eyes:
			P = e["pts"] @ Dm[:3, :3].T + Dm[:3, 3]
			o = Dm[:3, :3] @ e["o"]
			n_cov = 0
			for p in P:
				h = bvh_l.ray_cast(Vector(p + o * 1e-4), Vector(o), 1.0)
				if h[0] is not None:
					n_cov += 1
				elif os.environ.get("LID_DEBUG") and act.name.startswith("Squint") and f == int(act.frame_range[1]) and e["side"] == "L":
					d = (p - (Dm[:3, :3] @ e["c"] + Dm[:3, 3])) @ np.linalg.inv(Dm[:3, :3]).T
					print("    open al %+.2f be %+.2f" % (d @ e["a"] / e["A"], d @ e["u"] / e["B"]))
				hi = bvh_l.ray_cast(Vector(p - o * 1e-4), Vector(-o), 0.02 * 3)
				if hi[0] is not None and hi[3] < info["gap"] * 4:
					poke += 1
					if os.environ.get("LID_DEBUG") and act.name.startswith("Squint") and f == int(act.frame_range[1]):
						d = (p - (Dm[:3, :3] @ e["c"] + Dm[:3, 3])) @ np.linalg.inv(Dm[:3, :3]).T
						print("    poke", e["side"], "al %.2f be %.2f" % (d @ e["a"] / e["A"], d @ e["u"] / e["B"]),
							"depth %.3f" % hi[3], "covered" if h[0] is not None else "OPEN")
			cov.append(n_cov / max(len(P), 1))
		# lids sticking out: signed distance of each lid vertex to the body
		sd = []
		for vi in np.nonzero(is_lid)[0]:
			loc, nrm, _, dist = bvh_b.find_nearest(Vector(cos[vi]))
			sgn = 1.0 if (Vector(cos[vi]) - loc).dot(nrm) > 0 else -1.0
			sd.append(sgn * dist)
		return cov, poke, max(sd)

	for cname in clips:
		act = acts[cname]
		for pb in arm.pose.bones:  # bones a clip does not key stay at rest
			pb.location = (0, 0, 0)
			pb.rotation_quaternion = (1, 0, 0, 0)
			pb.scale = (1, 1, 1)
		f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
		frames = range(f0, f1 + 1) if cname == "Squint" else range(f0, f1 + 1, 2)
		worst_cov, pokes, out_max = 0.0, 0, -9.0
		last = None
		for f in frames:
			cov, poke, smax = frame_eval(act, f)
			worst_cov = max(worst_cov, max(cov))
			pokes += poke
			out_max = max(out_max, smax)
			last = cov
		msg = f"  lids {cname:9} eye covered max {worst_cov * 100:5.1f}%  eyeball poke-through {pokes}  lid furthest out of the skin {out_max:+.3f}"
		bad = pokes > 0 or out_max > info["gap"] * 2.5 + 0.03
		if cname == "Squint":
			msg += f"  last frame covered L {last[0] * 100:.0f}% R {last[1] * 100:.0f}%"
			lo, hi = info.get("cover_range", (0.55, 0.9))
			if min(last) < lo or max(last) > hi:
				bad = True
				msg += "  SQUINT COVERAGE OFF"
			c0, _, _ = frame_eval(act, f0)
			msg += f"  first frame {max(c0) * 100:.0f}%"
			if max(c0) > 0.08:
				bad = True
		elif worst_cov > 0.08:
			bad = True
			msg += "  LIDS COVER THE EYE AT REST"
		if bad:
			msg += "  BAD"
			ok = False
		lines.append(msg)
	return ok, lines
