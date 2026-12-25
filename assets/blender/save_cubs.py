"""Saves a cat that turned out too young as a cub: the same model, colours and clips, made small and renamed.

    python assets/blender/save_cubs.py          # needs only numpy

It read the jaguar and tiger of 25 December 2026 (Alex: "Mark them as cubs and save them but dont put them in the
game") and wrote assets/Animals/Cubs. Those models are the cubs now; Jaguar and Tiger in assets/Animals are the
adults, so do not run it again on them. jungle_cat_cubs.py is the generator the cubs came from.
"""

from __future__ import annotations

import glob
import json
import os
import struct
import sys

import numpy as np

SCALE = 0.5  # next to the adults
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Animals")


def shrink(src, dst, old, new, k=SCALE):
	"""Copies a .glb at k times its size, with `old` replaced by `new` in every name."""
	raw = open(src, "rb").read()
	n = struct.unpack("<I", raw[12:16])[0]
	doc, data = json.loads(raw[20:20 + n]), bytearray(raw[28 + n:])
	done = set()

	def times(i, cols):  # scales these columns of a float accessor in place
		if i in done:
			return
		done.add(i)
		a = doc["accessors"][i]
		v = doc["bufferViews"][a["bufferView"]]
		width = {"VEC3": 3, "MAT4": 16}[a["type"]]
		assert a["componentType"] == 5126 and v.get("byteStride", width * 4) == width * 4 and not a.get("sparse")
		at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
		m = np.frombuffer(data, np.float32, a["count"] * width, at).reshape(-1, width).copy()
		m[:, cols] *= k
		data[at:at + m.nbytes] = m.tobytes()
		for key in ("min", "max"):
			if key in a:
				a[key] = [float(np.float32(x * k)) if c in cols else x for c, x in enumerate(a[key])]

	for mesh in doc["meshes"]:
		for p in mesh["primitives"]:
			times(p["attributes"]["POSITION"], [0, 1, 2])
	for skin in doc["skins"]:
		times(skin["inverseBindMatrices"], [12, 13, 14])
	for node in doc["nodes"]:
		if "translation" in node:
			node["translation"] = [x * k for x in node["translation"]]
	for anim in doc.get("animations", []):
		for c in anim["channels"]:
			if c["target"]["path"] == "translation":
				times(anim["samplers"][c["sampler"]]["output"], [0, 1, 2])

	def rename(v):
		if isinstance(v, dict):
			return {a: rename(b) if a != "name" else b.replace(old, new) for a, b in v.items()}
		return [rename(b) for b in v] if isinstance(v, list) else v
	doc = rename(doc)
	head = json.dumps(doc, separators=(",", ":")).encode()
	head += b" " * (-len(head) % 4)
	os.makedirs(os.path.dirname(dst), exist_ok=True)
	with open(dst, "wb") as f:
		f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(data)))
		f.write(struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(data), b"BIN\0") + data)


if __name__ == "__main__":
	if "--again" not in sys.argv and os.path.exists(os.path.join(ROOT, "Cubs", "Combined")):
		sys.exit("The cubs are saved already; Jaguar and Tiger are the adults now.")
	for old in ("Jaguar", "Tiger"):
		for src in glob.glob(f"{ROOT}/{old}_*.glb") + glob.glob(f"{ROOT}/Clips/{old}_*.glb") + [f"{ROOT}/Combined/{old}.glb"]:
			dst = os.path.join(ROOT, "Cubs", os.path.relpath(src, ROOT)).replace(old, old + "Cub")
			shrink(src, dst, old, old + "Cub")
			print(os.path.relpath(dst, ROOT))
