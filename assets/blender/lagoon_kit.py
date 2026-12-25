"""Shared kit for the Zone 5 (Lost Lagoon) animals: flamingo.py, macaque.py, giant_tortoise.py, crocodile.py, hippo.py.

Not run on its own. It adds to the two engines the farm animals already use
(the quadruped kit in rabbit.py, the long-necked bird engine in ostrich.py):

  * Eyes. Clean eyeballs instead of eyes painted on the skin, and real eyelids: four bones under Head
    (LidL, LidR, LidLowL, LidLowR), each turning a curved shell over its eyeball. All clips blink, droop or
    scrunch them (`lid_curve`), and the extra clip `Squint` (48 frames: the lids close slowly over frames 0 to
    30 into an angry squint and hold) keys ONLY the lid bones, so the game can play it on top of Idle.
  * Neck. The ring where the rope sits is measured on the finished mesh, in Head-bone space at size 1.
  * Export, checks and previews, the same for all five.

A four-legged species subclasses `Quad` and calls `run_quad(cls())`. The flamingo passes an ostrich.py config
to `run_bird(cfg)`. Command line of every species script:

    python assets/blender/<species>.py --draft            # one model in /tmp/lagoon/<Species>, checks and previews there
    python assets/blender/<species>.py --draft --only=lineup,face   # ...only these previews
    python assets/blender/<species>.py --preview          # the real thing: assets/Animals, Clips, textures, previews
    python assets/blender/<species>.py --preview-only     # previews again from the exported files
Previews: lineup, motion, action, scale, face, views (views only with --draft). Drafts use a quick software
renderer; add --cycles to see one as the final previews are rendered.
At the end it prints the species' `eyes` and `neck` lines for src/shared/Animals.luau.
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys
from types import SimpleNamespace

import bpy  # noqa: I001  (bpy must come before bmesh)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fur_locks  # noqa: E402
import lagoon_skin  # noqa: E402
import name_animal_roots  # noqa: E402
import rabbit as kit  # noqa: E402
from rabbit import FPS, SIDES, mix, pulse, rgb, smoothstep, spline  # noqa: E402

# The engines have eyelids of their own by now. These five keep the ones below, so the engines' are switched off:
# no clip is special to them, and every bone may be keyed (Idle blinks, Exhausted droops; the game plays Squint
# over them at a higher priority). check_files() does the lid checks instead.
kit.SQUINT, kit.LID_NAMES = None, ()

TAU = 2 * math.pi
LIDS = ("LidL", "LidR", "LidLowL", "LidLowR")
CLIPS = ("Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted", "Squint")
SQUINT_FRAMES = 48
SQUINT = (0.74, 0.5, 13.0)  # upper lid, lower lid (0 open, 1 closed), degrees the brow end drops
EYE_SEG, EYE_RINGS = 14, 6
EYE_SPAN = 112  # degrees of the eyeball that are modelled, from the middle of the iris


# ---------------------------------------------------------------------------
# Eyes and lids
# ---------------------------------------------------------------------------

class Eye:
	"""One eyeball. `c` centre, `r` radius, `gaze` the way the iris looks (all in studs). `open_up` / `open_low`:
	degrees from the gaze to the edge of the upper / lower lid when the eye is open."""

	def __init__(self, side, c, r, gaze, open_up=46.0, open_low=40.0):
		self.side = side
		self.c = np.asarray(c, float)
		self.r = float(r)
		self.g = np.asarray(gaze, float) / np.linalg.norm(gaze)
		up = np.array([0.0, 0.0, 1.0])
		self.u = up - self.g * (up @ self.g)
		self.u /= np.linalg.norm(self.u)
		self.h = np.cross(self.g, self.u)  # turning about h takes the gaze up
		self.f = self.h if self.h[1] >= 0 else -self.h  # along the lids, towards the nose
		self.open_up, self.open_low = open_up, open_low

	def at(self, a, b, k):
		"""Point on the sphere k*r: `a` degrees up from the gaze, `b` degrees along the lid."""
		a, b = math.radians(a), math.radians(b)
		return self.c + k * self.r * (math.sin(b) * self.h + math.cos(b) * (math.cos(a) * self.g + math.sin(a) * self.u))

	def bones(self):
		s = self.side
		tip = tuple(self.c + self.g * self.r * 1.25)
		c = tuple(self.c)
		return {f"Lid{s}": (c, tip, "Head"), f"LidLow{s}": (c, tip, "Head")}

	def turns(self, up, low, roll):
		"""World rotations of the two lids; 0 open, 1 closed, below 0 wider."""
		q_up = Matrix.Rotation(math.radians(-up * (self.open_up + 5)), 3, Vector(self.h))
		q_low = Matrix.Rotation(math.radians(low * (self.open_low - 5)), 3, Vector(self.h))
		sign = -1.0 if np.cross(self.g, self.f) @ self.u > 0 else 1.0
		tilt = Matrix.Rotation(math.radians(sign * roll), 3, Vector(self.g))
		return {f"Lid{self.side}": tilt @ q_up, f"LidLow{self.side}": Matrix.Rotation(math.radians(sign * roll * 0.3), 3, Vector(self.g)) @ q_low}


def eye_pair(c, r, gaze, open_up=46.0, open_low=40.0):
	"""Both eyes from the right one (x > 0)."""
	m = np.array([-1.0, 1.0, 1.0])
	c, gaze = np.asarray(c, float), np.asarray(gaze, float)
	return [Eye("L", c * m, r, gaze * m, open_up, open_low), Eye("R", c, r, gaze, open_up, open_low)]


def seat_eye(sdf, origin, direction, r, out=0.45, gaze=None, far=2.0):
	"""Centre for an eyeball of radius r that sticks `out` (share of r) out of the skin: marches from `origin`
	(inside the head) along `direction` to the surface of `sdf` (P -> distance)."""
	d = np.asarray(direction, float)
	d = d / np.linalg.norm(d)
	ts = np.linspace(0, far, 2001)
	P = np.asarray(origin, float) + ts[:, None] * d
	i = int(np.argmax(sdf(P) > 0))
	g = d if gaze is None else np.asarray(gaze, float) / np.linalg.norm(gaze)
	return P[i] - g * r * (1 - out)


def squint_amounts(eye, cover_up=0.6, cover_low=0.17, roll=18.0):
	"""SQUINT-style (upper, lower, roll) for this eye's opening, so that at the hold the upper lid covers `cover_up`
	and the lower lid `cover_low` of the open eye's height (measured up the eye through the middle of the iris)."""
	ou, ol = math.radians(eye.open_up), math.radians(eye.open_low)
	H = math.sin(ou) + math.sin(ol)
	a_up = math.asin(max(-1.0, min(1.0, math.sin(ou) - cover_up * H)))  # where the upper edge ends, up from the gaze
	a_low = math.asin(max(-1.0, min(1.0, math.sin(ol) - cover_low * H)))  # ...the lower edge, down from the gaze
	return (ou - a_up) / math.radians(eye.open_up + 5), (ol - a_low) / math.radians(eye.open_low - 5), roll


