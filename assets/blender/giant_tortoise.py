"""Farmerville giant tortoise generator (Blender 5.x, run as a Python module).

    python assets/blender/giant_tortoise.py --draft            # one quick model and previews in /tmp/lagoon/GiantTortoise
    python assets/blender/giant_tortoise.py --preview          # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md and uses lagoon_kit.py (eyes, eyelids, neck, export, checks, previews) on
the engine in rabbit.py.

Size (rest pose): about 3.6 studs to the top of the shell, 5.6 long, 3.5 wide.

Mesh: a high dome with raised scutes (the seams are grooves between the cells round `scutes()`), a flared rim that
rises to a saddle over the neck, column legs with blunt nails, a long neck, a blunt beaked head, a stub of a tail.
The hide is shaded into the texture (lagoon_skin.py): loose folds round the neck, bony scales down the legs, small
plates on the head, growth rings and worn middles on the scutes.

Rig: the shared four-legged names without ears, plus Neck2 (the head's parent) and Jaw. The whole shell hangs on
Spine and Spine and Chest never turn, so it can't bend: all body motion is on Hips.

Variants: Grey, Sand (tan with a horn-coloured shell), Moss (dark shell with algae on top), Star (thin straw-coloured
rays on a dark shell).

Clips (24 fps, in place):
    Idle       72  slow breathing, the neck stretches up and looks round
    Walk       36  ponderous four-beat walk, the shell rolling from side to side
    Run        16  a determined trundle
    Graze      96  the neck reaches down to the grass, three tearing bites
    Startle    34  (not looped) head pulled in and shell dropped, a peek, then up with a stomping hop
    Flee       10  a comically fast scuttle
    Struggle   24  rocks and heaves on scrabbling legs
    Exhausted  72  belly nearly down, neck stretched out on the ground, slow breaths
    Squint     48  (lids only, lagoon_kit.py)
Ground speeds: Walk 0.9, Run 3.2, Flee 7.5 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402  (loads bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, Part, Rx, Ry, Rz, V, _len, const_w, mix, pulse, rgb, sd_ellipsoid, sd_roundcone, seg_t, smin, smoothstep,
	soft_ell, spline, surface_point)

TAU = 2 * math.pi
DOME_C = np.array([0.0, -0.35, 1.38])
DOME_R = np.array([1.5, 1.98, 2.16])
NECK_PTS = [(0, 1.0, 1.62), (0, 1.86, 1.98), (0, 2.28, 2.62)]  # Neck, Neck2, Head


def scutes():
	"""Centres of the scutes on the dome: five along the spine, four a side, a ring of small ones at the rim."""
	D = []
	for t in (62, 31, 0, -31, -62):
		D.append((0, math.sin(math.radians(t)), math.cos(math.radians(t))))
	for s in (-1, 1):
		for u in (0.66, 0.23, -0.23, -0.66):
			b, w = math.radians(50), math.sqrt(1 - u * u)
			D.append((s * math.sin(b) * w, u, math.cos(b) * w))
	big = len(D)
	for i in range(22):
		a = TAU * (i + 0.5) / 22
		D.append((math.sin(a) * 1.04, math.cos(a) * 1.04, 0.05))
	return DOME_C + np.array(D) * DOME_R, big


SCUTES, BIG = scutes()


def cells(P):
	"""(nearest scute, distance to it, distance to the seam round it)."""
	d = np.stack([_len(P - c) for c in SCUTES], 1)
	o = np.argsort(d, 1)[:, :2]
	r = np.arange(len(P))
	a, b = o[:, 0], o[:, 1]
	return a, d[r, a], (d[r, b] ** 2 - d[r, a] ** 2) / (2 * np.maximum(_len(SCUTES[a] - SCUTES[b]), 1e-6))


class GiantTortoise(L.Quad):
	SPECIES = "GiantTortoise"
	VARIANTS = ["Grey", "Sand", "Moss", "Star"]
	VOXEL = 0.042
	TARGET_TRIS = 3800
	PROTECT_FACTOR = 1.0
	GRID_LO = (-1.95, -3.0, -0.06)
	GRID_HI = (1.95, 3.35, 3.9)
	SIZE_RANGE = ((3.1, 3.8), (5.2, 6.1), (3.3, 3.9))
	CONTACT = {"F": (-0.3, 0.46), "B": (-0.3, 0.46)}
	MAXANG = {"F": 35, "B": 35}
	SHIFT_MAX = 0.15
	STARTLE_AIR = 0.12
	CLIPS = {"Idle": 72, "Walk": 36, "Run": 16, "Graze": 96, "Startle": 34, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=0.9, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.72, "B": 0.72},
			lift={"F": 0.2, "B": 0.17}, flex={"F": 28, "B": 22}),
		"Run": dict(v=3.2, phase={"BL": 0.0, "FR": 0.06, "BR": 0.5, "FL": 0.56}, duty={"F": 0.5, "B": 0.5},
			lift={"F": 0.27, "B": 0.24}, flex={"F": 45, "B": 38}),
		"Flee": dict(v=7.5, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.36, "B": 0.36},
			lift={"F": 0.36, "B": 0.32}, flex={"F": 62, "B": 55}),
	}
	VIEW = dict(size=5.6, mid=1.75, gap=0.95, eye_at=(0, 2.6, 2.72), eye_size=1.15,
		action=dict(Startle=(4, 9, 15, 19, 24), Struggle=(3, 7, 11, 15, 20), Exhausted=(0, 9, 18, 36, 54)))
	NECK = dict(at=(0, 2.0, 2.2), axis=(0, 0.55, 0.83), reach=0.55)
	WHITES = dict(sclera=(234, 232, 220), iris_r=0.74, iris_w=0.66, pupil_r=0.42)  # whites at the corners, also in the staredown squint
	LOOK = {
		"Grey": dict(WHITES, iris=(92, 62, 42), white=(58, 46, 40)),
		"Sand": dict(WHITES, iris=(126, 82, 40), white=(74, 54, 40)),
		"Moss": dict(WHITES, iris=(120, 96, 40), white=(48, 44, 36)),
		"Star": dict(WHITES, iris=(168, 112, 36), white=(50, 40, 32)),
	}
	LID = {"Grey": (112, 105, 97), "Sand": (166, 142, 110), "Moss": (90, 88, 74), "Star": (146, 124, 84)}
	SQUINT_COVER = (0.6, 0.17, 18.0)  # lagoon_kit.squint_amounts: upper lid down 60 % of the eye, lower up 17 %, tilted
	LID_TOP = {"Grey": (196, 190, 178), "Sand": (226, 212, 184), "Moss": (162, 160, 136), "Star": (224, 206, 160)}  # the upper lid where it is under the skin at rest: lighter, it shows as the lid comes down
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}  # smooth lids: 336 triangles (was 360)
	LID_LIP_K = False  # no dark streaks across the lids
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Neck2", "Head", "Jaw"] + L.Quad.LEG_BONES + ["Tail1", "Tail2"]

	# -- anatomy --
	LEGS = {
		"F": dict(top=(0.8, 0.72, 1.35), knee=(1.16, 0.6, 0.82), ankle=(1.1, 0.92, 0.26), par="Chest"),
		"B": dict(top=(0.78, -1.3, 1.35), knee=(1.12, -1.1, 0.82), ankle=(1.04, -1.42, 0.26), par="Hips"),
	}

	def bones(self):
		n = NECK_PTS
		B = {
			"Root": ((0, 0, 0), (0, 0.5, 0), None),
			"Hips": ((0, -1.35, 1.5), (0, -0.6, 1.55), "Root"),
			"Spine": ((0, -0.6, 1.55), (0, 0.4, 1.58), "Hips"),
			"Chest": ((0, 0.4, 1.58), n[0], "Spine"),
			"Neck": (n[0], n[1], "Chest"),
			"Neck2": (n[1], n[2], "Neck"),
			"Head": (n[2], (0, 3.02, 2.66), "Neck2"),
			"Jaw": ((0, 2.45, 2.55), (0, 2.92, 2.52), "Head"),
			"Tail1": ((0, -2.15, 1.2), (0, -2.5, 1.0), "Hips"),
			"Tail2": ((0, -2.5, 1.0), (0, -2.75, 0.78), "Tail1"),
		}
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				side = lambda p: (sx * p[0], p[1], p[2])
				n_ = f"Leg{fb}{s}_"
				a = g["ankle"]
				B[n_ + "Upper"] = (side(g["top"]), side(g["knee"]), g["par"])
				B[n_ + "Lower"] = (side(g["knee"]), side(a), n_ + "Upper")
				B[n_ + "Hoof"] = (side(a), side((a[0], a[1] + 0.46, 0.0)), n_ + "Lower")
		return B

	@staticmethod
	def dome(P):
		_, _, seam = cells(P)
		q = P.copy()
		d = sd_ellipsoid(q, DOME_C, DOME_R)
		d = d - 0.1 * smoothstep(0.0, 0.26, seam) * smoothstep(1.35, 1.75, P[:, 2])
		return np.maximum(d, 1.22 - P[:, 2])

	@staticmethod
	def rim(P):
		"""The flared edge: a flat ring that lifts over the neck and a little over the tail, scalloped."""
		y = P[:, 1] - DOME_C[1]
		lift = 0.42 * smoothstep(1.0, 2.0, y) * smoothstep(1.15, 0.45, np.abs(P[:, 0])) + 0.1 * smoothstep(-1.4, -2.1, y)
		_, _, seam = cells(np.stack([P[:, 0], P[:, 1], np.full(len(P), 1.45)], 1))
		q = P - DOME_C - np.stack([np.zeros(len(P)), np.zeros(len(P)), lift - 0.03], 1)
		r = np.array([1.8, 2.27, 0.2])
		k0, k1 = _len(q / r), _len(q / (r * r))
		return k0 * (k0 - 1) / np.maximum(k1, 1e-9) + 0.02 * smoothstep(0.09, 0.0, seam)

	def build_parts(self):
		parts = []
		add = parts.append
		shell = const_w(Spine=1)
		add(Part("dome", self.dome, 0, shell, "shell"))
		add(Part("rim", self.rim, 0.14, shell, "rim"))
		# The saddle: the front of the shell arches open over the neck.
		add(Part("saddle", lambda P: sd_ellipsoid(P, (0, 1.85, 1.72), (0.62, 0.95, 0.66)), 0.1, None, "rim", op="sub"))
		add(Part("plastron", lambda P: sd_ellipsoid(P, (0, -0.45, 1.2), (1.3, 1.7, 0.3)), 0.05, shell, "plastron"))
		add(Part("collar", lambda P: sd_ellipsoid(P, (0, 0.62, 1.55), (0.8, 0.55, 0.62)), 0.04, shell, "skin"))
		# Neck: loose and wrinkled, thick at the base.
		n = [np.array(p, float) for p in NECK_PTS]

		def neck_sdf(P):
			d = smin(sd_roundcone(P, n[0], n[1], 0.42, 0.31), sd_roundcone(P, n[1], n[2], 0.31, 0.25), 0.12)
			s = P[:, 1] * 0.75 + P[:, 2] * 0.66
			return d - 0.016 * np.sin(s * 21 + 1.2 * np.sin(P[:, 0] * 5))

		def neck_w(P):
			a, b = seg_t(P, n[0], n[1]), seg_t(P, n[1], n[2])
			ws = smoothstep(0.5, 0.15, a)
			w2 = smoothstep(0.6, 1.0, a) * 0.5 + 0.5 * smoothstep(0.0, 0.35, b)
			wh = 0.6 * smoothstep(0.6, 1.0, b)
			w1 = np.maximum(1 - ws - w2, 0)
			return {"Spine": ws, "Neck": w1, "Neck2": w2 * (1 - wh), "Head": w2 * wh}
		add(Part("neck", neck_sdf, 0.1, neck_w, "skin", tau=0.03))

		def head_w(P):
			j = smoothstep(2.585, 2.53, P[:, 2]) * smoothstep(2.42, 2.56, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		H = lambda name, c, r, k, reg="head": add(Part(name, lambda P: sd_ellipsoid(P, c, r), k, head_w, reg))
		H("skull", (0, 2.52, 2.76), (0.31, 0.42, 0.28), 0.1)
		H("snout", (0, 2.8, 2.7), (0.235, 0.27, 0.21), 0.1)
		H("beak", (0, 2.96, 2.61), (0.13, 0.13, 0.155), 0.06)
		H("jaw", (0, 2.68, 2.52), (0.215, 0.32, 0.1), 0.05)
		for s, sx in SIDES.items():
			H("cheek" + s, (sx * 0.17, 2.45, 2.62), (0.17, 0.24, 0.16), 0.08)
		# Tail.
		t0, t1, t2 = (0, -2.05, 1.22), (0, -2.5, 1.0), (0, -2.72, 0.8)

		def tail_w(P):
			a, b = seg_t(P, t0, t1), seg_t(P, t1, t2)
			ws, w2 = smoothstep(0.5, 0.1, a), smoothstep(0.0, 0.4, b)
			return {"Spine": ws, "Tail1": np.maximum(1 - ws - w2, 0), "Tail2": w2}
		add(Part("tail", lambda P: np.minimum(sd_roundcone(P, t0, t1, 0.24, 0.15), sd_roundcone(P, t1, t2, 0.15, 0.06)), 0.05, tail_w, "skin"))
		# Column legs.
		for s, sx in SIDES.items():
			for fb, g in self.LEGS.items():
				side = lambda p: np.array([sx * p[0], p[1], p[2]])
				top, kn, an = side(g["top"]), side(g["knee"]), side(g["ankle"])
				n_ = f"Leg{fb}{s}_"

				def upper_w(P, top=top, kn=kn, n_=n_):
					t = seg_t(P, top, kn)
					ws = smoothstep(0.78, 1.14, P[:, 2]) * 0.95
					wl = 0.5 * smoothstep(0.65, 1.0, t)
					return {"Spine": ws, n_ + "Upper": (1 - ws) * (1 - wl), n_ + "Lower": (1 - ws) * wl}

				def lower_w(P, kn=kn, an=an, n_=n_):
					t = seg_t(P, kn, an)
					wu, wh = 0.5 * smoothstep(0.4, 0.0, t), smoothstep(0.42, 0.14, P[:, 2])
					return {n_ + "Upper": wu, n_ + "Lower": 1 - wu - wh, n_ + "Hoof": wh}

				def foot_w(P, n_=n_):
					h = smoothstep(0.42, 0.14, P[:, 2])
					return {n_ + "Hoof": h, n_ + "Lower": 1 - h}
				add(Part("upper" + fb + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.36, 0.36))(top, kn), 0.06, upper_w, "leg", tau=0.03))
				add(Part("lower" + fb + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.36, 0.33))(kn, an), 0.1, lower_w, "leg", tau=0.03))
				c = (an[0], an[1] + 0.05, 0.14)
				add(Part("foot" + fb + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.36, 0.4, 0.23)))(c), 0.08, foot_w, "leg", tau=0.03))
				for i, a in enumerate((-48, -16, 16, 48)):
					a = math.radians(a)
					nc = (c[0] + 0.32 * math.sin(a), c[1] + 0.36 * math.cos(a), 0.07)
					add(Part("nail", (lambda c: lambda P: sd_ellipsoid(P, c, (0.075, 0.085, 0.09)))(nc), 0.02, const_w(**{n_ + "Hoof": 1}), "nail"))
		return parts

	def weight_fix(self, P, W):
		"""The shell is one hard piece: whatever lies on it, or on the wall of the neck opening, follows Spine."""
		hole = (_len((P - np.array([0, 1.85, 1.72])) / np.array([0.62, 0.95, 0.66])) - 1) * 0.62
		shell = np.maximum(np.minimum(self.dome(P), self.rim(P)), -hole)
		n = [np.array(p, float) for p in NECK_PTS]
		neck = sd_roundcone(P, n[0], n[1], 0.42, 0.31)
		on = (np.abs(shell) < 0.09) & (np.abs(shell) < np.abs(neck)) & (P[:, 2] > 1.12) & (P[:, 1] > -2)
		on &= ~((P[:, 1] > 1.9) & (np.abs(P[:, 0]) < 0.4) & (neck < 0.06))
		for bone, w in W.items():
			w[on] = 1.0 if bone == "Spine" else 0.0
		# The skin beside that wall follows it part of the way, so the fold is spread over the neck's base.
		near = 0.7 * smoothstep(0.3, 0.04, np.abs(shell)) * smoothstep(1.9, 1.5, P[:, 1]) * (P[:, 1] > 1.0) * (np.abs(P[:, 0]) < 0.6)
		near = np.where(on, 0, near)
		total = sum(W.values())
		for bone, w in W.items():
			w *= 1 - near
			if bone == "Spine":
				w += near * total

	def protect(self, P):
		return np.maximum(0.9 * smoothstep(2.1, 2.4, P[:, 1]), 0.3 * smoothstep(0.35, 0.1, P[:, 2]))

	def uv_boost(self, c):
		if c[1] > 2.2:
			return 1.9
		return 0.8 if c[2] < 1.2 and abs(c[0]) < 0.75 else None

	def eye(self, sdf):
		d = np.array([0.84, 0.5, 0.16])
		return L.seat_eye(sdf, (0.05, 2.6, 2.8), d, 0.1, 0.42), 0.1, d

	# -- paint --
	@staticmethod
	def regions(parts, P):
		up = [p for p in parts if p.op != "sub"]
		return np.array([p.region for p in up])[np.argmin(np.stack([p.sdf(P) for p in up], 1), 1)]

	@staticmethod
	def plates(P, region):
		"""(scute, distance to its middle, distance to its seam), the seams a little uneven."""
		x, y, z = P.T
		q = np.where((region == "rim")[:, None], np.stack([x, y, np.maximum(z, 1.45)], 1), P)
		return cells(q + 0.035 * np.stack([K.noise(P, 2.5, i) for i in (1, 2, 3)], 1))

	@staticmethod
	def scales(P):
		"""Bony scales down the legs, (border, random): large in front, small behind and at the ankle."""
		front = P[:, 1] - np.where(P[:, 1] > -0.3, 0.75, -1.25)
		b1, r1, _ = K.cells(P, (4.6, 4.6, 5.4), 5, 0.75)
		b2, r2, _ = K.cells(P, 8.0, 6, 0.8)
		big = front > 0.05
		return np.where(big, b1, b2), np.where(big, r1, r2), big

	def relief(self, parts, P, N):
		x, y, z = P.T
		region = self.regions(parts, P)
		shell, leg, head = np.isin(region, ["shell", "rim"]), region == "leg", region == "head"
		skin = region == "skin"
		h = np.zeros(len(P))
		# Neck: loose folds running round it, crossed by fine wrinkles.
		s = y * 0.75 + z * 0.66 + 0.07 * K.noise(P, 3.0, 11) + 0.05 * np.abs(x)
		h -= 0.022 * skin * K.lines(s, 0.17, 0.026)
		b, _, _ = K.cells(P, (6, 10, 10), 12)
		h -= 0.008 * skin * smoothstep(0.2, 0.0, b)
		b, _, big = self.scales(P)
		h += leg * np.where(big, 0.02, 0.01) * smoothstep(0.0, 0.3, b) * smoothstep(1.3, 1.05, z)
		b, _, _ = K.cells(P, 7.0, 13, 0.7)
		h -= 0.010 * head * smoothstep(0.16, 0.0, b) * smoothstep(3.0, 2.9, y - 0.5 * (z - 2.6))
		# Scutes: uneven growth rings inside a deep seam, worn smooth in the middle.
		idx, _, seam = self.plates(P, region)
		rings = seam + 0.02 * K.noise(P, 5, 14)
		ring = (0.55 + 0.45 * K.noise(P, 1.5, 15)) * K.lines(rings, 0.062, 0.014)
		h -= shell * (0.045 * K.groove(seam, 0.022) + 0.009 * ring * smoothstep(0.52, 0.38, seam))
		return h + 0.006 * shell * K.fbm(P, 4, 2, 16)

	def paint(self, parts, P, N, variant):
		x, y, z = P.T
		nz = N[:, 2]
		region = self.regions(parts, P)
		skin_c, skin_l, shell_c, shell_l, seam_c, beak_c, nail_c, belly_c = {
			"Grey": ((124, 116, 106), (160, 151, 137), (102, 94, 84), (150, 138, 120), (46, 42, 40), (74, 66, 60), (150, 138, 118), (142, 130, 110)),
			"Sand": ((164, 140, 108), (200, 178, 144), (136, 98, 58), (196, 156, 100), (78, 52, 32), (116, 90, 62), (206, 186, 150), (206, 178, 130)),
			"Moss": ((86, 84, 70), (122, 118, 98), (66, 56, 46), (108, 94, 76), (34, 30, 27), (58, 52, 44), (138, 128, 104), (112, 104, 82)),
			"Star": ((134, 112, 74), (182, 156, 108), (50, 40, 35), (78, 62, 50), (28, 22, 21), (86, 70, 48), (190, 168, 118), (182, 150, 88)),
		}[variant]
		wob = K.fbm(P, 1.6, 3, 21)
		# Skin: weathered, dusty where it catches the light, each scale its own shade.
		col = mix(rgb(*skin_c), rgb(*skin_l), np.clip(0.5 * smoothstep(-0.3, 0.9, nz) + 0.7 * wob + 0.1, 0, 1))
		b, rnd, big = self.scales(P)
		leg = (region == "leg") * smoothstep(1.25, 1.0, z)
		col = mix(col, rgb(*skin_l), 0.5 * leg * rnd * smoothstep(0.1, 0.35, b))
		col = mix(col, rgb(*skin_c) * 0.72, 0.4 * leg * (1 - rnd) * smoothstep(0.1, 0.35, b))
		col = mix(col, rgb(*skin_c) * 0.6, 0.35 * leg * smoothstep(0.5, 0.05, z))
		head = region == "head"
		_, rnd, _ = K.cells(P, 7.0, 13, 0.7)
		col = mix(col, rgb(*skin_l), (0.6 if variant in ("Star", "Sand") else 0.35) * head * smoothstep(0.45, 0.8, rnd))
		horn = smoothstep(2.86, 2.92, y + 0.1 * wob - 0.5 * (z - 2.6)) * head
		col = mix(col, rgb(*beak_c), 0.8 * horn)
		dark = rgb(*skin_c) * 0.42
		col = np.where((np.isin(region, ["skin", "leg", "head"]))[:, None], K.shade(self, col, dark, 0.6), col)
		nail = region == "nail"
		col = mix(col, mix(rgb(*nail_c) * 0.6, rgb(*nail_c), smoothstep(0.14, 0.03, z)), nail)
		# Head: the beak's edge, a mouth line that turns down behind the hook, nostrils.
		mz = 2.565 + 0.06 * smoothstep(2.75, 2.42, y) - 0.02 * smoothstep(2.9, 3.02, y)
		mouth = smoothstep(0.03, 0.006, np.abs(z - mz)) * smoothstep(2.38, 2.48, y) * head
		col = mix(col, rgb(*skin_c) * 0.25, 0.9 * mouth)
		for sx in (-1, 1):
			col = mix(col, rgb(*beak_c) * 0.3, soft_ell(P, surface_point(parts, (sx * 0.05, 2.8, 2.73), (sx * 0.2, 1, 0.12)), (0.022, 0.035, 0.018), 0.4))
		for e in self.eyes:
			ring = np.linalg.norm(P - e.c, axis=1) / e.r
			col = mix(col, rgb(*skin_c) * 0.65, 0.55 * smoothstep(1.75, 1.15, ring) * head)
		# Shell: raised plates with growth rings, pale domes, dark seams.
		shell = np.isin(region, ["shell", "rim"])
		idx, d1, seam = self.plates(P, region)
		big = idx < BIG
		tone = (np.sin(idx * 12.9898) * 43758.5453) % 1.0
		worn = np.clip(smoothstep(0.02, 0.5, seam) + 0.5 * wob, 0, 1) * np.where(big, 1.0, 0.7)
		sc = mix(rgb(*shell_c), rgb(*shell_l), worn * (0.65 + 0.35 * tone))
		sc = mix(sc, rgb(*shell_c) * 0.7, 0.45 * smoothstep(0.1, 0.45, K.fbm(P, (3, 3, 1.2), 3, 23)))
		if variant == "Star":
			yel = rgb(214, 178, 104)
			q = P - SCUTES[idx]
			out = (SCUTES[idx] - DOME_C) / DOME_R ** 2
			out /= _len(out)[:, None]
			e1 = np.cross(out, np.array([0.0, 1.0, 0.0]) + 1e-3)
			e1 /= _len(e1)[:, None]
			e2 = np.cross(out, e1)
			a, b = np.sum(q * e1, 1), np.sum(q * e2, 1)
			rho = np.hypot(a, b)
			ray = np.where(big, np.cos(np.arctan2(b, a) * 8), np.cos(np.arctan2(b, a) * 3 + 1.5))
			wide = 0.62 + 0.22 * smoothstep(0.15, 0.7, rho) + 0.25 * wob
			star = smoothstep(wide - 0.12, wide + 0.12, ray)
			star = np.maximum(star, smoothstep(0.17, 0.1, rho) * big)
			sc = mix(sc, yel, 0.85 * star)
		if variant == "Moss":
			f = K.fbm(P, 1.5, 4, 25)
			m = smoothstep(0.05, 0.3, f + 0.55 * (z - 2.85) + 0.3 * smoothstep(0.12, 0.0, seam))
			lush = mix(rgb(74, 92, 44), rgb(122, 142, 70), np.clip(0.5 + 1.2 * K.fbm(P, 5, 2, 26), 0, 1))
			sc = mix(sc, lush, 0.85 * m)
		sc = mix(sc, rgb(*seam_c), 0.6 * smoothstep(0.04, 0.01, seam))
		sc = K.shade(self, sc, rgb(*seam_c), 0.45)
		col = mix(col, sc, shell.astype(float))
		under = (region == "plastron") | (shell & (nz < -0.35))
		pc = rgb(*belly_c) * (0.9 + 0.1 * np.sign(np.sin(y * 4.6)) * 0.5)[:, None]
		pc = mix(pc, rgb(*seam_c), 0.5 * smoothstep(0.03, 0.01, np.abs(x)))
		col = mix(col, pc, under.astype(float))
		# Shade: light from above, soft shadow under the rim and in the neck opening.
		col = col * (0.9 + 0.13 * smoothstep(-0.4, 0.9, nz))[:, None]
		e = _len((P - np.array([0, 1.85, 1.72])) / np.array([0.62, 0.95, 0.66]))
		dark = rgb(*skin_c) * 0.55
		col = mix(col, dark, 0.95 * shell * smoothstep(1.08, 1.0, e) * smoothstep(2.1, 1.6, y))
		crease = 0.8 * smoothstep(0.55, 1.0, e) * smoothstep(1.95, 1.55, y) * smoothstep(1.0, 1.3, y)
		tuck = smoothstep(0.8, 1.2, z) * np.maximum(smoothstep(1.6, 1.2, y), crease)
		col = mix(col, dark, 0.95 * tuck * ((region == "skin") | (region == "leg")))
		return np.clip(col, 0, 1)

	# -- motion: everything the shell does is on Hips --
	def motion(self, clip, t):
		return getattr(self, "m_" + clip.lower())(t)

	def m_idle(self, t):
		br = math.sin(TAU * t * 2)
		k = lambda pts: spline(t, pts, 1.0)
		up = k([(0, 0), (0.2, 0.1), (0.38, 1), (0.62, 1), (0.82, 0.1)])
		look = k([(0, 0), (0.12, -8), (0.3, -24), (0.45, -10), (0.62, 26), (0.78, 14)])
		return {
			"Hips": (Rx(0.5 * br + 0.8 * up) @ Ry(0.8 * math.sin(TAU * t)), V(0, 0, 0.022 * br)),
			"Neck": (Rz(0.35 * look) @ Rx(12 * up + 1.2 * br), V(0, 0.06 * up, 0.03 * up)),
			"Neck2": (Rz(0.35 * look) @ Rx(7 * up - 1.0 * br), V(0, 0.05 * up, 0.09 * up)),
			"Head": (Rz(0.5 * look) @ Ry(-0.12 * look) @ Rx(-15 * up + 1.5 * math.sin(TAU * t * 2 + 1)), None),
			"Jaw": (Rx(-7 * pulse(t, 0.9, 0.05)), None),
			"Tail1": (Rz(9 * math.sin(TAU * t)), None),
			"Tail2": (Rz(12 * math.sin(TAU * t - 0.8)), None),
		}

	def m_walk(self, t):
		s, c2 = math.sin(TAU * (t - 0.1)), math.cos(TAU * 2 * (t - 0.1))
		nod = math.sin(TAU * (2 * t + 0.15))
		return {
			"Hips": (Rz(2.2 * math.cos(TAU * (t + 0.05))) @ Ry(3.6 * s) @ Rx(0.9 * nod), V(0.05 * s, 0.035 * nod, -0.05 + 0.03 * c2)),
			"Neck": (Rz(-2 * s) @ Rx(-6 + 4 * nod), V(0, 0.05 * nod, 0)),
			"Neck2": (Rx(-5 - 2 * nod), None),
			"Head": (Rz(-2 * math.cos(TAU * (t + 0.05))) @ Ry(-2.6 * s) @ Rx(10 - 3 * nod), None),
			"Tail1": (Rz(10 * s), None),
			"Tail2": (Rz(13 * math.sin(TAU * (t - 0.22))), None),
		}

	def m_run(self, t):
		s, b = math.sin(TAU * (t - 0.05)), math.cos(TAU * 2 * (t - 0.3))
		return {
			"Hips": (Rz(3 * math.cos(TAU * t)) @ Ry(5 * s) @ Rx(-1 + 2 * math.sin(TAU * 2 * t)), V(0.05 * s, 0, -0.03 + 0.055 * b)),
			"Neck": (Rz(-2.5 * math.cos(TAU * t)) @ Rx(-16 + 4 * math.sin(TAU * (2 * t + 0.1))), V(0, 0.1, 0.02)),
			"Neck2": (Rx(-20 - 3 * b), V(0, 0.04, 0)),
			"Head": (Ry(-3 * s) @ Rx(33 - 2 * math.sin(TAU * (2 * t + 0.1))), None),
			"Jaw": (Rx(-3), None),
			"Tail1": (Rz(16 * s) @ Rx(-8), None),
			"Tail2": (Rz(20 * math.sin(TAU * (t - 0.2))), None),
		}

	def m_flee(self, t):
		s, b = math.sin(TAU * (t - 0.05)), math.cos(TAU * 2 * (t - 0.36))
		return {
			"Hips": (Rz(5 * math.cos(TAU * t)) @ Ry(8 * s) @ Rx(2 + 3 * math.sin(TAU * 2 * t)), V(0.07 * s, 0, 0.02 + 0.09 * b)),
			"Neck": (Rz(-4 * math.cos(TAU * t)) @ Rx(-24 + 6 * math.sin(TAU * (2 * t + 0.1))), V(0, 0.2, 0.04)),
			"Neck2": (Rx(-32 - 4 * b), V(0, 0.1, 0)),
			"Head": (Ry(-6 * s) @ Rx(52 - 5 * math.sin(TAU * (2 * t + 0.1))), None),
			"Jaw": (Rx(-15 - 5 * b), None),
			"Tail1": (Rz(24 * s) @ Rx(-24), None),
			"Tail2": (Rz(28 * math.sin(TAU * (t - 0.2))) @ Rx(-14), None),
		}

	def m_graze(self, t):
		k = lambda pts: spline(t, pts, 1.0)
		# Three bites (reach, clamp, tear up and back), then the head lifts to chew.
		tear = k([(0.0, 0), (0.05, 0), (0.11, 1), (0.2, 0.1), (0.26, 0), (0.32, 1), (0.42, 0.1), (0.48, 0), (0.55, 1), (0.62, 0.9), (0.86, 0.8), (0.94, 0.25)])
		chew = smoothstep(0.55, 0.62, t) * smoothstep(0.92, 0.84, t)
		side = k([(0, 0), (0.14, 6), (0.26, 14), (0.38, 0), (0.48, -14), (0.62, -8), (0.85, 0)])
		jaw = sum(pulse(t, c, 0.05) for c in (-0.01, 0.22, 0.44)) * 17 + chew * 8 * (0.5 + 0.5 * math.sin(TAU * t * 14))
		return {
			"Hips": (Rx(-3.5 + 0.6 * tear), V(0, 0.03 - 0.05 * tear, -0.1 + 0.02 * math.sin(TAU * t * 3))),
			"Neck": (Rz(0.7 * side) @ Rx(-44 + 9 * tear), V(0, 0.1 - 0.05 * tear, 0)),
			"Neck2": (Rz(0.5 * side) @ Rx(-37 + 11 * tear), V(0, 0.05, 0)),
			"Head": (Rz(0.3 * side) @ Ry(0.5 * side * tear) @ Rx(56 + 10 * tear * (1 - chew) - 8 * chew), None),
			"Jaw": (Rz(3 * chew * math.sin(TAU * t * 14 + 1)) @ Rx(-jaw), None),
			"Tail1": (Rz(8 * math.sin(TAU * t * 2)), None),
			"Tail2": (Rz(10 * math.sin(TAU * t * 2 - 0.8)), None),
		}

	def m_startle(self, t):
		k = lambda pts: spline(t * 34, pts)
		# In: head pulled into the shell and the shell dropped. A peek. Then up: a stomping hop, out comes the neck.
		inn = k([(0, 0), (1, -0.1), (4, 0.95), (6, 1), (11, 1), (14, 0.72), (16, 0.8), (19, 0.05), (21, -0.18), (25, 0.03), (29, 0), (34, 0)])
		rise = k([(0, 0), (1, 0.04), (4, -0.4), (5, -0.46), (7, -0.42), (14, -0.4), (16, -0.44), (19, 0.2), (20.5, 0.27), (22.5, 0.0), (24, -0.12), (27, 0.02), (30, 0), (34, 0)])
		pitch = k([(0, 0), (4, -1), (12, 0), (16, -2), (19, 6), (21, 1), (23, -4), (26, 1), (30, 0), (34, 0)])
		shake = k([(0, 0), (4, 0), (6, 1.5), (8, -1.5), (10, 1), (12, 0), (34, 0)])
		return {
			"Hips": (Ry(shake) @ Rx(pitch), V(0, 0, rise)),
			"Neck": (Rx(-6 * inn), V(0, -0.42 * inn, -0.02 * inn)),
			"Neck2": (Rx(-28 * inn), V(0, -0.55 * inn, -0.2 * inn)),
			"Head": (Rx(33 * inn), V(0, -0.22 * inn, -0.42 * inn)),
			"Jaw": (Rx(k([(0, 0), (2, -10), (4, 0), (17, 0), (20, -20), (24, -12), (28, 0), (34, 0)])), None),
			"Tail1": (Rx(k([(0, 0), (4, 30), (15, 30), (19, -30), (23, 8), (28, 0), (34, 0)])), V(0, 0.18 * max(inn, 0), 0.05 * max(inn, 0))),
		}

	def m_struggle(self, t):
		w = TAU * t
		return {
			"Hips": (Rz(6 * math.sin(w)) @ Ry(9 * math.sin(w + 0.8)) @ Rx(6 * math.sin(2 * w)), V(0.05 * math.sin(w), -0.06 + 0.1 * math.sin(2 * w + 1.8), 0.02 + 0.11 * math.sin(2 * w + 0.6))),
			"Neck": (Rz(16 * math.sin(w + 1.6)) @ Rx(8 + 12 * math.sin(2 * w + 1)), V(0, 0.08 + 0.1 * math.sin(2 * w), 0)),
			"Neck2": (Rz(12 * math.sin(w + 2.1)) @ Rx(4 - 9 * math.sin(2 * w + 1.6)), None),
			"Head": (Rz(14 * math.sin(w + 2.7)) @ Ry(-10 * math.sin(w + 2.2)) @ Rx(-4 + 10 * math.sin(2 * w + 2.4)), None),
			"Jaw": (Rx(-15 - 7 * math.sin(4 * w)), None),
			"Tail1": (Rz(28 * math.sin(2 * w)), None),
			"Tail2": (Rz(30 * math.sin(2 * w - 0.8)), None),
		}

	def m_exhausted(self, t):
		th = TAU * t * 3
		br = math.sin(th)
		drift = math.sin(TAU * t)
		return {
			"Hips": (Ry(1.2 * drift) @ Rx(-1.5 + 0.9 * br), V(0, 0.02 * drift, -0.55 + 0.045 * br)),
			"Neck": (Rz(3 * drift) @ Rx(-45.5 - 1.5 * br), V(0, 0.14, -0.02)),
			"Neck2": (Rz(4 * drift) @ Rx(-27 + 1.0 * br), V(0, 0.1, 0)),
			"Head": (Rz(4 * drift) @ Ry(3 * drift) @ Rx(73 + 1.5 * math.sin(th - 0.8)), None),
			"Jaw": (Rx(-9 - 4 * math.sin(th - 0.5)), None),
			"Tail1": (Rx(22 + 3 * br), None),
			"Tail2": (Rx(12), None),
		}

	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":  # legs slump outwards and forwards
			return SIDES[key[1]] * 0.12, 0.16 if key[0] == "F" else -0.12
		return 0.0, 0.0

	def air(self, clip, f, key):
		fb, sx = key[0], SIDES[key[1]]
		if clip == "Startle":
			h = spline(f, [(0, 0), (17, 0), (20, 1), (22.5, 0), (34, 0)])
			return 0.0, (0.1 if fb == "F" else -0.08) * h, 0.0, (-20 if fb == "F" else 22) * h
		# Struggle: each leg scrabbles twice a loop.
		u = (2 * f / 24 - {"FL": 0.0, "BR": 0.2, "FR": 0.5, "BL": 0.7}[key]) % 1.0
		if u > 0.5:
			return 0.0, 0.0, 0.0, 0.0
		s = math.sin(math.pi * u / 0.5)
		return sx * 0.08 * s, (0.3 if fb == "F" else -0.26) * math.sin(TAU * u / 0.5) * s, 0.24 * s, (-35 if fb == "F" else 28) * s


if __name__ == "__main__":
	L.run_quad(GiantTortoise())
