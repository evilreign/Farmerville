"""Animals whose normal size grew after they were modelled (elephant, giraffe, rhino): mix in first.

The species script keeps the measures it was modelled in. Once every exported file has passed its checks, GROW scales the
files themselves (mesh, bones and clips), so in the game size 1 simply is the bigger animal, and everything measured from
the files or printed for Animals.SPECIES (speeds, eyes, neck) fits it. Pictures with the player show the true proportion.
"""

from __future__ import annotations

import json
import re
import struct

import numpy as np

import zone6_common as Z


def scale_glb(path, k):
	"""Scales a skinned .glb about its origin, in place."""
	raw = open(path, "rb").read()
	n = struct.unpack_from("<I", raw, 12)[0]
	js = json.loads(raw[20:20 + n])
	data = bytearray(raw[28 + n:28 + n + struct.unpack_from("<I", raw, 20 + n)[0]])

	def scaled(i, columns):
		a = js["accessors"][i]
		view = js["bufferViews"][a["bufferView"]]
		width = {"VEC3": 3, "MAT4": 16}[a["type"]]
		assert a["componentType"] == 5126 and view.get("byteStride", 4 * width) == 4 * width
		at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
		v = np.frombuffer(data, "<f4", a["count"] * width, at).reshape(-1, width).copy()
		v[:, columns] *= k
		data[at:at + v.nbytes] = v.tobytes()
		if "min" in a:
			a["min"], a["max"] = v.min(0).tolist(), v.max(0).tolist()
	for i in {p["attributes"]["POSITION"] for m in js["meshes"] for p in m["primitives"]}:
		scaled(i, slice(None))
	for i in {s["inverseBindMatrices"] for s in js.get("skins", [])}:
		scaled(i, slice(12, 15))
	for i in {a["samplers"][c["sampler"]]["output"] for a in js.get("animations", []) for c in a["channels"] if c["target"]["path"] == "translation"}:
		scaled(i, slice(None))
	for node in js["nodes"]:
		assert "matrix" not in node
		if "translation" in node:
			node["translation"] = [x * k for x in node["translation"]]
	head = json.dumps(js, separators=(",", ":")).encode()
	head += b" " * (-len(head) % 4)
	with open(path, "wb") as f:
		f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(data)) + struct.pack("<I4s", len(head), b"JSON") + head)
		f.write(struct.pack("<I4s", len(data), b"BIN\0") + data)


class Grown:
	GROW = 1.0

	def verify(self, paths):
		super().verify(paths)
		for p in paths:
			scale_glb(p, self.GROW)
		Z.clear_scene()
		Z.bpy.ops.import_scene.gltf(filepath=paths[-1])
		ob = next(o for o in Z.bpy.data.objects if o.type == "MESH" and o.vertex_groups)
		next(o for o in Z.bpy.data.objects if o.type == "ARMATURE").data.pose_position = "REST"
		Z.bpy.context.view_layer.update()
		co = Z.eval_verts(ob)
		size = co.max(0) - co.min(0)
		print(f"scaled by {self.GROW}: {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} studs")
		if abs(co[:, 2].min()) > 0.02 or not all(lo * self.GROW <= s <= hi * self.GROW for s, (lo, hi) in zip(size, self.SIZE)):
			raise SystemExit("the scaled files are off")

	def luau(self):
		num = lambda m: f"{float(m) * self.GROW:.3f}".rstrip("0").rstrip(".")

		def field(m):
			if m[1].lower().endswith("axis"):
				return m[0]
			return m[1] + " = " + m[2] + re.sub(r"-?\d+(\.\d+)?(e-?\d+)?", lambda q: num(q[0]), m[3])
		return [re.sub(r"(\w+) = (Vector3\.new)?(\([^)]*\)|-?[\d.]+)", lambda m: field([m[0], m[1], m[2] or "", m[3]]), s) for s in super().luau()]

	def load(self, path, loc, yaw):
		"""Back at the size the cameras were set up for."""
		arm, acts = super().load(path, loc, yaw)
		top = arm
		while top.parent is not None:
			top = top.parent
		top.scale = (1 / self.GROW,) * 3
		return arm, acts

	def previews(self):
		full = Z.capsule_player

		def player(x, y):
			ob = full(x, y)
			ob.scale = (1 / self.GROW,) * 3  # shrunk with the animal
			return ob
		Z.capsule_player = player
		try:
			super().previews()
		finally:
			Z.capsule_player = full