def lid_curve(clip, t, squint=None):
	"""(upper, lower, roll) of the lids at t (0..1) of a clip. 0 open, 1 closed. squint: the Squint hold, if not SQUINT."""
	blink = lambda *cs: min(1.0, sum(pulse(t, c, 0.035) for c in cs))
	if clip == "Idle":
		b = blink(0.17, 0.62)
		return b, 0.7 * b, 0.0
	if clip == "Graze":
		b = blink(0.24, 0.7)
		return 0.12 + 0.88 * b, 0.05 + 0.65 * b, 0.0
	if clip == "Startle":
		k = spline(t, [(0, 0), (0.08, 0.5), (0.18, -0.3), (0.6, -0.3), (0.72, 0.8), (0.8, 0.0), (1, 0)])
		return k, 0.7 * k, 0.0
	if clip == "Flee":
		return -0.2, -0.1, 0.0
	if clip == "Struggle":
		k = 0.42 + 0.3 * math.sin(TAU * t * 2)
		return k, 0.8 * k, 10.0
	if clip == "Exhausted":
		k = min(1.0, 0.5 + 0.06 * math.sin(TAU * t * 4) + 0.5 * pulse(t, 0.3, 0.09) + 0.5 * pulse(t, 0.78, 0.07))
		return k, 0.45 * k, -7.0
	if clip == "Squint":
		k = smoothstep(0.0, 30.0 / SQUINT_FRAMES, np.array(t)).item()
		q = squint or SQUINT
		return q[0] * k, q[1] * k, q[2] * k
	return 0.0, 0.0, 0.0


def eye_geometry(eye):
	"""[(kind, bone, verts, faces, uvs per vertex in studs)]: the eyeball's front and the two lid shells."""
	out = []
	# Eyeball: rings round the gaze, flat UV disc.
	V, U, F = [tuple(eye.at(0, 0, 1.0))], [(0.0, 0.0)], []
	for i in range(1, EYE_RINGS + 1):
		th = math.radians(EYE_SPAN) * i / EYE_RINGS
		for j in range(EYE_SEG):
			a = TAU * j / EYE_SEG
			d = math.cos(th) * eye.g + math.sin(th) * (math.cos(a) * eye.h + math.sin(a) * eye.u)
			V.append(tuple(eye.c + eye.r * d))
			U.append((eye.r * th * math.cos(a), eye.r * th * math.sin(a)))
	at = lambda i, j: 0 if i == 0 else 1 + (i - 1) * EYE_SEG + j % EYE_SEG
	for j in range(EYE_SEG):
		F.append((0, at(1, j), at(1, j + 1)))
		for i in range(1, EYE_RINGS):
			F.append((at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)))
	out.append(("eye", "Head", V, F, U))
	# Lids: a shell just over the eyeball from the open edge back into the head, with a turned-in lip.
	mesh = getattr(eye, "lid_mesh", None)
	for bone, a0, a1 in ((f"Lid{eye.side}", eye.open_up, eye.open_up + 105), (f"LidLow{eye.side}", -eye.open_low, -eye.open_low - 95)):
		k_out = 1.115 if bone[3:6] != "Low" else 1.095
		if mesh is None:
			bs = np.linspace(-86, 86, 10)
			rows = [(a0, 0.985), (a0, k_out)] + [(a0 + (a1 - a0) * q, k_out) for q in (0.25, 0.5, 0.75, 1.0)]
		else:  # finer along the edge (denser in the middle, where it crosses the eye), rows packed towards the edge
			n, qs = mesh["low" if bone[3:6] == "Low" else "up"]
			x = np.linspace(-1, 1, n)
			bs = 86 * np.sign(x) * np.abs(x) ** 1.25
			rows = [(a0, 0.985), (a0, k_out)] + [(a0 + (a1 - a0) * q, k_out) for q in qs]
		V, U, F = [], [], []
		run = 0.0
		for ri, (a, k) in enumerate(rows):
			if ri:
				run += eye.r * (0.14 if ri == 1 else math.radians(abs(a - rows[ri - 1][0])))
			for b in bs:
				V.append(tuple(eye.at(a, b, k)))
				U.append((eye.r * math.radians(b) * 0.9, run))
		n = len(bs)
		for i in range(len(rows) - 1):
			for j in range(n - 1):
				F.append((i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j))
		out.append(("lid", bone, V, F, U))
	return out


def lid_cols(eye, bone):
	"""Vertices along a lid's edge (eye_geometry)."""
	mesh = getattr(eye, "lid_mesh", None)
	return 10 if mesh is None else mesh["low" if bone[3:6] == "Low" else "up"][0]


def add_eyes(ob, eyes, density=2.4):
	"""Appends eyeballs and lids to the finished, unwrapped body mesh and repacks its UVs.
	Returns (number of body vertices, {bone: vertex ids}, {kind: vertex ids})."""
	me = ob.data
	n0 = len(me.vertices)
	me.calc_loop_triangles()
	uvd = me.uv_layers.active.data
	area3, area2 = 0.0, 0.0
	for tri in me.loop_triangles:
		a, b, c = [uvd[i].uv for i in tri.loops]
		area2 += abs((b - a).cross(c - a)) / 2
		area3 += tri.area
	scale = math.sqrt(area2 / area3) * density
	bm = bmesh.new()
	bm.from_mesh(me)
	uvl = bm.loops.layers.uv.active
	by_bone, by_kind = {}, {}
	at, slot = n0, 0
	for eye in eyes:
		for kind, bone, V, F, U in eye_geometry(eye):
			vs = [bm.verts.new(v) for v in V]
			mid = Vector(eye.c)
			for f in F:
				p = [vs[i] for i in f]
				nrm = (p[1].co - p[0].co).cross(p[2].co - p[0].co)
				cen = sum((v.co for v in p), Vector()) / len(p)
				lip = kind == "lid" and max(f) < 2 * lid_cols(eye, bone)
				want = cen - mid
				if lip:  # the lip faces the way the lid closes
					want = Vector(eye.g) - want.normalized() * want.normalized().dot(Vector(eye.g))
				ids = list(f)
				if nrm.dot(want) < 0:
					ids.reverse()
				face = bm.faces.new([vs[i] for i in ids])
				face.smooth = True
				for loop, i in zip(face.loops, ids):
					loop[uvl].uv = (U[i][0] * scale + 3.0 * slot, U[i][1] * scale + 5.0)
			ids = list(range(at, at + len(V)))
			at += len(V)
			slot += 1
			by_bone.setdefault(bone, []).extend(ids)
			by_kind.setdefault(kind, []).extend(ids)
	bm.to_mesh(me)
	bm.free()
	bpy.ops.object.select_all(action="DESELECT")
	ob.select_set(True)
	bpy.context.view_layer.objects.active = ob
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.select_all(action="SELECT")
	bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
	bpy.ops.object.mode_set(mode="OBJECT")
	return n0, by_bone, by_kind


