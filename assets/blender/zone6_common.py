"""Shared pipeline of the Zone 6 animals (komodo dragon, anaconda, gorilla, jaguar, tiger).

Same method as pig.py and cow.py (SDF parts -> surface nets -> Taubin smoothing -> decimation, painterly
texture painted from each texel's rest position, SDF-part skinning, IK-driven clips), with three additions:

  * a species is a subclass of Animal (see jaguar.py / big_cat.py), so the pipeline is written once;
  * the eyes are real balls set into the head, with real eyelids on four bones under Head
    (LidL, LidR upper, LidLowL, LidLowR lower) and a Squint clip: 48 frames, the lids close over frames
    0 to 30 into an angry squint and hold. Squint keys only the lid bones, and no other clip keys them;
  * the run ends with the Luau fields for Animals.SPECIES: speeds, eyes and the neck
    for the lasso, as described at Neck in src/shared/Animals.luau.

Command line of every species script:
    python assets/blender/<species>.py              # textures, models, clips, checks, Luau fields
    ... --preview        # and the preview sheets
    ... --preview-only   # previews from the exported files
    ... --draft          # one variant into /tmp/z6/<Species>, coarse, with quick look sheets (no checks)

The animal looks along +Y in Blender; its left side (bones *L) is at -X. 1 m = 1 stud, origin on the ground.
"""

from __future__ import annotations

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import fur_locks  # noqa: E402
import name_animal_roots  # noqa: E402
import split_lid_channels  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIMALS = os.path.join(ROOT, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIMALS, "Clips")
OUT_TEX = os.path.join(ROOT, "textures")
OUT_PREV = os.path.join(ROOT, "previews")
FPS = 24
TEX = 512
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)
LIDS = ["LidL", "LidR", "LidLowL", "LidLowR"]
ONESHOT = {"Startle", "Squint"}
SQUINT_FRAMES, SQUINT_CLOSED = 48, 30
TAU = 2 * math.pi


def ground_speed(g, frames):
	return g["exc"] / (g["duty"] * frames / FPS)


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


# ---------------------------------------------------------------------------
# Signed distance primitives (numpy, P is (N, 3))
# ---------------------------------------------------------------------------

def _len(a):
	return np.sqrt(np.sum(a * a, axis=-1))


def sd_ellipsoid(P, c, r, rot=None):
	q = P - np.asarray(c)
	if rot is not None:
		q = q @ np.asarray(rot)  # rows: world -> local (rot is local->world)
	r = np.asarray(r)
	k0 = _len(q / r)
	k1 = _len(q / (r * r))
	return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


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


def smoothstep(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


_LATTICE = np.random.default_rng(11).random((64, 64, 64)).astype(np.float32)


def noise3(P):
	"""Smooth value noise in 0..1, one lattice cell a unit."""
	i = np.floor(P).astype(int)
	f = (P - i).astype(np.float32)
	f = f * f * (3 - 2 * f)
	x0, y0, z0 = (i & 63).T
	x1, y1, z1 = ((i + 1) & 63).T
	L, (a, b, c) = _LATTICE, f.T
	lo = (L[x0, y0, z0] * (1 - a) + L[x1, y0, z0] * a) * (1 - b) + (L[x0, y1, z0] * (1 - a) + L[x1, y1, z0] * a) * b
	hi = (L[x0, y0, z1] * (1 - a) + L[x1, y0, z1] * a) * (1 - b) + (L[x0, y1, z1] * (1 - a) + L[x1, y1, z1] * a) * b
	return lo * (1 - c) + hi * c


def fur_strands(P, N, flow, width=0.03, length=0.3, steps=8):
	"""Hair as light and dark strands, about -1..1: fine noise smeared along `flow` (n, 3), the way the coat lies."""
	d = flow - np.sum(flow * N, 1)[:, None] * N
	d /= np.maximum(_len(d), 1e-6)[:, None]
	v = sum(noise3((P + d * (length * (k / (steps - 1) - 0.5))) / width) for k in range(steps)) / steps
	return np.clip((v - 0.5) * 2.2 * math.sqrt(steps), -1, 1)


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


def sd_polyline(P, pts, rad, margin=0.3):
	"""Tube through pts (N, 3) with radii rad (N,); returns (d, segment index, t). Culled to its bbox."""
	pts = np.asarray(pts, float)
	lo = pts.min(0) - rad.max() - margin
	hi = pts.max(0) + rad.max() + margin
	inb = np.all((P >= lo) & (P <= hi), axis=1)
	d = np.full(len(P), 1.0)
	seg = np.zeros(len(P), int)
	tt = np.zeros(len(P))
	Q = P[inb]
	if len(Q):
		best = np.full(len(Q), 1e9)
		bs = np.zeros(len(Q), int)
		bt = np.zeros(len(Q))
		for i in range(len(pts) - 1):
			di = sd_roundcone(Q, pts[i], pts[i + 1], rad[i], rad[i + 1])
			ti = seg_t(Q, pts[i], pts[i + 1])
			m = di < best
			best[m] = di[m]
			bs[m] = i
			bt[m] = ti[m]
		d[inb] = best
		seg[inb] = bs
		tt[inb] = bt
	return d, seg, tt


class Part:
	def __init__(self, name, sdf, k, bones, region, tau=0.02):
		self.name = name
		self.sdf = sdf  # P -> d
		self.k = k  # smooth-min radius with what came before
		self.bones = bones  # P -> {bone: weight array}
		self.region = region
		self.tau = tau


def chain_w(a, b, bone, parent=None, child=None, top=0.3, bottom=0.25):
	"""Weights along a round cone: blends into the parent at the top and the child at the bottom."""
	def f(P):
		t = seg_t(P, a, b)
		w = {bone: np.ones(len(P))}
		if parent:
			wp = 0.5 * np.clip(1 - t / top, 0, 1) if parent != "_full" else 0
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


def clear_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)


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


def Rx(deg):
	return Matrix.Rotation(math.radians(deg), 3, "X")


