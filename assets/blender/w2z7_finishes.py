"""finishes.py for the Bone Canyon animals (World 2, zone 7): their eyes, their usual colour and a calmer gold.

    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py all Utahraptor ...      every step after the model: the four below, in order
    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py clips Utahraptor ...    Blink, and all colours in one file (Combined)
    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py bake Utahraptor ...     gold and diamond maps, into build/finishes
    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py stone Utahraptor ...    writes assets/Animals/<Species>_Diamond.glb
    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py goldpack                writes assets/Finishes/FarmPack_GoldWorld2Z7.glb: all that are baked
    /tmp/bvenv/bin/python assets/blender/w2z7_finishes.py preview|closeup OUT.png Utahraptor ...

Alex has trypophobia. Engraved in metal, the seams between the painted scales become a honeycomb, so the painting is
smoothed over the body itself by a scale or two first: the colour pattern and the lines of mouth and nostril stay, the scales go.
What is engraved instead are the wrinkles and folds alone, worked out by dino_skin.py as for the ordinary skin.
"""
import importlib
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402  (first: it brings bpy)
import numba  # noqa: E402
import numpy as np  # noqa: E402
import dino_skin  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

PACK = "FarmPack_GoldWorld2Z7"
USUAL = {"Velociraptor": "Tan", "Utahraptor": "Brown", "Pachycephalosaurus": "Sandy", "Stegosaurus": "Olive", "Pteranodon": "Red"}
SMOOTH = 1.7  # how far the painting is smoothed, in scales
WRINKLE, FOLD = 1.6, 2.4  # how deep they are engraved, before finishes.py takes its share for SPOTTED
F.SPOTTED |= set(USUAL)
now = {}  # the species at work, its mesh, and where each texel of its painted body lies


def kind(species):
	return getattr(importlib.import_module(species.lower()), species)


def eye_spots(new, species):
	"""Radius and places of the eyes (a little in front of the middle), from the lids' bones, which turn about the middle."""
	eye = kind(species).EYE
	rig = next(o for o in new if o.type == "ARMATURE")
	middle = [np.array(rig.matrix_world @ rig.data.bones["Lid" + s].head_local, np.float32) for s in "LR"]
	gaze = F.unit(np.array(eye["gaze"], np.float32))
	now.update(species=species, eyes=middle)
	return eye["r"], [c + gaze * (np.sign(c[0]), 1, 1) * eye["r"] * 0.8 for c in middle]


def near_eyes(p, mask, paint, eyes, radius, rimmed=False):
	"""1 on the eyeballs and nowhere else: scales kept round them would be a dark net on the metal."""
	d = np.min([np.linalg.norm(p - e, axis=-1) for e in now["eyes"]], 0) / radius
	return (np.clip((1.025 - d) / 0.015, 0, 1) * mask).astype(np.float32)


def raster(obj, n):
	out = plain_raster(obj, n)
	if "body" not in now:  # the first one is the painted body
		now.update(body=out, mesh=obj)
	return out