def weight_eyes(ob, by_bone):
	for bone, ids in by_bone.items():
		for g in ob.vertex_groups:
			g.remove(ids)
		(ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)).add(ids, 1.0, "REPLACE")


def rasterize(me, S, keep=None):
	"""Per texel: rest position, normal, mask. `keep(vertex ids of a triangle)` picks the triangles."""
	me.calc_loop_triangles()
	uvd = me.uv_layers.active.data
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	P, N, M = np.zeros((S, S, 3)), np.zeros((S, S, 3)), np.zeros((S, S), bool)
	for tri in me.loop_triangles:
		vi = list(tri.vertices)
		if keep and not keep(vi):
			continue
		a, b, c = q = np.array([uvd[li].uv[:] for li in tri.loops]) * S - 0.5
		v0, v1 = b - a, c - a
		den = v0[0] * v1[1] - v1[0] * v0[1]
		if abs(den) < 1e-12:
			continue
		x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
		x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, S - 1)
		xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
		px = np.stack([xs.ravel(), ys.ravel()], 1)
		d = px - a
		l1 = (d[:, 0] * v1[1] - v1[0] * d[:, 1]) / den
		l2 = (v0[0] * d[:, 1] - d[:, 0] * v0[1]) / den
		L = np.stack([1 - l1 - l2, l1, l2], 1)
		ok = (L > -0.02).all(1)
		pi = px[ok]
		P[pi[:, 1], pi[:, 0]] = L[ok] @ co[vi]
		N[pi[:, 1], pi[:, 0]] = L[ok] @ vn[vi]
		M[pi[:, 1], pi[:, 0]] = True
	N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
	return P, N, M


def paint_eyeball(eye, P, look):
	"""look: iris, pupil (0-255 colours), white (the eyeball round the iris), iris_r, pupil_r (share of r),
	shape "round", "slit" (upright, crocodile) or "bar" (lying).
	Opt-in, for eyes that must show their whites (the staredown squint): sclera, a light colour for the eyeball round
	the iris (shaded under the upper lid and towards the corners, so it isn't flat); iris_at, (along the lids towards
	the nose, up) in eye radii, to move the iris off the middle; iris_w, the iris' width as a share of its height
	(below 1 it leaves white at the corners rather than all round). Without them the eye paints as before."""
	d = (P - eye.c) / eye.r
	f, u, g = d @ eye.f, d @ eye.u, d @ eye.g
	iris, pupil, white = (rgb(*look.get(k, v)) for k, v in (("iris", (96, 60, 38)), ("pupil", (26, 20, 22)), ("white", (52, 38, 34))))
	ir, pr = look.get("iris_r", 0.8), look.get("pupil_r", 0.5)
	col = np.tile(white, (len(P), 1))
	if "sclera" in look:
		fu = np.hypot(f, u)
		fo, uo = look.get("iris_at", (0.0, 0.0))
		f, u = f - fo, u - uo
		s = rgb(*look["sclera"])
		dim = 1 - 0.13 * smoothstep(0.0, 0.7, u + uo) - 0.1 * smoothstep(0.45, 0.9, fu)  # lid shadow above, rounding off
		col = np.clip(s[None, :] * dim[:, None], 0, 1)
		col = mix(col, white, smoothstep(0.98, 1.12, np.where(g > 0, fu, 2 - fu)))  # the old dark colour deep in the socket
	iw = look.get("iris_w", 1.0)
	rho = np.where(g > 0, np.hypot(f / iw, u), 2 - np.hypot(f / iw, u))
	ring = smoothstep(ir + 0.05, ir - 0.05, rho)
	shade = iris * (0.72 + 0.5 * smoothstep(0.6, -0.7, u))[:, None]  # lighter at the bottom, where light gathers
	col = mix(col, np.clip(shade, 0, 1), ring)
	col = mix(col, iris * 0.45, smoothstep(ir - 0.16, ir - 0.02, rho) * ring * 0.7)
	wide = {"round": (1, 1), "slit": (0.3, 1.25), "bar": (1.35, 0.42)}[look.get("shape", "round")]
	col = mix(col, pupil, smoothstep(1.1, 0.9, np.hypot(f / wide[0], u / wide[1]) / pr))
	col = mix(col, rgb(255, 253, 248), smoothstep(1.15, 0.8, np.hypot(f - 0.24, u - 0.33) / 0.17) * (g > 0))
	col = mix(col, rgb(255, 253, 248), 0.5 * smoothstep(1.2, 0.7, np.hypot(f + 0.3, u + 0.32) / 0.09) * (g > 0))
	return col


def paint_lid(eye, P, N, colour, lash=(9.0, 4.0), top=None, under=None, depth=(0.03, 0.12), blend=None, lip_k=True):
	"""The skin colour, lit from above, with a dark lash line at the edge. lash: degrees from the free edge where the
	line starts / is full. top: a colour for the part of the upper lid that is under the skin at rest (under: (P,
	directions) -> how far out along them the skin is, 0 where it isn't; depth: from how deep to how deep, in eye
	radii, it turns to `top`), so the lid stands out from the skin and the eye as it comes down, while the eye looks
	just as before at rest. blend: (from, to) degrees from the free edge instead, where `under` can't tell (a lid
	tucked under a brow rather than under the skin). lip_k: also darken by nearness to the eyeball, which marks the
	lip but also the middle of big flat lid faces, where the shell sags towards the eye (dark streaks); False leaves
	the lip to the lash line alone, which covers it anyway."""
	d = P - eye.c
	k = np.linalg.norm(d, axis=1) / eye.r
	a = np.degrees(np.arctan2(d @ eye.u, d @ eye.g))
	edge = np.where(a > 0, a - eye.open_up, -a - eye.open_low)
	base = np.tile(rgb(*colour), (len(P), 1))
	if top is not None and blend is not None:
		w = smoothstep(blend[0], blend[1], edge) * (a > 0) * smoothstep(1.06, 1.1, k)
		base = mix(base, np.tile(rgb(*top), (len(P), 1)), w)
	elif top is not None and under is not None:
		w = smoothstep(depth[0], depth[1], under(P, d / np.linalg.norm(d, axis=1, keepdims=True), 0.6 * eye.r) / eye.r) * (a > 0) * smoothstep(1.06, 1.1, k)
		base = mix(base, np.tile(rgb(*top), (len(P), 1)), w)
	col = base * (0.93 + 0.1 * smoothstep(-0.4, 0.8, N[:, 2]))[:, None]
	line = smoothstep(lash[0], lash[1], edge)
	if lip_k:
		line = np.maximum(line, smoothstep(1.07, 1.03, k))
	return mix(col, rgb(*colour) * 0.32, 0.85 * line)


