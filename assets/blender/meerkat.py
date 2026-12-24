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

LEG_X = 0.19
# (y, z) of the joints, the ankle, and where the foot meets the ground.
FRONT = dict(top=(0.3, 0.84), joint=(0.14, 0.5), foot=(0.29, 0.13), ground=0.35)
BACK = dict(top=(-0.46, 0.86), joint=(-0.27, 0.5), foot=(-0.62, 0.14), ground=-0.48)
TAIL = [(-0.72, 1.06), (-0.92, 1.0), (-1.08, 0.9), (-1.24, 0.8), (-1.4, 0.73), (-1.57, 0.73)]
TAIL_S = (0.0, 0.33, 0.66, 1.0)
TRUNK = {"Hips": "Root", "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck", "Tail1": "Hips", "Tail2": "Tail1", "Tail3": "Tail2"}
# The sentry: pitch of each bone, and where the hips go.
UPRIGHT = dict(Hips=62, Spine=75, Chest=80, Neck=45, Head=0, Tail1=42, Tail2=30, Tail3=18)


def torso_w(P):
	y = P[:, 1]
	wh = smoothstep(0.08, -0.4, y)
	wc = smoothstep(-0.08, 0.36, y)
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
	TRIS = 3800
	LO, HI = (-0.62, -1.95, -0.05), (0.62, 1.5, 2.75)
	SIZE = ((0.55, 0.95), (2.7, 3.15), (1.7, 2.0))
	TOE, HEEL, SHIFT_MAX, SOLE = 0.17, -0.13, 0.05, 0.24
	EYE = dict(r=0.09, sink=0.42, origin=(0.04, 0.8, 1.585), aim=(0.6, 0.78, 0.08), gaze=(0.55, 0.83, 0.08))
	LID = dict(open=58, low=-54, close=66, low_close=20, angry=17)
	NECK = dict(at=(0, 0.52, 1.16), axis=(0, 0.6, 0.8), reach=0.8)
	SNOUT_Y, SNOUT_MAX = 1.18, 0.12
	START_AIR = 0.2

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 22)
		out = np.array([[0] + [spline(v, [(i, p[a]) for i, p in enumerate(TAIL)]) for a in (0, 1)] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		s = L / L[-1]
		return out, 0.052 + 0.075 * (1 - s) ** 2.2, s

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.2, 0), None),
			"Hips": ((0, -0.48, 0.94), (0, -0.16, 0.98), "Root"),
			"Spine": ((0, -0.16, 0.98), (0, 0.14, 0.98), "Hips"),
			"Chest": ((0, 0.14, 0.98), (0, 0.4, 1.0), "Spine"),
			"Neck": ((0, 0.4, 1.0), (0, 0.64, 1.33), "Chest"),
			"Head": ((0, 0.64, 1.33), (0, 1.1, 1.4), "Neck"),
			"Jaw": ((0, 0.92, 1.4), (0, 1.16, 1.36), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.27, 0.7, 1.54), (sx * 0.38, 0.68, 1.6), "Head")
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
		add("barrel", cone((0, -0.45, 0.95), (0, 0.3, 0.93), 0.3, 0.255), 0, torso_w, "torso", 0.03)
		add("back", ell((0, -0.2, 0.99), (0.27, 0.46, 0.3)), 0.12, torso_w, "torso", 0.03)
		add("belly", ell((0, -0.12, 0.84), (0.26, 0.48, 0.26)), 0.12, torso_w, "torso", 0.03)
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.17, 0.28, 0.84), (0.125, 0.19, 0.25), rot_x(-14)), 0.1,
				(lambda s: lambda P: (lambda w: {"Chest": 1 - w, f"LegF{s}_Upper": w})(0.15 + 0.45 * smoothstep(0.95, 0.65, P[:, 2])))(s), "torso", 0.03)
			add("haunch" + s, cone((sx * 0.15, -0.47, 0.88), (sx * 0.185, -0.32, 0.6), 0.215, 0.125), 0.13,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.1 + 0.75 * smoothstep(1.0, 0.62, P[:, 2])))(s), "torso", 0.03)
		na, nb = (0, 0.38, 1.0), (0, 0.66, 1.4)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = 1 - smoothstep(-0.15, 0.6, t)
			wh = 0.7 * smoothstep(0.5, 1.05, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.235, 0.19), 0.12, neck_w, "torso", 0.025)

		def head_w(P):
			j = smoothstep(1.415, 1.375, P[:, 2]) * smoothstep(0.9, 1.0, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		add("skull", ell((0, 0.78, 1.55), (0.32, 0.33, 0.295)), 0.06, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.15, 0.86, 1.47), (0.165, 0.2, 0.165)), 0.08, head_w, "head")
		add("snout", cone((0, 0.98, 1.48), (0, 1.2, 1.425), 0.17, 0.075), 0.1, head_w, "head")
		add("nose", ell((0, 1.265, 1.44), (0.058, 0.048, 0.045)), 0.012, const_w(Head=1), "nose")
		add("chin", cone((0, 0.92, 1.38), (0, 1.13, 1.365), 0.11, 0.05), 0.03, head_w, "head")
		for s, sx in SIDES.items():
			a, b = (sx * 0.27, 0.7, 1.55), (sx * 0.35, 0.68, 1.59)
			add("ear" + s, ell((sx * 0.315, 0.69, 1.565), (0.105, 0.045, 0.105), rot_z(-sx * 22) @ rot_y(sx * 25)), 0.02,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.6, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in TAIL_S[1:3]]
			wh = 0.7 * np.clip(1 - s / 0.14, 0, 1)
			return {"Hips": wh, "Tail1": (1 - c[0]) * (1 - wh), "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.09, tail_w, "tail", 0.02)
		for fb, L, par, r in (("F", FRONT, "Chest", (0.125, 0.088, 0.066)), ("B", BACK, "Hips", (0.17, 0.115, 0.074))):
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
					add("paw" + fb + s, ell((x, g, 0.065), (0.088, 0.125, 0.075)), 0.04, w, "paw")
				else:
					add("paw" + fb + s, cone((x, -0.6, 0.08), (x, g + 0.05, 0.06), 0.068, 0.08), 0.04, w, "paw")
				for i in (-1, 0, 1):
					ty = g + (0.1 if fb == "F" else 0.125) - 0.02 * abs(i)
					add(f"toe{fb}{s}{i}", ell((x + i * 0.05, ty, 0.045), (0.034, 0.055, 0.045)), 0.015, w, "paw")
					add(f"claw{fb}{s}{i}", cone((x + i * 0.054, ty + 0.045, 0.045), (x + i * 0.058, ty + 0.095, 0.018), 0.02, 0.011), 0.008, const_w(**{n + "Hoof": 1}), "claw")
		return out

	def uv_scale(self, c):
		return 1.7 if c[1] > 0.62 and c[2] > 1.2 else 1.0

	# -- coat --
	COATS = {
		"Sandy": dict(coat=rgb(198, 158, 108), back=rgb(170, 131, 90), pale=rgb(245, 228, 196), face=rgb(238, 216, 176), band=rgb(116, 82, 58),
			patch=rgb(72, 50, 42), ear=rgb(66, 47, 42), tip=rgb(74, 52, 44), paw=rgb(212, 176, 128)),
		"Red": dict(coat=rgb(206, 112, 58), back=rgb(178, 84, 42), pale=rgb(252, 218, 172), face=rgb(246, 196, 142), band=rgb(122, 50, 32),
			patch=rgb(82, 36, 30), ear=rgb(76, 34, 30), tip=rgb(86, 36, 30), paw=rgb(214, 130, 78)),
		"Silver": dict(coat=rgb(142, 144, 151), back=rgb(110, 113, 123), pale=rgb(243, 243, 243), face=rgb(224, 225, 228), band=rgb(72, 76, 90),
			patch=rgb(54, 56, 72), ear=rgb(52, 54, 70), tip=rgb(60, 62, 80), paw=rgb(176, 178, 184)),
		"Dark": dict(coat=rgb(104, 72, 56), back=rgb(78, 53, 44), pale=rgb(240, 216, 178), face=rgb(206, 170, 128), band=rgb(48, 32, 30),
			patch=rgb(44, 30, 29), ear=rgb(42, 29, 29), tip=rgb(40, 28, 28), paw=rgb(92, 64, 52)),
	}
	NOSE, MOUTH, CLAW = rgb(48, 34, 36), rgb(84, 54, 48), rgb(66, 52, 48)

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		leg, torso, head = np.isin(region, ["leg", "paw", "claw"]), region == "torso", region == "head"
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.85 * smoothstep(0.98, 1.24, z) * smoothstep(0.1, 0.85, nz) * torso)
		# Faint bands over the lower back, fading down the sides.
		w = np.abs((((y + 0.1 * (1.2 - z)) / 0.135) % 1.0) - 0.5) * 2
		band = smoothstep(0.62, 0.2, w) * smoothstep(0.9, 1.16, z) * smoothstep(-0.72, -0.56, y) * smoothstep(0.16, 0.0, y)
		col = mix(col, C["band"], 0.5 * band * torso)
		pale = smoothstep(0.86, 0.66, z) * smoothstep(0.3, -0.5, nz) * smoothstep(0.24, 0.13, ax) * smoothstep(-0.62, -0.35, y) * (torso | (region == "leg"))
		front = smoothstep(-0.05, 0.6, 0.8 * N[:, 1] - 0.6 * nz) * smoothstep(0.19, 0.09, ax) * smoothstep(0.05, 0.3, y)
		pale = np.maximum(pale, front * (torso | (region == "leg")) * smoothstep(0.55, 0.68, z))
		pale = np.maximum(pale, 0.7 * leg * smoothstep(0.1, 0.8, -N[:, 0] * np.sign(x)) * smoothstep(0.15, 0.35, z) * smoothstep(0.64, 0.46, z))
		col = mix(col, C["pale"], 0.95 * pale)
		col = mix(col, C["paw"], (region == "paw") * 0.9)
		# The face: pale, with a darker crown and bridge.
		face = head * smoothstep(0.62, 0.86, y - 0.35 * (z - 1.5))
		crown = smoothstep(1.66, 1.78, z)
		col = mix(col, C["face"], face * (1 - 0.75 * crown))
		col = mix(col, C["pale"], head * smoothstep(1.43, 1.36, z) * smoothstep(0.75, 0.9, y))
		col = mix(col, C["coat"], 0.75 * head * smoothstep(0.075, 0.02, ax) * smoothstep(0.98, 1.08, y) * smoothstep(1.44, 1.5, z))
		for e in self.eyes.values():
			# The patch: an oval that droops outwards.
			q = P - (e["c"] + 0.35 * e["r"] * e["f"])
			a, b = q @ e["s"] * e["sx"], q @ e["u"]
			a = a if (e["s"] * e["sx"])[0] * e["sx"] > 0 else -a  # a runs outwards
			d = np.sqrt(((a - 0.012 + 0.2 * b) / 0.142) ** 2 + ((b + 0.012 + 0.35 * a) / 0.118) ** 2 + (np.minimum(q @ e["f"], 0) / 0.25) ** 2)
			rim = smoothstep(1.5, 1.2, _len(P - e["c"]) / e["r"])  # the lids and the skin they rest on
			col = mix(col, C["patch"], 0.97 * np.maximum(smoothstep(1.12, 0.86, d), rim) * head)
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
		col = mix(col, C["tip"], (region == "tail") * smoothstep(0.66, 0.8, s))
		shade = 0.95 + 0.07 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["face"] * 0.75, 0.35 * smoothstep(0.35, 0.8, N[:, 1]))
		col = np.where((region == "ear")[:, None], ec, col)
		# Nose, mouth and claws.
		col = mix(col, self.NOSE, (region == "nose").astype(float))
		mz = 1.385 + 0.9 * np.clip(1.17 - y, 0, 0.25) ** 1.7
		line = smoothstep(0.013, 0.006, np.abs(z - mz)) * smoothstep(0.97, 1.02, y) * head
		line = np.maximum(line, smoothstep(0.012, 0.005, ax) * (z < 1.42) * (z > mz) * (y > 1.15) * head)
		col = mix(col, self.MOUTH, 0.8 * line)
		return np.where((region == "claw")[:, None], self.CLAW, col)

	def eye_look(self, variant):
		return dict(iris=rgb(122, 74, 44) if variant != "Silver" else rgb(108, 82, 66), pupil=29, ring=self.IRIS, ball=rgb(26, 18, 20))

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
				roll=dict(Head=tilt), move=dict(Hips=V(-0.05 * u, -0.03 * u), Chest=V(0, 0.006 * br)))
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
				yaw=dict(Spine=0.1 * look, Chest=0.2 * look, Neck=0.6 * look, Head=look), move=dict(Hips=V(-0.05 * u, -0.03 * u + self.jump(f))))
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
			hang = Vector((sx * 0.13, 0.08, 0.53))  # in the chest's rest frame: in front of the chest, a little below the shoulder
			pitch = -52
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

	def clear(self, leg, F, th):
		"""Lifts a foot just enough to keep its claws out of the ground."""
		ahead, drop = (0.27 if leg["front"] else 0.37), leg["fet"].z
		low = F.z + ahead * math.sin(th) - drop * math.cos(th)
		return F + Vector((0, 0, max(0.0, -low))), th

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		swing = (t - g["phase"][leg["key"]]) % 1.0 >= g["duty"]
		return self.clear(leg, F, th) if swing else (F, th)

	def view(self, name):
		c, d = np.array((0, -0.25, 1.4)), dict(side=(1, 0.02, 0.1), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35))[name]
		return Z.camera(tuple(c + unit(d) * 6.0), tuple(c), lens=42)

	def sheet(self, shots, w, h, cols, out, poser):
		def rested(clip, f):
			if clip == "Squint":  # it keys the lids alone, so the rest of the body has to be put back first
				for arm in (o for o in bpy.data.objects if o.type == "ARMATURE"):
					for pb in arm.pose.bones:
						pb.matrix_basis = Matrix.Identity(4)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, rested)

	def previews(self):
		super().previews()
		# The line-up again, with the faces turned to the camera.
		Z.render_setup((1600, 640), 16)
		for i, v in enumerate(self.VARIANTS):
			self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb"), ((i - 1.5) * 2.75, 0, 0), -118)
		Z.camera((0, -13.5, 3.2), (0, 0, 0.95), lens=43)
		Z.render(os.path.join(Z.OUT_PREV, "meerkat_lineup.png"))


if __name__ == "__main__":
	Z8.main(Meerkat)
