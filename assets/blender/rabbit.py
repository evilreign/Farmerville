"""Farmerville rabbit generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/rabbit.py              # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/rabbit.py --preview    # ...and the lineup / motion / action / scale previews
    /tmp/bvenv/bin/python assets/blender/rabbit.py --action     # chase-clip contact sheet only (no export)

Follows assets/blender/ANIMAL_SPEC.md (hopping four-legged body plan). The
first half of this file is a small "hopper kit" (SDF modelling, surface nets,
painting, rig, 3D two-bone leg IK, hop gaits, export, re-import checks,
previews) that `frog.py` imports too; the second half is the rabbit itself.
The kit follows cow.py closely (same SDF / surface-nets / decimate / paint /
skin / export pipeline); the differences are a 3D leg IK with a pole (frog
legs splay sideways), per-leg sole pivots (long hind feet roll onto their
toes), and hop gaits where the body surges forward in the air and the planted
feet move back at exactly the ground speed.

Size (rest pose): about 1.30 studs at the top of the back, ears up to about
2.1 studs, about 1.95 long nose to tail, 0.86 wide (an R15 player is 5.2).

Mesh: soft SDF (rounded haunches, deep chest, round head with full cheeks,
long ears, big hind feet, a cotton-ball tail), surface nets, Taubin smoothing,
decimated to about 2,200 triangles, soles cut flat at z = 0.

Rig: the shared quadruped names with long hind legs (Upper = thigh, Lower =
shin, Hoof = the long hind foot lying on the ground), plus `Jaw` and `Nose`
(nibbling and nose twitch) and a second bone per ear (`EarL2`, `EarR2`).
One tail bone (`Tail1`); Tail2 / Tail3 are left out (a rabbit has a scut).

Clips (24 fps, first frame == last frame, in place, no root motion):
    Idle      72  breathing, nose twitching in bursts, ears swivel, a look-up and a scratch-free ear flick
    Walk      24  one lazy hop: fronts reach, hinds hop up behind them
    Run       13  half-bound: hinds push together, long suspension, fronts land one after the other
    Graze     96  head down, nibbling grass (jaw chews, nose twitches), a pause to look up and chew
    Startle   32  (1.33 s, NOT looped) freeze, ears up, a hind-foot thump, crouch and a twisting
                  leap ("binky", all feet ~0.75 studs up, hind feet kicked out sideways), land, settle
    Flee      12  flat-out bound: long, low, stretched leaps, ears flat back
    Struggle  24  twisting and double hind-leg kicks, head thrashing, ears flailing
    Exhausted 72  body sunk low, fast heavy breathing (big flank heave), ears laid back, head drooping
The hop clips move the feet in place: planted feet move backwards at exactly
the ground speed below (the game moves the model), the body surges forward in
the air and settles back over the planted feet.

Ground speeds (studs per second at normal playback): see GAITS / the run log;
    Walk  1.40 studs/s  (24-frame loop, one 1.40-stud hop)
    Run   6.00 studs/s  (13-frame loop, one 3.25-stud bound)
    Flee 10.00 studs/s  (12-frame loop, one 5.00-stud bound)

Orientation: the rabbit looks along +Y in Blender (= -Z, Roblox forward,
after the Y-up glTF export). The animal's left (bones *L) is at -X.
1 m = 1 stud; origin on the ground between the feet.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIMALS = os.path.join(ROOT, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIMALS, "Clips")
OUT_TEX = os.path.join(ROOT, "textures")
OUT_PREV = os.path.join(ROOT, "previews")
FPS = 24
TAU = 2 * math.pi
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)
LEG_KEYS = ("FL", "FR", "BL", "BR")


# ===========================================================================
# HOPPER KIT (shared with frog.py)
# ===========================================================================

def spline(x, pts, period=None):
	"""Smooth curve through (frame, value) keys (Catmull-Rom tangents, flat at the ends).
	With `period`, the keys repeat every `period` frames (seamless loop)."""
	pts = sorted(pts)
	if period is not None:
		x = x % period
		pts = [(a - period, v) for a, v in pts[-2:]] + pts + [(a + period, v) for a, v in pts[:2]]
	xs = [a for a, _ in pts]
	ys = [v for _, v in pts]
	if x <= xs[0]:
		return ys[0]
	if x >= xs[-1]:
		return ys[-1]
	i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
	x0, x1 = xs[i], xs[i + 1]
	dx = x1 - x0
	u = (x - x0) / dx

	def tan(j):
		if j <= 0 or j >= len(xs) - 1:
			return 0.0
		return (ys[j + 1] - ys[j - 1]) / (xs[j + 1] - xs[j - 1])
	m0, m1 = tan(i) * dx, tan(i + 1) * dx
	u2, u3 = u * u, u * u * u
	return (2 * u3 - 3 * u2 + 1) * ys[i] + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * ys[i + 1] + (u3 - u2) * m1


def loop_keys(t, pts):
	"""Periodic spline over the unit cycle (keys at fractions of the loop)."""
	return spline(t, pts, 1.0)


def pulse(t, c, w):
	"""Smooth periodic bump centred at c with half-width w (loops at 1)."""
	d = (t - c + 0.5) % 1.0 - 0.5
	if abs(d) >= w:
		return 0.0
	return 0.5 * (1 + math.cos(math.pi * d / w))


def ease(s):
	return s * s * (3 - 2 * s)


# --- signed distance primitives (numpy, P is (N, 3)) -----------------------

def _len(a):
	return np.sqrt(np.sum(a * a, axis=-1))


def sd_ellipsoid(P, c, r, rot=None):
	q = P - np.asarray(c)
	if rot is not None:
		q = q @ np.asarray(rot)  # rot columns = local axes in world
	r = np.asarray(r)
	k0 = _len(q / r)
	k1 = _len(q / (r * r))
	return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_sphere(P, c, r):
	return _len(P - np.asarray(c)) - r


def sd_roundbox(P, c, half, rad):
	q = np.abs(P - np.asarray(c)) - (np.asarray(half) - rad)
	return _len(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - rad


def sd_roundcone(P, a, b, r1, r2):
	a = np.asarray(a, float)
	b = np.asarray(b, float)
	ba = b - a
	l2 = float(ba @ ba)
	rr = r1 - r2
	a2 = l2 - rr * rr
	il2 = 1.0 / l2
	pa = P - a
	y = pa @ ba
	z = y - l2
	w = pa * l2 - np.outer(y, ba)
	x2 = np.sum(w * w, axis=-1)
	y2 = y * y * l2
	z2 = z * z * l2
	k = np.sign(rr) * rr * rr * x2
	d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
	d1 = np.sqrt(x2 + z2) * il2 - r2
	d2 = np.sqrt(x2 + y2) * il2 - r1
	return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))


def seg_t(P, a, b):
	a = np.asarray(a, float)
	ba = np.asarray(b, float) - a
	return np.clip(((P - a) @ ba) / float(ba @ ba), 0.0, 1.0)


def smin(a, b, k):
	if k <= 0:
		return np.minimum(a, b)
	h = np.maximum(k - np.abs(a - b), 0.0) / k
	return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
	return -smin(-a, -b, k)


def smoothstep(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def axis_frame(a, b, side):
	"""Local->world rotation: local Y along a->b, local X as close to `side` as possible."""
	y = np.asarray(b, float) - np.asarray(a, float)
	y /= np.linalg.norm(y)
	x = np.asarray(side, float)
	x = x - y * (x @ y)
	x /= np.linalg.norm(x)
	z = np.cross(x, y)
	return np.stack([x, y, z], 1)


class Part:
	def __init__(self, name, sdf, k, bones, region, tau=0.02, op="union"):
		self.name = name
		self.sdf = sdf  # P -> d
		self.k = k  # smooth blend radius with what came before
		self.bones = bones  # P -> {bone: weight array} (None for carved parts)
		self.region = region
		self.tau = tau
		self.op = op  # "union" or "sub" (smooth subtraction)


def chain_w(a, b, bone, parent=None, child=None, top=0.3, bottom=0.25):
	"""Weights along a segment: blends into the parent at the top and the child at the bottom."""
	def f(P):
		t = seg_t(P, a, b)
		w = {bone: np.ones(len(P))}
		if parent:
			wp = 0.5 * np.clip(1 - t / top, 0, 1)
			w[parent] = wp
			w[bone] = w[bone] - wp
		if child:
			wc = 0.5 * np.clip((t - (1 - bottom)) / bottom, 0, 1)
			w[child] = wc
			w[bone] = w[bone] - wc
		return w
	return f


def const_w(**kw):
	def f(P):
		return {b: np.full(len(P), float(v)) for b, v in kw.items()}
	return f


def full_sdf(parts, P):
	d = None
	for p in parts:
		v = p.sdf(P)
		if d is None:
			d = v
		elif p.op == "sub":
			d = smax(d, -v, p.k)
		else:
			d = smin(d, v, p.k)
	return np.maximum(d, -P[:, 2])  # flat soles on the ground plane


def union_parts(parts):
	return [p for p in parts if p.op != "sub"]


# --- surface nets ----------------------------------------------------------

def surface_nets(sp, parts, lo, hi, h):
	xs = np.arange(lo[0], hi[0] + h, h)
	ys = np.arange(lo[1], hi[1] + h, h)
	zs = np.arange(lo[2], hi[2] + h, h)
	nx, ny, nz = len(xs), len(ys), len(zs)
	G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1).reshape(-1, 3)
	F = np.empty(len(G))
	step = 300000
	for i in range(0, len(G), step):
		F[i:i + step] = full_sdf(parts, sp.unwarp(G[i:i + step]))
	F = F.reshape(nx, ny, nz)
	G = G.reshape(nx, ny, nz, 3)
	inside = F < 0
	acc = np.zeros((nx - 1, ny - 1, nz - 1, 3))
	cnt = np.zeros((nx - 1, ny - 1, nz - 1))
	for ax in range(3):
		sl0 = [slice(None)] * 3
		sl1 = [slice(None)] * 3
		sl0[ax] = slice(0, -1)
		sl1[ax] = slice(1, None)
		f0, f1 = F[tuple(sl0)], F[tuple(sl1)]
		cross = inside[tuple(sl0)] != inside[tuple(sl1)]
		t = np.where(cross, f0 / np.where(cross, f0 - f1, 1.0), 0.0)
		pt = G[tuple(sl0)] + (G[tuple(sl1)] - G[tuple(sl0)]) * t[..., None]
		pt = pt * cross[..., None]
		others = [a for a in range(3) if a != ax]
		for d0 in (0, 1):
			for d1 in (0, 1):
				sl = [slice(None)] * 3
				sl[others[0]] = slice(d0, d0 + (F.shape[others[0]] - 1))
				sl[others[1]] = slice(d1, d1 + (F.shape[others[1]] - 1))
				acc += pt[tuple(sl)]
				cnt += cross[tuple(sl)]
	has = cnt > 0
	idx = -np.ones(cnt.shape, dtype=np.int64)
	idx[has] = np.arange(int(has.sum()))
	verts = acc[has] / cnt[has][:, None]
	quads = []
	for ax in range(3):
		o = [a for a in range(3) if a != ax]
		sl0 = [slice(None)] * 3
		sl1 = [slice(None)] * 3
		sl0[ax] = slice(0, -1)
		sl1[ax] = slice(1, None)
		cross = inside[tuple(sl0)] != inside[tuple(sl1)]
		ins0 = inside[tuple(sl0)]
		m = np.zeros_like(cross)
		inner = [slice(None)] * 3
		inner[o[0]] = slice(1, -1)
		inner[o[1]] = slice(1, -1)
		m[tuple(inner)] = cross[tuple(inner)]
		e = np.argwhere(m)
		c = e.copy()

		def cell(d0, d1):
			cc = c.copy()
			cc[:, o[0]] -= d0
			cc[:, o[1]] -= d1
			return idx[cc[:, 0], cc[:, 1], cc[:, 2]]
		q = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], axis=1)
		flip = ins0[e[:, 0], e[:, 1], e[:, 2]]
		v = verts[q]
		nrm = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
		want = np.where(flip, 1.0, -1.0)
		bad = np.sign(nrm[:, ax]) != want
		q[bad] = q[bad][:, ::-1]
		quads.append(q)
	return verts, np.concatenate(quads)


def laplacian_smooth(verts, faces, iters=4, lam=0.5, mu=-0.53):
	"""Taubin smoothing (no shrinking)."""
	n = len(verts)
	e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 3]], faces[:, [3, 0]]])
	e = np.concatenate([e, e[:, ::-1]])
	deg = np.bincount(e[:, 0], minlength=n).astype(float)
	V = verts.copy()
	for _ in range(iters):
		for f in (lam, mu):
			s = np.zeros_like(V)
			np.add.at(s, e[:, 0], V[e[:, 1]])
			avg = s / np.maximum(deg, 1)[:, None]
			V = V + f * (avg - V)
	return V


# --- Blender mesh, UVs, paint ---------------------------------------------

def clear_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)


def build_mesh(sp, parts):
	verts, quads = surface_nets(sp, parts, sp.GRID_LO, sp.GRID_HI, sp.VOXEL)
	verts = laplacian_smooth(verts, quads)
	verts[:, 2] = np.maximum(verts[:, 2], 0.0)
	me = bpy.data.meshes.new("Body")
	me.from_pydata(verts.tolist(), [], quads.tolist())
	me.validate()
	me.update()
	ob = bpy.data.objects.new("Body", me)
	bpy.context.scene.collection.objects.link(ob)
	raw = len(me.polygons) * 2
	mod = ob.modifiers.new("Decimate", "DECIMATE")
	mod.ratio = sp.TARGET_TRIS / raw
	if hasattr(sp, "protect"):
		# Small details (mouth, tongue, eyes) keep more of their triangles.
		w = sp.protect(sp.unwarp(verts))
		vg = ob.vertex_groups.new(name="decimate")
		for i, wi in enumerate(w):
			vg.add([i], float(1.0 - wi), "REPLACE")
		mod.vertex_group = "decimate"
		mod.vertex_group_factor = sp.PROTECT_FACTOR
	mod.use_symmetry = getattr(sp, "DECIMATE_SYMMETRY", True)
	mod.symmetry_axis = "X"
	mod.use_collapse_triangulate = True
	dg = bpy.context.evaluated_depsgraph_get()
	me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
	ob.modifiers.clear()
	ob.data = me2
	bpy.data.meshes.remove(me)
	me2.name = "Body"
	ob.vertex_groups.clear()
	for v in me2.vertices:
		if v.co.z < 0:
			v.co.z = 0.0
	me2.shade_smooth()
	return ob


def unwrap(sp, ob):
	bpy.context.view_layer.objects.active = ob
	ob.select_set(True)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	me = ob.data
	uv = me.uv_layers.active.data
	# UV islands (faces joined across edges whose UVs match), each scaled as a whole so nothing overlaps.
	nf = len(me.polygons)
	parent = list(range(nf))

	def find(a):
		while parent[a] != a:
			parent[a] = parent[parent[a]]
			a = parent[a]
		return a
	edge_faces = {}
	for poly in me.polygons:
		lis = list(poly.loop_indices)
		for j, li in enumerate(lis):
			lj = lis[(j + 1) % len(lis)]
			va, vb = me.loops[li].vertex_index, me.loops[lj].vertex_index
			ua, ub = tuple(round(c, 6) for c in uv[li].uv), tuple(round(c, 6) for c in uv[lj].uv)
			key = (min(va, vb), max(va, vb))
			sig = (ua, ub) if va < vb else (ub, ua)
			edge_faces.setdefault(key, []).append((poly.index, sig))
	for lst in edge_faces.values():
		if len(lst) == 2 and lst[0][1] == lst[1][1]:
			a, b = find(lst[0][0]), find(lst[1][0])
			if a != b:
				parent[a] = b
	isl = {}
	for poly in me.polygons:
		sc = sp.uv_boost(sp.unwarp(np.array(poly.center[:]))) or 1.0
		isl.setdefault(find(poly.index), []).append((poly, sc, poly.area))
	for faces in isl.values():
		wsum = sum(a for _, _, a in faces)
		sc = sum(s_ * a for _, s_, a in faces) / max(wsum, 1e-12)
		if abs(sc - 1.0) < 1e-3:
			continue
		for poly, _, _ in faces:
			for li in poly.loop_indices:
				uv[li].uv = uv[li].uv * sc
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.select_all(action="SELECT")
	bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
	bpy.ops.object.mode_set(mode="OBJECT")


def rasterize(ob, res):
	"""Per texel: rest position, normal and a filled mask (bottom-up rows)."""
	me = ob.data
	me.calc_loop_triangles()
	uvd = me.uv_layers.active.data
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	P = np.zeros((res, res, 3))
	N = np.zeros((res, res, 3))
	M = np.zeros((res, res), bool)
	for tri in me.loop_triangles:
		uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
		vi = list(tri.vertices)
		x0, y0 = np.floor(uv.min(0)).astype(int)
		x1, y1 = np.ceil(uv.max(0)).astype(int)
		x0, y0 = max(x0 - 1, 0), max(y0 - 1, 0)
		x1, y1 = min(x1 + 1, res - 1), min(y1 + 1, res - 1)
		xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
		px = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
		a, b, c = uv
		v0, v1 = b - a, c - a
		den = v0[0] * v1[1] - v1[0] * v0[1]
		if abs(den) < 1e-12:
			continue
		d = px - a
		l1 = (d[:, 0] * v1[1] - v1[0] * d[:, 1]) / den
		l2 = (v0[0] * d[:, 1] - d[:, 0] * v0[1]) / den
		l0 = 1 - l1 - l2
		ok = (l0 > -0.02) & (l1 > -0.02) & (l2 > -0.02)
		if not ok.any():
			continue
		L = np.stack([l0, l1, l2], 1)[ok]
		pi = px[ok].astype(int)
		P[pi[:, 1], pi[:, 0]] = L @ co[vi]
		N[pi[:, 1], pi[:, 0]] = L @ vn[vi]
		M[pi[:, 1], pi[:, 0]] = True
	N /= np.maximum(_len(N), 1e-9)[..., None]
	return P, N, M


def dilate(img, mask, iters=8):
	img = img.copy()
	mask = mask.copy()
	for _ in range(iters):
		acc = np.zeros_like(img)
		cnt = np.zeros(mask.shape)
		for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
			m = np.roll(np.roll(mask, dy, 0), dx, 1)
			acc += np.roll(np.roll(img, dy, 0), dx, 1) * m[..., None]
			cnt += m
		new = (~mask) & (cnt > 0)
		img[new] = acc[new] / cnt[new][:, None]
		mask = mask | new
	img[~mask] = img[mask].mean(0)
	return img


def rgb(*c):
	return np.array(c, float) / 255.0


def mix(a, b, t):
	t = np.asarray(t)[..., None] if np.ndim(t) else t
	return a * (1 - t) + b * t


def soft_ell(P, c, r, edge=0.25):
	q = _len((P - np.asarray(c)) / np.asarray(r))
	return smoothstep(1 + edge, 1 - edge, q)


def surface_point(parts, o, d, maxlen=1.0):
	"""March from o along d until leaving the surface."""
	d = np.asarray(d, float)
	d /= np.linalg.norm(d)
	ts = np.linspace(0, maxlen, 1001)
	P = np.asarray(o, float) + ts[:, None] * d
	f = full_sdf(parts, P)
	i = int(np.argmax(f > 0))
	return P[i]


def make_texture(sp, parts, variant, raster):
	P, N, M = raster
	img = np.zeros((sp.TEX, sp.TEX, 3))
	img[M] = sp.paint(parts, sp.unwarp(P[M]), N[M], variant)
	img = dilate(img, M)
	path = os.path.join(OUT_TEX, f"{sp.SPECIES}_{variant}.png")
	os.makedirs(OUT_TEX, exist_ok=True)
	name = f"{sp.SPECIES}_{variant}"
	im = bpy.data.images.get(name) or bpy.data.images.new(name, sp.TEX, sp.TEX, alpha=False)
	rgba = np.concatenate([img, np.ones((sp.TEX, sp.TEX, 1))], -1).astype(np.float32)
	im.pixels.foreach_set(rgba.ravel())
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()
	return path


def make_material(sp, image_path):
	mat = bpy.data.materials.new(sp.SPECIES)
	nt = mat.node_tree
	bsdf = nt.nodes.get("Principled BSDF")
	tex = nt.nodes.new("ShaderNodeTexImage")
	tex.name = "Tex"
	tex.image = bpy.data.images.load(image_path, check_existing=True)
	nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
	bsdf.inputs["Roughness"].default_value = sp.ROUGHNESS
	if "Specular IOR Level" in bsdf.inputs:
		bsdf.inputs["Specular IOR Level"].default_value = sp.SPECULAR
	mat.use_backface_culling = True
	return mat


def set_variant_image(mat, image_path):
	img = bpy.data.images.load(image_path, check_existing=True)
	img.reload()
	mat.node_tree.nodes["Tex"].image = img


# --- armature and weights -------------------------------------------------

def final_bone_table(sp):
	return {n: (tuple(sp.warp(np.array(h, float))), tuple(sp.warp(np.array(t, float))), p) for n, (h, t, p) in sp.bone_table().items()}


def build_armature(sp):
	B = final_bone_table(sp)
	ad = bpy.data.armatures.new("Armature")
	arm = bpy.data.objects.new("Armature", ad)
	bpy.context.scene.collection.objects.link(arm)
	bpy.context.view_layer.objects.active = arm
	arm.select_set(True)
	bpy.ops.object.mode_set(mode="EDIT")
	for name in sp.BONE_ORDER:
		h, t, par = B[name]
		eb = ad.edit_bones.new(name)
		eb.head = h
		eb.tail = t
		eb.roll = 0.0
		eb.use_deform = True
		if par:
			eb.parent = ad.edit_bones[par]
			eb.use_connect = False
	bpy.ops.object.mode_set(mode="OBJECT")
	for pb in arm.pose.bones:
		pb.rotation_mode = "QUATERNION"
	return arm


def skin(sp, parts, ob, arm):
	me = ob.data
	P = sp.unwarp(np.array([v.co[:] for v in me.vertices]))
	up = union_parts(parts)
	D = np.stack([p.sdf(P) for p in up], 1)
	dmin = D.min(1, keepdims=True)
	taus = np.array([p.tau for p in up])
	M = np.exp(-(D - dmin) / taus)
	M[(D - dmin) > 4 * taus] = 0
	W = {b: np.zeros(len(P)) for b in sp.BONE_ORDER}
	for j, p in enumerate(up):
		m = M[:, j]
		if not m.any():
			continue
		for b, w in p.bones(P).items():
			W[b] += m * w
	if hasattr(sp, "weight_fix"):
		sp.weight_fix(P, W)
	names = list(W)
	A = np.stack([W[b] for b in names], 1)
	A = np.maximum(A, 0)
	A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
	order = np.argsort(-A, 1)
	keep = np.zeros_like(A, bool)
	np.put_along_axis(keep, order[:, :4], True, 1)
	A = np.where(keep & (A > 0.02), A, 0)
	A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
	groups = {b: ob.vertex_groups.new(name=b) for b in names}
	for vi in range(len(P)):
		for bj in np.nonzero(A[vi])[0]:
			groups[names[bj]].add([vi], float(A[vi, bj]), "REPLACE")
	mod = ob.modifiers.new("Armature", "ARMATURE")
	mod.object = arm
	ob.parent = arm
	return A, names


# --- animation: FK + 3D two-bone leg IK -----------------------------------

def Rx(deg):
	return Matrix.Rotation(math.radians(deg), 3, "X")


def Ry(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Y")


def Rz(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Z")


def V(x, y, z):
	return Vector((x, y, z))


class Rig:
	def __init__(self, sp, arm):
		self.sp = sp
		self.arm = arm
		self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
		self.length = {b.name: b.length for b in arm.data.bones}

	def basis_from_axes(self, bone, R=None, t=None):
		"""Rotation R (3x3, armature axes) and translation t (armature axes, studs), relative to the parent."""
		r3 = self.rest[bone].to_3x3()
		inv = r3.inverted()
		M = Matrix.Identity(4)
		if R is not None:
			M = (inv @ R @ r3).to_4x4()
		if t is not None:
			M.translation = inv @ Vector(t)
		return M

	def fk(self, basis):
		P = {}
		for name in self.sp.BONE_ORDER:
			par = self.parent[name]
			B = basis.get(name, Matrix.Identity(4))
			if par is None:
				P[name] = self.rest[name] @ B
			else:
				P[name] = P[par] @ self.rest[par].inverted() @ self.rest[name] @ B
		return P

	def frame0(self, P, name):
		par = self.parent[name]
		return P[par] @ self.rest[par].inverted() @ self.rest[name]


class LegInfo:
	pass


class Animator:
	"""Pose builder: species body curves (FK) + legs solved with 3D two-bone IK.

	Feet are described by their ankle point (head of the *_Hoof bone) and a
	sole that can pivot about its heel or toe on the ground (rotation about X)."""

	def __init__(self, sp, rig):
		self.sp = sp
		self.rig = rig
		self.excess = {}
		B = final_bone_table(sp)
		self.legs = {}
		for key in LEG_KEYS:
			fb, s = key[0], key[1]
			L = LegInfo()
			L.key, L.fb = key, fb
			L.up, L.lo, L.ho = f"Leg{fb}{s}_Upper", f"Leg{fb}{s}_Lower", f"Leg{fb}{s}_Hoof"
			L.parent = B[L.up][2]
			L.S0 = Vector(B[L.up][0])
			L.K0 = Vector(B[L.up][1])
			L.A0 = Vector(B[L.lo][1])
			L.T0 = Vector(B[L.ho][1])
			heel, toe = sp.CONTACT[fb]
			L.heel = L.A0.y + heel
			L.toe = L.A0.y + toe
			L.reach = rig.length[L.up] + rig.length[L.lo]
			u = (L.A0 - L.S0).normalized()
			p = L.K0 - L.S0
			L.pole0 = (p - u * p.dot(u)).normalized()
			L.maxang = math.radians(sp.MAXANG[fb])
			self.legs[key] = L

	# -- body --
	def body_basis(self, clip, t):
		basis = {}
		for name, (R, tr) in self.sp.body(self, clip, t).items():
			if name not in self.rig.rest:
				continue
			basis[name] = self.rig.basis_from_axes(name, R, tr)
		return basis

	# -- legs --
	def stance(self, P, leg, dy, dx=0.0):
		"""Planted foot shifted by dy along Y (rest = 0). Returns (ankle target, sole angle)."""
		S = self.rig.frame0(P, leg.up).translation
		lim = 0.995 * leg.reach
		A = leg.A0 + Vector((dx, dy, 0))
		if (A - S).length <= lim:
			return A, 0.0
		ahead = A.y > S.y
		pv = Vector((0.0, (leg.heel if ahead else leg.toe) + dy, 0.0))
		sign = 1.0 if ahead else -1.0

		def at(th):
			r = A - pv
			c, s_ = math.cos(th), math.sin(th)
			return Vector((A.x, pv.y + r.y * c - r.z * s_, r.y * s_ + r.z * c))
		if (at(sign * leg.maxang) - S).length > lim:
			th = sign * leg.maxang
		else:
			lo_, hi_ = 0.0, leg.maxang
			for _ in range(28):
				mid = 0.5 * (lo_ + hi_)
				if (at(sign * mid) - S).length > lim:
					lo_ = mid
				else:
					hi_ = mid
			th = sign * hi_
		return at(th), th

	def solve_leg(self, basis, P, leg, F, theta, planted, clip):
		rig = self.rig
		up, lo, ho = leg.up, leg.lo, leg.ho
		M0 = rig.frame0(P, up)
		S = M0.translation
		lim = 0.995 * leg.reach
		d = (F - S).length
		shift3 = Vector((0, 0, 0))
		if d > lim:
			shift3 = (F - S).normalized() * min(d - lim, self.sp.SHIFT_MAX)
			if planted:
				ex = d - lim - min(d - lim, self.sp.SHIFT_MAX)
				self.excess[clip] = max(self.excess.get(clip, 0.0), ex)
		S = S + shift3
		L1, L2 = rig.length[up], rig.length[lo]
		dv = F - S
		dl = max(min(dv.length, L1 + L2 - 1e-4), abs(L1 - L2) + 1e-4)
		u = dv.normalized()
		par = leg.parent
		Rp = P[par].to_3x3() @ rig.rest[par].to_3x3().inverted()
		pole = Rp @ leg.pole0
		perp = pole - u * pole.dot(u)
		if perp.length < 1e-6:
			perp = Rp @ Vector((0, 1, 0))
			perp = perp - u * perp.dot(u)
		perp.normalize()
		a = math.acos(max(-1, min(1, (L1 * L1 + dl * dl - L2 * L2) / (2 * L1 * dl))))
		K = S + L1 * (math.cos(a) * u + math.sin(a) * perp)
		r3 = M0.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((K - S).normalized())
		Bu = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		Bu.translation = r3.inverted() @ shift3
		basis[up] = Bu
		P[up] = M0 @ Bu
		M1 = rig.frame0(P, lo)
		r3 = M1.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((F - M1.translation).normalized())
		Bl = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		basis[lo] = Bl
		P[lo] = M1 @ Bl
		M2 = rig.frame0(P, ho)
		r3 = M2.to_3x3()
		# The foot keeps its rest orientation (no roll about its long axis), pitched by theta.
		R_des = Matrix.Rotation(theta, 3, "X") @ rig.rest[ho].to_3x3()
		Bh = (r3.inverted() @ R_des).to_4x4()
		basis[ho] = Bh
		P[ho] = M2 @ Bh

	def pose(self, clip, f):
		sp = self.sp
		n = sp.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in sp.ONESHOT else (f % n) / n
		basis = self.body_basis(clip, t)
		P = self.rig.fk(basis)
		gait = sp.GAITS.get(clip)
		for key in LEG_KEYS:
			leg = self.legs[key]
			if gait is not None:
				F, th, planted = self.gait_target(clip, gait, leg, t, P)
			elif clip in sp.AIR_CLIPS:
				F, th, planted = self.air_target(clip, t * n, leg, P)
			else:
				dx, dy = sp.planted_shift(clip, t, key)
				F, th = self.stance(P, leg, dy, dx)
				planted = True
			self.solve_leg(basis, P, leg, F, th, planted, clip)
		return basis

	def clear_ground(self, leg, F, th):
		"""Raise an airborne foot so neither its ankle nor its toe dips below the rest height."""
		fv = Matrix.Rotation(th, 3, "X") @ (leg.T0 - leg.A0)
		need = max(0.0, leg.T0.z + self.sp.CLEAR - (F.z + fv.z), leg.A0.z * 0.8 + self.sp.CLEAR - F.z)
		if need > 0:
			F = F.copy()
			F.z += need
		return F

	def carried(self, P, leg):
		"""Rest ankle carried rigidly by the posed parent (Chest / Hips)."""
		M = P[leg.parent] @ self.rig.rest[leg.parent].inverted()
		return M @ leg.A0

	def air_target(self, clip, f, leg, P):
		"""Planted until the body carries the foot off the ground, then body-carried plus an offset."""
		dx, dy, dz, th_air = self.sp.air(clip, f, leg.key)
		Fp, thp = self.stance(P, leg, 0.0)
		Fc = self.carried(P, leg) + Vector((dx, dy, dz))
		h = Fc.z - Fp.z
		if h <= 0:
			return Fp, thp, True
		w = ease(min(1.0, h / self.sp.AIR_BLEND))
		F = Vector((Fp.x + (Fc.x - Fp.x) * w, Fp.y + (Fc.y - Fp.y) * w, Fc.z))
		th = thp + (math.radians(th_air) - thp) * w
		return self.clear_ground(leg, F, th), th, w < 0.05

	def leg_gait(self, g, fb):
		duty = g["duty"][fb]
		E = g["v"] * duty * self.cycle_s
		return duty, E, g.get("center", {}).get(fb, 0.0)

	def gait_target(self, clip, g, leg, t, P):
		self.cycle_s = self.sp.CLIPS[clip] / FPS
		duty, E, c = self.leg_gait(g, leg.fb)
		u = (t - g["phase"][leg.key]) % 1.0
		if u < duty:
			s = u / duty
			F, th = self.stance(P, leg, c + E / 2 - E * s)
			return F, th, True
		s = (u - duty) / (1 - duty)
		t_lift = (t - (u - duty)) % 1.0
		t_touch = (t + (1 - u)) % 1.0
		Pl = self.rig.fk(self.body_basis(clip, t_lift))
		Pt = self.rig.fk(self.body_basis(clip, t_touch))
		F1, th1 = self.stance(Pl, leg, c - E / 2)
		F0, th0 = self.stance(Pt, leg, c + E / 2)
		pw = g.get("swing_pow", {}).get(leg.fb, 1.0)
		e = ease(s ** pw)
		# Interpolate in the frame of the leg's parent bone, so the swinging foot rides with the body.
		par, rest_inv = leg.parent, self.rig.rest[leg.parent].inverted()
		Ml = Pl[par] @ rest_inv
		Mt = Pt[par] @ rest_inv
		Mn = P[par] @ rest_inv
		F = Mn @ (Ml.inverted() @ F1).lerp(Mt.inverted() @ F0, e)
		F.z += g["lift"][leg.fb] * math.sin(math.pi * s) ** 0.9
		tr = g.get("trail", {}).get(leg.fb, 0.0)
		F.y -= tr * math.sin(math.pi * s) * (1 - s) * 1.5
		tk = g.get("tuck", {}).get(leg.fb, 0.0)  # pull the foot in toward the body centre line
		F.x -= math.copysign(tk, leg.A0.x) * math.sin(math.pi * s)
		th = th1 + (th0 - th1) * e - math.radians(g["flex"][leg.fb]) * math.sin(math.pi * min(1.0, s * 1.15)) ** 1.2
		# Fade the clearance in/out at lift-off and touch-down so the foot leaves the ground smoothly.
		Fc = self.clear_ground(leg, F, th)
		blend = min(1.0, s / 0.07, (1 - s) / 0.1)
		F.z += (Fc.z - F.z) * ease(max(0.0, blend))
		return F, th, False

	def make_action(self, clip):
		arm = self.rig.arm
		act = bpy.data.actions.new(clip)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		n = self.sp.CLIPS[clip]
		prevq = {}
		for f in range(n + 1):
			basis = self.pose(clip, f)
			for pb in arm.pose.bones:
				B = basis.get(pb.name, Matrix.Identity(4))
				loc, q, _ = B.decompose()
				if pb.name in prevq and prevq[pb.name].dot(q) < 0:
					q = -q
				prevq[pb.name] = q
				pb.rotation_quaternion = q
				pb.location = loc
				pb.scale = (1, 1, 1)
				pb.keyframe_insert("rotation_quaternion", frame=f)
				pb.keyframe_insert("location", frame=f)
		act.use_frame_range = True
		act.frame_start = 0
		act.frame_end = n
		for fc in iter_fcurves(act):
			for kp in fc.keyframe_points:
				kp.interpolation = "LINEAR"
		return act


def iter_fcurves(act):
	if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
		yield from act.fcurves
		return
	for layer in act.layers:
		for strip in layer.strips:
			for cb in strip.channelbags:
				yield from cb.fcurves


def ground_speed(sp, clip):
	return sp.GAITS[clip]["v"]


# --- build / export -------------------------------------------------------

def build_all(sp):
	clear_scene()
	parts = sp.build_parts()
	ob = build_mesh(sp, parts)
	unwrap(sp, ob)
	raster = rasterize(ob, sp.TEX)
	tex_paths = {v: make_texture(sp, parts, v, raster) for v in sp.VARIANTS}
	mat = make_material(sp, tex_paths[sp.VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = build_armature(sp)
	skin(sp, parts, ob, arm)
	rig = Rig(sp, arm)
	anim = Animator(sp, rig)
	return parts, ob, arm, mat, anim, tex_paths


def export(path, arm, ob):
	bpy.ops.object.select_all(action="DESELECT")
	arm.select_set(True)
	ob.select_set(True)
	bpy.context.view_layer.objects.active = arm
	os.makedirs(os.path.dirname(path), exist_ok=True)
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", use_selection=True, export_yup=True,
		export_apply=False, export_skins=True, export_animations=True,
		export_animation_mode="ACTIONS", export_force_sampling=True,
		export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO",
		export_normals=True, export_texcoords=True,
	)
	return path


def remove_actions():
	for a in list(bpy.data.actions):
		bpy.data.actions.remove(a)


def export_all(sp, ob, arm, mat, anim, tex_paths):
	paths = []
	set_variant_image(mat, tex_paths[sp.VARIANTS[0]])
	for clip in sp.CLIPS:
		remove_actions()
		anim.make_action(clip)
		paths.append(export(os.path.join(OUT_CLIPS, f"{sp.SPECIES}_{clip}.glb"), arm, ob))
	remove_actions()
	for clip in sp.CLIPS:
		anim.make_action(clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	for v in sp.VARIANTS:
		set_variant_image(mat, tex_paths[v])
		paths.append(export(os.path.join(OUT_ANIMALS, f"{sp.SPECIES}_{v}.glb"), arm, ob))
	return paths


# --- checks (re-import every file) ----------------------------------------

def find_action(name):
	for a in bpy.data.actions:
		if a.name == name or a.name.startswith(name + "_") or a.name.split("|")[0] == name:
			return a
	return None


def assign(arm, act):
	ad = arm.animation_data or arm.animation_data_create()
	ad.action = act
	if hasattr(ad, "action_slot") and act.slots and ad.action_slot is None:
		ad.action_slot = act.slots[0]


def eval_verts(ob):
	dg = bpy.context.evaluated_depsgraph_get()
	ev = ob.evaluated_get(dg)
	me = ev.to_mesh()
	co = np.array([(ev.matrix_world @ v.co)[:] for v in me.vertices])
	ev.to_mesh_clear()
	return co


def foot_ids(ob, co_rest):
	"""Sole vertices: mostly weighted to a *_Hoof bone and on the ground at rest."""
	ids = {}
	gi = {g.name: g.index for g in ob.vertex_groups}
	for key in LEG_KEYS:
		name = f"Leg{key}_Hoof"
		if name not in gi:
			continue
		idx = gi[name]
		sel = []
		for v in ob.data.vertices:
			for g in v.groups:
				if g.group == idx and g.weight > 0.5 and co_rest[v.index, 2] < 0.02:
					sel.append(v.index)
		ids[key] = np.array(sel, int)
	return ids


def verify(sp, paths):
	rows = []
	errors = []
	for path in paths:
		clear_scene()
		bpy.ops.import_scene.gltf(filepath=path)
		name = os.path.splitext(os.path.basename(path))[0]
		arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
		meshes = [o for o in bpy.context.scene.collection.objects if o.type == "MESH"]
		if len(arms) != 1 or len(meshes) != 1:
			errors.append(f"{name}: expected 1 armature + 1 mesh, got {len(arms)} / {len(meshes)}")
			continue
		arm, ob = arms[0], meshes[0]
		bones = [b.name for b in arm.data.bones]
		for b in sp.REQUIRED_BONES:
			if b not in bones:
				errors.append(f"{name}: missing bone {b}")
		ob.data.calc_loop_triangles()
		tris = len(ob.data.loop_triangles)
		acts = {a.name: (int(a.frame_range[0]), int(a.frame_range[1])) for a in bpy.data.actions}
		is_clip = os.path.basename(os.path.dirname(path)) == "Clips"
		want = [name.split("_", 1)[1]] if is_clip else list(sp.CLIPS)
		for w in want:
			a = find_action(w)
			if not a:
				errors.append(f"{name}: missing action {w}")
			elif int(a.frame_range[1]) != sp.CLIPS[w]:
				errors.append(f"{name}: action {w} ends at {a.frame_range[1]} (want {sp.CLIPS[w]})")
		if is_clip and len(acts) != 1:
			errors.append(f"{name}: expected exactly one action, got {list(acts)}")
		if len(ob.data.materials) != 1:
			errors.append(f"{name}: {len(ob.data.materials)} materials")
		ad = arm.animation_data
		if ad:
			ad.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		bpy.context.view_layer.update()
		co = eval_verts(ob)
		minz = co[:, 2].min()
		size = co.max(0) - co.min(0)
		if abs(minz) > 0.02:
			errors.append(f"{name}: rest min z {minz:.3f}")
		kb = os.path.getsize(path) / 1024
		if kb > 1536:
			errors.append(f"{name}: {kb:.0f} KB > 1.5 MB")
		lo_t, hi_t = sp.TRIS_RANGE
		if not lo_t <= tris <= hi_t:
			errors.append(f"{name}: {tris} triangles (want {lo_t}..{hi_t})")
		(x0, x1), (y0, y1), (z0, z1) = sp.SIZE_RANGE
		if not (x0 <= size[0] <= x1 and y0 <= size[1] <= y1 and z0 <= size[2] <= z1):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside the expected range")
		rows.append((name, tris, len(bones), len(ob.vertex_groups), " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb))
		if name == f"{sp.SPECIES}_{sp.VARIANTS[0]}":
			gait_checks(sp, arm, ob, errors)
	print()
	print(f"{'file':22} {'tris':>5} {'bones':>5} {'vgrp':>4} {'minZ':>6} {'size (x,y,z) Blender':>22} {'KB':>6}  actions")
	for r in rows:
		print(f"{r[0]:22} {r[1]:5d} {r[2]:5d} {r[3]:4d} {r[5]:6.3f} {r[6][0]:6.2f} {r[6][1]:6.2f} {r[6][2]:6.2f}  {r[7]:6.0f}  {r[4]}")
	if errors:
		print("\nERRORS:")
		for e in errors:
			print("  " + e)
		raise SystemExit(1)
	print("\nall checks passed")
	return rows


def gait_checks(sp, arm, ob, errors):
	co_rest = np.array([v.co[:] for v in ob.data.vertices])
	ids = foot_ids(ob, co_rest)
	allids = np.concatenate(list(ids.values()))
	for clip in sp.GAITS:
		assign(arm, find_action(clip))
		n = sp.CLIPS[clip]
		v = sp.GAITS[clip]["v"]
		lows, slide, prev = [], [], None
		for f in range(n + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			c = co[allids]
			lows.append(c[:, 2].min())
			if prev is not None:
				both = (c[:, 2] < 0.004) & (prev[:, 2] < 0.004)
				if both.any():
					slide.append(np.abs((c[both, 1] - prev[both, 1]) + v / FPS).max())
			prev = c
		slide = max(slide) if slide else 0.0
		lo = min(lows)
		print(f"{clip}: lowest foot z {lo:.3f} (highest frame-min {max(lows):.3f}), max planted sole slip {slide:.4f} studs/frame, ground speed {v:.2f} studs/s")
		if lo < -0.05:
			errors.append(f"{clip}: foot below ground ({lo:.3f})")
		if slide > sp.MAX_SLIP:
			errors.append(f"{clip}: planted sole slips {slide:.3f} studs/frame")
	assign(arm, find_action("Idle"))
	bpy.context.scene.frame_set(0)
	stand = eval_verts(ob)
	for clip in sp.CLIPS:
		if clip in sp.GAITS:
			continue
		assign(arm, find_action(clip))
		lows = []
		for f in range(sp.CLIPS[clip] + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			lows.append(co[:, 2].min())
			if clip in sp.ONESHOT and f in (0, sp.CLIPS[clip]):
				dev = np.abs(co[allids] - stand[allids]).max()
				if dev > 0.03:
					errors.append(f"{clip} frame {f}: feet not at the standing pose ({dev:.3f})")
		print(f"{clip}: lowest vertex z {min(lows):.3f}, highest frame-min {max(lows):.3f}")
		if min(lows) < -0.06:
			errors.append(f"{clip}: mesh below ground ({min(lows):.3f})")
		if clip == "Startle" and max(lows) < sp.STARTLE_AIR:
			errors.append(f"Startle: the jump never leaves the ground ({max(lows):.3f})")
	if hasattr(sp, "extra_checks"):
		sp.extra_checks(arm, ob, co_rest, errors)


# --- previews (Cycles CPU, 1 thread, low samples) --------------------------

def setup_render(res, samples=12):
	sc = bpy.context.scene
	sc.render.engine = "CYCLES"
	sc.cycles.device = "CPU"
	sc.cycles.samples = samples
	sc.cycles.use_denoising = True
	sc.cycles.max_bounces = 4
	sc.render.threads_mode = "FIXED"
	sc.render.threads = 1
	sc.render.resolution_x, sc.render.resolution_y = res
	sc.render.resolution_percentage = 100
	sc.view_settings.view_transform = "Standard"
	world = bpy.data.worlds.new("Sky")
	nt = world.node_tree
	bg = nt.nodes["Background"]
	tc = nt.nodes.new("ShaderNodeTexCoord")
	sep = nt.nodes.new("ShaderNodeSeparateXYZ")
	ramp = nt.nodes.new("ShaderNodeValToRGB")
	nt.links.new(tc.outputs["Generated"], sep.inputs[0])
	nt.links.new(sep.outputs["Z"], ramp.inputs[0])
	ramp.color_ramp.elements[0].position = 0.5
	ramp.color_ramp.elements[0].color = (0.5, 0.72, 1.0, 1)
	ramp.color_ramp.elements[1].position = 0.7
	ramp.color_ramp.elements[1].color = (0.12, 0.38, 0.9, 1)
	nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
	bg.inputs["Strength"].default_value = 1.6
	bg2 = nt.nodes.new("ShaderNodeBackground")
	nt.links.new(ramp.outputs["Color"], bg2.inputs["Color"])
	bg2.inputs["Strength"].default_value = 0.9
	lp = nt.nodes.new("ShaderNodeLightPath")
	mixs = nt.nodes.new("ShaderNodeMixShader")
	nt.links.new(lp.outputs["Is Camera Ray"], mixs.inputs["Fac"])
	nt.links.new(bg.outputs["Background"], mixs.inputs[1])
	nt.links.new(bg2.outputs["Background"], mixs.inputs[2])
	nt.links.new(mixs.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])
	sc.world = world
	sun_d = bpy.data.lights.new("Sun", "SUN")
	sun_d.energy = 3.6
	sun_d.angle = math.radians(12)
	sun_d.color = (1.0, 0.96, 0.88)
	sun = bpy.data.objects.new("Sun", sun_d)
	sun.rotation_euler = (math.radians(50), 0, math.radians(35))
	sc.collection.objects.link(sun)
	gme = bpy.data.meshes.new("Ground")
	s = 400
	gme.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
	g = bpy.data.objects.new("Ground", gme)
	sc.collection.objects.link(g)
	gm = bpy.data.materials.new("Ground")
	gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.45, 0.07, 1)
	gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
	gme.materials.append(gm)


def camera(loc, target, lens=50):
	sc = bpy.context.scene
	cd = bpy.data.cameras.new("Cam")
	cd.lens = lens
	cam = bpy.data.objects.new("Cam", cd)
	sc.collection.objects.link(cam)
	cam.location = loc
	cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	return cam


def render(path):
	bpy.context.scene.render.filepath = path
	bpy.ops.render.render(write_still=True)


def variant_copy(ob, arm, tex_path):
	a2 = arm.copy()
	a2.data = arm.data
	a2.animation_data_clear()
	bpy.context.scene.collection.objects.link(a2)
	a2.hide_render = False
	b2 = ob.copy()
	b2.hide_render = False
	b2.data = ob.data.copy()
	b2.parent = a2
	b2.modifiers["Armature"].object = a2
	bpy.context.scene.collection.objects.link(b2)
	m = ob.data.materials[0].copy()
	m.node_tree.nodes["Tex"].image = bpy.data.images.load(tex_path, check_existing=True)
	b2.data.materials[0] = m
	return a2, b2


def apply_basis(arm, basis):
	for pb in arm.pose.bones:
		pb.matrix_basis = basis.get(pb.name, Matrix.Identity(4))


def capsule_player(x, y):
	"""A plain 5.2-stud capsule standing in for a Roblox R15 player (preview only)."""
	me = bpy.data.meshes.new("Player")
	ob = bpy.data.objects.new("Player", me)
	bpy.context.scene.collection.objects.link(ob)
	r, h = 0.85, 5.2
	verts, faces = [], []
	rings, seg = 24, 32
	for i in range(rings + 1):
		a = math.pi * i / rings
		zc = (h - r) if a < math.pi / 2 else r
		for j in range(seg):
			b = 2 * math.pi * j / seg
			verts.append((r * math.sin(a) * math.cos(b), r * math.sin(a) * math.sin(b), zc + r * math.cos(a)))
	for i in range(rings):
		for j in range(seg):
			k = (j + 1) % seg
			faces.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k))
	me.from_pydata(verts, [], faces)
	me.shade_smooth()
	m = bpy.data.materials.new("PlayerMat")
	m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.95, 0.75, 0.2, 1)
	me.materials.append(m)
	ob.location = (x, y, 0)
	return ob


def grid_tiles(tiles, w, h, cols, out_path):
	rows = (len(tiles) + cols - 1) // cols
	sheet = np.ones((rows * h, cols * w, 4), np.float32)
	for i, p in enumerate(tiles):
		im = bpy.data.images.load(p)
		px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
		r, c = divmod(i, cols)
		sheet[(rows - 1 - r) * h:(rows - r) * h, c * w:(c + 1) * w] = px
		bpy.data.images.remove(im)
	for c in range(1, cols):
		sheet[:, c * w - 1:c * w + 1] = 1
	for r in range(1, rows):
		sheet[r * h - 1:r * h + 1, :] = 1
	out = bpy.data.images.new("sheet", cols * w, rows * h, alpha=False)
	out.pixels.foreach_set(sheet.ravel())
	out.filepath_raw = out_path
	out.file_format = "PNG"
	out.save()
	bpy.data.images.remove(out)


def side_cam(sp, z_target=None):
	k = sp.CAM_K
	camera((5.6 * k, 0.0, 0.95 * k), (0, 0.0, (z_target or 0.85) * k), lens=50)


def q34_cam(sp):
	k = sp.CAM_K
	camera((3.6 * k, 4.0 * k, 1.9 * k), (0, 0.0, 0.75 * k), lens=48)


def previews(sp, ob, arm, anim, tex_paths, extra=False):
	os.makedirs(OUT_PREV, exist_ok=True)
	sc = bpy.context.scene
	k = sp.CAM_K
	for o in (ob, arm):
		o.hide_render = True
	setup_render((900, 400), 14)
	copies = []
	xs = [-2.4 * k, -0.8 * k, 0.8 * k, 2.4 * k]
	for i, v in enumerate(sp.VARIANTS):
		a2, b2 = variant_copy(ob, arm, tex_paths[v])
		a2.location = (xs[i], 0, 0)
		a2.rotation_euler = (0, 0, math.radians(-125))
		apply_basis(a2, {})
		copies.append((a2, b2))
	camera((0.2 * k, -9.0 * k, 1.8 * k), (0.2 * k, 0, 0.8 * k), lens=45)
	render(os.path.join(OUT_PREV, f"{sp.SPECIES.lower()}_lineup.png"))
	for a2, b2 in copies:
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	# Motion sheet: Walk, Run and Flee, 5 frames each (side view).
	tiles = []
	a2, b2 = variant_copy(ob, arm, tex_paths[sp.VARIANTS[0]])
	sc.render.resolution_x, sc.render.resolution_y = 180, 130
	side_cam(sp)
	for clip in ("Walk", "Run", "Flee"):
		n = sp.CLIPS[clip]
		for i in range(5):
			f = round(i * n / 5)
			apply_basis(a2, anim.pose(clip, f))
			p = f"/tmp/{sp.SPECIES}_mo_{clip}_{f}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, 180, 130, 5, os.path.join(OUT_PREV, f"{sp.SPECIES.lower()}_motion.png"))
	# Scale shot next to a 5.2-stud capsule (not exported).
	apply_basis(a2, {})
	player = capsule_player(0.0, -1.9)
	sc.render.resolution_x, sc.render.resolution_y = 800, 450
	camera((14.0, -0.6, 2.9), (0.0, -0.6, 2.5), lens=42)
	render(os.path.join(OUT_PREV, f"{sp.SPECIES.lower()}_scale.png"))
	bpy.data.objects.remove(player)
	if extra:
		sc.render.resolution_x, sc.render.resolution_y = 640, 480
		for clip, f in (("Idle", 0), ("Graze", 20), ("Graze", 60)):
			apply_basis(a2, anim.pose(clip, f))
			q34_cam(sp)
			render(f"/tmp/{sp.SPECIES}_x_{clip}_{f}.png")
		apply_basis(a2, {})
		camera((1.0 * k, 2.6 * k, 1.1 * k), (0, 0.3 * k, 0.85 * k), lens=50)
		render(f"/tmp/{sp.SPECIES}_x_face.png")
		camera((-2.0 * k, -3.2 * k, 1.6 * k), (0, -0.1 * k, 0.6 * k), lens=45)
		render(f"/tmp/{sp.SPECIES}_x_rear.png")
		camera((0.01, 0.0, 6.0 * k), (0, 0.0, 0), lens=45)
		render(f"/tmp/{sp.SPECIES}_x_top.png")


def action_sheet(sp, ob, arm, anim, tex_paths, out=None):
	"""Contact sheet of the chase clips: one row per clip, 5 frames each."""
	for o in (ob, arm):
		o.hide_render = True
	setup_render((180, 120), 10)
	a2, b2 = variant_copy(ob, arm, tex_paths[sp.VARIANTS[0]])
	tiles = []
	for clip, frames, view in sp.ACTION_FRAMES:
		if view == "side":
			side_cam(sp, 0.85)
		else:
			q34_cam(sp)
		for f in frames:
			apply_basis(a2, anim.pose(clip, f))
			p = f"/tmp/{sp.SPECIES}_act_{clip}_{f}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, 180, 120, 5, out or os.path.join(OUT_PREV, f"{sp.SPECIES.lower()}_action.png"))
	bpy.data.objects.remove(b2)
	bpy.data.objects.remove(a2)


def diag(sp, ob, arm, anim):
	"""Per clip: lowest vertex per frame and any unreachable planted foot."""
	anim.excess = {}
	for clip in sp.CLIPS:
		lows = []
		for f in range(sp.CLIPS[clip] + 1):
			apply_basis(arm, anim.pose(clip, f))
			bpy.context.view_layer.update()
			lows.append(eval_verts(ob)[:, 2].min())
		print(f"{clip:10s} excess {anim.excess.get(clip, 0.0):.3f}  min z: " + " ".join(f"{v:+.2f}" for v in lows))
	apply_basis(arm, {})


def run(sp):
	args = sys.argv[1:]
	parts, ob, arm, mat, anim, tex_paths = build_all(sp)
	me = ob.data
	me.calc_loop_triangles()
	print(f"Body: {len(me.vertices)} verts, {len(me.loop_triangles)} tris")
	if "--diag" in args:
		diag(sp, ob, arm, anim)
		return
	if "--action" in args:
		diag(sp, ob, arm, anim)
		action_sheet(sp, ob, arm, anim, tex_paths)
		return
	if "--look" in args:
		previews(sp, ob, arm, anim, tex_paths, extra=True)
		return
	anim.excess = {}
	if "--no-export" not in args:
		paths = export_all(sp, ob, arm, mat, anim, tex_paths)
		ex = dict(anim.excess)
		verify(sp, paths)
		print("Unreachable planted-foot excess per clip (studs): " + ", ".join(f"{c} {v:.3f}" for c, v in ex.items()) if ex else "All planted feet reachable.")
	if "--preview" in args or "--extra" in args:
		parts, ob, arm, mat, anim, tex_paths = build_all(sp)
		previews(sp, ob, arm, anim, tex_paths, extra="--extra" in args)
		parts, ob, arm, mat, anim, tex_paths = build_all(sp)
		action_sheet(sp, ob, arm, anim, tex_paths)
	print("Ground speed: " + ", ".join(f"{c} {g['v']:.2f} studs/s" for c, g in sp.GAITS.items()))
	print("Clip lengths: " + ", ".join(f"{c} {sp.CLIPS[c]} frames ({sp.CLIPS[c] / FPS:.2f} s{'' if c in sp.ONESHOT else ', loop'})" for c in sp.CLIPS))


# ===========================================================================
# RABBIT
# ===========================================================================

class Rabbit:
	SPECIES = "Rabbit"
	VARIANTS = ["White", "Brown", "Grey", "Spotted"]
	TEX = 512
	SCALE = 1.0
	VOXEL = 0.0125
	TARGET_TRIS = 2300
	DECIMATE_SYMMETRY = False
	TRIS_RANGE = (1200, 3200)
	SIZE_RANGE = ((0.7, 1.1), (1.7, 2.2), (1.9, 2.3))
	GRID_LO = (-0.6, -1.15, -0.03)
	GRID_HI = (0.6, 1.1, 2.2)
	ROUGHNESS = 0.9
	SPECULAR = 0.15
	CAM_K = 1.0
	SHIFT_MAX = 0.06
	AIR_BLEND = 0.08
	CLEAR = 0.02
	MAX_SLIP = 0.03
	STARTLE_AIR = 0.25
	# Sole contacts relative to the ankle y: (heel, toe).
	CONTACT = {"F": (-0.03, 0.13), "B": (-0.03, 0.6)}
	MAXANG = {"F": 40, "B": 70}
	REQUIRED_BONES = [
		"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
		"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
		"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
		"Tail1",
	]
	BONE_ORDER = [
		"Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Nose", "EarL", "EarL2", "EarR", "EarR2",
		"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
		"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
		"Tail1",
	]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 32, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	ONESHOT = {"Startle"}
	AIR_CLIPS = {"Startle", "Struggle"}
	# Hop gaits. Phases = touch-down time of each foot in the cycle; duty = stance fraction;
	# the stance excursion follows from the speed (E = v * duty * cycle).
	GAITS = {
		"Walk": dict(v=1.4, phase={"BL": 0.0, "BR": 0.02, "FL": 0.52, "FR": 0.56}, duty={"F": 0.46, "B": 0.42},
			center={"F": 0.05, "B": 0.02}, lift={"F": 0.12, "B": 0.16}, flex={"F": 30, "B": 25}, trail={"B": 0.05}),
		"Run": dict(v=6.0, phase={"BL": 0.0, "BR": 0.03, "FL": 0.6, "FR": 0.69}, duty={"F": 0.17, "B": 0.26},
			center={"F": 0.12, "B": 0.1}, lift={"F": 0.2, "B": 0.26}, flex={"F": 70, "B": 50}, trail={"B": 0.15}, swing_pow={"B": 1.3}),
		"Flee": dict(v=10.0, phase={"BL": 0.0, "BR": 0.025, "FL": 0.62, "FR": 0.7}, duty={"F": 0.12, "B": 0.19},
			center={"F": 0.18, "B": 0.14}, lift={"F": 0.22, "B": 0.3}, flex={"F": 90, "B": 60}, trail={"B": 0.25}, swing_pow={"B": 1.5}),
	}
	ACTION_FRAMES = [
		("Startle", (4, 8, 13, 17, 23), "side"),
		("Flee", (0, 2, 5, 7, 9), "side"),
		("Struggle", (3, 7, 10, 15, 19), "34"),
		("Exhausted", (0, 6, 18, 36, 54), "34"),
	]

	# -- space --
	def warp(self, P):
		return np.asarray(P, float) * self.SCALE

	def unwarp(self, Q):
		return np.asarray(Q, float) / self.SCALE

	# -- anatomy --
	FX = 0.14  # front leg x
	BX = 0.23  # hind leg x

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.42, 0.72), (0, -0.1, 0.8), "Root"),
			"Spine": ((0, -0.1, 0.8), (0, 0.16, 0.76), "Hips"),
			"Chest": ((0, 0.16, 0.76), (0, 0.36, 0.76), "Spine"),
			"Neck": ((0, 0.36, 0.76), (0, 0.52, 0.94), "Chest"),
			"Head": ((0, 0.52, 0.94), (0, 0.86, 0.92), "Neck"),
			"Jaw": ((0, 0.64, 0.84), (0, 0.82, 0.82), "Head"),
			"Nose": ((0, 0.84, 0.95), (0, 0.94, 0.95), "Head"),
			"Tail1": ((0, -0.78, 0.66), (0, -0.96, 0.7), "Hips"),
		}
		for s, sx in SIDES.items():
			e0, e1, e2 = self.ear_pts(sx)
			B["Ear" + s] = (e0, e1, "Head")
			B["Ear" + s + "2"] = (e1, e2, "Ear" + s)
			fx, bx = sx * self.FX, sx * self.BX
			B[f"LegF{s}_Upper"] = ((fx, 0.33, 0.6), (fx, 0.2, 0.31), "Chest")
			B[f"LegF{s}_Lower"] = ((fx, 0.2, 0.31), (fx, 0.31, 0.075), f"LegF{s}_Upper")
			B[f"LegF{s}_Hoof"] = ((fx, 0.31, 0.075), (fx, 0.44, 0.03), f"LegF{s}_Lower")
			B[f"LegB{s}_Upper"] = ((bx * 0.95, -0.36, 0.6), (bx * 1.08, -0.06, 0.36), "Hips")
			B[f"LegB{s}_Lower"] = ((bx * 1.08, -0.06, 0.36), (bx, -0.5, 0.085), f"LegB{s}_Upper")
			B[f"LegB{s}_Hoof"] = ((bx, -0.5, 0.085), (bx * 0.95, 0.1, 0.035), f"LegB{s}_Lower")
		return B

	@staticmethod
	def ear_pts(sx):
		return (sx * 0.09, 0.5, 1.18), (sx * 0.14, 0.45, 1.6), (sx * 0.19, 0.39, 2.04)

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = parts.append

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((-0.05 - y) / 0.35, 0, 1)
			wc = np.clip((y - 0.08) / 0.25, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}

		def head_w(P):
			y, z = P[:, 1], P[:, 2]
			jaw = smoothstep(0.88, 0.83, z) * smoothstep(0.66, 0.74, y)
			nose = smoothstep(0.84, 0.9, y) * smoothstep(0.86, 0.92, z) * (1 - jaw)
			neck = 0.6 * smoothstep(0.62, 0.5, y) * smoothstep(1.0, 0.85, z)
			head = np.maximum(1 - jaw - nose - neck, 0)
			return {"Head": head, "Jaw": jaw, "Nose": nose, "Neck": neck}

		# Torso: big round haunches, a deep soft chest, a gently sloping back.
		add(Part("rump", lambda P: sd_ellipsoid(P, (0, -0.36, 0.73), (0.38, 0.5, 0.57)), 0, torso_w, "torso"))
		add(Part("chest", lambda P: sd_ellipsoid(P, (0, 0.14, 0.67), (0.31, 0.42, 0.39)), 0.3, torso_w, "torso"))
		add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.1, 0.5), (0.32, 0.45, 0.3)), 0.2, torso_w, "torso"))
		for s, sx in SIDES.items():
			add(Part("haunch" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.21, 0.4, 0.33)))((sx * 0.2, -0.33, 0.5)), 0.16,
				(lambda s: lambda P: {"Hips": np.full(len(P), 0.7), f"LegB{s}_Upper": np.full(len(P), 0.3)})(s), "torso"))
		# Neck / scruff and a soft dewlap.
		na, nb = (0, 0.26, 0.74), (0, 0.52, 0.92)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.75) / 0.25, 0, 1) * 0.5
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add(Part("neck", lambda P: sd_roundcone(P, na, nb, 0.27, 0.22), 0.16, neck_w, "torso"))
		add(Part("dewlap", lambda P: sd_ellipsoid(P, (0, 0.44, 0.62), (0.2, 0.17, 0.16)), 0.12,
			lambda P: {"Chest": np.full(len(P), 0.6), "Neck": np.full(len(P), 0.4)}, "torso"))
		# Head: round skull, full cheeks, a soft muzzle with a little split lip.
		add(Part("skull", lambda P: sd_ellipsoid(P, (0, 0.61, 1.0), (0.24, 0.29, 0.24)), 0.1, head_w, "head"))
		for s, sx in SIDES.items():
			add(Part("cheek" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.15, 0.18, 0.15)))((sx * 0.11, 0.7, 0.9)), 0.08, head_w, "head"))
		add(Part("muzzle", lambda P: sd_ellipsoid(P, (0, 0.81, 0.93), (0.14, 0.13, 0.11)), 0.08, head_w, "head"))
		add(Part("chin", lambda P: sd_ellipsoid(P, (0, 0.76, 0.84), (0.08, 0.09, 0.055)), 0.06, head_w, "head"))
		add(Part("nosepad", lambda P: sd_ellipsoid(P, (0, 0.9, 0.955), (0.05, 0.04, 0.035)), 0.04, head_w, "head"))
		# Long ears: thin spoons, two bones each.
		for s, sx in SIDES.items():
			e0, e1, e2 = self.ear_pts(sx)
			fr = axis_frame(e0, e2, (1, 0, 0))
			c = tuple((np.array(e0) + np.array(e2)) / 2 + np.array([0, 0, 0.02]))
			L = np.linalg.norm(np.array(e2) - np.array(e0))

			def ear_sdf(P, c=c, fr=fr, L=L):
				q = (P - np.asarray(c)) @ fr
				# Widest a little above the middle, tapering to a round tip and a narrow base.
				tt = np.clip(q[:, 1] / (L / 2), -1, 1)
				wid = 0.118 * (1 - 0.35 * np.clip(-tt, 0, 1) ** 2) * (1 - 0.25 * np.clip(tt, 0, 1) ** 3)
				r = np.stack([wid, np.full(len(P), L / 2 + 0.02), np.full(len(P), 0.042)], 1)
				k0 = _len(q / r)
				k1 = _len(q / (r * r))
				return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)

			def ear_w(P, e0=e0, e1=e1, e2=e2, s=s):
				t = seg_t(P, e0, e2)
				w2 = smoothstep(0.4, 0.6, t)
				wh = smoothstep(0.12, 0.0, t)
				return {"Head": wh, "Ear" + s: np.maximum(1 - w2 - wh, 0), "Ear" + s + "2": w2}
			add(Part("ear" + s, ear_sdf, 0.05, ear_w, "ear", tau=0.012))
		# Cotton tail.
		t0, t1 = B["Tail1"][0], B["Tail1"][1]
		add(Part("tail", lambda P: sd_ellipsoid(P, (0, -0.86, 0.68), (0.14, 0.12, 0.14)), 0.06,
			lambda P: {"Tail1": smoothstep(-0.76, -0.84, P[:, 1]), "Hips": 1 - smoothstep(-0.76, -0.84, P[:, 1])}, "tail"))
		# Legs.
		for s, sx in SIDES.items():
			n = f"LegF{s}_"
			sh, el, wr = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1]

			def fup_w(P, sh=sh, el=el, n=n):
				t = seg_t(P, sh, el)
				wp = np.clip(1 - t / 0.5, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add(Part("fup" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.1, 0.07))(sh, el), 0.12, fup_w, "leg"))
			add(Part("flo" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.068, 0.052))(el, wr), 0.05,
				chain_w(el, wr, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.2), "leg"))
			pc = (sx * self.FX, 0.355, 0.045)
			add(Part("fpaw" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.064, 0.105, 0.052)))(pc), 0.04,
				(lambda n: lambda P: {n + "Hoof": smoothstep(0.1, 0.06, P[:, 2]), n + "Lower": 1 - smoothstep(0.1, 0.06, P[:, 2])})(n), "paw"))
			n = f"LegB{s}_"
			hp, kn, hk, toe = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]

			def bup_w(P, hp=hp, kn=kn, n=n):
				t = seg_t(P, hp, kn)
				wp = np.clip(1 - t / 0.6, 0, 1) * 0.7
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {"Hips": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add(Part("thigh" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.17, 0.11))(hp, kn), 0.1, bup_w, "torso"))
			add(Part("shin" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.1, 0.062))(kn, hk), 0.08,
				chain_w(kn, hk, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.15), "leg"))
			fa = (hk[0], hk[1] + 0.03, 0.06)
			fb_ = (toe[0], toe[1] - 0.04, 0.055)

			def foot_w(P, fa=fa, fb_=fb_, n=n):
				t = seg_t(P, fa, fb_)
				wl = smoothstep(0.12, 0.0, t) * 0.6
				return {n + "Hoof": 1 - wl, n + "Lower": wl}
			add(Part("foot" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.078, 0.062))(fa, fb_), 0.05, foot_w, "foot"))
		return parts

	def uv_boost(self, c):
		if c[1] > 0.5 and c[2] > 0.78 and c[2] < 1.25:
			return 1.8  # face
		if c[2] > 1.2:
			return 1.2  # ears
		return None

	# -- paint --
	def feature_points(self, parts):
		pts = {}
		for s, sx in SIDES.items():
			o = np.array([sx * 0.05, 0.64, 1.02])
			d = np.array([sx * 0.8, 0.42, 0.28])
			pts["eye" + s] = surface_point(parts, o, d, 0.6)
		return pts

	def paint(self, parts, P, N, variant):
		n = len(P)
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		nz = N[:, 2]
		up = union_parts(parts)
		D = np.stack([p.sdf(P) for p in up], 1)
		region = np.array([p.region for p in up])[np.argmin(D, 1)]
		fp = self.feature_points(parts)
		se = lambda c, r, e=0.25: soft_ell(P, c, r, e)
		is_ear = region == "ear"
		is_head = np.isin(region, ["head"]) | ((y > 0.5) & (z > 0.75) & ~is_ear)
		is_leg = np.isin(region, ["leg", "paw", "foot"])
		belly = smoothstep(0.42, 0.22, z) * smoothstep(0.0, -0.6, nz) * (~is_head)
		belly = np.maximum(belly, smoothstep(0.62, 0.4, z) * smoothstep(-0.2, -0.75, nz) * (~is_head))
		# Soft fur: a very gentle low-frequency wash (no noise).
		fluff = 0.5 + 0.5 * np.sin(11 * y + 7 * ax + 5 * z) * np.sin(9 * z - 6 * y)
		if variant == "White":
			base = rgb(248, 242, 230)
			col = np.tile(base, (n, 1))
			col = mix(col, rgb(240, 230, 214), 0.4 * fluff)
			col = mix(col, rgb(252, 250, 246), 0.5 * smoothstep(0.2, 0.9, nz))
			under = rgb(240, 236, 228)
			eye_c = rgb(120, 36, 48)
			nose_c = rgb(236, 160, 170)
			inner_c = rgb(242, 176, 184)
			tail_c = rgb(252, 252, 250)
		elif variant == "Brown":
			base = rgb(156, 112, 76)
			col = np.tile(base, (n, 1))
			col = mix(col, rgb(176, 132, 90), 0.45 * fluff)
			col = mix(col, rgb(120, 84, 58), 0.35 * smoothstep(0.85, 1.25, z) * (~is_head) * (~is_ear))  # darker saddle
			col = mix(col, rgb(196, 156, 110), 0.4 * smoothstep(0.3, 0.9, nz) * is_head)
			under = rgb(236, 220, 196)
			eye_c = rgb(40, 28, 26)
			nose_c = rgb(206, 142, 136)
			inner_c = rgb(228, 168, 156)
			tail_c = rgb(246, 240, 230)
		elif variant == "Grey":
			base = rgb(150, 150, 160)
			col = np.tile(base, (n, 1))
			col = mix(col, rgb(170, 170, 180), 0.45 * fluff)
			col = mix(col, rgb(124, 124, 136), 0.3 * smoothstep(0.9, 1.25, z) * (~is_ear))
			under = rgb(226, 224, 226)
			eye_c = rgb(36, 30, 34)
			nose_c = rgb(200, 150, 156)
			inner_c = rgb(222, 170, 176)
			tail_c = rgb(240, 238, 240)
		else:  # Spotted (English Spot style)
			base = rgb(246, 242, 234)
			col = np.tile(base, (n, 1))
			dark = rgb(92, 64, 50)
			rng = random.Random(11)
			field = np.zeros(n)
			# A soft herringbone of joined spots along the spine, a few round spots on the flanks.
			for i in range(6):
				yy = 0.12 - i * 0.16
				top = 0.73 + 0.57 * math.sqrt(max(0.0, 1 - ((yy + 0.36) / 0.62) ** 2)) if yy < 0.05 else 1.0
				c = np.array([0, yy, top])
				r = 0.12 + 0.02 * rng.random()
				field = np.maximum(field, 1 - _len((P - c) / np.array([r * 0.9, r, r * 0.8])))
			for _ in range(9):
				sx = rng.choice((-1, 1))
				c = np.array([sx * rng.uniform(0.3, 0.45), rng.uniform(-0.72, 0.15), rng.uniform(0.45, 0.95)])
				r = rng.uniform(0.07, 0.11)
				field = np.maximum(field, 1 - _len((P - c) / np.array([r * 1.3, r, r])))
			spots = smoothstep(0.0, 0.12, field) * (~is_head) * (~is_ear) * (~is_leg)
			col = mix(col, dark, spots)
			# Butterfly nose, eye circles and dark ears.
			fly = np.maximum(se((0.06, 0.84, 0.99), (0.065, 0.08, 0.065), 0.2), se((-0.06, 0.84, 0.99), (0.065, 0.08, 0.065), 0.2))
			col = mix(col, dark, fly * is_head)
			for s in SIDES:
				col = mix(col, dark, se(fp["eye" + s], (0.085, 0.1, 0.1), 0.15) * is_head)
			col = mix(col, dark, is_ear * 1.0)
			under = rgb(244, 240, 232)
			eye_c = rgb(40, 28, 26)
			nose_c = rgb(214, 150, 150)
			inner_c = rgb(214, 160, 150)
			tail_c = rgb(248, 244, 238)
		col = mix(col, under, 0.85 * belly)
		# Pale chin and a pale ring round the eyes (agouti look) for the coloured coats.
		if variant in ("Brown", "Grey"):
			col = mix(col, under, 0.7 * se((0, 0.8, 0.84), (0.1, 0.1, 0.06), 0.3))
			for s in SIDES:
				ring = se(fp["eye" + s], (0.085, 0.1, 0.1), 0.15)
				col = mix(col, under * 0.95, 0.6 * ring * is_head)
			# Slightly darker ear backs toward the tips.
			col = mix(col, col * 0.82, 0.5 * is_ear * smoothstep(1.5, 2.0, z) * smoothstep(0.0, -0.5, N[:, 1]))
		# Painterly light wash: lighter on top, a little deeper underneath.
		shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.07 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Inner ears: pink on the forward-facing side, a soft rim of fur round it.
		e0, _, e2 = self.ear_pts(1.0)
		et = np.clip((z - e0[2]) / (e2[2] - e0[2]), 0, 1)
		ecx = np.interp(et, [0, 1], [e0[0], e2[0]])
		ecy = np.interp(et, [0, 1], [e0[1], e2[1]])
		edist = np.abs(ax - ecx) / (0.105 * (1 - 0.3 * (1 - et) ** 2))
		inner = is_ear * smoothstep(0.1, 0.45, N[:, 1]) * smoothstep(0.78, 0.55, edist) * smoothstep(0.03, 0.12, et) * smoothstep(1.0, 0.9, et)
		col = mix(col, inner_c, 0.9 * inner)
		# Nose: a soft pink Y, the split lip and whisker pads.
		col = mix(col, nose_c, se((0, 0.925, 0.965), (0.045, 0.04, 0.03), 0.3) * is_head)
		lip = se((0, 0.9, 0.9), (0.012, 0.05, 0.045), 0.5) * is_head
		col = mix(col, nose_c * 0.75, 0.7 * lip)
		mouth = se((0, 0.86, 0.865), (0.07, 0.04, 0.012), 0.5) * is_head
		col = mix(col, col * 0.7, 0.5 * mouth)
		for sx in (-1, 1):
			pad = se((sx * 0.06, 0.86, 0.9), (0.06, 0.05, 0.05), 0.4) * is_head
			col = mix(col, col * 1.04 + 0.02, 0.4 * pad)
		# Eyes: big round dark eyes with a highlight and a soft lid line.
		for s in SIDES:
			c = fp["eye" + s]
			e = se(c, (0.07, 0.064, 0.064), 0.12)
			col = mix(col, eye_c, e)
			deep = se(c, (0.07, 0.04, 0.04), 0.4)
			col = mix(col, eye_c * 0.55, 0.6 * deep * e)
			hl = se(c + np.array([0, 0.022, 0.026]), (0.04, 0.018, 0.018), 0.3)
			col = mix(col, rgb(252, 250, 246), hl * e)
			lid = se(c, (0.08, 0.075, 0.075), 0.08) * (1 - e)
			col = mix(col, col * 0.78, 0.45 * lid * smoothstep(c[2] + 0.02, c[2] + 0.06, z))
		# Cotton tail: bright white fluff (brown variant keeps a brown top).
		tail = region == "tail"
		tc = tail_c * (0.95 + 0.06 * smoothstep(-0.5, 0.8, nz))[:, None]
		if variant == "Brown":
			tc = mix(tc, rgb(150, 108, 74), smoothstep(0.2, 0.8, nz) * smoothstep(-0.9, -0.8, y))
		col = np.where(tail[:, None], tc, col)
		# Paws: slightly paler soles and toes.
		sole = np.isin(region, ["paw", "foot"]) * smoothstep(0.035, 0.0, z)
		col = mix(col, col * 0.85 + rgb(30, 24, 20) * 0.15, 0.5 * sole)
		return np.clip(col, 0, 1)

	# -- motion --
	def planted_shift(self, clip, t, key):
		if clip == "Exhausted" and key[0] == "F":
			return 0.0, 0.04  # fronts creep forward a little as the body sinks
		return 0.0, 0.0

	def air(self, clip, f, key):
		"""(dx, dy, dz, sole angle) offsets for a body-carried foot in Startle / Struggle."""
		fb = key[0]
		sx = SIDES[key[1]]
		if clip == "Startle":
			k = lambda pts: spline(f, pts)
			if fb == "B":
				# The thump (f 4..8) is a lift and slam of both hind feet; then the binky kick.
				thump = k([(0, 0), (3, 0), (5, 0.12), (6.5, 0.0), (32, 0)])
				air = k([(0, 0), (12, 0), (14, 1), (18, 1), (21, 0), (32, 0)])
				kick = k([(0, 0), (13, 0), (15.5, 1), (17.5, 0.7), (20, 0), (32, 0)])
				dx = sx * 0.22 * kick
				dy = -0.25 * air + 0.0 * thump
				dz = thump + 0.08 * air + 0.08 * kick
				th = -40 * air - 30 * kick + 15 * thump
			else:
				air = k([(0, 0), (12, 0), (14, 1), (18, 1), (20, 0), (32, 0)])
				dx = 0.0
				dy = 0.06 * air
				dz = 0.12 * air
				th = -55 * air
			return dx, dy, dz, th
		# Struggle: both hinds lash out behind (slightly apart), fronts paddle.
		n = self.CLIPS["Struggle"]
		lag = 0.8 if key in ("BR", "FR") else 0.0
		g = f - lag
		kk = lambda pts: spline(g, pts, n)
		if fb == "B":
			dy = kk([(0, 0), (2, 0.12), (4, -0.55), (6, -0.35), (8, 0), (12, 0), (14, 0.1), (16, -0.5), (18, -0.3), (20, 0)])
			dz = kk([(0, 0), (2, 0.1), (4, 0.24), (6, 0.18), (8, 0), (12, 0), (14, 0.08), (16, 0.22), (18, 0.15), (20, 0)])
			th = kk([(0, 0), (2, -30), (4, -80), (6, -50), (8, 0), (12, 0), (14, -20), (16, -75), (18, -45), (20, 0)])
			dx = sx * kk([(0, 0), (4, 0.06), (8, 0), (16, 0.1), (20, 0)])
		else:
			dy = kk([(0, 0), (6, 0.0), (8, 0.12), (10, 0.05), (12, 0), (18, 0), (20, 0.1), (22, 0.0)])
			dz = kk([(0, 0), (6, 0.0), (8, 0.12), (10, 0.08), (12, 0), (18, 0), (20, 0.1), (22, 0.0)])
			th = kk([(0, 0), (6, 0), (8, -50), (10, -30), (12, 0), (18, 0), (20, -45), (22, 0)])
			dx = 0.0
		return dx, dy, dz, th

	def body(self, an, clip, t):
		b = {}
		if clip == "Idle":
			br = math.sin(TAU * t * 9)  # quick rabbit breaths
			b["Spine"] = (Rx(0.8 * br), V(0, 0, 0.003 * br))
			b["Chest"] = (Rx(0.6 * br), V(0, 0, 0.004 * br))
			alert = pulse(t, 0.55, 0.16)
			look = math.sin(TAU * t)
			b["Hips"] = (Rx(-1 + 3 * alert), V(0, 0, 0.012 * alert))
			b["Neck"] = (Rz(9 * look) @ Rx(14 * alert + 2 * math.sin(TAU * t * 2)), None)
			b["Head"] = (Rz(6 * look) @ Ry(-4 * math.sin(TAU * t + 0.6)) @ Rx(-6 * alert + 2 * math.sin(TAU * t * 3)), None)
			tw = self.twitch(t, (0.05, 0.35, 0.7, 0.85), 18)
			b["Nose"] = (Rx(6 * tw), V(0, 0.004 * tw, 0.008 * tw))
			b["Jaw"] = (Rx(-2 * max(0.0, math.sin(TAU * t * 12)) * pulse(t, 0.2, 0.1)), None)
			sw = lambda c, w: pulse(t, c, w)
			b["EarL"] = (Rz(-25 * sw(0.25, 0.1) + 6 * look) @ Rx(6 * sw(0.6, 0.12) - 4 * alert) @ Ry(-4), None)
			b["EarR"] = (Rz(30 * sw(0.78, 0.08) + 6 * look) @ Rx(8 * sw(0.45, 0.1) - 4 * alert) @ Ry(4), None)
			b["EarL2"] = (Rx(5 * math.sin(TAU * t * 2 + 0.5) + 8 * sw(0.27, 0.1)), None)
			b["EarR2"] = (Rx(5 * math.sin(TAU * t * 2 + 1.5) + 10 * sw(0.8, 0.08)), None)
			b["Tail1"] = (Rx(-10 * sw(0.4, 0.06)) @ Ry(8 * sw(0.9, 0.05)), None)
		elif clip == "Graze":
			self.body_graze(b, t)
		elif clip in self.GAITS:
			self.body_hop(b, clip, t)
		elif clip == "Startle":
			self.body_startle(b, t * self.CLIPS[clip])
		elif clip == "Struggle":
			self.body_struggle(b, t * self.CLIPS[clip])
		elif clip == "Exhausted":
			self.body_exhausted(b, t)
		return b

	@staticmethod
	def twitch(t, centres, rate):
		"""Bursts of fast nose twitching."""
		env = sum(pulse(t, c, 0.06) for c in centres)
		return env * (0.5 + 0.5 * math.sin(TAU * t * rate * 3))

	def body_graze(self, b, t):
		n = self.CLIPS["Graze"]
		f = t * n
		k = lambda pts: spline(f, pts, n)
		# Head down nibbling, a pause at f 50..70 to look up and chew, then back down.
		up = k([(0, 0), (44, 0), (52, 1), (64, 1), (72, 0), (90, 0)])
		chew = math.sin(TAU * t * 28)
		b["Hips"] = (Rx(-3 + 3 * up), V(0, 0, -0.03 + 0.03 * up))
		b["Spine"] = (Rx(-4 + 4 * up), None)
		b["Chest"] = (Rx(-8 + 7 * up), V(0, 0.02 * (1 - up), -0.07 * (1 - up)))
		side = math.sin(TAU * t * 2)
		b["Neck"] = (Rz(8 * side * (1 - up) + 4 * up * math.sin(TAU * t * 3)) @ Rx(-40 * (1 - up) + 8 * up + 2.5 * math.sin(TAU * t * 8)), None)
		b["Head"] = (Rz(5 * math.sin(TAU * t * 2 + 0.8)) @ Rx(-28 * (1 - up) - 4 * up + 2.5 * math.sin(TAU * t * 8 + 0.6)), None)
		b["Jaw"] = (Rz(4 * math.sin(TAU * t * 28 + 1.2)) @ Rx(-3 - 4 * chew), None)
		tw = self.twitch(t, (0.08, 0.3, 0.6, 0.82), 20) + 0.4 * (0.5 + 0.5 * math.sin(TAU * t * 56))
		b["Nose"] = (Rx(6 * tw), V(0, 0.004 * tw, 0.008 * tw))
		eL = pulse(t, 0.3, 0.06)
		eR = pulse(t, 0.62, 0.06)
		b["EarL"] = (Rz(-20 * eL - 10 * up) @ Rx(48 * (1 - up)) @ Ry(-10), None)
		b["EarR"] = (Rz(24 * eR + 10 * up) @ Rx(45 * (1 - up)) @ Ry(10), None)
		b["EarL2"] = (Rx(6 + 4 * math.sin(TAU * t * 3)), None)
		b["EarR2"] = (Rx(6 + 4 * math.sin(TAU * t * 3 + 1)), None)
		b["Tail1"] = (Rx(-8 * pulse(t, 0.15, 0.04)), None)

	def body_hop(self, b, clip, t):
		"""Bounding hop. Keys are fractions of the cycle; hinds touch down at t = 0."""
		g = self.GAITS[clip]
		K = lambda pts: loop_keys(t, pts)
		big = {"Walk": 0.0, "Run": 0.7, "Flee": 1.0}[clip]
		lerp = lambda a, c: a + (c - a) * big
		tf = g["phase"]["FL"]
		dB = g["duty"]["B"]
		# Height: low while gathered on the hinds, high in the suspension after the push, dip at the front landing.
		hz = {"Walk": 0.11, "Run": 0.3, "Flee": 0.36}[clip]
		air = tf - dB
		rise = K([(0.0, -0.04 - 0.03 * big), (dB * 0.6, -0.04 + 0.03 * big), (dB, 0.02 + 0.06 * big), (dB + air * 0.3, hz * 0.85), (dB + air * 0.55, hz), (tf, hz * 0.3), (tf + 0.1, 0.0), (0.93, -0.02)])
		# Pitch: nose up during the push, level in the air, nose down over the fronts, rump high as the hinds swing.
		pa = {"Walk": 6, "Run": 12, "Flee": 15}[clip]
		pitch = K([(0.0, -pa * 0.3), (dB * 0.7, pa * 0.6), (dB + 0.08, pa * 0.45), ((dB + tf) / 2, 0), (tf + 0.02, -pa), (tf + 0.12, -pa * 1.1), (0.92, -pa * 0.6)])
		# Surge: the body runs ahead over the fronts in the air, falls back over the planted hinds.
		sa = lerp(0.1, 0.32)
		surge = K([(0.0, -sa * 0.1), (dB, -sa * 0.5), ((dB + tf) / 2, sa * 0.35), (tf + 0.04, sa * 0.6), (0.85, sa * 0.2)])
		b["Hips"] = (Rx(pitch), V(0, surge, rise))
		# Spine: curled (gathered) when the hinds land under the body, stretched in the air.
		flex = lerp(6, 14)
		curl = K([(0.0, flex * 0.6), (dB, -flex * 0.6), ((dB + tf) / 2, -flex), (tf + 0.05, -flex * 0.2), (0.85, flex)])
		b["Spine"] = (Rx(-curl * 0.5), None)
		stretch = K([(0.0, -0.02), (dB, 0.03), ((dB + tf) / 2, 0.06 * (0.5 + big)), (tf + 0.05, 0.02), (0.85, -0.04)])
		b["Chest"] = (Rx(-curl * 0.4), V(0, stretch, 0))
		# Head stays level-ish (counter-pitch), slight nod on the landing.
		nod = K([(0.0, 2), (dB, -2), (tf, 4), (tf + 0.1, -3), (0.9, 1)])
		low = lerp(0, -18)
		b["Neck"] = (Rx(low + nod - 0.5 * pitch), None)
		b["Head"] = (Rx(0.6 * -low - 0.4 * pitch + nod * 0.5), None)
		# Ears: half back in the walk, pinned flat along the back when fleeing; they flap with the bounce.
		eb = lerp(18, 72)
		flap = K([(0.0, 6), (dB, -4), (tf, 8), (tf + 0.12, -6)]) * (1 - 0.6 * big)
		b["EarL"] = (Rz(-6 * (1 - big)) @ Rx(eb + flap) @ Ry(-6 + 4 * big), None)
		b["EarR"] = (Rz(6 * (1 - big)) @ Rx(eb + flap * 0.9) @ Ry(6 - 4 * big), None)
		b["EarL2"] = (Rx(8 + 0.8 * flap + 10 * big), None)
		b["EarR2"] = (Rx(8 + 0.8 * flap + 10 * big), None)
		b["Tail1"] = (Rx(-20 * big - 6 * math.sin(TAU * t)), None)
		b["Jaw"] = (Rx(-3 * big), None)
		tw = 0.5 + 0.5 * math.sin(TAU * t * 4)
		b["Nose"] = (Rx(4 * tw), V(0, 0.003 * tw, 0.006 * tw))

	def body_startle(self, b, f):
		k = lambda pts: spline(f, pts)
		# Freeze (ears snap up), thump, crouch, a twisting leap, land, settle.
		rise = k([(0, 0), (3, 0.01), (5, 0.02), (7, -0.04), (10, -0.08), (12, -0.06), (14, 0.45), (16, 0.76), (18, 0.72), (20, 0.28),
			(21.5, -0.02), (23, -0.08), (26, 0.02), (29, -0.01), (32, 0)])
		pitch = k([(0, 0), (3, 4), (6, -2), (10, -5), (13, 10), (16, 6), (19, -6), (22, -8), (25, 2), (28, -1), (32, 0)])
		twist = k([(0, 0), (13, 0), (15, 18), (17, 30), (19, 10), (21, -4), (24, 2), (32, 0)])  # binky twist
		yaw = k([(0, 0), (13, 0), (15, -10), (17, -18), (19, -6), (22, 2), (32, 0)])
		b["Hips"] = (Rz(yaw) @ Ry(twist) @ Rx(pitch), V(0, k([(0, 0), (12, -0.04), (16, 0.08), (21, 0.04), (32, 0)]), rise))
		arch = k([(0, 0), (4, 3), (10, 6), (14, -6), (17, -8), (21, 4), (25, -1), (32, 0)])
		b["Spine"] = (Ry(-0.5 * twist) @ Rx(arch), None)
		b["Chest"] = (Ry(-0.4 * twist) @ Rx(arch * 0.7), None)
		neck = k([(0, 0), (2, 16), (6, 14), (10, 4), (14, 10), (17, 6), (21, -10), (24, 6), (28, -1), (32, 0)])
		shake = k([(0, 0), (22, 0), (24, 12), (26, -9), (28, 4), (30, -1), (32, 0)])
		b["Neck"] = (Rz(0.4 * shake - 0.5 * yaw) @ Rx(neck), None)
		b["Head"] = (Rz(shake) @ Ry(-0.3 * twist) @ Rx(k([(0, 0), (2, -8), (8, -6), (14, -4), (17, 6), (21, 8), (24, -4), (32, 0)])), None)
		# Ears snap bolt upright and forward, flap out in the leap, flop on the landing.
		up = k([(0, 0), (2, 1), (11, 1), (14, 0.3), (17, -0.6), (20, -1.0), (23, 0.3), (27, -0.1), (32, 0)])
		b["EarL"] = (Rz(-12 * max(up, 0) + 20 * min(up, 0)) @ Rx(-12 * up + 30 * max(-up, 0)) @ Ry(-4 * up + 25 * max(-up, 0)), None)
		b["EarR"] = (Rz(12 * max(up, 0) - 20 * min(up, 0)) @ Rx(-12 * up + 30 * max(-up, 0)) @ Ry(4 * up - 25 * max(-up, 0)), None)
		b["EarL2"] = (Rx(k([(0, 0), (16, 0), (19, 30), (22, -10), (25, 8), (32, 0)])), None)
		b["EarR2"] = (Rx(k([(0, 0), (16, 0), (19, 34), (22, -12), (25, 8), (32, 0)])), None)
		b["Tail1"] = (Rx(k([(0, 0), (3, -25), (8, -30), (16, -45), (22, -10), (32, 0)])), None)
		tw = k([(0, 0), (1, 1), (10, 1), (12, 0), (32, 0)]) * (0.5 + 0.5 * math.sin(f * 2.6))
		b["Nose"] = (Rx(6 * tw), V(0, 0.004 * tw, 0.008 * tw))
		b["Jaw"] = (Rx(k([(0, 0), (15, 0), (17, -6), (20, 0), (32, 0)])), None)

	def body_struggle(self, b, f):
		n = self.CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		# Two kicking lunges per loop, the body twisting the other way each time.
		pitch = k([(0, 0), (2, 4), (4, -12), (6, -8), (9, 3), (12, 0), (14, 4), (16, -12), (18, -8), (21, 3)])
		rise = k([(0, 0), (2, 0.02), (4, 0.12), (6, 0.08), (9, -0.02), (12, 0), (14, 0.02), (16, 0.12), (18, 0.08), (21, -0.02)])
		roll = k([(0, 0), (4, 12), (8, 4), (12, 0), (16, -12), (20, -4)])
		yaw = k([(0, 0), (4, 10), (8, 3), (12, 0), (16, -10), (20, -3)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), V(0, 0, rise))
		arch = k([(0, 0), (3, -4), (5, 6), (9, -2), (12, 0), (15, -4), (17, 6), (21, -2)])
		b["Spine"] = (Rz(-0.5 * yaw) @ Rx(arch), None)
		b["Chest"] = (Rz(-0.5 * yaw) @ Rx(arch * 0.6), None)
		side = k([(0, 0), (3, -24), (7, -10), (11, 22), (15, 26), (19, 4), (22, -16)])
		nod = k([(0, 0), (4, 14), (8, -12), (12, 6), (16, 14), (20, -10)])
		b["Neck"] = (Rz(side) @ Rx(nod), None)
		b["Head"] = (Rz(0.7 * side) @ Ry(-0.5 * side) @ Rx(k([(0, 0), (4, -8), (9, 10), (14, -8), (19, 10)])), None)
		b["Jaw"] = (Rx(k([(0, -1), (4, -8), (8, -2), (16, -8), (20, -2)])), None)
		flap = k([(0, 0), (3, 30), (7, -20), (11, 25), (15, -30), (19, 20)])
		b["EarL"] = (Rz(-10 + 0.5 * flap) @ Rx(35 + flap) @ Ry(-flap * 0.4), None)
		b["EarR"] = (Rz(10 + 0.5 * flap) @ Rx(35 - flap) @ Ry(flap * 0.4), None)
		b["EarL2"] = (Rx(k([(0, 10), (4, 35), (8, -10), (13, 30), (18, -12)])), None)
		b["EarR2"] = (Rx(k([(0, 10), (5, -10), (10, 32), (15, -12), (20, 30)])), None)
		b["Tail1"] = (Rx(-25 + 15 * math.sin(TAU * f / n * 4)), None)
		tw = 0.5 + 0.5 * math.sin(TAU * f / n * 8)
		b["Nose"] = (Rx(6 * tw), V(0, 0.004 * tw, 0.008 * tw))

	def body_exhausted(self, b, t):
		th = TAU * t * 12  # fast, heavy breaths
		br = math.sin(th) + 0.3 * math.sin(2 * th)
		shift = math.sin(TAU * t)
		b["Hips"] = (Ry(2.0 * shift) @ Rx(-2 + 0.4 * br), V(0, 0.0, -0.12 + 0.01 * br))
		b["Spine"] = (Rx(-3 + 1.8 * br), V(0, 0, 0.012 * br))
		b["Chest"] = (Rx(-6 + 1.5 * br), V(0, 0.01, -0.03 + 0.012 * br))
		lag = math.sin(th - 0.7)
		b["Neck"] = (Rz(5 * math.sin(TAU * t - 0.4)) @ Rx(-18 + 2 * lag), None)
		b["Head"] = (Rz(4 * math.sin(TAU * t - 1.0)) @ Ry(3 * shift) @ Rx(-10 + 2 * math.sin(th - 1.2)), None)
		b["Jaw"] = (Rx(-2 - 2 * (0.5 + 0.5 * math.sin(th - 0.4))), None)
		flick = pulse(t, 0.62, 0.05)
		b["EarL"] = (Rz(-14) @ Rx(80 + 2 * br) @ Ry(-12), None)
		b["EarR"] = (Rz(14 + 20 * flick) @ Rx(80 - 2 * br - 25 * flick) @ Ry(12), None)
		b["EarL2"] = (Rx(18), None)
		b["EarR2"] = (Rx(18 - 10 * flick), None)
		b["Tail1"] = (Rx(4), None)
		tw = 0.5 + 0.5 * math.sin(th * 2)
		b["Nose"] = (Rx(5 * tw), V(0, 0.003 * tw, 0.006 * tw))

	def extra_checks(self, arm, ob, co_rest, errors):
		# Graze: the nose must reach down to the grass in front of the front paws.
		assign(arm, find_action("Graze"))
		nose = co_rest[:, 1] > 0.86
		mz = []
		for f in range(0, 41, 8):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			mz.append(co[nose][:, 2].min())
		print(f"Graze: nose lowest z {min(mz):.3f}..{max(mz):.3f} over the head-down part")
		if max(mz) > 0.2:
			errors.append(f"Graze: nose does not reach the grass ({max(mz):.2f})")


SP = Rabbit()

if __name__ == "__main__":
	run(SP)