def smooth(rgb, mask, keep):
	"""The painting averaged over the skin around each texel, across seams of the picture but not through to the other
	side of a wing or a plate."""
	reach = kind(now["species"]).SCALE * SMOOTH
	place, normal = now["body"][0], now["body"][1]
	at = np.concatenate([place, normal * reach * 2], -1)
	use = np.argwhere(mask & (keep < 0.01))
	some = use[np.random.default_rng(1).permutation(len(use))[:len(use) // 6]]
	paint, tree = rgb[some[:, 0], some[:, 1]], cKDTree(at[some[:, 0], some[:, 1]])
	every = np.argwhere(mask)
	clean = rgb.copy()
	for i in range(0, len(every), 200000):
		y, x = every[i:i + 200000].T
		d, near = tree.query(at[y, x], 64, workers=3)
		w = np.exp(-(d / reach) ** 2 * 2) + 1e-9
		clean[y, x] = (paint[near] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
	return (clean * (1 - keep[..., None]) + rgb * keep[..., None]).astype(np.float32)


@numba.njit(parallel=True)
def rings(P, U, share, freq):
	out = np.empty(len(P), np.float32)
	for i in numba.prange(len(P)):
		x, y, z = P[i, 0] + 31.0, P[i, 1] + 31.0, P[i, 2] + 31.0
		out[i] = share[i] * dino_skin._rings(U[i], x, y, z, freq, 3.0)
	return out


def wrinkles(mask):
	"""The wrinkles and folds of the hide, 0 to about 1, at each texel; none on claws, plates, wings and horn."""
	place, obj = now["body"][0], now["mesh"]
	co, tris = np.array([v.co[:] for v in obj.data.vertices]), np.array([q.vertices[:] for q in obj.data.polygons])
	hide = mask & ~F.tuft_faces(co, tris, len(tris) // 4)[now["body"][5]]
	P = place[hide].astype(float)
	animal = kind(now["species"])()
	region = animal.regions(P)
	U, _, share = animal.lie(P, region)
	deep = WRINKLE * rings(P, U, share * animal.WRINKLES, animal.RINGS / animal.HIP)
	if animal.FOLDS:
		deep = deep + FOLD * np.clip(animal.fold_field(P)[0] / max(f[1] for f in animal.FOLDS), 0, 1)
	out = np.zeros(mask.shape, np.float32)
	out[hide] = deep * animal.smooth_skin(P, region)
	return out


def pattern(rgb, mask, keep):
	t, height = plain_pattern(rgb, mask, keep)
	if not now["engraved"]:  # the diamond asks for the pattern too, but isn't engraved
		now["engraved"] = True
		height = height - wrinkles(mask)
	return t, height


def cut(obj, eyes, radius, crumbs=0):
	"""The cut stone. Its facets lie a little deeper than the skin did, so a small plate or claw may hang loose over them:
	those are moved back until their root is in the body."""
	new = plain_cut(obj, eyes, radius, crumbs)
	me, m = new.data, np.array(new.matrix_world)
	co = F.corners(new)
	links = np.array([e.vertices[:] for e in me.edges])
	_, part = F.connected_components(F.coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (len(co), len(co))), directed=False)
	faces = [q.vertices[:] for q in me.polygons]
	of = part[[f[0] for f in faces]]
	body = np.bincount(of).argmax()
	tree = F.BVHTree.FromPolygons([F.Vector(c) for c in co], [f for f, k in zip(faces, of) if k == body])
	moved = 0
	for k in np.unique(of[of != body]):
		mine = np.flatnonzero(part == k)
		if min(np.linalg.norm(co[mine] - e, axis=1).min() for e in eyes) < radius * 3:
			continue
		near = [tree.find_nearest(F.Vector(co[i])) for i in mine]
		out = np.array([(F.Vector(co[i]) - at).dot(n) for i, (at, n, _, _) in zip(mine, near)])
		if 0 < out.min() < np.ptp(co, 0).max() * 0.03:  # further off it is meant to be, or part of something else
			at, n = near[out.argmin()][:2]
			step = np.array(at) - co[mine[out.argmin()]] - np.array(n) * np.ptp(co[mine], 0).max() * 0.12
			for i in mine:
				me.vertices[i].co = me.vertices[i].co + F.Vector(np.linalg.solve(m[:3, :3], step))
			moved += 1
	print("  moved", moved, "loose pieces back into the body", flush=True)
	return new


def bake_animal(name):
	now.clear()
	now["engraved"] = False
	plain_bake(name)


plain_raster, plain_pattern, plain_cut, plain_bake = F.raster, F.pattern, F.cut, F.bake_animal
F.eye_spots, F.near_eyes, F.raster, F.without_spots, F.pattern, F.cut, F.bake_animal = eye_spots, near_eyes, raster, smooth, pattern, cut, bake_animal


def variant(species):
	return f"{species}_{USUAL[species]}"


def baked(species):
	return os.path.exists(os.path.join(F.OUT, variant(species) + "_Gold_color.png"))


def goldpack():
	ready = [s for s in USUAL if baked(s)]
	print("gold of", ", ".join(ready), "- not baked yet:", ", ".join(s for s in USUAL if s not in ready) or "none", flush=True)
	F.export_gold(PACK, [(variant(s), [s]) for s in ready])


def main(what, args):
	if what in ("clips", "all"):
		for script in ("blink.py", "combine_variants.py"):
			subprocess.run([sys.executable, os.path.join(F.HERE, script), *args], check=True)
	if what in ("bake", "all"):
		for s in args:
			F.bake_animal(variant(s))
	if what in ("stone", "all"):
		for s in args:
			F.export_stone(variant(s), s)
	if what in ("goldpack", "all"):
		goldpack()
	if what in ("preview", "closeup"):
		F.eyes_of = lambda s: (0, [[0, 0, 0], [0, 0, kind(s).EYE["r"] * 9]])  # only sets how far apart the close-ups stand
		F.preview(args[0], [variant(s) for s in args[1:]], closeup=what == "closeup")


if __name__ == "__main__":
	main(sys.argv[1], sys.argv[2:])
