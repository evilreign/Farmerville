"""blink.py for the woolly rhino.

    /tmp/bvenv/bin/python assets/blender/w2z6_blink.py [--sheet=/tmp/x]

blink.py draws only the skin near the eye. On the rhino's long head the eye can then be seen from the other side,
through the head, and the lids are shut for that view. Here the whole head is drawn.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blink  # noqa: E402

SPECIES = "WoollyRhino"


class WholeHead(blink.Eye):
	def showing(self, points, view, which):
		near = len(self.faces)
		shown, _ = blink.look(points, np.concatenate([self.faces, self.a.faces]), self.centre, view, self.half, blink.RES)
		out = (shown >= 0) & (shown < near)  # of two alike the first is shown: the one of the faces near the eye
		out[out] = which[shown[out]]
		return out


if __name__ == "__main__":
	blink.Eye = WholeHead
	blink.draw(np.zeros((3, 3)), np.zeros((1, 3), np.int64), 4)
	sheet = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--sheet=")), None)
	print(blink.make((SPECIES, sheet)))
