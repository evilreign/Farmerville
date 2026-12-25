"""Shared parts of the Zone 4 (Palm Thicket) animals: treefrog.py, toucan.py,
koala.py, sloth.py and lemur.py (Blender 5.x, run as Python modules).

It extends the two existing kits (the four-legged kit in rabbit.py and
bird_common.py) without changing them:

* Real eyes and eyelids. Each eye is a ball set into the skull. An upper and a
  lower lid, half shells just over the ball, turn round its centre on their own
  bones under Head: LidL, LidR, LidLowL, LidLowR. At rest they sit back in the
  skull. As on every other animal, only Squint keys the lid bones.
* The Squint clip (48 frames, not looped): the lids close into an angry squint
  over frames 0 to 30, then hold. It keys only the lid bones, so it plays on top
  of Idle.
* Walker: body motion for four-legged walkers (four-beat walk, bounding run,
  a snack held in both hands or a head-down graze, leap, struggle, exhausted).
* The Luau numbers for Animals.SPECIES, measured from the finished model: eyes
  and neck, as docs/ANIMALS.md describes them.

Every script takes: nothing (textures, models, clips, checks), --preview (also
the preview sheets), --look (a quick look at /tmp/<Species>_look.png).
"""

from __future__ import annotations

import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import bird_common as bc  # noqa: E402
import name_animal_roots  # noqa: E402
import rabbit as kit  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, TAU, Rx, Ry, Rz, V, _len, ease, loop_keys, mix, pulse, rgb, smoothstep, spline,
)

LID_BONES = list(kit.LID_NAMES)
# Lid angles (degrees): how far a lid's shell has turned from the back of the
# eye over the top (upper) or underneath (lower). 90 = down to the middle.
REST = (32.0, 12.0)
SQUINT = (98.0, 50.0)
SQUINT_TILT = 16.0  # how far the inner corners drop in the squint
UPPER_R, LOWER_R = 1.12, 1.08  # shell radius relative to the eye

WHITE = rgb(252, 250, 246)
SCLERA_C = rgb(240, 236, 228)  # the white of the eye (look["sclera"])


# --- eyes and lids: geometry ------------------------------------------------

def unit(v):
	v = np.asarray(v, float)
	return v / np.linalg.norm(v)


def eye_axis(g):
	"""The hinge of the lids: level, across the line of sight."""
	return unit(np.cross(g, (0, 0, 1.0)))


def turn(v, axis, deg):
	r = math.radians(deg)
	v, axis = np.asarray(v, float), np.asarray(axis, float)
	return v * math.cos(r) + np.cross(axis, v) * math.sin(r) + axis * (axis @ v) * (1 - math.cos(r))


def cap(c, pole, r, reach, rings, segs, lip=None):
	"""A cap of a sphere round `pole`, `reach` degrees wide. `lip` adds a rim turned in to that radius."""
	pole = unit(pole)
	u = unit(np.cross(pole, (0.31, 0.17, 0.93)))
	w = np.cross(pole, u)
	c = np.asarray(c, float)
	verts, faces = [c + pole * r], []
	rows = [(math.radians(reach) * i / rings, r) for i in range(1, rings + 1)]
	if lip:
		rows.append((math.radians(reach), lip))
	for th, rad in rows:
		for j in range(segs):
			a = TAU * j / segs
			verts.append(c + rad * (math.cos(th) * pole + math.sin(th) * (math.cos(a) * u + math.sin(a) * w)))
	for j in range(segs):
		faces.append((0, 1 + j, 1 + (j + 1) % segs))
	for i in range(len(rows) - 1):
		a, b = 1 + i * segs, 1 + (i + 1) * segs
		for j in range(segs):
			k = (j + 1) % segs
			faces.append((a + j, b + j, b + k))
			faces.append((a + j, b + k, a + k))
	return verts, faces


class Shell:
	def __init__(self, ident, kind, side, bone):
		self.id, self.kind, self.side, self.bone = ident, kind, side, bone
		self.first = self.last = 0


def add_eyes(sp, ob):
	"""Joins the eyeballs and lids to the body mesh; remembers which vertices are whose."""
	me = ob.data
	verts = [tuple(v.co) for v in me.vertices]
	faces = [tuple(p.vertices) for p in me.polygons]
	sp.shells = []
	for s, (c, g, r) in sp.final_eyes().items():
		g = unit(g)
		ax = eye_axis(g)
		for kind, bone, pole, rad, reach, lip in (
			("eye", "Head", g, r, 104, None),
			("lid", "Lid" + s, turn(-g, ax, -sp.LID_REST[0]), r * UPPER_R, 90, r * 0.98),
			("lid", "LidLow" + s, turn(-g, ax, sp.LID_REST[1]), r * LOWER_R, 90, r * 0.98),
		):
			sh = Shell(len(sp.shells) + 1, kind, s, bone)
			vs, fs = cap(c, pole, rad, reach, 5 if kind == "eye" else 4, 14 if kind == "eye" else 12, lip)
			sh.first, sh.last = len(verts), len(verts) + len(vs)
			faces += [tuple(i + sh.first for i in f) for f in fs]
			verts += [tuple(v) for v in vs]
			sp.shells.append(sh)
	new = bpy.data.meshes.new("Body")
	new.from_pydata(verts, [], faces)
	new.update()
	new.shade_smooth()
	ob.data = new
	bpy.data.meshes.remove(me)
	new.name = "Body"


def shell_map(sp, ob, rasterize, res):
	"""Per texel: 0 on the body, or the id of the eye or lid it belongs to."""
	me = ob.data
	me.calc_loop_triangles()
	ident = np.zeros(len(me.vertices))
	for sh in sp.shells:
		ident[sh.first:sh.last] = sh.id
	fake = SimpleNamespace(
		calc_loop_triangles=lambda: None, uv_layers=me.uv_layers, loop_triangles=me.loop_triangles,
		vertices=[SimpleNamespace(co=np.array([i, 0.0, 0.0]), normal=np.array([0, 0, 1.0])) for i in ident],
	)
	P, _, _ = rasterize(SimpleNamespace(data=fake), res)
	return np.rint(P[..., 0]).astype(int)


def bind_eyes(sp, ob):
	"""The skin weights the eyes and lids get: each wholly on its own bone."""
	for sh in sp.shells:
		ids = list(range(sh.first, sh.last))
		for vg in ob.vertex_groups:
			vg.remove(ids)
		(ob.vertex_groups.get(sh.bone) or ob.vertex_groups.new(name=sh.bone)).add(ids, 1.0, "REPLACE")


