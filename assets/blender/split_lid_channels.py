"""Keep eyelid and body animation apart in every animal .glb.

    python assets/blender/split_lid_channels.py

The Squint and Blink clips must key only the four lid bones (LidL, LidR, LidLowL,
LidLowR) so the game can play it over Idle, and no other clip may key them,
or it would hold the lids open over a squint. Some exporter settings write a
constant channel for every bone into every action, so this strips:
  * every non-lid channel from the Squint and Blink actions,
  * every lid channel from all other actions.
Standard library only; safe to run twice. Run it after the generators and
before name_animal_roots.py.
"""

from __future__ import annotations

import glob
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ANIMALS = os.path.normpath(os.path.join(HERE, "..", "Animals"))
LIDS = {"LidL", "LidR", "LidLowL", "LidLowR"}


def fix(path: str) -> int:
	data = open(path, "rb").read()
	magic, version, _ = struct.unpack_from("<III", data, 0)
	assert magic == 0x46546C67, path
	jlen, jtype = struct.unpack_from("<II", data, 12)
	js = json.loads(data[20 : 20 + jlen])
	rest = data[20 + jlen :]
	nodes = js.get("nodes", [])
	removed = 0
	for anim in js.get("animations", []):
		squint = anim.get("name") in ("Squint", "Blink")
		keep, used = [], set()
		for ch in anim.get("channels", []):
			node = ch.get("target", {}).get("node")
			name = nodes[node].get("name", "") if node is not None else ""
			if (name in LIDS) == squint:
				keep.append(ch)
				used.add(ch["sampler"])
		if len(keep) == len(anim.get("channels", [])):
			continue
		removed += len(anim["channels"]) - len(keep)
		remap, samplers = {}, []
		for i, s in enumerate(anim["samplers"]):
			if i in used:
				remap[i] = len(samplers)
				samplers.append(s)
		for ch in keep:
			ch["sampler"] = remap[ch["sampler"]]
		anim["channels"], anim["samplers"] = keep, samplers
	if removed:
		out = json.dumps(js, separators=(",", ":")).encode()
		out += b" " * (-len(out) % 4)
		body = struct.pack("<II", len(out), 0x4E4F534A) + out + rest
		open(path, "wb").write(struct.pack("<III", magic, version, 12 + len(body)) + body)
	return removed


if __name__ == "__main__":
	for p in sorted(glob.glob(os.path.join(ANIMALS, "*.glb")) + glob.glob(os.path.join(ANIMALS, "Clips", "*.glb"))):
		n = fix(p)
		if n:
			print(f"{os.path.relpath(p, ANIMALS)}: removed {n} channels")
