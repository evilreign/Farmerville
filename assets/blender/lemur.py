"""Farmerville lemur generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/lemur.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/lemur.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/lemur.py --look       # quick look at /tmp/Lemur_look.png

Zone 4. Follows assets/blender/ANIMAL_SPEC.md (four-legged body plan); eyes,
eyelids and body motion come from zone4_common.py. About 2 studs at the back,
2.7 to the ears and 3.9 to the top of the tail: a slim body on long legs (the
hind ones longer), a fox-like face with big bright eyes, fluffy cheeks and a
long bushy tail held up in an S (five bones, Tail1 to Tail5).

Variants (colour only): Ringtail (grey, black-and-white rings), Ruffed (black
and white), Red (red ruffed: rust with a black face and tail), Golden (cream
and gold with an orange crown).

Graze: sniffs down for a fruit, sits up with it in both hands and nibbles.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import zone4_common as z4  # noqa: E402
from rabbit import (  # noqa: E402
	Part, SIDES, TAU, chain_w, const_w, mix, pulse, rgb, seg_t, smin, smoothstep, soft_ell, spline, Rx, Ry, Rz, _len,
)
from zone4_common import ball, cone, limb_top, path_w, torso_weights  # noqa: E402

TAIL = [(0, -0.84, 1.62), (0, -1.2, 1.8), (0, -1.46, 2.2), (0, -1.5, 2.7), (0, -1.34, 3.2), (0, -1.02, 3.56)]
TAIL_R = [0.1, 0.135, 0.165, 0.18, 0.17, 0.1]


def tail_t(P):
	"""0 at the root of the tail, 1 at its tip."""
	A = [np.asarray(p, float) for p in TAIL]
	ln = np.array([np.linalg.norm(b - a) for a, b in zip(A, A[1:])])
	at = np.concatenate([[0], np.cumsum(ln)]) / ln.sum()
	ts = np.stack([seg_t(P, a, b) for a, b in zip(A, A[1:])], 1)
	d = np.stack([_len(P - (a + ts[:, i:i + 1] * (b - a))) for i, (a, b) in enumerate(zip(A, A[1:]))], 1)
	i = np.argmin(d, 1)
	return at[i] + ts[np.arange(len(P)), i] * (at[i + 1] - at[i])


class Lemur(z4.Walker):
	SPECIES = "Lemur"
	SQUINT_TO = (89.0, 70.0)  # held squint: the slit runs through the pupil centre
	SQUINT_ROLL = 10.0
	VARIANTS = ["Ringtail", "Ruffed", "Red", "Golden"]
	VOXEL = 0.022
	TARGET_TRIS = 2900
	SIZE_RANGE = ((0.7, 1.2), (2.8, 3.6), (3.4, 4.1))
	GRID_LO = (-0.62, -1.85, -0.04)
	GRID_HI = (0.62, 1.75, 3.85)
	CAM_K = 1.6
	LOOK_Z = 1.05
	LEG = 1.35
	CONTACT = {"F": (-0.04, 0.26), "B": (-0.05, 0.46)}
	MAXANG = {"F": 50, "B": 65}
	HAND_AT = (0.07, 1.55, 1.69)
	HAND_TURN = 97
	STARTLE_AIR = 0.4
	A = dict(z4.Walker.A, roll=3.0, yaw=5.0, sway=0.03, bob=0.02, look=16.0, sit=50.0, sit_drop=0.42,
		graze=(-20.0, -42.0, -20.0), graze_drop=0.2, hop=0.75, twist=22.0, pitch=13.0, flex=14.0, rise=0.24, surge=0.18, sink=0.2)
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR"] + z4.Walker.LEGS + ["Tail1", "Tail2", "Tail3", "Tail4", "Tail5"]
	REQUIRED_BONES = list(BONE_ORDER)
	GAITS = {
		"Walk": dict(v=1.9, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.6, "B": 0.6},
			lift={"F": 0.18, "B": 0.16}, flex={"F": 35, "B": 30}),
		"Run": dict(v=7.6, phase={"BL": 0.0, "BR": 0.04, "FL": 0.5, "FR": 0.57}, duty={"F": 0.27, "B": 0.3},
			center={"F": 0.08, "B": 0.14}, lift={"F": 0.3, "B": 0.3}, flex={"F": 60, "B": 50}, trail={"B": 0.1}),
		"Flee": dict(v=12.5, phase={"BL": 0.0, "BR": 0.03, "FL": 0.54, "FR": 0.61}, duty={"F": 0.19, "B": 0.22},
			center={"F": 0.12, "B": 0.2}, lift={"F": 0.36, "B": 0.36}, flex={"F": 75, "B": 60}, trail={"B": 0.2}),
	}

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.6, 1.52), (0, -0.12, 1.58), "Root"),
			"Spine": ((0, -0.12, 1.58), (0, 0.3, 1.56), "Hips"),
			"Chest": ((0, 0.3, 1.56), (0, 0.58, 1.62), "Spine"),
			"Neck": ((0, 0.58, 1.62), (0, 0.8, 1.94), "Chest"),
			"Head": ((0, 0.8, 1.94), (0, 1.2, 2.04), "Neck"),
			"Jaw": ((0, 1.06, 1.94), (0, 1.42, 1.9), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.2, 0.86, 2.3), (sx * 0.3, 0.84, 2.56), "Head")
			f, h = f"LegF{s}_", f"LegB{s}_"
			B[f + "Upper"] = ((sx * 0.2, 0.46, 1.42), (sx * 0.27, 0.3, 0.8), "Chest")
			B[f + "Lower"] = ((sx * 0.27, 0.3, 0.8), (sx * 0.22, 0.46, 0.12), f + "Upper")
			B[f + "Hoof"] = ((sx * 0.22, 0.46, 0.12), (sx * 0.23, 0.72, 0.04), f + "Lower")
			B[h + "Upper"] = ((sx * 0.21, -0.56, 1.42), (sx * 0.31, -0.18, 0.84), "Hips")
			B[h + "Lower"] = ((sx * 0.31, -0.18, 0.84), (sx * 0.24, -0.7, 0.17), h + "Upper")
			B[h + "Hoof"] = ((sx * 0.24, -0.7, 0.17), (sx * 0.27, -0.24, 0.045), h + "Lower")
		for i in range(5):
			B[f"Tail{i + 1}"] = (TAIL[i], TAIL[i + 1], "Hips" if i == 0 else f"Tail{i}")
		return self.add_lid_bones(B)

	def eyes(self):
		return {s: ((sx * 0.165, 1.2, 2.18), (sx * 0.5, 0.85, 0.1), 0.088) for s, sx in SIDES.items()}

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))
		tw = torso_weights(-0.4, 0.36)

		def head_w(P):
			jaw = smoothstep(1.96, 1.92, P[:, 2]) * smoothstep(1.08, 1.18, P[:, 1])
			neck = 0.6 * smoothstep(0.92, 0.72, P[:, 1]) * (1 - jaw)
			return {"Head": 1 - jaw - neck, "Jaw": jaw, "Neck": neck}
		add("barrel", ball((0, -0.1, 1.54), (0.32, 0.72, 0.33)), 0, tw, "torso")
		add("rump", ball((0, -0.55, 1.5), (0.31, 0.38, 0.36)), 0.15, tw, "torso")
		add("chest", ball((0, 0.36, 1.5), (0.31, 0.38, 0.36)), 0.15, tw, "torso")
		add("neck", cone((0, 0.46, 1.6), (0, 0.86, 2.02), 0.26, 0.22), 0.14, chain_w((0, 0.46, 1.6), (0, 0.86, 2.02), "Neck", "Chest", "Head", 0.6, 0.4), "torso")
		add("skull", ball((0, 0.98, 2.16), (0.31, 0.31, 0.27)), 0.08, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ball((sx * 0.2, 0.98, 2.03), (0.17, 0.21, 0.18)), 0.07, head_w, "head")
			# Fluffy cheek tufts.
			for y, z, dx, dz in ((0.92, 2.1, 0.17, 0.03), (0.9, 1.98, 0.17, -0.07), (0.94, 1.88, 0.11, -0.13)):
				a = (sx * 0.24, y, z)
				add("ruff" + s, cone(a, (a[0] + sx * dx, y - 0.1, z + dz), 0.085, 0.028), 0.05, head_w, "ruff", tau=0.015)
		add("snout", cone((0, 1.16, 2.07), (0, 1.47, 1.995), 0.145, 0.075), 0.07, head_w, "head")
		add("chin", cone((0, 1.14, 1.94), (0, 1.37, 1.915), 0.085, 0.04), 0.035, head_w, "head")
		add("nose", ball((0, 1.535, 2.02), (0.058, 0.045, 0.045)), 0.015, const_w(Head=1), "nose", tau=0.008)
		add("tail", self.tail_sdf, 0.06, path_w(TAIL, [f"Tail{i}" for i in range(1, 6)], "Hips"), "tail")
		for s, sx in SIDES.items():
			ear = "Ear" + s

			def ear_w(P, ear=ear):
				w = smoothstep(2.32, 2.42, P[:, 2])
				return {ear: w, "Head": 1 - w}
			add("ear" + s, ball((sx * 0.25, 0.86, 2.42), (0.115, 0.07, 0.17), z4.kit.rot_y(sx * 18)), 0.035, ear_w, "ear", tau=0.012)
			f, h = f"LegF{s}_", f"LegB{s}_"
			sh, el, wr = B[f + "Upper"][0], B[f + "Upper"][1], B[f + "Lower"][1]
			add("arm" + s, cone(sh, el, 0.16, 0.105), 0.1, limb_top(sh, el, f + "Upper", "Chest", f + "Lower"), "leg")
			add("fore" + s, cone(el, wr, 0.1, 0.075), 0.04, chain_w(el, wr, f + "Lower", f + "Upper", f + "Hoof", 0.2, 0.15), "leg")
			hp, kn, ak = B[h + "Upper"][0], B[h + "Upper"][1], B[h + "Lower"][1]
			add("thigh" + s, cone(hp, kn, 0.23, 0.135), 0.1, limb_top(hp, kn, h + "Upper", "Hips", h + "Lower", 0.6), "torso")
			add("shin" + s, cone(kn, ak, 0.125, 0.08), 0.05, chain_w(kn, ak, h + "Lower", h + "Upper", h + "Hoof", 0.25, 0.15), "leg")
			heel, mid = (ak[0], ak[1] + 0.02, 0.085), (sx * 0.255, -0.42, 0.06)

			def foot_w(P, a=heel, c=mid, h=h):
				w = 0.6 * smoothstep(0.2, 0.0, seg_t(P, a, c)) * smoothstep(0.08, 0.16, P[:, 2])
				return {h + "Hoof": 1 - w, h + "Lower": w}
			add("hand" + s, ball((sx * 0.225, 0.53, 0.062), (0.085, 0.11, 0.062)), 0.04, const_w(**{f + "Hoof": 1}), "paw")
			add("foot" + s, cone(heel, mid, 0.08, 0.06), 0.04, foot_w, "paw")
			for bone, c, n_ in ((f + "Hoof", (sx * 0.225, 0.58, 0.045), 0.17), (h + "Hoof", (sx * 0.26, -0.4, 0.045), 0.19)):
				for deg in (-34, 0, 34):
					a = math.radians(deg)
					add("finger" + s, cone(c, (c[0] + math.sin(a) * n_, c[1] + math.cos(a) * n_, 0.035), 0.036, 0.034), 0.015, const_w(**{bone: 1}), "paw", tau=0.01)
		return parts

	@staticmethod
	def tail_sdf(P):
		d = None
		for i in range(5):
			v = z4.kit.sd_roundcone(P, TAIL[i], TAIL[i + 1], TAIL_R[i], TAIL_R[i + 1])
			d = v if d is None else smin(d, v, 0.05)
		return d

	def uv_boost(self, c):
		if self.near_eye(c):
			return 2.4
		if c[1] > 0.85 and c[2] > 1.8:
			return 1.7
		return None

	# back, belly and face, crown, legs, hands, muzzle, eye patch, tail (dark, light)
	COATS = {
		"Ringtail": dict(back=rgb(158, 154, 156), belly=rgb(248, 244, 238), crown=rgb(110, 106, 112), leg=rgb(176, 172, 172), hand=rgb(58, 54, 60),
			muzzle=rgb(44, 40, 46), patch=rgb(40, 36, 42), dark=rgb(40, 38, 44), light=rgb(246, 242, 236), iris=rgb(244, 146, 34)),
		"Ruffed": dict(back=rgb(246, 242, 234), belly=rgb(48, 46, 54), crown=rgb(44, 42, 50), leg=rgb(240, 236, 228), hand=rgb(42, 40, 48),
			muzzle=rgb(44, 42, 50), patch=rgb(38, 36, 44), dark=rgb(42, 40, 48), light=rgb(42, 40, 48), iris=rgb(250, 206, 60)),
		"Red": dict(back=rgb(196, 88, 40), belly=rgb(58, 38, 38), crown=rgb(202, 94, 44), leg=rgb(180, 78, 38), hand=rgb(46, 34, 36),
			muzzle=rgb(48, 36, 40), patch=rgb(44, 32, 36), dark=rgb(46, 34, 38), light=rgb(46, 34, 38), iris=rgb(250, 196, 64)),
		"Golden": dict(back=rgb(250, 226, 172), belly=rgb(255, 248, 232), crown=rgb(236, 142, 48), leg=rgb(244, 186, 98), hand=rgb(120, 78, 56),
			muzzle=rgb(92, 62, 54), patch=rgb(110, 72, 58), dark=rgb(236, 158, 70), light=rgb(252, 232, 184), iris=rgb(246, 132, 40)),
	}

	LID_EDGE = 0.35  # a clear dark lash line on the free edge

	def lid_color(self, variant):
		c = self.COATS[variant]
		lc = c["patch"] * 1.25
		if lc @ np.array([0.3, 0.59, 0.11]) < 0.3:  # dark eye patch: a lighter lid, so the squint reads on it
			lc = mix(lc, c["back"], 0.5)
		return lc

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=rgb(18, 14, 16), shape="round", size=0.46)

	def coat(self, parts, P, N, variant):
		c = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		nz = N[:, 2]
		region, name = z4.regions(parts, P)
		se = lambda o, r, e=0.25: soft_ell(P, o, r, e)
		fluff = 0.5 + 0.5 * np.sin(10 * y + 7 * np.abs(x) + 5 * z) * np.sin(9 * z - 6 * y)
		col = mix(np.tile(c["back"], (n, 1)), np.minimum(c["back"] * 1.1, 1), 0.5 * fluff)
		body = np.isin(region, ["torso"])
		col = mix(col, c["belly"], 0.95 * body * smoothstep(1.5, 1.3, z) * smoothstep(0.1, -0.5, nz))
		col = mix(col, c["belly"], 0.95 * body * se((0, 0.72, 1.55), (0.24, 0.26, 0.34), 0.35))
		if variant == "Ruffed":  # black shoulders and flanks round a white saddle
			col = mix(col, c["dark"], body * se((0, 0.36, 1.6), (0.6, 0.3, 0.6), 0.2) * smoothstep(0.62, 0.5, y))
			col = mix(col, c["dark"], body * se((0, -0.95, 1.5), (0.6, 0.34, 0.6), 0.2))
		if variant == "Red":  # the white patch on the nape
			col = mix(col, rgb(250, 238, 224), se((0, 0.56, 1.98), (0.2, 0.2, 0.2), 0.3))
		leg = region == "leg"
		col = np.where(leg[:, None], mix(np.tile(c["leg"], (n, 1)), c["back"], smoothstep(0.7, 1.1, z)), col)
		if variant in ("Ruffed", "Red"):
			col = mix(col, c["hand"], leg * smoothstep(0.5, 0.36, z))
		head = np.isin(region, ["head", "ruff"])
		face = {"Ringtail": c["belly"], "Golden": c["belly"], "Ruffed": c["dark"], "Red": c["dark"]}[variant]
		col = mix(col, face, head * smoothstep(0.86, 1.0, y))
		col = mix(col, c["crown"], head * smoothstep(2.26, 2.34, z + 0.25 * (1.1 - y)))
		ruff = {"Ringtail": rgb(250, 248, 244), "Ruffed": rgb(250, 247, 240), "Red": rgb(206, 98, 46), "Golden": rgb(252, 238, 206)}[variant]
		col = np.where((region == "ruff")[:, None], np.tile(ruff, (n, 1)), col)
		for sx in (-1, 1):
			# The dark patch, drawn down toward the cheek.
			col = mix(col, c["patch"], head * (region == "head") * se((sx * 0.185, 1.2, 2.165), (0.135, 0.17, 0.142), 0.16))
		col = mix(col, c["muzzle"], (region == "head") * smoothstep(1.27, 1.37, y))
		mouth = (region == "head") * se((0, 1.36, 1.945), (0.12, 0.13, 0.01), 0.6)
		col = mix(col, c["muzzle"] * 0.5, 0.8 * mouth)
		ear = region == "ear"
		tip = {"Ringtail": rgb(248, 244, 238), "Ruffed": rgb(248, 244, 238), "Red": c["back"], "Golden": rgb(255, 244, 220)}[variant]
		col = np.where(ear[:, None], np.tile(tip, (n, 1)), col)
		for sx in (-1, 1):
			col = mix(col, rgb(116, 86, 88), 0.9 * ear * smoothstep(0.2, 0.6, N[:, 1]) * se((sx * 0.25, 0.93, 2.42), (0.066, 0.1, 0.11), 0.3))
		tail = region == "tail"
		t = tail_t(P)
		if variant in ("Ringtail", "Golden"):
			ring = smoothstep(-0.25, 0.25, np.sin(TAU * (t * 7.5 + 0.1)))
			tc = mix(np.tile(c["light"], (n, 1)), c["dark"], ring)
			tc = mix(tc, c["dark"], smoothstep(0.93, 0.96, t))
			tc = mix(tc, c["back"], smoothstep(0.09, 0.03, t))
		else:
			tc = mix(np.tile(c["dark"], (n, 1)), c["back"], smoothstep(0.1, 0.03, t))
			if variant == "Ruffed":
				tc = mix(tc, rgb(246, 242, 234), smoothstep(0.86, 0.92, t))
		col = np.where(tail[:, None], tc, col)
		col = np.where((region == "paw")[:, None], np.tile(c["hand"], (n, 1)), col)
		flow = z4.comb(region, P, (0, 1.5, 2.02))
		flow[tail] = (0, -0.4, 1.0)
		col = z4.fur(col, P, N, flow, 0.2, 0.17, 0.026)
		col = z4.light(col, N)
		col = np.where((region == "nose")[:, None], np.tile(rgb(26, 22, 26), (n, 1)), col)
		return mix(col, z4.WHITE, 0.5 * (region == "nose") * se((-0.012, 1.565, 2.05), (0.02, 0.02, 0.014), 0.5))

	def extras(self, b, clip, t, f):
		n = 5
		# Tail: (bend per bone, swing per bone, cycles, phase lag per bone); a positive bend lays it back and down.
		bend, swing, beat, lag = {
			"Idle": (0, 5, 1, 0.12), "Walk": (0, 6, 1, 0.12), "Run": (13, 4, 1, 0.1), "Flee": (20, 5, 1, 0.1), "Graze": (3, 5, 2, 0.12),
			"Startle": (0, 0, 1, 0), "Struggle": (6, 14, 2, 0.12), "Exhausted": (17, 3, 1, 0.12),
		}[clip]
		for i in range(n):
			w = math.sin(TAU * (t * beat - lag * i))
			up = bend * (1.4 if i == 0 else 0.7) + 0.4 * swing * math.sin(TAU * (t * (2 if clip in ("Walk", "Run", "Flee") else beat) - lag * i - 0.2))
			if clip == "Startle":
				up = spline(f, [(0, 0), (3 + i * 0.5, -9), (10, -5), (14 + i * 0.6, 16), (19 + i * 0.6, -10), (24 + i * 0.6, 5), (32, 0)])
				w = spline(f, [(0, 0), (5, 0.6), (9, -0.6), (15, 0.8), (22, -0.5), (32, 0)]) * 9
			else:
				w *= swing
			b[f"Tail{i + 1}"] = (Ry(w) @ Rx(up), None)
		flick = pulse(t, 0.3, 0.04) + pulse(t, 0.37, 0.03) if clip in ("Idle", "Graze") else 0.0
		back = {"Run": 22, "Flee": 42, "Struggle": 24, "Exhausted": 30}.get(clip, 0)
		if clip == "Startle":
			back = spline(f, [(0, 0), (2, -14), (11, -10), (16, 26), (22, -8), (27, 3), (32, 0)])
		b["EarL"] = (Rx(back - 14 * flick) @ Rz(12 * flick), None)
		b["EarR"] = (Rx(back) @ Rz(5 * math.sin(TAU * t) if clip == "Idle" else 0), None)


SP = Lemur()

if __name__ == "__main__":
	z4.run(SP)