# --- eyes and lids: paint and motion ------------------------------------------

class EyedAnimal:
	"""Mixin. The species gives eyes() and coat(), and may change eye_look() and lid_color()."""

	LID_REST = REST  # a sleepy species rests with its upper lids lower
	LID_EDGE = 0.55  # brightness of the dark lash line along each lid's free edge (fraction of the lid colour)
	SQUINT_TO = SQUINT  # (upper, lower) lid angles at the held squint
	SQUINT_ROLL = SQUINT_TILT  # how far the inner corners drop in the squint

	SQUINT_VIEW = (0.35, 1.0, 0.18)
	NECK_AT = (0.05, 0.6)  # where along the neck a rope can sit (0 = the skull, 1 = the shoulders)

	def eyes(self):
		"""{side: (centre, line of sight, radius)} in the species' own units."""
		raise NotImplementedError

	def final_eyes(self):
		k = getattr(self, "SCALE", 1.0)
		return {s: (np.asarray(c, float) * k, unit(g), r * k) for s, (c, g, r) in self.eyes().items()}

	def add_lid_bones(self, B):
		for s, (c, g, r) in self.eyes().items():
			tip = tuple(np.asarray(c, float) + unit(g) * r * 1.3)
			B["Lid" + s] = (tuple(c), tip, "Head")
			B["LidLow" + s] = (tuple(c), tip, "Head")
		return B

	def eye_look(self, variant):
		return dict(iris=rgb(52, 34, 28), pupil=rgb(20, 15, 17), shape="round", size=0.62)

	def lid_color(self, variant):
		raise NotImplementedError

	def near_eye(self, c):
		return any(np.linalg.norm(np.asarray(c) - np.asarray(e)) < r * 1.35 for e, _, r in self.eyes().values())

	def paint(self, parts, P, N, variant, fp=None):
		col = self.coat(parts, P, N, variant)
		look = self.eye_look(variant)
		eyes = self.eyes()
		for sh in self.shells:
			m = self.shell_ids == sh.id
			if not m.any():
				continue
			c, g, r = eyes[sh.side]
			g = unit(g)
			q = P[m] - np.asarray(c)
			q = q / np.maximum(_len(q), 1e-9)[:, None]
			ax = eye_axis(g)
			up = np.cross(ax, g)
			u, w, f = q @ up, q @ ax, q @ g
			if sh.kind == "eye":
				# look["sclera"] = (across, up): an eye with a white. The whole iris pattern is drawn
				# that much smaller across / up, and the rest of the ball is an off-white sclera, so the
				# front and back corners stay white in the Squint slit. Without the key, as before.
				scl = look.get("sclera")
				if scl:
					u0, w0 = u, w
					u, w = u / scl[1], w / scl[0]
				e = np.tile(look["iris"], (m.sum(), 1))
				e = mix(e * 1.12, e * 0.72, smoothstep(-0.7, 0.8, u))  # lighter below, in the lid's shade above
				e = mix(e, look["iris"] * 0.4, smoothstep(0.42, 0.2, f))
				ray = np.arctan2(u, w)
				ring = np.sqrt(u * u + w * w)
				streak = 0.5 + 0.5 * np.sin(ray * 23 + 2 * np.sin(ray * 7)) * np.sin(ray * 11 + 1)
				e = mix(e, np.minimum(e * 1.35 + 0.04, 1), 0.45 * streak * smoothstep(0.95, 0.5, ring))
				e = mix(e, e * 0.35, smoothstep(0.74, 0.9, ring))  # the dark edge of the iris
				k = look["size"]
				pu, pw = {"round": (k, k), "tall": (k, k * 0.42), "wide": (k * 0.42, k)}[look["shape"]]
				d = np.sqrt((u / pu) ** 2 + (w / pw) ** 2)
				e = mix(e, look["pupil"], smoothstep(1.06, 0.94, d) * (f > 0))
				# The light comes from the same side for both eyes.
				hl = np.sqrt((u - 0.36) ** 2 + (w - 0.26) ** 2)
				e = mix(e, WHITE, smoothstep(0.23, 0.17, hl) * (f > 0))
				hl2 = np.sqrt((u + 0.34) ** 2 + (w + 0.3) ** 2)
				e = mix(e, WHITE, 0.45 * smoothstep(0.13, 0.07, hl2) * (f > 0))
				if scl:
					r0 = np.sqrt(u0 * u0 + w0 * w0)
					sc = np.tile(SCLERA_C, (m.sum(), 1))
					sc = mix(sc, SCLERA_C * 0.84, smoothstep(-0.3, 0.8, u0))  # in the lid's shade above
					sc = mix(sc, SCLERA_C * 0.8, np.minimum(smoothstep(0.7, 0.98, r0) + smoothstep(0.35, 0.1, f), 1))  # rounder toward the socket
					e = mix(sc, e, smoothstep(0.94, 0.86, ring) * (f > 0))
				col[m] = e
			else:
				lc = self.lid_color(variant)
				pole = turn(-g, ax, -self.LID_REST[0]) if not sh.bone.startswith("LidLow") else turn(-g, ax, self.LID_REST[1])
				edge = smoothstep(0.24, 0.05, q @ pole)
				col[m] = mix(np.tile(lc, (m.sum(), 1)), lc * self.LID_EDGE, edge)
		return np.clip(col, 0, 1)

	def squint_pose(self, rest, f):
		"""{lid bone: basis} at frame f of Squint: an angry squint that eases in and then holds."""
		k = kit.ease_squint(f)
		out = {}
		for s, (_, g, _) in self.eyes().items():
			g = unit(g)
			ax, gv = Vector(eye_axis(g)), Vector(g)
			roll = Matrix.Rotation(math.radians(-SIDES[s] * self.SQUINT_ROLL * k), 3, gv)
			up = roll @ Matrix.Rotation(math.radians(-(self.SQUINT_TO[0] - self.LID_REST[0]) * k), 3, ax)
			low = roll @ Matrix.Rotation(math.radians((self.SQUINT_TO[1] - self.LID_REST[1]) * k), 3, ax)
			for bone, R in (("Lid" + s, up), ("LidLow" + s, low)):
				R0 = rest[bone].to_3x3()
				out[bone] = (R0.inverted() @ R @ R0).to_4x4()
		return out


# --- shared build, export and check steps ---------------------------------------

def with_squint(pose):
	"""The kits' own Animator.pose, with Squint moving these animals' lids."""
	def f(self, clip, frame):
		if clip == kit.SQUINT:
			return (self.bird if hasattr(self, "bird") else self.sp).squint_pose(self.rig.rest, frame)
		return pose(self, clip, frame)
	return f


