"""Name the root node (and scene) of every animal .glb after its file.

    python assets/blender/name_animal_roots.py

Roblox Studio's importer names an imported model after the file's scene
(or its single root node). The animal generators exported the scene as
"Scene" with a root called "Armature", so every animal came in as "Scene" and Animals.sortImported() couldn't
tell them apart. This renames that root node to the file name
(Horse_Bay.glb -> "Horse_Bay"). Bone nodes, skins and clips are untouched.
Run it after horse.py / cow.py. Standard library only; safe to run twice.
"""

from __future__ import annotations

import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ANIMALS = os.path.normpath(os.path.join(HERE, "..", "Animals"))


def rename(path: str) -> str:
	name = os.path.splitext(os.path.basename(path))[0]
	data = open(path, "rb").read()
	magic, version, _ = struct.unpack_from("<III", data, 0)
	assert magic == 0x46546C67, path
	jlen, jtype = struct.unpack_from("<II", data, 12)
	assert jtype == 0x4E4F534A, path
	js = json.loads(data[20 : 20 + jlen])
	rest = data[20 + jlen :]
	scene = js["scenes"][js.get("scene", 0)]
	roots = scene["nodes"]
	assert len(roots) == 1, f"{path}: expected one root node, found {len(roots)}"
	js["nodes"][roots[0]]["name"] = name
	scene["name"] = name
	body = json.dumps(js, separators=(",", ":")).encode()
	body += b" " * ((4 - len(body) % 4) % 4)
	out = struct.pack("<III", magic, version, 12 + 8 + len(body) + len(rest))
	out += struct.pack("<II", len(body), jtype) + body + rest
	with open(path, "wb") as fh:
		fh.write(out)
	return name


def main():
	for folder in (ANIMALS, os.path.join(ANIMALS, "Clips")):
		for f in sorted(os.listdir(folder)):
			if f.endswith(".glb"):
				print(os.path.join(os.path.basename(folder), f), "->", rename(os.path.join(folder, f)))


if __name__ == "__main__":
	main()
