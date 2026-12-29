"""Pack every colour variant of a species into one .glb, so Studio needs one
import per species instead of one per colour.

    python assets/blender/combine_variants.py            # every species
    python assets/blender/combine_variants.py Horse Cow  # some

Reads assets/Animals/<Species>_<Variant>.glb and writes
assets/Animals/Combined/<Species>.glb: one skeleton, one mesh node per
variant (named after the variant, e.g. "Horse_Bay"), each with its own
material and texture, all skinned to that skeleton. Variants whose body
differs from the species' first variant (Cow_Bull, Pig_Hog: different
skeleton) are written as their own file Combined/<Variant>.glb. Animations
are left out: the clips come from src/server/AnimalClipData (see
clips_to_data.py). Animals.sortImported() splits the import back into one
Model per variant. The diamond and gold bodies (finishes.py) are imported from
their own files and left out here. Standard library only. Run after split_lid_channels.py
and name_animal_roots.py.
"""

from __future__ import annotations

import glob
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ANIMALS = os.path.normpath(os.path.join(HERE, "..", "Animals"))
OUT = os.path.join(ANIMALS, "Combined")
SKIP_PREFIX = ("RaceChicken",)
SKIP_SUFFIX = ("_Diamond.glb", "_Gold.glb")

# The animals of these species in the place were imported when Studio turned every bone half round
# its own length, and their uploaded clips are fitted to that. A body imported today (these files, and
# the diamond bodies of finishes.py) has to be turned in the file, or it moves the wrong way (the goat
# lifted its head to graze).
TURNED = {"Goat", "Chicken", "RaceChicken", "Crocodile", "Duck", "Flamingo", "GiantTortoise", "Hippo", "Koala", "Lemur",
	"Ostrich", "Sloth", "Toucan", "TreeFrog", "Turkey", "Vulture", "Warthog"}


def turn_bones(g):
	"""Turns every bone of a glTF 180 degrees about its own Y. The skeleton keeps its shape.
	The inverse bind matrices are the caller's to turn (see turn_binds)."""
	joints = set(g["skins"][0]["joints"])
	parent = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}
	for i, n in enumerate(g["nodes"]):
		x, y, z, w = n.get("rotation", (0, 0, 0, 1))
		if parent.get(i) in joints:  # undo the parent's turn: T^-1 * local
			a, b, c = n.get("translation", (0, 0, 0))
			n["translation"] = [-a, b, -c]
			x, y, z, w = -z, -w, x, y
		if i in joints:  # local * T
			x, y, z, w = -z, w, x, -y
		if i in joints or parent.get(i) in joints:
			n["rotation"] = [x, y, z, w]


def turn_binds(raw: bytes) -> bytes:
	"""The inverse bind matrices (tightly packed) that go with turn_bones."""
	m = struct.unpack(f"<{len(raw) // 4}f", raw)
	return struct.pack(f"<{len(m)}f", *(-v if i % 4 in (0, 2) else v for i, v in enumerate(m)))


def read(path: str):
	data = open(path, "rb").read()
	jlen = struct.unpack_from("<I", data, 12)[0]
	js = json.loads(data[20 : 20 + jlen])
	off = 20 + jlen
	blen = struct.unpack_from("<I", data, off)[0]
	return js, data[off + 8 : off + 8 + blen]


def view_bytes(js, binary, bv_index: int) -> bytes:
	bv = js["bufferViews"][bv_index]
	o = bv.get("byteOffset", 0)
	return binary[o : o + bv["byteLength"]]


def accessor_bytes(js, binary, acc_index: int) -> bytes:
	a = js["accessors"][acc_index]
	return view_bytes(js, binary, a["bufferView"]) if "bufferView" in a else b""


