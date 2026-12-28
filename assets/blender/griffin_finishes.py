"""finishes.py for the Griffin: its wing feathers stay on. As loose pieces of a few faces they would go with the fur, and leave stumps.

    python assets/blender/griffin_finishes.py    # bakes Griffin_Tawny, writes Griffin_Diamond.glb and Griffin_Gold.glb

The gold body keeps every wing feather, the diamond only the long flight feathers, over the solid pads of the folded wing.
"""

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "measure"))
import finishes as F  # noqa: E402
from glb import GLB  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402

NAME = "Griffin_Tawny"
FLIGHT = (7, 14)  # faces of a flight feather's upper and under side
tuft_faces, shave, cut = F.tuft_faces, F.shave, F.cut


def pieces(me):
	"""For each vertex its loose piece, and for each piece its number of faces."""
	co = np.array([v.co[:] for v in me.vertices]).round(4)
	_, same = np.unique(co, axis=0, return_inverse=True)
	same = same.ravel()
	links = same[np.array([e.vertices[:] for e in me.edges])]
	n = same.max() + 1
	_, part = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (n, n)), directed=False)
	part = part[same]
	return part, np.bincount(part[[p.vertices[0] for p in me.polygons]], minlength=part.max() + 1)


def on_wing(obj):
	names = {g.index for g in obj.vertex_groups if g.name.startswith("Wing")}
	return np.array([sum(g.weight for g in v.groups if g.group in names) > 0.5 for v in obj.data.vertices])


def remove(obj, gone):
	bm = F.bmesh.new()
	bm.from_mesh(obj.data)
	bm.verts.ensure_lookup_table()
	F.bmesh.ops.delete(bm, geom=[v for v in bm.verts if gone[v.index]], context="VERTS")
	bm.to_mesh(obj.data)
	bm.free()


def shave_body(obj, most):
	part, faces = pieces(obj.data)
	remove(obj, (faces[part] <= most) & ~on_wing(obj))


def cut_wings(obj, *rest):
	"""The stone is cut from a copy without the small feathers of the wing."""
	fewer = obj.copy()
	fewer.data = obj.data.copy()
	F.bpy.context.collection.objects.link(fewer)
	part, faces = pieces(fewer.data)
	remove(fewer, (faces[part] <= 16) & ~np.isin(faces[part], FLIGHT))
	stone = cut(fewer, *rest)
	F.bpy.data.objects.remove(fewer)
	return stone


def keep_wings(co, tris, most):
	"""tuft_faces() for the file as it is, where the bones of a point are looked up by its number."""
	m = GLB(os.path.join(F.ANIMALS, NAME + ".glb")).mesh()
	bone = np.array([n.startswith("Wing") for n in m["jn"]])
	wing = (m["W"] * bone[m["J"]]).sum(1) > 0.5
	assert len(wing) == len(co)
	return tuft_faces(co, tris, most) & ~wing[tris].any(1)


F.shave, F.cut, F.tuft_faces = shave_body, cut_wings, keep_wings
if __name__ == "__main__":
	F.bake_animal(NAME)
	F.export_stone(NAME, "Griffin")
	F.export_gold_body(NAME)
