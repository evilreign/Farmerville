"""The meerkat: a slim little digger that stands up on its hind legs to keep watch. Options in zone8_common.py.

Four coats on one mesh: Sandy, Red, Silver, Dark. About 1.3 studs at the back on all fours, 2.9 long with the
tail, 2.7 tall as a sentry. Rest pose: standing on all fours.

Clips (24 fps): Idle 144 (all fours, up like a sentry, a look round, down again), Walk 16 (a quick low trot,
1.4 studs/s), Run 12 (a bounding scurry, 6 studs/s), Graze 96 (digs with both front paws, then sniffs),
Startle 36 (leaps, lands bolt upright, looks, drops), Flee 10 (10.5 studs/s), Struggle 24 (wriggling upright,
paddling its paws), Exhausted 72 (slumped, panting), Squint 48.

Posing: turned() takes how far each bone of the trunk is turned from the rest pose in the world (pitch, yaw,
roll), so the head stays level whatever the back does.
"""

from __future__ import annotations

import math
import os

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

import zone6_common as Z
import zone8_common as Z8
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,
	sd_polyline, sd_roundcone, seg_t, smoothstep, spline, unit)

LEG_X = 0.175
# (y, z) of the joints, the ankle, and where the foot meets the ground.
FRONT = dict(top=(0.33, 0.86), joint=(0.18, 0.52), foot=(0.33, 0.13), ground=0.39)
BACK = dict(top=(-0.54, 0.88), joint=(-0.33, 0.53), foot=(-0.71, 0.14), ground=-0.57)
TAIL = [(-0.72, 1.08), (-0.92, 0.94), (-1.08, 0.75), (-1.22, 0.56), (-1.38, 0.42), (-1.6, 0.36)]
TAIL_S = (0.0, 0.33, 0.66, 1.0)
TRUNK = {"Hips": "Root", "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck", "Tail1": "Hips", "Tail2": "Tail1", "Tail3": "Tail2"}
# The sentry: pitch of each bone, and where the hips go.
UPRIGHT = dict(Hips=62, Spine=75, Chest=80, Neck=45, Head=0, Tail1=42, Tail2=30, Tail3=18)


def torso_w(P):
	y = P[:, 1]
	wh = smoothstep(0.02, -0.5, y)
	wc = smoothstep(-0.1, 0.38, y)
	return {"Hips": wh * (1 - wc), "Chest": wc, "Spine": (1 - wh) * (1 - wc)}


