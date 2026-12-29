"""finishes.py and combine_variants.py for the fire salamander: its lava keeps burning in the gold and in the diamond.

    python assets/blender/fire_finishes.py combine                             Combined/FireSalamander.glb, with normal, shine and glow
    python assets/blender/fire_finishes.py gold FireSalamander_Ember           into build/finishes
    python assets/blender/fire_finishes.py diamond FireSalamander_Ember        assets/Animals/FireSalamander_Diamond.glb
    python assets/blender/fire_finishes.py goldpack NAME FireSalamander_Ember=FireSalamander TRex_Black=TRex ...   assets/Finishes/NAME.glb
    python assets/blender/fire_finishes.py preview OUT.png FireSalamander_Ember

It changes finishes.py's functions from here; that file stays as it is. Animals without a glow picture in their .glb come out
exactly as with finishes.py, so a pack may hold both. Where the salamander's glow picture shines, the finish gives way to
the painted fire: no metal, matt, and with an emissive picture. Its gold is engraved with the skin's own normal map. The
eyes stay as painted, dark, in both.
"""

from __future__ import annotations

import json
import os
import sys

import bpy
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combine_variants as CV  # noqa: E402
import finishes as F  # noqa: E402
from fire_salamander import GLOW, FireSalamander, add_maps, ramp, shine  # noqa: E402

BURNING = {"FireSalamander"}
old = {n: getattr(F, n) for n in ("image_of", "gold", "diamond", "save", "material", "export_stone", "bake_animal", "eye_spots", "near_eyes")}
colour_name = ["Ember"]
now = {}  # what the animal being baked has: fire (its glow, 0..1), bumps, painting


def bake_animal(variant, stones=True):
	colour_name[0] = variant.split("_")[-1]
	old["bake_animal"](variant, stones)


def eye_spots(new, species):
	"""Its eyes where the lid bones turn, so that this doesn't wait for Animals.luau."""
	if species not in BURNING:
		return old["eye_spots"](new, species)
	rig = next(o for o in new if o.type == "ARMATURE")
	return FireSalamander.EYE["r"], [np.array(rig.matrix_world @ rig.data.bones[n].head_local, np.float32) for n in ("LidL", "LidR")]


def near_eyes(p, mask, paint, eyes, radius, rimmed=False):
	"""The whole eyeball: finishes.py goes by the colour, and these dark eyes are too much like the dark skin."""
	if not now:
		return old["near_eyes"](p, mask, paint, eyes, radius, rimmed)
	d = np.min([np.linalg.norm(p - e, axis=-1) for e in eyes], 0) / radius
	return np.clip((1.05 - d) / 0.03, 0, 1).astype(np.float32) * mask


def pictures(obj):
	"""{input of the shader: picture, top row first, 0..255} of an imported body."""
	nt = obj.data.materials[0].node_tree
	out = {}

	def find(socket):
		for link in socket.links:
			n = link.from_node
			if n.type == "TEX_IMAGE":
				return n.image
			for s in n.inputs:
				got = find(s)
				if got:
					return got
		return None
	bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
	for k in ("Base Color", "Normal", "Emission Color"):
		im = find(bsdf.inputs[k])
		if im:
			out[k] = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3] * 255
	return out


def image_of(obj):
	"""The painting; for a burning animal with its fire put out, which the finishes are made from."""
	now.clear()
	pics = pictures(obj)
	rgb = pics["Base Color"]
	if "Emission Color" not in pics:
		return rgb
	n = len(rgb)
	big = lambda a: np.asarray(Image.fromarray(F.to_byte(a)).resize((n, n), Image.BICUBIC), np.float32)
	glow = big(pics["Emission Color"]).max(-1) / 255
	fire = np.clip((glow - 0.16) / 0.2, 0, 1)  # the lava itself is above 0.4, its light on the skin mostly below
	flat = np.median(rgb[glow < 0.02], 0)
	# Against gold and ice the fire has to burn hotter than against black skin: even the thin cracks are orange-yellow.
	heat = np.clip((glow - 0.35) / 0.65, 0, 1)
	hot = ramp(FireSalamander.COATS[colour_name[0]]["fire"], np.clip(0.15 + heat, 0, 1)) * 255
	now.update(fire=fire, glow=np.maximum(glow, 0), paint=hot.astype(np.float32), raw=rgb.copy(), bumps=big(pics["Normal"]) / 127.5 - 1)
	dim = np.clip(glow / 0.12, 0, 1)[..., None]
	return (rgb * (1 - dim) + flat * dim).astype(np.float32)


