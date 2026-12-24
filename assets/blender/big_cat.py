"""The jaguar and the tiger: one big-cat rig and set of clips, two bodies and coats.

Run jaguar.py or tiger.py (options in zone6_common.py). Lengths below are in design units, the jaguar's
studs; the tiger is the same skeleton times K with its own proportions (cheek ruff, longer tail, deeper chest).

Clips (24 fps): Idle 72, Walk 24 (a prowl: head low, shoulders rolling), Run 13 (bound), Graze 96 (crouched,
sniffing and lapping at the ground), Startle 33 (crouch, arched hop with a hiss, wary landing), Flee 11
(flat-out bound), Struggle 24 (rearing and swatting), Exhausted 72 (panting), Squint 48.
"""

from __future__ import annotations

import math
import random

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

import zone6_common as Z
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, sd_ellipsoid,
	sd_polyline, sd_roundbox, sd_roundcone, seg_t, smoothstep, spline)

LEG_X = 0.42
FRONT = dict(top=(1.02, 2.02), joint=(0.66, 1.17), foot=(0.98, 0.27), ground=1.1)
BACK = dict(top=(-1.12, 2.02), joint=(-1.66, 0.98), foot=(-1.36, 0.27), ground=-1.24)
TAIL_S = (0.0, 0.26, 0.52, 0.77, 1.0)  # where Tail1 to Tail4 start and end


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.3 - y) / 0.8, 0, 1)
	wc = np.clip((y - 0.25) / 0.7, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


class BigCat(Z.Animal):
	K = 1.0
	TIGER = False
	VOXEL = 0.028
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS0 = {
		"Walk": dict(duty=0.64, exc=1.35, lift=0.26, flex=50, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}),
		"Run": dict(duty=0.36, exc=2.0, lift=0.5, flex=80, phase={"BL": 0.0, "BR": 0.12, "FL": 0.46, "FR": 0.58}),
		"Flee": dict(duty=0.31, exc=2.3, lift=0.6, flex=95, phase={"BL": 0.0, "BR": 0.07, "FL": 0.47, "FR": 0.55}),
	}

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.45 * k
		self.LO = (-1.15 * k, -4.6 * k, -0.06)
		self.HI = (1.15 * k, 3.3 * k, 4.05 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 2.85 * k, 0.45 * k
		self.EYE = dict(r=0.125 * k, sink=0.42, origin=(0.05 * k, 2.35 * k, 3.13 * k), aim=(0.5, 0.86, 0.12), gaze=(0.42, 0.9, 0.06))
		self.NECK = dict(at=(0, 1.72 * k, 2.72 * k), axis=(0, 0.8, 0.6), reach=1.4 * k)
		super().__init__(voxel_scale)

	# -- anatomy --
	def tail(self):
		if self.TIGER:
			pts = [(-1.62, 2.42), (-2.0, 2.3), (-2.35, 1.95), (-2.6, 1.5), (-2.9, 1.12), (-3.3, 1.0), (-3.7, 1.14), (-3.95, 1.42)]
		else:
			pts = [(-1.62, 2.42), (-1.95, 2.3), (-2.25, 1.95), (-2.45, 1.5), (-2.72, 1.15), (-3.08, 1.05), (-3.4, 1.2), (-3.58, 1.45)]
		x = np.linspace(0, len(pts) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.16, 0.12, len(out)), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.1, 2.3), (0, -0.3, 2.38), "Root"),
			"Spine": ((0, -0.3, 2.38), (0, 0.55, 2.4), "Hips"),
			"Chest": ((0, 0.55, 2.4), (0, 1.3, 2.45), "Spine"),
			"Neck": ((0, 1.3, 2.45), (0, 2.0, 2.92), "Chest"),
			"Head": ((0, 2.0, 2.92), (0, 3.0, 2.95), "Neck"),
			"Jaw": ((0, 2.35, 2.74), (0, 2.9, 2.68), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.3, 2.2, 3.4), (sx * 0.42, 2.17, 3.75), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				B[n + "Upper"] = ((x, *L["top"]), (x, *L["joint"]), par)
				B[n + "Lower"] = ((x, *L["joint"]), (x, *L["foot"]), n + "Upper")
				B[n + "Hoof"] = ((x, *L["foot"]), (x, L["ground"], 0.0), n + "Lower")
		for i in range(4):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		k = self.K
		return {n: (tuple(v * k for v in h), tuple(v * k for v in t), p) for n, (h, t, p) in B.items()}

	def parts(self):
		tiger = self.TIGER
		out = []

		def add(name, sdf, k, bones, region):
			K = self.K
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=0.03))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		add("barrel", lambda P: sd_roundbox(P, (0, -0.1, 2.24), (0.55, 1.62, 0.54), 0.5), 0, torso_w, "torso")
		add("chest", ell((0, 0.9, 2.16), (0.6, 0.8, 0.72 if not tiger else 0.76)), 0.3, torso_w, "torso")
		add("belly", ell((0, -0.25, 1.98), (0.5, 1.2, 0.44)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.2, 2.28), (0.56, 0.62, 0.52)), 0.3, torso_w, "torso")
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.4, 0.98, 2.2), (0.27, 0.46, 0.62), rot_x(-14)), 0.2,
				(lambda s: lambda P: {"Chest": np.full(len(P), 0.7), f"LegF{s}_Upper": np.full(len(P), 0.3)})(s), "torso")
			add("haunch" + s, ell((sx * 0.37, -1.12, 1.92), (0.31, 0.55, 0.66), rot_x(16)), 0.22,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.25 + 0.45 * smoothstep(2.1, 1.5, P[:, 2])))(s), "torso")
		na, nb = (0, 1.25, 2.42), (0, 2.02, 2.92)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.54 if not tiger else 0.58, 0.44 if not tiger else 0.47), 0.2, neck_w, "torso")

		def head_w(P):
			j = smoothstep(2.8, 2.7, P[:, 2]) * smoothstep(2.4, 2.6, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		add("skull", ell((0, 2.28, 3.08), (0.52, 0.52, 0.46)), 0.14, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.3, 2.32, 2.88), (0.27, 0.32, 0.29)), 0.14, head_w, "head")
			if tiger:  # a ruff of fur framing the face, in three soft tufts
				for i, (y, z, r) in enumerate(((2.08, 3.0, 0.19), (2.06, 2.78, 0.19), (2.12, 2.58, 0.16))):
					add(f"ruff{s}{i}", cone((sx * 0.38, y + 0.05, z + 0.05), (sx * (0.62 - 0.05 * i), y - 0.12, z - 0.14), r, 0.06), 0.09, const_w(Head=1), "ruff")
			add("pad" + s, ell((sx * 0.12, 2.8, 2.88), (0.18, 0.22, 0.17)), 0.08, head_w, "muzzle")
		add("bridge", cone((0, 2.55, 3.06), (0, 2.86, 2.99), 0.2, 0.13), 0.12, head_w, "head")
		add("nose", ell((0, 2.98, 3.03), (0.105, 0.07, 0.07)), 0.025, const_w(Head=1), "nose")
		add("chin", ell((0, 2.72, 2.68), (0.19, 0.24, 0.12)), 0.05, head_w, "muzzle")
		for s, sx in SIDES.items():
			a, b = (sx * 0.3, 2.2, 3.38), (sx * 0.4, 2.18, 3.66)
			add("ear" + s, ell((sx * 0.36, 2.18, 3.52), (0.185, 0.075, 0.2), rot_y(sx * 20)), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.08, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.3, 0.2, 0.165)), ("B", BACK, "Hips", (0.34, 0.185, 0.15))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.15, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.06, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.25), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.34, 0.22, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g + 0.02, 0.16), (0.225, 0.3, 0.18)), 0.05, w, "paw")
				for i in (-1, 0, 1):  # toes
					add(f"toe{fb}{s}{i}", ell((x + i * 0.125, g + 0.22 - 0.03 * abs(i), 0.12), (0.085, 0.12, 0.125)), 0.03, w, "paw")
		return out

	def uv_scale(self, c):
		c = c / self.K
		if c[1] > 2.1 and c[2] > 2.4:
			return 1.7
		return 1.0

	# -- coat --
	COATS: dict[str, dict] = {}

	def rosettes(self, P, region):
		"""How dark each point is from spots (0..1) and how much of the richer rosette centre shows."""
		rng = random.Random(8)
		order = list(range(len(P)))
		rng.shuffle(order)
		inner, dark = np.zeros(len(P)), np.zeros(len(P))
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		sizes = np.where(head, 0.15, np.where(np.isin(region, ["leg", "paw"]) | (P[:, 2] < 1.55), 0.2, np.where(region == "tail", 0.24, 0.42)))
		C, G = [], []
		for i in order[:9000]:
			p, g = P[i], sizes[i]
			if region[i] in ("muzzle", "nose", "ear") or (C and (_len(np.array(C) - p) < np.maximum(np.array(G), g) * 1.0).any()):
				continue
			C.append(p)
			G.append(g)
		C, G = np.array(C), np.array(G)
		for a in range(0, len(P), 20000):
			q = P[a:a + 20000]
			D = np.linalg.norm(q[:, None] - C[None], axis=2)
			j = np.argmin(D / G, 1)
			d, g, v = D[np.arange(len(q)), j], G[j], q - C[j]
			ang = np.arctan2(v[:, 2], v[:, 1] + 0.6 * v[:, 0]) + j
			big = g > 0.3
			wob = 1 + 0.12 * np.sin(ang * 3 + j * 1.7)
			ring = smoothstep(0.075, 0.045, np.abs(d - 0.145 * wob)) * smoothstep(-0.75, -0.35, np.sin(ang * 4 + j))
			dot = smoothstep(0.3, 0.22, d / g * (1 + 0.15 * np.sin(ang * 2)))
			dark[a:a + 20000] = np.where(big, np.maximum(ring, smoothstep(0.045, 0.02, _len(v - np.array([0, 0.03, 0.02]))) * (j % 3 == 0)), dot)
			inner[a:a + 20000] = big * smoothstep(0.17, 0.13, d)
		return dark, inner

	def stripes(self, P, N, region):
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		side = np.where(x > 0, 1.0, -1.0)
		w = y * 2.45 + 0.16 * np.sin(z * 3.1 + side) + 0.1 * np.sin(z * 7 + y * 2) + 0.12 * side
		saw = np.abs((w % 1.0) - 0.5) * 2  # 0 in the middle of a stripe
		idx = np.floor(w)
		reach = 1.75 + 0.35 * np.sin(idx * 2.7 + side)  # how low each stripe comes
		up = 2.62 - 0.25 * (np.sin(idx * 1.9) > 0.3)
		thick = 0.44 * smoothstep(reach - 0.25, reach + 0.45, z) * (1 - 0.35 * smoothstep(up, up + 0.3, z))
		body = smoothstep(0.06, -0.06, saw - thick)
		fork = np.abs(((w + 0.27) % 1.0) - 0.5) * 2
		body = np.maximum(body, smoothstep(0.06, -0.06, fork - 0.2 * smoothstep(0.35, 0.0, np.abs(z - 2.1 - 0.2 * np.sin(idx * 3.3)))))
		leg = np.abs(((z * 3.0 + 0.35 * np.sin(y * 4)) % 1.0) - 0.5) * 2
		legs = smoothstep(0.06, -0.06, leg - 0.36 * smoothstep(0.15, 0.55, np.abs(N[:, 0])) * smoothstep(0.3, 0.6, z))
		pts, rad, S = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		ring = np.abs(((S[seg] * 8) % 1.0) - 0.5) * 2
		tail = np.maximum(smoothstep(0.1, -0.1, ring - 0.42), S[seg] > 0.92)
		# The face: bars over the brow and strokes sweeping back over the cheeks.
		bz = z - 0.5 * ax - 0.25 * (2.55 - y)
		brow = smoothstep(0.06, -0.06, np.abs(((bz * 7.5) % 1.0) - 0.5) * 2 - 0.44) * smoothstep(3.24, 3.32, z) * smoothstep(0.36, 0.26, ax) * smoothstep(2.05, 2.2, y)
		cz = z + 0.55 * (2.5 - y)
		cheek = smoothstep(0.06, -0.06, np.abs(((cz * 4.6) % 1.0) - 0.5) * 2 - 0.36) * smoothstep(0.38, 0.48, ax) * smoothstep(2.5, 2.38, y)
		face = np.maximum(brow, cheek)
		return np.select([np.isin(region, ["head", "ruff"]), region == "tail", np.isin(region, ["leg"]), np.isin(region, ["muzzle", "nose", "ear", "paw"])],
			[face, tail, legs, np.zeros(len(P))], body * smoothstep(2.15, 1.95, y))

	def paint(self, P, N, region, variant):
		P = P / self.K
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear", "ruff"])
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.7 * smoothstep(2.1, 2.75, z) * smoothstep(0.0, 0.8, nz) * ~head)
		# Pale belly, throat, inner legs, muzzle and brows.
		pale = 0.95 * smoothstep(1.95, 1.65, z) * smoothstep(0.25, -0.45, nz) * ~is_leg * ~head
		pale = np.maximum(pale, 0.8 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, smoothstep(2.62, 2.35, z) * smoothstep(1.15, 1.5, y) * smoothstep(0.45, 0.2, ax) * ~is_leg)
		pale = np.maximum(pale, (region == "muzzle").astype(float))
		pale = np.maximum(pale, 0.95 * head * smoothstep(2.82, 2.66, z))
		for sx in (-1, 1):
			pale = np.maximum(pale, soft((sx * 0.24, 2.68, 3.3), (0.13, 0.2, 0.09)) * (region == "head"))
			if self.TIGER:
				pale = np.maximum(pale, soft((sx * 0.5, 2.25, 2.8), (0.24, 0.35, 0.22)) * head)
		if self.TIGER:
			dark = self.stripes(P, N, region)
		else:
			dark, inner = self.rosettes(P, region)
			dark *= 1 - (region == "muzzle")
			col = mix(col, C["rosette"], inner * (1 - pale))
		col = mix(col, C["pale"], pale)
		shade = 0.93 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = mix(col, C["mark"], dark * C.get("marks", 1.0)) * shade[:, None]
		tail_tip = (region == "tail") * smoothstep(-3.35, -3.5, y)
		col = mix(col, C["mark"], tail_tip * C.get("marks", 1.0))
		# Ears: dark backs with a pale spot, soft inside.
		ear = region == "ear"
		inside = smoothstep(0.1, 0.5, N[:, 1])
		spot = np.maximum(soft((0.37, 2.1, 3.56), (0.09, 0.09, 0.09)), soft((-0.37, 2.1, 3.56), (0.09, 0.09, 0.09)))
		ec = mix(mix(np.tile(C["ear"], (len(P), 1)), C["pale"], 0.8 * spot), C["inner"], inside)
		col = np.where(ear[:, None], ec, col)
		# Nose, the split under it, the mouth and whisker dots.
		nose = (region == "nose") * smoothstep(2.9, 2.94, y)
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.45, soft((sx * 0.055, 3.03, 3.01), (0.026, 0.04, 0.024)) * nose)
		line = smoothstep(0.02, 0.008, ax) * smoothstep(2.88, 2.92, y) * (z < 2.98) * (z > 2.82)
		mz = 2.785 + 0.35 * np.clip(ax - 0.02, 0, 0.2) ** 1.3
		line = np.maximum(line, smoothstep(0.026, 0.01, np.abs(z - mz)) * smoothstep(2.6, 2.7, y) * smoothstep(0.3, 0.24, ax))
		col = mix(col, C["mouth"], 0.85 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.0, 0.0), (-0.07, 0.05), (-0.08, -0.04)):
				p = self.march(np.array([sx * 0.1, 2.8 + dy, 2.89 + dz]) * self.K, (sx, 0.55, 0)) / self.K
				col = mix(col, C["mouth"], 0.8 * soft(p, (0.022, 0.022, 0.022)) * (region == "muzzle"))
		# Eye liner running down to the muzzle.
		for e in self.eyes.values():
			c = e["c"] / self.K
			col = mix(col, C["liner"], 0.9 * soft(c, (0.15, 0.15, 0.15), 0.12) * head)
			a, b = c + np.array([-e["sx"] * 0.1, 0.06, -0.06]), c + np.array([-e["sx"] * 0.14, 0.2, -0.2])
			t = seg_t(P, a, b)
			col = mix(col, C["liner"], 0.7 * smoothstep(0.045, 0.02, _len(P - (a + t[:, None] * (b - a)))) * (region == "head"))
		# Toes.
		paw = (region == "paw") * smoothstep(0.35, 0.15, z)
		col = mix(col, C["paw"], 0.7 * paw)
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 1):
				gap = smoothstep(0.018, 0.007, np.abs(ax - LEG_X - i * 0.0625)) * smoothstep(g + 0.2, g + 0.26, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.24))
		return col

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=26, ring=56)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z)) * k

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph)) - math.sin(TAU * ph)  # starts at the stand, like Startle
			br = s(3)
			b["Spine"] = (Rx(0.7 * br), None)
			b["Chest"] = (Rx(0.5 * br), v(0, 0, 0.012 * br))
			b["Neck"] = (Rz(8 * s(1)) @ Rx(-3 + 1.5 * s(2)), None)
			b["Head"] = (Rz(9 * s(1, -0.05)) @ Ry(-3 * s(1, 0.1)) @ Rx(2 + 2 * s(2, 0.15)), None)
			ears(Rz(14 * pulse(t, 0.36, 0.05)) @ Rx(8 * pulse(t, 0.36, 0.05)), Rz(-14 * pulse(t, 0.7, 0.05)) @ Rx(8 * pulse(t, 0.7, 0.05)))
			tail(Rz(7 * s(1)), Rz(9 * s(1, -0.12)), Rz(13 * s(1, -0.24)), Rz(20 * s(2, -0.2)) @ Rx(-8 * s(1, -0.1)))
		elif clip == "Walk":
			b["Hips"] = (Rz(3 * s(1, 0.05)) @ Ry(3 * s(1)), v(0, 0, -0.1 + 0.02 * s(2, 0.1)))
			b["Spine"] = (Rz(-3 * s(1, 0.05)) @ Ry(-1.5 * s(1)), None)
			b["Chest"] = (Rz(-3 * s(1, 0.1)) @ Ry(-3 * s(1, 0.25)) @ Rx(-2), v(0, 0, 0.02 * s(2, 0.35)))
			b["Neck"] = (Rz(3 * s(1, 0.1)) @ Rx(-20 + 2.5 * s(2, 0.1)), None)
			b["Head"] = (Rz(1.5 * s(1, 0.1)) @ Rx(18 - 2 * s(2, 0.1)), None)
			ears(Rx(4 * s(2, 0.3)))
			tail(Rz(9 * s(1, 0.4)), Rz(10 * s(1, 0.28)), Rz(13 * s(1, 0.16)), Rz(16 * s(1, 0.04)) @ Rx(-8))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 1.35 if fast else 1.0
			# Hind feet land under the belly with the back rounded, then the whole spine unfolds.
			b["Hips"] = (Rx(A * 9 * c(0.28)), v(0, 0, -0.14 + 0.1 * A * math.cos(TAU * 2 * (t - 0.4))))
			b["Spine"] = (Rx(A * -9 * c(0.02)), None)
			b["Chest"] = (Rx(A * -8 * c(0.02)), None)
			b["Neck"] = (Rx((-16 if fast else -10) + A * 6 * c(0.06)), None)
			b["Head"] = (Rx((14 if fast else 9) + A * 5 * c(0.12)), None)
			b["Jaw"] = (Rx(-9 - 4 * c(0.3) if fast else -2), None)
			ears(Rx(52 + 6 * s(2)) if fast else Rx(18 + 8 * c(0.4)))
			lift = -26 if fast else -18
			tail(Rx(lift - 8 * c(0.3)), Rx(-14 - 9 * c(0.42)), Rx(-8 - 10 * c(0.55)), Rx(18 - 14 * c(0.7)))
		elif clip == "Graze":
			lap = s(8)
			b["Hips"] = (Rx(-5), v(0, 0, -0.1))
			b["Spine"] = (Rx(-5 + 0.5 * s(3)), None)
			b["Chest"] = (Rx(-9 + 0.5 * s(3)), v(0, 0, -0.28))
			b["Neck"] = (Rz(9 * s(1)) @ Rx(-52 + 1.5 * s(2)), v(0, 0.08, -0.05))
			b["Head"] = (Rz(6 * s(1, 0.12)) @ Rx(18 + 3 * lap), v(0, 0.05, 0))
			b["Jaw"] = (Rx(-5 - 5 * s(8, 0.2)), None)
			ears(Rx(-6 - 16 * pulse(t, 0.42, 0.05)), Rx(-6 - 16 * pulse(t, 0.8, 0.05)))
			tail(Rz(6 * s(1)) @ Rx(-6), Rz(8 * s(1, -0.1)), Rz(14 * s(2, -0.2)), Rz(20 * s(2, -0.35)) @ Rx(-10))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.16), (6, -0.3), (8, -0.1), (11, 0.62), (13.5, 0.78), (16, 0.45), (18, -0.02), (20, -0.26), (24, -0.16), (28, -0.05), (33, 0))
			arch = q((0, 0), (5, 3), (9, -8), (13, -17), (18, -8), (22, -11), (27, -4), (33, 0))
			b["Hips"] = (Rx(q((0, 0), (5, -3), (9, 8), (13, 6), (18, 2), (22, 7), (28, 2), (33, 0))), v(0, 0, rise))
			b["Spine"], b["Chest"] = (Rx(arch), None), (Rx(arch * 0.9), None)
			b["Neck"] = (Rx(q((0, 0), (3, 10), (6, -8), (11, 10), (15, 8), (20, -14), (25, -8), (33, 0))), None)
			b["Head"] = (Rz(q((0, 0), (18, 0), (21, 7), (24, -6), (28, 2), (33, 0))) @ Rx(q((0, 0), (4, 6), (11, 20), (16, 16), (21, 26), (26, 10), (33, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (5, -8), (9, -26), (14, -28), (18, -14), (21, -30), (25, -24), (29, -4), (33, 0))), None)
			ears(Rx(q((0, 0), (3, -10), (7, 45), (25, 50), (33, 0))))
			puff = q((0, 0), (5, 8), (11, 34), (18, 24), (24, 30), (29, 8), (33, 0))
			tail(Rx(-1.6 * puff), Rx(-0.9 * puff), Rx(-0.4 * puff), Rx(0.5 * puff) @ Rz(q((0, 0), (17, 0), (20, 22), (23, -22), (26, 14), (33, 0))))
		elif clip == "Struggle":
			# Up on the hind legs, twisting and swatting at the rope with one paw, then the other.
			up = 24 + 7 * s(2, 0.1)
			tw = 9 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.62), v(0, -0.12, -0.12 + 0.06 * s(2)))
			b["Spine"] = (Rz(-tw) @ Ry(5 * s(1, 0.1)) @ Rx(up * 0.3), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(7 * s(1, 0.15)) @ Rx(up * 0.12), None)
			b["Neck"] = (Rz(20 * s(1, 0.35)) @ Rx(-16 + 9 * s(2, 0.3)), None)
			b["Head"] = (Rz(17 * s(1, 0.25)) @ Ry(-11 * s(1, 0.25)) @ Rx(-6 + 11 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-19 - 8 * s(3)), None)
			ears(Rx(46 + 8 * s(3)))
			tail(Rz(22 * s(2)) @ Rx(-10), Rz(22 * s(2, -0.12)), Rz(26 * s(2, -0.24)), Rz(30 * s(2, -0.36)))
		elif clip == "Exhausted":
			br = s(5) + 0.2 * s(10)
			sway = s(1)
			b["Hips"] = (Ry(2 * sway) @ Rx(1.5), v(0, 0.03 * sway, -0.2 + 0.018 * br))
			b["Spine"] = (Rx(-2.5 + 1.6 * br), v(0, 0, 0.025 * br))
			b["Chest"] = (Rx(-3 + 1.3 * br), v(0, 0, -0.08 + 0.03 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-34 + 3 * s(5, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(17 + 3 * s(5, -0.2)), None)
			b["Jaw"] = (Rx(-17 - 5 * s(5, -0.1)), None)
			ears(Rx(22 + 3 * br) @ Ry(-14), Rx(22 + 3 * br) @ Ry(14))
			tail(Rx(14 + 2 * sway), Rx(8), Rz(5 * sway) @ Rx(-3), Rz(8 * s(1, -0.1)) @ Rx(-26))
		return b

	def gait_target(self, clip, g, leg, t, P):
		F, th = super().gait_target(clip, g, leg, t, P)
		s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
		if s > 0:  # the swing clears the toes and the heel
			sole = F.z - leg["fet"].z * math.cos(th) + min(0.47 * math.sin(th), -0.17 * math.sin(th)) * self.K
			F.z += max(0.0, 0.07 * self.K * min(1.0, 6 * s, 6 * (1 - s)) - sole)
		return F, th

	def leg_target(self, clip, t, f, key, leg, P):
		k = self.K
		front = leg["front"]
		if clip == "Startle":
			q = lambda *p: spline(f, p)
			air = q((0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (33, 0))
			return self.air_follow(P, leg, dy=(0.12 if front else -0.1) * air * k, dz=0.05 * air * k, pitch=-38 if front else -30, blend=0.2 * k)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))  # each paw strikes twice a loop
			side = 1 if leg["ground"].x > 0 else -1
			return self.air_follow(P, leg, dy=(0.1 + 0.62 * w) * k, dz=(0.5 + 0.55 * w) * k, dx=-side * 0.12 * w * k, pitch=-30 + 60 * w, blend=0.05 * k)
		return None


COMMON = dict(nose=rgb(196, 118, 116), mouth=rgb(74, 48, 46), liner=rgb(44, 32, 32), inner=rgb(238, 206, 186), pale=rgb(252, 240, 218), iris=rgb(226, 160, 40))


class Jaguar(BigCat):
	SPECIES = "Jaguar"
	VARIANTS = ["Golden", "Black", "White", "Red"]
	SIZE = ((1.3, 2.0), (6.0, 7.2), (3.4, 4.0))
	COATS = {
		"Golden": dict(COMMON, coat=rgb(240, 182, 88), back=rgb(226, 156, 62), rosette=rgb(206, 132, 52), mark=rgb(58, 42, 40), ear=rgb(62, 46, 44), paw=rgb(248, 214, 150)),
		"Black": dict(COMMON, coat=rgb(62, 58, 74), back=rgb(74, 70, 90), rosette=rgb(50, 46, 62), mark=rgb(32, 29, 40), pale=rgb(80, 74, 92), ear=rgb(44, 40, 52),
			paw=rgb(54, 50, 64), nose=rgb(96, 78, 90), mouth=rgb(24, 20, 28), liner=rgb(26, 23, 32), inner=rgb(116, 92, 106), iris=rgb(250, 206, 60)),
		"White": dict(COMMON, coat=rgb(242, 240, 238), back=rgb(228, 228, 234), rosette=rgb(204, 206, 218), mark=rgb(104, 106, 124), pale=rgb(255, 253, 250), ear=rgb(112, 114, 132),
			paw=rgb(252, 250, 248), nose=rgb(232, 156, 156), inner=rgb(246, 206, 204), iris=rgb(94, 176, 226)),
		"Red": dict(COMMON, coat=rgb(204, 106, 62), back=rgb(180, 84, 48), rosette=rgb(150, 66, 42), mark=rgb(66, 34, 34), pale=rgb(250, 222, 192), ear=rgb(74, 40, 38),
			paw=rgb(228, 150, 104), iris=rgb(166, 196, 70)),
	}


class Tiger(BigCat):
	SPECIES = "Tiger"
	VARIANTS = ["Orange", "White", "Golden", "Black"]
	K = 1.22
	TIGER = True
	TRIS = 3500
	SIZE = ((1.7, 2.5), (7.6, 9.2), (4.2, 4.9))
	COATS = {
		"Orange": dict(COMMON, coat=rgb(242, 142, 54), back=rgb(228, 116, 38), mark=rgb(48, 36, 38), ear=rgb(50, 38, 40), paw=rgb(252, 224, 188), nose=rgb(226, 134, 126)),
		"White": dict(COMMON, coat=rgb(246, 244, 242), back=rgb(234, 234, 238), mark=rgb(74, 68, 78), pale=rgb(255, 254, 252), ear=rgb(80, 74, 84), paw=rgb(253, 252, 250),
			nose=rgb(236, 156, 156), inner=rgb(248, 210, 206), iris=rgb(96, 180, 230)),
		"Golden": dict(COMMON, coat=rgb(248, 206, 128), back=rgb(240, 184, 98), mark=rgb(190, 106, 56), pale=rgb(255, 247, 230), ear=rgb(196, 118, 68), paw=rgb(255, 242, 216),
			nose=rgb(232, 150, 136), iris=rgb(120, 180, 130)),
		"Black": dict(COMMON, coat=rgb(66, 62, 74), back=rgb(50, 47, 58), mark=rgb(236, 138, 62), marks=0.9, pale=rgb(96, 90, 102), ear=rgb(40, 37, 46), paw=rgb(58, 54, 66),
			nose=rgb(104, 82, 90), mouth=rgb(24, 20, 26), liner=rgb(24, 21, 28), inner=rgb(120, 94, 104), iris=rgb(250, 190, 60)),
	}
