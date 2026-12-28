"""Mesh repair shared by the dinosaurs of World 2 zone 4 (Microraptor, Iguanodon)."""

from __future__ import annotations

from collections import Counter

import bpy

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