def skin_depth(me, n0):
	"""(P, unit directions) -> how far along each direction the body's skin (vertices below n0) is, 0 if it isn't
	within reach: how deep under the skin each point of a lid is at rest."""
	from mathutils.bvhtree import BVHTree
	me.calc_loop_triangles()
	co = [v.co.copy() for v in me.vertices]
	tris = [tuple(t.vertices) for t in me.loop_triangles if max(t.vertices) < n0]
	bvh = BVHTree.FromPolygons(co, tris)

	def depth(P, D, far=1.0):
		out = np.zeros(len(P))
		for i, (p, d) in enumerate(zip(P, D)):
			hit = bvh.ray_cast(Vector(p), Vector(d), far)
			if hit[0] is not None:
				out[i] = hit[3]
		return out
	return depth


def overlay_eyes(img, body_mask, me, eyes, by_kind, n0, look, lid_colour, **lid):
	"""Paints the texels of the eyeballs and lids into a finished body texture (rows bottom-up)."""
	S = img.shape[0]
	out, done = img.copy(), body_mask.copy()
	new = np.zeros_like(done)
	is_eye = np.zeros(len(me.vertices), bool)
	is_eye[by_kind["eye"]] = True
	co = np.array([v.co[:] for v in me.vertices])
	for eye in eyes:
		mine = np.linalg.norm(co - eye.c, axis=1) < eye.r * 1.3
		mine[:n0] = False
		for kind in ("eye", "lid"):
			P, N, M = rasterize(me, S, lambda vi: mine[vi[0]] and is_eye[vi[0]] == (kind == "eye"))
			if M.any():
				out[M] = paint_eyeball(eye, P[M], look) if kind == "eye" else paint_lid(eye, P[M], N[M], lid_colour, **lid)
				new |= M
	for _ in range(3):  # bleed a little so no seam shows
		acc, cnt = np.zeros_like(out), np.zeros((S, S))
		for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
			m = np.roll(np.roll(new, dy, 0), dx, 1)
			acc += np.roll(np.roll(out, dy, 0), dx, 1) * m[..., None]
			cnt += m
		edge = ~new & ~done & (cnt > 0)
		out[edge] = acc[edge] / cnt[edge][:, None]
		new |= edge
	return np.clip(out, 0, 1)


# ---------------------------------------------------------------------------
# Numbers for the game (Animals.luau)
# ---------------------------------------------------------------------------

def section(me, n0, at, axis, reach):
	"""Points where the body's edges cross the plane through `at` across `axis`, within `reach` of it."""
	at, axis = np.asarray(at, float), np.asarray(axis, float) / np.linalg.norm(axis)
	co = np.array([v.co[:] for v in me.vertices])
	E = np.array([e.vertices[:] for e in me.edges if max(e.vertices) < n0])
	a, b = co[E[:, 0]], co[E[:, 1]]
	da, db = (a - at) @ axis, (b - at) @ axis
	m = (da < 0) != (db < 0)
	t = (da[m] / (da[m] - db[m]))[:, None]
	P = a[m] + (b[m] - a[m]) * t
	return P[np.linalg.norm(P - at, axis=1) < reach]


def game_data(species, ob, arm, eyes, neck, n0):
	"""eyes and neck in the Head bone's own frame at rest. neck = dict(at, axis, reach) in studs."""
	head = np.array(arm.data.bones["Head"].matrix_local)
	inv = np.linalg.inv(head)
	loc = lambda p: (inv @ np.append(p, 1.0))[:3]
	rel = lambda p: np.array([p[0] - head[0, 3], p[2] - head[2, 3], -(p[1] - head[1, 3])])
	axis = np.asarray(neck["axis"], float) / np.linalg.norm(neck["axis"])
	P = section(ob.data, n0, neck["at"], axis, neck["reach"])
	assert len(P) > 8, "the neck plane misses the mesh"
	centre = (P.max(0) + P.min(0)) / 2
	centre[0] = 0.0
	centre -= axis * ((centre - np.asarray(neck["at"])) @ axis)
	dist = np.linalg.norm(P - centre, axis=1)
	radius = float(dist.max() * 1.03)  # clears the skin all the way round, like the other species
	turn = lambda v: np.array([v[0], v[2], -v[1]])
	data = dict(species=species,
		eyes=dict(left=loc(eyes[0].c), right=loc(eyes[1].c), radius=eyes[0].r, restLeft=rel(eyes[0].c), restRight=rel(eyes[1].c)),
		neck=dict(centre=loc(centre), axis=inv[:3, :3] @ axis, radius=radius, noose=radius * 1.1, restCentre=rel(centre), restAxis=turn(axis)))
	num = lambda v: f"{round(float(v), 3) + 0:g}"
	vec = lambda v: "Vector3.new(" + ", ".join(num(q) for q in v) + ")"
	e, k = data["eyes"], data["neck"]
	return "\n".join((
		f"-- {species}, for Animals.SPECIES",
		f"eyes = {{ left = {vec(e['left'])}, right = {vec(e['right'])}, radius = {num(e['radius'])}, restLeft = {vec(e['restLeft'])}, restRight = {vec(e['restRight'])} }},",
		f"neck = {{ centre = {vec(k['centre'])}, axis = {vec(k['axis'])}, radius = {num(k['radius'])}, noose = {num(k['noose'])}, restCentre = {vec(k['restCentre'])}, restAxis = {vec(k['restAxis'])} }},"))


# ---------------------------------------------------------------------------
# Output folders, export, checks
# ---------------------------------------------------------------------------

class Out:
	def __init__(self, species, draft):
		self.species, self.draft = species, draft
		base = f"/tmp/lagoon/{species}"
		self.animals = base if draft else kit.OUT_ANIMALS
		self.clips = os.path.join(self.animals, "Clips")
		self.tex = base if draft else kit.OUT_TEX
		self.prev = base if draft else kit.OUT_PREV
		for d in (self.animals, self.clips, self.tex, self.prev, "/tmp/lagoon/tiles"):
			os.makedirs(d, exist_ok=True)

	def variant(self, v):
		return os.path.join(self.animals, f"{self.species}_{v}.glb")

	def clip(self, c):
		return os.path.join(self.clips, f"{self.species}_{c}.glb")


def export(path, arm, ob, squint=False):
	bpy.ops.object.select_all(action="DESELECT")
	arm.select_set(True)
	ob.select_set(True)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
		export_skins=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
		export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO", export_normals=True, export_texcoords=True,
		export_optimize_animation_size=squint, export_optimize_animation_keep_anim_armature=not squint)
	name_animal_roots.rename(path)
	return path


def glb_json(path):
	data = open(path, "rb").read()
	return json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])


def check_files(species, paths):
	"""What the engines' own checks don't cover: root names, lid bones, and that Squint moves nothing but the lids."""
	bad = []
	for path in paths:
		js = glb_json(path)
		name = os.path.splitext(os.path.basename(path))[0]
		scene = js["scenes"][js.get("scene", 0)]
		roots = [js["nodes"][i]["name"] for i in scene["nodes"]]
		if roots != [name] or scene.get("name") != name:
			bad.append(f"{name}: root {roots}, scene {scene.get('name')}")
		bones = {js["nodes"][j]["name"] for j in js["skins"][0]["joints"]}
		if not set(LIDS) <= bones:
			bad.append(f"{name}: no lid bones")
		if name == f"{species}_Squint":
			moved = {js["nodes"][c["target"]["node"]]["name"] for c in js["animations"][0]["channels"]}
			if moved != set(LIDS):
				bad.append(f"{name}: keys {sorted(moved)}")
	print("file checks: " + ("; ".join(bad) if bad else f"{len(paths)} files named after themselves, with lids; Squint keys only the lids"))
	return bad


