"""Eyelids for the two small eyes on top of the Pulmonoscorpius, so they blink and squint like its large ones.

    python assets/blender/scorpion_lids.py            # after pulmonoscorpius.py, its --diamond and blink.py; run once
    python assets/blender/combine_variants.py Pulmonoscorpius
    python assets/blender/clips_to_data.py Pulmonoscorpius

Works on the finished files. Each small eye gets a copy of the large eye's two lids, bent to fit, on two bones of its
own under Head: LidTopL, LidTopR (from behind) and LidTopLowL, LidTopLowR (from the front). The copies use the same part of
the texture as the large lids, so every colour, gold and diamond fit without being painted again. At rest they lie
inside the head. Squint and Blink turn them in step with the large lids; no other clip knows them.
Needs numpy and the bpy module (for mathutils).
"""
import glob
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402, F401  (mathutils comes with it)
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import blink  # noqa: E402
import clips_to_data as data  # noqa: E402

ANIMALS = blink.ANIMALS
NEW = {"Lid": "LidTop", "LidLow": "LidTopLow"}
FORWARD = 35.0  # degrees the eyes look forward from straight out of the head: the lids close towards someone in front
MARGIN = 3  # degrees deeper in the head than needed
# Where the free edges are, in degrees from where the eye looks: up and backwards is +, down -.
SQUINT = {"Lid": -4.0, "LidLow": -42.0}
SHUT = {"Lid": -30.0, "LidLow": -25.0}
SLANT = 24.0  # the upper lids dip towards the middle in the squint


class Glb:
	"""A .glb taken apart so that views can be added and swapped."""

	def __init__(self, path):
		self.path = path
		self.js, b = data.read(path)
		assert not self.js["asset"].get("extras", {}).get("top_lids"), f"{path} has them already"
		self.js["asset"].setdefault("extras", {})["top_lids"] = 1
		self.raw = [bytes(b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in self.js["bufferViews"]]
		self.names = [n.get("name") for n in self.js["nodes"]]

	def rows(self, i):
		a = self.js["accessors"][i]
		dt = np.dtype(blink.DTYPES[a["componentType"]])
		assert not self.js["bufferViews"][a["bufferView"]].get("byteStride") and not a.get("byteOffset")
		return np.frombuffer(self.raw[a["bufferView"]], dt, a["count"] * blink.WIDTH[a["type"]]).reshape(a["count"], -1)

	def more(self, i, rows):
		"""Adds rows to an accessor that has its view to itself."""
		a = self.js["accessors"][i]
		out = np.vstack([self.rows(i), np.asarray(rows)]).astype(blink.DTYPES[a["componentType"]])
		self.raw[a["bufferView"]], a["count"] = out.tobytes(), len(out)
		if "min" in a:
			a["min"], a["max"] = out.min(0).tolist(), out.max(0).tolist()

	def new(self, rows, kind):
		rows = np.asarray(rows, np.float32)
		self.js["bufferViews"].append({"buffer": 0})
		self.raw.append(rows.tobytes())
		self.js["accessors"].append({"bufferView": len(self.raw) - 1, "componentType": 5126, "count": len(rows), "type": kind})
		return len(self.js["accessors"]) - 1

	def save(self):
		out = bytearray()
		for v, r in zip(self.js["bufferViews"], self.raw):
			v["byteOffset"], v["byteLength"] = len(out), len(r)
			out += r + b"\0" * (-len(r) % 4)
		self.js["buffers"] = [{"byteLength": len(out)}]
		j = json.dumps(self.js, separators=(",", ":")).encode()
		j += b" " * (-len(j) % 4)
		with open(self.path, "wb") as f:
			f.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(j) + len(out), len(j), 0x4E4F534A) + j + struct.pack("<II", len(out), 0x004E4942) + out)


def unit(v):
	return v / np.linalg.norm(v)


def frame(f, up):
	"""Columns: straight out of the eye, the way the upper lid comes from, and along the lid."""
	u = unit(up - f @ up * f)
	return np.stack([f, u, np.cross(f, u)], 1)


def polar(q):
	return np.linalg.norm(q, axis=1), np.degrees(np.arctan2(q[:, 1], q[:, 0])), np.arcsin(np.clip(q[:, 2] / np.linalg.norm(q, axis=1), -1, 1))


def spot(lon, lat):
	"""Directions, and the two ways along the surface there (columns: out, along lon, along lat)."""
	lon = np.radians(lon)
	c, s, cl, sl, o = np.cos(lon), np.sin(lon), np.cos(lat), np.sin(lat), np.zeros_like(lon)
	return np.stack([np.stack([cl * c, cl * s, sl], 1), np.stack([-s, c, o], 1), np.stack([-sl * c, -sl * s, cl], 1)], 2)


