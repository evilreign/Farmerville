"""Turn every exported clip into data that Rojo syncs, so Studio needs no
clip imports.

    python assets/blender/clips_to_data.py            # every species
    python assets/blender/clips_to_data.py Horse Cow  # some

Reads assets/Animals/Clips/<Species>_<Clip>.glb and writes
src/server/AnimalClipData/<Species>/<Clip>.txt (Rojo makes each a
StringValue under ServerScriptService.Server.AnimalClipData). In Studio,
Animals.sortImported() turns them into ordinary KeyframeSequences fitted to
the bones of the imported model (Shared/AnimalClipBuilder.luau), which play
through the Animator and open in the Animation Editor.

Format (base64 of little-endian binary), version 1:
  "FVC1"  u16 fps  u16 frames  u8 looped  u8 bones
  per bone: u8 nameLen, name, i8 parent (-1 = top), f32*7 rest local
            (translation xyz, rotation quaternion xyzw) in glTF space,
            u8 animated (1 if the clip keys it)
  top: f32*7 world transform of the top bones' parent node
  per frame, per animated bone: i16*3 translation (studs * 1000),
                                i16*4 rotation (quaternion * 32767)
Standard library only.
"""

from __future__ import annotations

import base64
import glob
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
CLIPS = os.path.join(REPO, "assets", "Animals", "Clips")
OUT = os.path.join(REPO, "src", "server", "AnimalClipData")
FPS = 24
LOOPED = {"Idle", "Walk", "Run", "Graze", "Flee", "Struggle", "Exhausted"}


def read(path):
	data = open(path, "rb").read()
	jlen = struct.unpack_from("<I", data, 12)[0]
	js = json.loads(data[20 : 20 + jlen])
	off = 20 + jlen
	blen = struct.unpack_from("<I", data, off)[0]
	return js, data[off + 8 : off + 8 + blen]


def accessor(js, binary, i):
	a = js["accessors"][i]
	bv = js["bufferViews"][a["bufferView"]]
	n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
	assert a["componentType"] == 5126
	stride = bv.get("byteStride", 4 * n)
	base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
	return [struct.unpack_from("<" + "f" * n, binary, base + k * stride) for k in range(a["count"])]


def qmul(a, b):
	ax, ay, az, aw = a
	bx, by, bz, bw = b
	return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
		aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qrot(q, v):
	x, y, z = v
	r = qmul(qmul(q, (x, y, z, 0.0)), (-q[0], -q[1], -q[2], q[3]))
	return r[:3]


def slerp(a, b, t):
	d = sum(x * y for x, y in zip(a, b))
	if d < 0:
		b, d = tuple(-x for x in b), -d
	if d > 0.9995:
		r = tuple(x + (y - x) * t for x, y in zip(a, b))
	else:
		th = math.acos(d)
		s = math.sin(th)
		wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
		r = tuple(wa * x + wb * y for x, y in zip(a, b))
	n = math.sqrt(sum(x * x for x in r))
	return tuple(x / n for x in r)


def norm(q):
	n = math.sqrt(sum(x * x for x in q)) or 1.0
	return tuple(x / n for x in q)


def sample(times, values, interp, t, rot):
	cubic = interp == "CUBICSPLINE"
	val = (lambda k: values[3 * k + 1]) if cubic else (lambda k: values[k])
	if t <= times[0]:
		return val(0)
	if t >= times[-1]:
		return val(len(times) - 1)
	k = 1
	while times[k] < t:
		k += 1
	td = max(times[k] - times[k - 1], 1e-9)
	u = (t - times[k - 1]) / td
	a, b = val(k - 1), val(k)
	if interp == "STEP":
		return a
	if cubic:
		ob, ia = values[3 * (k - 1) + 2], values[3 * k]
		h = (2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u, -2 * u**3 + 3 * u**2, u**3 - u**2)
		r = tuple(h[0] * p + h[1] * td * m + h[2] * q + h[3] * td * n for p, m, q, n in zip(a, ob, b, ia))
		return norm(r) if rot else r
	return slerp(a, b, u) if rot else tuple(x + (y - x) * u for x, y in zip(a, b))