class Writer:
	def __init__(self):
		self.js = {"asset": {"version": "2.0", "generator": "Farmerville combine_variants.py"}, "scene": 0,
			"scenes": [], "nodes": [], "meshes": [], "materials": [], "textures": [], "images": [],
			"samplers": [], "skins": [], "accessors": [], "bufferViews": [], "buffers": []}
		self.bin = bytearray()

	def view(self, raw: bytes, target=None, stride=None) -> int:
		while len(self.bin) % 4:
			self.bin.append(0)
		bv = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(raw)}
		if target:
			bv["target"] = target
		if stride:
			bv["byteStride"] = stride
		self.bin += raw
		self.js["bufferViews"].append(bv)
		return len(self.js["bufferViews"]) - 1

	def copy_accessor(self, js, binary, i: int) -> int:
		a = dict(js["accessors"][i])
		if "bufferView" in a:
			src = js["bufferViews"][a["bufferView"]]
			a["bufferView"] = self.view(view_bytes(js, binary, a["bufferView"]), src.get("target"), src.get("byteStride"))
		self.js["accessors"].append(a)
		return len(self.js["accessors"]) - 1

	def copy_material(self, js, binary, mi: int, name: str) -> int:
		m = json.loads(json.dumps(js["materials"][mi]))
		m["name"] = name
		for slot, end in (("baseColorTexture", ""), ("metallicRoughnessTexture", "_Gloss")):
			tex = m.get("pbrMetallicRoughness", {}).get(slot)
			if tex is not None:
				t = js["textures"][tex["index"]]
				img = js["images"][t["source"]]
				if not self.js["samplers"]:
					self.js["samplers"].append(js["samplers"][t.get("sampler", 0)] if js.get("samplers") else {})
				self.js["images"].append({"bufferView": self.view(view_bytes(js, binary, img["bufferView"])),
					"mimeType": img.get("mimeType", "image/png"), "name": name + end})
				self.js["textures"].append({"sampler": 0, "source": len(self.js["images"]) - 1})
				tex["index"] = len(self.js["textures"]) - 1
		self.js["materials"].append(m)
		if "KHR_materials_specular" in json.dumps(m):
			self.js.setdefault("extensionsUsed", ["KHR_materials_specular"])
		return len(self.js["materials"]) - 1

	def save(self, path: str):
		self.js["buffers"] = [{"byteLength": len(self.bin)}]
		for k in [k for k, v in self.js.items() if v == []]:
			del self.js[k]
		j = json.dumps(self.js, separators=(",", ":")).encode()
		j += b" " * (-len(j) % 4)
		b = bytes(self.bin) + b"\0" * (-len(self.bin) % 4)
		body = struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(b), 0x004E4942) + b
		open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def combine(name: str, files: list[str]) -> str:
	base_js, base_bin = read(files[0])
	w = Writer()
	nodes = base_js["nodes"]
	body_i = next(i for i, n in enumerate(nodes) if "mesh" in n and "skin" in n)
	root_i = base_js["scenes"][base_js.get("scene", 0)]["nodes"][0]
	# Copy the node tree except the Body (skeleton nodes keep their indices order).
	remap = {}
	for i, n in enumerate(nodes):
		if i == body_i:
			continue
		remap[i] = len(w.js["nodes"])
		w.js["nodes"].append({k: v for k, v in n.items() if k not in ("children", "mesh", "skin")})
	for i, n in enumerate(nodes):
		if i in remap and n.get("children"):
			kids = [remap[c] for c in n["children"] if c in remap]
			if kids:
				w.js["nodes"][remap[i]]["children"] = kids
	w.js["nodes"][remap[root_i]]["name"] = name
	skin = dict(base_js["skins"][nodes[body_i]["skin"]])
	skin["joints"] = [remap[j] for j in skin["joints"]]
	if "skeleton" in skin:
		skin["skeleton"] = remap[skin["skeleton"]]
	skin["inverseBindMatrices"] = w.copy_accessor(base_js, base_bin, skin["inverseBindMatrices"])
	w.js["skins"].append(skin)
	prim0 = base_js["meshes"][nodes[body_i]["mesh"]]["primitives"][0]
	shared = {k: w.copy_accessor(base_js, base_bin, v) for k, v in prim0["attributes"].items()}
	shared_idx = w.copy_accessor(base_js, base_bin, prim0["indices"])
	base_pos = accessor_bytes(base_js, base_bin, prim0["attributes"]["POSITION"])
	root_kids = w.js["nodes"][remap[root_i]].setdefault("children", [])
	for f in files:
		vname = os.path.splitext(os.path.basename(f))[0]
		js, binary = read(f)
		b = next(n for n in js["nodes"] if "mesh" in n and "skin" in n)
		prim = js["meshes"][b["mesh"]]["primitives"][0]
		same = accessor_bytes(js, binary, prim["attributes"]["POSITION"]) == base_pos and \
			len(js["nodes"]) == len(nodes) and all(
				js["nodes"][i].get("name") == nodes[i].get("name") for i in range(len(nodes)) if i not in (root_i, body_i))
		assert same, f"{vname} has a different body from {os.path.basename(files[0])}"
		attrs, idx = shared, shared_idx
		if accessor_bytes(js, binary, prim["attributes"]["TEXCOORD_0"]) != accessor_bytes(base_js, base_bin, prim0["attributes"]["TEXCOORD_0"]):
			attrs = dict(shared)
			attrs["TEXCOORD_0"] = w.copy_accessor(js, binary, prim["attributes"]["TEXCOORD_0"])
		mat = w.copy_material(js, binary, prim["material"], vname)
		w.js["meshes"].append({"name": vname, "primitives": [{"attributes": attrs, "indices": idx, "material": mat}]})
		w.js["nodes"].append({"name": vname, "mesh": len(w.js["meshes"]) - 1, "skin": 0})
		root_kids.append(len(w.js["nodes"]) - 1)
	w.js["scenes"] = [{"name": name, "nodes": [remap[root_i]]}]
	if name.split("_")[0] in TURNED:
		turn_bones(w.js)
		binds = w.js["accessors"][skin["inverseBindMatrices"]]
		view = w.js["bufferViews"][binds["bufferView"]]
		o, n = view["byteOffset"] + binds.get("byteOffset", 0), binds["count"] * 64
		w.bin[o : o + n] = turn_binds(bytes(w.bin[o : o + n]))
	os.makedirs(OUT, exist_ok=True)
	path = os.path.join(OUT, name + ".glb")
	w.save(path)
	return path


