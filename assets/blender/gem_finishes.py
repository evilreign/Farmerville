"""finishes.py for the Gem Tunnels animals, while they are not in Animals.luau yet: their eyes and their sets are given here.

    python assets/blender/gem_finishes.py bake|gold|goldbody|stone Dodo_Grey IrishElk_Chestnut ...
    python assets/blender/gem_finishes.py preview OUT.png Dodo_Grey ...

Once they are in the game: add them to SPOTTED and SLEEK in finishes.py and use that.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F
EYES = {"Dodo": (0.052, (0.183, 0.194, -0.25)), "Procoptodon": (0.122, (0.314, 0.236, -0.814)), "IrishElk": (0.118, (0.328, -0.123, -0.609)),
	"Megatherium": (0.088, (0.376, 0.2, -1.172)), "Andrewsarchus": (0.1254, (0.815, 0.215, -1.204))}
F.eyes_of = lambda s: (EYES[s][0], [[-EYES[s][1][0], *EYES[s][1][1:]], list(EYES[s][1])])
F.SPOTTED |= set(EYES)
F.SLEEK.update({s: 16 for s in EYES}); F.SLEEK["Dodo"] = 8
import bpy, fur_locks
old_load, old_bring = F.load, F.bring
def bring(name, finish):
	if finish == "Gold":  # the body the game uses for gold
		F.load = lambda p: old_load(p.replace(name + ".glb", name.split("_")[0] + "_Gold.glb"))
	out = old_bring(name, finish)
	F.load = old_load
	for m in out[1].data.materials:
		if finish != "Diamond":
			m.use_backface_culling = True
			fur_locks.cull(m)
	return out
F.bring = bring
if __name__ == "__main__":
	what, args = sys.argv[1], sys.argv[2:]
	if what == "bake":
		for n in args: F.bake_animal(n)
	elif what == "gold":
		for n in args: F.bake_animal(n, stones=False)
	elif what == "preview": F.preview(args[0], args[1:])
	elif what == "goldbody":
		for n in args: F.export_gold_body(n)
	elif what == "stone":
		for n in args: F.export_stone(n, n.split("_")[0])