# ---------------------------------------------------------------------------
# A quick software renderer for drafts (Cycles takes seconds a frame without a GPU, this a fraction of one)
# ---------------------------------------------------------------------------

SUN = np.array([0.42, -0.5, 0.76]) / np.linalg.norm([0.42, -0.5, 0.76])
_pixels = {}


def scene_triangles():
	"""World positions (T, 3, 3), normals, uvs and texture of every visible mesh but the ground."""
	dg = bpy.context.evaluated_depsgraph_get()
	out = []
	for ob in bpy.context.scene.objects:
		if ob.type != "MESH" or ob.name.startswith(("Ground", "Icosphere")) or ob.hide_render:  # the importer adds an Icosphere
			continue
		ev = ob.evaluated_get(dg)
		me = ev.to_mesh()
		me.calc_loop_triangles()
		M = np.array(ev.matrix_world)
		n = len(me.loop_triangles)
		vi, li = np.empty(n * 3, int), np.empty(n * 3, int)
		me.loop_triangles.foreach_get("vertices", vi)
		me.loop_triangles.foreach_get("loops", li)
		co, no = np.empty(len(me.vertices) * 3), np.empty(len(me.loops) * 3)
		me.vertices.foreach_get("co", co)
		me.corner_normals.foreach_get("vector", no)
		co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
		no = no.reshape(-1, 3) @ np.linalg.inv(M[:3, :3])
		no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
		uv, tex = np.zeros((n, 3, 2)), None
		mat = ob.active_material
		if mat and me.uv_layers.active:
			flat = np.empty(len(me.loops) * 2)
			me.uv_layers.active.data.foreach_get("uv", flat)
			uv = flat.reshape(-1, 2)[li].reshape(n, 3, 2)
			img = next((x.image for x in mat.node_tree.nodes if x.type == "TEX_IMAGE" and x.image), None)
			if img:
				key = (img.name, img.filepath, bpy.data.filepath, id(bpy.context.scene), n)
				if key not in _pixels:
					px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
					img.pixels.foreach_get(px)
					_pixels[key] = px.reshape(img.size[1], img.size[0], 4)[..., :3].copy()
				tex = _pixels[key]
		out.append((co[vi].reshape(n, 3, 3), no[li].reshape(n, 3, 3), uv, tex))
		ev.to_mesh_clear()
	return out


def soft_shot(path, cam, res):
	loc, target, lens = np.array(cam[0], float), np.array(cam[1], float), cam[2]
	w, h = res
	z = target - loc
	z /= np.linalg.norm(z)
	right = np.cross(z, [0, 1.0, 0] if abs(z[2]) > 0.99 else [0, 0, 1.0])
	right /= np.linalg.norm(right)
	up = np.cross(right, z)
	foc = lens / 36.0 * w

	def project(P):
		q = P - loc
		d = q @ z
		return np.stack([w / 2 + foc * (q @ right) / d, h / 2 + foc * (q @ up) / d], -1), d
	xs, ys = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
	rays = z + ((xs - w / 2) / foc)[..., None] * right + ((ys - h / 2) / foc)[..., None] * up
	img = np.where(rays[..., 2:3] < 0, np.array([0.56, 0.86, 0.48]), np.array([0.7, 0.83, 0.96]))
	depth = np.full((h, w), 1e9)

	def fill(tri2, inv_d, put):
		x0, y0 = np.maximum(np.floor(tri2.min(0)).astype(int), 0)
		x1, y1 = np.minimum(np.ceil(tri2.max(0)).astype(int), [w - 1, h - 1])
		if x1 < x0 or y1 < y0:
			return
		a, b, c = tri2
		den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
		if abs(den) < 1e-9:
			return
		px, py = xs[y0:y1 + 1, x0:x1 + 1] - a[0], ys[y0:y1 + 1, x0:x1 + 1] - a[1]
		l1 = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / den
		l2 = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / den
		l0 = 1 - l1 - l2
		ok = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
		if ok.any():
			put(slice(y0, y1 + 1), slice(x0, x1 + 1), ok, np.stack([l0[ok], l1[ok], l2[ok]], 1) * inv_d)
	sets = scene_triangles()
	shadow = np.zeros((h, w), bool)
	for P, _, _, _ in sets:
		flat = P - SUN * (P[..., 2:3] / SUN[2])
		S2, d = project(flat)

		def dark(sy, sx, ok, _):
			shadow[sy, sx] |= ok
		for i in np.nonzero(d.min(1) > 0.05)[0]:
			fill(S2[i], 1.0, dark)
	img[shadow & (rays[..., 2] < 0)] *= 0.72
	for P, N, UV, tex in sets:
		S2, d = project(P)
		face = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
		front = np.einsum("ij,ij->i", face, P[:, 0] - loc) < 0  # back faces are culled, as in Roblox
		light = 0.74 + 0.3 * np.clip(N @ SUN, 0, 1) + 0.12 * N[..., 2]
		for i in np.nonzero(front & (d.min(1) > 0.05))[0]:
			def put(sy, sx, ok, L, i=i):
				inv = L.sum(1)
				zz = 1.0 / inv
				D = depth[sy, sx]
				near = zz < D[ok]
				if not near.any():
					return
				ok2 = ok.copy()
				ok2[ok] = near
				W = L[near] * zz[near][:, None]
				D[ok2] = zz[near]
				if tex is None:
					col = np.tile([0.95, 0.75, 0.2], (len(W), 1))
				else:
					q = W @ UV[i]
					th, tw = tex.shape[:2]
					col = tex[np.clip((q[:, 1] * th).astype(int), 0, th - 1), np.clip((q[:, 0] * tw).astype(int), 0, tw - 1)]
				img[sy, sx][ok2] = np.clip(col * (W @ light[i])[:, None], 0, 1)
			fill(S2[i], 1.0 / d[i], put)
	save_png(np.clip(img, 0, 1), path, "shot")


def save_png(img, path, name):
	h, w = img.shape[:2]
	im = bpy.data.images.get(name)
	if im and tuple(im.size) != (w, h):
		bpy.data.images.remove(im)
		im = None
	im = im or bpy.data.images.new(name, w, h, alpha=False)
	im.pixels.foreach_set(np.concatenate([img, np.ones((h, w, 1))], -1).astype(np.float32).ravel())
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()


# ---------------------------------------------------------------------------
# Previews, all from the exported files
# ---------------------------------------------------------------------------