def gold(rgb, t, height, open_):
	if not now:
		return old["gold"](rgb, t, height, open_)
	colour, _, metal, rough = old["gold"](rgb, t * 0.6 + 0.4 * ndimage.gaussian_filter(t, len(t) / 60), height * 0.6, open_)
	fire = now["fire"][..., None]
	# Its light on the gold beside it.
	light = np.clip(now["glow"] / 0.3, 0, 1)[..., None] * (1 - fire)
	colour = colour * 0.92 * (1 - 0.8 * light) + np.array([150, 28, 4]) * 0.8 * light
	colour = np.minimum(colour, 255) * (1 - fire) + now["paint"] * fire
	return colour, F.unit(now["bumps"]), metal * (1 - now["fire"]), rough * (1 - now["fire"]) + 0.6 * now["fire"]


def diamond(rgb, obj, source, n, paint_shows=0.3, calm=None):
	if not now:
		return old["diamond"](rgb, obj, source, n, paint_shows, calm)
	colour, flat, metal, rough, geo, paint = old["diamond"](rgb, obj, source, n, paint_shows, calm)
	p, mask = geo[0], geo[4]
	near, i = cKDTree(source[0][source[4]]).query(p[mask], k=3, workers=2)
	w = 1 / np.maximum(near, 1e-5) ** 2
	w /= w.sum(1, keepdims=True)
	pick = lambda a: (a[source[4]][i] * (w[..., None] if a.ndim == 3 else w)).sum(1)
	fire, glow = np.zeros(mask.shape, np.float32), np.zeros(mask.shape, np.float32)
	real = np.zeros_like(colour)
	fire[mask], glow[mask], real[mask] = pick(now["fire"]), pick(now["glow"]), pick(now["paint"])
	light = np.clip(glow / 0.3, 0, 1)[..., None] * (1 - fire[..., None])
	colour = colour * (1 - 0.8 * light) + np.array([224, 52, 8]) * 0.8 * light  # the stone is lit from the lava
	f = fire[..., None]
	colour = colour * (1 - f) + real * f
	now["stone"] = fire, glow
	now["raw stone"] = np.zeros_like(colour)
	now["raw stone"][mask] = pick(now["raw"])
	return colour, flat, metal * (1 - fire), rough * (1 - fire) + 0.6 * fire, geo, paint


def glow_path(name, finish):
	return os.path.join(F.OUT, f"{name}_{finish}_glow.png")


def save(name, finish, rgb, mask, keep, colour, *maps):
	if now:  # the eyes as they were painted
		rgb = now["raw"] if finish == "Gold" else now["raw stone"]
	old["save"](name, finish, rgb, mask, keep, colour, *maps)
	path = glow_path(name, finish)
	if os.path.exists(path):
		os.remove(path)
	if now:
		fire, glow = (now["fire"], now["glow"]) if finish == "Gold" else now["stone"]
		shown = colour * (1 - keep[..., None]) + rgb * keep[..., None]
		g = F.spread_out((np.maximum(fire * glow, 0.5 * glow * (1 - fire)) * 255).astype(np.float32), mask)
		shine(F.spread_out(shown, mask), g).save(path)


def material(name, finish, jpegs=None):
	m = old["material"](name, finish, jpegs)
	path = glow_path(name, finish)
	if os.path.exists(path):
		nt = m.node_tree
		if jpegs:
			data, path = F.jpeg(path, 1024), os.path.join(jpegs, f"{name}_{finish}_glow.jpg")
			open(path, "wb").write(data)
		t = nt.nodes.new("ShaderNodeTexImage")
		t.image = bpy.data.images.load(path)
		bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
		nt.links.new(t.outputs[0], bsdf.inputs["Emission Color"])
		bsdf.inputs["Emission Strength"].default_value = GLOW
	return m