def node_world(js, i, parent):
	t = (0.0, 0.0, 0.0)
	q = (0.0, 0.0, 0.0, 1.0)
	chain = []
	while i is not None:
		chain.append(i)
		i = parent.get(i)
	for k in reversed(chain):
		n = js["nodes"][k]
		lt, lq = tuple(n.get("translation", (0, 0, 0))), tuple(n.get("rotation", (0, 0, 0, 1)))
		t = tuple(a + b for a, b in zip(t, qrot(q, lt)))
		q = qmul(q, lq)
	return t, q


def convert(path):
	js, binary = read(path)
	anim = js["animations"][0]
	clip = anim["name"]
	joints = js["skins"][0]["joints"]
	parent = {c: i for i, n in enumerate(js["nodes"]) for c in n.get("children", [])}
	jset = set(joints)
	order, seen = [], set()

	def add(i):
		if i in seen:
			return
		p = parent.get(i)
		if p in jset:
			add(p)
		seen.add(i)
		order.append(i)

	for j in joints:
		add(j)
	index = {n: k for k, n in enumerate(order)}
	tops = [n for n in order if parent.get(n) not in jset]
	top_parent = parent.get(tops[0])
	assert all(parent.get(n) == top_parent for n in tops)
	tw = node_world(js, top_parent, parent) if top_parent is not None else ((0, 0, 0), (0, 0, 0, 1))

	chans = {}
	length = 0.0
	for ch in anim["channels"]:
		node, prop = ch["target"]["node"], ch["target"]["path"]
		if prop not in ("translation", "rotation") or node not in index:
			continue
		s = anim["samplers"][ch["sampler"]]
		times = [v[0] for v in accessor(js, binary, s["input"])]
		chans[(node, prop)] = (times, accessor(js, binary, s["output"]), s.get("interpolation", "LINEAR"))
		length = max(length, times[-1])
	frames = max(1, round(length * FPS)) + 1
	animated = [n for n in order if (n, "translation") in chans or (n, "rotation") in chans]

	out = bytearray(b"FVC1")
	out += struct.pack("<HHBB", FPS, frames, 1 if clip in LOOPED else 0, len(order))
	for n in order:
		nd = js["nodes"][n]
		name = nd["name"].encode()
		p = parent.get(n)
		out += struct.pack("<B", len(name)) + name + struct.pack("<b", index[p] if p in index else -1)
		out += struct.pack("<7f", *nd.get("translation", (0, 0, 0)), *nd.get("rotation", (0, 0, 0, 1)))
		out += struct.pack("<B", 1 if n in animated else 0)
	out += struct.pack("<7f", *tw[0], *tw[1])
	for f in range(frames):
		t = min(f / FPS, length)
		for n in animated:
			nd = js["nodes"][n]
			tr = chans.get((n, "translation"))
			ro = chans.get((n, "rotation"))
			tv = sample(*tr, t, False) if tr else tuple(nd.get("translation", (0, 0, 0)))
			qv = sample(*ro, t, True) if ro else tuple(nd.get("rotation", (0, 0, 0, 1)))
			for v in tv:
				assert abs(v) < 32.7, (path, nd["name"], v)
			out += struct.pack("<3h", *(round(v * 1000) for v in tv))
			out += struct.pack("<4h", *(max(-32767, min(32767, round(v * 32767))) for v in qv))
	return clip, base64.b64encode(bytes(out)).decode()


def main(species):
	for path in sorted(glob.glob(os.path.join(CLIPS, "*_*.glb"))):
		sp = os.path.basename(path).split("_")[0]
		if species and sp not in species:
			continue
		clip, text = convert(path)
		d = os.path.join(OUT, sp)
		os.makedirs(d, exist_ok=True)
		open(os.path.join(d, clip + ".txt"), "w").write(text)
		print(f"{sp}/{clip}.txt {len(text) // 1024} KB")


if __name__ == "__main__":
	main(sys.argv[1:])