def finer(F, share, lat):
	"""Twice as many strips from the free edge to the back: the small eye's upper lid is longer, and has to stay round.
	Returns the faces and, for every corner, its share of each old one."""
	rows, new, out = list(np.eye(len(share))), {}, []

	def half(i, j):
		k = (min(i, j), max(i, j))
		if k not in new:
			new[k] = len(rows)
			rows.append((rows[i] + rows[j]) / 2)
		return new[k]
	for f in F:
		gap = [abs(share[f[k]] - share[f[(k + 1) % 3]]) for k in range(3)]
		if max(gap) < 0.2:  # the lip
			out.append(f)
			continue
		k = int(np.argmin(gap))
		i, j, m = f[k], f[(k + 1) % 3], f[(k + 2) % 3]  # i and j lie along the lid
		p, q = half(j, m), half(i, m)
		out += [(i, j, p), (i, p, q), (q, p, m)]
	return np.array(out), np.array(rows)


def design(a):
	"""From the ordinary body: {new bone: dict(centre, frame, verts it copies, where they go, turns)}."""
	pieces, out = a.pieces(), {}
	head = a.owner[a.faces[:, 0]] == a.bone("Head")
	sizes = {i: a.faces[pieces == i] for i in np.unique(pieces[head])}
	shell = max(sizes.values(), key=len)
	tree = BVHTree.FromPolygons(a.points.tolist(), shell.tolist())
	small = [f for f in sizes.values() if np.ptp(a.points[f].reshape(-1, 3), axis=0).max() < 0.15]
	assert len(small) == 2, "the two small eyes"
	deep = lambda p: min((Vector(x) - at).dot(n) * -1 for x in p for at, n, *_ in [tree.find_nearest(Vector(x))])
	for side in "LR":
		ball = next(f for f in small if (a.points[f[0, 0], 0] > 0) == (side == "R"))
		p = a.points[ball].reshape(-1, 3)
		c, r = (p.min(0) + p.max(0)) / 2, np.ptp(p, axis=0).max() / 2
		E = frame(unit(np.array(tree.find_nearest(Vector(c))[1])), np.array([0, 0, 1.0]))  # glTF: backwards is +z
		E = np.array(Matrix.Rotation(np.radians(-FORWARD), 3, Vector(E[:, 2]))) @ E
		for kind, name in NEW.items():
			old = a.bone(kind + side)
			W = a.world(old)
			B = frame(unit(W[:3, 1]), np.array([0, 1.0, 0]))
			mine = np.flatnonzero(a.owner == old)
			rad, lon, lat = polar((a.points[mine] - W[:3, 3]) @ B)
			sign = 1 if kind == "Lid" else -1
			lon = np.where(sign * lon < -40, lon + sign * 360, lon) * sign  # from the free edge to the back
			share = (lon - lon.min()) / np.ptp(lon)
			at = np.full(len(a.points), -1)
			at[mine] = np.arange(len(mine))
			F = at[a.faces]
			F, mix = finer(F[(F >= 0).all(1)], share, lat) if kind == "Lid" else (F[(F >= 0).all(1)], np.eye(len(mine)))
			rad, lon, lat, share = (mix @ v for v in (rad, lon, lat, share))
			rad = rad / 0.18 * r
			place = lambda edge, back: c + rad[:, None] * (spot(sign * (edge + share * (back - edge)), lat)[:, :, 0] @ E.T)
			rest = next(e for e in range(30, 150) if deep(place(e, e + 100)) > 0.002) + MARGIN
			back = rest + rest - SHUT[kind] * sign + 8
			assert deep(place(rest, back)) > 0.002, f"{name}{side} doesn't fit in the head"
			now = spot(sign * lon, lat)
			to = spot(sign * (rest + share * (back - rest)), lat)
			out[name + side] = dict(copy=old, c=c, E=E, verts=mine, faces=F, mix=mix, P=place(rest, back), now=B @ now, to=E @ to,
				squint=SQUINT[kind] - sign * rest, shut=SHUT[kind] - sign * rest, slant=SLANT * (-1 if side == "R" else 1) if kind == "Lid" else 0)
			print(f"  {name}{side}: rests at {sign * rest}, squints to {SQUINT[kind]:.0f}, shuts at {SHUT[kind]:.0f} degrees", flush=True)
	return out


def turn(d, amount):
	"""The lid's turn in the head's space. amount: 0 open, 1 squinting, 2 shut."""
	k, m = min(amount, 1), max(amount - 1, 0)
	q = Matrix.Rotation(np.radians(d["squint"] * k + (d["shut"] - d["squint"]) * m), 3, Vector(d["E"][:, 2]))
	return np.array(Matrix.Rotation(np.radians(d["slant"] * k * (1 - 0.6 * m)), 3, Vector(d["E"][:, 0])) @ q)