def load(path, loc=(0, 0, 0), yaw=0.0):
	before, acts0 = set(bpy.data.objects), set(bpy.data.actions)
	bpy.ops.import_scene.gltf(filepath=path)
	new = [o for o in bpy.data.objects if o not in before]
	arm = next(o for o in new if o.type == "ARMATURE")
	for m in {m for o in new if o.type == "MESH" for m in o.data.materials if m}:
		fur_locks.cull(m)
	top = arm
	while top.parent:
		top = top.parent
	top.location = loc
	top.rotation_mode = "XYZ"
	top.rotation_euler = (0, 0, math.radians(yaw))
	acts = {}
	for a in bpy.data.actions:
		if a not in acts0:
			base = a.name.split("|")[0].split(".")[0]
			acts.update({c: a for c in CLIPS if base == c or base.startswith(c + "_")})
	return arm, acts


def pose(arm, acts, clip, f):
	for b in arm.pose.bones:  # Squint only keys the lids: nothing may stay from the clip before
		b.matrix_basis.identity()
	kit.assign(arm, acts[clip])
	bpy.context.scene.frame_set(int(f))


def quick():
	return "--draft" in sys.argv and "--cycles" not in sys.argv


def stage(res, samples):
	kit.clear_scene()
	_pixels.clear()
	if not quick():
		kit.setup_render(res, samples)
		# Light from the sky is nearly white too (the "Background" node is the one the camera doesn't see).
		sky = bpy.context.scene.world.node_tree
		fill = sky.nodes["Background"].inputs["Color"]
		for link in list(fill.links):
			sky.links.remove(link)
		fill.default_value = (0.5, 0.52, 0.56, 1)
		# The camera sees green grass, the animal gets neutral light from it: no green tint on pale coats.
		nt = bpy.data.materials["Ground"].node_tree
		path, tone = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMix")
		tone.data_type = "RGBA"
		colour = [i for i in tone.inputs if i.type == "RGBA"]
		colour[0].default_value, colour[1].default_value = (0.3, 0.3, 0.27, 1), (0.2, 0.45, 0.07, 1)
		nt.links.new(path.outputs["Is Camera Ray"], tone.inputs[0])
		nt.links.new([o for o in tone.outputs if o.type == "RGBA"][0], nt.nodes["Principled BSDF"].inputs["Base Color"])


def shoot(path, cam, res):
	"""cam: (location, target, lens)."""
	if quick():
		soft_shot(path, cam, res)
		return
	for o in [o for o in bpy.data.objects if o.type == "CAMERA"]:
		bpy.data.objects.remove(o)
	kit.camera(*cam)
	kit.render(path)


LOOKS = (((1, 1.05, 0.3), "all", 2.3), ((1, 0.0, 0.06), "all", 2.1), ((0.85, 1, 0.2), "face", 3.4), ((0.0, 1, 0.12), "face", 3.4))


def previews(out, variants, view, which):
	"""view: size (biggest of length and height, studs), mid (height the camera looks at), eye_at and eye_size
	(where the face is, and how wide a shot of it), action = {clip: frames}."""
	S, mid, sp = view["size"], view["mid"], out.species.lower()
	target = lambda name: os.path.join(out.prev, f"{sp}_{name}.png")
	if "lineup" in which:
		stage((1600, 640), 16)
		gap = S * view.get("gap", 0.95)
		for i, v in enumerate(variants):
			arm, acts = load(out.variant(v), ((i - (len(variants) - 1) / 2) * gap, 0, 0), -130)
			pose(arm, acts, "Idle", 0)
		wide = gap * (len(variants) - 1) + S
		shoot(target("lineup"), ((0, -wide * 1.45, mid + S * 0.38), (0, 0, mid * 1.15), 45), (1600, 640))
	side = ((S * 2.3, 0, mid + S * 0.15), (0, 0, mid), 50)
	quarter = ((S * 1.45, S * 1.6, mid + S * 0.6), (0, 0, mid), 50)

	def sheet(name, rows, res=(360, 270)):
		stage(res, 10)
		arm, acts = load(out.variant(variants[0]))
		tiles = []
		for clip, frames, cam in rows:
			for f in frames:
				pose(arm, acts, clip, f)
				p = f"/tmp/lagoon/tiles/{sp}_{name}_{clip}_{f}_{len(tiles)}.png"
				shoot(p, cam(arm) if callable(cam) else cam, res)
				tiles.append(p)
		kit.grid_tiles(tiles, *res, len(rows[0][1]), target(name))
	n = view["frames"]
	even = lambda c, k=5: [round(i * n[c] / k) for i in range(k)]
	if "motion" in which:
		sheet("motion", [(c, even(c), side) for c in ("Walk", "Run", "Flee")] + [("Graze", even("Graze"), side), ("Idle", even("Idle"), quarter)])
	if "action" in which:
		act = view["action"]
		sheet("action", [("Startle", act["Startle"], side), ("Struggle", act["Struggle"], quarter), ("Exhausted", act["Exhausted"], quarter)])
	if "scale" in which:
		stage((900, 500), 14)
		arm, acts = load(out.variant(variants[0]))
		pose(arm, acts, "Idle", 0)
		away = S * 0.5 + 1.6
		kit.capsule_player(0.0, -away)
		big = max(S + away, 6.0)
		shoot(target("scale"), ((big * 1.9, -away * 0.45, 3.2), (0, -away * 0.45, 2.4), 42), (900, 500))
	if "face" in which:
		at, w = Vector(view["eye_at"]), view["eye_size"]

		def close(d):
			d = Vector(d).normalized()


			def cam(arm):  # follows the head
				W, b = arm.matrix_world, arm.pose.bones["Head"]
				here = W @ b.matrix @ b.bone.matrix_local.inverted() @ W.inverted() @ at
				return here + d * w * 2.6, here, 85
			return cam
		sheet("face", [("Squint", (0, 15, 48), close((0.75, 1, 0.12))), ("Squint", (0, 15, 48), close((0.0, 1, 0.1))), ("Exhausted", (0, 21, 40), close((1, 0.45, 0.2)))], (440, 330))
	if "look" in which:  # big close-ups for a person to judge: three-quarters, side, front
		for i, v in enumerate(variants):
			tiles = []
			for d, at, big in view.get("look", LOOKS):
				stage((800, 600), 24)
				arm, acts = load(out.variant(v))
				pose(arm, acts, "Idle", 0)
				c = Vector((0, 0, mid)) if at == "all" else Vector(view["eye_at"])
				w = S if at == "all" else view["eye_size"]
				p = f"/tmp/lagoon/tiles/{sp}_look_{v}_{len(tiles)}.png"
				shoot(p, (c + Vector(d).normalized() * w * big, c, 60), (800, 600))
				tiles.append(p)
			kit.grid_tiles(tiles, 800, 600, 2, target("look_" + v.lower()))
	if "views" in which:
		stage((520, 400), 14)
		arm, acts = load(out.variant(variants[0]))
		pose(arm, acts, "Idle", 0)
		tiles = []
		for i, d in enumerate(((1, 1.1, 0.35), (1, 0, 0.1), (0, 1, 0.15), (-1, -1.1, 0.5), (0.02, 0.0, 1), (0.6, 1, -0.02))):
			p = f"/tmp/lagoon/tiles/{sp}_views_{i}.png"
			shoot(p, (Vector((0, 0, mid)) + Vector(d).normalized() * S * 2.2, (0, 0, mid), 50), (520, 400))
			tiles.append(p)
		kit.grid_tiles(tiles, 520, 400, 3, target("views"))


