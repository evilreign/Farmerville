"""Gold for the furry animals of the Frozen Vault: a skin on the ordinary body, so the gold animal keeps its fur, its
markings and its face. (finishes.py gives furry animals a shaved gold body, and these can't be recognised without their fur.)

    /tmp/bvenv/bin/python assets/blender/w2z6_finishes.py gold DireWolf_Grey ...                 # bakes to build/finishes
    /tmp/bvenv/bin/python assets/blender/w2z6_finishes.py goldpack FarmPack_GoldWorld2Z6 DireWolf_Grey=DireWolf ...
    /tmp/bvenv/bin/python assets/blender/w2z6_finishes.py stone DireWolf_Grey=DireWolf           # as in finishes.py

Importing this module makes finishes.py bake and show them this way.
"""
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402
import fur_locks  # noqa: E402

# From the dark markings to the pale ones: further apart than on other gold, or fur and face run together.
GOLD = [(0, (88, 36, 5)), (0.3, (168, 80, 12)), (0.6, (244, 152, 30)), (0.85, (255, 192, 70)), (1, (255, 216, 118))]
EVEN = 0.45  # how far apart light and dark are at least counted: a coat of one colour stays calm, not mottled
old_bring, old_bake = F.bring, F.bake_animal


def fur_gold(rgb, t, height, open_):
	n = rgb.shape[0]
	lo, hi = np.percentile(t[rgb.sum(-1) > 0], [8, 92])
	middle, spread = (lo + hi) / 2, max(hi - lo, EVEN)
	t = np.clip((t - middle) / spread + 0.5, 0, 1)
	fold = np.clip((open_ - 0.3) / 0.6, 0, 1)
	colour = F.ramp(GOLD, np.clip(0.12 + 0.8 * t + np.clip(height, -0.4, 0.4) * 0.22, 0, 1) * (0.7 + 0.3 * fold))
	gy, gx = np.gradient(ndimage.gaussian_filter(height, 0.7 * n / 512))
	k = 2.2 * n / 512
	tangent = F.unit(np.stack([-gx * k, gy * k, np.ones_like(gx)], -1))
	# Less polished than other gold: hundreds of mirror-bright locks would glitter over the shape.
	return colour, tangent, np.full_like(t, 0.9), 0.5 - 0.14 * t + 0.15 * (1 - fold)


def bake_gold(variant):
	body = variant.split("_")[0]
	was = F.gold, F.SLEEK, F.SPOTTED, F.RIMMED
	F.gold, F.SLEEK, F.SPOTTED, F.RIMMED = fur_gold, {k: v for k, v in F.SLEEK.items() if k != body}, F.SPOTTED - {body}, F.RIMMED | {body}
	old_bake(variant, stones=False)
	F.gold, F.SLEEK, F.SPOTTED, F.RIMMED = was


def bring(name, finish):
	out = old_bring(name, finish)
	if finish != "Diamond":
		for m in out[1].data.materials:
			m.use_backface_culling = True
			fur_locks.cull(m)
	return out


F.bring = bring
if __name__ == "__main__":
	what, args = sys.argv[1], sys.argv[2:]
	if what == "gold":
		for a in args:
			bake_gold(a)
	elif what == "goldpack":
		F.export_gold(args[0], [(b, [w]) for b, w in (a.split("=") for a in args[1:])])
	elif what == "stone":
		for a in args:
			F.export_stone(*a.split("="))