class Meerkat(Z8.Zone8Animal):
	SPECIES = "Meerkat"
	VARIANTS = ["Sandy", "Red", "Silver", "Dark"]
	CLIPS = {"Idle": 144, "Walk": 16, "Run": 12, "Graze": 96, "Startle": 36, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.6, exc=0.56, lift=0.13, flex=45, phase={"BL": 0.0, "FR": 0.06, "BR": 0.5, "FL": 0.56}),
		"Run": dict(duty=0.35, exc=1.05, lift=0.24, flex=70, phase={"BL": 0.0, "BR": 0.09, "FL": 0.46, "FR": 0.56}),
		"Flee": dict(duty=0.275, exc=1.2, lift=0.28, flex=80, phase={"BL": 0.0, "BR": 0.05, "FL": 0.47, "FR": 0.54}),
	}
	VOXEL = 0.0115
	TRIS = 3860
	LO, HI = (-0.62, -1.95, -0.05), (0.62, 1.5, 2.75)
	SIZE = ((0.55, 0.85), (2.75, 3.05), (1.65, 1.9))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.17, -0.12, 0.05, 0.27
	EYE = dict(r=0.037, sink=0.5, origin=(0.012, 0.975, 1.55), aim=(0.58, 0.76, 0.19), gaze=(0.66, 0.74, 0.1))
	LID = dict(open=46, low=-46, close=54, low_close=18, angry=14)
	LID_KIT = dict()  # the real lids rest in the head; LID open/low is the outline of the eye
	HEAD_LOOK = (0, -0.1, -0.06, 1.0)
	NECK = dict(at=(0, 0.55, 1.18), axis=(0, 0.6, 0.8), reach=0.8)
	SNOUT_Y, SNOUT_MAX = 1.16, 0.12
	START_AIR = 0.2

	def make_eye(self, sx):
		"""The eyes slant down towards the nose."""
		e = super().make_eye(sx)
		a = sx * math.radians(16)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 22)
		out = np.array([[0] + [spline(v, [(i, p[a]) for i, p in enumerate(TAIL)]) for a in (0, 1)] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		s = L / L[-1]
		return out, 0.028 + 0.054 * (1 - s) ** 0.9 + 0.03 * (1 - s) ** 6, s

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.2, 0), None),
			"Hips": ((0, -0.56, 0.96), (0, -0.2, 1.0), "Root"),
			"Spine": ((0, -0.2, 1.0), (0, 0.13, 1.0), "Hips"),
			"Chest": ((0, 0.13, 1.0), (0, 0.42, 1.02), "Spine"),
			"Neck": ((0, 0.42, 1.02), (0, 0.72, 1.36), "Chest"),
			"Head": ((0, 0.72, 1.36), (0, 1.15, 1.43), "Neck"),
			"Jaw": ((0, 0.95, 1.42), (0, 1.2, 1.4), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.185, 0.8, 1.5), (sx * 0.26, 0.76, 1.52), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(3):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.012):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		# A long level back, a full belly and a sturdy rump, wider behind than in front.
		add("barrel", cone((0, -0.5, 0.99), (0, 0.28, 1.0), 0.262, 0.24), 0, torso_w, "torso", 0.03)
		add("belly", ell((0, -0.16, 0.92), (0.25, 0.5, 0.275)), 0.12, torso_w, "torso", 0.03)
		add("loin", ell((0, -0.2, 1.03), (0.2, 0.5, 0.265)), 0.12, torso_w, "torso", 0.03)  # the arch of the back
		add("rump", ell((0, -0.52, 0.98), (0.265, 0.33, 0.3)), 0.12, torso_w, "torso", 0.03)
		add("chest", ell((0, 0.24, 0.975), (0.215, 0.3, 0.235), rot_x(4)), 0.12, torso_w, "torso", 0.03)
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.152, 0.3, 0.9), (0.105, 0.175, 0.22), rot_x(-16)), 0.1,
				(lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.15 + 0.45 * smoothstep(0.95, 0.65, P[:, 2])))(s), "torso", 0.03)
			add("haunch" + s, cone((sx * 0.13, -0.55, 0.93), (sx * 0.175, -0.4, 0.62), 0.205, 0.122), 0.11,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.1 + 0.75 * smoothstep(1.02, 0.66, P[:, 2])))(s), "torso", 0.03)
		na, nb = (0, 0.36, 1.03), (0, 0.76, 1.44)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = 1 - smoothstep(-0.15, 0.6, t)
			wh = 0.7 * smoothstep(0.5, 1.05, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.23, 0.158), 0.15, neck_w, "torso", 0.025)

		def head_w(P):
			j = smoothstep(1.43, 1.4, P[:, 2]) * smoothstep(0.95, 1.07, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		# One long line from the flat crown down the snout; strong cheeks and jaw running back into the neck.
		add("skull", ell((0, 0.85, 1.535), (0.2, 0.25, 0.145), rot_x(-4)), 0.07, head_w, "head")
		add("brow", cone((0, 0.94, 1.55), (0, 1.055, 1.525), 0.12, 0.08), 0.06, head_w, "head")
		for s, sx in SIDES.items():
			add("temple" + s, ell((sx * 0.098, 0.865, 1.575), (0.092, 0.19, 0.088), rot_z(sx * 10)), 0.05, head_w, "head")  # a broad flat crown
			add("cheek" + s, ell((sx * 0.112, 0.88, 1.462), (0.098, 0.17, 0.112), rot_z(sx * 18)), 0.06, head_w, "head")
			add("ruff" + s, cone((sx * 0.13, 0.84, 1.42), (sx * 0.13, 0.7, 1.36), 0.09, 0.06), 0.08, head_w, "head")
		add("snout", cone((0, 1.03, 1.478), (0, 1.25, 1.456), 0.092, 0.047), 0.05, head_w, "head")
		add("nose", ell((0, 1.289, 1.466), (0.03, 0.028, 0.025)), 0.015, const_w(Head=1), "nose")
		add("chin", cone((0, 0.94, 1.412), (0, 1.215, 1.408), 0.068, 0.029), 0.03, head_w, "head")
		for s, sx in SIDES.items():
			# A low black crescent on the side of the skull, hollow and open to the front.
			a, b = (sx * 0.185, 0.8, 1.5), (sx * 0.235, 0.77, 1.52)
			c, out_ = np.array((sx * 0.198, 0.775, 1.497)), unit((sx, 0.12, 0.12))
			up = unit(np.array([0, -0.18, 1.0]))
			back = unit((-sx * 0.05, -1, -0.18))
			arc = np.array([c + 0.034 * math.cos(q) * back + 0.07 * math.sin(q) * up + 0.03 * out_ for q in np.radians(np.linspace(-95, 120, 12))])
			rim = 0.027 * np.sin(np.linspace(0.14, 0.86, 12) * math.pi) + 0.004
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.6, seg_t(P, a, b))))(a, b, "Ear" + s)
			add("ear" + s, (lambda arc, rim: lambda P: sd_polyline(P, arc, rim)[0])(arc, rim), 0.015, w, "ear")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in TAIL_S[1:3]]
			wh = 0.7 * np.clip(1 - s / 0.14, 0, 1)
			return {"Hips": wh, "Tail1": (1 - c[0]) * (1 - wh), "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.09, tail_w, "tail", 0.02)
		for fb, L, par, r in (("F", FRONT, "Chest", (0.135, 0.088, 0.062)), ("B", BACK, "Hips", (0.17, 0.1, 0.06))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.75 * np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.07, upper_w, "leg", 0.015)
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.03, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.2), "leg", 0.015)
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.21, 0.08, P[:, 2])))(n)
				g = L["ground"]
				if fb == "F":
					add("paw" + fb + s, ell((x, g, 0.058), (0.078, 0.11, 0.062)), 0.035, w, "paw")
				else:
					add("paw" + fb + s, cone((x, L["foot"][0] + 0.02, 0.07), (x, g + 0.06, 0.052), 0.06, 0.07), 0.035, w, "paw")
				# Four toes and long digging claws, longest in front.
				reach = 0.13 if fb == "F" else 0.085
				for i, u in enumerate((-1.5, -0.5, 0.5, 1.5)):
					ty = g + (0.095 if fb == "F" else 0.13) - 0.022 * (abs(u) > 1)
					add(f"toe{fb}{s}{i}", ell((x + u * 0.036, ty, 0.038), (0.025, 0.05, 0.038)), 0.012, w, "paw")
					q = np.array([(x + u * 0.038, ty + 0.035, 0.044), (x + u * 0.041, ty + 0.04 + 0.5 * reach, 0.04), (x + u * 0.044, ty + 0.035 + reach, 0.014)])
					add(f"claw{fb}{s}{i}", (lambda q: lambda P: sd_polyline(P, q, np.array((0.016, 0.013, 0.007)))[0])(q), 0.006, const_w(**{n + "Hoof": 1}), "claw")
		return out

	def uv_scale(self, c):
		return 2.1 if c[1] > 0.68 and c[2] > 1.27 else 1.0

	# -- coat --
	COATS = {
		"Sandy": dict(coat=rgb(188, 152, 108), back=rgb(150, 119, 87), silver=rgb(228, 209, 178), under=rgb(98, 69, 48), pale=rgb(232, 212, 184), belly=rgb(200, 176, 144),
			face=rgb(206, 180, 146), crown=rgb(158, 124, 90), muzzle=rgb(104, 82, 66), band=rgb(76, 51, 36), patch=rgb(42, 30, 26), ear=rgb(36, 27, 25), tail=rgb(180, 122, 70), tip=rgb(44, 31, 27)),
		"Red": dict(coat=rgb(196, 106, 56), back=rgb(156, 74, 38), silver=rgb(240, 182, 128), under=rgb(104, 42, 24), pale=rgb(246, 220, 184), belly=rgb(214, 156, 108),
			face=rgb(234, 188, 142), crown=rgb(170, 82, 42), muzzle=rgb(132, 78, 56), band=rgb(80, 32, 21), patch=rgb(48, 25, 22), ear=rgb(42, 23, 21), tail=rgb(186, 82, 36), tip=rgb(48, 25, 22)),
		"Silver": dict(coat=rgb(152, 149, 145), back=rgb(116, 114, 112), silver=rgb(224, 222, 218), under=rgb(66, 64, 63), pale=rgb(236, 234, 230), belly=rgb(182, 179, 174),
			face=rgb(212, 209, 204), crown=rgb(124, 121, 118), muzzle=rgb(100, 97, 95), band=rgb(52, 50, 50), patch=rgb(34, 32, 33), ear=rgb(32, 30, 31), tail=rgb(134, 130, 126), tip=rgb(36, 34, 35)),
		"Dark": dict(coat=rgb(108, 80, 61), back=rgb(74, 54, 44), silver=rgb(158, 126, 98), under=rgb(42, 29, 25), pale=rgb(196, 168, 134), belly=rgb(134, 106, 84),
			face=rgb(160, 130, 100), crown=rgb(76, 55, 44), muzzle=rgb(74, 55, 47), band=rgb(32, 22, 20), patch=rgb(24, 17, 17), ear=rgb(24, 18, 18), tail=rgb(92, 60, 42), tip=rgb(24, 17, 17)),
	}
	NOSE, MOUTH, CLAW = rgb(38, 29, 29), rgb(70, 50, 44), rgb(48, 40, 38)

	def flow(self, P, N, region):
		"""Which way the fur lies: back along the body and down its sides, down the legs, out along the tail, back from the nose."""
		D = np.tile((0.0, -1.0, 0.0), (len(P), 1))
		D[:, 2] = -0.9 * smoothstep(0.9, 0.1, N[:, 2])
		limb = np.isin(region, ["leg", "paw", "claw", "torso"]) * smoothstep(0.92, 0.6, P[:, 2]) * smoothstep(0.05, 0.12, np.abs(P[:, 0]))
		D = mix(D, np.array((0, 0.15, -1.0)), limb)
		D[region == "tail"] = (0, -1, -0.45)
		h = np.isin(region, ["head", "nose", "ear"])
		D[h] = P[h] - np.array((0, 1.3, 1.47))
		D -= np.sum(D * N, 1)[:, None] * N
		return D / np.maximum(_len(D), 1e-6)[:, None]

	def hair(self, P, N, region):
		"""(short, long, crease): two sizes of hair laid along the coat, -1..1, and the soft shade of the folds, 0..1."""
		if getattr(self, "_hair", (0,))[0] != len(P):  # the same texels for every coat
			D = self.flow(P, N, region)
			face = np.isin(region, ["head", "nose", "ear"])
			short = np.where(face, Z.fur_strands(P, N, D, 0.007, 0.035), Z.fur_strands(P, N, D, 0.012, 0.08))
			long = np.where(face, Z.fur_strands(P, N, D, 0.013, 0.055), Z.fur_strands(P, N, D, 0.026, 0.15))
			self._hair = len(P), short, long, self.occlusion(P, N, (0.04, 0.1, 0.2))
		return self._hair[1:]

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		leg, torso, head, tail = np.isin(region, ["leg", "paw", "claw"]), region == "torso", region == "head", region == "tail"
		short, long, crease = self.hair(P, N, region)
		fur = np.clip(0.6 * short + 0.7 * long, -1, 1)
		zz = z + 0.03 * fur  # edges between colours follow the hair
		trunk = np.where(leg, smoothstep(0.5, 0.7, z), torso | head | tail)  # the limbs take over the colours of the trunk where they join
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
		neckline = smoothstep(0.62, 0.86, y + 0.02 * fur)  # 0 on the body, 1 on the head
		col = np.tile(C["coat"], (len(P), 1))
		# Where the long grizzled coat lies: back and sides, thinning out towards the belly.
		back = smoothstep(0.78, 1.14, zz) * smoothstep(-0.45, 0.55, nz) * trunk
		back = np.where(tail, 0.0, np.maximum(back, 0.85 * smoothstep(0.3, 0.6, y) * smoothstep(-0.35, 0.45, nz - 0.6 * N[:, 1]) * ~leg))
		col = mix(col, C["back"], 0.8 * back)
		rust = smoothstep(-0.32, -0.62, y) * smoothstep(1.12, 0.7, z) * ~tail  # warmer on the hams and down the tail
		col = mix(col, C["tail"], 0.5 * rust)
		col = np.where(tail[:, None], mix(col, C["tail"], smoothstep(0.0, 0.2, s + 0.05 * fur) * (0.85 - 0.3 * smoothstep(0.2, -0.6, nz))), col)
		# Dark bands over the lower back, broken into short dashes.
		row_at = (y + 0.1 * (1.2 - z) + 0.018 * fur + 0.01 * np.sin(7 * x + 4 * y)) / 0.09
		row = np.floor(row_at)
		across = np.arctan2(x, np.maximum(z - 0.86, 0.02)) * 0.3
		cell = across / 0.135 + 0.5 * (row % 2) + 0.35 * np.sin(4.1 * row)
		dash = np.abs(cell - np.floor(cell) - 0.5) * 2
		thick = 0.62 + 0.14 * np.sin(5.3 * np.floor(cell) + 2.1 * row)
		band = smoothstep(thick, thick - 0.4, np.abs(row_at - row - 0.5) * 2) * (0.3 + 0.7 * smoothstep(0.98, 0.7, dash))
		band = band * smoothstep(0.82, 1.06, zz) * smoothstep(-0.88, -0.72, y) * smoothstep(0.3, -0.02, y) * trunk * ~head * ~tail
		light = smoothstep(0.62, 0.95, np.abs(row_at - row - 0.5) * 2) * smoothstep(0.82, 1.06, zz) * smoothstep(0.3, -0.02, y) * trunk * ~head * ~tail
		col = mix(col, C["silver"], 0.22 * light)
		# Thin-furred belly, pale chest and throat, pale insides of the legs.
		under = smoothstep(0.9, 0.7, zz) * smoothstep(0.25, -0.5, nz) * smoothstep(-0.8, -0.6, y) * smoothstep(0.27, 0.13, ax) * (torso | leg)
		front = smoothstep(-0.1, 0.55, 0.8 * N[:, 1] - 0.6 * nz) * smoothstep(0.22, 0.09, ax + 0.03 * fur) * smoothstep(0.1, 0.35, y) * (torso | leg) * smoothstep(0.55, 0.7, z)
		col = mix(col, C["belly"], 0.9 * under)
		throat = smoothstep(0.5, 0.72, y + 0.35 * (z - 1.1))
		col = mix(col, mix(C["belly"], C["pale"], 0.35 + 0.65 * throat), 0.92 * front)
		inner = (leg | torso) * smoothstep(0.1, 0.8, -N[:, 0] * np.sign(x)) * smoothstep(0.62, 0.45, z)
		col = mix(col, C["pale"], 0.4 * leg * smoothstep(0.62, 0.36, zz))
		col = mix(col, C["pale"], 0.4 * inner)
		# The face: pale cheeks and brows, a grizzled crown that runs down between the eyes, a dusky muzzle.
		col = mix(col, C["face"], neckline * (head | torso | (region == "ear")) * smoothstep(1.3, 1.42, z + 0.4 * (y - 0.75)))
		crown = smoothstep(1.585, 1.66, zz + 0.22 * np.maximum(y - 0.95, 0) - 0.35 * np.maximum(ax - 0.09, 0) * smoothstep(0.9, 1.0, y)) * smoothstep(0.17, 0.1, ax + 0.02 * fur + 0.5 * np.maximum(y - 0.98, 0))
		crown = np.maximum(crown, smoothstep(0.86, 0.72, y) * smoothstep(1.5, 1.6, zz))
		col = mix(col, C["crown"], 0.85 * crown * (head | torso) * neckline)
		col = mix(col, C["pale"], 0.85 * head * smoothstep(1.45, 1.38, zz) * smoothstep(0.7, 0.86, y))
		col = mix(col, C["pale"], 0.55 * head * smoothstep(0.1, 0.02, np.abs(z - 1.47)) * smoothstep(0.1, 0.02, np.abs(y - 0.9)))
		col = mix(col, C["muzzle"], 0.9 * head * smoothstep(1.04, 1.17, y - 0.7 * ax + 0.5 * (z - 1.47) + 0.02 * fur) * smoothstep(1.4, 1.44, zz))
		# Grizzle: pale hair tips over a darker undercoat.
		coat = ~np.isin(region, ["nose", "claw", "ear"])
		amount = np.select([head, tail, leg], [0.35 + 0.5 * crown, 0.3 * np.ones(len(P)), 0.2 + 0.8 * back], 0.25 + 0.75 * back) * (1 - 0.6 * under) * (1 - 0.6 * front) * coat
		col = mix(col, C["under"], 0.5 * amount * smoothstep(-0.05, -0.8, fur))
		col = mix(col, C["band"], 0.66 * band)
		col = mix(col, C["silver"], 0.5 * amount * smoothstep(0.1, 0.8, fur) * (1 - 0.65 * band))
		for e in self.eyes.values():
			# The patch: narrow, slanting down towards the nose.
			q = P - (e["c"] + 0.35 * e["r"] * e["f"])
			a, b = q @ e["s"] * e["sx"], q @ e["u"]
			a = a if (e["s"] * e["sx"])[0] * e["sx"] > 0 else -a  # a runs outwards
			a = a + 0.012
			d = np.sqrt((a / np.where(a > 0, 0.085, 0.082)) ** 2 + (b / 0.056) ** 2 + (np.minimum(q @ e["f"], 0) / 0.16) ** 2) + 0.06 * fur
			rim = smoothstep(1.7, 1.25, _len(P - e["c"]) / e["r"])  # the lids and the skin they rest on
			col = mix(col, C["patch"], 0.96 * np.maximum(smoothstep(1.18, 0.8, d), rim) * head)
		col = mix(col, C["tip"], 0.95 * tail * smoothstep(0.62, 0.84, s + 0.06 * fur))
		col = col * (1 + 0.09 * fur * coat)[:, None]
		near = lambda kind, a, b: smoothstep(a, b, np.min([p.sdf(P) for p in self.PARTS if p.region == kind], 0))
		ears = near("ear", 0.024, 0.01)
		for e in SIDES.values():  # and the dark hollow inside the crescent
			ears = np.maximum(ears, smoothstep(1.15, 0.85, np.sqrt(((y - 0.785) / 0.05) ** 2 + ((z - 1.493) / 0.076) ** 2)) * (x * e > 0.12) * (head | (region == "ear")))
		col = mix(col, C["ear"], ears)
		cup = smoothstep(1.0, 0.4, np.sqrt(((y - 0.8) / 0.036) ** 2 + ((z - 1.495) / 0.05) ** 2)) * (ax > 0.12) * (head | (region == "ear"))
		col = mix(col, C["muzzle"], 0.45 * cup)
		# Nose, mouth and claws.
		col = mix(col, self.NOSE, near("nose", 0.007, 0.0))
		mz = 1.42 - 0.08 * np.maximum(1.2 - y, 0)  # nearly straight
		line = smoothstep(0.009, 0.003, np.abs(z - mz)) * smoothstep(1.06, 1.16, y) * head
		line = np.maximum(line, smoothstep(0.009, 0.003, ax) * (z < 1.455) * (z > mz) * (y > 1.2) * head)
		col = mix(col, self.MOUTH, 0.55 * line)
		col = np.where((region == "claw")[:, None], self.CLAW * (1 + 0.5 * smoothstep(0.03, 0.055, z))[:, None], col)
		shade = 0.96 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		return col * (shade * (1 - (0.42 - 0.2 * (region == "ear")) * crease))[:, None]

	def eye_look(self, variant):
		# An off-white ball round a smaller iris, set a little towards the nose: white stays in the squint's slit.
		return dict(iris=rgb(62, 38, 27), pupil=25, ring=40, iris_at=(0, 6), sclera=rgb(238, 232, 222), limbus=0.5)

	# -- skin --
	def skin(self, ob, arm):
		"""Evens out the weights round the shoulders, which turn a long way when it stands up, so that the armpits don't fold."""
		super().skin(ob, arm)
		me = ob.data
		P = np.array([v.co[:] for v in me.vertices])
		W = np.zeros((len(P), len(ob.vertex_groups)))
		for v in me.vertices:
			for g in v.groups:
				W[v.index, g.group] = g.weight
		E = np.array([e.vertices[:] for e in me.edges])
		E = np.concatenate([E, E[:, ::-1]])
		deg = np.maximum(np.bincount(E[:, 0], minlength=len(P)), 1)[:, None]
		soft = (smoothstep(0.52, 0.64, P[:, 2]) * smoothstep(1.2, 1.05, P[:, 2]) * smoothstep(-0.25, -0.05, P[:, 1]) * smoothstep(0.62, 0.5, P[:, 1]) * (self.kind == Z.BODY))[:, None]
		for _ in range(30):
			S = np.zeros_like(W)
			np.add.at(S, E[:, 0], W[E[:, 1]])
			W += 0.6 * soft * (S / deg - W)
		at = np.nonzero(soft[:, 0] > 0)[0]
		for i in at:
			top = [j for j in np.argsort(-W[i])[:4] if W[i, j] > 0.02]
			total = W[i, top].sum()
			for g in ob.vertex_groups:
				g.remove([int(i)])
			for j in top:
				ob.vertex_groups[int(j)].add([int(i)], float(W[i, j] / total), "REPLACE")

	# -- clips --
	def turned(self, b, pitch, yaw=None, roll=None, move=None):
		"""World turns of the trunk (degrees; + pitch lifts the nose and lowers the tail) -> local ones."""
		D = {"Root": Rx(0)}
		for n, par in TRUNK.items():
			D[n] = Rz((yaw or {}).get(n, 0)) @ Ry((roll or {}).get(n, 0)) @ Rx(pitch.get(n, 0))
			b[n] = (D[par].transposed() @ D[n], (move or {}).get(n))
		# The tail rests on the ground, never in it: lift it as a whole by just as much as it needs.
		tail = [n for n in TRUNK if n.startswith("Tail")]
		J = {n: [Vector(p) for p in self.B[n][:2]] for n in tail + ["Hips"]}
		base = J["Hips"][0] + ((move or {}).get("Hips") or Vector((0, 0, 0))) + D["Hips"] @ (J["Tail1"][0] - J["Hips"][0])

		def tip(lift):
			return base.z + sum((D[n] @ Rx(-lift) @ (J[n][1] - J[n][0])).z for n in tail)
		if tip(0) < 0.06:
			lo, hi = 0.0, 40.0
			for _ in range(14):
				mid = (lo + hi) / 2
				lo, hi = (mid, hi) if tip(mid) < 0.06 else (lo, mid)
			b["Tail1"] = (D["Hips"].transposed() @ D["Tail1"] @ Rx(-hi), None)
			for p, n in zip(tail, tail[1:]):
				b[n] = ((D[p] @ Rx(-hi)).transposed() @ D[n] @ Rx(-hi), None)

	@staticmethod
	def rise(clip, t, f):
		"""How far up on its hind legs it is, 0..1."""
		if clip == "Idle":
			return spline(f, [(0, 0), (12, 0), (17, -0.07), (31, 1.04), (37, 0.985), (43, 1), (76, 1), (80, 1.03), (108, 1.0), (112, 1.01), (127, 0.04), (131, -0.05), (137, 0.01), (144, 0)])
		if clip == "Startle":
			return spline(f, [(0, 0), (3, -0.12), (9, 0.85), (13, 1.05), (17, 0.96), (20, 1.0), (27, 1.0), (33, 0.06), (36, 0)])
		return 1.0 if clip == "Struggle" else 0.0

	@staticmethod
	def jump(f):
		"""How high the Startle leap carries the hips."""
		return spline(f, [(0, 0), (3, -0.16), (5, -0.1), (9, 0.36), (11, 0.4), (13, 0.32), (16, 0.0), (18, -0.13), (21, -0.01), (24, 0), (27, 0), (33, -0.05), (36, 0)])

	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		V = lambda y, z, x=0.0: Vector((x, y, z))
		q = lambda *p: spline(f, p)
		ears = lambda L, R=None: b.update(EarL=(L, None), EarR=(R or L, None))
		u = self.rise(clip, t, f)
		up = {n: v * u for n, v in UPRIGHT.items()}
		if clip == "Idle":
			br = s(6)
			look = q((0, 0), (8, 6), (16, 0), (40, 0), (46, 42), (62, 46), (70, -30), (74, -44), (92, -48), (99, 8), (106, 4), (114, 0), (144, 0))
			tilt = q((0, 0), (46, 0), (54, 7), (64, 4), (74, 0), (82, -8), (92, -4), (100, 0), (144, 0))
			nod = q((0, 0), (6, -7), (12, 1), (18, -4), (30, 7), (42, 2), (54, 5), (68, -3), (84, 6), (98, 0), (118, -5), (131, -7), (138, 1), (144, 0))
			twitch = 1.5 * s(12) * pulse(t, 0.06, 0.05)  # a sniff before it stands up
			self.turned(b, dict(up, Spine=up["Spine"] + 0.7 * br, Chest=up["Chest"] + 1.2 * br, Neck=up["Neck"] + 0.5 * nod, Head=nod + twitch,
				Tail3=up["Tail3"] - 7 * s(2) * (1 - u) ** 2),
				yaw=dict(Hips=0.03 * look, Spine=0.1 * look, Chest=0.2 * look, Neck=0.55 * look, Head=look, Tail1=0.03 * look, Tail2=4 * s(2) * (1 - u), Tail3=10 * s(2, -0.1) * (1 - u)),
				roll=dict(Head=tilt), move=dict(Hips=V(-0.05 * u, 0.05 * u), Chest=V(0, 0.006 * br)))
			ears(Ry(-16 * pulse(t, 0.4, 0.03)), Ry(16 * pulse(t, 0.62, 0.03)))
		elif clip == "Walk":
			self.turned(b, dict(Hips=1.5 * s(2, 0.1), Spine=-1 + 1.5 * s(2, 0.35), Chest=-3 + 1.5 * s(2, 0.5), Neck=-20 + 2 * s(2, 0.3), Head=-4 + 2.5 * s(2, 0.15),
				Tail1=-14, Tail2=-20 + 4 * s(2), Tail3=-30 + 7 * s(2, -0.15)),
				yaw=dict(Hips=5 * s(1, 0.05), Spine=0, Chest=-5 * s(1, 0.05), Neck=-2 * s(1), Head=0, Tail1=-3 * s(1), Tail2=-8 * s(1, -0.1), Tail3=-14 * s(1, -0.2)),
				roll=dict(Hips=3 * s(1), Chest=-3 * s(1)), move=dict(Hips=V(0, -0.07 + 0.018 * s(2, 0.05))))
			ears(Rx(3 * s(2)))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.2 if fast else 1.0
			flex = c(0.02)  # back rounded as the hind feet reach under, then stretched
			self.turned(b, dict(Hips=A * 13 * c(0.24), Spine=A * (-4 * flex + 4 * c(0.24)), Chest=A * (-16 * flex + 3 * c(0.3)) - 2, Neck=(-30 if fast else -22) - A * 7 * flex, Head=-2 - A * 5 * flex,
				Tail1=(-34 if fast else -40) - 9 * c(0.35), Tail2=(-44 if fast else -60) - 13 * c(0.45), Tail3=(-48 if fast else -78) - 18 * c(0.58)),
				yaw=dict(Tail2=5 * s(1), Tail3=9 * s(1, -0.15)),
				move=dict(Hips=V(0, -0.05 + A * 0.07 * math.cos(2 * TAU * (t - 0.42)))))
			b["Jaw"] = (Rx(-8 - 3 * s(1)) if fast else Rx(0), None)
			ears(Rx(30 + 5 * s(2)) if fast else Rx(8 + 6 * s(2)))
		elif clip == "Graze":
			dig = self.digging(f)
			beat = math.sin(TAU * f / 8) * dig
			sniff = 1 - dig
			look = q((0, 0), (54, 0), (62, 20), (70, 14), (78, -20), (86, -14), (94, 0), (96, 0))
			nose = 2.5 * math.sin(TAU * f / 6) * sniff
			raised = q((0, 0), (52, 0), (60, 1), (68, 0.5), (74, 1), (84, 0.8), (94, 0), (96, 0))
			self.turned(b, dict(Hips=-13 + 1.5 * beat, Spine=-20, Chest=-27, Neck=-84 + 10 * raised, Head=-46 + 16 * raised + nose + 3 * beat,
				Tail1=-24, Tail2=-32 + 3 * beat, Tail3=-46 + 6 * s(3)),
				yaw=dict(Hips=2 * beat, Chest=-5 * beat, Neck=0.6 * look - 2 * beat, Head=look, Tail2=5 * s(2), Tail3=12 * s(2, -0.12)),
				roll=dict(Hips=2 * beat, Chest=5 * beat), move=dict(Hips=V(-0.03, -0.02 + 0.012 * abs(beat)), Chest=V(0, -0.06)))
			ears(Rx(-10 * pulse(t, 0.64, 0.04)), Rx(-10 * pulse(t, 0.8, 0.04)))
		elif clip == "Startle":
			look = q((0, 0), (17, 0), (20, 40), (22, 38), (25, -36), (27, -34), (31, 0), (36, 0))
			self.turned(b, dict(up, Neck=up["Neck"] + q((0, 0), (3, -8), (9, 12), (18, -12), (22, 2), (36, 0)), Head=q((0, 0), (3, 6), (9, 20), (13, 14), (18, -10), (22, 4), (33, -6), (36, 0)),
				Tail1=up["Tail1"] - 28 * pulse(f / 36, 0.3, 0.2), Tail2=up["Tail2"] - 42 * pulse(f / 36, 0.3, 0.2), Tail3=up["Tail3"] - 58 * pulse(f / 36, 0.3, 0.2)),
				yaw=dict(Spine=0.1 * look, Chest=0.2 * look, Neck=0.6 * look, Head=look), move=dict(Hips=V(-0.05 * u, 0.05 * u + self.jump(f))))
			b["Jaw"] = (Rx(q((0, 0), (4, -3), (8, -20), (14, -18), (19, -3), (36, 0))), None)
			ears(Rx(q((0, 0), (4, 20), (12, 24), (20, -6), (36, 0))))
		elif clip == "Struggle":
			tw = s(1)
			self.turned(b, dict(up, Hips=54 + 5 * s(2), Spine=68 + 7 * s(2, 0.1), Chest=75 + 9 * s(2, 0.2), Neck=36 + 8 * s(2, 0.35), Head=6 + 13 * s(2, 0.45),
				Tail1=26 + 6 * s(2), Tail2=8, Tail3=-12),
				yaw=dict(Hips=9 * tw, Spine=-4 * tw, Chest=-19 * tw, Neck=22 * s(1, 0.3), Head=34 * s(1, 0.25), Tail1=-14 * tw, Tail2=-32 * s(1, -0.1), Tail3=-54 * s(1, -0.2)),
				roll=dict(Hips=7 * s(1, 0.2), Spine=-5 * s(1, 0.2), Chest=-14 * s(1, 0.2), Neck=8 * s(1, 0.1), Head=-14 * s(1, 0.25)),
				move=dict(Hips=V(-0.05, 0.03 + 0.05 * s(2), 0.03 * s(1, 0.2))))
			b["Jaw"] = (Rx(-14 - 7 * s(3)), None)
			ears(Rx(26 + 8 * s(3)))
		elif clip == "Exhausted":
			br = s(6) + 0.2 * s(12)
			sway = s(1)
			self.turned(b, dict(Hips=2, Spine=-5 + 2 * br, Chest=-8 + 2.2 * br, Neck=-62 + 3 * s(6, -0.1), Head=-20 + 3.5 * s(6, -0.18), Tail1=10, Tail2=12, Tail3=4),
				yaw=dict(Hips=1.5 * sway, Chest=-2 * sway, Neck=4 * s(1, -0.05), Head=7 * s(1, -0.12), Tail2=5 * sway, Tail3=9 * s(1, -0.1)),
				roll=dict(Hips=2.5 * sway, Spine=2 * sway, Chest=-1.5 * sway, Head=4 * s(1, -0.1)),
				move=dict(Hips=V(0, -0.24 + 0.012 * br, 0.015 * sway), Spine=V(0, 0.014 * br), Chest=V(0, -0.05 + 0.018 * br)))
			b["Jaw"] = (Rx(-15 - 5 * s(6, -0.08)), None)
			ears(Rx(16 + 3 * br))
		return b

	@staticmethod
	def digging(f):
		return spline(f, [(0, 0), (4, 1), (46, 1), (52, 0), (96, 0)])

	def leg_target(self, clip, t, f, key, leg, P):
		front, first = leg["front"], key[1] == "L"
		if clip == "Graze" and front:
			# Reach out and rake the soil back, one paw after the other.
			d = self.digging(f)
			a = TAU * (f / 8 + (0 if first else 0.5))
			F, th = self.stance(P, leg)
			lift = max(0.0, math.sin(a))
			return F + Vector((-math.copysign(0.05, F.x) * d, (0.14 + 0.15 * math.cos(a)) * d, (0.17 * lift) * d)), th + math.radians(-30 * lift + 10) * d
		if clip in ("Idle", "Startle", "Struggle") and front:
			u = self.rise(clip, t, f)
			M = P["Chest"] @ self.rig.rest["Chest"].inverted()
			sx = math.copysign(1, leg["fet"].x)
			hang = Vector((sx * 0.15, 0.0, 0.53))  # in the chest's rest frame: in front of the chest, a little below the shoulder
			pitch = -66
			if clip == "Struggle":
				a = TAU * (2 * t + (0 if first else 0.5))
				hang += Vector((sx * 0.05, 0.12 + 0.17 * math.sin(a), -0.07 + 0.1 * math.cos(a)))
				pitch = -10 + 35 * math.sin(a)
			elif clip == "Startle":
				fling = pulse(f / 36, 0.29, 0.17)
				hang += Vector((sx * 0.1, 0.22, -0.14)) * fling
				pitch += 45 * fling
			elif first:
				hang.z += 0.012 * math.sin(TAU * 6 * t)
			Fp, thp = self.stance(P, leg)
			w = float(smoothstep(0.03, 0.62, u))
			F = Fp.lerp(M @ hang, w)
			F.z = max(F.z, leg["fet"].z)
			return F, thp + (math.radians(pitch) - thp) * w
		if clip == "Startle":
			# Pushes off its toes, dangles its feet, and lands on flat ones.
			F, th = self.stance(P, leg)
			h = max(0.0, self.jump(f) - 0.03)
			w = float(smoothstep(0, 0.2, h))
			return self.clear(leg, F.lerp(leg["fet"], w) + Vector((0, 0, h)), th * (1 - w) - math.radians(20) * w)
		return None

	def solve_leg(self, basis, P, leg, F, theta):
		if leg["front"]:
			# Upright, the elbows point down and out, so that the arms lie along the chest and not inside it.
			u = max(0.0, (P["Chest"].to_3x3() @ self.rig.rest["Chest"].to_3x3().inverted() @ Vector((0, 1, 0))).z)
			out = Vector((math.copysign(0.3, leg["fet"].x), -0.35, -0.55))
			leg = dict(leg, pole=leg["pole"].lerp(out, float(smoothstep(0.15, 0.85, u))))
		super().solve_leg(basis, P, leg, F, theta)

	def clear(self, leg, F, th):
		"""Lifts a foot just enough to keep its claws out of the ground."""
		ahead, drop = (0.32 if leg["front"] else 0.41), leg["fet"].z
		low = F.z + ahead * math.sin(th) - drop * math.cos(th)
		return F + Vector((0, 0, max(0.0, -low))), th

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		swing = (t - g["phase"][leg["key"]]) % 1.0 >= g["duty"]
		return self.clear(leg, F, th) if swing else (F, th)

	def view(self, name):
		c, d = np.array((0, -0.25, 1.4)), dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35))[name]
		return Z.camera(tuple(c + unit(d) * 6.0), tuple(c), lens=42)

	def previews(self):
		super().previews()
		# Head and chest of the sentry, close up.
		Z.render_setup((1200, 900), 32)
		arm, acts = self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{self.VARIANTS[0]}.glb"), (0, 0, 0), 0)
		Z.pose_at(arm, acts["Idle"], 40)
		c = np.array((0, -0.32, 2.05))
		Z.camera(tuple(c + unit((0.62, 0.8, 0.12)) * 3.5), tuple(c), lens=60)
		Z.render(os.path.join(Z.OUT_PREV, "meerkat_close.png"))


if __name__ == "__main__":
	Z8.main(Meerkat)
