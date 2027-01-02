"""Gives an animal whose mouth was only painted on a mouth that opens: lips, gums, tongue and teeth.

    python3 assets/blender/mouths.py Duck Goat ...        rewrites assets/Animals/<species>_*.glb in place
    python3 assets/blender/mouths.py --out DIR Duck ...   writes them to DIR instead
    python3 assets/blender/mouths.py gold                 then paints the gold skins in assets/Finishes

Works on the finished .glb files, so nothing but the mouth changes: the skin is cut along the painted line
(LINE, seen from the side), what lies below goes with the Jaw bone, and the two halves are closed from the inside
by a palate and a floor with a hollow between them. Shut, the lips meet exactly and everything else is out of sight
in that hollow. The bones stay as they are, so every clip that turned the Jaw before now opens the mouth.

The colours of the inside sit in a small square of the texture that no face used. `gold` paints the same square
in the gold skins. Run it once on a file: a second run stops, because the mouth is there. A species' own generator writes
bodies without a mouth, so run this again after it, then combine_variants.py.
"""
import glob
import io
import json
import os
import struct
import sys

import numpy as np
import bpy  # noqa: F401  (brings mathutils along)
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TYPES = {5126: ("<f4", 4), 5123: ("<u2", 2), 5125: ("<u4", 4), 5121: ("u1", 1)}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
MARK = "mouth"  # in the mesh's extras, once it has one

# line: the lips from the corner of the mouth to past the tip, (forward, up) in studs. back: how far the hollow goes on
# behind the corners. up, down: how deep the palate and the floor are at most. ramp: how soon the lower lip is fully free.
# fine: the longest edge near the lips.
# tongue: (width, length) as parts of the mouth's; fork: a forked one on the bone Tongue, which the clips
# flick out, in place of the thin one the body came with. teeth: see teeth().
SPECIES = {
	"Duck": dict(line=[(0.585, 1.345), (0.65, 1.337), (0.72, 1.333), (0.82, 1.335)], back=0.03, up=0.022, down=0.02, ramp=0.05, tongue=(0.55, 0.8)),
	"Goat": dict(line=[(2.13, 2.405), (2.2, 2.385), (2.3, 2.36), (2.4, 2.355)], back=0.08, up=0.03, down=0.03, ramp=0.06, tongue=(0.6, 0.8), gum=0.76, teeth="grazer"),
	"Emu": dict(line=[(1.345, 5.143), (1.5, 5.138), (1.7, 5.132)], back=0.04, up=0.03, down=0.03, ramp=0.06, tongue=(0.5, 0.65)),
	"Flamingo": dict(line=[(1.19, 5.2), (1.3, 5.19), (1.38, 5.165), (1.43, 5.13), (1.47, 5.08), (1.5, 5.02), (1.53, 4.96), (1.56, 4.88), (1.62, 4.7)], back=0.05, up=0.045, down=0.045, ramp=0.08, fine=0.14, tongue=(0.55, 0.7)),
	"Toucan": dict(line=[(0.53, 1.6), (0.9, 1.585), (1.15, 1.57), (1.23, 1.55), (1.29, 1.48), (1.36, 1.3)], back=0.06, up=0.06, down=0.045, ramp=0.1, tongue=(0.45, 0.75)),
	"Sloth": dict(line=[(1.635, 1.387), (1.67, 1.368), (1.7, 1.357), (1.8, 1.35)], back=0.11, up=0.035, down=0.035, ramp=0.05, tongue=(0.6, 0.8), gum=0.8, teeth="pegs"),
	"Lemur": dict(line=[(1.23, 1.943), (1.4, 1.95), (1.6, 1.958)], back=0.05, up=0.035, down=0.03, ramp=0.08, tongue=(0.6, 0.8), gum=0.72, teeth="small", fine=0.15),
	"Gorilla": dict(line=[(1.91, 3.54), (2.1, 3.545), (2.3, 3.56), (2.5, 3.57)], back=0.15, up=0.09, down=0.09, ramp=0.12, tongue=(0.6, 0.8), gum=0.74, teeth="ape"),
	"KomodoDragon": dict(line=[(2.53, 1.55), (2.7, 1.553), (3.0, 1.58), (3.4, 1.605), (3.7, 1.61)], back=0.1, up=0.07, down=0.07, ramp=0.15, teeth="lizard", fine=0.1, fork=True),
}
FLESH, TONGUE, TOOTH = 0, 1, 2
# Each colour from the front of the mouth to the throat.
COLOURS = {FLESH: ((178, 84, 86), (58, 20, 26)), TONGUE: ((222, 122, 128), (150, 62, 72)), TOOTH: ((246, 240, 220), (214, 200, 166))}
PALE = (242, 206, 198)  # the Komodo dragon's tongue, as in Alex's photo
PATCH = (30, 24, 20, 16, 12, 9)  # pixels of a 512 texture: the largest that fits


def step(a, b, x):
	t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
	return t * t * (3 - 2 * t)


