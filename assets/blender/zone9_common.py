"""What the Zone 9 animals (giraffe, cheetah, rhino, lion, elephant) add to zone6_common.py's pipeline.

  * A variant with its own body (the lioness) sets CLIP_FILES = False: it shares its species' clip files.
  * verify() also prints how much of the eye the lids cover, at rest and at the end of Squint.
"""

from __future__ import annotations

import math
import os

import zone6_common as Z


class Zone9Animal(Z.Animal):
	CLIP_FILES = True
	LID = dict(Z.Animal.LID, close=48)  # the upper lid covers about 60% of the eye in the squint

	def export(self, path):
		if not self.CLIP_FILES and os.path.basename(os.path.dirname(path)) == "Clips":
			return None
		return super().export(path)

	def export_all(self):
		return [p for p in super().export_all() if p]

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