def body_key(path: str):
	js, binary = read(path)
	b = next(n for n in js["nodes"] if "mesh" in n and "skin" in n)
	prim = js["meshes"][b["mesh"]]["primitives"][0]
	return accessor_bytes(js, binary, prim["attributes"]["POSITION"])


def main(species: list[str]):
	groups: dict[str, list[str]] = {}
	for f in sorted(glob.glob(os.path.join(ANIMALS, "*_*.glb"))):
		base = os.path.basename(f)
		if base.startswith(SKIP_PREFIX) or base.endswith(SKIP_SUFFIX):
			continue
		groups.setdefault(base.split("_")[0], []).append(f)
	for sp, files in sorted(groups.items()):
		if species and sp not in species:
			continue
		# The most common body is the species; any other body gets its own file.
		bodies: dict[bytes, list[str]] = {}
		for f in files:
			bodies.setdefault(body_key(f), []).append(f)
		main_body = max(bodies.values(), key=len)
		print(os.path.relpath(combine(sp, main_body), ANIMALS), len(main_body), "variants")
		for fs in bodies.values():
			if fs is not main_body:
				for f in fs:
					v = os.path.splitext(os.path.basename(f))[0]
					print(os.path.relpath(combine(v, [f]), ANIMALS), "(own body)")


if __name__ == "__main__":
	main(sys.argv[1:])