class Glb:
	def __init__(self, path):
		d = open(path, "rb").read()
		n = struct.unpack("<I", d[12:16])[0]
		self.js, b = json.loads(d[20:20 + n]), d[28 + n:]
		self.views = [b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in self.js["bufferViews"]]

	def get(self, i):
		a = self.js["accessors"][i]
		t, size = TYPES[a["componentType"]]
		n = WIDE[a["type"]]
		stride = self.js["bufferViews"][a["bufferView"]].get("byteStride", size * n)
		return np.ndarray((a["count"], n), t, self.views[a["bufferView"]], a.get("byteOffset", 0), (stride, size)).copy()

	def put(self, i, data):
		"""Gives accessor i other contents, in a view of its own."""
		a = self.js["accessors"][i]
		old = self.js["bufferViews"][a["bufferView"]]
		data = np.ascontiguousarray(data.astype(TYPES[a["componentType"]][0]))
		shared = sum(x.get("bufferView") == a["bufferView"] for x in self.js["accessors"]) > 1
		if shared:
			self.js["bufferViews"].append({k: v for k, v in old.items() if k not in ("byteStride", "byteOffset")})
			self.views.append(b"")
			a["bufferView"] = len(self.views) - 1
		a.pop("byteOffset", None)
		old.pop("byteStride", None) if not shared else None
		self.views[a["bufferView"]] = data.tobytes()
		a["count"] = len(data)
		if "min" in a:
			a["min"], a["max"] = data.min(0).tolist(), data.max(0).tolist()

	def save(self, path):
		blob = b""
		for v, raw in zip(self.js["bufferViews"], self.views):
			blob += bytes(-len(blob) % 4)
			v["buffer"], v["byteOffset"], v["byteLength"] = 0, len(blob), len(raw)
			blob += raw
		blob += bytes(-len(blob) % 4)
		self.js["buffers"] = [{"byteLength": len(blob)}]
		head = json.dumps(self.js, separators=(",", ":")).encode()
		head += b" " * (-len(head) % 4)
		with open(path, "wb") as f:
			f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(blob)) + struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(blob), 0x004E4942) + blob)


class Skin:
	"""The mesh as loose arrays. Corners that only the texture keeps apart share a number in `weld`."""

	def __init__(self, data, tris):
		self.data, self.tris = data, tris

	@property
	def weld(self):
		_, k = np.unique(np.round(self.data["POSITION"] * 2e4).astype(np.int64), axis=0, return_inverse=True)
		return k.ravel()

	def split(self, where):
		"""where(a, b) gives for edges between corners a and b the part of the way to cut at, or nan. Both sides of an edge are cut alike."""
		w = self.weld
		a, b = self.tris, np.roll(self.tris, -1, 1)
		flip = w[a] > w[b]
		lo, hi = np.where(flip, b, a), np.where(flip, a, b)
		t = where(lo.ravel(), hi.ravel()).reshape(lo.shape)
		made, more, out, n = {}, [], [], len(self.data["POSITION"])
		for f in range(len(a)):
			cut = ~np.isnan(t[f])
			if not cut.any():
				out.append(self.tris[f])
				continue
			m = [None] * 3
			for k in np.nonzero(cut)[0]:
				key = (lo[f, k], hi[f, k])
				if key not in made:
					made[key] = n + len(more)
					more.append((lo[f, k], hi[f, k], t[f, k]))
				m[k] = made[key]
			v = self.tris[f]
			c = int(cut.sum())
			if c == 3:
				out += [(v[0], m[0], m[2]), (m[0], v[1], m[1]), (m[2], m[1], v[2]), (m[0], m[1], m[2])]
			elif c == 1:
				k = int(np.nonzero(cut)[0][0])
				p, q, r = v[k], v[(k + 1) % 3], v[(k + 2) % 3]
				out += [(p, m[k], r), (m[k], q, r)]
			else:
				k = int(np.nonzero(~cut)[0][0])  # p-q is whole
				p, q, r, mq, mp = v[k], v[(k + 1) % 3], v[(k + 2) % 3], m[(k + 1) % 3], m[(k + 2) % 3]
				out += [(mp, mq, r), (p, q, mq), (p, mq, mp)]
		if more:
			i, j, s = (np.array(x) for x in zip(*more))
			for k, d in self.data.items():
				x = d[i] + (d[j] - d[i]) * s[:, None]
				if k == "NORMAL":
					x /= np.linalg.norm(x, axis=1)[:, None] + 1e-12
				self.data[k] = np.concatenate([d, x])
		self.tris = np.array(out)


def piece_at_front(skin, weld, mine):
	"""Which corners belong to the connected skin that reaches the front of the head."""
	label = np.arange(weld.max() + 1)
	e = weld[skin.tris]
	while True:
		low = label[e].min(1)
		new = label.copy()
		for k in range(3):
			np.minimum.at(new, e[:, k], low)
		new = new[new]
		if (new == label).all():
			break
		label = new
	roots = label[weld]
	heads = roots[mine]
	kinds, count = np.unique(heads, return_counts=True)
	return roots == kinds[count.argmax()]


