"""What the Zone 9 animals (giraffe, cheetah, rhino, lion, elephant) add to zone6_common.py's pipeline.

  * Only Squint keys the eyelid bones (ANIMAL_SPEC.md, "Eyelids"): split_lid_channels.fix runs on every export.
  * The Luau fields use the shared neck format: { centre, axis, radius, noose, restCentre, restAxis }.
  * A variant with its own body (the lioness) sets CLIP_FILES = False: it shares its species' clip files.
  * verify() also measures how much of the eye the lids cover, at rest and at the end of Squint.
"""

from __future__ import annotations

import math
import os

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

import split_lid_channels
import zone6_common as Z
from zone6_common import SIDES, TAU, _len, ground_speed, unit


class Zone9Animal(Z.Animal):
	CLIP_FILES = True
	LID = dict(Z.Animal.LID, close=48)  # the upper lid covers about 60% of the eye in the squint

	def lids(self, clip, t, f):
		return 0.0, 0.0  # only Squint moves the lids

	def export(self, path):
		if not self.CLIP_FILES and os.path.basename(os.path.dirname(path)) == "Clips":
			return None
		path = super().export(path)
		split_lid_channels.fix(path)
		return path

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

	def luau(self):
		H = Matrix(self.rig.rest["Head"])
		inv, head = H.inverted(), H.translation

		def v3(v):
			return "Vector3.new(" + ", ".join(f"{round(float(x), 3) + 0.0:g}" for x in v) + ")"
		model = lambda v: (v[0], v[2], -v[1])  # Blender to the game's axes
		e = {s: Vector(self.eyes[s]["c"] + self.eyes[s]["f"] * self.eyes[s]["r"] * 0.8) for s in SIDES}
		lines = [f"{c.lower()}Speed = {ground_speed(g, self.CLIPS[c]):.2f}," for c, g in self.speeds().items()]
		lines.append(
			f"eyes = {{ left = {v3(inv @ e['L'])}, right = {v3(inv @ e['R'])}, radius = {self.EYE['r']:.3f}, "
			f"restLeft = {v3(model(e['L'] - head))}, restRight = {v3(model(e['R'] - head))} }},")
		at, axis = np.array(self.NECK["at"], float), unit(self.NECK["axis"])
		a = unit(np.cross(axis, (1, 0, 0)))
		b = np.cross(axis, a)
		for _ in range(3):  # centre the ring on the cross-section
			ring = np.array([self.march(at, math.cos(q) * a + math.sin(q) * b, self.NECK["reach"]) for q in np.linspace(0, TAU, 48, endpoint=False)])
			at = at + sum((((ring - at) @ d).max() + ((ring - at) @ d).min()) / 2 * d for d in (a, b))
		radius = float(_len(ring - at).max()) * 1.03
		self.neck_ring = (at, axis, radius * 1.1)
		c = Vector(at)
		lines.append(
			f"neck = {{ centre = {v3(inv @ c)}, axis = {v3(inv.to_3x3() @ Vector(axis))}, radius = {radius:.3f}, noose = {radius * 1.1:.3f}, "
			f"restCentre = {v3(model(c - head))}, restAxis = {v3(model(axis))} }},")
		return lines
