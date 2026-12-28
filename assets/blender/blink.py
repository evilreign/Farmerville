"""Makes every animal's Blink clip from the eyelids it already has.

    python assets/blender/blink.py                 # every species
    python assets/blender/blink.py Cow Horse       # some
    python assets/blender/blink.py --sheet=/tmp/x Cow   # pictures too: open, squint, shut (4 views, other eye)
    python assets/blender/clips_to_data.py         # then: the clips as data the game builds itself

The model isn't touched. A blink moves the four lid bones only (LidL, LidR, LidLowL, LidLowR), like
Squint, so it plays over any other clip. The way down is the Squint clip's own, so the lids slide out of the
skin as they do there. Squint stops with the eye part open, at a slant; how much further each lid has to turn,
and how level, until no eye shows is searched for here by drawing the eye from four sides. Run it again for a
species when its head, eyes, lids or Squint change.

Writes assets/Animals/Clips/<Species>_Blink.glb: 24 fps, 8 frames (a third of a second), plays once.
Needs numpy, numba and pillow. No Blender.
"""

from __future__ import annotations

import glob
import io
import json
import os
import struct
import sys
from multiprocessing import Pool

import numba
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clips_to_data as data  # noqa: E402

ANIMALS = os.path.join(data.REPO, "assets", "Animals")
LIDS = ("LidL", "LidR", "LidLowL", "LidLowR")
FPS = 24
# How shut the eye is at each frame: 1 = as far as the held squint, 2 = shut. Down fast, up slower.
BLINK = (0.0, 1.0, 2.0, 2.0, 1.6, 1.0, 0.5, 0.15, 0.0)
SQUINT_CLOSED = 30  # the frame where Squint's lids stop
RES = 64  # pixels across the eye while searching
VIEWS = ((0, 0), (35, 0), (-35, 0), (0, 25))  # turn, tilt from straight on, degrees

DTYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


# --- quaternions (x, y, z, w) ----------------------------------------------
def q_mul(a, b):
	return np.array(data.qmul(tuple(a), tuple(b)))


def q_inv(q):
	return np.asarray(q) * np.array([-1, -1, -1, 1])


def q_to_turn(q):
	"""The turn as axis * angle."""
	q = q if q[3] >= 0 else -q
	n = np.linalg.norm(q[:3])
	return np.zeros(3) if n < 1e-9 else q[:3] / n * 2 * np.arctan2(n, q[3])


def turn_to_q(v):
	a = np.linalg.norm(v)
	return np.array([0, 0, 0, 1.0]) if a < 1e-12 else np.r_[v / a * np.sin(a / 2), np.cos(a / 2)]