def free_square(uv, tris, n=512):
	"""The top left pixel and the size of an unused square."""
	used = np.zeros((n, n), bool)
	for t in uv[tris] * n:
		lo, hi = np.floor(t.min(0)).astype(int) - 2, np.ceil(t.max(0)).astype(int) + 2
		x, y = np.meshgrid(np.arange(max(lo[0], 0), min(hi[0], n)), np.arange(max(lo[1], 0), min(hi[1], n)))
		p = np.stack([x + 0.5, y + 0.5], -1)
		e = [(t[(k + 1) % 3] - t[k]) for k in range(3)]
		s = np.sign(e[0][0] * (t[2] - t[0])[1] - e[0][1] * (t[2] - t[0])[0]) or 1
		ok = np.ones(x.shape, bool)
		for k in range(3):
			d = (e[k][0] * (p[..., 1] - t[k][1]) - e[k][1] * (p[..., 0] - t[k][0])) * s / (np.linalg.norm(e[k]) + 1e-9)
			ok &= d > -2
		used[y[ok], x[ok]] = True
	full = np.pad(used.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
	for k in PATCH:
		y, x = np.nonzero(full[k:, k:] - full[:-k, k:] - full[k:, :-k] + full[:-k, :-k] == 0)
		if len(x):
			return int(x[0]), int(y[0]), k
	raise SystemExit("no free square in the texture")


def paint(raw, square, kind="colour", fork=None):
	"""The picture with the inside of the mouth painted in the free square. fork: where the forked tongue is in it."""
	im = Image.open(io.BytesIO(raw))
	form, mode = im.format, im.mode
	a = np.array(im.convert("RGBA" if "A" in mode else "RGB"))
	k = a.shape[0] / 512
	x, y, n = (int(round(c * k)) for c in square)
	if kind == "colour":
		if fork is not None:
			mask = Image.new("L", im.size)
			for t in fork % 1:
				ImageDraw.Draw(mask).polygon([(u * im.size[0], v * im.size[1]) for u, v in t], fill=255, outline=255)
			a[np.array(mask) > 0, :3] = PALE
		for c, (near, far) in COLOURS.items():
			row = np.linspace(-0.15, 1.15, n).clip(0, 1)[:, None]
			a[y:y + n, x + n * c // 3:x + n * (c + 1) // 3, :3] = (np.array(near) * (1 - row) + np.array(far) * row)[:, None]
	else:
		a[y:y + n, x:x + n, :3] = {"normal": (128, 128, 255), "metalRough": (255, 130, 0), "metal": 0, "rough": 130}[kind]
	if a.shape[2] == 4:
		a[y:y + n, x:x + n, 3] = 255
	im = Image.fromarray(a).convert(mode)
	out = io.BytesIO()
	im.save(out, form, **(dict(quality=95, subsampling=0) if form == "JPEG" else {}))
	return out.getvalue()


def paint_all(glb, mat, square, fork=None):
	m = glb.js["materials"][mat]
	pbr = m["pbrMetallicRoughness"]
	for tex, kind in ((pbr.get("baseColorTexture"), "colour"), (m.get("normalTexture"), "normal"), (pbr.get("metallicRoughnessTexture"), "metalRough")):
		if tex:
			v = glb.js["images"][glb.js["textures"][tex["index"]]["source"]]["bufferView"]
			glb.views[v] = paint(glb.views[v], square, kind, fork)


def ruled(rows, close=False):
	"""Triangles between rows of corner numbers."""
	out = []
	for r, s in zip(rows, rows[1:]):
		n = len(r)
		for i in range(n if close else n - 1):
			j = (i + 1) % n
			out += [(r[i], r[j], s[j]), (r[i], s[j], s[i])]
	return out


class Inside:
	"""Collects the new surfaces. Points are (x, forward, up)."""

	def __init__(self):
		self.P, self.UV, self.N, self.W, self.T = [], [], [], [], []
		self.n = 0

	def add(self, P, tris, uv, w, out):
		"""out: for each triangle's middle, the way it should face."""
		P, tris = np.asarray(P, float), np.asarray(tris)
		q = P[tris]
		nor = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
		keep = np.linalg.norm(nor, axis=1) > 1e-10
		tris, nor, q = tris[keep], nor[keep], q[keep]
		want = out(q.mean(1)) if callable(out) else np.broadcast_to(out, nor.shape)
		turn = (nor * want).sum(1) < 0
		tris[turn] = tris[turn][:, ::-1]
		nor[turn] *= -1
		N = np.zeros_like(P)
		for k in range(3):
			np.add.at(N, tris[:, k], nor)
		N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
		# (x, forward, up) -> (x, up, -forward) is a turn, not a mirror, so the winding holds
		self.P.append(P); self.N.append(N); self.UV.append(np.broadcast_to(uv, (len(P), 2))); self.W.append(np.broadcast_to(w, len(P)))
		self.T.append(tris + self.n)
		self.n += len(P)


def add_mouth(path, out, S, square=None):
	glb = Glb(path)
	mesh = glb.js["meshes"][0]
	if mesh.get("extras", {}).get(MARK):
		raise SystemExit(f"{path} has its mouth already")
	assert len(mesh["primitives"]) == 1, path
	prim = mesh["primitives"][0]
	names = [glb.js["nodes"][i].get("name") for i in glb.js["skins"][0]["joints"]]
	bones = len(names)
	at = prim["attributes"]
	J, W = glb.get(at["JOINTS_0"]).astype(int), glb.get(at["WEIGHTS_0"]).astype(float)
	kind = glb.js["accessors"][at["WEIGHTS_0"]]["componentType"]
	W = W / {5126: 1, 5123: 65535, 5121: 255}[kind]
	full = np.zeros((len(J), bones))
	for k in range(4):
		np.add.at(full, (np.arange(len(J)), J[:, k]), W[:, k])
	data = {k: glb.get(i).astype(float) for k, i in at.items() if k not in ("JOINTS_0", "WEIGHTS_0")}
	assert set(data) <= {"POSITION", "NORMAL", "TEXCOORD_0", "TANGENT"}, set(data)
	data["bones"] = full
	skin = Skin(data, glb.get(prim["indices"]).reshape(-1, 3).astype(int))
	before = len(skin.tris)
	uv_tris = (data["TEXCOORD_0"].copy(), skin.tris.copy())
	if S.get("fork"):
		old = full[:, names.index("Tongue")] > 0.5
		at_old = data["POSITION"][old]
		tongue_uv = data["TEXCOORD_0"][old][np.lexsort((-at_old[:, 1], abs(at_old[:, 2] + 3.0)))[0]]
		tongue_was = data["TEXCOORD_0"][skin.tris[old[skin.tris].all(1)]]
		skin.tris = skin.tris[~old[skin.tris].any(1)]

	line = np.array(S["line"])
	f0, h0 = line[0]
	jaw, head = names.index("Jaw"), names.index("Head")
	bind = glb.get(glb.js["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
	hinge = np.linalg.inv(bind[jaw])[:3, 3]
	hinge_f = -hinge[2]
	rise = lambda f: np.interp(f, line[:, 0], line[:, 1])  # noqa: E731
	fwd = lambda: -skin.data["POSITION"][:, 2]  # noqa: E731
	over = lambda: skin.data["POSITION"][:, 1] - rise(fwd())  # noqa: E731

	# The skin round the mouth, in triangles small enough to bend at the corner and follow the line.
	front = fwd().max()
	size = front - f0 if front - f0 > 0.12 else 0.15
	mine = piece_at_front(skin, skin.weld, skin.data["bones"][:, [jaw, head]].sum(1) > 0.5)
	skin.data["mine"] = mine[:, None].astype(float)
	tall = S["up"] + S["down"]
	for _ in range(3):
		P, f, g = skin.data["POSITION"], fwd(), over()
		def long(a, b):
			near = (np.minimum(abs(g[a]), abs(g[b])) < tall * 1.2) | (g[a] * g[b] < 0)
			ok = near & (np.maximum(f[a], f[b]) > f0 - size * 0.25) & (skin.data["mine"][a, 0] > 0.9)
			return np.where(ok & (np.linalg.norm(P[a] - P[b], axis=1) > size * S.get("fine", 0.22)), 0.5, np.nan)
		skin.split(long)
	eps = size * 0.012

	def level(field, ok):
		v = np.where(abs(field) < eps, 0, field)
		def where(a, b):
			t = np.full(len(a), np.nan)
			cut = (v[a] * v[b] < 0) & ok(a, b) & (skin.data["mine"][a, 0] > 0.9)
			t[cut] = v[a][cut] / (v[a][cut] - v[b][cut])
			return t
		skin.split(where)

	# A seam down at the corners first, so that the cut can end there.
	g = over()
	z = skin.data["POSITION"]
	ok = (abs(g) < tall * 1.6)
	snap = (abs(fwd() - f0) < eps) & (skin.data["mine"][:, 0] > 0.9) & ok
	z[snap, 2] = -f0
	level(fwd() - f0, lambda a, b: ok[a] | ok[b] | (g[a] * g[b] < 0))
	f, g = fwd(), over()
	snap = (abs(g) < eps) & (f > f0 - 1e-6) & (skin.data["mine"][:, 0] > 0.9)
	skin.data["POSITION"][snap, 1] = rise(f[snap])
	level(over(), lambda a, b: (f[a] > f0 - 1e-6) & (f[b] > f0 - 1e-6))
	f, g = fwd(), over()
	# Bent line, straight edges: the new points go onto the line itself.
	on = (abs(g) < eps * 2) & (f > f0 - 1e-6) & (skin.data["mine"][:, 0] > 0.9)
	skin.data["POSITION"][on, 1] = rise(f[on])
	g = over()

	# The lips as one chain of points from one corner round the front to the other.
	weld = skin.weld
	tris = skin.tris
	mid = g[tris].mean(1)
	lips = {}
	some = {}
	for t in tris[(on[tris].sum(1) == 2) & (mid > 0)]:
		a, b = [v for v in t if on[v]]
		lips.setdefault(weld[a], set()).add(weld[b])
		lips.setdefault(weld[b], set()).add(weld[a])
		some[weld[a]], some[weld[b]] = a, b
	ends = [k for k, v in lips.items() if len(v) == 1]
	assert len(ends) == 2 and all(len(v) < 3 for v in lips.values()), f"{path}: the lips don't make one line, ends {[(skin.data['POSITION'][some[k]].round(3).tolist(), len(v)) for k, v in lips.items() if len(v) != 2]}"
	chain, last = [ends[0]], None
	while True:
		nxt = [k for k in lips[chain[-1]] if k != last]
		if not nxt:
			break
		last = chain[-1]
		chain.append(nxt[0])
	assert len(chain) == len(lips), f"{path}: the lips come in pieces"
	corner = {chain[0], chain[-1]}
	lip = np.array([some[k] for k in chain])
	lipP = skin.data["POSITION"][lip]
	lipP = np.stack([lipP[:, 0], -lipP[:, 2], lipP[:, 1]], 1)
	assert abs(lipP[[0, -1], 1] - f0).max() < 1e-4, f"{path}: the lips end at {lipP[[0, -1]]}"

	# What belongs to the jaw.
	start = f0 - S.get("reach", 0.8 * max(f0 - hinge_f, 0.02))
	run = lambda f: step(start, f0 + S["ramp"], f)  # noqa: E731
	def jaw_of(f, g):
		deep = step(0, tall * 1.2, -g)
		return run(f) * np.maximum(deep, step(0, S["ramp"], f - f0))
	# Only the skin of the head: not what is loose (eyes, tufts) above the line
	B = skin.data["bones"]
	both = B[:, head] + B[:, jaw]
	w = np.where(g < -1e-6, jaw_of(f, g), 0)
	edge = on & (f > f0 + 1e-6)
	low = (mid < 0)[:, None] & edge[tris]
	twins = np.unique(tris[low])
	twin = {v: len(f) + i for i, v in enumerate(twins)}
	tris = tris.copy()
	tris[low] = [twin[v] for v in tris[low]]
	for k in skin.data:
		skin.data[k] = np.concatenate([skin.data[k], skin.data[k][twins]])
	w = np.concatenate([w, step(0, S["ramp"], f[twins] - f0) * run(f[twins])])
	B = skin.data["bones"]
	both = np.concatenate([both, both[twins]])
	B[:, jaw] = 0
	B[:, head] = 0
	B[:, jaw] = both * w
	B[:, head] = both * (1 - w)

	# -- the inside --
	P0 = skin.data["POSITION"]
	F0 = np.stack([P0[:, 0], -P0[:, 2], P0[:, 1]], 1)
	tree = BVHTree.FromPolygons([Vector(p) for p in F0], tris[skin.data["mine"][tris[:, 0], 0] > 0.9].tolist())
	half = abs(lipP[[0, -1], 0]).mean()
	turn = np.linspace(0, np.pi, 9)[1:-1]
	side = np.sign(lipP[-1, 0])
	arc = np.stack([side * half * np.cos(turn), f0 - S["back"] * np.sin(turn), np.full(len(turn), h0)], 1)
	loop = np.concatenate([lipP, arc])
	n = len(lipP)
	tip, back = lipP[:, 1].max(), f0 - S["back"]
	middle = back + (tip - back) * 0.5
	def normal(f):
		d = (rise(f + 0.004) - rise(f - 0.004)) / 0.008
		v = np.stack([np.zeros_like(d), -d, np.ones_like(d)], -1)
		return v / np.linalg.norm(v, axis=-1)[..., None]
	def room(p, d, most):
		"""How deep the hollow may be at each point: never near the skin outside."""
		r = []
		for a, b in zip(p, d):
			hit = tree.ray_cast(Vector(a + b * 1e-4), Vector(b))
			r.append(min(most, 0.5 * hit[3]) if hit[0] is not None else 0.0)
		return np.array(r)
	gum = S.get("gum", 0.86)  # how far in the teeth stand, as a part of the way to the middle
	RINGS = [(1.0, 0.0), (0.94, 0.1), (gum - 0.02, 0.7), (gum - 0.2, 1.0), (0.36, 1.0), (0.12, 1.0)]
	def ring(s):
		p = np.stack([loop[:, 0] * s, middle + (loop[:, 1] - middle) * s, np.zeros(len(loop))], 1)
		p[:, 2] = rise(p[:, 1])
		return p
	def surface(p, sign, deep):
		"""A point between the lips moved onto the palate (1) or the floor (-1)."""
		d = normal(p[:, 1]) * sign
		return p + d * (room(p, d, S["up"] if sign > 0 else S["down"]) * deep)[:, None]
	x0, y0, patch = square or free_square(*uv_tris)
	def shade(kind, f):
		dark = 1 - step(back, f0 + (tip - f0) * 0.75, f)
		return np.stack([np.full(len(f), (x0 + patch * (kind + 0.5) / 3) / 512), (y0 + patch * (0.15 + 0.7 * dark)) / 512], 1)
	# Half the width of the hollow at each distance forward.
	def width(f):
		f = np.atleast_1d(f)
		r = []
		for v in f:
			xs = []
			for a, b in zip(loop, np.roll(loop, -1, 0)):
				if (a[1] - v) * (b[1] - v) <= 0 and a[1] != b[1]:
					xs.append(abs(a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1])))
			r.append(min(xs) if xs else 0)
		return np.array(r)
	def free(p):
		"""How much of the floor goes with the jaw: next to the cheeks as much as they do, in the middle from further back."""
		p = np.asarray(p, float).reshape(-1, 3)
		f = p[:, 1]
		beside = step(0.4, 0.85, abs(p[:, 0]) / np.maximum(width(f), 1e-4))
		return step(0, S["ramp"], f - f0) * run(f) * beside + step(back, f0 + S["ramp"], f) * (1 - beside)
	def hidden(v):
		"""How far inside the skin a point is."""
		co, nor, _, _ = tree.find_nearest(Vector(v))
		return (co - Vector(v)).dot(nor)
	def tuck(p, most=14):
		"""Moves what would show through the skin further in."""
		p = p.copy()
		for v in p:
			for _ in range(most):
				if hidden(v) > size * 0.006:
					break
				v[0] *= 0.93
				v[1] = middle + (v[1] - middle) * 0.95
				v[2] += (rise(v[1]) - v[2]) * 0.1
		return p
	new = Inside()
	lip_uv = np.concatenate([skin.data["TEXCOORD_0"][lip], shade(FLESH, arc[:, 1])])
	m = len(loop)
	for sign in (1, -1):
		rows = [tuck(surface(ring(s), sign, d), 14 if d > 0.5 else 2) for s, d in RINGS]
		rows[0] = loop.copy()
		share = lambda p: free(p) if sign < 0 else np.zeros(len(p))  # noqa: E731
		first = step(0, S["ramp"], loop[:, 1] - f0) * run(loop[:, 1]) if sign < 0 else np.zeros(m)
		face = lambda c: -sign * normal(c[:, 1])  # noqa: E731
		# The lip keeps the colour of the skin next to it. Neighbours can lie far apart in the texture, so each piece has one colour.
		i = np.arange(m)
		j = (i + 1) % m
		inner = (first + share(rows[1])) / 2
		band = np.stack([rows[0][i], rows[0][j], rows[1][j], rows[1][i]], 1).reshape(-1, 3)
		sway = np.stack([first[i], first[j], inner[j], inner[i]], 1).ravel()
		four = np.arange(4 * m).reshape(m, 4)
		new.add(band, np.concatenate([four[:, [0, 1, 2]], four[:, [0, 2, 3]]]), np.repeat(lip_uv, 4, 0), sway, face)
		deep = np.concatenate(rows[1:] + [rows[-1].mean(0)[None]])
		k = len(RINGS) - 1
		T = ruled(np.arange(k * m).reshape(k, m), True) + [((k - 1) * m + i, (k - 1) * m + (i + 1) % m, k * m) for i in range(m)]
		wd = share(deep)
		if sign < 0:
			wd[:m] = (first + wd[:m]) / 2
		new.add(deep, T, shade(FLESH, deep[:, 1]), wd, face)

	if S.get("tongue"):
		wide, far = S["tongue"]
		t = np.linspace(0, 1, 11)
		tf = back + (middle - back) * 0.3 + (tip - back) * 0.9 * far * t - (middle - back) * 0.3 * t
		room_w = width(tf)
		tw = np.minimum(room_w, np.interp(tf, tf, room_w)) * wide * np.sqrt(np.clip(1 - np.clip((t - 0.72) / 0.28, 0, 1) ** 2, 0.02, 1))
		u = np.linspace(-1, 1, 7)
		grid = []
		for f, hw, end in zip(tf, tw, np.sqrt(np.clip(1 - np.clip((t - 0.72) / 0.28, 0, 1) ** 2, 0, 1))):
			base = np.stack([u * hw, np.full(7, f), np.full(7, rise(f))], 1)
			ground = surface(base, -1, 1.0)
			depth = np.linalg.norm(ground - base, axis=1)
			lift = depth.max() * (0.15 + 0.75 * (1 - abs(u) ** 2.5)) * (1 - 0.25 * np.exp(-(u / 0.25) ** 2))
			lift *= end  # the tip comes down to the floor
			grid.append(ground + normal(base[:, 1]) * np.where(abs(u) == 1, -0.1 * depth, lift)[:, None])
		grid = np.array(grid).reshape(-1, 3)
		grid = tuck(grid)
		new.add(grid, ruled(np.arange(77).reshape(11, 7)), shade(TONGUE, grid[:, 1]), free(grid), lambda c: normal(c[:, 1]))

	flick = []
	if S.get("fork"):
		def strip(points, thick):
			"""A tapering tongue: points are (x, forward, half its width)."""
			a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
			rows = []
			for (x, f, w), h in zip(points, thick):
				rows.append(np.stack([x + np.cos(a) * w, np.full(8, f), rise(f) - 0.012 + np.sin(a) * h], 1))
			V = np.concatenate(rows)
			k = len(rows)
			T = ruled(np.arange(8 * k).reshape(k, 8), True) + [(0, i, i + 1) for i in range(1, 7)] + [(8 * k - 8, 8 * k - 8 + i, 8 * k - 7 + i) for i in range(1, 7)]
			heart = np.array([(x, f, rise(f) - 0.012) for x, f, _ in points])
			ends = heart[0, 1], heart[-1, 1]
			def out(c):
				o = c - np.stack([np.interp(c[:, 1], heart[:, 1], heart[:, k]) for k in range(3)], 1)
				o[:, 1] = np.where(abs(c[:, 1] - ends[0]) < 1e-6, -1, np.where(abs(c[:, 1] - ends[1]) < 1e-6, 1, 0))
				return o
			# Its root lies on the floor and goes with the jaw, its tips are free, so they still shoot out.
			for v in V:  # an outside point has free sight in some direction
				for d in ((1, 0.03, 0.02), (-1, 0.03, 0.02), (0.02, 1, 0.03), (0.02, 0.03, 1), (0.02, 0.03, -1)):
					assert tree.ray_cast(Vector(v), Vector(d))[0] is not None, f"the tongue shows with the mouth shut at {v}"
			flick.append((new.n, len(V)))
			new.add(V, T, tongue_uv, np.interp(V[:, 1], [2.6, 2.95, 3.44], [0.9, 0.4, 0.0]), out)
		# Long, thin and split over more than half its length. Short while it is in the mouth: the clips draw it out to twice that.
		stem = np.linspace(2.6, 3.0, 7)
		strip([(0, f, w) for f, w in zip(stem, np.interp(stem, [2.6, 2.7, 2.95, 3.0], [0.05, 0.075, 0.072, 0.055]))], np.interp(stem, [2.6, 2.7, 2.95, 3.0], [0.018, 0.028, 0.028, 0.02]))
		tine = np.linspace(2.94, 3.44, 11)
		for x in (-1, 1):
			strip([(x * np.interp(f, [2.94, 3.05, 3.44], [0.033, 0.045, 0.105]), f, w) for f, w in zip(tine, np.interp(tine, [2.94, 3.2, 3.38, 3.44], [0.036, 0.036, 0.025, 0.006]))], np.interp(tine, [2.94, 3.2, 3.38, 3.44], [0.024, 0.023, 0.016, 0.005]))

	# Teeth stand on the gums, just inside the lips, and end short of the other side of the hollow.
	walk = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lipP, axis=0), axis=1))])
	lost = []
	def tooth(where_to, sign, thick, long, point, lean=0.0):
		"""where_to: -1 to 1 round the lips, 0 in front. long: part of the room there is."""
		a = (where_to + 1) / 2 * walk[-1]
		p = np.array([np.interp(a, walk, lipP[:, k]) for k in range(3)])
		q = np.array([np.interp(a + 1e-3 * walk[-1], walk, lipP[:, k]) for k in range(3)]) - np.array([np.interp(a - 1e-3 * walk[-1], walk, lipP[:, k]) for k in range(3)])
		along = np.array([q[0], q[1], 0]) / (np.linalg.norm(q[:2]) + 1e-9)
		c = np.array([p[0] * gum, middle + (p[1] - middle) * gum, 0])
		c[2] = rise(c[1])
		top, floor = surface(c[None], 1, 0.75)[0], surface(c[None], -1, 0.75)[0]
		gap = np.linalg.norm(top - floor)
		base = top if sign > 0 else floor
		d = -sign * normal(np.array([c[1]]))[0]
		if gap < 1e-3:
			return
		into = np.array([-along[1], along[0], 0])
		for _ in range(9):  # smaller until it is out of sight with the mouth shut
			V = []
			for k, r in ((-0.15, 1.0), (0.55, 0.92), (1.0, 1 - point)):
				o = base + d * gap * long * k - np.array([0, lean * gap * k * k, 0])
				for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
					V.append(o + along * sx * thick * r / 2 + into * sy * thick * 0.7 * r / 2)
			V = np.array(V)
			if min(hidden(v) for v in V) > size * 0.008:
				break
			long *= 0.85
			thick *= 0.93
		else:
			lost.append(where_to)
			return
		T = ruled(np.arange(12).reshape(3, 4), True) + [(8, 9, 10), (8, 10, 11)]
		heart = V.mean(0)
		# flat sides: every face its own corners
		T = np.array(T)
		VV = V[T.ravel()]
		new.add(VV, np.arange(len(VV)).reshape(-1, 3), shade(TOOTH, np.full(len(VV), c[1])), free(c)[0] if sign < 0 else 0.0, lambda m: m - heart)
	L = walk[-1]
	style = S.get("teeth")
	if style == "grazer":  # eight lower front teeth, none above; grinders further back on both
		for k in np.linspace(-0.2, 0.2, 8):
			tooth(k, -1, 0.4 * L / 2 / 7 * 0.95, 0.75, 0.1)
		for s in (-1, 1):
			for k in np.linspace(0.46, 0.66, 3):
				for up in (1, -1):
					tooth(s * k, up, 0.2 * L / 2 / 2 * 0.9, 0.42, 0.15)
	elif style == "pegs":
		for s in (-1, 1):
			for k in np.linspace(0.3, 0.72, 4):
				for up in (1, -1):
					tooth(s * k, up, 0.045 * L, 0.36, 0.3)
	elif style == "small":
		for up in (1, -1):
			for k in np.linspace(-0.75, 0.75, 18):
				tooth(k, up, 0.033 * L, 0.42, 0.6)
			for s in (-1, 1):
				tooth(s * (0.24 if up > 0 else 0.2), up, 0.045 * L, 0.85, 0.85)
	elif style == "ape":
		for up in (1, -1):
			for k in np.linspace(-0.78, 0.78, 16):
				if abs(abs(k) - 0.26) > 0.04:
					tooth(k, up, 1.56 * L / 2 / 15 * 0.96, 0.45, 0.12)
			for s in (-1, 1):
				tooth(s * (0.26 if up > 0 else 0.25), up, 0.06 * L, 0.88, 0.7)
	elif style == "lizard":
		for up in (1, -1):
			for k in np.linspace(-0.85, 0.85, 30 if up > 0 else 28):
				tooth(k, up, 0.02 * L, 0.7, 0.9, 0.35)

	# -- back into the file --
	P = np.concatenate(new.P)
	N = np.concatenate(new.N)
	w = np.concatenate(new.W)
	swap = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)  # noqa: E731
	k = len(skin.data["POSITION"])
	extra = np.zeros((len(P), bones))
	extra[:, jaw], extra[:, head] = w, 1 - w
	for a, n_in in flick:
		extra[a:a + n_in, names.index("Tongue")] = extra[a:a + n_in, head]
		extra[a:a + n_in, head] = 0
	fresh = {"POSITION": swap(P), "NORMAL": swap(N), "TEXCOORD_0": np.concatenate(new.UV), "bones": extra}
	if "TANGENT" in skin.data:
		side_on = np.cross(fresh["NORMAL"], (0.3, 0.9, 0.1))
		fresh["TANGENT"] = np.concatenate([side_on / (np.linalg.norm(side_on, axis=1)[:, None] + 1e-9), np.ones((len(P), 1))], 1)
		skin.data["TANGENT"][:, 3] = np.sign(skin.data["TANGENT"][:, 3])
	tris = np.concatenate([tris, np.concatenate(new.T) + k])
	every = {a: np.concatenate([skin.data[a], fresh[a]]) for a in fresh}
	used, tris = np.unique(tris, return_inverse=True)
	tris = tris.reshape(-1, 3)
	every = {a: v[used] for a, v in every.items()}
	best = np.argsort(-every["bones"], 1)[:, :4]
	W = np.take_along_axis(every["bones"], best, 1)
	W /= W.sum(1)[:, None]
	best[W == 0] = 0
	scale = {5126: 1, 5123: 65535, 5121: 255}[kind]
	if scale > 1:
		W = np.round(W * scale)
		W[:, 0] += scale - W.sum(1)
	assert len(every["POSITION"]) < 65536
	for a, i in at.items():
		glb.put(i, {"JOINTS_0": best, "WEIGHTS_0": W}.get(a, every.get(a)))
	glb.put(prim["indices"], tris.reshape(-1, 1))
	paint_all(glb, prim["material"], (x0, y0, patch), tongue_was if S.get("fork") and "Diamond" not in path else None)
	mesh.setdefault("extras", {})[MARK] = [x0, y0, patch]
	glb.save(out)
	print(f"{os.path.basename(out)}: {before} to {len(tris)} triangles, colours at {x0}, {y0} ({patch} wide), lips of {n} points, {len(lost)} teeth left out, the inside stays {min(hidden(p) for i, q in enumerate(new.P) if i not in (0, 2) for p in q[len(loop):]):.4f} under the skin", flush=True)
	return x0, y0, patch


