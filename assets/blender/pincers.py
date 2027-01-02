"""Make the Arthropleura's pincers bigger in its finished files (JAW_SIZE in arthropleura.py does the same there).

    python assets/blender/pincers.py        # then combine_variants.py Arthropleura

Each pincer hangs on one bone alone, so its corners are moved out from the root of that bone. Run once.
"""
import glob
import json
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = np.array([1.35, 1.5, 1.75])  # breadth, height, length: glTF axes


def main():
	for path in sorted(glob.glob(os.path.join(HERE, "..", "Animals", "Arthropleura_*.glb"))):
		data = open(path, "rb").read()
		n = struct.unpack_from("<I", data, 12)[0]
		js, b = json.loads(data[20:20 + n]), bytearray(data[28 + n:])
		assert not js["asset"].get("extras", {}).get("pincers"), f"{path} is changed already"

		def view(i):
			a = js["accessors"][i]
			v = js["bufferViews"][a["bufferView"]]
			assert not v.get("byteStride")
			k = {"VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
			kind = {5121: "u1", 5123: "<u2", 5126: "<f4"}[a["componentType"]]
			return np.frombuffer(b, kind, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)

		skin = js["skins"][0]
		names = [js["nodes"][i]["name"] for i in skin["joints"]]
		for p in js["meshes"][0]["primitives"]:
			at = p["attributes"]
			P, N, J, W = (view(at[k]) for k in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"))
			main_bone = J[np.arange(len(J)), W.argmax(1)]
			for bone in ("MandibleL", "MandibleR"):
				k = names.index(bone)
				root = np.linalg.inv(view(skin["inverseBindMatrices"])[k].reshape(4, 4).T)[:3, 3]
				mine = main_bone == k
				assert mine.sum() == 54 and not ((J == k) & (W > 0)).any(1)[~mine].any()
				P[mine] = root + (P[mine] - root) * SIZE
				m = N[mine] / SIZE
				N[mine] = m / np.linalg.norm(m, axis=1, keepdims=True)
				print(os.path.basename(path), bone, P[mine].min(0).round(2), P[mine].max(0).round(2))
			js["accessors"][at["POSITION"]].update(min=P.min(0).tolist(), max=P.max(0).tolist())
		js["asset"].setdefault("extras", {})["pincers"] = 1
		j = json.dumps(js, separators=(",", ":")).encode()
		j += b" " * (-len(j) % 4)
		with open(path, "wb") as f:
			f.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(j) + len(b), len(j), 0x4E4F534A) + j + struct.pack("<II", len(b), 0x004E4942) + b)


if __name__ == "__main__":
	main()
