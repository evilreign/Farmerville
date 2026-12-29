"""Mesh repair shared by the dinosaurs of World 2 zone 4."""

from __future__ import annotations

import math
from collections import Counter

import bpy
import numpy as np

import zone6_common as Z


def drop_loose(animal, ob):
	"""Thinning out with symmetry leaves loose triangles across the middle line, on top of a skin that is already closed:
	black fins on the nape and tail. They are the ones with an edge of their own on another edge that has two faces too many."""
	me = ob.data
	F = [tuple(p.vertices) for p in me.polygons]
	edges = lambda f: [frozenset((f[k], f[(k + 1) % len(f)])) for k in range(len(f))]
	skin = lambda f: animal.kind[f[0]] == Z.BODY
	loose = True
	while loose:
		count = Counter(e for f in F if skin(f) for e in edges(f))
		loose = {f for f in F if skin(f) and min(count[e] for e in edges(f)) == 1 and max(count[e] for e in edges(f)) > 2}
		F = [f for f in F if f not in loose]
	print(f"loose triangles dropped: {len(me.polygons) - len(F)}; open edges left: {sum(n == 1 for n in count.values())}", flush=True)
	new = bpy.data.meshes.new("Body")
	new.from_pydata([v.co[:] for v in me.vertices], [], F)
	new.validate()
	ob.data = new
	bpy.data.meshes.remove(me)
	new.name = "Body"
	return ob


def free_overlaps(animal, ob):
	"""An island of the texture can fold over itself round a thin limb: some triangles then wear the colours of others, as pale
	specks. They are cut out, given a place of their own, and everything is packed again."""
	me = ob.data
	for _ in range(3):
		P = animal.rasterize(ob, 1024)[0]
		uv, n, bad = me.uv_layers.active.data, len(P), 0
		for p in me.polygons:
			q = np.array([uv[i].uv[:] for i in p.loop_indices])
			x, y = np.clip((q.mean(0) * n).astype(int), 0, n - 1)
			size = math.sqrt(max(p.area, 1e-12))
			flat = abs(sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q)))) / 2 * n * n
			if flat > 3 and np.linalg.norm(P[y, x] - np.array(p.center[:])) > 0.02 + 0.6 * size:
				bad += 1
				for i in p.loop_indices:
					uv[i].uv = (uv[i].uv[0] + 2 * bad, uv[i].uv[1])
		print(f"texture: {bad} triangles lay on others", flush=True)
		if not bad:
			break
		bpy.context.view_layer.objects.active = ob
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")
