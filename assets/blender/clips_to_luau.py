"""Bake the animal clips into Luau data modules, so the game can play them
without importing any animation into Studio.

Only for the current horses and cows. Project rule: new animals and future
animation work use Roblox's own animation system, not baked clip data.

    python assets/blender/clips_to_luau.py            # every species in assets/Animals
    python assets/blender/clips_to_luau.py Horse      # one species

Reads the first variant file of each species (all variants share the rig and
clips), samples every clip at its frame rate and writes
src/shared/AnimalClips/<Species>.luau.

Each track is the bone's deformation in the file's model space (animated
world transform * rest world transform^-1), as x, y, z, qx, qy, qz, qw per
frame, plus every bone's rest position. Studio may re-orient or mirror bones
on import, so the client works out the Bone.Transform values from the
imported bones themselves (src/client/AnimalAnimator.luau). Tracks that never leave the rest pose are
dropped and tracks that never change keep a single frame, to keep the
modules small. Needs only the Python standard library.
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
ANIMALS = os.path.join(ROOT, "assets", "Animals")
OUT = os.path.join(ROOT, "src", "shared", "AnimalClips")
FPS = 24
EPS = 1e-4

COMP = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load_glb(path):
	data = open(path, "rb").read()
	magic, _ver, _len = struct.unpack_from("<III", data, 0)
	assert magic == 0x46546C67, path
	off = 12
	js = binchunk = None
	while off < len(data):
		clen, ctype = struct.unpack_from("<II", data, off)
		chunk = data[off + 8 : off + 8 + clen]
		if ctype == 0x4E4F534A:
			js = json.loads(chunk)
		elif ctype == 0x004E4942:
			binchunk = chunk
		off += 8 + clen
	return js, binchunk


def accessor(js, binchunk, idx):
	a = js["accessors"][idx]
	bv = js["bufferViews"][a["bufferView"]]
	n = NCOMP[a["type"]]
	fmt = COMP[a["componentType"]]
	size = struct.calcsize("<" + fmt)
	stride = bv.get("byteStride") or size * n
	base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
	out = []
	for i in range(a["count"]):
		vals = struct.unpack_from("<" + fmt * n, binchunk, base + i * stride)
		out.append(vals if n > 1 else vals[0])
	return out


# --- quaternion helpers (x, y, z, w) ---

def qmul(a, b):
	ax, ay, az, aw = a
	bx, by, bz, bw = b
	return (
		aw * bx + ax * bw + ay * bz - az * by,
		aw * by - ax * bz + ay * bw + az * bx,
		aw * bz + ax * by - ay * bx + az * bw,
		aw * bw - ax * bx - ay * by - az * bz,
	)


def qinv(q):
	x, y, z, w = q
	return (-x, -y, -z, w)


def qrot(q, v):
	x, y, z = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), qinv(q))[:3]
	return (x, y, z)


def qnorm(q):
	m = math.sqrt(sum(c * c for c in q)) or 1.0
	return tuple(c / m for c in q)


def slerp(a, b, t):
	d = sum(x * y for x, y in zip(a, b))
	if d < 0:
		b = tuple(-c for c in b)
		d = -d
	if d > 0.9995:
		return qnorm(tuple(x + (y - x) * t for x, y in zip(a, b)))
	th = math.acos(min(1.0, d))
	s = math.sin(th)
	wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
	return tuple(wa * x + wb * y for x, y in zip(a, b))


def sample(times, values, interp, t, path):
	if t <= times[0]:
		return values[0]
	if t >= times[-1]:
		return values[-1]
	for i in range(len(times) - 1):
		if times[i] <= t <= times[i + 1]:
			if interp == "STEP":
				return values[i]
			u = (t - times[i]) / max(times[i + 1] - times[i], 1e-9)
			if path == "rotation":
				return slerp(values[i], values[i + 1], u)
			return tuple(a + (b - a) * u for a, b in zip(values[i], values[i + 1]))
	return values[-1]


def fmt(v):
	s = f"{v:.4f}".rstrip("0").rstrip(".")
	return "0" if s in ("-0", "") else s


def compose(a, b):
	"""(t, q) rigid transforms: a * b."""
	return (tuple(x + y for x, y in zip(a[0], qrot(a[1], b[0]))), qnorm(qmul(a[1], b[1])))


def inverse(a):
	qi = qinv(a[1])
	t = qrot(qi, a[0])
	return ((-t[0], -t[1], -t[2]), qi)


def bake(species: str, path: str) -> str:
	js, binchunk = load_glb(path)
	nodes = js["nodes"]
	joints = set(js["skins"][0]["joints"])
	parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
	for n in nodes:
		sc = n.get("scale")
		assert sc is None or max(abs(c - 1) for c in sc) < 1e-3, f"{path}: node scale not supported"

	def local_rest(i):
		n = nodes[i]
		return (tuple(n.get("translation", (0, 0, 0))), qnorm(tuple(n.get("rotation", (0, 0, 0, 1)))))

	def world(i, local_of):
		w = local_of(i)
		while i in parent:
			i = parent[i]
			w = compose(local_of(i), w)
		return w

	rest_world = {j: world(j, local_rest) for j in joints}
	rest_world_inv = {j: inverse(rest_world[j]) for j in joints}

	clips = {}
	for anim in js["animations"]:
		chans = {}
		tmax = 0.0
		for ch in anim["channels"]:
			node = ch["target"].get("node")
			pth = ch["target"]["path"]
			if pth not in ("translation", "rotation"):
				continue
			s = anim["samplers"][ch["sampler"]]
			times = accessor(js, binchunk, s["input"])
			vals = accessor(js, binchunk, s["output"])
			chans[(node, pth)] = (times, vals, s.get("interpolation", "LINEAR"))
			tmax = max(tmax, times[-1])
		frames = max(1, round(tmax * FPS))
		seqs = {j: [] for j in joints}
		for f in range(frames + 1):
			t = f / FPS

			def local_anim(i, t=t):
				rt, rq = local_rest(i)
				tr = chans.get((i, "translation"))
				ro = chans.get((i, "rotation"))
				at = tuple(sample(*tr[:3], t, "translation")) if tr else rt
				aq = qnorm(tuple(sample(*ro[:3], t, "rotation"))) if ro else rq
				return (at, aq)

			for j in joints:
				# Deformation in model space: animated world * rest world^-1.
				d = compose(world(j, local_anim), rest_world_inv[j])
				dq = d[1] if d[1][3] >= 0 else tuple(-c for c in d[1])
				seqs[j].append(tuple(d[0]) + tuple(dq))
		tracks = {}
		for j in sorted(joints, key=lambda k: nodes[k]["name"]):
			seq = seqs[j]
			identity = all(max(abs(c) for c in fr[:6]) < EPS and abs(fr[6] - 1) < EPS for fr in seq)
			if identity:
				continue
			constant = all(max(abs(a - b) for a, b in zip(fr, seq[0])) < EPS for fr in seq)
			tracks[nodes[j]["name"]] = seq[:1] if constant else seq
		clips[anim["name"]] = (frames, tracks)

	lines = [
		"--!strict",
		f"-- GENERATED by assets/blender/clips_to_luau.py from {os.path.relpath(path, ROOT)}. Do not edit.",
		"-- rest: each bone's rest position in the file's model space (glTF, Y up).",
		"-- clips: per clip, frames (the loop length; frame 0 == frame `frames`), and per",
		"-- bone a flat list of x, y, z, qx, qy, qz, qw per frame: the bone's deformation",
		"-- in model space (animated world * rest world^-1). The client maps this onto",
		"-- however Studio imported the bones. A track with one frame is constant.",
		"return {",
		f"\tfps = {FPS},",
		"\trest = {",
	]
	for j in sorted(joints, key=lambda k: nodes[k]["name"]):
		p = rest_world[j][0]
		lines.append(f"\t\t{nodes[j]['name']} = {{ {', '.join(fmt(v) for v in p)} }},")
	lines += ["\t},", "\tclips = {"]
	for name, (frames, tracks) in sorted(clips.items()):
		lines.append(f"\t\t{name} = {{")
		lines.append(f"\t\t\tframes = {frames},")
		lines.append("\t\t\ttracks = {")
		for bone, seq in tracks.items():
			flat = ", ".join(fmt(v) for fr in seq for v in fr)
			lines.append(f"\t\t\t\t{bone} = {{ {flat} }},")
		lines.append("\t\t\t},")
		lines.append("\t\t},")
	lines += ["\t},", "}", ""]
	os.makedirs(OUT, exist_ok=True)
	out = os.path.join(OUT, species + ".luau")
	with open(out, "w") as fh:
		fh.write("\n".join(lines))
	summary = ", ".join(f"{n} {f}f/{len(t)} bones" for n, (f, t) in sorted(clips.items()))
	print(f"{species}: {summary} -> {os.path.relpath(out, ROOT)} ({os.path.getsize(out) // 1024} KB)")
	return out


def main():
	want = set(sys.argv[1:])
	firsts = {}
	for f in sorted(os.listdir(ANIMALS)):
		if f.endswith(".glb"):
			sp = f.split("_")[0]
			firsts.setdefault(sp, os.path.join(ANIMALS, f))
	for sp, path in sorted(firsts.items()):
		if not want or sp in want:
			bake(sp, path)


if __name__ == "__main__":
	main()