def Ry(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Y")


def Rz(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Z")


def ease(s):
	return s * s * (3 - 2 * s)


def rot2(v, ang):
	"""Rotate a (y, z) vector by ang (radians, y toward z)."""
	c, s = math.cos(ang), math.sin(ang)
	return Vector((v[0] * c - v[1] * s, v[0] * s + v[1] * c))


def iter_fcurves(act):
	if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
		yield from act.fcurves
		return
	for layer in act.layers:
		for strip in layer.strips:
			for cb in strip.channelbags:
				yield from cb.fcurves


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


def setup_render(res, samples=20):
	sc = bpy.context.scene
	sc.render.engine = "CYCLES"
	sc.cycles.device = "CPU"
	sc.cycles.samples = samples
	sc.cycles.use_denoising = True
	sc.cycles.max_bounces = 4
	sc.render.threads_mode = "FIXED"
	sc.render.threads = 2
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


def camera(loc, target, lens=50, ortho=None):
	sc = bpy.context.scene
	cd = bpy.data.cameras.new("Cam")
	cd.lens = lens
	if ortho:
		cd.type = "ORTHO"
		cd.ortho_scale = ortho
	cam = bpy.data.objects.new("Cam", cd)
	sc.collection.objects.link(cam)
	cam.location = loc
	cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	return cam


def render(path):
	bpy.context.scene.render.filepath = path
	bpy.ops.render.render(write_still=True)


def capsule_player(x, y):
	"""A plain 5.2-stud capsule standing in for a Roblox R15 player (preview only)."""
	me = bpy.data.meshes.new("Player")
	ob = bpy.data.objects.new("Player", me)
	bpy.context.scene.collection.objects.link(ob)
	r, h = 0.85, 5.2
	verts, faces = [], []
	rings, seg = 24, 32
	for i in range(rings + 1):
		a = math.pi * i / rings  # 0 at top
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


def pose_at(arm, act, f):
	assign(arm, act)
	bpy.context.scene.frame_set(f)


def render_setup(res, samples=12):
	clear_scene()
	setup_render(res, samples)


# ---------------------------------------------------------------------------
# Surface nets
# ---------------------------------------------------------------------------

def sample_field(sdf, xs, ys, zs, block=8):
	"""The SDF on a grid. Blocks far from the surface get one value for all their points."""
	nx, ny, nz = len(xs), len(ys), len(zs)
	h = xs[1] - xs[0]
	F = np.empty((nx, ny, nz))
	starts = [np.arange(0, n, block) for n in (nx, ny, nz)]
	mid = [np.array([a[min(i + block // 2, len(a) - 1)] for i in st]) for a, st in zip((xs, ys, zs), starts)]
	C = np.stack(np.meshgrid(*mid, indexing="ij"), -1).reshape(-1, 3)
	D = np.concatenate([sdf(C[i:i + 200000]) for i in range(0, len(C), 200000)]).reshape([len(m) for m in mid])
	near = np.abs(D) < block * h * 2.2
	F[:] = np.repeat(np.repeat(np.repeat(D, block, 0), block, 1), block, 2)[:nx, :ny, :nz]
	pts, slots = [], []

	def flush():
		if pts:
			v = sdf(np.concatenate(pts))
			at = 0
			for sl, shape in slots:
				n = int(np.prod(shape))
				F[sl] = v[at:at + n].reshape(shape)
				at += n
			pts.clear()
			slots.clear()
	total = 0
	for i, j, k in np.argwhere(near):
		sl = tuple(slice(st[a], min(st[a] + block, n)) for st, a, n in zip(starts, (i, j, k), (nx, ny, nz)))
		g = np.stack(np.meshgrid(xs[sl[0]], ys[sl[1]], zs[sl[2]], indexing="ij"), -1)
		pts.append(g.reshape(-1, 3))
		slots.append((sl, g.shape[:3]))
		total += len(pts[-1])
		if total > 300000:
			flush()
			total = 0
	flush()
	return F


def surface_nets(sdf, lo, hi, h):
	xs, ys, zs = (np.arange(lo[i], hi[i] + h, h) for i in range(3))
	F = sample_field(sdf, xs, ys, zs)
	inside = F < 0
	shell = np.zeros_like(inside)
	shell[1:-1, 1:-1, 1:-1] = True
	assert not (inside & ~shell).any(), "the body touches the edge of its box (LO/HI)"
	origin = np.array([xs[0], ys[0], zs[0]])
	dims = np.array(F.shape) - 1
	acc = np.zeros((*dims, 3))
	cnt = np.zeros(dims)
	edges = []
	for ax in range(3):
		sl0, sl1 = [slice(None)] * 3, [slice(None)] * 3
		sl0[ax], sl1[ax] = slice(0, -1), slice(1, None)
		e = np.argwhere(inside[tuple(sl0)] != inside[tuple(sl1)])
		e1 = e.copy()
		e1[:, ax] += 1
		f0, f1 = F[tuple(e.T)], F[tuple(e1.T)]
		pt = origin + e * h
		pt[:, ax] += h * f0 / (f0 - f1)
		o = [a for a in range(3) if a != ax]
		cells = []
		for d0, d1 in ((1, 1), (0, 1), (0, 0), (1, 0)):
			c = e.copy()
			c[:, o[0]] -= d0
			c[:, o[1]] -= d1
			np.add.at(acc, tuple(c.T), pt)
			np.add.at(cnt, tuple(c.T), 1)
			cells.append(c)
		edges.append((ax, cells, f0 < 0))
	has = cnt > 0
	idx = -np.ones(cnt.shape, dtype=np.int64)
	idx[has] = np.arange(int(has.sum()))
	verts = acc[has] / cnt[has][:, None]
	quads = []
	for ax, cells, low_in in edges:
		q = np.stack([idx[tuple(c.T)] for c in cells], 1)
		v = verts[q]
		nrm = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
		bad = np.sign(nrm[:, ax]) != np.where(low_in, 1.0, -1.0)
		q[bad] = q[bad][:, ::-1]
		quads.append(q)
	return verts, np.concatenate(quads)


def unit(v):
	v = np.asarray(v, float)
	return v / np.linalg.norm(v)


def pulse(t, c, w):
	"""Smooth periodic bump centred at c with half-width w (loops at 1)."""
	d = (t - c + 0.5) % 1.0 - 0.5
	return 0.0 if abs(d) >= w else 0.5 * (1 + math.cos(math.pi * d / w))


# ---------------------------------------------------------------------------
# Rig maths
# ---------------------------------------------------------------------------

class Rig:
	def __init__(self, arm):
		self.arm = arm
		self.order = [b.name for b in arm.data.bones]  # parents first
		self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
		self.length = {b.name: b.length for b in arm.data.bones}

	def basis(self, bone, R=None, t=None):
		"""Rotation R (3x3) and translation t, both in armature axes, relative to the posed parent."""
		r3 = self.rest[bone].to_3x3()
		inv = r3.inverted()
		M = Matrix.Identity(4) if R is None else (inv @ R @ r3).to_4x4()
		if t is not None:
			M.translation = inv @ Vector(t)
		return M

	def fk(self, basis):
		P = {}
		for name in self.order:
			B = basis.get(name, Matrix.Identity(4))
			P[name] = (self.rest[name] if self.parent[name] is None else self.frame0(P, name)) @ B
		return P

	def frame0(self, P, name):
		"""Bone matrix with an identity basis, given the posed parent."""
		par = self.parent[name]
		return P[par] @ self.rest[par].inverted() @ self.rest[name]


# Vertex kinds of the finished mesh.
BODY, EYE, LID_UP, LID_LOW = 0, 1, 2, 3


class Animal:
	# -- what a species defines --
	SPECIES = ""
	VARIANTS: list[str] = []
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	# duty: share of the loop a foot is down; exc: how far (studs) it is swept back meanwhile;
	# lift: swing height; flex: degrees the foot folds in the swing; phase: touch-down of each leg.
	GAITS: dict[str, dict] = {}
	VOXEL = 0.03
	TRIS = 3300  # the body without eyes and lids (about 600 more)
	LO, HI = (-1.5, -4, -0.05), (1.5, 4, 5)  # box round the rest pose, with a margin
	SIZE = ((0, 9), (0, 99), (0, 9))  # allowed x, y, z size of the rest pose
	LEGS: dict[str, tuple[str, str, str]] = {  # key -> upper, lower, foot bone
		k: (f"Leg{k}_Upper", f"Leg{k}_Lower", f"Leg{k}_Hoof") for k in ("FL", "FR", "BL", "BR")
	}
	TOE = 0.2  # from the ankle's ground point to the front and back edge of the sole
	HEEL = -0.2
	SHIFT_MAX = 0.15  # how far a shoulder may slide after its foot
	SOLE = 0.3  # radius round a foot's ground point that the checks watch
	EYE = dict(r=0.1, sink=0.35, origin=(0.05, 0, 0), aim=(1, 0.5, 0.2), gaze=(0.8, 0.6, 0.1))  # right eye: marched out of the head
	LID = dict(open=38, low=-50, close=34, low_close=20, angry=20)  # degrees
	EYE_SEGS, LID_SEGS, EYE_UV = 12, 8, (3.0, 1.8)  # how fine the balls and lids are, and their texture detail (ball, lid)
	# Opt-in lid kit (None: the lids above, as they always were). With a dict, LID's open and low only say where
	# the eye's outline is at rest: the real lids rest out of sight inside the head (the band they used to show
	# is painted onto the eyeball, so the eye looks as before), come down over cover of the eye's height and up
	# by rise, in their own colour with a dark lash line. Keys (defaults in LID_KIT_DEFAULTS): seg (segments
	# along the edge), cover, rise, angry (degrees), margin (degrees past the head),
	# crease (a darker fold on each lid, which lies on the rest outline of the eye when shut, times this; 0: none), strip (share of the longest strip that clears the ball),
	# lift / dim / pivot (lid_colour), lash (degrees), thick (radius of the upper and lower lid, in eye radii).
	LID_KIT: dict | None = None
	LID_KIT_DEFAULTS = dict(seg=12, cover=0.6, rise=0.16, angry=14, margin=4, strip=0.9, lift=0.22, dim=0.78, pivot=0.58, crease=1.0, lash=6, thick=(1.13, 1.08))
	NECK = dict(at=(0, 0, 0), axis=(0, 1, 0), reach=2.0)  # where the noose sits
	SNOUT_Y = None  # vertices in front of this (rest pose) must reach the ground in Graze
	SNOUT_MAX = 0.5  # ... at least this low
	TEX_RES = TEX
	MAX_TRIS = 4500
	MAX_KB = 1536  # of one exported file
	FUR_OPTIONS: dict = {}  # for fur_locks.grow, if the species has a coat(P, N)
	START_AIR = 0.2  # Startle has to lift the lowest vertex this high (0: no jump)

	def bones(self) -> dict:
		"""name -> (head, tail, parent name), parents first. Root, Hips and Head are required."""
		raise NotImplementedError

	def parts(self) -> list:
		raise NotImplementedError

	def paint(self, P, N, region, variant):
		"""Colours (n, 3) in 0..1 from rest position, normal and part region."""
		raise NotImplementedError

	def eye_look(self, variant):
		"""iris colour, pupil half-angle and iris half-angle (degrees), slit (pupil width / height)."""
		return dict(iris=rgb(60, 40, 30), pupil=34, ring=52, slit=1.0)

	def uv_scale(self, c):
		"""Extra texture detail for a body face centred at c (1 = normal)."""
		return 1.0

	def body(self, clip, t, f) -> dict:
		"""{bone: (R or None, translation or None)} in armature axes; t in 0..1, f in frames."""
		return {}

	def leg_target(self, clip, t, f, key, leg, P):
		"""Foot target (F, theta) for clips without a gait; None = planted."""
		return None

	def leg_fk(self, clip, t, f, key):
		"""{bone: (R, translation)} to pose a leg by hand instead of by IK; None = IK."""
		return None

	def root(self, clip, t, f):
		"""(R, translation) of the whole animal, on top of everything; None = none."""
		return None

	# -- set up --
	def __init__(self, voxel_scale=1.0):
		self.h = self.VOXEL * voxel_scale
		self.CLIPS = dict(self.CLIPS, Squint=SQUINT_FRAMES)
		self.B = dict(self.bones())
		self.PARTS = self.parts()
		self.eyes = {s: self.make_eye(sx) for s, sx in SIDES.items()}
		for s, e in self.eyes.items():
			c, tip = tuple(e["c"]), tuple(e["c"] + e["f"] * e["r"] * 1.6)
			for n in ("Lid" + s, "LidLow" + s):
				self.B[n] = (c, tip, "Head")
		self.legs = {}
		for key, (up, lo, ho) in self.LEGS.items():
			S, K, F = (Vector(self.B[n][0]) for n in (up, lo, ho))
			G = Vector(self.B[ho][1])
			d = (F - S).normalized()
			bend = (K - S) - (K - S).dot(d) * d
			assert bend.length > 0.02, f"{key}: the leg needs a bend in the rest pose"
			self.legs[key] = dict(key=key, up=up, lo=lo, ho=ho, parent=self.B[up][2], front=key[0] == "F",
				fet=F, ground=Vector((G.x, G.y, 0)), pole=bend.normalized())

	def sdf(self, P):
		d = None
		for p in self.PARTS:
			v = p.sdf(P)
			d = v if d is None else smin(d, v, p.k)
		return np.maximum(d, -P[:, 2])  # flat soles on the ground plane

	def march(self, o, d, far=2.0):
		"""First point outside the body from o along d."""
		o, d = np.asarray(o, float), unit(d)
		P = o + np.linspace(0, far, 2001)[:, None] * d
		return P[int(np.argmax(self.sdf(P) > 0))]

	def make_eye(self, sx):
		E = self.EYE
		m = np.array([sx, 1.0, 1.0])
		aim, f = unit(np.array(E["aim"]) * m), unit(np.array(E["gaze"]) * m)
		p = self.march(np.array(E["origin"]) * m, aim)
		u = unit(np.array([0, 0, 1.0]) - f[2] * f)
		return dict(sx=sx, c=p - aim * E["r"] * E["sink"], r=E["r"], f=f, u=u, s=np.cross(f, u))

	# -- mesh --
	def eye_mesh(self, e):
		"""(verts, faces, kinds) of an eyeball and its two lids."""
		c, r, f, u, s = e["c"], e["r"], e["f"], e["u"], e["s"]
		V, F, K = [], [], []

		def grid(pt, na, nb, kind, wrap=False):
			base = len(V)
			for i in range(na + 1):
				for j in range(nb if wrap else nb + 1):
					V.append(pt(i / na, j / nb))
					K.append(kind)
			w = nb if wrap else nb + 1
			for i in range(na):
				for j in range(nb):
					j1 = (j + 1) % w
					q = [base + i * w + j, base + i * w + j1, base + (i + 1) * w + j1, base + (i + 1) * w + j]
					# Outwards from the eye's centre.
					A = np.array([V[k] for k in q])
					n = np.cross(A[2] - A[0], A[3] - A[1])
					F.append(q if n @ (A.mean(0) - c) > 0 else q[::-1])

		def ball(a, b):
			th, ph = math.radians(3 + 102 * a), TAU * b
			return c + r * (math.cos(th) * f + math.sin(th) * (math.cos(ph) * s + math.sin(ph) * u))
		n = self.EYE_SEGS
		grid(ball, 5, n, EYE, wrap=True)
		F.append([n - 1 - j for j in range(n)])  # the small cap in front
		A = np.array([V[k] for k in F[-1]])
		if np.cross(A[1] - A[0], A[2] - A[1]) @ f < 0:
			F[-1] = F[-1][::-1]

		def lid(edge, back, R, kind, n, nb=self.LID_SEGS):
			def pt(a, b):
				lat = math.radians(-82 + 164 * b)
				if a == 0:  # the lip turns in to the eyeball
					lon, q = edge, r * 1.005
				else:
					lon, q = edge + (back - edge) * (a * (n + 1) - 1) / n, R
				lon = math.radians(lon)
				return c + q * (math.cos(lat) * (math.cos(lon) * f + math.sin(lon) * u) + math.sin(lat) * s)
			grid(pt, n + 1, nb, kind)
		if self.LID_KIT is None:
			lid(self.LID["open"], 165, r * 1.13, LID_UP, 5)
			lid(self.LID["low"], -165, r * 1.08, LID_LOW, 4)
			return V, F, K
		kit = self.kit
		up, low = kit["thick"]
		for edge, back, R, kind in ((self.LID["open"], kit["back_up"], r * up, LID_UP), (self.LID["low"], kit["back_low"], r * low, LID_LOW)):
			# Strips short enough to stay clear of the ball, and seg segments along the edge for a smooth curve.
			strip = kit["strip"] * 2 * math.degrees(math.acos(r / R))  # share of the longest strip that clears the ball
			lid(edge, back, R, kind, max(2, math.ceil(abs(back - edge) / strip)), kit["seg"])
		return V, F, K

	def setup_lid_kit(self):
		"""With LID_KIT: where the real lids rest out of sight, how far they swing, and how long they are."""
		if getattr(self, "kit", None) is not None:
			return
		kit = dict(self.LID_KIT_DEFAULTS, **self.LID_KIT)
		face = self.face = dict(self.LID)
		lat = np.radians(np.linspace(-82, 82, 41))

		def hidden(sign, q):
			"""First angle from the gaze (up or down) at which the rim at radius q*r lies inside the head on both eyes."""
			for lon in range(0, 200):
				a = math.radians(sign * lon)
				ok = True
				for e in self.eyes.values():
					d = np.cos(lat)[:, None] * (math.cos(a) * e["f"] + math.sin(a) * e["u"]) + np.sin(lat)[:, None] * e["s"]
					ok = ok and bool((self.sdf(e["c"] + q * e["r"] * d) < -0.002).all())
				if ok:
					return lon
			raise AssertionError("the lids can't hide in the head")
		up = max(hidden(1, 1.005), hidden(1, kit["thick"][0]), hidden(1, kit["thick"][0] + 0.07)) + kit["margin"]
		low = -(max(hidden(-1, 1.005), hidden(-1, kit["thick"][1]), hidden(-1, kit["thick"][1] + 0.07)) + kit["margin"])
		top, bot = math.sin(math.radians(face["open"])), math.sin(math.radians(face["low"]))
		edge = math.degrees(math.asin(top - kit["cover"] * (top - bot)))
		rim = math.degrees(math.asin(bot + kit["rise"] * (top - bot)))
		self.LID = dict(open=up, low=low, close=up - edge, low_close=rim - low, angry=kit["angry"])
		kit["back_up"] = up + self.LID["close"] + 10  # long enough to reach into the head when shut
		kit["back_low"] = low - self.LID["low_close"] - 10
		kit["edge"], kit["rim"] = edge, rim
		self.kit = kit
		print(f"{self.SPECIES} lids: rest {up} / {low} degrees, squint edge {edge:.0f} (cover {kit['cover']:.0%}), lower rim {rim:.0f}", flush=True)

	def lid_colour(self, near, far):
		"""The lid's own colour from the skin round the eye (near: right round it, far: the face beyond). On all
		but a pale face it is lighter than the skin it rests on, in the face's hue; on a pale face a little darker."""
		k, w = self.kit, np.array([0.3, 0.59, 0.11])
		lum = float(near @ w)
		if lum >= k["pivot"]:
			return near * k["dim"]
		want = min(0.62, lum + k["lift"])
		return np.clip(far * want / max(float(far @ w), 0.02), 0, 1)

	def build_mesh(self):
		verts, quads = surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.use_symmetry = self.symmetric
		mod.symmetry_axis = "X"
		mod.use_collapse_triangulate = True
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		V = [tuple(v.co[:2]) + (max(v.co.z, 0.0),) for v in me2.vertices]
		F = [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(ob)
		self.kind = [BODY] * len(V)
		self.side = [""] * len(V)
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			n = len(V)
			V += [tuple(float(x) for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			self.kind += ek
			self.side += [s] * len(ev)
		self.kind, self.side = np.array(self.kind), np.array(self.side)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()  # decimation can leave doubled faces
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	symmetric = True

	def unwrap(self, ob):
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			k = self.kind[poly.vertices[0]]
			s = self.EYE_UV[0] if k == EYE else self.EYE_UV[1] if k != BODY else self.uv_scale(np.array(poly.center[:]))
			if s != 1:
				for li in poly.loop_indices:
					uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- texture --
	def rasterize(self, ob, res):
		"""Per texel: rest position, normal, vertex kind, eye side and a filled mask (bottom-up rows)."""
		me = ob.data
		me.calc_loop_triangles()
		uvd = me.uv_layers.active.data
		co = np.array([v.co[:] for v in me.vertices])
		vn = np.array([v.normal[:] for v in me.vertices])
		P, N = np.zeros((res, res, 3)), np.zeros((res, res, 3))
		M, K, S = np.zeros((res, res), bool), np.zeros((res, res), int), np.zeros((res, res))
		for tri in me.loop_triangles:
			uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
			vi = list(tri.vertices)
			x0, y0 = np.maximum(np.floor(uv.min(0)).astype(int) - 1, 0)
			x1, y1 = np.minimum(np.ceil(uv.max(0)).astype(int) + 1, res - 1)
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
			ok = (l0 > -0.02) & (l1 > -0.02) & (l2 > -0.02)  # generous: covers the edges
			if not ok.any():
				continue
			L = np.stack([l0, l1, l2], 1)[ok]
			pi = px[ok].astype(int)
			at = (pi[:, 1], pi[:, 0])
			P[at], N[at], M[at] = L @ co[vi], L @ vn[vi], True
			K[at] = self.kind[vi[0]]
			S[at] = SIDES.get(self.side[vi[0]], 0)
		N /= np.maximum(_len(N), 1e-9)[..., None]
		return P, N, M, K, S

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""0 (open) to 1 (deep in a crease or under the body), from the distance field."""
		o = 0
		for d in reach:
			o = o + np.clip(1 - self.sdf(P + N * d) / d, 0, 1) / len(reach)
		return o

	def regions(self, P):
		D = np.stack([p.sdf(P) for p in self.PARTS], 1)
		return np.array([p.region for p in self.PARTS])[np.argmin(D, 1)]

	def paint_all(self, raster, variant):
		P, N, M, K, S = raster
		p, n, k, sd = P[M], N[M], K[M], S[M]
		col = np.empty((len(p), 3))
		# Lids take the colour of the head under them, a little deeper, with a dark lash line.
		skin = k != EYE
		col[skin] = self.paint(p[skin], n[skin], self.regions(p[skin]), variant)
		L = dict(iris=rgb(60, 40, 30), pupil=34, ring=52, slit=1.0, ball=rgb(30, 22, 24), lid=0.86)
		L.update(self.eye_look(variant))
		for e in self.eyes.values():
			f, u, s = e["f"], e["u"], e["s"]
			lid = (k >= LID_UP) & (sd == e["sx"])
			q = p[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ u, q @ f))
			edge = np.where(k[lid] == LID_UP, lon - self.LID["open"], self.LID["low"] - lon)
			if self.LID_KIT is not None:
				col[lid] = self.paint_kit_lid(col, p, k, e, lid, edge, L)
			else:
				lc = col[lid] * L["lid"]
				col[lid] = mix(lc, lc * 0.35, smoothstep(13, 5, edge))
			m = (k == EYE) & (sd == e["sx"])
			q = p[m] - e["c"]
			q /= _len(q)[:, None]
			ang = np.degrees(np.arccos(np.clip(q @ f, -1, 1)))
			slit = np.degrees(np.sqrt(((q @ s) / L["slit"]) ** 2 + (q @ u) ** 2))
			if L.get("iris_at"):  # opt-in: the iris and pupil turned (up, towards the nose) degrees off the gaze
				up, fw = np.radians(L["iris_at"])
				fi = unit(f + math.tan(up) * u + math.tan(fw) * s * np.sign(s[1] or 1))
				ang = np.degrees(np.arccos(np.clip(q @ fi, -1, 1)))
				slit = np.degrees(np.sqrt(((q @ s - fi @ s) / L["slit"]) ** 2 + (q @ u - fi @ u) ** 2))
			if L.get("sclera") is None:
				c = np.tile(L["ball"], (m.sum(), 1))
			else:  # opt-in (eye_look "sclera"): an off-white ball, shaded towards its back and under the upper lid
				c = np.asarray(L["sclera"], float)[None] * (1 - 0.2 * smoothstep(L["ring"], 100, ang) - 0.1 * smoothstep(-0.1, 0.8, q @ u))[:, None]
			iris = L["iris"] * (0.8 + 0.35 * smoothstep(0.3, -0.5, q @ u))[:, None]
			if L.get("limbus"):  # opt-in: a dark rim round the iris, of this strength (0 to 1)
				c = mix(c, iris * 0.4, L["limbus"] * smoothstep(L["ring"] + 8, L["ring"] + 1, ang))
			c = mix(c, iris, smoothstep(L["ring"] + 4, L["ring"] - 4, ang))
			c = mix(c, rgb(24, 17, 20), smoothstep(L["pupil"] + 3, L["pupil"] - 3, slit) * (q @ f > 0))
			hl = unit(f + 0.42 * u + 0.22 * s * np.sign(s[1] or 1))
			glint = np.degrees(np.arccos(np.clip(q @ hl, -1, 1)))
			c = mix(c, rgb(253, 251, 247), smoothstep(14, 9, glint))
			col[m] = c
			if self.LID_KIT is not None:
				self.paint_kit_ball(col, p, k, m, e, L)
		img = np.zeros((*M.shape, 3))
		img[M] = np.clip(col, 0, 1)
		return dilate(img, M)

	def paint_kit_lid(self, col, p, k, e, lid, edge, L):
		"""LID_KIT: the real lids in one colour of their own, a soft fold, and a dark lash line on the free edge."""
		kit = self.kit
		d = _len(p - e["c"]) / e["r"]
		ring = lambda a, b: (k == BODY) & (d > a) & (d < b)
		med = lambda m: np.median(col[m], 0) if m.sum() > 8 else np.median(col[k == BODY], 0)
		lc = np.asarray(L["lid_rgb"], float) if "lid_rgb" in L else self.lid_colour(med(ring(1.3, 2.2)), med(ring(2.2, 3.6)))
		edge = np.where(edge < -40, edge + 360, edge)  # the long upper lid wraps round behind the eye
		c = np.tile(lc, (len(edge), 1)) * (1 - 0.1 * smoothstep(12, 70, edge))[:, None]
		if kit["crease"]:  # a fold that lies on the eye's outline at rest when the lids are shut
			at = kit["crease"] * np.where(k[lid] == LID_UP, self.face["open"] - kit["edge"], kit["rim"] - self.face["low"])
			c = mix(c, c * 0.7, smoothstep(6, 2, np.abs(edge - at)))
		c = mix(c, np.minimum(c * 1.12 + 0.03, 1), smoothstep(kit["lash"], kit["lash"] + 2, edge) * smoothstep(kit["lash"] + 7, kit["lash"] + 3, edge))
		return mix(c, rgb(22, 16, 18), 0.92 * smoothstep(kit["lash"], kit["lash"] * 0.45, edge))

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""LID_KIT: the band of lid the eye used to show at rest, painted onto the ball, so the eye looks as before."""
		f, u, s, c = e["f"], e["u"], e["s"], e["c"]
		q = p[m] - c
		n = q / _len(q)[:, None]
		lon = np.degrees(np.arctan2(n @ u, n @ f))
		lat = np.degrees(np.arcsin(np.clip(n @ s, -1, 1)))
		for edge, R, side in ((lon - self.face["open"], 1.13, 1), (self.face["low"] - lon, 1.08, -1)):
			band = (edge > 0) & (np.abs(lat) < 82) & (np.sign(lon) == side)
			if not band.any():
				continue
			# The skin's colour at the nearest texel (paint() isn't point by point for every species).
			P = c + n[band] * e["r"] * R
			near = np.nonzero((k == BODY) & (_len(p - c) < e["r"] * 2.6))[0]
			j = np.concatenate([np.argmin(_len(P[i:i + 256, None] - p[near][None]), 1) for i in range(0, len(P), 256)])
			lc = col[near[j]] * L["lid"]
			sub = col[m]
			sub[band] = mix(lc, lc * 0.35, smoothstep(13, 5, edge[band]))
			col[m] = sub

	def make_texture(self, raster, variant, folder):
		img = self.paint_all(raster, variant)
		res = len(img)
		name = f"{self.SPECIES}_{variant}"
		path = os.path.join(folder, name + ".png")
		os.makedirs(folder, exist_ok=True)
		im = bpy.data.images.get(name) or bpy.data.images.new(name, res, res, alpha=False)
		im.pixels.foreach_set(np.concatenate([img, np.ones((res, res, 1))], -1).astype(np.float32).ravel())
		im.filepath_raw = path
		im.file_format = "PNG"
		im.save()
		return path

	def make_material(self, path):
		mat = bpy.data.materials.new(self.SPECIES)
		mat.use_nodes = True
		nt = mat.node_tree
		bsdf = nt.nodes.get("Principled BSDF")
		tex = nt.nodes.new("ShaderNodeTexImage")
		tex.name = "Tex"
		tex.image = bpy.data.images.load(path, check_existing=True)
		nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
		bsdf.inputs["Roughness"].default_value = 0.85
		bsdf.inputs["Specular IOR Level"].default_value = 0.2
		mat.use_backface_culling = True
		return mat

	# -- rig --
	def build_armature(self):
		ad = bpy.data.armatures.new("Armature")
		arm = bpy.data.objects.new("Armature", ad)
		bpy.context.scene.collection.objects.link(arm)
		bpy.context.view_layer.objects.active = arm
		arm.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		for name, (h, t, par) in self.B.items():
			eb = ad.edit_bones.new(name)
			eb.head, eb.tail, eb.roll = h, t, 0.0
			eb.use_deform = True
			if par:
				eb.parent = ad.edit_bones[par]
				eb.use_connect = False
		bpy.ops.object.mode_set(mode="OBJECT")
		for pb in arm.pose.bones:
			pb.rotation_mode = "QUATERNION"
		return arm

	def skin(self, ob, arm):
		P = np.array([v.co[:] for v in ob.data.vertices])
		names = list(self.B)
		at = {b: i for i, b in enumerate(names)}
		A = np.zeros((len(P), len(names)))
		body = np.nonzero(self.kind == BODY)[0]
		Q = P[body]
		D = np.stack([p.sdf(Q) for p in self.PARTS], 1)
		over = D - D.min(1, keepdims=True)
		tau = np.array([p.tau for p in self.PARTS])
		M = np.where(over > 4 * tau, 0, np.exp(-over / tau))
		for j, p in enumerate(self.PARTS):
			if M[:, j].any():
				for b, w in p.bones(Q).items():
					A[body, at[b]] += M[:, j] * w
		for s in SIDES:
			mine = self.side == s
			A[mine & (self.kind == EYE), at["Head"]] = 1
			A[mine & (self.kind == LID_UP), at["Lid" + s]] = 1
			A[mine & (self.kind == LID_LOW), at["LidLow" + s]] = 1
		A = np.maximum(A, 0)
		A /= A.sum(1, keepdims=True)
		keep = np.zeros_like(A, bool)  # the 4 largest, no tiny ones
		np.put_along_axis(keep, np.argsort(-A, 1)[:, :4], True, 1)
		A = np.where(keep & (A > 0.02), A, 0)
		A /= A.sum(1, keepdims=True)
		groups = [ob.vertex_groups.new(name=b) for b in names]
		for vi, bj in np.argwhere(A > 0):
			groups[bj].add([int(vi)], float(A[vi, bj]), "REPLACE")
		mod = ob.modifiers.new("Armature", "ARMATURE")
		mod.object = arm
		ob.parent = arm

	# -- posing --
	def lid_basis(self, basis, up, low):
		L = self.LID
		for s, e in self.eyes.items():
			f, u = Vector(e["f"]), Vector(e["u"])
			hinge = f.cross(u)
			inner = (Vector((-e["sx"], 0, 0)) - Vector((-e["sx"], 0, 0)).dot(f) * f).normalized()
			frown = inner.cross(-u).normalized()
			for name, turn, tilt in (("Lid" + s, -L["close"] * up, L["angry"] * up), ("LidLow" + s, L["low_close"] * low, 0)):
				R = Matrix.Rotation(math.radians(tilt), 3, frown) @ Matrix.Rotation(math.radians(turn), 3, hinge)
				basis[name] = self.rig.basis(name, R)

	def body_basis(self, clip, t):
		f = t * self.CLIPS[clip]
		return {b: self.rig.basis(b, R, tr) for b, (R, tr) in self.body(clip, t, f).items()}

	def shoulder(self, P, leg):
		return self.rig.frame0(P, leg["up"]).translation

	def reach(self, leg):
		return 0.995 * (self.rig.length[leg["up"]] + self.rig.length[leg["lo"]])

	def stance(self, P, leg, dy=0.0, dx=0.0):
		"""Ankle position and foot pitch with the foot flat on the ground, dy ahead of (dx beside) its rest spot.
		Out of reach, it rolls onto its toe or heel."""
		S, lim = self.shoulder(P, leg), self.reach(leg)
		off = Vector((dx, dy, 0))
		F0, g = leg["fet"] + off, leg["ground"] + off
		if (F0 - S).length <= lim:
			return F0, 0.0
		ahead = g.y > S.y
		piv = Vector((0, g.y + (self.HEEL if ahead else self.TOE), 0))
		sign = 1.0 if ahead else -1.0

		def F(a):
			q = rot2((F0.y - piv.y, F0.z), sign * a)
			return Vector((F0.x, piv.y + q[0], q[1]))
		lo, hi = 0.0, math.radians(38)
		if (F(hi) - S).length <= lim:
			for _ in range(24):
				mid = 0.5 * (lo + hi)
				lo, hi = (mid, hi) if (F(mid) - S).length > lim else (lo, mid)
		return F(hi), sign * hi

	def air_follow(self, P, leg, dy=0.0, dz=0.0, pitch=0.0, dx=0.0, blend=0.25, plant=None):
		"""A foot that stays planted until the body carries it off the ground, then hangs from the body with the
		given offsets and pitch (degrees)."""
		Fp, thp = plant or self.stance(P, leg)
		M = P[leg["parent"]] @ self.rig.rest[leg["parent"]].inverted()
		Fc = M @ leg["fet"] + Vector((dx, dy, dz))
		h = Fc.z - Fp.z
		if h <= 0:
			return Fp, thp
		w = ease(min(1.0, h / blend))
		F = Fp.lerp(Fc, w)
		F.z = Fc.z
		return F, thp + (math.radians(pitch) - thp) * w

	def gait_target(self, clip, g, leg, t, P):
		duty, E = g["duty"], g["exc"]
		u = (t - g["phase"][leg["key"]]) % 1.0
		if u < duty:
			return self.stance(P, leg, E / 2 - E * u / duty)
		s = (u - duty) / (1 - duty)
		Pl = self.rig.fk(self.body_basis(clip, (t - (u - duty)) % 1.0))
		Pt = self.rig.fk(self.body_basis(clip, (t + (1 - u)) % 1.0))
		F1, th1 = self.stance(Pl, leg, -E / 2)
		F0, th0 = self.stance(Pt, leg, E / 2)
		e = ease(s)
		F = F1.lerp(F0, e)
		F.z += g["lift"] * math.sin(math.pi * s) ** 0.9 * (1.0 if leg["front"] else 0.85)
		F.x += g.get("wide", 0.0) * math.sin(math.pi * s) * (1 if leg["ground"].x > 0 else -1)
		th = th1 + (th0 - th1) * e - math.radians(g["flex"]) * math.sin(math.pi * min(1.0, s * 1.15)) ** 1.2
		return F, th

	def solve_leg(self, basis, P, leg, F, theta):
		"""Two-bone IK to the ankle F; the joint bends the way it does in the rest pose. The foot keeps its rest
		direction, pitched by theta (radians, + lifts the toe)."""
		rig, up, lo, ho = self.rig, leg["up"], leg["lo"], leg["ho"]
		M0 = rig.frame0(P, up)
		S = M0.translation.copy()
		lim = self.reach(leg)
		shift = Vector((0, 0, 0))
		if (F - S).length > lim:
			shift = (F - S).normalized() * min((F - S).length - lim, self.SHIFT_MAX)
		S = S + shift
		L1, L2 = rig.length[up], rig.length[lo]
		dv = F - S
		d = max(min(dv.length, L1 + L2 - 1e-4), abs(L1 - L2) + 1e-4)
		dn = dv.normalized()
		a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		pole = leg["pole"] - leg["pole"].dot(dn) * dn
		K = S + dn * L1 * math.cos(a) + pole.normalized() * L1 * math.sin(a)
		F = S + dn * d

		def aim(M, to):
			r3 = M.to_3x3()
			q = (r3 @ Vector((0, 1, 0))).rotation_difference(to.normalized())
			return (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		B = aim(M0, K - S)
		B.translation = M0.to_3x3().inverted() @ shift
		basis[up], P[up] = B, M0 @ B
		M1 = rig.frame0(P, lo)
		B = aim(M1, F - M1.translation)
		basis[lo], P[lo] = B, M1 @ B
		M2 = rig.frame0(P, ho)
		want = Matrix.Rotation(theta, 3, "X") @ rig.rest[ho].to_3x3()
		basis[ho] = (M2.to_3x3().inverted() @ want).to_4x4()
		P[ho] = M2 @ basis[ho]

	def pose(self, clip, f):
		n = self.CLIPS[clip]
		if clip == "Squint":
			k = ease(min(1.0, f / SQUINT_CLOSED))
			basis = {}
			self.lid_basis(basis, k, k)
			return basis
		t = min(max(f, 0), n) / n if clip in ONESHOT else (f % n) / n
		f = t * n
		basis = self.body_basis(clip, t)
		P = self.rig.fk(basis)
		gait = self.GAITS.get(clip)
		for key, leg in self.legs.items():
			hand = self.leg_fk(clip, t, f, key)
			if hand is not None:
				for b, (R, tr) in hand.items():
					basis[b] = self.rig.basis(b, R, tr)
				continue
			if gait is not None:
				F, th = self.gait_target(clip, gait, leg, t, P)
			else:
				F, th = self.leg_target(clip, t, f, key, leg, P) or self.stance(P, leg)
			self.solve_leg(basis, P, leg, F, th)
		r = self.root(clip, t, f)
		if r is not None:
			basis["Root"] = self.rig.basis("Root", *r)
		return basis

	def make_action(self, clip):
		arm = self.rig.arm
		act = bpy.data.actions.new(clip)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		n = self.CLIPS[clip]
		bones = [pb for pb in arm.pose.bones if (clip == "Squint") == (pb.name in LIDS)]
		prev = {}
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		for f in range(n + 1):
			basis = self.pose(clip, f)
			for pb in bones:
				loc, q, _ = basis.get(pb.name, Matrix.Identity(4)).decompose()
				if pb.name in prev and prev[pb.name].dot(q) < 0:
					q = -q
				prev[pb.name] = q
				pb.rotation_quaternion, pb.location, pb.scale = q, loc, (1, 1, 1)
				pb.keyframe_insert("rotation_quaternion", frame=f)
				pb.keyframe_insert("location", frame=f)
		act.use_frame_range = True
		act.frame_start, act.frame_end = 0, n
		for fc in iter_fcurves(act):
			for kp in fc.keyframe_points:
				kp.interpolation = "LINEAR"
		return act

	# -- build and export --
	def build(self, variants, tex_dir, res=None):
		res = res or self.TEX_RES
		clear_scene()
		if self.LID_KIT is not None:
			self.setup_lid_kit()
		self.ob = self.build_mesh()
		self.unwrap(self.ob)
		raster = self.rasterize(self.ob, res)
		self.tex = {v: self.make_texture(raster, v, tex_dir) for v in variants}
		self.mat = self.make_material(self.tex[variants[0]])
		self.ob.data.materials.append(self.mat)
		self.arm = self.build_armature()
		self.skin(self.ob, self.arm)
		self.rig = Rig(self.arm)
		if hasattr(self, "coat"):  # real locks of fur (fur_locks.py)
			fur_locks.grow(self.ob, list(self.tex.values()), self.coat, self.kind == BODY, **self.FUR_OPTIONS)
		self.ob.data.calc_loop_triangles()
		print(f"{self.SPECIES}: {len(self.ob.data.vertices)} verts, {len(self.ob.data.loop_triangles)} tris, {len(self.B)} bones", flush=True)

	def export(self, path):
		bpy.ops.object.select_all(action="DESELECT")
		self.arm.select_set(True)
		self.ob.select_set(True)
		bpy.context.view_layer.objects.active = self.arm
		os.makedirs(os.path.dirname(path), exist_ok=True)
		bpy.ops.export_scene.gltf(
			filepath=path, export_format="GLB", use_selection=True, export_yup=True,
			export_apply=False, export_skins=True, export_animations=True,
			export_animation_mode="ACTIONS", export_force_sampling=True,
			export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO",
			export_normals=True, export_texcoords=True,
		)
		split_lid_channels.fix(path)  # only Squint keys the lids, and it keys nothing else
		name_animal_roots.rename(path)  # Studio names the import after its root
		return path

	def export_all(self):
		def wipe():
			for a in list(bpy.data.actions):
				bpy.data.actions.remove(a)
		paths = []
		if hasattr(self, "coat"):
			self.mat.node_tree.nodes["Tex"].image = bpy.data.images.load(fur_locks.small(self.tex[self.VARIANTS[0]]))
		for clip in self.CLIPS:
			wipe()
			self.make_action(clip)
			paths.append(self.export(os.path.join(OUT_CLIPS, f"{self.SPECIES}_{clip}.glb")))
		wipe()
		for clip in self.CLIPS:
			self.make_action(clip)
		self.arm.animation_data.action = bpy.data.actions["Idle"]
		for v in self.VARIANTS:
			img = bpy.data.images.load(self.tex[v], check_existing=True)
			img.reload()
			self.mat.node_tree.nodes["Tex"].image = img
			paths.append(self.export(os.path.join(OUT_ANIMALS, f"{self.SPECIES}_{v}.glb")))
		return paths

	# -- numbers for the game --
	def luau(self):
		"""The fields of this species in Animals.SPECIES that come from the model."""
		H = Matrix(self.rig.rest["Head"])
		inv = H.inverted()

		def v3(v):
			return "Vector3.new(" + ", ".join(f"{round(float(x), 3) + 0.0:g}" for x in v) + ")"
		head = H.translation
		e = {s: Vector(self.eyes[s]["c"] + self.eyes[s]["f"] * self.eyes[s]["r"] * 0.8) for s in SIDES}
		rest = {s: (p - head) for s, p in e.items()}
		lines = [f"{c.lower()}Speed = {ground_speed(g, self.CLIPS[c]):.2f}," for c, g in self.speeds().items()]
		lines.append(
			f"eyes = {{ left = {v3(inv @ e['L'])}, right = {v3(inv @ e['R'])}, radius = {self.EYE['r']:g}, "
			f"restLeft = {v3((rest['L'].x, rest['L'].z, -rest['L'].y))}, restRight = {v3((rest['R'].x, rest['R'].z, -rest['R'].y))} }},")
		at, axis = np.array(self.NECK["at"], float), unit(self.NECK["axis"])
		a = unit(np.cross(axis, (1, 0, 0) if abs(axis[0]) < 0.8 else (0, 0, 1)))
		b = np.cross(axis, a)
		for _ in range(3):  # centre the ring on the cross-section
			ring = np.array([self.march(at, math.cos(q) * a + math.sin(q) * b, self.NECK["reach"]) for q in np.linspace(0, TAU, 48, endpoint=False)])
			at = at + ((ring - at) @ a).max() * a / 2 + ((ring - at) @ a).min() * a / 2 + ((ring - at) @ b).max() * b / 2 + ((ring - at) @ b).min() * b / 2
		d = _len(ring - at)
		radius = float(d.max()) * 1.03
		self.neck_ring = (at, axis, radius * 1.1)
		off = Vector(at) - head
		lines.append(f"neck = {{ centre = {v3(inv @ Vector(at))}, axis = {v3(inv.to_3x3() @ Vector(axis))}, radius = {radius:.3f}, noose = {radius * 1.1:.3f}, "
			f"restCentre = {v3((off.x, off.z, -off.y))}, restAxis = {v3((axis[0], axis[2], -axis[1]))} }},")
		return lines

	def speeds(self):
		return self.GAITS

	# -- checks on the exported files --
	def verify(self, paths):
		rows, errors = [], []
		for path in paths:
			clear_scene()
			bpy.ops.import_scene.gltf(filepath=path)
			name = os.path.splitext(os.path.basename(path))[0]
			raw = open(path, "rb").read()
			js = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])
			for a in js["animations"]:
				keyed = {js["nodes"][c["target"]["node"]]["name"] for c in a["channels"]}
				if (a["name"] == "Squint" and keyed != set(LIDS)) or (a["name"] != "Squint" and keyed & set(LIDS)):
					errors.append(f"{name}: only Squint may key the lids, and nothing else ({a['name']})")
			scene = js["scenes"][js.get("scene", 0)]
			if [js["nodes"][i]["name"] for i in scene["nodes"]] != [name] or scene.get("name") != name:
				errors.append(f"{name}: the root node or scene isn't named after the file")
			arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
			meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups]
			if len(meshes) != 1 or len(meshes[0].data.materials) != 1:
				errors.append(f"{name}: expected one mesh with one material")
			ob = meshes[0]
			bones = {b.name for b in arm.data.bones}
			missing = set(self.B) - bones
			if missing:
				errors.append(f"{name}: missing bones {sorted(missing)}")
			ob.data.calc_loop_triangles()
			tris = len(ob.data.loop_triangles)
			is_clip = os.path.basename(os.path.dirname(path)) == "Clips"
			want = [name.split("_", 1)[1]] if is_clip else list(self.CLIPS)
			for w in want:
				a = find_action(w)
				if not a or round(a.frame_range[1] - a.frame_range[0]) != self.CLIPS[w]:
					errors.append(f"{name}: clip {w} missing or the wrong length")
			if len(bpy.data.actions) != len(want):
				errors.append(f"{name}: {len(bpy.data.actions)} clips in the file, want {len(want)}")
			if arm.animation_data:
				arm.animation_data.action = None
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			bpy.context.view_layer.update()
			co = eval_verts(ob)
			size = co.max(0) - co.min(0)
			kb = os.path.getsize(path) / 1024
			if abs(co[:, 2].min()) > 0.02:
				errors.append(f"{name}: rest min z {co[:, 2].min():.3f}")
			if kb > self.MAX_KB or not 1200 <= tris <= self.MAX_TRIS:
				errors.append(f"{name}: {kb:.0f} KB, {tris} triangles (limits {self.MAX_KB} KB, {self.MAX_TRIS})")
			if not all(lo <= size[i] <= hi for i, (lo, hi) in enumerate(self.SIZE)):
				errors.append(f"{name}: size {size.round(2)} outside {self.SIZE}")
			rows.append(f"{name:26} {tris:5d} tris {len(bones):3d} bones  {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f}  {kb:5.0f} KB  {' '.join(want)}")
			if name == f"{self.SPECIES}_{self.VARIANTS[0]}":
				self.motion_checks(arm, ob, errors)
		print("\n" + "\n".join(rows))
		if errors:
			print("\nERRORS:\n  " + "\n  ".join(errors))
			raise SystemExit(1)
		print("\nall checks passed")

	def motion_checks(self, arm, ob, errors):
		rest = np.array([v.co[:] for v in ob.data.vertices])
		feet = [np.nonzero((rest[:, 2] < 0.06) & (_len(rest[:, :2] - np.array(leg["ground"][:2])) < self.SOLE))[0] for leg in self.legs.values()]
		feet = np.concatenate(feet) if feet else np.array([], int)
		stand = None
		for clip, n in self.CLIPS.items():
			assign(arm, find_action(clip))
			V = []
			for f in range(n + 1):
				bpy.context.scene.frame_set(f)
				V.append(eval_verts(ob))
			lows = [c[:, 2].min() for c in V]
			note = ""
			if clip == "Idle":
				stand = V[0]
			if clip in self.GAITS and len(feet):
				v, slip = ground_speed(self.GAITS[clip], n), 0.0
				for a, b in zip(V, V[1:]):
					down = (a[feet, 2] < 0.004) & (b[feet, 2] < 0.004)
					if down.any():
						slip = max(slip, float(np.abs(b[feet][down, 1] - a[feet][down, 1] + v / FPS).max()))
				note = f", {v:.2f} studs/s, planted feet slip {slip:.4f} a frame"
				if clip == "Walk" and max(lows) > 0.03:
					errors.append(f"{clip}: no foot on the ground at some frame")
				if clip == "Walk" and slip > 0.03:
					errors.append(f"{clip}: feet slide ({slip:.3f})")
			if clip not in ONESHOT and np.abs(V[0] - V[-1]).max() > 0.003:
				errors.append(f"{clip}: the loop jumps")
			if min(lows) < (-0.05 if clip == "Walk" else -0.1):
				errors.append(f"{clip}: mesh below the ground ({min(lows):.3f})")
			if clip == "Startle":
				if max(np.abs(V[0] - stand).max(), np.abs(V[-1] - stand).max()) > 0.12:
					errors.append("Startle: does not start and end in the standing pose")
				if self.START_AIR and max(lows) < self.START_AIR:
					errors.append(f"Startle: never leaves the ground ({max(lows):.2f})")
			if clip == "Graze" and self.SNOUT_Y is not None:
				z = [c[rest[:, 1] > self.SNOUT_Y][:, 2].min() for c in V]
				note = f", snout {min(z):.2f} to {max(z):.2f} above the ground"
				if min(z) > self.SNOUT_MAX:
					errors.append(f"Graze: the snout stays {min(z):.2f} above the ground")
			step = max(float(np.abs(b - a).max()) for a, b in zip(V, V[1:]))
			print(f"{self.SPECIES} {clip}: lowest point {min(lows):.3f} to {max(lows):.3f}, fastest vertex {step:.2f} a frame{note}", flush=True)

	# -- pictures --
	def view(self, name):
		lo, hi = np.array(self.LO), np.array(self.HI)
		c, L = (lo + hi) / 2, float(max(hi[1] - lo[1], (hi[2] - lo[2]) * 1.25))
		c[2] = min(c[2], hi[2] * 0.45)
		d = dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35))[name]
		return camera(tuple(c + unit(d) * L * 1.3), tuple(c), lens=42)

	def eye_view(self, arm=None):
		e = self.eyes["R"]
		mid = (self.eyes["R"]["c"] + self.eyes["L"]["c"]) / 2
		far = self.EYE["r"] * 22
		return camera(tuple(e["c"] + unit(e["f"] + np.array([0, 0.9, 0.12])) * far), tuple(e["c"] * 0.6 + mid * 0.4), lens=55)

	def head_view(self, name):
		"""Close to the head: "head_side", "head_q" or "head_front"."""
		mid = (self.eyes["R"]["c"] + self.eyes["L"]["c"]) / 2 + np.array(self.HEAD_LOOK[:3])
		d = dict(head_side=(1, 0.05, 0.08), head_q=(0.75, 0.75, 0.2), head_front=(0.02, 1, 0.08))[name]
		return camera(tuple(mid + unit(d) * self.HEAD_LOOK[3] * 3.2), tuple(mid), lens=100)

	HEAD_LOOK = (0, 0, -0.1, 1.7)  # from between the eyes to the middle of the close-up, and how much of the animal it shows

	def sheet(self, shots, w, h, cols, out, poser):
		"""shots: (view name or None for the eyes, clip, frame)."""
		tiles = []
		sc = bpy.context.scene
		sc.render.resolution_x, sc.render.resolution_y = w, h
		for i, (view, clip, f) in enumerate(shots):
			poser(clip, f)
			self.eye_view() if view is None else self.head_view(view) if view.startswith("head") else self.view(view)
			p = f"/tmp/z6_{self.SPECIES}_{os.getpid()}_{i}.png"
			render(p)
			tiles.append(p)
		grid_tiles(tiles, w, h, cols, out)
		for p in tiles:
			os.remove(p)

	ACTION = (("Startle", (5, 10, 13, 17, 23), "side"), ("Flee", (0, 2, 5, 7, 9), "side"), ("Struggle", (3, 7, 12, 16, 20), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	def previews(self):
		low = self.SPECIES.lower()
		out = lambda s: os.path.join(OUT_PREV, f"{low}_{s}.png")
		files = [os.path.join(OUT_ANIMALS, f"{self.SPECIES}_{v}.glb") for v in self.VARIANTS]
		L, W, H = self.HI[1] - self.LO[1], self.HI[0] - self.LO[0], self.HI[2]
		render_setup((1600, 640), 16)
		gap = (L * 0.55 + W * 0.85) * 1.02
		mid = (len(files) - 1) / 2
		for i, p in enumerate(files):
			self.load(p, ((i - mid) * gap, 0, 0), -122)
		D = gap * len(files) * 1.2
		camera((0, -D, H * 0.5 + D * 0.17), (0, 0, H * 0.42), lens=43)
		render(out("lineup"))
		render_setup((900, 500), 12)
		self.load(files[0], (0, 0, 0), 0)
		capsule_player(0.0, self.HI[1] + 0.7)
		D = max(L + 2, 8)
		camera((D * 1.5, 0.8, 3), (0, 0.8, 2.1), lens=40)
		render(out("scale"))
		render_setup((320, 240), 10)
		arm, acts = self.load(files[0], (0, 0, 0), 0)

		def poser(clip, f):
			for pb in arm.pose.bones:  # Squint keys only the lids: the rest stands
				pb.matrix_basis = Matrix.Identity(4)
			pose_at(arm, acts[clip], f)
		quarter = lambda clip: [int(self.CLIPS[clip] * k / 4) for k in range(4)]
		self.sheet([("side", c, f) for c in ("Walk", "Run", "Graze", "Idle") for f in quarter(c)], 320, 240, 4, out("motion"), poser)
		self.sheet([(v, c, f) for c, fs, v in self.ACTION for f in fs], 320, 240, 5, out("action"), poser)
		self.sheet([(None, "Squint", f) for f in (0, 15, 48)], 480, 360, 3, out("squint"), poser)
		render_setup((640, 560), 16)
		arm, acts = self.load(files[0], (0, 0, 0), 0)
		self.sheet([(v, "Idle", 0) for v in ("head_side", "head_q", "head_front")], 640, 560, 3, out("closeup"), poser)

	def load(self, path, loc, yaw):
		before, had = set(bpy.data.objects), set(bpy.data.actions)
		bpy.ops.import_scene.gltf(filepath=path)
		new = [o for o in bpy.data.objects if o not in before]
		arm = next(o for o in new if o.type == "ARMATURE")
		if hasattr(self, "coat"):
			for m in {m for o in new if o.type == "MESH" for m in o.data.materials if m}:
				fur_locks.cull(m)
		top = arm
		while top.parent is not None:
			top = top.parent
		top.location = loc
		top.rotation_mode = "XYZ"
		top.rotation_euler = (0, 0, math.radians(yaw))
		acts = {}
		for a in bpy.data.actions:
			base = a.name.split("|")[0].split(".")[0]
			for c in self.CLIPS:
				if a not in had and (base == c or base.startswith(c + "_")):
					acts[c] = a
		if arm.animation_data:
			arm.animation_data.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		return arm, acts

	def draft(self, args):
		"""Quick look, nothing exported. --variant X, --clips Walk,Run (or none), --frames 6"""
		opt = lambda k, d: args[args.index(k) + 1] if k in args else d
		out = f"/tmp/z6/{self.SPECIES}"
		variants = opt("--variant", self.VARIANTS[0]).split(",")
		self.build(variants, out)
		print("\n".join(self.luau()))
		setup_render((420, 315), 8)

		def poser(clip, f):
			b = self.pose(clip, f)
			for pb in self.arm.pose.bones:
				pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))
		at, axis, r = self.neck_ring
		bpy.ops.mesh.primitive_torus_add(location=tuple(at), rotation=Vector(axis).to_track_quat("Z", "Y").to_euler(), major_radius=r, minor_radius=0.04)
		ring = bpy.context.object
		for v in variants:
			self.mat.node_tree.nodes["Tex"].image = bpy.data.images.load(self.tex[v], check_existing=True)
			ring.hide_render = v != variants[-1]
			self.sheet([(w, "Idle", 0) for w in ("side", "q", "front", "back", "top")] + [(None, "Idle", 0), (None, "Squint", 14), (None, "Squint", 48)],
				420, 315, 4, f"{out}/turn_{v}.png", poser)
			self.sheet([(w, "Idle", 0) for w in ("head_side", "head_q", "head_front")], 560, 500, 3, f"{out}/head_{v}.png", poser)
		ring.hide_render = True
		clips = [c for c in opt("--clips", "").split(",") if c]
		n = int(opt("--frames", "6"))
		shots = [("q" if c in ("Struggle", "Exhausted") else "side", c, round(self.CLIPS[c] * k / n)) for c in clips for k in range(n)]
		for c in clips:
			lows = []
			for f in range(self.CLIPS[c] + 1):
				poser(c, f)
				bpy.context.view_layer.update()
				lows.append(eval_verts(self.ob)[:, 2].min())
			print(f"{c}: lowest point {min(lows):+.2f} (frame {int(np.argmin(lows))}) to {max(lows):+.2f} (frame {int(np.argmax(lows))})")
		if shots:
			self.sheet(shots, 300, 225, n, f"{out}/clips.png", poser)
		print("drafts in", out)


def main(cls):
	args = sys.argv[1:]
	if "--draft" in args:
		os.makedirs(f"/tmp/z6/{cls.SPECIES}", exist_ok=True)
		cls(1.5).draft(args)
		return
	a = cls()
	if "--preview-only" not in args:
		a.build(a.VARIANTS, OUT_TEX)
		fields = a.luau()
		a.verify(a.export_all())
		print("\nAnimals.SPECIES." + a.SPECIES + ":\n\t" + "\n\t".join(fields))
	if "--preview" in args or "--preview-only" in args:
		a.previews()
