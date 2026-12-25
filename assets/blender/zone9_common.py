"""What the Zone 9 animals (giraffe, cheetah, rhino, lion, elephant) add to zone6_common.py's pipeline.

  * A variant with its own body (the lioness) sets CLIP_FILES = False: it shares its species' clip files.
  * Squint: the eyes first open wide (WIDE), then the upper lid comes down from the top to a hard, narrow stare. The chase
    camera pushes in until one eye fills a third of the screen, so balls and lids are finer than the pipeline's defaults.
  * verify() also prints how much of the eye the lids cover, at rest and at the end of Squint.
"""

from __future__ import annotations

import math
import os

import zone6_common as Z


class Zone9Animal(Z.Animal):
	CLIP_FILES = True
	EYE_SEGS, LID_SEGS, EYE_UV = 20, 16, (3.6, 2.8)
	WIDE = 0.45  # how far the lids open before the squint, as a share of how far they close
	LID = dict(Z.Animal.LID, close=48)  # the upper lid covers about 60% of the eye in the squint

	def export(self, path):
		if not self.CLIP_FILES and os.path.basename(os.path.dirname(path)) == "Clips":
			return None
		return super().export(path)

	def export_all(self):
		return [p for p in super().export_all() if p]

	def pose(self, clip, f):
		if clip != "Squint":
			return super().pose(clip, f)
		basis = {}
		self.lid_basis(basis, *(Z.spline(f, [(0, 0), (8, -wide), (Z.SQUINT_CLOSED, 1)]) if f < Z.SQUINT_CLOSED else 1 for wide in (self.WIDE, 0.2)))
		return basis

	def lid_cover(self, squint):
		"""Share of the eye's height, seen from the front, that the upper and lower lids cover."""
		L = self.LID
		up = L["open"] - (L["close"] if squint else 0)
		low = L["low"] + (L["low_close"] if squint else 0)
		top = lambda a: (1 - math.sin(math.radians(max(-90, min(90, a))))) / 2
		return top(up), 1 - top(low)

	def verify(self, paths):
		rest, shut = self.lid_cover(False), self.lid_cover(True)
		print(f"lids cover (upper, lower): rest {rest[0]:.0%}, {rest[1]:.0%}; squint {shut[0]:.0%}, {shut[1]:.0%}")
		super().verify(paths)