def export(path, arm, ob):
	bc_export(path, arm, ob)  # writes keyed channels only, so the lids stay free outside Squint
	name_animal_roots.rename(path)  # Studio names the import after the root
	return path


bc_export = bc.export


def uv_overlaps(uv, tris, res=1024):
	"""Pairs of triangles that cover the same texels."""
	own = np.full((res, res), -1)
	pairs = set()
	for i, tri in enumerate(tris):
		a, b, c = uv[tri] * res - 0.5
		den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
		if abs(den) < 1e-9:
			continue
		lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
		hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int), res - 1)
		x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
		l1 = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / den
		l2 = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / den
		inside = (l1 > 0.03) & (l2 > 0.03) & (l1 + l2 < 0.97)
		x, y = x[inside], y[inside]
		pairs.update((int(j), i) for j in np.unique(own[y, x]) if j >= 0)
		own[y, x] = i
	return pairs


def unfold(ob):
	"""Where an island of the unwrap folds over itself, its folded faces become islands of their own."""
	me = ob.data
	for _ in range(5):
		me.calc_loop_triangles()
		layer = me.uv_layers.active.data
		uv = np.array([d.uv[:] for d in layer])
		tris = [list(t.loops) for t in me.loop_triangles]
		face = [t.polygon_index for t in me.loop_triangles]
		pairs = uv_overlaps(uv, tris)
		if not pairs:
			return
		# Of two that overlap, the one more squeezed by the projection moves.
		size = lambda q: abs((q[1] - q[0])[0] * (q[2] - q[0])[1] - (q[1] - q[0])[1] * (q[2] - q[0])[0]) if q.shape[1] == 2 else np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0]))
		co = np.array([v.co[:] for v in me.vertices])
		flat, solid = [size(uv[t]) for t in tris], [size(co[[me.loops[l].vertex_index for l in t]]) for t in tris]
		squeeze = np.array(flat) / np.maximum(solid, 1e-12)
		density = float(np.median(squeeze))
		moved = {face[i] if squeeze[i] < squeeze[j] else face[j] for i, j in pairs}
		for poly in me.polygons:
			poly.select = poly.index in moved
		for e in me.edges:
			e.select = False
		for v in me.vertices:
			v.select = False
		for poly in me.polygons:
			if poly.select:
				for v in poly.vertices:
					me.vertices[v].select = True
		bpy.context.tool_settings.mesh_select_mode = (False, False, True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		layer = me.uv_layers.active.data
		loops = [l for i in moved for l in me.polygons[i].loop_indices]
		now = np.array([layer[l].uv[:] for l in range(len(layer))])
		mine = [i for i, f in enumerate(face) if f in moved]
		k = math.sqrt(density * sum(solid[i] for i in mine) / max(sum(size(now[tris[i]]) for i in mine), 1e-12))
		for l in loops:
			layer[l].uv = layer[l].uv * k + Vector((2.0, 0.0))  # away from the rest until they are packed
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")
	left = len(uv_overlaps(np.array([d.uv[:] for d in me.uv_layers.active.data]), tris))
	print(f"unwrap: {left} pairs of triangles still share texels")


def kit_build(sp):
	kit.clear_scene()
	sp.lid_eyes = None  # the kit makes no lids of its own
	parts = sp.build_parts()
	ob = kit.build_mesh(sp, parts)
	add_eyes(sp, ob)
	kit.unwrap(sp, ob)
	unfold(ob)
	raster = kit.rasterize(ob, sp.TEX)
	sp.shell_ids = shell_map(sp, ob, kit.rasterize, sp.TEX)[raster[2]]
	tex = {v: kit.make_texture(sp, parts, v, raster) for v in sp.VARIANTS}
	mat = kit.make_material(sp, tex[sp.VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = kit.build_armature(sp)
	kit.skin(sp, parts, ob, arm)
	bind_eyes(sp, ob)
	return parts, ob, arm, mat, getattr(sp, "ANIMATOR", kit.Animator)(sp, kit.Rig(sp, arm)), tex


def bird_build(bird, textures=True):
	bc.clear_scene()
	parts = bird.build_parts()
	ob = bc.build_mesh(bird, parts)
	add_eyes(bird, ob)
	bc.unwrap(bird, ob)
	unfold(ob)
	raster = bc.rasterize(ob, bc.TEX) + (np.zeros((bc.TEX, bc.TEX), int),)
	bird.lid_face_tag = np.zeros(1, int)  # the kit makes no lids of its own
	bird.shell_ids = shell_map(bird, ob, bc.rasterize, bc.TEX)[raster[2]]
	tex = {v: bc.make_texture(bird, parts, v, raster, None) for v in bird.VARIANTS}
	mat = bc.make_material(bird, tex[bird.VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = bc.build_armature(bird)
	bc.skin(parts, ob, arm)
	bind_eyes(bird, ob)
	return parts, ob, arm, mat, bc.Animator(bird, bc.Rig(arm)), tex


def eye_cover(sp, co, tris, lid_of):
	"""How much of each eye's visible front the upper lid and any lid hides, seen along its line of sight."""
	bvh = BVHTree.FromPolygons([Vector(c) for c in co], tris)
	out = []
	for s, (c, g, r) in sp.final_eyes().items():
		ax = eye_axis(g)
		up = np.cross(ax, g)
		upper = any_lid = seen = 0
		for a in np.linspace(-0.9, 0.9, 13):
			for b in np.linspace(-0.9, 0.9, 13):
				if a * a + b * b > 0.85:
					continue
				o = c + r * (a * ax + b * up) + g * r * 2.5
				hit, _, i, _ = bvh.ray_cast(Vector(o), Vector(-g), r * 3)
				if hit is None:
					continue
				bone = lid_of[i]
				if not bone and np.linalg.norm(np.array(hit) - c) > r * 1.05:
					continue  # skull or cheek in the way
				seen += 1
				any_lid += bool(bone)
				upper += bone in ("LidL", "LidR")
		out.append((upper / max(seen, 1), any_lid / max(seen, 1)))
	return out


def check_lids(sp, arm, ob, errors):
	"""On the exported file: the lids are open at rest, squint about 60 %, and no other clip touches them."""
	bc.check_lid_keys(sp.SPECIES, arm, errors)
	names = {g.index: g.name for g in ob.vertex_groups}
	vert = {v.index: next((names[g.group] for g in v.groups if names[g.group] in LID_BONES and g.weight > 0.99), None) for v in ob.data.vertices}
	tris = [tuple(p.vertices) for p in ob.data.polygons]
	lid_of = [vert[t[0]] for t in tris]
	if {b for b in lid_of if b} != set(LID_BONES):
		errors.append("some lid bones move no lid")
	covers = {}
	for name, act, f in (("rest", None, 0), ("squint", bc.find_action("Squint"), 48), ("held", bc.find_action("Squint"), 32)):
		arm.animation_data.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		if act:
			bc.assign(arm, act)
		bpy.context.scene.frame_set(f)
		covers[name] = eye_cover(sp, bc.eval_verts(ob), tris, lid_of)
	print("Lids (upper, all): " + ", ".join(f"{k} " + " ".join(f"{u:.2f}/{a:.2f}" for u, a in v) for k, v in covers.items()))
	most = 0.3 if sp.LID_REST[0] > REST[0] else 0.12
	for u, a in covers["rest"]:
		if a > most:
			errors.append(f"rest pose: lids cover {a:.2f} of an eye")
	for u, a in covers["squint"]:
		if not 0.45 <= u <= 0.75 or a > 0.92:
			errors.append(f"Squint: lids cover {u:.2f} (all {a:.2f}) of an eye")
	if np.abs(np.array(covers["squint"]) - np.array(covers["held"])).max() > 0.01:
		errors.append("the held squint moves")


# --- numbers for Animals.SPECIES ----------------------------------------------

def luau_v(v):
	return "Vector3.new(" + ", ".join(f"{round(float(x), 3) + 0.0:g}" for x in v) + ")"


def print_luau(sp, ob, arm):
	"""eyes and neck, measured on the model at rest, in the Head bone's frame."""
	head = arm.data.bones["Head"].matrix_local
	inv = head.inverted()
	eyes = sp.final_eyes()
	pts = {s: Vector(c + g * r) for s, (c, g, r) in eyes.items()}
	local = {s: inv @ p for s, p in pts.items()}
	rest = {s: p - head.translation for s, p in pts.items()}
	flip = lambda v: (v.x, v.z, -v.y)
	print("LUAU eyes = { left = %s, right = %s, radius = %.3f, restLeft = %s, restRight = %s }," % (
		luau_v(local["L"]), luau_v(local["R"]), eyes["L"][2], luau_v(flip(rest["L"])), luau_v(flip(rest["R"]))))
	# The neck: a ring square to it, where it is slimmest. The radius holds the whole skin and 3 % more.
	me = ob.data
	body_end = min(sh.first for sh in sp.shells)
	bvh = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [tuple(p.vertices) for p in me.polygons if max(p.vertices) < body_end])
	bones = arm.data.bones
	h = bones["Head"].head_local
	axis = (h - bones["Head"].parent.head_local).normalized()
	length = (h - bones["Head"].parent.head_local).length
	u = axis.cross(Vector((1, 0, 0))).normalized()
	w = axis.cross(u)
	best = None
	for t in np.linspace(*sp.NECK_AT, 9):
		c = h - axis * length * t
		for _ in range(8):
			hits = [bvh.ray_cast(c, math.cos(TAU * i / 72) * u + math.sin(TAU * i / 72) * w)[0] for i in range(72)]
			hits = np.array([q[:] for q in hits if q is not None])
			mid = Vector((hits.max(0) + hits.min(0)) / 2)
			c = c + (mid - c) - axis * (mid - c).dot(axis)
			c.x = 0.0
		dist = np.linalg.norm(hits - np.array(c), axis=1)
		r = float(np.percentile(dist, 97)) * 1.03
		if best is None or r < best[0]:
			best = (r, c.copy(), t, dist)
	radius, c, t, dist = best
	print("LUAU neck = { centre = %s, axis = %s, radius = %.3f, noose = %.3f, restCentre = %s, restAxis = %s }, -- at %.2f, skin %.2f..%.2f" % (
		luau_v(inv @ c), luau_v(inv.to_3x3() @ axis), radius, radius * 1.1, luau_v(flip(c - h)), luau_v(flip(axis)), t, dist.min(), dist.max()))


# --- quick look -----------------------------------------------------------------

def look(sp, ob, arm, anim, tex, K, shots=None):
	"""One sheet: the variants, then faces (open, squinting, blinking), then any Clip:frame:view shots."""
	mod = bc if isinstance(sp, bc.Bird) else kit
	w, h = 420, 340
	mod.setup_render((w, h), 5 if shots else 12)
	ob.hide_render = arm.hide_render = True
	(eL, gL, rL), (eR, gR, _) = sp.final_eyes()["L"], sp.final_eyes()["R"]
	mid = (eL + eR) / 2
	size = max(np.linalg.norm(eR - eL) * 3.4, rL * 9)
	tiles = []

	def shot(a2, clip, f, view):
		mod.apply_basis(a2, anim.pose(clip, f) if clip != "Rest" else {})
		if view == "face":
			mod.camera(tuple(mid + np.array([0.35, 1.0, 0.18]) * size * 1.7), tuple(mid - np.array([0, 0, 0.1 * size])), lens=50)
		else:
			d = {"34": (3.6, 4.0, 1.7), "side": (5.4, 0.2, 1.0), "front": (0.3, 5.4, 1.2), "back": (-3.4, -4.0, 2.2), "top": (0.1, 0.1, 6.5)}[view]
			mod.camera(tuple(np.array(d) * K), (0, 0, sp.LOOK_Z * K), lens=46)
		p = f"/tmp/{sp.SPECIES}_look_{len(tiles)}.png"
		mod.render(p)
		tiles.append(p)
	want = shots or [("Rest", 0, "34"), ("Rest", 0, "face")]
	for v in (sp.VARIANTS if not shots else sp.VARIANTS[:1]):
		a2, b2 = mod.variant_copy(ob, arm, tex[v])
		for clip, f, view in want:
			shot(a2, clip, f, view)
		if not shots and v == sp.VARIANTS[0]:
			for clip, f, view in (("Rest", 0, "side"), ("Rest", 0, "back"), ("Squint", 48, "face"), ("Startle", 16, "side")):
				shot(a2, clip, f, view)
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	mod.grid_tiles(tiles, w, h, min(4, len(tiles)) if not shots else 5, f"/tmp/{sp.SPECIES}_look.png")


def squint_sheet(sp, ob, arm, anim, tex, *_):
	"""Face close-ups, eyes open and squinting, of a light and a dark variant."""
	mod = bc if isinstance(sp, bc.Bird) else kit
	w, h = 450, 300
	mod.setup_render((w, h), 14)
	ob.hide_render = arm.hide_render = True
	(eL, _, rL), (eR, _, _) = sp.final_eyes()["L"], sp.final_eyes()["R"]
	mid = (eL + eR) / 2
	size = max(np.linalg.norm(eR - eL) * 3.4, rL * 9)
	tiles = []
	for v in sp.VARIANTS[:2]:
		a2, b2 = mod.variant_copy(ob, arm, tex[v])
		for f in (0, kit.SQUINT_FRAMES):
			mod.apply_basis(a2, anim.pose(kit.SQUINT, f))
			mod.camera(tuple(mid + np.array(sp.SQUINT_VIEW) * size * 1.7), tuple(mid - np.array([0, 0, 0.1 * size])), lens=50)
			tiles.append(f"/tmp/{sp.SPECIES}_squint_{v}_{f}.png")
			mod.render(tiles[-1])
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	mod.grid_tiles(tiles, w, h, 2, os.path.join(mod.OUT_PREV, f"{sp.SPECIES.lower()}_squint.png"))


def run(sp):
	args = sys.argv[1:]
	is_bird = isinstance(sp, bc.Bird)
	mod = bc if is_bird else kit
	mod.export = export
	mod.build_all = bird_build if is_bird else kit_build
	mod.Animator.pose = with_squint(mod.Animator.pose)
	verify = kit.verify

	def verify_with_lids(sp_, paths):
		sp_.lid_eyes = sp_.final_eyes()  # tells the kit's checks that there are lids
		return verify(sp_, paths)
	kit.verify = verify_with_lids
	assign = kit.assign

	def assign_from_rest(arm, act):
		for pb in arm.pose.bones:  # Squint keys only the lids: the rest must not keep the last clip's pose
			pb.matrix_basis = Matrix.Identity(4)
		assign(arm, act)
	kit.assign = assign_from_rest
	kit.lid_checks = lambda arm, ob, eyes, acts, errors, *_, **__: check_lids(sp, arm, ob, errors)
	bc.lid_checks = check_lids
	bc.preview_squint = squint_sheet
	kit.squint_preview = squint_sheet
	sp.CLIPS = dict(sp.CLIPS, Squint=kit.SQUINT_FRAMES)
	if is_bird:
		bc.Animator.lid_basis = lambda self, f: self.pose(kit.SQUINT, f)
		sp.setup()
	else:
		extra = [b for b in LID_BONES if b not in sp.BONE_ORDER]
		sp.BONE_ORDER = sp.BONE_ORDER + extra
		sp.REQUIRED_BONES = sp.REQUIRED_BONES + extra
		sp.ONESHOT = set(sp.ONESHOT) | {kit.SQUINT}
	quick = [a for a in args if a.startswith("--look")]
	if quick or "--measure" in args:
		_, ob, arm, _, anim, tex = mod.build_all(sp)
		ob.data.calc_loop_triangles()
		print(f"Body: {len(ob.data.loop_triangles)} tris, size " + " x ".join(f"{d:.2f}" for d in ob.dimensions))
		print_luau(sp, ob, arm)
		if quick:
			shots = None
			if "=" in quick[0]:
				shots = [(c, float(f), v) for c, f, v in (s.split(":") for s in quick[0].split("=", 1)[1].split(","))]
			look(sp, ob, arm, anim, tex, sp.PREVIEW_K if is_bird else sp.CAM_K, shots)
		if not is_bird and "--diag" in args:
			kit.diag(sp, ob, arm, anim)
		return
	if is_bird:
		sheets = "--preview" in args
		sys.argv = [a for a in sys.argv if a != "--preview"]
		bc.run(lambda: sp)
		if sheets:
			sys.argv.append("--sheet=lineup,scale,action,motion,squint")
			bc.run(lambda: sp)
	else:
		kit.run(sp)
	_, ob, arm, _, _, _ = mod.build_all(sp)
	print_luau(sp, ob, arm)


# --- anatomy helpers ---------------------------------------------------------------

def ball(c, r, rot=None):
	return lambda P: kit.sd_ellipsoid(P, c, r, rot)


def cone(a, b, r1, r2):
	return lambda P: kit.sd_roundcone(P, a, b, r1, r2)


def limb_top(top, mid, bone, parent, child, hold=0.5):
	"""Weights of an upper leg: into the body at the top, into the lower leg at the joint."""
	def f(P):
		t = kit.seg_t(P, top, mid)
		wp = np.clip(1 - t / hold, 0, 1) * 0.8
		wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
		return {parent: wp, bone: 1 - wp - wl, child: wl}
	return f


def path_w(pts, bones, parent, blend=0.3):
	"""Weights along a chain of points (a tail): bones[i] spans pts[i] to pts[i + 1]."""
	A = [np.asarray(p, float) for p in pts]

	def f(P):
		d = np.stack([_len(P - (a + kit.seg_t(P, a, b)[:, None] * (b - a))) for a, b in zip(A, A[1:])], 1)
		i = np.argmin(d, 1)
		t = np.stack([kit.seg_t(P, a, b) for a, b in zip(A, A[1:])], 1)[np.arange(len(P)), i]
		names = [parent] + list(bones)
		W = {n: np.zeros(len(P)) for n in names}
		for j, n in enumerate(bones):
			on = i == j
			before = np.where(on, 0.5 * np.clip(1 - t / blend, 0, 1), 0)
			after = np.where(on, 0.5 * np.clip((t - 1 + blend) / blend, 0, 1), 0) if j + 1 < len(bones) else 0 * t
			W[n] += on * 1.0 - before - after
			W[names[j]] += before
			if j + 1 < len(bones):
				W[bones[j + 1]] += after
		return W
	return f


def torso_weights(back, front):
	"""Hips behind `back`, Chest ahead of `front`, Spine between (y)."""
	def f(P):
		m = (back + front) / 2
		wh = smoothstep(m, back, P[:, 1])
		wc = smoothstep(m, front, P[:, 1])
		return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}
	return f


def regions(parts, P):
	"""The region and the name of the body part each point belongs to."""
	up = kit.union_parts(parts)
	i = np.argmin(np.stack([p.sdf(P) for p in up], 1), 1)
	return np.array([p.region for p in up])[i], np.array([p.name for p in up])[i]


def share(parts, P, region, soft=0.05):
	"""How much each point belongs to a region: 1 inside it, 0 outside, blending over `soft` studs either side."""
	up = kit.union_parts(parts)
	D = np.stack([p.sdf(P) for p in up], 1)
	own = np.array([p.region == region for p in up])
	return smoothstep(-soft, soft, D[:, ~own].min(1) - D[:, own].min(1))


def noise(Q):
	"""Smooth random numbers in space, 0 to 1, about one bump per unit."""
	i = np.floor(Q).astype(np.int64)
	f = Q - i
	f = f * f * (3 - 2 * f)
	out = np.zeros(len(Q))
	for c in range(8):
		o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
		k = (i + o) @ np.array([73856093, 19349663, 83492791])
		k = (k ^ (k >> 13)) * 1274126177 & 0x7FFFFFFF
		k = (k ^ (k >> 16)) & 0xFFFF
		out += np.prod(np.where(o, f, 1 - f), 1) * k / 65535.0
	return out


def strokes(P, N, flow, length=0.2, width=0.03):
	"""Hairs or feather barbs lying along `flow` (a direction for each point), about -1 to 1."""
	d = flow - N * (flow * N).sum(1)[:, None]
	d = d / np.maximum(_len(d), 1e-6)[:, None]
	v = np.zeros(len(P))
	for k in np.linspace(-0.5, 0.5, 9):  # noise smeared along the hair
		v += noise((P + d * length * k) / width)
	v = v / 9 - 0.5
	return np.clip(v / 0.18, -1, 1)


def fur(col, P, N, flow, amount=0.16, length=0.2, width=0.03):
	"""A coat of hair: fine strands over broader locks, darker between them and pale at the tips."""
	fine, lock = strokes(P, N, flow, length, width), strokes(P + 7.3, N, flow, length * 1.8, width * 2.6)
	h = 0.6 * fine + 0.55 * lock
	col = col * (1 + amount * h)[:, None]
	return mix(col, np.minimum(col * 1.25 + 0.03, 1), amount * 1.6 * smoothstep(0.35, 0.9, h))


def comb(region, P, face, body=(0, -1.0, -0.35), limb=(0, -0.25, -1.0)):
	"""Which way the hair lies: back over the body, down the legs, and out from the middle of the face."""
	d = np.tile(np.array(body, float), (len(P), 1))
	d[np.isin(region, ["leg", "paw"])] = limb
	head = np.isin(region, ["head", "ruff", "ear"])
	d[head] = P[head] - np.asarray(face)
	return d


def light(col, N):
	"""The soft painted light every animal has: brighter on top, deeper underneath."""
	nz = N[:, 2]
	return col * (0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz))[:, None]


def spots(P, centres, r, squash=(1, 1, 1)):
	"""1 in the middle of the nearest spot, 0 at its edge, negative outside."""
	f = np.full(len(P), -9.0)
	for c, k in centres:
		f = np.maximum(f, 1 - _len((P - np.asarray(c)) / (np.array(squash) * r * k)))
	return f


# --- four-legged walkers ----------------------------------------------------------

class HandsAnimator(kit.Animator):
	"""Lets the front feet leave the ground and hold something at the mouth."""

	def pose(self, clip, f):
		self.frame = (clip, f)
		return super().pose(clip, f)

	def stance(self, P, leg, dy, dx=0.0):
		F, th = super().stance(P, leg, dy, dx)
		clip, f = getattr(self, "frame", ("", 0))
		if clip == "Graze" and leg.fb == "F":
			w, bob = self.sp.hands(f)
			if w > 0:
				p = Vector(self.sp.HAND_AT) * self.sp.SCALE
				p.x *= -1 if leg.key[1] == "L" else 1
				p.z += bob
				G = P["Head"] @ self.rig.rest["Head"].inverted() @ p
				# Out and up, not through the chest.
				F = F.lerp(G, w) + Vector((0, 0.35 * self.sp.LEG * math.sin(math.pi * w), 0))
				th = th + (math.radians(self.sp.HAND_TURN) - th) * w
		return F, th


class Walker(EyedAnimal):
	"""Body motion for a four-legged walker. LEG is its hip height; sizes in motion follow it."""

	TEX = 512
	SCALE = 1.0
	DECIMATE_SYMMETRY = True
	TRIS_RANGE = (1500, 4500)
	ROUGHNESS = 0.9
	SPECULAR = 0.15
	SHIFT_MAX = 0.08
	AIR_BLEND = 0.1
	CLEAR = 0.02
	MAX_SLIP = 0.03
	STARTLE_AIR = 0.25
	LOOK_Z = 0.8
	LEG = 1.0
	ANIMATOR = HandsAnimator
	HAND_AT = (0.12, 1.5, 1.4)
	HAND_TURN = 70
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 32, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	ONESHOT = {"Startle"}
	AIR_CLIPS = {"Startle", "Struggle"}
	LEGS = [f"Leg{k}_{p}" for k in ("FL", "FR", "BL", "BR") for p in ("Upper", "Lower", "Hoof")]
	ACTION_FRAMES = [
		("Startle", (4, 9, 13, 17, 23), "side"),
		("Flee", (0, 2, 5, 7, 9), "side"),
		("Struggle", (3, 7, 10, 15, 19), "34"),
		("Exhausted", (0, 6, 18, 36, 54), "34"),
	]
	# Character: degrees unless said otherwise.
	A = dict(
		roll=4.0, yaw=4.0, sway=0.03, bob=0.02,  # walk
		pitch=11.0, flex=10.0, rise=0.2, surge=0.16,  # run and flee (rise and surge in legs)
		head_low=-6.0,  # head carriage when running
		look=10.0,  # idle look-around
		hop=0.6, twist=14.0,  # startle (hop in legs)
		sink=0.16,  # exhausted (in legs)
		snack=True, sit=46.0, sit_drop=0.3,  # Graze: sits up and nibbles, or grazes head down
		graze=(-14.0, -34.0, -22.0), graze_drop=0.12,  # chest, neck, head down to the grass
	)

	def warp(self, P):
		return np.asarray(P, float) * self.SCALE

	def unwarp(self, Q):
		return np.asarray(Q, float) / self.SCALE

	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":
			return SIDES[key[1]] * 0.05 * self.LEG, 0.05 * self.LEG if key[0] == "F" else 0.0
		return 0.0, 0.0

	def air(self, clip, f, key):
		L, sx = self.LEG, SIDES[key[1]]
		if clip == "Startle":
			a = spline(f, [(0, 0), (12, 0), (14, 1), (18, 1), (21, 0), (32, 0)])
			if key[0] == "B":
				return sx * 0.1 * L * a, -0.3 * L * a, 0.1 * L * a, -50 * a
			return sx * 0.12 * L * a, 0.18 * L * a, 0.16 * L * a, -20 * a
		k = lambda pts: spline(f - (1.0 if key[1] == "R" else 0.0), pts, 24)
		if key[0] == "B":
			dy = k([(0, 0), (2, 0.1), (4, -0.45), (6, -0.3), (8, 0), (12, 0), (14, 0.1), (16, -0.42), (18, -0.25), (20, 0)])
			dz = k([(0, 0), (2, 0.08), (4, 0.24), (6, 0.18), (8, 0), (12, 0), (14, 0.08), (16, 0.22), (18, 0.15), (20, 0)])
			th = k([(0, 0), (2, -25), (4, -65), (6, -40), (8, 0), (12, 0), (14, -20), (16, -60), (18, -40), (20, 0)])
			return sx * 0.08 * L * dz * 4, dy * L, dz * L, th
		dy = k([(0, 0), (6, 0), (8, 0.18), (10, 0.08), (12, 0), (18, 0), (20, 0.16), (22, 0)])
		dz = k([(0, 0), (6, 0), (8, 0.22), (10, 0.14), (12, 0), (18, 0), (20, 0.2), (22, 0)])
		return 0.0, dy * L, dz * L, -90 * dz

	def body(self, an, clip, t):
		b = {}
		f = t * self.CLIPS[clip]
		fn = "gallop" if clip in ("Run", "Flee") else clip.lower()
		getattr(self, "do_" + fn)(b, clip, t, f)
		self.extras(b, clip, t, f)
		return b

	def extras(self, b, clip, t, f):
		"""Ears, tail and the like."""

	def do_idle(self, b, clip, t, f):
		A, L = self.A, self.LEG
		br = math.sin(TAU * t * 3)
		turn_ = spline(f, [(0, 0), (8, 0), (14, 1), (28, 1), (36, 0), (44, 0), (50, -0.8), (60, -0.8), (68, 0), (72, 0)])
		b["Hips"] = (Ry(1.2 * math.sin(TAU * t)), V(0.015 * L * math.sin(TAU * t), 0, 0.004 * L * br))
		b["Spine"] = (Rx(0.8 * br), V(0, 0, 0.005 * L * br))
		b["Chest"] = (Rx(0.6 * br), V(0, 0, 0.005 * L * br))
		b["Neck"] = (Rz(0.4 * A["look"] * turn_) @ Rx(1.5 * math.sin(TAU * t * 2)), None)
		b["Head"] = (Rz(A["look"] * turn_) @ Ry(5 * turn_) @ Rx(2 * math.sin(TAU * t * 2 + 0.7)), None)

	def do_walk(self, b, clip, t, f):
		A, L = self.A, self.LEG
		c, s, c2 = math.cos(TAU * t), math.sin(TAU * t), math.cos(TAU * 2 * (t - 0.08))
		b["Hips"] = (Rz(A["yaw"] * s) @ Ry(A["roll"] * c), V(A["sway"] * L * c, 0, A["bob"] * L * (c2 - 1)))
		b["Spine"] = (Rz(-0.8 * A["yaw"] * s), None)
		b["Chest"] = (Rz(-0.7 * A["yaw"] * s) @ Ry(-1.5 * A["roll"] * c), None)
		b["Neck"] = (Ry(0.4 * A["roll"] * c) @ Rx(2.5 * c2), None)
		b["Head"] = (Rz(0.4 * A["yaw"] * s) @ Rx(-1.5 * c2), None)

	def do_gallop(self, b, clip, t, f):
		"""Bound: the hinds land under the body at t = 0, push, the body flies, the fronts land."""
		A, L, g = self.A, self.LEG, self.GAITS[clip]
		K = lambda pts: loop_keys(t, pts)
		big = 1.0 if clip == "Flee" else 0.7
		tf, dB = g["phase"]["FL"], g["duty"]["B"]
		air, hz = tf - dB, A["rise"] * L * big
		rise = K([(0.0, -0.07 * L), (dB * 0.6, -0.05 * L), (dB, 0.1 * hz), (dB + air * 0.35, hz * 0.8), (dB + air * 0.6, hz),
			(tf, hz * 0.15), (tf + 0.1, -0.04 * L), (0.93, -0.03 * L)])
		pa, sa = A["pitch"] * big, A["surge"] * L * big
		pitch = K([(0.0, -pa * 0.3), (dB * 0.7, pa * 0.6), (dB + 0.08, pa * 0.45), ((dB + tf) / 2, 0), (tf + 0.02, -pa), (tf + 0.12, -pa * 1.1), (0.92, -pa * 0.6)])
		surge = K([(0.0, -sa * 0.1), (dB, -sa * 0.4), ((dB + tf) / 2, sa * 0.35), (tf + 0.04, sa * 0.6), (0.85, sa * 0.2)])
		b["Hips"] = (Rx(pitch), V(0, surge, rise))
		fl = A["flex"] * big
		curl = K([(0.0, fl * 0.6), (dB, -fl * 0.6), ((dB + tf) / 2, -fl), (tf + 0.05, -fl * 0.2), (0.85, fl)])
		b["Spine"] = (Rx(-curl * 0.6), None)
		b["Chest"] = (Rx(-curl * 0.4), None)
		nod = K([(0.0, 2), (dB, -2), (tf, 4), (tf + 0.1, -4), (0.9, 1)])
		low = A["head_low"] * big
		b["Neck"] = (Rx(low + nod - 0.5 * pitch), None)
		b["Head"] = (Rx(-0.7 * low - 0.4 * pitch + 0.5 * nod), None)
		b["Jaw"] = (Rx(-9 * big), None)

	def sitting(self, f):
		return spline(f, [(0, 0), (26, 0), (37, 1), (80, 1), (92, 0), (96, 0)], 96)

	def hands(self, f):
		"""How far the hands are at the mouth, and how they move with the bites (studs)."""
		if not self.A["snack"]:
			return 0.0, 0.0
		f = f % 96
		w = spline(f, [(0, 0), (26, 0), (36, 1), (80, 1), (90, 0), (96, 0)], 96)
		return min(max(w, 0.0), 1.0), 0.03 * self.LEG * math.sin(TAU * f / 8) * w

	def do_graze(self, b, clip, t, f):
		A, L = self.A, self.LEG
		k = lambda pts: spline(f, pts, 96)
		if A["snack"]:
			# Sniffs down for a leaf, sits up with it in both hands, nibbles, and drops back on all fours.
			down = k([(0, 0), (4, 0), (14, 1), (24, 1), (32, 0), (96, 0)])
			sit = min(max(self.sitting(f), 0.0), 1.0)
			bite = math.sin(TAU * f / 8) * sit
			b["Hips"] = (Rx(A["sit"] * sit), V(0, -0.05 * L * sit, -A["sit_drop"] * L * sit))
			b["Spine"] = (Rx(-0.16 * A["sit"] * sit), None)
			b["Chest"] = (Rx(A["graze"][0] * down - 0.16 * A["sit"] * sit), V(0, 0, -A["graze_drop"] * L * down))
			b["Neck"] = (Rx(A["graze"][1] * down - 0.3 * A["sit"] * sit + 2 * bite), None)
			b["Head"] = (Rz(7 * math.sin(TAU * t * 2) * sit) @ Rx(A["graze"][2] * down - 0.3 * A["sit"] * sit - 3 * bite), None)
			b["Jaw"] = (Rx(-7 * max(0.0, bite) - 6 * down * max(0.0, math.sin(TAU * f / 6))), None)
		else:
			up = k([(0, 0), (42, 0), (54, 1), (68, 1), (80, 0), (96, 0)])
			d = 1 - 0.9 * up
			chew = math.sin(TAU * t * 12)
			b["Spine"] = (Rx(0.4 * A["graze"][0] * d), None)
			b["Chest"] = (Rx(A["graze"][0] * d), V(0, 0, -A["graze_drop"] * L * d))
			b["Neck"] = (Rz(8 * math.sin(TAU * t)) @ Rx(A["graze"][1] * d), None)
			b["Head"] = (Rz(4 * math.sin(TAU * t * 2)) @ Rx(A["graze"][2] * d + 1.5 * chew), None)
			b["Jaw"] = (Rx(-4 - 4 * chew), None)

	def do_startle(self, b, clip, t, f):
		"""Freezes, crouches, leaps, lands, settles."""
		A, L = self.A, self.LEG
		k = lambda pts: spline(f, pts)
		rise = k([(0, 0), (3, 0.02), (7, -0.12), (10, -0.2), (12, -0.12), (14, 0.6), (16, 1.0), (18, 0.92), (20, 0.35), (21.5, -0.05), (23, -0.2), (26, 0.03), (29, -0.02), (32, 0)])
		h = A["hop"] * L
		rise = rise * (h if rise > 0 else min(h, L))
		pitch = k([(0, 0), (3, 4), (6, -2), (10, -6), (13, 12), (16, 6), (19, -6), (22, -8), (25, 2), (28, -1), (32, 0)])
		tw = A["twist"] * k([(0, 0), (13, 0), (15, 0.6), (17, 1), (19, 0.3), (21, -0.1), (24, 0), (32, 0)])
		b["Hips"] = (Rz(-0.6 * tw) @ Ry(tw) @ Rx(pitch), V(0, 0, rise))
		arch = k([(0, 0), (4, 3), (10, 6), (14, -6), (17, -8), (21, 4), (25, -1), (32, 0)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Ry(-0.5 * tw) @ Rx(0.7 * arch), None)
		shake = k([(0, 0), (22, 0), (24, 12), (26, -9), (28, 4), (30, -1), (32, 0)])
		b["Neck"] = (Rz(0.4 * shake) @ Rx(k([(0, 0), (2, 12), (6, 10), (10, 2), (14, 8), (17, 5), (21, -8), (24, 5), (28, -1), (32, 0)])), None)
		b["Head"] = (Rz(shake) @ Rx(k([(0, 0), (2, 4), (8, 0), (14, -4), (17, 6), (21, 6), (24, -4), (32, 0)])), None)
		b["Jaw"] = (Rx(k([(0, 0), (2, -14), (8, -8), (13, -20), (18, -14), (22, 0), (32, 0)])), None)

	def do_struggle(self, b, clip, t, f):
		L = self.LEG
		k = lambda pts: spline(f, pts, 24)
		pitch = k([(0, 0), (2, 4), (4, -13), (6, -9), (9, 4), (12, 0), (14, 4), (16, -13), (18, -9), (21, 4)])
		rise = k([(0, 0), (2, 0.02), (4, 0.16), (6, 0.1), (9, -0.03), (12, 0), (14, 0.02), (16, 0.16), (18, 0.1), (21, -0.03)])
		roll = k([(0, 0), (4, 11), (8, 4), (12, 0), (16, -11), (20, -4)])
		yaw = k([(0, 0), (4, 10), (8, 3), (12, 0), (16, -10), (20, -3)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), V(0, 0, rise * L))
		arch = k([(0, 0), (3, -4), (5, 6), (9, -2), (12, 0), (15, -4), (17, 6), (21, -2)])
		b["Spine"] = (Rz(-0.5 * yaw) @ Rx(arch), None)
		b["Chest"] = (Rz(-0.5 * yaw) @ Rx(0.6 * arch), None)
		side = k([(0, 0), (3, -20), (7, -8), (11, 18), (15, 22), (19, 4), (22, -14)])
		b["Neck"] = (Rz(0.7 * side) @ Rx(k([(0, 0), (4, 12), (8, -10), (12, 5), (16, 12), (20, -8)])), None)
		b["Head"] = (Rz(0.8 * side) @ Ry(-0.4 * side) @ Rx(k([(0, 0), (4, -6), (9, 8), (14, -6), (19, 8)])), None)
		b["Jaw"] = (Rx(k([(0, -6), (4, -22), (8, -8), (12, -8), (16, -24), (20, -8)])), None)

	def do_exhausted(self, b, clip, t, f):
		A, L = self.A, self.LEG
		th = TAU * t * 6
		br = math.sin(th) + 0.3 * math.sin(2 * th)
		shift = math.sin(TAU * t)
		b["Hips"] = (Ry(1.8 * shift) @ Rx(-1 + 0.4 * br), V(0.02 * L * shift, 0, -A["sink"] * L + 0.01 * L * br))
		b["Spine"] = (Rx(-2 + 1.8 * br), V(0, 0, 0.014 * L * br))
		b["Chest"] = (Rx(-5 + 1.5 * br), V(0, 0, -0.03 * L + 0.012 * L * br))
		b["Neck"] = (Rz(4 * math.sin(TAU * t - 0.4)) @ Rx(-13 + 2 * math.sin(th - 0.7)), None)
		b["Head"] = (Rz(4 * math.sin(TAU * t - 1.0)) @ Ry(3 * shift) @ Rx(-9 + 2 * math.sin(th - 1.2)), None)
		b["Jaw"] = (Rx(-9 - 5 * math.sin(th - 0.4)), None)