def quat(m):
	q = Matrix(m.tolist()).to_quaternion()
	return np.array([q.x, q.y, q.z, q.w])


def add_bones(g, lids, a):
	head = g.names.index("Head")
	H = a.world(a.bone("Head"))
	skin = g.js["skins"][0]
	for name, d in lids.items():
		M = np.eye(4)
		M[:3, :3], M[:3, 3] = np.stack([d["E"][:, 2], d["E"][:, 0], d["E"][:, 1]], 1), d["c"]  # Y straight out of the head, as on the large lids
		d["local"] = L = np.linalg.inv(H) @ M
		g.js["nodes"].append({"name": name, "translation": L[:3, 3].tolist(), "rotation": quat(L[:3, :3]).tolist()})
		g.names.append(name)
		g.js["nodes"][head]["children"].append(len(g.names) - 1)
		skin["joints"].append(len(g.names) - 1)
		if "inverseBindMatrices" in skin:
			g.more(skin["inverseBindMatrices"], [np.linalg.inv(M).T.ravel()])
		d["M"], d["H"] = M, H


def add_lids(g, lids):
	assert len(g.js["meshes"]) == len(g.js["meshes"][0]["primitives"]) == 1
	p = g.js["meshes"][0]["primitives"][0]
	at, joints = p["attributes"], g.js["skins"][0]["joints"]
	assert set(at) == {"POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"}
	N, uv = g.rows(at["NORMAL"]), g.rows(at["TEXCOORD_0"])
	faces = []
	for name, d in lids.items():
		v, mix = d["verts"], d["mix"]
		faces.append(d["faces"] + g.js["accessors"][at["POSITION"]]["count"])
		normal = np.einsum("nij,nkj,nk->ni", d["to"], d["now"], mix @ N[v])
		normal /= np.linalg.norm(normal, axis=1, keepdims=True)
		g.more(at["POSITION"], d["P"])
		g.more(at["NORMAL"], normal)
		g.more(at["TEXCOORD_0"], mix @ uv[v])
		g.more(at["JOINTS_0"], np.tile([joints.index(g.names.index(name)), 0, 0, 0], (len(mix), 1)))
		g.more(at["WEIGHTS_0"], np.tile([1, 0, 0, 0], (len(mix), 1)))
	faces = np.vstack(faces)
	g.more(p["indices"], faces.reshape(-1, 1))
	return len(faces)


def add_keys(g, anim, lids, amounts, times):
	for name, d in lids.items():
		T, R = [], []
		for k in amounts:
			L = np.linalg.inv(d["H"][:3, :3]) @ turn(d, k) @ d["M"][:3, :3]
			q = quat(L)
			R.append(-q if R and R[-1] @ q < 0 else q)
			T.append(d["local"][:3, 3])
		for path, rows, kind in (("translation", T, "VEC3"), ("rotation", R, "VEC4")):
			anim["samplers"].append({"input": times, "output": g.new(rows, kind), "interpolation": "LINEAR"})
			anim["channels"].append({"sampler": len(anim["samplers"]) - 1, "target": {"node": g.names.index(name), "path": path}})


def squint_keys(g, anim):
	"""How far the squint is at each key of the large lid, and the accessor of the times."""
	ch = next(c for c in anim["channels"] if c["target"]["path"] == "rotation" and g.names[c["target"]["node"]] == "LidLowR")
	s = anim["samplers"][ch["sampler"]]
	q = g.rows(s["output"])
	assert s.get("interpolation", "LINEAR") == "LINEAR"
	ang = 2 * np.arccos(np.clip(np.abs(q @ q[0]), 0, 1))
	return ang / ang.max(), s["input"]


def main():
	bodies = sorted(glob.glob(os.path.join(ANIMALS, "Pulmonoscorpius_*.glb")))
	a = blink.Animal(next(p for p in bodies if p.endswith("_Black.glb")))
	lids = design(a)
	for p in bodies:
		assert np.allclose(blink.Animal(p).points, a.points, atol=1e-4), f"{p} has other corners"
	for path in bodies + [os.path.join(ANIMALS, "Clips", f"Pulmonoscorpius_{c}.glb") for c in ("Squint", "Blink")]:
		g = Glb(path)
		add_bones(g, lids, a)
		faces = add_lids(g, lids) if g.js.get("meshes") else 0
		for anim in g.js.get("animations", []):
			if anim["name"] == "Squint":
				add_keys(g, anim, lids, *squint_keys(g, anim))
			elif anim["name"] == "Blink":
				ease = lambda k: k * k * (3 - 2 * k) if k < 1 else k
				add_keys(g, anim, lids, [ease(k) for k in blink.BLINK], anim["samplers"][0]["input"])
		g.save()
		print(f"{os.path.basename(path)}: 4 bones, {faces} triangles", flush=True)


if __name__ == "__main__":
	main()
