"""What the Zone 8 animals (meerkat, zebra, gazelle, hyena, king cobra) add to the pipeline in zone6_common.py.

  * Small dark farm-animal eyes, with lids that sit clear of the iris at rest and cover about 60% of it in Squint.
  * Only Squint moves the lids (ANIMAL_SPEC.md, "Eyelids"): every export goes through split_lid_channels.py.
  * The Luau fields as the other species have them: eyes and neck in the Head bone's frame and as offsets in the
    model's frame, noose = radius x 1.1. They are checked against the exported file's own bones.

Command line of every species script:
    python assets/blender/<species>.py              # textures, models, clips, checks, Luau fields
    ... --preview        # and the preview sheets
    ... --preview-only   # previews from the exported files
    ... --draft [--variant A,B] [--clips Walk,Run] [--frames 6]   # quick look sheets in /tmp/z6/<Species>, nothing exported
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import split_lid_channels  # noqa: E402
import zone6_common as Z  # noqa: E402
from zone6_common import SIDES, TAU, rgb, unit  # noqa: E402


def model_offset(v):
	"""Blender offset -> the game's model frame (x right, y up, -z forward)."""
	return (v[0], v[2], -v[1])


class Zone8Animal(Z.Animal):
	# The iris reaches IRIS degrees from the gaze. The lids rest outside it.
	IRIS = 42
	LID = dict(open=48, low=-50, close=56, low_close=18, angry=16)

	def eye_look(self, variant):
		return dict(iris=rgb(58, 40, 32), pupil=30, ring=self.IRIS)

	def lids(self, clip, t, f):
		return 0.0, 0.0

	def neck_fit(self):
		"""Centre, axis and radius of the neck where the noose sits; the radius encloses the skin (+3%)."""
		at, axis = np.array(self.NECK["at"], float), unit(self.NECK["axis"])
		a = unit(np.cross(axis, (1, 0, 0) if abs(axis[0]) < 0.8 else (0, 0, 1)))
		b = np.cross(axis, a)
		for _ in range(4):
			ring = np.array([self.march(at, math.cos(q) * a + math.sin(q) * b, self.NECK["reach"]) for q in np.linspace(0, TAU, 48, endpoint=False)])
			for d in (a, b):
				s = (ring - at) @ d
				at = at + (s.max() + s.min()) / 2 * d
		at[0] = 0.0
		return at, axis, float(Z._len(ring - at).max()) * 1.03

	def head_points(self):
		H = Matrix(self.rig.rest["Head"])
		at, axis, radius = self.neck_fit()
		pts = {s: Vector(e["c"] + e["f"] * e["r"] * 0.8) for s, e in self.eyes.items()}
		return H, pts, Vector(at), Vector(axis), radius

	def luau(self):
		H, eyes, at, axis, radius = self.head_points()
		inv, o = H.inverted(), H.translation
		self.neck_ring = (np.array(at), np.array(axis), radius * 1.1)

		def v3(v):
			return "Vector3.new(" + ", ".join(f"{round(float(x), 3) + 0.0:g}" for x in v) + ")"
		return [f"{c.lower()}Speed = {v:.2f}," for c, v in self.clip_speeds().items()] + [
			f"eyes = {{ left = {v3(inv @ eyes['L'])}, right = {v3(inv @ eyes['R'])}, radius = {self.EYE['r']:g}, "
			f"restLeft = {v3(model_offset(eyes['L'] - o))}, restRight = {v3(model_offset(eyes['R'] - o))} }},",
			f"neck = {{ centre = {v3(inv @ at)}, axis = {v3(inv.to_3x3() @ axis)}, radius = {radius:.3f}, noose = {radius * 1.1:.3f}, "
			f"restCentre = {v3(model_offset(at - o))}, restAxis = {v3(model_offset(axis))} }},",
		]

	def clip_speeds(self):
		"""Ground speed of Walk, Run and Flee, studs per second."""
		return {c: Z.ground_speed(g, self.CLIPS[c]) for c, g in self.GAITS.items()}

	def iris_cover(self, k):
		"""Share of the iris under the upper lid with the lids closed by k (0 open, 1 the full squint)."""
		n = 60
		u, s = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
		disc = u * u + s * s <= 1
		lon = u[disc] * self.IRIS
		return float((lon > self.LID["open"] - k * self.LID["close"]).mean())

	def check_files(self, paths):
		"""Lid channels, lid cover, and the Head bone the numbers above are measured from."""
		assert self.iris_cover(0) == 0, "the upper lid covers the eye at rest"
		assert 0.5 <= self.iris_cover(1) <= 0.72, f"Squint covers {self.iris_cover(1):.0%} of the eye, want about 60%"
		for path in paths:
			raw = open(path, "rb").read()
			js = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])
			nodes = js["nodes"]
			for a in js["animations"]:
				keyed = {nodes[c["target"]["node"]]["name"] for c in a["channels"]}
				lids = keyed & set(Z.LIDS)
				assert (keyed == set(Z.LIDS)) if a["name"].startswith("Squint") else not lids, f"{path}: {a['name']} keys {sorted(keyed)}"
		parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
		i = next(i for i, n in enumerate(nodes) if n["name"] == "Head")
		M = Matrix.Identity(4)
		while i is not None:
			n = nodes[i]
			q = n.get("rotation", (0, 0, 0, 1))
			M = Matrix.LocRotScale(Vector(n.get("translation", (0, 0, 0))), Quaternion((q[3], q[0], q[1], q[2])), Vector(n.get("scale", (1, 1, 1)))) @ M
			i = parent.get(i)
		H, eyes, *_ = self.head_points()
		p = eyes["R"]
		assert (M @ (H.inverted() @ p) - Vector(model_offset(p))).length < 0.01, "the exported Head bone is turned differently"
		print("lids, squint cover (%.0f%%) and head frame ok" % (100 * self.iris_cover(1)))


def main(cls):
	args = sys.argv[1:]
	if "--draft" in args:
		return Z.main(cls)
	a = cls()
	if "--preview-only" not in args:
		a.build(a.VARIANTS, Z.OUT_TEX)
		fields = a.luau()
		paths = a.export_all()
		for p in paths:
			split_lid_channels.fix(p)
		a.check_files(paths)
		a.verify(paths)  # clears the scene, so it goes last
		print("\nAnimals.SPECIES." + a.SPECIES + ":\n\t" + "\n\t".join(fields))
	if "--preview" in args or "--preview-only" in args:
		a.previews()


__all__ = ["SIDES", "TAU", "Zone8Animal", "main"]
