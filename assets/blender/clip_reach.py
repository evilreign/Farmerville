"""Change how far one bone moves in finished clips, and leave every other key alone.

    python assets/blender/clip_reach.py Komodo      # the tongue comes 0.95 out, not 0.6
    python assets/blender/clip_reach.py Millipede   # the pincers open wider, and open in Walk, Run and Flee too

Run once, on clips from before the change; the same numbers stand in komodo_dragon.py and arthropleura.py. Then run
clips_to_data.py for the species, and upload the changed clips again.
"""
import json
import math
import os
import struct
import sys

import numpy as np

CLIPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Animals", "Clips")
MARK = "reach"


def mul(a, b):
	ax, ay, az, aw = np.moveaxis(np.asarray(a, float), -1, 0)
	bx, by, bz, bw = np.moveaxis(np.asarray(b, float), -1, 0)
	return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
		aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


class Clip:
	def __init__(self, species, clip):
		self.path = os.path.join(CLIPS, f"{species}_{clip}.glb")
		data = open(self.path, "rb").read()
		n = struct.unpack_from("<I", data, 12)[0]
		self.js, self.bin = json.loads(data[20:20 + n]), bytearray(data[28 + n:])
		assert MARK not in self.js["asset"].get("extras", {}), f"{self.path} is changed already"
		self.an = self.js["animations"][0]

	def get(self, i):
		a = self.js["accessors"][i]
		v = self.js["bufferViews"][a["bufferView"]]
		k = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
		assert a["componentType"] == 5126 and not v.get("byteStride")
		return np.frombuffer(self.bin, "<f4", a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k).astype(float)

	def add(self, x):
		x = np.asarray(x, "<f4")
		self.bin += b"\0" * (-len(self.bin) % 4)
		self.js["bufferViews"].append({"buffer": 0, "byteOffset": len(self.bin), "byteLength": x.nbytes})
		self.bin += x.tobytes()
		a = {"bufferView": len(self.js["bufferViews"]) - 1, "componentType": 5126, "count": len(x), "type": {1: "SCALAR", 3: "VEC3", 4: "VEC4"}[x.shape[1]]}
		if x.shape[1] == 1:
			a.update(min=[float(x.min())], max=[float(x.max())])
		self.js["accessors"].append(a)
		return len(self.js["accessors"]) - 1

	def channel(self, bone, path):
		"""The channel's sampler, and the bone's rest value."""
		for c in self.an["channels"]:
			n = self.js["nodes"][c["target"]["node"]]
			if n.get("name") == bone and c["target"]["path"] == path:
				s = self.an["samplers"][c["sampler"]]
				assert s.get("interpolation") in ("LINEAR", "STEP")
				return c, s, np.array(n[path], float)

	def put(self, c, s, values, times=None, how=None):
		self.an["samplers"].append({"input": s["input"] if times is None else self.add(times), "output": self.add(values), "interpolation": how or s["interpolation"]})
		c["sampler"] = len(self.an["samplers"]) - 1

	def save(self):
		self.js["asset"].setdefault("extras", {})[MARK] = 1
		self.bin += b"\0" * (-len(self.bin) % 4)
		self.js["buffers"][0]["byteLength"] = len(self.bin)
		j = json.dumps(self.js, separators=(",", ":")).encode()
		j += b" " * (-len(j) % 4)
		with open(self.path, "wb") as f:
			f.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(j) + len(self.bin), len(j), 0x4E4F534A) + j + struct.pack("<II", len(self.bin), 0x004E4942) + self.bin)


def komodo():
	for clip in ("Idle", "Walk", "Graze", "Startle", "Struggle", "Exhausted", "Flee"):
		k = Clip("KomodoDragon", clip)
		c, s, rest = k.channel("Tongue", "translation")
		k.put(c, s, rest + (k.get(s["output"]) - rest) * 0.95 / 0.6)
		k.save()


WIDER = dict(Idle=3.0, Graze=1.6, Startle=1.4, Struggle=1.5, Exhausted=1.6)
MOVING = dict(Walk=(18, 8, 6), Run=(10, 14, 6), Flee=(8, 20, 6))  # frames, degrees, and how much they work


