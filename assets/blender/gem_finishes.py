"""finishes.py for the Gem Tunnels animals, while they are not in Animals.luau yet: their eyes and their sets are given here.

    python assets/blender/gem_finishes.py bake|gold|goldbody|stone Dodo_Grey IrishElk_Chestnut ...
    python assets/blender/gem_finishes.py preview OUT.png Dodo_Grey ...

Once they are in the game: add them to SPOTTED and SLEEK in finishes.py and use that.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F
EYES = {"Dodo": (0.062, (0.184, 0.194, -0.238)), "Procoptodon": (0.13, (0.327, 0.17, -0.708)), "IrishElk": (0.1, (0.332, -0.1, -0.587)),
	"Megatherium": (0.112, (0.393, -0.026, -1.028)), "Andrewsarchus": (0.1216, (0.615, 0.069, -1.51))}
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