def wanted(default):
	only = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")]
	return only[0].split(",") if only else default


def finish(out, variants, view, paths, check, lua):
	"""Checks, previews and the closing print, for both engines."""
	args = sys.argv[1:]
	failed = []
	if paths:
		try:
			check()
		except SystemExit as e:
			failed.append(f"engine checks: {e}")
		failed += check_files(out.species, paths)
	which = wanted(["lineup", "motion", "action", "scale", "face"] + (["views"] if out.draft else []))
	if out.draft or "--preview" in args or "--preview-only" in args:
		previews(out, variants, view, which)
		print("previews in " + out.prev)
	if lua:
		print("\n" + lua)
		open(f"/tmp/lagoon/{out.species}.luau", "w").write(lua + "\n")
	if failed:
		raise SystemExit("FAILED: " + "; ".join(failed))


# ---------------------------------------------------------------------------
# Four-legged animals (the engine in rabbit.py)
# ---------------------------------------------------------------------------

class Quad:
	"""Base of the four-legged species. A subclass sets SPECIES, VARIANTS, VOXEL, TARGET_TRIS, GRID_LO / GRID_HI,
	SIZE_RANGE, CONTACT, MAXANG, CLIPS, GAITS, VIEW, NECK, LOOK, LID and BONE_ORDER, and defines bones(),
	build_parts(), eye(), paint(), motion() and, for clips in AIR_CLIPS, air(). See rabbit.py for the meanings."""
	TEX = 512
	SCALE = 1.0
	DECIMATE_SYMMETRY = True
	TRIS_RANGE = (1500, 4500)
	ROUGHNESS = 0.9
	SPECULAR = 0.15
	SHIFT_MAX = 0.12
	AIR_BLEND = 0.15
	CLEAR = 0.02
	MAX_SLIP = 0.05
	STARTLE_AIR = 0.0
	ONESHOT = {"Startle", "Squint"}
	SQUINT_COVER = None  # (upper, lower, roll): the Squint hold as shares of the eye's height (squint_amounts); None: SQUINT
	LASH = (9.0, 4.0)  # degrees from the lid's free edge where the dark lash line starts / is full
	LID_TOP = None  # {variant: colour} of the upper lid where it is under the skin at rest (paint_lid `top`), or None
	LID_DEPTH = (0.03, 0.12)  # eye radii under the skin over which it turns to LID_TOP
	LID_LIP_K = True  # paint_lid `lip_k`: False for no dark streaks in the middle of the lid faces
	LID_BLEND = None  # or (from, to) degrees from the lid's edge over which it turns to LID_TOP (paint_lid `blend`)
	LID_MESH = None  # finer lids: {"up": (vertices along the edge, row shares), "low": ...} (eye_geometry), or None
	AIR_CLIPS = {"Startle", "Struggle"}
	FUR_OPTIONS: dict = {}  # for fur_locks.grow, if the species has a coat(parts, P, N)
	eyes = ()
	LEG_BONES = [f"Leg{k}_{p}" for k in ("FL", "FR", "BL", "BR") for p in ("Upper", "Lower", "Hoof")]

	def __init__(self):
		self.CLIPS = dict(self.CLIPS, Squint=SQUINT_FRAMES)
		self.BONE_ORDER = list(self.BONE_ORDER) + list(LIDS)
		self.REQUIRED_BONES = list(self.BONE_ORDER)
		parts = self.build_parts()
		c, r, gaze, *opening = self.eye(lambda P: kit.full_sdf(parts, P))  # the right eye, design units
		self.eyes = eye_pair(self.warp(np.asarray(c)), r * self.SCALE, gaze, *opening)
		for e in self.eyes:
			e.lid_mesh = self.LID_MESH

	def warp(self, P):
		return np.asarray(P, float) * self.SCALE

	def unwarp(self, Q):
		return np.asarray(Q, float) / self.SCALE

	def bone_table(self):
		B = dict(self.bones())
		for e in self.eyes:
			for n, (h, t, p) in e.bones().items():
				B[n] = (tuple(self.unwarp(np.array(h))), tuple(self.unwarp(np.array(t))), p)
		return B

	def planted_shift(self, clip, t, key):
		return 0.0, 0.0

	def uv_boost(self, c):
		return None

	def body(self, an, clip, t):
		b = {} if clip == "Squint" else dict(self.motion(clip, t))
		for e in self.eyes:
			q = squint_amounts(e, *self.SQUINT_COVER) if self.SQUINT_COVER else None
			for n, R in e.turns(*lid_curve(clip, t, q)).items():
				b[n] = (R, None)
		return b


def only_lids(act):
	"""Squint plays on top of Idle, so it may key nothing but the lids."""
	for layer in act.layers:
		for strip in layer.strips:
			for cb in strip.channelbags:
				for fc in list(cb.fcurves):
					if not any(f'"{n}"' in fc.data_path for n in LIDS):
						cb.fcurves.remove(fc)


def make_quad_action(anim, clip):
	act = anim.make_action(clip)
	if clip == "Squint":
		only_lids(act)
	return act


