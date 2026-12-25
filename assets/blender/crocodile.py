"""Farmerville crocodile generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/crocodile.py --draft      # one quick look in /tmp/lagoon/Crocodile
    /tmp/bvenv/bin/python assets/blender/crocodile.py --preview    # textures, models, clips, checks and previews

A full-grown Nile crocodile, built on baby_crocodile.py (skeleton layout, teeth and scute shapes, scales, clips).
About 14.4 studs from nose to tail tip, 2.7 at the back and 4.4 across the feet.

What makes it an adult: a barrel of a body slung low between short, thick legs, a neck as wide as the skull, a skull
broad and swollen behind with the jaw muscles, a heavy, knobbly snout, small eyes sunk under hard brows, worn teeth,
six rows of big keeled scutes and a tail as deep as it is long. Its colours are darker and muddier.

Variants: Green (dark olive), Swamp (near black, mossy), Sand (grey tan), Albino (ivory).
Clips (24 fps): as the baby's, slower and heavier. Ground speeds: Walk 1.9, Run 7.5, Flee 14 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402  (bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from baby_crocodile import BabyCrocodile, ball, cone, main  # noqa: E402
from rabbit import SIDES, Part, chain_w, const_w, rgb, seg_t, smoothstep  # noqa: E402, F401

NORM_Y = ([-8.1, -6.8, -5.4, -4.0, -2.7, -1.9, 1.5, 2.9, 3.3, 6.28], [-5.72, -4.5, -3.5, -2.55, -1.6, -1.15, 0.85, 1.78, 2.12, 4.6])


class Crocodile(BabyCrocodile):
	SPECIES = "Crocodile"
	SIZE = 1.42
	VOXEL = 0.046
	TARGET_TRIS = 2700
	SIZE_RANGE = ((3.9, 4.8), (14.0, 14.8), (2.6, 3.1))
	GRID_LO = (-2.5, -8.4, -0.08)
	GRID_HI = (2.5, 6.6, 3.0)
	SHIFT_MAX = 0.2
	CLEAR = 0.05
	CONTACT = {"F": (-0.15, 0.68), "B": (-0.17, 0.8)}
	GAITS = {
		"Walk": dict(v=1.9, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.62, "B": 0.64},
			lift={"F": 0.26, "B": 0.26}, flex={"F": 30, "B": 30}),
		"Run": dict(v=7.5, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.36, "B": 0.38},
			lift={"F": 0.38, "B": 0.4}, flex={"F": 50, "B": 50}),
		"Flee": dict(v=14.0, phase={"BL": 0.0, "BR": 0.09, "FL": 0.47, "FR": 0.56}, duty={"F": 0.25, "B": 0.27},
			lift={"F": 0.46, "B": 0.5}, flex={"F": 70, "B": 65}),
	}
	VIEW = dict(size=12.4, mid=1.4, gap=0.86, eye_at=(0, 4.2, 1.7), eye_size=4.0,
		action=dict(Startle=(3, 7, 11, 15, 21), Struggle=(0, 4, 9, 14, 19), Exhausted=(0, 9, 27, 45, 60)))
	NECK = dict(at=(0, 2.45, 1.55), axis=(0, 1, 0.05), reach=1.6)
	WHITES = dict(sclera=(234, 234, 218), iris_r=0.74, iris_w=0.72, pupil_r=0.5, shape="slit")  # whites at the corners, also in the staredown squint
	LOOK = {
		"Green": dict(WHITES, iris=(190, 144, 54), white=(70, 56, 30)),
		"Swamp": dict(WHITES, iris=(168, 160, 70), white=(46, 46, 28)),
		"Sand": dict(WHITES, iris=(196, 124, 50), white=(84, 58, 32)),
		"Albino": dict(WHITES, iris=(214, 116, 130), white=(170, 84, 98), pupil=(110, 24, 44), pupil_r=0.46, sclera=(244, 232, 228)),
	}
	LID = {"Green": (74, 72, 44), "Swamp": (48, 48, 38), "Sand": (128, 104, 72), "Albino": (222, 204, 182)}
	SQUINT_COVER = (0.6, 0.17, 18.0)  # lagoon_kit.squint_amounts: upper lid down 60 % of the eye, lower up 17 %, tilted
	LID_TOP = {"Green": (176, 170, 110), "Swamp": (152, 150, 118), "Sand": (214, 190, 148), "Albino": (236, 182, 176)}  # the upper lid where it is under the skin at rest: lighter, it shows as the lid comes down
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}  # smooth lids: 336 triangles (was 360)
	LID_LIP_K = False  # no dark streaks across the lids
	COLOURS = dict(
		Green=dict(base=(84, 82, 50), light=(112, 106, 68), dark=(38, 39, 26), belly=(192, 174, 124), scute=(56, 56, 36), claw=(36, 33, 26)),
		Swamp=dict(base=(58, 57, 45), light=(80, 77, 60), dark=(26, 26, 22), belly=(140, 130, 100), scute=(38, 38, 30), claw=(24, 23, 20)),
		Sand=dict(base=(144, 118, 82), light=(174, 148, 106), dark=(80, 60, 40), belly=(216, 196, 154), scute=(108, 84, 56), claw=(62, 48, 36)),
		Albino=dict(base=(228, 210, 184), light=(242, 228, 206), dark=(204, 170, 146), belly=(246, 236, 220), scute=(216, 192, 166), claw=(180, 144, 130)),
	)

	# -- shape --
	LIE, LIE_NECK, LIE_TAIL = 0.2, -1, (-6, 0, 2, 3)
	DIP = 1
	JAW_Y = 3.3
	TIP = 6.28
	TRUNK = K.Loft([
		(-3.0, 0.78, 2.26, 0.72), (-2.0, 1.22, 2.54, 0.52, 2.3), (-0.8, 1.72, 2.68, 0.4, 2.4), (0.4, 1.68, 2.66, 0.4, 2.4),
		(1.5, 1.3, 2.5, 0.48, 2.3), (2.3, 1.08, 2.36, 0.6, 2.2), (3.1, 0.98, 2.26, 0.74, 2.2)])
	TAIL = K.Loft([
		(-8.1, 0.05, 0.52, 0.2), (-7.6, 0.11, 0.74, 0.14), (-6.4, 0.21, 1.18, 0.17), (-5.1, 0.38, 1.64, 0.26),
		(-3.9, 0.62, 2.02, 0.42), (-2.9, 0.88, 2.3, 0.6), (-1.9, 1.0, 2.46, 0.7)])
	SKULL = K.Loft([
		(2.5, 0.84, 2.2, 1.2), (3.1, 1.06, 2.25, 1.25, 2.5), (3.6, 1.04, 2.2, 1.3, 2.7), (4.05, 0.84, 2.02, 1.34, 2.6),
		(4.55, 0.7, 1.86, 1.36, 2.5), (5.05, 0.61, 1.77, 1.36, 2.5), (5.5, 0.5, 1.74, 1.36, 2.5), (5.86, 0.6, 1.79, 1.35, 2.7),
		(6.12, 0.42, 1.7, 1.38, 2.4), (6.28, 0.08, 1.56, 1.47)])
	JAW = K.Loft([
		(2.6, 0.84, 1.82, 0.78), (3.3, 1.05, 1.74, 0.72, 2.4), (4.0, 0.86, 1.63, 0.82, 2.5), (4.7, 0.68, 1.58, 0.95, 2.5),
		(5.3, 0.56, 1.56, 1.02, 2.5), (5.82, 0.55, 1.55, 1.05, 2.6), (6.06, 0.32, 1.54, 1.14), (6.18, 0.07, 1.5, 1.26)])

	def norm(self, P):
		return np.stack([P[:, 0] / 1.55, np.interp(P[:, 1], *NORM_Y), P[:, 2] / 1.45], 1)

	def mouth_z(self, y):
		return 1.47 + 0.24 * smoothstep(4.1, 3.25, y) + 0.055 * np.sin((y - 3.9) * 3.5) * smoothstep(3.7, 4.2, y) * smoothstep(self.TIP, 5.9, y)

	def nostril(self, sx):
		return (sx * 0.15, 6.0, 1.9), (0.06, 0.09, 0.08)

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.5, 0), None),
			"Hips": ((0, -1.9, 1.62), (0, -0.75, 1.64), "Root"),
			"Spine": ((0, -0.75, 1.64), (0, 0.6, 1.64), "Hips"),
			"Chest": ((0, 0.6, 1.64), (0, 1.95, 1.6), "Spine"),
			"Neck": ((0, 1.95, 1.6), (0, 2.9, 1.62), "Chest"),
			"Head": ((0, 2.9, 1.62), (0, 6.0, 1.52), "Neck"),
			"Jaw": ((0, self.JAW_Y - 0.03, 1.6), (0, 5.9, 1.36), "Head"),
		}
		ys = [(-2.7, 1.5), (-4.0, 1.22), (-5.4, 0.86), (-6.8, 0.6), (-7.95, 0.38)]
		for i in range(4):
			B[f"Tail{i + 1}"] = ((0, *ys[i]), (0, *ys[i + 1]), f"Tail{i}" if i else "Hips")
		for s, sx in SIDES.items():
			for fb, pts, par in (("F", ((1.1, 1.45, 1.5), (1.72, 1.02, 0.98), (1.76, 1.4, 0.24), (2.02, 2.08, 0.04)), "Chest"),
					("B", ((1.0, -1.85, 1.5), (1.78, -1.2, 1.02), (1.74, -1.95, 0.25), (2.04, -1.15, 0.04)), "Hips")):
				p = [(sx * q[0], q[1], q[2]) for q in pts]
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (p[0], p[1], par)
				B[n + "Lower"] = (p[1], p[2], n + "Upper")
				B[n + "Hoof"] = (p[2], p[3], n + "Lower")
		return B

	def build_parts(self):
		B = self.bones()
		parts = []

		def add(name, sdf, k, w, region, tau=0.06, op="union"):
			parts.append(Part(name, sdf, k, w, region, tau, op))
		head = const_w(Head=1)
		add("trunk", self.TRUNK, 0, self.torso_w, "torso")
		add("tail", self.TAIL, 0.3, self.tail_w, "tail")
		add("skull", self.SKULL, 0.18, self.head_w, "head")
		add("jaw", self.JAW, 0.08, self.head_w, "head")
		add("nose", ball((0, 5.92, 1.78), (0.27, 0.27, 0.14)), 0.1, self.head_w, "head")
		for s, sx in SIDES.items():
			add("jowl" + s, ball((sx * 0.76, 3.05, 1.35), (0.44, 0.72, 0.52)), 0.2, self.head_w, "head")  # jaw muscle
			add("brow" + s, ball((sx * 0.47, 3.66, 2.23), (0.25, 0.46, 0.23)), 0.12, head, "head")
			add("horn" + s, cone((sx * 0.62, 3.2, 2.26), (sx * 0.55, 3.85, 2.4), 0.12, 0.09), 0.1, head, "head")  # the hard brow edge
			add("ridge" + s, cone((sx * 0.42, 4.0, 2.05), (sx * 0.2, 4.9, 1.82), 0.13, 0.09), 0.15, head, "head")
			for i, (x, y, z, r) in enumerate(((0.45, 4.5, 1.72, 0.17), (0.38, 5.0, 1.66, 0.13))):  # swellings over the big teeth
				add(f"knob{s}{i}", ball((sx * x, y, z), (r * 1.2, r * 1.6, r)), 0.12, head, "head")
			add("flank" + s, ball((sx * 0.92, -1.6, 1.4), (0.72, 1.0, 0.66)), 0.3, self.torso_w, "torso")
			add("shoulder" + s, ball((sx * 0.98, 1.4, 1.45), (0.6, 0.75, 0.62)), 0.3, self.torso_w, "torso")
		add("mouth", self.slit, 0.01, None, "mouth", op="sub")
		for s, sx in SIDES.items():
			for fb, par, r0, r1, r2 in (("F", "Chest", 0.54, 0.37, 0.24), ("B", "Hips", 0.68, 0.43, 0.26)):
				n = f"Leg{fb}{s}_"
				a, b, c, d = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]

				def upper_w(P, a=a, b=b, n=n, par=par):
					t = seg_t(P, a, b)
					wp = smoothstep(0.75, 0.1, t)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": np.maximum(1 - wp - wl, 0), n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r0, r1), 0.25, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r1, r2), 0.12, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				hoof = const_w(**{n + "Hoof": 1})
				a2 = np.array([c[0], c[1] + 0.14, 0.13])
				add("palm" + fb + s, ball(a2 + np.array([sx * 0.04, 0.04, 0]), (0.29, 0.31, 0.15)), 0.1, hoof, "foot")
				out = math.degrees(math.atan2(abs(d[0] - c[0]), d[1] - c[1]))
				for q in (-34, 0, 34):
					g = math.radians(out * 0.75 + q)
					tip = a2 + np.array([sx * math.sin(g), math.cos(g), 0]) * (0.43 if fb == "F" else 0.54)
					tip[2] = 0.075
					add("toe" + fb + s, cone(a2, tip, 0.13, 0.076), 0.045, hoof, "foot")
		return parts

	def eye(self, sdf):
		g = (0.86, 0.46, 0.2)
		return L.seat_eye(sdf, (0.44, 3.74, 2.22), g, 0.15, 0.3), 0.15, g, 34.0, 32.0

	def teeth(self):
		out = []
		for sx in (-1, 1):
			for y, h in ((3.95, 0.11), (4.22, 0.14), (4.5, 0.21), (4.8, 0.16), (5.08, 0.15), (5.34, 0.11), (5.74, 0.2), (6.04, 0.16)):
				x, z = float(self.jaw_half(y)) - 0.02, float(self.mouth_z(np.array(y)))
				k = 0.8 if y > 6 else 1.0
				out.append(("Head", (sx * x * k, y, z + 0.08), (sx * (x * k + 0.015), y + 0.01, z - h), 0.075 + 0.12 * (h - 0.1)))
			for y, h in ((4.08, 0.1), (4.36, 0.1), (4.66, 0.1), (4.94, 0.1), (5.21, 0.1), (5.53, 0.21), (5.9, 0.1)):
				x, z = float(min(self.jaw_half(y), self.JAW.at(y)[0])) + (0.01 if h > 0.2 else -0.03), float(self.mouth_z(np.array(y)))
				out.append(("Jaw", (sx * x, y, z - 0.08), (sx * (x + 0.012), y, z + h), 0.07 + 0.12 * (h - 0.1)))
		return out

	def scutes(self, sdf):
		zs = np.linspace(self.GRID_HI[2], 0.2, 900)

		def put(x, y, w, l_, h):
			for sx in (-1, 1) if x else (0,):
				P = np.stack([np.full_like(zs, sx * x), np.full_like(zs, y), zs], 1)
				out.append(((sx * x, y, zs[int(np.argmax(sdf(P) < 0))]), w, l_, h))
		out = []
		for x, y in ((0.2, 2.5), (0.56, 2.42), (0.2, 2.1)):  # the cluster on the neck
			put(x, y, 0.17, 0.2, 0.17)
		for i, y in enumerate(np.linspace(1.5, -2.5, 9)):
			swell = math.sqrt(max(0.0, 1 - ((y + 0.3) / 4.2) ** 2))
			put(0.21, y, 0.18, 0.25, 0.18)
			put(0.62 * swell, y, 0.17, 0.25, 0.15)
			if -2.0 < y < 1.2:
				put(1.02 * swell, y - 0.2, 0.16, 0.24, 0.11)
		for i, y in enumerate(np.linspace(-2.98, -5.0, 6)):  # the double crest draws together
			put(0.33 - 0.045 * i, y, 0.09, 0.23, 0.25 + 0.02 * i)
		for i, y in enumerate(np.linspace(-5.42, -7.6, 7)):
			k = 1 - 0.07 * i
			put(0.0, y, 0.07 * k, 0.21 * k, 0.44 * k)
		return out


if __name__ == "__main__":
	main(Crocodile())
