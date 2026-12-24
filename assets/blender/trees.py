"""Farmerville tree and bush generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/trees.py                # textures + export + check
    /tmp/bvenv/bin/python assets/blender/trees.py --preview      # ...and preview renders
    /tmp/bvenv/bin/python assets/blender/trees.py --only Tree_Oak_Large --preview

Each asset is built procedurally (seeded, so it is reproducible):

  * "Trunk"  - tapered, gently curving tubes for stems, branches and twigs with
               a painted bark texture (opaque).
  * "Leaves" - clusters of crossed, slightly cupped leaf cards using a painted
               leaf-cluster atlas with alpha (see tree_textures.py), plus a few
               solid inner core clumps that use the opaque centre of the atlas
               cells so the canopy never looks see-through. Cards are
               double-sided (real back faces, Roblox has no reliable
               double-sided alpha) and their normals are bent to the canopy
               ellipsoid, so the canopy lights like one soft volume.

Units: 1 m in Blender = 1 stud in Roblox. Origin = bottom centre, ground at z=0.
Exports glTF binary (Y-up) to assets/Trees/<Name>.glb and assets/Bushes/<Name>.glb.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tree_textures as TT  # noqa: E402
from glb_names import name_single_mesh  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_TREES = os.path.join(ROOT, "Trees")
OUT_BUSHES = os.path.join(ROOT, "Bushes")
OUT_PREV = os.path.join(ROOT, "previews")

UP = Vector((0, 0, 1))


# ---------------------------------------------------------------------------
# Mesh building
# ---------------------------------------------------------------------------

class MeshBuilder:
	"""Collects faces with per-corner UVs and normals."""

	def __init__(self):
		self.verts: list[Vector] = []
		self.faces: list[tuple] = []
		self.uvs: list[list] = []
		self.nors: list[list] = []

	def v(self, p) -> int:
		self.verts.append(Vector(p))
		return len(self.verts) - 1

	def face(self, idx, uv, nor):
		self.faces.append(tuple(idx))
		self.uvs.append([tuple(u) for u in uv])
		self.nors.append([Vector(n).normalized() for n in nor])

	def tris(self) -> int:
		return sum(len(f) - 2 for f in self.faces)

	def clamp_ground(self, z0=0.0):
		for p in self.verts:
			if p.z < z0:
				p.z = z0

	def to_object(self, name: str, material, foliage=False) -> bpy.types.Object:
		me = bpy.data.meshes.new(name)
		me.from_pydata([tuple(p) for p in self.verts], [], self.faces)
		me.update()
		uvl = me.uv_layers.new(name="UVMap")
		li = 0
		loop_normals = []
		for fi, poly in enumerate(me.polygons):
			for k, loop_index in enumerate(poly.loop_indices):
				uvl.data[loop_index].uv = self.uvs[fi][k]
		# from_pydata keeps polygon/loop order, so normals map 1:1.
		for fi, poly in enumerate(me.polygons):
			for k in range(poly.loop_total):
				loop_normals.append(tuple(self.nors[fi][k]))
				li += 1
		if foliage:
			loop_normals = foliage_loop_normals(me, loop_normals)
		me.shade_smooth()
		me.normals_split_custom_set(loop_normals)
		me.materials.append(material)
		ob = bpy.data.objects.new(name, me)
		bpy.context.scene.collection.objects.link(ob)
		return ob


# Foliage normals. Roblox lights each leaf card with its vertex normals, so a
# card whose normal points down or edge-on reads as a dark patch that flips to
# light as the camera moves. The canopy normals (ellipsoid / lobes, see Canopy)
# are remapped into the upper hemisphere: straight-down becomes a little above
# the horizon, the sides lean up, the top stays up. The painted tone rows in the
# atlas still keep the underside darker. Both copies of every card keep the same
# normal, except that each normal is kept at least FACE_SAFE_DOT on its own
# face's side (never edge-on or behind the face), so renderers that flip normals
# by face side can't flip them.
CANOPY_Z_MIN = 0.06  # z of the remapped normal for a straight-down canopy normal
FACE_SAFE_DOT = 0.15


def canopy_up(n: Vector) -> Vector:
	n = n.normalized()
	z = CANOPY_Z_MIN + (1 - CANOPY_Z_MIN) * (n.z + 1) / 2
	h = Vector((n.x, n.y, 0))
	if h.length < 1e-6:
		return UP.copy() if n.z > 0 else Vector((1, 0, 0)) * math.sqrt(1 - z * z) + UP * z
	return h.normalized() * math.sqrt(max(0.0, 1 - z * z)) + UP * z


def face_safe(n: Vector, fn: Vector, min_dot=FACE_SAFE_DOT) -> Vector:
	"""Smallest tilt of unit normal n toward face normal fn so that n.fn >= min_dot."""
	d = n.dot(fn)
	if d >= min_dot:
		return n
	if 1 - d * d < 1e-6:
		return fn.copy()
	t = -d + min_dot * math.sqrt((1 - d * d) / (1 - min_dot * min_dot))
	m = n + fn * t
	m = m.normalized() if m.length > 1e-6 else fn.copy()
	if m.z < 0 and n.z >= 0:
		# Don't let the tilt drop a foliage normal below the horizon when the
		# face still leans sideways enough (cards facing down-and-out): tilt
		# toward the face's horizontal direction instead, which keeps z >= 0.
		h = Vector((fn.x, fn.y, 0))
		if h.length > min_dot * 1.05:
			h.normalize()
			lo, hi = 0.0, 1000.0
			for _ in range(40):
				mid = (lo + hi) / 2
				if (n + h * mid).normalized().dot(fn) >= min_dot:
					hi = mid
				else:
					lo = mid
			return (n + h * hi).normalized()
	return m


def foliage_loop_normals(me, loop_normals):
	out = []
	li = 0
	for poly in me.polygons:
		fn = poly.normal.copy()
		for _ in range(poly.loop_total):
			out.append(tuple(face_safe(canopy_up(Vector(loop_normals[li])), fn)))
			li += 1
	return out


def bezier(p0, p1, p2, p3, n):
	pts = []
	for i in range(n + 1):
		t = i / n
		a = (1 - t) ** 3
		b = 3 * (1 - t) ** 2 * t
		c = 3 * (1 - t) * t * t
		d = t ** 3
		pts.append(p0 * a + p1 * b + p2 * c + p3 * d)
	return pts


def add_tube(mb: MeshBuilder, pts, radii, sides, v_scale=6.0, cap_tip=True):
	"""Tapered tube along a polyline with parallel-transport frames."""
	n = len(pts)
	tangents = []
	for i in range(n):
		a = pts[max(0, i - 1)]
		b = pts[min(n - 1, i + 1)]
		tangents.append((b - a).normalized())
	# Initial frame.
	t0 = tangents[0]
	ref = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
	nrm = t0.cross(ref).normalized()
	frames = []
	for i in range(n):
		t = tangents[i]
		if i > 0:
			# Transport previous normal.
			nrm = (nrm - t * nrm.dot(t)).normalized()
		b = t.cross(nrm).normalized()
		frames.append((nrm.copy(), b))
	# Arc length for v.
	s = [0.0]
	for i in range(1, n):
		s.append(s[-1] + (pts[i] - pts[i - 1]).length)
	circ = 2 * math.pi * max(radii[0], 0.05)
	urep = max(1, round(circ / 3.0))
	rings = []
	for i in range(n):
		nrm, b = frames[i]
		ring = []
		for j in range(sides):
			ang = j / sides * math.tau
			d = nrm * math.cos(ang) + b * math.sin(ang)
			ring.append((mb.v(pts[i] + d * radii[i]), d))
		rings.append(ring)
	for i in range(n - 1):
		for j in range(sides):
			j2 = (j + 1) % sides
			a, da = rings[i][j]
			bb, db = rings[i][j2]
			c, dc = rings[i + 1][j2]
			d, dd = rings[i + 1][j]
			u0 = j / sides * urep
			u1 = (j + 1) / sides * urep
			v0 = s[i] / v_scale
			v1 = s[i + 1] / v_scale
			mb.face((a, bb, c, d), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [da, db, dc, dd])
	if cap_tip:
		tip = pts[-1] + tangents[-1] * radii[-1] * 2
		ti = mb.v(tip)
		vt = (s[-1] + radii[-1] * 2) / v_scale
		for j in range(sides):
			j2 = (j + 1) % sides
			a, da = rings[-1][j]
			bb, db = rings[-1][j2]
			mb.face((a, bb, ti), [(j / sides * urep, s[-1] / v_scale), ((j + 1) / sides * urep, s[-1] / v_scale), ((j + 0.5) / sides * urep, vt)], [da, db, tangents[-1]])


# ---------------------------------------------------------------------------
# Foliage
# ---------------------------------------------------------------------------

class Canopy:
	"""An ellipsoid used for normal bending and tone selection."""

	def __init__(self, centre: Vector, radii: Vector):
		self.c = Vector(centre)
		self.r = Vector(radii)

	def normal(self, p: Vector) -> Vector:
		d = p - self.c
		g = Vector((d.x / self.r.x ** 2, d.y / self.r.y ** 2, d.z / self.r.z ** 2))
		if g.length < 1e-6:
			return UP.copy()
		g.normalize()
		# Bias slightly upward: the sky lights canopies from above.
		return (g + UP * 0.25).normalized()

	def zn(self, p: Vector) -> float:
		return (p.z - self.c.z) / self.r.z

	def ndist(self, p: Vector) -> float:
		d = p - self.c
		return Vector((d.x / self.r.x, d.y / self.r.y, d.z / self.r.z)).length

	def inward(self, p: Vector) -> Vector:
		d = self.c - p
		return d.normalized() if d.length > 1e-6 else -UP


class LobedCanopy:
	"""A canopy made of several lobes (sub-ellipsoids). Each lobe is lit like
	its own soft clump (light top, deep underside) inside the overall volume,
	which is what gives the reference trees their cloud-of-clumps look."""

	def __init__(self, glob: Canopy, lobes: list):
		self.g = glob
		self.lobes = lobes
		self.c = glob.c

	def lobe(self, p: Vector) -> Canopy:
		return min(self.lobes, key=lambda l: l.ndist(p))

	def normal(self, p: Vector) -> Vector:
		return (self.lobe(p).normal(p) * 0.6 + self.g.normal(p) * 0.4).normalized()

	def zn(self, p: Vector) -> float:
		return 0.6 * self.lobe(p).zn(p) + 0.4 * self.g.zn(p)

	def inward(self, p: Vector) -> Vector:
		return (self.lobe(p).inward(p) * 0.7 + self.g.inward(p) * 0.3).normalized()

	def scatter(self, total: int, rng, min_dist: float, zmin=-0.45, ground=None):
		"""Cluster centres on the visible outer shell of every lobe."""
		pts = []
		area = [l.r.x * l.r.y + l.r.y * l.r.z + l.r.x * l.r.z for l in self.lobes]
		tot = sum(area)
		for l, a in zip(self.lobes, area):
			want = max(3, round(total * a / tot))
			got = 0
			tries = 0
			while got < want and tries < want * 300:
				tries += 1
				d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
				if d.length < 1e-6:
					continue
				d.normalize()
				if d.z < zmin:
					continue
				p = l.c + Vector((d.x * l.r.x, d.y * l.r.y, d.z * l.r.z)) * rng.uniform(0.7, 1.0)
				if ground is not None and p.z < ground:
					continue
				if any(o is not l and o.ndist(p) < 0.8 for o in self.lobes):
					continue
				if any((p - q).length < min_dist for q in pts):
					continue
				pts.append(p)
				got += 1
		return pts


def card_axes(m: Vector, rng: random.Random):
	"""Right/up axes for a card with normal m; up follows world up where possible."""
	up = UP - m * UP.dot(m)
	if up.length < 0.2:
		a = rng.uniform(0, math.tau)
		up = Vector((math.cos(a), math.sin(a), 0))
		up = up - m * up.dot(m)
	up.normalize()
	roll = rng.uniform(-0.35, 0.35)
	right = up.cross(m).normalized()
	up2 = (up * math.cos(roll) + right * math.sin(roll)).normalized()
	right2 = up2.cross(m).normalized()
	return right2, up2


def add_card(mb: MeshBuilder, canopy, centre: Vector, m: Vector, size: float, rect, rng, bend=0.18):
	"""A 3x3-vertex cupped leaf card, front and back faces, canopy normals."""
	right, up = card_axes(m, rng)
	inward = canopy.inward(centre)
	flip = rng.random() < 0.5
	u0, v0, u1, v1 = rect
	h = size * 0.5
	grid = []
	for gy in range(3):
		row = []
		for gx in range(3):
			x = gx - 1
			y = gy - 1
			p = centre + right * (x * h) + up * (y * h)
			p += inward * (bend * h * (x * x + y * y) * 0.5)
			uu = (x + 1) / 2
			if flip:
				uu = 1 - uu
			uv = (u0 + uu * (u1 - u0), v0 + (y + 1) / 2 * (v1 - v0))
			row.append((mb.v(p), uv, canopy.normal(p)))
		grid.append(row)
	for gy in range(2):
		for gx in range(2):
			a = grid[gy][gx]
			b = grid[gy][gx + 1]
			c = grid[gy + 1][gx + 1]
			d = grid[gy + 1][gx]
			quad = [a, b, c, d]
			mb.face([q[0] for q in quad], [q[1] for q in quad], [q[2] for q in quad])
			back = quad[::-1]
			# Back face: duplicate vertices so the face has its own normals.
			# (Offset a hair so ray tracers don't self-shadow the coincident pair.)
			idx = [mb.v(mb.verts[q[0]] - m * 0.02) for q in back]
			mb.face(idx, [q[1] for q in back], [q[2] for q in back])


def add_core(mb: MeshBuilder, canopy, centre: Vector, radii: Vector, rect_centre, rng, ground=None, subdiv=1):
	"""Solid, lumpy inner clump (icosphere-ish) textured with the opaque centre
	of an atlas cell. Hidden inside the cards; fills gaps."""
	import bmesh
	bm = bmesh.new()
	bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
	cu, cv, rad = rect_centre
	verts = {}
	for vtx in bm.verts:
		d = vtx.co.copy()
		lump = 1.0 + 0.16 * math.sin(d.x * 5.1 + rng.random() * 6) * math.sin(d.y * 4.3) + rng.uniform(-0.05, 0.05)
		p = centre + Vector((d.x * radii.x, d.y * radii.y, d.z * radii.z)) * lump
		if ground is not None and p.z < ground:
			p.z = ground
		uv = (cu + d.x * rad * 0.7 + d.z * rad * 0.2, cv + d.y * rad * 0.7 - d.z * rad * 0.2)
		verts[vtx.index] = (mb.v(p), uv, canopy.normal(p))
	for f in bm.faces:
		vs = [verts[v.index] for v in f.verts]
		mb.face([q[0] for q in vs], [q[1] for q in vs], [q[2] for q in vs])
	bm.free()


def tone_row(zn: float, rng) -> int:
	zn += rng.uniform(-0.25, 0.25)
	if zn > 0.15:
		return 0
	if zn < -0.35:
		return 2
	return 1


def cell(row, col, inset=0.01):
	return TT.cell_rect(row, col, inset)


def cell_centre(row, col):
	u0, v0, u1, v1 = TT.cell_rect(row, col, 0)
	return ((u0 + u1) / 2, (v0 + v1) / 2, (u1 - u0) * 0.2)


def scatter_shell(canopy: Canopy, count: int, rng, zmin=-0.6, shell=(0.62, 1.0), min_dist=0.0):
	pts = []
	tries = 0
	while len(pts) < count and tries < count * 200:
		tries += 1
		d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
		if d.length < 1e-6:
			continue
		d.normalize()
		if d.z < zmin:
			continue
		r = rng.uniform(*shell)
		p = canopy.c + Vector((d.x * canopy.r.x, d.y * canopy.r.y, d.z * canopy.r.z)) * r
		if min_dist and any((p - q).length < min_dist for q in pts):
			continue
		pts.append(p)
	return pts


def add_clusters(mb, canopy, centres, rng, size_range, cards=3, ground=None, top_boost=1.15, bend=0.18):
	for c in centres:
		n = canopy.normal(c)
		row = tone_row(canopy.zn(c), rng)
		s = rng.uniform(*size_range) * (top_boost if row == 0 else 1.0)
		if ground is not None:
			s = min(s, max(1.0, (c.z - ground) * 2.4))
		for k in range(cards):
			if k == 0:
				# Mostly facing out, tilted so canopy tops don't form flat lids.
				t = n.orthogonal().normalized()
				ang = rng.uniform(0, math.tau)
				tilt = (t * math.cos(ang) + n.cross(t) * math.sin(ang)) * rng.uniform(0.35, 0.75)
				m = (n + tilt).normalized()
			else:
				# Planes containing the outward normal, spread around it.
				t = n.orthogonal().normalized()
				ang = k * math.pi / cards + rng.uniform(-0.3, 0.3)
				b = n.cross(t)
				m = (t * math.cos(ang) + b * math.sin(ang)).normalized()
				m = (m + n * rng.uniform(0.4, 0.9)).normalized()
			col = rng.randrange(3)
			off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * s * 0.12
			add_card(mb, canopy, c + off, m, s * rng.uniform(0.85, 1.1), cell(row, col), rng, bend=bend)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

_mat_cache = {}


def material(name: str, image_path: str, alpha: bool):
	key = (name, image_path)
	if key in _mat_cache:
		return _mat_cache[key]
	mat = bpy.data.materials.new(name)
	mat.use_nodes = True
	nt = mat.node_tree
	bsdf = nt.nodes.get("Principled BSDF")
	img = bpy.data.images.load(image_path, check_existing=True)
	tex = nt.nodes.new("ShaderNodeTexImage")
	tex.image = img
	tex.location = (-400, 200)
	nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
	bsdf.inputs["Roughness"].default_value = 0.9
	bsdf.inputs["Metallic"].default_value = 0.0
	if "Specular IOR Level" in bsdf.inputs:
		bsdf.inputs["Specular IOR Level"].default_value = 0.25
	if alpha:
		nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
		mat.surface_render_method = "BLENDED"
		mat.use_backface_culling = True
	else:
		mat.use_backface_culling = True  # closed tubes: single-sided
	_mat_cache[key] = mat
	return mat


def tex_path(name):
	return os.path.join(TT.TEX_DIR, name + ".png")


# ---------------------------------------------------------------------------
# Trees
# ---------------------------------------------------------------------------

def build_tree(spec: dict):
	rng = random.Random(spec["seed"])
	H = spec["height"]
	trunk = MeshBuilder()
	leaves = MeshBuilder()
	cz = spec["canopy_z"]
	rad = Vector(spec["canopy_r"])
	lean = Vector((spec.get("lean", (0, 0))[0], spec.get("lean", (0, 0))[1], 0))
	canopy = Canopy(Vector((lean.x, lean.y, cz)), rad)
	nst = spec["stems"]
	tr = spec["trunk_r"]
	split = spec["split"]
	anchors = []
	a_base = rng.uniform(0, math.tau)
	stem_tops = []
	for i in range(nst):
		a = a_base + i * math.tau / nst + rng.uniform(-0.4, 0.4)
		dirv = Vector((math.cos(a), math.sin(a), 0))
		r0 = tr * (1.0 if i == 0 else rng.uniform(0.6, 0.8)) / (1 if nst == 1 else 1.15)
		base = dirv * (spec.get("stem_spread", 0.4) * (0 if nst == 1 else 1))
		zs = split * H * (1.0 if i == 0 else rng.uniform(0.75, 0.95))
		top = lean + dirv * (rad.x * spec.get("stem_out", 0.22)) + Vector((0, 0, zs))
		if nst == 1:
			top = lean + Vector((0, 0, zs))
		bend = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * spec.get("wiggle", 0.8)
		p0 = base
		p1 = base + Vector((0, 0, zs * 0.35)) + bend
		p2 = top - Vector((0, 0, zs * 0.3)) - bend * 0.5
		pts = bezier(p0, p1, p2, top, 9)
		# Root flare.
		radii = []
		for k, p in enumerate(pts):
			t = k / (len(pts) - 1)
			flare = 1.0 + 0.6 * max(0.0, 1 - t * 5) ** 2
			radii.append(r0 * (1 - 0.35 * t) * flare)
		pts[0] = pts[0] - Vector((0, 0, 0.3))  # start just below ground, clamped later
		add_tube(trunk, pts, radii, 8, cap_tip=False)
		stem_tops.append((top, (top - pts[-3]).normalized(), radii[-1], a))

	# Main branches from each stem top.
	main_tips = []
	for (top, tdir, r_top, a) in stem_tops:
		nb = spec["branches"]
		for j in range(nb):
			if j == 0:
				target = canopy.c + Vector((rng.uniform(-0.15, 0.15) * rad.x, rng.uniform(-0.15, 0.15) * rad.y, rad.z * rng.uniform(0.45, 0.7)))
				# lean toward the stem's side
				target += Vector((math.cos(a), math.sin(a), 0)) * rad.x * 0.15
			else:
				az = a + (j - (nb - 1) / 2) * spec.get("branch_spread", 1.1) + rng.uniform(-0.3, 0.3)
				k = rng.uniform(0.5, 0.82)
				target = canopy.c + Vector((math.cos(az) * rad.x * k, math.sin(az) * rad.y * k, rad.z * rng.uniform(-0.25, 0.45)))
			L = (target - top).length
			p1 = top + tdir * L * 0.35
			p2 = target - (target - top).normalized() * L * 0.25 - Vector((0, 0, L * 0.12))
			pts = bezier(top - tdir * r_top, p1, p2, target, 6)
			r0 = r_top * rng.uniform(0.65, 0.8)
			radii = [r0 * (1 - 0.82 * (k / 6)) for k in range(7)]
			add_tube(trunk, pts, radii, 6)
			main_tips.append(target)
			anchors.append(target)
			# Twigs.
			for _ in range(spec.get("twigs", 3)):
				t = rng.uniform(0.4, 0.9)
				ti = int(t * 6)
				sp = pts[ti]
				out = (sp - canopy.c)
				out.z = 0
				out = out.normalized() if out.length > 1e-3 else Vector((1, 0, 0))
				jitter = Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(0.1, 0.9)))
				tl = rng.uniform(0.25, 0.45) * rad.x
				end = sp + (out + jitter).normalized() * tl
				mid = (sp + end) / 2 + Vector((0, 0, tl * 0.1))
				tw = bezier(sp, mid, mid, end, 3)
				rr = max(0.06, radii[ti] * 0.55)
				add_tube(trunk, tw, [rr * (1 - 0.7 * (k / 3)) for k in range(4)], 4)
				anchors.append(end)
	trunk.clamp_ground(0.0)

	# Foliage lobes: one per main branch tip, plus extra ones at twig ends and
	# a crown lobe, so the canopy reads as a cloud of soft clumps.
	cs0, cs1 = spec["card"]
	lr = spec.get("lobe_r", 0.45) * (rad.x + rad.y) / 2
	centres = [t + Vector((0, 0, lr * 0.2)) for t in main_tips]
	centres.append(canopy.c + Vector((0, 0, rad.z * 0.5)))
	extra = [a for a in anchors if a not in main_tips]
	rng.shuffle(extra)
	for a in extra:
		if len(centres) >= spec.get("lobes", 10):
			break
		if all((a - c).length > lr * 0.9 for c in centres):
			centres.append(a)
	lobes = []
	for c in centres:
		k = rng.uniform(0.85, 1.15)
		lobes.append(Canopy(c, Vector((lr * k, lr * k * rng.uniform(0.9, 1.1), lr * k * 0.82))))
	lc = LobedCanopy(canopy, lobes)
	pts = lc.scatter(spec["clusters"], rng, cs0 * 0.36, zmin=spec.get("zmin", -0.5))
	add_clusters(leaves, lc, pts, rng, (cs0, cs1), cards=3)
	for l in lobes:
		add_core(leaves, lc, l.c - Vector((0, 0, l.r.z * 0.1)), l.r * 0.42, cell_centre(1, rng.randrange(3)), rng)
	return trunk, leaves


def build_bush(spec: dict):
	rng = random.Random(spec["seed"])
	leaves = MeshBuilder()
	w, h = spec["width"], spec["height"]
	rad = Vector((w * 0.5 * 0.72, w * 0.5 * 0.72 * spec.get("depth", 0.9), h * 0.55))
	canopy = Canopy(Vector((0, 0, h * 0.42)), rad)
	cs0, cs1 = spec["card"]
	# A central lobe and a ring of smaller ones: lumpy, fluffy silhouette.
	lobes = [Canopy(Vector((0, 0, h * 0.5)), Vector((rad.x * 0.62, rad.y * 0.62, h * 0.42)))]
	nl = spec.get("lobes", 4)
	a0 = rng.uniform(0, math.tau)
	for i in range(nl):
		a = a0 + i * math.tau / nl + rng.uniform(-0.3, 0.3)
		k = rng.uniform(0.85, 1.1)
		lr = min(rad.x, rad.y) * 0.5 * k
		c = Vector((math.cos(a) * rad.x * 0.48, math.sin(a) * rad.y * 0.48, max(lr * 0.75, h * 0.32)))
		lobes.append(Canopy(c, Vector((lr, lr, min(lr, h * 0.4)))))
	lc = LobedCanopy(canopy, lobes)
	pts = lc.scatter(spec["clusters"], rng, cs0 * 0.33, zmin=-0.35, ground=cs0 * 0.3)
	add_clusters(leaves, lc, pts, rng, (cs0, cs1), cards=spec.get("cards", 2), ground=0.0, top_boost=1.0, bend=0.12)
	for l in lobes:
		add_core(leaves, lc, l.c - Vector((0, 0, l.r.z * 0.15)), l.r * 0.55, cell_centre(2, rng.randrange(3)), rng, ground=0.0)
	leaves.clamp_ground(0.0)
	return None, leaves


# ---------------------------------------------------------------------------
# Asset table
# ---------------------------------------------------------------------------

TREES = {
	"Tree_Broadleaf_A": dict(seed=11, height=36, stems=3, stem_spread=0.35, stem_out=0.18, split=0.42, trunk_r=0.95,
		canopy_z=24.5, canopy_r=(13, 12, 10.5), branches=3, twigs=3, clusters=58, card=(8.0, 10.9), palette="green", bark="brown"),
	"Tree_Broadleaf_B": dict(seed=23, height=40, stems=1, split=0.36, trunk_r=1.15,
		canopy_z=27, canopy_r=(12, 12, 12.5), branches=5, branch_spread=1.25, twigs=3, clusters=66, card=(8.0, 10.9), palette="green", bark="brown"),
	"Tree_Broadleaf_C": dict(seed=37, height=33, stems=2, stem_spread=0.5, stem_out=0.3, split=0.38, trunk_r=0.95, lean=(2.0, 0.5),
		canopy_z=23, canopy_r=(15, 12, 9.5), branches=3, twigs=3, clusters=60, card=(8.0, 10.9), palette="green", bark="brown"),
	"Tree_Oak_Large": dict(seed=41, height=48, stems=1, split=0.27, trunk_r=2.0, wiggle=0.6,
		canopy_z=32, canopy_r=(21, 20, 15), branches=6, branch_spread=1.05, twigs=4, clusters=121, card=(10.3, 13.8), palette="oak", bark="brown", cores=6, lobes=14),
	"Tree_Autumn_A": dict(seed=53, height=34, stems=2, stem_spread=0.4, stem_out=0.2, split=0.45, trunk_r=0.9,
		canopy_z=23.5, canopy_r=(12.5, 11.5, 10), branches=3, twigs=3, clusters=56, card=(8.0, 10.3), palette="autumn", bark="brown"),
	"Tree_Autumn_B": dict(seed=67, height=38, stems=1, split=0.4, trunk_r=1.0, wiggle=1.2,
		canopy_z=26, canopy_r=(13, 12.5, 11.5), branches=5, twigs=3, clusters=64, card=(8.0, 10.9), palette="autumn", bark="brown"),
	"Tree_Blossom_A": dict(seed=79, height=28, stems=2, stem_spread=0.3, stem_out=0.3, split=0.33, trunk_r=0.85, wiggle=1.4,
		canopy_z=19, canopy_r=(14, 13, 8.5), branches=3, branch_spread=1.3, twigs=3, clusters=56, card=(6.9, 9.2), palette="blossom", bark="brown", zmin=-0.45),
	"Tree_Birch_A": dict(seed=83, height=38, stems=3, stem_spread=0.6, stem_out=0.25, split=0.5, trunk_r=0.6, wiggle=0.6,
		canopy_z=27, canopy_r=(8.5, 8, 11), branches=3, branch_spread=1.0, twigs=2, clusters=51, card=(6.3, 8.6), palette="birch", bark="birch", cores=4),
	"Tree_Young_A": dict(seed=97, height=16, stems=1, split=0.45, trunk_r=0.42, wiggle=0.4,
		canopy_z=11, canopy_r=(5.2, 5, 4.8), branches=3, twigs=2, clusters=22, card=(4.1, 5.3), palette="green", bark="brown", cores=3),
	# Round 13 (more scenery): a wide round broadleaf, a tall oval linden-like
	# broadleaf and a second young tree, all in the green palette.
	"Tree_Broadleaf_D": dict(seed=151, height=34, stems=2, stem_spread=0.45, stem_out=0.22, split=0.36, trunk_r=1.0, wiggle=0.8,
		canopy_z=22, canopy_r=(15.5, 14.5, 10), branches=4, branch_spread=1.2, twigs=3, clusters=70, card=(8.0, 10.9), palette="green", bark="brown", lobes=9),
	"Tree_Broadleaf_Tall": dict(seed=163, height=44, stems=1, split=0.3, trunk_r=1.05, wiggle=0.5,
		canopy_z=28, canopy_r=(11, 10.5, 13), branches=5, branch_spread=1.05, twigs=3, clusters=64, card=(7.6, 10.2), palette="green", bark="brown"),
	"Tree_Young_B": dict(seed=173, height=18, stems=2, stem_spread=0.35, stem_out=0.2, split=0.5, trunk_r=0.4, wiggle=0.6,
		canopy_z=12.5, canopy_r=(6.2, 5.6, 5.2), branches=3, twigs=2, clusters=26, card=(4.1, 5.3), palette="green", bark="brown", cores=3),
}

BUSHES = {
	"Bush_Round_A": dict(seed=101, width=7.0, height=4.8, clusters=36, card=(2.7, 3.6), palette="green"),
	"Bush_Round_B": dict(seed=113, width=5.0, height=4.0, clusters=28, card=(2.2, 2.9), palette="oak"),
	"Bush_Flowering_Pink": dict(seed=127, width=6.0, height=4.2, clusters=32, card=(2.5, 3.2), palette="flower_pink"),
	"Bush_Flowering_White": dict(seed=131, width=6.0, height=4.0, clusters=32, card=(2.5, 3.2), palette="flower_white"),
	"Bush_Autumn_A": dict(seed=139, width=6.5, height=4.6, clusters=36, card=(2.6, 3.4), palette="autumn"),
	"Bush_Low_A": dict(seed=149, width=9.0, height=2.6, depth=0.75, clusters=39, card=(2.4, 3.1), palette="green"),
	"Bush_Round_C": dict(seed=181, width=6.0, height=5.2, clusters=34, card=(2.5, 3.3), palette="green", lobes=5),
	"Bush_Flowering_Mixed": dict(seed=191, width=7.5, height=3.6, depth=0.8, clusters=36, card=(2.4, 3.1), palette="flower_white", lobes=5),
}


def clear_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)
	_mat_cache.clear()


def make_asset(name: str, spec: dict, kind: str):
	if kind == "tree":
		trunk_mb, leaf_mb = build_tree(spec)
	else:
		trunk_mb, leaf_mb = build_bush(spec)
	# Fit to the intended size in studs (leaf cards overshoot the skeleton).
	mbs = [m for m in (trunk_mb, leaf_mb) if m is not None]
	allv = [p for m in mbs for p in m.verts]
	zmax = max(p.z for p in allv)
	if kind == "tree":
		sx = sy = sz = spec["height"] / zmax
	else:
		w = max(max(p.x for p in allv) - min(p.x for p in allv), max(p.y for p in allv) - min(p.y for p in allv))
		sx = sy = spec["width"] / w
		sz = spec["height"] / zmax
	for p in allv:
		p.x *= sx
		p.y *= sy
		p.z *= sz
	objs = []
	if trunk_mb is not None:
		bark = material(f"Bark_{spec['bark']}", tex_path(f"Bark_{spec['bark']}"), alpha=False)
		objs.append(trunk_mb.to_object("Trunk", bark))
	leafmat = material(f"Leaves_{spec['palette']}", tex_path(f"Leaves_{spec['palette']}"), alpha=True)
	objs.append(leaf_mb.to_object("Leaves", leafmat, foliage=True))
	return objs


def export_asset(name: str, objs, folder: str) -> str:
	os.makedirs(folder, exist_ok=True)
	bpy.context.scene.name = name
	bpy.ops.object.select_all(action="DESELECT")
	for o in objs:
		o.select_set(True)
	bpy.context.view_layer.objects.active = objs[0]
	path = os.path.join(folder, name + ".glb")
	bpy.ops.export_scene.gltf(
		filepath=path,
		export_format="GLB",
		use_selection=True,
		export_apply=True,
		export_yup=True,
		export_normals=True,
		export_materials="EXPORT",
		export_image_format="AUTO",
		export_animations=False,
	)
	name_single_mesh(path)  # bushes: lone mesh -> node/mesh named after the file
	return path


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verify(paths):
	rows = []
	for path in paths:
		clear_scene()
		bpy.ops.import_scene.gltf(filepath=path)
		name = os.path.splitext(os.path.basename(path))[0]
		info = []
		minz, maxz = 1e9, -1e9
		minx = miny = 1e9
		maxx = maxy = -1e9
		ok = True
		for o in bpy.data.objects:
			if o.type != "MESH":
				continue
			me = o.data
			me.calc_loop_triangles()
			tri = len(me.loop_triangles)
			for v in me.vertices:
				w = o.matrix_world @ v.co
				minz, maxz = min(minz, w.z), max(maxz, w.z)
				minx, maxx = min(minx, w.x), max(maxx, w.x)
				miny, maxy = min(miny, w.y), max(maxy, w.y)
			imgs = []
			for m in me.materials:
				if m and m.use_nodes:
					imgs += [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
			info.append(f"{o.name}:{tri}tri[{','.join(imgs) or 'NO TEXTURE'}]")
			if tri >= 20000 or not imgs or o.name not in ("Trunk", "Leaves", name):
				ok = False
		cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
		if abs(minz) > 0.02:
			ok = False
		size = os.path.getsize(path) / 1024
		rows.append((name, maxz - minz, maxx - minx, maxy - miny, minz, cx, cy, " ".join(sorted(info)), size, ok))
	print()
	print(f"{'asset':24} {'height':>7} {'width':>7} {'depth':>7} {'minZ':>6} {'ctrX':>6} {'ctrY':>6}  {'KB':>6}  ok  objects")
	for r in rows:
		print(f"{r[0]:24} {r[1]:7.2f} {r[2]:7.2f} {r[3]:7.2f} {r[4]:6.2f} {r[5]:6.2f} {r[6]:6.2f}  {r[8]:6.0f}  {'OK' if r[9] else 'BAD'}  {r[7]}")
	return rows


# ---------------------------------------------------------------------------
# Preview rendering
# ---------------------------------------------------------------------------

def setup_render_scene(res=(1600, 640), samples=40):
	sc = bpy.context.scene
	sc.render.engine = "CYCLES"
	sc.cycles.device = "CPU"
	sc.cycles.samples = samples
	sc.cycles.use_denoising = True
	sc.cycles.max_bounces = 6
	sc.cycles.transparent_max_bounces = 48
	sc.render.threads_mode = "FIXED"
	sc.render.threads = 2
	sc.render.resolution_x, sc.render.resolution_y = res
	sc.render.resolution_percentage = 100
	sc.view_settings.view_transform = "Standard"
	sc.view_settings.look = "None"
	sc.view_settings.exposure = 0.0
	# Sky: soft blue gradient.
	world = bpy.data.worlds.new("Sky")
	world.use_nodes = True
	nt = world.node_tree
	bg = nt.nodes["Background"]
	grad_tc = nt.nodes.new("ShaderNodeTexCoord")
	sep = nt.nodes.new("ShaderNodeSeparateXYZ")
	ramp = nt.nodes.new("ShaderNodeValToRGB")
	nt.links.new(grad_tc.outputs["Generated"], sep.inputs[0])
	nt.links.new(sep.outputs["Z"], ramp.inputs[0])
	ramp.color_ramp.elements[0].position = 0.5
	ramp.color_ramp.elements[0].color = (0.5, 0.72, 1.0, 1)
	ramp.color_ramp.elements[1].position = 0.7
	ramp.color_ramp.elements[1].color = (0.12, 0.38, 0.9, 1)
	nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
	bg.inputs["Strength"].default_value = 1.8
	# The camera sees the sky at a calmer strength than the light it casts.
	bg2 = nt.nodes.new("ShaderNodeBackground")
	nt.links.new(ramp.outputs["Color"], bg2.inputs["Color"])
	bg2.inputs["Strength"].default_value = 0.9
	lp = nt.nodes.new("ShaderNodeLightPath")
	mix = nt.nodes.new("ShaderNodeMixShader")
	nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
	nt.links.new(bg.outputs["Background"], mix.inputs[1])
	nt.links.new(bg2.outputs["Background"], mix.inputs[2])
	nt.links.new(mix.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])
	sc.world = world
	# Soft sun.
	sun_d = bpy.data.lights.new("Sun", "SUN")
	sun_d.energy = 4.0
	sun_d.angle = math.radians(12)
	sun_d.color = (1.0, 0.96, 0.88)
	sun = bpy.data.objects.new("Sun", sun_d)
	sun.rotation_euler = (math.radians(50), 0, math.radians(35))
	sc.collection.objects.link(sun)
	# Ground.
	bpy.ops.mesh.primitive_plane_add(size=2000, location=(0, 0, 0))
	g = bpy.context.active_object
	g.name = "Ground"
	gm = bpy.data.materials.new("Ground")
	gm.use_nodes = True
	b = gm.node_tree.nodes["Principled BSDF"]
	b.inputs["Base Color"].default_value = (0.2, 0.45, 0.07, 1)
	b.inputs["Roughness"].default_value = 1.0
	g.data.materials.append(gm)


def render_camera(loc, target, lens=50, path=None):
	sc = bpy.context.scene
	cam_d = bpy.data.cameras.new("Cam")
	cam_d.lens = lens
	cam = bpy.data.objects.new("Cam", cam_d)
	sc.collection.objects.link(cam)
	cam.location = loc
	d = Vector(target) - Vector(loc)
	cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	sc.render.filepath = path
	bpy.ops.render.render(write_still=True)
	bpy.data.objects.remove(cam)


def lineup(table, kind, gap, path, cam_dist, cam_h, lens=50, res=(1600, 640), samples=40, names=None, rows=1, row_gap=0.0):
	"""All assets side by side (staggered in `rows` rows, back rows further away)."""
	clear_scene()
	setup_render_scene(res, samples)
	names = names or list(table.keys())
	per_row = math.ceil(len(names) / rows)
	maxh = 0
	for r in range(rows):
		row_names = names[r::rows] if rows > 1 else names
		built, widths = [], []
		for name in row_names:
			objs = make_asset(name, table[name], kind)
			xs = [(o.matrix_world @ v.co).x for o in objs for v in o.data.vertices]
			widths.append(max(xs) - min(xs))
			built.append(objs)
		total = sum(widths) + gap * (len(row_names) - 1)
		x = -total / 2 + ((sum(widths) / len(widths) + gap) * 0.5 if r % 2 else 0)
		for objs, w in zip(built, widths):
			x += w / 2
			for o in objs:
				o.location.x = x
				o.location.y = r * row_gap
				maxh = max(maxh, max((o.matrix_world @ v.co).z for v in o.data.vertices))
			x += w / 2 + gap
	render_camera((0, -cam_dist, cam_h), (0, rows * row_gap * 0.3, maxh * 0.42), lens, path)


def main():
	args = sys.argv[1:]
	only = None
	if "--only" in args:
		only = args[args.index("--only") + 1].split(",")
	if "--no-textures" not in args:
		TT.make_all()
	paths = []
	if "--no-export" not in args:
		for table, kind, folder in ((TREES, "tree", OUT_TREES), (BUSHES, "bush", OUT_BUSHES)):
			for name, spec in table.items():
				if only and name not in only:
					continue
				clear_scene()
				objs = make_asset(name, spec, kind)
				print(name, {o.name: len(o.data.polygons) for o in objs})
				paths.append(export_asset(name, objs, folder))
		verify(paths)
	if "--preview" in args or "--close" in args or "--bushes" in args or "--trees" in args:
		os.makedirs(OUT_PREV, exist_ok=True)
		if "--preview" in args or "--trees" in args:
			lineup(TREES, "tree", 4, os.path.join(OUT_PREV, "trees_lineup.png"), 205, 26, lens=50, res=(1800, 760), rows=2, row_gap=40, names=only and [n for n in only if n in TREES])
		if "--preview" in args or "--bushes" in args:
			lineup(BUSHES, "bush", 3.0, os.path.join(OUT_PREV, "bushes_lineup.png"), 46, 15, lens=50, res=(1500, 700), rows=2, row_gap=12, names=only and [n for n in only if n in BUSHES])
		if "--preview" in args or "--close" in args:
			clear_scene()
			setup_render_scene((1000, 760), 48)
			a = make_asset("Tree_Broadleaf_A", TREES["Tree_Broadleaf_A"], "tree")
			for o in a:
				o.location.x = -14
			b = make_asset("Tree_Autumn_A", TREES["Tree_Autumn_A"], "tree")
			for o in b:
				o.location = (17, 8, 0)
			c = make_asset("Bush_Autumn_A", BUSHES["Bush_Autumn_A"], "bush")
			for o in c:
				o.location = (-9, -6, 0)
			d = make_asset("Bush_Round_A", BUSHES["Bush_Round_A"], "bush")
			for o in d:
				o.location = (6, -4, 0)
			render_camera((-2, -66, 9), (1, 0, 17.5), 35, os.path.join(OUT_PREV, "trees_closeup.png"))


if __name__ == "__main__":
	main()
