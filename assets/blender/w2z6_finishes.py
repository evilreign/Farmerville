"""finishes.py for pictures of the Frozen Vault animals: gold shown on the gold body, one-sided hair as in the game.

    /tmp/bvenv/bin/python assets/blender/w2z6_finishes.py OUT.png DireWolf_Grey ...
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402
import fur_locks  # noqa: E402

old_load, old_bring = F.load, F.bring


def bring(name, finish):
	body = name.split("_")[0]
	if finish == "Gold" and body in F.SLEEK:
		F.load = lambda path: old_load(path.replace(name + ".glb", body + "_Gold.glb"))
	out = old_bring(name, finish)
	F.load = old_load
	if finish != "Diamond":
		for m in out[1].data.materials:
			m.use_backface_culling = True
			fur_locks.cull(m)
	return out


F.bring = bring
if __name__ == "__main__":
	F.preview(sys.argv[1], sys.argv[2:])