def matrix(t, q):
	x, y, z, w = np.asarray(q, float) / np.linalg.norm(q)
	m = np.eye(4)
	m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
		[2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
		[2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
	m[:3, 3] = t
	return m


# --- the model ---------------------------------------------------------------
def accessor(js, binary, i):
	a = js["accessors"][i]
	bv = js["bufferViews"][a["bufferView"]]
	n, dt = WIDTH[a["type"]], np.dtype(DTYPES[a["componentType"]])
	start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
	out = np.ndarray((a["count"], n), dt, binary, start, (bv.get("byteStride", dt.itemsize * n), dt.itemsize)).copy()
	return out / np.iinfo(dt).max if a.get("normalized") else out


class Animal:
	def __init__(self, path):
		js, binary = data.read(path)
		nodes = js["nodes"]
		self.names = [n.get("name", "") for n in nodes]
		self.parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
		self.rest = [(np.array(n.get("translation", (0, 0, 0)), float), np.array(n.get("rotation", (0, 0, 0, 1)), float)) for n in nodes]
		skin = js["skins"][0]
		self.joints = skin["joints"]
		self.binds = accessor(js, binary, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
		points, uvs, joints, weights, faces, face_tex, self.textures, base = [], [], [], [], [], [], [], 0
		for n in nodes:
			for prim in js["meshes"][n["mesh"]]["primitives"] if "mesh" in n else ():
				at = prim["attributes"]
				points.append(accessor(js, binary, at["POSITION"]))
				uvs.append(accessor(js, binary, at["TEXCOORD_0"]))
				joints.append(accessor(js, binary, at["JOINTS_0"]))
				weights.append(accessor(js, binary, at["WEIGHTS_0"]))
				faces.append(accessor(js, binary, prim["indices"]).reshape(-1, 3).astype(np.int64) + base)
				face_tex.append(np.full(len(faces[-1]), len(self.textures)))
				base += len(points[-1])
				self.textures.append(self.texture(js, binary, prim))
		self.points, self.uvs, self.vj, self.vw, self.faces, self.face_tex = map(np.concatenate, (points, uvs, joints, weights, faces, face_tex))
		self.points = self.points.astype(float)
		self.vw = self.vw / self.vw.sum(1, keepdims=True)
		self.owner = np.array(self.joints)[self.vj[np.arange(len(self.vj)), self.vw.argmax(1)]]

	@staticmethod
	def texture(js, binary, prim):
		m = js["materials"][prim["material"]].get("pbrMetallicRoughness", {}) if "material" in prim else {}
		if "baseColorTexture" not in m:
			return np.full((2, 2, 3), 200, np.uint8)
		bv = js["bufferViews"][js["images"][js["textures"][m["baseColorTexture"]["index"]]["source"]]["bufferView"]]
		o = bv.get("byteOffset", 0)
		return np.array(Image.open(io.BytesIO(binary[o : o + bv["byteLength"]])).convert("RGB"))

	def bone(self, name):
		return self.names.index(name)

	def world(self, i, pose=None):
		m = np.eye(4)
		while i is not None:
			m = matrix(*(pose or {}).get(self.names[i], self.rest[i])) @ m
			i = self.parent.get(i)
		return m

	def posed(self, pose=None):
		"""Where every vertex is. pose: {bone: (translation, rotation)}, local."""
		bones = np.array([self.world(j, pose) for j in self.joints]) @ self.binds
		h = np.c_[self.points, np.ones(len(self.points))]
		return sum(self.vw[:, k : k + 1] * np.einsum("nij,nj->ni", bones[self.vj[:, k]], h)[:, :3] for k in range(4))

	def pieces(self):
		"""A number per face: faces that hang together have the same one."""
		_, same = np.unique(np.round(self.points, 4), axis=0, return_inverse=True)
		same = same.ravel()
		up = np.arange(same.max() + 1)

		def find(x):
			while up[x] != x:
				up[x] = up[up[x]]
				x = up[x]
			return x

		for a, b, c in same[self.faces]:
			a = find(a)
			up[find(b)] = a
			up[find(c)] = a
		return np.array([find(x) for x in same[self.faces[:, 0]]])


@numba.njit(cache=True)
def draw(p, faces, res):
	"""Which face each pixel shows, and where on it. p: x, y in pixels, depth."""
	depth = np.full((res, res), 1e9)
	shows = np.full((res, res), -1)
	at = np.zeros((res, res, 2))
	for f in range(len(faces)):
		a, b, c = p[faces[f, 0]], p[faces[f, 1]], p[faces[f, 2]]
		d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
		if abs(d) < 1e-12:
			continue
		for y in range(max(0, int(np.ceil(min(a[1], b[1], c[1])))), min(res - 1, int(max(a[1], b[1], c[1]))) + 1):
			for x in range(max(0, int(np.ceil(min(a[0], b[0], c[0])))), min(res - 1, int(max(a[0], b[0], c[0]))) + 1):
				u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d
				v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
				if u < 0 or v < 0 or u + v > 1:
					continue
				z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
				if z < depth[y, x]:
					depth[y, x] = z
					shows[y, x] = f
					at[y, x, 0] = u
					at[y, x, 1] = v
	return shows, at


def axes(view):
	right = np.cross((0, 1, 0), view)
	right /= np.linalg.norm(right)
	return right, np.cross(view, right)


def look(points, faces, centre, view, half, res):
	right, up = axes(view)
	q, k = points - centre, res / 2 / half
	return draw(np.stack([q @ right * k + res / 2, -(q @ up) * k + res / 2, -(q @ view)], 1), faces, res)


def picture(a, points, centre, view, half, res):
	shows, at = look(points, a.faces, centre, view, half, res)
	img = np.full((res, res, 3), (150, 190, 220), np.uint8)
	m = shows >= 0
	f = shows[m]
	t = a.faces[f]
	uv = (a.uvs[t] * np.c_[1 - at[m].sum(1), at[m]][:, :, None]).sum(1) % 1
	col = np.zeros((len(f), 3))
	for i, tex in enumerate(a.textures):
		q = a.face_tex[f] == i
		h, w = tex.shape[:2]
		col[q] = tex[(uv[q, 1] * h).astype(int) % h, (uv[q, 0] * w).astype(int) % w]
	n = np.cross(points[t[:, 1]] - points[t[:, 0]], points[t[:, 2]] - points[t[:, 0]])
	n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
	light = view * 0.6 + np.array([0, 0.8, 0])
	img[m] = np.clip(col * (0.55 + 0.45 * np.abs(n @ (light / np.linalg.norm(light))))[:, None], 0, 255)
	return img


def mirrored(x):
	"""The same answer for the eye on the other side: the slants go the other way."""
	return [-v if k in (1, 4) else v for k, v in enumerate(x)]


# --- one eye -------------------------------------------------------------------
class Eye:
	"""The search for one eye. An answer is, for the upper and then the lower lid: how far it turns (1 = as far as
	in the squint), its slant (radians, 0 = level) and how far it moves up (shares of the eye's size; only for
	eyes painted on the head, whose lids are too short to meet by turning)."""

	def __init__(self, a, squint, side, pieces, variants):
		self.a, self.lids = a, ("Lid" + side, "LidLow" + side)
		bones = [a.bone(n) for n in self.lids]
		self.bones = bones
		self.squint = {n: tuple(x[SQUINT_CLOSED] for x in squint[n]) for n in self.lids}
		self.mine = np.isin(a.owner, bones)
		self.verts = [np.flatnonzero(a.owner == b) for b in bones]
		self.bind = [a.binds[a.joints.index(b)] for b in bones]
		self.head = a.world(a.parent[bones[0]])
		self.open = a.posed()
		shut = a.posed(self.squint)[self.mine]
		self.centre = shut.mean(0)
		self.half = np.abs(shut - self.centre).max() * 1.35
		centres = self.open[a.faces].mean(1)
		keep = (np.linalg.norm(centres - self.centre, axis=1) < self.half * 3) | self.mine[a.faces[:, 0]]
		self.faces = a.faces[keep]
		self.lid_face = self.mine[self.faces[:, 0]]

		ball = self.eyeball(pieces)
		self.ball = None if ball is None else ball[keep]
		side_way = np.array([np.sign(self.centre[0]), 0, 0])
		if ball is not None:
			# Straight on is the middle of the directions the open eye is best seen from.
			front = np.array([0, 0, np.sign(a.world(a.bone("Head"))[2, 3] - a.world(a.bone("Hips"))[2, 3])])
			seen = []
			for yaw in np.radians(range(-20, 111, 10)):
				for pitch in np.radians(range(-30, 41, 10)):
					d = (side_way * np.cos(yaw) + front * np.sin(yaw)) * np.cos(pitch) + np.array([0, np.sin(pitch), 0])
					seen.append((self.showing(self.open, d, self.ball).sum(), d))
			top = max(s[0] for s in seen)
			view = sum(d * (n / top) ** 6 for n, d in seen if n > 0.6 * top)
		else:
			f = a.faces[self.mine[a.faces[:, 0]]]
			v = a.posed(self.squint)
			n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
			view = (n * np.sign(n @ side_way)[:, None]).sum(0)
		self.view = view / np.linalg.norm(view)
		right, up = axes(self.view)
		self.views = []
		for yaw, pitch in np.radians(VIEWS):
			self.views.append((self.view * np.cos(yaw) + right * np.sin(yaw)) * np.cos(pitch) + up * np.sin(pitch))
		self.painted = None if ball is not None else [self.paint(v, variants) for v in self.views]

		self.axis = self.head[:3, :3].T @ self.view  # the lids' slant turns about this, in the head's space
		self.up = self.head[:3, :3].T @ up
		self.swing = []
		for n, b in zip(self.lids, bones):
			turn = q_to_turn(q_mul(self.squint[n][1], q_inv(a.rest[b][1])))
			self.swing.append(turn - (turn @ self.axis) * self.axis)
		self.size = max(self.uncovered({n: a.rest[b] for n, b in zip(self.lids, bones)})[0], 1)

	def eyeball(self, pieces):
		"""The faces of the eye, if it is a ball of its own. None: it is painted on the head."""
		found = []
		for i in np.unique(pieces):
			f = self.a.faces[pieces == i]
			if 80 <= len(f) <= 230 and not self.mine[f[0, 0]]:
				p = self.open[f].reshape(-1, 3)
				middle = (p.max(0) + p.min(0)) / 2
				if np.linalg.norm(middle - self.centre) < self.half * 0.7 and np.ptp(p, axis=0).max() < self.half * 3:
					found.append(i)
		return np.isin(pieces, found) if found else None

	def showing(self, points, view, which):
		m, _ = look(points, self.faces, self.centre, view, self.half, RES)
		out = m >= 0
		out[out] = which[m[out]]
		return out

	def paint(self, view, variants):
		"""The pixels of a painted eye, from the colour of animal on which it stands out most."""
		lids = self.showing(self.a.posed(self.squint), view, self.lid_face)
		yy, xx = np.nonzero(lids)
		r = np.hypot((np.arange(RES)[:, None] - (yy.max() + yy.min()) / 2) / (np.ptp(yy) / 2),
			(np.arange(RES)[None] - (xx.max() + xx.min()) / 2) / (np.ptp(xx) / 2))
		body = self.showing(self.open, view, ~self.lid_face)
		best = None
		for v in variants:
			img = picture(v, self.open, self.centre, view, self.half, RES).astype(float)
			skin = np.median(img[(r > 1.05) & (r < 1.35) & body], 0)
			contrast = np.linalg.norm(np.median(img[(r < 0.4) & body], 0) - skin)
			if best is None or contrast > best[0]:
				best = contrast, (np.linalg.norm(img - skin, axis=2) > contrast * 0.5) & (r < 1.1) & body
		return best[1]

	def shut(self, x):
		pose = {}
		for k, (n, b) in enumerate(zip(self.lids, self.bones)):
			far, slant, lift = x[3 * k : 3 * k + 3]
			pose[n] = (self.squint[n][0] + self.up * lift * self.half,
				q_mul(turn_to_q(self.swing[k] * far + self.axis * slant), self.a.rest[b][1]))
		return pose

	def uncovered(self, pose):
		"""How many pixels of eye show, from each view."""
		points = self.open.copy()
		for n, vs, bind in zip(self.lids, self.verts, self.bind):
			m = self.head @ matrix(*pose[n]) @ bind
			points[vs] = self.a.points[vs] @ m[:3, :3].T + m[:3, 3]
		if self.ball is not None:
			return np.array([self.showing(points, v, self.ball).sum() for v in self.views])
		return np.array([(self.showing(points, v, ~self.lid_face) & p).sum() for v, p in zip(self.views, self.painted)])

	def cost(self, x):
		seen = self.uncovered(self.shut(x)) / self.size
		return (seen @ np.array([3, 1, 1, 1]) + 0.004 * (abs(x[0] - 1.2) + abs(x[3] - 1.2)) + 0.012 * (abs(x[1]) + abs(x[4]))
			+ 0.01 * abs(x[1] - x[4]) + 0.05 * (abs(x[2]) + abs(x[5]))
			+ (0.05 * (max(0, x[0] - 1.3) + max(0, x[3] - 1.3)) if self.ball is None else 0))

	def solve(self, other):
		"""The answer that suits this eye and, mirrored, the other one best."""
		def cost(x):
			return self.cost(x) + other.cost(mirrored(x))

		best = min((cost(x), x) for x in ((u, 0.0, 0.0, l, 0.0, 0.0) for u in np.arange(1, 2.6, 0.15) for l in np.arange(0.9, 2.4, 0.25)))
		free = (0, 1, 3, 4) if self.ball is not None else range(6)
		step = 0.1
		while step > 0.01:
			better = False
			for k in free:
				for way in (step, -step):
					x = list(best[1])
					x[k] += way
					c = cost(x)
					if c < best[0] - 1e-6:
						best, better = (c, x), True
			if not better:
				step /= 2
		return best[1]


# --- the clip -------------------------------------------------------------------
def read_squint(species, a):
	"""{lid: (translations, rotations)} of the Squint clip, a row per frame."""
	js, binary = data.read(os.path.join(ANIMALS, "Clips", species + "_Squint.glb"))
	anim = js["animations"][0]
	out = {n: [np.tile(v, (SQUINT_CLOSED + 1, 1)) for v in a.rest[a.bone(n)]] for n in LIDS}
	for ch in anim["channels"]:
		name, path = js["nodes"][ch["target"]["node"]]["name"], ch["target"]["path"]
		if name in out and path in ("translation", "rotation"):
			s = anim["samplers"][ch["sampler"]]
			times = [v[0] for v in data.accessor(js, binary, s["input"])]
			values = data.accessor(js, binary, s["output"])
			out[name][path == "rotation"] = np.array([data.sample(times, values, s.get("interpolation", "LINEAR"), f / FPS, path == "rotation")
				for f in range(SQUINT_CLOSED + 1)])
	return out


def lid_at(squint, shut, amount):
	"""(translation, rotation) of a lid: 0 open, 1 squinting, 2 shut."""
	t, q = squint
	if amount <= 1:
		# Squint eases in and out, so its halfway frame is halfway down.
		f = amount * SQUINT_CLOSED
		k = min(int(f), SQUINT_CLOSED - 1)
		a, b, u = (t[k], q[k]), (t[k + 1], q[k + 1]), f - k
	else:
		a, b, u = (t[-1], q[-1]), shut, amount - 1
	return a[0] + (b[0] - a[0]) * u, np.array(data.slerp(tuple(a[1]), tuple(b[1]), u))


def write(species, frames):
	"""The skeleton of the Squint file with the blink on it, no mesh. frames: {lid: [(translation, rotation)]}."""
	old, _ = data.read(os.path.join(ANIMALS, "Clips", species + "_Squint.glb"))
	nodes = [{k: v for k, v in n.items() if k not in ("mesh", "skin")} for n in old["nodes"]]
	js = {"asset": old["asset"], "scene": old.get("scene", 0), "scenes": old["scenes"], "nodes": nodes, "accessors": [], "bufferViews": [],
		"skins": [{k: v for k, v in old["skins"][0].items() if k != "inverseBindMatrices"}]}
	out = bytearray()

	def add(rows, kind):
		rows = np.asarray(rows, np.float32)
		js["bufferViews"].append({"buffer": 0, "byteOffset": len(out), "byteLength": rows.nbytes})
		a = {"bufferView": len(js["bufferViews"]) - 1, "componentType": 5126, "count": len(rows), "type": kind}
		if kind == "SCALAR":
			a["min"], a["max"] = [float(rows.min())], [float(rows.max())]
		js["accessors"].append(a)
		out.extend(rows.tobytes())
		return len(js["accessors"]) - 1

	times = add([[f / FPS] for f in range(len(BLINK))], "SCALAR")
	samplers, channels = [], []
	for name in LIDS:
		node = next(i for i, n in enumerate(js["nodes"]) if n.get("name") == name)
		for k, (path, kind) in enumerate((("translation", "VEC3"), ("rotation", "VEC4"))):
			samplers.append({"input": times, "output": add([v[k] for v in frames[name]], kind), "interpolation": "LINEAR"})
			channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})
	js["animations"] = [{"name": "Blink", "samplers": samplers, "channels": channels}]
	js["buffers"] = [{"byteLength": len(out)}]
	head = json.dumps(js, separators=(",", ":")).encode()
	head += b" " * (-len(head) % 4)
	body = struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(out), 0x004E4942) + out
	with open(os.path.join(ANIMALS, "Clips", species + "_Blink.glb"), "wb") as f:
		f.write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def make(job):
	species, sheet = job
	paths = [p for p in sorted(glob.glob(os.path.join(ANIMALS, species + "_*.glb"))) if not p.endswith(("_Diamond.glb", "_Gold.glb"))]
	# The clip belongs to the body most colours share (Cow_Bull, Pig_Hog and Lion_Lioness have their own).
	bodies = [Animal(p) for p in paths]
	a = next(b for b in bodies if sum(len(c.points) == len(b.points) for c in bodies) > 1)
	variants = [b for b in bodies if len(b.points) == len(a.points)]
	squint, pieces = read_squint(species, a), a.pieces()
	left, right = (Eye(a, squint, side, pieces, variants) for side in "LR")
	x = left.solve(right)
	frames, report, rows = {}, [str(np.round(x, 2).tolist())], []
	for eye, x in ((left, x), (right, mirrored(x))):
		shut = eye.shut(x)
		for n in eye.lids:
			frames[n] = [lid_at(squint[n], shut[n], k) for k in BLINK]
			for k in range(1, len(BLINK)):  # the same way round from frame to frame
				if frames[n][k][1] @ frames[n][k - 1][1] < 0:
					frames[n][k] = (frames[n][k][0], -frames[n][k][1])
		report.append(f"{eye.lids[0]} still showing " + ", ".join(f"{v:.1%}" for v in eye.uncovered(shut) / eye.size))
		if sheet:
			looks = [(None, eye.view), (eye.squint, eye.view)] + [(shut, v) for v in eye.views]
			rows.append(np.hstack([picture(a, a.posed(p), eye.centre, v, eye.half, 180) for p, v in looks]))
	write(species, frames)
	if sheet:
		img = Image.fromarray(np.vstack(rows))
		ImageDraw.Draw(img).text((3, 3), species, fill=(255, 0, 0))
		img.save(os.path.join(sheet, species + ".png"))
	return f"{species}: " + "; ".join(report)


OWN_BLINK = {"Procoptodon"}  # its own script makes it, with lids this one can't close: procoptodon.py --blink


def main(args):
	sheet = next((a.split("=", 1)[1] for a in args if a.startswith("--sheet=")), None)
	if sheet:
		os.makedirs(sheet, exist_ok=True)
	names = [a for a in args if not a.startswith("--")]
	everyone = [s for s in sorted(os.listdir(data.OUT)) if s not in OWN_BLINK]  # the species in the game
	draw(np.zeros((3, 3)), np.zeros((1, 3), np.int64), 4)  # compile once, before the workers start
	with Pool() as pool:
		for line in pool.imap(make, [(s, sheet) for s in names or everyone]):
			print(line, flush=True)


if __name__ == "__main__":
	main(sys.argv[1:])
