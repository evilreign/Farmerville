"""What the Zone 8 animals (meerkat, zebra, gazelle, hyena, king cobra) add to the pipeline in zone6_common.py.

  * Small dark farm-animal eyes, with lids that sit clear of the iris at rest and cover about 60% of it in Squint.
  * After the export, a check of that, and of the Head bone that the printed eyes and neck are measured from.

The command line of every species script is the one in zone6_common.py.
"""

from __future__ import annotations

import json
import os
import struct
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import zone6_common as Z  # noqa: E402
from zone6_common import SIDES, TAU, rgb  # noqa: E402


class Zone8Animal(Z.Animal):
	# The iris reaches IRIS degrees from the gaze. The lids rest outside it.
	IRIS = 42
	LID = dict(open=48, low=-50, close=56, low_close=18, angry=16)
	SQUINT_COVER = (0.5, 0.72)  # allowed share of the iris under the upper lid in Squint (a species may lower it so the pupil centre shows)

	def eye_look(self, variant):
		return dict(iris=rgb(58, 40, 32), pupil=30, ring=self.IRIS)

	def iris_cover(self, k):
		"""Share of the iris under the upper lid with the lids closed by k (0 open, 1 the full squint)."""
		n = 60
		u, s = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
		disc = u * u + s * s <= 1
		return float((u[disc] * self.IRIS > self.LID["open"] - k * self.LID["close"]).mean())

	def verify(self, paths):
		assert self.iris_cover(0) == 0, "the upper lid covers the eye at rest"
		assert self.SQUINT_COVER[0] <= self.iris_cover(1) <= self.SQUINT_COVER[1], f"Squint covers {self.iris_cover(1):.0%} of the eye, want about 60%"
		self.check_head(paths[-1])
		print(f"squint cover ({self.iris_cover(1):.0%}) and head frame ok")
		super().verify(paths)

	def check_head(self, path):
		"""The Head bone in the file has to be turned like the one the eyes and neck are measured from."""
		raw = open(path, "rb").read()
		nodes = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])["nodes"]
		parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
		i = next(i for i, n in enumerate(nodes) if n["name"] == "Head")
		M = Matrix.Identity(4)
		while i is not None:
			n = nodes[i]
			x, y, z, w = n.get("rotation", (0, 0, 0, 1))
			M = Matrix.LocRotScale(Vector(n.get("translation", (0, 0, 0))), Quaternion((w, x, y, z)), Vector(n.get("scale", (1, 1, 1)))) @ M
			i = parent.get(i)
		p = Vector(self.eyes["R"]["c"])
		q = M @ (Matrix(self.rig.rest["Head"]).inverted() @ p)
		assert (q - Vector((p.x, p.z, -p.y))).length < 0.01, "the exported Head bone is turned differently"


main = Z.main

__all__ = ["SIDES", "TAU", "Zone8Animal", "main"]
