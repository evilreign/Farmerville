"""The jaguar and the tiger: one big-cat rig and set of clips, two bodies and coats.

Run jaguar.py or tiger.py (options in zone6_common.py). Lengths below are in design units, the jaguar's
studs; the tiger is the same skeleton times K with its own proportions (cheek ruff, longer tail, smaller head).
Their young versions, not in the game yet, are in assets/Animals/Cubs, made by big_cat_cub.py.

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

# Adult proportions, measured from a photo of a grown tiger: the body is 1.5 times as long as the shoulder is
# high, the chest takes up more than half of that height, and the head is only 0.4 of it.
LEG_X = 0.44
STALK = 5  # degrees the neck hangs forward when it stands
FRONT = dict(top=(1.48, 2.05), joint=(1.16, 1.2), foot=(1.42, 0.27), ground=1.55)
BACK = dict(top=(-1.66, 2.1), joint=(-2.22, 0.98), foot=(-1.92, 0.27), ground=-1.79)
HEAD = np.array([0, 2.62, 2.68])  # the Head joint; the head itself is drawn round SKULL and scaled by HEAD_K
SKULL = np.array([0, 2.0, 2.92])
TAIL_S = (0.0, 0.26, 0.52, 0.77, 1.0)  # where Tail1 to Tail4 start and end


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.65 - y) / 0.95, 0, 1)
	wc = np.clip((y - 0.5) / 0.85, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


class BigCat(Z.Animal):
	K = 1.0
	TIGER = False
	HEAD_K = 0.94
	VOXEL = 0.026
	TRIS = 5200
	MAX_TRIS = 6500
	TEX_RES = 800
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
		h = self.HEAD_K * k
		self.LO = (-1.2 * k, -4.9 * k, -0.06)
		self.HI = (1.2 * k, 4.15 * k, 3.65 * k)
		at = lambda x, y, z: tuple(self.from_skull(np.array([x, y, z], float)) * k)
		self.SNOUT_Y, self.SNOUT_MAX = at(0, 3.05, 0)[1], 0.45 * k
		self.EYE = dict(r=0.07 * h, sink=0.6, origin=at(0.1, 2.4, 3.07), aim=(0.34, 0.94, 0.02), gaze=(0.36, 0.93, 0.02))
		self.NECK = dict(at=(0, 2.0 * k, 2.42 * k), axis=(0, 0.88, 0.47), reach=1.4 * k)
		self.LID = dict(open=17, low=-36, close=18, low_close=14, angry=12)
		self.HEAD_LOOK = (0, -0.15 * h, -0.15 * h, 2.0 * h)
		super().__init__(voxel_scale)

	def from_skull(self, p):
		return HEAD + self.HEAD_K * (p - SKULL)

	def to_skull(self, P):
		return SKULL + (P - HEAD) / self.HEAD_K

	def make_eye(self, sx):
		"""The lids slant down towards the nose: the hard stare of a big cat."""
		e = super().make_eye(sx)
		a = sx * math.radians(21)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		if self.TIGER:
			pts = [(-2.12, 2.45), (-2.48, 2.28), (-2.78, 1.88), (-2.98, 1.42), (-3.26, 1.04), (-3.68, 0.9), (-4.1, 1.02), (-4.4, 1.34)]
		else:
			pts = [(-2.12, 2.42), (-2.46, 2.24), (-2.72, 1.85), (-2.88, 1.42), (-3.1, 1.06), (-3.44, 0.94), (-3.75, 1.06), (-3.95, 1.32)]
		x = np.linspace(0, len(pts) - 1, 26)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(pts)]), spline(v, [(i, p[1]) for i, p in enumerate(pts)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.linspace(0.175, 0.125, len(out)), L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.7, 2.3), (0, -0.6, 2.38), "Root"),
			"Spine": ((0, -0.6, 2.38), (0, 0.55, 2.4), "Hips"),
			"Chest": ((0, 0.55, 2.4), (0, 1.65, 2.35), "Spine"),
			"Neck": ((0, 1.65, 2.35), tuple(HEAD), "Chest"),
		}
		h = lambda *p: tuple(self.from_skull(np.array(p, float)))
		B["Head"] = (h(0, 2.0, 2.92), h(0, 3.1, 2.92), "Neck")
		B["Jaw"] = (h(0, 2.35, 2.68), h(0, 3.05, 2.58), "Head")
		for s, sx in SIDES.items():
			B["Ear" + s] = (h(sx * 0.29, 2.02, 3.24), h(sx * 0.4, 1.99, 3.52), "Head")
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
		def on_head(name, sdf, k, bones, region):
			H = self.HEAD_K
			add(name, lambda P: sdf(self.to_skull(P)) * H, k * H, lambda P: bones(self.to_skull(P)), region)
		# A long heavy trunk: a deep chest, a full belly line and shoulder blades that stand out over the back.
		big = 1.0 if tiger else 1.08
		add("barrel", lambda P: sd_roundbox(P, (0, -0.15, 2.16), (0.5 * big, 2.05, 0.58), 0.5), 0, torso_w, "torso")
		add("chest", ell((0, 1.15, 1.98), (0.55 * big, 1.05, 0.84)), 0.3, torso_w, "torso")
		add("belly", ell((0, -0.1, 1.84), (0.5 * big, 1.6, 0.5 if tiger else 0.58)), 0.35, torso_w, "torso")
		add("rump", ell((0, -1.75, 2.22), (0.5 * big, 0.62, 0.58)), 0.3, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: {"Chest": np.full(len(P), 0.7), f"LegF{s}_Upper": np.full(len(P), 0.3)})(s)
			add("shoulder" + s, ell((sx * 0.42 * big, 1.42, 1.98), (0.28, 0.5, 0.74), rot_x(-14)), 0.14, fore, "torso")
			add("blade" + s, ell((sx * 0.2, 1.3, 2.72), (0.13, 0.36, 0.22), rot_x(-10)), 0.18, fore, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.2 + 0.65 * smoothstep(2.05, 1.4, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.38 * big, -1.62, 1.9), (0.3, 0.58, 0.74), rot_x(8)), 0.15, thigh, "torso")
			add("knee" + s, ell((sx * 0.45, -1.4, 1.42), (0.22, 0.32, 0.36), rot_x(20)), 0.18, thigh, "leg")
			add("calf" + s, cone((sx * 0.45, -1.55, 1.36), (sx * 0.44, -2.14, 1.02), 0.24, 0.13), 0.12, thigh, "leg")
		na, nb = (0, 1.6, 2.24), (0, 2.6, 2.68)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(na, nb, 0.62 if tiger else 0.66, 0.4 if tiger else 0.45), 0.28, neck_w, "torso")

		def head_w(P):
			j = smoothstep(2.715, 2.665, P[:, 2]) * smoothstep(2.3, 2.6, P[:, 1])
			return {"Head": 1 - j, "Jaw": j}
		# Head (in skull lengths, see on_head): a long low skull, wide cheekbones, a long broad nose, a deep square
		# muzzle and a strong chin. Small eyes and small ears set wide apart.
		wide = 1.0 if tiger else 1.1
		on_head("skull", ell((0, 2.14, 3.06), (0.4 * wide, 0.54, 0.32)), 0.18, head_w, "head")
		on_head("bridge", cone((0, 2.4, 3.11), (0, 3.08, 2.94), 0.22, 0.15), 0.16, head_w, "head")
		on_head("snout", cone((0, 2.45, 2.85), (0, 2.96, 2.8), 0.31 * wide, 0.24), 0.14, head_w, "head")
		for s, sx in SIDES.items():
			on_head("cheek" + s, ell((sx * 0.3 * wide, 2.26, 2.9), (0.18, 0.34, 0.25)), 0.16, head_w, "head")
			on_head("jowl" + s, cone((sx * 0.26 * wide, 2.14, 2.66), (sx * 0.11 * wide, 2.86, 2.59), 0.19 * wide, 0.12), 0.12, head_w, "head")
			on_head("brow" + s, cone((sx * 0.1, 2.72, 3.1), (sx * 0.3, 2.48, 3.19), 0.07, 0.06), 0.07, const_w(Head=1), "head")
			if tiger:  # a ruff of longer fur behind the cheeks, down to the jaw
				for i, (y, z, r, out_) in enumerate(((2.0, 3.0, 0.17, 0.48), (1.96, 2.76, 0.2, 0.52), (2.05, 2.52, 0.18, 0.4))):
					on_head(f"ruff{s}{i}", cone((sx * 0.32, y + 0.08, z + 0.06), (sx * out_, y - 0.14, z - 0.12), r, 0.05), 0.16, const_w(Head=1), "ruff")
			on_head("pad" + s, ell((sx * 0.125, 3.0, 2.8), (0.165, 0.25, 0.155), rot_x(-4)), 0.07, head_w, "muzzle")
		on_head("nose", ell((0, 3.215, 2.93), (0.11, 0.06, 0.06), rot_x(-20)), 0.04, const_w(Head=1), "nose")
		on_head("chin", ell((0, 2.98, 2.6), (0.155, 0.18, 0.095)), 0.05, head_w, "muzzle")
		for s, sx in SIDES.items():
			a, b = (sx * 0.29, 2.0, 3.22), (sx * 0.37, 1.98, 3.42)
			w = (lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.4, seg_t(P, a, b))))(a, b, "Ear" + s)
			c = np.array((sx * 0.345, 1.99, 3.33))
			turn = Z.rot_z(-sx * 28) @ rot_y(sx * 26)
			hollow = c + np.array((sx * 0.045, 0.09, 0.012))
			on_head("ear" + s, (lambda c, h, t: lambda P: np.maximum(sd_ellipsoid(P, c, (0.135, 0.08, 0.15), t), -sd_ellipsoid(P, h, (0.092, 0.085, 0.108), t)))(tuple(c), tuple(hollow), turn), 0.04, w, "ear")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.07, b + 0.07, s) for b in TAIL_S[1:4]]
			wh = 0.6 * np.clip(1 - s / 0.1, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1] - c[2], "Tail4": c[2]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.08, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.34, 0.25, 0.185) if tiger else (0.36, 0.275, 0.2)), ("B", BACK, "Hips", (0.33, 0.18, 0.155) if tiger else (0.35, 0.195, 0.165))):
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
				add("paw" + fb + s, ell((x, g + 0.02, 0.15), (0.25, 0.33, 0.175)), 0.05, w, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):  # toes
					add(f"toe{fb}{s}{i}", ell((x + i * 0.114, g + 0.25 - 0.05 * abs(i), 0.115), (0.066, 0.12, 0.118)), 0.03, w, "paw")
		return out

	def uv_scale(self, c):
		c = c / self.K
		if c[1] > 2.75 and c[2] > 2.2:
			return 2.2
		return 1.0

	# -- coat --
	COATS: dict[str, dict] = {}

	def rosettes(self, P, region):
		"""How dark each point is from spots (0..1) and how much of the richer rosette centre shows."""
		key = len(P)
		cache = self.__dict__.setdefault("_rosettes", {})
		if key in cache:
			return cache[key]
		rng = random.Random(8)
		order = list(range(len(P)))
		rng.shuffle(order)
		inner, dark = np.zeros(len(P)), np.zeros(len(P))
		head = np.isin(region, ["head", "muzzle", "nose", "ear"]) | (P[:, 1] > 2.4)
		legs = np.isin(region, ["leg", "paw"]) & (P[:, 2] < 1.6 + 0.3 * (Z.noise3(P * 2) - 0.5)) | (P[:, 2] < 1.3)
		sizes = np.where(head, 0.068 + 0.045 * Z.noise3(P * 3), np.where(legs, 0.17, np.where(region == "tail", 0.2, np.where(P[:, 1] > 1.9, 0.27, 0.37))))
		C, G = np.zeros((4000, 3)), np.zeros(4000)
		m = 0
		for i in order[:14000]:
			p, g = P[i], sizes[i]
			if m == 4000 or region[i] in ("muzzle", "nose", "ear") or (m and (_len(C[:m] - p) < np.maximum(G[:m], g) * 0.88).any()):
				continue
			C[m], G[m] = p, g
			m += 1
		C, G = C[:m], G[:m]
		# Wobble everything a little, so no two rosettes match.
		warp = np.stack([Z.noise3(P * 7 + o) for o in (0, 17, 41)], 1) - 0.5
		Q = P + warp * np.where(sizes > 0.25, 0.1, 0.05)[:, None]
		gaps = Z.noise3(P * 9 + 5)
		for a in range(0, len(P), 8000):
			q = Q[a:a + 8000]
			D = np.linalg.norm(q[:, None] - C[None], axis=2)
			j = np.argmin(D / G, 1)
			d, g = D[np.arange(len(q)), j] / G[j], G[j]
			big = g > 0.25
			ring = smoothstep(0.13, 0.08, np.abs(d - 0.36)) * smoothstep(0.36, 0.44, gaps[a:a + 8000])
			centre = smoothstep(0.1, 0.06, _len(q - C[j] - np.array([0, 0.03, 0.02])) / g) * (j % 3 != 0)
			dot = smoothstep(0.36, 0.28, d)
			dark[a:a + 8000] = np.where(big, np.maximum(ring, centre), dot)
			inner[a:a + 8000] = big * smoothstep(0.42, 0.34, d)
		cache[key] = dark, inner
		return cache[key]

	def stripes(self, P, N, region):
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		side = np.tanh(x * 9)
		wob = Z.noise3(P * 1.7 + 3) - 0.5
		w = y * 3.3 + 1.1 * wob + 0.08 * (Z.noise3(P * 8) - 0.5) + 0.12 * side - 0.35 * np.sin((z - 1.4) * 1.9)
		saw = np.abs((w % 1.0) - 0.5) * 2  # 0 in the middle of a stripe
		idx = np.floor(w)
		reach = 1.5 + 0.3 * np.sin(idx * 2.7 + side)  # how low each stripe comes
		up = 2.72 - 0.25 * (np.sin(idx * 1.9) > 0.3)
		thick = (0.26 + 0.34 * Z.noise3(P * 2.2 + 20)) * (1 - 0.5 * smoothstep(0.9, 1.5, y) * smoothstep(2.3, 1.7, y)) * smoothstep(reach - 0.25, reach + 0.45, z) * (1 - 0.35 * smoothstep(up, up + 0.3, z))
		body = smoothstep(0.06, -0.06, saw - thick) * smoothstep(0.02, 0.08, thick)
		body *= 1 - 0.95 * smoothstep(0.4, 0.44, thick) * smoothstep(0.06, -0.06, saw - thick + 0.3)  # the widest ones split into loops
		fork = np.abs(((w + 0.27) % 1.0) - 0.5) * 2
		split = 0.16 * smoothstep(0.35, 0.0, np.abs(z - 1.95 - 0.2 * np.sin(idx * 3.3)))
		body = np.maximum(body, smoothstep(0.06, -0.06, fork - split) * smoothstep(0.02, 0.08, split))
		leg = np.abs(((z * 3.0 + 0.35 * np.sin(y * 4) + 0.6 * wob) % 1.0) - 0.5) * 2
		legs = smoothstep(0.06, -0.06, leg - 0.3 * smoothstep(0.15, 0.55, np.abs(N[:, 0])) * smoothstep(0.3, 0.6, z) * np.where(y > 0, 0.75, 1.15))
		pts, rad, S = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		ring = np.abs(((S[seg] * 8) % 1.0) - 0.5) * 2
		tail = np.maximum(smoothstep(0.1, -0.1, ring - 0.42), S[seg] > 0.92)
		x, y, z = self.to_skull(P).T
		ax = np.abs(x)
		# The face: bars over the brow and strokes sweeping back over the cheeks.
		up_ = z - 0.75 * ax + 0.12 * wob + 0.3 * (y - 2.3)
		brow = smoothstep(0.08, -0.08, np.abs(((up_ * 9.5) % 1.0) - 0.5) * 2 - 0.36) * smoothstep(3.2, 3.26, z) * smoothstep(0.33, 0.25, ax) * smoothstep(2.0, 2.12, y)
		cz = z + 0.75 * (2.4 - y) + 0.4 * wob
		cheek = smoothstep(0.08, -0.08, np.abs(((cz * 4.8) % 1.0) - 0.5) * 2 - 0.12 - 0.34 * Z.noise3(P * 4 + 9)) * smoothstep(0.33, 0.4, ax) * smoothstep(2.4, 2.28, y)
		flick = np.zeros(len(P))
		for a, b, wd in (((0.36, 2.5, 3.15), (0.31, 2.36, 3.3), 0.018), ((0.34, 2.56, 2.99), (0.47, 2.2, 2.84), 0.022),
				((0.36, 2.46, 3.1), (0.45, 2.2, 3.04), 0.026)):
			q = np.stack([ax, y, z], 1)
			t = seg_t(q, np.array(a), np.array(b))
			d = _len(q - (np.array(a) + t[:, None] * (np.array(b) - np.array(a))))
			flick = np.maximum(flick, smoothstep(wd + 0.022, wd - 0.004, d + 0.02 * t))
		face = np.maximum(np.maximum(brow, cheek), flick)
		# High up the legs the stripes of the flank run on; further down they turn into bands.
		z = P[:, 2]
		flank = body * smoothstep(2.62, 2.45, P[:, 1]) * smoothstep(1.12, 1.3, z)
		low = np.isin(region, ["leg", "paw"]) * smoothstep(1.62, 1.5, z)
		trunk = flank * (1 - low) + legs * low * (region != "paw")
		return np.select([np.isin(region, ["head", "ruff"]), region == "tail", np.isin(region, ["muzzle", "nose", "ear"])], [face, tail, np.zeros(len(P))], trunk)

	def coat_detail(self, P, N, region):
		"""Hair strands (-1..1) and crease shading (0..1), the same for every colour."""
		key = len(P)
		cache = self.__dict__.setdefault("_detail", {})
		if key not in cache:
			q = P / self.K
			flow = np.tile([0.0, -1.0, -0.35], (len(q), 1))
			flow[np.isin(region, ["leg", "paw"])] = (0, -0.25, -1)
			face = np.isin(region, ["head", "muzzle", "nose", "ruff"])
			flow[face] = (self.to_skull(q) - np.array([0, 3.2, 2.92]))[face]
			short = 0.6 * Z.fur_strands(q, N, flow, 0.016, 0.13)
			cache[key] = short + 0.5 * Z.fur_strands(q, N, flow, 0.045, 0.4), self.occlusion(P, N)
		return cache[key]

	def paint(self, P, N, region, variant):
		strands, crease = self.coat_detail(P, N, region)
		P = P / self.K
		C = self.COATS[variant]
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear", "ruff"])
		H = self.to_skull(P)
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.7 * smoothstep(2.0, 2.75, z) * smoothstep(0.0, 0.8, nz) * smoothstep(2.9, 2.2, y))
		# Pale belly, throat, inner legs, muzzle and brows.
		pale = 0.95 * smoothstep(1.85, 1.4, z) * smoothstep(0.25, -0.5, nz) * ~is_leg * ~head
		pale = np.maximum(pale, 0.8 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(0.25, 0.5, z))
		pale = np.maximum(pale, smoothstep(2.45, 2.15, z) * smoothstep(1.7, 2.05, y) * smoothstep(0.45, 0.2, ax) * ~is_leg)
		muzzle = 0
		for sx in (-1, 1):  # fades into the coat behind the whiskers and up to the nose
			muzzle = np.maximum(muzzle, soft((sx * 0.13, 3.04, 2.76), (0.22, 0.32, 0.18), 0.22) * head)
		pale = np.maximum(pale, muzzle)
		if self.TIGER:
			pale = np.maximum(pale, 0.75 * (region == "tail") * smoothstep(-2.3, -2.9, y))
		x, y, z = H.T  # from here on the head
		ax = np.abs(x)
		pale = np.maximum(pale, 0.95 * head * smoothstep(2.74, 2.58, z))
		for sx in (-1, 1):
			pale = np.maximum(pale, (0.95 if self.TIGER else 0.6) * soft((sx * 0.22, 2.58, 3.225), (0.12, 0.15, 0.055)) * (region == "head"))
			if self.TIGER:
				pale = np.maximum(pale, soft((sx * 0.42, 2.22, 2.8), (0.2, 0.36, 0.25), 0.5) * head)
		if self.TIGER:
			dark = self.stripes(P, N, region)
		else:
			dark, inner = self.rosettes(P, region)
			dark *= 1 - smoothstep(0.3, 0.7, muzzle)
			col = mix(col, C["rosette"], inner * (1 - pale))
		col = mix(col, C["pale"], pale)
		col = mix(col, C["mark"], dark * C.get("marks", 1.0))
		tail_tip = (region == "tail") * smoothstep(*((-4.05, -4.15) if self.TIGER else (-3.6, -3.7)), P[:, 1])
		col = mix(col, C["mark"], tail_tip * C.get("marks", 1.0))
		# Ears: dark backs with a pale spot, soft inside.
		ear = region == "ear"
		inside = 0.9 * np.maximum(soft((0.365, 2.06, 3.31), (0.115, 0.09, 0.13), 0.12), soft((-0.365, 2.06, 3.31), (0.115, 0.09, 0.13), 0.12)) * smoothstep(-0.1, 0.3, N[:, 1])
		spot = np.maximum(soft((0.36, 1.92, 3.37), (0.08, 0.08, 0.07)), soft((-0.36, 1.92, 3.37), (0.08, 0.08, 0.07)))
		ec = mix(mix(np.tile(C["ear"], (len(P), 1)), C["pale"], 0.8 * spot), C["inner"], inside)
		col = np.where(ear[:, None], ec, col)
		# Nose, the split under it, the mouth and whisker dots.
		nose = soft((0, 3.25, 2.92), (0.112, 0.075, 0.066), 0.12) * np.isin(region, ["nose", "muzzle", "head"])
		col = mix(col, C["nose"], nose)
		for sx in (-1, 1):
			col = mix(col, C["nose"] * 0.3, soft((sx * 0.062, 3.275, 2.9), (0.032, 0.05, 0.02)) * nose)
		line = smoothstep(0.016, 0.006, ax) * smoothstep(3.12, 3.17, y) * (z < 2.9) * (z > 2.7)
		mz = 2.7 - 0.12 * np.clip(ax - 0.03, 0, 0.2) - 0.02 * smoothstep(2.85, 2.5, y)
		line = np.maximum(line, smoothstep(0.022, 0.008, np.abs(z - mz)) * smoothstep(2.5, 2.58, y))
		col = mix(col, C["mouth"], 0.85 * line * np.isin(region, ["muzzle", "head"]))
		for sx in (-1, 1):
			for dy, dz in ((0.03, 0.02), (-0.04, 0.035), (-0.11, 0.045), (0.02, -0.03), (-0.05, -0.02), (-0.12, -0.01)):
				p = self.to_skull(self.march(self.from_skull(np.array([sx * 0.1, 3.0 + dy, 2.82 + dz])) * self.K, (sx, 0.55, 0)) / self.K)
				col = mix(col, C["mouth"], 0.7 * soft(p, (0.013, 0.013, 0.013)) * (region == "muzzle"))
		# Eye liner running down to the muzzle.
		for e in self.eyes.values():
			c = self.to_skull(e["c"] / self.K)
			col = mix(col, C["liner"], 0.92 * soft(c, (0.083, 0.09, 0.078), 0.12) * head)
			a, b = c + np.array([e["sx"] * 0.05, -0.02, 0.02]), c + np.array([e["sx"] * 0.1, -0.12, 0.055])  # and back from the corner
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.8 * smoothstep(0.04, 0.014, _len(H - (a + t[:, None] * (b - a)))) * (region == "head"))
			a, b = c + np.array([-e["sx"] * 0.05, 0.06, -0.03]), c + np.array([-e["sx"] * 0.1, 0.18, -0.11])
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.85 * smoothstep(0.04, 0.014, _len(H - (a + t[:, None] * (b - a)))) * (region == "head"))
		x, y, z = P.T
		ax = np.abs(x)
		# Toes.
		paw = (region == "paw") * smoothstep(0.35, 0.15, z)
		col = mix(col, C["paw"], 0.7 * paw)
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.016, 0.005, np.abs(ax - LEG_X - i * 0.114)) * smoothstep(g + 0.2, g + 0.26, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.24))
		bare = nose
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		return col * (light * (1 + 0.1 * strands * (1 - bare)) * (1 - (0.42 - 0.27 * ear) * crease))[:, None]

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=19, ring=64, lid=0.55)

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
			b["Neck"] = (Rz(8 * s(1)) @ Rx(-3 - STALK + 1.5 * s(2)), None)
			b["Head"] = (Rz(9 * s(1, -0.05)) @ Ry(-3 * s(1, 0.1)) @ Rx(2 + 0.85 * STALK + 2 * s(2, 0.15)), None)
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
			b["Chest"] = (Rx(-9 + 0.5 * s(3)), v(0, 0, -0.22))
			b["Neck"] = (Rz(9 * s(1)) @ Rx(-24 + 1.5 * s(2)), v(0, 0.08, 0.03))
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
			b["Neck"] = (Rx(-STALK + q((0, 0), (3, 10), (6, -8), (11, 10), (15, 8), (20, -14), (25, -8), (33, 0))), None)
			b["Head"] = (Rz(q((0, 0), (18, 0), (21, 7), (24, -6), (28, 2), (33, 0))) @ Rx(0.85 * STALK + q((0, 0), (4, 6), (11, 20), (16, 16), (21, 26), (26, 10), (33, 0))), None)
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


COMMON = dict(nose=rgb(168, 96, 90), mouth=rgb(74, 48, 46), liner=rgb(44, 32, 32), inner=rgb(226, 196, 170), pale=rgb(244, 234, 216), iris=rgb(206, 150, 54))


class Jaguar(BigCat):
	SPECIES = "Jaguar"
	K = 1.06
	HEAD_K = 0.99
	VARIANTS = ["Golden", "Black", "White", "Red"]
	SIZE = ((1.3, 2.0), (7.4, 9.0), (3.0, 3.7))
	COATS = {
		"Golden": dict(COMMON, coat=rgb(214, 160, 88), back=rgb(194, 132, 62), rosette=rgb(176, 112, 52), mark=rgb(42, 32, 30), ear=rgb(62, 46, 44), paw=rgb(248, 214, 150)),
		"Black": dict(COMMON, coat=rgb(62, 58, 74), back=rgb(74, 70, 90), rosette=rgb(50, 46, 62), mark=rgb(32, 29, 40), pale=rgb(80, 74, 92), ear=rgb(44, 40, 52),
			paw=rgb(54, 50, 64), nose=rgb(96, 78, 90), mouth=rgb(24, 20, 28), liner=rgb(26, 23, 32), inner=rgb(116, 92, 106), iris=rgb(250, 206, 60)),
		"White": dict(COMMON, coat=rgb(242, 240, 238), back=rgb(228, 228, 234), rosette=rgb(204, 206, 218), mark=rgb(104, 106, 124), pale=rgb(255, 253, 250), ear=rgb(112, 114, 132),
			paw=rgb(252, 250, 248), nose=rgb(232, 156, 156), inner=rgb(246, 206, 204), iris=rgb(94, 176, 226)),
		"Red": dict(COMMON, coat=rgb(176, 98, 60), back=rgb(152, 76, 46), rosette=rgb(126, 60, 40), mark=rgb(52, 28, 28), pale=rgb(250, 222, 192), ear=rgb(74, 40, 38),
			paw=rgb(228, 150, 104), iris=rgb(166, 196, 70)),
	}


class Tiger(BigCat):
	SPECIES = "Tiger"
	VARIANTS = ["Orange", "White", "Golden", "Black"]
	K = 1.28
	TIGER = True
	TRIS = 5100
	SIZE = ((1.6, 2.4), (9.4, 11.2), (3.6, 4.5))
	COATS = {
		"Orange": dict(COMMON, coat=rgb(220, 132, 58), back=rgb(200, 104, 40), mark=rgb(34, 27, 28), ear=rgb(50, 38, 40), paw=rgb(252, 224, 188), nose=rgb(196, 112, 102)),
		"White": dict(COMMON, coat=rgb(246, 244, 242), back=rgb(234, 234, 238), mark=rgb(74, 68, 78), pale=rgb(255, 254, 252), ear=rgb(80, 74, 84), paw=rgb(253, 252, 250),
			nose=rgb(236, 156, 156), inner=rgb(248, 210, 206), iris=rgb(96, 180, 230)),
		"Golden": dict(COMMON, coat=rgb(232, 188, 122), back=rgb(218, 162, 90), mark=rgb(190, 106, 56), pale=rgb(255, 247, 230), ear=rgb(196, 118, 68), paw=rgb(255, 242, 216),
			nose=rgb(232, 150, 136), iris=rgb(120, 180, 130)),
		"Black": dict(COMMON, coat=rgb(66, 62, 74), back=rgb(50, 47, 58), mark=rgb(236, 138, 62), marks=0.9, pale=rgb(96, 90, 102), ear=rgb(40, 37, 46), paw=rgb(58, 54, 66),
			nose=rgb(104, 82, 90), mouth=rgb(24, 20, 26), liner=rgb(24, 21, 28), inner=rgb(120, 94, 104), iris=rgb(250, 190, 60)),
	}
