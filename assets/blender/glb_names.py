"""Name a single-mesh .glb's node, mesh and scene after its file.

Roblox Studio imports a file with one mesh as a lone MeshPart named after that
mesh, so a bush exported as "Leaves" or a tuft exported as "Grass" would all
come in with the same name. small_assets.py and trees.py call this after each
export; files with more than one node (trees, flowers: Trunk/Leaves,
Stems/Petals) are left as they are. Standard library only; safe to run twice.

    python assets/blender/glb_names.py assets/Bushes/*.glb assets/Grass/*.glb
"""

from __future__ import annotations

import json
import os
import struct
import sys


def name_single_mesh(path: str) -> bool:
	name = os.path.splitext(os.path.basename(path))[0]
	data = open(path, "rb").read()
	magic, version, _ = struct.unpack_from("<III", data, 0)
	assert magic == 0x46546C67, path
	jlen, jtype = struct.unpack_from("<II", data, 12)
	assert jtype == 0x4E4F534A, path
	js = json.loads(data[20 : 20 + jlen])
	rest = data[20 + jlen :]
	scene = js["scenes"][js.get("scene", 0)]
	scene["name"] = name
	single = len(js.get("nodes", [])) == 1 and len(js.get("meshes", [])) == 1
	if single:
		js["nodes"][0]["name"] = name
		js["meshes"][0]["name"] = name
	body = json.dumps(js, separators=(",", ":")).encode()
	body += b" " * ((4 - len(body) % 4) % 4)
	out = struct.pack("<III", magic, version, 12 + 8 + len(body) + len(rest))
	out += struct.pack("<II", len(body), jtype) + body + rest
	with open(path, "wb") as fh:
		fh.write(out)
	return single


if __name__ == "__main__":
	for p in sys.argv[1:]:
		print(p, "renamed" if name_single_mesh(p) else "multi-mesh: scene only")