def export_stone(variant, body):
	burning = os.path.exists(glow_path(variant, "Diamond"))
	small = F.STONE_MR
	if burning:
		F.STONE_MR = 512  # its shine changes at the lava's edge
	old["export_stone"](variant, body)
	F.STONE_MR = small
	if burning:
		add_maps(os.path.join(F.ANIMALS, body + "_Diamond.glb"), None, None, Image.open(glow_path(variant, "Diamond")))


for f in (image_of, gold, diamond, save, material, export_stone, bake_animal, eye_spots, near_eyes):
	setattr(F, f.__name__, f)


def bake_diamond(variant):
	"""diamond.py's look, with the lava burning in the stone. Writes assets/Animals/<body>_Diamond.glb."""
	import diamond as D
	colour_name[0] = variant.split("_")[-1]

	def lit(name, finish, rgb, mask, keep, colour, tangent, metal, rough):
		size = colour.shape[0] / now["fire"].shape[0]
		big = {k: ndimage.zoom(now[k], (size, size) + (1,) * (now[k].ndim - 2), order=1) for k in ("fire", "glow", "paint", "raw")}
		fire, glow = big["fire"], big["glow"]
		light = np.clip(glow / 0.3, 0, 1)[..., None] * (1 - fire[..., None])
		colour = colour * (1 - 0.8 * light) + np.array([224, 52, 8]) * 0.8 * light  # the stone is lit from the lava
		colour = colour * (1 - fire[..., None]) + big["paint"] * fire[..., None]
		now["stone"], now["raw stone"] = (fire, glow), big["raw"]
		save(name, finish, rgb, mask, keep, colour, tangent, metal * (1 - fire), rough * (1 - fire) + 0.6 * fire)
	F.save = lit
	D.bake(variant)
	F.save = save
	body = F.body_of(variant)
	F.export_gold_body(variant, "Diamond")
	add_maps(os.path.join(F.ANIMALS, body + "_Diamond.glb"), None, None, Image.open(glow_path(variant, "Diamond")))


class Writer(CV.Writer):
	"""combine_variants.py's, but every picture of a material comes along, and one that is the same in all colours only once."""

	def copy_material(self, js, binary, mi, name):
		k = super().copy_material(js, binary, mi, name)
		m, was = self.js["materials"][k], js["materials"][mi]
		self.had = getattr(self, "had", {})
		for holder, before, key in ((m, was, "normalTexture"), (m["pbrMetallicRoughness"], was["pbrMetallicRoughness"], "metallicRoughnessTexture"), (m, was, "emissiveTexture")):
			if key in before:
				img = js["images"][js["textures"][before[key]["index"]]["source"]]
				data = CV.view_bytes(js, binary, img["bufferView"])
				if data not in self.had:
					self.js["images"].append({"bufferView": self.view(data), "mimeType": img["mimeType"], "name": img["name"]})
					self.js["textures"].append({"sampler": 0, "source": len(self.js["images"]) - 1})
					self.had[data] = len(self.js["textures"]) - 1
				holder[key] = {"index": self.had[data]}
		return k


if __name__ == "__main__":
	what, args = sys.argv[1], sys.argv[2:]
	if what == "combine":
		CV.Writer = Writer
		CV.main(args or sorted(BURNING))
	elif what in ("bake", "gold"):
		for a in args:
			F.bake_animal(a, stones=what == "bake")
	elif what == "diamond":
		for a in args:
			bake_diamond(a)
	elif what == "stone":
		for a in args:
			F.export_stone(*(a.split("=") if "=" in a else (a, a.split("_")[0])))
	elif what == "goldpack":
		F.export_gold(args[0], [(a.split("=")[0], [a.split("=")[1]]) for a in args[1:]])
	elif what in ("preview", "closeup"):
		F.preview(args[0], args[1:], closeup=what == "closeup")
