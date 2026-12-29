"""finishes.py for the Griffin: its wing feathers stay on. As loose pieces of a few faces they would go with the fur, and leave stumps.

    python assets/blender/griffin_finishes.py    # bakes Griffin_Tawny, writes Griffin_Diamond.glb and Griffin_Gold.glb
    python assets/blender/griffin_finishes.py gold    # the gold alone

The gold one is the ordinary body with every feather, the painted feathers of its wings engraved. The diamond keeps only the long flight feathers, over the solid pads of the folded wing.
"""

import os
import sys

import numpy as np
from PIL import ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finishes as F  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402

NAME = "Griffin_Tawny"
FLIGHT = (7, 14)  # faces of a flight feather's upper and under side
cut = F.cut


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


def wing_picture(obj, n):
	"""How much of the painting to keep at each texel: all of it on the feathers of the wings, a hint on the pads
	in front of them (engraved in full, their rows of small feathers look like clustered bumps), none elsewhere."""
	img = F.Image.new("L", (n, n))
	draw = ImageDraw.Draw(img)
	wing = on_wing(obj)
	part, faces = pieces(obj.data)
	uv = obj.data.uv_layers.active.data
	for p in obj.data.polygons:
		if all(wing[v] for v in p.vertices):
			shade = 255 if faces[part[p.vertices[0]]] < 20 else 40
			draw.polygon([(uv[k].uv[0] * n, (1 - uv[k].uv[1]) * n) for k in p.loop_indices], fill=shade, outline=shade)
	return np.asarray(img, np.float32) / 255


def bake_gold():
	"""The loose feathers and tufts stay: without them neck, tail and wings turn into smooth blobs."""
	wings = {}

	def raster(obj, n):
		wings["at"] = wing_picture(obj, n)
		return raster_(obj, n)

	def without_spots(rgb, mask, keep):
		share = wings["at"][..., None]
		return smooth_(rgb, mask, keep) * (1 - share) + rgb * share

	def gold(rgb, t, height, open_):
		return gold_(rgb, t, height * (1 + 2.3 * wings["at"]), open_)  # bake_animal() has flattened it to 0.3
	raster_, smooth_, gold_ = F.raster, F.without_spots, F.gold
	F.raster, F.without_spots, F.gold, F.shave = raster, without_spots, gold, lambda obj, most: None
	F.bake_animal(NAME, stones=False)
	F.raster, F.without_spots, F.gold = raster_, smooth_, gold_
	F.tuft_faces = lambda co, tris, most: np.zeros(len(tris), bool)
	F.export_gold_body(NAME)


F.shave, F.cut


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


if __name__ == "__main__":
	if "gold" not in sys.argv:
		F.shave, F.cut = shave_body, cut_wings
		F.bake_animal(NAME)
		F.export_stone(NAME, "Griffin")
	bake_gold()