def gold():
	"""Paints the same squares in the gold skins, which lie over the ordinary bodies."""
	for path in sorted(glob.glob(os.path.join(ROOT, "assets", "Finishes", "FarmPack_GoldAnimals*.glb"))):
		glb, done = Glb(path), []
		for i, m in enumerate(glb.js["materials"]):
			s = m["name"].split("_")[0]
			if s in SPECIES and not m.get("extras", {}).get(MARK):
				body = glob.glob(os.path.join(ROOT, "assets", "Animals", f"{s}_*.glb"))[0]
				square = Glb(body).js["meshes"][0]["extras"][MARK]
				paint_all(glb, i, square)
				m.setdefault("extras", {})[MARK] = square
				done.append(s)
		if done:
			glb.save(path)
			print(os.path.basename(path), *done)


def main(args):
	if args == ["gold"]:
		return gold()
	out = os.path.join(ROOT, "assets", "Animals")
	if args[:1] == ["--out"]:
		out, args = args[1], args[2:]
	for s in args:
		square = None
		for path in sorted(glob.glob(os.path.join(ROOT, "assets", "Animals", f"{s}_*.glb")), key=lambda p: "Diamond" in p):
			square = add_mouth(path, os.path.join(out, os.path.basename(path)), SPECIES[s], square)


if __name__ == "__main__":
	main(sys.argv[1:])
