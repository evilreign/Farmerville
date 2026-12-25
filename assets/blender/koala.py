"""Farmerville koala generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/koala.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/koala.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/koala.py --look       # quick look at /tmp/Koala_look.png

Zone 4. Follows assets/blender/ANIMAL_SPEC.md (four-legged body plan, no tail);
eyes, eyelids and body motion come from zone4_common.py. About 2.9 studs to the
ear tips and 2.9 long: a round barrel body, a big head with a spoon nose, wide
fluffy ears and stout legs with dark claws.

Variants (colour only): Grey, Brown, Cream, Charcoal.

Graze: sniffs down for a leaf, sits up with it in both hands and nibbles.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import zone4_common as z4  # noqa: E402
from rabbit import Part, SIDES, chain_w, const_w, mix, pulse, rgb, smoothstep, soft_ell, Rx, Ry, Rz  # noqa: E402
from zone4_common import ball, cone, limb_top, torso_weights  # noqa: E402


class Koala(z4.Walker):
	SPECIES = "Koala"
	SQUINT_TO = (89.0, 70.0)  # held squint: the slit runs through the pupil centre
	SQUINT_ROLL = 10.0
	VARIANTS = ["Grey", "Brown", "Cream", "Charcoal"]
	VOXEL = 0.024
	TARGET_TRIS = 2900
	SIZE_RANGE = ((1.5, 2.4), (2.4, 3.2), (2.5, 3.1))
	GRID_LO = (-1.3, -1.3, -0.04)
	GRID_HI = (1.3, 1.85, 2.85)
	CAM_K = 1.35
	LEG = 0.95
	CONTACT = {"F": (-0.05, 0.3), "B": (-0.05, 0.36)}
	MAXANG = {"F": 45, "B": 55}
	HAND_AT = (0.16, 1.73, 1.2)
	HAND_TURN = 112
	A = dict(z4.Walker.A, roll=5.0, yaw=5.0, sway=0.05, sit=44.0, sit_drop=0.38, graze=(-13.0, -26.0, -20.0), hop=0.6, twist=8.0, pitch=10.0, sink=0.2)
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR"] + z4.Walker.LEGS
	REQUIRED_BONES = list(BONE_ORDER)
	GAITS = {
		"Walk": dict(v=1.15, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.62, "B": 0.62},
			lift={"F": 0.13, "B": 0.12}, flex={"F": 28, "B": 22}),
		"Run": dict(v=4.6, phase={"BL": 0.0, "BR": 0.05, "FL": 0.5, "FR": 0.58}, duty={"F": 0.3, "B": 0.32},
			center={"F": 0.05, "B": 0.08}, lift={"F": 0.2, "B": 0.2}, flex={"F": 45, "B": 40}),
		"Flee": dict(v=7.4, phase={"BL": 0.0, "BR": 0.05, "FL": 0.52, "FR": 0.6}, duty={"F": 0.18, "B": 0.2},
			center={"F": 0.08, "B": 0.1}, lift={"F": 0.24, "B": 0.24}, flex={"F": 60, "B": 50}),
	}

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.62, 1.05), (0, -0.1, 1.15), "Root"),
			"Spine": ((0, -0.1, 1.15), (0, 0.32, 1.18), "Hips"),
			"Chest": ((0, 0.32, 1.18), (0, 0.62, 1.3), "Spine"),
			"Neck": ((0, 0.62, 1.3), (0, 0.8, 1.5), "Chest"),
			"Head": ((0, 0.8, 1.5), (0, 1.3, 1.6), "Neck"),
			"Jaw": ((0, 1.2, 1.44), (0, 1.55, 1.38), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.42, 1.0, 2.05), (sx * 0.85, 0.98, 2.4), "Head")
			f, h = f"LegF{s}_", f"LegB{s}_"
			B[f + "Upper"] = ((sx * 0.4, 0.45, 1.0), (sx * 0.5, 0.33, 0.56), "Chest")
			B[f + "Lower"] = ((sx * 0.5, 0.33, 0.56), (sx * 0.43, 0.47, 0.13), f + "Upper")
			B[f + "Hoof"] = ((sx * 0.43, 0.47, 0.13), (sx * 0.43, 0.77, 0.06), f + "Lower")
			B[h + "Upper"] = ((sx * 0.38, -0.62, 0.92), (sx * 0.5, -0.36, 0.52), "Hips")
			B[h + "Lower"] = ((sx * 0.5, -0.36, 0.52), (sx * 0.44, -0.66, 0.14), h + "Upper")
			B[h + "Hoof"] = ((sx * 0.44, -0.66, 0.14), (sx * 0.46, -0.3, 0.06), h + "Lower")
		return self.add_lid_bones(B)

	def eyes(self):
		return {s: ((sx * 0.28, 1.468, 1.89), (sx * 0.42, 0.9, 0.08), 0.088) for s, sx in SIDES.items()}

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))
		tw = torso_weights(-0.4, 0.4)

		def head_w(P):
			jaw = smoothstep(1.52, 1.46, P[:, 2]) * smoothstep(1.2, 1.32, P[:, 1])
			neck = 0.6 * smoothstep(0.95, 0.72, P[:, 1]) * (1 - jaw)
			return {"Head": 1 - jaw - neck, "Jaw": jaw, "Neck": neck}
		add("barrel", ball((0, -0.16, 1.02), (0.6, 0.86, 0.6)), 0, tw, "torso")
		add("rump", ball((0, -0.62, 0.98), (0.57, 0.5, 0.58)), 0.2, tw, "torso")
		add("chest", ball((0, 0.4, 1.06), (0.53, 0.5, 0.55)), 0.2, tw, "torso")
		add("scruff", cone((0, 0.45, 1.22), (0, 0.92, 1.6), 0.46, 0.42), 0.18, chain_w((0, 0.45, 1.22), (0, 0.92, 1.6), "Neck", "Chest", "Head", 0.6, 0.4), "torso")
		add("skull", ball((0, 1.04, 1.8), (0.53, 0.48, 0.49)), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ball((sx * 0.28, 1.17, 1.62), (0.28, 0.31, 0.27)), 0.1, head_w, "head")
		add("muzzle", ball((0, 1.42, 1.6), (0.25, 0.21, 0.19)), 0.09, head_w, "head")
		add("chin", ball((0, 1.36, 1.44), (0.17, 0.17, 0.09)), 0.06, head_w, "head")
		add("nose", ball((0, 1.58, 1.76), (0.135, 0.1, 0.215)), 0.025, const_w(Head=1), "nose", tau=0.01)
		for s, sx in SIDES.items():
			ear = "Ear" + s

			def ear_w(P, sx=sx, ear=ear):
				w = smoothstep(0.42, 0.6, P[:, 0] * sx + 0.35 * (P[:, 2] - 2.05))
				return {ear: w, "Head": 1 - w}
			add("ear" + s, ball((sx * 0.66, 0.98, 2.22), (0.34, 0.17, 0.34)), 0.05, ear_w, "ear", tau=0.015)
			# Long hair fringing the ear, and hanging from its lower edge.
			for i in range(13):
				q = math.radians(-122 + 18 * i)
				u, w = math.cos(q), math.sin(q)
				long = (0.11 if w < 0.2 else 0.07) + 0.05 * (i * 5 % 3) / 2
				a = (sx * (0.66 + 0.26 * u), 1.0, 2.22 + 0.26 * w)
				add("tuft" + s, cone(a, (sx * (0.66 + (0.3 + long) * u), 0.98, 2.2 + (0.3 + long) * w), 0.1, 0.045), 0.05, ear_w, "ear", tau=0.015)
			# Cheek hair, swept back.
			for y, z, dy, dz in ((0.98, 1.7, -0.22, -0.08), (0.98, 1.54, -0.2, -0.12)):
				add("lock", cone((sx * 0.46, y, z), (sx * 0.55, y + dy, z + dz), 0.12, 0.05), 0.09, head_w, "head")
			f, h = f"LegF{s}_", f"LegB{s}_"
			sh, el, wr = B[f + "Upper"][0], B[f + "Upper"][1], B[f + "Lower"][1]
			add("arm" + s, cone(sh, el, 0.25, 0.19), 0.14, limb_top(sh, el, f + "Upper", "Chest", f + "Lower"), "leg")
			add("fore" + s, cone(el, wr, 0.19, 0.125), 0.06, chain_w(el, wr, f + "Lower", f + "Upper", f + "Hoof", 0.25, 0.2), "leg")
			# Shaggy elbows and the hair behind the thighs.
			add("lock", cone((sx * 0.47, el[1] - 0.06, el[2] - 0.02), (sx * 0.52, el[1] - 0.32, el[2] - 0.2), 0.12, 0.03), 0.07, chain_w(el, wr, f + "Lower", f + "Upper", f + "Hoof", 0.25, 0.2), "leg")
			add("hand" + s, ball((sx * 0.43, 0.58, 0.1), (0.17, 0.22, 0.115)), 0.06, const_w(**{f + "Hoof": 1}), "paw")
			hp, kn, ak = B[h + "Upper"][0], B[h + "Upper"][1], B[h + "Lower"][1]
			add("thigh" + s, cone(hp, kn, 0.32, 0.23), 0.14, limb_top(hp, kn, h + "Upper", "Hips", h + "Lower", 0.6), "torso")
			add("shin" + s, cone(kn, ak, 0.21, 0.13), 0.07, chain_w(kn, ak, h + "Lower", h + "Upper", h + "Hoof", 0.3, 0.2), "leg")
			add("foot" + s, ball((sx * 0.45, -0.5, 0.1), (0.18, 0.27, 0.115)), 0.06, const_w(**{h + "Hoof": 1}), "paw")
			for bone, y0, x0 in ((f + "Hoof", 0.76, 0.43), (h + "Hoof", -0.27, 0.45)):
				for d in (-0.1, 0.0, 0.1):
					a = (sx * x0 + d, y0 - 0.05, 0.1)
					add("claw" + s, cone(a, (a[0] + d * 0.3, y0 + 0.115, 0.045), 0.045, 0.016), 0.015, const_w(**{bone: 1}), "claw", tau=0.008)
		return parts

	def uv_boost(self, c):
		if self.near_eye(c):
			return 2.6
		if c[1] > 0.95 and c[2] > 1.35:
			return 1.5
		return None

	COATS = {
		# back, belly, inner ear, claws and nose
		"Grey": (rgb(150, 154, 164), rgb(238, 236, 234), rgb(226, 188, 190), rgb(52, 48, 54)),
		"Brown": (rgb(158, 116, 84), rgb(244, 226, 200), rgb(230, 176, 156), rgb(66, 44, 38)),
		"Cream": (rgb(236, 218, 186), rgb(255, 248, 234), rgb(242, 184, 172), rgb(150, 92, 86)),
		"Charcoal": (rgb(78, 80, 92), rgb(206, 206, 214), rgb(180, 140, 152), rgb(28, 26, 32)),
	}

	LID_EDGE = 0.35  # a clear dark lash line on the free edge

	def lid_color(self, variant):
		back, belly = self.COATS[variant][:2]
		if variant == "Charcoal":  # a lighter lid, so the squint reads on the dark face
			return mix(back, belly, 0.45)
		return back * 0.86

	def coat(self, parts, P, N, variant):
		back, belly, pink, dark = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		region, _ = z4.regions(parts, P)
		se = lambda c, r, e=0.25: soft_ell(P, c, r, e)
		fluff = 0.5 + 0.5 * np.sin(8 * y + 6 * ax + 4 * z) * np.sin(7 * z - 5 * y)
		col = mix(np.tile(back, (n, 1)), np.minimum(back * 1.12, 1), 0.5 * fluff)
		col = mix(col, np.minimum(back * 1.16, 1), 0.4 * smoothstep(0.4, 0.95, nz))
		torso = z4.share(parts, P, "torso")
		col = mix(col, belly, 0.95 * torso * smoothstep(0.95, 0.62, z) * smoothstep(0.15, -0.5, nz))
		# White bib from the chin down the chest, and dappled rump.
		col = mix(col, belly, 0.95 * se((0, 0.86, 1.12), (0.36, 0.36, 0.4), 0.35) * (1 - z4.share(parts, P, "leg")))
		col = mix(col, belly, 0.5 * se((0, -1.12, 0.78), (0.34, 0.22, 0.3), 0.5))
		head = region == "head"
		col = mix(col, belly, 0.85 * head * se((0, 1.4, 1.46), (0.3, 0.26, 0.17), 0.35))
		ear = region == "ear"
		inner = ear * smoothstep(0.1, 0.55, N[:, 1])
		for sx in (-1, 1):
			col = mix(col, belly, inner * se((sx * 0.72, 1.12, 2.2), (0.36, 0.3, 0.36), 0.3))
			col = mix(col, pink, 0.85 * inner * se((sx * 0.64, 1.12, 2.24), (0.19, 0.3, 0.2), 0.35))
		# Mouth line under the nose.
		mouth = head * se((0, 1.55, 1.505), (0.13, 0.12, 0.014), 0.6)
		col = mix(col, dark, 0.75 * mouth)
		flow = z4.comb(region, P, (0, 1.5, 1.72))
		col = z4.fur(col, P, N, flow, 0.2, 0.2, 0.03)
		col = z4.light(col, N)
		nose = region == "nose"
		shine = se((-0.03, 1.68, 1.86), (0.05, 0.06, 0.05), 0.5)
		col = np.where(nose[:, None], mix(np.tile(dark, (n, 1)), rgb(250, 248, 246), 0.4 * shine), col)
		for sx in (-1, 1):
			col = mix(col, dark * 0.5, nose * se((sx * 0.055, 1.66, 1.62), (0.03, 0.05, 0.03), 0.4))
		col = np.where((region == "claw")[:, None], np.tile(dark, (n, 1)), col)
		return col

	def eye_look(self, variant):
		iris = {"Grey": rgb(96, 62, 40), "Brown": rgb(74, 44, 30), "Cream": rgb(120, 78, 48), "Charcoal": rgb(196, 140, 58)}[variant]
		return dict(iris=iris, pupil=rgb(20, 15, 17), shape="tall", size=0.6)

	def extras(self, b, clip, t, f):
		wob = {"Idle": 3, "Walk": 4, "Run": 10, "Flee": 12, "Struggle": 16, "Startle": 10, "Graze": 4, "Exhausted": 3}[clip]
		beat = {"Idle": 1, "Graze": 4, "Exhausted": 6}.get(clip, 2)
		w = wob * np.sin(z4.TAU * t * beat - 0.8)
		if clip == "Startle":
			w = z4.spline(f, [(0, 0), (2, 16), (10, 12), (15, -14), (20, -18), (23, 12), (27, -4), (32, 0)])
		flick = pulse(t, 0.62, 0.04) + pulse(t, 0.68, 0.03) if clip in ("Idle", "Graze") else 0.0
		back = {"Run": 14, "Flee": 26, "Struggle": 12, "Exhausted": 16}.get(clip, 0)
		b["EarL"] = (Rz(back) @ Ry(w - 14 * flick + 0.6 * back), None)
		b["EarR"] = (Rz(-back) @ Ry(-w - 0.6 * back), None)


SP = Koala()

if __name__ == "__main__":
	z4.run(SP)
