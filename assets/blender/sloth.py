"""Farmerville sloth generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/sloth.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/sloth.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/sloth.py --look       # quick look at /tmp/Sloth_look.png

Zone 4. Follows assets/blender/ANIMAL_SPEC.md (four-legged body plan, a stub of
a tail); eyes, eyelids and body motion come from zone4_common.py. About 2.2
studs tall and 3.6 long: a shaggy body slung low between long, bowed arms with
three hooked claws, a small round head, a sleepy smile and half-closed eyes.

Variants (colour only): Brown, Cream, Mossy (green with algae), Grey.

Its everyday clips are slow and heavy. Flee is a frantic scramble.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import zone4_common as z4  # noqa: E402
from rabbit import Part, SIDES, TAU, chain_w, const_w, mix, rgb, smoothstep, soft_ell, spline, Rx, Ry, Rz, V  # noqa: E402
from zone4_common import ball, cone, limb_top, torso_weights  # noqa: E402


class Sloth(z4.Walker):
	SPECIES = "Sloth"
	VARIANTS = ["Brown", "Cream", "Mossy", "Grey"]
	VOXEL = 0.026
	TARGET_TRIS = 3600
	SIZE_RANGE = ((1.8, 2.6), (3.1, 4.0), (1.9, 2.5))
	GRID_LO = (-1.25, -1.5, -0.04)
	GRID_HI = (1.25, 2.1, 2.35)
	CAM_K = 1.4
	LOOK_Z = 0.65
	LEG = 0.95
	LID_REST = (52.0, 12.0)  # always sleepy
	SQUINT_TO = (83.0, 78.0)  # held squint: the slit runs through the pupil centre
	SQUINT_ROLL = 6.0
	CONTACT = {"F": (-0.05, 0.42), "B": (-0.05, 0.4)}
	MAXANG = {"F": 40, "B": 45}
	A = dict(z4.Walker.A, roll=6.0, yaw=8.0, sway=0.07, bob=0.03, look=14.0, snack=False, graze=(-11.0, -24.0, -16.0), graze_drop=0.14,
		hop=0.66, twist=6.0, pitch=8.0, flex=9.0, rise=0.18, sink=0.26)
	CLIPS = dict(z4.Walker.CLIPS, Walk=36, Run=16, Flee=13)
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw"] + z4.Walker.LEGS + ["Tail1"]
	REQUIRED_BONES = list(BONE_ORDER)
	GAITS = {
		"Walk": dict(v=0.8, phase={"BL": 0.0, "FR": 0.08, "BR": 0.5, "FL": 0.58}, duty={"F": 0.66, "B": 0.66},
			lift={"F": 0.2, "B": 0.12}, flex={"F": 30, "B": 20}),
		"Run": dict(v=3.6, phase={"BL": 0.0, "FR": 0.06, "BR": 0.5, "FL": 0.56}, duty={"F": 0.4, "B": 0.4},
			lift={"F": 0.3, "B": 0.18}, flex={"F": 45, "B": 35}),
		"Flee": dict(v=6.4, phase={"BL": 0.0, "BR": 0.06, "FL": 0.5, "FR": 0.6}, duty={"F": 0.27, "B": 0.28},
			center={"F": 0.08, "B": 0.06}, lift={"F": 0.34, "B": 0.24}, flex={"F": 55, "B": 45}),
	}

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.72, 1.05), (0, -0.15, 1.14), "Root"),
			"Spine": ((0, -0.15, 1.14), (0, 0.32, 1.16), "Hips"),
			"Chest": ((0, 0.32, 1.16), (0, 0.72, 1.22), "Spine"),
			"Neck": ((0, 0.72, 1.22), (0, 1.0, 1.38), "Chest"),
			"Head": ((0, 1.0, 1.38), (0, 1.45, 1.46), "Neck"),
			"Jaw": ((0, 1.36, 1.3), (0, 1.68, 1.26), "Head"),
			"Tail1": ((0, -1.12, 0.98), (0, -1.32, 0.92), "Hips"),
		}
		for s, sx in SIDES.items():
			f, h = f"LegF{s}_", f"LegB{s}_"
			B[f + "Upper"] = ((sx * 0.42, 0.55, 1.12), (sx * 0.9, 0.46, 0.82), "Chest")
			B[f + "Lower"] = ((sx * 0.9, 0.46, 0.82), (sx * 0.78, 0.78, 0.13), f + "Upper")
			B[f + "Hoof"] = ((sx * 0.78, 0.78, 0.13), (sx * 0.74, 1.18, 0.05), f + "Lower")
			B[h + "Upper"] = ((sx * 0.38, -0.7, 1.0), (sx * 0.74, -0.5, 0.66), "Hips")
			B[h + "Lower"] = ((sx * 0.74, -0.5, 0.66), (sx * 0.62, -0.84, 0.13), h + "Upper")
			B[h + "Hoof"] = ((sx * 0.62, -0.84, 0.13), (sx * 0.64, -0.46, 0.05), h + "Lower")
		return self.add_lid_bones(B)

	def eyes(self):
		return {s: ((sx * 0.185, 1.56, 1.6), (sx * 0.4, 0.9, 0.1), 0.078) for s, sx in SIDES.items()}

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))
		tw = torso_weights(-0.45, 0.42)

		def head_w(P):
			jaw = smoothstep(1.36, 1.31, P[:, 2]) * smoothstep(1.4, 1.5, P[:, 1])
			neck = 0.6 * smoothstep(1.1, 0.92, P[:, 1]) * (1 - jaw)
			return {"Head": 1 - jaw - neck, "Jaw": jaw, "Neck": neck}
		add("barrel", ball((0, -0.12, 1.08), (0.56, 0.95, 0.47)), 0, tw, "torso")
		add("rump", ball((0, -0.7, 1.02), (0.52, 0.5, 0.46)), 0.18, tw, "torso")
		add("chest", ball((0, 0.46, 1.1), (0.54, 0.46, 0.45)), 0.18, tw, "torso")
		add("neck", cone((0, 0.62, 1.2), (0, 1.14, 1.48), 0.36, 0.33), 0.16, chain_w((0, 0.62, 1.2), (0, 1.14, 1.48), "Neck", "Chest", "Head", 0.6, 0.4), "torso")
		add("skull", ball((0, 1.28, 1.54), (0.4, 0.37, 0.36)), 0.1, head_w, "head")
		add("face", ball((0, 1.46, 1.48), (0.31, 0.2, 0.25)), 0.07, head_w, "head")
		add("muzzle", ball((0, 1.61, 1.42), (0.165, 0.13, 0.115)), 0.06, head_w, "head")
		add("nose", ball((0, 1.72, 1.465), (0.075, 0.045, 0.05)), 0.02, const_w(Head=1), "nose", tau=0.01)
		add("tail", ball((0, -1.2, 0.96), (0.13, 0.16, 0.11)), 0.08, lambda P: {"Tail1": smoothstep(-1.08, -1.2, P[:, 1]), "Hips": 1 - smoothstep(-1.08, -1.2, P[:, 1])}, "torso")
		# Shaggy fur: locks hanging off the back, the flanks, the rump and the head.
		locks = []
		for i, y in enumerate((-0.86, -0.56, -0.26, 0.04, 0.32)):
			for sx in (-1, 1):
				locks.append(((sx * 0.44, y, 0.92), (sx * (0.56 + 0.02 * (i % 2)), y - 0.16, 0.56 - 0.05 * (i % 2)), 0.15, tw))
				locks.append(((sx * 0.4, y + 0.12, 1.22), (sx * 0.62, y - 0.14, 0.98), 0.13, tw))
		for x in (-0.26, 0.0, 0.26):
			locks.append(((x, -0.98, 1.12), (x * 1.25, -1.34, 0.72 + 0.1 * abs(x)), 0.15, tw))
		hw = const_w(Head=1)
		for sx in (-1, 1):
			# Hair combed back from the face, in many small locks.
			for i, (y, z) in enumerate(((1.24, 1.78), (1.3, 1.66), (1.32, 1.53), (1.3, 1.4), (1.24, 1.29), (1.1, 1.7), (1.08, 1.54), (1.08, 1.38))):
				x = 0.4 * math.sqrt(max(0.05, 1 - ((y - 1.28) / 0.37) ** 2 - ((z - 1.54) / 0.36) ** 2))
				locks.append(((sx * x * 0.85, y, z), (sx * (x + 0.05), y - 0.24, z - 0.1 - 0.03 * (i % 2)), 0.085, hw))
		for x in (-0.13, 0.0, 0.13):
			locks.append(((x, 1.3, 1.82), (x * 1.3, 1.05, 1.86), 0.09, hw))
		for a, c, r, w in locks:
			add("lock", cone(a, c, r, 0.035), 0.06, w, "fur")
		for s, sx in SIDES.items():
			f, h = f"LegF{s}_", f"LegB{s}_"
			sh, el, wr = B[f + "Upper"][0], B[f + "Upper"][1], B[f + "Lower"][1]
			add("arm" + s, cone(sh, el, 0.24, 0.185), 0.12, limb_top(sh, el, f + "Upper", "Chest", f + "Lower"), "leg")
			fw = chain_w(el, wr, f + "Lower", f + "Upper", f + "Hoof", 0.25, 0.15)
			add("fore" + s, cone(el, wr, 0.185, 0.13), 0.06, fw, "leg")
			hp, kn, ak = B[h + "Upper"][0], B[h + "Upper"][1], B[h + "Lower"][1]
			add("thigh" + s, cone(hp, kn, 0.27, 0.19), 0.12, limb_top(hp, kn, h + "Upper", "Hips", h + "Lower", 0.6), "torso")
			hw2 = chain_w(kn, ak, h + "Lower", h + "Upper", h + "Hoof", 0.3, 0.2)
			add("shin" + s, cone(kn, ak, 0.185, 0.13), 0.06, hw2, "leg")
			# Locks on the elbows and forearms.
			add("lock", cone((sx * 0.92, 0.44, 0.78), (sx * 1.03, 0.24, 0.5), 0.13, 0.035), 0.05, fw, "fur")
			add("lock", cone((sx * 0.86, 0.6, 0.5), (sx * 0.95, 0.44, 0.26), 0.11, 0.035), 0.05, fw, "fur")
			add("lock", cone((sx * 0.72, -0.62, 0.52), (sx * 0.8, -0.86, 0.3), 0.11, 0.035), 0.05, hw2, "fur")
			add("hand" + s, ball((sx * 0.775, 0.86, 0.11), (0.135, 0.17, 0.11)), 0.05, const_w(**{f + "Hoof": 1}), "paw")
			add("foot" + s, ball((sx * 0.625, -0.74, 0.11), (0.135, 0.18, 0.11)), 0.05, const_w(**{h + "Hoof": 1}), "paw")
			for bone, x0, y0, L in ((f + "Hoof", 0.77, 0.98, 0.3), (h + "Hoof", 0.63, -0.6, 0.22)):
				for d in (-0.085, 0.0, 0.085):
					a, m = (sx * x0 + d, y0 - 0.02, 0.115), (sx * x0 + d * 1.25, y0 + L * 0.55, 0.13)
					tip = (sx * x0 + d * 1.35, y0 + L, 0.04)
					w = const_w(**{bone: 1})
					add("claw" + s, cone(a, m, 0.042, 0.036), 0.012, w, "claw", tau=0.008)
					add("claw" + s, cone(m, tip, 0.036, 0.018), 0.012, w, "claw", tau=0.008)
		return parts

	def uv_boost(self, c):
		if self.near_eye(c):
			return 2.6
		if c[1] > 1.35 and c[2] > 1.2:
			return 1.7
		return None

	# coat, light locks, face, eye stripe, claws
	COATS = {
		"Brown": (rgb(134, 100, 74), rgb(186, 150, 112), rgb(240, 222, 188), rgb(84, 56, 44), rgb(234, 218, 188)),
		"Cream": (rgb(222, 196, 150), rgb(248, 232, 196), rgb(255, 246, 224), rgb(158, 110, 78), rgb(120, 92, 78)),
		"Mossy": (rgb(108, 124, 74), rgb(158, 184, 96), rgb(232, 224, 180), rgb(74, 66, 46), rgb(230, 220, 184)),
		"Grey": (rgb(104, 104, 114), rgb(160, 160, 170), rgb(236, 232, 230), rgb(50, 46, 56), rgb(224, 218, 212)),
	}

	LID_EDGE = 0.35  # a clear dark lash line on the free edge

	def lid_color(self, variant):
		# lighter than the dark eye stripe, so the squint reads against the mask and the dark eye
		face_c, stripe = self.COATS[variant][2:4]
		return mix(stripe * 1.12, face_c, 0.5)

	def eye_look(self, variant):
		return dict(iris=rgb(70, 44, 32), pupil=rgb(20, 15, 17), shape="round", size=0.66)

	def coat(self, parts, P, N, variant):
		base, light, face_c, stripe, claw = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		region, _ = z4.regions(parts, P)
		se = lambda c, r, e=0.25: soft_ell(P, c, r, e)
		# Long soft strokes of fur, combed back and down.
		comb = np.sin(26 * (y + 0.55 * z) + 3 * np.sin(5 * ax + 3 * z)) * 0.5 + 0.5
		comb2 = np.sin(15 * ax + 9 * z + 2 * np.sin(6 * y)) * 0.5 + 0.5
		col = mix(np.tile(base, (n, 1)), light, 0.45 * comb * comb2 + 0.12 * comb)
		col = mix(col, light, 0.6 * (region == "fur") * smoothstep(-0.2, 0.7, nz))
		col = mix(col, light, 0.35 * smoothstep(0.55, 0.95, nz))
		if variant == "Mossy":
			moss = smoothstep(0.1, 0.8, nz) * smoothstep(0.3, 0.8, 0.5 + 0.5 * np.sin(4 * y + 1) * np.cos(5 * x))
			col = mix(col, rgb(112, 178, 72), 0.6 * moss)
			col = mix(col, rgb(116, 88, 62), 0.6 * smoothstep(0.0, -0.6, nz) * (region != "claw"))
		if variant == "Brown":  # the pale saddle with its dark line
			col = mix(col, rgb(236, 196, 130), 0.75 * se((0, 0.12, 1.55), (0.26, 0.4, 0.3), 0.4))
			col = mix(col, stripe, 0.75 * se((0, 0.12, 1.55), (0.05, 0.32, 0.3), 0.4))
		head = region == "head"
		col = mix(col, face_c, head * se((0, 1.6, 1.52), (0.33, 0.3, 0.31), 0.14))
		for sx in (-1, 1):
			# Dark stripes from the eyes, sweeping out and down.
			d = z4.kit.sd_roundcone(P, (sx * 0.17, 1.58, 1.6), (sx * 0.36, 1.42, 1.46), 0.105, 0.07)
			col = mix(col, stripe, head * smoothstep(0.015, -0.015, d))
		muzzle = head * se((0, 1.68, 1.42), (0.15, 0.13, 0.115), 0.25)
		col = mix(col, face_c * 0.9, 0.6 * muzzle)
		smile = np.abs(z - (1.352 + 1.1 * ax ** 2))
		col = mix(col, stripe * 0.75, 0.9 * head * (y > 1.45) * smoothstep(0.012, 0.004, smile) * smoothstep(0.19, 0.14, ax))
		# Dark hair hangs over the brow, and the face is darker round its edge.
		brow = z4.strokes(P, N, z4.comb(region, P, (0, 1.6, 1.45)), 0.2, 0.05)
		col = mix(col, base * 0.95, head * smoothstep(1.72, 1.78, z + 0.05 * brow))
		col = mix(col, face_c * 0.78, 0.5 * head * smoothstep(0.02, 0.11, np.abs(z - 1.5) - 0.1) * smoothstep(0.18, 0.3, ax))
		col = z4.fur(col, P, N, z4.comb(region, P, (0, 1.68, 1.45), (0, -0.5, -1.0)), 0.34, 0.34, 0.034)
		col = z4.light(col, N)
		col = np.where((region == "claw")[:, None], mix(np.tile(claw, (n, 1)), claw * 0.75, smoothstep(0.1, 0.04, z)), col)
		nose = region == "nose"
		col = np.where(nose[:, None], np.tile(rgb(52, 38, 38), (n, 1)), col)
		return mix(col, z4.WHITE, 0.4 * nose * se((-0.02, 1.755, 1.5), (0.03, 0.03, 0.016), 0.5))

	def do_idle(self, b, clip, t, f):
		super().do_idle(b, clip, t, f)
		# Slowly lets its head sink, then remembers where it was.
		nod = spline(f, [(0, 0), (26, 0), (42, -9), (47, 3), (54, 0), (72, 0)])
		R, tr = b["Head"]
		b["Head"] = (R @ Rx(nod), tr)

	def do_gallop(self, b, clip, t, f):
		if clip == "Flee":
			super().do_gallop(b, clip, t, f)
			return
		# Run: a hurried crawl on crossed legs, the body swinging.
		L = self.LEG
		s, c, c2 = math.sin(TAU * t), math.cos(TAU * t), math.cos(TAU * 2 * (t - 0.08))
		b["Hips"] = (Rz(9 * s) @ Ry(6 * c), V(0.06 * L * c, 0, 0.035 * L * (c2 - 1.4)))
		b["Spine"] = (Rz(-9 * s), None)
		b["Chest"] = (Rz(-7 * s) @ Ry(-10 * c), None)
		b["Neck"] = (Rz(4 * s) @ Rx(-4 + 4 * c2), None)
		b["Head"] = (Rz(4 * s) @ Rx(5 - 2 * c2), None)
		b["Jaw"] = (Rx(-8), None)

	def extras(self, b, clip, t, f):
		b["Tail1"] = (Rz(8 * math.sin(TAU * t * (4 if clip == "Struggle" else 1))), None)


SP = Sloth()

if __name__ == "__main__":
	z4.run(SP)