def run_quad(sp):
	args = sys.argv[1:]
	out = Out(sp.SPECIES, "--draft" in args)
	view = dict(sp.VIEW, frames=sp.CLIPS)
	if "--preview-only" in args:
		previews(out, sp.VARIANTS, view, wanted(["lineup", "motion", "action", "scale", "face"]))
		return
	kit.clear_scene()
	parts = sp.build_parts()
	ob = kit.build_mesh(sp, parts)
	kit.unwrap(sp, ob)
	n0, by_bone, by_kind = add_eyes(ob, sp.eyes)
	P, N, M = rasterize(ob.data, sp.TEX, lambda vi: max(vi) < n0)
	if hasattr(sp, "relief"):
		sp.hide = lagoon_skin.bake(sp, parts, P, N, M)
	tex = {}
	for v in sp.VARIANTS[:1] if "--one" in args else sp.VARIANTS:
		img = np.zeros((sp.TEX, sp.TEX, 3))
		img[M] = np.clip(sp.paint(parts, sp.unwarp(P[M]), N[M], v), 0, 1)
		img = overlay_eyes(kit.dilate(img, M), M, ob.data, sp.eyes, by_kind, n0, sp.LOOK[v], sp.LID[v],
			lash=sp.LASH, top=(sp.LID_TOP or {}).get(v), under=skin_depth(ob.data, n0), depth=sp.LID_DEPTH, blend=sp.LID_BLEND, lip_k=sp.LID_LIP_K)
		tex[v] = os.path.join(out.tex, f"{sp.SPECIES}_{v}.png")
		save_png(img, tex[v], f"{sp.SPECIES}_{v}")
	mat = kit.make_material(sp, tex[sp.VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = kit.build_armature(sp)
	kit.skin(sp, parts, ob, arm)
	weight_eyes(ob, by_bone)
	anim = kit.Animator(sp, kit.Rig(sp, arm))
	ob.data.calc_loop_triangles()
	print(f"Body: {len(ob.data.vertices)} verts, {len(ob.data.loop_triangles)} tris (body {sum(max(t.vertices) < n0 for t in ob.data.loop_triangles)})")
	lua = game_data(sp.SPECIES, ob, arm, sp.eyes, sp.NECK, n0)
	if hasattr(sp, "coat"):  # real locks of fur (fur_locks.py)
		fur_locks.grow(ob, list(tex.values()), lambda P, N: sp.coat(parts, sp.unwarp(P), N), np.arange(len(ob.data.vertices)) < n0, **sp.FUR_OPTIONS)
	paths = []
	clips = list(sp.CLIPS)
	first = tex[sp.VARIANTS[0]]
	kit.set_variant_image(mat, fur_locks.small(first) if hasattr(sp, "coat") else first)
	for clip in clips:
		if out.draft and clip != "Squint":
			continue
		kit.remove_actions()
		make_quad_action(anim, clip)
		paths.append(export(out.clip(clip), arm, ob, clip == "Squint"))
	kit.remove_actions()
	for clip in clips:
		make_quad_action(anim, clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	for v in tex:
		kit.set_variant_image(mat, tex[v])
		paths.append(export(out.variant(v), arm, ob))
	reach = {c: round(v, 3) for c, v in anim.excess.items() if v > 0.001}
	print(f"planted feet out of reach (studs): {reach or 'none'}")
	finish(out, list(tex), view, paths, lambda: kit.verify(sp, paths), lua)
	print("Ground speed: " + ", ".join(f"{c} {g['v']:g}" for c, g in sp.GAITS.items()) + " studs/s")


# ---------------------------------------------------------------------------
# Long-necked birds (the engine in ostrich.py)
# ---------------------------------------------------------------------------

def run_bird(cfg):
	"""cfg: an ostrich.py config whose `eyes(sdf)` returns the right eye as (centre, r, gaze[, open_up, open_low]),
	plus `look` and `lid` per variant, `neck` (at, axis, reach) and `view`, as for Quad."""
	import ostrich as O
	O.SQUINT, O.LID_BONES = None, []
	O.BC = SimpleNamespace(check_lid_keys=lambda *a: None, lid_checks=lambda *a, **k: None)
	args = sys.argv[1:]
	O.CFG.clear()
	O.CFG.update(cfg)
	sp, names = cfg["species"], list(cfg["variants"])
	out = Out(sp, "--draft" in args)
	c = cfg["clip"]
	frames = dict(Idle=72, Walk=24, Run=c["run_frames"], Graze=96, Startle=c["startle_frames"], Flee=c["flee_frames"], Struggle=24, Exhausted=72, Squint=SQUINT_FRAMES)
	view = dict(cfg["view"], frames=frames)
	if "--preview-only" in args:
		previews(out, names, view, wanted(["lineup", "motion", "action", "scale", "face"]))
		return
	O.clear()
	prims = cfg["prims"]()
	prims += cfg["feathers"](O.make_sdf(prims))
	sdf = O.make_sdf(prims)
	eyes = eye_pair(*cfg["eyes"](sdf))
	bones = cfg["bones"]

	def with_lids():
		B = dict(bones())
		for e in eyes:
			B.update(e.bones())
		return B
	O.CFG["bones"] = with_lids
	ob = O.build_mesh(sdf)
	O.upscale_head_uvs(ob, cfg.get("head_uv", 2.0))
	n0, by_bone, by_kind = add_eyes(ob, eyes)

	def body_texels(me, S):
		body_texels.face_index = -np.ones((S, S), np.int64)
		return rasterize(me, S, lambda vi: max(vi) < n0)
	O.rasterize = body_texels
	painter = O.Painter(ob, prims, sdf, [e.c for e in eyes])
	tex = {}
	for v, spec in cfg["variants"].items():
		img = overlay_eyes(cfg["paint"](painter, spec), painter.M, ob.data, eyes, by_kind, n0, cfg["look"][v], cfg["lid"][v])
		tex[v] = os.path.join(out.tex, f"{sp}_{v}.png")
		save_png(img, tex[v], f"{sp}_{v}")
	mat, node = O.make_material(tex[names[0]])
	ob.data.materials.append(mat)
	arm = O.build_armature()
	O.skin(ob, arm, prims)
	weight_eyes(ob, by_bone)
	rig = O.Rig(arm)
	lua = game_data(sp, ob, arm, eyes, cfg["neck"], n0)
	make = {"Idle": O.clip_idle, "Walk": O.clip_walk, "Run": O.clip_run, "Graze": O.clip_graze, "Startle": O.clip_startle, "Flee": O.clip_flee, "Struggle": O.clip_struggle, "Exhausted": O.clip_exhausted}
	baked = {}
	for clip in CLIPS:
		poses = [{} for _ in range(SQUINT_FRAMES + 1)] if clip == "Squint" else make[clip](rig)
		count = len(poses) if clip not in ("Startle", "Squint") else len(poses) - 1
		assert count == frames[clip], (clip, count)
		for f, basis in enumerate(poses):
			for e in eyes:
				for n, R in e.turns(*lid_curve(clip, f / count)).items():
					q = rig.rest[n].to_quaternion()
					basis[n] = (Vector(), q.inverted() @ R.to_quaternion() @ q)
		baked[clip] = poses

	def action(clip):
		act = O.bake_action(arm, clip, baked[clip], loop=clip not in ("Startle", "Squint"))
		if clip == "Squint":
			only_lids(act)
		return act
	bpy.context.scene.render.fps = FPS
	paths = []
	for clip in CLIPS:
		if out.draft and clip != "Squint":
			continue
		kit.remove_actions()
		action(clip)
		paths.append(export(out.clip(clip), arm, ob, clip == "Squint"))
	kit.remove_actions()
	acts = {clip: action(clip) for clip in CLIPS}
	O.set_action(arm, acts["Idle"])
	for v in names:
		node.image = bpy.data.images.load(tex[v], check_existing=True)
		node.image.name = f"{sp}_{v}"
		paths.append(export(out.variant(v), arm, ob))
	speeds = {"Walk": c["walk_speed"], "Run": c["run_speed"], "Flee": c["flee_speed"]}
	O.CLIPS = O.ALL_CLIPS = list(CLIPS)
	O.LID["lids"] = None
	O.ONE_SHOTS = {"Startle", "Squint"}
	O.CFG["check_variant"] = names[0]
	finish(out, names, view, paths, lambda: O.verify(paths, speeds), lua)
	print("Ground speed: " + ", ".join(f"{k} {v:g}" for k, v in speeds.items()) + " studs/s")


__all__ = ["CLIPS", "Eye", "LIDS", "Quad", "eye_pair", "run_bird", "run_quad", "seat_eye"]
