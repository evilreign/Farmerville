"""Farmerville tree frog generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/treefrog.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/treefrog.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/treefrog.py --look       # quick look at /tmp/TreeFrog_look.png

Zone 4. Shares the frog's bones, mouth, tongue and hops (frog.py) but has its own
slim body: a narrow waist, long thin limbs with big round toe pads, and huge
eyes with real eyelids (zone4_common.py). About 1.25 studs tall and 2 long.

Variants (colour only): RedEye (green, blue flanks, orange feet), Blue (azure
with dark spots), Golden (yellow with dark bands), Strawberry (red, blue legs).
"""

from __future__ import annotations

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import frog  # noqa: E402
import zone4_common as z4  # noqa: E402
from frog import MOUTH_Z, SLIT_H, ell2d, slit_h, slit_sdf  # noqa: E402
from rabbit import Part, SIDES, chain_w, const_w, mix, rgb, rot_x, seg_t, smoothstep, soft_ell  # noqa: E402
from zone4_common import ball, cone, limb_top, torso_weights  # noqa: E402

GROW = 1.35 / frog.Frog.SCALE  # the hops cover this much more ground than the frog's


class TreeFrog(z4.EyedAnimal, frog.Frog):
	SPECIES = "TreeFrog"
	SQUINT_TO = (87.0, 70.0)  # held squint: the slit runs through the pupil centre
	SQUINT_ROLL = 10.0
	VARIANTS = ["RedEye", "Blue", "Golden", "Strawberry"]
	SCALE = 1.35
	VOXEL = 0.0105
	TARGET_TRIS = 2700
	TRIS_RANGE = (1500, 4500)
	SIZE_RANGE = ((1.2, 1.9), (1.6, 2.3), (1.0, 1.4))
	GRID_LO = (-1.0, -1.1, -0.03)
	GRID_HI = (1.0, 1.25, 1.3)
	CAM_K = 0.85
	LOOK_Z = 0.55
	CONTACT = {"F": (-0.04, 0.24), "B": (-0.05, 0.8)}
	GAITS = {c: dict(g, v=round(g["v"] * GROW, 2)) for c, g in frog.Frog.GAITS.items()}

	def bone_table(self):
		B = super().bone_table()
		for s, sx in SIDES.items():
			f, h = f"LegF{s}_", f"LegB{s}_"
			B[f + "Upper"] = ((sx * 0.16, 0.28, 0.4), (sx * 0.38, 0.24, 0.27), "Chest")
			B[f + "Lower"] = ((sx * 0.38, 0.24, 0.27), (sx * 0.31, 0.42, 0.05), f + "Upper")
			B[f + "Hoof"] = ((sx * 0.31, 0.42, 0.05), (sx * 0.35, 0.57, 0.012), f + "Lower")
			B[h + "Upper"] = ((sx * 0.14, -0.38, 0.32), (sx * 0.48, -0.06, 0.29), "Hips")
			B[h + "Lower"] = ((sx * 0.48, -0.06, 0.29), (sx * 0.34, -0.5, 0.075), h + "Upper")
			B[h + "Hoof"] = ((sx * 0.34, -0.5, 0.075), (sx * 0.47, 0.1, 0.015), h + "Lower")
		return self.add_lid_bones(B)

	def eyes(self):
		return {s: ((sx * 0.225, 0.47, 0.725), (sx * 0.8, 0.58, 0.14), 0.135) for s, sx in SIDES.items()}

	def build_parts(self):
		B = self.bone_table()
		old = {}
		for p in super().build_parts():
			old.setdefault(p.name, p)
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))
		tw = torso_weights(-0.3, 0.26)
		add("body", ball((0, -0.02, 0.4), (0.235, 0.42, 0.165), rot_x(20)), 0, tw, "torso")
		add("belly", ball((0, 0.08, 0.32), (0.22, 0.32, 0.15), rot_x(12)), 0.1, tw, "torso")
		add("rump", ball((0, -0.38, 0.3), (0.165, 0.19, 0.13)), 0.12, tw, "torso")
		parts += [old[n] for n in ("head", "snout", "jaw", "throat")]
		for s, sx in SIDES.items():
			add("brow" + s, ball((sx * 0.18, 0.42, 0.665), (0.15, 0.16, 0.1)), 0.05, const_w(Head=1), "head")
		parts += [old["mouth"], old["tongue"]]
		for s, sx in SIDES.items():
			f, h = f"LegF{s}_", f"LegB{s}_"
			sh, el, wr = B[f + "Upper"][0], B[f + "Upper"][1], B[f + "Lower"][1]
			add("arm" + s, cone(sh, el, 0.062, 0.042), 0.06, limb_top(sh, el, f + "Upper", "Chest", f + "Lower"), "leg")
			add("fore" + s, cone(el, wr, 0.043, 0.034), 0.025, chain_w(el, wr, f + "Lower", f + "Upper", f + "Hoof", 0.25, 0.2), "leg")
			hp, kn, ak = B[h + "Upper"][0], B[h + "Upper"][1], B[h + "Lower"][1]
			add("thigh" + s, cone(hp, kn, 0.1, 0.058), 0.06, limb_top(hp, kn, h + "Upper", "Hips", h + "Lower", 0.45), "leg")
			add("shin" + s, cone(kn, ak, 0.056, 0.04), 0.03, chain_w(kn, ak, h + "Lower", h + "Upper", h + "Hoof", 0.25, 0.12), "leg")
			hand, foot = (sx * 0.32, 0.46, 0.03), (sx * 0.425, -0.08, 0.03)
			heel = (ak[0], ak[1] + 0.01, 0.045)

			def foot_w(P, a=heel, c=foot, h=h):
				w = 0.6 * smoothstep(0.15, 0.0, seg_t(P, a, c))
				return {h + "Hoof": 1 - w, h + "Lower": w}
			add("hand" + s, ball(hand, (0.05, 0.055, 0.028)), 0.025, const_w(**{f + "Hoof": 1}), "hand")
			add("tarsus" + s, cone(heel, foot, 0.04, 0.032), 0.03, foot_w, "foot")
			for bone, c, reg, L, degs in ((f + "Hoof", hand, "hand", 0.15, (-52, -8, 36)), (h + "Hoof", foot, "foot", 0.2, (-44, -8, 28))):
				for deg in degs:
					a = math.radians(deg)
					tip = (c[0] + math.sin(a) * L * sx, c[1] + math.cos(a) * L, 0.02)
					w = const_w(**{bone: 1})
					add("toe" + s, cone(c, tip, 0.024, 0.02), 0.012, w, reg, tau=0.01)
					add("pad" + s, ball(tip, (0.044, 0.044, 0.026)), 0.012, w, "pad", tau=0.008)
		return parts

	def uv_boost(self, c):
		if self.near_eye(c):
			return 1.9
		return 1.4 if c[1] > 0.25 and c[2] > 0.45 else None

	def eye_look(self, variant):
		return {
			"RedEye": dict(iris=rgb(226, 44, 30), pupil=rgb(20, 12, 16), shape="tall", size=0.66),
			"Blue": dict(iris=rgb(250, 196, 70), pupil=rgb(16, 16, 26), shape="wide", size=0.72),
			"Golden": dict(iris=rgb(176, 84, 36), pupil=rgb(26, 16, 14), shape="wide", size=0.74),
			"Strawberry": dict(iris=rgb(60, 190, 200), pupil=rgb(18, 14, 22), shape="wide", size=0.74),
		}[variant]

	COATS = {
		# back (low, high), belly, legs, feet, mark
		"RedEye": (rgb(62, 178, 62), rgb(128, 224, 84), rgb(248, 242, 206), rgb(92, 200, 74), rgb(250, 134, 38), rgb(58, 92, 206)),
		"Blue": (rgb(38, 116, 220), rgb(84, 178, 248), rgb(176, 222, 250), rgb(30, 78, 184), rgb(24, 52, 132), rgb(18, 24, 58)),
		"Golden": (rgb(244, 176, 30), rgb(255, 218, 72), rgb(255, 240, 176), rgb(248, 190, 46), rgb(60, 42, 34), rgb(46, 34, 32)),
		"Strawberry": (rgb(212, 40, 40), rgb(248, 92, 66), rgb(252, 168, 138), rgb(48, 84, 190), rgb(36, 58, 150), rgb(72, 18, 28)),
	}

	def lid_color(self, variant):
		return self.COATS[variant][1] * 0.86

	def coat(self, parts, P, N, variant):
		low, high, belly, leg_c, foot_c, mark = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		region, _ = z4.regions(parts, P)
		se = lambda c, r, e=0.25: soft_ell(P, c, r, e)
		skin = np.isin(region, ["torso", "head", "throat"])
		col = mix(np.tile(low, (n, 1)), high, smoothstep(-0.1, 0.85, nz))
		flank = z - (0.33 + 0.16 * smoothstep(0.1, 0.45, y))
		under = smoothstep(0.04, -0.04, flank) * smoothstep(0.35, -0.25, nz)
		leg = region == "leg"
		thigh = leg * smoothstep(0.42, 0.3, ax) * (y < 0.05)
		col = np.where(leg[:, None], mix(np.tile(leg_c, (n, 1)), np.minimum(leg_c * 1.18, 1), smoothstep(0.0, 0.8, nz)), col)
		if variant == "RedEye":
			band = skin * smoothstep(0.1, 0.05, np.abs(flank)) * smoothstep(0.24, 0.12, y) * smoothstep(0.75, 0.4, nz)
			col = mix(col, belly, skin * under)
			col = mix(col, mark, 0.95 * band)
			col = mix(col, rgb(255, 222, 96), band * smoothstep(0.45, 0.75, np.sin(y * 38)))
			col = mix(col, mark, 0.7 * leg * smoothstep(0.0, -0.5, nz))
		else:
			col = mix(col, belly, 0.9 * skin * under)
			rng = random.Random({"Blue": 4, "Golden": 9, "Strawberry": 21}[variant])
			top = np.nonzero(skin & (nz > 0.25) & (y < 0.62))[0]
			if variant == "Golden":  # soft dark saddles across the back, bands on the legs
				w = np.sin(y * 13.5 + 0.9) + 0.35 * np.sin(ax * 16 + 2)
				col = mix(col, mark, skin * smoothstep(0.45, 0.62, w) * smoothstep(0.0, 0.3, nz) * smoothstep(0.62, 0.5, y))
				col = mix(col, mark, leg * smoothstep(0.35, 0.6, np.sin((ax * 1.0 + y) * 34)))
			else:
				size, count = (0.06, 26) if variant == "Blue" else (0.02, 60)
				picked = [(P[top[rng.randrange(len(top))]], rng.uniform(0.7, 1.25)) for _ in range(count)]
				f = z4.spots(P, picked, size, (1.1, 1.1, 1.1))
				col = mix(col, mark, skin * smoothstep(0.0, 0.18, f))
				if variant == "Blue":
					cand = np.nonzero(leg)[0]
					f = z4.spots(P, [(P[cand[rng.randrange(len(cand))]], 1) for _ in range(26)], 0.03)
					col = mix(col, mark, 0.9 * leg * smoothstep(0.0, 0.2, f))
				else:
					col = mix(col, low, 0.8 * thigh)
		# Skin: soft mottling, and fine grain on the belly and thighs.
		wet = np.isin(region, ["torso", "head", "throat", "leg"])
		mottle = 0.6 * z4.noise(P / 0.11) + 0.4 * z4.noise(P / 0.05) - 0.5
		grain = z4.noise(P / 0.02) - 0.5
		col = col * (1 + wet * (0.34 * mottle + 0.22 * grain * smoothstep(0.35, -0.2, nz)))[:, None]
		# Lips: a soft pale line above the mouth.
		lip = smoothstep(0.02, 0.0, np.abs(z - (MOUTH_Z + SLIT_H + 0.012))) * (region == "head") * smoothstep(0.32, 0.4, y)
		col = mix(col, mix(col, rgb(255, 250, 226), 0.6), 0.55 * lip)
		mouth = (np.abs(slit_sdf(P)) < 0.007) & (np.abs(z - MOUTH_Z) < slit_h(P) + 0.004)
		inner = mix(np.tile(rgb(190, 84, 96), (n, 1)), np.tile(rgb(92, 40, 48), (n, 1)), smoothstep(0.06, 0.12, ell2d(P, (0, 0.4), (0.2, 0.17))))
		col = np.where(mouth[:, None], inner, col)
		tongue = (np.abs(self.tongue_sdf(P)) < 0.006) & (z < MOUTH_Z)
		col = np.where(tongue[:, None], np.tile(rgb(240, 124, 138), (n, 1)), col)
		for sx in (-1, 1):
			col = mix(col, col * 0.4, se((sx * 0.06, 0.73, 0.62), (0.018, 0.016, 0.014), 0.4))
		feet = np.isin(region, ["hand", "foot"])
		col = np.where(feet[:, None], np.tile(foot_c, (n, 1)), col)
		pad = {"RedEye": rgb(255, 162, 66), "Blue": rgb(120, 200, 250), "Golden": rgb(255, 214, 80), "Strawberry": rgb(96, 150, 240)}[variant]
		col = np.where((region == "pad")[:, None], np.tile(pad, (n, 1)), col)
		return z4.light(np.clip(col, 0, 1), N)


SP = TreeFrog()

if __name__ == "__main__":
	z4.run(SP)