def turn(q):
	x, y, z, w = q
	return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
		[2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def skin_of(bone):
	"""The pincer's corners in the space of its bone, from the finished model (pincers.py has run)."""
	data = open(os.path.join(CLIPS, "..", "Arthropleura_RustBrown.glb"), "rb").read()
	n = struct.unpack_from("<I", data, 12)[0]
	js, b = json.loads(data[20:20 + n]), data[28 + n:]
	assert js["asset"]["extras"]["pincers"]
	def view(i):
		a = js["accessors"][i]
		v = js["bufferViews"][a["bufferView"]]
		k = {"VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
		return np.frombuffer(b, {5121: "u1", 5123: "<u2", 5126: "<f4"}[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
	at = js["meshes"][0]["primitives"][0]["attributes"]
	k = [js["nodes"][i]["name"] for i in js["skins"][0]["joints"]].index(bone)
	J, W = view(at["JOINTS_0"]), view(at["WEIGHTS_0"])
	P = view(at["POSITION"])[J[np.arange(len(J)), W.argmax(1)] == k]
	B = view(js["skins"][0]["inverseBindMatrices"])[k].reshape(4, 4).T
	return P @ B[:3, :3].T + B[:3, 3]


def over_ground(k, bone, q, times, points):
	"""Tilt the pincer up about the head's crosswise axis in the frames where it would dip into the ground."""
	nodes = k.js["nodes"]
	parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
	keys = {}
	for c in k.an["channels"]:
		s = k.an["samplers"][c["sampler"]]
		keys[c["target"]["node"], c["target"]["path"]] = k.get(s["input"])[:, 0], k.get(s["output"])
	me = next(i for i, n in enumerate(nodes) if n.get("name") == bone)
	def value(i, path, t, rest):
		if t is None or (i, path) not in keys:
			return np.array(nodes[i].get(path, rest), float)
		ts, x = keys[i, path]
		v = np.array([np.interp(t, ts, x[:, a]) for a in range(x.shape[1])])
		return v / np.linalg.norm(v) if path == "rotation" else v
	def world(i, t):
		R, T = np.eye(3), np.zeros(3)
		while i is not None:
			r, v = turn(value(i, "rotation", t, [0, 0, 0, 1])), value(i, "translation", t, [0, 0, 0])
			R, T = r @ R, r @ T + v
			i = parent.get(i)
		return R, T
	across = world(parent[me], None)[0].T @ [1, 0, 0]
	most, out = 0, []
	for a, t in zip(q, times):
		R, T = world(parent[me], t)
		v = value(me, "translation", t, [0, 0, 0])
		def low(deg):
			h = math.radians(deg) / 2
			b = mul(np.append(across * math.sin(h), math.cos(h)), a)
			return (T + (v + points @ turn(b).T) @ R.T)[:, 1].min(), b
		lo, hi = 0.0, 15.0  # the most: for one frame of Startle the head itself is down
		if low(0)[0] < GROUND:
			for _ in range(20):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if low(mid)[0] < GROUND else (lo, mid)
			most = max(most, hi)
			a = low(hi)[1]
		out.append(a)
	if most:
		print(f"  tilted up by {most:.1f} degrees at most")
	return np.array(out)


GROUND = 0.02


def millipede():
	axis = {}
	points = {b: skin_of(b) for b in ("MandibleL", "MandibleR")}
	k = Clip("Arthropleura", "Startle")
	for bone in ("MandibleL", "MandibleR"):
		_, s, rest = k.channel(bone, "rotation")
		d = mul(rest * [-1, -1, -1, 1], k.get(s["output"]))
		d = d[abs(d[:, 3]).argmin()]
		d *= np.sign(d[3])
		axis[bone] = d[:3] / np.linalg.norm(d[:3])
	for clip in list(WIDER) + list(MOVING):
		k = Clip("Arthropleura", clip)
		for bone, a in axis.items():
			c, s, rest = k.channel(bone, "rotation")
			if clip in WIDER:
				d = mul(rest * [-1, -1, -1, 1], k.get(s["output"]))
				d *= np.sign(d[:, 3:])
				angle, times = 2 * np.arctan2(d[:, :3] @ a, d[:, 3]) * WIDER[clip], None
			else:
				n, mid, work = MOVING[clip]
				f = np.arange(n + 1)
				angle = np.radians(mid + work * np.sin(2 * math.pi * f / n))
				old = k.get(s["input"])[:, 0]
				assert abs(old[-1] - old[0] - n / 24) < 1e-3, (clip, old)
				times = (old[0] + f / 24)[:, None]
			print(clip, bone, f"{np.degrees(angle.min()):.1f} to {np.degrees(angle.max()):.1f} degrees")
			q = mul(rest, np.concatenate([a * np.sin(angle / 2)[:, None], np.cos(angle / 2)[:, None]], 1))
			q = over_ground(k, bone, q, (k.get(s["input"]) if times is None else times)[:, 0], points[bone])
			k.put(c, s, q, times, None if clip in WIDER else "LINEAR")
		k.save()


if __name__ == "__main__":
	{"Komodo": komodo, "Millipede": millipede}[sys.argv[1]]()
